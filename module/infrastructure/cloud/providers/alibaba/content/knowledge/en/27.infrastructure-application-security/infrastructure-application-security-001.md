# Threat modeling cho ứng dụng trên Alibaba Cloud

## 1. Vì sao cần threat modeling?

Khi triển khai một ứng dụng lên Alibaba Cloud, việc bật HTTPS, cấu hình Security Group hoặc sử dụng Web Application Firewall (WAF) chỉ giải quyết những nhóm rủi ro nhất định. Một API vẫn có thể để lộ đơn hàng của khách hàng khác dù được bảo vệ bởi WAF; một Pod trên Kubernetes vẫn có thể đọc dữ liệu OSS ngoài phạm vi công việc nếu được cấp quyền quá rộng; một bản sao lưu có thể bị xóa bởi tài khoản quản trị bị chiếm đoạt.

**Threat modeling (mô hình hóa mối đe dọa)** là hoạt động có hệ thống nhằm xác định tài sản cần bảo vệ, cách dữ liệu và quyền truy cập đi qua hệ thống, những kịch bản tấn công có thể xảy ra, mức độ rủi ro và biện pháp kiểm soát có thể kiểm chứng. Đây là công việc thiết kế và đánh giá bảo mật, không phải một công cụ quét lỗ hổng hay một sản phẩm Alibaba Cloud riêng lẻ.

Trong module **`CLOUD_PROVIDERS_ALIBABA`**, người học đi từ tài khoản, phân quyền, VPC, ECS, OSS, cơ sở dữ liệu đến container, serverless, sự kiện, giám sát và chi phí. Threat modeling kết nối các thành phần đó thành một bức tranh an toàn tổng thể: ai có thể truy cập tài nguyên nào, đi qua ranh giới tin cậy nào, dữ liệu nhạy cảm tồn tại ở đâu và khi một lớp phòng vệ thất bại thì điều gì xảy ra.

Sau bài học, người học có thể:

- Vẽ sơ đồ luồng dữ liệu (Data Flow Diagram, **DFD**) và xác định các **trust boundary** của một ứng dụng trên Alibaba Cloud.
- Áp dụng **STRIDE** để tìm mối đe dọa đối với người dùng, API, workload, dữ liệu và control plane của đám mây.
- Đánh giá và ưu tiên rủi ro theo tiêu chí nhất quán, ghi rõ giả định và rủi ro còn lại.
- Chọn biện pháp phòng vệ phù hợp với RAM, VPC, ACK/ECS, OSS, RDS, WAF, Cloud Firewall, KMS, ActionTrail và các dịch vụ quan sát.
- Chuyển mô hình thành yêu cầu kỹ thuật, kịch bản kiểm thử, cảnh báo và danh sách công việc có người chịu trách nhiệm.

## 2. Phạm vi, tài sản và trách nhiệm bảo mật

### 2.1. Bắt đầu từ mục tiêu kinh doanh

Giả sử một nền tảng thương mại điện tử chạy Java/Spring Boot trên Alibaba Cloud cho phép người dùng đăng nhập, xem đơn hàng và tải hóa đơn. Đặt ra một số giả định để mô hình có thể kiểm tra:

| Thành phần | Giả định trong bài |
| --- | --- |
| Người dùng | Truy cập ứng dụng qua trình duyệt hoặc ứng dụng di động; mỗi đơn hàng thuộc về một tenant và một người dùng |
| Điểm vào | HTTPS qua WAF và Application Load Balancer (ALB) đến API |
| Xử lý | Spring Boot triển khai trong Container Service for Kubernetes (ACK), workload ở mạng riêng trong VPC |
| Dữ liệu | ApsaraDB RDS for MySQL lưu đơn hàng; Object Storage Service (OSS) lưu hóa đơn riêng tư |
| Định danh workload | RAM role và thông tin xác thực ngắn hạn qua Resource RAM Role Service Account (RRSA) cho Pod ACK khi thích hợp |
| Bí mật | KMS Secrets Manager quản lý mật khẩu và thông tin nhạy cảm của ứng dụng |
| Vận hành | CI/CD phát hành image; ActionTrail ghi thao tác control plane; Simple Log Service (SLS) nhận log ứng dụng |

Đây là **kiến trúc tham chiếu giả định**, không có nghĩa mọi ứng dụng Alibaba Cloud đều sử dụng đủ các dịch vụ trên. Với ECS, Function Compute hoặc Serverless App Engine, tên workload và cách cấp quyền thay đổi nhưng cách phân tích tài sản, luồng dữ liệu và ranh giới tin cậy vẫn áp dụng được.

### 2.2. Liệt kê tài sản và tác động khi bị xâm phạm

| Tài sản | Yêu cầu bảo vệ chính | Hậu quả nếu thất bại |
| --- | --- | --- |
| Token phiên và danh tính khách hàng | Xác thực, toàn vẹn, giới hạn thời gian sử dụng | Mạo danh, chiếm quyền tài khoản |
| Đơn hàng và dữ liệu cá nhân trong RDS | Bí mật, toàn vẹn, phân tách tenant | Lộ dữ liệu, sửa đơn, vi phạm nghĩa vụ bảo vệ dữ liệu |
| Hóa đơn trong OSS | Chỉ chủ sở hữu được đọc; đối tượng không bị sửa trái phép | Lộ hóa đơn hoặc phát tán tài liệu giả |
| RAM role, STS token, mật khẩu cơ sở dữ liệu | Đặc quyền tối thiểu và bảo vệ bí mật | Truy cập hàng loạt dịch vụ, leo thang đặc quyền |
| Image, manifest và pipeline CI/CD | Nguồn gốc, toàn vẹn, quyền phát hành | Đưa mã độc vào môi trường production |
| API, kết nối RDS và khả năng hoạt động | Sẵn sàng, khả năng phục hồi | Gián đoạn giao dịch, mất doanh thu |
| Audit log, backup, cấu hình bảo mật | Khả năng truy vết, chống sửa/xóa trái phép | Không điều tra được sự cố, không phục hồi được dữ liệu |

Ba thuộc tính **CIA** thường dùng để xác định tác động: *Confidentiality* (bí mật), *Integrity* (toàn vẹn), *Availability* (sẵn sàng). Tùy ứng dụng, cần bổ sung khả năng truy vết, quyền riêng tư và giới hạn chi phí phát sinh do truy cập sai hoặc lưu lượng tấn công.

### 2.3. Mô hình trách nhiệm chia sẻ

Alibaba Cloud chịu trách nhiệm bảo vệ phần hạ tầng nền tảng trong phạm vi dịch vụ cung cấp. Khách hàng vẫn phải thiết kế và cấu hình bảo mật cho dữ liệu, danh tính, mạng, code và workload của mình. Phân chia cụ thể phụ thuộc mô hình dịch vụ:

| Lớp | Ví dụ trách nhiệm phía ứng dụng/đơn vị vận hành |
| --- | --- |
| Danh tính và quyền | MFA cho quản trị, không sử dụng tài khoản gốc hằng ngày, quyền RAM tối thiểu, quản lý danh tính workload |
| Mạng | Thiết kế VPC/vSwitch, Security Group, đường vào ALB, tuyến outbound, phân đoạn mạng |
| Workload | Vá lỗ hổng code và dependency, bảo vệ image, cấu hình runtime, RBAC và NetworkPolicy cho ACK khi được hỗ trợ |
| Dữ liệu | Phân loại, mã hóa, chính sách OSS/RDS, kiểm soát truy cập theo tenant, backup và phục hồi |
| Giám sát | Bật log cần thiết, lưu giữ đủ lâu, cảnh báo, phân quyền đọc log và thực hành ứng phó |

**Lưu ý:** Dịch vụ được quản lý không tự động bảo đảm rằng API đã phân quyền đúng, bucket không công khai, role không quá rộng hoặc bí mật không bị ghi vào log.

## 3. Vẽ Data Flow Diagram và đánh dấu trust boundary

### 3.1. DFD mô tả luồng dữ liệu, không chỉ kết nối mạng

DFD nên có bốn nhóm thành phần: thực thể bên ngoài (khách hàng, hệ thống CI/CD), tiến trình xử lý (WAF, API, worker), kho dữ liệu (RDS, OSS, log) và các luồng dữ liệu kèm giao thức, danh tính và hướng truyền. Một luồng `API → OSS` cần nêu **API dùng danh tính nào để đọc object nào**, không chỉ ghi rằng có kết nối HTTPS.

```mermaid
flowchart LR
    USER["Khách hàng / trình duyệt"]
    CICD["Hệ thống CI/CD"]

    subgraph EDGE["Ranh giới 1: điểm vào Internet"]
      WAF["WAF"]
      ALB["ALB - HTTPS ingress"]
    end

    subgraph VPC["Ranh giới 2: VPC và workload riêng tư"]
      API["ACK Pod - Spring Boot API"]
      DB[("RDS MySQL - đơn hàng")]
    end

    subgraph CLOUD["Ranh giới 3: dịch vụ dữ liệu và định danh"]
      OSS[("OSS private - hóa đơn")]
      RAM["RAM / STS / RRSA"]
      KMS["KMS Secrets Manager"]
    end

    subgraph OPS["Ranh giới 4: vận hành và quan sát"]
      SLS[("SLS - application logs")]
      AUDIT["ActionTrail - API audit"]
    end

    USER -->|"F1: HTTPS + access token"| WAF
    WAF -->|"F2: HTTP(S) đã kiểm tra"| ALB
    ALB -->|"F3: request tới API"| API
    API -->|"F4: SQL có xác thực"| DB
    API -->|"F5: đọc/ghi object"| OSS
    API -->|"F6: nhận quyền ngắn hạn"| RAM
    API -->|"F7: lấy bí mật"| KMS
    API -->|"F8: log ứng dụng"| SLS
    CICD -.->|"F9: phát hành phiên bản"| API
    RAM -.->|"Sự kiện quản trị/API được hỗ trợ"| AUDIT
```

Sơ đồ minh họa các **ranh giới phân tích**, không khẳng định WAF, ALB, RAM, KMS, OSS và ActionTrail cùng thuộc một subnet, hay luồng mạng đi trực tiếp theo mọi mũi tên. Trong triển khai thực tế, cần bổ sung sơ đồ mạng, cấu hình endpoint, nơi kết thúc TLS, đường NAT/egress, tuyến kết nối thực tế và quyền cần thiết. ActionTrail ghi các loại sự kiện cloud API được hỗ trợ; **log nghiệp vụ từ Spring Boot phải được thu thập riêng**.

### 3.2. Chỗ nào phải đặt trust boundary?

Một **trust boundary** xuất hiện khi dữ liệu, danh tính hoặc quyền đi từ miền kiểm soát này sang miền khác. Với ví dụ trên, cần kiểm tra tối thiểu:

1. **Internet → WAF/ALB:** request và token từ người dùng chưa được tin cậy; có thể bị giả mạo, gửi quá mức hoặc chứa payload độc hại.
2. **ALB → ACK API:** WAF lọc một phần lưu lượng nhưng API vẫn phải xác thực, phân quyền và kiểm tra dữ liệu đầu vào. Cần xác định có đường nào truy cập trực tiếp origin để né WAF không.
3. **API → RDS/OSS:** danh tính workload phải chỉ được thực hiện thao tác cần thiết; dữ liệu cần tách theo người dùng/tenant và được truyền trên kênh phù hợp.
4. **Pod → dịch vụ metadata, RAM/STS, KMS:** code trong Pod có thể bị khai thác; không được mặc định rằng mọi Pod có quyền tương đương node hoặc được đọc tất cả secret.
5. **CI/CD → cluster và tài khoản cloud:** quy trình build và phát hành là một miền tin cậy riêng; khóa triển khai hoặc quyền thay đổi hạ tầng bị lộ có thể dẫn đến toàn bộ môi trường bị chiếm.
6. **Production → hệ thống log và backup:** người có quyền sửa workload không nên mặc nhiên có quyền xóa bằng chứng hoặc bản sao lưu.

Đối với từng luồng, ghi thêm: **nguồn → đích**, giao thức, dữ liệu, danh tính/role, kiểm soát hiện có, người sở hữu và bằng chứng cấu hình. Những thông tin này giúp tránh bỏ sót đường truy cập phụ như API nội bộ, tác vụ cron, webhook, console quản trị hoặc hệ thống bên thứ ba.

## 4. Phân tích các mối đe dọa với STRIDE

**STRIDE** cung cấp sáu góc nhìn để đặt câu hỏi đối với từng tiến trình và luồng dữ liệu. Một kịch bản có thể thuộc nhiều loại cùng lúc; STRIDE là danh sách gợi ý phân tích chứ không bảo đảm tìm thấy mọi lỗ hổng.

| Nhóm | Câu hỏi cần đặt | Ví dụ trên Alibaba Cloud | Hướng kiểm soát |
| --- | --- | --- | --- |
| **S — Spoofing** (mạo danh) | Ai có thể giả làm người dùng, Pod, dịch vụ hoặc quản trị viên? | JWT bị đánh cắp; AccessKey của RAM user bị lộ; workload dùng chung danh tính | Xác thực và xác minh token, MFA cho tài khoản con người, RAM role và STS ngắn hạn, RRSA theo service account |
| **T — Tampering** (sửa đổi trái phép) | Ai có thể thay đổi request, object, image, cấu hình hay log? | CI/CD đẩy image bị thay thế; hóa đơn OSS bị ghi đè; tham số sửa giá bị tin tưởng | Kiểm tra quyền ghi và tính toàn vẹn, quy trình duyệt release, kiểm tra image, chính sách OSS, xác nhận giá tại máy chủ |
| **R — Repudiation** (chối bỏ hành động) | Có chứng minh được ai làm gì và lúc nào không? | RAM role sửa Security Group hoặc xóa bucket nhưng không có bản ghi đủ thời gian lưu | ActionTrail, log ứng dụng có correlation ID, thời gian đồng bộ, quản lý truy cập và lưu giữ log |
| **I — Information Disclosure** (lộ thông tin) | Dữ liệu nhạy cảm có thể thoát qua đâu? | OSS cho phép đọc công khai; IDOR `/orders/{id}`; secret bị in ra log | OSS Block Public Access, phân quyền theo tenant, mã hóa, che dữ liệu trong log, quyền tối thiểu |
| **D — Denial of Service** (từ chối dịch vụ) | Tài nguyên nào bị cạn bởi lưu lượng hoặc hoạt động đắt đỏ? | HTTP flood; truy vấn tiêu tốn CPU/connection RDS; hàng đợi công việc quá tải | Anti-DDoS/WAF theo lớp, rate limiting, timeout, quota, giới hạn pool, autoscaling và kiểm thử tải |
| **E — Elevation of Privilege** (leo thang quyền) | Danh tính ít quyền có thể đạt quyền cao hơn không? | Pod đọc credentials của node; role CI có quyền thay đổi RAM; người dùng thường gọi API admin | RRSA, scope RAM chặt, Kubernetes RBAC, admission policy, phân tách quyền CI/CD, kiểm tra phân quyền trong API |

Không có quan hệ một-một giữa mối đe dọa và sản phẩm bảo mật: **WAF không giải quyết lỗi phân quyền theo đối tượng**, mã hóa không thay thế kiểm soát truy cập, và ActionTrail không thay thế audit log chứa các quyết định nghiệp vụ của ứng dụng.

### 4.1. Ví dụ phân rã một chuỗi tấn công

Xét endpoint `GET /api/orders/{orderId}`. Kẻ tấn công đăng nhập bằng tài khoản hợp lệ của tenant A, đoán một `orderId` của tenant B rồi gửi request. Nếu ứng dụng chỉ kiểm tra rằng người gọi đã đăng nhập và truy vấn đơn hàng theo `id`, nó có thể trả dữ liệu của tenant B (**Broken Object Level Authorization/IDOR**). HTTPS và WAF không giúp xác định quan hệ sở hữu đơn hàng này.

Chuỗi phân tích:

1. **Điểm vào:** F1/F3, request đã có token hợp lệ.
2. **Ranh giới:** người dùng bên ngoài → API → dữ liệu tenant khác trong RDS.
3. **Tài sản:** thông tin giao dịch và cá nhân của tenant B.
4. **Khả năng kẻ tấn công:** sở hữu tài khoản bình thường, thay `orderId`, gửi nhiều request.
5. **Kết quả xấu:** lộ đơn hàng; nếu endpoint hỗ trợ sửa thì có thể ảnh hưởng toàn vẹn.
6. **Biện pháp:** lấy `tenantId` từ định danh đã xác thực; lọc dữ liệu bằng cả `orderId` và `tenantId`; kiểm tra quyền trên **mọi** thao tác đọc/ghi; kiểm thử chéo tenant.

Ví dụ Java/Spring Boot dưới đây minh họa yêu cầu phân quyền ở tầng truy vấn. `AppPrincipal`, `OrderRepository` và `OrderDto` là các kiểu do ứng dụng định nghĩa:

```java
@GetMapping("/api/orders/{orderId}")
public OrderDto getOrder(
        @PathVariable UUID orderId,
        @AuthenticationPrincipal AppPrincipal principal) {

    // tenantId lấy từ danh tính đã xác thực, không lấy từ query/body của client.
    Order order = orderRepository
            .findByIdAndTenantId(orderId, principal.tenantId())
            .orElseThrow(() -> new ResponseStatusException(HttpStatus.NOT_FOUND));

    return OrderDto.from(order);
}
```

Để đoạn mã an toàn trong thực tế, cần cấu hình Spring Security kiểm tra JWT/session, đảm bảo `principal` đáng tin cậy và xử lý quyền sở hữu chi tiết hơn nếu vai trò nghiệp vụ yêu cầu. Kiểm thử phải bao gồm: cùng tenant được xem đúng quyền; khác tenant nhận lỗi; phiên hết hạn bị từ chối; không có đường truy cập thay thế bỏ qua điều kiện `tenantId`.

### 4.2. Tấn công từ Pod sang tài nguyên cloud

Giả sử kẻ tấn công khai thác một lỗ hổng thực thi mã trong Pod API. Nếu các Pod có thể sử dụng credentials của ECS node với quyền rộng, kẻ tấn công có thể gọi OSS, RDS hoặc các API quản trị ngoài nhiệm vụ của ứng dụng. Khi mô hình hóa, phải kiểm tra **quyền mà một Pod bị chiếm có thể nhận được**, không chỉ quyền của người dùng HTTP.

Với ACK, **RRSA** cho phép liên kết Kubernetes service account với một RAM role để lấy STS token ngắn hạn, nhờ đó phân quyền theo Pod/service account. Phải kiểm tra đúng cấu hình RRSA, trust policy, quyền của role và đường tiếp cận metadata; riêng RRSA không chữa lỗi chạy container quá đặc quyền hay lỗ hổng trong mã ứng dụng.

### 4.3. Lộ dữ liệu OSS do cấu hình sai

Một bucket hóa đơn được đặt `public-read` hoặc bucket policy quá rộng có thể cho phép người không xác thực tải dữ liệu. Mô hình cần bao gồm cả việc cấu hình bị thay đổi về sau, không chỉ trạng thái lúc khởi tạo.

Giảm rủi ro bằng cách giữ bucket ở chế độ riêng tư, bật **Block Public Access** ở phạm vi thích hợp, cấp quyền đọc/ghi giới hạn cho role ứng dụng, dùng liên kết có thời hạn khi cần chia sẻ, mã hóa dữ liệu và kiểm tra drift cấu hình. Với URL ký tạm thời, phải cân nhắc thời hạn, quyền thao tác, khả năng lộ URL qua log hoặc lịch sử trình duyệt; URL ký không tự kiểm tra quyền người dùng sau khi phát hành.

## 5. Chấm điểm và ưu tiên xử lý rủi ro

Một mô hình hữu dụng phải đưa ra quyết định. Có thể dùng thang **Khả năng xảy ra (L)** và **Mức tác động (I)** từ 1 đến 5, cùng công thức đơn giản `Risk = L × I`. Đây là thang **định tính quy đổi số để so sánh**, không phải xác suất hay ước lượng tổn thất chính xác. Cả nhóm cần thống nhất tiêu chí và ghi rõ giả định.

| Điểm | Khả năng (L) | Tác động (I) |
| --- | --- | --- |
| 1 | Cần điều kiện rất khó xảy ra hoặc nhiều lớp phải bị phá | Ảnh hưởng nhỏ, khôi phục nhanh |
| 2 | Ít khả năng với cấu hình hiện tại | Ảnh hưởng hạn chế đến một thành phần |
| 3 | Có kịch bản khả thi và điều kiện phù hợp | Gián đoạn đáng kể hoặc lộ một phần dữ liệu |
| 4 | Dễ khai thác khi có quyền truy cập phổ biến/điểm yếu rõ | Nhiều khách hàng hoặc dịch vụ quan trọng bị ảnh hưởng |
| 5 | Đường tấn công gần như trực tiếp, kiểm soát rất yếu | Toàn bộ dữ liệu nhạy cảm, môi trường production hoặc hoạt động cốt lõi có nguy cơ |

Quy ước ví dụ: **1–4 thấp**, **5–8 trung bình**, **9–14 cao**, **15–25 rất cao**. Rủi ro rất cao cần xử lý trước khi phát hành hoặc có quyết định chấp nhận được phê duyệt; quy trình của tổ chức có thể quy định ngưỡng khác. **Tác động không tự biến mất chỉ vì thêm một lớp phòng vệ**: sau khi kiểm soát, thường phải đánh giá lại khả năng khai thác và phạm vi ảnh hưởng thực tế.

### 5.1. Risk register minh họa

Các điểm dưới đây chỉ là **giả định phục vụ học tập**, không phải kết quả quét một tài khoản Alibaba Cloud thực tế:

| ID | Luồng / STRIDE | Kịch bản và hậu quả | L × I | Ưu tiên | Biện pháp và bằng chứng chấp nhận |
| --- | --- | --- | --- | --- | --- |
| T01 | F1/F3 · S/I | Người dùng tenant A đọc đơn hàng tenant B qua IDOR | 4 × 5 = **20** | Rất cao | API lọc theo danh tính tenant; integration test chéo tenant đều bị từ chối |
| T02 | F6 · E/I | Pod bị chiếm sử dụng credentials của node để đọc nhiều bucket | 4 × 5 = **20** | Rất cao | RRSA và RAM policy chỉ cho phép bucket/prefix cần thiết; thử lệnh ngoài phạm vi phải bị từ chối |
| T03 | F5 · I | Bucket hóa đơn bị cấu hình public | 3 × 5 = **15** | Rất cao | Block Public Access, ACL private, quét cấu hình và thử đọc ẩn danh thất bại |
| T04 | F1/F4 · T/I | Input không được xử lý đúng dẫn đến SQL injection | 3 × 5 = **15** | Rất cao | Parameterized query/JPA, validation, bài kiểm thử injection và rà soát code |
| T05 | F9 · T/E | Token CI/CD bị lộ, kẻ tấn công phát hành image độc hại | 3 × 5 = **15** | Rất cao | Quyền deploy tối thiểu, bảo vệ branch và runner, ký/kiểm tra image; thử cấp quyền vượt phạm vi bị chặn |
| T06 | F1 · D | HTTP flood hoặc request nặng làm cạn thread và kết nối RDS | 4 × 4 = **16** | Rất cao | Rate limiting, WAF/Anti-DDoS theo nhu cầu, timeout, quota và kiểm thử tải/giới hạn |
| T07 | F2/F3 · I/E | Origin hoặc cổng nội bộ mở trực tiếp ra Internet, né lớp bảo vệ | 3 × 4 = **12** | Cao | Kiểm tra ALB, Security Group, route và endpoint; kiểm thử từ mạng ngoài |
| T08 | F8/audit · R | Không đủ log để truy vết ai đổi quyền hoặc đọc dữ liệu | 4 × 3 = **12** | Cao | ActionTrail cho sự kiện cloud cần thiết; bổ sung log nghiệp vụ; kiểm tra retention và truy vấn điều tra |
| T09 | F7/F8 · I | Mật khẩu DB hoặc token bị ghi vào log ứng dụng | 3 × 4 = **12** | Cao | KMS Secrets Manager, lọc trường nhạy cảm, test log và quyền truy cập Logstore |

Rủi ro cần thêm **người sở hữu, ngày đến hạn, trạng thái, bằng chứng, rủi ro còn lại và người chấp nhận** khi đưa vào backlog thực tế. Nếu không thể xử lý ngay, ghi biện pháp tạm thời, thời gian hiệu lực và điều kiện phải đánh giá lại; không xóa mục rủi ro chỉ vì đã tạo ticket.

### 5.2. Một ví dụ giảm rủi ro có thể kiểm chứng

Đối với **T02**, giả sử ban đầu `L=4`, `I=5` vì một Pod có thể lấy quyền rộng và truy cập nhiều tài nguyên. Sau khi tách service account bằng RRSA, giới hạn RAM policy về đúng OSS bucket/prefix, khóa đường credential thừa và kiểm thử quyền từ Pod, nhóm có thể đánh giá `L=2`, `I=3`, còn `6/25` (trung bình) **nếu bằng chứng cho thấy phạm vi dữ liệu bị ảnh hưởng thực sự giảm**. Nếu tác động tối đa vẫn là 5 thì điểm còn lại là `2 × 5 = 10` (cao). Cần ghi rõ lý do thay đổi từng giá trị để tránh đánh giá rủi ro theo cảm tính.

## 6. Ánh xạ mối đe dọa sang biện pháp Alibaba Cloud

Phòng thủ theo chiều sâu kết hợp kiểm soát **ngăn chặn, phát hiện, phản ứng và phục hồi**. Lựa chọn dịch vụ phụ thuộc vùng triển khai, edition, kiến trúc thực tế và chi phí; cần xác minh tính khả dụng và cấu hình hiện hành trước khi áp dụng.

| Bề mặt tấn công | Biện pháp tiêu biểu | Cần kiểm chứng cụ thể |
| --- | --- | --- |
| HTTP/API công khai | WAF, cấu hình HTTPS/TLS, rate limit ở gateway hoặc ứng dụng, Anti-DDoS tùy mức đe dọa | Origin không thể bị truy cập trái phép qua đường khác; rule WAF có hiệu lực; API vẫn tự xác thực/phân quyền |
| Kết nối mạng | VPC/vSwitch riêng, Security Group giới hạn port/source, Cloud Firewall khi cần kiểm soát luồng Internet/NAT/VPC | Cổng DB không mở Internet; egress theo nhu cầu; đường đi thực sự tuân theo chính sách |
| Người dùng/quản trị | RAM/CloudSSO khi phù hợp, MFA, role tách nhiệm vụ, custom policy tối thiểu | Không dùng tài khoản gốc cho vận hành hằng ngày; không có AccessKey tĩnh thừa; quyền `Action/Resource/Condition` đã rà soát |
| Pod ACK / ECS | Kubernetes RBAC, service account riêng, RRSA cho ACK, ECS instance role phù hợp, hardening và quét image | Pod chỉ lấy được quyền của chính nó; workload không chạy đặc quyền bất thường; image có quy trình kiểm soát |
| Dữ liệu OSS | ACL private, Block Public Access, bucket/RAM policy, mã hóa và URL ký giới hạn thời gian | Đọc ẩn danh thất bại; quyền chỉ tới bucket/prefix yêu cầu; cấu hình public không tái xuất hiện |
| Dữ liệu RDS | Kết nối qua VPC, whitelist/SG hạn chế, tài khoản DB ít quyền, TLS và mã hóa khi cần, backup/restore | API không được dùng tài khoản DB quản trị; không mở database ra Internet; có bài kiểm thử phục hồi |
| Bí mật và khóa | KMS/Secrets Manager, STS token ngắn hạn, quy trình rotation | Không hardcode AccessKey; không in secret trong log; role chỉ được đọc secret của ứng dụng |
| Host/container runtime | Security Center và quy trình quản lý lỗ hổng, cảnh báo runtime | Agent/cơ chế bảo vệ hoạt động trên tài nguyên cần thiết; cảnh báo có người xử lý; kiểm tra giới hạn edition |
| Audit và thay đổi cấu hình | ActionTrail, SLS, Cloud Config, cơ chế bảo vệ log/backup | Ghi được sự kiện quan trọng, giữ đủ thời gian, cảnh báo khi policy/bucket/SG thay đổi bất thường |

Một số giới hạn cần nhận thức rõ:

- **WAF** kiểm tra lưu lượng HTTP/HTTPS và hỗ trợ chặn các loại request độc hại; WAF không có đủ ngữ cảnh nghiệp vụ để quyết định khách hàng A có được xem đơn hàng B hay không.
- **Cloud Firewall** tập trung vào kiểm soát lưu lượng và phát hiện xâm nhập tại các ranh giới mạng; nó không thay thế phân quyền của ứng dụng hoặc Security Group.
- **RAM policy** áp dụng cho thao tác với tài nguyên cloud; quyền xem, sửa đơn hàng giữa các tenant phải được thực thi trong ứng dụng và/hoặc tầng dữ liệu.
- **ActionTrail** ghi hoạt động quản trị và các data event được hỗ trợ. Theo tài liệu Alibaba Cloud, management event có thể tra cứu mặc định trong 90 ngày; **data event không được thu thập mặc định** và cần cấu hình trail thích hợp. Nếu cần lưu lâu hoặc phân tích tập trung, phải thiết lập phân phối đến SLS/OSS và kiểm tra phạm vi/chi phí.
- **SLS application log** nên có request ID/trace ID, actor hoặc tenant ID đã được xử lý an toàn, kết quả authorization và sự kiện nhạy cảm; tuyệt đối tránh log mật khẩu, token nguyên văn hay dữ liệu cá nhân không cần thiết.
- **Cloud Config** giúp phát hiện cấu hình lệch chuẩn trên các tài nguyên được hỗ trợ, nhưng việc phát hiện và quy trình khắc phục phải được triển khai, phân công và kiểm tra.

## 7. Biến mô hình thành kiểm thử và vận hành

Một threat model chỉ có giá trị khi từng biện pháp quan trọng có **tiêu chí chấp nhận** và **bằng chứng**. Có thể nối trực tiếp ID rủi ro với test case, cấu hình IaC, quy tắc cảnh báo và người chịu trách nhiệm:

| Rủi ro | Kiểm thử/kiểm chứng | Bằng chứng nên lưu |
| --- | --- | --- |
| T01 — đọc chéo tenant | Dùng token tenant A truy cập `orderId` của tenant B; kỳ vọng bị từ chối, kể cả endpoint tải hóa đơn và cập nhật | Kết quả integration/API test, mã commit và endpoint đã kiểm tra |
| T02 — Pod quá quyền | Từ Pod test đúng service account, thử đọc prefix OSS được phép và một prefix không được phép | Kết quả `AccessDenied`, RAM policy, cấu hình RRSA/Kubernetes service account |
| T03 — OSS public | Kiểm tra ACL, bucket policy và Block Public Access; gọi URL object không có quyền | Kết quả không thể đọc ẩn danh, bằng chứng cấu hình và rule kiểm tra drift |
| T05 — pipeline | Tài khoản CI thử thay policy hoặc triển khai vào môi trường khác ngoài phạm vi được duyệt | Bằng chứng bị từ chối và rule bảo vệ release |
| T06 — quá tải | Chạy kiểm thử tải được phép với quota, timeout và lượng kết nối DB giới hạn | p95/p99 latency, lỗi, connection pool, điểm bão hòa, quy trình rollback |
| T08 — thiếu audit | Dùng tài khoản thử nghiệm thay đổi Security Group có kiểm soát, tra cứu event tương ứng | Event ActionTrail, cảnh báo tới người trực, thời gian phát hiện |

Với kiểm thử tấn công hoặc kiểm thử tải, sử dụng **môi trường và phạm vi đã được cho phép**, tránh tạo lưu lượng gây ảnh hưởng hệ thống production. Mục tiêu của bài học là chứng minh kiểm soát vận hành đúng, không phải thực hiện khai thác trên tài nguyên không thuộc quyền quản lý.

### 7.1. Gợi ý tiêu chí phát hành

Một bản phát hành có thay đổi API, IAM hoặc luồng dữ liệu nhạy cảm nên đáp ứng tối thiểu:

1. DFD và các ranh giới liên quan đã cập nhật; các luồng mới có chủ sở hữu.
2. Mối đe dọa mức rất cao đã được xử lý hoặc có quyết định chấp nhận rủi ro hợp lệ, có thời hạn.
3. Có kiểm thử xác thực, phân quyền tài nguyên/tenant, quyền cloud của workload và cấu hình dữ liệu.
4. Có log, cảnh báo, runbook và cách kiểm tra khôi phục cho những kịch bản tác động lớn.
5. Thay đổi IAM, Security Group, bucket policy hoặc endpoint được rà soát như thay đổi bảo mật, có bằng chứng review.

### 7.2. Khi nào phải cập nhật threat model?

Không cần vẽ lại toàn bộ vào mọi commit. Cần đánh giá lại phần chịu ảnh hưởng khi thêm public API, tích hợp webhook hoặc nhà cung cấp mới, thay đổi IAM role/RRSA, chuyển ECS sang ACK, đưa dữ liệu mới vào OSS/RDS, mở kết nối liên VPC, sửa pipeline CI/CD hoặc sau một sự cố đáng kể. Một phiên rà soát nhỏ theo thay đổi kiến trúc thường hiệu quả hơn tài liệu lớn ít được cập nhật.

## 8. Thực hành: Threat modeling một API tải hóa đơn

**Bối cảnh:** `GET /api/invoices/{invoiceId}/download` xác thực khách hàng, tìm hóa đơn trong RDS, rồi cho tải file PDF lưu ở OSS. API đang chạy trong ACK; nhóm dự kiến trả về URL ký tạm thời.

Thực hiện theo thứ tự:

1. **Xác định phạm vi và tài sản:** tên người dùng, tenant, ID hóa đơn, object key, token, URL ký, PDF, audit log và quyền gọi OSS.
2. **Vẽ DFD tối thiểu:** `Browser → WAF/ALB → API → RDS`, `API → OSS`, `API → RAM/STS`; đánh dấu ranh giới Internet, workload, dữ liệu và identity.
3. **Lập ít nhất sáu threat scenario theo STRIDE:** giả mạo phiên, thay `invoiceId`, đoán object key, rò URL qua log, lạm dụng STS credential, tạo request tải hàng loạt; bổ sung nguy cơ sửa file hoặc mất audit nếu liên quan.
4. **Chấm điểm:** nêu giả định về khả năng đoán ID, cơ chế xác thực, quyền role và tác động lộ hóa đơn; xếp hạng ba vấn đề cần xử lý trước.
5. **Thiết kế kiểm soát:** kiểm tra quyền sở hữu hóa đơn trong RDS bằng danh tính đã xác thực; ký URL sau khi phân quyền; TTL ngắn; bucket private/Block Public Access; role chỉ đọc đúng prefix; hạn chế ghi URL có token vào log.
6. **Kiểm chứng:** với tài khoản A yêu cầu hóa đơn của B phải thất bại; truy cập object trực tiếp không ký phải thất bại; Pod không được đọc prefix ngoài phạm vi; URL hết hạn không dùng lại được; log không chứa URL ký hay secret nguyên văn.

**Sản phẩm bàn giao** là một DFD có tên luồng, một risk register có ID/điểm/owner, một bảng ánh xạ kiểm soát sang kiểm thử, và danh sách rủi ro còn lại. Có thể bổ sung các dòng mẫu như sau:

```text
ID: INV-01
Tài sản: PDF hóa đơn của tenant B trên OSS
Ranh giới: Người dùng A -> API -> RDS/OSS
STRIDE: Information Disclosure / Elevation of Privilege
Kịch bản: API kiểm tra đăng nhập nhưng bỏ qua quyền sở hữu invoiceId
L=4, I=5, Điểm=20 (rất cao, giả định)
Kiểm soát: DB query ràng buộc tenant, OSS private, STS role tối thiểu
Bằng chứng: integration test A không tải được hóa đơn B; OSS ẩn danh bị từ chối
Owner: Backend + Cloud Security
Rủi ro còn lại: Đánh giá lại sau kiểm thử và kiểm tra cấu hình thực tế
```

**Câu hỏi tự kiểm tra:** Nếu API đã kiểm tra `tenantId` trước khi ký URL nhưng URL ký có thời hạn 24 giờ và bị ghi trong access log, còn đường lộ dữ liệu nào? Điều gì xảy ra khi một Pod bị chiếm dù IAM của người dùng cuối rất chặt? Vì sao `ActionTrail` và log ứng dụng phải được thiết kế song song? Câu trả lời cần chỉ ra **tài sản, đường tấn công, ranh giới, biện pháp và bằng chứng**, thay vì chỉ liệt kê tên sản phẩm.

## 9. Những sai lầm thường gặp

- **Chỉ vẽ topology mạng:** thiếu luồng quyền, token, secret, tenant, CI/CD và data plane; nên bổ sung danh tính và dữ liệu cho từng mũi tên.
- **Xem dịch vụ bảo mật là câu trả lời mặc định:** WAF, Cloud Firewall hoặc Security Center không thay thế kiểm soát nghiệp vụ, cấu hình IAM và kiểm thử ứng dụng.
- **Chỉ xét attacker từ Internet:** bỏ qua insider, credential bị lộ, pipeline bị xâm nhập, Pod bị chiếm và tích hợp bên thứ ba.
- **Ghi “dùng encryption” mà không nói ai có quyền giải mã:** cần mô tả quyền KMS, quyền đọc dữ liệu, rotation và luồng phục hồi.
- **Chấm rủi ro nhưng không có owner hoặc bằng chứng:** không thể xác nhận rủi ro giảm hay theo dõi lại khi cấu hình thay đổi.
- **Cho rằng audit mặc định là đủ:** phải kiểm tra loại event, phạm vi dịch vụ, thời hạn lưu và khả năng truy vết hành động nghiệp vụ.

## 10. Tài liệu tham khảo chính thức

Các tài liệu sau giúp tra cứu hành vi thực tế của dịch vụ trước khi triển khai; tính năng, edition và phạm vi hỗ trợ có thể thay đổi theo thời gian:

1. [Alibaba Cloud RAM — Best practices for identity and access control](https://www.alibabacloud.com/help/en/ram/product-overview/best-practices-for-identity-and-access-control).
2. [ACK — Use RRSA for pod-level access control](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/use-rrsa-to-authorize-pods-to-access-different-cloud-services).
3. [Alibaba Cloud WAF — What is WAF?](https://www.alibabacloud.com/help/en/waf/web-application-firewall-3-0/product-overview/what-is-waf).
4. [Alibaba Cloud Cloud Firewall — Product overview](https://www.alibabacloud.com/help/en/cloud-firewall/cloudfirewall/product-overview/what-is-cloud-firewall).
5. [Alibaba Cloud OSS — Block Public Access](https://www.alibabacloud.com/help/en/oss/user-guide/block-public-access).
6. [Alibaba Cloud KMS — Secret management](https://www.alibabacloud.com/help/en/kms/key-management-service/user-guide/secret-management-overview).
7. [Alibaba Cloud ActionTrail — What is ActionTrail?](https://www.alibabacloud.com/help/en/actiontrail/product-overview/what-is-actiontrail).
8. [Alibaba Cloud Security Center — What is Security Center?](https://www.alibabacloud.com/help/en/security-center/what-is-security-center).
9. [Alibaba Cloud Cloud Config — Compliance packages overview](https://www.alibabacloud.com/help/en/cloud-config/latest/compliance-packages-overview).

Kết quả mong đợi của threat modeling là một **chuỗi có thể truy nguyên: tài sản → luồng/ràng buộc tin cậy → mối đe dọa → mức rủi ro → biện pháp → bằng chứng kiểm chứng → người sở hữu**. Khi chuỗi đó được duy trì cùng thay đổi kiến trúc, nhóm có thể ra quyết định bảo mật có căn cứ trong toàn bộ vòng đời ứng dụng Alibaba Cloud.
