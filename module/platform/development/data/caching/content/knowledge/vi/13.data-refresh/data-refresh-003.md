# Tách thời điểm bắt đầu làm mới khỏi thời điểm hết hạn

Một cache thường được cấu hình với một giá trị TTL: “sau 60 giây thì hết hạn”. Cách này dễ hiểu, nhưng có một vấn đề: **đến lúc mục hết hạn, hệ thống mới bắt đầu phát hiện cần nạp lại**. Với dữ liệu được đọc nhiều, hàng trăm request có thể đồng thời gặp miss, cùng truy vấn nguồn và làm độ trễ tăng vọt. Nếu tải nguồn mất 2 giây, người dùng đầu tiên sau TTL cũng phải chịu thời gian chờ đó.

Ta có thể **bắt đầu làm mới trước khi mục hết hạn**, để việc tải dữ liệu mới diễn ra khi bản hiện có vẫn còn được phép phục vụ. Đây là ý tưởng cốt lõi của bài **“Tách thời điểm bắt đầu làm mới khỏi thời điểm hết hạn”** thuộc chương **Làm mới dữ liệu** của module **DATA_CACHING**.

Bài sẽ phân biệt **ngưỡng khởi động refresh (soft threshold)** với **hạn cuối được phục vụ mục cũ (hard expiration)**, cách chọn khoảng dự phòng, phối hợp refresh bất đồng bộ, kiểm soát cache stampede và dữ liệu về sai thứ tự. Các ví dụ dùng **Caffeine, Redis và Spring Cache**, đồng thời liên hệ cache key, TTL, eviction, invalidation, cache phân tán và đo hiệu quả. Mục tiêu là **giảm độ trễ và tải nguồn** mà vẫn kiểm soát **tính đúng đắn, độ mới và dung lượng**.

## 1. Một TTL duy nhất gây ra vấn đề gì?

Giả sử API đọc trang sản phẩm dùng Redis cache-aside:

```text
10:00:00  GET product-42 -> miss
          Đọc PostgreSQL, ghi Redis với TTL=60s

10:00:10  GET -> Redis hit
10:00:30  GET -> Redis hit
10:00:59  GET -> Redis hit

10:01:00  Key hết hạn
10:01:00  GET -> Redis miss, phải đọc PostgreSQL
10:01:00  Nhiều GET khác cũng miss khi lần load đầu chưa xong
10:01:02  Đọc nguồn hoàn tất, ghi Redis bản mới
```

Ở đây, **thời điểm phát hiện cần refresh** và **thời điểm mục không còn dùng được** cùng rơi vào mốc 60 giây. Một request đầu tiên sau hạn phải chờ truy vấn nguồn. Với một **hot key**, các request đến trong lúc truy vấn chưa hoàn tất còn có thể tạo *cache stampede*.

Nếu việc tải một bản mới thường cần 2 giây, tốt hơn có thể là **thử làm mới từ giây thứ 40**, khi giá trị hiện tại vẫn còn hợp lệ theo chính sách của hệ thống.

```text
T=0s                T=40s                  T=60s
|--------------------|----------------------|
 Bản được nạp         Bắt đầu được          Hạn cuối của
 từ nguồn             phép refresh           bản cũ nếu chưa
                                             được xác nhận lại
```

Như vậy, ta phân chia hai mục đích:

- **Refresh threshold:** một *tín hiệu tối ưu hiệu năng*: đã đến lúc **cân nhắc** tải lại.
- **Expiration deadline:** một *ranh giới sử dụng*: sau mốc này **không được coi giá trị cũ là cache hit hợp lệ** theo hợp đồng đã chọn.

Đây là hai quyết định khác nhau. Gộp chúng vào một timestamp khiến việc tối ưu latency dễ dẫn đến quá tải hoặc vô tình phục vụ dữ liệu quá hạn.

## 2. Ba mốc thời gian cần phân biệt

Hãy định nghĩa rõ các trường metadata cho một entry:

| Mốc | Ý nghĩa | Có tự bảo đảm nguồn chưa đổi không? |
| --- | --- | --- |
| `validatedAt` | Thời điểm một lần đọc/kiểm tra phù hợp ở nguồn có thẩm quyền đã xác nhận giá trị | **Không**; nguồn vẫn có thể đổi ngay sau mốc |
| `refreshEligibleAt` | Từ thời điểm này, hệ thống **được phép** thử refresh, thường khi có request hoặc một job kích hoạt | **Không**; refresh có thể chưa bắt đầu hoặc thất bại |
| `hardExpiresAt` | Mốc cuối cùng được phép **phục vụ phiên bản cũ** theo chính sách tuổi của entry | **Không**; đây là giới hạn tuổi, không phải bằng chứng giá trị hiện tại đúng |

Ví dụ cho một bản được xác nhận ở `10:00:00`:

```json
{
  "schemaVersion": 2,
  "sourceRevision": 47,
  "validatedAt": "2026-12-05T03:00:00Z",
  "refreshEligibleAt": "2026-12-05T03:00:40Z",
  "hardExpiresAt": "2026-12-05T03:01:00Z",
  "payload": {
    "productId": "p-42",
    "name": "Balo"
  }
}
```

Nếu lần refresh ở giây 44 **thực sự xác nhận** được phiên bản 48 của nguồn, ứng dụng có thể tạo entry mới với `validatedAt` mới và các mốc tiếp theo mới. Nhưng chỉ việc **bắt đầu refresh** hoặc **đọc lại từ một cache tầng dưới** không đủ để đặt lại `validatedAt` một cách có ý nghĩa.

### Hai bất biến tối thiểu

**Bất biến 1 — không dùng bản quá hạn cứng:**

\[
t \geq hardExpiresAt
\quad\Rightarrow\quad
\text{không trả entry cũ như một cache hit hợp lệ}
\]

**Bất biến 2 — không kéo dài hạn chỉ vì có truy cập:**

\[
\text{GET hoặc copy L2 → L1}
\quad\not\Rightarrow\quad
\text{đặt lại hardExpiresAt}
\]

Nếu chính sách cho phép *stale-if-error* sau hard expiration, phải định nghĩa một **giới hạn cuối khác và điều kiện phục vụ rõ ràng**; không được vừa tuyên bố hard deadline tuyệt đối vừa âm thầm vượt nó khi nguồn lỗi.

## 3. Soft TTL không phải hard TTL

Hai thuật ngữ thường dùng khi thiết kế refresh:

- **Soft TTL / refresh-after threshold:** tuổi hoặc thời điểm từ đó một entry được phép kích hoạt refresh. Trong khoảng này, có thể tiếp tục phục vụ bản hiện tại nếu chính sách nghiệp vụ cho phép.
- **Hard TTL / expire-after deadline:** sau giới hạn này, bản cũ **không còn được phục vụ**; reader phải nhận bản mới được xác nhận, đợi có giới hạn, hoặc nhận lỗi/degraded response phù hợp.

Ví dụ:

```text
Soft TTL = 40 giây
Hard TTL = 60 giây
Khoảng dự phòng refresh = 20 giây
```

| Tuổi entry | Hành vi phù hợp nếu chưa có cập nhật nguồn |
| --- | --- |
| `0–39,999s` | Trả giá trị còn hạn; không bắt buộc refresh |
| `40–59,999s` | Được thử refresh, thường chỉ **một tác vụ** cho mỗi key; có thể trả bản hiện tại trong cửa sổ cho phép |
| `>=60s` | Không tiếp tục trả bản cũ theo hợp đồng hard expiration; phải nạp/xác minh lại hoặc xử lý lỗi |
| Refresh thành công ở `45s` | Entry mới được xác nhận; tuổi của **entry mới** bắt đầu lại theo hợp đồng |
| Refresh thất bại ở `45s` | Entry cũ vẫn có hạn tới `60s`; **không gia hạn** chỉ vì thử refresh |

Lưu ý: **soft TTL không tự tạo một tác vụ nền**. Hệ thống phải xác định **ai và khi nào** thực sự kích hoạt refresh: lượt GET, bộ lập lịch, worker, sự kiện dữ liệu đổi hay một cơ chế hybrid.

## 4. Dòng thời gian: khi refresh nhanh, chậm hoặc không chạy

```mermaid
sequenceDiagram
    participant U as Người dùng
    participant C as Cache
    participant R as Refresh worker
    participant DB as PostgreSQL
    Note over C: Entry rev=47 được xác nhận tại T=0
    U->>C: GET T=35s
    C-->>U: rev=47, chưa tới soft threshold
    U->>C: GET T=42s
    C->>R: Kích hoạt refresh bất đồng bộ
    C-->>U: rev=47 (vẫn trong hard deadline)
    R->>DB: SELECT từ nguồn phù hợp
    DB-->>R: rev=48
    R->>C: putIfFresh rev=48, hạn mới
    U->>C: GET T=50s
    C-->>U: rev=48
```

Trong tình huống lý tưởng, **người dùng ở T=42s không cần chờ DB** vì bản cũ vẫn ở trong cửa sổ cho phép. Người dùng ở T=50s được phục vụ bản mới.

Nhưng phải kiểm tra những biến thể:

**Trường hợp A — refresh hoàn tất trước hard deadline:** nạp mới đúng nguồn, value mới được thay thế có điều kiện, từ đó refresh và expiration chạy theo lần xác nhận mới.

**Trường hợp B — refresh vẫn chạy khi hard deadline đến:** bản cũ phải bị ngừng phục vụ theo hard policy. Một request ở T=61s có thể **đợi chung tác vụ refresh đang chạy với timeout**, chuyển sang đường đọc có thẩm quyền hoặc nhận lỗi, nhưng không tự coi rev=47 là hợp lệ chỉ vì refresh “đã bắt đầu”.

**Trường hợp C — refresh thất bại:** từ T=40s đến trước T=60s, vẫn có thể phục vụ bản cũ nếu nghiệp vụ cho phép. Sau T=60s phải thực hiện policy thất bại đã định; không gia hạn TTL của rev=47.

**Trường hợp D — không có request ở T=40–60s:** với thiết kế *refresh-on-access*, **không có tác vụ nào được khởi động**. Lượt GET ở T=80s không được nhận bản cũ; nó phải tải lại như cache miss. Nếu muốn làm mới không cần lượt đọc, phải có scheduler/prewarm chủ động.

**Trường hợp E — nguồn đổi ở T=5s:** refresh ở T=40s vẫn có nghĩa người dùng có thể thấy bản cũ tới T=40s (hoặc tới hard deadline nếu refresh lỗi). Do đó **refresh sớm không thay thế invalidation** khi nghiệp vụ đòi hỏi phản ánh thay đổi nhanh hơn.

## 5. Vì sao khoảng dự phòng refresh cần được tính toán?

Giả sử:

- \(T_s\): soft TTL tính từ lần xác nhận nguồn.
- \(T_h\): hard TTL tính từ lần xác nhận nguồn.
- \(W = T_h-T_s\): **cửa sổ refresh**.
- \(L_r\): thời gian thực tế từ khi quyết định refresh đến khi bản mới có thể được phục vụ, gồm queue, đọc nguồn, serialization và ghi cache.

Điều kiện cơ bản:

\[
0 < T_s < T_h
\]

Muốn refresh thường hoàn tất trước hard deadline, cần chọn \(W\) đủ lớn cho phân phối \(L_r\) trong hoàn cảnh thực tế:

\[
W > L_r
\]

Nhưng \(L_r\) là đại lượng **biến thiên**, không phải hằng số. Nếu chỉ biết refresh trung bình 100 ms, còn p99 lên tới 8 giây khi nguồn bận, chọn cửa sổ 1 giây có thể gây nhiều miss đúng lúc hard TTL kết thúc.

### Ví dụ lập ngân sách

Một dịch vụ có:

```text
Hard TTL cho một snapshot tham khảo: 60 giây
Thời gian chờ queue p99:                3 giây
Load DB p99:                            5 giây
Serialize + cache put p99:              1 giây
Dự phòng biến động:                     3 giây
```

Có thể **thử nghiệm ban đầu**:

\[
W = 3 + 5 + 1 + 3 = 12\ \text{giây}
\]

\[
T_s = 60-12 = 48\ \text{giây}
\]

**Cảnh báo định lượng:** phép cộng các p99 riêng lẻ **không chứng minh** p99 end-to-end của toàn pipeline là 9 giây hoặc bảo đảm trong 12 giây, vì các phân phối/điều kiện tải có thể khác nhau. Đây chỉ là **một ngân sách kỹ thuật để bắt đầu**. Phải đo p95/p99 của **toàn bộ refresh**, đặc biệt giờ cao điểm, và có hard deadline được **cưỡng chế** ở đường đọc.

### Nếu refresh bắt đầu trễ?

Soft TTL 48 giây chỉ nói **được phép** thử làm mới từ giây 48. Nếu refresh-on-access mà request đầu tiên sau mốc này đến ở giây 58, cửa sổ thực tế chỉ còn 2 giây. Muốn kỳ vọng refresh kịp hạn cần phân biệt:

- **Refresh-on-access:** chỉ kích hoạt khi có một lượt đọc sau soft threshold; phù hợp key nóng.
- **Scheduled refresh:** có job/lịch cố gắng khởi động gần mốc đã định; phù hợp key quan trọng dù không có lượt GET.
- **Hybrid:** key nóng refresh theo truy cập; key phải sẵn sàng hoặc có deadline vận hành được job quản lý riêng.

## 6. State machine cho một cache entry

Một thiết kế rõ ràng nên có các trạng thái **hành vi**, không chỉ boolean `expired`:

```mermaid
flowchart TD
    A[Không có entry hợp lệ] -->|Load thành công| B[Fresh: trước soft threshold]
    B -->|Đến soft threshold| C[Refresh eligible]
    C -->|Có trigger và được quyền load| D[Refreshing]
    C -->|Đến hard deadline| E[Expired]
    D -->|Load thành công, version hợp lệ| B
    D -->|Load lỗi, chưa hard deadline| C
    D -->|Đến hard deadline trước khi hoàn tất| E
    E -->|Load thành công| B
    E -->|Nguồn lỗi| F[Fallback/lỗi theo hợp đồng]
```

**Fresh** trong sơ đồ nghĩa là **chưa tới ngưỡng refresh theo tuổi cache**, không phải tuyên bố “không thể có bản mới ở nguồn”. Một update tại nguồn có thể làm entry trở nên stale **ngay trong trạng thái Fresh** nếu chưa có invalidation.

Cần định nghĩa kết quả cho từng trạng thái:

| Trạng thái | Có thể trả bản hiện tại? | Có cần gọi nguồn đồng bộ? |
| --- | --- | --- |
| Fresh, trong hard deadline | Thường có | Không bắt buộc |
| Refresh eligible, chưa có worker | Có nếu freshness policy cho phép | Không bắt buộc; nên kích hoạt refresh |
| Refreshing, chưa tới hard deadline | Có nếu freshness policy cho phép | Follower không nên nạp trùng |
| Expired, refresh còn chạy | **Không** trả bản cũ theo hard policy | Có thể đợi worker với timeout |
| Expired, nguồn lỗi | Theo chính sách fail/degrade; không trả như hit bình thường | Có thể trả lỗi hoặc fallback có giới hạn rõ |
| Invalidation có revision mới | Bản cũ có thể không còn được phép dùng **ngay cả trước hard deadline** | Dựa trên version/generation và hợp đồng |

## 7. Hai mô hình: làm mới theo truy cập và làm mới chủ động

| Tiêu chí | Refresh-on-access | Scheduled refresh-ahead |
| --- | --- | --- |
| **Cách kích hoạt** | Lượt GET sau soft threshold | Timer, scheduler hoặc queue |
| **Key không có người đọc** | Không làm mới vô ích | Có thể tốn tài nguyên với key lạnh |
| **Key nóng** | Dễ kích hoạt sớm sau mốc soft | Cần quản lý nhiều job và phân phối tải |
| **Độ trễ khởi động** | Phụ thuộc thời điểm request tiếp theo | Phụ thuộc scheduler lag và độ trễ queue |
| **Triển khai** | Có thể đơn giản khi provider hỗ trợ | Cần job ownership, retry và shutdown |
| **Sự cố** | Request có thể gặp hard expiration trước khi refresh bắt đầu | Scheduler ngừng chạy vẫn có thể bỏ lỡ hạn |
| **Quy mô key** | Chỉ refresh key thực sự được dùng | Không nên lập lịch riêng cho hàng triệu key không cần thiết |

**Refresh-on-access** là lựa chọn hợp lý cho dữ liệu có **độ nóng cao**: ngay sau soft threshold gần như chắc chắn sẽ có GET.

**Scheduled refresh** phù hợp với một tập **nhỏ và có chủ đích**: tỷ giá được nhiều endpoint cần, cấu hình quan trọng, snapshot dashboard phổ biến, dữ liệu được dùng theo lịch. Không nên lên hàng triệu timer độc lập trong một JVM cho mọi cache key nếu chưa kiểm soát bộ nhớ và khả năng phục hồi.

### Lưu ý khi triển khai scheduler phân tán

Nếu có 20 API instance và mọi node đều có job “refresh hot keys mỗi 40 giây”, có thể có **20 lần đọc nguồn cho cùng key**. Cần:

1. Xác định **chủ sở hữu công việc** hoặc dùng queue/coordinator để coalesce.
2. Có timeout và xử lý khi worker crash.
3. Phân tán thời điểm chạy bằng jitter/backoff.
4. Không ghi bản cũ sau khi một refresh mới hơn đã hoàn tất.
5. Đo tỷ lệ refresh thành công, bỏ lỡ lịch, số job đồng thời và QPS nguồn.

**Lịch chạy chỉ là cơ chế tối ưu hóa**, không phải bằng chứng tính đúng đắn. Nếu refresh không hoàn thành trước hard deadline, đường đọc vẫn phải tuân thủ hard policy.

## 8. Caffeine: `refreshAfterWrite` khác `expireAfterWrite`

Caffeine cung cấp hai cấu hình liên quan nhưng **không cùng chức năng**:

- `refreshAfterWrite(Duration)`: sau một khoảng từ lần ghi, **một lượt đọc thích hợp** có thể kích hoạt làm mới một entry thông qua loader. Trong khi refresh chạy, reader có thể tiếp tục thấy giá trị cũ theo semantics của cache.
- `expireAfterWrite(Duration)`: mục được xem là hết hạn sau một khoảng từ lần ghi/cập nhật theo policy; khi hết hạn, nó không được phục vụ như một cache hit còn hạn thông thường.

### Ví dụ Java

```java
import com.github.benmanes.caffeine.cache.Caffeine;
import com.github.benmanes.caffeine.cache.LoadingCache;
import java.time.Duration;

LoadingCache<String, VersionedProduct> cache = Caffeine.newBuilder()
    .maximumSize(50_000)
    .refreshAfterWrite(Duration.ofSeconds(40))
    .expireAfterWrite(Duration.ofSeconds(60))
    .recordStats()
    .build(key -> authoritativeReader.loadVersionedProduct(key));
```

Với `LoadingCache` ở trên, một lượt `get(key)` sau 40 giây có thể khởi động **refresh bất đồng bộ** theo cơ chế loader/executor phù hợp, đồng thời trả giá trị hiện có khi vẫn được phép. `expireAfterWrite(60s)` giới hạn thời gian sử dụng entry theo mốc ghi/cập nhật Caffeine.

**Các chi tiết cần hiểu chính xác:**

1. **`refreshAfterWrite` không tự chạy đúng giây thứ 40.** Việc refresh thường được **kích hoạt bởi truy cập sau ngưỡng**; nếu không có truy cập thì không có yêu cầu refresh chỉ vì thời gian trôi qua.
2. **`refreshAfterWrite` không đồng nghĩa `expireAfterWrite`.** Nếu chỉ có refresh mà không có expiration, một entry có thể tiếp tục được phục vụ khi refresh lỗi theo semantics của cache; cần policy độ mới riêng.
3. **Refresh thành công là một lần ghi/cập nhật giá trị cache.** Thời gian tính cho expiration có thể bắt đầu lại; điều đó chỉ phù hợp với hard freshness từ **lần đọc nguồn đủ mới** nếu loader thật sự xác nhận nội dung từ nguồn cần thiết.
4. **Refresh đang chạy không bảo đảm kịp hard deadline.** Khi entry hết hạn và request mới xuất hiện, phải kiểm tra kết quả loader/cache; ứng dụng không được cho rằng refresh chắc chắn đã hoàn tất.
5. **Loader lỗi cần được quan sát.** Phải có metrics/tracing cho refresh failure; không được giả định Caffeine sẽ luôn làm mới thành công.
6. **Mỗi JVM có một cache riêng.** `refreshAfterWrite` trên instance A không làm mới Caffeine trên B; cùng một hot key có thể tạo nhiều load nguồn trên toàn cụm.
7. **Cache expiry và freshness nghiệp vụ là hai mức.** Một bản vừa lấy từ replica đang trễ có tuổi cache gần 0 nhưng vẫn cũ hơn primary.

`VersionedProduct` và `authoritativeReader` là các kiểu giả định của ứng dụng. Đoạn code minh họa cách dựng cache; cấu hình executor, timeout, loader, exception, phân quyền và serialization cần được hoàn thiện theo triển khai thực tế.

### Khi nào nên gọi refresh chủ động?

Nếu ứng dụng đã biết một key nóng và muốn khởi động trước lượt GET tiếp theo, Caffeine cung cấp API refresh trên `LoadingCache` phù hợp. Tuy nhiên, việc gọi refresh từ scheduler cần kiểm soát **số key, số tác vụ đồng thời, timeout và version**, không gọi hàng loạt vô điều kiện.

Một nguyên tắc tốt là **chỉ chủ động làm mới key nằm trong danh sách hot keys hoặc dữ liệu có nhu cầu truy cập rõ ràng**. Nếu key hiếm khi được đọc, nạp lại mỗi 40 giây có thể làm **tăng** tải nguồn thay vì giảm.

## 9. Redis không tự có cơ chế refresh-on-read như Caffeine

Redis cung cấp thời hạn key như:

```redis
SET catalog:product:t:A:id:p-42 "{\"revision\":47,\"payload\":{\"name\":\"Balo\"}}" EX 60
TTL catalog:product:t:A:id:p-42
PTTL catalog:product:t:A:id:p-42
```

`EX 60` đặt thời hạn cho key. `GET` thông thường **không tự kích hoạt việc đọc PostgreSQL hoặc làm mới value** khi còn 20 giây TTL. Muốn tách **mốc refresh** khỏi **hạn hết hiệu lực**, ứng dụng cần xây dựng một chính sách/worker ở bên ngoài Redis.

Ví dụ một envelope do ứng dụng quản lý:

```json
{
  "kind": "FOUND",
  "schemaVersion": 3,
  "sourceRevision": 47,
  "validatedAt": "2026-12-05T03:00:00Z",
  "refreshEligibleAt": "2026-12-05T03:00:40Z",
  "hardExpiresAt": "2026-12-05T03:01:00Z",
  "payload": {
    "id": "p-42",
    "name": "Balo"
  }
}
```

Đường GET khi còn entry:

1. **Xác thực và phân quyền** người gọi trước khi dùng kết quả có khả năng phụ thuộc tenant/actor.
2. Đọc value từ Redis rồi xác minh `schemaVersion`, phạm vi key và deadline.
3. Nếu chưa tới `refreshEligibleAt`, có thể trả entry nếu freshness policy cho phép.
4. Nếu qua soft threshold nhưng chưa hard deadline, **thử giành quyền refresh** rồi cho request tiếp tục theo chính sách stale-while-revalidate.
5. Nếu qua hard deadline, **không trả bản cũ**; đợi một refresh hợp lệ có giới hạn hoặc tải lại từ nguồn có thẩm quyền.
6. Khi refresh thành công, ghi **atomically với version guard** và TTL mới phù hợp; không để một worker cũ ghi đè phiên bản mới.

Đây là **logic tầng ứng dụng**, không phải một chức năng của lệnh `GET` Redis.

### Một chú ý về physical key TTL

Nếu mục ở Redis dùng `EX 60`, key có thể biến mất đúng lúc hard deadline, **kể cả khi refresh đang chạy**. Đó là hành vi hợp lý khi hard policy không cho phép phục vụ bản cũ. Nếu cần giữ metadata để hỗ trợ một nhánh stale có giới hạn, phải thiết kế **deadline logic tách khỏi thời gian lưu vật lý**, không lấy sự tồn tại của key làm bằng chứng nó còn được phép dùng.

Tuy nhiên, lưu key vật lý lâu hơn hard deadline mang rủi ro: **mọi reader phải kiểm tra deadline**, kể cả những code path khác hoặc phiên bản ứng dụng cũ. Nếu một số service chỉ `GET` rồi trả raw payload, chúng có thể phục vụ dữ liệu đã quá hạn. Với yêu cầu nghiêm ngặt, nên thiết kế ranh giới không thể bypass policy một cách vô ý.

## 10. Pseudocode Redis: chọn một leader để refresh

Cách phối hợp thực tế cho một hot key là **single-flight**, hạn chế số worker cùng đọc nguồn sau soft threshold:

```python
def get_product(actor, tenant_id, product_id):
    authorize_read(actor, tenant_id, product_id)
    key = make_cache_key(tenant_id, product_id)

    entry = read_and_validate_cache_entry(key)
    now = trusted_now()

    if entry and now < entry.hard_expires_at:
        if now >= entry.refresh_eligible_at:
            try_start_refresh_once(key, entry.source_revision)
        return entry.payload

    # Bản cũ không còn được phép trả theo hard policy.
    # Có thể join refresh đang chạy, nhưng phải có timeout và
    # kiểm tra lại version/deadline sau khi refresh hoàn tất.
    newer = wait_or_load_authoritative(key, timeout_ms=1500)
    if newer is None:
        raise ServiceUnavailable()
    return newer.payload
```

Pseudocode trên chỉ mô tả **quyết định đường đọc**. Hàm `try_start_refresh_once` và `wait_or_load_authoritative` phải được triển khai với timeout, giới hạn follower, load từ nguồn đủ mới và xử lý phiên bản.

Một coordinator có thể sử dụng Redis lock ngắn hạn:

```redis
SET refresh-lock:{t-A:p-42} "unique-owner-token" NX PX 3000
```

Khi leader hoàn tất, chỉ xóa lock nếu **đúng owner token**, bằng lệnh/script nguyên tử phù hợp. Không dùng `DEL` vô điều kiện: lock cũ có thể hết hạn và được một worker khác giành lại.

**Lock không tự giải quyết thứ tự dữ liệu.** Nếu leader A bị chậm quá lock TTL, leader B có thể tải revision 48 và ghi trước; A đến muộn mang revision 47 vẫn có thể ghi lùi nếu cache put không có CAS/fencing. Cần source revision, generation hoặc cơ chế tương đương phù hợp với mức nhất quán đã cam kết.

### Follower không nên chờ vô hạn

Nếu hàng nghìn request gặp soft threshold cùng lúc:

- **Một leader** thử refresh.
- **Follower trong soft window** có thể trả bản cũ nếu còn trong hard deadline và nghiệp vụ cho phép.
- **Follower sau hard deadline** chỉ đợi có timeout, hoặc tải nguồn theo một cơ chế có giới hạn tải.
- Khi leader lỗi, có retry/backoff và circuit breaker; không cho mỗi follower lập tức trở thành một leader mới.

Một Redis lock với TTL quá ngắn có thể hết hạn khi load vẫn còn chạy; TTL quá dài có thể khiến follower chờ lâu sau khi leader chết. Chọn lock TTL từ phân phối load thực tế và luôn giữ đường phục hồi.

## 11. Spring Cache: annotation không tự định nghĩa hai mốc

`@Cacheable` thường mô tả hành vi lấy cache và nạp lại khi miss:

```java
@Service
public class ProductViewService {
    private final ProductRepository repository;

    @Cacheable(
        cacheNames = "productViewV3",
        key = "#p0.toString() + ':' + #p1.toString()",
        unless = "#result == null"
    )
    public ProductView read(UUID tenantId, UUID productId) {
        return repository.findByTenantIdAndId(tenantId, productId)
            .map(ProductView::from)
            .orElse(null);
    }
}
```

**Đoạn code là khung minh họa**, cần import, constructor và DTO/repository cụ thể. `@Cacheable` **không có hai thuộc tính chuẩn “refreshAfter” và “hardExpireAfter”** áp dụng thống nhất cho mọi provider. Thường cần:

- Với **Caffeine**: dùng cấu hình `LoadingCache` với loader thực sự, hoặc một service quản lý cache Caffeine riêng khi cần refresh-on-access.
- Với **Redis/Spring Cache**: dùng cấu hình TTL trên cache region và một lớp quản lý refresh riêng, nếu cần soft threshold, metadata và coalescing.
- Với nhiều provider: đặt policy ở lớp ứng dụng để tránh hiểu sai rằng `@Cacheable` trên mọi backend có cùng semantics refresh.

Không tự thêm `refreshAfterWrite` vào một cấu hình cache và mặc định `@Cacheable` sẽ có refresh phù hợp nếu provider/cache manager không tạo **loading cache với loader**. Phải kiểm tra cách dựng `CacheManager`, cấu hình `CacheLoader` và phiên bản thư viện.

### Bẫy proxy và phân quyền

`@Cacheable` có thể trả cache hit mà **không chạy thân method**. Vì vậy:

- Kiểm tra quyền theo actor/tenant phải nằm ở **lớp luôn thực thi trước cache access**.
- Key phải chứa `tenantId`, ID và những chiều làm thay đổi kết quả; tránh để hai tenant dùng chung một giá trị do key thiếu phạm vi.
- Tự gọi method `@Cacheable` trong cùng bean (self-invocation) có thể không đi qua Spring proxy và không kích hoạt cache.
- `@CachePut` ghi lại result có thể vô tình **đặt lại TTL** của một value chưa được xác nhận lại từ nguồn phù hợp.
- `@CacheEvict` làm mất hiệu lực theo sự kiện; nó **không tương đương** với refresh và cũng không tự bảo đảm thao tác xảy ra sau commit DB.

**Đặt tên rõ** các thành phần: `readForDisplayWithCache()`, `refreshFromPrimary()`, `invalidateAfterCommit()` giúp người đọc code thấy mục tiêu nhất quán hơn một method làm tất cả.

## 12. Độ mới nghiệp vụ khác tuổi cache

Tách refresh khỏi expiration cải thiện khả năng duy trì hit rate, nhưng chưa chắc đáp ứng **freshness SLO**.

Xét:

```text
T=0s   Cache nạp product rev 47
T=5s   DB commit product rev 48
T=40s  Bắt đầu refresh (nếu có request)
T=45s  Refresh hoàn tất, tải rev 48
```

Từ T=5 đến T=45, một API có thể phục vụ rev 47 dù vẫn chưa tới hard expiration. Nếu nghiệp vụ yêu cầu “mọi thay đổi phải thấy trong tối đa 10 giây”, chính sách soft 40s/hard 60s **không đủ** nếu chỉ dựa vào TTL.

Cần kết hợp:

- **Invalidation sau commit:** xóa/đánh dấu không hợp lệ các key liên quan khi nguồn đổi.
- **CDC/event** khi thay đổi có thể đến từ nhiều writer; đo độ trễ end-to-end từ commit tới consumer.
- **Read-after-write hoặc minRevision** cho các yêu cầu cần bản mới ngay sau ghi.
- **Đọc từ nguồn đủ mới:** replica lag có thể trả version cũ dù cache được refresh.
- **Hard age guard** để tránh một entry được copy nhiều tầng và kéo dài mãi mà không xác nhận nguồn.

**Không gọi soft TTL là “thời gian dữ liệu có thể cũ tối đa”.** Soft TTL chỉ đánh dấu khi **được phép thử refresh**. Độ cũ thực tế so với nguồn còn phụ thuộc thay đổi dữ liệu và invalidation.

## 13. Race nguy hiểm: refresh cũ ghi đè giá trị mới

Tách thời điểm refresh và expiration có thể làm tăng số tác vụ nạp bất đồng bộ. Nếu không kiểm soát thứ tự ghi, một tác vụ cũ có thể ghi đè phiên bản mới.

```mermaid
sequenceDiagram
    participant A as Refresh A
    participant DB as Database
    participant W as Writer
    participant B as Refresh B
    participant C as Cache
    A->>DB: Đọc tại snapshot rev=47
    DB-->>A: rev=47
    W->>DB: Commit rev=48
    W->>C: Invalidate key
    B->>DB: Đọc rev=48
    DB-->>B: rev=48
    B->>C: put rev=48
    A->>C: put rev=47 (tới muộn)
    Note over C: Cache đi lùi nếu put vô điều kiện
```

**Biện pháp:** chỉ chấp nhận candidate mới nếu đáp ứng version policy của cache. Một API gợi ý:

```java
public interface VersionedCache<K, V> {
    Optional<VersionedValue<V>> get(K key);
    PutOutcome putIfFresh(K key, VersionedValue<V> candidate);
    void advanceFloorAndInvalidate(K key, long committedRevision);
}
```

- `putIfFresh` dùng phép **so sánh và ghi nguyên tử** tại provider, không dùng hai lệnh `GET` rồi `SET` rời rạc.
- `advanceFloorAndInvalidate` giữ **mốc revision tối thiểu** sau khi nguồn commit, giúp chặn refresh cũ ghi vào key đang trống.
- Với Redis có thể dùng Lua/`WATCH` phù hợp; nhiều key trong Redis Cluster phải cùng slot nếu dùng một script đa khóa.
- Với Caffeine có thể dùng `asMap().compute` để bảo vệ **một instance**, nhưng không phối hợp toàn cụm.
- Với DELETE, có thể cần tombstone revision để kết quả cũ không “hồi sinh” đối tượng.
- Khi replica còn chậm, refresh từ replica có thể nhận revision thấp; đừng tăng `validatedAt` và kéo dài deadline chỉ vì thao tác đọc vừa diễn ra.

**Giới hạn:** CAS chặn ghi lùi theo phiên bản **đã biết**, nhưng không tự biết một commit chưa được CDC/consumer chuyển tới. Nó cũng không sửa những response cũ đã được tạo và chuẩn bị trả. Muốn response đạt phiên bản tối thiểu, reader phải kiểm tra theo consistency contract.

## 14. Cache nhiều tầng: không nhân đôi thời hạn của một bản cũ

Một kiến trúc phổ biến:

```text
API -> Caffeine L1 (refresh từ 10s, expire 20s)
    -> Redis L2 (soft threshold 40s, hard TTL 60s)
    -> PostgreSQL
```

Nếu một L1 hết hạn ở giây 20 rồi đọc lại **cùng bản rev 47** từ L2, L1 có thể lưu lại và bắt đầu TTL 20 giây mới. Khi L2 hết hạn ở giây 60, L1 vẫn có thể chứa rev 47 **nếu nó vừa copy lại trước hạn L2**.

Một ví dụ:

```text
T=0s   L2 nhận rev=47 từ DB
T=19s  L1 nạp rev=47 từ L2
T=38s  L1 expire; nạp lại rev=47 từ L2
T=57s  L1 expire; nạp lại rev=47 từ L2
T=60s  L2 hết hạn
T=76s  L1 có thể vẫn trả rev=47 nếu chỉ kiểm TTL L1
```

**TTL L1=20s và TTL L2=60s không có nghĩa bản cũ chắc chắn biến mất ở giây 60**.

Giải pháp là mang theo **deadline của lần xác nhận nguồn**:

```json
{
  "sourceRevision": 47,
  "validatedAt": "2026-12-05T03:00:00Z",
  "hardExpiresAt": "2026-12-05T03:01:00Z",
  "payload": { "id": "p-42" }
}
```

Khi L1 nhận bản cũ ở giây 57, nó có thể vẫn cache lại vì tiết kiệm GET Redis, nhưng **không được phục vụ sau giây 60**, hoặc đặt expiry còn lại tối đa 3 giây với biên an toàn. Nếu L1 nhận bản mới đã được **xác nhận từ nguồn** tại giây 55, entry mới có deadline theo thời điểm xác nhận mới.

### Sai lệch đồng hồ giữa các máy

- Trong **một JVM**, đồng hồ đơn điệu/ticker thích hợp để đo độ dài TTL.
- Metadata timestamp trao đổi giữa các node thường dùng thời gian có cùng quy ước, nhưng phải cân nhắc **clock skew** và độ trễ truyền.
- Không truyền giá trị `System.nanoTime()` từ JVM A sang JVM B để so với thời gian của B.
- Với yêu cầu hard freshness nghiêm ngặt, cần margin hoặc cơ chế xác minh mạnh hơn việc chỉ tin timestamp client gửi.

Vì vậy, **cache được tải lại từ tầng dưới** không đồng nghĩa **dữ liệu nguồn đã được xác nhận lại**.

## 15. TTL jitter, hot key và cache stampede

Nếu một đợt prewarm ghi 50.000 key lúc 10:00:00 cùng một TTL 60 giây, nhiều key có thể hết hạn đồng loạt lúc 10:01:00. Tách refresh threshold giúp trải lượt tải trong cửa sổ trước hạn, nhưng nếu **mọi key có cùng soft threshold 40 giây**, các job refresh cũng có thể dồn vào giây 40.

Cần phân tán có chủ đích:

```text
Hard TTL tối đa: 60s
Soft threshold ngẫu nhiên: 38–48s
Khoảng còn lại để hoàn tất refresh: 12–22s
```

Đây là **ví dụ**, không phải giá trị mặc định. Jitter soft threshold giúp trải thời điểm khởi động; nếu không có hard freshness khác, cũng có thể rút ngắn TTL thực tế theo policy. **Không cộng jitter dương vượt hard deadline** đã cam kết.

### Single-flight và admission theo mức độ nóng

- Với **hot key**, nhiều request ngay sau soft threshold có thể cùng tìm cách khởi động refresh; chỉ **một tác vụ** nên load trong phạm vi cần thiết.
- Với **cold key**, refresh nền có thể lãng phí; nên ưu tiên nạp khi có nhu cầu thay vì cập nhật mọi key định kỳ.
- Với **giá trị quá lớn**, refresh có thể tiêu tốn băng thông/memory và làm eviction dữ liệu nóng khác; admission control vẫn cần.
- Với **negative cache**, refresh kết quả `NOT_FOUND` cần TTL riêng và invalidation sau CREATE; không biến lỗi nguồn thành dấu âm.

Jitter không giải quyết việc một **hot key đơn lẻ** nhận 20.000 GET/s khi vẫn hit. Đó là nút thắt Redis/network; có thể cần Caffeine L1, replica đọc với consistency phù hợp hoặc thay đổi cách phân phối nội dung.

## 16. Kiểm soát lỗi refresh và backpressure

Refresh bất đồng bộ có lợi về latency, nhưng nó cũng tạo một **luồng tải nguồn ngoài đường request**. Không kiểm soát luồng này có thể làm nguồn bị quá tải ngay cả khi hit rate vẫn đẹp.

### Các trường hợp cần có chính sách rõ

| Tình huống | Cách xử lý nên cân nhắc |
| --- | --- |
| Refresh được kích hoạt nhưng DB timeout | Giữ bản cũ **chỉ trong hard deadline cho phép**; retry có backoff và giới hạn |
| Refresh chạy lâu hơn hard deadline | Sau deadline không trả bản cũ; request có thể chờ chung với timeout hoặc trả lỗi |
| Redis lỗi khi ghi bản refresh | Không báo cache mới đã sẵn sàng; tùy đường đọc có thể trả kết quả vừa nạp trực tiếp nếu bảo đảm freshness phù hợp |
| Worker crash giữa refresh | Lock/job ownership hết hạn có kiểm soát; follower có đường phục hồi |
| Nhiều instance cùng refresh key | Coalescing phân tán khi lợi ích đủ lớn; không mặc định `@Cacheable(sync=true)` là toàn cụm |
| Refresh từ replica stale | So sourceRevision/generation, chuyển primary hoặc chờ replica đủ mới |
| Event invalidation trong lúc refresh | Version guard/floor ngăn bản cũ được nạp sau invalidate |
| Mất kết nối event fan-out L1 | TTL/hard deadline và xử lý reconnect; không giả định mọi Caffeine node đều được xóa |
| Nguồn quá tải vì nhiều refresh job | Concurrency limit, hàng đợi hữu hạn, timeout và ưu tiên key nóng |

### Không retry đồng loạt

Giả sử 1.000 key cùng thử refresh và mỗi lần lỗi đều retry ngay 3 lần: tải có thể tăng từ 1.000 tới khoảng 4.000 lượt attempt. Cần:

- **Exponential backoff với jitter**, số lần thử tối đa.
- **Bulkhead/semaphore** giới hạn số refresh đồng thời tới DB.
- **Queue có sức chứa hữu hạn**, bỏ qua job refresh không còn cần thiết.
- **Circuit breaker** khi nguồn không sẵn sàng, không để hàng chờ tăng vô hạn.
- **Ưu tiên key nóng/quan trọng** thay vì làm mới mọi key bằng nhau.
- **Timeout tổng** để không giữ lock, connection hoặc waiter không giới hạn.

Trong sự cố nguồn, chính sách cho dữ liệu tham khảo có thể cho phép stale có giới hạn; với quyết định thanh toán/tồn kho/quyền truy cập, **không được vì refresh lỗi mà tiếp tục sử dụng giá trị quá hạn cho quyết định cuối cùng**.

## 17. Thiết kế tiêu chí độ mới và SLO

Một lựa chọn “soft 40s, hard 60s” phải xuất phát từ **yêu cầu nghiệp vụ**, không chỉ từ latency của Redis.

Giả sử chủ sản phẩm yêu cầu:

> 99% lần cập nhật mô tả sản phẩm phải hiển thị trong tối đa 20 giây kể từ commit.

Ta cần phân biệt:

1. **Tuổi cache tối đa** từ lần xác nhận nguồn.
2. **Độ trễ phản ánh thay đổi** từ lúc nguồn commit tới lúc đường đọc phục vụ phiên bản mới.
3. **Thời gian khởi động refresh** so với thời gian hoàn tất.
4. **Đường đọc từ replica** và độ trễ replication.
5. **Các lớp cache khác nhau** và khả năng bỏ lỡ invalidation.
6. **Sự cố refresh/event** có thể ảnh hưởng SLO.

Ngay cả khi hard TTL là 60 giây, SLO “thấy bản mới sau 20 giây” có thể **vi phạm** nếu nguồn thay đổi ngay sau lần cache fill và không có invalidation/refresh sớm phù hợp.

### Phân bổ ngân sách ví dụ

Một thiết kế giả định:

| Chặng | Mục tiêu danh nghĩa |
| --- | ---: |
| Commit → event invalidation đến consumer | 2 giây |
| Consumer → Redis L2 + fan-out L1 | 1 giây |
| Request tiếp theo → nạp và xác nhận bản mới | 4 giây |
| Dao động, queue, retry có giới hạn | 3 giây |
| **Tổng mục tiêu để đánh giá** | **10 giây** |

Các con số chỉ là **mục tiêu**, không phải bảo đảm. Nếu nguồn đọc là replica chậm 25 giây, các mục tiêu trên không thể đạt chỉ nhờ soft TTL và refresh.

**Hợp đồng hard deadline** còn khác một **SLO xác suất**. Muốn “không một response nào vượt 60 giây tuổi xác nhận”, đường GET phải kiểm tra deadline và không trả bản quá hạn trong mọi đường fallback. Muốn “99% thay đổi nhìn thấy trong 20 giây”, cần đo **commit-to-visible** trên tập cập nhật thật.

## 18. Đo gì để biết refresh có thực sự giúp hệ thống?

Không nên chỉ đo cache hit rate. Một hệ thống có thể đạt 99,9% hit nhưng **refresh lỗi liên tục và vẫn trả bản cũ** trong cửa sổ quá dài.

| Metric / tín hiệu | Câu hỏi vận hành |
| --- | --- |
| `cache_refresh_trigger_total` theo trigger type | Refresh được kích hoạt từ GET, scheduler hay invalidation? |
| `cache_refresh_started_total` và `refresh_completed_total` | Bao nhiêu tác vụ thật sự bắt đầu/hoàn tất? |
| `cache_refresh_duration_seconds` p50/p95/p99 | Khoảng soft → hard có đủ cho tải thật không? |
| `cache_refresh_failure_total` theo nguyên nhân | DB timeout, deserialize, Redis write hay conflict version? |
| `cache_refresh_skipped_total` | Key nào bị bỏ qua vì đang có leader, hết hạn hoặc không đủ quota? |
| `refresh_inflight`, queue depth, waiter count | Có nguy cơ dồn tải/queue overload không? |
| **Age of served entries** | Người dùng đang nhận entry ở tuổi nào, có vượt hard deadline không? |
| `sourceRevision` gap / stale-read sampling | Entry vừa refresh có thật sự bắt kịp nguồn? |
| **Commit-to-visible lag** | Thay đổi được người dùng nhìn thấy sau bao lâu? |
| Hit/miss L1 và L2; cache load QPS | Refresh có giảm miss bắt buộc và tải DB không? |
| Redis CPU/network, Caffeine memory/eviction | Refresh nền có tạo thêm chi phí cache quá mức không? |
| **Fallback/error after hard expiration** | Có bao nhiêu request phải chờ/trả lỗi vì refresh không kịp? |
| `cache_put_rejected_older_total` | Có bao nhiêu refresh cũ bị version guard chặn? |

### Đo đúng ba khoảng thời gian

```text
validatedAt  -> refreshStartedAt   : tuổi tới lúc bắt đầu làm mới
refreshStartedAt -> refreshDoneAt  : thời gian thực hiện refresh
validatedAt  -> hardExpiresAt     : hạn sử dụng tối đa của bản cũ
```

Nếu chỉ đo `refreshStartedAt - validatedAt` thì không biết bản mới xuất hiện khi nào. Nếu chỉ đo `refreshDoneAt - refreshStartedAt` thì không biết soft threshold bị kích hoạt trễ bao lâu. Cần cả **độ trễ scheduler/trigger** và **thời gian load**.

**Không gắn từng `tenantId`/`productId` làm label metric vô hạn.** Dùng cache region, trigger type, outcome, nhóm endpoint và top-K sampling có giới hạn cho các khóa nóng; log/trace khóa cụ thể phải có kiểm soát quyền và dữ liệu nhạy cảm.

## 19. Các ca kiểm chứng nên viết trước khi triển khai

| Tình huống | Kết quả mong đợi |
| --- | --- |
| GET tại T=39s, soft=40s/hard=60s | Trả cache hit, không bắt buộc refresh |
| GET tại T=41s | Một leader thử refresh; request có thể trả bản hiện tại trong hard deadline |
| 1.000 GET đồng thời tại T=41s | Coalescing ngăn 1.000 lần nạp trùng key |
| Refresh hoàn tất tại T=50s | Bản mới được xác minh/version guard, TTL mới phù hợp |
| Refresh không hoàn tất khi T=60s | Không phục vụ entry cũ ngoài hard deadline |
| Refresh lỗi tại T=45s | Bản cũ chỉ dùng tới hard deadline; retry/backoff không vô hạn |
| Không có request từ T=40 tới T=80 | Refresh-on-access không tự chạy; GET T=80 xử lý như miss/expired |
| Job refresh scheduled nhưng worker crash | Có retry/khôi phục ownership, hard deadline vẫn được cưỡng chế |
| Event invalidate rev=48, refresh rev=47 hoàn tất muộn | Rev=47 không hồi sinh trong cache nếu version floor đã nâng |
| Redis L2 chứa bản rev=47, Caffeine L1 vừa nạp lại | L1 không kéo dài hardExpiresAt của rev=47 |
| Đọc từ replica chưa bắt kịp primary | Không coi bản cũ vừa đọc là “nguồn mới nhất” cho consistency contract |
| Lỗi nguồn sau soft TTL | Có degraded/error policy rõ; không biến timeout thành `NOT_FOUND` |
| 20 instance cùng refresh hot key | Nguồn được bảo vệ với distributed coalescing nếu cần |
| Soft refresh 50.000 key xảy ra đồng lúc | Jitter/backpressure giữ QPS nguồn và queue trong ngưỡng |
| Value quá lớn sau refresh | Có admission control/bypass, không làm cạn heap/Redis |
| Spring `@Cacheable` dùng Caffeine cache không có loader | Không giả định `refreshAfterWrite` tự hoạt động khi chưa có loading cache đúng |
| Negative cache vừa nhận CREATE | Dấu âm bị invalidated/không che bản ghi mới quá giới hạn |
| Redis key vật lý còn tồn tại sau hard deadline logic | Mọi reader bắt buộc từ chối entry quá hạn |
| Cache hit khi actor đã mất quyền | Authorization vẫn được thực hiện tại ranh giới bắt buộc |

Trong test, nên dùng **ticker/clock điều khiển được** hoặc fake scheduler để mô phỏng sát thời điểm 39s, 40s, 59,9s và 60s, thay vì `Thread.sleep` quá dài và thiếu ổn định. Với race, dùng latch/barrier để **tạm dừng refresh cũ** trước cache put, thực hiện commit + invalidation bản mới, rồi cho refresh cũ chạy tiếp.

Không chỉ kiểm tra kết quả API: cần kiểm tra **số lần đọc nguồn, số refresh thực chạy, deadline metadata và phiên bản cuối trong cache**.

## 20. Bài tập: thiết kế refresh cho danh mục sản phẩm nóng

Một dịch vụ catalog có:

```text
Caffeine L1 trên 12 API instance
Redis L2 dùng chung
PostgreSQL primary + read replica

Một product card:
  6.000 lượt GET/giây toàn cụm
  4 KiB payload
  DB load time p50=80ms, p99=2.500ms
  Read replica đôi lúc chậm 3s

Yêu cầu:
  Entry không được dùng quá 60s từ lần xác nhận nguồn đủ mới
  Khi giá đổi, 99% thay đổi phải thấy trong 10s
  Không cho hàng nghìn miss đồng thời làm quá tải DB

Hiện trạng:
  TTL Redis = 60s
  Caffeine expireAfterAccess(30s)
  Không có refresh sớm và không có broadcast invalidation L1
```

Hãy trả lời:

1. Vì sao `expireAfterAccess(30s)` của L1 không tạo giới hạn tuổi 60 giây khi key được đọc liên tục?
2. Chọn thử **soft threshold** nào nếu hard TTL là 60s và p99 DB load là 2,5s? Cần trừ thêm những độ trễ và biên an toàn nào?
3. Nếu refresh-on-access bắt đầu ở T=55s dù soft threshold T=40s, vì sao cửa sổ thực tế còn quá ngắn?
4. Dùng Caffeine `refreshAfterWrite` và `expireAfterWrite` ở L1 có bảo đảm toàn bộ cụm chỉ chạy một refresh không?
5. Với Redis L2, hãy thiết kế metadata `validatedAt`, `refreshEligibleAt`, `hardExpiresAt` và cách kiểm tra ở đường GET.
6. Nếu refresh bắt đầu tại T=48s nhưng lỗi đến T=61s, API có thể tiếp tục trả bản cũ không? Trả thế nào khi dữ liệu này là **giá tham khảo** và khi là **giá chốt đơn**?
7. Sau commit giá rev=48, một refresh từ replica còn rev=47 hoàn tất và cố `SET`: cần cơ chế nào?
8. Redis L2 đã invalidated nhưng 12 Caffeine L1 còn dữ liệu cũ: cần fan-out, version check hay chính sách nào?
9. Chỉ số nào chứng minh refresh sớm làm giảm **miss latency và DB QPS** mà vẫn đáp ứng 10s commit-to-visible?
10. Nếu 50.000 key được prewarm cùng thời điểm, phân tán soft threshold và giới hạn refresh concurrency ra sao?

### Hướng giải gợi ý

- **Chia mục tiêu:** soft threshold chỉ khởi động làm mới; hard deadline chặn bản cũ sau tuổi 60s; invalidation/version guard riêng cho dữ liệu nguồn đổi.
- Có thể thử **soft=45–50s, hard=60s** sau khi đo end-to-end refresh p99 và queue lag. Các con số này **không tự bảo đảm** mọi refresh hoàn tất đúng hạn.
- Với hot key, Caffeine L1 giúp giảm Redis GET, nhưng từng instance có loader/refresh riêng; Redis L2 và **single-flight phân tán khi cần** giúp giảm load DB trùng.
- Giữ metadata nguồn khi nạp từ L2 sang L1, không reset hard deadline bằng việc copy bản cũ.
- Sau hard deadline, nếu không lấy được dữ liệu có thẩm quyền, xử lý theo hợp đồng lỗi. Giá chốt đơn cần được xác minh tại nơi có thẩm quyền, không dựa vào stale cache.
- Cần **commit-to-visible metric**, không chỉ cache hit rate hoặc thời gian bắt đầu refresh.

### Checklist thiết kế trước rollout

- [ ] Xác định rõ soft refresh threshold và hard expiration deadline, cùng sự kiện đặt lại từng mốc.
- [ ] Đã biết refresh-on-access hay scheduler khởi động tác vụ và có thể trễ bao lâu.
- [ ] Đã đo end-to-end refresh p95/p99, scheduler lag và đặt cửa sổ dự phòng hợp lý.
- [ ] Hard deadline được kiểm tra ở mọi đường đọc, kể cả fallback khi nguồn lỗi.
- [ ] Refresh có single-flight, timeout, retry/backoff và giới hạn tải nguồn.
- [ ] Không nạp dữ liệu từ replica stale rồi tự gia hạn deadline nguồn.
- [ ] Đã xử lý invalidation sau commit, CDC lag và stale fill bằng version/generation khi cần.
- [ ] Caffeine L1 không reset hard age của một bản sao chép từ Redis L2.
- [ ] Có chính sách riêng cho key nóng, key lạnh, negative entry và oversized entry.
- [ ] Đo refresh started/completed/failure, hard expiry fallback, hit/miss, DB QPS, p99 latency và commit-to-visible.

## Kết luận

**Bắt đầu làm mới dữ liệu và ngừng cho phép sử dụng dữ liệu cũ là hai thời điểm khác nhau.** Một **soft refresh threshold** cho phép hệ thống đọc lại nguồn **trước khi** giá trị hết hạn, giúp giảm độ trễ và hạn chế cache stampede. Một **hard expiration deadline** đặt ranh giới mà sau đó bản cũ không còn được phục vụ theo hợp đồng, kể cả khi refresh đang chậm hoặc thất bại. Để cách tách mốc này có ích, cần xác định **trigger thực tế, khoảng dự phòng, single-flight, timeout, backpressure và cách xử lý lỗi**. Với Caffeine, hiểu đúng `refreshAfterWrite` và `expireAfterWrite`; với Redis/Spring Cache, xây dựng cơ chế refresh phù hợp thay vì giả định TTL tự kích hoạt tải lại. Cuối cùng, **invalidation, source revision, cache nhiều tầng và độ trễ replica** vẫn quyết định tính đúng đắn và độ mới mà người dùng nhìn thấy. Đánh giá bằng **refresh latency, source QPS, hit/miss, p95/p99 và commit-to-visible**, không chỉ số giây trong cấu hình TTL.
