# Disable default account

Disable default account là biện pháp loại bỏ hoặc vô hiệu hóa các tài khoản được tạo sẵn, tài khoản mẫu, tài khoản cài đặt ban đầu hoặc tài khoản dùng chung không còn cần thiết trong hệ thống. Những tài khoản này thường xuất hiện trong hệ điều hành, thiết bị mạng, database, middleware, appliance, ứng dụng, nền tảng cloud, SaaS, container image và thiết bị IoT. Chúng có thể có tên dễ đoán, mật khẩu mặc định được công bố, quyền quản trị rộng hoặc không gắn với một owner cụ thể.

Trong attack surface reduction, tài khoản mặc định là một điểm vào có thể giúp attacker bỏ qua các bước khai thác phức tạp. Nếu account còn hoạt động, có thể đăng nhập từ mạng không tin cậy, dùng credential mặc định hoặc tận dụng mật khẩu đã bị chia sẻ trong tài liệu triển khai. Ngay cả khi mật khẩu đã đổi, tài khoản dùng chung và không có owner vẫn làm giảm khả năng attribution, access review và thu hồi quyền.

Mục tiêu là phát hiện đầy đủ default account, xác định account nào thực sự cần cho vận hành, vô hiệu hóa account không cần, thay credential mặc định của account bắt buộc giữ lại, giới hạn đường đăng nhập, kiểm soát quyền và giám sát mọi ngoại lệ. Việc thay đổi phải dựa trên owner, dependency và phương án khôi phục để tránh khóa hệ thống hoặc làm gián đoạn dịch vụ.

## 1. Default account là gì?

Default account là identity được nhà cung cấp, image, installer, template hoặc quy trình triển khai tạo sẵn. Account có thể dùng cho lần đăng nhập đầu tiên, quản trị, cài đặt, demo, bảo trì, recovery hoặc chạy dịch vụ.

Ví dụ:

- Tài khoản administrator/root được bật sau khi cài hệ điều hành.
- User quản trị mặc định trên router, firewall, NAS hoặc appliance.
- Tài khoản database administrator được tạo khi cài database.
- Tài khoản demo/sample trong ứng dụng hoặc môi trường mẫu.
- Tài khoản quản trị mặc định của hypervisor hoặc management console.
- User được tạo sẵn trong container image hoặc virtual machine template.
- Tài khoản vendor/support hoặc maintenance.
- Tài khoản IoT/firmware được nhà sản xuất cấu hình.

Default account không phải lúc nào cũng có mật khẩu mặc định. Một account có thể được tạo sẵn nhưng yêu cầu thiết lập password lần đầu; một account khác có thể bị disable mặc định nhưng được bật bởi script hoặc upgrade. Inventory phải ghi cả trạng thái account và khả năng đăng nhập thực tế.

## 2. Phân biệt default account, built-in account và service account

| Loại | Đặc điểm | Cách xử lý |
|---|---|---|
| Default account | Tạo sẵn để cài đặt hoặc truy cập ban đầu | Disable nếu không cần; đổi credential nếu phải giữ |
| Built-in system account | Phục vụ chức năng hệ điều hành/nền tảng | Giữ nếu cần; giới hạn login và quyền |
| Service account | Identity chạy service/job | Owner, scope, credential và lifecycle riêng |
| Break-glass account | Truy cập khẩn cấp có kiểm soát | Giữ số lượng tối thiểu, bảo vệ và audit |
| Demo/sample account | Dùng thử hoặc minh họa | Xóa/disable trước production |
| Vendor/support account | Dành cho nhà cung cấp | JIT, approval, expiry và session monitoring |

Không disable hàng loạt mọi account có tên quen thuộc như `root`, `Administrator`, `SYSTEM` hoặc account do hệ điều hành quản lý. Một số account là thành phần vận hành bắt buộc. Cần xác định chức năng, dependency và cách nền tảng hỗ trợ hardening trước khi thay đổi.

## 3. Vì sao default account làm tăng attack surface?

Default account tạo ra rủi ro vì:

- Tên account thường dễ đoán hoặc được công bố trong tài liệu.
- Credential ban đầu có thể dùng chung giữa nhiều thiết bị.
- Account có thể có quyền admin hoặc quyền cài đặt.
- Account không gắn với cá nhân nên khó truy trách nhiệm.
- Account có thể không được đưa vào access review.
- Một số thiết bị chỉ cho phép thay password chứ không disable account.
- Account có thể được bật lại sau factory reset, firmware update hoặc redeploy.
- Tài khoản cũ có thể tồn tại trong backup, image, template và môi trường lab.

Attacker có thể thử account mặc định từ Internet, VPN, mạng nội bộ hoặc management interface bị expose. Một credential dùng chung bị lộ trên một thiết bị có thể ảnh hưởng nhiều thiết bị cùng model hoặc cùng cấu hình.

## 4. Phân loại account theo trạng thái và mục đích

Trước khi disable, cần phân loại:

- **Enabled/active:** account có thể đăng nhập hoặc được service sử dụng.
- **Disabled/locked:** account tồn tại nhưng không được phép đăng nhập theo cơ chế hiện tại.
- **Expired:** account hết hạn theo policy.
- **Dormant/orphaned:** không có owner hoặc không có hoạt động trong thời gian dài.
- **Installer/bootstrap:** dùng trong giai đoạn cài đặt ban đầu.
- **Maintenance/vendor:** dùng cho support hoặc bảo trì.
- **Service/system:** cần cho tiến trình hoặc chức năng nền tảng.
- **Emergency:** dùng khi quy trình truy cập bình thường không hoạt động.

Trạng thái hiển thị trong console không đủ để chứng minh account không thể được sử dụng. Cần kiểm tra local login, remote login, API, console, SSH/RDP, database connection, scheduled task và credential cache.

## 5. Tìm default account trong inventory

Việc phát hiện phải kết hợp nhiều nguồn:

- Asset inventory và configuration management database.
- OS image, VM template, golden image và container image.
- Thiết bị mạng, firewall, storage, hypervisor và appliance.
- Database, middleware, application server và admin console.
- Cloud account, SaaS tenant và identity directory.
- IaC, deployment manifest, installer script và bootstrap automation.
- Vendor hardening guide và product security advisory.
- Account list, authentication log và configuration scan.

Ghi model/version, environment, network exposure, account name, account type, state, privilege, owner và nguồn phát hiện. Không chỉ quét tên account phổ biến; vendor có thể dùng tên riêng hoặc tạo account trong quá trình upgrade.

## 6. Default credential và default account

Default credential là password, API key, PIN, certificate hoặc secret được cấp sẵn hoặc dùng chung. Default account là principal nhận credential đó. Hai vấn đề liên quan nhưng cần kiểm tra riêng:

- Account đã bị disable nhưng credential vẫn nằm trong image hoặc backup.
- Account còn hoạt động nhưng password đã đổi.
- Account không có password nhưng cho phép key-based login.
- Credential mặc định được dùng bởi nhiều thiết bị.
- Installer tự tạo một account mới sau khi account mặc định bị disable.

Kiểm soát phải bao gồm cả account state và credential state. Nếu credential đã bị lộ, đổi password hoặc rotate key ngay cả khi account sau đó được disable.

## 7. Xác định owner và dependency trước khi disable

Mỗi account phải có owner kỹ thuật và purpose. Trước khi vô hiệu hóa, xác định:

- Account được dùng bởi service, job, script hoặc integration nào?
- Có scheduled task, cron, backup agent hoặc monitoring agent phụ thuộc không?
- Có dùng trong recovery, firmware update hoặc support workflow không?
- Credential có được lưu trong secret manager, config file hoặc automation không?
- Account có quyền trên hệ thống khác không?
- Có owner thay thế và phương án truy cập khẩn cấp không?
- Có thể kiểm tra dependency trong staging hoặc maintenance window không?

Không disable account chỉ dựa trên tên hoặc last login. Một service account có thể hoạt động theo chu kỳ dài; cần xem lịch sử và dependency trước khi kết luận không còn dùng.

## 8. Disable, delete, rename và lock khác nhau

| Hành động | Tác động | Lưu ý |
|---|---|---|
| Disable | Ngăn đăng nhập theo cơ chế của nền tảng | Thường có thể khôi phục; kiểm tra session/token hiện tại |
| Delete | Xóa account object | Có thể làm mất ownership, audit mapping hoặc dependency |
| Rename | Đổi tên hiển thị/login | Không làm credential hoặc account hết hiệu lực |
| Lock | Tạm khóa do policy hoặc thất bại đăng nhập | Có thể tự mở khóa hoặc bị reset |
| Expire | Giới hạn thời gian account | Cần kiểm tra cách nền tảng enforce |
| Restrict | Giới hạn protocol, source, role hoặc scope | Có thể cần khi không thể disable |

Rename không phải biện pháp thay thế disable. Một account đổi tên vẫn có thể đăng nhập bằng UID, SID, key hoặc alias cũ. Chọn hành động theo semantics của nền tảng và lưu bằng chứng trạng thái cuối.

## 9. Quy trình disable an toàn

Một quy trình có thể gồm:

1. Xác định account, asset, owner, purpose và môi trường.
2. Xác minh account là default/demo/unused hay system dependency.
3. Kiểm tra log, process, scheduled job và integration đang sử dụng.
4. Xác định credential, session, key và role liên quan.
5. Thử thay đổi trên staging hoặc thiết bị tương đương.
6. Chuẩn bị account quản trị cá nhân hoặc break-glass đã kiểm tra.
7. Disable account theo hướng dẫn của vendor.
8. Revoke session/token/key cũ nếu cần.
9. Kiểm tra login qua mọi protocol và management interface.
10. Kiểm tra service health, backup, monitoring và recovery.
11. Ghi change record, owner, timestamp và evidence.
12. Theo dõi sau thay đổi và đóng exception nếu đã hết nhu cầu.

Thay đổi trên thiết bị quan trọng cần maintenance window, rollback và người chịu trách nhiệm. Không thực hiện thao tác có thể khóa toàn bộ đường quản trị khi chưa có kênh recovery đã xác minh.

## 10. Operating system và endpoint

Hệ điều hành có thể có account built-in, guest, administrator, root, installer hoặc recovery. Chính sách phụ thuộc Windows, Linux, Unix và bản phân phối.

Rà soát:

- Guest account có được disable nếu không cần không?
- Local administrator có được giới hạn và quản lý credential riêng theo thiết bị không?
- Root login qua SSH có bị hạn chế theo policy không?
- Installer/demo account có bị xóa sau provisioning không?
- Local account có được inventory và review không?
- Service account có login interactive không cần thiết không?
- Recovery console và single-user mode có được bảo vệ vật lý không?

Ưu tiên tài khoản quản trị cá nhân hoặc cơ chế privilege elevation được audit. Nếu một account hệ thống cần tồn tại, giới hạn interactive login, source network, permission và cách sử dụng.

## 11. Network device, firewall và appliance

Router, switch, firewall, VPN gateway, NAS, load balancer và appliance thường có account quản trị cài sẵn.

Kiểm soát:

- Đổi credential mặc định trước khi kết nối mạng production.
- Disable account setup/demo nếu vendor cho phép.
- Tạo named admin account riêng cho operator.
- Giới hạn management interface trong management network.
- Bật MFA/AAA hoặc central identity khi hỗ trợ.
- Tắt Telnet/HTTP và protocol quản trị không cần thiết.
- Hạn chế local fallback account và audit việc sử dụng.
- Kiểm tra account được tạo lại sau reset hoặc firmware upgrade.

Một số thiết bị cần local recovery account. Nếu không thể disable, dùng credential riêng cho từng thiết bị, lưu trong vault, hạn chế network, alert mọi lần sử dụng và kiểm tra sau bảo trì.

## 12. Database và middleware

Database, message broker, cache, application server và middleware có thể tạo admin, sample user hoặc account dùng cho cài đặt.

Rà soát:

- Account quản trị mặc định còn active không?
- Sample schema/user và demo database có tồn tại không?
- Anonymous hoặc guest access có được bật không?
- Service account có quyền DBA/admin vượt nhu cầu không?
- Console quản trị có public exposure không?
- Credential có được hardcode trong connection string hoặc script không?
- Replication, backup và monitoring có dùng account mặc định không?

Disable account không cần thiết, đổi credential bắt buộc giữ lại và tách quyền quản trị khỏi quyền ứng dụng. Kiểm tra mọi node/replica và môi trường test có thể kết nối production.

## 13. Cloud account và management plane

Cloud provider có thể tạo account/role/service identity trong quá trình khởi tạo tenant, subscription hoặc managed service. Một số identity là system-managed và không nên xóa thủ công.

Kiểm soát:

- Review root/owner/global administrator identity và cách sử dụng.
- Bật MFA mạnh cho emergency/root identity.
- Dùng named user và role assignment thay vì shared admin.
- Disable demo/trial account hoặc credential cũ khi không còn cần.
- Giới hạn quyền tạo credential, role và federation.
- Theo dõi service principal không owner hoặc không còn consumer.
- Kiểm tra default network credential và bootstrap token.
- Tuân thủ hướng dẫn provider đối với identity do nền tảng quản lý.

Không xóa managed identity hoặc service principal của provider nếu chưa xác minh dependency. Ưu tiên loại bỏ quyền không cần và thu hồi credential/assignment do tổ chức quản lý.

## 14. Container image và virtual machine template

Default account có thể được đưa vào image rồi nhân bản sang nhiều môi trường. Một thay đổi thủ công trên instance không sửa được source image.

Rà soát:

- Image có user/password mẫu hoặc SSH authorized key chung không?
- VM template có local admin hoặc cloud-init credential không?
- Container image có account shell không cần thiết không?
- Build script có tạo account mặc định khi startup không?
- Image cũ còn được triển khai bởi autoscaling hoặc disaster recovery không?
- Secret có nằm trong image layer hoặc build cache không?

Sửa source image và pipeline, rebuild, scan và triển khai lại. Kiểm tra cả image cũ trong registry và cache; chỉ disable account trên instance đang chạy có thể không ngăn nó quay lại khi redeploy.

## 15. Kubernetes và platform service account

Kubernetes có service account mặc định trong namespace và nhiều controller/operator có identity riêng. Không nên xóa account nền tảng một cách tùy tiện; cần kiểm soát quyền và token usage.

Rà soát:

- Default service account có được gán Role/ClusterRole không cần thiết không?
- Pod có tự động mount token khi không cần không?
- Workload có dùng service account riêng không?
- Có service account demo/test còn quyền production không?
- Token projected có TTL và audience phù hợp không?
- Ai có quyền tạo hoặc sửa RoleBinding?
- Operator/controller có quyền cluster-wide ngoài nhu cầu không?

Tạo service account riêng cho workload, tắt automount token khi không cần và giới hạn RBAC. Kiểm tra default account trong từng namespace cùng mọi binding kế thừa.

## 16. SaaS, ứng dụng và tenant

Ứng dụng SaaS có thể tạo administrator đầu tiên, demo user, trial account, support user hoặc integration account.

Kiểm soát:

- Hoàn tất quy trình thiết lập admin đầu tiên và loại bỏ bootstrap access.
- Disable demo/sample account trước khi đưa tenant vào sử dụng.
- Tách named administrator khỏi shared support account.
- Giới hạn integration account theo scope và thời hạn.
- Review guest, external user và vendor account.
- Bật MFA và conditional access cho role đặc quyền.
- Kiểm tra account có thể được tạo lại qua SCIM hoặc invitation.
- Theo dõi đăng nhập của support/vendor identity.

Với SaaS không cho disable built-in owner, bảo vệ bằng MFA, credential unique, session control, alert và quy trình recovery của nhà cung cấp.

## 17. IoT, firmware và thiết bị nhúng

Thiết bị IoT có thể có tài khoản hoặc credential được chia sẻ giữa mọi thiết bị cùng model. Nếu một thiết bị bị lộ, credential chung có thể cho phép truy cập các thiết bị khác.

Biện pháp:

- Thay credential riêng cho từng thiết bị khi onboarding.
- Disable interface/account quản trị không cần thiết.
- Tách management network khỏi user/data network.
- Cập nhật firmware và kiểm tra reset behavior.
- Không để telnet/SSH/web admin public.
- Dùng certificate/device identity khi hỗ trợ.
- Có inventory serial/model/firmware/owner.
- Kiểm tra credential mặc định sau factory reset và RMA.

Nếu vendor không cho thay hoặc disable account, cô lập thiết bị, hạn chế nguồn truy cập, giám sát login và có kế hoạch thay thế theo vòng đời hỗ trợ.

## 18. Service account và non-interactive identity

Một số account mặc định thực chất là service identity. Disable sai có thể làm backup, monitoring, replication hoặc scheduled job ngừng hoạt động.

Kiểm soát:

- Gắn owner và application/service consumer.
- Tách identity theo workload và environment.
- Tắt interactive login nếu không cần.
- Dùng credential ngắn hạn hoặc managed identity khi phù hợp.
- Giới hạn permission và network source.
- Có rotation, expiry và decommission workflow.
- Theo dõi last-used cùng dependency, không chỉ login tương tác.

Không giữ account mặc định chỉ vì “có thể cần sau này”. Nếu cần cho một service cụ thể, chuyển sang identity chuyên dụng với scope và owner rõ.

## 19. Break-glass và emergency account

Break-glass account có thể cần cho trường hợp IdP hoặc quản trị tập trung bị gián đoạn. Nó không phải lý do để giữ mọi default admin account.

Yêu cầu:

- Số lượng tối thiểu và owner được chỉ định.
- Credential riêng, mạnh và lưu trữ theo quy trình bảo vệ.
- MFA hoặc cơ chế xác minh bổ sung nếu nền tảng hỗ trợ.
- Chỉ dùng khi quy trình thường không khả dụng.
- Activation được alert ngay và ghi audit độc lập.
- Có kiểm tra định kỳ và quy trình thay credential.
- Review mọi thao tác sau khi sử dụng.
- Thu hồi session và trả quyền về trạng thái bình thường.

Emergency account phải được kiểm tra hoạt động trước khi cần. Không disable account duy nhất có thể khôi phục management plane nếu chưa có recovery path đã xác minh.

## 20. Named administrator và accountability

Tài khoản quản trị cá nhân giúp gắn hành động với một người hoặc operator cụ thể. Shared default admin làm giảm attribution và khiến credential khó thu hồi chọn lọc.

Thực hành:

- Tạo named account cho từng administrator.
- Gán quyền theo role và scope nhỏ nhất.
- Dùng MFA/strong authentication.
- Dùng JIT/PIM cho elevation khi có thể.
- Không chia sẻ password hoặc private key giữa operator.
- Ghi actor, session, source device và action.
- Thu hồi access khi chuyển nhiệm vụ hoặc nghỉ việc.

Một account chung có thể được giữ trong emergency vault nếu cần, nhưng không dùng làm account làm việc hàng ngày.

## 21. Credential rotation và secret cleanup

Sau khi phát hiện hoặc thay thế default account, cần kiểm tra credential có thể đã được copy sang nơi khác:

- Installer log và deployment artifact.
- Image layer, VM snapshot và backup.
- Config file, environment variable và CI secret.
- SSH authorized key, API key và certificate.
- Password manager, runbook và support ticket.
- Script provisioning và scheduled task.

Rotate credential theo consumer inventory, xác minh consumer đã chuyển rồi revoke giá trị cũ. Nếu credential mặc định được dùng chung trên nhiều thiết bị, thay riêng từng thiết bị để giảm khả năng lặp lại.

## 22. Network restriction và login surface

Khi không thể disable account, có thể giảm khả năng tiếp cận bằng cách giới hạn nơi và cách account được sử dụng.

Biện pháp:

- Chỉ cho phép management access từ jump host hoặc management network.
- Tắt remote login protocol không cần thiết.
- Giới hạn source IP, device posture và time window theo policy.
- Yêu cầu MFA/step-up cho administrative access.
- Giới hạn console/API scope.
- Chặn password login nếu chỉ cần certificate/key authentication.
- Alert mọi lần dùng account fallback hoặc vendor.

Network restriction là lớp bù trừ; không thay credential unique, least privilege và audit. Cần kiểm tra alternate interface hoặc local console không nằm trong policy mạng.

## 23. Automation và configuration as code

Default account có thể được tạo lại bởi installer, bootstrap script, configuration management, IaC hoặc operator.

Kiểm soát:

- Tìm account creation trong script và template.
- Đưa disable/credential rotation vào desired state.
- Policy-as-code chặn image hoặc deployment có account demo.
- Scan source, image và configuration artifact.
- Kiểm tra drift sau deployment và upgrade.
- Giới hạn quyền automation thay đổi account.
- Review exception và expiry.
- Kiểm tra rebuild/recovery có tái tạo account hay không.

Không chỉ sửa thủ công trên production. Sửa nguồn tạo account để lần deploy hoặc restore tiếp theo không bật lại account mặc định.

## 24. Monitoring và detection

Theo dõi:

- Login thành công/thất bại của default hoặc built-in account.
- Account disabled được bật lại.
- Credential hoặc password thay đổi ngoài change window.
- Default account truy cập từ source network mới.
- Account dùng giao thức hoặc thiết bị không thường lệ.
- Service account có interactive login.
- Local admin hoặc group membership thay đổi.
- Factory reset, firmware upgrade hoặc image redeploy.
- Vendor/support account được kích hoạt.

Alert cần có asset, account, source, protocol, time, change reference và owner. Không chỉ cảnh báo failed login; successful login bằng account mặc định có thể là tín hiệu nghiêm trọng hơn.

## 25. Audit và change record

Mọi disable, delete, rename, rotate hoặc exception cần có evidence.

Change record nên gồm:

- Asset, model/version, environment và owner.
- Account name/type, state trước và sau.
- Lý do giữ lại hoặc vô hiệu hóa.
- Dependency đã kiểm tra.
- Credential rotation và session revoke status.
- Approver, operator và timestamp.
- Test kết quả, service health và rollback.
- Exception, expiry và review date nếu chưa thể disable.

Audit log phải được bảo vệ khỏi account đang được thay đổi. Lưu metadata và reference tới secret store; không ghi password hoặc token vào ticket.

## 26. Exception khi không thể disable

Một số hệ thống cần built-in account hoặc không hỗ trợ vô hiệu hóa. Exception phải có kiểm soát thay thế và thời hạn.

Hồ sơ exception cần:

- Lý do kỹ thuật và bằng chứng vendor limitation.
- Account, asset và environment cụ thể.
- Owner và approver.
- Credential unique, rotation và storage.
- Network/protocol restriction.
- MFA hoặc control thay thế.
- Alert cho mọi lần sử dụng.
- Expiry, review date và kế hoạch thay thế.

Không chấp nhận exception vô thời hạn chỉ vì thao tác disable khó. Review sau mỗi firmware/major version và khi vendor cung cấp cơ chế mới.

## 27. Kiểm thử disable default account có phạm vi

Kiểm thử phải xác định asset, account, management interface và thao tác được phép. Dùng thiết bị/instance thử nghiệm hoặc maintenance window đã phê duyệt.

Kế hoạch nên ghi:

- Asset ID, model/version, environment và owner.
- Account và protocol/login path trong scope.
- Dependency và recovery path đã xác minh.
- Disable, restrict hay rotate trong phạm vi được phép.
- Không thử credential mặc định trên thiết bị bên ngoài scope.
- Không lockout production hoặc reset factory ngoài phê duyệt.
- Điều kiện dừng, rollback và contact.
- Evidence xác nhận account không còn hoạt động.

Các bước xác minh:

1. Đối chiếu account với vendor baseline và inventory.
2. Xác minh account type, owner, dependency và state hiện tại.
3. Kiểm tra local/remote/API login path được phép.
4. Thực hiện disable trên sandbox hoặc maintenance window.
5. Xác nhận account bị từ chối qua các protocol liên quan.
6. Kiểm tra named admin, service và break-glass vẫn hoạt động.
7. Kiểm tra application health, backup, monitoring và automation.
8. Kiểm tra credential cũ không còn được dùng trong config hoặc image mới.
9. Reboot/upgrade thử nghiệm để xác nhận account không tự bật lại.
10. Xác minh audit, alert và change record.
11. Sau khắc phục, cập nhật inventory và exception.

Không brute-force password, không thử login hàng loạt vào thiết bị không thuộc scope và không vô hiệu hóa account duy nhất có thể khôi phục hệ thống.

## 28. Ứng phó khi default account bị lạm dụng

Khi phát hiện login bất thường bằng default account, cần xác định account, thiết bị, credential reuse và các tài nguyên liên quan.

Quy trình:

1. Xác định account, asset, source, protocol và thời điểm.
2. Bảo toàn authentication log, config history và network telemetry.
3. Cô lập management interface hoặc disable account theo runbook nếu an toàn.
4. Xác định credential có dùng chung trên thiết bị khác không.
5. Rotate password/key/certificate và revoke session/token.
6. Kiểm tra account mới, group membership, persistence và config change.
7. Kiểm tra workload, firmware, scheduled task và downstream credential.
8. Xác định dữ liệu hoặc hệ thống đã bị truy cập.
9. Khôi phục cấu hình từ nguồn đã xác minh.
10. Kiểm tra break-glass và named admin vẫn hoạt động.
11. Cập nhật inventory, alert và exception.

Không chỉ đổi password trên thiết bị đã bị truy cập nếu cùng credential còn dùng ở các asset khác. Cần xác định phạm vi reuse và xử lý mọi bản sao.

## 29. Inventory cho default account

Inventory cần liên kết account với asset, owner, credential reference, login path và dependency.

| Nhóm trường | Trường gợi ý | Mục đích |
|---|---|---|
| Asset | Asset ID, model, version, environment | Xác định thiết bị/hệ thống |
| Account | Name/UID, type, default source | Xác định account |
| State | Enabled, disabled, locked, expired | Trạng thái hiện tại |
| Privilege | Role, group, scope, admin flag | Đánh giá quyền |
| Login path | Console, SSH, RDP, API, local, remote | Bề mặt đăng nhập |
| Credential | Secret reference, rotation date | Quản lý bí mật |
| Dependency | Service, job, vendor, recovery use | Tránh outage |
| Network | Allowed source, management zone, protocol | Giới hạn truy cập |
| Ownership | Technical owner, business owner, vendor | Trách nhiệm |
| Governance | Change, approver, exception, expiry | Kiểm soát |
| Monitoring | Last used, alert, audit source | Phát hiện |
| Evidence | Last verified, test, review date | Xác minh |

Ví dụ bản ghi:

```yaml
default_account_id: appliance-local-admin-01
asset:
  asset_id: edge-firewall-042
  model: managed-network-appliance
  environment: production
account:
  name: factory-admin
  type: vendor_default_admin
  state: disabled
  privilege: device_administrator
login_surface:
  management_protocols:
    - https-console
  allowed_source: management-network-only
credential:
  status: rotated-before-disable
  secret_reference: vault://network/edge-firewall-042/admin
dependency:
  owner: network-operations
  recovery_account: approved-break-glass
governance:
  change_reference: approved-change-record
  exception: none
verification:
  last_test: recorded-in-evidence
  login_denied: true
```

Các giá trị chỉ minh họa. Không lưu password hoặc token vào inventory; chỉ lưu secret reference, trạng thái rotation và evidence đã mask.

## 30. Ưu tiên rủi ro và chỉ số quản lý

Ưu tiên theo mức độ public exposure, privilege, credential reuse, số lượng asset và khả năng disable an toàn.

| Yếu tố | Câu hỏi đánh giá |
|---|---|
| Exposure | Management interface có thể truy cập từ Internet hoặc user network không? |
| Privilege | Account có quyền admin/root hoặc cấu hình bảo mật không? |
| Credential | Credential mặc định có công khai hoặc dùng chung không? |
| Reuse | Cùng account/secret có trên bao nhiêu asset? |
| Dependency | Có service hoặc recovery path phụ thuộc không? |
| State | Account có active và login được qua protocol nào? |
| Ownership | Có owner và review date không? |
| Detection | Login và re-enable có được alert không? |
| Recovery | Có named admin/break-glass đã kiểm tra không? |
| Lifecycle | Upgrade/reset có bật lại account không? |

Các trường hợp cần ưu tiên cao:

- Account mặc định có quyền admin và management interface public.
- Credential mặc định dùng chung giữa nhiều thiết bị.
- Account không có owner hoặc không có audit login.
- Demo/sample account còn hoạt động trong production.
- Service account có interactive login và quyền rộng.
- Account bị disable nhưng automation có thể bật lại.
- Không có recovery path thay thế trước khi disable.
- Vendor/support account không có expiry hoặc approval.

Chỉ số có thể theo dõi:

| Chỉ số | Ý nghĩa |
|---|---|
| Tỷ lệ asset có default account inventory | Đo coverage |
| Tỷ lệ default/demo account đã disable | Đo remediation |
| Số account mặc định có privilege cao còn active | Theo dõi exposure |
| Số asset dùng chung default credential | Đo credential reuse |
| Tỷ lệ account giữ lại có owner và exception | Đo governance |
| Tỷ lệ named admin có MFA | Đo admin access hardening |
| Số lần default account login thành công | Phát hiện lạm dụng |
| Số account tự bật lại sau upgrade/reset | Phát hiện configuration drift |
| Thời gian disable/rotate sau phát hiện | Đo containment |
| Tỷ lệ test xác minh login bị từ chối | Đo effectiveness |

Mỗi chỉ số cần định nghĩa phạm vi, mẫu số, nguồn dữ liệu và chu kỳ. Không chỉ đếm account đã disable; cần xác minh credential, alternate login path và khả năng account bị tái tạo.

## 31. Ví dụ thực hành: default administrator trên thiết bị mạng

Một firewall chi nhánh được triển khai bằng template của nhà cung cấp. Thiết bị có account quản trị mặc định, password ban đầu được dùng cho nhiều thiết bị cùng model và giao diện quản trị có thể truy cập từ mạng người dùng. Nhóm vận hành đã tạo một named admin account nhưng vẫn giữ factory account để “dự phòng”.

| Quan sát | Rủi ro | Hướng xử lý |
|---|---|---|
| Factory account còn active | Attacker có thể dùng credential phổ biến | Disable theo hướng dẫn vendor |
| Password ban đầu dùng chung | Một lần lộ ảnh hưởng nhiều thiết bị | Rotate riêng từng thiết bị |
| Management UI ở user network | Tăng khả năng tiếp cận | Chuyển vào management network |
| Không có break-glass đã test | Có nguy cơ lockout khi disable | Kiểm tra emergency recovery trước |
| Upgrade có thể khôi phục account | Remediation không bền vững | Kiểm tra template/firmware và alert drift |

Nhóm xác minh named admin, console recovery và break-glass hoạt động; sau đó disable factory account, rotate credential, giới hạn management UI trong management network và thêm alert khi account bị bật lại. Kiểm thử sau reboot/upgrade xác nhận account vẫn disabled và các chức năng vận hành bình thường.

Ví dụ cho thấy disable default account cần đi cùng credential rotation, network restriction, recovery readiness và kiểm tra sau upgrade.

## 32. Sai lầm thường gặp

- **Chỉ đổi password mặc định:** account vẫn tồn tại và có thể bị brute-force hoặc lạm dụng.
- **Chỉ rename account:** UID, key hoặc login path cũ vẫn có thể hoạt động.
- **Disable mọi built-in account:** có thể làm hỏng chức năng hệ thống hoặc recovery.
- **Không kiểm tra dependency:** backup, monitoring hoặc automation bị gián đoạn.
- **Chỉ sửa instance đang chạy:** image/template có thể tạo lại account.
- **Dùng một password mới cho mọi thiết bị:** vẫn tạo credential reuse.
- **Giữ shared admin để tiện vận hành:** mất attribution và khó thu hồi.
- **Không kiểm tra factory reset/upgrade:** account mặc định có thể xuất hiện lại.
- **Coi account disabled là credential đã bị thu hồi:** session/key/token cũ có thể vẫn dùng được.
- **Không inventory vendor/support account:** external access tồn tại ngoài review.
- **Không kiểm tra local console:** network restriction không bảo vệ đường truy cập vật lý.
- **Không có break-glass thay thế:** thao tác disable có thể khóa quản trị.

## 33. Checklist quản lý default account

- [ ] Đã inventory default, demo, sample, bootstrap và vendor account trên asset.
- [ ] Account được phân loại thành default, built-in, service, emergency hoặc vendor.
- [ ] Owner, purpose, privilege và dependency đã được xác minh.
- [ ] Default/demo account không cần thiết được disable hoặc xóa theo vendor guidance.
- [ ] Credential mặc định của account cần giữ đã được rotate riêng.
- [ ] Session, token, key và credential cũ đã được revoke khi cần.
- [ ] Named administrator có owner, MFA và least privilege.
- [ ] Service account không có interactive login nếu không cần.
- [ ] Management interface được giới hạn trong network phù hợp.
- [ ] Cloud, OS, database, appliance, SaaS, container và IoT đã được kiểm tra.
- [ ] Image/template/installer không tái tạo default account.
- [ ] Kubernetes default service account và RBAC được review.
- [ ] Break-glass/recovery path đã được kiểm tra trước khi disable.
- [ ] Vendor/support access có approval, scope, expiry và audit.
- [ ] Exception có owner, compensating control và review date.
- [ ] Monitoring phát hiện login hoặc re-enable bất thường.
- [ ] Audit ghi actor, account, asset, change và kết quả.
- [ ] Kiểm thử xác nhận account không đăng nhập được qua các path liên quan.
- [ ] Reboot, redeploy, reset và upgrade không bật lại account.
- [ ] Incident response bao gồm credential reuse và các asset liên quan.
- [ ] Inventory có evidence, review date và lifecycle status.

Disable default account làm giảm những điểm vào dễ đoán và credential dùng chung trong hệ thống. Khi tổ chức kiểm kê đúng loại account, xác minh dependency, vô hiệu hóa account không cần, rotate credential phải giữ, bảo vệ recovery path và kiểm tra sau mỗi lần triển khai hoặc nâng cấp, bề mặt đăng nhập được thu hẹp mà hoạt động vận hành vẫn có thể truy vết và khôi phục an toàn.
