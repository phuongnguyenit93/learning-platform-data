# Giám sát primary, replica và các Sentinel khác trong Redis

Một dịch vụ Java dùng Redis có thể hoạt động tốt với một primary, nhưng điều gì xảy ra nếu primary ngừng phản hồi giữa lúc hàng nghìn học viên đang đăng nhập hoặc truy cập bài học? Chỉ đặt thêm một replica chưa đủ: ứng dụng còn cần biết **primary nào đang hợp lệ**, replica có còn theo kịp không, và khi nào nên phối hợp chuyển vai trò. **Redis Sentinel** cung cấp cơ chế **giám sát, thông báo, khám phá cấu hình và điều phối failover** cho mô hình Redis primary–replica không sử dụng Redis Cluster.

Bài học tập trung vào một nhiệm vụ cụ thể: **Sentinel giám sát primary, replica và những Sentinel ngang hàng như thế nào?** Chúng ta sẽ phân biệt tín hiệu mạng với tình trạng dữ liệu, giải thích `SDOWN`/`ODOWN`, quorum, đa số phiếu, khám phá replica và Sentinel khác qua Redis, đọc các lệnh `SENTINEL MASTER`, `SENTINEL REPLICAS`, `SENTINEL SENTINELS`, `SENTINEL CKQUORUM` và `INFO sentinel`, sau đó thực hành trên năm container Redis độc lập.

Nội dung thuộc chương **Sentinel** của mô-đun `DATABASE_ENGINE_KEY_VALUE_REDIS`, liên hệ với replication, cache, Java client, mạng và chẩn đoán hiệu năng. Sau bài, bạn cần biết một Sentinel đang **theo dõi ai**, **vì sao nó nghi primary đã chết**, **các Sentinel khác có đồng ý hay không**, **replica có phù hợp để đọc hay làm ứng viên failover không**, và **phải quan sát gì khi môi trường thay đổi**.

**Nguyên tắc quan trọng:** Sentinel giám sát và điều phối **tính sẵn sàng**, không tự biến Redis replication bất đồng bộ thành giao dịch đồng bộ hoặc cam kết không mất dữ liệu.

## 1. Topology: Sentinel không phải primary hay replica

Hình dung một triển khai Redis:

```mermaid
flowchart TD
    J["Java application"] -->|"Hỏi primary hiện tại"| S1["Sentinel S1 :26379"]
    J -->|"SET / INCR / GET"| P["Redis primary :6379"]
    P -->|"Replication stream"| R1["Replica R1 :6379"]
    P -->|"Replication stream"| R2["Replica R2 :6379"]
    S1 -.->|"PING / INFO"| P
    S1 -.->|"PING / INFO"| R1
    S1 -.->|"PING / INFO"| R2
    S1 <-.->|"HELLO / kiểm tra đồng thuận"| S2["Sentinel S2 :26379"]
    S1 <-.->|"HELLO / kiểm tra đồng thuận"| S3["Sentinel S3 :26379"]
```

| Thành phần | Vai trò | Cổng phổ biến |
| --- | --- | --- |
| Redis primary | Nhận và thực thi lệnh ghi; gửi replication stream | `6379` |
| Redis replica | Nhận stream từ primary, thường phục vụ đọc | `6379` |
| Redis Sentinel | Giám sát các node Redis, trao đổi trạng thái, quyết định/điều phối failover, cung cấp khám phá primary | `26379` |
| Java client | Gửi lệnh dữ liệu đến Redis; hỏi Sentinel để tìm primary khi cần | Tùy connection |

**Sentinel là một tiến trình Redis ở chế độ Sentinel**, không phải một replica có tên đặc biệt. Bạn không lưu các key nghiệp vụ bằng `SET` trên cổng Sentinel rồi mong chúng được nhân bản sang primary; truy vấn dữ liệu phải gửi tới Redis data node.

Một Sentinel có thể giám sát **nhiều tên nhóm primary** khác nhau. Mỗi nhóm được định danh bằng một tên logic như `learning-primary`; từ đó Sentinel tìm hiểu những replica và Sentinel khác liên quan tới nhóm đó.

## 2. Sentinel giải quyết vấn đề gì và không giải quyết điều gì?

Bốn năng lực được dùng thường xuyên:

1. **Monitoring:** định kỳ kiểm tra primary, replica và các Sentinel ngang hàng có liên lạc được không.
2. **Notification:** phát sự kiện khi vai trò, khả năng liên lạc hay tình trạng đồng thuận thay đổi.
3. **Automatic failover:** khi đủ điều kiện, các Sentinel phối hợp chọn replica làm primary mới.
4. **Configuration provider:** client có thể hỏi địa chỉ primary đang được Sentinel công nhận.

Những điều **Sentinel không tự đảm bảo**:

- Redis replication mặc định vẫn **bất đồng bộ**; primary có thể xác nhận ghi trước khi replica nhận.
- Sentinel **không** là bộ cân bằng tải proxy tự động chuyển mọi TCP connection đang mở sang primary mới.
- Sentinel **không** tạo backup, không ngăn người vận hành xóa nhầm key và không thay AOF/RDB.
- Sentinel **không** giải quyết transaction liên Redis–PostgreSQL, exactly-once hoặc idempotency.
- Một kết quả kiểm tra mạng `PING` tốt **không chứng minh dữ liệu replica đã bắt kịp offset**.
- Chạy ba Sentinel **trên cùng một máy vật lý** không tạo khả năng chịu lỗi mất cả máy đó.

Đối với Redis Cluster, topology/điều phối failover khác với Sentinel. Không triển khai cả hai chỉ vì muốn “nhiều lớp bảo vệ” khi chưa hiểu vai trò và hỗ trợ của hệ thống.

## 3. Khai báo primary cần giám sát và quorum

Trong file cấu hình Sentinel, khai báo phổ biến:

```conf
port 26379
sentinel monitor learning-primary 10.0.0.10 6379 2
sentinel down-after-milliseconds learning-primary 10000
sentinel failover-timeout learning-primary 60000
sentinel parallel-syncs learning-primary 1
```

Đây là ví dụ **giá trị minh họa**: IP `10.0.0.10` phải thay bằng địa chỉ primary thực, cấu hình cổng/quyền/độ tin cậy mạng phù hợp. Tên `learning-primary` là **tên nhóm primary** được client dùng để discovery, không bắt buộc khớp hostname Docker hay tên DNS.

Cú pháp:

```text
sentinel monitor <master-name> <primary-ip-or-hostname> <port> <quorum>
```

Ý nghĩa từng tham số:

| Tham số | Ý nghĩa | Lỗi thường gặp |
| --- | --- | --- |
| `learning-primary` | Tên logic của nhóm Redis được giám sát | Java hỏi nhầm tên nên không tìm thấy primary |
| Địa chỉ/port | Điểm bắt đầu để Sentinel biết primary | DNS/NAT sai, Sentinel không kết nối được |
| `quorum 2` | Cần số Sentinel nhất định cùng đánh giá primary đã down để chuyển sang trạng thái khách quan | Nghĩ rằng quorum là số replica |
| `down-after-milliseconds 10000` | Ngưỡng primary/node bị xem là không đáp ứng phù hợp | Đặt quá thấp dẫn đến nhận định nhầm khi mạng chậm |
| `failover-timeout 60000` | Tham số thời gian liên quan các giai đoạn/thử lại failover | Hiểu sai thành thời gian chắc chắn hoàn tất failover |
| `parallel-syncs 1` | Số replica được cho phép đồng bộ lại song song với primary mới trong một pha failover | Hiểu thành số kết nối client tới replica |

**File cấu hình Sentinel phải có thể được chính Sentinel ghi lại.** Sentinel cập nhật thông tin về replica, peer, epoch và primary mới vào file cấu hình trong quá trình hoạt động. Một file config read-only có thể khiến Sentinel không hoạt động đúng hoặc không lưu được trạng thái sau thay đổi topology.

### Tối thiểu bao nhiêu Sentinel?

Trong sản xuất, cấu hình phổ biến là **ít nhất ba Sentinel trên ba miền lỗi độc lập**, ví dụ ba máy/zone khác nhau, với quorum 2. Ba process Sentinel trên một host chỉ phục vụ lab, **không phải HA production**.

Đừng đặt quorum bằng số replica: **quorum là số Sentinel cùng xác nhận trạng thái down của primary**, không phải số bản sao dữ liệu Redis.

## 4. Sentinel thu thập thông tin bằng PING, INFO và HELLO

Sentinel không chỉ quan sát một lần lúc startup. Nó liên tục thăm dò các node và trao đổi thông tin.

| Cơ chế | Đối tượng | Thông tin chính | Nhịp thông thường |
| --- | --- | --- | --- |
| `PING` | Primary, replica, Sentinel khác | Node có phản hồi hợp lệ không; phát hiện kết nối không ổn định | Khoảng mỗi giây |
| `INFO` | Redis primary và replica | Role, upstream, danh sách replica, các trường replication | Khoảng vài đến mười giây tùy trạng thái |
| Kênh `__sentinel__:hello` | Redis primary/replica và các Sentinel theo dõi cùng master | Giới thiệu Sentinel, cấu hình, địa chỉ/epoch và phát hiện peer | Định kỳ, thường vài giây |
| Giao thức Sentinel giữa các peer | Sentinel ngang hàng | Hỏi đánh giá down, phối hợp bầu leader/failover | Khi cần đồng thuận và điều phối |

Khoảng thời gian trên mang tính **định hướng để hiểu hệ thống**, không phải SLA scheduling chính xác. Nhịp cụ thể phụ thuộc phiên bản Redis, trạng thái kết nối, event loop và tải.

```mermaid
flowchart TD
    S["Sentinel S1"] -->|"PING"| P["Primary"]
    S -->|"INFO"| P
    P -->|"INFO: replicas / role"| S
    S -->|"HELLO qua Redis pub/sub"| H["__sentinel__:hello"]
    H -->|"Peer discovery"| S2["Sentinel S2"]
    S2 -->|"PING / thông tin nhận định down"| S
```

### PING thành công có nghĩa gì?

Một phản hồi hợp lệ cho biết **đầu mối đang trả lời**, không khẳng định:

- node là primary như mong đợi;
- replica đã nhận đủ dữ liệu mới;
- AOF của node đã `fsync`;
- một request Java gửi đến node đó sẽ thành công với mọi command;
- mọi Sentinel khác cùng nhìn thấy node ấy.

Cần ghép thông tin **PING + role + INFO replication + góc nhìn của các Sentinel khác** để đánh giá vận hành.

## 5. Giám sát primary: tín hiệu sống và SDOWN

Sentinel kiểm tra primary ở địa chỉ/port đang biết. Nếu node không có phản hồi hợp lệ trong khoảng `down-after-milliseconds`, Sentinel có thể đánh dấu **SDOWN — Subjectively Down** (đã down theo nhận định **cục bộ của Sentinel đó**).

```text
S1 PING primary -> timeout
S1 PING primary -> timeout
... vượt down-after-milliseconds ...
S1 đánh dấu primary: s_down

Nhưng:
S2 có thể vẫn kết nối được primary.
S3 có thể vẫn kết nối được primary.
```

Một Sentinel nhìn thấy primary down **không đủ** để khẳng định primary đã thật sự chết. Ví dụ chỉ đường mạng giữa S1 và primary bị đứt, trong khi Java và S2 vẫn ghi bình thường.

### down-after-milliseconds đo điều gì?

`sentinel down-after-milliseconds learning-primary 10000` thể hiện ngưỡng khoảng **10 giây** không nhận được phản hồi phù hợp. Đây không phải số mili giây replica chậm, không phải TTL dữ liệu và không đồng nghĩa “failover chắc chắn xong sau 10 giây”.

Ngưỡng quá thấp dễ phát hiện nhầm khi:

- Redis hoặc hệ điều hành bị CPU pause/GC/stop-the-world của môi trường bao quanh;
- mạng có packet loss hoặc độ trễ tăng tạm thời;
- primary đang bị block bởi script/chệnh lệnh dài;
- Sentinel hoặc node chịu tải nặng, event loop không xử lý kịp.

Ngưỡng quá cao kéo dài thời gian phát hiện một outage thật. Lựa chọn phải dựa vào latency, jitter, kết nối, tải và mục tiêu thời gian phục hồi của ứng dụng.

## 6. Giám sát replica: khám phá, trạng thái link và khả năng ứng cử

Sentinel **không nhất thiết cần được cấu hình danh sách từng replica thủ công**. Nó có thể phát hiện replica thông qua thông tin `INFO` của primary và tiếp tục giám sát chúng.

```text
Primary INFO replication:
  connected_slaves:2
  slave0:ip=10.0.0.11,port=6379,...
  slave1:ip=10.0.0.12,port=6379,...

Sentinel biết thêm hai replica cần theo dõi,
kiểm tra vai trò, kết nối và trạng thái sync của chúng.
```

Sentinel cần biết replica:

1. **Có còn kết nối được không?** `PING` hoặc thời gian nhận phản hồi.
2. **Đang theo primary nào?** `INFO replication`, hostname/port upstream.
3. **Có đang đồng bộ toàn bộ không?** Trạng thái sync.
4. **Replication offset và trạng thái link ra sao?** Từ `INFO` và quan sát node.
5. **Có phù hợp làm ứng viên failover?** Tình trạng liên lạc, dữ liệu, priority và điều kiện chọn leader.

Một replica có `master_link_status:up` **không mặc nhiên đạt read-your-writes**. Nó vẫn có thể trễ một khoảng byte trong replication stream. Cũng vậy, Sentinel biết replica tồn tại không chứng minh replica đó có snapshot đầy đủ tại mọi thời điểm.

### Cách Sentinel xem replica

Trên cổng Sentinel:

```redis
SENTINEL REPLICAS learning-primary
```

Lệnh trả danh sách và metadata replica mà Sentinel **đang biết** cho nhóm master. Một số trường có thể gồm `name`, `ip`, `port`, `flags`, `master-link-status`, `slave-priority` và `slave-repl-offset`, tùy phiên bản.

### Replica mất kết nối có làm primary ODOWN không?

**Không.** ODOWN là nhận định khách quan dùng cho **primary được giám sát** sau khi đủ quorum; replica và peer Sentinel có thể bị Sentinel đánh dấu down theo nhận định cục bộ, nhưng không thực hiện cùng quy trình ODOWN/leader election dành cho primary.

Đây là lý do bạn có thể thấy một replica `s_down` trong `SENTINEL REPLICAS` mà primary vẫn hoạt động và không có failover.

## 7. Sentinel giám sát các Sentinel khác như thế nào?

Các Sentinel theo dõi cùng nhóm master có thể **tự phát hiện nhau** thông qua việc định kỳ gửi thông tin trên channel Redis `__sentinel__:hello` của primary/replica. Chúng dùng metadata trong hello để biết Sentinel ID, địa chỉ, port, epoch và góc nhìn về cấu hình hiện tại.

```text
S1 ---- publish HELLO ---> Redis primary/replica
S2 <--- nhận HELLO ------ Redis primary/replica

S2 biết địa chỉ/ID của S1.
S2 cũng phát HELLO để S1 nhận ra S2.
S3 tham gia -> những Sentinel khác phát hiện dần theo trao đổi.
```

Vì thế, một Sentinel mới thường chỉ cần cấu hình **primary cần giám sát**, thay vì nhập tay toàn bộ danh sách các Sentinel khác. Sau một khoảng trao đổi, nó có thể thấy các peer.

### Điều kiện khám phá đúng

- Sentinel kết nối được tới primary hoặc replica dùng chung kênh hello.
- Các peer công bố địa chỉ/port **có thể kết nối được từ nhau**.
- DNS/IP/port/TLS và auth/ACL được cấu hình nhất quán.
- Các Sentinel thực sự theo dõi **cùng nhóm master** theo góc nhìn phù hợp.
- Kênh mạng không bị NAT/Kubernetes routing làm địa chỉ công bố trở nên vô dụng.

Trong Docker, Kubernetes hoặc mạng nhiều lớp, Sentinel có thể công bố **container IP** hoặc port không truy cập được từ bên ngoài. Khi đó, peer discovery/client discovery có thể gặp lỗi dù tiến trình vẫn `PING` được trong container.

### Lệnh xem Sentinel ngang hàng

```redis
SENTINEL SENTINELS learning-primary
SENTINEL MYID
```

`SENTINEL SENTINELS` trả **những Sentinel khác mà Sentinel hiện tại biết**, không bao gồm chính nó. `SENTINEL MYID` hiển thị ID của Sentinel đang được hỏi. Với ba Sentinel khỏe mạnh, trên S1 thường thấy **hai peer** sau khi discovery hội tụ.

Đừng diễn dịch “S1 biết S2” thành “S2 và S1 luôn liên lạc tốt” hoặc “S2 đang bỏ phiếu đồng ý” — cần kiểm tra ping, flags, epoch và trạng thái liên kết.

## 8. SDOWN, ODOWN và quorum: ba Sentinel có thể bất đồng

**SDOWN** là trạng thái Sentinel **cá nhân** nhận định một node không đáp ứng đủ lâu. **ODOWN — Objectively Down** là đánh giá **primary** đã down theo **quorum** Sentinels.

```mermaid
flowchart TD
    A["Sentinel S1 không nhận phản hồi primary"] --> B{"Đã quá down-after-milliseconds?"}
    B -->|"Chưa"| C["Tiếp tục giám sát"]
    B -->|"Rồi"| D["S1: SDOWN"]
    D --> E["Hỏi các Sentinel ngang hàng"]
    E --> F{"Số Sentinel đánh giá primary down đạt quorum?"}
    F -->|"Không"| G["S1 vẫn có thể SDOWN, chưa ODOWN"]
    F -->|"Có"| H["Primary ODOWN theo S1"]
    H --> I["Xét điều kiện bầu leader/đa số phiếu để failover"]
```

Ví dụ ba Sentinel **S1, S2, S3**, `quorum=2`:

| Góc nhìn | Nhận định | Đủ điều kiện ODOWN? |
| --- | --- | --- |
| Chỉ S1 thấy primary không phản hồi | S1: SDOWN; S2/S3 vẫn thấy up | **Chưa** |
| S1 và S2 cùng thấy primary down | Có ít nhất 2 đánh giá down | **Có thể ODOWN** |
| S1, S2, S3 đều thấy down | Đạt quorum 2 | **Có thể ODOWN** |
| Chỉ S1 mất mạng tới primary nhưng S2/S3 vẫn kết nối được | Mạng riêng của S1 lỗi | Không nên vội chuyển primary |

Quorum là **số lượng ý kiến** cần cho nhận định khách quan, không phải phần trăm số node dữ liệu và cũng không phải số replica đã bắt kịp.

### ODOWN không bảo đảm failover thành công

ODOWN là điều kiện liên quan việc Sentinel xác nhận primary hỏng. **Để thực hiện failover**, Sentinel còn phải có **ủy quyền của đa số Sentinel** trong một epoch và có replica phù hợp, có liên lạc mạng đủ tốt.

Vì vậy, có thể thấy ODOWN nhưng failover chưa tiến triển do không bầu được leader, mất peer, thiếu replica đủ điều kiện hoặc lỗi kết nối. Không đồng nhất một sự kiện `+odown` với kết luận “primary mới đã sẵn sàng”.

## 9. Quorum khác đa số phiếu chọn leader

Đây là điểm quan trọng trong thiết kế **số lượng Sentinel**:

| Số Sentinel đã biết | Quorum cấu hình | Số ý kiến có thể đủ để ODOWN | Đa số tối thiểu cho ủy quyền failover |
| ---: | ---: | ---: | ---: |
| 3 | 2 | 2 | 2 |
| 5 | 2 | 2 | 3 |
| 5 | 3 | 3 | 3 |
| 5 | 4 | 4 | 3, nhưng vẫn cần đạt điều kiện quorum phù hợp |

Ví dụ **năm Sentinel, quorum=2**: hai Sentinel cùng nhận định primary down có thể đủ cho ODOWN từ góc nhìn cần xét, **nhưng hai phiếu không đủ đa số 3/5 để ủy quyền một failover**. Thiết kế an toàn cần thỏa **cả quorum lẫn cơ chế bầu leader**; quorum thấp không vượt qua yêu cầu đa số.

### Vì sao khuyến nghị số Sentinel lẻ?

Ba hoặc năm Sentinel phân bố ở nhiều máy/zone thường giúp tránh tình trạng chia đều phiếu trong một sự cố phân vùng. Dùng hai Sentinel và quorum 2 sẽ khiến mất một Sentinel có thể làm hệ thống **không đủ quorum hoặc đa số**, khó tự động failover.

### CKQUORUM trả lời câu hỏi gì?

```redis
SENTINEL CKQUORUM learning-primary
```

Lệnh kiểm tra liệu Sentinel được hỏi có đủ Sentinel khả dụng để đạt **quorum và đa số cần thiết cho failover** theo cấu hình/góc nhìn hiện tại hay không. Nó có thể báo `OK` hoặc lỗi liên quan số Sentinel khả dụng.

**CKQUORUM OK không có nghĩa primary đang down, không có nghĩa failover vừa thành công, và không chứng minh replica đã fsync dữ liệu.**

## 10. Các lệnh Sentinel cần thuộc khi giám sát

Các lệnh sau gửi tới **cổng Sentinel**, ví dụ `redis-cli -p 26379`, không gửi tới cổng Redis data node `6379`:

```redis
PING
INFO sentinel
SENTINEL MASTERS
SENTINEL MASTER learning-primary
SENTINEL REPLICAS learning-primary
SENTINEL SENTINELS learning-primary
SENTINEL GET-MASTER-ADDR-BY-NAME learning-primary
SENTINEL CKQUORUM learning-primary
SENTINEL MYID
```

| Lệnh | Trả lời câu hỏi |
| --- | --- |
| `INFO sentinel` | Sentinel đang giám sát bao nhiêu nhóm master, tình trạng tổng quát thế nào? |
| `SENTINEL MASTERS` | Những nhóm primary nào Sentinel này biết? |
| `SENTINEL MASTER name` | Sentinel đang đánh giá primary cụ thể như thế nào? |
| `SENTINEL REPLICAS name` | Những replica nào được biết, trạng thái/metadata của từng replica? |
| `SENTINEL SENTINELS name` | Những Sentinel ngang hàng nào được biết? |
| `SENTINEL GET-MASTER-ADDR-BY-NAME name` | Địa chỉ primary hiện được Sentinel công nhận là gì? |
| `SENTINEL CKQUORUM name` | Có đủ khả năng đạt quorum/ủy quyền failover không? |
| `SENTINEL MYID` | ID Sentinel hiện đang được hỏi? |

### Một lưu ý về góc nhìn

**Các lệnh trên trả về góc nhìn của Sentinel được hỏi tại thời điểm đó.** Trong một phân vùng mạng hoặc ngay sau thay đổi topology, S1 và S2 có thể trả kết quả khác nhau. Để điều tra, lấy dữ liệu **từ nhiều Sentinel**, ghi rõ node nguồn và thời điểm đo, thay vì lấy duy nhất một kết quả rồi cho rằng toàn hệ thống đồng thuận.

`SENTINEL GET-MASTER-ADDR-BY-NAME` giúp client **khám phá endpoint**; nó không phải proxy giữ cho TCP connection Java đang gắn primary cũ tự động chuyển sang primary mới.

## 11. Đọc SENTINEL MASTER và INFO sentinel

`SENTINEL MASTER learning-primary` trả một cấu trúc field–value mô tả nhóm master. Những field có thể gặp:

| Field | Ý nghĩa khi giám sát |
| --- | --- |
| `name` | Tên master logic |
| `ip`, `port` | Endpoint primary mà Sentinel hiện tin là đúng |
| `flags` | Dấu hiệu vai trò/trạng thái như master, s_down, o_down, disconnected |
| `num-slaves` | Số replica Sentinel biết |
| `num-other-sentinels` | Số Sentinel ngang hàng Sentinel biết (không tính chính nó) |
| `quorum` | Ngưỡng ODOWN đã cấu hình |
| `down-after-milliseconds` | Ngưỡng nghi down |
| `failover-timeout` | Tham số thời gian failover |
| `parallel-syncs` | Ngưỡng đồng bộ song song sau promotion |
| `config-epoch` | Phiên bản/cột mốc cấu hình master qua các lần thay đổi |
| `last-ok-ping-reply` / `last-ping-reply` | Thông tin thăm dò kết nối, nếu phiên bản xuất trường |

`flags` có thể chứa **nhiều cờ phân cách bằng dấu phẩy**. Không viết alert chỉ so sánh nguyên chuỗi bằng `"s_down"` rồi bỏ sót `"master,s_down,disconnected"`.

### INFO sentinel minh họa

```text
# Sentinel
sentinel_masters:1
sentinel_tilt:0
sentinel_running_scripts:0
sentinel_scripts_queue_length:0
master0:name=learning-primary,status=ok,address=10.0.0.10:6379,slaves=2,sentinels=3
```

Đây là **ví dụ**, không phải output cố định. Những field có thể khác theo bản Redis.

- `sentinel_masters` là số nhóm master mà Sentinel này giám sát.
- `master0:...sentinels=3` có thể phản ánh tổng số Sentinel theo góc nhìn của node, còn `num-other-sentinels` trong `SENTINEL MASTER` thường **không tính chính nó**.
- `status=ok` không thay việc kiểm tra replica offset và health của ứng dụng.
- `sentinel_tilt` liên quan trạng thái an toàn khi Sentinel nghi đồng hồ/scheduler gặp biến động bất thường.

Khi cần đánh giá replication lag, hãy hỏi **Redis data node** bằng `INFO replication`; `INFO sentinel` chỉ cho biết góc nhìn orchestration/monitoring của Sentinel.

## 12. Sự kiện Sentinel qua Pub/Sub và log

Sentinel phát sự kiện để công cụ giám sát theo dõi thay đổi trạng thái. Một số event quan trọng:

| Sự kiện | Ý nghĩa gần đúng | Hành động quan sát |
| --- | --- | --- |
| `+sdown` | Một Sentinel đánh dấu node down theo nhận định của nó | Xác định node và góc nhìn Sentinel |
| `-sdown` | Nhận định SDOWN được gỡ | Kiểm tra ổn định mạng, không chỉ một lần hồi phục |
| `+odown` | Primary đạt điều kiện ODOWN theo quorum | Xem tình trạng bầu leader và replica |
| `-odown` | Trạng thái ODOWN được gỡ | Xác minh vai trò primary hiện tại |
| `+switch-master` | Sentinel ghi nhận việc chuyển master được giám sát sang endpoint mới | Cập nhật topology, kiểm tra client reconnect |
| `+sentinel` | Sentinel mới được phát hiện | Xác minh peer, địa chỉ và quorum |
| `+slave` | Replica được phát hiện | Kiểm tra role và link/offset |
| `+tilt` / `-tilt` | Sentinel vào/ra trạng thái TILT | Điều tra clock, scheduler, host pause |

Các channel/sự kiện cụ thể và payload phụ thuộc phiên bản. Trong môi trường **lab**, có thể mở kết nối riêng tới cổng Sentinel:

```redis
PSUBSCRIBE +sdown -sdown +odown -odown +switch-master +sentinel
```

Vì `PSUBSCRIBE` giữ connection ở chế độ nhận Pub/Sub, hãy dùng **một phiên CLI riêng**; không tiếp tục gửi `SENTINEL MASTER` trên cùng phiên đã subscribe rồi mong trải nghiệm giống kết nối bình thường.

**Không dùng Pub/Sub event như một durable event log.** Nếu listener offline trong lúc sự kiện được phát, sự kiện có thể bị mất; khi reconnect phải **đọc lại trạng thái hiện tại bằng `SENTINEL MASTER`/`REPLICAS`/`SENTINELS`**, không chỉ đợi event tiếp theo.

### Log cần xem thêm gì?

- Sentinel ID, nhóm master, endpoint và trạng thái mới/cũ.
- Những lần `+sdown`/`+odown` xuất hiện rồi biến mất liên tục.
- Peer discovery hoặc thay đổi số Sentinel biết đến.
- Lỗi DNS, auth, timeout, clock, TILT và ghi file config.
- Các giai đoạn bầu leader/chọn replica nếu thực sự có failover.

Trên production, không bật chế độ log/debug quá rộng nếu có thể chứa thông tin mạng/metadata nhạy cảm. Dùng collector log có giữ thời điểm, node và retention phù hợp.

## 13. Network partition: các Sentinel có thể nhìn thấy thế giới khác nhau

Giả sử primary P còn hoạt động nhưng **mạng giữa P và S1/S2 bị đứt**. Sentinel S1/S2 có thể không nhận PING và đánh dấu SDOWN; nếu đủ quorum, chúng có thể đánh giá P là ODOWN. Trong khi đó client ở mạng khác vẫn có thể liên lạc với primary P.

```text
Mạng A:  S1, S2, replica R
               X  mất đường tới P
Mạng B:  primary P, một nhóm client

S1/S2: P có vẻ down
Client ở mạng B: P vẫn có thể còn chạy
```

Sentinel giúp chọn primary mới theo điều kiện bầu cử, nhưng **không thể tự buộc primary cũ tắt vật lý khi hai phía không liên lạc được**. Một primary cũ bị cô lập có thể tiếp tục nhận ghi nếu ứng dụng vẫn gửi lệnh tới nó và chưa có rào chắn khác.

### Hệ quả vận hành

1. Không pin cứng endpoint primary trong Java khi đã dùng Sentinel.
2. Cân nhắc `min-replicas-to-write` / `min-replicas-max-lag` để giới hạn một số lệnh ghi khi primary mất quá nhiều replica, nhưng **không coi đây là bảo đảm đồng thuận tuyệt đối**.
3. Sau failover, kiểm tra **đường ghi tới primary mới**, retry/idempotency và những thay đổi chưa replicate.
4. Theo dõi replica offset, replication link và read routing.
5. Đánh giá tình huống client ở mỗi phân vùng mạng cùng với topology Sentinel, không chỉ kết quả `PING` đơn lẻ.

### TILT: khi Sentinel nghi đồng hồ hoặc lịch xử lý bất thường

Sentinel có cơ chế **TILT** để hạn chế một số quyết định nhạy cảm khi nhận thấy thời gian/scheduler hoạt động bất thường. TILT có thể xảy ra sau host pause, clock jump hoặc hệ thống quá tải. Khi có `+tilt` hoặc `sentinel_tilt:1`, hãy điều tra thời gian, tài nguyên và môi trường trước khi cho rằng Sentinel đơn giản “tự ngừng monitoring”.

Không chỉnh đồng hồ hệ thống hoặc dùng `docker pause` trên node production để tái hiện trạng thái này.

## 14. Java client nên dùng Sentinel discovery như thế nào?

Thay vì cấu hình chỉ một endpoint Redis primary:

```text
redis.host=10.0.0.10
redis.port=6379
```

ứng dụng có thể cấu hình:

```text
master-name=learning-primary
sentinels=sentinel-a:26379,sentinel-b:26379,sentinel-c:26379
```

Java client có hỗ trợ Sentinel hỏi Sentinel để tìm primary hiện tại, rồi kết nối trực tiếp tới Redis data node phù hợp. Khi failover, client cần phát hiện endpoint thay đổi và quản lý lại connection pool.

### Jedis SentinelPool: ví dụ định hướng

```java
import java.util.Set;
import redis.clients.jedis.Jedis;
import redis.clients.jedis.JedisSentinelPool;

public class RedisSentinelExample {
    public static void main(String[] args) {
        Set<String> sentinelAddresses = Set.of(
            "sentinel-a.example.internal:26379",
            "sentinel-b.example.internal:26379",
            "sentinel-c.example.internal:26379"
        );

        try (JedisSentinelPool pool =
                 new JedisSentinelPool("learning-primary", sentinelAddresses)) {
            try (Jedis jedis = pool.getResource()) {
                jedis.set("lab:sentinel:lesson:status", "ready");
                System.out.println(jedis.get("lab:sentinel:lesson:status"));
            }
        }
    }
}
```

Ví dụ dùng kiểu API Jedis SentinelPool quen thuộc; **chữ ký constructor, auth/TLS, timeout và behavior failover phụ thuộc phiên bản Jedis**, cần khớp dependency thực tế. Các DNS trong code là **placeholder nội bộ**, không phải endpoint công khai hay endpoint Docker lab có thể truy cập từ host.

### Những lỗi Java vẫn phải xử lý

| Tình huống | Hành vi cần có |
| --- | --- |
| Một Sentinel không phản hồi | Thử các Sentinel khác đã cấu hình, có timeout và retry giới hạn |
| Sentinel trả primary mới | Loại connection cũ không hợp lệ, lấy connection tới primary mới |
| Ghi bị timeout đúng lúc failover | Không biết lệnh đã chạy chưa; cần idempotency/đối soát |
| Replica được nâng thành primary nhưng chưa có ghi mới nhất | Có thể mất ghi đã ACK trên primary cũ do replication async |
| DNS/địa chỉ Sentinel công bố không route được từ Java | Sửa announce/NAT/Service discovery; không chỉ tăng timeout |
| Client đọc replica sai mục đích | Đặt chính sách read routing theo yêu cầu nhất quán nghiệp vụ |

**Sentinel-aware client không tạo transaction phân tán hoặc exactly-once.** Nếu Java retry `INCR` hay `XADD` sau timeout, cần cơ chế tránh nhân đôi tác dụng. Nếu API phải xác nhận số chỗ học, quyền truy cập hoặc trạng thái thanh toán, đừng quyết định chỉ dựa trên một replica có nguy cơ stale.

## 15. DNS, NAT, auth và cấu hình bền vững của Sentinel

Một hệ thống có vẻ khỏe mạnh trong cùng Docker network nhưng lỗi khi Java kết nối qua host/Kubernetes:

```text
Trong Docker:
  Sentinel S1 biết primary là 172.18.0.2:6379

Từ Java ngoài Docker network:
  172.18.0.2 không route được

SENTINEL GET-MASTER-ADDR-BY-NAME trả endpoint đúng với S1,
nhưng endpoint đó không dùng được từ Java ngoài network.
```

Những yếu tố cần kiểm tra:

- Cấu hình `sentinel announce-ip` / `sentinel announce-port` và các tùy chọn hostname tương ứng theo Redis version.
- Nếu dùng hostname thay IP trong `sentinel monitor`, kiểm tra `sentinel resolve-hostnames` và DNS nội bộ phù hợp.
- Replica có thông báo địa chỉ có thể kết nối được không (các tùy chọn `replica-announce-ip` / `replica-announce-port` khi cần).
- Sentinel nói chuyện được với primary, replica **và Sentinel ngang hàng** qua đúng mạng, port, TLS.
- Java client có thể kết nối **cả** các Sentinel **và** primary mà Sentinel trả về.
- ACL/password giữa Sentinel và Redis data node phù hợp; Sentinel không phải lý do tắt xác thực của production.
- File cấu hình Sentinel có quyền ghi, persistent storage và cách triển khai lại không làm mất cấu hình/quyền.

Các lệnh trong môi trường được cho phép:

```redis
SENTINEL MASTER learning-primary
SENTINEL SENTINELS learning-primary
SENTINEL GET-MASTER-ADDR-BY-NAME learning-primary
```

Kiểm tra giá trị IP/port trả về có **thực sự kết nối được từ góc nhìn Java**. Không bật Redis không xác thực trên mạng Internet chỉ để làm cho Sentinel discovery hoạt động.

## 16. Quan sát và cảnh báo: nhìn đủ ba đối tượng

Dashboard Sentinel nên được tổ chức thành ba nhóm:

| Đối tượng | Chỉ số/tín hiệu | Câu hỏi khi cảnh báo |
| --- | --- | --- |
| Primary | `SENTINEL MASTER` flags, endpoint, config epoch | Node đang là primary nào? Có SDOWN/ODOWN? |
| Primary | `INFO replication` ở Redis data node | Có đủ replica? Replication offset có tiến lên? |
| Replica | `SENTINEL REPLICAS` flags, upstream, priority | Replica còn kết nối, có phù hợp failover không? |
| Replica | `INFO replication` link/offset, sync progress | Replica có đang stale/đồng bộ toàn bộ? |
| Sentinel peers | `SENTINEL SENTINELS` count, flags, ping | Có mất peer hoặc sai địa chỉ announce không? |
| Sentinel peers | `SENTINEL CKQUORUM` | Có đủ quorum và đa số để failover không? |
| Sentinel process | `INFO sentinel`, TILT, config write log | Bản thân Sentinel có đang hoạt động ổn không? |
| Client Java | Redis command failure, reconnect, discovered primary | Ứng dụng đã theo primary mới chưa? |

### Các cảnh báo thực tế

1. **Critical:** không đạt `CKQUORUM` ở phần lớn các điểm quan sát trong nhiều chu kỳ.
2. **Critical:** Sentinel không tìm được primary hoặc Java không thể ghi vào primary hiện tại.
3. **Warning/Critical:** `SDOWN` liên tục hoặc `ODOWN` xảy ra ngoài kế hoạch.
4. **Warning:** số Sentinel peer nhìn thấy giảm, hoặc nhiều peer báo disconnected.
5. **Warning:** replica link down, full sync kéo dài hay offset gap tăng liên tục.
6. **Warning:** `sentinel_tilt` xuất hiện, clock/scheduler không ổn định.
7. **Warning:** lỗi DNS, auth, TLS hoặc Sentinel không ghi được config.
8. **Critical:** role/primary endpoint mà Java thực tế đang sử dụng không khớp với topology sau failover.

**Đừng chỉ alert bằng một lệnh `PING`.** Sentinel có thể còn sống nhưng mất quorum; Redis có thể còn trả PONG trong khi replica đang dữ liệu cũ; và một client Java có thể vẫn giữ connection cũ sau `+switch-master`.

### Phân biệt tín hiệu một thời điểm với xu hướng

`SENTINEL SENTINELS` có thể tạm thiếu peer ngay sau khi một Sentinel mới khởi động, trước khi hello discovery hoàn thành. Đừng phát cảnh báo nghiêm trọng chỉ vì snapshot đầu tiên có ít hơn hai peer; dùng cửa sổ thời gian, kiểm tra peer từ nhiều Sentinel và phân biệt **khởi động lần đầu** với **mất peer đang hoạt động ổn định**.

## 17. Bài lab: một primary, một replica và ba Sentinel

Lab này dùng **năm container** trong **một Docker network riêng**. Đây là môi trường học tập, **không đạt HA vật lý** vì tất cả container có thể nằm trên một Docker host. Các lệnh sau chỉ để người học tự chạy; khi soạn tài liệu **không có lệnh nào được thực thi**.

### Bước A — Khởi tạo Redis primary và replica

Trên máy có Docker và shell tương thích POSIX/Bash:

```bash
docker pull redis:7.4
docker network create redis-sentinel-lab-net
docker run --name redis-sentinel-primary-lab --rm --network redis-sentinel-lab-net -d redis:7.4 redis-server --appendonly no --save ""
docker run --name redis-sentinel-replica-lab --rm --network redis-sentinel-lab-net -d redis:7.4 redis-server --replicaof redis-sentinel-primary-lab 6379 --appendonly no --save ""
docker exec redis-sentinel-primary-lab redis-cli PING
docker exec redis-sentinel-replica-lab redis-cli INFO replication
```

Không publish port Redis ra host. `--appendonly no --save ""` chủ động tắt persistence **chỉ cho lab**, vì bài tập này đo monitoring chứ không luyện khôi phục dữ liệu. Không copy cấu hình này vào Redis production có dữ liệu quan trọng.

### Bước B — Chạy Sentinel đầu tiên

Sentinel cần file cấu hình **có thể ghi**. Lệnh dưới tạo `/tmp/sentinel.conf` riêng trong container, bật hostname resolution cho Docker DNS và giám sát `learning-primary` với quorum 2:

```bash
docker run --name redis-sentinel-1-lab --rm --network redis-sentinel-lab-net -d redis:7.4 sh -c 'printf "%s\n" "port 26379" "sentinel resolve-hostnames yes" "sentinel monitor learning-primary redis-sentinel-primary-lab 6379 2" "sentinel down-after-milliseconds learning-primary 10000" "sentinel failover-timeout learning-primary 60000" "sentinel parallel-syncs learning-primary 1" > /tmp/sentinel.conf; exec redis-server /tmp/sentinel.conf --sentinel'
docker exec redis-sentinel-1-lab redis-cli -p 26379 PING
```

`sentinel resolve-hostnames yes` được dùng trong lab để chấp nhận hostname Redis primary trên Docker network; tính năng/tổ hợp cấu hình cần kiểm tra theo đúng Redis version. File trong `/tmp` **không bền vững qua việc xóa container**, phù hợp lab nhưng không dùng cho production.

### Bước C — Chạy thêm hai Sentinel độc lập

```bash
docker run --name redis-sentinel-2-lab --rm --network redis-sentinel-lab-net -d redis:7.4 sh -c 'printf "%s\n" "port 26379" "sentinel resolve-hostnames yes" "sentinel monitor learning-primary redis-sentinel-primary-lab 6379 2" "sentinel down-after-milliseconds learning-primary 10000" "sentinel failover-timeout learning-primary 60000" "sentinel parallel-syncs learning-primary 1" > /tmp/sentinel.conf; exec redis-server /tmp/sentinel.conf --sentinel'
docker run --name redis-sentinel-3-lab --rm --network redis-sentinel-lab-net -d redis:7.4 sh -c 'printf "%s\n" "port 26379" "sentinel resolve-hostnames yes" "sentinel monitor learning-primary redis-sentinel-primary-lab 6379 2" "sentinel down-after-milliseconds learning-primary 10000" "sentinel failover-timeout learning-primary 60000" "sentinel parallel-syncs learning-primary 1" > /tmp/sentinel.conf; exec redis-server /tmp/sentinel.conf --sentinel'
docker exec redis-sentinel-2-lab redis-cli -p 26379 PING
docker exec redis-sentinel-3-lab redis-cli -p 26379 PING
```

Ba Sentinel độc lập trong ba container nhưng cùng host. Kiểm tra tất cả quá trình khởi động đã thành công trước khi tiếp tục; nếu Sentinel không khởi động, dùng `docker logs redis-sentinel-1-lab` và kiểm tra DNS, quyền file config, cú pháp.

### Bước D — Xem primary, replica và các Sentinel peer

```bash
docker exec redis-sentinel-1-lab redis-cli -p 26379 INFO sentinel
docker exec redis-sentinel-1-lab redis-cli -p 26379 SENTINEL MASTER learning-primary
docker exec redis-sentinel-1-lab redis-cli -p 26379 SENTINEL REPLICAS learning-primary
docker exec redis-sentinel-1-lab redis-cli -p 26379 SENTINEL SENTINELS learning-primary
docker exec redis-sentinel-1-lab redis-cli -p 26379 SENTINEL CKQUORUM learning-primary
docker exec redis-sentinel-1-lab redis-cli -p 26379 SENTINEL GET-MASTER-ADDR-BY-NAME learning-primary
```

Sau khi peer discovery hội tụ, **kỳ vọng**:

- `SENTINEL MASTER` xác nhận nhóm `learning-primary` và endpoint primary.
- `SENTINEL REPLICAS` thấy ít nhất một replica.
- `SENTINEL SENTINELS` trên S1 thấy **hai Sentinel peer** S2/S3.
- `CKQUORUM` đạt điều kiện với 3 Sentinel, quorum 2.
- `GET-MASTER-ADDR-BY-NAME` trả endpoint mà Sentinel hiện công nhận là primary.

Nếu vừa tạo các container và S1 chỉ thấy một hoặc không thấy peer, hãy kiểm tra lại sau khi các Sentinel trao đổi thông tin; không tự sửa `quorum` chỉ để có output `OK` trước khi discovery hoàn thành.

### Bước E — So sánh góc nhìn nhiều Sentinel

```bash
docker exec redis-sentinel-2-lab redis-cli -p 26379 SENTINEL MASTER learning-primary
docker exec redis-sentinel-2-lab redis-cli -p 26379 SENTINEL SENTINELS learning-primary
docker exec redis-sentinel-3-lab redis-cli -p 26379 SENTINEL SENTINELS learning-primary
docker exec redis-sentinel-primary-lab redis-cli INFO replication
docker exec redis-sentinel-replica-lab redis-cli INFO replication
```

Hãy ghi ra bảng ba Sentinel đã biết những peer nào, primary endpoint nào và replica nào. Phân biệt thông tin Sentinel với `INFO replication` thật của Redis data node.

### Bước F — Quan sát replica ngừng phản hồi (tùy chọn, chỉ lab)

Tạm dừng **replica** trên môi trường lab để không tác động đến primary:

```bash
docker pause redis-sentinel-replica-lab
```

Sau khi qua ngưỡng phát hiện cấu hình của lab, kiểm tra:

```bash
docker exec redis-sentinel-1-lab redis-cli -p 26379 SENTINEL REPLICAS learning-primary
docker exec redis-sentinel-1-lab redis-cli -p 26379 SENTINEL MASTER learning-primary
docker exec redis-sentinel-1-lab redis-cli -p 26379 SENTINEL CKQUORUM learning-primary
```

**Dự kiến:** replica có thể bị đánh dấu `s_down` hoặc disconnected, nhưng primary vẫn khỏe nên **không có ODOWN của primary do riêng replica bị pause**. Sau đó phục hồi:

```bash
docker unpause redis-sentinel-replica-lab
docker exec redis-sentinel-1-lab redis-cli -p 26379 SENTINEL REPLICAS learning-primary
```

Nếu Docker environment không hỗ trợ pause hoặc thời điểm đo khác nhau, kết quả trung gian có thể khác. Không pause container chứa dữ liệu thật.

### Bước G — Quan sát mất một Sentinel peer (tùy chọn, chỉ lab)

Tạm dừng S3:

```bash
docker pause redis-sentinel-3-lab
docker exec redis-sentinel-1-lab redis-cli -p 26379 SENTINEL SENTINELS learning-primary
docker exec redis-sentinel-1-lab redis-cli -p 26379 SENTINEL CKQUORUM learning-primary
```

Sau khi Sentinel nhận ra S3 không còn đáp ứng, S1/S2 vẫn có thể đạt **quorum 2 và đa số 2/3**, nhưng hệ thống đã **mất dự phòng** đối với thêm một sự cố. Không dùng một kết quả `CKQUORUM OK` làm bằng chứng rằng cụm đang đủ sức chịu mọi lỗi.

Khôi phục S3 rồi xác nhận peer:

```bash
docker unpause redis-sentinel-3-lab
docker exec redis-sentinel-1-lab redis-cli -p 26379 SENTINEL SENTINELS learning-primary
docker exec redis-sentinel-3-lab redis-cli -p 26379 SENTINEL CKQUORUM learning-primary
```

**Không tắt primary trong bài lab cơ bản này**: mục tiêu là quan sát monitoring. Khi muốn thực hành failover thật, dùng một bài riêng với bước xác minh data loss, fencing và thay đổi endpoint.

### Bước H — Dọn đúng phạm vi lab

Nếu các container tùy chọn còn `paused`, phải `unpause` trước khi dừng để cleanup suôn sẻ.

```bash
docker stop redis-sentinel-3-lab
docker stop redis-sentinel-2-lab
docker stop redis-sentinel-1-lab
docker stop redis-sentinel-replica-lab
docker stop redis-sentinel-primary-lab
docker network rm redis-sentinel-lab-net
```

Chỉ dừng/xóa những container và network **do chính bạn tạo**; không dùng `FLUSHALL`/`FLUSHDB`, không xóa volume của ứng dụng khác và không thử cơ chế failover bằng cách cắt kết nối production.

## 18. Chẩn đoán sự cố: từ triệu chứng tới câu hỏi

| Triệu chứng | Nguyên nhân có thể | Bước kiểm tra |
| --- | --- | --- |
| `SENTINEL MASTER` không thấy nhóm master | Sai tên logic hoặc Sentinel chưa monitor nhóm đó | Cấu hình `sentinel monitor`, `SENTINEL MASTERS` |
| `SENTINEL REPLICAS` rỗng | Primary chưa có replica, link down hoặc chưa nhận INFO | `INFO replication` trên primary, thời điểm discovery |
| S1 chỉ thấy một peer, trong khi chạy ba Sentinel | HELLO chưa hội tụ, DNS/NAT, cấu hình khác nhóm master | `SENTINEL SENTINELS` từ nhiều node, log HELLO |
| `CKQUORUM` báo không đủ | Quá ít Sentinel khả dụng/không đủ đa số | Quorum, peer flags, mạng giữa Sentinel |
| `+sdown` nhưng chưa có `+odown` | Mới một Sentinel thấy down, chưa đủ quorum | Đối chiếu các Sentinel khác và primary |
| Primary `+odown` nhưng không failover | Không đủ đa số phiếu, không có replica phù hợp, lỗi kết nối | Event/epoch/replica flags, log Sentinel |
| Replica bị `s_down` mà primary vẫn up | Replica không đáp ứng, chưa ảnh hưởng điều kiện ODOWN primary | `SENTINEL REPLICAS`, `INFO replication` |
| Java không kết nối được primary do Sentinel trả về | IP/hostname/port không route được từ Java | DNS/NAT/announce và endpoint được trả |
| Java vẫn ghi primary cũ sau `+switch-master` | Client pin IP hoặc connection pool không đổi endpoint | Sentinel-aware discovery, reconnect và fencing |
| `INFO sentinel` có `sentinel_tilt:1` | Host clock/scheduler bất thường, pause/tải nặng | Log TILT, CPU, clock/NTP |
| Sentinel restart làm quên peer hoặc endpoint | Config không được rewrite/lưu bền | Quyền file config, persistent volume, startup args |
| Hai Sentinel trả primary khác nhau | Đang phân vùng mạng hoặc cập nhật topology chưa hội tụ | Epoch, log, nhiều góc nhìn, failover state |
| Sentinel khỏe nhưng đọc replica stale | Replication async/replica lag | `INFO replication` offset và read routing |
| Một peer mất nhưng `CKQUORUM` vẫn OK | Còn quorum/majority nhưng giảm dự phòng | Theo dõi số peer sống và failure domains |
| Nhiều sự kiện +sdown/-sdown liên tục | Network jitter, timeout thấp, quá tải | RTT, CPU, `down-after-milliseconds` |

**Không khắc phục bằng cách tăng timeout vô hạn hoặc hạ quorum mù quáng.** Một số lỗi là do DNS/ACL/địa chỉ công bố; một số khác do CPU/network thật sự, hoặc do ứng dụng không hỗ trợ failover. Việc thay đổi quorum có thể làm chính sách an toàn yếu hơn mà không sửa nguyên nhân.

## 19. Checklist vận hành và các tình huống thực tế

### Checklist trước khi triển khai production

1. Phân bố **ít nhất ba Sentinel** ở các failure domain khác nhau nếu kiến trúc yêu cầu HA.
2. Cấu hình tên master logic, địa chỉ/port, quorum và `down-after-milliseconds` dựa vào mạng thực tế.
3. Kiểm tra **cả quorum và đa số**, không chỉ số Sentinel được khởi chạy.
4. Bảo đảm Sentinel kết nối được primary, replica và peer; HELLO discovery hội tụ.
5. Đảm bảo file cấu hình Sentinel ghi được, có persistent storage và cơ chế deploy/backup phù hợp.
6. Bảo vệ truy cập bằng auth/ACL/TLS, không phơi bày port data/Sentinel ra Internet.
7. Kiểm tra IP/hostname công bố có thể kết nối từ peer Sentinel **và Java**.
8. Giám sát primary flags, replica flags/link/offset, Sentinel peer health, `CKQUORUM` và TILT.
9. Ghi event `+sdown`, `+odown`, `+switch-master` nhưng **luôn đọc lại trạng thái sau reconnect**.
10. Sử dụng Sentinel-aware Java client có reconnect/timeout đúng và kiểm thử failover.
11. Không đánh đồng failover với đảm bảo không mất dữ liệu; đánh giá AOF, replica lag, RPO/RTO.
12. Tạo playbook xử lý phân vùng mạng, primary cũ, client ghi vào sai endpoint và đối soát dữ liệu.

### Tình huống A: Một Sentinel bị mất mạng tới primary

S1 báo `s_down`, nhưng S2/S3 vẫn thấy primary trả lời. Với quorum 2, S1 chưa có đủ sự đồng thuận để kết luận ODOWN. Hướng xử lý: kiểm tra đường mạng **từ S1**, không tự khởi động failover bằng tay chỉ từ một cảnh báo.

### Tình huống B: Replica bị ngắt trong 20 giây

Sentinel có thể báo replica `s_down`; primary vẫn hoạt động, Java vẫn ghi được. Hướng xử lý: kiểm tra link/offset và khả năng bắt kịp khi replica trở lại; **không** coi replica down là primary ODOWN.

### Tình huống C: Năm Sentinel, quorum 2, chỉ còn hai Sentinel liên lạc

Hai Sentinel có thể đủ ngưỡng đánh giá ODOWN nhưng không đạt đa số 3/5 để bầu leader. Hướng xử lý: khôi phục liên lạc/quorum thực tế và quan sát số Sentinel biết đến; không vội hạ tham số để “ép failover”.

### Tình huống D: Sau failover, Java vẫn kết nối IP cũ

`SENTINEL GET-MASTER-ADDR-BY-NAME` trên đa số các Sentinel đã trả endpoint mới nhưng một application instance còn giữ pool cũ. Hướng xử lý: thay endpoint qua Sentinel-aware driver và tái tạo kết nối lỗi; đối soát những request đã timeout.

### Tình huống E: Docker Sentinel peer discovery được, Java từ host không truy cập được primary

Địa chỉ primary Sentinel trả về có thể chỉ route bên trong Docker network. Hướng xử lý: kiểm tra announce address và DNS/routing **từ host chạy Java**, không kết luận đây là lỗi quorum.

## 20. Câu hỏi tự kiểm tra

1. Sentinel khác Redis primary và replica ở vai trò nào? Có nên ghi key nghiệp vụ vào cổng Sentinel 26379 không?
2. Quorum trong `sentinel monitor ... 2` là số Sentinel, số replica hay số client?
3. Vì sao ít nhất ba Sentinel trên các failure domain độc lập thường tốt hơn ba Sentinel trên cùng một máy?
4. `PING`, `INFO` và `__sentinel__:hello` giúp Sentinel theo dõi những đối tượng gì khác nhau?
5. Tại sao một primary trả `PING` không chứng minh replica của nó đã theo kịp?
6. `SDOWN` do một Sentinel nhận định khác `ODOWN` về điều kiện và phạm vi như thế nào?
7. Một replica bị đánh dấu `s_down` có tự khiến primary trở thành ODOWN không?
8. Với ba Sentinel quorum 2, nếu chỉ S1 không kết nối được primary nhưng S2/S3 kết nối tốt, nên diễn giải thế nào?
9. Với năm Sentinel quorum 2, tại sao hai đánh giá down chưa đủ cho một failover có leader?
10. `SENTINEL SENTINELS learning-primary` có bao gồm Sentinel đang được hỏi không?
11. `SENTINEL CKQUORUM` trả OK có nghĩa primary mới đã được bầu và không có dữ liệu mất không?
12. Vì sao `GET-MASTER-ADDR-BY-NAME` không tự chuyển connection Java hiện tại sang node mới?
13. Redis Sentinel Pub/Sub event có bảo đảm delivery cho listener mất kết nối 30 giây không?
14. Khi Sentinel vừa startup, tại sao số peer được khám phá có thể chưa đủ ngay?
15. `SENTINEL MASTER` khác `INFO replication` trên Redis data node như thế nào?
16. Một Sentinel công bố Docker IP không route từ JVM trên host có thể gây triệu chứng gì?
17. Khi mất liên lạc một Sentinel peer nhưng quorum vẫn đủ, đã có thể coi cụm không còn rủi ro HA chưa?
18. Tại sao Sentinel không thể đảm bảo không mất ghi đã ACK trên primary cũ trong một failover bất đồng bộ?
19. Hãy nêu ba chỉ số cho primary, ba tín hiệu cho replica và ba tín hiệu cho Sentinel peers mà dashboard cần theo dõi.
20. Khi primary bị nhận định ODOWN nhưng không có replica phù hợp để promote, người vận hành nên kiểm tra những điều gì?

**Ghi nhớ:** Redis Sentinel theo dõi **primary, replica và những Sentinel khác** bằng thăm dò kết nối, thông tin role/replication và trao đổi HELLO. Nó phân biệt **SDOWN cục bộ** với **ODOWN của primary khi đủ quorum**. Quorum để đánh giá primary down **khác** đa số phiếu cần cho leader/failover. `SENTINEL MASTER`, `REPLICAS`, `SENTINELS`, `CKQUORUM`, `GET-MASTER-ADDR-BY-NAME` và `INFO sentinel` giúp điều tra từng góc nhìn; giám sát replication offset ở data node bổ sung thông tin về độ mới của dữ liệu. Khi triển khai Java, phải xử lý discovery, reconnect, DNS/NAT, retry và mất dữ liệu có thể xảy ra do replication bất đồng bộ; **Sentinel không thay thế backup, fsync hay transaction nghiệp vụ**.

### Tài liệu tham khảo chính thức

- [Redis Sentinel — cơ chế giám sát, SDOWN/ODOWN, quorum và failover](https://redis.io/docs/latest/operate/oss_and_stack/management/sentinel/).
- [Redis replication — primary, replica và replication stream](https://redis.io/docs/latest/operate/oss_and_stack/management/replication/).
- [INFO — thống kê và trạng thái Redis/Sentinel](https://redis.io/docs/latest/commands/info/).
- [ROLE — xác định primary và replica](https://redis.io/docs/latest/commands/role/).
- [Redis persistence — giới hạn bảo đảm dữ liệu bền vững](https://redis.io/docs/latest/operate/oss_and_stack/management/persistence/).
