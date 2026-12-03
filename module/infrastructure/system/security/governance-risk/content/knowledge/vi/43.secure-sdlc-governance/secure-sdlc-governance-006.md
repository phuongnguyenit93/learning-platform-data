# Release approval

Release approval (phê duyệt phát hành) là quyết định có thẩm quyền cho phép đưa một phiên bản phần mềm, cấu hình, hạ tầng, mô hình dữ liệu hoặc thay đổi sản phẩm vào môi trường sử dụng theo phạm vi đã xác định. Trong Secure Software Development Life Cycle (Secure SDLC), quyết định này xác nhận rằng các điều kiện về chức năng, an toàn thông tin, quyền riêng tư, tuân thủ, vận hành và khả năng phục hồi đã được xem xét bằng bằng chứng phù hợp; các rủi ro còn lại đã được xử lý hoặc chấp nhận đúng thẩm quyền.

Release approval không chỉ là bước ký tên ở cuối quy trình. Đây là một cơ chế governance kết nối yêu cầu bảo mật, kết quả kiểm thử, quản lý thay đổi, risk acceptance, readiness vận hành và trách nhiệm giải trình. Quyết định phát hành cần dựa trên phiên bản artifact cụ thể, môi trường đích, phạm vi người dùng và thời điểm triển khai. Nếu artifact, cấu hình hoặc phạm vi thay đổi sau khi được phê duyệt, tổ chức phải xác định phần nào cần đánh giá và phê duyệt lại.

Trong module **SECURITY_GOVERNANCE_RISK**, Release approval giúp chuyển khẩu vị rủi ro và yêu cầu kiểm soát thành điều kiện phát hành có thể kiểm tra. Nó bảo đảm các vấn đề trọng yếu không bị bỏ qua vì áp lực tiến độ, quyết định ngoại lệ có người chịu trách nhiệm và bằng chứng được lưu để kiểm toán, điều tra hoặc đánh giá sau phát hành.

## 1. Mục tiêu và phạm vi của Release approval

Mục tiêu của phê duyệt phát hành là đưa thay đổi vào sử dụng khi tổ chức có đủ căn cứ rằng lợi ích, mức độ sẵn sàng và rủi ro đã được cân nhắc, người có thẩm quyền đã quyết định và kế hoạch triển khai có thể kiểm soát.

Release approval giúp:

- xác nhận phiên bản được phát hành đúng với phạm vi và yêu cầu đã duyệt;
- kiểm tra các yêu cầu bảo mật và quyền riêng tư đã được triển khai;
- xem xét kết quả kiểm thử, lỗ hổng và phát hiện còn mở;
- xác minh nghĩa vụ pháp lý, hợp đồng và điều kiện sản phẩm;
- bảo đảm dữ liệu, cấu hình và quyền truy cập được chuẩn bị đúng;
- xác nhận đội vận hành có năng lực, runbook và công cụ giám sát;
- kiểm tra backup, rollback, phục hồi và kế hoạch ứng phó;
- xác định rủi ro còn lại, ngoại lệ và người phê duyệt;
- điều phối thời điểm, phạm vi và cách triển khai;
- tạo dấu vết quyết định có thể truy vết và rà soát sau này.

### 1.1. Những loại phát hành cần quản trị

Release approval có thể áp dụng cho:

- phiên bản ứng dụng web, mobile, desktop hoặc API;
- thay đổi lớn về chức năng hoặc kiến trúc;
- bản vá bảo mật và hotfix;
- thay đổi cấu hình hạ tầng, cloud, network hoặc IAM;
- thay đổi cơ sở dữ liệu, schema và migration;
- thay đổi pipeline CI/CD, build system hoặc deployment platform;
- thư viện, container image, firmware và thành phần bên thứ ba;
- thay đổi mô hình AI, dữ liệu huấn luyện hoặc cấu hình inference;
- thay đổi quy trình vận hành có ảnh hưởng tới kiểm soát;
- mở rộng dịch vụ sang khu vực, nhóm khách hàng hoặc loại dữ liệu mới.

Không phải mọi thay đổi đều cần cùng một cấp phê duyệt. Tổ chức nên phân loại mức độ rủi ro và xác định quy trình tương xứng, nhưng không được bỏ qua các điều kiện bắt buộc chỉ vì thay đổi nhỏ hoặc triển khai thường xuyên.

### 1.2. Phân biệt Release approval với các quyết định liên quan

| Quyết định | Câu hỏi chính | Quan hệ với Release approval |
|---|---|---|
| Change approval | Thay đổi có được phép thực hiện không? | Phê duyệt thay đổi và kế hoạch triển khai |
| Security sign-off | Các yêu cầu bảo mật đã được đánh giá chưa? | Cung cấp đánh giá chuyên môn và điều kiện bảo mật |
| Privacy/compliance review | Nghĩa vụ dữ liệu và tuân thủ đã được xem xét chưa? | Xác nhận phạm vi nghĩa vụ và các điều kiện liên quan |
| Operational readiness | Dịch vụ đã sẵn sàng vận hành chưa? | Xác nhận hỗ trợ, giám sát, phục hồi và bàn giao |
| Risk acceptance | Ai chấp nhận phần rủi ro còn lại? | Cung cấp căn cứ cho quyết định phát hành khi còn rủi ro được phép chấp nhận |
| Release approval | Có được đưa phiên bản cụ thể vào sử dụng không? | Quyết định tổng hợp dựa trên các đầu vào và thẩm quyền |
| Deployment authorization | Ai được phép thực hiện triển khai vào môi trường? | Thực thi quyết định phát hành theo phạm vi được duyệt |

Một người có thể giữ nhiều vai trò trong tổ chức nhỏ, nhưng cần ghi rõ quyết định nào đang được đưa ra và người đó có thẩm quyền gì. Security sign-off không tự động thay thế phê duyệt nghiệp vụ hoặc phê duyệt rủi ro.

## 2. Nguyên tắc quản trị phê duyệt phát hành

Một quy trình Release approval đáng tin cậy cần tuân thủ các nguyên tắc:

1. **Rõ phiên bản và phạm vi:** phê duyệt gắn với artifact, commit/build, cấu hình, môi trường và nhóm người dùng cụ thể.
2. **Dựa trên bằng chứng:** kết luận cần dựa trên kết quả kiểm thử, hồ sơ, log và xác nhận có thể truy vết.
3. **Theo rủi ro:** mức kiểm tra và cấp phê duyệt tương xứng với mức trọng yếu và tác động.
4. **Phân định trách nhiệm:** người xây dựng, người kiểm tra, người sở hữu rủi ro và người quyết định cần được xác định.
5. **Không bỏ qua nghĩa vụ bắt buộc:** risk acceptance nội bộ không thay thế yêu cầu pháp lý, giấy phép hoặc điều kiện hợp đồng.
6. **Minh bạch ngoại lệ:** mọi ngoại lệ phải có lý do, phạm vi, owner, thời hạn và biện pháp bù đắp.
7. **Có khả năng dừng và quay lui:** triển khai cần có trigger dừng, rollback hoặc phương án phục hồi.
8. **Không phê duyệt theo áp lực:** lịch phát hành không tự chứng minh sản phẩm đã sẵn sàng.
9. **Kiểm soát thay đổi sau phê duyệt:** thay đổi đáng kể phải được đánh giá lại.
10. **Học từ vận hành:** kết quả sau phát hành cập nhật tiêu chí, kiểm soát và quyết định ở lần tiếp theo.

## 3. Vai trò và thẩm quyền

Release approval thường cần sự phối hợp giữa sản phẩm, dự án, kỹ thuật, an toàn thông tin, quyền riêng tư, tuân thủ và vận hành.

| Vai trò | Trách nhiệm |
|---|---|
| Executive sponsor / business owner | Chịu trách nhiệm mục tiêu kinh doanh, nguồn lực và quyết định vượt thẩm quyền dự án |
| Product owner | Xác nhận phạm vi sản phẩm, giá trị, mức sẵn sàng nghiệp vụ và tác động người dùng |
| Release manager | Điều phối lịch, hồ sơ, checklist, phê duyệt và kế hoạch triển khai |
| Change authority / CAB | Phê duyệt thay đổi theo mức độ và chính sách quản lý thay đổi |
| Engineering lead | Xác nhận build, code review, kiểm thử kỹ thuật và phụ thuộc |
| QA/test lead | Xác nhận phạm vi kiểm thử, kết quả và lỗi còn mở |
| CISO/security lead | Đánh giá rủi ro an toàn thông tin, phát hiện và điều kiện bảo mật |
| Privacy/data protection | Đánh giá tác động dữ liệu, quyền riêng tư và nghĩa vụ xử lý |
| Legal/compliance | Làm rõ nghĩa vụ pháp lý, hợp đồng, giấy phép và thông báo |
| Operations/service owner | Xác nhận readiness, giám sát, runbook, backup, support và phục hồi |
| Risk owner | Đánh giá rủi ro còn lại và đề xuất xử lý trong phạm vi trách nhiệm |
| Approving authority | Đưa ra quyết định go/no-go theo ma trận thẩm quyền |
| Deployment operator | Thực hiện triển khai theo quyền được cấp và kế hoạch đã duyệt |
| Internal audit | Đánh giá độc lập quy trình và bằng chứng; không vận hành hoặc phê duyệt thay quản lý |

### 3.1. Phân biệt người đề xuất, người kiểm tra và người phê duyệt

Tách biệt nhiệm vụ giúp giảm nguy cơ một cá nhân tự tạo thay đổi, tự xác nhận kiểm thử và tự phê duyệt phát hành. Với thay đổi rủi ro cao, nên có người rà soát độc lập đối với kết quả bảo mật và người có thẩm quyền riêng quyết định go/no-go.

Trong nhóm nhỏ không thể tách hoàn toàn vai trò, cần có kiểm soát bù đắp như phê duyệt kép, review từ người khác, log bất biến và hậu kiểm độc lập.

### 3.2. Ma trận thẩm quyền

Ma trận có thể phân cấp theo mức rủi ro, loại thay đổi và môi trường:

| Loại thay đổi | Đầu mối xem xét | Cấp phê duyệt tham khảo |
|---|---|---|
| Thay đổi chuẩn, rủi ro thấp, quy trình tự động | Team lead, release manager | Người được ủy quyền theo quy trình |
| Thay đổi chức năng ảnh hưởng người dùng | Product owner, QA, operations | Change authority hoặc service owner |
| Thay đổi hệ thống trọng yếu hoặc dữ liệu nhạy cảm | CISO, privacy, legal, risk owner | Cấp quản lý có thẩm quyền |
| Rủi ro cao còn mở hoặc ngoại lệ trọng yếu | Risk owner, CISO, compliance | Cấp phê duyệt risk acceptance theo appetite |
| Thay đổi khẩn cấp | Incident/change authority, service owner | Cơ chế emergency approval đã được phê duyệt |

Đây là cấu trúc tham khảo. Tổ chức cần định nghĩa thẩm quyền cụ thể trong chính sách và không để cấp phê duyệt thấp hơn tự chấp nhận rủi ro vượt giới hạn.

### 3.3. RACI tham khảo

| Hoạt động | Product/business | Release manager | Engineering/QA | CISO/GRC/Privacy | Operations | Approver |
|---|---|---|---|---|---|---|
| Đề xuất phạm vi phát hành | A/R | C | C | C | C | I |
| Chuẩn bị build và test evidence | I | C | A/R | C | C | I |
| Đánh giá bảo mật và quyền riêng tư | C | C | R | A/R | C | I |
| Xác nhận operational readiness | C | C | C | C | A/R | I |
| Tổng hợp release package | C | A/R | R | R | R | I |
| Đề xuất go/no-go | A | R | C | C | C | I |
| Phê duyệt phát hành | C | R | I | C | C | A |
| Triển khai | I | A | R | I | R | I |
| Xác minh sau phát hành | C | R | R | C | A/R | I |

RACI cần điều chỉnh theo tổ chức. Người phê duyệt chịu trách nhiệm quyết định, nhưng không thay thế trách nhiệm chuyên môn của người xác nhận kiểm thử, bảo mật, quyền riêng tư hoặc vận hành.

## 4. Release policy và tiêu chí phát hành

Tổ chức cần có chính sách phát hành quy định loại thay đổi, cấp rủi ro, hồ sơ, điều kiện phê duyệt, quy trình ngoại lệ và hậu kiểm.

### 4.1. Nội dung chính sách

- phạm vi hệ thống, sản phẩm và môi trường;
- định nghĩa release, deployment, hotfix và emergency change;
- phân loại thay đổi theo mức rủi ro;
- vai trò và ma trận thẩm quyền;
- tiêu chí bắt buộc trước phát hành;
- yêu cầu kiểm thử và review bảo mật;
- yêu cầu quyền riêng tư và tuân thủ;
- quản lý lỗ hổng và ngoại lệ;
- bằng chứng và nơi lưu hồ sơ;
- kiểm soát artifact và pipeline;
- điều kiện rollback và dừng phát hành;
- quy trình phê duyệt khẩn cấp;
- giám sát và post-release review;
- quản lý thay đổi sau phê duyệt.

### 4.2. Release criteria và acceptance criteria

Acceptance criteria xác định chức năng hoặc kết quả cần đạt cho một yêu cầu. Release criteria là tập điều kiện tổng hợp để quyết định phiên bản có đủ sẵn sàng đưa vào sử dụng hay không.

Ví dụ, chức năng đăng nhập có thể đạt acceptance criteria về luồng nghiệp vụ nhưng release vẫn chưa sẵn sàng nếu MFA cho tài khoản quản trị chưa hoạt động, log xác thực chưa được thu thập hoặc quy trình khôi phục tài khoản chưa được kiểm tra.

### 4.3. Tiêu chí phải được định nghĩa trước

Không nên thay đổi tiêu chí sau khi biết kết quả kiểm thử chỉ để phiên bản được phát hành. Nếu tiêu chí cần điều chỉnh, phải ghi lý do, người phê duyệt, tác động và bằng chứng cho thấy thay đổi là hợp lý.

## 5. Phân loại phát hành theo rủi ro

Quy trình phê duyệt nên tương xứng với tác động và khả năng gây rủi ro của thay đổi.

| Mức | Đặc điểm tham khảo | Governance thường cần |
|---|---|---|
| Standard/Low | Thay đổi lặp lại, đã chuẩn hóa, phạm vi nhỏ, có kiểm soát tự động đáng tin cậy | Quy trình chuẩn, phê duyệt ủy quyền, log và hậu kiểm theo mẫu |
| Normal/Medium | Có thay đổi chức năng hoặc cấu hình đáng kể nhưng phạm vi kiểm soát được | Review liên chức năng, kiểm thử và phê duyệt theo quy trình |
| High | Ảnh hưởng dịch vụ trọng yếu, dữ liệu nhạy cảm, kiến trúc hoặc nhiều phụ thuộc | Security/privacy review, risk assessment, readiness và phê duyệt cấp cao hơn |
| Critical | Có thể gây ảnh hưởng nghiêm trọng hoặc diện rộng; liên quan nghĩa vụ bắt buộc hoặc rủi ro chưa kiểm soát | Gate chặt, quyết định cấp có thẩm quyền, điều kiện dừng và kế hoạch phục hồi rõ |
| Emergency | Cần thay đổi khẩn cấp để xử lý sự cố hoặc giảm nguy cơ cấp bách | Cơ chế khẩn cấp, phạm vi tối thiểu, phê duyệt nhanh và hậu kiểm bắt buộc |

### 5.1. Yếu tố phân loại

Đánh giá mức độ phát hành có thể xét:

- tính trọng yếu của dịch vụ;
- độ nhạy cảm và khối lượng dữ liệu;
- mức quyền truy cập được thay đổi;
- thay đổi trust boundary hoặc kiến trúc;
- mức độ phơi nhiễm Internet;
- ảnh hưởng đến xác thực, mã hóa và logging;
- phụ thuộc bên thứ ba và nhà thầu phụ;
- mức độ thay đổi database hoặc dữ liệu;
- khả năng rollback;
- phạm vi người dùng và khu vực;
- nghĩa vụ pháp lý, hợp đồng và giấy phép;
- lịch sử sự cố hoặc lỗi tương tự.

### 5.2. Thay đổi nhỏ nhưng rủi ro cao

Một thay đổi chỉ vài dòng cấu hình có thể mở cổng quản trị ra Internet hoặc tắt logging. Độ lớn của thay đổi về mặt mã nguồn không phản ánh đầy đủ mức rủi ro. Phân loại phải dựa trên tác động và ngữ cảnh.

## 6. Release readiness: các nhóm điều kiện cần kiểm tra

Một release package tốt cần cung cấp bằng chứng cho các nhóm điều kiện chính.

### 6.1. Phạm vi và tính toàn vẹn của bản phát hành

- phiên bản, build ID, commit hoặc tag được xác định;
- artifact đã được tạo từ pipeline được kiểm soát;
- dependency và phiên bản thành phần được ghi nhận;
- artifact không bị thay đổi sau khi kiểm thử;
- checksum, chữ ký hoặc cơ chế xác minh nguồn gốc được áp dụng khi phù hợp;
- môi trường đích và cấu hình triển khai được xác định;
- nội dung phát hành khớp với nội dung đã phê duyệt.

### 6.2. Kiểm thử chức năng và chất lượng

- test plan bao phủ yêu cầu và thay đổi;
- kết quả kiểm thử được lưu;
- lỗi blocker/critical được xử lý;
- lỗi còn mở có mức độ, owner và quyết định;
- regression test phù hợp đã hoàn tất;
- hiệu năng và tải đáp ứng yêu cầu;
- tương thích và khả năng truy cập được xem xét khi áp dụng.

### 6.3. Kiểm thử an toàn thông tin

- code review và secure coding checks;
- SAST và kiểm tra chất lượng mã;
- SCA và rà soát dependency;
- kiểm tra secret và credential trong source/artifact;
- DAST hoặc kiểm thử ứng dụng phù hợp;
- kiểm tra cấu hình hạ tầng dưới dạng mã;
- kiểm thử bảo mật API và xác thực/phân quyền;
- kiểm tra container/image và artifact;
- penetration test khi mức rủi ro hoặc yêu cầu đòi hỏi;
- xác minh các phát hiện trọng yếu đã được xử lý.

Việc có công cụ không tự chứng minh hệ thống an toàn. Cần xác định phạm vi quét, cấu hình, kết quả, false positive, ngoại lệ, owner và bằng chứng khắc phục.

### 6.4. Lỗ hổng và phát hiện còn mở

Release readiness cần có danh sách phát hiện còn mở, mức độ, ảnh hưởng, biện pháp tạm thời, thời hạn và người chịu trách nhiệm. Không nên chỉ nhìn số lượng lỗ hổng; cần xem exploitability, khả năng tiếp cận, dữ liệu và dịch vụ bị ảnh hưởng.

Lỗ hổng nghiêm trọng hoặc phát hiện vi phạm điều kiện bắt buộc cần được xử lý theo tiêu chí dừng đã định nghĩa. Nếu tổ chức cho phép ngoại lệ, phải có căn cứ, risk owner, cấp phê duyệt, biện pháp bù đắp, thời hạn và trigger đánh giá lại. Ngoại lệ không thể hợp thức hóa việc vi phạm nghĩa vụ pháp lý hoặc điều kiện giấy phép.

### 6.5. Quyền riêng tư và quản trị dữ liệu

- mục đích và phạm vi xử lý dữ liệu đã được xác định;
- dữ liệu test không chứa dữ liệu thật ngoài trường hợp được phép và có bảo vệ;
- quyền truy cập và thời hạn lưu được cấu hình;
- dữ liệu nhạy cảm được bảo vệ khi truyền và lưu;
- luồng dữ liệu và bên nhận đã được cập nhật;
- yêu cầu về quyền chủ thể, xóa và xuất dữ liệu đã được xem xét;
- DPIA/PIA hoặc đánh giá cần thiết đã hoàn tất theo quy trình;
- nhà cung cấp xử lý dữ liệu đã được đánh giá và có điều khoản phù hợp.

### 6.6. Tuân thủ và hợp đồng

- yêu cầu pháp lý và quy định áp dụng đã được xác định;
- điều kiện giấy phép và nghĩa vụ báo cáo đã được xem xét;
- cam kết SLA và hợp đồng được đáp ứng;
- quyền kiểm toán và nghĩa vụ nhà cung cấp không bị ảnh hưởng;
- nội dung thông báo, điều khoản sử dụng hoặc privacy notice được cập nhật khi cần;
- các hạn chế về địa điểm, dữ liệu và chuyển dữ liệu được xem xét.

### 6.7. Vận hành và hỗ trợ

- service owner đã xác nhận tiếp nhận;
- runbook và quy trình hỗ trợ đã sẵn sàng;
- monitoring, alert và log đã hoạt động;
- năng lực trực và escalation được bố trí;
- backup và restore được xác minh;
- rollback hoặc forward-fix plan được chuẩn bị;
- capacity và performance được đánh giá;
- phụ thuộc và nhà cung cấp đã sẵn sàng;
- người dùng và bộ phận hỗ trợ được thông báo/đào tạo phù hợp.

## 7. Security gates trong Secure SDLC

Release approval là một gate cuối hoặc gate trước triển khai, nhưng phải nhận đầu vào từ các gate trước đó. Mỗi gate cần có mục tiêu, tiêu chí, owner, bằng chứng và quyết định.

~~~mermaid
flowchart TD
    A[Requirements & risk review] --> B[Architecture / threat model]
    B --> C[Development / code review]
    C --> D[Build / dependency / artifact checks]
    D --> E[Security & privacy testing]
    E --> F[Operational readiness]
    F --> G[Release approval]
    G --> H[Controlled deployment]
    H --> I[Post-release verification]
    I --> J[Monitoring and feedback]
    J --> A
~~~

### 7.1. Gate theo giai đoạn

| Giai đoạn | Câu hỏi gate | Bằng chứng điển hình |
|---|---|---|
| Requirements | Yêu cầu bảo mật, quyền riêng tư và nghĩa vụ đã rõ chưa? | Security requirements, data classification, obligation mapping |
| Design | Kiến trúc và threat model đã được xem xét chưa? | Architecture review, data flow, threat model, privacy assessment |
| Development | Code và thay đổi có được kiểm soát không? | Pull request, review, branch protection, secure coding results |
| Build | Artifact và dependency có thể truy vết không? | Build ID, SBOM, signature, SCA, pipeline logs |
| Test | Các kiểm thử bắt buộc đạt chưa? | Test reports, SAST/DAST, API test, penetration test |
| Release readiness | Vận hành và hỗ trợ đã sẵn sàng chưa? | Runbook, monitoring, backup/restore, support roster |
| Release approval | Rủi ro còn lại và quyết định đã đúng thẩm quyền chưa? | Release package, risk acceptance, approval record |
| Post-release | Triển khai thành công và không có tác động bất thường? | Deployment logs, smoke test, telemetry, incident review |

### 7.2. Gate tự động và gate thủ công

Gate tự động có thể kiểm tra tiêu chí rõ ràng như test pass, dependency policy, chữ ký artifact hoặc cấu hình. Gate thủ công phù hợp với quyết định cần đánh giá ngữ cảnh, tác động kinh doanh, nghĩa vụ, ngoại lệ hoặc rủi ro tổng hợp.

Tự động hóa không loại bỏ trách nhiệm quản trị. Cần có owner của policy, kiểm soát thay đổi đối với rule, giám sát false positive/false negative và cơ chế override có kiểm soát.

### 7.3. Hard gate và advisory gate

- **Hard gate:** điều kiện bắt buộc phải đạt trước khi tiếp tục; nếu không đạt thì dừng hoặc escalated.
- **Advisory gate:** cảnh báo hoặc khuyến nghị cần xem xét, nhưng không tự động chặn.

Tổ chức cần ghi rõ điều kiện nào là hard gate. Không nên chuyển một điều kiện bắt buộc thành advisory chỉ để kịp lịch phát hành.

## 8. Release package và bằng chứng phê duyệt

Release package là bộ hồ sơ tổng hợp để người có thẩm quyền đưa ra quyết định. Nội dung cần đủ để hiểu phiên bản, thay đổi, kết quả kiểm thử, rủi ro và kế hoạch triển khai.

### 8.1. Nội dung release package

- release ID, sản phẩm và phiên bản;
- commit, build ID, artifact reference và checksum/signature khi áp dụng;
- phạm vi thay đổi và release notes;
- danh sách yêu cầu và acceptance criteria;
- kết quả test và regression;
- kết quả review bảo mật và quyền riêng tư;
- danh sách lỗ hổng, lỗi và ngoại lệ còn mở;
- SBOM/dependency information khi áp dụng;
- cấu hình triển khai và thay đổi database;
- đánh giá tác động và risk register;
- risk acceptance và phê duyệt liên quan;
- operational readiness và xác nhận service owner;
- backup, rollback, recovery và incident plan;
- nhà cung cấp/phụ thuộc liên quan;
- kế hoạch truyền thông và hỗ trợ;
- danh sách approver và quyết định;
- post-release verification plan.

### 8.2. Chất lượng bằng chứng

Bằng chứng cần có nguồn, thời điểm, phạm vi và liên kết tới phiên bản phát hành. Một báo cáo kiểm thử của build trước không chứng minh build hiện tại đạt nếu artifact hoặc cấu hình đã thay đổi.

Nên ưu tiên lưu tham chiếu tới hệ thống nguồn và artifact có kiểm soát. Nếu sử dụng ảnh chụp màn hình, cần có ngữ cảnh, thời gian, hệ thống và khả năng truy vết về bản ghi gốc.

### 8.3. Bảo vệ release package

Hồ sơ có thể chứa lỗ hổng, sơ đồ kiến trúc, dữ liệu thử nghiệm hoặc thông tin nhạy cảm. Cần giới hạn quyền truy cập, bảo vệ khi lưu/truyền, quản lý phiên bản và thời hạn lưu theo chính sách.

## 9. Đánh giá rủi ro còn lại trước khi phát hành

Release approval cần xem xét rủi ro sau khi các kiểm soát hiện có và biện pháp xử lý được áp dụng.

### 9.1. Phân biệt các mức rủi ro

- **Inherent risk:** rủi ro trước khi tính đến kiểm soát.
- **Current risk:** mức rủi ro hiện tại sau khi xét kiểm soát đang vận hành.
- **Residual risk:** phần rủi ro còn lại sau biện pháp xử lý đã thực hiện.
- **Target risk:** mức rủi ro kỳ vọng sau khi hoàn thành kế hoạch.

Không nên dùng target risk như thể nó đã đạt được. Nếu hành động chưa hoàn thành hoặc kiểm soát chưa được xác minh, residual risk cần phản ánh trạng thái hiện tại.

### 9.2. Risk acceptance

Khi còn rủi ro, hồ sơ chấp nhận cần nêu:

- kịch bản và phạm vi rủi ro;
- nguyên nhân, sự kiện và hậu quả;
- inherent/current/residual rating;
- kiểm soát hiện có và bằng chứng hiệu lực;
- phương án đã cân nhắc;
- lý do chấp nhận và tác động đến appetite/tolerance;
- nghĩa vụ pháp lý, hợp đồng và giới hạn;
- biện pháp bù đắp;
- risk owner và người phê duyệt;
- thời hạn, ngày rà soát và trigger;
- kế hoạch nếu điều kiện thay đổi hoặc sự kiện xảy ra.

### 9.3. Thẩm quyền chấp nhận

Người phê duyệt phải nằm trong ma trận thẩm quyền và phù hợp với mức rủi ro. Rủi ro vượt appetite hoặc tolerance cần được escalated tới cấp cao hơn. CISO có thể đưa ra ý kiến chuyên môn, nhưng không mặc nhiên có quyền chấp nhận mọi rủi ro nghiệp vụ. Product owner cũng không thể tự chấp nhận nghĩa vụ pháp lý bắt buộc.

### 9.4. Không dùng acceptance để bỏ qua điều kiện bắt buộc

Risk acceptance là quyết định quản trị đối với residual risk trong phạm vi được phép. Nó không thay thế nghĩa vụ pháp lý, điều kiện giấy phép, yêu cầu an toàn bắt buộc hoặc cam kết hợp đồng không thể miễn trừ. Nếu chưa đáp ứng nghĩa vụ, cần tham vấn legal/compliance để xác định phương án hợp lệ.

## 10. Quyết định Go / Conditional Go / Hold / No-Go

Kết quả phê duyệt cần rõ ràng, không chỉ là một email “OK”.

| Quyết định | Ý nghĩa | Điều kiện |
|---|---|---|
| Go | Cho phép phát hành theo phạm vi và phiên bản đã duyệt | Tiêu chí bắt buộc đạt; rủi ro còn lại trong giới hạn hoặc đã được chấp nhận đúng thẩm quyền |
| Conditional Go | Cho phép phát hành kèm điều kiện rõ ràng | Điều kiện được phép, có owner, deadline, biện pháp tạm thời và trigger; không vi phạm hard gate |
| Hold | Tạm dừng chờ thông tin hoặc xử lý | Bằng chứng thiếu, phụ thuộc chưa sẵn sàng hoặc phát hiện cần làm rõ |
| Rework | Yêu cầu sửa và đánh giá lại | Chức năng, bảo mật, dữ liệu hoặc vận hành chưa đáp ứng |
| No-Go | Không cho phép phát hành theo phương án hiện tại | Rủi ro hoặc điều kiện không thể chấp nhận; cần đổi phương án hoặc dừng |
| Escalate | Chuyển cấp có thẩm quyền quyết định | Vấn đề vượt thẩm quyền hoặc có bất đồng trọng yếu |

### 10.1. Điều kiện Conditional Go

Conditional Go chỉ phù hợp khi chính sách cho phép và rủi ro tạm thời có thể kiểm soát. Mỗi điều kiện cần:

- mô tả cụ thể;
- người chịu trách nhiệm;
- thời hạn;
- biện pháp bù đắp;
- cách xác minh;
- trigger tự động dừng hoặc rà soát;
- người phê duyệt điều kiện.

Không dùng Conditional Go để hợp thức hóa lỗ hổng nghiêm trọng không có biện pháp kiểm soát, thiếu nghĩa vụ bắt buộc hoặc thiếu điều kiện pháp lý để vận hành.

### 10.2. Ghi nhận quyết định

Biên bản phải xác định phiên bản, phạm vi, môi trường, ngày giờ, approver, quyết định, điều kiện, rủi ro đã xem xét và tài liệu tham chiếu. Quyết định cần có hiệu lực trong phạm vi cụ thể; không mặc nhiên áp dụng cho build hoặc môi trường khác.

## 11. Kế hoạch triển khai, rollback và phục hồi

Phê duyệt phát hành cần xem xét không chỉ việc triển khai thành công mà cả cách xử lý khi triển khai thất bại.

### 11.1. Deployment plan

Kế hoạch triển khai nên nêu:

- thứ tự bước và người thực hiện;
- thời gian, cửa sổ triển khai và phụ thuộc;
- artifact, cấu hình và môi trường;
- thay đổi database và migration;
- kiểm tra trước/sau mỗi bước;
- thông báo cho người dùng và bộ phận hỗ trợ;
- tiêu chí tiếp tục hoặc dừng;
- đầu mối quyết định rollback;
- log và bằng chứng cần thu thập.

### 11.2. Rollback plan

Rollback plan cần xác định:

- điều kiện kích hoạt;
- phiên bản hoặc trạng thái quay về;
- khả năng tương thích dữ liệu;
- cách xử lý migration không thể đảo ngược;
- người có quyền quyết định;
- thời gian và tác động dự kiến;
- bước xác minh sau rollback;
- phương án liên lạc và hỗ trợ.

Không phải mọi thay đổi đều có thể rollback đơn giản. Với thay đổi schema hoặc dữ liệu, có thể cần forward-fix, restore hoặc quy trình phục hồi riêng. Kế hoạch cần được kiểm tra trước, không chỉ viết trên tài liệu.

### 11.3. Backup và restore

Backup chỉ có giá trị khi có thể khôi phục trong điều kiện phù hợp. Cần xem:

- phạm vi dữ liệu và cấu hình được sao lưu;
- thời điểm và tính nhất quán;
- quyền truy cập và bảo vệ bản sao;
- tính độc lập khỏi môi trường chính;
- kết quả kiểm thử restore;
- RTO/RPO và mục tiêu dịch vụ;
- người chịu trách nhiệm và bằng chứng.

### 11.4. Canary và phased rollout

Với hệ thống phù hợp, có thể triển khai theo nhóm nhỏ, phần trăm lưu lượng hoặc vùng địa lý trước khi mở rộng. Cần định nghĩa chỉ số quan sát, ngưỡng dừng và điều kiện mở rộng. Canary không thay thế kiểm thử bảo mật trước phát hành, nhưng giúp phát hiện vấn đề vận hành sớm.

## 12. Emergency release và hotfix

Emergency release là thay đổi được thực hiện ngoài lịch thông thường để xử lý sự cố, lỗ hổng đang bị khai thác hoặc nguy cơ cấp bách. Quy trình nhanh không có nghĩa là bỏ toàn bộ governance.

### 12.1. Khi nào sử dụng

- cần khắc phục lỗ hổng có nguy cơ bị khai thác;
- cần cô lập hoặc giảm tác động của sự cố;
- cần sửa lỗi gây gián đoạn dịch vụ trọng yếu;
- cần đáp ứng yêu cầu khẩn cấp có thẩm quyền;
- cần cập nhật cấu hình để ngăn nguy cơ tức thời.

### 12.2. Kiểm soát tối thiểu

Ngay cả trong tình huống khẩn cấp, cần:

- ghi nhận lý do và phạm vi;
- xác định người phê duyệt khẩn cấp;
- kiểm tra tác động và phụ thuộc chính;
- thực hiện review và test tối thiểu phù hợp;
- bảo đảm artifact và người triển khai được xác định;
- chuẩn bị biện pháp dừng hoặc phục hồi;
- lưu log và bằng chứng;
- thông báo đầu mối liên quan;
- thực hiện hậu kiểm trong thời hạn quy định.

### 12.3. Phê duyệt hồi tố không phải mặc định

Nếu chính sách cho phép thực hiện trước vì nguy cơ cấp bách, cần ghi rõ cơ chế emergency authorization và thời hạn hậu kiểm. Không nên gọi mọi phát hành trễ kế hoạch là emergency để bỏ qua review. Hậu kiểm phải xem xét việc dùng đúng cơ chế, tác động, phát hiện và hành động bổ sung.

### 12.4. Hậu kiểm khẩn cấp

Sau khi ổn định:

- xác minh thay đổi đúng mục tiêu;
- kiểm tra không tạo lỗ hổng hoặc lỗi mới;
- hoàn tất test còn thiếu;
- cập nhật hồ sơ và risk register;
- xác nhận cấu hình và artifact cuối cùng;
- rà soát quyền tạm thời;
- đóng hoặc gia hạn ngoại lệ đúng thẩm quyền;
- rút kinh nghiệm và cập nhật quy trình.

## 13. Kiểm soát pipeline và artifact

Với CI/CD, pipeline là một phần của chuỗi cung ứng phần mềm và cần được quản trị như một hệ thống có quyền, cấu hình và bằng chứng.

### 13.1. Nguồn gốc artifact

Release cần xác định:

- source repository và commit;
- branch/tag được phê duyệt;
- build pipeline và phiên bản runner;
- dependency và nguồn tải;
- build ID và thời điểm;
- artifact digest/checksum;
- chữ ký hoặc cơ chế xác minh nguồn gốc khi áp dụng;
- môi trường và cấu hình đích.

### 13.2. Bảo vệ pipeline

- giới hạn quyền ghi vào branch và pipeline;
- bảo vệ secret và credential;
- tách quyền build, approve và deploy khi phù hợp;
- kiểm soát thay đổi cấu hình pipeline;
- ghi log các lần chạy và phê duyệt;
- giới hạn runner và quyền truy cập mạng;
- kiểm tra dependency và artifact;
- bảo vệ artifact repository;
- giám sát hành vi bất thường.

### 13.3. Promotion thay vì build lại tùy tiện

Nếu quy trình yêu cầu cùng một artifact được kiểm thử rồi promotion qua staging và production, cần xác minh digest giữa các môi trường. Build lại sau khi test có thể tạo artifact khác và làm mất liên kết với bằng chứng đã phê duyệt. Nếu phải build lại, cần đánh giá tác động và chạy lại các kiểm tra cần thiết.

### 13.4. SBOM và dependency

Software Bill of Materials (SBOM) có thể giúp nhận diện thành phần và phiên bản trong sản phẩm. Khi áp dụng, cần kiểm tra tính đầy đủ, định dạng, nguồn tạo, khả năng đối chiếu với artifact và quy trình xử lý thành phần có lỗ hổng. SBOM không tự chứng minh dependency an toàn; nó hỗ trợ truy vết và đánh giá.

## 14. Thay đổi sau khi đã được phê duyệt

Phê duyệt phát hành gắn với một phạm vi cụ thể. Nếu có thay đổi sau phê duyệt, cần xác định mức độ ảnh hưởng và yêu cầu review lại.

Các thay đổi có thể làm mất hiệu lực phê duyệt:

- commit hoặc artifact thay đổi;
- dependency hoặc base image được cập nhật;
- cấu hình production khác với cấu hình đã kiểm thử;
- phạm vi dữ liệu hoặc người dùng mở rộng;
- thay đổi quyền truy cập hoặc trust boundary;
- thay đổi nhà cung cấp hoặc nhà thầu phụ;
- thêm chức năng hoặc API mới;
- thay đổi lịch hoặc phương pháp triển khai ảnh hưởng rollback;
- phát hiện mới xuất hiện trước giờ phát hành.

### 14.1. Đánh giá lại có chọn lọc

Không phải thay đổi nào cũng yêu cầu lặp lại toàn bộ quy trình. Cần đánh giá phần bị ảnh hưởng và chạy lại kiểm tra phù hợp. Ví dụ, thay đổi văn bản giao diện có thể chỉ cần kiểm thử chức năng và quyền riêng tư nếu nội dung xử lý dữ liệu không đổi; thay đổi thư viện xác thực có thể cần security review và regression sâu hơn.

### 14.2. Hết hạn phê duyệt

Một phê duyệt có thể cần hết hạn sau khoảng thời gian nhất định hoặc khi xuất hiện trigger như lỗ hổng mới, sự cố, thay đổi quy định hoặc thay đổi kiến trúc. Tổ chức cần xác định thời hạn và trigger trong chính sách.

## 15. Quy trình Release approval

Một quy trình có thể gồm mười bước:

~~~mermaid
flowchart TD
    A[Đăng ký release và phạm vi] --> B[Phân loại mức rủi ro]
    B --> C[Thu thập test và security evidence]
    C --> D[Đánh giá privacy, compliance và supplier]
    D --> E[Operational readiness]
    E --> F[Đánh giá residual risk và ngoại lệ]
    F --> G[Hoàn thiện release package]
    G --> H[Approver quyết định Go/Hold/No-Go]
    H --> I[Triển khai theo kế hoạch]
    I --> J[Post-release verification và review]
~~~

### Bước 1. Đăng ký release

Tạo release ID, ghi sản phẩm, phiên bản, phạm vi thay đổi, môi trường, thời gian và owner.

### Bước 2. Phân loại rủi ro

Đánh giá tác động tới dịch vụ, dữ liệu, kiến trúc, người dùng, nhà cung cấp và nghĩa vụ. Xác định cấp phê duyệt và gate cần áp dụng.

### Bước 3. Thu thập test và security evidence

Tập hợp test report, code review, SAST, SCA, DAST, kiểm thử API, penetration test nếu cần, danh sách lỗ hổng và bằng chứng khắc phục.

### Bước 4. Đánh giá privacy, compliance và supplier

Xác minh luồng dữ liệu, nghĩa vụ, hợp đồng, thay đổi nhà cung cấp, nhà thầu phụ và các điều kiện cần thiết.

### Bước 5. Operational readiness

Service owner xác nhận runbook, monitoring, alert, support, backup, restore, rollback, capacity và đầu mối ứng cứu.

### Bước 6. Đánh giá residual risk

Risk owner xem xét rủi ro còn lại, ngoại lệ, biện pháp bù đắp và thẩm quyền acceptance. Vấn đề vượt ngưỡng phải escalated.

### Bước 7. Hoàn thiện release package

Release manager kiểm tra tài liệu, bằng chứng, liên kết phiên bản và các xác nhận cần thiết.

### Bước 8. Quyết định

Approver xem xét tiêu chí, rủi ro, ý kiến chuyên môn và kế hoạch. Ghi rõ Go, Conditional Go, Hold, Rework, No-Go hoặc Escalate.

### Bước 9. Triển khai

Deployment operator thực hiện theo kế hoạch đã duyệt, ghi log và dừng nếu điều kiện kích hoạt rollback hoặc incident response xảy ra.

### Bước 10. Xác minh và review

Kiểm tra smoke test, telemetry, lỗi, cảnh báo, hiệu năng, quyền và dữ liệu. Cập nhật hồ sơ, đóng điều kiện và tổ chức post-release review.

## 16. Post-release verification và monitoring

Phê duyệt không kết thúc trách nhiệm khi triển khai hoàn tất. Cần xác minh phiên bản đang chạy đúng với phiên bản được duyệt và không phát sinh vấn đề ngoài dự kiến.

### 16.1. Kiểm tra ngay sau phát hành

- phiên bản và digest đang chạy đúng;
- dịch vụ khởi động và các luồng chính hoạt động;
- xác thực và phân quyền đúng;
- log và cảnh báo được gửi;
- dữ liệu được xử lý đúng;
- không có lỗi nghiêm trọng hoặc tăng đột biến;
- các tích hợp và nhà cung cấp hoạt động;
- backup và cơ chế phục hồi ở trạng thái phù hợp.

### 16.2. Theo dõi tăng cường

Trong giai đoạn đầu, có thể tăng mức giám sát:

- error rate, latency và availability;
- đăng nhập thất bại hoặc hành vi bất thường;
- lỗi phân quyền và truy cập trái phép;
- cảnh báo bảo mật;
- thay đổi cấu hình;
- lỗi xử lý dữ liệu;
- sự cố tích hợp;
- phản hồi người dùng và ticket hỗ trợ.

Ngưỡng cần gắn với owner và hành động. Nếu vượt ngưỡng, cần điều tra, giảm lưu lượng, tắt tính năng hoặc rollback theo kế hoạch.

### 16.3. Post-release review

Review có thể đánh giá:

- tiêu chí phát hành có dự báo đúng vấn đề không;
- có lỗi hoặc sự cố nào bị bỏ sót trước phát hành;
- kiểm soát tự động có hiệu quả không;
- ngoại lệ có còn cần thiết không;
- rollback/restore có hoạt động không;
- người dùng và vận hành có được chuẩn bị đầy đủ không;
- rủi ro và tài liệu có cần cập nhật không;
- bài học nào cần đưa vào tiêu chuẩn và pipeline.

## 17. Hồ sơ và bằng chứng quyết định phát hành

Một release record cần cho phép người khác tái dựng quyết định và xác định ai chịu trách nhiệm.

Các trường nên có:

| Trường | Nội dung |
|---|---|
| Release ID | Mã phát hành |
| Product/service | Sản phẩm hoặc dịch vụ |
| Version/build | Phiên bản, commit, build ID |
| Artifact digest | Hash hoặc định danh artifact khi áp dụng |
| Environment | Môi trường triển khai |
| Scope/change | Phạm vi và nội dung thay đổi |
| Risk classification | Mức độ rủi ro phát hành |
| Test evidence | Liên kết kết quả kiểm thử |
| Security/privacy review | Kết quả review và điều kiện |
| Compliance status | Nghĩa vụ và trạng thái liên quan |
| Open findings | Lỗi, lỗ hổng và ngoại lệ còn mở |
| Residual risk | Đánh giá rủi ro còn lại |
| Risk acceptance | Quyết định và người phê duyệt nếu có |
| Operational readiness | Xác nhận vận hành |
| Rollback/recovery | Kế hoạch và trigger |
| Decision | Go/Conditional Go/Hold/No-Go |
| Approver | Người phê duyệt và thời điểm |
| Conditions | Điều kiện, owner và deadline |
| Deployment record | Log triển khai và người thực hiện |
| Post-release result | Kết quả xác minh sau phát hành |
| Evidence location | Kho lưu và quyền truy cập |

### 17.1. Mẫu release approval record

~~~text
Release ID:
Product / service:
Version / commit / build:
Artifact digest:
Target environment:
Release scope:
Change request:
Risk classification:
Business owner / product owner:
Release manager:
Test summary:
Security review:
Privacy / compliance review:
Open defects / vulnerabilities:
Supplier / dependency status:
Operational readiness:
Residual risks:
Risk acceptance reference:
Rollback / recovery plan:
Decision: Go / Conditional Go / Hold / Rework / No-Go / Escalate
Approver(s):
Decision date/time:
Conditions / owner / due date:
Deployment window:
Post-release verification:
Evidence repository:
~~~

### 17.2. Bảo vệ hồ sơ

Hồ sơ có thể chứa chi tiết lỗ hổng, cấu hình và dữ liệu nhạy cảm. Cần phân quyền, ghi log truy cập, mã hóa khi phù hợp, quản lý phiên bản và thời hạn lưu. Không đưa mật khẩu, token, private key hoặc thông tin xác thực vào release package.

## 18. Chỉ số theo dõi chất lượng Release approval

Các chỉ số có thể giúp tổ chức đánh giá quy trình:

| Chỉ số | Ý nghĩa |
|---|---|
| Approval coverage | Tỷ lệ release thuộc phạm vi có hồ sơ phê duyệt |
| Evidence completeness | Tỷ lệ release package có đủ bằng chứng bắt buộc |
| Gate pass rate | Tỷ lệ gate đạt ngay lần đầu |
| Exception rate | Tỷ lệ release cần ngoại lệ |
| Overdue exception | Số ngoại lệ quá hạn |
| Emergency release rate | Tỷ lệ phát hành khẩn cấp |
| Change failure rate | Tỷ lệ thay đổi gây lỗi hoặc rollback |
| Post-release incident rate | Tỷ lệ phát hành dẫn tới sự cố trong giai đoạn theo dõi |
| Vulnerability escape rate | Lỗ hổng trọng yếu được phát hiện sau phát hành nhưng đáng lẽ phải được phát hiện trước |
| Rollback success rate | Tỷ lệ rollback thành công khi được kích hoạt |
| Approval lead time | Thời gian từ hồ sơ đầy đủ đến quyết định |
| Reapproval rate | Tỷ lệ release phải phê duyệt lại do thay đổi phạm vi/artifact |

Không nên tối ưu thời gian phê duyệt bằng cách giảm kiểm tra cần thiết. Chỉ số cần được xem cùng mức độ rủi ro, chất lượng bằng chứng và kết quả vận hành.

## 19. Ví dụ: phê duyệt phát hành API xử lý dữ liệu khách hàng

Một nhóm phát triển API mới cho phép ứng dụng đối tác truy vấn thông tin hồ sơ khách hàng. API có xác thực bằng token, trả về một số trường dữ liệu cá nhân và được triển khai trên nền tảng cloud.

### 19.1. Phạm vi thay đổi

- thêm endpoint và quyền truy cập cho đối tác;
- thay đổi schema response;
- cập nhật API gateway policy;
- thêm log giao dịch và metric;
- cấu hình secret cho môi trường production.

### 19.2. Rủi ro cần xem xét

| Risk ID | Kịch bản | Kiểm soát/bằng chứng |
|---|---|---|
| R-01 | Token có thể truy cập dữ liệu vượt phạm vi đối tác | Scope authorization test, API test, policy review |
| R-02 | Response có thể chứa trường dữ liệu không cần thiết | Data minimization review, schema diff |
| R-03 | Secret có thể bị lộ trong pipeline | Secret scanning, vault configuration, access log |
| R-04 | Log có thể ghi dữ liệu cá nhân vượt nhu cầu | Logging review, sample log inspection |
| R-05 | Lỗi gateway có thể làm gián đoạn API | Load test, monitoring, rollback plan |

### 19.3. Bằng chứng readiness

Nhóm cung cấp:

- commit/build ID và artifact digest;
- code review và test report;
- kết quả SAST, SCA, DAST và API authorization test;
- review privacy về trường dữ liệu trả về;
- xác nhận secret được lưu trong vault;
- cấu hình rate limit và logging;
- runbook, dashboard và alert;
- kế hoạch rollback và kiểm tra sau phát hành.

### 19.4. Quyết định

Giả sử kiểm thử chức năng và bảo mật đạt, nhưng review phát hiện log đang ghi một trường dữ liệu cá nhân không cần thiết. Product owner và privacy owner yêu cầu loại trường đó trước phát hành. Khi build mới được tạo, cần chạy lại các kiểm tra bị ảnh hưởng và xác minh artifact mới. Không nên phê duyệt build cũ rồi giả định thay đổi log không ảnh hưởng quyết định.

### 19.5. Sau phát hành

Operations xác minh API đang chạy đúng digest, log không chứa trường dữ liệu đã loại, rate limit hoạt động và không có lỗi bất thường. Release manager cập nhật kết quả và đóng điều kiện sau khi có bằng chứng.

## 20. Ví dụ: emergency hotfix cho lỗ hổng xác thực

Một lỗ hổng được phát hiện trong cơ chế xác thực của dịch vụ đang hoạt động. Đội ứng cứu xác định cần hotfix khẩn cấp để giảm nguy cơ bị khai thác.

Quy trình có thể:

1. incident commander xác nhận mục tiêu ứng cứu và phạm vi ảnh hưởng;
2. engineering chuẩn bị hotfix tối thiểu và xác định artifact;
3. security review đánh giá cách khắc phục và nguy cơ tạo lỗi mới;
4. QA chạy test tập trung vào xác thực, phân quyền và regression liên quan;
5. service owner xác nhận cửa sổ triển khai và monitoring;
6. người có thẩm quyền emergency approval cho phép triển khai;
7. deployment operator triển khai theo kế hoạch và lưu log;
8. operations xác minh hành vi, cảnh báo và lỗi;
9. nhóm hoàn tất test còn thiếu và rà soát hậu kiểm;
10. risk owner cập nhật residual risk và đóng ngoại lệ khi đủ bằng chứng.

Nếu không thể chạy toàn bộ test trước khi triển khai do nguy cơ cấp bách, cần ghi rõ phần chưa thực hiện, biện pháp bù đắp và hạn hậu kiểm. Cơ chế này chỉ được dùng trong phạm vi chính sách emergency change.

## 21. Những sai lầm thường gặp

- **Phê duyệt theo lịch phát hành:** tiến độ được coi là lý do đủ để phát hành. Cần dựa trên tiêu chí và bằng chứng.
- **Phê duyệt chung chung:** không ghi build, artifact hoặc môi trường. Cần gắn quyết định với phiên bản cụ thể.
- **Chỉ dựa trên test chức năng:** bỏ qua security, privacy, compliance và readiness vận hành. Cần release package đa chiều.
- **Coi công cụ scan là bằng chứng đầy đủ:** không xem phạm vi, false positive và kết quả xử lý. Cần đánh giá chất lượng kết quả.
- **Không kiểm tra dependency:** artifact có thành phần rủi ro hoặc nguồn không rõ. Cần SCA, SBOM và kiểm soát nguồn.
- **Build lại sau khi phê duyệt:** artifact phát hành khác artifact đã test. Cần xác minh digest và chạy lại kiểm tra liên quan.
- **Risk acceptance sai thẩm quyền:** người không có quyền quyết định chấp nhận rủi ro. Cần ma trận thẩm quyền và escalation.
- **Dùng Conditional Go quá rộng:** điều kiện không có owner hoặc deadline. Cần điều kiện đo được và trigger.
- **Không có rollback thực tế:** chỉ có tài liệu nhưng chưa kiểm tra dữ liệu và phụ thuộc. Cần test phương án phục hồi.
- **Bỏ qua nhà cung cấp:** dịch vụ phụ thuộc chưa sẵn sàng hoặc chưa được đánh giá. Cần xác minh SLA, hỗ trợ và rủi ro bên thứ ba.
- **Emergency release trở thành lối tắt:** thay đổi thông thường bị gắn nhãn khẩn cấp. Cần trigger rõ và hậu kiểm bắt buộc.
- **Không đánh giá thay đổi sau phê duyệt:** phạm vi hoặc artifact đã đổi nhưng quyết định cũ vẫn được dùng. Cần đánh giá lại.
- **Không xác minh sau phát hành:** triển khai thành công được coi là sản phẩm hoạt động đúng. Cần smoke test, telemetry và post-release review.
- **Không chuyển giao rủi ro:** dự án đóng nhưng ngoại lệ không có owner vận hành. Cần xác nhận bàn giao.

## 22. Checklist Release approval

Trước khi trình phê duyệt:

- release ID, phiên bản, artifact và môi trường đã rõ;
- phạm vi thay đổi và yêu cầu liên quan được ghi nhận;
- phân loại rủi ro và cấp phê duyệt đã xác định;
- kiểm thử chức năng và regression hoàn tất;
- security review và các kiểm thử bắt buộc có bằng chứng;
- privacy, data protection và compliance được xem xét;
- lỗ hổng và lỗi còn mở được phân loại;
- dependency, SBOM và nguồn gốc artifact được kiểm tra khi áp dụng;
- nhà cung cấp và phụ thuộc đã sẵn sàng;
- runbook, monitoring, support và incident response đã sẵn sàng;
- backup, restore, rollback và recovery plan được xác minh;
- residual risk và ngoại lệ có owner, thẩm quyền và thời hạn;
- release package đầy đủ và được bảo vệ.

Khi quyết định:

- approver có đúng thẩm quyền;
- quyết định Go/Hold/No-Go rõ ràng;
- điều kiện đi kèm có owner, deadline và trigger;
- quyết định gắn với build và môi trường cụ thể;
- bất đồng và giới hạn được ghi nhận;
- bằng chứng được lưu và có thể truy vết.

Sau phát hành:

- xác minh artifact và phiên bản đang chạy;
- kiểm tra smoke test và chức năng trọng yếu;
- theo dõi log, metric, alert và lỗi;
- xác minh điều kiện phát hành đã hoàn thành;
- kích hoạt rollback/incident response khi cần;
- cập nhật risk register và hồ sơ phát hành;
- thực hiện post-release review và bài học kinh nghiệm.

## 23. Mẫu báo cáo quyết định phát hành

~~~text
Release ID:
Product / service:
Version / commit / build:
Artifact digest:
Target environment:
Release scope:
Change request:
Risk classification:
Business impact:
Test results:
Security review:
Privacy / compliance review:
Open defects / vulnerabilities:
Supplier / dependency readiness:
Operational readiness:
Residual risk:
Risk acceptance reference:
Rollback / recovery plan:
Decision: Go / Conditional Go / Hold / Rework / No-Go / Escalate
Approver and authority:
Decision timestamp:
Conditions / owner / due date:
Deployment owner and window:
Post-release verification:
Evidence repository:
~~~

Mẫu này cần điều chỉnh theo chính sách, ma trận thẩm quyền và hệ thống quản lý thay đổi của tổ chức. Thông tin trong báo cáo phải phản ánh đúng trạng thái tại thời điểm quyết định.

## 24. Câu hỏi kiểm tra chất lượng Release approval

1. Quyết định có gắn với đúng release ID, build, artifact và môi trường không?
2. Phạm vi thay đổi và mức rủi ro đã được xác định chưa?
3. Tiêu chí phát hành được định nghĩa trước và có thể kiểm tra không?
4. Kết quả kiểm thử có bao phủ các yêu cầu và thay đổi không?
5. Security, privacy, compliance và supplier review đã hoàn tất chưa?
6. Lỗ hổng, lỗi và ngoại lệ còn mở có được đánh giá đúng mức không?
7. Artifact có nguồn gốc và tính toàn vẹn có thể xác minh không?
8. Người đề xuất, kiểm tra, triển khai và phê duyệt có được phân định không?
9. Residual risk có được đánh giá và chấp nhận đúng thẩm quyền không?
10. Có nghĩa vụ bắt buộc nào chưa đáp ứng hoặc chưa rõ không?
11. Runbook, monitoring, support và incident response đã sẵn sàng chưa?
12. Backup, restore, rollback và điều kiện dừng có khả thi không?
13. Conditional Go có điều kiện, owner, deadline và trigger rõ không?
14. Thay đổi sau phê duyệt có được đánh giá lại không?
15. Quyết định và bằng chứng có được lưu để truy vết không?
16. Sau phát hành có xác minh, theo dõi và post-release review không?

Nếu một điều kiện trọng yếu chưa có câu trả lời hoặc bằng chứng, cần giữ trạng thái Hold hoặc escalated cho đến khi người có thẩm quyền xử lý.

## Kết luận

Release approval là quyết định governance cho phép một phiên bản cụ thể đi vào sử dụng dựa trên bằng chứng về chất lượng, an toàn thông tin, quyền riêng tư, tuân thủ và khả năng vận hành. Quy trình hiệu quả xác định rõ vai trò và thẩm quyền, phân loại phát hành theo rủi ro, thiết lập security gates, kiểm tra artifact và release package, đánh giá residual risk, lựa chọn Go/Hold/No-Go và chuẩn bị triển khai, rollback cùng giám sát sau phát hành. Ngoại lệ phải có căn cứ, người chịu trách nhiệm và thời hạn; emergency release phải được hậu kiểm. Khi quyết định được gắn với phiên bản, bằng chứng và người phê duyệt cụ thể, tổ chức có thể phát hành có kiểm soát và giải trình được cách rủi ro đã được xem xét.
