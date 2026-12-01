# Kiểm soát quyền truy cập và thời hạn lưu hồ sơ sự cố

Một sự cố thanh toán nghiêm trọng có thể kéo theo hàng loạt hiện vật: war room chat, tài liệu incident đang cập nhật, timeline, decision log, dashboard, trích xuất log/trace, ảnh chụp, danh sách ticket của khách hàng, thông báo trạng thái và postmortem. Trong lúc xử lý, càng nhiều người cùng xem thông tin thì đội càng phối hợp nhanh. Nhưng nếu cấp quyền quá rộng hoặc để link tồn tại quá lâu, những hiện vật ban đầu phục vụ khôi phục dịch vụ có thể trở thành nguồn rò rỉ dữ liệu, lộ cấu trúc hạ tầng hoặc bí mật kinh doanh. Ngược lại, nếu quyền quá hẹp, người nhận ca không thể mở bằng chứng; nếu xóa hồ sơ quá sớm, đội hậu kiểm không còn dữ liệu để đánh giá quyết định và cải tiến vận hành.

Bài thuộc chương **Thông tin và bằng chứng** trong mô-đun **DEVOPS_INCIDENT_MANAGEMENT**. Mô-đun xây dựng năng lực quản lý sự cố dịch vụ từ phát hiện, phân cấp ảnh hưởng và tổ chức Incident Command đến điều tra, giảm thiểu, xác nhận khôi phục; kết hợp truyền thông khẩn cấp, postmortem không đổ lỗi, cải tiến runbook và diễn tập ứng phó. Với mục tiêu ấy, quản trị quyền truy cập và thời hạn lưu hồ sơ không chỉ là việc của Security/Compliance ở cuối sự cố: đây là một **năng lực điều phối trong suốt vòng đời incident**.

> **Nguyên tắc:** Mỗi hồ sơ phải có **mục đích, chủ sở hữu, phân loại, người được phép truy cập, nơi lưu chuẩn, mốc bắt đầu tính retention và quy tắc xử lý khi hết hạn**. Cấp quyền vừa đủ và nhanh cho người đang ứng phó; giảm/thu hồi quyền khi nhiệm vụ kết thúc; bảo toàn chứng cứ khi có yêu cầu hợp lệ; không tự đặt một thời hạn cố định cho mọi loại dữ liệu.

## 1. Mục tiêu học tập

Sau khi học, bạn có thể:

1. Nhận diện từng loại hồ sơ sự cố và mức nhạy cảm của nó, từ status update cho khách hàng đến raw log, trace, credential và dữ liệu cá nhân.
2. Thiết kế ma trận truy cập theo vai trò, mục đích, môi trường và giai đoạn, áp dụng **least privilege** cùng nguyên tắc *need-to-know*.
3. Tổ chức quyền truy cập nhanh cho Incident Commander, On-call SRE, Technical Lead, Scribe, Communications Lead và nhóm hỗ trợ mà không mở rộng vô hạn.
4. Dùng **RBAC/ABAC**, SSO/MFA, nhóm quyền, cấp quyền có thời hạn (*just-in-time*) và cơ chế truy cập khẩn cấp (*break-glass*) theo chính sách.
5. Chọn vị trí lưu, bảo vệ đường dẫn/chia sẻ tệp, quản lý bot, tài khoản dịch vụ, khách/đối tác và kiểm tra audit trail.
6. Tách thời hạn lưu của **incident document**, log/trace, ảnh chụp, chat, ticket, postmortem, bản export và bản sao dự phòng.
7. Xác định **retention trigger**, điểm hết hạn, yêu cầu bảo toàn đặc biệt (*hold*), quy trình archive/xóa, trách nhiệm phê duyệt và xác minh.
8. Bàn giao một gói hồ sơ vẫn tra cứu được sau khôi phục, đủ phục vụ hậu kiểm không đổ lỗi nhưng không giữ dữ liệu nhạy cảm lâu hơn cần thiết.
9. Diễn tập tình huống cấp quyền, thu hồi, bảo toàn và xử lý chia sẻ sai trong thời gian incident.

## 2. Hồ sơ sự cố gồm những loại dữ liệu nào?

**Hồ sơ sự cố** không phải một file Markdown duy nhất. Nó là tập các hiện vật có liên kết với một Incident ID, được tạo bởi nhiều hệ thống và con người. Mỗi hiện vật có **định dạng, chủ thể dữ liệu, quyền đọc, retention, khả năng export và mức độ bảo mật** khác nhau.

| Hiện vật | Mục đích | Độ nhạy cảm có thể có | Quy tắc lưu trữ/nhận quyền cần xem |
| --- | --- | --- | --- |
| **Incident document sống** | Một nơi theo dõi tác động, vai trò, timeline, quyết định, trạng thái | Dữ liệu nội bộ, endpoint, owner, liên kết điều tra | ACL theo đội ứng phó; bản tóm tắt an toàn cho nhóm rộng |
| **War room chat/call** | Phối hợp thời gian thực và chuyển giao nhiệm vụ | Chat có link, tên người, thông báo bot, bản ghi/âm thanh | Membership, recording, transcript, bot và retention riêng |
| **Decision/action log** | Lý do lựa chọn, ai chốt, ai thực hiện, kết quả | Chi tiết kỹ thuật và rủi ro vận hành | Giữ tính toàn vẹn và bối cảnh tại thời điểm quyết định |
| **Dashboard/metric query** | Đo SLI, scope, before/after | Labels có thể chứa customer ID, link có token | Kiểm soát datasource và sharing ACL; query/absolute time range |
| **Raw application/edge logs** | Truy tìm lỗi, request, dependency | PII, cookie, auth header, IP, account ID | Hạn chế quyền mạnh, retention nóng/tầng lưu phù hợp |
| **Distributed traces** | Liên kết span và cơ chế request lỗi | Baggage, request headers/body, user attributes | Link truy vấn và export phân quyền; sampling, TTL |
| **Snapshot/diagnostic** | Bảo toàn trạng thái có thể biến mất khi restart | Heap/core dump, stack, environment, payload | Quyền chuyên trách, lưu có kiểm soát, không đính kèm đại trà |
| **Deployment/config/IaC evidence** | Truy vết commit, artifact, flag và thay đổi hạ tầng | Secrets, topology, cấu hình security | Link version/audit; không lưu secret raw trong incident doc |
| **Ticket/support data** | Xác minh triệu chứng từ người dùng và nghiệp vụ | Danh tính, nội dung yêu cầu, chi tiết giao dịch | Quyền theo hồ sơ khách hàng, không copy PII sang war room |
| **Customer/public update** | Cung cấp thông tin ảnh hưởng và tiến độ | Thường ít nhạy cảm hơn nếu đã duyệt | Kênh phát hành, lịch sử đính chính, công khai theo phê duyệt |
| **Postmortem và action items** | Học hỏi, cải tiến SLO/runbook/guardrail | Đánh giá kiểm soát, chi tiết lỗi có thể bị khai thác | Bản internal đã làm sạch, raw evidence ở kho hạn chế |
| **Security/privacy investigation** | Điều tra hành vi truy cập, rò rỉ hoặc yêu cầu đặc biệt | Dữ liệu cực nhạy cảm, audit/custody | Kênh và chủ sở hữu chuyên trách, hold nếu hợp lệ |
| **Bản sao dự phòng/index/export** | Khôi phục hoặc tìm kiếm | Có thể giữ nguyên dữ liệu gốc và quyền khác | Retention, access, deletion semantics riêng, cần kiểm tra |

**Mức độ nhạy cảm phụ thuộc nội dung và cách chia sẻ**, không chỉ tên hiện vật. Một screenshot tưởng như chỉ có biểu đồ nhưng chứa customer ID trong tooltip có thể cần quyền như bản raw. Một postmortem công khai an toàn hơn khi tách đường dẫn tới kho hạn chế, nhưng tên service hoặc topology vẫn có thể nhạy cảm tùy tổ chức.

### 2.1. Khái niệm “source of record” và “bản dẫn chiếu”

Một Incident ID nên có **tài liệu chuẩn** ghi chủ sở hữu, tình trạng, timeline, decision/action và evidence IDs. Nhưng tài liệu này không nhất thiết giữ raw dữ liệu.

- **Source of record:** log tại log backend, trace ở tracing system, deployment history tại CD, ticket tại helpdesk, phiên bản postmortem tại kho được quản lý.
- **Bản dẫn chiếu:** E01/E02 với link, query, time range UTC, owner, giới hạn và mức phân loại. Người có quyền thích hợp sẽ mở nguồn gốc.
- **Snapshot/export có kiểm soát:** dùng khi nguồn ngắn retention hoặc có yêu cầu hậu kiểm; phải có quyết định về nhu cầu, nội dung, ACL và thời hạn lưu riêng.
- **Bản tóm tắt đã làm sạch:** đủ để IC, support hoặc lãnh đạo nắm tình trạng, không bắt họ phải xem raw payload.

**Đường dẫn không phải là quyền truy cập.** Người không có ACL vẫn không nên mở raw evidence chỉ vì được gửi URL; người có quyền vẫn có thể nhìn thấy PII qua link đó. Dùng mã tham chiếu cùng chính sách quyền thực tế.

## 3. Phân loại hồ sơ trước khi thiết kế quyền

Một mô hình phân loại cần phản ánh chính sách tổ chức; dưới đây là **ví dụ minh họa**, không phải tên cấp độ bảo mật bắt buộc.

| Nhóm minh họa | Dữ liệu điển hình | Cách xử lý |
| --- | --- | --- |
| **PUBLIC_APPROVED** | Trạng thái sự cố đã được duyệt công khai, hướng dẫn người dùng | Xuất bản bởi vai trò có thẩm quyền; giữ lịch sử cập nhật đã phát |
| **INTERNAL_OPERATIONAL** | Incident timeline đã giảm nhạy cảm, phạm vi ảnh hưởng, status kỹ thuật tổng hợp | Truy cập cho nhóm vận hành/các bên nội bộ có nhu cầu |
| **RESTRICTED_EVIDENCE** | Raw logs/traces, chi tiết kiến trúc, thông tin khách hàng, request IDs có thể tra PII | Chỉ nhóm điều tra được phép, kiểm tra ACL và export |
| **HIGHLY_RESTRICTED** | Secrets, core/heap dump, hồ sơ bảo mật/pháp lý/riêng tư đặc biệt | Hệ lưu và quy trình chuyên trách; không phát tán trong war room |

Một file có thể **đổi mức phân loại** khi nội dung đổi. Tài liệu sống ban đầu có thể chỉ chứa status nhưng sau đó ai đó đính raw log có PII: quyền của cả tài liệu đã trở nên không phù hợp. Ngược lại, sau khi làm sạch và chuyển raw evidence ra kho hạn chế, một bản tóm tắt có thể được chia sẻ rộng hơn, **nếu đã rà soát toàn bộ các phần liên kết và lịch sử**.

### 3.1. Kiểm kê những loại dữ liệu thường bị quên

- Credential trong URL có chữ ký, connection string, log deploy, container environment hoặc attachment.
- Email, số điện thoại, IP, account ID, device ID, địa chỉ hoặc dữ liệu thanh toán trong log/trace.
- Customer names trong dashboard legend, screenshots, notification preview hoặc war room transcript.
- Secrets trong file đính kèm nhưng không hiện ở bản xem trước.
- Tên người báo sự cố và những nhận xét nội bộ nhạy cảm.
- Danh sách đối tác, cấu hình firewall, topology, cloud account, security policy.
- Bản sao dữ liệu của incident trong ticket bot, wiki export, email forward, search index và clipboard của công cụ tự động.

Không chỉ dựa vào quét regex để phân loại. Dữ liệu có thể nhạy cảm qua **khả năng liên kết** (mã khách hàng + thời điểm + khu vực) dù không chứa tên trực tiếp. Tổ chức cần có người chịu trách nhiệm kiểm tra phân loại cho những bộ dữ liệu không rõ.

## 4. Ba mục tiêu cùng lúc: bảo mật, tính toàn vẹn và tính sẵn sàng

Không nên biến quản trị hồ sơ thành “khóa hết mọi thứ”. Khi dịch vụ đang lỗi, người có nhiệm vụ phải xem được bằng chứng cần thiết; đồng thời dữ liệu nhạy cảm không thể phát tán ngoài phạm vi; và nội dung quyết định phải còn đủ dấu vết để hậu kiểm.

| Mục tiêu | Nếu thiếu | Cơ chế ví dụ |
| --- | --- | --- |
| **Confidentiality — bí mật** | Raw log/PII/secret tới người không có nhu cầu | RBAC/ABAC, least privilege, hạn chế link, redaction, encryption |
| **Integrity — toàn vẹn** | Timeline/decision log bị sửa âm thầm, không truy lại nguồn | Version history, audit trail, source refs, quyền chỉnh sửa hạn chế |
| **Availability — khả dụng** | Người trực và ca tiếp theo không mở được runbook/chứng cứ khi cần | Nhóm quyền on-call chuẩn bị sẵn, break-glass có kiểm soát, phương án dự phòng |
| **Accountability — truy vết trách nhiệm** | Không biết ai cấp quyền, ai export, ai xóa, quyết định vì sao | Owner, approval, audit events, reason, timestamps, review |

Ví dụ, raw logs chỉ lưu trong một tài khoản cá nhân “an toàn” có thể bí mật với người khác, nhưng **không bảo đảm khả dụng khi người đó rời ca hoặc mất quyền**. Ngược lại, một folder “anyone with link” mở nhanh nhưng tạo rủi ro tiếp xúc không thể định lượng. Thiết kế cần thỏa cả bốn mục tiêu theo mức độ rủi ro.

## 5. Mô hình quyền truy cập: least privilege, RBAC và ABAC

### 5.1. Least privilege và need-to-know

**Least privilege** nghĩa cấp đúng mức quyền cần cho nhiệm vụ (đọc, chú thích, chỉnh sửa, phê duyệt, xuất, chia sẻ, xóa), trong thời gian và phạm vi cần thiết. **Need-to-know** nghĩa không phải ai tham gia incident cũng cần xem raw evidence.

Một tài liệu incident có thể cho Scribe quyền sửa timeline, IC quyền chốt quyết định, On-call SRE quyền đọc/chèn bằng chứng, Communications Lead đọc bản đã làm sạch; Support chỉ cần thống kê ảnh hưởng và lịch cập nhật. Người hỗ trợ không nên tự động có quyền export toàn bộ raw logs hoặc thay retention.

### 5.2. RBAC và ABAC khác nhau thế nào?

- **RBAC (Role-Based Access Control):** quyền được gắn theo vai trò như `INCIDENT_COMMANDER`, `SCRIBE`, `SRE_ONCALL`, `SECURITY_REVIEWER`. Dễ hiểu và dùng với nhóm danh tính.
- **ABAC (Attribute-Based Access Control):** quyết định dựa vào thuộc tính người dùng, tài nguyên và ngữ cảnh: team, environment, Incident ID, classification, region, trạng thái incident, giờ cấp quyền hoặc phiên xác thực.
- Có thể kết hợp: RBAC xác định năng lực mặc định; ABAC giới hạn vào incident và hiện vật cụ thể; JIT thêm quyền có thời hạn khi cần.

**Ví dụ chính sách logic (minh họa, không phải ngôn ngữ cấu hình của một IAM sản phẩm):**

~~~text
Cho phép READ incident summary nếu:
  principal có vai trò INCIDENT_RESPONDER
  VÀ thuộc nhóm đã được assign cho Incident ID
  VÀ phiên đăng nhập đáp ứng chính sách xác thực.

Cho phép READ restricted raw evidence nếu:
  principal có vai trò APPROVED_INVESTIGATOR
  VÀ evidence thuộc Incident ID được assign
  VÀ access grant còn hiệu lực
  VÀ thuộc tính dữ liệu/địa bàn/hợp đồng cho phép.

Cho phép MODIFY retention policy:
  chỉ data owner/records owner trong quy trình phê duyệt chuyên trách.
~~~

Một vai trò không nên dùng **quyền hệ thống toàn cục** chỉ vì sự cố có severity cao. Nếu cần đặc quyền trong tình huống khẩn cấp, dùng cơ chế có kiểm soát thay vì mở mặc định mọi log/cluster cho toàn bộ war room.

### 5.3. Ma trận quyền theo vai trò

Ma trận sau là **mẫu thiết kế**, cần điều chỉnh theo tổ chức. Các trạng thái: `R` = đọc, `E` = cập nhật phần được giao, `A` = phê duyệt/phát hành theo quyền, `—` = không cấp mặc định.

| Vai trò | Incident doc nội bộ | Raw log/trace hạn chế | Decision/action log | Customer update | Quản trị retention/hold |
| --- | --- | --- | --- | --- | --- |
| **Incident Commander** | R/E trạng thái, phân công | R khi có mục đích và quyền phù hợp | A quyết định, R toàn bộ | A theo quy trình | Đề xuất/ủy quyền theo quy trình, không tự quyết mọi chính sách |
| **Scribe** | E timeline/evidence refs | R có điều kiện, không mặc định raw | E ghi nhận, không tự phê duyệt quyết định | R bản duyệt | Không cấp |
| **On-call SRE** | R/E quan sát kỹ thuật | R điều tra đúng scope | E bằng chứng/action được giao | R trạng thái | Không cấp |
| **Technical Lead/SME** | R/E nhận định có nguồn | R theo phạm vi cần điều tra | E đề xuất, R quyết định | R bản tổng hợp | Không cấp |
| **Communications Lead** | R bản phù hợp | — | R phần đã duyệt | E/A theo quy trình | Không cấp |
| **Support/Business** | R bản tóm tắt thích hợp | — | R tóm tắt hành động | R/đóng góp theo trách nhiệm | Không cấp |
| **Security/Privacy Investigator** | R theo mục đích | R trong phạm vi được phê duyệt | R bằng chứng liên quan | Tham vấn khi có rò rỉ | Quản lý các hold/retention thuộc quyền được giao |
| **Records/Data Owner** | R khi cần | Có điều kiện | R nguồn liên quan | — | A chính sách/lưu giữ theo quy trình |
| **Đối tác/khách mời** | Bản trích riêng đúng đối tượng | — trừ khi có thỏa thuận/phê duyệt riêng | — hoặc phần được chia sẻ có kiểm soát | Thông tin đã duyệt | Không cấp |

Cột “được đọc” **không đồng nghĩa luôn cấp tự động**. Với raw evidence có PII hoặc dữ liệu khách hàng, cần xem hợp đồng, phạm vi dịch vụ, phân loại và quyền thực tế của từng người. Những giá trị `A` trong bảng là năng lực theo workflow, không thay thế quy trình phê duyệt trong hệ thống.

### 5.4. Các thao tác có rủi ro khác đọc nội dung

Nhiều ứng dụng tách quyền thành: xem, bình luận, chỉnh sửa, tạo phiên bản, export/download, tạo link chia sẻ, chia sẻ tiếp, thêm bot, quản trị ACL và xóa. Không nên coi `Editor` là quyền an toàn cho mọi người vì editor có thể:

- Dán raw log/PII vào trang chung.
- Mời người ngoài, tạo public link hoặc xuất toàn bộ tài liệu.
- Xóa/đổi decision log và dấu vết phê duyệt.
- Thay cấu hình retention hoặc quyền khác nếu ứng dụng gộp quyền.

Khi nền tảng không tách được quyền thật sự, cần bù bằng quy trình owner, review, audit, folder riêng hoặc công cụ khác; **không tuyên bố hệ thống có kiểm soát mà nó không hỗ trợ**.

## 6. Quản lý danh tính, nhóm và quyền khẩn cấp

### 6.1. SSO/MFA, nhóm quyền và tài khoản cá nhân

Một mô hình vận hành thực dụng:

1. Dùng danh tính cá nhân/SSO với MFA theo chính sách thay vì chia sẻ một tài khoản “incident-admin”.
2. Tạo nhóm chuẩn cho đội on-call, IC và Scribe; cấp quyền theo **assignment hiện tại** vào incident.
3. Phân biệt quyền đối với folder/tài liệu chuẩn với raw evidence ở backend khác.
4. Ghi owner và người dự phòng để tránh tài liệu bị khóa trong tài khoản cá nhân.
5. Thực hiện offboarding/kết thúc ca làm việc: thu hồi quyền tạm, không để người đã rời nhóm tiếp tục có truy cập nhạy cảm.
6. Kiểm soát tài khoản automation/bot theo nguyên tắc quyền nhỏ và credential riêng.

Không thể dựa vào việc “ai tham gia kênh chat thì người đó cũng có quyền vào mọi raw log”; membership của chat và của log backend là **hai hệ thống quyền khác nhau**.

### 6.2. Just-in-time access

**JIT access** có thể cho phép một SME nhận quyền đọc log cần thiết trong một khoảng thời gian, ghi ticket/Incident ID và lý do, rồi tự hết hạn. Cơ chế nên có:

- Requester, justification, tài nguyên/scope, mức quyền và thời gian hết hạn.
- Phê duyệt theo policy hoặc hình thức pre-approved cho một số tình huống.
- Kiểm tra MFA/session assurance theo mức dữ liệu.
- Logging ai cấp, ai sử dụng, đã export gì nếu công cụ cung cấp.
- Thu hồi thủ công trước hạn khi không còn nhu cầu.
- Kênh escalation nếu tự cấp quyền lỗi, để không cản trở phục hồi dịch vụ.

**Thời hạn JIT không phải retention của hồ sơ.** Hết quyền đọc sau một giờ không đồng nghĩa log phải được xóa sau một giờ. Ngược lại, một tệp có retention dài không có nghĩa người tạo luôn được xem nó mãi.

### 6.3. Break-glass: quyền khẩn cấp không phải cửa sau cố định

Khi IAM/SSO bị lỗi hoặc một hệ thống cần can thiệp khẩn, tổ chức có thể duy trì **break-glass access** đã được thiết kế từ trước. Cơ chế cần thỏa:

- Chỉ dùng khi điều kiện kích hoạt cụ thể được đáp ứng.
- Xác thực/giữ an toàn credential và giới hạn quyền ở mức khả thi.
- Ghi incident ID, lý do, ai kích hoạt, thời điểm, tài nguyên đã truy cập.
- Có cảnh báo/giám sát độc lập và review sau sử dụng.
- Thu hồi hoặc xoay credential/quyền phù hợp sau khi khôi phục luồng thông thường.
- Không dùng break-glass để né phân quyền cho một nhu cầu không khẩn cấp.

Nếu không có cơ chế được phê duyệt, **không tự tạo account dùng chung** trong lúc incident. IC phải cân nhắc phương án thu thập khác hoặc escalation đúng vai trò.

### 6.4. Khi thêm người ngoài hoặc nhóm mới vào war room

Đối tác thanh toán có thể cần xem trace về dependency của họ, nhưng không cần danh sách khách hàng hoặc topology nội bộ. Thay vì thêm đối tác vào toàn bộ incident document, có thể:

- Tạo **bản tóm tắt/đoạn trace đã làm sạch** phù hợp thỏa thuận bảo mật.
- Chia sẻ qua kênh có quyền, kiểm tra danh tính và thời hạn.
- Ghi rõ người gửi, đối tượng nhận, purpose và link phát hành.
- Đặt owner theo dõi, thu hồi quyền sau khi giải quyết.
- Xem xét hợp đồng, nơi lưu và điều kiện chuyển dữ liệu khi có nội dung khách hàng.

Thời điểm đối tác rời nhiệm vụ cần thu hồi quyền riêng; đóng kênh chat không tự hủy link đã được cấp.

## 7. Kiểm soát kênh, liên kết và bản sao hồ sơ

### 7.1. Những bề mặt chia sẻ thường bị bỏ sót

Một incident có thể đi qua ticket, chat, video call, Git issue, dashboard permalink, object store, email, wiki và hệ thống postmortem. Mỗi nơi có cách thừa kế quyền và retention khác nhau.

| Bề mặt | Rủi ro | Kiểm tra cần có |
| --- | --- | --- |
| **Chat channel** | Người được thêm tự thấy toàn lịch sử, bot copy message, thread/preview được forward | Danh sách thành viên, khách/đối tác, bot, export, recording và retention |
| **Incident document** | Link “anyone with link”, quyền kế thừa từ folder, comment/changelog lộ raw data | ACL, người sửa/chia sẻ, version history, bản đính kèm |
| **Dashboard/log link** | URL chứa token, truy cập được vượt scope hoặc có khoảng thời gian động | Quyền datasource, query variables, absolute time range, signed-link expiry |
| **Object storage** | File export để public, ACL mặc định rộng, không có owner | Bucket/object permissions, encryption, audit, lifecycle |
| **Ticket/helpdesk** | Sync tới nhà cung cấp hoặc khách hàng, field riêng bị đưa ra portal | Visibility per field, external participants, attachment ACL |
| **Video call/recording** | Screen-share hiển thị secrets, transcript lưu lâu và được AI/bot xử lý | Recording consent/policy, quyền và retention của transcript |
| **Email/notification** | Auto-forward và lưu bản sao khó thu hồi | Recipient list, nội dung/attachment đã làm sạch |
| **Search/index/backup** | Dữ liệu cũ vẫn hiện sau khi xóa bản chính | Policy indexing, backup retention và quá trình expiration |

Một URL chỉ chứa chuỗi chữ khó đoán **không phải cơ chế phân quyền**. Nếu đường dẫn tự mang credential, xử lý nó như secret; nếu chỉ là locator, người xem vẫn phải có ACL đúng.

### 7.2. Phân biệt quyền ở nguồn với quyền trên snapshot

Một kỹ sư có quyền xem log backend có thể export CSV. Tệp CSV **không tự kế thừa** quyền của log backend. Sau export, nó có thể nằm ở thư mục chia sẻ rộng, máy cá nhân hoặc tệp đính kèm ticket có người nhận khác. Vì vậy, mỗi **bản sao** cần chủ sở hữu, phân loại, ACL và thời hạn xử lý riêng.

Mẫu kiểm tra trước export:

- Mục đích và người nhận có thực sự cần bản sao hay có thể dùng link nguồn?
- Nội dung có credential/PII? Có thể lọc trường hoặc aggregate không?
- Nơi lưu được phê duyệt và có quyền hạn tương đương mức dữ liệu không?
- Có metadata/query/time window giúp tái kiểm chứng không?
- Ai quản lý quyền, retention và xóa bản export?
- Bản sao có được đưa vào postmortem/ticket hoặc sao lưu tiếp không?

Không xuất raw evidence chỉ vì “log backend sắp hết TTL” nếu không có căn cứ giữ và nơi lưu hợp lệ. Nếu cần bảo toàn để hậu kiểm, sử dụng quy trình records/security/data owner.

### 7.3. Bảo vệ tính toàn vẹn của decision log

Decision log cần cho hậu kiểm biết **IC đã biết gì và quyết định gì tại thời điểm đó**. Một số biện pháp:

1. Hạn chế ai được ghi quyết định hoặc thay trạng thái đã phê duyệt.
2. Gắn ID ổn định, decided_at UTC, quyết định, căn cứ, người chốt, action owner.
3. Dùng revision history/audit nếu công cụ hỗ trợ; không sửa âm thầm bản ghi cũ.
4. Khi có đính chính, thêm correction với thời gian và liên kết tới bản trước.
5. Không phát tán nguyên văn thông tin nhạy cảm trong rationale; dùng evidence ref hạn chế.
6. Backup/khả năng khôi phục phù hợp với mức độ quan trọng.

**Integrity không có nghĩa bất cứ ai cũng được giữ bản raw mãi mãi.** Một hồ sơ có thể có audit history mà vẫn tuân thủ retention và quyền truy cập cần thiết.

## 8. Retention: lưu bao lâu, tính từ mốc nào và vì sao?

**Retention** là chính sách quy định hồ sơ cần được giữ bao lâu, trong điều kiện nào, từ sự kiện bắt đầu tính nào, ở tầng lưu nào và phải làm gì khi hết hạn. Không thể chọn một con số cho toàn bộ “incident data”, vì mỗi loại có mục đích và ràng buộc riêng.

### 8.1. Những câu hỏi bắt buộc khi đặt retention

| Câu hỏi | Ý nghĩa |
| --- | --- |
| **What** — hồ sơ nào? | Incident summary, raw log, trace, support ticket, dump, recording, postmortem, backup |
| **Why** — mục đích giữ? | Điều tra đang mở, xác nhận khôi phục, postmortem, audit, bảo mật, hợp đồng |
| **Who** — ai quyết định? | Records/Data Owner, Security/Privacy, Legal hoặc người có thẩm quyền |
| **Start/trigger** — tính từ khi nào? | Creation, event time, ingestion, incident closure, approval hay ticket resolution |
| **Duration** — bao lâu? | Theo lịch retention được phê duyệt cho từng loại/địa bàn/hệ thống |
| **Where** — tầng lưu nào? | Hot log backend, archive hạn chế, object store, backup và search index |
| **Exceptions** — có hold không? | Security investigation, legal preservation, open case hoặc yêu cầu khác theo quy trình |
| **End action** — hết hạn làm gì? | Xóa, rút quyền, archive, destroy key, chuyển tầng lưu; cần bảo đảm theo khả năng hệ thống |
| **Proof** — xác minh thế nào? | Audit/lifecycle event, báo cáo exception, kiểm tra bản sao và link |
| **Dependency** — có hệ khác dùng? | Postmortem refs, client tickets, dashboard snapshots, backup/replica |

Không tự đặt số ngày dựa trên cảm giác. Những thời hạn về bảo vệ dữ liệu, kiểm toán, an ninh, hợp đồng hoặc pháp lý phụ thuộc địa bàn và tổ chức; nếu có xung đột, phải để chủ sở hữu chính sách giải quyết theo cơ chế được duyệt. Nội dung bài này đưa **phương pháp**, không khẳng định bất kỳ thời hạn nào là yêu cầu pháp luật áp dụng phổ quát.

### 8.2. Retention khác thời gian quyền truy cập

Ba biến số độc lập thường bị gộp:

- **Retention:** dữ liệu tồn tại tới khi nào.
- **Access entitlement:** ai được xem/sửa/export, đến khi nào.
- **Availability tier:** dữ liệu đang online/hot, archived, cold hay backup; có thể cần khôi phục mới xem.

Ví dụ, raw trace có thể tồn tại trong kho archive có kiểm soát nhưng quyền đọc của một SME bên ngoài đã hết sau sự cố. Hoặc một runbook nội bộ vẫn được xem lâu dài dù bản raw log hỗ trợ đã hết retention theo chính sách. “Archive” không tự có nghĩa “không ai xem được”, và “thu hồi quyền” không tự có nghĩa “đã xóa dữ liệu”.

### 8.3. Vòng đời hồ sơ theo giai đoạn incident

~~~mermaid
flowchart TD
    A["Incident mở: tạo record, phân loại, owner/ACL"] --> B["Đang ứng phó: cập nhật, truy cập có mục đích"]
    B --> C["Giảm thiểu và xác nhận khôi phục"]
    C --> D["Đóng incident: review quyền và inventory evidence"]
    D --> E["Postmortem và follow-up: giữ đúng nguồn cần thiết"]
    E --> F{"Có hold/ngoại lệ hợp lệ?"}
    F -- "Có" --> G["Kho bảo toàn hạn chế, chủ sở hữu hold kiểm tra định kỳ"]
    G --> F
    F -- "Không" --> H{"Đã đến thời điểm hết retention?"}
    H -- "Chưa" --> I["Archive hoặc giữ theo tier/ACL được duyệt"]
    I --> H
    H -- "Rồi" --> J["Xóa/tiêu hủy hoặc xử lý theo policy"]
    J --> K["Ghi log kết quả, kiểm tra bản sao và exception"]
~~~

Sơ đồ là **logic vòng đời**, không phải thuật toán tự động xóa mọi thứ. Một số hồ sơ có mốc tính từ event time, số khác từ closure hoặc tạo bản export; legal/security hold có thể tạm dừng xử lý xóa. Một hold cũng không tự cho phép người giữ hồ sơ phát tán nó rộng hơn.

### 8.4. Lịch giữ theo loại hiện vật (không đưa số chung)

| Loại hồ sơ | Thường có trigger cần xác định rõ | Câu hỏi khi đặt retention |
| --- | --- | --- |
| Raw logs | Event/ingest time hoặc object creation | Hot TTL? Có archive? Có chứa PII? Truy vấn nào cần cho hậu kiểm? |
| Trace | Event time, sampling/backend ingestion | Trace detail ngắn hạn; export cần gì, vào kho nào? |
| Metric chi tiết | Sample/bucket creation | Có downsampling? Snapshot cho spike quan trọng được giữ ra sao? |
| Incident document | Creation/closure theo policy | Giữ summary và decisions bao lâu; bản raw được tách chưa? |
| War room chat/recording | Message/call created at | Recording/transcript có nhạy cảm hơn chat? Có bot sao chép không? |
| Evidence export | Export creation hoặc incident-related trigger | Tự hết hạn theo cái gì? Phải có owner riêng? |
| Support ticket | Ticket resolution hoặc rule hệ thống | Có nghĩa vụ lưu riêng cho dịch vụ khách hàng không? |
| Postmortem | Approval/publication theo policy | Có thể giữ bản đã làm sạch dài hơn raw? Có link tới raw hết TTL không? |
| Security/privacy evidence | Sự kiện/case milestone, hold riêng | Chủ sở hữu hold, phạm vi, review và release |
| Backup/snapshot | Backup creation/backup schedule | Bản đã xóa trên live còn trong backup bao lâu; restore xử lý ra sao? |

Nếu giữ bản sanitized dài hơn raw evidence, tài liệu phải trung thực: **“nguồn raw đã hết retention, kết luận dựa trên snapshot E04 được tạo lúc X”**, không tuyên bố người đọc có thể chạy lại mọi query gốc.


## 9. Từ chính sách retention đến thực thi có thể kiểm chứng

Chính sách ghi “giữ hồ sơ N ngày” chưa đủ để hệ thống thực thi đúng. Cần làm rõ **đối tượng nào**, **ngày bắt đầu**, **timezone**, **ngoại lệ** và **tình trạng bản sao**. Nếu không, một object có thể bị xóa giữa postmortem trong khi bản export ở chat lại tồn tại vô thời hạn.

### 9.1. Retention manifest tối thiểu

Một bảng inventory theo Incident ID nên có:

| Trường | Ý nghĩa |
| --- | --- |
| `incident_id`, `record_id` | Định danh hồ sơ, version và nguồn gốc |
| `record_type` | INCIDENT_DOC, RAW_LOG, TRACE, EXPORT, TICKET, POSTMORTEM… |
| `classification` | Mức phân loại đã rà soát, không chỉ dựa vào đuôi file |
| `purpose` | Lý do hợp lệ cần lưu để hậu kiểm, giám sát hay xử lý nghĩa vụ |
| `owner` / `policy_owner` | Ai chịu trách nhiệm hồ sơ, ai có quyền thay chính sách |
| `source_of_record` | Hệ lưu gốc và các tham chiếu/tệp export có liên kết |
| `created_at_utc` / `event_at_utc` | Mốc thực tế dùng làm căn cứ theo loại |
| `retention_trigger` | Sự kiện bắt đầu tính theo chính sách |
| `trigger_at_utc` / `expire_at_utc` | Thời gian bắt đầu tính và hết hạn khi xác định được |
| `access_policy_ref` | Nhóm được truy cập, mức quyền và cách rà soát |
| `hold_status` | Có hold không, ai quản lý, phạm vi và trạng thái release |
| `tier_and_location` | Hot, archive, object store, backup, vị trí được phê duyệt |
| `disposal_action` | Xóa/anonymize/archive/cryptographic erase nếu policy quy định |
| `disposal_evidence` | Kết quả job, audit event, vấn đề còn tồn tại |
| `linked_ids` | Evidence/decision/ticket/postmortem liên quan |

**Lưu ý:** đừng copy thông tin khách hàng, token hoặc bí mật vào manifest chỉ để “mô tả” hồ sơ. Mã record và các thuộc tính chính sách thường đủ cho workflow; các chi tiết raw nằm ở kho hạn chế.

### 9.2. Ví dụ chính sách giả định có thời hạn cụ thể

Để học cách tính, giả sử **một tổ chức hư cấu** đã phê duyệt chính sách nội bộ như sau. Những con số **không phải khuyến nghị hoặc yêu cầu pháp luật**:

| Lớp hồ sơ trong bài tập | Quy tắc giả định | Mục đích |
| --- | --- | --- |
| Raw application logs | 14 ngày tính từ thời điểm log được ingest | Điều tra gần thời gian sự cố |
| Raw distributed traces | 7 ngày tính từ lúc trace được ingest | Phân tích đường request ngắn hạn |
| Evidence export hạn chế | 30 ngày tính từ ngày tạo export nếu không có exception | Hỗ trợ hậu kiểm cụ thể |
| Incident document đã làm sạch | 180 ngày tính từ lúc IC đóng incident | Phân tích quyết định và cải tiến runbook |
| Postmortem đã phê duyệt | Theo lịch hồ sơ tri thức riêng của tổ chức | Học hỏi và theo dõi action items |
| Security/Legal hold | Tạm dừng xử lý xóa **đúng phạm vi** đến khi chủ sở hữu hold release | Giữ chứng cứ theo quy trình chuyên trách |

Giả sử log được ingest lúc `2026-10-14T10:00:00Z`; với đúng quy tắc giả định trên, hạn là `2026-10-28T10:00:00Z`. Nếu incident đóng lúc `2026-10-15T16:00:00Z` thì hạn của **incident document** theo quy tắc 180 ngày là một mốc khác; không được cộng 180 ngày từ lúc log đầu tiên xuất hiện. Nếu có hold đối với một số log, phải ghi rõ **đối tượng log** nào đang được giữ, lý do và người có quyền release.

Một hệ thống thực có thể áp dụng policy khác, kể cả ngắn hơn hoặc dài hơn. Việc chọn policy phải qua quy trình của tổ chức dựa trên nhu cầu, độ nhạy cảm, luật/hợp đồng áp dụng và hạn chế kỹ thuật.

### 9.3. Mẫu YAML của retention inventory

~~~yaml
incident_id: INC-20261014-082
record_id: E12-EXPORT-1
record_type: RESTRICTED_LOG_EXPORT
classification: RESTRICTED_EVIDENCE
purpose: "Doi chieu request checkout loi trong postmortem"
source:
  evidence_id: E12
  system: "Central log backend"
  query_ref: "Q12, absolute UTC range; noi dung query o kho han che"
  storage_ref: "INTERNAL_RESTRICTED_OBJECT_REFERENCE"
created_at_utc: "2026-10-14T11:40:00Z"
retention:
  policy_ref: "EXAMPLE-POLICY-EXPORT-30D"
  trigger: EXPORT_CREATED_AT
  trigger_at_utc: "2026-10-14T11:40:00Z"
  duration: "P30D"
  expiration_at_utc: "2026-11-13T11:40:00Z"
  timezone: UTC
access:
  groups: ["INCIDENT_INVESTIGATORS"]
  export_allowed: "ONLY_WITH_APPROVAL"
  owner_role: "On-call SRE"
hold:
  status: NONE
  owner_role: "Records/Security owner when applicable"
lifecycle:
  tier: RESTRICTED_ONLINE
  end_action: "DELETE_AS_APPROVED_POLICY"
  verify_by: "Storage lifecycle audit and inventory review"
related:
  decision_ids: [D03]
  postmortem_id: PM-082
status: ACTIVE
~~~

Đây là **manifest minh họa**: `P30D` là cách biểu diễn 30 ngày theo kiểu ISO 8601 duration, không phải cú pháp áp dụng trực tiếp được cho mọi hệ lưu. `expiration_at_utc` phải được tính theo quy tắc thực tế của tổ chức, tính đến timestamp/retention trigger và semantics lưu trữ. Các trường `owner_role` hoặc `policy_ref` là placeholder về vai trò, không thay thế người/chính sách được xác nhận.

### 9.4. Ngày hết hạn không có nghĩa xóa ngay lập tức

Một số nền tảng thực hiện lifecycle theo lịch, nên object có thể còn tồn tại một khoảng sau khi tới mốc hết hạn. Các hệ có:

- TTL theo index, theo bucket, theo log group hoặc chính sách log retention;
- Object storage lifecycle và versioned object delete markers;
- Archive với thời gian phục hồi;
- Backups có lịch và vòng đời riêng;
- Quy trình bảo toàn chứng cứ, nơi một hold hợp lệ tạm dừng disposal.

Vì vậy, phải phân biệt **policy expiration** với **disposal completed**. Đừng trả lời audit “đã xóa” chỉ vì trên manifest có ngày hết hạn. Cần căn cứ vào kết quả job/audit của hệ thống và kiểm tra những bản sao nằm trong phạm vi quản lý.

### 9.5. Không sao chép dữ liệu gốc để né TTL

Khi một trace sắp hết retention, một kỹ sư có thể đề xuất tải toàn bộ trace database sang ổ cá nhân “để phòng”. Điều đó thường làm tăng rủi ro và vượt phạm vi đã phê duyệt. Cách phù hợp hơn là:

1. Nêu câu hỏi hậu kiểm cần kiểm chứng và những mẫu/thuộc tính thực sự cần.
2. Xác định bản gốc thuộc chính sách nào, có yêu cầu bảo toàn nào không.
3. Nhờ owner có quyền chấp thuận việc export/snapshot, phân loại và kho lưu mới.
4. Loại bỏ trường không cần thiết, tránh secrets/PII, giữ provenance và sampling limitations.
5. Đặt retention **riêng cho bản xuất** và theo dõi ngày hết hạn.
6. Ghi rõ bản snapshot không thay thế source gốc đã hết hạn.

Một bản screenshot/dashboard cũng là **bản sao cần quản trị**, dù không phải CSV hay log file.

## 10. Ngoại lệ lưu giữ: security hold, legal hold và hồ sơ đang điều tra

Có những tình huống việc xóa theo lịch có thể làm mất bằng chứng cần thiết cho một cuộc điều tra có thẩm quyền. Nhưng **không phải cứ gắn nhãn “incident quan trọng” là được giữ mọi dữ liệu vô hạn**.

### 10.1. Hold hoạt động thế nào?

Một cơ chế hold được phê duyệt nên ghi:

| Trường | Điều cần có |
| --- | --- |
| Hold ID | Định danh riêng, liên kết Incident ID/case |
| Owner/authority | Vai trò hoặc đơn vị có thẩm quyền theo chính sách |
| Justification | Lý do nghiệp vụ/bảo mật/pháp lý phù hợp và phạm vi |
| Affected records | ID cụ thể, object prefix, log stream hoặc tập dữ liệu được xác nhận |
| Effective at | Thời điểm bắt đầu áp dụng; đánh giá việc dữ liệu đã hết hạn trước đó |
| Access restrictions | Ai được xem bằng chứng đang hold; thường hẹp hơn hồ sơ điều phối |
| Review cadence | Mốc rà soát định kỳ; không mặc định vĩnh viễn |
| Release authority | Ai được gỡ hold, quy trình và bằng chứng quyết định |
| Disposal after release | Cách tính lại hoặc đánh giá expiration theo policy hiện hành |

Hold nhằm **ngăn xóa/biến đổi những hồ sơ cần giữ**, không cho phép mọi người tải hoặc chia sẻ hồ sơ đó. Có thể phải hạn chế mạnh hơn quyền so với lúc điều tra sự cố availability.

### 10.2. Quy trình xét một yêu cầu giữ lâu hơn

~~~mermaid
flowchart TD
    A["Đề xuất giữ evidence quá TTL thông thường"] --> B["Xác định record ID, purpose, classification, owner"]
    B --> C{"Có thẩm quyền và căn cứ giữ?"}
    C -- "Không" --> D["Áp dụng policy bình thường; lưu sanitized summary nếu hợp lệ"]
    C -- "Có" --> E["Approver/owner định phạm vi, thời hạn review và kho"]
    E --> F["Áp hold/retention exception đúng record"]
    F --> G["Audit, phân quyền, theo dõi version/backup"]
    G --> H["Rà soát định kỳ còn cần thiết không?"]
    H -- "Có" --> G
    H -- "Không" --> I["Release hold có ghi nhận"]
    I --> J["Đối chiếu policy và xử lý disposal khi đủ điều kiện"]
~~~

Nếu một hồ sơ nằm trong **nhiều** retention rules/holds, thứ tự ưu tiên phải do chính sách và người có thẩm quyền xác định. Công thức “lấy ngày dài nhất” có thể không đủ trong các tình huống quy định pháp lý đặc biệt hoặc dữ liệu không được phép giữ; cần đánh giá theo quy trình, không xử lý ngẫu hứng bằng một script tự chế.

### 10.3. Khi hồ sơ đã bị xóa trước khi hold được áp dụng

Không tự tuyên bố có thể phục hồi. Ghi:

> “SEC-HOLD-04 được phê duyệt sau khi log backend báo TTL của một số stream đã kết thúc. Đã kiểm tra nguồn tập trung và các bản lưu hợp lệ còn lại, nhưng phạm vi dữ liệu từ khoảng X–Y chưa xác nhận có thể khôi phục. Evidence gap E31; owner tiếp tục đánh giá theo quy trình.”

Không cố “khôi phục” bằng cách truy cập bản sao cá nhân trái phép hoặc tự ý mở backup. Một khoảng trống dữ liệu **được ghi trung thực** là thông tin quan trọng trong postmortem không đổ lỗi.

### 10.4. Không suy diễn yêu cầu pháp lý

Một hồ sơ có PII, thông tin khách hàng hoặc nghi vấn vi phạm bảo mật có thể chịu yêu cầu bảo quản/thông báo rất khác nhau theo hợp đồng, ngành nghề và địa bàn. Runbook nên nêu **đường escalation** tới Legal/Privacy/Security và mã policy; không tự viết thời hạn pháp luật nếu chưa có căn cứ áp dụng. Bài học này không thay thế tư vấn pháp lý hoặc chính sách lưu giữ chính thức.

## 11. Lưu trữ, archive, xóa và kiểm tra bản sao

### 11.1. Chuyển tầng lưu không đồng nghĩa xóa

- **Hot/active:** dữ liệu được tra cứu nhanh để xử lý sự cố.
- **Warm/cold/archive:** thường có chi phí/tốc độ phục hồi khác; access có thể bị hạn chế và phải xin phép để restore.
- **Backup/replica:** phục vụ khôi phục hệ thống; không nhất thiết được index/truy vấn như nguồn live.
- **Deleted/disposed:** đã hoàn tất thao tác theo chính sách và trong phạm vi kỹ thuật xác minh được.

Khi chuyển archive, manifest phải ghi **vị trí, owner, quyền, định dạng, điều kiện restore và thời hạn**. Nếu người nhận ca cần một trace đang ở cold tier, quy trình phải nói rõ cách yêu cầu truy cập, không để cả nhóm nghĩ “file mất”.

### 11.2. Xóa một record có nhiều nghĩa

| Hành động | Ý nghĩa | Giới hạn |
| --- | --- | --- |
| Thu hồi ACL | Chặn một hoặc nhiều người đọc | Dữ liệu và bản sao vẫn tồn tại |
| Xóa link khỏi incident doc | Không còn hiển thị một tham chiếu | Object gốc vẫn có thể truy cập bằng link cũ |
| Delete marker/versioned delete | Đánh dấu xóa phiên bản hiển thị | Phiên bản cũ có thể vẫn còn |
| Lifecycle deletion | Nền tảng xử lý theo lịch | Có độ trễ và phạm vi riêng |
| Backup expiration | Bản sao trong backup hết vòng đời | Restore trước đó có thể tạo bản mới |
| Redaction/anonymization | Biến đổi nội dung | Có thể vẫn tái nhận diện nếu thuật toán/kết hợp dữ liệu không đủ |
| Cryptographic erasure | Khi được thiết kế đúng, làm dữ liệu không giải mã được bằng cách hủy khóa | Phụ thuộc quản trị khóa, bản sao khóa và thiết kế mã hóa |
| Secure disposal | Xử lý theo cơ chế storage và chính sách được duyệt | Cần bằng chứng thực thi; không tự khẳng định tuyệt đối trên mọi hệ |

**Không đồng nhất “đã xóa khỏi UI” với “đã bị xóa khỏi mọi hệ”.** Search index, attachment, audit, backup hoặc exports có thể vẫn lưu bản sao. Phạm vi xác minh cần minh bạch; những bản sao ngoài quyền kiểm soát có thể phải được nêu là rủi ro chưa thể xác nhận.

### 11.3. Vấn đề backup và khôi phục

Giả sử raw log đã hết retention trong hệ live nhưng backup cũ còn bản chứa nó. Một ngày sau, nhóm restore một bản backup để phục hồi hệ thống. Nếu không có quy trình phù hợp, dữ liệu đã đến hạn xử lý có thể **xuất hiện trở lại**. Thiết kế lưu giữ nên làm rõ:

- Backup giữ bao lâu và liệu policy áp dụng khác live không.
- Khi restore, ACL mặc định và dữ liệu đã hết hạn được xử lý thế nào.
- Những hồ sơ đang có hold được bảo toàn đúng phạm vi không.
- Audit logs của việc restore có đủ xác định ai truy cập dữ liệu hay không.
- Những hạn chế kỹ thuật nào khiến không thể xóa chọn lọc trong backup; ai đã phê duyệt và đánh giá rủi ro.

Một số hệ thống có bất biến WORM/object lock để ngăn chỉnh/xóa trước hạn; đây là công cụ tốt khi có yêu cầu phù hợp, nhưng **cấu hình retention sai có thể khiến dữ liệu nhạy cảm tồn tại lâu hơn cần thiết**. Không bật lock dài hạn trên mọi raw log mà không có phê duyệt và đánh giá tác động.

### 11.4. Kiểm chứng disposal bằng bằng chứng đúng mức

Có thể lưu một mục kết quả:

~~~yaml
incident_id: INC-20261014-082
record_id: E12-EXPORT-1
lifecycle_event: DISPOSAL_REVIEW
expected_expiry_at_utc: "2026-11-13T11:40:00Z"
hold_status: NONE
storage_job_ref: "LIFECYCLE-JOB-EXAMPLE"
observed_result: "Primary object no longer retrievable under normal access"
checked_at_utc: "2026-11-14T09:00:00Z"
checked_by_role: "Records Operator"
scope_verified:
  - "Primary object in restricted export store"
not_verified:
  - "Separate backups and independently downloaded copies"
next_action: "Evaluate backup lifecycle per approved policy"
status: PARTIALLY_VERIFIED
~~~

Mục trên cố tình ghi **PARTIALLY_VERIFIED**: một lệnh không tìm được object ở bucket chính không chứng minh mọi bản copy đã mất. Chỉ gắn `DISPOSAL_COMPLETE` nếu quy trình xác minh được tất cả phạm vi bắt buộc.

## 12. Vai trò quản trị và bàn giao trong Incident Command

### 12.1. Phân định ai quyết định điều gì

| Vai trò | Trách nhiệm liên quan quyền và retention |
| --- | --- |
| **Incident Commander** | Đảm bảo người ứng phó có quyền cần thiết, escalation đúng lúc; phê duyệt chia sẻ/hành động trong thẩm quyền; không tự vượt chính sách lưu trữ |
| **Scribe** | Ghi ACL/record refs ở mức cần thiết, owner, audit timeline, ai nhận bản tóm tắt và khoảng trống bằng chứng |
| **On-call SRE/Observability Owner** | Hỗ trợ truy cập log/trace đúng scope, giải thích hot TTL, phân loại exports và tránh copy raw bừa bãi |
| **Technical Lead/SME** | Xác định nguồn cần giữ để kiểm chứng giả thuyết, mức tối thiểu đủ dùng và rủi ro mất dữ kiện |
| **Communications Lead** | Chỉ phát hành bản duyệt phù hợp người nhận, lưu lịch sử đã gửi, tránh lộ link hoặc chi tiết raw |
| **Records/Data Owner** | Sở hữu retention schedule, record inventory, archive/disposal approvals và quy tắc ngoại lệ |
| **Security/Privacy/Legal** | Đánh giá dữ liệu nhạy cảm, quyền đặc biệt, rò rỉ, hold và nghĩa vụ áp dụng trong phạm vi trách nhiệm |
| **IAM/Platform Administrator** | Thực thi nhóm quyền/JIT/break-glass, audit grant/revoke và hỗ trợ khắc phục sai quyền |
| **Incident Reviewer/Postmortem Owner** | Sử dụng nguồn đã làm sạch, yêu cầu bảo toàn có căn cứ trước TTL, theo dõi action items |

Người giữ quyền kỹ thuật có thể **không** có thẩm quyền quyết định retention. Ví dụ, một SRE có quyền cấu hình TTL của log group để phục vụ vận hành nhưng việc thay chính sách có thể cần Records/Security approval. Cần tách quyền có thể thao tác với quyền được phép quyết định.

### 12.2. Một quy trình quyền theo giai đoạn

| Giai đoạn | Cấp/giữ quyền | Kiểm tra bắt buộc |
| --- | --- | --- |
| **Phát hiện & phân cấp** | Nhóm on-call và IC theo policy; Scribe ghi bản điều phối | Không có public links; incident đúng scope |
| **Điều tra/giảm thiểu** | JIT cho SME đúng nhu cầu; raw evidence chỉ nhóm điều tra | Membership, MFA nếu cần, audit export và ACL |
| **Bàn giao ca** | Đảm bảo owner mới mở được nguồn; không dùng tài khoản cá nhân chung | Test đọc các nguồn E chính; chuyển entitlement hợp lệ |
| **Khôi phục/đóng incident** | Thu hồi quyền tạm/guest, giữ nhóm hậu kiểm có nhiệm vụ | Kiểm tra bot, token, shared links, quyền folder và exports |
| **Postmortem** | Bản sanitized cho người review; raw hạn chế hoặc bảo toàn có căn cứ | Provenance, retention và nguồn hết TTL |
| **Archive** | Quyền đọc tối thiểu theo chức năng hồ sơ; review định kỳ | Loại bản export thừa, kiểm tra ownership |
| **Hết retention** | Xóa theo policy khi không có hold; log kết quả | Đối chiếu đối tượng/bản sao và exceptions |

Đóng incident không có nghĩa xóa ngay mọi dữ liệu hoặc thu hồi cả quyền xem bản tóm tắt đã được phê duyệt. Ngược lại, kết thúc ứng phó nên kích hoạt **kiểm tra quyền tạm và bản sao**, vì đó là lúc nhiều khách mời và bot không còn nhiệm vụ.

### 12.3. Bàn giao quyền mà không giảm khả năng điều tra

Một báo cáo handoff hữu ích:

> “INC-20261014-082, 14:30 UTC — On-call mới đã được assign vào nhóm incident. Tài liệu chuẩn và E01/E03 metrics truy cập được; E12-RAW là raw log hạn chế, cần JIT grant trong scope checkout/sg, không dùng link public. Bản E12-SANITIZED dành cho war room đã được rà soát. Trace backend có TTL ngắn, export E13 cần Records Owner quyết định có giữ thêm hay không. Quyền đối tác Payment-P tạm cấp cho bản summary sẽ hết hạn sau phiên phối hợp; IAM Owner theo dõi revoke.”

Cách viết này cho người đến sau biết **cách tiếp tục công việc**, đồng thời không paste raw thông tin nhạy cảm vào bàn giao.

### 12.4. Audit không phải giám sát cá nhân để tìm lỗi

Audit trail có mục đích xác minh quyền, integrity và thao tác hồ sơ: ai cấp quyền, ai export, khi nào, với phạm vi nào. Trong postmortem không đổ lỗi, dùng nó để nhìn các **điều kiện hệ thống**: vì sao phải cấp quyền thủ công giữa incident, vì sao nhóm nhận ca không có quyền đọc runbook, vì sao export không bị giới hạn.

Audit log không nên bị diễn giải mặc định như bằng chứng “người mở file gần nhất gây ra sự cố”. Cần đối chiếu context, mục đích, change logs và những giới hạn quan sát trước khi đưa ra kết luận.

## 13. Tình huống xuyên suốt: sự cố checkout và gói hồ sơ nhiều mức quyền

Đây là **tình huống giả định phục vụ học**, không phải hệ thống hoặc chính sách thật. Checkout API tại vùng Singapore gặp tỷ lệ HTTP 503 tăng. Incident ID `INC-20261014-082`. Nhóm mở war room có IC, Scribe, SRE, Payments SME, Support và sau đó có đại diện đối tác thanh toán.

### 13.1. Sự cố và các hiện vật được tạo ra

| UTC ngày 14/10/2026 | Sự kiện | Hồ sơ | Chú ý quyền |
| --- | --- | --- | --- |
| 10:04 | Metric 5xx tăng ở checkout | E01 metric query + dashboard | Bản tổng hợp an toàn, query không có customer ID |
| 10:07 | Alert fired, on-call nhận | E02 alert rule/timestamps | Nhóm ứng phó |
| 10:09 | IC khai báo SEV-2 tạm | Incident doc + D01 | Editor giới hạn theo vai trò |
| 10:12 | Technical Lead mở raw trace có request headers và customer attributes | E03-RAW | RESTRICTED_EVIDENCE |
| 10:14 | Scribe ghi bản tóm tắt trace sau rà soát | E03-SANITIZED | War room theo need-to-know |
| 10:18 | Payments SME đề nghị đối tác giúp kiểm tra timeout | E04 external handoff summary | Chỉ dữ liệu đã duyệt, không cấp toàn doc |
| 10:23 | JIT grant cho chuyên gia dependency của tổ chức | IAM-A01 | Phạm vi logs liên quan, có expiry/reason |
| 10:31 | IC phê duyệt phương án giảm thiểu theo runbook | D02 + A01 | Ghi bằng chứng, owner và kiểm chứng |
| 10:42 | Metric và synthetic đạt tiêu chí giả định trong cửa sổ theo dõi | E05 recovery verification | Gắn nguồn với query/UTC |
| 11:10 | IC chuyển monitoring | Status update | Bản tóm tắt đã duyệt |
| 11:45 | SRE export một tập log cần cho hậu kiểm | E12-EXPORT-1 | Records Owner duyệt, kho hạn chế, retention riêng |

Nếu E03-RAW vẫn ở tracing backend, **đội không cần đính nó vào incident document**. E03-SANITIZED có thể ghi span timeout, latency, vùng và source ref hạn chế, đủ cho IC và Payments SME thảo luận. Đối tác nhận bản tóm tắt đã duyệt, không cần quyền xem ticket khách hàng hoặc log chứa Authorization.

### 13.2. Ma trận quyền được quyết định thế nào?

| Đối tượng | Tài liệu/tập dữ liệu | Quyền được xem xét | Lý do và điều kiện |
| --- | --- | --- | --- |
| IC/Scribe | Incident doc + timeline | R/E theo vai trò | Điều phối và ghi lại dữ kiện |
| SRE/Technical Lead | E01, E03-RAW | R trong scope checkout/sg | Điều tra timeout; yêu cầu xác thực/phân quyền |
| Payments SME | E03-RAW hoặc E03-SANITIZED | Theo quyền và nhu cầu cụ thể | Nếu raw có customer attributes, cần hạn chế rõ |
| Support | Bản tóm tắt ảnh hưởng | R | Hỗ trợ khách hàng, không cần raw trace |
| Communications Lead | Status đã rà soát | R/E/A theo quy trình | Tạo thông báo, không cần raw logs |
| Đối tác bên ngoài | E04 external summary | R có thời hạn | Chỉ dữ liệu phù hợp thỏa thuận, không truy cập full doc |
| Records Owner | Retention manifest | R/E/A theo chính sách | Quản lý các bản export và disposal |
| Security/Privacy | E03-RAW nếu cần, audit | Có điều kiện | Đánh giá nhạy cảm và ngoại lệ |

**Không mặc định đối tác được quyền export bản summary**. Nếu nền tảng không hỗ trợ giới hạn download, phải đánh giá rủi ro chấp nhận hoặc chọn kênh khác. Link hết hạn không tự thu hồi các bản sao đã tải trước đó.

### 13.3. Khi trao quyền khẩn cấp

Giả sử 10:23 cần một chuyên gia dependency không thuộc nhóm on-call chính. IAM Owner tạo JIT entitlement:

~~~yaml
incident_id: INC-20261014-082
access_grant_id: IAM-A01
subject_role: "Approved Dependency SME"
purpose: "Investigate checkout payment timeout"
resource_scope:
  service: checkout-api
  environment: prod
  region: sg
  data_class: RESTRICTED_EVIDENCE
  permission: READ_ONLY
request_at_utc: "2026-10-14T10:20:00Z"
granted_at_utc: "2026-10-14T10:23:00Z"
expires_at_utc: "2026-10-14T11:23:00Z"
approval_ref: "INCIDENT_ACCESS_APPROVAL_REFERENCE"
authentication: "SSO_MFA_AS_REQUIRED_BY_POLICY"
audit: "GRANT_AND_USAGE_LOG_ENABLED_WHERE_SUPPORTED"
owner_role: IAM_OWNER
status: ACTIVE_AT_GRANT_TIME
~~~

**Một giờ là giá trị minh họa trong bài tập**, không phải chuẩn tối ưu cho JIT. Trong hệ thống thật, xác định thời gian và mức quyền theo policy và hoạt động cần thực hiện. Bản YAML ghi lúc cấp quyền, không chứng minh quyền thực sự được thu hồi lúc 11:23; cần audit/recheck sau đó.

### 13.4. Sau giảm thiểu: một record có nhiều vòng đời

Giả sử incident được IC đóng ngày `2026-10-15T16:00:00Z`. Các hiện vật không vì thế có cùng ngày hết hạn:

| Hồ sơ | Chính sách giả định từ mục 9.2 | Cách quản trị |
| --- | --- | --- |
| Raw log đã ingest 14/10 10:00 UTC | 14 ngày từ ingest | Cần đối chiếu khi hậu kiểm bắt đầu, không tự thay TTL |
| Raw trace đã ingest 14/10 10:10 UTC | 7 ngày từ ingest | Có thể hết trước postmortem; yêu cầu giữ phần cần thiết theo quy trình |
| E12 export tạo 14/10 11:40 UTC | 30 ngày từ export creation | ACL hạn chế, owner theo dõi expiration; không bị kéo dài vì doc còn |
| Incident doc đóng 15/10 16:00 UTC | 180 ngày từ closure | Có summary, timeline, decision, nguồn đã làm sạch |
| Postmortem approved | Chính sách riêng | Dùng sanitized evidence và action item, không copy raw |
| Ticket khách hàng | Quy tắc service/customer hồ sơ riêng | Không kéo dài theo incident doc nếu không có căn cứ |

**Xung đột thường gặp:** postmortem dự kiến họp sau 10 ngày nhưng raw traces chỉ giữ 7 ngày. Cách giải quyết không phải tự chỉnh trace TTL thành 180 ngày. SRE/Technical Lead cần sớm xác định những trace cụ thể cần, đánh giá dữ liệu nhạy cảm, xin phê duyệt export vào kho phù hợp và đặt retention riêng, hoặc chấp nhận giới hạn nếu không có căn cứ giữ.

### 13.5. Có một yêu cầu bảo toàn chứng cứ mới

Giả sử sau khôi phục có nghi vấn một thao tác cấp quyền không phù hợp, Security mở case và đề nghị hold đối với **audit log cùng những export liên quan**, không phải toàn bộ hệ thống checkout:

1. Security/Records Owner xác định Hold ID, đối tượng chính xác và mục đích.
2. IAM/Storage Owner xác nhận hệ lưu có hỗ trợ bảo toàn và audit hay không.
3. Quyền đối với bản đang hold được rà soát, có thể thu hẹp hơn quyền lúc incident.
4. Ngày hết hạn bình thường vẫn được **ghi để tham chiếu**, nhưng disposition bị tạm dừng trong phạm vi hold hợp lệ.
5. Hold được review theo policy; khi release, hồ sơ được đánh giá lại thời hạn/việc xóa.
6. Postmortem availability dùng bản tóm tắt không chứa chi tiết case chưa được phép chia sẻ.

Như vậy, cùng Incident ID có thể chứa **hai luồng xử lý độc lập**: availability recovery và security evidence preservation. Không để hồ sơ nhạy cảm trong case security bị lan ra toàn bộ nhóm chỉ vì chung số incident.

### 13.6. Bàn giao sau sự cố

Một bàn giao hoàn chỉnh gồm:

> “Incident INC-20261014-082 đã đóng 15/10 16:00 UTC. Incident doc đã làm sạch do Scribe Owner chuyển giao cho Postmortem Owner; quyền guest/đối tác được yêu cầu thu hồi, IAM Owner xác minh audit. E03-RAW ở tracing backend có TTL ngắn; E03-SANITIZED và E12 export được quản lý riêng. Records Owner giữ manifest về expiration và exception; Security Hold (nếu có) chỉ áp dụng đúng audit/export thuộc case, không mở rộng sang mọi log. Action items cải tiến access review, link expiry và evidence retention có owner, deadline.”

Cách bàn giao này vừa bảo đảm người tiếp nhận **tìm được bằng chứng**, vừa không giả định một quyền từng cần trong 30 phút ứng phó phải được giữ nhiều tháng.

## 14. Khi quyền truy cập hoặc thời hạn lưu bị cấu hình sai

Quản trị record cũng có thể trở thành một sự cố riêng. Cần phân biệt ba nhóm rủi ro:

| Tình huống | Tác động | Hướng phản ứng |
| --- | --- | --- |
| **Cấp quyền quá rộng/nhầm người** | Dữ liệu có thể bị xem hoặc tải ngoài nhu cầu | Hạn chế quyền, xác định phạm vi tiếp xúc, audit, escalation Security/Privacy, đánh giá các bản sao |
| **Quyền quá hẹp trong incident** | Người ứng phó không thấy evidence, kéo dài MTTR | Dùng quyền chuẩn/JIT/break-glass đã duyệt, ghi grant, kiểm tra quyền và thu hồi |
| **Xóa hoặc hết TTL trước khi hậu kiểm** | Mất bằng chứng, khả năng giải thích nguyên nhân giảm | Ghi gap, kiểm tra bản lưu hợp lệ, không khôi phục trái quyền, bổ sung cải tiến |
| **Giữ quá lâu không có căn cứ** | Chi phí, rủi ro PII/secret, mâu thuẫn policy | Review inventory, thu hẹp scope, xử lý theo retention schedule và exception |
| **Hold không được release** | Hồ sơ tồn tại vô thời hạn dù mục đích đã hết | Đặt owner và lịch review, escalation người có thẩm quyền release |
| **Public link chứa raw log** | Lộ PII/token hoặc topology | Thu hồi link nếu có thể, đánh giá credential, notify Security, kiểm tra downstream copies |

### 14.1. Kịch bản link raw evidence bị mở quá rộng

Nếu một raw trace chứa session token được chia sẻ qua link có quyền rộng:

1. Dừng phát tán link và hạn chế quyền theo cơ chế được phê duyệt.
2. Ghi **loại dữ liệu**, link/reference và thời điểm/range bị lộ trong hồ sơ hạn chế; không dán lại token vào kênh chung.
3. Thông báo Security/Privacy và Incident Commander; xác định những người/bot/download có thể tiếp xúc.
4. Nếu credential còn hiệu lực, owner đánh giá revoke/rotate/invalidate session cùng rủi ro availability của thao tác.
5. Giữ audit của hoạt động share/read/export theo chính sách điều tra; không tự xóa mọi dấu vết khi còn yêu cầu bảo toàn.
6. Tạo sanitized evidence mới cho war room; thay liên kết cũ trong tài liệu chia sẻ rộng.
7. Rà soát lịch sử/tệp đính kèm, search index và bản sao có thể tồn tại; ghi rõ điều chưa xác minh.
8. Sửa guardrails (không cho public link ở folder restricted, review export, TTL và access audit) và đưa vào diễn tập.

Việc “gỡ link” **không chứng minh chưa ai tải dữ liệu**; việc “xoay credential” cũng không tự xử lý việc đã lộ dữ liệu cá nhân. Hai loại tác động cần đánh giá riêng, có thể cùng lúc với quá trình khôi phục dịch vụ.

### 14.2. Khi xóa nhầm bằng chứng còn cần thiết

Một đội có thể thấy log bị xóa sớm do policy mới được cấu hình sai. Cách xử lý không phải âm thầm truy cập backup bất kỳ:

- Kiểm tra nguyên nhân và phạm vi xóa theo audit/lifecycle job.
- Xác định bản được phép phục hồi và yêu cầu quyền/phê duyệt thích hợp.
- Nếu phục hồi, giữ provenance, phân loại và retention của bản mới.
- Đánh dấu timeline/postmortem những kết luận còn thiếu dữ kiện.
- Xem xét quy trình policy change review, alert về TTL và owner trước các incident quan trọng.

Không cam kết có thể phục hồi từ backup khi chưa biết backup tồn tại, khả dụng, hợp lệ và còn quyền truy cập.

## 15. Các lỗi thường gặp

| Biểu hiện | Hệ quả | Cách khắc phục |
| --- | --- | --- |
| “Mọi người trong war room đều có quyền đọc raw logs” | Mở rộng PII/secret không cần thiết | Cấp theo need-to-know; shared sanitized summary |
| Gửi link “anyone with link” cho nhóm gấp | Khó kiểm soát người đọc/chuyển tiếp | SSO/ACL theo nhóm, JIT/bản xuất có kiểm soát |
| Dùng shared admin account để xem evidence | Không truy được ai đã truy cập | Danh tính cá nhân, MFA, audit và break-glass được quản lý |
| Guest rời incident nhưng vẫn ở folder | Tiếp tục đọc dữ liệu mới về sau | Offboarding theo sự kiện, review membership/ACL |
| Cho bot permission toàn workspace | Bot có thể sao chép dữ liệu nhạy cảm sang kênh khác | Service account quyền nhỏ, audit và scope theo chức năng |
| Chỉ chặn quyền xem mà quên export/download | Dữ liệu được sao chép ra nơi khác | Kiểm tra tính năng và policy; owner kiểm tra exports |
| Giả định screenshot/CSV kế thừa ACL log backend | Bản sao có quyền rộng | Phân loại và cấp ACL riêng cho export |
| Lưu raw log trong incident doc nhiều tháng | PII/credential tồn tại ngoài nhu cầu | Source restricted, sanitized evidence trong doc |
| Đặt TTL chung cho log, incident doc, postmortem | Xóa sớm hồ sơ cần hoặc giữ quá lâu dữ liệu nhạy cảm | Retention theo record type và trigger |
| Không xác định retention trigger | Tính hạn sai từ event/ingest/closure | Manifest có trigger và timestamp UTC |
| Cho rằng link hết hạn nghĩa dữ liệu bị xóa | Object raw vẫn tồn tại | Phân biệt entitlement, link expiry, retention và disposal |
| Cho rằng xóa file trong UI xong mọi bản sao mất | Backup/version/index/export còn | Theo dõi lifecycle từng hệ, ghi giới hạn xác minh |
| Thay TTL để tiện postmortem mà không có owner | Phá chính sách, tăng rủi ro | Xin phê duyệt export/hold đúng phạm vi |
| Hold hết mục đích nhưng không release | Giữ dữ liệu vô hạn | Hold ID, owner, review date và release workflow |
| Archive không ghi người quản lý/restore process | Hậu kiểm không mở được | Inventory/tier/ACL/owner và hướng dẫn truy xuất |
| Sau đóng incident không review quyền | Quyền khẩn cấp tồn tại lâu | Event-driven revoke, audit xác nhận |
| Chỉ lưu “deleted at” không có chứng cứ | Không biết disposal thật sự hoàn tất ở đâu | Log job, scope, version, backup limitations |
| Dùng raw audit để đổ lỗi cá nhân | Postmortem thiên lệch, giảm báo cáo trung thực | Đối chiếu bối cảnh/quy trình và điều kiện hệ thống |

## 16. Bài tập thực hành: thiết kế quyền và retention cho một incident

### 16.1. Đề bài

Bạn là Scribe trong một sự cố `auth-service` ngày 14/10/2026. Incident `INC-EXERCISE-AUTH-12` bắt đầu lúc 09:05 UTC, IC tạm phân loại SEV-2. Có các nguồn sau, tất cả **giả định**:

~~~text
09:05 UTC | Metric /login 5xx tăng; E01 dashboard không chứa user ID.
09:08 UTC | SRE mở raw log E02: có IP, user_id, session cookie.
09:11 UTC | IC yêu cầu Payments SME (không thuộc nhóm auth) hỗ trợ.
09:14 UTC | Support muốn biết khách hàng nào bị lỗi để hồi đáp ticket.
09:17 UTC | Kỹ sư chia sẻ link E02 raw vào war room có đại diện đối tác.
09:19 UTC | Security xác nhận link đang có quyền rộng hơn dự kiến.
09:30 UTC | IC phê duyệt rollback có điều kiện, SRE theo dõi khôi phục.
11:10 UTC | Synthetic /login và 5xx đạt tiêu chí theo runbook.
2026-10-15 15:00 UTC | IC đóng incident.
~~~

Giả sử chính sách nội bộ **hư cấu** của bài tập quy định:

- Raw log: 14 ngày từ ingestion.
- Raw trace: 7 ngày từ ingestion.
- Evidence export: 30 ngày từ creation.
- Incident document đã làm sạch: 180 ngày từ closure.
- Security hold hợp lệ được áp dụng theo record ID cụ thể và có owner/review, tạm dừng disposal trong phạm vi.
- Người ngoài chỉ được nhận sanitized summary theo phê duyệt; không mặc định được xem raw logs.
- Khả năng xóa trong backup không được đề bài xác nhận.

### 16.2. Nhiệm vụ A — phân quyền

Tạo ma trận cấp quyền cho IC, Scribe, Auth On-call SRE, SME từ đội khác, Support, đại diện đối tác, Security/Privacy và Records Owner. Với từng nhóm hãy ghi:

1. Cần đọc/sửa loại hiện vật nào?
2. Tài liệu nào chỉ nên có bản sanitized?
3. Ai có thể yêu cầu JIT và được duyệt bởi vai trò nào?
4. Khi nào cần thu hồi quyền tạm/guest?
5. Những công cụ nào có bản sao khác (chat, link, CSV, ticket, notification)?

Không mặc định IC có thể tự vượt chính sách data access hoặc records hold.

### 16.3. Nhiệm vụ B — tính thời hạn và phát hiện xung đột

Giả sử:

- Log E02 được ingest tại `2026-10-14T09:10:00Z`.
- Một trace lỗi được ingest tại `2026-10-14T09:12:00Z`.
- Một export được tạo tại `2026-10-14T10:00:00Z`.
- Incident đóng `2026-10-15T15:00:00Z`.

Hãy tính mốc hết hạn theo chính sách hư cấu, không gộp các trigger. Nếu postmortem dự kiến ngày 25/10/2026 nhưng trace hết hạn trước đó, đề xuất giải pháp **đúng thẩm quyền và có giới hạn**, không tự đổi TTL.

### 16.4. Nhiệm vụ C — xử lý chia sẻ sai

Link E02-RAW đã được gửi vào channel có khách ngoài. Viết các bước cần làm để giảm tiếp xúc, giữ audit, đánh giá session cookie còn hiệu lực, tạo bản sanitized và chuyển giao cho Support. Vì sao việc xóa message **không đủ**? Nếu có hold liên quan vụ lộ dữ liệu, ai cần quản lý phạm vi và release?

### 16.5. Đáp án gợi ý: quyền

| Nhóm | Quyền phù hợp |
| --- | --- |
| IC | Điều phối/tổng hợp; quyền quyết định trong thẩm quyền; không mặc định export raw PII |
| Scribe | Editor của incident doc và evidence manifest, raw refs hạn chế |
| Auth On-call SRE | Raw log/trace theo scope, SSO/MFA và lý do; dashboard/incident doc |
| SME từ đội khác | JIT read-only cho phần log/trace thực sự cần, thời hạn cụ thể, audit grant/revoke |
| Support | Impact summary, số liệu tổng hợp và ticket thuộc quyền; không raw session cookie |
| Đối tác | Bản tóm tắt được duyệt, link có quyền/thời hạn riêng, không full incident doc |
| Security/Privacy | Điều tra phạm vi lộ, audit và credential/data handling theo quyền |
| Records Owner | Quản lý lịch giữ, export inventory, exceptions và disposal theo policy |

### 16.6. Đáp án gợi ý: phép tính retention

| Hồ sơ | Trigger | Mốc hết hạn theo chính sách **giả định** |
| --- | --- | --- |
| Raw log E02 | Ingest `2026-10-14T09:10:00Z` | **2026-10-28T09:10:00Z** |
| Raw trace | Ingest `2026-10-14T09:12:00Z` | **2026-10-21T09:12:00Z** |
| Evidence export | Create `2026-10-14T10:00:00Z` | **2026-11-13T10:00:00Z** |
| Incident document | Close `2026-10-15T15:00:00Z` | **2027-04-13T15:00:00Z** |

Các mốc là phép cộng số ngày được **đề bài xác định rõ**, không suy là thời hạn luật định hoặc ngày job xóa chắc chắn hoàn tất. Lưu ý postmortem ngày **25/10** nằm sau hạn trace **21/10**: nếu cần trace cụ thể, Technical Lead phải xác định mục đích, loại bỏ trường nhạy cảm không cần, nhờ owner có thẩm quyền duyệt export/exception có phạm vi và retention riêng **trước khi raw trace hết hạn**, hoặc ghi gap nếu không thể giữ hợp lệ.

### 16.7. Đáp án gợi ý: xử lý link lộ

1. Hạn chế/chặn link theo khả năng và quyền, không phát lại raw URL trên kênh chung.
2. Thông báo Security/Privacy, IC và Auth Owner về **loại dữ liệu** và thời điểm phát hiện.
3. Xác định audience thực tế, bot, downloads, preview/notification và các bản copy có thể có.
4. Session cookie còn khả dụng phải được Auth/Security đánh giá revoke/invalidate và rủi ro ảnh hưởng người dùng.
5. Giữ log của share/access/permission change theo quy trình; nếu có hold, record cụ thể thuộc trách nhiệm Security/Records/Legal có thẩm quyền.
6. Tạo bản E02-SANITIZED giữ error type, UTC, route, region, sample count và nguồn hạn chế.
7. Cấp Support một tóm tắt/đầu mối xử lý ticket đúng quyền; không đưa cookie hoặc toàn bộ raw users.
8. Ghi sự cố thứ cấp và action item cải tiến default ACL, khả năng public link, bot và quy trình đào tạo.
9. Thu hồi JIT/guest quyền khi hết nhiệm vụ, xác minh audit; đừng nhầm quyền thu hồi với bản sao đã tải.

Không khẳng định “đã xóa hoàn toàn” nếu backup và bản tải xuống chưa xác minh.

### 16.8. Tiêu chí hoàn thành

Một bài làm đạt yêu cầu khi:

- Có **định danh hiện vật, phân loại, owner và access scope** theo mục đích.
- Phân biệt raw/sanitized/public và không gửi session cookie vào war room/Support.
- Có phương án JIT/guest thu hồi kịp thời, audit và nguồn hỗ trợ người nhận ca.
- Tính **đúng retention trigger**, không cho mọi hồ sơ cùng hạn từ closure.
- Phân biệt expiration với disposal completed, có lưu ý backup/exports.
- Xử lý hold đúng thẩm quyền, đối tượng và lịch review, không tự giữ vô hạn.
- Nhận diện rủi ro chia sẻ sai và phản ứng đúng, không chỉ xóa tin nhắn.
- Giữ khả năng phân tích postmortem mà không phá quy tắc dữ liệu cá nhân.
- Nêu được những điều **chưa biết**, thay vì khẳng định xóa hoặc quyền kiểm soát không có bằng chứng.

## 17. Runbook mẫu và checklist kiểm soát hồ sơ sự cố

### 17.1. Mẫu runbook “Incident records governance”

~~~markdown
## Incident record governance — <INCIDENT_ID>

### A. Inventory và phân loại
- Incident state / severity / owner:
- Tài liệu chuẩn và owner:
- Raw evidence: <E IDs, nguồn, mức nhạy cảm>
- Sanitized evidence / public updates:
- Chat/recording/ticket/export/backup references:
- Record inventory và location có quyền:

### B. Access trong khi ứng phó
- Các vai trò cần quyền: IC, Scribe, SRE, SME, Communications, ...
- Ai được R/E/A/export/delete cho từng lớp:
- SSO/MFA/group/ABAC policy refs:
- JIT grants: <subject, scope, owner, reason, expiration, audit>
- Break-glass nếu được áp dụng: <approval, reason, review>
- External guests và bot/service accounts:
- Nơi lưu source raw vs sanitized:
- Quy trình access khi người nhận ca cần đọc:

### C. Retention từng record
| Record ID | Class | Owner | Trigger | Expiry | Hold? | End action |
| --- | --- | --- | --- | --- | --- | --- |
| E01 | ... | ... | ... | ... | ... | ... |

- Policy refs của Data/Records/Security:
- Kho raw/exports/archive/backup và mốc tính riêng:
- Dữ liệu sắp hết TTL trước postmortem:
- Exception/hold request cần approval:
- Review date cho các hold có hiệu lực:

### D. Đóng và bàn giao
- Tài liệu final / decision log / postmortem owner:
- Review membership, guest, JIT, links, bot permissions:
- Cấp quyền cho on-call/postmortem reviewers đúng scope:
- Archive location, restore procedure và người phụ trách:
- Evidence gaps và source hết retention:

### E. Disposal và kiểm chứng
- Record đã đến hạn nhưng không có hold:
- Kết quả lifecycle job và audit ref:
- Các bản sao (attachment, version, index, backup) cần đánh giá:
- Mức xác minh: COMPLETE / PARTIAL / NOT_VERIFIED
- Exceptions và người xử lý:
- Follow-up action items và owner:
~~~

Mẫu trên **không tự cấp quyền, áp hold hay xóa dữ liệu**. Đó là checklist ra quyết định cần điền bằng policy và bằng chứng thật. Không đưa secrets hoặc dữ liệu cá nhân vào runbook để chứng minh quyền truy cập.

### 17.2. Checklist nhanh theo từng thời điểm

**Khi mở incident**

- Có Incident ID, owner, tài liệu chuẩn và phân loại ban đầu?
- Nhóm IC/Scribe/on-call có quyền sẵn theo vai trò mà không cần dùng chung tài khoản?
- Link raw evidence và folder có ACL phù hợp; đã loại chế độ public/anyone-with-link?
- Khả năng JIT/break-glass theo quy trình đã được kiểm tra nếu hệ chính gặp trục trặc?
- Đã xác định war room có guests, bots hoặc recording/transcript nào?

**Trong khi ứng phó**

- Mỗi evidence ID có source, owner, time range, classification và access cần thiết?
- Có dùng bản đã làm sạch cho nhóm rộng và raw nằm tại kho hạn chế?
- Mỗi quyền tạm ghi incident, lý do, thời điểm cấp/hết hạn và người chịu trách nhiệm?
- Nếu cần export vì TTL, có mục đích, approval, nơi lưu và retention riêng?
- Decision log có version history và giới hạn người sửa/phê duyệt?
- Đối tác chỉ nhận dữ liệu phù hợp hợp đồng và phạm vi, không toàn bộ incident workspace?

**Khi khôi phục và đóng**

- Người tiếp ca/hậu kiểm có quyền xem bằng chứng cần thiết?
- Quyền guest, bot, JIT, public links được review và thu hồi khi không còn nhiệm vụ?
- Retention inventory có trigger riêng cho log, trace, export, document, ticket và recording?
- Hồ sơ nhạy cảm có hold hay exception hợp lệ không, owner và review date là ai?
- Tài liệu postmortem có bản sanitized, source refs và giới hạn dữ kiện đã mất?
- Cơ chế archive/restore được ghi mà không hứa quyền truy cập vô hạn?

**Khi hết retention**

- Đã kiểm tra không có hold còn hiệu lực và đúng owner phê duyệt disposal?
- Expiration đã tới hay lifecycle job đã thực sự hoàn tất? Có audit chứng minh không?
- Phiên bản cũ, exports, attachments, search index và backups được xử lý theo policy?
- Nếu chỉ xác minh được một phần, có ghi rõ `PARTIALLY_VERIFIED` và owner follow-up?
- Có action items cải tiến access/retention/runbook từ sự cố này?

**Ghi nhớ:** kiểm soát quyền truy cập và thời hạn lưu hồ sơ sự cố là một phần của **năng lực quản lý sự cố**, không phải công việc thủ tục tách rời sau khi hệ thống đã xanh. Hồ sơ tốt phải **đủ sẵn sàng cho đúng người lúc cần, đủ toàn vẹn để tái kiểm chứng, đủ hạn chế để không làm lộ dữ liệu, và chỉ tồn tại trong thời gian có căn cứ**. Làm rõ owner, phân loại, ACL, retention trigger, hold và lifecycle của từng hiện vật sẽ giúp Incident Command quyết định nhanh hơn, người nhận ca không mất thông tin, postmortem không đổ lỗi có cơ sở và runbook/diễn tập ngày càng an toàn hơn.
