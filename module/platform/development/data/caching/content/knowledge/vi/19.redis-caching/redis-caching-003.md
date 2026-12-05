# Ghi giá trị kèm TTL trong một thao tác

> **Học phần:** DATA_CACHING · **Chương:** Redis cho cache

Khi lưu một bản sao dữ liệu vào Redis, ứng dụng thường muốn đồng thời thực hiện hai việc: **ghi giá trị** và **đặt thời hạn tồn tại (TTL)**. Nếu ghi giá trị trước rồi mới gọi lệnh hết hạn, hệ thống tạo ra một khoảng thời gian mà key đã có dữ liệu nhưng **chưa được gắn TTL như mong muốn**. Chỉ cần ứng dụng crash, mất kết nối hoặc một writer khác xen vào giữa hai lệnh, key có thể tồn tại quá lâu, bị cập nhật TTL sai hoặc phục vụ dữ liệu cũ.

Redis cho phép ghi **String value và thời hạn trong cùng một lệnh**:

~~~redis
SET course-public:v3:t17:vi:id735 "{\"id\":735,\"version\":42}" EX 120
~~~

Ở đây, `EX 120` yêu cầu key hết hạn sau 120 giây tính từ lúc Redis xử lý lệnh, và việc cập nhật giá trị cùng thời hạn là **một thao tác nguyên tử trong Redis**. Các client khác không quan sát được trạng thái trung gian “giá trị mới đã được SET nhưng TTL chưa được đặt” của **chính lệnh đó**.

Điều này giải quyết một lớp lỗi rất cụ thể, **không** có nghĩa Redis và database tham gia cùng transaction, giá trị chắc chắn mới nhất, replica đã đồng bộ, hay key không thể bị eviction trước TTL. Trong module **DATA_CACHING**, ta dùng khả năng này để giảm độ trễ và tải nguồn, đồng thời kiểm soát **tính đúng đắn, độ mới và dung lượng**. Bài học đi từ cú pháp `SET EX/PX`, các lựa chọn `NX/XX/KEEPTTL`, Java/Spring Data Redis, đến TTL jitter, invalidation, concurrency, Redis Cluster, đo lường và bài tập.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích vì sao `SET key value` rồi `EXPIRE key seconds` là một **quy trình hai lệnh không nguyên tử**.
2. Sử dụng `SET key value EX seconds` và `SET key value PX milliseconds` để ghi value và TTL trong một lệnh.
3. Phân biệt TTL tương đối (`EX`/`PX`) với thời điểm hết hạn tuyệt đối (`EXAT`/`PXAT`).
4. Nắm hành vi cập nhật key hiện có, `NX`, `XX`, `KEEPTTL` và khác biệt giữa “ghi có thời hạn” với “giữ TTL cũ”.
5. Sử dụng `StringRedisTemplate`/`ValueOperations` và Spring Cache để cấu hình ghi value có TTL hợp lý.
6. Kiểm tra TTL qua `TTL`/`PTTL`, nhận biết key không có TTL và key đã mất.
7. Phân biệt nguyên tử ở Redis với nguyên tử giữa Redis–database, version fencing, after-commit invalidation và chống cache stampede.
8. Thiết kế ca thử crash/concurrency, timeout, negative cache, replica lag, eviction và đo Redis memory, stale age, p95/p99, source QPS.

## 2. Vì sao cache cần ghi kèm TTL?

Một API đọc metadata khóa học từ PostgreSQL và đưa kết quả vào Redis:

~~~text
Client -> API -> Redis GET course:735
                  |
                  +-- HIT: trả value còn hợp lệ
                  |
                  +-- MISS: đọc DB -> cache value -> trả kết quả
~~~

Nếu value là bản sao của nguồn dữ liệu có thể đổi, Redis không nên giữ bản sao đó vô hạn. **TTL** tạo một mức giới hạn tồn tại vật lý của entry, giảm bộ nhớ giữ lâu và tạo đường nạp lại dữ liệu khi entry không còn.

Giả sử metadata khóa học được phép có TTL vật lý tối đa hai phút sau lần nạp thành công:

~~~text
cacheKey = course-public:v3:tenant=17:locale=vi:id=735
value = CourseView(id=735, title="Thiết kế cache", sourceVersion=42)
ttl = 120 seconds
~~~

Yêu cầu của thao tác ghi không chỉ là “lưu version 42”, mà còn là:

> Nếu Redis chấp nhận bản sao version 42 theo policy, bản sao đó **phải có thời hạn**, và không được xuất hiện qua một bước ghi tạm không có TTL.

### 2.1. TTL vật lý khác độ mới nghiệp vụ

TTL trả lời: “Redis còn giữ hoặc còn cho đọc key bao lâu theo đồng hồ hết hạn của nó?”. Một hợp đồng freshness trả lời: “Dữ liệu có còn **được phép phục vụ** sau khi nguồn thay đổi, quyền bị thu hồi hoặc hard cutoff đã tới không?”.

| Khái niệm | Trả lời câu hỏi | Có được bảo đảm bằng `SET EX`? |
| --- | --- | --- |
| **Ghi value và TTL nguyên tử** | Value mới có đi kèm thời hạn ngay khi ghi? | **Có**, cho một Redis String key |
| **TTL vật lý** | Key được đặt mốc hết hạn nào? | **Có**, theo tham số lệnh |
| **Không bị eviction sớm** | Key luôn tồn tại đủ TTL? | **Không**; maxmemory/eviction có thể xóa sớm |
| **Nguồn dữ liệu đủ mới** | Value có phải phiên bản đã commit cần đọc? | **Không** |
| **Read-your-writes** | Người vừa ghi có thấy version mới ngay? | **Không**, phải có hợp đồng khác |
| **Atomic với DB transaction** | Redis put và DB commit cùng thành công/thất bại? | **Không** |
| **Chống stale fill** | Loader cũ có bị chặn ghi sau invalidation? | **Không**, phải kiểm soát version/generation |

Do đó `SET EX` là **nền tảng đúng cho thao tác lưu bản sao có thời hạn**, nhưng chưa phải một giải pháp cache consistency hoàn chỉnh.

## 3. Vấn đề của hai lệnh SET rồi EXPIRE

Một triển khai dễ thấy:

~~~redis
SET course:735 "version=42"
EXPIRE course:735 120
~~~

Trông có vẻ đơn giản, nhưng đó là **hai lệnh riêng**. Redis thực thi mỗi lệnh đơn lẻ nguyên tử, chứ **không** tự gộp toàn bộ chuỗi thành một đơn vị giao dịch.

### 3.1. Tiến trình dừng giữa hai lệnh

~~~mermaid
sequenceDiagram
    participant API as API instance A
    participant Redis
    participant Crash as Process / network failure
    API->>Redis: SET K value_v42
    Redis-->>API: OK
    API->>Crash: Crash trước EXPIRE
    Note over Redis: K tồn tại nhưng không có TTL mới
    Note over Redis: Một cache entry có thể tồn tại quá lâu
~~~

Nếu key chưa có TTL từ trước, sau khi `SET` thành công nó có thể trở thành key **không có expiry**. Trường hợp này nguy hiểm hơn một cache miss: mọi request tiếp theo có thể liên tục hit một bản sao cũ mà hệ thống tưởng chỉ tồn tại 120 giây.

### 3.2. Người đọc xen vào giữa hai lệnh

~~~text
T0 Writer A: SET K v42
T1 Reader B: GET K -> v42
T2 Writer A: EXPIRE K 120
~~~

Tại T1, reader đã thấy value mới **trước khi thời hạn được đặt**. Nếu Redis key vốn có TTL cũ, `SET` thông thường còn **xóa TTL cũ** trước khi đến bước `EXPIRE` mới. Một lệnh đơn `SET ... EX` loại bỏ khoảng trống này.

### 3.3. Hai writer làm TTL lệch khỏi value

~~~text
Writer A: SET K v42
Writer B: SET K v43
Writer B: EXPIRE K 30
Writer A: EXPIRE K 300

Kết quả: value v43 nhưng TTL 300 giây từ policy của writer A.
~~~

Đây là race quan trọng: `EXPIRE` không gắn với “value do chính writer A vừa ghi”. Một writer cũ có thể áp TTL lên value của writer mới. Gộp **mỗi lần write** thành `SET K value EX ttl` loại bỏ sự tách rời giữa value và thời hạn **trong từng lần ghi**.

Tuy nhiên, nếu A đã tải **v42 cũ** và thực hiện `SET K v42 EX 300` **sau** `SET K v43 EX 30` của B, Redis vẫn có thể giữ v42. Cần phân biệt:

- **TTL/value atomicity:** một lần write đặt value cùng TTL, không có trạng thái trung gian.
- **Version ordering:** writer không được ghi lùi version mới đã xuất hiện.

`SET EX` giải quyết yêu cầu thứ nhất, **không tự giải quyết yêu cầu thứ hai**.

## 4. Giải pháp chính: SET key value EX seconds

Cú pháp phổ biến:

~~~redis
SET key value EX seconds
~~~

Ví dụ:

~~~redis
SET course-public:v3:t17:vi:id735 "{\"id\":735,\"version\":42}" EX 120
GET course-public:v3:t17:vi:id735
TTL course-public:v3:t17:vi:id735
~~~

Nếu SET thành công, Redis trả `OK`, value được ghi và key được gắn thời hạn 120 giây. Không có yêu cầu gửi thêm một lệnh `EXPIRE` riêng.

### 4.1. Hình dung thao tác nguyên tử

~~~mermaid
sequenceDiagram
    participant A as Writer A
    participant Redis
    participant B as Reader B
    A->>Redis: SET K v42 EX 120
    Note over Redis: Thay value + đặt TTL trong một lệnh
    Redis-->>A: OK
    B->>Redis: GET K
    Redis-->>B: v42 (nếu chưa expired)
    B->>Redis: PTTL K
    Redis-->>B: Thời gian còn lại > 0 ms
~~~

Sơ đồ cho thấy trạng thái sau lệnh thành công; không ngụ ý `GET` và `PTTL` là một snapshot nguyên tử khi gọi tách rời. Một writer khác có thể cập nhật key **giữa hai lệnh đọc**.

### 4.2. Một thao tác có nghĩa gì?

“Một thao tác” ở đây là **một Redis command được xử lý trên server**, không chỉ là một phương thức Java có hai lệnh mạng ẩn phía trong. Để kiểm chứng, cần kiểm tra Redis command mà client thực sự gửi, không chỉ dựa vào tên method `putWithTtl()` do dự án tự viết.

### 4.3. Điều kiện biên của EX

- `EX` dùng **số giây nguyên dương**.
- Redis áp expiry tại thời điểm thực thi lệnh; TTL là giới hạn gần đúng theo clock Redis, không phải timer bên HTTP client.
- `EX 0` hoặc giá trị âm không phải TTL hợp lệ cho `SET EX`; nếu entry không còn được phép lưu, chọn `DEL`/invalidate hoặc bỏ qua cache put theo policy.
- Nếu `SET` cập nhật key đã tồn tại, value và TTL mới **thay thế** value/TTL trước đó.
- Nếu Redis phải evict do memory pressure, key có thể biến mất **trước** hạn vừa đặt.

## 5. PX: khi độ chính xác mili giây thực sự cần thiết

`PX` đặt thời hạn tính theo **mili giây**:

~~~redis
SET one-time-view:v1:t17:id735 "temporary" PX 1500
PTTL one-time-view:v1:t17:id735
~~~

Lệnh trên yêu cầu key có thời gian sống khoảng **1.500 ms**, trước khi xét network delay, scheduler, clock và thời điểm kiểm tra.

| Tùy chọn | Đơn vị | Ví dụ | Khi phù hợp |
| --- | --- | --- | --- |
| `EX` | Giây | `EX 120` | TTL nghiệp vụ theo giây/phút |
| `PX` | Mili giây | `PX 1500` | Lease ngắn, giá trị tạm, deadline nhỏ |

Không nên dùng PX chỉ vì nghĩ “mili giây luôn nhanh hơn”. Đơn vị nhỏ hơn không khiến thao tác nhanh hơn hoặc chính xác tuyệt đối ở phía client. Chọn theo độ phân giải chính sách thực cần.

### 5.1. Chuyển Duration sang Redis TTL

Trong Java, dùng `Duration` để tránh lẫn đơn vị:

~~~java
Duration ttl = Duration.ofSeconds(120);
// API client phù hợp có thể chuyển ttl thành EX hoặc PX
// tùy phương thức, phiên bản và độ chính xác.
~~~

Phải xử lý `Duration.ZERO`, duration âm và số thời gian nhỏ hơn độ phân giải hỗ trợ. Đừng ép `duration.toSeconds()` rồi ghi `EX 0` khi TTL hợp lệ theo business là 500 ms.

### 5.2. Hãy đo thời hạn còn lại, không so bằng đồng hồ HTTP

`PTTL` trả thời gian còn lại theo ms. Nếu lệnh SET hoàn thành và client ngay sau đó gọi PTTL, giá trị thường **nhỏ hơn** TTL ban đầu do thời gian đã trôi qua. Trong test, không assert “PTTL phải bằng đúng 1500”; dùng một khoảng hợp lý và test TTL semantics.

## 6. EXAT và PXAT: thời điểm hết hạn tuyệt đối

Đôi khi mọi bản sao của một đợt dữ liệu phải hết hạn cùng một mốc, thay vì “120 giây sau khi từng instance ghi”. Redis hỗ trợ tùy chọn hết hạn tuyệt đối:

~~~redis
SET campaign:v2:t17:banner "value" EXAT 1893456000
SET campaign:v2:t17:banner "value" PXAT 1893456000000
~~~

`EXAT` nhận Unix timestamp theo giây; `PXAT` theo mili giây. Hai lệnh trong ví dụ **thay thế nhau**, không dùng liên tiếp cho cùng một giá trị nếu không có lý do. Các timestamp chỉ minh họa cú pháp; ứng dụng phải tính deadline theo yêu cầu cụ thể.

### 6.1. Khi nào dùng absolute expiry?

- Quy tắc nghiệp vụ có hạn chót chung, chẳng hạn chương trình kết thúc lúc 23:59.
- Entry được tính từ nguồn ở một thời điểm nhưng **chỉ được giữ tới hard cutoff** đã biết.
- Các instance ghi lại cùng value vào các thời điểm khác nhau nhưng không được kéo dài mốc hết hạn.

### 6.2. Bẫy đồng hồ và timezone

Unix timestamp đại diện thời điểm UTC, **không phải chuỗi giờ địa phương**. Nếu client tạo timestamp từ giờ local sai timezone hoặc clock bị lệch, key có thể hết hạn quá sớm/quá muộn.

Một `EXAT` nằm trong quá khứ/đã hết hiệu lực sẽ không tạo “TTL dương”; ứng dụng cần kiểm tra deadline trước khi ghi. Với giới hạn độ mới nghiêm ngặt, nên có metadata nguồn như `hardExpiresAt` và policy đọc để đối chiếu, không coi một expiry tuyệt đối là kiểm chứng quyền/phiên bản dữ liệu.

## 7. Cập nhật key hiện có: SET thường xóa TTL cũ

Giả sử Redis đang lưu:

~~~redis
SET course:735 "v42" EX 120
TTL course:735
~~~

Sau đó ứng dụng viết:

~~~redis
SET course:735 "v43"
TTL course:735
~~~

Lệnh `SET` **không có tùy chọn hết hạn** thường làm **mất TTL trước đó**. Khi kiểm tra, `TTL` trả `-1` nếu key tồn tại nhưng không còn expiry. Đây là một lỗi cache phổ biến: chỉ một nhánh update quên TTL cũng đủ khiến entry tồn tại không thời hạn.

### 7.1. Thay value và đặt TTL mới

~~~redis
SET course:735 "v43" EX 120
~~~

Mỗi lần cập nhật thành công tạo một thời hạn mới. Điều này phù hợp khi value vừa được **tải/xác minh từ nguồn** và policy muốn TTL mới tính từ thời điểm ghi.

### 7.2. Thay value nhưng giữ thời hạn cũ

~~~redis
SET course:735 "v43" KEEPTTL
~~~

`KEEPTTL` yêu cầu giữ TTL hiện có của key thay vì xóa nó. Đây là **một hành vi khác** với đặt TTL mới. Lưu ý quan trọng:

- Nếu key trước đó **không có TTL**, `KEEPTTL` không biến nó thành key có TTL.
- Nếu key **chưa từng tồn tại**, dùng `SET ... KEEPTTL` không tự tạo hạn mới.
- Nếu value mới được chứng minh đủ mới và policy muốn một cửa sổ mới, `EX`/`PX` có thể phù hợp hơn.
- `KEEPTTL` không dùng đồng thời với `EX`/`PX`/`EXAT`/`PXAT` trong cùng lệnh.

Đừng dùng `KEEPTTL` như biện pháp chữa mọi lỗi expiry: nó chỉ giữ trạng thái TTL hiện tại, kể cả khi trạng thái đó **đã sai**.

### 7.3. Khác biệt giữa TTL trượt và TTL cố định

Nếu mỗi GET hoặc mỗi cập nhật không cần thiết đều đặt TTL mới, key nóng có thể tồn tại mãi. Với dữ liệu nguồn có **hard freshness budget** 120 giây, kéo dài Redis expiry theo tần suất truy cập có thể vượt giới hạn đó.

~~~text
Nguồn nạp lúc 09:00 -> hard cutoff 09:02
09:01:50 một routine vô tình SET lại same value EX 120
=> Redis có thể giữ bản 09:00 tới 09:03:50 nếu không check policy.
~~~

Giữ `loadedAt`/`hardExpiresAt` và giới hạn physical TTL theo thời gian còn lại, thay vì “hit rồi gia hạn vô hạn”. Có thể dùng absolute expiry khi có deadline chung.

## 8. NX và XX: điều kiện tồn tại đi kèm TTL

`SET` hỗ trợ một số tùy chọn điều kiện:

~~~redis
SET course:735 "v42" NX EX 120
SET course:735 "v43" XX EX 120
~~~

- **`NX`:** chỉ ghi nếu key **chưa tồn tại**.
- **`XX`:** chỉ ghi nếu key **đã tồn tại**.
- Khi điều kiện thỏa, value + TTL được cập nhật trong **cùng một lệnh**.
- Khi điều kiện **không thỏa**, value và TTL hiện có không bị thay đổi bởi lần gọi đó.

Các tùy chọn có thể đặt theo thứ tự được Redis chấp nhận; điều quan trọng là dùng cú pháp `SET` hợp lệ từ client/driver.

### 8.1. Những điều NX không bảo đảm

`NX` hữu ích để tránh hai writer đều ghi nếu chỉ muốn winner đầu tiên tạo key, nhưng nó không tự biết **sourceVersion**:

~~~text
T0 Loader A đọc replica v41.
T1 Writer commit primary v42 và invalidate cache.
T2 A SET K v41 NX EX 120 -> thành công vì key đang trống.
T3 Loader B đọc v42, SET K v42 NX EX 120 -> thất bại.
~~~

Kết quả: **bản cũ v41 có thể chiếm key**. `NX` là điều kiện **key có tồn tại hay không**, không phải điều kiện “incoming value mới hơn”.

### 8.2. Những điều XX không bảo đảm

`XX` tránh tạo key mới khi key chưa tồn tại nhưng vẫn có thể ghi đè **value mới hơn đang tồn tại**. Nếu A ghi v41 bằng `XX EX` sau B ghi v42, Redis không tự so hai phiên bản. Với dữ liệu cần ordering, phải bổ sung version-aware conditional write.

### 8.3. TTL khi điều kiện không thỏa

Giả sử:

~~~redis
SET K "v42" EX 120
SET K "v41" NX EX 600
TTL K
~~~

Lần `NX` sau không ghi vì K tồn tại. TTL của K **không trở thành 600 giây**. Đừng ghi metric “refreshed TTL thành công” chỉ vì client đã gửi một lệnh có `EX`; phải kiểm tra **kết quả điều kiện**.

## 9. Các lệnh liên quan: SETEX, PSETEX, GETEX, EXPIRE

Redis còn có những lệnh khác cần phân biệt.

| Lệnh | Chức năng | Ghi chú |
| --- | --- | --- |
| `SET K V EX 120` | Ghi String value và TTL tương đối | **Lựa chọn chính** cho cache write đơn giản |
| `SET K V PX 1500` | Ghi String value và TTL mili giây | Hợp cho TTL ngắn |
| `SETEX K 120 V` | Ghi value có expiry theo giây | Lệnh lịch sử, có thể dùng nhưng `SET EX` linh hoạt hơn |
| `PSETEX K 1500 V` | Ghi value có expiry theo mili giây | Tương tự ở đơn vị ms |
| `EXPIRE K 120` | Đặt TTL cho **key đã tồn tại** | Riêng lẻ không ghi value |
| `PEXPIRE K 1500` | Đặt TTL ms cho key hiện có | Riêng lẻ không ghi value |
| `GETEX K EX 120` | Đọc value và điều chỉnh expiration | Có thể tạo **sliding TTL**; khác ghi value |
| `SET K V KEEPTTL` | Thay value, giữ expiry hiện có | Có thể giữ cả trạng thái không có TTL |

`SETEX` và `PSETEX` bản thân cũng ghi value và expiry trong một lệnh; chúng không phải ví dụ của race `SET` rồi `EXPIRE`. Trong code mới, `SET ... EX/PX` thường dễ kết hợp `NX`/`XX` và các tùy chọn khác hơn.

### 9.1. GETEX không thay SET EX

`GETEX` có thể kéo dài thời gian sống khi **đọc**, thích hợp với một số cache sliding-expiration. Nhưng với dữ liệu cần giới hạn tuổi tối đa từ lần nạp nguồn, gia hạn trên mọi GET có thể làm stale sống quá lâu. Thời gian còn lại phải bị chặn bởi business hard cutoff.

## 10. Kiểm tra TTL: TTL, PTTL, không có và không hết hạn

Các lệnh:

~~~redis
SET ttl-demo "ok" EX 60
TTL ttl-demo
PTTL ttl-demo
GET ttl-demo
~~~

Ý nghĩa giá trị trả về:

| Giá trị | `TTL` | `PTTL` |
| --- | --- | --- |
| Số nguyên không âm | Số **giây** còn lại | Số **mili giây** còn lại |
| `-1` | Key tồn tại nhưng **không có expiry** | Tương tự |
| `-2` | Key **không tồn tại** (có thể đã hết hạn/evicted/xóa) | Tương tự |

`TTL` có độ phân giải giây và làm tròn theo cách Redis triển khai; không mong đúng 60 sau khi đã có network round trip. `PTTL` thích hợp cho test chính xác hơn, nhưng thời gian vẫn trôi và các request đồng thời có thể thay key.

### 10.1. Kiểm tra một entry chưa có expiry

~~~redis
SET ttl-demo "unbounded"
TTL ttl-demo
~~~

Nếu key còn tồn tại, `TTL` trả `-1`. Đây là tín hiệu giám sát đáng chú ý đối với namespace cache mà **mọi entry bắt buộc có TTL**.

### 10.2. Không dùng GET + PTTL tách rời như transaction

~~~text
Reader: GET K -> v42
Writer: SET K v43 EX 120
Reader: PTTL K -> 120s gần đầy
~~~

Reader có thể kết hợp **value v42** với **TTL của v43** nếu hai lệnh đọc không cùng snapshot. Muốn đọc metadata/value nhất quán, có thể lưu thời hạn logic **cùng envelope value**, hoặc dùng Redis script/transaction phù hợp khi thực sự cần atomic read. Pipeline chỉ giảm round trip, **không** tạo snapshot atomic giữa các lệnh.

## 11. Spring Data Redis: ghi value với Duration

Trong ứng dụng Spring Boot, `StringRedisTemplate` là lựa chọn rõ ràng khi value đã được serialize thành String:

~~~java
import java.time.Duration;
import org.springframework.data.redis.core.StringRedisTemplate;

public final class CourseCacheWriter {
    private final StringRedisTemplate redis;

    public CourseCacheWriter(StringRedisTemplate redis) {
        this.redis = redis;
    }

    public void put(String key, String serializedValue) {
        Duration ttl = Duration.ofSeconds(120);
        redis.opsForValue().set(key, serializedValue, ttl);
    }
}
~~~

`ValueOperations.set(key, value, Duration)` yêu cầu ghi value với timeout trong cùng thao tác của Redis driver, thay vì code ứng dụng gửi `set(key,value)` rồi `expire(key,ttl)` riêng. Tùy phiên bản Spring Data Redis/driver và độ phân giải, wire command tương ứng có thể dùng `SET ... EX` hoặc `PX`; nên xác minh tại tầng client nếu bạn cần biết cú pháp chính xác cho tracing/audit.

### 11.1. Tạo mới có TTL bằng setIfAbsent

~~~java
Boolean created = redis.opsForValue().setIfAbsent(
    key,
    serializedValue,
    Duration.ofSeconds(120)
);

if (Boolean.TRUE.equals(created)) {
    // Key đã được tạo với expiry.
} else {
    // Có thể key đã tồn tại; tùy context/client, kết quả có thể null.
}
~~~

Trong chế độ transaction/pipelining của một số API Spring Data Redis, return type boxed có thể `null` do kết quả chưa được lấy ngay. Vì vậy không dùng `if (created)` gây unboxing `NullPointerException` mà không xét context. Với logic phải biết winner ngay, nên dùng đường đồng bộ phù hợp và cấu hình transaction rõ.

**Không nhầm:** `setIfAbsent(..., ttl)` tương đương **có điều kiện tồn tại**, không tự so sourceVersion. Với invalidation vừa xảy ra, loader cũ vẫn có thể thắng trước.

### 11.2. Cách viết dễ sai

~~~java
redis.opsForValue().set(key, serializedValue);
redis.expire(key, Duration.ofSeconds(120));
~~~

Đây vẫn là **hai lệnh** ở lớp ứng dụng nếu không có transaction/script/server-side batching đặc biệt. Việc cùng nằm trong một method Java hoặc một `try` block **không làm chúng nguyên tử**.

### 11.3. Validate TTL trước khi gọi Redis

~~~java
static Duration validateCacheTtl(Duration ttl) {
    if (ttl == null || ttl.isZero() || ttl.isNegative()) {
        throw new IllegalArgumentException("Cache TTL must be positive");
    }
    return ttl;
}
~~~

Giới hạn maximum TTL/overflow và ý nghĩa TTL ngắn hơn một mili giây còn tùy business/client. Có thể chọn **không cache** khi thời gian hợp lệ còn lại không đủ, thay vì ném lỗi cho request đọc dữ liệu nguồn đã thành công.

## 12. Spring Cache: cấu hình TTL cho @Cacheable

Nếu dùng `@Cacheable` với Redis cache manager, cấu hình expiry tại provider:

~~~java
import java.time.Duration;
import org.springframework.context.annotation.Bean;
import org.springframework.data.redis.cache.RedisCacheConfiguration;

@Bean
RedisCacheConfiguration defaultCourseCacheConfig() {
    return RedisCacheConfiguration.defaultCacheConfig()
        .entryTtl(Duration.ofSeconds(120))
        .disableCachingNullValues();
}
~~~

Đoạn code trên chỉ **tạo một cấu hình**. Ứng dụng phải gắn nó vào `RedisCacheManager` phù hợp, theo namespace/cache name thực, và kiểm tra serializer. Không suy rằng chỉ khai báo một bean tên bất kỳ thì mọi cache tự áp TTL.

### 12.1. @Cacheable là read-through ở mức annotation

~~~java
@Cacheable(
    cacheNames = "coursePublicV3",
    key = "#tenantId + ':' + #locale + ':' + #courseId"
)
public CourseView getPublic(
        long tenantId, String locale, long courseId) {
    return repository.loadPublicView(tenantId, courseId, locale);
}
~~~

Khi có cache hit, method có thể không được gọi; khi miss, result được cache bằng provider và TTL đã cấu hình. Nhưng `@Cacheable` không tự tạo single-flight xuyên cluster, version fencing, after-commit guarantee hay cache key chứa tenant nếu code viết thiếu.

### 12.2. TTL cache name khác với TTL của từng loại value

Một cache name có thể chứa nhiều kiểu value nhưng cùng policy TTL — điều đó không phải lúc nào cũng phù hợp. Redis Cache configuration có thể hỗ trợ TTL per-entry theo phiên bản/provider và cách cấu hình; khi cần **hard deadline cá thể** theo value, có thể dùng Redis API trực tiếp hoặc cache policy đã được kiểm chứng.

Đừng tự đưa `NOT_FOUND` và positive value vào cùng cache TTL 120 giây khi negative sentinel chỉ nên sống 10 giây. Và không dùng `disableCachingNullValues()` như bằng chứng rằng negative caching đã được thiết kế — null và confirmed NOT_FOUND là hai điều khác nhau.

### 12.3. Transaction không tự atomic với cache

`@Transactional` điều khiển transaction của nguồn theo transaction manager; Redis `SET EX` là atomic **trong Redis**, không phải một phần mặc định của transaction PostgreSQL. `@CachePut` trước commit có thể đưa value chưa commit vào cache; `@CacheEvict` trước commit có thể làm người đọc miss rồi nạp snapshot cũ. Cần chọn after-commit invalidation/transaction-aware cache hoặc outbox theo yêu cầu, đồng thời bảo vệ stale fill.

## 13. TTL jitter để tránh nhiều key hết hạn cùng lúc

Giả sử 50.000 key được nạp cùng lúc và tất cả nhận TTL 120 giây. Khi hết hạn, nhiều request trên nhiều key có thể cùng gây tải nguồn. Nếu freshness budget cho phép, phân tán TTL:

~~~text
baseTtlSeconds = 120
jitterSeconds  = randomInteger(0..20)
ttlSeconds     = baseTtlSeconds - jitterSeconds

=> TTL thực nằm trong 100..120 giây.
~~~

Với mỗi key:

~~~redis
SET course:735 "v42" EX 113
SET course:736 "v19" EX 105
SET course:737 "v7" EX 120
~~~

Chỉ dùng các dòng trên như ba ví dụ độc lập, không như một policy sẵn cho mọi khóa. Jitter giúp **nhiều key khác nhau** không hết hạn hoàn toàn cùng thời điểm; nó **không tự gộp request đồng thời cho một key nóng** khi key đó hết hạn.

### 13.1. Không vượt hard freshness budget

Nếu nghiệp vụ yêu cầu tuổi tối đa 120 giây, jitter `110..130 giây` có thể vi phạm ở nhánh 130. Chọn jitter **chỉ giảm** thời gian, hoặc đặt hard deadline logic độc lập. TTL vật lý có thể ngắn hơn budget để tăng an toàn, nhưng làm DB load thường xuyên hơn, nên cần đo.

### 13.2. Đừng đặt TTL mới theo mỗi cache hit

Nếu một job gọi `SET K sameValue EX 120` sau mỗi GET, cache thành **sliding expiration**, có thể giữ dữ liệu cũ mãi. Nếu cần giới hạn tuổi từ lần load nguồn, chỉ reset TTL khi **đã refresh hợp lệ**, và giữ `loadedAt` trong envelope.

## 14. Negative caching: cũng cần value + TTL nguyên tử

Với ID không tồn tại được nguồn **xác nhận đáng tin**, có thể lưu sentinel:

~~~redis
SET course-not-found:v1:t17:id9999 "CONFIRMED_NOT_FOUND" EX 10
~~~

Khi đó những request đến sau có thể nhận kết quả âm tính mà không đọc database trong 10 giây. Vì sentinel cũng là cache value, việc đặt TTL **trong cùng thao tác** giúp tránh negative cache tồn tại vô hạn.

### 14.1. Không nhầm lỗi nguồn với không có dữ liệu

~~~text
DB query thành công và không có dòng -> Có thể CONFIRMED_NOT_FOUND
DB timeout / 503 / mất kết nối       -> SOURCE_ERROR, không NOT_FOUND
Replica chưa replay CREATE          -> Kết quả 0 dòng có thể tạm thời
403 được API cố tình che bằng 404    -> Không được chia sẻ như not-found chung
~~~

Một cache negative sai có thể tiếp tục trả 404 sau khi database đã hồi phục hoặc sau khi bản ghi được tạo. Khi CREATE/RESTORE thành công, cần invalidate sentinel hoặc dùng policy read-your-writes bypass negative cache cũ.

### 14.2. TTL negative nên ngắn, nhưng không phải luôn bằng 10 giây

TTL 10 giây chỉ là minh họa. Chọn theo mức thay đổi của namespace, tải nguồn, yêu cầu người dùng thấy dữ liệu vừa tạo và chi phí false miss. Cần single-flight vì **100 request đồng thời trước khi sentinel được SET** vẫn có thể gây 100 lượt đọc DB.

## 15. Khi cần ghi Hash/List/Set kèm TTL

`SET ... EX` thao tác với **Redis String key**; nó không trực tiếp thay một thao tác `HSET`, `LPUSH` hoặc `SADD` và đặt TTL cho **toàn key** trong cùng cú pháp.

Ví dụ không nguyên tử:

~~~redis
HSET course-meta:735 title "Thiết kế cache" version "42"
EXPIRE course-meta:735 120
~~~

Nếu cần một đơn vị thao tác nguyên tử, có hai hướng phổ biến:

1. **`MULTI`/`EXEC`:** Redis thực thi chuỗi lệnh đã xếp hàng mà không xen kẽ lệnh từ client khác trong lúc EXEC; vẫn là nhiều subcommands và có semantics lỗi riêng.
2. **Lua script / Redis Functions:** thực hiện cập nhật cấu trúc và expiry trong một lần gọi server-side; phải kiểm soát các lỗi, key và logic thực tế.

### 15.1. Ví dụ MULTI/EXEC

~~~redis
MULTI
HSET course-meta:735 title "Thiết kế cache" version "42"
EXPIRE course-meta:735 120
EXEC
~~~

`MULTI/EXEC` đảm bảo các lệnh được thực thi liên tiếp như một transaction Redis đối với client khác, nhưng **không có rollback tự động** nếu một command trong EXEC báo lỗi khi chạy. Với một String value, dùng `SET ... EX` đơn giản hơn, ít cơ hội phát sinh lỗi/chế độ trạng thái cần xử lý.

### 15.2. Ví dụ Lua cho Hash và expiry

~~~lua
-- KEYS[1]: course hash key
-- ARGV[1]: title; ARGV[2]: version; ARGV[3]: TTL seconds
local ttl = tonumber(ARGV[3])
if ttl == nil or ttl <= 0 then
    return redis.error_reply("TTL must be positive")
end
redis.call("HSET", KEYS[1], "title", ARGV[1], "version", ARGV[2])
return redis.call("EXPIRE", KEYS[1], ttl)
~~~

Đây là script **đặt value và expiry ở một lần thực thi nguyên tử với các client khác**, không phải lệnh `SET EX`. Nó kiểm tra TTL trước khi ghi; trong script có nhiều lệnh, lỗi runtime phát sinh **sau khi đã ghi** không có rollback của các ghi trước. Nếu yêu cầu kiểm soát sourceVersion và delete/update giữa nhiều key, thiết kế cần bổ sung điều kiện/kiểm thử riêng.

### 15.3. Redis Cluster và script nhiều key

Khi Lua/transaction làm việc với nhiều key trong Redis Cluster, chúng phải đáp ứng ràng buộc **cùng hash slot** của Redis Cluster. Có thể dùng hash tag có chủ đích như `course:{t17:735}:data` và `course:{t17:735}:version`. Không gắn toàn bộ namespace vào một hash tag chung, vì như vậy tạo **hot slot**.

Nếu hệ thống chỉ lưu DTO dạng JSON/Protobuf có một Redis String value, dùng `SET ... EX/PX` thường dễ vận hành hơn làm nhiều `HSET`/`EXPIRE` với logic cập nhật phức tạp.

## 16. SET EX có ngăn stale fill không?

**Không.** Xét tình huống:

~~~mermaid
sequenceDiagram
    participant R as Loader R
    participant DB as Primary / replica
    participant W as Writer W
    participant Redis
    R->>DB: Đọc snapshot course v41
    DB-->>R: v41
    Note over R: Chưa SET, request bị chậm
    W->>DB: UPDATE và COMMIT v42
    W->>Redis: DEL key hoặc bump generation
    R->>Redis: SET key v41 EX 120
    Note over Redis: Value + TTL nguyên tử nhưng vẫn là v41 cũ
~~~

Không có khoảng trống giữa value và TTL, nhưng **nội dung** đã bị ghi lùi. Redis không biết v41 ra đời trước v42 nếu client chỉ gửi bytes.

### 16.1. Ba yêu cầu cần tách riêng

| Yêu cầu | Cơ chế | Không đủ để giải quyết |
| --- | --- | --- |
| Value và TTL ghi cùng lúc | `SET K V EX/PX` | So phiên bản DB |
| Không ghi đè version mới bằng version cũ | Atomic conditional put theo sourceVersion | Đảm bảo snapshot đủ mới khi key trống |
| Key trống sau invalidate không bị nạp từ replica cũ | MinVersion/commit watermark/primary hoặc generation có thẩm quyền | Chỉ dùng `NX` hoặc CAS với value đang tồn tại |

### 16.2. SourceVersion và generation

Một envelope:

~~~json
{
  "tenantId": 17,
  "courseId": 735,
  "sourceVersion": 42,
  "generation": 19,
  "loadedAt": "2026-01-12T09:00:00Z",
  "hardExpiresAt": "2026-01-12T09:02:00Z",
  "value": {
    "title": "Thiết kế cache"
  }
}
~~~

`sourceVersion` hỗ trợ so nội dung mới/cũ; `generation` giúp cô lập các cache entry thuộc vòng đời trước mutation; `loadedAt` và `hardExpiresAt` giúp tránh reset tuổi dữ liệu khi copy qua Redis L2 → Caffeine L1.

### 16.3. Atomic conditional store phức tạp hơn SET EX

Khi cần logic “chỉ ghi nếu incomingVersion không thấp hơn version hiện tại và generation chưa bị invalidated”, có thể dùng Lua/Redis Function hoặc `WATCH + MULTI/EXEC` tùy cơ chế. Kiểm tra và ghi phải đủ **nguyên tử** ở backend có thẩm quyền.

Đừng thực hiện:

~~~text
old = redis.GET(versionKey)
if incomingVersion >= old:
    redis.SET(valueKey, payload, EX 120)
~~~

Giữa `GET` và `SET` có thể có writer khác publish version mới. Hơn nữa, **khi key trống**, không có version trong cache để so. Đường đọc phải xác minh nguồn đáp ứng `minSourceVersion` hoặc generation có thẩm quyền; chỉ dùng CAS trên cache key trống vẫn có thể nạp dữ liệu replica cũ.

## 17. Ghi sau DB commit và sự kiện invalidation

Ví dụ command cập nhật khóa học:

~~~text
BEGIN DB TRANSACTION
  UPDATE course SET version = 43 WHERE id = 735
  INSERT outbox(CourseChanged, courseId=735, version=43)
COMMIT

Outbox publisher -> phát event
Consumer -> invalidate Redis và Caffeine L1 / bump generation
Reader mới -> load nguồn đủ mới -> SET value EX 120 nếu hợp lệ
~~~

Nếu không dùng outbox, cập nhật DB rồi evict Redis vẫn có thể gặp crash giữa hai bước; nếu evict trước commit, reader có thể nạp snapshot trước commit. Với outbox, intent event được ghi **cùng transaction DB**, cải thiện khả năng phát lại sau crash, nhưng vẫn có **độ trễ event** và khả năng duplicate. Redis `SET EX` không thay các bảo đảm đó.

### 17.1. Race giữa hai instance

Với API A và B đều dùng Redis chung:

~~~text
A tải course v42 từ replica.
B nhận event v43, invalidate key.
A SET key v42 EX 120.
B sau đó GET key -> v42.
~~~

Nội dung cần **version/generation fencing** và nguồn đọc đủ mới. Caffeine L1 của từng instance còn có thể giữ v42 ngay cả khi Redis đã DEL, nên phải fan-out local invalidation hoặc có policy kiểm tra phiên bản phù hợp.

### 17.2. Trường hợp cần nguồn mạnh

Với metadata công khai chấp nhận eventual consistency, TTL/invalidation + monitoring có thể đủ. Với quyết định quyền truy cập, tồn kho ở bước checkout hoặc read-your-writes, không dùng một key còn TTL như bằng chứng nhất quán. Có thể đọc primary hoặc chờ replica đạt commit watermark và từ chối/fallback có giới hạn nếu không bảo đảm.

## 18. TTL gắn với cache stampede và Redis outage

Khi key rất nóng hết TTL, nhiều request cùng miss và có thể cùng đọc nguồn:

~~~text
Traffic K = 1.000 request/s
DB load latency = 100 ms
Requests trong cửa sổ miss xấp xỉ 1.000 × 0,1 = 100
~~~

`SET EX` khiến value được publish với TTL đúng, nhưng **không ngăn 100 loader đồng thời trước khi lần SET đầu xảy ra**.

### 18.1. Bảo vệ cùng-key load

- **Caffeine local `Cache.get(key, mappingFunction)`:** gộp loader theo key trong một JVM.
- **Spring Cache `@Cacheable(sync=true)`:** phụ thuộc provider; không mặc định distributed lock.
- **Redis lease `SET lockKey token NX PX 3000`:** hỗ trợ một loader shared khi thật sự cần, với deadline và safe unlock.
- **Stale-while-revalidate:** có thể trả dữ liệu cũ trong cửa sổ nghiệp vụ cho phép để tránh chặn request, không dùng cho quyền nhạy cảm.
- **Bulkhead/source concurrency limit:** bảo vệ DB khi nhiều key khác nhau miss.

### 18.2. SET EX làm lock có nghĩa giống cache value không?

Lệnh:

~~~redis
SET load-lock:course:735 "<unique-owner-token>" NX PX 3000
~~~

là **ứng dụng khác của atomic set+expiry**: tạo một lease có chủ sở hữu. Nó **không lưu CourseView**. Khi release, không `DEL lockKey` vô điều kiện; nếu lease A đã hết rồi B giành được, A không được xóa lock của B. Cần atomic compare-owner-and-delete (Lua/script hoặc API phù hợp). Và lease hết hạn **không thu hồi code của A** đang chạy, nên put dữ liệu vẫn cần fencing/sourceVersion.

### 18.3. Redis timeout không có nghĩa SET chắc chắn thất bại

Giả sử client gửi `SET K v42 EX 120` nhưng mất kết nối trước khi nhận response:

~~~text
Client gửi SET K v42 EX 120
Redis có thể đã xử lý lệnh
Phản hồi OK bị mất
Client thấy timeout, không biết lệnh đã commit ở Redis chưa
~~~

**Atomicity không giải quyết kết quả không xác định ở phía client.** Retry vô điều kiện có thể reset TTL hoặc ghi lùi value trong lúc writer khác cập nhật. Với cache-aside không có side effect nghiệp vụ, retry có thể hợp lý nếu có version/generation check và deadline; không dùng “timeout nghĩa là key chưa được ghi” làm giả định.

### 18.4. Redis maxmemory eviction có thể đến trước TTL

TTL không phải bảo đảm key sống đủ 120 giây. Redis có thể evict vì thiếu bộ nhớ theo `maxmemory-policy`, hoặc operator xóa key; cache key mất sớm là tình huống bình thường của cache. Một loader sau miss phải có single-flight và nguồn fallback, đồng thời theo dõi memory/evictions.

## 19. Redis Cluster: một command khác với giao dịch đa key

Với Redis Cluster, mỗi key thuộc một hash slot. `SET K V EX 120` chỉ thao tác trên **một key**, nên client cluster-aware có thể gửi lệnh tới owner của slot tương ứng. Việc slot có replica không thay đổi tính nguyên tử của **lệnh tại primary xử lý nó**, nhưng replication/failover có các bảo đảm durability/consistency riêng.

### 19.1. Không nhầm atomic Redis command với replication durability

Một lệnh `SET EX` trả `OK` có nghĩa primary đã chấp nhận thao tác theo protocol, **không tự bảo đảm** mọi replica đã nhận hoặc một commit đã bền vững trên đĩa. Tùy cấu hình persistence, replication và failover, có thể có mất write đã được acknowledge. Đối với **cache tái tạo được**, điều đó chủ yếu tạo miss/refill, nhưng nếu ứng dụng lạm dụng Redis cache làm nguồn sự thật nghiệp vụ sẽ nguy hiểm.

### 19.2. Key tags và thao tác điều kiện nhiều key

Nếu script cần thao tác value key cùng version/generation key, chọn key có cùng hash tag khi dùng Redis Cluster:

~~~text
course:{t17:id735}:value
course:{t17:id735}:generation
~~~

Không dùng hash tag như `{all}` cho mọi khóa: chúng sẽ dồn vào một slot và tạo hot spot. Với một String key và TTL, **không cần** chia thao tác thành nhiều key chỉ vì muốn có script; dùng `SET EX` khi đủ yêu cầu.

## 20. Quan sát và vận hành TTL

Các metric hữu ích:

| Metric logic | Nhóm/đơn vị | Câu hỏi |
| --- | --- | --- |
| `cache_set_total` | success, conditional_skip, error | Bao nhiêu lần ghi value+TTL thành công? |
| `cache_set_duration_seconds` | p50/p95/p99 | Redis SET path có chậm? |
| `cache_ttl_missing_total` | Count/sampling | Có key đáng lẽ có TTL nhưng `TTL=-1`? |
| `cache_ttl_remaining_seconds` | Phân bố theo cache name | TTL có đúng bucket chính sách? |
| `cache_lookup_total` | hit, miss, error | Có miss do expiry, eviction, outage? |
| `redis_expired_keys_total` | Count từ Redis | Redis đang hết hạn key bao nhiêu? |
| `redis_evicted_keys_total` | Count | Key mất vì thiếu RAM? |
| `redis_used_memory_bytes` | Bytes/instance | Cache có quá capacity? |
| `source_load_started_total` | Count theo loader | TTL expiry có tạo load trùng? |
| `load_coalesced_total` | Count | Single-flight giảm tải ra sao? |
| `stale_fill_rejected_total` | Count | CAS/generation có đang chặn loader cũ? |
| `source_version_lag` | Version difference / age | Value có đủ mới so với nguồn? |
| `api_request_duration_seconds` | p50/p95/p99 | TTL policy có giúp latency thật? |
| `invalidation_lag_seconds` | Commit đến eviction | Có trả stale quá SLO? |

Đây là tên metric **minh họa**, không phải toàn bộ metric được Redis/Prometheus/Caffeine tự cung cấp. Cần instrumentation riêng cho kết quả conditional SET, minVersion, TTL không đúng và stale fill. Tránh full cache key, user ID hay token trong metric labels vì cardinality cao và nguy cơ lộ dữ liệu.

### 20.1. Theo dõi TTL=-1 đúng cách

Không nên quét toàn bộ Redis bằng `KEYS *` trong production để tìm key thiếu TTL; thao tác có thể tốn kém. Có thể:

1. Lấy mẫu một tập key thuộc namespace cache đã biết.
2. Dùng `SCAN` có cursor và giới hạn tốc độ khi thật sự cần khảo sát.
3. Đo logic ghi: mọi nhánh cache put bắt buộc nhận TTL.
4. Báo alert nếu tỉ lệ key có `PTTL=-1` tăng bất thường trong mẫu.

Lưu ý `SCAN` không cung cấp snapshot nhất quán tuyệt đối khi keyspace đang thay đổi; và key có thể hết hạn giữa lúc tìm thấy với lúc kiểm tra PTTL.

### 20.2. Quan sát TTL không phải quan sát freshness đầy đủ

Key có `PTTL=110000` vẫn có thể stale do writer commit một giây trước và invalidation chưa tới. Cần metric **source age, sourceVersion, invalidation lag** hoặc kiểm tra quyền/consistency tại đường đọc. TTL cho biết thời hạn vật lý, không cho biết bản sao có còn đúng.

## 21. Kiểm thử lệnh SET có TTL

Một suite thử nghiệm tốt nên vừa kiểm tra behavior đơn giản vừa dàn dựng lỗi/concurrency có chủ đích.

### 21.1. Kiểm tra thủ công bằng redis-cli

~~~bash
redis-cli SET test:ttl:course735 v42 EX 30
redis-cli GET test:ttl:course735
redis-cli PTTL test:ttl:course735
redis-cli SET test:ttl:course735 v43 EX 60
redis-cli PTTL test:ttl:course735
redis-cli SET test:ttl:course735 v44
redis-cli TTL test:ttl:course735
redis-cli DEL test:ttl:course735
~~~

Kỳ vọng:

- Sau `SET ... EX 30`, GET trả v42, PTTL dương và không vượt 30.000 ms.
- Sau `SET ... EX 60`, value v43 có TTL mới xấp xỉ 60 giây.
- Sau `SET ... v44` **không có expiry option**, TTL trả `-1` nếu key còn tồn tại.
- Sau `DEL`, GET không có value và TTL trả `-2`.

Các lệnh chỉ dành cho **key thử nghiệm đã được cho phép**. Không chạy vào namespace production có dữ liệu thật hoặc dùng pattern delete rộng để thực hành.

### 21.2. Integration test Spring Data Redis

~~~java
import static org.junit.jupiter.api.Assertions.*;
import java.time.Duration;
import java.util.concurrent.TimeUnit;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.data.redis.core.StringRedisTemplate;

@SpringBootTest
final class RedisTtlIntegrationTest {
    private final StringRedisTemplate redis;

    @Autowired
    RedisTtlIntegrationTest(StringRedisTemplate redis) {
        this.redis = redis;
    }

    @Test
    void putValueWithExpiryInOneCall() {
        String key = "test:ttl:course735";
        try {
            redis.opsForValue().set(key, "v42", Duration.ofSeconds(60));

            assertEquals("v42", redis.opsForValue().get(key));
            Long remainingMs = redis.getExpire(key, TimeUnit.MILLISECONDS);
            assertNotNull(remainingMs);
            assertTrue(remainingMs > 0 && remainingMs <= 60_000);
        } finally {
            redis.delete(key);
        }
    }
}
~~~

Ví dụ dùng `@SpringBootTest` và constructor `@Autowired` để lấy `StringRedisTemplate` từ Spring context, yêu cầu một Redis thử nghiệm thực sự sẵn sàng (chẳng hạn môi trường tích hợp/Testcontainers được cấu hình cho dự án). Không chạy trên key production. Mục tiêu test là **value đi kèm expiry khi viết**, không khẳng định giá trị PTTL chính xác tới mili giây.

### 21.3. Ma trận test

| Ca | Dàn dựng | Kỳ vọng |
| --- | --- | --- |
| `SET EX` key mới | Redis key absent | Value xuất hiện cùng TTL dương |
| `SET PX` | TTL 1500ms | PTTL nằm trong khoảng hợp lý |
| Overwrite có EX | Key v42 TTL 30, SET v43 EX 120 | Value v43 và TTL mới |
| Overwrite thiếu EX | Key có TTL, SET plain | TTL trở `-1`, cảnh báo nhánh sai |
| `KEEPTTL` trên key có TTL | Value cũ còn 10s | Value mới giữ deadline cũ |
| `KEEPTTL` trên key mới | Key absent | Không tự có TTL; policy phải từ chối nếu bắt buộc TTL |
| `NX EX` thất bại | Key tồn tại | Không thay value hay TTL |
| `XX EX` thất bại | Key không tồn tại | Không tạo value |
| TTL zero/negative | Input invalid | Không gửi `SET EX 0` |
| Client crash sau gửi SET EX | Cắt kết nối trước response | Nếu Redis đã xử lý, key có value+TTL; client có thể không biết outcome |
| Hai lệnh SET + EXPIRE | Dừng giữa hai lệnh | Lỗi thiếu TTL tái hiện được |
| Concurrent writer | A/B có version và TTL khác | Mỗi write atomic; version policy chặn ghi lùi |
| Invalidate vs stale loader | A đọc v41; W commit v42/evict | A không put stale vào key/generation hiện hành |
| Replica lag | Primary v42, replica v41 | Request minVersion v42 không nhận v41 |
| Negative entry | Confirmed not-found/timeout | Sentinel có TTL, timeout không được cache như 404 |
| TTL jitter | Nhiều key nạp cùng lúc | TTL phân bố dưới hard cutoff |
| Redis outage | L2 unavailable | Source concurrency/backpressure hoạt động |
| Eviction pressure | Redis thiếu RAM | Miss được xử lý, không giả định key sống đủ TTL |
| Lua Hash+expiry | Dùng script một key | HSET và expiry không bị xen lệnh khác khi thực thi |
| Spring Cache manager | `@Cacheable` đúng cache name | TTL thực theo config đã gắn |

### 21.4. Test race bằng barrier

~~~text
T0: Database course 735 = v41; Redis key absent.
T1: Loader A đọc v41 rồi dừng trước SET.
T2: Writer W commit v42, invalidate/bump generation.
T3: Loader B đọc nguồn đủ mới, ghi v42 kèm TTL.
T4: Thả A cho thực hiện cache put.
T5: GET với yêu cầu minVersion=42.

ASSERT:
  - Request nhận v42 hoặc lỗi consistency phù hợp, không v41.
  - Bản v42 có TTL hợp lệ ngay khi publish.
  - A bị từ chối publish theo version/generation.
  - Không có key cache mà policy yêu cầu TTL nhưng TTL=-1.
  - DB loads, Redis RTT, p99 và error rate trong ngân sách.
~~~

Không dùng `Thread.sleep` làm cách duy nhất điều phối race; dùng latch/barrier hoặc fault injection trong môi trường test. Chỉ kiểm tra `SET EX` không đủ để khẳng định đã giải quyết stale fill; test version/generation là một lớp riêng.

## 22. Bài tập tình huống: ghi Redis kèm TTL trong một lần

Một nền tảng học có 8 instance Spring Boot, Caffeine L1 tại mỗi JVM, Redis L2 dùng chung và PostgreSQL primary/read replica. Endpoint `GET /courses/735` nhận 1.000 request/giây trong giờ cao điểm.

Hiện tại, khi cache miss:

~~~java
String payload = serializer.serialize(repository.loadCourse(courseId));
redis.opsForValue().set(key, payload);
redis.expire(key, Duration.ofSeconds(120));
~~~

Đội vận hành gặp ba hiện tượng:

- Một số key Redis có `TTL = -1` dù policy bắt buộc mọi cache entry có hạn.
- Một loader đọc source version 41 bị chậm; sau đó writer commit version 42 và invalidate, loader cũ vẫn `SET` v41 với TTL mới.
- Sau Redis failover, cache miss tăng mạnh, nhiều request cùng đọc database và p99 API xấu đi.

Nhóm muốn đổi sang `redis.opsForValue().set(key,payload,Duration.ofSeconds(120))` và xem như đã giải quyết tất cả.

**Câu hỏi:**

1. Vì sao hai lệnh hiện tại có thể tạo key `TTL=-1`?
2. Viết một lệnh Redis và một lời gọi Spring Data Redis tương ứng để ghi version 42 cùng TTL 120 giây.
3. Điều gì xảy ra nếu dùng `SET key value` không có `EX` cho key trước đó còn TTL 30 giây?
4. Đặt TTL 1.500 ms cần dùng tùy chọn nào? `TTL` và `PTTL` khác nhau ra sao?
5. `NX EX` có bảo đảm loader v41 không thắng loader v42 sau invalidation không?
6. Vì sao `SET EX` không sửa được lỗi stale fill sau DB commit?
7. Từ lưu lượng 1.000 req/s và một lần DB load 100 ms, ước lượng số request rơi vào cửa sổ miss của một hot key nếu không single-flight.
8. Đề xuất xử lý với Caffeine L1 và Redis L2 khi Redis outage để tránh DB overload.
9. Xây checklist rollout có test expiry, metrics TTL=-1, version fencing, replica lag và source QPS.

### 22.1. Gợi ý lời giải

**1.** `SET` thông thường xóa TTL cũ; nếu tiến trình crash trước `EXPIRE`, key có value nhưng không có expiration mới. Hai writer còn có thể xen vào khiến TTL của người này gắn lên value của người khác.

**2.** Redis: `SET course-public:v3:t17:vi:id735 "v42" EX 120`. Spring: `redis.opsForValue().set(key,payload,Duration.ofSeconds(120))`.

**3.** Thời hạn cũ không được giữ tự động; `SET` plain thường xóa expiry của key. `TTL` có thể trả `-1` khi key vẫn tồn tại.

**4.** Dùng `PX 1500`. `TTL` trả giây, `PTTL` trả mili giây; `-1` là tồn tại không expiry, `-2` là key không tồn tại.

**5.** Không. `NX` chỉ kiểm tra key absent/present, có thể cho v41 thắng khi key đang trống sau invalidation; không hiểu version.

**6.** Atomic TTL/value không đồng nghĩa nguồn mới và writer ordering. Cần minVersion/verified replica hoặc primary, generation/fencing và compare-and-set theo sourceVersion tại điểm publish.

**7.** Ước lượng thô `1.000 × 0,100 = 100 request` cùng rơi vào cửa sổ miss, chưa tính burst, queue và source slowdown.

**8.** Dùng per-key single-flight local ở Caffeine, Redis shared hit khi L1 miss, bulkhead/source limit và timeout. Không mặc định mỗi request Redis timeout đều đọc DB không giới hạn. Nếu dữ liệu được phép cũ, stale fallback phải có hard cutoff; quyền nhạy cảm cần nguồn đủ mới hoặc fail closed theo policy.

**9.** Kiểm tra value+TTL nguyên tử; PTTL dương sau write; NX/XX/KEEPTTL semantics; không có key TTL=-1 ngoài policy; loader cũ không ghi lùi; negative cache không chứa timeout; replica lag không khuếch đại stale; đo Redis latency/memory/evictions, DB QPS, p95/p99 và invalidation lag. Rollout từng phần, có rollback sang một **cách atomic đúng**, không quay lại hai lệnh không nguyên tử.

## 23. Checklist triển khai

~~~text
Đây có phải Redis String key để dùng SET ... EX/PX trực tiếp?
Mọi nhánh cache put có truyền TTL dương hợp lệ hay không?
Có nhánh SET plain nào vô tình xóa expiry trước đó không?
Có còn code SET rồi EXPIRE tách rời không?
Ghi kèm TTL đang dùng một Redis command hay chỉ là một method Java?
EX dùng giây, PX dùng mili giây, có lỗi chuyển đổi Duration không?
EXAT/PXAT dùng Unix time đúng timezone/clock không?
KEEPTTL có vô tình giữ trạng thái không có expiry không?
NX/XX failure có được hiểu là không ghi value và không reset TTL?
Negative sentinel có TTL riêng và chỉ ghi khi confirmed not-found không?
Mọi key cache có canonical tenant/locale/contract version không?
TTL jitter có nằm trong giới hạn tuổi dữ liệu nguồn cho phép không?
Đường đọc có kiểm tra hardExpiresAt hoặc source freshness khi cần không?
Copy L2 Redis -> L1 Caffeine có bảo toàn tuổi nguồn không?
DB commit có đứng trước invalidation hoặc đi qua outbox phù hợp không?
Loader cũ có thể SET sau invalidate hoặc sau source update không?
CAS/version/generation có chặn stale fill cả khi key trống không?
Read replica có thể lag, minSourceVersion được xác minh ở đâu?
Redis Cluster script nhiều key có cùng hash slot không?
Hash/List/Set cần MULTI/EXEC hay Lua, có hiểu lỗi không rollback không?
Khi Redis timeout chưa biết SET đã thành công, retry có an toàn không?
Có dùng Redis lease/token riêng nếu cần điều phối loader hay không?
Hot key expiry có single-flight và source concurrency limit không?
Redis maxmemory eviction có làm key mất trước TTL không?
Có theo dõi TTL=-1, miss, eviction, p99, DB QPS, stale fill rejects không?
Test có bao gồm crash giữa hai lệnh cũ, NX, XX, KEEPTTL, version race?
Rollout có kiểm tra kết quả TTL ở Redis thật và kế hoạch rollback không?
~~~

**Ghi nhớ:** Với cache value kiểu Redis String, **`SET key value EX seconds`** hoặc **`SET key value PX milliseconds`** là cách trực tiếp để **ghi giá trị và đặt TTL trong một thao tác nguyên tử**. Cách này tránh cửa sổ lỗi của `SET` rồi `EXPIRE` và làm đường ghi rõ ràng hơn trong Redis, Java, Spring Cache. Nhưng **atomic write không phải freshness guarantee**: phải bổ sung version/generation, after-commit invalidation, nguồn đọc đủ mới, chống cache stampede, đo TTL/eviction và giới hạn tải để cache vừa nhanh, vừa đúng và không vượt ngân sách tài nguyên.
