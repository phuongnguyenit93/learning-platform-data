# Developer workstation

Developer workstation là máy tính và môi trường làm việc mà kỹ sư sử dụng để viết mã, review thay đổi, chạy build/test, truy cập source control, package registry, cloud console, CI/CD và các hệ thống nội bộ. Workstation có thể là laptop do tổ chức quản lý, desktop tại văn phòng, máy ảo phát triển, môi trường remote development hoặc thiết bị cá nhân được cho phép theo chính sách.

Trong Development và CI/CD attack surface, developer workstation là tài sản có quyền truy cập đáng kể vào chuỗi cung ứng phần mềm. Máy thường lưu source code, token, SSH key, certificate, session đăng nhập, package cache, dữ liệu thử nghiệm và cấu hình kết nối. Nếu workstation bị malware, infostealer, extension độc hại hoặc người khác chiếm quyền, attacker có thể lấy credential, sửa source trước commit, thay build output, truy cập repository hoặc dùng phiên đăng nhập để vào cloud và CI. Vì vậy, workstation cần được quản lý như một điểm truy cập đặc quyền vào hệ thống phát triển.

Bảo vệ workstation không chỉ là cài antivirus. Cần kiểm kê thiết bị và phần mềm, áp dụng baseline hệ điều hành, kiểm soát quyền admin, bảo vệ danh tính và secret, giới hạn network path, quản lý IDE/extension và package tool, cô lập môi trường build, bảo vệ dữ liệu local, giám sát hoạt động và có quy trình thu hồi quyền khi thiết bị mất hoặc nhân sự rời tổ chức.

## 1. Vị trí của workstation trong chuỗi cung ứng phần mềm

Workstation thường tham gia nhiều bước trước khi mã chạy trong production:

1. Developer xác thực với hệ thống identity và mở repository.
2. IDE hoặc editor đọc source, cấu hình dự án và extension.
3. Package manager tải dependency từ registry hoặc mirror.
4. Developer chạy script, test, container hoặc local service.
5. Thay đổi được commit, ký và push lên source control.
6. Pull request được review và CI chạy build/test.
7. Artifact được phát hành và triển khai qua pipeline.

Workstation có thể nắm giữ quyền đọc source private, tạo branch, phê duyệt thay đổi, truy cập secret development hoặc đăng nhập cloud. Một số kỹ sư còn có quyền production để xử lý sự cố. Nếu máy bị chiếm quyền, attacker có thể sử dụng những quyền hợp lệ này mà không cần khai thác trực tiếp CI server.

Cần mô hình hóa cả luồng dữ liệu và luồng điều khiển. Source code, package, secret và dữ liệu test đi vào máy; commit, artifact, API request và thay đổi cấu hình đi ra. Danh tính của người dùng liên kết workstation với các hệ thống phía sau, vì vậy trust boundary không kết thúc ở thiết bị.

## 2. Threat model và đường tấn công

Các kịch bản cần đánh giá:

- Infostealer lấy cookie, refresh token, SSH key hoặc credential lưu trên máy.
- Extension IDE độc hại đọc source, token hoặc nội dung file đang mở.
- Package độc hại chạy install script trong terminal hoặc IDE task.
- Malware sửa source hoặc build output trước khi commit.
- Attacker dùng session cloud còn hiệu lực để truy cập tài nguyên ngoài quyền làm việc thường ngày.
- Máy bị mất hoặc bị đánh cắp khi ổ đĩa chưa mã hóa.
- Developer vô tình commit file .env, private key hoặc dữ liệu khách hàng.
- Local service bind ra mọi network interface và để lộ dữ liệu hoặc debugger.
- Docker socket hoặc quyền quản trị VM cho phép container vượt ranh giới dự kiến.
- Remote access hoặc SSH agent forwarding làm lộ credential.
- Thiết bị không được vá trở thành điểm vào để di chuyển ngang trong mạng.
- Backup hoặc đồng bộ cá nhân sao chép source và secret ra vùng lưu trữ không được duyệt.

Với mỗi kịch bản, ghi asset, entry point, principal, quyền, dữ liệu, trust boundary, tác động và tín hiệu phát hiện. Đánh giá cả tình huống workstation bị compromise nhưng tài khoản vẫn hợp lệ, vì attacker có thể hành động dưới danh tính của developer.

## 3. Inventory thiết bị và phần mềm

Không thể áp dụng baseline hoặc đánh giá rủi ro nếu tổ chức không biết workstation nào đang được sử dụng và thiết bị đó có quyền gì.

Inventory nên ghi:

| Thuộc tính | Nội dung |
|---|---|
| Device ID | Định danh quản lý, serial hoặc asset tag |
| Owner | Người dùng và nhóm chịu trách nhiệm |
| Device type | Laptop, desktop, VM hoặc remote development host |
| OS/version | Hệ điều hành, edition và build |
| Management | MDM/UEM, endpoint management hoặc trạng thái unmanaged |
| Security posture | Disk encryption, Secure Boot, EDR, firewall và patch status |
| Identity | Tài khoản tổ chức và phương thức đăng nhập |
| Privileges | Local admin, sudo, privileged group |
| Development tools | IDE, SDK, compiler, package manager, container runtime |
| Access | Repository, registry, cloud, CI/CD và môi trường được phép |
| Data | Source, cache, test data và classification |
| Network | VPN, proxy, Wi-Fi và remote access |
| Lifecycle | Ngày cấp, lần review, bảo hành và ngày thu hồi |

Inventory phần mềm cần chú ý IDE, extension, browser, shell, Git client, package manager, SDK, container runtime, VPN, remote access tool và phần mềm đồng bộ file. Phần mềm portable hoặc cài riêng trong user profile cũng có thể tạo endpoint mới mà công cụ quản lý tập trung không nhìn thấy.

## 4. Phân loại workstation và mức độ tin cậy

Không phải workstation nào cũng cần cùng một quyền hoặc cùng baseline. Có thể phân loại theo dữ liệu và quyền truy cập:

- **Standard development:** truy cập repository và môi trường development.
- **Privileged development:** có quyền quản trị repository, registry hoặc cloud account.
- **Production operations:** dùng để vận hành hoặc xử lý sự cố production.
- **Build/release workstation:** tạo hoặc ký artifact phát hành.
- **Remote development host:** môi trường làm việc chạy trên VM hoặc cloud workspace.
- **BYOD/contractor device:** thiết bị cá nhân hoặc thiết bị bên thứ ba theo chính sách riêng.

Tài khoản và thiết bị có quyền cao cần kiểm soát chặt hơn, có thể dùng workstation riêng hoặc privileged access workstation cho thao tác nhạy cảm. Không nên duyệt production admin session trên một máy dùng cho thử nghiệm package, duyệt web tự do và chạy mã không tin cậy nếu có lựa chọn tách biệt.

Ghi rõ thiết bị nào được phép truy cập production, ký release hoặc quản trị identity. Chính sách truy cập có điều kiện nên dựa trên posture thiết bị và danh tính, không chỉ dựa vào việc người dùng đã đăng nhập.

## 5. Baseline hệ điều hành và quản lý bản vá

Hệ điều hành và driver là nền tảng bảo vệ mọi công cụ phát triển. Thiết bị không được vá có thể bị khai thác qua trình duyệt, dịch vụ hệ thống, thư viện, kernel hoặc driver.

Baseline nên quy định:

- Dùng OS còn được nhà cung cấp hỗ trợ.
- Bật cập nhật bảo mật tự động hoặc lịch triển khai có SLA rõ ràng.
- Ưu tiên vá lỗ hổng đang bị khai thác và lỗ hổng có mức độ ảnh hưởng cao.
- Gỡ phần mềm, service và feature không cần thiết.
- Tắt giao thức cũ hoặc không an toàn theo khả năng tương thích.
- Giới hạn cài đặt ứng dụng vào nguồn được phê duyệt.
- Dùng cấu hình firewall và endpoint protection chuẩn.
- Bảo vệ browser, PDF reader, archive utility và công cụ truy cập từ xa.
- Theo dõi phiên bản firmware, BIOS/UEFI và driver.
- Kiểm tra compliance sau khi cập nhật hoặc thay đổi baseline.

Không nên ép cập nhật major OS ngay trên mọi thiết bị nếu chưa kiểm tra tương thích công cụ phát triển. Có thể dùng ring triển khai, nhưng cần deadline và biện pháp bù trừ cho thiết bị chưa vá.

## 6. Tài khoản người dùng và quyền quản trị local

Developer cần quyền cài đặt và debug một số công cụ, nhưng dùng tài khoản local administrator thường trực làm tăng tác động của malware hoặc script độc hại.

Nguyên tắc:

- Dùng tài khoản làm việc chuẩn cho hoạt động hằng ngày.
- Tách tài khoản admin hoặc cơ chế elevation cho thao tác cần đặc quyền.
- Cấp quyền admin tạm thời hoặc just-in-time khi phù hợp.
- Yêu cầu xác thực lại cho thao tác cài driver, thay security setting hoặc truy cập credential store.
- Rà soát local Administrators, sudoers và privileged groups.
- Không chia sẻ mật khẩu admin local giữa các máy.
- Dùng giải pháp quản lý mật khẩu admin riêng theo thiết bị nếu cần.
- Hạn chế service chạy dưới tài khoản có quyền cao.
- Thu hồi quyền khi thay đổi vai trò hoặc thiết bị.
- Audit elevation và thao tác quản trị.

Quyền tạo container hoặc truy cập Docker daemon cũng có thể tương đương quyền rất cao trên host. Không coi việc người dùng không nằm trong local Administrators là đủ nếu họ có quyền điều khiển runtime hoặc VM đặc quyền.

## 7. Identity, SSO và xác thực đa yếu tố

Workstation là nơi developer sử dụng nhiều danh tính: tài khoản hệ điều hành, SSO, source control, registry, cloud, CI và dịch vụ đối tác. Cần quản lý nhất quán và tránh lưu credential dài hạn.

Các biện pháp:

- Dùng identity tổ chức riêng cho công việc.
- Bật MFA, ưu tiên phishing-resistant authentication như passkey hoặc security key cho quyền cao.
- Dùng SSO và conditional access khi có thể.
- Giới hạn session lifetime và refresh token theo risk.
- Yêu cầu device compliance cho truy cập repository, cloud và CI nhạy cảm.
- Tách tài khoản cá nhân khỏi tài khoản công việc trong browser và công cụ phát triển.
- Thu hồi session và refresh token khi thiết bị mất hoặc nghi compromise.
- Không chia sẻ account hoặc dùng API key cá nhân làm credential automation.
- Review quyền group và project định kỳ.
- Dùng tài khoản break-glass có kiểm soát riêng.

MFA giảm nguy cơ chiếm tài khoản nhưng không ngăn infostealer lấy session cookie hoặc token đang hoạt động. Cần bảo vệ browser profile, endpoint và session; với thao tác đặc quyền, dùng re-authentication và approval phù hợp.

## 8. Secure Boot, TPM và mã hóa ổ đĩa

Workstation có thể lưu source code, credential, local database và dữ liệu khách hàng. Nếu thiết bị bị mất, ổ đĩa không mã hóa có thể làm lộ dữ liệu ngay cả khi tài khoản đã khóa.

Cần:

- Bật Secure Boot để xác minh thành phần khởi động theo nền tảng hỗ trợ.
- Dùng TPM hoặc cơ chế bảo vệ phần cứng tương đương.
- Bật full-disk encryption như BitLocker, FileVault hoặc LUKS.
- Lưu recovery key trong hệ thống quản lý được bảo vệ, không cùng túi hoặc file trên máy.
- Giới hạn quyền truy cập recovery key.
- Kiểm tra encryption status và escrow key trong quản lý thiết bị.
- Cấu hình screen lock và yêu cầu xác thực khi resume.
- Xóa dữ liệu an toàn khi thu hồi hoặc tái cấp thiết bị.
- Kiểm thử recovery procedure mà không làm mất dữ liệu người dùng.

Mã hóa ổ đĩa bảo vệ dữ liệu khi thiết bị tắt hoặc khóa theo thiết kế, nhưng không ngăn malware đọc dữ liệu khi user đã đăng nhập. Kết hợp encryption với endpoint protection, access control và session management.

## 9. Endpoint protection và application control

EDR/endpoint protection giúp phát hiện hành vi malware, credential theft, persistence, process injection và hoạt động bất thường. Cấu hình cần được quản lý tập trung và không để developer tùy tiện tắt.

Cần:

- Cài agent EDR được tổ chức phê duyệt và xác minh thiết bị đang gửi telemetry.
- Bật real-time protection và tamper protection nếu nền tảng hỗ trợ.
- Theo dõi malware, suspicious process, persistence và credential access.
- Áp dụng application control hoặc allowlisting cho nhóm thiết bị đặc quyền khi phù hợp.
- Hạn chế macro, unsigned script và binary từ vị trí không tin cậy.
- Bảo vệ agent khỏi bị gỡ hoặc tắt bởi tài khoản thường.
- Quản lý exception có owner, lý do và thời hạn.
- Kiểm tra EDR có bao phủ WSL, VM và container host theo khả năng sản phẩm.
- Đồng bộ alert với quy trình incident response.
- Không loại trừ toàn bộ thư mục source hoặc build vì có thể chứa mã độc.

Một số công cụ phát triển tạo nhiều file, process và binary nên có thể cần exception hẹp. Exception phải dựa trên đường dẫn, signer hoặc hành vi được hiểu rõ; tránh tắt bảo vệ trên toàn bộ workspace.

## 10. Host firewall và network exposure

Workstation thường kết nối mạng văn phòng, VPN, Wi-Fi gia đình, cloud và dịch vụ Internet. Local development server, debugger, database hoặc container port có thể vô tình lắng nghe trên mọi interface.

Cần:

- Bật host firewall với inbound mặc định chặn nếu phù hợp.
- Chỉ cho phép service cần thiết và giới hạn source network.
- Bind local-only service vào loopback khi không cần truy cập từ máy khác.
- Kiểm tra port listener sau khi cài SDK, container hoặc debug tool.
- Tắt file sharing và remote desktop khi không sử dụng.
- Giới hạn discovery và inbound connection trên mạng public.
- Tách Wi-Fi công việc và mạng không tin cậy nếu chính sách yêu cầu.
- Dùng VPN hoặc zero-trust access theo cấu hình tổ chức.
- Hạn chế egress tới endpoint nhạy cảm theo nhóm thiết bị.
- Không tắt firewall để xử lý lỗi kết nối kéo dài.

Ví dụ, một dev server chỉ dùng trên máy cá nhân nên bind vào địa chỉ 127.0.0.1 thay vì 0.0.0.0. Bind mọi interface có thể khiến dịch vụ truy cập được từ LAN hoặc VPN, tùy firewall và route.

## 11. VPN, proxy và remote access

Remote access mở thêm đường vào mạng và tài nguyên nội bộ. VPN client, SSH, RDP, remote desktop, browser-based workspace và bastion cần được kiểm kê như các thành phần của attack surface.

Nguyên tắc:

- Dùng client và gateway được quản lý.
- Xác thực mạnh và gắn session với device posture.
- Giới hạn route và subnet theo nhu cầu.
- Không cho workstation truy cập toàn bộ production network mặc định.
- Dùng bastion hoặc access proxy cho hệ thống quản trị.
- Tắt remote access service khi không cần.
- Bảo vệ SSH key và host key verification.
- Không bật SSH agent forwarding rộng vì remote host có thể sử dụng agent trong thời gian phiên.
- Không lưu mật khẩu remote access trong script hoặc file config không bảo vệ.
- Audit session đặc quyền và thời điểm truy cập.

Nếu dùng remote development, cần xác định source code, extension, terminal process và credential thực sự chạy ở local hay remote host. Remote workspace vẫn cần baseline, patch, identity và network policy riêng.

## 12. Source control và credential của repository

Workstation là nơi tạo commit và tương tác với source control. Credential bị lộ hoặc cấu hình Git sai có thể làm attacker push code, đọc repository private hoặc giả mạo tác giả.

Cần:

- Dùng SSH key hoặc credential helper được quản lý, ưu tiên token ngắn hạn khi hỗ trợ.
- Bảo vệ private key bằng passphrase và OS credential store.
- Không dùng cùng key cho nhiều người hoặc nhiều thiết bị.
- Bật MFA và branch protection ở source control.
- Xác minh host key hoặc TLS certificate của server.
- Review remote URL trước khi push.
- Ký commit/tag nếu tổ chức yêu cầu và quản lý signing key an toàn.
- Không lưu token trong remote URL, shell history hoặc plaintext config.
- Tách credential read-only và write khi phù hợp.
- Thu hồi key/token khi thiết bị mất hoặc nhân sự rời tổ chức.

Ví dụ cấu hình Git remote nên dùng hostname chính thức đã được xác minh. Không chấp nhận cảnh báo host key bằng cách tắt kiểm tra toàn cục; cần xác minh fingerprint từ kênh tin cậy.

## 13. IDE, editor và extension

IDE và editor thường có quyền đọc toàn bộ workspace, gọi shell, truy cập network, chạy task và tương tác với Git. Extension có thể chạy code với quyền của user hoặc IDE process.

Cần:

- Chỉ cài extension từ marketplace hoặc nguồn được phê duyệt.
- Xác minh publisher, package name, quyền và lịch sử cập nhật.
- Giới hạn extension theo allowlist cho nhóm dự án nhạy cảm.
- Gỡ extension không sử dụng và kiểm tra dependency của extension.
- Review auto-update policy và cách pin version nếu cần.
- Hạn chế extension có quyền truy cập token, terminal hoặc workspace nếu không cần.
- Không mở workspace không tin cậy với trust mode cho phép chạy task tự động.
- Review .vscode/tasks.json, launch config, devcontainer và editor settings trước khi chạy.
- Tắt hoặc giới hạn telemetry theo chính sách dữ liệu.
- Không đưa credential vào workspace setting hoặc launch argument.

Workspace trust có thể giúp ngăn task hoặc extension tự động chạy khi mở repository lạ. Tuy nhiên, nó không thay thế review source và extension. File cấu hình dự án có thể chứa command được thực thi khi developer bấm Run hoặc mở task.

## 14. Browser profile và phiên đăng nhập

Browser trên workstation thường giữ session của source control, cloud console, ticketing, documentation, package registry và hệ thống quản trị. Cookie hoặc refresh token bị đánh cắp có thể cho phép attacker sử dụng phiên đã đăng nhập.

Cần:

- Tách browser profile công việc và cá nhân.
- Hạn chế extension browser và quyền đọc site data.
- Dùng password manager được phê duyệt.
- Không lưu credential công việc trong profile cá nhân.
- Bật screen lock và bảo vệ profile theo OS.
- Xóa session trên thiết bị dùng chung.
- Dùng phishing-resistant MFA cho hệ thống đặc quyền.
- Tránh mở link hoặc file không tin cậy trong browser profile có quyền cao.
- Kiểm tra quyền extension và policy sync.
- Thu hồi session khi phát hiện thiết bị compromise.

Không nên cho browser extension không cần thiết đọc dữ liệu trên mọi site. Extension có quyền đọc và thay đổi nội dung trang có thể truy cập dữ liệu sau khi user đăng nhập, kể cả khi không biết mật khẩu.

## 15. Package manager, SDK và dependency trên máy

Developer thường cài package và toolchain trực tiếp trên workstation. Dependency có thể chạy install script hoặc tải binary, vì vậy cấu hình registry và package source cần được chuẩn hóa.

Cần:

- Dùng registry chính thức hoặc mirror được phê duyệt.
- Bảo vệ namespace và mapping package nội bộ.
- Commit lockfile và dùng chế độ locked khi phù hợp.
- Kiểm tra package name, maintainer và origin trước khi thêm dependency quan trọng.
- Cập nhật package manager, SDK và compiler.
- Hạn chế global package hoặc tool không có owner.
- Chạy install script trong môi trường có quyền tối thiểu.
- Không cấp production secret trong lúc cài dependency.
- Kiểm tra checksum, signature hoặc provenance theo khả năng ecosystem.
- Xóa cache hoặc quarantine package khi phát hiện compromise.

Cấu hình trên workstation nên tương thích với CI để tránh việc local build lấy package từ nguồn khác. Tuy vậy, không sao chép token publish production vào cấu hình global chỉ để tiện phát triển.

## 16. Secret management và dữ liệu credential local

Workstation có thể chứa API token, cloud credential, SSH key, certificate, signing key, database password và file .env. Secret local thường bị sao chép qua backup, sync, screenshot, terminal history hoặc log.

Nguyên tắc:

- Ưu tiên SSO, workload identity và credential ngắn hạn.
- Lưu secret trong OS credential store hoặc secret manager.
- Không đặt secret trong source, workspace setting hoặc file được commit.
- Dùng .gitignore và secret scanning như lớp hỗ trợ, không phải biện pháp duy nhất.
- Tách secret development khỏi staging và production.
- Không tải production secret xuống máy nếu không có nhu cầu được duyệt.
- Hạn chế quyền file và thư mục chứa credential.
- Tránh ghi secret vào command line, shell history, debug log hoặc crash dump.
- Xoay vòng credential sau khi nghi ngờ lộ.
- Xóa secret cache khi kết thúc dự án hoặc thu hồi thiết bị.

Ví dụ .gitignore có thể loại trừ file cấu hình local:

~~~gitignore
.env
.env.*
!.env.example
*.pem
*.key
secrets/
.local/
~~~

Đây chỉ là ví dụ; cần điều chỉnh để không loại trừ certificate hoặc fixture hợp lệ của dự án. .gitignore không ngăn file đã được track tiếp tục được commit và không thay thế secret scanning hoặc kiểm soát quyền.

## 17. Shell, terminal và script execution

Shell là công cụ mạnh để chạy build, deploy, quản trị cloud và thay đổi file. Script tải từ Internet hoặc lệnh copy từ issue/chat có thể thực thi với quyền của developer.

Cần:

- Dùng shell và toolchain được quản lý.
- Review script trước khi chạy, nhất là lệnh có quyền admin.
- Xác minh nguồn và checksum của script/binary tải xuống.
- Tránh chạy lệnh từ clipboard hoặc web page mà không hiểu tác động.
- Không pipe nội dung tải từ Internet trực tiếp vào shell trong môi trường đặc quyền.
- Dùng execution policy và script signing theo nền tảng khi phù hợp.
- Bật logging/audit phù hợp mà không ghi secret.
- Hạn chế quyền của terminal process.
- Tách profile shell công việc và cá nhân nếu cần.
- Xác minh working directory và target trước lệnh xóa, reset hoặc overwrite.

Lệnh có thể ảnh hưởng nhiều repository hoặc cloud resource dù được chạy từ workstation. Với thao tác phá hủy, cần xem lại target, environment và phạm vi trước khi thực thi; dùng plan/dry-run khi công cụ hỗ trợ.

## 18. Container, VM, WSL và local development environment

Container, VM và WSL giúp tái tạo môi trường nhưng cũng tạo thêm ranh giới và dịch vụ. Cần xác định host nào điều khiển guest, nơi lưu image/volume và credential nào được mount.

Cần:

- Cập nhật container runtime, VM software và WSL.
- Không mount Docker socket vào container không tin cậy.
- Hạn chế privileged container, host network và host path.
- Không mount toàn bộ home directory hoặc SSH directory nếu không cần.
- Dùng image từ registry được phê duyệt và pin digest.
- Không đưa secret vào image layer hoặc build argument dễ lưu lại.
- Giới hạn port publish và bind local-only khi phù hợp.
- Tách volume dữ liệu nhạy cảm khỏi workspace chia sẻ.
- Cấu hình network giữa host và guest theo nhu cầu.
- Kiểm tra VM snapshot, shared clipboard, shared folder và guest integration.

Docker daemon hoặc container runtime có thể có quyền cao trên host. Người có quyền điều khiển daemon thường có khả năng truy cập filesystem hoặc process của host tùy cấu hình. Cần coi quyền runtime là một quyền đặc biệt, không chỉ là quyền chạy ứng dụng.

## 19. Local service, database và debugger

Developer có thể chạy web server, database, message broker, cache, debugger hoặc admin UI trên workstation. Những dịch vụ này có thể chứa dữ liệu test và không được thiết kế để public exposure.

Cần:

- Inventory port và process đang listen.
- Bind service vào loopback nếu chỉ cần truy cập local.
- Bật authentication cho database, broker và admin UI.
- Không dùng default password hoặc anonymous access.
- Giới hạn firewall source và port.
- Tắt debugger remote hoặc chỉ bind vào interface được bảo vệ.
- Không expose development server qua tunnel công khai nếu chưa có approval.
- Dùng dữ liệu test giả hoặc đã được làm sạch.
- Cập nhật local service và image.
- Xóa dữ liệu, volume và credential khi kết thúc dự án.

Localhost không phải ranh giới tuyệt đối nếu browser, plugin, process khác hoặc malware trên cùng máy có thể gửi request. Service nhạy cảm vẫn cần authentication và CSRF protection nếu có HTTP interface.

## 20. Dữ liệu development và test

Workstation có thể chứa bản sao database, file khách hàng, production log hoặc dữ liệu dùng để tái hiện sự cố. Dữ liệu thật trên máy developer làm tăng số điểm có thể truy cập và khó kiểm soát retention.

Cần:

- Ưu tiên synthetic hoặc masked data.
- Chỉ cấp production data khi có mục đích và approval cụ thể.
- Giảm field và record theo nhu cầu debug.
- Mã hóa file và database local.
- Không đồng bộ dữ liệu nhạy cảm sang personal cloud hoặc removable media.
- Giới hạn quyền truy cập thư mục và backup.
- Xác định retention và xóa dữ liệu sau khi hoàn thành công việc.
- Không đưa dữ liệu thật vào test fixture, screenshot hoặc bug report.
- Redact PII, token và payment data trước khi chia sẻ.
- Ghi nhận nguồn, owner và classification của dataset.

Masking cần bảo toàn đặc tính cần kiểm thử nhưng không thể khôi phục danh tính thực tế. Với dữ liệu có cấu trúc liên kết nhiều bảng, cần dùng phương pháp nhất quán để tránh tái nhận diện qua join hoặc quasi-identifier.

## 21. File sync, backup và removable media

File sync và backup giúp phục hồi source, nhưng có thể sao chép credential và dữ liệu ra nhiều nơi. Removable media có thể bị mất hoặc dùng để đưa malware vào workstation.

Cần:

- Dùng backup/sync được tổ chức phê duyệt.
- Mã hóa dữ liệu backup và giới hạn người có quyền restore.
- Không đồng bộ thư mục secret, credential store hoặc dữ liệu nhạy cảm ngoài policy.
- Kiểm soát USB storage và thiết bị ngoại vi theo risk.
- Quét removable media trước khi sử dụng.
- Không dùng USB không rõ nguồn gốc.
- Có quy trình báo mất thiết bị và xóa từ xa nếu hỗ trợ.
- Kiểm tra retention và deletion của backup.
- Bảo vệ recovery key độc lập.
- Xác minh restore không đưa malware hoặc file cấu hình cũ trở lại.

Không coi cloud sync cá nhân là backup được quản lý. Khi thiết bị bị compromise, attacker có thể truy cập thư mục đã đồng bộ hoặc dùng token sync để tải thêm dữ liệu.

## 22. Build, signing và artifact trên workstation

Một số quy trình cho phép developer build artifact hoặc ký package trực tiếp trên workstation. Đây là điểm rủi ro vì máy có thể không có cùng kiểm soát như CI runner.

Cần:

- Ưu tiên build release trong CI runner được quản lý.
- Không lưu production signing key trên workstation thông thường.
- Dùng remote signing service hoặc HSM/KMS khi phù hợp.
- Nếu ký local là bắt buộc, bảo vệ key bằng hardware-backed storage và approval.
- Gắn artifact với source commit, toolchain và build evidence.
- Kiểm tra artifact digest trước khi publish.
- Không dùng binary build local thay cho artifact đã qua pipeline nếu policy không cho phép.
- Tách quyền phát triển khỏi quyền release.
- Audit signing và publish operation.
- Xác minh nguồn artifact trong quá trình promotion.

Build trên workstation có thể hữu ích cho development, nhưng release artifact cần nguồn gốc có thể truy xuất và kiểm chứng. Một máy developer bị compromise không nên có khả năng âm thầm phát hành artifact được tin cậy.

## 23. Physical security và môi trường làm việc

Workstation có thể bị truy cập trực tiếp khi để không khóa, làm việc tại nơi công cộng hoặc dùng chung thiết bị. Physical access có thể giúp attacker lấy dữ liệu, cắm thiết bị hoặc khởi động từ môi trường khác nếu boot protection yếu.

Cần:

- Khóa màn hình tự động khi không sử dụng.
- Không để thiết bị không giám sát ở nơi công cộng.
- Bảo vệ laptop khi di chuyển và lưu trữ.
- Không để recovery key hoặc mật khẩu cùng thiết bị.
- Dùng privacy screen ở môi trường có dữ liệu nhạy cảm nếu phù hợp.
- Không cắm thiết bị USB không rõ nguồn.
- Bảo vệ BIOS/UEFI setting và boot order.
- Báo mất thiết bị ngay để revoke session và remote wipe nếu có thể.
- Tuân thủ quy định về làm việc từ xa và khu vực hạn chế.
- Không dùng tài khoản admin chung khi hỗ trợ kỹ thuật.

Remote wipe có giới hạn nếu máy đang offline hoặc ổ đĩa chưa được quản lý. Mã hóa ổ đĩa và khả năng thu hồi identity là lớp bảo vệ quan trọng ngay cả khi xóa từ xa chưa thực hiện được.

## 24. Monitoring và audit workstation

Telemetry từ workstation giúp phát hiện credential theft, process bất thường, cài phần mềm trái phép và truy cập hệ thống ngoài hành vi thường lệ.

Các tín hiệu nên theo dõi:

- EDR bị tắt, mất heartbeat hoặc tamper event.
- Local admin group thay đổi.
- Cài extension, driver hoặc remote access tool mới.
- Process truy cập credential store, browser profile hoặc SSH key bất thường.
- Token hoặc credential dùng từ thiết bị/địa chỉ không quen thuộc.
- Push code hoặc publish package ngoài lịch và workflow.
- Kết nối tới endpoint registry, cloud hoặc domain không được duyệt.
- Local service mới mở port hoặc bind vào mọi interface.
- Disk encryption, Secure Boot hoặc firewall bị tắt.
- Thiết bị lâu không patch hoặc không còn compliance.
- Dữ liệu lớn được copy sang USB hoặc cloud sync ngoài policy.

Audit nên ghi device ID, user, process, action, destination, timestamp và kết quả. Không thu thập nội dung cá nhân vượt quá mục đích bảo mật và chính sách quyền riêng tư. Phân biệt telemetry bảo mật với giám sát hiệu suất và giới hạn quyền truy cập dữ liệu telemetry.

## 25. Onboarding, thay đổi vai trò và offboarding

Workstation security là vòng đời liên tục. Quyền và phần mềm cần thay đổi khi nhân sự tham gia, đổi nhóm, chuyển dự án hoặc rời tổ chức.

**Onboarding:**

- Cấp thiết bị từ nguồn được quản lý và enroll vào MDM/UEM.
- Áp dụng baseline OS, encryption, EDR và firewall.
- Cấp identity và quyền theo vai trò.
- Cài IDE, SDK và extension được phê duyệt.
- Cấu hình registry, source control và secret manager.
- Hướng dẫn xử lý dữ liệu, credential và báo cáo sự cố.
- Xác minh compliance trước khi truy cập hệ thống nhạy cảm.

**Role change:**

- Review repository, cloud, registry và production access.
- Thu hồi quyền không còn cần.
- Xóa credential, clone hoặc dataset không còn thuộc phạm vi.
- Cập nhật group, device policy và privileged access.

**Offboarding:**

- Thu hồi SSO session, refresh token, SSH key, API token và certificate.
- Disable account và xóa quyền repository/cloud/CI.
- Thu hồi quyền remote access và VPN.
- Thu hồi hoặc xóa dữ liệu theo policy.
- Thu hồi thiết bị, kiểm tra asset và thực hiện wipe/reimage.
- Bảo toàn dữ liệu công việc cần bàn giao theo quy trình.
- Xác nhận credential không còn trong backup, cache hoặc automation.

Không chỉ disable tài khoản chính rồi kết luận offboarding hoàn tất. Token, SSH key, cloud credential và session có thể còn hiệu lực ở hệ thống khác.

## 26. Kiểm thử baseline workstation

Kiểm thử nên xác minh cấu hình thực tế và đường truy cập, không chỉ kiểm tra policy đã được khai báo.

Các nhóm kiểm tra:

1. **Inventory:** thiết bị và phần mềm xuất hiện trong hệ thống quản lý.
2. **Patch:** OS, browser, IDE, SDK và driver còn được hỗ trợ.
3. **Privilege:** tài khoản hằng ngày không có local admin không cần thiết.
4. **Disk protection:** encryption, Secure Boot và recovery key escrow hoạt động.
5. **Endpoint protection:** EDR hoạt động và gửi telemetry.
6. **Firewall:** inbound rule và local listener đúng baseline.
7. **Identity:** MFA, SSO, device compliance và session revocation được áp dụng.
8. **Source control:** credential an toàn, host verification và branch protection.
9. **IDE:** extension allowlist, workspace trust và task execution được kiểm soát.
10. **Secrets:** secret scan, credential store và file permission được kiểm tra.
11. **Containers/VM:** daemon, mount, network và privileged mode bị giới hạn.
12. **Local services:** database, debugger và dev server không public ngoài ý muốn.
13. **Data handling:** dữ liệu test đã được mask và local retention rõ ràng.
14. **Remote access:** VPN, SSH, RDP và proxy theo policy.
15. **Incident readiness:** có thể khóa session, revoke credential và isolate device.
16. **Recovery:** có thể restore dữ liệu công việc mà không khôi phục secret hoặc malware.

Kết quả cần ghi device class, baseline version, thời điểm, control pass/fail và exception. Với workstation đặc quyền, kiểm tra định kỳ và continuous compliance nên chặt hơn.

## 27. Incident response khi workstation bị compromise hoặc thất lạc

Khi nghi workstation bị malware, mất thiết bị hoặc credential bị lộ, cần xử lý cả endpoint lẫn danh tính có thể truy cập từ đó.

Quy trình tham khảo:

1. Xác định device ID, user, thời điểm, network và dấu hiệu ban đầu.
2. Cô lập thiết bị khỏi mạng theo playbook nhưng bảo toàn bằng chứng cần thiết.
3. Thu hồi session, refresh token, SSH key, API token và certificate có nguy cơ.
4. Kiểm tra source control, registry, cloud, CI và remote access audit.
5. Xác định repository, package, artifact, dữ liệu test và secret có thể đã bị truy cập.
6. Kiểm tra commit, branch, release và build có dấu hiệu thay đổi trái phép.
7. Rotate credential bị lộ và kiểm tra token reuse.
8. Bảo toàn disk image, EDR telemetry và log theo quy trình điều tra.
9. Reimage hoặc thay thiết bị từ baseline đáng tin cậy khi cần.
10. Khôi phục source và dữ liệu từ nguồn đã xác minh; không phục hồi secret cũ một cách tự động.
11. Cấp lại quyền theo least privilege sau khi posture đạt yêu cầu.
12. Cập nhật detection, baseline và đào tạo theo nguyên nhân sự cố.

Không chỉ chạy antivirus rồi cho máy trở lại truy cập production. Nếu attacker đã lấy token hoặc SSH key, credential có thể tiếp tục bị sử dụng từ một thiết bị khác. Cần revoke và kiểm tra hoạt động sau thời điểm compromise.

## 28. Chỉ số quản lý workstation security

Có thể theo dõi:

- **Tỷ lệ workstation có inventory và owner:** đo độ bao phủ tài sản.
- **Tỷ lệ thiết bị compliant với baseline:** gồm OS, encryption, EDR và firewall.
- **Tỷ lệ thiết bị có full-disk encryption và Secure Boot:** bảo vệ dữ liệu khi mất máy.
- **Số workstation có local admin thường trực:** theo dõi đặc quyền.
- **Tỷ lệ thiết bị được vá trong SLA:** đo mức độ cập nhật.
- **Tỷ lệ EDR heartbeat khỏe mạnh:** đo coverage phát hiện.
- **Tỷ lệ workstation đặc quyền dùng phishing-resistant MFA:** giảm account takeover.
- **Số extension hoặc ứng dụng ngoài allowlist:** theo dõi software exposure.
- **Số secret được phát hiện trong workspace hoặc commit:** đo hygiene và rò rỉ.
- **Số local service mở port ngoài baseline:** theo dõi network exposure.
- **Thời gian revoke credential sau mất máy/incident:** đo phản ứng.
- **Tỷ lệ offboarding hoàn tất credential/device checklist:** giảm quyền tồn dư.

Không dùng một điểm compliance tổng hợp để che giấu control quan trọng bị lỗi. Một thiết bị có EDR nhưng không mã hóa ổ đĩa hoặc có quyền admin quá rộng vẫn có thể là rủi ro cao.

## 29. Sai lầm thường gặp

- **Coi workstation là thiết bị cá nhân thông thường:** bỏ qua quyền truy cập source, cloud và CI.
- **Dùng local admin hằng ngày:** tăng tác động của malware và script.
- **Chỉ bật MFA:** bỏ qua token theft và session hijacking.
- **Không mã hóa ổ đĩa:** dữ liệu có thể bị đọc khi thiết bị mất.
- **Cài extension tùy ý:** mở rộng quyền đọc source và session.
- **Dùng chung SSH key hoặc API token:** khó truy vết và thu hồi.
- **Để production secret trên máy:** tăng phạm vi khi workstation bị compromise.
- **Mở dev server trên mọi interface:** tạo dịch vụ có thể truy cập từ mạng khác.
- **Mount Docker socket hoặc host path rộng:** mở đường kiểm soát host.
- **Tin .gitignore là đủ:** file đã track hoặc secret trong lịch sử vẫn tồn tại.
- **Cài package không kiểm tra nguồn:** có thể chạy script độc hại.
- **Dùng cloud sync cá nhân:** sao chép source và dữ liệu ra ngoài kiểm soát.
- **Không audit extension và software change:** bỏ sót thay đổi tạo entry point mới.
- **Chỉ disable account khi offboarding:** credential và session khác vẫn còn hiệu lực.
- **Cho máy trở lại sau khi quét malware:** không đánh giá token và key đã bị lấy.
- **Dùng workstation thông thường để ký release:** làm yếu trust của artifact.

## 30. Checklist thực hành

Khi thiết kế hoặc rà soát Developer workstation, hãy kiểm tra:

- [ ] Mọi workstation, VM và remote development host có owner và inventory không?
- [ ] OS, firmware, browser, IDE và SDK còn được hỗ trợ và vá theo SLA không?
- [ ] Baseline hệ điều hành, firewall và application control được quản lý tập trung không?
- [ ] Tài khoản hằng ngày không có local admin hoặc sudo rộng không cần thiết không?
- [ ] MFA/SSO, device posture và session revocation được áp dụng không?
- [ ] Secure Boot, TPM và full-disk encryption được bật và kiểm tra không?
- [ ] Recovery key được lưu độc lập và có quy trình khôi phục không?
- [ ] EDR hoạt động, có tamper protection và telemetry không?
- [ ] VPN, proxy, SSH, RDP và remote access chỉ mở theo nhu cầu không?
- [ ] Host firewall chặn inbound không cần thiết và local service bind đúng interface không?
- [ ] Source control credential, SSH key và signing key được bảo vệ riêng không?
- [ ] IDE/editor extension có nguồn, publisher và allowlist rõ ràng không?
- [ ] Workspace task, devcontainer và script của repository được review trước khi chạy không?
- [ ] Package manager dùng registry chuẩn, lockfile và kiểm tra package origin không?
- [ ] Secret được lấy từ secret manager, có scope/expiry và không nằm trong source/log không?
- [ ] Shell script và binary tải về được xác minh trước khi thực thi không?
- [ ] Container/VM/WSL không có privileged mount, socket hoặc network vượt nhu cầu không?
- [ ] Database, debugger và dev server local có authentication và giới hạn exposure không?
- [ ] Dữ liệu development/test được synthetic hoặc masked và có retention không?
- [ ] Backup/sync/removable media được mã hóa và theo policy không?
- [ ] Build release và signing được thực hiện trong môi trường được kiểm soát không?
- [ ] Có audit cho privilege elevation, extension/software change và truy cập nhạy cảm không?
- [ ] Có quy trình onboarding, role change, offboarding và device disposal không?
- [ ] Có playbook cô lập thiết bị, revoke session/key và kiểm tra hoạt động sau compromise không?

Developer workstation là điểm nối giữa con người, source code, dependency, credential và hệ thống phát hành. Khi thiết bị được kiểm kê, baseline được áp dụng, quyền admin được giới hạn, danh tính và secret được bảo vệ, extension và công cụ được kiểm soát, network exposure được thu hẹp, dữ liệu local được quản lý và credential có thể thu hồi nhanh, tổ chức sẽ giảm nguy cơ workstation bị chiếm dụng để xâm nhập repository, CI/CD, cloud hoặc chuỗi cung ứng phần mềm.
