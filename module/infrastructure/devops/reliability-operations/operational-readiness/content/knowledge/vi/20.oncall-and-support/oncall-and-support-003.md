# Đảm bảo người trực có quyền truy cập, công cụ và thiết bị cần thiết

Một dịch vụ có runbook tốt và dashboard đầy đủ vẫn có thể không được hỗ trợ đúng lúc nếu người trực không đăng nhập được, thiếu quyền xem log, không nhận được cảnh báo hoặc thiết bị làm việc không đáp ứng yêu cầu bảo mật. Khi incident xảy ra ngoài giờ, những trở ngại tưởng như nhỏ như MFA không dùng được, VPN hết phiên, laptop chưa cập nhật, quyền production chưa được cấp hoặc không truy cập được incident bridge có thể kéo dài thời gian khôi phục.

Đảm bảo readiness cho người trực nghĩa là xác nhận trước ca trực rằng đúng người có thể tiếp cận đúng hệ thống, dùng đúng công cụ trên thiết bị an toàn và có phương án dự phòng khi một thành phần truy cập gặp sự cố. Quyền phải phù hợp vai trò và nhiệm vụ; thiết bị phải được quản lý, cập nhật và bảo vệ; công cụ phải hoạt động và có owner; đường truy cập dự phòng phải được thử. Các kiểm tra này cần diễn ra trước khi bàn giao ca, khi có thay đổi nhân sự/quyền và trong Operational Readiness Review (ORR) trước production.

Trong DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS, on-call readiness là một phần của khả năng vận hành dịch vụ: ownership rõ, SLI/SLO và cảnh báo có người nhận, runbook có thể thực hiện, và người trực có đủ năng lực để chẩn đoán/ứng phó. Mục tiêu học tập của module là đánh giá mức sẵn sàng vận hành trước production, từ quyền sở hữu, SLI/SLO, năng lực hệ thống đến cảnh báo, runbook và xử lý sự cố. Vì vậy, việc cấp một tài khoản hoặc phát một chiếc laptop không đủ chứng minh readiness; cần kiểm tra toàn bộ đường đi từ nhận cảnh báo đến truy cập bằng chứng và thực hiện hành động được phép.

## 1. Xác định nhu cầu của người trực

### 1.1. Bắt đầu từ nhiệm vụ trong ca trực

Danh sách quyền và công cụ nên xuất phát từ những việc người trực phải làm, không phải từ danh sách sản phẩm mà tổ chức đang có. Với từng dịch vụ, xác định người trực cần:

- Nhận paging alert và xác nhận đã tiếp nhận.
- Mở dashboard SLI/SLO, metric, log và trace để xác định phạm vi ảnh hưởng.
- Truy cập runbook, sơ đồ phụ thuộc, lịch sử deployment và change record.
- Tham gia incident channel/bridge và cập nhật ticket hoặc timeline.
- Xem trạng thái workload, queue, database và dependency.
- Thực hiện hành động giảm thiểu đã được phê duyệt như rollback, scale, pause consumer hoặc chuyển traffic.
- Gọi đúng service owner, incident commander, security/platform team hoặc nhà cung cấp.
- Bàn giao sự cố đang mở cho ca tiếp theo.

Không phải người trực nào cũng cần quyền thực hiện mọi hành động. Một số nhiệm vụ chỉ cần quan sát và chuyển cấp; hành động ghi/xóa hoặc thay đổi quyền có thể cần approver hoặc người thực thi chuyên trách.

### 1.2. Lập ma trận nhiệm vụ – quyền – công cụ

Với mỗi nhiệm vụ, ghi rõ hệ thống cần truy cập, quyền tối thiểu, công cụ, thiết bị và người hỗ trợ khi không thể thực hiện.

| Nhiệm vụ | Quyền thường cần | Công cụ | Fallback |
|---|---|---|---|
| Nhận và xác nhận alert | Nhận notification, cập nhật acknowledgement | Paging/on-call platform | Kênh paging dự phòng và escalation policy |
| Đánh giá SLI/SLO | Đọc dashboard và truy vấn metrics | Monitoring/observability | Dashboard dự phòng hoặc truy vấn read-only đã lưu |
| Điều tra request lỗi | Đọc logs/traces đã được phân quyền | Log search, tracing | Người có quyền hỗ trợ truy vấn theo incident ID |
| Kiểm tra deployment | Đọc release/change history | CI/CD, deployment console | Release owner hoặc platform on-call |
| Kiểm tra workload | Read-only cluster/project access | Cloud console, orchestrator CLI | Bastion/managed workstation dự phòng |
| Cập nhật incident | Tạo/sửa ticket, tham gia bridge | Incident management, chat, video | Kênh liên lạc out-of-band được phê duyệt |
| Thực hiện mitigation | JIT role hoặc quyền theo runbook | Deployment/feature flag/control plane | Approver và executor thay thế |
| Bàn giao ca | Đọc/ghi handoff và incident timeline | On-call schedule, ticket | Quy trình gọi trực tiếp theo escalation |

Ma trận phải phản ánh đúng mô hình tổ chức. Nếu một quyền chưa được cấp, phải nêu rõ ai có thể cấp và thời gian dự kiến; không để người trực tự tìm cách vượt qua kiểm soát khi incident đang diễn ra.

### 1.3. Phân loại quyền theo mức tác động

Có thể phân thành:

- **Read-only:** xem trạng thái, log, trace, metrics, cấu hình và lịch sử thay đổi.
- **Operational:** restart, pause/resume, scale hoặc chạy thao tác đã định nghĩa.
- **Privileged:** thay đổi IAM, network policy, database schema/data hoặc control plane.
- **Emergency:** quyền khẩn cấp theo trigger, scope, thời hạn, audit và post-use review.

Người trực cần được cấp quyền tối thiểu cho vai trò. Quyền privileged/emergency cần quy trình phê duyệt, thời hạn và kiểm tra sau sử dụng theo chính sách của tổ chức.

### 1.4. Xác định coverage và người thay thế

Mỗi ca trực cần có người primary và secondary hoặc một đường escalation tương đương. Xác định dịch vụ nào được cover, múi giờ, ngày nghỉ, thời gian phản hồi và người thay thế khi người chính không thể nhận ca. Tránh để một cá nhân duy nhất nắm quyền hoặc kiến thức cần thiết cho một hệ thống trọng yếu.

## 2. Quản lý danh tính và quyền truy cập

### 2.1. Danh tính cá nhân và truy vết được

Mỗi người trực nên dùng danh tính cá nhân đã xác minh, gắn với tài khoản tổ chức và nhóm on-call tương ứng. Không chia sẻ user/password, API token hoặc session giữa các thành viên. Tài khoản dùng chung làm mất khả năng xác định ai đã truy cập hoặc thay đổi hệ thống.

Service account chỉ dành cho automation hoặc workload có mục đích cụ thể, có owner và vòng đời riêng. Không dùng service account như danh tính thay thế cho người trực để né MFA hoặc audit.

### 2.2. Least privilege và role theo nhiệm vụ

Role nên tách theo dịch vụ, môi trường và loại hành động. Ví dụ, người trực có thể xem metrics/logs của production nhưng chỉ được thay đổi workload sau khi có JIT approval. Quyền đọc dữ liệu nhạy cảm cũng cần giới hạn theo nhu cầu; quyền xem dashboard không đồng nghĩa quyền export raw payload.

Kiểm tra effective permissions bao gồm quyền kế thừa từ group, project, account, namespace và policy. Một role tên `oncall-readonly` vẫn có thể có quyền ghi nếu được gắn thêm binding khác.

### 2.3. JIT access và thời hạn

Với quyền thay đổi production, ưu tiên cấp theo thời gian và nhiệm vụ. Yêu cầu cần gắn incident/change ID, role, resource scope, lý do và thời điểm hết hạn. Người trực cần biết cách yêu cầu và thời gian phê duyệt mục tiêu.

Không cấp quyền vĩnh viễn chỉ vì người đó đang trong lịch on-call. Khi ca kết thúc hoặc vai trò thay đổi, quyền tạm thời phải hết hạn hoặc được thu hồi. Quy trình emergency/break-glass phải có trigger, audit và post-use review riêng.

### 2.4. MFA và phương thức xác thực

Trước ca, xác nhận người trực có thể hoàn tất MFA bằng phương thức được tổ chức chấp nhận. Thiết bị MFA dự phòng phải được quản lý và lưu giữ an toàn; không để yếu tố duy nhất nằm cùng thiết bị có thể bị mất hoặc hỏng.

Với dịch vụ trọng yếu, xem xét failure mode khi identity provider, MFA provider hoặc thiết bị xác thực chính gặp sự cố. Phương án dự phòng phải độc lập đủ mức cần thiết, được giới hạn và diễn tập; không biến thành tài khoản bypass không kiểm soát.

### 2.5. Kiểm tra quyền trước ca và sau thay đổi

Trước ca, kiểm tra các ứng dụng và môi trường cần thiết có thể truy cập bằng danh tính của người trực. Sau thay đổi nhân sự, team, role hoặc policy, kiểm tra lại quyền thực tế. Không dựa vào việc người dùng nhìn thấy tên group trong portal để kết luận đã có quyền truy cập.

Khi quyền thiếu, mở yêu cầu tới IAM/service owner theo quy trình và ghi rõ nhiệm vụ bị chặn. Nếu quyền không thể cấp kịp, xác định người thay thế có đủ quyền và cập nhật escalation path.

## 3. Chuẩn bị workstation và thiết bị làm việc

### 3.1. Thiết bị được quản lý

Người trực cần dùng laptop/workstation đáp ứng baseline bảo mật của tổ chức, ví dụ:

- Hệ điều hành còn được hỗ trợ và cập nhật bản vá bảo mật.
- Disk encryption được bật và có cơ chế khóa màn hình tự động.
- Endpoint protection/EDR hoạt động và nhận policy mới.
- Firewall và cấu hình bảo mật endpoint theo chuẩn.
- Không dùng tài khoản local admin thường trực nếu không cần.
- Có khả năng quản lý thiết bị, inventory và remote lock/wipe theo policy.
- Trình duyệt, terminal và công cụ quản trị được cập nhật.

Không dùng máy cá nhân chưa được quản lý để truy cập production chỉ vì thuận tiện. Nếu tổ chức cho phép BYOD trong một số trường hợp, cần có profile, MDM/EDR, container hoặc điều kiện truy cập riêng được phê duyệt.

### 3.2. Thiết bị xác thực và phụ kiện

Chuẩn bị security key, thiết bị MFA hoặc phương thức xác thực dự phòng theo policy. Kiểm tra pin, khả năng kết nối, thời gian thiết bị và phương án thay thế nếu thiết bị chính hỏng.

Với ca trực dài hoặc làm việc từ xa, xem xét nguồn điện, bộ sạc và kết nối mạng dự phòng. Các phụ kiện này không thay thế kiểm soát bảo mật nhưng giúp giảm rủi ro người trực mất khả năng phản hồi vì lỗi thiết bị.

### 3.3. Tình trạng thiết bị và quyền truy cập

Thiết bị bị mất, bị nghi ngờ xâm nhập hoặc không đạt baseline phải được báo cáo và xử lý trước khi tiếp tục truy cập production. Không tắt EDR, disk encryption hoặc kiểm soát endpoint để chạy một công cụ chẩn đoán nếu chưa có quy trình ngoại lệ được phê duyệt.

Nếu phải dùng workstation dự phòng, xác nhận thiết bị thuộc inventory được quản lý, có cấu hình bảo mật, chứng thư/identity hợp lệ và được phép truy cập đúng môi trường.

### 3.4. Bảo vệ dữ liệu cục bộ

Không lưu password, private key, kubeconfig, database dump hoặc log nhạy cảm vào thư mục tải xuống không được bảo vệ. Dùng secret manager và secure workspace được phê duyệt. Khi cần lưu evidence cục bộ, tuân theo chính sách mã hóa, quyền truy cập và retention; xóa bản tạm theo quy trình sau khi bàn giao.

Không đưa credential vào shell history, script, command-line argument hoặc ticket. Tránh chụp màn hình chứa secret hoặc dữ liệu cá nhân rồi gửi vào kênh chat rộng.

## 4. Đảm bảo kết nối và đường truy cập từ xa

### 4.1. Mạng chính và phương án dự phòng

Người trực từ xa cần biết cách kết nối an toàn tới hệ thống nội bộ: VPN/ZTNA, bastion, managed browser hoặc phương thức được tổ chức phê duyệt. Kiểm tra DNS, certificate, route và policy trước ca nếu nhiệm vụ phụ thuộc vào chúng.

Phương án mạng dự phòng có thể là một kết nối độc lập được tổ chức cho phép, địa điểm làm việc thay thế hoặc người trực dự phòng ở mạng khác. Không dùng Wi-Fi công cộng không bảo vệ hoặc tunnel cá nhân để vượt network policy.

### 4.2. Bastion và privileged access workstation

Với quyền quản trị nhạy cảm, sử dụng bastion hoặc privileged access workstation (PAW) theo kiến trúc bảo mật. Đường truy cập cần có MFA, session control, audit và giới hạn network. Không lưu private key hoặc credential production trên một máy không được quản lý.

Kiểm tra bastion/PAW có thể truy cập khi cần, nhưng không thực hiện thao tác ghi thử trên production chỉ để xác nhận kết nối. Dùng endpoint kiểm tra hoặc thao tác read-only đã được phê duyệt.

### 4.3. Kiểm tra certificate, DNS và proxy

Một người trực có thể có tài khoản đúng nhưng vẫn không truy cập được vì certificate hết hạn, DNS sai, proxy chặn hoặc route thay đổi. Runbook cần có bước kiểm tra lỗi kết nối ở lớp thiết bị, identity, network và endpoint.

Không tắt kiểm tra TLS hoặc bỏ qua certificate warning để kết nối nhanh. Nếu chứng thư có vấn đề, chuyển tới owner của certificate/network và dùng đường dự phòng đã được phê duyệt.

### 4.4. Failure mode của mạng chính

Xác định cách liên lạc và truy cập nếu VPN, ZTNA, DNS nội bộ hoặc bastion chính không hoạt động. Phương án dự phòng cần được tách khỏi failure domain ở mức hợp lý, nhưng vẫn phải giữ xác thực và audit. Ghi rõ điều kiện kích hoạt, người phê duyệt và cách quay về đường chuẩn sau khi phục hồi.

## 5. Chuẩn bị bộ công cụ vận hành

### 5.1. Paging và lịch trực

Người trực cần có quyền xem lịch, nhận paging, xác nhận alert và chuyển cấp. Kiểm tra:

- Lịch primary/secondary và múi giờ chính xác.
- Notification trên thiết bị chính và kênh dự phòng.
- Escalation policy khi không acknowledge.
- Quiet hours, override và quy tắc chuyển ca.
- Cách xử lý alert bị gán sai team hoặc không có owner.

Không chỉ kiểm tra notification bằng cách nhìn thấy một tin nhắn cũ. Cần xác minh test page hoặc cơ chế kiểm tra được tổ chức phê duyệt và biết rõ ai sẽ nhận.

### 5.2. Monitoring và observability

Chuẩn bị quyền và link tới:

- Dashboard SLI/SLO, error budget và burn rate.
- Metrics về availability, errors, latency và saturation.
- Logs đã được phân quyền và redaction.
- Distributed traces và dependency map.
- Queue depth, consumer lag, oldest message age và DLQ.
- Infrastructure health, deployment revision và change events.

Kiểm tra dashboard có dữ liệu mới, đúng môi trường và đúng service. Một dashboard rỗng có thể do service không phát metrics, quyền thiếu hoặc pipeline observability đang lỗi; người trực cần biết cách phân biệt.

### 5.3. Incident management và liên lạc

Người trực cần truy cập incident platform để tạo/cập nhật incident, ghi timeline, severity, impact, owner và action item. Cần biết cách mở incident bridge, kênh liên lạc dự phòng và danh sách vai trò liên quan.

Kênh chat không phải nguồn duy nhất lưu quyết định quan trọng. Timeline và quyết định phải được ghi vào hệ thống incident/ticket được tổ chức chỉ định để có thể bàn giao và audit.

### 5.4. Runbook và knowledge base

Runbook cần mở được từ alert hoặc dashboard, có version/owner và chứa bước chẩn đoán, điều kiện dừng, hành động được phép, cách xác minh và escalation. Kiểm tra quyền đọc trước ca; nếu tài liệu yêu cầu quyền ghi, chỉ cấp khi nhiệm vụ cần.

Không để các bước quan trọng chỉ nằm trong bookmark cá nhân hoặc lịch sử chat của một người. Link phải được lưu trong hệ thống dùng chung và có người duy trì.

### 5.5. Công cụ triển khai và cấu hình

Người trực có thể cần xem release history, deployment status, feature flag, config version và rollback status. Tách quyền xem khỏi quyền thay đổi. Nếu hành động rollback cần approval, runbook phải nêu người phê duyệt và cách liên hệ.

Không lưu token CI/CD hoặc cloud credential dài hạn trên máy. Dùng SSO/federated identity hoặc credential ngắn hạn theo nền tảng.

### 5.6. Công cụ dữ liệu và dependency

Xác định cách truy cập read-only tới database, cache, broker, object storage và API nhà cung cấp. Với dữ liệu nhạy cảm, có view hoặc query role giới hạn. Với thao tác ghi, cần quyền và approval riêng theo runbook.

Chuẩn bị provider status page, quota dashboard, support case workflow và contract/SLA liên quan nếu dependency bên ngoài ảnh hưởng service. Ghi rõ ai có quyền mở support case và thông tin nào được phép chia sẻ.

## 6. Kiểm tra readiness trước khi bắt đầu ca

### 6.1. Pre-shift access check

Trước khi nhận ca, người trực kiểm tra theo danh sách đã thống nhất:

1. Thiết bị đạt baseline, pin/nguồn và kết nối sẵn sàng.
2. Đăng nhập danh tính tổ chức và hoàn tất MFA.
3. Truy cập paging, xem lịch và xác nhận notification path.
4. Mở dashboard SLI/SLO và xác nhận dữ liệu mới.
5. Mở log/trace search và xác nhận quyền truy vấn phù hợp.
6. Mở runbook, service catalog, dependency map và change history.
7. Truy cập incident platform, chat/bridge và escalation contacts.
8. Xác nhận quyền read-only/operational cần cho vai trò và quy trình JIT nếu cần quyền cao hơn.
9. Kiểm tra người secondary và phương án khi một công cụ không khả dụng.

Kiểm tra phải đủ nhẹ để thực hiện đều đặn, nhưng bao phủ những đường truy cập thiết yếu. Không chạy lệnh thay đổi production chỉ để “test quyền”.

### 6.2. Ghi nhận kết quả và ngoại lệ

Mỗi mục có trạng thái `PASS`, `DEGRADED` hoặc `BLOCKED`, kèm thời điểm, người kiểm tra và cách xử lý. Nếu một công cụ phụ không hoạt động nhưng có fallback được thử, có thể ghi `DEGRADED` với owner và thời hạn khắc phục. Nếu thiếu paging, quyền hoặc kết nối thiết yếu mà không có fallback, không nên coi ca trực đã sẵn sàng.

### 6.3. Không chia sẻ thông tin xác thực trong handoff

Handoff chỉ ghi hệ thống nào đã kiểm tra, quyền nào còn thiếu và yêu cầu đang chờ. Không ghi password, token, recovery code hoặc private key. Người nhận tự xác thực bằng danh tính của mình.

## 7. Ma trận readiness và tiêu chí chặn ca

| Hạng mục | PASS khi | DEGRADED khi | BLOCKED khi |
|---|---|---|---|
| Identity/MFA | Danh tính và MFA hoạt động | Phương thức phụ dùng được, cần follow-up | Không xác thực được hoặc danh tính không rõ |
| Paging | Nhận và acknowledge test page | Kênh chính lỗi nhưng fallback đã thử | Không có đường nhận alert đáng tin cậy |
| Observability | Dashboard/log/trace cần thiết truy cập được | Một nguồn phụ lỗi, có nguồn thay thế | Không thể đánh giá tình trạng dịch vụ |
| Runbook | Tài liệu đúng version, mở được và có owner | Một phần tài liệu cần cập nhật, có người hỗ trợ | Không có hướng dẫn cho hành động thiết yếu |
| Production access | Quyền đúng scope đã xác minh | Cần JIT approval nhưng approver/fallback sẵn sàng | Thiếu quyền tối thiểu và không có executor thay thế |
| Device | Thiết bị đạt baseline | Thiết bị dự phòng sẵn sàng | Thiết bị không an toàn hoặc không được quản lý |
| Network | Đường truy cập chính hoạt động | Đường chính lỗi, fallback đã thử | Không có đường truy cập an toàn |
| Incident communication | Bridge/channel và escalation hoạt động | Kênh phụ được dùng có kiểm soát | Không thể liên hệ incident commander/owner |

Quyết định cho phép nhận ca cần theo policy của tổ chức và mức độ quan trọng dịch vụ. Nếu một mục BLOCKED ảnh hưởng khả năng nhận alert, xác định tác động hoặc thực hiện nhiệm vụ thiết yếu, phải chuyển ca cho người đủ điều kiện hoặc kích hoạt phương án coverage thay thế.

## 8. Fallback khi công cụ hoặc thiết bị không khả dụng

### 8.1. Thiết bị chính bị mất hoặc lỗi

Thông báo theo quy trình, thu hồi session/credential của thiết bị nếu mất hoặc nghi bị xâm nhập, chuyển sang thiết bị dự phòng đã được quản lý và xác minh lại MFA. Không đăng nhập production từ một máy lạ để tiết kiệm thời gian.

### 8.2. MFA hoặc identity provider lỗi

Dùng phương án dự phòng đã được phê duyệt, xác minh danh tính và ghi nhận incident liên quan. Nếu cần emergency access, tuân thủ trigger, scope, expiry và audit. Không gửi mã MFA hoặc recovery code qua chat.

### 8.3. VPN, ZTNA hoặc bastion lỗi

Kiểm tra trạng thái dịch vụ kết nối và thông báo platform/network owner. Chuyển sang đường dự phòng được phê duyệt nếu đủ điều kiện. Không tắt kiểm tra TLS, mở firewall tùy tiện hoặc dùng tunnel cá nhân.

### 8.4. Paging platform lỗi

Kích hoạt kênh paging/phone tree dự phòng theo escalation policy. Ghi nhận alert bị ảnh hưởng, ai đang giữ primary/secondary và thời điểm paging platform phục hồi. Sau incident, xác minh notification không bị mất hoặc gửi lặp ngoài kiểm soát.

### 8.5. Observability backend lỗi

Kiểm tra health của pipeline telemetry và dùng nguồn dự phòng như health probe, application status hoặc provider telemetry nếu đã được chuẩn bị. Ghi rõ độ tin cậy và khoảng trống dữ liệu. Không kết luận service khỏe chỉ vì dashboard không hiển thị lỗi khi chính hệ thống monitoring đang mất dữ liệu.

### 8.6. Incident channel hoặc video bridge lỗi

Dùng kênh liên lạc dự phòng và ghi quyết định vào incident record khi nền tảng phục hồi. Xác minh người tham gia, vai trò và thông tin được chia sẻ phù hợp phân loại dữ liệu.

## 9. Handoff giữa các ca trực

### 9.1. Nội dung bàn giao

Handoff cần nêu:

- Dịch vụ, ca trực, primary/secondary và thời điểm chuyển.
- Incident đang mở, severity, tác động và trạng thái hiện tại.
- Alert đã acknowledge, alert đang chờ và escalation đã kích hoạt.
- Bằng chứng quan trọng, timeline và giả thuyết đang kiểm tra.
- Hành động đã thực hiện, quyền JIT đang còn hiệu lực và thời điểm hết hạn.
- Công cụ/thiết bị/network đang degraded và fallback đã dùng.
- Quyết định cần owner hoặc approver xác nhận.
- Việc tiếp theo, người chịu trách nhiệm và deadline.

### 9.2. Xác nhận người nhận

Người nhận phải xác nhận đã nhận ca, truy cập được incident record và hiểu các vấn đề còn mở. Không coi việc gửi tin nhắn handoff là hoàn tất nếu người nhận chưa acknowledge theo quy trình.

### 9.3. Thu hồi quyền khi kết thúc vai trò

Khi người trực rời lịch hoặc chuyển nhóm, thu hồi quyền on-call/JIT không còn cần thiết, gỡ group membership và đóng session theo policy. Xác nhận người thay thế đã có quyền trước khi thay đổi coverage để tránh khoảng trống hỗ trợ.

## 10. Quản lý vòng đời quyền, công cụ và thiết bị

### 10.1. Onboarding

Trước khi đưa một người vào lịch trực, hoàn tất đào tạo, xác nhận role, cấp quyền, chuẩn bị thiết bị và thực hiện access check có giám sát. Người mới cần biết cách nhận alert, mở incident, đọc dashboard, tìm runbook và chuyển cấp.

### 10.2. Thay đổi vai trò hoặc phạm vi dịch vụ

Khi thêm service, region hoặc trách nhiệm mới, cập nhật ma trận nhiệm vụ/quyền/công cụ. Kiểm tra quyền mới không vô tình mở rộng sang hệ thống không liên quan. Thử lại dashboard, runbook và escalation contact.

### 10.3. Offboarding và nghỉ dài hạn

Khi người dùng rời tổ chức hoặc không còn trực, thu hồi quyền, session, token và thiết bị theo quy trình. Cập nhật lịch trực, group, distribution list và contact. Kiểm tra các credential cá nhân hoặc key được tạo trong thời gian trực.

### 10.4. Kiểm kê thiết bị và phụ kiện

Duy trì inventory thiết bị chính, thiết bị dự phòng, security key và phụ kiện thiết yếu. Ghi owner, tình trạng, phiên bản OS, ngày cập nhật gần nhất và lịch thay thế. Thiết bị dự phòng phải được kiểm tra định kỳ; một laptop cất trong tủ nhiều tháng có thể hết pin, hết chứng thư hoặc không còn đạt baseline.

### 10.5. Rà soát quyền định kỳ

So sánh danh sách người trong lịch trực với group/role thực tế. Phát hiện quyền tồn dư, role quá rộng, tài khoản không còn owner và quyền khẩn cấp chưa được thu hồi. Review theo service criticality và thay đổi tổ chức, không chỉ theo lịch cố định.

## 11. Ví dụ: chuẩn bị ca trực cho Order API

Giả sử Order API chạy production ở hai region, phụ thuộc database, message broker và payment provider. Ca trực cần nhận alert về success rate, p95 latency, queue lag và payment failure; điều tra log/trace; xem deployment; và thực hiện một số hành động giảm thiểu đã được phê duyệt.

**Quyền truy cập:** người trực dùng danh tính cá nhân và MFA. Có quyền đọc dashboard, logs đã redact, traces, deployment history và queue metrics. Quyền restart/scale workload được cấp theo role có giới hạn namespace; rollback hoặc thay đổi network policy cần JIT approval theo incident.

**Thiết bị:** laptop được quản lý, disk encryption và EDR hoạt động, OS cập nhật, security key có sẵn. Một workstation dự phòng đã được kiểm tra và có thể dùng khi laptop chính lỗi.

**Công cụ:** test page tới thiết bị primary/secondary; dashboard SLI/SLO có dữ liệu mới ở cả hai region; log/trace search hoạt động; runbook rollback và queue backlog mở được; incident platform và bridge có thể truy cập.

**Kết nối:** VPN/ZTNA và bastion chính được xác minh. Phương án network dự phòng và người liên hệ platform/network được ghi trong runbook. Không lưu kubeconfig hoặc cloud token dài hạn trên laptop.

**Kiểm tra trước ca:** người trực ghi PASS cho identity, paging, observability, runbook, incident communication và device. Quyền JIT chưa được cấp thường trực; người trực xác nhận approver đang on-call và thời gian phản hồi theo policy. Nếu approver không sẵn sàng, ca trực phải có executor thay thế hoặc escalation path đã xác nhận.

**Tình huống fallback:** nếu payment provider chậm và log backend cũng lỗi, người trực dùng provider status, service metrics và trace sampling còn khả dụng để xác định phạm vi; mở incident, gọi payment owner và ghi rõ giới hạn bằng chứng. Nếu cần quyền đặc biệt để chuyển traffic, kích hoạt approval/JIT path thay vì dùng credential chia sẻ.

Ví dụ cho thấy readiness không chỉ là có thể đăng nhập vào Order API. Người trực cần kiểm tra cả cảnh báo, bằng chứng, công cụ điều phối, thiết bị và khả năng liên hệ đúng owner.

## 12. Bằng chứng cho Operational Readiness Review

| Hạng mục | Bằng chứng cần chuẩn bị | Cách xác minh |
|---|---|---|
| On-call coverage | Lịch primary/secondary, timezone, escalation và owner | Tabletop alert ngoài giờ và xác minh người nhận |
| Access matrix | Role, resource scope, action và môi trường | Kiểm tra effective permission bằng danh tính đại diện |
| Identity/MFA | SSO, MFA, recovery/fallback policy | Thử đăng nhập và phương án dự phòng được phê duyệt |
| JIT/emergency | Approval path, grant expiry và audit | Thử workflow trong môi trường đại diện và xác minh revoke |
| Device baseline | Inventory, OS patch, encryption, EDR và lock policy | Kiểm tra compliance status của thiết bị on-call |
| Network | VPN/ZTNA, bastion, DNS, certificate và fallback | Kết nối từ thiết bị được quản lý và diễn tập lỗi đường chính |
| Paging | Notification route, acknowledgement và escalation | Gửi test page và xác nhận primary/secondary nhận được |
| Observability | Dashboard SLI/SLO, logs, traces và alert access | Người trực truy cập và truy vấn được dữ liệu mới |
| Operational tools | Incident platform, deployment, feature flag và dependency console | Kiểm tra read-only path và JIT approval cho write action |
| Runbook/contacts | Runbook version, owner, escalation contacts và provider support | Người không phải tác giả thực hiện tabletop |
| Handoff | Mẫu handoff, incident ownership và active grant tracking | Mô phỏng chuyển ca khi incident còn mở |
| Lifecycle | Onboarding, offboarding, device return và access review | Kiểm tra quy trình với một thay đổi vai trò giả lập |

### 12.1. Tiêu chí sẵn sàng

Người trực có thể được xem là sẵn sàng khi:

- Lịch trực, primary/secondary, service owner và escalation path rõ ràng.
- Danh tính cá nhân, MFA và quyền cần thiết đã được xác minh thực tế.
- Quyền production theo least privilege; quyền ghi/đặc quyền có JIT hoặc approval phù hợp.
- Thiết bị đạt baseline bảo mật và có phương án thay thế.
- Đường kết nối an toàn cùng fallback đã được kiểm tra.
- Paging, dashboard SLI/SLO, log/trace và incident platform hoạt động.
- Runbook và contact list đúng phiên bản, mở được và có owner.
- Người trực biết cách tạo incident, cập nhật timeline, chuyển cấp và bàn giao.
- Có quy trình xử lý khi identity, network, paging hoặc observability gặp sự cố.
- Quyền, thiết bị và công cụ được rà soát khi onboarding, đổi vai trò và offboarding.
- Bằng chứng kiểm tra được lưu và các mục BLOCKED có người xử lý trước khi nhận ca.

Nếu một người có tài khoản nhưng không thể nhận paging, không truy cập được bằng chứng hoặc không có thiết bị an toàn, người đó chưa sẵn sàng trực độc lập.

## 13. Checklist readiness trước ca

### Identity và quyền

- [ ] Danh tính cá nhân và MFA hoạt động.
- [ ] Có quyền đọc dashboard, logs, traces và runbook cần thiết.
- [ ] Có quyền xem deployment, queue và dependency status phù hợp.
- [ ] Biết cách yêu cầu JIT/privileged access và approver đang trực.
- [ ] Đường khẩn cấp và fallback identity đã được biết, không lưu secret trong tài liệu.

### Thiết bị và kết nối

- [ ] Thiết bị được quản lý, OS được hỗ trợ và cập nhật.
- [ ] Disk encryption, screen lock và endpoint protection hoạt động.
- [ ] Security key/MFA backup sẵn sàng theo policy.
- [ ] VPN/ZTNA, bastion, DNS và certificate hoạt động.
- [ ] Có thiết bị hoặc đường kết nối dự phòng được phê duyệt.
- [ ] Không có credential production lưu cục bộ ngoài cơ chế được phép.

### Công cụ và coverage

- [ ] Test page tới primary/secondary thành công.
- [ ] Dashboard SLI/SLO có dữ liệu mới và đúng service/environment.
- [ ] Log/trace search hoạt động với quyền phù hợp.
- [ ] Incident platform, bridge và kênh dự phòng truy cập được.
- [ ] Runbook, dependency map, change history và contact list mở được.
- [ ] Người thay thế và escalation path đã được xác nhận.

### Handoff và ngoại lệ

- [ ] Incident đang mở và action item được bàn giao.
- [ ] Quyền JIT đang còn hiệu lực có owner và expiry rõ.
- [ ] Công cụ/thiết bị degraded có fallback, owner và thời hạn khắc phục.
- [ ] Mục BLOCKED đã được chuyển cho người đủ điều kiện hoặc coverage thay thế.
- [ ] Handoff được người nhận acknowledge.

## 14. Những sai lầm thường gặp

**Chỉ kiểm tra tài khoản tồn tại.** Tài khoản có thể thiếu role, MFA hoặc quyền truy cập dữ liệu. Kiểm tra bằng danh tính thật và theo nhiệm vụ.

**Cấp quyền admin thường trực cho mọi người trực.** Làm tăng blast radius và quyền tồn dư. Tách read-only, operational và privileged; dùng JIT cho hành động rủi ro.

**Không thử paging.** Lịch trực đúng nhưng notification có thể bị tắt hoặc route sai. Test notification và escalation theo quy trình.

**Dùng thiết bị cá nhân không quản lý.** Có thể lộ credential và evidence. Dùng thiết bị đạt baseline hoặc fallback được phê duyệt.

**Không chuẩn bị khi IdP/VPN lỗi.** Đây có thể là chính nguyên nhân incident. Thiết kế và diễn tập đường dự phòng có audit.

**Bookmark cá nhân thay cho runbook dùng chung.** Link có thể hỏng hoặc chỉ người tạo truy cập được. Lưu trong knowledge base có owner và version.

**Lưu credential trong shell history hoặc ticket.** Tạo bản sao khó kiểm soát. Dùng secret manager/federated identity và redaction.

**Chỉ kiểm tra dashboard có mở được.** Dashboard có thể stale hoặc sai environment. Xác minh timestamp và dữ liệu mới.

**Bỏ qua người thay thế.** Người primary có thể mất kết nối hoặc không phản hồi. Xác nhận secondary và escalation path.

**Không thu hồi quyền khi rời lịch trực.** Quyền cũ có thể tồn tại sau thay đổi vai trò. Tích hợp offboarding và access review.

## 15. Duy trì readiness trong vòng đời dịch vụ

Readiness của người trực thay đổi theo nhân sự, kiến trúc, công cụ và chính sách bảo mật. Khi thêm region, database, broker, provider hoặc hành động vận hành mới, cập nhật ma trận quyền/công cụ và runbook. Khi thay đổi paging platform, IdP, MFA, VPN, bastion hoặc observability backend, thử lại đường truy cập và fallback trước khi áp dụng rộng.

Định kỳ diễn tập một ca trực hoàn chỉnh: nhận page, xác định service/impact, mở dashboard, truy vấn log/trace, dùng runbook, tạo incident, gọi owner và bàn giao. Diễn tập cả tình huống thiết bị chính, identity provider, network hoặc paging platform không khả dụng. Ghi thời gian hoàn thành, bước bị chặn và bằng chứng thay vì chỉ ghi “đã tham gia”.

Service owner chịu trách nhiệm xác định nhiệm vụ và quyền cần cho dịch vụ; on-call manager duy trì coverage và readiness check; IAM/security owner quản lý danh tính, MFA, JIT và audit; endpoint/network/platform owner duy trì thiết bị, kết nối và công cụ; observability/incident tooling owner bảo đảm dashboard, logs, traces, paging và incident platform hoạt động. Các owner và contact thay thế phải có trong hồ sơ bàn giao.

Người trực sẵn sàng khi họ có thể nhận cảnh báo, xác định tác động, truy cập bằng chứng, làm theo runbook và liên hệ đúng người bằng một thiết bị an toàn. Khi quyền, công cụ, thiết bị và phương án dự phòng được kiểm tra như một chuỗi hoàn chỉnh, tổ chức giảm thời gian bắt đầu xử lý và tránh để một sự cố kỹ thuật nhỏ ở khâu truy cập làm kéo dài incident production.
