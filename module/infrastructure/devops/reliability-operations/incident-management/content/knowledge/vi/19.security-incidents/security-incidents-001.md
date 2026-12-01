# Nhận diện dấu hiệu sự cố bảo mật trong quá trình vận hành

> **Chương:** Sự cố bảo mật  
> **Module:** `DEVOPS_INCIDENT_MANAGEMENT`  
> **Trọng tâm:** Nhận biết các dấu hiệu có thể liên quan đến xâm nhập, lạm dụng danh tính, thay đổi trái phép, rò rỉ dữ liệu và phá hoại trong quá trình vận hành; **xác minh và chuyển tuyến an toàn** mà không làm mất bằng chứng hoặc tự khẳng định nguyên nhân. Bài học liên kết phát hiện với phân cấp mức độ ảnh hưởng, Incident Command, giảm thiểu, khôi phục, truyền thông, postmortem không đổ lỗi, runbook và diễn tập.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **điểm yếu bảo mật**, **sự kiện bảo mật**, **dấu hiệu đáng ngờ**, **chỉ báo xâm nhập**, **nghi vấn sự cố** và **sự cố đã được xác nhận**.
2. Nhận diện các dấu hiệu từ xác thực, phân quyền, secret, audit log, ứng dụng, cloud/IAM, Kubernetes, CI/CD, database, object storage, endpoint và lưu lượng mạng.
3. Kết nối nhiều dấu hiệu có liên quan theo danh tính, tài nguyên, thời gian, phạm vi và hoạt động nghiệp vụ; biết cách giảm dương tính giả nhưng không bỏ sót rủi ro hậu quả lớn.
4. Xây dựng giám sát phòng thủ với logging có cấu trúc, cảnh báo dựa trên hành vi, kiểm tra tính toàn vẹn và nguồn chứng cứ độc lập.
5. Phân loại mức độ khẩn, biết **khi nào cần gọi security incident response**, privacy/legal và các chủ sở hữu hệ thống; tách công việc điều tra với điều phối Incident Command.
6. Ghi nhận thời điểm phát hiện, bằng chứng, độ chắc chắn và chuỗi quản lý chứng cứ; không làm thay đổi hiện trường ngoài ý muốn.
7. Chọn hướng **ngăn chặn/giảm thiểu an toàn**, cân bằng khả năng tiếp tục kinh doanh, bảo vệ người dùng và yêu cầu bảo toàn chứng cứ.
8. Xác nhận phục hồi không chỉ bằng HTTP 200, mà bằng **kiểm soát truy cập đã đúng**, bí mật đã được xử lý, phạm vi rủi ro được rà soát, dữ liệu và logging đáng tin cậy.
9. Thực hành trên một tình huống tài khoản CI bị nghi lạm dụng và soạn runbook ứng phó không đổ lỗi.

## 2. Sự cố bảo mật khác sự cố độ tin cậy như thế nào?

Một outage thường lộ ra qua tỷ lệ lỗi, độ trễ, saturation hoặc số người không hoàn thành tác vụ. **Sự cố bảo mật có thể xảy ra khi tất cả SLI của người dùng vẫn xanh.**

Ví dụ:

- Một danh tính dịch vụ hợp lệ bị sử dụng ngoài mục đích, đọc dữ liệu nhạy cảm và trả HTTP 200.
- Một quyền quản trị cloud bị cấp ngoài quy trình; hạ tầng vẫn hoạt động bình thường.
- Một API trả đúng dữ liệu nhưng **không thuộc quyền xem của người gọi**.
- Một pipeline CI/CD thay đổi cấu hình deploy hoặc secret không được phê duyệt mà service vẫn đạt SLO.
- Logs giám sát/audit bị tắt; người dùng chưa thấy lỗi nhưng khả năng phát hiện hành vi sai đã mất.

Đánh giá bảo mật thường xem xét ba thuộc tính **CIA**:

| Thuộc tính | Câu hỏi | Ví dụ ảnh hưởng |
| --- | --- | --- |
| **Confidentiality — bí mật** | Thông tin có bị xem, sao chép hoặc tiết lộ cho người không có quyền không? | Đọc/export dữ liệu khách hàng không được phép |
| **Integrity — toàn vẹn** | Dữ liệu, quyền truy cập hoặc phần mềm có bị thay đổi trái phép không? | Sửa số dư, đổi IAM policy, phát hành artifact bị can thiệp |
| **Availability — sẵn sàng** | Dịch vụ hoặc dữ liệu có bị ngăn sử dụng trái phép không? | Phá hoại dữ liệu, mã độc tống tiền, từ chối dịch vụ |

Một sự cố có thể ảnh hưởng cả ba. **Không coi bảo mật và reliability là hai tuyến không liên quan:** tài khoản bị lạm dụng có thể gây mất dữ liệu và outage; khi đó Incident Commander cần phối hợp cả khôi phục dịch vụ và phản ứng bảo mật.

### 2.1. Ba nguyên tắc hành động

1. **Nghi vấn không bằng kết luận.** Một hành vi lạ có thể là bảo trì, kiểm thử được phê duyệt hoặc lỗi telemetry; cần giữ giả thuyết cho tới khi kiểm chứng.
2. **Rủi ro cao không cần chờ SLO đỏ.** Dấu hiệu truy cập dữ liệu trái phép, thay đổi quyền quản trị hoặc secret bị lộ có thể cần escalation ngay.
3. **Bảo vệ con người và bằng chứng.** Giảm thiểu an toàn, hạn chế quyền truy cập chứng cứ, ghi nhận quyết định; không “dọn sạch” hiện trường chỉ để dashboard trở lại xanh.

## 3. Từ sự kiện đến incident: phân loại mức độ xác nhận

| Khái niệm | Ý nghĩa | Ví dụ | Hành động phù hợp |
| --- | --- | --- | --- |
| **Lỗ hổng/điểm yếu** | Điều kiện có thể bị lợi dụng, chưa chứng minh đã bị khai thác | Một thư viện có lỗ hổng hoặc quyền IAM quá rộng | Đánh giá phơi nhiễm, khắc phục, theo dõi |
| **Sự kiện bảo mật** | Hành động/trạng thái liên quan an ninh được quan sát | Đăng nhập thất bại, đổi IAM role, tạo API key | Ghi audit theo hợp đồng |
| **Dấu hiệu đáng ngờ** | Sự kiện khác thường hoặc trái chính sách, chưa đủ kết luận | Đăng nhập từ môi trường mới, nhiều lần đổi quyền | Triage với ngữ cảnh |
| **IOC — Indicator of Compromise** | Dấu vết có thể liên hệ hoạt động xâm nhập | Artifact, domain, hash hoặc tài khoản từng xuất hiện trong sự cố | Kiểm tra độ mới, nguồn và ngữ cảnh; có thể trùng hoạt động hợp lệ |
| **IOA — Indicator of Attack / dấu hiệu hành vi** | Chuỗi hành động gợi ý một kỹ thuật lạm dụng | Thử xác thực → đăng nhập thành công bất thường → cấp quyền mới | Tương quan và kiểm chứng ý định/quyền |
| **Nghi vấn security incident** | Có dấu hiệu đủ đáng tin hoặc hậu quả tiềm ẩn cần quy trình bảo mật | Một danh tính bị nghi truy cập tài nguyên nhạy cảm bất thường | Chuyển tuyến security IR, bảo toàn bằng chứng, đánh giá rủi ro |
| **Security incident đã xác nhận** | Hành vi trái phép/vi phạm chính sách hoặc tác động bảo mật đã được xác minh theo quy trình tổ chức | Xác nhận tài khoản bị dùng trái phép để xuất dữ liệu | Điều phối containment, eradication, recovery, đánh giá nghĩa vụ |

**Không phải mọi lần đăng nhập thất bại là một cuộc tấn công**, và không phải mọi kỹ thuật viên đăng nhập bằng tài khoản quản trị là hành vi trái phép. Nhưng một nhóm sự kiện nhỏ có thể đáng escalte nếu liên quan tới tài nguyên nhạy cảm hoặc quyền cao.

### 3.1. Lưu quan sát, giả thuyết và kết luận tách biệt

Ví dụ:

- **Quan sát:** API key của pipeline xuất hiện từ một nguồn truy cập không thuộc danh sách vị trí làm việc đã định, sau đó có thao tác sửa quyền.
- **Giả thuyết:** key bị lấy và đang bị sử dụng trái phép.
- **Còn chưa biết:** vị trí mạng có thể là runner mới được cấp phép không? Thao tác sửa quyền có ticket hay approval không?
- **Kiểm chứng tiếp theo:** đối chiếu inventory runner, change request, audit IAM và người sở hữu key.
- **Quyết định tạm thời:** chuyển security on-call, bảo toàn log và ngăn mở rộng quyền nếu policy cho phép.

Một mô tả “đã bị hack” lúc mới thấy địa chỉ IP lạ là kết luận quá mức. Một mô tả “không có rủi ro vì API vẫn 200” là thiếu an toàn.

## 4. Những dấu hiệu cần tìm ở các lớp hệ thống

| Lớp/nguồn | Dấu hiệu đáng điều tra | Bối cảnh cần kiểm chứng |
| --- | --- | --- |
| **Identity / SSO / IdP** | Đăng nhập thất bại tăng theo người dùng/IP, xác thực thành công sau chuỗi thất bại, thay đổi MFA, phiên mới bất thường | Thiết bị quản lý, VPN, lịch đi công tác, chính sách conditional access, thay đổi hỗ trợ |
| **IAM / cloud audit** | Cấp quyền cao, thay đổi trust policy, tạo credential, vô hiệu logging, đổi policy lưu trữ dữ liệu | Change ticket, IaC apply, break-glass được phê duyệt, actor và tài nguyên |
| **Ứng dụng/API** | Truy cập dữ liệu ngoài tenant, nhiều 403→200 bất thường, thao tác quản trị không khớp vai trò | Semantics endpoint, kiểm tra authorization tại domain, lỗi instrument |
| **Database** | Query hoặc export dữ liệu nhạy cảm ngoài lịch, đổi quyền/DDL bất thường, integrity check thất bại | ETL định kỳ, query của BI, tài khoản dịch vụ được phép |
| **Object storage** | Đọc hoặc liệt kê số lượng object nhạy cảm tăng đột biến, sửa access policy, bật truy cập công khai | Backup, migration, phân loại dữ liệu, chính sách truy cập |
| **Network / egress / DNS** | Egress bất thường tới destination mới, khối lượng dữ liệu khác baseline, C2/IOC theo threat intel | CDN, proxy, vendor mới, traffic mã hóa hợp lệ |
| **Endpoint / runtime** | Phát hiện mã độc, tiến trình trái chính sách, thay đổi hệ thống audit/EDR, thực thi không rõ nguồn | Bản cập nhật phần mềm, công cụ SRE được duyệt |
| **Kubernetes / container** | Tạo workload đặc quyền, thay service account/role binding, truy cập Secret khác thường, exec vào pod nhạy cảm | Job kiểm thử, hoạt động vận hành có approval |
| **CI/CD / artifact** | Runner lạ, token phát hành mới, workflow bị chỉnh ngoài review, artifact/signature không hợp lệ | Release pipeline, thay đổi IaC, thay đổi lịch chạy |
| **Secrets / vault** | Secret bị đọc hàng loạt, credential dùng từ môi trường mới, quay vòng bất thường | Kế hoạch rotation, migration và service account |
| **Audit/monitoring** | Log đột ngột mất, retention bị rút ngắn, clock/collector sai, rule bị silence hoặc cấu hình EDR đổi | Maintenance có phê duyệt, outage telemetry, lỗi quyền |

**Không đặt ngưỡng chung cho mọi nguồn.** Một thay đổi IAM đặc quyền không được phê duyệt có thể cần xem xét ngay; ngược lại hàng trăm truy cập object trong một job backup hợp lệ có thể là bình thường.

## 5. Danh tính và phiên làm việc: nơi cần quan sát đầu tiên

### 5.1. Mẫu hành vi đáng chú ý

- Nhiều lần xác thực không thành công trên **một tài khoản** hoặc nhiều tài khoản khác nhau, rồi bất ngờ thành công.
- Sử dụng credential của service account từ **runtime, vùng hoặc loại thiết bị** không thuộc inventory cho phép.
- Thay đổi MFA, phương thức khôi phục tài khoản hoặc trust policy ngoài lịch.
- Đăng nhập đặc quyền không khớp thay đổi được phê duyệt.
- Token đã bị thu hồi nhưng vẫn được ghi nhận dùng, hoặc phiên sống lâu bất thường so với policy.
- Cấp quyền rồi nhanh chóng truy cập dữ liệu nhạy cảm mà danh tính trước đó chưa từng cần.
- Hành động đăng nhập/đổi quyền/đọc dữ liệu nối tiếp ở các failure domain không bình thường.

Các tín hiệu trên đều là **gợi ý triage**, không phải kết luận danh tính đã bị chiếm. “Impossible travel” theo địa lý có thể sai do proxy/VPN, địa chỉ IP định vị sai hoặc cơ chế token; nên xét thiết bị, session, phương thức xác thực và kênh mạng thay vì chỉ tính khoảng cách.

### 5.2. Xem hành vi có phù hợp quyền và mục đích không?

Một actor có quyền kỹ thuật vẫn có thể thực hiện thao tác **không được phép theo nghiệp vụ**. Ví dụ tài khoản automation được đọc một số secret để deploy nhưng dùng để liệt kê toàn bộ vault trong giờ không có pipeline. Cần kiểm tra:

1. **Ai:** principal/service account và chủ sở hữu, loại credential.
2. **Ở đâu:** workload, runner, managed device, cloud account, vùng hoặc network boundary.
3. **Làm gì:** hành động API, quyền mới, resource nhạy cảm, quy mô truy cập.
4. **Khi nào:** lịch change, deployment, rotation, quyền khẩn, kỳ audit.
5. **Vì sao hợp lệ:** ticket, approval, identity purpose và least-privilege contract.
6. **Kết quả:** có thay đổi quyền/dữ liệu hoặc truy cập thành công không?

Đừng đưa user ID, địa chỉ IP đầy đủ nhạy cảm, session token hoặc secret vào kênh thông báo rộng. Dùng **mã tham chiếu có phân quyền** và dữ liệu tổng hợp.

### 5.3. Credential stuffing, password spraying và lỗi đăng nhập hợp lệ

Một spike `login_failed` có thể do người dùng quên mật khẩu, bot tự động hoặc credential stuffing. Để đánh giá:

- Tử số/mẫu số login theo ứng dụng, tài khoản và nguồn truy cập.
- Số danh tính khác nhau liên quan, chuỗi thất bại–thành công, MFA result.
- Có dấu hiệu đăng nhập thành công từ session không phù hợp thiết bị?
- Account lockout có gây tác động người dùng thật?
- Có đợt thay đổi SSO, DNS, certificate hoặc client version giải thích thất bại không?

Không chặn hàng loạt người dùng chỉ vì một tỷ lệ tăng khi chưa có kế hoạch giới hạn blast radius và bảo vệ tài khoản hợp lệ. Bộ phận security và chủ sở hữu IdP cần thống nhất biện pháp theo policy.

## 6. IAM và thay đổi quyền trái kỳ vọng

### 6.1. Những thay đổi cần có audit mạnh

| Hoạt động | Vì sao nhạy cảm | Kiểm tra ngữ cảnh |
| --- | --- | --- |
| Tạo quyền quản trị mới | Có thể mở rộng phạm vi truy cập và sửa cấu hình | Actor, approval, scope, thời gian hiệu lực |
| Thay trust policy/service account binding | Có thể cho phép principal khác dùng quyền | IaC diff, source principal, target role |
| Tạo access key/token cho tài khoản đặc quyền | Tăng bề mặt credential có thể bị lạm dụng | Owner, expiry, key inventory, môi trường |
| Vô hiệu hóa audit logging hoặc security controls | Làm giảm khả năng phát hiện và tái dựng | Change ticket, control plane health, log coverage |
| Đổi policy bucket từ private thành public | Có thể làm lộ dữ liệu | Data classification, access review, object ACL |
| Chỉnh quyền đọc dữ liệu giữa tenant | Rủi ro confidentiality/integrity | Domain authorization test, scope của thay đổi |
| Thay network policy/firewall/security group | Có thể mở exposure hoặc cắt kiểm soát | Change review, route, nguồn traffic, rollback plan |

**Một thay đổi đáng ngờ có thể do automation hợp lệ.** Tuy nhiên, với quyền cao và dữ liệu nhạy cảm, cần một **đường escalation theo tác động tiềm ẩn**, không chỉ gom vào ticket bảo trì nếu thiếu bằng chứng phê duyệt.

### 6.2. Mốc “thay đổi” và “hiệu lực” có thể khác nhau

Audit event ghi policy đã được cập nhật lúc 10:05 không tự chứng minh quyền mới đã được sử dụng lúc 10:05. Có thể cần xét:

- Event tạo/sửa quyền.
- Thời điểm cấu hình được áp dụng và có hiệu lực.
- Event assume-role/authorization theo principal.
- Truy cập dữ liệu/API sau khi thay đổi.
- Trường hợp permission rollback nhưng session token cũ vẫn còn hiệu lực theo cơ chế sản phẩm.

Khi ghi incident timeline, phân biệt **control-plane event**, **data-plane activity** và **phạm vi thực tế**, tránh suy luận “đã rò rỉ dữ liệu” chỉ từ việc bucket có cấu hình nguy hiểm trong một khoảng ngắn.

## 7. Ứng dụng và API: HTTP 200 không bảo đảm đúng quyền

Một API có thể trả HTTP 200 rất nhanh nhưng **trả dữ liệu của người khác**, nghĩa là confidentiality bị ảnh hưởng mà reliability metrics vẫn xanh.

### 7.1. Dấu hiệu ở tầng ứng dụng

- Một principal truy cập một số lượng resource khác thường không phù hợp vai trò.
- Log authorization ghi quyết định `deny`/`allow` bất nhất với quyền đã cấp.
- Thao tác thay đổi ownership, tenant boundary hoặc quyền đọc mà không có audit hợp lệ.
- Một endpoint dữ liệu nhạy cảm có sự tăng bất thường về volume hoặc số object được đọc.
- Số lần `403`/`401` tăng rồi tiếp theo là một chuỗi `200` cho cùng loại resource không bình thường.
- Kết quả domain integrity không khớp, ví dụ một order trỏ sang tenant khác.
- Truy vấn business output cho thấy dữ liệu đã được trả nhưng người nhận không nằm trong nhóm được phép.

**Cần kiểm chứng bằng dữ liệu cấp quyền thực**, không dựa duy nhất vào HTTP status. Endpoint lỗi 403/401 cũng có thể là kết quả **đúng** khi chặn truy cập trái phép.

### 7.2. Thiết kế log authorization có cấu trúc

Một audit event an toàn có thể chứa:

```json
{
  "event_type": "authorization_decision",
  "occurred_at": "2026-12-01T02:11:04Z",
  "service": "orders-api",
  "environment": "production",
  "request_class": "read_order_detail",
  "principal_ref": "principal-redacted-742",
  "resource_class": "order",
  "tenant_match": false,
  "decision": "deny",
  "policy_version": "policy-17",
  "trace_ref": "restricted-trace-ref",
  "outcome": "blocked"
}
```

Đây là mẫu giả định; **không** ghi token gốc, dữ liệu đơn hàng, credential, email hoặc payload chứa thông tin nhạy cảm. `principal_ref` chỉ là mã tham chiếu phục vụ điều tra có phân quyền. Quyết định từ enforcement point phải được đối chiếu với **kết quả đã thật sự gửi cho client**, nếu không có thể hiểu nhầm một yêu cầu bị chặn là truy cập thành công.

### 7.3. Kiểm thử từ ngoài vào

Ngoài log và metric, cần kiểm thử synthetic với **fixture và tài khoản được cấp phép**, chẳng hạn tài khoản A phải không đọc được object của tenant B. Kiểm thử phải được thiết kế an toàn, không dùng dữ liệu khách hàng thật làm probe và không cố ý tấn công hệ thống ngoài phạm vi được phê duyệt.

## 8. Cloud, Kubernetes và môi trường runtime

### 8.1. Cloud control plane

Sử dụng cloud audit logs hoặc công cụ giám sát tương ứng để theo dõi:

- Tạo/sửa role, policy và danh tính đặc quyền.
- Thay public access của object storage.
- Vô hiệu hóa log, thay retention hoặc cấu hình bảo vệ.
- Thay mạng, khóa mã hóa, snapshot, backup, cấu hình secrets.
- Tạo tài nguyên từ identity hoặc nguồn runtime không thuộc inventory.
- Truy cập dữ liệu nhạy cảm không tương thích với mục đích workload.

Rủi ro lớn là **mất audit đúng lúc cần**. Cần kiểm tra ingest, retention, quyền chỉ đọc và đường lưu log tách khỏi chính account có thể bị lạm dụng. Nếu hệ audit biến mất, không coi việc “không có dấu hiệu tấn công” là bằng chứng an toàn.

### 8.2. Kubernetes và workload identity

Các hành vi đáng điều tra gồm:

| Dấu hiệu | Tại sao quan trọng | Cần xác nhận |
| --- | --- | --- |
| RoleBinding/ClusterRoleBinding mới cấp quyền cao | Mở quyền truy cập cluster | Change/IaC approval, actor, scope |
| Pod được tạo với quyền đặc biệt ngoài baseline | Rủi ro phá cách ly hoặc truy cập host | Deployment policy, workload owner |
| Exec/attach vào workload nhạy cảm ngoài cửa sổ vận hành | Có thể là thao tác điều tra hợp lệ hoặc lạm dụng | Ticket, danh tính, log audit |
| ServiceAccount truy cập Secrets ngoài nhóm dự kiến | Nguy cơ lộ secret | Workload identity, danh sách quyền |
| Admission policy bị vô hiệu | Có thể bỏ qua kiểm soát bảo mật | Change approval, audit control plane |
| Runtime detection báo thực thi bất thường | Có thể có hành vi trái policy | EDR/runtime source, image provenance, action context |

Không lấy một sự kiện `kubectl exec` làm bằng chứng xâm nhập: đội on-call có thể cần debug. Điều cần kiểm tra là **quyền, thời điểm, mục đích, đối tượng và kết quả**. Các policy giám sát nên được thử với những tình huống bảo trì hợp lệ để giảm báo động giả.

### 8.3. IaC và drift

Một sự khác biệt giữa cấu hình triển khai thực tế và IaC được duyệt có thể do:

- Thay đổi khẩn có audit và kế hoạch đồng bộ lại.
- Một tác vụ automation không được cập nhật vào repository.
- Drift vô tình do thao tác thủ công.
- Thay đổi ngoài quy trình, có thể liên quan sự cố bảo mật.

Hệ phát hiện cần ghi **resource, diff đã làm sạch, actor, thời điểm và change owner**; không được khẳng định “compromise” chỉ vì một drift chưa được đối chiếu.

## 9. Dữ liệu: tính bí mật, toàn vẹn và dấu hiệu xuất dữ liệu bất thường

### 9.1. Đọc dữ liệu bất thường

Một DB query xuất hàng triệu bản ghi từ bảng nhạy cảm có thể là một job BI hợp lệ hoặc rủi ro nghiêm trọng. Các chiều giúp phân biệt:

- Dataset và mức độ nhạy cảm.
- Actor/service account, purpose và quyền đã được phê duyệt.
- Lịch job, ETL/backup dự kiến, sự kiện deploy gần đây.
- Số bản ghi/byte và số đối tượng so với baseline cùng cohort.
- Đích xuất dữ liệu và phương thức truy cập.
- Mức độ bất thường của chuỗi hành vi trước đó (đổi quyền, tạo token, tắt audit).
- Dấu vết xác nhận job đã chạy đúng script/approval hay không.

**Lưu lượng outbound lớn không tự chứng minh exfiltration.** Cần đối chiếu payload class, quyền, đối tác nhận hợp lệ, nguồn và kết quả. Không đẩy nội dung dữ liệu nhạy cảm vào hệ SIEM chỉ để tăng khả năng điều tra.

### 9.2. Toàn vẹn dữ liệu

Dấu hiệu rủi ro integrity gồm:

- Bản ghi hoặc quyền người dùng bị sửa không có event nghiệp vụ hợp lệ.
- Thay đổi số dư hoặc tồn kho không có nguồn giao dịch tương ứng.
- Schema migration ngoài change window.
- Hash/signature của artifact hoặc backup không khớp nguồn tin cậy.
- Consumer hoặc read model trả dữ liệu không đúng nhưng HTTP 200.

Một khác biệt giữa các bản sao có thể do **eventual consistency** hoặc dữ liệu đến muộn. Hãy dùng cutoff/watermark chung và nguồn có thẩm quyền khi đối soát. Với dữ liệu tài chính, cần kiểm tra **sự kiện logic và trạng thái cuối**, không chỉ tổng tiền vì sai lệch có thể bù trừ.

### 9.3. Quyền riêng tư và nghĩa vụ thông báo

Khi có dấu hiệu truy cập dữ liệu nhạy cảm, phối hợp security/privacy/legal theo quy trình tổ chức. Thời hạn và nghĩa vụ thông báo phụ thuộc **loại dữ liệu, hợp đồng và pháp luật áp dụng**; không áp đặt một mốc pháp lý chung trong runbook kỹ thuật. Cần lưu rõ **thời điểm phát hiện nghi vấn**, **thời điểm xác nhận phạm vi**, **loại dữ liệu** và quyết định của các bộ phận có thẩm quyền.

## 10. CI/CD, software supply chain và secrets

### 10.1. Những dấu hiệu trong quá trình triển khai

- Workflow CI được sửa ngoài code review hoặc bởi danh tính không phải owner.
- Runner xuất hiện từ vùng/hạ tầng không thuộc inventory.
- Artifact được triển khai có digest/signature khác artifact đã được build/phê duyệt.
- Service account CI bất ngờ tạo quyền IAM mới, đọc nhiều secrets hoặc thao tác ngoài scope deploy.
- Pipeline bảo vệ branch, kiểm thử bảo mật, SBOM/attestation hoặc signing bị tắt.
- Một token bị sử dụng sau khi runner kết thúc hoặc từ môi trường không hợp lệ.
- Secret bất ngờ xuất hiện trong log/artifact/public repository.

Cần lưu liên kết **commit → build → artifact → approval → deploy**. Dấu hiệu lạ ở một mắt xích không tự chứng minh các artifact đã phát hành bị nhiễm; nhưng đây là căn cứ để **tạm dừng rollout liên quan và xác minh provenance** nếu rủi ro cao.

### 10.2. Secret bị nghi lộ: hai câu hỏi khác nhau

1. **Secret có bị công khai/truy cập trái phép không?** Phân loại nguồn, phạm vi, thời gian tồn tại và mức quyền.
2. **Secret đã bị sử dụng trái phép chưa?** Cần audit usage, principal, môi trường, resource và hành vi liên quan.

Ngay cả khi chưa chứng minh đã bị dùng, credential có quyền cao và dấu hiệu đã lộ có thể yêu cầu **thu hồi/quay vòng có kiểm soát ngay** theo chính sách, vì hậu quả nếu trì hoãn rất lớn. Phối hợp service owner để tránh cắt toàn bộ dịch vụ hoặc làm hỏng quy trình khôi phục. Không gửi secret gốc lên kênh incident hoặc yêu cầu kỹ sư chụp lại token để chứng minh.

### 10.3. Giữ bằng chứng khi cần rollback

Nếu nghi artifact bị can thiệp, cần bảo toàn metadata, commit/digest, audit log, thời điểm deploy và trạng thái tài nguyên theo quy trình. Việc rollback ứng dụng có thể cần làm nhanh để bảo vệ người dùng, nhưng không nên **xóa ngay image, logs hoặc audit trail** trước khi security IR xác định cách thu thập phù hợp. Các bước forensic chi tiết và quyết định cô lập phụ thuộc hạ tầng, thẩm quyền và playbook của tổ chức.

## 11. Thiết kế telemetry cho phát hiện bảo mật

### 11.1. Một sự kiện bảo mật cần có những gì?

| Trường/nhóm | Ý nghĩa | Lưu ý |
| --- | --- | --- |
| `occurred_at` và `ingested_at` | Khi hành vi xảy ra và khi hệ nhận log | UTC/offset, độ trễ, đồng hồ nguồn |
| `event_type` / `action` | Loại hành động: login, assume role, policy update, data export | Dùng tên chuẩn hóa, không chuỗi tự do bất tận |
| `outcome` | Thành công, thất bại, blocked, unknown | Phân biệt attempt với thực thi thành công |
| `actor_ref` / `principal_type` | Danh tính và loại credential | Có phân quyền truy cứu, hạn chế PII |
| `resource_type` / `resource_ref` | Đối tượng bị truy cập | Che thông tin nhạy cảm trong notification |
| `environment` / `region` / `tenant_class` | Phạm vi và failure domain | Nhãn số lượng hữu hạn |
| `source_context` | Runtime/runner/managed device/network class | Không dựa duy nhất vào IP địa lý |
| `request_ref` / `trace_ref` | Liên hệ logs/traces theo phép điều tra | Không đưa ID động thành label metric |
| `auth_policy_version` / `change_ref` | Quy tắc và approval liên quan | Giúp phân biệt thay đổi hợp lệ |
| `collector_health` / `source_id` | Chất lượng nguồn và xuất xứ | Phát hiện mất audit/log |
| `classification` | Mức nhạy cảm của sự kiện hoặc dataset | Kiểm soát retention và quyền truy cập |

Dữ liệu phải phù hợp chính sách bảo vệ thông tin, tránh lưu password, session token, private key, payload cá nhân trong telemetry thông thường. **Ít nhưng đúng và có thể kiểm chứng** tốt hơn ghi mọi thứ không kiểm soát.

### 11.2. Phát hiện khoảng mù bảo mật

Những tín hiệu cần tự giám sát:

- Audit source đột ngột ngừng gửi dù control plane còn hoạt động.
- Bộ thu log/SIEM ingestion delay tăng, queue/dropped event tăng.
- Endpoint agent/EDR mất heartbeat hoặc không báo kết quả health.
- Cloud audit logging bị tắt hoặc retention đổi ngoài approval.
- Thời gian giữa event và detection tăng bất thường.
- Rule/notification bị disable hoặc silence quá rộng.
- Một vùng/tenant có số nguồn audit thấp hơn inventory kỳ vọng.

Khi nguồn bảo mật mất, **không coi dashboard không có dấu hiệu xấu là bằng chứng dịch vụ an toàn**. Cần nguồn chứng cứ ngoài băng và đánh giá khả năng incident bị che khuất, đồng thời điều tra monitoring outage.

## 12. Phân tích phát hiện: từ ngưỡng đơn đến chuỗi hành vi

Một alert “số lần login thất bại vượt ngưỡng” có thể gây nhiễu khi IdP hoặc client lỗi đồng thời. Trong nhiều trường hợp, **chuỗi sự kiện có liên quan** phản ánh rủi ro tốt hơn.

### 12.1. Ví dụ chuỗi cần kiểm chứng

```mermaid
flowchart LR
    A[Đăng nhập thất bại bất thường] --> B[Đăng nhập thành công]
    B --> C[Thay đổi quyền / tạo credential]
    C --> D[Truy cập resource nhạy cảm tăng]
    D --> E[Security triage]
    E --> F{Hoạt động có approval và khớp inventory?}
    F -- Có --> G[Phân loại hợp lệ / cải tiến alert]
    F -- Không hoặc chưa rõ --> H[Escalate + bảo toàn chứng cứ]
```

Sơ đồ là **mô hình tương quan**, không khẳng định A→B→C→D đã xảy ra do một kẻ tấn công. Cần bảo đảm cùng principal/credential hoặc quan hệ actor–resource đủ chứng minh, đồng hồ tương thích và không trộn hoạt động của nhiều người dùng.

### 12.2. Các mức ưu tiên tín hiệu

| Loại quan sát | Ví dụ | Đường xử lý |
| --- | --- | --- |
| **Ngưỡng bất thường nhưng rủi ro thấp** | Lỗi đăng nhập tăng ở account test | Xem baseline, health IdP, owner; ticket nếu cần |
| **Thay đổi quyền cao không có approval** | Role mới có khả năng đọc secret hoặc sửa audit | Security triage khẩn, xác minh actor/change |
| **Hành vi liên hoàn** | Credential mới → đổi quyền → đọc nhiều object | Ưu tiên xác minh theo principal và resource |
| **Bằng chứng integrity bị vi phạm** | Có xác nhận ghi sửa dữ liệu không được phép | Security incident và domain owner ngay |
| **Nghi nguy cơ lộ dữ liệu** | Log/object access bất thường tới dataset nhạy cảm | Tạm kiểm soát rủi ro, privacy/security tham gia |
| **Telemetry bảo mật mất** | Audit log dừng, control vẫn chạy | Khôi phục visibility, kiểm chứng ngoài và phân cấp risk |
| **Threat intel IOC khớp một lần** | Địa chỉ/domain bị gắn cờ | Kiểm tra chất lượng, độ mới và ngữ cảnh, tránh chặn mù |

### 12.3. Đừng dùng điểm rủi ro như kết luận

Có thể dùng risk score nội bộ để ưu tiên hàng đợi, nhưng phải ghi rõ:

- Loại bằng chứng, độ tin cậy và độ độc lập.
- Tác động tiềm ẩn: data classification, quyền, tài nguyên.
- Số lượng và cửa sổ quan sát hợp lệ.
- Ngữ cảnh maintenance/allowlist có owner và expiry.
- Điều kiện escalation bắt buộc ngoài score.
- Cơ chế feedback và đo false positive/false negative.

Không lấy một số `risk=0.97` không có giải thích làm căn cứ duy nhất để tuyên bố tài khoản đã bị compromise.

## 13. Ví dụ truy vấn phòng thủ: logs và metrics

Các ví dụ sau chỉ để **đào tạo cách phát hiện và kiểm chứng**. Cần đổi tên bảng/metric, chuẩn hóa schema, bảo đảm quyền truy vấn, kiểm tra độ bao phủ và số lượng mẫu trước khi dùng trong production.

### 13.1. SQL: nhóm đăng nhập thất bại theo principal

Giả sử bảng `auth_audit_events` có các trường `event_time`, `principal_ref`, `source_class`, `outcome`, `environment`. Truy vấn PostgreSQL minh họa:

```sql
SELECT
  principal_ref,
  source_class,
  COUNT(*) AS failed_attempts,
  MIN(event_time) AS first_seen,
  MAX(event_time) AS last_seen
FROM auth_audit_events
WHERE environment = 'production'
  AND event_time >= NOW() - INTERVAL '15 minutes'
  AND outcome = 'failure'
GROUP BY principal_ref, source_class
HAVING COUNT(*) >= 20
ORDER BY failed_attempts DESC;
```

**Không coi ≥20 là ngưỡng chuẩn ngành.** Chọn ngưỡng từ baseline, mức rủi ro, chức năng, số tài khoản và chất lượng log. Cần kiểm tra tài khoản dùng cho integration, IdP outage, retry được tạo bởi client, và tổng số phiên thành công sau thất bại.

Truy vấn này không trực tiếp chỉ ra địa chỉ IP, mật khẩu hay secret; khi điều tra phải truy xuất chi tiết qua công cụ có phân quyền. Không copy danh sách principal thô vào channel rộng.

### 13.2. SQL: thay đổi đặc quyền cần đối chiếu approval

Giả sử `iam_audit_events` lưu hành động đã được thực thi và `approved_changes` chứa change ID hợp lệ trong cùng phạm vi thời gian.

```sql
SELECT
  a.event_time,
  a.actor_ref,
  a.resource_ref,
  a.action,
  a.change_ref
FROM iam_audit_events AS a
LEFT JOIN approved_changes AS c
  ON a.change_ref = c.change_ref
 AND a.resource_ref = c.resource_ref
 AND a.event_time >= c.valid_from
 AND a.event_time < c.valid_until
WHERE a.environment = 'production'
  AND a.event_time >= NOW() - INTERVAL '1 hour'
  AND a.action IN (
    'grant_admin_role',
    'create_privileged_credential',
    'disable_audit_logging'
  )
  AND c.change_ref IS NULL;
```

Đây là ví dụ **đối chiếu không thấy approval phù hợp trong nguồn hiện có**, chứ chưa chứng minh hành động là trái phép: có thể thiếu change_ref, approval ở hệ khác, clock lệch, hoặc break-glass đã được phép. Những trường hợp này cần được rà soát với owner/security và audit trail.

### 13.3. PromQL: tỷ lệ thất bại xác thực

Nếu counter `auth_attempts_total` được khởi tạo nhất quán với nhãn `result` và `service`:

```promql
sum by (service) (
  rate(auth_attempts_total{result="failure"}[10m])
)
/
sum by (service) (
  rate(auth_attempts_total[10m])
)
```

Dùng số mẫu, số principal và baseline để hiểu tỷ lệ. **Series `failure` vắng mặt hoặc mẫu số 0 không được coi là 0 lỗi.** Với hành vi bảo mật rủi ro cao, việc một sự kiện privilege escalation cần điều tra không nên phụ thuộc vào tỷ lệ login thất bại toàn dịch vụ.

### 13.4. Trạng thái mất dữ liệu audit

Một nguồn audit có heartbeat độc lập, ví dụ `security_audit_source_heartbeat_timestamp_seconds`:

```promql
(
  time() -
  security_audit_source_heartbeat_timestamp_seconds{
    source="cloud-audit",
    environment="production"
  }
) > 300
```

Nếu series biến mất hoàn toàn, biểu thức có thể không trả dữ liệu. Cần giám sát `absent_over_time` và **expected sources inventory**, đồng thời kiểm tra ingestion/notification:

```promql
absent_over_time(
  security_audit_source_heartbeat_timestamp_seconds{
    source="cloud-audit",
    environment="production"
  }[10m]
)
```

Các ngưỡng 300 giây/10 phút chỉ minh họa. Nếu có nhiều account/region, cần kiểm tra **từng nguồn kỳ vọng**; một metric còn ở region-a không chứng minh region-b đang gửi. Heartbeat đường thu cũng không chứng minh nguồn audit phát **đủ mọi sự kiện**, nên phải kiểm tra completeness và khả năng ghi audit ở đầu nguồn.

### 13.5. Pseudocode cho rule tương quan

```yaml
# Logic khái niệm, KHÔNG phải cú pháp của một SIEM cụ thể.
rule: privileged_access_sequence_needs_review
window: 30m
scope: same_principal_and_environment
conditions:
  - successful_login_from_unrecognized_runtime
  - privileged_policy_change
  - access_to_sensitive_resource
context_required:
  - approved_change
  - managed_runner_inventory
  - credential_owner
  - audit_source_health
outcome: security_triage
notes:
  - "Không tự kết luận compromise khi chưa xác minh."
  - "Giữ đường escalation riêng cho truy cập dữ liệu trái phép."
```

Ưu điểm của mô hình là buộc người thiết kế nêu rõ **cùng principal, cùng phạm vi và thời gian**. Điểm cần cảnh giác: actor có thể là service account dùng chung; các sự kiện đến muộn; nguồn logs có thể bị thiếu ngay khi có nghi vấn. Trong production, quy tắc phải được kiểm thử bằng dữ liệu lịch sử và các ca hợp lệ.

## 14. Đối chiếu bằng chứng và giảm nhận định sai

Một dấu hiệu bảo mật thường có nhiều lời giải thích. Đừng đếm số biểu đồ đỏ; hãy hỏi mỗi nguồn thực sự chứng minh điều gì.

### 14.1. Bảng giả thuyết

| Giả thuyết | Dấu hiệu hỗ trợ | Dấu hiệu phản bác hoặc cần kiểm tra | Phép kiểm chứng an toàn |
| --- | --- | --- | --- |
| **Credential automation bị lộ** | Dùng ngoài runner inventory, có IAM change và secret read bất thường | Runner mới vừa được cấp phép hoặc change khẩn | Đối chiếu runner/approval, audit IAM, usage trail và owner |
| **Bảo trì hợp lệ** | Change ticket, actor có trách nhiệm, thời gian/scope khớp | Thao tác mở rộng ngoài ticket hoặc thiếu event phê duyệt | Xác minh qua owner/change control |
| **Lỗi auth của client** | Failed login tăng nhưng không có success bất thường, version mới triển khai | Nhiều account khác nhau và login success không mong đợi | RUM/IdP health, phân nhóm version/thiết bị |
| **Đọc dữ liệu trái phép** | Actor không có business purpose, dataset nhạy cảm bị truy cập, sai tenant | Job ETL/backup có phê duyệt cùng phạm vi | Domain authorization, approval, data access audit |
| **Mất telemetry chứ chưa chắc bị tắt audit** | Logs biến mất, collector errors/queue đầy | Audit control plane ghi lệnh disable logging | So sánh nguồn audit ngoài, expected source inventory |
| **Phần mềm/artifact bị can thiệp** | Digest không khớp, workflow đổi bất thường | Build hợp lệ từ commit khác chưa cập nhật hệ chứng thực | Kiểm tra provenance, signed artifact, release owner |

Không nên hợp nhất báo cáo của các nhóm khác nhau nếu chúng có failure domain hoặc hậu quả riêng. **Một sự cố bảo mật có thể diễn ra song song với một outage** mà không cùng root cause.

### 14.2. Alert storm và giảm nhiễu đặc thù bảo mật

Trong một sự cố SSO, hàng nghìn `login_failed` có thể xuất hiện cùng lúc. Có thể **group** alert theo IdP, environment và loại triệu chứng để tránh paging bão, nhưng vẫn cần giữ:

- Một đường riêng cho thành công bất thường ở tài khoản đặc quyền.
- Một đường riêng cho thay đổi quyền, tắt audit và truy cập dữ liệu nhạy cảm.
- Kết quả block/allow, không chỉ số request thất bại.
- Bằng chứng danh tính và giờ, giữ trong hệ được bảo vệ.
- Tín hiệu monitoring mất để không tô xanh khi log bị cắt.

Silence trong maintenance phải hẹp, có owner/expiry; không tắt toàn bộ security alerts chỉ để giảm ồn.

## 15. Ghi nhận và bảo toàn chứng cứ ngay từ đầu

Một nghi vấn có thể trở thành điều tra bảo mật chính thức, yêu cầu chứng cứ có nguồn gốc và không bị sửa đổi tùy tiện.

### 15.1. Các trường cần ghi

```text
Security incident candidate: SEC-2026-0XX
Detected at (UTC): [timestamp của kênh có thể hành động]
First source: [IdP / SIEM / cloud audit / support / partner / manual]
Observation: [sự kiện, hành vi, outcome; không khẳng định root cause]
Scope: [environment, principal class, resource type, region]
Potential impact: [confidentiality / integrity / availability]
Evidence references: [ID, link có phân quyền, nguồn gốc]
Event time vs received time: [tách riêng]
Confidence: [observed / suspected / confirmed / unknown]
Data classification: [public / internal / restricted theo policy]
Preservation action: [who, when, where, access-controlled]
Owner: [security on-call + service owner]
Next verification and deadline: [phép kiểm chứng cụ thể]
Decision: [severity, IC, containment approval nếu có]
```

Không ép phải điền “attacker identity”, “root cause” hoặc “data breach confirmed” khi chưa đủ bằng chứng.

### 15.2. Chuỗi quản lý chứng cứ (chain of custody)

Đối với chứng cứ phải lưu giữ nghiêm ngặt, tối thiểu nên ghi:

| Thành phần | Nội dung cần có |
| --- | --- |
| **Nguồn** | Hệ, account, region, loại log/snapshot, phiên bản |
| **Người/công cụ thu thập** | Danh tính, quyền và phương pháp theo playbook |
| **Mốc thời gian** | Thời gian nguồn, thu thập, sao chép, nhận |
| **Tính toàn vẹn** | Hash/checksum khi phù hợp, cơ chế lưu chỉ ghi/không sửa |
| **Nơi lưu** | Kho chứng cứ được bảo vệ, mã định danh và retention |
| **Lịch sử truy cập** | Ai đã xem, xuất, sao chép hoặc chuyển giao |
| **Giới hạn** | Có log bị mất, sampling, clock skew hay thiếu vùng không? |
| **Chuyển giao** | Người nhận, mục đích, thời gian và quyền truy cập |

Quy trình forensic chi tiết phải theo hướng dẫn security/forensics của tổ chức. **Không tự ý chạy công cụ quét, xóa dữ liệu, khởi động lại host hoặc can thiệp tài khoản nghi vấn** trước khi cân nhắc rủi ro và chính sách ứng phó. Trong trường hợp nguy hiểm đang diễn ra, security incident lead có thể ưu tiên containment khẩn; cần ghi căn cứ và tác động lên chứng cứ.

### 15.3. Log không hoàn hảo

- Audit event có thể đến muộn vì queue hoặc outage.
- Client/partner có thể dùng đồng hồ lệch.
- Logs có thể bị sampling hoặc không bao phủ tất cả tenants.
- Traces của luồng async có thể đứt.
- Timestamps từ nguồn đã bị nghi chiếm quyền có thể không đáng tin như log thu từ một hệ độc lập.

Giữ **event_time, received_at, nguồn và sai số** riêng. Không biến “không thấy log” thành bằng chứng rằng hành vi chưa xảy ra.

## 16. Quy trình triage security incident trong vận hành

```mermaid
flowchart TD
    A[Signal: identity / audit / EDR / data / partner] --> B[Intake: source, time, scope, evidence]
    B --> C{Rủi ro cao hoặc hành vi đang diễn ra?}
    C -- Có --> D[Security on-call + Incident Command theo policy]
    C -- Chưa rõ --> E[Kiểm tra telemetry, baseline, change approval]
    E --> F[Đối chiếu audit độc lập, owner và business outcome]
    F --> C
    D --> G[Phân công evidence, containment, service impact, comms]
    G --> H[Đánh giá containment an toàn và bảo toàn chứng cứ]
    H --> I[Thực hiện biện pháp được phê duyệt]
    I --> J[Kiểm tra truy cập, dữ liệu, artifact, secret, audit coverage]
    J --> K{Rủi ro đã khống chế, dịch vụ ổn và bằng chứng đủ?}
    K -- Chưa --> G
    K -- Có --> L[Recovery theo policy, báo cáo, postmortem]
```

### 16.1. Mười câu hỏi trong giai đoạn đầu

1. **Tín hiệu đầu tiên là gì?** Nguồn, mốc thời gian, độ mới, độ bao phủ, kết quả `allow/deny/success/failure`.
2. **Tài sản nào liên quan?** Identity, tenant, account cloud, secret, ứng dụng, kho dữ liệu, CI runner.
3. **Hậu quả tiềm ẩn là gì?** Bảo mật dữ liệu, integrity, availability, customer trust, nghĩa vụ liên quan.
4. **Hoạt động còn diễn ra không?** Có log/session mới, thay đổi quyền, data reads, policy changes?
5. **Có thay đổi được phép trùng mốc không?** Ticket, deploy, break-glass, rotation, pentest có phê duyệt.
6. **Audit có đầy đủ không?** Có missing logs, collector outage, clock skew, rule silence?
7. **Nguồn độc lập nào kiểm chứng?** IdP, cloud audit, domain logs, object access, endpoint telemetry, change history.
8. **Cần bảo vệ ngay điều gì?** Credential đặc quyền, luồng xuất dữ liệu, quyền tenant, artifact pipeline.
9. **Ai có thẩm quyền quyết định?** Security incident lead, Incident Commander, service/data owner, privacy/legal.
10. **Bước kế tiếp và nhịp cập nhật?** Chủ thể điều tra, điều kiện escalation và bằng chứng cần thu.

Thời gian phản ứng cụ thể theo severity/policy của đơn vị. Với dấu hiệu có hậu quả lớn, **không chờ đủ cả mười câu trả lời** mới escalate.

### 16.2. Phân biệt triage với điều tra nguyên nhân gốc

Triage nhanh nhằm xác định **có nguy cơ cần hành động hay không** và đường ứng phó phù hợp. Điều tra root cause, actor attribution, mức lan rộng có thể cần nhiều giờ/ngày. Không giữ dịch vụ ở trạng thái phơi nhiễm chỉ vì chưa biết đầy đủ root cause; nhưng cũng không thực hiện hàng loạt thay đổi không thể đảo ngược khi chưa đánh giá side effect.

## 17. Phân cấp mức độ và chuyển tuyến phối hợp

Bảo mật có các chiều severity khác reliability: một tài khoản đọc dữ liệu nhạy cảm sai quyền có thể nguy hiểm dù traffic rất thấp. Sử dụng **policy nội bộ** để gán SEV, không áp một bảng điểm cứng làm tiêu chuẩn chung.

| Tình huống | Rủi ro gợi ý | Tuyến phản ứng |
| --- | --- | --- |
| Nhiều failed login không có success và có thay đổi SSO hợp lệ | Có thể false positive hoặc abuse thử nghiệm | Security triage, xác minh ngữ cảnh, theo dõi |
| Một credential production có quyền cao bị nghi lộ | Nguy cơ privilege misuse và tiếp cận dữ liệu | Security on-call khẩn, chủ sở hữu credential, chuẩn bị containment |
| Thay đổi IAM đặc quyền ngoài approval | Có thể mở rộng truy cập trái phép | Security IR và cloud owner, xác minh actor và hiệu lực |
| Xác nhận đọc chéo tenant hoặc sửa dữ liệu trái phép | Confidentiality/integrity có thể đã bị vi phạm | Kích hoạt incident security và domain owner ngay |
| Dấu hiệu malware/ransomware đang phá hoại | Availability/integrity chịu nguy cơ cấp bách | Security incident lead, containment phối hợp service |
| Số liệu audit biến mất tại hệ nhạy cảm | Khoảng mù phát hiện có rủi ro cao | Security + observability, kiểm chứng ngoài |
| Vulnerability chưa có bằng chứng khai thác | Rủi ro cần khắc phục ưu tiên | Vulnerability management; escalation nếu có phơi nhiễm/ảnh hưởng lớn |
| Thay đổi IaC được phê duyệt nhưng rule cảnh báo | Chưa phải incident bảo mật nếu đã xác minh hợp lệ | Phân loại benign, cải tiến detection với owner |

### 17.1. Ai cần tham gia?

- **Security incident lead / SOC / IR:** quyết định về nghi vấn xâm nhập, containment, chứng cứ và phạm vi điều tra.
- **Incident Commander:** điều phối timeline, severity, mục tiêu, phụ thuộc, họp tình trạng và quyết định tích hợp.
- **Service owner / SRE:** đánh giá hậu quả dịch vụ, áp dụng giảm thiểu an toàn, xác nhận reliability.
- **Identity/cloud/platform owner:** IAM, secrets, control plane, Kubernetes, audit trail.
- **Data owner / privacy / legal:** phân loại dữ liệu, khả năng truy cập hoặc rò rỉ, nghĩa vụ liên quan.
- **Communications / support:** ngôn ngữ truyền thông đã xác minh, đầu mối khách hàng/đối tác.
- **Forensics chuyên trách (khi cần):** thu thập/bảo toàn chứng cứ với quy trình phù hợp.

Nếu tổ chức nhỏ, một người có thể kiêm nhiều vai trò nhưng phải **phân biệt quyền phê duyệt containment và thay đổi dữ liệu**. Chỉ IC/SRE không đủ thẩm quyền tự công bố một vụ rò rỉ dữ liệu nếu quy trình yêu cầu security/privacy/legal xác nhận.

### 17.2. Giữ hai nhịp điều phối

Trong một sự cố vừa bảo mật vừa dịch vụ, có thể cần:

1. **Nhịp giảm tác động người dùng:** SLI, traffic, rollback/failover, backlog, correctness.
2. **Nhịp xử lý bảo mật:** phạm vi credential, khả năng truy cập dữ liệu, chứng cứ, containment, trách nhiệm thông báo.

Một hành động nhanh như xóa pod/rotate key có thể cải thiện tình trạng hiện tại nhưng làm mất volatile evidence hoặc gián đoạn các service khác. Hai luồng cần thống nhất trước những bước có tính phá hủy, trừ khi có tình huống khẩn được playbook cho phép.

## 18. Containment an toàn và trade-off với bằng chứng

### 18.1. Những lựa chọn thường được cân nhắc

| Biện pháp | Mục tiêu | Rủi ro/điều kiện phải xét |
| --- | --- | --- |
| Thu hồi hoặc quay vòng credential | Ngăn sử dụng credential bị nghi lộ | Dịch vụ nào đang phụ thuộc, session còn hiệu lực, cách rollback |
| Thu hẹp IAM policy / khóa role nhạy cảm | Giảm đặc quyền có thể bị lạm dụng | Có cắt đường khôi phục/backup hoặc ảnh hưởng khách hàng không? |
| Cô lập workload/endpoint | Hạn chế truy cập tiếp hoặc lan rộng | Có mất chứng cứ volatile, phá traffic sản xuất hoặc gián đoạn điều tra? |
| Tạm dừng rollout CI/CD | Tránh phân phối artifact chưa được xác minh | Có thay đổi bảo mật khẩn cấp khác bị chặn không? |
| Chặn đường xuất dữ liệu có rủi ro | Hạn chế thiệt hại tiềm ẩn | Ảnh hưởng legitimate partners, backup, pipeline nghiệp vụ |
| Bảo toàn snapshot/log/artifact | Phục vụ điều tra và đối chiếu | Phân quyền, bảo mật, chi phí, thời gian, tính hợp lệ phương pháp |
| Khôi phục từ artifact/backup tin cậy | Trả hệ về trạng thái được kiểm soát | Cần xác minh integrity và khả năng tái nhiễm |
| Tăng logging giám sát có kiểm soát | Thu thêm bằng chứng để phân loại hành vi | Tránh thu thập PII/secret quá mức và quá tải pipeline |

**Không tự động “xóa tất cả nguồn nghi vấn”** hoặc chạy công cụ kiểm tra không được phê duyệt. Biện pháp cần dựa trên quyết định của người có thẩm quyền, mức khẩn, rủi ro side effect và yêu cầu giữ chứng cứ.

### 18.2. Nếu đang có nguy cơ tổn thất thật

Có những trường hợp không thể chờ hoàn tất forensic trước khi ngăn chặn. Security incident lead có thể yêu cầu **containment tức thời** nếu tiếp tục để hệ hoạt động sẽ gây hậu quả nghiêm trọng. Khi đó cần:

1. Ghi rõ bằng chứng/rủi ro dẫn tới quyết định.
2. Đánh dấu thời điểm, người duyệt, phạm vi biện pháp.
3. Thu thập chứng cứ khả thi **không trì hoãn không an toàn**.
4. Kiểm tra tác động phụ lên dịch vụ và dữ liệu.
5. Tạo điều kiện phục hồi và phương án rollback kiểm soát được.

Mục tiêu là giảm hậu quả đồng thời giữ **đủ dấu vết** để hiểu chuyện gì đã xảy ra; hai mục tiêu không phải lúc nào cũng tối ưu cùng lúc.

## 19. Giao tiếp khi nghi vấn chưa được xác nhận

Một trong những lỗi nghiêm trọng nhất là thông báo chắc chắn “bị tấn công/rò rỉ” chỉ từ một alert chưa kiểm chứng; lỗi đối nghịch là phủ nhận mọi rủi ro vì chưa thấy dữ liệu bị lấy.

### 19.1. Mẫu cập nhật nội bộ

```text
Security incident candidate: [SEC-ID]
Detected at: [timestamp UTC]
Initial source: [cloud audit / IdP / data access / EDR / partner]
Observed:
- [Thao tác cụ thể, kết quả, tài nguyên/role bị tác động]
- [Mốc và phạm vi đã kiểm tra]

Suspected:
- [Giả thuyết lạm dụng danh tính / thay đổi trái phép]
- [Chưa khẳng định actor hoặc data exposure]

Unknown:
- [Phạm vi credential, dữ liệu đã đọc, thời điểm bắt đầu]
- [Telemetry có đủ ở mọi account/region không?]

Current action:
- Security lead đang đối chiếu approval và audit độc lập.
- Service owner đánh giá containment và tác động dịch vụ.
- Evidence được lưu trong kho hạn chế quyền.

Next update: [thời điểm, timezone, owner]
```

### 19.2. Truyền thông bên ngoài

Chỉ những người có thẩm quyền, thường phối hợp security, privacy/legal, support và communications, mới quyết định phát thông báo tới khách hàng/đối tác hoặc cơ quan liên quan theo quy trình. Nội dung phải tách:

- **Điều đã xác minh** và phạm vi dữ liệu/dịch vụ.
- **Điều đang điều tra** và giới hạn hiện tại.
- **Biện pháp đã thực hiện** để bảo vệ hệ thống và người dùng.
- **Hành động người dùng cần làm** khi có căn cứ (ví dụ thay mật khẩu theo hướng dẫn chính thức).
- **Mốc cập nhật tiếp theo** và kênh hỗ trợ.

Không chia sẻ IoC nội bộ nhạy cảm, payload hoặc dữ liệu cá nhân không cần thiết; không hứa thời điểm khôi phục chắc chắn khi chưa có đủ bằng chứng.

## 20. Case study: danh tính CI bị nghi lạm dụng sau đợt triển khai

### 20.1. Bối cảnh giả định

Một nền tảng dùng pipeline CI để xây và triển khai dịch vụ. CI service account chỉ nên tạo deployment tại production sau approval và đọc một tập secret tối thiểu. Trong một đêm, cloud audit ghi nhận role binding đặc quyền, truy vấn secret và truy cập object storage bất thường. Metrics API và SLO người dùng vẫn xanh.

**Mọi dữ kiện dưới đây là giả định phục vụ học tập, không mô tả sự cố thực.**

| Thời điểm UTC | Tín hiệu | Đánh giá ban đầu và bước tiếp theo |
| --- | --- | --- |
| **01:00** | Pipeline CI chính thức hoàn tất, signed artifact khớp release | Baseline, lưu build/approval provenance |
| **01:08** | Audit ghi CI principal thực hiện login từ runtime chưa có trong inventory | Dấu hiệu bất thường; kiểm tra runner mới, proxy và auth context |
| **01:10** | Principal tạo credential có quyền lớn hơn chính sách chuẩn | Rủi ro cao, security on-call cần xem ngay |
| **01:12** | Cloud audit có thay IAM role và truy vấn metadata của nhóm secret nhạy cảm | Cần đối chiếu change approval và phạm vi hiệu lực |
| **01:14** | Storage audit ghi số lượng object được đọc tăng mạnh | Chưa khẳng định dữ liệu đã bị exfil; kiểm tra job backup/ETL |
| **01:16** | Detection rule tương quan phát alert tới security triage | Ghi detected_at, nguồn, links audit và độ chắc chắn |
| **01:18** | Security on-call ACK; owner CI xác nhận không có runner/change được phê duyệt tương ứng | Tăng mức ưu tiên; chuẩn bị containment |
| **01:21** | Incident Commander được kích hoạt theo policy, phân công security/CI/cloud/data | Điều phối nghi vấn, giữ hiện trường và trạng thái user service |
| **01:25** | Ghi nhận bằng chứng audit vào kho phân quyền; security lead duyệt bước giảm quyền | Hạn chế khả năng mở rộng, không xóa log |
| **01:32** | Quyền credential nghi vấn được thu hồi/quay vòng có kiểm soát, pipeline liên quan tạm dừng | Containment, theo dõi ảnh hưởng release/service |
| **01:45** | Kiểm tra cloud audit độc lập, artifact provenance và storage access trong phạm vi đã biết | Xác định đã xảy ra thao tác nào và hệ đo có đủ không |
| **02:15** | Không còn thao tác mới từ credential; dịch vụ hoạt động bình thường | Có dấu hiệu containment, chưa đủ kết luận mọi rủi ro hết |
| **Sau điều tra** | Phạm vi data exposure, actor attribution và tính toàn vẹn artifact được đánh giá bởi security/data owner | Cập nhật status theo chứng cứ và quy trình truyền thông |

### 20.2. Vì sao đây là nghi vấn bảo mật dù SLO xanh?

- CI service account có **quyền tác động hạ tầng và secret**; hành vi ngoài inventory có thể tạo hậu quả bảo mật mà không làm tăng 5xx.
- Chuỗi login mới → credential đặc quyền → thay IAM role → đọc secret/object có nhiều **sự kiện liên quan**, đáng xác minh.
- Việc số object đọc tăng **chưa chứng minh exfiltration**; có thể là backup hợp lệ hoặc một hành động truy cập không được phép. Phải đối chiếu source, data classification, approval và bằng chứng truy cập thành công.
- Chưa thể suy “toàn bộ artifact đã bị can thiệp” khi build digest vẫn hợp lệ; cần xác minh **đường deploy và trạng thái production**.
- Các thao tác containment có thể cắt pipeline; security và SRE phải phối hợp để giữ khả năng phát hành bản vá nếu cần.

### 20.3. Kết quả điều tra phải được ghi theo mức chắc chắn

Ví dụ báo cáo nội bộ có thể chia:

**Đã xác minh:** principal CI thực hiện các API cloud/audit ghi nhận ngoài change window; quyền đặc biệt đã được tạo; security đã thu hồi credential và audit vẫn hoạt động.

**Đang xác minh:** credential do actor không được phép sử dụng hay do runner ngoài inventory được tạo hợp lệ; object nào thật sự được đọc; có dữ liệu nhạy cảm đã rời ranh giới kiểm soát không; artifact có bị thay đổi hay không.

**Không có bằng chứng tại thời điểm hiện tại:** service SLI chưa suy giảm. Điều này **không phủ định** khả năng confidentiality/integrity bị ảnh hưởng.

### 20.4. Hành động cải tiến có thể rút ra

1. Quản lý inventory runner/workload identity và xác minh nơi credential được dùng.
2. Thu hẹp đặc quyền CI, đặt thời hạn credential và quy trình rotation an toàn.
3. Cảnh báo mọi IAM change đặc quyền ngoài approval, với tuyến security IR rõ.
4. Bổ sung ký/kiểm tra provenance artifact và kiểm thử khôi phục pipeline.
5. Bảo vệ audit logs tách biệt khỏi principal bị nghi, giám sát missing telemetry.
6. Phân loại dữ liệu object storage và chuẩn hóa access audit theo dataset.
7. Diễn tập tình huống CI key bị nghi lạm dụng **không làm gián đoạn khách hàng**, để đội không chờ SLO đỏ mới phản ứng.
8. Postmortem không đổ lỗi tập trung vào phạm vi quyền, chất lượng phát hiện và quyết định phối hợp, không suy kết luận cá nhân khi chưa có bằng chứng.

## 21. Case study ngược: cảnh báo bất thường nhưng là bảo trì hợp lệ

Một đợt thay đổi hệ SSO được phê duyệt gây tăng failed login cho account test và nhiều sự kiện token refresh. SIEM phát alert theo ngưỡng, nhưng:

- Có change ticket, người phê duyệt và maintenance window tương ứng.
- Actor và thiết bị nằm trong managed inventory.
- Không có quyền mới ngoài thay đổi đã xét.
- Không có truy cập dữ liệu nhạy cảm bất thường.
- SLI người dùng không suy giảm đáng kể; synthetic login cho tài khoản hợp lệ vẫn qua.
- Security owner xác nhận hành động hợp lệ và telemetry không thiếu.

Đây có thể là **benign activity gây dương tính giả**. Tuy nhiên, không nên tạo allowlist vô thời hạn cho toàn bộ môi trường chỉ để ngừng alert. Cải tiến đúng là thêm change context, điều chỉnh grouping/threshold và quy tắc expiry có owner; giữ tuyến cảnh báo cho hành vi **vượt phạm vi approval**.

Bài học là nhận diện tốt phải cân bằng giữa **xác minh ngữ cảnh** và **escalation nhanh**. Mục tiêu không phải coi mọi automation là mối đe dọa, cũng không phải đặt mọi automation vào danh sách được miễn kiểm tra.

## 22. Xác nhận phục hồi sau security incident

Một hệ thống đã đáp ứng lại và error rate về 0 **chưa bảo đảm an toàn**. Cần kiểm chứng theo loại rủi ro:

| Mặt phục hồi | Bằng chứng phù hợp |
| --- | --- |
| **Truy cập trái phép được ngăn** | Quyền/credential/session liên quan đã bị thu hẹp, thu hồi hoặc kiểm soát theo policy; audit xác nhận |
| **Phạm vi danh tính được rà soát** | Kiểm tra service accounts, token, role, runner và tài nguyên liên quan |
| **Toàn vẹn hệ thống** | Cấu hình/IaC, artifact, runtime, image và dữ liệu so với nguồn đáng tin |
| **Dữ liệu nhạy cảm** | Phạm vi có thể đã truy cập/đọc/xuất được đánh giá; privacy/legal tham gia khi phù hợp |
| **Sự kiện mới đã dừng** | Detection rules, audit độc lập và telemetry mới không còn hành vi bất thường trong khoảng phù hợp |
| **Hệ đo và cảnh báo khỏe** | Audit collector, expected log sources, EDR/IdP, routing/pager và retention hoạt động |
| **Chức năng người dùng** | SLI/SLO, synthetic và domain outcomes ổn định sau containment/rollback |
| **Hậu quả tồn** | Backlog, sai quyền, dữ liệu bị sửa, credential còn tồn và việc khách hàng cần làm có owner |
| **Quyết định kết thúc** | Security incident lead/IC xác nhận theo policy, timeline và bằng chứng được lưu giữ |

**“Không còn event xấu” chưa đủ** nếu hệ audit mất, rule bị silence hoặc đối tượng nghi vấn đã chuyển sang account khác. Phải kiểm chứng độ bao phủ của hệ phát hiện và dấu vết các tài nguyên/identity liên quan.

### 22.1. Ba mốc khác nhau

1. **Threat activity contained at:** khi hành vi nghi vấn không còn có thể tiếp diễn trong phạm vi đã xác minh.
2. **Service impact ended at:** khi tác động chức năng người dùng đã chấm dứt (nếu từng có).
3. **Investigation/recovery completed at:** khi việc rà soát phạm vi, integrity, dữ liệu, các bước khôi phục và trách nhiệm tiếp theo đã đạt điều kiện.

Ba mốc này có thể khác nhau nhiều. Security incident có thể được containment lúc 02:00 mà điều tra dữ liệu vẫn tiếp tục; không gộp chúng thành một timestamp `resolved`.

## 23. Bài thực hành: xác minh dấu hiệu thay đổi IAM và đọc dữ liệu

### 23.1. Dữ liệu giả định

Lúc 15:00 UTC, một nhóm vận hành production nhận các quan sát:

| ID | Nguồn | Quan sát | Thời điểm | Độ tin cậy/giới hạn |
| --- | --- | --- | --- | --- |
| **A** | IdP | Service account `batch-report` đăng nhập từ managed runner mới | 14:43 | Runner có thể vừa được cấp phép |
| **B** | Cloud audit | Principal này tạo role `data-admin-temp` | 14:45 | Audit ghi hành động thành công |
| **C** | Change system | Có ticket bảo trì report pipeline 14:30–16:00 | 14:30 | Ticket chỉ cho phép đổi timeout, không nói tới IAM |
| **D** | Storage audit | Số object nhạy cảm được đọc tăng 4 lần bình thường | 14:48 | Có job phân tích, chưa biết actor có được phép |
| **E** | Metrics/SLI | HTTP 5xx và latency của report API vẫn bình thường | 14:50 | Không đo confidentiality |
| **F** | Security logging | Collector của account này mất heartbeat từ 14:51 | 14:51 | Có khoảng mù; cần nguồn audit khác |
| **G** | Support | Khách hàng chưa phản ánh vấn đề | 15:00 | Không chứng minh không có rủi ro bảo mật |

**Yêu cầu:**

1. Phân loại các quan sát thành **sự kiện**, **dấu hiệu đáng ngờ** và **điều chưa biết**; tránh gán kết luận root cause.
2. Nêu ba lý do SLI dịch vụ xanh không đủ loại trừ security incident.
3. Chọn các bằng chứng cần kiểm tra tiếp để xác nhận runner, approval, quyền và truy cập dữ liệu.
4. Viết đề xuất severity/escalation theo rủi ro, ai cần tham gia và tại sao không cần chờ người dùng báo lỗi.
5. Liệt kê các việc cần **bảo toàn trước khi thay đổi cấu hình**, nếu không trì hoãn containment nguy hiểm.
6. Đề xuất biện pháp containment có điều kiện và hai rủi ro phụ khi thực hiện.
7. Định nghĩa tiêu chí khôi phục/đóng sự cố, bao gồm kiểm chứng logs sau khi collector hỏng.
8. Đề xuất ba action item hậu kiểm và một buổi diễn tập.

### 23.2. Gợi ý lời giải

**Câu 1:** A, B, D, F là các sự kiện được nguồn quan sát; B là thay đổi đặc quyền thành công, D là đọc dữ liệu tăng, F là mất telemetry, tạo nghi vấn đáng xác minh. C là ngữ cảnh hợp lệ có giới hạn, không tự cho phép IAM admin; E và G chỉ nói không thấy suy giảm khả dụng/phản ánh. Chưa biết runner có được cấp phép không, role có đúng purpose không, những object nào đã được đọc thành công và collector mất do lỗi hay bị can thiệp.

**Câu 2:** Confidentiality/integrity có thể bị ảnh hưởng với HTTP 200; hành vi IAM xảy ra ở control plane ngoài API SLI; mất security logs làm khoảng trống quan sát. Do đó cần audit IAM và data access, không chờ SLO đỏ.

**Câu 3:** Kiểm tra managed runner inventory và approval; CI job/build artifact; actor/session và IAM role diff; change ticket scope; resource classification và object access audit theo source độc lập; health collector và vùng/account khác. Cần quyền phù hợp, không phát tán dữ liệu khách hàng.

**Câu 4:** Cấp quyền dữ liệu nhạy cảm ngoài approval cùng dấu hiệu đọc object và mất audit là **nghi vấn rủi ro cao**, nên chuyển security on-call/IR theo policy, có cloud/data owner và Incident Commander nếu cần. Không tự gán SEV1 từ số lượng alert; đánh giá impact và khả năng tiếp diễn.

**Câu 5:** Ghi nguồn thời gian/audit IDs, cloud events, IAM changes, ticket, CI workflow, identity usage và snapshot/config metadata theo playbook; bảo đảm hash/audit nơi lưu khi phù hợp. Nếu hành vi nguy hiểm còn xảy ra, security lead có thể containment trước khi thu đầy đủ, nhưng phải ghi quyết định và phần evidence có thể bị ảnh hưởng.

**Câu 6:** Có thể tạm hạn chế role/thu hồi credential, chặn đường đọc dữ liệu theo scope, tạm dừng pipeline liên quan khi được phê duyệt. Rủi ro phụ: cắt báo cáo production/backup và làm mất volatile evidence hoặc gây thiếu dữ liệu; cần giảm thiểu, owner và kế hoạch rollback.

**Câu 7:** Xác minh không còn quyền/sử dụng ngoài phạm vi, rà soát object access, xác nhận integrity, audit collector hoạt động và phần khoảng mù được đánh giá bằng nguồn khác, kết quả dịch vụ vẫn đạt; privacy/legal đánh giá nếu liên quan dữ liệu. Chỉ đóng theo policy security, không vì HTTP 200.

**Câu 8:** Cải tiến rule “privilege change ngoài approval”, bảo vệ log audit độc lập với account sản xuất, tạo inventory runner/credential; diễn tập sự cố không gây outage nhưng có nghi vấn lạm dụng CI và mất telemetry. Mỗi action item có owner, hạn và tiêu chí nghiệm thu.

### 23.3. Câu hỏi mở rộng

Nếu có bằng chứng credential bị lộ nhưng chưa có log sử dụng ngoài phép, có nên đánh dấu `not incident` ngay?

**Gợi ý:** Không. Cần phân loại theo policy, mức quyền/phơi nhiễm, thời gian lộ, khả năng log thiếu, và tác động tiềm ẩn. Security lead có thể yêu cầu quay vòng/thu hồi nhanh dù chưa thấy sử dụng trái phép; đồng thời bảo toàn bằng chứng và kiểm tra hậu quả. “Không quan sát được” không đồng nghĩa “không xảy ra”.

## 24. Runbook: phát hiện nghi vấn sự cố bảo mật

```text
TRIGGER
- Identity/SSO: đăng nhập, MFA, session hoặc credential bất thường
- IAM/cloud/K8s: thay đổi quyền, logging, Secret, trust policy ngoài approval
- App/data: sai quyền, đọc chéo tenant, integrity hoặc data export bất thường
- CI/CD: runner/role/artifact/workflow không khớp provenance
- Endpoint/network: runtime detection, egress, audit mất hoặc IOC có ngữ cảnh

INTAKE & CLASSIFY
1. Ghi source ID, timestamp nguồn/receiver, actor/resource class, outcome.
2. Giữ quan sát riêng với giả thuyết; nêu risk CIA và mức chắc chắn.
3. Xác định data classification, principal, environment, region, owner.
4. Kiểm tra log freshness/coverage, clock skew, sampling, mất telemetry.
5. Không đưa PII/secret/payload nhạy cảm vào chat/ticket rộng.

CORROBORATE
6. Đối chiếu managed inventory, change approval, break-glass records.
7. Đối chiếu IdP, cloud audit, app authorization, data audit, CI provenance.
8. Xem chuỗi hành vi cùng principal/resource, cutoff và time range.
9. Ghi unknown và phép kiểm chứng, không tự suy actor/root cause.

ESCALATE
10. Gọi security on-call/IR theo policy khi nguy cơ cao hoặc đã xác minh.
11. IC phân owner security, service, IAM/cloud, data, comms/privacy khi cần.
12. Ghi severity, căn cứ và quyết định containment có thẩm quyền.

PRESERVE & CONTAIN
13. Bảo toàn nguồn chứng cứ và audit trail theo playbook.
14. Đánh giá rủi ro rotate/revoke credential, isolation, rollout pause.
15. Thực hiện biện pháp có scope/owner và ghi timestamp, side effects.
16. Dùng nguồn độc lập khi audit hoặc telemetry chính suy giảm.

RECOVER & CLOSE
17. Kiểm tra quyền, credential, artifact, dữ liệu và hệ audit toàn diện.
18. Xác nhận security containment và service SLI đều đạt.
19. Xử lý hậu quả tồn, thông báo theo quyết định security/privacy/legal.
20. Ghi timeline, phạm vi, điều chưa biết và điều kiện kết thúc.

LEARN
21. Postmortem không đổ lỗi, review gaps phát hiện và quyền truy cập.
22. Action item có owner: telemetry, least privilege, test, runbook, drill.
```

## 25. Checklist sẵn sàng vận hành

- [ ] Có định nghĩa phân biệt event, anomaly, IOC/IOA, incident suspected/confirmed và vulnerability.
- [ ] Service owner biết security on-call/IR ở đâu và ngưỡng escalation đặc thù.
- [ ] Identity, IAM, cloud, Kubernetes, CI/CD, DB, storage, endpoint có nguồn audit đúng mục đích.
- [ ] Logging bảo vệ secrets/PII, có thời gian UTC/offset và đường dẫn chứng cứ phân quyền.
- [ ] Có health/inventory cho các nguồn audit; no-data không tự trở thành “không có tấn công”.
- [ ] Có các rule về thay đổi quyền cao, hoạt động từ runtime không thuộc inventory, secret access và logging disabled.
- [ ] Đã kiểm thử false positives từ maintenance, rotation, VPN, CI runner mới và automated backup.
- [ ] Hành trình quan trọng có kiểm tra authorization/correctness, không chỉ HTTP 5xx/latency.
- [ ] Có đường phát hiện dựa trên hành vi và tương quan, không chỉ IOC hoặc một ngưỡng login fail.
- [ ] Có phương pháp bảo toàn evidence, nguồn đồng hồ và quản lý chuỗi chứng cứ theo policy.
- [ ] Containment yêu cầu owner/thẩm quyền rõ, có đánh giá tác động dịch vụ và volatile evidence.
- [ ] Có phân vai IC, security incident lead, service owner, cloud/identity, data/privacy/legal khi phù hợp.
- [ ] Mẫu thông điệp tách observed, suspected, confirmed, unknown; không tiết lộ thông tin nhạy cảm.
- [ ] Không gán severity dựa duy nhất vào số alert; xem xét confidentiality, integrity, availability, dữ liệu và quyền.
- [ ] Có tiêu chí khôi phục bảo mật và reliability riêng; không đóng chỉ vì alert đã hết.
- [ ] Có cơ chế kiểm tra lại credential/session, quyền, artifact, dữ liệu và hậu quả tồn.
- [ ] Sau incident, postmortem không đổ lỗi tạo action item có owner/điều kiện nghiệm thu.
- [ ] Đã diễn tập ít nhất một tình huống SLO xanh nhưng quyền bị lạm dụng và một tình huống audit mất trong lúc có nghi vấn.

## 26. Ghi nhớ

**Sự cố bảo mật không nhất thiết làm dịch vụ chậm hoặc trả lỗi.** Trong vận hành, cần nhận diện những bất thường ở danh tính, quyền, hành vi truy cập, thay đổi cấu hình, software supply chain và tính toàn vẹn dữ liệu — cùng với dấu hiệu mất audit/telemetry. Một tín hiệu bất thường mới là **đầu mối điều tra**, không phải kết luận xâm nhập; hãy đối chiếu ngữ cảnh, quyền, thời gian, nguồn độc lập và tác động tiềm ẩn. Khi rủi ro nghiêm trọng, chuyển security IR theo policy ngay cả lúc SLO xanh, bảo toàn chứng cứ và phối hợp Incident Command để chọn containment an toàn. Khôi phục chỉ hoàn tất khi **khả năng truy cập đã được kiểm soát, dữ liệu và artifact được xác minh, hệ giám sát đáng tin và hậu quả tồn có trách nhiệm xử lý**. Postmortem không đổ lỗi và diễn tập giúp cải thiện cả tốc độ phát hiện lẫn chất lượng quyết định khi còn thiếu thông tin.
