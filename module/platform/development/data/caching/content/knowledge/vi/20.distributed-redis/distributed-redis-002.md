# Vai trò Redis Sentinel trong phát hiện lỗi và chuyển đổi nút

## 1. Redis Sentinel giải quyết vấn đề gì trong hệ thống cache?

Trong module **DATA_CACHING**, ở chương **Redis phân tán**, mục tiêu không chỉ là dùng cache để giảm độ trễ và tải nguồn dữ liệu, mà còn kiểm soát tính đúng đắn, độ mới, dung lượng và khả năng vận hành. Khi cache Redis được nhiều ứng dụng **Spring Boot**, **Spring Cache** và **Caffeine L1** cùng truy cập, một sự cố trên Redis primary (master) có thể khiến hàng nghìn request đồng thời miss, timeout hoặc tràn xuống database.

Giả sử một dịch vụ catalog có **8 replica ứng dụng** và một Redis primary duy nhất. Mọi ứng dụng kết nối tới địa chỉ primary cố định. Nếu máy này mất điện hoặc process Redis ngừng hoạt động, bản sao cache tập trung không còn phục vụ. Dù có một replica Redis đang lưu dữ liệu, ứng dụng vẫn không tự động biết replica nào nên nhận quyền ghi hay chuyển kết nối tới đâu.

**Redis Sentinel** được thiết kế để hỗ trợ **giám sát Redis primary/replica, phát hiện lỗi, điều phối chuyển đổi primary (automatic failover) và giúp client khám phá địa chỉ primary hiện hành** trong mô hình Redis replication không phân mảnh.

Sentinel **không phải**:

- Một bản sao thay thế database hay nguồn có thẩm quyền.
- Một proxy qua đó tất cả lệnh GET/SET phải đi qua.
- Redis Cluster tự động chia cache key thành 16.384 hash slots để tăng dung lượng ghi.
- Cơ chế bảo đảm replication đồng bộ, không mất một ghi nào hoặc transaction phân tán.
- Công cụ tự invalidation Caffeine trong từng JVM khi dữ liệu nguồn đổi.

Một kiến trúc tốt cần nhận diện **Sentinel bảo vệ thành phần nào, bảo đảm ở mức nào, và việc gì ứng dụng vẫn phải tự xử lý**.

## 2. Kiến trúc tối thiểu: một primary, các replica và nhiều Sentinel

~~~mermaid
flowchart TD
    A["Spring Boot A / Redis client"] --> S1["Sentinel S1 :26379"]
    B["Spring Boot B / Redis client"] --> S2["Sentinel S2 :26379"]
    C["Spring Boot C / Redis client"] --> S3["Sentinel S3 :26379"]
    S1 <--> S2
    S2 <--> S3
    S3 <--> S1
    S1 -. "Giám sát, trao đổi trạng thái" .-> M[("Redis primary :6379")]
    S2 -. "Giám sát, trao đổi trạng thái" .-> R1[("Redis replica R1")]
    S3 -. "Giám sát, trao đổi trạng thái" .-> R2[("Redis replica R2")]
    M -->|"Replication bất đồng bộ"| R1
    M -->|"Replication bất đồng bộ"| R2
    A -->|"GET/SET theo địa chỉ được khám phá"| M
    B -->|"GET/SET theo địa chỉ được khám phá"| M
    C -->|"GET/SET theo địa chỉ được khám phá"| M
~~~

Vai trò của các thành phần:

| Thành phần | Chức năng chính | Điều không tự bảo đảm |
| --- | --- | --- |
| **Redis primary** | Nhận các lệnh ghi/đọc phù hợp và phát luồng replication | Mọi ghi đã ACK đều đã có trên mọi replica |
| **Redis replica** | Sao chép dữ liệu từ primary, là ứng viên được promote | Dữ liệu luôn bắt kịp primary, đủ điều kiện bầu |
| **Sentinel instance** | Ping/giám sát, chia sẻ nhận định, tham gia quorum và bầu leader | Tự lưu bộ dữ liệu cache hay xử lý lệnh GET/SET thay Redis |
| **Sentinel-aware Redis client** | Hỏi Sentinel về primary, kết nối/tái kết nối khi topology đổi | Không có timeout, retry, request failure hay stale data |
| **Source database/service** | Nguồn sự thật nghiệp vụ khi cache không sẵn sàng | Đương nhiên chịu được toàn bộ cache miss trong sự cố |

Một cấu hình quen thuộc là **ba Sentinel ở các failure domain khác nhau** theo dõi **một primary và ít nhất một replica**. Số node cụ thể phụ thuộc mục tiêu chịu lỗi; một primary với một replica cũng có thể failover nếu Sentinel có đủ quyền quyết định, nhưng không còn bản sao dự phòng tiếp theo sau lần chuyển đầu.

**Số Sentinel không bằng số Redis data node.** Ba Sentinel có thể theo dõi nhóm Redis gồm primary và hai replica; cũng có thể theo dõi nhiều nhóm Redis khác nhau nếu được cấu hình phù hợp.

## 3. Sentinel không phải Redis Cluster

Hai mô hình này cùng hỗ trợ một số hình thức failover nhưng giải quyết những vấn đề khác:

| Tiêu chí | Redis + Sentinel | Redis Cluster |
| --- | --- | --- |
| Mục tiêu trọng tâm | Khả dụng cao cho **một nhóm dữ liệu** primary/replica | Phân mảnh key và cung cấp HA trên nhiều master |
| Dữ liệu | Các replica chứa bản sao của dataset thuộc primary | Key phân tán theo hash slots giữa nhiều master |
| Ai theo dõi/bầu khi node mất? | Các Sentinel | Các Redis Cluster node theo cơ chế cluster |
| Client cần hiểu | Sentinel service name, địa chỉ Sentinel, primary discovery | Slot routing, MOVED/ASK, topology cluster |
| Tăng tổng dung lượng ghi bằng nhiều primary | Không chỉ bằng cách thêm Sentinel | Có thể nhờ chia key qua nhiều master |
| Một key rất nóng | Vẫn nằm trên một primary để ghi | Vẫn có một slot/master sở hữu key; cluster không tự tách một key |
| Atomic multi-key | Theo semantics một Redis server | Phụ thuộc ràng buộc cùng hash slot |
| Caffeine ở các JVM | Vẫn là local cache tách biệt | Vẫn là local cache tách biệt |

**Không bật Sentinel lên rồi mặc định Redis đã được sharding.** Ngược lại, khi dùng Redis Cluster, không nên gắn thêm một hệ Sentinel để “điều phối tất cả master Cluster” như thể đó là thành phần bắt buộc; Cluster có cơ chế failover/topology riêng. Lệnh multi-key trong Cluster có thể gặp **`CROSSSLOT`** khi các key ở các hash slot khác nhau; Sentinel không đặt ra ranh giới slot đó vì một nhóm replication của nó không phân mảnh key theo Redis Cluster.

Nếu bottleneck là **một node primary không chịu được QPS/byte**, Sentinel chỉ giúp thay node khi lỗi, không biến một nhóm Redis replication thành nhiều write partitions. Nếu mục tiêu là throughput/scale theo key, cần đánh giá Cluster, chia shard ở ứng dụng hoặc cache nhiều tầng phù hợp.

## 4. Bốn nhiệm vụ chính của Sentinel

Redis Sentinel thường được mô tả qua bốn chức năng:

1. **Monitoring:** liên tục kiểm tra primary, replicas và các Sentinel khác; trao đổi thông tin về topology.
2. **Notification:** phát sự kiện/trạng thái giúp operator và hệ thống quan sát biết node gặp sự cố, vai trò thay đổi.
3. **Automatic failover:** khi đủ điều kiện, Sentinel điều phối promote một replica lên làm primary và tái cấu hình những replica còn lại.
4. **Configuration provider:** cung cấp cho client địa chỉ primary hiện hành theo **tên nhóm** qua các lệnh Sentinel discovery.

Điểm số 4 rất quan trọng. Sentinel không phải load balancer xử lý mọi truy vấn Redis. Client phải **hỗ trợ Sentinel** để biết primary hiện tại, kết nối tới Redis data node, và cập nhật kết nối khi có failover.

~~~mermaid
sequenceDiagram
    participant App as Sentinel-aware client
    participant S as Redis Sentinel
    participant M as Redis primary hiện hành
    App->>S: SENTINEL get-master-addr-by-name catalog-cache
    S-->>App: Host và port của primary
    App->>M: GET/SET trực tiếp tới Redis
    M-->>App: Value / response
    Note over App,S: Khi topology đổi, client cần khám phá lại và reconnect
~~~

Việc Sentinel “cung cấp địa chỉ” không làm một socket đang kết nối tới primary cũ chuyển tiếp các lệnh tới primary mới. **Hành vi reconnect, thời gian timeout và retry là trách nhiệm của client/driver và cấu hình ứng dụng.**

## 5. Quá trình phát hiện lỗi: SDOWN là nhận định cục bộ

Mỗi Sentinel theo dõi các Redis data node qua kết nối và cơ chế ping/kiểm tra. Nếu một Sentinel không nhận được phản hồi hợp lệ từ primary trong khoảng cấu hình **`down-after-milliseconds`**, nó có thể coi primary ở trạng thái **SDOWN — Subjectively Down**.

Ví dụ:

~~~text
Sentinel S1 tại AZ-A:
    Không nhận phản hồi hợp lệ của primary đủ lâu
    -> đánh dấu SDOWN

Sentinel S2 tại AZ-B:
    Vẫn giao tiếp được với primary
    -> chưa đánh dấu SDOWN

Sentinel S3 tại AZ-C:
    Chưa đủ thời gian hoặc điều kiện
    -> chưa đánh dấu SDOWN
~~~

**SDOWN là nhận định của riêng từng Sentinel** dựa trên góc nhìn network/timing của nó, không phải một kết luận rằng Redis primary chắc chắn chết trên mọi đường mạng. Một partition mạng, process pause, overload hoặc đường mạng chỉ giữa một Sentinel và primary có thể tạo ra SDOWN dù một số ứng dụng vẫn đọc/ghi primary.

Đừng đọc một sự kiện `+sdown` rồi tuyên bố failover chắc chắn đã hoặc sẽ xảy ra. Sentinel còn phải đi qua điều kiện **ODOWN**, bầu leader, chọn replica và tái cấu hình.

### Down-after là độ nhạy, không phải thời gian phục hồi cố định

Đặt `down-after-milliseconds = 10.000` không có nghĩa failover luôn xong sau 10 giây. Nó là một thông số cho phát hiện lỗi cục bộ; thời gian thực tế còn gồm:

- Chu kỳ quan sát và độ trễ mạng.
- Sự đồng thuận của các Sentinel về tình trạng primary.
- Bầu leader cho một cấu hình/epoch.
- Xác minh replica có khả năng promote.
- Promote replica, reconfigure và client reconnect.
- Khởi động lại hoặc retry những lệnh đang bị ngắt.

Giảm down-after có thể phát hiện một số lỗi nhanh hơn, nhưng cũng **tăng khả năng nhận diện nhầm khi network jitter hoặc pause**. Cần thử trong chính môi trường deploy thay vì lấy một giá trị từ ví dụ làm SLA.

## 6. ODOWN: đủ quorum Sentinel cùng nhận định primary lỗi

Khi Sentinel thấy primary SDOWN, nó hỏi/thu thập đánh giá từ những Sentinel khác theo dõi cùng primary. Nếu đủ số lượng đồng thuận theo giá trị **quorum** của nhóm được giám sát, trạng thái primary có thể chuyển thành **ODOWN — Objectively Down**.

Ví dụ cấu hình ba Sentinel, quorum = 2:

~~~text
Sentinel S1: primary SDOWN
Sentinel S2: primary SDOWN
Sentinel S3: primary còn reachable

S1 + S2 đạt quorum 2
    -> primary có thể được đánh dấu ODOWN theo điều kiện protocol
    -> chuyển sang bước xin quyền/bầu leader cho failover
~~~

**Quorum không đồng nghĩa số replica còn sống.** Quorum là ngưỡng các Sentinel đạt nhận định về primary. Một Redis replica khỏe mạnh **không phải** phiếu Sentinel trong việc xác định ODOWN.

Cần tách biệt rõ:

| Cơ chế | Câu hỏi mà nó trả lời |
| --- | --- |
| **SDOWN** | Sentinel này có thấy primary không phản hồi đủ lâu không? |
| **Quorum / ODOWN** | Có đủ Sentinel đồng tình rằng primary lỗi không? |
| **Leader election / authorization** | Có Sentinel được trao quyền điều phối một failover trong epoch này không? |
| **Replica selection** | Có replica đủ điều kiện/đủ mới để promote không? |
| **Client discovery** | Sau chuyển đổi, ứng dụng sẽ gửi lệnh vào primary nào? |

Sentinel dùng quorum để quyết định ODOWN; **việc thực hiện failover còn đòi hỏi bầu leader được ủy quyền bởi số phiếu đa số của các Sentinel đã biết**, không chỉ có một Sentinel tự quyết.

## 7. Quorum và majority không phải hai tên của một con số

Một ví dụ giúp tránh cấu hình sai:

| Số Sentinel theo dõi nhóm | Quorum cấu hình | Số tối thiểu để ODOWN | Yêu cầu majority để ủy quyền failover |
| --- | ---: | ---: | ---: |
| 3 | 2 | 2 | 2 phiếu |
| 5 | 2 | 2 | 3 phiếu |
| 5 | 4 | 4 | 3 phiếu, đồng thời phải đủ quorum 4 để ODOWN |

Với **5 Sentinel và quorum = 2**, hai Sentinel có thể đồng thuận primary đã lỗi, **nhưng chỉ còn hai Sentinel hoạt động thì chưa thể bầu leader với majority 3** để thực thi failover.

Với **5 Sentinel và quorum = 4**, dù chỉ cần majority 3 cho việc bầu, **không đạt quorum 4** thì điều kiện ODOWN chưa thỏa và failover không đi tiếp theo quy trình thông thường.

Do đó, khả năng chuyển đổi tự động thực tế bị chi phối bởi **cả quorum để kết luận lỗi và majority để trao quyền**. Lựa chọn số Sentinel/quorum nên dựa trên failure domain thực tế và khả năng chịu mất node, không chỉ vì “có ba tiến trình Sentinel thì đã HA”.

### Hai Sentinel thường không phải lựa chọn chống split-brain lý tưởng

Với chỉ hai Sentinel, việc mất một Sentinel có thể khiến cụm thiếu khả năng đạt majority/điều kiện failover. Một số đội cố giảm quorum xuống 1 và tưởng sẽ đạt HA trong mọi lỗi, nhưng **quorum 1 không xóa được yêu cầu về majority**.

Một bố trí thường được chọn là **3 hoặc 5 Sentinel**, phân tán trên những host/AZ độc lập, có cấu hình giám sát đồng nhất cho cùng tên nhóm. Các node Sentinel phải giao tiếp được với nhau; đặt ba Sentinel trong cùng một máy vẫn có một **single point of failure vật lý**.

## 8. Bầu leader: tránh nhiều Sentinel cùng promote trong một đợt

Khi primary được xác nhận ODOWN và có đủ điều kiện, một Sentinel có thể khởi động tiến trình failover. Các Sentinel tham gia **bầu leader cho một configuration epoch**; một leader được đa số chấp thuận sẽ chịu trách nhiệm điều phối chuyển đổi cho epoch đó.

~~~mermaid
flowchart TD
    P["Primary bị nghi lỗi"] --> S["Các Sentinel đánh dấu SDOWN"]
    S --> Q{"Đạt quorum để ODOWN?"}
    Q -->|"Không"| M["Tiếp tục giám sát, chưa failover"]
    Q -->|"Có"| E{"Có leader được majority ủy quyền?"}
    E -->|"Không"| W["Chưa có failover; có thể thử lại theo protocol"]
    E -->|"Có"| R["Leader đánh giá replica ứng viên"]
    R --> N["Promote replica đủ điều kiện"]
    N --> C["Cập nhật topology và reconfigure"]
    C --> D["Client khám phá primary mới / reconnect"]
~~~

Quy trình leader election nhằm tránh nhiều Sentinel tự ý đưa **hai replica khác nhau** lên primary trong cùng một epoch theo điều kiện hoạt động bình thường của protocol.

Tuy nhiên, election **không tạo distributed transaction xuyên Redis data nodes**. Nếu primary cũ bị partition khỏi đa số nhưng vẫn phục vụ một số client, có thể tồn tại khoảng thời gian mà client cũ vẫn ghi lên primary cũ trong khi cụm còn lại đã chọn primary mới. Đây là một rủi ro **split-brain ở góc nhìn client**, cần chính sách ứng dụng chống dữ liệu mất/lùi.

Không nên lấy epoch của Sentinel và mặc nhiên coi đó là phiên bản tăng đơn điệu của từng giá trị business được cache.

## 9. Sentinel lựa chọn replica nào để promote?

Khi leader cần chọn primary mới, không phải replica nào còn ping được cũng là ứng viên tốt. Redis/Sentinel xem xét các tín hiệu như:

- **Trạng thái kết nối tới primary cũ** và độ trễ/độ tin cậy theo ngưỡng.
- **Replica priority** (trước đây thường gọi slave-priority): priority 0 loại replica khỏi nhóm ứng viên promote.
- **Replication offset**: ưu tiên replica có dữ liệu tiến gần trạng thái primary hơn trong các ứng viên cùng lớp ưu tiên, theo thuật toán Sentinel.
- Các tiêu chí phân định khi ứng viên có ưu tiên/offset tương tự.

~~~text
Primary P nhận writes:
    P: offset 13.000

Replica R1:
    priority 100
    offset 12.990

Replica R2:
    priority 100
    offset 12.940

Replica R3:
    priority 0
    offset 12.999   # không muốn promote theo cấu hình
~~~

Trong một tình huống như trên, R1 có thể là ứng viên tốt hơn R2 nếu các yếu tố khác ngang nhau; R3 không được chọn nếu priority 0 áp dụng. **Đây là ví dụ khái niệm**, không phải mô phỏng toàn bộ thuật toán selection hoặc một lời cam kết R1 luôn thắng.

**Replica mới nhất vẫn có thể thiếu một số writes vừa ACK trên primary cũ**, vì Redis replication trong mô hình này thường bất đồng bộ. Sentinel ưu tiên tìm ứng viên tốt có thể đạt được, nhưng không chứng minh **zero data loss**.

## 10. Failover diễn ra như thế nào sau khi chọn replica?

Ví dụ P là primary cũ, R1/R2 là replica, S1 là Sentinel leader:

~~~mermaid
sequenceDiagram
    autonumber
    participant S as Sentinel leader
    participant P as Primary cũ P
    participant R1 as Replica R1
    participant R2 as Replica R2
    participant App as Redis client
    Note over S: ODOWN + leader authorization đã đạt
    S->>R1: Yêu cầu chuyển thành primary
    R1-->>S: Vai trò primary được xác nhận
    S->>R2: Chuyển sang replicate từ R1
    S-->>App: Topology/service master đã đổi
    App->>R1: Reconnect, GET/SET
    R1-->>App: Response
    Note over P: Nếu P trở lại, được cấu hình làm replica của primary mới
~~~

Trình tự cụ thể và thời điểm hoàn tất/phát sự kiện có thể khác sơ đồ. Điểm thiết yếu:

1. Một replica được yêu cầu **ngừng replicate và trở thành primary**.
2. Những replica còn lại được **reconfigure** để theo primary mới.
3. Các Sentinel cập nhật và trao đổi topology/epoch.
4. Client có hỗ trợ Sentinel cần khám phá primary và **reconnect**.
5. Khi primary cũ quay lại và được Sentinel quản lý đúng, nó thường được đưa về làm **replica của primary mới**.

**Cảnh báo:** bước (5) có thể làm thay thế dữ liệu mà primary cũ nhận nhưng chưa replicate. Nếu các ghi đó là dữ liệu nghiệp vụ không thể mất, Redis Sentinel + async replication **không phải** một hệ quản lý commit mạnh thay database.

### Hai trạng thái vận hành khác nhau

- **Promote xong** là trạng thái phía Redis đã có primary mới.
- **Ứng dụng phục hồi** là khi client nhận biết topology, socket/pool kết nối đúng node, request timeout/retry được xử lý và lưu lượng trở lại bình thường.

Không nên coi thời gian promote bằng thời gian API hồi phục.

## 11. Redis Sentinel là configuration provider, không phải proxy

Một client nhận cấu hình:

~~~text
Sentinel service name: catalog-cache
Sentinel nodes:
    10.0.1.11:26379
    10.0.2.12:26379
    10.0.3.13:26379
Redis data nodes:
    primary/replica thông qua Sentinel discovery
~~~

Khi ứng dụng khởi động, driver kết nối tới một Sentinel còn khả dụng và hỏi **master address** cho nhóm `catalog-cache`, rồi mở kết nối **tới chính Redis data node**. Khi failover, driver cần nhận hoặc tự cập nhật địa chỉ mới, làm mới connection pool và retry theo chính sách.

**Sai lầm thường gặp:** cấu hình Spring Boot vẫn trỏ thẳng vào `redis-primary.internal:6379` rồi chỉ dựng thêm ba Sentinel bên cạnh. Nếu client không bật Sentinel mode, việc Sentinel bầu primary mới **không tự sửa một địa chỉ socket cố định** mà ứng dụng đang dùng.

Client cũng phải xử lý trường hợp một Sentinel trả thông tin chưa hội tụ hoàn toàn, endpoint Sentinel tạm unavailable hoặc Redis node mới chưa sẵn sàng nhận traffic.

## 12. Cấu hình tối thiểu minh họa ba Sentinel theo dõi một nhóm

Một nhóm Redis replication: một primary P và hai replica R1/R2. Trên mỗi **Sentinel instance**, có thể có cấu hình ban đầu dạng:

~~~conf
# sentinel.conf - ví dụ cho một Sentinel; các instance cần file riêng
port 26379
sentinel monitor catalog-cache 10.0.1.10 6379 2
sentinel down-after-milliseconds catalog-cache 10000
sentinel failover-timeout catalog-cache 120000
sentinel parallel-syncs catalog-cache 1
~~~

Giải thích:

| Tham số | Tác dụng | Cách đọc |
| --- | --- | --- |
| `monitor catalog-cache host port 2` | Theo dõi primary được đặt tên, quorum 2 | Tên nhóm phải nhất quán giữa client và Sentinel |
| `down-after-milliseconds 10000` | Ngưỡng thời gian để Sentinel đánh giá SDOWN | Không phải SLO failover 10 giây |
| `failover-timeout 120000` | Liên quan timeout/trạng thái điều phối và các lần thử failover | Không phải “sau 120 giây luôn xong” |
| `parallel-syncs 1` | Giới hạn số replica được reconfigure/sync song song sau failover | Cân bằng tốc độ hội tụ với tải lên primary mới |
| `port 26379` | Cổng Sentinel được các client/peer dùng | Khác Redis data port thường 6379 |

Bố trí mỗi Sentinel ở host/failure domain riêng, dùng đường mạng để nó có thể giám sát Redis và trao đổi với các Sentinel khác. **Sentinel có thể tự cập nhật/rewrite config**, vì vậy file và thư mục cấu hình phải được cấp quyền ghi phù hợp; việc đưa một file cấu hình bất biến chỉ đọc vào môi trường triển khai có thể làm Sentinel không vận hành đúng.

Dòng `sentinel monitor` chỉ trỏ tới primary **ban đầu**. Sau failover, Sentinel cập nhật thông tin primary hiện hành qua cơ chế quản lý topology; không nên sửa tay đồng loạt file cấu hình trong lúc hệ thống đang failover mà không có quy trình.

### Cấu hình replica ở Redis data node

Trên R1 hoặc R2, phải thiết lập replication tới primary ban đầu theo kiểu:

~~~conf
replicaof 10.0.1.10 6379
replica-read-only yes
~~~

Các thiết lập authentication, ACL, TLS, persistence, announce address, filesystem, network và triển khai thực tế cần bổ sung. Địa chỉ ví dụ chỉ dùng minh họa; phải thay bằng IP/DNS reachable trong môi trường của ứng dụng.

## 13. Quorum, majority và failure domain: bố trí thế nào mới có ý nghĩa?

Một hệ thống có ba Sentinel S1/S2/S3 nhưng tất cả chạy **trên một máy vật lý** không thể chống sự cố mất máy đó, dù về mặt cấu hình vẫn có ba process để bỏ phiếu.

~~~text
Bố trí có rủi ro:
  Host X:
    Redis primary
    Sentinel S1
    Sentinel S2
    Sentinel S3

Bố trí có tính độc lập hơn:
  Failure domain A: Redis P  + Sentinel S1
  Failure domain B: Redis R1 + Sentinel S2
  Failure domain C: Redis R2 + Sentinel S3
~~~

Với mô hình thứ hai, mất riêng failure domain A có thể vẫn còn R1, R2 và Sentinel S2/S3 để đạt **quorum 2/majority 2**. Đây là điều kiện tốt hơn cho failover nếu đường mạng, topology và ứng viên promote đáp ứng. Không có nghĩa mọi lỗi tại AZ A đều chỉ ảnh hưởng đúng một Sentinel hoặc dịch vụ tự hồi phục trong một thời gian cố định.

Khi lựa chọn topology cần làm rõ:

1. **Failure domain:** host, rack, zone, region nào có thể mất đồng thời?
2. **Network reachability:** Sentinels có thể trao đổi và truy cập Redis qua địa chỉ mà client cũng có thể dùng?
3. **Số replica đủ điều kiện:** nếu một replica lag lớn hoặc `replica-priority 0`, có còn ứng viên promote?
4. **Quorum/majority:** khi mất N failure domain, cụm có còn đủ phiếu và dữ liệu không?
5. **Data durability:** cache có thể được tái tạo từ DB hay Redis đang giữ trạng thái không thể mất?
6. **Client failover:** mọi ứng dụng có biết và dùng Sentinel discovery hay không?

**Tách failure domain là một phần của HA**, không phải một tùy chọn trang trí. Sentinel không thể tự cứu hệ thống nếu primary, tất cả replica và quá nhiều Sentinel đều thuộc cùng một sự cố.

## 14. Spring Boot: cấu hình Sentinel-aware Redis client

Spring Boot dùng Spring Data Redis/Lettuce hoặc Jedis có thể khai báo **tên nhóm primary** và nhiều Sentinel để driver khám phá primary hiện hành:

~~~yaml
# Ví dụ dạng cấu hình thường dùng trong Spring Boot 3.x.
spring:
  data:
    redis:
      sentinel:
        master: catalog-cache
        nodes:
          - 10.0.1.11:26379
          - 10.0.2.12:26379
          - 10.0.3.13:26379
      timeout: 2s
      connect-timeout: 1s
~~~

Cấu hình thật cần bổ sung **password/ACL/TLS và secret management** cho cả Sentinel và Redis data node khi hạ tầng yêu cầu. Một số Spring Boot cũ sử dụng `spring.redis` thay vì `spring.data.redis`; cần kiểm tra phiên bản cụ thể. `master` phải khớp tên `catalog-cache` trong `sentinel monitor`, không phải địa chỉ DNS của primary.

Những sai lầm phổ biến:

- Điền Redis primary `10.0.1.10:6379` vào `sentinel.nodes` thay vì địa chỉ Sentinel cổng 26379.
- Dựng Sentinel nhưng client vẫn **hard-code** địa chỉ Redis primary cũ và không dùng Sentinel-aware connection factory.
- Chỉ cấu hình authentication tới Redis mà quên authentication/ACL tới Sentinel, hoặc ngược lại.
- Không đặt timeout và policy reconnect khiến request treo quá lâu trong quá trình failover.
- Giả định cấu hình `@Cacheable` tự xử lý tất cả retry, idempotency và stale data.

Một service có thể sử dụng `StringRedisTemplate` được tạo từ **`RedisConnectionFactory` hỗ trợ Sentinel**, chẳng hạn factory do Spring Data Redis cấu hình với Lettuce/Jedis. Đây là ranh giới cấu hình client quyết định kết nối Redis data node nào; Sentinel chỉ cung cấp thông tin topology:

~~~java
@Service
public class ProductRedisCache {
    private final StringRedisTemplate redis;

    public ProductRedisCache(StringRedisTemplate redis) {
        this.redis = redis;
    }

    public String get(String tenantId, long id) {
        return redis.opsForValue().get(
                "product:v3:tenant:" + tenantId + ":id:" + id);
    }

    public void put(String tenantId, long id, String json) {
        redis.opsForValue().set(
                "product:v3:tenant:" + tenantId + ":id:" + id,
                json, Duration.ofSeconds(90));
    }
}
~~~

Ví dụ giả định bean Redis đã được auto-configure đúng. Redis client có thể cần reconnect sau failover; **không mặc định một lệnh đang in-flight được thực hiện đúng một lần**. Khi Redis trả `READONLY`, timeout hay connection error, không chuyển chúng thành `GET = nil` hoặc `NOT_FOUND` của nghiệp vụ.

## 15. Lệnh giám sát Sentinel và topology

~~~bash
# Các lệnh quan sát chạy trên Sentinel, không chạy trên data port.
redis-cli -h 10.0.1.11 -p 26379 SENTINEL masters
redis-cli -h 10.0.1.11 -p 26379 SENTINEL master catalog-cache
redis-cli -h 10.0.1.11 -p 26379 SENTINEL replicas catalog-cache
redis-cli -h 10.0.1.11 -p 26379 SENTINEL sentinels catalog-cache
redis-cli -h 10.0.1.11 -p 26379 SENTINEL get-master-addr-by-name catalog-cache
redis-cli -h 10.0.1.11 -p 26379 SENTINEL ckquorum catalog-cache
~~~

| Lệnh | Điều cần xem |
| --- | --- |
| `SENTINEL masters` | Danh sách nhóm đang theo dõi và trạng thái |
| `SENTINEL master NAME` | Trạng thái/metadata primary |
| `SENTINEL replicas NAME` | Replica và điều kiện sẵn sàng |
| `SENTINEL sentinels NAME` | Các Sentinel peer được phát hiện |
| `SENTINEL get-master-addr-by-name NAME` | Host/port primary trong góc nhìn Sentinel |
| `SENTINEL ckquorum NAME` | Kiểm tra khả năng đạt quorum và majority |
| `INFO replication` trên data node | Vai trò Redis và link/offset replication |

`CKQUORUM` là **ảnh chụp thời điểm hiện tại**, không là cam kết failover tương lai. Trong network partition, các Sentinel có thể thấy khác nhau. Những sự kiện như `+sdown`, `+odown`, `+try-failover`, `+elected-leader`, `+promoted-slave`, `+switch-master` giúp truy vết, nhưng `+switch-master` **không chứng minh mọi client đã reconnect** hay dữ liệu không bị mất.

Không dùng lệnh chủ động điều khiển failover trên production chỉ để thử nghiệm khi chưa có runbook/phê duyệt vận hành.

## 16. Khả dụng cao không đồng nghĩa không gián đoạn

| Sự cố | Sentinel có thể hỗ trợ | Điều kiện/giới hạn |
| --- | --- | --- |
| Primary process chết | ODOWN, bầu leader, promote replica | Cần đủ Sentinel votes và replica hợp lệ |
| Mất AZ chứa primary | Chuyển sang replica AZ khác | Không được mất quá nhiều Sentinel/replica |
| Mất một Sentinel trong nhóm ba | Hai Sentinel khác có thể tiếp tục | Phải còn mạng, quorum và majority |
| Chỉ còn một Sentinel trong ba | Thường không tự failover được | Primary khỏe có thể vẫn phục vụ |
| Replica chết, primary còn sống | Theo dõi và báo mất dự phòng | Thường không cần đổi primary |
| Toàn bộ Redis data nodes hỏng | Không có replica để promote | Phải fallback nguồn hoặc chấp nhận lỗi |
| Redis primary CPU/network quá tải | Có thể bị coi là down | Failover chưa chắc xử lý gốc bottleneck |
| Client bị chặn mạng tới Sentinel | Không khám phá được primary mới | Sửa network, ACL/TLS, endpoint |
| Hot key hoặc thiếu maxmemory | Không tự phân mảnh key | Sizing, admission, Cluster hoặc thay mô hình |

**HA không đồng nghĩa 100% uptime.** Một đợt phát hiện, promote, reconfigure và reconnect vẫn có thể làm request timeout hoặc thất bại. Nếu ứng dụng đổ mọi cache miss xuống database cùng lúc, lỗi Redis có thể lan thành lỗi nguồn. Cần timeout, circuit breaker, bulkhead, rate limit và fallback có giới hạn.

## 17. Replication bất đồng bộ: ghi đã ACK vẫn có thể mất

Redis replication trong mô hình Sentinel thông thường là **bất đồng bộ**. Primary có thể trả ACK cho một `SET` trước khi replica nhận được ghi.

~~~mermaid
sequenceDiagram
    participant A as Writer application
    participant P as Redis primary P
    participant R as Redis replica R1
    participant S as Sentinels
    A->>P: SET session:42 v8
    P-->>A: OK
    Note over P,R: v8 chưa đến R1
    P-xR: Primary P hỏng
    S->>R: Promote R1 thành primary
    A->>R: GET session:42
    R-->>A: v7 hoặc nil
    Note over A,R: OK trên P không đảm bảo v8 sống sau failover
~~~

Đối với cache có nguồn sự thật ở database, mất một cache write có thể chấp nhận được **nếu** đọc lại nguồn được và ứng dụng không coi bản sao cũ là quyết định có thẩm quyền. Nhưng nếu Redis là nơi duy nhất giữ một giao dịch tài chính, Sentinel **không giải quyết được yêu cầu zero-loss**.

Một số tùy chọn giới hạn ghi khi replica lag:

~~~conf
# Cấu hình Redis primary, chỉ dùng sau khi đánh giá availability.
min-replicas-to-write 1
min-replicas-max-lag 10
~~~

Chúng có thể làm primary từ chối write nếu không có đủ replica được coi là kết nối/đủ gần theo ngưỡng, nhưng **không biến replication thành synchronous commit**. Lệnh Redis `WAIT` có thể đợi một số replica xác nhận đã nhận các write trước đó của connection, nhưng vẫn không tạo commit bền vững xuyên mọi failover hoặc transaction chung với DB.

**RPO thực tế** phụ thuộc replication lag, thời điểm lỗi, cấu hình persistence, điều kiện mạng và write policy. Không tự hứa RPO bằng 0.

## 18. Network partition, split-brain và Redis distributed lock

Giả sử primary P vẫn phục vụ client A nhưng mất liên lạc tới đa số Sentinel/replica. Phía còn lại promote R1; client B bắt đầu ghi vào R1.

~~~mermaid
flowchart LR
    subgraph A["Vùng mạng A"]
        P["Primary P cũ"]
        CA["App A"] -->|"SET K=v8"| P
    end
    subgraph B["Vùng mạng B"]
        S["Sentinel majority"]
        R["Primary mới R1"]
        CB["App B"] -->|"SET K=v9"| R
        S -->|"Promote"| R
    end
    P -. "Partition" .- R
~~~

Trong khoảng chuyển đổi, **hai ứng dụng có thể nhìn hai primary khác nhau**. Khi P phục hồi và được cấu hình replicate từ R1, các ghi chỉ tồn tại trên P có thể bị loại bỏ.

Đây còn là lý do không được coi Redis lease là **khóa phân tán bất khả phá vỡ**:

~~~text
T0: A SET lock:K tokenA NX PX 3000 trên P -> OK.
T1: Lock chưa kịp replicate sang R1; P lỗi/partition.
T2: R1 được promote và không có lock:K.
T3: B SET lock:K tokenB NX PX 3000 -> OK.
T4: A và B có thể cùng chạy critical section.
~~~

- **Token-safe release** bảo vệ việc owner cũ xóa nhầm lock owner mới.
- **Lease TTL** giúp lock tự hết hạn nhưng không dừng worker đã bắt đầu thao tác.
- **Fencing token/generation được kiểm tra ở nơi nhận kết quả** mới ngăn stale worker công bố đè bản mới trong phạm vi thiết kế đúng.
- Với tồn kho giữ hàng, tiền hoặc quyền, dùng transaction/constraint ở **nguồn có thẩm quyền**, không dùng Redis cache lock làm giao dịch nghiệp vụ.

Sentinel là HA cho Redis replication, không phải một hệ consensus với bảo đảm strong mutual exclusion trên mọi network partition.

## 19. TTL, eviction và dữ liệu cũ sau failover

~~~redis
SET product:v3:t7:42 '{"version":8}' EX 120
PTTL product:v3:t7:42
~~~

Sau promotion, replica có thể thiếu một vài write vừa ghi vào P. Vì thế GET trên primary mới có thể trả **v7, nil hoặc v8**, tùy trạng thái replication. TTL chỉ cho biết metadata thời hạn của key **trên node đang đọc**, không chứng minh source có cùng version.

| Hiện tượng | Tại sao xảy ra? | Biện pháp |
| --- | --- | --- |
| Cache MISS sau failover | Replica chưa nhận key hoặc key hết hạn | Bounded source load và cache-aside |
| Value cũ hơn source | Replica chưa bắt kịp hoặc invalidation bị trễ | Source version, authority read khi cần |
| Entry không TTL | Đường SET/refresh không đặt EX/PX từ trước | SET có TTL, kiểm tra PTTL |
| Eviction trên primary mới | Áp lực maxmemory, value lớn | Capacity planning và admission |
| Nhiều caller cùng MISS | Outage, cold start, TTL hết cùng lúc | Single-flight, TTL jitter, rate limiting |
| Caffeine L1 khác Redis L2 | Mỗi JVM giữ bản sao local độc lập | TTL, invalidation và version giữa các tầng |

Giữ `TTL=90` giây không đủ để bảo đảm dữ liệu mới nhất, đặc biệt khi read replica lag. Một số giá trị đã được application cập nhật sau commit nguồn nhưng event invalidation chỉ nằm trong memory, nên có thể mất khi process crash.

Một batch làm nóng toàn bộ cache trên mọi JVM ngay sau failover có thể làm database chịu tải nhân số replica. Hãy ưu tiên warm Redis L2 có điều phối, sau đó L1 chỉ nạp hot subset theo nhu cầu.

## 20. Caffeine L1 và Spring Cache không được Sentinel đồng bộ

~~~mermaid
flowchart TD
    U["HTTP Request"] --> L["Caffeine L1 / JVM hiện tại"]
    L -->|"MISS"| R["Redis L2 / primary hiện hành"]
    R -->|"MISS"| D[("Database / source")]
    S["Redis Sentinels"] -. "Discover/failover" .-> R
    D -->|"Fill có TTL"| R
    R -->|"Promote vào L1"| L
~~~

Sentinel không gửi lệnh invalidation tới Caffeine JVM A/B/C. Khi Redis primary đổi:

1. L1 HIT có thể tiếp tục trả value cũ **không đi qua Redis**.
2. L1 MISS cần một client Redis kết nối đúng primary mới hoặc fallback nguồn.
3. Một JVM có thể đã reconnect trong khi JVM khác còn timeout/READONLY.
4. Nếu Redis mới thiếu write v8 còn Caffeine A vẫn chứa v8, khi L1 A hết hạn nó có thể load lại v7 từ Redis và làm người dùng thấy version lùi.

`@Cacheable` chỉ là abstraction của Spring Cache. Nếu `RedisCacheManager` dùng Sentinel-aware connection factory, driver có thể khám phá primary mới; annotation không tự tạo idempotent retry, version fencing, fallback hay bảo đảm stale read.

Kết hợp `CaffeineCacheManager` và `RedisCacheManager` **không mặc định** tạo L1→L2 pipeline. `CompositeCacheManager` thường chọn cache theo tên từ danh sách manager; muốn đọc qua hai tầng và invalidation tất cả JVM, cần adapter/đường cache-aside cùng hợp đồng rõ.

### Đọc từ replica cần quyết định riêng

Một số driver có read-from-replica option để giảm Redis primary GET QPS, nhưng read replica có thể lag. GET ngay sau SET có thể trả bản cũ, ảnh hưởng **read-your-writes**. Khi Sentinel failover, role/topology đổi và driver phải cập nhật read routing.

**Sentinel chọn primary khi lỗi; policy read routing chọn nơi đọc.** Không bật replica-read cho dữ liệu có ngân sách độ mới nghiêm ngặt nếu chưa đo lag và kiểm thử.

## 21. Lỗi ứng dụng phải phân loại: MISS khác Redis outage

Trong lúc failover, các lệnh cache có thể bị reset connection, timeout, nhận `READONLY` hoặc kết quả không rõ trạng thái. Không được biến mọi lỗi thành `GET = nil`.

~~~text
Redis GET K:
    HIT(value)
        -> kiểm tra version/freshness nếu hợp đồng yêu cầu
    MISS
        -> đọc nguồn có giới hạn và cân nhắc cache-aside
    CONNECTION_ERROR / TIMEOUT / READONLY
        -> ghi metric, reconnect, circuit breaker,
           fallback có giới hạn, không tạo NOT_FOUND giả
    WRONGTYPE / DESERIALIZATION_ERROR
        -> kiểm tra schema/key prefix, không overwrite tùy tiện
~~~

Một ví dụ retry không idempotent:

~~~text
Client: INCR analytics:views
Primary: đã áp dụng lệnh nhưng reply bị mất
Client: timeout -> retry INCR
Primary hiện hành: tăng lần thứ hai
~~~

Mỗi INCR có thể atomic trên một Redis server nhưng việc retry không tạo **exactly-once**. Ngay cả SET lặp cùng key/value chỉ idempotent về trạng thái cuối nếu không có cập nhật cạnh tranh; nếu worker retry SET v7 sau khi có v8, nó có thể **ghi đè bản mới bằng bản cũ**. DEL retry có thể xóa value vừa được loader khác nạp lại.

Cần có timeout, idempotency key cho side effect quan trọng, source version/conditional publish khi cần và chính sách **không retry vô hạn**. Với request sản phẩm chịu được stale ngắn, có thể chọn bounded stale response; với bước quyết định tài chính, trả lỗi hoặc đọc source có thẩm quyền tốt hơn việc phục vụ Redis cache không chắc chắn.

## 22. Monitoring: đo cả Sentinel, Redis và trải nghiệm người dùng

| Lớp | Metric hoặc dấu hiệu | Mục đích |
| --- | --- | --- |
| Sentinel | Số peer reachable; `CKQUORUM` | Còn điều kiện bầu failover hay không? |
| Sentinel | SDOWN/ODOWN, failover start/success/failure | Dò false positive và lỗi thật |
| Sentinel | Địa chỉ primary, configuration epoch | Các Sentinel hội tụ cùng topology chưa? |
| Redis replica | Link status, lag/replication offset | Replica nào đủ mới để promote? |
| Redis data nodes | Role, connection count, CPU, restart | Node nào phục vụ request thực tế? |
| Redis cache | hit/miss, evicted_keys, expired_keys, used memory | Failover ảnh hưởng working set thế nào? |
| Client | Reconnect rate, READONLY errors, timeout | Ứng dụng chuyển theo topology nhanh đến đâu? |
| API | p50/p95/p99, 5xx, queue/fallback rate | Người dùng bị ảnh hưởng bao lâu? |
| Database | Source QPS, connection pool, CPU | Cache outage có lan xuống nguồn? |
| Consistency | Stale-read, invalidation lag, version mismatch | Dữ liệu bị lùi hoặc stale có vượt ngân sách? |

### Đo thời gian hồi phục theo nhiều mốc

~~~text
T0: Bắt đầu lỗi primary trong bài kiểm thử có kiểm soát.
T1: Sentinel đầu tiên nhận định SDOWN.
T2: Đủ Sentinel nhận định ODOWN.
T3: Bầu leader, promote bắt đầu.
T4: Primary mới được công bố theo topology.
T5: Application Redis clients reconnect thành công.
T6: API error rate/p99 trở lại ngưỡng ổn định.
~~~

**\(T_6-T_0\)** là đại lượng gần trải nghiệm người dùng hơn chỉ \(\,T_4-T_1\,\). Cần ghi thêm số request bị lỗi và đỉnh source QPS giữa T0–T6. Không hứa “RTO = 5 giây” trước khi đo và định nghĩa rõ thời điểm bắt đầu/kết thúc.

Tránh metric label theo từng cache key/user ID vì cardinality và quyền riêng tư. Nhóm theo cache name, deployment, AZ, Redis role, lỗi và endpoint; dùng tracing/sampling để điều tra một request cụ thể.

## 23. Kiểm thử failover: mỗi tình huống chứng minh một điều khác nhau

### A. Primary chết, còn quorum và replica

1. Trong môi trường test, dựng P, R1/R2 và ba Sentinel phân tán.
2. Xác minh `get-master-addr-by-name` trả P trước khi thử.
3. Tạo các key có TTL và source version.
4. Dừng process Redis P có kiểm soát.
5. Theo dõi SDOWN, ODOWN, leader, promotion và switch-master.
6. Xác minh Spring Boot client reconnect/GET/SET được ở primary mới.
7. Đo API error, p99, source QPS, value/version và TTL sau failover.
8. Cho P khởi động lại và xác nhận P tái cấu hình replica như mong đợi.

### B. Mất một Sentinel trong ba

1. Tắt S1, vẫn còn S2/S3.
2. Kiểm tra `CKQUORUM` và khả năng liên lạc với Redis.
3. Mô phỏng P lỗi, quan sát liệu S2/S3 có đủ quyền và replica hợp lệ để promote.
4. Phục hồi S1, kiểm tra topology/epoch hội tụ.

### C. Chỉ còn một Sentinel trong ba

1. Giữ S1, làm S2/S3 unavailable trong mạng mô phỏng.
2. Kiểm tra `CKQUORUM` và majorities.
3. Cho P lỗi, **không kỳ vọng** S1 tự thực hiện failover hợp lệ với quorum 2.
4. Phân biệt: nếu P còn sống, ứng dụng có thể vẫn GET/SET P trong khi hệ thống đã mất khả năng tự failover.

### D. Network partition và primary cũ

1. Tách P khỏi majority Sentinel/replica nhưng vẫn cho client A truy cập P.
2. Phía còn lại promote R1; client B kết nối R1.
3. Ghi nhận P có còn nhận write không, so version với R1.
4. Phục hồi partition, quan sát P rejoin và những write chỉ nằm trên P.
5. Với nghiệp vụ quan trọng, xác minh fencing/authority không chấp nhận state từ nhánh cũ.

### E. ACK trước replication

1. Tạo workload write version tăng và ghi nhận ACK.
2. Điều khiển network delay replication trong test, rồi làm P lỗi.
3. So version ở primary mới với phiên bản client đã nhận ACK.
4. Ghi nhận có thể mất cache writes, không chỉ tăng latency.
5. Không thử nghiệm mất dữ liệu trên production chứa trạng thái duy nhất không được mất.

### F. Cache cold và stampede

1. Để nhiều Spring Boot JVM giữ Caffeine L1 nóng, Redis L2 bình thường.
2. Failover Redis đồng thời restart một phần JVM, tạo L1 miss.
3. Đo Redis hit rate, DB QPS, p99 và duplicate source loads.
4. Bổ sung local single-flight, bounded fallback, TTL jitter và warm-up điều phối.
5. Xác minh dữ liệu stale chỉ được trả trong khoảng/loại dữ liệu cho phép.

**Test phải kiểm tra kết quả caller và dữ liệu source**, không chỉ sự kiện switch-master. Dùng fault injection và barrier/hook nếu cần tái hiện race, không chỉ sleep ngẫu nhiên mong lỗi xuất hiện.

## 24. Các anti-pattern khi vận hành Sentinel

1. **Chỉ chạy một Sentinel** rồi coi đó là HA đầy đủ.
2. **Đặt mọi Sentinel cùng host/AZ**, khiến một sự cố quét sạch khả năng bỏ phiếu.
3. **Quorum quá thấp chỉ để tăng tốc**, quên điều kiện majority và false-positive network.
4. **Client kết nối primary IP tĩnh** dù đã bật Sentinel ở phía Redis.
5. **Dùng cổng Sentinel như data proxy** thay vì Redis master đã được discovery.
6. **Cho rằng Sentinel tạo sharding** hoặc tự phân tán hot key qua nhiều write node.
7. **Mặc định write đã ACK không thể mất** dù replication bất đồng bộ.
8. **Bỏ qua network partition**, chỉ test trường hợp process primary chết.
9. **Retry mọi lệnh vô điều kiện** khi primary đổi, gây INCR trùng, SET stale hoặc DEL nhầm.
10. **Không giới hạn fallback về DB**, khiến cache outage biến thành source outage.
11. **Bật read replica cho dữ liệu yêu cầu mới ngay** mà không đo replication lag.
12. **Chỉ DEL Redis mà quên Caffeine L1** ở các JVM khác.
13. **Sentinel config read-only**, làm khó rewrite state/topology.
14. **Thiếu ACL/TLS, advertise address hoặc network reachability**, khiến client không tới được primary mới.
15. **Dựa Redis lock cho quyết định nghiệp vụ**, dù key lock có thể mất sau failover.
16. **Không có runbook phục hồi redundancy**, một lần failover xong không còn replica tốt cho lần tiếp theo.

## 25. Tình huống thiết kế: Redis cache catalog ở ba AZ

Một dịch vụ catalog có tám Spring Boot instances chạy ở ba availability zones. Caffeine L1 trong mỗi JVM giữ sản phẩm được đọc nhiều; Redis L2 chia sẻ key có TTL 90 giây; database sản phẩm là nguồn chuẩn.

**Yêu cầu:** mất một AZ chứa Redis primary phải có khả năng failover tự động khi còn đủ quorum/majority, đồng thời hạn chế lỗi API và tải nguồn. Các dữ liệu có ảnh hưởng thanh toán/giữ hàng không được quyết định chỉ từ Redis.

**Thiết kế đề xuất để đánh giá:**

1. Đặt primary P ở AZ A, replica R1 ở AZ B, R2 ở AZ C; ba Sentinel S1/S2/S3 ở ba failure domain độc lập.
2. Mỗi Sentinel theo dõi tên `catalog-cache`, quorum 2; timeout/down-after và parallel-syncs cần đo dưới lỗi mạng thực tế.
3. Cấu hình Spring Data Redis Sentinel-aware với danh sách ba Sentinel. Kiểm tra client thật sự dùng discovery, không còn endpoint P tĩnh.
4. Cấu hình secret, TLS/ACL, routing/announce address và writable Sentinel config theo quy trình hạ tầng.
5. Thiết kế cache key chứa schema, tenant, locale và entity ID; TTL và source version phản ánh hợp đồng độ mới.
6. Khi Redis miss/unavailable, dùng circuit breaker, rate limit cho DB và Caffeine single-flight trong JVM; không mặc định mọi instance cùng warm toàn catalog.
7. Khi DB commit sản phẩm mới, invalidation Redis và các Caffeine L1 được triển khai theo policy, kèm xử lý lost event/late loader.
8. Chấp nhận rằng Redis primary mới có thể thiếu writes được P ACK, nên đường đọc quan trọng phải kiểm tra version/source khi cần.
9. Kiểm thử P crash, mất một Sentinel, thiếu quorum, partition và client reconnect; đo thời gian API phục hồi chứ không chỉ event promotion.
10. Sau failover, phục hồi số replica/failure domain cần thiết trước khi tuyên bố cụm đã lấy lại mức dự phòng ban đầu.

**Kết quả kỳ vọng:** client có thể khám phá primary mới và dịch vụ phục hồi khi còn đủ Sentinel và replica phù hợp. **Không cam kết số giây RTO hoặc không mất write** trước khi thử trên topology thực tế.

## 26. Bản thiết kế tham khảo và checklist triển khai

~~~yaml
# Hợp đồng kiến trúc minh họa, KHÔNG phải Redis/Spring config chạy trực tiếp.
service: DATA_CACHING
topology:
  mode: redis-replication-with-sentinel
  masterGroupName: catalog-cache
  primaryNodes: 1
  replicaNodes: 2
  sentinelInstances: 3
  quorum: 2
  placement: independent-failure-domains
client:
  framework: spring-data-redis
  discovery: sentinel-aware
  retries: command-and-idempotency-aware
  connectionTimeout: bounded
  tlsAuth: for-sentinel-and-data-nodes
cache:
  l1: caffeine-per-jvm
  l2: redis-shared
  authority: database
  dataVersion: required-when-freshness-is-critical
  ttlEviction: explicit
  invalidation: after-source-commit
resilience:
  replication: asynchronous
  ackedWriteSurvival: not-guaranteed
  cacheMiss: bounded-fallback
  staleWorker: source-fencing-when-required
  warmup: coordinated-not-per-app-instance
monitoring:
  - sentinel-quorum-majority
  - sdown-odown-switch-master
  - replication-lag
  - client-reconnect-and-readonly-errors
  - api-p99-and-source-qps
  - stale-read-and-invalidation-lag
~~~

Checklist trước production:

1. **Nhóm Redis nào được Sentinel giám sát?** Service name, primary, replica và số Sentinel có khớp không?
2. **Mất một failure domain có còn đủ quorum và majority không?** Các process có nằm trên host khác nhau không?
3. **Replica có thể promote không?** Priority, link status và replication offset/lag có phù hợp?
4. **Ứng dụng có thật sự dùng Sentinel mode?** Đã loại cấu hình hard-coded primary IP chưa?
5. **Client tới được primary mới không?** TLS/ACL/NAT/announce address và firewall có nhất quán?
6. **Mất Redis write đã ACK có chấp nhận được không?** Nếu không, nguồn đúng đắn nằm ở đâu?
7. **Timeout/retry có phân biệt lệnh idempotent không?** Có chặn stale SET, DEL nhầm, INCR trùng?
8. **Sau failover, cache MISS có làm DB quá tải không?** Có limiter/bulkhead và warm-up điều phối?
9. **Caffeine L1 có thể stale không?** Invalidation, TTL, source version và read-your-writes đã rõ?
10. **Thời gian phục hồi đo từ góc nhìn nào?** Có API p95/p99, error rate, T0–T6 và source QPS?
11. **Có biết lúc nào quorum không còn hoạt động không?** Đã có alert/CKQUORUM/dashboard?
12. **Đã rehearsal partition và client reconnect chưa?** Không chỉ kill Redis primary.
13. **Sentinel có quyền ghi config?** Có thể tự cập nhật trạng thái sau failover?
14. **Ai chịu trách nhiệm phục hồi redundancy sau lần lỗi đầu?** Có runbook và capacity budget?

## 27. Câu hỏi tự kiểm tra

1. Sentinel đảm nhiệm những chức năng nào và vì sao không được coi là Redis data proxy?
2. SDOWN khác ODOWN ở điểm nào? Một Sentinel thấy lỗi có đủ để promote replica ngay không?
3. Ba Sentinel quorum 2, một Sentinel chết: điều kiện nào còn cần để failover?
4. Năm Sentinel quorum 2, chỉ còn hai Sentinel: tại sao không thể mặc định bầu leader được?
5. Tại sao `down-after-milliseconds 10000` không cam kết API phục hồi trong 10 giây?
6. Sentinel chọn replica dựa vào tín hiệu nào? Replica có offset cao nhất có luôn chứa mọi write đã ACK không?
7. Primary cũ trở lại sau khi R1 được promote sẽ có thể được tái cấu hình thế nào? Điều gì xảy ra với write chưa replicate?
8. Redis + Sentinel khác Redis Cluster ở những điểm nào về sharding và failover?
9. Spring Boot trỏ Redis primary IP tĩnh có tự đổi đích sau Sentinel failover không?
10. Vì sao thông tin auth/TLS cho Sentinel và Redis data node có thể khác nhau?
11. Primary trả SET OK nhưng chưa replicate rồi chết; app có thể quan sát gì trên primary mới?
12. `min-replicas-to-write` và `WAIT` có biến Redis replication thành zero-loss synchronous commit không?
13. Vì sao Redis lock `SET NX PX` có thể mất khi failover và token-safe release chưa đủ giữ bất biến?
14. Nếu L1 Caffeine có v8 nhưng Redis primary mới có v7, điều gì xảy ra khi L1 hết hạn?
15. Tại sao Spring Cache `@Cacheable` không tự đồng bộ các local cache giữa nhiều JVM?
16. Chỉ một Sentinel còn sống nhưng Redis primary vẫn khỏe: tất cả GET phải thất bại ngay không?
17. Những metric nào giúp đo API hồi phục thay vì chỉ thời điểm switch-master?
18. Thiết kế test network partition có hai nhánh client và nêu bất biến nghiệp vụ không được phó thác cho cache.

## 28. Kết luận: Sentinel tăng khả dụng, không thay thế tính đúng đắn dữ liệu

**Redis Sentinel giám sát replication group, phát hiện lỗi qua SDOWN/ODOWN, tổ chức quorum và bầu leader, promote replica và cung cấp địa chỉ primary mới cho client.** Đây là một phần quan trọng của hệ thống Redis cache chia sẻ muốn tự phục hồi trước một số sự cố.

Sentinel **không** tạo sharding, không bảo đảm mọi write đã ACK còn sau failover, không đồng bộ Caffeine L1 giữa các JVM và không khiến Redis trở thành transaction chung với database. Replication bất đồng bộ, network partition, stale value, retry không idempotent và cache stampede khi phục hồi vẫn cần được xử lý ở ứng dụng.

Trong **DATA_CACHING**, dùng Sentinel như lớp high availability của Redis L2, phối hợp Spring Data Redis/Spring Cache Sentinel-aware, TTL và eviction, cache key có version, invalidation sau commit, source QPS budget và kiểm thử từ góc nhìn người dùng. Những quyết định nghiệp vụ không thể sai vẫn phải kiểm tra và ghi theo giao dịch/constraint tại nguồn dữ liệu có thẩm quyền.

**Thành công không chỉ là thấy sự kiện đổi primary: đó là API thực sự phục hồi, biết giới hạn mất write, đo được độ cũ và tải nguồn, đồng thời chuẩn bị sẵn sàng cho sự cố tiếp theo.**
