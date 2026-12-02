# VPC Flow Log và phân tích luồng kết nối

Trong Alibaba Cloud, một ứng dụng chạy trên **Elastic Compute Service (ECS)** có thể gặp lỗi kết nối đến cơ sở dữ liệu, service phía sau, Internet hoặc hệ thống tại trung tâm dữ liệu. Khi lệnh gọi bị timeout, chỉ xem cấu hình VPC, route table và security group thường chưa đủ để biết **lưu lượng thật sự có đi đến mạng của máy đích hay không, được cho phép hay bị từ chối, và phát sinh ở thời điểm nào**. **VPC Flow Log** giúp quan sát metadata của lưu lượng mạng vào/ra **Elastic Network Interface (ENI)**, từ đó phân tích các luồng giao tiếp theo IP, cổng, giao thức, chiều lưu lượng và trạng thái xử lý bởi chính sách mạng.

Bài học thuộc chương **Nền tảng mạng VPC** của module **CLOUD_PROVIDERS_ALIBABA**. Người học đang xây dựng và vận hành ứng dụng trên Alibaba Cloud, từ tài khoản/RAM, VPC/ECS/OSS và cơ sở dữ liệu đến container, serverless, giám sát và kiểm soát chi phí. Bài tập xuyên suốt là điều tra một backend ECS không kết nối được đến dịch vụ nội bộ. Trong quá trình này, người học sẽ thiết kế phạm vi thu thập hợp lý, đưa log về **Simple Log Service (SLS)**, đọc bản ghi và kiểm tra giả thuyết mạng bằng chứng cứ.

## 1. Mục tiêu học tập

Sau khi hoàn thành bài, người học có thể:

1. Giải thích VPC Flow Log hoạt động ở cấp ENI và **khác với packet capture, log ứng dụng, Access Log, ActionTrail và CloudMonitor**.
2. Chọn phạm vi thu thập ở cấp **ENI, vSwitch hoặc VPC**, thời gian gộp bản ghi, loại traffic và đích SLS.
3. Đọc các trường của một flow record: **5-tuple**, `direction`, `action`, `packets`, `bytes`, `start/end`, `log-status` và `tcp-flags`.
4. Viết truy vấn SLS để tìm luồng bị từ chối, tìm IP nguồn, cổng đích và nhóm kết nối nhiều lưu lượng.
5. Sử dụng flow log cùng route table, security group, network ACL, NAT, DNS và log ứng dụng để điều tra timeout.
6. Nhận diện giới hạn về **độ trễ, aggregation, lưu lượng không được ghi, tính đầy đủ và chi phí**; thiết kế kiểm soát bảo mật/retention phù hợp.

## 2. Quan sát mạng VPC từ đúng điểm

### 2.1. ENI là điểm gốc của Flow Log

Trong Alibaba Cloud, VPC là mạng logic cô lập trong một region. **vSwitch** chia mạng VPC thành các subnet gắn với zone; **ENI** gắn kết tài nguyên tính toán với mạng. ECS có thể có một hoặc nhiều ENI, mỗi ENI có địa chỉ riêng và các cấu hình mạng liên quan.

**VPC Flow Log ghi nhận metadata của traffic đi vào và đi ra ENI** trong phạm vi được cấu hình. Nó không tạo một bản ghi cho mỗi packet; thay vào đó, hệ thống **gộp các packet cùng luồng** trong một khoảng thời gian thu thập (*aggregation/capture window*).

Cùng một API nghiệp vụ có thể tạo ra nhiều luồng ở lớp mạng: truy vấn DNS, bắt tay TCP/TLS, gọi service, truy vấn database, phản hồi, retry và kết nối đến các dịch vụ ngoài VPC. Vì vậy không thể coi **một dòng flow log** tương đương với **một yêu cầu HTTP**.

~~~mermaid
flowchart LR
    U["Client / hệ thống ngoài"] --> GW["Internet / VPN / CEN / NAT"]
    subgraph VPC["VPC: 10.20.0.0/16"]
      direction LR
      VS["vSwitch: 10.20.1.0/24"]
      ENI["ENI của ECS"]
      APP["Ứng dụng ECS"]
      DB["Dịch vụ dữ liệu / backend khác"]
      VS --> ENI --> APP --> DB
    end
    GW --> VS
    ENI -. "metadata luồng: 5-tuple, action, bytes..." .-> FLOW["VPC Flow Log"]
    FLOW --> SLS["SLS Project / Logstore"]
    SLS --> Q["Truy vấn, dashboard, cảnh báo"]
~~~

*Sơ đồ khái niệm:* đường đi thực tế tùy route, NAT, EIP, load balancer và loại dịch vụ. Một flow log ở ENI không tự vẽ đầy đủ topology mạng; cần đối chiếu resource ID và cấu hình mạng để xác định đường truyền.

### 2.2. Phạm vi ENI, vSwitch và VPC

| Resource type được chọn | Phạm vi thu thập | Ưu điểm | Lưu ý |
|---|---|---|---|
| **ENI** | Traffic vào/ra một ENI cụ thể | Tập trung điều tra một ECS/service, hạn chế khối lượng log | Có thể bỏ sót ENI khác và các workload mới |
| **vSwitch** | Các ENI thuộc vSwitch đã chọn, gồm ENI tạo sau | Quan sát một subnet/nhóm workload | Phải kiểm tra vSwitch thuộc đúng zone và VPC |
| **VPC** | Các ENI thuộc VPC, kể cả ENI được tạo sau | Toàn cảnh tương tác trong mạng VPC | Nhiều bản ghi, cần chọn lọc và dự toán phí |

Ví dụ, một ECS bị timeout khi gọi backend khác qua IP riêng. Trước tiên nên lấy **ENI ID của ECS nguồn và ENI/địa chỉ đích**, chọn phạm vi ENI để điều tra; nếu lỗi liên quan nhiều máy cùng vSwitch hoặc không biết máy nào gây ra, có thể mở rộng phạm vi.

**Không nhầm resource type với loại traffic.** Thu thập cả VPC nhưng chỉ chọn **Rejected** vẫn không thể thấy các luồng `ACCEPT`. Ngược lại, thu cả `Accepted` và `Rejected` ở một ENI vẫn chỉ quan sát traffic nằm trong phạm vi ENI đó.

## 3. Flow Log ghi gì, và không ghi gì?

Mỗi record biểu diễn một **luồng mạng 5-tuple** trong một khoảng thu thập, gắn với ENI. Năm thành phần chuẩn của luồng gồm:

| Thành phần | Field trong log | Ví dụ |
|---|---|---|
| IP nguồn | `srcaddr` | `10.20.1.12` |
| Cổng nguồn | `srcport` | `53420` |
| IP đích | `dstaddr` | `10.20.2.25` |
| Cổng đích | `dstport` | `5432` |
| Giao thức IP | `protocol` | `6` = TCP; `17` = UDP; `1` = ICMP |

Các field đi kèm cung cấp ngữ cảnh của luồng:

| Field | Diễn giải khi phân tích |
|---|---|
| `eni-id` | ENI có traffic được ghi; liên kết với ECS/container network khi có |
| `vm-id` | ECS instance gắn ENI nếu có |
| `vpc-id`, `vswitch-id` | VPC/vSwitch chứa ENI |
| `account-id` | Account sở hữu tài nguyên |
| `region` | Region của nguồn log khi field này có trong định dạng thu thập |
| `direction` | `in`: traffic vào ENI; `out`: traffic ra ENI |
| `action` | `ACCEPT`: được security group/network ACL cho phép; `REJECT`: bị các cơ chế này từ chối |
| `packets`, `bytes` | Tổng packet và byte trong luồng được gộp |
| `start`, `end` | Mốc Unix timestamp cho đầu và cuối luồng/cửa sổ ghi nhận |
| `tcp-flags` | Giá trị tổng hợp bitwise OR của một số cờ TCP hỗ trợ |
| `log-status` | `OK`, `NODATA` hoặc `SKIPDATA` |
| `traffic_path` | Mã nhận diện kịch bản/đường đi lưu lượng nếu được ghi |

**Quan trọng:** `action: ACCEPT` không chứng minh ứng dụng đã thiết lập được TCP connection hoặc đã nhận HTTP 200. Nó chỉ nói rằng phần traffic được ghi đã **được phép qua cơ chế security group/network ACL trong ngữ cảnh quan sát**. Kết nối vẫn có thể lỗi do không có service đang lắng nghe, route chiều về, DNS, MTU, TLS, firewall trong hệ điều hành, lỗi app hoặc timeout.

Tương tự, `action: REJECT` không cho biết **chính xác quy tắc security group hay network ACL nào** đã từ chối. Muốn biết nguyên nhân cụ thể phải đối chiếu các policy/rule đang áp dụng ở thời điểm sự kiện, cùng cấu hình lịch sử nếu có.

### 3.1. Khoảng thời gian thu thập (aggregation interval)

Alibaba Cloud hỗ trợ cấu hình khoảng gộp **1, 5 hoặc 10 phút**; **10 phút là mặc định** theo tài liệu VPC Flow Log cập nhật ngày 26/10/2026. Cùng một kết nối kéo dài một giờ có thể sinh khoảng 60 record với cửa sổ 1 phút hoặc khoảng 6 record với cửa sổ 10 phút, nếu luồng và việc thu thập không thay đổi.

| Khoảng gộp | Phù hợp | Đánh đổi |
|---|---|---|
| **1 phút** | Điều tra thời điểm sự cố ngắn, muốn nhìn xu hướng chi tiết | Có thể tạo nhiều record hơn, tăng dữ liệu và chi phí |
| **5 phút** | Quan sát vận hành trung gian | Độ chi tiết và khối lượng trung bình |
| **10 phút** | Theo dõi dài hạn, lưu lượng ổn định | Khó xác định chính xác biến động ngắn, phản hồi chậm hơn |

`start` thường là lúc thấy packet đầu tiên trong khoảng; `end` là cuối cửa sổ đối với kết nối dài hoặc lúc kết thúc kết nối ngắn. **Không lấy `end-start` của mỗi record để suy ra chính xác thời gian xử lý của HTTP request**.

**Độ trễ:** ngoài cửa sổ gộp còn có thời gian xử lý và chuyển log về SLS. Với ENI mới, lần thu thập đầu tiên có thể bị trễ (tài liệu nêu thường dưới 10 phút). Do đó một kết quả tìm kiếm rỗng ngay sau thử nghiệm chưa thể kết luận không có lưu lượng.

### 3.2. Metadata, không phải payload

Flow log **không chứa nội dung HTTP request/response, SQL query, TLS certificate hay body của gói tin**. Nó cũng không phải ảnh chụp packet đầy đủ theo từng bước bắt tay TCP. Muốn xem nội dung ứng dụng, cần log ứng dụng/gateway; muốn phân tích packet, cần công cụ packet capture hoặc **Traffic Mirroring** nếu môi trường cho phép.

Flow log không ghi multicast traffic theo giới hạn hiện hành. Một số đường truyền hoặc loại tài nguyên có giới hạn thu thập riêng; ví dụ tài liệu nêu không hỗ trợ capture traffic từ **Internet-facing Classic Load Balancer (CLB) ra Internet**. Khi thiết kế quan sát, cần kiểm tra hỗ trợ theo resource, region và đường đi.

## 4. Đọc bản ghi Flow Log

### 4.1. Ví dụ traffic được phép

Một client trên `10.20.1.12` gọi PostgreSQL trên `10.20.2.25:5432` qua TCP. Flow log *minh họa đã rút gọn* sau đây ghi ở ENI của máy database (các ID giả định):

~~~json
{
  "account-id": "1234567890123456",
  "vpc-id": "vpc-example",
  "vswitch-id": "vsw-db-example",
  "eni-id": "eni-db-example",
  "vm-id": "i-db-example",
  "srcaddr": "10.20.1.12",
  "srcport": "53420",
  "dstaddr": "10.20.2.25",
  "dstport": "5432",
  "protocol": "6",
  "direction": "in",
  "action": "ACCEPT",
  "packets": "18",
  "bytes": "10364",
  "start": "1700000000",
  "end": "1700000060",
  "log-status": "OK"
}
~~~

Đọc record này theo trình tự: **ENI nào**, **hướng vào hay ra**, **ai gọi ai**, **cổng/giao thức gì**, **có được cho phép không**, **bao nhiêu packet/byte**, **khoảng thời gian nào**. Nếu ứng dụng vẫn timeout, dữ liệu trên chưa thể kết luận lỗi tại SQL; cần so sánh chiều trả về và log database.

### 4.2. Ví dụ traffic bị từ chối

Giả sử client `10.20.1.12` gọi database `10.20.2.25:5432` nhưng cấu hình security group/network ACL không cho phép. Record rút gọn:

~~~json
{
  "eni-id": "eni-db-example",
  "srcaddr": "10.20.1.12",
  "srcport": "53420",
  "dstaddr": "10.20.2.25",
  "dstport": "5432",
  "protocol": "6",
  "direction": "in",
  "action": "REJECT",
  "packets": "3",
  "bytes": "180",
  "log-status": "OK"
}
~~~

Đây là **bằng chứng của việc từ chối traffic** tại ENI được quan sát. Để sửa, kiểm tra từng lớp: rule security group gắn với ENI/máy đích, network ACL gắn vSwitch, địa chỉ nguồn sau NAT nếu có, route và yêu cầu ứng dụng. Không nên mở cổng `5432` cho toàn Internet chỉ để làm cho câu lệnh chạy được.

### 4.3. Các trạng thái ghi nhận phải phân biệt

| `log-status` | Ý nghĩa | Diễn giải đúng |
|---|---|---|
| **OK** | Flow record được ghi bình thường | Có thể phân tích `action`, 5-tuple, byte/packet theo trường có mặt |
| **NODATA** | Không có traffic đi qua ENI trong cửa sổ thu thập | Có thể do môi trường ít truy cập hoặc không gửi traffic; không tự đồng nghĩa bị firewall chặn |
| **SKIPDATA** | Một phần record bị bỏ qua | Số liệu có thể thiếu, đặc biệt khi lưu lượng cao; không dùng làm bản đếm hoàn chỉnh |

Field không áp dụng có thể mang giá trị `-`. Vì vậy cần lọc `log-status:OK` và kiểm tra kiểu dữ liệu trước khi cộng byte/packet; nếu không, kết quả tổng hợp có thể sai hoặc lỗi khi ép kiểu.

### 4.4. Direction không đồng nghĩa ứng dụng là client/server

- `in` nghĩa là packet **đi vào ENI đang được ghi**.
- `out` nghĩa là packet **đi ra ENI đang được ghi**.

Một request client → server có thể xuất hiện dưới dạng **`out` ở ENI client** và **`in` ở ENI server**, rồi chiều phản hồi có hướng ngược lại. Số record không nhất thiết khớp 1:1 vì phạm vi, aggregation, địa chỉ dịch NAT, mất bản ghi và các cơ chế nền tảng.

### 4.5. TCP flags là dữ liệu tổng hợp

`tcp-flags` có thể chứa các bit của SYN (`2`), FIN (`1`), RST (`4`), SYN-ACK (`18`) và các cờ được định dạng log hỗ trợ. Trong một cửa sổ, giá trị được **OR** từ nhiều packet. Ví dụ xuất hiện số `18` không có nghĩa đây là *duy nhất* một gói SYN-ACK; nó có thể là kết quả tổng hợp. Không dùng flow log thay thế packet capture khi cần xác nhận thứ tự packet hoặc phân tích chi tiết bắt tay TCP.

## 5. Tạo VPC Flow Log và gửi về SLS

### 5.1. Chuẩn bị tài nguyên và quyền truy cập

Trước khi bật thu thập:

1. Xác định **account**, **region**, VPC/vSwitch/ENI cần quan sát; ghi rõ resource ID.
2. Quyết định mục tiêu: điều tra lỗi hiện tại hay quan sát dài hạn. Từ mục tiêu xác định phạm vi, loại traffic và khoảng gộp.
3. Kiểm tra chi phí, quyền quản trị VPC/SLS, retention và quy trình phê duyệt của tổ chức.
4. **Kích hoạt VPC Flow Log** nếu chưa kích hoạt. Trong lần đầu có thể cần nhấn **Activate Now**.
5. **Authorize Now** để cho phép VPC ghi log về SLS; Alibaba Cloud dùng RAM role mặc định tên **`AliyunVPCLogArchiveRole`** và policy **`AliyunVPCLogArchiveRolePolicy`**.
6. Kích hoạt **Simple Log Service**, chuẩn bị SLS Project và Logstore thuộc môi trường/region phù hợp.

Role để **dịch vụ VPC gửi log đến SLS** khác role của ứng dụng ECS/ACK. Chỉ cấp quyền cần thiết cho operator tạo, xem hoặc quản lý flow log; tránh dùng tài khoản đặc quyền cao cho thao tác đọc hàng ngày.

### 5.2. Cấu hình trong Console

Tại **VPC Console → Flow Logs / Flow Log → Create a flow log** (nhãn menu có thể thay đổi), cấu hình:

| Trường lựa chọn | Ví dụ lab | Lý do |
|---|---|---|
| Region | Singapore (`ap-southeast-1`) nếu tài nguyên ở đó | Đúng vùng của ENI/VPC |
| Resource Type | `ENI` | Tập trung vào một máy đang gặp lỗi |
| Resource Instance | `eni-db-example` | Gắn log với ENI đích |
| Data Transfer Type | **All Traffic** | Có cả `ACCEPT` và `REJECT` |
| IP Version | **IPv4** hoặc **Dual-stack** nếu region hỗ trợ | Khớp traffic cần điều tra |
| Sampling/Aggregation interval | **1 phút** trong thời gian điều tra | Dễ khoanh mốc lỗi ngắn |
| Sampling/Traffic Path | **All Scenarios** hoặc đường đi đã xác minh | Tránh bỏ sót khi chưa biết mạng đi đâu |
| Flow Log Record Format | Default hoặc Custom có đủ field | Tránh thiếu field quan trọng |
| Delivery | **Simple Log Service → Project/Logstore** | Tìm kiếm, tổng hợp, dashboard |
| Retention | Theo chính sách và ngân sách lab | Tránh log phình to hoặc mất sớm |

Ở chế độ **Custom Format**, tối thiểu cho bài lab nên giữ các field: `eni-id`, `vpc-id`, `vswitch-id`, `srcaddr`, `srcport`, `dstaddr`, `dstport`, `protocol`, `direction`, `action`, `packets`, `bytes`, `start`, `end` và `log-status`. Khi dùng custom, phải chọn lại **tất cả** field cần giữ nếu sửa cấu hình; việc đổi format có thể ghi đè bộ field đang chọn.

Các lựa chọn **traffic path** (NAT gateway, VPN gateway, Transit Router, gateway endpoint, IPv4 gateway, kết nối Express Connect...) cho phép giới hạn luồng thu thập theo kịch bản và giảm khối lượng. **Chỉ dùng lọc path sau khi đã xác nhận traffic cần điều tra đi qua đúng đường đó**. Nếu chưa biết, lọc path quá sớm dễ gây kết luận sai rằng không có packet.

Một số region hỗ trợ **IPv4 + IPv6 dual-stack**, nhưng không phải mọi region đều có cùng tính năng. Phải đối chiếu bảng hỗ trợ ở thời điểm thực hành.

### 5.3. Đích và vòng đời dữ liệu

**Simple Log Service (SLS)** nhận record, tổ chức trong **Project → Logstore**, tạo index và cho phép truy vấn. Khi tạo flow log, Console có thể hỗ trợ tùy chọn **Enable Log Analysis Report** để có dashboard/report, nhưng tùy chọn này có thể làm phát sinh tài nguyên/chỉ mục và phí SLS.

Flow Log Center cung cấp các dạng quan sát như Overview, Policy Statistics, ENI Traffic, Inter-ECS Traffic và truy vấn riêng. Có thể bật **inter-domain analysis** để xem traffic giữa các CIDR, nhưng hệ thống có thể tạo job biến đổi dữ liệu có phí. Khả năng chuyển dữ liệu đến **NIS Traffic Analyzer** tùy thời điểm/region và trạng thái tính năng.

**Chú ý vòng đời:** việc **Stop** hoặc **Delete** flow log ngừng phát sinh phí tạo record mới, nhưng dữ liệu đã nằm trong SLS vẫn được tính phí theo chính sách lưu trữ/chỉ mục cho đến khi hết retention hoặc bạn chủ động quản lý Logstore. Không kết luận “không còn phí” chỉ vì đã xóa cấu hình Flow Log.

## 6. Truy vấn và phân tích Flow Log trong SLS

Đi đến VPC Flow Log, bấm vào liên kết **Logstore** để mở giao diện SLS. Chọn khoảng thời gian phù hợp rồi xem **Raw Logs** trước khi viết query. Kiểm tra record thật có các field/index mà truy vấn sử dụng. Mẫu truy vấn dưới đây giả định dùng tên field mặc định của VPC Flow Log và index SLS cho các field đó; cần hiệu chỉnh nếu chọn **Custom Format** hoặc cấu hình index khác.

### 6.1. Tìm luồng vào cổng PostgreSQL bị từ chối

**Mục tiêu:** xác định nguồn cố kết nối `10.20.2.25:5432` khi ứng dụng báo timeout.

~~~sql
dstaddr:10.20.2.25 AND dstport:5432 AND action:REJECT
~~~

Đây là **phần tìm kiếm SLS**, trả về các record phù hợp trong time range đã chọn. Nếu không thấy kết quả, thử bỏ `action:REJECT` để xem có traffic `ACCEPT` hay không; sau đó kiểm tra đúng Logstore, ENI, region, time range và thời gian đưa log đến SLS.

### 6.2. Đếm số record được phép và bị từ chối theo IP nguồn

~~~sql
dstaddr:10.20.2.25 AND dstport:5432
| SELECT srcaddr,
         sum(CASE WHEN action = 'ACCEPT' THEN 1 ELSE 0 END) AS accept_records,
         sum(CASE WHEN action = 'REJECT' THEN 1 ELSE 0 END) AS reject_records
  FROM log
  GROUP BY srcaddr
  ORDER BY reject_records DESC
  LIMIT 50
~~~

**`accept_records`/`reject_records` là số *flow records*, không phải số packet, số connection TCP độc lập hay số HTTP requests.** Với cửa sổ 1 phút, một kết nối kéo dài có thể tạo nhiều record hơn cùng kết nối đó khi dùng cửa sổ 10 phút.

### 6.3. Tìm IP đích nhận nhiều byte nhất

~~~sql
action:ACCEPT AND log-status:OK
| SELECT dstaddr,
         sum(try_cast(bytes AS bigint)) AS bytes_observed
  FROM log
  GROUP BY dstaddr
  ORDER BY bytes_observed DESC
  LIMIT 20
~~~

Sử dụng `try_cast(bytes AS bigint)` vì nhiều field log được lưu dưới dạng chuỗi; bản ghi `-` hoặc không hợp lệ cần được xử lý. Kết quả chỉ thể hiện **byte nằm trong flow records đã thu thập**, không mặc nhiên bằng băng thông thực hoặc hóa đơn lưu lượng Internet: có thể thiếu data, có nhiều ENI quan sát cùng một luồng và traffic được tính phí theo tuyến/loại tài nguyên.

### 6.4. Phân tích traffic trên một ENI

Nếu muốn lọc bằng field có dấu gạch nối như `eni-id`, sử dụng cú pháp search field khi có index:

~~~sql
"eni-id":eni-db-example AND action:REJECT
~~~

Đối với SQL stage, tên field chứa dấu gạch nối cần được đặt trong dấu nháy đôi của cú pháp SQL:

~~~sql
*
| SELECT "eni-id" AS eni,
         action,
         count(*) AS records
  FROM log
  GROUP BY "eni-id", action
  ORDER BY records DESC
  LIMIT 50
~~~

Để biết **thời điểm** traffic tăng bất thường, kết hợp truy vấn nhóm với bộ lọc time range, biểu đồ Logstore hoặc các hàm xử lý time của SLS. Cần phân biệt `start`/`end` theo Unix epoch với trường `__time__` do nền tảng SLS gắn cho sự kiện; chúng có thể khác nhau do thời gian gộp/giao nhận.

### 6.5. Kiểm tra dữ liệu bị thiếu

~~~sql
log-status:SKIPDATA
~~~

Nếu có `SKIPDATA`, phải ghi nhận rằng log không đầy đủ, đặc biệt với workload lưu lượng cao. Nếu thấy `NODATA` trong cửa sổ cần điều tra, kiểm tra xem có thật sự phát sinh traffic đến ENI, cấu hình thu thập có đúng scope/path/type không và đã đủ thời gian log được chuyển về chưa.

**Mẹo thao tác:** kiểm tra Raw Logs của một record trước, ghi đúng tên/index field, rồi mới chạy query tổng hợp. Khi query trả rỗng hoặc cú pháp lỗi, thử truy vấn đơn giản `*` để phân biệt lỗi **dữ liệu** với lỗi **cú pháp/index**.

## 7. Quy trình tìm nguyên nhân timeout bằng Flow Log

### 7.1. Tình huống: ECS ứng dụng không truy cập được ECS database

Giả định:

- `web-ecs`: `10.20.1.12` trong vSwitch `10.20.1.0/24`, region Singapore.
- `db-ecs`: `10.20.2.25` trong vSwitch `10.20.2.0/24` cùng VPC.
- Dịch vụ database dự kiến lắng nghe TCP port `5432`.
- Ứng dụng ghi `connection timeout` khi kết nối đến `10.20.2.25:5432`.

**Bước 1 — Xác định thông tin đầu vào.** Ghi VPC ID, hai vSwitch, ENI ID nguồn/đích, security group, network ACL, route table và thời gian lỗi theo UTC. Kiểm tra hai IP có thuộc cùng mạng như dự kiến không và cấu hình ứng dụng thực sự gọi đúng IP/port.

**Bước 2 — Bật flow log đúng phạm vi.** Nếu đã có flow log VPC, dùng dữ liệu hiện có. Nếu cần tạo mới, ưu tiên ENI đích hoặc cả hai ENI qua scope phù hợp, chọn **All Traffic**, khoảng gộp 1 phút trong thời gian điều tra, gửi về Logstore có retention giới hạn.

**Bước 3 — Tạo traffic kiểm chứng an toàn.** Trên `web-ecs`, chạy khi được phép từ máy lab:

~~~bash
# Trên Linux có sẵn bash; kiểm tra bắt tay TCP tới endpoint do lab quản lý
timeout 5 bash -c 'cat < /dev/null > /dev/tcp/10.20.2.25/5432'
echo $?
~~~

Đoạn lệnh chỉ thử mở kết nối TCP, không truy vấn dữ liệu hoặc thay đổi security group. Nếu môi trường không có bash hoặc không hỗ trợ `/dev/tcp`, có thể dùng `nc -vz` nếu được cài sẵn. Không mở cổng production, tạo traffic lớn hoặc thay đổi rule để làm bài.

**Bước 4 — Chờ cửa sổ log và truy vấn.** Chọn khoảng thời gian bao quanh mốc thử nghiệm (cộng thêm thời gian gộp/chuyển log), truy vấn `srcaddr`, `dstaddr`, `dstport`, `action` và `direction`. Ghi lại ENI thực được gắn.

**Bước 5 — Đọc kết quả theo nhánh:**

| Kết quả quan sát | Giả thuyết được củng cố | Bước kiểm tra tiếp |
|---|---|---|
| `REJECT` ở ENI đích, `direction=in` | Traffic bị security group/network ACL chặn trong phạm vi đích | Kiểm tra inbound rule, network ACL, IP nguồn thực và lịch sử thay đổi |
| `ACCEPT` ở ENI đích, nhưng TCP vẫn timeout | Traffic vào được lớp policy, lỗi có thể ở lớp khác | Xem service đang listen, firewall OS, route chiều về, response flow và log database |
| `out ACCEPT` ở nguồn nhưng không có bản ghi đích | Có thể sai đường đi, log scope, data gap hoặc route | Kiểm tra đích/NAT/route/VPC, time window, Logstore, SKIPDATA |
| Không thấy flow record | Chưa đủ bằng chứng kết luận | Kiểm tra kích hoạt, đúng ENI/region, loại traffic, path filter, độ trễ, NODATA |
| Có `SKIPDATA` trong khoảng lỗi | Log không đủ để đo số lần/kích thước chính xác | Mở rộng bằng metric, log ứng dụng và điều tra đường truyền |
| `ACCEPT` cả hai chiều, ứng dụng báo lỗi | Luồng mạng có thể đã được phép, cần thêm ngữ cảnh | Kiểm tra TLS, DNS, DB auth, pool, timeout ở client/server |

**Bước 6 — Chứng minh nguyên nhân và khắc phục.** Nếu do security group, xác định **chính xác nguồn hợp lệ** (CIDR hoặc security group được phép), chỉ mở port cần thiết, có thời hạn review. Trước/sau thay đổi, ghi cùng một bộ thử kết nối, đối chiếu `REJECT` → `ACCEPT` và xác nhận ứng dụng kết nối thành công. Log flow một mình chưa đủ để tuyên bố lỗi ứng dụng đã được giải quyết.

### 7.2. Câu hỏi “không thấy REJECT thì chắc policy ổn?”

Không. Thiếu record `REJECT` không chứng minh mọi gói đều được cho phép. Có thể request chưa rời client, DNS trả IP sai, cấu hình chọn `Accepted traffic`, giới hạn scope không bao phủ ENI đích, aggregation chưa kết thúc, đường đi không được hỗ trợ hoặc log bị thiếu `SKIPDATA`.

Mặt khác, **REJECT** chưa chắc tương ứng với timeout mà người dùng báo; nó có thể là lưu lượng nền, port scan hoặc health check không liên quan. Cần ghép **thời gian, IP, cổng, protocol, ENI và context của ứng dụng**.

## 8. Phân tích các đường đi mạng phổ biến

### 8.1. ECS → Internet qua SNAT

Ứng dụng ECS ở private subnet cần gọi API công khai. Nếu VPC sử dụng **NAT Gateway + SNAT**, IP nguồn được dịch khi đi ra Internet. Flow log ở ENI ECS có thể cho thấy địa chỉ riêng `10.x.x.x` làm nguồn; tại các điểm khác trong đường đi, IP nguồn có thể đã là EIP/NAT public IP. Khi phân tích địa chỉ, phải xác định **điểm quan sát trước hay sau dịch NAT**.

Quy trình kiểm tra: flow log tại ENI ECS → route table và Next Hop → cấu hình SNAT/NAT Gateway → chỉ số NAT/đường truyền → kết quả API đầu xa. `ACCEPT` tại ENI ECS không chứng minh NAT đang hoạt động hay đối tác Internet trả lời.

### 8.2. Client Internet → Load Balancer → ECS

Một ứng dụng trước ALB/CLB/NLB có thể có nhiều địa chỉ nguồn/đích tùy listener, backend protocol và cách chuyển tiếp. **Flow log ở ECS ENI thể hiện traffic theo điểm quan sát của ENI**, không mặc nhiên chứa IP client Internet ban đầu ở mọi loại load balancer.

Muốn điều tra HTTP 502, lỗi TLS hoặc URL, cần kết hợp **access log của load balancer**, health check, ECS ENI Flow Log và log ứng dụng. Flow log có thể chứng minh backend bị `REJECT`, nhưng không chỉ ra chính xác HTTP response code nếu traffic đã được mạng cho phép.

### 8.3. ECS → ApsaraDB RDS hoặc dịch vụ quản lý

Với cơ sở dữ liệu quản lý, địa chỉ kết nối có thể là endpoint DNS và network path do dịch vụ quản lý cung cấp. Không giả định bạn có quyền tạo Flow Log trực tiếp trên ENI nội bộ do dịch vụ RDS sở hữu. Bắt đầu từ **ENI của ECS client**, đối chiếu IP DNS thực tế, VPC whitelist/security group của dịch vụ, port và log kết nối database.

Một lỗi `AccessDenied` của ứng dụng đến OSS lại có thể là lỗi **RAM/bucket policy**, không phải chặn network. Nếu `ACCEPT` đến endpoint OSS nhưng API trả 403, điều tra phân quyền IAM và request ID của OSS.

### 8.4. ACK Pod → mạng VPC

Với **Container Service for Kubernetes (ACK)**, cách Pod sử dụng mạng phụ thuộc CNI/plugin và kiểu cấp IP/ENI. Một Pod có IP thuộc VPC hoặc sử dụng Pod ENI có thể gắn với ENI quan sát cụ thể; mô hình overlay/NAT có thể khiến log nhìn thấy IP node thay cho IP Pod. Do đó luôn kiểm tra **mô hình mạng ACK và ENI thực tế**, không mặc định `srcaddr` trong Flow Log là Pod IP.

Khi điều tra Pod timeout, kết hợp Pod name/namespace, node, CNI, CoreDNS, NetworkPolicy, security group, log ingress/egress và Flow Log ENI liên quan. Cần xác định liệu traffic phát sinh từ node, Pod ENI hay cổng ra NAT trước khi suy luận.

### 8.5. VPC khác, on-premises, VPN và CEN

Traffic qua VPC Peering, Cloud Enterprise Network (CEN), Transit Router, VPN Gateway, VBR hoặc Express Connect có nhiều chặng. ENI Flow Log chỉ thấy **lưu lượng tại điểm ENI**, và `traffic_path` (nếu có) bổ sung gợi ý về chặng đi. Kết luận phải dựa vào route table hai phía, CIDR có chồng lấp không, ACL/firewall on-prem và giám sát thiết bị mạng.

Với sự cố liên vùng, phải kiểm tra **đúng region của ENI**; không tìm toàn bộ flow log vùng khác trong một Logstore rồi kết luận “không hề có kết nối”.

## 9. Flow Log, ActionTrail, CloudMonitor và Traffic Mirroring

Để điều tra hiệu quả, cần chọn đúng công cụ:

| Công cụ | Trả lời tốt | Không đủ để trả lời |
|---|---|---|
| **VPC Flow Log** | IP/port/protocol, ENI, direction, ACCEPT/REJECT, byte/packet theo cửa sổ | Payload HTTP/SQL, rule cụ thể từ chối, thứ tự từng packet |
| **ActionTrail** | Ai tạo/sửa/xóa VPC, security group, route hoặc cấu hình Flow Log và vào lúc nào | Mỗi luồng mạng dữ liệu đi qua ENI |
| **CloudMonitor** | Chỉ số băng thông, packet, lỗi, độ trễ của resource được hỗ trợ | Từng 5-tuple chi tiết và chính sách mạng đã cho phép/từ chối |
| **SLS access/application log** | HTTP status, endpoint, user context, stack trace, thời gian xử lý | Traffic bị chặn trước khi tới ứng dụng |
| **Traffic Mirroring / packet capture** | Gói tin thực tế cho phân tích protocol và chi tiết sự cố | Lịch sử lâu dài nếu chưa bật capture từ trước |
| **NIS Traffic Analyzer** | Phân tích luồng/đường mạng theo tính năng hiện hỗ trợ | Thay thế tuyệt đối cho cấu hình route/policy/log ứng dụng |

Ví dụ khi lỗi xuất hiện ngay sau một thay đổi security group: **ActionTrail** xác định ai gọi API đổi rule; **Flow Log** cho thấy từ thời điểm nào `REJECT` tăng; **CloudMonitor** và log ứng dụng chỉ ra tác động lên dịch vụ. Việc ghép dữ liệu theo **UTC, region và resource ID** quan trọng hơn việc xem một dashboard riêng lẻ.

## 10. Cảnh báo và vận hành Flow Log dài hạn

Flow Log trong production có thể giúp phát hiện xu hướng kết nối thất bại, workload gửi traffic tới đích lạ hoặc egress tăng đột biến. Một dashboard tối thiểu nên có:

- Tổng `ACCEPT` và `REJECT` theo thời gian cho các ENI quan trọng.
- Top IP/cổng nguồn của `REJECT` và IP đích bị truy cập bất thường.
- Tổng `bytes` theo ENI/VPC/destination, với ghi chú **đây là bytes đã ghi nhận**.
- Tỷ lệ `SKIPDATA`/`NODATA` và độ trễ giữa thời gian sự kiện/ingest.
- Trạng thái Flow Log đang **Running/Stopped**, Logstore retention và dung lượng/ngày.

### 10.1. Cảnh báo cần có ngữ cảnh

Ví dụ “nhiều `REJECT` tới port 22 trong 5 phút” không mặc nhiên là một cuộc tấn công; có thể là scan Internet bị chặn đúng như kỳ vọng. Cảnh báo hữu ích hơn khi lọc theo **ENI quan trọng + nguồn bất thường + khác baseline + khoảng thời gian liên quan sự cố**.

Khi tạo alert cho luồng thiếu dữ liệu, phân biệt **không có traffic** (có thể hợp lệ) với **không có bản ghi do dừng collection hoặc delivery lỗi**. Cần giám sát cả pipeline thu thập chứ không chỉ trường `action`.

### 10.2. Bảo vệ dữ liệu audit mạng

Dù không chứa payload, flow log có thể tiết lộ IP nội bộ, sơ đồ dịch vụ, cổng quản trị, tương tác giữa các hệ thống và thói quen truy cập. Thiết kế:

1. RAM role riêng cho bên ghi và nhóm phân tích đọc SLS; không cấp quyền xóa Logstore cho tất cả operator.
2. SLS Project/Logstore theo môi trường; cân nhắc log tập trung nhưng phải rõ account/region/source.
3. Retention theo yêu cầu kiểm toán, quyền riêng tư và ngân sách; kiểm soát việc xuất/raw log.
4. Không công khai Logstore, URL/credentials truy vấn hoặc dashboard chứa IP nội bộ.
5. Theo dõi thay đổi cấu hình Flow Log và quyền SLS qua cơ chế audit quản trị phù hợp.

## 11. Kiểm soát chi phí theo đúng lượng log

Theo tài liệu billing của Alibaba Cloud, **VPC Flow Log có phí tạo log theo dung lượng**, bên cạnh chi phí **SLS ingest/lưu trữ/chỉ mục** và **NIS Traffic Analyzer** nếu sử dụng. Tại thời điểm tài liệu billing được xem xét năm 2026, bảng giá nêu **mức miễn phí 5 GB/tháng cho mỗi account trong mỗi region** đối với thành phần tạo log; định mức và đơn giá có thể thay đổi, nên phải xác minh trực tiếp ở thời điểm mở lab/production.

**Ước lượng cơ bản** (minh họa, chưa phải hóa đơn):

\[
\text{Dung lượng log/tháng} \approx
\text{GB log/ngày} \times \text{số ngày hoạt động}
\]

Nếu thử nghiệm tạo **0,8 GB flow records/ngày** trong 30 ngày, lượng log xấp xỉ **24 GB/tháng**. Phí cuối cùng còn phụ thuộc giá hiện hành theo region, quota miễn phí, mô hình tính tiền SLS, retention và khối lượng truy vấn. Không nhầm **GB flow log** với **GB traffic ứng dụng**: số byte trong trường `bytes` và dung lượng record lưu trữ là hai đại lượng khác nhau.

Các cách giảm chi phí có căn cứ:

| Thay đổi | Tác động | Điều kiện áp dụng |
|---|---|---|
| Chọn ENI hoặc vSwitch thay vì toàn VPC | Ít traffic được ghi | Đã biết phạm vi cần quan sát |
| Chỉ ghi `Rejected` khi điều tra policy | Bớt các luồng `ACCEPT` | Không cần phân tích throughput/traffic được phép |
| Tăng aggregation interval từ 1 lên 5/10 phút | Giảm số record cho các kết nối dài | Chấp nhận độ chi tiết thời gian thấp hơn |
| Chọn Custom Format vừa đủ field | Bớt dữ liệu mỗi record | Không bỏ field cần điều tra |
| Giới hạn traffic path đã xác minh | Giảm log ngoài đường đi mục tiêu | Biết chính xác network topology |
| Giảm retention/index không cần thiết trong SLS | Giảm lưu trữ/chi phí liên quan | Đáp ứng yêu cầu audit và truy vấn |
| Dừng hoặc xóa flow log sau lab | Ngừng ghi record mới | Vẫn phải quản lý phí của dữ liệu SLS cũ |

**Không tối ưu chi phí bằng cách tắt toàn bộ Flow Log của hệ thống quan trọng mà không có cơ chế quan sát thay thế.** Mục tiêu là chọn đúng dữ liệu, thời gian và mức độ chi tiết để đáp ứng vận hành.

## 12. Bài thực hành: từ `REJECT` đến giả thuyết về policy

**Bối cảnh:** một backend trên ECS `10.20.1.12` không kết nối được tới dịch vụ lab `10.20.2.25:5432`. Đội cần chứng minh sự cố mạng có liên quan đến cơ chế allow/deny hay không.

**Điều kiện:** sử dụng tài nguyên lab đã tồn tại, đúng tài khoản/region và được cấp quyền xem VPC Flow Log/SLS. Nếu chưa được phép tạo Flow Log hay chịu phí, có thể thực hiện **phân tích JSON giả lập và viết truy vấn** mà không bật thu thập trên cloud.

### Phần A — Xác định phạm vi

Ghi lại `VPC ID`, hai `vSwitch ID`, hai `ENI ID`, security group, network ACL và thời điểm lỗi. Chọn ENI đích để theo dõi traffic vào port 5432. Xác nhận địa chỉ đích chính xác trước khi mở SLS.

### Phần B — Thu thập hoặc sử dụng dữ liệu có sẵn

Nếu đã có Logstore: mở đúng Logstore, kiểm tra trường `eni-id`, `dstport` và retention, đặt khoảng thời gian quanh mốc lỗi. Nếu chưa có và được phê duyệt lab: tạo Flow Log ENI với **All Traffic**, khoảng gộp **1 phút**, gửi SLS và đặt retention phù hợp; không tạo tài nguyên dịch vụ ứng dụng mới.

Phát sinh một kết nối thử **được phép trong lab** như ví dụ ở mục 7, sau đó chờ aggregation/delivery. Không dùng kết quả chưa kịp xuất hiện để khẳng định mạng không có traffic.

### Phần C — Phân tích ba record mẫu

Giả lập có các record rút gọn:

~~~json
[
  {
    "eni-id": "eni-db-example",
    "srcaddr": "10.20.1.12",
    "dstaddr": "10.20.2.25",
    "dstport": "5432",
    "protocol": "6",
    "direction": "in",
    "action": "REJECT",
    "packets": "3",
    "bytes": "180",
    "log-status": "OK"
  },
  {
    "eni-id": "eni-db-example",
    "srcaddr": "10.20.1.18",
    "dstaddr": "10.20.2.25",
    "dstport": "5432",
    "protocol": "6",
    "direction": "in",
    "action": "ACCEPT",
    "packets": "12",
    "bytes": "1290",
    "log-status": "OK"
  },
  {
    "eni-id": "eni-db-example",
    "srcaddr": "-",
    "dstaddr": "-",
    "dstport": "-",
    "direction": "-",
    "action": "-",
    "log-status": "SKIPDATA"
  }
]
~~~

Trả lời:

1. Record nào là bằng chứng traffic từ `10.20.1.12` đã bị từ chối?
2. Có thể kết luận `10.20.1.18` đã kết nối ứng dụng thành công không? Vì sao?
3. Khi có `SKIPDATA`, việc đếm tổng packet/byte còn đáng tin ở mức nào?
4. Muốn biết rule nào chặn `10.20.1.12`, cần kiểm tra tài nguyên/configuration nào?
5. Nếu record bị từ chối chỉ xuất hiện lúc 10:20 UTC+7, cần kiểm tra mốc thời gian `start/end` của log và time range thế nào?

### Phần D — Ghi kết quả điều tra

| Hạng mục | Giá trị điền từ lab |
|---|---|
| Account / Region | … |
| VPC / vSwitch / ENI ID | … |
| Cặp IP và cổng | `10.20.1.12 → 10.20.2.25:5432` |
| Giao thức | `6` / TCP |
| Time range, múi giờ | … |
| `action` / `direction` | … |
| `log-status` | … |
| Cấu hình policy được đối chiếu | … |
| Giả thuyết và bằng chứng bổ sung | … |
| Kết luận có thể kiểm chứng | … |

**Tiêu chí hoàn thành:** người học nêu rõ được VPC Flow Log cung cấp **bằng chứng về traffic trong phạm vi thu thập**; phân tích `ACCEPT`/`REJECT` đúng ranh giới, viết được một truy vấn SLS phù hợp, lập được giả thuyết về network policy và xác định bước kiểm chứng tiếp theo.

## 13. Những ngộ nhận thường gặp

| Ngộ nhận | Cách hiểu đúng |
|---|---|
| “Một flow record chính là một TCP connection.” | Một flow có thể sinh nhiều record qua nhiều cửa sổ; bản ghi là dữ liệu gộp của traffic 5-tuple. |
| “`ACCEPT` nghĩa là API HTTP đã thành công.” | `ACCEPT` chỉ cho biết cơ chế mạng đã cho traffic đi qua tại điểm quan sát. |
| “`REJECT` cho biết chính xác rule security group chặn.” | Cần đối chiếu security group, network ACL và cấu hình thời điểm xảy ra sự kiện. |
| “Không thấy record nghĩa là không có packet.” | Kiểm tra scope, time range, độ trễ, path filter, status và giới hạn hỗ trợ. |
| “`NODATA` và `SKIPDATA` giống nhau.” | NODATA là không có traffic ghi nhận trong cửa sổ; SKIPDATA là có bản ghi bị bỏ sót. |
| “`bytes` trong Flow Log là hóa đơn traffic Internet.” | Byte tổng hợp của flow record không đồng nhất với lượng dữ liệu bị tính phí. |
| “Flow Log lưu nội dung SQL/HTTP để debug.” | Flow log chứa metadata mạng; dùng access/application log hoặc packet tool cho lớp tương ứng. |
| “Bật Flow Log toàn VPC sẽ miễn phí vì VPC là mạng ảo.” | Có phí tạo log và phí dịch vụ lưu/phân tích; cần ước lượng và quản lý retention. |
| “`direction: out` chắc chắn là đi Internet.” | `out` là chiều rời ENI; đích có thể nằm cùng VPC hoặc đi đường khác. |

## 14. Câu hỏi tự kiểm tra

1. Phân biệt một **flow 5-tuple** với một HTTP request và một packet capture.
2. Nếu chỉ cần điều tra một ECS, tại sao chọn scope ENI có thể hợp lý hơn scope VPC?
3. Một record `action=ACCEPT`, `direction=in` trên ENI database nói điều gì? Điều gì nó **không** chứng minh?
4. Vì sao tìm kiếm trên SLS nên bắt đầu từ đúng Logstore, ENI và time range trước khi kết luận?
5. `SKIPDATA` ảnh hưởng như thế nào đến thống kê băng thông/byte?
6. Nếu chọn 1 phút thay vì 10 phút, độ chi tiết và chi phí của các kết nối dài thay đổi thế nào?
7. Trong hệ thống có NAT Gateway, vì sao IP nguồn trên log ENI không nhất thiết bằng IP công khai mà đối tác nhìn thấy?
8. Khi một Pod ACK timeout, vì sao phải xác định loại CNI và mapping Pod–ENI trước khi phân tích VPC Flow Log?
9. Khi lỗi API OSS trả 403 sau khi kết nối mạng được phép, những lớp xác thực/quyền nào cần kiểm tra?
10. Vì sao việc dừng Flow Log không làm dữ liệu SLS đã lưu hết chi phí ngay lập tức?

## 15. Tài liệu tham khảo và kết nối với phần tiếp theo

**Tài liệu Alibaba Cloud chính thức:**

- [Virtual Private Cloud – VPC flow log](https://www.alibabacloud.com/help/en/vpc/vpc-flow-logs): kiến trúc thu thập ENI/vSwitch/VPC, cách tạo flow log, cấu hình 1/5/10 phút, fields, `ACCEPT`/`REJECT`, SLS, giới hạn và ví dụ truy vấn.
- [Simple Log Service – VPC flow log fields](https://www.alibabacloud.com/help/en/sls/vpc): danh sách field, `NODATA`/`SKIPDATA`, `tcp-flags` và ngữ nghĩa thời gian.
- [ECS – Log and analyze VPC traffic](https://www.alibabacloud.com/help/en/ecs/user-guide/log-and-analyze-vpc-traffic): quy trình quan sát network traffic từ ECS.
- [VPC billing](https://www.alibabacloud.com/help/en/vpc/vpc-product-billing): thành phần chi phí tạo log, SLS và các lựa chọn xử lý traffic.
- [VPC monitoring and logging](https://www.alibabacloud.com/help/en/vpc/monitoring-and-logging): so sánh Flow Log, ActionTrail, Cloud Config, CloudMonitor và Traffic Mirroring.

Trong hệ thống ứng dụng Alibaba Cloud, **VPC Flow Log** giúp nhìn thấy luồng giao tiếp ở lớp mạng, bổ sung cho cấu hình **route table, security group và network ACL**. Khi mở rộng sang **ECS, OSS, RDS, ACK, serverless, NAT, CEN và giám sát**, hãy duy trì nguyên tắc: **xác định điểm quan sát → chọn phạm vi thu thập → kiểm tra record thật → so sánh nhiều lớp bằng chứng → điều chỉnh cấu hình có kiểm soát → đo lại kết quả và chi phí**.

Các ví dụ JSON, IP, ENI và tên tài nguyên trong bài đều là dữ liệu minh họa. Tài liệu sản phẩm có thể thay đổi theo thời điểm, region và loại tài nguyên; trước khi triển khai production phải kiểm tra tính năng, giới hạn, quota, giá và quyền trên Alibaba Cloud Console/tài liệu hiện hành.
