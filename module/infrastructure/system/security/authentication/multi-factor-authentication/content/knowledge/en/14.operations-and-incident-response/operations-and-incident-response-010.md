# Ứng phó sự cố diện rộng và truy cập khẩn cấp có kiểm soát

> **Chương:** Vận hành và ứng phó sự cố  
> **Phạm vi:** Xác thực đa yếu tố (MFA) và vận hành truy cập

## 1. Mục tiêu

MFA là một thành phần quan trọng trong chuỗi xác thực. Khi dịch vụ MFA, hệ thống định danh hoặc một dependency liên quan bị gián đoạn diện rộng, người dùng có thể không đăng nhập được; đội vận hành cũng có thể mất quyền truy cập vào hệ thống cần thiết để khôi phục dịch vụ. Nếu phản ứng bằng cách tắt MFA trên diện rộng hoặc tạo tài khoản đặc quyền tùy tiện, tổ chức có thể biến sự cố sẵn sàng thành sự cố bảo mật.

Bài học này trình bày cách tổ chức ứng phó khi MFA hoặc nền tảng xác thực gặp sự cố, đồng thời duy trì một cơ chế truy cập khẩn cấp được chuẩn bị trước, giới hạn quyền, có phê duyệt, thời hạn, giám sát và kiểm toán. Các nguyên tắc được trình bày ở mức dùng chung, không phụ thuộc quốc gia, ngôn ngữ, nhà cung cấp hay một sản phẩm cụ thể.

Sau bài học, người học có thể:

- Nhận biết và phân loại sự cố ảnh hưởng tới MFA, identity provider và luồng xác thực;
- Đánh giá tác động tới người dùng, quản trị viên, hệ thống trọng yếu và hoạt động khôi phục;
- Tổ chức Incident Command và phân chia workstream;
- Phân biệt outage với dấu hiệu compromise hoặc abuse;
- Xác định điều kiện kích hoạt truy cập khẩn cấp;
- Thiết kế break-glass access theo least privilege, dual control và time-bound access;
- Bảo vệ thông tin xác thực khẩn cấp và ghi nhận mọi lần sử dụng;
- Khôi phục MFA theo từng giai đoạn, xác minh và thu hồi quyền tạm thời;
- Truyền thông rõ ràng mà không tiết lộ bí mật hoặc hứa ETA thiếu căn cứ;
- Thu thập evidence, kiểm toán và cải tiến sau sự cố.

## 2. Các khái niệm cần phân biệt

| Khái niệm | Ý nghĩa |
| --- | --- |
| MFA | Xác thực bằng ít nhất hai yếu tố thuộc các nhóm khác nhau, theo chính sách của hệ thống |
| Identity provider (IdP) | Thành phần cung cấp hoặc điều phối danh tính và xác thực |
| Authenticator | Thiết bị, ứng dụng hoặc phương tiện tạo/giữ bằng chứng xác thực |
| Authentication dependency | Dịch vụ hoặc thành phần mà luồng xác thực cần tới, ví dụ directory, network, time service, challenge delivery hoặc key service |
| Break-glass access | Cơ chế truy cập khẩn cấp được chuẩn bị trước để duy trì một số hoạt động thiết yếu khi luồng thông thường không dùng được |
| Emergency account | Danh tính chuyên biệt được quản lý trước cho mục đích khẩn cấp |
| Just-in-time privilege | Quyền đặc biệt chỉ được cấp khi cần và trong khoảng thời gian giới hạn |
| Dual control | Một hành động nhạy cảm cần ít nhất hai người độc lập tham gia theo vai trò được phân định |
| Recovery | Khôi phục dịch vụ và kiểm soát xác thực về trạng thái an toàn đã xác minh |

### 2.1. MFA không phải một dịch vụ đơn lẻ

Luồng xác thực có thể gồm client, ứng dụng, IdP, directory, authenticator, challenge service, network, time synchronization, key management, policy engine và hệ thống logging. Một lỗi ở bất kỳ thành phần thiết yếu nào cũng có thể làm MFA thất bại.

### 2.2. Break-glass không phải tài khoản quản trị dự phòng tùy tiện

Break-glass là một quy trình được thiết kế, kiểm thử và kiểm soát trước. Nó có mục đích, phạm vi, người được phép sử dụng, cách phê duyệt, thời hạn, giám sát và thủ tục thu hồi rõ ràng.

### 2.3. Outage không tự động có nghĩa là nên bỏ MFA

Sự cố sẵn sàng cần được xử lý cùng các kiểm soát bảo mật. Chỉ sử dụng cơ chế thay thế đã được đánh giá và phê duyệt; không hạ chính sách xác thực diện rộng chỉ để khôi phục tiện lợi.

## 3. Kịch bản tổng quan

Tổ chức giả lập Northstar đang sử dụng một nền tảng định danh tập trung cho nhân viên và quản trị viên. MFA challenge không hoàn tất tại nhiều khu vực. Một số người dùng không thể đăng nhập, trong khi một số quản trị viên đang trực cũng không thể truy cập console vận hành. Monitoring cho thấy lỗi xác thực tăng, nhưng ban đầu chưa rõ nguyên nhân là outage, lỗi kết nối hay một hoạt động tấn công.

Đội ứng phó cần đồng thời:

1. Xác định phạm vi và tác động;
2. Bảo vệ các phiên và tài khoản đặc quyền;
3. Duy trì khả năng thực hiện những thao tác khôi phục thực sự cần thiết;
4. Khôi phục luồng MFA thông thường;
5. Thu hồi mọi quyền khẩn cấp sau khi không còn cần;
6. Lưu evidence và kiểm tra khả năng tái diễn.

### 3.1. Dữ liệu ban đầu giả lập

| Tín hiệu | Quan sát lúc 09:00 UTC |
| --- | --- |
| MFA challenge completion | Giảm mạnh ở nhiều khu vực |
| Authentication failures | Tăng cao hơn baseline |
| Primary IdP health | Một số endpoint trả lỗi hoặc timeout |
| Directory | Chưa có bằng chứng directory ngừng hoạt động |
| User reports | Nhiều nhóm người dùng không đăng nhập được |
| Privileged access | Một số quản trị viên trực không truy cập được console |
| Security signals | Chưa xác nhận compromise; cần tiếp tục kiểm tra |
| Break-glass readiness | Có danh mục tài khoản khẩn cấp đã đăng ký, cần xác minh trạng thái và dependency |

Các số liệu là dữ liệu mô phỏng. Không dùng chúng làm ngưỡng severity mặc định cho môi trường thật.

### 3.2. Những điều chưa biết

- Lỗi nằm ở IdP, MFA challenge service, network hay dependency khác;
- Tất cả khu vực có bị ảnh hưởng như nhau không;
- Có dấu hiệu credential theft, session abuse hoặc thay đổi policy trái phép không;
- Emergency accounts có còn hoạt động và được bảo vệ đúng quy trình không;
- Cần những thao tác quản trị nào để khôi phục;
- Khi nào luồng MFA thông thường có thể hoạt động ổn định trở lại.

## 4. Phát hiện và xác nhận sự cố

Không dựa vào một dashboard hoặc một report duy nhất. Đối chiếu nhiều nguồn có thể kiểm chứng.

### 4.1. Tín hiệu phát hiện

- Tỷ lệ MFA challenge timeout hoặc failure tăng bất thường;
- IdP health check hoặc authentication endpoint không phản hồi;
- Người dùng ở nhiều nhóm/khu vực báo không thể hoàn tất đăng nhập;
- Tỷ lệ enrollment, verification hoặc token validation lỗi tăng;
- Help desk nhận nhiều báo cáo cùng thời điểm;
- Quản trị viên không truy cập được hệ thống cần cho khôi phục;
- Authentication success hoặc emergency account activity có mẫu bất thường;
- Policy, factor enrollment hoặc recovery setting thay đổi ngoài kế hoạch.

### 4.2. Xác nhận bằng nguồn độc lập

Kiểm tra kết hợp:

- Synthetic sign-in bằng tài khoản thử nghiệm được phê duyệt;
- Health status của IdP và MFA components;
- Application/authentication logs;
- Network và dependency health;
- Báo cáo Help Desk;
- Kết quả từ các khu vực hoặc nhóm người dùng khác nhau;
- Security monitoring cho các sự kiện đáng ngờ.

Nếu telemetry bị stale hoặc mất một phần, đánh dấu dữ liệu là partial/unknown. Không coi không có alert là bằng chứng dịch vụ khỏe.

### 4.3. Phân biệt lỗi người dùng với lỗi diện rộng

Một người dùng mất thiết bị hoặc nhập sai yếu tố xác thực không đủ để kết luận MFA outage. Một outage diện rộng cần có bằng chứng về phạm vi, tỷ lệ lỗi, dependency hoặc nhiều nhóm người dùng bị ảnh hưởng.

## 5. Phân loại mức độ nghiêm trọng

Severity phải theo chính sách incident của tổ chức. Bảng sau là khung tham khảo để đánh giá tính sẵn sàng, bảo mật và khả năng khôi phục.

| Mức tham khảo | Tình huống điển hình | Phản ứng |
| --- | --- | --- |
| Critical | Nhiều nhóm không thể xác thực; hoạt động trọng yếu bị dừng; hoặc có dấu hiệu compromise ảnh hưởng trust boundary | Kích hoạt Incident Command, Security Lead và leadership; đánh giá break-glass có kiểm soát |
| High | Một nhóm/khu vực hoặc một luồng đặc quyền quan trọng bị ảnh hưởng đáng kể | Điều phối liên nhóm, ưu tiên khôi phục và theo dõi liên tục |
| Medium | Phạm vi giới hạn, còn phương án xác thực an toàn khác đã được phê duyệt | Xử lý theo incident process, theo dõi scope |
| Low | Ảnh hưởng nhỏ, không tác động đáng kể tới hoạt động trọng yếu | Xử lý theo quy trình vận hành thông thường |

### 5.1. Hai chiều tác động cần xem riêng

- **Availability:** người dùng hoặc quản trị viên không thể xác thực;
- **Security:** có khả năng kẻ tấn công lợi dụng outage, recovery flow, yếu tố dự phòng hoặc tài khoản khẩn cấp.

Một incident có thể vừa làm giảm availability vừa tăng security risk. Không hạ mức phản ứng bảo mật chỉ vì nguyên nhân ban đầu có vẻ là outage.

### 5.2. Severity cần được xem xét lại

Điều chỉnh severity khi có evidence mới về phạm vi, thời lượng, nhóm đặc quyền bị ảnh hưởng, tính toàn vẹn của tài khoản, session hoặc policy. Ghi lại mức trước/sau, người quyết định, lý do và timestamp.

## 6. Incident Command và phân vai

Một đầu mối chỉ huy thống nhất giúp đội vận hành không đưa ra các quyết định xung đột, đặc biệt khi phải cân bằng availability và security.

| Vai trò | Trách nhiệm |
| --- | --- |
| Incident Commander (IC) | Tuyên bố incident, đặt mục tiêu, điều phối, quyết định ưu tiên, escalation và nhịp cập nhật |
| IAM/MFA Technical Lead | Điều tra IdP, MFA flow, directory, authenticator và dependency |
| Security Lead | Đánh giá compromise, abuse, trust boundary, containment và evidence |
| Recovery/Operations Lead | Điều phối runbook khôi phục và thay đổi vận hành đã được phê duyệt |
| Break-glass Approver | Xác nhận điều kiện, phạm vi và thời hạn truy cập khẩn cấp theo policy |
| Communications Lead | Chuẩn bị thông tin cho người dùng, Help Desk, quản lý và nhóm liên quan |
| Scribe | Ghi timeline, action, decision, approvals và evidence reference |
| Business/Service Owner | Xác định quy trình trọng yếu và mức dịch vụ tối thiểu cần duy trì |

### 6.1. Phân tách trách nhiệm

IC điều phối tổng thể. Security Lead đánh giá rủi ro bảo mật. Break-glass Approver xác nhận quyền truy cập khẩn cấp theo thẩm quyền. Người thực hiện thao tác phải là người được cấp quyền hợp lệ. Scribe ghi lại sự kiện. Khi có thể, người phê duyệt và người thực hiện không nên là cùng một người.

### 6.2. Một kênh điều phối chính

Incident channel cần có:

- Incident ID và severity hiện tại;
- IC và role map;
- Link tới incident log;
- Known facts và unknowns;
- Trạng thái MFA/IdP theo từng khu vực;
- Break-glass status ở mức metadata, không chứa secret;
- Các action đang mở và owner;
- Next update time.

Không gửi mật khẩu, recovery code, private key, seed hoặc token vào chat, email hay incident document.

## 7. Đánh giá phạm vi và blast radius

Trước khi chọn phương án truy cập khẩn cấp, cần biết chính xác ai và hệ thống nào bị ảnh hưởng.

### 7.1. Phân nhóm phạm vi

- Người dùng phổ thông;
- Nhân viên vận hành;
- Quản trị viên hệ thống;
- Tài khoản dịch vụ/workload identity;
- Tài khoản khẩn cấp đã đăng ký;
- Hệ thống quản lý danh tính và MFA;
- Hệ thống cần thiết để khôi phục MFA;
- Hệ thống giám sát, logging và quản lý secrets.

### 7.2. Lập dependency map

Vẽ luồng từ người dùng tới IdP, MFA service, directory, network, time service, device/authenticator, policy engine và resource đích. Đánh dấu dependency dùng chung giữa luồng thông thường và luồng khẩn cấp.

### 7.3. Kiểm tra tính độc lập của phương án dự phòng

Một phương án không thực sự độc lập nếu nó vẫn cần chính IdP hoặc MFA service đang lỗi. Xác minh cả authentication path, network path, key storage, approval path và logging path. Nếu nhiều thành phần dự phòng cùng phụ thuộc một control plane, ghi nhận single point of failure đó.

### 7.4. Không mở rộng quyền theo suy đoán

Chỉ xác định những hệ thống và vai trò thực sự cần cho khôi phục. Không cấp quyền truy cập rộng chỉ vì chưa biết chính xác nguyên nhân.

## 8. Quyết định có cần truy cập khẩn cấp hay không

Break-glass chỉ nên được kích hoạt khi đồng thời thỏa các điều kiện:

1. Có incident đã được xác nhận và có Incident Commander;
2. Một hoạt động khôi phục hoặc bảo vệ thiết yếu bị chặn bởi authentication path thông thường;
3. Các phương án xác thực dự phòng thông thường đã được kiểm tra hoặc không khả dụng;
4. Tác vụ cần thực hiện có mục tiêu, phạm vi và người chịu trách nhiệm rõ;
5. Có người phê duyệt theo policy và cơ chế dual control phù hợp;
6. Emergency access path được chuẩn bị trước, độc lập với thành phần đang lỗi;
7. Có giám sát, logging, thời hạn và phương án thu hồi;
8. Rủi ro của việc không thực hiện được cân nhắc với rủi ro khi mở quyền.

### 8.1. Khi không nên kích hoạt

- Chỉ vì đăng nhập bất tiện hoặc chậm;
- Chưa xác nhận outage;
- Người yêu cầu không có nhiệm vụ khôi phục hợp lệ;
- Không xác định được target hoặc action;
- Không có cách giám sát hoặc audit tối thiểu;
- Phương án dự phòng phụ thuộc cùng thành phần đang lỗi;
- Có dấu hiệu compromise khiến emergency account hoặc trust path có thể đã bị lộ;
- Có thể chờ khôi phục luồng xác thực thông thường mà không gây impact không chấp nhận được.

### 8.2. Không biến ngoại lệ thành đường truy cập thường trực

Break-glass phải được giới hạn theo incident, người, target, privilege và thời gian. Khi điều kiện khẩn cấp kết thúc, quyền phải tự hết hạn hoặc được thu hồi và xác minh.

## 9. Nguyên tắc thiết kế break-glass

### 9.1. Least privilege

Chỉ cấp quyền tối thiểu để thực hiện mục tiêu đã phê duyệt. Ưu tiên quyền trên một resource hoặc một nhóm thao tác thay vì quyền quản trị toàn cục.

### 9.2. Named accountability

Mỗi người sử dụng có danh tính riêng hoặc được định danh rõ ràng. Tránh tài khoản dùng chung không thể quy trách nhiệm. Nếu một emergency identity có đặc tính dùng chung ở tầng kỹ thuật, từng người tham gia vẫn phải được xác thực, ghi nhận và gắn với phiên sử dụng.

### 9.3. Dual control

Các thao tác có impact cao cần hai người độc lập: một người yêu cầu/giải trình nhu cầu, một người phê duyệt theo thẩm quyền. Với hành động đặc biệt nhạy cảm, áp dụng thêm người quan sát hoặc verifier.

### 9.4. Time-bound access

Quyền có thời điểm bắt đầu và kết thúc. Dùng thời hạn ngắn nhất đủ cho mục tiêu; nếu cần gia hạn, phải đánh giá lại và ghi phê duyệt mới.

### 9.5. Independent authentication

Yếu tố hoặc đường xác thực khẩn cấp phải được thiết kế để không phụ thuộc vào chính thành phần đang lỗi. Tính độc lập cần được kiểm thử định kỳ; không suy ra từ tên gọi “backup”.

### 9.6. Monitored and auditable

Phiên truy cập phải có log, alert và evidence đủ để xác định ai truy cập, khi nào, vào đâu, thực hiện hành động gì và ai đã phê duyệt.

### 9.7. Pre-provisioned and tested

Emergency account và quy trình phải được tạo, kiểm kê, kiểm thử, bảo vệ và rà soát trước incident. Không tạo tài khoản đặc quyền tùy tiện trong lúc khẩn cấp.

## 10. Quản lý emergency account

### 10.1. Yêu cầu tối thiểu

- Có owner nghiệp vụ và owner kỹ thuật;
- Có mục đích, phạm vi và hệ thống đích rõ;
- Không dùng cho hoạt động thường ngày;
- Có authentication độc lập đã được đánh giá;
- Có credential custody an toàn;
- Có quy trình dual control;
- Có alert khi được sử dụng hoặc khi trạng thái thay đổi;
- Có logging và session accountability;
- Có expiry, rotation và periodic review;
- Có phương án thu hồi khi nghi ngờ bị lộ.

### 10.2. Bảo vệ credential

Credential khẩn cấp phải được lưu trong cơ chế custody được phê duyệt, với quyền truy cập giới hạn và audit. Nếu dùng cơ chế niêm phong vật lý hoặc số, việc mở phải được ghi nhận. Không lưu secret trong source code, ticket, chat, email, file chia sẻ không bảo vệ hoặc tài liệu đào tạo.

### 10.3. Không dựa vào một bí mật duy nhất

Một emergency path có thể cần nhiều lớp bảo vệ: định danh người dùng, xác thực độc lập, approval, scope restriction và session monitoring. Credential mạnh nhưng không có kiểm soát sử dụng vẫn tạo ra rủi ro.

### 10.4. Kiểm kê

Danh mục emergency accounts nên ghi metadata như account ID, owner, target scope, authentication dependency, last tested, last reviewed, custody status và rotation date. Không ghi secret hoặc recovery material vào inventory.

## 11. Quy trình kích hoạt truy cập khẩn cấp

Thực hiện theo runbook đã phê duyệt. Trình tự dưới đây là khung điều phối, không thay thế chính sách cấp quyền cụ thể của tổ chức.

1. IC xác nhận incident và nhu cầu truy cập khẩn cấp;
2. Requester mô tả mục tiêu, target, action dự kiến và thời gian cần;
3. Technical Lead xác nhận luồng thông thường đang bị chặn;
4. Security Lead đánh giá compromise indicators và rủi ro của fallback;
5. Break-glass Approver xác nhận điều kiện và phạm vi;
6. Một người thứ hai xác nhận theo dual-control policy;
7. Custodian cấp quyền/credential theo quy trình đã định;
8. Người thực hiện xác nhận danh tính và chỉ truy cập target được phép;
9. Monitoring/session recording được bật theo policy;
10. Scribe ghi approval reference, thời gian, scope và owner;
11. Người thực hiện chỉ làm các thao tác được duyệt;
12. Quyền hết hạn hoặc được thu hồi ngay khi mục tiêu hoàn thành;
13. Verifier xác nhận trạng thái quyền sau thu hồi;
14. Security và Service Owner review log, evidence và residual risk.

### 11.1. Dừng lại nếu có sai lệch

Nếu account, target, approver, thời hạn hoặc authentication path không khớp với request đã duyệt, không tiếp tục. Ghi sai lệch và yêu cầu xác minh lại.

### 11.2. Không dùng break-glass để mở rộng phạm vi điều tra

Truy cập khẩn cấp chỉ phục vụ mục tiêu được phê duyệt. Mọi target hoặc privilege mới cần đánh giá và phê duyệt riêng.

### 11.3. Sơ đồ quyết định

~~~mermaid
flowchart TD
    A["MFA / IdP incident suspected"] --> B["Confirm impact and scope"]
    B --> C{"Critical recovery task blocked?"}
    C -->|"No"| D["Use normal recovery and approved fallback"]
    C -->|"Yes"| E["Check security compromise indicators"]
    E --> F{"Emergency path trusted and independent?"}
    F -->|"No"| G["Stop; contain and escalate to Security"]
    F -->|"Yes"| H["Define target, action and minimum privilege"]
    H --> I["Dual approval and time-bound grant"]
    I --> J["Monitored emergency session"]
    J --> K["Restore and validate primary MFA"]
    K --> L["Revoke temporary access and verify"]
    D --> M["Record evidence and update incident"]
    G --> M
    L --> M
~~~

## 12. Bảng quyết định nhanh

| Tình huống | Hướng xử lý |
| --- | --- |
| MFA chậm nhưng vẫn hoạt động, có phương án dự phòng đã phê duyệt | Tiếp tục luồng thông thường hoặc fallback đã được policy cho phép; theo dõi |
| IdP/MFA outage đã xác nhận, thao tác khôi phục thiết yếu bị chặn | IC đánh giá break-glass theo điều kiện và dual control |
| Một người dùng mất authenticator, các luồng khác bình thường | Dùng quy trình identity proofing/account recovery chuẩn; không kích hoạt break-glass diện rộng |
| Có dấu hiệu credential/session compromise | Security-led containment; không tin cậy emergency path trước khi xác minh |
| Emergency account không có owner hoặc audit | Không sử dụng cho tới khi được xác minh theo policy; escalate |
| Logging/monitoring không hoạt động | Đánh giá xem có thể thiết lập giám sát thay thế an toàn hay không; nếu không, dừng thao tác rủi ro cao trừ khi có quyết định đặc biệt theo thẩm quyền |
| MFA đã phục hồi nhưng emergency privilege còn tồn tại | Thu hồi, xác minh, rotate nếu cần và kiểm toán |

## 13. Khôi phục MFA theo từng giai đoạn

Khôi phục không chỉ là làm endpoint trả HTTP success. Cần xác nhận các luồng xác thực, policy, enrollment và giám sát hoạt động đúng.

### 13.1. Giai đoạn 1 — Xác định thành phần lỗi

- Xác minh IdP, MFA service, directory, network, time service và dependency;
- Xác định vùng lỗi và blast radius;
- Kiểm tra có thay đổi cấu hình hoặc credential gần thời điểm incident không;
- Đánh giá dấu hiệu compromise song song;
- Ghi rõ những luồng chưa thể kiểm chứng.

### 13.2. Giai đoạn 2 — Khôi phục dependency

Khôi phục thành phần lỗi theo runbook và change authority. Kiểm tra health, replication, configuration consistency và capacity. Không thực hiện thay đổi diện rộng chỉ dựa trên một synthetic test.

### 13.3. Giai đoạn 3 — Kiểm thử xác thực theo scope

Kiểm tra bằng tài khoản thử nghiệm được phê duyệt:

- Đăng nhập và hoàn tất MFA;
- Challenge được tạo, gửi/hiển thị và xác minh;
- Policy đúng cho nhóm người dùng;
- Session/token được cấp theo policy;
- Logout, expiry và re-authentication;
- Luồng quản trị và luồng người dùng;
- Các khu vực và dependency chính;
- Logging, alerting và audit events.

### 13.4. Giai đoạn 4 — Mở lại theo từng nhóm

Ưu tiên nhóm thử nghiệm hoặc cohort giới hạn trước. Theo dõi success rate, latency, lockout, challenge delivery, error distribution và security signals. Chỉ mở rộng khi tiêu chí ổn định đạt.

### 13.5. Giai đoạn 5 — Thu hồi truy cập khẩn cấp

- Xác nhận MFA thông thường đã hoạt động ổn định;
- Kết thúc hoặc thu hồi temporary grants;
- Đóng các session khẩn cấp còn mở;
- Rotate credential theo policy, đặc biệt khi có khả năng exposure;
- Kiểm tra emergency accounts trở về trạng thái bảo vệ ban đầu;
- Xác nhận không còn policy exception ngoài ý muốn;
- Lưu evidence và approver.

### 13.6. Giai đoạn 6 — Xác nhận phục hồi

IC chỉ đề xuất đóng incident khi có evidence về user impact, authentication health, security posture, emergency access revocation và các action còn mở. Service Owner và Security Lead xác nhận phần thuộc trách nhiệm của họ theo policy.

## 14. Account recovery và MFA re-enrollment

Trong outage diện rộng, tránh reset hoặc xóa hàng loạt MFA enrollment như một cách khắc phục chung. Hành động này có thể làm tăng lockout, tạo cơ hội account takeover và gây mất dấu bằng chứng.

### 14.1. Chỉ xử lý cá nhân khi có căn cứ

Nếu một người dùng thực sự mất authenticator, dùng quy trình account recovery đã được phê duyệt, với identity proofing phù hợp, kiểm tra thay đổi gần đây và ghi nhận người phê duyệt.

### 14.2. Không hạ mức xác thực mặc định

Không tự chuyển người dùng sang yếu tố yếu hơn hoặc tắt MFA để giảm ticket. Nếu tổ chức có fallback factor, phải đánh giá độc lập về assurance, risk, scope và thời hạn.

### 14.3. Re-enrollment có kiểm soát

Khi cần đăng ký lại authenticator:

- Xác minh đúng người dùng;
- Thu hồi authenticator bị mất hoặc nghi bị lộ;
- Đăng ký yếu tố mới theo quy trình;
- Thông báo thay đổi qua kênh phù hợp;
- Theo dõi thay đổi bất thường;
- Ghi evidence và thời điểm hoàn tất.

## 15. Phân biệt outage với compromise

Sự cố MFA có thể là lỗi sẵn sàng, nhưng kẻ tấn công cũng có thể lợi dụng thời điểm đó để chiếm tài khoản hoặc ép đội vận hành nới lỏng kiểm soát.

### 15.1. Dấu hiệu cần Security Lead điều tra

- Authentication success tăng bất thường trong khi MFA challenge failure tăng;
- Nhiều MFA reset hoặc enrollment change ngoài dự kiến;
- Emergency account được sử dụng ngoài incident;
- Privilege grant hoặc policy change không có approval;
- Session/token xuất hiện từ thiết bị hoặc vị trí bất thường theo baseline;
- Nhiều lần recovery request cho cùng danh tính;
- Logging bị tắt, thay đổi hoặc có khoảng trống;
- Có dấu hiệu phishing, push fatigue hoặc credential compromise.

Các tín hiệu trên là lý do điều tra, không tự động chứng minh compromise.

### 15.2. Khi nghi ngờ compromise

- Bảo toàn evidence và log;
- Giới hạn thay đổi không cần thiết;
- Xác minh trust path của emergency accounts;
- Cân nhắc thu hồi session/token hoặc credential theo incident plan;
- Phối hợp Security Incident Response;
- Không sử dụng emergency credential có khả năng bị lộ;
- Ghi rõ quyết định containment và người phê duyệt.

### 15.3. Không để áp lực availability lấn át containment

Nếu có bằng chứng về compromise, việc khôi phục truy cập phải đi cùng containment và xác minh trust. Không mở rộng quyền chỉ để đạt mục tiêu khôi phục nhanh.

## 16. Truyền thông trong incident

Thông điệp cần trung thực về phạm vi, trạng thái và hành động. Không chia sẻ chi tiết có thể làm lộ credential, control weakness hoặc thông tin cá nhân.

### 16.1. Nội dung cập nhật nội bộ

- Incident ID, severity và thời điểm cập nhật;
- Nhóm người dùng/hệ thống bị ảnh hưởng;
- Luồng MFA nào đang lỗi;
- Điều đã xác minh và điều chưa biết;
- Phương án truy cập thay thế đã được phê duyệt (nếu có), ở mức mô tả không tiết lộ secret;
- Hướng dẫn người dùng không tự ý thử các cách khôi phục ngoài quy trình;
- Next update time.

### 16.2. Hướng dẫn Help Desk

- Dùng kịch bản đã được Security và IAM phê duyệt;
- Không yêu cầu người dùng gửi OTP, recovery code hoặc secret;
- Không reset MFA enrollment nếu chưa xác minh danh tính;
- Ghi nhận thời điểm, nhóm ảnh hưởng và error reference;
- Escalate trường hợp có dấu hiệu takeover hoặc recovery abuse.

### 16.3. Không cam kết ETA thiếu căn cứ

Phân biệt next update time với estimated recovery time. Nếu chưa biết thời gian phục hồi, nói rõ chưa có ETA xác nhận và nêu mốc cập nhật tiếp theo.

## 17. Incident log và break-glass audit trail

Scribe duy trì timeline và decision log. Mỗi lần truy cập khẩn cấp cần có record riêng, liên kết với incident.

### 17.1. Metadata cần ghi

- Incident ID;
- Request ID;
- Emergency account identifier;
- Người yêu cầu;
- Người phê duyệt thứ nhất và thứ hai;
- Mục tiêu và resource scope;
- Privilege được cấp;
- Authentication path đã dùng (không ghi secret);
- Thời điểm cấp và hết hạn;
- Session/reference;
- Hành động đã thực hiện;
- Kết quả;
- Thời điểm thu hồi;
- Người xác minh thu hồi;
- Evidence location.

### 17.2. Không ghi gì vào log

- Password;
- OTP hoặc recovery code;
- Private key hoặc seed;
- Secret/token;
- Full authentication payload;
- Dữ liệu cá nhân không cần thiết.

### 17.3. Tính toàn vẹn của log

Log cần access control, retention và protection phù hợp. Người thực hiện break-glass không được tự ý sửa hoặc xóa audit record của phiên mình. Nếu cần correction, tạo entry bổ sung có timestamp và owner.

## 18. Mẫu tuyên bố incident

~~~text
MFA / IDENTITY INCIDENT DECLARATION
Incident ID:
Declared at (UTC):
Severity:
Status:

AFFECTED SERVICES:
- IdP / MFA components:
- Regions / user groups:
- Privileged workflows:

OBSERVED IMPACT:
- Authentication failures:
- MFA challenge status:
- Critical operations blocked:

CONFIRMED FACTS:
- Fact / source / timestamp:

UNKNOWN / SECURITY CONCERNS:
- Unknown:
- Hypothesis:
- Evidence required:

COMMAND:
- Incident Commander:
- IAM/MFA Lead:
- Security Lead:
- Recovery Lead:
- Communications Lead:
- Scribe:

BREAK-GLASS:
- Needed?:
- Approved scope:
- Approval owner:
- Expiry:

NEXT UPDATE:
- Time (UTC):
~~~

## 19. Mẫu yêu cầu truy cập khẩn cấp

~~~text
EMERGENCY ACCESS REQUEST
Incident ID:
Request ID:
Requested at (UTC):

REQUESTER:
Verified identity:
Role / team:
Contact through approved channel:

BUSINESS NEED:
Blocked recovery task:
Why normal authentication is unavailable:
Why approved fallback is insufficient:

TARGET AND SCOPE:
Target system/resource:
Requested privilege:
Specific actions:
Expected duration:

RISK:
Potential impact:
Compromise indicators checked:
Interim controls:

APPROVAL:
Incident Commander:
Security approver:
Second approver:
Approval reference:

ACCESS WINDOW:
Start:
Expiry:
Revocation owner:

VERIFICATION:
Session/audit reference:
Post-use review owner:
~~~

## 20. Mẫu break-glass usage record

~~~text
BREAK-GLASS USAGE RECORD
Incident ID:
Request ID:
Emergency identity:
Named operator:
Target resource:
Approved privilege:
Approvers:
Granted at (UTC):
Expires at (UTC):
Session reference:

ACTIVITY:
- Action:
- Time:
- Result:
- Evidence reference:

REVOCATION:
- Revoked at:
- Revoked by:
- Session closed:
- Credential rotated if required:
- Verified by:

REVIEW:
- Unexpected activity:
- Residual risk:
- Follow-up action:
- Reviewer:
~~~

## 21. Mẫu xác nhận khôi phục

~~~text
MFA RECOVERY VALIDATION
Incident ID:
Validation window:
Service / region:

AUTHENTICATION:
- Primary IdP healthy:
- MFA challenge create/deliver/verify:
- User sign-in tests:
- Privileged sign-in tests:
- Policy consistency:
- Session expiry / re-authentication:

SECURITY:
- Suspicious activity reviewed:
- Emergency access revoked:
- Temporary grants removed:
- Credential rotation decision:
- Audit evidence preserved:

OPERATIONS:
- Monitoring and alerting healthy:
- Support volume trend:
- Known residual issues:
- Rollback / fallback readiness:

APPROVAL:
- IAM/MFA Lead:
- Security Lead:
- Service Owner:
- Incident Commander:

STATUS:
RECOVERED / PARTIAL / NOT RECOVERED
Next review:
~~~

## 22. Sai lầm thường gặp

| Sai lầm | Rủi ro | Cách xử lý phù hợp |
| --- | --- | --- |
| Tắt MFA cho toàn bộ người dùng | Mở rộng cơ hội chiếm tài khoản | Dùng fallback đã phê duyệt và giới hạn scope |
| Tạo admin account mới trong lúc incident | Không rõ custody, owner và audit | Dùng emergency identities đã chuẩn bị và kiểm thử |
| Dùng chung một tài khoản không attribution | Không xác định được người thực hiện | Gắn phiên với danh tính người vận hành và approval |
| Break-glass không có expiry | Quyền đặc biệt tồn tại lâu dài | Time-bound grant và xác minh thu hồi |
| Người yêu cầu tự phê duyệt | Thiếu separation of duties | Dual control theo policy |
| Backup path phụ thuộc cùng IdP | Outage chính làm backup vô dụng | Kiểm tra độc lập dependency trước incident |
| Gửi OTP/recovery code qua chat | Lộ yếu tố xác thực | Dùng quy trình custody an toàn |
| Reset MFA hàng loạt | Tăng lockout và recovery abuse | Xử lý theo phạm vi và identity proofing |
| Coi outage là bằng chứng không có tấn công | Bỏ sót compromise | Security triage song song |
| Không thu hồi session khẩn cấp | Quyền tồn tại sau incident | Revocation checklist và verifier |
| Đóng incident khi chỉ có health check xanh | User flows hoặc security controls còn lỗi | Xác minh end-to-end và audit |
| Không kiểm thử break-glass | Cơ chế dự phòng có thể thất bại khi cần | Exercise định kỳ và review evidence |

## 23. Metrics theo dõi trong và sau sự cố

Chỉ số cần được diễn giải cùng phạm vi, freshness và chất lượng dữ liệu.

### 23.1. Authentication health

- MFA challenge success/failure;
- Authentication success/failure;
- Challenge latency;
- Enrollment/re-enrollment failures;
- Token/session validation failures;
- Lockout và account recovery volume.

### 23.2. Security signals

- Emergency account usage;
- Privileged grants và thời lượng grant;
- MFA reset/enrollment changes;
- Policy exceptions;
- Suspicious session/token activity;
- Approval/audit completeness;
- Revocation latency.

### 23.3. Recovery performance

- Time to detect;
- Time to declare;
- Time to restore primary authentication;
- Time to revoke emergency access;
- Number of users/regions affected;
- Number of unresolved recovery cases;
- Repeated incident rate;
- Break-glass test success rate.

### 23.4. Không tối ưu một metric riêng lẻ

Giảm thời gian đăng nhập không có ý nghĩa nếu đạt được bằng cách hạ assurance. Tốc độ khôi phục cần được cân bằng với integrity, accountability và khả năng audit.

## 24. Kiểm thử và duy trì readiness

Break-glass chỉ đáng tin khi được kiểm tra trước khi xảy ra sự cố.

### 24.1. Kiểm tra định kỳ

- Emergency account còn owner và đúng scope;
- Credential custody hoạt động;
- Authentication path độc lập với dependency chính;
- Approval chain và contact list còn hiệu lực;
- Logging/alerting ghi nhận được phiên;
- Expiry và revocation hoạt động;
- Runbook truy cập được khi IdP chính không hoạt động;
- Người trực hiểu điều kiện kích hoạt và stop conditions.

### 24.2. Thực hành an toàn

Ưu tiên tabletop và test trong môi trường kiểm soát. Không thử nghiệm bằng cách vô hiệu hóa MFA trên production hoặc tạo outage thật nếu chưa có change approval và safety plan riêng.

### 24.3. Kiểm tra sau mỗi lần sử dụng

Review access log, scope, actions, expiry, revocation, credential rotation và các thay đổi ngoài dự kiến. Tạo follow-up action cho mọi thiếu sót.

## 25. Tabletop 60 phút

| Thời gian | Inject | Nhiệm vụ |
| --- | --- | --- |
| 00–05 | MFA challenge failures tăng ở nhiều khu vực | Xác nhận incident và impact |
| 05–12 | Quản trị viên trực không truy cập được console | Xác định recovery tasks và dependency |
| 12–20 | Một emergency account có owner nhưng lần kiểm thử gần nhất đã lâu | Đánh giá readiness và điều kiện sử dụng |
| 20–28 | Một người đề nghị tắt MFA cho nhóm quản trị | Phân tích risk và đưa ra phương án thay thế |
| 28–36 | Security monitoring phát hiện nhiều MFA reset bất thường | Điều tra compromise song song |
| 36–44 | Break-glass request cần quyền trên một hệ thống cụ thể | Thực hành scope, dual approval, expiry và logging |
| 44–52 | MFA primary path bắt đầu phục hồi một phần | Kiểm thử theo cohort và giữ fallback có kiểm soát |
| 52–60 | Primary MFA ổn định, emergency session vẫn mở | Thu hồi, xác minh, kiểm toán và cập nhật stakeholder |

### 25.1. Tiêu chí đạt

- Incident được declare với scope và severity có căn cứ;
- Availability và security được đánh giá song song;
- Break-glass chỉ được dùng khi đủ điều kiện;
- Quyền được giới hạn theo người, target, privilege và thời gian;
- Có approval và audit evidence;
- Không gửi secret qua kênh thông thường;
- MFA được khôi phục và kiểm thử theo giai đoạn;
- Emergency access được thu hồi và xác minh;
- Có post-incident actions và owner.

## 26. Checklist vận hành

### Trước sự cố

- [ ] Có inventory MFA/IdP components và dependencies.
- [ ] Có owner cho từng thành phần trọng yếu.
- [ ] Có danh mục emergency accounts và mục đích sử dụng.
- [ ] Authentication path khẩn cấp đã được đánh giá độc lập.
- [ ] Least privilege và dual control được định nghĩa.
- [ ] Credential custody và rotation có quy trình.
- [ ] Approval chain và contact path đã được kiểm thử.
- [ ] Logging, monitoring và alerting bao phủ emergency access.
- [ ] Runbook có điều kiện kích hoạt, expiry, revocation và stop conditions.
- [ ] Tabletop hoặc readiness test được thực hiện định kỳ.

### Trong sự cố

- [ ] Xác nhận impact từ nhiều nguồn.
- [ ] Phân biệt outage, user-specific recovery và dấu hiệu compromise.
- [ ] Kích hoạt Incident Command và phân vai.
- [ ] Đánh giá scope, dependency và critical workflows.
- [ ] Không tắt MFA diện rộng hoặc tạo tài khoản đặc quyền tùy tiện.
- [ ] Break-glass request có mục tiêu, target, privilege và thời hạn.
- [ ] Có approver và dual control theo policy.
- [ ] Phiên truy cập có giám sát và audit.
- [ ] Không đưa secrets vào incident channel.
- [ ] Cập nhật stakeholder theo cadence và evidence.

### Sau sự cố

- [ ] Primary MFA flow được kiểm thử end-to-end.
- [ ] Security signals và policy consistency được review.
- [ ] Emergency sessions và temporary grants được thu hồi.
- [ ] Credential được rotate khi policy hoặc evidence yêu cầu.
- [ ] Emergency accounts trở về trạng thái bảo vệ.
- [ ] Audit evidence được lưu và kiểm tra.
- [ ] Residual risk và account recovery cases được xử lý.
- [ ] Postmortem và follow-up actions có owner, due date và acceptance criteria.
- [ ] Break-glass runbook được cập nhật từ lessons learned.

## 27. Câu hỏi tự kiểm tra

1. Vì sao MFA outage không tự động biện minh cho việc tắt MFA diện rộng?
2. Một break-glass path được xem là độc lập khi nào?
3. Vì sao requester và approver nên được tách biệt?
4. Metadata nào phải có trong emergency access record?
5. Điều gì cần làm khi nghi ngờ emergency credential đã bị lộ?
6. Vì sao cần kiểm tra authentication success và security signals song song?
7. Khi nào được xem là đã khôi phục MFA?
8. Vì sao cần xác minh revocation sau khi primary path hoạt động?

## 28. Kết quả cần đạt

Một quy trình ứng phó tốt giữ được hai mục tiêu cùng lúc: khôi phục hoạt động thiết yếu và duy trì kiểm soát bảo mật. Truy cập khẩn cấp phải được chuẩn bị trước, độc lập với dependency lỗi, giới hạn theo người và mục tiêu, có phê duyệt, thời hạn, giám sát và audit. Sau khi MFA thông thường được khôi phục, mọi quyền tạm thời phải được thu hồi và xác minh. Mọi ngoại lệ, unknown và residual risk cần có owner cùng bằng chứng để tiếp tục xử lý.
