# Sao chép, phân vùng dữ liệu và mục tiêu mở rộng

Một nền tảng học tập ban đầu chạy trên một máy chủ: ứng dụng truy vấn một cơ sở dữ liệu chứa học viên, khóa học và tiến độ. Khi số người dùng tăng, hai triệu lượt đọc danh sách bài học mỗi ngày cùng xuất hiện với hàng nghìn lượt cập nhật tiến độ. Một máy chủ cơ sở dữ liệu có thể gặp giới hạn CPU, I/O, bộ nhớ, dung lượng hoặc mạng; một lần hỏng máy cũng có thể làm cả dịch vụ ngừng hoạt động. Tổ chức dự định mở rộng sang nhiều máy.

Có ít nhất hai câu hỏi khác nhau:

- **Sao chép (replication):** Nếu nhiều máy cùng giữ **các bản sao** của dữ liệu, hệ thống đọc nhanh hơn, chịu lỗi ra sao, và khi hai bản chưa đồng nhất thì tin bản nào?
- **Phân vùng dữ liệu (partitioning/sharding):** Nếu mỗi máy giữ **một phần** dữ liệu, làm thế nào chọn phần dữ liệu cho từng máy, mở rộng dung lượng/ghi, tìm đúng máy và chuyển dữ liệu khi thêm máy?

Hai kỹ thuật thường **được kết hợp**, nhưng không phải từ đồng nghĩa. Sao chép một cơ sở dữ liệu 1 TB lên năm máy không làm mỗi máy chỉ cần lưu 200 GB; phân vùng dữ liệu trên năm máy không tự đảm bảo mỗi phần còn bản sao khác khi một máy hỏng.

Bài thuộc chương **Hệ thống phân tán** của module **COMPUTER_SCIENCE_FUNDAMENTALS**. Ta dùng các kiến thức về thuật toán, cấu trúc dữ liệu, mô hình bộ nhớ, đồng thời, hệ điều hành, mạng và dữ liệu bền vững để hiểu cách thiết kế nhiều máy cùng phục vụ một workload.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Nêu rõ *mục tiêu mở rộng* theo **throughput, latency, dung lượng, số người dùng, tính sẵn sàng và khả năng chịu lỗi**.
2. Phân biệt **scale-up**, **scale-out**, **read replica**, **shard**, **bản sao**, **backup** và **network partition**.
3. Giải thích replication **leader–follower**, **đa leader**, **không leader** ở mức mô hình; không nhầm propagation với commit.
4. Phân tích **synchronous/asynchronous/semi-synchronous replication**, replica lag và tình huống failover làm mất bản ghi đã được xác nhận.
5. Phân biệt **strong/linearizable read**, **stale read**, **eventual consistency**, **read-your-writes** và quan hệ giữa chúng.
6. Giải thích quorum, các điều kiện **R + W > N** và **W > N/2** cùng giả định để chúng thực sự hữu ích.
7. Nhận diện **split-brain, stale leader, fencing token, failover, log replication, snapshot** và giới hạn của backup.
8. So sánh partitioning theo **range, hash, directory/lookup, consistent hashing, virtual shards**, và phân biệt **partition logic** với **máy vật lý**.
9. Chọn khóa sharding theo **truy vấn, locality, phân bố, hotspot, tenant, tính ổn định**.
10. Mô phỏng ánh xạ key → shard bằng Python theo thuật toán hash **ổn định**, không lệ thuộc `hash()` không phù hợp cho định tuyến bền vững.
11. Diễn giải **resharding/rebalancing**, migration với cutover, cùng những rủi ro dual-write, replay, version và rollback.
12. Lý giải giới hạn **cross-shard JOIN, transaction, unique constraint, secondary index, aggregate**.
13. Phân tích những chọn lựa giữa mở rộng và nhất quán, chi phí vận hành, **RPO/RTO** và miền lỗi.
14. Thiết kế phương án kết hợp shard + replica cho tình huống dịch vụ học trực tuyến và xây bộ kiểm thử lỗi.

## 1. Mục tiêu mở rộng phải được đo bằng đại lượng cụ thể

“Hệ thống cần scale” là câu nói chưa đủ để chọn kiến trúc. **Scale cái gì, theo hướng nào và với mức cam kết nào?**

| Mục tiêu | Câu hỏi đo lường | Ví dụ |
| --- | --- | --- |
| **Throughput** | Xử lý bao nhiêu request/ghi mỗi giây? | 20.000 đọc/s, 2.000 ghi/s |
| **Latency** | p50/p95/p99 cho thao tác nào? | p99 đọc tiến độ dưới 200 ms |
| **Dung lượng** | Bao nhiêu byte/record, tăng nhanh đến đâu? | 8 TB sau 2 năm |
| **Khả dụng** | Tỷ lệ thời gian phục vụ được request hợp lệ? | Mục tiêu uptime theo kỳ |
| **Chịu lỗi** | Hỏng máy/zone nào mà dịch vụ vẫn hoạt động? | Mất một node không mất toàn bộ đọc |
| **Durability** | Sau khi báo thành công, dữ liệu chịu được lỗi gì? | Không mất giao dịch đã commit khi một node crash, theo cấu hình |
| **Geographic latency** | Người dùng ở những vùng nào? | Đọc gần người dùng ở hai châu lục |
| **Chi phí** | Bao nhiêu máy, egress, vận hành, khôi phục? | Tăng công suất nhưng kiểm soát tổng chi phí |

### 1.1. Throughput không đồng nghĩa latency

Một hệ thống xử lý 10.000 request/s có thể vẫn trả một số request sau nhiều giây do hàng đợi. Khi đánh giá mở rộng, cần **đo cả tốc độ xử lý và độ trễ phần đuôi** trong một tải xác định, không chỉ tổng lượt request.

### 1.2. Đặt SLO trước khi mua thêm máy

Ví dụ một SLO (*Service Level Objective*) có thể là: “Trong 30 ngày, 99,9% thao tác đọc tiến độ hợp lệ có latency dưới 250 ms, đo tại API gateway, với lưu lượng nằm trong kế hoạch công suất.” Muốn khả thi cần nói rõ **cửa sổ đo, mức tải, điều kiện ngoại lệ và nơi đo**.

SLO không tự xác định replication hay sharding; nó giúp biết **vấn đề nào cần giải quyết**.

## 2. Scale-up và scale-out

**Scale-up (vertical scaling):** nâng tài nguyên một node: thêm RAM, CPU, SSD, băng thông hoặc thay thiết bị nhanh hơn.

**Scale-out (horizontal scaling):** thêm node để cùng phục vụ tải, có thể đặt nhiều replica hoặc nhiều shard.

~~~mermaid
flowchart LR
    A["1 DB node: CPU 4, RAM 16 GB"] -->|"Scale-up"| B["1 DB node: CPU 32, RAM 128 GB"]
    A -->|"Scale-out"| C["3 DB nodes + phân phối yêu cầu/dữ liệu"]
~~~

### 2.1. Tại sao scale-up thường là bước đầu tốt?

- Ít thành phần, vận hành/backup đơn giản hơn.
- Không cần thay đổi mô hình giao dịch xuyên node.
- Có thể nhanh chóng giảm nghẽn RAM, CPU hoặc I/O.
- Dễ đo vì ít yếu tố mạng/phân tán.

Nhưng nó gặp giới hạn phần cứng, chi phí mỗi cấp máy có thể tăng nhanh, và **không giải quyết tự động single point of failure**.

### 2.2. Vì sao scale-out không phải “cứ thêm máy là nhanh”?

Các node phải phối hợp:

- Dữ liệu nằm ở đâu?
- Request đi tới node nào?
- Bản sao nào mới nhất?
- Khi ghi bị mất/timeout, xác nhận thế nào?
- Khi node mất mạng, ai được tiếp tục ghi?

Chi phí định tuyến, mạng, replication, coordination và rebalancing có thể làm hiệu năng kém hơn nếu workload quá nhỏ hoặc kiến trúc chưa phù hợp.

### 2.3. Scale-out ứng dụng và scale-out dữ liệu là khác nhau

Thêm mười web servers để phục vụ static/API **không tự làm database ghi nhanh hơn** nếu tất cả vẫn ghi vào một DB node đang bão hòa. Phải đo đúng bottleneck trước khi quyết định đặt replica hay shard.

## 3. Phân biệt replication và sharding bằng một hình

Giả sử tập dữ liệu là `{A, B, C, D, E, F}`.

~~~text
REPLICATION — nhiều bản giống nhau (ở một mốc đồng bộ):
Node 1: A B C D E F
Node 2: A B C D E F
Node 3: A B C D E F

SHARDING — chia dữ liệu:
Shard 1: A B
Shard 2: C D
Shard 3: E F

SHARDING + REPLICATION:
Shard 1 -> replica 1A: A B; replica 1B: A B
Shard 2 -> replica 2A: C D; replica 2B: C D
Shard 3 -> replica 3A: E F; replica 3B: E F
~~~

### 3.1. Replication hữu ích cho điều gì?

- **Read scaling:** một số lượt đọc có thể chuyển sang bản sao.
- **Fault tolerance:** một bản sao khác có thể tiếp tục phục vụ theo giao thức nếu một bản hỏng.
- **Đặt dữ liệu gần người đọc:** có thể giảm latency và chi phí một số đường đọc.
- **Nâng khả năng bảo vệ trước lỗi node:** nếu bản sao được cập nhật và đặt ở các miền lỗi độc lập.

Nhưng replication cũng tiêu tốn **dung lượng, băng thông đồng bộ và công điều phối**.

### 3.2. Sharding hữu ích cho điều gì?

- **Chia dung lượng:** mỗi shard chỉ chứa một phần dữ liệu.
- **Chia tải ghi/CPU/I/O** nếu key và workload được phân bố phù hợp.
- **Quản lý dữ liệu theo miền:** tenant, khu vực, thời gian hoặc ranh giới sử dụng.

Nhưng sharding khiến **JOIN, aggregate, transaction, constraint và migration** giữa các shard khó hơn.

### 3.3. Hai mục tiêu không tự kéo theo nhau

Nếu chỉ thêm read replicas, **writer chính vẫn có thể là bottleneck**. Nếu chỉ chia dữ liệu thành shards không replica, mất một shard có thể khiến **một phần dữ liệu không thể phục vụ**.

## 4. Các từ “phân vùng” có nhiều nghĩa

Trong hệ phân tán, từ **partition** có thể nói tới:

1. **Data partition/shard:** một phần tập dữ liệu được phân cho đơn vị lưu trữ.
2. **Network partition:** mạng bị chia cắt, một nhóm node không trao đổi được với nhóm khác.
3. **Partition trong DB engine:** chia bảng theo range/hash/time trên một hoặc nhiều máy.
4. **Partition của message broker:** một luồng log logic có thứ tự riêng, có thể được replicate.

**Network partition không phải data sharding.** Một database có thể chia dữ liệu rất đều mà vẫn bị network partition khi các node không liên lạc.

### 4.1. Shard logic và node vật lý

Một **shard** là ranh giới phân chia dữ liệu. Một node vật lý có thể chứa nhiều shard; một shard có thể có nhiều replica trên các node khác nhau. Đặt “shard 7 = máy số 7 mãi mãi” khiến chuyển tải và thay máy khó hơn.

### 4.2. Partitioning theo thời gian không nhất thiết là scale-out

Một bảng lớn chia thành partition theo tháng trên **cùng một DB server** giúp quản lý/loại bỏ dữ liệu, pruning và một số truy vấn, nhưng không tự tạo thêm CPU hoặc disk từ những máy mới. Muốn scale-out thực phải có **tài nguyên ở nhiều node** hoặc kiến trúc lưu trữ tương ứng.

## 5. Bản sao dữ liệu không phải bản backup

Replica thường phục vụ đọc hoặc failover, thường xuyên nhận thay đổi gần với nguồn; backup là **bản phục hồi ở một thời điểm/phạm vi** có chính sách lưu giữ độc lập.

| Tình huống | Replica có chắc giúp? | Backup có thể giúp gì? |
| --- | --- | --- |
| Một máy chủ đột ngột hỏng | Có thể, nếu replica đủ dữ liệu và failover an toàn | Khôi phục nhưng thường chậm hơn failover |
| Xóa nhầm 10.000 bản ghi hợp lệ | Xóa có thể **nhân sang replica** | Khôi phục mốc trước khi xóa |
| Lỗi phần mềm ghi dữ liệu sai | Lỗi có thể lan qua replication | Phục hồi phiên bản trước, cần đối soát |
| Ransomware phá dữ liệu các node cùng quyền | Replica có thể cùng bị ảnh hưởng | Bản sao tách quyền/miền lỗi có thể hữu ích |
| Mất cả vùng chứa mọi replica | Không, nếu cùng vùng | Backup hoặc replica ở vùng độc lập theo thiết kế |

### 5.1. Replication không tự đồng nghĩa durability

Ghi vào nhiều bản sao có thể **giảm rủi ro mất dữ liệu do một node**, nhưng chỉ khi commit protocol, placement, storage durability và failure model phù hợp. Một lời xác nhận đã ghi vào RAM của hai node **không tương đương** hai bản bền vững độc lập nếu cả hai cùng mất điện trước flush.

### 5.2. RPO và RTO

- **RPO:** lượng dữ liệu/mốc thời gian có thể mất khi phục hồi theo mục tiêu.
- **RTO:** thời gian đưa hệ thống trở lại sau một sự cố theo mục tiêu.

Asynchronous replica có thể giảm downtime nhưng vẫn có **RPO khác 0** khi follower chưa nhận thay đổi. Replication/quorum có thể hướng tới những bảo đảm mạnh hơn nhưng vẫn cần xác định failure model, quorum và đường commit.

## 6. Kiến trúc leader–follower replication

Trong mô hình **single leader**, các request ghi đi tới một **leader**. Leader ghi log/trạng thái rồi truyền các thay đổi cho những **follower**.

~~~mermaid
flowchart LR
    W["Client ghi"] --> L["Leader"]
    L --> F1["Follower A"]
    L --> F2["Follower B"]
    R["Client đọc"] --> L
    R -.-> F1
    R -.-> F2
~~~

### 6.1. Luồng ghi đơn giản

~~~text
Client -> Leader: UPDATE score=95
Leader: kiểm tra và ghi thay đổi theo DB engine
Leader -> Follower A: replicate bản ghi/thay đổi
Leader -> Follower B: replicate bản ghi/thay đổi
Follower: nhận, ghi log, áp dụng theo giao thức
~~~

**Thứ tự xác nhận client** là quyết định thiết kế riêng: leader có thể trả thành công **trước hoặc sau** khi follower xác nhận, tùy chế độ.

### 6.2. Đọc ở follower có thể cũ

Giả sử leader đã có `score=95`, follower còn `score=90`. Client ghi thành công rồi đọc follower ngay có thể thấy `90` nếu giao thức **cho phép stale read**.

Đọc cũ không đồng nghĩa file hỏng; có thể là **replication lag** dự kiến. Điều quan trọng là ứng dụng **có chấp nhận** kết quả này không.

### 6.3. Một leader không đồng nghĩa một máy vật lý cố định

Khi leader hỏng, một follower thích hợp có thể được **bầu/chỉ định thành leader mới** theo giao thức failover. Quá trình này cần xử lý dữ liệu chưa đồng bộ, client kết nối cũ và tránh hai leader cùng ghi trái phép.

## 7. Đồng bộ và bất đồng bộ khi sao chép

### 7.1. Asynchronous replication

Leader có thể xác nhận commit cho client rồi truyền dữ liệu đến follower sau:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant L as Leader
    participant F as Follower
    C->>L: WRITE(k,v)
    Note over L: Commit cục bộ theo cấu hình
    L-->>C: OK
    L->>F: Replicate change
    F-->>L: Đã nhận / áp dụng
~~~

**Ưu điểm:** latency ghi không phải đợi follower ở xa trong đường xác nhận thông thường. **Đánh đổi:** nếu leader hỏng trước khi change đến follower được chọn failover, dữ liệu đã trả **OK có thể bị mất** khỏi trạng thái được khôi phục.

### 7.2. Synchronous replication

Leader đợi điều kiện xác nhận từ bản sao khác **trước khi báo thành công**, theo hợp đồng cụ thể.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant L as Leader
    participant F as Follower
    C->>L: WRITE(k,v)
    L->>F: Replicate change
    F-->>L: Xác nhận theo giao thức
    L-->>C: OK sau điều kiện commit
~~~

**Ưu điểm tiềm năng:** tăng khả năng thay leader mà không mất write đã xác nhận **nếu** xác nhận gắn với độ bền, quorum giao nhau và failover đúng.

**Đánh đổi:** độ trễ phụ thuộc các bản sao phải chờ; nếu replica cần thiết không sẵn sàng, hệ thống có thể **không chấp nhận ghi** theo hợp đồng để bảo vệ tính đúng.

### 7.3. “Sync” chưa có một nghĩa duy nhất

Một số triển khai phân biệt:

- Replica đã **nhận vào RAM**.
- Đã **ghi log** lên storage.
- Đã **flush/durable**.
- Đã **apply** vào trạng thái truy vấn được.

Vì vậy “follower đã ACK” không tự cho biết nó đã apply và phục vụ read mới, hay byte đã bền vững trước mất điện. Phải xem **chính xác điểm ACK** trong DBMS/giao thức.

### 7.4. Semi-synchronous và kết hợp linh hoạt

Hệ thống có thể đợi **một số follower** thay vì tất cả, hoặc có điều kiện chuyển chế độ theo sự cố. Cái tên *semi-synchronous* thay đổi giữa sản phẩm; không suy một cơ chế mặc định cho mọi DB.

### 7.5. Bảng đánh đổi

| Đặc điểm | Async thường gặp | Sync/quorum thường gặp |
| --- | --- | --- |
| Độ trễ ghi | Thấp hơn nếu không phải chờ replica | Cao hơn do chờ xác nhận |
| Read lag follower | Có thể cao | Vẫn có thể xảy ra nếu ACK trước apply |
| Leader hỏng ngay sau OK | Có nguy cơ mất write chưa replicate | Có thể bảo vệ tốt hơn theo protocol |
| Mất liên lạc với follower | Leader có thể vẫn ghi | Có thể chặn ghi để giữ cam kết |
| Hợp với | Đọc dữ liệu có thể chậm cập nhật, DR không đòi RPO=0 | Dữ liệu cần bảo đảm commit mạnh hơn |

Không chọn chỉ theo nhãn sync/async; phải làm rõ **điều kiện client được nhận OK** và **kịch bản failover**.

## 8. Log replication, snapshot và thứ tự áp dụng

Nhiều hệ thống sao chép **chuỗi thay đổi có thứ tự** dưới dạng log, WAL/binlog/operation log hoặc protocol riêng, thay vì truyền toàn bộ tệp DB sau mỗi write.

~~~text
Leader log:
index 101: SET score(SV001)=80
index 102: SET score(SV002)=70
index 103: SET score(SV001)=95

Follower đã apply đến 101:
SV001=80, chưa biết index 103

Follower apply tới 103:
SV001=95
~~~

### 8.1. Vì sao thứ tự quan trọng?

Hai thao tác `balance = balance + 10` và `balance = balance * 2` nói chung **không giao hoán**. Áp dụng sai thứ tự có thể tạo kết quả khác. Protocol replication cần định nghĩa thứ tự, xung đột và commit index/offset.

### 8.2. Snapshot và catch-up

Khi một follower mới tham gia hoặc đã bỏ xa leader, nó có thể:

1. Nhận **snapshot nhất quán** tại một log position.
2. Tải dữ liệu tương ứng snapshot.
3. Nhận/apply **log sau position ấy**.
4. Chỉ được phục vụ những kiểu request phù hợp sau khi đạt điều kiện sẵn sàng.

Nếu snapshot và log không cùng mốc hoặc bỏ sót một phần, bản sao có thể sai dù từng gói mạng được chuyển đầy đủ.

### 8.3. CDC không hoàn toàn giống transaction commit

**Change Data Capture (CDC)** có thể phát thay đổi từ DB sang search index, cache hoặc analytics. CDC hữu ích nhưng pipeline có thể **trễ, gửi lại hoặc ngắt**, nên consumer cần idempotency/version và cơ chế backfill. Một thay đổi đã được phát tới consumer **không nhất thiết** chứng minh mọi consumer đã áp dụng xong.

## 9. Replica lag: đo ở đúng vị trí

**Replica lag** là khoảng chênh giữa nguồn và bản sao theo một metric đã định, chẳng hạn:

- Chênh **log index/byte offset**.
- Chênh **thời gian** giữa commit nguồn và apply follower.
- Số transaction chưa apply.
- **Độ cũ quan sát** từ một client.

Các metric này **không đồng nghĩa**. Một log backlog 1.000 bytes có thể rất nhỏ, nhưng nếu follower bị khóa bởi một transaction dài, thời gian apply có thể vẫn cao.

### 9.1. Ba mốc thời gian của một write

~~~text
t=10.000: Leader xác nhận client theo chế độ async
t=10.015: Follower nhận log record
t=10.120: Follower apply và có thể phục vụ read mới
~~~

Tại t=10.050, nếu client đọc follower, nó **có thể** nhìn thấy giá trị cũ. Mốc receive log khác mốc apply.

### 9.2. Replica lag và client viết rồi đọc

Một người vừa hoàn thành bài thi rồi mở trang tiến độ. Nếu request ghi đi tới leader và request đọc tới follower chưa bắt kịp, màn hình có thể hiện “Chưa hoàn thành”. Đây là **vi phạm trải nghiệm read-your-writes** nếu ứng dụng đã hứa đọc thấy kết quả chính mình vừa lưu.

Các giải pháp phụ thuộc hệ thống:

- Đọc leader trong một khoảng thời gian/phiên quan trọng.
- Mang theo **version/commit position** và chỉ đọc follower đã đạt mốc tương ứng.
- Dùng giao thức đọc tuyến tính hoặc session consistency của DB có hỗ trợ.
- Chấp nhận hiển thị “đang đồng bộ” nếu sản phẩm công bố rõ tính nhất quán yếu.

### 9.3. Giới hạn “delay 100 ms là chắc đã sync”

Không có hằng số sleep 100 ms đảm bảo replica bắt kịp trong mọi lỗi/tải. Nếu cần **bảo đảm**, dựa vào version/LSN/commit index và API tương ứng, hoặc đọc nguồn có consistency phù hợp.

## 10. Mô hình đọc và tính nhất quán

Để thảo luận rõ ràng, hãy phân biệt:

| Mô hình/thuộc tính | Mô tả dễ hiểu | Ví dụ |
| --- | --- | --- |
| **Linearizable operation** | Mỗi thao tác trông như xảy ra tại một điểm giữa invoke/response, tôn trọng thứ tự thực của các thao tác không chồng lấp | Đọc sau khi một write hoàn tất phải thấy write ấy hoặc giá trị mới hơn |
| **Sequential consistency** | Có một thứ tự toàn cục giữ thứ tự chương trình từng client, nhưng không nhất thiết tôn trọng thứ tự thời gian thực giữa client | Mô hình yếu hơn linearizability theo điều kiện thời gian |
| **Eventual consistency** | Nếu không có cập nhật mới và điều kiện hội tụ thỏa, các replica cuối cùng có thể hội tụ | Feed/metadata có thể tạm cũ |
| **Read-your-writes** | Client đọc thấy các cập nhật mình vừa thực hiện trong phiên theo hợp đồng | Tiến độ đã bấm lưu phải xuất hiện |
| **Monotonic reads** | Một client không đọc ngược về phiên bản cũ hơn đã từng thấy | Không hiện score 95 rồi quay lại 90 |
| **Consistent prefix** | Reader không quan sát dữ liệu sau mà thiếu phần bắt buộc trước trong một chuỗi nhân quả/thứ tự | Event 103 mà chưa có tác động cần thiết từ 102 |

### 10.1. “Strong consistency” phải có định nghĩa

Thuật ngữ **strong consistency** đôi khi được dùng không chính xác để chỉ linearizability hoặc chế độ đọc/ghi mạnh của một DBMS. Khi viết kiến trúc, hãy ghi rõ **bảo đảm nào áp dụng cho read, write, transaction, key hay toàn bộ hệ**.

### 10.2. Eventual không đồng nghĩa “mọi thứ sẽ đúng dù mạng mãi hỏng”

Hội tụ cần những điều kiện như các replica **cuối cùng trao đổi được**, dữ liệu/metadata cần thiết không bị bỏ mất và có quy tắc giải quyết xung đột phù hợp. Mạng phân vùng vĩnh viễn hoặc bug replication có thể phá giả định hội tụ.

### 10.3. Bảo đảm thường có phạm vi

Một hệ có thể cung cấp **linearizable read/write cho một key**, nhưng transaction trên nhiều key hoặc nhiều shard **không có cùng bảo đảm** nếu không dùng cơ chế thêm. Không lấy ví dụ “SET một khóa nguyên tử” để suy cả ứng dụng có serializable transaction.

## 11. Hỏng node, mất kết nối và failover

Một node “không trả lời” có thể:

- **Đã crash**.
- Đang quá tải hoặc GC pause.
- Mạng mất packet hoặc bị network partition.
- Bị cô lập một chiều.
- Vẫn hoạt động nhưng request/response trễ.

**Timeout không phân biệt chắc chắn** giữa các tình huống này.

### 11.1. Tình huống failover nguy hiểm với async replication

~~~text
T1: Leader L ghi enrollment E và trả OK cho client.
T2: Follower F chưa nhận E.
T3: L bị cách ly hoặc hỏng.
T4: F được chọn làm leader mới.
T5: Client đọc F -> không thấy E.
~~~

Nếu không có quy tắc bảo vệ dữ liệu đã acknowledged, đây là **data loss sau failover** hoặc một trạng thái nhất quán yếu theo hợp đồng. Không được hứa **RPO=0** dựa trên asynchronous replication kiểu này.

### 11.2. Split-brain

**Split-brain** xảy ra khi nhiều node hoặc nhóm node cùng cho rằng mình có quyền leader/ghi trong lúc giao thức yêu cầu chỉ một nguồn chính. Hai phía có thể xác nhận thay đổi mâu thuẫn.

~~~text
Network partition:
Nhóm A: Leader cũ L vẫn nhận WRITE từ client A
Nhóm B: Follower F được nâng leader, nhận WRITE từ client B

Hai “leader” ghi cho cùng dữ liệu -> cần cơ chế ngăn hoặc hòa giải xung đột.
~~~

### 11.3. Fencing/epoch/term

Một giao thức có thể gắn **term/epoch tăng đơn điệu** với quyền leader; bên nhận write/storage phải từ chối **owner cũ** sau khi nhận owner mới, theo cơ chế fencing có hiệu lực.

Chỉ “gửi tín hiệu bảo leader cũ dừng” không đủ vì node cũ **có thể chưa nhận tín hiệu** do chính lỗi mạng đang xảy ra.

### 11.4. Failover không đơn giản là đổi DNS

Cần:

- Chọn một replica có log/trạng thái phù hợp.
- Ngăn leader cũ tiếp tục commit trái phép.
- Cập nhật tuyến định tuyến client.
- Xử lý các request đang bay và timeout.
- Đảm bảo retry/idempotency cho thao tác có side effect.
- Rebuild những replica khác rồi phục hồi redundancy.

DNS/cache/client connection pooling có thể khiến kết nối tới leader cũ tồn tại một lúc; DB/protocol phải có cơ chế quyền ghi đúng, không chỉ trông chờ client cập nhật endpoint tức thì.

## 12. Consensus và replication không đồng nghĩa

**Replication** là duy trì nhiều bản sao dữ liệu/trạng thái. **Consensus** là bài toán đạt thỏa thuận về quyết định/thứ tự dưới một mô hình lỗi. Một số hệ dùng consensus như Raft hoặc Paxos để **chọn leader và sao chép log có điều kiện commit**, nhưng không phải mọi replication đều dùng consensus.

### 12.1. Ví dụ Raft ở mức tư duy

- Các node có **term** và leader.
- Leader đề xuất entry trong log.
- Entry được công nhận theo **quy tắc commit** gắn với một quorum và các điều kiện của thuật toán.
- Follower đồng bộ log theo quy tắc an toàn, kể cả sau khi bầu leader mới.

Không thể suy `quorum=2/3` đơn lẻ là đã cài xong Raft: còn cần **election restriction, log matching, term handling, persistence, apply** và nhiều invariant khác.

### 12.2. Majority intersect

Với 3 voter, hai majority có ít nhất một node chung. Với 5 voter, hai majority có ít nhất một node chung. Thuộc tính **giao nhau của quorum** là nền tảng để thuật toán dùng metadata, log và quy tắc an toàn giữ thứ tự; **giao nhau một mình không tự chứng minh mọi dữ liệu đã bền**.

### 12.3. Không tự xây consensus cho sản phẩm chỉ từ ví dụ học

Đây là chủ đề thuật toán phức tạp: đồng hồ, timeout, crash, retry, thay thành viên và đồng bộ đĩa đều quan trọng. Nên dùng DB/distributed store/coordination library được kiểm chứng theo yêu cầu thay vì tự viết giao thức leader/failover “vài dòng code”.

## 13. Quorum đọc/ghi: con số và những giả định

Trong một mô hình quorum replication có N replica:

- **W:** số replica phải xác nhận một write để write thành công.
- **R:** số replica phải tham gia một read.
- **N:** số replica trong tập replication đang xét.

Điều kiện thường gặp:

\[
R+W>N.
\]

Khi membership cố định, mọi tập R replica và W replica **giao nhau ít nhất một node**. Điều kiện \(W>N/2\) còn làm cho **hai tập write quorum** phải giao nhau.

### 13.1. Ví dụ N=3, W=2, R=2

~~~text
Replicas: A, B, C
Write nhận ACK từ A và B (W=2).
Read hỏi B và C (R=2).
Hai tập giao nhau tại B.
~~~

Nếu B giữ version mới, reader có quy tắc **so sánh version chính xác** và read thật sự chờ đủ responses, quorum có thể giúp phát hiện dữ liệu mới. Nhưng điều kiện giao nhau **không tự chứng minh** mọi thao tác đọc đều linearizable.

### 13.2. Điều gì còn thiếu trong phép cộng R+W?

- Replica ACK khi **nhận, ghi bền hay apply**?
- Membership có thay đổi giữa read và write không?
- Có **sloppy quorum** chấp nhận node thay thế ngoài tập replica dự kiến không?
- Có write **đồng thời** và quy tắc giải quyết xung đột đúng không?
- Version có theo **thứ tự logic** hay chỉ dựa vào clock có thể lệch?
- Reader có đợi đủ R response và chọn dữ liệu theo hợp đồng không?
- Failover/leader election có giữ những write đã commit không?

Vì vậy R+W>N là **điều kiện giao nhau**, không phải phép màu biến mọi DB thành strongly consistent.

### 13.3. Ví dụ N=5

| N | R | W | R+W>N? | Hai write quorum bắt buộc giao nhau? |
| ---: | ---: | ---: | --- | --- |
| 5 | 1 | 5 | Có | Có |
| 5 | 3 | 3 | Có | Có |
| 5 | 4 | 2 | Có | **Không** |
| 5 | 2 | 2 | Không | Không |

Với R=4 và W=2, read/write quorum giao nhau theo các tập tĩnh, nhưng hai write quorum gồm hai node mỗi tập có thể **rời nhau**. Nếu có nhiều writer không phối hợp, cần cơ chế khác để bảo vệ thứ tự và conflict.

### 13.4. Quorum và khả dụng

Với 3 voting nodes cần majority 2, khi 2 voter còn liên lạc và hoạt động, cluster **có thể** tiếp tục commit theo giao thức. Nếu chỉ còn 1, hệ thống thường từ chối write để bảo vệ safety.

Từ chối request có thể là **đúng về mặt tính nhất quán** dù phía client thấy giảm availability.

## 14. CAP: đánh đổi trong lúc mạng bị chia cắt

**CAP theorem** nghiên cứu hệ dữ liệu phân tán khi xảy ra **network partition**, với:

- **C (Consistency)** trong phát biểu CAP thường gắn với **linearizability** của thao tác.
- **A (Availability)** theo mô hình liên quan việc request tới node không hỏng nhận được phản hồi; không đơn thuần là uptime SLO.
- **P (Partition tolerance)** là xét khả năng giao tiếp có thể bị chia cắt trong hệ.

### 14.1. Vì sao không thể hứa mọi thứ trong partition?

~~~text
Client X -> Node A: WRITE score=95
Client Y -> Node B: READ score

A <--- mất liên lạc ---> B
~~~

Nếu B phải phục vụ read ngay mà không thể liên lạc A, B **không biết chắc** A đã commit write mới nào. Hệ thống phải xác định hành vi:

- Từ chối/trì hoãn request không thể đáp ứng một cam kết nhất quán mạnh.
- Hoặc trả bản có thể cũ/nhận các write xung đột, sau đó hòa giải theo quy tắc đã công bố.

### 14.2. Những ngộ nhận CAP

- Câu “chọn hai trong ba” là khẩu hiệu **thiếu ngữ cảnh**; phân tích hệ nhiều máy phải xét network partitions.
- **CAP Availability** khác với tỷ lệ uptime trong SLO của dịch vụ.
- Một hệ ưu tiên phản hồi khi partition vẫn có thể cung cấp consistency mạnh ở những trường hợp/đường đi khác.
- CAP **không tự trả lời** mọi bài toán latency bình thường, throughput, backup, giá hoặc triển khai.

### 14.3. Các đánh đổi nằm ngoài CAP

Đợi ACK của replica ở xa có thể tăng latency; async replication giảm chờ nhưng cho phép stale read. Những đánh đổi này còn có trong thời gian mạng bình thường, không thể tóm lược hoàn toàn bằng CAP.

## 15. Multi-leader replication và conflict

Trong mô hình **multi-leader**, nhiều node nhận write và phát cập nhật cho nhau, chẳng hạn phục vụ những vùng địa lý khác nhau hoặc ứng dụng cộng tác/offline.

~~~text
Region A: nickname="Lan"
Region B: nickname="Mai"
Hai thay đổi xảy ra đồng thời khi mất mạng.
Khi kết nối lại, phải có quy tắc giải quyết xung đột.
~~~

### 15.1. Last-write-wins (LWW)

Chọn giá trị gắn timestamp “muộn nhất” nghe đơn giản, nhưng:

- Đồng hồ hai máy có thể **lệch**.
- Timestamp không tự diễn đạt **quan hệ nhân quả**.
- Một ghi hợp lệ có thể bị loại dù có ý nghĩa nghiệp vụ.

LWW có thể phù hợp với một số field chấp nhận ghi đè; không nên tự áp cho **số dư, ghế cuối hoặc quyền sở hữu**.

### 15.2. Version vector và causal ordering

Một số giao thức dùng metadata giúp phân biệt version nào **phụ thuộc** version khác và hai cập nhật nào **đồng thời**. Nhận ra conflict chưa có nghĩa hệ biết **cách hòa giải nghiệp vụ**.

### 15.3. CRDT là gì?

**Conflict-free Replicated Data Types (CRDTs)** là nhóm cấu trúc dữ liệu dùng phép cập nhật/hợp nhất có thuộc tính đại số thích hợp để các replica hội tụ theo giả định giao thức. Một số set/counter có thể tổ chức như CRDT.

Nhưng CRDT **không tự giải quyết** mọi yêu cầu uniqueness, một ghế chỉ bán một lần, hay transaction nhiều tài khoản. Những bất biến đó có thể cần coordination hoặc thiết kế miền khác.

## 16. Leaderless replication và hòa giải phiên bản

Trong một mô hình **leaderless**, client/coordinator có thể gửi write tới nhiều replica, chờ đủ ACK theo chính sách; read có thể hỏi nhiều replica và hòa giải version.

Những kỹ thuật thường gặp:

- **Hinted handoff:** giữ tạm cập nhật để chuyển tới node mục tiêu khi phục hồi.
- **Read repair:** khi đọc phát hiện replica cũ rồi cập nhật.
- **Anti-entropy:** đồng bộ nền giữa các replica.
- **Version metadata:** timestamp, logical clock hoặc cấu trúc khác để xử lý conflict.

### 16.1. Khác phiên bản không nhất thiết là corruption

Replica A có write #8, replica B mới tới #7. Nếu hệ cho phép R thấp và W thấp, client có thể thấy hai kết quả khác nhau. Đó có thể là hành vi đã công bố của mô hình nhất quán yếu.

### 16.2. Đồng bộ không sửa được mọi sai lầm nghiệp vụ

Nếu hai replica cùng xác nhận một ghế cho hai khách và đã gửi email, việc hòa giải cuối cùng chọn một version không tự **thu hồi** email hoặc bù trừ giao dịch còn lại.

## 17. Đặt replica theo miền lỗi

**Fault domain** là tập thành phần có thể hỏng cùng nguyên nhân:

- Cùng host/ổ đĩa/nguồn điện.
- Cùng rack hoặc availability zone.
- Cùng region.
- Cùng bộ credential/quyền admin.
- Cùng lỗi triển khai logic/code.

### 17.1. Ba bản sao trên một máy chưa chịu được lỗi cả máy

Nếu ba bản sao cùng nằm trên một host, mất host có thể làm cả ba không sử dụng được. Muốn chịu được hỏng một host phải đặt trên **nhiều host độc lập** theo yêu cầu.

### 17.2. Giữa các zone và region

Replication cùng zone thường có độ trễ thấp nhưng không chịu mất toàn zone. Qua zone hoặc region giúp tách miền lỗi theo cấu hình, đổi lại là RTT, mạng, egress và chi phí vận hành.

**Ba replica ở ba region không bảo vệ khỏi lỗi logic đã replicate** hoặc một tài khoản quản trị bị chiếm quyền trên cả ba.

### 17.3. Majority qua nhiều region

Nếu ba voter ở ba region và cần majority hai, một region bị cô lập khỏi hai vùng còn lại thường **không thể tự commit** mà vẫn giữ quy tắc majority. Client cần được route tới nhóm có quorum hoặc chấp nhận từ chối write.

## 18. Read replicas giúp chia tải, không tạo công suất vô hạn

Giả sử leader phục vụ 12.000 read/s và 2.000 write/s. Thêm ba read replicas có thể chuyển một phần read tương thích consistency, nhưng:

- Replica cần CPU, RAM, I/O để **apply thay đổi**.
- Leader vẫn là nơi nhận write trong mô hình single-leader.
- Query nóng/cache miss có thể làm tải không đều.
- Mỗi replica tiêu tốn storage/băng thông/operations.
- Đọc follower có thể vi phạm read-your-writes khi lag.

### 18.1. Chia tải lý tưởng

Nếu 12.000 read/s chia đều cho ba replica:

\[
12\,000/3=4\,000 \text{ read/s/replica}.
\]

Đây là **giả định minh họa**, không phải kết quả benchmark. Trong thực tế request thường khác chi phí, không có bảo đảm load balancer chia công việc đều theo CPU.

### 18.2. Tăng replica không bảo đảm tăng throughput tuyến tính

Leader có chi phí tạo/gửi log; cache và query khác nhau; network có giới hạn. Phải đo read p99, lag, apply throughput và write impact sau khi mở rộng.

### 18.3. Đọc sau khi ghi

~~~text
POST /progress -> leader commit version 41
GET /progress -> follower chỉ apply đến version 40
~~~

Muốn đảm bảo read-your-writes cần **đọc leader**, chọn replica đã đạt version cần thiết, hoặc dùng consistency mode của DB có hợp đồng phù hợp. Không nên giải bằng sleep cố định rồi coi dữ liệu chắc chắn đã đồng bộ.

## 19. Khi nào cần sharding thay vì chỉ thêm replicas?

Replication tạo **nhiều bản sao của cùng dữ liệu trong một replication group**. Nếu tập dữ liệu vượt công suất một group hoặc write CPU/IOPS dồn vào một leader, cần cân nhắc **chia write và dung lượng thành nhiều shards**.

~~~text
Dataset 12 TB, một node chứa an toàn khoảng 4 TB

Replicate toàn bộ:
  mỗi replica vẫn cần khoảng 12 TB — chưa giải quyết capacity.

Shard thành 4 phần minh họa:
  shard A khoảng 3 TB
  shard B khoảng 3 TB
  shard C khoảng 3 TB
  shard D khoảng 3 TB
~~~

Các con số là ví dụ giả định. Dữ liệu thực có **index, metadata, replica overhead**, và có thể phân bố rất không đều.

### 19.1. Không giúp nếu mọi tải tới cùng key

Nếu mọi client cùng cập nhật một record `global_leaderboard`, chia theo hash của record ID vẫn đưa **toàn bộ write đó vào một shard**. Có thể cần tách/batch trạng thái, mô hình aggregation khác hoặc thay yêu cầu consistency.

### 19.2. Trước khi sharding

Hãy kiểm tra: query/index chưa tối ưu? Cache có giảm read? Read replica có đáp ứng? Scale-up còn hiệu quả? Thời gian I/O/lock mới là bottleneck? **Sharding sớm** làm truy vấn, migration và transaction khó hơn.

## 20. Ba chiến lược phân vùng dữ liệu thường gặp

### 20.1. Range partitioning

Chia theo khoảng khóa:

~~~text
Shard A: user_id 000000..099999
Shard B: user_id 100000..199999
Shard C: user_id 200000..299999
~~~

**Ưu điểm:** range query theo khóa có thể giới hạn vào một số shard. **Nhược điểm:** ID tăng tuần tự khiến phần lớn write mới dồn vào shard cuối.

### 20.2. Hash partitioning

Ánh xạ bằng hàm hash:

\[
\operatorname{shard}(k)=H(k)\bmod N.
\]

**Ưu điểm:** các key khác nhau có thể phân bố đều hơn khi hash phù hợp. **Nhược điểm:** truy vấn range theo key gốc thường phải đọc nhiều shard; đổi N có thể làm **nhiều key đổi nơi**.

### 20.3. Directory/lookup partitioning

Metadata lưu key/tenant → shard:

~~~text
tenant-01 -> shard-A
tenant-02 -> shard-C
tenant-03 -> shard-B
~~~

**Ưu điểm:** dễ di chuyển một tenant cụ thể, kiểm soát placement/locality. **Nhược điểm:** cần metadata đáng tin, version, cache invalidation và giao thức cutover khi thay đổi mapping.

### 20.4. Bảng tổng hợp

| Yêu cầu | Range | Hash | Directory |
| --- | --- | --- | --- |
| Query khoảng khóa | Có thể tốt | Thường nhiều shard | Phụ thuộc mapping |
| Phân phối nhiều key khác nhau | Phụ thuộc khóa | Có thể tốt | Phụ thuộc placement |
| Thêm/bớt node | Cần di chuyển range | Modulo có thể đổi nhiều key | Di chuyển mapping và dữ liệu |
| Chỉ định riêng tenant lớn | Có thể khó | Không tự xử lý | Dễ theo chính sách |
| Metadata định tuyến | Ranh giới range | Hash algorithm và N | Bảng mapping có version |

## 21. Chọn shard key theo workload

Shard key quyết định dữ liệu nào được đặt chung, loại query nào chỉ đi **một shard** và loại nào phải **fan-out**. Những tiêu chí quan trọng:

- **Cardinality:** có đủ giá trị khác nhau không?
- **Distribution:** những key có đồng đều theo byte/ghi/đọc không?
- **Stability:** key có thể đổi sau khi tạo record không?
- **Query locality:** ứng dụng có biết key trong request không?
- **Transaction boundary:** record cần cập nhật cùng nhau có nằm chung shard được không?
- **Tenancy:** dữ liệu theo tổ chức có cần được quản lý/di chuyển riêng không?
- **Growth:** key/tenant nào có khả năng thành hotspot?

### 21.1. Ví dụ sharding tiến độ theo user_id

Đa số request:

~~~sql
SELECT * FROM progress WHERE user_id = ?;
UPDATE progress
SET score = ?
WHERE user_id = ? AND lesson_id = ?;
~~~

Shard theo `user_id` giúp các record của một user **cùng shard**, giảm nhu cầu transaction xuyên shard khi update tiến độ user đó.

### 21.2. Đổi lại: thống kê toàn khóa học

Query “có bao nhiêu học viên đã hoàn thành lesson X?” có thể phải **quét/tổng hợp trên mọi shard** hoặc dựa vào một pipeline analytics riêng. Không thể tự suy query theo `lesson_id` được route một shard khi shard key là `user_id`.

### 21.3. Tenant_id trong SaaS

Sharding theo `tenant_id` có thể giúp dữ liệu/transaction trong một tổ chức đi cùng nơi, đồng thời hỗ trợ yêu cầu residency hoặc di chuyển tenant. Nhưng một tenant rất lớn vẫn có thể vượt giới hạn một shard, cần subpartition hoặc placement khác.

### 21.4. Khóa tăng tuần tự và hotspot

Với range theo timestamp hoặc auto-increment ID, write hiện tại có thể dồn vào cuối range. Nếu truy vấn cần chia theo thời gian để retention, có thể **partition theo thời gian rồi chia phụ theo hash/key** tùy khả năng engine.

## 22. Skew và hotspot: bốn shard không có nghĩa bốn lần công suất

~~~text
Tải request/giây theo shard:
Shard A:  4%
Shard B:  6%
Shard C: 85%  <- hotspot
Shard D:  5%
~~~

Đặt thêm node cho shard D không giảm nghẽn C. Cần phân biệt:

- **Data skew:** byte/record tập trung một nơi.
- **Read skew:** một key/tenant bị đọc quá nhiều.
- **Write skew:** nhiều cập nhật cùng một nơi, gây contention.
- **Temporal skew:** điểm nóng dịch chuyển theo giờ/ngày.

### 22.1. Cách xử lý tương ứng

- Read hotspot: cache, read replicas, giới hạn request khi cần.
- Write hotspot: batching, sharded counters/aggregation nếu bất biến cho phép, thay key hoặc đường ghi.
- Một tenant lớn: chuyển tenant sang hardware riêng, subshard theo workload.
- Skew theo thời gian: phân vùng thời gian kết hợp secondary hash.
- Quá tải theo CPU/DB lock: tối ưu query/transaction trước khi thêm máy.

### 22.2. Salting cũng làm query phức tạp

Thêm salt/bucket vào một key nóng giúp tách nhiều write, nhưng query theo key gốc phải **đọc và gộp nhiều bucket**. Nếu cần uniqueness hoặc transaction mạnh cho toàn key, kỹ thuật này có thể gây thêm coordination.

## 23. Consistent hashing và virtual shards

Với `H(key) % N`, khi đổi N từ 3 sang 4, **nhiều key có thể đổi shard**. **Consistent hashing** dùng một vòng không gian hash để node/vnode đại diện cho các vị trí; key được ánh xạ theo vị trí tương đối trên vòng.

~~~text
Hash ring minh họa:
... Node A --- keys --- Node B --- keys --- Node C ...

Thêm Node D vào giữa A và B:
Một khoảng key từ owner cũ chuyển tới D,
không buộc mọi key được định tuyến lại.
~~~

### 23.1. Không cam kết phân bố hoàn hảo

Khoảng hash giữa node có thể không đồng đều; một key nóng vẫn là một key nóng. **Virtual nodes (vnodes)** và placement theo trọng số công suất có thể làm việc phân bổ/rebalancing mềm dẻo hơn.

### 23.2. Shard logic khác máy vật lý

Một logical shard/bucket có thể có nhiều replicas trên các physical nodes. Nhờ tách **key → logical shard** khỏi **logical shard → physical placement**, việc chuyển máy dễ hơn mà không cần thay hàm tính bucket.

### 23.3. Router cần metadata version

Nếu client vẫn dùng routing map cũ trong lúc di chuyển shard, nó có thể gửi ghi tới owner cũ. Hệ cần một giao thức **redirect, epoch, fencing hoặc forwarding có điều kiện**, không chỉ đổi một dictionary mapping trong RAM rồi hy vọng mọi client cập nhật ngay.

## 24. Python: định tuyến key tới bucket một cách ổn định

Hàm built-in `hash()` của Python **không thích hợp làm routing bền qua các process/phiên**, vì hash chuỗi có thể bị randomize. Ta dùng SHA-256 trên UTF-8 theo quy tắc định trước:

~~~python
import hashlib


def stable_bucket(key: str, count: int) -> int:
    if not isinstance(key, str) or not key:
        raise ValueError("key phải là chuỗi không rỗng")
    if type(count) is not int or count <= 0:
        raise ValueError("count phải là số nguyên dương")

    digest = hashlib.sha256(key.encode("utf-8")).digest()
    number = int.from_bytes(digest[:8], "big")
    return number % count


users = ["SV001", "SV002", "SV003", "SV004", "SV005"]
route = {user: stable_bucket(user, 16) for user in users}
assert len(route) == len(users)
assert all(0 <= bucket < 16 for bucket in route.values())
assert stable_bucket("SV001", 16) == stable_bucket("SV001", 16)
~~~

### 24.1. Tách bucket khỏi máy

~~~text
Logical buckets 00..03 -> node A
Logical buckets 04..07 -> node B
Logical buckets 08..11 -> node C
Logical buckets 12..15 -> node D
~~~

Khi thêm node E, có thể di chuyển một số **bucket** sang E mà không thay kết quả của `stable_bucket(user, 16)`. Đây là mô hình logic, chưa có network, replication hoặc transaction.

### 24.2. Quy tắc hash cũng cần version

Nếu phiên bản cũ hash chuỗi `SV001` còn bản mới chuyển thành chữ thường trước hash, key có thể đổi bucket. Cần ghi rõ normalization, encoding và version của mapping, không đổi âm thầm khi đã có dữ liệu sản xuất.

### 24.3. Hash tốt không đảm bảo workload cân

Năm key trong 16 bucket có thể trùng bucket. Hơn nữa một key có 1 triệu request/s và bốn key mỗi key 1 request/s vẫn tạo hotspot, dù hash phân bố **key count** hợp lý.

## 25. Rebalancing: chuyển shard khi thêm hoặc bỏ máy

Khi một node quá tải hoặc cần thêm node, hệ thống có thể **chuyển quyền quản lý một số shard**. Công việc không chỉ là copy dữ liệu:

~~~mermaid
flowchart TD
    A["Source đang phục vụ shard S"] --> B["Copy snapshot nhất quán tới target"]
    B --> C["Stream/replay thay đổi từ log position"]
    C --> D["Bắt kịp và kiểm tra invariant/checksum"]
    D --> E["Cutover owner theo epoch/metadata"]
    E --> F["Client route sang owner mới"]
    F --> G["Theo dõi, làm sạch source khi an toàn"]
~~~

### 25.1. Tại sao copy snapshot chưa đủ?

Trong lúc target copy 100 GB dữ liệu, source có thể nhận thêm hàng nghìn write. Nếu target chỉ có snapshot ban đầu, nó **thiếu write xảy ra trong thời gian copy**.

Một cách phổ biến là **snapshot tại log offset K**, sau đó **replay log sau K** cho tới khi bắt kịp. Phải xác định bản sao nào có quyền commit trong từng pha.

### 25.2. Cutover không chỉ là sửa một trường owner

Khi đổi owner:

- Ghi nào đang bay tới owner cũ?
- Router/client cũ có thể tiếp tục gửi write không?
- Có được phép đọc từ target trước khi apply đủ log không?
- Ai là nguồn sự thật khi cần rollback?
- Nếu metadata update thành công nhưng target crash thì làm gì?

Thường cần **epoch/generation, fencing, protocol chuyển quyền và trạng thái rollback**.

### 25.3. Không xóa source ngay sau cutover

Giữ source theo chính sách cho tới khi đối soát dữ liệu, giao thức rollback/retention và backup đã được xác minh. Tuy nhiên source cũ phải **không còn được nhận ghi trái phép**.

### 25.4. Mục tiêu của rebalancing

Rebalance có thể nhằm cân:

- Byte dữ liệu.
- IOPS hoặc write/s.
- CPU và cache miss.
- Network traffic.
- Mức ưu tiên của tenant.
- Fault-domain placement và redundancy.

Phân đều **số lượng shard** không chắc đã phân đều **tải thực tế**.

## 26. Hai cách chuyển shard và rủi ro dual-write

Rebalancing có nhiều giao thức, tùy mức downtime và consistency mà ứng dụng chấp nhận.

### 26.1. Dừng ghi ngắn để chuyển quyền

Với một shard có thể tạm dừng ghi:

1. Đánh dấu shard **đang chuyển**.
2. Dừng hoặc xếp hàng những write mới trong phạm vi shard.
3. Copy dữ liệu và áp dụng phần chênh nếu có.
4. Đối chiếu số record, version, log position và bất biến.
5. Chuyển owner bằng metadata có epoch/fencing.
6. Mở write ở owner mới; router chuyển hướng.

Phương án này có thể dễ suy luận hơn một migration hoàn toàn không dừng, nhưng có **khoảng gián đoạn write**.

### 26.2. Chuyển trực tuyến với catch-up

~~~text
Phase A: source vẫn là writer duy nhất; target copy snapshot.
Phase B: source ship log; target replay các thay đổi.
Phase C: target bắt kịp log source, chuẩn bị cutover.
Phase D: chuyển owner bằng epoch/giao thức có fencing.
Phase E: target là owner; source từ chối write trái phép.
~~~

**Không để source và target cùng tự xác nhận những write mâu thuẫn** nếu chưa có giao thức multi-writer giải quyết đúng.

### 26.3. Dual-write có thể thất bại một nửa

~~~text
Client ghi source thành công
Client ghi target thất bại
Client timeout rồi retry
~~~

Hai nơi đã **lệch dữ liệu**. Nếu thiếu idempotency và version, retry có thể ghi trùng hoặc ghi đè. Chỉ dùng dual-write khi có **giao thức reconciliation, idempotency và commit** được thiết kế rõ, không phải “gọi hai API trong cùng một hàm”.

### 26.4. Đối soát sau migration

- Count theo range/bucket, không chỉ tổng count.
- Checksum/hash trên dữ liệu đã chuẩn hóa cùng schema version.
- Log position và số entry đã apply.
- Bất biến như tổng số dư, uniqueness, số đăng ký.
- Sampling key nóng, record vừa sửa.

Hai shard có **cùng số row** chưa chắc **cùng dữ liệu**.

### 26.5. Request đang bay qua thời điểm cutover

Một request gửi tới owner cũ trước cutover nhưng timeout sau cutover có thể được retry tới owner mới. Hợp đồng cần **request ID, cách tra commit status, epoch và retry an toàn**, không xác nhận thao tác nghiệp vụ hai lần.

## 27. Mỗi shard có nhiều replica: kết hợp hai kỹ thuật

~~~mermaid
flowchart TD
    C["Client/API"] --> R["Shard router: key -> shard"]
    R --> S1["Shard 1 leader"]
    R --> S2["Shard 2 leader"]
    R --> S3["Shard 3 leader"]
    S1 --> F1["Shard 1 follower"]
    S2 --> F2["Shard 2 follower"]
    S3 --> F3["Shard 3 follower"]
~~~

Mỗi shard quản lý **một phần tập key**; các replica trong shard đó quản lý **cùng phần key** tại các thời điểm đồng bộ khác nhau.

### 27.1. Placement minh họa

| Shard | Phần key | Replica trên node |
| --- | --- | --- |
| S1 | Bucket 00–03 | A, D, G |
| S2 | Bucket 04–07 | B, E, H |
| S3 | Bucket 08–11 | C, F, I |

Muốn chịu lỗi một host thì các replica của shard phải đặt trên **nhiều host độc lập**. Placement còn cần cân tải CPU/IOPS giữa node, không chỉ đếm số shard.

### 27.2. Hai nhóm metadata

1. **Shard routing:** key/bucket thuộc logical shard nào?
2. **Replica placement/leadership:** shard có những replica nào, leader hiện tại là ai, term/log tới đâu?

Chuyển một follower sang máy khác không nhất thiết thay hàm key → shard. Thay owner của shard là thay đổi khác về quyền commit và định tuyến.

### 27.3. Một máy có thể liên quan nhiều shard

Nếu node A chứa leader S1 và follower S2, lỗi node A ảnh hưởng **hai shard** theo các mức độ khác nhau. Phân tích fault tolerance phải theo **từng replication group**.

### 27.4. Mỗi shard có nhóm consensus riêng

Một số hệ dùng mỗi shard một consensus group, có term, log, leader, membership độc lập. Nhiều group làm tăng overhead heartbeat, metadata, election và scheduling. Không mặc nhiên có một quorum toàn cluster chịu trách nhiệm commit mọi shard.

## 28. Truy vấn một shard và truy vấn nhiều shard

### 28.1. Single-shard query

Nếu shard theo user ID:

~~~sql
SELECT lesson_id, score
FROM progress
WHERE user_id = ?;
~~~

Router xác định đúng shard và query tới **một shard**; việc đặt index và dữ liệu theo user tăng locality khi workload phù hợp.

### 28.2. Scatter–gather

Nếu cần đếm toàn bộ học viên đã hoàn thành từng bài:

~~~sql
SELECT lesson_id, COUNT(*)
FROM progress
WHERE completed = 1
GROUP BY lesson_id;
~~~

và dữ liệu chia theo user, coordinator có thể:

1. Gửi subquery tới mọi shard (**scatter**).
2. Mỗi shard tính partial aggregate.
3. Nhận response và cộng kết quả (**gather**).
4. Xử lý shard chậm/lỗi và điều kiện snapshot nhất quán.

### 28.3. Fan-out làm độ trễ phần đuôi khó kiểm soát

Nếu request phải đợi **tất cả 20 shard**, latency chịu ảnh hưởng shard chậm nhất và overhead gộp. “Mỗi shard có 1/20 data” **không suy ra** một aggregate toàn cluster nhanh gấp 20 lần.

### 28.4. Secondary index toàn cục

Nếu thường tìm theo lesson ID nhưng shard theo user ID, có thể cần:

- Global secondary index/registry.
- Materialized read model cập nhật qua CDC/event.
- Analytics store riêng.

Mỗi giải pháp phải định nghĩa **độ trễ cập nhật index, repair, duplicate, consistency và backup**.

### 28.5. Snapshot nhất quán xuyên shard

Một báo cáo đọc shard A ở thời điểm t1, shard B ở t2 có thể kết hợp dữ liệu **không cùng mốc**. Nếu báo cáo cần consistent global snapshot, phải dùng giao thức isolation/snapshot xuyên shard hoặc watermark theo thiết kế hệ.

## 29. Transaction xuyên shard là bài toán riêng

Ví dụ ví điện tử A nằm ở shard 1, B ở shard 2. Chuyển 50 đơn vị cần:

- Trừ A đúng 50.
- Cộng B đúng 50.
- Không báo chuyển thành công khi chỉ một nửa thao tác được commit.

Hai transaction độc lập không đủ:

~~~text
Shard 1: trừ A 50, COMMIT thành công
Shard 2: cộng B 50, lỗi mạng / ROLLBACK
Kết quả: tiền đã rời A nhưng chưa tới B
~~~

### 29.1. Two-Phase Commit (2PC) ở mức khái niệm

Một **coordinator** có thể tổ chức giao dịch gồm:

1. **Prepare:** các participant kiểm tra/ghi thông tin chuẩn bị và hứa có thể thực hiện commit hoặc abort theo giao thức.
2. **Commit/abort:** coordinator quyết định; participants làm theo và khôi phục quyết định nếu gặp sự cố.

~~~mermaid
sequenceDiagram
    participant C as Coordinator
    participant A as Shard A
    participant B as Shard B
    C->>A: PREPARE(T)
    C->>B: PREPARE(T)
    A-->>C: READY
    B-->>C: READY
    C->>A: COMMIT(T)
    C->>B: COMMIT(T)
    A-->>C: ACK
    B-->>C: ACK
~~~

Đây chỉ là nhánh **thành công** để minh họa. 2PC thực còn cần durable log, retry, recovery, xử lý participant crash/timeout và trường hợp prepared nhưng chưa biết quyết định.

### 29.2. Chi phí và giới hạn

- Thêm round trips và độ trễ.
- Có thể giữ locks/tài nguyên khi prepared.
- 2PC cổ điển có thể **block** nếu coordinator không sẵn sàng tại giai đoạn nhạy cảm.
- Cần phân biệt transaction manager của DB với một coordinator do ứng dụng tự viết.

Một số distributed DB cung cấp transaction đa shard, nhưng **không mặc định mọi hệ nhiều node đều hỗ trợ cùng tính chất isolation**.

### 29.3. Co-location giúp tránh phối hợp

Nếu phần lớn transaction chỉ liên quan một user/tenant, shard theo user/tenant có thể giữ những record cần cập nhật cùng nhau ở **một shard**, giảm nhu cầu 2PC. Nhưng giao dịch chuyển tiền giữa hai user khác shard vẫn cần thiết kế tương ứng.

## 30. Saga và workflow có thể bù trừ

Nếu một giao dịch nghiệp vụ đi qua nhiều dịch vụ không có transaction toàn cục, **Saga** chia nó thành các bước commit cục bộ và hành động **compensating** theo chính sách.

~~~text
Reserve seat -> Charge card -> Create itinerary

Nếu Create itinerary thất bại:
    Refund/void charge nếu được
    Release seat
    Ghi rõ trạng thái lỗi/đang bù trừ
~~~

### 30.1. Compensation không đồng nghĩa rollback nguyên tử

Một email đã gửi **không thể rút về hoàn toàn**. Hoàn tiền có thể mất thời gian hoặc cũng thất bại. Workflow cần trạng thái trung gian, **retry/idempotency và giám sát** thay vì hứa mọi bước đồng thời biến mất khi lỗi.

### 30.2. Transactional outbox

Trong một service, có thể ghi **outbox event cùng DB transaction** với thay đổi nghiệp vụ. Worker publish event sau commit; consumer phải xử lý **duplicate** theo ID vì một event có thể được gửi lại.

Outbox giúp đối phó “DB commit rồi publish lỗi”, nhưng **không tự biến** hai service thành một transaction distributed exactly-once.

### 30.3. Khi nào Saga phù hợp?

Khi các bước có thể bù trừ một cách **có nghĩa nghiệp vụ** và chấp nhận trạng thái tạm thời. Những bất biến đòi atomicity mạnh như **không tạo hay mất số dư tiền** cần một mô hình kế toán và giao thức an toàn, không được thay bằng vài lệnh “refund nếu có lỗi”.

## 31. Uniqueness và khóa ngoại trên nhiều shard

Một DB single-node có thể dùng:

~~~sql
UNIQUE(email)
FOREIGN KEY (course_id) REFERENCES courses(course_id)
~~~

Khi shard theo user ID, hai user có cùng email có thể nằm **hai shard khác nhau**. Một unique constraint chỉ được áp ở từng shard **không làm email unique toàn cluster**.

### 31.1. Cách xử lý uniqueness

- Chọn shard key là trường cần uniqueness nếu hợp workload và toàn bộ writer route đúng.
- Dùng **global unique registry/index** với giao thức cập nhật nguyên tử.
- Dùng distributed DB cung cấp **global constraints** được hỗ trợ.
- Nếu nghiệp vụ chỉ cần unique **trong tenant**, có thể đặt phạm vi constraint tại tenant tương ứng.

### 31.2. Foreign key xuyên shard

Một enrollment ở shard A tham chiếu course ở shard B. Một số hệ không thực thi foreign key xuyên shard, ứng dụng phải có transaction/validation hoặc thiết kế dữ liệu lại. Không thể mặc định FK trong SQL schema được kiểm tra toàn cluster nếu DBMS chỉ kiểm tra tại local shard.

### 31.3. ID toàn cục

UUID, ID có timestamp và bộ đếm cấp phát tập trung đều có đánh đổi về:

- Tính duy nhất theo giả định.
- Thứ tự và locality của index.
- Phụ thuộc clock.
- Khôi phục khi node restart.
- Trùng node ID hoặc partition của dịch vụ cấp ID.

Một ID duy nhất **không tự đồng nghĩa có thứ tự thời gian thực tuyệt đối**.

## 32. Cache, replica và dữ liệu nóng/lạnh

Không phải mọi read cần chạm DB:

~~~text
Client
  -> CDN/edge cache cho ảnh và bài đọc tĩnh
  -> Application cache cho metadata phù hợp
  -> Read replica cho query cho phép stale
  -> Leader/quorum read cho thao tác cần dữ liệu mới
~~~

### 32.1. Cache có thể giảm tải trước khi sharding

Một danh sách bài học ít đổi nhưng được đọc hàng triệu lần có thể phục vụ tốt bằng cache với **TTL/version/invalidation** được thiết kế rõ, giúp DB tập trung cho ghi và query khác.

### 32.2. Cache invalidation là bài toán nhất quán

Giả sử giáo viên sửa đáp án, leader đã commit nhưng cache và follower còn bản cũ. Cần hỏi:

- Ai là source of truth?
- Cache có thể trễ bao lâu?
- Sau ghi có cần đọc được version mới?
- Cache nhận invalidation bằng event nào, nếu event mất thì sao?

Không dùng cache cũ để quyết định **quyền cấp phép, thanh toán hoặc bán chỗ cuối** nếu không có bước xác minh mạnh tại thời điểm commit.

### 32.3. Cache không phải backup

Cache thường được phép eviction và không cam kết durability. Read replica mới nhất cũng có thể **sao chép luôn thao tác xóa nhầm**. Backup là cơ chế riêng với retention/recovery.

## 33. Công suất: một ví dụ định lượng có giả định

Giả sử:

- Có 60.000 read/s, 6.000 write/s.
- Mỗi node **lý tưởng** xử lý tối đa 12.000 read/s hoặc 2.000 write/s trong loại tải đang xét.
- Bỏ qua overhead replication, coordination, skew và failure headroom **chỉ để minh họa**.

### 33.1. Read replicas

Nếu write vẫn do một leader xử lý, leader chịu **6.000 write/s**, vượt giới hạn ví dụ 2.000 write/s. Thêm read replica không xóa nghẽn writer này.

### 33.2. Sharding write

Nếu chia đều write cho bốn shards:

\[
6\,000/4=1\,500\text{ write/s/shard}.
\]

Như vậy tải ghi trung bình thấp hơn giới hạn giả định 2.000 write/s, **trước khi tính overhead và dự phòng**.

### 33.3. Phân chia read

Nếu 60.000 read/s chia đều cho sáu nơi phục vụ read:

\[
60\,000/6=10\,000\text{ read/s/node}.
\]

Nhưng một node vừa apply log vừa đọc, và một số query có thể đắt hơn nhiều. Đây **không phải phép tính sizing production**, chỉ chỉ ra rằng số replicas phục vụ read và số shards phục vụ write có hai mục tiêu khác nhau.

### 33.4. Headroom cho lỗi node

Một cluster chạy 100% công suất khi đủ mọi node sẽ không còn headroom khi một node mất và tải phải chuyển đi. Khi lập kế hoạch capacity nên tính **N+1 failure, p99, compaction, backup, rebalancing và giờ cao điểm** theo tình huống.

### 33.5. Amplification do replication

Với mỗi logical write được nhân bản thành ba bản sao, tổng byte ghi và network traffic có thể lớn hơn ghi một bản. Mức **write amplification** thực tùy engine, compression, index/WAL và protocol; không nên mặc định cứ 3 replicas là mọi resource tăng đúng hệ số 3.

## 34. Quan sát hệ phân tán: metric phải có ngữ nghĩa

| Metric | Câu hỏi |
| --- | --- |
| Replica apply lag / commit lag | Bản sao trễ bao nhiêu theo log/time/transaction? |
| Leader change / election count | Hệ có thường xuyên đổi leader, làm request gián đoạn? |
| Quorum unavailable | Shard nào thiếu đủ voter để commit? |
| Per-shard storage bytes | Shard nào lệch dung lượng? |
| Per-shard write/read QPS | Hotspot do key hay placement? |
| Per-shard CPU/IOPS | Tải có thật được phân đều? |
| Routing stale/redirect rate | Client có dùng mapping cũ sau cutover? |
| Cross-shard query fan-out | Query gọi bao nhiêu shard và đợi ai? |
| Conflict/merge rate | Có multi-writer conflict đang bị hòa giải? |
| Transaction abort/retry | Coordination có trở thành bottleneck? |
| RPO/RTO thực nghiệm | Khi failover/restore mất thời gian và dữ liệu bao nhiêu? |
| Restore verification | Có phục hồi được dữ liệu và bất biến không? |

### 34.1. Chỉ số trung bình che giấu hotspot

Một biểu đồ CPU trung bình toàn cluster 40% không chứng minh shard C chưa bão hòa. Cần xem **per-shard, per-node, per-tenant** và phần đuôi latency.

### 34.2. Replica lag phải nói rõ mốc

“Lag=0” theo log **received offset** chưa chắc đồng nghĩa follower đã apply và query được. Khi theo dõi consistency, dùng metric tương ứng với **hành vi client được hứa**.

### 34.3. Tracing theo request ID

Một request đi qua gateway, shard router, leader, follower và DB transaction. Tracing có thể giúp xác định thời gian nằm ở **routing, network, lock, replica wait, coordination hay application processing**.

### 34.4. Đo sau rebalancing

Đừng dừng tại “đã chuyển 10 shard”. Phải xác nhận tải/latency mới cải thiện, replica đủ số lượng, không còn routing stale bất thường, log bắt kịp và backup/restore vẫn hợp lệ.

## 35. Lập kế hoạch tính sẵn sàng và khôi phục

Ba mục tiêu thường liên quan nhưng độc lập:

1. **Availability**: hệ phản hồi những request nào trong lỗi?
2. **Durability/RPO**: sau lỗi có thể mất những write đã xác nhận nào?
3. **RTO**: phục vụ lại bao lâu sau sự cố?

### 35.1. Mất một follower

Nếu leader và đủ replica/quorum còn hoạt động, hệ có thể vẫn ghi được theo protocol; read capacity có thể giảm, và **redundancy thấp** cho tới khi follower được rebuild.

### 35.2. Mất leader

Cần bầu/chọn leader mới, fencing leader cũ, cập nhật routing, xử lý write chưa commit và phục hồi replica count. Latency/khả dụng có thể biến động trong quá trình.

### 35.3. Mất toàn zone

Nếu mọi replica của một shard cùng zone, shard đó có thể không phục vụ được. Placement **qua zone** giúp chịu lỗi zone khi số lượng bản sao/quorum và tuyến mạng phù hợp.

### 35.4. Xóa nhầm dữ liệu

Replication có thể truyền lệnh xóa tới tất cả bản sao. Cần **backup/PITR hoặc versioning/retention** theo hợp đồng; failover đơn thuần không khôi phục được thời điểm trước khi xóa.

### 35.5. Giả lập lỗi có kiểm soát

Trên môi trường thử nghiệm phù hợp, nên kiểm tra:

- Kill leader/follower.
- Network partition và reconnect.
- Replica lag lớn do I/O chậm.
- Commit timeout nhưng thực chất đã thành công.
- Migration giữa lúc có write.
- Restore từ backup vào môi trường độc lập.

**Không thử failover phá dữ liệu trực tiếp trên sản xuất** nếu không có phê duyệt, rollback và biện pháp giảm rủi ro phù hợp.

## 36. Case study A — Nền tảng học tập tăng từ 1 máy lên nhiều máy

Giả sử nền tảng có các loại dữ liệu:

| Loại dữ liệu | Mẫu truy cập | Tính nhất quán cần cân nhắc |
| --- | --- | --- |
| Danh sách khóa học công khai | Rất nhiều read, ít write | Có thể chấp nhận cũ trong khoảng ngắn có giới hạn |
| Tiến độ từng học viên | Read/write theo user | Read-your-writes khi học viên vừa hoàn thành bài |
| Đăng ký lớp có giới hạn chỗ | Nhiều người cùng tranh suất cuối | Bất biến không bán vượt sức chứa |
| Bài nộp và video | Object lớn, tải nhiều | Integrity, quyền, metadata nhất quán ở điểm công bố |
| Báo cáo analytics | Quét trên nhiều user | Có thể là pipeline chậm cập nhật nếu hợp đồng cho phép |

### 36.1. Giai đoạn 1 — Một DB mạnh và schema đúng

Trước khi thêm shard:

- Xác định query nào chậm, tạo index có căn cứ.
- Dùng transaction/constraint cho đăng ký lớp.
- Thiết lập backup/restore có thể kiểm chứng.
- Đo read/write throughput, DB CPU, I/O và p99.
- Có thể scale-up hoặc cải thiện batch/caching.

Nếu bottleneck nằm ở query thiếu index, chia dữ liệu sang nhiều máy chỉ làm lỗi query **phân tán trên nhiều nơi**.

### 36.2. Giai đoạn 2 — Read replicas và cache

Các lượt đọc catalog có thể dùng cache hoặc replica nếu **độ cũ chấp nhận được**. Sau khi người dùng lưu progress, request đọc ngay có thể route tới leader hoặc replica đạt commit position phù hợp.

**Không chuyển tất cả read tới follower** nếu các read đó quyết định ai được đăng ký suất cuối hoặc dùng dữ liệu bắt buộc mới nhất.

### 36.3. Giai đoạn 3 — Sharding progress theo user

Nếu write/capacity vượt một replication group và workload chủ yếu theo user:

~~~text
stable hash(user_id) -> logical bucket -> progress shard

Shard 0: progress của một nhóm user
Shard 1: progress của nhóm user khác
Shard 2: ...
~~~

Mỗi shard có thể được replicate theo fault domains. Query tiến độ một user thường route một shard; báo cáo toàn bộ lesson cần scatter–gather hoặc analytics pipeline.

### 36.4. Giai đoạn 4 — Phân biệt đăng ký lớp với progress

Nếu tất cả học viên đăng ký **một lớp còn một chỗ**, shard progress theo user không giải được contention trên **lớp đó**. Enrollment/capacity cần source of truth với **conditional update và unique/transaction** bảo vệ bất biến, có thể đặt theo course ID hoặc mô hình khác.

Đây là ví dụ vì sao **mỗi loại dữ liệu có mẫu tải và ranh giới nhất quán riêng**.

### 36.5. Giai đoạn 5 — Đo trước và sau

Sau thay đổi, cần xem:

- Latency của read catalog và progress.
- Replica apply lag và tỷ lệ read stale.
- Per-shard CPU/bytes/write QPS.
- Enrollment conflicts/retries và số lần vi phạm bất biến (mục tiêu bằng 0).
- Tác động của mất một node/zone, RTO/RPO.
- Tổng chi phí và khối lượng vận hành.

## 37. Case study B — Marketplace với một sản phẩm cuối cùng

Một sản phẩm chỉ còn **1 đơn vị**, có 20.000 request đặt hàng gần đồng thời.

### 37.1. Sai lầm: replicate rồi cho mọi replica tự bán

~~~text
Replica A: stock=1 -> xác nhận Order A -> stock=0
Replica B: stock=1 -> xác nhận Order B -> stock=0
Mạng chưa đồng bộ; cả hai đã gửi success.
~~~

Khi hai replica hòa giải về một `stock=0`, không tự giải quyết được hai **xác nhận nghiệp vụ**. Đây là vấn đề **bất biến** chứ không phải chỉ lựa chọn thuật toán merge.

### 37.2. Thiết kế cần điểm commit duy nhất theo sản phẩm

Một khả năng:

- Mọi lệnh đặt sản phẩm đi tới **owner/transaction coordinator phù hợp**.
- Chỉ trừ stock nếu stock > 0 theo cơ chế dữ liệu nguyên tử và bền vững.
- Ghi reservation/order cùng transaction nếu nằm trong cùng phạm vi.
- Có **idempotency key** để client retry không tạo đơn mới.
- Replicate kết quả theo policy, đọc trạng thái theo consistency đã cam kết.

Nếu load dồn vào **một SKU duy nhất**, sharding theo SKU không chia được lượng ghi trên SKU ấy. Cần điều tiết/queue, giảm tranh chấp, hoặc thay mô hình nghiệp vụ như giữ chỗ có thời hạn, nhưng vẫn phải bảo vệ invariant.

### 37.3. Timeout sau commit

Client có thể mất response sau khi DB đã commit. Thử lại phải có cách **tra kết quả request ID**, không tự coi timeout là chắc chắn chưa đặt hàng.

### 37.4. Bản sao để làm gì?

Replica có thể giúp đọc catalog/trạng thái nếu consistency cho phép, failover và tăng khả dụng theo protocol. Nó không cho phép **hai leader độc lập cùng bán suất cuối** mà không có cơ chế conflict/coordination đúng.

## 38. Case study C — Dịch vụ đa vùng địa lý

Một dịch vụ có người dùng ở Hà Nội, Singapore và Frankfurt. Tổ chức muốn latency đọc thấp ở từng vùng nhưng dữ liệu tài khoản có yêu cầu nhất quán.

### 38.1. Đặt replica gần người đọc

Read replica ở nhiều region có thể giảm RTT của đọc **nếu** dữ liệu đã tới bản sao và query được phục vụ địa phương. Nếu mọi write phải đến leader ở một region, write latency từ region xa vẫn chịu đường mạng.

### 38.2. Đồng bộ liên vùng

Nếu buộc đợi majority qua nhiều region cho mọi write, latency có thể tăng. Nếu chuyển sang async cross-region, cần chấp nhận **lag và RPO** theo contract.

**Không thể suy** cùng một cấu hình vừa có write latency thấp nhất ở mọi region, vừa luôn khả dụng khi mất một nửa mạng, vừa linearizable cho mọi thao tác.

### 38.3. Data residency

Nếu hợp đồng yêu cầu dữ liệu của một tenant **chỉ nằm trong vùng xác định**, tự động replicate ra mọi region có thể **vi phạm ràng buộc**. Placement policy phải xét cả log, backup, cache, analytics copy và metadata, không chỉ bảng chính.

### 38.4. Failover và người dùng địa phương

Khi vùng chứa leader mất mạng, có thể cần route request sang vùng còn quorum. Nhưng failover phải kiểm tra **commit safety, latency, quyền truy cập và consistency**; không chỉ đổi địa chỉ DNS.

## 39. Quy trình ra quyết định: replica, shard hay cả hai?

Một quy trình thực hành:

~~~mermaid
flowchart TD
    A["Đo workload và SLO: read, write, bytes, p99"] --> B{"Nghẽn chủ yếu ở đâu?"}
    B -- "Query/CPU chưa tối ưu" --> Q["Tối ưu schema, index, code, cache; đo lại"]
    B -- "Read capacity" --> R["Xem read replica/cache với consistency rõ"]
    B -- "Write/dung lượng một node" --> S["Xem shard key, phân vùng data và write"]
    B -- "Single point of failure" --> F["Xem replication, placement, failover, backup"]
    Q --> Z["Kiểm tra mục tiêu/chi phí và thử lỗi"]
    R --> Z
    S --> Z
    F --> Z
    Z --> T{"Đạt SLO, invariant, RPO/RTO?"}
    T -- "Chưa" --> A
    T -- "Đạt" --> U["Theo dõi skew, lag và capacity liên tục"]
~~~

### 39.1. Thứ tự suy luận

1. **Đặt mục tiêu:** throughput/latency/durability/availability nào cần đạt?
2. **Đo bottleneck:** đọc, ghi, I/O, storage, cache, DB lock hay network?
3. **Đặc tả consistency:** thao tác nào cần linearizable/snapshot/RYW?
4. **Chọn chiến lược:** scale-up, cache, replica, shard hoặc kiến trúc lai.
5. **Chọn key và fault domain:** locality, skew, global invariants.
6. **Thiết kế phục hồi:** leader election, backup, RPO/RTO, rollback.
7. **Thiết kế migration:** snapshot, catch-up, cutover, fencing.
8. **Đo lại:** latency, throughput, cost, failure test, data invariant.

### 39.2. Điều kiện bắt buộc trước bảng điểm

Một lựa chọn dù benchmark nhanh vẫn không hợp lệ nếu:

- Vi phạm dữ liệu cư trú ở vùng pháp lý/được phép.
- Không đáp ứng bất biến đặt hàng.
- Không có đường backup/restore đạt mục tiêu.
- Không chịu được lỗi một zone theo yêu cầu.
- Chi phí vận hành vượt năng lực đội ngũ.

### 39.3. Những câu hỏi về hệ sinh thái

- Công nghệ có **native sharding** hay phải tự tạo router?
- Có hỗ trợ **transaction xuyên shard** không, ở mức isolation nào?
- Có API **read consistency theo session/version**?
- Có công cụ **backup/recovery và change-data capture**?
- Có khả năng rebalancing/hotspot mitigation?
- Đội vận hành có thể xử lý **split-brain, stale route, replica lag**?

Không nên chọn theo danh sách tính năng marketing mà chưa kiểm tra **phạm vi bảo đảm**.

## 40. Ngộ nhận thường gặp

| Ngộ nhận | Sửa lại |
| --- | --- |
| “Replication và sharding giống nhau” | Replication giữ nhiều bản, sharding chia tập key |
| “Ba bản sao nghĩa mỗi bản chỉ lưu 1/3 data” | Nếu full replicas, mỗi bản có thể giữ toàn tập |
| “Thêm read replica sẽ làm write nhanh gấp đôi” | Writer chính có thể vẫn là bottleneck |
| “Sharding tự tăng availability” | Mất shard không có replica có thể mất dịch vụ cho key đó |
| “Có replica thì khỏi backup” | Delete/bug/ransomware có thể lan tới replica |
| “Sync replication nghĩa mọi follower query thấy ngay” | ACK có thể trước apply, tùy DB |
| “Async replication không thể dùng cho gì quan trọng” | Phù hợp nếu RPO/lag được chấp nhận theo dữ liệu |
| “Đã nhận ACK nghĩa user transaction hoàn tất đúng một lần” | ACK transport/replica khác commit nghiệp vụ và idempotency |
| “Replica lag=0 theo byte nghĩa read chắc mới nhất” | Received offset khác applied/committed state |
| “Failover chỉ là thay IP” | Cần fencing, log safety, routing và retry |
| “Leader cũ tự dừng khi mất lease” | Nó có thể bị pause hoặc chưa biết lease hết hạn |
| “Hai majority có giao nhau là đủ cài consensus” | Còn term, log, election, persistence và apply |
| “R+W>N bảo đảm linearizability mọi lúc” | Chỉ là điều kiện giao nhau, thiếu nhiều điều kiện |
| “CAP nghĩa luôn chọn 2 trong 3” | Cần xét định nghĩa và network partition cụ thể |
| “AP luôn không nhất quán” | Bảo đảm có phạm vi/thời điểm và conflict policy |
| “Eventual consistency chắc hội tụ dù mất mạng mãi” | Cần giả định truyền dữ liệu và giải quyết conflict |
| “LWW không làm mất update” | Có thể loại bỏ một cập nhật hợp lệ |
| “CRDT giải quyết mọi giao dịch” | Không tự bảo vệ mọi uniqueness/capacity invariant |
| “Bốn shard nghĩa bốn lần throughput” | Hot key, skew, overhead và cross-shard query giới hạn |
| “Hash key là đã cân được tải” | Phân bố key khác phân bố request/byte |
| “Modulo hash dễ thêm node không cần chuyển dữ liệu” | Thay N có thể làm nhiều key đổi owner |
| “Consistent hashing không cần rebalancing” | Vẫn phải chuyển dữ liệu và xử lý request đang bay |
| “Shard count bằng node count” | Có thể nhiều shard trên node, mỗi shard nhiều replica |
| “Copy snapshot xong là migration hoàn tất” | Cần catch-up log, cutover/fencing và đối soát |
| “Ghi cùng lúc source và target thì luôn nhất quán” | Dual-write có thể thành công một bên |
| “Một shard query nhanh thì aggregate toàn hệ nhanh” | Fan-out phải đợi shard chậm nhất |
| “Unique trong từng shard là unique toàn cluster” | Cần global uniqueness strategy |
| “2PC không có điểm lỗi” | Có thể block và giữ tài nguyên |
| “Saga hoàn tiền là rollback nguyên tử” | Compensation có thể trễ hoặc thất bại |
| “Cache là source of truth bền vững” | Cache có thể cũ và mất theo eviction |
| “CPU trung bình thấp nghĩa không có hotspot” | Cần metric per-shard/per-node |
| “Thêm máy luôn rẻ hơn tăng máy” | Coordination, traffic, recovery và vận hành có chi phí |

## 41. Bài tập tự luyện

### Bài 1 — Phân biệt hai kỹ thuật

Cho 6 record A–F. Vẽ một hệ **3 full replicas** và một hệ **3 shards không replica**. Trong hai hệ, mỗi máy giữ những record nào? Mất một máy ảnh hưởng dữ liệu/khả dụng theo những giả định nào?

### Bài 2 — Read scaling và write scaling

Một DB node chịu 50.000 read/s, 10.000 write/s, trong đó write đã bão hòa CPU. Có giúp gì nếu tăng 3 read replicas nhưng vẫn chỉ một write leader? Hãy đề xuất số liệu cần đo trước khi sharding.

### Bài 3 — SLO có thể đo

Biến câu “dịch vụ phải nhanh và ổn định” thành hai SLO có **p99 latency, request type, cửa sổ thời gian và workload**. SLO nào liên quan đến read replica, SLO nào buộc xét write capacity?

### Bài 4 — Scale-up trước hay scale-out trước?

Một DB chỉ sử dụng 20% CPU nhưng thiếu index, gây quét nhiều GB cho từng query. Nên mua thêm năm DB servers ngay không? Hãy nêu thứ tự thử nghiệm.

### Bài 5 — Phân biệt partition

Cho ba tình huống: dữ liệu user được chia theo ID; một router mất mạng giữa hai data centers; bảng order chia theo tháng trên cùng máy. Hãy gọi đúng loại partition và giải thích.

### Bài 6 — Replication có phải backup?

Một quản trị viên chạy lệnh xóa nhầm toàn bộ bảng; lệnh xóa được replicate tới ba node. Replica có giúp quay lại trạng thái hôm qua không? Cần loại backup/khôi phục nào?

### Bài 7 — Async failover

Leader L trả OK cho write tại t=10 ms; follower F nhận log ở t=30 ms; L hỏng tại t=20 ms. Nếu nâng F lên leader trước khi nó có write đó, client có thể thấy gì? Điều này nói lên RPO nào?

### Bài 8 — Sync ACK

Một follower xác nhận đã **nhận vào RAM** nhưng chưa fsync hoặc apply. Có thể kết luận follower chịu được mất điện và read luôn thấy version mới không? Giải thích hai ranh giới khác nhau.

### Bài 9 — Replica lag

Leader đã commit version 85, follower đang apply tới version 83. Một học viên vừa cập nhật tiến độ và mở trang kết quả. Hãy đề xuất ít nhất hai cách thực thi read-your-writes.

### Bài 10 — Consistency

Phân biệt linearizability, eventual consistency, read-your-writes và monotonic reads. Tạo một ví dụ cho mỗi thuộc tính trong ứng dụng học.

### Bài 11 — Quorum N=3

Tính và giải thích điều kiện R+W>N cho các tổ hợp: (R=1, W=3), (R=2, W=2), (R=1, W=1). Tại sao phép tính không đủ chứng minh linearizable read?

### Bài 12 — Quorum N=5

Với R=4, W=2, hai write quorums có bắt buộc giao nhau không? Điều kiện nào để hai write quorums luôn giao nhau theo tập membership tĩnh?

*Đối chiếu:* Không. Với N=5, cần W>2,5 nên **W ít nhất bằng 3** để mọi hai write quorums giao nhau.

### Bài 13 — CAP

Hai nhóm node A/B bị mất liên lạc nhưng đều nhận request. Nếu hệ hứa linearizable read/write đối với cùng key, có thể luôn trả success ngay ở cả hai phía không? Giải thích khác biệt giữa CAP Availability và một SLO uptime.

### Bài 14 — Split-brain

Leader cũ bị pause, follower được bầu thành leader mới, sau đó leader cũ thức dậy. Tại sao chỉ đổi DNS không đủ? Fencing token hoặc term nên được kiểm tra tại đâu?

### Bài 15 — Majority placement

Ba voters ở ba zones, một zone mất hoàn toàn. Majority 2 có thể còn không? Nếu hai zones còn lại không liên lạc được với nhau thì khả năng commit thay đổi thế nào?

### Bài 16 — Multi-leader conflict

Ở region A, tên hiển thị được sửa thành “Lan”; ở region B sửa thành “Mai” khi mạng chia. Hãy nêu ba chính sách hòa giải có thể có và nhược điểm của mỗi chính sách.

### Bài 17 — LWW

Máy A có clock nhanh hơn máy B 10 giây. Hai cập nhật xảy ra theo thứ tự thực khác timestamp. Vì sao LWW dựa trên wall clock có thể loại bản ghi mới hơn về ý định người dùng?

### Bài 18 — CRDT

Vì sao một grow-only set có thể dễ hợp nhất hơn trạng thái “chỉ còn đúng một vé”? Nêu sự khác nhau giữa **hội tụ dữ liệu** và **bảo vệ bất biến kinh doanh**.

### Bài 19 — Hash và range sharding

Một hệ có user IDs tăng tuần tự, request thường tìm một user theo ID nhưng cũng có báo cáo user ID từ 1000 đến 9000. Hãy so hash và range theo cân ghi và range queries.

### Bài 20 — Chọn shard key

Progress thường được đọc/ghi theo user ID, nhưng báo cáo theo lesson ID. Nên shard theo trường nào nếu tối ưu nghiệp vụ người học là ưu tiên? Cần làm gì với báo cáo toàn hệ?

### Bài 21 — Hotspot

Hệ có bốn shards; tải là 4%, 6%, 85%, 5%. Tăng thêm một node cho shard thấp tải nhất có giúp không? Cần đo key distribution, tenant và per-shard CPU/IOPS thế nào?

### Bài 22 — Salting

Một counter toàn cục nhận 100.000 increments/s. Thêm 100 salts có thể giảm tranh chấp trên một key, nhưng việc đọc **giá trị chính xác tức thì** khó hơn như thế nào?

### Bài 23 — Stable hashing

Hàm Python built-in hash chuỗi có thích hợp để lưu routing map lâu dài giữa nhiều process không? Giải thích vai trò của UTF-8, SHA-256 và normalization trong ví dụ.

### Bài 24 — Consistent hashing

Vì sao modulo trực tiếp khi đổi N có thể di chuyển nhiều key? Vòng consistent hash giảm phạm vi di chuyển theo nguyên tắc nào? Điều gì vẫn cần làm về **dữ liệu thật** sau khi đổi placement?

### Bài 25 — Virtual buckets

Có 16 logical buckets trên bốn nodes A–D. Thêm node E, chuyển buckets 3, 7, 11, 15 sang E. Có cần đổi hàm key → bucket không? Metadata nào phải cập nhật để client không ghi vào owner cũ?

### Bài 26 — Snapshot và log catch-up

Source snapshot tại log index 1000, tiếp tục nhận write tới 1300 khi copy. Target chỉ có snapshot. Cần xử lý các log index nào trước khi chuyển owner? Nếu bỏ sót 1201 thì sao?

### Bài 27 — Dual-write

Trong lúc migration, source ghi thành công nhưng target timeout. Sau đó client retry. Hãy nêu nguy cơ và cách dùng request ID, log position, reconciliation.

### Bài 28 — Placement

Một node chứa leader S1 và follower S2. Node hỏng. Có thể ảnh hưởng hai shard ra sao? Tại sao không nên chỉ đếm tổng số máy trong cluster khi đánh giá fault tolerance?

### Bài 29 — Scatter–gather

Một query aggregate cần phản hồi của 12 shards. Nếu 11 shards trả trong 30 ms nhưng shard cuối mất 2 giây, tổng latency có thể như thế nào? Những lựa chọn về timeout/partial result/consistency cần công bố?

### Bài 30 — Global uniqueness

Email phải duy nhất toàn hệ nhưng dữ liệu shard theo user ID. Unique constraint trong từng shard đã đủ chưa? Hãy đề xuất global index/registry hoặc thay mô hình dữ liệu.

### Bài 31 — 2PC

Chuyển tiền qua shard A và B. Viết hai pha của 2PC, nêu điều gì xảy ra nếu coordinator hỏng **sau PREPARE nhưng trước khi quyết định tới một participant**.

### Bài 32 — Saga

Một workflow đặt chỗ–thu tiền–gửi email phải bù trừ khi gửi email lỗi. Có thể hoàn tác email đã gửi thành công không? Giải thích vì sao compensation không tương đương rollback ACID.

### Bài 33 — Idempotency

Client timeout sau khi một đặt hàng đã commit, rồi retry tới leader mới sau failover. Cần lưu request ID ở đâu và có hợp đồng gì để không tạo đơn thứ hai?

### Bài 34 — Capacity planning

Hệ có 6.000 write/s, một shard chịu được tối đa 2.000 write/s theo benchmark. Nếu bốn shards chia đều thì bao nhiêu write/s mỗi shard? Vì sao không thể kết luận ngay đã đủ capacity production?

*Đối chiếu:* 1.500 write/s/shard theo giả định chia đều; phải xét replica overhead, skew, failure headroom và p99.

### Bài 35 — Không nhầm “lag=0”

Monitoring báo follower received log bằng leader, nhưng applied log còn trễ 300 ms. Query follower có nhất định thấy write vừa commit không? Cần đo metric nào?

### Bài 36 — Multi-region

Ứng dụng có người dùng ở ba châu lục, vừa muốn read thấp latency, vừa muốn write tuyến tính trên cùng tài khoản. Đặt read replicas, leader và quorum thế nào? Nêu đánh đổi RTT và read-your-writes.

### Bài 37 — Data residency

Tenant của khách hàng chỉ được lưu dữ liệu ở một region. Nếu hệ tự replicate log, snapshot, backup và analytics sang mọi region, có đáp ứng ràng buộc không? Liệt kê các thành phần cần kiểm tra.

### Bài 38 — Chiến lược cho nền tảng học tập

Thiết kế topology cho: catalog đọc nhiều, progress cập nhật theo user, enrollment có suất giới hạn, video dung lượng lớn và analytics. Chỉ rõ loại dữ liệu nào chọn **cache, read replica, shard, DB transaction, object storage và pipeline**. Giải thích bất biến và failure model.

### Bài 39 — Test leader failover

Lập kịch bản kill leader, giữ một request đang bay, client timeout rồi retry; kiểm tra không có hai lần ghi nghiệp vụ, log commit được bảo vệ theo cam kết, leader cũ không còn quyền commit sau phục hồi.

### Bài 40 — Bài toán tổng hợp

Một dịch vụ đang có read p99 cao, writer không bão hòa, nhưng một tenant dùng 70% IOPS. CTO đề nghị “thêm năm full replicas rồi shard theo timestamp”. Hãy chỉ ra cần đo gì, vì sao mỗi phương án có thể sai mục tiêu và thiết kế thử nghiệm nhỏ trước khi đổi kiến trúc.

## 42. Checklist áp dụng vào thiết kế

1. **Mở rộng để đạt mục tiêu nào?** Throughput, p99, dung lượng, availability hay durability?
2. **Đã đo bottleneck thật chưa?** Query/index, CPU, I/O, network, lock, cache?
3. **Scale-up hoặc tối ưu một node còn phù hợp không?**
4. **Replication có đúng mục đích không?** Read scaling, fault tolerance, DR?
5. **Sharding có đúng mục đích không?** Chia dữ liệu/ghi chứ không chỉ nhân bản?
6. **Có phân biệt data partition và network partition không?**
7. **Replica có placement tách fault domains không?** Host, zone, region, quyền admin?
8. **Backup/restore có độc lập và được thử không?** Không dùng replica thay backup.
9. **Write được xác nhận tại mốc nào?** Local commit, replica receive, durable, apply, quorum?
10. **Có định nghĩa RPO/RTO và loại lỗi cần chịu không?**
11. **Read theo consistency nào?** Linearizable, session, eventual, RYW?
12. **Có đọc follower đang lag không?** Làm sao ngăn stale read khi quan trọng?
13. **Nếu dùng quorum, membership và version protocol có đúng không?**
14. **Nếu leader hỏng, log đã commit có được bảo vệ không?**
15. **Có chống split-brain bằng term/epoch/fencing thực sự không?**
16. **Timeout/retry có idempotent không?** Response mất không có nghĩa write chưa commit.
17. **Shard key có locality, cardinality, ổn định và phân bố tốt không?**
18. **Có đo per-shard byte/IOPS/QPS và hot keys không?**
19. **Có lựa chọn range, hash hay directory theo query pattern không?**
20. **Routing có version không?** Client stale được redirect hoặc từ chối an toàn?
21. **Có tách logical bucket và physical node không?**
22. **Resharding có snapshot + catch-up + cutover + fencing không?**
23. **Có đối soát version, log, checksum và invariant sau migration không?**
24. **Cross-shard read/aggregate có fan-out và consistent snapshot requirement không?**
25. **Global uniqueness và foreign key đã có chiến lược không?**
26. **Cross-shard transaction cần 2PC, co-location, Saga hay thiết kế khác?**
27. **Nếu có workflow phân tán, outbox/dedup/compensation đã rõ chưa?**
28. **Có tránh dùng cache stale cho quyết định bất biến quan trọng không?**
29. **Capacity có tính overhead replication và dự phòng mất node không?**
30. **Có đo p99, replica lag, election, redirects, abort/retry không?**
31. **Đã thử lỗi network partition và leader failover có kiểm soát chưa?**
32. **Có kiểm tra residency, bảo mật, quyền, backup và log bản sao không?**
33. **Chi phí vận hành/migration có phù hợp năng lực đội ngũ không?**
34. **Các kết luận có ghi rõ giả định và phạm vi của hệ cụ thể không?**

## Ghi nhớ

- **Replication tạo nhiều bản sao; sharding chia tập dữ liệu.** Chúng giải quyết những vấn đề khác nhau và có thể kết hợp bằng cách replicate từng shard.
- **Mục tiêu mở rộng phải đo được.** Tăng số máy không tự tăng throughput, giảm p99 hay giải write hotspot.
- **Synchronous và asynchronous replication khác ở đường xác nhận commit**; cần hỏi follower ACK khi nào, đã durable/apply chưa và failover giữ write nào.
- **Stale read, replica lag và read-your-writes** là vấn đề của hợp đồng đọc, không chỉ một con số byte lag trên dashboard.
- **Quorum cần giao thức đúng.** R+W>N cung cấp tính giao nhau của tập read/write theo giả định, không tự đảm bảo linearizability.
- **CAP chỉ mô tả một đánh đổi trong tình huống mạng phân vùng** theo những định nghĩa nhất định; không thay toàn bộ phân tích latency, chi phí và availability SLO.
- **Failover phải ngăn stale leader.** Leader election, term/epoch, fencing và bảo vệ log đã commit quan trọng hơn một thao tác đổi endpoint.
- **Shard key quyết định locality và hotspot.** Range, hash, directory hay consistent hashing đều có đánh đổi, và virtual buckets không tự làm workload cân.
- **Rebalancing là một giao thức**, gồm snapshot, catch-up, chuyển quyền, đối soát và xử lý request đang bay, không chỉ copy dữ liệu.
- **Cross-shard query và transaction khó hơn single-shard.** Global uniqueness, joins, aggregate, 2PC/Saga/outbox cần thiết kế theo bất biến thực.
- **Replica không phải backup.** Backup, restore, RPO/RTO, placement miền lỗi và kiểm thử sự cố là phần bắt buộc của vận hành.
- Khi chọn kiến trúc, ưu tiên **bất biến dữ liệu, mục tiêu người dùng và khả năng vận hành**, rồi mới tối ưu số máy.

**Câu hỏi tự kiểm tra:** Một nền tảng học tập có 12 TB dữ liệu tiến độ, 60.000 read/s, 6.000 write/s, một lớp còn đúng một chỗ trống, và người dùng ở ba region. Bạn sẽ chia shard theo key nào, đặt bao nhiêu replica trong những miền lỗi nào, route read sau write ra sao, chống hai xác nhận đăng ký trùng thế nào, và chuyển dữ liệu sang node mới bằng những bước nào? Hãy ghi rõ **SLO, consistency, invariant, quorum/failover protocol, RPO/RTO và giả định về dung lượng/công suất** trước khi đưa ra con số số máy.






