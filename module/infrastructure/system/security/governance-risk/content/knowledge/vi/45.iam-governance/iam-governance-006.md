# Periodic access certification

Periodic access certification (chứng nhận quyền truy cập định kỳ) là quy trình trong đó người có trách nhiệm xem xét và xác nhận rằng quyền truy cập của người dùng, tài khoản dịch vụ hoặc bên thứ ba vẫn phù hợp với nhiệm vụ, mục đích nghiệp vụ và mức độ rủi ro tại một thời điểm xác định. Hoạt động này giúp phát hiện quyền thừa, quyền không còn nhu cầu, xung đột nhiệm vụ, tài khoản không rõ chủ sở hữu và các ngoại lệ đã kéo dài.

Trong quản trị IAM, việc cấp quyền đúng lúc chỉ giải quyết một phần vấn đề. Vai trò nhân sự, dự án, hợp đồng, hệ thống và nhu cầu nghiệp vụ thay đổi theo thời gian. Quyền từng được phê duyệt có thể trở nên không còn phù hợp sau khi nhân viên chuyển bộ phận, nhà cung cấp kết thúc hợp đồng hoặc ứng dụng thay đổi chức năng. Periodic access certification tạo một điểm kiểm tra có trách nhiệm để xác nhận quyền còn cần thiết, được giới hạn đúng mức và có thể truy xuất bằng chứng.

Đối với SECURITY_GOVERNANCE_RISK, chứng nhận quyền truy cập là một kiểm soát quản trị liên kết danh tính, tài sản, chủ sở hữu dữ liệu, rủi ro, phân tách nhiệm vụ và bằng chứng. Kết quả cần được dùng để cập nhật quyền thực tế, risk register và hồ sơ ngoại lệ. Một chiến dịch gửi email nhắc người quản lý bấm “Approve” không tự động chứng minh kiểm soát hiệu quả; tổ chức cần bảo đảm population đầy đủ, người chứng nhận phù hợp, quyết định có căn cứ và quyền bị thu hồi thực sự sau khi bị từ chối.

## 1. Periodic access certification là gì?

Periodic access certification là hoạt động rà soát quyền đã được cấp và yêu cầu người có thẩm quyền xác nhận một trong các quyết định: giữ nguyên, điều chỉnh, thu hồi, chuyển cấp hoặc yêu cầu làm rõ. Việc rà soát diễn ra theo chu kỳ được xác định trước, thường dựa trên mức độ trọng yếu của hệ thống, độ nhạy cảm dữ liệu, loại quyền và mức độ phơi nhiễm.

Ví dụ, chủ sở hữu hệ thống CRM xem danh sách nhân viên có quyền đọc, xuất và quản trị dữ liệu khách hàng. Người quản lý xác nhận nhân viên vẫn làm công việc cần các quyền đó; data owner kiểm tra quyền truy cập dữ liệu nhạy cảm; IAM operator thực hiện thu hồi các quyền bị từ chối và lưu bằng chứng hoàn tất.

### 1.1. Phân biệt certification với access request và access review

| Hoạt động | Mục tiêu | Thời điểm | Ví dụ |
|---|---|---|---|
| Access request / approval | Xác minh một yêu cầu cấp hoặc thay đổi quyền trước khi thực hiện | Khi phát sinh yêu cầu | Quản lý phê duyệt nhân viên mới được truy cập CRM |
| Provisioning | Tạo hoặc thay đổi quyền trong hệ thống | Sau khi yêu cầu được phê duyệt | IAM cấp role theo ticket |
| Periodic access certification | Xác nhận lại quyền đang tồn tại có còn phù hợp không | Theo chu kỳ hoặc chiến dịch | Chủ sở hữu ứng dụng rà soát quyền hằng quý |
| Event-driven access review | Xem xét quyền khi có sự kiện thay đổi | Khi chuyển vị trí, kết thúc hợp đồng hoặc thay đổi nhiệm vụ | Thu hồi quyền cũ khi nhân viên chuyển phòng ban |
| Access monitoring | Theo dõi việc sử dụng quyền và hành vi truy cập | Liên tục hoặc theo lịch | Cảnh báo sử dụng quyền quản trị bất thường |
| Access recertification testing | Kiểm tra độc lập chất lượng quy trình chứng nhận | Theo kế hoạch assurance | Lấy mẫu quyết định và xác minh quyền đã bị thu hồi |

Periodic certification không thay thế việc cấp quyền đúng quy trình, thu hồi theo sự kiện hoặc giám sát hoạt động. Đây là lớp kiểm soát bổ sung để phát hiện quyền không còn phù hợp mà các quy trình khác chưa xử lý.

### 1.2. Chứng nhận là quyết định về nhu cầu, không phải xác nhận tài khoản tồn tại

Người chứng nhận cần trả lời liệu cá nhân hoặc hệ thống còn cần quyền cụ thể để thực hiện nhiệm vụ hay không. Việc tài khoản vẫn hoạt động, người dùng vẫn thuộc công ty hoặc quyền đã được cấp trước đây không phải là căn cứ đủ để giữ quyền.

## 2. Mục tiêu và lợi ích quản trị

Chứng nhận quyền truy cập định kỳ giúp tổ chức duy trì nguyên tắc least privilege và need-to-know trong suốt vòng đời danh tính.

- Phát hiện quyền không còn phù hợp sau thay đổi nhân sự hoặc nghiệp vụ.
- Xác định và loại bỏ quyền thừa, quyền quá rộng hoặc quyền không sử dụng.
- Phát hiện tài khoản mồ côi, tài khoản không có owner và tài khoản nhà cung cấp hết hạn.
- Giảm nguy cơ lạm dụng quyền hợp lệ hoặc chiếm dụng tài khoản.
- Nhận diện xung đột nhiệm vụ có thể cho phép một người kiểm soát toàn bộ giao dịch.
- Xác minh quyền truy cập vào dữ liệu nhạy cảm và hệ thống trọng yếu.
- Tạo bằng chứng về trách nhiệm của quản lý và chủ sở hữu hệ thống.
- Cải thiện chất lượng role model, access catalog và quy trình joiner-mover-leaver.
- Hỗ trợ kiểm toán, tuân thủ và quyết định về residual risk.

Chứng nhận tốt cũng tạo cơ hội đơn giản hóa quyền. Nếu người dùng thường xuyên cần nhiều quyền ngoại lệ để hoàn thành công việc, có thể role hiện tại được thiết kế chưa đúng hoặc quy trình cấp quyền đang quá phức tạp. Kết quả certification có thể dẫn đến cải tiến role engineering, không chỉ thu hồi từng quyền.

## 3. Phạm vi chứng nhận và đối tượng cần rà soát

Phạm vi phải được xác định trước khi mở chiến dịch. Nếu chỉ rà soát danh sách người dùng từ một hệ thống IAM trung tâm, tổ chức có thể bỏ sót tài khoản cục bộ, quyền trong ứng dụng SaaS, quyền cloud, tài khoản dịch vụ hoặc quyền được kế thừa qua nhóm.

### 3.1. Các nhóm danh tính

| Nhóm danh tính | Ví dụ | Nội dung cần chú ý |
|---|---|---|
| Nhân viên | Nhân sự chính thức, thời vụ, thực tập | Vai trò hiện tại, đơn vị, quản lý và nhiệm vụ |
| Nhà thầu / vendor | Chuyên gia hỗ trợ, nhân viên nhà cung cấp | Chủ hợp đồng, thời hạn, phạm vi và sponsor nội bộ |
| Tài khoản đặc quyền | Administrator, database admin, cloud admin | Quyền có tác động lớn, quyền khẩn cấp và PAM |
| Tài khoản dịch vụ | Service account, integration account | Owner, workload, secret, quyền máy-máy và vòng đời |
| Danh tính workload | Service principal, managed identity, application identity | Mục đích, resource scope, credential và quan hệ phụ thuộc |
| Tài khoản dùng chung | Shared account hoặc tài khoản vận hành tập thể | Khả năng truy trách nhiệm, cơ chế vault và lý do tồn tại |
| Tài khoản khẩn cấp | Break-glass / emergency account | Điều kiện sử dụng, kiểm soát sau sử dụng và kiểm tra định kỳ |
| Tài khoản đối tác | Business partner, khách hàng B2B | Hợp đồng, sponsor, tenant và quyền dữ liệu |

Không phải mọi loại danh tính đều có thể được chứng nhận theo cùng một biểu mẫu. Người dùng cá nhân có thể được quản lý trực tiếp; tài khoản dịch vụ cần owner của ứng dụng/workload xác nhận mục đích và quyền; tài khoản khẩn cấp cần xem xét khả năng sử dụng, lưu trữ thông tin xác thực và log kiểm tra.

### 3.2. Các loại quyền

- Quyền truy cập ứng dụng và chức năng nghiệp vụ.
- Quyền đọc, tạo, sửa, xóa hoặc xuất dữ liệu.
- Quyền quản trị hệ thống, cơ sở dữ liệu, mạng và cloud.
- Quyền truy cập mã nguồn, pipeline, secret và artifact.
- Quyền truy cập từ xa hoặc truy cập môi trường production.
- Quyền thành viên nhóm, role, policy hoặc entitlement được kế thừa.
- Quyền API, token, service principal và tích hợp máy-máy.
- Quyền truy cập vật lý vào phòng máy hoặc khu vực hạn chế khi có liên quan.

### 3.3. Xác định phạm vi theo hệ thống và dữ liệu

Mỗi chiến dịch cần ghi rõ ứng dụng, tenant, môi trường, đơn vị, nhóm danh tính, loại quyền và thời điểm chốt dữ liệu. Nếu một ứng dụng có nhiều tenant hoặc vùng dữ liệu, cần xác định có bao phủ toàn bộ hay không. Hệ thống trọng yếu và dữ liệu nhạy cảm cần được ưu tiên, kể cả khi số lượng tài khoản nhỏ.

### 3.4. Loại trừ phải có căn cứ

Nếu một nhóm tài khoản không thuộc chiến dịch, cần ghi lý do, người phê duyệt và kiểm soát thay thế. Không nên loại tài khoản dịch vụ, tài khoản đặc quyền hoặc nhà cung cấp chỉ vì việc rà soát khó khăn. Danh sách loại trừ phải được xem xét cùng population để tránh tạo điểm mù.

## 4. Phân loại mức độ rủi ro và thiết kế tần suất

Tần suất certification cần dựa trên mức độ trọng yếu, loại quyền, độ nhạy cảm dữ liệu, tốc độ thay đổi và yêu cầu bên ngoài. Không nên áp dụng cùng một chu kỳ cho mọi hệ thống.

### 4.1. Các yếu tố xác định tần suất

- Mức độ trọng yếu của ứng dụng hoặc dịch vụ.
- Loại dữ liệu và tác động nếu bị truy cập trái phép.
- Quyền quản trị, quyền xuất dữ liệu hoặc quyền thực hiện giao dịch nhạy cảm.
- Mức độ phơi nhiễm Internet và khả năng truy cập từ xa.
- Tốc độ thay đổi nhân sự, nhà thầu và vai trò.
- Lịch sử sai lệch, phát hiện kiểm toán và sự cố.
- Mức độ tự động hóa của IAM và độ tin cậy của nguồn dữ liệu.
- Yêu cầu pháp lý, hợp đồng, tiêu chuẩn hoặc chính sách nội bộ.

### 4.2. Ví dụ mô hình chu kỳ theo tier

| Tier | Đặc điểm | Chu kỳ tham khảo | Yêu cầu bổ sung |
|---|---|---|---|
| Critical | Hệ thống trọng yếu, dữ liệu rất nhạy cảm, quyền đặc quyền | Hằng tháng hoặc hằng quý tùy rủi ro | Trigger theo sự kiện, xác minh độc lập và escalation nhanh |
| High | Ảnh hưởng đáng kể đến hoạt động hoặc dữ liệu | Hằng quý hoặc nửa năm | Rà soát quyền đặc biệt và ngoại lệ |
| Moderate | Ảnh hưởng vừa phải, ít quyền nhạy cảm | Nửa năm hoặc hằng năm | Rà soát khi thay đổi vai trò hoặc phạm vi |
| Low | Hệ thống ít nhạy cảm, tác động hạn chế | Hằng năm hoặc theo chính sách | Vẫn phải xử lý thay đổi và nghỉ việc theo sự kiện |

Các chu kỳ trên là ví dụ để thiết kế chính sách, không phải tần suất bắt buộc cho mọi tổ chức. Nghĩa vụ cụ thể và phương pháp risk assessment có thể yêu cầu chu kỳ khác. Tài khoản đặc quyền hoặc truy cập vào dữ liệu có tác động cao có thể cần chu kỳ ngắn hơn tier của ứng dụng nói chung.

### 4.3. Kết hợp periodic và event-driven review

Certification định kỳ không được trì hoãn việc xử lý khi nhân viên nghỉ việc, chuyển vị trí, nhà cung cấp kết thúc hợp đồng hoặc quyền thay đổi. Các sự kiện đó cần kích hoạt workflow kịp thời. Chiến dịch định kỳ đóng vai trò kiểm tra bổ sung để phát hiện sự kiện bị bỏ sót hoặc quyền tồn đọng.

## 5. Vai trò và người chứng nhận

Chọn đúng người chứng nhận là điều kiện cốt lõi. Người có quyền bấm nút xác nhận chưa chắc có đủ hiểu biết để đánh giá quyền.

### 5.1. Các vai trò thường tham gia

| Vai trò | Trách nhiệm |
|---|---|
| Business manager | Xác nhận nhu cầu truy cập của nhân viên thuộc nhóm mình quản lý |
| Application owner | Xác nhận quyền trong ứng dụng, chức năng và phạm vi kỹ thuật |
| Data owner | Xác nhận quyền truy cập dữ liệu thuộc phạm vi quản lý |
| Role owner | Xác nhận định nghĩa role, entitlement và thành viên được gán |
| System owner | Chịu trách nhiệm phạm vi hệ thống và kết quả certification |
| IAM team / campaign operator | Tạo population, điều phối chiến dịch, xử lý workflow và cập nhật hệ thống |
| Security / GRC | Đặt tiêu chí, theo dõi ngoại lệ, rủi ro và báo cáo |
| HR / Vendor management | Cung cấp trạng thái nhân sự, hợp đồng và thay đổi liên quan |
| Risk owner | Đánh giá rủi ro tồn dư và quyết định xử lý theo thẩm quyền |
| Internal Audit / Assurance | Đánh giá độc lập chất lượng thiết kế và vận hành |

### 5.2. Phân biệt người quản lý và chủ sở hữu quyền

Quản lý trực tiếp hiểu nhiệm vụ của nhân viên nhưng có thể không hiểu quyền kỹ thuật trong ứng dụng. Application owner hiểu vai trò và cấu hình nhưng có thể không biết nhu cầu nghiệp vụ của từng người. Với quyền nhạy cảm, có thể cần cả hai xác nhận: manager xác nhận nhu cầu nghiệp vụ, application/data owner xác nhận mức quyền phù hợp.

### 5.3. Không tự chứng nhận quyền của chính mình

Người dùng không nên là người duy nhất xác nhận quyền của chính mình. Với quyền quản trị hoặc quyền có thể tạo xung đột nhiệm vụ, cần người phê duyệt độc lập và kiểm tra bổ sung. Nếu owner hệ thống cũng đang sử dụng quyền đặc quyền, tổ chức cần cơ chế review thay thế bởi quản lý cấp trên hoặc assurance function phù hợp.

### 5.4. Đào tạo người chứng nhận

Người chứng nhận cần hiểu từng quyền có ý nghĩa gì, cách xem thông tin hỗ trợ và hậu quả của việc giữ hoặc thu hồi. Hệ thống nên cung cấp mô tả quyền bằng ngôn ngữ nghiệp vụ, thay vì chỉ hiển thị mã role khó hiểu. Với quyền nhạy cảm, có thể yêu cầu xác nhận lý do và ghi nhận quyết định chi tiết.

### 5.5. Ma trận RACI tham khảo

| Hoạt động | Business manager | Application / data owner | IAM operator | Security / GRC | Risk owner |
|---|---|---|---|---|---|
| Xác định phạm vi chiến dịch | C | A/R | R | C | I |
| Tạo và đối chiếu population | I | C | A/R | C | I |
| Phân công certifier | A/R cho nhân sự | A/R cho quyền hệ thống/dữ liệu | R hỗ trợ | C | I |
| Chứng nhận nhu cầu nghiệp vụ | A/R | C | I | I | I |
| Chứng nhận quyền kỹ thuật/nhạy cảm | C | A/R | I | C | I |
| Thực hiện thu hồi hoặc giảm quyền | I | A | R | C | I |
| Xác minh kết quả và bằng chứng | C | A | R | R/C | I |
| Xử lý ngoại lệ và residual risk | C | R/C | I | C | A/R theo thẩm quyền |
| Báo cáo chiến dịch | I | C | R | A/R | C |

R là người thực hiện (Responsible), A là người chịu trách nhiệm cuối cùng (Accountable), C là người được tham vấn (Consulted), I là người được thông báo (Informed). Khi một hoạt động cần cả xác nhận nghiệp vụ và xác nhận kỹ thuật, cần ghi rõ hai quyết định và người chịu trách nhiệm cho từng phần; không gộp chúng thành một lần bấm duyệt chung.

## 6. Chuẩn bị population và dữ liệu chứng nhận

Population là tập hợp đầy đủ các tài khoản và quyền thuộc phạm vi chiến dịch tại thời điểm chốt. Nếu population thiếu, mọi quyết định chứng nhận phía sau đều có thể sai.

### 6.1. Nguồn dữ liệu

Các nguồn thường gồm:

- IAM/IGA để lấy danh tính, role, entitlement và trạng thái workflow.
- Directory/SSO để lấy nhóm, tài khoản và thông tin xác thực.
- Ứng dụng đích để lấy quyền thực tế và tài khoản cục bộ.
- PAM để lấy tài khoản đặc quyền và quyền được quản lý.
- HRIS để xác minh trạng thái nhân sự, đơn vị và quản lý.
- Vendor management hoặc contract register để xác minh quan hệ nhà cung cấp.
- CMDB/asset inventory để xác định owner, criticality và môi trường.
- Data catalog để xác định owner và phân loại dữ liệu.

### 6.2. Đối chiếu dữ liệu

Đối chiếu danh sách từ nguồn định danh với ứng dụng đích để phát hiện quyền không được quản lý tập trung. Đối chiếu nhân sự với tài khoản để phát hiện người đã nghỉ việc nhưng còn quyền. Đối chiếu hợp đồng với tài khoản nhà cung cấp để phát hiện truy cập vượt thời hạn.

### 6.3. Các trường dữ liệu cần có

| Trường | Ý nghĩa |
|---|---|
| Campaign ID | Mã chiến dịch chứng nhận |
| Identity ID | Định danh tài khoản ổn định |
| Identity type | Nhân viên, nhà thầu, service account, workload identity... |
| Person / owner | Người dùng hoặc owner chịu trách nhiệm |
| Manager / sponsor | Quản lý hoặc sponsor nội bộ |
| Application / asset | Hệ thống hoặc tài sản được truy cập |
| Role / entitlement | Role và quyền cụ thể |
| Access level | Read, write, admin, export hoặc quyền nghiệp vụ |
| Business purpose | Lý do nghiệp vụ cần quyền |
| Data classification | Mức phân loại dữ liệu liên quan |
| Privileged / SoD flag | Cờ quyền đặc quyền hoặc xung đột nhiệm vụ |
| Last used / activity | Hoạt động gần nhất nếu nguồn đáng tin cậy và phù hợp |
| Grant reference | Yêu cầu hoặc phê duyệt cấp quyền ban đầu nếu có |
| Certifier | Người chịu trách nhiệm chứng nhận |
| Decision / rationale | Quyết định và lý do |
| Remediation status | Trạng thái điều chỉnh hoặc thu hồi |

### 6.4. Xác minh tính đầy đủ

Trước khi phát hành chiến dịch, cần kiểm tra số lượng tài khoản, số lượng entitlement, hệ thống bị thiếu, nhóm loại trừ và chênh lệch với kỳ trước. Có thể lấy mẫu so sánh trực tiếp với ứng dụng đích hoặc chạy truy vấn đối chiếu. Lưu truy vấn, filter, timestamp và kết quả để có thể tái lập population.

## 7. Quy trình periodic access certification

Một chiến dịch hiệu quả cần có kế hoạch, population đã xác minh, người chứng nhận phù hợp, quyết định rõ, remediation và bước xác minh đóng.

```mermaid
flowchart TD
    A[Xác định phạm vi và lịch chiến dịch] --> B[Thu thập population từ nguồn IAM và ứng dụng]
    B --> C[Đối chiếu, làm sạch và xác minh tính đầy đủ]
    C --> D[Ánh xạ quyền cho certifier phù hợp]
    D --> E[Gửi yêu cầu chứng nhận và hướng dẫn]
    E --> F[Certifier xem xét từng quyền]
    F --> G{Quyết định}
    G -->|Giữ| H[Ghi nhận lý do giữ quyền]
    G -->|Sửa / Thu hồi| I[Tạo remediation task]
    G -->|Cần làm rõ| J[Chuyển owner hoặc yêu cầu bổ sung]
    I --> K[Thực hiện thay đổi trong hệ thống]
    J --> F
    H --> L[Kiểm tra kết quả và bằng chứng]
    K --> L
    L --> M[Đối soát quyền thực tế và báo cáo]
    M --> N[Đóng chiến dịch và theo dõi ngoại lệ]
```

### 7.1. Bước 1 – Lập kế hoạch

Xác định mục tiêu, hệ thống, loại danh tính, quyền, kỳ dữ liệu, ngày chốt, certifier, thời hạn phản hồi, SLA remediation và cách chuyển cấp. Chọn chu kỳ theo risk tier và lịch vận hành của hệ thống.

### 7.2. Bước 2 – Thu thập và xác minh population

Lấy dữ liệu từ các nguồn có thẩm quyền. Đối chiếu với HRIS, vendor inventory và hệ thống đích. Xử lý tài khoản trùng, thiếu owner, không xác định được người quản lý hoặc có quyền cục bộ chưa được quản lý.

### 7.3. Bước 3 – Ánh xạ certifier

Gán từng tài khoản/quyền cho người hiểu mục đích và có thẩm quyền xác nhận. Quyền dữ liệu cần data owner; quyền ứng dụng cần application owner; nhu cầu nhân viên cần manager. Nếu có nhiều lớp phê duyệt, xác định thứ tự và điều kiện hoàn thành.

### 7.4. Bước 4 – Gửi chiến dịch

Thông báo phạm vi, kỳ hạn, trách nhiệm, hướng dẫn đọc quyền, ý nghĩa quyết định và cách yêu cầu hỗ trợ. Tránh gửi danh sách quá lớn mà không phân nhóm hoặc không giải thích quyền.

### 7.5. Bước 5 – Đánh giá từng entitlement

Certifier cần xem người dùng, vai trò, quyền thực tế, lý do nghiệp vụ, mức độ nhạy cảm và dấu hiệu bất thường. Quyết định có thể là giữ, giảm quyền, thu hồi, chuyển cấp hoặc yêu cầu làm rõ.

### 7.6. Bước 6 – Xử lý remediation

IAM operator hoặc application owner thực hiện thay đổi. Với quyền bị từ chối, cần có SLA theo mức rủi ro, ticket, log và xác nhận quyền đã bị loại bỏ trong hệ thống đích.

### 7.7. Bước 7 – Xác minh và đối soát

Đối chiếu quyết định với trạng thái quyền thực tế. Xác nhận tất cả quyết định thu hồi/giảm quyền đã được thực hiện, các trường hợp lỗi có owner và ngày xử lý, các ngoại lệ có phê duyệt và ngày hết hạn.

### 7.8. Bước 8 – Báo cáo và đóng chiến dịch

Tổng hợp population, tỷ lệ hoàn thành, quyết định, remediation, ngoại lệ, quá hạn và khoảng trống dữ liệu. Chỉ đóng chiến dịch khi các điều kiện kết thúc đã đạt hoặc phần tồn đọng được chuyển sang workflow theo dõi có trách nhiệm.

## 8. Cách đưa ra quyết định chứng nhận

Quyết định cần phản ánh nhu cầu thực tế và nguyên tắc least privilege. Không nên giữ quyền chỉ vì chưa có thông tin hoặc người dùng vẫn đang hoạt động.

| Quyết định | Khi sử dụng | Hành động tiếp theo |
|---|---|---|
| Certify / Keep | Quyền cần thiết, đúng phạm vi và có căn cứ | Ghi lý do hoặc xác nhận theo quy tắc; giữ quyền |
| Modify / Reduce | Quyền vẫn cần nhưng mức hiện tại quá rộng | Điều chỉnh role, nhóm hoặc entitlement |
| Revoke / Remove | Không còn nhu cầu, không hợp lệ hoặc không xác định được căn cứ theo chính sách | Tạo task thu hồi và xác minh trên hệ thống đích |
| Reassign owner | Tài khoản dịch vụ hoặc quyền chưa có owner phù hợp | Chỉ định owner mới và xác minh mục đích |
| Escalate | Có xung đột, rủi ro cao hoặc người chứng nhận không đủ thẩm quyền | Chuyển cấp quản lý, risk owner hoặc security |
| Request clarification | Thiếu thông tin để đưa ra quyết định | Yêu cầu bổ sung có thời hạn; không tự động giữ quyền vô thời hạn |
| Exception / accept | Có lý do đặc biệt để giữ quyền ngoài quy tắc thông thường | Tạo hồ sơ ngoại lệ riêng, người phê duyệt, điều kiện và expiry |

### 8.1. Quy tắc khi không có phản hồi

Không phản hồi không đồng nghĩa với phê duyệt. Chính sách cần xác định cách xử lý quá hạn: nhắc, chuyển cấp, tạm khóa hoặc thu hồi theo mức rủi ro và khả năng ảnh hưởng. Với quyền trọng yếu, có thể áp dụng nguyên tắc không có chứng nhận hợp lệ thì quyền bị hạn chế cho đến khi được xác nhận, nếu quy trình và yêu cầu vận hành cho phép.

### 8.2. Khi certifier chọn giữ quyền

Với quyền nhạy cảm, quyền đặc quyền hoặc quyền có xung đột nhiệm vụ, cần yêu cầu lý do cụ thể. Câu trả lời “vẫn cần” có thể chưa đủ nếu không nêu nhiệm vụ, dữ liệu hoặc quy trình liên quan. Người chứng nhận cần có đủ thông tin để đánh giá, nhưng không nên bị yêu cầu phê duyệt quyền mà họ không hiểu.

### 8.3. Khi không thể xác định owner

Quyền không có owner là một dấu hiệu governance yếu. Cần chuyển cấp đến application/system owner hoặc quản lý tài sản. Trong thời gian chưa xác định được người chịu trách nhiệm, áp dụng biện pháp hạn chế theo risk tier và chính sách. Không nên giữ quyền vô thời hạn chỉ vì không tìm được người chứng nhận.

## 9. Xử lý quyền bị từ chối và remediation

Giá trị của certification phụ thuộc vào việc quyết định có được chuyển thành thay đổi thực tế hay không. Nếu người chứng nhận từ chối quyền nhưng quyền vẫn tồn tại, kiểm soát chưa đạt mục tiêu.

### 9.1. Tạo remediation task

Mỗi quyết định cần được liên kết với identity, application, entitlement, campaign, certifier, lý do và SLA. Task cần có owner thực hiện, người xác minh và bằng chứng kết quả.

### 9.2. Thời hạn xử lý theo rủi ro

Quyền đặc quyền, quyền truy cập dữ liệu nhạy cảm hoặc quyền của người đã nghỉ việc cần được xử lý nhanh hơn quyền ít tác động. SLA cụ thể phải do tổ chức xác định theo risk appetite, nghĩa vụ và khả năng vận hành. Không nên để tất cả remediation có cùng một deadline.

### 9.3. Xác minh quyền đã bị loại bỏ

Kiểm tra trên ứng dụng đích, directory, cloud policy hoặc PAM, không chỉ dựa vào trạng thái ticket “Done”. Nếu quyền được kế thừa qua nhóm, cần loại bỏ đúng membership hoặc entitlement nguồn. Nếu có cache hoặc token phiên đang hoạt động, cần xem xét thu hồi phiên hoặc chờ hết hiệu lực theo quy trình.

### 9.4. Xử lý lỗi provisioning/deprovisioning

Nếu hệ thống đích không nhận lệnh, ghi lỗi, owner, thời điểm thử lại và biện pháp tạm thời. Với quyền có rủi ro cao, có thể cần khóa tài khoản hoặc hạn chế truy cập trực tiếp trong khi khắc phục. Không đánh dấu remediation hoàn tất chỉ vì lệnh đã được gửi.

### 9.5. Quyền bị từ chối nhưng vẫn cần cho nhiệm vụ khẩn cấp

Nếu có nhu cầu nghiệp vụ đặc biệt, cần yêu cầu ngoại lệ riêng: phạm vi, lý do, người phê duyệt, biện pháp bù trừ, thời hạn và ngày rà soát. Người chứng nhận không nên tự chuyển quyết định từ “Revoke” sang “Keep” mà không có hồ sơ và thẩm quyền phù hợp.

## 10. Các tình huống IAM đặc biệt

Một chiến dịch chỉ rà soát tài khoản nhân viên thường bỏ sót nhiều loại quyền có rủi ro cao.

### 10.1. Privileged access

Quyền quản trị có thể thay đổi cấu hình, tạo tài khoản, truy cập dữ liệu hoặc vô hiệu hóa kiểm soát. Cần rà soát người được cấp quyền, role, phạm vi hệ thống, thời hạn, cơ chế PAM, quyền khẩn cấp và nhu cầu thực tế. Có thể cần phê duyệt kép giữa manager và system owner.

### 10.2. Service accounts và workload identities

Tài khoản dịch vụ thường không có người dùng đăng nhập tương tác, vì vậy cần xác định application/workload owner, mục đích, tài nguyên được truy cập, quyền, secret, lịch xoay vòng và phụ thuộc. Owner cần xác nhận workload còn hoạt động và quyền vẫn cần thiết. Tài khoản không rõ owner hoặc workload đã ngừng cần được điều tra và thu hồi có kiểm soát.

### 10.3. Shared accounts

Tài khoản dùng chung làm suy giảm khả năng quy trách nhiệm. Nếu chưa thể loại bỏ, cần xác định lý do, người quản lý, nhóm được phép sử dụng, cơ chế vault, log cá nhân hóa và điều kiện thay đổi thông tin xác thực. Chứng nhận cần xác nhận cả tính cần thiết của tài khoản và nhóm người có thể sử dụng.

### 10.4. Emergency / break-glass accounts

Không nên chứng nhận tài khoản khẩn cấp như một tài khoản người dùng thông thường. Cần xác nhận tài khoản vẫn cần tồn tại, thông tin xác thực được bảo vệ, người được phép kích hoạt, cơ chế giám sát sau sử dụng và kết quả kiểm tra định kỳ. Quyền truy cập khẩn cấp đã được sử dụng cần có review theo sự kiện.

### 10.5. Vendor và third-party accounts

Đối chiếu tài khoản với hợp đồng, sponsor nội bộ, thời hạn dịch vụ và phạm vi công việc. Quyền phải được thu hồi khi hợp đồng hoặc nhiệm vụ kết thúc. Sponsor không còn làm việc cần được thay thế; tài khoản không có sponsor là ngoại lệ cần xử lý.

### 10.6. Nested groups và quyền kế thừa

Một người có thể nhận quyền thông qua nhiều nhóm lồng nhau hoặc role được kế thừa. Báo cáo certification cần cho thấy quyền hiệu lực và đường kế thừa đủ rõ để certifier hiểu quyết định sẽ ảnh hưởng gì. Chỉ xem danh sách nhóm trực tiếp có thể bỏ sót quyền thực tế.

## 11. Segregation of duties và quyền xung đột

Segregation of duties (SoD – phân tách nhiệm vụ) ngăn một cá nhân có thể thực hiện các bước xung đột trong cùng một quy trình mà không có kiểm soát độc lập. Certification là cơ hội phát hiện xung đột quyền đang tồn tại.

Ví dụ, một người vừa có quyền tạo nhà cung cấp mới vừa có quyền phê duyệt thanh toán có thể tạo điều kiện gian lận. Một người vừa phát triển vừa triển khai trực tiếp lên production có thể bỏ qua bước kiểm tra độc lập.

### 11.1. Cách rà soát SoD

- Xác định các cặp hoặc nhóm quyền xung đột theo quy trình nghiệp vụ.
- Phân tích quyền hiệu lực, bao gồm quyền kế thừa và quyền tạm thời.
- Đối chiếu danh tính với role, nhóm và giao dịch có thể thực hiện.
- Xác định xung đột thực tế, xung đột tiềm tàng và phạm vi ngoại lệ.
- Yêu cầu thu hồi một trong các quyền hoặc áp dụng mitigating control có thể kiểm chứng.
- Ghi nhận người phê duyệt, lý do và ngày hết hạn nếu chấp nhận ngoại lệ.

### 11.2. Compensating controls cho SoD

Nếu chưa thể tách quyền vì giới hạn nhân sự hoặc kiến trúc, có thể yêu cầu phê duyệt độc lập, review giao dịch, giới hạn giá trị, giám sát tăng cường hoặc kiểm tra sau giao dịch. Biện pháp bù trừ cần có owner, tần suất, bằng chứng và điều kiện kết thúc.

### 11.3. Không chỉ dựa vào ma trận quyền tĩnh

Một số xung đột chỉ xuất hiện khi kết hợp quyền trên nhiều hệ thống hoặc khi xét chuỗi giao dịch. Cần kết hợp role matrix với quy trình nghiệp vụ, dữ liệu giao dịch và các quyền hiệu lực. Ma trận SoD cần được cập nhật khi chức năng hoặc quy trình thay đổi.

## 12. Chứng nhận theo role và theo entitlement

Có hai cách tiếp cận phổ biến, mỗi cách phù hợp với tình huống khác nhau.

| Cách tiếp cận | Nội dung | Ưu điểm | Hạn chế |
|---|---|---|---|
| Role-based certification | Certifier xác nhận người dùng còn cần role được gán hay không | Dễ hiểu, giảm số quyết định khi role được thiết kế tốt | Không thấy quyền tùy chỉnh hoặc entitlement ngoại lệ bên trong role |
| Entitlement-based certification | Xem xét từng quyền hoặc nhóm quyền cụ thể | Chi tiết, phát hiện quyền thừa và xung đột tốt hơn | Khối lượng lớn, khó hiểu nếu tên quyền mang tính kỹ thuật |
| Risk-based hybrid | Xem role tổng thể, nhưng drill-down vào quyền nhạy cảm hoặc ngoại lệ | Cân bằng giữa khối lượng và độ sâu | Cần phân loại quyền và dữ liệu hỗ trợ tốt |

Với hệ thống có role chuẩn ổn định, role-based certification có thể phù hợp cho phần lớn quyền. Quyền quản trị, quyền xuất dữ liệu, quyền truy cập dữ liệu nhạy cảm và quyền ngoại lệ nên được rà soát ở mức chi tiết hơn. Cần xác minh role không chứa quyền vượt quá mục đích đã công bố.

## 13. Thiết kế chiến dịch và trải nghiệm certifier

Người chứng nhận thường phải xử lý nhiều quyết định trong thời gian giới hạn. Nếu dữ liệu khó hiểu hoặc số lượng quá lớn, họ có thể phê duyệt hàng loạt mà không xem xét thực chất.

### 13.1. Chia chiến dịch theo nhóm

Có thể phân nhóm theo ứng dụng, đơn vị, loại danh tính, mức quyền hoặc mức criticality. Mỗi nhóm cần certifier phù hợp, ngày bắt đầu, deadline và quy tắc chuyển cấp. Không nên gửi cùng một danh sách cho nhiều người mà không xác định ai chịu trách nhiệm cuối cùng.

### 13.2. Cung cấp ngữ cảnh cho từng quyền

Giao diện nên hiển thị:

- Danh tính và trạng thái nhân sự/nhà cung cấp.
- Quản lý, sponsor và đơn vị.
- Ứng dụng, role và mô tả quyền bằng ngôn ngữ nghiệp vụ.
- Dữ liệu và chức năng có thể truy cập.
- Mức đặc quyền, SoD flag và mức criticality.
- Ngày cấp quyền, nguồn phê duyệt và ngày sử dụng gần nhất nếu dữ liệu đáng tin cậy.
- Quyết định kỳ trước và các ngoại lệ đang tồn tại.

Thông tin “last login” không tự nó chứng minh quyền không cần thiết. Một quyền ít dùng có thể cần cho công việc định kỳ hoặc ứng phó khẩn cấp. Certifier cần kết hợp usage data với nhiệm vụ và mục đích.

### 13.3. Tránh rubber-stamping

Không nên khuyến khích phê duyệt hàng loạt mà không xem xét. Có thể yêu cầu lý do riêng cho quyền đặc quyền, quyền nhạy cảm, quyền không sử dụng lâu hoặc quyền có xung đột. Theo dõi mẫu hành vi phê duyệt quá nhanh hoặc luôn giữ mọi quyền để xác định nhu cầu đào tạo hoặc kiểm tra bổ sung.

### 13.4. Nhắc nhở và chuyển cấp

Thiết lập thông báo trước hạn, nhắc lại, chuyển cấp cho quản lý và báo cáo các certifier chưa hoàn thành. Nếu certifier nghỉ việc hoặc thay đổi vai trò, cần chuyển chiến dịch cho người có thẩm quyền khác và lưu lịch sử.

## 14. Bằng chứng và audit trail

Bằng chứng cần cho phép người đánh giá tái dựng population, quyết định và kết quả remediation.

### 14.1. Bằng chứng đầu vào

- Danh sách tài khoản và quyền tại ngày chốt.
- Nguồn dữ liệu, truy vấn, filter và số lượng bản ghi.
- Đối chiếu với HRIS, vendor register, asset inventory và ứng dụng đích.
- Danh sách loại trừ, lý do và phê duyệt.
- Ma trận certifier và căn cứ phân công.

### 14.2. Bằng chứng quyết định

- Campaign ID, thời gian mở/đóng và kỳ chứng nhận.
- Identity ID, application, role và entitlement.
- Certifier, vai trò và thẩm quyền.
- Quyết định giữ, sửa, thu hồi hoặc chuyển cấp.
- Lý do và thông tin được sử dụng để ra quyết định.
- Thời điểm quyết định và lịch sử thay đổi.

### 14.3. Bằng chứng thực hiện

- Ticket remediation và người xử lý.
- Log provisioning/deprovisioning.
- Trạng thái quyền trên hệ thống đích sau thay đổi.
- Kết quả đối soát và danh sách lỗi.
- Hồ sơ ngoại lệ và phê duyệt nếu quyền được giữ lại có điều kiện.

### 14.4. Metadata và tính toàn vẹn

Lưu timestamp, timezone, source system, collector, query version, record count và vị trí repository. Hạn chế quyền sửa/xóa hồ sơ, bật audit trail và xác định retention. Ảnh chụp màn hình có thể bổ trợ nhưng không nên là bằng chứng duy nhất khi cần chứng minh population hoặc kết quả thực thi.

## 15. Quản lý ngoại lệ trong certification

Không phải mọi quyền đều có thể thu hồi ngay. Một số quyền có thể cần thiết cho vận hành, hỗ trợ khẩn cấp hoặc tương thích hệ thống cũ. Tuy nhiên, ngoại lệ cần được quản lý riêng và có giới hạn.

Một access exception nên có:

- Identity, ứng dụng, entitlement và phạm vi cụ thể.
- Lý do nghiệp vụ và risk scenario.
- Người đề nghị, risk owner và approver.
- Biện pháp bù trừ và bằng chứng.
- Ngày bắt đầu, ngày hết hạn và ngày review.
- Điều kiện thu hồi sớm.
- Liên kết đến finding hoặc action nếu có.

Nếu certifier chọn giữ quyền vượt chuẩn, hệ thống cần yêu cầu luồng exception phù hợp. Không nên xem quyết định “Keep” trong chiến dịch như sự chấp nhận rủi ro vô thời hạn. Khi ngoại lệ hết hạn, quyền phải được rà soát lại, thu hồi hoặc phê duyệt mới theo đúng thẩm quyền.

## 16. Tự động hóa và tích hợp IAM/IGA

Nền tảng IAM/IGA có thể tự động thu thập quyền, phân công certifier, nhắc hạn, tạo remediation task và đối chiếu kết quả. Tự động hóa giúp tăng độ bao phủ nhưng cần kiểm soát chất lượng dữ liệu và workflow.

### 16.1. Các năng lực nên có

- Connector lấy tài khoản và quyền từ hệ thống đích.
- Identity correlation để ghép đúng tài khoản với người hoặc workload.
- Role/entitlement catalog có mô tả nghiệp vụ.
- Risk-based campaign và mapping certifier.
- Decision workflow, delegation và escalation.
- Ticket integration cho thu hồi hoặc điều chỉnh quyền.
- Reconciliation sau provisioning/deprovisioning.
- Exception management và expiry notification.
- Audit trail, báo cáo và export bằng chứng.

### 16.2. Rủi ro tự động hóa

Nếu connector không đồng bộ đầy đủ, chiến dịch có thể bỏ sót tài khoản. Nếu identity correlation sai, quyền của người này có thể gán cho người khác. Nếu workflow tự đóng task khi API trả thành công nhưng ứng dụng đích chưa cập nhật, báo cáo có thể sai. Cần kiểm tra pagination, lỗi từng phần, mapping, tài khoản cục bộ và độ trễ dữ liệu.

### 16.3. Tự động thu hồi cần có guardrail

Tự động thu hồi quyền bị từ chối có thể giảm thời gian phơi nhiễm, nhưng cần xem xét quyền có tác động lớn đến dịch vụ và khả năng rollback. Có thể yêu cầu xác nhận bổ sung cho tài khoản hệ thống trọng yếu, đồng thời vẫn đặt SLA rõ ràng. Không nên để ngoại lệ kỹ thuật biến thành cơ chế bỏ qua mọi quyết định thu hồi.

## 17. Chỉ số theo dõi hiệu quả certification

Chỉ số cần phản ánh cả chất lượng chiến dịch và kết quả thay đổi quyền thực tế. Tỷ lệ phản hồi cao chưa đủ để kết luận kiểm soát hiệu quả.

| Chỉ số | Cách hiểu | Ý nghĩa quản trị |
|---|---|---|
| Campaign completion rate | Số quyết định hoàn tất / tổng quyết định cần thực hiện | Đo mức độ hoàn thành chiến dịch |
| On-time certification rate | Số quyết định đúng hạn / tổng quyết định đến hạn | Đo kỷ luật phản hồi |
| Population reconciliation rate | Tỷ lệ tài khoản/quyền đã đối chiếu với nguồn chuẩn | Đo tính đầy đủ của phạm vi |
| Revocation completion rate | Số quyền bị từ chối đã thu hồi và xác minh / tổng quyền bị từ chối | Đo hiệu quả remediation |
| Average revocation time | Thời gian từ quyết định thu hồi đến khi quyền thực sự bị loại bỏ | Đo thời gian phơi nhiễm còn lại |
| Unowned account count | Số tài khoản không có owner hợp lệ | Phát hiện lỗ hổng ownership |
| Privileged access review coverage | Tỷ lệ quyền đặc quyền được chứng nhận đúng kỳ | Theo dõi quyền trọng yếu |
| Exception age / expiry rate | Tuổi ngoại lệ và tỷ lệ ngoại lệ hết hạn | Phát hiện quyền vượt chuẩn kéo dài |
| Rubber-stamping indicator | Tỷ lệ quyết định giữ hàng loạt hoặc hoàn thành bất thường nhanh | Gợi ý cần kiểm tra chất lượng chứng nhận |
| SoD conflict remediation | Số xung đột được xử lý hoặc có mitigation được duyệt | Đo kết quả quản lý xung đột |
| Repeat access finding rate | Tỷ lệ phát hiện lặp lại qua các kỳ | Đo cải tiến bền vững |

### 17.1. Công thức minh họa

Trong một chiến dịch có 800 quyết định cần thực hiện. Certifier hoàn thành 760 quyết định trước deadline. Trong số 120 quyền bị từ chối, 114 quyền đã được thu hồi và xác minh trên hệ thống đích.

\[
\text{On-time certification rate} = \frac{760}{800} \times 100\% = 95\%
\]

\[
\text{Revocation completion rate} = \frac{114}{120} \times 100\% = 95\%
\]

Hai tỷ lệ bằng nhau trong ví dụ không có nghĩa chất lượng giống nhau. Tỷ lệ certification đo phản hồi của certifier; tỷ lệ revocation đo việc thực hiện quyết định. Cần theo dõi riêng số quyền còn tồn tại, thời gian xử lý và mức độ rủi ro.

### 17.2. Phân tầng báo cáo

Dashboard nên phân tích theo ứng dụng, tier, loại danh tính, quyền đặc quyền, certifier, đơn vị, quyết định và tuổi remediation. Một tỷ lệ hoàn thành chung cao có thể che giấu chiến dịch của hệ thống trọng yếu chưa hoàn tất hoặc một nhóm quyền bị từ chối nhưng chưa thu hồi.

## 18. Rủi ro và kiểm soát trong quy trình certification

| Risk scenario | Hậu quả | Kiểm soát cần xem xét |
|---|---|---|
| Population không đầy đủ | Quyền ngoài phạm vi không được xem xét | Reconciliation với hệ thống đích, inventory và nguồn HR/vendor |
| Certifier không phù hợp | Quyết định giữ/thu hồi thiếu căn cứ | Mapping theo business owner, data owner và application owner |
| Rubber-stamping | Quyền thừa tiếp tục tồn tại | Hiển thị ngữ cảnh, yêu cầu rationale và phân tích hành vi chứng nhận |
| Không phản hồi | Quyền không được xác nhận đúng hạn | Reminder, escalation và default action theo risk tier |
| Quyết định thu hồi không được thực hiện | Quyền vẫn tồn tại sau khi bị từ chối | Ticket, SLA, reconciliation và xác minh hệ thống đích |
| Tài khoản phi nhân sự bị bỏ sót | Service account hoặc vendor access tồn tại không kiểm soát | Owner attestation, vendor/CMDB mapping và rà soát chuyên biệt |
| Xung đột SoD không được phát hiện | Một người có thể thực hiện hành động xung đột | Rule analysis, role mining và review độc lập |
| Ngoại lệ không hết hạn | Quyền vượt chuẩn kéo dài | Expiry alert, owner, approver và auto-escalation |
| Connector sai hoặc thiếu dữ liệu | Báo cáo chứng nhận không phản ánh quyền thực tế | Connector health, data quality check và kiểm tra mẫu |
| Bằng chứng bị sửa hoặc mất | Không chứng minh được quyết định | Repository có phân quyền, audit trail và retention |

## 19. Ví dụ thực tế: chứng nhận quyền truy cập hệ thống CRM

Một doanh nghiệp sử dụng CRM để lưu hồ sơ khách hàng, lịch sử giao dịch và yêu cầu hỗ trợ. Hệ thống có 1.200 tài khoản nhân viên, 35 tài khoản đặc quyền và 18 tài khoản nhà cung cấp. Một số quyền được gán trực tiếp, một số được kế thừa qua nhóm. Mục tiêu là xác nhận quyền vẫn phù hợp và thu hồi quyền không còn nhu cầu.

### 19.1. Lập kế hoạch và population

System owner xác định CRM thuộc tier High, có dữ liệu khách hàng và chức năng xuất dữ liệu. IAM lấy danh sách tài khoản và entitlement; HRIS cung cấp trạng thái nhân sự; vendor management cung cấp hợp đồng và sponsor; ứng dụng CRM cung cấp quyền thực tế. Nhóm đối chiếu các nguồn và xác định tài khoản cục bộ hoặc quyền không khớp.

### 19.2. Phân công certifier

- Business manager xác nhận nhân viên còn cần truy cập cho nhiệm vụ.
- CRM application owner xác nhận role và quyền kỹ thuật.
- Data owner xem xét quyền xuất dữ liệu khách hàng.
- Privileged access owner rà soát 35 tài khoản đặc quyền.
- Vendor sponsor xác nhận 18 tài khoản nhà cung cấp còn hợp đồng và nhu cầu.

### 19.3. Quyết định và remediation

Chiến dịch phát hiện 24 tài khoản nhân viên chuyển vị trí vẫn giữ role cũ, 3 tài khoản nhà cung cấp không còn sponsor và 5 quyền xuất dữ liệu không có lý do nghiệp vụ hiện hành. Certifier quyết định giảm hoặc thu hồi quyền; IAM tạo task, thực hiện thay đổi và đối chiếu với CRM. Tài khoản chưa rõ owner được chuyển cấp để xác định sponsor và áp dụng giới hạn tạm thời.

### 19.4. Xác minh và báo cáo

Nhóm kiểm tra quyền thực tế sau thay đổi, xác nhận 24 role cũ đã được loại bỏ, 3 tài khoản nhà cung cấp đã bị khóa hoặc có owner mới được phê duyệt, 5 quyền export đã được thu hồi. Bằng chứng gồm population, quyết định, ticket, log thay đổi và kết quả đối chiếu. Các ngoại lệ còn lại có ngày hết hạn và risk owner.

### 19.5. Cải tiến sau chiến dịch

Phân tích cho thấy nhiều quyền tồn đọng do sự kiện chuyển vị trí chưa được gửi đến IAM. Tổ chức tạo action tích hợp HRIS với workflow điều chỉnh quyền, cập nhật role catalog và tăng đối soát theo sự kiện. Kết quả certification được dùng để cải thiện quy trình JML thay vì lặp lại việc thu hồi thủ công ở mỗi quý.

## 20. Sai lầm thường gặp

- **Chỉ rà soát tài khoản nhân viên:** bỏ sót service account, workload identity, nhà thầu và tài khoản khẩn cấp.
- **Dùng danh sách từ IAM mà không đối chiếu ứng dụng:** bỏ sót quyền cục bộ hoặc quyền kế thừa.
- **Giao tất cả quyết định cho quản lý trực tiếp:** người quản lý không hiểu quyền kỹ thuật hoặc dữ liệu.
- **Cho phép tự chứng nhận:** thiếu độc lập đối với quyền nhạy cảm.
- **Giữ quyền vì không có phản hồi:** biến im lặng thành phê duyệt.
- **Chỉ nhìn last login:** quyền ít dùng có thể vẫn cần; quyền đã dùng gần đây cũng có thể không hợp lệ.
- **Không yêu cầu lý do:** không thể giải thích vì sao quyền đặc quyền vẫn cần thiết.
- **Đóng campaign khi đã gửi yêu cầu:** chưa có quyết định hoặc remediation thực tế.
- **Tin trạng thái ticket:** không kiểm tra quyền trên hệ thống đích.
- **Không theo dõi ngoại lệ:** quyền vượt chuẩn kéo dài qua nhiều kỳ.
- **Bỏ qua SoD:** từng quyền riêng lẻ có vẻ hợp lệ nhưng kết hợp lại tạo xung đột.
- **Đếm tỷ lệ hoàn thành mà không đo thu hồi:** che giấu quyền vẫn tồn tại.
- **Không cải thiện role model:** cùng một loại quyền thừa tiếp tục xuất hiện ở kỳ sau.

## 21. Tự kiểm tra chất lượng periodic access certification

Trước khi đóng một chiến dịch, hãy tự hỏi:

- Mục tiêu, phạm vi, kỳ dữ liệu và tier của hệ thống đã rõ chưa?
- Population có đầy đủ tài khoản, entitlement, quyền kế thừa và tài khoản cục bộ không?
- Nhân viên, nhà thầu, service account, workload identity và tài khoản đặc quyền có được xem xét phù hợp không?
- Dữ liệu đã được đối chiếu với HRIS, vendor register, CMDB và ứng dụng đích chưa?
- Certifier có đúng thẩm quyền và hiểu quyền đang chứng nhận không?
- Có phân tách người dùng, manager, application owner và data owner khi cần không?
- Quyết định giữ quyền có rationale cho quyền nhạy cảm hoặc ngoại lệ không?
- Quy tắc không phản hồi, reminder và escalation đã được thực hiện chưa?
- Quyền bị từ chối đã được thu hồi hoặc giảm trên hệ thống đích chưa?
- Xung đột SoD và tài khoản không có owner đã được xử lý chưa?
- Ngoại lệ có owner, mitigation, approver và expiry không?
- Bằng chứng population, quyết định, remediation và audit trail có đầy đủ không?
- Các chỉ số có phân biệt completion với revocation effectiveness không?
- Phát hiện lặp lại có dẫn đến cải tiến JML, role model hoặc connector không?

## 22. Bài tập áp dụng

Một tổ chức chuẩn bị thực hiện certification cho hệ thống ERP. Hệ thống có 900 tài khoản nhân viên, 40 tài khoản đặc quyền, 25 tài khoản dịch vụ và 12 tài khoản nhà cung cấp. IAM có dữ liệu nhân viên nhưng chưa quản lý đầy đủ tài khoản cục bộ. Trong kỳ trước, 92% quyết định được hoàn thành đúng hạn nhưng chỉ 70% quyền bị từ chối được xác minh đã thu hồi. Một số certifier phê duyệt toàn bộ danh sách mà không ghi lý do.

Hãy thực hiện:

1. Xác định phạm vi và nguồn dữ liệu cần thu thập để tạo population đầy đủ.
2. Phân loại các nhóm danh tính và loại quyền cần cách chứng nhận riêng.
3. Đề xuất certifier cho nhân viên, quyền đặc quyền, service account và vendor account.
4. Thiết kế chu kỳ theo risk tier và giải thích các trigger ngoài lịch.
5. Xây dựng workflow với các quyết định Keep, Modify, Revoke, Clarify và Exception.
6. Đề xuất SLA, cách xác minh quyền bị từ chối đã bị loại bỏ và cách xử lý lỗi connector.
7. Nêu cách phát hiện rubber-stamping và xung đột SoD.
8. Xác định bằng chứng cần lưu và chỉ số báo cáo cho lãnh đạo.
9. Đề xuất các cải tiến sau chiến dịch để giảm quyền tồn đọng ở kỳ tiếp theo.

Một phương án tốt cần chứng minh population bao phủ cả quyền ngoài IAM trung tâm, phân công đúng người chứng nhận và tách tỷ lệ phản hồi khỏi kết quả thu hồi. Không nên kết luận kiểm soát hiệu quả chỉ vì 92% quyết định được hoàn thành nếu quyền bị từ chối vẫn còn trên hệ thống.

Periodic access certification là một kiểm soát quản trị giúp xác nhận quyền truy cập còn phù hợp với nhiệm vụ và mức rủi ro tại từng thời điểm. Khi tổ chức có population đầy đủ, người chứng nhận đúng thẩm quyền, quyết định dựa trên ngữ cảnh, remediation được thực hiện và xác minh trên hệ thống đích, quyền thừa và xung đột nhiệm vụ có thể được phát hiện trước khi trở thành sự cố. Kết quả chứng nhận cũng cung cấp dữ liệu để cải thiện quy trình vòng đời danh tính, thiết kế role và trách nhiệm của chủ sở hữu tài sản.
