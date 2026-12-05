# Ảnh hưởng của nguồn đọc là bản sao có độ trễ

> **Học phần:** DATA_CACHING · **Chương:** Nhất quán dữ liệu

Cache thường được đặt trước database để giảm độ trễ và số lượt đọc nguồn. Nhưng “nguồn đọc” không nhất thiết là database primary mới nhất: một ứng dụng có thể đọc từ **read replica** được đồng bộ bất đồng bộ, một search index cập nhật qua sự kiện, hoặc một projection được xử lý theo queue. Khi nguồn đọc bị chậm so với nơi ghi, **cache có thể lưu lại một câu trả lời đã cũ ngay tại thời điểm vừa nạp**. Tệ hơn, entry cũ này có thể có TTL hoàn toàn mới, che khuất trạng thái đã commit ở primary lâu hơn cả thời gian replication lag ban đầu.

Trong module **DATA_CACHING**, ta muốn dùng cache key, TTL, eviction, invalidation và cache phân tán để giảm độ trễ/tải nguồn nhưng vẫn giữ **tính đúng đắn, độ mới và dung lượng**. Bài này giải thích replica lag ảnh hưởng tới cache-aside, negative caching, phân trang, quyền truy cập và read-your-writes; sau đó đưa ra cách định tuyến đọc primary/replica, kiểm tra tiến độ replication, sử dụng version/generation, và vận hành với Redis, Caffeine, Spring Cache.

## 1. Kết quả học tập

Sau bài học, bạn có thể:

1. Giải thích vì sao primary đã commit nhưng replica vẫn có thể trả phiên bản cũ hoặc “không tìm thấy”.
2. Vẽ timeline thể hiện **replication lag + cache miss + nạp cache**, kể cả trường hợp TTL bị “làm mới độ cũ”.
3. Phân biệt các yêu cầu **eventual consistency**, **bounded staleness**, **read-your-writes**, **monotonic reads** và **đọc nhất quán mạnh**.
4. Chọn giữa đọc primary, đọc replica có điều kiện, chờ replica bắt kịp, hoặc không cache đường đọc nhạy cảm.
5. Áp dụng version/commit position để quyết định một cache hit hoặc một lần nạp từ replica có đáp ứng yêu cầu không.
6. Tránh negative-cache sai, stale fill sau invalidation, request đồng thời làm stampede và stale tại các tầng Redis/Caffeine.
7. Thiết kế metric, kiểm thử với replica cố ý bị trễ và tiêu chí SLO để chứng minh hệ thống đúng.

## 2. Replica có độ trễ là gì?

Giả sử hệ dữ liệu dùng một **primary** nhận các lệnh ghi và một hoặc nhiều **read replica** phục vụ truy vấn đọc. Trong mô hình sao chép bất đồng bộ, primary có thể xác nhận transaction đã commit trước khi replica áp dụng đầy đủ thay đổi:

~~~mermaid
flowchart LR
    W["Writer / Command API"] --> P["Primary database"]
    P -->|"Log/WAL hoặc stream thay đổi"| R1["Read replica 1"]
    P -->|"Log/WAL hoặc stream thay đổi"| R2["Read replica 2"]
    Q["Query API"] --> C["Redis / Caffeine cache"]
    C -->|"Cache miss"| R1
~~~

**Replication lag** là mức mà một replica còn chậm so với trạng thái đã commit ở primary. Có thể đo bằng khoảng thời gian, khoảng cách vị trí log, hoặc mức chậm của một transaction cụ thể, nhưng các số đo không hoàn toàn đồng nghĩa.

### 2.1. Timeline một thao tác ghi

~~~text
10:00:00.000  Primary: product 735 đang ở version 41, price=1.200.000
10:00:00.100  Writer commit version 42, price=1.100.000 ở primary
10:00:00.110  API ghi trả thành công theo hợp đồng
10:00:00.200  Replica vẫn đang ở version 41
10:00:01.500  Replica áp dụng version 42
~~~

Trong khoảng 10:00:00.100 đến trước 10:00:01.500, một request đọc replica **có thể** nhận version 41, dù primary đã commit version 42. Đây không nhất thiết là lỗi database; đó có thể là hành vi đã được chấp nhận trong mô hình replication bất đồng bộ.

### 2.2. Nguồn nào là “mới nhất”?

| Thành phần | Chứa gì tại 10:00:00.200? | Điều có thể bảo đảm |
| --- | --- | --- |
| Primary | Version 42 đã commit | Trạng thái đã commit theo mức isolation/read semantics được chọn |
| Replica 1 | Có thể vẫn version 41 | Trạng thái đã replay tới một tiến độ nhất định |
| Replica 2 | Có thể đã version 42 | Phụ thuộc độ trễ của riêng replica 2 |
| Redis | Version nào được ghi cache gần nhất | Không tự biết primary đã đổi |
| Caffeine của mỗi instance | Value local, có thể khác Redis | Không tự đồng bộ với instance khác |

Không coi tất cả replica có cùng tiến độ. Một load balancer có thể lần lượt chuyển request sang replica nhanh rồi replica chậm: người dùng thấy giá mới, sau đó **thấy lại giá cũ** nếu đường đọc không có cơ chế bảo đảm monotonic reads.

### 2.3. Replica lag không chỉ có ở database

Search index, materialized view và read model được xây bằng sự kiện cũng là các nguồn đọc có thể chậm:

- PostgreSQL replica chưa replay một transaction.
- Search index chưa nhận event sản phẩm vừa tạo.
- Read projection của CQRS chưa áp dụng thông điệp đơn hàng mới nhất.
- Service downstream có local cache hoặc polling, nên tiếp tục trả bản cũ.

Mọi đường nạp cache từ nguồn **eventually consistent** cần xác định: “Đây là câu trả lời đúng tại tiến độ nào, và tiến độ đó có đủ cho request hiện tại không?”

## 3. Hậu quả đặc biệt nguy hiểm: cache miss nạp lại bản cũ

Giả sử ứng dụng dùng cache-aside với TTL 10 phút và evict key khi update:

~~~mermaid
sequenceDiagram
    participant W as Writer
    participant P as Primary DB
    participant C as Redis cache
    participant R as Read replica
    participant Q as Query API
    W->>P: UPDATE product version=42
    P-->>W: COMMIT thành công
    W->>C: DEL product:735
    Q->>C: GET product:735
    C-->>Q: Cache miss
    Q->>R: SELECT product 735
    R-->>Q: Version 41 (replica chưa bắt kịp)
    Q->>C: SET version=41 EX 600
    Q-->>Q: Trả version 41
    Note over C,R: Replica bắt kịp version 42 sau đó
~~~

Lúc này database primary và replica đều có version 42, nhưng Redis vẫn giữ **version 41 với TTL mới**. Nếu không có invalidation tiếp theo, các request có thể thấy giá cũ tới khi entry hết hạn hoặc bị eviction.

### 3.1. Tại sao điều này nghiêm trọng hơn replication lag riêng lẻ?

Giả sử replica chậm **1,4 giây**, nhưng cache có TTL **600 giây**. Một cache miss trong cửa sổ lag có thể lưu version cũ đủ lâu khiến độ cũ quan sát được kéo dài **gần 10 phút**, không chỉ 1,4 giây. TTL giới hạn *tuổi của cache entry kể từ lần nạp*, **không giới hạn khoảng thời gian entry chậm hơn primary**.

~~~text
t0       Primary commit v42
t0+0.1s  Cache miss -> replica trả v41 -> cache SET v41 TTL 600s
t0+1.4s  Replica đã replay v42
t0+600s  Cache entry v41 mới hết TTL nếu chưa bị xóa
~~~

**Kết luận:** “Replica lag thấp” không tự đồng nghĩa “cache stale thấp”. Cần kết hợp đo độ trễ replica và **cách ứng dụng dùng kết quả replica để nạp cache**.

### 3.2. Thêm TTL ngắn có đủ không?

TTL ngắn hơn có thể giảm thời gian tồn tại của **một entry** bị nạp cũ, nhưng không tự đảm bảo mọi lần nạp sau đều mới. Nếu replica tiếp tục trễ hoặc các lần cache miss lại đọc snapshot cũ, entry cũ có thể được tạo lại với TTL mới.

Nếu business SLO là “người vừa cập nhật phải thấy dữ liệu mới ở request tiếp theo”, một giải pháp chỉ có TTL, dù rất ngắn, vẫn chưa chứng minh được *read-your-writes*.

## 4. Những dạng sai lệch do đọc replica chậm

| Tình huống | Trên primary | Replica chậm có thể trả | Hậu quả khi cache-aside |
| --- | --- | --- | --- |
| **Update** | Price đã đổi sang B | Value A | Cache lưu A với TTL mới |
| **Create** | ID mới đã tồn tại | Không có bản ghi | Ghi sentinel NOT_FOUND sai |
| **Delete** | Bản ghi đã bị xóa | Bản ghi cũ vẫn tồn tại | Cache “hồi sinh” đối tượng bị xóa |
| **Đổi quan hệ** | ID chuyển danh mục 42 → 43 | Vẫn thuộc danh mục 42 | Cache page/query hai danh mục có membership sai |
| **Đổi trạng thái xuất bản** | Bản ghi chuyển PRIVATE | Vẫn PUBLIC | Có thể hiển thị dữ liệu không còn được phép công khai |
| **Thu hồi quyền** | Người dùng mất quyền | Replica vẫn báo còn quyền | Quyết định truy cập có thể sai nghiêm trọng |
| **Đổi ranking/sort** | Điểm xếp hạng mới | Thứ tự cũ | Các trang phân trang bị lặp/thiếu item |
| **Ghi nhiều bảng** | Transaction đã commit tất cả ở primary | Replica chưa replay transaction | Query có thể thấy trạng thái trước commit; cache chứa projection cũ |

Đối với replication dựa trên log với transaction replay đúng, một replica thường không để lộ **nửa transaction** đã commit theo một snapshot nhất quán; vấn đề là nó có thể đang ở **trạng thái trước transaction**. Không được suy rằng mọi cách nhân bản, read model hoặc downstream projection đều có bảo đảm transaction tương tự.

## 5. Chọn mô hình nhất quán trước khi chọn cache

**Tính nhất quán** là yêu cầu về quan hệ giữa thời điểm ghi và kết quả đọc. Cần mô tả chính xác theo từng API:

| Mức bảo đảm | Ý nghĩa thực tế | Tác động tới replica/cache |
| --- | --- | --- |
| **Eventual consistency** | Nếu không có thay đổi mới và hệ thống hội tụ bình thường, về sau reader sẽ thấy trạng thái mới | Có thể đọc replica/cache cũ trong một khoảng không được bảo đảm cụ thể |
| **Bounded staleness** | Dữ liệu trả về không cũ hơn một giới hạn định nghĩa rõ | Phải xác minh age/version/progress, không suy chỉ từ TTL |
| **Read-your-writes** | Client đã ghi thành công thì những lần đọc tiếp theo của chính client không quay về trước thao tác đó | Cần phiên bản yêu cầu tối thiểu, định tuyến primary hoặc chờ replica |
| **Monotonic reads** | Một client đã đọc được version mới sẽ không thấy lại version cũ hơn ở lần đọc sau | Duy trì watermark phiên, không tùy tiện đọc replica chậm hơn |
| **Strong/read-after-write theo hợp đồng** | Request bắt đầu sau khi write hoàn tất phải thấy thay đổi hoặc mới hơn với phạm vi được định nghĩa | Thường cần đọc/kiểm tra nguồn có thẩm quyền; cache bất đồng bộ đơn thuần không đủ |

### 5.1. Cùng hệ thống, nhiều yêu cầu khác nhau

- Mô tả khóa học công khai có thể chịu eventual consistency vài giây.
- Trang tìm kiếm có thể chấp nhận index lag và TTL ngắn.
- Người vừa tạo khóa học thường muốn **read-your-writes**.
- Cập nhật quyền truy cập/khóa tài khoản thường yêu cầu quyết định nhất quán đủ mạnh; không được dùng stale cache/replica để cấp quyền trái chính sách.
- Checkout, thanh toán và ràng buộc số lượng tồn cần kiểm tra nguồn/bất biến ở nơi ghi.

Không nên tuyên bố mọi endpoint “nhất quán mạnh” hoặc “eventual” mà không nêu rõ **quan sát nào được bảo đảm**, **mô hình lỗi nào được tính đến**, và nguồn/đường cache nào được sử dụng.

### 5.2. “Đọc sau ghi” khác “trả cache hit nhanh”

Nếu cache chứa v41 nhưng client vừa commit v42, một GET cache hit có thể trả v41 **mà không hề chạm replica**. Vì thế giải pháp chỉ định tuyến **cache miss** sang primary vẫn chưa đủ để bảo đảm read-your-writes: **cache hit phải được kiểm tra so với yêu cầu phiên bản tối thiểu**, hoặc request phải bypass cache đó.

## 6. Chiến lược 1: đọc từ primary cho luồng cần dữ liệu mới

Giải pháp dễ hiểu nhất là chọn primary (hoặc một read endpoint có bảo đảm tương đương) cho những lần đọc bắt buộc thấy trạng thái mới:

~~~text
POST /courses -> primary COMMIT -> response kèm trạng thái/version
GET /courses/{id} ngay sau POST -> đọc primary / cache được chứng minh đủ mới
GET danh mục công khai -> có thể dùng cache + replica
~~~

**Ưu điểm:** tránh nguồn replica lag cho luồng quan trọng; đơn giản hơn so với phối hợp tiến độ replication ở mọi lần đọc.

**Chi phí:** tăng lượt đọc primary; có thể ảnh hưởng latency, CPU, connection pool và khả năng mở rộng. Cần đánh giá tải thực; không tự định tuyến tất cả GET sang primary nếu bài toán thực tế không cần.

### 6.1. Sticky read sau ghi

Một phương án là ghi nhận client/session vừa có write rồi buộc các GET của họ đọc primary trong một khoảng thời gian có giới hạn:

~~~text
Session vừa ghi -> route read tới primary trong cửa sổ ngắn
Sau cửa sổ -> thử replica nếu đã bắt kịp hoặc chấp nhận eventual
~~~

Đây là **heuristic** nếu chỉ dùng thời gian: replica có thể trễ lâu hơn cửa sổ, đặc biệt khi replication tắc hoặc failover. Muốn bảo đảm read-your-writes, hãy gắn **minVersion/commit token** và chỉ chuyển sang replica sau khi xác minh nó đạt yêu cầu.

### 6.2. Đừng nhầm `@Transactional(readOnly = true)` với route replica

Trong Spring, `@Transactional(readOnly = true)` có thể thể hiện ý định đọc và cung cấp một số tối ưu/hint cho tầng transaction. Nó **không mặc định buộc truy vấn chạy trên read replica**. Cơ chế routing cần được cấu hình riêng (DataSource routing, read/write split tại proxy/driver, hoặc repository khác). Ngược lại, một cấu hình routing tự động chuyển mọi transaction read-only sang replica có thể phá read-your-writes nếu không xét consistency token.

## 7. Chiến lược 2: chỉ đọc replica đã bắt kịp một mốc yêu cầu

Với hệ hỗ trợ vị trí log/commit token, mỗi request có thể mang mức tiến độ tối thiểu mà nó cần thấy.

Ví dụ một write được xác nhận ở primary và hệ thống tạo một **commit watermark** sau khi transaction đã commit:

~~~text
write response:
    productId: 735
    sourceVersion: 42
    minCommitPosition: P42
~~~

Đường đọc:

~~~text
if cacheEntry is present and proves version/progress >= required:
    serve cacheEntry
else:
    if replicaReplayPosition >= requiredCommitPosition:
        read from replica using a snapshot at/after that position
    else:
        wait bounded time for catch-up OR route primary
~~~

### 7.1. LSN/GTID và watermark không phải một số tùy ý

- Trong PostgreSQL, WAL location/LSN có thể dùng để hiểu tiến độ WAL write/flush/replay. Một **replay position của replica đạt đến commit position thực sự liên quan tới write** có thể là một tín hiệu đủ mạnh, trong những điều kiện cấu hình và snapshot được xác minh. Cần lấy token đúng sau commit, không dùng một con số ghi nhận trước transaction.
- Trong một số cấu hình MySQL, GTID set/executed progress được dùng theo cơ chế tương ứng; không so sánh GTID như số nguyên độc lập hoặc trộn thuật ngữ với PostgreSQL.
- Sau failover, timeline/topology và kiểu token có thể thay đổi; cần quy tắc xác minh hoặc fallback, không so sánh số tùy ý qua nhiều nguồn log.
- “Replica đang chậm 1 giây” **không chứng minh** một write cụ thể đã replay, nhất là ở hệ ít traffic hoặc clock lệch.

**Điểm quan trọng:** tiến độ replica và transaction snapshot phải được liên kết phù hợp. Chỉ query một metric replay rồi mở một giao dịch đọc qua proxy khác không có ràng buộc có thể khiến request bị đưa tới replica chậm hơn. Nếu có nhiều replica, phải kiểm tra **đúng replica thực sự xử lý lần đọc** hoặc dùng một tuyến đọc có cam kết min-position.

### 7.2. Chờ replica bao lâu?

Khi replica chưa đạt watermark, chọn một trong ba nhánh theo ngân sách:

1. **Bounded wait:** chờ một khoảng ngắn để replica bắt kịp, rồi đọc.
2. **Primary fallback:** hết thời gian chờ thì đọc primary nếu còn đủ tài nguyên và request còn deadline.
3. **Fail rõ ràng:** nếu không được phép dùng primary hoặc primary cũng không sẵn sàng, trả lỗi thích hợp thay vì âm thầm trả dữ liệu sai.

Không chờ vô hạn: request sẽ chiếm connection/thread và biến replication lag thành nghẽn API. Cần timeout, backpressure, circuit breaker và metric cho tỉ lệ fallback.

## 8. Chiến lược 3: kiểm tra version của cache entry

Một envelope lưu cùng value:

~~~json
{
  "cacheContractVersion": 3,
  "tenantId": 17,
  "productId": 735,
  "sourceVersion": 42,
  "loadedAt": "2026-01-12T10:00:02Z",
  "value": {
    "name": "Bàn phím cơ",
    "price": 1100000
  }
}
~~~

Nếu client yêu cầu `minSourceVersion=42`, entry `sourceVersion=41` phải bị **bỏ qua** dù còn TTL. Entry version 42 có thể được dùng nếu đủ phạm vi, schema và quyền, đồng thời version biểu diễn đúng phần dữ liệu được yêu cầu.

### 8.1. Phải phân biệt per-record version với commit position

`product.version=42` là version của **một sản phẩm**. Nó không tự chứng minh rằng một query danh sách gồm nhiều sản phẩm hoặc bảng khuyến mại đã phản ánh toàn bộ mutation khác. Với query kết hợp nhiều bảng, cần hiểu **source snapshot/commit position** hoặc generation tương ứng của projection, không so version của một object rồi kết luận cả query đã mới.

Với kết quả “không có ID”, **không có bản ghi để gắn product.version**. Để xác nhận thiếu một đối tượng vừa tạo, phải dùng nguồn đọc đủ thẩm quyền hoặc watermark cho toàn snapshot/namespace. Cache sentinel có thể lưu `checkedAt`, nhưng timestamp đó không tự chứng minh replica đã bắt kịp một write.

### 8.2. Version check khi cache hit có giới hạn

Nếu client **không có** minVersion và hệ thống cũng không truy vấn nguồn, một value `sourceVersion=41` không tự nói nó đã cũ: có thể primary hiện tại vẫn ở 41 hoặc đã là 42. Version trong value là công cụ xác minh **khi có mốc tham chiếu đáng tin**, không phải phép màu tự phát hiện mọi update.

Nếu cần so sánh với version hiện hành mỗi GET, chi phí kiểm tra có thể làm giảm lợi ích cache. Có thể kiểm tra theo nhóm/generation, lấy mẫu hoặc chỉ thực hiện với những request có yêu cầu read-after-write, tùy SLO.

## 9. Invalidation sau commit gặp replica lag như thế nào?

Đường ghi cache-aside thông thường:

~~~text
Primary COMMIT v42
       |
       +--> Evict Redis key
       |
       +--> Request cache MISS -> đọc replica v41 -> SET v41
~~~

Đây là **stale refill** do nguồn đọc chậm, ngay cả khi lệnh invalidation sau commit đã chạy đúng. TTL dự phòng chỉ giới hạn tuổi của entry vừa nạp, không tự loại trừ vấn đề.

### 9.1. Phối hợp invalidation với độ mới nguồn

Một vài lựa chọn:

- **Sau mutation, nạp từ primary:** request trong cửa sổ cần mới dùng primary; các request công khai có thể dùng replica nếu nghiệp vụ chấp nhận.
- **Version/generation fence:** mutation tăng epoch/keyspace có thẩm quyền; cache loader cũ dùng key thế hệ cũ không được phục vụ ở thế hệ mới.
- **Chặn publish nếu nguồn chưa đạt minVersion:** khi cache miss cần phiên bản cụ thể, không ghi result v41 vào cache dành cho v42.
- **Invalidation lần nữa sau khi replica bắt kịp:** chỉ là biện pháp giảm thiểu nếu quy trình được theo dõi; không mặc định giải quyết mọi race, mất event và key mới.
- **Không cache đường đọc nhạy cảm:** đặc biệt với quyền hay nghiệp vụ phải nhất quán ngay.

### 9.2. Version fence cần bảo vệ đúng thời điểm

~~~text
R1 bắt đầu load v41 từ replica.
W  COMMIT v42 và bump generation g20.
R2 dùng g20, load v42, cache v42.
R1 kết thúc muộn và ghi v41 vào key g19.
~~~

Nếu mọi reader mới lấy generation g20 ở nguồn có thẩm quyền, R1 ghi g19 không đầu độc key g20. Nhưng nếu R1 **ghi v41 vào chính key g20** mà không kiểm tra, generation không bảo vệ được. Một conditional put dựa vào `sourceVersion`/epoch cần thực hiện **nguyên tử** (CAS, Lua script theo thiết kế) để tránh “đọc version rồi SET” thành hai thao tác có race.

Quan trọng hơn: CAS chỉ ngăn **v41 ghi đè v42 đang tồn tại**. Nếu cache key g20 còn trống, một bản v41 vẫn có thể lọt vào trừ khi loader xác minh **minVersion/generation của nguồn đọc**. Vì vậy chặn stale refill cần cả **điều kiện nguồn đủ mới** và/hoặc chính sách không publish bản cũ.

## 10. Negative caching: “không tìm thấy” từ replica có thể sai

Tình huống người dùng tạo khóa học:

~~~text
t0: Primary COMMIT course 9999.
t1: Replica chưa replay create, trả 0 dòng.
t2: Cache-aside ghi NOT_FOUND sentinel TTL 60s.
t3: Replica bắt kịp sau 1s.
t4: Các request vẫn hit NOT_FOUND -> 404 tới khi sentinel hết hạn.
~~~

Một lag chỉ 1 giây đã biến thành **60 giây 404 giả**. Nếu hệ thống yêu cầu người tạo thấy course ngay, đây là lỗi nghiêm trọng dù cả Redis và replica đều hoạt động “đúng” theo cấu hình.

### 10.1. Quy tắc negative caching với replica

1. **Không biến timeout hoặc lỗi nguồn thành NOT_FOUND.** Không đọc được không có nghĩa không tồn tại.
2. **Không coi 0 dòng ở replica bất đồng bộ là bằng chứng tuyệt đối** cho request yêu cầu thấy create gần đây.
3. Với read-your-writes, đọc primary hoặc đợi replica đạt commit watermark rồi mới tin kết quả thiếu.
4. Nếu nghiệp vụ chỉ chấp nhận eventual consistency, negative TTL nên ngắn và có invalidation khi create/restore; cần công bố rủi ro 404 tạm thời.
5. Negative key phải gồm tenant/phạm vi phù hợp; không trộn `403` bị ẩn thành 404 với “thực sự không tồn tại”.
6. Một loader đã nhận NOT_FOUND từ replica trước create có thể ghi sentinel **sau** khi create/evict. Cần kiểm soát race hoặc không negative-cache đường đọc đòi consistency mạnh.

### 10.2. Positive stale và negative stale khác nhau

Cache positive lưu bản cũ khi update; cache negative có thể **che khuất sự xuất hiện của dữ liệu mới**. Cả hai đều cần TTL/invalidation, nhưng negative entry thường có thời hạn ngắn hơn và yêu cầu xác minh nguồn chặt hơn nếu đối tượng có thể được tạo bất kỳ lúc nào.

## 11. Query/page và tập hợp bị ảnh hưởng thế nào?

Cache một object theo ID tương đối dễ gắn version. Cache query/page phức tạp vì thay đổi làm một phần tử **bắt đầu** hoặc **ngừng** thỏa điều kiện.

Ví dụ sau create:

~~~text
Primary: category 42 có IDs [101, 102, 103, 9999] (9999 vừa tạo)
Replica: category 42 vẫn có IDs [101, 102, 103]
Cache page: GET category=42&page=0 -> replica trả 3 ID -> cache TTL 5 phút
~~~

Trong 5 phút, page có thể thiếu ID 9999 dù replica đã catch up sau một giây. Tương tự, cập nhật `sortKey` có thể dịch các item giữa nhiều trang: chỉ xóa object cache không đủ.

### 11.1. Membership, count, sort và filter

| Đơn vị cache | Điều bị ảnh hưởng bởi replica lag | Giải pháp thường cân nhắc |
| --- | --- | --- |
| Object ID | Field cũ, đối tượng đã xóa hoặc chưa xuất hiện | Primary/read token/version hoặc TTL phù hợp |
| Query result | ID thiếu/thừa vì filter áp dụng trên snapshot cũ | Generation, revalidate, hoặc chấp nhận eventual theo SLO |
| Page/cursor | Trang dịch, thứ tự cũ, count không đồng bộ | Key đủ filter/sort/page/version, invalidation theo nhóm |
| Collection/top-N | Thứ hạng và membership cũ | Rebuild từ nguồn đủ mới; group generation |
| Negative cache | Replica trả 0 dòng cho ID mới | Không negative-cache trước khi có bằng chứng đủ mới |

Một dependency event cần biết **giá trị trước và sau** (ví dụ chuyển category 42 → 43) để invalidate cả hai nhóm. Nếu invalidation nâng generation nhưng loader mới vẫn query replica chưa bắt kịp, **group mới vẫn có thể được nạp bằng dữ liệu cũ**. Generation và nguồn đủ mới là hai yêu cầu độc lập.

## 12. Cache nhiều tầng: Caffeine L1 và Redis L2

~~~text
Request
   |
   v
Caffeine L1 từng JVM
   |
   v
Redis L2 dùng chung
   |
   v
Read replica (có lag) / Primary
~~~

Một response có thể cũ vì **ba nguyên nhân nối tiếp nhau**:

1. Redis đang chứa value được nạp từ replica chậm.
2. Caffeine L1 giữ value Redis cũ lâu hơn vì TTL/invalidation local.
3. Khi L1 và L2 hết hạn, loader lại đọc replica vẫn chưa đạt mức consistency yêu cầu.

Không tự reset “tuổi nguồn” khi sao value từ L2 vào L1. Nếu entry L2 đã được nạp 5 phút trước rồi L1 ghi lại với TTL 5 phút mới, tổng tuổi dữ liệu có thể lớn hơn dự kiến nếu hệ thống không giữ `loadedAt`/sourceVersion và deadline logic.

### 12.1. Khi một instance bỏ lỡ invalidation

Redis xóa key nhưng Caffeine trên API 3 vẫn giữ value v41. API 3 không tự biết Redis đã evict. Có thể:

- Broadcast invalidation có replay/resync phù hợp.
- Đặt TTL L1 ngắn theo SLO freshness.
- Đọc/kiểm tra generation dùng chung tại thời điểm cần thiết.
- Không giữ L1 cho những quyết định đòi cập nhật quyền tức thời.

Pub/sub đơn thuần không bảo đảm instance offline nhận lại message. Nếu cần giới hạn stale nghiêm ngặt, phải có cơ chế kiểm tra lại trạng thái khi reconnect hoặc đọc một nơi có thẩm quyền.

## 13. Triển khai với Spring Boot: thể hiện consistency requirement

Spring Cache giúp viết cache-aside nhanh bằng `@Cacheable`, nhưng **không tự bảo đảm dữ liệu từ read replica đủ mới**.

### 13.1. Ví dụ dễ sai

~~~java
@Cacheable(
    cacheNames = "productPublicV3",
    key = "#tenantId + ':' + #productId"
)
public ProductView getPublic(long tenantId, long productId) {
    // Trong cấu hình này repository được route sang read replica:
    return replicaRepository.findByTenantAndId(tenantId, productId)
            .orElseThrow(ProductNotFoundException::new);
}
~~~

Nếu một lần miss chạy ngay sau update, phương thức có thể nạp version cũ vào cache. `@CacheEvict` ở đường update có thể đã thực thi thành công mà vẫn phát sinh lỗi này. `@Cacheable` cũng không kiểm tra một minVersion do client gửi trừ khi ứng dụng **tự** thiết kế key, điều kiện và loader phù hợp.

### 13.2. Tách policy đọc khỏi nguồn đọc

Một kiến trúc dễ kiểm soát hơn có thể dùng interface **do ứng dụng định nghĩa**:

~~~java
public record ReadRequirement(
    long minSourceVersion,
    boolean requireReadYourWrites
) {}

public interface ProductSourceReader {
    ProductView readPrimary(long tenantId, long productId);

    // Chỉ trả kết quả khi nguồn replica được xác minh đáp ứng
    // yêu cầu (bao gồm trường hợp NOT_FOUND).
    ProductView readReplicaIfCaughtUp(
        long tenantId, long productId, ReadRequirement requirement);
}
~~~

Hai phương thức là **minh họa abstraction**, không phải API có sẵn của Spring. Logic triển khai phải định tuyến đúng datasource, kiểm tra watermark/nguồn và phân biệt kết quả `NOT_FOUND` được xác nhận với lỗi timeout.

### 13.3. Luồng cache-aside nhận consistency token

~~~text
readProduct(tenant, id, requirement):
    authorize(tenant, id, requester)
    key = cacheKey(tenant, id, contractVersion)
    cached = cache.get(key)

    if cached exists
       and cacheScopeCompatible(cached)
       and cached.sourceVersion >= requirement.minSourceVersion
       and invalidationPolicyAllows(cached):
        return cached.value

    if requirement.requireReadYourWrites:
        result = readPrimaryOrVerifiedReplica(tenant, id, requirement)
    else:
        result = readReplicaWithDefinedEventualPolicy(tenant, id)

    if result is TIMEOUT:
        return SOURCE_UNAVAILABLE             # không cache NOT_FOUND

    if result is CONFIRMED_NOT_FOUND:
        cacheNegativeOnlyIfPolicyAllows(result, requirement)
        return NOT_FOUND

    if result.sourceVersion < requirement.minSourceVersion:
        return CONSISTENCY_NOT_SATISFIED     # hoặc fallback primary

    putIfNotSuperseded(key, result)           # version/epoch check nguyên tử
    return result.value
~~~

Trong hệ thật, `readPrimaryOrVerifiedReplica` phải có deadline và fallback rõ; “không tìm thấy” có thể không có record version nên cần xác minh commit progress/nguồn trước khi tin. `putIfNotSuperseded` giúp tránh ghi lùi **khi cache đã có bản mới**, nhưng chưa chặn nạp bản cũ vào key trống nếu nguồn đọc chưa được xác minh đủ mới.

### 13.4. Một vài lưu ý Spring thực tế

- `@Transactional(readOnly = true)` không tự chọn replica nếu chưa có routing phù hợp.
- `@Cacheable` theo proxy thông thường có thể không chạy nếu gọi **self-invocation** trong cùng bean.
- Key phải chứa tenant, locale, group giá/quyền khi value biến thiên theo những yếu tố này.
- Source version không phải schema version của DTO; đổi serializer/hợp đồng cần cache namespace riêng.
- Exception timeout không được catch rồi trả `Optional.empty()` để biến thành 404.
- Cache manager của Redis/Caffeine quyết định TTL vật lý; TTL không thay version validation.
- Nếu có transaction snapshot dài, cần xem xét isolation và thời điểm snapshot được tạo: một transaction đã bắt đầu từ trước có thể vẫn thấy trạng thái cũ dù query sau một commit mới.

## 14. Đo replication lag và freshness đúng cách

### 14.1. Không dùng một số “lag” duy nhất

| Metric logic | Câu hỏi | Giới hạn |
| --- | --- | --- |
| Replay/commit position gap | Replica còn thiếu bao nhiêu phần log từ primary? | Khoảng cách byte không trực tiếp là số giây; không tự chứng minh một query đọc từ đúng snapshot |
| Replay delay theo thời gian | Replica đang áp dụng update muộn bao lâu? | Có thể khó diễn giải khi nguồn ít giao dịch, clock lệch hoặc metric chỉ báo lần replay gần nhất |
| Read-your-writes success | GET sau POST có thấy version mới theo requirement? | Phải dùng token/trace của chính thao tác |
| Cache sourceVersion lag | Value phục vụ chậm hơn version được xác minh bao nhiêu? | Cần nguồn version có thẩm quyền để so |
| Cache fresh/stale hits | Bao nhiêu request được trả từ cache cũ? | Hit rate tổng không phân biệt correct/stale |
| Replica-fallback-to-primary | Bao nhiêu read phải chuyển primary vì replica chậm? | Tăng làm primary chịu thêm tải |
| Negative-cache false 404 | ID đã có ở primary nhưng cache trả NOT_FOUND | Cần test/đối chiếu an toàn với nguồn |
| Commit-to-visible latency | Từ commit tới khi GET quan sát version mới | Đo đúng SLO người dùng, bao gồm cache/replica |

Với PostgreSQL, các chỉ số tiến độ WAL và thời gian replay hữu ích, nhưng `pg_last_xact_replay_timestamp()` thể hiện timestamp của transaction được replay gần nhất; lấy thời gian hiện tại trừ timestamp đó **không tự chứng minh** replica đang chậm tương ứng trong hệ ít ghi. Khi ít giao dịch, timestamp cũ có thể phản ánh sự yên tĩnh chứ không phải backlog. Cần xem kết hợp vị trí replay, tiến độ từ primary, workload, heartbeat và kiểm tra thực tế theo công cụ đang dùng.

### 14.2. Vì sao replication lag P95 chưa đủ?

Một hệ có P95 lag 400 ms vẫn có thể có đợt lag 20 giây ở P99.9, trong khi negative cache TTL 60 giây hoặc cache object TTL 10 phút khuếch đại độ cũ. Phải đo **độ trễ nhìn thấy commit ở API** cùng với tuổi của entry đã trả, không chỉ nhìn độ trễ replication.

### 14.3. Dashboard tối thiểu

~~~text
Replica:
  replay position / progress
  apply lag, long-tail, replication errors
  per-replica health, failover events

Cache:
  hit/miss per cache name, L1/L2
  sourceVersion, age of served values (sampled safely)
  negative hits, stale refill attempts, version-fence rejects
  expired/evicted keys, memory, refresh failures

Read routing:
  replica reads / primary fallbacks
  bounded-wait latency, consistency requirement failures

Business:
  read-your-writes violations, false 404 after create
  revoked-access exposure checks
  API p95/p99, error rate, source QPS
~~~

Metric label không chứa token, full cache key, user ID hoặc operation ID vì cardinality lớn và nguy cơ lộ dữ liệu. Dùng trace/log hạn chế truy cập để truy tìm một request cụ thể và đối chiếu version/commit token.

## 15. Tác động tới tải nguồn và cache stampede

Điều hướng sang primary khi replica chậm có thể làm tăng tải nguồn ghi. Ví dụ **giả định**:

- API nhận 200 GET/giây.
- Cache hit ratio = 80% → khoảng 40 miss/giây.
- Trong đợt replica lag, 60% miss cần minVersion mà replica chưa đáp ứng.

Ước tính lượng fallback sang primary:

~~~text
40 miss/s × 60% = 24 primary reads/s
~~~

Đây là số lượt đọc thêm có thể xảy ra theo giả định, không phải bảo đảm hiệu năng. Nếu Redis outage làm tất cả 200 GET/giây phải bypass cache, primary có thể nhận tải lớn hơn nhiều. Cần đo capacity, giới hạn đồng thời và deadline. Không nên tự biến trường hợp replica chậm thành **vô hạn retry**.

### 15.1. Khi cùng key bị invalidation

Nhiều request có thể đồng thời miss `product:735` ngay sau commit. Nếu mọi request cùng kiểm tra replica chưa bắt kịp, rồi đều fallback primary, DB có thể chịu một *thundering herd*. Biện pháp:

1. Single-flight theo key trong từng instance để chia sẻ kết quả load.
2. Cross-instance coordination khi cần; lock/lease có timeout và fencing, không khóa vô thời hạn.
3. Giới hạn concurrency/load và retry backoff có jitter.
4. Cache value kèm version để các request cùng minVersion có thể tái sử dụng bản đã đủ mới.
5. Prewarm có kiểm soát từ primary sau commit cho những key cực nóng, nếu chi phí phù hợp.

Jitter TTL giúp tránh nhiều key hết hạn đúng lúc, nhưng không xử lý mọi request cùng miss **một** key nóng. Refresh-ahead/SWR chỉ nên dùng nếu hợp đồng cho phép trả dữ liệu cũ; không được áp dụng cho quyền bị thu hồi.

## 16. Bảo mật và tính đúng đắn không được phụ thuộc vào replica cũ

### 16.1. Thu hồi quyền

Giả sử primary vừa commit `AccessRevoked(user=991, course=735)`. Replica còn trạng thái `ALLOWED` trong vài giây. Nếu API dùng replica để tạo positive authorization cache TTL 5 phút, một lần miss ngay sau commit có thể khiến quyền bị cấp lại trong cache. **Đây không chỉ là vấn đề “stale có thể chấp nhận”** mà là một rủi ro bảo mật.

Với quyền truy cập cần thu hồi tức thời, không dùng kết quả có thể lỗi thời của replica/cache làm quyết định cuối. Cần một nguồn kiểm tra/cơ chế version có mức consistency phù hợp, hoặc thiết kế chính sách thu hồi có giới hạn và xác minh bảo đảm được giới hạn đó.

### 16.2. Đừng nhầm 403 được che thành 404

Một API có thể cố ý trả 404 thay vì 403 để không tiết lộ tài nguyên có tồn tại. Nếu cache sentinel 404 dưới key chỉ có ID, người có quyền hợp lệ có thể bị trả sai vì một user trước đó không có quyền đã tạo negative entry. Cache phải giữ đúng phạm vi tenant/authorization, và **không dùng 404 do không có quyền như NOT_FOUND chung**.

### 16.3. Không trộn dữ liệu giữa tenant hoặc schema

Replica lag không phải nguyên nhân duy nhất của sai lệch. Key `product:735` thiếu tenant, cache value DTO `price` thay kiểu hoặc local cache không nhận event đều có thể gây kết quả sai. Cache key cần bao gồm các chiều nghiệp vụ; schema version tách với sourceVersion; và permission check không được bỏ qua khi cache hit.

## 17. Kiểm thử failure mode bằng các timeline cố ý

| Ca thử | Thiết lập | Kết quả phải quan sát |
| --- | --- | --- |
| Update + replica lag | Primary commit v42, replica giữ v41 | Read yêu cầu v42 không được nhận cache/replica v41 |
| Cache miss sau evict | Evict đúng sau commit nhưng replica chưa catch up | Không publish v41 như một bản được phép cho đường RYW |
| Cache hit cũ | Redis chứa v41, client yêu cầu v42 | Bypass/refetch hoặc validate; không trả v41 |
| Create + negative cache | Primary đã tạo ID, replica trả 0 dòng | Không ghi 404 giả cho client đòi read-after-write |
| Delete + replica lag | Primary xóa ID, replica vẫn thấy | Không “hồi sinh” đối tượng trên đường yêu cầu nhất quán mạnh |
| Chuyển category | Product chuyển 42 → 43 | Query/page cũ và mới phản ánh ngữ nghĩa tương ứng |
| Replica đổi sau load balancing | Replica A đã v42, B còn v41 | Monotonic read theo client được giữ nếu có cam kết |
| Bounded wait hết hạn | Replica chưa tới watermark đúng deadline | Fallback primary hoặc lỗi có kiểm soát, không chờ vô hạn |
| Primary fallback bị quá tải | Nhiều miss buộc về primary | Bulkhead/backpressure và metric phản ánh |
| Refresh v41 về muộn | Loader đã lấy v41, writer commit v42 rồi reader khác ghi v42 | Không ghi lùi cache v42 |
| Cache key g20 trống | Loader có generation mới nhưng replica cũ | Không dùng g20 để “hợp thức hóa” value v41 |
| L1 giữ entry lâu | Redis đã invalidated, Caffeine còn v41 | Không vượt freshness SLO đã cam kết |
| Transaction rollback | Writer định cập nhật nhưng rollback | Không xem là write đã commit để yêu cầu minVersion mới |
| Failover primary/replica | Role hoặc timeline đổi khi request đang đọc | Token/progress không được so sai, fallback theo policy |
| Source timeout | Replica không trả lời, Redis miss | Không chuyển lỗi thành NOT_FOUND |
| Nhiều request miss cùng key | 500 GET cùng chờ cache refill | Loader giới hạn, DB không stampede mất kiểm soát |
| Source ít giao dịch | Replay timestamp đã lâu nhưng không có backlog | Không kết luận sai rằng lag rất lớn |
| Thay schema DTO | Reader mới, Redis còn bytes v2 | Không đọc sai cache contract |

### 17.1. Một bài thử có kiểm soát

~~~text
T0: Primary/replica = product 735 version 41; cache chứa v41.
T1: Chủ động tạm dừng replication trên replica trong môi trường test.
T2: UPDATE primary -> commit version 42.
T3: Invalidate cache key.
T4: GET với minSourceVersion=42.
    Assert: không trả v41 dù Redis miss hoặc replica trả v41.
T5: Cho replication tiếp tục, đợi replica replay commit v42.
T6: GET với minSourceVersion=42.
    Assert: trả v42; cache entry được ghi có version >= 42.
T7: Gọi lại nhiều lần, kể cả đổi replica/instance.
    Assert: người dùng không quan sát phiên bản < 42.
~~~

Không dừng replication trong production để thử nghiệm. Hãy sử dụng môi trường tích hợp, fault injection có kiểm soát hoặc mô phỏng delay với một harness rõ ràng. Khi kiểm tra bảo đảm của WAL/GTID và transaction, nên dùng cấu hình DB thật tương ứng, không chỉ mock một method repository.

## 18. Bài tập tình huống

Nền tảng học trực tuyến có 8 instance Spring Boot, Redis L2, Caffeine L1 và PostgreSQL primary + 2 read replica. Dữ liệu được cache:

- `course-public:v3:tenant:id:locale`: metadata công khai, TTL 10 phút.
- `course-page:v2:tenant:category:sort:page`: trang danh mục, TTL 2 phút.
- `course-not-found:v1:tenant:id`: sentinel khóa học chưa tồn tại, TTL 60 giây.
- `user-enrollments:v3:tenant:user`: danh sách khóa học người học được phép truy cập, TTL 5 phút.

Sau khi giảng viên tạo khóa học 9999 ở primary, API trả thành công; replica 1 bị trễ 8 giây, replica 2 chỉ trễ 200 ms. Một request GET ngay sau POST cache miss, load balancer chuyển tới replica 1 và nhận “không tìm thấy”. Đồng thời, một admin thu hồi quyền xem khóa học của học viên 991; một số instance còn giữ Caffeine entry cũ.

**Câu hỏi:**

1. Vì sao GET course 9999 có thể trả 404 dù POST đã thành công?
2. Nếu cache NOT_FOUND TTL 60 giây, một replica chậm 8 giây có thể gây sai lệch kéo dài ra sao?
3. Với người vừa tạo khóa học, bạn chọn route primary, session stickiness hay commit watermark? Điều kiện để giải pháp bảo đảm read-your-writes là gì?
4. L1/L2 có thể làm dữ liệu cũ tồn tại lâu hơn replica lag bằng những cách nào?
5. Với danh sách page danh mục, tại sao sourceVersion của **một** course chưa đủ để xác nhận cả trang?
6. Thu hồi quyền học viên 991 có được quyết định bằng kết quả replica/cached cũ không?
7. Khi replica chưa bắt kịp, làm sao giới hạn fallback-to-primary để tránh nghẽn?
8. Đề xuất ít nhất sáu metric/ca kiểm thử xác minh freshness và hiệu năng.

### 18.1. Gợi ý lời giải

**1.** Primary commit trước khi replica 1 replay; cache miss đã đọc từ replica chậm nên nhận kết quả không tồn tại ở snapshot cũ.

**2.** Sentinel có thể tiếp tục trả 404 tới khi TTL hết hạn, kể cả sau 8 giây replica đã bắt kịp. Negative caching khuếch đại lag thành khoảng sai lệch theo TTL của entry.

**3.** Đường đơn giản là route request của người tạo về primary tới khi có cơ chế xác nhận replica bắt kịp. Sticky theo thời gian là heuristic; để bảo đảm, dùng token/version từ commit và chỉ đọc replica khi replay đã đạt watermark phù hợp, nếu không fallback primary hoặc trả lỗi theo hợp đồng.

**4.** Redis có thể nạp bản cũ với TTL mới; Caffeine local giữ value lâu hơn và có thể bỏ lỡ invalidation; chuyển value L2 sang L1 nếu reset thời điểm “mới” còn làm tuổi nguồn bị che giấu.

**5.** Page phụ thuộc membership, sort và nhiều bản ghi. Phải xem snapshot/commit progress của nguồn hoặc generation của nhóm phù hợp, không kết luận từ version của một course.

**6.** Không được dùng replica/cached cũ làm quyết định cuối nếu yêu cầu thu hồi tức thời; cần kiểm tra quyền qua điểm có thẩm quyền hoặc cơ chế consistency đúng mức.

**7.** Bounded wait, concurrency limit, backpressure, single-flight theo key, định tuyến có giới hạn và quan sát số primary fallback. Không retry vô hạn.

**8.** Đo commit-to-visible, read-your-writes violation, false negative cache hit, sourceVersion lag, per-replica replay progress, primary fallback rate, cache hit/miss theo tầng, stale response age, DB QPS, p95/p99; kiểm thử failover, replica chậm, create/delete, stale refill, quyền bị thu hồi và multi-instance.

## 19. Checklist thiết kế cache khi nguồn đọc là replica

~~~text
Endpoint nào được eventual consistency? Endpoint nào bắt buộc RYW/strong?
Write ACK có nghĩa gì và token/version nào được cấp sau commit?
Cache hit có được kiểm tra minVersion khi client đã ghi gần đây?
Source query thực sự đọc primary hay replica nào?
Replica được xác minh catch-up theo token/commit position thế nào?
Read snapshot có được gắn với tiến độ đã kiểm tra?
Nếu replica chưa đạt yêu cầu, bounded wait/primary fallback/fail ra sao?
Có timeout, concurrency limit và backpressure cho fallback không?
Cache key có đủ tenant/locale/filter/sort/contract version?
Envelope có sourceVersion, loadedAt và deadline logic phù hợp?
Object version có bị dùng sai để xác nhận query/page nhiều bảng không?
Negative-cache từ replica có thể tạo 404 giả sau create không?
Nguồn trả timeout có bị chuyển nhầm thành NOT_FOUND không?
Evict sau commit có bị loader cũ SET lại dữ liệu cũ không?
Generation/version fence có ngăn cả ghi lùi lẫn nạp vào key trống?
L1 Caffeine, L2 Redis có đồng bộ invalidation/tuổi nguồn không?
Quyền bị thu hồi có được kiểm tra tại điểm tin cậy đủ mới không?
Clock skew, failover, load-balancing giữa replica có làm token sai?
Metrics đo replication progress, commit-to-visible và stale age chứ?
Đã thử replica lag dài, read-after-create, delete, rollback, failover, stampede?
SLO về freshness được chứng minh bằng thử nghiệm tích hợp và quan sát?
~~~

**Ghi nhớ:** Khi cache-aside đọc từ replica có độ trễ, **một cache miss không đồng nghĩa sẽ nạp dữ liệu mới**. Entry có thể được tạo từ snapshot đã cũ và nhận TTL mới; negative cache có thể kéo dài 404 giả; query/page và quyền truy cập có thể sai dù invalidation sau commit đã chạy. Muốn kiểm soát rủi ro, phải xác định hợp đồng nhất quán, chọn đúng nguồn đọc cho từng request, xác minh minVersion/commit progress khi cần, ngăn stale refill và đo độ trễ người dùng thực sự quan sát. Cache nhanh chỉ hữu ích khi **câu trả lời vẫn đủ đúng và đủ mới**.
