# Thay thế máy chạy bị nghi ngờ thay vì chỉ dọn thư mục công việc

Runner CI/CD là một máy thực thi mã và thường có quyền truy cập repository, registry, secret manager, cloud API hoặc mạng nội bộ. Nếu runner có dấu hiệu bị xâm nhập, chỉ xóa workspace hoặc khởi động lại agent không khôi phục được mức độ tin cậy. Mã độc có thể đã thay binary, service, scheduled task, cấu hình mạng, credential store, image cache hoặc thành phần khởi động của hệ điều hành. Nó cũng có thể đã sao chép token ra ngoài trước khi workspace bị dọn.

Trong phạm vi **DEVSECOPS_PIPELINE_SECURITY**, một runner bị nghi ngờ xâm nhập phải được xử lý như một tài sản không còn đáng tin cậy. Cần ngăn nó nhận job mới, cô lập khỏi hệ thống nhạy cảm, bảo toàn bằng chứng cần điều tra, thu hồi danh tính và credential có nguy cơ, sau đó thay bằng máy mới được tạo từ image và cấu hình đã xác minh. Workspace cleanup là một bước vệ sinh dữ liệu thông thường; nó không chứng minh kernel, agent, host hoặc trust state của runner đã sạch.

## 1. Vì sao xóa workspace không đủ?

Workspace thường chỉ là một phần nhỏ trong trạng thái của runner. Một job có thể tác động đến:

- Binary của runner agent, service hoặc updater.
- User, group, quyền file, PATH và biến môi trường cấp máy.
- Scheduled task, cron job, startup item hoặc service nền.
- Container runtime, image layer, volume, build daemon và cache.
- SSH agent, Git credential helper, cloud CLI cache, certificate store và token file.
- Firewall rule, route, proxy, DNS, tunnel hoặc cấu hình network.
- Kernel module, driver, system library và thành phần hệ điều hành.
- Metadata, identity agent hoặc cơ chế cấp credential của máy.

Mã độc có thể tồn tại ngoài thư mục checkout. Nó có thể chờ lần chạy tiếp theo, thay đổi file mà agent sẽ thực thi, chặn hoặc sửa log, hoặc dùng danh tính của máy để tiếp tục truy cập dịch vụ. Nếu chỉ xóa workspace, các thay đổi ngoài workspace vẫn tồn tại.

Ngoài ra, một credential đã bị đọc có thể được sao chép sang nơi khác. Xóa file trên runner không xóa bản sao của token ở máy khác và không làm token mất hiệu lực. Muốn chặn việc sử dụng tiếp, phải revoke hoặc rotate credential ở hệ thống phát hành/nhận và kiểm tra session đã được tạo.

## 2. Khi nào cần thay thế runner?

Không phải mọi lỗi job đều chứng minh runner bị xâm nhập. Tuy nhiên, khi có dấu hiệu ảnh hưởng đến tính toàn vẹn của host hoặc danh tính máy, nên ưu tiên quarantine và reprovision thay vì cố làm sạch tại chỗ.

Các dấu hiệu cần đánh giá:

- Runner agent, binary hoặc image không khớp phiên bản/hash đã phê duyệt.
- Service, user, scheduled task, process nền hoặc startup entry không được quản lý xuất hiện.
- Có truy cập bất thường vào secret manager, cloud metadata, registry hoặc mạng nội bộ.
- Credential của job được sử dụng từ IP, thiết bị, runner hoặc thời điểm không liên quan.
- Host có thay đổi cấu hình, quyền, firewall, proxy hoặc certificate ngoài quy trình.
- Cache, volume hoặc workspace có nội dung không giải thích được.
- Job chạy mã không tin cậy trên runner dùng chung với workload có quyền cao.
- Runner có dấu hiệu persistence, thực thi lệnh trái phép hoặc cố né telemetry.
- Không thể xác định đầy đủ những thay đổi đã xảy ra trên máy.

Quyết định thay thế cần dựa trên mức độ tin cậy còn lại. Nếu không thể chứng minh trạng thái host nguyên vẹn, tiếp tục dùng máy đó để build hoặc deploy tạo ra rủi ro không cần thiết. Đặc biệt, runner có quyền truy cập production, signing service hoặc secret nhạy cảm cần ngưỡng thay thế thấp.

## 3. Quarantine ngay khi có nghi ngờ

Mục tiêu đầu tiên là ngăn runner tiếp tục thực thi job và giới hạn đường truy cập của nó. Quarantine cần được thực hiện từ control plane hoặc hạ tầng quản lý độc lập, không dựa vào script cleanup chạy trên host nghi bị xâm nhập.

Các hành động ban đầu:

1. Disable runner hoặc đưa runner vào trạng thái offline trong CI provider; ngăn nhận job mới.
2. Cô lập network ở lớp hạ tầng, chỉ giữ kênh điều tra được phê duyệt nếu cần.
3. Chặn runner truy cập secret manager, registry ghi, cloud control plane và môi trường production.
4. Thu hồi hoặc vô hiệu hóa runner registration credential và machine identity có nguy cơ.
5. Dừng lịch cấp job cho runner group hoặc pool liên quan nếu chưa thể xác định phạm vi ảnh hưởng.
6. Ghi lại thời điểm quarantine, người thực hiện, runner ID, instance ID và các thay đổi policy.

Không vội khởi động lại hoặc xóa máy nếu đội ứng phó sự cố cần bảo toàn bằng chứng. Nếu runner đang thực hiện hành động gây hại, ưu tiên containment theo runbook; quyết định tắt nguồn, giữ trạng thái hay snapshot phải do quy trình incident response và người phụ trách điều tra hướng dẫn.

~~~mermaid
flowchart TD
    A["Phát hiện dấu hiệu bất thường"] --> B["Disable runner và chặn job mới"]
    B --> C["Cô lập network / resource access"]
    C --> D["Bảo toàn bằng chứng theo IR policy"]
    D --> E["Thu hồi danh tính và credential có nguy cơ"]
    E --> F["Điều tra phạm vi ảnh hưởng"]
    F --> G["Tạo runner mới từ image tin cậy"]
    G --> H["Kiểm tra hardening và identity mới"]
    H --> I["Cho phép lại theo trust tier"]
~~~

## 4. Bảo toàn bằng chứng trước khi phá hủy máy

Thay thế runner không có nghĩa là bỏ qua điều tra. Cần giữ bằng chứng đủ để xác định nguồn gốc, thời gian, hành động và phạm vi ảnh hưởng. Bằng chứng nên được thu thập từ hệ thống độc lập trước khi xóa instance, disk hoặc volume.

Nguồn bằng chứng có thể gồm:

- CI provider: run ID, attempt, job ID, workflow revision, runner ID, actor và thời gian.
- Identity provider: token exchange, principal, issuer, subject, audience, role và session.
- Cloud audit: API call, resource, request ID, source IP và kết quả.
- Registry: package/image push, digest, tag, principal và thời điểm.
- Network telemetry: DNS, proxy, firewall, flow log và kết nối bất thường.
- Hạ tầng runner: instance metadata, image ID, boot log, agent version, process và thay đổi cấu hình.
- Artifact/cache: digest, provenance, nguồn tạo, quyền ghi và các consumer đã sử dụng.

Nếu cần giữ trạng thái host để phân tích, sử dụng quy trình forensic được phê duyệt. Snapshot hoặc disk image cần được mã hóa, kiểm soát quyền truy cập, ghi nhận người thu thập và checksum, đồng thời bảo đảm dữ liệu không bị sửa đổi. Không gắn lại disk nghi nhiễm vào runner sản xuất hoặc dùng nó làm nguồn tạo máy mới.

Không tin tuyệt đối log được lưu trên chính runner bị nghi xâm nhập; tiến trình độc hại có thể đã sửa hoặc xóa log. Đối chiếu dữ liệu cục bộ với audit log của CI provider, identity provider, cloud, registry và network control plane. Giữ lại run reference và timestamp để liên kết các nguồn.

## 5. Thu hồi danh tính và credential liên quan

Runner thường có nhiều lớp danh tính. Khi host có thể đã bị kiểm soát, hãy đánh giá mọi credential mà runner hoặc job trên đó có thể đã đọc hoặc yêu cầu.

| Danh tính/credential | Hành động cần xem xét |
|---|---|
| Runner registration token/credential | Disable runner record, revoke credential và tạo credential đăng ký mới theo quy trình |
| Machine identity/certificate | Revoke hoặc disable certificate/identity cũ; kiểm tra trust binding và quyền ở control plane |
| OIDC trust subject | Chặn workload subject hoặc điều kiện federation của runner/job nếu có dấu hiệu bị lạm dụng |
| Credential sau token exchange | Revoke session hoặc credential đã cấp; giảm quyền role nếu provider hỗ trợ |
| Git token/PAT | Revoke token có thể đã được đọc; kiểm tra repository audit và quyền ghi |
| Registry credential | Disable key/token cũ; kiểm tra package/image được publish hoặc thay tag |
| Cloud key/service principal | Disable key, revoke session và rà soát resource trong phạm vi role |
| SSH key/agent | Revoke key hoặc certificate có nguy cơ; kiểm tra authorized key và agent forwarding |
| Signing permission | Chặn quyền yêu cầu ký; điều tra chữ ký và artifact được tạo trong khoảng thời gian nghi ngờ |

Không chỉ xóa credential khỏi biến môi trường hoặc file cục bộ. Một tiến trình độc hại có thể đã sao chép token. Revoke phải được thực hiện ở issuer hoặc dịch vụ nhận. Với JWT tự chứa, việc chặn token mới có thể không vô hiệu hóa token đã phát hành; cần xem xét TTL, denylist/introspection và credential sau exchange. Nếu cloud role đã cấp session dài hơn OIDC token, thu hồi session hoặc giảm quyền ở cloud là một bước riêng.

Nếu runner dùng credential chung với nhiều runner khác, không thể giả định mọi consumer đều bị xâm nhập. Tuy nhiên, cần đánh giá việc rotate credential dùng chung và chuyển các consumer hợp lệ sang credential mới có scope riêng để ngăn runner cũ tiếp tục sử dụng.

## 6. Xác định phạm vi ảnh hưởng

Phạm vi điều tra không chỉ là job cuối cùng chạy trên máy. Cần xem xét toàn bộ khoảng thời gian từ lần cuối xác minh runner sạch đến khi quarantine và credential liên quan bị vô hiệu hóa.

Các câu hỏi điều tra:

- Runner đã nhận những run/job nào, từ repository, branch và workflow revision nào?
- Job nào chạy mã từ pull request, dependency hoặc artifact chưa thẩm định?
- Runner có quyền đọc secret nào, yêu cầu OIDC token nào hoặc truy cập resource nào?
- Credential nào có thể đã được đọc, và thời hạn/role của chúng là gì?
- Có token exchange, API call hoặc session nào xuất hiện ngoài thời gian job?
- Có package, image, release, signing request hoặc deployment nào được tạo từ runner?
- Cache, artifact hoặc volume nào do runner ghi đã được job khác sử dụng?
- Có runner khác dùng chung image, credential, cache namespace hoặc control plane không?

Lập timeline với run ID, attempt, job ID, runner ID, source SHA, workflow SHA, principal, resource và artifact digest. Khi không thể chứng minh một artifact được tạo từ builder sạch, quarantine artifact và build lại từ source/revision đã xác minh bằng runner mới.

## 7. Thay thế bằng runner mới từ nguồn tin cậy

Runner thay thế phải được tạo mới từ image và cấu hình có nguồn gốc rõ ràng. Không clone trạng thái từ máy nghi nhiễm, không phục hồi workspace cũ và không tái sử dụng disk/cache chưa xác minh.

Quy trình reprovision:

1. Chọn image nền đã được phê duyệt, cập nhật và có digest/version xác định.
2. Xác minh image provenance, chữ ký hoặc nguồn phát hành theo policy của tổ chức.
3. Tạo instance/VM/microVM mới trong subnet và runner group phù hợp với trust tier.
4. Áp dụng hardening baseline: user không đặc quyền, firewall, logging, endpoint protection và cấu hình runtime.
5. Cài runner agent từ nguồn được xác minh; pin version và kiểm tra integrity.
6. Cấp machine identity mới và registration credential có TTL ngắn.
7. Gán runner vào đúng repository/project/group; không cấp quyền rộng chỉ để khôi phục dịch vụ nhanh.
8. Cấu hình workspace, cache, artifact và network policy riêng.
9. Chạy health check và job kiểm thử không có secret nhạy cảm.
10. Xác minh telemetry, audit log, cleanup và hủy runner hoạt động đúng trước khi nhận workload nhạy cảm.

Nếu image chuẩn hoặc pipeline provision có thể bị ảnh hưởng bởi cùng nguồn tấn công, phải xác minh cả control plane, image builder, template và IaC. Một máy mới được tạo từ image đã bị sửa không phải là một runner sạch.

## 8. Không tái sử dụng trạng thái từ runner nghi nhiễm

Trong quá trình thay thế, các thành phần sau cần được xem xét độc lập:

- **Workspace:** không copy source/build output từ máy cũ sang máy mới nếu chưa xác minh; checkout lại từ commit SHA đã xác định.
- **Cache:** quarantine cache được runner cũ ghi; tạo cache mới từ dependency đã xác minh.
- **Artifact:** kiểm tra digest, provenance và builder identity; build lại nếu không chứng minh được nguồn.
- **Container image/layer:** không dùng lại layer do runner cũ tạo trong luồng phát hành tin cậy.
- **Volume/disk:** không attach lại volume cũ; nếu cần forensic, giữ riêng trong vùng điều tra.
- **Runner configuration:** dựng lại từ IaC hoặc baseline đã review, không copy config trực tiếp từ host.
- **Credential:** cấp identity mới; không tái sử dụng token hoặc certificate của runner cũ.
- **Log:** lấy từ hệ thống tập trung; không chỉ copy log cục bộ rồi coi là đầy đủ.

Có thể giữ artifact cũ cho mục đích điều tra hoặc lưu trữ theo policy, nhưng phải gắn nhãn chưa được xác minh và không đưa vào release pipeline cho đến khi đạt điều kiện kiểm tra.

## 9. Kiểm chứng runner mới trước khi đưa vào pool

Không cho runner mới nhận workload production ngay sau khi agent đăng ký thành công. Thực hiện kiểm tra độc lập:

| Miền | Kiểm tra | Bằng chứng |
|---|---|---|
| Image | Image ID/digest đúng bản đã phê duyệt | Image provenance, version và checksum |
| Agent | Binary và version khớp nguồn tin cậy | Hash/package signature và agent health |
| Identity | Machine identity và runner registration mới | Principal ID, scope và audit event |
| Permission | Không có quyền ghi hoặc quản trị ngoài nhu cầu | Policy/role review và thử truy cập âm tính |
| Network | Chỉ truy cập endpoint cần thiết | Egress policy, firewall và flow log |
| Workspace | Được tạo mới, không chứa dữ liệu run cũ | Workspace ID và cleanup test |
| Cache | Namespace riêng, không khôi phục cache không tin cậy | Cache key/policy và nguồn cache |
| Logging | Log được gửi ra ngoài runner | CI, host và network telemetry |
| Lifecycle | Cleanup/hủy runner hoạt động | Job completion, cleanup result và instance termination |
| Artifact | Build thử có digest/provenance hợp lệ | Attestation hoặc build metadata đã xác minh |

Thử nghiệm cả hành vi được phép và bị từ chối. Ví dụ, runner chỉ đọc source phải bị từ chối khi thử ghi repository; runner test không được lấy credential production; runner mới phải bị gỡ khỏi pool nếu cleanup hoặc telemetry không hoạt động.

## 10. Khôi phục dịch vụ theo từng mức tin cậy

Không nhất thiết đưa toàn bộ runner pool trở lại hoạt động cùng lúc. Có thể khôi phục theo từng giai đoạn:

1. Tạo một runner mới cho tác vụ ít nhạy cảm, không có secret hoặc quyền ghi.
2. Xác minh logging, cleanup, network và identity.
3. Thêm workload build đã được review, vẫn tách khỏi publish/deploy.
4. Chỉ cấp quyền registry hoặc signing cho runner/job chuyên biệt sau khi security gate đạt.
5. Cho phép production deploy sau khi artifact, provenance và approval được xác minh.
6. Theo dõi hành vi bất thường và giữ runner cũ ở trạng thái quarantine cho đến khi điều tra kết thúc.

Nếu runner pool có nhiều trust tier, không đưa runner mới vào pool đặc quyền cao chỉ vì cùng image. Runner group, network, credential và policy cần được phân tách theo loại workload.

## 11. Ví dụ luồng quarantine và reprovision

Ví dụ dưới đây là quy trình khái quát, không phải lệnh cụ thể của một CI provider:

~~~text
1. Disable runner-id trong CI control plane.
2. Gắn trạng thái quarantine vào instance-id và ngăn scheduler cấp job.
3. Cô lập network theo incident-response policy.
4. Thu thập run/job references và log từ hệ thống độc lập.
5. Revoke runner identity, registration credential và workload credentials có nguy cơ.
6. Xác minh image digest và IaC template dùng để tạo runner thay thế.
7. Provision instance mới với identity mới và runner group tối thiểu.
8. Chạy health check, negative permission test và cleanup test.
9. Cho phép workload theo trust tier sau khi người phụ trách xác nhận.
10. Hủy runner cũ sau khi evidence được bảo toàn và incident process cho phép.
~~~

Thứ tự giữa bảo toàn bằng chứng, tắt nguồn và thu hồi quyền có thể thay đổi theo mức độ đang bị khai thác. Runbook của tổ chức cần xác định người có quyền quyết định và kênh điều phối khẩn cấp. Mục tiêu là vừa ngăn thiệt hại tiếp diễn vừa không phá hủy bằng chứng cần cho điều tra.

## 12. Những sai lầm thường gặp

**Chỉ xóa workspace rồi đưa runner online.** Persistence có thể nằm ngoài workspace; host chưa được chứng minh sạch.

**Khởi động lại agent hoặc máy.** Reboot không loại bỏ service, task, binary hoặc cấu hình độc hại đã được cài đặt.

**Xóa token file nhưng không revoke credential.** Bản sao đã bị lấy vẫn có thể dùng được.

**Clone từ snapshot của máy nghi nhiễm.** Snapshot có thể giữ nguyên persistence hoặc thay đổi trái phép.

**Tái sử dụng cache/artifact cũ.** Job mới có thể thực thi nội dung do runner bị xâm nhập tạo ra.

**Dùng lại runner registration credential.** Máy cũ hoặc người có credential cũ có thể tiếp tục đăng ký hoặc giả mạo runner theo cấu hình.

**Bỏ qua image builder và control plane.** Runner mới có thể bị nhiễm lại nếu nguồn tạo image hoặc IaC đã bị thay đổi.

**Đưa runner mới vào pool production ngay lập tức.** Cần kiểm tra identity, permission, network, cleanup và logging trước.

## 13. Checklist thay thế runner nghi bị xâm nhập

- [ ] Runner bị disable và không nhận job mới.
- [ ] Network/resource access được cô lập theo incident policy.
- [ ] Bằng chứng cần thiết được thu thập từ nguồn độc lập và bảo toàn đúng quy trình.
- [ ] Run ID, job ID, runner ID, image, source/workflow revision và artifact liên quan được ghi nhận.
- [ ] Runner registration credential và machine identity cũ được vô hiệu hóa.
- [ ] Credential/token/session mà job có thể đã đọc được đánh giá và revoke/rotate.
- [ ] Cloud, registry, repository, signing và deployment audit log đã được rà soát.
- [ ] Cache, volume, image layer và artifact do runner cũ ghi được quarantine hoặc xác minh.
- [ ] Runner mới được tạo từ image, IaC và agent đã xác minh; không clone trạng thái cũ.
- [ ] Runner mới có identity, workspace, cache và network policy riêng.
- [ ] Permission test, health check, logging và cleanup test đều đạt.
- [ ] Workload được khôi phục theo trust tier; runner cũ chỉ bị hủy khi quy trình điều tra cho phép.
- [ ] Nguyên nhân gốc, thời gian containment, credential đã xử lý và bằng chứng khôi phục được ghi lại.

## Kết luận

Runner bị nghi xâm nhập không thể được tin cậy trở lại chỉ bằng cách xóa workspace hoặc khởi động lại agent. Cần disable và quarantine từ control plane, bảo toàn bằng chứng, thu hồi danh tính cùng credential có nguy cơ, xác định phạm vi ảnh hưởng và tạo máy thay thế từ image/IaC đã xác minh. Workspace, cache, volume, artifact, runner identity và log đều có vòng đời riêng; không tái sử dụng trạng thái của host nghi nhiễm trong luồng phát hành tin cậy. Runner mới chỉ được đưa vào pool sau khi kiểm tra image, agent, permission, network, telemetry, cleanup và artifact provenance đạt yêu cầu.
