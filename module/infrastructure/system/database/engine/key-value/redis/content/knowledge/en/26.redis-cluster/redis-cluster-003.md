# Primary, replica, cluster bus và trạng thái nút trong Redis Cluster

## 1. Redis Cluster giải quyết vấn đề gì?

Một Redis server đơn có thể phục vụ dữ liệu khóa–giá trị rất nhanh, nhưng **toàn bộ keyspace và tải ghi** của server đó bị giới hạn bởi tài nguyên của một máy. Replication với Sentinel giúp chuyển primary khi gặp sự cố, song **không tự chia keyspace để nhiều primary xử lý các tập key khác nhau**.

**Redis Cluster** vừa phân vùng dữ liệu theo **hash slot**, vừa cho phép mỗi primary có các replica để phục hồi khi primary hỏng. Nó phù hợp với một nền tảng Java cần lưu nhiều cache, session, counters, Hash, Set, Sorted Set và Redis Streams khi dữ liệu/tải vượt khả năng hoặc yêu cầu tính sẵn sàng của một Redis primary.

Ba ý chính:

- **Primary (master):** là node sở hữu một hoặc nhiều hash slot và xử lý những thao tác ghi trên các key trong slot đó.
- **Replica:** sao chép dữ liệu của **một primary cụ thể**, giúp khôi phục khi primary mất; không phải một bản sao đầy đủ của toàn cluster.
- **Cluster bus:** kênh giao tiếp **giữa các node Redis Cluster** để trao đổi thông tin thành viên, trạng thái, cấu hình slot và điều phối failover; không phải cổng Java gửi `GET`/`SET`.

Redis Cluster không sử dụng Redis Sentinel làm bộ điều phối mặc định. Các node Cluster tự có cơ chế phát hiện lỗi và bầu chọn failover.

**Kết quả mong đợi sau bài học:** có thể đọc topology primary/replica, hiểu vì sao một key thuộc đúng một hash slot, phân biệt cổng dữ liệu và cluster bus, giải thích các flags `master`, `slave`, `myself`, `fail?`, `fail`, `handshake`, đọc `CLUSTER NODES`, `CLUSTER INFO`, `CLUSTER SHARDS`, kiểm tra failover và tích hợp Java client an toàn.

## 2. Một sơ đồ Cluster gồm ba primary và ba replica

Ví dụ cluster thử nghiệm có ba primary A/B/C và ba replica A1/B1/C1:

```text
                            Redis Cluster
                            16384 hash slots
          ┌─────────────────────────────────────────────────────┐
          │                                                     │
          │  Primary A         Primary B          Primary C     │
          │  :7000             :7001              :7002         │
          │  slots 0–5460      slots 5461–10922   10923–16383  │
          │      │                 │                  │          │
          │      │ async replica   │ async replica    │ async    │
          │      ▼                 ▼                  ▼          │
          │  Replica A1        Replica B1         Replica C1    │
          │  :7003             :7004              :7005         │
          │                                                     │
          │  Bus links: PING/PONG, gossip, config update,       │
          │             FAIL reports, failover election        │
          └─────────────────────────────────────────────────────┘

Java RedisClusterClient -> key -> hash slot -> đúng primary
                            |
                            +-- cluster bus không là API dữ liệu
```

Ba primary sở hữu **các tập slot không chồng nhau**. Các replica theo dõi primary tương ứng, nhận dữ liệu từ replication. Khi B hỏng và có đủ điều kiện bầu chọn, B1 có thể được promote để phục vụ những slot từng do B sở hữu.

Lưu ý: các port và phân bố slot trong sơ đồ chỉ mang tính minh họa; chạy tất cả trên một host là **bài lab**, không tạo khả năng chịu lỗi host. Production phải phân bố node theo máy/zone và giới hạn tài nguyên thực tế.

### Dữ liệu nằm ở đâu?

Một key như `course:42` được đưa vào một hash slot. **Primary chịu trách nhiệm slot đó** giữ dữ liệu key; replica của primary sao chép dữ liệu từ primary. Một node C không sở hữu slot của A không được xem là nơi lưu đầy đủ toàn bộ dữ liệu của A.

Từ góc nhìn ứng dụng, namespace vẫn là Redis keys; Cluster chỉ thay đổi **cách định tuyến, phân vùng, giới hạn đa key và xử lý failover**. Redis Cluster không tạo một giao dịch phân tán nguyên tử cho các thao tác trải trên nhiều primary.

## 3. Hash slot: cách xác định primary sở hữu key

Redis Cluster có **16.384 hash slot**, được đánh số từ `0` đến `16383`. Về nguyên tắc:

```text
hashSlot(key) = CRC16(key) mod 16384
```

Trừ trường hợp key sử dụng **hash tag** hợp lệ, thuật toán hash lấy toàn bộ tên key. Redis node nào hiện sở hữu hash slot sẽ phục vụ key tương ứng.

Ví dụ khi kết nối với **một data node** đã bật Cluster:

```redis
CLUSTER KEYSLOT course:42
CLUSTER KEYSLOT cart:{42}:items
CLUSTER KEYSLOT cart:{42}:total
```

Hai key `cart:{42}:items` và `cart:{42}:total` có cùng phần `{42}` nên **cùng hash slot**, rất hữu ích khi một thao tác nhiều key phải chạy trên cùng primary.

### Hash tag có nghĩa là gì?

Khi tên key chứa một cặp ngoặc nhọn hợp lệ với phần bên trong không rỗng, ví dụ `{tenant42}`, Redis chỉ hash **nội dung bên trong cặp ngoặc**:

```text
session:{tenant42}:user-a
session:{tenant42}:user-b
queue:{video}:ready
queue:{video}:processing
```

Hai key `session:{tenant42}:...` ở cùng slot; hai key `queue:{video}:...` cũng ở cùng slot, nhưng chưa chắc cùng slot với nhóm session.

**Đánh đổi:** hash tag cho phép thao tác đa key cùng slot, nhưng nếu đặt mọi key vào `{all}` thì tất cả dồn lên **một primary**, phá lợi ích phân vùng tải. Chỉ dùng tag cho tập key **thật sự cần tính nguyên tử hoặc di chuyển cùng nhau**.

### Một primary có thể giữ nhiều slot

Một primary có thể sở hữu hàng nghìn slot; mỗi slot có thể chứa nhiều key. **Slot không tương đương key, database logic hoặc replica**. Khi thêm primary mới, cluster có thể di chuyển một phần slot sang node mới; application dùng cluster-aware client để định tuyến theo vị trí mới.

## 4. Vai trò primary: nơi xử lý ghi của slot

Primary (trong nhiều lệnh/trường trạng thái Redis vẫn gọi là **master**) chịu trách nhiệm:

1. Nhận request đọc/ghi của key thuộc slot được giao.
2. Thực thi các lệnh Redis theo ngữ nghĩa của từng kiểu dữ liệu.
3. Truyền thay đổi tới các replica liên kết bằng replication.
4. Tham gia các cuộc trao đổi và quyết định trong cluster bus.
5. Tham gia bầu chọn failover, xác nhận quyền sở hữu slot/cấu hình mới.

Ví dụ khi client vào sai primary, thay vì âm thầm thực hiện thao tác trên key không thuộc mình, Redis có thể phản hồi:

```text
-MOVED <slot> <host>:<port>
```

Một **cluster-aware client** sẽ tìm đến primary sở hữu slot đó (và cập nhật topology nếu cần). Không được giả định `GET` tại mọi primary đều đọc cùng key hoặc có cùng dữ liệu.

**Primary không phải primary duy nhất của cả Cluster.** Trong sơ đồ ở mục 2, A, B và C đều là primary, nhưng mỗi node là primary **của những slot khác nhau**.

### Một primary không có replica thì sao?

Cluster vẫn có thể phân slot cho primary chưa có replica, nhưng nếu primary đó chết, cluster **không có bản sao của các slot đó để promote**, khiến khả năng phục hồi kém và có thể mất khả năng phục vụ một phần keyspace. Cấu hình không replica có thể thích hợp trong lab hoặc workload chấp nhận mất, **không nên mặc định là HA**.

## 5. Vai trò replica: sao chép theo primary chứ không theo toàn Cluster

Một replica theo **một primary** và nhận bản sao dữ liệu thuộc những slot mà primary đó quản lý. Replica có thể thay đổi primary được theo khi Cluster tái cấu hình hoặc failover. Trong output Redis truyền thống, role replica còn có thể hiển thị tên `slave`.

```text
Primary A (slots 0–5460)
       |
       +---- Replica A1
       |
       +---- Replica A2

Primary B (slots 5461–10922)
       |
       +---- Replica B1
```

**Replica không tự động là nơi ghi thay primary**: Redis Cluster điều phối election/failover, cập nhật cấu hình và node role trước khi replica được promote.

### Read from replica

Một số client có thể dùng replica để phục vụ **đọc** nhằm giảm tải primary. Trên kết nối Redis Cluster tới replica, lệnh `READONLY` cho phép những thao tác đọc phù hợp với slot của primary mà replica theo dõi.

```redis
READONLY
GET course:42
```

Lệnh ví dụ trên phải chạy trong **kết nối được định tuyến đúng tới replica chứa slot đó**. Nếu không, sẽ có redirect hoặc lỗi theo topology/role thực tế.

**Rủi ro:** replication phần lớn bất đồng bộ. Replica có thể trễ so với primary, đặc biệt khi mạng chậm hoặc primary nhiều ghi. Không dùng replica read để đưa ra quyết định tồn kho, quyền truy cập vừa thu hồi hoặc read-your-writes chặt chẽ nếu nghiệp vụ không chấp nhận stale.

### Replica có tốn thêm bộ nhớ không?

Có. Replica giữ bản sao dataset của **primary tương ứng**, cùng các cấu trúc bộ nhớ và overhead riêng. Ba primary có mỗi primary một replica thường đòi tổng RAM lưu bản sao lớn hơn so với không replica. Số lượng replica là đánh đổi giữa khả năng phục hồi, chi phí và replication traffic.

## 6. Redis Cluster khác Sentinel như thế nào?

Hai cơ chế đều có thể tự chuyển primary, nhưng mô hình dữ liệu khác nhau:

| Đặc điểm | Redis Sentinel | Redis Cluster |
| --- | --- | --- |
| Keyspace | Thường một nhóm primary–replica cho **cùng keyspace** không shard. | Chia keyspace theo 16.384 slot, nhiều primary. |
| Failover | Do các tiến trình Sentinel phối hợp. | Do các **Cluster nodes** dùng cluster bus và cơ chế bầu chọn. |
| Vai trò client | Khám phá primary hiện tại của tên nhóm. | Tính slot, định tuyến, cập nhật topology, xử lý `MOVED`/`ASK`. |
| Phạm vi replica | Replica của primary của nhóm. | Replica của **một primary/nhóm slot**. |
| Multi-key | Tập key cùng primary thường không vướng slot constraint. | Multi-key/transaction/script cần thỏa **cùng slot** trong trường hợp thông dụng. |
| Sharding | Không tự có. | Có. |
| Sử dụng Sentinel bắt buộc? | Chính là kiến trúc Sentinel. | **Không**. |

Không lắp thêm Sentinel chỉ để Cluster “có bầu chọn”. Cluster đã có cơ chế phát hiện lỗi và failover riêng.

## 7. Cluster bus: kênh nội bộ giữa các node

Redis Cluster có **hai kênh mạng quan trọng**:

- **Data/client port**: nơi Redis client gửi RESP commands như `GET`, `SET`, `CLUSTER INFO`.
- **Cluster bus port**: nơi các node Redis trao đổi gói tin **nhị phân chuyên dụng** của Cluster.

Với cấu hình phổ biến sử dụng data port `7000`, bus port mặc định là `17000` (data port + 10000). Với data port `6379`, bus port mặc định là `16379`. Ở các phiên bản cho phép, có thể cấu hình bus port riêng; phải xem thông số thực tế của deployment.

```text
Node A                            Node B
Data port 7000                    Data port 7001
Bus port  17000 <----------------> Bus port 17001
     ^                                ^
     | Java GET/SET                   | Java GET/SET
     |                                |
     +------ gossip via BUS ----------+

Java client không dùng cluster bus để chạy lệnh dữ liệu.
```

### Cluster bus truyền những gì?

- Gói tin kiểm tra trạng thái `PING`/`PONG` giữa các node (khác lệnh `PING` của client dù trùng tên khái niệm).
- **Gossip**: chia sẻ thông tin node đã biết, địa chỉ, trạng thái và topology.
- Thông báo nghi ngờ lỗi, báo cáo `FAIL` đã xác nhận.
- Thông tin cấu hình, thay đổi epoch, phân bố slot và role.
- Thông tin phục vụ bầu chọn failover.
- Một số thông tin/phát tán nội bộ cần thiết cho các tính năng Cluster khác, theo phiên bản.

**Cluster bus không phải Redis Pub/Sub channel dành cho ứng dụng**, cũng không phải giao thức RESP có thể gửi `GET`. Nếu firewall chỉ mở data ports mà chặn bus ports, Java vẫn có thể mở TCP tới một Redis node trong khi các node **không thể gossip/đồng thuận/failover đúng**.

### Cổng và tuyến mạng trong production

Từng node cần giao tiếp hai chiều với node Cluster khác theo network policy và chế độ triển khai. Nếu sử dụng TLS cho Cluster, cấu hình kênh client và cluster bus phải tương thích với Redis server, certificate và lựa chọn phiên bản; **không giả định mã hóa port 6379 tự động mã hóa cluster bus**.

Nên phân quyền mạng theo nguồn/đích cần thiết, không mở cluster bus lên Internet công cộng.

## 8. Gossip và cập nhật topology không đồng bộ

Các node Cluster trao đổi trực tiếp qua bus. Một node biết những node khác và mang thông tin trạng thái để trao đổi qua các gói tin kiểm tra định kỳ.

Ví dụ:

```text
T0: Primary B mất phản hồi với Node A
T1: A ghi nhận B có dấu hiệu lỗi
T2: A gửi gossip cho C
T3: C đã có nhận định riêng và nhận báo cáo
T4: Cluster đạt điều kiện đánh dấu FAIL
T5: Replica B1 có thể xin bầu failover
T6: B1 được promote và sở hữu các slot của B
```

Không nhất thiết tất cả các node biết trạng thái mới **ngay tại cùng một microsecond**. Trong một khoảng ngắn, hai node có thể trả topology khác nhau. Chính vì thế Java client phải **xử lý redirect và refresh topology**, thay vì cố định bảng slot lúc startup.

### Config epoch giúp điều phối thay đổi

Redis Cluster dùng các **configuration epoch** để phân biệt các lần cập nhật cấu hình/slot ownership. Epoch là thành phần của cơ chế đồng thuận thực dụng khi slot hoặc primary thay đổi, giúp cluster xác định thông tin slot nào mới hơn khi có xung đột.

Không coi `config-epoch` là timestamp wall-clock hoặc transaction ID của dữ liệu ứng dụng. Nó phục vụ **topology**, không thay RPO/RTO hoặc version của bản ghi.

## 9. Node identity: ID bền hơn địa chỉ mạng

Một Redis Cluster node có **node ID** dạng định danh dài, được ghi nhận trong trạng thái cấu hình Cluster. Địa chỉ IP/port có thể thay đổi khi triển khai lại node hoặc failover, nhưng **node ID** là cách Cluster nhận diện thành viên trong nhiều lệnh/quy trình.

Ví dụ output rút gọn, chỉ minh họa cấu trúc:

```text
a1b2... 10.0.0.11:7000@17000 myself,master - 0 0 1 connected 0-5460
c3d4... 10.0.0.12:7001@17001 master - 0 0 2 connected 5461-10922
e5f6... 10.0.0.13:7002@17002 master - 0 0 3 connected 10923-16383
f7a8... 10.0.0.14:7003@17003 slave a1b2... 0 0 1 connected
```

Các ID trên đã được rút gọn cho dễ đọc, **không phải output có thể copy dùng để thao tác quản trị**. Trong Redis thật, node ID đầy đủ được Redis sinh và sử dụng trong giao thức.

**Node ID khác hash slot ID.** Node ID định danh máy thành viên; slot ID xác định phần keyspace; một node có thể giữ nhiều slot.

## 10. CLUSTER NODES: đọc bản đồ node, role và trạng thái

Trên một **Redis Cluster data node**:

```redis
CLUSTER NODES
```

Mỗi dòng biểu diễn một node Cluster được node đang hỏi biết tới. Format thông dụng:

```text
<node-id> <ip:port@bus-port> <flags> <master-id>
<ping-sent> <pong-recv> <config-epoch> <link-state> [slots...]
```

| Cột | Ý nghĩa | Bẫy thường gặp |
| --- | --- | --- |
| `node-id` | Định danh thành viên Cluster. | Không phải Redis key hay hash slot. |
| `ip:port@bus-port` | Địa chỉ data/client và cluster bus (có thể có thông tin hostname bổ sung). | Data port khác bus port. |
| `flags` | Vai trò, trạng thái, flags cục bộ như `myself`, `master`, `slave`, `fail?`, `fail`. | Một node có thể có **nhiều flags** ngăn bằng dấu phẩy. |
| `master-id` | Node ID của primary mà replica theo; `-` nếu không có. | Không mặc định một replica sao chép toàn cluster. |
| `ping-sent` | Mốc thời gian PING/kiểm tra của node đang hỏi. | Không phải latency duy nhất hoặc time since app write. |
| `pong-recv` | Mốc phản hồi đã được nhận. | Giá trị có thể khác từng node quan sát. |
| `config-epoch` | Phiên bản cấu hình/slot owner liên quan node. | Không phải Unix timestamp của event nghiệp vụ. |
| `link-state` | Trạng thái liên kết Cluster, thường `connected` hoặc `disconnected`. | Không chứng minh `GET` thành công hoặc dữ liệu đầy đủ. |
| `slots` | Slot node primary được phân công; có thể gồm dấu di chuyển slot khi re-sharding. | Replica thường không sở hữu slot trực tiếp như primary. |

Một dòng có `myself,master` nghĩa là node **được hỏi** nhận biết chính nó là primary. Một dòng `slave <master-id>` cho thấy đây là replica theo master có ID tương ứng.

Một node có thể trả kết quả khác node khác khi đang failover hoặc network partition; muốn chẩn đoán nên đọc **nhiều data nodes** chứ không chỉ một.

## 11. Flags node: master, slave, myself, fail?, fail

Những flags quan trọng từ `CLUSTER NODES`:

| Flag | Ý nghĩa |
| --- | --- |
| `myself` | Node thuộc dòng này chính là node đang trả `CLUSTER NODES`. |
| `master` | Node là primary theo topology mà node đang hỏi biết. |
| `slave` | Node là replica, theo một master khác. Tên cũ trong output vẫn có thể được dùng. |
| `fail?` | Node **PFAIL (possibly failing)**: nghi ngờ không phản hồi theo góc nhìn của node quan sát. |
| `fail` | Node được đánh giá **FAIL** theo cơ chế phát hiện lỗi của Cluster. |
| `handshake` | Node mới đang trong quá trình handshake/xác lập thông tin thành viên. |
| `noaddr` | Node chưa có địa chỉ hợp lệ để liên lạc. |
| `nofailover` | Cờ liên quan việc không tham gia tự failover, tùy cấu hình/phiên bản. |

`fail?` **không đồng nghĩa `fail`**. Một node có thể bị PFAIL do một đường mạng lỗi ngắn, rồi hồi phục khi nhận phản hồi. FAIL là mức xác nhận mạnh hơn dựa trên trao đổi báo cáo lỗi và điều kiện của Cluster.

Không nhầm `link-state disconnected` với `FAIL`: link-state phản ánh kết nối bus theo node quan sát, còn FAIL có ý nghĩa trong state machine của cluster. Cả hai hữu ích để chẩn đoán, nhưng không thay cho kiểm tra toàn bộ topology và dữ liệu.

## 12. PFAIL và FAIL: từ nghi ngờ tới xác nhận

Redis Cluster có cơ chế phát hiện lỗi theo vòng kiểm tra và thời hạn:

1. Một node không nhận phản hồi phù hợp từ peer trong khoảng liên quan đến `cluster-node-timeout`.
2. Nó có thể đánh dấu peer **PFAIL**, một nhận định **cục bộ**.
3. Các primary trao đổi báo cáo lỗi qua cluster bus.
4. Khi đáp ứng điều kiện xác nhận (bao gồm **đa số các primary giữ slot** theo cơ chế Cluster), một primary có thể đánh dấu node đó **FAIL** và phát tán trạng thái FAIL.
5. Nếu node FAIL là primary và còn replica hợp lệ, các replica có thể tham gia quy trình bầu chọn failover.

```text
Node A thấy B chậm
       |
       v
A: B = PFAIL
       |
   Gossip + reports
       |
  Đạt điều kiện majority các primary có quyền
       |
       v
B = FAIL -> phổ biến trong Cluster
       |
       +-- Có replica khỏe: cân nhắc failover
       |
       +-- Không replica: slot chưa có primary thay thế
```

**Cẩn thận:** bản chất “một peer đang PFAIL” không phải lời khẳng định rằng B đã crash hoàn toàn. Có thể chỉ đường bus bị tắc hoặc node A gặp sự cố mạng. Việc xác nhận FAIL qua nhiều primary giảm nguy cơ đưa ra quyết định chỉ dựa trên nhận định của một node.

### CLUSTER NODE TIMEOUT ảnh hưởng gì?

Ví dụ cấu hình:

```conf
cluster-node-timeout 15000
```

Giá trị 15.000 ms là một **tham số nội bộ ảnh hưởng phát hiện lỗi và cơ chế liên quan**, **không phải cam kết RTO 15 giây**. Thời gian phục hồi còn gồm gossip, election, promotion, client refresh/reconnect và phục hồi ứng dụng.

Chọn timeout quá thấp khi network có jitter, GC pause hoặc disk stalls có thể gây false positive/failover không cần thiết. Quá cao làm thời gian phát hiện lỗi lâu. Phải đo theo failure domain và SLO thực tế.

## 13. CLUSTER INFO: tình trạng toàn cụm qua góc nhìn một node

```redis
CLUSTER INFO
```

Phản hồi dạng text theo trường, ví dụ minh họa:

```text
cluster_state:ok
cluster_slots_assigned:16384
cluster_slots_ok:16384
cluster_slots_pfail:0
cluster_slots_fail:0
cluster_known_nodes:6
cluster_size:3
cluster_current_epoch:8
cluster_my_epoch:2
```

| Trường | Đọc như thế nào? |
| --- | --- |
| `cluster_state:ok/fail` | Trạng thái sẵn sàng của Cluster theo node được hỏi và các policy liên quan. |
| `cluster_slots_assigned` | Số slot đã được phân công cho node. Mục tiêu của Cluster đầy đủ thường là 16.384. |
| `cluster_slots_ok` | Slot thuộc trạng thái có thể phục vụ theo tiêu chí Cluster. |
| `cluster_slots_pfail` | Slot được gắn với tình trạng primary có dấu hiệu PFAIL theo cách báo cáo. |
| `cluster_slots_fail` | Slot gắn với trạng thái FAIL theo cách báo cáo. |
| `cluster_known_nodes` | Tổng số node mà node đang hỏi biết, gồm primary/replica. |
| `cluster_size` | Số **primary đang phục vụ slot**, không phải tổng số Redis process. |
| `cluster_current_epoch` | Epoch cấu hình hiện tại của Cluster node theo quan sát. |
| `cluster_my_epoch` | Epoch liên quan tới node đang hỏi. |

**Một Cluster có 6 node nhưng `cluster_size:3` là bình thường** nếu 3 primary giữ slot và 3 replica sao chép. Không báo lỗi vì số này không bằng 6.

`cluster_state:ok` **không chứng minh dữ liệu đã bền trên disk**, mọi replica đã đồng bộ hoặc p99 Java API đạt SLO. Kết hợp dữ liệu trong `CLUSTER INFO` với `INFO replication`, `INFO persistence`, application metrics, và fault injection có kiểm soát.

### Full coverage

Redis Cluster có cấu hình `cluster-require-full-coverage` (thường được bật theo mặc định ở nhiều deployment). Khi yêu cầu full coverage, nếu một số slot không có primary phục vụ, **toàn Cluster có thể từ chối phần lớn thao tác dữ liệu** thay vì chỉ ảnh hưởng slot bị thiếu.

Tắt yêu cầu full coverage có thể cho phép **những slot vẫn còn phục vụ tiếp tục nhận request** trong một số tình huống, nhưng **không biến các slot mất thành dữ liệu khả dụng**, đồng thời tạo các rủi ro consistency/partial outage mà ứng dụng phải xử lý. Đây là quyết định kiến trúc cần thử nghiệm và phê duyệt, không phải một “mẹo sửa cluster_state:fail” trong production.

## 14. CLUSTER SHARDS, CLUSTER SLOTS và CLUSTER REPLICAS

Để biết slot thuộc primary nào và có các replica nào, có thể dùng:

```redis
CLUSTER SHARDS
CLUSTER SLOTS
CLUSTER REPLICAS <full-primary-node-id>
```

**Lưu ý:**

- `CLUSTER SHARDS` (Redis 7.0+) trả thông tin phân bố slot, các node của mỗi shard và metadata liên quan. Đây là API được khuyến nghị cho client/topology discovery ở các bản Redis mới.
- `CLUSTER SLOTS` là lệnh cũ vẫn có tính tương thích rộng; ở các bản hiện đại nên cân nhắc chuyển sang `CLUSTER SHARDS` theo client hỗ trợ.
- `CLUSTER REPLICAS <node-id>` liệt kê các replica của một primary được chỉ định; node ID phải là **định danh đầy đủ** lấy từ Cluster, không dùng ID rút gọn của sơ đồ.
- Không cố parse một format text cố định cho `CLUSTER SHARDS`: RESP2/RESP3 và thư viện Java có thể biểu diễn nested arrays/maps theo kiểu khác nhau.
- Metadata trả về phản ánh topology tại **thời điểm hỏi**; trong resharding/failover, client phải có cơ chế cập nhật.

### Shard là gì?

Trong Redis Cluster, một **shard** thường được hiểu là **một primary và các replica của primary đó**, phục vụ một tập hash slot. Không coi “shard” là một file hoặc một database index khác nhau.

```text
Shard 1
  primary A -> slots 0..5460
  replica A1
  replica A2

Shard 2
  primary B -> slots 5461..10922
  replica B1
```

Khi một replica được promote, shard đó vẫn có nhiệm vụ phục vụ **cùng tập slot** (trừ khi có thay đổi phân bố slot độc lập).

## 15. CLUSTER LINKS: kiểm tra kết nối cluster bus

Trong Redis 7.0+ có thể kiểm tra liên kết cluster bus:

```redis
CLUSTER LINKS
```

Lệnh này trả thông tin các kết nối bus mà **node đang hỏi** duy trì, gồm thông tin chiều kết nối và những trường quan sát buffer/connection, tùy phiên bản. Nó **không** phải danh sách kết nối Java gửi GET/SET.

Kết hợp:

```redis
CLUSTER NODES
CLUSTER LINKS
CLUSTER INFO
INFO clients
INFO stats
```

### Khi data port mở nhưng Cluster báo lỗi

Ví dụ trên lab:

```text
Java -> TCP 7000 thành công
Node A -> bus 17001 của Node B bị firewall chặn
Node A -> CLUSTER NODES: B disconnected hoặc fail?
Cluster INFO: có slot PFAIL/FAIL sau khi lỗi lan rộng
```

Nguyên nhân có thể là:

1. Firewall chưa mở **bus port**, dù data port vẫn mở.
2. Node quảng bá địa chỉ sai do Docker/NAT.
3. TLS cluster bus/peer certificate không tương thích.
4. Network mất gói, jitter hoặc CPU/pause khiến gossip bị trễ.
5. Node bị crash/restart, hoặc cấu hình Cluster lưu trên volume bị thay đổi sai.

**Không** kết luận đây là “Redis GET không hoạt động” mà không kiểm tra hai đường mạng và trạng thái các primary. Trong production, đo kỹ link flap, lỗi I/O, packet loss, reconnect và timeout.

## 16. Failover nội bộ Redis Cluster: replica thay primary

Giả sử B giữ slots `5461–10922` và replica B1 còn khỏe.

```text
Primary B       Replica B1       Primary A/C
    |                |               |
    X crash          |               |
                     |<-- FAIL gossip|
                     |               |
                 chờ/election        |
                     |<-- votes ------|
                     |               |
                B1 promote           |
                     |               |
          nhận slots của B           |
                     |               |
          Java refresh mapping -----> B1
```

Các bước khái quát:

1. Các primary phát hiện lỗi B, trao đổi gossip và đánh dấu B **FAIL** khi đủ điều kiện.
2. Replica của B đủ điều kiện sẽ tìm cách xin failover authorization.
3. Các primary có quyền bầu tham gia quyết định theo **đa số phiếu** và epoch phù hợp.
4. Một replica được chọn và chuyển thành primary; cluster cập nhật **slot ownership/config epoch**.
5. Java cluster-aware client nhận redirect/refresh topology và chuyển request liên quan sang primary mới.
6. Node cũ nếu quay lại phải được đồng bộ/cấu hình theo topology mới; không coi node cũ tự trở thành primary của slots trước đó.

**Một nhóm replica chỉ giúp failover khi cluster còn đủ primary có quyền bầu và replica đủ điều kiện.** Nếu phân vùng mạng khiến một phía không có đa số primary, phía đó không thể tự đảm bảo quyền failover như nhóm majority.

### Replica eligibility và độ mới dữ liệu

Replica có thể bị hạn chế quyền bầu chọn nếu quá cũ so với primary, theo cấu hình và phiên bản của Cluster. Các tham số như `cluster-replica-validity-factor` liên quan điều kiện chọn replica; cấu hình thiếu thận trọng có thể tăng khả năng promote replica quá cũ và mất dữ liệu đã ACK.

Không tự giảm các ngưỡng này trên production chỉ để “failover cho bằng được”. **Availability** và **độ mới dữ liệu** là đánh đổi phải được định nghĩa trong RTO/RPO.

### Primary mất nhưng không có replica hợp lệ

Nếu shard B mất primary và không có replica đủ điều kiện, các slot của B không có nơi phục vụ. Chính sách full coverage quyết định phạm vi ảnh hưởng; không thể kỳ vọng Cluster tự xây lại dữ liệu từ các primary A/C vì **A/C không giữ bản sao slots của B**.

## 17. Failover không bảo đảm zero data loss

Replication thường **bất đồng bộ**. Một primary có thể trả ACK cho Java khi replica chưa nhận được lệnh ghi:

```text
T1 Java -> B: INCR lab:views:42
T2 B tăng counter; Java nhận ACK
T3 B crash trước khi B1 nhận cập nhật
T4 Cluster promote B1
T5 B1 có thể thiếu increment đã ACK ở T2
```

Đây là một tình huống **observed RPO** có thể khác 0 dù Cluster chuyển vai thành công. Replica phải đồng bộ đủ dữ liệu theo chính sách, nhưng không suy ra tất cả ACK đã được bảo toàn.

Các biện pháp giảm rủi ro gồm:

- Cân nhắc `min-replicas-to-write` / `min-replicas-max-lag` theo SLO và workload.
- Dùng `WAIT` / `WAITAOF` nếu Redis version/deployment hỗ trợ và nghiệp vụ cần mức xác nhận thêm; kiểm tra **kết quả thực tế**.
- Lưu dữ liệu quan trọng ở source of truth có durability phù hợp; Redis có thể giữ cache/derived state.
- Tạo `operationId` và idempotency cho các thao tác có thể retry hoặc xử lý lại.
- Diễn tập failover với **nhật ký write đã ACK độc lập Redis** để đo RPO thực tế.

**Không** mặc định `WAIT` biến replication thành đồng bộ tuyệt đối hoặc bảo đảm replica đã được chọn lên primary. Giám sát replication lag và kết quả restore theo nhiều kịch bản lỗi.

## 18. Client routing: MOVED, ASK và bảng slot

Redis Cluster yêu cầu client có khả năng định tuyến theo slot. Một luồng phổ biến:

```text
Client cần SET cart:{42}:items ...
          |
          v
hashSlot("cart:{42}:items")
          |
          v
Tra slot owner trong topology cache
          |
          +---- Đúng node: nhận reply bình thường
          |
          +---- MOVED: cập nhật owner và gửi tới node được chỉ định
          |
          +---- ASK: chuyển tạm thời tới target, gửi ASKING trước lệnh
```

### MOVED — chuyển hướng ổn định

```text
-MOVED 1234 10.0.0.12:7001
```

Nghĩa là server được hỏi không còn/không phải chủ slot 1234, và client nên gửi lệnh tới node được chỉ định, đồng thời refresh slot map theo cơ chế client. **Đừng hardcode port** dựa vào ví dụ nếu Cluster thực dùng hostname, TLS hoặc announce config khác.

### ASK — chuyển hướng tạm trong resharding

```text
-ASK 1234 10.0.0.13:7002
```

Trong quá trình slot đang được di chuyển (ví dụ các trạng thái migrating/importing), node nguồn có thể trả ASK để client gửi **lời gọi cụ thể** sang node đích, thường cần `ASKING` trên kết nối đó trước request. Đây **không phải** tín hiệu đổi vĩnh viễn slot owner trong bản đồ client.

### redis-cli hỗ trợ Cluster

```bash
redis-cli -c -h 127.0.0.1 -p 7000 GET cart:{42}:items
redis-cli -c -h 127.0.0.1 -p 7000 SET cart:{42}:items "demo"
```

Tham số `-c` cho phép redis-cli theo dõi redirect Cluster. Với Java, chọn `RedisClusterClient`/cluster-aware client; đừng tự viết vòng redirect vô hạn mà không có giới hạn số lần/thời gian.

### Timeout không phải MOVED

Một lệnh ghi có thể **đã chạy** nhưng client mất reply do failover. Không gửi lại `INCR` hay `XADD ... *` một cách vô điều kiện vì có thể tạo count/event trùng. Redirect rõ ràng và unknown outcome là hai trường hợp lỗi khác nhau.

## 19. Multi-key operations và phạm vi nguyên tử

Trong mô hình Redis Cluster thông dụng, nhiều lệnh nhiều key, transactions và script/function yêu cầu các key liên quan thuộc **cùng hash slot**, trừ một số lệnh đặc biệt được triển khai với semantics riêng.

```redis
CLUSTER KEYSLOT cart:{42}:items
CLUSTER KEYSLOT cart:{42}:total
```

Khi hai key cùng slot, có thể thiết kế thao tác nhiều key liên quan:

```redis
MULTI
HSET cart:{42}:items sku-9 2
INCRBY cart:{42}:total 200
EXEC
```

Ví dụ chỉ minh họa sự ràng buộc **cùng slot**. Không dùng để suy ra mọi quy tắc nghiệp vụ checkout đã được bảo vệ: vẫn cần validation, transaction semantics, idempotency và đồng bộ với database bên ngoài.

Nếu key thuộc slot khác nhau, Redis có thể trả:

```text
-CROSSSLOT Keys in request don't hash to the same slot
```

Đây là **lỗi thiết kế key/operation**, không phải lỗi mạng tạm để retry không giới hạn. Thay tên key, tổ chức hash tag phù hợp, hoặc chia workflow thành các đơn vị khác có hợp đồng nhất quán rõ ràng.

### Transaction không chạy xuyên nhiều primary

Một Redis transaction hoặc Lua/Functions trên một node không tạo ACID transaction phân tán đồng thời cho các slot ở nhiều primary. Khi nghiệp vụ cần phối hợp giỏ hàng, tồn kho, thanh toán ở các nguồn khác nhau, dùng cơ chế nguồn dữ liệu chính, outbox/saga hoặc thiết kế phân vùng business phù hợp.

## 20. Cấu hình lab cho Redis Cluster nodes

Ví dụ cho **một node test** data port 7000:

```conf
port 7000
cluster-enabled yes
cluster-config-file nodes-7000.conf
cluster-node-timeout 15000

# Cân nhắc persistence theo mục tiêu RPO/RTO của lab.
appendonly yes
```

Một node khác có thể dùng data port `7001` với **cluster-config-file riêng**, không chia sẻ cùng file trong cùng thư mục. Một bộ lab sáu data nodes dùng các port:

```text
Primary candidates / Cluster data nodes:
127.0.0.1:7000
127.0.0.1:7001
127.0.0.1:7002
127.0.0.1:7003
127.0.0.1:7004
127.0.0.1:7005

Bus ports mặc định:
17000, 17001, 17002, 17003, 17004, 17005
```

**Không khẳng định trước node 7000 chắc chắn làm primary của slot 0..5460 sau khi tự động tạo cluster:** công cụ create có thể chọn role/slot layout tùy topology, nên phải kiểm tra `CLUSTER NODES` và `CLUSTER SHARDS` sau khi tạo.

### nodes.conf khác redis.conf

`cluster-config-file` như `nodes-7000.conf` là **tệp metadata Cluster do Redis tự duy trì**, chứa node ID, membership, role, epoch, slot ownership và những thông tin liên quan. Nó **không phải** file cấu hình thường để người vận hành chỉnh tay. Mỗi node cần thư mục runtime ghi được, và mỗi node có **file riêng**.

Nếu xóa/reuse metadata không phù hợp, node có thể mang ID mới, xung đột cấu hình, topology sai hoặc cần quy trình join lại cluster. Chỉ reset/forget/migrate node qua runbook Cluster chính thức, không sửa file bằng text editor khi service đang chạy.

### Bật AOF không tự đảm bảo failover

AOF/RDB áp dụng cho mỗi Redis data node và backup theo môi trường. Cluster vẫn có replication bất đồng bộ, phân vùng mạng và timeout. Đừng coi `appendonly yes` là cam kết tất cả writes được giữ qua mọi kiểu lỗi.

### Tạo Cluster mới trong môi trường hoàn toàn cách ly

Khi sáu Redis nodes **trống dữ liệu, chưa thuộc Cluster khác, chỉ chạy trong lab được phép**, có thể dùng lệnh điều phối:

```bash
redis-cli --cluster create   127.0.0.1:7000 127.0.0.1:7001 127.0.0.1:7002   127.0.0.1:7003 127.0.0.1:7004 127.0.0.1:7005   --cluster-replicas 1
```

Lệnh này **thực hiện cấu hình/tạo cluster**, không chỉ đọc thông tin. Không chạy trên production, node chứa dữ liệu quan trọng hoặc host đang có Cluster khác. Với Windows PowerShell, ký tự tiếp dòng shell khác Bash; nên nhập thành một dòng hoặc theo syntax PowerShell phù hợp.

Sau đó kiểm tra:

```bash
redis-cli -p 7000 CLUSTER INFO
redis-cli -p 7000 CLUSTER NODES
redis-cli -p 7000 CLUSTER SHARDS
redis-cli --cluster check 127.0.0.1:7000
```

## 21. Java Lettuce: RedisClusterClient thay vì RedisClient thường

Ví dụ Java Lettuce trên **Cluster lab**:

```java
import io.lettuce.core.cluster.RedisClusterClient;
import io.lettuce.core.cluster.api.StatefulRedisClusterConnection;

public class RedisClusterTopologyExample {
    public static void main(String[] args) {
        RedisClusterClient client = RedisClusterClient.create(
                "redis://127.0.0.1:7000");

        try (StatefulRedisClusterConnection<String, String> connection =
                     client.connect()) {
            var redis = connection.sync();

            String profile = "lab:cluster:{42}:profile";
            String counter = "lab:cluster:{42}:views";

            redis.set(profile, "active");
            long views = redis.incr(counter);

            System.out.println("Profile = " + redis.get(profile));
            System.out.println("Views = " + views);
        } finally {
            client.shutdown();
        }
    }
}
```

**Giải thích:**

- Dùng `RedisClusterClient` để client tính slot, hỏi topology và xử lý redirect Cluster.
- Seed endpoint `127.0.0.1:7000` chỉ là điểm khởi đầu; với production nên có cấu hình seed nodes và topology refresh phù hợp, không phụ thuộc một địa chỉ duy nhất.
- `{42}` làm hai key cùng slot; tuy nhiên **code ví dụ không tạo transaction**, nên hai lời gọi `SET` và `INCR` vẫn độc lập.
- Khi node đổi primary, cần client refresh topology, reconnect và xử lý exception, deadline; **không** retry mù `INCR` nếu đã gửi mà mất reply.
- Nếu sử dụng TLS/ACL, phải cấu hình chứng thực/định tuyến phù hợp cho **tất cả endpoints mà Cluster quảng bá**.

### Refresh topology trong ứng dụng thật

Lettuce có các tùy chọn như **periodic topology refresh** và **adaptive refresh khi có redirect/connection event** tùy phiên bản. Nên thiết lập sau khi đối chiếu API dependency thực tế, có giới hạn tần suất và đo số lần cập nhật topology. Không giả định tên builder hoặc default của mọi Lettuce release giống nhau.

### Read from replica

Khi muốn tối ưu đọc, một số client hỗ trợ `ReadFrom.REPLICA_PREFERRED` hoặc cấu hình tương đương. Điều này **đổi mô hình nhất quán đọc**: replica có thể lag. Chỉ dùng cho workload chấp nhận stale, đo replication lag và xử lý role switch.

## 22. Phát hiện lỗi Cluster và Redis Streams

Redis Streams là một **Redis key**; key Stream cũng thuộc đúng một hash slot. Nếu `orders:{tenant42}:events` thuộc primary B thì replicas của B sao chép Stream đó cùng metadata theo cơ chế replication/persistence.

Sau khi B failover cần kiểm tra:

```redis
CLUSTER KEYSLOT orders:{tenant42}:events
XINFO STREAM orders:{tenant42}:events
XINFO GROUPS orders:{tenant42}:events
```

Tùy permission/endpoint, có thể kiểm tra pending:

```redis
XPENDING orders:{tenant42}:events group:billing
```

**Đây là ví dụ tên group**: `XPENDING` chỉ chạy được khi Stream và group tồn tại. Các group, pending entries và event payload có thể chịu rủi ro lag/mất write chưa replication/durable, nên không chỉ nhìn `cluster_state:ok` rồi kết luận queue khỏe.

Ứng dụng Java worker cần khôi phục connection, đảm bảo consumer group tiếp tục, xác nhận task chưa ACK và dùng idempotency để tránh side effect trùng. Nếu cần xử lý message từ nhiều shard/Streams, phải thiết kế consumer per shard/group hoặc điều phối phù hợp — không tự kỳ vọng một XREADGROUP xuyên mọi primary có transaction chung.

## 23. Networking, container và NAT: sai địa chỉ có thể làm Cluster không lên

Trong Docker/Kubernetes, data node có thể công bố địa chỉ nội bộ chỉ route được trong một network namespace. Ví dụ:

```text
Node quảng bá: 172.18.0.4:7000@17000
Java ở host khác: không route tới 172.18.0.4
=> redis-cli -c / Java client nhận MOVED nhưng vẫn không kết nối được
```

Những yếu tố cần kiểm tra:

- Data port và bus port **đều phải thông** giữa các node theo quy tắc Cluster.
- Các địa chỉ/hostname được công bố phải có thể truy cập từ những client và peer có liên quan.
- Tùy Redis version, cấu hình `cluster-announce-ip`, `cluster-announce-port`, `cluster-announce-bus-port` hoặc cách announce hostname cần khớp triển khai.
- NAT/container port mapping có thể phá giả định bus port = data port + 10000 nếu không chỉnh announce/port thực tế.
- TLS giữa các node và client phải đồng nhất với port/protocol mà peer đang dùng.
- Node IDs và `nodes.conf` cần persistence theo thiết kế Kubernetes/volume; không dùng chung file runtime của nhiều pod.

**Không chạy production Redis Cluster chỉ với nhiều container trên một VM rồi gọi đó là HA host-level.** Đây là mô hình lab để quan sát routing, còn sự cố host vẫn có thể làm mọi node ngừng hoạt động cùng lúc.

## 24. Quan sát và cảnh báo các trạng thái node

| Metric / công cụ | Ý nghĩa | Cách dùng |
| --- | --- | --- |
| `CLUSTER INFO cluster_state` | Cluster đang thấy ok/fail theo node | Alert khi fail kéo dài, xác minh trên nhiều node |
| `cluster_slots_assigned/ok/pfail/fail` | Độ phủ và trạng thái slot | Cảnh báo slot thiếu/FAIL, phân biệt topology changes |
| `cluster_known_nodes` | Số node được biết | Phát hiện node rơi khỏi cluster |
| `cluster_size` | Số primary đang giữ slot | Không nhầm với số node toàn cluster |
| `CLUSTER NODES flags` | `master/slave/fail?/fail/handshake` | Chẩn đoán role, link và lỗi node |
| `CLUSTER LINKS` | Liên kết cluster bus và trạng thái liên quan | Điều tra bus disconnect, buffer, network/TLS |
| `INFO replication` | Replica lag/role/link | Đo khả năng sẵn sàng failover |
| `INFO persistence` | AOF/RDB/save/rewrite state | Liên hệ RPO/backup với HA |
| CPU, RAM, disk, network | Bottleneck, latency, eviction, packet loss | Phân biệt lỗi node thật với quá tải |
| Java client redirects/reconnect | MOVED/ASK, timeout, topology refresh | Đo impact thực lên ứng dụng |
| API p95/p99, error rate | Business readiness | Chỉ số SLO cuối cùng |

### Chẩn đoán theo triệu chứng

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
| --- | --- | --- |
| Node hiện `fail?` | Mất PONG theo timeout, network jitter, pause | `CLUSTER NODES` từ nhiều node, bus connectivity |
| Node hiện `fail` | Đã đạt điều kiện báo FAIL | Bầu failover, replica đủ điều kiện, epoch |
| `handshake` lâu | Node chưa hoàn thành nhận diện/gossip | Port, announce IP, ACL/TLS, node ID |
| Data port dùng được, bus `disconnected` | Firewall/TLS/route bus port | Kiểm tra bus và `CLUSTER LINKS` |
| `cluster_state:fail` | Slot missing/down hoặc policy coverage | `CLUSTER INFO`, phân bố slots, node flags |
| MOVED lặp sau failover | Client slot map cũ, topology refresh lỗi | Cluster-aware client, addresses advertised |
| ASK trong lúc reshard | Slot đang di chuyển | Kiểm tra migrating/importing, migration progress |
| CROSSSLOT | Multi-key nằm các hash slot khác nhau | Hash tags/key design, không retry mù |
| Replica được promote nhưng mất write | Replication lag trước failover | RPO với external ACK ledger, idempotency |
| Cluster đủ node nhưng thiếu slot | Một số slot chưa được assign/không có primary | Kiểm tra ownership, runbook sửa topology |
| Node cũ quay lại bất thường | Metadata/epoch/role lệch | Không sửa tay `nodes.conf`, kiểm cluster membership |

## 25. Diễn tập failover và đo RTO/RPO

**Chỉ thực hiện fault injection trên Redis Cluster lab/staging được phép.** Không dùng `DEBUG SEGFAULT`, dừng node, chặn bus port hoặc chạy `CLUSTER FAILOVER` trên production/shared cluster để “thử cho biết”.

### Diễn tập chủ động trên lab

Một replica có thể yêu cầu chuyển role có điều phối bằng:

```redis
CLUSTER FAILOVER
```

Lệnh này chạy **trên replica phù hợp**, để yêu cầu một failover có điều phối theo cơ chế Redis Cluster. Có những mode `FORCE`/`TAKEOVER` với rủi ro split-brain/data loss lớn hơn, **không dùng tùy tiện** và chỉ dành cho tình huống vận hành đặc biệt.

Một bài đo hợp lệ:

1. Dùng `CLUSTER NODES` và `CLUSTER SHARDS` xác nhận primary/replica.
2. Đưa các write marker có thứ tự, ghi ACK vào **nguồn dữ liệu độc lập** với Redis.
3. Ghi mốc T0 khi tạo fault theo runbook được phê duyệt.
4. Theo dõi PFAIL → FAIL (nếu phù hợp), election, promotion và config epoch.
5. Đo Redis data readiness, Java client reconnect, API/worker đạt latency/throughput mục tiêu.
6. Sau chuyển vai, kiểm tra **mọi write được ACK trước sự cố**, không chỉ ID cuối.
7. Đối soát Streams, groups/pending, TTL và các side effects ngoài Redis.
8. Tổng hợp observed RTO/RPO, connection errors, MOVED/ASK, retry duplicate và khuyến nghị.

### Mục tiêu so với kết quả đo

```text
RTO mục tiêu: 30 s
T0 primary fail
T1 FAIL observed             11 s
T2 replica promoted          17 s
T3 Java reconnect            23 s
T4 API business-ready        35 s
=> Observed business RTO = 35 s, KHÔNG ĐẠT mục tiêu

ACKed writes: 1000
Recovered and verified: 999
=> Lost ACKed writes: 1 (RPO thời gian đo riêng theo ACK timestamps)
```

Đây là số liệu **minh họa**, không đại diện hiệu năng Redis thật. Một lần đo không đủ chứng minh SLA; lặp lại trên nhiều kịch bản và ghi đầy đủ điều kiện phần cứng, mạng, replication lag.

## 26. Bài thực hành

### Bài A — Đọc role và slot ownership

Trên Cluster lab sáu node:

```redis
CLUSTER INFO
CLUSTER NODES
CLUSTER SHARDS
```

Ghi bảng cho từng node: ID, endpoint, bus port, flags, master-id, slot range, link-state. Giải thích vì sao `cluster_known_nodes:6` và `cluster_size:3` không mâu thuẫn.

### Bài B — Hash slot, same-slot và CROSSSLOT

```redis
CLUSTER KEYSLOT cart:{42}:items
CLUSTER KEYSLOT cart:{42}:total
CLUSTER KEYSLOT cart:{77}:items
```

Dự đoán hai key nào cùng slot. Tạo một thao tác nhiều key hợp lệ trên hai key cùng hash tag; thử thiết kế đa key khác slot trên lab và giải thích `CROSSSLOT`. Tại sao không đặt tất cả key vào `{all}`?

### Bài C — Phân biệt data port và bus port

Với các node `7000`–`7005`, liệt kê bus ports mặc định và xem `CLUSTER NODES` / `CLUSTER LINKS`. Thiết kế ma trận firewall gồm đường Java→data ports và node↔bus ports. Nếu chặn bus port khi data port vẫn mở, mong đợi những triệu chứng gì?

**Không thực hiện chặn cổng trên cluster dùng chung**; chỉ mô phỏng trên lab cô lập.

### Bài D — PFAIL, FAIL và quá trình promote

Vẽ state machine:

```text
Healthy -> PFAIL (local suspicion) -> FAIL (cluster confirmation)
                                 |
                                 +-> Có replica và majority: failover
                                 +-> Không: slot outage/cluster degradation
```

Giải thích vì sao timeout 15 giây không bằng business RTO 15 giây; phân biệt `fail?` với `fail` và vai trò majority của các primary giữ slot.

### Bài E — Routing khi reshard

Giả định client biết slot 1200 do A giữ, nhưng Cluster đang chuyển slot sang B:

- Khi nào nhận `ASK`, khi nào `MOVED`?
- Vì sao `ASKING` không phải tín hiệu sửa slot map vĩnh viễn?
- Java client cần giới hạn redirect và làm gì khi reply của một write bị mất?
- `CROSSSLOT` có phải lỗi được giải quyết bằng thêm retry không?

### Bài F — Thiết kế Cluster cho nền tảng học tập

Ứng dụng có 20 Java services, nhiều tenant, Redis Hash cho profile, Sorted Set cho ranking và Streams theo tenant.

1. Đề xuất key pattern và hash tags cho tập key thực sự cần thao tác nhiều key.
2. Chọn số primary/replica dựa vào RAM/tải, không suy từ số tenant một cách máy móc.
3. Đặt replica sang failure domain phù hợp, tránh primary/replica của cùng shard cùng lỗi.
4. Cấu hình client cluster-aware với nhiều seed nodes, topology refresh, timeout và idempotency.
5. Định nghĩa monitor cho slot coverage, node flags, bus links, replication lag, RTO/RPO.
6. Giải thích cách xử lý nếu một Stream shard mất primary và replica bị trễ.
7. Dự kiến phương án backup/restore khi mất toàn zone, không chỉ failover một node.

## 27. Câu hỏi tự đánh giá

1. Redis Cluster có bao nhiêu hash slot và mục đích của slot là gì?
2. Primary khác replica ở vai trò sở hữu slot và quyền ghi thế nào?
3. Replica có giữ bản sao của toàn bộ Cluster không?
4. Vì sao Redis Cluster không cần Sentinel để bầu failover?
5. Hash tag `{42}` giúp gì cho multi-key operation?
6. Đặt mọi key vào `{all}` làm mất lợi ích nào?
7. Cluster bus truyền những loại thông tin nào?
8. Vì sao node cần data port và bus port?
9. Bus port mặc định cho data port 7000 là bao nhiêu?
10. `CLUSTER NODES` trả gì và `myself` có nghĩa gì?
11. Tên flag `slave` trong output có còn có thể xuất hiện không?
12. `fail?` khác `fail` ở cấp độ xác nhận lỗi nào?
13. Vì sao `disconnected` không tự đồng nghĩa node đã FAIL?
14. `cluster_known_nodes` khác `cluster_size` thế nào?
15. `cluster_slots_assigned` khác `cluster_slots_ok`?
16. Khi một primary không có replica sống, slot của nó ra sao?
17. Redis Cluster bầu failover cần vai trò của majority những node nào?
18. Config epoch liên quan topology, không phải timestamp nghiệp vụ, vì sao?
19. `CLUSTER SHARDS` khác `CLUSTER SLOTS` về mục đích và phiên bản?
20. `CLUSTER LINKS` dùng để kiểm tra traffic của client hay cluster bus?
21. MOVED khác ASK thế nào khi slot migration?
22. Java client vì sao cần RedisClusterClient thay vì IP primary cố định?
23. Replica read gây rủi ro consistency nào?
24. Sau promote có thể mất write primary đã ACK không?
25. Vì sao `cluster_node_timeout` không phải RTO?
26. Cluster có làm transaction xuyên các primary thành ACID không?
27. Khi nào nên dùng Redis Cluster thay Sentinel và khi nào không cần sharding?
28. Vì sao metadata `nodes.conf` cần writable và riêng cho từng node?
29. Việc mở data ports có đủ nếu bus ports đang bị firewall chặn không?
30. RPO/RTO của ứng dụng Java nên đo bằng bằng chứng nào?

## 28. Kết luận

**Redis Cluster kết hợp phân vùng dữ liệu và tự phục hồi theo từng shard.** Các **primary** sở hữu tập hash slot, các **replica** sao chép dữ liệu từ một primary cụ thể và có thể được promote khi đủ điều kiện. **Cluster bus** là kênh trao đổi nội bộ giữa các node cho gossip, phát hiện lỗi, cấu hình slot và failover; Java client vẫn gửi dữ liệu qua **data port**.

Để đọc đúng trạng thái Cluster, hãy dùng `CLUSTER NODES` phân tích node IDs, role, `fail?`/`fail`/`handshake`, master-id và link-state; dùng `CLUSTER INFO` để xem độ phủ slot và sức khỏe Cluster, `CLUSTER SHARDS` để biết topology primary/replica, `CLUSTER LINKS` để chẩn đoán cluster bus. Khi slot/role thay đổi, một **cluster-aware Java client** cần xử lý `MOVED`/`ASK`, refresh topology, reconnect và các ghi có kết quả chưa rõ.

Cluster không tự mang lại giao dịch xuyên slot, consistency mạnh khi đọc replica hay **zero data loss** qua failover. Cần đo replication lag, backup/persistence, RPO/RTO, chọn hash tag có chủ đích và bố trí primary/replica ở những failure domain phù hợp. Chỉ khi mô hình dữ liệu, mạng, Java client và quy trình phục hồi đồng bộ với nhau, Cluster mới giúp tăng hiệu năng và tính sẵn sàng thực tế.

### Tài liệu tham khảo

- Redis Docs — [Redis Cluster specification](https://redis.io/docs/latest/operate/oss_and_stack/reference/cluster-spec/): slot, gossip, node failure detection, failover, consistency.
- Redis Docs — [Scale with Redis Cluster](https://redis.io/docs/latest/operate/oss_and_stack/management/scaling/): vận hành Redis Cluster và các topology.
- Redis command reference — [CLUSTER NODES](https://redis.io/docs/latest/commands/cluster-nodes/), [CLUSTER INFO](https://redis.io/docs/latest/commands/cluster-info/).
- Redis command reference — [CLUSTER SHARDS](https://redis.io/docs/latest/commands/cluster-shards/), [CLUSTER SLOTS](https://redis.io/docs/latest/commands/cluster-slots/), [CLUSTER LINKS](https://redis.io/docs/latest/commands/cluster-links/).
- Redis command reference — [CLUSTER FAILOVER](https://redis.io/docs/latest/commands/cluster-failover/), [CLUSTER KEYSLOT](https://redis.io/docs/latest/commands/cluster-keyslot/), [READONLY](https://redis.io/docs/latest/commands/readonly/).
- Redis Docs — [Replication](https://redis.io/docs/latest/operate/oss_and_stack/management/replication/), [Persistence](https://redis.io/docs/latest/operate/oss_and_stack/management/persistence/).

