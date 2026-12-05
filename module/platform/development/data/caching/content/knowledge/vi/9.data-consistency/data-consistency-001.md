# Nhất quán mạnh và nhất quán cuối cùng trong thiết kế cache

> **Chương:** Nhất quán dữ liệu  
> **Module:** `DATA_CACHING`

## 1. Cache nhanh nhưng dữ liệu nào mới là đúng?

Giả sử một cửa hàng trực tuyến có hai API:

- `GET /products/P42` trả mô tả và giá sản phẩm để hiển thị trên trang danh mục.
- `POST /orders` xác nhận giá bán và trừ tồn kho khi đặt hàng.

Database lưu phiên bản sản phẩm `v8`, giá **120.000 đồng**, nhưng Redis vẫn giữ bản `v7`, giá **100.000 đồng**. Trang danh mục trả bản cũ trong vài giây có thể là một đánh đổi được chấp thuận. Nếu hệ thống chốt đơn bằng giá hoặc tồn kho cũ, đó có thể là **lỗi nghiệp vụ nghiêm trọng**.

Vấn đề không đơn giản là “TTL bao nhiêu giây?”. Cần xác định **bảo đảm nhất quán** mà mỗi thao tác đòi hỏi: một lượt đọc được phép thấy bản cũ không, nếu có thì cũ bao lâu, và sau một lần ghi thành công người dùng có phải thấy bản mới ngay không?

Trong module **DATA_CACHING**, chúng ta học cách giảm độ trễ và tải nguồn bằng thiết kế cache key, TTL, eviction, invalidation, chống cache stampede và cache phân tán; thực hành với **Caffeine, Redis và Spring Cache**. Những công cụ này chỉ hữu ích khi hệ thống vẫn kiểm soát **tính đúng đắn, độ mới và dung lượng**. Bài này tập trung vào hai mô hình nhất quán quan trọng nhất đối với thiết kế cache: **nhất quán mạnh** và **nhất quán cuối cùng**.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích khác biệt giữa nhất quán mạnh, nhất quán cuối cùng, độ mới và tính đúng đắn nghiệp vụ.
2. Nhận diện read-after-write, read-your-writes, monotonic reads, bounded staleness và giới hạn của mỗi bảo đảm.
3. Mô tả cửa sổ dữ liệu cũ trong cache-aside, read-through, invalidation và nhiều tầng cache.
4. Phân tích race condition giữa loader, DB commit, invalidation và sự kiện đến sai thứ tự.
5. Thiết kế đường đọc/ghi cho dữ liệu nhạy cảm bằng nguồn có thẩm quyền, version, min-version hoặc cơ chế giao dịch phù hợp.
6. Đo thời gian hội tụ, tỷ lệ phản hồi stale, độ trễ, tải nguồn và chi phí vận hành để chọn đánh đổi có kiểm chứng.

## 2. Nguồn dữ liệu có thẩm quyền và bản sao cache

Trước khi nói về nhất quán, phải chỉ rõ **nguồn có thẩm quyền (source of truth)**. Trong ví dụ, database là nơi quyết định giá và tồn kho hiện hành; cache chỉ là **bản sao được tái tạo** để phục vụ đọc nhanh hơn.

```mermaid
flowchart LR
    W[API ghi] -->|Transaction và commit| DB[(Database nguồn)]
    DB -->|Nạp hoặc làm mới| R[(Redis L2)]
    R -->|Lấp cache khi miss| L1[Caffeine L1]
    U[API đọc] --> L1
    L1 -->|Miss| R
    R -->|Miss| DB
```

Đây là sơ đồ khái niệm; trong một kiến trúc cụ thể, việc nạp Redis có thể do ứng dụng thực hiện, không phải database tự đẩy dữ liệu vào Redis. Khi có cache trên nhiều JVM hoặc nhiều vùng, cùng một key có thể có nhiều bản sao với **thời điểm nạp và version khác nhau**.

Hãy phân biệt ba câu hỏi:

- **Correctness (đúng đắn):** kết quả có thỏa quy tắc nghiệp vụ hay không? Ví dụ không cho đặt quá tồn kho.
- **Consistency (nhất quán):** các lượt đọc/ghi đồng thời được phép quan sát thứ tự và phiên bản nào?
- **Freshness (độ mới):** phản hồi lệch bao lâu hoặc bao nhiêu phiên bản so với cập nhật ở nguồn?

Một hệ thống có thể đạt độ trễ p99 rất thấp nhưng không đạt tính đúng đắn nếu trả giá cũ; ngược lại, đường đọc luôn xác minh nguồn có thể đúng đắn hơn nhưng tốn thêm thời gian và tải DB.

## 3. Nhất quán mạnh (strong consistency) nghĩa là gì?

Trong thảo luận hệ thống phân tán, “nhất quán mạnh” được dùng với nhiều mức chặt chẽ. Khi xây dựng hợp đồng kỹ thuật, cần **nêu tên bảo đảm cụ thể**, thay vì chỉ ghi “strong”.

Một bảo đảm rất mạnh thường được nhắc đến là **linearizability (tuyến tính hóa)**: đối với một đối tượng/key, các thao tác đọc và ghi có thể được xem như diễn ra nguyên tử tại một thời điểm nằm giữa lúc bắt đầu và lúc kết thúc; nếu thao tác ghi `v8` đã hoàn tất **trước khi** một thao tác đọc bắt đầu, thao tác đọc không được trả `v7` (giả sử không có ghi mới hơn hoặc thao tác khác).

```text
Thời gian →
Writer:  [ ghi P42 = v8 ... commit/ack thành công ]
Reader:                                             [ đọc P42 ]

Nếu hợp đồng là linearizable cho P42 và không có ghi v9:
Reader không được trả v7.
```

Những điểm cần cẩn trọng:

- Bảo đảm này phải được xét **trên cả đường đọc đang được sử dụng**, gồm cache, replica, gateway và fallback; database mạnh không tự khiến cache mạnh.
- Nếu một lượt đọc và ghi **chồng lấn thời gian**, hợp đồng linearizable có thể cho phép kết quả trước hoặc sau ghi theo thứ tự hợp lệ.
- Linearizability cho **một key** không tự đảm bảo tính nguyên tử/nhất quán của **nhiều key** liên quan, như giá sản phẩm và mã giảm giá.
- **Serializability** của các transaction và **linearizability** của các thao tác là những khái niệm liên quan nhưng không đồng nhất; không được suy từ một cài đặt isolation mức thấp rằng mọi lượt đọc qua cache đều tuyến tính hóa.
- Một số thao tác nghiệp vụ cần **giao dịch nguyên tử tại nguồn** hơn là “cache luôn mới”: kiểm tra và trừ tồn kho phải được bảo vệ bằng transaction/điều kiện cập nhật ở hệ thống tồn kho.

### 3.1. Ví dụ với cập nhật giá

Giả sử transaction database đã commit giá 120.000 đồng, trả kết quả thành công lúc 10:00:01. Nếu hợp đồng của `GET /products/P42` yêu cầu thấy **mọi ghi đã được xác nhận trước lúc bắt đầu lượt đọc**, một phản hồi giá 100.000 đồng lúc 10:00:03 là không hợp lệ.

Thêm Redis `GET` hoặc Caffeine `getIfPresent` vào đường đọc nhưng không có cơ chế phối hợp thích hợp có thể phá vỡ bảo đảm này. Ngay cả thao tác “ghi DB rồi xóa cache” cũng có khoảng trống thời gian và các race condition cần kiểm soát.

### 3.2. Strong consistency không có nghĩa mọi thao tác đều phải đi qua cache

Một cách thực tế cho API có yêu cầu mạnh là **bypass cache tại bước quyết định**, đọc nguồn có thẩm quyền và thực hiện điều kiện cập nhật atomically tại nguồn:

```sql
-- Minh họa: chỉ trừ một đơn vị nếu còn hàng.
UPDATE inventory
SET available = available - 1
WHERE product_id = 'P42'
  AND available >= 1;
-- Chỉ xác nhận đặt hàng nếu số dòng cập nhật = 1.
```

Trong hệ thống thật cần gắn thao tác này với transaction đặt hàng, idempotency, quy tắc kiểm soát concurrent writes và các bất biến khác. Giá trị trong Redis có thể vẫn dùng để **hiển thị tham khảo**, nhưng không thay thế quyết định trừ hàng của nguồn.

## 4. Nhất quán cuối cùng (eventual consistency) nghĩa là gì?

**Nhất quán cuối cùng** cho phép các bản sao tạm thời khác nhau sau cập nhật, nhưng nếu không có cập nhật mới và cơ chế truyền/làm mới tiếp tục hoạt động, các bản sao **cuối cùng sẽ hội tụ** về một trạng thái nhất quán theo mô hình hệ thống.

```text
T0: DB = v7, Redis = v7, Caffeine A = v7, Caffeine B = v7
T1: DB commit v8; các cache có thể vẫn là v7
T2: Redis nhận invalidation, lần đọc sau nạp v8
T3: Instance A nhận event; instance B đang mất kết nối
T4: B phục hồi, nhận bù event hoặc hết TTL, nạp v8
    → Các bản sao hội tụ về v8 nếu không có ghi mới.
```

Nhất quán cuối cùng **không tự cam kết thời gian hội tụ cụ thể**. Nếu hệ thống mất event mà không có retry, không có cơ chế đối soát và key **không TTL**, một cache có thể giữ `v7` vô thời hạn; hệ thống đó không có bảo đảm hội tụ thực chất trong tình huống lỗi ấy.

Để cam kết “99,9% cập nhật xuất hiện trong vòng 30 giây”, hệ thống cần **SLO độ mới/bounded staleness** riêng và cơ chế đo/khôi phục. Đây là yêu cầu mạnh hơn khái niệm eventual consistency không ràng buộc thời gian.

### 4.1. Bảng so sánh trực tiếp

| Tiêu chí | Nhất quán mạnh theo hợp đồng đã định | Nhất quán cuối cùng |
| --- | --- | --- |
| Sau khi ghi hoàn tất, đọc mới được trả phiên bản cũ? | Không, nếu hợp đồng yêu cầu nhìn thấy ghi đó | Có thể trong thời gian hội tụ |
| Độ trễ đọc | Có thể cần phối hợp, xác minh version hoặc truy cập nguồn | Thường tối ưu đường hit cache nhanh hơn |
| Phụ thuộc mạng/nguồn | Có thể lớn hơn ở mỗi lượt cần xác minh | Hit cache có thể tiếp tục khi nguồn tạm lỗi nếu hợp đồng cho phép |
| Độ phức tạp | Cần xác định rõ scope giao dịch và guarantee end-to-end | Cần invalidation, TTL/refresh, replay, theo dõi stale và hội tụ |
| Khi cache hoặc mạng lỗi | Có thể phải từ chối/đọc nguồn để giữ guarantee | Có thể phục vụ bản cũ có giới hạn nếu được phép |
| Use case tiêu biểu | Giao dịch tài chính, quyết định tồn kho/quyền nhạy cảm | Nội dung trang, danh mục, gợi ý, dữ liệu tham khảo |

**Không nên đánh đồng eventual consistency với dữ liệu sai không được kiểm soát.** Nếu nghiệp vụ cho phép hiển thị chậm cập nhật 10 giây, bản cũ trong cửa sổ đó có thể **đúng hợp đồng**; nhưng cùng bản cũ ấy lại không được phép dùng để chốt thanh toán.

## 5. Các mức bảo đảm nằm giữa hai thái cực

Nhiều hệ thống không cần mọi lượt đọc tuyến tính hóa toàn cụm, nhưng cần những bảo đảm hẹp hơn với chi phí thấp hơn.

### 5.1. Read-your-writes (đọc thấy những gì mình vừa ghi)

Client vừa cập nhật hồ sơ lên `v12` phải thấy ít nhất `v12` khi đọc lại trong cùng phiên. Người dùng khác có thể tạm thấy `v11` nếu hợp đồng toàn hệ thống cho phép.

Một cơ chế thường dùng: phản hồi ghi mang theo `version=12`; client gửi `minVersion=12` ở lượt đọc tiếp theo. Service chỉ dùng cache nếu `cached.version >= minVersion`, nếu không phải đọc nguồn đủ mới hoặc từ chối theo hợp đồng.

**Giới hạn:** read-your-writes theo phiên **yếu hơn** linearizability toàn hệ thống. Nếu người dùng khác vừa ghi `v13` thành công, một người chỉ yêu cầu `minVersion=12` vẫn có thể thấy `v12` dù không đáp ứng hợp đồng “luôn thấy ghi mới nhất toàn cục”.

### 5.2. Monotonic reads (đọc không lùi phiên bản)

Nếu client đã thấy `v12`, lượt đọc kế tiếp không được thấy `v11`. Điều này hữu ích khi request liên tiếp đi vào các JVM/L1 cache khác nhau.

Có thể lưu version tối thiểu theo phiên hoặc truyền token phiên bản giữa các request. Phải phân biệt `version` tăng đơn điệu theo cùng aggregate với timestamp không đáng tin cậy khi đồng hồ các node lệch nhau.

### 5.3. Bounded staleness (giới hạn độ cũ)

Ví dụ: dữ liệu mô tả phải phản ánh cập nhật trong **30 giây**. Có thể đo độ trễ hội tụ từ lúc commit nguồn đến khi phiên bản mới được phục vụ trên các instance. Tuy nhiên TTL 30 giây **không tự bảo đảm** hợp đồng này:

- Cache có thể nạp lại từ replica chưa cập nhật.
- Loader cũ có thể ghi đè cache sau khi invalidation.
- Event invalidation có thể bị mất.
- Cache nhiều tầng có TTL và trạng thái khác nhau.
- Cơ chế stale-while-revalidate có thể tiếp tục trả bản cũ sau soft TTL.

### 5.4. Eventual + version là cách đo, không phải phép màu

Việc lưu `version` trong cached value cho phép phát hiện sai lệch nếu biết nguồn version đúng. Nhưng nếu **nguồn version hiện hành cũng bị cache stale** hoặc không thể kiểm tra khi mạng hỏng, chỉ thêm field version chưa tạo ra strong consistency.

## 6. Điều gì xảy ra trong cache-aside và read-through?

Trong **cache-aside**, ứng dụng kiểm tra cache rồi tự gọi nguồn khi miss. Trong **read-through**, cache hoặc adapter có loader đóng gói bước nạp. Cả hai đều có thể:

- Hit một bản chưa hết TTL nhưng nguồn đã thay đổi.
- Miss rồi tải một phiên bản cũ từ replica.
- Gặp nhiều request đồng thời tải cùng key.
- Bị invalidation sau ghi nhưng lại nhận bản cũ từ một loader đang chạy.

```mermaid
flowchart TD
    A[Request đọc] --> B{Cache hit hợp lệ theo policy?}
    B -- Có --> C{Có yêu cầu version tối thiểu không?}
    C -- Không --> D[Trả cache theo hợp đồng eventual]
    C -- Có --> E{cachedVersion đủ mới?}
    E -- Có --> F[Trả cache]
    E -- Không --> G[Đọc nguồn đủ mới hoặc báo chưa thể bảo đảm]
    B -- Không --> G
    G --> H{Nguồn trả phiên bản phù hợp?}
    H -- Có --> I[Nạp cache có kiểm soát race; trả dữ liệu]
    H -- Không --> J[Retry có giới hạn hoặc trả lỗi đúng hợp đồng]
```

**Lưu ý:** đường `B -- Có --> D` chỉ dành cho endpoint cho phép eventual consistency. Với yêu cầu tuyến tính hóa toàn hệ thống, ngay cả cache hit cũng cần bằng chứng cache đang là bản phù hợp theo guarantee, hoặc phải đi qua nguồn/điểm phối hợp tin cậy.

## 7. Cửa sổ không nhất quán giữa DB commit và invalidation

Chiến lược phổ biến là **ghi database trước, xóa hoặc cập nhật cache sau khi commit**. Cách này tránh công bố một bản cache “chưa commit”, nhưng hai hệ thống không mặc định dùng cùng transaction.

```mermaid
sequenceDiagram
    participant W as Client ghi
    participant S as Service
    participant DB as Database
    participant R as Redis
    participant Q as Client đọc
    W->>S: Cập nhật P42 lên v8
    S->>DB: UPDATE + COMMIT
    DB-->>S: Commit thành công
    Note over DB,R: DB=v8, Redis có thể vẫn=v7
    Q->>R: GET P42
    R-->>Q: v7 (nếu chưa invalidation)
    S->>R: DEL P42
    R-->>S: OK
    Q->>R: GET P42
    R-->>Q: Miss, cần nạp lại
```

Trong khoảng từ commit DB tới lúc invalidation được áp dụng, cache có thể trả `v7`. Nếu lệnh `DEL` gặp timeout, không thể biết chắc lệnh đã được Redis xử lý hay chưa; phải coi kết quả thao tác cache là **không xác định** và thực hiện phục hồi thích hợp.

**Một lần DB commit thành công không tự đồng nghĩa cache đã đạt cùng version.** Điều này vẫn đúng khi dùng `@Transactional` trong Spring: transaction manager của DB không làm Redis/Caffeine cùng commit nguyên tử với database.

### 7.1. Invalidate trước commit có tốt hơn không?

Không tự động. Nếu xóa cache **trước** khi DB commit, request đọc có thể miss, tải bản cũ từ nguồn rồi lưu nó vào cache; sau đó DB mới commit bản mới. Nếu transaction rollback, cache có thể đã bị xóa không cần thiết.

Thứ tự “sau commit” giảm một số race nhưng **chưa đủ để bảo đảm mạnh** vì còn những lượt load đang chạy đồng thời và khả năng invalidation thất bại.

## 8. Race condition khiến dữ liệu cũ quay lại dù đã DEL thành công

### 8.1. Loader đã đọc v7 trước khi ghi v8

```text
T1  Request A cache miss, bắt đầu loader đọc DB v7
T2  Request B ghi DB v8 và commit
T3  Request B DEL cache key thành công
T4  Request A hoàn tất muộn và cache.put(key, v7)
T5  Request C đọc cache, thấy v7
```

Ở đây **Redis không cần gặp lỗi**, `DEL` vẫn thành công, nhưng sau đó loader cũ ghi lại giá trị cũ. Nếu key vừa được ghi với TTL 10 phút, dữ liệu cũ có thể tiếp tục tồn tại lâu nếu không có cơ chế khác.

Những phương án xử lý tùy độ mạnh của hợp đồng:

| Phương án | Lợi ích | Giới hạn |
| --- | --- | --- |
| TTL hữu hạn | Cắt tuổi entry nếu dữ liệu cũ bị giữ | Không ngăn stale ngay sau commit; loader có thể lấy bản cũ lần nữa |
| Invalidation đáng tin cậy + retry | Giảm khả năng mất sự kiện xóa | Một lần xóa không tự ngăn loader cũ ghi lại |
| `version` trên payload và atomic conditional update | Không cho event/version thấp hơn ghi đè bản cao hơn đã biết | Phải bảo đảm version so sánh đáng tin cậy, kể cả khi key đã bị xóa |
| Generation/epoch fencing cho loader | Có thể từ chối kết quả loader bắt đầu ở thế hệ cũ | Cần nơi giữ generation hiện hành với thứ tự nhất quán |
| Versioned key + current-version pointer tin cậy | Phân tách `v7` và `v8`, tránh ghi đè cùng key | Pointer latest nếu stale thì vẫn có thể trả v7; cần dọn version cũ |
| Bypass cache / xác minh tại nguồn | Dễ đáp ứng hơn cho thao tác nhạy cảm | Tăng tải nguồn và latency; nguồn/replica cũng phải đáp ứng consistency |

**Quan trọng:** chỉ kiểm tra `cached.version >= incoming.version` trước `SET` bằng hai lệnh riêng có thể race giữa hai writer. Muốn cập nhật một entry theo version cần **so sánh và ghi nguyên tử** trong phạm vi provider; với Redis có thể dùng script/transaction phù hợp, nhưng phải thiết kế xử lý khi key bị xóa, thời hạn lock hết và bản tin cũ đến muộn.

### 8.2. Event cập nhật đến sai thứ tự

Giả sử hai thay đổi được commit theo thứ tự `v8` rồi `v9`, nhưng do mạng, consumer nhận sự kiện `v9` trước `v8`.

```text
DB:         v8 ──────→ v9
Event:      E9 đến, cập nhật cache thành v9
            E8 retry muộn, cập nhật cache thành v8  ← sai
```

Nếu event **ghi giá trị mới vào cache**, phải dùng version và điều kiện ghi nguyên tử để tránh ghi lùi. Nếu event chỉ **xóa key**, sự kiện cũ đến muộn thường gây thêm miss hơn là ghi lại bản cũ, nhưng vẫn phải xử lý race giữa invalidation và loader.

## 9. Thiết kế một đường đọc yêu cầu read-your-writes

Một giải pháp thực tế cho luồng chỉnh sửa hồ sơ hoặc sản phẩm là truyền **version tối thiểu** từ write API sang read API.

### 9.1. Đường ghi

1. Ghi nguồn dữ liệu trong transaction, tăng version theo quy tắc đồng bộ.
2. Chỉ sau commit thành công mới xác nhận ghi và trả `version = 12` cho client.
3. Xếp công việc invalidation/refresh (nếu muốn phục hồi bền vững, ghi outbox event trong **cùng DB transaction**).
4. Client lưu `minVersion = 12` cho các lần đọc tiếp theo trong cùng luồng.

### 9.2. Đường đọc

```text
readProduct(id, optionalMinVersion):
    cached = cache.get(id)

    if cached exists and (
        optionalMinVersion is absent or cached.version >= optionalMinVersion
    ):
        return cached

    current = authoritativeSource.read(id)
    if optionalMinVersion is present and current.version < optionalMinVersion:
        # Nguồn vừa đọc chưa đáp ứng yêu cầu, chẳng hạn replica lag.
        # Có thể thử lại trong deadline hoặc chuyển sang primary.
        return consistencyNotAvailable()

    # Chỉ nạp cache khi đã có chiến lược chống overwrite/race phù hợp.
    cache.putWithVersionGuard(id, current)
    return current
```

Đây là **giả mã minh họa**, không phải một API có sẵn tên `putWithVersionGuard`. Khi triển khai phải làm rõ:

- `authoritativeSource` có thể là **primary** hoặc dịch vụ bảo đảm đọc đủ mới; replica eventual không mặc nhiên đáp ứng.
- Nếu client không gửi min-version, trả cache không kiểm chứng chỉ phù hợp với hợp đồng eventual.
- Nếu một writer khác đã commit version mới hơn sau khi client nhận v12, bảo đảm read-your-writes chỉ yêu cầu **ít nhất v12**, chưa phải linearizability toàn hệ thống.
- Nếu cache nạp dữ liệu song song, phải tránh một loader cũ ghi đè entry version cao hơn.
- Version theo từng aggregate cần tăng theo thứ tự đáng tin cậy; không dùng timestamp từ các máy có đồng hồ lệch làm bằng chứng thứ tự một cách tùy tiện.

### 9.3. Bất biến nghiệp vụ vẫn cần xử lý ở nguồn

`minVersion` giúp giảm khả năng client thấy bản cũ sau ghi, nhưng không thay thế transaction khi quyết định trừ tồn kho, chuyển tiền hoặc phân quyền. Ví dụ: đọc tồn kho “còn 1” ở cache rồi gửi yêu cầu mua có thể gặp một người mua khác vừa trừ hết hàng. Điều kiện kiểm tra-và-cập nhật phải được thực thi atomically ở nguồn có thẩm quyền.

## 10. Thiết kế eventual consistency có cơ chế hội tụ thật

Với dữ liệu được phép chậm cập nhật, một kiến trúc phổ biến:

1. **DB là nguồn có thẩm quyền**; mọi ghi chính thức commit tại DB.
2. **Transactional outbox:** ghi bản ghi sự kiện thay đổi cùng DB transaction, để không mất ý định invalidation nếu tiến trình chết ngay sau commit.
3. **Worker/event consumer:** đọc outbox, đẩy sự kiện và invalidation các key liên quan trong Redis/Caffeine.
4. **Retry có giới hạn và backoff:** nếu cache/network lỗi, lưu trạng thái pending; không làm mất event.
5. **TTL và reconciliation:** có thời hạn hữu hạn, kiểm tra định kỳ hoặc so sánh version để xử lý message thất lạc, consumer lag và replica không đồng bộ.
6. **Monitoring:** đo `commitToVisibleDelay`, outbox pending age, stale response rate và số instance chưa cập nhật.

```mermaid
sequenceDiagram
    participant S as Write Service
    participant DB as DB + Outbox
    participant W as Outbox Worker
    participant R as Redis L2
    participant A as JVM A: Caffeine L1
    participant B as JVM B: Caffeine L1
    S->>DB: Transaction: ghi v8 + outbox E8
    DB-->>S: Commit thành công
    W->>DB: Lấy E8 đã commit
    W->>R: Invalidate P42
    W->>A: Gửi sự kiện invalidation
    W->>B: Gửi sự kiện invalidation
    Note over A,B: Phải có retry/replay khi instance offline
```

**Outbox không biến cache và DB thành một transaction nguyên tử.** Nó giúp công việc đồng bộ không bị mất trong các lỗi thường gặp, nhưng các bản cache vẫn có một khoảng thời gian hội tụ. Worker phải xử lý message trùng lặp (**at-least-once**), thứ tự và lỗi kéo dài; một cơ chế Pub/Sub không lưu lịch sử cũng không bảo đảm mọi JVM offline được nhận bù.

### 10.1. Giới hạn độ cũ bằng TTL và invalidation

Nếu nhóm danh mục có TTL 60 giây và sự kiện invalidation thường tới trong 2 giây, phần lớn cập nhật có thể xuất hiện nhanh. Nhưng **không suy từ TTL rằng mọi cập nhật chắc chắn được thấy trong 60 giây**: loader có thể đọc replica trễ, cache cũ có thể được refresh từ nguồn cũ, hoặc nhiều tầng có thời hạn riêng.

Để có SLO độ mới, phải đo end-to-end và có cơ chế bảo đảm/reconciliation. Đối với dữ liệu thanh toán hay quyền truy cập nhạy cảm, có thể cần **đọc nguồn, kiểm tra version hoặc fail closed** thay vì “chờ eventual”.

### 10.2. Cache stampede khi invalidation nhiều key

Nếu hàng nghìn key cùng bị invalidation hoặc hết TTL, các lượt đọc kế tiếp có thể đồng thời miss và dồn về DB. Biện pháp:

- Single-flight/request coalescing theo key trong phạm vi cần thiết.
- Giới hạn loader concurrency, timeout và connection pool.
- TTL jitter để phân tán một số đợt expiration.
- Refresh có kiểm soát hoặc prewarm chọn lọc nhóm hot key.
- Rate limit / circuit breaker khi nguồn không đủ năng lực.

**Không nới freshness vô hạn chỉ để né stampede.** Mọi giải pháp fallback phải tuân theo hợp đồng dữ liệu.

## 11. Cache phân tán nhiều tầng: nhất quán phải xét toàn đường đọc

Giả sử bốn JVM giữ Caffeine L1, dùng chung Redis L2:

```text
Client → JVM/L1 Caffeine → L2 Redis → Database
             ↑               ↑
          4 bản khác nhau   1 kho chung logic
```

Sau khi DB commit v8, một event xóa Redis nhưng instance B vẫn giữ v7 trong Caffeine; request đến B vẫn hit v7 mà **không tra Redis**. Ngay cả khi mọi L1 đã invalidation, một L2 khác hoặc read replica có thể chưa thấy v8.

| Tầng | Rủi ro nhất quán | Cách kiểm soát |
| --- | --- | --- |
| Caffeine L1 per JVM | Không tự nhận invalidation của JVM khác | Event phân phối, TTL ngắn hơn nếu phù hợp, version check |
| Redis L2 | Dữ liệu cũ chờ xóa; event đến trễ; loader ghi muộn | Invalidation đáng tin cậy, version/fencing, TTL, replay |
| DB read replica | Replication lag | Đọc primary cho yêu cầu mạnh; min-version hoặc session consistency |
| Client/gateway cache | Có thể cache response ngoài cache backend | Kiểm soát HTTP cache headers/ETag, version và hợp đồng |

**Mục tiêu “Redis đã cập nhật” chưa đủ.** Cần hỏi: “Client sử dụng đường đọc nào và có thể lấy giá trị từ tầng nào?” Khi yêu cầu nhất quán mạnh, mọi tầng đi qua phải tuân thủ hoặc bị bỏ qua có chủ đích.

## 12. Caffeine, Redis và Spring Cache không tự tạo strong consistency

### 12.1. Caffeine

Caffeine `LoadingCache` có thể gộp việc nạp **cùng key trong một cache instance**, hỗ trợ TTL, eviction và invalidation, nhưng không tự đồng bộ với Caffeine trên JVM khác. `expireAfterWrite` chỉ quy định thời điểm entry hết hạn do thời gian, không theo dõi commit của DB.

```java
LoadingCache<String, ProductView> products = Caffeine.newBuilder()
    .maximumSize(10_000)
    .expireAfterWrite(Duration.ofSeconds(30))
    .recordStats()
    .build(id -> repository.loadView(id));

ProductView result = products.get("P42");
```

Ở đây `ProductView` và `repository` là kiểu/biến của ứng dụng. `get` là đường đọc thuận tiện, nhưng bản hit có thể cũ ngay sau khi nguồn commit một bản mới. Không suy từ `LoadingCache` rằng thao tác đọc tuyến tính hóa với DB.

### 12.2. Redis

Redis có các lệnh nguyên tử ở phạm vi server theo semantics riêng, nhưng việc **DB commit + Redis DEL/SET + các cache client** không mặc nhiên là một transaction nguyên tử xuyên hệ thống.

```redis
SET product:P42 "{\"version\":7,\"price\":100000}" EX 60
GET product:P42
DEL product:P42
```

Đoạn lệnh minh họa Redis lưu snapshot có version và có TTL. Nó **không chứng minh** ứng dụng đã invalidation sau mọi DB commit; cần đường ghi, sự kiện, retry và kiểm tra version tương ứng.

### 12.3. Spring Cache

`@Cacheable` giúp kiểm tra cache trước khi chạy phương thức; `@CacheEvict` giúp xóa entry. Nhưng cấu hình Spring Cache không mặc nhiên biến transaction database, Caffeine local và Redis thành một cơ chế consistency chung.

```java
@Cacheable(cacheNames = "products", key = "#id")
public ProductView read(String id) {
    return repository.loadView(id);
}

@CacheEvict(cacheNames = "products", key = "#id")
public void invalidate(String id) {
    // Ví dụ minh họa điểm gọi invalidation qua Spring proxy.
}
```

Chú ý:

- Cần biết CacheManager thực tế dùng Caffeine hay Redis, TTL và eviction được cấu hình ở đâu.
- `@CacheEvict` không tự bảo đảm thao tác xóa xảy ra **sau DB commit**; tương tác giữa proxy cache, transaction interceptor và thứ tự advice cần được thiết kế/kiểm thử.
- Khi tự gọi phương thức được annotation trong **cùng bean** ở chế độ proxy thông dụng, self-invocation có thể bỏ qua cache interception.
- `@Cacheable(sync = true)` có thể gộp việc load cùng key nếu provider hỗ trợ, **không** phải distributed lock giữa các JVM.

Nếu cần phục hồi invalidation sau crash, hãy cân nhắc outbox/event bền vững thay vì phụ thuộc duy nhất vào một lệnh `@CacheEvict` sau commit.

## 13. Khi cache hoặc nguồn bị lỗi: ưu tiên correctness hay availability?

Một cache có thể đang chứa `v7` trong khi nguồn đã là `v8`; đồng thời DB tạm không truy cập được. Có hai phương án khác nhau tùy hợp đồng:

| Endpoint | Có thể trả stale khi nguồn lỗi? | Xử lý hợp lý |
| --- | --- | --- |
| Danh mục hoặc bài viết công khai | Có thể, nếu hạn tuổi và nội dung cho phép | Stale-if-error có **hard TTL**, đánh dấu/đo stale |
| Gợi ý hoặc thống kê tham khảo | Thường có thể | Trả bản gần nhất trong giới hạn hoặc degraded response |
| Xác nhận tồn kho khi đặt đơn | Không nên dùng bản cũ để quyết định | Thử nguồn có thẩm quyền trong deadline, nếu không thể thì từ chối/hoãn |
| Xác minh quyền truy cập nhạy cảm | Thường không được “cho qua vì cache còn bản cũ” | Fail closed hoặc cơ chế ngoại lệ đã được phê duyệt theo nghiệp vụ |
| Thao tác chuyển tiền | Không chấp nhận snapshot cũ làm quyết định | Dựa trên transaction có kiểm soát tại nguồn |

Không gọi “availability tốt hơn” nếu hệ thống trả HTTP 200 nhưng vi phạm quy tắc nghiệp vụ. Trong tình huống mạng phân tách, có thể phải **hy sinh khả dụng của một thao tác** để giữ bảo đảm nhất quán đã hứa; các endpoint ít nhạy cảm có thể chọn đánh đổi khác.

### 13.1. Stale-if-error và stale-while-revalidate

Hai kỹ thuật này có thể hỗ trợ availability khi đọc eventual:

- **Stale-while-revalidate:** tạm trả snapshot cũ đã được cho phép và làm mới ở nền.
- **Stale-if-error:** nếu refresh/load thất bại, trả bản trước đó khi **chưa vượt hard limit**.

Muốn làm được, ứng dụng phải thiết kế **cách giữ stale** và theo dõi tuổi/version của nó. Khi Redis đã xóa key do hết TTL, `GET` không tự lấy lại bản cũ. Một cache hit thông thường cũng không cho biết liệu snapshot đã lệch nguồn bao lâu nếu không có thêm metadata hoặc đối chiếu.

## 14. Đặt SLO và đo thời gian hội tụ

Tuyên bố “eventual consistency là đủ” chưa thể kiểm chứng. Hãy định nghĩa mục tiêu theo **đường đọc, đối tượng và cửa sổ đo**.

Ví dụ SLO minh họa cho trang danh mục:

> Trong điều kiện tải đã kiểm chứng, **99,9% thay đổi sản phẩm** được phản ánh bởi các lượt đọc bình thường trong vòng **30 giây kể từ lúc DB commit**, đo trên tất cả instance phục vụ.

Khi đo, cần định nghĩa rõ đơn vị mẫu: **mỗi sự kiện cập nhật**, hay **mỗi phản hồi đọc**, vì chúng cho các tỷ lệ khác nhau. Có thể có một bản cập nhật rất chậm nhưng ít được đọc, hoặc một hot key cũ ảnh hưởng hàng triệu lượt xem.

### 14.1. Chỉ số nhất quán

| Chỉ số | Ý nghĩa | Cách đo gợi ý |
| --- | --- | --- |
| `commitToVisibleDelay` | Thời gian từ commit nguồn tới khi API phục vụ bản mới qua các đường đọc được đo | Timestamp/version ở nguồn và probe theo instance |
| `staleResponseRate` | Tỷ lệ phản hồi trả phiên bản thấp hơn nguồn tham chiếu tại mốc đo | So `servedVersion` với `sourceVersion` trên mẫu có kiểm soát |
| `stalenessAge` | Thời gian đã trôi qua từ một cập nhật chưa được phản ánh | Ghi commit time theo nguồn đáng tin cậy |
| `invalidationDelay` | Độ trễ từ commit/event tới xóa cache tại từng tầng | Outbox timestamp và consumer metrics |
| `outboxPendingAge` | Tuổi event còn chờ xử lý | Dashboard worker/queue |
| `versionRegression` | Một client thấy version thấp hơn lần trước | Trace theo phiên với version tăng đơn điệu |

### 14.2. Chỉ số hiệu năng đi kèm

| Nhóm | Chỉ số |
| --- | --- |
| Độ trễ | API p50/p95/p99; hit/miss latency; timeout |
| Tải nguồn | DB/API QPS, query latency, fan-out, refresh QPS và retry |
| Cache | Hit/miss rate, entry count, expired/evicted keys, loader concurrency |
| Tài nguyên | Caffeine heap/GC, Redis memory/network, connection pool |
| Lỗi | Cache outage, fallback, nguồn lỗi, invalidation failure |

Không thể cải thiện consistency bằng cách xóa cache hàng loạt mà không tính tải nguồn. Nếu API có **2.000 RPS**, hit rate **95%** và mỗi miss gọi nguồn một lần:

```text
Trước khi cache bị xóa diện rộng:
Origin QPS ≈ 2.000 × (1 − 0,95) = 100

Ngay sau khi cache trống, nếu mỗi request phải đọc nguồn:
Origin QPS có thể tiến gần 2.000 trước khi warm trở lại.
```

Trong mô hình đơn giản, nguồn có thể phải nhận **gấp 20 lần** số lượt đọc. Single-flight và quota loader có thể giảm mức thực tế, nhưng phải kiểm thử concurrent miss và cold start.

## 15. Ma trận kiểm thử nhất quán

Một hệ thống cần kiểm thử **interleaving** giữa read/write, không chỉ “ghi xong đọc một lần”.

| Trường hợp | Cách tạo tình huống | Bảo đảm cần xác nhận |
| --- | --- | --- |
| Đọc sau ghi thành công | Commit v8, ngay lập tức đọc trên nhiều instance | Read-your-writes hoặc global guarantee theo hợp đồng |
| Hai client ghi liên tiếp | Ghi v8, rồi v9; cố tình đảo thứ tự event | Cache không bị ghi lùi v9 → v8 |
| Loader ghi muộn | Loader đọc v7 rồi tạm dừng; commit v8 + invalidate; cho loader tiếp tục | Không để v7 quay lại quá giới hạn cam kết |
| Invalidation thất bại | Redis timeout ngay sau DB commit | Có retry/outbox hoặc đường đọc bảo vệ nhất quán |
| Worker chết sau DEL | Kill worker trước khi mark event delivered | Xử lý lại idempotent; event không mất |
| JVM bỏ lỡ sự kiện | Ngắt một Caffeine L1 subscriber | Có replay/TTL/version check để hội tụ |
| Read replica lag | Ghi v8 ở primary, trì hoãn replica | Không coi reload v7 từ replica là bản mới |
| Cold start và burst | Làm lạnh L1/L2, tăng RPS | Nguồn không bị stampede vượt giới hạn |
| Cache server không sẵn sàng | Redis timeout/mất mạng | Endpoint strong không trả dữ liệu sai; endpoint eventual theo hard stale policy |
| Giao dịch quan trọng | Hai yêu cầu trừ cùng tồn kho một lúc | Nguồn thực thi invariant atomically, không dựa trên snapshot cache |
| Client chuyển instance | Đọc v12 ở A rồi đọc B còn v11 | Monotonic-read nếu hợp đồng yêu cầu |

Trong kiểm thử, ghi lại ít nhất `requestId`, `key` (ẩn thông tin nhạy cảm), `committedVersion`, `servedVersion`, thời điểm commit, tầng cache hit, consumer lag và kết quả. Không dùng HTTP 200 là tiêu chuẩn thành công duy nhất.

### 15.1. Ví dụ kiểm thử tính nhất quán sau ghi

Giả sử service trả version khi cập nhật:

```text
1. POST/PUT cập nhật P42 → response: { version: 8 }
2. GET P42 với minVersion=8 → kỳ vọng version >= 8 hoặc lỗi có định nghĩa
3. Lặp GET qua từng instance và qua đường có L1/L2 khác nhau
4. Chặn invalidation để xác nhận đọc không trả v7 khi có minVersion=8
5. Thả event, đo commitToVisibleDelay của đường đọc eventual
6. Cố tình giữ loader v7 chạy qua lúc commit v8 để tìm race
```

Đây là kiểm thử chức năng theo hợp đồng của hệ thống tự thiết kế. API `minVersion` chỉ là ví dụ; cần triển khai và định nghĩa rõ ý nghĩa nếu muốn sử dụng.

## 16. Bảng lựa chọn thiết kế cho từng loại dữ liệu

| Loại dữ liệu / thao tác | Hợp đồng nên xem xét | Đường đọc/ghi gợi ý | Rủi ro cần quản lý |
| --- | --- | --- | --- |
| Mô tả và ảnh sản phẩm | Eventual + giới hạn độ mới | Cache-aside/read-through, TTL, invalidation | Event mất, cache cũ trên các instance |
| Danh mục có người biên tập | Read-your-writes cho người sửa; eventual cho người xem | Min-version sau ghi; cache cho người xem | Session/version propagation |
| Gợi ý cá nhân hóa | Eventual, có thể stale có hạn | Cache ngắn, refresh-ahead có kiểm soát | Kích thước lớn, churn và làm mới thất bại |
| Giá hiển thị | Eventual có SLO độ mới cụ thể | Cache + version/invalidation | Khác với giá dùng để chốt đơn |
| Giá chốt đơn / thanh toán | Kiểm tra nguồn tại bước quyết định | Transaction/đọc nguồn có thẩm quyền | Không dựa trên giá cache để quyết định |
| Tồn kho khi đặt đơn | Invariant nguyên tử tại nguồn | Conditional update hoặc transaction phù hợp | Oversell nếu chỉ đọc từ cache |
| Quyền truy cập nhạy cảm | Freshness/consistency nghiêm ngặt | Xác minh nguồn hoặc fail closed theo policy | Quyền bị thu hồi nhưng cache chưa cập nhật |

Chỉ dùng strong consistency khi nghiệp vụ cần không có nghĩa **bỏ cache toàn bộ hệ thống**. Có thể cache dữ liệu hiển thị eventual và dùng đường đọc/ghi mạnh tại **điểm quyết định**, nhờ đó tối ưu tải mà không đánh đổi invariant.

## 17. Những hiểu lầm thường gặp

**Hiểu lầm 1: “TTL 30 giây nghĩa là dữ liệu chắc chắn không cũ quá 30 giây.”** Không hoàn toàn. Replica lag, refresh từ nguồn cũ, loader race và chính sách stale có thể làm thời gian hội tụ dài hơn. TTL cũng không ngăn dữ liệu cũ trong khoảng còn hạn.

**Hiểu lầm 2: “Ghi DB rồi DEL Redis là strong consistency.”** Hai hệ thống không chung transaction mặc định; có cửa sổ sau commit, invalidation thất bại và loader ghi muộn.

**Hiểu lầm 3: “Outbox mang lại giao dịch nguyên tử DB + cache.”** Outbox bảo vệ ý định đồng bộ, hỗ trợ phục hồi eventual; cache vẫn cập nhật sau commit.

**Hiểu lầm 4: “Read-through luôn nhất quán hơn cache-aside.”** Khác biệt chính là vị trí loader, không phải bảo đảm consistency. Cả hai có thể trả snapshot cũ khi hit.

**Hiểu lầm 5: “Có version là đã linearizable.”** Version chỉ phát huy khi có nguồn version tin cậy, quy tắc so sánh atomically và read path kiểm tra theo guarantee.

**Hiểu lầm 6: “Redis là một server chung, nên các Caffeine L1 cũng tự đồng bộ.”** L1 trong từng JVM độc lập; cần event/TTL/version guard hoặc bypass.

**Hiểu lầm 7: “Nhất quán cuối cùng đồng nghĩa mọi dữ liệu cũ đều chấp nhận được.”** Chỉ các loại dữ liệu và khoảng chậm được quy định trong hợp đồng mới hợp lệ.

**Hiểu lầm 8: “Strong consistency có nghĩa dùng transaction read-committed là đủ.”** Isolation level của DB và toàn bộ luồng cache/client phải được đánh giá riêng; invariant nhiều key có yêu cầu giao dịch riêng.

**Hiểu lầm 9: “Trả stale khi nguồn lỗi luôn tốt cho availability.”** Với quyết định tài chính và quyền truy cập, đó có thể là phản hồi không hợp lệ; có lúc phải từ chối để giữ correctness.

## 18. Câu hỏi tự kiểm tra

**Câu 1.** DB commit `v8` thành công, Redis còn `v7`. Một request đọc bắt đầu sau commit nhưng hit Redis trả `v7`. Điều này vi phạm bảo đảm nào?

*Gợi ý:* Vi phạm yêu cầu tuyến tính hóa/đọc thấy ghi đã hoàn tất nếu endpoint đã hứa bảo đảm đó; có thể vẫn hợp lệ với eventual consistency trong cửa sổ cho phép.

**Câu 2.** Tại sao `@CacheEvict` sau khi ghi DB không tự biến đường đọc thành strong consistency?

*Gợi ý:* Không có commit nguyên tử giữa DB và cache; còn timeout, trễ event, các instance khác và loader ghi muộn.

**Câu 3.** Client vừa ghi `v12` và gửi `minVersion=12` khi đọc lại. Cache trả `v11`. Service nên làm gì?

*Gợi ý:* Không trả `v11` nếu hợp đồng read-your-writes; đọc nguồn đủ mới hoặc phản hồi theo nhánh lỗi/deadline đã định nghĩa.

**Câu 4.** Client đã thấy `v12` rồi request tiếp theo qua một JVM khác nhận `v11`. Bảo đảm nào bị vi phạm?

*Gợi ý:* Monotonic reads, nếu hệ thống đã cam kết đọc không lùi phiên bản.

**Câu 5.** Invalidation event `E9` được xử lý trước `E8`. Tại sao cập nhật cache bằng payload event mà không so version là nguy hiểm?

*Gợi ý:* Event v8 đến muộn có thể ghi đè v9; cần version guard atomically hoặc chuyển sang invalidation theo thiết kế.

**Câu 6.** Có thể dùng cache eventual cho trang mô tả sản phẩm nhưng không cho bước trừ tồn kho trong cùng ứng dụng không?

*Gợi ý:* Có. Mỗi endpoint có hợp đồng nhất quán riêng; quyết định tồn kho cần invariant atomically tại nguồn.

**Câu 7.** TTL 60 giây, nhưng loader luôn đọc từ replica trễ 2 phút. Hệ thống có chắc đạt SLO “bản cập nhật hiện lên trong 60 giây” không?

*Gợi ý:* Không. TTL chỉ làm key hết hạn; bản tải lại có thể vẫn cũ nếu nguồn đọc chưa hội tụ.

**Câu 8.** Redis gặp lỗi và một bản cache giá chốt đơn cũ vẫn được trả HTTP 200. Đó có phải thành công về availability không?

*Gợi ý:* Không, nếu hợp đồng cấm dùng bản cũ tại bước chốt; phải xử lý theo nguồn có thẩm quyền hoặc từ chối/hoãn.

## Ghi nhớ

**Nhất quán mạnh** đòi hỏi các lượt đọc/ghi tuân thủ một thứ tự và phạm vi bảo đảm rõ ràng; với yêu cầu kiểu linearizability, một lượt đọc bắt đầu sau khi ghi thành công không được quay lại phiên bản cũ của cùng đối tượng. **Nhất quán cuối cùng** cho phép các bản cache lệch nhau tạm thời, nhưng cần cơ chế truyền thay đổi, retry, refresh/reconciliation để thật sự hội tụ; bản thân nó không hứa thời gian hội tụ cố định. Read-your-writes, monotonic reads và bounded staleness có thể là những hợp đồng trung gian hữu ích.

Trong **DATA_CACHING**, Caffeine, Redis, Spring Cache, TTL, eviction và invalidation chủ yếu là công cụ tổ chức bản sao và tối ưu tải, **không tự tạo bảo đảm nhất quán xuyên database–cache–client**. Hãy chọn guarantee theo từng thao tác, giữ invariant quan trọng tại nguồn có thẩm quyền, dùng version và phối hợp đúng phạm vi khi cần, đồng thời đo **commit-to-visible delay, stale rate, p95/p99, origin QPS và tài nguyên**. Cache chỉ thực sự có giá trị khi tăng tốc mà không làm sai hợp đồng nghiệp vụ.
