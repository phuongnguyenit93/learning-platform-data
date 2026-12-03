# Cloud governance

Điện toán đám mây giúp tổ chức triển khai hạ tầng, nền tảng và ứng dụng nhanh hơn, mở rộng tài nguyên theo nhu cầu và sử dụng các dịch vụ được nhà cung cấp vận hành. Tuy nhiên, tốc độ thay đổi và mức độ tự phục vụ cao cũng làm thay đổi cách quản trị. Một nhóm dự án có thể tạo tài khoản cloud, mở dịch vụ lưu trữ, cấp quyền truy cập hoặc triển khai workload chỉ trong vài phút. Nếu không có quy tắc chung, tổ chức dễ xuất hiện tài nguyên không rõ chủ sở hữu, quyền quá rộng, dữ liệu nằm ngoài phạm vi dự kiến, chi phí khó kiểm soát và cấu hình không nhất quán.

**Cloud governance (quản trị đám mây)** là hệ thống nguyên tắc, chính sách, vai trò, quy trình và cơ chế kiểm soát giúp tổ chức sử dụng dịch vụ cloud phù hợp với mục tiêu kinh doanh, khẩu vị rủi ro, yêu cầu an toàn thông tin, nghĩa vụ tuân thủ và giới hạn ngân sách. Cloud governance xác định ai được phép sử dụng dịch vụ nào, trong phạm vi nào, với điều kiện bảo mật ra sao, ai chịu trách nhiệm và tổ chức theo dõi kết quả bằng cách nào.

Trong quản trị rủi ro an toàn thông tin, cloud governance giúp kiểm soát những rủi ro phát sinh từ việc sử dụng hạ tầng và nền tảng do nhà cung cấp bên ngoài vận hành. Tổ chức cần hiểu trách nhiệm được chia sẻ giữa nhà cung cấp và khách hàng, thiết kế môi trường nền tảng có kiểm soát, quản lý danh tính và dữ liệu, giám sát cấu hình, duy trì khả năng phục hồi và quản lý thay đổi. Quản trị tốt cần kết hợp kiểm soát tập trung với quyền tự chủ hợp lý của các nhóm sản phẩm và kỹ thuật.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích mục đích và phạm vi của cloud governance.
- Phân biệt các mô hình dịch vụ và triển khai cloud cùng ảnh hưởng đến trách nhiệm.
- Xác định mô hình shared responsibility giữa nhà cung cấp và tổ chức.
- Thiết kế cấu trúc tài khoản, tổ chức, mạng và landing zone có kiểm soát.
- Xây dựng guardrails cho danh tính, dữ liệu, cấu hình, nhật ký và tài nguyên.
- Tích hợp yêu cầu bảo mật, tuân thủ, khả năng phục hồi và quản lý chi phí.
- Phân công vai trò và thẩm quyền giữa nhóm cloud platform, an toàn thông tin, sản phẩm và vận hành.
- Quản lý ngoại lệ, đánh giá thay đổi và theo dõi hiệu lực kiểm soát.

## 1. Cloud governance là gì?

Cloud governance xác định cách tổ chức ra quyết định và kiểm soát việc sử dụng cloud. Nó kết nối chiến lược kinh doanh với cách lựa chọn nhà cung cấp, thiết kế kiến trúc, triển khai workload, quản lý dữ liệu, vận hành và giám sát.

Một chương trình cloud governance thường bao gồm:

- **Chính sách và nguyên tắc:** quy định dịch vụ được phép, yêu cầu bảo mật, phân loại dữ liệu và tiêu chí sử dụng.
- **Mô hình tổ chức:** xác định chủ sở hữu nền tảng, nhóm sản phẩm, nhóm vận hành, an toàn thông tin và các vai trò phê duyệt.
- **Cấu trúc cloud:** tổ chức tài khoản, subscription, project, folder, tenant, network và môi trường.
- **Guardrails:** quy tắc kỹ thuật và quy trình ngăn hoặc phát hiện cấu hình không phù hợp.
- **Quản lý rủi ro:** đánh giá rủi ro dịch vụ, dữ liệu, nhà cung cấp, tích hợp và thay đổi.
- **Quản lý tuân thủ:** ánh xạ yêu cầu pháp lý, hợp đồng và tiêu chuẩn vào kiểm soát cloud.
- **Vận hành và giám sát:** theo dõi cấu hình, hoạt động, sự cố, chi phí và hiệu lực kiểm soát.
- **Cải tiến:** rà soát chỉ số, phát hiện, ngoại lệ và thay đổi trong môi trường.

### 1.1. Mục tiêu của cloud governance

| Mục tiêu | Ý nghĩa | Ví dụ |
|---|---|---|
| Bảo mật | Giảm nguy cơ truy cập, cấu hình hoặc xử lý dữ liệu không phù hợp | Bắt buộc MFA cho quyền quản trị |
| Tuân thủ | Đáp ứng nghĩa vụ và cam kết áp dụng | Giới hạn vị trí lưu trữ theo yêu cầu |
| Kiểm soát chi phí | Sử dụng tài nguyên theo ngân sách và giá trị | Gắn nhãn chủ sở hữu và ngân sách |
| Chuẩn hóa | Giảm sai lệch giữa các nhóm và môi trường | Dùng mẫu landing zone và IaC đã được duyệt |
| Khả năng phục hồi | Duy trì hoặc khôi phục dịch vụ khi có sự cố | Thiết kế backup, failover và kiểm thử |
| Tốc độ triển khai | Cho phép nhóm tự phục vụ trong giới hạn an toàn | Cấp môi trường qua mẫu chuẩn |
| Trách nhiệm giải trình | Biết ai sở hữu, phê duyệt và vận hành tài nguyên | Gắn owner, cost center và mã dịch vụ |

Cloud governance không nhằm loại bỏ mọi quyền tự chủ của nhóm kỹ thuật. Mục tiêu là đặt ranh giới và điều kiện rõ để nhóm có thể triển khai nhanh mà không tạo ra rủi ro không được nhận diện.

### 1.2. Governance, management và operations

| Khái niệm | Trọng tâm | Câu hỏi |
|---|---|---|
| Governance | Định hướng, chính sách, thẩm quyền và giám sát | Ai quyết định điều gì được phép và theo tiêu chí nào? |
| Management | Lập kế hoạch, phân bổ nguồn lực và điều phối | Làm thế nào triển khai chính sách và mục tiêu? |
| Operations | Vận hành, giám sát, xử lý sự cố và thay đổi | Hệ thống đang hoạt động ra sao và ai xử lý? |

Ba hoạt động liên kết với nhau. Chính sách quản trị xác định yêu cầu; quản lý chuyển yêu cầu thành kế hoạch, quy trình và nguồn lực; vận hành thực hiện và tạo bằng chứng. Kết quả vận hành quay lại cung cấp dữ liệu để lãnh đạo điều chỉnh chính sách.

### 1.3. Phạm vi quản trị

Cloud governance cần bao phủ toàn bộ vòng đời sử dụng cloud:

1. Xác định nhu cầu và chiến lược sử dụng.
2. Lựa chọn nhà cung cấp, dịch vụ và khu vực.
3. Thiết kế tổ chức tài khoản và landing zone.
4. Triển khai workload, dữ liệu và tích hợp.
5. Cấp quyền và vận hành dịch vụ.
6. Giám sát bảo mật, tuân thủ, chi phí và hiệu năng.
7. Quản lý sự cố, thay đổi và ngoại lệ.
8. Đánh giá lại, di chuyển hoặc chấm dứt dịch vụ.

## 2. Mô hình dịch vụ và mô hình triển khai cloud

Trách nhiệm quản trị phụ thuộc vào loại dịch vụ và cách cloud được triển khai. Tổ chức cần xác định rõ nhà cung cấp quản lý lớp nào và khách hàng vẫn phải cấu hình hoặc bảo vệ lớp nào.

### 2.1. Các mô hình dịch vụ

| Mô hình | Nhà cung cấp thường quản lý | Khách hàng thường quản lý |
|---|---|---|
| IaaS (Infrastructure as a Service) | Hạ tầng vật lý, phần cứng và lớp ảo hóa theo dịch vụ | Hệ điều hành khách, cấu hình mạng, ứng dụng, dữ liệu, danh tính và nhiều kiểm soát workload |
| PaaS (Platform as a Service) | Hạ tầng và nhiều thành phần nền tảng như runtime hoặc dịch vụ cơ sở dữ liệu được quản lý | Mã ứng dụng, dữ liệu, danh tính, cấu hình dịch vụ và quyền truy cập |
| SaaS (Software as a Service) | Ứng dụng và phần lớn nền tảng vận hành | Người dùng, dữ liệu, cấu hình tenant, chia sẻ, tích hợp và cách sử dụng |

Đây là mô tả khái quát. Ranh giới thực tế thay đổi theo sản phẩm, tùy chọn dịch vụ và hợp đồng. Ví dụ, một dịch vụ cơ sở dữ liệu được quản lý có thể chịu trách nhiệm vá phần mềm nền tảng nhưng khách hàng vẫn phải cấu hình quyền, mạng, mã hóa, sao lưu hoặc lưu giữ dữ liệu.

### 2.2. Các mô hình triển khai

- **Public cloud:** hạ tầng được cung cấp cho nhiều khách hàng theo mô hình dịch vụ; tài nguyên được cô lập theo cơ chế của nhà cung cấp.
- **Private cloud:** môi trường cloud dành riêng cho một tổ chức hoặc phạm vi tổ chức.
- **Hybrid cloud:** kết hợp cloud với môi trường tại chỗ hoặc môi trường riêng.
- **Multi-cloud:** sử dụng dịch vụ từ nhiều nhà cung cấp cloud.

Mỗi mô hình có đặc điểm khác nhau về quyền kiểm soát, tích hợp, phụ thuộc, chi phí và năng lực vận hành. Hybrid hoặc multi-cloud không tự động an toàn hơn; chúng có thể làm tăng độ phức tạp của danh tính, mạng, dữ liệu, giám sát và quy trình ứng phó.

### 2.3. Shared responsibility model

Mô hình trách nhiệm chia sẻ (shared responsibility model) mô tả phần trách nhiệm của nhà cung cấp cloud và phần trách nhiệm của khách hàng. Nhà cung cấp thường chịu trách nhiệm bảo vệ hạ tầng cloud theo phạm vi dịch vụ; khách hàng chịu trách nhiệm bảo vệ cách mình sử dụng cloud, gồm danh tính, dữ liệu, cấu hình và workload theo ranh giới dịch vụ.

Ví dụ:

| Lớp | Nhà cung cấp | Khách hàng |
|---|---|---|
| Cơ sở vật lý | Trung tâm dữ liệu, nguồn điện, kiểm soát vật lý | Đánh giá bảo đảm của nhà cung cấp và lựa chọn dịch vụ phù hợp |
| Phần cứng/ảo hóa | Bảo trì và bảo vệ lớp hạ tầng theo dịch vụ | Hiểu ranh giới dịch vụ và cấu hình tài nguyên được cung cấp |
| Hệ điều hành | Tùy mô hình IaaS/PaaS/SaaS | Với IaaS thường phải vá và cấu hình; dịch vụ quản lý có thể chuyển phần này cho nhà cung cấp |
| Ứng dụng | Với SaaS thường vận hành ứng dụng nền | Cấu hình ứng dụng, tích hợp và quản lý người dùng |
| Danh tính | Cung cấp cơ chế xác thực và nền tảng IAM | Quản lý tài khoản, quyền, MFA, liên kết danh tính và vòng đời |
| Dữ liệu | Bảo vệ hạ tầng lưu trữ theo dịch vụ | Phân loại, mục đích, quyền truy cập, mã hóa và lưu giữ theo trách nhiệm |
| Cấu hình | Cung cấp công cụ và mặc định dịch vụ | Thiết lập cấu hình an toàn và theo dõi sai lệch |

Không nên coi bảng này là ma trận cố định cho mọi nhà cung cấp. Tổ chức phải xem tài liệu dịch vụ, hợp đồng, phạm vi chứng nhận, mô hình triển khai và cấu hình đang sử dụng để xác định trách nhiệm thực tế.

### 2.4. Trách nhiệm không chuyển giao hoàn toàn

Việc nhà cung cấp vận hành một lớp kỹ thuật không loại bỏ nghĩa vụ của tổ chức đối với dữ liệu, khách hàng và hoạt động của mình. Ví dụ, nhà cung cấp SaaS có thể vận hành ứng dụng nhưng tổ chức vẫn cần quản lý tài khoản nhân viên, cấu hình chia sẻ, dữ liệu nhập lên và việc thu hồi quyền khi nhân viên nghỉ việc.

Tổ chức cần duy trì hồ sơ shared responsibility cho từng dịch vụ quan trọng, ghi rõ:

- Dịch vụ và tính năng được sử dụng.
- Phần việc nhà cung cấp chịu trách nhiệm.
- Phần việc tổ chức chịu trách nhiệm.
- Kiểm soát cần phối hợp.
- Bằng chứng cần nhận từ nhà cung cấp.
- Chủ sở hữu và người xác minh.

## 3. Nguyên tắc thiết kế cloud governance

Một mô hình quản trị hiệu quả cần thống nhất về nguyên tắc nhưng đủ linh hoạt để áp dụng cho các loại workload khác nhau.

### 3.1. Security by design

Yêu cầu bảo mật cần được xem xét từ giai đoạn lựa chọn dịch vụ và thiết kế nền tảng. Không nên đợi đến khi workload đã vận hành mới bổ sung danh tính, phân đoạn mạng, mã hóa, logging hoặc backup.

### 3.2. Least privilege

Danh tính con người và workload chỉ được cấp quyền cần thiết. Quyền quản trị nên được giới hạn, có phê duyệt, thời hạn và giám sát. Không sử dụng tài khoản quản trị chung cho hoạt động thường ngày.

### 3.3. Defense in depth

Không dựa vào một kiểm soát duy nhất. Bảo vệ cloud cần kết hợp danh tính, mạng, mã hóa, cấu hình, giám sát, sao lưu, ứng phó và quản lý nhà cung cấp.

### 3.4. Secure defaults

Mẫu và dịch vụ nền nên có cấu hình an toàn mặc định: không công khai tài nguyên nếu chưa được phép, mã hóa được bật, log cần thiết được thu thập, quyền quản trị được giới hạn và tài nguyên có chủ sở hữu.

### 3.5. Automation and policy as code

Quy tắc có thể được triển khai bằng mã, template, policy engine và pipeline để giảm sai sót thủ công. Tuy nhiên, mã chính sách cũng cần review, kiểm thử, quản lý phiên bản và cơ chế rollback.

### 3.6. Traceability

Mọi tài khoản, tài nguyên, dữ liệu và quyết định quan trọng cần có chủ sở hữu, mục đích, môi trường và mã tham chiếu. Điều này hỗ trợ quản lý rủi ro, chi phí, sự cố và kiểm toán.

### 3.7. Risk-based governance

Mức kiểm soát cần tương xứng với dữ liệu, mức quan trọng, khả năng phơi nhiễm và tác động. Workload thử nghiệm không xử lý dữ liệu thật có thể áp dụng bộ kiểm soát nhẹ hơn hệ thống thanh toán hoặc dữ liệu nhạy cảm, nhưng vẫn phải tuân thủ các guardrails nền.

## 4. Mô hình tổ chức và trách nhiệm

Cloud governance cần mô hình vận hành rõ ràng. Nếu mọi nhóm tự quyết định mà không có chuẩn chung, tổ chức dễ phân mảnh. Nếu mọi thay đổi đều phải chờ một nhóm trung tâm, tốc độ triển khai có thể giảm và nhóm trung tâm trở thành điểm nghẽn.

### 4.1. Các mô hình vận hành

| Mô hình | Đặc điểm | Phù hợp khi |
|---|---|---|
| Centralized | Nhóm trung tâm sở hữu phần lớn quyết định và vận hành | Tổ chức nhỏ hoặc yêu cầu kiểm soát tập trung cao |
| Decentralized | Các nhóm sản phẩm tự quản lý môi trường và quyết định trong phạm vi riêng | Tổ chức có đội ngũ trưởng thành và tiêu chuẩn phân tán rõ |
| Federated | Nhóm nền tảng đặt chuẩn, cung cấp dịch vụ dùng chung; nhóm sản phẩm tự triển khai trong guardrails | Tổ chức có nhiều sản phẩm cần tự chủ nhưng vẫn cần quản trị nhất quán |

Mô hình federated thường kết hợp một cloud platform team với các nhóm sản phẩm. Nhóm nền tảng cung cấp landing zone, IAM, logging, network foundation và mẫu triển khai; nhóm sản phẩm chịu trách nhiệm workload, dữ liệu và vận hành dịch vụ của mình.

### 4.2. Vai trò chính

- **Cloud governance board:** phê duyệt nguyên tắc, chính sách, ngoại lệ lớn và ưu tiên đầu tư.
- **Cloud platform team:** xây dựng và vận hành nền tảng dùng chung, landing zone, guardrails và dịch vụ tự phục vụ.
- **Cloud security team:** xác định tiêu chuẩn bảo mật, đánh giá rủi ro, giám sát và hỗ trợ ứng phó.
- **Data governance:** xác định phân loại, chủ sở hữu, mục đích và yêu cầu xử lý dữ liệu.
- **Workload owner/product owner:** chịu trách nhiệm nghiệp vụ và rủi ro của workload.
- **Cloud operations/SRE:** vận hành, giám sát, backup, phục hồi và xử lý sự cố.
- **FinOps/Finance:** quản lý chi phí, ngân sách, phân bổ và tối ưu sử dụng.
- **Procurement/Legal/Compliance:** quản lý hợp đồng, nghĩa vụ, đánh giá nhà cung cấp và yêu cầu tuân thủ.
- **Internal audit:** đánh giá độc lập thiết kế và hiệu lực của quản trị, kiểm soát.

### 4.3. RACI minh họa

| Hoạt động | Governance board | Platform team | Security | Workload owner | FinOps/Legal |
|---|---|---|---|---|---|
| Ban hành chính sách cloud | A | C | R/C | C | C |
| Xây dựng landing zone | I | A/R | R/C | C | I |
| Định nghĩa guardrails | A | R | R | C | C |
| Triển khai workload | I | C | C | A/R | I |
| Phân loại dữ liệu | I | C | C | A/R | C |
| Giám sát cấu hình | I | R | A/R | R | I |
| Quản lý chi phí | I | C | I | R | A/R |
| Phê duyệt ngoại lệ lớn | A | C | R/C | R/C | C |
| Xử lý sự cố cloud | I | R | A/R | R | C |

R = Responsible (thực hiện), A = Accountable (chịu trách nhiệm cuối cùng), C = Consulted (được tham vấn), I = Informed (được thông báo). Đây là mô hình tham khảo; tổ chức cần điều chỉnh theo quy mô, thẩm quyền và cơ cấu thực tế.

## 5. Landing zone và cấu trúc nền tảng

**Landing zone** là môi trường nền tảng cloud được chuẩn bị sẵn để triển khai workload theo các chuẩn quản trị và bảo mật của tổ chức. Nó thường bao gồm cấu trúc tài khoản hoặc project, danh tính, mạng, logging, policy, mã hóa, kết nối, quản lý chi phí và cơ chế triển khai.

Landing zone giúp các nhóm không phải tự thiết kế lại những thành phần nền tảng quan trọng cho mỗi dự án. Nó cũng tạo một điểm kiểm soát chung để áp dụng guardrails.

### 5.1. Thành phần thường có

- Cấu trúc tổ chức, account, subscription, project hoặc tenant.
- Danh tính quản trị và liên kết với hệ thống danh tính doanh nghiệp.
- Mạng nền tảng, kết nối riêng và phân đoạn.
- Dịch vụ log, audit trail và giám sát tập trung.
- Chính sách cấu hình và vùng triển khai được phép.
- Quản lý khóa, bí mật và chứng thư.
- Dịch vụ bảo mật nền và công cụ posture management.
- Mẫu IaC, pipeline và cơ chế phê duyệt triển khai.
- Gắn nhãn, phân bổ chi phí và theo dõi ngân sách.
- Sao lưu, phục hồi và kế hoạch ứng phó.

### 5.2. Tách môi trường

Tổ chức có thể tách môi trường theo chức năng hoặc mức độ tin cậy:

- Management hoặc organization account để quản trị cấu trúc và chính sách.
- Security account/project để tập trung công cụ bảo mật và log.
- Network account/project để quản lý kết nối và thành phần mạng dùng chung.
- Development, test, staging và production cho workload.
- Shared services cho dịch vụ nền dùng chung.

Tên và cách phân chia phụ thuộc nền tảng cloud. Mục tiêu là giới hạn phạm vi ảnh hưởng, tách quyền và tránh việc tài khoản workload có thể tự sửa kiểm soát nền tảng.

### 5.3. Phân cấp tài khoản và nhóm tài nguyên

Cấu trúc có thể phân cấp theo tổ chức, môi trường, đơn vị, ứng dụng hoặc mức dữ liệu. Cần tránh cấu trúc quá sâu hoặc quá phức tạp khiến quyền kế thừa khó hiểu. Mỗi cấp nên có mục đích, chủ sở hữu và quy tắc rõ.

### 5.4. Tách biệt production

Môi trường production cần được bảo vệ tăng cường:

- Tách quyền và tài khoản quản trị khỏi môi trường phát triển.
- Kiểm soát thay đổi và phê duyệt triển khai.
- Hạn chế truy cập trực tiếp.
- Ghi log hoạt động quản trị.
- Kiểm soát dữ liệu thật trong non-production.
- Có kế hoạch backup và recovery.
- Theo dõi cấu hình và drift.

Không nên dùng dữ liệu production trong môi trường thử nghiệm nếu chưa có căn cứ và biện pháp bảo vệ phù hợp. Khi cần dữ liệu kiểm thử, ưu tiên dữ liệu tổng hợp, giả lập hoặc đã được giảm định danh theo yêu cầu.

## 6. Guardrails và policy as code

**Guardrail** là giới hạn hoặc quy tắc giúp ngăn, phát hiện hoặc điều chỉnh cách sử dụng cloud để phù hợp với chính sách. Guardrail có thể được thực hiện bằng cấu hình nền, chính sách tổ chức, quyền IAM, pipeline, cảnh báo hoặc quy trình phê duyệt.

### 6.1. Các loại guardrail

| Loại | Cách hoạt động | Ví dụ |
|---|---|---|
| Preventive | Ngăn thao tác không được phép | Không cho tạo tài nguyên ở khu vực ngoài danh sách |
| Detective | Phát hiện cấu hình hoặc hoạt động sai lệch | Cảnh báo bucket có quyền truy cập công khai |
| Corrective | Đưa tài nguyên về trạng thái phù hợp | Tự động tắt cấu hình chia sẻ không được phép theo chính sách đã duyệt |
| Compensating | Giảm rủi ro khi kiểm soát chuẩn chưa thể áp dụng | Giới hạn truy cập mạng và tăng giám sát trong thời gian ngoại lệ |

Tự động sửa cần được thiết kế cẩn thận. Một hành động sửa sai có thể làm gián đoạn dịch vụ hoặc phá vỡ cấu hình hợp lệ. Với thay đổi có tác động lớn, cần có chế độ cảnh báo trước, thử nghiệm và cơ chế hoàn tác.

### 6.2. Ví dụ guardrails nền

- Chỉ cho phép triển khai tại khu vực cloud đã được phê duyệt.
- Bắt buộc MFA cho quyền quản trị.
- Không cho phép tài khoản root hoặc tài khoản chủ sở hữu dùng thường xuyên.
- Không cho phép lưu trữ dữ liệu nhạy cảm ở chế độ công khai.
- Bắt buộc mã hóa theo tiêu chuẩn của tổ chức.
- Bắt buộc bật audit log cho tài khoản và dịch vụ quan trọng.
- Bắt buộc gắn owner, environment, application và cost center.
- Giới hạn loại dịch vụ hoặc image chưa được đánh giá.
- Cấm hoặc hạn chế tạo khóa truy cập dài hạn.
- Bắt buộc backup cho workload thuộc nhóm quan trọng.
- Yêu cầu quản lý secret qua kho được phê duyệt.
- Giới hạn quyền tạo và sửa policy ở cấp tổ chức.

### 6.3. Policy as code

Policy as code biểu diễn quy tắc quản trị dưới dạng mã hoặc cấu hình có thể kiểm tra tự động. Quy tắc có thể chạy trong pipeline, tại thời điểm tạo tài nguyên hoặc trong công cụ posture management.

Ví dụ một quy tắc kiểm tra tài nguyên phải có nhãn owner và environment:

```text
POLICY: required-resource-tags
SCOPE: all workload resources
REQUIRED_TAGS:
  - owner
  - application
  - environment
  - cost_center
ON_VIOLATION:
  - block_creation_for_critical_resources
  - report_missing_tags
EXCEPTION:
  - approved_by: cloud-governance-owner
  - expires_at: required
```

Đây là mô tả logic minh họa, không phải cú pháp triển khai cho một nhà cung cấp cụ thể.

### 6.4. Vòng đời chính sách dưới dạng mã

1. Xác định yêu cầu và mục tiêu kiểm soát.
2. Viết quy tắc và phạm vi áp dụng.
3. Review mã và kiểm tra xung đột với chính sách hiện có.
4. Kiểm thử trên môi trường thử nghiệm hoặc chế độ audit.
5. Đánh giá tác động và phê duyệt.
6. Triển khai theo từng phạm vi.
7. Theo dõi cảnh báo, false positive và ảnh hưởng vận hành.
8. Cập nhật, rollback hoặc thu hồi quy tắc khi cần.

Chính sách có thể bị lỗi giống như phần mềm. Cần quản lý phiên bản, người phê duyệt, kiểm thử và bằng chứng triển khai.

## 7. Quản trị danh tính và quyền truy cập cloud

Danh tính là ranh giới kiểm soát quan trọng trong cloud. Một cấu hình mạng tốt vẫn có thể bị vượt qua nếu tài khoản quản trị bị chiếm đoạt hoặc workload có quyền quá rộng.

### 7.1. Liên kết danh tính doanh nghiệp

Ưu tiên sử dụng hệ thống danh tính tập trung và federation khi phù hợp, giúp quản lý vòng đời người dùng, xác thực mạnh và thu hồi quyền thống nhất. Tránh tạo nhiều tài khoản cục bộ không có chủ sở hữu hoặc không được đồng bộ với quy trình nhân sự.

### 7.2. Quyền theo vai trò

RBAC (Role-Based Access Control) gán quyền thông qua vai trò được định nghĩa. Vai trò cần có phạm vi, hành động, chủ sở hữu và quy trình phê duyệt. Không nên dùng vai trò quản trị toàn quyền cho công việc thường ngày nếu có thể tạo vai trò hẹp hơn.

Một số nền tảng hỗ trợ ABAC (Attribute-Based Access Control), trong đó quyền được quyết định dựa trên thuộc tính như đơn vị, môi trường, nhãn tài nguyên hoặc loại dữ liệu. ABAC có thể tăng tính linh hoạt nhưng cần quản trị chất lượng thuộc tính và logic policy.

### 7.3. Quyền đặc quyền

- Tách tài khoản thường và tài khoản quản trị.
- Dùng MFA hoặc cơ chế xác thực mạnh.
- Cấp quyền theo thời gian hoặc phiên khi có thể.
- Yêu cầu phê duyệt cho thao tác có tác động lớn.
- Ghi log và giám sát hoạt động quản trị.
- Rà soát định kỳ quyền và tài khoản đặc quyền.
- Thu hồi nhanh khi người dùng thay đổi vai trò hoặc rời tổ chức.

### 7.4. Danh tính workload

Ứng dụng, máy ảo, container, pipeline và dịch vụ tự động cũng cần danh tính. Nên ưu tiên danh tính workload hoặc thông tin xác thực ngắn hạn thay cho khóa tĩnh dài hạn khi nền tảng hỗ trợ.

Mỗi danh tính workload cần có chủ sở hữu, mục đích, phạm vi quyền, môi trường, cơ chế xoay vòng thông tin xác thực và quy trình thu hồi. Không đưa secret vào mã nguồn, image hoặc log.

### 7.5. Rà soát quyền

Rà soát cần bao gồm:

- Người dùng và nhóm.
- Quyền quản trị và quyền truy cập dữ liệu.
- Tài khoản dịch vụ và workload.
- Vai trò kế thừa và quyền trực tiếp.
- Tài khoản nhà cung cấp.
- Khóa truy cập và token.
- Quyền ở cấp tổ chức, project, subscription, resource và ứng dụng.

Kết quả cần có quyết định giữ, sửa, thu hồi hoặc ngoại lệ; đồng thời xác minh quyền hiệu lực sau thay đổi.

## 8. Quản trị dữ liệu trên cloud

Cloud làm dữ liệu dễ sao chép, chia sẻ và xử lý ở nhiều dịch vụ. Quản trị dữ liệu cần bao phủ vòng đời từ tạo, thu thập, phân loại, lưu trữ, sử dụng, chia sẻ đến lưu giữ và xóa.

### 8.1. Phân loại và chủ sở hữu

Mỗi tập dữ liệu cần có:

- Chủ sở hữu dữ liệu và người quản lý.
- Mục đích xử lý.
- Phân loại và mức độ nhạy cảm.
- Nguồn và hệ thống ghi nhận.
- Người dùng, dịch vụ và nhà cung cấp được truy cập.
- Khu vực lưu trữ và xử lý.
- Thời hạn lưu giữ.
- Yêu cầu sao lưu, mã hóa và xóa.

Không nên tạo bản sao dữ liệu nhạy cảm trên cloud mà không xác định chủ sở hữu, mục đích và quyền truy cập.

### 8.2. Vị trí và luồng dữ liệu

Tổ chức cần biết dữ liệu được lưu hoặc xử lý ở khu vực nào, có chuyển qua quốc gia hoặc bên thứ ba nào không và dịch vụ nào có thể truy cập. Yêu cầu về vị trí dữ liệu phụ thuộc pháp luật, hợp đồng, loại dữ liệu và hoạt động cụ thể; không nên giả định mọi dữ liệu phải ở một khu vực duy nhất hoặc mọi vùng của một nhà cung cấp đều tương đương.

Sơ đồ luồng dữ liệu nên thể hiện:

- Nguồn dữ liệu.
- Dịch vụ nhận và xử lý.
- Điểm lưu trữ.
- Tích hợp và API.
- Người dùng và nhà cung cấp có quyền.
- Vị trí hoặc vùng liên quan.
- Điểm xuất, chia sẻ hoặc xóa.

### 8.3. Mã hóa và quản lý khóa

Mã hóa khi truyền và khi lưu giúp giảm nguy cơ dữ liệu bị đọc trái phép, nhưng không thay thế phân quyền và quản lý khóa. Cần xác định:

- Dữ liệu và thành phần cần mã hóa.
- Cơ chế và cấu hình mã hóa được chấp thuận.
- Ai có thể sử dụng hoặc quản lý khóa.
- Quy trình tạo, lưu, xoay vòng, thu hồi và phục hồi khóa.
- Phân tách quyền giữa người quản lý dữ liệu và người quản lý khóa khi phù hợp.
- Cách xử lý khi khóa bị lộ hoặc mất.

Một dịch vụ có thể mã hóa dữ liệu theo mặc định nhưng vẫn cho phép người có quyền rộng đọc dữ liệu ở dạng rõ qua ứng dụng. Vì vậy, cần kết hợp mã hóa với IAM, giám sát và kiểm soát truy cập.

### 8.4. Lưu giữ, sao lưu và xóa

Chính sách dữ liệu cần được chuyển thành cấu hình lưu giữ, backup và xóa. Cần xem cả bản sao, snapshot, log, bản xuất và dữ liệu ở nhà cung cấp phụ. Khi hết thời hạn lưu giữ, dữ liệu phải được xử lý theo yêu cầu áp dụng; việc xóa ở hệ thống chính không nhất thiết xóa ngay mọi bản sao lưu.

### 8.5. Chia sẻ và công khai

Quyền chia sẻ công khai hoặc ra ngoài tổ chức cần được kiểm soát chặt. Guardrails có thể ngăn mặc định, yêu cầu phê duyệt hoặc cảnh báo khi dữ liệu nhạy cảm được chia sẻ. Cần rà soát quyền truy cập ở cấp bucket, object, thư mục, database, API và ứng dụng.

## 9. Quản trị mạng và ranh giới tin cậy

Mạng cloud thường được tạo bằng phần mềm và có thể thay đổi nhanh. Tổ chức cần xác định vùng mạng, đường kết nối, luồng được phép và cơ chế giám sát.

### 9.1. Phân đoạn mạng

Phân đoạn giúp giới hạn phạm vi truy cập giữa workload, môi trường và dịch vụ. Có thể tách:

- Mạng quản trị.
- Mạng ứng dụng.
- Mạng dữ liệu.
- Mạng dịch vụ công khai.
- Môi trường development, test và production.
- Kết nối với hệ thống tại chỗ.

Phân đoạn cần dựa trên luồng nghiệp vụ thực tế. Không nên mở toàn bộ kết nối nội bộ chỉ để triển khai nhanh.

### 9.2. Kết nối ra/vào

Quản trị cần xác định:

- Dịch vụ nào được phép truy cập từ Internet.
- Cách kiểm soát inbound và outbound.
- Cơ chế kết nối riêng với hệ thống nội bộ.
- DNS, proxy, gateway và điểm kiểm soát tập trung.
- Quyền quản lý cấu hình mạng.
- Nhật ký lưu lượng và cảnh báo.

Tài nguyên không cần truy cập công khai nên được triển khai trong vùng riêng hoặc qua điểm truy cập có kiểm soát. Quyền mở cổng hoặc thay đổi firewall cần có chủ sở hữu và căn cứ.

### 9.3. Zero Trust

Zero Trust là cách tiếp cận không mặc định tin cậy chỉ vì người dùng hoặc workload nằm trong một mạng nội bộ. Truy cập được đánh giá theo danh tính, thiết bị, ngữ cảnh, trạng thái và chính sách. Cloud governance có thể áp dụng nguyên tắc này bằng xác thực mạnh, quyền tối thiểu, kiểm tra liên tục và phân đoạn.

Zero Trust không phải một sản phẩm đơn lẻ. Cần triển khai theo lộ trình và phù hợp với kiến trúc, danh tính và năng lực giám sát.

## 10. Quản trị cấu hình, workload và nền tảng

Sai cấu hình là nguồn rủi ro phổ biến trong cloud. Tài nguyên có thể được tạo nhanh, sao chép từ template cũ hoặc thay đổi trực tiếp ngoài quy trình. Tổ chức cần chuẩn cấu hình, tự động kiểm tra và quản lý drift.

### 10.1. Baseline cấu hình

Baseline là cấu hình tối thiểu được chấp thuận cho một loại tài nguyên hoặc workload. Có thể bao gồm:

- Phiên bản hệ điều hành và image được hỗ trợ.
- Cấu hình mạng và firewall.
- Danh tính và quyền truy cập.
- Mã hóa và quản lý khóa.
- Logging và giám sát.
- Backup và khả năng phục hồi.
- Quản lý bản vá và lỗ hổng.
- Quản lý secret.
- Gắn nhãn và chủ sở hữu.

Baseline cần có phiên bản, người phê duyệt, phạm vi và chu kỳ rà soát. Không nên sao chép một baseline cho mọi loại workload nếu yêu cầu kỹ thuật khác nhau.

### 10.2. Infrastructure as Code

Infrastructure as Code (IaC) mô tả hạ tầng bằng mã để có thể review, kiểm thử, tái tạo và quản lý phiên bản. IaC hỗ trợ chuẩn hóa nhưng không tự động bảo đảm an toàn. Template có thể chứa quyền quá rộng, secret hoặc cấu hình không phù hợp nếu thiếu kiểm tra.

Quy trình IaC cần:

1. Lưu mã trong kho có kiểm soát truy cập.
2. Review thay đổi và người phê duyệt.
3. Kiểm tra policy, cấu hình và secret trước triển khai.
4. Thử nghiệm trên môi trường phù hợp.
5. Ghi nhận phiên bản và kết quả triển khai.
6. Theo dõi drift giữa mã và tài nguyên thực tế.
7. Có phương án rollback hoặc phục hồi.

### 10.3. Quản lý thay đổi ngoài IaC

Đôi khi cần thay đổi khẩn cấp trực tiếp trên giao diện hoặc CLI. Tổ chức cần ghi nhận người thực hiện, lý do, phạm vi và thời gian; sau đó đồng bộ thay đổi vào mã nguồn chuẩn. Nếu không, lần triển khai IaC tiếp theo có thể ghi đè cấu hình hoặc tạo trạng thái không mong muốn.

### 10.4. Quản lý lỗ hổng và bản vá

Cloud governance cần xác định ai theo dõi lỗ hổng cho từng lớp:

- Hạ tầng vật lý và lớp dịch vụ do nhà cung cấp chịu trách nhiệm.
- Hệ điều hành và middleware trong phạm vi khách hàng quản lý.
- Image, container, thư viện và dependency.
- Ứng dụng và cấu hình workload.
- Dịch vụ quản lý có trách nhiệm chia sẻ theo tài liệu nhà cung cấp.

Cần có quy trình phân loại mức độ, thời hạn xử lý, ngoại lệ, xác minh và báo cáo. Không nên giả định nhà cung cấp vá mọi thành phần chỉ vì dịch vụ được gọi là managed.

## 11. Logging, monitoring và cloud security posture

Tổ chức cần có khả năng quan sát hoạt động và cấu hình cloud trên phạm vi được quản trị. Nếu log nằm rải rác trong từng tài khoản hoặc bị người quản trị workload xóa, việc điều tra và chứng minh kiểm soát sẽ khó khăn.

### 11.1. Logging nền

Nhật ký nên bao gồm:

- Đăng nhập và thay đổi danh tính.
- Hoạt động quản trị và thay đổi policy.
- Tạo, sửa, xóa tài nguyên.
- Truy cập dữ liệu quan trọng.
- Thay đổi mạng và quyền chia sẻ.
- Hoạt động khóa, secret và chứng thư.
- Sự kiện bảo mật và cảnh báo.
- Hoạt động triển khai và thay đổi IaC.

Không phải mọi log đều cần cùng thời hạn hoặc mức chi tiết. Cần xác định mục đích, nguồn, chủ sở hữu, thời gian lưu, quyền truy cập và yêu cầu bảo vệ.

### 11.2. Tập trung và bảo vệ log

Log quan trọng nên được chuyển đến vùng lưu trữ hoặc hệ thống giám sát được kiểm soát độc lập với workload. Cần bảo vệ khỏi sửa/xóa trái phép, đồng bộ thời gian và giới hạn quyền quản trị. Với log chứa dữ liệu nhạy cảm, cần cân nhắc giảm thiểu hoặc che thông tin không cần thiết.

### 11.3. Cloud Security Posture Management

Cloud Security Posture Management (CSPM) là nhóm năng lực hoặc công cụ giúp phát hiện sai cấu hình và rủi ro posture trên môi trường cloud. Công cụ có thể kiểm tra quyền công khai, mã hóa, logging, policy, tài nguyên không có owner hoặc cấu hình mạng.

CSPM hỗ trợ phát hiện nhưng không thay thế governance. Tổ chức vẫn cần:

- Xác định tiêu chí và mức độ nghiêm trọng.
- Gán chủ sở hữu tài nguyên.
- Phân loại false positive và ngoại lệ.
- Ưu tiên xử lý theo tác động.
- Xác minh hành động khắc phục.
- Theo dõi xu hướng và tái diễn.

### 11.4. Cloud-native detection và SIEM

Các dịch vụ phát hiện cloud-native có thể tạo cảnh báo theo hành vi và cấu hình. Tổ chức có thể chuyển sự kiện quan trọng đến SIEM hoặc nền tảng giám sát tập trung. Cần kiểm tra phạm vi log, độ trễ, chất lượng cảnh báo và khả năng xử lý sự cố.

## 12. Quản trị tuân thủ và yêu cầu pháp lý

Cloud governance cần chuyển nghĩa vụ pháp lý, quy định ngành, hợp đồng và tiêu chuẩn thành kiểm soát có thể thực hiện trong môi trường cloud.

### 12.1. Xác định yêu cầu áp dụng

Đánh giá:

- Pháp nhân và địa điểm hoạt động.
- Loại dữ liệu và chủ thể dữ liệu.
- Vai trò của tổ chức trong xử lý dữ liệu.
- Dịch vụ và ngành nghề chịu quản lý.
- Khu vực lưu trữ và chuyển dữ liệu.
- Hợp đồng khách hàng và nhà cung cấp.
- Yêu cầu về lưu giữ, báo cáo, kiểm toán và phục hồi.

Không nên chọn một vùng cloud chỉ dựa trên vị trí địa lý mà chưa kiểm tra dịch vụ, bản sao, log, backup, hỗ trợ và nhà cung cấp phụ có thể xử lý dữ liệu ở đâu.

### 12.2. Ánh xạ yêu cầu vào kiểm soát cloud

| Yêu cầu | Kiểm soát cloud có thể hỗ trợ | Bằng chứng |
|---|---|---|
| Giới hạn truy cập dữ liệu | IAM, RBAC/ABAC, access review | Chính sách, quyền hiệu lực, nhật ký và kết quả rà soát |
| Bảo vệ dữ liệu | Mã hóa, quản lý khóa, phân loại và hạn chế chia sẻ | Cấu hình, hồ sơ khóa, sơ đồ dữ liệu |
| Lưu giữ hồ sơ | Lifecycle policy, log retention và backup | Cấu hình lưu giữ, báo cáo và nhật ký |
| Theo dõi hoạt động | Audit log, monitoring và cảnh báo | Cấu hình log, cảnh báo thử nghiệm và hồ sơ xử lý |
| Quản lý nhà cung cấp | Due diligence, hợp đồng và báo cáo đảm bảo | Đánh giá, hợp đồng, chứng nhận và phát hiện |
| Khả năng phục hồi | Backup, replication, failover và diễn tập | Kế hoạch, kết quả thử khôi phục và RTO/RPO |
| Quản lý thay đổi | IaC, approval workflow và change log | Pull request, phê duyệt và lịch sử triển khai |

Một kiểm soát có thể hỗ trợ nhiều nghĩa vụ; một nghĩa vụ có thể cần nhiều kiểm soát. Cần ghi rõ phạm vi và bằng chứng thay vì chỉ đánh dấu một yêu cầu là đáp ứng vì đã bật một tính năng cloud.

### 12.3. Bằng chứng tuân thủ

Bằng chứng có thể gồm:

- Chính sách cloud và tiêu chuẩn cấu hình.
- Báo cáo cấu hình và posture.
- Nhật ký quản trị và truy cập.
- Kết quả rà soát quyền.
- Sơ đồ kiến trúc và luồng dữ liệu.
- Hồ sơ thẩm định nhà cung cấp.
- Báo cáo kiểm toán hoặc chứng nhận có phạm vi phù hợp.
- Kết quả kiểm thử backup và recovery.
- Hồ sơ ngoại lệ, phê duyệt và khắc phục.

Bằng chứng cần xác định nguồn, thời gian, phạm vi, người tạo và tính toàn vẹn. Báo cáo tổng quan của nhà cung cấp không tự động chứng minh workload cụ thể của khách hàng được cấu hình đúng.

## 13. Quản trị khả năng phục hồi và liên tục dịch vụ

Cloud có nhiều dịch vụ dự phòng và khả năng mở rộng, nhưng không tự động bảo đảm tính liên tục. Tổ chức cần thiết kế khả năng phục hồi theo tác động nghiệp vụ, phụ thuộc và mức rủi ro.

### 13.1. Phân loại dịch vụ

Xác định dịch vụ trọng yếu, dữ liệu quan trọng, phụ thuộc bên ngoài và thời gian gián đoạn có thể chịu. Kết quả phân tích tác động kinh doanh giúp đặt mục tiêu RTO và RPO.

### 13.2. Backup và restore

Chính sách backup cần xác định:

- Dữ liệu và cấu hình cần sao lưu.
- Tần suất và thời gian lưu.
- Vị trí và mức độ tách biệt của bản sao.
- Mã hóa và quyền truy cập.
- Bảo vệ khỏi xóa hoặc sửa trái phép.
- Cách kiểm tra tính toàn vẹn.
- Tần suất thử khôi phục.
- Trách nhiệm của nhà cung cấp và khách hàng.

Một dịch vụ managed có thể cung cấp backup tự động, nhưng khách hàng cần kiểm tra phạm vi, cấu hình, thời gian lưu và khả năng khôi phục theo nhu cầu.

### 13.3. Multi-zone và multi-region

Triển khai đa vùng hoặc đa khu vực có thể tăng khả năng sẵn sàng nhưng cũng làm tăng chi phí và độ phức tạp. Cần đánh giá:

- Loại sự cố mà phương án dự phòng xử lý.
- Độ trễ và tính nhất quán dữ liệu.
- Khả năng chuyển đổi và quay lại.
- Phụ thuộc dịch vụ vùng khác.
- Vị trí dữ liệu và yêu cầu pháp lý.
- Năng lực vận hành và kiểm thử.

Không phải mọi workload đều cần multi-region. Lựa chọn cần dựa trên tác động, mục tiêu phục hồi và chi phí.

### 13.4. Diễn tập và xác minh

Kế hoạch phục hồi cần được kiểm thử. Có thể thực hiện tabletop, thử khôi phục dữ liệu, failover có kiểm soát hoặc diễn tập end-to-end. Kết quả cần ghi thời gian thực tế, điểm không đạt, chủ sở hữu và hành động cải tiến.

## 14. Quản trị chi phí và FinOps

Chi phí cloud có thể tăng nhanh do tài nguyên được cấp tự phục vụ, lưu trữ tăng, lưu lượng mạng, dịch vụ quản lý và môi trường thử nghiệm tồn tại lâu hơn dự kiến. Quản trị chi phí là một phần của governance vì tài nguyên không có chủ sở hữu hoặc không được theo dõi cũng làm giảm khả năng quản lý rủi ro.

### 14.1. Các nguyên tắc

- Mỗi tài nguyên cần có owner và mục đích.
- Gắn nhãn theo ứng dụng, môi trường, đơn vị và cost center.
- Thiết lập ngân sách và cảnh báo.
- Theo dõi mức sử dụng và tài nguyên nhàn rỗi.
- Phân tích chi phí theo sản phẩm và đơn vị.
- Xác định trách nhiệm phê duyệt dịch vụ có chi phí cao.
- Xem xét tác động chi phí khi thiết kế dự phòng và logging.

### 14.2. FinOps

FinOps là cách phối hợp giữa kỹ thuật, tài chính và nghiệp vụ để hiểu, phân bổ và tối ưu chi phí cloud. FinOps không chỉ là giảm hóa đơn; nó giúp tổ chức cân bằng chi phí, tốc độ, hiệu năng và rủi ro.

### 14.3. Kiểm soát chi phí không làm suy yếu bảo mật

Không nên tắt log, backup, mã hóa hoặc giám sát quan trọng chỉ để giảm chi phí mà chưa đánh giá tác động. Tổ chức có thể tối ưu bằng cách điều chỉnh mức lưu log, phân tầng lưu trữ, quyền truy cập, lịch chạy môi trường thử nghiệm hoặc kiến trúc, nhưng phải giữ yêu cầu bảo mật và tuân thủ.

## 15. Quản lý nhà cung cấp và dịch vụ cloud

Nhà cung cấp cloud là bên thứ ba quan trọng. Trước khi sử dụng, tổ chức cần đánh giá dịch vụ, phạm vi trách nhiệm, dữ liệu, khu vực, phụ thuộc và khả năng hỗ trợ.

### 15.1. Thẩm định trước lựa chọn

Nội dung cần xem xét:

- Pháp nhân và phạm vi dịch vụ.
- Chứng nhận và báo cáo đảm bảo.
- Mô hình shared responsibility.
- Vị trí xử lý và lưu trữ dữ liệu.
- Quản lý nhân sự và quyền hỗ trợ.
- Thông báo sự cố và phối hợp ứng phó.
- Nhà cung cấp phụ và chuỗi cung ứng.
- Backup, recovery và khả năng liên tục.
- Quyền kiểm tra và xử lý phát hiện.
- Chấm dứt, xuất và xóa dữ liệu.

### 15.2. Hợp đồng và SLA

Hợp đồng cần xác định phạm vi dịch vụ, dữ liệu, quyền truy cập, trách nhiệm bảo mật, thông báo sự cố, mức dịch vụ, hỗ trợ, quyền kiểm tra, nhà cung cấp phụ và kế hoạch thoát. SLA cần phân biệt mức sẵn sàng, thời gian phản hồi, thời gian khắc phục và các ngoại lệ.

### 15.3. Giám sát liên tục

Trong thời gian sử dụng, tổ chức cần theo dõi thay đổi dịch vụ, sự cố, chứng nhận, báo cáo đảm bảo, hiệu suất, chi phí và hành động khắc phục. Đánh giá lại khi có thay đổi về khu vực, tính năng, dữ liệu, nhà cung cấp phụ hoặc mô hình trách nhiệm.

## 16. Quản lý thay đổi và ngoại lệ

Cloud thay đổi liên tục. Một thay đổi có thể được thực hiện qua console, API, IaC, pipeline hoặc nhà cung cấp. Governance cần xác định cách đánh giá tác động, phê duyệt và ghi nhận.

### 16.1. Phân loại thay đổi

- Thay đổi chuẩn đã có mẫu và rủi ro thấp.
- Thay đổi thông thường cần đánh giá và phê duyệt.
- Thay đổi khẩn cấp để xử lý sự cố hoặc lỗ hổng.
- Thay đổi nền tảng ảnh hưởng nhiều workload.
- Thay đổi dịch vụ hoặc điều khoản từ nhà cung cấp.

### 16.2. Quy trình thay đổi

1. Ghi nhận mục tiêu, phạm vi và lý do.
2. Xác định tài nguyên, dữ liệu và dịch vụ phụ thuộc.
3. Đánh giá tác động bảo mật, tuân thủ, sẵn sàng và chi phí.
4. Xác định kế hoạch kiểm thử, triển khai và rollback.
5. Phê duyệt theo thẩm quyền.
6. Thực hiện trong cửa sổ hoặc quy trình phù hợp.
7. Xác minh cấu hình, chức năng và giám sát.
8. Cập nhật tài liệu, IaC và hồ sơ tài sản.

### 16.3. Quản lý ngoại lệ

Ngoại lệ có thể cần thiết khi một workload chưa thể đáp ứng ngay guardrail chuẩn. Hồ sơ cần ghi:

- Guardrail hoặc yêu cầu chưa đáp ứng.
- Lý do và phạm vi.
- Rủi ro và tác động.
- Biện pháp bù trừ.
- Người sở hữu và người phê duyệt.
- Thời hạn hết hiệu lực.
- Điều kiện đánh giá lại.
- Kế hoạch khắc phục lâu dài.

Ngoại lệ không được dùng để miễn trừ nghĩa vụ bắt buộc. Nếu yêu cầu pháp lý hoặc hợp đồng không cho phép sai lệch, cần tìm phương án đáp ứng hoặc không triển khai dịch vụ trong phạm vi đó.

## 17. Quản lý sự cố an toàn thông tin trên cloud

Sự cố cloud có thể liên quan đến tài khoản bị chiếm đoạt, sai cấu hình, lộ secret, truy cập dữ liệu, lỗ hổng workload hoặc sự cố từ nhà cung cấp. Quy trình ứng phó cần bao phủ cả phần tổ chức kiểm soát và phần nhà cung cấp chịu trách nhiệm.

### 17.1. Chuẩn bị

- Xác định đầu mối cloud provider và kênh hỗ trợ khẩn cấp.
- Bảo đảm log và audit trail được thu thập tập trung.
- Xác định quyền cô lập tài nguyên, thu hồi token và khóa.
- Duy trì danh sách tài khoản khẩn cấp và quy trình phê duyệt.
- Xác định dịch vụ, dữ liệu và khách hàng có thể bị ảnh hưởng.
- Làm rõ nghĩa vụ thông báo theo luật và hợp đồng.
- Diễn tập tình huống mất tài khoản quản trị hoặc lộ dữ liệu.

### 17.2. Xử lý

1. Xác minh cảnh báo và phạm vi ảnh hưởng.
2. Kích hoạt quy trình ứng phó và chỉ định người chỉ huy.
3. Bảo toàn log, snapshot và bằng chứng.
4. Cô lập workload hoặc thu hồi quyền khi cần.
5. Phối hợp nhà cung cấp nếu sự cố thuộc lớp dịch vụ của họ.
6. Xác định dữ liệu, dịch vụ và nghĩa vụ bị ảnh hưởng.
7. Khắc phục nguyên nhân, thay khóa và tái cấu hình.
8. Phục hồi dịch vụ từ trạng thái đáng tin cậy.
9. Thực hiện thông báo theo yêu cầu áp dụng.
10. Đánh giá sau sự cố và cập nhật guardrails.

### 17.3. Phân biệt sự cố của nhà cung cấp và sự cố của khách hàng

Sự cố tại hạ tầng nhà cung cấp có thể ảnh hưởng nhiều khách hàng; sự cố do cấu hình IAM hoặc dữ liệu của một khách hàng có thể thuộc trách nhiệm khách hàng. Trong thực tế, sự cố có thể liên quan cả hai bên. Cần dựa vào log, thông tin nhà cung cấp, hợp đồng và điều tra để xác định phạm vi và trách nhiệm, không suy đoán chỉ từ việc dịch vụ cloud gặp lỗi.

## 18. Chỉ số và báo cáo cloud governance

Chỉ số giúp lãnh đạo biết môi trường cloud có được quản trị theo chính sách và mức rủi ro chấp nhận hay không. Cần kết hợp bảo mật, tuân thủ, vận hành, chi phí và trải nghiệm triển khai.

| Chỉ số | Ý nghĩa | Lưu ý |
|---|---|---|
| Tỷ lệ tài nguyên có owner | Mức độ truy vết trách nhiệm | Cần xác minh owner còn hợp lệ |
| Tỷ lệ workload trong landing zone chuẩn | Mức áp dụng nền tảng được quản trị | Cần xác định ngoại lệ và phạm vi |
| Số cấu hình nghiêm trọng chưa khắc phục | Rủi ro posture tồn đọng | Theo dõi tuổi, mức độ và chủ sở hữu |
| Tỷ lệ quyền đặc quyền được rà soát | Hiệu quả quản trị IAM | Bao gồm danh tính workload khi phù hợp |
| Tỷ lệ tài khoản bật audit logging | Mức bao phủ giám sát | Kiểm tra log có được chuyển và bảo vệ |
| Tỷ lệ backup được thử khôi phục | Khả năng phục hồi thực tế | Không chỉ dựa trên trạng thái backup |
| Số ngoại lệ quá hạn | Rủi ro sai lệch chính sách tồn đọng | Theo dõi biện pháp bù trừ |
| Tỷ lệ thay đổi được quản lý qua pipeline | Mức chuẩn hóa và truy vết | Có thể cần ghi nhận thay đổi khẩn cấp |
| Chi phí không gắn owner | Mức thiếu trách nhiệm tài chính | Cần đối chiếu tài nguyên và mã phân bổ |
| Thời gian xử lý phát hiện | Tốc độ khắc phục | Phân nhóm theo mức độ và nguồn |

Không nên chỉ báo cáo một điểm posture tổng hợp. Cần cho biết phạm vi đo, nguồn dữ liệu, xu hướng, ngoại lệ và vấn đề nghiêm trọng. Một tỷ lệ tuân thủ cao có thể che khuất một tài nguyên công khai chứa dữ liệu nhạy cảm.

## 19. Ví dụ thực hành: xây governance cho nền tảng cloud doanh nghiệp

Một doanh nghiệp muốn chuyển hệ thống quản lý khách hàng và phân tích dữ liệu lên cloud. Nhiều nhóm sản phẩm cần tự tạo môi trường để phát triển, kiểm thử và triển khai. Dữ liệu bao gồm thông tin khách hàng, lịch sử giao dịch và báo cáo nội bộ. Một số dịch vụ được cung cấp bởi nhà cung cấp SaaS và nền tảng quản lý.

### 19.1. Xác định mục tiêu và rủi ro

Tổ chức đặt mục tiêu:

- Cho phép nhóm sản phẩm triển khai nhanh qua nền tảng tự phục vụ.
- Bảo vệ dữ liệu khách hàng và giới hạn truy cập.
- Duy trì log và bằng chứng tập trung.
- Kiểm soát vị trí xử lý và nhà cung cấp.
- Đảm bảo backup, recovery và khả năng vận hành.
- Phân bổ chi phí theo sản phẩm.

Rủi ro chính gồm tài khoản quản trị bị chiếm đoạt, dữ liệu bị chia sẻ công khai, môi trường thử nghiệm chứa dữ liệu thật, log bị thiếu, tài nguyên không có owner và chi phí tăng không kiểm soát.

### 19.2. Thiết kế landing zone

Nhóm nền tảng xây dựng:

- Tài khoản quản trị tổ chức tách khỏi workload.
- Vùng security tập trung log và công cụ giám sát.
- Vùng network quản lý kết nối và phân đoạn.
- Các môi trường dev, test và production tách biệt.
- Liên kết danh tính doanh nghiệp và MFA.
- Mẫu IaC có kiểm tra policy.
- Dịch vụ backup, quản lý khóa và secret.
- Nhãn bắt buộc cho tài nguyên.

### 19.3. Guardrails

Một số quy tắc nền:

| Guardrail | Cách kiểm soát | Bằng chứng |
|---|---|---|
| MFA cho quản trị | Policy danh tính và kiểm tra truy cập | Báo cáo cấu hình và log đăng nhập |
| Không lưu dữ liệu nhạy cảm công khai | Policy chặn và CSPM cảnh báo | Báo cáo posture và sự kiện vi phạm |
| Tài nguyên phải có owner | Policy nhãn và báo cáo tài nguyên thiếu nhãn | Danh sách tài nguyên và owner |
| Bật audit log | Template nền và giám sát cấu hình | Cấu hình log và kiểm tra tập trung |
| Backup workload trọng yếu | Mẫu triển khai và lịch backup | Báo cáo backup và kết quả restore |
| Quyền đặc quyền có thời hạn | Quy trình phê duyệt và cấp quyền theo phiên | Hồ sơ phê duyệt và nhật ký quyền |

### 19.4. Mô hình vận hành

Nhóm platform chịu trách nhiệm landing zone, guardrails và dịch vụ nền. Nhóm sản phẩm chịu trách nhiệm dữ liệu, cấu hình workload và khắc phục phát hiện trong phạm vi. An toàn thông tin xác định tiêu chuẩn và theo dõi rủi ro. Data governance quản lý phân loại và chủ sở hữu dữ liệu. FinOps theo dõi chi phí. Governance board phê duyệt chính sách và ngoại lệ lớn.

### 19.5. Theo dõi và cải tiến

Sau khi triển khai, tổ chức theo dõi tài nguyên thiếu owner, cấu hình công khai, quyền đặc quyền, độ bao phủ log, kết quả backup và ngoại lệ. Một phát hiện lặp lại có thể cho thấy template hoặc guardrail chưa đủ rõ; khi đó cần cải tiến nền tảng thay vì chỉ yêu cầu từng nhóm sửa thủ công.

## 20. Những lỗi thường gặp khi quản trị cloud

| Lỗi | Hệ quả | Cách hạn chế |
|---|---|---|
| Nghĩ nhà cung cấp chịu trách nhiệm toàn bộ | Bỏ sót IAM, dữ liệu và cấu hình của khách hàng | Duy trì shared responsibility theo từng dịch vụ |
| Không có landing zone chuẩn | Môi trường phân mảnh và khó giám sát | Xây nền tảng và mẫu triển khai dùng chung |
| Dùng tài khoản quản trị chung | Khó truy trách nhiệm và tăng rủi ro chiếm đoạt | Danh tính cá nhân, MFA và quyền theo thời gian |
| Cấp quyền rộng để tiện vận hành | Tăng phạm vi ảnh hưởng khi tài khoản bị lạm dụng | Least privilege và rà soát quyền |
| Không kiểm soát dữ liệu và khu vực | Có thể vi phạm nghĩa vụ hoặc hợp đồng | Phân loại, mapping luồng và policy vị trí |
| Chỉ dựa vào CSPM | Bỏ qua ngữ cảnh, trách nhiệm và xử lý phát hiện | Kết hợp policy, owner, quy trình và xác minh |
| Không quản lý IaC và thay đổi trực tiếp | Cấu hình drift, khó tái tạo | Quản lý phiên bản và đồng bộ thay đổi |
| Không kiểm tra backup | Không thể phục hồi khi cần | Thử restore và đo RTO/RPO |
| Tắt logging để giảm chi phí | Mất khả năng phát hiện và điều tra | Tối ưu retention và phân tầng lưu trữ có kiểm soát |
| Ngoại lệ không có thời hạn | Sai lệch chính sách tồn tại lâu dài | Gán owner, hết hạn và tái phê duyệt |
| Không gắn owner và nhãn | Khó phân bổ chi phí và xử lý tài nguyên | Guardrail bắt buộc metadata |
| Không đánh giá nhà cung cấp phụ | Bỏ sót rủi ro chuỗi cung ứng | Thẩm định và giám sát bên phụ có ý nghĩa |

## 21. Quy trình thực hành xây dựng cloud governance

Có thể áp dụng lộ trình sau:

1. **Đánh giá hiện trạng:** lập danh mục nhà cung cấp, tài khoản, workload, dữ liệu, kết nối và chi phí.
2. **Xác định mục tiêu và khẩu vị rủi ro:** thống nhất yêu cầu bảo mật, tuân thủ, phục hồi và tốc độ triển khai.
3. **Phân định trách nhiệm:** xây mô hình shared responsibility và RACI.
4. **Thiết kế cấu trúc:** xác định tổ chức tài khoản, môi trường, mạng và vùng dữ liệu.
5. **Xây landing zone:** triển khai danh tính, logging, network, policy, backup và dịch vụ nền.
6. **Ban hành guardrails:** xác định quy tắc preventive, detective, corrective và quy trình ngoại lệ.
7. **Tích hợp vào pipeline:** áp dụng IaC, policy as code, review và kiểm thử.
8. **Thiết lập giám sát:** theo dõi posture, IAM, dữ liệu, sự cố, chi phí và tuân thủ.
9. **Quản lý vòng đời:** vận hành, thay đổi, đánh giá nhà cung cấp, recovery và chấm dứt.
10. **Đo lường và cải tiến:** báo cáo chỉ số, xử lý phát hiện và cập nhật chính sách.

## 22. Mẫu hồ sơ cloud governance

Một hồ sơ quản trị cloud cho một workload có thể ghi:

```text
CLOUD_WORKLOAD_ID:
APPLICATION / SERVICE:
BUSINESS_OWNER:
TECHNICAL_OWNER:
CLOUD_PROVIDER:
SERVICE_MODEL: IaaS / PaaS / SaaS
DEPLOYMENT_MODEL: Public / Private / Hybrid / Multi-cloud
ACCOUNT / SUBSCRIPTION / PROJECT:
ENVIRONMENT:
DATA_CLASSIFICATION:
DATA_LOCATION:
DATA_FLOWS:
THIRD_PARTIES / SUBPROCESSORS:
SHARED_RESPONSIBILITY_REFERENCE:
IDENTITIES_AND_ACCESS:
NETWORK_BOUNDARIES:
ENCRYPTION_AND_KEY_MANAGEMENT:
LOGGING_AND_MONITORING:
BACKUP_AND_RECOVERY:
COMPLIANCE_REQUIREMENTS:
GUARDRAILS_APPLIED:
OPEN_FINDINGS:
EXCEPTIONS_AND_EXPIRY:
COST_CENTER / BUDGET:
CHANGE_AND_RELEASE_PROCESS:
INCIDENT_CONTACTS:
LAST_REVIEW_DATE:
NEXT_REVIEW_DATE:
EVIDENCE_REFERENCES:
```

Mẫu này cần được điều chỉnh theo nền tảng và chính sách tổ chức. Không lưu secret, mật khẩu, khóa riêng hoặc thông tin xác thực trong hồ sơ. Tham chiếu đến kho bí mật được kiểm soát nếu cần.

## 23. Danh sách kiểm tra cloud governance

Trước khi triển khai workload:

- Có chủ sở hữu nghiệp vụ và kỹ thuật không?
- Dịch vụ và mô hình shared responsibility đã được xác định chưa?
- Dữ liệu đã được phân loại và có vị trí xử lý rõ chưa?
- Workload có nằm trong landing zone được quản trị không?
- Danh tính và quyền đã theo least privilege chưa?
- Mạng, mã hóa và quản lý khóa đã được thiết kế chưa?
- Logging, monitoring và cảnh báo đã sẵn sàng chưa?
- Backup, recovery và mục tiêu RTO/RPO đã được xác định chưa?
- Nhà cung cấp và bên phụ đã được đánh giá chưa?
- Guardrails, ngân sách và nhãn tài nguyên đã được áp dụng chưa?

Trong vận hành:

- Quyền và tài khoản đặc quyền có được rà soát không?
- Cấu hình có được theo dõi và xử lý drift không?
- Log có được tập trung và bảo vệ không?
- Phát hiện posture có owner và thời hạn không?
- Backup có được thử khôi phục không?
- Ngoại lệ có thời hạn và biện pháp bù trừ không?
- Thay đổi có được đánh giá và ghi nhận không?
- Chi phí và tài nguyên không sử dụng có được xem xét không?

Khi chấm dứt:

- Dữ liệu đã được xuất, trả hoặc xóa theo yêu cầu chưa?
- Quyền, token, khóa và kết nối đã được thu hồi chưa?
- Bằng chứng xóa hoặc chuyển giao đã được lưu chưa?
- Tài nguyên và chi phí đã được đóng chưa?
- Phụ thuộc và tài liệu vận hành đã được cập nhật chưa?

## 24. Tự kiểm tra

### Câu hỏi 1

Một doanh nghiệp sử dụng dịch vụ SaaS và cho rằng nhà cung cấp chịu trách nhiệm bảo mật toàn bộ. Vì sao cách hiểu này chưa đầy đủ?

**Gợi ý:** nhà cung cấp vận hành ứng dụng nhưng tổ chức vẫn phải quản lý danh tính người dùng, MFA, cấu hình chia sẻ, dữ liệu nhập lên, tích hợp, phân quyền và quy trình thu hồi khi nhân viên rời tổ chức. Cần kiểm tra shared responsibility theo dịch vụ cụ thể.

### Câu hỏi 2

Vì sao landing zone nên tách vùng quản trị và vùng workload?

**Gợi ý:** tách biệt giúp giới hạn quyền, giảm nguy cơ workload tự thay đổi kiểm soát nền tảng, tập trung logging và tạo ranh giới ảnh hưởng. Cấu trúc cần phù hợp nền tảng và cách tổ chức vận hành.

### Câu hỏi 3

Một bucket lưu trữ đã bật mã hóa nhưng được cấu hình công khai. Có thể kết luận dữ liệu đã được bảo vệ không?

**Gợi ý:** không. Mã hóa không thay thế kiểm soát truy cập. Cần xem ai có thể truy cập, quyền công khai, quản lý khóa, log và loại dữ liệu. Guardrail cần phát hiện hoặc ngăn chia sẻ công khai trái phép.

### Câu hỏi 4

Một tổ chức triển khai multi-region để tăng sẵn sàng. Vì sao vẫn cần kiểm thử recovery?

**Gợi ý:** đa vùng không tự động bảo đảm dữ liệu nhất quán, chuyển đổi đúng hoặc đáp ứng RTO/RPO. Cần kiểm tra phụ thuộc, độ trễ, quyền, cấu hình, khả năng failover và failback.

### Câu hỏi 5

Một policy as code mới chặn việc tạo tài nguyên ở vùng không được phép nhưng đồng thời chặn một workload hợp lệ. Nhóm nên xử lý thế nào?

**Gợi ý:** ghi nhận tác động, xác định điều kiện và phạm vi, kiểm tra logic policy, dùng quy trình thay đổi để sửa và thử nghiệm lại. Nếu cần ngoại lệ tạm thời, phải có chủ sở hữu, biện pháp bù trừ và ngày hết hạn.

### Bài tập thực hành

Chọn một dịch vụ cloud giả định như nền tảng lưu trữ khách hàng, ứng dụng quản lý nhân sự hoặc kho dữ liệu phân tích. Hãy thiết kế mô hình cloud governance ở mức cơ bản:

| Nội dung | Yêu cầu |
|---|---|
| Bối cảnh | Nêu mục tiêu, dữ liệu, người dùng và mức quan trọng |
| Mô hình cloud | Chọn IaaS/PaaS/SaaS và public/private/hybrid/multi-cloud |
| Shared responsibility | Phân định ít nhất năm trách nhiệm giữa nhà cung cấp và tổ chức |
| Landing zone | Mô tả cấu trúc tài khoản, môi trường, mạng và dịch vụ nền |
| Guardrails | Đề xuất ít nhất sáu quy tắc preventive/detective |
| IAM và dữ liệu | Xác định danh tính, quyền, phân loại, vị trí và mã hóa |
| Logging và recovery | Xác định log, giám sát, backup, RTO/RPO và kiểm thử |
| Vai trò | Lập RACI cho platform, security, workload owner và FinOps |
| Ngoại lệ | Tạo một tình huống ngoại lệ với owner, thời hạn và biện pháp bù trừ |
| Chỉ số | Chọn chỉ số bảo mật, tuân thủ, vận hành và chi phí |

Sau khi hoàn thành, hãy kiểm tra liệu một nhóm sản phẩm mới có thể biết cách yêu cầu môi trường, triển khai workload, đáp ứng guardrails, xin ngoại lệ và chứng minh việc tuân thủ hay không. Nếu phải hỏi một cá nhân để hiểu trách nhiệm hoặc tìm bằng chứng, mô hình quản trị cần được làm rõ thêm.

## Ghi nhớ

Cloud governance là hệ thống chính sách, vai trò, cấu trúc và kiểm soát giúp tổ chức sử dụng cloud phù hợp với mục tiêu, rủi ro, nghĩa vụ và ngân sách. Trách nhiệm được chia sẻ theo mô hình dịch vụ; tổ chức vẫn phải quản lý danh tính, dữ liệu, cấu hình và cách sử dụng cloud trong phạm vi của mình. Landing zone, guardrails, policy as code và mô hình vận hành rõ ràng giúp chuẩn hóa triển khai. Quản trị cần bao phủ IAM, dữ liệu, mạng, cấu hình, logging, tuân thủ, phục hồi, nhà cung cấp, chi phí và thay đổi. Mọi workload cần có chủ sở hữu, bằng chứng và cơ chế đánh giá lại trong suốt vòng đời.
