# Rà soát quyền truy cập đặc quyền (Privileged Access Review)

Một tổ chức có thể giới hạn quyền người dùng thông thường khá chặt chẽ nhưng vẫn có rủi ro lớn nếu tài khoản quản trị, tài khoản dịch vụ hoặc vai trò cloud được cấp quá rộng và không được rà soát. Một quản trị viên đã chuyển bộ phận có thể vẫn giữ quyền truy cập cơ sở dữ liệu; tài khoản nhà cung cấp có thể còn hoạt động sau khi hợp đồng kết thúc; service account có thể dùng chung một mật khẩu lâu năm; hoặc một người có thể vừa tạo vừa phê duyệt giao dịch quan trọng. Những quyền này thường có khả năng thay đổi cấu hình, dữ liệu, danh tính hoặc hoạt động của nhiều hệ thống.

**Rà soát quyền truy cập đặc quyền (privileged access review)** là hoạt động xác minh có hệ thống rằng các tài khoản, danh tính và quyền có mức đặc quyền cao vẫn cần thiết, được cấp đúng người hoặc workload, có chủ sở hữu, phù hợp nhiệm vụ, được bảo vệ và được phê duyệt theo chính sách. Rà soát cần xem xét cả quyền trực tiếp lẫn quyền kế thừa qua nhóm, vai trò, chính sách hoặc quan hệ tin cậy.

Trong module **SECURITY_GOVERNANCE_RISK**, privileged access review là một kiểm soát quản trị IAM quan trọng để giảm nguy cơ lạm dụng quyền, chiếm đoạt tài khoản, thay đổi trái phép, truy cập dữ liệu nhạy cảm và vi phạm phân tách nhiệm vụ. Hoạt động này liên kết danh mục danh tính, quản lý vòng đời truy cập, PAM, quản trị cloud, kiểm soát nhà cung cấp, đánh giá residual risk và bằng chứng kiểm toán. Một đợt rà soát chỉ có giá trị khi quần thể được xác định đầy đủ, người có thẩm quyền đưa ra quyết định có căn cứ, hành động thu hồi được hoàn tất và kết quả được lưu lại.

## 1. Quyền truy cập đặc quyền là gì?

**Quyền truy cập đặc quyền (privileged access)** là quyền cho phép một danh tính thực hiện hành động có ảnh hưởng cao đối với hệ thống, dữ liệu, cấu hình, tài khoản, dịch vụ hoặc quy trình. Quyền này có thể cho phép tạo/xóa người dùng, cấp quyền, thay đổi cấu hình bảo mật, truy cập dữ liệu nhạy cảm, triển khai mã, quản trị hạ tầng hoặc điều khiển dịch vụ trọng yếu.

Đặc quyền không chỉ nằm ở tài khoản có tên `administrator` hoặc `root`. Một danh tính có thể trở thành đặc quyền thông qua vai trò, nhóm, quyền kế thừa, quyền trên tài nguyên cloud, quyền triển khai CI/CD, quyền quản trị cơ sở dữ liệu hoặc quyền phê duyệt nghiệp vụ.

Ví dụ về quyền đặc quyền:

- Quản trị hệ điều hành, máy chủ, hypervisor hoặc thiết bị mạng.
- Quản trị hệ thống IAM, cấp vai trò hoặc đặt lại phương thức xác thực.
- Quản trị tenant cloud, subscription, project, tài khoản billing hoặc policy.
- Truy cập trực tiếp dữ liệu sản xuất, kho dữ liệu khách hàng hoặc cơ sở dữ liệu nhân sự.
- Quản trị nền tảng bảo mật như EDR, SIEM, firewall, DLP, KMS hoặc hệ thống sao lưu.
- Sửa pipeline triển khai, ký artifact, quản lý secret hoặc phát hành phần mềm vào production.
- Thay đổi cấu hình ứng dụng, quyền API hoặc danh tính workload.
- Thực hiện giao dịch nhạy cảm, phê duyệt thanh toán hoặc thay đổi dữ liệu chủ.

Một quyền có thể không được xem là đặc quyền trong một hệ thống nhưng trở nên nhạy cảm khi kết hợp với quyền khác. Ví dụ, quyền đọc kho dữ liệu cùng quyền xuất dữ liệu có thể cho phép lấy lượng lớn thông tin; quyền tạo tài khoản cùng quyền phê duyệt có thể phá vỡ phân tách nhiệm vụ.

## 2. Privileged access review là gì?

Privileged access review là quá trình định kỳ hoặc theo sự kiện để xác nhận các quyền đặc quyền vẫn phù hợp. Người rà soát cần biết ai hoặc workload nào đang sở hữu quyền, quyền cho phép làm gì, quyền được sử dụng ở đâu, lý do nghiệp vụ còn hiệu lực và có cần tiếp tục duy trì hay không.

Rà soát không chỉ hỏi “tài khoản này có thuộc nhân viên hiện tại không?”. Cần kiểm tra cả:

- Danh tính có người hoặc chủ sở hữu chịu trách nhiệm rõ ràng không?
- Quyền có gắn với nhiệm vụ hiện tại và nhu cầu cụ thể không?
- Mức quyền có vượt quá mức tối thiểu cần thiết không?
- Quyền có được cấp, phê duyệt và ghi nhận đúng quy trình không?
- Có quyền xung đột với nhiệm vụ khác hoặc tạo toxic combination không?
- Có tài khoản dùng chung, tài khoản mồ côi, không hoạt động hoặc không có owner không?
- Có thể dùng quyền tạm thời, JIT hoặc quyền giới hạn thay cho quyền thường trực không?
- Phương thức xác thực, giám sát và ghi log có phù hợp mức đặc quyền không?
- Các ngoại lệ và quyền khẩn cấp có còn cần thiết, còn hiệu lực và được kiểm soát không?

Kết quả của mỗi quyền hoặc entitlement nên được xác định rõ: giữ nguyên, giảm quyền, chuyển owner, thay bằng quyền tạm thời, vô hiệu hóa, thu hồi hoặc điều tra thêm. Không nên kết thúc một đợt review chỉ bằng trạng thái “đã xem” mà không có quyết định cụ thể.

## 3. Mục tiêu quản trị của rà soát quyền đặc quyền

Rà soát quyền đặc quyền hỗ trợ nhiều mục tiêu quản trị:

- **Thực thi least privilege:** chỉ duy trì quyền cần thiết cho công việc và trong phạm vi phù hợp.
- **Giảm bề mặt tấn công:** hạn chế số tài khoản, vai trò và đường truy cập có thể gây ảnh hưởng lớn.
- **Ngăn lạm dụng và sai sót:** phát hiện quyền không còn phù hợp, quyền quá rộng và tổ hợp quyền xung đột.
- **Quản lý vòng đời danh tính:** bảo đảm quyền được cập nhật khi tuyển dụng, chuyển vị trí, thay đổi hợp đồng hoặc chấm dứt quan hệ.
- **Bảo vệ tài sản trọng yếu:** kiểm soát quyền trên production, dữ liệu nhạy cảm, nền tảng bảo mật và hạ tầng dùng chung.
- **Tăng trách nhiệm giải trình:** xác định owner, reviewer, approver và người thực hiện thay đổi.
- **Hỗ trợ tuân thủ và kiểm toán:** tạo bằng chứng về việc quyền được xác nhận, xử lý và xác minh.
- **Giảm rủi ro nhà cung cấp:** phát hiện quyền của bên thứ ba không còn nhu cầu hoặc vượt phạm vi hợp đồng.
- **Cải thiện vận hành IAM/PAM:** nhận diện nhóm quyền cần chuyển sang JIT, vaulting, session control hoặc tự động hóa.

Rà soát quyền là một kiểm soát phát hiện. Nó bổ sung cho kiểm soát phòng ngừa như phê duyệt trước cấp quyền, MFA, PAM và tự động hóa vòng đời; không thay thế các kiểm soát đó.

## 4. Phạm vi danh tính và quyền cần rà soát

Một đợt review đáng tin cậy phải xác định đúng quần thể. Nếu chỉ lấy danh sách người dùng từ một thư mục mà bỏ qua tài khoản cloud, local admin, API key hoặc service identity, kết luận có thể tạo cảm giác an toàn sai.

### 4.1. Tài khoản con người

- Tài khoản quản trị viên hệ điều hành, cơ sở dữ liệu, mạng và ứng dụng.
- Tài khoản quản trị tenant, cloud subscription, project và nền tảng SaaS.
- Tài khoản bảo mật như SIEM, EDR, IAM, PAM, DLP và KMS.
- Tài khoản vận hành production, hỗ trợ khách hàng và xử lý dữ liệu.
- Tài khoản nhà cung cấp, tư vấn, đối tác hoặc nhân sự thuê ngoài.
- Tài khoản khẩn cấp (break-glass/emergency access).

### 4.2. Danh tính phi con người

- Service account chạy tác vụ nền hoặc tích hợp ứng dụng.
- Workload identity, managed identity và cloud service principal.
- API key, access token, certificate và credential của hệ thống.
- Tài khoản CI/CD, build agent, deployment bot và automation identity.
- Tài khoản sao lưu, giám sát, đồng bộ hoặc truy cập dữ liệu tự động.

Danh tính phi con người cần owner là cá nhân hoặc nhóm chịu trách nhiệm, mục đích, phạm vi quyền, hệ thống sử dụng, cách xác thực, nơi lưu secret và quy trình xoay vòng/thu hồi. Không thể yêu cầu một service account tự xác nhận quyền của chính nó.

### 4.3. Quyền trực tiếp và quyền kế thừa

Rà soát cần tính đến:

- Quyền được gán trực tiếp cho user hoặc service identity.
- Quyền thông qua nhóm lồng nhau hoặc nhóm động.
- Quyền thông qua role, policy, permission set hoặc entitlement bundle.
- Quyền kế thừa từ folder, subscription, project, database, tenant hoặc resource hierarchy.
- Quyền thông qua trust relationship, federation, delegated administration hoặc cross-account access.
- Quyền được cấp qua workflow, pipeline hoặc công cụ quản trị trung gian.

Chỉ xem tên role mà không phân tích quyền thực tế có thể bỏ sót mức đặc quyền. Một role có tên “ReadOnly” vẫn có thể cho phép đọc dữ liệu nhạy cảm hoặc truy cập log chứa bí mật.

### 4.4. Quyền thường trực và quyền tạm thời

- **Standing privilege:** quyền được duy trì liên tục, kể cả khi không sử dụng.
- **Eligible privilege:** danh tính đủ điều kiện kích hoạt quyền sau khi đáp ứng điều kiện hoặc phê duyệt.
- **Just-in-time (JIT) access:** quyền được cấp trong khoảng thời gian ngắn theo yêu cầu cụ thể.
- **Emergency access:** quyền khẩn cấp để duy trì hoặc khôi phục dịch vụ khi quy trình thông thường không khả dụng.

Rà soát nên xem xét cả quyền đã kích hoạt lẫn quyền đủ điều kiện. Quyền tạm thời cũng cần kiểm tra mục đích, thời hạn, người phê duyệt và nhật ký sử dụng.

## 5. Phân biệt identity, account, role và entitlement

Các khái niệm này liên quan nhưng không đồng nhất:

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| Identity | Danh tính của người, workload hoặc hệ thống | Nhân viên, service principal, workload identity |
| Account | Đối tượng đăng nhập hoặc định danh trong một hệ thống | Tài khoản AD, tài khoản database, cloud account |
| Role | Tập hợp quyền được định nghĩa theo chức năng | Database Administrator, Cloud Security Admin |
| Entitlement | Quyền hoặc khả năng cụ thể được gán | Tạo user, xóa snapshot, đọc bảng khách hàng |
| Group | Cơ chế gom danh tính để gán quyền hoặc policy | Nhóm `prod-admins` |
| Privilege path | Chuỗi quan hệ dẫn đến quyền thực tế | User → group → role → quyền quản trị project |

Một người có thể có nhiều account trên nhiều hệ thống; một account có thể nhận nhiều role; một role có thể chứa nhiều entitlement. Do đó, số lượng tài khoản không phản ánh đầy đủ mức đặc quyền. Cần tổng hợp theo identity và quyền hiệu lực, đồng thời giữ được liên kết đến từng hệ thống nguồn.

## 6. Xác định mức độ đặc quyền và phân tầng review

Không phải mọi quyền quản trị đều có cùng mức tác động. Tổ chức nên phân tầng dựa trên khả năng thay đổi hệ thống, phạm vi dữ liệu, khả năng cấp quyền cho người khác và mức độ trọng yếu của dịch vụ.

### Các yếu tố phân tầng

- Có thể tạo, sửa hoặc xóa danh tính và quyền không?
- Có thể thay đổi cấu hình bảo mật, tắt logging hoặc vô hiệu hóa kiểm soát không?
- Có thể truy cập dữ liệu nhạy cảm hoặc xuất lượng lớn dữ liệu không?
- Có thể triển khai mã hoặc thay đổi hệ thống production không?
- Có quyền trên nhiều hệ thống, tenant hoặc đơn vị không?
- Có thể thay đổi khóa, secret, backup hoặc cơ chế phục hồi không?
- Có thể phê duyệt giao dịch hoặc tự phê duyệt hành động của mình không?
- Hệ thống có hỗ trợ dịch vụ trọng yếu hoặc hoạt động thiết yếu không?

### Ví dụ phân tầng

| Tầng | Đặc điểm | Cách rà soát gợi ý |
|---|---|---|
| Tier 0 / Enterprise critical | Quản trị danh tính gốc, domain, tenant hoặc nền tảng điều khiển toàn doanh nghiệp | Review thường xuyên, owner cấp cao, kiểm tra độc lập, giám sát liên tục và JIT khi khả thi |
| Tier 1 / Critical platform | Quản trị hệ thống production, cơ sở dữ liệu trọng yếu, mạng lõi hoặc nền tảng bảo mật | Review theo chu kỳ ngắn hơn, phân tích quyền hiệu lực và xác minh hành động thu hồi |
| Tier 2 / Business application | Quản trị ứng dụng, dữ liệu nghiệp vụ hoặc dịch vụ của một BU | Review theo rủi ro, xác nhận của owner ứng dụng/dữ liệu và quản lý BU |
| Tier 3 / Limited scope | Quyền có phạm vi hẹp, tác động thấp và không thể mở rộng quyền đáng kể | Review theo lịch chung, kiểm tra ngoại lệ và thay đổi vai trò |

Tên tier chỉ là ví dụ. Tổ chức cần xây dựng định nghĩa phù hợp kiến trúc và mô hình quản trị của mình. Một quyền trên SaaS nhỏ vẫn có thể thuộc tầng cao nếu nó quản lý dữ liệu nhạy cảm hoặc có khả năng cấp quyền sang hệ thống khác.

## 7. Nguồn dữ liệu và tính đầy đủ của quần thể

Quần thể review (review population) là toàn bộ danh tính, tài khoản, role và entitlement thuộc phạm vi trong kỳ. Tính đầy đủ của quần thể là điều kiện tiên quyết: nếu thiếu tài khoản hoặc quan hệ quyền, người rà soát không thể xác nhận toàn bộ đặc quyền.

### Nguồn dữ liệu thường dùng

- Identity Provider và directory như AD/LDAP hoặc nền tảng SSO.
- Hệ thống IAM/IGA và catalog quyền.
- PAM, password vault, session manager và hệ thống cấp quyền tạm thời.
- Cloud control plane, subscription, project, organization và IAM policy.
- Hệ thống operating system, database, network và security tooling.
- Ứng dụng nghiệp vụ, SaaS, ERP, CRM và nền tảng dữ liệu.
- Nền tảng CI/CD, source control, artifact registry và secret manager.
- Danh mục nhân sự, nhà thầu, nhà cung cấp và hồ sơ hợp đồng.
- CMDB, application inventory, service catalog và danh mục owner.
- Log cấp quyền, thay đổi role và lịch sử sử dụng.

### Kiểm tra độ đầy đủ

Trước khi gửi danh sách cho reviewer, cần:

1. Xác định hệ thống, tenant, môi trường và loại danh tính thuộc phạm vi.
2. Đối chiếu danh mục account với nguồn identity và hệ thống đích.
3. Bao gồm local account, emergency account, service identity và quyền cloud khi có liên quan.
4. Phân giải nhóm lồng nhau, role kế thừa và quan hệ trust.
5. Xác định tài khoản không có owner, không có người dùng tương ứng hoặc không đồng bộ với HR/vendor records.
6. Ghi ngày trích xuất, nguồn, truy vấn, bộ lọc và các loại đối tượng bị loại trừ.
7. Xác nhận số lượng và chênh lệch với chủ sở hữu hệ thống.

Không nên tuyên bố review hoàn tất cho toàn bộ hệ thống nếu nguồn dữ liệu không đầy đủ. Các giới hạn phải được ghi nhận, đánh giá tác động và có kế hoạch xử lý.

## 8. Tiêu chí đánh giá từng quyền đặc quyền

Người rà soát cần đưa ra quyết định dựa trên tiêu chí chung, không chỉ xác nhận theo cảm tính hoặc vì người dùng đang giữ quyền từ lâu.

### Nhu cầu công việc

- Người hoặc workload còn thực hiện nhiệm vụ cần quyền không?
- Vai trò, dự án, hợp đồng hoặc trách nhiệm đã thay đổi chưa?
- Quyền có được sử dụng trong công việc thực tế không?
- Có cách thực hiện công việc bằng quyền thấp hơn không?

### Phạm vi và mức quyền

- Quyền có vượt quá tài nguyên, dữ liệu hoặc môi trường cần thiết không?
- Có quyền quản trị toàn tenant khi chỉ cần quản trị một project không?
- Có quyền đọc, ghi, xóa, export hoặc cấp quyền không cần thiết không?
- Có thể thay bằng role được giới hạn theo resource, thời gian hoặc điều kiện không?

### Chủ sở hữu và truy vết

- Account/identity có owner rõ ràng không?
- Có mục đích, hệ thống, ứng dụng và môi trường sử dụng không?
- Có phê duyệt ban đầu và cơ sở cấp quyền không?
- Có thể truy vết hoạt động đến một người chịu trách nhiệm không?

### Kiểm soát xác thực và phiên

- MFA hoặc phương thức xác thực mạnh có được áp dụng không?
- Có dùng tài khoản cá nhân định danh thay cho tài khoản dùng chung không?
- Có quản lý mật khẩu/secret qua vault và xoay vòng theo chính sách không?
- Có giới hạn thời gian phiên, nguồn truy cập và điều kiện kích hoạt không?
- Có ghi log, giám sát và lưu session phù hợp không?

### Phân tách nhiệm vụ

- Người có quyền tạo có đồng thời quyền phê duyệt không?
- Có thể tự cấp quyền hoặc tự thay đổi log để che giấu hành động không?
- Có xung đột với nhiệm vụ kiểm soát, đối soát hoặc kiểm toán không?
- Có kiểm soát bù trừ được phê duyệt nếu không thể tách nhiệm vụ không?

## 9. Rà soát phân tách nhiệm vụ và toxic combinations

**Phân tách nhiệm vụ (segregation of duties – SoD)** nhằm ngăn một cá nhân có thể thực hiện toàn bộ các bước nhạy cảm mà không có kiểm tra độc lập. **Toxic combination** là tổ hợp quyền tạo ra khả năng xung đột hoặc lạm dụng đáng kể.

Ví dụ về tổ hợp cần xem xét:

- Tạo nhà cung cấp và phê duyệt thanh toán cho nhà cung cấp đó.
- Tạo giao dịch và tự phê duyệt giao dịch.
- Cấp quyền IAM và xóa log kiểm tra hoạt động cấp quyền.
- Triển khai mã production và thay đổi kết quả kiểm thử hoặc phê duyệt release.
- Quản trị database và vô hiệu hóa logging/audit trail.
- Quản lý khóa mã hóa và tự truy cập dữ liệu mà không có kiểm soát độc lập.
- Tạo tài khoản quản trị và phê duyệt yêu cầu của chính tài khoản đó.

### Cách rà soát SoD

1. Xác định quy trình và các bước có rủi ro xung đột.
2. Định nghĩa cặp hoặc nhóm entitlement không nên cùng tồn tại.
3. Tổng hợp quyền trực tiếp, quyền kế thừa và quyền qua nhóm.
4. Tìm người dùng hoặc workload có tổ hợp xung đột.
5. Xác minh quyền có thực sự cho phép thực hiện các bước xung đột không.
6. Đánh giá mức độ, bối cảnh và kiểm soát bù trừ.
7. Tách quyền hoặc thiết lập kiểm tra độc lập có bằng chứng.

Không phải mọi cặp quyền xuất hiện cùng nhau đều là vi phạm. Cần xác minh khả năng thực hiện thực tế, phạm vi và kiểm soát bù trừ. Nếu ngoại lệ SoD được chấp nhận, phải có owner, approver, thời hạn, giám sát và kế hoạch loại bỏ khi có thể.

## 10. Tần suất rà soát và sự kiện kích hoạt

Tần suất cần dựa trên mức đặc quyền, độ nhạy cảm của tài sản, tốc độ thay đổi và mức rủi ro. Không có một chu kỳ duy nhất phù hợp với mọi hệ thống.

### Rà soát định kỳ

Ví dụ về cách phân lịch:

| Phạm vi | Chu kỳ tham khảo | Lý do |
|---|---|---|
| Danh tính đặc quyền cấp doanh nghiệp/Tier 0 | Hằng tháng hoặc thường xuyên hơn theo chính sách | Tác động rất rộng nếu bị lạm dụng |
| Tài khoản quản trị production và nền tảng trọng yếu | Hằng quý hoặc theo chu kỳ ngắn hơn | Quyền cao và thay đổi thường xuyên |
| Quyền quản trị ứng dụng nghiệp vụ | Hằng quý hoặc nửa năm theo rủi ro | Phụ thuộc mức nhạy cảm và quy mô |
| Service account và workload identity | Theo chu kỳ rủi ro, kết hợp rà soát owner/usage | Không có người dùng trực tiếp nhưng có thể giữ quyền lâu dài |
| Tài khoản nhà cung cấp | Theo thời hạn hợp đồng, định kỳ và khi thay đổi dịch vụ | Quyền phụ thuộc phạm vi hỗ trợ và quan hệ bên thứ ba |
| Break-glass account | Kiểm tra sẵn sàng định kỳ và rà soát sau mỗi lần sử dụng | Cần sẵn sàng nhưng phải kiểm soát chặt |

Đây là chu kỳ minh họa, không phải yêu cầu pháp lý hoặc chuẩn chung. Chính sách cần đặt chu kỳ cuối cùng dựa trên đánh giá rủi ro, nghĩa vụ và khả năng vận hành.

### Rà soát theo sự kiện

Không nên đợi đến kỳ review tiếp theo khi có thay đổi trọng yếu. Trigger có thể gồm:

- Nhân viên chuyển bộ phận, thay đổi chức năng hoặc nghỉ việc.
- Nhà thầu hoặc nhà cung cấp kết thúc hợp đồng hoặc thay đổi phạm vi.
- Dự án, ứng dụng hoặc môi trường bị ngừng hoạt động.
- Tài khoản có hành vi bất thường hoặc bị nghi ngờ xâm phạm.
- Thay đổi kiến trúc, tenant, trust relationship hoặc quyền cloud.
- Phát hiện SoD conflict, account không owner hoặc quyền không sử dụng kéo dài.
- Sự cố, kiểm toán hoặc đánh giá tuân thủ phát hiện thiếu sót.
- Thay đổi mức độ trọng yếu của dữ liệu hoặc dịch vụ.

## 11. Vai trò và trách nhiệm trong review

Rà soát quyền đặc quyền cần phân biệt người hiểu nhu cầu nghiệp vụ, người hiểu tài sản kỹ thuật, người có quyền quyết định và người thực hiện thu hồi.

| Vai trò | Trách nhiệm |
|---|---|
| Identity owner | Duy trì định danh và quan hệ với người/workload chịu trách nhiệm |
| Account/technical owner | Xác nhận mục đích, hệ thống, quyền hiệu lực và hoạt động kỹ thuật |
| Resource/data owner | Xác nhận quyền có phù hợp với mức nhạy cảm và mục đích sử dụng tài sản không |
| Manager/business owner | Xác nhận nhu cầu công việc và vai trò hiện tại của nhân sự |
| Privileged access/PAM team | Cung cấp danh sách quyền, quản lý vault, JIT, session và hỗ trợ thực hiện thay đổi |
| IAM/IGA team | Điều phối chiến dịch review, tổng hợp dữ liệu, workflow, nhắc việc và báo cáo |
| Security/GRC | Định nghĩa tiêu chí, phân tầng rủi ro, giám sát ngoại lệ và báo cáo |
| HR/vendor management | Cung cấp trạng thái nhân sự, hợp đồng và sự kiện vòng đời |
| Risk owner | Đánh giá residual risk và đề xuất chấp nhận trong thẩm quyền |
| Approver có thẩm quyền | Quyết định ngoại lệ, quyền trọng yếu hoặc rủi ro vượt ngưỡng |
| Internal audit | Đánh giá độc lập thiết kế và vận hành quy trình; không tự xác nhận thay business owner |

Người rà soát cần đủ hiểu biết và thẩm quyền để xác nhận nhu cầu. Không nên để chính người đang giữ quyền đặc quyền tự phê duyệt quyền của mình. Với quyền rất nhạy cảm, nên có xác nhận của cả quản lý nghiệp vụ và chủ sở hữu tài sản hoặc kiểm soát độc lập.

## 12. Quy trình privileged access review

Một quy trình đầy đủ có thể gồm các bước sau:

### Bước 1: Xác định phạm vi và mục tiêu

Chọn hệ thống, tenant, môi trường, loại danh tính, loại entitlement và kỳ rà soát. Xác định mức đặc quyền, tiêu chí và người có quyền xác nhận.

### Bước 2: Thu thập dữ liệu quyền

Trích xuất account, identity, group, role, policy, entitlement, trạng thái hoạt động, owner, thời gian cấp và lịch sử thay đổi từ các nguồn được xác định.

### Bước 3: Kiểm tra độ đầy đủ và chuẩn hóa

Đối chiếu với danh mục tài sản, HR, vendor, IAM và nguồn hệ thống đích. Phân giải quyền kế thừa, nhóm lồng nhau và quan hệ trust. Đánh dấu bản ghi thiếu owner hoặc dữ liệu không rõ.

### Bước 4: Phân tích rủi ro trước review

Tìm tài khoản không owner, tài khoản không hoạt động, quyền quá rộng, SoD conflict, tài khoản dùng chung, quyền ngoài giờ hoặc quyền chưa có phê duyệt. Ưu tiên các trường hợp có tác động cao.

### Bước 5: Gửi danh sách cho reviewer

Mỗi bản ghi cần hiển thị danh tính, quyền thực tế, hệ thống/tài nguyên, mục đích, lịch sử và tiêu chí để reviewer đưa ra quyết định. Tránh gửi danh sách chỉ có tên role mà không giải thích quyền.

### Bước 6: Xác nhận và quyết định

Reviewer chọn giữ, giảm, thu hồi, chuyển owner, yêu cầu điều tra hoặc đề xuất ngoại lệ. Quyết định cần có lý do, người xác nhận và thời điểm.

### Bước 7: Phê duyệt độc lập khi cần

Các quyền trọng yếu, ngoại lệ SoD hoặc quyền vượt ngưỡng cần approver theo ma trận thẩm quyền. Reviewer không được tự phê duyệt ngoại lệ của chính mình.

### Bước 8: Thực hiện hành động

IAM/PAM hoặc owner hệ thống thực hiện thay đổi. Tạo ticket, ghi nhận người thực hiện, thời gian, hệ thống và trạng thái.

### Bước 9: Xác minh sau thay đổi

Đối chiếu quyền hiệu lực sau khi xử lý, kiểm tra quyền kế thừa và xác nhận không còn đường truy cập ngoài dự kiến. Với quyền nhạy cảm, cần xác minh độc lập hoặc bằng chứng kỹ thuật.

### Bước 10: Đóng chiến dịch và báo cáo

Tổng hợp tỷ lệ hoàn thành, quyết định, hành động mở, ngoại lệ, dữ liệu thiếu và rủi ro còn lại. Chỉ đánh dấu review hoàn tất khi các điều kiện đóng được đáp ứng hoặc phần chưa xử lý được chuyển sang hồ sơ theo dõi có owner và deadline.

```mermaid
flowchart TD
    A[Xác định phạm vi và tiêu chí] --> B[Thu thập danh tính và quyền]
    B --> C[Đối chiếu, chuẩn hóa và kiểm tra độ đầy đủ]
    C --> D[Phân tích quyền dư thừa và xung đột]
    D --> E[Gửi danh sách cho reviewer]
    E --> F[Giữ, giảm, thu hồi hoặc điều tra]
    F --> G{Cần ngoại lệ?}
    G -->|Có| H[Trình phê duyệt và ghi điều kiện]
    G -->|Không| I[Tạo hành động IAM/PAM]
    H --> I
    I --> J[Xác minh quyền hiệu lực sau xử lý]
    J --> K[Báo cáo và đóng chiến dịch]
```

## 13. Hướng dẫn reviewer đưa ra quyết định

Reviewer cần đánh giá quyền theo bối cảnh công việc và rủi ro, không chỉ dựa trên việc người dùng từng được cấp quyền.

### Các lựa chọn quyết định

| Quyết định | Khi sử dụng | Việc tiếp theo |
|---|---|---|
| Retain | Quyền vẫn cần thiết, phù hợp và có owner | Ghi căn cứ và kỳ review tiếp theo |
| Reduce | Quyền rộng hơn nhu cầu | Xác định entitlement cần bỏ hoặc giới hạn |
| Revoke | Không còn nhu cầu hoặc không hợp lệ | Tạo yêu cầu thu hồi và xác minh |
| Transfer ownership | Account/service identity còn cần nhưng owner đã thay đổi | Xác định owner mới và xác nhận trách nhiệm |
| Investigate | Không đủ thông tin hoặc có dấu hiệu bất thường | Tạm kiểm soát phù hợp, điều tra và đặt hạn quyết định |
| Exception/acceptance | Có lý do đặc biệt và chính sách cho phép | Trình approver, ghi phạm vi, kiểm soát bù trừ và ngày hết hạn |

### Câu hỏi cho từng entitlement

1. Người hoặc workload nào sử dụng quyền này?
2. Quyền cho phép thực hiện hành động cụ thể nào?
3. Nhiệm vụ hiện tại có cần hành động đó không?
4. Có thể thay bằng quyền thấp hơn hoặc quyền tạm thời không?
5. Quyền có giới hạn đúng tài nguyên, môi trường và thời gian không?
6. Có xung đột với nhiệm vụ khác không?
7. Có owner, phê duyệt và bằng chứng sử dụng phù hợp không?
8. Nếu giữ quyền, cần biện pháp giám sát hoặc điều kiện nào?

### Xử lý reviewer không phản hồi

Không nên tự động coi im lặng là phê duyệt. Chính sách cần xác định hạn phản hồi, nhắc việc, chuyển cấp và cách xử lý khi quá hạn. Với quyền đặc quyền trọng yếu, có thể yêu cầu tạm khóa hoặc thu hồi nếu không có xác nhận theo quy tắc đã phê duyệt, nhưng phải đánh giá ảnh hưởng vận hành và phương án dự phòng. Quyết định cuối cùng cần được ghi nhận.

## 14. Quản lý tài khoản break-glass và emergency access

Break-glass account là danh tính đặc biệt dùng khi cơ chế xác thực, IAM hoặc quy trình thông thường không khả dụng. Tài khoản này cần sẵn sàng cho tình huống khẩn cấp nhưng cũng có thể tạo rủi ro lớn nếu bị lạm dụng.

Rà soát break-glass nên xác minh:

- Tài khoản có thực sự cần thiết và có mục đích rõ ràng không?
- Có số lượng tối thiểu và phạm vi quyền được giới hạn không?
- Credential được lưu và bảo vệ theo cơ chế kiểm soát phù hợp không?
- Có quy trình truy cập khẩn cấp, phê duyệt hoặc thông báo theo tình huống không?
- Có cảnh báo khi tài khoản được sử dụng không?
- Mỗi lần sử dụng có người thực hiện, lý do, thời gian và ticket liên quan không?
- Credential có được xoay vòng sau khi sử dụng hoặc theo chính sách không?
- Có kiểm tra định kỳ để xác nhận tài khoản vẫn hoạt động khi cần và không bị thay đổi trái phép không?

Việc thử tài khoản cần được lập kế hoạch để không gây khóa tài khoản hoặc gián đoạn dịch vụ. Sau mỗi lần sử dụng, cần rà soát hoạt động, thay đổi phát sinh và quyền đã được dùng; không đợi đến kỳ review tiếp theo.

## 15. Rà soát service account và workload identity

Service account và workload identity thường có vòng đời khác tài khoản nhân viên. Chúng có thể tồn tại lâu, chạy tự động và có quyền rộng để tránh gián đoạn tác vụ. Vì không có người dùng trực tiếp, việc xác định owner và mục đích là trọng tâm.

### Thông tin cần có

- Tên định danh, loại account và hệ thống tạo ra.
- Ứng dụng, service hoặc job sử dụng.
- Owner kỹ thuật và owner nghiệp vụ.
- Mục đích, tài nguyên và môi trường được truy cập.
- Quyền hiệu lực, role, group và trust relationship.
- Cách xác thực, nơi lưu credential và cơ chế xoay vòng.
- Tần suất sử dụng, thời điểm gần nhất và nguồn truy cập.
- Phụ thuộc, lịch chạy và tác động nếu vô hiệu hóa.
- Kế hoạch thay thế hoặc thu hồi khi ứng dụng ngừng hoạt động.

### Tiêu chí rà soát

- Service còn hoạt động và có owner chịu trách nhiệm không?
- Quyền có giới hạn theo đúng tài nguyên và tác vụ không?
- Có dùng credential tĩnh khi có thể chuyển sang managed identity hoặc federation không?
- Secret có được lưu trong vault và xoay vòng theo chính sách không?
- Có quyền tương tác hoặc đăng nhập trực tiếp không cần thiết không?
- Có thể tách quyền đọc/ghi/quản trị theo nhiệm vụ không?
- Có log và cảnh báo cho hành vi bất thường không?
- Account có được rà soát khi ứng dụng hoặc nhà cung cấp thay đổi không?

Không nên thu hồi service account chỉ vì không có người đăng nhập tương tác. Cần kiểm tra lịch sử tác vụ và dependency trước khi vô hiệu hóa để tránh làm gián đoạn dịch vụ. Nếu owner không xác định, cần chuyển cấp và xử lý như một rủi ro quản trị danh tính.

## 16. Rà soát quyền cloud và quyền quản trị SaaS

Môi trường cloud và SaaS có mô hình role, policy và kế thừa khác nhau. Một danh tính có thể có quyền qua nhiều tài khoản, subscription, project, folder hoặc tenant.

Khi rà soát cần xem xét:

- Quyền cấp ở cấp tổ chức, tenant, subscription, project, resource group và resource.
- Role được gán trực tiếp, qua group, policy hoặc federation.
- Quyền tạo và gán role, thay đổi trust, quản lý key hoặc tắt logging.
- Quyền truy cập dữ liệu, snapshot, backup, object storage và secret.
- Quyền trên control plane và data plane.
- Tài khoản quản trị của nhà cung cấp hoặc delegated administrator.
- Quyền quản trị ứng dụng, integration, OAuth grant và API token trong SaaS.
- Quyền trên CI/CD, source repository, package registry và deployment environment.

Tên role không đủ để kết luận mức quyền. Cần phân tích permission thực tế, wildcard, điều kiện policy, scope và khả năng kết hợp với role khác. Đối với cloud, cần xem cả đường leo thang đặc quyền (privilege escalation path), chẳng hạn quyền sửa policy có thể dẫn đến quyền quản trị rộng hơn.

## 17. Xử lý quyền dư thừa, tài khoản mồ côi và quyền không sử dụng

### Quyền dư thừa (excessive privilege)

Quyền vượt quá nhu cầu công việc cần được giảm về mức tối thiểu. Trước khi giảm, cần xác minh chức năng phụ thuộc và phối hợp với owner để tránh làm gián đoạn hoạt động. Quyết định nên xác định entitlement cần bỏ, phạm vi và thời điểm.

### Tài khoản mồ côi (orphaned account)

Account không còn liên kết với người hoặc owner hợp lệ. Cần xác minh nguồn gốc, quyền, hoạt động và phụ thuộc. Tài khoản có quyền cao và không owner cần được ưu tiên kiểm soát. Có thể tạm vô hiệu hóa theo quy trình nếu không có nhu cầu hợp lệ, sau khi đánh giá tác động.

### Tài khoản không hoạt động (dormant account)

Không có hoạt động trong thời gian xác định có thể cho thấy quyền không còn cần thiết, nhưng cũng có thể là tài khoản dự phòng hoặc tác vụ chạy theo lịch. Cần đối chiếu lịch sử, owner và mục đích trước khi thu hồi.

### Quyền không sử dụng

Log không cho thấy quyền được sử dụng trong kỳ có thể hỗ trợ quyết định giảm quyền, nhưng không tự chứng minh quyền vô dụng. Cần xác định thời gian quan sát đủ dài, log có đầy đủ và tác vụ hiếm có được tính đến không.

### Tài khoản dùng chung

Tài khoản dùng chung làm suy giảm khả năng quy trách nhiệm. Khi có thể, chuyển sang danh tính cá nhân và cấp quyền qua PAM hoặc cơ chế định danh riêng. Nếu cần giữ tài khoản dùng chung cho thiết bị hoặc tình huống kỹ thuật, phải có owner, vault, kiểm soát phiên, ghi log và cơ chế xoay vòng.

## 18. Hành động khắc phục và xác minh sau review

Rà soát chỉ có tác dụng khi quyết định được thực hiện và xác minh. Một chiến dịch có thể ghi nhận nhiều quyết định nhưng một phần ticket vẫn chưa hoàn tất.

### Các hành động thường gặp

- Thu hồi entitlement hoặc account không còn nhu cầu.
- Giảm quyền hoặc thay role rộng bằng role giới hạn.
- Chuyển standing privilege sang JIT/eligible access.
- Bổ sung MFA, vaulting, session recording hoặc giới hạn nguồn truy cập.
- Xác định owner mới cho service account hoặc vendor identity.
- Xoay vòng secret, key hoặc credential theo quy trình.
- Tách quyền xung đột và bổ sung phê duyệt độc lập.
- Vô hiệu hóa account mồ côi sau khi xác minh dependency.
- Điều tra hoạt động nếu có dấu hiệu lạm dụng hoặc truy cập bất thường.
- Cập nhật catalog, role model, quy trình onboarding/offboarding và trigger review.

### Xác minh hành động

Sau khi thay đổi, cần xác minh trên hệ thống nguồn:

1. Entitlement đã bị xóa hoặc giảm đúng như quyết định chưa?
2. Quyền kế thừa qua group, policy hoặc trust có còn hiệu lực không?
3. Token, key, session hoặc credential liên quan đã được thu hồi/xoay vòng khi cần chưa?
4. Có account khác hoặc đường truy cập thay thế giữ lại cùng quyền không?
5. Hệ thống có ghi nhận người thực hiện, thời gian và kết quả không?
6. Hoạt động nghiệp vụ có bị ảnh hưởng và có cần điều chỉnh an toàn không?

Không đóng ticket chỉ dựa trên trạng thái “Done” của người thực hiện. Cần có bằng chứng kỹ thuật hoặc xác nhận độc lập theo mức rủi ro.

## 19. Quản lý ngoại lệ và chấp nhận rủi ro

Có thể có trường hợp quyền đặc quyền cần được duy trì dù không đáp ứng hoàn toàn tiêu chí chuẩn, ví dụ hệ thống cũ không hỗ trợ JIT hoặc cần quyền khẩn cấp cho một vai trò hiếm. Ngoại lệ phải được quản lý chặt chẽ.

Hồ sơ ngoại lệ cần có:

- Account, identity, entitlement và tài sản liên quan.
- Lý do nghiệp vụ và vì sao không thể áp dụng kiểm soát chuẩn.
- Đánh giá likelihood, impact và residual risk.
- Phạm vi quyền, người dùng, môi trường và thời hạn.
- Kiểm soát bù trừ như giám sát, session recording hoặc phê duyệt kép.
- Owner và người phê duyệt đúng thẩm quyền.
- Ngày hết hạn, điều kiện xem xét lại và kế hoạch loại bỏ.
- Bằng chứng giám sát và lịch sử sử dụng.

Chấp nhận rủi ro không biến quyền dư thừa thành quyền phù hợp. Nó chỉ ghi nhận quyết định giữ rủi ro trong điều kiện và thời hạn nhất định. Không gia hạn tự động; khi hệ thống, nhiệm vụ hoặc mức rủi ro thay đổi, phải đánh giá lại.

## 20. Bằng chứng và hồ sơ review

Hồ sơ cần cho phép người khác hiểu quần thể nào đã được rà soát, ai đã quyết định, căn cứ nào được sử dụng và hành động có hoàn tất hay chưa.

| Nhóm hồ sơ | Trường thông tin gợi ý |
|---|---|
| Chiến dịch review | Mã, mục tiêu, phạm vi, kỳ, ngày bắt đầu/kết thúc và người điều phối |
| Quần thể | Nguồn, thời điểm trích xuất, số lượng identity/account/entitlement và bộ lọc |
| Danh tính | ID, loại identity, owner, trạng thái, đơn vị, nhà cung cấp hoặc workload |
| Quyền | Role, entitlement, scope, resource, permission hiệu lực và privilege path |
| Căn cứ | Mục đích, nhiệm vụ, phê duyệt ban đầu, hợp đồng và lịch sử sử dụng |
| Quyết định | Retain, reduce, revoke, transfer, investigate hoặc exception; lý do và reviewer |
| Phê duyệt | Approver, thẩm quyền, thời điểm và điều kiện |
| Hành động | Ticket, người thực hiện, deadline, trạng thái và kết quả |
| Xác minh | Bằng chứng hệ thống, người kiểm tra, ngày xác minh và kết luận |
| Ngoại lệ | Risk owner, approver, biện pháp bù trừ, expiry và ngày review lại |
| Kết quả chiến dịch | Tỷ lệ hoàn thành, ngoại lệ, dữ liệu thiếu, quá hạn và rủi ro còn lại |

Bằng chứng cần được bảo vệ khỏi sửa đổi trái phép, lưu theo thời hạn và phân quyền phù hợp. Khi xuất danh sách quyền, cần tránh đưa secret hoặc dữ liệu nhạy cảm không cần thiết vào file review. Nếu reviewer cần truy cập chi tiết, nên dùng hệ thống có kiểm soát và ghi nhận truy cập.

## 21. Chỉ số theo dõi privileged access review

Chỉ số nên phản ánh chất lượng quần thể, hiệu quả quyết định và mức độ hoàn tất hành động, không chỉ số lượng email nhắc reviewer.

| Chỉ số | Ý nghĩa | Lưu ý |
|---|---|---|
| Tỷ lệ tài khoản đặc quyền có owner | Mức độ rõ trách nhiệm | Tính trên quần thể đã xác minh đầy đủ |
| Tỷ lệ entitlement thuộc phạm vi đã được rà soát | Độ bao phủ review | Phân biệt reviewed với auto-approved |
| Tỷ lệ review hoàn tất đúng hạn | Kỷ luật thực hiện | Theo dõi riêng hệ thống trọng yếu |
| Số quyền dư thừa được phát hiện | Khả năng nhận diện overprivilege | Phân tích theo mức độ và nguồn gốc |
| Số tài khoản mồ côi/dormant | Chất lượng vòng đời danh tính | Theo dõi tuổi và mức đặc quyền |
| Số SoD conflict chưa xử lý | Mức xung đột nhiệm vụ | Phân loại theo tác động và ngoại lệ |
| Thời gian trung vị để thu hồi quyền | Tốc độ thực hiện quyết định | Đo từ quyết định đến xác minh trên hệ thống |
| Tỷ lệ hành động được xác minh | Chất lượng đóng review | Không chỉ dựa trên ticket hoàn tất |
| Số ngoại lệ quá hạn | Mức tồn đọng rủi ro được chấp nhận | Báo cáo owner và approver |
| Tỷ lệ service identity có owner và mục đích | Chất lượng quản trị non-human identity | Đối chiếu catalog với hệ thống thực tế |
| Tỷ lệ quyền standing được chuyển sang JIT khi phù hợp | Mức giảm đặc quyền thường trực | Cần xem mức độ khả thi và tác động vận hành |

Mỗi chỉ số cần định nghĩa, công thức, nguồn dữ liệu, owner, tần suất và ngưỡng chuyển cấp. Tỷ lệ review hoàn thành cao không có nghĩa quyền được quản lý tốt nếu reviewer phê duyệt hàng loạt mà không xem quyền thực tế.

## 22. Ví dụ thực hành: rà soát quyền quản trị cloud

Một doanh nghiệp có nhiều project cloud phục vụ hệ thống khách hàng và nội bộ. Nhóm IAM xuất danh sách user, group, service principal và role assignment từ nền tảng cloud. Review phát hiện một kỹ sư đã chuyển sang nhóm phân tích dữ liệu nhưng vẫn giữ quyền quản trị subscription; một service principal của dự án cũ còn quyền ghi trên nhiều storage account; và một nhóm hỗ trợ nhà cung cấp có quyền truy cập production.

### Xác minh quần thể và quyền hiệu lực

Nhóm đối chiếu danh sách cloud với HR, catalog ứng dụng và danh sách nhà cung cấp. Họ phân giải quyền qua group và role inheritance, xác định phạm vi resource mà từng role có thể tác động. Nhóm kiểm tra ngày cấp, owner, hoạt động gần nhất và phê duyệt.

### Quyết định review

- Kỹ sư chuyển nhóm: giảm quyền subscription admin xuống quyền đọc dữ liệu cần thiết, đồng thời xác minh không còn role kế thừa.
- Service principal dự án cũ: xác minh dependency với owner ứng dụng, thay bằng identity giới hạn nếu còn cần, sau đó thu hồi quyền ghi không cần thiết.
- Nhóm nhà cung cấp: xác nhận hợp đồng và yêu cầu hỗ trợ, chuyển sang JIT có thời hạn, yêu cầu phê duyệt cho từng phiên và ghi session.

### Xác minh và báo cáo

IAM/PAM thực hiện thay đổi. Người rà soát kiểm tra role assignment sau thay đổi, xác nhận quyền kế thừa đã được loại bỏ và bằng chứng ticket được liên kết với chiến dịch. Các ngoại lệ còn lại được ghi owner, approver và expiry. Báo cáo nêu số quyền giảm/thu hồi, trường hợp cần điều tra và giới hạn dữ liệu nếu có.

## 23. Ví dụ thực hành: rà soát tài khoản dịch vụ và break-glass

Một nền tảng thanh toán sử dụng nhiều service account để đối soát, sao lưu và gửi thông báo. Hệ thống cũng có hai break-glass account để khôi phục quyền quản trị khi SSO gặp sự cố.

Review phát hiện một service account có quyền quản trị database dù chỉ cần đọc một số bảng; một tài khoản khác không còn owner sau khi nhóm phát triển giải thể; và break-glass account chưa được sử dụng trong thời gian dài nhưng không có bằng chứng kiểm tra khả năng truy cập gần đây.

Nhóm xác minh lịch chạy và dependency trước khi giảm quyền. Service account đầu tiên được thay bằng quyền đọc giới hạn theo schema; account không owner được truy tìm owner mới, xác nhận ứng dụng đã ngừng và thu hồi sau khi kiểm tra dependency. Với break-glass, nhóm xác nhận mục đích, bảo vệ credential, thử quy trình theo kế hoạch kiểm soát, kiểm tra cảnh báo và lưu kết quả. Nếu tài khoản được dùng trong thử nghiệm, credential được xử lý theo chính sách sau sử dụng.

Kết quả review cần phân biệt quyền đã được giảm, tài khoản đã được thu hồi và break-glass đã được kiểm tra sẵn sàng. Không nên chỉ báo cáo một con số “tài khoản đã review” cho cả ba kết quả khác nhau.

## 24. Những sai lầm thường gặp

- **Chỉ rà soát tài khoản có tên admin:** bỏ sót role, group, policy, quyền cloud, API token và workload identity.
- **Chỉ xem quyền trực tiếp:** bỏ qua quyền kế thừa, nhóm lồng nhau và trust relationship.
- **Coi không sử dụng là không cần:** bỏ qua tác vụ hiếm, tài khoản dự phòng và log không đầy đủ.
- **Để người giữ quyền tự xác nhận:** làm suy yếu tính độc lập và trách nhiệm review.
- **Gửi danh sách role mà không giải thích quyền:** reviewer không hiểu hành động thực tế có thể thực hiện.
- **Tự động phê duyệt khi reviewer im lặng:** tạo ra phê duyệt không có căn cứ.
- **Đánh dấu hoàn tất khi ticket đóng:** không xác minh quyền thực tế đã bị thu hồi hoặc giảm.
- **Không quản lý service account:** bỏ sót danh tính phi con người có quyền lâu dài.
- **Bỏ qua tài khoản nhà cung cấp:** quyền có thể tồn tại sau khi hợp đồng hoặc nhu cầu kết thúc.
- **Không kiểm tra SoD:** bỏ qua tổ hợp quyền có thể cho phép một người tự thực hiện và phê duyệt hành động nhạy cảm.
- **Để ngoại lệ không có hạn:** làm quyền tạm thời trở thành thường trực.
- **Không kiểm tra quần thể:** kết luận review đầy đủ dù thiếu hệ thống hoặc nguồn dữ liệu.
- **Không đánh giá tác động khi thu hồi:** có thể làm gián đoạn dịch vụ hoặc tác vụ quan trọng.

## 25. Cách triển khai và duy trì chương trình review

Để xây dựng chương trình privileged access review bền vững, tổ chức có thể thực hiện theo trình tự:

1. **Xác định chính sách:** định nghĩa quyền đặc quyền, loại danh tính, tier, tiêu chí và tần suất.
2. **Lập danh mục:** kết nối identity, account, role, entitlement, resource, owner và hệ thống nguồn.
3. **Xác minh quần thể:** đối chiếu các nguồn, phân giải quyền kế thừa và ghi nhận phạm vi loại trừ.
4. **Phân tầng rủi ro:** ưu tiên quyền có khả năng ảnh hưởng rộng, dữ liệu nhạy cảm hoặc hệ thống trọng yếu.
5. **Thiết kế workflow:** chỉ định reviewer, approver, deadline, nhắc việc và chuyển cấp.
6. **Chuẩn hóa quyết định:** dùng các lựa chọn retain, reduce, revoke, transfer, investigate và exception.
7. **Tích hợp IAM/PAM:** tự động thu thập quyền, tạo ticket, thực hiện JIT và xác minh thay đổi khi phù hợp.
8. **Quản lý ngoại lệ:** yêu cầu owner, căn cứ, kiểm soát bù trừ, approver và expiry.
9. **Theo dõi KPI/KRI:** đo độ bao phủ, quyền dư thừa, thời gian thu hồi, SoD conflict và ngoại lệ quá hạn.
10. **Cải tiến liên tục:** dùng phát hiện kiểm toán, sự cố và thay đổi kiến trúc để điều chỉnh scope, tần suất và tiêu chí.

### Danh sách tự kiểm tra

- [ ] Định nghĩa privileged access bao gồm cả quyền kế thừa và danh tính phi con người.
- [ ] Có danh mục account, identity, role và entitlement theo hệ thống.
- [ ] Quần thể review được đối chiếu với HR, vendor và asset inventory.
- [ ] Mỗi account/service identity có owner và mục đích rõ ràng.
- [ ] Reviewer không tự phê duyệt quyền của chính mình.
- [ ] Tiêu chí review bao gồm least privilege, SoD, scope, MFA và logging.
- [ ] Tần suất được phân tầng theo rủi ro và có trigger theo sự kiện.
- [ ] Reviewer có đủ thông tin để hiểu quyền thực tế.
- [ ] Quyết định được ghi nhận và hành động có deadline.
- [ ] Thu hồi/giảm quyền được xác minh trên hệ thống nguồn.
- [ ] Break-glass, service account và vendor identity được xử lý riêng phù hợp.
- [ ] Ngoại lệ có owner, approver, biện pháp bù trừ và ngày hết hạn.
- [ ] Bằng chứng có thể truy vết và được bảo vệ.
- [ ] Chỉ số phản ánh chất lượng review và hành động thực tế.

Privileged access review giúp tổ chức duy trì quyền quản trị đúng nhu cầu, đúng phạm vi và có trách nhiệm giải trình. Khi quần thể được xác minh đầy đủ, reviewer hiểu quyền hiệu lực, quyết định được thực hiện và thu hồi được kiểm chứng, tổ chức có thể giảm quyền dư thừa, hạn chế đường leo thang đặc quyền và cải thiện khả năng kiểm soát các tài sản trọng yếu. Hoạt động này cần được duy trì theo chu kỳ và theo sự kiện, kết hợp với IAM, PAM, giám sát liên tục và quản trị rủi ro để quyền đặc quyền luôn phù hợp với nhu cầu thực tế.
