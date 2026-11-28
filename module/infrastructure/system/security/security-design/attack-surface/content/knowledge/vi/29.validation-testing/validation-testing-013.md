# Penetration test (kiểm thử xâm nhập)

## Mục tiêu học tập

Sau bài học này, bạn có thể:

- Giải thích mục tiêu, phạm vi và giới hạn của penetration test trong quản lý bề mặt tấn công.
- Phân biệt penetration test với vulnerability scanning, security assessment và red team exercise.
- Xây dựng phạm vi, Rules of Engagement (ROE), tiêu chí dừng và cơ chế liên lạc trước khi kiểm thử.
- Lập kế hoạch kiểm thử theo tài sản, điểm vào, luồng dữ liệu, danh tính và ranh giới tin cậy.
- Xác minh lỗ hổng bằng phương pháp có kiểm soát, giảm thiểu tác động tới hệ thống và dữ liệu thật.
- Thu thập bằng chứng, đánh giá tác động, lập báo cáo và đề xuất khắc phục có thể kiểm chứng.
- Thực hiện cleanup, retest và cập nhật inventory cùng attack path sau kiểm thử.

## 1. Penetration test là gì?

Penetration test (kiểm thử xâm nhập, thường gọi là pentest) là hoạt động đánh giá bảo mật có ủy quyền, trong đó người kiểm thử mô phỏng hành vi của đối tượng tấn công trong phạm vi đã thỏa thuận để xác định liệu các điểm yếu có thể bị khai thác và dẫn tới tác động thực tế hay không.

Pentest không chỉ tìm ra phiên bản phần mềm có lỗ hổng. Nó kiểm tra chuỗi điều kiện từ điểm vào tới tài sản đích: khả năng tiếp cận, xác thực, phân quyền, cấu hình, trust boundary, quyền của workload, luồng dữ liệu và các kiểm soát phát hiện. Một finding có giá trị khi có bằng chứng đủ để giải thích điều kiện khai thác, phạm vi ảnh hưởng và cách giảm rủi ro.

Trong module SECURITY_SECURITY_DESIGN_ATTACK_SURFACE, pentest hỗ trợ xác minh bề mặt tấn công của ứng dụng, API, hạ tầng cloud, danh tính, mạng và chuỗi cung ứng. Kết quả cần được nối với asset inventory, điểm vào, luồng dữ liệu, ranh giới tin cậy và attack path để ưu tiên gia cố, kiểm thử có phạm vi và theo dõi thay đổi.

Pentest là hoạt động kiểm thử có giới hạn, không phải quyền tự do tấn công bất kỳ hệ thống nào. Chỉ thực hiện khi có ủy quyền rõ ràng, phạm vi hợp lệ, Rules of Engagement và cơ chế bảo vệ hệ thống cũng như dữ liệu.

## 2. Phân biệt pentest với các hoạt động khác

| Hoạt động | Mục tiêu chính | Đặc điểm |
|---|---|---|
| Vulnerability scanning | Phát hiện dấu hiệu lỗ hổng và cấu hình yếu trên diện rộng. | Tự động, lặp lại thường xuyên; có thể có false positive và ít ngữ cảnh khai thác. |
| Security assessment | Đánh giá thiết kế, cấu hình, quy trình và mức tuân thủ. | Có thể gồm review tài liệu, phỏng vấn, kiểm tra cấu hình và bằng chứng. |
| Penetration test | Xác minh có kiểm soát khả năng khai thác và tác động của điểm yếu. | Có kiểm thử chủ động, chuỗi bước và bằng chứng khai thác trong scope. |
| Red team exercise | Đánh giá khả năng phòng thủ trước một mục tiêu mô phỏng rộng hơn. | Thường kiểm tra con người, quy trình, detection/response và nhiều lớp kỹ thuật. |
| Bug bounty | Tiếp nhận báo cáo lỗ hổng từ cộng đồng theo chương trình và quy tắc riêng. | Phạm vi, điều kiện và phần thưởng do chương trình quy định. |

Các hoạt động có thể bổ sung cho nhau nhưng không thay thế hoàn toàn. Scanner có thể phát hiện hàng nghìn phiên bản cần cập nhật; pentest giúp xác minh một số finding quan trọng có thực sự tạo ra đường khai thác trong bối cảnh cụ thể. Red team có thể kiểm tra năng lực phát hiện và phản ứng ở cấp tổ chức, trong khi pentest thường tập trung vào một phạm vi và mục tiêu kỹ thuật rõ ràng.

## 3. Mục tiêu và câu hỏi kiểm thử

Trước khi bắt đầu, xác định câu hỏi mà pentest cần trả lời. Ví dụ:

- Người dùng Internet có thể truy cập endpoint nào và có thể thực hiện hành động nào?
- Một người dùng thông thường có thể truy cập dữ liệu của tenant khác không?
- API có thực thi đúng authorization ở cấp object, function và field không?
- Một workload bị xâm nhập có thể truy cập secret, database hoặc control plane nào?
- Ranh giới giữa mạng public, application, data và management có được thực thi không?
- Quy trình CI/CD hoặc dependency có cho phép thay đổi artifact ngoài kiểm soát không?
- Các kiểm soát logging, alerting và response có phát hiện được hành vi kiểm thử không?

Mục tiêu phải đo được và gắn với tài sản. Tránh mục tiêu mơ hồ như “kiểm tra toàn bộ hệ thống có an toàn không”. Nên xác định phạm vi, loại kiểm thử, điều kiện thành công, bằng chứng cần thu và giới hạn tác động.

## 4. Ủy quyền, phạm vi và Rules of Engagement

Đây là điều kiện bắt buộc trước mọi hoạt động kiểm thử chủ động. Tài liệu ủy quyền và ROE cần được chủ sở hữu hệ thống, đơn vị vận hành và bên kiểm thử thống nhất.

### 4.1 Thông tin tối thiểu của phạm vi

- Tên dự án, mục tiêu, người phê duyệt và đầu mối liên lạc.
- Domain, IP range, ứng dụng, API, cloud account, subscription, project, cluster hoặc môi trường được phép kiểm thử.
- Tài sản thuộc bên thứ ba, SaaS, nhà cung cấp hoặc đối tác có được phép kiểm thử hay không.
- Thành phần nằm ngoài phạm vi (out of scope), kể cả hệ thống dùng chung và hạ tầng quản lý.
- Loại kiểm thử được phép: external, internal, authenticated, unauthenticated, API, web, cloud, mobile hoặc network.
- Khoảng thời gian, múi giờ, cửa sổ thay đổi và giới hạn tốc độ.
- Tài khoản thử nghiệm, role, tenant và dữ liệu giả được cung cấp.
- Cơ chế lưu trữ bằng chứng, xử lý dữ liệu nhạy cảm và thời hạn xóa.
- Quy tắc liên lạc, escalation, tiêu chí dừng và quy trình xử lý sự cố.

### 4.2 Rules of Engagement

ROE mô tả cách kiểm thử được tiến hành để tránh gây gián đoạn hoặc vượt quyền. Cần nêu rõ:

1. Hoạt động được phép và hoạt động bị cấm.
2. Mức độ chủ động, giới hạn concurrency, request rate và thời lượng.
3. Có cho phép kiểm thử xác thực, phân quyền, upload, SSRF, injection hoặc privilege boundary không.
4. Có cho phép kiểm thử khai thác đến mức chứng minh quyền truy cập hay chỉ xác minh dấu hiệu an toàn.
5. Không thực hiện destructive test, denial of service, xóa dữ liệu, mã hóa dữ liệu, persistence hoặc exfiltration dữ liệu thật nếu không có phê duyệt riêng và phương án bảo vệ.
6. Cách sử dụng tài khoản thử nghiệm, secret, token và dữ liệu test.
7. Kênh liên lạc khi phát hiện critical finding hoặc có dấu hiệu ảnh hưởng dịch vụ.
8. Điều kiện tạm dừng, rollback và người có quyền ra quyết định.

### 4.3 Xác định bên có quyền cho phép

Quyền truy cập vào một hệ thống không đồng nghĩa có quyền kiểm thử hệ thống đó. Cần xác nhận quyền từ chủ sở hữu tài sản hoặc người đại diện có thẩm quyền. Nếu mục tiêu nằm trên cloud/SaaS hoặc thuộc nhà cung cấp, phải kiểm tra điều khoản và chính sách kiểm thử của nhà cung cấp; không mặc định hợp đồng sử dụng dịch vụ cho phép pentest.

Không kiểm thử hệ thống bên thứ ba chỉ vì nó xuất hiện trong DNS, certificate, network route hoặc attack path. Chỉ kiểm tra phần thuộc phạm vi được ủy quyền và phối hợp với chủ sở hữu liên quan.

## 5. Chuẩn bị trước khi kiểm thử

Chuẩn bị tốt giúp giảm false positive, giảm tác động và tăng chất lượng bằng chứng:

1. Đọc mục tiêu, scope, ROE và xác nhận người liên hệ trực ca.
2. Đối chiếu scope với asset inventory, service catalog, DNS, network và cloud resource.
3. Xác định môi trường production, staging, test và các dependency dùng chung.
4. Xác minh tài khoản, role, tenant và dữ liệu thử nghiệm đã được cấp đúng quyền.
5. Xác định cửa sổ bảo trì, baseline hiệu năng và chỉ số cần giám sát.
6. Chuẩn bị kế hoạch dừng và rollback nếu có lỗi hoặc tác động ngoài dự kiến.
7. Đồng bộ thời gian của công cụ và hệ thống để đối chiếu log.
8. Chuẩn bị nơi lưu bằng chứng có kiểm soát truy cập, mã hóa và retention rõ ràng.
9. Kiểm tra công cụ, phiên bản, cấu hình và nguồn scan; loại bỏ target ngoài scope.
10. Gửi thông báo cần thiết cho SOC, NOC, service owner hoặc đội hỗ trợ theo thỏa thuận.

Không dùng dữ liệu production làm dữ liệu thử nếu có thể tạo dữ liệu giả. Nếu cần kiểm tra hành vi trên dữ liệu thật, phải xác định cách giảm thiểu, giới hạn bản ghi và người phê duyệt.

## 6. Phương pháp và các giai đoạn pentest

Một quy trình pentest thường gồm các giai đoạn sau. Tùy loại mục tiêu, một số giai đoạn có thể lặp lại hoặc không áp dụng.

### 6.1 Reconnaissance trong phạm vi

Thu thập thông tin về tài sản và điểm vào được phép: domain, endpoint, ứng dụng, API, cổng, dịch vụ, certificate, phiên bản công khai và công nghệ liên quan. Phân biệt dữ liệu công khai, dữ liệu do khách hàng cung cấp và dữ liệu thu được từ kiểm thử chủ động.

Mục tiêu là hiểu bề mặt kiểm thử, không mở rộng sang tài sản không được ủy quyền. Nếu phát hiện domain hoặc IP có vẻ liên quan nhưng không nằm trong scope, ghi nhận và hỏi người phê duyệt trước khi tương tác.

### 6.2 Mapping và enumeration

Lập bản đồ route, API, method, role, tenant, chức năng, network segment, service identity và quan hệ phụ thuộc. Với ứng dụng, ghi lại luồng đăng nhập, session, upload/download, webhook, callback và chức năng quản trị. Với cloud, xem resource, role, policy và đường kết nối trong phạm vi được phép.

Enumeration cần có giới hạn. Không tạo lượng request lớn hoặc dò tìm tài nguyên không giới hạn. Dùng danh sách endpoint được phê duyệt, tài khoản test và rate limit.

### 6.3 Phân tích lỗ hổng

Đối chiếu phiên bản, cấu hình, input handling, authentication, authorization, crypto, session, dependency và trust boundary. Kết hợp kết quả scanner với kiểm tra thủ công để xác định điều kiện thực tế. Một banner phiên bản hoặc thông báo lỗi đơn lẻ không đủ chứng minh có thể khai thác.

### 6.4 Xác minh khai thác có kiểm soát

Khi ROE cho phép, dùng kiểm thử tối thiểu để xác nhận lỗ hổng. Ưu tiên bằng chứng không phá hủy, dữ liệu giả và tài khoản test. Mức chứng minh phải dừng ở điểm đủ để xác nhận tác động, không tiếp tục mở rộng quyền hoặc truy cập dữ liệu ngoài nhu cầu.

Ví dụ về bằng chứng an toàn:

- Xác nhận một endpoint trả về object test không thuộc principal hiện tại, không truy xuất hồ sơ khách hàng thật.
- Chứng minh role test có thể gọi một hành động quản trị bằng tài nguyên giả, không thay đổi cấu hình production.
- Xác minh một network boundary cho phép kết nối tới service test, không quét lan sang subnet ngoài scope.
- Dùng marker vô hại để chứng minh khả năng xử lý input, không thực thi hành động phá hoại.

### 6.5 Đánh giá tác động và phạm vi lan rộng

Xác định quyền đạt được, loại dữ liệu có thể truy cập, tài sản phụ thuộc và khả năng pivot. Chỉ kiểm tra quan hệ tiếp theo nếu đã được cho phép. Không tự động coi quyền trên một host là quyền trên toàn bộ mạng hoặc cloud account.

### 6.6 Báo cáo và retest

Tổng hợp finding, bằng chứng, điều kiện khai thác, tác động, mức độ tin cậy, khuyến nghị và ưu tiên. Sau khi đội phụ trách khắc phục, kiểm tra lại đúng điều kiện ban đầu và các đường bypass liên quan.

~~~mermaid
flowchart TD
    A[Authorization và ROE] --> B[Scope validation]
    B --> C[Recon và mapping]
    C --> D[Phân tích điểm yếu]
    D --> E{Có thể xác minh an toàn?}
    E -- Có --> F[Controlled validation]
    E -- Không --> G[Ghi nhận giới hạn và bằng chứng thay thế]
    F --> H[Đánh giá impact và attack path]
    G --> H
    H --> I[Report và remediation]
    I --> J[Retest và close]
~~~

## 7. Kiểm thử theo lớp của attack surface

### 7.1 Ứng dụng web

- Xác minh authentication, session lifecycle, logout, timeout và cơ chế reset.
- Kiểm tra authorization ở cấp function, object, field và tenant bằng tài khoản test có role khác nhau.
- Kiểm tra input validation, output encoding, upload/download và xử lý lỗi.
- Xem xét CSRF, CORS, cache, redirect, SSRF và business logic theo scope.
- Kiểm tra endpoint debug, admin, health và API version cũ.
- Xác minh dữ liệu trả về có đúng mức tối thiểu và không lộ secret.

### 7.2 API và microservices

- Lập danh sách route, method, version và consumer.
- Kiểm tra token audience, issuer, scope, expiry và cơ chế thu hồi.
- Xác minh object-level và function-level authorization.
- Kiểm tra rate limit, quota, pagination, batch operation và giới hạn tài nguyên.
- Đánh giá webhook, callback, signature validation và replay protection.
- Xác minh service-to-service identity, mTLS và quyền của workload.
- Kiểm tra schema validation và xử lý dữ liệu không tin cậy.

### 7.3 Mạng và hạ tầng

- Kiểm tra khả năng tiếp cận các listener trong scope từ những trust zone được xác định.
- Đối chiếu firewall, security group, route, network ACL và NetworkPolicy.
- Xác minh phân đoạn giữa public ingress, application, data và management plane.
- Kiểm tra dịch vụ quản trị và cổng không cần thiết theo ROE.
- Đánh giá cấu hình TLS, protocol version và chứng thư.
- Xác minh không có đường truy cập ngoài dự kiến qua IPv6, VPN, bastion hoặc interface phụ.

### 7.4 Cloud và control plane

- Kiểm tra IAM role, trust policy, federation và workload identity.
- Đánh giá quyền quá rộng, cross-account trust và quyền assume role.
- Kiểm tra storage exposure, snapshot, backup và secret access.
- Đánh giá public endpoint, load balancer, serverless trigger và metadata access theo phương pháp được phê duyệt.
- Xác minh audit logging, organization policy và khả năng phát hiện thay đổi.
- Không thử xóa resource, thay policy production hoặc tạo persistence nếu không có phê duyệt riêng.

### 7.5 Danh tính và quyền truy cập

- Kiểm tra MFA, password reset, account recovery và enrollment.
- Đánh giá session, refresh token, API key và service account.
- Kiểm tra phân tách nhiệm vụ, role assignment và deprovisioning.
- Xác minh quyền của user thường, operator, administrator và workload.
- Chỉ dùng tài khoản thử nghiệm; không thử credential stuffing hoặc password spraying trên người dùng thật nếu không có kế hoạch và phê duyệt riêng.

### 7.6 Chuỗi cung ứng và CI/CD

- Kiểm tra quyền truy cập repository, artifact registry, build runner và deployment environment.
- Xác minh bảo vệ branch, review, signing và provenance của artifact.
- Kiểm tra secret exposure bằng dữ liệu test hoặc công cụ được phê duyệt.
- Đánh giá quyền pipeline tới cloud và production.
- Xác minh dependency và image được pin, cập nhật và kiểm tra nguồn gốc.
- Không thay đổi pipeline hoặc phát hành artifact vào production trong quá trình kiểm thử nếu không nằm trong ROE.

## 8. Bằng chứng và mức độ chứng minh

Bằng chứng phải đủ để người khác tái kiểm tra nhưng không gây thêm rủi ro. Mỗi finding nên lưu:

- Mã finding và tài sản liên quan.
- Thời điểm, múi giờ, tester và môi trường.
- Endpoint, request/response đã được khử nhạy cảm hoặc cấu hình liên quan.
- Tài khoản/role test sử dụng, không lưu mật khẩu hoặc token bí mật.
- Điều kiện tiền đề, các bước ở mức cần thiết để tái hiện trong scope.
- Kết quả mong đợi và kết quả quan sát.
- Ảnh chụp hoặc log có che dữ liệu nhạy cảm.
- Mức độ tin cậy và giới hạn kiểm thử.
- Liên kết tới asset inventory, business service và attack path.

Không thu thập nhiều dữ liệu hơn cần thiết để chứng minh. Nếu phát hiện dữ liệu thật không thuộc tài khoản test, dừng truy cập, không tải xuống hoặc sao chép; ghi nhận tối thiểu metadata cần thiết và thông báo theo ROE.

### Phân biệt finding đã xác minh và giả thuyết

| Trạng thái | Ý nghĩa | Cách báo cáo |
|---|---|---|
| Confirmed | Có bằng chứng trực tiếp trong scope chứng minh điều kiện và tác động. | Nêu bằng chứng, điều kiện và mức ảnh hưởng. |
| Likely | Có nhiều dấu hiệu phù hợp nhưng chưa thể kiểm chứng an toàn hoặc đủ quyền. | Nêu giả định và phần chưa xác minh. |
| Potential | Scanner hoặc review phát hiện dấu hiệu nhưng chưa xác nhận điều kiện. | Ghi rõ cần validation bổ sung. |
| Not reproducible | Không tái hiện được trong điều kiện kiểm thử hiện tại. | Không kết luận chắc chắn không có lỗ hổng; nêu giới hạn. |
| False positive | Bằng chứng cho thấy finding không đúng với tài sản/phiên bản/điều kiện. | Giải thích căn cứ loại trừ và giữ lịch sử. |

## 9. An toàn vận hành trong khi kiểm thử

Pentest có thể tạo tải, kích hoạt cảnh báo, làm thay đổi trạng thái hoặc chạm tới dữ liệu nhạy cảm. Các nguyên tắc sau giúp giảm rủi ro:

- Chỉ tương tác với tài sản và thời gian được ủy quyền.
- Dùng rate limit, concurrency và timeout phù hợp; tăng tải từ từ nếu được cho phép.
- Tránh kiểm thử DoS, stress, destructive payload và hành động làm gián đoạn.
- Dùng tài khoản, tenant, record và file test; không dùng danh tính hoặc dữ liệu khách hàng thật.
- Không đọc, tải xuống hoặc sao chép dữ liệu ngoài mục tiêu tối thiểu đã được phê duyệt.
- Không cài persistence, backdoor, scheduled task hoặc tài khoản mới để duy trì truy cập.
- Không thay đổi firewall, IAM, DNS, database hoặc cấu hình production ngoài phạm vi.
- Theo dõi health, latency, error rate và cảnh báo trong suốt cửa sổ kiểm thử.
- Dừng ngay khi có dấu hiệu ảnh hưởng availability, integrity hoặc dữ liệu ngoài dự kiến.
- Thông báo đầu mối và lưu lại thời điểm dừng cùng lý do.

Nếu phát hiện sự cố đang diễn ra hoặc dấu hiệu xâm nhập thật, không tự ý mở rộng kiểm thử. Bảo toàn bằng chứng tối thiểu và chuyển sang quy trình incident response theo hướng dẫn của tổ chức.

## 10. Báo cáo penetration test

Báo cáo cần phục vụ cả đội kỹ thuật lẫn người ra quyết định. Cấu trúc đề xuất:

1. **Executive summary:** mục tiêu, phạm vi, thời gian, kết luận chính và rủi ro nổi bật.
2. **Scope and ROE:** tài sản được kiểm thử, loại kiểm thử, giới hạn và ngoại lệ.
3. **Methodology:** phương pháp, công cụ ở mức khái quát, nguồn dữ liệu và giới hạn.
4. **Overall results:** số finding theo mức độ và trạng thái xác minh.
5. **Attack path:** chuỗi điểm yếu, quyền, trust boundary và tài sản đích đã được xác minh.
6. **Detailed findings:** mô tả, asset, điều kiện, bằng chứng, impact, likelihood và mức độ tin cậy.
7. **Business impact:** dịch vụ, dữ liệu, khách hàng, vận hành và phạm vi ảnh hưởng.
8. **Recommendations:** biện pháp khắc phục ưu tiên, owner đề xuất và tiêu chí hoàn tất.
9. **Positive observations:** kiểm soát hoạt động tốt hoặc điểm đã được bảo vệ.
10. **Limitations:** tài sản không kiểm thử, quyền không có, thời gian và giả định.
11. **Appendix:** timeline, evidence index, test account class và thuật ngữ.

### Mẫu cấu trúc một finding

| Trường | Nội dung |
|---|---|
| Finding ID / Title | Mã và tên ngắn, dễ tra cứu. |
| Asset / Service | Asset ID, endpoint, môi trường và business service. |
| Severity | Mức kỹ thuật và phương pháp đánh giá. |
| Business impact | Hậu quả thực tế hoặc kịch bản có cơ sở. |
| Preconditions | Quyền, cấu hình và điều kiện cần có. |
| Evidence | Request/response đã khử nhạy cảm, log, ảnh hoặc config. |
| Attack path | Điểm vào, bước chuyển quyền và tài sản đích. |
| Recommendation | Cách khắc phục ở nguyên nhân gốc và kiểm soát bù trừ. |
| Retest criteria | Kết quả cụ thể cần đạt để xác nhận đã xử lý. |

Không dùng ảnh chụp hoặc payload chứa bí mật trong báo cáo. Lưu bằng chứng đầy đủ trong kho được kiểm soát và chỉ đưa bản đã khử nhạy cảm vào báo cáo phân phối rộng.

## 11. Ưu tiên khắc phục

Ưu tiên dựa trên nhiều yếu tố:

- Mức nghiêm trọng kỹ thuật và độ tin cậy của finding.
- Khả năng khai thác, exploit công khai và dấu hiệu khai thác thực tế.
- Exposure từ Internet, partner, user zone hoặc management plane.
- Business criticality, độ nhạy cảm dữ liệu và quyền đạt được.
- Blast radius, tenant và dependency.
- Hiệu quả của compensating controls đã được xác minh.
- Thời gian khắc phục, khả năng rollback và cửa sổ rủi ro.

Một lỗ hổng có thể khai thác từ Internet trên dịch vụ xác thực hoặc API dữ liệu khách hàng thường cần ưu tiên hơn một finding cùng severity trên tài sản test cô lập. Tuy nhiên, không hạ mức chỉ vì nhãn môi trường; cần xác minh tài sản không chứa secret, dữ liệu thật hoặc quyền production.

Khi chưa thể khắc phục ngay, ghi nhận mitigation tạm thời, owner, approver, thời hạn và điều kiện review. Risk acceptance phải có giới hạn thời gian và được phê duyệt theo chính sách tổ chức.

## 12. Retest và xác minh khắc phục

Retest xác nhận remediation thực sự loại bỏ nguyên nhân và không tạo bypass mới:

1. Đối chiếu finding gốc, asset, version và điều kiện tái hiện.
2. Xác nhận thay đổi đã triển khai đúng môi trường và đúng phạm vi.
3. Lặp lại test case gốc với cùng role, tenant và điều kiện.
4. Kiểm tra negative case để xác minh truy cập trái phép bị từ chối.
5. Kiểm tra đường bypass hoặc endpoint/phiên bản tương tự trong scope.
6. Xác minh chức năng hợp lệ vẫn hoạt động và không gây regression.
7. Lưu bằng chứng trước/sau, phiên bản cấu hình và thời điểm retest.
8. Cập nhật finding: fixed, partially fixed, not fixed, accepted hoặc unable to retest.

Không đóng finding chỉ vì ticket đã hoàn tất hoặc package version đã đổi. Cần xác minh hành vi và điều kiện lỗ hổng. Nếu không thể retest, ghi rõ lý do và trạng thái chưa xác minh.

## 13. Cleanup và kết thúc engagement

Trước khi kết thúc, đối chiếu các tài nguyên do tester tạo hoặc thay đổi:

- Xóa tài khoản, token, key, file, marker và dữ liệu test đã được phép tạo.
- Thu hồi credential test và xác nhận quyền đã được thu hồi.
- Xóa allowlist, firewall exception hoặc cấu hình tạm do engagement tạo nếu có.
- Dừng agent hoặc service kiểm thử theo kế hoạch đã phê duyệt.
- Xác minh không còn session, job hoặc process thử nghiệm ngoài dự kiến.
- Bàn giao evidence, báo cáo, timeline và danh sách finding cho owner.
- Xác nhận dữ liệu kiểm thử được lưu hoặc xóa theo retention đã thỏa thuận.
- Ghi nhận sự cố, gián đoạn hoặc sai lệch ROE nếu có.

Cleanup phải có bằng chứng. Không xóa log hoặc dấu vết hệ thống để “dọn sạch” hoạt động kiểm thử; audit log thuộc hệ thống vận hành cần được giữ theo chính sách.

## 14. Ví dụ thực tế: kiểm thử authorization của API

Một API quản lý đơn hàng cung cấp dữ liệu theo order ID. Mục tiêu là xác minh người dùng không thể đọc hoặc sửa đơn hàng thuộc tài khoản khác.

Kế hoạch an toàn:

1. Owner cấp hai tài khoản test và các đơn hàng giả thuộc hai tài khoản.
2. ROE cho phép kiểm tra object-level authorization trên môi trường staging, không dùng dữ liệu khách hàng thật.
3. Tester đăng nhập bằng tài khoản A và truy cập đơn hàng test của A để tạo baseline hợp lệ.
4. Dùng phiên của A thử truy cập object test thuộc B trong phạm vi cho phép.
5. Ghi lại response đã khử nhạy cảm và xác nhận server từ chối hoặc trả dữ liệu ngoài quyền.
6. Nếu phát hiện truy cập chéo, dừng ở object giả, không enumerate ID khác và không tải dữ liệu thật.
7. Đánh giá API route, role, tenant context và kiểm tra authorization phía server.
8. Đề xuất kiểm tra quyền trên từng request, không dựa vào ID khó đoán hoặc ẩn nút giao diện.
9. Retest với cả positive case của A và negative case của A truy cập đơn hàng B.

Kết quả tốt là server chỉ trả dữ liệu trong phạm vi principal được phép; thay đổi ID hoặc bỏ qua giao diện không làm vượt quyền. Bằng chứng phải thể hiện điều kiện và hành vi mà không tiết lộ dữ liệu thật.

## 15. Ví dụ thực tế: kiểm thử phân đoạn mạng

Một ứng dụng được thiết kế theo ba vùng: public ingress, application và database. Mục tiêu là xác minh chỉ workload ứng dụng được phép kết nối database.

- Xác định subnet, security group, route, network policy và listener trong scope.
- Dùng điểm kiểm thử được phê duyệt ở public ingress và application zone.
- Xác minh luồng hợp lệ từ application workload tới database hoạt động.
- Xác minh nguồn không được phép không thể thiết lập kết nối tới database.
- Đối chiếu kết quả với firewall log và flow log.
- Không quét hoặc thử kết nối sang subnet khác ngoài scope.
- Nếu phát hiện đường truy cập ngoài dự kiến, ghi source, destination, protocol, thời gian và rule liên quan; không thực hiện hành động phá hoại.

Kết quả cần nối với trust boundary và owner của từng vùng. Một firewall rule có vẻ đúng trên tài liệu chưa đủ; cần xác minh hành vi mạng thực tế từ các điểm đại diện.

## 16. Sai lầm thường gặp

| Sai lầm | Vì sao nguy hiểm | Cách cải thiện |
|---|---|---|
| Bắt đầu khi chưa có ủy quyền rõ | Có thể vượt quyền hoặc vi phạm hợp đồng. | Xác nhận owner, scope, ROE và quyền kiểm thử bằng văn bản. |
| Chỉ dựa vào scanner | Có thể bỏ sót logic nghiệp vụ hoặc tạo false positive. | Kết hợp scanner, review thủ công và validation có kiểm soát. |
| Không kiểm tra out of scope | Có thể tác động vendor, tenant hoặc hạ tầng dùng chung. | Đối chiếu từng target với danh sách được phê duyệt. |
| Thử khai thác đến mức tối đa | Có thể làm hỏng dữ liệu hoặc dịch vụ. | Dùng proof tối thiểu và tiêu chí dừng rõ ràng. |
| Dùng dữ liệu thật để chứng minh | Tăng nguy cơ lộ dữ liệu và vi phạm quyền riêng tư. | Dùng tài khoản, tenant và dữ liệu giả. |
| Không ghi giới hạn kiểm thử | Người đọc có thể hiểu nhầm rằng toàn bộ hệ thống đã được kiểm tra. | Ghi rõ coverage, ngoại lệ và phần chưa xác minh. |
| Chỉ báo cáo CVSS | Không giải thích được hậu quả đối với dịch vụ và tổ chức. | Nối finding với asset, business impact và attack path. |
| Không cleanup | Credential hoặc cấu hình thử nghiệm có thể trở thành điểm yếu mới. | Đối chiếu tài nguyên, thu hồi quyền và lưu bằng chứng cleanup. |
| Đóng finding mà không retest | Nguyên nhân có thể còn tồn tại hoặc có bypass. | Retest positive/negative và kiểm tra regression. |

## 17. Checklist penetration test

### Trước kiểm thử

- [ ] Có ủy quyền từ chủ sở hữu có thẩm quyền.
- [ ] Scope, out of scope, ROE, thời gian và giới hạn tốc độ đã được thống nhất.
- [ ] Đã kiểm tra quyền kiểm thử đối với cloud, SaaS, vendor và bên thứ ba.
- [ ] Có đầu mối liên lạc, escalation, tiêu chí dừng và rollback.
- [ ] Tài khoản, tenant, dữ liệu test và công cụ đã được xác minh.
- [ ] Có baseline vận hành, nơi lưu evidence và quy tắc xử lý dữ liệu.

### Trong kiểm thử

- [ ] Chỉ tương tác với tài sản thuộc scope.
- [ ] Recon, enumeration và validation tuân thủ giới hạn ROE.
- [ ] Dùng proof tối thiểu, không phá hủy và không thu thập dữ liệu thừa.
- [ ] Theo dõi health, log và cảnh báo trong cửa sổ kiểm thử.
- [ ] Ghi timestamp, điều kiện, kết quả và mức tin cậy của từng finding.
- [ ] Dừng và thông báo khi có tác động ngoài dự kiến hoặc phát hiện ngoài scope.

### Sau kiểm thử

- [ ] Báo cáo có executive summary, scope, methodology, findings và limitations.
- [ ] Finding nối với asset, service, owner, data flow và attack path.
- [ ] Khuyến nghị có nguyên nhân gốc, mức ưu tiên và retest criteria.
- [ ] Credential, marker và cấu hình tạm đã được cleanup hoặc có ngoại lệ được phê duyệt.
- [ ] Evidence được bảo vệ, khử nhạy cảm và lưu theo retention.
- [ ] Retest được thực hiện và finding được cập nhật đúng trạng thái.

## 18. Tự kiểm tra

**Tình huống 1:** Một subdomain xuất hiện trong certificate transparency nhưng không nằm trong scope pentest. Tester có thể tự động scan subdomain đó không?

**Gợi ý trả lời:** Không. Đây là tín hiệu cần ghi nhận và chuyển cho owner/Prime hoặc người phê duyệt để xác minh scope. Chỉ kiểm thử sau khi có ủy quyền bổ sung rõ ràng.

**Tình huống 2:** Tester phát hiện API trả về một bản ghi khách hàng thật ngoài tài khoản test. Nên tiếp tục enumerate để xác định quy mô không?

**Gợi ý trả lời:** Không. Dừng truy cập dữ liệu, không tải xuống hoặc sao chép thêm; giữ bằng chứng tối thiểu đã được phép, thông báo theo ROE và chờ hướng dẫn từ người có thẩm quyền.

**Tình huống 3:** Đội phát triển báo đã sửa lỗ hổng và đóng ticket. Có thể đóng finding pentest ngay không?

**Gợi ý trả lời:** Chưa. Cần retest điều kiện gốc, kiểm tra negative case và regression, xác minh đúng môi trường/phiên bản, lưu bằng chứng. Nếu không thể retest, giữ trạng thái chưa xác minh và nêu rõ giới hạn.

**Bài tập áp dụng:** Chọn một API hoặc ứng dụng staging do tổ chức kiểm soát. Viết scope và ROE ngắn, xác định hai role test, dữ liệu giả, điểm vào và trust boundary. Lập ít nhất năm test case gồm authentication, object authorization, input validation, rate limit và logging. Với mỗi test, ghi bước xác minh an toàn, bằng chứng tối thiểu, tiêu chí dừng và retest criteria. Không thực hiện kiểm thử ngoài môi trường được ủy quyền.

## Kết luận

Penetration test giúp xác minh có kiểm soát liệu điểm yếu trên bề mặt tấn công có thể trở thành đường khai thác thực tế hay không. Chất lượng pentest phụ thuộc vào ủy quyền, scope, ROE, bằng chứng, giới hạn tác động và khả năng nối finding với tài sản, dịch vụ, dữ liệu cùng attack path. Kiểm thử phải dùng proof tối thiểu, bảo vệ dữ liệu, cleanup có kiểm chứng và retest sau khắc phục. Một báo cáo tốt không chỉ liệt kê lỗ hổng mà còn giải thích rủi ro, giới hạn và hành động cần thiết để giảm bề mặt tấn công.
