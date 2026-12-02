# Vai trò của Alibaba Cloud trong kiến trúc ứng dụng

## 1. Bức tranh tổng thể

Một ứng dụng hiện đại không chỉ có mã nguồn. Để người dùng có thể truy cập ổn định, ứng dụng còn cần máy tính chạy dịch vụ, mạng, lưu trữ, cơ sở dữ liệu, phân quyền, cơ chế triển khai, giám sát, sao lưu và quy trình xử lý sự cố. **Alibaba Cloud** cung cấp các dịch vụ điện toán đám mây để xây dựng và vận hành những thành phần đó.

Trong phạm vi **CLOUD_PROVIDERS_ALIBABA**, mục tiêu là hiểu cách tổ chức ứng dụng trên Alibaba Cloud, từ tài khoản, Resource Access Management (RAM), Virtual Private Cloud (VPC), Elastic Compute Service (ECS), Object Storage Service (OSS) và cơ sở dữ liệu đến container, serverless, sự kiện, bảo mật, khả năng mở rộng, quan sát hệ thống và kiểm soát chi phí. Bài này tập trung vào câu hỏi nền tảng: **Alibaba Cloud đứng ở đâu trong kiến trúc ứng dụng, giải quyết vấn đề gì và những quyết định nào vẫn thuộc về nhóm phát triển?**

Sau bài học, người học có thể:

- Phân biệt trách nhiệm của ứng dụng với các năng lực hạ tầng và dịch vụ do Alibaba Cloud cung cấp.
- Gắn một yêu cầu kiến trúc như cân bằng tải, lưu dữ liệu, xử lý bất đồng bộ hay phục hồi sự cố với nhóm dịch vụ phù hợp.
- Phác thảo đường đi của một yêu cầu từ người dùng đến ứng dụng, cơ sở dữ liệu và hệ thống quan sát.
- Giải thích các đánh đổi giữa ECS, container và serverless; giữa khả năng mở rộng, độ sẵn sàng, bảo mật và chi phí.
- Đề xuất một kiến trúc khởi đầu có thể triển khai, đo lường và cải tiến theo nhu cầu thực tế.

### 1.1. Từ yêu cầu kinh doanh đến thành phần kỹ thuật

Giả sử một cửa hàng trực tuyến cần cung cấp API sản phẩm, giỏ hàng, đặt hàng và tải ảnh. Các yêu cầu kinh doanh thường chuyển thành nhu cầu kỹ thuật như sau:

| Yêu cầu của ứng dụng | Nhu cầu kiến trúc | Ví dụ năng lực trên Alibaba Cloud |
|---|---|---|
Khách hàng truy cập website/API | Định tuyến, tên miền, TLS, cân bằng lưu lượng | DNS, Application Load Balancer (ALB), CDN/WAF khi phù hợp |
Chạy backend liên tục | Năng lực tính toán và triển khai | ECS, Container Service for Kubernetes (ACK), Serverless App Engine (SAE) |
Lưu đơn hàng có tính nhất quán giao dịch | Cơ sở dữ liệu quan hệ và sao lưu | ApsaraDB RDS hoặc dịch vụ cơ sở dữ liệu phù hợp |
Lưu ảnh và tệp tải lên | Lưu trữ đối tượng có thể mở rộng | OSS |
Giảm tải truy vấn thường xuyên | Bộ nhớ đệm | Tair hoặc dịch vụ cache tương thích |
Gửi thông báo sau khi đặt hàng | Truyền thông điệp, xử lý theo sự kiện | Message Queue for Apache RocketMQ, Message Service (MNS), EventBridge |
Phân quyền cho người và dịch vụ | Danh tính, chính sách truy cập, thông tin xác thực | RAM, vai trò RAM, Security Token Service (STS) khi cần |
Theo dõi lỗi và hiệu năng | Metric, log, trace, cảnh báo | CloudMonitor, Simple Log Service (SLS), Application Real-Time Monitoring Service (ARMS) |
Khôi phục sau lỗi | Dự phòng, sao lưu, quy trình khôi phục | Thiết kế nhiều vùng khả dụng, tính năng HA/backup của dịch vụ đã chọn |

Đây là **bản đồ năng lực**, không phải danh sách dịch vụ bắt buộc mua. Mỗi dịch vụ chỉ nên xuất hiện khi có yêu cầu chứng minh được lợi ích của nó.

## 2. Vai trò kiến trúc của Alibaba Cloud

### 2.1. Lớp hạ tầng cho ứng dụng

Tại trung tâm dữ liệu tự quản lý, đội kỹ thuật phải chuẩn bị máy chủ, mạng, ổ đĩa, nguồn điện và phần mềm hệ thống. Trên Alibaba Cloud, họ có thể cấp phát tài nguyên theo nhu cầu thông qua giao diện quản trị, API hoặc Infrastructure as Code (IaC). Ví dụ:

- **Region** là khu vực địa lý triển khai tài nguyên; vị trí ảnh hưởng đến độ trễ, yêu cầu lưu trú dữ liệu và phạm vi khôi phục sự cố.
- **Zone (Availability Zone)** là phạm vi hạ tầng tách biệt bên trong một region; dùng nhiều zone có thể giảm ảnh hưởng của sự cố tại một zone nếu toàn bộ chuỗi phụ thuộc được thiết kế phù hợp.
- **VPC** định nghĩa không gian mạng riêng; **vSwitch** chia mạng theo phạm vi zone, phục vụ bố trí tài nguyên và chính sách kết nối.
- **ECS** cung cấp máy ảo để chạy hệ điều hành, runtime, ứng dụng và công cụ do nhóm vận hành lựa chọn.
- **Cloud Disk** cung cấp lưu trữ dạng khối gắn với tài nguyên tính toán; **OSS** lưu đối tượng như ảnh, tài liệu, bản xuất báo cáo.

Alibaba Cloud giúp cấp phát và quản lý nền tảng hạ tầng; nhóm xây dựng ứng dụng vẫn quyết định cấu trúc dịch vụ, chính sách dữ liệu, quy trình phát hành, mô hình phân quyền và mục tiêu độ tin cậy.

### 2.2. Các lớp nền tảng và dịch vụ quản lý

Không phải workload nào cũng cần tự vận hành máy ảo. Ví dụ, nhóm có thể sử dụng RDS để giảm khối lượng quản trị cơ sở dữ liệu hoặc dùng dịch vụ container được quản lý để tập trung vào ứng dụng. Mức độ kiểm soát và trách nhiệm vận hành thay đổi theo cách triển khai.

| Cách chạy ứng dụng | Phần nhóm phát triển thường kiểm soát | Khi nào cân nhắc | Đánh đổi chính |
|---|---|---|---|
**ECS** | Hệ điều hành, runtime, tiến trình, bản vá, cấu hình triển khai | Ứng dụng cũ, yêu cầu tùy biến sâu, phần mềm đặc thù | Chủ động cao nhưng tự vận hành nhiều |
**ACK (Kubernetes)** | Image, manifest, workload, tài nguyên và chính sách ứng dụng | Nhiều dịch vụ container, cần hệ sinh thái Kubernetes | Tính linh hoạt cao nhưng kiến trúc/vận hành phức tạp hơn |
**SAE** | Mã ứng dụng, cấu hình, tài nguyên chạy, cách phát hành | Dịch vụ web/API muốn giảm gánh nặng quản lý hạ tầng container | Ít quyền kiểm soát nền tảng thấp hơn |
**Function Compute** | Hàm, sự kiện kích hoạt, cấu hình thực thi | Tác vụ theo sự kiện, xử lý ngắn hạn hoặc tải biến thiên | Phụ thuộc giới hạn thực thi, cách gọi và mô hình tính phí của dịch vụ |

Một hệ thống có thể phối hợp nhiều mô hình: API chính chạy trên SAE/ACK, tác vụ chuyển đổi ảnh chạy trên Function Compute, batch đặc thù chạy trên ECS. Chọn công nghệ theo tính chất workload và năng lực đội ngũ, không theo mức độ mới của sản phẩm.

### 2.3. Các lớp năng lực cắt ngang

Kiến trúc ứng dụng còn có các mối quan tâm xuyên suốt:

1. **Danh tính và quyền hạn:** ai được tạo tài nguyên, triển khai ứng dụng, đọc dữ liệu, gọi API của dịch vụ.
2. **Kết nối:** đường đi từ Internet vào ứng dụng, từ ứng dụng đến database, từ hệ thống đến dịch vụ bên ngoài.
3. **Quan sát:** biết điều gì đang xảy ra, ở đâu, ảnh hưởng đến ai và vì sao.
4. **Tính liên tục:** phân tán rủi ro, sao lưu, phục hồi và kiểm thử lỗi.
5. **Quản trị chi phí:** cấp phát đúng mức, đo mức sử dụng, phát hiện tài nguyên nhàn rỗi và ràng buộc ngân sách.

Nếu chỉ triển khai thành công backend mà bỏ qua các lớp này, hệ thống mới đáp ứng được chức năng, chưa chắc vận hành an toàn khi có người dùng thật.

## 3. Kiến trúc tham chiếu cho ứng dụng web/API

Sơ đồ sau mô tả một phương án tham chiếu cho hệ thống thương mại điện tử. Các thành phần CDN, WAF, cache, queue và công cụ quan sát được đưa vào khi có nhu cầu tương ứng. Sơ đồ không hàm ý tất cả dịch vụ phải nằm trong cùng subnet hoặc có thể thay thế cấu hình mạng thực tế.

```mermaid
flowchart TB
    U["Người dùng Web / Mobile"]
    EDGE["DNS, CDN, WAF (khi cần)"]
    LB["ALB - điểm vào HTTP/HTTPS"]
    U --> EDGE --> LB

    subgraph REGION["Một Alibaba Cloud Region"]
        subgraph VPC["VPC ứng dụng"]
            subgraph ZA["Zone A"]
                APP_A["Ứng dụng - bản sao A"]
            end
            subgraph ZB["Zone B"]
                APP_B["Ứng dụng - bản sao B"]
            end
            DB[("RDS - dữ liệu giao dịch")]
            CACHE[("Cache - khi cần")]
            MQ["Hàng đợi / sự kiện"]
            WORKER["Worker xử lý nền"]
        end
        OSS[("OSS - ảnh và tệp")]
        OBS["Metric / Log / Trace"]
    end

    LB --> APP_A
    LB --> APP_B
    APP_A --> DB
    APP_B --> DB
    APP_A -. "tra cứu nhanh" .-> CACHE
    APP_B -. "tra cứu nhanh" .-> CACHE
    APP_A --> MQ
    APP_B --> MQ
    MQ --> WORKER
    APP_A --> OSS
    APP_B --> OSS
    APP_A -. "telemetry" .-> OBS
    APP_B -. "telemetry" .-> OBS
    WORKER -. "telemetry" .-> OBS
```

**Diễn giải luồng chính:**

1. Người dùng gửi yêu cầu qua tên miền. Lớp biên có thể phân phối nội dung tĩnh qua CDN, áp dụng WAF cho lưu lượng web và chuyển yêu cầu động đến ALB.
2. ALB chuyển yêu cầu đến bản sao ứng dụng khỏe mạnh theo quy tắc cân bằng tải. Việc phát hiện trạng thái cần cấu hình health check và triển khai đủ bản sao.
3. Ứng dụng thực hiện nghiệp vụ, đọc/ghi RDS và chỉ dùng cache khi có chiến lược hết hạn, làm mới, xử lý dữ liệu cũ.
4. Ảnh sản phẩm, tệp hóa đơn hoặc bản xuất dữ liệu có thể lưu trên OSS. Backend tạo quyền truy cập thích hợp, chẳng hạn URL ký có thời hạn, thay vì mở quyền đọc công khai ngoài ý muốn.
5. Tác vụ không nhất thiết hoàn thành trong request HTTP (ví dụ gửi email, tạo thumbnail) được đưa qua cơ chế thông điệp/sự kiện cho worker.
6. Các thành phần gửi metric, log và trace về công cụ quan sát; hệ thống cảnh báo dựa trên dấu hiệu ảnh hưởng dịch vụ.

Sơ đồ có hai zone cho lớp ứng dụng để minh họa khả năng chịu lỗi. **Độ sẵn sàng của toàn hệ thống vẫn phụ thuộc cấu hình thực tế** của database, queue, mạng, DNS, vùng triển khai, sao lưu và cơ chế failover. Việc đặt hai máy ảo ở hai zone không tự động tạo ra hệ thống chịu lỗi toàn phần.

### 3.1. Phân biệt đường đi đồng bộ và bất đồng bộ

Với yêu cầu xem sản phẩm, phản hồi cần nhanh: client → backend → cache/database → client. Với yêu cầu đặt hàng, việc ghi nhận đơn hàng và thanh toán có ràng buộc nghiệp vụ; không nên tùy tiện tách thành tác vụ nền nếu chưa thiết kế tính nhất quán.

Một mẫu phổ biến là:

```text
POST /orders
  -> Xác thực người dùng, kiểm tra giỏ hàng
  -> Ghi đơn hàng và sự kiện cần phát vào DB (cùng giao dịch)
  -> Phản hồi mã đơn/trạng thái cho người dùng
  -> Tiến trình riêng công bố sự kiện từ outbox tới queue
  -> Worker gửi thông báo, cập nhật chỉ mục, làm báo cáo
```

Mẫu **transactional outbox** giúp giảm nguy cơ “đơn hàng đã lưu nhưng sự kiện không được phát” khi ứng dụng gặp lỗi giữa hai thao tác. Consumer vẫn cần xử lý **idempotency** (một sự kiện xử lý lại không tạo hậu quả sai) và cơ chế retry/dead-letter phù hợp. Chọn RocketMQ, MNS hoặc EventBridge theo ngữ nghĩa truyền tin, khả năng tích hợp và yêu cầu nghiệp vụ; chúng có các đặc tính khác nhau.

## 4. Lựa chọn dịch vụ theo nhu cầu kiến trúc

### 4.1. Năng lực tính toán

Câu hỏi đầu tiên là workload chạy liên tục hay theo sự kiện, có trạng thái cục bộ hay không, cần kiểm soát OS đến đâu và đội ngũ có khả năng vận hành Kubernetes hay không.

- **ECS:** dễ hình dung với ứng dụng Spring Boot đóng gói JAR chạy như dịch vụ hệ thống hoặc container trên VM. Cần quản lý bản vá, giám sát, mở rộng, vòng đời máy chủ.
- **ACK:** hợp lý khi nhiều microservice đã chuẩn hóa container và cần cơ chế orchestration như deployment, service discovery, rollout, policy. Cần quản trị cluster, network, quyền và tài nguyên container.
- **SAE:** phù hợp để chạy ứng dụng Java/web và phát hành phiên bản mà giảm việc trực tiếp quản lý cluster.
- **Function Compute:** phù hợp sự kiện từ OSS, HTTP hoặc hệ thống thông điệp, ví dụ tạo ảnh thumbnail. Phải đánh giá giới hạn thời gian chạy, khởi động, kết nối và chi phí theo cách sử dụng.

**Nguyên tắc:** bắt đầu từ mô hình vận hành đơn giản nhất đáp ứng được SLO, bảo mật và giới hạn sản phẩm; chỉ thêm Kubernetes hoặc microservices khi có lợi ích rõ ràng.

### 4.2. Dữ liệu và lưu trữ

| Loại dữ liệu | Đặc tính cần quan tâm | Hướng lựa chọn |
|---|---|---|
Đơn hàng, thanh toán, trạng thái giao dịch | Quan hệ, giao dịch, ràng buộc dữ liệu, phục hồi | RDS cho engine phù hợp (ví dụ MySQL) hoặc cơ sở dữ liệu quản lý tương đương |
Ảnh, video, tài liệu, bản sao tệp | Object, metadata, tải lên/tải xuống, vòng đời lưu trữ | OSS với bucket policy và lifecycle |
Dữ liệu truy cập lặp lại, có thể tái tạo | Độ trễ thấp, TTL, tỷ lệ cache hit, cache invalidation | Tair/cache |
Ổ dữ liệu gắn với máy ảo | Hệ thống tệp, IO block, snapshot, phụ thuộc máy | Cloud Disk |
Sự kiện và công việc nền | Mất/trùng thông điệp, thứ tự, retry, backpressure | Hệ thống queue/event thích hợp |

Không thay thế database giao dịch bằng OSS. OSS lưu object; nếu cần truy vấn bản ghi có transaction và quan hệ, hãy dùng database. Cũng không coi cache là nguồn dữ liệu chính khi nó có thể hết hạn hoặc bị loại bỏ.

### 4.3. Kết nối và phân tách mạng

Một cấu trúc mạng khởi đầu thường gồm VPC, các vSwitch cho tài nguyên ứng dụng, phân nhóm quy tắc truy cập và tuyến ra ngoài khi cần. Tư duy triển khai:

- Chỉ công bố các điểm vào thực sự cần Internet (ví dụ ALB hoặc endpoint được bảo vệ).
- Ưu tiên kết nối riêng cho backend, database và cache; giới hạn security group theo cổng, nguồn và chức năng.
- Chỉ cấp lối ra Internet cho thành phần cần gọi dịch vụ bên ngoài; kiểm soát đường đi và chi phí NAT/egress.
- Xác định dịch vụ nào nằm trong VPC, dịch vụ nào có endpoint/API riêng và cơ chế ủy quyền tương ứng; **không mặc định mọi dịch vụ đều là một máy trong subnet**.
- Kiểm tra kết nối giữa các zone/region, route, DNS, chính sách truy cập và timeout bằng thử nghiệm thực tế.

Một database có private endpoint vẫn cần credential và kiểm soát quyền truy cập. Phân vùng mạng chỉ là một lớp phòng thủ.

## 5. Bảo mật và mô hình trách nhiệm chia sẻ

Nhà cung cấp cloud vận hành các lớp hạ tầng của dịch vụ; khách hàng chịu trách nhiệm cấu hình và sử dụng dịch vụ đúng cách. Tỷ lệ trách nhiệm thay đổi theo ECS, cơ sở dữ liệu quản lý hoặc serverless.

| Lĩnh vực | Alibaba Cloud cung cấp/quản lý tùy dịch vụ | Nhóm ứng dụng phải quyết định và kiểm chứng |
|---|---|---|
Hạ tầng vật lý và nền tảng dịch vụ | Trung tâm dữ liệu, máy chủ nền, thành phần nền tảng thuộc phạm vi dịch vụ | Chọn region, kiến trúc dự phòng, mức dịch vụ phù hợp |
Truy cập tài nguyên | RAM, role, policy, STS và cơ chế xác thực | Nguyên tắc ít quyền nhất; vòng đời tài khoản, phê duyệt, kiểm toán |
Mạng và bảo vệ biên | VPC, security group, load balancer, WAF và dịch vụ bảo mật | Phân đoạn mạng, cấu hình ingress/egress, TLS, kiểm tra rule |
Dữ liệu | Khả năng mã hóa, backup, snapshot tùy dịch vụ | Phân loại dữ liệu, quản lý khóa, retention, khôi phục, quyền đọc/ghi |
Ứng dụng | Runtime và nền tảng chạy tùy mô hình | Chống lỗi xác thực/ủy quyền, kiểm thử, quản lý dependency, xử lý bí mật |

Trong một môi trường thực hành, áp dụng tối thiểu:

1. Dùng danh tính cá nhân và **RAM role** cho workload khi được hỗ trợ; tránh hard-code AccessKey trong source, image hoặc file commit. Dùng thông tin xác thực ngắn hạn khi phù hợp.
2. Phân quyền theo tài nguyên và hành động cần thiết: dịch vụ upload ảnh không cần quyền quản trị toàn bộ OSS.
3. Bật HTTPS tại điểm vào, bảo vệ API bằng xác thực/ủy quyền của ứng dụng và hạn chế bề mặt tấn công.
4. Không mở RDS, cache hoặc cổng quản trị máy chủ công khai nếu không có yêu cầu được xem xét kỹ.
5. Xử lý secret qua cơ chế quản lý bí mật phù hợp; áp dụng rotation, hạn chế log nội dung nhạy cảm.
6. Tạo và kiểm tra log kiểm toán thao tác quản trị; cấu hình cảnh báo cho thay đổi quyền hoặc truy cập bất thường.

Ví dụ sai thường gặp là cấp quyền OSS toàn cục cho ứng dụng chỉ cần ghi vào tiền tố `product-images/`. Một policy tối thiểu phải xác định chính xác bucket, thao tác và đường dẫn/tài nguyên cần thiết; cấu trúc policy cụ thể cần đối chiếu với dịch vụ và tài khoản triển khai thực tế.

## 6. Độ sẵn sàng, mở rộng và khôi phục sự cố

Cloud có khả năng cấp phát tài nguyên linh hoạt, nhưng ứng dụng chỉ mở rộng được nếu kiến trúc hỗ trợ.

**Mở rộng ngang:** với API ít trạng thái, chạy nhiều bản sao sau load balancer. Session nên lưu ở kho dùng chung hoặc thiết kế token phù hợp; không phụ thuộc session chỉ nằm trong RAM của một máy. Cấu hình health check, timeout, graceful shutdown và giới hạn kết nối để scale không làm mất request đang xử lý.

**Mở rộng dữ liệu:** nâng cấu hình RDS có thể giúp giai đoạn đầu, nhưng truy vấn kém, index thiếu, transaction kéo dài hoặc connection pool không đúng vẫn gây nghẽn. Cân nhắc cache, read replica hoặc tách khối lượng truy vấn sau khi có số đo. Read replica có thể xuất hiện độ trễ đồng bộ; không dùng cho luồng yêu cầu đọc ngay dữ liệu vừa ghi nếu chưa thiết kế.

**Dự phòng nhiều zone:** đặt các bản sao tính toán ở nhiều zone và chọn chế độ HA của database/dịch vụ theo mức sẵn sàng cần thiết. Kiểm chứng rằng mỗi zone đủ khả năng tiếp tục phục vụ khi một zone lỗi. Không giả định load balancer, database hay mọi thành phần tự có HA chỉ vì cùng dùng cloud.

**Khôi phục và mất dữ liệu:** xác định trước:

- **RPO (Recovery Point Objective):** lượng dữ liệu tối đa có thể chấp nhận mất, tính theo thời gian.
- **RTO (Recovery Time Objective):** khoảng thời gian tối đa để phục hồi chức năng.

Ví dụ, `RPO ≤ 15 phút` và `RTO ≤ 2 giờ` là **mục tiêu giả định của bài tập**, không phải cam kết mặc định từ Alibaba Cloud. Chỉ được công bố đạt mục tiêu khi lịch backup, cơ chế replication, runbook và bài diễn tập restore chứng minh được.

Đối với sự cố toàn region, thiết kế multi-region kéo theo bài toán bản sao dữ liệu, DNS/routing, secret, thứ tự ghi và chi phí; không nên triển khai chỉ để “đúng chuẩn” khi chưa có yêu cầu kinh doanh.

## 7. Quan sát hệ thống và vận hành

Trong vận hành, câu hỏi quan trọng không chỉ là “máy có chạy không?” mà là “người dùng có đặt được hàng không?”.

| Tín hiệu | Ví dụ chỉ số | Quyết định hỗ trợ |
|---|---|---|
Lưu lượng | Requests/giây, số giao dịch, queue depth | Dự báo năng lực, mở rộng |
Độ trễ | p50, p95, p99 của endpoint; thời gian truy vấn DB | Tìm điểm nghẽn, đặt SLO |
Lỗi | Tỷ lệ HTTP 5xx, timeout, lỗi thanh toán, retry | Phát hiện và ưu tiên sự cố |
Tài nguyên | CPU, RAM, disk IOPS, kết nối DB, tỷ lệ cache hit | Điều chỉnh cấu hình, tối ưu chi phí |
Luồng nền | Tuổi thông điệp, số lần retry, số thông điệp thất bại | Xác định backlog và xử lý trùng |
Kinh doanh | Tỷ lệ đặt hàng thành công, thời gian xử lý đơn | Đánh giá ảnh hưởng người dùng |

**CloudMonitor** hữu ích cho metric tài nguyên và cảnh báo; **SLS** để tập trung, tìm kiếm log; **ARMS** có thể dùng cho giám sát ứng dụng và phân tích trace tùy tích hợp. Ứng dụng nên phát sinh correlation/trace ID xuyên suốt request và sự kiện, ghi log có cấu trúc, tránh lộ thông tin cá nhân hoặc secret.

Ví dụ cấu hình ứng dụng Spring Boot có thể lấy thông tin database từ môi trường triển khai:

```yaml
# application.yml - ví dụ nguyên tắc cấu hình, không chứa bí mật thật
spring:
  datasource:
    url: ${JDBC_URL}
    username: ${DB_USERNAME}
    password: ${DB_PASSWORD}

management:
  endpoints:
    web:
      exposure:
        include: health,info,prometheus
```

Endpoint health/metric phải được giới hạn truy cập phù hợp. Khai báo endpoint không tự động gửi metric lên hệ thống quan sát; cần cấu hình thư viện, cơ chế thu thập hoặc agent tương ứng. Việc bật `prometheus` còn phụ thuộc dependency và cấu hình Spring Boot Actuator đang dùng.

Một quy trình vận hành tối thiểu: triển khai có kiểm soát → kiểm tra health và chỉ số dịch vụ → cảnh báo theo SLO → phân loại sự cố dựa trên log/trace → rollback hoặc sửa lỗi → tổng kết nguyên nhân và cập nhật runbook.

## 8. Chi phí là một chiều của kiến trúc

Mô hình cloud làm cho việc thử nghiệm và mở rộng nhanh hơn, nhưng đồng thời tạo ra nhiều điểm phát sinh chi phí. Chi phí ứng dụng không chỉ nằm ở giá máy chủ:

| Nhóm chi phí | Ví dụ nguồn phát sinh | Cách kiểm soát |
|---|---|---|
Compute | ECS, node ACK, tài nguyên SAE, lần gọi hàm | Chọn kích thước theo tải đo được, tự động mở rộng có giới hạn |
Database/cache | Instance, dung lượng lưu trữ, backup, bản sao | Thiết lập dung lượng, retention và khả năng chịu tải phù hợp |
Network | Băng thông/Internet egress, NAT, traffic liên zone/region theo biểu phí áp dụng | Theo dõi lưu lượng thực, tối ưu cache và đường đi dữ liệu |
Storage | Dung lượng OSS, request, lớp lưu trữ, truy xuất dữ liệu | Lifecycle, lưu trữ đúng cấp, xóa tệp không còn cần |
Observability | Log ingestion, retention, metric/trace theo dịch vụ | Thu thập có chủ đích, quy định thời gian lưu |
Khả năng sẵn sàng | Bản sao, dự phòng, môi trường DR | Gắn chi phí với RTO/RPO và mức độ ảnh hưởng kinh doanh |

Tại giai đoạn đầu, một hệ thống vừa tải có thể chạy với ít thành phần quản lý tốt thay vì nhiều cluster phức tạp. Khi số liệu cho thấy điểm nghẽn, mới quyết định nâng cấu hình, nhân bản hoặc tách dịch vụ. Thiết lập tag/nhãn cho môi trường và nhóm sở hữu, ngân sách/cảnh báo chi phí, lịch dừng tài nguyên thử nghiệm nếu phù hợp.

Không sử dụng giá hoặc hạn mức định mức trong tài liệu thiết kế khi chưa kiểm tra theo **region, cấu hình, hình thức thanh toán và ngày báo giá**. Chi phí và điều kiện dịch vụ thay đổi theo thời gian.

## 9. Bài toán thực tế: kiến trúc cho một ứng dụng bán hàng

Giả định nhóm có một ứng dụng Spring Boot dạng modular monolith với API sản phẩm, tài khoản và đơn hàng. Người dùng tải ảnh sản phẩm; email xác nhận có thể đến sau khi đơn hàng được ghi thành công. Đặt một bộ yêu cầu **minh họa**:

- Có đợt khuyến mãi tạo tải cao gấp nhiều lần ngày thường, với mục tiêu thử nghiệm ở mức **200 request/giây**.
- API đọc sản phẩm hướng đến **p95 dưới 500 ms** trong kịch bản đo đã xác định.
- Dữ liệu đơn hàng cần backup và có quy trình khôi phục được diễn tập.
- Ngân sách có giới hạn, đội vận hành nhỏ, ưu tiên ít thành phần phải tự quản trị.

### 9.1. Một thiết kế khởi đầu có thể giải thích được

1. Chọn region gần phần lớn người dùng và phù hợp quy định dữ liệu; xác định mục tiêu độ trễ bằng đo thực tế.
2. Tạo VPC và vSwitch phục vụ lớp ứng dụng; cấu hình security group giới hạn truy cập.
3. Chạy backend trên **SAE** hoặc một nhóm **ECS** tùy kinh nghiệm vận hành. Bắt đầu với một ứng dụng được đóng gói rõ ràng và có thể nhân bản. Cân nhắc ACK khi yêu cầu Kubernetes thật sự xuất hiện.
4. Dùng **ALB** cho API HTTP, TLS và health check; triển khai bản sao ở nhiều zone khi SLO/độ sẵn sàng đòi hỏi.
5. Lưu đơn hàng trong **RDS**; bật tính năng backup/HA tương ứng gói dịch vụ, xác minh restore. Dùng **OSS** cho ảnh, không ghi ảnh lâu dài vào disk cục bộ của instance.
6. Khi tác vụ email làm chậm request, thêm queue hoặc event service và worker để xử lý nền, có cơ chế retry/idempotency.
7. Tích hợp CloudMonitor, log tập trung, trace và cảnh báo; thu thập số liệu trước khi thêm cache hoặc cấu phần phức tạp.

### 9.2. Quy trình triển khai gợi ý

```mermaid
flowchart LR
    C["Commit mã nguồn"] --> T["Test + quét dependency"]
    T --> B["Build artifact/image"]
    B --> R["Đẩy artifact vào kho phù hợp"]
    R --> D["Triển khai theo phiên bản"]
    D --> H{"Health, metric, smoke test đạt?"}
    H -- "Có" --> P["Mở lưu lượng / theo dõi SLO"]
    H -- "Không" --> RB["Rollback, điều tra log/trace"]
```

IaC có thể mô tả VPC, vSwitch, security group và tài nguyên quản lý bằng một quy trình review như code. Pipeline CI/CD chịu trách nhiệm build, kiểm thử, xuất bản và triển khai; cơ chế release cần hỗ trợ rollback. Cấu hình của dev, staging và production nên tách biệt về quyền, dữ liệu và mục đích sử dụng.

### 9.3. Đo trước khi điều chỉnh

Tiến hành load test với tập dữ liệu và mô hình traffic gần thực tế. Ghi rõ tổng request/giây, tỷ lệ lỗi, p95/p99, CPU/RAM, kết nối và thời gian truy vấn DB, queue depth, chi phí ước tính. Nếu p95 không đạt, phân tích trace và truy vấn chậm trước khi tăng số instance. Nếu đọc dữ liệu gây tải DB cao, khảo sát index, cache và giới hạn truy vấn. Nếu đặt hàng thất bại khi retry, bổ sung idempotency ở biên API và worker.

## 10. Những nhầm lẫn thường gặp

| Nhận định vội vàng | Cách hiểu đúng |
|---|---|
“Đưa ứng dụng lên cloud là tự có HA.” | HA phụ thuộc cấu trúc nhiều bản sao, zone, chế độ HA của từng dịch vụ và diễn tập failover. |
“Có nhiều instance thì database cũng chịu được tải tăng.” | Database và downstream vẫn là tài nguyên chung; cần giới hạn kết nối và tối ưu truy vấn. |
“Đặt dữ liệu trong VPC là đã an toàn.” | Vẫn cần kiểm soát danh tính, quyền tài nguyên, mã hóa, secret và kiểm toán. |
“Serverless không phải vận hành.” | Vẫn phải quản trị code, cấu hình, sự kiện, quota, độ trễ, log, chi phí và dữ liệu. |
“Dùng càng nhiều dịch vụ managed càng tốt.” | Mỗi dịch vụ thêm độ phức tạp, ràng buộc và chi phí tích hợp; chọn theo nhu cầu. |
“OSS, Cloud Disk và database là các loại lưu trữ thay thế lẫn nhau.” | Chúng phục vụ object, block/filesystem và dữ liệu có truy vấn/giao dịch khác nhau. |
“Autoscaling sẽ xử lý mọi spike.” | Phụ thuộc metric kích hoạt, thời gian khởi tạo, quota, giới hạn downstream và thiết kế không trạng thái. |
“Backup thành công nghĩa là đã có disaster recovery.” | Phải thử khôi phục và đo RPO/RTO trong tình huống giả lập. |

## 11. Bài thực hành thiết kế

**Đề bài:** thiết kế kiến trúc Alibaba Cloud cho ứng dụng đặt hàng có API Spring Boot, ảnh sản phẩm và chức năng gửi email xác nhận. Dự kiến ban đầu tải vừa phải; có các đợt tăng tải ngắn; đội ngũ ba người phụ trách cả phát triển và vận hành.

**Sản phẩm cần nộp:**

1. Sơ đồ có region/zone, VPC, đường vào Internet, backend, database, object storage và luồng công việc nền nếu cần.
2. Bảng chọn giữa ECS, ACK, SAE và Function Compute cho từng workload, kèm lý do và trách nhiệm vận hành.
3. Phác thảo quyền RAM cho pipeline triển khai và cho workload ghi/đọc ảnh, nêu cách xử lý secret.
4. Ít nhất năm metric hoặc tín hiệu cảnh báo liên hệ trực tiếp đến trải nghiệm đặt hàng.
5. Giả định RPO/RTO, lịch backup, tình huống thử khôi phục và danh sách điểm lỗi đơn lẻ cần xử lý.
6. Ước tính các *nhóm* chi phí chính, giả định đo tải và cách đặt cảnh báo ngân sách.

**Tiêu chí tự đánh giá:** giải thích được vì sao mỗi dịch vụ xuất hiện; không công bố database; xử lý được retry và mất kết nối; có phương án mở rộng; có log/metric/trace; mục tiêu HA và khôi phục có cách kiểm chứng. Không cần sử dụng tất cả sản phẩm Alibaba Cloud để đạt yêu cầu.

## 12. Câu hỏi ôn tập

1. Alibaba Cloud hỗ trợ những lớp nào của một kiến trúc ứng dụng? Lớp nào đội phát triển vẫn phải chủ động thiết kế?
2. Vì sao hai bản sao backend ở hai zone chưa đủ để bảo đảm hệ thống đặt hàng luôn khả dụng?
3. Phân biệt vai trò của ECS, ACK, SAE và Function Compute với ví dụ workload cụ thể.
4. Khi nào nên chọn RDS, OSS, cache và queue? Điều gì xảy ra nếu dùng nhầm các loại dịch vụ này?
5. Một API ghi đơn hàng vào DB rồi gửi message ngay có rủi ro nhất quán nào? Transactional outbox và idempotency giải quyết phần nào?
6. Đâu là các thành phần của chi phí cloud ngoài máy chủ và cách xác minh giả định chi phí?
7. Làm thế nào chứng minh mục tiêu p95, RPO và RTO thay vì chỉ ghi chúng trong tài liệu?

Alibaba Cloud đóng vai trò nền tảng cung cấp tài nguyên và dịch vụ để hiện thực hóa các quyết định kiến trúc. Bản thiết kế tốt bắt đầu từ luồng nghiệp vụ, rủi ro và mục tiêu đo lường được; sau đó mới ánh xạ sang ECS, VPC, OSS, RDS, container, serverless, dịch vụ sự kiện và các công cụ vận hành tương ứng.
