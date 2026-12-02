# Phân loại dữ liệu và lựa chọn vị trí lưu trữ

> **Chương:** Bảo vệ dữ liệu và bí mật  
> **Module:** CLOUD_PROVIDERS_ALIBABA  
> **Bối cảnh:** Xây dựng, triển khai và vận hành ứng dụng trên Alibaba Cloud, từ tài khoản/RAM, VPC, ECS, OSS và cơ sở dữ liệu đến container, serverless, giám sát, bảo mật và kiểm soát chi phí.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Xác định **tài sản dữ liệu** và gắn **mức độ nhạy cảm** dựa trên tác động nếu bị truy cập, thay đổi, mất hoặc tiết lộ.
2. Phân biệt ba quyết định: **dữ liệu thuộc loại gì**, **lưu trên dịch vụ nào** và **lưu trong region/AZ nào**.
3. Chọn OSS, ApsaraDB RDS/PolarDB, NAS, Tablestore, đĩa ECS và dịch vụ chuyên biệt đúng kiểu truy cập, tính nhất quán và vòng đời dữ liệu.
4. Đánh giá vị trí lưu theo **yêu cầu pháp lý, nơi người dùng, mạng ứng dụng, khả năng khôi phục, giới hạn tính năng, chi phí và nguy cơ truyền dữ liệu xuyên biên giới**.
5. Thiết kế các lớp bảo vệ bằng **RAM, VPC, mã hóa, KMS, backup, logging, retention và xóa dữ liệu** tương ứng mức độ nhạy cảm.
6. Thực hành phân loại một hệ thống cửa hàng trực tuyến, lập **data inventory/data flow** và giải thích quyết định lưu trữ trước khi tạo tài nguyên.

**Tình huống xuyên suốt:** Ứng dụng bán hàng chạy Spring Boot trên ECS/ACK, dùng ALB, ApsaraDB RDS cho đơn hàng, OSS cho ảnh và tệp đính kèm, Simple Log Service (SLS) cho log, KMS để quản lý khóa. Phần lớn người mua ở Việt Nam, nhưng không thể suy ra mọi dữ liệu đều được phép đặt trong bất kỳ region nào chỉ dựa vào vị trí khách hàng. Người thiết kế phải biết dữ liệu nào đang lưu ở đâu, ai được đọc và chuyện gì xảy ra khi sao lưu hoặc chuyển vùng.

## 2. Ba quyết định phải tách bạch

**Phân loại dữ liệu (classification)** trả lời: dữ liệu quan trọng đến mức nào, ai được phép sử dụng và cần kiểm soát gì?

**Chọn phương tiện lưu trữ (storage service/type)** trả lời: dữ liệu là quan hệ, object, file chia sẻ, cache hay log; ứng dụng cần latency, truy vấn, giao dịch, dung lượng và thời gian khôi phục như thế nào?

**Chọn vị trí địa lý và vùng khả dụng (region/AZ)** trả lời: dữ liệu đặt tại khu vực nào, có thể được sao chép đi đâu, ứng dụng và người dùng kết nối từ đâu, và điều kiện pháp lý nào giới hạn việc truyền/lưu?

Không nên dùng một câu như “dữ liệu nhạy cảm nên lưu trên OSS Archive tại Singapore” làm kết luận hoàn chỉnh. **Nhạy cảm** liên quan quyền truy cập và kiểm soát; **Archive** liên quan tần suất/độ trễ đọc; **Singapore** là quyết định về vị trí và phạm vi pháp lý.

~~~mermaid
flowchart TD
    A["Xác định dữ liệu và owner"] --> B["Phân loại: nhạy cảm, tính toàn vẹn, khả dụng"]
    B --> C["Xác định yêu cầu: giao dịch, đọc/ghi, RPO/RTO, retention"]
    C --> D["Chọn kiểu lưu trữ: RDS / OSS / NAS / Tablestore / ..."]
    D --> E["Chọn region, AZ và đường mạng"]
    E --> F["Thiết kế IAM, encryption, backup, log và xóa"]
    F --> G["Kiểm chứng & lập hồ sơ"]
    G --> H["Rà soát định kỳ khi dữ liệu hoặc sản phẩm thay đổi"]
~~~

Một sản phẩm có thể có nhiều loại dữ liệu với **quyền và vòng đời khác nhau**; không nhất thiết phải đặt mọi thứ cùng bucket hay cùng lớp lưu trữ.

## 3. Lập danh mục dữ liệu trước khi triển khai

**Data inventory** là bảng kiểm kê tối thiểu để tránh quên bản sao và điểm rò rỉ. Với mỗi tập dữ liệu, nên biết:

| Thuộc tính | Nội dung cần ghi |
| --- | --- |
| **Asset / dataset ID** | Tên ổn định như orders-db, customer-uploads hoặc prod-app-logs |
| **Business owner** | Nhóm quyết định mục đích xử lý và quyền truy cập |
| **Technical custodian** | Nhóm vận hành nền tảng, database, storage hoặc ứng dụng |
| **Purpose & legal basis** | Mục đích dùng và cơ sở xử lý theo yêu cầu pháp lý áp dụng |
| **Data subjects / source** | Khách hàng, nhân viên, đối tác; dữ liệu tự nhập hay nhập từ nơi khác |
| **Fields / format** | Tên trường, JSON, SQL, PDF, ảnh, log hoặc dữ liệu sự kiện |
| **Sensitivity** | Public, Internal, Confidential, Restricted theo chính sách nội bộ |
| **Read/write pattern** | QPS, độ lớn object, giao dịch, truy cập thời gian thực hay hiếm khi đọc |
| **Primary location** | Alibaba Cloud account, region, service, bucket/instance/table |
| **Derived copies** | Snapshot, backup, replica, export, pipeline ETL, log, cache |
| **Retention & deletion** | Thời gian giữ, luật giữ bắt buộc, chủ thể có quyền yêu cầu xóa |
| **Recovery** | Mức mất dữ liệu chấp nhận (RPO) và thời gian phục hồi (RTO) |
| **Access & encryption** | Principal được phép, phương thức mã hóa, khóa và người quản lý |
| **Cross-border flows** | Vị trí nguồn/đích, lý do, phê duyệt và phạm vi dữ liệu chuyển |

**Phạm vi kiểm kê phải bao gồm dữ liệu phụ.** Ảnh chụp màn hình lỗi, bản xuất CSV gửi hỗ trợ khách hàng, SQL slow query, log chứa email, bản sao kiểm thử, file đính kèm ticket, bảng phân tích và backup có thể mang thông tin nhạy cảm như hệ thống nguồn.

## 4. Xây dựng thang phân loại dữ liệu

Không có một thang bốn mức áp dụng mặc định cho mọi doanh nghiệp. Bảng sau là **mô hình đào tạo do tổ chức tự định nghĩa**; nếu có khung luật, hợp đồng hoặc chuẩn nội bộ khác thì ánh xạ lại theo yêu cầu đó.

| Mức đề xuất | Ví dụ của cửa hàng | Tác động nếu lộ/đổi/mất | Kiểm soát điển hình |
| --- | --- | --- | --- |
| **Public (Công khai)** | Mô tả sản phẩm, ảnh marketing đã duyệt, chính sách bán hàng công bố | Thấp về bảo mật; vẫn cần chống sửa nội dung | Quy trình duyệt phát hành, CDN/cache, kiểm soát ghi, backup hợp lý |
| **Internal (Nội bộ)** | Hướng dẫn vận hành, báo cáo hệ thống đã loại dữ liệu khách, thống kê tổng hợp | Ảnh hưởng vận hành hoặc hoạt động nội bộ | Chỉ nhân viên được cấp quyền, log truy cập, chia môi trường |
| **Confidential (Mật)** | Email/số điện thoại khách, địa chỉ giao hàng, hợp đồng, báo cáo doanh thu chi tiết | Ảnh hưởng quyền riêng tư, tài chính, pháp lý | Quyền tối thiểu, mã hóa, mạng riêng, retention, kiểm toán, che dữ liệu |
| **Restricted (Hạn chế đặc biệt)** | Khóa API, private key, token dài hạn, dữ liệu xác thực, bí mật thanh toán hoặc dữ liệu đặc biệt nhạy cảm | Có thể dẫn đến chiếm quyền, gian lận hoặc hậu quả nghiêm trọng | Secret manager/KMS, vai trò riêng, hạn chế xuất, xoay vòng, log/audit, phê duyệt tiếp cận |

**Hai điểm dễ nhầm:**

- **Public không có nghĩa ai cũng được sửa.** Quyền đọc ảnh sản phẩm có thể công khai, nhưng quyền ghi bucket phải hạn chế.
- **“Dữ liệu không có tên người” chưa chắc vô danh.** Device ID, địa chỉ IP, thông tin vị trí, tổ hợp trường hoặc embedding có thể cho phép liên kết trở lại chủ thể. Cần đánh giá bối cảnh và khả năng tái nhận dạng.

### 4.1. Phân loại theo cả tính bảo mật, toàn vẹn và khả dụng

Đối với mỗi dataset, đánh giá ba chiều:

| Chiều | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Confidentiality** | Nếu người không được phép đọc, hậu quả gì? | Rò rỉ địa chỉ khách hoặc token thanh toán |
| **Integrity** | Nếu bị sửa lén, hậu quả gì? | Sai giá hoặc sai trạng thái đơn hàng |
| **Availability** | Nếu mất truy cập vài giờ, hậu quả gì? | Không thể checkout, không xem được chứng từ |

Ví dụ **catalogue sản phẩm** có thể Public về bảo mật nhưng **cao về toàn vẹn và khả dụng**. **Secret của đối tác thanh toán** có mức bảo mật rất cao dù kích thước chỉ vài byte. **Bản ghi đơn hàng** có thể vừa Confidential, vừa đòi hỏi tính toàn vẹn cao do liên quan sổ sách.

### 4.2. Nguyên tắc kế thừa mức nhạy cảm

- **Bản sao/backup/snapshot** kế thừa ít nhất mức độ nhạy cảm của dữ liệu nguồn cho đến khi có đánh giá khác.
- **Bảng JOIN** hoặc bản xuất CSV nhiều nguồn thường có mức độ bằng **mức cao nhất** của các nguồn, trừ khi có kiểm chứng giảm nhạy cảm.
- **Masking** như hiển thị 4 số cuối không tự biến toàn bộ dataset thành Public; phải xem những trường khác còn nhận diện được không.
- **Dữ liệu suy diễn** (score khách hàng, vector embedding, log hành vi) phải được xem xét lại, không tự coi an toàn chỉ vì khác cấu trúc bảng gốc.
- Khi nghi ngờ, đánh dấu tạm mức cao hơn và yêu cầu **data owner** phân loại lại, tránh mặc định dữ liệu là Public.

## 5. Ví dụ phân loại dữ liệu cửa hàng

| Dataset | Trường hoặc ví dụ | Mức gợi ý | Dịch vụ lưu trữ gợi ý |
| --- | --- | --- | --- |
| Catalogue đã duyệt | SKU, tên sản phẩm, ảnh public | Public | RDS/PolarDB cho metadata; OSS Standard cho ảnh |
| Nội dung CMS chưa công bố | Banner sắp ra mắt, lịch khuyến mãi | Internal/Confidential tùy bối cảnh | RDS hoặc OSS private |
| Hồ sơ khách hàng | Họ tên, số điện thoại, địa chỉ | Confidential | RDS trong VPC, backup mã hóa |
| Đơn hàng và lịch sử giao dịch | Mã đơn, tổng tiền, địa chỉ giao | Confidential, integrity cao | RDS/PolarDB có giao dịch, HA và PITR nếu hỗ trợ |
| Token/secret đối tác thanh toán | Client secret, credential ký giao dịch | Restricted | KMS Secrets Manager/Secret Manager phù hợp, không lưu plaintext trong Git hoặc DB |
| Ảnh giấy tờ do khách tải lên | Hình ảnh chứa thông tin nhận dạng | Restricted hoặc Confidential theo chính sách | OSS private, mã hóa, URL truy cập ngắn hạn |
| Nhật ký truy cập | IP, session ID, đường dẫn và mã lỗi | Internal/Confidential tùy nội dung | SLS có retention và masking |
| Backup DB | Bản sao của dữ liệu đơn hàng/khách | Ít nhất Confidential | Cơ chế backup RDS, kho backup được kiểm soát |
| Báo cáo chỉ tiêu đã tổng hợp | Tổng doanh thu theo ngày, không nhận dạng cá nhân | Internal (sau đánh giá) | Analytics store/SLS/OSS tùy hình thức |
| Dữ liệu học máy | Lịch sử duyệt và embedding | Confidential khi có khả năng liên hệ người dùng | Kho dữ liệu/OSS private theo mục đích và quyền |

**Thông tin thẻ thanh toán:** ưu tiên **payment service provider** phù hợp để tokenization và giảm phạm vi dữ liệu nhạy cảm phải tự xử lý. Không tự lưu CVV hoặc thông tin thẻ ngoài phạm vi cho phép. Quy định chuyên ngành có thể yêu cầu kiểm soát riêng ngoài thang bốn mức này.

## 6. Chọn dịch vụ lưu trữ theo cách dùng dữ liệu

Việc chọn loại lưu trữ là quyết định **kiến trúc ứng dụng**, sau khi xác định đặc tính dữ liệu. Alibaba Cloud cung cấp nhiều sản phẩm với hành vi khác nhau:

| Kiểu nhu cầu | Lựa chọn thường xét | Lý do | Lưu ý an toàn |
| --- | --- | --- | --- |
| Bảng quan hệ và giao dịch ACID | **ApsaraDB RDS, PolarDB** | SQL, index, transaction, ràng buộc và tính nhất quán | VPC, tài khoản DB tối thiểu, mã hóa và backup |
| Object/ảnh/video/PDF/bản xuất | **Object Storage Service (OSS)** | Truy cập qua object key/API, lưu trữ dung lượng lớn, nhiều storage class | Bucket private, Block Public Access, mã hóa, lifecycle |
| File dùng chung nhiều máy | **File Storage NAS** | Giao diện file/NFS/SMB tùy dịch vụ, hỗ trợ mount | VPC và chính sách mount/ACL, bảo vệ dữ liệu trên file |
| Block storage cho OS/app | **Elastic Block Storage / cloud disk** | Cấp đĩa cho ECS hoặc volume cho workload hỗ trợ | Snapshot, encryption, access OS và lifecycle disk |
| Dữ liệu key-value hoặc hàng rộng | **Tablestore** | Truy vấn khóa/phạm vi hoặc mô hình NoSQL phù hợp | Đọc hỗ trợ truy vấn/thông lượng từng sản phẩm |
| Cache/session tạm | **Tair/Redis** | Truy cập độ trễ thấp, TTL | Không mặc định coi cache là nguồn dữ liệu bền vững |
| Logs và sự kiện | **Simple Log Service (SLS)** | Thu thập, truy vấn, lập chỉ mục, retention | Chặn secret/PII, phân quyền query và export |
| Analytical/ETL | **MaxCompute, Hologres, AnalyticDB hoặc OSS data lake** | Truy vấn phân tích, dữ liệu lớn | Phân vùng dataset, kiểm soát export, data lineage |
| Credential hoặc khóa | **KMS và Secrets Manager** | Quản lý khóa, bí mật và phân quyền/rotation | Phân quyền sử dụng key, tránh ghi secret vào log |

Bảng là **hướng lựa chọn ban đầu**, không phải cam kết mọi tính năng khả dụng tại tất cả region. Cần kiểm tra phiên bản, tính sẵn có, SLA và phí của đúng sản phẩm trước khi quyết định.

### 6.1. Khi nào không nên dùng một loại lưu trữ?

- **OSS không thay thế trực tiếp RDS** nếu hệ thống cần transaction đa bản ghi, JOIN hay cập nhật đồng thời với ràng buộc mạnh.
- **Đĩa ECS** không tự có đủ cơ chế quản trị backup/HA như một managed database. Tệp quan trọng ở local filesystem có thể bị mất khi thay/huỷ instance nếu chưa có chiến lược tách volume và sao lưu.
- **Cache Redis/Tair** không phải vị trí duy nhất cho đơn hàng hay khóa bí mật cần lưu bền vững, trừ khi có thiết kế nhất quán, độ bền và lưu trữ phù hợp đã được kiểm chứng.
- **Kho Archive/Deep Cold Archive** không phù hợp cho ảnh trang sản phẩm cần đọc tức thì hoặc log phục vụ ứng cứu sự cố trong vài phút.

## 7. Lựa chọn region: nơi dữ liệu được đặt về mặt địa lý

**Region** là phạm vi triển khai địa lý của tài nguyên. **Zone (AZ)** là vùng khả dụng độc lập trong một region. Chọn đúng region quan trọng với bảo mật, chi phí, hiệu năng và tuân thủ.

### 7.1. Các câu hỏi cần trả lời trước khi chọn region

1. **Pháp lý và hợp đồng:** Những loại dữ liệu nào có hạn chế lưu trữ, sao chép, truy cập hoặc chuyển ra ngoài quốc gia/lãnh thổ? Có cần tư vấn pháp chế hoặc DPO?
2. **Vị trí ứng dụng:** ECS/ACK và DB dùng kết nối riêng có ở cùng region không? Băng thông, RTT và chi phí liên vùng ra sao?
3. **Vị trí người dùng:** Khách hàng truy cập từ đâu? Có dùng CDN/ESA để phục vụ nội dung tĩnh gần người dùng được không?
4. **Tính sẵn có của dịch vụ:** Region có loại ECS, phiên bản RDS, OSS redundancy, KMS/HSM và dịch vụ audit cần dùng không?
5. **Độ bền và hồi phục:** Yêu cầu chịu lỗi một AZ hay cả region? RPO/RTO thực tế là bao nhiêu?
6. **Luồng dữ liệu phụ:** Backup, log, monitoring, cross-region replication, hỗ trợ kỹ thuật, dịch vụ AI hoặc SaaS có đưa dữ liệu sang vùng khác không?
7. **Chi phí:** Giá lưu trữ/IOPS, truy xuất và egress/cross-region khác nhau thế nào?

**Không được suy diễn yêu cầu cư trú dữ liệu từ quốc gia của người dùng.** Một tập dữ liệu của khách Việt Nam có thể chịu nhiều quy định tùy ngành, chủ thể, mục đích xử lý và loại dữ liệu. Trước khi dùng region bên ngoài Việt Nam hoặc đưa dữ liệu xuyên biên giới, cần xác định nghĩa vụ pháp lý cụ thể và điều kiện hợp đồng với tư vấn có thẩm quyền; không coi lựa chọn region của nhà cung cấp là bằng chứng tự động tuân thủ pháp luật.

### 7.2. Ví dụ quyết định region có điều kiện

Một shop chủ yếu phục vụ khách Việt Nam có thể đánh giá **Singapore** như một phương án gần khu vực cho hệ thống web, nhưng phải xác minh **yêu cầu pháp lý/cross-border**, khả năng dịch vụ, chi phí và độ trễ đo được. Nếu một dataset có yêu cầu lưu ở vị trí khác, có thể cần **phân tách pipeline hoặc chọn nền tảng/địa điểm khác** thay vì để dịch vụ tự do sao chép.

Với dữ liệu giao dịch, thường đặt **ứng dụng và DB chính trong cùng region** để tránh latency/chi phí truyền giữa vùng và đơn giản hóa mạng nội bộ. CDN giúp đưa bản sao nội dung **được phép công khai** gần khách, nhưng **không làm thay đổi nơi lưu DB gốc**. Edge cache cũng là bản sao dữ liệu cần kiểm soát vòng đời và phân bố địa lý.

### 7.3. Region là lựa chọn khó đổi

Theo tài liệu OSS cập nhật 2026, **region của bucket không thể đổi sau khi tạo**. Muốn thay region phải tạo bucket ở đích, di chuyển hoặc sao chép đối tượng rồi thay ứng dụng/cấu hình truy cập. RDS cũng có **region cố định khi tạo instance**; có thể có tùy chọn dịch chuyển AZ trong cùng region tùy sản phẩm.

Do đó, quyết định region nên là một **kiến trúc có ghi nhận và phê duyệt**, không chỉ là lựa chọn mặc định đầu tiên trong console.

## 8. Chọn AZ, dự phòng và khả năng khôi phục

Vị trí địa lý gắn chặt với **khả năng chịu lỗi**. Cần phân biệt:

- **High availability (HA):** hệ thống tiếp tục phục vụ hoặc nhanh chóng failover khi một node/AZ hỏng.
- **Durability:** xác suất dữ liệu được giữ nguyên vẹn trong thời gian dài.
- **Backup:** một bản sao có thể dùng khôi phục phiên bản cũ/hệ thống sau sự cố.
- **Disaster recovery (DR):** quy trình khôi phục khi có hỏng hóc diện rộng, có mục tiêu RPO/RTO và diễn tập.

**HA không thay thế backup.** Nếu xóa nhầm bản ghi hoặc ransomware mã hóa dữ liệu nguồn, một cơ chế replica đồng bộ cũng có thể sao chép trạng thái xấu đó. **Backup cũng không tự tạo HA:** khôi phục từ backup mất thời gian.

### 8.1. OSS: LRS, ZRS và sao chép liên vùng

- **LRS (Locally Redundant Storage):** sao lưu nhiều bản trong một AZ/đơn vị lưu trữ địa phương theo mô hình sản phẩm; không nên coi là chống lỗi cả AZ.
- **ZRS (Zone-Redundant Storage):** bản sao được phân tán giữa các AZ trong cùng region khi region/storage class hỗ trợ; có thể nâng khả dụng trước lỗi một AZ.
- **SRR (Same-Region Replication):** chủ động sao chép sang một bucket khác trong cùng region.
- **CRR (Cross-Region Replication):** chủ động sao chép sang bucket ở region khác; **bất đồng bộ**, có độ trễ và có thể phát sinh phí/cross-border transfer.

**Cẩn trọng với xóa và phiên bản:** khi cấu hình CRR/SRR, chọn có sao chép **delete marker** hoặc xóa phiên bản hay không. Nếu mục tiêu là chống xóa nhầm, việc sao chép mọi thao tác DELETE có thể phá mục đích bản sao dự phòng. Xem xét **versioning, retention/immutability** theo sản phẩm trước khi cấu hình.

**CRR không tự động bật**, và việc bật CRR có thể trái với chính sách vị trí dữ liệu dù giúp chịu lỗi region. Quyết định replication phải được owner dữ liệu, bảo mật và pháp chế chấp thuận khi cần.

### 8.2. RDS: HA và backup theo RPO/RTO

Đối với database:

1. Chọn phiên bản/edition hỗ trợ HA hoặc multi-zone nếu yêu cầu.
2. Bật/tùy chỉnh backup, điểm khôi phục theo thời gian (PITR) nếu engine và gói hỗ trợ.
3. Xác minh backup nằm ở đâu, giữ bao lâu và có bản sao/chiến lược vùng khác hay không.
4. Định kỳ **thử restore vào môi trường tách biệt**, kiểm tra dữ liệu và quyền truy cập sau khôi phục.
5. Nếu dùng read replica, nhận biết độ trễ sao chép và rằng read replica không phải backup lịch sử.

| Mục tiêu ví dụ | Giải pháp cần đánh giá |
| --- | --- |
| Tránh gián đoạn khi một node/AZ lỗi | Managed DB HA/multi-zone |
| Khôi phục đơn hàng bị xóa nhầm | Backup + PITR theo khả năng DB |
| Chịu sự cố cả region | DR liên vùng, replication/backup phù hợp, runbook failover |
| Ngăn xóa độc hại | Isolated backups, quyền tối thiểu, bảo vệ version/retention |

**RPO =** lượng dữ liệu tối đa chấp nhận mất, tính theo thời gian. **RTO =** thời gian tối đa chấp nhận đến khi phục vụ trở lại. Một yêu cầu RPO 5 phút và RTO 30 phút khác hoàn toàn với “backup mỗi đêm”; cần tính khả năng kỹ thuật và chi phí trước khi cam kết.

## 9. OSS storage class khác với region và phân loại nhạy cảm

Alibaba Cloud OSS có năm **storage class** chính. Theo tài liệu tháng 09/2026:

| Lớp OSS | Hành vi truy cập | Giữ tối thiểu tính phí | Tình huống hợp lý |
| --- | --- | --- | --- |
| **Standard** | Đọc theo thời gian thực, truy cập thường xuyên | Không có thời hạn tối thiểu | Ảnh đang phục vụ, object nghiệp vụ nóng |
| **Infrequent Access (IA)** | Đọc theo thời gian thực, có phí retrieval | 30 ngày | File ít đọc, bản sao kiểm tra định kỳ |
| **Archive** | Có lựa chọn đọc trực tiếp hoặc restore tùy chế độ/khả năng | 60 ngày | Bản lưu ít sử dụng, truy xuất không thường xuyên |
| **Cold Archive** | Cần restore trước khi đọc, có thể mất hàng giờ | 180 ngày | Lưu trữ lạnh, chấp nhận trì hoãn |
| **Deep Cold Archive** | Cần restore lâu, khoảng nhiều giờ đến hàng ngày | 180 ngày | Dữ liệu lưu lâu, rất ít khi truy xuất |

**Lưu ý về phí:** các lớp lạnh có thể có **phí truy xuất, số request, mức dung lượng tối thiểu, phí xóa/chuyển sớm**. Deep Cold Archive không phù hợp cho tập dữ liệu phải truy cập ngay để xử lý sự cố.

**Không có quan hệ “Restricted = Deep Cold Archive”.** Một credential đang dùng có thể thuộc mức Restricted và phải đọc nhanh, nhưng vẫn phải nằm trong dịch vụ quản lý secret được thiết kế cho credential. Một file public hiếm khi đọc có thể phù hợp với Archive tùy nhu cầu.

**Lifecycle rule** có thể chuyển object sang lớp ít truy cập theo độ tuổi hoặc chính sách được hỗ trợ, nhưng cần tính cả lịch **retention và xóa thực sự**. Đổi lớp lưu trữ không đồng nghĩa xóa dữ liệu hết hạn.

## 10. Biện pháp bảo vệ tương ứng từng mức dữ liệu

| Kiểm soát | Public | Internal | Confidential | Restricted |
| --- | --- | --- | --- | --- |
| **Truy cập** | Đọc công khai có chủ đích; ghi có quản lý | Chỉ nhóm nội bộ | Theo vai trò và nhiệm vụ | Cấp hẹp, đánh giá từng principal |
| **Mạng** | CDN/endpoint phù hợp | Tài nguyên private khi có thể | Private VPC và endpoint được phép | Tách mạng/tài khoản khi phù hợp |
| **Mã hóa at rest** | Theo tiêu chuẩn tổ chức | Bật mặc định nơi hỗ trợ | Bắt buộc theo chính sách | Bắt buộc; quản lý khóa chặt |
| **Mã hóa in transit** | HTTPS/TLS | TLS | TLS | TLS và các ràng buộc cao hơn nếu yêu cầu |
| **Log truy cập** | Log thay đổi và download quan trọng | Audit truy cập | Audit đọc/ghi/xuất | Audit chi tiết và cảnh báo bất thường |
| **Sao lưu** | Theo RTO/RPO | Theo RTO/RPO | Mã hóa, kiểm thử restore | Bảo vệ tách biệt, quyền khôi phục hạn chế |
| **Export** | Theo license/quy trình | Chỉ người được phép | Duyệt/che dữ liệu khi cần | Kiểm soát đặc biệt, hạn chế nhân bản |
| **Retention** | Theo nhu cầu sản phẩm | Theo quy định nội bộ | Theo mục đích/pháp lý | Tối thiểu cần thiết, quy trình hủy an toàn |

Bảng trên là **chuẩn thực hành đề xuất**, không đại diện một tiêu chuẩn chứng nhận hay chính sách Alibaba Cloud mặc định.

### 10.1. RAM và quyền tối thiểu

- Ưu tiên **RAM role / temporary credentials** cho ứng dụng chạy trên ECS/ACK/Function Compute theo cơ chế được hỗ trợ.
- Tách quyền đọc ảnh public, ghi nội dung CMS, đọc hồ sơ khách, quản trị database và vận hành backup.
- Với OSS private, cấp phép theo **bucket/object prefix, operation và điều kiện** phù hợp, thay vì cấp quyền quản trị tất cả OSS.
- Định kỳ rà soát principal không còn được dùng và quyền cấp qua bucket policy, RAM policy, access point hoặc vai trò liên tài khoản.
- Quyền **quản trị KMS key**, quyền **sử dụng key** và quyền **đọc dữ liệu** nên tách khi mô hình hỗ trợ; có quyền đọc object chưa chắc có quyền giải mã bằng customer-managed key.

### 10.2. Mã hóa và quản lý khóa

**Object Storage Service** hỗ trợ **SSE-OSS**, **SSE-KMS**, mã hóa ở phía client và TLS khi truyền dữ liệu. Với SSE-KMS, cần xác minh người gọi có quyền sử dụng khóa để đọc object. SSE-KMS mã hóa **nội dung object**, không nên giả định tự mã hóa mọi **metadata** trong hệ thống.

**KMS là dịch vụ theo region**; khả năng dùng key software/HSM có thể khác theo region. Khi di chuyển dữ liệu được mã hóa hoặc bật CRR, phải kiểm tra cách dùng key ở nguồn và đích, quyền role replication và phương án khôi phục key.

**Đối với RDS**, chọn các tùy chọn encryption/TDE theo engine, edition và khả năng dịch vụ. Mã hóa at rest **không thay thế** kiểm soát tài khoản DB, SQL permission, audit và tránh đưa thông tin nhạy cảm ra log.

### 10.3. Secrets không phải tệp thông thường

AccessKey, private key, password kết nối DB và credential đối tác thanh toán cần cơ chế quản lý secret. Không dùng biến môi trường hoặc source code làm nơi lưu bền vững khi có phương án tốt hơn.

Một mẫu chuỗi truy cập:

~~~mermaid
sequenceDiagram
    participant App as Spring Boot / ECS / ACK
    participant RAM as RAM role / STS
    participant KMS as KMS Secrets Manager
    participant DB as RDS private endpoint
    App->>RAM: Lấy danh tính/credential tạm thời
    RAM-->>App: Quyền theo role
    App->>KMS: Đọc bí mật được phép
    KMS-->>App: Credential hiện hành
    App->>DB: Kết nối TLS và xác thực
    DB-->>App: Phản hồi nghiệp vụ
~~~

**Sơ đồ mang tính khái niệm.** API, phương thức lấy credential và hỗ trợ xoay vòng phải kiểm tra với runtime, SDK và sản phẩm thực tế. Không ghi giá trị secret vào stdout, exception, trace, request log hoặc nội dung báo cáo.

## 11. Data Security Center hỗ trợ phân loại và kiểm soát thế nào?

**Data Security Center (DSC)** là dịch vụ Alibaba Cloud giúp phát hiện và phân loại dữ liệu nhạy cảm trên các **data assets được kết nối/ủy quyền**. Theo tài liệu năm 2026, DSC có khả năng quét, gắn nhãn, xem kết quả phân loại, đánh giá cấu hình rủi ro và các chức năng audit tùy phiên bản/phạm vi.

Các bước thực tế:

1. **Khoanh vùng tài sản** cần đánh giá: OSS bucket, RDS/PolarDB, MaxCompute, self-managed database trên ECS hoặc loại nguồn hỗ trợ.
2. **Cấp quyền tối thiểu** để DSC quét dữ liệu, kiểm tra account và region hỗ trợ, mô hình tính phí và tác động truy vấn.
3. **Chọn template nhận diện:** mẫu theo lĩnh vực hoặc template tùy chỉnh cho định dạng dữ liệu của doanh nghiệp.
4. **Chạy sensitive data identification task** và xem loại dữ liệu/mức nhạy cảm được gợi ý.
5. **Xác minh false positive/false negative** với data owner; công cụ nhận diện theo pattern không hiểu toàn bộ nghiệp vụ.
6. **Đồng bộ nhãn** sang object tag hoặc công cụ quản trị phù hợp nếu tính năng hỗ trợ; áp chính sách RAM/bucket theo nhãn được kiểm chứng.
7. **Rà soát định kỳ** khi có bảng mới, schema mới, bucket mới, import dữ liệu hoặc luồng tích hợp mới.

Với OSS, tài liệu DSC mô tả khả năng ghi tag nhạy cảm **SensitiveLevelForSDDP** lên object sau khi quét và dùng điều kiện RAM dựa trên object tag. **Không dùng tên tag/giá trị chưa xác minh để tự động chặn production**: cần xem template, version, quyền, kết quả quét và thử nghiệm ảnh hưởng của policy.

Một quy trình phát hiện tự động chỉ có giá trị nếu đi kèm **quyền sở hữu, xử lý và đánh giá lại**. “Không phát hiện PII” có thể chỉ là template chưa nhận diện được định dạng tùy chỉnh hoặc nguồn dữ liệu chưa được kết nối.

## 12. Data flow và nguy cơ copy xuyên region

Xem ví dụ pipeline vận hành sau:

~~~mermaid
flowchart LR
    U["Khách hàng"] --> A["ALB / ứng dụng (region A)"]
    A --> DB["RDS đơn hàng (region A)"]
    A --> OSS["OSS tệp khách (region A)"]
    A --> LOG["SLS logs (region A hoặc cấu hình riêng)"]
    DB --> BK["RDS backup / snapshot"]
    OSS -. "CRR nếu được bật" .-> R["OSS replica (region B)"]
    LOG --> AUDIT["Hệ thống phân tích / xuất log"]
    DB -. "Export ETL có kiểm soát" .-> DWH["Kho báo cáo"]
    BK --> RESTORE["Khôi phục thử vào môi trường tách biệt"]
~~~

Bản đồ dữ liệu phải ghi cả **region ở những nhánh không hiển thị với người dùng**:

- **CRR/SRR:** cấu hình từng rule; CRR có thể mang dữ liệu ra khỏi quốc gia/region gốc.
- **RDS backups:** kiểm tra vị trí backup mặc định và các tùy chọn sao lưu/DR liên vùng; đừng suy rằng mọi bản backup chỉ ở cùng AZ.
- **SLS và security logs:** một số tích hợp tạo project/Logstore theo region hoặc có tùy chọn **global log storage region**; phải kiểm tra tài liệu tích hợp và cấu hình thực tế.
- **Monitoring/APM:** request headers, trace attributes, URL query và message body có thể chứa PII hoặc secret dù “chỉ là telemetry”.
- **Data analytics/AI:** quá trình nạp dữ liệu vào dịch vụ truy vấn, vector store hoặc dịch vụ mô hình có thể tạo bản sao phụ.
- **Developer tooling:** backup xuất ra laptop, file đính kèm ticket, kết quả CI và snapshot môi trường test đều là vị trí lưu trữ thực tế.

**Với dữ liệu bị giới hạn địa lý, cần thiết kế “allowed region set” theo dataset** rồi kiểm soát từng đường sao chép và truy cập. Một bucket đặt đúng region nhưng tự động CRR sang region không được phép vẫn có thể vi phạm chính sách.

### 12.1. Bản ghi quyết định lưu trữ (ADR) mẫu

~~~yaml
# Ví dụ định hướng thiết kế: KHÔNG phải cấu hình API Alibaba Cloud.
dataset_id: customer-orders-prod
data_owner: commerce-team
classification: Confidential
integrity_requirement: High
availability_requirement: High
retention_policy: "Theo lịch đã được phê duyệt"
primary_store:
  service: ApsaraDB RDS
  region: "<region được phê duyệt>"
  network: Private VPC
  high_availability: "Chọn edition/AZ theo RTO"
encryption:
  in_transit: TLS
  at_rest: "Bật tính năng phù hợp engine"
  key_owner: security-platform
access:
  app_identity: "RAM role/DB account theo quyền tối thiểu"
  human_access: "Qua quy trình phê duyệt"
backups:
  rpo_target: "15 phút (yêu cầu giả định)"
  rto_target: "60 phút (yêu cầu giả định)"
  restore_test: "Hàng quý hoặc theo chính sách"
cross_region_replication:
  permitted: false
  exception_process: "Data owner + legal + security approve"
observability:
  logs: "Không ghi địa chỉ và token vào log"
  audit: "Truy cập DB và thay đổi cấu hình được ghi nhận"
review_date: "Theo kỳ quản trị dữ liệu"
~~~

**RPO/RTO trong ví dụ là mục tiêu đề bài**, chưa chứng minh một gói RDS cụ thể có thể đáp ứng. Cần thực nghiệm restore và đo thời gian thực.

## 13. Vòng đời dữ liệu: tạo, sử dụng, lưu, lưu trữ lạnh và hủy

Một chính sách lưu trữ có vòng đời rõ ràng:

~~~text
Collect/Create
  -> Classify & Label
  -> Store & Encrypt
  -> Use / Update / Share (least privilege)
  -> Retain / Archive (theo nghĩa vụ)
  -> Restore hoặc Export được kiểm soát
  -> Expire / Delete / Verify deletion
~~~

### 13.1. Định nghĩa retention từ mục đích và yêu cầu

Không mặc định “càng lâu càng tốt”. Với từng dataset:

- Cần dữ liệu để làm gì và **khi nào mục đích đó kết thúc**?
- Có nghĩa vụ pháp lý/kiểm toán yêu cầu giữ tối thiểu hay đang có legal hold?
- Có quyền yêu cầu xóa/chỉnh sửa và ngoại lệ nào?
- Dữ liệu được giữ cả ở **production, backup, replicas, logs, BI và cache** trong bao lâu?
- Ai có quyền thực hiện xóa và ai có quyền duyệt ngoại lệ?

Đối với OSS, lifecycle có thể **chuyển storage class** hoặc **xóa object/phiên bản** theo điều kiện hỗ trợ. Nhưng với versioning, việc xóa current version có thể chỉ tạo delete marker; bản cũ vẫn còn. Phải kiểm tra rule cho **noncurrent versions**, retention/immutability và bản sao đích.

### 13.2. Thực hành với môi trường test

Chuyển dữ liệu production sang staging để tái hiện lỗi có thể lộ toàn bộ hồ sơ khách. Thay vào đó:

1. Dùng dữ liệu **synthetic** hoặc bản đã **mask/anonymize** có kiểm chứng.
2. Áp quyền tối thiểu cho tester và giới hạn truy cập ngoài mạng cần thiết.
3. Cấp riêng tài khoản, key, bucket và RDS cho từng môi trường.
4. Đặt lifecycle ngắn, tự dọn dữ liệu thử theo lịch.
5. Không để bản sao production trong CI artifact, build cache hoặc log test.

## 14. Phương pháp ra quyết định lưu trữ theo các cổng kiểm tra

Có thể dùng 7 cổng để phê duyệt quyết định:

| Cổng | Câu hỏi phải trả lời | Kết quả cần có |
| --- | --- | --- |
| **1. Data owner** | Dữ liệu nào, ai quyết định mục đích? | Data inventory và người phê duyệt |
| **2. Sensitivity** | Public/Internal/Confidential/Restricted; tác động C/I/A? | Nhãn và chính sách kiểm soát |
| **3. Legal/residency** | Region nào được phép? Có cross-border flows nào? | Allowed regions, ràng buộc hợp đồng |
| **4. Functional store** | Cần SQL/transaction, object, file, cache hay analytics? | Dịch vụ lưu trữ phù hợp |
| **5. Access & security** | Ai đọc/ghi? Mạng và mã hóa ra sao? | RAM, VPC, bucket policy, KMS, audit |
| **6. Resilience & lifecycle** | RPO/RTO, HA, backup, retention, delete? | Kế hoạch restore, lifecycle, DR |
| **7. Cost & validation** | Tổng chi phí và bằng chứng cấu hình? | Dự toán, kiểm thử và hồ sơ ADR |

Nếu cổng 3 không đạt, **không dùng lý do latency tốt hoặc giá rẻ để bỏ qua**. Nếu cổng 4 không đạt, ví dụ dùng OSS thay database giao dịch, cần đổi dịch vụ dù đã chọn region đúng.

### 14.1. Ví dụ các quyết định nên và không nên

| Bài toán | Phương án nên cân nhắc | Phương án không nên mặc định |
| --- | --- | --- |
| Ảnh catalogue được phép công khai | OSS Standard + CDN, bucket private nếu CDN có origin authentication, quyền ghi hạn chế | Bucket public-read-write cho mọi object |
| Ảnh giấy tờ khách tải lên | OSS private + encryption + signed URL thời hạn ngắn + audit | Cùng bucket public với ảnh catalogue |
| Đơn hàng cần transaction | RDS/PolarDB trong VPC, HA + backup đã thử restore | Chỉ ghi file JSON trên ổ local ECS |
| Audit logs dùng khi xử lý sự cố | SLS theo region được phê duyệt, retention phù hợp, loại secret | Đưa mọi request body và Authorization header vào log |
| File backup hiếm đọc | Kho backup mã hóa, kiểm tra thời gian restore; OSS lớp lạnh khi phù hợp | Deep Cold Archive cho mục tiêu hồi phục trong vài phút |
| Token đối tác | KMS Secrets Manager và quyền/rotation | File YAML có token thật trong repository |
| Replica DR ở region khác | Chỉ bật sau phê duyệt residency và thử failover | CRR mặc định cho mọi dữ liệu, không phân loại |

## 15. Bài thực hành: phân loại và chọn nơi lưu cho ứng dụng shop

**Điều kiện:** Không cần tạo tài nguyên có phí để hoàn thành phần thiết kế. Nếu có tài khoản Alibaba Cloud, chỉ thực hiện trên dữ liệu thử và quyền được cấp.

### Phần A — Kiểm kê và phân loại

Tạo bảng cho ít nhất 8 dataset: catalogue, ảnh sản phẩm, account khách, đơn hàng, giỏ hàng, file đính kèm, logs, secrets và backup. Với mỗi dataset, ghi:

- Owner và người dùng được phép.
- Mức phân loại và lý do theo bảo mật/toàn vẹn/khả dụng.
- Tần suất đọc, cập nhật, tính nhất quán, dự kiến dung lượng.
- Phạm vi region được phép và có thể sao chép ra ngoài không.
- Retention, xóa, RPO/RTO và chi phí quan trọng.

### Phần B — Thiết kế trên giấy

1. Chọn **dịch vụ lưu chính** cho mỗi dataset và giải thích tại sao.
2. Chọn **region có điều kiện**, nêu dữ kiện pháp lý cần xác minh và lý do gần ứng dụng/người dùng.
3. Chọn **AZ/HA/backup** cho RDS, LRS/ZRS và storage class cho OSS.
4. Vẽ luồng **ingress → ECS/ACK → RDS/OSS → SLS → backup/ETL** và đánh dấu điểm tạo bản sao.
5. Thiết kế **access matrix** cho ít nhất: end user, app role, support operator, DB admin, backup role và auditor.
6. Ghi rõ nơi lưu credential, cách rotation và cách xử lý key khi di chuyển dữ liệu.

### Phần C — Kiểm tra có điều khiển trên console

Nếu tài khoản cho phép, thực hiện bằng tài nguyên **dev/test**:

1. Vào OSS Console, mở/create bucket **private** trong region được phép. Kiểm tra **Block Public Access**, bucket ACL và encryption option. Không upload dữ liệu thật.
2. Quan sát cấu hình **Region, Storage Class, LRS/ZRS** và xác nhận tính không đổi của region sau tạo.
3. Tạo object văn bản giả lập; thử truy cập anonymous và xác nhận việc chặn theo chính sách; sau đó kiểm tra bằng RAM role/user được phép.
4. Xem **Lifecycle** và **CRR/SRR** ở chế độ đọc. Không bật replication khi chưa xác nhận đích, phí và quyền dữ liệu.
5. Xem DSC nếu có quyền/dịch vụ đã kích hoạt; thử template nhận diện trên dataset giả, ghi lại kết quả và giới hạn.
6. Nếu có môi trường RDS test, kiểm tra engine/edition, vùng, cấu hình backup, TDE và các mục network security.
7. Dọn tài nguyên thử theo quy trình và xác minh không để lại object/phiên bản/backup ngoài ý muốn.

**Không thử với dữ liệu cá nhân thật, credential thật hoặc bucket production.** Các bước console thay đổi theo region, quyền và loại sản phẩm.

### Phần D — Báo cáo và tiêu chí đạt

Báo cáo nên gồm một **ADR một trang**, sơ đồ data flow, bảng phân loại và một checklist bảo vệ. Bài đạt khi người học:

- Phân loại đúng ít nhất 8 dataset và giải thích **tác động C/I/A**.
- Nêu được sự khác biệt **OSS storage class vs region/AZ vs sensitivity classification**.
- Chọn database transaction phù hợp, phân biệt object storage và secret manager.
- Chỉ rõ ít nhất **3 bản sao phụ** có thể chứa dữ liệu nhạy cảm.
- Giải thích tại sao **CRR cần phê duyệt residency** và khác ZRS.
- Có phương án **RAM least privilege, mã hóa, backup/restore, retention và xóa**.
- Tính được ảnh hưởng sơ bộ của storage class lạnh tới thời gian restore và tổng chi phí.

## 16. Sai lầm phổ biến và cách sửa

| Sai lầm | Nguy cơ | Cách cải thiện |
| --- | --- | --- |
| “Mọi dữ liệu ở OSS đều an toàn vì dùng cloud” | Public ACL, policy quá rộng, URL lộ | Private bucket, Block Public Access, IAM, audit |
| Nhầm **storage class** với **phân loại nhạy cảm** | Đưa secret vào Archive hoặc ảnh public vào hệ thống phức tạp | Chọn mức bảo vệ và access pattern riêng |
| Chọn region theo giá mà bỏ qua residency | Vi phạm quy định hoặc hợp đồng | Xác minh allowed regions trước khi tạo |
| Cho rằng ZRS = DR liên vùng | Không chịu được lỗi cả region | Bổ sung DR/backup có kiểm soát |
| Bật CRR tự động cho dữ liệu hạn chế | Dữ liệu đi tới region không được phép | Phê duyệt điểm đến và chính sách replica |
| Chỉ phân loại bảng RDS, bỏ log và CSV | Rò PII qua SLS, export và file hỗ trợ | Inventory toàn bộ luồng và bản sao |
| Lưu token như file config | Lộ khóa qua Git/backup và snapshot | KMS/Secrets Manager, role và rotation |
| Mã hóa nhưng ai cũng có quyền decrypt | Không giảm được rủi ro truy cập trái phép | Phân quyền key, data và mạng |
| Bật backup nhưng không thử restore | Không đạt RTO/RPO đã hứa | Diễn tập restore, xác nhận backup và quyền |
| Chọn Deep Cold để tiết kiệm nhưng cần mở tệp ngay | Hỏng quy trình hỗ trợ/sự cố | Dự báo retrieval time/fee và giữ lớp nóng phù hợp |
| Xóa object nhưng bỏ qua versioning/replica | Bản sao nhạy cảm vẫn tồn tại | Xác minh policy với mọi phiên bản và đích |
| Dùng dữ liệu production cho staging | Rò rỉ qua quyền dev/test | Synthetic/masked data, tách môi trường |

## 17. Câu hỏi tự kiểm tra

1. Vì sao **phân loại dữ liệu**, **storage class** và **region** là ba quyết định khác nhau?
2. Catalogue Public có cần kiểm soát quyền ghi, mã hóa hoặc backup không? Vì sao?
3. Khi một báo cáo tổng hợp kết hợp dữ liệu đặt hàng và thông tin khách, làm sao xác định mức nhạy cảm của báo cáo?
4. Một bucket OSS có ZRS tại region A. Dữ liệu đã được sao lưu an toàn tại region B chưa?
5. Sự khác biệt giữa RDS backup, read replica và HA là gì?
6. Một file Excel có email khách được xuất từ RDS vào OSS rồi gửi cho nhân viên hỗ trợ. Những vị trí/copy nào phải được đưa vào inventory?
7. Tại sao SSE-KMS không thay thế bucket private, RAM least privilege và audit?
8. Những yếu tố nào khiến **Cold Archive/Deep Cold Archive** không phù hợp với dữ liệu cần đọc ngay?
9. Một khách hàng Việt Nam dùng dịch vụ xuyên biên giới. Chỉ biết vị trí người dùng có đủ để ra quyết định region không?
10. Vì sao CRR có thể giúp DR nhưng cũng làm tăng nguy cơ vi phạm chính sách vị trí dữ liệu?
11. Tại sao không nên coi “DSC không tìm thấy thông tin nhạy cảm” là chứng nhận dataset hoàn toàn không có PII?
12. RPO và RTO ảnh hưởng đến quyết định lưu trữ và ngân sách thế nào?

**Gợi ý đáp án:** (1) Sensitivity quy định kiểm soát, storage class quy định đặc tính truy cập, region quy định vị trí địa lý. (2) Có; Public về đọc không có nghĩa cho phép sửa hoặc mất dữ liệu. (3) Xét kết hợp, khả năng tái nhận dạng và mức cao nhất của nguồn. (4) Chưa; ZRS trong một region, CRR là cơ chế liên vùng riêng. (5) Khôi phục lịch sử, bản sao phục vụ đọc và khả dụng dịch vụ có mục đích khác nhau. (6) RDS, OSS, CSV máy nhân viên, log, backup/replica. (7) Mã hóa at rest không ngăn chủ thể được cấp quyền đọc dữ liệu. (8) Thời gian restore, phí retrieval và hạn lưu tối thiểu. (9) Chưa; phải xác minh luật, hợp đồng và data flow. (10) Tạo bản sao ra đích mới. (11) Công cụ có giới hạn phạm vi quét/template và false negatives. (12) RPO/RTO càng chặt càng cần cơ chế và chi phí khôi phục phù hợp.

## 18. Tài liệu chính thức và đọc tiếp

Các đường dẫn đã được đối chiếu với **Alibaba Cloud Documentation Center** (tài liệu cập nhật năm 2026). Khi triển khai thực tế cần kiểm tra phiên bản sản phẩm, region, loại tài khoản, chính sách giá và yêu cầu pháp lý của tổ chức:

1. [Data Security Center — Classify and grade sensitive data](https://www.alibabacloud.com/help/en/dsc/data-security-center/getting-started/quick-start) — cách nhận diện dữ liệu nhạy cảm trên tài sản được kết nối.
2. [Data Security Center — What is DSC](https://www.alibabacloud.com/help/en/dsc/data-security-center/product-overview/) — chức năng phân loại, kiểm toán và đánh giá rủi ro.
3. [DSC — Synchronize sensitivity level tags to OSS objects](https://www.alibabacloud.com/help/en/dsc/data-security-center/user-guide/synchronize-sensitivity-level-tags-to-oss) — đồng bộ nhãn phục vụ chính sách kiểm soát truy cập.
4. [Object Storage Service — Create a bucket](https://www.alibabacloud.com/help/en/oss/user-guide/create-a-bucket-4) — region, quyền và storage class khi tạo bucket.
5. [Object Storage Service — Storage classes](https://www.alibabacloud.com/help/en/oss/user-guide/overview-53/) — Standard, IA, Archive, Cold Archive và Deep Cold Archive.
6. [OSS — Data redundancy types](https://www.alibabacloud.com/help/en/oss/user-guide/overview-of-storage-redundancy-types/) — LRS và ZRS theo vùng/sản phẩm.
7. [OSS — Cross-region replication](https://www.alibabacloud.com/help/en/oss/user-guide/cross-region-replication-with-the-same-account) — sao chép bất đồng bộ giữa các region và chính sách xóa.
8. [OSS — Block public access](https://www.alibabacloud.com/help/en/oss/user-guide/block-public-access) — chặn quyền truy cập anonymous ngoài ý muốn.
9. [OSS — Server-side encryption](https://www.alibabacloud.com/help/en/oss/user-guide/server-side-encryption-8) — SSE-OSS và SSE-KMS.
10. [ApsaraDB RDS — Regions and zones FAQ](https://www.alibabacloud.com/help/en/rds/support/faq-about-regions-and-zones) — vị trí RDS, kết nối và thay đổi zone.
11. [Key Management Service — Supported regions](https://www.alibabacloud.com/help/en/kms/key-management-service/product-overview/supported-regions) — KMS theo region và loại key instance.
12. [Key Management Service — Manage RAM secrets](https://www.alibabacloud.com/help/en/kms/key-management-service/user-guide/manage-and-use-ram-secrets) — quản lý và rotation credential thay vì hardcode.

---

**Ghi nhớ:** Chọn nơi lưu dữ liệu an toàn bắt đầu từ **biết dữ liệu là gì và ai chịu trách nhiệm**, sau đó mới chọn **dịch vụ, region, AZ, storage class, đường sao chép và biện pháp bảo vệ**. Một thiết kế hoàn chỉnh phải trả lời được **dữ liệu ở đâu, ai có thể đọc/đổi, vì sao cần lưu và làm sao khôi phục hoặc xóa khi cần**.
