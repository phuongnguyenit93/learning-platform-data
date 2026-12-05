# Đọc, xóa và kiểm tra thời hạn của khóa

## 1. Vì sao ba thao tác nhỏ lại quyết định tính đúng đắn của cache?

Trong module **DATA_CACHING**, Redis thường đóng vai trò cache chia sẻ để giảm độ trễ và tải trên database hoặc dịch vụ nguồn. Nhưng biết cách `SET` một giá trị mới chỉ là một phần của thiết kế. Ứng dụng phải biết **đọc giá trị hiện có**, **xóa bản sao khi nguồn thay đổi** và **kiểm tra thời hạn còn lại** để không giữ dữ liệu cũ vô hạn hoặc nhầm một cache miss với lỗi nghiệp vụ.

Ba câu hỏi vận hành rất thường gặp:

1. `GET product:v2:t7:42` trả về gì nếu khóa không tồn tại, đã hết hạn hoặc được lưu sai kiểu?
2. Khi sản phẩm 42 được cập nhật trong database, nên dùng `DEL` hay `UNLINK` và phải xóa vào thời điểm nào?
3. `TTL` hoặc `PTTL` trả về số âm có nghĩa gì, và có chứng minh giá trị đọc trước đó còn hợp lệ không?

Những lệnh này đơn giản, nhưng trong hệ thống **nhiều Spring Boot instance**, có **Caffeine L1** và **Redis L2**, mỗi thao tác có thể gặp concurrency, replication lag, failover, eviction hoặc invalidation chạy đua với loader.

> **Nguyên tắc:** Redis có thể thực thi từng lệnh theo tính nguyên tử của nó; nhưng chuỗi `GET → kiểm tra → đọc nguồn → SET`, `GET → TTL` hay `GET → DEL` do ứng dụng ghép lại **không tự là một transaction**.

Bài thuộc chương **Redis cho cache** này tập trung vào các lệnh đọc/xóa/kiểm tra hạn và cách áp dụng chúng an toàn khi thiết kế cache key, TTL, eviction, invalidation, chống stampede và đo hiệu quả vận hành.

## 2. Bản đồ các lệnh cần nắm

| Lệnh | Mục đích | Kiểu kết quả cần hiểu | Điều cần lưu ý |
| --- | --- | --- | --- |
| `GET key` | Đọc giá trị dạng string | Giá trị hoặc nil khi key vắng mặt | Sai kiểu có thể báo `WRONGTYPE` |
| `EXISTS key` | Kiểm tra key có tồn tại không | 1 hoặc 0 cho một key | Trạng thái có thể đổi ngay sau lệnh |
| `DEL key [key...]` | Xóa key đồng bộ về mặt tác động logic | Số key thực sự bị xóa | Nhiều key/slot cần xét Redis Cluster |
| `UNLINK key [key...]` | Gỡ key khỏi keyspace, giải phóng bộ nhớ sau | Số key được gỡ | Hữu ích với value lớn; reclaim memory bất đồng bộ |
| `TTL key` | Đọc hạn còn lại theo **giây** | Số giây, `-1`, `-2` | Không thay đổi TTL |
| `PTTL key` | Đọc hạn còn lại theo **mili giây** | Số mili giây, `-1`, `-2` | Hữu ích cho hạn rất ngắn |
| `EXPIRE key seconds` | Đặt lại hạn còn lại | 1 nếu áp dụng, 0 nếu không | Đây là **ghi metadata**, không phải kiểm tra |
| `PEXPIRE key ms` | Đặt hạn theo mili giây | 1 hoặc 0 | Cần chọn TTL theo hợp đồng độ mới |
| `PERSIST key` | Bỏ expiration của key | 1 nếu bỏ, 0 nếu không | Có thể tạo entry sống lâu ngoài dự kiến |
| `GETEX key ...` | Đọc **và đổi expiration** | Giá trị hoặc nil | Không giống `GET` thuần; Redis từ 6.2 |
| `GETDEL key` | Đọc rồi xóa trong một lệnh | Giá trị hoặc nil | Phù hợp consume-once, không phải đọc cache bình thường |

Các ví dụ sử dụng khóa sản phẩm `product:v2:tenant:t7:id:42`; key là minh họa, không phải định dạng bắt buộc. Trong ứng dụng thật, key còn có thể cần `locale`, phân vùng quyền, schema version hoặc điều kiện lọc nếu chúng ảnh hưởng kết quả.

## 3. GET: đọc một giá trị và phân biệt HIT với MISS

Câu lệnh cơ bản:

~~~redis
SET product:v2:t7:42 '{"id":42,"name":"Bàn học","version":7}' EX 120
GET product:v2:t7:42
~~~

Ở ví dụ này, `SET ... EX 120` lưu value và thời hạn 120 giây trong **một lệnh Redis**. `GET` trong khoảng thời gian key còn hiệu lực có thể trả chuỗi JSON đã lưu. Redis không tự giải mã JSON và không xác minh version nghiệp vụ khi chạy GET.

Nếu key **không tồn tại** hoặc đã hết hạn và bị coi là không còn hiệu lực:

~~~redis
GET product:v2:t7:999
~~~

Redis trả **nil/null protocol reply**, không phải chuỗi `"null"` hay JSON `{"kind":"NOT_FOUND"}`. Ứng dụng cần phân biệt:

- **Cache MISS:** Redis không có key, cần quyết định có đọc nguồn hay không.
- **Cached NOT_FOUND:** key tồn tại, value là sentinel/kiểu kết quả âm đã được ứng dụng chủ ý lưu.
- **Cache error:** timeout, mất kết nối, `WRONGTYPE`, lỗi giải mã; **không** được tự biến thành `NOT_FOUND`.
- **Không được truy cập:** do quy tắc authorization tại ứng dụng hoặc ACL; không tương đương “sản phẩm không tồn tại”.

Một value là chuỗi rỗng `""` vẫn là **value tồn tại**, không phải nil. Tương tự, `"0"` là dữ liệu bình thường. Đừng dùng truthy/falsy của ngôn ngữ để suy diễn Redis cache miss.

### Đọc đúng kiểu dữ liệu

`GET` dành cho Redis **string key**. Nếu cùng key đang chứa hash/list/set, lệnh có thể trả `WRONGTYPE Operation against a key holding the wrong kind of value`. Khi dữ liệu đổi schema hoặc các service sử dụng key prefix trùng nhau, lỗi này thường là dấu hiệu **namespace hoặc serialization không nhất quán**.

~~~redis
TYPE product:v2:t7:42
~~~

`TYPE` là công cụ chẩn đoán: nó trả kiểu key hoặc `none` khi vắng mặt. Nếu dữ liệu được lưu bằng Redis Hash, phải dùng lệnh Hash thích hợp như `HGET`/`HGETALL` thay vì `GET`. Việc kiểm tra TYPE trước GET vẫn không loại trừ race vì key có thể đổi giữa hai lệnh.

## 4. EXISTS: phát hiện key nhưng không chứng minh giá trị sẽ còn đó

~~~redis
EXISTS product:v2:t7:42
~~~

Với một key, kết quả là **1 nếu key tồn tại**, **0 nếu key không tồn tại theo trạng thái Redis khi lệnh chạy**. Với nhiều key được cung cấp, `EXISTS` trả số key tồn tại trong danh sách; nếu lặp lại cùng một key, nó có thể được tính nhiều lần theo semantics của lệnh. Đây không phải cơ chế đếm số key duy nhất toàn hệ thống.

**Anti-pattern** thường gặp:

~~~text
if EXISTS(key) == 1:
    value = GET(key)
    assume(value exists)
~~~

Lịch cạnh tranh:

~~~text
T0: JVM A gọi EXISTS K -> 1.
T1: JVM B gọi DEL K, hoặc key hết TTL.
T2: JVM A gọi GET K -> nil.
~~~

`EXISTS` và `GET` là **hai lệnh độc lập**. Nếu mục tiêu chỉ là lấy dữ liệu, thường nên `GET` trực tiếp rồi kiểm tra nil, tránh một lượt round trip thừa và cửa sổ time-of-check/time-of-use (TOCTOU).

Dùng `EXISTS` khi chỉ cần biết trạng thái có/không để quan sát hoặc điều phối hợp đồng được thiết kế rõ, nhưng **không biến tồn tại của một cache key thành bằng chứng người dùng có quyền hoặc dữ liệu nguồn vẫn hợp lệ**.

## 5. TTL và PTTL: đọc đúng ý nghĩa `-2`, `-1` và số không âm

Đây là bảng quan trọng nhất của bài:

| Kết quả từ `TTL key` | Nghĩa | Cách hiểu ở tầng cache |
| --- | --- | --- |
| `-2` | **Key không tồn tại** | Có thể đã hết hạn, bị DEL/UNLINK, evicted hoặc chưa bao giờ tạo; TTL không nói rõ nguyên nhân |
| `-1` | **Key đang tồn tại nhưng không có expiration** | Có nguy cơ sống lâu nếu quên invalidate/evict; không mặc định là bug |
| `0` | Có expiration nhưng thời gian còn lại **dưới một giây** theo độ phân giải giây | Gần hết hạn; GET tiếp theo có thể miss |
| Số dương | Thời gian sống còn lại xấp xỉ theo **giây** | Không cho biết dữ liệu nghiệp vụ còn mới hay đúng |

`PTTL` có các trạng thái đặc biệt `-2`, `-1` giống `TTL`, nhưng khi có hạn thì trả **mili giây** còn lại. Khi TTL rất ngắn, `PTTL` hữu ích hơn để quan sát.

~~~redis
SET temp:cart:t7:42 "snapshot-v3" PX 1500
PTTL temp:cart:t7:42
TTL temp:cart:t7:42
~~~

Không nên kiểm tra `TTL == 120` như một điều kiện exact trong test có thời gian thực: mỗi lần đọc đều mất thời gian, TTL giảm, và phép quy đổi sang giây có độ làm tròn.

### Không nhầm `TTL = -1` với cache miss

Một entry có TTL = -1 **vẫn đang tồn tại** và có thể GET được. Nó không được Redis tự xóa vì expiration, nhưng có thể bị `DEL`, eviction do memory policy hoặc sự kiện quản trị. Nếu cache cần freshness tối đa năm phút, một `-1` có thể là rủi ro nghiêm trọng. Ngược lại, có hệ thống cố ý giữ key cấu hình có invalidation chủ động; `-1` không tự chứng minh lỗi nếu chính sách đã định như thế.

## 6. Timeline: đọc giá trị và thời hạn là hai snapshot khác nhau

~~~mermaid
sequenceDiagram
    autonumber
    participant A as Spring Boot A
    participant R as Redis
    participant B as Writer B
    A->>R: GET K
    R-->>A: v7
    B->>R: DEL K
    R-->>B: 1
    A->>R: PTTL K
    R-->>A: -2
    Note over A,R: A có v7 đã đọc, nhưng key hiện vắng mặt
~~~

Một lịch khác cũng hợp lệ:

~~~text
A: TTL(K) -> 25 giây
B: UPDATE DB lên version 8 rồi DEL(K)
A: GET(K) -> nil
~~~

Hoặc ngược lại, B có thể ghi value mới vào key giữa hai lệnh, khiến `GET` và `TTL` đề cập tới **hai phiên bản entry khác nhau**.

**Kết luận:** `GET + TTL` hoặc `TTL + GET` không tạo một ảnh chụp nguyên tử. Pipelining hai lệnh làm giảm số round trip nhưng **không tự tạo transaction**. Trong phần lớn cache-aside, chỉ dùng GET để phục vụ request, còn TTL phục vụ **chẩn đoán/lập chính sách**, không kiểm tra TTL mỗi lần GET để chứng minh tính đúng đắn nghiệp vụ.

Nếu có một use case cần lấy value và TTL tại **cùng một thời điểm logic trên Redis**, có thể dùng một Lua script đọc cùng key trong một lần thực thi; xem phần sau. Tuy nhiên điều đó vẫn không làm value Redis và database trở thành một transaction.

## 7. DEL: xóa entry và cách hiểu giá trị trả về

~~~redis
DEL product:v2:t7:42
~~~

`DEL` xóa key đang tồn tại. Với một key, kết quả là **1 khi có key được xóa** hoặc **0 khi key không tồn tại** tại lúc lệnh thực thi. Với danh sách key, kết quả là tổng số key thực sự bị xóa.

~~~redis
DEL product:v2:t7:42 product:v2:t7:43
~~~

**DEL có tính idempotent đối với trạng thái vắng mặt của một key:** gọi lại trên key đã xóa không làm key “xóa thêm lần nữa”; kết quả số đếm có thể thay đổi từ 1 sang 0. Nhưng dưới concurrency, một worker khác có thể **tạo lại key** giữa hai lần gọi; một lệnh DEL lặp lại vì timeout có thể vô tình xóa value mới mà worker khác vừa ghi. Vì vậy không suy ra rằng **retry DEL luôn an toàn với mọi lịch cạnh tranh**.

### Xóa Redis không tương đương xóa nguồn

Khi `DEL product:v2:t7:42`, Redis chỉ xóa **bản sao cache**. Nó không xóa row trong database và không chặn request sau đó tự đọc nguồn rồi nạp lại Redis. Đây là hành vi cache-aside bình thường.

~~~mermaid
flowchart LR
    W["DB commit product v8"] --> D["DEL Redis key K"]
    D --> M["Lần đọc kế tiếp: Redis MISS"]
    M --> S["Read source v8"]
    S --> P["SET Redis K với TTL"]
    P --> H["GET K HIT v8"]
~~~

Sơ đồ là **đường mong muốn**, không phải bảo đảm nếu có load đang chạy và nguồn đọc có replication lag. Phần race sau `DEL` sẽ được phân tích riêng.

## 8. UNLINK: xóa logic ngay, giải phóng bộ nhớ bất đồng bộ

Đối với key chứa cấu trúc dữ liệu lớn, `DEL` có thể tốn thời gian do công việc giải phóng bộ nhớ. Redis cung cấp `UNLINK` để **gỡ key khỏi keyspace ngay** và đưa phần việc giải phóng bộ nhớ có thể tách biệt sang cơ chế bất đồng bộ.

~~~redis
UNLINK cache:search:t7:large-result
~~~

Cách hiểu kết quả:

- Key bị gỡ khỏi keyspace và các request GET sau đó không còn thấy key theo thứ tự lệnh hợp lệ.
- Lệnh trả số key được unlink.
- Việc reclaim memory có thể xảy ra **sau đó**; không dùng “UNLINK trả thành công” để tuyên bố ngay tức thì đã giải phóng toàn bộ byte RAM.

| Tiêu chí | `DEL` | `UNLINK` |
| --- | --- | --- |
| Kết quả logic | Key không còn | Key không còn |
| Bộ nhớ của value lớn | Có thể có chi phí giải phóng trên đường xử lý | Có thể được reclaim bất đồng bộ |
| Trả số key xóa? | Có | Có |
| Phù hợp | Xóa thông thường, value nhỏ | Cleanup các key/collection lớn nếu giảm blocking hữu ích |
| Bảo đảm xóa toàn bộ snapshot/tenant theo pattern? | Không | Không |
| Có chặn loader cũ ghi lại key? | Không | Không |

**Chọn DEL hay UNLINK không thay đổi bất biến invalidation.** Cả hai đều chỉ tác động vào các key cụ thể; không có cơ chế nào tự xóa bản sao Caffeine L1 ở JVM khác.

## 9. EXPIRE, PEXPIRE, PERSIST: đây là thao tác ghi vòng đời, không phải kiểm tra

Các lệnh này **thay đổi** trạng thái expiration:

~~~redis
SET demo:token "opaque-value" EX 120
TTL demo:token
EXPIRE demo:token 30
PTTL demo:token
PERSIST demo:token
TTL demo:token
~~~

Ý nghĩa:

- `EXPIRE demo:token 30` đặt thời hạn còn **30 giây tính từ lúc lệnh được áp dụng** nếu key tồn tại và điều kiện thỏa.
- `PEXPIRE` tương tự theo mili giây.
- `PERSIST` gỡ expiration để key tồn tại **không có hạn TTL** (cho tới khi bị xóa, evict hoặc sự kiện khác); sau khi thành công `TTL` thường trả `-1`.
- `EXPIRE`/`PERSIST` trả trạng thái tác động, không là bản thân thời hạn còn lại.

Một số phiên bản Redis hiện đại hỗ trợ các điều kiện cho `EXPIRE`/`PEXPIRE` như `NX`, `XX`, `GT`, `LT` để ràng buộc cách thay hạn. Cần kiểm tra phiên bản Redis/driver khi dùng. Những điều kiện này **không tự xác minh source version** hoặc giải quyết race với update DB.

### Điểm dễ quên: SET thường làm mất TTL cũ

~~~redis
SET demo:product "v1" EX 60
TTL demo:product
SET demo:product "v2"
TTL demo:product
~~~

`SET demo:product "v2"` **không kèm tùy chọn giữ hạn** thường bỏ expiration cũ, khiến `TTL` sau đó thành `-1`. Nếu đó là cache entry cần hết hạn, đây có thể là lỗi tạo dữ liệu tồn tại vô thời hạn.

Hãy ưu tiên một lệnh `SET key value EX seconds`/`PX milliseconds` khi đưa giá trị mới vào cache với thời hạn. Redis có tùy chọn `KEEPTTL` cho những trường hợp chủ ý giữ expiration, nhưng nó cần chính sách nhất quán; **không vô tình giữ TTL chỉ còn vài mili giây cho một bản sao mới vừa load**.

## 10. GETEX và GETDEL: đọc có side effect, không phải GET thường

Từ Redis 6.2, `GETEX` có thể đọc string value đồng thời **đặt, thay đổi hoặc bỏ** thời hạn trong cùng một lệnh:

~~~redis
GETEX demo:session EX 60
GETEX demo:session PX 5000
GETEX demo:session PERSIST
~~~

Đây là **read-and-update-expiry**, phù hợp khi nghiệp vụ muốn gia hạn sliding TTL khi người dùng tương tác, nhưng không được dùng thay GET một cách vô thức. Nếu mỗi lần đọc đều `GETEX ... EX 60`, một key được truy cập liên tục có thể được gia hạn mãi mà không buộc refresh từ database, làm vi phạm giới hạn độ mới nếu TTL vốn dùng để bảo vệ freshness.

`GETDEL` đọc string value **rồi xóa** trong **một lệnh Redis**:

~~~redis
GETDEL demo:one-time-item
~~~

Phù hợp cho một số mẫu consume-once trong phạm vi Redis, không phải thao tác đọc catalog bình thường. **Không dùng GETDEL chỉ để “xác minh cache có key”** vì nó tự xóa cache, làm lượt đọc sau miss.

| Lệnh | Đọc giá trị? | Thay expiration? | Xóa key? |
| --- | --- | --- | --- |
| `GET` | Có | Không | Không |
| `TTL` / `PTTL` | Không | Không | Không |
| `GETEX ... EX/PX` | Có | Có | Không |
| `GETEX ... PERSIST` | Có | Bỏ expiration | Không |
| `GETDEL` | Có | Key bị xóa | Có |

**Atomicity ở Redis** của một lệnh như GETDEL không khiến workflow “đọc database → update cache → gửi event” cũng nguyên tử. Cần tách rõ phạm vi.

## 11. Vì sao key có thể biến mất trước TTL dự kiến?

Một entry có `TTL K = 70` ở thời điểm T0 có thể `GET K = nil` ở T1 rất gần nếu:

1. Service khác gọi `DEL` hoặc `UNLINK`.
2. Redis được cấu hình eviction theo `maxmemory` và chọn key đó theo policy; eviction có thể xảy ra khi TTL chưa hết.
3. Một thao tác `RENAME`, `SET`/ghi đè hoặc quy trình migration thay đổi key.
4. Redis failover/recovery làm client quan sát trạng thái khác theo semantics persistence/replication của hạ tầng.
5. Key hết hạn theo đồng hồ Redis giữa các lần đọc.
6. Cache key dùng namespace sai, hoặc caller thực tế hỏi **key khác** với key được SET.

Ngược lại, `TTL = -1` **không đồng nghĩa key sẽ còn mãi**: nó có thể bị DEL hoặc eviction tùy chính sách.

Redis xử lý expiration theo cách phát hiện khi key được truy cập và cơ chế dọn chủ động. Vì vậy việc key đã “hết hạn theo thời gian” và việc từng byte bộ nhớ của nó được giải phóng là hai thời điểm có thể khác nhau. **Lệnh GET không nên phục vụ một key đã được Redis xem là hết hạn** chỉ vì hệ thống chưa hoàn tất reclaim bộ nhớ vật lý.

### Khi nào expiry có thể bị hiểu nhầm thành eviction?

- **Expiration:** thời hạn đã hết theo TTL/expire metadata.
- **Eviction:** Redis loại key vì áp lực bộ nhớ theo maxmemory policy, có thể **trước** khi TTL hết.
- **Explicit deletion:** ứng dụng/admin gọi DEL/UNLINK, kể cả khi TTL vẫn còn.

Quan sát `expired_keys`, `evicted_keys`, used memory và invalidation counters để tách nguyên nhân. Chỉ một GET nil hoặc TTL -2 không xác định được key mất bởi cơ chế nào.

## 12. Cache-aside: đọc rồi nạp lại khi Redis MISS

Một đường đọc phổ biến trong Spring Boot:

~~~mermaid
flowchart TD
    U["Request GET sản phẩm"] --> K["Tạo cache key theo tenant/schema"]
    K --> G["Redis GET key"]
    G -->|"HIT"| R["Deserialize và trả bản sao"]
    G -->|"MISS"| D["Đọc nguồn có thẩm quyền"]
    D -->|"FOUND"| W["SET key value EX ttl"]
    D -->|"NOT_FOUND đã xác minh"| N["Tùy policy: negative cache TTL ngắn"]
    D -->|"Lỗi / timeout"| E["Trả lỗi hoặc fallback có giới hạn"]
    W --> R
    N --> M["Trả kết quả không tồn tại"]
~~~

Ở đây:

- Redis GET giúp tiết kiệm DB khi HIT.
- Khi MISS, DB/source service vẫn có thể thay đổi trước lúc SET; không mặc định kết quả nạp luôn là phiên bản mới nhất tại thời điểm ghi cache.
- TTL được đặt **cùng thao tác ghi**, tránh `SET` thành công nhưng `EXPIRE` chưa chạy.
- `NOT_FOUND` chỉ nên được cache khi nguồn thực sự xác nhận vắng mặt, không phải khi timeout hoặc thiếu quyền.
- Nếu nhiều JVM đồng thời miss một hot key, có thể tạo cache stampede; dùng Caffeine atomic loading trong JVM và phối hợp phân tán nếu số liệu chứng minh cần.

Không nên thực hiện `EXISTS` trước mỗi GET chỉ để “tối ưu”: đó là thêm một lượt gọi Redis mà không loại bỏ được race. Đừng dùng `KEYS product:*` để phục vụ một request tìm kiếm; đây là thao tác quản trị rất khác đọc cache-aside.

## 13. Spring Data Redis: đọc, xóa và kiểm tra thời hạn từ Java

Trong Spring Boot, `StringRedisTemplate` phù hợp với key/value dạng string. Phần ví dụ này cố ý để dữ liệu là chuỗi JSON, không tự giả định serializer cho DTO.

~~~java
import java.time.Duration;
import java.util.concurrent.TimeUnit;
import org.springframework.data.redis.core.StringRedisTemplate;

public final class ProductCache {
    private final StringRedisTemplate redis;

    public ProductCache(StringRedisTemplate redis) {
        this.redis = redis;
    }

    private String key(String tenantId, long productId) {
        return "product:v2:tenant:" + tenantId + ":id:" + productId;
    }

    public String getJson(String tenantId, long productId) {
        return redis.opsForValue().get(key(tenantId, productId));
    }

    public void putJson(
            String tenantId, long productId, String json) {
        redis.opsForValue().set(
                key(tenantId, productId), json, Duration.ofSeconds(90));
    }

    public boolean invalidate(String tenantId, long productId) {
        return Boolean.TRUE.equals(
                redis.delete(key(tenantId, productId)));
    }

    public Long remainingMillis(String tenantId, long productId) {
        return redis.getExpire(
                key(tenantId, productId), TimeUnit.MILLISECONDS);
    }

    public boolean unlink(String tenantId, long productId) {
        return Boolean.TRUE.equals(
                redis.unlink(key(tenantId, productId)));
    }
}
~~~

Những thao tác trên ánh xạ ý tưởng sang Redis:

- `opsForValue().get(...)` → GET. `null` thông thường nghĩa key không có hoặc giá trị không thể lấy theo hợp đồng, nhưng lỗi kết nối/serialization phải được bắt **riêng**, không đổi thành một kết quả `null` nghiệp vụ.
- `opsForValue().set(key, json, Duration.ofSeconds(90))` → ghi kèm thời hạn trong thao tác Redis phù hợp.
- `delete(key)` → DEL, trả `Boolean` trong ngữ cảnh lời gọi thông thường; một số cách dùng pipeline/transaction có thể cho `null` thay vì kết quả trực tiếp.
- `unlink(key)` → UNLINK theo API/phiên bản Spring Data Redis hỗ trợ.
- `getExpire(key, TimeUnit.MILLISECONDS)` → đọc TTL tương đương PTTL; cần xử lý `-2`, `-1`, số không âm và tình huống backend/transaction trả `null` theo contract API.

**Không dùng kết quả `delete == false` để kết luận nguồn chưa được cập nhật.** Nó chỉ cho biết không có key bị xóa theo thao tác Redis; nguồn có thể đã commit và Redis đã hết hạn từ trước.

### Thêm logic cache-aside ở service

~~~java
public ProductView find(String tenantId, long productId) {
    String json = productCache.getJson(tenantId, productId);
    if (json != null) {
        return codec.decode(json, ProductView.class);
    }

    ProductView loaded = repository.findByTenantAndId(tenantId, productId)
            .orElse(null);
    if (loaded != null) {
        productCache.putJson(
                tenantId, productId, codec.encode(loaded));
    }
    return loaded;
}
~~~

`codec` và `repository` là các thành phần minh họa, không có sẵn trong JDK hoặc RedisTemplate. Đường đọc vẫn cần xác thực, kiểm tra quyền, xử lý lỗi nguồn, negative caching nếu cần, nguồn replica lag và cơ chế tránh nạp trùng khi có concurrent MISS. Để bảo vệ dữ liệu nhạy độ mới, có thể cần version khi publish thay vì `SET` vô điều kiện.

## 14. Xóa sau commit: Spring Cache và transaction boundary

Giả sử API cập nhật sản phẩm:

~~~text
1. UPDATE database product 42 thành v8.
2. Database COMMIT.
3. DEL Redis product 42.
4. Thông báo invalidation tới các Caffeine L1 có liên quan.
~~~

**Thứ tự là một phần của tính đúng đắn.** Nếu xóa trước commit:

~~~text
A: Bắt đầu transaction UPDATE v8, chưa commit.
A: DEL Redis K.
B: Redis MISS -> đọc database vẫn là v7.
B: SET Redis K=v7.
A: Commit v8.
~~~

Kết quả là Redis đã bị nạp lại bằng v7 ngay trước commit. Đổi sang invalidation **sau commit** loại bỏ riêng cửa sổ này, nhưng **chưa loại bỏ tất cả race** với loader đã đọc v7 trước commit.

Trong Spring, có thể tạo một domain event khi transaction cập nhật thành công và lắng nghe ở pha AFTER_COMMIT:

~~~java
public record ProductChanged(String tenantId, long productId) {}

@Service
public class ProductCommandService {
    private final ProductRepository repository;
    private final ApplicationEventPublisher publisher;

    @Transactional
    public void rename(String tenantId, long id, String newName) {
        repository.updateName(tenantId, id, newName);
        publisher.publishEvent(new ProductChanged(tenantId, id));
    }
}

@Component
public class ProductCacheInvalidator {
    private final ProductCache cache;

    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    public void onChanged(ProductChanged event) {
        cache.invalidate(event.tenantId(), event.productId());
    }
}
~~~

Đây là khung mã giải thích **thời điểm invalidation**, thiếu constructor/import và các thành phần hạ tầng. `@TransactionalEventListener(AFTER_COMMIT)` gắn xử lý với transaction theo semantics Spring, nhưng **event trong bộ nhớ không tự lưu bền qua crash**. Nếu ứng dụng chết sau DB commit nhưng trước khi invalidation chạy xong, Redis có thể giữ entry cũ.

Với yêu cầu giao nhận đáng tin cậy, cân nhắc **transactional outbox**, consumer idempotent, retry và cơ chế reconciliation/version. `@CacheEvict` ở một method riêng có thể tiện dụng, nhưng không nên mặc định nó luôn thực thi sau commit nếu chưa xác minh thứ tự advice/transaction và đường gọi qua proxy.

## 15. Race quan trọng: DEL thành công nhưng key cũ quay lại

~~~mermaid
sequenceDiagram
    participant A as Reader / loader A
    participant D as Nguồn chuẩn
    participant B as Writer B
    participant R as Redis
    A->>R: GET K
    R-->>A: nil
    A->>D: Load K
    D-->>A: version 7
    Note over A: A tạm dừng trước SET
    B->>D: Commit version 8
    B->>R: DEL K
    R-->>B: 0 (K đang vắng mặt)
    A->>R: SET K=version 7 EX 90
    Note over R: Key cũ hồi sinh sau invalidation
~~~

Ở đây lệnh DEL **hoạt động đúng** nhưng chỉ xóa entry hiện có tại thời điểm nó chạy; A chưa kịp SET nên DEL trả 0. Sau đó A ghi v7 và làm dữ liệu cũ quay lại (stale resurrection).

Hệ quả:

- `DEL` không tạo hàng rào cấm SET cho key.
- `EXISTS` trước DEL không giúp, vì key vẫn có thể thay đổi ngay sau lệnh.
- `GET + PTTL` trong cùng pipeline không tự làm loader biết source version mới.
- Chỉ sử dụng distributed lock cũng không chứng minh freshness nếu loader giữ bản cũ, lease hết hạn hoặc event invalidation không liên kết với version.

Các lựa chọn theo ngân sách nhất quán:

1. **Source version trong value** và **conditional publish** tại nơi nhận, nơi lưu biết phiên bản tối thiểu đã được commit/được công bố.
2. **Generation/epoch namespace**: loader cũ ghi vào generation cũ; writer chuyển active generation theo một phép so sánh phiên bản nguyên tử phù hợp.
3. **Đường đọc có thẩm quyền** cho thao tác quyết định, không dựa vào cache khi freshness phải mạnh.
4. **TTL ngắn và invalidation lại** như biện pháp giảm thời gian stale nếu ứng dụng cho phép eventual consistency; không coi chúng là bảo đảm tuyệt đối.

Không phải mọi catalog đều cần một giao thức fencing phức tạp. Nhưng khi dữ liệu nhạy cảm, “đã DEL Redis sau commit” **không đủ để chứng minh đã hết trả dữ liệu cũ**.

## 16. Nếu cần đọc value và TTL ở cùng một thời điểm Redis

Khi quan sát/diagnose, `GET` rồi `PTTL` thường đủ dù có race; giá trị snapshot chỉ là gần đúng. Nhưng một số luồng cần nhận **value và TTL nhất quán trong phạm vi cùng một thao tác Redis**.

Một Lua script chỉ đọc đúng **một key**:

~~~lua
-- KEYS[1] = key dạng Redis string.
local value = redis.call("GET", KEYS[1])
local ttlMillis = redis.call("PTTL", KEYS[1])
return {value, ttlMillis}
~~~

Script chạy như một đơn vị trên Redis server theo semantics của lệnh Lua; các lệnh Redis khác không chen vào **giữa GET và PTTL trong cùng lần chạy script**. Ứng dụng cần xử lý Redis nil/false trong mảng kết quả và các giá trị `-2`, `-1` đúng.

Tuy nhiên:

- **Đây là snapshot trạng thái Redis**, không phải chứng minh giá trị Redis cùng version với database.
- Nếu key hết hạn/evicted trước lúc script chạy, kết quả vẫn là nil và TTL -2.
- Script có overhead; không dùng nó thay `GET` trên mọi request chỉ vì muốn “chắc chắn hơn” khi hợp đồng không cần TTL.
- Với Redis Cluster, script một key được định tuyến theo slot của key; nếu truy cập nhiều key, cần thiết kế theo ràng buộc cùng hash slot.
- Không dùng script dài, vòng lặp unbounded hoặc logic gây blocking trên Redis để lấy thông tin vốn có thể đo bằng sampling.

**Quan trọng:** một lần Redis GET trả snapshot hợp lệ trong thời điểm Redis xử lý nó; không có kỹ thuật nào ở đây tự tạo transaction đồng thời với DB update ngoài Redis.

## 17. Đọc và xóa có điều kiện: khi DEL vô điều kiện có thể nhầm phiên bản

Đôi khi caller muốn xóa **chỉ khi key vẫn giữ đúng value/token mình đang quản lý**. Nếu làm:

~~~text
A: GET K -> "old-value".
B: SET K "new-value" EX 90.
A: DEL K.
~~~

A vô tình xóa bản mới của B. Với cache-aside thông thường, một invalidation lặp gây thêm miss có thể chấp nhận được; nhưng nếu dùng key như **lease token, trạng thái điều phối hoặc snapshot theo version**, điều kiện xóa có thể rất quan trọng.

Một Lua compare-and-delete nguyên tử cho **một key string**:

~~~lua
-- KEYS[1] = key; ARGV[1] = value/token đang được sở hữu.
if redis.call("GET", KEYS[1]) == ARGV[1] then
    return redis.call("DEL", KEYS[1])
end
return 0
~~~

Mẫu này đặc biệt quan trọng khi giải phóng Redis lease: owner cũ không được xóa khóa của owner mới sau khi lease hết hạn. Với dữ liệu cache lớn, so sánh toàn bộ payload có thể đắt/không phù hợp; có thể dùng một **version/token riêng và thiết kế dữ liệu** cho phép kiểm tra nguyên tử ở cùng slot.

**Đừng nhầm compare-and-delete với quyền truy cập nghiệp vụ.** Một token trong cache không thay thế authorization. Nếu dùng `GETDEL` thay cho compare-and-delete, thao tác sẽ xóa key **bất kể value/version đang là gì**, không phù hợp để nhả khóa của chủ cũ.

## 18. Caffeine L1 + Redis L2: một lần DEL Redis chưa xóa toàn bộ bản sao

~~~mermaid
flowchart LR
    A["JVM A"] --> CA["Caffeine L1 A: v7"]
    B["JVM B"] --> CB["Caffeine L1 B: v7"]
    C["JVM C"] --> CC["Caffeine L1 C: MISS"]
    CA -.-> R[("Redis L2: v7")]
    CB -.-> R
    CC --> R
    W["Writer commit v8"] --> D["DEL Redis L2 key"]
    D --> R
    N["Event / version invalidate"] -.-> CA
    N -.-> CB
~~~

Giả sử Redis key đã bị DEL, nhưng Caffeine của JVM A vẫn còn value v7 và trả HIT. Request của A **không đi tới Redis**, vì thế DEL Redis không thể tự kích hoạt việc A tra nguồn mới.

Các chính sách có thể kết hợp:

| Cách làm | Lợi ích | Giới hạn |
| --- | --- | --- |
| TTL L1 ngắn | Hội tụ khi entry hết hạn | Có thể tái nạp value cũ từ L2; không bảo đảm read-your-writes |
| Phát sự kiện invalidation sau commit | Giảm stale trên các JVM nhận sự kiện | Redis Pub/Sub thông thường không có replay khi subscriber offline |
| Dùng source version/epoch | Chặn một số stale load/publish | Cần phiên bản đáng tin và compare tại nơi dùng |
| Không cache L1 dữ liệu cần nhất quán mạnh | Ít bản sao local cần xóa | GET Redis/source tăng |
| Read-your-writes bằng minimum version | Người vừa ghi không nhận version thấp hơn | Cần cách truyền và xác minh version |
| Đọc có thẩm quyền ở bước ra quyết định | Giữ đúng bất biến nghiệp vụ | Tốn chi phí nguồn |

Từ góc nhìn vận hành, **một key có thể bị xóa ở Redis và vẫn tồn tại hợp lệ trong Caffeine L1** cho tới khi policy L1 xử lý nó. Điều này phải nằm trong hợp đồng độ mới đã chấp nhận, hoặc cần cơ chế loại bỏ bản sao stale có bảo đảm phù hợp.

## 19. Negative caching: xóa đúng lúc từ NOT_FOUND sang FOUND

Một cache có thể lưu sentinel `NOT_FOUND` để chống **cache penetration** với những ID không tồn tại được hỏi lặp lại:

~~~redis
SET product:v2:t7:999 '{"kind":"NOT_FOUND"}' EX 15
TTL product:v2:t7:999
~~~

Sau vài giây, người quản trị **tạo sản phẩm 999** trong database. Nếu không invalidation, key Redis vẫn chứa `NOT_FOUND` trong phần TTL còn lại, làm API trả 404 sai.

Luồng đúng theo hợp đồng:

1. Create sản phẩm trong nguồn chuẩn rồi **commit**.
2. Xóa/invalidate key negative ở Redis và các L1 liên quan.
3. Đường đọc sau đó thấy MISS, truy vấn nguồn hoặc dữ liệu generation mới rồi cache `FOUND`.
4. Nếu yêu cầu thấy ngay bản ghi vừa tạo, cần tránh cửa sổ invalidation không tới/loader cũ SET lại negative; cân nhắc minimum source version hoặc đọc có thẩm quyền.

Chỉ cache kết quả âm khi nguồn thực sự xác nhận không tồn tại. **Timeout, HTTP 503, không đủ quyền hoặc read replica chưa đồng bộ không phải bằng chứng vắng mặt.**

`TTL = -2` chỉ nói key không có tại Redis lúc kiểm tra; nó **không chứng minh** sản phẩm đã tồn tại hoặc chưa tồn tại trong DB. Ngược lại, TTL dương của `NOT_FOUND` chỉ nói sentinel còn sống, không chứng minh kết quả 404 vẫn đúng khi bản ghi có thể vừa được tạo.

## 20. Xóa theo pattern: vì sao cần tránh KEYS trong đường production

Redis có lệnh `KEYS pattern`, nhưng quét toàn keyspace trên node có thể tốn thời gian và gây blocking/tác động latency. **Không dùng `KEYS product:*` trong request path** hoặc một công việc cleanup lớn của cụm.

`SCAN` có thể duyệt keyspace theo cursor theo từng lô:

~~~redis
SCAN 0 MATCH product:v2:t7:* COUNT 100
~~~

Redis trả **cursor tiếp theo** và một tập key phù hợp cho bước đó. Lặp tới khi cursor trả về 0. Tuy nhiên:

- `COUNT 100` là gợi ý khối lượng công việc, **không bảo đảm trả đúng 100 key** hoặc 100 key match.
- Một vòng SCAN không tạo snapshot nguyên tử. Key có thể được thêm/xóa trong khi duyệt; một số key có thể được trả trùng, và kết quả có giới hạn nhất quán theo tài liệu lệnh.
- Trong Redis Cluster, `SCAN` duyệt keyspace của **node được kết nối** theo cơ chế driver/cluster; không mặc định SCAN một node thấy mọi key của toàn cluster.
- Khi xóa, dùng DEL/UNLINK theo **batch nhỏ có rate limit**, kiểm tra lỗi và không trộn key vừa được tái tạo; `UNLINK` có thể giúp giảm chi phí giải phóng cấu trúc lớn.
- Khi quy tắc xóa là “toàn bộ phiên bản catalog cũ”, giải pháp **versioned namespace/generation + đổi con trỏ** thường an toàn và dễ vận hành hơn việc SCAN xóa đồng loạt ngay trên đường request.

**SCAN kết hợp DEL không nguyên tử.** Giữa lúc SCAN trả key và lúc DEL chạy, writer có thể đặt phiên bản mới vào cùng key. Nếu không thể chấp nhận xóa nhầm, dùng namespace version hoặc conditional delete thay vì retry DEL vô hạn.

### Key naming phải hỗ trợ xóa có mục đích

Ví dụ:

~~~text
product:v3:tenant:t7:id:42
product:v3:tenant:t7:id:43
catalog-list:v2:tenant:t7:category:books:page:1
~~~

Chỉ xóa prefix product không tự xóa cache kết quả danh sách có chứa sản phẩm vừa cập nhật. **Đồ thị phụ thuộc invalidation** phải được thiết kế theo nghiệp vụ, không chỉ dựa trên pattern string.

## 21. Redis Cluster, replica và ranh giới multi-key

Trong Redis Cluster, key được ánh xạ vào **16.384 hash slot**. Một số lệnh multi-key yêu cầu các key cùng slot; dùng nhiều key khác slot trong một DEL/transaction/script có thể gặp `CROSSSLOT` hoặc cần client chia lệnh theo khả năng driver.

~~~redis
CLUSTER KEYSLOT product:{t7:42}:view
CLUSTER KEYSLOT product:{t7:42}:price
CLUSTER KEYSLOT product:{t7:43}:view
~~~

Hai key có hash tag `{t7:42}` được chủ ý đặt cùng slot. Nhưng không nên đặt **mọi sản phẩm tenant t7** vào cùng hash tag `{t7}` chỉ để xóa nhiều key trong một lần, vì điều đó có thể tạo **hot slot** làm một node gánh nhiều tải.

Hướng an toàn:

- Dùng `GET`, `TTL`, `PTTL`, `DEL`, `UNLINK` **một key** khi nghiệp vụ chỉ cần một key.
- Nếu thật sự cần thao tác nhiều key atomically trên một slot, nhóm **tập nhỏ có bất biến chung**, không collocate toàn bộ dataset nóng.
- Với nhiều key phân tán, chia nhóm theo slot hoặc dùng client driver phù hợp, nhưng **không coi kết quả gộp nhiều slot là một transaction chung**.
- Nếu đọc từ Redis read replica, cần xem xét replication lag: một `GET` hoặc `TTL` tại replica có thể phản ánh trạng thái chưa bắt kịp master, theo mô hình replication/driver.
- Lệnh timeout hoặc failover có thể khiến client không biết thao tác xóa đã được áp dụng chưa; retry/đối soát phải xét concurrency với writer mới.

Redis có thể dùng TLS/ACL để hạn chế lệnh và namespace theo người gọi; không ghi token truy cập, dữ liệu nhạy cảm hoặc raw PII vào key hay log diagnostics.

## 22. Kiểm tra TTL trong vận hành mà không gây thêm tải

Một dashboard hữu ích không chỉ đo hit rate:

| Metric | Điều cần xác minh | Cách diễn giải |
| --- | --- | --- |
| GET hits/misses theo cache name | Cache có tránh được nguồn lookup không? | Hit rate cao không đồng nghĩa dữ liệu đủ mới |
| `TTL = -1` trong mẫu key cache | Có key bị mất expiration không? | Phải so với chính sách của loại key |
| Phân bố PTTL/TTL của mẫu key | Có nhiều key sắp hết hạn đồng loạt không? | TTL jitter và refresh có thể cần |
| `expired_keys` | Số key Redis xử lý là hết hạn | Không đồng nghĩa toàn bộ cache miss do expiration |
| `evicted_keys` | Key bị loại vì áp lực bộ nhớ | Có thể gây cache miss trước TTL |
| `used_memory`, `maxmemory` | Cache có gần mức giới hạn không? | Xem memory fragmentation/overhead theo môi trường |
| DEL/UNLINK rate | Invalidation/cleanup có tăng bất thường không? | Xóa quá nhiều có thể gây miss burst |
| Source/DB QPS | Miss có đổ tải sang nguồn không? | Phân biệt cold start với tăng traffic |
| Invalidation lag, stale-read count | Bản sao cũ còn được phục vụ bao lâu? | Chỉ số quan trọng của tính đúng đắn |
| Redis latency, client timeout | Tầng cache có trở thành bottleneck không? | GET nhanh trong benchmark chưa đủ |

Có thể dùng `INFO stats`, `INFO memory`, `INFO keyspace`, sampled `PTTL` và một số công cụ `MEMORY USAGE key` theo quyền/quy trình vận hành để điều tra. **Không chạy TTL hoặc MEMORY USAGE cho hàng triệu key mỗi request**: hệ thống giám sát cũng có thể tạo chi phí lớn.

### Nghi ngờ entry không bao giờ hết hạn

Quy trình kiểm tra:

1. Xác nhận **đúng key và node/namespace** với đường ghi của ứng dụng.
2. `GET`/TYPE khi cần để biết key có tồn tại và đúng kiểu hay không.
3. `PTTL` để phân biệt `-2` vắng mặt, `-1` không có expiration và giá trị không âm.
4. Rà đường `SET` có thiếu `EX/PX` hoặc cố ý `KEEPTTL`/`PERSIST` không.
5. Rà code refresh có dùng `GETEX` gia hạn TTL trên mọi lượt đọc không.
6. Đo tác động thật: key nào cần xóa, đã có TTL/invalidation hợp đồng chưa, có stale hay tăng memory không.

Một snapshot `PTTL = -1` tự nó không đủ để xác định “ai đã quên EXPIRE”. Cần trace đường ghi và so sánh cấu hình policy.

## 23. Kiểm thử lệnh Redis và race có thể tái hiện

### A. GET, TTL và TTL âm

1. Dùng một namespace test riêng, đảm bảo key ban đầu vắng mặt.
2. Chạy `GET K` và `TTL K`; kỳ vọng GET nil, TTL `-2`.
3. Chạy `SET K V` không EX, rồi TTL; kỳ vọng `-1`.
4. Chạy `EXPIRE K 5`, TTL/PTTL; kỳ vọng thời gian không âm theo thang đo tương ứng khi chưa hết hạn.
5. Chờ hoặc điều khiển clock/harness để key hết hạn rồi kiểm tra TTL trở về `-2`.
6. Đừng assert `TTL == 5` chính xác với network/clock thực.

### B. DEL và UNLINK

1. Tạo K, `DEL K` → có một key bị xóa.
2. `DEL K` lần nữa → 0 nếu không có writer khác tạo lại.
3. Tạo key lớn theo môi trường test; `UNLINK` và xác minh GET nil sau lệnh.
4. Đo latency của DEL/UNLINK trên value lớn; không tuyên bố bộ nhớ vật lý được giải phóng ngay sau UNLINK.
5. Thử một writer đặt lại K giữa hai lần DEL để hiểu rủi ro retry xóa nhầm.

### C. Ghi đè làm mất hạn

1. `SET K v1 EX 30`.
2. `TTL K` là số dương khi mới ghi.
3. `SET K v2` không tùy chọn expiration.
4. `TTL K = -1`; xác minh lỗi nếu policy cache đòi TTL.
5. Thử `SET K v3 EX 30` hoặc `KEEPTTL` khi đúng mục đích, kiểm tra hành vi.

### D. GET + TTL không atomic

1. A gọi GET K và tạm dừng trước PTTL K.
2. B DEL K hoặc ghi value mới với expiration mới.
3. Cho A gọi PTTL.
4. Xác nhận value đã đọc và PTTL có thể không thuộc cùng phiên bản.
5. Lặp với Lua script chỉ đọc GET và PTTL trong một lần thực thi; phân biệt bảo đảm **ở Redis** với dữ liệu nguồn.

### E. DEL rồi loader cũ SET

1. A Redis MISS, đọc v7 và pause trước SET.
2. B DB commit v8 rồi DEL Redis.
3. Cho A SET v7 EX 60.
4. Xác minh stale resurrection có thể xảy ra nếu không có version/fencing.
5. Áp một conditional publish/version policy rồi kiểm thử lại.

### F. Nhiều JVM và negative cache

1. A và B đều giữ L1 Caffeine v7, Redis có v7.
2. Writer commit v8 và DEL Redis.
3. Chỉ A được invalidated, B không; quan sát B vẫn HIT v7.
4. Cho NOT_FOUND được cache, rồi tạo bản ghi; kiểm tra invalidation Redis và L1.
5. Khi DB timeout, xác minh không ghi NOT_FOUND giả hoặc trả 404 vì lỗi nguồn.

### G. Redis Cluster và thao tác nhiều key

1. Tạo key ở các hash slot khác nhau.
2. Thử DEL nhiều key khi lệnh/client yêu cầu cùng slot; quan sát `CROSSSLOT` hoặc hành vi split theo driver.
3. Chạy GET/DEL từng key, theo dõi đúng node/slot.
4. Thử key có cùng hash tag theo nhóm nhỏ và đánh giá rủi ro hot slot nếu tag quá rộng.

Kiểm thử race nên dùng **barrier/latch, fake repository, hooks sau GET/DB read và trước SET**, không chỉ sleep ngẫu nhiên. Đối với Redis thật, kiểm tra version/command behavior theo phiên bản server và driver được sử dụng.

## 24. Tình huống tổng hợp: API sản phẩm cập nhật thường xuyên

Bối cảnh: dịch vụ `GET /products/{id}` có 8 Spring Boot instance, Caffeine L1 TTL 20 giây, Redis L2 TTL 120 giây, DB là nguồn chuẩn. Sản phẩm thay đổi tên, giá hiển thị và trạng thái tồn kho; một phần request hỏi ID không tồn tại.

**Sự cố quan sát:**

- Sau cập nhật sản phẩm, một số người dùng vẫn đọc v7 trong khi DB đã v8.
- Một số key Redis có `TTL = -1` dù chính sách yêu cầu hạn tối đa hai phút.
- Khi nhiều key hết hạn cùng đợt, DB QPS tăng và p99 xấu đi.
- Đội vận hành chạy `DEL` Redis nhưng vài JVM vẫn trả dữ liệu cũ do Caffeine L1.
- Một loader chậm có thể SET v7 sau khi writer đã commit v8 và DEL.

**Kế hoạch sửa có kiểm chứng:**

1. **Chuẩn hóa key:** gồm schemaVersion, tenantId, productId và chiều dữ liệu ảnh hưởng kết quả; không để trộn tenant.
2. **Chuẩn hóa ghi TTL:** dùng `SET key value EX seconds` cho bản sao Redis; rà đường ghi thiếu EX và các thao tác `GETEX` kéo dài hạn.
3. **Đọc đúng semantics:** `GET` phân biệt nil, cached NOT_FOUND, deserialize failure và Redis timeout. Không thêm EXISTS trước GET một cách máy móc.
4. **Xóa sau DB commit:** DEL/UNLINK theo key liên quan, đồng thời invalidation Caffeine L1 trên các JVM. Xác định delivery/replay và cửa sổ stale cho event.
5. **Xử lý stale loader:** với dữ liệu nhạy độ mới, dùng source version/generation và conditional publish; không chỉ tin DEL.
6. **Chống stampede:** Caffeine local single-flight và, nếu cần theo số liệu, phối hợp nguồn giữa nhiều instance; TTL jitter cho nhiều key độc lập hết hạn đồng thời.
7. **Negative cache:** NOT_FOUND có TTL ngắn, xóa khi create; không cache lỗi nguồn hoặc kết quả quyền.
8. **Giám sát:** sampled PTTL, key không expiration, expired/evicted keys, source QPS, Redis timeout, invalidation lag và version mismatch.
9. **Thử lỗi:** kill/restart instance, Redis timeout, event loss, pause loader và GET/PTTL race.
10. **Giữ nguồn có thẩm quyền:** giao dịch giá chốt, tồn kho giữ hàng và quyền bị thu hồi được kiểm tra ở source, không dựa vào TTL Redis như cam kết đúng tuyệt đối.

Ví dụ đọc key từ giao diện vận hành:

~~~redis
GET product:v2:t7:42
PTTL product:v2:t7:42
TYPE product:v2:t7:42
~~~

Nếu `PTTL` trả `-1`, cần rà đường `SET` hoặc `PERSIST`, nhưng **không tự xóa production key ngay khi chưa biết quyền và ảnh hưởng nghiệp vụ**. Nếu `PTTL = -2`, đây chỉ là trạng thái cache, không phải kết luận bản ghi database đã bị xóa.

## 25. Các anti-pattern và checklist ra quyết định

| Anti-pattern | Vì sao nguy hiểm? | Thay bằng |
| --- | --- | --- |
| `EXISTS` rồi `GET` và tin chắc key còn | TOCTOU và round trip thừa | GET trực tiếp, kiểm tra nil |
| `GET` nil → trả 404 ngay | MISS khác NOT_FOUND | Tra nguồn, negative caching theo policy |
| `TTL = -1` được coi như không tồn tại | Thực chất key tồn tại không expiration | Xử lý đúng ba trạng thái TTL |
| `SET key value` sau `SET EX` và quên hạn | Ghi đè bỏ TTL | SET kèm EX/PX hoặc KEEPTTL chủ ý |
| Dùng GETEX cho mọi request để “giữ cache nóng” | Sliding TTL có thể che stale lâu | GET thuần hoặc freshness bound riêng |
| DEL Redis rồi tin đã xóa mọi Caffeine L1 | L1 local vẫn có thể HIT | Invalidation đa replica/version |
| DEL trước DB commit | Reader có thể nạp lại bản cũ | Invalidation sau commit và xử lý stale loader |
| DEL sau commit và tuyên bố không thể stale | Loader cũ có thể SET lại | Conditional publish/version khi cần |
| Retry DEL vô điều kiện khi timeout | Có thể xóa key mới vừa được ghi | Idempotency/namespace/version, kiểm tra concurrency |
| UNLINK và kỳ vọng RAM giảm ngay tức thì | Memory reclaim có thể đến sau | Đo used memory, cleanup queue và latency |
| KEYS prefix lớn trên production | Quét keyspace gây tải, có thể block | SCAN có rate limit hoặc versioned namespace |
| TTL như bằng chứng business data mới nhất | TTL chỉ là metadata thời hạn Redis | Source version/authority read |
| Dùng multi-key DEL qua mọi Redis slot | Có thể CROSSSLOT hoặc split không atomic | Theo slot/đơn key, hợp đồng rõ |
| Dùng TTL/PTTL trên mọi request | Tăng QPS cache và không sửa freshness | Sampling, monitoring, nguồn có thẩm quyền |
| Cache timeout/403 như NOT_FOUND | Trả kết quả nghiệp vụ sai và lộ quyền | Phân biệt lỗi nguồn, quyền, không tồn tại |

**Checklist triển khai:**

1. Redis cache lưu **kiểu value** nào: string, hash hay cấu trúc khác? Lệnh đọc đã đúng loại chưa?
2. `GET` nil có dẫn tới đọc nguồn đúng không, hay bị hiểu sai thành NOT_FOUND?
3. Key có đầy đủ tenant, locale, schema/version và điều kiện quyền thích hợp không?
4. Mọi đường ghi cache có **TTL hợp lý** hoặc cơ chế invalidation đã được chứng minh không?
5. Đã xử lý `TTL = -2`, `-1` và giá trị không âm rõ ràng chưa?
6. Có đường `SET` nào đang làm mất TTL, hoặc `GETEX` vô tình gia hạn TTL không?
7. Xóa sau source commit chưa? Có event loss, đảo thứ tự hoặc loader SET muộn cần xử lý không?
8. Nếu Redis key đã DEL, có L1 Caffeine/CDN nào vẫn giữ value cũ không?
9. `DEL` hay `UNLINK` được chọn theo kích thước key và mục đích; đã có quan sát latency/memory chưa?
10. Có tránh `KEYS` trên đường sản xuất và không coi SCAN là snapshot nguyên tử không?
11. Đã xét Redis Cluster slot, replication lag, Redis outage và kết quả lệnh không rõ khi timeout chưa?
12. Có đo hit/miss, TTL distribution, expired/evicted keys, source QPS, stale-read và p95/p99 không?

## 26. Câu hỏi tự kiểm tra

1. Redis `GET` trả gì khi key không tồn tại, và điều đó khác cached NOT_FOUND thế nào?
2. Vì sao không nên gọi `EXISTS` rồi mới `GET` để “đảm bảo” key tồn tại?
3. Phân biệt chính xác `TTL = -2`, `TTL = -1`, `TTL = 0` và `PTTL = 500`.
4. GET có làm mới TTL của một key không? `GETEX ... EX 60` thì sao?
5. Ghi đè `SET key newValue` không có EX/PX/KEEPTTL ảnh hưởng thế nào đến hạn cũ?
6. Khi nào nên dùng `UNLINK` thay `DEL`, và điều gì không được suy ra về thời điểm memory reclaim?
7. Vì sao DEL trả 0 không chứng minh sản phẩm chưa được cập nhật trong database?
8. `GETDEL` khác `GET` ở điểm nào? Có phù hợp cho endpoint xem sản phẩm không?
9. Vì sao GET và TTL đặt trong một pipeline vẫn không thành snapshot nguyên tử?
10. Nếu cần đọc value và PTTL trong một lần trên Redis, Lua có thể bảo vệ ranh giới nào và không bảo vệ được gì với DB?
11. Điều gì xảy ra khi loader đọc v7 trước commit v8 nhưng SET Redis sau DEL?
12. Vì sao xóa Redis không xóa được bản sao Caffeine L1 của JVM khác?
13. Làm sao xử lý cached NOT_FOUND nếu bản ghi được tạo mới trước khi TTL hết?
14. Tại sao SCAN + DEL không là một snapshot/transaction xóa nguyên tử?
15. Redis Cluster có thể báo lỗi gì nếu DEL nhiều key khác hash slot?
16. Những metric nào phân biệt expiration, eviction và invalidation?
17. Khi nào một lần retry DEL hoặc INCR sau timeout có thể không còn an toàn với dữ liệu mới?
18. Hãy thiết kế đường cập nhật product 42 sau commit, invalidation nhiều tầng và kiểm tra version trong khi có hai loader đồng thời.

## 27. Kết luận: lệnh đơn giản cần được đặt vào đúng hợp đồng cache

**Đọc, xóa và kiểm tra thời hạn của khóa Redis là ba thao tác cơ bản nhưng có ý nghĩa khác nhau.** `GET` cho biết value tại thời điểm đọc, `DEL`/`UNLINK` làm key không còn tồn tại theo thao tác Redis, còn `TTL`/`PTTL` cho biết metadata thời hạn hiện hành với các trạng thái `-2`, `-1` và số không âm. Không lệnh nào một mình chứng minh dữ liệu nghiệp vụ còn mới, bảo vệ quyền truy cập hoặc tạo transaction xuyên Redis và database.

Trong **DATA_CACHING**, hãy đặt cache value kèm TTL đúng lúc, invalidation sau source commit, phân biệt lỗi cache với MISS/NOT_FOUND, và tránh scan/xóa không kiểm soát. Khi dùng **Caffeine L1, Redis L2 và Spring Cache**, phải xét bản sao ở từng JVM, loader đến muộn, TTL độc lập, eviction và Redis Cluster. Các thao tác atomic tại Redis hữu ích, nhưng ranh giới đúng đắn cuối cùng vẫn thuộc source có thẩm quyền và phiên bản dữ liệu.

**Sử dụng đúng GET, DEL/UNLINK và TTL/PTTL không chỉ làm hệ thống nhanh hơn: nó giúp giải thích chính xác vì sao một key có, mất hoặc sống lâu hơn dự kiến, và giảm những lỗi cache khó tái hiện khi nhiều tiến trình cùng hoạt động.**
