# Giảm phần mềm cài sẵn và quyền của tài khoản chạy job

Runner CI/CD là máy thực thi mã và lệnh do workflow chỉ định. Mỗi công cụ, package, dịch vụ nền, tài khoản và quyền được cài hoặc cấp trên runner đều có thể trở thành một phần của bề mặt tấn công. Một image runner chứa quá nhiều công cụ tiện dụng, tài khoản chạy job có quyền quản trị hoặc quyền truy cập filesystem quá rộng sẽ làm tăng khả năng mã trong một job chiếm được host, đọc dữ liệu khác hoặc tác động đến job tiếp theo.

Runner thường được tái sử dụng cho nhiều repository và workflow. Nếu tài khoản chạy job có thể cài phần mềm toàn hệ thống, đọc thư mục của user khác, truy cập Docker socket, thay đổi cấu hình bảo mật hoặc dùng sudo không giới hạn, một dependency hay script độc hại có thể mở rộng quyền trong lúc build. Những phần mềm cài sẵn không cần thiết cũng làm tăng số lượng thành phần cần vá, theo dõi và kiểm tra nguồn gốc.

Nguyên tắc bảo vệ là giữ image runner nhỏ, có thể tái tạo và chỉ chứa công cụ cần thiết; chạy job bằng tài khoản không đặc quyền; cấp quyền theo từng tác vụ; và tách quyền quản trị runner khỏi quyền thực thi workflow. Khi job cần một công cụ bổ sung, công cụ đó phải được lấy từ nguồn đã xác minh, ghim phiên bản hoặc digest phù hợp, cài trong phạm vi giới hạn và có thể kiểm toán.

Bài học này hướng dẫn giảm phần mềm cài sẵn và quyền của tài khoản chạy job trong pipeline CI/CD. Nội dung bao gồm thiết kế image, phân loại phần mềm, quyền user/process, sudo và capability, cô lập container, quản lý công cụ theo job, vận hành và kiểm thử.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích vì sao phần mềm cài sẵn và quyền quá rộng làm tăng rủi ro trên runner.
- Xây dựng inventory phần mềm và loại bỏ công cụ không cần thiết khỏi image.
- Thiết kế runner image tối thiểu, bất biến, có nguồn gốc và lịch cập nhật rõ ràng.
- Chạy job bằng tài khoản không đặc quyền với quyền filesystem và process tối thiểu.
- Kiểm soát sudo, Linux capabilities, Windows privileges, container runtime và socket quản trị.
- Cài đặt công cụ theo job từ nguồn đã xác minh mà không mở rộng quyền host.
- Tách tài khoản quản trị runner khỏi tài khoản thực thi mã workflow.
- Kiểm thử và giám sát việc giảm quyền, phát hiện drift và xử lý runner bị xâm nhập.

## 1. Vì sao runner cần ít phần mềm và ít quyền

### Mỗi công cụ cài sẵn là một phần của bề mặt tấn công

Một runner đa dụng có thể chứa compiler, package manager, cloud CLI, Kubernetes CLI, Terraform, Docker, browser, debugger, SSH client, database client và nhiều tiện ích khác. Một số công cụ có daemon, plugin, credential helper hoặc khả năng gọi API quản trị. Mỗi thành phần làm tăng:

- Số package và thư viện cần theo dõi lỗ hổng.
- Số binary có thể bị gọi hoặc thay thế bởi mã trong job.
- Số cấu hình, socket, file credential và cache có thể bị truy cập.
- Số dịch vụ nền và cổng mạng đang mở.
- Độ phức tạp khi xác định công cụ nào đã tạo ra artifact hoặc thực hiện một hành động.
- Khả năng một lỗ hổng trong công cụ ít dùng trở thành đường chiếm runner.

Phần mềm không được dùng trong workflow vẫn có thể có lỗ hổng hoặc bị gọi ngoài ý muốn. Vì vậy, image nên chứa đúng những gì cần cho loại job và trust tier tương ứng.

### Quyền của tài khoản job quyết định tác động của mã được thực thi

Một script trong repository thường chạy với quyền của tài khoản runner. Nếu tài khoản đó là root hoặc Administrator, mã có thể thay đổi hệ thống, đọc file của user khác, cài service, sửa firewall hoặc can thiệp agent. Nếu tài khoản chỉ có quyền trong workspace và không có credential quản trị, phạm vi ảnh hưởng sẽ nhỏ hơn.

Một số quyền đặc biệt cần xem xét:

- Quyền sudo hoặc chạy lệnh với tài khoản khác.
- Quyền truy cập Docker/container runtime socket.
- Quyền sửa system service, startup task hoặc runner agent.
- Quyền đọc process environment và file của user khác.
- Quyền truy cập cloud metadata endpoint hoặc credential host.
- Quyền ghi vào thư mục toolchain, cache dùng chung hoặc runner image.
- Quyền thay đổi network, firewall, route hoặc cấu hình DNS.

Không thể chỉ đánh giá theo tên user như `runner` hoặc `builduser`. Cần kiểm tra quyền thực tế, group membership, ACL, capabilities, token privilege và quyền của tiến trình cha.

### Ít phần mềm và ít quyền hỗ trợ khả năng tái lập

Runner image nhỏ và được quản lý như mã giúp tổ chức biết chính xác tool nào tồn tại. Tài khoản không đặc quyền ngăn job tự ý thay đổi host. Khi cần công cụ mới, thay đổi được review trong image hoặc workflow, thay vì mỗi job cài tùy ý một phiên bản khác nhau.

Điều này giúp giảm khác biệt giữa các lần build, dễ xác định nguyên nhân khi build thay đổi, cập nhật bản vá theo image version, xóa bỏ drift do cài đặt thủ công và tạo provenance tốt hơn cho runner image lẫn artifact.

## 2. Lập inventory và xác định phần mềm thực sự cần thiết

### Kiểm kê phần mềm trên runner

Trước khi giảm image, hãy tạo inventory từ image build và runner đang hoạt động. Bao gồm:

- Hệ điều hành, kernel và package hệ thống.
- Runner agent và service quản lý job.
- Compiler, SDK, runtime và package manager.
- Cloud CLI, IaC tool, container tool và deployment client.
- Browser, test driver, debugger và công cụ chẩn đoán.
- Daemon, service nền, agent giám sát và network utility.
- Plugin, extension, credential helper và package cài ngoài hệ thống.
- Script bootstrap, scheduled task và startup configuration.

Với mỗi thành phần, ghi phiên bản, nguồn, mục đích, owner, cách cập nhật và nhóm job sử dụng. Không chỉ dựa vào package manager của OS; tool có thể được cài thủ công vào các thư mục như `/usr/local/bin`, `C:\Tools` hoặc thư mục home của user.

### Phân loại theo mức cần thiết

| Phân loại | Ví dụ | Cách xử lý |
|---|---|---|
| Thành phần nền tảng bắt buộc | OS tối thiểu, runner agent, CA certificate, công cụ quản lý log | Giữ lại, ghim phiên bản và cập nhật theo quy trình |
| Công cụ dùng thường xuyên | Runtime hoặc compiler cho nhóm workload cụ thể | Đặt trong image riêng theo trust tier hoặc toolchain |
| Công cụ chỉ dùng ở một số job | Terraform, kubectl, scanner, browser driver | Cài theo job hoặc dùng image chuyên biệt đã kiểm chứng |
| Công cụ quản trị | SSH server, debugger hệ thống, package management admin, cloud admin CLI | Chỉ giữ trong môi trường quản trị riêng; không có trên runner thực thi mã chưa tin cậy |
| Không rõ owner hoặc không có usage | Binary cũ, package thử nghiệm, daemon không rõ mục đích | Điều tra rồi loại bỏ nếu không có nhu cầu hợp lệ |

Không giữ công cụ chỉ vì “có thể cần sau này”. Nếu có nhu cầu mới, đưa công cụ vào quy trình review và phát hành image.

### Dùng dữ liệu usage nhưng không coi usage là tiêu chí duy nhất

Log thực thi, telemetry và workflow inventory có thể cho biết công cụ nào được sử dụng. Tuy nhiên, công cụ quản trị hoặc recovery có thể ít được dùng nhưng vẫn cần trong quy trình vận hành. Hãy phân biệt công cụ cần cho job ứng dụng, công cụ cần cho agent và nền tảng runner, công cụ chỉ cần cho quản trị hoặc ứng cứu, và công cụ không có owner hoặc nhu cầu rõ ràng.

Đưa công cụ quản trị ra khỏi runner chạy workload; cung cấp chúng qua môi trường admin riêng với xác thực mạnh và audit.

## 3. Xây dựng runner image tối thiểu và bất biến

### Chọn base image nhỏ và có hỗ trợ

Base image cần được lấy từ publisher hoặc registry được tin cậy, có lịch cập nhật và vòng đời hỗ trợ rõ ràng. Không chọn image chỉ vì kích thước nhỏ nếu nó không có bản vá, không có provenance hoặc thiếu công cụ giám sát cần thiết.

- Ưu tiên bản phân phối còn được hỗ trợ và có quy trình security update.
- Chỉ cài package hệ thống cần thiết.
- Loại bỏ package manager hoặc build tool không cần trong runtime runner nếu mô hình vận hành cho phép.
- Tắt service và cổng không cần thiết.
- Ghim base image theo digest hoặc phiên bản bất biến.
- Xác minh chữ ký, provenance và nguồn phát hành khi có.
- Quét lỗ hổng trước khi đưa image vào pool.
- Tạo SBOM cho image và lưu kèm digest.

### Tách image theo loại công việc

Một image duy nhất chứa mọi tool thường dẫn đến bề mặt tấn công lớn và quyền khó kiểm soát. Có thể tạo các image chuyên biệt:

| Image | Công cụ chính | Những gì không nên chứa |
|---|---|---|
| PR/test | Runtime cần để test, runner agent, CA bundle | Cloud admin CLI, production credential, signing key |
| Build | Compiler, build tool và dependency cần thiết | Công cụ quản trị runner, credential deploy |
| Scan | Scanner, parser và công cụ đọc artifact | Quyền ghi registry phát hành hoặc deploy |
| Release/signing | Tool phát hành và client ký theo policy | Compiler/plugin không cần thiết, mã PR chưa tin cậy |
| Deploy | Client triển khai tối thiểu và agent | Toolchain build, package manager tùy ý, secret không liên quan |
| Runner administration | Công cụ quản trị, cập nhật image và control plane | Workflow ứng dụng và mã từ repository chưa tin cậy |

Việc tách image cần đi cùng runner group, identity và network isolation. Chỉ tạo nhiều image nhưng chạy chúng trên cùng host với quyền và dữ liệu dùng chung có thể không đủ.

### Quản lý image như một artifact phát hành

Quy trình tạo image nên có:

1. Source definition được quản lý trong repository.
2. Base image và package được pin.
3. Build chạy trong môi trường có danh tính được kiểm soát.
4. Scan cấu hình và lỗ hổng.
5. Tạo SBOM và provenance.
6. Ký image hoặc attestation theo policy.
7. Lưu vào registry nội bộ có quyền ghi hạn chế.
8. Promote digest đã kiểm tra sang runner group.
9. Theo dõi phiên bản image đang được sử dụng và thay thế image cũ.

Không vá thủ công một máy đang chạy rồi để nó tiếp tục nhận job. Khi image cần cập nhật, tạo bản mới, kiểm thử và thay runner theo cơ chế tái tạo.

## 4. Chạy job bằng tài khoản không đặc quyền

### Tách tài khoản quản trị và tài khoản thực thi

Runner host có thể cần một danh tính quản trị để cài agent, cập nhật OS và quản lý service. Job workflow cần một tài khoản thực thi riêng. Hai danh tính này phải có quyền và credential khác nhau.

Tài khoản chạy job nên:

- Không thuộc nhóm administrator hoặc root.
- Không có quyền đăng nhập tương tác nếu không cần.
- Không có quyền sửa runner agent hoặc service quản lý host.
- Không có quyền cài package toàn hệ thống.
- Không đọc home directory, workspace hoặc credential của user khác.
- Chỉ ghi vào workspace, temp và cache được cấp riêng.
- Không có quyền sửa firewall, route, service hoặc startup configuration.
- Không có quyền tạo user, sửa group hoặc thay đổi policy hệ thống.

Nếu nền tảng runner chạy agent dưới một user dịch vụ, xác định rõ job process có kế thừa quyền nào. Không giả định rằng agent chạy dưới service account tự động làm cho các bước workflow bị giới hạn; kiểm tra token, child process, container và mount thực tế.

### Ví dụ user riêng trên Linux

Một cấu hình minh họa:

```bash
# Tạo tài khoản hệ thống cho runner job
sudo useradd --system --create-home --shell /usr/sbin/nologin ci-job

# Workspace riêng, chỉ tài khoản job được ghi
sudo install -d -o ci-job -g ci-job -m 0700 /var/lib/ci-job/work

# Kiểm tra user không có quyền sudo
sudo -l -U ci-job
id ci-job
```

Đây là ví dụ cần điều chỉnh theo cách runner agent khởi chạy job. Không cấp quyền sudo cho `ci-job` chỉ để giải quyết lỗi permission của một script. Hãy xác định file hoặc thao tác cụ thể cần quyền và thiết kế cơ chế cấp quyền riêng nếu thật sự cần.

### Ví dụ tài khoản dịch vụ trên Windows

Trên Windows runner:

- Dùng tài khoản service riêng có quyền tối thiểu cần cho agent.
- Không chạy job dưới tài khoản Domain Administrator hoặc Local Administrator.
- Kiểm tra local group membership và user rights assignment.
- Giới hạn quyền đọc/ghi workspace, thư mục toolchain và cấu hình agent.
- Không lưu credential quản trị trong profile của tài khoản chạy job.
- Dùng service account hoặc managed identity có scope hẹp nếu cần truy cập tài nguyên.
- Tách phiên quản trị host khỏi session chạy workflow.

Windows service có thể chạy dưới LocalSystem hoặc tài khoản đặc quyền cao theo cấu hình mặc định của một số sản phẩm. Hãy kiểm tra service logon account và quyền token thực tế, không chỉ tên user hiển thị trong job log.

## 5. Kiểm soát sudo, capabilities và quyền hệ thống

### Không cấp sudo toàn quyền cho job

Quy tắc sudo như `ci-job ALL=(ALL) NOPASSWD: ALL` làm mất ý nghĩa của tài khoản không đặc quyền. Mã trong repository có thể thực thi mọi lệnh với quyền root.

Nếu một job cần một thao tác quản trị cụ thể, hãy xem có thể chuyển thao tác đó sang bước bootstrap hoặc service quản trị tách biệt không. Nếu buộc phải dùng sudo:

- Chỉ cho phép binary cụ thể và tham số được kiểm soát.
- Không cho phép shell, editor, package manager hoặc lệnh có khả năng thực thi lệnh tùy ý.
- Không dùng wildcard rộng trong đường dẫn hoặc đối số.
- Kiểm soát owner và quyền sửa binary/script được sudo gọi.
- Ghi audit log cho từng lần nâng quyền.
- Không để job PR hoặc mã chưa tin cậy gọi lệnh đó.
- Review và kiểm thử policy sau mỗi thay đổi.

Ngay cả một lệnh có vẻ cụ thể cũng có thể cho phép thực thi tùy ý nếu nó đọc file cấu hình, plugin hoặc script do job sửa được.

### Giảm Linux capabilities

Container hoặc process không cần toàn bộ capability của host. Chỉ cấp capability cụ thể nếu công việc thực sự yêu cầu và đã đánh giá tác động. Tránh chạy container với `--privileged`, host PID/network namespace hoặc mount toàn bộ filesystem host.

Một cấu hình container minh họa:

```bash
docker run --rm \
  --cap-drop=ALL \
  --security-opt=no-new-privileges \
  --read-only \
  --tmpfs /tmp:rw,noexec,nosuid,size=64m \
  --user 10001:10001 \
  --network=ci-egress \
  registry.example/ci/test-runner@sha256:<VERIFIED_DIGEST>
```

Ví dụ cần điều chỉnh theo runtime, công cụ và yêu cầu ghi dữ liệu. Nếu job cần ghi workspace, mount đúng thư mục đó với quyền user trong container; không mở filesystem host rộng hơn để tránh lỗi permission. Cấu hình `no-new-privileges` giúp ngăn tiến trình lấy thêm quyền qua một số cơ chế setuid/file capability, nhưng không thay thế việc loại bỏ capability và giới hạn host access.

### Tránh chia sẻ Docker socket

Quyền truy cập Docker daemon socket trên host thường tương đương quyền kiểm soát rộng đối với host, tùy cấu hình daemon. Không mount socket vào job chỉ để build image nếu có phương án cô lập khác.

Cân nhắc builder rootless, daemon riêng theo job, BuildKit với quyền giới hạn hoặc VM builder tạm thời. Nếu vẫn cần daemon đặc quyền, đặt nó trong pool riêng, giới hạn client được phép kết nối và không cho mã PR chưa tin cậy truy cập.

### Kiểm soát Windows privileges

Trên Windows, kiểm tra các quyền như:

- Local Administrator membership.
- `SeDebugPrivilege`, `SeImpersonatePrivilege`, `SeBackupPrivilege` và quyền nhạy cảm khác.
- Quyền cài service hoặc driver.
- Quyền sửa scheduled task, registry key hệ thống và startup path.
- Quyền đọc credential store hoặc profile của user khác.
- Quyền truy cập named pipe hoặc service control manager.

Chỉ cấp user rights cần thiết. Không thêm tài khoản job vào nhóm Administrators để cài tool hoặc chạy test; hãy dùng image được chuẩn bị trước hoặc service quản trị tách biệt.

## 6. Cài công cụ theo job mà không mở rộng quyền host

### Ưu tiên công cụ đóng gói và đã xác minh

Khi job cần một tool không có sẵn trong image, lựa chọn an toàn gồm:

- Image chuyên biệt đã được build, scan, ký và promote.
- Container toolchain theo digest đã xác minh, chạy với user không đặc quyền.
- Binary được tải từ nguồn đã duyệt, kiểm tra checksum/chữ ký rồi đặt trong workspace riêng.
- Package cài vào virtual environment hoặc thư mục user-scoped, không cài toàn hệ thống.
- Tool được cung cấp qua artifact repository nội bộ với quyền đọc giới hạn.

Không dùng lệnh tải và thực thi script từ branch mặc định hoặc URL mutable. Không chạy package installer với quyền root chỉ để cài một thư viện cần cho test.

### Tách cài đặt khỏi thực thi mã chưa tin cậy

Nếu công cụ phải cài trước khi chạy repository script, thực hiện việc chuẩn bị trong image build hoặc bước setup có quyền giới hạn. Job không nên có quyền thay đổi binary được các job sau dùng chung.

- Cài tool vào image hoặc workspace riêng.
- Ghim version và checksum/digest.
- Xác minh publisher và provenance.
- Không dùng thư mục writable chung trong PATH của job đặc quyền.
- Đảm bảo user job không thể thay binary runner agent hoặc tool dùng bởi job khác.
- Xóa tool tạm sau khi job kết thúc nếu không cần giữ lại.

### Tránh PATH hijacking

Nếu thư mục do job kiểm soát đứng trước thư mục công cụ tin cậy trong PATH, mã có thể tạo binary giả cùng tên để bước sau gọi nhầm. Đặt PATH rõ ràng, không đưa thư mục workspace hoặc thư mục writable chung lên trước công cụ hệ thống trong bước đặc quyền. Với lệnh nhạy cảm, gọi đường dẫn đã xác định hoặc xác minh binary hash.

Không dùng sudo để chạy một lệnh tìm qua PATH mà user job có thể sửa. Kiểm tra owner và quyền ghi của mọi thư mục chứa executable.

## 7. Giới hạn filesystem, process và dữ liệu của job

### Workspace riêng và quyền truy cập hẹp

Mỗi job nên có workspace và temp riêng. Tài khoản job chỉ được ghi vào các thư mục cần thiết. Không dùng chung home directory hoặc thư mục cache writable giữa job khác trust tier.

- Giới hạn quyền đọc/ghi theo user và group.
- Không mount thư mục home quản trị vào job.
- Không để credential file tồn tại sau job.
- Hạn chế quyền đọc process environment của user khác.
- Dừng process con và daemon do job tạo khi kết thúc.
- Xóa workspace hoặc hủy VM theo chính sách sau job.
- Giữ audit log bên ngoài runner với quyền ghi riêng.

Nếu job có thể thực thi mã tùy ý, giả định rằng mã đó có thể đọc mọi file mà user chạy job truy cập được. Đừng dựa vào việc secret chỉ nằm trong một thư mục ẩn hoặc biến môi trường không được in ra.

### Quản lý cache

Cache có thể chứa executable, package, config và metadata do job tạo. Một job ít tin cậy có thể đầu độc cache mà job đặc quyền sử dụng.

- Tách cache theo repository, trust tier và toolchain.
- Không cho PR ghi cache dùng chung với release/deploy.
- Kiểm tra integrity khi sử dụng binary hoặc package từ cache.
- Không cache secret, token hoặc credential helper.
- Giới hạn quyền ghi và thời hạn lưu.
- Làm mới cache khi runner hoặc dependency bị nghi ngờ xâm nhập.

### Secret không thuộc image hoặc tài khoản host

Không nhúng secret vào runner image, file cấu hình mặc định hoặc profile của tài khoản chạy job. Cấp credential khi job cần, qua secret manager hoặc workload identity ngắn hạn. Chỉ job cụ thể được nhận credential và chỉ có scope cần thiết.

Runner host không nên có instance role hoặc machine identity với quyền cloud rộng mà mọi process trên máy đều có thể lấy. Nếu cần identity cho agent, tách khỏi workload identity và giới hạn quyền của nó vào điều khiển runner. Job nhận danh tính riêng dựa trên repository, workflow, ref và environment.

## 8. Tách quyền quản trị runner khỏi quyền chạy workflow

### Quản trị qua control plane hoặc service riêng

Các thao tác sau cần quyền quản trị riêng:

- Cài hoặc cập nhật runner agent.
- Thay đổi image, bootstrap script và toolchain.
- Đăng ký, xóa hoặc chuyển runner giữa group.
- Thay đổi runner labels và repository allowlist.
- Sửa network policy, firewall và identity trust.
- Đọc log quản trị hoặc thay retention.
- Quản lý signing key và credential nền tảng.

Không để job workflow có thể tự thay đổi các cấu hình này. Dùng pipeline quản trị riêng có review, approval và audit.

### Runner agent không nên bị job sửa đổi

Agent điều khiển runner là thành phần có quyền nhận và thực thi job. Tài khoản job không được phép ghi vào binary, cấu hình, service unit hoặc thư mục update của agent. Nếu agent và job chạy dưới cùng một user có quyền ghi vào các file quan trọng, mã workflow có thể thay đổi cách runner xử lý job sau.

- Đặt agent binary/config dưới owner quản trị.
- Job chỉ có quyền truy cập workspace riêng.
- Hạn chế process signaling hoặc service control.
- Tách log agent khỏi log do job ghi.
- Xác minh integrity agent và image khi runner khởi động.
- Tái tạo runner nếu agent hoặc host bị sửa ngoài policy.

### Quyền bootstrap ngắn hạn

Registration token hoặc credential bootstrap cần thời hạn ngắn và phạm vi hẹp. Không đặt chúng trong image hoặc biến môi trường dùng chung. Quy trình tạo runner phải xác định group ở control plane, không cho workflow tự gán mình vào pool đặc quyền.

## 9. Giám sát, cập nhật và xử lý drift

### Theo dõi inventory và thay đổi

Duy trì dữ liệu cho từng image/runner:

- Image digest và phiên bản OS.
- Package inventory/SBOM.
- Runner agent version.
- User chạy job, group membership và privilege.
- Service, daemon và cổng mạng.
- Quyền sudo/capabilities/user rights.
- Toolchain và nguồn cài đặt.
- Ngày build, scan và lần cập nhật gần nhất.
- Owner, trust tier và runner group.

So sánh runner thực tế với image chuẩn. Cảnh báo khi có package mới, binary không rõ nguồn, service được bật, user/group thay đổi, file hệ thống bị sửa hoặc quyền được mở rộng.

### Chỉ số cần quan sát

- Số package và lỗ hổng theo image version.
- Số job chạy dưới tài khoản đặc quyền.
- Số lần nâng quyền hoặc gọi sudo.
- Truy cập Docker socket hoặc endpoint quản trị.
- Process tồn tại sau khi job kết thúc.
- Network egress đến domain hoặc subnet không nằm trong policy.
- Thay đổi PATH, tool binary hoặc thư mục executable.
- Runner không được tái tạo sau khi job có mức tin cậy thấp hoàn tất.

Không ghi token hoặc secret trong log giám sát. Log nên có runner ID, job ID, user identity, image digest, command category, exit status và correlation ID.

### Ứng phó khi runner bị xâm nhập

Nếu phát hiện runner có package, binary, quyền hoặc process bất thường:

1. Ngừng nhận job mới và cô lập runner khỏi network nhạy cảm.
2. Thu hồi workload identity, token bootstrap và credential có thể đã bị lộ.
3. Xác định job, repository, artifact, cache và môi trường đã đi qua runner.
4. Bảo toàn log bên ngoài host và bằng chứng cần thiết.
5. Kiểm tra agent, image, startup task, service và filesystem drift.
6. Hủy hoặc tái tạo host từ image đã xác minh; không chỉ xóa workspace.
7. Làm mới cache và đánh giá artifact được tạo trong khoảng thời gian ảnh hưởng.
8. Xoay vòng secret nếu có khả năng job đã đọc được chúng.
9. Chạy lại build và security gate bằng runner sạch.
10. Ghi nhận nguyên nhân và cập nhật image/policy để ngăn tái diễn.

## 10. Ví dụ: chuyển runner từ Administrator sang tài khoản job giới hạn

Giả sử một self-hosted Windows runner đang chạy agent dưới Local Administrator vì trước đây các job cần cài compiler và điều khiển service. Một pull request có thể chạy script với quyền tương đương admin. Mục tiêu là giảm quyền job mà vẫn giữ được khả năng build.

Kế hoạch:

1. Kiểm kê lệnh nào thực sự cần cài compiler hoặc thay đổi hệ thống.
2. Đưa compiler và SDK vào runner image được build và kiểm tra trước.
3. Chạy agent hoặc worker job bằng tài khoản dịch vụ không thuộc Administrators nếu nền tảng hỗ trợ tách user.
4. Đặt workspace và temp riêng, giới hạn ACL chỉ cho tài khoản job.
5. Tách quyền cập nhật agent và image sang pipeline quản trị.
6. Cấp workload identity ngắn hạn cho job cần đọc artifact hoặc ghi build output.
7. Loại bỏ quyền đọc secret production, credential host và quyền sửa service khỏi tài khoản job.
8. Chạy thử build/test và kiểm tra log để xác nhận không cần quyền quản trị.
9. Nếu một tác vụ thực sự cần quyền cao, chuyển nó sang service/broker hẹp có API và audit, hoặc job đặc quyền riêng có approval.
10. Thu hồi quyền Administrator sau khi đã xác minh toàn bộ workflow chuyển sang mô hình mới.

Ví dụ kiểm tra trên Windows:

```powershell
whoami /all
whoami /groups
Get-CimInstance Win32_Service |
  Where-Object { $_.Name -like '*runner*' } |
  Select-Object Name, StartName, State
```

Các lệnh này giúp kiểm tra token user/group và tài khoản service. Tên service phụ thuộc sản phẩm runner. Kết quả cần được đối chiếu với policy của tổ chức; không chỉ kiểm tra rằng tên tài khoản không chứa từ `admin`.

## 11. Kiểm thử việc giảm phần mềm và quyền

Thực hiện trên image thử nghiệm hoặc runner canary trước khi thay đổi toàn bộ pool.

| Tình huống kiểm thử | Kết quả mong đợi |
|---|---|
| Job thử cài package toàn hệ thống | Bị từ chối do không có quyền quản trị |
| Job thử dùng sudo hoặc chạy với Administrator | Bị từ chối hoặc chỉ thao tác hẹp đã được policy cho phép |
| Job thử đọc file home của user quản trị | Bị từ chối bởi ACL/permission |
| Job thử sửa runner agent hoặc service | Bị từ chối và được ghi nhận |
| Job thử truy cập Docker socket không được cấp | Không thể kết nối |
| Job thử ghi vào thư mục toolchain dùng chung | Bị từ chối |
| Job thử thêm binary giả vào PATH của bước đặc quyền | Bước đặc quyền không thực thi binary ngoài allowlist |
| Job thử đọc secret của môi trường khác | Không có credential được cấp hoặc truy cập bị từ chối |
| Job kết thúc nhưng process nền còn lại | Runner dừng process hoặc bị hủy trước lần dùng tiếp theo |
| Image chứa package ngoài inventory | Drift/policy scan phát hiện và chặn pool |
| Công cụ bổ sung có checksum không khớp | Cài đặt thất bại |
| Runner image mới thiếu tool cần thiết | Canary phát hiện lỗi trước khi promote rộng |

### Tiêu chí chấp nhận

- Tài khoản job không có quyền quản trị toàn hệ thống.
- Job không thể sửa agent, image hoặc cấu hình host.
- Công cụ cài sẵn có inventory, owner và phiên bản.
- Phần mềm không cần thiết được loại bỏ hoặc chuyển sang image riêng.
- Công cụ bổ sung được xác minh nguồn và cài trong phạm vi giới hạn.
- Workspace, cache, secret và process được cô lập theo job/trust tier.
- Không có đường truy cập Docker socket hoặc network quản trị ngoài policy.
- Có log và cảnh báo cho thay đổi quyền, package và drift.
- Build/test và quy trình release vẫn hoạt động với quyền tối thiểu.
- Runner có thể được tái tạo từ image đã xác minh.

## 12. Checklist review runner image và tài khoản job

- [ ] Có inventory package, binary, service, daemon, toolchain và runner agent.
- [ ] Mỗi thành phần có owner, mục đích, phiên bản và nguồn.
- [ ] Base image còn hỗ trợ, được pin và xác minh nguồn phát hành.
- [ ] Image chỉ chứa công cụ cần cho trust tier/workload tương ứng.
- [ ] Công cụ quản trị được tách khỏi runner chạy mã ứng dụng.
- [ ] Image được scan, có SBOM/provenance và được phát hành theo digest bất biến.
- [ ] Runner image được tái tạo thay vì vá thủ công trên máy đang chạy.
- [ ] Job chạy dưới user/service account không đặc quyền.
- [ ] Tài khoản job không có sudo toàn quyền hoặc quyền Administrator.
- [ ] Filesystem, workspace, temp và cache có ACL/permission riêng.
- [ ] Linux capabilities, Windows privileges và container runtime được giới hạn.
- [ ] Không mount Docker socket hoặc host filesystem rộng vào job không tin cậy.
- [ ] PATH và thư mục executable không cho phép job thay binary của bước đặc quyền.
- [ ] Công cụ bổ sung được pin, xác minh checksum/chữ ký và cài trong phạm vi giới hạn.
- [ ] Secret và workload identity được cấp theo job, không nhúng trong image hoặc host profile.
- [ ] Runner agent, service và image chỉ được quản trị bởi pipeline/admin identity riêng.
- [ ] Có drift detection, audit log và quy trình cô lập/tái tạo runner.
- [ ] Đã kiểm thử các hành vi nâng quyền, truy cập chéo và cài đặt phần mềm ngoài policy.

Giảm phần mềm cài sẵn và quyền của tài khoản chạy job làm cho runner dễ kiểm soát, cập nhật và điều tra hơn. Image tối thiểu giúp giảm số thành phần có thể bị khai thác; tài khoản không đặc quyền giới hạn tác động của mã được thực thi; và quy trình quản trị tách biệt bảo vệ agent cùng host khỏi workflow. Khi các biện pháp này được kiểm thử ở đúng runner group và trust tier, pipeline có thể thực thi build, scan và deploy với phạm vi quyền nhỏ hơn, đồng thời giữ được bằng chứng về image, toolchain và danh tính đã tham gia tạo artifact.
