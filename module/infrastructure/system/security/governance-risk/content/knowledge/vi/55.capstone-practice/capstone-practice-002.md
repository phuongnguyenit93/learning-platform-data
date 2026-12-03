# Lập risk taxonomy

Risk taxonomy là hệ thống phân loại rủi ro có cấu trúc, dùng chung để tổ chức nhận diện, ghi nhận, tổng hợp, phân tích và báo cáo rủi ro nhất quán. Trong quản trị rủi ro an toàn thông tin, taxonomy giúp các đơn vị mô tả rủi ro theo cùng một ngôn ngữ, nhận ra những nhóm phơi nhiễm lặp lại, xác định owner phù hợp và liên kết rủi ro với tài sản, dịch vụ, kiểm soát, khẩu vị và quyết định xử lý.

Bài thực hành này hướng dẫn xây dựng một risk taxonomy có thể sử dụng trong module **SECURITY_GOVERNANCE_RISK**. Người học sẽ đi từ mục tiêu quản trị và phạm vi, thiết kế các cấp phân loại, viết định nghĩa và quy tắc gán nhãn, thử nghiệm với kịch bản thực tế, sau đó đưa taxonomy vào Risk Register và quy trình báo cáo. Một taxonomy hữu ích cần đủ ổn định để so sánh theo thời gian, đồng thời đủ linh hoạt để phản ánh công nghệ, mô hình kinh doanh và mối đe dọa mới.

## 1. Mục tiêu thực hành

Sau bài thực hành, người học có thể:

1. Giải thích mục đích của risk taxonomy và phân biệt taxonomy với risk register, risk assessment, control framework và threat catalog.
2. Xác định phạm vi, người sử dụng và quyết định quản trị mà taxonomy cần hỗ trợ.
3. Thiết kế cấu trúc phân cấp có domain, subdomain và mã định danh ổn định.
4. Viết định nghĩa, phạm vi bao gồm, phạm vi loại trừ và ví dụ cho từng nhóm.
5. Phân biệt nhóm rủi ro với nguyên nhân, sự kiện, hậu quả, tài sản và kiểm soát.
6. Gán một kịch bản rủi ro vào taxonomy theo quy tắc nhất quán.
7. Xử lý rủi ro liên miền mà không tạo bản ghi trùng hoặc làm sai lệch thống kê.
8. Kiểm thử taxonomy bằng các tình huống đa dạng và đo mức độ bao phủ.
9. Tạo cấu trúc dữ liệu để sử dụng taxonomy trong Risk Register.
10. Thiết lập quản trị thay đổi, owner và chu kỳ rà soát taxonomy.

Sản phẩm cuối cùng là một **Risk Taxonomy Pack** gồm cây phân loại, từ điển định nghĩa, quy tắc gán nhãn, ví dụ ánh xạ, mẫu dữ liệu Risk Register và kế hoạch quản trị.

## 2. Bối cảnh bài tập

Giả định một doanh nghiệp cung cấp nền tảng thanh toán số cho khách hàng cá nhân và doanh nghiệp. Dịch vụ chạy trên cloud, tích hợp với ngân hàng và đối tác thanh toán, sử dụng ứng dụng di động, API, hệ thống định danh, cơ sở dữ liệu giao dịch và nhà cung cấp hỗ trợ kỹ thuật.

Tổ chức đang gặp các vấn đề:
- Các đơn vị dùng tên nhóm rủi ro khác nhau cho cùng một vấn đề.
- Một số rủi ro được phân loại theo công nghệ, số khác theo nguyên nhân hoặc hậu quả.
- Báo cáo cấp lãnh đạo khó tổng hợp vì các nhóm không tương thích.
- Rủi ro nhà cung cấp, quyền truy cập, dữ liệu và liên tục kinh doanh bị ghi nhận chồng lấn.
- Không thể so sánh xu hướng theo quý vì taxonomy thay đổi không có kiểm soát.
- Risk owner chưa rõ khi rủi ro liên quan nhiều đơn vị.

Ban lãnh đạo yêu cầu xây taxonomy chung để dùng cho Risk Register, đánh giá rủi ro, báo cáo, kế hoạch xử lý và kiểm tra kiểm soát. Taxonomy phải áp dụng cho rủi ro an toàn thông tin và các rủi ro liên quan trực tiếp đến khả năng bảo vệ thông tin, dịch vụ, dữ liệu và nghĩa vụ của tổ chức.

### 2.1. Phạm vi giả định

Bao gồm:
- Governance, chiến lược, chính sách và trách nhiệm.
- Quản lý tài sản, dữ liệu và thông tin.
- Danh tính, truy cập và đặc quyền.
- Công nghệ, cloud, mạng, ứng dụng và cấu hình.
- Mối đe dọa, lỗ hổng, phát hiện và ứng phó.
- Nhà cung cấp, bên xử lý dữ liệu và chuỗi cung ứng.
- Quyền riêng tư, pháp lý, hợp đồng và tuân thủ.
- Liên tục kinh doanh, phục hồi và khả năng chống chịu.
- Con người, nhận thức, quy trình và yếu tố vật lý có liên quan.

Ngoài phạm vi của taxonomy này:
- Rủi ro đầu tư hoặc biến động thị trường không liên quan đến an toàn thông tin.
- Rủi ro tín dụng và định giá sản phẩm, trừ phần phát sinh trực tiếp từ gian lận hoặc sự cố hệ thống.
- Rủi ro an toàn lao động thông thường, trừ khi ảnh hưởng đến bảo vệ cơ sở hoặc dịch vụ thông tin.
- Rủi ro chiến lược chung không có mối liên hệ với phạm vi bảo mật, dữ liệu, công nghệ hoặc liên tục kinh doanh.

Nếu một rủi ro có cả khía cạnh nằm trong và ngoài phạm vi, chỉ ghi phần thuộc phạm vi taxonomy này và liên kết đến hệ thống phân loại chuyên môn khác khi cần. Không mở rộng taxonomy để bao phủ mọi loại rủi ro của doanh nghiệp.

## 3. Risk taxonomy là gì?

**Risk taxonomy** là cấu trúc phân loại có kiểm soát, mô tả các nhóm rủi ro và quan hệ giữa chúng. Taxonomy cung cấp các danh mục và định nghĩa để nhiều người có thể gán cùng một kịch bản vào cùng một nhóm theo quy tắc đã thống nhất.

Taxonomy trả lời:
- Rủi ro thuộc miền nào?
- Nhóm nhỏ hơn nào mô tả đúng bản chất?
- Nhóm đó bao gồm và không bao gồm những gì?
- Ai quản lý định nghĩa và dữ liệu phân loại?
- Khi một rủi ro liên quan nhiều miền, chọn nhóm chính theo nguyên tắc nào?

Taxonomy không tự đánh giá khả năng xảy ra, tác động hay mức rủi ro. Nó chỉ tạo cấu trúc để các hoạt động đánh giá và báo cáo có thể so sánh.

## 4. Phân biệt taxonomy với các thành phần quản trị khác

| Thành phần | Mục đích | Ví dụ |
|---|---|---|
| Risk taxonomy | Chuẩn hóa nhóm rủi ro | Identity and Access Management |
| Risk register | Ghi từng rủi ro cụ thể và trạng thái quản trị | Tài khoản đặc quyền không có MFA có thể bị chiếm đoạt |
| Risk assessment | Phân tích khả năng, tác động và mức rủi ro | Likelihood = High, Impact = Severe |
| Threat catalog | Liệt kê tác nhân, nguồn và phương thức đe dọa | Credential theft, phishing |
| Vulnerability catalog | Liệt kê điểm yếu có thể bị khai thác | Cấu hình lưu trữ công khai |
| Control framework | Phân loại mục tiêu và biện pháp kiểm soát | Access control, logging, backup |
| Asset register | Ghi tài sản và owner | Payment API, customer database |
| Incident register | Ghi sự kiện đã xảy ra | Tài khoản quản trị bị xâm nhập |
| Issue / finding register | Ghi thiếu sót hoặc phát hiện cần khắc phục | Thiếu quy trình rà soát quyền |

Một finding có thể dẫn đến một hoặc nhiều risk records. Một incident có thể là bằng chứng cho thấy một kịch bản rủi ro đã xảy ra. Một control có thể giảm nhiều rủi ro. Các thành phần cần được liên kết bằng ID, không gộp thành một danh sách duy nhất.

## 5. Nguyên tắc thiết kế taxonomy

Áp dụng các nguyên tắc sau trong toàn bộ bài thực hành:

- **Phù hợp mục tiêu:** mỗi nhóm phải hỗ trợ một nhu cầu phân tích hoặc quyết định rõ ràng.
- **Nhất quán về cơ sở phân loại:** các nhánh cùng cấp nên được xây theo một logic tương tự.
- **Không chồng lấn không cần thiết:** định nghĩa phải giúp người dùng chọn nhóm chính.
- **Đủ bao phủ:** các kịch bản quan trọng trong phạm vi đều có vị trí phù hợp.
- **Đơn giản vừa đủ:** không tạo quá nhiều cấp hoặc nhóm quá nhỏ khi chưa có nhu cầu.
- **Ổn định:** mã định danh không thay đổi chỉ vì tên hiển thị được chỉnh sửa.
- **Có thể mở rộng:** có quy trình thêm nhóm mới mà không phá vỡ dữ liệu lịch sử.
- **Có định nghĩa vận hành:** mỗi nhóm có mô tả, tiêu chí bao gồm, loại trừ và ví dụ.
- **Trung lập với công nghệ:** không gắn taxonomy vào một nhà cung cấp hoặc sản phẩm cụ thể.
- **Có thể ánh xạ:** liên kết được với asset, threat, control, obligation, business service và owner.
- **Có quản trị:** thay đổi được đề xuất, rà soát, phê duyệt và ghi phiên bản.
- **Có thể kiểm thử:** taxonomy phải được thử với dữ liệu và tình huống thực tế.

Không có một cây taxonomy duy nhất phù hợp với mọi tổ chức. Cấu trúc cần phản ánh mục tiêu, mức độ phức tạp, ngành nghề và yêu cầu báo cáo. Các miền trong bài này là mẫu tham khảo để thực hành, không phải danh sách bắt buộc cho mọi doanh nghiệp.

## 6. Chọn cơ sở phân loại trước khi tạo cây

Một lỗi phổ biến là đặt các khái niệm khác loại cạnh nhau ở cùng cấp, ví dụ “Cloud”, “Phishing”, “Mất dữ liệu”, “Nhà cung cấp” và “Không tuân thủ”. Những mục này lần lượt có thể là công nghệ, phương thức tấn công, hậu quả, bên thứ ba và trạng thái nghĩa vụ.

Trước khi tạo taxonomy, cần quyết định **trục phân loại chính**. Với bài tập này, trục chính là **miền rủi ro theo năng lực hoặc lĩnh vực quản trị chịu trách nhiệm**.

Các chiều khác được ghi thành thuộc tính hoặc tag:
- Nguồn đe dọa: nội bộ, bên ngoài, nhà cung cấp, tự nhiên.
- Nguyên nhân: con người, quy trình, công nghệ, bên thứ ba, môi trường.
- Sự kiện: truy cập trái phép, thay đổi trái phép, gián đoạn, tiết lộ dữ liệu.
- Hậu quả: mất bí mật, mất toàn vẹn, mất sẵn sàng, vi phạm quyền riêng tư, tổn thất tài chính.
- Tài sản: dữ liệu, ứng dụng, hạ tầng, danh tính, dịch vụ.
- Loại kiểm soát: phòng ngừa, phát hiện, ứng phó, phục hồi.

Như vậy, taxonomy chính có thể phân loại theo miền quản trị, còn các chiều khác hỗ trợ phân tích đa chiều. Một rủi ro có thể được lọc theo “Cloud”, “Phishing” hoặc “Mất dữ liệu” bằng tag phù hợp mà không phải tạo nhiều bản ghi hoặc nhiều nhánh taxonomy trùng lặp.

## 7. Cấu trúc phân cấp và quy tắc đặt mã

Một cấu trúc thực hành thường có ba cấp:

- **Level 1 — Risk domain:** miền rủi ro lớn, có thể dùng cho báo cáo quản trị.
- **Level 2 — Risk category:** nhóm rủi ro cụ thể hơn, hỗ trợ phân công và phân tích.
- **Level 3 — Risk subcategory:** nhóm hẹp để hướng dẫn gán nhãn, chỉ tạo khi thực sự cần.

Ví dụ:

| Mã | Cấp | Tên |
|---|---|---|
| GOV | Domain | Governance and Strategy |
| GOV-01 | Category | Policy and Governance |
| GOV-01-01 | Subcategory | Policy lifecycle and approval |
| IAM | Domain | Identity and Access |
| IAM-02 | Category | Privileged Access |
| IAM-02-01 | Subcategory | Excessive privileged permissions |

Quy tắc mã:
1. Dùng mã ngắn, duy nhất và không mang ý nghĩa thay đổi theo thời gian.
2. Không tái sử dụng mã đã ngừng hiệu lực.
3. Tên có thể đổi nhưng ID cần giữ ổn định.
4. Mỗi mục có parent ID, owner, trạng thái và ngày hiệu lực.
5. Không nhúng điểm rủi ro, năm hoặc tên người vào mã.
6. Có quy tắc xử lý mục đã gộp, tách hoặc ngừng sử dụng.

Không cần ép mọi domain có số category hoặc subcategory bằng nhau. Cấp sâu hơn chỉ nên xuất hiện khi giúp người dùng phân biệt và ra quyết định tốt hơn.

## 8. Đề xuất cây Risk Taxonomy cho bài thực hành

Cây dưới đây là taxonomy khởi đầu cho doanh nghiệp thanh toán số. Có thể điều chỉnh sau khi kiểm thử, nhưng mọi thay đổi cần có lý do và người phê duyệt.

| Domain ID | Domain | Phạm vi chính |
|---|---|---|
| GOV | Governance and Strategy | Quản trị, chiến lược, chính sách, khẩu vị và trách nhiệm |
| AST | Asset and Information Management | Tài sản, phân loại, sở hữu và vòng đời thông tin |
| IAM | Identity and Access Management | Danh tính, xác thực, phân quyền và đặc quyền |
| DAT | Data Protection and Privacy | Bảo vệ dữ liệu, quyền riêng tư và vòng đời dữ liệu |
| TEC | Technology and Infrastructure | Hạ tầng, cloud, nền tảng, cấu hình và năng lực công nghệ |
| APP | Application and Software Security | Ứng dụng, API, mã nguồn, SDLC và thành phần phần mềm |
| NET | Network and Connectivity | Mạng, kết nối, phân đoạn và dịch vụ truyền thông |
| THR | Threat and Security Operations | Mối đe dọa, lỗ hổng, phát hiện, điều tra và ứng phó |
| TPR | Third-party and Supply Chain | Nhà cung cấp, nhà thầu phụ và chuỗi cung ứng |
| REG | Legal, Regulatory and Contractual | Nghĩa vụ pháp lý, quy định, hợp đồng và tuân thủ |
| BCR | Business Continuity and Resilience | Liên tục kinh doanh, phục hồi và khả năng chống chịu |
| PPL | People and Organizational Practices | Nhân sự, nhận thức, hành vi và quy trình |
| PHY | Physical and Environmental Security | Cơ sở vật lý, thiết bị và môi trường |
| CHG | Change, Project and Configuration Governance | Dự án, thay đổi, cấu hình và triển khai |

Một taxonomy có thể có 10–15 domain nếu tổ chức cần báo cáo ở mức này. Nếu có quá nhiều domain nhỏ, nên xem xét gộp. Nếu một domain chứa nhiều nhóm khác biệt và có owner riêng, có thể tách thành domain mới sau khi đánh giá tác động.

### 8.1. GOV — Governance and Strategy

| Category ID | Category | Nội dung |
|---|---|---|
| GOV-01 | Policy and Governance | Thiếu, lỗi thời hoặc không áp dụng chính sách |
| GOV-02 | Risk Appetite and Oversight | Khẩu vị, hạn mức và giám sát rủi ro không phù hợp |
| GOV-03 | Roles and Accountability | Vai trò, quyền quyết định và trách nhiệm không rõ |
| GOV-04 | Risk Process and Reporting | Quy trình, dữ liệu và báo cáo rủi ro không nhất quán |
| GOV-05 | Security Strategy and Resources | Chiến lược, ngân sách hoặc năng lực không đáp ứng mục tiêu |

### 8.2. AST — Asset and Information Management

| Category ID | Category | Nội dung |
|---|---|---|
| AST-01 | Asset Inventory and Ownership | Thiếu inventory, owner hoặc phân loại tài sản |
| AST-02 | Asset Lifecycle | Tạo, thay đổi, chuyển giao hoặc loại bỏ tài sản không được quản lý |
| AST-03 | Information Classification | Phân loại và gắn nhãn thông tin sai hoặc thiếu |
| AST-04 | Asset Dependency and Criticality | Không nhận diện đúng mức trọng yếu và phụ thuộc |

### 8.3. IAM — Identity and Access Management

| Category ID | Category | Nội dung |
|---|---|---|
| IAM-01 | Identity Lifecycle | Tạo, thay đổi và thu hồi danh tính không đúng hạn |
| IAM-02 | Authentication | MFA, mật khẩu, federation hoặc xác thực yếu |
| IAM-03 | Authorization and Least Privilege | Quyền truy cập quá rộng hoặc không phù hợp |
| IAM-04 | Privileged Access | Quyền quản trị và tài khoản khẩn cấp không được kiểm soát |
| IAM-05 | Service and Workload Identity | Danh tính máy, service account và secret không an toàn |

### 8.4. DAT — Data Protection and Privacy

| Category ID | Category | Nội dung |
|---|---|---|
| DAT-01 | Data Access and Disclosure | Truy cập hoặc tiết lộ dữ liệu trái phép |
| DAT-02 | Data Integrity and Processing | Dữ liệu bị sửa đổi, xử lý sai hoặc mất tính toàn vẹn |
| DAT-03 | Encryption and Key Management | Mã hóa, khóa và quyền giải mã không phù hợp |
| DAT-04 | Data Retention and Disposal | Lưu giữ, hoàn trả hoặc xóa dữ liệu không đúng |
| DAT-05 | Privacy and Data Subject Rights | Xử lý dữ liệu cá nhân không phù hợp hoặc không đáp ứng quyền |
| DAT-06 | Data Sharing and Transfer | Chia sẻ, chuyển giao hoặc chuyển dữ liệu không được kiểm soát |

### 8.5. TEC — Technology and Infrastructure

| Category ID | Category | Nội dung |
|---|---|---|
| TEC-01 | Cloud Platform Governance | Tài khoản, landing zone, shared responsibility và cấu hình cloud |
| TEC-02 | Compute and Storage | Máy chủ, máy ảo, container host và lưu trữ |
| TEC-03 | Platform and Middleware | Runtime, database platform, message broker và dịch vụ nền tảng |
| TEC-04 | Configuration and Hardening | Baseline, drift, hardening và cấu hình sai |
| TEC-05 | Capacity and Technology Lifecycle | Quota, năng lực, hỗ trợ, EOL/EOS và nợ kỹ thuật |

### 8.6. APP — Application and Software Security

| Category ID | Category | Nội dung |
|---|---|---|
| APP-01 | Secure Development Lifecycle | Yêu cầu, thiết kế, kiểm thử và phát hành an toàn |
| APP-02 | Application Vulnerability | Lỗ hổng trong logic hoặc thành phần ứng dụng |
| APP-03 | API and Interface Security | Xác thực, phân quyền, rate limit và bảo vệ API |
| APP-04 | Software Supply Chain | Dependency, package, image, artifact và build pipeline |
| APP-05 | Application Change and Release | Phát hành, rollback và cấu hình ứng dụng không kiểm soát |

### 8.7. NET — Network and Connectivity

| Category ID | Category | Nội dung |
|---|---|---|
| NET-01 | Network Architecture and Segmentation | Ranh giới tin cậy và phân đoạn mạng không phù hợp |
| NET-02 | Network Access and Exposure | Cổng, firewall, public endpoint và truy cập từ xa |
| NET-03 | Connectivity and DNS | VPN, peering, DNS, routing và kết nối đối tác |
| NET-04 | Network Availability and Protection | DDoS, quá tải, lỗi mạng và khả năng dự phòng |

### 8.8. THR — Threat and Security Operations

| Category ID | Category | Nội dung |
|---|---|---|
| THR-01 | Social Engineering and Fraud | Phishing, impersonation và lừa đảo liên quan đến thông tin |
| THR-02 | Malware and Exploitation | Mã độc, khai thác lỗ hổng và xâm nhập |
| THR-03 | Vulnerability Discovery and Remediation | Phát hiện, ưu tiên và xử lý lỗ hổng |
| THR-04 | Security Monitoring and Detection | Logging, telemetry, cảnh báo và giám sát thiếu hiệu lực |
| THR-05 | Incident Response and Forensics | Phân loại, containment, điều tra và bảo toàn bằng chứng |
| THR-06 | Threat Intelligence and Exposure | Nhận diện mối đe dọa và phơi nhiễm không kịp thời |

### 8.9. TPR — Third-party and Supply Chain

| Category ID | Category | Nội dung |
|---|---|---|
| TPR-01 | Vendor Due Diligence | Thẩm định trước khi lựa chọn hoặc gia hạn |
| TPR-02 | Contract and Assurance | Điều khoản, chứng nhận, quyền audit và cam kết bảo mật |
| TPR-03 | Subprocessor and Fourth-party | Nhà thầu phụ và phụ thuộc sâu trong chuỗi cung ứng |
| TPR-04 | Third-party Access | Quyền truy cập và hoạt động hỗ trợ của bên thứ ba |
| TPR-05 | Supplier Resilience and Exit | Khả năng phục hồi, thay thế, chuyển dữ liệu và kết thúc hợp đồng |

### 8.10. REG — Legal, Regulatory and Contractual

| Category ID | Category | Nội dung |
|---|---|---|
| REG-01 | Regulatory Obligations | Nghĩa vụ quy định không được nhận diện hoặc đáp ứng |
| REG-02 | Contractual Obligations | Cam kết với khách hàng và đối tác không được thực hiện |
| REG-03 | Audit and Compliance Evidence | Bằng chứng tuân thủ không đầy đủ hoặc không đáng tin |
| REG-04 | Regulatory Change Management | Thay đổi nghĩa vụ không được cập nhật vào kiểm soát |

### 8.11. BCR — Business Continuity and Resilience

| Category ID | Category | Nội dung |
|---|---|---|
| BCR-01 | Business Impact and Critical Services | Xác định dịch vụ trọng yếu và tác động không chính xác |
| BCR-02 | Recovery and Backup | Backup, restore, RTO và RPO không đáp ứng |
| BCR-03 | Availability and Resilience | Thiết kế dự phòng hoặc năng lực phục hồi không đủ |
| BCR-04 | Crisis and Continuity Response | Kích hoạt, điều phối và truyền thông không hiệu quả |
| BCR-05 | Concentration and Single Points of Failure | Phụ thuộc tập trung và SPOF không được kiểm soát |

### 8.12. PPL — People and Organizational Practices

| Category ID | Category | Nội dung |
|---|---|---|
| PPL-01 | Security Awareness and Competence | Thiếu nhận thức hoặc kỹ năng cần thiết |
| PPL-02 | Human Error and Workload | Sai sót do thiết kế công việc, áp lực hoặc quá tải |
| PPL-03 | Insider and Misconduct | Lạm dụng quyền hoặc hành vi cố ý |
| PPL-04 | Personnel Lifecycle | Tuyển dụng, chuyển vai trò và offboarding không an toàn |
| PPL-05 | Segregation and Key-person Dependency | Phân tách nhiệm vụ hoặc phụ thuộc cá nhân không phù hợp |

### 8.13. PHY — Physical and Environmental Security

| Category ID | Category | Nội dung |
|---|---|---|
| PHY-01 | Facility Access | Kiểm soát vào khu vực và phòng thiết bị |
| PHY-02 | Equipment Protection | Mất, hỏng hoặc can thiệp thiết bị |
| PHY-03 | Environmental Events | Điện, nước, nhiệt độ, cháy và thiên tai |
| PHY-04 | Media and Physical Records | Lưu giữ, vận chuyển và hủy phương tiện vật lý |

### 8.14. CHG — Change, Project and Configuration Governance

| Category ID | Category | Nội dung |
|---|---|---|
| CHG-01 | Change Authorization | Thay đổi không được đánh giá hoặc phê duyệt |
| CHG-02 | Deployment and Release | Triển khai gây lỗi hoặc đưa cấu hình không an toàn vào vận hành |
| CHG-03 | Project and Transformation Risk | Rủi ro bảo mật không được xử lý trong dự án |
| CHG-04 | Configuration Drift and Exception | Sai lệch hoặc ngoại lệ không được theo dõi |

## 9. Viết định nghĩa cho từng nhóm

Tên nhóm đơn thuần không đủ để hướng dẫn phân loại. Mỗi domain và category cần một định nghĩa vận hành.

Một định nghĩa tốt có:
- **Mục đích:** nhóm này dùng để phân loại loại rủi ro nào.
- **Bao gồm:** điều kiện hoặc kịch bản thuộc nhóm.
- **Không bao gồm:** tình huống gần giống nhưng thuộc nhóm khác.
- **Ví dụ:** một hoặc nhiều risk scenario điển hình.
- **Owner:** người chịu trách nhiệm duy trì định nghĩa.
- **Liên kết:** taxonomy hoặc control framework liên quan nếu cần.

Ví dụ định nghĩa:

| Thuộc tính | IAM-04 — Privileged Access |
|---|---|
| Mục đích | Phân loại rủi ro liên quan đến quyền có khả năng thay đổi cấu hình, dữ liệu hoặc quyền của người khác |
| Bao gồm | Tài khoản quản trị dùng chung; quyền đặc quyền không có MFA; quyền không được rà soát; break-glass không được giám sát |
| Không bao gồm | Lỗi đăng nhập thông thường của người dùng không có quyền đặc quyền; rủi ro public exposure do cấu hình mạng |
| Ví dụ | Tài khoản quản trị cloud bị chiếm đoạt và được dùng để thay đổi policy |
| Owner | IAM / Security Control Owner |
| Liên kết | Access Control Policy, PAM Standard, Risk Register |

Định nghĩa cần tránh dùng vòng tròn, ví dụ “rủi ro IAM là mọi rủi ro liên quan IAM”. Hãy mô tả cụ thể phạm vi và ranh giới.

## 10. Phân biệt domain, category và subcategory

Dùng ba câu hỏi để chọn cấp:

- **Domain:** rủi ro thuộc lĩnh vực quản trị lớn nào?
- **Category:** nhóm năng lực hoặc hoạt động nào đang có phơi nhiễm?
- **Subcategory:** phân biệt cụ thể nào cần thiết cho owner, kiểm soát hoặc phân tích?

Không phải category nào cũng cần subcategory. Nếu nhóm nhỏ không tạo ra khác biệt về owner, báo cáo, hành động hoặc xu hướng thì chưa cần tách.

Ví dụ:

| Cấp | Mã | Nội dung |
|---|---|---|
| Domain | IAM | Identity and Access Management |
| Category | IAM-04 | Privileged Access |
| Subcategory | IAM-04-01 | Privileged account lifecycle |
| Subcategory | IAM-04-02 | Privileged session monitoring |
| Subcategory | IAM-04-03 | Emergency access and break-glass |

Không tạo nhánh sâu chỉ vì muốn cây trông chi tiết. Một taxonomy có quá nhiều leaf nodes sẽ làm người dùng chọn sai, giảm chất lượng dữ liệu và tăng chi phí quản trị.

## 11. Phân biệt risk domain với nguyên nhân, sự kiện và hậu quả

Một risk scenario thường có thể mô tả bằng cấu trúc:

**Do [nguyên nhân/điều kiện], [sự kiện rủi ro] có thể xảy ra đối với [tài sản/dịch vụ], dẫn đến [hậu quả].**

Ví dụ:

“Do tài khoản quản trị cloud không áp dụng MFA và quyền được cấp quá rộng, kẻ tấn công có thể chiếm đoạt tài khoản và thay đổi cấu hình lưu trữ, dẫn đến lộ dữ liệu khách hàng và gián đoạn dịch vụ.”

Trong ví dụ này:
- Domain chính: IAM.
- Category chính: IAM-04 Privileged Access hoặc IAM-02 Authentication, tùy nguyên nhân được xác định là trọng tâm.
- Nguyên nhân: MFA không được áp dụng; quyền quá rộng.
- Sự kiện: tài khoản bị chiếm đoạt và cấu hình bị thay đổi.
- Tài sản: tài khoản quản trị, cloud storage, dữ liệu khách hàng.
- Hậu quả: tiết lộ dữ liệu, ảnh hưởng khách hàng, nghĩa vụ và uy tín.
- Tag phụ: Cloud, Data Disclosure, External Threat.
- Control liên quan: MFA, PAM, least privilege, alerting, storage policy.

Không phân loại rủi ro chỉ theo hậu quả. Nếu mọi tình huống có hậu quả “mất dữ liệu” đều nằm trong Data Protection, tổ chức sẽ không nhìn thấy các điểm yếu gốc ở IAM, ứng dụng, nhà cung cấp hoặc vận hành.

## 12. Quy tắc chọn domain chính và tag phụ

Một kịch bản có thể liên quan nhiều domain. Để thống kê không bị đếm nhiều lần, cần chọn một **primary domain/category** và cho phép gắn nhiều tag hoặc secondary mappings.

Quy tắc đề xuất:
1. Chọn miền phản ánh nguồn kiểm soát hoặc năng lực quản trị chịu trách nhiệm chính đối với kịch bản.
2. Nếu nguyên nhân chính đã xác định, ưu tiên miền quản trị có khả năng kiểm soát nguyên nhân đó.
3. Nếu chưa rõ nguyên nhân, chọn miền gần nhất với sự kiện và ghi trạng thái giả định.
4. Gắn secondary domain khi rủi ro có tác động hoặc phụ thuộc đáng kể ở miền khác.
5. Không tạo risk record mới chỉ để đại diện cho từng domain.
6. Khi có nhiều risk scenario độc lập, tạo các bản ghi riêng và liên kết bằng common cause hoặc parent risk.
7. Ghi lý do chọn primary category để reviewer có thể kiểm tra.

Ví dụ, gửi nhầm dữ liệu khách hàng qua email có thể liên quan PPL, DAT và APP. Nếu nguyên nhân chính là người dùng chọn sai người nhận trong quy trình gửi dữ liệu, primary có thể là DAT-06 hoặc PPL-02 tùy thiết kế taxonomy và kết quả phân tích. Tag phụ có thể là Human Error, External Email và Customer Data. Điều quan trọng là tổ chức phải áp dụng một quy tắc thống nhất và ghi rõ rationale.

## 13. Tạo từ điển taxonomy

Tạo một bản ghi cho mỗi node. Các trường khuyến nghị:

| Trường | Ý nghĩa |
|---|---|
| taxonomy_id | Mã duy nhất, ổn định |
| parent_id | Mã node cha |
| level | Domain, Category hoặc Subcategory |
| name | Tên hiển thị |
| definition | Định nghĩa vận hành |
| inclusion_criteria | Điều kiện bao gồm |
| exclusion_criteria | Điều kiện loại trừ |
| examples | Kịch bản minh họa |
| accountable_owner | Người chịu trách nhiệm định nghĩa |
| data_steward | Người quản lý chất lượng phân loại |
| status | Draft, Active, Deprecated |
| effective_from | Ngày bắt đầu hiệu lực |
| effective_to | Ngày hết hiệu lực nếu có |
| version | Phiên bản |
| related_controls | Liên kết kiểm soát |
| related_obligations | Nghĩa vụ liên quan |

Mỗi node phải có một parent hợp lệ, trừ domain ở cấp gốc. Không được có chu trình, ID trùng hoặc node active không có định nghĩa.

## 14. Mẫu dữ liệu taxonomy

Ví dụ một node category có thể được ghi như sau:

~~~yaml
taxonomy_node:
  taxonomy_id: IAM-04
  parent_id: IAM
  level: category
  name: Privileged Access
  definition: >
    Rủi ro phát sinh từ việc cấp, sử dụng, giám sát hoặc thu hồi
    quyền đặc quyền không phù hợp.
  inclusion_criteria:
    - Shared privileged accounts
    - Excessive administrative permissions
    - Missing privileged session monitoring
    - Weak emergency access governance
  exclusion_criteria:
    - Ordinary user authentication failures without privileged impact
    - Network exposure caused solely by firewall configuration
  examples:
    - Administrator account is compromised and used to modify cloud policies
  accountable_owner: IAM Control Owner
  data_steward: GRC Taxonomy Steward
  status: Active
  version: 1
~~~

Đây là mẫu cấu trúc để minh họa. Tổ chức có thể dùng YAML, bảng dữ liệu hoặc GRC platform, nhưng cần giữ cùng định nghĩa, ID và quy tắc quản trị.

## 15. Ánh xạ taxonomy vào Risk Register

Risk Register ghi từng kịch bản rủi ro. Taxonomy được tham chiếu qua ID để hỗ trợ tìm kiếm, tổng hợp và báo cáo.

Các trường taxonomy trong Risk Register nên gồm:
- Primary domain ID.
- Primary category ID.
- Subcategory ID nếu có.
- Secondary domain/category IDs.
- Tags theo nguyên nhân, sự kiện, hậu quả và công nghệ.
- Taxonomy version.
- Classification rationale.
- Reviewer hoặc người xác nhận phân loại.

Ví dụ cấu trúc:

~~~yaml
risk:
  risk_id: RSK-2026-014
  title: Cloud administrator account compromise
  statement: >
    Do tài khoản quản trị không có MFA và quyền quá rộng,
    kẻ tấn công có thể chiếm đoạt tài khoản và thay đổi cấu hình
    cloud, dẫn đến tiết lộ dữ liệu khách hàng.
  taxonomy:
    version: "1.0"
    primary_domain: IAM
    primary_category: IAM-04
    secondary_categories:
      - TEC-01
      - DAT-01
    tags:
      cause:
        - WeakAuthentication
        - ExcessivePrivilege
      event:
        - AccountCompromise
        - UnauthorizedConfigurationChange
      impact:
        - ConfidentialityLoss
        - CustomerImpact
      technology:
        - Cloud
        - ObjectStorage
    rationale: >
      Quyền đặc quyền và cơ chế xác thực là nguyên nhân quản trị chính;
      cloud và data được ghi nhận như miền liên quan.
  owner: IAM Risk Owner
  status: Open
~~~

Không dùng tên hiển thị làm khóa liên kết chính vì tên có thể thay đổi hoặc được dịch. Dùng ID ổn định và lưu phiên bản taxonomy để hiểu dữ liệu lịch sử.

## 16. Quy trình xây dựng taxonomy gồm 10 bước

~~~mermaid
flowchart TD
    A["Xác định mục tiêu và phạm vi"] --> B["Thu thập nhu cầu phân tích"]
    B --> C["Chọn trục phân loại chính"]
    C --> D["Thiết kế domain và category"]
    D --> E["Viết định nghĩa và ranh giới"]
    E --> F["Ánh xạ risk scenario mẫu"]
    F --> G["Kiểm tra bao phủ và chồng lấn"]
    G --> H["Thử nghiệm với các đơn vị"]
    H --> I["Phê duyệt, phát hành phiên bản"]
    I --> J["Vận hành, đo chất lượng và cải tiến"]
~~~

### Bước 1: Xác định mục tiêu và phạm vi

Nêu taxonomy sẽ hỗ trợ quyết định nào: báo cáo hội đồng rủi ro, phân công owner, tổng hợp risk exposure, đánh giá kiểm soát hay đáp ứng yêu cầu kiểm toán. Ghi rõ loại rủi ro thuộc phạm vi và phần loại trừ.

### Bước 2: Thu thập nhu cầu phân tích

Trao đổi với GRC, Security, IT, business owner, privacy, compliance, procurement và internal audit. Hỏi họ cần tổng hợp rủi ro theo lĩnh vực nào, cần so sánh dữ liệu ra sao và nhóm nào chịu trách nhiệm hành động.

### Bước 3: Chọn trục phân loại chính

Quyết định domain phản ánh lĩnh vực quản trị nào. Tách các chiều nguyên nhân, sự kiện, hậu quả, tài sản và công nghệ thành thuộc tính hoặc tag.

### Bước 4: Thiết kế domain và category

Tạo domain ở cấp cao, sau đó phân chia category dựa trên sự khác biệt có ý nghĩa về phạm vi, owner hoặc kiểm soát. Giữ số cấp vừa đủ.

### Bước 5: Viết định nghĩa và ranh giới

Mỗi node cần có definition, inclusion, exclusion, example, owner và trạng thái. Kiểm tra các node gần nhau để tránh chồng lấn.

### Bước 6: Ánh xạ risk scenario mẫu

Lấy kịch bản đại diện từ các miền và gán primary category, secondary category và tag. Ghi lý do phân loại.

### Bước 7: Kiểm tra bao phủ và chồng lấn

Tìm kịch bản không có nhóm phù hợp, nhóm không có ví dụ, hoặc một kịch bản có thể được gán vào nhiều node ngang cấp mà không có quy tắc rõ.

### Bước 8: Thử nghiệm với các đơn vị

Yêu cầu nhiều người phân loại độc lập một tập kịch bản. So sánh kết quả và xác định điểm mơ hồ.

### Bước 9: Phê duyệt và phát hành

GRC taxonomy owner tổng hợp, domain owner rà soát và cấp có thẩm quyền phê duyệt. Phát hành version, ngày hiệu lực và hướng dẫn sử dụng.

### Bước 10: Vận hành và cải tiến

Theo dõi tỷ lệ gán nhãn, yêu cầu “chưa phân loại”, nhóm ít dùng, tranh chấp và thay đổi phạm vi. Chỉ sửa taxonomy qua quy trình change control.

## 17. Bộ kịch bản mẫu để kiểm thử taxonomy

Dùng các kịch bản sau để thử xem taxonomy có đủ bao phủ và có thể áp dụng nhất quán hay không.

| ID | Risk scenario | Primary category gợi ý | Secondary / tags |
|---|---|---|---|
| S-01 | Tài khoản quản trị cloud bị chiếm đoạt do thiếu MFA | IAM-04 | TEC-01, DAT-01; Cloud, AccountCompromise |
| S-02 | Storage chứa dữ liệu khách hàng bị mở công khai do policy sai | TEC-01 hoặc DAT-01 theo quy tắc nguyên nhân chính | DAT-01; Misconfiguration, DataDisclosure |
| S-03 | Developer đưa secret vào repository công khai | APP-04 | IAM-05, THR-02; SecretExposure |
| S-04 | Nhân viên gửi tệp khách hàng đến nhầm địa chỉ email | DAT-06 | PPL-02; HumanError, DataDisclosure |
| S-05 | Nhà cung cấp hỗ trợ truy cập production mà không có phê duyệt | TPR-04 | IAM-03, GOV-03; ThirdPartyAccess |
| S-06 | Dịch vụ thanh toán ngừng do phụ thuộc một region cloud | BCR-05 | TEC-01, BCR-03; Concentration, Availability |
| S-07 | Log quản trị không được tập trung nên hoạt động bất thường không bị phát hiện | THR-04 | TEC-01; LoggingGap, DetectionFailure |
| S-08 | Quy định mới có hiệu lực nhưng control mapping không được cập nhật | REG-04 | GOV-04; RegulatoryChange |
| S-09 | Nhân viên nghỉ việc nhưng quyền truy cập còn hiệu lực | IAM-01 | PPL-04; DelayedDeprovisioning |
| S-10 | Backup không thể khôi phục trong thời gian yêu cầu | BCR-02 | TEC-02; RecoveryFailure |
| S-11 | Nhà thầu phụ của provider gặp sự cố làm lộ dữ liệu | TPR-03 | DAT-01, REG-01; SubprocessorIncident |
| S-12 | Thay đổi firewall khẩn cấp không được ghi nhận hoặc review | CHG-01 | NET-02, GOV-03; EmergencyChange |
| S-13 | Khóa mã hóa bị xóa hoặc không thể khôi phục | DAT-03 | BCR-02, TEC-03; KeyLoss |
| S-14 | Phòng thiết bị bị truy cập trái phép | PHY-01 | AST-01; PhysicalAccess |
| S-15 | Nhân viên SOC thiếu kỹ năng phân loại cảnh báo quan trọng | PPL-01 | THR-05; CompetenceGap |
| S-16 | Một người duy nhất nắm quy trình khôi phục quan trọng | PPL-05 | BCR-04; KeyPersonDependency |

Các category gợi ý có thể thay đổi sau khi tổ chức thống nhất định nghĩa. Mục đích của bảng là kiểm thử logic phân loại, không phải buộc mọi tổ chức phải dùng đúng các mã này.

## 18. Kiểm tra chồng lấn bằng các câu hỏi phân loại

Khi hai category có vẻ phù hợp, hãy hỏi:

1. Chúng có cùng định nghĩa nhưng khác tên không?
2. Một category có phải là nguyên nhân hoặc hậu quả của category kia không?
3. Chúng có khác nhau về owner, control hoặc quyết định quản trị không?
4. Có thể dùng một category chính và tag phụ không?
5. Người dùng có thể phân biệt hai nhóm chỉ từ định nghĩa và ví dụ không?
6. Nếu một kịch bản được gán vào cả hai nhóm, báo cáo có bị đếm trùng không?
7. Có cần tạo subcategory hay chỉ cần thêm tag?

Ví dụ, “Cloud configuration” và “Data exposure” có thể cùng xuất hiện trong một sự kiện. Nếu taxonomy chính theo miền quản trị, cấu hình cloud có thể là primary khi cấu hình sai là nguyên nhân chính; tiết lộ dữ liệu là hậu quả hoặc secondary mapping. Nếu tổ chức chọn miền Data Protection là primary cho mọi sự cố dữ liệu, cần áp dụng quy tắc đó nhất quán và giữ nguyên nguyên nhân ở tag riêng.

## 19. Kiểm tra độ bao phủ

Coverage test xác định liệu taxonomy có thể phân loại các kịch bản quan trọng trong phạm vi hay không.

Có thể dùng bảng:

| Kiểm tra | Câu hỏi | Kết quả cần ghi |
|---|---|---|
| Scenario coverage | Mỗi kịch bản có primary category phù hợp không? | Assigned / Unassigned |
| Definition coverage | Mỗi category có định nghĩa và ví dụ không? | Complete / Gap |
| Owner coverage | Mỗi domain/category có owner không? | Assigned / Unassigned |
| Control linkage | Nhóm có thể liên kết với kiểm soát liên quan không? | Mapped / Not mapped |
| Business relevance | Có liên kết được với tài sản hoặc dịch vụ không? | Mapped / Not mapped |
| Reporting usability | Nhóm có tạo ra góc nhìn báo cáo có ích không? | Useful / Review |
| Duplicate risk | Có nhóm gần như trùng nhau không? | None / Candidate merge |

Không nên cố đạt 100% coverage bằng cách tạo một category “Other” quá rộng. Nếu kịch bản chưa phân loại được, ghi nhận gap, phân tích xem taxonomy thiếu nhóm hay người dùng thiếu hướng dẫn. “Other” chỉ nên là trạng thái tạm thời có owner và thời hạn xử lý.

## 20. Đánh giá mức nhất quán giữa người phân loại

Taxonomy cần được nhiều người áp dụng tương tự nhau.

Cách thử:
1. Chọn 15–30 risk scenarios đại diện cho nhiều domain.
2. Yêu cầu ít nhất hai người phân loại độc lập.
3. Không cho người phân loại xem kết quả của nhau trước khi hoàn tất.
4. So sánh primary domain/category và lý do.
5. Ghi trường hợp bất đồng.
6. Xác định nguyên nhân: định nghĩa mơ hồ, thiếu ví dụ, trục phân loại không rõ hay kiến thức người dùng khác nhau.
7. Sửa hướng dẫn hoặc taxonomy nếu cần.
8. Lặp lại với một tập scenario mới.

Có thể dùng tỷ lệ đồng thuận đơn giản:

[
Agreement Rate = rac{	ext{Số trường hợp có cùng phân loại chính}}{	ext{Tổng số trường hợp được phân loại}} 	imes 100%
]

Ví dụ, hai người cùng phân loại đúng primary category cho 24 trong 30 tình huống, tỷ lệ đồng thuận là 80%. Đây là chỉ báo hỗ trợ, không phải bằng chứng duy nhất về chất lượng. Với taxonomy lớn hoặc quyết định có tác động cao, có thể dùng phương pháp thống kê đồng thuận phù hợp và phân tích cả bất đồng có trọng số.

## 21. Chuyển taxonomy thành quy tắc vận hành Risk Register

Khi taxonomy được phê duyệt, cần tích hợp vào biểu mẫu và quy trình:

- Trường primary domain là bắt buộc đối với risk record thuộc phạm vi.
- Category phải là node con hợp lệ của domain đã chọn.
- Subcategory chỉ bắt buộc khi có node áp dụng và quy tắc yêu cầu.
- Tag phụ có danh mục kiểm soát, không cho nhập tự do tùy tiện.
- Người lập ghi classification rationale khi phân loại không hiển nhiên.
- Risk owner xác nhận nội dung và miền chịu trách nhiệm.
- GRC steward kiểm tra chất lượng taxonomy và dữ liệu.
- Risk Committee nhận báo cáo theo domain và mức độ rủi ro.
- Thay đổi taxonomy không tự động viết lại dữ liệu lịch sử mà không có migration plan.

Validation rule nên ngăn:
- ID không tồn tại.
- Category không thuộc domain đã chọn.
- Node đã deprecated được dùng cho risk mới.
- Thiếu taxonomy version.
- Primary category bị để trống mà không có lý do.
- Tag tự do tạo ra nhiều biến thể cùng nghĩa.

## 22. Phân công trách nhiệm quản trị taxonomy

| Vai trò | Trách nhiệm |
|---|---|
| Board / Risk Committee | Phê duyệt định hướng và thay đổi có ảnh hưởng lớn đến báo cáo quản trị |
| Chief Risk Officer / Risk leadership | Bảo trợ taxonomy và bảo đảm phù hợp phương pháp quản trị rủi ro |
| GRC taxonomy owner | Chịu trách nhiệm cấu trúc, định nghĩa, phiên bản và quy trình thay đổi |
| Domain owner | Rà soát nội dung chuyên môn của domain |
| Risk owner | Gán và xác nhận phân loại cho risk thuộc trách nhiệm |
| Data steward | Kiểm tra tính đầy đủ, nhất quán và chất lượng dữ liệu |
| Security / Technology specialists | Thẩm định thuật ngữ và ranh giới kỹ thuật |
| Compliance / Privacy / Legal | Rà soát nhóm nghĩa vụ và rủi ro liên quan |
| Internal audit | Đánh giá độc lập việc áp dụng và khả năng truy nguyên |

Người lập risk record có thể đề xuất category, nhưng việc thay đổi định nghĩa taxonomy phải qua owner và phê duyệt theo thẩm quyền. Không để mỗi đơn vị tự tạo nhánh riêng mà không có quản trị chung.

## 23. Quản lý phiên bản và thay đổi taxonomy

Taxonomy cần thay đổi có kiểm soát. Một nhóm mới có thể cần thiết khi xuất hiện công nghệ hoặc nghĩa vụ mới, nhưng việc thay đổi không nên làm mất khả năng so sánh lịch sử.

Các trigger:
- Mô hình kinh doanh hoặc dịch vụ thay đổi.
- Công nghệ, kiến trúc hoặc nhà cung cấp mới.
- Xuất hiện nhóm rủi ro trọng yếu chưa được bao phủ.
- Category có quá nhiều bản ghi và cần phân tách.
- Hai category bị trùng và cần gộp.
- Owner hoặc mô hình trách nhiệm thay đổi.
- Nghĩa vụ hoặc chuẩn quản trị mới yêu cầu góc nhìn khác.
- Dữ liệu cho thấy người dùng thường phân loại sai.

Quy trình thay đổi:
1. Gửi đề xuất có lý do và ví dụ risk scenarios.
2. Phân tích tác động đến node cha/con, báo cáo, workflow và dữ liệu.
3. Domain owner và taxonomy owner rà soát.
4. Thử nghiệm trên bản sao dữ liệu hoặc môi trường thử.
5. Xác định cách ánh xạ dữ liệu cũ.
6. Phê duyệt và đặt ngày hiệu lực.
7. Công bố release note và hướng dẫn.
8. Cập nhật hệ thống và đào tạo người dùng.
9. Kiểm tra dữ liệu sau migration.
10. Lưu phiên bản cũ để truy nguyên.

Khi gộp hai category, giữ mapping từ ID cũ sang ID mới. Khi tách category, xác định tiêu chí phân bổ bản ghi cũ; nếu không đủ thông tin, đánh dấu cần review thay vì tự gán tùy tiện.

## 24. Đo lường chất lượng taxonomy

Có thể dùng các chỉ số sau:

| Chỉ số | Cách đo | Ý nghĩa |
|---|---|---|
| Classification coverage | Risk records có primary category hợp lệ / risk records thuộc phạm vi | Mức độ bao phủ |
| Unclassified rate | Risk records chưa phân loại / tổng risk records thuộc phạm vi | Khoảng trống phân loại |
| Classification agreement | Số scenario được phân loại giống nhau / tổng scenario kiểm thử | Mức nhất quán |
| Reclassification rate | Risk records phải đổi category sau review / số records được review | Mức độ mơ hồ hoặc sai phân loại |
| Duplicate category candidates | Số cặp category được đề xuất gộp | Dấu hiệu chồng lấn |
| Orphan node count | Số node không có parent hợp lệ hoặc owner | Chất lượng cấu trúc |
| Definition completeness | Node có đủ definition, inclusion, exclusion và owner / tổng node active | Chất lượng từ điển |
| Change lead time | Thời gian từ đề xuất đến quyết định thay đổi | Hiệu quả quản trị |
| Deprecated node usage | Số risk mới dùng node đã hết hiệu lực | Hiệu quả kiểm soát hệ thống |

Không tối ưu coverage bằng cách buộc người dùng chọn đại một category. Cần theo dõi cả tính đúng, tính nhất quán và tỷ lệ phải phân loại lại.

## 25. Báo cáo rủi ro theo taxonomy

Taxonomy cho phép tổng hợp Risk Register theo miền, category và các tag. Một báo cáo có thể hiển thị:
- Số risk theo domain và mức độ.
- Tổng exposure hoặc mức rủi ro theo phương pháp đã phê duyệt.
- Số risk vượt khẩu vị.
- Risk cao không có owner hoặc treatment plan.
- Risk action quá hạn theo domain.
- Xu hướng risk mới, risk đóng và risk tái mở.
- Phân bố theo business service, asset criticality và vendor.
- Rủi ro liên quan đến cùng nguyên nhân hoặc điểm phụ thuộc chung.

Khi tổng hợp, cần tránh:
- Cộng điểm ordinal như thể đó là giá trị tiền tệ.
- Đếm một risk nhiều lần vì có nhiều secondary categories.
- So sánh hai kỳ dùng taxonomy version khác nhau mà không có mapping.
- Diễn giải số lượng risk cao tăng là mức an toàn giảm mà không xem xét chất lượng nhận diện.
- Dùng số lượng risk thấp để kết luận kiểm soát tốt.

Báo cáo nên nêu taxonomy version, phạm vi, kỳ dữ liệu, quy tắc đếm và giới hạn. Primary category thường dùng cho thống kê tổng không trùng; secondary mapping dùng cho phân tích giao thoa.

## 26. Ví dụ hoàn chỉnh: phân loại rủi ro chiếm đoạt tài khoản quản trị

### 26.1. Mô tả tình huống

Một doanh nghiệp sử dụng cloud để vận hành nền tảng thanh toán. Một tài khoản quản trị được miễn MFA vì lý do tương thích cũ, có quyền trên nhiều subscription và không được giám sát phiên đầy đủ. Kẻ tấn công chiếm đoạt thông tin xác thực, thay đổi policy storage và truy cập dữ liệu khách hàng.

### 26.2. Phân tích scenario

| Thành phần | Nội dung |
|---|---|
| Tài sản | Tài khoản quản trị, cloud tenant, storage, dữ liệu khách hàng |
| Nguyên nhân | MFA exception kéo dài, quyền quá rộng, giám sát phiên yếu |
| Sự kiện | Tài khoản quản trị bị chiếm và dùng để thay đổi cấu hình |
| Hậu quả | Tiết lộ dữ liệu, gián đoạn dịch vụ, chi phí điều tra và nghĩa vụ thông báo |
| Primary domain | IAM |
| Primary category | IAM-04 Privileged Access |
| Secondary category | TEC-01 Cloud Platform Governance; DAT-01 Data Access and Disclosure |
| Tags | ExternalThreat, CredentialCompromise, WeakAuthentication, ExcessivePrivilege, Cloud, CustomerData |
| Control references | MFA, PAM, JIT, access review, session logging, storage policy |
| Owner đề xuất | IAM Risk Owner phối hợp Cloud Platform Owner và Data Owner |

### 26.3. Lý do chọn primary category

IAM-04 được chọn vì tài khoản đặc quyền và cơ chế quản trị quyền là trọng tâm của kịch bản. Cloud và Data là miền liên quan quan trọng, nhưng không tạo thêm risk records chỉ để đếm cùng một sự kiện. Nếu điều tra sau đó cho thấy nguyên nhân chính là policy cloud được thiết kế sai độc lập với tài khoản quản trị, có thể mở một risk scenario riêng và liên kết common cause khi phù hợp.

### 26.4. Hành động quản trị

- Rà soát và loại bỏ MFA exception không còn cần thiết.
- Giới hạn quyền theo subscription và nhiệm vụ.
- Áp dụng PAM hoặc JIT cho quyền đặc quyền.
- Bật giám sát phiên và cảnh báo thay đổi policy.
- Rà soát quyền truy cập dữ liệu và cấu hình storage.
- Kiểm tra phạm vi dữ liệu bị truy cập.
- Ghi nhận residual risk và phê duyệt theo thẩm quyền.
- Cập nhật taxonomy nếu quy trình thử nghiệm cho thấy ranh giới category chưa rõ.

## 27. Bài thực hành: xây Risk Taxonomy Pack

Thực hiện theo các phần sau. Dùng bối cảnh doanh nghiệp thanh toán số ở mục 2 hoặc chọn một tổ chức tương đương đã được giảng viên phê duyệt.

### Phần A — Charter và phạm vi

Soạn một trang charter có:
1. Mục tiêu của taxonomy.
2. Đối tượng sử dụng.
3. Các quyết định cần hỗ trợ.
4. Loại rủi ro thuộc phạm vi.
5. Loại rủi ro ngoài phạm vi.
6. Hệ thống quản trị liên quan.
7. Người bảo trợ và taxonomy owner.
8. Nguyên tắc thiết kế và tiêu chí thành công.

### Phần B — Thiết kế cây phân loại

1. Chọn trục phân loại chính.
2. Đề xuất 8–14 domain phù hợp với phạm vi.
3. Tạo 3–6 category cho mỗi domain trọng yếu.
4. Chỉ tạo subcategory khi có nhu cầu phân biệt rõ.
5. Đặt ID ổn định và parent ID.
6. Kiểm tra tính nhất quán giữa các nhánh cùng cấp.
7. Ghi các tag phụ cho nguyên nhân, sự kiện, hậu quả, tài sản và công nghệ.

### Phần C — Từ điển định nghĩa

Chọn ít nhất 12 category và viết:
- Tên và ID.
- Định nghĩa.
- Điều kiện bao gồm.
- Điều kiện loại trừ.
- Ít nhất hai ví dụ.
- Domain owner hoặc category owner.
- Liên kết kiểm soát hoặc nghĩa vụ liên quan.

### Phần D — Ánh xạ risk scenarios

Dùng tối thiểu 20 kịch bản, bao gồm:
- IAM và tài khoản đặc quyền.
- Dữ liệu và quyền riêng tư.
- Cloud và cấu hình.
- Ứng dụng và API.
- Mạng và kết nối.
- Nhà cung cấp và nhà thầu phụ.
- Phishing và mã độc.
- Tuân thủ và hợp đồng.
- Backup, phục hồi và liên tục kinh doanh.
- Con người và quy trình.
- Vật lý và môi trường.
- Thay đổi và dự án.

Với mỗi kịch bản, ghi:
- Risk ID và risk statement.
- Nguyên nhân, sự kiện và hậu quả.
- Tài sản hoặc dịch vụ bị ảnh hưởng.
- Primary domain/category.
- Secondary categories và tags.
- Lý do phân loại.
- Owner đề xuất.

### Phần E — Kiểm thử chất lượng

1. Tìm kịch bản không có category phù hợp.
2. Tìm category không có ví dụ hoặc không có owner.
3. Tìm cặp category có định nghĩa chồng lấn.
4. Kiểm tra ID trùng, parent sai và node mồ côi.
5. Nhờ hai người phân loại độc lập ít nhất 15 scenario.
6. Tính agreement rate và phân tích bất đồng.
7. Đề xuất sửa taxonomy hoặc hướng dẫn gán nhãn.
8. Lặp lại kiểm thử với một số scenario mới.

### Phần F — Kế hoạch triển khai và quản trị

Đề xuất:
- Cấu trúc dữ liệu trong Risk Register.
- Quy tắc validation.
- Quy trình phê duyệt taxonomy change.
- Cách migration khi gộp hoặc tách category.
- Vai trò taxonomy owner, domain owner và data steward.
- Chỉ số theo dõi chất lượng.
- Kế hoạch truyền thông và đào tạo người dùng.
- Ngày hiệu lực và lịch rà soát.

## 28. Mẫu đầu ra để nộp

Bộ hồ sơ nên gồm các bảng hoặc tệp sau:

| Deliverable | Nội dung tối thiểu |
|---|---|
| 1. Taxonomy charter | Mục tiêu, phạm vi, người dùng và quyết định |
| 2. Taxonomy tree | Domain, category, subcategory, ID và parent |
| 3. Taxonomy dictionary | Định nghĩa, include/exclude, ví dụ và owner |
| 4. Risk scenario mapping | Ít nhất 20 scenario có primary và secondary mapping |
| 5. Tag dictionary | Cause, event, impact, asset và technology tags |
| 6. Quality test report | Coverage, overlap, agreement và gap |
| 7. Risk Register schema | Trường taxonomy và validation rules |
| 8. Governance procedure | Owner, phê duyệt, versioning và change control |
| 9. Rollout plan | Đào tạo, migration, truyền thông và mốc triển khai |

Mọi quyết định phân loại cần có lý do. Nếu một kịch bản chưa thể phân loại, ghi rõ gap và người xử lý thay vì chọn một nhóm bất kỳ để hoàn thành biểu mẫu.

## 29. Tiêu chí đánh giá sản phẩm

Có thể dùng rubric 100 điểm sau:

| Tiêu chí | Điểm | Dấu hiệu đạt |
|---|---:|---|
| Mục tiêu và phạm vi | 10 | Rõ đối tượng sử dụng, phạm vi và loại trừ |
| Cấu trúc phân cấp | 20 | Domain/category hợp lý, ID ổn định, ít chồng lấn |
| Định nghĩa và ranh giới | 15 | Có include/exclude, ví dụ và owner |
| Scenario mapping | 20 | Kịch bản đa dạng, primary/secondary nhất quán, có rationale |
| Chất lượng và kiểm thử | 15 | Coverage, overlap, agreement và gap được phân tích |
| Tích hợp Risk Register | 10 | Có schema, validation và liên kết dữ liệu |
| Governance và rollout | 10 | Có owner, versioning, change control và kế hoạch triển khai |

Một sản phẩm đạt điểm cao không nhất thiết có nhiều domain nhất. Chất lượng nằm ở việc người dùng có thể phân loại đúng, dữ liệu tổng hợp có ý nghĩa và taxonomy được duy trì mà không tạo gánh nặng không cần thiết.

## 30. Checklist nghiệm thu

Trước khi trình bày Risk Taxonomy Pack, xác nhận:

1. Taxonomy có mục tiêu và phạm vi được phê duyệt.
2. Trục phân loại chính được giải thích rõ.
3. Các domain cùng cấp dùng logic phân loại nhất quán.
4. ID duy nhất, ổn định và có parent hợp lệ.
5. Mỗi node active có định nghĩa, include, exclude và owner.
6. Nguyên nhân, sự kiện, hậu quả, tài sản và kiểm soát được tách khỏi domain taxonomy.
7. Quy tắc primary và secondary classification được ghi rõ.
8. Không đếm trùng một risk chỉ vì có nhiều domain liên quan.
9. Bộ scenario kiểm thử bao phủ các miền trọng yếu.
10. Các trường hợp chưa phân loại được ghi thành gap có owner.
11. Category trùng hoặc chồng lấn đã được xử lý.
12. Kết quả phân loại độc lập đã được so sánh.
13. Risk Register lưu taxonomy ID và version.
14. Báo cáo có quy tắc tổng hợp và giới hạn diễn giải.
15. Quy trình thay đổi taxonomy có phê duyệt và audit trail.
16. Người dùng được hướng dẫn và biết nơi tra cứu từ điển.

## 31. Những sai lầm thường gặp

- **Trộn nhiều trục phân loại:** đặt công nghệ, nguyên nhân, sự kiện và hậu quả cạnh nhau mà không có quy tắc.
- **Tạo quá nhiều domain:** báo cáo bị phân mảnh và người dùng khó chọn.
- **Category chồng lấn:** cùng một kịch bản có nhiều lựa chọn ngang cấp.
- **Định nghĩa chỉ lặp lại tên:** không giúp phân biệt phạm vi.
- **Thiếu tiêu chí loại trừ:** không chỉ ra ranh giới với nhóm gần nhất.
- **Phân loại theo hậu quả duy nhất:** che khuất nguyên nhân và năng lực quản trị gốc.
- **Tạo bản ghi trùng theo domain:** làm sai số lượng và mức exposure.
- **Dùng tên thay ID:** đổi tên làm đứt liên kết lịch sử.
- **Không lưu taxonomy version:** không thể giải thích dữ liệu của kỳ trước.
- **Ép chọn “Other”:** che giấu khoảng trống taxonomy.
- **Không thử với người dùng:** cây có vẻ hợp lý nhưng không áp dụng được.
- **Không có owner:** định nghĩa lỗi thời và tranh chấp không được xử lý.
- **Thay đổi không có migration:** báo cáo lịch sử mất khả năng so sánh.
- **Đo chất lượng bằng số node:** nhiều node không đồng nghĩa với bao phủ tốt.
- **Không gắn với quyết định:** taxonomy tồn tại như tài liệu nhưng không được sử dụng.

## 32. Câu hỏi tự kiểm tra

1. Vì sao taxonomy không thay thế Risk Register?
2. Tại sao cần chọn trục phân loại chính trước khi tạo domain?
3. Nguyên nhân, sự kiện và hậu quả khác nhau thế nào?
4. Khi một risk liên quan IAM, Cloud và Data, làm sao tránh đếm trùng?
5. Khi nào nên tạo subcategory mới?
6. Vì sao mỗi node cần inclusion và exclusion criteria?
7. Cần làm gì khi không có category phù hợp cho một scenario?
8. Taxonomy version ảnh hưởng thế nào đến báo cáo lịch sử?
9. Agreement rate cho biết điều gì và không chứng minh điều gì?
10. Ai được phép thay đổi định nghĩa taxonomy và cần lưu bằng chứng nào?

## 33. Bài tập mở rộng

Chọn một trong ba tình huống:
- Tổ chức mở rộng dịch vụ sang một quốc gia mới và phải xử lý dữ liệu tại nhiều vùng.
- Tổ chức chuyển hệ thống trọng yếu lên cloud và thuê một nhà cung cấp vận hành.
- Tổ chức triển khai API cho đối tác và mở rộng quyền truy cập liên tổ chức.

Hãy xác định taxonomy hiện tại có bao phủ các kịch bản mới không. Nếu cần thay đổi, trình bày:
1. Domain/category bị ảnh hưởng.
2. Lý do taxonomy hiện tại chưa đủ.
3. Đề xuất node hoặc tag mới.
4. Các category gần nhất cần xem xét chồng lấn.
5. Risk records lịch sử bị ảnh hưởng.
6. Phương án mapping và ngày hiệu lực.
7. Người rà soát và phê duyệt.
8. Cách đo chất lượng sau thay đổi.

Lập Risk Taxonomy Pack giúp tổ chức xây dựng ngôn ngữ chung để nhận diện và quản lý rủi ro. Khi trục phân loại được chọn rõ, định nghĩa có ranh giới, scenario được ánh xạ nhất quán và thay đổi được quản trị theo phiên bản, taxonomy trở thành nền tảng đáng tin cậy cho Risk Register, phân tích xu hướng, phân công trách nhiệm và quyết định quản trị.
