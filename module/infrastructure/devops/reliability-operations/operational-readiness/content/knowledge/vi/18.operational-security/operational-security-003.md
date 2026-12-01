# Chuẩn bị quyền khẩn cấp cùng thời hạn và cơ chế kiểm tra sau sử dụng

Khi production gặp sự cố nghiêm trọng, đội vận hành có thể cần quyền cao hơn quyền làm việc hằng ngày để khôi phục dịch vụ, cô lập một thành phần bị xâm nhập, sửa cấu hình mạng hoặc kiểm tra dữ liệu đang bị khóa. Nếu quy trình cấp quyền khẩn cấp không được chuẩn bị trước, người trực có thể mất thời gian tìm người phê duyệt, dùng tài khoản dùng chung hoặc giữ quyền đặc biệt lâu hơn cần thiết. Ngược lại, nếu quyền khẩn cấp luôn sẵn và không có giới hạn, nó trở thành đường truy cập thường trực có thể bị lạm dụng.

Quyền khẩn cấp (emergency access, thường gọi là break-glass access) là quyền truy cập đặc biệt được cấp trong tình huống đã định nghĩa, với phạm vi, thời hạn, người chịu trách nhiệm và kiểm tra sau sử dụng rõ ràng. Chuẩn bị quyền này có nghĩa là xác định trước ai được kích hoạt, trong điều kiện nào, quyền nào được cấp, cách xác thực khi hệ thống định danh chính gặp lỗi, cách ghi nhận hành động và cách thu hồi hoàn toàn sau khi sự cố kết thúc.

Trong DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS, quyền khẩn cấp là một phần của đánh giá bảo mật vận hành trước production. Dịch vụ cần có chủ sở hữu, SLI/SLO, cảnh báo, runbook và cơ chế ứng phó sự cố; các thành phần đó chỉ hữu ích khi người được giao nhiệm vụ có thể truy cập đúng hệ thống trong tình huống cần thiết. Operational Readiness Review (ORR) phải kiểm tra cả khả năng truy cập khi khẩn cấp và khả năng đóng quyền sau đó. Một lần đăng nhập thành công chưa chứng minh quy trình an toàn; cần xác minh thời hạn thực sự có hiệu lực, phiên và token bị thu hồi, hành động được kiểm toán và quyền nền không bị để lại.

## 1. Hiểu quyền khẩn cấp và mục đích sử dụng

### 1.1. Quyền khẩn cấp khác quyền quản trị thường ngày

Quyền quản trị thường ngày phục vụ công việc đã được lên kế hoạch và được cấp theo vai trò, nhiệm vụ hoặc ca trực. Quyền khẩn cấp chỉ được dùng khi một điều kiện đã định nghĩa xảy ra và quyền thông thường không đủ để thực hiện hành động cần thiết trong thời gian cho phép.

Ví dụ về nhu cầu hợp lệ:

- Khôi phục database hoặc control plane khi quyền vận hành tiêu chuẩn không đủ.
- Cô lập workload, thu hồi credential hoặc chặn luồng mạng trong sự cố bảo mật.
- Khôi phục quyền truy cập của dịch vụ định danh khi hệ thống đăng nhập chính gặp lỗi.
- Thực hiện thao tác phục hồi đã được runbook phê duyệt trong một incident nghiêm trọng.
- Truy cập tài nguyên đặc quyền để xác minh và khắc phục một lỗi đang gây ảnh hưởng rộng.

Các công việc như triển khai tính năng thông thường, truy vấn tiện lợi, thay đổi cấu hình không khẩn cấp hoặc né quy trình phê duyệt không phải lý do sử dụng break-glass. Nếu một nhu cầu lặp lại thường xuyên, cần xem lại role tiêu chuẩn hoặc quy trình JIT thay vì tiếp tục coi đó là tình huống khẩn cấp.

### 1.2. Phân biệt emergency access, just-in-time và standing privilege

| Mô hình | Đặc điểm | Cách sử dụng phù hợp |
|---|---|---|
| Standing privilege | Quyền đặc biệt được giữ thường trực | Chỉ dành cho một số vai trò nền tảng thật sự cần liên tục và có kiểm soát chặt |
| Just-in-time (JIT) | Quyền được cấp khi có yêu cầu, trong phạm vi và thời hạn cụ thể | Công việc vận hành có phê duyệt hoặc xác nhận theo workflow |
| Emergency/break-glass | Đường truy cập đặc biệt cho sự cố, có thể dùng khi workflow thường bị gián đoạn | Khôi phục hoặc cô lập hệ thống trong tình huống khẩn cấp đã định nghĩa |

JIT và break-glass có thể dùng chung nền tảng kỹ thuật nhưng khác điều kiện kích hoạt và mức kiểm soát. JIT thường có thể chờ phê duyệt thông thường; break-glass cần đường xử lý khi người phê duyệt hoặc hệ thống định danh chính không khả dụng. Cả hai đều cần thời hạn và audit.

### 1.3. Xác định mục tiêu của quyền

Trước khi thiết kế, ghi rõ:

- Hệ thống hoặc failure domain nào có thể cần truy cập.
- Hành động tối thiểu người trực cần thực hiện.
- Vai trò nào có trách nhiệm kích hoạt và sử dụng.
- Điều kiện nào cho phép bỏ qua workflow thông thường.
- Thời gian phản ứng mục tiêu và thời lượng quyền tối đa.
- Bằng chứng nào phải có trong lúc và sau khi sử dụng.
- Ai xác nhận hoàn tất, thu hồi và review.

Quyền phải gắn với hành động và tài nguyên cụ thể. “Admin toàn bộ môi trường” không phải một yêu cầu đủ rõ nếu người trực chỉ cần khởi động lại một workload hoặc thay đổi một policy có phạm vi hẹp.

## 2. Xác định điều kiện kích hoạt và mức độ khẩn cấp

### 2.1. Định nghĩa trigger có thể kiểm chứng

Không nên để quyết định dùng break-glass chỉ dựa vào cảm giác “cần làm nhanh”. Trigger cần liên kết với mức độ sự cố, tác động dịch vụ và runbook. Ví dụ:

- Sự cố Sev-1/critical đang gây gián đoạn diện rộng hoặc có nguy cơ mất dữ liệu.
- Có dấu hiệu xâm nhập và cần cô lập ngay tài khoản, workload hoặc đường mạng.
- Control plane hoặc identity provider chính không khả dụng khiến quy trình truy cập thường không thể hoạt động.
- Một hành động phục hồi cụ thể đã được runbook xác định là cần quyền đặc biệt.
- Chậm trễ chờ phê duyệt thông thường sẽ làm tăng đáng kể thiệt hại hoặc kéo dài outage.

Mỗi tổ chức cần ánh xạ trigger vào phân loại incident của mình. Một cảnh báo CPU cao hoặc một ticket ưu tiên cao không tự động đủ điều kiện để sử dụng tài khoản break-glass.

### 2.2. Ma trận quyết định

| Tình huống | Đường truy cập nên dùng | Kiểm soát cần có |
|---|---|---|
| Thay đổi có kế hoạch, không khẩn cấp | Quyền tiêu chuẩn/JIT | Ticket, approval và thời hạn phù hợp |
| Incident cần thao tác đặc quyền nhưng workflow còn hoạt động | JIT khẩn cấp hoặc role nâng quyền theo incident | Incident ID, phê duyệt nhanh, scope và expiry |
| Identity provider hoặc workflow approval chính bị lỗi | Break-glass dự phòng | Trigger rõ, xác thực độc lập, audit cục bộ và thông báo sau kích hoạt |
| Có nghi ngờ credential hoặc tài khoản bị xâm nhập | Đường ứng phó sự cố bảo mật | Cô lập, revoke/rotate, bảo toàn evidence và escalation |
| Không xác định được tác động hoặc owner | Dừng để incident commander xác định người chịu trách nhiệm | Không mở quyền rộng chỉ để thử |

### 2.3. Người có quyền kích hoạt

Chỉ định trước các vai trò được kích hoạt quyền khẩn cấp, ví dụ incident commander, on-call lead, security incident lead hoặc service owner theo từng loại sự cố. Không để quyền kích hoạt phụ thuộc vào một cá nhân duy nhất có thể vắng mặt.

Với tình huống cho phép, cần approval của hai người hoặc xác nhận từ incident commander và security/platform owner. Khi sự cố không cho phép chờ đủ hai người, quy trình có thể cho phép một người kích hoạt trước nhưng bắt buộc thông báo ngay và review độc lập sau đó. Ngoại lệ phải được ghi rõ trong policy, không tự phát sinh trong lúc incident.

### 2.4. Quy tắc khi bằng chứng chưa đầy đủ

Nếu chưa rõ hệ thống nào bị ảnh hưởng, quyền nào cần dùng hoặc ai chịu trách nhiệm, ưu tiên xác định incident commander và phạm vi tối thiểu. Có thể chuẩn bị phiên truy cập chỉ đọc hoặc bước chẩn đoán ít tác động trước khi cấp quyền ghi. Không mở rộng quyền chỉ để bù cho một runbook thiếu thông tin.

## 3. Thiết kế phạm vi quyền theo least privilege

### 3.1. Từ nhiệm vụ tới quyền cụ thể

Hãy mô tả hành động cần làm trước, sau đó ánh xạ sang permission. Ví dụ, “cô lập một pod bị xâm nhập” có thể chỉ cần quyền scale hoặc thay đổi network policy trong một namespace; không nhất thiết cần quyền cluster-admin. “Khôi phục một database” có thể cần role thao tác trên một instance và quyền đọc snapshot, không cần quyền quản trị toàn bộ cloud account.

Với mỗi permission, xác định:

- Resource scope: service, project, account, cluster, namespace, database hoặc region.
- Action scope: read, restart, scale, update policy, restore, revoke hoặc delete.
- Data scope: loại dữ liệu được phép đọc hoặc thay đổi.
- Environment: production nào, tenant nào và failure domain nào.
- Time scope: thời điểm bắt đầu và hết hạn.
- Network/device conditions: thiết bị được quản lý, network zone hoặc workstation được phép.

### 3.2. Tách vai trò theo nhiệm vụ

Không nên gộp mọi hành động khẩn cấp vào một role duy nhất. Có thể tách role đọc/chẩn đoán, role phục hồi compute, role database recovery, role identity recovery và role security containment. Việc tách giúp người trực chỉ nhận đúng quyền cần cho nhiệm vụ và giảm blast radius khi credential bị lộ.

### 3.3. Tránh quyền kế thừa ngoài dự kiến

Role khẩn cấp có thể kế thừa quyền từ group, project, folder hoặc policy khác. Trước khi phê duyệt, kiểm tra effective permissions thay vì chỉ nhìn danh sách permission trực tiếp. Đặc biệt chú ý wildcard, quyền impersonation, service account delegation, quyền tạo credential mới và quyền thay đổi audit/logging.

Một role có tên “EmergencyReadOnly” vẫn có thể có quyền ghi nếu kế thừa sai. ORR cần bằng chứng từ policy evaluation hoặc thử nghiệm trong môi trường đại diện.

### 3.4. Tách quyền kích hoạt khỏi quyền thực thi khi phù hợp

Người yêu cầu quyền có thể không phải người trực tiếp thực hiện. Tách requester, approver, executor và reviewer giúp giảm rủi ro một người tự tạo, tự cấp và tự sử dụng quyền đặc biệt. Với incident nhỏ hoặc đội trực ít người, có thể có ngoại lệ được định nghĩa, nhưng phải có audit và review sau sử dụng.

## 4. Chuẩn bị danh tính và xác thực dự phòng

### 4.1. Danh tính cá nhân, truy vết được

Ưu tiên danh tính cá nhân được liên kết với nhân viên/on-call đã xác minh. Không dùng tài khoản dùng chung không thể xác định ai đã thực hiện hành động. Nếu hệ thống cần một emergency account dự phòng, cần có cơ chế kiểm soát việc mở khóa, phân phối quyền và ghi nhận người thực tế sử dụng.

### 4.2. MFA và yếu tố xác thực mạnh

Quyền đặc biệt cần xác thực mạnh, ưu tiên yếu tố chống phishing như security key hoặc cơ chế tương đương theo nền tảng. Tránh chỉ dựa vào SMS hoặc một thiết bị có thể mất cùng failure domain đang gặp sự cố.

Nếu identity provider chính có thể là nguyên nhân outage, cần đánh giá đường xác thực dự phòng độc lập nhưng vẫn được quản lý. Đường dự phòng phải được thử định kỳ, không phải một credential tĩnh không ai biết còn hoạt động hay không.

### 4.3. Emergency account và credential escrow

Một số môi trường cần tài khoản khẩn cấp được niêm phong hoặc credential escrow để khôi phục khi hệ thống định danh chính không hoạt động. Thiết kế phải xác định:

- Ai quản lý nơi lưu giữ và ai được phép mở.
- Cơ chế MFA hoặc kiểm soát vật lý/kỹ thuật khi truy cập.
- Cách ghi nhận danh tính người mở và người sử dụng.
- Cách giới hạn tài nguyên, hành động và thời gian.
- Cách thay credential sau khi đã sử dụng hoặc nghi ngờ bị lộ.
- Cách kiểm tra mà không phải tiết lộ secret cho người không cần biết.

Không ghi password, private key, recovery code hoặc token thật vào runbook, ticket hay kho tài liệu. Tài liệu chỉ nên chỉ ra quy trình và vị trí lưu giữ được kiểm soát.

### 4.4. Khi hệ thống định danh chính không khả dụng

Runbook phải mô tả cách xác thực dự phòng, cách xác nhận người được phép và cách ghi lại hành động nếu audit service trung tâm cũng gặp lỗi. Có thể dùng audit cục bộ hoặc evidence tạm thời được bảo vệ, sau đó đồng bộ về hệ thống chính khi phục hồi.

Đường dự phòng không được trở thành bypass không kiểm soát. Cần giới hạn mạng, thiết bị, thời gian và tài nguyên; theo dõi mọi lần sử dụng; và kiểm thử tình huống identity provider cùng hệ thống audit chính không khả dụng.

## 5. Cấp quyền theo thời hạn và tự động hết hạn

### 5.1. Thời hạn phải được xác định trước

Mỗi lần cấp quyền cần có thời điểm bắt đầu và thời điểm hết hạn. Thời lượng dựa trên nhiệm vụ, mức rủi ro và thời gian khôi phục dự kiến. Không cấp quyền “cho tới khi có thông báo thu hồi” nếu nền tảng có thể hỗ trợ expiry tự động.

Thời hạn ngắn giúp giảm cửa sổ lạm dụng, nhưng quá ngắn có thể làm gián đoạn thao tác phục hồi giữa chừng. Chọn khoảng thời gian vừa đủ và cho phép gia hạn có kiểm soát nếu incident vẫn cần tiếp tục.

### 5.2. JIT grant và expiry

Quy trình cấp quyền JIT thường gồm:

1. Người trực tạo yêu cầu gắn với incident/change ID.
2. Chọn role, resource scope và lý do cụ thể.
3. Hệ thống xác minh danh tính, MFA và điều kiện thiết bị.
4. Người có thẩm quyền phê duyệt hoặc quy tắc emergency approval được kích hoạt.
5. Role được cấp với thời hạn cụ thể.
6. Người dùng thực hiện nhiệm vụ trong session được giám sát/audit.
7. Quyền tự hết hạn và session/token được xử lý theo policy.
8. Người chịu trách nhiệm xác nhận thu hồi và hoàn tất post-use review.

Expiry phải được thực thi ở nguồn cấp quyền hoặc identity control plane. Chỉ đặt lời nhắc trên lịch hoặc yêu cầu người dùng nhớ tự logout là chưa đủ.

### 5.3. Gia hạn quyền

Gia hạn phải có lý do và thời hạn mới, gắn với incident còn mở. Nếu có thể, cần reviewer khác xác nhận. Không tự động gia hạn vô hạn chỉ vì session vẫn hoạt động.

Mỗi lần gia hạn nên đánh giá lại scope: có thể hạ quyền hoặc thu hẹp resource sau khi đã hoàn thành bước khẩn cấp đầu tiên. Ghi nhận ai gia hạn, thời điểm, lý do và quyền được kéo dài.

### 5.4. Hết hạn role chưa chắc đã chấm dứt mọi truy cập

Một số hệ thống phát access token, refresh token, session cookie hoặc credential tạm có thời hạn riêng. Thu hồi role có thể không làm token đã phát mất hiệu lực ngay. Cần xác định:

- Thời hạn token và cơ chế revoke/introspection.
- Session đang mở có bị đóng hoặc giảm quyền không.
- Credential tạm, key hoặc certificate được tạo trong phiên có còn hiệu lực không.
- Quyền được gán trực tiếp hoặc qua group có bị sót lại không.
- Automation/job được khởi chạy bằng quyền khẩn cấp có tiếp tục chạy sau expiry không.

Post-use verification phải kiểm tra effective access sau khi hết hạn, không chỉ xác nhận workflow đã đánh dấu request là expired.

### 5.5. Đồng hồ và lỗi của hệ thống expiry

Expiry cần dựa trên thời gian chuẩn và xử lý clock skew. Nếu dịch vụ cấp quyền bị lỗi, policy cần quy định fail-closed hay một đường khẩn cấp khác có kiểm soát. Không để lỗi scheduler hoặc webhook khiến quyền tồn tại vô thời hạn mà không có cảnh báo.

Đặt cảnh báo cho grant sắp hết hạn, grant quá hạn chưa thu hồi, expiry job thất bại và session còn hoạt động bất thường. Có quy trình rà soát định kỳ các grant đang tồn tại.

## 6. Approval, thông báo và phân vai trong incident

### 6.1. Phê duyệt trước hoặc phê duyệt khẩn cấp

Khi workflow bình thường hoạt động, yêu cầu quyền cần có approval theo mức rủi ro. Trong incident nghiêm trọng, có thể có cơ chế phê duyệt nhanh hoặc emergency approval được policy cho phép. Cơ chế này cần nêu rõ trigger, vai trò phê duyệt, phạm vi quyền tối đa và thời hạn.

Nếu cho phép một người tự kích hoạt khi không thể liên hệ reviewer, phải ghi lý do, thời điểm, incident ID và thông báo cho reviewer ngay khi khả thi. Đây là ngoại lệ cần review độc lập sau sự cố.

### 6.2. Incident commander và service owner

Incident commander điều phối mục tiêu và ưu tiên của incident. Service owner xác nhận hành động phù hợp với dịch vụ và rủi ro nghiệp vụ. Security lead tham gia khi có nghi ngờ xâm nhập hoặc cần bảo toàn evidence. Platform/IAM owner quản lý cơ chế cấp quyền và thu hồi.

Runbook cần nêu ai có quyền ra quyết định khi các vai trò không thống nhất, và ai thay thế khi người chính vắng mặt. Không để một thao tác đặc quyền quan trọng phụ thuộc vào một người duy nhất.

### 6.3. Thông báo theo nguyên tắc cần biết

Khi quyền khẩn cấp được kích hoạt, thông báo cho các vai trò cần thiết: incident commander, service owner, security/platform owner và người chịu trách nhiệm audit. Nội dung thông báo gồm người sử dụng, incident ID, role/scope, thời điểm hết hạn và mục đích. Không gửi credential hoặc secret qua kênh thông báo.

Thông báo cần có cơ chế khi hệ thống chat/email chính không khả dụng, ví dụ kênh incident dự phòng hoặc quy trình liên lạc out-of-band đã được phê duyệt.

## 7. Giám sát phiên và lưu dấu vết kiểm toán

### 7.1. Ghi nhận đầy đủ vòng đời quyền

Audit trail cần cho phép tái dựng:

- Ai yêu cầu quyền, ai phê duyệt và ai thực sự sử dụng.
- Incident/change ID và lý do kích hoạt.
- Role, permission, resource scope và environment.
- Thời điểm cấp, gia hạn, hết hạn và thu hồi.
- Danh tính/session/device và phương thức xác thực theo policy.
- Hành động đặc quyền, API call hoặc command cần kiểm toán.
- Kết quả, lỗi, quyết định và người xác nhận sau sử dụng.

Không ghi secret, password hoặc nội dung dữ liệu nhạy cảm không cần thiết vào audit log. Audit phải đủ chi tiết để điều tra nhưng vẫn tuân theo phân loại dữ liệu và retention.

### 7.2. Session recording và command audit

Với hệ thống rủi ro cao, có thể ghi session hoặc command metadata để phục vụ điều tra. Cần thông báo cho người sử dụng theo policy, bảo vệ bản ghi, giới hạn người xem và xác định thời hạn lưu. Session recording không thay thế audit event của nền tảng vì có thể không ghi được hành động qua API hoặc automation.

Nếu session recording không khả dụng trong sự cố, cần có cách ghi nhận thay thế và review sau đó. Không dùng thiếu recording làm lý do trì hoãn hành động cứu dịch vụ nếu policy đã cho phép emergency path.

### 7.3. Bảo vệ audit khỏi cùng failure domain

Nếu audit log chỉ được gửi tới một hệ thống đang gặp sự cố, hành động break-glass có thể không được ghi lại. Cần xem xét log cục bộ hoặc đường ghi độc lập có quyền truy cập hạn chế và cơ chế đồng bộ sau khi hệ thống chính phục hồi.

Kiểm tra quyền của người dùng khẩn cấp: họ không nên có khả năng xóa hoặc sửa dấu vết của chính phiên mình nếu không có kiểm soát độc lập. Audit storage nên có khả năng chống sửa đổi theo yêu cầu tổ chức.

### 7.4. Alert khi có hoạt động bất thường

Tạo cảnh báo cho các sự kiện như:

- Break-glass được kích hoạt hoặc emergency account được mở.
- Grant có scope rộng hơn mẫu đã phê duyệt.
- Quyền sắp hết hạn nhưng vẫn có session hoạt động.
- Gia hạn lặp lại hoặc grant kéo dài bất thường.
- Đăng nhập từ thiết bị, network zone hoặc vị trí không phù hợp policy.
- Có hành động thay đổi IAM, audit policy hoặc credential trong phiên khẩn cấp.
- Expiry/revocation job thất bại hoặc audit event không được ghi nhận.

Cảnh báo phải có owner và runbook. Không chỉ gửi thông báo rồi không có ai chịu trách nhiệm theo dõi.

## 8. Thu hồi quyền và đóng phiên sau sử dụng

### 8.1. Thu hồi ngay khi nhiệm vụ hoàn tất

Khi nhiệm vụ khẩn cấp kết thúc hoặc quyền không còn cần thiết, thu hồi sớm thay vì chờ hết thời hạn. Xác nhận role assignment, group membership, policy binding và quyền trực tiếp đã được gỡ. Kiểm tra cả tài khoản người dùng và service identity được tạo trong lúc xử lý.

### 8.2. Đóng session và token

Thu hồi quyền không nhất thiết đóng mọi phiên đang mở. Cần revoke session, refresh token hoặc credential tạm theo khả năng nền tảng. Với token không thể revoke ngay, xác định thời gian hiệu lực còn lại, giới hạn mạng và theo dõi cho đến khi hết hiệu lực.

### 8.3. Rotation credential

Nếu emergency credential đã được mở, chia sẻ hoặc có khả năng bị lộ, rotate theo quy trình. Với private key/certificate, thay key và thu hồi certificate cũ khi phù hợp. Với secret dùng bởi automation, cập nhật secret reference và xác minh workload đã dùng credential mới.

Không rotate một cách mù quáng nếu credential đang được hệ thống phục hồi sử dụng và việc thay đổi có thể gây outage thứ hai. Lập kế hoạch theo dependency, xác nhận trạng thái và phối hợp với owner trước khi thực hiện.

### 8.4. Kiểm tra quyền tồn dư

Sau khi thu hồi, tìm:

- Role assignment trực tiếp và qua group.
- Policy binding hoặc permission grant tạm.
- Access key, API token, certificate và service account mới tạo.
- SSH authorized key, local account hoặc sudo rule tạm.
- Kubernetes RoleBinding/ClusterRoleBinding, kubeconfig hoặc secret được tạo.
- Database user, grant, stored credential hoặc session còn mở.
- Firewall rule, temporary allowlist hoặc network tunnel.
- Job, script, agent hoặc automation chạy tiếp bằng quyền đặc biệt.

Kiểm tra theo đúng nền tảng và loại quyền đã dùng. Không kết luận đã thu hồi chỉ từ trạng thái của một ticket.

## 9. Post-use review – kiểm tra sau sử dụng

### 9.1. Mục tiêu của post-use review

Post-use review xác nhận quyền đã được dùng đúng mục đích, trong phạm vi và thời hạn đã cho phép; dịch vụ đã trở về trạng thái bảo mật mong muốn; và mọi dấu vết, ngoại lệ hoặc quyền tồn dư đã được xử lý.

Review không nhằm trừng phạt người trực vì đã sử dụng quyền trong một incident hợp lệ. Nó giúp phát hiện policy không phù hợp, runbook thiếu bước, expiry không hoạt động, quyền quá rộng hoặc một nhu cầu lặp lại cần được thiết kế lại.

### 9.2. Nội dung cần kiểm tra

| Nhóm kiểm tra | Câu hỏi cần trả lời | Bằng chứng |
|---|---|---|
| Trigger | Điều kiện dùng break-glass có thực sự xảy ra? | Incident timeline, severity và quyết định |
| Approval | Đúng người kích hoạt/phê duyệt theo policy? | Approval record, notification và exception reason |
| Scope | Quyền có đúng resource/action cần thiết? | Effective permission snapshot trước/sau |
| Duration | Grant có hết hạn hoặc bị thu hồi đúng lúc? | Grant/revoke timestamp, token/session state |
| Activity | Hành động nào đã được thực hiện và kết quả? | Audit log, command/API record và session evidence |
| Credential | Có secret/key nào được tạo, mở hoặc lộ? | Credential inventory và rotation record |
| Residual access | Có quyền hoặc session tồn dư không? | IAM diff, active session và resource review |
| Service state | Cấu hình, network và workload đã về trạng thái dự kiến? | Configuration diff, health check và owner confirmation |
| Follow-up | Có phát hiện hoặc hành động khắc phục nào? | Action item, owner và due date |

### 9.3. Thời hạn hoàn thành review

Đặt thời hạn review theo mức độ rủi ro, ví dụ review ban đầu ngay sau khi incident ổn định và review đầy đủ trong thời gian quy định của tổ chức. Nếu quyền vẫn chưa thể thu hồi do dependency, ghi rõ lý do, biện pháp giảm thiểu, người chịu trách nhiệm và thời điểm kiểm tra tiếp theo.

Không để quyền còn tồn tại mà không có owner chỉ vì post-use review chưa được lên lịch. Thu hồi và containment là hành động vận hành cần thực hiện ngay khi an toàn; review là bước kiểm tra và cải thiện tiếp theo.

### 9.4. Phân loại kết quả review

- **Đạt:** quyền đúng scope, expiry/revoke hoạt động, audit đầy đủ và không còn quyền tồn dư.
- **Đạt có điều kiện:** có ngoại lệ đã biết, được giới hạn, có owner, thời hạn và biện pháp theo dõi.
- **Chưa đạt:** quyền vượt scope, không hết hạn, thiếu audit nghiêm trọng hoặc còn credential không kiểm soát.
- **Không đủ bằng chứng:** không thể tái dựng đầy đủ hành động hoặc trạng thái; cần điều tra và cải thiện audit.

Các phát hiện chưa đạt cần được gắn với incident/problem hoặc security action, có owner và tiêu chí đóng rõ ràng.

## 10. Runbook kích hoạt quyền khẩn cấp

Một runbook nên có các phần sau:

1. **Điều kiện kích hoạt:** severity, tác động, loại sự cố và lý do quyền thường không đủ.
2. **Người chịu trách nhiệm:** incident commander, requester, approver, executor, security lead và IAM/platform owner.
3. **Danh tính và xác thực:** cách xác minh người dùng, MFA, thiết bị và đường dự phòng nếu IdP chính lỗi.
4. **Quyền được cấp:** role, resource, action, environment và thời hạn tối đa.
5. **Approval path:** phê duyệt thông thường, emergency approval và điều kiện một người kích hoạt.
6. **Thông báo:** kênh incident chính và kênh dự phòng.
7. **Thực hiện:** bước thao tác, dashboard, điều kiện dừng và cách bảo toàn evidence.
8. **Giám sát:** audit event, session/command record, alert và người theo dõi.
9. **Thu hồi:** gỡ role, đóng session, revoke token và rotation khi cần.
10. **Post-use review:** kiểm tra scope, activity, residual access, service state và follow-up.

Runbook phải trỏ tới kho lưu credential được kiểm soát, không chứa credential trực tiếp. Các lệnh hoặc bước thao tác cần được thử trong môi trường đại diện và được cập nhật khi IAM, cloud platform hoặc quy trình incident thay đổi.

## 11. Ví dụ: khôi phục Order API khi identity provider chính gặp sự cố

Giả sử Order API production ngừng nhận request vì một thay đổi IAM khiến workload không lấy được credential từ identity provider chính. Người trực cần truy cập control plane để khôi phục policy, nhưng chính workflow đăng nhập và approval thông thường cũng phụ thuộc vào identity provider đang lỗi.

**Chuẩn bị trước incident:** tổ chức đã định nghĩa trigger cho Sev-1 identity outage, chỉ định on-call lead và incident commander có thể kích hoạt đường truy cập dự phòng. Emergency role chỉ cho phép đọc policy và khôi phục một số binding được xác định trong runbook, giới hạn ở project/cluster của Order API. MFA dự phòng dùng phương thức độc lập và danh tính cá nhân có thể truy vết.

**Kích hoạt:** incident commander mở incident ID và xác nhận tác động. On-call lead yêu cầu emergency access với resource scope và lý do cụ thể. Nếu approval service cũng không khả dụng, policy cho phép người được chỉ định kích hoạt một lần, đồng thời gửi thông báo qua kênh dự phòng và yêu cầu review độc lập sau đó.

**Thực hiện:** quyền được cấp trong một cửa sổ ngắn đã định nghĩa. Người trực chỉ khôi phục binding liên quan, không thay đổi policy toàn account. Audit event được ghi vào đường lưu trữ độc lập; người giám sát theo dõi hành động và health check của API.

**Hết hạn và thu hồi:** sau khi workload lấy được credential và API phục hồi, người trực kết thúc session và thu hồi grant sớm. Hệ thống xác nhận role binding đã bị gỡ, token/session không còn quyền, không có service account hoặc key mới bị bỏ lại. Nếu emergency credential dự phòng đã được mở, owner kiểm tra và rotate theo quy trình.

**Post-use review:** nhóm so sánh effective permissions trước/sau, kiểm tra audit log, xác nhận trigger hợp lệ, đánh giá thời gian cấp quyền và kiểm tra mọi thay đổi IAM. Review phát hiện runbook cần bổ sung bước xác minh token đã phát hành trước khi expiry; owner được giao cập nhật và diễn tập lại.

Ví dụ này cho thấy emergency access phải hoạt động ngay cả khi hệ thống định danh chính gặp sự cố, nhưng vẫn cần danh tính truy vết được, scope giới hạn, audit độc lập và xác nhận thu hồi sau khi dịch vụ ổn định.

## 12. Diễn tập và kiểm tra định kỳ

### 12.1. Kiểm tra quy trình mà không tiết lộ credential

Có thể diễn tập workflow bằng tài khoản thử nghiệm hoặc môi trường đại diện, xác minh các bước request, approval, grant, expiry, revoke và audit. Không cần chia sẻ secret thật cho người tham gia chỉ để chứng minh quy trình hoạt động.

### 12.2. Kịch bản cần diễn tập

- Người trực được chỉ định kích hoạt emergency role trong incident.
- Người phê duyệt chính không sẵn sàng và phải dùng escalation path.
- Identity provider chính không khả dụng.
- Approval workflow hoặc audit backend chính gặp lỗi.
- Grant hết hạn khi session vẫn còn hoạt động.
- Người dùng cố gia hạn nhiều lần hoặc yêu cầu scope rộng hơn.
- Credential khẩn cấp có khả năng bị lộ và cần rotate.
- Quyền được cấp qua group/policy gián tiếp và cần kiểm tra residual access.

### 12.3. Kiểm tra expiry thực tế

Không chỉ xem cấu hình có trường `expires_at`. Tạo một grant thử nghiệm, chờ tới thời điểm hết hạn và xác minh effective access bị loại bỏ. Kiểm tra token, session, group membership và automation có tiếp tục dùng quyền hay không.

Nếu nền tảng không hỗ trợ thu hồi ngay, đo thời gian tối đa quyền còn hiệu lực và đánh giá xem có chấp nhận được với rủi ro hay cần thêm biện pháp như session termination hoặc credential rotation.

### 12.4. Kiểm tra đường audit dự phòng

Diễn tập khi audit backend chính không khả dụng. Xác minh event được ghi ở đâu, ai có thể truy cập, cách đồng bộ sau phục hồi và cách phát hiện khoảng trống. Không dùng một file cục bộ không được bảo vệ làm bằng chứng duy nhất.

### 12.5. Tần suất và trigger diễn tập lại

Đặt chu kỳ theo mức độ quan trọng của dịch vụ và rủi ro quyền. Diễn tập lại sau thay đổi IAM, identity provider, MFA, cloud account structure, incident workflow hoặc khi post-use review phát hiện vấn đề. Tài khoản khẩn cấp không được kiểm tra trong thời gian dài có thể hết hạn, mất quyền hoặc không còn tương thích với nền tảng.

## 13. Bằng chứng cho Operational Readiness Review

| Hạng mục | Bằng chứng cần chuẩn bị | Cách xác minh |
|---|---|---|
| Trigger và policy | Điều kiện kích hoạt, mức incident và hành động được phép | So sánh với incident classification và runbook |
| Ownership | Danh sách vai trò, người thay thế và escalation path | Tabletop khi owner chính vắng mặt |
| Least privilege | Role definition, resource/action scope và effective permission | Policy evaluation hoặc test account trong môi trường đại diện |
| Identity/MFA | Danh tính cá nhân, MFA và phương án khi IdP lỗi | Diễn tập login dự phòng không tiết lộ credential |
| Approval | Workflow thông thường, emergency approval và exception path | Kiểm tra audit record và notification |
| Time bound | Grant expiry, renewal, token/session lifetime | Thử grant hết hạn và xác minh effective access |
| Audit | Grant/revoke event, command/API audit và session evidence | Tái dựng một phiên sử dụng từ đầu đến cuối |
| Revocation | Quy trình gỡ role, đóng session, revoke token và rotate secret | So sánh IAM state trước/sau và kiểm tra residual access |
| Post-use review | Checklist, reviewer, deadline và action tracking | Review một lần diễn tập hoặc incident trước đó |
| Resilience | Đường truy cập/audit dự phòng khi IdP hoặc backend chính lỗi | Diễn tập failure scenario và xác minh evidence được bảo toàn |

### 13.1. Tiêu chí sẵn sàng

Quy trình quyền khẩn cấp có thể được xem là sẵn sàng khi:

- Có trigger rõ ràng và các trường hợp không được dùng break-glass.
- Có owner, người kích hoạt, người phê duyệt, executor và người review.
- Quyền được giới hạn theo resource, action, environment và thời hạn.
- Danh tính người sử dụng có thể truy vết; MFA và đường dự phòng đã được thử.
- Emergency credential được lưu giữ có kiểm soát và không xuất hiện trong tài liệu/log.
- Grant, renewal và expiry được tự động hóa hoặc có kiểm soát bù đã được chứng minh.
- Session, token, key và quyền gián tiếp được kiểm tra sau khi thu hồi.
- Audit hoạt động khi có sự cố ở hệ thống định danh hoặc logging chính.
- Có cảnh báo cho kích hoạt, gia hạn bất thường và expiry/revocation failure.
- Post-use review có thời hạn, owner và quy trình theo dõi phát hiện.
- Đã diễn tập các tình huống chính và lưu bằng chứng.

Nếu chỉ có tài khoản admin dự phòng nhưng không ai biết ai được mở, quyền tồn tại bao lâu hoặc cách kiểm tra sau sử dụng, dịch vụ chưa có quy trình emergency access đủ tin cậy.

## 14. Checklist trước production

### Chính sách và trách nhiệm

- [ ] Đã định nghĩa tình huống được phép kích hoạt quyền khẩn cấp.
- [ ] Đã phân biệt công việc thường ngày, JIT và break-glass.
- [ ] Có incident commander, approver, executor, reviewer và người thay thế.
- [ ] Có escalation path khi IdP hoặc approval workflow chính lỗi.
- [ ] Có giới hạn cho trường hợp một người phải tự kích hoạt.

### Quyền và xác thực

- [ ] Role chỉ cấp permission cần cho nhiệm vụ cụ thể.
- [ ] Scope theo resource, action, environment và data đã được review.
- [ ] Effective permission và quyền kế thừa đã được kiểm tra.
- [ ] Danh tính người dùng có thể truy vết và dùng MFA phù hợp.
- [ ] Emergency credential được lưu giữ, mở và rotate theo quy trình.
- [ ] Không có secret thật trong runbook, ticket hoặc log.

### Thời hạn và giám sát

- [ ] Mọi grant có expiry cụ thể và có cơ chế tự hết hạn.
- [ ] Gia hạn yêu cầu lý do, incident ID và review phù hợp.
- [ ] Token, session và automation lifetime đã được xem xét.
- [ ] Có alert cho grant, renewal, expiry và revocation failure.
- [ ] Audit có thể hoạt động khi hệ thống logging chính không khả dụng.

### Thu hồi và hậu kiểm

- [ ] Có quy trình revoke role, session, token và credential.
- [ ] Có kiểm tra quyền gián tiếp, key, account, network rule và job tồn dư.
- [ ] Có rotation khi emergency credential đã được mở hoặc nghi ngờ lộ.
- [ ] Có post-use review với thời hạn và reviewer độc lập.
- [ ] Có owner/due date cho mọi phát hiện chưa đạt.
- [ ] Đã diễn tập kích hoạt, expiry, revoke và audit.

## 15. Những sai lầm thường gặp

**Giữ tài khoản admin dùng chung thường trực.** Không thể truy vết người sử dụng và blast radius quá lớn. Dùng danh tính cá nhân hoặc quy trình mở credential có audit, giới hạn và rotation.

**Cấp quyền toàn môi trường vì đang có incident.** Incident không tự động biện minh cho quyền rộng. Ánh xạ hành động cần làm sang resource/action tối thiểu.

**Chỉ đặt expiry trên ticket.** Ticket đóng không làm role, token hoặc session mất hiệu lực. Kiểm tra effective access và cơ chế revoke thật.

**Cho rằng revoke role đóng session.** Token đã phát hoặc credential tạm có thể còn hiệu lực. Kiểm tra từng lớp xác thực và session.

**Phụ thuộc duy nhất vào IdP chính.** Nếu IdP là nguyên nhân sự cố, người trực không thể truy cập để khôi phục. Chuẩn bị đường dự phòng độc lập và diễn tập.

**Bỏ qua audit vì hệ thống log đang lỗi.** Cần đường ghi evidence dự phòng được bảo vệ và đồng bộ sau đó.

**Không kiểm tra quyền kế thừa.** Một role hẹp có thể nhận thêm quyền từ group hoặc wildcard. Xem effective permissions trước khi cấp.

**Tự gia hạn vô hạn.** Grant kéo dài làm tăng cửa sổ lạm dụng. Mỗi lần gia hạn cần lý do, owner và thời hạn mới.

**Không rotation sau khi mở emergency credential.** Credential có thể đã được nhìn thấy hoặc sao chép. Đánh giá exposure và rotate theo quy trình.

**Post-use review chỉ kiểm tra ticket.** Ticket không chứng minh quyền đã bị thu hồi. Đối chiếu IAM, token/session, credential, audit và cấu hình tài nguyên.

## 16. Duy trì quyền khẩn cấp trong vòng đời dịch vụ

Quyền khẩn cấp thay đổi khi tổ chức thay đổi ca trực, nhân sự, cấu trúc cloud account, cluster, database, identity provider hoặc hệ thống audit. Service owner và platform/security owner cần rà soát định kỳ danh sách người được kích hoạt, role, scope, thời hạn, MFA, đường dự phòng và retention của evidence.

Sau mỗi lần sử dụng hoặc diễn tập, cập nhật runbook và policy dựa trên bằng chứng. Nếu một quyền được dùng lặp lại cho công việc không còn khẩn cấp, xem xét tạo role tiêu chuẩn hoặc JIT workflow có approval phù hợp. Nếu expiry hoặc revoke không hoạt động như mong đợi, coi đó là vấn đề bảo mật cần xử lý trước khi tiếp tục dựa vào quy trình này.

Hồ sơ bàn giao dịch vụ nên liên kết tới policy emergency access, danh sách vai trò được phép, runbook, dashboard cảnh báo, nơi lưu credential được kiểm soát, quy trình rotation và mẫu post-use review. Người trực cần biết cách kích hoạt mà không phải tìm secret trong tài liệu, và người quản lý cần biết cách xác nhận quyền đã được đóng hoàn toàn.

Chuẩn bị quyền khẩn cấp tốt có nghĩa là có thể truy cập đúng lúc, đúng người, đúng tài nguyên và trong đúng khoảng thời gian. Khi trigger, least privilege, xác thực dự phòng, expiry, audit, revocation và post-use review được kiểm thử như một chuỗi hoàn chỉnh, đội ngũ có thể ứng phó incident nhanh mà vẫn duy trì khả năng kiểm soát và truy vết quyền đặc biệt.
