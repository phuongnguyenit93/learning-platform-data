# Cloud risk assessment

Trong chương **Cloud và platform governance**, đánh giá rủi ro cloud là quá trình nhận diện tài sản, dữ liệu, dịch vụ, phụ thuộc và mối đe dọa trong môi trường điện toán đám mây; phân tích khả năng xảy ra và tác động; đánh giá hiệu lực kiểm soát; sau đó quyết định cách xử lý và theo dõi rủi ro còn lại. Phạm vi đánh giá cần phản ánh mô hình dịch vụ, kiến trúc triển khai, trách nhiệm giữa nhà cung cấp và khách hàng, cũng như cách tổ chức thực sự cấu hình và vận hành cloud.

Trong module **SECURITY_GOVERNANCE_RISK**, cloud risk assessment kết nối quản trị rủi ro, quản trị tài sản, bảo vệ dữ liệu, quản lý nhà cung cấp, tuân thủ, vận hành và liên tục kinh doanh. Việc sử dụng một nền tảng cloud có thể chuyển một số trách nhiệm hạ tầng cho nhà cung cấp, nhưng tổ chức vẫn phải kiểm soát các quyết định về danh tính, cấu hình, dữ liệu, workload, ứng dụng, kết nối và cách sử dụng dịch vụ. Đánh giá cần chỉ ra rõ rủi ro nằm ở lớp nào, ai có khả năng kiểm soát, bằng chứng nào hỗ trợ kết luận và điều kiện nào phải đáp ứng trước khi triển khai hoặc tiếp tục sử dụng dịch vụ.

## 1. Cloud risk assessment là gì?

**Cloud risk assessment (đánh giá rủi ro cloud)** là hoạt động xác định và đánh giá các tình huống có thể làm ảnh hưởng đến tính bảo mật, toàn vẹn, sẵn sàng, quyền riêng tư, tuân thủ hoặc khả năng vận hành của tài sản và dịch vụ được triển khai hoặc phụ thuộc vào cloud.

Đánh giá có thể áp dụng cho:
- Một dịch vụ cloud mới trước khi mua hoặc triển khai.
- Một workload, ứng dụng hoặc dữ liệu được chuyển lên cloud.
- Một thay đổi kiến trúc, vùng triển khai hoặc mô hình dịch vụ.
- Một tài khoản, subscription, project hoặc tenant cloud.
- Một nền tảng cloud dùng chung cho nhiều đơn vị.
- Một nhà cung cấp hoặc dịch vụ cloud trọng yếu.
- Một sự cố, phát hiện audit hoặc thay đổi trong môi trường.
- Một kế hoạch mở rộng, gia hạn, chuyển đổi hoặc kết thúc dịch vụ.

Cloud risk assessment không chỉ là đọc chứng nhận của nhà cung cấp hoặc hoàn thành bảng hỏi bảo mật. Nó cần đánh giá cả rủi ro từ nhà cung cấp lẫn rủi ro do cách tổ chức lựa chọn, cấu hình, tích hợp và vận hành dịch vụ. Một nhà cung cấp có kiểm soát hạ tầng tốt vẫn có thể bị sử dụng sai cấu hình; ngược lại, cấu hình nội bộ đúng không loại bỏ được mọi rủi ro từ nền tảng và chuỗi cung ứng của nhà cung cấp.

## 2. Vì sao môi trường cloud cần cách đánh giá phù hợp?

Cloud có những đặc điểm làm thay đổi cách tổ chức quản lý rủi ro:

- **Trách nhiệm dùng chung:** nhà cung cấp và khách hàng kiểm soát các lớp khác nhau.
- **Cấu hình thay đổi nhanh:** tài nguyên có thể được tạo, sửa hoặc xóa bằng API, console và Infrastructure as Code.
- **Tài nguyên động:** workload, container, địa chỉ mạng và danh tính có thể thay đổi liên tục.
- **Dịch vụ phụ thuộc:** một ứng dụng có thể dùng nhiều dịch vụ nền tảng, nhà cung cấp và vùng triển khai.
- **Phạm vi đa địa điểm:** dữ liệu, bản sao lưu, log và hoạt động hỗ trợ có thể nằm ở nhiều vùng hoặc quốc gia.
- **Quản trị qua danh tính:** quyền của người dùng, workload và tài khoản dịch vụ có thể tác động đến nhiều tài nguyên.
- **Tính đa thuê (multi-tenancy):** nhiều khách hàng dùng chung hạ tầng vật lý hoặc lớp dịch vụ.
- **Tự động hóa:** một thay đổi cấu hình có thể tác động đồng thời đến nhiều môi trường.
- **Khó quan sát xuyên lớp:** khách hàng không phải lúc nào cũng truy cập được log hoặc bằng chứng của lớp hạ tầng do nhà cung cấp quản lý.
- **Phụ thuộc nhà cung cấp:** API, định dạng dữ liệu và dịch vụ đặc thù có thể làm tăng chi phí chuyển đổi.

Do đó, đánh giá cần theo kiến trúc, luồng dữ liệu và ranh giới trách nhiệm cụ thể. Một checklist chung có thể hỗ trợ sàng lọc, nhưng không thay thế việc phân tích kịch bản rủi ro của từng workload và dịch vụ.

## 3. Phân biệt cloud risk assessment với đánh giá nhà cung cấp

Hai hoạt động liên quan nhưng có trọng tâm khác nhau.

| Hoạt động | Trọng tâm | Câu hỏi chính |
|---|---|---|
| Cloud provider risk assessment | Năng lực, kiểm soát và độ tin cậy của nhà cung cấp | Nhà cung cấp có thể bảo vệ và duy trì dịch vụ theo yêu cầu không? |
| Cloud risk assessment | Rủi ro tổng thể khi tổ chức sử dụng cloud trong kiến trúc và hoạt động cụ thể | Cách tổ chức triển khai và sử dụng dịch vụ có tạo ra rủi ro nào? |
| Workload risk assessment | Rủi ro của một ứng dụng, dữ liệu hoặc workload cụ thể | Workload có được thiết kế, cấu hình và vận hành an toàn không? |
| Cloud configuration assessment | Trạng thái cấu hình của tài nguyên cloud | Cấu hình hiện tại có sai lệch so với baseline không? |
| Compliance assessment | Mức đáp ứng các nghĩa vụ áp dụng | Tổ chức có đáp ứng yêu cầu pháp lý, hợp đồng và tiêu chuẩn không? |

Kết quả đánh giá nhà cung cấp là một đầu vào cho cloud risk assessment. Đánh giá workload và cấu hình cung cấp bằng chứng chi tiết hơn về cách tổ chức sử dụng cloud. Các kết quả này cần được liên kết để tránh đánh giá trùng lặp hoặc bỏ sót trách nhiệm.

## 4. Xác định mô hình triển khai và mô hình dịch vụ

Trước khi đánh giá, cần xác định loại cloud và mô hình dịch vụ vì chúng quyết định lớp kiểm soát mà tổ chức có thể quản lý trực tiếp.

### 4.1. Mô hình triển khai

| Mô hình | Đặc điểm | Điểm cần đánh giá |
|---|---|---|
| Public cloud | Hạ tầng do nhà cung cấp cung cấp cho nhiều khách hàng | Ranh giới tenant, cách ly, vị trí dữ liệu, IAM, cấu hình và phụ thuộc |
| Private cloud | Môi trường cloud dành riêng cho một tổ chức | Quản trị nền tảng, vận hành, phân quyền, vá lỗi và khả năng phục hồi |
| Hybrid cloud | Kết hợp cloud với hạ tầng tại chỗ hoặc nhiều môi trường | Kết nối, danh tính liên kết, luồng dữ liệu và phân chia trách nhiệm |
| Multi-cloud | Sử dụng nhiều nhà cung cấp cloud | Quản trị nhất quán, tập trung danh tính, logging, dữ liệu và khả năng chuyển đổi |
| Community cloud | Hạ tầng dùng chung cho nhóm tổ chức có nhu cầu tương đồng | Phân tách dữ liệu, quản trị chung và trách nhiệm giữa các thành viên |

### 4.2. Mô hình dịch vụ

| Mô hình | Nhà cung cấp thường quản lý | Khách hàng thường quản lý |
|---|---|---|
| IaaS | Hạ tầng vật lý, lớp ảo hóa và dịch vụ nền tảng theo hợp đồng | Hệ điều hành, workload, mạng logic, danh tính, dữ liệu và ứng dụng |
| PaaS | Hạ tầng, hệ điều hành hoặc runtime nền tảng theo dịch vụ | Mã ứng dụng, dữ liệu, cấu hình, danh tính và quyền sử dụng dịch vụ |
| SaaS | Ứng dụng và phần lớn hạ tầng dịch vụ | Người dùng, quyền, cấu hình, dữ liệu, tích hợp và cách sử dụng |
| Serverless / FaaS | Hạ tầng thực thi và nền tảng runtime | Code, quyền workload, secret, dữ liệu, event trigger và cấu hình |

Ranh giới thực tế phụ thuộc hợp đồng và dịch vụ cụ thể. Không nên suy ra trách nhiệm chỉ từ nhãn IaaS, PaaS hoặc SaaS; cần kiểm tra tài liệu dịch vụ, cấu hình và điều khoản.

## 5. Mô hình trách nhiệm dùng chung

**Shared responsibility model** mô tả cách nhà cung cấp và khách hàng phân chia trách nhiệm bảo mật. Một số kiểm soát thuộc nhà cung cấp, một số thuộc khách hàng và một số cần phối hợp.

Ví dụ tổng quát:

| Miền kiểm soát | Nhà cung cấp cloud | Tổ chức sử dụng |
|---|---|---|
| Bảo vệ trung tâm dữ liệu | Vận hành cơ sở, nguồn điện, kiểm soát vật lý theo dịch vụ | Đánh giá assurance và lựa chọn dịch vụ phù hợp |
| Hạ tầng vật lý và ảo hóa | Bảo vệ, vá lỗi và giám sát lớp nền tảng | Xem xét ranh giới dịch vụ và cấu hình sử dụng |
| Tenant / account | Cung cấp cơ chế quản lý tài khoản | Quản trị organization, subscription, project và tenant |
| IAM | Cung cấp dịch vụ danh tính | Cấp quyền, MFA, federation, role và rà soát |
| Network | Cung cấp mạng nền tảng | Thiết kế segmentation, firewall, route và private endpoint |
| Workload | Có thể cung cấp compute hoặc runtime | Hardening, patching, application security và runtime policy |
| Dữ liệu | Cung cấp cơ chế lưu trữ và bảo vệ theo dịch vụ | Phân loại, quyền, mã hóa, khóa, retention và xóa |
| Logging | Cung cấp nguồn log theo dịch vụ | Bật, tập trung, bảo vệ, cảnh báo và lưu giữ log |
| Backup / recovery | Cung cấp chức năng hoặc dịch vụ backup theo cấu hình | Xác định phạm vi, RPO/RTO, quyền khôi phục và kiểm thử |
| Incident response | Xử lý sự cố hạ tầng thuộc phạm vi nhà cung cấp | Phát hiện ảnh hưởng, thông báo, điều tra và ứng phó phía khách hàng |
| Compliance | Cung cấp chứng nhận hoặc báo cáo cho dịch vụ | Xác định nghĩa vụ và chứng minh phần trách nhiệm của tổ chức |

Tổ chức cần tạo ma trận trách nhiệm theo từng dịch vụ và kiểm soát. Với mỗi dòng, xác định người chịu trách nhiệm cuối cùng, người thực hiện, bên tham vấn và bên được thông báo. Các kiểm soát phụ thuộc nhà cung cấp cần có bằng chứng tương ứng; các kiểm soát khách hàng chịu trách nhiệm phải có owner và evidence nội bộ.

## 6. Xác định phạm vi đánh giá cloud

Phạm vi cần được mô tả đủ rõ để biết đánh giá tài nguyên, dữ liệu, đơn vị và thời gian nào.

Các chiều phạm vi:
- Pháp nhân, đơn vị nghiệp vụ và owner.
- Nhà cung cấp, dịch vụ, mô hình triển khai và mô hình dịch vụ.
- Organization, tenant, account, subscription, project hoặc landing zone.
- Region, availability zone và địa điểm xử lý dữ liệu.
- Ứng dụng, API, workload, container và máy ảo.
- Network, kết nối tại chỗ, VPN, peering và private endpoint.
- Kho dữ liệu, database, object storage và backup.
- Danh tính con người, tài khoản dịch vụ và workload identity.
- Môi trường production, staging, development và sandbox.
- Nhà thầu phụ, dịch vụ tích hợp và thành phần bên thứ ba.
- Kỳ đánh giá, thời điểm trích xuất cấu hình và thời gian vận hành.

Cần nêu rõ phần bao gồm, phần loại trừ và lý do. Nếu một hệ thống ngoài phạm vi có kết nối hoặc cung cấp danh tính cho workload, giao diện đó vẫn có thể cần được xem xét.

## 7. Lập inventory tài sản và phụ thuộc cloud

Không thể đánh giá rủi ro nếu không biết tài sản và phụ thuộc đang tồn tại. Inventory cần bao phủ tài nguyên được quản lý chính thức và các tài nguyên được phát hiện từ API, billing, network, IAM hoặc công cụ cloud security posture management.

Thông tin nên ghi:
- Resource ID, tên và loại tài nguyên.
- Cloud provider, account, project, subscription và region.
- Workload, ứng dụng và business service liên quan.
- Owner kỹ thuật và owner nghiệp vụ.
- Môi trường và mức trọng yếu.
- Loại dữ liệu và phân loại dữ liệu.
- Public/private exposure và điểm kết nối.
- Danh tính, role và quyền truy cập.
- Phụ thuộc vào dịch vụ hoặc nhà cung cấp khác.
- Backup, logging và monitoring.
- Baseline, policy và trạng thái cấu hình.
- Ngày tạo, ngày thay đổi và trạng thái vòng đời.

Inventory cần được đối chiếu với CMDB, Asset Register, Data Catalog, Cloud Resource Manager và hệ thống chi phí. Tài nguyên không có owner, không rõ mục đích hoặc không được quản lý cần được đưa vào quy trình xử lý.

## 8. Lập bản đồ dữ liệu và luồng dữ liệu

Dữ liệu là yếu tố quan trọng trong đánh giá cloud vì có thể được sao chép, xử lý, lưu trữ và truy cập qua nhiều dịch vụ.

Cần xác định:
- Loại dữ liệu và mức phân loại.
- Chủ sở hữu dữ liệu và mục đích xử lý.
- Nguồn dữ liệu và hệ thống nhận.
- Luồng truyền giữa ứng dụng, API và dịch vụ nền tảng.
- Nơi lưu dữ liệu chính, replica, cache, log và backup.
- Region và quốc gia có thể xử lý hoặc truy cập.
- Danh tính và vai trò có thể truy cập.
- Mã hóa khi truyền và khi lưu.
- Người kiểm soát khóa mã hóa.
- Thời hạn lưu giữ, xóa và khả năng khôi phục.
- Nhà cung cấp và nhà thầu phụ tham gia xử lý.

Một sơ đồ data flow nên cho thấy ranh giới tin cậy, điểm vào/ra, giao thức, danh tính, kho lưu trữ và bên xử lý. Cần xem cả telemetry, log, crash dump và dữ liệu hỗ trợ vì chúng có thể chứa thông tin nhạy cảm.

## 9. Nhận diện mối đe dọa và kịch bản rủi ro

Kịch bản rủi ro nên mô tả nguyên nhân, sự kiện và hậu quả. Cách viết này giúp liên kết risk với tài sản, kiểm soát và hành động.

Một số kịch bản cloud thường gặp:

| Miền | Kịch bản rủi ro | Hậu quả có thể xảy ra |
|---|---|---|
| IAM | Tài khoản đặc quyền bị chiếm do MFA hoặc điều kiện truy cập yếu | Kẻ tấn công kiểm soát tài nguyên hoặc dữ liệu |
| Misconfiguration | Storage hoặc database bị cấu hình công khai ngoài ý muốn | Lộ dữ liệu hoặc bị truy cập trái phép |
| Network | Segmentation hoặc firewall rule không đúng | Di chuyển ngang giữa workload |
| Secrets | API key hoặc secret bị đưa vào repository/log | Truy cập trái phép vào dịch vụ |
| Workload | Image hoặc dependency có lỗ hổng | Thực thi mã, chiếm quyền hoặc rò rỉ dữ liệu |
| Control plane | API quản trị bị lạm dụng | Thay đổi cấu hình, xóa tài nguyên hoặc tạo quyền |
| Data protection | Khóa mã hóa hoặc quyền giải mã bị quản lý sai | Mất tính bảo mật hoặc không thể truy cập dữ liệu |
| Logging | Log không được bật hoặc bị xóa | Khó phát hiện, điều tra và chứng minh |
| Availability | Region hoặc dịch vụ nền tảng bị gián đoạn | Ngừng dịch vụ hoặc không đạt SLA |
| Backup | Backup không độc lập hoặc không kiểm thử restore | Không thể phục hồi sau sự cố |
| Supply chain | Thành phần hoặc pipeline bên thứ ba bị xâm phạm | Mã độc hoặc cấu hình không an toàn được triển khai |
| Multi-tenancy | Lỗi cách ly hoặc lỗi logic ứng dụng | Truy cập chéo dữ liệu giữa khách hàng |
| Data location | Dữ liệu hoặc backup chuyển đến vùng chưa được đánh giá | Vi phạm nghĩa vụ hoặc tăng rủi ro pháp lý |
| Third party | Nhà cung cấp phụ gặp sự cố | Dịch vụ cloud bị gián đoạn hoặc lộ dữ liệu |
| Exit / lock-in | Không thể xuất dữ liệu hoặc thay thế dịch vụ đúng hạn | Gián đoạn, chi phí tăng và phụ thuộc kéo dài |

Không nên chỉ liệt kê tên mối đe dọa. Cần gắn kịch bản với tài sản cụ thể, điều kiện khai thác, kiểm soát hiện có và hậu quả đối với mục tiêu.

## 10. Phân loại rủi ro cloud

Có thể tổ chức rủi ro theo các miền để bảo đảm đánh giá không bỏ sót.

| Miền rủi ro | Nội dung |
|---|---|
| Governance | Thiếu chính sách, owner, phân quyền, tiêu chí sử dụng hoặc giám sát |
| Identity and access | Danh tính, quyền, MFA, federation, PAM và workload identity |
| Configuration | Baseline, drift, public exposure và cấu hình sai |
| Network security | Segmentation, route, firewall, DNS, ingress/egress và kết nối hybrid |
| Workload security | OS, container, serverless, application, API và runtime |
| Data security | Phân loại, mã hóa, khóa, backup, retention và deletion |
| Logging and detection | Nguồn log, tính đầy đủ, cảnh báo, thời gian và bảo vệ log |
| Vulnerability and patching | Image, dependency, OS, runtime và dịch vụ nền tảng |
| Privacy and compliance | Mục đích xử lý, vị trí, chuyển dữ liệu và nghĩa vụ |
| Resilience | Availability, capacity, backup, restore, failover và DR |
| Third-party and supply chain | Provider, subprocessor, marketplace, image và pipeline |
| Concentration and dependency | Region, provider, identity service, network và dịch vụ dùng chung |
| Financial and operational | Chi phí, billing, thay đổi giá, năng lực vận hành và hỗ trợ |
| Exit and portability | Xuất dữ liệu, chuyển đổi, xóa và chấm dứt dịch vụ |

Taxonomy cần phù hợp với Risk Register của tổ chức. Một risk có thể liên quan nhiều miền, nhưng cần xác định miền chính để phân công owner và báo cáo nhất quán.

## 11. Đánh giá rủi ro vốn có

**Inherent risk** là mức rủi ro trước khi tính đến hiệu lực của các kiểm soát cụ thể. Đánh giá này giúp xác định mức thẩm định, phê duyệt và giám sát cần thiết.

Các yếu tố làm tăng rủi ro vốn có:
- Dữ liệu nhạy cảm hoặc khối lượng lớn.
- Workload có mức trọng yếu cao.
- Public exposure hoặc truy cập từ nhiều mạng.
- Quyền quản trị rộng hoặc nhiều tài khoản đặc quyền.
- Kiến trúc phức tạp và nhiều dịch vụ phụ thuộc.
- Nhiều nhà thầu phụ hoặc vùng xử lý dữ liệu.
- Khó thay thế nhà cung cấp.
- Yêu cầu sẵn sàng hoặc thời gian phục hồi nghiêm ngặt.
- Hệ thống cũ, thiếu tự động hóa hoặc thiếu owner.
- Môi trường có thay đổi thường xuyên.

Một thang đánh giá có thể sử dụng mức Thấp, Trung bình, Cao và Nghiêm trọng. Cần mô tả tiêu chí cho khả năng xảy ra và tác động để các nhóm đánh giá nhất quán.

## 12. Đánh giá khả năng xảy ra và tác động

Khả năng xảy ra cần xem xét mức phơi nhiễm, khả năng khai thác, mức độ phổ biến của sai cấu hình, năng lực kiểm soát và lịch sử sự cố. Tác động cần đánh giá trên nhiều chiều.

| Chiều tác động | Câu hỏi đánh giá |
|---|---|
| Confidentiality | Dữ liệu hoặc thông tin nào có thể bị tiết lộ? |
| Integrity | Cấu hình, giao dịch hoặc dữ liệu có thể bị sửa đổi không? |
| Availability | Dịch vụ có thể ngừng hoặc suy giảm trong bao lâu? |
| Privacy | Quyền và lợi ích của cá nhân có thể bị ảnh hưởng thế nào? |
| Legal / contractual | Nghĩa vụ nào có thể bị vi phạm? |
| Financial | Có chi phí khắc phục, mất doanh thu hoặc bồi thường không? |
| Operational | Quy trình nghiệp vụ nào bị gián đoạn? |
| Reputation | Khách hàng và đối tác có thể mất niềm tin đến mức nào? |
| Safety / mission | Hoạt động thiết yếu hoặc an toàn con người có bị ảnh hưởng không? |

Không nên chỉ dùng chi phí tài chính để xác định tác động. Một sự cố lộ dữ liệu có thể có tác động pháp lý và quyền riêng tư lớn dù thiệt hại trực tiếp khó định lượng.

## 13. Ma trận rủi ro và ưu tiên

Một ma trận đơn giản có thể kết hợp khả năng xảy ra và tác động:

| Likelihood / Impact | Thấp | Trung bình | Cao | Nghiêm trọng |
|---|---|---|---|---|
| Hiếm | Thấp | Thấp | Trung bình | Cao |
| Không thường xuyên | Thấp | Trung bình | Cao | Cao |
| Có thể xảy ra | Trung bình | Cao | Cao | Nghiêm trọng |
| Có khả năng cao | Cao | Cao | Nghiêm trọng | Nghiêm trọng |

Ma trận là công cụ hỗ trợ, không phải thay thế phán đoán. Tổ chức cần quy định:
- Định nghĩa cho từng mức khả năng và tác động.
- Cách xử lý rủi ro vượt khẩu vị.
- Ngưỡng phải báo cáo hoặc xin phê duyệt.
- Cách đánh giá rủi ro tích lũy và rủi ro tập trung.
- Cách ghi nhận giả định và độ tin cậy của dữ liệu.

Rủi ro có thời hạn pháp lý gần, ảnh hưởng dữ liệu đặc biệt nhạy cảm hoặc liên quan đến điểm lỗi đơn có thể cần ưu tiên cao dù điểm tổng hợp không phải cao nhất.

## 14. Đánh giá kiểm soát và rủi ro còn lại

Sau khi xác định inherent risk, cần đánh giá các kiểm soát đang có. Không nên giảm mức rủi ro chỉ vì một kiểm soát được mô tả trong tài liệu; cần xem nó đã được triển khai và có bằng chứng vận hành chưa.

Các câu hỏi:
- Kiểm soát có phù hợp với kịch bản rủi ro không?
- Phạm vi tài nguyên và dữ liệu có được bao phủ không?
- Owner và tần suất thực hiện có rõ không?
- Có bằng chứng cấu hình và hoạt động không?
- Kiểm soát có được giám sát và cảnh báo khi thất bại không?
- Có kiểm tra độc lập hoặc kiểm thử hiệu lực không?
- Có phụ thuộc vào nhà cung cấp hoặc con người không?
- Kiểm soát có thể bị vô hiệu hóa hoặc thay đổi ngoài quy trình không?

**Residual risk** là mức rủi ro còn lại sau khi xét đến kiểm soát có hiệu lực. Nếu bằng chứng chưa đủ, cần ghi nhận mức độ không chắc chắn thay vì giả định kiểm soát hoạt động.

## 15. Các miền kiểm soát cloud cần đánh giá

### 15.1. Organization, account và landing zone

- Cấu trúc organization và phân tách account/project.
- Quyền quản trị ở cấp tổ chức và cấp workload.
- Baseline bảo mật cho tài nguyên mới.
- Policy ngăn cấu hình không được phép.
- Quản lý môi trường production và non-production.
- Quy trình tạo, chuyển giao và đóng account.

### 15.2. IAM và đặc quyền

- Federation và SSO.
- MFA cho quyền nhạy cảm.
- Role-based access và least privilege.
- PAM, JIT access và thời hạn quyền.
- Break-glass và giám sát sử dụng.
- Workload identity và service account.
- Access review và thu hồi quyền.

### 15.3. Network và exposure

- Segmentation và trust boundary.
- Ingress/egress control.
- Security group, firewall, route và network ACL.
- Private endpoint và kết nối hybrid.
- Quản lý public IP và dịch vụ công khai.
- DNS, WAF, DDoS protection và API gateway.
- Giám sát thay đổi mạng.

### 15.4. Workload và platform

- Hardening OS và runtime.
- Quản lý image, container và registry.
- Patch và vulnerability management.
- Quản lý cấu hình bằng IaC.
- Bảo vệ pipeline CI/CD.
- Kiểm soát extension, marketplace và dependency.
- Runtime protection và workload isolation.

### 15.5. Data protection

- Phân loại và quyền truy cập dữ liệu.
- Encryption in transit và at rest.
- KMS/HSM và quyền quản lý khóa.
- Tokenization, masking và pseudonymization khi phù hợp.
- Backup, replica, retention và deletion.
- Data loss prevention và phát hiện truy cập bất thường.
- Data residency và luồng chuyển dữ liệu.

### 15.6. Logging, monitoring và detection

- Bật audit log cho control plane và workload.
- Tập trung log về nền tảng được bảo vệ.
- Đồng bộ thời gian và kiểm soát quyền sửa/xóa log.
- Theo dõi thay đổi IAM, network, storage và policy.
- Phát hiện public exposure và cấu hình drift.
- Cảnh báo hành vi bất thường và truy cập đặc quyền.
- Kiểm thử quy tắc cảnh báo và runbook.

### 15.7. Resilience và recovery

- Phân tích tác động nghiệp vụ.
- RTO/RPO và mục tiêu sẵn sàng.
- Backup độc lập và bảo vệ backup.
- Restore test và failover exercise.
- Phụ thuộc region, zone và control plane.
- Capacity, quota và giới hạn dịch vụ.
- Kế hoạch ứng phó khi nhà cung cấp gián đoạn.

## 16. Đánh giá cấu hình sai và configuration drift

Sai cấu hình là nguyên nhân thường gặp của rủi ro cloud. Cần xác định baseline và cách phát hiện sai lệch theo thời gian.

Ví dụ sai lệch:
- Storage hoặc database bị mở công khai.
- Security group cho phép kết nối quá rộng.
- MFA bị tắt hoặc policy không áp dụng cho tài khoản đặc quyền.
- Log không được bật hoặc retention quá ngắn.
- Khóa mã hóa do một role quá rộng quản lý.
- Secret nằm trong image, repository hoặc pipeline log.
- Backup không được bật cho tài nguyên trọng yếu.
- Resource được tạo ngoài landing zone được quản lý.

Quy trình quản lý drift:
1. Xác định baseline và owner.
2. Thu thập cấu hình từ API hoặc công cụ kiểm tra.
3. So sánh với baseline.
4. Phân loại sai lệch theo mức độ.
5. Xác định thay đổi hợp lệ hay không.
6. Tạo finding hoặc ticket.
7. Khắc phục và xác minh lại.
8. Cập nhật policy hoặc IaC để ngăn tái diễn.

Công cụ CSPM hoặc policy-as-code có thể hỗ trợ phát hiện, nhưng kết quả cần được xác minh theo ngữ cảnh. Một cấu hình bị đánh dấu rủi ro có thể có lý do nghiệp vụ hợp lệ; khi đó cần đánh giá ngoại lệ, giới hạn và biện pháp bù đắp.

## 17. Đánh giá IAM và quyền quản trị cloud

Quyền quản trị cloud có thể cho phép tạo, sửa, xóa hoặc cấp quyền trên nhiều tài nguyên. Cần đánh giá cả danh tính con người và danh tính workload.

Các nội dung:
- Danh sách người dùng, nhóm, role và service principal.
- Quyền ở cấp organization, account và resource.
- Tài khoản đặc quyền và tài khoản khẩn cấp.
- Federation, MFA và conditional access.
- Quyền liên tài khoản hoặc cross-account.
- Trust policy và quyền impersonation.
- Credential, key và token dài hạn.
- Workload identity và quyền của pipeline.
- Quy trình cấp, rà soát và thu hồi quyền.
- Log và cảnh báo hành vi quản trị.

Cần kiểm tra quyền hiệu lực (effective permissions), bao gồm quyền kế thừa, policy gắn ở nhiều cấp và quyền được cấp gián tiếp. Một role có tên “read-only” không bảo đảm chỉ đọc nếu policy thực tế có quyền ghi hoặc gọi hành động nhạy cảm.

## 18. Đánh giá dữ liệu, khóa và quyền riêng tư

Đánh giá dữ liệu cần xem cả cấu hình và cách vận hành. Những điểm cần kiểm tra:
- Data classification và data owner.
- Public access block và resource policy.
- Encryption và thuật toán theo baseline.
- Key ownership, rotation, separation of duties và key recovery.
- Quyền đọc, ghi, export và delete.
- Backup, snapshot, replica và bản sao.
- Data retention và legal hold.
- Masking, tokenization hoặc pseudonymization.
- Data residency và cross-border access.
- Quy trình xử lý yêu cầu xóa hoặc truy cập dữ liệu.

Không nên coi encryption là biện pháp đủ nếu danh tính có quyền giải mã quá rộng hoặc khóa được quản lý không phù hợp. Cần đánh giá toàn bộ đường đi từ danh tính, dịch vụ mã hóa đến dữ liệu và log.

## 19. Đánh giá nhà cung cấp, dịch vụ và chuỗi cung ứng

Cloud provider có thể phụ thuộc vào nhà thầu phụ, nền tảng quản lý, phần mềm, thiết bị và dịch vụ hỗ trợ khác. Tổ chức cần đánh giá mức độ phụ thuộc và bằng chứng assurance.

Cần xem xét:
- Phạm vi dịch vụ và pháp nhân được bao phủ.
- Region, availability zone và địa điểm hỗ trợ.
- Báo cáo assurance, chứng nhận và kỳ báo cáo.
- Ngoại lệ, carve-out và complementary user entity controls.
- Nhà thầu phụ và điều kiện thay đổi.
- Thông báo sự cố và quyền hỗ trợ điều tra.
- SLA, hỗ trợ, maintenance và service health.
- Khả năng xuất dữ liệu và chuyển đổi.
- Rủi ro tập trung và lock-in.
- Kế hoạch kết thúc và xử lý dữ liệu.

Báo cáo chứng nhận của nhà cung cấp không tự động bao phủ cấu hình tenant hoặc workload của tổ chức. Cần ghi rõ phần nào dựa vào bằng chứng provider, phần nào tổ chức phải tự thực hiện và phần nào còn thiếu bằng chứng.

## 20. Đánh giá tính sẵn sàng, backup và phục hồi

Cloud có thể cung cấp nhiều vùng và vùng sẵn sàng, nhưng việc có tài nguyên dự phòng không tự động bảo đảm khả năng phục hồi.

Cần đánh giá:
- Business Impact Analysis và dịch vụ trọng yếu.
- RTO/RPO được phê duyệt.
- Phụ thuộc vào region, zone và control plane.
- Backup có độc lập với tài khoản vận hành chính không.
- Backup có chống sửa đổi hoặc xóa trái phép không.
- Có kiểm thử restore với dữ liệu thực tế phù hợp không.
- Có kiểm tra tính toàn vẹn sau phục hồi không.
- Có phương án khi dịch vụ cloud không khả dụng không.
- Có quota, capacity và giới hạn kỹ thuật không.
- Kết quả diễn tập có action và owner không.

Cần phân biệt SLA của nhà cung cấp với mục tiêu phục hồi của tổ chức. SLA có thể đo khả năng cung cấp dịch vụ theo hợp đồng; RTO/RPO mô tả mục tiêu phục hồi nghiệp vụ và dữ liệu của tổ chức.

## 21. Đánh giá rủi ro tuân thủ và vị trí dữ liệu

Cloud có thể xử lý dữ liệu ở nhiều địa điểm và qua nhiều pháp nhân. Việc đánh giá cần liên kết với regulatory mapping và contract register.

Các câu hỏi:
- Nghĩa vụ nào áp dụng cho pháp nhân và hoạt động?
- Dữ liệu nào thuộc phạm vi điều chỉnh?
- Có yêu cầu về vị trí lưu trữ hoặc chuyển dữ liệu không?
- Nhà cung cấp và nhà thầu phụ có vai trò xử lý nào?
- Có điều khoản hợp đồng về bảo mật, thông báo và audit không?
- Bằng chứng nào cần lưu để chứng minh tuân thủ?
- Có thay đổi về region hoặc subprocessor cần đánh giá lại không?
- Có yêu cầu lưu giữ, hoàn trả hoặc xóa dữ liệu không?

Không nên suy ra tuân thủ chỉ từ việc nhà cung cấp có chứng nhận. Tổ chức cần mapping nghĩa vụ với kiểm soát và evidence thuộc trách nhiệm của mình. Yêu cầu pháp lý cần được xác minh theo văn bản còn hiệu lực, phạm vi áp dụng và tư vấn phù hợp khi cần.

## 22. Đánh giá rủi ro concentration và lock-in

Rủi ro tập trung xuất hiện khi nhiều dịch vụ trọng yếu phụ thuộc cùng một provider, region, identity service, network, marketplace hoặc thành phần phần mềm. Một sự cố đơn lẻ có thể ảnh hưởng đồng thời nhiều hệ thống.

Rủi ro lock-in xuất hiện khi việc thay thế nhà cung cấp hoặc di chuyển dữ liệu quá tốn kém, chậm hoặc khó thực hiện.

Cần xem:
- Số lượng dịch vụ trọng yếu phụ thuộc một provider.
- Phụ thuộc chung vào region hoặc zone.
- Dịch vụ quản trị trung tâm có thể ảnh hưởng nhiều workload.
- Định dạng dữ liệu và API độc quyền.
- Chi phí egress và chuyển đổi.
- Thời gian xuất dữ liệu và xác minh tính toàn vẹn.
- Năng lực nhân sự và công cụ để vận hành nền tảng thay thế.
- Khả năng duy trì dịch vụ trong giai đoạn chuyển đổi.

Biện pháp có thể gồm kiến trúc đa vùng, backup độc lập, tiêu chuẩn hóa dữ liệu xuất, giảm phụ thuộc API độc quyền, duy trì tài liệu và diễn tập exit. Multi-cloud không tự động giảm rủi ro; nó có thể làm tăng độ phức tạp, sai lệch cấu hình và gánh nặng vận hành nếu không có năng lực phù hợp.

## 23. Quy trình cloud risk assessment

Một quy trình đầy đủ có thể gồm 12 bước:

~~~mermaid
flowchart TD
    A["Xác định nhu cầu và mục tiêu"] --> B["Xác định cloud model và phạm vi"]
    B --> C["Lập inventory và data flow"]
    C --> D["Xác định shared responsibility"]
    D --> E["Nhận diện threat và risk scenario"]
    E --> F["Đánh giá inherent risk"]
    F --> G["Đánh giá controls và evidence"]
    G --> H["Tính residual risk"]
    H --> I["So sánh khẩu vị và nghĩa vụ"]
    I --> J["Chọn phương án xử lý và phê duyệt"]
    J --> K["Triển khai action và xác minh"]
    K --> L["Giám sát liên tục và tái đánh giá"]
~~~

### Bước 1: Xác định nhu cầu và mục tiêu

Làm rõ lý do sử dụng cloud, dịch vụ nghiệp vụ được hỗ trợ, người sử dụng kết quả và quyết định cần đưa ra.

### Bước 2: Xác định mô hình và phạm vi

Ghi provider, service model, deployment model, account, region, workload, dữ liệu, môi trường và kỳ đánh giá.

### Bước 3: Lập inventory và data flow

Xác định tài sản, danh tính, kết nối, dữ liệu, nhà cung cấp phụ và các điểm giao tiếp.

### Bước 4: Xác định shared responsibility

Gán trách nhiệm theo từng lớp và từng kiểm soát. Ghi phần phụ thuộc provider và phần tổ chức phải tự vận hành.

### Bước 5: Nhận diện threat và risk scenario

Viết kịch bản theo nguyên nhân, sự kiện và hậu quả; liên kết với tài sản và mục tiêu.

### Bước 6: Đánh giá inherent risk

Đánh giá khả năng xảy ra và tác động trước khi xét kiểm soát; ghi giả định và nguồn thông tin.

### Bước 7: Đánh giá controls và evidence

Kiểm tra thiết kế, triển khai, vận hành, phạm vi và bằng chứng của kiểm soát.

### Bước 8: Đánh giá residual risk

Xác định mức rủi ro còn lại và độ tin cậy của kết quả.

### Bước 9: So sánh khẩu vị và nghĩa vụ

Xác định risk có vượt khẩu vị, hạn mức, yêu cầu hợp đồng hoặc nghĩa vụ bắt buộc không.

### Bước 10: Chọn phương án xử lý và phê duyệt

Chọn giảm thiểu, tránh, chuyển giao hoặc chấp nhận theo thẩm quyền và điều kiện áp dụng.

### Bước 11: Triển khai action và xác minh

Giao owner, thời hạn, nguồn lực, tiêu chí hoàn thành và reviewer; chỉ đóng action sau khi evidence được xác minh.

### Bước 12: Giám sát liên tục và tái đánh giá

Theo dõi cấu hình, danh tính, dữ liệu, nhà cung cấp, sự cố và thay đổi; mở lại assessment khi trigger xuất hiện.

## 24. Phương án xử lý rủi ro cloud

Bốn hướng xử lý thường dùng:

| Phương án | Ý nghĩa | Ví dụ |
|---|---|---|
| Avoid | Tránh hoạt động hoặc thiết kế tạo rủi ro không chấp nhận được | Không triển khai dữ liệu nhạy cảm trên dịch vụ không đáp ứng yêu cầu |
| Mitigate | Giảm likelihood hoặc impact bằng kiểm soát | Bật MFA, segmentation, encryption, logging và backup |
| Transfer / Share | Phân bổ một phần hậu quả hoặc nghĩa vụ qua hợp đồng/bảo hiểm phù hợp | Điều khoản trách nhiệm và SLA với provider |
| Accept | Chấp nhận residual risk trong giới hạn và thẩm quyền | Chấp nhận một hạn chế ít tác động trong thời gian xác định, có biện pháp bù đắp |

Chuyển giao không loại bỏ trách nhiệm quản trị của tổ chức. Hợp đồng hoặc bảo hiểm có thể phân bổ một phần tổn thất nhưng không thay thế việc bảo vệ dữ liệu, quản lý quyền và đáp ứng nghĩa vụ.

Chấp nhận rủi ro cần có căn cứ, owner, cấp phê duyệt, thời hạn hoặc trigger, biện pháp bù đắp và lịch rà soát. Không dùng risk acceptance nội bộ để miễn trừ nghĩa vụ pháp lý hoặc hợp đồng không cho phép miễn trừ.

## 25. Cloud risk register và các trường dữ liệu

Một Cloud Risk Register có thể dùng các trường sau:

| Trường | Mục đích |
|---|---|
| Risk ID | Mã định danh ổn định |
| Cloud provider / service | Nhà cung cấp và dịch vụ liên quan |
| Account / project / region | Ranh giới tài nguyên |
| Workload / asset | Ứng dụng, dữ liệu hoặc tài sản bị ảnh hưởng |
| Risk domain | IAM, data, network, workload, resilience... |
| Risk statement | Nguyên nhân, sự kiện và hậu quả |
| Threat / vulnerability | Mối đe dọa và điểm yếu |
| Inherent likelihood / impact | Đánh giá trước kiểm soát |
| Existing controls | Kiểm soát hiện tại |
| Control owner | Người chịu trách nhiệm kiểm soát |
| Evidence reference | Tham chiếu bằng chứng |
| Residual rating | Mức rủi ro còn lại |
| Treatment decision | Avoid, Mitigate, Transfer/Share hoặc Accept |
| Action owner / due date | Người thực hiện và thời hạn |
| Approval | Người phê duyệt và ngày |
| KRI / trigger | Chỉ báo và điều kiện tái đánh giá |
| Review date | Ngày rà soát tiếp theo |
| Status / audit trail | Trạng thái và lịch sử thay đổi |

Nên liên kết Risk Register với Asset Register, Data Catalog, Control Register, Vendor Register, Change Register, Incident Register và Compliance Obligations Register.

## 26. Bằng chứng cần thu thập

Bằng chứng cần phản ánh đúng phạm vi, kỳ và dịch vụ. Một số ví dụ:

| Miền | Evidence |
|---|---|
| Governance | Cloud policy, landing zone standard, approval record và RACI |
| Inventory | Resource export, account list, CMDB và data flow |
| IAM | Role policy, MFA report, privileged access log và access review |
| Network | Architecture diagram, firewall rule, route, security group và exposure scan |
| Configuration | CSPM report, policy compliance, IaC scan và drift record |
| Workload | Image scan, patch status, runtime policy và application test |
| Data | Classification, encryption configuration, key policy, retention và deletion evidence |
| Logging | Audit log configuration, ingestion status, alert test và retention |
| Resilience | Backup report, restore test, failover exercise và RTO/RPO evidence |
| Provider | Assurance report, certificate scope, exception, SLA và incident notice |
| Compliance | Obligation mapping, legal review, DPA và audit evidence |
| Exit | Data export test, deletion confirmation, access revocation và migration plan |

Cần kiểm tra nguồn, ngày, phạm vi, phương pháp thu thập và tính toàn vẹn. Ảnh chụp console tại một thời điểm không chứng minh cấu hình ổn định trong cả kỳ; cần kết hợp lịch sử thay đổi, log và kiểm tra định kỳ.

## 27. Giám sát liên tục và trigger tái đánh giá

Cloud thay đổi nhanh, vì vậy đánh giá định kỳ cần được bổ sung bằng giám sát liên tục và đánh giá theo sự kiện.

Các trigger:
- Tạo account, region hoặc workload mới.
- Thay đổi mô hình dịch vụ hoặc kiến trúc.
- Thay đổi luồng dữ liệu hoặc phân loại dữ liệu.
- Mở public endpoint hoặc kết nối mới.
- Thay đổi IAM, trust policy hoặc quyền đặc quyền.
- Thay đổi nhà cung cấp, nhà thầu phụ hoặc vị trí xử lý.
- Phát hiện cấu hình drift hoặc lỗ hổng nghiêm trọng.
- Sự cố bảo mật hoặc gián đoạn dịch vụ.
- Thay đổi nghĩa vụ pháp lý hoặc hợp đồng.
- Thay đổi SLA, giá, quota hoặc điều kiện hỗ trợ.
- Gia hạn, chuyển đổi hoặc kết thúc dịch vụ.
- KRI vượt ngưỡng hoặc residual risk tăng.

Công cụ CSPM, CIEM, CWPP, CNAPP, SIEM và policy-as-code có thể hỗ trợ thu thập tín hiệu. Cần có owner phân loại cảnh báo, xử lý false positive, tạo finding, theo dõi remediation và xác minh đóng.

## 28. Vai trò và trách nhiệm

| Vai trò | Trách nhiệm |
|---|---|
| Board / Executive management | Phê duyệt khẩu vị, chính sách và quyết định rủi ro trọng yếu |
| CISO / Security leadership | Định hướng kiểm soát và giám sát rủi ro an toàn thông tin |
| Cloud platform owner | Quản lý nền tảng, landing zone, baseline và cấu hình chung |
| Cloud architect | Thiết kế kiến trúc, trust boundary và phương án kỹ thuật |
| Workload / application owner | Chịu trách nhiệm về workload, dữ liệu và nhu cầu nghiệp vụ |
| Data owner | Phê duyệt mục đích, phân loại và điều kiện sử dụng dữ liệu |
| Cloud operations | Vận hành, patching, monitoring, backup và xử lý thay đổi |
| IAM / Network owner | Quản lý danh tính, quyền và kết nối |
| GRC / Risk function | Điều phối assessment, Risk Register, khẩu vị và báo cáo |
| Privacy / Legal / Compliance | Xác minh nghĩa vụ, vai trò xử lý và điều kiện pháp lý |
| Procurement / Vendor management | Quản lý hợp đồng và rủi ro nhà cung cấp |
| Incident response / SOC | Phát hiện, điều tra và ứng phó |
| Internal audit | Đánh giá độc lập theo kế hoạch và phạm vi |

Một người có thể đảm nhiệm nhiều vai trò ở tổ chức nhỏ, nhưng cần xác định rõ thẩm quyền và cơ chế kiểm tra chéo. Người triển khai kiểm soát không nên tự phê duyệt residual risk nghiêm trọng nếu chính sách yêu cầu phê duyệt độc lập.

## 29. Ví dụ: đánh giá rủi ro cloud cho nền tảng thanh toán

Một doanh nghiệp muốn chuyển nền tảng thanh toán trực tuyến lên public cloud. Hệ thống xử lý dữ liệu khách hàng và giao dịch, kết nối ngân hàng qua API, sử dụng database managed service, object storage, container platform và dịch vụ giám sát.

### 29.1. Xác định phạm vi

Phạm vi gồm:
- Production account và landing zone.
- Region chính và vùng phục hồi dự kiến.
- API gateway, container workload và database.
- Object storage chứa báo cáo và tệp đối soát.
- IAM, KMS, SIEM và backup.
- Kết nối ngân hàng và hệ thống tại chỗ.
- Nhà cung cấp cloud và các dịch vụ hỗ trợ liên quan.

Môi trường development không chứa dữ liệu thật được đánh giá riêng theo rủi ro và giao diện với production.

### 29.2. Nhận diện kịch bản

| Risk ID | Kịch bản | Inherent risk | Kiểm soát cần xem xét |
|---|---|---|---|
| CR-01 | Role quản trị bị chiếm do thiếu MFA hoặc quyền quá rộng | Nghiêm trọng | MFA, federation, PAM, JIT, alert và access review |
| CR-02 | Object storage bị mở công khai do sai cấu hình | Cao | Public access block, policy-as-code, CSPM và kiểm tra định kỳ |
| CR-03 | Database không phục hồi trong RTO/RPO | Cao | Backup độc lập, restore test, replication và failover |
| CR-04 | API secret bị lộ trong pipeline | Cao | Secret manager, scanning, rotation và workload identity |
| CR-05 | Log control plane không được tập trung | Cao | Audit logging, immutable storage, SIEM và alert test |
| CR-06 | Provider hoặc region gặp gián đoạn kéo dài | Cao | DR design, export test, dependency mapping và exit plan |

### 29.3. Đánh giá evidence

Nhóm đánh giá kiểm tra:
- Policy và role mapping của account.
- Báo cáo MFA và quyền đặc quyền.
- Cấu hình storage và kết quả exposure scan.
- Kết quả restore test và failover.
- Secret scanning và cấu hình secret manager.
- Trạng thái ingestion log và kết quả alert test.
- SLA, báo cáo assurance và điều kiện hỗ trợ của provider.

Nếu chỉ có tài liệu thiết kế mà chưa có log hoặc kết quả kiểm thử production, mức hiệu lực kiểm soát cần được đánh giá thận trọng.

### 29.4. Quyết định xử lý

- CR-01: giảm quyền, bật MFA/PAM và kiểm thử cảnh báo trước khi mở truy cập production.
- CR-02: áp dụng policy ngăn public access và tạo cảnh báo khi drift.
- CR-03: kiểm thử restore và failover theo RTO/RPO được phê duyệt.
- CR-04: chuyển secret sang secret manager, thu hồi credential cũ và kiểm tra lịch sử.
- CR-05: hoàn thiện nguồn log, bảo vệ log và kiểm thử quy trình SOC.
- CR-06: xác định phụ thuộc region, phương án phục hồi và khả năng xuất dữ liệu.

Risk owner đánh giá residual risk và trình phê duyệt theo thẩm quyền. Các risk còn tồn tại được chuyển vào Risk Register vận hành với owner, KRI, thời hạn và lịch review.

### 29.5. Điều kiện trước go-live

Tổ chức có thể đặt các điều kiện như:
- Không còn cấu hình public exposure nghiêm trọng chưa được xử lý hoặc phê duyệt hợp lệ.
- Quyền đặc quyền được định danh, MFA và giám sát.
- Dữ liệu production được phân loại và bảo vệ theo yêu cầu.
- Backup và khả năng phục hồi được kiểm chứng.
- Log trọng yếu được thu thập và cảnh báo đã được kiểm thử.
- Nghĩa vụ nhà cung cấp và hợp đồng được rà soát.
- Risk còn lại có owner, quyết định và cơ chế theo dõi.

Các điều kiện này cần được điều chỉnh theo dịch vụ và tiêu chí phát hành của tổ chức; không nên dùng một checklist cố định cho mọi workload.

## 30. Những sai lầm thường gặp

- **Đánh giá provider thay cho đánh giá workload:** bỏ qua cấu hình và cách sử dụng thực tế.
- **Giả định cloud provider chịu toàn bộ trách nhiệm:** không kiểm soát IAM, dữ liệu và workload.
- **Không xác định phạm vi account và region:** bỏ sót tài nguyên hoặc luồng dữ liệu.
- **Chỉ dùng bảng hỏi:** thiếu kiểm tra cấu hình và bằng chứng vận hành.
- **Coi chứng nhận là bảo đảm tuyệt đối:** không xem phạm vi, kỳ, ngoại lệ và CUECs.
- **Bỏ qua danh tính workload:** chỉ quản lý tài khoản nhân viên.
- **Không kiểm tra quyền hiệu lực:** bỏ qua quyền kế thừa hoặc trust policy.
- **Chỉ đánh giá cấu hình một lần:** không phát hiện drift sau triển khai.
- **Không kiểm thử restore:** nhầm trạng thái backup thành khả năng phục hồi.
- **Không đánh giá log:** thiếu khả năng phát hiện và điều tra.
- **Bỏ qua region, backup và nhà thầu phụ:** không thấy đầy đủ luồng dữ liệu.
- **Đánh giá thấp concentration risk:** nhiều dịch vụ phụ thuộc cùng một nền tảng.
- **Không có kế hoạch exit:** khó chuyển đổi hoặc lấy lại dữ liệu.
- **Đóng risk khi action hoàn tất:** chưa xác minh hiệu lực kiểm soát.
- **Không gắn risk với owner và KRI:** phát hiện không được theo dõi trong vận hành.

## 31. Checklist cloud risk assessment

Trước khi phê duyệt sử dụng hoặc thay đổi cloud, hãy kiểm tra:

1. Mục tiêu nghiệp vụ và quyết định cần hỗ trợ đã rõ chưa?
2. Provider, deployment model và service model đã được xác định chưa?
3. Phạm vi account, tenant, project, region, workload và môi trường đã rõ chưa?
4. Inventory tài sản, danh tính và phụ thuộc có đầy đủ không?
5. Luồng dữ liệu, phân loại và địa điểm xử lý đã được lập bản đồ chưa?
6. Shared responsibility đã được xác định theo từng kiểm soát chưa?
7. Threat và risk scenario có gắn với tài sản và hậu quả cụ thể không?
8. Inherent risk đã được đánh giá theo khả năng và tác động chưa?
9. Kiểm soát có được kiểm tra về thiết kế, triển khai và vận hành không?
10. Evidence có đúng phạm vi, kỳ và nguồn không?
11. Residual risk có nằm trong khẩu vị và hạn mức không?
12. Nghĩa vụ pháp lý, hợp đồng và yêu cầu khách hàng đã được mapping chưa?
13. IAM, network, data, workload, logging và resilience đã được đánh giá chưa?
14. Nhà cung cấp, nhà thầu phụ và concentration risk đã được xem xét chưa?
15. Có kế hoạch xử lý, owner, thời hạn và điều kiện xác minh không?
16. Có KRI, trigger, lịch review và cơ chế continuous monitoring không?
17. Có kế hoạch backup, restore, failover và exit phù hợp không?
18. Quyết định chấp nhận hoặc ngoại lệ đã đúng thẩm quyền và có thời hạn chưa?

## 32. Bài tập thực hành

Một tổ chức muốn triển khai ứng dụng quản lý hồ sơ nhân sự trên nền tảng SaaS. Ứng dụng lưu thông tin nhân viên, hồ sơ lương, tài liệu hợp đồng và cho phép nhà cung cấp hỗ trợ từ xa. Nhà cung cấp sử dụng một cloud provider và một đơn vị hỗ trợ kỹ thuật ở quốc gia khác.

Hãy xây dựng cloud risk assessment bằng cách:
1. Xác định mô hình dịch vụ, phạm vi và các bên tham gia.
2. Lập danh sách tài sản, dữ liệu, danh tính và luồng dữ liệu.
3. Xác định shared responsibility giữa tổ chức, SaaS provider và cloud provider.
4. Viết ít nhất năm risk scenario theo nguyên nhân, sự kiện và hậu quả.
5. Đánh giá inherent likelihood và impact.
6. Xác định kiểm soát và evidence cần thu thập.
7. Đánh giá residual risk và đề xuất treatment.
8. Xác định nghĩa vụ, điều khoản hợp đồng và điều kiện chuyển dữ liệu.
9. Đặt KRI, trigger và lịch giám sát.
10. Đề xuất điều kiện trước khi go-live và kế hoạch exit.

Kết quả nên được ghi vào Cloud Risk Register và liên kết với Asset Register, Data Catalog, Vendor Register, Control Register và Compliance Obligations Register. Những nội dung chưa có bằng chứng cần được ghi là chưa xác minh, không tự đánh dấu đạt.

Cloud risk assessment giúp tổ chức hiểu rủi ro phát sinh từ cả nền tảng, cấu hình, workload, dữ liệu và các phụ thuộc bên ngoài. Khi phạm vi và trách nhiệm được xác định, kịch bản rủi ro được gắn với tài sản, kiểm soát được kiểm chứng bằng evidence, residual risk được phê duyệt đúng thẩm quyền và thay đổi được giám sát liên tục, tổ chức có thể sử dụng cloud với mức rủi ro được quản lý và giải trình xuyên suốt vòng đời.
