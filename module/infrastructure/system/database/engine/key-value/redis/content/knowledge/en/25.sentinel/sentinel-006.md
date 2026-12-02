# Khám phá primary từ máy khách trong Redis Sentinel

## 1. Vì sao ứng dụng không nên cố định địa chỉ primary?

Một nền tảng học Java dùng Redis để lưu cache bài giảng, bộ đếm String/Hash, Sorted Set xếp hạng, Streams và các trạng thái truy cập ngắn hạn. Ứng dụng gửi lệnh ghi tới **primary** và có thể đọc từ các **replica** nếu chấp nhận dữ liệu trễ. Khi primary gặp sự cố, Sentinel có thể điều phối việc chọn một replica đủ điều kiện thành primary mới.

Nếu ứng dụng cố định cấu hình:

```properties
redis.host=10.0.1.10
redis.port=6379
```

thì sau failover, `10.0.1.10:6379` có thể là một máy đã ngừng hoạt động hoặc đã bị hạ thành replica. Các lỗi thường gặp là timeout, `READONLY` khi ghi hoặc ứng dụng tiếp tục đọc một bản sao không còn phù hợp. Việc Redis có replica và Sentinel chạy bình thường **không tự động sửa** mọi connection Java đang trỏ vào địa chỉ cũ.

Redis Sentinel cung cấp cơ chế **khám phá primary (primary discovery)**: máy khách biết tên logic của một nhóm primary, truy vấn một Sentinel còn truy cập được để lấy endpoint Redis primary mà Sentinel hiện nhận diện, rồi kết nối **trực tiếp tới Redis data node** để thực hiện GET/SET/HSET/XADD...

```text
                    Bootstrap / lookup                       Data traffic
Java application --------------------------> Sentinel :26379
       |                        "mymaster"       |
       |<-------- ["10.0.1.20","6379"] ----------|
       |                                          |
       +------------------------------------------+--------> Redis primary :6379
                                                          GET / SET / HSET

Sau failover:
Sentinel có thể báo địa chỉ primary mới.
Java client cần khám phá lại, bỏ/đổi kết nối lỗi thời, retry có kiểm soát.
```

**Đây là bài học theo đề mục “Khám phá primary từ máy khách” thuộc chương Sentinel** trong module `DATABASE_ENGINE_KEY_VALUE_REDIS`. Mục tiêu tổng quát của module là hiểu Redis String, Hash, Set, Sorted Set, Streams, TTL, lưu bền; áp dụng thiết kế key, cache, giao dịch, replication, clustering, Java client và chẩn đoán hiệu năng. Không có ghi chú đặc biệt bổ sung cho bài này.

### Sau bài học, bạn sẽ có thể

1. Phân biệt **Sentinel endpoint**, **tên nhóm primary (master name)** và **Redis data endpoint**.
2. Dùng `SENTINEL get-master-addr-by-name`, `SENTINEL master`, `SENTINEL replicas`, `SENTINEL sentinels` để đọc topology.
3. Thiết kế bootstrap qua **nhiều Sentinel** thay vì hardcode một Redis primary.
4. Mô tả vòng đời kết nối, phát hiện primary mới, reconnect và xử lý `READONLY`/timeout sau failover.
5. Hiểu điều gì Sentinel **có thể** bảo đảm và điều gì vẫn không bảo đảm: mất write, tính nhất quán, split-brain, timeout và idempotency.
6. Tích hợp Java Lettuce hoặc Jedis với Sentinel-aware client thay vì tự chọn primary bằng `PING`.
7. Kiểm tra cấu hình ACL/TLS, networking, hostname/NAT, Sentinel quorum và tính sẵn sàng của ít nhất một endpoint điều phối.
8. Thiết kế bài kiểm thử và dashboard quan sát thời điểm đổi primary, downtime, retry, duplicate effect và replica lag.

## 2. Primary, replica và Sentinel có trách nhiệm khác nhau

| Thành phần | Việc chính | Cổng mặc định thường gặp |
|---|---|---|
| Redis primary | Nhận ghi, lưu dataset, phát replication stream | 6379 |
| Redis replica | Sao chép dataset bất đồng bộ, có thể phục vụ đọc | 6379 ở host khác |
| Sentinel process | Theo dõi Redis, tham gia phát hiện lỗi/failover, trả lời topology cho client | 26379 |
| Java Sentinel-aware client | Hỏi Sentinel, chọn primary hiện hành, tạo data connection | Từ client tới cả 26379 và 6379 |

Cổng 6379 và 26379 chỉ là các **giá trị mặc định/thường dùng**. Mỗi node có thể sử dụng cổng khác. Khi chạy lab trên cùng máy, phải chọn các cổng không trùng.

### 2.1. Sentinel không phải proxy chuyển tiếp mọi lệnh

Một lỗi kiến trúc:

```text
Java -> Sentinel :26379 -> SET key value    // SAI vai trò
```

Sentinel không phải một Redis data proxy cho tất cả lệnh GET/SET. Nó trả thông tin topology và điều phối failover. Sau khi nhận endpoint primary, client kết nối **tới primary Redis** để thao tác dữ liệu.

Đường đúng:

```text
Java --SENTINEL get-master-addr-by-name--> Sentinel
Java <------ primary host/port ------------ Sentinel
Java ----------------- SET ---------------> Redis primary
```

Một số client hỗ trợ Sentinel-aware connection sẽ che các bước này sau API; nhưng giao thức bên dưới vẫn có ranh giới control-plane và data-plane.

### 2.2. Sentinel không thay Redis Cluster

- **Sentinel** điều phối failover cho một hoặc nhiều **nhóm Redis primary–replica**, không phân chia keyspace thành các hash slots.
- **Redis Cluster** phân phối dữ liệu sang nhiều primary theo slot và có cơ chế failover/topology riêng.
- **Replication** chuyển những thay đổi primary sang replica, thường bất đồng bộ.

Không đưa một Redis Cluster vào chế độ Sentinel chỉ vì muốn tìm primary theo một tên chung. Với Cluster, dùng **cluster-aware client** hiểu `MOVED`, `ASK`, slot map và topology, không dùng `get-master-addr-by-name` làm phép tìm primary duy nhất cho toàn keyspace.

## 3. Tên logic của primary: “mymaster” nghĩa là gì?

Trong Sentinel config, người quản trị có thể khai báo:

```conf
sentinel monitor mymaster 10.0.1.10 6379 2
```

Các phần:

| Phần | Ý nghĩa |
|---|---|
| `sentinel monitor` | Theo dõi một nhóm primary–replica |
| `mymaster` | **Tên logic** của nhóm, do quản trị đặt |
| `10.0.1.10` | IP/hostname của primary ban đầu mà Sentinel theo dõi |
| `6379` | Cổng primary ban đầu |
| `2` | **Quorum** để đồng ý primary gặp lỗi ở cấp objective-down |

Ví dụ tên khác: `redis-learning-cache` hoặc `redis-user-session`. Ứng dụng cần dùng **đúng tên** mà các Sentinel trong nhóm biết.

**Tên nhóm primary không phải:**

- Redis key, prefix hoặc logical database index.
- Hostname DNS tự động phân giải thành primary.
- Một IP cố định.
- Địa chỉ của chính Sentinel.
- Danh sách địa chỉ replica.

Điều quan trọng là khi primary được thay thế sau failover, **tên nhóm vẫn giữ nguyên**, còn endpoint trả về có thể thay đổi:

```text
mymaster at T0 -> 10.0.1.10:6379
mymaster at T1 -> 10.0.1.20:6379
```

Java service tiếp tục cấu hình `masterName=mymaster`, nhưng phải có client hiểu việc refresh endpoint.

### 3.1. Một Sentinel có thể biết nhiều nhóm

```conf
sentinel monitor learning-cache 10.0.1.10 6379 2
sentinel monitor session-store 10.0.2.10 6379 2
```

Sentinel có thể quản lý nhiều nhóm; `SENTINEL get-master-addr-by-name learning-cache` và `... session-store` là hai truy vấn khác nhau. Client không được chọn một nhóm tùy ý vì thấy nó đang `up`.

### 3.2. Các tên phải thống nhất giữa các Sentinel

Trong một deployment HA, những Sentinel cùng quản lý nhóm cần thống nhất cấu hình và thông tin discovery. Nếu một Sentinel cấu hình `cache-primary`, Sentinel khác lại gọi cùng nhóm là `redis-main`, một Java client dùng cùng `masterName` có thể nhận “không có nhóm này” khi chuyển giữa endpoint.

Trong quy trình triển khai cần kiểm thử `get-master-addr-by-name` từ **từng Sentinel bootstrap endpoint**, không chỉ một con.

## 4. Lệnh cốt lõi: SENTINEL get-master-addr-by-name

Cú pháp trên **Sentinel process**:

```text
SENTINEL get-master-addr-by-name <master-name>
```

Ví dụ lab:

```bash
redis-cli -h 127.0.0.1 -p 26379 SENTINEL get-master-addr-by-name mymaster
```

Phản hồi kiểu RESP array có **hai phần tử**:

```text
1) "127.0.0.1"
2) "16379"
```

Ý nghĩa: tại thời điểm trả lời, Sentinel đang nhận diện primary của nhóm `mymaster` ở `127.0.0.1:16379`.

### 4.1. Phản hồi là địa chỉ, không phải health guarantee

Kết quả trên **không chứng minh**:

- Primary hiện còn reachable từ máy Java.
- Primary đã được replica áp dụng mọi write trước đó.
- Mọi Sentinel đã hội tụ cùng một kết quả.
- Endpoint không thay đổi ngay sau response.
- Cổng đó đã có quyền ACL/TLS phù hợp với ứng dụng.

Ví dụ có race:

```text
T1 Client hỏi Sentinel -> primary A
T2 Sentinel bắt đầu/hoàn tất failover -> primary B
T3 Client cố SET tới A -> timeout hoặc READONLY
T4 Client cần hỏi lại Sentinel và kết nối B
```

Đây là **topology race** bình thường trong hệ phân tán. Vì thế discovery phải gắn với **reconnect/refresh khi lỗi**, không chỉ gọi đúng một lần lúc khởi động rồi giữ host mãi mãi.

### 4.2. Khi trả về nil, lỗi hoặc địa chỉ không kết nối được

Client phải xử lý riêng:

1. **Không tìm thấy tên nhóm:** sai `masterName` hoặc Sentinel không biết nhóm; không fallback sang một Redis bất kỳ.
2. **Sentinel không reachable:** thử các Sentinel bootstrap khác với timeout/backoff.
3. **Sentinel trả host/port không hợp lệ:** cảnh báo cấu hình/discovery, không tự đoán endpoint.
4. **Có endpoint nhưng connect data node thất bại:** refresh topology, kiểm tra role và mạng/TLS/ACL.
5. **Endpoint cũ trở thành replica:** tránh tiếp tục write; xử lý `READONLY` theo chính sách của client.

Phản hồi null/nil hoặc Redis error cụ thể phụ thuộc tình huống, giao thức và client library. Không parser mảng trả lời theo giả định luôn có đủ hai phần tử.

### 4.3. Không dùng PING để xác định primary

`PING` có thể trả `PONG` từ cả primary lẫn replica. Điều đó chỉ phản ánh khả năng Redis process trả lời, không chứng minh role:

```text
PING primary -> PONG
PING replica -> PONG
```

Nếu cần xác thực role tại data endpoint trong runbook, dùng:

```bash
redis-cli -p 16379 ROLE
redis-cli -p 16379 INFO replication
```

Lưu ý: `ROLE` cũng là một snapshot trạng thái. Một Redis vừa trả `master` vẫn có thể đổi role trước lệnh SET sau đó. Client cần xử lý lỗi và failover, không dựng bảo đảm tuyệt đối từ một lần check.

## 5. Tại sao phải cấu hình nhiều Sentinel bootstrap endpoints?

Khi application chỉ biết:

```properties
sentinel.host=10.0.0.11
sentinel.port=26379
```

thì việc chính Sentinel ở `10.0.0.11` bị ngắt sẽ làm **mất đường khám phá primary**, dù Redis data plane và các Sentinel khác vẫn khỏe. Đây là single point of failure trong **client configuration**.

Một cấu hình tốt hơn:

```properties
redis.sentinel.master=mymaster
redis.sentinel.nodes=10.0.0.11:26379,10.0.0.12:26379,10.0.0.13:26379
```

Các địa chỉ trên chỉ là ví dụ; trong production phải lấy từ topology thật. Máy khách cần thử lần lượt/đồng thời có kiểm soát qua các Sentinel còn reachable, tránh gắn cả logic vào endpoint đầu tiên.

### 5.1. Nhiều Sentinel không đồng nghĩa nhiều Redis primaries

```text
Sentinel S1 ─┐
Sentinel S2 ─┼── monitor nhóm "mymaster" ── Redis primary P
Sentinel S3 ─┘                               ├── Replica R1
                                              └── Replica R2
```

Có ba Sentinel để tăng khả năng giám sát/điều phối và discovery; nhưng vẫn chỉ có **một primary được chọn** cho nhóm đó. Client không round-robin write giữa Redis replicas chỉ vì có nhiều Sentinel.

### 5.2. Vì sao thường dùng ba Sentinel ở các failure domains khác nhau?

Sentinel cần **quorum** để xác nhận objective down và cần **đa số Sentinel có thẩm quyền** tham gia bầu leader failover theo thuật toán. Với ba Sentinel trên ba máy/vùng lỗi độc lập, hệ có thể chịu mất một Sentinel mà vẫn còn hai Sentinel liên lạc với nhau.

Ví dụ quorum=2:

| Sentinel còn liên lạc với nhau | Khả năng tiến hành failover |
|---|---|
| S1, S2, S3 | Có nếu điều kiện khác đáp ứng |
| S1, S2 | Có thể có majority 2/3 và quorum 2 |
| Chỉ S1 | Không đủ quorum/majority để tự failover |

**Đừng tưởng đặt ba process Sentinel trên cùng một VM là HA ba failure domains.** Cùng một VM chết thì cả ba cùng chết. Một lab local có thể chạy như vậy để học API, nhưng không mô phỏng độ sẵn sàng của production.

### 5.3. Client chỉ cần kết nối được một Sentinel để khám phá?

Về **truy vấn discovery đơn lẻ**, client có thể lấy được endpoint từ **một Sentinel có thông tin hợp lệ**. Nhưng việc **failover tự động được phép diễn ra** do Sentinel quorum/majority quyết định trong hệ thống điều phối.

Đây là hai khía cạnh khác nhau:

- **Client reachability:** ít nhất một Sentinel đang trả lời được.
- **Failover authority:** đủ quorum + majority để Sentinel đồng thuận/chọn leader.

Một client có thể truy vấn Sentinel trả lời bình thường trong khi Sentinel cluster không đủ majority để thực hiện failover. Không lấy `get-master-addr-by-name` thành công làm bằng chứng Sentinel HA vẫn đầy đủ.

## 6. Những lệnh SENTINEL hữu ích để kiểm tra discovery

Thực hiện **trên cổng Sentinel**, ví dụ `-p 26379`, không phải primary Redis `-p 16379`:

```bash
redis-cli -p 26379 SENTINEL masters
redis-cli -p 26379 SENTINEL master mymaster
redis-cli -p 26379 SENTINEL get-master-addr-by-name mymaster
redis-cli -p 26379 SENTINEL replicas mymaster
redis-cli -p 26379 SENTINEL sentinels mymaster
redis-cli -p 26379 SENTINEL ckquorum mymaster
```

| Lệnh | Dữ liệu trả về | Dùng khi nào |
|---|---|---|
| `SENTINEL masters` | Thông tin những nhóm primary được Sentinel theo dõi | Phát hiện sai tên nhóm hoặc config thiếu |
| `SENTINEL master mymaster` | Bản ghi chi tiết nhóm primary, flags, địa chỉ, epoch... | Kiểm tra view của Sentinel |
| `SENTINEL get-master-addr-by-name mymaster` | Endpoint host/port primary hiện được biết | Client discovery |
| `SENTINEL replicas mymaster` | Các replicas được biết và trạng thái liên quan | Điều tra ứng viên failover/replica health |
| `SENTINEL sentinels mymaster` | Các Sentinels khác đã được biết cho nhóm | Kiểm tra peer discovery |
| `SENTINEL ckquorum mymaster` | Kiểm tra khả năng đủ quorum/majority theo thông tin Sentinel | Chẩn đoán khả năng failover |

Thông tin `master` hoặc `replicas` có thể xuất hiện dưới dạng RESP array/map field–value, phụ thuộc Redis/protocol/client. **Không nên viết Java parser tự dựa vào vị trí các phần tử** khi thư viện đã có Sentinel topology abstraction.

### 6.1. So sánh kết quả trên từng Sentinel

Khi có ba Sentinel:

```bash
redis-cli -p 26379 SENTINEL get-master-addr-by-name mymaster
redis-cli -p 26380 SENTINEL get-master-addr-by-name mymaster
redis-cli -p 26381 SENTINEL get-master-addr-by-name mymaster
```

Nếu các kết quả khác nhau ngay lúc failover, đó có thể là thời gian Sentinel đang hội tụ thông tin. Nếu khác nhau **kéo dài**, cần kiểm tra:

- Các Sentinel có thực sự theo dõi cùng master name?
- Network giữa Sentinels có bị partition?
- Quorum/peer discovery có đúng?
- Có Sentinel dùng cấu hình/stale state cũ?
- Những endpoint được announce có reachable từ mọi vùng?

Không cho client quyết định “lấy địa chỉ phổ biến nhất trong 3 kết quả rồi force primary” nếu chưa hiểu failover epoch và cơ chế Sentinel: việc tự tạo một thuật toán bầu leader khác có thể nguy hiểm.

### 6.2. Địa chỉ trả về thay đổi nhưng master name vẫn cố định

```text
T0:
  get-master-addr-by-name mymaster -> [10.0.1.10,6379]

T1: primary 10.0.1.10 gặp lỗi; Sentinel failover

T2:
  get-master-addr-by-name mymaster -> [10.0.1.20,6379]
```

Client nên có **một logical target** và cập nhật data connections theo target đó. Thay đổi hardcoded host bằng tay trong từng service chỉ làm tăng thời gian khôi phục và nguy cơ một instance còn trỏ sai.

## 7. Khám phá một lần, hay phải khám phá lại?

Ứng dụng cần xử lý một **vòng đời liên tục**, không phải một request DNS duy nhất lúc startup.

```mermaid
flowchart TD
    A["Application start"] --> B["Kết nối Sentinel bootstrap"]
    B --> C{"Có Sentinel reachable?"}
    C -- Không --> D["Backoff + thử Sentinel khác"]
    D --> B
    C -- Có --> E["GET-MASTER-ADDR-BY-NAME mymaster"]
    E --> F{"Endpoint hợp lệ?"}
    F -- Không --> D
    F -- Có --> G["Kết nối data node được chỉ định"]
    G --> H{"Connection/auth/role phù hợp?"}
    H -- Không --> I["Đóng/loại connection lỗi thời"]
    I --> D
    H -- Có --> J["Phục vụ GET/SET theo policy"]
    J --> K{"READONLY, disconnect, timeout, failover event?"}
    K -- Có --> I
    K -- Không --> J
```

### 7.1. Thời điểm client nên refresh topology

- Khi khởi động hoặc khi chưa có data connection hợp lệ.
- Khi connection primary bị ngắt hoặc handshake/auth không thành công.
- Khi lệnh ghi nhận `READONLY` vì endpoint trở thành replica.
- Khi client nhận thông tin Sentinel `+switch-master`, nếu thư viện hỗ trợ theo dõi.
- Khi thư viện xác định primary cũ unreachable/role đã đổi.
- Khi kiểm tra định kỳ cho thấy topology cũ quá lâu, theo policy của ứng dụng.

**Một sự kiện `+switch-master` là tín hiệu hữu ích, không phải điều kiện duy nhất** để refresh. Nếu listener Sentinel đã disconnect đúng lúc event được phát, client sẽ bỏ lỡ nó; cần cả các cơ chế phát hiện lỗi chủ động.

### 7.2. Refresh không được giả định lệnh trước đó chưa chạy

Redis có thể đã thực hiện `INCR` hoặc `XADD` rồi client mất kết nối trước khi nhận reply. Sau refresh, client retry lệnh đó có thể tạo **side effect lặp**.

```text
T1  Java gửi HINCRBY score:42 1 tới primary A
T2  A thực hiện tăng thành công
T3  Network trả reply bị đứt
T4  Sentinel failover / client chuyển sang primary B
T5  Java tự retry HINCRBY score:42 1

=> Có thể tăng 2 lần hoặc ghi nhận trạng thái không như mong đợi.
```

Sử dụng **request ID, idempotency ledger, unique constraint hoặc nguồn giao dịch** nếu hệ thống cần xử lý một event đúng một lần theo nghiệp vụ. Redis Sentinel không thực hiện dedup thay ứng dụng.

### 7.3. Endpoint cũ có thể vẫn nhận PING và GET

Sau khi failover, Redis primary cũ có thể được cấu hình lại thành replica và vẫn trả `PING PONG` hoặc `GET`. Vì vậy health check “TCP mở” chưa đủ để chọn nơi gửi write.

Nếu client không Sentinel-aware, ít nhất phải:

1. Khám phá địa chỉ qua Sentinel.
2. Kiểm tra role và quản lý connection lifecycle.
3. Bắt `READONLY`/disconnect.
4. Refresh từ Sentinel và thử lại theo retry policy.

Trong production, **ưu tiên client Sentinel-aware đã được duy trì và kiểm thử** thay vì tự viết toàn bộ thuật toán này.

## 8. Failover thay đổi những gì trong đường đi của client?

Giả sử topology ban đầu:

```text
Sentinel S1/S2/S3  --> mymaster = A:6379
Redis A            --> primary
Redis B            --> replica of A
Redis C            --> replica of A
Java client        --> data connection to A
```

Khi A ngừng phản hồi, tiến trình Sentinel có thể phát hiện subjective-down rồi objective-down, đạt quorum/majority, chọn một replica đủ điều kiện và yêu cầu nó chuyển thành primary. B được chọn trong ví dụ:

```text
Trước sự cố:                  Sau failover thành công:
   Java -> A (primary)           Java -> B (primary mới)
           |                              |
           +---> B (replica)              +---> C (replica)
           +---> C (replica)

Sentinel "mymaster": A:6379  -> B:6379
```

### 8.1. Cửa sổ thời gian chuyển đổi

| Giai đoạn | Sentinel view | Hành vi ứng dụng |
|---|---|---|
| Ổn định trước sự cố | Primary A | Kết nối A, ghi thành công |
| A không phản hồi | Một/vài Sentinel nghi ngờ A lỗi | Timeout, network errors; không tự promote |
| Sentinel đồng thuận A down | Đang chọn primary mới | Discovery có thể chưa trả endpoint sử dụng được |
| B được promote | Topology đang được cấu hình lại | Một số client còn giữ connection A |
| Sentinel hội tụ địa chỉ B | `get-master-addr-by-name` trả B | Client refresh, kết nối B |
| B phục vụ ổn định | Primary B | Client phục hồi, kiểm tra dữ liệu và retry policy |

**Không có một mốc duy nhất** bảo đảm mọi Sentinel, replica và Java service đồng thời thấy topology mới. Nhất quán điều khiển và nhân bản dữ liệu có độ trễ hữu hạn, phụ thuộc tải/mạng.

### 8.2. +switch-master là notification, không là event log

Sentinel xuất bản sự kiện như `+switch-master` qua cơ chế Pub/Sub riêng; có thể dùng để **gợi ý refresh ngay**. Ví dụ payload khái niệm:

```text
mymaster 10.0.1.10 6379 10.0.1.20 6379
```

Theo thứ tự:

1. Tên nhóm primary.
2. Host primary cũ.
3. Port primary cũ.
4. Host primary mới.
5. Port primary mới.

Về vận hành, listener có thể `SUBSCRIBE +switch-master` **trên Sentinel**, nhưng nó không tự có lịch sử để replay nếu client offline. Trong Java, **đừng chỉ đổi địa chỉ trong callback mà bỏ qua việc xác thực lại connection**: ứng dụng nên để client Sentinel-aware quản lý topology, connection cũ và phản hồi lỗi.

### 8.3. Điều gì xảy ra với các command đang chạy?

Không có bảo đảm mọi command đang in-flight tại thời điểm failover đều được hoàn tất trên B. Một kết nối tới A có thể:

- bị timeout trước khi command đến;
- đã gửi command, nhưng chưa được xử lý;
- command được A xử lý nhưng reply mất;
- command xử lý thành công ở A nhưng thay đổi đó chưa kịp replicate tới B.

Do đó sau failover, client không thể mặc định “retry là an toàn”. Một thao tác `GET` read-only thường có thể retry khi hệ thống chấp nhận độ mới tương ứng; một `INCR`, `HINCRBY`, `XADD` hoặc giao dịch side effect cần **idempotency và reconciliation**.

### 8.4. Sentinel không chữa được mọi dạng split-brain ngay tức thì

Một network partition có thể làm primary A cũ và primary B mới tồn tại trong những góc nhìn khác nhau trong một khoảng. Sentinel không biến Redis thành multi-primary conflict-free store. Tất cả hệ thống quan trọng cần:

- client chọn đúng primary theo topology hội tụ;
- hạn chế giao dịch quan trọng trong phân vùng mạng;
- tránh router/proxy cũ tiếp tục gửi write tới A;
- cân nhắc cấu hình write guard như `min-replicas-to-write` để giảm nguy cơ;
- đối soát dữ liệu/side effect theo nguồn có thẩm quyền.

## 9. Ba loại kết nối mà Java cần phân biệt

Một hệ dùng Sentinel thường có:

```text
1) Sentinel discovery connection
      Java -> sentinel-A/B/C:26379
      SENTINEL get-master-addr-by-name, topology events

2) Redis primary data connection
      Java -> current-primary:6379
      GET / SET / HSET / XADD / EVAL

3) Optional Redis replica data connection
      Java -> replica:6379
      Read traffic chỉ khi ứng dụng chấp nhận stale
```

### 9.1. Khác nhau giữa Sentinel URI và Redis URI

Client thư viện có thể hỗ trợ URI/syntax riêng cho Sentinel. Ví dụ một **logical connection** tới `mymaster` dùng danh sách Sentinel bootstrap khác với kết nối thẳng `redis://10.0.1.10:6379`.

Chỉ cách khai báo endpoint ban đầu chưa đủ; cần kiểm tra thư viện Java có hỗ trợ:

- tìm primary mới sau failover;
- đóng/reconnect những socket cũ;
- failover discovery sang Sentinel khác;
- quản lý authentication tới **Sentinel** và **Redis data nodes**;
- xử lý TLS certificate và advertised hostnames;
- chính sách read preference nếu đọc replicas;
- timeout/retry, topology refresh và callback thread.

**Không coi “Redis client có thể connect tới Sentinel port” là “Redis client biết quản lý failover Sentinel”.** Hai tính năng khác nhau.

### 9.2. Sentinel và primary có thể cần credentials riêng

Ví dụ:

```text
Sentinel control-plane:
   host=sentinel-1.internal
   port=26379
   user=app-discovery
   auth=sentinel-credentials

Redis data-plane:
   host=current-primary.internal
   port=6379
   user=app-redis-data
   auth=redis-credentials
```

Đây là **các giá trị minh họa**, không đưa secret thật vào tài liệu/command.

Thư viện Java cần biết cả hai loại credentials khi cấu hình yêu cầu ACL/TLS. Nếu chỉ truyền password Redis cho Sentinel (hoặc ngược lại), discovery có thể lỗi `NOAUTH`, `WRONGPASS` hoặc kết nối data node thất bại sau khi có host/port.

### 9.3. Sentinel ACL không phải quyền ghi Redis data key

Sentinel service trả topology qua các lệnh `SENTINEL ...`. Việc một tài khoản có quyền đọc topology không chứng minh tài khoản ấy được `SET` trên primary. Ngược lại, một tài khoản Redis có quyền GET/SET không tự có quyền quản trị Sentinel.

**Nguyên tắc least privilege:** ứng dụng thường chỉ cần khám phá topology và thực thi data commands cho nghiệp vụ; không cần quyền để chạy `SENTINEL FAILOVER`, `SENTINEL RESET`, `CONFIG SET` hoặc thay đổi monitor configuration.

## 10. Java Lettuce: kết nối theo logical master name

Lettuce cung cấp hỗ trợ Sentinel. Với những bản Lettuce có API `RedisURI.Builder.sentinel(...)`, chương trình có thể khai báo tên nhóm và danh sách endpoints **một lần**, để thư viện quản lý kết nối chủ động thay vì hardcode primary IP.

### 10.1. Ví dụ Java tối thiểu, không cần password trong lab

```java
import io.lettuce.core.RedisClient;
import io.lettuce.core.RedisURI;
import io.lettuce.core.api.StatefulRedisConnection;

public final class LettuceSentinelDiscoveryDemo {
    public static void main(String[] args) {
        RedisURI uri = RedisURI.Builder
                .sentinel("127.0.0.1", 26379, "mymaster")
                .withSentinel("127.0.0.1", 26380)
                .withSentinel("127.0.0.1", 26381)
                .build();

        RedisClient client = RedisClient.create(uri);
        try (StatefulRedisConnection<String, String> connection =
                     client.connect()) {
            // Client dùng logical master mymaster để tìm Redis data node.
            String reply = connection.sync().set(
                    "lab:sentinel:course:42", "published");
            System.out.println("SET reply = " + reply);

            String value = connection.sync().get(
                    "lab:sentinel:course:42");
            System.out.println("Current value = " + value);
        } finally {
            client.shutdown();
        }
    }
}
```

**Điều kiện chạy:** Lab phải có Redis primary/replicas và ba Sentinel tại các cổng đúng, cùng monitor group `mymaster`. Các method/ký hiệu trên là mẫu theo các bản Lettuce hỗ trợ builder Sentinel; kiểm tra chính xác dependency đang dùng và cấu hình reconnection. Nếu thư viện phiên bản khác có overload riêng, áp dụng tài liệu của phiên bản đó thay vì sao chép mù.

**Lưu ý:** ví dụ chỉ có một GET/SET thành công, không chứng minh failover ngay giữa command đã an toàn hoặc write luôn không mất. Khi failover phải chạy integration test bên dưới.

### 10.2. Sentinel credentials và Redis credentials

Ở môi trường bảo mật, không hardcode secret thành literal trong Java:

```java
// Pseudocode cấu hình, không phải method Lettuce bắt buộc:
SentinelSettings settings = config.loadSentinelSettings();
settings.masterName();         // "mymaster"
settings.sentinelEndpoints();  // 3 endpoints
settings.sentinelAuth();       // credentials từ Secret Manager
settings.redisDataAuth();      // credentials khác từ Secret Manager
settings.useTls();             // bật TLS khi deployment yêu cầu
```

*`SentinelSettings` là mô hình do dự án tự định nghĩa.* Cách set ACL username/password cho Sentinel và cho Redis data connection khác nhau theo Lettuce version; kiểm tra docs/contract thay vì đoán tên setter.

Nếu Sentinel trả hostname chỉ hợp lệ bên trong VPC, application phải chạy ở network có thể resolve/reach hostname ấy. TLS certificate cần khớp tên/CA được client tin cậy; không tắt hostname verification chỉ để vượt lỗi failover.

### 10.3. Retry phải phân loại theo lệnh

| Tình huống | Cách xử lý gợi ý |
|---|---|
| `GET` timeout | Client refresh/reconnect, retry giới hạn nếu nghiệp vụ cho phép |
| `SET key value` cùng value (idempotent theo state) | Có thể retry theo policy; vẫn xem TTL/side effect |
| `INCR` timeout | **Không** retry vô điều kiện; có thể đã tăng |
| `XADD` timeout | Cần event ID/dedup và source of truth; retry có thể tạo entry trùng |
| `READONLY` trên data endpoint | Endpoint đã không còn writable; refresh primary |
| Sentinel `NOAUTH` | Sửa credentials, không spam retry |
| Sai tên `mymaster` | Lỗi config; không fallback Redis ngẫu nhiên |
| Tất cả Sentinel unreachable | Fail discovery, backoff và báo trạng thái degraded |

Ngay cả `SET key value` lặp lại cũng có thể làm mới TTL hoặc ghi đè giá trị mới do request khác cập nhật; “idempotent” phải đánh giá **toàn bộ ngữ nghĩa nghiệp vụ**, không chỉ tên lệnh.

### 10.4. Nguy cơ khi dùng connection pool và stale connections

Một pool có thể còn giữ socket tới primary A cũ dù Sentinel đã chuyển sang B. Nếu pool/framework không nhận diện topology change, request mới borrow một stale connection và gặp `READONLY`/timeout.

Trước khi go-live cần kiểm tra:

1. Client có thông báo topology change không?
2. Những connection đã mượn đang in-flight xử lý thế nào?
3. Connections cũ có bị evict không?
4. Pool có tự reconnect tới B không, hay vẫn cố A?
5. Khi timeout, framework tự replay command hay chỉ báo lỗi?
6. Có metric về failover và số connection đang trỏ vào từng endpoint không?

**Không tự tăng retry count thành vô hạn**: các request không idempotent có thể bị nhân đôi và outage kéo dài do retry storm.

## 11. Java Jedis: dùng JedisSentinelPool

Nếu ứng dụng dùng Jedis, một mẫu phổ biến là khai báo master name và danh sách Sentinel rồi lấy connection thông qua `JedisSentinelPool`:

```java
import java.util.Set;
import redis.clients.jedis.Jedis;
import redis.clients.jedis.JedisSentinelPool;

public final class JedisSentinelDiscoveryDemo {
    public static void main(String[] args) {
        Set<String> sentinelEndpoints = Set.of(
                "127.0.0.1:26379",
                "127.0.0.1:26380",
                "127.0.0.1:26381");

        try (JedisSentinelPool pool =
                     new JedisSentinelPool("mymaster", sentinelEndpoints)) {
            try (Jedis jedis = pool.getResource()) {
                jedis.set("lab:sentinel:course:42", "published");
                System.out.println(
                        jedis.get("lab:sentinel:course:42"));
            }
        }
    }
}
```

**Điều kiện:** Jedis version cung cấp constructor tương ứng và Redis/Sentinel lab không yêu cầu credentials. Cách cấu hình ACL, TLS, pool timeout và API có thay đổi giữa các phiên bản Jedis; cần kiểm tra thư viện dự án. `Set.of` cần Java 9+.

### 11.1. Vai trò của pool trong lúc failover

JedisSentinelPool được thiết kế để tìm current master và quản lý pool khi topology thay đổi theo Sentinel. Tuy vậy, điều đó không có nghĩa **mọi command in-flight** sẽ tự thành công hoặc retry tự động an toàn:

- Một resource đã lấy từ pool có thể đang dùng socket tới A cũ.
- Khi A mất, lệnh có thể timeout.
- Client phải trả/đóng resource đúng cách; pool tạo kết nối mới tới endpoint cập nhật theo cơ chế version đang dùng.
- Ứng dụng vẫn phải phân biệt request idempotent và non-idempotent khi retry.

Trong production, đo thời gian từ Sentinel event tới lúc connection pool thực sự gửi command ghi thành công tới B.

### 11.2. Phân biệt SentinelPool và Cluster client

`JedisSentinelPool` phù hợp với một nhóm primary–replica được Sentinel quản lý. Nếu Redis được chia theo slot trên nhiều primaries, dùng cơ chế client Cluster theo tài liệu Jedis. Không cố lấy một Sentinel master name rồi gửi mọi key của Redis Cluster tới một node.

## 12. Java Spring Data Redis: vì sao tên logical master phải có trong config?

Trong hệ Spring Boot/Spring Data Redis, lớp cấu hình thường khai báo nhóm Sentinel:

```yaml
spring:
  data:
    redis:
      sentinel:
        master: mymaster
        nodes:
          - 127.0.0.1:26379
          - 127.0.0.1:26380
          - 127.0.0.1:26381
```

**Ví dụ theo dòng Spring Boot 3.x** thường dùng tiền tố `spring.data.redis`. Ở dòng Spring Boot cũ, thuộc tính có thể nằm dưới `spring.redis`; **phải tra phiên bản framework thực tế** và cách đặt password/user/SSL. Không dùng đồng thời cấu hình standalone `spring.data.redis.host` cứng nếu framework ưu tiên sai chế độ.

### 12.1. Điểm cần kiểm tra khi dùng RedisTemplate

- Connection factory có được tạo từ **Sentinel configuration** hay đang dùng một host cố định?
- Pool có bị giữ connection tới A cũ sau failover?
- Lệnh script/transaction dùng connection nào?
- Lệnh `MULTI/EXEC` hoặc `WATCH` bị ngắt giữa failover xử lý thế nào?
- Timeout Redis có bị tự retry bởi framework ở tầng khác không?
- Health indicator chỉ PING hay có xác minh Redis primary read/write path?

Chỉ khai báo YAML rồi thấy ứng dụng khởi động là **chưa phải** bài kiểm thử failover thành công. Cần thực hiện test đổi primary thực sự trên môi trường lab.

### 12.2. Đọc replica với Spring/Lettuce

Một số cấu hình Lettuce hỗ trợ read preference đọc replicas. Điều này không biến replica thành primary hoặc bảo đảm read-your-writes:

```text
POST /course -> HSET vào primary B
GET /course  -> đọc replica C

C có thể chưa có update vừa ghi.
```

Khi cần dữ liệu ngay sau write, chọn primary hoặc cơ chế version fence. Sentinel giúp tìm **nơi ghi**, không tự quyết định độ mới phù hợp cho từng business read.

## 13. Lab: hai replica và ba Sentinel trên localhost

Lab này minh họa **khám phá primary và thay đổi endpoint sau failover**. Tất cả server chạy trên một máy chỉ để học giao thức, **không tạo ra ba failure domains độc lập**. Không chạy các thao tác sau trên Redis có dữ liệu sản xuất.

### 13.1. Sơ đồ cổng

```text
Redis data nodes:
  Redis A: 127.0.0.1:16379 (primary ban đầu)
  Redis B: 127.0.0.1:16380 (replica ban đầu)
  Redis C: 127.0.0.1:16381 (replica ban đầu)

Sentinel processes:
  S1: 127.0.0.1:26379
  S2: 127.0.0.1:26380
  S3: 127.0.0.1:26381

Tên nhóm: mymaster
Quorum: 2
```

Tránh chạy hai server cùng một cổng và không dùng lại data directory của Redis hiện có.

### 13.2. Tạo thư mục lab (người học thực hiện khi tự học)

```bash
mkdir -p /tmp/redis-sentinel-lab/redis-a
mkdir -p /tmp/redis-sentinel-lab/redis-b
mkdir -p /tmp/redis-sentinel-lab/redis-c
mkdir -p /tmp/redis-sentinel-lab/s1
mkdir -p /tmp/redis-sentinel-lab/s2
mkdir -p /tmp/redis-sentinel-lab/s3
```

Đường dẫn dùng cho Linux/macOS/WSL. Trên hệ điều hành khác thay bằng sáu thư mục riêng đã được tạo với quyền ghi. **Không dùng thư mục persistence của bất kỳ server thật nào**.

### 13.3. Khởi động ba Redis data instances

Ở ba terminal riêng:

```bash
# Terminal A: primary
redis-server --port 16379 --bind 127.0.0.1 --protected-mode yes --dir /tmp/redis-sentinel-lab/redis-a --save "" --appendonly no
```

```bash
# Terminal B: replica của 16379
redis-server --port 16380 --bind 127.0.0.1 --protected-mode yes --dir /tmp/redis-sentinel-lab/redis-b --save "" --appendonly no --replicaof 127.0.0.1 16379
```

```bash
# Terminal C: replica của 16379
redis-server --port 16381 --bind 127.0.0.1 --protected-mode yes --dir /tmp/redis-sentinel-lab/redis-c --save "" --appendonly no --replicaof 127.0.0.1 16379
```

Các tùy chọn `--save "" --appendonly no` chỉ tạo **lab tạm**. Chúng bỏ cơ chế persistence thông thường để tiện dọn dữ liệu và **không phù hợp cho sản xuất**. Redis vẫn có thể tạo nội dung tạm phục vụ replication, tùy cơ chế.

Kiểm tra role:

```bash
redis-cli -p 16379 ROLE
redis-cli -p 16380 ROLE
redis-cli -p 16381 ROLE
```

Kỳ vọng 16379 là `master`; 16380, 16381 là `slave` theo tên field giao thức cũ. Chỉ tiếp tục khi replica sync/link đủ khỏe:

```bash
redis-cli -p 16380 INFO replication
redis-cli -p 16381 INFO replication
```

### 13.4. Cấu hình ba Sentinel

Sentinel cần **file cấu hình có quyền ghi** vì Sentinel tự lưu/rewrite trạng thái topology và các thông số thay đổi. Người học tạo các file cấu hình **riêng** trong ba thư mục `s1/s2/s3`.

File `/tmp/redis-sentinel-lab/s1/sentinel.conf`:

```conf
port 26379
bind 127.0.0.1
protected-mode yes
dir /tmp/redis-sentinel-lab/s1
sentinel monitor mymaster 127.0.0.1 16379 2
sentinel down-after-milliseconds mymaster 10000
sentinel failover-timeout mymaster 60000
sentinel parallel-syncs mymaster 1
```

File `/tmp/redis-sentinel-lab/s2/sentinel.conf` có nội dung tương tự nhưng:

```conf
port 26380
bind 127.0.0.1
protected-mode yes
dir /tmp/redis-sentinel-lab/s2
sentinel monitor mymaster 127.0.0.1 16379 2
sentinel down-after-milliseconds mymaster 10000
sentinel failover-timeout mymaster 60000
sentinel parallel-syncs mymaster 1
```

File `/tmp/redis-sentinel-lab/s3/sentinel.conf`:

```conf
port 26381
bind 127.0.0.1
protected-mode yes
dir /tmp/redis-sentinel-lab/s3
sentinel monitor mymaster 127.0.0.1 16379 2
sentinel down-after-milliseconds mymaster 10000
sentinel failover-timeout mymaster 60000
sentinel parallel-syncs mymaster 1
```

**Không copy nguyên file của Sentinel S1 để chạy ba processes cùng một chỗ** mà không sửa cổng, thư mục và các metadata có thể bị Sentinel rewrite. Mỗi Sentinel phải có config writable riêng, đồng thời cùng theo dõi nhóm `mymaster`.

### 13.5. Khởi động các Sentinel

Ở ba terminal mới:

```bash
redis-server /tmp/redis-sentinel-lab/s1/sentinel.conf --sentinel
```

```bash
redis-server /tmp/redis-sentinel-lab/s2/sentinel.conf --sentinel
```

```bash
redis-server /tmp/redis-sentinel-lab/s3/sentinel.conf --sentinel
```

Có thể sử dụng executable `redis-sentinel` với file config theo bản phân phối. Nếu process không khởi động, kiểm tra file writable, cổng đang dùng, phiên bản Redis và quyền network; **không sửa server production để chữa lỗi lab**.

### 13.6. Khám phá endpoint từ từng Sentinel

```bash
redis-cli -p 26379 SENTINEL get-master-addr-by-name mymaster
redis-cli -p 26380 SENTINEL get-master-addr-by-name mymaster
redis-cli -p 26381 SENTINEL get-master-addr-by-name mymaster
redis-cli -p 26379 SENTINEL replicas mymaster
redis-cli -p 26379 SENTINEL sentinels mymaster
redis-cli -p 26379 SENTINEL ckquorum mymaster
```

Nếu mọi thứ ổn định, từng Sentinel có thể trả `127.0.0.1:16379`. Trước khi kiểm thử failover, cần xác nhận các Sentinel đã biết peers và replica, đủ quorum, dữ liệu ở các replicas đã sync.

### 13.7. Ghi một giá trị chuẩn để theo dõi

```bash
redis-cli -p 16379 SET lab:sentinel:before healthy
redis-cli -p 16380 GET lab:sentinel:before
redis-cli -p 16381 GET lab:sentinel:before
```

Đọc replica có thể trễ rất ngắn vì replication bất đồng bộ. Nếu GET chưa thấy, kiểm tra link và chờ theo budget; không dùng việc đọc một key duy nhất làm bằng chứng mọi dữ liệu đã bền vững.

### 13.8. Thử failover trên server lab riêng

Ở **terminal A đang chạy Redis primary 16379 do bạn vừa tạo**, dừng process lab bằng **Ctrl+C**. Không chạy `SHUTDOWN` hoặc `FLUSHALL` trên server mà bạn không xác nhận rõ là của lab.

Theo dõi trạng thái theo thời gian:

```bash
redis-cli -p 26379 SENTINEL get-master-addr-by-name mymaster
redis-cli -p 26380 SENTINEL get-master-addr-by-name mymaster
redis-cli -p 26381 SENTINEL get-master-addr-by-name mymaster
redis-cli -p 16380 ROLE
redis-cli -p 16381 ROLE
```

Khi đủ điều kiện, Sentinel có thể chọn 16380 **hoặc** 16381 làm primary mới. Không hardcode “chắc chắn sẽ là 16380”: thuật toán xét độ sẵn sàng, độ trễ replication, priority, offset và thông số khác.

Gọi truy vấn discovery nhiều lần theo các mốc thay đổi để quan sát. **Không** bắt client/ứng dụng `sleep` đúng 10 giây rồi chắc chắn đã failover; thời gian thực tế có thể khác `down-after-milliseconds` do phát hiện lỗi, bầu leader, sync và mạng.

### 13.9. Kiểm tra client sau failover

Ứng dụng Java với Sentinel-aware client:

1. Không được giữ mãi Redis A:16379 làm primary vì config bootstrap ban đầu.
2. Phải tìm được endpoint mới của `mymaster`.
3. Khi data connection mới sẵn sàng, có thể `SET lab:sentinel:after reconnected`.
4. Đọc lại từ primary mới; kiểm tra behavior của lệnh đã in-flight khi A chết.
5. Nếu một command thất bại do timeout/READONLY, phân loại retry chứ không replay mọi write tự động.

Đây là bài kiểm thử **đường đi client**. Việc một Sentinel đã trả endpoint mới không đủ để coi Java client hoạt động đúng; phải quan sát một data write thực sự trên primary mới.

### 13.10. Dọn lab an toàn

Chỉ tắt đúng các terminal/process do bạn khởi tạo, kiểm tra cổng trước khi dừng. Tránh khởi động lại Redis A cũ mà không hiểu Sentinel sẽ đưa nó về vai trò gì; khi rejoin, nó có thể được cấu hình lại thành replica và dataset cũ có thể bị thay thế.

Vì lab tắt persistence, dữ liệu tạm có thể biến mất khi process kết thúc. **Không sử dụng topology này để rèn luyện thao tác lưu dữ liệu quan trọng**.

## 14. Cách xem sự kiện Sentinel về thay đổi primary

Sentinel tạo event notifications như:

```text
+sdown
-sdown
+odown
-odown
+try-failover
+elected-leader
+selected-slave
+promoted-slave
+switch-master
```

Tên event chi tiết phụ thuộc tình huống/phiên bản. Một listener có thể theo dõi một số kênh để tăng tốc phản ứng topology:

```bash
# Chạy terminal riêng, kết nối TỚI SENTINEL:
redis-cli -p 26379 SUBSCRIBE +switch-master
```

Một terminal khác có thể xem log và query discovery. `redis-cli` ở subscribe mode thông thường dùng Ctrl+C để thoát.

### 14.1. Những sự kiện cần hiểu đúng

| Event | Nghĩa khái quát | Client làm gì? |
|---|---|---|
| `+sdown` | Sentinel đơn lẻ nhận định instance down | Ghi nhận/alert, chưa coi failover hoàn tất |
| `+odown` | Nhóm Sentinel nhận định primary objectively down | Theo dõi failover, không tự chọn primary |
| `+try-failover` | Sentinel bắt đầu thử failover | Chuẩn bị error handling |
| `+promoted-slave` | Một replica được promote trong quy trình | Chưa mặc định mọi client đã chuyển |
| `+switch-master` | Sentinel nhận diện chuyển primary từ địa chỉ cũ sang mới | Refresh topology, kiểm tra data connection |

**Không nên đồng nhất `+sdown` với `+switch-master`**. Một Sentinel có thể nghi ngờ server down nhưng quorum chưa đủ; nếu client đổi primary theo `+sdown` nó có thể gây ra quyết định sai.

### 14.2. Event là gợi ý, query là phép đối soát

Subscriber event có thể offline, bị ngắt hoặc mất message. Vì vậy:

```text
Nhận +switch-master:
  -> yêu cầu client Sentinel-aware refresh topology
  -> không chỉ tin một payload; kiểm tra endpoint/role

Mất event:
  -> lỗi connection READONLY/timeout hoặc health poll
  -> refresh qua Sentinel dù không thấy +switch-master
```

Không lấy Pub/Sub event làm audit trail bền vững hoặc thay toàn bộ logic failover handling.

## 15. Khám phá ở topology có NAT, Docker, Kubernetes và TLS

Một trong những lỗi khó tìm nhất là **Sentinel trả endpoint Redis mà Java không thể kết nối tới**, dù ngay trên máy Sentinel mọi thứ hoạt động.

### 15.1. 127.0.0.1 không phải địa chỉ chung của mọi máy

Trong lab mọi process cùng host:

```text
SENTINEL get-master-addr-by-name mymaster -> ["127.0.0.1", "16379"]
```

Trong Docker:

```text
Java container A: 127.0.0.1 = Java container A
Redis container B: 127.0.0.1 = Redis container B
```

Nếu Sentinel trả `127.0.0.1`, Java ở container A kết nối chính nó chứ không tới Redis B. **Việc Sentinel truy vấn thành công không chứng minh địa chỉ trả về reachable từ client.**

### 15.2. Advertised addresses và hostname

Sentinel/Redis có các tùy chọn tự thông báo địa chỉ/port, ví dụ:

- `sentinel announce-ip` / `sentinel announce-port` khi Sentinel cần quảng bá địa chỉ khác với giao diện thật.
- `replica-announce-ip` / `replica-announce-port` khi replica cần quảng bá địa chỉ đúng cho primary/Sentinel.
- Các thiết lập hỗ trợ hostname như `resolve-hostnames`, `announce-hostnames` theo bản Redis/Sentinel phù hợp.

**Không đặt các option chỉ vì thấy kết nối lỗi.** Cần làm rõ ba loại địa chỉ:

1. Client có thể tới **các Sentinel bootstrap** không?
2. Các Sentinel có thể nói chuyện với **nhau** và với Redis nodes không?
3. **Redis data endpoint do Sentinel trả về** có reachable từ Java và khớp TLS certificate không?

NAT/port-forwarding có thể khiến địa chỉ nội bộ của Sentinel hợp lệ với Sentinel nhưng không hợp lệ với client bên ngoài; cần thiết kế service discovery và network policy có kiểm soát.

### 15.3. Lỗi Kubernetes thường gặp

Một hostname pod riêng lẻ có thể thay đổi khi pod bị thay; một Service chung có thể cân bằng qua **primary và replicas cùng lúc**, khiến write gửi nhầm replica. Nếu sử dụng Kubernetes:

- Có service discovery phù hợp cho Sentinel và Redis data nodes.
- Không cho Kubernetes Service ngẫu nhiên trả cả replica cho một ứng dụng đang cần primary.
- Phân biệt stable DNS/announce addresses với địa chỉ pod tạm.
- Đảm bảo Sentinel có thể liên lạc và phát hiện peers theo topology thật.
- Kiểm thử rolling update, rescheduling, network partition và Sentinel failover.

Managed Redis có thể đã cung cấp một endpoint “primary” luôn cập nhật qua hệ thống riêng; khi đó cách tích hợp ưu tiên theo **hợp đồng của dịch vụ managed**, không nhất thiết buộc Java đi qua Sentinel thủ công.

### 15.4. ACL và TLS qua hai network hops

```text
Hop 1: Java --> Sentinel
  - Sentinel port, auth và TLS của Sentinel

Hop 2: Java --> Redis data node hiện hành
  - Redis port, ACL và TLS của Redis
```

Trên máy dev cùng localhost không mật khẩu, cả hai hop có thể chạy được. Production thường cần:

- Credentials riêng, không ghi literal secret vào source.
- CA và hostname verification.
- TLS certificate có tên phù hợp **sau failover**, không chỉ primary ban đầu.
- Firewall cho mọi primary candidate và Sentinel endpoint cần thiết.
- Cơ chế rotate secret không làm client mắc kẹt với connection cũ.

Nếu chỉ mở firewall từ Java tới primary A ban đầu, failover sang B có thể thành công ở Sentinel nhưng Java **không thể truy cập primary mới**. Đây là lỗi kiểm thử cần có từ đầu, không đợi đến incident.

## 16. Discovery khác health, readiness và business consistency

Một API health đơn giản:

```text
GET /health
  -> PING Sentinel = PONG
  -> trả READY
```

không đủ tin cậy cho ứng dụng phải ghi Redis. Sentinel online nhưng primary endpoint trả về có thể sai mạng, ACL thiếu hoặc data node đang phục vụ read-only.

### 16.1. Tách các mức readiness

| Mức | Câu hỏi | Cách đo |
|---|---|---|
| Sentinel reachability | Có ít nhất một Sentinel trả lời? | Sentinel connection/auth |
| Topology discovery | Truy vấn được `mymaster` thành endpoint? | `get-master-addr-by-name` |
| Data reachability | Java connect được endpoint đó? | TCP/TLS/auth trên data node |
| Primary role | Endpoint hiện có role primary? | ROLE/INFO; vẫn xử lý race |
| Write path | Lệnh ghi ứng dụng đến đúng primary? | Probe có kiểm soát hoặc telemetry lỗi |
| Replica health | Replica có đồng bộ theo kịp? | INFO replication, offsets/lag |
| Business state | Dữ liệu đáp ứng tính nhất quán yêu cầu? | Version fence, source of truth, SLO |

Không nên chạy một lệnh `SET` mới trên mỗi health probe mỗi giây mà không có TTL và namespace riêng: có thể tạo write load/key churn. Một lựa chọn là probe role/connection cộng với **synthetic write** ít tần suất trên key lab có TTL ngắn và quyền phù hợp.

### 16.2. Readiness khi failover chưa xong

Trong một khoảng failover, Sentinel reachable nhưng primary chưa có data connection ghi được. Ứng dụng nên báo trạng thái **degraded/not-ready cho write path**, áp dụng backpressure và retry có budget, thay vì trả 200 OK cho tất cả request vì SENTINEL PING vẫn thành công.

Nếu cache Redis là phụ trợ có thể bỏ qua, toàn service có thể tiếp tục phục vụ degraded với DB fallback. Nếu Redis là một dependency bắt buộc, request cần fail fast hoặc xếp hàng có giới hạn theo policy. Không có một đáp án availability chung cho mọi sản phẩm.

### 16.3. Snapshot role không bằng strong consistency

Ngay cả khi `ROLE` của primary trả `master` và `SENTINEL get-master-addr-by-name` trả cùng endpoint, replication bất đồng bộ vẫn có thể làm dữ liệu mới nhất chưa nằm trên replica được promote sau một sự cố kế tiếp.

Sentinel giải **primary discovery và failover coordination**, không tự mang lại serializable transactions hoặc RPO=0.

## 17. Vai trò của replication trong chọn primary mới

Sentinel có thể chọn một replica làm primary mới dựa trên những tín hiệu như **độ khỏe kết nối, replica priority, replication offset và những điều kiện loại ứng viên**. Điểm người viết client cần quan tâm:

- Replica B được promote không nhất thiết đã nhận *mọi* write mà client từng thấy `OK` trên A.
- Replica không đủ khỏe có thể không được chọn, dù nó đang trả `PING PONG`.
- Một replica mới join cần thời gian full sync/partial sync, không nên coi đã sẵn sàng ngay.
- Quá trình failover bao gồm thay đổi role, cấu hình các replica còn lại và hội tụ Sentinel; những bước này không tức thời.

### 17.1. WAIT không biến Sentinel thành zero-data-loss HA

Redis có lệnh:

```text
WAIT numreplicas timeout
```

cho phép client đợi một số replica ACK đến replication offset của các write trước đó trên **cùng Redis client connection**. Ví dụ logic:

```text
Connection to primary A:
  SET lab:sentinel:record 123
  WAIT 1 1000
```

Nếu WAIT trả 1, đã có ít nhất một replica ACK dữ liệu tương ứng theo cơ chế Redis. Nhưng:

- Không chứng minh dữ liệu đã được fsync trên replica.
- Không quyết định replica nào Sentinel sẽ promote.
- Không bảo đảm không mất write trong mọi kịch bản failover.
- Không biến thao tác Redis và database ngoài thành transaction nguyên tử.
- Không làm client có thể retry `INCR` tùy ý sau timeout.

Nếu cần độ bền cao, phải đánh giá persistence RDB/AOF, backup, topology, `WAITAOF` ở phiên bản hỗ trợ, nguồn dữ liệu chính và RPO/RTO thay vì chỉ nhìn một WAIT reply.

### 17.2. Thử nghiệm không được đánh đồng availability với durability

Trong lab, bạn có thể chạy SET rồi stop A, B promote và GET vẫn thấy giá trị. Thử nghiệm thành công **một lần** không chứng minh không có cửa sổ mất dữ liệu. Để đo rủi ro cần kiểm thử dưới write load, replication lag, network partition, failover timing, persistence và idempotency.

### 17.3. Khi nào nên có fallback database?

Nếu Redis chủ yếu là cache:

```text
Redis primary failover in progress
    |
    +--> Java đọc DB source of truth
    +--> trả stale/limited response theo policy
    +--> sau khi Redis phục hồi, rewarm cache
```

Nếu Redis đang giữ state có tính đúng cao như quota giao dịch, không nên mặc định fallback sang một bản cached snapshot rồi tiếp tục ghi như chưa có gì. Cần chuyển trách nhiệm đúng về ledger/database hoặc workflow được thiết kế, tránh tạo hai nguồn sự thật.

## 18. Bảng sự cố: vì sao Sentinel trả primary mà Java vẫn lỗi?

| Triệu chứng | Nguyên nhân khả dĩ | Cách kiểm tra/khắc phục |
|---|---|---|
| `get-master-addr-by-name` không có kết quả | Sai master name hoặc Sentinel chưa monitor | `SENTINEL masters` trên từng Sentinel |
| Một Sentinel trả khác hai Sentinel còn lại | Failover đang hội tụ, partition hoặc stale Sentinel | Đối chiếu `SENTINEL master`, flags, logs/epoch |
| Sentinel truy vấn được nhưng Java connect lỗi | Endpoint được announce sai/NAT/firewall | Thử kết nối **từ máy Java**, không chỉ từ máy Sentinel |
| `PING` Redis OK nhưng SET báo READONLY | Client còn trỏ replica/primary cũ | Sentinel-aware reconnect, kiểm tra `ROLE` |
| Java vẫn gửi tới primary cũ sau failover | Pool giữ stale sockets hoặc không bật refresh | Test pool topology handling, evict stale connections |
| Chỉ có 1/3 Sentinel reachable | Discovery có thể được nhưng failover majority không đủ | Kiểm tra `SENTINEL ckquorum` và network peers |
| Có quorum nhưng không chọn được primary mới | Không có replica đủ điều kiện, replica lag/priority/network | `SENTINEL replicas`, replica INFO, Sentinel logs |
| Java callback nhận +switch-master nhưng write vẫn lỗi | Data node chưa ready, DNS/TLS/ACL sai | Kiểm tra cả control plane và data plane |
| Redis primary endpoint TLS fail | Certificate không hợp hostname mới | CA/SNI/hostname verification trên mọi node candidate |
| `NOAUTH` trên cổng 26379 | Thiếu Sentinel credentials | Cấu hình auth Sentinel riêng |
| `NOAUTH` trên cổng 6379 | Thiếu Redis data credentials | Cấu hình auth data plane riêng |
| Retry làm tăng counter hai lần | Command đã chạy trước timeout | Idempotency key, không auto-replay non-idempotent |
| Read thấy value cũ sau failover | Replica được promote chưa nhận write mới nhất | RPO/reconcile/source of truth |
| Ứng dụng đọc primary nhưng dữ liệu vẫn trễ | Write trước đó bị mất qua failover | Không nhầm role correctness với durability |
| Client dùng Cluster connection cho Sentinel | Nhầm hai loại topology | Dùng Sentinel-aware client cho Sentinel deployment |
| Sentinel peers không thấy nhau | ACL/network/announce-port sai | `SENTINEL sentinels`, config/address peer |
| Lệnh SENTINEL chạy trên 6379 báo lỗi | Đang kết nối data server, không phải Sentinel | Gửi tới đúng cổng 26379 hoặc configured Sentinel port |
| Một Sentinel restart mất thông tin | Config không writable/volume không persist | File Sentinel config, storage/permissions, peer discovery |

### 18.1. Runbook tối thiểu khi ứng dụng mất khả năng ghi

1. **Xác định phạm vi:** một instance Java hay cả cụm; timestamp sự cố; có failover đang diễn ra không.
2. **Hỏi Sentinel:** truy vấn `get-master-addr-by-name` trên hơn một endpoint; đối chiếu tên nhóm.
3. **Kiểm tra role:** từ nơi Java chạy, kết nối tới endpoint được chỉ định, xác nhận `ROLE`/`INFO replication`.
4. **Kiểm tra kết nối:** DNS, TLS, ACL, routing và firewall tới tất cả primary candidates.
5. **Kiểm tra client:** connection factory/pool có refresh topology, evict stale sockets và retry giới hạn không.
6. **Phân loại lệnh:** GET/SET idempotent theo policy khác với INCR/XADD hoặc side effect business.
7. **Theo dõi khôi phục:** có write thành công ở primary mới; không chỉ thấy PING.
8. **Đối soát:** xem những write có nguy cơ bị mất/lặp trong cửa sổ failover; ghi nhận kết quả theo source of truth.

Không dùng `SENTINEL FAILOVER` hoặc `REPLICAOF NO ONE` như bước đầu tiên của runbook. Đây là **thao tác thay đổi topology**, có thể tạo thêm primary và làm dữ liệu phân kỳ khi điều kiện lỗi chưa được hiểu rõ.

## 19. Quan sát độ trễ khám phá và thời gian khôi phục thực tế

Một hệ có Sentinel có thể mất hàng giây hoặc lâu hơn từ khi primary hỏng đến lúc ứng dụng gửi được lệnh ghi lên primary mới. Không nên đánh giá HA bằng con số `down-after-milliseconds` đơn lẻ.

### 19.1. Các mốc cần đo

```text
t0  Primary A bắt đầu không thể phục vụ write
t1  Sentinel nghi ngờ A down (+sdown)
t2  Sentinel xác nhận objective down (+odown)
t3  Replica B được promote
t4  Sentinel thông báo +switch-master
t5  Java client nhận biết topology đã đổi
t6  Java kết nối và ghi thành công trên primary B
```

Có thể xác định:

\[
\text{SentinelFailoverTime}=t_4-t_0
\]

\[
\text{ClientRecoveryTime}=t_6-t_0
\]

\[
\text{PostSwitchClientDelay}=t_6-t_4
\]

Đây là các metric **được đo bằng timestamp từ telemetry**, không phải con số Sentinel mặc định cung cấp. Cần đồng bộ đồng hồ/clock sources khi lấy thời gian từ nhiều host, và phân biệt thời gian kiểm thử với sự cố production.

### 19.2. Vì sao client recovery lâu hơn Sentinel switch?

- Java connection pool vẫn giữ endpoint A.
- TLS handshake/new connection tốn thời gian.
- Sentinel bootstrap đầu tiên đang chết; client thử endpoint thứ hai.
- Backoff/circuit breaker chặn các request mới.
- Endpoint B được Sentinel công bố nhưng firewall chưa cho phép.
- Application chỉ refresh topology định kỳ, không theo dõi event/lỗi.
- Retry queue tăng đột biến khi có nhiều request đồng thời.

Vì thế dashboard chỉ hiển thị “Sentinel failover hoàn tất trong 10 giây” chưa phản ánh downtime của ứng dụng. Cần đo **đến request ghi thành công đầu tiên** và thời điểm tỉ lệ lỗi thực sự phục hồi.

### 19.3. Metric gợi ý cho ứng dụng Java

```text
redis_sentinel_discovery_attempts_total{result="success|error"}
redis_sentinel_discovery_duration_seconds
redis_sentinel_primary_changes_total{master_name="mymaster"}
redis_data_connect_failures_total{reason="timeout|tls|auth|read_only"}
redis_write_retry_total{operation_class="idempotent|non_idempotent"}
redis_write_unknown_outcome_total
redis_sentinel_unreachable_endpoints
redis_primary_endpoint_changes_total
redis_data_write_success_after_failover_seconds
```

*Đây là tên metric đề xuất cho ứng dụng, không phải series Redis tự cung cấp.* Không gắn địa chỉ chứa credential, user ID, request ID vào label Prometheus không giới hạn để tránh lộ thông tin và nổ cardinality.

### 19.4. Metric ở Redis/Sentinel

Trên Sentinel:

```bash
redis-cli -p 26379 SENTINEL master mymaster
redis-cli -p 26379 SENTINEL replicas mymaster
redis-cli -p 26379 SENTINEL sentinels mymaster
redis-cli -p 26379 SENTINEL ckquorum mymaster
```

Trên primary/replicas:

```bash
redis-cli -p 16379 INFO replication
redis-cli -p 16380 INFO replication
redis-cli -p 16381 INFO replication
```

Theo dõi role, master link status, replication offsets, replica lag, backlog, trạng thái sdown/odown và số lần failover. Không lấy mọi field `INFO` từ server 16379 sau failover rồi giả định đó vẫn là primary; **cổng 16379 ban đầu có thể offline hoặc đã trở thành replica**.

## 20. Thiết kế retry, idempotency và fallback hợp lệ

Discovery tốt không cứu được một business operation có retry sai. Xét hai ví dụ:

### 20.1. GET: thường có thể retry sau khi tìm lại primary

```java
// Pseudocode: không phải Lettuce/Jedis built-in function.
String getFreshWithRetry(String key) {
    for (int attempt = 1; attempt <= 3; attempt++) {
        try {
            return redisPrimary.get(key);
        } catch (TransientRedisFailure ex) {
            sentinelClient.refreshPrimary();
            backoffWithJitter(attempt);
        }
    }
    throw new ServiceUnavailableException();
}
```

Các tên `TransientRedisFailure`, `sentinelClient`, `backoffWithJitter` là khái niệm do dự án định nghĩa, không phải API có sẵn. Với read, retry vẫn phải có **deadline và consistency policy**; nếu dữ liệu có thể đến từ replica chưa theo kịp hoặc primary mới mất một số write cũ, kết quả sau retry có thể khác dự kiến.

### 20.2. INCR: không được retry vì timeout mù

```text
T1: Java gửi INCR lessons:42:views đến A
T2: A tăng counter 100 -> 101
T3: Reply mất, Java timeout
T4: Failover B
T5: Java retry INCR -> có thể thành 102
```

Nếu view count chỉ thống kê gần đúng, có thể chấp nhận sai số lặp, nhưng phải tuyên bố như một thuộc tính nghiệp vụ. Nếu đây là số lượt tính phí hoặc quota, không thể chấp nhận retry mù: dùng **idempotency key + nguồn exact/durable**.

### 20.3. SET có idempotent hay không?

```text
SET cache:42 "v7"
```

Lặp lại có thể cho cùng value nếu không có write khác. Nhưng:

```text
SET cache:42 "v7" EX 60
```

Retry có thể **gia hạn TTL**, và nếu giữa hai lần đã có writer khác cập nhật `v8`, retry `v7` có thể ghi đè trạng thái mới. Một thao tác chỉ được xem là idempotent khi xét đúng **value/version/TTL/concurrent writers**.

Để kiểm soát version, có thể dùng command điều kiện hoặc script kiểm tra expected version rồi ghi nguyên tử. Đó là domain logic, không phải chức năng mà Sentinel thực hiện.

### 20.4. Fallback không phải chọn Redis bất kỳ

Các anti-pattern:

```text
Sentinel không reachable -> chọn replica gần nhất và SET        // SAI
READONLY                  -> gửi write tới node khác random      // SAI
Timeout trên INCR          -> retry cho đến khi được               // SAI
Không có primary           -> vẫn trả "giao dịch thành công"       // SAI
```

Hướng xử lý:

- Nếu Redis là cache: có thể đọc DB/fallback stale có kiểm soát, cập nhật cache sau.
- Nếu Redis bắt buộc cho write: fail fast/503 hoặc queue có giới hạn theo SLA.
- Nếu dữ liệu tiền/tồn kho: dùng transaction ledger có thẩm quyền, không đổi sang replica ghi local.
- Nếu client mất toàn bộ Sentinel: tìm các endpoint bootstrap khác, backoff, báo degraded; không tự promote Redis.

### 20.5. Stop-the-world retry storm

Sau failover, hàng trăm API instances có thể đồng thời thử reconnect tới Sentinel, connect B, retry cùng request. Điều này gây:

- connection spike trên Sentinel;
- Redis B bị quá tải khi vừa promote;
- thêm timeout khiến client retry lần nữa;
- nguy cơ lặp side effect.

Biện pháp: exponential backoff + jitter, giới hạn retries, circuit breaker, connection rate limit, ưu tiên GET cache có fallback và không replay non-idempotent operations vô điều kiện.

## 21. Bài thực hành có đáp án định hướng

Thực hành trên **môi trường Redis lab tự tạo ở phần 13**, không tác động đến Redis đang sử dụng. Những thao tác đổi vai trò chỉ làm với process lab mà người học sở hữu; không dùng lệnh quản trị can thiệp lên Redis production.

### Bài 1 — Tìm primary qua Sentinel

```bash
redis-cli -p 26379 SENTINEL get-master-addr-by-name mymaster
```

**Yêu cầu:** giải thích hai phần tử trả về; đây là địa chỉ của Sentinel hay data node?

**Đáp án:** host/port của Redis primary hiện được Sentinel báo cho nhóm `mymaster`; lệnh gửi tới Sentinel nhưng phản hồi dùng để kết nối **Redis data node**.

### Bài 2 — Phân biệt hai cổng 26379 và 16379

```text
redis-cli -p 26379 SENTINEL get-master-addr-by-name mymaster
redis-cli -p 16379 SET lab:sentinel:exercise two
```

**Yêu cầu:** tại sao không nên gửi SET tới cổng 26379? Tại sao gọi SENTINEL qua 16379 có thể lỗi?

**Đáp án:** Sentinel là control plane, primary Redis là data plane. Hai endpoint có những command/ACL khác nhau.

### Bài 3 — Tên logic vẫn giữ nguyên sau failover

```text
T0: mymaster = Redis A (16379)
T1: Redis A down, Sentinel promote Redis B (16380)
T2: mymaster = Redis B (16380)
```

**Yêu cầu:** Java phải đổi `masterName` không?

**Đáp án:** không. Giữ `mymaster`, refresh endpoint và data connection theo topology mới. Đó là giá trị của logical master name.

### Bài 4 — Ba Sentinel nhưng Java chỉ cấu hình một

S1 bị mất mạng, S2 và S3 còn hoạt động; Java chỉ có địa chỉ S1.

**Yêu cầu:** Redis và Sentinel có thể vẫn failover không? Java có discovery được không?

**Đáp án:** Sentinel quorum/majority có thể vẫn đủ để failover, nhưng Java chỉ biết S1 sẽ không tìm được primary nếu S1 unreachable. Cấu hình nhiều bootstrap endpoints.

### Bài 5 — Quorum khác yêu cầu của client

Có ba Sentinel với quorum=2. Chỉ S1 reachable từ Java, và S1 cũng không liên lạc được S2/S3.

**Yêu cầu:** S1 có trả một endpoint không? S1 có quyền tự chọn primary mới không?

**Đáp án:** S1 có thể vẫn trả một topology view (có thể stale), nhưng thiếu quorum/majority không cho phép failover bình thường. Discovery reachability khác failover authority.

### Bài 6 — Kiểm tra đồng thuận địa chỉ

```bash
redis-cli -p 26379 SENTINEL get-master-addr-by-name mymaster
redis-cli -p 26380 SENTINEL get-master-addr-by-name mymaster
redis-cli -p 26381 SENTINEL get-master-addr-by-name mymaster
```

**Yêu cầu:** nếu các Sentinel trả endpoint khác nhau trong vài giây sau failover, điều đó có bắt buộc là bug không?

**Đáp án:** có thể là cửa sổ hội tụ; nếu kéo dài, kiểm tra network, epoch, role, masterName và các Sentinel stale; không tự bầu primary theo majority ở tầng Java.

### Bài 7 — READONLY sau failover

Java giữ connection tới Redis A; A đã trở thành replica và lệnh SET trả READONLY.

**Yêu cầu:** lỗi nằm ở data key hay topology client?

**Đáp án:** chủ yếu là kết nối ghi đang trỏ sai vai trò. Client cần refresh primary qua Sentinel, tạo connection mới và xem xét lệnh đã thất bại hay có trạng thái unknown trước khi retry.

### Bài 8 — Timeout sau INCR

Redis đã tăng counter 5 → 6 nhưng reply bị mất.

**Yêu cầu:** Java có thể tự retry INCR sau khi kết nối tới primary mới không?

**Đáp án:** không retry vô điều kiện; có thể tăng lần nữa hoặc trạng thái write cũ đã mất qua failover. Cần idempotency/reconciliation theo business contract.

### Bài 9 — So sánh PING, ROLE và discovery

Giả sử trên A:

```text
PING -> PONG
ROLE -> slave
```

trong khi Sentinel báo primary là B.

**Yêu cầu:** lệnh GET/SET nên đi đâu?

**Đáp án:** write tới B qua Sentinel-aware client; GET có thể chọn B để lấy dữ liệu mới hoặc replica nếu chấp nhận stale. PING không xác minh role.

### Bài 10 — Theo dõi +switch-master

```bash
redis-cli -p 26379 SUBSCRIBE +switch-master
```

**Yêu cầu:** nếu listener Java mất kết nối đúng lúc failover, có thể dùng sự kiện này để replay primary change không?

**Đáp án:** không. Sentinel Pub/Sub event không có durable history; phải refresh topology theo connection failure/READONLY hoặc polling, không phụ thuộc chỉ vào Pub/Sub.

### Bài 11 — Java Lettuce chọn đúng logical master

Một lập trình viên viết:

```java
RedisClient.create("redis://127.0.0.1:16379");
```

**Yêu cầu:** thay bằng `RedisURI.Builder.sentinel(...)` với master name `mymaster` và các Sentinel 26379, 26380, 26381. Giải thích tại sao hardcoded data host không đạt yêu cầu failover.

**Đáp án:** cấu hình builder như phần 10.1, gọi `connect()` theo URI Sentinel-aware; ứng dụng cần test rediscovery và reconnect khi A được thay bằng B. Hardcoded host không cập nhật khi primary đổi.

### Bài 12 — Jedis connection pool sau failover

Giả sử một `JedisSentinelPool` đã trả tài nguyên trỏ A cũ đúng lúc failover.

**Yêu cầu:** có thể giữ resource đó vĩnh viễn và dùng tiếp để SET không? Pool có giúp bảo đảm mọi request không lỗi không?

**Đáp án:** không. Client/pool cần phát hiện topology mới và tạo connection tới B, nhưng in-flight commands vẫn có thể fail. Đóng resource đúng lifecycle, cấu hình timeout và retry theo semantics lệnh.

### Bài 13 — Sentinel trả địa chỉ Docker localhost

Redis ở container B, Java ở container A. Sentinel trả:

```text
["127.0.0.1", "6379"]
```

**Yêu cầu:** địa chỉ trên trỏ về đâu từ Java A? Sửa thiết kế thế nào?

**Đáp án:** trỏ về A, không phải B. Dùng hostname/service/IP và announced addresses reachable, kiểm tra routing/ACL/TLS từ network namespace của Java.

### Bài 14 — Sentinel và data node có hai bộ credentials

Client connect Sentinel thành công nhưng connect primary báo `NOAUTH`.

**Yêu cầu:** phải kiểm tra nơi nào?

**Đáp án:** data connection dùng credentials/ACL của Redis primary. Sentinel credentials dùng cho control-plane không mặc nhiên có quyền data-plane. Tránh lưu secret trong source/log.

### Bài 15 — Vì sao có Sentinel nhưng app vẫn outage?

Sentinel mất 8 giây để promote B; Java pool cần thêm 22 giây để phát hiện socket A cũ và refresh.

**Yêu cầu:** tính thời gian từ khi primary A ngừng đến khi app gửi được write thành công (giả sử không có bước khác).

**Đáp án:** khoảng 30 giây. Sentinel failover time 8 giây không đồng nghĩa client recovery time 8 giây; phải đo cả client connection/pool.

### Bài 16 — Độ trễ replication và mất write

Java gửi `INCR views:42` tới A, nhận OK. A chết ngay khi B còn chưa nhận được write. Sentinel promote B.

**Yêu cầu:** B có chắc mang giá trị mới không?

**Đáp án:** không; Redis replication mặc định bất đồng bộ. Sentinel không chứng minh RPO=0 hoặc viết lại các thay đổi bị mất. Cần persistence, replication policy, source log/idempotency tùy yêu cầu.

### Bài 17 — Thử nghiệm nhiều Sentinel trong một VM

Lab chạy ba process Sentinel trên cùng laptop.

**Yêu cầu:** đây có phải HA chịu được laptop hỏng không? Quorum=2 có giải quyết lỗi mất cả máy không?

**Đáp án:** không. Quorum và majority không khắc phục việc cả ba Sentinel nằm chung một failure domain. Production cần phân bố các Sentinel trên các máy/vùng lỗi độc lập.

### Bài 18 — Chẩn đoán chọn nhầm Redis Cluster

Hệ dữ liệu đang có 4 primary theo hash slots, Java dùng Sentinel master name `mymaster` để định tuyến mọi lệnh.

**Yêu cầu:** sai ở đâu?

**Đáp án:** đang nhầm một nhóm primary–replica do Sentinel quản lý với Redis Cluster. Phải dùng cluster-aware client hiểu slot map, `MOVED` và `ASK`, không gửi mọi key qua một primary discovery endpoint.

### Bài 19 — Tự đánh giá health

Một health probe chỉ chạy `redis-cli -p 26379 PING` và trả 200.

**Yêu cầu:** nêu ít nhất ba trường hợp ứng dụng vẫn không ghi Redis được dù Sentinel trả PONG.

**Đáp án:** primary chưa được failover xong, primary endpoint unreachable từ Java, Redis ACL/TLS sai, connection pool giữ socket read-only cũ hoặc toàn hệ không đủ replicas/majority. Health phải đánh giá cả discovery lẫn data write path.

### Bài 20 — Lập runbook phục hồi có thể kiểm chứng

**Bài tổng hợp:** thiết kế test có ba Sentinel, hai replicas và một Java client. Cho A mất kết nối trong lúc client đang chạy 500 GET/s và một nhóm write có request ID.

**Yêu cầu:**

1. Ghi lại T0 primary loss, T1 Sentinel `+sdown`, T2 `+odown`, T3 `+switch-master`, T4 Java write success.
2. Kiểm tra `SENTINEL get-master-addr-by-name` tại cả ba Sentinel trước/sau.
3. Xác nhận `ROLE` trên endpoint mới.
4. Ghi số timeout, READONLY, reconnect, pool eviction và 503.
5. Đối soát những request write có kết quả không rõ, không auto-retry vô điều kiện.
6. Viết báo cáo client recovery time, RPO quan sát, những lệnh bị retry và cách khôi phục.

**Đáp án định hướng:** thành công không chỉ là B trở thành primary, mà là **client phát hiện đúng endpoint mới, ghi thành công theo policy, không tạo duplicate side effects và biết rõ giới hạn durability**.

## 22. Bộ câu hỏi tự kiểm tra

1. Tại sao Java client không nên cố định IP của primary Redis trong hệ dùng Sentinel?
2. Sentinel thuộc control plane hay data plane?
3. Lệnh `SENTINEL get-master-addr-by-name` chạy ở cổng Redis primary hay Sentinel?
4. Phản hồi của `get-master-addr-by-name` gồm những trường nào?
5. `mymaster` là DNS hostname, Redis key hay tên nhóm logic?
6. Tên logic có thay đổi sau failover không?
7. Một Sentinel có thể theo dõi nhiều primary groups không?
8. Ba Sentinel bootstrap có nghĩa tồn tại ba Redis primaries cho cùng nhóm không?
9. Vì sao một ứng dụng chỉ khai báo một Sentinel vẫn có single point of failure?
10. Sự khác biệt giữa **một Sentinel trả lời được** và **đủ quorum/majority để failover** là gì?
11. Vai trò của tham số quorum ở `sentinel monitor mymaster host port 2` là gì?
12. Quorum=2 có tự bảo đảm mọi dữ liệu đã replicate tới 2 replicas không?
13. Lệnh nào xem các replicas mà Sentinel biết cho một master group?
14. Lệnh nào xem các Sentinel peers đã được khám phá?
15. `SENTINEL ckquorum` giúp chẩn đoán điều gì?
16. Vì sao kết quả discovery có thể khác nhau giữa các Sentinel ngay sau failover?
17. Vì sao `PING PONG` từ data node không chứng minh nó vẫn là primary?
18. Địa chỉ primary vừa trả về có thể hết hạn chỉ sau vài mili-giây không?
19. Java client phải làm gì khi data node trả `READONLY`?
20. `+sdown` khác `+odown` và `+switch-master` ở điểm nào?
21. Client có nên tự promote replica khi thấy `+sdown` không?
22. Redis Pub/Sub event `+switch-master` có lịch sử để replay sau reconnect không?
23. Tại sao client cần refresh khi socket lỗi ngay cả khi không nhận sự kiện Sentinel?
24. Vì sao dùng cùng một ACL password cho Sentinel và data plane có thể không đúng?
25. Khác biệt giữa client authentication tới Sentinel và `sentinel auth-user/auth-pass` do Sentinel dùng là gì?
26. Nếu Sentinel trả `127.0.0.1` trong Docker, vấn đề có thể là gì?
27. TLS certificate của primary B có cần hợp lệ sau failover không?
28. Vì sao cấu hình Kubernetes Service cân bằng cả primary lẫn replicas có thể làm app ghi nhầm?
29. Vì sao Spring RedisTemplate không có nghĩa auto failover nếu connection factory vẫn là standalone?
30. Khi Java timeout sau INCR, có an toàn nếu retry vô điều kiện không?
31. Lệnh GET sau reconnect có thể trả giá trị cũ hoặc mất một write từng được primary A ACK không?
32. Sentinel có tự thực hiện idempotency, dedup hoặc transaction cho Java client không?
33. Khi nào có thể dùng database fallback trong sự cố Redis?
34. Redis Sentinel có dùng để định tuyến hash slots của Redis Cluster không?
35. Vì sao ba Sentinel trên cùng VM không là ba failure domains?
36. Bên cạnh thời gian Sentinel failover, còn cần đo thời gian nào của ứng dụng?
37. `WAIT 1 1000` có chứng minh replica được chọn làm primary mới chắc chắn có write đó không?
38. Khi Sentinel có thể tìm primary nhưng data write path chưa hoạt động, readiness nên phản ánh gì?
39. Tại sao không nên dùng lệnh `SENTINEL FAILOVER` như bước chẩn đoán đầu tiên trên production?
40. Điều kiện nào đủ để khẳng định Java client đã phục hồi từ failover trong integration test?

## 23. Checklist triển khai Sentinel-aware client

| Hạng mục | Câu hỏi kiểm tra |
|---|---|
| **Master name** | Có đúng tên nhóm trong `sentinel monitor` của mọi Sentinel? |
| **Bootstrap** | Có nhiều Sentinel endpoints độc lập, không chỉ một? |
| **Quorum** | Sentinel cluster còn đủ quorum và majority khi mất một node? |
| **Failure domains** | Sentinel processes có phân bố máy/vùng lỗi thật không? |
| **Discovery** | Có dùng `get-master-addr-by-name` / Sentinel-aware library? |
| **Data connection** | GET/SET gửi tới Redis node, không phải Sentinel port? |
| **Refresh** | Nhận biết READONLY, timeout, disconnect, +switch-master? |
| **Pool** | Connection cũ bị đóng/evict; connection mới dùng primary đúng? |
| **Retry** | Phân loại read, idempotent write và non-idempotent write? |
| **Thời gian** | Timeout/backoff/jitter/circuit breaker có SLO? |
| **Consistency** | Read-your-writes/replica stale được định nghĩa? |
| **Durability** | RPO/RTO, persistence, replication, backup được kiểm thử? |
| **Endpoint** | DNS/NAT/announce address reachable từ app sau failover? |
| **TLS** | CA/hostname/cert hợp lệ trên mọi primary candidate? |
| **ACL** | Sentinel và Redis data credentials/permissions rõ ràng? |
| **Security** | Không hardcode credentials; hạn chế quyền quản trị Sentinel? |
| **Framework** | Spring/Lettuce/Jedis đúng chế độ Sentinel và dependency version? |
| **Lab** | Có test failover đang chạy thật, không chỉ PING/GET ổn định? |
| **Metrics** | Đo client recovery, timeout, READONLY, stale connection và unknown write outcome? |
| **Reconcile** | Có đối soát giao dịch/side effect bị mất hoặc lặp khi failover? |

### 23.1. Checklist chấp nhận bài kiểm thử trước production

```text
[ ] Mỗi Sentinel trả cùng master name khi ổn định
[ ] Hỏi được master endpoint từ ít nhất hai Sentinel
[ ] Data endpoint mới reachable từ tất cả Java service instances
[ ] App phân biệt Sentinel auth và Redis data auth
[ ] App không gửi write đến replica sau khi topology đã hội tụ
[ ] Pool bỏ connection cũ sau failover
[ ] Retry có deadline, backoff và không replay non-idempotent vô hạn
[ ] Có kết quả kiểm thử mất reply sau write
[ ] Có metrics/client recovery time và alert
[ ] Có phương án reconcile và backup nếu một write bị mất
```

## 24. Tổng kết

| Câu hỏi | Nguyên tắc |
|---|---|
| Tìm primary như thế nào? | Hỏi Sentinel với `SENTINEL get-master-addr-by-name mymaster` |
| Địa chỉ nào là ổn định? | **Logical master name**, không nhất thiết host/port primary |
| Phải khai báo bao nhiêu Sentinel? | Nhiều bootstrap endpoints, bố trí failure domains độc lập |
| Chỉ cần một Sentinel trả lời là có HA đầy đủ? | Không, failover còn cần quorum/majority |
| Lệnh GET/SET gửi tới đâu? | Redis data node được khám phá, không tới Sentinel |
| Primary đổi trong lúc request thì sao? | Timeout/READONLY có thể xảy ra; refresh/reconnect/retry có policy |
| Có cần nghe +switch-master? | Hữu ích nhưng không bắt buộc khi client có cơ chế refresh; event không durable |
| Java nên dùng gì? | Lettuce/Jedis/Spring Data Redis ở chế độ **Sentinel-aware** |
| Có thể gửi INCR lại sau timeout không? | Không retry mù; cần idempotency |
| Sentinel có bảo đảm không mất write? | Không; Redis replication thường bất đồng bộ |
| Redis Cluster cũng dùng master name này? | Không, Cluster cần slot-aware client |
| Health check đúng là gì? | Kiểm tra discovery, data connection/role, write path và trạng thái nghiệp vụ |
| Có phải Sentinel là backup? | Không, vẫn cần persistence/backup/restore |

**Thông điệp cốt lõi:** Khi Redis Sentinel quản lý failover, ứng dụng không nên coi IP của primary là hằng số. Hãy cấu hình **logical master name và nhiều Sentinel bootstrap endpoints**, để một **Sentinel-aware client** tìm primary, quản lý kết nối dữ liệu, phát hiện topology change, thoát stale connections và phục hồi sau failover. Tuy nhiên, **khám phá đúng primary không đồng nghĩa mọi write đều bền vững hay retry an toàn**; cần kiểm soát lỗi không rõ kết quả, idempotency, replica lag và đối soát theo yêu cầu nghiệp vụ.

### Tài liệu Redis chính thức và tài liệu client

- [Redis Sentinel](https://redis.io/docs/latest/operate/oss_and_stack/management/sentinel/) — cơ chế giám sát, quorum, failover, discovery và ứng dụng client.
- [Redis replication](https://redis.io/docs/latest/operate/oss_and_stack/management/replication/) — dữ liệu primary–replica và giới hạn bất đồng bộ.
- [SENTINEL GET-MASTER-ADDR-BY-NAME](https://redis.io/docs/latest/commands/sentinel-get-master-addr-by-name/) — tìm host/port primary theo tên logic.
- [SENTINEL MASTER](https://redis.io/docs/latest/commands/sentinel-master/) và [SENTINEL MASTERS](https://redis.io/docs/latest/commands/sentinel-masters/) — thông tin groups.
- [SENTINEL REPLICAS](https://redis.io/docs/latest/commands/sentinel-replicas/) và [SENTINEL SENTINELS](https://redis.io/docs/latest/commands/sentinel-sentinels/) — topology peers.
- [SENTINEL CKQUORUM](https://redis.io/docs/latest/commands/sentinel-ckquorum/) — kiểm tra quorum/majority.
- [ROLE](https://redis.io/docs/latest/commands/role/) và [INFO](https://redis.io/docs/latest/commands/info/) — kiểm tra role data node.
- [WAIT](https://redis.io/docs/latest/commands/wait/) — chờ xác nhận replication, không thay durability.
- [Lettuce Redis client](https://redis.io/docs/latest/develop/clients/lettuce/) — client Java và kết nối.
- [Jedis Redis client](https://redis.io/docs/latest/develop/clients/jedis/) — client Java và pool.
- [Redis Pub/Sub](https://redis.io/docs/latest/develop/pubsub/) — ngữ nghĩa event `+switch-master` qua subscription không bền vững.
