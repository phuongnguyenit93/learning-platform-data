# Giới hạn của sandbox khi vẫn cấp bí mật hoặc quyền ghi rộng

Sandbox giúp giới hạn những tài nguyên mà một tiến trình hoặc job có thể truy cập. Trong CI/CD, sandbox có thể cô lập mã pull request, test, build hoặc công cụ bên thứ ba khỏi runner host và các workload khác. Tuy nhiên, sandbox không làm cho mã đang chạy trở nên đáng tin. Nếu job vẫn được cấp secret, token có quyền ghi rộng, quyền truy cập cloud hoặc đường mạng ra ngoài, mã độc có thể sử dụng chính những quyền hợp lệ đó ngay bên trong vùng cách ly.

Trong phạm vi **DEVSECOPS_PIPELINE_SECURITY**, cần xem sandbox là một lớp containment trong kiến trúc phòng thủ nhiều lớp. Hiệu quả của nó phụ thuộc vào tài nguyên được đưa vào sandbox, quyền của tiến trình, mount và socket được chia sẻ, network policy, cách xử lý đầu ra và mức cô lập của runner. Một sandbox chặt vẫn có thể làm lộ secret mà tiến trình được phép đọc; một sandbox không có secret vẫn có thể gây hại nếu được cấp token ghi repository hoặc registry. Vì vậy, phải kết hợp cách ly thực thi với đặc quyền tối thiểu, tách job theo mức tin cậy và xác minh mọi đầu ra trước khi dùng trong bước đặc quyền.

## 1. Sandbox bảo vệ điều gì?

Sandbox là môi trường thực thi được cấu hình để giới hạn khả năng truy cập tài nguyên của một tiến trình. Tùy công nghệ, nó có thể dùng namespace, control group, seccomp, policy hệ điều hành, container, máy ảo hoặc microVM. Trong pipeline, mục tiêu thường là:

- Hạn chế tiến trình nhìn thấy filesystem và process của host.
- Giới hạn CPU, bộ nhớ, số process và thời gian chạy.
- Giới hạn quyền hệ điều hành và syscall được phép.
- Tách workspace và trạng thái giữa các job.
- Giới hạn giao tiếp với network hoặc dịch vụ nội bộ.
- Giảm khả năng một job ảnh hưởng đến job khác hoặc runner dùng chung.

Sandbox có thể giảm nguy cơ persistence trên runner, truy cập nhầm file của job khác, lạm dụng quyền host hoặc khai thác một số đường thoát khỏi môi trường thực thi. Mức bảo vệ phụ thuộc cách triển khai. Container thông thường vẫn chia sẻ kernel host; máy ảo hoặc microVM tạo ranh giới khác nhưng vẫn cần cấu hình, cập nhật và giám sát đúng.

Điều sandbox không làm là tự quyết định mã nào được phép đọc secret, gọi API hoặc ghi vào registry. Những quyền đó đến từ credential, mount, network route, identity token và policy mà pipeline cung cấp cho job.

## 2. Vì sao sandbox không thay thế least privilege?

Hãy xét một job chạy mã từ pull request trong container cô lập. Container không nhìn thấy filesystem host, nhưng workflow đã truyền token ghi repository vào biến môi trường. Mã trong container có thể đọc token và gọi API hợp lệ để sửa branch, tạo release hoặc thay đổi workflow. Không cần thoát container để lạm dụng quyền này.

Tương tự, một job có thể bị sandbox giới hạn process và filesystem nhưng vẫn đọc được secret được mount vào workspace, truy cập metadata endpoint hoặc gửi dữ liệu ra internet nếu network egress được mở. Sandbox chỉ giới hạn đường tiếp cận theo cấu hình; nó không thể bảo vệ bí mật khỏi chính tiến trình được phép đọc bí mật đó.

| Cấu hình job | Điều sandbox có thể giảm | Rủi ro vẫn còn nếu job có quyền |
|---|---|---|
| Container cô lập nhưng có token ghi repository | Giảm truy cập host và process khác | Mã độc dùng token qua API để sửa repository hoặc release |
| Sandbox có secret trong environment | Giảm truy cập filesystem ngoài sandbox | Tiến trình đọc environment và gửi secret qua network hoặc output |
| Sandbox có file secret được mount | Giới hạn phần còn lại của filesystem | Tiến trình có quyền đọc mount vẫn đọc được secret |
| Sandbox có quyền ghi registry | Giảm ảnh hưởng lên host | Mã độc publish package hoặc image không được phép |
| Sandbox có OIDC permission | Giảm truy cập host | Mã trong job có thể yêu cầu token và thử đổi lấy credential |
| Sandbox có network egress rộng | Giới hạn process hoặc syscall khác | Dữ liệu vẫn có thể đi ra qua HTTPS, DNS hoặc endpoint được phép |
| Sandbox dùng cache hoặc workspace chung có quyền ghi | Cô lập process trong thời gian job | Dữ liệu đầu ra có thể làm nhiễm bẩn lần chạy sau |

Nguyên tắc cốt lõi: **không cấp cho mã chưa thẩm định một quyền mà hậu quả của việc lạm dụng quyền đó vượt quá phạm vi rủi ro được chấp nhận**, dù mã chạy trong container, VM hay sandbox chuyên dụng.

## 3. Secret được đưa vào sandbox vẫn có thể bị đọc

Secret thường được cung cấp cho job theo một số cách:

- Biến môi trường.
- File cấu hình hoặc file tạm.
- Secret volume hoặc mount chỉ đọc.
- Agent hoặc socket cung cấp credential.
- Token được lấy động từ secret manager hoặc OIDC issuer.
- Credential có sẵn trong cấu hình Git, package manager hoặc công cụ cloud.

Mỗi cách có ưu nhược điểm, nhưng không cách nào che được secret khỏi tiến trình cần sử dụng nó. Nếu script chưa tin cậy chạy trong cùng security context và có quyền đọc biến môi trường hoặc file, script có thể lấy giá trị. Mount chỉ đọc ngăn sửa nội dung file, không ngăn tiến trình đọc file. Che secret trong log chỉ giảm rò rỉ vô tình qua log, không ngăn truyền dữ liệu qua network hoặc API khác.

Một số đường rò rỉ cần đánh giá:

1. Tiến trình đọc environment hoặc file secret được mount.
2. Công cụ con kế thừa environment từ tiến trình cha.
3. Debug output, crash dump hoặc diagnostic bundle chứa dữ liệu xác thực.
4. Secret bị ghi vào artifact, cache, workspace hoặc file cấu hình.
5. Tiến trình gửi secret đến endpoint bên ngoài qua network.
6. Credential được dùng trực tiếp để gọi API mà không cần xuất giá trị ra ngoài.

Vì vậy, với job chạy mã pull request hoặc dependency chưa được thẩm định, cách kiểm soát hiệu quả nhất là không cung cấp secret nhạy cảm cho job đó. Nếu cần truy cập dịch vụ để kiểm thử, dùng dịch vụ giả lập, dữ liệu không nhạy cảm hoặc credential thử nghiệm có scope hẹp và khả năng thu hồi nhanh.

## 4. Token có quyền ghi rộng vẫn nguy hiểm trong sandbox

Token là quyền truy cập có thể được sử dụng qua API. Khi một job có token ghi repository, registry hoặc cloud, sandbox không ngăn được hành động mà token cho phép nếu job có network đến dịch vụ tương ứng.

Ví dụ về quyền ghi cần tách:

| Token/quyền | Hành động có thể bị lạm dụng | Cách giới hạn |
|---|---|---|
| Repository write | Sửa branch, tag, workflow hoặc release | Chỉ cấp cho job publish cần thiết; giới hạn repository và ref |
| Package registry write | Đẩy hoặc thay package/image | Scope theo namespace/package; xác minh digest và provenance |
| Cloud deployment role | Thay đổi workload hoặc tài nguyên môi trường | Role riêng theo environment và resource; yêu cầu approval |
| Signing permission | Ký artifact hoặc attestation | Chỉ cho builder đã xác minh; ký qua dịch vụ/HSM/KMS |
| Secret manager read | Đọc thêm credential khác | Giới hạn secret path và workload identity; không cấp quyền liệt kê toàn kho |
| Infrastructure admin | Sửa policy, network hoặc identity | Không cấp cho job build/test; tách tác vụ quản trị khỏi pipeline thông thường |

Không dùng một token có quyền ghi toàn tổ chức cho nhiều job chỉ vì việc cấu hình thuận tiện. Token nên có thời hạn ngắn, scope hẹp và được cấp đúng lúc cho đúng job. Tuy nhiên, token ngắn hạn vẫn có thể bị lạm dụng trong thời gian hiệu lực nếu mã chưa tin cậy chạy trong job có quyền nhận token.

## 5. Những đường vượt qua ranh giới sandbox trong pipeline

Sandbox có thể bị cấu hình yếu hoặc bị nối với tài nguyên bên ngoài làm mất tác dụng. Các điểm cần kiểm tra gồm:

### 5.1. Mount, volume và workspace dùng chung

Mount host directory, Docker socket, credential directory, SSH agent socket hoặc workspace dùng chung có thể mở đường từ sandbox đến tài nguyên bên ngoài. Volume được đánh dấu read-only ngăn ghi nhưng vẫn cho phép đọc. Volume có quyền ghi có thể cho phép job thay file mà job sau hoặc tiến trình host tin cậy sử dụng.

Chỉ mount các đường dẫn thực sự cần thiết. Không mount thư mục home của runner, thư mục chứa credential, socket quản trị hoặc Docker socket vào job không tin cậy. Dùng workspace riêng cho từng job và loại bỏ dữ liệu sau khi hoàn tất.

### 5.2. Network egress và metadata service

Một sandbox có thể không truy cập host filesystem nhưng vẫn kết nối internet hoặc mạng nội bộ. Nếu có route đến secret manager, cloud metadata service, registry hoặc control plane, mã chạy trong sandbox có thể thử sử dụng các endpoint đó theo quyền của job.

Áp dụng egress policy theo nhu cầu; chặn truy cập metadata endpoint của host/cloud khi job không cần; giới hạn DNS và proxy; không để sandbox không tin cậy truy cập management plane hoặc dịch vụ nội bộ có quyền rộng. Theo dõi request đến domain và địa chỉ không nằm trong luồng build thông thường.

### 5.3. Quyền privileged và capability

Container chạy privileged, có Linux capabilities quá rộng, host PID namespace, host network hoặc quyền truy cập thiết bị có thể làm suy yếu ranh giới cách ly. Các cấu hình như chia sẻ Docker socket hoặc cho phép mount filesystem host đặc biệt nhạy cảm.

Không cấp privileged mode hoặc capability quản trị cho job build/test thông thường. Nếu cần build container image, chọn builder hỗ trợ rootless hoặc kiến trúc tách biệt; đánh giá riêng quyền của daemon/build service và quyền truy cập vào cache.

### 5.4. IPC, process và agent dùng chung

Socket, named pipe, agent, process nền hoặc daemon dùng chung có thể trở thành kênh giao tiếp giữa job và thành phần đặc quyền. Một job có thể yêu cầu agent thực hiện hành động bằng credential của agent mà không cần đọc khóa thô.

Không chia sẻ SSH agent, credential helper hoặc signing agent với job chưa thẩm định. Nếu phải dùng broker, broker cần xác minh danh tính workload và giới hạn thao tác theo policy thay vì chấp nhận mọi request từ runner.

### 5.5. Cache và artifact như kênh truyền giữa các mức tin cậy

Job không tin cậy có thể ghi dữ liệu vào cache hoặc artifact để job sau tải về. Nếu job sau có secret hoặc quyền publish, dữ liệu đó có thể tác động đến bước đặc quyền. Một file thực thi, script hoặc cấu hình bị thay đổi trong cache có thể được chạy ở lần sau.

Phân tách cache theo repository, branch và mức tin cậy; không cho job pull request ghi cache mà job release tin cậy sẽ dùng. Artifact từ job không tin cậy cần được coi là dữ liệu đầu vào, xác minh digest và provenance, rồi mới được promote. Không thực thi nội dung artifact chỉ vì tên hoặc run thành công.

## 6. Container, VM và microVM có mức cô lập khác nhau

Không có một lựa chọn sandbox phù hợp cho mọi workload. Nhóm cần đánh giá threat model, mức độ tin cậy của mã, yêu cầu hiệu năng, khả năng vận hành và quyền cần cấp.

| Cách cô lập | Đặc điểm | Giới hạn cần nhớ |
|---|---|---|
| Container thông thường | Tách process, filesystem và resource bằng cơ chế kernel | Chia sẻ kernel host; cấu hình privileged, mount hoặc capability có thể làm yếu ranh giới |
| Container tăng cường | Có thể thêm seccomp, AppArmor/SELinux, rootless và policy network | Vẫn phụ thuộc kernel và cấu hình; không thay thế việc loại bỏ secret/quyền rộng |
| Sandbox runtime | Dùng runtime trung gian hoặc syscall boundary để tăng cô lập | Tương thích và mức bảo vệ phụ thuộc runtime, cấu hình và loại workload |
| VM | Có guest OS và kernel riêng, ranh giới ảo hóa giữa guest và host | Hypervisor, device emulation, shared folder và agent vẫn cần được bảo vệ |
| MicroVM/ephemeral VM | VM nhẹ, thường khởi tạo và hủy theo job | Cần quản lý image, startup, network, metadata và dữ liệu tồn dư |

VM hoặc microVM thường tạo ranh giới kernel mạnh hơn container chia sẻ kernel, nhưng không biến credential được cấp bên trong thành bí mật đối với tiến trình trong guest. Nếu job có token ghi hoặc secret trong environment, mã độc vẫn có thể sử dụng chúng. Chọn công nghệ cô lập phải đi cùng quyết định về secret, identity và quyền.

## 7. Thiết kế job không tin cậy: sandbox không có secret và quyền ghi

Đối với pull request từ fork, mã do contributor mới hoặc dependency chưa được phê duyệt, job nên được thiết kế để giả định mã có thể thực thi hành động tùy ý trong sandbox.

Các thuộc tính cần có:

- Runner hoặc VM ephemeral, được tạo sạch cho mỗi job.
- Quyền repository chỉ đọc nếu cần checkout source.
- Không có secret phát hành, khóa ký, credential cloud hoặc token ghi.
- Không cấp OIDC permission nếu job không cần danh tính workload.
- Không mount credential, Docker socket, host home hoặc thư mục dùng chung có quyền rộng.
- Network egress giới hạn theo dependency/test service cần thiết.
- Workspace, cache và artifact được phân tách theo mức tin cậy.
- Giới hạn CPU, memory, process, thời gian và dung lượng output.
- Dọn dẹp runner sau job và lưu audit metadata ở hệ thống độc lập.

Ví dụ GitHub Actions minh họa job pull request chỉ có quyền đọc:

~~~yaml
name: untrusted-pr-checks

on:
  pull_request:

permissions:
  contents: read

jobs:
  test:
    runs-on: isolated-ephemeral-runner
    permissions:
      contents: read
    steps:
      - name: Checkout proposed source
        uses: actions/checkout@<reviewed-full-commit-SHA>
        with:
          persist-credentials: false
      - name: Run tests without deployment credentials
        run: ./ci/test.sh
~~~

Tên runner ở đây chỉ là nhãn minh họa. Cấu hình runner thực tế phải bảo đảm ephemeral, cô lập và không có mount hoặc network quyền rộng. YAML không tự tạo sandbox hay egress policy. Các thuộc tính đó cần được thực thi ở hạ tầng runner và nền tảng CI.

## 8. Tách kiểm thử khỏi publish, signing và deploy

Không đặt mã chưa thẩm định và quyền phát hành trong cùng một job chỉ vì job đó chạy trong sandbox. Chia pipeline thành các ranh giới chức năng:

1. **Untrusted validation:** chạy test/lint/static analysis trên mã đề xuất; không có secret và quyền ghi.
2. **Trusted build:** sau khi source được chấp nhận, build bằng builder được quản lý; ghi lại commit và đầu vào.
3. **Artifact verification:** kiểm tra digest, provenance, scan result và policy bằng công cụ độc lập.
4. **Publish/sign:** job riêng có quyền ghi đúng package hoặc yêu cầu dịch vụ ký cho digest đã xác minh.
5. **Deploy:** job có danh tính riêng, environment approval và quyền trên đúng môi trường.

Nếu cần chuyển artifact giữa các job, dùng digest bất biến và xác minh nguồn tạo. Không truyền secret qua artifact hoặc cache. Job có quyền cao nên lấy credential trực tiếp từ secret manager hoặc workload identity sau khi điều kiện policy đạt, thay vì nhận credential từ job trước.

### 8.1. Không cho artifact chưa xác minh đi thẳng vào job đặc quyền

Một artifact được tạo trong sandbox vẫn có thể chứa mã độc. Sandbox chỉ giới hạn môi trường tạo ra artifact; nó không chứng minh artifact an toàn. Job tiêu thụ cần xác minh:

- Repository và workflow nguồn.
- Commit SHA và workflow revision.
- Builder identity và các dependency đầu vào.
- Artifact digest và chữ ký/provenance.
- Kết quả security gate gắn với đúng digest.
- Policy cho phép artifact được publish hoặc deploy.

Khi artifact cần chạy để kiểm thử sâu, thực hiện trong sandbox có quyền tối thiểu. Không chạy artifact chưa xác minh trong job giữ secret hoặc quyền deploy.

## 9. Quy tắc xử lý secret khi buộc phải chạy trong sandbox

Có tình huống job cần secret thử nghiệm để gọi dịch vụ tích hợp. Khi đó, giảm thiểu rủi ro bằng cách:

- Dùng tài khoản và dữ liệu giả lập hoặc môi trường test riêng.
- Tạo credential chuyên dụng với scope hẹp và TTL ngắn.
- Chỉ cho phép truy cập đúng endpoint cần thiết; chặn network đến production và control plane.
- Không dùng secret có thể đọc thêm secret khác.
- Không cấp quyền ghi repository, registry chính thức hoặc production.
- Giới hạn số lần gọi, quota và tài nguyên để giảm tác động nếu bị lạm dụng.
- Thu hồi credential sau job hoặc sau cửa sổ kiểm thử.
- Ghi audit event và kiểm tra việc sử dụng credential.

Nếu secret không thể được giới hạn đủ hẹp hoặc sandbox có đường đến dịch vụ nhạy cảm, không chạy mã chưa thẩm định trong cùng job. Thay bằng mock, service virtualization hoặc một bước tích hợp riêng chạy mã đã được chấp nhận.

## 10. Đánh giá cấu hình sandbox trước khi đưa vào sử dụng

Đánh giá không nên dừng ở việc kiểm tra container có chạy hay VM có khởi động. Cần kiểm tra toàn bộ tài nguyên mà workload có thể quan sát hoặc sử dụng.

| Miền kiểm soát | Câu hỏi đánh giá | Bằng chứng cần có |
|---|---|---|
| Identity | Job có thể yêu cầu token hoặc dùng principal nào? | Permission theo job, trust policy và audit token exchange |
| Secret | Secret nào được truyền hoặc mount? | Danh sách secret reference, scope và consumer |
| Filesystem | Host path, socket hoặc workspace nào được mount? | Mount policy, quyền file và kiểm tra không có credential host |
| Process/kernel | Có privileged mode, capability hoặc namespace chia sẻ không? | Runner profile, security context và runtime policy |
| Network | Có thể truy cập endpoint nào? | Egress rules, DNS/proxy log và danh sách dịch vụ cần thiết |
| Cache/artifact | Job có thể ghi dữ liệu mà job đặc quyền sẽ đọc không? | Cache namespace, artifact provenance và consumer validation |
| Resource | Job có thể gây cạn tài nguyên không? | CPU/memory/PID/time quota và giới hạn dung lượng |
| Lifecycle | Trạng thái còn tồn tại sau job không? | Ephemeral runner evidence, cleanup result và image reset |
| Audit | Có truy vết được run, job, principal và resource không? | Log tập trung, run ID, commit SHA và artifact digest |

Nên kiểm thử bằng các job mô phỏng hành vi không được phép: đọc file host không được mount, truy cập metadata endpoint bị chặn, ghi vào cache của release, yêu cầu token khi không có quyền và gọi API ghi khi chỉ có quyền đọc. Các kiểm tra phải chạy trong môi trường thử nghiệm, không dùng secret hoặc tài nguyên production.

## 11. Phát hiện khi sandbox không còn giới hạn đúng

Các tín hiệu cần theo dõi:

- Job không tin cậy yêu cầu secret, OIDC token hoặc quyền ghi không có trong thiết kế.
- Container hoặc VM cố truy cập host path, socket, metadata service hoặc network nội bộ ngoài nhu cầu.
- Process chạy privileged, thay đổi capability, tạo process nền hoặc sửa runner configuration.
- Cache/artifact từ job không tin cậy được job đặc quyền đọc.
- Job gửi dữ liệu đến domain/IP mới hoặc có lượng egress bất thường.
- Runner không được hủy sau job hoặc workspace còn dữ liệu của lần chạy trước.
- Token được sử dụng sau khi job kết thúc hoặc từ principal/runner khác.
- Artifact digest không khớp với metadata hoặc provenance của lần build.

Kết hợp log của CI provider, runner runtime, network, identity provider, registry và cloud. Log cần ghi run ID, attempt, job ID, runner identity, source SHA, permission, principal, endpoint và artifact digest. Không ghi secret thô hoặc token bearer.

## 12. Ứng phó khi job trong sandbox lạm dụng quyền

Khi phát hiện hoặc nghi ngờ mã trong sandbox đã sử dụng secret/quyền ngoài mục đích:

1. Dừng job và ngăn runner nhận công việc mới; giữ lại metadata cần điều tra.
2. Thu hồi hoặc xoay vòng credential mà job có thể đã đọc; chặn token exchange và session liên quan.
3. Vô hiệu hóa quyền ghi của principal hoặc giới hạn role ở dịch vụ đích.
4. Bảo toàn log, runner image/version, mount, network telemetry, cache và artifact liên quan.
5. Xác định source revision, workflow revision, script, dependency và action đã chạy.
6. Kiểm tra repository, registry, cloud resource và environment xem có thay đổi trái phép không.
7. Loại bỏ cache/artifact có nguy cơ; build lại từ source và builder đã xác minh.
8. Sửa cấu hình sandbox, quyền job, secret scope hoặc egress policy; kiểm thử lại trước khi mở luồng.

Nếu credential đã được đưa vào job, giả định tiến trình có thể đã đọc nó ngay cả khi không thấy secret trong log. Xóa sandbox hoặc container không thu hồi được token đã gửi ra ngoài. Cần revoke ở hệ thống phát hành/nhận và điều tra các hành động có thể thực hiện bằng credential đó.

## 13. Checklist: sandbox có đang được dùng như lớp bảo vệ duy nhất?

- [ ] Job chạy mã chưa thẩm định không nhận secret nhạy cảm.
- [ ] Job không có token ghi rộng hoặc quyền quản trị cloud/registry.
- [ ] OIDC permission chỉ được cấp cho job tin cậy cần federation.
- [ ] Runner ephemeral và được tách theo mức tin cậy.
- [ ] Không mount host home, credential directory, Docker socket hoặc agent đặc quyền.
- [ ] Network egress và truy cập metadata/control plane được giới hạn.
- [ ] Privileged mode và capability không cần thiết bị tắt.
- [ ] Cache, workspace và artifact được tách; dữ liệu từ job không tin cậy được xác minh trước khi dùng.
- [ ] Publish, signing và deploy chạy trong job riêng với principal hẹp.
- [ ] Artifact được xác minh digest, provenance và security gate trước khi phát hành.
- [ ] Có audit log liên kết run, job, principal, resource và artifact.
- [ ] Có quy trình thu hồi credential và xử lý runner khi sandbox bị lạm dụng.

## Kết luận

Sandbox giới hạn môi trường thực thi nhưng không vô hiệu hóa quyền mà pipeline chủ động cung cấp cho tiến trình. Nếu mã chưa thẩm định vẫn đọc được secret, yêu cầu được OIDC token, ghi repository hoặc publish artifact, nó có thể lạm dụng các quyền đó mà không cần thoát sandbox. Vì vậy, sandbox phải đi cùng việc không cấp secret cho job không tin cậy, giới hạn token và role theo job, kiểm soát mount/network/cache, dùng runner ephemeral và tách test khỏi publish, signing cùng deploy. Mọi artifact đi qua ranh giới tin cậy cần được xác minh bằng digest, provenance và policy trước khi được sử dụng ở bước đặc quyền.
