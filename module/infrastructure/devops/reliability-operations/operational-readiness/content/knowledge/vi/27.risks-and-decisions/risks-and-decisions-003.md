# Đánh giá biện pháp bù đắp và giới hạn của chúng

Một dịch vụ có thể chưa đáp ứng được một kiểm soát bảo mật hoặc vận hành theo thiết kế chuẩn. Ví dụ, một ứng dụng cũ chưa hỗ trợ MFA, một hệ thống không thể bật mã hóa ở cấp trường dữ liệu, một dependency bên thứ ba chưa cung cấp audit log đủ chi tiết, hoặc một thành phần dự phòng chưa thể được triển khai trong thời gian ngắn. Trong những trường hợp này, tổ chức có thể áp dụng **biện pháp bù đắp (compensating control)** để giảm khả năng xảy ra sự cố hoặc hạn chế tác động trong khi xử lý nguyên nhân gốc.

Biện pháp bù đắp chỉ có ý nghĩa khi nó xử lý được rủi ro cụ thể mà kiểm soát còn thiếu tạo ra. Một firewall bổ sung, một dashboard mới hoặc một quy trình phê duyệt thủ công không tự động tương đương với kiểm soát ban đầu. Cần xác định tài sản và luồng nghiệp vụ được bảo vệ, threat scenario, mục tiêu kiểm soát, mức bao phủ, khả năng bị né tránh, độ tin cậy khi vận hành, dependency và bằng chứng kiểm thử. Sau đó mới đánh giá rủi ro còn lại và quyết định có thể chấp nhận trong phạm vi nào.

**Đánh giá biện pháp bù đắp (compensating-control assessment)** là quá trình xác định liệu một hoặc nhiều kiểm soát thay thế có giảm rủi ro đến mức được tổ chức chấp nhận hay không, trong điều kiện và thời hạn xác định. Đánh giá này phải xem cả thiết kế lẫn hiệu lực vận hành. Một biện pháp có vẻ hợp lý trên sơ đồ nhưng không có owner, không được giám sát hoặc không thể phát hiện khi thất bại thì không tạo ra mức bảo vệ đáng tin cậy.

Trong Operational Readiness Review (ORR), nhóm cần chứng minh kiểm soát bắt buộc đã được đáp ứng hoặc có biện pháp thay thế được đánh giá, kiểm thử, phê duyệt đúng thẩm quyền và giới hạn thời gian. Hồ sơ phải nêu rõ residual risk, điều kiện vận hành, trigger dừng, kế hoạch khắc phục và bằng chứng theo dõi. Việc có một exception ticket hoặc chữ ký chấp nhận rủi ro không chứng minh biện pháp bù đắp hiệu quả.

Trong module **DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS**, đánh giá biện pháp bù đắp kết nối quản trị rủi ro với quyết định triển khai và bàn giao. Mục tiêu là hiểu rõ kiểm soát nào đang bảo vệ dịch vụ, nó có thể thất bại ra sao, giới hạn của nó nằm ở đâu và ai có quyền quyết định mức rủi ro còn lại.

## 1. Phân biệt rủi ro, kiểm soát và biện pháp bù đắp

Các khái niệm phải được tách bạch để tránh đánh giá sai:

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| Risk | Khả năng một sự kiện gây tác động đến mục tiêu | Tài khoản quản trị bị chiếm quyền |
| Threat | Tác nhân hoặc điều kiện có thể gây hại | Phishing, malware, insider misuse |
| Vulnerability | Điểm yếu có thể bị khai thác | Ứng dụng không hỗ trợ MFA |
| Control objective | Kết quả bảo vệ cần đạt | Chỉ người được xác minh mới truy cập được chức năng quản trị |
| Primary control | Kiểm soát được thiết kế để đạt mục tiêu | MFA chống phishing tại điểm đăng nhập |
| Compensating control | Kiểm soát thay thế hoặc bổ sung để giảm cùng rủi ro | PAM, JIT access, bastion và session recording |
| Residual risk | Rủi ro còn lại sau khi áp dụng kiểm soát | Kẻ tấn công vẫn có thể lạm dụng phiên quản trị đã được cấp |
| Risk acceptance | Quyết định có thẩm quyền chấp nhận residual risk | Cho phép vận hành trong 30 ngày với điều kiện giám sát |
| Control exception | Sai lệch được ghi nhận so với yêu cầu kiểm soát | Chưa triển khai MFA trên một legacy endpoint |
| Remediation | Công việc xử lý nguyên nhân hoặc khôi phục kiểm soát chuẩn | Nâng cấp ứng dụng để hỗ trợ MFA |

Biện pháp bù đắp không xóa vulnerability. Nó thay đổi khả năng khai thác, khả năng phát hiện hoặc mức tác động. Nếu hệ thống chưa hỗ trợ MFA, việc đặt hệ thống sau một bastion có thể giảm khả năng truy cập trực tiếp, nhưng không biến ứng dụng thành hệ thống có MFA.

Không được dùng từ "đã mitigated" nếu chỉ mới tạo ticket hoặc viết runbook. Cần phân biệt planned, implemented, tested, operating, monitored và accepted.

## 2. Xác định rủi ro cụ thể trước khi chọn biện pháp

Không bắt đầu bằng việc liệt kê công cụ có sẵn rồi tìm lý do để dùng chúng. Bắt đầu bằng một risk scenario có thể hiểu và kiểm tra.

Một risk scenario nên có:
- Tài sản, dữ liệu hoặc business process bị ảnh hưởng.
- Threat actor hoặc nguồn gây sự cố.
- Vulnerability hoặc điều kiện làm sự kiện có thể xảy ra.
- Sự kiện không mong muốn.
- Tác động đến confidentiality, integrity, availability, safety hoặc nghĩa vụ.
- Phạm vi và dependency.
- Các kiểm soát hiện có.
- Mức rủi ro trước và sau kiểm soát.

Ví dụ:

~~~text
Asset: Production administration interface
Threat: Attacker obtains a privileged user's password
Weakness: Legacy interface does not support MFA
Event: Attacker signs in and changes production configuration
Impact: Service outage, data exposure or unauthorized change
Existing controls: Corporate identity, network firewall and audit logs
Risk question: Can alternative controls reduce unauthorized access and
limit the impact while MFA support is being implemented?
~~~

Scenario cần đủ cụ thể để đánh giá kiểm soát. "Có rủi ro bảo mật cao" không cho biết biện pháp nào có thể làm giảm rủi ro hoặc cần bằng chứng gì.

## 3. Xác định phạm vi và ranh giới tin cậy

Một kiểm soát chỉ bảo vệ được phạm vi mà nó thực sự bao phủ. Cần lập bản đồ:
- Service, component và environment.
- API, UI, administrative endpoint và management plane.
- User, workload identity và service account.
- Network zone, region và external connection.
- Data store, backup và replication path.
- Vendor, managed service và shared responsibility.
- Operational workflow và break-glass path.
- Những luồng truy cập bỏ qua control point.

Ví dụ, bastion có thể bảo vệ truy cập SSH vào server nhưng không bảo vệ API quản trị trên Internet. VPN có thể giới hạn network access nhưng không chứng minh người dùng đang điều khiển thiết bị an toàn. PAM có thể quản lý credential nhưng không tự ngăn một session hợp lệ thực hiện hành động sai.

Đánh giá phải liệt kê cả đường đi chính, đường đi phụ, automation, support access và emergency path. Một control có thể rất hiệu quả ở luồng chính nhưng bị vô hiệu hóa bởi một endpoint cũ hoặc tài khoản dịch vụ không được quản lý.

## 4. Xác định mục tiêu kiểm soát cần được duy trì

Biện pháp bù đắp cần được so sánh với mục tiêu kiểm soát, không chỉ với tên hoặc hình thức của công nghệ.

Ví dụ mục tiêu:
- Xác minh danh tính người dùng trước khi cấp quyền.
- Giới hạn quyền theo nhiệm vụ và thời gian.
- Ngăn truy cập trực tiếp từ mạng không tin cậy.
- Phát hiện hành vi quản trị bất thường.
- Bảo vệ dữ liệu khỏi đọc hoặc sửa trái phép.
- Giữ khả năng khôi phục khi một vùng lỗi.
- Bảo đảm hành động quan trọng có người phê duyệt độc lập.
- Phát hiện và xử lý sai lệch trong thời gian quy định.

Một primary control có thể đạt nhiều mục tiêu cùng lúc. Một compensating control thường chỉ thay thế được một phần. Hãy tách control objective thành các kết quả có thể xác minh, sau đó đánh giá từng kết quả riêng.

## 5. Khi nào cần xem xét biện pháp bù đắp

Các tình huống thường gặp:
- Công nghệ cũ chưa hỗ trợ một control chuẩn.
- Thay đổi kiến trúc cần thời gian hoặc cửa sổ bảo trì.
- Dependency hoặc vendor chưa cung cấp capability cần thiết.
- Một control tạm thời bị gián đoạn nhưng cần duy trì dịch vụ.
- Có constraint về tương thích, thiết bị hoặc quy trình nghiệp vụ.
- Rủi ro mới xuất hiện trước khi remediation hoàn tất.
- Recovery environment chưa đạt cùng mức hardening với primary.
- Một biện pháp chuẩn không thể áp dụng cho một nhóm tài sản đặc thù.

Không nên dùng compensating control để kéo dài vô thời hạn một khoản nợ kỹ thuật chỉ vì nó tiện vận hành. Mọi biện pháp tạm thời cần có lý do, thời hạn, owner và điều kiện kết thúc.

Nếu control chuẩn là yêu cầu pháp lý, hợp đồng hoặc điều kiện bắt buộc, cần xác minh có cơ chế thay thế được chấp nhận hay không. Không được tự suy ra rằng một control khác "tương đương" nên có thể bỏ qua nghĩa vụ.

## 6. Phân biệt control thay thế và control bổ sung

**Control thay thế (substitute control)** được dùng để đạt một mục tiêu mà primary control chưa thể thực hiện. Nó cần được đánh giá về mức tương đương, phạm vi và giới hạn.

**Control bổ sung (additional control)** tăng thêm lớp bảo vệ cho primary control đang tồn tại. Nó có thể giảm rủi ro nhưng không nhất thiết thay thế được control bị thiếu.

Ví dụ:
- MFA và phishing-resistant authentication có thể là control xác minh bổ sung ở điểm đăng nhập.
- Bastion và IP allowlist giới hạn đường truy cập nhưng không thay thế hoàn toàn xác minh danh tính đa yếu tố.
- Session recording hỗ trợ điều tra và accountability nhưng không tự ngăn credential theft.
- Dual approval có thể giảm nguy cơ thay đổi đơn phương nhưng không bảo vệ mọi thao tác đọc dữ liệu.

Trong hồ sơ, ghi rõ biện pháp là substitute hay additional. Không cộng số lượng control để suy ra mức bảo vệ. Ba control phụ thuộc cùng một identity provider có thể cùng thất bại trong một sự cố.

## 7. Tiêu chí đánh giá mức tương đương

Một biện pháp bù đắp có thể được xem là phù hợp khi đáp ứng đủ các chiều đánh giá sau:

| Chiều đánh giá | Câu hỏi |
|---|---|
| Objective coverage | Nó xử lý đúng control objective nào? |
| Scope coverage | Nó bao phủ bao nhiêu user, endpoint, workload và data path? |
| Preventive strength | Nó ngăn sự kiện xảy ra đến mức nào? |
| Detection capability | Nếu bị vượt qua, có phát hiện kịp thời không? |
| Response capability | Có thể containment hoặc khôi phục trong thời gian cần thiết không? |
| Independence | Nó có cùng dependency hoặc failure mode với control bị thiếu không? |
| Bypass resistance | Có đường đi nào bỏ qua nó không? |
| Operational reliability | Nó có hoạt động liên tục và có owner không? |
| Evidence quality | Có bằng chứng test và telemetry đáng tin cậy không? |
| Timeliness | Nó có hiệu lực trước khi rủi ro xuất hiện và duy trì đúng thời hạn không? |
| Reversibility | Có thể tắt, thu hồi hoặc phục hồi an toàn không? |
| Residual risk | Rủi ro còn lại có nằm trong risk appetite và authority không? |

Không nên dùng một điểm tổng hợp duy nhất nếu nó che khuất một chiều quan trọng. Ví dụ, control có detection tốt nhưng không có cách containment trong thời gian chấp nhận được vẫn có thể không phù hợp với rủi ro availability nghiêm trọng.

## 8. Đánh giá coverage và khoảng trống

Coverage cần được đo theo đối tượng và luồng thực tế:
- Tỷ lệ tài khoản privileged nằm sau PAM.
- Tỷ lệ endpoint chỉ truy cập qua bastion.
- Tỷ lệ secret được quản lý trong vault.
- Tỷ lệ hành động quan trọng có dual approval.
- Tỷ lệ log quan trọng được thu thập và cảnh báo.
- Tỷ lệ workload có policy được áp dụng.
- Tỷ lệ environment có control đồng nhất.
- Tỷ lệ vendor access được kiểm soát.

Ví dụ, PAM bảo vệ 98% tài khoản quản trị nhưng 2% còn lại là tài khoản break-glass có quyền cao, không có expiry và không có alert. Không thể kết luận coverage tốt chỉ dựa trên tỷ lệ 98%; nhóm còn lại có thể chiếm phần lớn residual risk.

Ghi cả số lượng và mức độ quan trọng của ngoại lệ. Coverage theo count không phản ánh risk-weighted coverage. Một tài khoản có quyền xóa backup có thể quan trọng hơn hàng trăm tài khoản chỉ đọc.

## 9. Phân tích threat path và khả năng bị né tránh

Hãy xem xét cách threat actor có thể đi vòng qua biện pháp bù đắp:
- Truy cập endpoint khác không qua bastion.
- Dùng service account hoặc API token không nằm trong PAM.
- Khai thác tài khoản local hoặc default credential.
- Dùng session cũ hoặc token chưa hết hạn.
- Lạm dụng quyền của người phê duyệt.
- Thay đổi allowlist hoặc policy qua management plane khác.
- Dùng vendor support access.
- Khôi phục từ snapshot có cấu hình cũ.
- Tắt agent hoặc log forwarding.
- Khai thác đường break-glass không được giám sát.

Threat path nên được vẽ từ điểm vào đến tài sản và hành động có tác động. Kiểm soát chỉ có giá trị nếu nó chặn, phát hiện hoặc giới hạn được đường đi thực tế.

~~~mermaid
flowchart TD
    A[Stolen privileged password] --> B{Access route}
    B --> C[Legacy admin endpoint]
    B --> D[API or service account]
    B --> E[Vendor support path]
    C --> F[Network restriction]
    F --> G[Privileged access gateway]
    G --> H[Time-bound session]
    H --> I[Production change]
    D --> J[Identity and token controls]
    E --> K[Vendor approval and monitoring]
    J --> I
    K --> I
    I --> L[Audit and anomaly detection]
    L --> M[Containment and review]
~~~

Sơ đồ cần được điều chỉnh theo kiến trúc thật. Mục tiêu là phát hiện các nhánh không đi qua compensating control và các điểm có chung dependency.

## 10. Phân loại preventive, detective và corrective control

Biện pháp bù đắp có thể tác động ở các giai đoạn khác nhau:

| Loại | Mục tiêu | Ví dụ |
|---|---|---|
| Preventive | Ngăn hoặc giảm khả năng sự kiện xảy ra | Network allowlist, JIT access, approval gate |
| Detective | Phát hiện hành vi hoặc trạng thái bất thường | Session recording review, alert, integrity monitoring |
| Corrective | Hạn chế tác động và phục hồi | Revoke session, isolate host, restore known-good state |
| Deterrent | Làm giảm ý định vi phạm | Notice, accountability, enforced audit |
| Compensating | Giảm rủi ro của control objective chưa được đáp ứng | PAM kết hợp bastion, dual approval và alert |

Một bộ kiểm soát thường cần nhiều loại. Detective control không thay thế preventive control nếu thời gian phát hiện dài hơn thời gian gây thiệt hại. Corrective control cũng không đủ nếu dữ liệu đã bị exfiltrate hoặc giao dịch không thể đảo ngược.

## 11. Dùng defense in depth có chủ đích

Defense in depth là nhiều lớp bảo vệ với vai trò rõ ràng. Nhiều lớp chỉ tạo giá trị khi chúng giảm các failure mode khác nhau.

Ví dụ bảo vệ admin access:
1. Chỉ cấp quyền cho nhóm được phê duyệt.
2. Dùng thiết bị quản trị được quản lý.
3. Giới hạn network route.
4. Cấp quyền JIT theo thời hạn.
5. Lưu session và command audit.
6. Alert khi có hành động bất thường.
7. Có quy trình revoke và containment.

Đánh giá xem các lớp có độc lập hay cùng dựa vào một thành phần. Nếu tất cả đều dùng cùng identity provider, cùng control plane và cùng tài khoản admin, một compromise có thể vô hiệu hóa nhiều lớp cùng lúc.

## 12. Đánh giá biện pháp bù đắp cho truy cập đặc quyền

Khi ứng dụng hoặc thiết bị cũ chưa hỗ trợ MFA, có thể xem xét một tổ hợp:
- Chặn truy cập trực tiếp từ Internet và mạng người dùng thông thường.
- Chỉ cho phép truy cập qua bastion hoặc privileged access gateway.
- Dùng danh tính riêng cho từng người, không dùng tài khoản chia sẻ.
- Cấp quyền theo yêu cầu và thời gian ngắn (just-in-time).
- Yêu cầu approval độc lập cho phiên hoặc hành động nhạy cảm.
- Quản lý credential bằng vault và rotation.
- Giới hạn thiết bị nguồn vào nhóm workstation được quản lý.
- Ghi session, command và thay đổi cấu hình.
- Alert khi có login ngoài cửa sổ, nguồn hoặc hành vi dự kiến.
- Revoke quyền và session ngay khi kết thúc.

Giới hạn cần ghi:
- Network allowlist không chứng minh người dùng là đúng người.
- Bastion có thể bị compromise hoặc bị dùng sai quyền.
- Session recording không ngăn được hành động sai trước khi phát hiện.
- JIT approval có thể bị phê duyệt hình thức hoặc thông đồng.
- Credential vault không bảo vệ được session đã bị đánh cắp.
- Một tài khoản service hoặc local account bị bỏ sót có thể đi vòng qua gateway.

## 13. Đánh giá biện pháp bù đắp cho mã hóa dữ liệu

Nếu một datastore chưa hỗ trợ encryption at rest theo yêu cầu, có thể xem xét:
- Mã hóa volume hoặc storage layer.
- Giới hạn quyền truy cập storage và snapshot.
- Dùng network segmentation và private endpoint.
- Mã hóa ở tầng ứng dụng trước khi ghi.
- Quản lý key tách biệt với dữ liệu.
- Giám sát truy cập và export.
- Hạn chế bản sao và backup.
- Kiểm soát quyền truy cập console và provider support.

Các giới hạn:
- Volume encryption có thể không bảo vệ dữ liệu khi datastore đang được mount và service đã được cấp quyền.
- Application encryption có thể làm mất khả năng query hoặc search nếu thiết kế không phù hợp.
- Key nằm cùng trust boundary với dữ liệu có thể bị lấy cùng lúc.
- Encryption không ngăn người dùng được cấp quyền đọc dữ liệu.
- Snapshot, export và log có thể chứa dữ liệu ở dạng khác.
- Key loss có thể làm mất khả năng khôi phục.

Cần đánh giá data flow từ nguồn đến backup, replica, log, cache và export. Không chỉ kiểm tra một volume chính.

## 14. Đánh giá biện pháp bù đắp cho logging và monitoring

Nếu một component không phát đủ audit log:
- Thu log từ API gateway, proxy hoặc control plane.
- Dùng database audit hoặc cloud activity log.
- Ghi thay đổi qua deployment/change pipeline.
- Đối chiếu state snapshot theo chu kỳ.
- Tăng alert cho hành động đặc quyền.
- Hạn chế quyền trực tiếp và buộc thay đổi qua workflow có audit.
- Lưu evidence ngoài hệ thống đang được bảo vệ.

Giới hạn:
- Proxy log có thể không ghi được hành động nội bộ.
- Snapshot diff chỉ cho biết trạng thái thay đổi, không luôn xác định ai và vì sao.
- Alert phụ thuộc rule và chất lượng telemetry.
- Log có thể bị thiếu, trễ hoặc bị sửa nếu cùng trust boundary.
- Một số hành động đọc dữ liệu không làm thay đổi state nên khó phát hiện bằng diff.

Nếu auditability là yêu cầu bắt buộc, cần đánh giá liệu nguồn log thay thế có đủ chi tiết, tính toàn vẹn và retention hay không.

## 15. Đánh giá biện pháp bù đắp cho backup và recovery

Nếu backup chưa immutable hoặc chưa thể chuyển sang storage độc lập ngay:
- Tách backup credential khỏi production admin.
- Giới hạn quyền delete và retention change.
- Bật versioning/object lock khi khả thi.
- Sao chép sang account/region khác.
- Giám sát thay đổi policy và delete operation.
- Duy trì bản offline hoặc isolated copy theo yêu cầu.
- Kiểm thử restore định kỳ.
- Kiểm tra key và catalog độc lập.
- Alert khi backup bị xóa, retention bị giảm hoặc replication dừng.

Giới hạn:
- Một bản copy khác region vẫn có thể bị xóa nếu cùng identity/control plane.
- Versioning không ngăn mọi loại xóa hoặc compromise.
- Monitoring chỉ phát hiện sau hành động.
- Backup có thể chứa dữ liệu lỗi hoặc malware.
- Restore test có thể không đại diện data volume hoặc ransomware scenario.
- Quy trình thủ công dễ thất bại khi đội ngũ bị ảnh hưởng cùng lúc.

Nếu rủi ro là ransomware có khả năng chiếm quyền quản trị cloud, bản backup cùng tenant và cùng admin boundary có thể không đủ độc lập.

## 16. Đánh giá biện pháp bù đắp cho availability và resilience

Nếu chưa có multi-region hoặc redundancy đầy đủ:
- Giảm blast radius bằng isolation.
- Duy trì spare capacity hoặc warm standby.
- Có manual failover runbook đã diễn tập.
- Giới hạn traffic và có degraded mode.
- Theo dõi health của dependency.
- Duy trì contact và vendor escalation.
- Có backup/restore path được kiểm chứng.
- Tăng cường monitoring để phát hiện sớm.
- Có business workaround được chấp thuận.

Giới hạn:
- Manual failover có thể chậm hơn RTO.
- Spare capacity có thể không đủ khi nhiều dịch vụ cùng lỗi.
- Một region dự phòng có thể phụ thuộc identity, DNS hoặc KMS của primary.
- Degraded mode có thể không đáp ứng mọi nghĩa vụ nghiệp vụ.
- Workaround thủ công có thể tạo lỗi dữ liệu hoặc backlog.
- Monitoring không ngăn được một outage đột ngột.

Không gọi một runbook chưa diễn tập là redundancy. Cần đo actual recovery time và kiểm tra dependency.

## 17. Đánh giá biện pháp bù đắp cho vulnerability và patching

Khi không thể vá ngay một vulnerability:
- Xác định chính xác version, component và exposure.
- Chặn đường truy cập không cần thiết.
- Tắt feature hoặc endpoint bị ảnh hưởng nếu an toàn.
- Áp dụng WAF/virtual patching có rule phù hợp.
- Giới hạn quyền và network reachability.
- Tăng logging/alert cho exploit indicator.
- Kiểm tra IOC và hunt dấu hiệu đã bị khai thác.
- Chuẩn bị containment và rollback.
- Đặt thời hạn vá và owner.

Giới hạn:
- WAF có thể không hiểu mọi protocol hoặc encoding.
- Rule có thể bị bypass hoặc tạo false positive.
- Virtual patching không sửa code vulnerable.
- Chặn endpoint có thể không chặn đường nội bộ.
- Detection không ngăn exploit thành công.
- Một bản vá có thể kéo theo compatibility hoặc migration risk.

Ghi CVE/advisory, asset version, exploitability, exposure, control test, false negative risk và ngày hết hạn. Không đánh dấu vulnerability đã remediated chỉ vì WAF rule được thêm.

## 18. Đánh giá biện pháp bù đắp cho vendor và dependency

Với dịch vụ bên thứ ba:
- Xác định shared responsibility.
- Kiểm tra contract/SLA và support entitlement.
- Yêu cầu security evidence hoặc attestation phù hợp.
- Giới hạn data scope và integration permission.
- Dùng private connectivity hoặc allowlist khi phù hợp.
- Giám sát API behavior, latency và error rate.
- Có fallback hoặc circuit breaker.
- Lưu audit từ phía tổ chức.
- Định kỳ review vendor risk và subprocessor.

Giới hạn:
- Tổ chức không kiểm soát trực tiếp nội bộ provider.
- Provider evidence có thể không bao phủ cấu hình tenant của mình.
- Allowlist không bảo vệ khỏi compromise bên trong provider.
- Circuit breaker bảo vệ availability nhưng không bảo đảm data correctness.
- Contractual SLA không thay thế technical evidence.
- Fallback có thể có data lag hoặc semantics khác.

Nếu không thể xác minh control của vendor, ghi đây là uncertainty hoặc dependency risk, không giả định provider đã đáp ứng chỉ vì có chứng chỉ chung.

## 19. Đánh giá biện pháp bù đắp cho change management

Nếu một hệ thống cũ không tích hợp được với change approval platform:
- Yêu cầu ticket có scope, owner và rollback plan.
- Dual approval cho thay đổi critical.
- Ghi lại command/session hoặc console activity.
- Lưu before/after configuration.
- Có peer review và change window.
- So sánh drift theo chu kỳ.
- Có post-change validation và alert.
- Hạn chế direct production access.

Giới hạn:
- Ticket có thể được phê duyệt sau khi thay đổi đã diễn ra.
- Người phê duyệt có thể không đủ độc lập.
- Manual evidence có thể bị thiếu hoặc sửa.
- Snapshot không luôn cho biết ai thay đổi.
- Một thay đổi khẩn cấp có thể bỏ qua bước review.

Đánh giá cả hành vi thực tế, không chỉ việc ticket có trạng thái Approved.

## 20. Đánh giá biện pháp bù đắp cho data integrity

Khi chưa thể triển khai một cơ chế integrity control chuẩn:
- Dùng checksum hoặc cryptographic hash cho artifact phù hợp.
- So sánh dữ liệu với source of truth.
- Đối soát ledger và transaction.
- Dùng append-only audit hoặc immutable log.
- Kiểm tra schema, constraint và invariant.
- Tách quyền ghi và quyền phê duyệt.
- Theo dõi thay đổi bất thường.
- Duy trì restore point và replay source.

Giới hạn:
- Hash chỉ chứng minh nội dung khớp với giá trị hash được tin cậy; không chứng minh dữ liệu ban đầu đúng.
- Checksum không ngăn người có quyền sửa cả dữ liệu và hash.
- Reconciliation có thể phát hiện muộn.
- Append-only log vẫn phụ thuộc quyền quản trị và retention.
- Snapshot diff không luôn giải thích ý nghĩa nghiệp vụ.

Chọn control dựa trên threat model: tampering, accidental corruption, unauthorized change hay replay attack có yêu cầu khác nhau.

## 21. Kiểm tra tính độc lập giữa các kiểm soát

Một bộ compensating control có thể trông mạnh nhưng cùng thất bại do một dependency chung.

Kiểm tra:
- Cùng identity provider hoặc directory.
- Cùng cloud account hoặc organization admin.
- Cùng network path hoặc DNS.
- Cùng KMS/key hierarchy.
- Cùng logging pipeline.
- Cùng deployment pipeline.
- Cùng người phê duyệt.
- Cùng nhà cung cấp.
- Cùng region hoặc power domain.
- Cùng automation credential.

Ví dụ, VPN, PAM và alerting đều dùng cùng một identity provider. Nếu IdP bị compromise, attacker có thể chiếm quyền vào VPN, sử dụng PAM và thay đổi alert route. Các lớp không độc lập như giả định.

Ghi shared dependency, failure mode và phương án khi dependency đó không khả dụng. Với rủi ro nghiêm trọng, cần ít nhất một đường kiểm soát độc lập phù hợp.

## 22. Đánh giá control design và control operation

Control design trả lời: nếu được triển khai đúng, kiểm soát có thể giảm rủi ro đã nêu không?

Control operation trả lời: trong thực tế, kiểm soát có được thực hiện liên tục và đúng cách không?

Ví dụ:
- Design: mọi privileged session phải đi qua PAM.
- Operation: session thực tế có được route qua PAM, có approval, recording và expiry không?

Một policy được cấu hình đúng nhưng agent không hoạt động là control failure. Một quy trình yêu cầu dual approval nhưng người phê duyệt dùng chung account cũng không đạt mục tiêu.

Đánh giá cả hai:
- Design suitability.
- Configuration correctness.
- Coverage.
- Execution frequency.
- Owner accountability.
- Exception handling.
- Monitoring.
- Evidence completeness.
- Failure detection.
- Remediation time.

Không đánh giá hiệu lực chỉ bằng tài liệu thiết kế hoặc ảnh chụp cấu hình.

## 23. Đánh giá hiệu lực preventive control

Preventive control cần được thử trong các điều kiện hợp lệ và không hợp lệ.

Ví dụ:
- User không có quyền bị từ chối.
- Session hết hạn không thể tiếp tục.
- Access ngoài allowlist bị chặn.
- JIT access không thể vượt thời gian.
- Không thể xóa backup nếu không có approval.
- Secret không thể đọc từ workload ngoài scope.
- Change không thể deploy khi thiếu required approval.

Kiểm tra negative case và bypass path. Nếu test chỉ chứng minh user hợp lệ được phép truy cập, chưa chứng minh user không hợp lệ bị chặn.

Ghi test scope, expected behavior, actual behavior, log reference và giới hạn. Không thử hành vi phá hoại trên production nếu chưa có kế hoạch an toàn.

## 24. Đánh giá hiệu lực detective control

Detective control phải phát hiện đúng tín hiệu trong thời gian cần thiết.

Kiểm tra:
- Event có được sinh ra không?
- Log có được ingest và parse không?
- Rule có match đúng event không?
- Alert có được route đến đúng người không?
- Acknowledgment có được ghi nhận không?
- False positive/negative được đánh giá ra sao?
- Detection latency có phù hợp với threat window không?
- Attacker có thể tắt hoặc sửa telemetry không?
- Evidence có tồn tại ngoài control boundary không?

Một alert được tạo nhưng không ai nhận hoặc không có escalation không phải detection capability hoàn chỉnh. Đo cả time to detect và time to respond.

## 25. Đánh giá hiệu lực corrective control

Corrective control phải hạn chế tác động và đưa hệ thống về trạng thái an toàn.

Ví dụ:
- Revoke session hoặc token.
- Disable account.
- Isolate workload.
- Block network route.
- Restore configuration.
- Rotate secret.
- Failover sang vùng dự phòng.
- Restore data và reconcile.
- Revoke vendor access.

Kiểm tra quyền thực hiện, thời gian, dependency và side effect. Một quy trình revoke token có thể không thu hồi được session đã được cache; một lệnh isolate có thể chặn luôn đường quản trị; một failover có thể tạo split-brain nếu chưa fencing primary.

Không đánh giá corrective control chỉ bằng việc runbook tồn tại. Cần test hành động và đường phục hồi.

## 26. Đánh giá độ tin cậy của con người và quy trình thủ công

Control thủ công có thể cần thiết khi công nghệ chưa hỗ trợ, nhưng dễ bị bỏ sót, chậm hoặc thực hiện không nhất quán.

Cần xem:
- Người thực hiện có được đào tạo không?
- Quy trình có đủ rõ để người trực khác làm theo không?
- Có người thay thế không?
- Có checklist và acknowledgment không?
- Có segregation of duties không?
- Có bằng chứng timestamp và actor không?
- Có cơ chế nhắc việc/escalation không?
- Có workload khiến bước kiểm tra bị bỏ qua không?
- Có kiểm tra chất lượng độc lập không?

Ví dụ, review thủ công log mỗi ngày có thể không đủ cho một threat cần phát hiện trong vài phút. Nếu control thủ công chỉ chạy trong giờ hành chính, phải đánh giá coverage ngoài giờ.

## 27. Đo thời gian hiệu lực và response window

Một biện pháp có thể phát hiện hoặc ngăn sự kiện nhưng vẫn không đủ nhanh.

Đo:
- Time to prevent hoặc thời gian kiểm soát trước hành động.
- Time to detect.
- Time to acknowledge.
- Time to contain.
- Time to revoke.
- Time to restore.
- Time to validate.
- Time to notify owner.

So sánh với threat window và business impact. Ví dụ, nếu một token có thể bị dùng để exfiltrate dữ liệu trong 3 phút nhưng alert được review sau 30 phút, detective control không đủ để ngăn tác động. Cần preventive restriction hoặc automated containment.

## 28. Đánh giá false positive và false negative

False positive tạo cảnh báo sai, có thể gây alert fatigue hoặc gián đoạn hợp lệ. False negative bỏ sót hành vi nguy hiểm.

Cần đánh giá:
- Tập dữ liệu và scenario đã test.
- Coverage của rule.
- Evasion technique.
- Ngưỡng và suppression.
- Thời gian cập nhật rule.
- Owner review.
- Tỷ lệ alert được xác nhận.
- Case bị bỏ sót trong incident history.
- Tác động của auto-block khi rule sai.

Không chỉ tối ưu precision hoặc số alert thấp. Với threat nghiêm trọng, false negative có thể nguy hiểm hơn false positive. Ngược lại, auto-block quá rộng có thể gây outage và biến detective control thành availability risk.

## 29. Đánh giá khả năng bị bypass hoặc bị vô hiệu hóa

Đối với mỗi control, hỏi:
- Ai có thể tắt nó?
- Ai có thể sửa policy?
- Có thể dùng API/console khác để bypass không?
- Có local admin hoặc emergency credential không?
- Có thể thay đổi log route hoặc alert rule không?
- Control có phát hiện việc chính nó bị tắt không?
- Có health check độc lập cho agent không?
- Có tamper protection?
- Có alert khi heartbeat biến mất?
- Có recovery path khi control plane lỗi?

Một control không có tamper detection có thể bị attacker vô hiệu hóa âm thầm. Cần theo dõi trạng thái control như một phần của service health.

## 30. Đánh giá control drift theo thời gian

Biện pháp bù đắp thường được cấu hình thủ công và dễ drift:
- Allowlist không được cập nhật.
- Tài khoản tạm không bị thu hồi.
- Alert bị mute.
- Log retention bị giảm.
- Session recording bị tắt.
- Vendor access không hết hạn.
- Policy bị thay đổi ngoài change process.
- Exception tiếp tục tồn tại sau khi remediation đã hoàn tất.

Định nghĩa drift signal, owner và review cadence. Khi phát hiện drift, control có thể chuyển từ effective sang degraded hoặc failed. Không giữ trạng thái "implemented" vô thời hạn nếu chưa xác minh hoạt động.

## 31. Đánh giá failure mode của chính biện pháp bù đắp

Một compensating control có thể tạo ra rủi ro mới:
- Bastion outage làm mất khả năng quản trị khi cần recovery.
- PAM outage làm chậm incident response.
- Network allowlist sai làm khóa cả operator hợp lệ.
- Session recording làm tăng storage và chứa dữ liệu nhạy cảm.
- Auto-block tạo false positive gây gián đoạn.
- Dual approval làm chậm emergency change.
- Backup copy làm tăng attack surface.
- Manual review tạo phụ thuộc nhân sự.
- WAF rule chặn nhầm business traffic.
- Extra proxy trở thành single point of failure.

Đánh giá availability, performance, security, privacy và recoverability của chính control. Có thể cần fallback riêng, nhưng fallback không được vô tình bỏ qua mục tiêu kiểm soát.

## 32. Xem xét rủi ro chuyển dịch và tác động phụ

Biện pháp giảm một rủi ro có thể làm tăng rủi ro khác.

Ví dụ:
- Tăng logging giúp điều tra nhưng có thể thu thập quá nhiều dữ liệu nhạy cảm.
- Chặn network chặt hơn giúp giảm exposure nhưng có thể cản trở failover.
- Bắt buộc approval giúp giảm thay đổi trái phép nhưng có thể làm chậm containment.
- Mã hóa mạnh bảo vệ confidentiality nhưng thiếu key recovery có thể gây mất availability.
- Rate limit giảm abuse nhưng có thể chặn traffic hợp lệ lúc recovery.
- Tăng backup copy cải thiện recovery nhưng mở rộng quyền truy cập dữ liệu.

Ghi trade-off và owner cho từng rủi ro mới. Không đánh giá compensating control chỉ trên một thuộc tính bảo mật.

## 33. Phân tích residual risk

Residual risk là rủi ro còn lại sau khi đã tính các kiểm soát thực sự hoạt động. Không lấy inherent risk trừ đi một phần trăm tùy ý nếu không có cơ sở.

Một cách đánh giá định tính:
- Likelihood: khả năng scenario xảy ra trong điều kiện hiện tại.
- Impact: mức tác động nếu xảy ra.
- Exposure: phạm vi tài sản/người dùng/data path bị ảnh hưởng.
- Control effectiveness: mức giảm likelihood hoặc impact có bằng chứng.
- Uncertainty: mức thiếu thông tin về threat, control hoặc dependency.
- Duration: thời gian biện pháp tạm thời tồn tại.
- Detectability/recoverability: khả năng phát hiện và phục hồi.

Có thể dùng ma trận likelihood-impact của tổ chức. Ghi rõ phương pháp, scale, assumptions và người đánh giá. Không trộn điểm số của các framework khác nhau mà không có mapping.

### Ví dụ ma trận định tính

| Likelihood | Impact | Kết quả tham khảo |
|---|---|---|
| Low | Low | Thấp |
| Low | High | Trung bình hoặc cao tùy risk appetite |
| Medium | Medium | Trung bình |
| High | Medium | Cao |
| High | Critical | Rất cao |

Ma trận này chỉ minh họa. Tổ chức phải dùng risk methodology đã phê duyệt, bao gồm định nghĩa cụ thể cho từng mức.

## 34. Phân biệt giảm likelihood và giảm impact

Một số control làm sự kiện ít xảy ra hơn; số khác không ngăn được sự kiện nhưng hạn chế hậu quả.

Ví dụ:
- JIT access giảm thời gian quyền đặc quyền tồn tại.
- Network segmentation giảm khả năng di chuyển ngang.
- Data minimization giảm lượng dữ liệu có thể bị lộ.
- Immutable backup giảm tác động của ransomware lên recovery copy.
- Alerting và incident response giảm thời gian attacker hoạt động.
- Restore rehearsal giảm thời gian gián đoạn.

Khi tính residual risk, phải ghi rõ control tác động vào likelihood hay impact. Không tuyên bố một detective control làm giảm xác suất compromise nếu nó chỉ phát hiện sau khi compromise đã xảy ra.

## 35. Đánh giá uncertainty và confidence

Một đánh giá rủi ro có thể có điểm số nhưng độ tin cậy thấp do thiếu evidence.

Ghi:
- Threat intelligence có phù hợp không?
- Asset inventory có đầy đủ không?
- Coverage đã được đo hay chỉ ước tính?
- Control test có đại diện production không?
- Có log độc lập không?
- Dependency có được xác minh không?
- Có assumption chưa được kiểm tra?
- Kết quả có cũ so với kiến trúc hiện tại không?

Có thể phân loại confidence: high, medium, low theo phương pháp nội bộ. Confidence thấp không tự làm likelihood thấp. Khi uncertainty lớn và impact nghiêm trọng, cần dùng cách đánh giá thận trọng hơn hoặc trì hoãn quyết định.

## 36. Xem xét risk appetite và risk tolerance

Risk appetite là mức rủi ro tổng thể tổ chức sẵn sàng theo đuổi hoặc giữ lại để đạt mục tiêu. Risk tolerance xác định giới hạn cụ thể cho một hoạt động hoặc metric.

Ví dụ:
- Chấp nhận degraded reporting trong 4 giờ.
- Không chấp nhận mất transaction đã xác nhận.
- Không chấp nhận truy cập quản trị không có accountability.
- Cho phép một legacy control exception trong 30 ngày nếu có PAM và monitoring đã kiểm chứng.

Các giới hạn phải được phê duyệt và gắn với business impact. Không tự suy ra risk appetite từ việc nhóm đã từng chấp nhận ngoại lệ tương tự.

## 37. Đánh giá rủi ro theo thời gian tồn tại của exception

Một compensating control có thể đủ trong vài ngày nhưng không còn phù hợp sau nhiều tháng:
- Threat landscape thay đổi.
- Tài khoản và dependency tăng.
- Người sở hữu chuyển nhóm.
- Policy drift.
- Vendor thay đổi.
- Data volume hoặc business criticality tăng.
- Control debt tích tụ.
- Nhân sự quên quy trình tạm thời.

Rủi ro cần được đánh giá trong toàn bộ thời gian exception tồn tại, không chỉ tại ngày phê duyệt. Có thể yêu cầu review định kỳ và review theo trigger. Khi hết hạn, exception phải chuyển sang expired/renewal/revoked theo policy, không tự động tiếp tục.

## 38. Xác định điều kiện và thời hạn của biện pháp bù đắp

Mỗi control tạm thời cần có:
- Ngày bắt đầu và ngày hết hạn.
- Phạm vi tài sản, user và environment.
- Control objective được bảo vệ.
- Owner và operator.
- Approval authority.
- Evidence test ban đầu.
- Monitoring và alert.
- Review cadence.
- Trigger phải dừng hoặc tăng mức bảo vệ.
- Remediation plan và milestone.
- Điều kiện kết thúc exception.

Không dùng thời hạn "đến khi có thể" hoặc "tạm thời" mà không có ngày cụ thể. Renewal phải dựa trên đánh giá mới và bằng chứng cập nhật, không chỉ gia hạn ticket.

## 39. Thiết lập trigger chuyển trạng thái

Các trigger cần được định nghĩa trước:
- Control agent mất heartbeat.
- Alert route không hoạt động.
- Coverage giảm dưới ngưỡng.
- Credential bị lộ hoặc có dấu hiệu compromise.
- Có bypass path mới.
- Vendor thay đổi access model.
- Service chuyển sang tier critical hơn.
- Data classification thay đổi.
- Incident cho thấy control không phát hiện hoặc ngăn được scenario.
- Remediation trễ milestone.
- Exception sắp hết hạn.

Khi trigger xảy ra, có thể phải suspend access, disable feature, giảm traffic, tăng giám sát, chuyển sang manual approval hoặc dừng deployment. Hành động cụ thể phải được ghi trong runbook và kiểm thử.

## 40. Lập kế hoạch remediation cho nguyên nhân gốc

Compensating control nên đi kèm kế hoạch khôi phục control chuẩn khi đó là mục tiêu dài hạn.

Remediation plan gồm:
- Root cause của control gap.
- Target state.
- Các milestone kỹ thuật.
- Dependency và owner.
- Change window.
- Test và acceptance criteria.
- Rollback plan.
- Security/privacy review.
- Budget hoặc capacity.
- Ngày hoàn tất.
- Cách retire compensating control.

Không đóng remediation chỉ vì đã triển khai một control khác. Nếu mục tiêu ban đầu là MFA, cần bằng chứng MFA được bật và enforce trên toàn bộ scope trước khi bỏ PAM restriction nếu chúng vẫn cần thiết.

## 41. Quy trình đánh giá biện pháp bù đắp

Một workflow thực tế:

1. Ghi nhận control gap và yêu cầu gốc.
2. Xác định risk scenario và asset scope.
3. Định nghĩa control objective.
4. Liệt kê primary control và lý do chưa đáp ứng.
5. Đề xuất compensating control.
6. Mapping control đến threat path và failure mode.
7. Đánh giá coverage, independence và bypass resistance.
8. Kiểm tra design và operation.
9. Thực hiện test và thu thập evidence.
10. Đánh giá side effect và dependency.
11. Tính residual risk và confidence.
12. Xác định điều kiện, trigger và expiry.
13. Giao remediation owner và due date.
14. Trình đúng authority phê duyệt.
15. Theo dõi, review và retest.
16. Đóng exception khi control chuẩn được xác minh hoặc risk được xử lý theo quyết định mới.

Nếu bước nào chưa có bằng chứng, ghi rõ pending hoặc inconclusive. Không đánh dấu effective chỉ vì đã qua bước thiết kế.

## 42. Phân vai và thẩm quyền

| Vai trò | Trách nhiệm |
|---|---|
| Service owner | Chịu trách nhiệm rủi ro vận hành của dịch vụ |
| Control owner | Thiết kế, vận hành và cung cấp evidence cho control |
| Risk owner | Chịu trách nhiệm quản lý risk scenario |
| Security reviewer | Đánh giá threat, control strength và bypass |
| Platform/technical owner | Xác nhận tính khả thi, dependency và failure mode |
| Data owner | Đánh giá data impact, retention và integrity |
| Business owner | Xác định impact và mức gián đoạn chấp nhận được |
| Compliance/legal | Xác minh nghĩa vụ bắt buộc khi liên quan |
| Risk acceptor | Chấp nhận residual risk theo authority |
| Internal assurance/audit | Review độc lập theo mandate |
| Remediation owner | Thực hiện kế hoạch xử lý nguyên nhân |

Người đề xuất control không nên là người duy nhất đánh giá hiệu lực và chấp nhận residual risk. Tách biệt vai trò theo quy mô và policy của tổ chức.

## 43. Segregation of duties và approval

Approval phải tương ứng với mức rủi ro, không chỉ theo cấp bậc hoặc người tạo ticket.

Xác định:
- Ai đề xuất exception.
- Ai xác minh scope và evidence.
- Ai đánh giá residual risk.
- Ai phê duyệt biện pháp bù đắp.
- Ai chấp nhận risk.
- Ai thực thi thay đổi.
- Ai xác nhận control đang hoạt động.

Với thay đổi có tác động lớn, yêu cầu approval độc lập hoặc dual control. Emergency path có thể rút ngắn bước nhưng phải có retrospective review và giới hạn thời gian.

Không coi việc manager của người yêu cầu bấm Approve là đủ nếu policy yêu cầu risk owner hoặc business owner chấp nhận.

## 44. Quản lý exception và risk acceptance

Exception record cần chứa:
- Exception ID.
- Control requirement bị thiếu.
- Reason và root cause.
- Service/asset/data scope.
- Risk scenario.
- Primary control và gap.
- Compensating controls.
- Evidence và test result.
- Residual risk.
- Confidence/uncertainty.
- Risk owner và risk acceptor.
- Approval reference.
- Start/expiry/review dates.
- Remediation milestones.
- Trigger và stop condition.
- Status và closure evidence.

Risk acceptance phải là quyết định có thông tin. Người chấp nhận cần thấy tác động, giới hạn, thời gian tồn tại, các lựa chọn thay thế và điều kiện thu hồi.

Không dùng risk acceptance để hợp thức hóa hành vi bị cấm hoặc nghĩa vụ pháp lý không thể miễn trừ.

## 45. Emergency compensating control

Trong incident, tổ chức có thể cần biện pháp tạm thời để khôi phục dịch vụ hoặc containment:
- Tắt một endpoint bị khai thác.
- Giới hạn truy cập qua bastion.
- Bật manual approval.
- Revoke credential và cấp credential tạm.
- Chuyển traffic sang degraded mode.
- Tạm dừng một integration.
- Tăng logging hoặc isolate workload.

Emergency control cần:
- Người có quyền kích hoạt.
- Trigger và scope.
- Thời hạn ngắn và cụ thể.
- Cách xác minh hiệu lực.
- Kênh thông báo.
- Log/audit.
- Điều kiện rollback.
- Retrospective approval/review.
- Owner khôi phục trạng thái chuẩn.

Không để emergency exception tồn tại sau incident mà không review. Khi tình huống ổn định, đánh giá lại residual risk và thay thế bằng control lâu dài.

## 46. Kiểm thử biện pháp bù đắp

Test phải trả lời control có đạt objective trong threat scenario hay không.

Các loại test:
- Configuration review.
- Access-path test.
- Negative authorization test.
- Network reachability test.
- Session lifecycle test.
- Alert injection/simulation.
- Incident response drill.
- Restore/failover exercise.
- Log integrity and completeness check.
- Tabletop exercise.
- Adversarial/bypass test có kiểm soát.
- Review sample giao dịch hoặc thay đổi.

Test plan phải có scope, precondition, expected result, test identity, safety control, evidence và owner. Không thử bypass hoặc khai thác trên production nếu chưa có approval và phạm vi an toàn.

### Test preventive control

- Thử truy cập từ nguồn không được phép.
- Thử tài khoản hết hạn.
- Thử session vượt expiry.
- Thử hành động không có approval.
- Thử truy cập trực tiếp endpoint bỏ qua gateway.
- Xác minh request bị từ chối và có log.

### Test detective control

- Sinh event test có marker.
- Xác minh telemetry được ingest.
- Xác minh rule phát alert.
- Đo thời gian đến on-call.
- Xác nhận acknowledgment và escalation.
- Kiểm tra log không bị thiếu hoặc sửa.

### Test corrective control

- Revoke test session.
- Disable test identity.
- Isolate workload thử nghiệm.
- Restore test configuration.
- Xác minh trạng thái an toàn sau hành động.
- Kiểm tra không làm gián đoạn luồng hợp lệ.

## 47. Bằng chứng chứng minh hiệu lực

Bằng chứng cần gắn với control objective và test case:
- Policy/configuration reference.
- Access inventory và coverage report.
- Test plan và result.
- Negative test log.
- Alert/notification timeline.
- Session recording reference.
- Change approval và audit record.
- Monitoring dashboard.
- Incident drill report.
- Restore/recovery result.
- Exception review.
- Owner attestation được hỗ trợ bởi evidence.
- Independent review nếu cần.

Một screenshot có thể chứng minh cấu hình tại một thời điểm nhưng không chứng minh control luôn hoạt động. Log có thể chứng minh một event nhưng không chứng minh mọi đường đi được bao phủ. Evidence cần thể hiện nguồn, thời điểm, scope, người thu thập và giới hạn.

## 48. Đánh giá tính toàn vẹn và nguồn gốc evidence

Đối với evidence quan trọng:
- Lưu nguồn phát sinh.
- Ghi timestamp và timezone.
- Ghi actor/service identity.
- Gắn service, environment và policy version.
- Dùng storage có access control.
- Bảo vệ khỏi sửa đổi trái phép.
- Ghi hash/checksum khi phù hợp.
- Giữ audit trail cho read/export/change.
- Có retention và legal hold.
- Redact secret và dữ liệu cá nhân không cần thiết.

Hash không chứng minh nội dung đúng hoặc đầy đủ; nó chỉ hỗ trợ phát hiện thay đổi so với giá trị hash được tin cậy. Evidence từ chính hệ thống đang bị compromise cần được đối chiếu với nguồn độc lập nếu có.

## 49. Theo dõi control effectiveness trong vận hành

Sau khi phê duyệt, theo dõi:
- Control enabled/healthy state.
- Coverage theo asset/user/environment.
- Policy drift.
- Failed enforcement.
- Alert delivery và acknowledgment.
- Bypass attempt.
- Exception age.
- Review overdue.
- Remediation milestone.
- Test success/failure.
- Incident liên quan.
- Residual risk trend.

Một compensating control chỉ có giá trị trong thời gian nó còn hoạt động và scope không thay đổi. Nếu agent ngừng gửi heartbeat, không nên tiếp tục báo effective cho đến khi xác minh lại.

## 50. Ví dụ đánh giá: legacy admin interface chưa hỗ trợ MFA

**Tình huống:** một ứng dụng quản trị cũ chưa hỗ trợ MFA. Ứng dụng vẫn cần thiết cho vận hành nhưng đang trong kế hoạch thay thế.

**Control objective:** chỉ người được xác minh và được cấp quyền mới có thể thực hiện thao tác quản trị; hành động đặc quyền phải có accountability và có thể điều tra.

**Threat scenario:** attacker lấy được password của operator rồi truy cập giao diện quản trị để thay đổi cấu hình production hoặc đọc dữ liệu.

**Biện pháp bù đắp đề xuất:**
- Chặn truy cập trực tiếp từ Internet và user subnet.
- Chỉ cho phép route qua privileged access gateway.
- Dùng danh tính riêng và PAM-managed credential.
- Cấp JIT access theo ticket, thời hạn ngắn.
- Yêu cầu approval thứ hai cho hành động nhạy cảm.
- Ghi session và command audit.
- Alert cho login bất thường, session ngoài giờ và thay đổi critical.
- Review access list định kỳ.
- Có quy trình revoke session và credential khẩn cấp.

**Kiểm tra giới hạn:**
- Xác minh mọi endpoint và API admin đều đi qua gateway.
- Kiểm tra local account và service account.
- Thử access từ network không được phép.
- Thử session hết hạn và revoke.
- Kiểm tra người có quyền thay đổi gateway policy.
- Kiểm tra alert route khi logging platform lỗi.
- Xác minh recording có thể được truy xuất.
- Kiểm tra emergency access có audit và expiry.

**Residual risk:** password vẫn là yếu tố xác thực ở ứng dụng legacy; người dùng có thể bị lừa cung cấp credential; gateway/PAM hoặc operator endpoint có thể bị compromise; session recording chủ yếu hỗ trợ điều tra chứ không ngăn mọi hành động.

**Điều kiện vận hành:** exception có thời hạn 30 ngày, review mỗi tuần, không cho truy cập trực tiếp, JIT bắt buộc, dual approval cho thay đổi production và alert phải được test. Nếu PAM, gateway hoặc alert route mất hiệu lực, quyền truy cập legacy bị suspend theo runbook.

**Remediation:** nâng cấp ứng dụng để hỗ trợ MFA hoặc thay thế bằng hệ thống mới. Chỉ đóng exception sau khi MFA được enforce trên toàn bộ scope, test negative case đạt và các tài khoản cũ được thu hồi.

Ví dụ cho thấy nhiều control có thể giảm đáng kể rủi ro, nhưng không nên tuyên bố tương đương hoàn toàn với MFA chống phishing.

## 51. Ví dụ đánh giá: backup chưa immutable

**Tình huống:** backup production hiện lưu trong cùng cloud organization và quyền delete vẫn nằm trong nhóm platform admin. Immutable storage chưa được triển khai đầy đủ.

**Risk scenario:** attacker chiếm quyền quản trị production và xóa cả dữ liệu chính lẫn backup, làm tổ chức không thể khôi phục sau ransomware hoặc destructive change.

**Control objective:** duy trì recovery copy không thể bị xóa hoặc sửa trái phép trong thời hạn cần thiết.

**Biện pháp bù đắp:**
- Tách backup account/project và credential.
- Tách quyền tạo backup khỏi quyền xóa.
- Yêu cầu dual approval cho retention/delete change.
- Copy backup sang region/account khác.
- Alert khi có delete, retention change hoặc replication failure.
- Restore test định kỳ.
- Giữ catalog và key reference độc lập.

**Giới hạn:**
- Cùng organization admin có thể vẫn kiểm soát cả hai account.
- Dual approval có thể bị thông đồng hoặc khẩn cấp bypass.
- Alert có thể đến sau khi backup đã bị xóa.
- Bản copy có thể chứa dữ liệu đã bị compromise.
- Restore test có thể không kiểm tra ransomware recovery.

**Residual risk và quyết định:** nếu attacker có quyền organization-wide, các bản copy vẫn có thể bị ảnh hưởng. Cần xem xét immutable retention hoặc isolated recovery account trước khi chấp nhận risk dài hạn. Exception phải giới hạn thời gian, ghi rõ quyền còn lại và có test restore độc lập.

## 52. Ví dụ đánh giá: thiếu audit log từ một dependency

**Tình huống:** managed service không cung cấp chi tiết audit cho một số hành động quản trị tenant.

**Biện pháp bù đắp:**
- Thu cloud control-plane log.
- Bắt buộc mọi thay đổi đi qua deployment/change workflow.
- Lưu before/after configuration snapshot.
- Hạn chế vendor support access.
- Alert khi state drift.
- Review provider activity report theo lịch.
- Ghi support case và approval.

**Giới hạn:**
- Không quan sát được hành động nội bộ provider.
- Snapshot không cho biết chính xác actor hoặc sequence.
- Một thay đổi có thể xảy ra giữa hai lần snapshot.
- Provider report có thể chậm hoặc không đầy đủ.

Nếu auditability là nghĩa vụ bắt buộc, cần xác minh mức log thay thế có được chấp nhận không. Nếu không, có thể cần đổi service tier/provider hoặc giới hạn loại dữ liệu và nghiệp vụ sử dụng.

## 53. Mẫu compensating-control assessment record

Ví dụ YAML dưới đây minh họa cấu trúc. Giá trị giả định; record thực tế phải dùng ID, owner, target và evidence của tổ chức.

~~~yaml
control_assessment:
  id: CCA-2026-014
  service_id: legacy-admin-service
  environment: production
  control_gap:
    requirement_id: IAM-MFA-01
    description: Legacy admin endpoint does not enforce MFA
    reason: Application replacement is in progress
    scope:
      endpoints:
        - admin-console
      identities:
        - operator-role
  risk:
    scenario_id: RISK-PRIV-07
    threat: stolen_operator_credential
    impact: unauthorized_production_change
    inherent_rating: high
    methodology_version: risk-method-v2
  objective:
    id: OBJ-ADMIN-ACCESS-01
    statement: Only approved operators can perform privileged actions
  compensating_controls:
    - id: CC-PAM-01
      type: preventive
      description: JIT access through privileged gateway
      owner: platform-security
      coverage: all_admin_sessions
      test_ref: TEST-PAM-NEGATIVE-014
    - id: CC-LOG-02
      type: detective
      description: Session recording and privileged action alert
      owner: security-operations
      coverage: privileged_sessions
      test_ref: TEST-ALERT-014
  assessment:
    design_result: adequate_with_limitations
    operating_result: tested
    bypass_test: passed
    dependency_review: shared_identity_provider
    limitations:
      - Application password remains a single factor
      - Session recording does not prevent all misuse
    residual_rating: medium
    confidence: medium
  governance:
    risk_owner: legacy-service-owner
    risk_acceptor: technology-risk-authority
    approval_ref: RISK-APPROVAL-2026-014
    effective_at: "2026-12-01T00:00:00Z"
    expires_at: "2026-12-31T23:59:59Z"
    review_at: "2026-12-08T00:00:00Z"
  remediation:
    target_state: enforce_mfa_or_retire_legacy_service
    owner: application-modernization
    due_date: "2026-12-30"
    ticket_ref: MOD-2048
  status: active
~~~

Không dùng status active hoặc residual rating medium trước khi assessment và approval hoàn tất. Các field và giá trị cần theo schema governance nội bộ.

## 54. Runbook khi compensating control mất hiệu lực

1. Xác định control ID, service và scope bị ảnh hưởng.
2. Kiểm tra tín hiệu lỗi: heartbeat, policy drift, failed enforcement hoặc alert outage.
3. Xác định thời điểm control có thể đã mất hiệu lực.
4. Đánh giá threat path có thể bị mở và tài sản bị ảnh hưởng.
5. Thông báo service owner, control owner và risk owner.
6. Áp dụng stop condition đã định: suspend access, disable feature, isolate path hoặc giảm traffic.
7. Dùng fallback đã được phê duyệt nếu có.
8. Bảo toàn log và evidence để điều tra.
9. Xác minh lại control sau khắc phục bằng test phù hợp.
10. Đánh giá residual risk và thời hạn exception.
11. Xin quyết định mới nếu điều kiện phê duyệt ban đầu không còn đúng.
12. Ghi incident, remediation và retest.

Không tiếp tục xem control là effective khi chưa có bằng chứng nó hoạt động trở lại. Nếu không thể phục hồi control trong thời gian quy định, thực hiện hành động containment hoặc dừng hoạt động theo authority.

## 55. Runbook khi phát hiện bypass path

1. Ghi nhận path, actor, endpoint và thời điểm.
2. Xác định control nào bị bypass và objective bị ảnh hưởng.
3. Kiểm tra access log, network flow, session và configuration.
4. Đánh giá có dấu hiệu compromise hoặc misuse không.
5. Chặn path theo change/incident authority.
6. Kiểm tra các path tương tự và tài khoản liên quan.
7. Revoke session/credential nếu cần.
8. Xác minh không làm gián đoạn recovery path hợp lệ.
9. Cập nhật threat model và coverage map.
10. Chạy lại bypass test.
11. Đánh giá residual risk và exception status.
12. Ghi remediation owner, deadline và evidence.

Không chỉ đóng một endpoint vừa phát hiện nếu còn API, service account hoặc vendor route có cùng lỗ hổng.

## 56. Runbook review và renewal exception

1. Kiểm tra expiry và review date.
2. Xác minh control gap còn tồn tại hay đã được khắc phục.
3. Thu thập evidence vận hành kể từ lần review trước.
4. Kiểm tra incident, bypass, drift và thay đổi threat.
5. Đánh giá coverage và dependency hiện tại.
6. Tính lại residual risk và confidence.
7. Kiểm tra remediation milestone.
8. Xác định có lựa chọn thay thế an toàn hơn không.
9. Đề xuất close, renew, restrict, suspend hoặc revoke.
10. Trình đúng risk acceptor.
11. Ghi approval và thời hạn mới nếu renewal được chấp thuận.
12. Cập nhật dashboard và ORR evidence.

Không gia hạn tự động. Nếu không có phê duyệt trước expiry, thực hiện trạng thái mặc định theo policy, thường là suspend hoặc chuyển sang phương án an toàn hơn.

## 57. Đánh giá khi control chuẩn được khôi phục

Khi primary control đã được triển khai:
- Xác minh scope bao phủ toàn bộ asset và identity.
- Test positive và negative case.
- Kiểm tra policy enforce ở mọi endpoint.
- Kiểm tra logging, alerting và failure behavior.
- Xác nhận user/service account migration.
- Kiểm tra rollback và emergency access.
- Cập nhật threat model.
- Đánh giá residual risk sau thay đổi.
- Thu hồi quyền hoặc cấu hình tạm không còn cần thiết.
- Đóng exception bằng evidence và approval.

Không tắt compensating control ngay sau khi bật primary control nếu chưa kiểm tra migration và coverage. Có thể giữ một số lớp bổ sung nếu chúng vẫn tạo giá trị defense-in-depth.

## 58. Metrics theo dõi compensating controls

Các chỉ số hữu ích:
- Số control gap đang mở theo severity.
- Số exception active và expired.
- Exception age trung vị và lớn nhất.
- Tỷ lệ exception có owner và expiry.
- Tỷ lệ compensating control đã test.
- Coverage theo asset và risk weight.
- Tỷ lệ control drift.
- Control health/heartbeat.
- Detection và response time.
- Bypass attempt và bypass test findings.
- Remediation milestone overdue.
- Residual risk distribution.
- Renewal/revocation rate.
- Số incident liên quan đến control gap.
- Tỷ lệ exception đóng bằng evidence.

Không tối ưu bằng cách giảm số exception trên dashboard nếu chỉ đổi tên hoặc chia nhỏ record. Mục tiêu là giảm rủi ro thực tế và thời gian tồn tại của control gap.

## 59. Những sai lầm thường gặp

**Coi control bổ sung là tương đương primary control.** Firewall không tự thay MFA; logging không tự ngăn truy cập. Mapping từng control với objective cụ thể.

**Chỉ đánh giá thiết kế.** Cấu hình đúng nhưng agent có thể tắt hoặc alert không ai nhận. Kiểm tra operation và evidence.

**Không tìm bypass path.** Một endpoint phụ hoặc service account có thể bỏ qua toàn bộ lớp bảo vệ. Kiểm tra mọi đường truy cập.

**Các control phụ thuộc chung một identity.** Một compromise có thể làm mất nhiều lớp cùng lúc. Lập dependency và failure-domain map.

**Chỉ dùng alert làm biện pháp ngăn chặn.** Alert có thể đến sau khi tác động đã xảy ra. Đo detection/response window và thêm preventive control khi cần.

**Không giới hạn thời gian.** Biện pháp tạm thời trở thành trạng thái vĩnh viễn. Đặt expiry, review và remediation milestone.

**Chấp nhận residual risk không đúng thẩm quyền.** Service owner có thể không có quyền chấp nhận mức rủi ro đó. Kiểm tra authority matrix.

**Không kiểm thử false negative.** Rule hoạt động với test đơn giản nhưng bị bypass trong tình huống thật. Thử negative/adversarial case an toàn.

**Không kiểm tra tác động phụ.** Control mới có thể tạo single point of failure hoặc làm chậm incident response. Đánh giá availability và recoverability.

**Dùng screenshot làm bằng chứng duy nhất.** Ảnh chụp không chứng minh control hoạt động liên tục. Dùng telemetry, test result và audit record.

**Gia hạn exception theo thói quen.** Risk landscape và evidence có thể đã thay đổi. Review lại từ đầu theo dữ liệu hiện tại.

**Đóng exception khi remediation mới ở trạng thái planned.** Chỉ đóng sau khi control chuẩn được enforce và test.

## 60. Bằng chứng cần có trong ORR

| Evidence | Điều cần chứng minh |
|---|---|
| Risk scenario/register | Asset, threat, vulnerability, impact và scope |
| Control requirement | Objective và primary control cần đáp ứng |
| Control gap record | Lý do, phạm vi và thời gian chưa đáp ứng |
| Compensating-control mapping | Control thay thế/bổ sung và objective được bảo vệ |
| Coverage analysis | Asset, identity, endpoint và path được bao phủ |
| Threat path/bypass analysis | Đường truy cập, evasion và shared dependency |
| Design assessment | Control có phù hợp về mặt thiết kế |
| Operating evidence | Control thực sự hoạt động trong môi trường |
| Test report | Positive, negative, bypass và failure-mode result |
| Monitoring/alert evidence | Health, drift, detection và acknowledgment |
| Residual risk assessment | Likelihood, impact, uncertainty và rationale |
| Approval/risk acceptance | Đúng risk owner và authority |
| Exception expiry/review | Ngày hết hạn, review cadence và trigger |
| Remediation plan | Target state, owner, due date và milestone |
| Runbook | Control failure, bypass và emergency handling |
| Retest/closure evidence | Control chuẩn đã được khôi phục hoặc risk đã thay đổi |

ORR cần kiểm tra evidence gắn với đúng service, environment, release và scope. Một policy hoặc test report của môi trường khác không tự chứng minh control đang hoạt động trên production.

## 61. Checklist readiness

| Câu hỏi | Điều kiện có thể chấp nhận |
|---|---|
| Risk scenario có rõ không? | Có asset, threat, weakness, event và impact |
| Control objective có được định nghĩa không? | Có kết quả bảo vệ cụ thể, đo được |
| Primary control gap có được ghi nhận không? | Có requirement, scope và lý do |
| Compensating control có mapping với objective không? | Biết rõ control thay thế hay bổ sung |
| Coverage có được đo không? | Có asset/path/user và risk-weighted coverage |
| Bypass path đã được phân tích chưa? | Có endpoint, API, service account và emergency path |
| Shared dependency đã được đánh giá chưa? | Có failure-domain analysis |
| Control design có phù hợp không? | Có threat mapping và rationale |
| Control operation đã được test chưa? | Có positive/negative test và evidence |
| Detective control có response path không? | Alert đến đúng owner và có acknowledgment |
| Failure mode của chính control đã rõ chưa? | Có stop condition và fallback |
| Side effect có được đánh giá không? | Có availability, privacy và recovery impact |
| Residual risk có được tính lại không? | Có likelihood, impact và uncertainty |
| Risk acceptor có đúng thẩm quyền không? | Có approval record |
| Exception có expiry và review không? | Có ngày cụ thể và trigger |
| Remediation có owner và milestone không? | Có due date và retest criteria |
| Evidence có đáng tin cậy không? | Có source, timestamp, scope và integrity |
| ORR có đủ bằng chứng không? | Có mapping, test, risk, approval và decision |

Nếu control gap có tác động nghiêm trọng, biện pháp bù đắp chưa được kiểm thử hoặc residual risk vượt risk appetite, không thể kết luận readiness chỉ dựa trên việc đã ghi nhận exception.

## 62. Tiêu chí hoàn tất đánh giá biện pháp bù đắp

Đánh giá có thể được xem là hoàn tất khi:

- Risk scenario, asset scope, threat path và impact được mô tả rõ.
- Control objective và primary control được xác định.
- Lý do control chuẩn chưa đáp ứng được ghi nhận.
- Compensating control được phân loại là substitute hoặc additional.
- Mapping thể hiện control giảm likelihood, impact hay hỗ trợ detection/response.
- Coverage, bypass resistance và shared dependency được kiểm tra.
- Design suitability và operating effectiveness được đánh giá riêng.
- Positive, negative, failure-mode và bypass test có bằng chứng phù hợp.
- False positive, false negative và response window được xem xét.
- Side effect, privacy, availability và recoverability được đánh giá.
- Residual risk và confidence được xác định theo methodology đã phê duyệt.
- Risk appetite/tolerance và authority được kiểm tra.
- Exception có scope, owner, approval, expiry, review và stop trigger.
- Remediation plan có milestone, due date và retest criteria.
- Monitoring phát hiện control drift hoặc mất hiệu lực.
- Runbook quy định xử lý khi control fail, bị bypass hoặc hết hạn.
- ORR lưu evidence, quyết định và rủi ro còn lại.

Khi nhóm có thể giải thích chính xác rủi ro nào được giảm, bằng chứng nào chứng minh biện pháp hoạt động, những đường đi nào vẫn có thể bị khai thác, điều kiện nào làm biện pháp mất hiệu lực và ai chịu trách nhiệm chấp nhận residual risk trong thời hạn xác định, quyết định readiness mới có cơ sở để bảo vệ và kiểm tra lại.
