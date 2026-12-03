# Thiết kế control framework

Một tổ chức có thể sở hữu nhiều chính sách, quy trình, công cụ bảo mật và báo cáo kiểm toán nhưng vẫn không biết liệu các biện pháp đó có bao phủ đầy đủ rủi ro trọng yếu hay không. Cùng một rủi ro có thể được nhiều nhóm kiểm soát theo cách khác nhau; một số kiểm soát không có người chịu trách nhiệm; bằng chứng không được lưu; hoặc hoạt động kiểm tra chỉ xác nhận tài liệu tồn tại mà không chứng minh kiểm soát vận hành hiệu quả. Khi thiếu cấu trúc chung, lãnh đạo khó nhìn thấy khoảng trống, trùng lặp và mức rủi ro còn lại.

**Control framework (khung kiểm soát)** là cấu trúc có tổ chức để xác định mục tiêu kiểm soát, nguyên tắc, nhóm kiểm soát, trách nhiệm, cách triển khai, bằng chứng, phương pháp đánh giá và cơ chế giám sát. Trong quản trị rủi ro an toàn thông tin, control framework liên kết mục tiêu kinh doanh, tài sản, rủi ro, chính sách và hoạt động kiểm soát thành một hệ thống có thể quản trị, kiểm tra và cải tiến.

Thiết kế control framework không đơn thuần là chọn một danh sách biện pháp bảo mật. Tổ chức cần hiểu mục tiêu và rủi ro, xác định phạm vi, chọn cấu trúc phù hợp, mô tả kiểm soát đủ rõ để vận hành và kiểm thử, phân công owner, xác định bằng chứng, đánh giá hiệu quả và quản lý ngoại lệ. Khung kiểm soát phải phản ánh quy mô, mô hình hoạt động, nghĩa vụ, khẩu vị rủi ro và năng lực thực tế của tổ chức.

## 1. Control framework là gì?

Control framework là cách tổ chức sắp xếp và quản lý các kiểm soát nhằm đạt mục tiêu quản trị. Mỗi kiểm soát cần có mối liên hệ với một mục tiêu, rủi ro hoặc nghĩa vụ cụ thể; có chủ sở hữu; có hoạt động thực hiện; có bằng chứng; và có phương pháp đánh giá.

Một control framework thường bao gồm:

- **Control principles:** nguyên tắc thiết kế và vận hành kiểm soát.
- **Control objectives:** kết quả cần đạt, ví dụ chỉ người được ủy quyền mới truy cập dữ liệu nhạy cảm.
- **Control domains:** các lĩnh vực như governance, IAM, data protection, operations, supplier và incident response.
- **Control activities:** hành động cụ thể để đạt mục tiêu.
- **Control ownership:** người chịu trách nhiệm thiết kế, vận hành, giám sát và chấp nhận rủi ro.
- **Control evidence:** hồ sơ chứng minh kiểm soát được thiết kế và thực hiện.
- **Control assessment:** phương pháp đánh giá thiết kế và hiệu quả vận hành.
- **Monitoring and reporting:** chỉ số, phát hiện, ngoại lệ và cơ chế chuyển cấp.
- **Improvement:** quy trình khắc phục, cập nhật và nâng cao mức trưởng thành.

### Ví dụ

Mục tiêu: chỉ người có nhu cầu nghiệp vụ và thẩm quyền phù hợp mới được truy cập dữ liệu khách hàng.

Kiểm soát có thể gồm:

1. Chủ sở hữu dữ liệu phê duyệt quyền truy cập theo vai trò và mục đích.
2. Hệ thống IAM cấp quyền theo workflow đã được phê duyệt.
3. Quyền đặc quyền yêu cầu MFA và cơ chế PAM/JIT.
4. Quyền được rà soát theo chu kỳ và khi nhân viên chuyển vai trò.
5. Log truy cập và thay đổi quyền được lưu, giám sát.
6. Quyền không còn cần thiết được thu hồi và xác minh.

Các hoạt động này cùng phục vụ một mục tiêu kiểm soát, nhưng có thể có owner và bằng chứng khác nhau. Framework giúp nhìn được quan hệ đó.

## 2. Phân biệt framework, control catalog, policy và procedure

Các tài liệu này bổ trợ nhau nhưng có vai trò khác nhau.

| Thành phần | Trả lời câu hỏi | Ví dụ |
|---|---|---|
| Control framework | Tổ chức quản lý toàn bộ hệ thống kiểm soát như thế nào? | Cấu trúc domain, mục tiêu, owner, đánh giá và báo cáo |
| Control objectives | Kết quả kiểm soát cần đạt là gì? | Quyền truy cập phù hợp với nhiệm vụ và được rà soát |
| Control catalog | Những kiểm soát cụ thể nào cần có? | MFA, access review, logging, backup test |
| Policy | Tổ chức yêu cầu và cấm điều gì? | Chính sách quản lý truy cập |
| Standard | Mức kỹ thuật hoặc tiêu chí tối thiểu là gì? | Cấu hình MFA, mã hóa, thời hạn lưu log |
| Procedure | Ai thực hiện các bước nào và khi nào? | Quy trình cấp và thu hồi quyền |
| Evidence | Điều gì chứng minh kiểm soát đã hoạt động? | Phê duyệt, log, kết quả rà soát, ticket |
| Assessment | Kiểm soát có được thiết kế và vận hành hiệu quả không? | Kiểm tra mẫu hồ sơ và cấu hình thực tế |

Một policy có thể quy định “mọi tài khoản quản trị phải dùng MFA”, nhưng framework còn cần xác định mục tiêu, phạm vi tài khoản, owner, nguồn dữ liệu, cách phát hiện tài khoản chưa bật MFA, xử lý ngoại lệ và cách kiểm thử.

## 3. Mục tiêu của việc thiết kế control framework

Framework cần hỗ trợ cả vận hành và quản trị.

- Bảo đảm kiểm soát tập trung vào rủi ro và mục tiêu trọng yếu.
- Làm rõ trách nhiệm giữa lãnh đạo, chủ sở hữu rủi ro và đội vận hành.
- Chuẩn hóa cách mô tả, phân loại và đánh giá kiểm soát.
- Nhận diện khoảng trống, kiểm soát trùng lặp và phụ thuộc.
- Liên kết chính sách với quy trình và cấu hình thực tế.
- Tạo bằng chứng nhất quán cho quản trị, kiểm toán và tuân thủ.
- Theo dõi hiệu quả thiết kế và vận hành.
- Hỗ trợ đánh giá rủi ro còn lại và quyết định chấp nhận.
- Ưu tiên nguồn lực dựa trên mức độ rủi ro và khoảng cách kiểm soát.
- Duy trì khả năng thích ứng khi tổ chức, công nghệ hoặc nghĩa vụ thay đổi.

Một framework tốt không nhất thiết có nhiều kiểm soát. Nó cần có đủ kiểm soát phù hợp, được triển khai nhất quán và có thể chứng minh hiệu quả.

## 4. Nguyên tắc thiết kế

### Risk-based

Thiết kế kiểm soát dựa trên rủi ro, mức trọng yếu tài sản, khả năng xảy ra, tác động và khẩu vị rủi ro. Không áp dụng cùng một mức kiểm soát cho mọi tài sản nếu mức phơi lộ và tác động khác nhau.

### Business-aligned

Mục tiêu kiểm soát cần hỗ trợ mục tiêu kinh doanh, nghĩa vụ và khả năng duy trì dịch vụ. Kiểm soát không nên tạo gánh nặng không cần thiết hoặc cản trở quy trình mà không có căn cứ rủi ro.

### Clear ownership

Mỗi kiểm soát cần owner rõ ràng, có thẩm quyền, nguồn lực và khả năng cung cấp bằng chứng. Không dùng tên một phòng ban chung chung nếu không xác định người chịu trách nhiệm.

### Testable and measurable

Mô tả kiểm soát phải đủ cụ thể để người khác có thể xác định nó đã được thực hiện đúng hay chưa. Tránh câu như “bảo đảm hệ thống an toàn” mà không có tiêu chí kiểm tra.

### Proportionate

Mức độ kiểm soát tương xứng với rủi ro. Quyền quản trị hệ thống trọng yếu cần kiểm soát chặt hơn quyền đọc tài liệu nội bộ thông thường.

### Integrated

Liên kết kiểm soát an toàn thông tin với quản trị rủi ro doanh nghiệp, vận hành, nhân sự, mua sắm, phát triển sản phẩm, liên tục kinh doanh và tuân thủ.

### Evidence-driven

Mọi kết luận về hiệu quả cần có bằng chứng phù hợp, có nguồn, thời điểm, phạm vi và người chịu trách nhiệm.

### Adaptable

Framework cần được cập nhật khi thay đổi công nghệ, dịch vụ, rủi ro, nghĩa vụ hoặc cơ cấu tổ chức.

## 5. Xác định phạm vi framework

Trước khi chọn domain và control, cần xác định ranh giới áp dụng.

### Phạm vi tổ chức

- Pháp nhân, đơn vị và địa điểm.
- Nhân viên, nhà thầu, đối tác và bên thứ ba.
- Sản phẩm, dịch vụ và quy trình nghiệp vụ.
- Công ty con hoặc đơn vị được quản lý chung.

### Phạm vi tài sản

- Thông tin và dữ liệu.
- Ứng dụng và hệ thống.
- Hạ tầng, cloud và nền tảng.
- Danh tính, tài khoản và thiết bị.
- Quy trình và tri thức.
- Nhà cung cấp và dịch vụ thuê ngoài.

### Phạm vi công nghệ

- On-premises, cloud, hybrid và SaaS.
- Endpoint, server, network và container.
- Cơ sở dữ liệu, lưu trữ và API.
- CI/CD, source code và artifact.
- IAM, PAM, logging, monitoring và backup.

### Phạm vi nghĩa vụ

Xác định luật, quy định, hợp đồng, cam kết khách hàng, yêu cầu ngành và chính sách nội bộ có liên quan. Không giả định một chứng nhận hoặc bộ tiêu chuẩn duy nhất bao phủ toàn bộ nghĩa vụ.

### Ghi nhận ranh giới và loại trừ

Phạm vi cần nêu rõ nội dung được bao phủ, loại trừ, lý do, owner và rủi ro phát sinh. Một hệ thống bị loại khỏi framework không đồng nghĩa với việc rủi ro của nó biến mất.

## 6. Thu thập đầu vào và hiểu bối cảnh

Thiết kế framework cần bắt đầu từ thông tin có thể xác minh.

| Đầu vào | Mục đích sử dụng |
|---|---|
| Chiến lược và mục tiêu kinh doanh | Xác định kết quả cần bảo vệ |
| Risk appetite và risk tolerance | Xác định mức rủi ro được chấp nhận |
| Risk register | Xác định rủi ro hiện hữu và owner |
| Asset inventory | Xác định tài sản, mức trọng yếu và phụ thuộc |
| Data classification | Xác định yêu cầu bảo vệ thông tin |
| BIA và continuity plan | Xác định dịch vụ trọng yếu và yêu cầu phục hồi |
| Chính sách và quy trình hiện có | Tìm kiểm soát đã tồn tại |
| Kiểm toán và đánh giá trước đây | Xác định khoảng trống và phát hiện lặp lại |
| Incident và near miss | Hiểu rủi ro thực tế và điểm yếu |
| Supplier inventory và hợp đồng | Xác định phụ thuộc và nghĩa vụ bên thứ ba |
| Kiến trúc và change records | Hiểu luồng dữ liệu, hệ thống và thay đổi |
| KRI/KPI | Hiểu xu hướng và hiệu quả kiểm soát |

### Phỏng vấn các bên liên quan

Trao đổi với lãnh đạo, risk owner, control owner, IT, an toàn thông tin, nghiệp vụ, nhân sự, pháp chế, mua sắm và kiểm toán nội bộ. Mục tiêu là xác định cách kiểm soát đang vận hành, không chỉ cách tài liệu mô tả.

### Kiểm chứng thông tin

Đối chiếu lời mô tả với quy trình, cấu hình, log, ticket và mẫu hồ sơ. Nếu thông tin chưa đủ, ghi rõ giả định và khoảng trống thay vì tự suy đoán.

## 7. Chọn framework tham chiếu

Tổ chức có thể sử dụng một hoặc nhiều framework làm nguồn tham khảo. Việc lựa chọn cần dựa trên mục tiêu, nghĩa vụ, ngành, quy mô và năng lực.

| Framework/tham chiếu | Trọng tâm chính | Cách có thể sử dụng |
|---|---|---|
| ISO/IEC 27001 | Hệ thống quản lý an toàn thông tin (ISMS), quản trị theo rủi ro và cải tiến | Xây dựng hệ thống quản lý, phạm vi, đánh giá rủi ro và lựa chọn kiểm soát |
| ISO/IEC 27002 | Hướng dẫn kiểm soát an toàn thông tin | Tham khảo thiết kế và thực hành kiểm soát |
| NIST Cybersecurity Framework (CSF) 2.0 | Kết quả an ninh mạng theo Govern, Identify, Protect, Detect, Respond, Recover | Tổ chức mục tiêu và đánh giá posture |
| NIST SP 800-53 | Danh mục kiểm soát cho hệ thống và tổ chức | Xây control catalog chi tiết, tailoring theo bối cảnh |
| COBIT 2019 | Quản trị và quản lý thông tin, công nghệ doanh nghiệp | Liên kết mục tiêu doanh nghiệp, mục tiêu IT và trách nhiệm |
| COSO Internal Control | Kiểm soát nội bộ phục vụ hoạt động, báo cáo và tuân thủ | Kết nối kiểm soát an toàn thông tin với kiểm soát nội bộ |
| CIS Controls | Các biện pháp ưu tiên giảm rủi ro an ninh mạng | Xác định thực hành kỹ thuật ưu tiên và mức triển khai |

### Chọn theo mục đích

- Nếu cần ISMS có phạm vi và cải tiến liên tục, có thể tham khảo ISO/IEC 27001.
- Nếu cần cấu trúc kết quả an ninh mạng để trao đổi với lãnh đạo, có thể tham khảo NIST CSF.
- Nếu cần danh mục kiểm soát chi tiết để thiết kế và kiểm thử, có thể tham khảo NIST SP 800-53 hoặc ISO/IEC 27002.
- Nếu cần liên kết quản trị IT với mục tiêu doanh nghiệp, có thể tham khảo COBIT.
- Nếu cần kết nối với kiểm soát nội bộ và báo cáo doanh nghiệp, có thể tham khảo COSO.
- Nếu cần ưu tiên biện pháp kỹ thuật thực tế, có thể tham khảo CIS Controls.

### Không sao chép nguyên trạng

Framework tham chiếu không tự động phù hợp với mọi tổ chức. Cần tailoring: chọn phần liên quan, điều chỉnh theo rủi ro, xác định mức áp dụng, lý do loại trừ và yêu cầu bổ sung. Dùng framework không đồng nghĩa đã tuân thủ, đạt chứng nhận hoặc bảo đảm không có rủi ro.

## 8. Thiết kế taxonomy control domains

Taxonomy giúp nhóm kiểm soát theo chủ đề và phân công owner. Một cấu trúc tham khảo:

1. Governance, strategy và oversight.
2. Risk management và risk assessment.
3. Policy, standards và compliance.
4. Asset và data governance.
5. Identity and access management.
6. Human resources và security culture.
7. Supplier và third-party security.
8. Secure architecture và engineering.
9. Cloud/platform và network security.
10. Vulnerability, configuration và change management.
11. Security operations, logging và monitoring.
12. Incident response và investigation.
13. Business continuity và disaster recovery.
14. Privacy và data protection.
15. Physical/environmental security.
16. Assurance, audit và continual improvement.

### Nguyên tắc nhóm

- Mỗi domain có mục tiêu và phạm vi rõ.
- Tránh domain chồng lấn không có quy tắc mapping.
- Có thể phân cấp domain, control objective và control activity.
- Cho phép liên kết một kiểm soát với nhiều rủi ro hoặc nghĩa vụ.
- Không để taxonomy quá phức tạp đến mức khó duy trì.

### Domain không phải cơ cấu phòng ban

Domain mô tả lĩnh vực kiểm soát, không nhất thiết tương ứng một phòng ban. Một domain có thể có nhiều owner; một owner có thể chịu trách nhiệm ở nhiều domain.

## 9. Xác định control objectives

Control objective mô tả kết quả cần đạt. Nó là cầu nối giữa rủi ro và hoạt động kiểm soát.

### Công thức mô tả

Một mục tiêu có thể được diễn đạt theo cấu trúc:

“Đối với [tài sản/quy trình/phạm vi], bảo đảm [kết quả kiểm soát] để giảm [rủi ro/tác động] trong điều kiện [yêu cầu hoặc giới hạn].”

### Ví dụ

“Đối với dữ liệu khách hàng được lưu trên nền tảng cloud, bảo đảm chỉ danh tính được ủy quyền mới có thể truy cập và chia sẻ dữ liệu theo mục đích được phê duyệt, nhằm giảm nguy cơ truy cập và tiết lộ trái phép.”

### Tiêu chí của mục tiêu tốt

- Gắn với rủi ro hoặc nghĩa vụ.
- Có phạm vi đối tượng.
- Mô tả kết quả, không chỉ nêu công cụ.
- Có thể chuyển thành kiểm soát cụ thể.
- Có thể đánh giá bằng bằng chứng.
- Không trộn nhiều mục tiêu không liên quan.

### Phân cấp mục tiêu

Một domain có thể có nhiều control objectives. Mỗi objective có thể được thực hiện bởi một hoặc nhiều control activities. Cần giữ quan hệ này để đánh giá thiếu hụt ở cấp phù hợp.

## 10. Liên kết risk-to-control

Framework cần thể hiện rủi ro nào được kiểm soát bởi hoạt động nào và còn khoảng trống gì.

### Mô tả rủi ro

Nên dùng cấu trúc nguyên nhân – sự kiện – hậu quả:

“Do [nguyên nhân/điều kiện], [sự kiện rủi ro] có thể xảy ra, dẫn đến [hậu quả đối với mục tiêu/tài sản/bên liên quan].”

### Risk-control mapping

| Risk ID | Rủi ro | Control objective | Control ID | Vai trò kiểm soát |
|---|---|---|---|---|
| R-01 | Tài khoản bị chiếm do thông tin xác thực yếu | Chỉ danh tính hợp lệ được truy cập | IAM-01 | Preventive |
| R-02 | Dữ liệu khách hàng bị chia sẻ công khai | Dữ liệu được bảo vệ theo phân loại | DATA-02 | Preventive/Detective |
| R-03 | Thay đổi production gây gián đoạn | Thay đổi được đánh giá, phê duyệt và kiểm thử | CHG-01 | Preventive |
| R-04 | Không phát hiện kịp thời hành vi bất thường | Sự kiện trọng yếu được ghi nhận và giám sát | MON-01 | Detective |
| R-05 | Không khôi phục dịch vụ trong giới hạn | Dịch vụ trọng yếu có phương án phục hồi đã kiểm thử | BCM-01 | Corrective/Recovery |

### Nhiều kiểm soát cho một rủi ro

Một rủi ro có thể cần nhiều lớp kiểm soát. Ví dụ, rủi ro lộ dữ liệu có thể được giảm bằng phân loại, IAM, mã hóa, DLP, logging, đào tạo và ứng phó sự cố. Cần hiểu mỗi kiểm soát đóng góp vào phần nào của mục tiêu.

### Một kiểm soát cho nhiều rủi ro

MFA có thể giảm nhiều rủi ro liên quan tài khoản, nhưng không giải quyết việc người dùng có quyền quá rộng hoặc chia sẻ dữ liệu sai mục đích. Mapping cần nêu giới hạn để tránh tuyên bố một kiểm soát xử lý mọi rủi ro.

## 11. Thiết kế control activity

Control activity mô tả hành động thực tế được thực hiện để đạt mục tiêu.

Một mô tả kiểm soát nên trả lời:

- Ai thực hiện?
- Thực hiện việc gì?
- Trên đối tượng hoặc phạm vi nào?
- Thực hiện khi nào hoặc với tần suất nào?
- Theo tiêu chí hay nguồn dữ liệu nào?
- Ai review hoặc phê duyệt?
- Kết quả được ghi nhận ở đâu?
- Khi phát hiện sai lệch thì xử lý thế nào?
- Bằng chứng nào được lưu?

### Ví dụ mô tả chưa đủ

“Quản lý truy cập hệ thống.”

### Ví dụ mô tả tốt hơn

“Chủ sở hữu ứng dụng rà soát danh sách tài khoản và quyền hiệu lực của hệ thống trọng yếu mỗi quý, đối chiếu với vai trò và trạng thái nhân sự, xác nhận quyền còn cần thiết, giao IAM thu hồi quyền không phù hợp và lưu quyết định cùng bằng chứng hoàn tất trong ticket được quản lý.”

Mô tả thứ hai xác định được owner, hành động, phạm vi, tần suất, tiêu chí, xử lý sai lệch và bằng chứng.

## 12. Phân loại kiểm soát

Phân loại giúp đánh giá độ bao phủ và cân bằng giữa các biện pháp.

### Theo chức năng

- **Preventive:** ngăn sự kiện không mong muốn trước khi xảy ra.
- **Detective:** phát hiện sự kiện hoặc sai lệch đã xảy ra.
- **Corrective:** khắc phục và đưa trạng thái về mức phù hợp.
- **Recovery:** khôi phục hoạt động, dữ liệu hoặc dịch vụ.
- **Deterrent:** làm giảm động cơ hoặc cơ hội vi phạm.
- **Compensating:** giảm rủi ro khi kiểm soát chính chưa thể áp dụng.

### Theo cách thực hiện

- Manual control: con người thực hiện.
- Automated control: hệ thống thực hiện tự động.
- IT-dependent manual control: con người thực hiện nhưng dựa trên dữ liệu hoặc hệ thống IT.

### Theo phạm vi

- Entity-level control: áp dụng ở cấp tổ chức.
- Process-level control: áp dụng trong quy trình.
- Application control: áp dụng trong ứng dụng.
- General IT control: kiểm soát nền tảng và vận hành IT.

### Theo thời điểm

- Trước hoạt động.
- Trong hoạt động.
- Sau hoạt động.

### Cân bằng

Chỉ có preventive control có thể không đủ nếu không phát hiện được khi kiểm soát bị vượt qua. Chỉ có detective control có thể phát hiện quá muộn. Framework nên kết hợp các loại phù hợp với kịch bản và tác động.

## 13. Đánh giá thiết kế và hiệu quả vận hành

Hai câu hỏi cần được phân biệt:

- **Design effectiveness:** nếu được thực hiện như mô tả, kiểm soát có đủ khả năng giảm rủi ro đến mức mong muốn không?
- **Operating effectiveness:** kiểm soát có thực sự được thực hiện nhất quán, đúng người, đúng thời điểm và có bằng chứng trong kỳ đánh giá không?

### Ví dụ

Chính sách yêu cầu rà soát quyền mỗi quý là một thiết kế. Nếu không có owner, danh sách quyền không đầy đủ hoặc không có cơ chế thu hồi, thiết kế có thể chưa hiệu quả. Nếu thiết kế tốt nhưng hai quý không thực hiện, hiệu quả vận hành không đạt.

### Các chiều đánh giá

- Mức phù hợp với rủi ro.
- Tính đầy đủ của phạm vi.
- Tính rõ ràng của trách nhiệm.
- Tần suất và tính kịp thời.
- Mức độ tự động hóa và khả năng chống can thiệp.
- Chất lượng bằng chứng.
- Khả năng phát hiện và xử lý sai lệch.
- Tính nhất quán qua thời gian.

### Không kết luận chỉ từ tài liệu

Policy và procedure có thể chứng minh thiết kế dự kiến nhưng chưa chứng minh hoạt động thực tế. Cần quan sát cấu hình, log, hồ sơ, mẫu giao dịch hoặc kết quả kiểm thử.

## 14. Xác định control owner và trách nhiệm

Mỗi kiểm soát cần người chịu trách nhiệm đủ thẩm quyền và nguồn lực.

### Các vai trò

- **Control owner:** chịu trách nhiệm tổng thể về thiết kế và hiệu quả kiểm soát.
- **Control operator:** thực hiện hoạt động kiểm soát.
- **Reviewer/approver:** xem xét hoặc phê duyệt kết quả.
- **Risk owner:** chịu trách nhiệm về rủi ro và quyết định xử lý trong thẩm quyền.
- **Evidence owner:** bảo đảm bằng chứng được tạo và lưu.
- **Control tester:** đánh giá độc lập hoặc theo chức năng assurance.

Một người có thể đảm nhiệm nhiều vai trò ở kiểm soát rủi ro thấp, nhưng với kiểm soát nhạy cảm cần xem xét phân tách nhiệm vụ và tính độc lập.

### RACI

RACI giúp xác định Responsible, Accountable, Consulted và Informed. Mỗi hoạt động cần có người Accountable rõ ràng; tránh nhiều đơn vị cùng nghĩ rằng đơn vị khác chịu trách nhiệm.

### Ví dụ

| Hoạt động | Control owner | Operator | Reviewer | Risk owner |
|---|---|---|---|---|
| Rà soát quyền | Chủ sở hữu ứng dụng | IAM analyst | Quản lý/chủ sở hữu dữ liệu | Chủ sở hữu rủi ro truy cập |
| Quản lý lỗ hổng | IT security manager | Vulnerability team | Service owner | Chủ sở hữu dịch vụ |
| Kiểm thử restore | IT operations owner | Backup team | Business/service owner | Chủ sở hữu continuity |

## 15. Thiết kế bằng chứng kiểm soát

Bằng chứng cho thấy kiểm soát đã được thực hiện và kết quả có thể kiểm chứng.

### Bằng chứng cần trả lời

- Hoạt động nào đã diễn ra?
- Ai thực hiện và ai review?
- Thời điểm và kỳ nào?
- Phạm vi đối tượng nào được bao phủ?
- Tiêu chí nào được áp dụng?
- Kết quả và ngoại lệ là gì?
- Sai lệch được giao xử lý ra sao?
- Có xác minh sau khắc phục không?

### Các dạng bằng chứng

- Phê duyệt và biên bản.
- Ticket và workflow record.
- Log hệ thống và audit trail.
- Cấu hình và báo cáo công cụ.
- Danh sách đối chiếu và kết quả rà soát.
- Kết quả kiểm thử hoặc diễn tập.
- Hợp đồng và báo cáo nhà cung cấp.
- Biên bản đào tạo và đánh giá năng lực.
- Báo cáo kiểm toán và hành động khắc phục.

### Chất lượng bằng chứng

Bằng chứng cần liên quan, đầy đủ, chính xác, có nguồn, có thời điểm, có thể truy xuất và được bảo vệ. Ảnh chụp màn hình có thể hỗ trợ nhưng không nên là bằng chứng duy nhất nếu không thể xác minh nguồn và phạm vi.

### Evidence retention

Thời hạn lưu giữ dựa trên chính sách, nghĩa vụ, mục đích kiểm toán và nhu cầu điều tra. Không lưu vô thời hạn nếu không có căn cứ; đồng thời không xóa quá sớm khiến tổ chức mất khả năng chứng minh.

## 16. Risk and Control Matrix (RCM)

RCM liên kết rủi ro với mục tiêu kiểm soát, hoạt động, owner và bằng chứng. Đây là công cụ trung tâm khi thiết kế và đánh giá framework.

### Trường dữ liệu gợi ý

| Trường | Ý nghĩa |
|---|---|
| Risk ID | Mã rủi ro |
| Risk statement | Nguyên nhân, sự kiện và hậu quả |
| Risk owner | Người chịu trách nhiệm rủi ro |
| Inherent rating | Mức rủi ro vốn có |
| Control objective | Mục tiêu kiểm soát |
| Control ID | Mã kiểm soát |
| Control description | Mô tả hoạt động |
| Control type | Preventive/detective/corrective... |
| Nature | Manual/automated/IT-dependent |
| Frequency | Tần suất |
| Scope | Tài sản, hệ thống, quy trình |
| Control owner/operator | Trách nhiệm |
| Evidence | Bằng chứng |
| Test procedure | Cách kiểm tra |
| Result | Kết quả đánh giá |
| Residual risk | Rủi ro còn lại |
| Action/exception | Hành động hoặc ngoại lệ |

### Ví dụ RCM

| Risk ID | Rủi ro | Control ID | Hoạt động | Bằng chứng | Owner |
|---|---|---|---|---|---|
| R-01 | Truy cập trái phép do tài khoản bị chiếm | IAM-01 | Bắt buộc MFA cho tài khoản nhạy cảm | Báo cáo cấu hình và danh sách ngoại lệ | IAM owner |
| R-02 | Quyền dư thừa sau khi chuyển vai trò | IAM-02 | Rà soát quyền theo sự kiện mover và định kỳ | Ticket mover, access review, log thu hồi | Application owner |
| R-03 | Dữ liệu bị chia sẻ công khai | DATA-01 | Chặn public storage và phát hiện cấu hình sai | Policy result, CSPM finding, remediation ticket | Cloud security owner |
| R-04 | Lỗ hổng bị khai thác do chậm vá | VULN-01 | Ưu tiên và theo dõi vá theo mức độ/exposure | Scan report, ticket, rescan result | IT operations owner |
| R-05 | Không phục hồi dịch vụ đúng mục tiêu | BCM-01 | Kiểm thử restore/DR theo kế hoạch | Kết quả test, thời gian phục hồi, action log | Continuity owner |

Ví dụ chỉ minh họa cấu trúc. Tổ chức cần xác định tiêu chí, tần suất, phạm vi và mức kiểm soát theo rủi ro thực tế.

## 17. Xác định mức độ trọng yếu của kiểm soát

Không phải mọi kiểm soát đều có mức quan trọng như nhau.

### Critical control

Kiểm soát mà nếu thiếu hoặc thất bại có thể làm tăng đáng kể khả năng xảy ra hoặc tác động của rủi ro trọng yếu. Ví dụ, phê duyệt quyền quản trị, bảo vệ khóa mã hóa hoặc khả năng khôi phục dịch vụ trọng yếu.

### Key control

Kiểm soát được xác định là trọng yếu đối với mục tiêu hoặc rủi ro cụ thể và cần được giám sát/kiểm thử thường xuyên.

### Supporting control

Kiểm soát hỗ trợ giảm rủi ro hoặc tăng khả năng phát hiện, nhưng có thể không trực tiếp là kiểm soát quyết định.

### Tiêu chí phân loại

- Mức rủi ro được kiểm soát.
- Mức độ phụ thuộc của các kiểm soát khác.
- Khả năng thay thế.
- Tần suất và quy mô hoạt động.
- Tác động nếu kiểm soát thất bại.
- Yêu cầu pháp lý hoặc hợp đồng.
- Khả năng phát hiện thất bại kịp thời.

### Không nhầm key control với kiểm soát duy nhất

Một rủi ro trọng yếu thường cần nhiều lớp kiểm soát. Việc đánh dấu một kiểm soát là key không có nghĩa các kiểm soát hỗ trợ có thể bỏ qua.

## 18. Kiểm soát tự động và thủ công

Tự động hóa có thể tăng tính nhất quán nhưng vẫn cần quản trị.

### Manual controls

Ví dụ: quản lý rà soát danh sách quyền, chủ sở hữu dữ liệu phê duyệt yêu cầu, nhóm continuity thực hiện diễn tập.

Ưu điểm:

- Linh hoạt với tình huống phức tạp.
- Có thể dùng phán đoán chuyên môn.
- Dễ thích ứng khi quy trình thay đổi nhỏ.

Hạn chế:

- Dễ sai sót và bỏ sót.
- Khó mở rộng.
- Phụ thuộc người thực hiện.
- Bằng chứng có thể không nhất quán.

### Automated controls

Ví dụ: policy engine chặn cấu hình không an toàn, MFA bắt buộc, hệ thống tự thu hồi quyền hết hạn.

Ưu điểm:

- Nhất quán và có thể mở rộng.
- Có log và kết quả lặp lại.
- Có thể giảm thời gian xử lý.

Hạn chế:

- Phụ thuộc chất lượng cấu hình và dữ liệu.
- Có thể tạo false positive/negative.
- Thay đổi rule có thể ảnh hưởng diện rộng.
- Cần kiểm soát quyền sửa và thay đổi logic.

### IT-dependent manual

Con người thực hiện nhưng dựa vào báo cáo hệ thống. Cần kiểm tra tính đầy đủ và chính xác của báo cáo, quyền tạo/sửa dữ liệu và cách người review đánh giá kết quả.

## 19. Mapping nghĩa vụ và framework tham chiếu

Một control framework thường cần đáp ứng nhiều yêu cầu cùng lúc.

### Compliance mapping

Tạo bảng liên kết:

- Nghĩa vụ hoặc điều khoản.
- Yêu cầu kiểm soát.
- Control objective.
- Control ID.
- Owner.
- Bằng chứng.
- Trạng thái đáp ứng.
- Khoảng trống và hành động.

### Một kiểm soát có thể hỗ trợ nhiều yêu cầu

Ví dụ, quản lý quyền truy cập có thể hỗ trợ yêu cầu bảo vệ dữ liệu, kiểm soát truy cập hệ thống và nghĩa vụ hợp đồng. Cần mapping chính xác theo nội dung, không khẳng định đáp ứng toàn bộ một tiêu chuẩn chỉ vì có một kiểm soát tương tự.

### Một yêu cầu có thể cần nhiều kiểm soát

Yêu cầu bảo vệ dữ liệu có thể cần phân loại, IAM, mã hóa, logging, retention, xử lý sự cố và đào tạo. Một policy duy nhất không đủ chứng minh toàn bộ yêu cầu đã được đáp ứng.

### Tránh duplicate controls

Nếu nhiều framework yêu cầu cùng một hoạt động, có thể dùng một control nội bộ chung và mapping đến các tham chiếu. Tuy nhiên, cần bảo đảm tiêu chí của từng nghĩa vụ được đáp ứng; không gộp nếu phạm vi hoặc bằng chứng khác nhau.

## 20. Kiểm thử kiểm soát

Kiểm thử giúp xác minh kiểm soát có được thiết kế phù hợp và vận hành như kỳ vọng.

### Test of design

Đánh giá liệu mô tả, trách nhiệm, tần suất, phạm vi, tiêu chí và xử lý sai lệch có đủ để đạt mục tiêu hay không.

### Test of operating effectiveness

Kiểm tra mẫu bằng chứng và hoạt động thực tế trong kỳ để xác định kiểm soát có được thực hiện nhất quán, đúng người và đúng thời điểm không.

### Phương pháp kiểm thử

- Inquiry: hỏi người thực hiện và owner.
- Inspection: kiểm tra hồ sơ, cấu hình và log.
- Observation: quan sát hoạt động thực tế.
- Reperformance: thực hiện lại một phần kiểm soát.
- Technical testing: kiểm tra cấu hình hoặc cơ chế tự động.
- Data analytics: phân tích toàn bộ hoặc tập dữ liệu lớn để tìm ngoại lệ.

Không nên chỉ dùng inquiry để kết luận hiệu quả. Cần kết hợp bằng chứng phù hợp với loại kiểm soát.

### Sampling

Chọn mẫu cần dựa trên tổng thể, tần suất, mức rủi ro, độ tin cậy kiểm soát và mục tiêu kiểm thử. Với kiểm soát tự động có thể cần kiểm tra logic, cấu hình, quyền thay đổi và log thay vì chỉ lấy một vài giao dịch.

### Kết quả kiểm thử

- Effective: thiết kế và vận hành đáp ứng tiêu chí.
- Partially effective: có điểm yếu nhưng kiểm soát vẫn đạt một phần mục tiêu.
- Ineffective: thiếu hoặc thất bại ở điểm trọng yếu.
- Not tested/insufficient evidence: chưa đủ bằng chứng để kết luận.

Không nên tự động gán “effective” khi không có bằng chứng. “Chưa đủ bằng chứng” là một kết luận riêng cần được xử lý.

## 21. Đánh giá gap và maturity

Gap assessment xác định khoảng cách giữa trạng thái hiện tại và yêu cầu mục tiêu. Maturity assessment đánh giá mức độ chuẩn hóa, tích hợp, đo lường và cải tiến của năng lực kiểm soát.

### Các chiều đánh giá

- Governance và ownership.
- Policy và standards.
- Thiết kế kiểm soát.
- Mức bao phủ phạm vi.
- Tự động hóa.
- Evidence và traceability.
- Testing và assurance.
- Monitoring và reporting.
- Exception management.
- Continual improvement.

### Mức trưởng thành tham khảo

| Mức | Đặc điểm |
|---|---|
| 1 – Ad hoc | Kiểm soát rời rạc, phụ thuộc cá nhân, ít bằng chứng |
| 2 – Repeatable | Có quy trình ở một số khu vực nhưng chưa đồng nhất |
| 3 – Defined | Framework, owner, policy và tiêu chí được chuẩn hóa |
| 4 – Managed | Có đo lường, kiểm thử, theo dõi xu hướng và quản lý ngoại lệ |
| 5 – Optimized | Tích hợp, tự động hóa phù hợp và cải tiến theo dữ liệu |

### Không dùng maturity thay cho risk rating

Một quy trình trưởng thành chưa chắc kiểm soát đúng rủi ro; một kiểm soát tự động hóa cao vẫn có thể thiết kế sai. Cần đánh giá maturity và hiệu quả kiểm soát cùng với mức rủi ro.

## 22. Control gap và remediation

Khi phát hiện khoảng trống, cần đánh giá tác động và xác định cách xử lý.

### Loại gap

- Không có kiểm soát.
- Thiết kế không bao phủ rủi ro.
- Phạm vi triển khai thiếu.
- Không có owner.
- Không đủ nguồn lực hoặc năng lực.
- Kiểm soát không được thực hiện.
- Bằng chứng thiếu hoặc không đáng tin.
- Kiểm soát thất bại khi kiểm thử.
- Ngoại lệ không được quản lý.
- Mapping nghĩa vụ không đầy đủ.

### Quy trình remediation

1. Ghi nhận finding và bằng chứng.
2. Xác định rủi ro, phạm vi và mức tác động.
3. Phân tích nguyên nhân gốc.
4. Chọn phương án khắc phục hoặc biện pháp bù trừ.
5. Chỉ định owner và deadline.
6. Xác định tiêu chí hoàn thành.
7. Triển khai và lưu bằng chứng.
8. Kiểm tra lại hiệu quả.
9. Cập nhật risk register và control framework.
10. Chuyển cấp nếu quá hạn hoặc vượt khẩu vị.

### Ưu tiên

Ưu tiên theo mức độ rủi ro, mức trọng yếu tài sản, khả năng khai thác, mức phơi lộ, nghĩa vụ, thời gian tồn tại và phụ thuộc. Không chỉ ưu tiên theo ngày phát hiện hoặc số lượng finding.

## 23. Exception và compensating controls

Không phải lúc nào tổ chức cũng có thể triển khai ngay kiểm soát mục tiêu. Ngoại lệ cần được phê duyệt và giới hạn.

### Hồ sơ ngoại lệ

- Control ID và yêu cầu không đáp ứng.
- Phạm vi và tài sản ảnh hưởng.
- Lý do kỹ thuật hoặc nghiệp vụ.
- Rủi ro và tác động.
- Biện pháp thay thế/bù trừ.
- Owner và người chấp nhận rủi ro.
- Thời hạn, ngày rà soát và điều kiện chấm dứt.
- Kế hoạch đưa về trạng thái chuẩn.

### Compensating control

Biện pháp bù trừ cần giảm rủi ro theo cách có thể kiểm chứng. Ví dụ, nếu một hệ thống cũ chưa hỗ trợ MFA, có thể giới hạn mạng, dùng jump host, PAM, giám sát phiên và giới hạn thời gian trong khi xây lộ trình thay thế. Cần đánh giá liệu biện pháp đó có đủ hiệu quả so với rủi ro.

### Giới hạn acceptance

Risk acceptance phải do người có thẩm quyền quyết định, trong khẩu vị và giới hạn được phép. Acceptance nội bộ không miễn trừ nghĩa vụ pháp lý hoặc hợp đồng. Ngoại lệ cần được theo dõi và tái đánh giá khi bối cảnh thay đổi.

## 24. KRI, KPI và giám sát framework

Framework cần có chỉ số để theo dõi cả mức bao phủ lẫn hiệu quả.

| Chỉ số | Ý nghĩa |
|---|---|
| Tỷ lệ rủi ro trọng yếu có control mapping | Mức liên kết risk-to-control |
| Tỷ lệ key controls có owner | Trách nhiệm giải trình |
| Tỷ lệ key controls có bằng chứng đúng kỳ | Khả năng chứng minh vận hành |
| Tỷ lệ kiểm soát được kiểm thử | Mức bao phủ assurance |
| Tỷ lệ kiểm soát đạt test of operating effectiveness | Kết quả kiểm thử |
| Số gap mức cao chưa xử lý | Rủi ro kiểm soát tồn đọng |
| Số ngoại lệ quá hạn | Mức kiểm soát ngoại lệ |
| Thời gian khắc phục trung bình | Hiệu quả remediation |
| Số phát hiện lặp lại | Hiệu quả xử lý nguyên nhân gốc |
| Tỷ lệ mapping nghĩa vụ được xác minh | Mức độ đầy đủ compliance mapping |
| Tỷ lệ control owner được đào tạo | Năng lực vận hành framework |
| Tỷ lệ tài sản trọng yếu trong phạm vi | Độ bao phủ inventory |

### Leading indicators

- Kiểm soát sắp đến hạn review.
- Ngoại lệ sắp hết hạn.
- Owner chưa cung cấp bằng chứng.
- Tài sản mới chưa được mapping.
- Kiểm soát tự động chưa được kiểm thử sau thay đổi.

### Lagging indicators

- Sự cố do kiểm soát thất bại.
- Phát hiện kiểm toán lặp lại.
- Tổn thất do khoảng trống kiểm soát.
- Mục tiêu phục hồi không đạt.
- Vi phạm nghĩa vụ hoặc hợp đồng.

### Không tối ưu số lượng kiểm soát

Số lượng control tăng không đồng nghĩa mức bảo vệ tăng. Cần theo dõi mức bao phủ rủi ro, hiệu quả, chi phí vận hành và khoảng trống còn lại.

## 25. Governance và vòng đời framework

Control framework cần có cơ chế quản trị để duy trì tính nhất quán.

### Phê duyệt

Xác định cấp có thẩm quyền phê duyệt framework, taxonomy, policy, mức chấp nhận ngoại lệ và thay đổi trọng yếu.

### Versioning

Mỗi phiên bản cần có ngày hiệu lực, owner, lịch sử thay đổi và lý do. Control ID nên ổn định; khi thay đổi nội dung hoặc phạm vi, cần ghi lại mapping và tác động.

### Review định kỳ

Rà soát theo chu kỳ và theo sự kiện:

- Thay đổi mô hình kinh doanh.
- Thay đổi kiến trúc hoặc nhà cung cấp.
- Sự cố nghiêm trọng.
- Thay đổi nghĩa vụ.
- Kết quả kiểm toán.
- Thay đổi risk appetite.
- Phát hiện kiểm soát không hiệu quả.

### Communication và training

Control owner và operator cần hiểu trách nhiệm, tiêu chí, bằng chứng và cách xử lý ngoại lệ. Không nên công bố framework mà không hướng dẫn các nhóm thực hiện.

## 26. Tích hợp với quy trình quản trị rủi ro

Control framework không thay thế risk management process; nó cung cấp cấu trúc để kiểm soát rủi ro.

### Risk identification

Rủi ro mới cần được phân loại và xem xét có cần control objective hoặc control activity mới không.

### Risk assessment

Mức rủi ro vốn có và hiện tại giúp xác định mức kiểm soát cần thiết. Đánh giá cần xem cả khả năng và tác động.

### Risk treatment

Treatment có thể là giảm thiểu bằng kiểm soát, tránh hoạt động, chuyển giao hoặc chấp nhận trong thẩm quyền. Framework cần ghi rõ kiểm soát hỗ trợ phương án nào.

### Risk acceptance

Khi rủi ro còn lại được chấp nhận, phải ghi owner, lý do, thời hạn và điều kiện xem xét lại.

### Monitoring

KRI, kiểm thử, sự cố và phát hiện giúp xác định kiểm soát có cần thay đổi không.

### Reporting

Báo cáo cần liên kết rủi ro trọng yếu, hiệu quả kiểm soát, gap, ngoại lệ và quyết định.

## 27. Tích hợp với các hệ thống quản trị khác

Framework hiệu quả cần liên kết với quy trình và công cụ đang vận hành.

| Hệ thống/quy trình | Tích hợp cần thiết |
|---|---|
| Asset management/CMDB | Tài sản, owner, mức trọng yếu và phạm vi |
| Risk register | Risk ID, rating, owner, treatment và residual risk |
| IAM/ITSM | Access request, change, incident và task |
| GRC platform | Control catalog, RCM, assessment, issue và evidence |
| SIEM/SOC | Log, alert, incident và monitoring evidence |
| Vulnerability management | Finding, remediation và xác minh |
| Supplier management | Due diligence, hợp đồng, assurance và ngoại lệ |
| HR/LMS | Vai trò, đào tạo, năng lực và JML |
| BCP/DR | Dịch vụ trọng yếu, mục tiêu và kết quả kiểm thử |
| Audit management | Kế hoạch kiểm toán, finding và theo dõi hành động |

### Tích hợp không chỉ là kết nối công cụ

Trước khi tự động hóa, cần thống nhất mã định danh, taxonomy, owner, trạng thái và quy tắc dữ liệu. Nếu mỗi hệ thống định nghĩa “hoàn thành” khác nhau, dashboard hợp nhất có thể tạo kết luận sai.

## 28. Quy trình thiết kế control framework

Một quy trình tham khảo có thể triển khai qua mười bốn bước.

### Bước 1: Xác định mục tiêu và sponsor

Làm rõ vấn đề cần giải quyết, cấp bảo trợ, phạm vi và kết quả mong đợi.

### Bước 2: Xác định bối cảnh và phạm vi

Thu thập thông tin tổ chức, dịch vụ, tài sản, nghĩa vụ và ranh giới.

### Bước 3: Thu thập framework và kiểm soát hiện có

Lập danh mục chính sách, quy trình, công cụ, kiểm soát và phát hiện.

### Bước 4: Phân loại rủi ro

Dùng risk taxonomy và risk register để xác định nhóm rủi ro trọng yếu.

### Bước 5: Chọn framework tham chiếu

Chọn cấu trúc phù hợp và ghi rõ tailoring, phần áp dụng và loại trừ.

### Bước 6: Thiết kế control domains

Xây taxonomy domain và phân cấp mục tiêu.

### Bước 7: Xác định control objectives

Mô tả kết quả cần đạt theo rủi ro và nghĩa vụ.

### Bước 8: Thiết kế control activities

Xác định người thực hiện, hành động, phạm vi, tần suất, tiêu chí và xử lý sai lệch.

### Bước 9: Mapping risk-to-control

Tạo RCM và xác định gap, overlap, dependency.

### Bước 10: Xác định owner và evidence

Phân công vai trò, bằng chứng, lưu giữ và quyền truy cập.

### Bước 11: Xây phương pháp assessment

Định nghĩa test of design, test of operating effectiveness, sampling và rating.

### Bước 12: Ưu tiên triển khai và remediation

Phân loại key control, gap và hành động theo mức rủi ro.

### Bước 13: Phê duyệt và rollout

Review với các bên, phê duyệt, truyền thông và triển khai theo giai đoạn.

### Bước 14: Giám sát và cải tiến

Theo dõi KPI/KRI, ngoại lệ, phát hiện và thay đổi bối cảnh; cập nhật framework.

### Luồng thiết kế

~~~text
Mục tiêu và phạm vi
        |
        v
Bối cảnh, tài sản, nghĩa vụ và rủi ro
        |
        v
Framework tham chiếu và taxonomy
        |
        v
Control objectives
        |
        v
Control activities và risk-control mapping
        |
        v
Owner, evidence và testing
        |
        v
Gap, remediation và exception
        |
        v
Phê duyệt, rollout và monitoring
        |
        v
Cải tiến liên tục
~~~

## 29. Ví dụ thực tế: doanh nghiệp dịch vụ số

### Bối cảnh

Một doanh nghiệp dịch vụ số vận hành nền tảng cloud, cổng khách hàng, hệ thống quản lý nội bộ và tích hợp với nhà cung cấp thanh toán. Tổ chức xử lý dữ liệu khách hàng, có nhân viên làm việc từ xa và thuê ngoài một phần giám sát an ninh.

### Mục tiêu

- Bảo vệ tính bí mật, toàn vẹn và sẵn sàng của dữ liệu/dịch vụ.
- Quản lý quyền truy cập và thay đổi.
- Phát hiện và ứng phó sự cố.
- Duy trì hoạt động trọng yếu.
- Kiểm soát nhà cung cấp và nghĩa vụ hợp đồng.
- Tạo bằng chứng cho quyết định và kiểm toán.

### Rủi ro trọng yếu

| Risk ID | Rủi ro | Tác động chính |
|---|---|---|
| R-01 | Tài khoản đặc quyền bị chiếm | Thay đổi nền tảng và truy cập dữ liệu trái phép |
| R-02 | Dữ liệu khách hàng bị chia sẻ sai | Vi phạm quyền riêng tư, mất niềm tin |
| R-03 | Lỗ hổng cloud bị khai thác | Gián đoạn hoặc xâm nhập workload |
| R-04 | Thay đổi production không kiểm soát | Gián đoạn dịch vụ và lỗi dữ liệu |
| R-05 | Nhà cung cấp thanh toán bị gián đoạn | Không xử lý được giao dịch |
| R-06 | Không phát hiện sự cố kịp thời | Tăng thời gian tồn tại và tác động |

### Control domains

- Governance và risk oversight.
- IAM/PAM.
- Data protection.
- Cloud/platform/network.
- Vulnerability/change management.
- Logging/monitoring/incident response.
- Supplier risk.
- Business continuity/DR.

### RCM rút gọn

| Risk | Control ID | Kiểm soát | Loại | Bằng chứng |
|---|---|---|---|---|
| R-01 | IAM-01 | MFA và JIT/PAM cho quyền quản trị | Preventive | IAM/PAM configuration, session log |
| R-01 | IAM-02 | Rà soát quyền đặc quyền định kỳ | Detective | Review record và revoke ticket |
| R-02 | DATA-01 | Phân loại và phê duyệt chia sẻ dữ liệu | Preventive | Data inventory, approval |
| R-02 | DATA-02 | Phát hiện storage public và chia sẻ bất thường | Detective | CSPM/DLP alert và xử lý |
| R-03 | VULN-01 | Quét và khắc phục lỗ hổng theo exposure | Preventive/Corrective | Scan, ticket, rescan |
| R-04 | CHG-01 | Review, phê duyệt, test và rollback | Preventive | Change record, test result |
| R-05 | SUP-01 | Đánh giá continuity và SLA nhà cung cấp | Preventive/Detective | Due diligence, SLA, test report |
| R-06 | MON-01 | Thu thập log trọng yếu và xử lý cảnh báo | Detective | Log source coverage, incident ticket |

### Gap được phát hiện

- Một hệ thống cũ chưa tích hợp MFA.
- Quyền nhà cung cấp chưa có ngày hết hạn.
- Một số bucket chưa có owner.
- Kết quả restore chưa được kiểm thử cho dịch vụ thanh toán.
- Báo cáo SOC chưa liên kết alert với risk ID.

### Kế hoạch xử lý

Ưu tiên quyền quản trị và dữ liệu nhạy cảm; áp dụng biện pháp bù trừ cho hệ thống cũ; bổ sung owner và quy trình hết hạn cho nhà cung cấp; kiểm thử restore; chuẩn hóa mapping giữa cảnh báo, incident và risk register.

### Báo cáo quản trị

Lãnh đạo nhận báo cáo về mức bao phủ key controls, các gap trọng yếu, rủi ro còn lại, hành động quá hạn và quyết định đầu tư. Không chỉ báo cáo số lượng kiểm soát đã triển khai.

## 30. Capstone: thiết kế framework cho một tổ chức giả định

Phần thực hành này giúp người học áp dụng toàn bộ phương pháp vào một bối cảnh có rủi ro và giới hạn nguồn lực.

### Tình huống

Một doanh nghiệp cung cấp dịch vụ số đang mở rộng nền tảng cloud và tích hợp nhiều nhà cung cấp. Doanh nghiệp có dữ liệu khách hàng, ứng dụng web, hệ thống tài chính, đội phát triển nội bộ, nhân viên làm việc từ xa và một nhà cung cấp SOC. Các chính sách hiện tại được xây dựng ở nhiều thời điểm; một số quy trình chưa có owner; bằng chứng kiểm soát phân tán; lãnh đạo muốn có báo cáo rủi ro nhất quán.

### Nhiệm vụ

Thiết kế một control framework cấp tổ chức, có thể triển khai theo giai đoạn, đáp ứng mục tiêu quản trị rủi ro và có khả năng kiểm tra.

### Deliverable 1: Scope and context

Ghi:

- Mô hình kinh doanh và dịch vụ trọng yếu.
- Phạm vi pháp nhân, đơn vị, tài sản và công nghệ.
- Dữ liệu và nghĩa vụ liên quan.
- Các giả định và phần loại trừ.
- Stakeholder và sponsor.

### Deliverable 2: Risk profile

Xây ít nhất năm risk statements theo cấu trúc nguyên nhân – sự kiện – hậu quả. Đánh giá khả năng, tác động, mức vốn có, kiểm soát hiện tại và rủi ro còn lại theo thang đo được định nghĩa.

### Deliverable 3: Control taxonomy

Đề xuất domain, mục tiêu kiểm soát và mã định danh. Giải thích vì sao cấu trúc phù hợp với bối cảnh.

### Deliverable 4: Risk-control matrix

Mapping từng rủi ro với control objectives và control activities. Nêu kiểm soát preventive/detective/corrective, manual/automated, key/supporting và phạm vi.

### Deliverable 5: Control cards

Với mỗi key control, mô tả:

- Control ID và tên.
- Mục tiêu và rủi ro liên quan.
- Mô tả hoạt động.
- Owner/operator/reviewer.
- Phạm vi và tần suất.
- Tiêu chí đạt.
- Bằng chứng.
- Phương pháp test.
- Xử lý sai lệch.

### Deliverable 6: Gap and remediation plan

Chỉ ra kiểm soát thiếu, trùng lặp, không có owner hoặc chưa có bằng chứng. Xếp ưu tiên theo rủi ro; xác định hành động, deadline, nguồn lực và tiêu chí đóng.

### Deliverable 7: Governance and reporting

Đề xuất RACI, cơ chế phê duyệt, exception management, KPI/KRI và dashboard cho lãnh đạo.

### Deliverable 8: Rollout roadmap

Chia giai đoạn triển khai, phụ thuộc, mốc đánh giá và cơ chế cải tiến.

## 31. Mẫu control card

~~~text
CONTROL ID:
CONTROL NAME:
DOMAIN:
CONTROL OBJECTIVE:
RELATED RISK ID:
RISK TREATMENT:

CONTROL DESCRIPTION:
WHO PERFORMS:
WHO REVIEWS/APPROVES:
SCOPE:
FREQUENCY/TRIGGER:
INPUT/SOURCE:
CRITERIA:
OUTPUT:
EVIDENCE LOCATION:
EVIDENCE RETENTION:
EXCEPTION HANDLING:
ESCALATION:

CONTROL TYPE:
- Preventive / Detective / Corrective / Recovery
- Manual / Automated / IT-dependent manual
- Key / Supporting

ASSESSMENT:
- Design effectiveness:
- Operating effectiveness:
- Test method:
- Sample/population:
- Result:
- Finding:
- Remediation owner:
- Due date:
~~~

## 32. Mẫu Risk-Control Matrix

~~~text
RISK ID:
RISK STATEMENT:
RISK OWNER:
INHERENT RATING:
CURRENT/RESIDUAL RATING:

CONTROL OBJECTIVE:
CONTROL ID:
CONTROL DESCRIPTION:
CONTROL OWNER:
OPERATOR:
FREQUENCY:
SCOPE:
CONTROL TYPE:
EVIDENCE:
TEST PROCEDURE:
TEST RESULT:
CONTROL GAP:
REMEDIATION:
EXCEPTION/ACCEPTANCE:
TARGET DATE:
~~~

### Ví dụ cách điền một dòng

| Trường | Ví dụ |
|---|---|
| Risk ID | R-IAM-01 |
| Risk statement | Do tài khoản quản trị có quyền rộng và thông tin xác thực bị lộ, kẻ tấn công có thể chiếm quyền điều khiển nền tảng, gây truy cập dữ liệu và gián đoạn dịch vụ |
| Control objective | Chỉ danh tính được ủy quyền mới có quyền quản trị trong phạm vi và thời hạn cần thiết |
| Control ID | IAM-PRIV-01 |
| Control description | Quyền quản trị được cấp qua workflow phê duyệt, dùng MFA/PAM và tự hết hạn theo thời gian được duyệt |
| Owner | IAM owner |
| Evidence | Approval record, PAM session log, entitlement export, expiry/revocation log |
| Test | Chọn mẫu yêu cầu đặc quyền, đối chiếu phê duyệt, quyền thực tế, thời hạn và log |
| Gap | Một nhóm tài khoản dịch vụ chưa có owner |
| Action | Xác định owner, giảm quyền và tích hợp vòng đời credential |

## 33. Tiêu chí đánh giá capstone

| Tiêu chí | Đạt yêu cầu khi |
|---|---|
| Phạm vi và bối cảnh | Ranh giới, tài sản, nghĩa vụ và giả định rõ |
| Risk statements | Có nguyên nhân, sự kiện, hậu quả và mức đánh giá nhất quán |
| Taxonomy | Domain có mục tiêu và không chồng lấn thiếu kiểm soát |
| Risk-control mapping | Rủi ro trọng yếu có mục tiêu và kiểm soát phù hợp |
| Control description | Đủ rõ về owner, hành động, phạm vi, tần suất, tiêu chí và xử lý |
| Evidence | Có nguồn, thời điểm, phạm vi và khả năng truy xuất |
| Testing | Phân biệt design và operating effectiveness |
| Ownership/governance | Có RACI, thẩm quyền và cơ chế chuyển cấp |
| Gap/remediation | Ưu tiên theo rủi ro, có owner, deadline và tiêu chí đóng |
| Metrics/reporting | Đo độ bao phủ, hiệu quả, ngoại lệ và rủi ro còn lại |
| Feasibility | Roadmap phù hợp nguồn lực và phụ thuộc |
| Traceability | Có thể truy từ mục tiêu đến rủi ro, kiểm soát, bằng chứng và quyết định |

### Câu hỏi tự đánh giá

- Có rủi ro trọng yếu nào chưa được liên kết với kiểm soát?
- Có kiểm soát nào không gắn với mục tiêu hoặc rủi ro rõ ràng?
- Mô tả kiểm soát có đủ cụ thể để một người độc lập kiểm thử không?
- Có owner và người review phù hợp không?
- Bằng chứng có chứng minh phạm vi và thời điểm không?
- Đã phân biệt thiết kế tốt với vận hành hiệu quả chưa?
- Có kiểm soát trùng lặp hoặc phụ thuộc cùng một điểm lỗi không?
- Ngoại lệ có owner, thời hạn và biện pháp bù trừ không?
- Rủi ro còn lại có nằm trong khẩu vị và thẩm quyền không?
- Lãnh đạo có thể dùng báo cáo để đưa ra quyết định không?

## 34. Sai lầm thường gặp

- **Chọn framework trước khi hiểu rủi ro:** sao chép danh sách kiểm soát không phù hợp.
- **Đồng nhất framework với control catalog:** thiếu governance, ownership và assurance.
- **Mô tả kiểm soát chung chung:** không thể kiểm thử.
- **Không mapping risk-to-control:** không biết kiểm soát đang xử lý rủi ro nào.
- **Quá nhiều kiểm soát:** tăng chi phí nhưng không tăng hiệu quả.
- **Thiếu key controls:** không nhận diện biện pháp trọng yếu.
- **Không có owner:** hoạt động bị bỏ trống hoặc đùn đẩy.
- **Chỉ lưu policy:** không có bằng chứng vận hành.
- **Chỉ inquiry khi test:** kết luận thiếu căn cứ.
- **Nhầm design với operating effectiveness:** quy trình tốt nhưng không được thực hiện.
- **Không quản lý ngoại lệ:** cấu hình khác chuẩn kéo dài không kiểm soát.
- **Mapping tiêu chuẩn cơ học:** tuyên bố tuân thủ quá mức.
- **Đo số lượng thay vì hiệu quả:** dashboard đẹp nhưng rủi ro không giảm.
- **Không cập nhật framework:** nội dung không phản ánh công nghệ và mô hình hiện tại.
- **Không liên kết với risk register:** phát hiện và quyết định bị phân tán.
- **Không theo dõi remediation:** gap lặp lại qua nhiều kỳ.

## 35. Danh sách kiểm tra thiết kế control framework

Trước khi trình phê duyệt hoặc triển khai, có thể xác nhận:

- Mục tiêu, sponsor và phạm vi đã được xác định.
- Tài sản, dịch vụ, dữ liệu và nghĩa vụ được hiểu.
- Risk taxonomy và risk statements có owner.
- Framework tham chiếu được chọn theo mục đích và đã tailoring.
- Control domains và objectives rõ ràng.
- Rủi ro trọng yếu được mapping với kiểm soát.
- Mô tả kiểm soát có hành động, phạm vi, owner, tần suất và tiêu chí.
- Phân loại preventive/detective/corrective và manual/automated.
- Key controls được xác định theo mức rủi ro.
- Bằng chứng và thời hạn lưu giữ được quy định.
- Design test và operating test được phân biệt.
- Có quy trình gap, remediation và exception.
- Risk acceptance đúng thẩm quyền và giới hạn.
- RACI và cơ chế báo cáo được phê duyệt.
- KPI/KRI phản ánh hiệu quả và rủi ro còn lại.
- Framework được tích hợp với risk register và hệ thống liên quan.
- Có versioning, owner và lịch rà soát.
- Roadmap triển khai phù hợp nguồn lực.

## 36. Kết luận

Thiết kế control framework là quá trình chuyển mục tiêu quản trị và rủi ro thành hệ thống kiểm soát có cấu trúc, trách nhiệm, bằng chứng và khả năng đánh giá. Framework cần bắt đầu từ bối cảnh, phạm vi và rủi ro; lựa chọn tham chiếu phù hợp; xây taxonomy và control objectives; mô tả hoạt động kiểm soát đủ cụ thể; liên kết bằng RCM; xác định owner, evidence và phương pháp kiểm thử; sau đó quản lý gap, ngoại lệ và cải tiến.

Một framework có giá trị khi lãnh đạo hiểu rủi ro và khoảng trống, control owner biết phải làm gì, người đánh giá có thể kiểm chứng hoạt động, và tổ chức có thể chứng minh quyết định dựa trên bằng chứng. Việc hoàn thành danh mục kiểm soát hoặc áp dụng một framework tham chiếu không tự động bảo đảm an toàn hay tuân thủ. Hiệu quả cần được xác minh trong phạm vi thực tế, theo dõi qua thời gian và điều chỉnh khi rủi ro hoặc hoạt động thay đổi.
