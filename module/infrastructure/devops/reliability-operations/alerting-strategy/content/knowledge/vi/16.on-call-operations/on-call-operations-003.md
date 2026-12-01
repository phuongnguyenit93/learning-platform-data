# Thiết lập quyền truy cập và công cụ cần có trước khi nhận ca

Người trực chỉ có thể phản ứng nhanh khi đã đăng nhập được vào các hệ thống cần thiết, biết tìm đúng dữ liệu và có quyền thực hiện những thao tác được giao. Phát hiện một cảnh báo production nhưng không mở được dashboard, không xem được log hoặc không liên hệ được đội phụ trách sẽ làm tăng thời gian xử lý sự cố. Ngược lại, cấp quyền quá rộng hoặc dùng tài khoản chia sẻ tạo rủi ro bảo mật và khiến hành động trong sự cố khó truy vết.

Trong `DEVOPS_ALERTING_STRATEGY`, chuẩn bị trước ca trực là một phần của độ tin cậy hệ thống cảnh báo. Người trực cần xác nhận danh tính, thiết bị, mạng, quyền truy cập, công cụ quan sát, kênh liên lạc và runbook trước khi nhận trách nhiệm. Mục tiêu là có đủ quyền để thực hiện nhiệm vụ, biết cách xin quyền khẩn cấp khi cần và giữ mọi hành động có thể kiểm toán.

## 1. Vì sao phải chuẩn bị trước khi nhận ca

Quyền truy cập thường được cấp bởi nhiều hệ thống và đội khác nhau: identity provider, cloud, Kubernetes, hệ thống log, tracing, paging, incident management, kho bí mật và tài liệu nội bộ. Một tài khoản có thể đăng nhập được nhưng vẫn thiếu quyền trên một datasource, một project hoặc một môi trường cụ thể.

Nếu đợi tới khi sự cố xảy ra mới kiểm tra, người trực có thể gặp các vấn đề:

- MFA không hoạt động hoặc thiết bị xác thực đã hết pin/mất kết nối.
- VPN, thiết bị đầu cuối hoặc chứng chỉ truy cập không còn hiệu lực.
- Tài khoản không thuộc đúng nhóm on-call hoặc quyền production đã hết hạn.
- Có thể xem dashboard nhưng không có quyền truy vấn log, trace hoặc lịch sử deploy.
- Không mở được runbook, service catalog hoặc incident channel.
- Không biết cách yêu cầu quyền tạm thời và phải chờ người quản trị trong lúc tác động đang tăng.
- Công cụ CLI thiếu phiên bản, context hoặc plugin cần thiết; lệnh kiểm tra không hoạt động.

Một ca trực sẵn sàng không có nghĩa là mọi người đều có quyền admin. Nó có nghĩa là từng vai trò đã được cấp và kiểm tra đúng tập quyền tối thiểu cần dùng, cùng một quy trình khẩn cấp được diễn tập và có người phê duyệt.

## 2. Xác định phạm vi trách nhiệm và ma trận quyền

Trước khi nhận ca, cần biết mình đang trực cho service, môi trường, region và loại sự cố nào. Dựa trên phạm vi đó, lập ma trận công cụ và quyền tương ứng.

| Nhóm hệ thống | Mục đích khi trực | Quyền thường cần |
| --- | --- | --- |
| SSO/Identity provider | Đăng nhập và xác thực danh tính | Tài khoản cá nhân đang hoạt động, MFA, thuộc nhóm on-call phù hợp |
| Paging/On-call | Nhận page, acknowledge và chuyển cấp | Xem lịch trực, nhận thông báo, acknowledge/assign incident theo vai trò |
| Incident management | Theo dõi tình trạng, owner, timeline và cập nhật | Tạo/cập nhật incident, thêm người tham gia, ghi chú theo vai trò |
| Metrics/dashboard | Kiểm tra SLI, SLO, burn rate, traffic và tài nguyên | Đọc dashboard và query datasource thuộc phạm vi trực |
| Logs/traces | Điều tra lỗi và đường đi request | Truy vấn dữ liệu được phép, lọc theo service/region/time range |
| Deployment/CI/CD | Xem thay đổi gần đây và trạng thái rollout | Đọc lịch sử deploy, build, release và trạng thái pipeline |
| Cloud/Kubernetes | Kiểm tra workload và trạng thái hạ tầng | Quyền đọc theo namespace/project; quyền thay đổi chỉ khi vai trò cho phép |
| Secrets/configuration | Xác minh cấu hình và phụ thuộc | Đọc metadata hoặc secret được cấp theo JIT; không cần xem bí mật không liên quan |
| Runbook/service catalog | Tìm owner, dependency và bước xử lý | Đọc tài liệu, liên kết tới dashboard và escalation contact |
| Chat/bridge/voice | Phối hợp với đội liên quan | Tham gia đúng channel, tạo bridge hoặc gọi theo quy trình |

Ma trận cần ghi rõ owner cấp quyền, cách yêu cầu, thời hạn, môi trường và cách xác minh. Nếu một quyền chỉ cần trong một số loại sự cố, ghi rõ đó là quyền Just-in-Time (JIT) thay vì cấp thường trực.

## 3. Danh tính cá nhân, SSO và MFA

Mỗi người trực cần dùng tài khoản định danh cá nhân. Không dùng tài khoản dùng chung của đội, không mượn session của đồng nghiệp và không gửi mật khẩu hoặc mã MFA qua chat.

Trước ca trực, xác nhận:

- Tài khoản công ty còn hoạt động và không sắp hết hạn.
- Có thể đăng nhập SSO từ thiết bị và mạng sẽ dùng trong ca.
- MFA đã đăng ký bằng phương thức được tổ chức chấp thuận; có phương án dự phòng hợp lệ nếu thiết bị chính hỏng.
- Khóa bảo mật, authenticator hoặc thiết bị xác thực có pin và đồng hồ hệ thống đúng.
- Recovery method được lưu theo quy trình bảo mật, không để trong ghi chú công khai hoặc cùng thiết bị dễ mất.
- Các nhóm quyền on-call cần thiết đã được gán và đồng bộ tới ứng dụng liên quan.
- Session timeout, re-authentication và quy định thiết bị tin cậy đã được hiểu rõ.

Hãy thử đăng nhập vào các hệ thống chính trước khi ca bắt đầu, nhưng không chia sẻ cookie, access token, QR đăng ký MFA hoặc mã khôi phục. Nếu MFA thất bại, liên hệ helpdesk/identity team theo kênh đã định nghĩa. Không tìm cách bỏ qua MFA hoặc dùng thông tin xác thực của người khác để xử lý nhanh.

## 4. Quyền tối thiểu và truy cập Just-in-Time

Least privilege nghĩa là người trực chỉ có quyền cần thiết cho nhiệm vụ và trong phạm vi được phê duyệt. Quyền đọc thường đủ cho bước đầu xác nhận sự cố; quyền thay đổi production chỉ nên được dùng khi có lý do, vai trò và phê duyệt phù hợp.

Một mô hình quyền có thể chia thành:

- **Read-only thường trực:** xem dashboard, metrics, logs/traces, lịch sử deploy, service catalog và trạng thái workload trong phạm vi được giao.
- **Response permissions:** acknowledge page, tạo incident, cập nhật timeline, liên hệ owner và chạy các thao tác chẩn đoán an toàn.
- **Change permissions theo vai trò:** restart workload, rollback, thay đổi traffic hoặc cấu hình khi runbook và chính sách cho phép.
- **JIT/elevated access:** quyền nâng cao có thời hạn, được phê duyệt, ghi log và tự hết hạn sau cửa sổ cần thiết.

Không nên cấp cluster-admin, cloud owner hoặc quyền đọc mọi secret cho tất cả người trực chỉ để tránh phải xin quyền khi sự cố xảy ra. Quyền rộng làm tăng tác động của lỗi thao tác hoặc tài khoản bị chiếm quyền.

### Quy trình JIT nên rõ ràng

Một yêu cầu JIT cần có:

1. Incident ID hoặc ticket liên quan.
2. Mục đích và thao tác dự kiến.
3. Service, environment, region, project hoặc namespace cần truy cập.
4. Vai trò/quyền cụ thể và thời hạn cần dùng.
5. Người phê duyệt theo chính sách.
6. Cách ghi lại lệnh/hành động và xác nhận thu hồi quyền.

Ví dụ, người trực có thể cần quyền restart một deployment trong namespace checkout production trong 30 phút theo runbook. Yêu cầu nên giới hạn đúng namespace và thao tác, thay vì cấp quyền quản trị toàn cluster.

## 5. Break-glass access cho tình huống khẩn cấp

Break-glass là quy trình truy cập khẩn cấp khi cơ chế thông thường không đáp ứng được mức độ sự cố. Đây không phải tài khoản admin dự phòng dùng hằng ngày.

Một quy trình break-glass an toàn cần quy định:

- Điều kiện kích hoạt, ví dụ sự cố critical và không thể chờ luồng cấp quyền thông thường.
- Ai có quyền phê duyệt hoặc cơ chế phê duyệt khẩn cấp thay thế.
- Danh tính cá nhân và xác thực mạnh; tránh tài khoản chia sẻ không truy vết.
- Phạm vi quyền và thời hạn ngắn nhất có thể.
- Ghi log đầy đủ thao tác, thời điểm, người phê duyệt và lý do.
- Thông báo cho security/platform owner theo quy trình.
- Thu hồi quyền, xoay vòng credential nếu cần và review sau sự cố.

Nếu tổ chức có tài khoản khẩn cấp được lưu trong vault, chỉ truy cập qua quy trình đã phê duyệt, có kiểm soát dual approval hoặc cơ chế tương đương. Không lưu mật khẩu break-glass trong runbook, chat, file local hoặc biến môi trường không được bảo vệ.

Sau khi dùng break-glass, phải có hậu kiểm: quyền đã được thu hồi chưa, credential có cần rotate không, hành động có nằm trong phạm vi phê duyệt không và có cần cải thiện luồng cấp quyền thông thường không.

## 6. Thiết bị đầu cuối và kết nối mạng

Thiết bị dùng để trực cần đáp ứng chính sách endpoint của tổ chức. Kiểm tra trước ca:

- Hệ điều hành và phần mềm bảo mật được cập nhật theo chính sách.
- Mã hóa ổ đĩa, khóa màn hình và endpoint protection đang hoạt động.
- Đồng hồ hệ thống đồng bộ để log, MFA và timeline không lệch đáng kể.
- Trình duyệt được hỗ trợ, password manager và chứng chỉ client hoạt động.
- Pin, nguồn điện, tai nghe và kết nối mạng đủ cho ca trực.
- Có mạng dự phòng hoặc phương án chuyển sang thiết bị được quản lý khi ISP gặp sự cố.
- VPN/ZTNA và DNS nội bộ hoạt động; không dùng Wi-Fi công cộng không an toàn cho truy cập production.

Kiểm tra VPN/ZTNA bằng cách truy cập một endpoint nội bộ được phép và xác nhận DNS, TLS, proxy hoạt động. Không kiểm tra bằng cách quét mạng hoặc thử kết nối tới hệ thống ngoài phạm vi được giao.

Nếu thiết bị cá nhân không được phép dùng cho production, không chuyển sang thiết bị cá nhân để vượt chính sách. Liên hệ quản trị viên hoặc dùng thiết bị dự phòng đã được quản lý.

## 7. Chuẩn bị công cụ nhận page và điều phối sự cố

Người trực cần kiểm tra cả kênh nhận và khả năng phản hồi:

- Ứng dụng paging đã đăng nhập và thông báo được bật.
- Lịch trực, timezone, ca hiện tại và người backup hiển thị chính xác.
- Thiết bị nhận cuộc gọi/push có âm lượng, quyền thông báo và kết nối ổn định.
- Có thể acknowledge một page test trong môi trường thử nghiệm.
- Biết cách tạo hoặc tham gia incident, mở conference bridge và cập nhật incident status.
- Biết cách gọi secondary, incident commander và central operations.
- Biết cách xử lý khi ứng dụng paging hoặc provider không khả dụng.

Không gửi page thử vào người trực production nếu chưa được cho phép. Dùng sandbox, test schedule hoặc receiver test. Một lần gửi thành công tới provider chưa chứng minh thiết bị đã nhận push; kiểm tra delivery status và acknowledgement trong môi trường thử nghiệm.

## 8. Chuẩn bị công cụ quan sát: metrics, logs và traces

Đây là nhóm công cụ người trực thường dùng ngay sau khi nhận alert. Trước ca, mở sẵn các dashboard và xác nhận có thể truy cập datasource.

### Metrics và dashboard

- Dashboard tổng quan service, traffic, error rate và latency.
- SLI/SLO, error budget và burn rate theo các cửa sổ quan trọng.
- Phân rã theo environment, region, cohort hoặc dependency khi có ý nghĩa.
- Trạng thái workload, saturation, queue depth và tuổi message cũ nhất.
- Panel có liên kết tới query gốc để xác minh điều kiện alert.

Kiểm tra bộ lọc service/environment/region, khoảng thời gian và timezone. Dashboard có thể mở được nhưng hiển thị sai region hoặc không có dữ liệu vì biến URL không khớp. Hãy xác nhận một metric có dữ liệu trong khoảng thời gian gần đây và biết cách mở rộng time range.

### Logs

- Có thể truy vấn log của service và namespace được giao.
- Biết lọc theo timestamp, severity, trace ID hoặc correlation ID.
- Hiểu retention và độ trễ ingest để không nhầm log chưa tới với log không tồn tại.
- Biết cách ẩn hoặc tránh truy vấn dữ liệu nhạy cảm không cần thiết.

### Traces

- Có quyền mở trace theo trace ID từ log hoặc dashboard.
- Biết tìm span chậm, lỗi và dependency call.
- Biết giới hạn sampling; không kết luận không có lỗi chỉ vì không thấy trace.

Metrics cho biết xu hướng và phạm vi; logs cung cấp sự kiện chi tiết; traces cho thấy đường đi request và dependency. Ba nguồn bổ sung nhau, không thay thế hoàn toàn nhau.

## 9. Chuẩn bị quyền cloud, Kubernetes và deployment

Tùy vai trò, người trực có thể cần xem trạng thái hạ tầng hoặc rollout. Hãy xác nhận đúng phạm vi được cấp:

| Công cụ | Kiểm tra trước ca | Quyền cần xem xét |
| --- | --- | --- |
| Cloud console | Đăng nhập được đúng account/project/subscription | Read-only theo project và region liên quan |
| Kubernetes | Context, namespace và cluster đúng | Đọc pod, deployment, event, service và log; quyền thay đổi theo vai trò |
| CI/CD | Mở được pipeline và release history | Đọc trạng thái build/deploy; quyền rollback hoặc approve theo quy trình |
| Feature flag/config | Xem trạng thái flag và lịch sử thay đổi | Read-only thường trực; quyền chỉnh sửa qua phê duyệt/JIT |
| Database tooling | Kết nối tới endpoint được phép và xem health | Read-only/metadata; quyền ghi hoặc chạy query nặng cần phê duyệt |

Kiểm tra context trước khi chạy lệnh. Một terminal có thể vẫn giữ context của cluster hoặc namespace từ ca trước. Không chạy lệnh thay đổi để “thử quyền”; dùng lệnh đọc an toàn hoặc bài kiểm tra trong sandbox. Trước một thao tác production, xác nhận account, cluster, namespace, region, resource name và runbook.

## 10. Secret manager và credential

Secret manager là nguồn cấp credential được kiểm soát. Người trực cần biết:

- Vault hoặc secret manager nào được dùng cho service.
- Quy trình đăng nhập và yêu cầu JIT/approval.
- Secret nào thuộc phạm vi ca trực và ai là owner.
- Cách lấy credential tạm thời và cách nó hết hạn.
- Cách rotate hoặc revoke nếu nghi ngờ bị lộ.
- Log/audit nào ghi nhận việc đọc secret.

Không copy secret vào terminal history, ticket, chat, screenshot hoặc tài liệu runbook. Không paste credential vào prompt hoặc công cụ không được tổ chức phê duyệt. Ưu tiên short-lived token và workload identity thay cho key tĩnh.

Nếu chỉ cần xác nhận secret tồn tại hoặc phiên bản đã cập nhật, dùng metadata/status endpoint được phép thay vì đọc giá trị bí mật. Nếu cần truy cập nội dung secret trong sự cố, ghi rõ lý do và dùng quy trình đã phê duyệt.

## 11. Tài liệu, service catalog và danh bạ liên hệ

Trước ca, xác nhận có thể mở:

- Service catalog: owner, tier, dependency, environment, region và SLO.
- Runbook cho các alert có khả năng nhận trong ca.
- Incident playbook: cách mở incident, phân vai, cập nhật và đóng sự cố.
- Change calendar và lịch deploy/bảo trì.
- Danh bạ primary/secondary on-call, service owner, platform, security và vendor support.
- Quy trình escalation và fallback khi đội chính không có người trực.
- Tài liệu về known issues, maintenance windows và các sự cố đang mở từ ca trước.

Kiểm tra liên kết có còn hiệu lực và tài liệu có đúng phiên bản service đang vận hành. Nếu runbook chỉ có link tới một trang tổng quan cũ hoặc contact không còn hoạt động, ghi nhận để owner sửa trước khi cần dùng.

Không lưu bản sao danh bạ có số điện thoại cá nhân trong nơi không được kiểm soát. Dùng hệ thống danh bạ nội bộ có quyền truy cập và cơ chế cập nhật chính thức.

## 12. Kiểm tra quyền theo kịch bản an toàn

Không cần thực hiện thao tác phá hoại để chứng minh đã có quyền. Dùng một bộ kiểm tra đọc và thao tác test trong sandbox:

| Kịch bản | Cách kiểm tra | Bằng chứng mong đợi |
| --- | --- | --- |
| Nhận page | Gửi test alert tới receiver/schedule thử nghiệm | Thiết bị nhận được thông báo và người trực acknowledge được |
| Xem SLI | Mở dashboard service và truy vấn metric trong time range gần đây | Có dữ liệu đúng service/environment/region |
| Điều tra log | Truy vấn log theo trace/correlation ID test | Kết quả thuộc đúng service và người trực có quyền đọc |
| Xem trace | Mở trace test từ dashboard hoặc log | Trace hiển thị span và dependency theo quyền |
| Xem deploy | Mở release history và change calendar | Có thể xác định lần deploy gần nhất và owner |
| Kiểm tra Kubernetes | Chạy thao tác đọc trong đúng context/namespace | Thấy resource được phép; không cần quyền cluster-admin |
| Tạo incident | Tạo incident test hoặc diễn tập theo quy trình | Có ID, owner, timeline và kênh phối hợp |
| JIT access | Thử luồng yêu cầu trên môi trường hoặc quy trình test | Biết người phê duyệt, thời hạn và cách thu hồi |

Nếu tổ chức không có môi trường test cho một công cụ, hãy xác minh quyền bằng trang kiểm tra chính thức hoặc yêu cầu owner xác nhận. Không tạo sự cố giả trong production chỉ để thử quyền.

## 13. Checklist trước khi nhận ca

Checklist ngắn nên được hoàn thành trước thời điểm bàn giao:

### Danh tính và thiết bị

- [ ] SSO hoạt động, MFA đã xác minh và có phương án dự phòng hợp lệ.
- [ ] Thiết bị đáp ứng chính sách endpoint, mã hóa và khóa màn hình.
- [ ] VPN/ZTNA, DNS và kết nối mạng dự phòng hoạt động.
- [ ] Pin, nguồn điện, tai nghe và quyền thông báo sẵn sàng.

### Quyền và công cụ

- [ ] Đúng nhóm on-call, service, environment và region.
- [ ] Có quyền đọc dashboard, metrics, logs và traces cần thiết.
- [ ] Có quyền xem deploy, workload và service catalog trong phạm vi trực.
- [ ] Paging app, lịch trực, acknowledge và escalation đã được kiểm tra.
- [ ] Incident management, chat/bridge và danh bạ liên hệ truy cập được.
- [ ] Runbook và quy trình JIT/break-glass đã được đọc và hiểu.

### Bàn giao và tình trạng hệ thống

- [ ] Đã xem incident đang mở, cảnh báo kéo dài và maintenance window.
- [ ] Biết thay đổi/deploy gần đây và rủi ro đang theo dõi.
- [ ] Biết primary/secondary, incident commander và fallback contact.
- [ ] Có cách báo lỗi công cụ hoặc quyền truy cập ngay trong ca.
- [ ] Đã xác nhận người bàn giao và thời điểm chính thức nhận trách nhiệm.

Checklist có thể được điều chỉnh theo tier dịch vụ, nhưng các mục quan trọng cần có bằng chứng kiểm tra chứ không chỉ đánh dấu theo trí nhớ.

## 14. Khi phát hiện thiếu quyền hoặc công cụ không hoạt động

Nếu một mục không đạt, hãy xử lý trước khi nhận ca nếu còn thời gian. Nếu vấn đề phát sinh trong ca:

1. Xác định chính xác hệ thống, service, environment và thao tác đang bị chặn.
2. Ghi lại lỗi hoặc mã yêu cầu, không chụp/chia sẻ secret hay token.
3. Liên hệ owner cấp quyền hoặc helpdesk theo escalation path.
4. Yêu cầu quyền tối thiểu cần thiết, có incident ID và thời hạn nếu là JIT.
5. Thông báo incident commander/secondary nếu thiếu quyền có thể làm chậm phản ứng.
6. Dùng phương án dự phòng đã được phê duyệt trong khi chờ quyền.
7. Xác nhận quyền đã được cấp, dùng đúng phạm vi và được thu hồi sau khi hết hạn.

Không mượn tài khoản của người khác, không chia sẻ MFA, không dùng credential cá nhân để vượt quyền công ty và không tự thay đổi role binding để mở quyền. Nếu không thể thực hiện thao tác do thiếu quyền, hãy nói rõ giới hạn và chuyển trách nhiệm cho người có thẩm quyền.

## 15. Quy trình bàn giao quyền truy cập giữa hai ca

Khi đổi ca, cần bàn giao cả bối cảnh lẫn quyền đang hoạt động:

- Người nhận xác nhận tài khoản, thiết bị, MFA và paging app sẵn sàng.
- Người giao ca nêu incident đang mở, alert firing, maintenance và rủi ro.
- Hai bên xác nhận owner, escalation contact và hành động tiếp theo.
- Quyền JIT đang còn hiệu lực được rà soát; quyền không còn cần thiết phải thu hồi.
- Session hoặc token của người hết ca được đăng xuất/thu hồi theo chính sách.
- Người nhận xác nhận đã tiếp nhận trách nhiệm trong incident/on-call platform.

Không chia sẻ session hoặc để người nhận dùng tài khoản của người giao ca để tránh bước đăng nhập. Nếu hệ thống chưa hỗ trợ chuyển ownership rõ ràng, ghi nhận người chịu trách nhiệm mới trong incident và xác nhận lịch trực đã cập nhật.

## 16. Ví dụ tổng hợp: nhận ca trực cho checkout production

Một kỹ sư nhận ca cho checkout production tại hai region. Trước giờ bàn giao, người đó:

1. Đăng nhập SSO bằng tài khoản cá nhân và xác nhận MFA hoạt động.
2. Kết nối VPN/ZTNA từ thiết bị được quản lý; xác nhận DNS nội bộ và endpoint giám sát truy cập được.
3. Mở dashboard checkout, kiểm tra error ratio, p95 latency, burn rate và filter của từng region.
4. Mở log/tracing datasource, xác nhận có thể truy vấn dữ liệu test và biết cách dùng trace ID.
5. Mở lịch sử deploy, service catalog, runbook checkout và danh bạ payments on-call.
6. Kiểm tra paging app nhận được test notification trong receiver thử nghiệm và acknowledge được.
7. Xác nhận quyền read-only cho cloud/Kubernetes trong namespace liên quan; biết quy trình JIT nếu cần rollback hoặc thay đổi traffic.
8. Đọc incident đang mở, maintenance window và các hành động còn chờ từ ca trước.
9. Xác nhận secondary on-call, central operations và incident commander có thể liên hệ.
10. Nhận bàn giao chính thức và ghi nhận các quyền JIT còn hiệu lực hoặc cần thu hồi.

Khi alert checkout firing, kỹ sư đã có thể mở đúng dashboard, kiểm tra query, đọc log/trace và phối hợp với owner. Nếu cần rollback, họ có thể yêu cầu JIT theo incident và runbook thay vì tìm cách lấy quyền rộng ngay trong lúc sự cố diễn ra.

## 17. Những lỗi chuẩn bị thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Chỉ kiểm tra đăng nhập SSO | Có thể thiếu quyền datasource, project hoặc receiver | Kiểm tra từng công cụ trong ma trận quyền |
| Dùng tài khoản chia sẻ | Không truy vết được người thực hiện và tăng rủi ro credential | Tài khoản cá nhân, SSO và MFA |
| Cấp admin thường trực cho mọi on-call | Tăng blast radius khi tài khoản bị lộ hoặc thao tác sai | Least privilege, JIT và audit |
| Không kiểm tra MFA trước ca | Không thể đăng nhập khi có page | Xác minh thiết bị và phương án dự phòng hợp lệ |
| Không thử paging delivery | Chỉ phát hiện lỗi push/provider khi sự cố thật xảy ra | Test receiver/schedule an toàn trước ca |
| Dashboard mở sai region/time range | Điều tra sai phạm vi hoặc bỏ lỡ xu hướng | Kiểm tra biến và timezone |
| CLI giữ sai cluster context | Có thể đọc hoặc thay đổi nhầm môi trường | Xác nhận account, cluster, namespace trước mỗi thao tác |
| Secret lưu trong ghi chú hoặc chat | Credential có thể bị lộ và khó thu hồi | Dùng secret manager và short-lived credential |
| Không biết quy trình JIT/break-glass | Mất thời gian khi cần quyền khẩn cấp | Đọc và diễn tập quy trình trước ca |
| Không bàn giao quyền đang mở | Quyền tồn tại lâu hơn cần thiết hoặc người mới không có quyền | Rà soát, chuyển ownership và thu hồi đúng hạn |

## 18. Nguyên tắc cần ghi nhớ

- Xác định service, environment, region và trách nhiệm trực trước khi kiểm tra quyền.
- Dùng danh tính cá nhân, SSO và MFA; không chia sẻ tài khoản hoặc session.
- Áp dụng least privilege; dùng JIT cho quyền nâng cao và break-glass cho tình huống khẩn cấp theo quy trình được kiểm soát.
- Kiểm tra riêng paging, incident management, metrics, logs, traces, deployment, cloud/Kubernetes, secret manager và runbook.
- Xác minh quyền bằng thao tác đọc an toàn hoặc môi trường thử nghiệm; không thử quyền bằng thay đổi production không cần thiết.
- Bảo đảm thiết bị, VPN/ZTNA, DNS, mạng dự phòng và phương thức liên lạc hoạt động.
- Có ma trận quyền, owner cấp quyền, cách yêu cầu và thời hạn cho từng hệ thống.
- Không để thiếu quyền hoặc công cụ bị phát hiện lần đầu khi sự cố đang diễn ra; báo và xử lý blocker trước khi nhận ca.
- Bàn giao incident, lịch trực và quyền JIT rõ ràng; thu hồi session/quyền khi hết ca hoặc hết hạn.
