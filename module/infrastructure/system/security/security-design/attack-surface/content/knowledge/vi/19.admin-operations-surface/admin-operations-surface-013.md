# Quyền truy cập khẩn cấp (Break-glass access)

Break-glass access là cơ chế cấp quyền truy cập đặc biệt trong tình huống khẩn cấp khi quy trình truy cập quản trị thông thường không thể đáp ứng kịp thời hoặc chính hệ thống xác thực đang gặp sự cố. Cơ chế này có thể cho phép một số người được chỉ định truy cập tài khoản quản trị dự phòng, nâng quyền tạm thời hoặc sử dụng một đường truy cập độc lập để khôi phục dịch vụ và bảo vệ tài sản.

Quyền break-glass có tác động rất lớn. Nếu credential bị lộ, tài khoản bị dùng sai mục đích hoặc quy trình kích hoạt quá dễ dàng, kẻ tấn công có thể vượt qua các lớp kiểm soát thông thường. Nếu cơ chế không hoạt động khi cần, tổ chức có thể không khôi phục được hệ thống trong sự cố định danh, mạng, cloud control plane hoặc hệ thống quản trị.

Vì vậy, break-glass phải được thiết kế như một năng lực khẩn cấp có giới hạn: có điều kiện kích hoạt, người chịu trách nhiệm, phạm vi quyền, thời hạn, bằng chứng, giám sát, thu hồi và hậu kiểm. Cơ chế cần đủ độc lập để hoạt động khi một phần hạ tầng thông thường bị lỗi, đồng thời vẫn có khả năng xác thực người sử dụng và ghi nhận hành động.

Bài học này tập trung vào bề mặt tấn công của break-glass access trong quản trị ứng dụng, cloud, hạ tầng, danh tính và vận hành. Nội dung bao gồm use case, thiết kế identity, cấp quyền just-in-time, phê duyệt, vault, session recording, giám sát, xử lý sự cố và kiểm thử định kỳ.

## 1. Break-glass access là gì?

Break-glass access là quy trình truy cập đặc biệt được kích hoạt khi một sự cố nghiêm trọng khiến quy trình quản trị thông thường không khả dụng hoặc không đủ nhanh. Ví dụ:

- Identity provider chính bị gián đoạn và quản trị viên không thể đăng nhập.
- MFA service gặp sự cố ảnh hưởng tới tài khoản vận hành quan trọng.
- Cloud control plane hoặc công cụ quản trị tập trung bị lỗi.
- Một tài khoản quản trị bị khóa hoặc bị chiếm quyền và cần cô lập.
- Incident response cần quyền tạm thời để dừng truy cập độc hại hoặc khôi phục dịch vụ.
- Backup, network hoặc security control cần được sửa trong tình huống outage.
- Hệ thống PAM hoặc workflow approval chính không khả dụng.

Break-glass có thể được triển khai bằng tài khoản khẩn cấp riêng, credential được niêm phong trong vault, quy trình cấp quyền JIT độc lập hoặc một phương thức recovery được nhà cung cấp hỗ trợ. Lựa chọn phụ thuộc kiến trúc và mức độ sẵn sàng của hệ thống.

Break-glass không phải quyền quản trị thường trực để tiện xử lý công việc. Đây là ngoại lệ có thời hạn, cần lý do rõ ràng và phải được giám sát như một sự kiện bảo mật.

## 2. Phân biệt break-glass, emergency change và quyền quản trị thường ngày

| Cơ chế | Mục đích | Kiểm soát chính |
|---|---|---|
| Standard admin access | Công việc quản trị thường xuyên | RBAC, MFA, PAM, approval |
| Just-in-time elevation | Cấp quyền cao hơn trong thời gian ngắn | Eligibility, approval, TTL và auto-revoke |
| Break-glass access | Duy trì khả năng ứng phó khi quy trình thường bị gián đoạn | Trigger, alternate assurance, bounded privilege và review |
| Emergency change | Thay đổi hệ thống trong sự cố | Scope, owner, evidence và hậu kiểm |
| Recovery account | Khôi phục quyền truy cập vào identity/control plane | Credential custody, offline procedure và test |
| Service emergency identity | Workload khẩn cấp thực hiện thao tác tự động | Workload identity, narrow scope và secret lifecycle |

Các cơ chế có thể kết hợp nhưng không đồng nghĩa. Một emergency change có thể dùng break-glass identity; tuy nhiên, quyền truy cập và phê duyệt thay đổi vẫn cần được ghi nhận riêng.

Không dùng nhãn emergency để bỏ qua mọi policy. Chỉ những kiểm soát thực sự không thể áp dụng trong sự cố mới được thay thế bằng biện pháp bù trừ có thời hạn.

## 3. Vì sao break-glass là bề mặt tấn công có rủi ro cao?

Break-glass thường được thiết kế để có quyền cao và có thể hoạt động ngoài quy trình đăng nhập thông thường. Đây là mục tiêu hấp dẫn nếu attacker tìm cách chiếm quyền quản trị.

Rủi ro phổ biến:

- Tài khoản khẩn cấp có quyền quá rộng hoặc không hết hạn.
- Credential được lưu trong tài liệu, email, chat hoặc file chia sẻ.
- Nhiều người biết cùng một mật khẩu nên không thể quy trách nhiệm.
- Không có MFA hoặc cơ chế xác minh thay thế đủ mạnh.
- Trigger khẩn cấp không được định nghĩa, ai cũng có thể tự nhận sự cố.
- Người yêu cầu tự phê duyệt và tự thực thi thao tác nhạy cảm.
- Credential không được xoay vòng sau khi sử dụng.
- Session không được ghi nhận hoặc audit log có thể bị xóa.
- Alert gửi qua chính hệ thống đang bị gián đoạn.
- Tài khoản break-glass được dùng cho công việc thường ngày.
- Tài khoản dự phòng không được kiểm thử nên đến lúc sự cố lại không đăng nhập được.
- Quy trình recovery phụ thuộc hoàn toàn vào identity provider hoặc network đang gặp sự cố.
- Quyền khẩn cấp không được thu hồi sau khi sự cố kết thúc.
- Kẻ tấn công tạo outage giả để ép operator kích hoạt cơ chế.

Mức độ rủi ro phụ thuộc vào quyền, độ độc lập của cơ chế, khả năng phát hiện và thời gian tồn tại của quyền truy cập.

## 4. Xác định tình huống được phép kích hoạt

Tổ chức cần định nghĩa trigger trước khi xảy ra sự cố. Nếu không, quyết định kích hoạt dễ phụ thuộc cảm tính hoặc áp lực vận hành.

Các nhóm trigger có thể được chấp nhận:

- **Identity outage:** IdP, federation hoặc MFA service không khả dụng trên diện rộng.
- **Privileged account compromise:** tài khoản quản trị bị chiếm quyền hoặc cần cô lập khẩn cấp.
- **Critical service outage:** hệ thống trọng yếu không thể phục hồi qua quy trình vận hành bình thường.
- **Security containment:** cần chặn credential, network path hoặc quyền truy cập đang bị lạm dụng.
- **Recovery operation:** cần khôi phục backup, key, network hoặc control plane.
- **Control-plane failure:** công cụ quản trị hoặc PAM không thể thực hiện thao tác cần thiết.

Mỗi trigger cần có:

- Mức độ nghiêm trọng tối thiểu.
- Hệ thống hoặc tài sản bị ảnh hưởng.
- Bằng chứng về việc quy trình bình thường không khả dụng.
- Hành động tối thiểu cần thực hiện.
- Người được quyền yêu cầu.
- Người phê duyệt hoặc cơ chế phê duyệt thay thế.
- Thời hạn và điều kiện kết thúc.
- Kênh thông báo và hậu kiểm.

Không kích hoạt break-glass chỉ vì thao tác thường ngày mất thêm thời gian hoặc cần chờ approval.

## 5. Xây dựng ma trận tình huống và quyền cần thiết

Không phải mọi sự cố đều cần quyền root hoặc global administrator. Cần xác định trước quyền tối thiểu cho từng tình huống.

| Tình huống | Hành động cần thiết | Phạm vi quyền nên xem xét |
|---|---|---|
| IdP outage | Truy cập console recovery | Tài khoản recovery của control plane liên quan |
| Cloud workload outage | Khôi phục instance hoặc network | Quyền trên account/resource cụ thể |
| Credential compromise | Disable identity hoặc revoke session | Quyền identity containment |
| Logging outage | Khôi phục log pipeline | Quyền trên logging service |
| Backup recovery | Khôi phục dữ liệu được phê duyệt | Quyền restore theo vault và dataset |
| Network incident | Cô lập segment hoặc route | Quyền trên network scope xác định |
| KMS access failure | Khôi phục quyền dùng key | Quyền key recovery được tách biệt |

Với mỗi hàng, ghi rõ thao tác được phép, thao tác bị cấm, phạm vi môi trường, người chịu trách nhiệm và bằng chứng cần lưu. Quyền rộng chỉ nên được dùng khi không có cách cấp quyền hẹp hơn trong tình huống đó.

## 6. Kiến trúc break-glass và các thành phần tin cậy

Một kiến trúc cơ bản có thể gồm:

~~~mermaid
flowchart TD
    T[Incident trigger] --> R[Authorized requester]
    R --> V[Verify identity and incident]
    V --> P[Policy and approval]
    P --> C[Credential vault or JIT broker]
    C --> S[Short-lived privileged session]
    S --> A[Target admin plane]
    S --> L[Session and activity recording]
    A --> L
    L --> M[Independent monitoring]
    M --> O[Security / incident owner]
    O --> X[Revoke, rotate and close]
~~~

Các thành phần chính:

- Requester: người hoặc service đề xuất kích hoạt.
- Identity assurance: xác minh người yêu cầu.
- Policy engine: đánh giá trigger, scope và thời hạn.
- Approver: người có trách nhiệm chấp thuận.
- Credential vault hoặc JIT broker: cấp credential hoặc session.
- Target system: cloud, identity, network hoặc nền tảng cần thao tác.
- Session recording: lưu bằng chứng hoạt động.
- Independent monitoring: nhận cảnh báo ngoài đường vận hành chính.
- Recovery owner: chịu trách nhiệm thu hồi và đóng sự kiện.

Cần xác định dependency của từng thành phần. Nếu vault, IdP, network và audit đều phụ thuộc cùng một control plane, một sự cố có thể làm toàn bộ break-glass mất tác dụng.

## 7. Break-glass account và emergency identity

Một số nền tảng yêu cầu tài khoản emergency riêng, ví dụ tài khoản recovery của cloud organization hoặc identity tenant. Tài khoản này cần được quản lý như một tài sản đặc biệt.

Nguyên tắc:

- Tạo identity riêng cho mục đích emergency.
- Không dùng làm tài khoản quản trị hằng ngày.
- Không gắn email hoặc số điện thoại cá nhân làm phương thức recovery duy nhất.
- Giới hạn số lượng tài khoản dự phòng.
- Phân biệt tài khoản theo control plane nếu cần.
- Không dùng chung identity giữa nhiều tổ chức hoặc tenant.
- Đặt owner và người chịu trách nhiệm kiểm tra.
- Đặt tên dễ nhận biết trong audit nhưng không tiết lộ credential.
- Ghi nhận quyền hiệu lực và các dependency của account.
- Định kỳ xác minh account vẫn tồn tại, được bảo vệ và hoạt động.

Tài khoản emergency không nên có quyền cao hơn mức cần thiết cho tình huống dự kiến. Nếu nền tảng chỉ hỗ trợ một account có quyền rất rộng, cần tăng cường custody, approval, alerting và kiểm tra hậu sử dụng.

## 8. Identity assurance khi hệ thống xác thực chính gặp sự cố

Break-glass cần hoạt động khi một thành phần xác thực thông thường gặp lỗi, nhưng vẫn phải xác minh đúng người sử dụng.

Có thể thiết kế nhiều yếu tố độc lập:

- Hardware security key được đăng ký và lưu giữ theo quy trình.
- Credential recovery được niêm phong trong vault.
- Xác minh danh tính qua quy trình trực tiếp hoặc kênh độc lập.
- Approval của người thứ hai qua một kênh không phụ thuộc cùng IdP.
- Thiết bị quản trị chuyên dụng có kiểm soát.
- Certificate hoặc phương thức xác thực độc lập được nhà cung cấp hỗ trợ.

Không dùng câu hỏi bảo mật dễ đoán, mã dùng chung trong nhóm hoặc thông tin có thể lấy từ mạng xã hội làm yếu tố thay thế. Không gửi password hoặc recovery code qua chat/email thông thường.

Phương thức dự phòng cần được kiểm tra về độ độc lập. Hai kênh cùng dùng một IdP, một SIM hoặc một nhà cung cấp mạng không thực sự độc lập khi dependency đó gặp sự cố.

## 9. Tài khoản emergency khi IdP hoặc MFA outage

Nếu IdP hoặc MFA provider bị gián đoạn, tài khoản break-glass có thể là một đường truy cập trực tiếp được nhà cung cấp hỗ trợ. Cần thiết kế để không phụ thuộc vào chính dịch vụ đang lỗi.

Rà soát:

- Account có đăng nhập độc lập với federation chính không?
- Phương thức MFA dự phòng có còn phụ thuộc cùng provider không?
- Recovery code có được lưu trong vault độc lập không?
- Console hoặc endpoint đăng nhập có sẵn qua đường mạng dự phòng không?
- Có giới hạn theo thiết bị, địa điểm hoặc IP không?
- Người sử dụng có thể chứng minh danh tính ngoài IdP chính không?
- Audit event được gửi tới hệ thống độc lập như thế nào?
- Khi IdP phục hồi, có thể xác minh lại session và thu hồi quyền tạm không?

Không tắt MFA hoặc vô hiệu hóa policy toàn cục để khắc phục outage. Dùng account recovery riêng và phương thức thay thế được phê duyệt, với thời hạn và phạm vi cụ thể.

## 10. Just-in-time elevation và thời hạn quyền

Nếu hệ thống còn hoạt động, ưu tiên cấp quyền JIT thay vì chia sẻ mật khẩu của tài khoản quản trị thường trực.

JIT cần:

- Xác định role hoặc permission set cần cấp.
- Gắn quyền với requester và incident.
- Đặt thời hạn ngắn nhất có thể.
- Chỉ áp dụng cho resource và environment cần thiết.
- Tự động thu hồi khi hết hạn.
- Cho phép revoke sớm khi sự cố kết thúc.
- Không cho requester tự gia hạn vô hạn.
- Ghi lại approval và policy version.
- Cảnh báo khi quyền được cấp hoặc thu hồi.

TTL phải được enforce ở hệ thống đích hoặc broker cấp quyền. Chỉ ghi thời gian dự kiến trong ticket mà không tự động thu hồi không phải là time-bound access.

Nếu cần gia hạn, yêu cầu phải nêu lý do và đánh giá lại scope. Với quyền đặc biệt cao, cần approval mới.

## 11. Least privilege trong tình huống khẩn cấp

Áp lực thời gian không loại bỏ nguyên tắc quyền tối thiểu. Quyền khẩn cấp nên tương ứng với hành động cần làm, không mặc định cấp quyền quản trị toàn hệ thống.

Cách giới hạn:

- Chọn role theo task.
- Giới hạn account, subscription, project, tenant hoặc cluster.
- Giới hạn resource group, namespace hoặc network segment.
- Tách quyền read, change, delete và policy administration.
- Giới hạn thao tác có thể xóa log hoặc thay đổi audit.
- Dùng quyền chỉ đọc để chẩn đoán trước khi nâng quyền thay đổi.
- Tách quyền khôi phục dữ liệu khỏi quyền xóa backup.
- Dùng session ngắn và điều kiện theo thời gian.
- Cấp quyền theo bước khi sự cố tiến triển.

Nếu một thao tác đòi hỏi quyền rộng, ghi nhận lý do và biện pháp bù trừ. Không giữ quyền đó sau khi hoàn tất thao tác.

## 12. Phê duyệt hai người và cơ chế thay thế khi không có approver

Dual control giảm rủi ro một cá nhân tự kích hoạt và sử dụng quyền đặc biệt. Với thao tác production có tác động lớn, requester và approver nên là hai principal riêng biệt.

Quy trình chuẩn:

1. Requester tạo yêu cầu với incident ID, lý do và phạm vi.
2. Hệ thống xác minh requester đủ điều kiện.
3. Approver kiểm tra trigger, target, action và thời hạn.
4. Policy engine xác nhận quyền không vượt mức được phép.
5. Credential hoặc session được cấp.
6. Mọi thao tác được ghi nhận.
7. Quyền được thu hồi và sự kiện được hậu kiểm.

Trong tình huống có nguy cơ gây thiệt hại ngay lập tức và approver không thể liên lạc, có thể có emergency exception đã định nghĩa trước. Khi đó cần:

- Trigger rõ ràng và ngưỡng nghiêm trọng cao.
- Hạn chế hành động trong phạm vi containment tối thiểu.
- Gửi alert độc lập ngay khi kích hoạt.
- Yêu cầu hậu kiểm bởi người khác trong thời hạn quy định.
- Ghi lại lý do không có approval trước.
- Không dùng exception để thực hiện thay đổi tiện ích hoặc công việc thường ngày.

## 13. Credential custody và emergency vault

Credential khẩn cấp cần được bảo vệ khỏi truy cập trái phép nhưng vẫn có thể lấy được khi sự cố xảy ra.

Các nguyên tắc:

- Lưu trong enterprise vault hoặc phương thức custody được phê duyệt.
- Mã hóa và giới hạn quyền truy cập.
- Tách người quản lý vault khỏi người dùng credential khi có thể.
- Dùng dual control hoặc split knowledge cho credential có tác động rất cao.
- Ghi audit khi xem, checkout, export hoặc thay đổi secret.
- Không lưu plaintext trong file chia sẻ, wiki, ticket hoặc chat.
- Không lưu recovery code trên cùng thiết bị cần khôi phục.
- Có bản dự phòng được bảo vệ trong môi trường độc lập.
- Kiểm tra khả năng truy cập vật lý hoặc quy trình lấy credential.
- Xoay vòng sau mỗi lần sử dụng hoặc theo policy.

Nếu dùng phong bì niêm phong vật lý, cần kiểm soát vị trí lưu, người có quyền tiếp cận, số seal, lịch kiểm tra và quy trình thay thế. Phong bì niêm phong không tự chứng minh danh tính người mở hoặc đảm bảo credential chưa bị sao chép; cần audit và hậu kiểm.

## 14. Credential không nên dùng chung lâu dài

Một mật khẩu emergency dùng chung làm giảm khả năng quy trách nhiệm và khiến việc thu hồi khó khăn. Nếu nền tảng hỗ trợ, cấp credential hoặc session riêng theo từng người và từng lần kích hoạt.

Nếu bắt buộc phải dùng một emergency account chung:

- Giới hạn số người được phép checkout.
- Yêu cầu approval hoặc dual control.
- Ghi nhận ai nhận credential và thời điểm.
- Bắt buộc đổi credential ngay sau phiên.
- Thu hồi session và token đã phát hành.
- Kiểm tra audit của target system để liên kết hành động.
- Kiểm tra xem credential có bị sao chép hoặc lưu lại không.
- Không tái sử dụng credential cũ sau incident.

Không ghi password trong ticket để tạo lịch sử. Dùng secret reference và record checkout.

## 15. Break-glass cho cloud và control plane

Cloud control plane có thể quản lý nhiều account, subscription, project hoặc tenant. Một break-glass identity quá rộng có thể ảnh hưởng toàn bộ môi trường.

Thiết kế cần:

- Tách emergency identity theo organization hoặc control plane khi phù hợp.
- Xác định quyền ở management account và workload account.
- Bảo vệ root account hoặc owner account theo hướng dẫn của nhà cung cấp.
- Hạn chế access key dài hạn; ưu tiên console recovery và credential ngắn hạn nếu hỗ trợ.
- Không dùng emergency identity cho automation thường xuyên.
- Bật cảnh báo login và thao tác đặc quyền.
- Kiểm tra policy, federation và role trust sau khi sử dụng.
- Có quy trình rotate key, password và recovery factor.
- Bảo đảm audit được gửi tới log archive độc lập.
- Kiểm tra quyền có thể sửa logging, security policy hoặc tạo identity mới.

Không tạo thêm global administrator chỉ để dự phòng. Dùng cơ chế emergency access được nền tảng hỗ trợ và ghi rõ quyền thực tế.

## 16. Break-glass trong Kubernetes và hạ tầng nền tảng

Cluster emergency access có thể cần quyền vào API server, node, network hoặc storage. Đây là quyền có thể ảnh hưởng workload và dữ liệu của nhiều nhóm.

Rà soát:

- Emergency identity cho cluster API.
- Quyền RBAC cluster-wide và namespace-scoped.
- Service account và token recovery.
- Quyền truy cập control plane và node.
- Credential của kubelet và infrastructure provider.
- Quyền thao tác network policy, ingress và storage.
- Khả năng khôi phục etcd hoặc control plane.
- Audit policy và API server log.
- Cách cô lập workload độc hại mà không phá hủy bằng chứng.
- Cách revoke certificate, token và kubeconfig sau sự cố.

Không dùng kubeconfig quản trị cluster trong máy cá nhân hoặc repository. Credential khẩn cấp cần được lưu trong vault và cấp qua quy trình kiểm soát.

## 17. Break-glass cho database, KMS và backup

Các hệ thống dữ liệu và khóa mã hóa thường có quyền khó thay thế. Emergency access cần tách thao tác đọc, khôi phục, giải mã và xóa.

Với database:

- Tách emergency read access và emergency write/admin.
- Giới hạn database, schema và thời hạn.
- Ghi query/audit theo policy.
- Tránh dùng tài khoản DBA chung nếu có phương án riêng.
- Thu hồi session và credential sau khi dùng.

Với KMS/HSM:

- Tách key administration khỏi key usage.
- Không cho một identity vừa thay key policy vừa xóa audit.
- Kiểm tra dual control cho key deletion hoặc recovery.
- Bảo vệ recovery material và backup key.
- Ghi lại key operation và context.

Với backup:

- Tách quyền restore khỏi quyền xóa backup.
- Bảo vệ immutable backup và retention lock.
- Kiểm tra nguồn backup và tính toàn vẹn.
- Ghi nhận dataset, timestamp và destination restore.
- Không cho emergency identity xóa mọi bản backup để giải phóng dung lượng.

## 18. Đường mạng và thiết bị quản trị dự phòng

Break-glass có thể thất bại nếu đường truy cập phụ thuộc vào mạng đang gặp sự cố. Cần đánh giá network dependency cùng identity dependency.

Có thể cần:

- Management network hoặc out-of-band path.
- Thiết bị quản trị được quản lý riêng.
- Bastion hoặc privileged access workstation.
- VPN hoặc kết nối thay thế đã kiểm thử.
- DNS và certificate path độc lập.
- Kênh liên lạc incident không phụ thuộc hệ thống chính.
- Quy trình physical access được kiểm soát nếu phù hợp.

Không mở rộng firewall hoặc public management endpoint chỉ để tạo đường dự phòng. Đường truy cập thay thế phải có allowlist, xác thực, logging và thời hạn. Thiết bị dự phòng cần được vá lỗi, mã hóa và kiểm kê như tài sản production.

## 19. Session recording và command accountability

Session recording giúp tái dựng hành động trong phiên khẩn cấp. Nó đặc biệt quan trọng khi credential chung hoặc quyền rất cao được sử dụng.

Nên ghi nhận:

- Principal và phương thức xác thực.
- Incident/request ID và approver.
- Thời điểm bắt đầu, kết thúc và thời lượng.
- Target system, account và resource scope.
- Session ID, source device và network context.
- Lệnh hoặc hành động quản trị theo khả năng nền tảng.
- Kết quả, lỗi và thay đổi cấu hình.
- Credential checkout và revoke event.
- Người dừng phiên và lý do.

Recording cần được bảo vệ chống sửa/xóa, giới hạn quyền xem và có retention phù hợp. Không ghi plaintext secret, recovery code hoặc dữ liệu nhạy cảm ngoài nhu cầu audit. Nếu session recording không khả dụng trong outage, dùng biện pháp bù trừ đã định nghĩa như command log, dual observer hoặc manual activity record; sau đó đối chiếu audit của target system.

## 20. Kênh cảnh báo độc lập

Nếu break-glass được kích hoạt khi hệ thống chính bị xâm nhập, alert không nên chỉ dựa vào cùng hệ thống logging hoặc chat có thể bị attacker kiểm soát.

Thiết kế:

- Gửi thông báo tới security operations và incident owner qua kênh độc lập.
- Có alert cho checkout, login, privilege elevation và session start.
- Cảnh báo khi account emergency được sử dụng ngoài maintenance/test window.
- Gửi event tới log archive hoặc SIEM tách quyền quản trị.
- Theo dõi thay đổi email, MFA, recovery method và credential.
- Cảnh báo khi audit pipeline bị tắt hoặc không nhận event.
- Có contact tree và escalation khi không xác nhận alert.
- Kiểm thử alert delivery định kỳ.

Không để một người có quyền break-glass đồng thời có thể tắt mọi kênh cảnh báo mà không tạo alert độc lập.

## 21. Giám sát và phát hiện sử dụng bất thường

Mỗi lần sử dụng break-glass cần được coi là một sự kiện bảo mật có mức ưu tiên cao. Theo dõi cả việc đăng nhập thành công, thất bại và thay đổi liên quan.

Tín hiệu cần giám sát:

- Login từ vị trí, thiết bị hoặc thời điểm bất thường.
- Nhiều lần đăng nhập thất bại.
- Credential được checkout nhưng không có incident hợp lệ.
- Session vượt thời hạn.
- Quyền được mở rộng ngoài request.
- Tạo identity hoặc credential mới.
- Thay đổi MFA, federation, audit hoặc logging.
- Thay đổi network control hoặc security policy.
- Truy cập dữ liệu ngoài scope.
- Credential không được rotate sau phiên.
- Break-glass được sử dụng lặp lại trong công việc thường ngày.
- Tài khoản emergency không hoạt động trong lần test định kỳ.

Alert cần chỉ rõ owner, runbook và cách containment. Một login thành công không đủ để kết luận sự cố đã được xử lý; cần đánh giá các hành động thực hiện sau đó.

## 22. Quy trình kích hoạt break-glass

Một quy trình thực tế nên được viết trước và có thể thực hiện khi một số công cụ thông thường không khả dụng.

Các bước:

1. Xác định sự cố và hệ thống đang bị ảnh hưởng.
2. Kiểm tra có phương án quản trị thông thường hoặc JIT thay thế không.
3. Tạo incident record bằng kênh đang khả dụng.
4. Xác minh requester và điều kiện kích hoạt.
5. Xác định hành động tối thiểu, target và scope.
6. Yêu cầu approval hoặc áp dụng emergency exception đã định nghĩa.
7. Checkout credential hoặc cấp session có thời hạn.
8. Xác minh target và quyền hiệu lực trước thao tác.
9. Thực hiện các hành động cần thiết, ghi lại request/session ID.
10. Theo dõi tác động và dừng khi mục tiêu khẩn cấp đạt được.
11. Revoke session, token và quyền tạm.
12. Rotate credential nếu policy yêu cầu.
13. Hậu kiểm và đối chiếu audit.

Nếu không thể tạo ticket trong hệ thống chính, dùng incident reference tạm theo quy trình offline và đồng bộ lại sau khi hệ thống phục hồi.

## 23. Kết thúc phiên, thu hồi và xoay vòng

Break-glass không kết thúc khi operator đăng xuất. Token, key, session, role assignment và credential có thể vẫn còn hiệu lực.

Danh sách kết thúc:

- Revoke session và refresh token.
- Xóa JIT role assignment hoặc temporary policy.
- Disable hoặc rotate credential đã checkout.
- Thu hồi certificate hoặc recovery factor nếu có nguy cơ lộ.
- Xác minh không còn access key, API token hoặc service account mới ngoài kế hoạch.
- Kiểm tra thay đổi MFA, federation, trust và password reset.
- Kiểm tra network rule, firewall và temporary endpoint.
- Xóa temporary account hoặc quyền tạm.
- Xác minh audit và recording đã được lưu.
- Cập nhật inventory và trạng thái break-glass account.
- Đóng exception và đặt ngày review tiếp theo.

Auto-expiry nên được cấu hình để quyền tự hết hạn. Tuy nhiên, cần kiểm tra cả token hoặc session đã phát hành trước khi role bị thu hồi; không giả định xóa role luôn chấm dứt mọi session hiện có.

## 24. Hậu kiểm và đối soát

Mọi lần sử dụng cần được hậu kiểm bởi người có trách nhiệm, kể cả khi hành động diễn ra đúng quy trình.

Hậu kiểm nên xác minh:

- Trigger có hợp lệ không?
- Requester và approver có đúng thẩm quyền không?
- Scope có vượt quá yêu cầu không?
- Hành động nào đã thực hiện và kết quả ra sao?
- Có thay đổi ngoài kế hoạch không?
- Có credential hoặc dữ liệu nào bị lộ không?
- Log và session recording có đầy đủ không?
- Quyền và session đã được thu hồi chưa?
- Credential đã được rotate khi cần chưa?
- Có dấu hiệu attacker lợi dụng sự cố để duy trì quyền không?
- Runbook có điểm nào gây chậm hoặc không thể thực hiện?
- Có remediation hoặc owner/deadline nào cần theo dõi?

Hậu kiểm không nhằm quy lỗi cho operator đã hành động theo quy trình. Mục tiêu là xác minh tính toàn vẹn, phát hiện lạm dụng và cải thiện cơ chế khẩn cấp.

## 25. Kiểm thử break-glass định kỳ

Một tài khoản không được thử nghiệm có thể hết hạn, sai password, mất MFA factor hoặc phụ thuộc vào dịch vụ đã thay đổi. Cần kiểm thử để bảo đảm cơ chế thực sự hoạt động.

Các hoạt động kiểm thử:

- Xác minh credential hoặc recovery method còn dùng được.
- Xác minh người giữ credential và approver còn đúng.
- Kiểm tra kênh liên lạc độc lập.
- Thực hiện login test trong môi trường hoặc quy trình được phê duyệt.
- Xác minh alert khi account được sử dụng.
- Kiểm tra session recording và audit event.
- Xác minh quyền thực tế và scope.
- Kiểm tra auto-expiry và revoke.
- Diễn tập khi IdP hoặc MFA provider không khả dụng.
- Kiểm tra quy trình offline khi ticketing hoặc chat chính bị lỗi.
- Xác minh credential được rotate sau test nếu cần.
- Ghi lại thời gian khôi phục và các bước bị chặn.

Không thực hiện thao tác phá hoại hoặc thay đổi production chỉ để kiểm tra account. Dùng test target, dry-run hoặc thao tác read-only phù hợp.

## 26. Tabletop exercise và tình huống giả lập

Tabletop giúp kiểm tra vai trò và quyết định mà không cần thực hiện thao tác đặc quyền thật.

Một số tình huống:

- IdP chính mất khả năng xác thực trong giờ cao điểm.
- MFA provider bị outage trên diện rộng.
- Tài khoản global administrator bị chiếm quyền.
- Vault chính không truy cập được.
- Cloud console bị gián đoạn nhưng API còn hoạt động.
- Network management plane bị cô lập.
- Emergency account login phát sinh alert lúc không có incident.
- Người giữ credential không thể liên lạc.
- Hai người phê duyệt không thể cùng xác nhận.
- Break-glass session bị gián đoạn giữa lúc khôi phục.

Đánh giá:

- Người tham gia có biết trigger và vai trò không?
- Có thể xác minh danh tính qua kênh dự phòng không?
- Credential có thể được lấy trong thời gian mục tiêu không?
- Quyền có đúng scope không?
- Alert có tới người trực không?
- Có cách dừng và revoke session không?
- Có bằng chứng để hậu kiểm không?
- Có phương án khi một dependency độc lập cũng gặp lỗi không?

Ghi lại gap, owner, deadline và lần kiểm tra tiếp theo.

## 27. Sai lầm thường gặp

**Dùng break-glass cho công việc thường ngày.** Điều này làm mờ dấu hiệu khẩn cấp và mở rộng quyền không cần thiết. Tách tài khoản và workflow vận hành thông thường.

**Tạo một tài khoản có quyền toàn cục rồi bỏ quên.** Quyền lớn và credential cũ là mục tiêu có giá trị cao. Review quyền, custody và login alert định kỳ.

**Lưu password trong wiki hoặc chat.** Người đọc ngoài dự kiến có thể sao chép credential. Dùng vault và checkout có audit.

**Dùng chung credential mà không ghi nhận người sử dụng.** Không thể quy trách nhiệm hoặc thu hồi theo cá nhân. Dùng identity riêng khi hỗ trợ, nếu không thì dual control và session recording.

**Tắt MFA để vượt qua outage.** Có thể làm giảm bảo đảm xác thực trên diện rộng. Dùng phương thức recovery độc lập được phê duyệt.

**Cho requester tự approve mọi thao tác.** Một tài khoản bị chiếm có thể tự cấp quyền. Tách requester, approver và executor.

**Không đặt TTL.** Quyền khẩn cấp có thể tồn tại lâu sau incident. Enforce auto-expiry và kiểm tra session/token còn sống.

**Chỉ ghi log trong hệ thống đang gặp sự cố.** Bằng chứng có thể mất cùng hệ thống. Gửi audit và alert tới nơi độc lập.

**Không rotate credential sau khi dùng.** Không biết credential đã bị sao chép hay chưa. Rotate hoặc re-issue theo policy sau mỗi lần sử dụng.

**Không kiểm thử vì sợ làm gián đoạn.** Account có thể hỏng mà không ai biết. Dùng test plan và thao tác read-only có kiểm soát.

**Coi đăng xuất là thu hồi hoàn toàn.** Token, key và role assignment có thể vẫn hiệu lực. Revoke session, token, quyền và credential riêng.

**Không hậu kiểm emergency exception.** Ngoại lệ có thể trở thành lối tắt lâu dài. Review, đóng exception và cập nhật policy sau incident.

## 28. Checklist rà soát break-glass access

- [ ] Đã xác định tình huống và trigger được phép kích hoạt.
- [ ] Break-glass được tách khỏi tài khoản quản trị thường ngày.
- [ ] Mỗi emergency identity có owner và mục đích rõ ràng.
- [ ] Quyền được giới hạn theo hệ thống, account, resource và hành động.
- [ ] Có phương thức identity assurance độc lập với IdP chính.
- [ ] Credential được lưu trong vault hoặc custody được phê duyệt.
- [ ] Không lưu password hoặc recovery code trong chat, email, wiki hay repository.
- [ ] Requester, approver và executor được tách khi phù hợp.
- [ ] Emergency exception có trigger, scope, TTL và hậu kiểm.
- [ ] JIT elevation có auto-expiry và revoke.
- [ ] Cloud, Kubernetes, database, KMS và backup có recovery procedure phù hợp.
- [ ] Network/management path dự phòng đã được bảo vệ và kiểm thử.
- [ ] Session recording và audit được gửi tới nơi độc lập.
- [ ] Alert phát sinh khi checkout, login, elevation và policy change.
- [ ] Quyền xem và xóa audit được tách khỏi quyền break-glass.
- [ ] Credential được rotate sau khi sử dụng theo policy.
- [ ] Session, token, role assignment và temporary endpoint được thu hồi.
- [ ] Có hậu kiểm, reconciliation và incident owner.
- [ ] Có lịch kiểm thử account, recovery factor và alert.
- [ ] Có tabletop exercise cho IdP, MFA, vault và network outage.
- [ ] Exception có owner, expiry và remediation deadline.

## 29. Đầu ra cần có

Một hoạt động rà soát break-glass access nên tạo ra:

1. **Break-glass inventory:** account, identity, owner, system, environment và purpose.
2. **Activation matrix:** trigger, severity, requester, approver và điều kiện kết thúc.
3. **Privilege matrix:** action, resource, environment, scope và TTL.
4. **Identity assurance design:** primary/fallback authentication, MFA và recovery factor.
5. **Credential custody procedure:** vault, dual control, checkout, storage và rotation.
6. **Dependency map:** IdP, MFA, PAM, vault, network, console và audit dependency.
7. **Emergency workflow:** request, approval, checkout, session, revoke và hậu kiểm.
8. **Session recording standard:** event, command/activity, access, retention và reviewer.
9. **Independent alerting plan:** channel, recipient, escalation và acknowledgement.
10. **Revocation checklist:** session, token, role, key, certificate, firewall và temporary account.
11. **Test plan:** login, scope, alert, expiry, recovery và credential rotation.
12. **Tabletop scenarios:** outage, compromise, vault failure và unavailable approver.
13. **Incident playbook:** containment, recovery, evidence preservation và reconciliation.
14. **Exception register:** legacy emergency account, broad privilege, missing MFA và remediation deadline.

Các đầu ra phải liên kết tình huống khẩn cấp với identity, quyền, credential, target system, người phê duyệt, session và bằng chứng. Khi một sự cố xảy ra, nhóm vận hành cần biết ai được kích hoạt, phải xác minh bằng cách nào, quyền nào được cấp, cách theo dõi và cách đóng quyền sau đó.

Break-glass access là một phần của khả năng phục hồi và kiểm soát quản trị. Khi trigger được định nghĩa, danh tính được xác minh qua kênh phù hợp, quyền có phạm vi và thời hạn, credential được bảo vệ, session được giám sát độc lập và mọi quyền tạm được thu hồi có kiểm chứng, tổ chức có thể xử lý sự cố nghiêm trọng mà không biến cơ chế khẩn cấp thành một cửa quản trị không kiểm soát.

