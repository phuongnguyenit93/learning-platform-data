# Triển khai Sentinel hoặc Cluster qua nhiều vùng lỗi

## 1. Mục tiêu bài học

Sau bài này, người học có thể:

- Giải thích **vùng lỗi (failure domain)** và vì sao Redis đặt trên nhiều máy nhưng chung một vùng lỗi vẫn có thể ngừng phục vụ đồng thời.
- Chọn **Redis Sentinel** khi cần một tập dữ liệu Redis với cơ chế chuyển primary tự động, hoặc **Redis Cluster** khi cần phân mảnh dữ liệu và mở rộng năng lực ghi.
- Thiết kế topology qua ít nhất ba vùng lỗi độc lập, nhận diện quorum, quyền bầu chọn, đường truyền replication và tình huống mất một Availability Zone (AZ).
- Triển khai mô hình minh họa, kiểm tra trạng thái, thực hiện diễn tập failover, đo RPO/RTO và đưa client Java trở lại hoạt động.
- Xác định giới hạn của replication bất đồng bộ, các rủi ro phân vùng mạng, bảo mật nội bộ và yêu cầu backup/khôi phục.

**Ngữ cảnh:** Redis là hệ thống dữ liệu khóa–giá trị hỗ trợ String, Hash, Set, Sorted Set, Streams, TTL và lưu bền. Một ứng dụng có thể dùng Redis để cache phiên đăng nhập, giới hạn tần suất, bảng xếp hạng hoặc xử lý luồng sự kiện. Triển khai nhiều vùng lỗi nhằm giảm thời gian ngừng dịch vụ khi mất host, rack hoặc AZ; bản thân Sentinel và Cluster không thay thế được thiết kế khóa, lựa chọn độ bền dữ liệu và quy trình khôi phục.

## 2. Hiểu đúng vùng lỗi và mục tiêu phục hồi

**Vùng lỗi** là tập thành phần có thể cùng ngừng hoạt động vì một nguyên nhân chung: một máy vật lý, rack, nguồn điện, switch, Availability Zone, region hoặc nhà cung cấp. Hai pod trên hai node nhưng cùng AZ vẫn cùng chịu rủi ro mất AZ; ba VM chạy chung một host không tạo ra ba vùng lỗi.

| Phạm vi | Ví dụ sự cố | Cách giảm phụ thuộc |
| --- | --- | --- |
| Process hoặc VM | Redis bị kill, hết bộ nhớ, máy reboot | Replica trên máy khác; giám sát và tự phục hồi tiến trình |
| Rack / network segment | Hỏng switch hoặc mất nguồn rack | Đặt primary, replica, Sentinel trên các rack khác nhau |
| Availability Zone | Mất điện hoặc đứt kết nối một AZ | Phân bố Redis và thành phần bầu chọn qua ba AZ |
| Region | Mất nhiều AZ hay mạng liên vùng | Kế hoạch DR theo region, backup ngoài region, kiểm thử restore |
| Lỗi logic | Xóa nhầm key, ghi sai dữ liệu, cấu hình TTL lỗi | Backup theo phiên bản, quyền tối thiểu, thử nghiệm khôi phục |

Phải xác định trước hai chỉ tiêu:

- **RTO (Recovery Time Objective):** thời gian ngừng phục vụ tối đa chấp nhận được khi xảy ra sự cố. Thời gian này bao gồm phát hiện lỗi, bầu chọn, promotion, cập nhật topology và client reconnect/retry.
- **RPO (Recovery Point Objective):** mức dữ liệu có thể mất tối đa, tính theo thời gian hoặc số lượng ghi. Redis replication mặc định **bất đồng bộ**, nên dù client đã nhận thành công, ghi gần thời điểm mất primary vẫn có thể chưa tới replica.

Ví dụ: cache có thể chấp nhận RPO vài giây và tái tạo dữ liệu từ database nguồn; dữ liệu thanh toán hoặc số dư tài khoản thường không nên chỉ dựa vào Redis replication để đạt RPO bằng không.

Đặt máy ở ba AZ làm tăng độ sẵn sàng trước sự cố một AZ, nhưng cũng tăng độ trễ, chi phí mạng và mức độ phức tạp vận hành. Hãy xác minh khả năng kết nối ổn định giữa các AZ và đo p99 latency dưới tải thực tế.

## 3. Sentinel hay Cluster?

| Tiêu chí | Redis Sentinel | Redis Cluster |
| --- | --- | --- |
| Mô hình dữ liệu | Một tập keyspace trên một primary; replica sao chép cùng tập dữ liệu | Keyspace chia **16.384 hash slot** trên nhiều primary |
| Mục tiêu chính | High availability cho mô hình một primary | High availability **và** mở rộng ngang bằng sharding |
| Khả năng ghi | Tập trung ở một primary | Phân tán trên nhiều primary, theo slot của key |
| Số lượng tối thiểu cho ví dụ qua 3 AZ | 1 primary + 2 replica + 3 Sentinel | 3 primary + 3 replica, mỗi primary có replica ở AZ khác |
| Cơ chế quyết định | Sentinel đạt quorum để xác định primary mất; bầu leader được đa số Sentinel chấp thuận | Các primary trong Cluster trao đổi trạng thái; failover cần đa số primary đủ điều kiện |
| Kết nối ứng dụng | Client hiểu Sentinel: tìm primary hiện tại theo tên logical | Client hiểu Cluster: biết slot map, xử lý MOVED/ASK |
| Giao dịch nhiều key | Có thể thực hiện trên một primary nếu các key cùng instance | Nhiều thao tác nhiều key yêu cầu cùng hash slot; cần hash tag khi phù hợp |
| Đổi topology | Sentinel chỉ định lại primary sau failover | Cần quản lý slot, replica, rebalance và failover |
| Phù hợp | Cache, session, rate limit hoặc workload vừa một primary | Dataset/throughput lớn, dữ liệu phân vùng được theo key |

**Quy tắc chọn:** Nếu giới hạn chủ yếu là độ sẵn sàng của một Redis instance và dữ liệu vẫn vừa một máy, Sentinel thường đơn giản hơn. Nếu cần thêm primary để chứa nhiều dữ liệu hoặc chia tải ghi, dùng Cluster và thiết kế lại key/access pattern. Cả hai mô hình đều có cửa sổ mất dữ liệu vì replication bất đồng bộ và không cung cấp tính nhất quán mạnh như một cơ sở dữ liệu giao dịch đồng bộ.

**Lưu ý:** Redis Cluster tự xử lý failover của các shard; thông thường **không đặt Sentinel lên cùng cụm Cluster** để điều phối một lần failover khác. Chọn đúng một cơ chế quản lý topology chính cho từng deployment.

## 4. Thiết kế Sentinel trên ba Availability Zone

### 4.1. Topology đề xuất

Ta cần ba Redis data node và ba Sentinel độc lập:

| AZ | Redis data node | Sentinel | Trạng thái ban đầu |
| --- | --- | --- | --- |
| AZ-A | redis-a — 10.20.1.10:6379 | sentinel-a — 10.20.1.11:26379 | redis-a là primary |
| AZ-B | redis-b — 10.20.2.10:6379 | sentinel-b — 10.20.2.11:26379 | redis-b là replica |
| AZ-C | redis-c — 10.20.3.10:6379 | sentinel-c — 10.20.3.11:26379 | redis-c là replica |

Địa chỉ trong bài chỉ để minh họa mạng nội bộ. Trong triển khai thật, xác nhận route, IP/DNS, security group, firewall và chứng chỉ tương ứng. Có thể đặt Sentinel cùng host Redis cho môi trường nhỏ, nhưng nên tách máy hoặc ít nhất tách failure domain khi yêu cầu availability cao. Số Sentinel **lẻ**, thường ba hoặc năm, giúp tổ chức đa số khi có sự cố; thêm Sentinel không làm tăng số bản sao dữ liệu.

~~~mermaid
flowchart TB
    subgraph A["AZ-A"]
        P["Redis primary A"]
        SA["Sentinel A"]
    end
    subgraph B["AZ-B"]
        RB["Redis replica B"]
        SB["Sentinel B"]
    end
    subgraph C["AZ-C"]
        RC["Redis replica C"]
        SC["Sentinel C"]
    end
    P -->|"replication bất đồng bộ"| RB
    P -->|"replication bất đồng bộ"| RC
    SA <-.->|"giám sát, bầu chọn"| SB
    SB <-.->|"giám sát, bầu chọn"| SC
    SC <-.->|"giám sát, bầu chọn"| SA
~~~

Nếu AZ-A ngừng hoạt động, sentinel-b và sentinel-c còn kết nối nhau. Với **quorum = 2** trên ba Sentinel, hai Sentinel có thể xác nhận primary đã mất và một Sentinel được đa số cho phép điều phối failover; redis-b hoặc redis-c có thể được nâng lên primary. Nếu AZ-B mất, primary redis-a vẫn hoạt động nhưng hệ thống giảm dự phòng; cần khôi phục replica mới trước sự cố tiếp theo.

### 4.2. Quorum không đồng nghĩa với số replica

Sentinel sử dụng hai loại đồng thuận liên quan nhưng khác nhau:

1. **Quorum:** tối thiểu bao nhiêu Sentinel cùng đánh giá primary là không thể truy cập để chuyển từ *SDOWN* (subjectively down) sang *ODOWN* (objectively down). Ví dụ cấu hình ba Sentinel và quorum 2.
2. **Đa số Sentinel:** một Sentinel muốn trở thành leader của lần failover phải có đủ phiếu chấp thuận từ đa số Sentinel đã biết; quorum được cấu hình cũng là ràng buộc cần đáp ứng. Với ba Sentinel, một Sentinel đơn độc không thể tự động chuyển primary.

Quorum của Sentinel tính trên **tiến trình Sentinel**, không tính trên Redis data node, AZ, hay số lượng replica. Hai Sentinel cùng AZ có thể đồng thời biến mất khi mất vùng đó, vì vậy cần phân tán các tiến trình bầu chọn theo vùng lỗi.

Cơ chế này giúp hạn chế failover sai khi có sự cố mạng cục bộ, nhưng không loại bỏ hoàn toàn trạng thái **hai primary nhìn từ hai phía partition**: primary cũ có thể tiếp tục phục vụ một số client khi đã bị đa số Sentinel coi là không sẵn sàng. Cần kết hợp cấu hình an toàn cho ghi, chuyển hướng client và quy trình xử lý phân vùng; không được coi Sentinel là giải pháp đảm bảo không bao giờ mất hay xung đột dữ liệu.

## 5. Triển khai Redis Sentinel từng bước

Ví dụ dưới đây minh họa Redis OSS trên ba VM Linux trong mạng riêng. Những cấu hình rút gọn dùng để giải thích topology; trước production phải bật ACL/TLS, bảo vệ file cấu hình và quản lý secret qua cơ chế riêng.

### Bước 1: Chuẩn bị máy và mạng

- Dùng các phiên bản Redis tương thích và đồng bộ giờ qua NTP trên cả sáu tiến trình.
- Cho phép client ứng dụng truy cập các Redis node cần thiết qua port dữ liệu **6379**, và client Sentinel-aware truy cập Sentinel qua **26379**. Chỉ cho phép Sentinel/Redis peer truy cập các cổng quản trị từ các subnet đã chỉ định.
- Mỗi Redis có data directory và quyền ghi riêng. Mỗi Sentinel có file cấu hình **có quyền ghi**, vì Sentinel cập nhật cấu hình khi topology thay đổi.
- Đặt primary và replica ở các AZ khác nhau, kiểm tra DNS/IP trong cả hai chiều, điều chỉnh timeout theo độ trễ đo được.

### Bước 2: Cấu hình data node

Trên **redis-a** (primary ban đầu), phần chính của redis.conf:

~~~conf
port 6379
bind 10.20.1.10
protected-mode yes
dir /var/lib/redis
appendonly yes
appendfsync everysec
~~~

Trên **redis-b** (replica ở AZ-B):

~~~conf
port 6379
bind 10.20.2.10
protected-mode yes
dir /var/lib/redis
appendonly yes
appendfsync everysec
replicaof 10.20.1.10 6379
replica-read-only yes
~~~

Trên **redis-c** (replica ở AZ-C), thay địa chỉ bind thành **10.20.3.10**, giữ các lựa chọn còn lại và replicaof trỏ về **10.20.1.10:6379**.

ACL và chứng thực replication phải được cấu hình đồng bộ: master cần cho phép replica xác thực, Sentinel cần một user đủ quyền giám sát và thực hiện failover, ứng dụng cần ACL riêng với quyền tối thiểu. Với mạng yêu cầu mã hóa, cấu hình TLS cho đường client, replica và Sentinel trước khi mở quyền kết nối.

**Chú ý về tính liên tục:** Nếu automation luôn chép lại dòng replicaof trỏ về redis-a mỗi lần restart, nó có thể đưa node về topology cũ sau khi Sentinel đã failover. Cơ chế khởi động phải tôn trọng cấu hình hiện hành do Sentinel điều phối và được thử nghiệm sau failover/restart.

### Bước 3: Cấu hình ba Sentinel

Trên **sentinel-a**, ví dụ sentinel.conf:

~~~conf
port 26379
bind 10.20.1.11
protected-mode yes
sentinel monitor app-cache 10.20.1.10 6379 2
sentinel down-after-milliseconds app-cache 10000
sentinel failover-timeout app-cache 180000
sentinel parallel-syncs app-cache 1
~~~

Trên **sentinel-b** và **sentinel-c**, cấu hình cùng tên logical **app-cache**, cùng endpoint primary ban đầu và quorum 2; thay bind lần lượt bằng **10.20.2.11** và **10.20.3.11**. Khởi chạy bằng chế độ Sentinel của Redis, chẳng hạn:

~~~bash
redis-server /etc/redis/sentinel.conf --sentinel
~~~

Các ngưỡng **10.000 ms** và **180.000 ms** là giá trị minh họa, không phải SLA bảo đảm thời gian failover. Phải cân đối phát hiện lỗi đủ nhanh với nguy cơ failover nhầm khi mạng liên AZ tăng độ trễ, máy chịu pause hoặc đồng hồ/tài nguyên quá tải.

Đảm bảo tiến trình Sentinel có quyền ghi lại sentinel.conf. Sau khi khởi động, các Sentinel cần thấy nhau và thấy replica; nếu không, kiểm tra firewall, authentication, đường replication và kết quả monitor trước khi diễn tập.

### Bước 4: Xác minh topology trước khi test lỗi

~~~bash
redis-cli -h 10.20.1.11 -p 26379 SENTINEL get-master-addr-by-name app-cache
redis-cli -h 10.20.1.11 -p 26379 SENTINEL master app-cache
redis-cli -h 10.20.1.11 -p 26379 SENTINEL replicas app-cache
redis-cli -h 10.20.1.11 -p 26379 SENTINEL sentinels app-cache
redis-cli -h 10.20.1.11 -p 26379 SENTINEL CKQUORUM app-cache
redis-cli -h 10.20.1.10 -p 6379 INFO replication
redis-cli -h 10.20.2.10 -p 6379 INFO replication
~~~

Kỳ vọng: endpoint master trả về **10.20.1.10:6379**; redis-a có role master, redis-b/c có role slave/replica và đường replication online; Sentinel biết ba Sentinel và báo đủ quorum/đa số để failover. Khi ACL/TLS được bật, các lệnh cần sử dụng phương thức xác thực và kết nối TLS thích hợp, tránh đưa mật khẩu trực tiếp lên command line hay log.

### Bước 5: Diễn tập mất primary trong staging

1. Đặt một luồng ghi có đánh dấu sequence và timestamp vào Redis, đồng thời ghi nhận các ACK ở phía client.
2. Ngừng **redis-a** hoặc cô lập AZ-A trong môi trường thử nghiệm. Không gây lỗi mạng trong production khi chưa có kế hoạch kiểm soát.
3. Quan sát sự kiện SDOWN, ODOWN, election, promotion và thời điểm các Sentinel đồng ý về primary mới.
4. Gọi lại **SENTINEL get-master-addr-by-name app-cache** qua sentinel-b/c, kiểm tra node mới có role master và client đã chuyển địa chỉ.
5. So sánh các sequence đã ACK với dữ liệu còn lại để đo dữ liệu mất; đo thời gian từ lỗi tới khi ứng dụng ghi/đọc thành công ổn định.
6. Cho redis-a trở lại, xác nhận nó được đồng bộ như replica của primary hiện tại; tránh ép trở lại làm primary trước khi hòa giải trạng thái.

Một lần chuyển primary thành công không chứng minh RPO = 0. Nếu ứng dụng chỉ dùng Redis như cache, phải xác minh cơ chế cache miss/refill. Nếu dùng Redis Streams, cần kiểm tra message đã được ACK, consumer group/pending entries và chiến lược xử lý lặp sau retry.

### Bước 6: Kết nối ứng dụng Java đúng topology

Với **Lettuce**, ứng dụng Sentinel-aware phải biết tên nhóm master và có nhiều Sentinel seed. Ví dụ mô tả cách khởi tạo URI; trong production cần thêm TLS, credentials và cấu hình reconnect theo phiên bản thư viện:

~~~java
RedisURI sentinelUri = RedisURI.Builder
    .sentinel("10.20.1.11", 26379, "app-cache")
    .withSentinel("10.20.2.11", 26379)
    .withSentinel("10.20.3.11", 26379)
    .build();

RedisClient client = RedisClient.create(sentinelUri);
StatefulRedisConnection<String, String> connection = client.connect();
~~~

Không hardcode một primary IP làm điểm ghi lâu dài. Cần kiểm tra client có thể nhận biết lần đổi primary, tái kết nối, chạy lại lệnh an toàn và ghi metric cho khoảng gián đoạn. Với thao tác có tác dụng phụ, retry phải dựa trên tính **idempotent** hoặc một cơ chế kiểm soát trùng lặp: mất kết nối sau khi lệnh đã thực thi không cho biết chắc lệnh có được áp dụng hay chưa.

## 6. Thiết kế Redis Cluster trên ba Availability Zone

### 6.1. Phân bố sáu data node

Với Cluster, mỗi primary sở hữu một phần hash slot. Mô hình cơ bản dùng ba primary và mỗi primary có một replica **khác AZ**:

| AZ | Node thứ nhất | Node thứ hai |
| --- | --- | --- |
| AZ-A | redis-a1 — 10.30.1.11:6379, **M1** | redis-a2 — 10.30.1.12:6379, **replica của M3** |
| AZ-B | redis-b1 — 10.30.2.11:6379, **M2** | redis-b2 — 10.30.2.12:6379, **replica của M1** |
| AZ-C | redis-c1 — 10.30.3.11:6379, **M3** | redis-c2 — 10.30.3.12:6379, **replica của M2** |

~~~mermaid
flowchart LR
    subgraph A["AZ-A"]
        M1["M1: slot group 1"]
        R3["R3: replica M3"]
    end
    subgraph B["AZ-B"]
        M2["M2: slot group 2"]
        R1["R1: replica M1"]
    end
    subgraph C["AZ-C"]
        M3["M3: slot group 3"]
        R2["R2: replica M2"]
    end
    M1 -->|"replicate"| R1
    M2 -->|"replicate"| R2
    M3 -->|"replicate"| R3
    M1 <-.->|"cluster bus"| M2
    M2 <-.->|"cluster bus"| M3
    M3 <-.->|"cluster bus"| M1
~~~

Khi một AZ biến mất, sơ đồ còn ít nhất hai trong ba primary ban đầu và replica ở AZ khác cho primary bị mất. Sau thời gian phát hiện lỗi, replica tương ứng **có thể** được bầu làm primary nếu giữ đủ dữ liệu/điều kiện và đạt đa số phiếu. Cụm có thể phục hồi quyền ghi cho các slot, song giảm mức dự phòng; phải tái lập replica ở vùng lỗi còn sống hoặc ở AZ được khôi phục.

Đây là một **điều kiện cần của thiết kế**, không phải bảo đảm tuyệt đối. Một partition phức tạp, replication lag quá lớn, lỗi trên nhiều AZ, tài nguyên cạn hoặc chính sách cluster có thể ngăn auto-failover.

### 6.2. Bầu chọn và khả dụng của Cluster

- **16.384 hash slot** được phân cho các primary. Key thuộc slot nào thì thao tác ghi thuộc primary của slot ấy.
- Các primary dùng **cluster bus** và cơ chế phát hiện PFAIL/FAIL; replica của primary bị mất chỉ có thể tự động được bầu nếu đáp ứng quy tắc của Cluster, trong đó có phiếu từ **đa số primary đủ điều kiện**.
- Với ba primary ban đầu, mất một AZ thường để lại hai primary có quyền biểu quyết và cơ hội promote replica ở AZ khác. Mất hai AZ thường phá vỡ khả năng đạt đa số, dù có node còn chạy.
- Khi cấu hình **cluster-require-full-coverage yes**, các thao tác liên quan có thể bị từ chối nếu một phần slot không có primary phục vụ. Đổi cấu hình coverage chỉ thay đổi hành vi chấp nhận lỗi; không phục hồi dữ liệu và không tự tạo tính nhất quán.
- Client phải theo dõi slot topology. Lỗi **MOVED** yêu cầu cập nhật đường tới chủ sở hữu slot; **ASK** thường xảy ra trong lúc chuyển slot. Client hỗ trợ Redis Cluster cần xử lý cả hai.

### 6.3. Mạng của Cluster

Redis Cluster thường dùng **cổng dữ liệu 6379** và **cổng cluster bus 16379** (mặc định là data port + 10000). Phải cho phép node-to-node qua cluster bus, replication và data port trong các AZ, đồng thời đảm bảo địa chỉ node được quảng bá tới client là địa chỉ client có thể truy cập.

Nếu chạy qua container, NAT, nhiều network interface hoặc TLS, cần kiểm tra kỹ các tham số **cluster-announce-ip**, **cluster-announce-port**, **cluster-announce-bus-port** và đường kết nối tương ứng. Cổng cluster bus chỉ dành cho peer tin cậy, tuyệt đối không public lên Internet. Với TLS, xác minh cách cấu hình cổng dữ liệu/cluster bus và certificate theo phiên bản Redis thực tế.

## 7. Triển khai Redis Cluster từng bước

### Bước 1: Cấu hình từng Redis node

Ví dụ phần cấu hình chung trên mỗi node:

~~~conf
port 6379
bind 10.30.1.11
protected-mode yes
dir /var/lib/redis

cluster-enabled yes
cluster-config-file nodes.conf
cluster-node-timeout 15000
cluster-require-full-coverage yes

appendonly yes
appendfsync everysec

cluster-announce-ip 10.30.1.11
cluster-announce-port 6379
cluster-announce-bus-port 16379
~~~

**Phải thay** bind và cluster-announce-ip bằng IP riêng của từng node. Mỗi node dùng file nodes.conf **riêng**, đặt tại thư mục có quyền ghi; đây là metadata topology do Redis tự quản lý, không chỉnh tay để gán slot. Data directory phải được lưu bền khi node restart. Cấu hình ACL, TLS và policy tương tự phần Sentinel, nhưng Cluster còn cần kênh xác thực và giao tiếp giữa các peer.

### Bước 2: Tạo cụm và rà soát placement

Sau khi sáu Redis node đã sẵn sàng, có thể tạo cụm với một replica cho mỗi primary:

~~~bash
redis-cli --cluster create \
  10.30.1.11:6379 10.30.2.11:6379 10.30.3.11:6379 \
  10.30.1.12:6379 10.30.2.12:6379 10.30.3.12:6379 \
  --cluster-replicas 1
~~~

Lệnh khởi tạo **không được xem là bộ lập lịch topology theo AZ**. Sau khi tạo, kiểm tra Node ID, role, slot và master mà từng replica theo. Nếu placement chưa khớp bảng 6.1, sửa mapping trên replica bằng **CLUSTER REPLICATE** với Node ID của primary đích, hoặc dùng quy trình provisioning có kiểm soát. Chỉ điều chỉnh khi hiểu rõ topology, tải và tình trạng đồng bộ; không tự đổi thủ công nodes.conf.

~~~bash
redis-cli --cluster check 10.30.1.11:6379
redis-cli -h 10.30.1.11 -p 6379 CLUSTER NODES
redis-cli -h 10.30.1.11 -p 6379 CLUSTER INFO
redis-cli -h 10.30.2.12 -p 6379 INFO replication
~~~

Ở trạng thái khỏe, **cluster_state:ok**, các hash slot được gán đủ, replica có master đúng AZ đối diện và replication online. Thử thao tác qua client hiểu Cluster:

~~~bash
redis-cli -c -h 10.30.1.11 -p 6379 SET order:1001 pending
redis-cli -c -h 10.30.2.11 -p 6379 GET order:1001
~~~

Tùy slot, client có thể được chuyển sang một primary khác. Không triển khai Cluster sau một TCP load balancer duy nhất làm mất khả năng nhận biết địa chỉ các node; ứng dụng cần các node seed có thể truy cập để khám phá topology.

### Bước 3: Thiết kế khóa và truy vấn cho Cluster

Một thao tác liên quan nhiều key phải xem xét vị trí slot. Ví dụ:

~~~text
cart:{user42}:items   -> cùng hash slot với cart:{user42}:meta
cart:{user42}:meta    -> cùng hash slot với cart:{user42}:items
cart:{user43}:items   -> hash slot khác (thông thường)
~~~

Phần nằm trong dấu ngoặc nhọn là **hash tag**; Redis tính slot từ tag thay vì toàn bộ tên key khi cú pháp hợp lệ. Đây là cách để các key cần giao dịch/Lua script hoặc lệnh nhiều key được đặt cùng slot. Nếu key ở các slot khác nhau, lệnh nhiều key có thể trả **CROSSSLOT**. Tránh gom mọi key vào cùng một tag vì có thể làm lệch phân bố tải và triệt tiêu lợi ích sharding.

Chiến lược TTL, eviction, memory limit và persistence vẫn phải thiết kế theo từng primary. Tổng dung lượng toàn cụm không đồng nghĩa một key hoặc một Lua script có thể trải ra nhiều primary.

### Bước 4: Java client hiểu Cluster

Ví dụ với Lettuce và một số seed node:

~~~java
List<RedisURI> seeds = List.of(
    RedisURI.create("redis://10.30.1.11:6379"),
    RedisURI.create("redis://10.30.2.11:6379"),
    RedisURI.create("redis://10.30.3.11:6379")
);

RedisClusterClient client = RedisClusterClient.create(seeds);
ClusterTopologyRefreshOptions topology = ClusterTopologyRefreshOptions.builder()
    .enableAllAdaptiveRefreshTriggers()
    .enablePeriodicRefresh(Duration.ofSeconds(30))
    .build();

client.setOptions(ClusterClientOptions.builder()
    .topologyRefreshOptions(topology)
    .build());

StatefulRedisClusterConnection<String, String> connection = client.connect();
~~~

Các đoạn Java là ví dụ API; cần import, dependency Lettuce, timeout, TLS/ACL và quản lý vòng đời connection tương ứng phiên bản đang dùng. Cho client **topology refresh** khi có chuyển slot hoặc failover, cấu hình timeout hợp lý và theo dõi lỗi MOVED/ASK, TRYAGAIN, CLUSTERDOWN. Với ứng dụng dùng Spring Data Redis, chọn cấu hình cluster/sentinel phù hợp thay vì tự kết nối thẳng tới một node.

## 8. Khi mất một AZ, hệ thống thực sự làm gì?

### 8.1. Sentinel

Giả sử AZ-A chứa primary biến mất:

1. sentinel-b và sentinel-c mất liên lạc với redis-a đủ lâu để đánh giá SDOWN.
2. Khi đạt quorum 2, Sentinel có thể công nhận ODOWN; leader được đa số Sentinel bỏ phiếu cho lần failover.
3. Leader chọn replica phù hợp, yêu cầu nâng lên primary và cấu hình các replica còn lại theo primary mới.
4. Client Sentinel-aware tìm địa chỉ mới, reconnect và tiếp tục xử lý.
5. Redis-a khi quay lại phải trở thành replica và đồng bộ theo primary mới.

Quãng gián đoạn phụ thuộc timeout phát hiện lỗi, thời gian election, replication lag, độ trễ mạng, promotion, client timeout và retry. Nếu hai Sentinel ở AZ-A hoặc Sentinel còn lại không thấy nhau, thiếu đa số có thể khiến **không có failover tự động**, dù replica vẫn có dữ liệu.

### 8.2. Cluster

Giả sử AZ-A mất, M1 và replica R3 cùng biến mất:

1. Các node còn lại phát hiện M1 lỗi qua cluster bus.
2. Replica R1 ở AZ-B đề nghị failover M1; khi được đa số primary bầu và đủ điều kiện, R1 trở thành primary của slot group 1.
3. M2 ở AZ-B và M3 ở AZ-C tiếp tục hoạt động; client cập nhật slot map tới R1.
4. R3 đã biến mất nên M3 tạm thời không có replica; phải tạo lại bản sao để khôi phục khả năng chịu lỗi tiếp theo.

Không nhầm **Cluster failover** với **resharding**: failover chuyển quyền sở hữu slot của primary đã mất sang replica, còn resharding phân phối lại slot giữa các primary để thay đổi tải/dung lượng và cần kế hoạch riêng.

### 8.3. Partition và dữ liệu đã ACK

Ví dụ primary cũ ở phía mạng thiểu số vẫn nhận ghi trong lúc nhóm đa số promote một primary mới. Khi mạng nối lại, primary cũ có thể bị hạ vai và dữ liệu ghi riêng trên nó không được giữ. Đây là hệ quả của replication bất đồng bộ và khoảng thời gian phát hiện lỗi.

Redis hỗ trợ các giới hạn bảo vệ như:

~~~conf
min-replicas-to-write 1
min-replicas-max-lag 10
~~~

Những tham số này chỉ cho primary nhận ghi nếu nhìn thấy tối thiểu một replica có độ trễ đáp ứng ngưỡng; chúng **giảm rủi ro** một primary bị cô lập tiếp tục nhận ghi, nhưng không bảo đảm không mất dữ liệu, không thực hiện đồng bộ commit và có thể làm giảm availability khi replica lỗi. Phải chọn ngưỡng từ yêu cầu kinh doanh, không sao chép máy móc.

Cả Sentinel và Cluster không giải quyết việc xóa nhầm key hoặc ghi sai logic. Replication sẽ nhanh chóng lan truyền lỗi đó. Luôn có backup độc lập và được thử restore.

## 9. Persistence, backup và kế hoạch DR

**High availability ≠ durability ≠ disaster recovery.** Ba khái niệm liên quan nhưng cần cơ chế riêng:

| Cơ chế | Giải quyết vấn đề gì? | Giới hạn |
| --- | --- | --- |
| Replica khác AZ | Phục vụ sau mất một host/AZ | Sao chép bất đồng bộ; cũng sao chép thao tác xóa/ghi sai |
| AOF (ví dụ appendfsync everysec) | Giảm mất dữ liệu khi process/host restart | Có cửa sổ mất dữ liệu; kết quả phụ thuộc trạng thái disk và fsync |
| RDB snapshot | Khôi phục từ ảnh chụp dữ liệu tại một thời điểm | Các ghi sau snapshot có thể mất khi restore |
| Backup được version hóa ra storage độc lập | Khôi phục sau lỗi logic, lỗi nhiều AZ hoặc mất cluster | RPO/RTO phụ thuộc lịch backup, kích thước và thời gian restore |
| DR đa region | Giảm tác động khi mất cả region | Cần thiết kế riêng cho routing, đồng bộ, bảo mật, failover và xử lý split-brain |

Mô hình Sentinel/Cluster qua ba AZ trong cùng một region **không tự động chịu được mất toàn region**. Đặt Sentinel rải rác qua các region xa nhau có thể làm election chậm và dễ gặp partition; rải Cluster qua region có độ trễ lớn thường làm tăng rủi ro lag/timeout. Nếu yêu cầu DR đa region, thiết kế bản sao/backup, chạy thử restore và quy trình cutover theo mục tiêu RPO/RTO cụ thể; không giả định active-active đa region chỉ bằng cách tăng số replica.

Một kế hoạch backup tốt phải định nghĩa: nguồn backup nhất quán, vị trí lưu ngoài failure domain, mã hóa và phân quyền, thời gian giữ, kiểm tra checksum, quy trình restore thử trên môi trường riêng, cách kiểm chứng key/TTL/Streams, và ai có quyền cutover.

## 10. Vận hành trên VM, container và Kubernetes

Dù chạy Redis bằng systemd, Docker hay Kubernetes, nguyên tắc phân vùng lỗi vẫn giống nhau:

- **Phân bố pod/VM:** dùng node affinity, pod anti-affinity hoặc topology spread constraints theo zone/hostname để tránh primary và replica cùng host/AZ. Kiểm tra placement **sau khi scheduler chạy**, không chỉ đọc manifest.
- **Ổ lưu trữ:** mỗi data node có volume bền vững; với cloud block volume gắn zone, pod không thể tự động kéo volume cũ sang AZ khác. Khi một AZ mất, failover cần replica ở AZ khác với volume của chính nó.
- **Danh tính và mạng:** Redis/Sentinel/Cluster phải quảng bá địa chỉ ổn định và có thể truy cập; StatefulSet DNS, service discovery, TLS certificate và DNS caching phải khớp kiểu kết nối của client.
- **Health check:** phân biệt process còn sống với node có quyền phục vụ đúng role/slot. Đừng để liveness probe restart hàng loạt Redis trong lúc failover; readiness phản ánh trạng thái node theo cách ứng dụng cần.
- **Giới hạn gián đoạn:** PodDisruptionBudget hỗ trợ các **voluntary disruptions** khi bảo trì, không ngăn mất AZ ngoài ý muốn. Bảo trì tuần tự, tránh cùng lúc mất primary và replica của nó.
- **Tài nguyên:** memory limit, maxmemory và eviction policy phải phù hợp workload; dự trù băng thông replication, disk I/O khi AOF rewrite, backup và full resync.

Một operator có thể quản lý các thao tác tạo replica, reshard/rebalance, rolling restart hoặc recovery, nhưng cần kiểm thử chức năng thực tế; tên “HA Redis” trong chart/operator không tự chứng minh nó chịu được lỗi AZ.

## 11. Giám sát, cảnh báo và diễn tập

### 11.1. Tín hiệu nên thu thập

| Thành phần | Trạng thái cần theo dõi | Gợi ý cảnh báo |
| --- | --- | --- |
| Sentinel | Sentinel còn hoạt động; kết quả CKQUORUM; master được phát hiện; sự kiện +sdown/+odown/+switch-master | Không đủ quorum hoặc đổi primary bất ngờ |
| Redis replication | role, master_link_status, replica lag, replication offset, full resync | Replica mất liên lạc, lag vượt ngưỡng RPO |
| Cluster | CLUSTER INFO, cluster_state, số slot fail, danh sách node, failover, slot mapping | cluster_state:fail hoặc thiếu slot/replica |
| Persistence | INFO persistence, lỗi AOF/RDB, dung lượng và độ trễ disk | Snapshot/AOF lỗi, disk gần đầy |
| Hiệu năng | p95/p99 latency, CPU, used_memory, evicted_keys, rejected_connections, network throughput | SLO vi phạm, tăng eviction/timeout |
| Ứng dụng | tỷ lệ lỗi, reconnect, retry, latency, số lượng ghi được ACK | Tăng 5xx/timeout, ứng dụng không hồi phục sau failover |

Không chỉ quan sát cluster_state:ok hoặc tiến trình Redis đang chạy. Sau một failover có thể tất cả tiến trình còn hoạt động nhưng client vẫn giữ endpoint cũ, replica đang full resync, hoặc key bị phân bố lệch làm một primary quá tải.

### 11.2. Ma trận diễn tập tối thiểu

| Kịch bản | Kỳ vọng Sentinel | Kỳ vọng Cluster | Điều cần đo |
| --- | --- | --- | --- |
| Dừng một replica | Primary tiếp tục ghi, còn ít bản sao | Shard tiếp tục phục vụ nếu primary còn | Cảnh báo, lag, thời gian tái tạo replica |
| Dừng primary | Hai Sentinel còn lại bầu primary mới | Replica của shard được promote khi đủ đa số | RTO, RPO, reconnect, lỗi theo loại |
| Mất một AZ | Có thể failover nếu quorum và replica hợp lệ ở AZ còn lại | Khả năng promote replica, phục hồi các slot của master mất | Dữ liệu còn, topology sau failover, mức dự phòng |
| Phân vùng mạng tạo nhóm thiểu số | Thiểu số không đủ đa số để tự failover | Phía thiểu số không thể tự bầu primary mới | Hành vi ghi của primary cũ, khả năng mất ACK |
| Mất quorum/đa số | Không thể khởi tạo failover tự động | Không thể bầu replica thành primary nếu thiếu phiếu | Thời gian phục hồi quorum và ứng dụng |
| Restart hàng loạt / đầy disk | Có thể trễ hoặc thất bại promotion | Có thể trễ full sync, failover hoặc mất coverage | Disk pressure, thời gian recovery, alerts |

Diễn tập trong staging hoặc môi trường đã được phê duyệt. Với mỗi kịch bản, ghi rõ trạng thái ban đầu, thời điểm tác động, khoảng thời gian client lỗi, dữ liệu cuối cùng, số lần retry, topology sau phục hồi và hướng xử lý khi kết quả khác mong đợi. Chạy lại sau thay đổi cấu hình timeout, cơ chế discovery, AZ placement hoặc phiên bản Redis.

## 12. Runbook khôi phục sự cố

Khi ứng dụng báo lỗi liên tục, thao tác theo thứ tự:

1. **Xác định phạm vi:** một Redis node, cả AZ, đường mạng giữa AZ hay lỗi client? Kiểm tra health ứng dụng, Sentinel CKQUORUM hoặc Cluster INFO, cùng monitoring nền tảng.
2. **Bảo vệ dữ liệu:** tạm dừng tác vụ ghi không idempotent nếu cần; giữ log các ACK có sequence, không khởi tạo lại cluster hoặc xóa file topology khi chưa xác định primary hợp lệ.
3. **Xác nhận nguồn sự thật hiện tại:** với Sentinel, lấy master endpoint từ đa số Sentinel đang hoạt động và kiểm tra ROLE; với Cluster, kiểm tra Node ID, slot map, trạng thái failover và các node đang là primary.
4. **Khôi phục kết nối ứng dụng:** cập nhật topology/seed theo cơ chế client, kiểm tra lỗi retry và đo lại read/write; tránh chuyển tiếp traffic tới primary cũ.
5. **Khôi phục dự phòng:** bổ sung replica ở failure domain khác, kiểm tra full resync, bộ nhớ/disk/network, sau đó xác thực role và lag.
6. **Đối chiếu dữ liệu:** so sánh sequence đã ACK, kiểm tra TTL, stream consumer offsets và reconciliation đối với nguồn dữ liệu chuẩn; nếu mất dữ liệu vượt RPO, kích hoạt quy trình restore/DR.
7. **Ghi nhận hậu kiểm:** timeline SDOWN/ODOWN hoặc PFAIL/FAIL, lý do failover thành công/thất bại, số giây gián đoạn, dữ liệu mất, vấn đề routing và hành động phòng ngừa.

**Không dùng lệnh ép failover, CLUSTER RESET, đổi slot hoặc xóa persistence một cách vội vàng trên production.** Những thao tác đó có thể làm mất trạng thái topology và dữ liệu; chỉ thực hiện theo runbook đã thử nghiệm với mục tiêu và tình trạng quorum rõ ràng.

## 13. Lỗi thiết kế thường gặp

**Ba replica nhưng nằm cùng một AZ:** hỏng AZ sẽ mất đồng thời tất cả dữ liệu live. Cần kiểm tra vùng lỗi thật, không chỉ số node.

**Ba Sentinel nhưng cùng một host:** tiến trình có thể vẫn đủ số lượng khi khỏe nhưng không đủ phiếu sau khi host chết. Phân tán bộ phận bầu chọn.

**Hiểu nhầm quorum là bảo đảm tính nhất quán:** Sentinel và Cluster dùng đa số để điều phối failover, không đồng bộ commit cho từng ghi; có thể mất các ghi đã ACK ngay trước sự cố.

**Tạo Cluster xong không xác minh replica placement:** cờ tạo tự động không bảo đảm quy tắc AZ, nên mất một AZ có thể mất đồng thời primary và replica của cùng shard.

**Dùng Redis client đơn node:** chương trình kết nối cố định vào IP cũ hoặc không hiểu MOVED/ASK, khiến dịch vụ vẫn lỗi dù cluster đã phục hồi.

**Coi replication là backup:** câu lệnh xóa nhầm hoặc dữ liệu sai được nhân bản. Cần backup độc lập, phiên bản hóa và restore drill.

**Đặt Cluster qua mạng có độ trễ cao mà không đo đạc:** replication lag, election timeout và cross-zone traffic có thể vượt RTO/RPO; cần cân bằng yêu cầu HA với network topology.

**Không giới hạn quyền truy cập:** mở cổng Redis/Sentinel/cluster bus ra mạng rộng, lưu mật khẩu trong source hoặc bỏ TLS tạo rủi ro chiếm quyền thao tác dữ liệu và điều phối topology.

## 14. Bài tập thực hành

**Bài A — Chọn topology:** Một hệ thống dùng Redis chứa cache sản phẩm khoảng 12 GiB, một primary đáp ứng đủ throughput, và muốn chịu được mất một AZ. Hãy chọn Sentinel hay Cluster; vẽ sơ đồ 3 AZ và ghi số Sentinel, primary, replica, quorum, cách client tìm master. Giải thích dữ liệu có thể mất và cách tái tạo cache.

**Bài B — Thử Cluster 6 node:** Tạo ba primary và ba replica theo bảng 6.1. Dùng CLUSTER NODES chứng minh mỗi replica ở AZ khác primary, kiểm tra đủ 16.384 slot và chạy workload dùng cả String, Hash và key có TTL. Tắt AZ-A giả lập; ghi kết quả trước/sau failover, chuyển slot ownership và số lần client retry.

**Bài C — Đo RPO/RTO:** Ghi sequence tăng liên tục trong 5 phút, ghi log ACK phía Java client, cắt primary tại một thời điểm đã đánh dấu, chờ hệ thống phục hồi. Tính:

- RTO = thời điểm ứng dụng ghi ổn định trở lại − thời điểm gây lỗi.
- Số ghi mất = số sequence đã ACK nhưng không xuất hiện trong dữ liệu khôi phục.
- RPO quan sát = khoảng thời gian giữa ACK cuối cùng còn tồn tại và ACK mới nhất trước sự cố (nếu có dữ liệu mất).

Thử thêm một lần mạng chập chờn, so sánh kết quả. Nếu dùng Redis làm cache, bổ sung thời gian refill để tính downtime ở tầng ứng dụng.

## 15. Câu hỏi tự kiểm tra

1. Vì sao ba Sentinel đặt cùng AZ không đạt mục tiêu chịu mất một AZ?
2. Khi quorum Sentinel bằng 2, một Sentinel phát hiện primary mất đã đủ để failover chưa? Vì sao?
3. Vì sao Redis Cluster có ít nhất ba primary thường dễ duy trì đa số hơn mô hình chỉ hai primary khi một AZ mất?
4. Sau khi Cluster tự promote replica của shard bị mất, vì sao vẫn cần bổ sung replica mới?
5. Vì sao lệnh ghi đã ACK có thể bị mất sau failover dù AOF và replication đều bật?
6. Khác biệt giữa failover và resharding trong Cluster là gì?
7. Điều gì xảy ra khi Java client vẫn kết nối một IP primary cũ hoặc không xử lý MOVED?
8. Vì sao backup ra storage độc lập vẫn cần thiết ngay cả khi dữ liệu đã có ba bản sao?
9. Cần đo thêm yếu tố gì ngoài thời gian election để có RTO theo góc nhìn người dùng cuối?
10. Khi mất cả region, vì sao topology ba AZ trong một region chưa phải giải pháp DR?

## 16. Ghi nhớ khi triển khai thực tế

Một triển khai Redis chịu lỗi cần đồng thời có **data placement** đúng vùng, **quorum** còn hoạt động, **client topology discovery** đúng, **replication/persistence** phù hợp RPO, **backup có thể restore**, và **diễn tập** chứng minh RTO. Sentinel phù hợp một primary có replica; Cluster thêm sharding và nhiều primary. Trong cả hai trường hợp, mất một AZ chỉ được coi là mục tiêu đã đạt khi người vận hành quan sát được ứng dụng phục hồi, dữ liệu chấp nhận được và mức dự phòng được thiết lập lại.

**Tài liệu gốc nên đối chiếu khi thực hiện production:** Redis Sentinel (Redis Documentation), Redis Cluster specification/scaling, Redis persistence và Redis security/ACL/TLS theo đúng phiên bản Redis đang chạy.

