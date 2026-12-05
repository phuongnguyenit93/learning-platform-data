# Ảnh hưởng của chuyển đổi nút đến kết nối và tác vụ đang chạy

> **Module:** DATA_CACHING · **Chương:** Redis phân tán
>
> Redis thường nằm trên đường đọc/ghi có lưu lượng cao. Khi một Redis primary hỏng, replica được nâng cấp, một hash slot chuyển sang nút khác hoặc cả cụm được nâng cấp lần lượt, thay đổi không chỉ nằm ở sơ đồ topology. **Các kết nối TCP đang mở, lệnh đang chờ phản hồi, pipeline, transaction, job nền và những yêu cầu người dùng đang xử lý đều có thể chịu ảnh hưởng.** Bài học phân biệt các kiểu chuyển đổi nút, mô tả kết quả có thể xảy ra với từng thao tác và thiết kế phục hồi theo nguyên tắc: giảm độ trễ và tải nguồn nhưng không đánh đổi tính đúng đắn, độ mới hay dung lượng cache.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **failover primary–replica**, **resharding/migration hash slot**, **rolling restart**, **thay đổi địa chỉ/route** và thời điểm chúng làm client phải chuyển nút.
2. Giải thích thay đổi đối với kết nối đang giữ, connection pool, topology cache, `MOVED`, `ASK`, lỗi `READONLY`, timeout và cách Redis client cập nhật routing.
3. Phân loại kết quả lệnh khi mất kết nối: **chưa gửi**, **đã gửi nhưng chưa biết có thực thi**, **đã nhận phản hồi**; tránh biến “timeout” thành “chắc chắn chưa ghi”.
4. Quyết định có retry hay không với `GET`, `SET`, `INCR`, `DEL`, Lua, `MULTI/EXEC`, pipeline và những tác vụ dựa trên lock/lease.
5. Hiểu các rủi ro do replica lag, failover, mất dữ liệu cache, Pub/Sub mất thông báo, Redis Streams consumer và cache stampede sau đổi nút.
6. Thiết kế timeout, backoff, retry budget, topology refresh, bounded concurrency và fallback DB theo yêu cầu freshness.
7. Kiểm thử có fault injection và đo kết quả bằng availability, p95/p99, reconnect, redirect, ambiguous writes, nguồn QPS và số vi phạm độ mới.

## 2. “Chuyển đổi nút” bao gồm những tình huống nào?

Một hệ thống thường có ít nhất ba kiểu vận hành liên quan:

| Tình huống | Thay đổi thực tế | Ảnh hưởng dễ thấy |
| --- | --- | --- |
| **Redis Cluster primary failover** | Replica của một primary được chọn để tiếp quản các hash slot của primary đó | Kết nối tới primary cũ đứt hoặc bị từ chối; client cần biết chủ slot mới |
| **Redis Sentinel failover** | Replica được promote thành primary cho một nhóm primary–replica không dùng Redis Cluster slot routing | Client phải khám phá địa chỉ primary mới qua Sentinel/service discovery |
| **Cluster resharding** | Một số hash slot di chuyển từ primary A sang primary B trong khi cluster vẫn chạy | `MOVED`/`ASK`, đôi khi `TRYAGAIN` với lệnh đa key trong lúc migration |
| **Rolling restart/upgrade** | Một instance được dừng rồi khởi động lại sau khi traffic được chuyển | Kết nối đang sống có thể bị đóng; pool phải tạo lại kết nối |
| **Network partition hoặc DNS/service change** | Một số nút mất đường mạng/đổi IP, route hoặc discovery bị chậm | Connect timeout, read timeout, topology cũ, khả năng ghi bị giới hạn |
| **Thay đổi primary theo quy trình vận hành** | Switchover có chủ đích trước maintenance | Có thể giảm gián đoạn nếu drain, nhưng vẫn có in-flight window |

**Redis Cluster và Redis Sentinel không phải cùng một topology.** Cluster chia không gian key thành **16.384 hash slot**, có nhiều primary và hỗ trợ điều phối chuyển slot. Sentinel theo dõi một nhóm primary/replica và giúp client khám phá primary mới, nhưng **không tự phân chia key theo Cluster slot**. Một client chỉ kết nối qua địa chỉ primary cố định mà không hỗ trợ Sentinel discovery sẽ không tự tìm primary mới.

### 2.1. Đường đi trước và sau failover

~~~mermaid
flowchart LR
    A["API Pod / Redis Client"] -->|"Kết nối cũ"| P["Primary A"]
    P -. "Replication async" .-> R["Replica B"]
    F["A hỏng / chuyển vai trò"] -.-> P
    F -.-> R
    A -->|"Refresh topology / discovery"| R
    R -->|"Primary mới"| C["Lệnh mới cho slot/nhóm"]
~~~

Sau failover, client có thể cần **tạo kết nối mới**, xác thực lại, cập nhật routing/read preference và kiểm tra trạng thái kết nối pool. Không thể giả định socket TCP cũ tự chuyển đến địa chỉ primary mới.

### 2.2. Đối tượng nào chịu ảnh hưởng ngoài Redis?

- API đang chờ một cache lookup hoặc cập nhật cache.
- Worker đang nạp lại giá trị từ DB vì cache miss.
- Job nền refresh/hot-key warmup.
- Pipeline nhiều lệnh, batch GET/SET hoặc lệnh multi-key cùng slot.
- Luồng dùng `MULTI/EXEC`, Lua script, Redis lock/lease.
- Consumer Pub/Sub hoặc Redis Streams, các tác vụ đợi lệnh blocking.
- Caffeine L1 có thể giữ snapshot cũ khi Redis L2 đang chuyển nút.

Điểm quan trọng: **service chỉ cần cache để tối ưu đọc** có thể chấp nhận bỏ qua một lỗi ghi cache, nhưng **tác vụ dùng Redis để điều phối công việc hoặc làm dữ liệu nguồn** có yêu cầu khác hẳn. Không trộn hai hợp đồng khi thiết kế retry/fallback.

## 3. Dòng thời gian: đổi primary ảnh hưởng request như thế nào?

Giả sử cache được lưu trên Redis Cluster: key `product-card:v3:tenant:42:id:982` nằm ở slot do primary A quản lý, và A có replica B.

~~~mermaid
sequenceDiagram
    participant U as Client HTTP
    participant S as App Redis Client
    participant A as Redis Primary A
    participant B as Redis Replica B
    participant C as Cluster Topology
    U->>S: GET product 982
    S->>A: GET key (qua kết nối cũ)
    A--xS: Connection closed / timeout
    Note over A,B: A không còn phục vụ primary
    C->>B: Chọn B làm primary mới (nếu đủ điều kiện)
    S->>C: Refresh topology hoặc nhận redirect
    C-->>S: Chủ slot hiện là B
    S->>B: GET key (retry trong deadline)
    B-->>S: Value hoặc nil / error
    S-->>U: Kết quả theo policy
~~~

Sơ đồ là một **kịch bản có thể xảy ra**, không phải giao thức đảm bảo failover luôn thành công tức thì. Có thể không có replica đủ điều kiện, cluster chưa đạt trạng thái phục vụ slot, hoặc client hết deadline trước khi topology mới ổn định.

### 3.1. Ba mốc kết quả của một lệnh

| Mốc | Client thực sự biết | Điều không được suy diễn |
| --- | --- | --- |
| **Chưa gửi lệnh** vì connection pool không cấp được socket | Redis chưa nhận lệnh từ attempt đó | Không có attempt khác đã chạy trong hệ thống |
| **Đã gửi, chưa nhận phản hồi** rồi socket đứt/read timeout | Kết quả **không xác định từ góc nhìn client** | Không thể khẳng định Redis chưa thực thi hoặc chưa commit vào memory |
| **Đã nhận response OK/value** | Nút trả lời đã thực thi/đọc theo semantic lệnh | Không bảo đảm mọi replica đã đồng bộ hoặc trạng thái bền vững qua failover |

Đây là lý do những retry tưởng như vô hại có thể gây sai: `GET` thường có thể đọc lại, nhưng `INCR` gửi hai lần có thể tăng hai lần; một thao tác trừ quota hoặc ghi nhận job cũng có thể bị nhân đôi nếu thiếu idempotency.

### 3.2. ACK thành công chưa đồng nghĩa dữ liệu bất khả mất

Redis replication thường **bất đồng bộ** theo topology/cấu hình. Primary có thể trả OK cho `SET` rồi hỏng trước khi replica vừa được promote nhận đủ cập nhật. Khi đó key/value vừa ghi **có thể không xuất hiện** ở primary mới. Cơ chế `WAIT` có thể chờ replica xác nhận đã nhận các write trước đó theo hợp đồng của lệnh, nhưng **không biến Redis thành cơ sở dữ liệu có giao dịch đồng thuận với bảo đảm không mất write tuyệt đối**. Nếu dùng persistence, độ bền còn phụ thuộc AOF/RDB và chính sách fsync của từng môi trường.

Đối với **cache-aside**, mất vài cache entries thường có thể xử lý bằng miss và load lại từ nguồn DB. Đối với **idempotency token, distributed lock, tiến độ job hoặc dữ liệu không có nguồn khác**, phải đánh giá kỹ độ bền và giới hạn nhất quán; có thể cần lưu trạng thái quyết định ở DB/queue chuyên dụng thay vì xem Redis cache là source of truth.

## 4. Resharding không giống failover

Khi cluster mở rộng từ ba lên bốn primary, một số slot có thể chuyển từ A sang D. Node A không nhất thiết bị lỗi; thay đổi chủ slot có thể diễn ra **trong khi toàn cụm vẫn phục vụ nhiều key khác**.

~~~text
Trước:
    slot 6000 -> primary A

Trong migration:
    slot 6000 từ A sang D
    key có thể đang được chuyển từng phần

Sau:
    slot 6000 -> primary D
~~~

Một client cluster-aware tính slot từ key rồi tra mapping **slot → node**. Mapping có thể tạm cũ trong lúc reshard. Các phản hồi routing thường gặp:

| Phản hồi | Ý nghĩa chính | Hành động đúng |
| --- | --- | --- |
| `MOVED` | Yêu cầu phải đi tới node khác vì slot hiện có chủ mới | Client cập nhật hoặc refresh topology, redirect lệnh có giới hạn |
| `ASK` | Redirect **tạm thời** trong giai đoạn slot migration | Gửi `ASKING` tới node đích theo protocol trước lệnh liên quan; không coi đó là mapping vĩnh viễn |
| `TRYAGAIN` | Trạng thái đang chuyển khiến thao tác tạm chưa sẵn sàng, nhất là một số multi-key cases | Backoff và retry có deadline, không retry vô hạn |
| `CLUSTERDOWN` | Cluster không sẵn sàng phục vụ một phần hoặc toàn bộ key theo cấu hình/trạng thái | Không coi là cache miss; xử lý unavailable/fallback |
| `READONLY` | Lệnh ghi đã gửi tới replica/nút không còn vai trò ghi tương ứng | Cập nhật routing và đánh giá kết quả attempt, không bỏ qua lỗi |

**Không nhầm:** Hai key nằm trên **cùng primary** nhưng ở hai **slot khác nhau** vẫn không đủ điều kiện cho một lệnh `MGET` đa key server-side thông thường trong Redis Cluster. Khi reshard, lệnh đa key cùng slot cũng có thể phải retry vì một số key đang di chuyển. Cần dùng cluster-aware client hoặc tách batch theo slot; đường đi có thể thay đổi giữa lúc chuẩn bị và gửi lệnh.

## 5. Vòng đời kết nối khi client chuyển sang nút khác

Redis client thường giữ nhiều thông tin hơn một địa chỉ máy chủ: socket TCP, connection pool hoặc multiplexed connection, trạng thái TLS/authentication, mapping slot–node, read preference, timeout và có thể nhiều lệnh đang chờ trên cùng kết nối.

### 5.1. Khi socket cũ đóng

Một connection có thể báo:

- `ECONNRESET` / connection closed khi node ngừng phục vụ hoặc mạng cắt.
- Connect timeout khi client chưa lập được TCP/TLS tới node mới.
- Command/read timeout khi lệnh đã gửi nhưng client không nhận response trong deadline.
- `READONLY` khi client còn gửi write tới node đã chuyển thành replica.
- `MOVED` khi client vẫn gửi key tới chủ slot cũ sau thay đổi topology.
- Authentication/ACL hoặc TLS handshake failure khi cấu hình của node mới không tương thích.

**Socket lỗi không nói được lệnh đã chạy hay chưa.** Redis có thể đã xử lý command nhưng phản hồi bị mất trên đường về. Đặc biệt với write, phải phân biệt **kết quả không chắc chắn** và **thất bại đã xác nhận**.

### 5.2. Connection pool và multiplexing

Một số Redis driver (ví dụ Lettuce) có kiến trúc kết nối bất đồng bộ và có thể multiplex nhiều lệnh trên một connection; tùy cách dùng, ứng dụng cũng có thể cấu hình pool. Một số driver/lựa chọn khác quản lý kết nối theo cách riêng. Không nên mặc định **một request = một socket** hoặc **pool size = số lệnh chạy song song**.

Khi node A đổi vai trò, connection cũ có thể không còn thích hợp cho write, nhưng driver chưa refresh mapping ngay. Hệ quả:

1. Pending commands nhận error/timeout hoặc hoàn thành trước lúc kết nối đóng.
2. Những request mới có thể tạm dùng topology cũ và nhận redirect.
3. Driver cần mở connection tới primary mới, thực hiện TLS/authentication/handshake.
4. Nếu burst retry đồng thời, connection pool, DNS resolver hoặc Redis node mới có thể quá tải.
5. Khi recovery, connection cũ không được tiếp tục dùng sai vai trò chỉ vì TCP vẫn còn mở.

Không giải quyết bằng cách tạo một Redis client/connection factory mới **trên mỗi HTTP request**. Client nên có vòng đời do application quản lý, cấu hình topology refresh, timeout và shutdown đúng cách.

### 5.3. Routing metadata không nhất thiết mới ngay

~~~text
T0 Client biết slot 6000 -> A
T1 Cluster chuyển slot 6000 -> D
T2 Client gửi GET tới A
T3 A trả MOVED -> D
T4 Driver retry tới D và refresh cache topology
T5 Request sau đi thẳng D khi mapping đã được cập nhật
~~~

T4 có thể lỗi nếu địa chỉ D không truy cập được từ mạng ứng dụng, node đang failover tiếp, hoặc request đã hết deadline. Cần kiểm tra **địa chỉ được cluster quảng bá** và network/DNS/TLS reachability, nhất là khi Redis chạy qua NAT/Kubernetes hoặc nhiều vùng mạng.

### 5.4. Định nghĩa deadline cho toàn request

Timeout được áp riêng từng lệnh nhưng một request có thể thực hiện nhiều lần thử:

~~~text
API total deadline = 200 ms (ví dụ)
  Redis initial GET   = 40 ms
  topology refresh    = 20 ms
  Redis retry         = 40 ms
  fallback DB         = trong phần thời gian còn lại, nếu được phép
~~~

Nếu mỗi bước tự dùng timeout 200 ms **lại từ đầu**, một API có thể vượt deadline nhiều lần. Retry phải tiêu thụ **một ngân sách chung**, kèm giới hạn số lần, khoảng chờ và giới hạn tải. Những giá trị ms trên chỉ để minh họa thiết kế, không phải cấu hình chuẩn cho mọi hệ thống.

## 6. Tác vụ đang chạy: điều gì xảy ra với từng loại lệnh?

| Loại thao tác | Khi kết nối đứt hoặc chuyển nút | Retry như thế nào? |
| --- | --- | --- |
| `GET`/`MGET` | Có thể trả thành công, nil, redirect, error hoặc timeout | Đọc lại có thể chấp nhận ở cache; lưu ý snapshot/revision có thể đã đổi |
| `SET key value` | Không biết write đã được xử lý khi thiếu ACK; lần sau có thể ghi lùi dữ liệu | Chỉ retry khi cùng value/key và điều kiện version/idempotency phù hợp |
| `DEL key` | Thông thường xóa lặp lại có cùng ý định cuối cùng với một key không bị ghi chen | Cần xét race: retry DEL muộn có thể xóa value mới của writer khác |
| `INCR`, `DECR` | Có thể đã tăng/giảm trước khi mất ACK | Không retry mù; có request ID/dedup hoặc cập nhật nguồn có transaction |
| `LPUSH`/`RPUSH`/`XADD` | Có thể đã thêm message nhưng client không nhận ACK | Retry có thể tạo bản ghi trùng nếu không có idempotency |
| Lua script | Atomic trong **một lần thực thi tại một Redis node** theo scope hợp lệ | Không tự exactly-once qua reconnect; cần xét side effect khi retry |
| `MULTI/EXEC` | Connection rơi trước hoặc sau EXEC, trạng thái commit có thể không chắc chắn | Không retry cả transaction nếu không có idempotency/condition an toàn |
| Pipeline nhiều lệnh | Có thể một số lệnh hoàn thành, số khác chưa; response có thể mất | Không giả định cả batch thành công hoặc thất bại như một khối |
| Blocking commands | Socket đóng khiến lệnh đợi bị ngắt; timeout không xác nhận tiến độ nguồn | Re-subscribe/re-read theo consumer protocol, không resume “giữa lệnh” |

**Đọc lại** thường dễ retry hơn **thực hiện side effect**, nhưng một Redis `GET` phục vụ quyết định nghiệp vụ vẫn phải thỏa mãn freshness; đọc từ primary Redis cũng không có nghĩa cache đã theo kịp DB primary.

### 6.1. Vì sao `SET` có thể không vô hại?

Giả sử writer A muốn ghi cache rev 41, writer B đã ghi rev 42:

~~~text
t0 A: SET card rev41, timeout chưa biết đã chạy?
t1 B: SET card rev42 -> OK
t2 A: retry SET card rev41 -> OK
t3 cache chứa rev41 (regression)
~~~

Mặc dù `SET` cùng giá trị có vẻ idempotent nếu không có writer khác, **lịch xen kẽ của các writer** khiến retry muộn phá độ mới. Hãy đặt source revision vào value và dùng versioned key/compare-and-set/fencing hợp lệ khi cần. `SET NX` là chính sách “chỉ ghi khi chưa có” cho một điều kiện cụ thể, **không tự giải quyết** thứ tự revision hoặc invalidation race.

### 6.2. `DEL` có idempotent không?

Nếu chỉ xét một key bất động, gọi `DEL` hai lần có cùng trạng thái cuối (key vắng). Nhưng trong hệ thống động:

~~~text
Writer A: DEL(key) đã chạy, ACK bị mất
Writer B: SET(key, newValue)
Writer A: retry DEL(key)
=> newValue của B bị xóa
~~~

Với dữ liệu cache có thể tự tải lại, đây thường là **extra miss** chứ không phải mất nguồn; nhưng nó có thể gây stampede hoặc vi phạm một kỳ vọng hiệu năng. Với lock/coordination, retry DEL sai owner có thể nguy hiểm. Phân biệt **idempotency trong môi trường không có tác vụ xen kẽ** với **an toàn dưới cạnh tranh**.

### 6.3. Một số thao tác Redis thay đổi thời gian sống

`SET key value EX 60` có TTL phụ thuộc **thời điểm lần thực thi**, nên retry cùng payload có thể **gia hạn TTL** không mong muốn. `SET` thường có thể bỏ TTL hiện tại nếu không dùng các lựa chọn giữ TTL thích hợp. Với cache value dễ stale, cần xác định TTL dựa trên source observation/revision hoặc dùng guard; không để retry tự kéo dài cửa sổ stale vô hạn.

## 7. Retry an toàn phải bắt đầu từ phân loại ý nghĩa của lệnh

Một thiết kế retry tốt trả lời bốn câu hỏi:

1. **Có thể biết lệnh đã thực thi chưa?** Nếu không, trạng thái là *ambiguous outcome*.
2. **Tác vụ có thể lặp lại mà không gây thêm side effect không?** Xét cả thay đổi xen giữa.
3. **Kết quả hiện hành có thể được xác minh ở đâu?** DB source of truth, revision token, trạng thái request ID hay Redis key có fence?
4. **Giới hạn thử lại là gì?** Deadline, max attempts, backoff, concurrency và điều kiện dừng.

| Nhóm | Ví dụ | Hướng xử lý |
| --- | --- | --- |
| Idempotent read theo hợp đồng cache | `GET` một value để hiển thị | Retry 1–vài lần sau redirect, giới hạn deadline; fallback source khi cần |
| Ghi cache có thể xây lại | `SET` derived DTO | Có thể bỏ write nếu lỗi; nếu retry, bảo vệ revision/TTL và không ghi lùi |
| Ghi state quan trọng | Trừ quota, tạo idempotency marker | Dùng durable source/transaction, request ID và dedup; không retry mù |
| Xóa điều kiện theo owner | Giải phóng distributed lock | Token-safe compare-delete, không gửi DEL chung |
| Job có side effect | Gửi email, tính phí, chuyển tiền | Idempotency ở nguồn tác vụ, không dựa vào Redis ACK làm chứng cứ exactly-once |

### 7.1. Backoff với jitter

Nếu 10.000 request cùng gặp `MOVED`/connection reset và tất cả retry tức thì, primary mới có thể bị dồn tải. Dùng exponential backoff **có jitter**, đặt trần tổng thời gian và phân biệt lỗi có khả năng phục hồi với lỗi cấu hình vĩnh viễn (ACL/TLS sai, unsupported command).

~~~text
Ví dụ bounded policy:
  attempt 1: gửi tới node mà topology biết
  nếu MOVED: refresh route, có thể thử lại ngay khi deadline còn
  nếu timeout/connect failure:
       chờ một khoảng ngắn có jitter, kiểm tra deadline
       retry tối đa thêm 1 lần nếu operation replay-safe
  nếu không rõ kết quả write có side effect:
       không tự lặp, trả outcome unknown hoặc reconcile
~~~

Không có một “retry count=3” đúng cho mọi service; lựa chọn theo thời gian nguồn phục hồi, latency SLO và sức chịu tải. Đừng kết hợp nhiều tầng retry (HTTP client, Redis driver, Spring Retry, service, gateway) mà không biết **tổng số attempts nhân lên**.

## 8. Pipeline, batch và multi-key commands trong lúc đổi nút

Pipeline cho phép gửi nhiều lệnh mà **không phải đợi response của từng lệnh rồi mới gửi lệnh kế tiếp**. Nó không biến nhiều lệnh thành một transaction, không bảo đảm tất cả cùng thành công và không bắt Redis Cluster tự chuyển toàn bộ batch tới một node.

### 8.1. Một pipeline có thể thành công một phần

~~~text
Client gửi qua một kết nối:
    GET K1
    SET K2 rev41
    DEL K3
    INCR counter

Connection bị reset trước khi client đọc mọi response.

Client không thể chỉ nhìn lỗi socket để kết luận:
    "0/4 lệnh đã chạy" hoặc "4/4 lệnh đã chạy".
~~~

Lệnh trong pipeline có thứ tự gửi trên **kết nối liên quan**, nhưng client có thể không biết chính xác Redis đã thực thi đến đâu khi connection hỏng. Đặc biệt, retry **toàn pipeline** có thể nhân đôi `INCR` hoặc ghi đè một snapshot mới bằng `SET` cũ. Phải theo dõi kết quả theo từng command khi còn response và có reconciliation cho các lệnh ambiguous.

### 8.2. Redis Cluster buộc phải route đúng slot

~~~text
GET product:982  -> slot S1 -> primary A
GET product:983  -> slot S2 -> primary B
GET product:984  -> slot S3 -> primary A
~~~

Một số cluster-aware client hỗ trợ pipeline/scatter–gather trên nhiều node theo cơ chế riêng. Không giả định `RedisTemplate.executePipelined` hoạt động với mọi bộ key, mọi Redis Cluster driver và mọi phiên bản. Cần kiểm chứng behavior của thư viện đang dùng, đặc biệt khi node đổi vai trò **giữa các chặng gửi lệnh và thu hồi response**.

Với `MGET` server-side thông thường trong Redis Cluster, các key phải cùng hash slot; hai key cùng node vật lý nhưng ở hai slot **không đủ** để gửi chung một `MGET` như một multi-key command. Khi migration, một `MGET` cùng slot cũng có thể bị ảnh hưởng nếu key đang nằm ở hai phía; driver cần xử lý retry/`TRYAGAIN` có deadline.

### 8.3. Ghép kết quả batch khi một node lỗi

Một request đọc 120 product ID; 80 key ở các slot còn phục vụ, 40 key thuộc primary đang failover. Nên mô hình hóa kết quả **theo từng key**:

~~~text
CacheResult =
    Hit(value, revision)
  | Miss
  | Error(reason, mayHaveExecuted)

Miss   -> Có thể hỏi nguồn theo batch.
Error  -> Chưa biết có value hay không; fallback hoặc trả Unavailable.
~~~

Đối với read cache, driver lỗi không đồng nghĩa key vắng mặt; **không ghi NotFound** cho 40 key chỉ vì Redis timeout. Nếu API chỉ cho phép full result, fail toàn batch hoặc fallback các key chưa xác minh trong ngân sách. Nếu cho phép partial, giữ thứ tự đầu vào, đánh dấu item unavailable và không suy đoán kết quả.

## 9. MULTI/EXEC và Lua: atomic một lần không phải exactly-once qua failover

Redis `MULTI/EXEC` tổ chức transaction theo semantics Redis tại node xử lý, nhưng kết nối có thể mất trước/sau `EXEC`. Khi client chưa nhận phản hồi, việc transaction đã được thực thi hay chưa có thể **không xác định**.

~~~text
Client: MULTI
Client: SET k1 ...
Client: INCR k2
Client: EXEC
[mất kết nối trước khi nhận kết quả EXEC]

Hai khả năng:
  A. EXEC chưa được xử lý.
  B. EXEC đã được xử lý, response bị mất.
~~~

Retry nguyên khối mà không có idempotency có thể thực hiện `INCR` thêm một lần. Với Redis Cluster, những thao tác multi-key còn phải đáp ứng hạn chế hash slot/topology tương ứng; đừng xem transaction là cách vượt qua `CROSSSLOT`.

### 9.1. Lua script có tính nguyên tử nhưng không chống chạy lặp

Một script Redis có thể atomically kiểm tra điều kiện rồi cập nhật vài key hợp lệ trong cùng slot. Tuy nhiên, nếu script đã chạy và response mất, client retry sẽ **chạy script lần nữa** trừ khi logic có request ID/fence ngăn lặp.

~~~lua
-- Ví dụ an toàn theo token: xóa lock chỉ nếu vẫn do caller sở hữu.
-- KEYS[1] = lock key; ARGV[1] = unique lock token.
if redis.call('GET', KEYS[1]) == ARGV[1] then
    return redis.call('DEL', KEYS[1])
end
return 0
~~~

Trong ví dụ này, caller phải dùng **token duy nhất cho từng lần sở hữu**. Script giúp tránh xóa lock của owner mới nếu lease của mình đã hết hạn. Nhưng script **không làm tác vụ nghiệp vụ phía ngoài Redis atomic**, không bảo đảm lock không mất trong failover, và không thay thế fencing token khi cần bảo vệ nguồn dữ liệu.

### 9.2. Sự khác biệt giữa lock token và fencing token

Một token ngẫu nhiên giúp owner giải phóng đúng lock. **Fencing token** là số thứ tự tăng đơn điệu được **nguồn tài nguyên** kiểm tra để từ chối worker cũ:

~~~text
Worker A nhận lease với fence 41; bị pause.
Lease A hết hạn.
Worker B nhận lease với fence 42; ghi dữ liệu.
Worker A tỉnh lại, gửi update có fence 41.
Nguồn từ chối vì 41 < fence cuối cùng đã chấp nhận (42).
~~~

Nếu chỉ giữ token trong Redis và Redis failover làm mất trạng thái hoặc thứ tự tăng, token không chắc có tính đơn điệu cần thiết. Đối với công việc quan trọng (ghi DB, file, thanh toán), fencing phải được kiểm tra và lưu với tính nhất quán phù hợp **ở nguồn được bảo vệ**, không chỉ trong cache. Một khóa Redis đơn thuần không bảo đảm exactly-once execution.

## 10. Những tác vụ đang chờ hoặc chạy nền bị ảnh hưởng ra sao?

“Ứng dụng không nhận HTTP request” không có nghĩa không có công việc Redis đang chạy. Chuyển nút cũng ảnh hưởng consumer, scheduler và housekeeping:

| Tác vụ | Điều có thể xảy ra | Cách phục hồi |
| --- | --- | --- |
| **Pub/Sub subscriber** | Connection subscription đứt; message phát trong khoảng không đăng ký có thể bị bỏ lỡ | Re-subscribe và có cơ chế reconciliation/snapshot; không dùng Pub/Sub đơn độc cho invalidation bắt buộc |
| **Redis Streams consumer group** | Đang `XREADGROUP`/`XACK` thì mất kết nối; một số message đã xử lý nhưng chưa ACK | Reconnect, theo dõi pending entries, claim/recover theo policy; handler idempotent |
| **`BLPOP` / `BRPOP`** | Blocking wait bị ngắt hoặc kết quả lệnh đã trả trên server nhưng response mất | Xem xét khả năng message đã bị lấy, tránh giả định chắc chắn “chưa lấy” |
| **`XREAD BLOCK`** | Lệnh đợi trên socket bị gián đoạn | Đọc lại từ stream ID/checkpoint hợp lệ |
| **Cache refresh worker** | Lệnh đọc/ghi bị timeout; một refresh cũ có thể hoàn tất muộn | Giữ revision, hard expiry, giới hạn concurrent loads và tránh ghi lùi |
| **TTL cleanup/eviction monitor** | Số expired/evicted thay đổi khi chuyển node; metrics có thể reset theo instance | Thu thập theo node và dùng rate/counter reset handling |
| **Distributed lock holder** | Worker vẫn chạy nhưng lock có thể hết lease/mất trạng thái sau failover | Token-safe release, fencing tại nguồn, dừng/kiểm tra lease khi cần |
| **Batch importer** | Một số key đã SET, một số chưa | Checkpoint, replay idempotent, không giả toàn batch atomic |

### 10.1. Pub/Sub không có cơ chế replay message đã bỏ lỡ

Nếu dùng kênh Pub/Sub để báo “invalidate Caffeine key K”, một pod offline trong 3 giây có thể bỏ lỡ event. Khi pod reconnect, nó vẫn có thể giữ L1 rev 41 mặc dù Redis/DB đã rev 42. **Không được xem subscribe lại là tự phục hồi toàn bộ invalidation cũ.**

Các lớp bảo vệ phù hợp là TTL cứng, revision/epoch feed, periodic reconciliation hoặc cơ chế event log bền hơn (ví dụ outbox + consumer với checkpoint). Mỗi lựa chọn cần nói rõ độ trễ hội tụ được phép và hành vi khi sự kiện mất.

### 10.2. Streams có pending state, không đồng nghĩa exactly-once

Với Redis Streams consumer group, message đã giao nhưng chưa được `XACK` có thể nằm trong pending entries list (PEL) nếu trạng thái còn được duy trì đúng theo cấu hình và failover. Consumer phục hồi có thể kiểm tra/claim message pending; nhưng delivery lại vẫn có thể xảy ra, và state Redis có thể chịu rủi ro mất cập nhật theo replication/persistence.

Do đó handler phải **idempotent theo event/job ID**, lưu checkpoint/quyết định nghiệp vụ đủ bền, có retry/backoff và dead-letter/quarantine policy khi dữ liệu lỗi. Không dùng “tôi đã ACK Redis” làm bằng chứng tuyệt đối rằng side effect ở DB hoặc hệ khác đã commit.

### 10.3. Pipeline tác vụ nền không nên retry toàn bộ vô điều kiện

Một job warmup gửi 500 `SET` theo pipeline. Nếu socket bị reset sau khi 300 lệnh có thể đã thực thi, retry cả 500 **có thể chấp nhận cho cache derivable** khi value cùng revision và TTL được thiết kế đúng; nhưng có thể gây ghi lùi nếu writer khác đã cập nhật. Với Redis là nguồn job/queue, replay cả batch càng nguy hiểm.

Tốt hơn: ghi value kèm revision, chia chunk vừa sức, nhận diện kết quả theo key khi có thể, dùng compare/version guard, và bỏ các write chỉ là tối ưu hóa khi không thể xác minh an toàn. Theo dõi số key warmup chưa hoàn tất thay vì cho rằng một pipeline trả error thì chưa key nào được ghi.

## 11. Hệ quả với Caffeine L1, Redis L2 và nguồn DB

Trong module DATA_CACHING, Redis thường là **L2 chia sẻ**, còn Caffeine giữ **L1 tại từng JVM**. Việc Redis đổi primary làm xuất hiện ít nhất bốn trạng thái:

~~~mermaid
flowchart TD
    R["HTTP request"] --> A["Caffeine L1"]
    A -->|"Hit"| OK["Return nếu freshness policy cho phép"]
    A -->|"Miss hoặc stale"| B["Redis Cluster L2"]
    B -->|"Hit"| C["Validate schema / tenant / revision"]
    C --> OK
    B -->|"Nil"| D["DB/API nguồn"]
    B -->|"Timeout / redirect chưa giải quyết"| F{"Fallback được phép?"}
    F -->|"Có ngân sách"| D
    F -->|"Không"| U["Unavailable hoặc stale có giới hạn"]
    D --> E["Ghi cache có guard; trả source snapshot"]
    E --> OK
~~~

### 11.1. Cache miss, cache error và negative result là ba trạng thái

| Trạng thái | Ý nghĩa | Có được trả 404 không? |
| --- | --- | --- |
| **Redis nil** | Redis không giữ key ở thời điểm đọc | **Chưa.** Phải kiểm tra nguồn nếu cần kết luận NotFound |
| **Redis timeout/connection reset** | Client không biết giá trị của key | **Không.** Fallback nguồn hoặc trả lỗi theo policy |
| **DB primary xác nhận NotFound** | Nguồn có thẩm quyền xác nhận không có bản ghi theo contract | Có thể trả NotFound/ghi negative cache nếu quyền và TTL cho phép |
| **Redis trả Found rev 41** | Redis có một snapshot | Chỉ trả nếu revision/scope/TTL hợp lệ; không mặc định mới nhất |
| **Replica chưa bắt kịp rev 42** | Một đường đọc có thể thấy rev 41 trong lúc DB đã commit | Không dùng kết quả cũ làm chứng cứ mạnh về current state |

Nếu Redis failover làm mất một entry, Redis `GET` có thể trả nil và kéo theo một source read. Đó thường là **mất bản sao tối ưu hóa**, không phải mất dữ liệu nguồn. Nhưng nếu hàng nghìn key cùng mất, DB có thể nhận miss burst, gây cache stampede. Vì thế không thể chỉ đo Redis availability mà bỏ qua **tải nguồn sau khi Redis phục hồi**.

### 11.2. L1 có thể che giấu Redis outage nhưng vẫn stale

Pod A có Caffeine `ProductCard revision=41`; DB đã commit revision 42; Redis L2 không truy cập được trong 10 giây failover. Nếu pod A có L1 hit:

- Với trang hiển thị chấp nhận stale tối đa theo hard age, có thể cho phép dùng snapshot 41 **nếu còn trong ngân sách**.
- Với read-your-writes yêu cầu ít nhất rev 42, **không được** trả rev 41 chỉ vì Redis timeout.
- Với quyền đã bị thu hồi hoặc thao tác thanh toán, phải dùng đường nguồn đủ mạnh hoặc **fail closed**.
- Nếu không có revision feed hoặc nguồn thời gian đáng tin, không thể suy từ việc Caffeine còn TTL rằng bản sao đạt một consistency guarantee mạnh.

Một Redis L2 mới sau failover không tự invalidate các Caffeine L1 trên pod khác. Pub/Sub invalidate có thể mất trong lúc reconnect; TTL cứng, version/epoch hoặc event có replay/reconciliation là các biện pháp bổ sung.

### 11.3. Stale repopulation sau chuyển nút

~~~text
T0: Reader A L2 miss, DB replica trả rev 41.
T1: Writer B DB primary commit rev 42.
T2: Event invalidate Redis L2 và Caffeine L1.
T3: Redis primary failover, client Reader A reconnect.
T4: Reader A retry SET cache rev 41 lên primary mới.
T5: Reader C GET -> rev 41.
~~~

**Bản cache cũ được ghi lại sau invalidation** dù thao tác retry cuối cùng thành công. Cần source revision trong value, current revision/fence đáng tin, versioned keys hoặc chấp nhận stale trong giới hạn. Nếu sử dụng Redis atomic compare theo cache value hiện tại, lưu ý `DEL` trước đó có thể đã xóa chính revision dùng để so sánh.

### 11.4. TTL không phải bảo đảm một entry sẽ còn tồn tại

Failover, eviction do thiếu dung lượng, restart không có đủ persistence hoặc thay đổi hash slot có thể khiến key miss **trước TTL**. TTL là thời hạn *được phép giữ* trong một trạng thái cache, không phải hợp đồng giữ chắc entry đến hết hạn. Khi cache fill sau failover, phải theo dõi source QPS, không chỉ `expired_keys`; `evicted_keys` và số cold misses cũng có ý nghĩa.

## 12. Tính bền vững, replication và giới hạn của primary mới

Điều cần phân biệt:

1. **Lệnh đã được primary cũ xử lý**: kết quả được cập nhật trong bộ nhớ của primary tại thời điểm đó.
2. **Replica đã nhận bản cập nhật**: tùy độ trễ truyền/áp dụng replication.
3. **Cập nhật đã tồn tại trên đĩa**: phụ thuộc AOF/RDB và fsync policy của node.
4. **Ứng dụng đã nhận ACK**: là một sự kiện mạng, không đồng nghĩa với ba bảo đảm trên trong mọi tình huống.

### 12.1. Primary ACK rồi failover vẫn có thể thiếu write

~~~mermaid
sequenceDiagram
    participant App as Client
    participant A as Primary A
    participant B as Replica B
    App->>A: SET cache:K rev42
    A-->>App: OK
    Note over A,B: Replication async chưa tới B
    A--xB: A hỏng
    Note over B: B được promote
    App->>B: GET cache:K
    B-->>App: nil hoặc rev cũ
~~~

Với dữ liệu cache có DB nguồn, tình huống này thường chỉ tạo miss và source load. Với state quan trọng, nó có thể làm mất dấu một thao tác vừa được ACK. Cần đánh giá persistence và topology theo SLA, nhưng **không được chỉ bật AOF rồi tuyên bố ghi đã đồng thuận tuyệt đối giữa các node**.

### 12.2. WAIT, durability và quyết định kiến trúc

`WAIT` cho phép client chờ xác nhận replication của các write trước đó trên kết nối theo số replica/thời hạn yêu cầu. `WAIT` có thể tăng xác suất write được replica thấy trước failover, đổi lại thêm latency và vẫn **không** phải giao thức commit có đồng thuận bảo đảm mọi write không thể mất. Tùy phiên bản/cấu hình Redis có thêm các cơ chế hỗ trợ persistence, nhưng phải xác minh ý nghĩa và giới hạn cụ thể trước khi dựa vào để giữ state nghiệp vụ.

Nếu một trạng thái phải bền vững, cần kiểm tra: liệu **DB nguồn** mới là nơi nên lưu nó? Một cache Redis có thể xóa đi rồi tái tạo vẫn đúng, nhưng một `idempotencyKey` dùng để ngăn tính phí hai lần, trạng thái thanh toán hoặc checkpoint nguồn cần thiết kế durability/transaction nghiêm ngặt hơn.

### 12.3. Split-brain và network partition không làm mọi node đều writable hợp lệ

Trong network partition, một client có thể vẫn kết nối TCP tới primary cũ trong lúc cluster đã bầu primary mới. Redis Cluster có cơ chế liên quan quorum/trạng thái cụm và việc primary phía thiểu số không còn được phép phục vụ write sau các điều kiện cụ thể; **không coi mọi socket TCP còn mở là endpoint ghi hợp lệ**. Có thể xuất hiện lỗi, gián đoạn ngắn hoặc write đã ACK nhưng không được duy trì sau khi cluster thống nhất.

Ứng dụng không được “cứ chọn node nào ping được để SET” khi cluster chưa xác định chủ slot. Client phải tôn trọng cluster routing/read-only status; thao tác quan trọng cần tính nhất quán cao phải sử dụng nguồn đủ thẩm quyền.

## 13. Quy tắc fallback và giảm tải nguồn khi Redis đang chuyển nút

Một primary Redis ngừng phục vụ có thể làm **hàng nghìn cache lookups** cùng thất bại. Nếu mọi request lập tức fallback DB primary, Redis outage biến thành DB outage.

### 13.1. Hai đường đọc có hợp đồng khác nhau

| API/việc cần làm | Khi Redis lỗi | Không được làm |
| --- | --- | --- |
| ProductCard để hiển thị | Dùng Caffeine còn hợp lệ, fallback source có giới hạn, hoặc trả unavailable | Trả Caffeine stale quá ngân sách mà không cảnh báo |
| Search/suggestion có thể partial | Trả item sẵn có và đánh dấu phần không xác minh được, nếu API cho phép | Biến timeout thành NotFound cho mọi item |
| GET sau CREATE của chính user | Bypass negative cache, đọc primary hoặc yêu cầu minimum revision | Trả 404 cũ dù đã có commit nguồn |
| Quyền truy cập bị thu hồi | Check nguồn/guard đủ mạnh hoặc fail closed | Cho phép thao tác chỉ nhờ stale cached permission |
| Kiểm tra tồn kho/chốt đơn | Transaction/conditional update ở nguồn | Quyết định từ cache snapshot không xác minh |
| Cache SET sau DB read | Có thể bỏ việc ghi cache và trả source result nếu DB đúng | Retry cache write vô hạn làm response timeout |
| Distributed lock/queue state | Theo giao thức recovery có idempotency/fencing | Thay bằng “cache miss rồi tiếp tục” như dữ liệu hiển thị |

### 13.2. Bộ giới hạn tải cần có

~~~text
max API batch size
max Redis retries/request
Redis connect/command timeout
overall request deadline
max DB fallback concurrent loads/pod
max source QPS across pods (nếu cần)
cache fill concurrency budget
single-flight theo hot key trong L1
backoff + jitter cho recovery
load shedding khi nguồn cạn capacity
~~~

**Local single-flight** (ví dụ Caffeine `Cache.get(key, loader)`) giúp gộp nhiều miss cùng key trong một JVM. Nó không gộp loader giữa 30 pod đang cold start. Distributed coordination có thể hữu ích cho hot key thực sự, nhưng chỉ sau khi đo duplicate loads và hiểu các rủi ro lease/failover.

### 13.3. Sơ đồ quyết định cho một lượt GET cache

~~~mermaid
flowchart TD
    A["GET cache key"] --> B{"Redis result?"}
    B -->|"Hit"| C["Check scope, schema, revision, TTL"]
    C -->|"Valid"| D["Return value"]
    C -->|"Stale/invalid"| F["Source read theo policy"]
    B -->|"Nil"| F
    B -->|"Redirect transient"| G["Cluster client refresh và retry bounded"]
    G -->|"Success"| C
    G -->|"Deadline/error"| H{"Fallback budget & freshness?"}
    B -->|"Connection/timeout"| H
    H -->|"Allowed"| F
    H -->|"Not allowed"| U["Unavailable hoặc fail closed"]
    F -->|"Found"| I["Return source value, cache-fill có guard"]
    F -->|"Authoritative NotFound"| J["NotFound, negative TTL nếu cho phép"]
    F -->|"Error"| U
~~~

Sơ đồ dành cho **cache read**. Không copy nguyên luồng retry/fallback này cho counter, distributed lock, job acknowledgement hoặc những ghi Redis mang side effect.

## 14. Ví dụ Java/Spring Data Redis: phân loại lỗi đúng nghĩa

Với Spring Data Redis, một lỗi hạ tầng thường được ánh xạ vào exception thuộc tầng Spring Data; do đó `null` từ một lệnh GET thành công **không giống** exception do connection/timeout. Mẫu sau giữ hai tình huống tách biệt để downstream có thể quyết định fallback mà không ghi cache âm sai.

### 14.1. Kiểu kết quả cache có đủ ba trạng thái

~~~java
// L2ReadResult.java - Java 17, đặt trong file riêng.
public sealed interface L2ReadResult
        permits L2ReadResult.Hit,
                L2ReadResult.Miss,
                L2ReadResult.Unavailable {

    record Hit(String payload) implements L2ReadResult {}
    record Miss() implements L2ReadResult {}
    record Unavailable(String errorType) implements L2ReadResult {}
}
~~~

### 14.2. Một adapter StringRedisTemplate không giấu lỗi

~~~java
// RedisL2Reader.java
import org.springframework.dao.DataAccessException;
import org.springframework.data.redis.core.StringRedisTemplate;

public final class RedisL2Reader {
    private final StringRedisTemplate redis;

    public RedisL2Reader(StringRedisTemplate redis) {
        this.redis = redis;
    }

    public L2ReadResult read(String redisKey) {
        try {
            String payload = redis.opsForValue().get(redisKey);
            return payload == null
                    ? new L2ReadResult.Miss()
                    : new L2ReadResult.Hit(payload);
        } catch (DataAccessException error) {
            // Không đồng nhất exception với Redis nil / NotFound.
            return new L2ReadResult.Unavailable(
                    error.getClass().getSimpleName());
        }
    }
}
~~~

`StringRedisTemplate` sử dụng string serialization; nếu cache thật lưu JSON/Protobuf/binary, cần codec tương thích, kiểm tra schema, tenant/scope và revision trước khi trả hit. `DataAccessException` ở đây là nhóm lỗi ví dụ; ứng dụng cần phân loại connection failure, command timeout, redirect hết retry, serialization error và lỗi cấu hình theo contract thực của thư viện. Không bắt `Throwable`/mọi `Exception` rồi “trả Miss”.

**Quan trọng:** Adapter chỉ minh họa `GET`; không tự implement topology refresh hoặc retry. Một Redis Cluster-aware connection factory/client phải đảm nhiệm slot routing, connection lifecycle, xử lý `MOVED`/`ASK` phù hợp. Spring Data Redis không thay ứng dụng quyết định dữ liệu có được trả stale hay không.

### 14.3. Service đọc L1 → L2 → primary có source budget

~~~java
// ProductKey.java
public record ProductKey(long tenantId, long productId) {}

// ProductCard.java
public record ProductCard(
        long tenantId,
        long productId,
        long dataRevision,
        String title
) {}

// ProductSource.java
import java.util.Optional;
public interface ProductSource {
    // empty chỉ khi primary xác nhận NotFound.
    Optional<ProductCard> findFromPrimary(ProductKey key);
}

// CardCodec.java
public interface CardCodec {
    ProductCard decode(String payload);
}
~~~

~~~java
// ResilientCardReader.java - đơn giản hóa để minh họa cache read.
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;
import java.util.Optional;
import java.util.concurrent.Semaphore;

public final class ResilientCardReader {
    private final RedisL2Reader l2;
    private final ProductSource primary;
    private final CardCodec codec;
    private final Cache<ProductKey, ProductCard> l1 =
            Caffeine.newBuilder()
                    .maximumSize(10_000)
                    .expireAfterWrite(Duration.ofSeconds(20))
                    .build();
    private final Semaphore sourceBudget = new Semaphore(24);

    public ResilientCardReader(
            RedisL2Reader l2, ProductSource primary, CardCodec codec) {
        this.l2 = l2;
        this.primary = primary;
        this.codec = codec;
    }

    public Optional<ProductCard> read(ProductKey key) {
        if (key.tenantId() <= 0 || key.productId() <= 0) {
            throw new IllegalArgumentException("Invalid ID");
        }
        // AUTH và freshness contract phải được kiểm tra tại boundary.
        ProductCard local = l1.getIfPresent(key);
        if (local != null) return Optional.of(local);

        String redisKey = "card:v3:tenant:" + key.tenantId()
                + ":id:" + key.productId();
        L2ReadResult outcome = l2.read(redisKey);
        if (outcome instanceof L2ReadResult.Hit hit) {
            try {
                ProductCard card = codec.decode(hit.payload());
                if (matches(key, card)) {
                    l1.put(key, card);
                    return Optional.of(card);
                }
            } catch (RuntimeException invalidPayload) {
                // Theo policy: đánh dấu cache corrupt, không trả value sai.
                // Không chuyển lỗi decode thành "DB NotFound".
            }
        }

        // Redis Miss, Unavailable hoặc payload invalid: vào nguồn
        // nhưng phải bảo vệ DB khỏi một cơn bão fallback.
        if (!sourceBudget.tryAcquire()) {
            throw new IllegalStateException("Source budget exhausted");
        }
        try {
            Optional<ProductCard> found = primary.findFromPrimary(key);
            found.ifPresent(card -> {
                if (!matches(key, card)) {
                    throw new IllegalStateException("Source scope mismatch");
                }
                l1.put(key, card);
            });
            return found;
        } finally {
            sourceBudget.release();
        }
    }

    private static boolean matches(ProductKey key, ProductCard card) {
        return card.tenantId() == key.tenantId()
                && card.productId() == key.productId();
    }
}
~~~

Đây là **ví dụ minh họa eventual-consistency read path**, không phải bản production hoàn chỉnh. Nó chủ động **không trả 404 khi Redis timeout**; chỉ `Optional.empty()` từ `primary.findFromPrimary` mới mang ý nghĩa nguồn xác nhận NotFound. Những phần bắt buộc phải hoàn thiện trong hệ thống thật:

- Authentication/authorization trên mọi request, kể cả Caffeine hit; key theo locale/projection/visibility nếu value phụ thuộc các chiều đó.
- Revision/hard age guard cho L1 và L2. Ở ví dụ, TTL 20 giây **không tự bảo đảm** DB thay đổi đã hiện ra sau commit.
- Redis write-back/cache-fill `SET EX` có guard, timeout và policy bỏ qua write khi lỗi; ví dụ chỉ nạp Caffeine L1 từ source để tránh minh họa retry ghi không an toàn.
- Timeouts tại Redis client, DB query và HTTP API, deadline toàn request, metrics, bounded loader queue và khả năng phối hợp source budget trên nhiều pod.
- Không nuốt lỗi decode im lặng: ghi metrics/trace có sampling và xử lý corrupt cache; mã chỉ bỏ qua value không tin được để đọc lại source.
- Chính sách fail closed cho đường nghiệp vụ nhạy cảm. Không dùng `sourceBudget.tryAcquire` để trả generic 500 production; phải map thành lỗi có ý nghĩa (ví dụ 503/overload) theo API contract.

### 14.4. Không tự viết vòng reconnect trong controller

Nếu một controller tạo Redis client mới, retry vô hạn rồi đóng client trên mọi request, cả hiệu năng lẫn ổn định sẽ xấu đi. Dùng một `LettuceConnectionFactory`/Redis client có vòng đời quản lý, pooling/multiplexing đúng nhu cầu và **khả năng cluster-aware**. Vòng retry nghiệp vụ ở service chỉ nên bổ sung khi command đã được phân loại replay-safe và deadline còn.

## 15. Cấu hình routing/topology của Redis client

Với Redis Cluster, client cần **seed nodes**, khả năng khám phá slot map, routing tới primary phù hợp và làm mới topology khi slot/role thay đổi. Với Sentinel, client cần **Sentinel discovery** cho primary của nhóm tương ứng. Chỉ cung cấp một hostname primary cố định có thể làm failover vô tác dụng.

### 15.1. Ví dụ Lettuce Cluster topology refresh

Mã dưới minh họa các API cấu hình quen thuộc của Lettuce; khi triển khai phải đối chiếu phiên bản Lettuce/Spring Data Redis đang dùng và topology thật, không dùng địa chỉ seed giả trong production.

~~~java
import io.lettuce.core.cluster.RedisClusterClient;
import io.lettuce.core.cluster.ClusterClientOptions;
import io.lettuce.core.cluster.ClusterTopologyRefreshOptions;
import java.time.Duration;

RedisClusterClient client =
        RedisClusterClient.create("redis://redis-seed.example:6379");

ClusterTopologyRefreshOptions refresh =
        ClusterTopologyRefreshOptions.builder()
                .enablePeriodicRefresh(Duration.ofSeconds(30))
                .enableAllAdaptiveRefreshTriggers()
                .build();

client.setOptions(ClusterClientOptions.builder()
        .topologyRefreshOptions(refresh)
        .autoReconnect(true)
        .build());

// Tạo và chia sẻ connection theo lifecycle ứng dụng;
// đóng connection/client khi service shutdown.
~~~

Periodic refresh giúp tái kiểm tra mapping theo chu kỳ; adaptive triggers có thể giúp cập nhật khi client gặp chuyển slot/redirect hoặc sự kiện cần thiết. **Không có cấu hình nào bảo đảm mọi request không bị lỗi trong cửa sổ failover**. Những lựa chọn như reconnect, queuing khi offline, max redirects, command timeout và read preference thay đổi theo client/version; phải test trước khi áp cho lệnh có side effect.

### 15.2. Những biến cấu hình cần kiểm tra

| Nhóm | Ví dụ quyết định cần xác minh |
| --- | --- |
| Discovery | Seed nodes/Cluster topology hoặc Sentinel addresses và master name đúng |
| Network | IP/DNS được cluster quảng bá có reachable; TLS, auth/ACL nhất quán giữa nút |
| Lệnh | Connect timeout, command timeout, max attempts, redirect budget |
| Connection | Multiplex vs pool, max in-flight/queue, idle/health settings |
| Topology | Periodic/adaptive refresh, xử lý `MOVED`/`ASK`/failover |
| Pending work | Offline queue, auto-reconnect, lệnh đã timeout có thể còn gửi lại hay không |
| Đọc | Primary/replica read preference, replication lag, consistency requirement |
| Nguồn fallback | DB concurrency limit, circuit breaker, cache warming rate |
| Quan sát | Per-node connect failures, redirects, queue depth, timeout/canceled commands |

**Đặc biệt:** Một driver tự retry lệnh khi reconnect có thể tương tác với retry của service. Phải hiểu command replay policy của phiên bản driver; không thể chỉ đếm retry trong code ứng dụng mà biết chắc tổng số lệnh đã gửi lên Redis.

## 16. Quy trình vận hành khi chuyển nút có chủ đích

Một switchover trong bảo trì không nên bắt đầu bằng “restart Redis rồi xem ứng dụng có tự phục hồi không”. Cần lập kế hoạch cho cả trạng thái client, nguồn dữ liệu phía sau và tác vụ nền.

### 16.1. Trước khi thay đổi

1. **Xác nhận topology**: Redis Cluster hay Sentinel? Primary/replica nào sở hữu dữ liệu/slot nào? Replica có bắt kịp không? Node quảng bá địa chỉ nào tới client?
2. **Đánh giá business impact**: những route nào chỉ cache để tối ưu, route nào dùng Redis lock/queue/primary state? Những thao tác nào không được retry mù?
3. **Theo dõi baseline**: Redis command latency, connect errors, cache hit/miss, source QPS, API p99, queue depth và event/consumer lag.
4. **Kiểm tra discovery và ACL/TLS**: application có thể kết nối tới node sẽ được promote; không dùng một hostname cũ hardcode làm single point of failure.
5. **Hạn chế công việc nặng**: nếu phù hợp, hoãn warmup khổng lồ, cache prefill, reshard đồng thời với deploy hàng loạt hoặc job batch lớn.
6. **Kiểm tra replica lag/persistence**: hiểu rủi ro write gần thời điểm chuyển vai trò và phương án reconcile.
7. **Chuẩn bị rollback/escalation**: ai theo dõi, điều kiện dừng, cách khôi phục traffic hoặc giảm tính năng không quan trọng, nguồn có bao nhiêu headroom.

Nếu dùng Kubernetes, đừng nhầm việc pod Redis có `readiness=true` với việc toàn cluster đã hội tụ slot map hoặc mọi application client đã refresh topology. Probe có thể được thiết kế để phản ánh readiness thực tế, nhưng phải phù hợp role/cluster state và không làm lộ thông tin quản trị.

### 16.2. Trong lúc thay đổi

~~~text
Thực hiện planned switchover/reshard theo công cụ/quy trình quản trị
    |
    +--> Quan sát role/slot/replication state
    |
    +--> Quan sát client reconnect, MOVED/ASK, timeout, retry budget
    |
    +--> Quan sát API p99/error và DB fallback QPS
    |
    +--> Nếu nguồn quá tải: load shedding / giảm warmup / fail closed
    |
    +--> Không tự retry các thao tác side-effect đang ambiguous
~~~

Chỉ thực hiện các thao tác Redis administrative (promote, failover, cluster reshard, shutdown) bởi người/automation có quyền, trong cửa sổ được kiểm soát. Bài học này trình bày **hành vi cần dự phòng**, không phải lệnh vận hành production có thể áp dụng không cần xét topology.

### 16.3. Sau khi cụm đã ổn định

1. Xác minh client định tuyến trực tiếp tới primary hiện tại; số `MOVED`/`ASK` và connect failures giảm về mức mong đợi.
2. Đo **tỷ lệ cache hit, DB QPS, API p99**, không chỉ lệnh `PING` có phản hồi.
3. Với cache derivable, thực hiện warmup có giới hạn nếu miss burst còn cao.
4. Kiểm tra source revision và Caffeine L1 ở nhiều pod để xác nhận invalidation/epoch đã hội tụ.
5. Kiểm tra consumer backlog/PEL, duplicate job processing, outbox delivery, missed Pub/Sub notifications và các tác vụ đang block trước đó.
6. Kiểm tra những write có **kết quả không rõ** bằng request ID/nguồn, không mặc định retry sau khi đã quá muộn.
7. Ghi lại thời gian gián đoạn, số attempts, dữ liệu cache bị mất, nguồn overload và những điểm cần cải thiện.

### 16.4. Bảo trì từng node khác failover khẩn cấp

Trong chuyển đổi có chủ đích, có thể **drain traffic** hoặc ngừng các job không quan trọng trước khi tác động node, kiểm tra replica catch-up và theo dõi sự thay đổi role trước khi đóng connection. Khi node hỏng đột ngột, những bước chuẩn bị không còn khả thi; hệ thống phải dựa vào timeout, topology refresh, retry policy và fallback đã được kiểm thử sẵn.

## 17. Quan sát: đo cả Redis lẫn hành vi ứng dụng

Một dashboard “Redis cluster up = 1” không đủ. Trong failover, Redis có thể hồi phục trước khi ứng dụng cập nhật routing hoặc trước khi DB thoát khỏi miss storm.

| Nhóm | Metric/tín hiệu | Diễn giải |
| --- | --- | --- |
| **Topology** | Role changes, slot ownership changes, failover attempts/completions, replica lag | Nút nào đổi vai trò, dữ liệu đã theo kịp chưa? |
| **Client connection** | Active connections, connect failures, reconnect count, authentication/TLS errors | Pool/driver có phục hồi được kết nối tới node mới? |
| **Routing** | `MOVED`, `ASK`, `TRYAGAIN`, `CLUSTERDOWN`, topology refresh | Client đang dùng route cũ hay cluster đang migration? |
| **Pending commands** | In-flight/queued commands, command timeout, canceled/unknown outcomes | Có request đã gửi nhưng chưa biết kết quả? |
| **Latency** | Redis GET/SET p95/p99, API p95/p99, fallback DB latency | Độ trễ sau chuyển nút đến từ đâu? |
| **Cache** | L1/L2 hit ratio, miss burst, expiration, eviction, live entries | Có cold start/cache loss hay làm mất working set? |
| **Nguồn** | DB QPS, pool saturation, CPU, source timeouts, concurrent loaders | Fallback có gây quá tải dây chuyền? |
| **Freshness** | Source revision gap, commit-to-visible, invalidation lag | L1/L2 đang trả bản cũ sau commit? |
| **Tác vụ nền** | Pub/Sub reconnect, Streams PEL, unacked events, outbox lag, duplicate processing | Có event/job bị mất/được phát lại? |
| **Độ bền** | Replication offset/lag, persistence errors, write reconciliation | Write đã ACK có còn xuất hiện tại primary mới? |

### 17.1. Dùng các truy vấn chẩn đoán đúng phạm vi

Một số lệnh quan sát hữu ích trong môi trường **được phép**:

~~~redis
INFO replication
INFO stats
INFO memory
INFO commandstats
ROLE
CLUSTER INFO
CLUSTER SLOTS
~~~

`CLUSTER INFO`/`CLUSTER SLOTS` áp dụng cho Redis Cluster; Sentinel có phương thức khám phá/quản lý riêng. Trong cluster, muốn xem đầy đủ tình trạng, phải quan sát đúng các node và dữ liệu aggregate theo topology; `INFO stats` trên một node **không đại diện toàn cụm**. Một số lệnh/phản hồi phụ thuộc phiên bản và quyền ACL, nên không coi kết quả ví dụ là cấu trúc cố định của mọi Redis.

### 17.2. Tách bốn loại thời gian

~~~text
T0: node primary A gặp sự cố
T1: cluster bầu/nhận primary mới
T2: client ứng dụng refresh route và reconnect
T3: API p99, Redis hit rate và DB QPS ổn định
~~~

**Thời gian failover ở tầng Redis** (T1−T0) có thể nhỏ hơn đáng kể **thời gian khôi phục của ứng dụng** (T3−T0). Nếu chỉ đo cluster báo healthy, sẽ bỏ qua reconnect storm, topology cache cũ và warmup dồn tải.

### 17.3. Không dùng raw key/user ID làm nhãn metrics

Hàng triệu key Redis, product IDs, tenant IDs hoặc token nhạy cảm có thể làm nổ cardinality của time series và lộ thông tin. Dùng nhãn hữu hạn: `cache_name`, `operation=GET/SET`, `result=hit/miss/error`, `error_class`, `cluster_role`, `layer=L1/L2`, bucket size band. Trace một key cụ thể bằng sampling, hashing/ẩn danh và phân quyền truy cập.

### 17.4. SLO phải bao gồm hậu quả của fallback

Ví dụ mục tiêu thử nghiệm:

~~~text
Redis recovery: topology ổn định trong ngưỡng vận hành đã định.
API: p99/timeout/error budget vẫn nằm trong SLO hoặc degraded mode rõ.
DB: QPS và connection pool không vượt giới hạn an toàn.
Freshness: stale reads/read-your-writes violations trong ngân sách.
Jobs: duplicate side effects không xảy ra ngoài quy tắc idempotency.
~~~

Các mục tiêu này cần con số thực tế từ hệ thống, không có “chuẩn 2 giây” chung cho mọi cluster/SLA. Một failover có thể khiến API nhận cache miss hợp lệ nhưng vẫn phải đạt **tính đúng đắn**. Không hy sinh an toàn giao dịch để tránh vài lỗi 503 ngắn hạn.

## 18. Kiểm thử có kiểm soát khi đổi node và kết nối đang bận

**Đừng chỉ test Redis standalone một node.** Nó không mô phỏng Redis Cluster slot routing, replica promotion, `MOVED`/`ASK` hoặc Redis Sentinel discovery. Dùng môi trường tích hợp có cấu hình tương đương topology cần đánh giá, dữ liệu giả và fault injection được kiểm soát. Mọi thao tác chuyển nút phải thực hiện ngoài production trừ khi có quy trình được duyệt riêng.

### 18.1. Ma trận kiểm thử hành vi

| Test | Cách gây tình huống | Kỳ vọng cần chứng minh |
| --- | --- | --- |
| **GET chưa gửi** | Tắt đường kết nối trước khi client write socket | Fail nhanh trong deadline; có thể fallback, không 404 giả |
| **GET đã gửi, mất response** | Chặn đường response qua proxy thử nghiệm | Retry bounded, không treo request hoặc lặp vô hạn |
| **SET đã thực thi, mất ACK** | Chặn response sau khi server ghi | Phân biệt outcome unknown; retry không ghi lùi revision |
| **INCR ambiguous outcome** | Đứt mạng ngay sau khi lệnh có thể đã chạy | Không tăng hai lần do replay mù; có idempotency/reconciliation |
| **DEL cạnh tranh với SET mới** | Barrier trước retry DEL | Không vô tình xóa value mới trái protocol |
| **Primary failover** | Cô lập primary A, cho replica đủ điều kiện promote | Client tìm chủ mới, không dùng A để write mãi |
| **Replica thiếu write** | Làm chậm replication trước khi hỏng A | Đo trường hợp key vừa ACK không có ở B; nguồn DB vẫn đúng |
| **Sentinel discovery** | Switchover nhóm primary–replica | Client khám phá primary mới; không kẹt hostname cũ |
| **MOVED** | Chuyển chủ slot sang node khác | Driver cập nhật slot map, retry đúng và có giới hạn |
| **ASK trong migration** | Chuyển một số key của slot đang migrate | Driver dùng redirect tạm/ASKING theo protocol |
| **TRYAGAIN khi multi-key** | Migration trong lúc `MGET` key cùng slot | Không coi lỗi là NotFound, xử lý backoff/deadline |
| **Cluster mất phục vụ slot** | Làm mất primary và replica phù hợp | `CLUSTERDOWN`/timeout được báo unavailable, không silent success |
| **Pool đầy lúc reconnect** | Burst nhiều request cùng đợi kết nối mới | Bounded queue/backpressure; API không giữ vô hạn thread |
| **DNS/announced address sai** | Redis node mới quảng bá endpoint không reachable | Phát hiện cấu hình, không retry vĩnh viễn |
| **TLS/ACL không đồng nhất** | Node mới không chấp nhận credential/config đang dùng | Phân loại permanent config error, alert rõ |
| **Pipeline partial** | Gửi GET/SET/INCR rồi cắt socket giữa responses | Không giả all-or-nothing; lệnh side effect được reconcile |
| **MULTI/EXEC response mất** | Ngắt ngay sau khi gửi EXEC | Không tự chạy lại transaction không idempotent |
| **Lua lock release cạnh tranh** | Lease A hết, B nắm lock, A gửi release | Token-safe script không xóa lock B |
| **Pub/Sub subscriber offline** | Dừng listener trong lúc publisher phát invalidate | Phát hiện event bị bỏ lỡ; TTL/revision/replay phục hồi |
| **Streams xử lý rồi mất ACK** | Consumer commit DB, mất socket trước XACK | Message có thể xử lý lại mà không tạo side effect trùng |
| **Redis cache miss hàng loạt** | Xóa cache L2 trong môi trường test, khởi động lại node | Single-flight/source bulkhead giữ DB QPS an toàn |
| **Caffeine L1 stale** | DB rev 42, L1 pod A rev 41, Redis failover | Policy freshness được áp đúng; không trả value sai contract |
| **Negative cache sau CREATE** | Giữ Missing ở L1, rồi tạo entity ở DB | Read-your-writes không tiếp tục trả Missing cũ |
| **Cache-fill muộn** | Reader giữ rev 41; writer COMMIT 42/invalidate; reader SET 41 | Fence/version/hard stale policy hoạt động đúng |
| **Rolling restart nhiều node** | Restart theo thứ tự có kiểm soát | Số request lỗi, reconnect, Redis/DB peak nằm trong budget |

### 18.2. Tái tạo ambiguous write bằng proxy hoặc test double

Không thể kết luận write chắc chắn chưa chạy chỉ vì client có exception. Test nên có hai lịch:

~~~text
Lịch 1: lỗi trước khi command tới Redis
    Client SET K -> proxy không chuyển lệnh -> lỗi
    Kiểm tra retry logic có thể chấp nhận nếu write replay-safe.

Lịch 2: Redis đã thực thi, proxy làm mất response
    Client SET K revision 41 -> Redis thực thi
    Proxy giữ response, client nhận timeout
    Writer khác SET K revision 42
    Client retry revision 41
    Kiểm tra code KHÔNG để cache regresses trái hợp đồng.
~~~

Nếu không thể điều khiển mạng ở mức này, dùng test double mô hình trạng thái **unknown** rồi test policy retry/fencing riêng. Cần một kiểm thử tích hợp thực sự trên cluster để kiểm tra connection pool và topology redirect, vì unit test không phát hiện driver route sai.

### 18.3. Barrier test cho stale write sau invalidation

~~~text
Reader A: miss Redis; DB SELECT -> rev 41
         [đợi tại barrier trước khi cache SET]
Writer B: DB COMMIT -> rev 42
Writer B: invalidate L1/L2
         [gây failover Redis primary nếu đang test tình huống này]
Reader A: reconnect và thử SET rev 41
Reader C: GET qua L1/L2

Kỳ vọng:
  - Không trả rev 41 nếu hợp đồng yêu cầu tối thiểu rev 42.
  - Hoặc nếu eventual, đo stale duration trong giới hạn đã công bố.
  - Không để retry source/cache tăng vô hạn.
~~~

Một `Thread.sleep(100)` không bảo đảm lịch race xảy ra. Dùng latch/barrier/fake repository và fault injector để đặt đúng thứ tự `read → commit → invalidate → retry SET`.

### 18.4. Kiểm thử task background và checkpoint

Với Streams consumer, tạo một event có `eventId` duy nhất. Cho worker xử lý và commit side effect, sau đó cắt kết nối **trước ACK**. Sau reconnect, recover pending message rồi xử lý lại: DB/nguồn phải chỉ chấp nhận side effect một lần theo idempotency key. Đo pending age, claim rate và duplicate attempts, đồng thời test task hỏng lâu để biết dead-letter/quarantine.

Với Pub/Sub, ngắt subscriber khi publisher phát event. Sau reconnect, **không kỳ vọng lấy lại message quá khứ**: test phải chứng minh một cơ chế khác (TTL/epoch/reconciliation/event log) đưa Caffeine về trạng thái đủ mới. Nếu không có cơ chế đó, ghi nhận giới hạn stale thực sự thay vì gắn nhãn “reliable invalidation”.

### 18.5. Load test phục hồi, không chỉ test happy path

Chạy lần lượt ba giai đoạn:

1. **Trước failover:** steady-state với hit/miss và read/write distribution đại diện.
2. **Trong failover/reshard:** đo Redis error/redirect, command queue, p99, request deadline và số lần retry thực.
3. **Sau hội tụ:** đo warmup, DB fallback QPS, stale violations, PEL/job backlog, heap và thời gian từ Redis healthy đến API ổn định.

So sánh baseline không retry với phiên bản có topology refresh và retry bounded trên **cùng workload**, cùng số pod và dataset. Một cấu hình giảm lỗi Redis nhưng khiến DB/CPU quá tải nhiều phút sau đó **không được coi là thành công**.

## 19. Tình huống thực hành và cách phân tích

### A. Redis primary đã đổi nhưng API vẫn gọi hostname cũ

Một Redis Sentinel setup promote replica B thành primary. Ứng dụng khởi tạo Redis client bằng IP cố định của A, không dùng cơ chế Sentinel master discovery. Sau failover, lệnh ghi báo `READONLY` hoặc timeout.

**Phân tích:** Redis đã chuyển vai trò nhưng **client không cập nhật điểm kết nối**. Cần dùng Sentinel-aware client hoặc service discovery có contract chính xác, lifecycle/pool reconnect, timeout và alert role mismatch. Retry `SET` tới A mãi không thể chữa lỗi cấu hình routing.

### B. Mọi lệnh GET đều có một lần MOVED trước khi thành công

Cluster reshard slot 6000 từ A sang D. Ứng dụng vẫn cache slot→node cũ trong memory. Mỗi request gửi A, nhận `MOVED`, rồi mới sang D.

**Phân tích:** Driver có thể làm redirect nhưng không cập nhật topology đủ nhanh hoặc bị chặn ở chính sách refresh. Kiểm tra cluster-aware client, periodic/adaptive refresh, seed/announced addresses, health của D và quyền TLS/ACL. MOVED rate liên tục là tín hiệu routing kém; không chỉ nhìn GET success rate.

### C. ASK trong migration bị coi là “key không tồn tại”

Một nhóm key được chuyển dở từ A sang D. Client custom nhận `ASK` nhưng catch exception và trả null, rồi API ghi negative cache.

**Phân tích:** `ASK` là **redirect tạm**, không phải Redis nil hoặc DB NotFound. Cần implement đúng protocol (`ASKING` cho lệnh đích theo yêu cầu migration) hoặc dùng cluster client đã hỗ trợ, với retry/deadline. Không cache negative result từ lỗi routing.

### D. Retry INCR làm quota bị trừ hai lần

Client gọi `INCR quota:tenant:42`, Redis trả response nhưng response bị mất. Client timeout và retry một lần. Quota bị cộng hai đơn vị trong khi người dùng thực hiện một hành động.

**Phân tích:** `INCR` không phải replay-safe khi không có dedup. Với quota hay nghiệp vụ quan trọng, phải có operation ID và một giao thức atomic dedup/upsert ở nguồn phù hợp, hoặc quản lý quota bằng transaction của DB có thẩm quyền. Không mặc định “timeout nghĩa là chưa tăng”.

### E. Redis GET lỗi khiến toàn bộ traffic đổ vào DB

Redis primary A hỏng; 30 pod nhận lỗi cho một nhóm hot keys. Mỗi pod fallback ngay tới DB cho mọi request và retry 3 lần ở hai tầng; DB connection pool cạn.

**Phân tích:** Retry/fallback không có **ngân sách toàn hệ thống** đã biến cache outage thành source outage. Dùng single-flight hot key mỗi pod, source bulkhead/semaphore, global rate limit khi cần, request deadline, load shedding và bỏ cache fill lỗi nếu không cần thiết. Đo DB QPS trong 30 giây đầu failover, không chỉ lúc Redis đã hồi phục.

### F. Redis ACK SET nhưng key biến mất sau failover

Primary A nhận `SET` và trả OK, nhưng replica B chưa nhận cập nhật. A hỏng, B được promote; key không còn. Service kết luận “dữ liệu đã mất” và cố đọc từ Redis như database duy nhất.

**Phân tích:** Replication bất đồng bộ khiến ACK tại A không mặc nhiên nghĩa B có cùng state. Nếu đây là **cache** derivable, coi là miss và nạp DB đúng nguồn, có bảo vệ tải. Nếu là dữ liệu nghiệp vụ không thể khôi phục, kiến trúc đã đặt yêu cầu độ bền sai nơi; cần nguồn durable/transaction phù hợp, không chỉ tăng Redis TTL.

### G. XREADGROUP xử lý job rồi timeout trước XACK

Consumer hoàn tất gửi một thông báo và commit DB, nhưng kết nối Redis đứt trước ACK. Sau phục hồi, pending message được claim và xử lý lại, gửi thông báo lần hai.

**Phân tích:** Recovery từ Streams thường cần **at-least-once + idempotency**. Lưu `eventId`/idempotency marker cùng side effect ở nguồn đáng tin; xử lý lại không được nhân side effect. Theo dõi pending age, consumer ownership và dead-letter. Không cho rằng Redis ACK và gửi thông báo ngoài hệ thống là một giao dịch nguyên tử.

### H. Pub/Sub invalidation mất trong cửa sổ reconnect

Pod B giữ Caffeine rev 41. Trong lúc subscriber của B đứt kết nối, writer commit rev 42 và publish invalidate. B reconnect nhưng không được phát lại message; tiếp tục phục vụ rev 41 tới TTL.

**Phân tích:** Pub/Sub không thay thế một invalidation log bền. Dùng TTL/hard age, revision feed, periodic reconciliation hoặc outbox + consumer với replay; đánh giá read-your-writes và quyền bị thu hồi riêng. Redis Cluster khỏe lại không tự chứng minh tất cả L1 đã hội tụ.

### I. DEL retry muộn xóa kết quả cache vừa được sửa

Writer A gửi `DEL card:982`, mất ACK. Reader B đã nạp và `SET` rev 42. A retry `DEL` và xóa cache mới.

**Phân tích:** Không mất DB source value, nhưng gây miss thêm và có thể stampede. Với data cache thường có thể chấp nhận extra invalidation trong giới hạn tải; nếu không, dùng versioned key/epoch hoặc conditional delete phù hợp. Với lock, việc retry `DEL` chung là nguy hiểm: dùng token-safe unlock và fencing.

### J. Client bị kẹt vì địa chỉ node mới không đi được từ application

Redis Cluster quảng bá địa chỉ private trong mạng khác. Sau chuyển slot, client nhận `MOVED` tới địa chỉ đó nhưng không thể connect; timeout tăng dù các node Redis tự báo healthy.

**Phân tích:** Khác biệt giữa **cluster internal connectivity** và **application reachability**. Cần kiểm tra địa chỉ node được quảng bá, network policy/NAT, DNS, TLS hostname và seed discovery. Một cluster healthy không có nghĩa mọi application client có thể tiếp cận chủ slot hiện tại.

### K. Pipeline SET và INCR trả lỗi giữa chừng

Job gửi pipeline 100 `SET` cache và 10 `INCR` counter. Socket đóng trước khi đọc hết phản hồi, job retry toàn bộ batch rồi số đếm tăng bất thường.

**Phân tích:** Pipeline không phải transaction all-or-nothing. Tách derived cache writes có thể replay theo revision guard khỏi operations có side effect; dùng job checkpoint, request IDs và reconciliation. Đừng suy “không nhận đủ replies = không lệnh nào chạy”.

### L. Planned switchover thành công nhưng p99 xấu trong 5 phút

Cluster chọn primary mới nhanh. Tuy nhiên 50 pod cùng refresh topology, Caffeine miss sau rollout và các worker warmup tải lại hàng nghìn key; DB QPS cao, API p99 xấu dù Redis đã healthy.

**Phân tích:** Thời gian phục hồi của **toàn tuyến ứng dụng** dài hơn failover của Redis. Theo dõi từ lúc primary đổi vai trò đến lúc p99 và DB QPS trở lại baseline; điều phối warmup, giới hạn source concurrency, kiểm soát deploy/reshard cùng lúc và loại bỏ retry storm.

### M. Dùng Redis lock bảo vệ thanh toán mà không có fence

Worker A nhận lock, bị pause. Lease hết hạn khi Redis primary đổi vai trò; worker B nhận lock và thực hiện công việc. A tỉnh lại và tiếp tục ghi kết quả cũ.

**Phân tích:** Lock/lease là tín hiệu điều phối có thời hạn, không phải bằng chứng worker cũ đã ngừng. Với nguồn cần không bị ghi đè, dùng fencing token tăng đơn điệu và conditional update tại **nguồn được bảo vệ**, kết hợp idempotency/transaction. Không đặt tính đúng đắn của một giao dịch quan trọng chỉ trên `SET NX PX` và timeout.

## 20. Checklist thiết kế và khôi phục sau chuyển đổi nút

### Trước khi triển khai

- [ ] Đã xác định Redis triển khai theo **Cluster**, **Sentinel** hay topology khác; client có discovery/routing phù hợp.
- [ ] Đã xác định các route chỉ dùng Redis làm **cache**, và các route dùng Redis làm **state điều phối** hoặc lưu dữ liệu không tái tạo được.
- [ ] Mỗi lệnh có policy khi **chưa gửi / đã gửi chưa nhận response / nhận ACK**; không đồng nhất timeout với “chưa chạy”.
- [ ] Đã phân loại GET, SET, DEL, INCR, Lua, MULTI/EXEC, pipeline và queue operations theo khả năng replay/idempotency.
- [ ] Với write cache, đã xét revision regression do một retry muộn hoặc stale repopulation sau invalidate.
- [ ] Với tác vụ không thể chạy lặp, đã có operation ID, dedup/transaction hoặc fencing tại nguồn có thẩm quyền.
- [ ] Connection factory được dùng theo lifecycle ứng dụng; không tạo Redis client mới mỗi request.
- [ ] Đã thử topology refresh, `MOVED`/`ASK`, `READONLY`, `TRYAGAIN`, `CLUSTERDOWN` và failover trên driver/version thật.
- [ ] Seed/discovery, announced address, DNS, ACL, TLS và network path tới primary mới được kiểm tra từ **mạng ứng dụng**.
- [ ] Có connect/command timeout, max attempts, retry backoff+jitter, overall deadline và bounded in-flight queue.
- [ ] Đã kiểm tra offline command queue/auto-reconnect của driver; không vô tình replay side-effect ngoài retry layer của service.
- [ ] Redis nil, cache hit, lỗi cache, authoritative NotFound và nguồn error là các trạng thái khác nhau.
- [ ] Fallback tới DB có source budget/bulkhead, single-flight/hot-key protection và load shedding khi cụm mất cache.
- [ ] Caffeine L1 có TTL/hard age/invalidation phù hợp; không coi Redis L2 thay đổi là mọi L1 đã thay đổi.
- [ ] Negative cache không giữ 404 cũ sau CREATE quá hợp đồng, không cache 403/timeout thành NotFound.
- [ ] Read-your-writes, quyền bị thu hồi và quyết định giao dịch dùng mức nguồn/revision đủ mạnh, không mặc định Redis hit mới nhất.
- [ ] Nếu dùng Redis Streams, có checkpoint/PEL recovery, idempotent handler và dead-letter policy.
- [ ] Nếu dùng Pub/Sub invalidation, đã biết message mất trong lúc disconnect và có TTL/replay/reconciliation thích hợp.
- [ ] Distributed locks dùng token-safe release; khi cần ngăn worker cũ ghi, nguồn có fencing phù hợp.
- [ ] Đã đánh giá replica lag, persistence/replication và rủi ro ACK trước khi failover mất write.

### Trong quá trình vận hành và kiểm thử

- [ ] Có runbook planned switchover/reshard với điều kiện dừng, rollback và người chịu trách nhiệm.
- [ ] Đã test command in-flight ở cả hai lịch: **chưa tới Redis** và **đã thực thi nhưng response mất**.
- [ ] Đã test lỗi một phần của pipeline và lệnh multi-key đang chuyển slot.
- [ ] Đã test connection pool exhaustion, topology refresh, auth/TLS sai, DNS/endpoint không reachable.
- [ ] Đã test primary failover với replica lag và đo cache entries bị mất, DB load khi cache cold.
- [ ] Đã test Redis Pub/Sub listener offline và Streams consumer mất ACK sau khi side effect commit.
- [ ] Đã test race cache fill rev cũ sau writer COMMIT rev mới và invalidation.
- [ ] Đã test burst requests/hot keys khi failover, timeout và retry từ nhiều pod cùng lúc.
- [ ] Metrics tách Redis availability, client reconnect, redirect, command timeout, API p99, source QPS và event lag.
- [ ] Khi primary mới healthy, vẫn tiếp tục kiểm tra đến khi **ứng dụng và DB fallback** ổn định.
- [ ] Không đặt raw ID/key/token/PII làm nhãn metrics; đã có tracing có sampling và phân quyền.
- [ ] Có canary/chaos test an toàn ngoài production và kế hoạch khôi phục khi lỗi vượt ngân sách.

### 20.1. Ba nguyên tắc không được đánh đổi

1. **Không suy đoán trạng thái từ việc mất phản hồi.** Một write có thể đã được thực thi. Retry chỉ an toàn khi hiểu semantics và có cách xử lý ghi lặp/ghi muộn.
2. **Không biến sự cố cache thành sự cố nguồn.** Redis failover/resharding có thể tạo burst miss và retry; cần giới hạn tác vụ đồng thời, deadline, backpressure và khả năng fail có kiểm soát.
3. **Không nhầm khả dụng với nhất quán.** Redis primary mới online, Pub/Sub reconnect hoặc Caffeine hit đều không chứng minh dữ liệu khớp bản commit mới nhất ở DB. Áp đúng freshness/authorization/transaction contract theo nghiệp vụ.

**Ghi nhớ:** Chuyển đổi nút Redis không chỉ thay địa chỉ máy chủ. Nó thay đổi **đường đi của lệnh và kết nối đang mở**, làm xuất hiện **kết quả in-flight không xác định**, có thể làm mất bản cache do replica lag, tạo read/write race và kéo theo tải nguồn tăng mạnh. Một hệ thống DATA_CACHING vững vàng phải kết hợp **cluster-aware routing, timeout/retry có giới hạn, idempotency/fencing cho side effect, TTL/invalidation đa tầng, bảo vệ DB và phép đo đầu-cuối**. Thành công chỉ được xác nhận khi ứng dụng hồi phục **và** vẫn giữ dữ liệu đúng hợp đồng.
