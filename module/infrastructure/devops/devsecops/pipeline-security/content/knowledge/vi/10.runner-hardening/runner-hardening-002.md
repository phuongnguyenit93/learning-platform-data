# Máy chạy tạm thời và máy chạy dùng lại qua nhiều job

## Vì sao vòng đời runner là một ranh giới bảo mật

Runner là máy hoặc môi trường thực thi các job CI/CD. Nó tải mã nguồn, cài dependency, chạy script build/test/scan, xử lý secret, tạo artifact và đôi khi gọi registry hoặc môi trường triển khai. Bất kỳ mã nào được chạy trong job đều có thể tác động đến những tài nguyên mà runner truy cập được: filesystem, process, network, credential, socket, cache và dịch vụ nội bộ.

Rủi ro không kết thúc khi job báo thành công. Một runner dùng lại có thể giữ file tạm, process nền, credential, Docker layer, cache, workspace hoặc cấu hình đã bị thay đổi từ job trước. Job tiếp theo có thể chạy dưới tài khoản khác nhưng vẫn chia sẻ kernel, host, agent service, network và thư mục dùng chung. Nếu job trước chạy mã không tin cậy, dữ liệu hoặc quyền còn sót lại có thể vượt qua ranh giới giữa hai lần chạy.

Trong phạm vi **DEVSECOPS_PIPELINE_SECURITY**, hardening runner cần kiểm soát cả cấu hình máy lẫn vòng đời của nó. Cần xác định khi nào dùng runner tạm thời, khi nào có thể dùng runner lâu dài, cách cô lập job, thu hồi danh tính, dọn trạng thái và chứng minh rằng môi trường sạch trước khi nhận workload mới. Một runner được gọi là ephemeral chỉ có ý nghĩa khi máy hoặc môi trường thực thi thực sự bị hủy sau một job và credential liên quan được thu hồi.

Sau bài học này, người đọc có thể:

- Phân biệt runner tạm thời với runner dùng lại và đánh giá phạm vi ảnh hưởng của từng mô hình.
- Nhận diện trạng thái tồn dư giữa các job: workspace, process, credential, cache, container, socket và cấu hình host.
- Chọn mức cô lập phù hợp với mã không tin cậy, build nội bộ, release và deployment.
- Thiết kế vòng đời tạo, đăng ký, cấp quyền, thu hồi và hủy runner.
- Hardening host, image, agent, container, network và quyền hệ điều hành.
- Quản lý cache và artifact mà không làm mất ranh giới tin cậy.
- Xây dựng kiểm tra xác nhận runner sạch, giám sát bất thường và quy trình ứng phó khi runner bị xâm nhập.

## 1. Runner thực thi mã trong một miền quyền cụ thể

Runner có thể là máy ảo do nhà cung cấp CI quản lý, máy ảo tự quản lý, máy vật lý, container, Kubernetes pod hoặc một agent cài trên máy chủ. Dù hình thức khác nhau, runner luôn có một miền quyền gồm:

- Danh tính runner/agent dùng để kết nối với control plane.
- Tài khoản hệ điều hành chạy job và quyền truy cập filesystem.
- Token hoặc credential được job nhận từ CI platform, secret manager hay cloud identity provider.
- Network route, DNS, proxy và quyền truy cập endpoint nội bộ.
- Runtime và công cụ như shell, compiler, package manager, container engine, browser hoặc scanner.
- Workspace, temporary directory, home directory, cache và dữ liệu giữa các job.
- Quyền điều khiển host, container runtime, Kubernetes API hoặc dịch vụ lân cận.

Không có một kiểu runner an toàn cho mọi workload. Job kiểm thử mã từ pull request công khai cần mức tin cậy thấp. Job phát hành package cần danh tính có quyền ghi registry. Job triển khai production cần quyền cloud giới hạn, approval và artifact đã xác minh. Nếu các job này dùng chung host hoặc credential, ranh giới quyền sẽ bị làm mờ.

Hãy mô tả runner bằng ba câu hỏi:

1. **Ai có thể khiến runner chạy mã?** Contributor, maintainer, scheduler, release manager hay một dịch vụ webhook?
2. **Runner có thể truy cập những gì?** Repository, secret, registry, network nội bộ, cloud API, host socket hay dữ liệu của job khác?
3. **Trạng thái nào tồn tại sau job?** Credential, file, cache, process, container, agent configuration, log hoặc quyền truy cập còn hiệu lực?

Câu trả lời phải dựa trên cấu hình và phép thử thực tế. Nhãn runner hoặc tên pool không chứng minh mức cô lập.

## 2. Runner tạm thời và runner dùng lại

### Runner tạm thời (ephemeral)

Runner tạm thời được tạo cho một workload hoặc một job, chỉ nhận một lần thực thi theo thiết kế, rồi bị hủy. Môi trường mới được khởi tạo từ image đã quản lý; khi job kết thúc, VM/pod hoặc máy thực thi bị xóa. Một runner agent dạng ephemeral cũng cần được gỡ đăng ký khỏi control plane để không còn nhận job.

Ưu điểm:

- Giảm khả năng job sau đọc được file hoặc credential của job trước.
- Trạng thái host có thể được khôi phục từ image chuẩn thay vì sửa chữa thủ công.
- Dễ giới hạn một workload vào một runner identity và một khoảng thời gian ngắn.
- Hạn chế persistence sau khi mã không tin cậy đã chạy.
- Dễ truy vết quan hệ giữa runner instance, job run và artifact.

Hạn chế:

- Thời gian khởi tạo và chi phí tài nguyên có thể cao hơn.
- Cần hệ thống cấp phát, đăng ký, thu hồi và hủy runner đáng tin cậy.
- Cache nóng và toolchain lớn có thể làm tăng thời gian build.
- Nếu image nền hoặc quy trình bootstrap bị xâm nhập, mỗi runner mới vẫn có thể bị xâm nhập.
- Xóa VM không tự xóa dữ liệu đã đẩy ra cache, artifact store, log hoặc dịch vụ ngoài.

Ephemeral không đồng nghĩa với an toàn tuyệt đối. Nó giảm persistence giữa job, nhưng không ngăn mã độc lấy secret trong lúc job đang chạy, tấn công dịch vụ nội bộ, sửa artifact hoặc khai thác lỗ hổng kernel/runtime.

### Runner dùng lại (persistent)

Runner dùng lại được duy trì qua nhiều job. Nó có thể là VM lâu dài, máy vật lý, agent cài như service hoặc worker pool không bị hủy sau mỗi lần chạy. Runner kiểu này thường có cache nóng, toolchain sẵn, cấu hình mạng cố định và chi phí khởi tạo thấp.

Ưu điểm:

- Phù hợp với toolchain nặng, thiết bị chuyên dụng, license giới hạn hoặc môi trường cần trạng thái đặc biệt.
- Giảm thời gian bootstrap và tải lại dependency.
- Có thể phục vụ workload nội bộ ổn định với quyền và lịch chạy được kiểm soát.
- Dễ tích hợp phần cứng, thiết bị lab hoặc mạng riêng khó tái tạo.

Rủi ro:

- File, process, credential, container, socket và cấu hình có thể tồn tại qua job.
- Một job có thể sửa agent, shell profile, toolchain, PATH, certificate store hoặc cấu hình host.
- Cache có thể bị đầu độc và được job khác tin dùng.
- Một job chạy mã không tin cậy có thể thăm dò hoặc truy cập dữ liệu của job có quyền cao hơn.
- Host compromise có thể tồn tại lâu hơn nhiều lần chạy và khó xác định thời điểm bắt đầu.
- Chỉ đổi workspace hoặc tài khoản job không đảm bảo cô lập nếu host, kernel hoặc runtime được chia sẻ.

Runner persistent cần được xem là một tài sản có trạng thái lâu dài. Nó phù hợp khi nhóm có thể chứng minh ranh giới workload, quyền và quy trình làm sạch; không nên mặc định dùng lại runner cho mọi repository chỉ vì tiện vận hành.

### So sánh lựa chọn

| Tiêu chí | Runner tạm thời | Runner dùng lại |
|---|---|---|
| Trạng thái giữa job | Máy/môi trường bị hủy sau job; dữ liệu ngoài runner vẫn cần quản lý | Có thể còn file, process, cache, credential và cấu hình |
| Cô lập workload | Tốt hơn nếu instance thực sự riêng và image đáng tin | Phụ thuộc mạnh vào cách tách user, VM, container và pool |
| Persistence của mã độc | Giảm sau khi hủy instance | Cao hơn; có thể bám vào host hoặc agent |
| Thời gian khởi tạo | Thường cao hơn | Thường thấp hơn |
| Cache | Cần cache ngoài runner được kiểm soát | Có thể cache cục bộ nhưng rủi ro chia sẻ và đầu độc cao hơn |
| Vận hành | Cần autoscaling và lifecycle automation | Cần patch, kiểm tra sạch và quản lý trạng thái liên tục |
| Workload phù hợp | PR không tin cậy, build/release nhạy cảm, job cần quyền cao | Thiết bị chuyên dụng hoặc workload nội bộ có mức tin cậy tương đồng |
| Điều kiện bắt buộc | Bootstrap, registration, teardown và revoke đáng tin | Phân vùng trust, isolation per job, cleanup và kiểm toán host |

Một mô hình thường hiệu quả là dùng runner tạm thời làm mặc định, còn runner dùng lại chỉ dành cho trường hợp có lý do kỹ thuật rõ ràng và được phân vùng riêng theo mức tin cậy.

## 3. Ranh giới giữa các job trên cùng runner

Một job có thể để lại nhiều dạng trạng thái:

| Dạng tồn dư | Ví dụ | Tác động |
|---|---|---|
| Filesystem | Workspace, file cấu hình, file tạm, home directory, SSH key | Job sau đọc dữ liệu hoặc sử dụng credential còn sót |
| Process | Background daemon, child process, shell, listener, cron/task | Mã từ job trước tiếp tục chạy hoặc can thiệp job sau |
| Credential | Token, cloud profile, credential helper, certificate, SSH agent | Job sau dùng quyền của job trước |
| Container | Container chạy nền, image/layer, volume, Docker network | Dữ liệu và socket vượt qua ranh giới job |
| Cache | Package cache, compiler cache, build cache, action cache | Nội dung bị đầu độc hoặc không khớp lockfile được tái sử dụng |
| Runtime | PATH, shell profile, startup script, environment variable | Job sau chạy công cụ hoặc script đã bị thay đổi |
| Network | Proxy config, DNS override, route, firewall rule | Job sau bị chuyển hướng hoặc truy cập mạng ngoài policy |
| Agent/control plane | Runner registration, service config, labels, workspace mapping | Runner tiếp tục nhận job với danh tính hoặc cấu hình bị thay đổi |
| Log/history | Shell history, command output, crash dump | Lộ secret hoặc dữ liệu nội bộ |

Một cleanup script có thể xóa một số file nhưng không chứng minh host đã sạch. Ví dụ, nó có thể bỏ qua process chạy nền, file ẩn, credential trong memory, system service hoặc thay đổi cấu hình mạng. Nếu job trước có thể thực thi mã tùy ý trên host, giả định an toàn nhất là host có thể đã bị xâm nhập.

### Ranh giới tin cậy phải theo workload

Không xếp job chỉ theo tên tác vụ. Một job test trong pull request từ fork có thể chạy mã do người ngoài kiểm soát; một job test sau merge vào nhánh được bảo vệ có nguồn mã khác. Một job scan có thể đọc mã nhưng không cần quyền deploy. Một job deploy chỉ nên chạy artifact đã được xác minh.

Phân loại tối thiểu:

- **Untrusted:** pull request từ fork, branch không bảo vệ, workflow hoặc script do contributor chưa được tin cậy thay đổi.
- **Internal build:** mã đã qua review hoặc được merge vào nhánh được bảo vệ; vẫn cần giới hạn secret và quyền ghi.
- **Release/sign:** workflow phát hành đã review, có quyền ký hoặc ghi artifact.
- **Production deploy:** workload đã được phê duyệt, dùng identity riêng và chỉ triển khai digest đã qua gate.

Không đặt các nhóm này trên cùng persistent runner pool. Nếu buộc phải dùng chung hạ tầng vật lý, cần lớp cô lập mạnh, identity riêng và không có đường truy cập ngang giữa workload. Với job không tin cậy, runner tạm thời riêng là lựa chọn mặc định an toàn hơn.

## 4. Mô hình vòng đời runner tạm thời

Vòng đời runner tạm thời cần được điều khiển bởi control plane hoặc autoscaler đáng tin. Không để job ứng viên tự tạo runner có quyền rộng hoặc tự giữ registration credential.

```mermaid
flowchart TD
    A[Approved runner image] --> B[Provision isolated instance]
    B --> C[Register one-time runner identity]
    C --> D[Assign one job from trusted queue]
    D --> E[Run job with scoped credentials]
    E --> F[Collect approved outputs and audit]
    F --> G[Revoke job and runner credentials]
    G --> H[Deregister runner]
    H --> I[Destroy VM or pod and local storage]
    I --> J[Verify teardown and record result]
```

Các bước cần có:

1. **Chọn image:** lấy từ image registry được quản lý, có version/digest, patch và kiểm tra trước.
2. **Cấp instance:** tạo VM/pod riêng trong network segment và security group phù hợp với loại workload.
3. **Đăng ký runner:** dùng registration token ngắn hạn hoặc cơ chế identity được nền tảng hỗ trợ; không nhúng token dài hạn vào image.
4. **Gán job:** chỉ nhận một job thuộc queue và trust class tương ứng; xác minh repository/workflow trước khi cấp quyền.
5. **Chạy job:** cấp credential theo bước và thời hạn; giới hạn filesystem, process, network và runtime.
6. **Thu thập output:** chỉ đưa artifact/report đã định danh ra khỏi runner; kiểm tra digest và metadata.
7. **Thu hồi:** vô hiệu hóa token, session và registration; không chờ đến khi credential tự hết hạn nếu có thể thu hồi.
8. **Gỡ đăng ký:** xóa runner khỏi danh sách runner có thể nhận job.
9. **Hủy instance:** xóa VM/pod và local volume theo chính sách; không tái sử dụng disk không được làm sạch.
10. **Xác nhận:** kiểm tra instance đã biến mất, runner không còn online và credential không còn được chấp nhận.

Nếu teardown thất bại, runner không được đưa trở lại pool. Tạo cảnh báo, cách ly instance và xử lý như một sự cố vận hành. Không coi trạng thái “job completed” là bằng chứng runner đã bị hủy.

### Một job hay nhiều job trên một instance?

Mặc định an toàn nhất là một job cho mỗi instance. Một số nền tảng hoặc autoscaler có thể cho phép runner ephemeral nhận một job rồi deregister. Nếu một job gồm nhiều bước, các bước thuộc cùng job vẫn có thể chia sẻ trạng thái; do đó cần giới hạn quyền và tách các bước nhạy cảm. Nếu workflow cần build rồi deploy, hãy cân nhắc chuyển artifact qua store có xác minh digest sang một job/runner khác có identity deploy riêng.

Không nên dùng một instance để chạy nhiều job độc lập chỉ vì mỗi job có workspace riêng. Process, kernel, network namespace, container runtime và credential agent có thể vẫn được chia sẻ.

## 5. Thiết kế runner dùng lại an toàn

Runner dùng lại chỉ nên phục vụ workload có mức tin cậy tương đồng và có nhu cầu vận hành rõ ràng. Cần có biện pháp bảo vệ trước, trong và sau mỗi job.

### Trước job

- Kiểm tra runner đang ở trạng thái healthy và thuộc đúng trust pool.
- Xác minh agent binary, service configuration, labels, group và image baseline.
- Kiểm tra không có job hoặc process tồn dư; kiểm tra workspace, container và credential.
- Tạo workspace mới với quyền sở hữu rõ ràng.
- Cấp token mới cho job; không tái sử dụng credential của job trước.
- Kiểm tra version toolchain, certificate, proxy, DNS và policy network.
- Từ chối nhận job nếu runner có dấu hiệu bị sửa đổi hoặc không thể chứng minh trạng thái sạch.

### Trong job

- Chạy dưới user không có quyền admin/root.
- Giới hạn quyền ghi ngoài workspace và thư mục tạm.
- Dùng container hoặc VM isolation theo mức rủi ro; tránh cấp host socket nếu không cần.
- Không cấp credential trước khi bước cần dùng bắt đầu.
- Hạn chế egress và truy cập metadata endpoint.
- Giám sát process, file thay đổi, network và hành vi của agent.
- Giới hạn thời gian chạy, CPU, memory, disk và số process.
- Không cho job sửa runner service, systemd/Windows service, agent binary hoặc cấu hình pool.

### Sau job

- Hủy token, session và credential helper.
- Dừng process, container, service và child process do job tạo.
- Xóa workspace, file tạm, socket, volume và dữ liệu nhạy cảm.
- Xóa hoặc quarantine cache có thể đã nhận input không tin cậy.
- Khôi phục cấu hình baseline; kiểm tra agent và host integrity.
- Ghi nhận cleanup result và trạng thái runner.
- Cách ly runner nếu bất kỳ bước cleanup hoặc integrity check nào thất bại.

Cleanup trên persistent runner chỉ là biện pháp giảm rủi ro. Nếu job có quyền quản trị host hoặc có thể khai thác kernel, nó có thể tạo persistence mà cleanup script không nhìn thấy. Trong trường hợp đó, tái tạo máy từ image chuẩn đáng tin cậy là biện pháp phục hồi mạnh hơn.

## 6. Hardening host và runner image

Host là nền tảng của mọi lớp cô lập phía trên. Một image runner có quyền root mặc định, nhiều công cụ không cần thiết và dịch vụ mở rộng sẽ làm tăng bề mặt tấn công.

### Image nền

- Dùng image tối thiểu, chỉ cài toolchain và agent cần thiết.
- Lấy image từ nguồn được kiểm soát; xác minh digest/chữ ký nếu có.
- Ghi nhận image version, package inventory, patch level và người phê duyệt.
- Build image theo quy trình có review; không tải script bootstrap không pin từ Internet khi khởi động.
- Quét lỗ hổng và cấu hình trước khi đưa image vào pool.
- Rebuild định kỳ từ base image được hỗ trợ; không chỉ vá thủ công trên máy đang chạy.
- Không bake PAT, registration token, cloud key, SSH private key hoặc secret vào image/snapshot.

### Hệ điều hành

- Cập nhật security patch theo SLA và theo dõi kernel/runtime version.
- Tắt dịch vụ, port và package không cần.
- Dùng secure boot hoặc image attestation khi nền tảng hỗ trợ và phù hợp.
- Bật host firewall; giới hạn inbound và outbound theo nhu cầu.
- Bảo vệ SSH/RDP; ưu tiên quản trị qua kênh có xác thực mạnh, ghi log và thời hạn.
- Tắt đăng nhập tương tác không cần thiết và hạn chế user có quyền sudo/Administrator.
- Bật audit, endpoint protection hoặc EDR phù hợp; bảo vệ log khỏi job.
- Đồng bộ thời gian để log và credential validation có timestamp đáng tin.

### Runner agent

- Tải agent từ nguồn chính thức và kiểm tra checksum/chữ ký khi có.
- Pin version agent đã kiểm thử; theo dõi advisory và cập nhật có kiểm soát.
- Chạy agent bằng service account riêng, quyền tối thiểu.
- Giới hạn quyền của registration token và thời hạn; không tái sử dụng token bootstrap.
- Bảo vệ file cấu hình và thư mục agent khỏi job.
- Không cho job tự cập nhật hoặc thay binary agent.
- Giám sát runner disconnect bất thường, label/group thay đổi và registration mới.
- Gỡ đăng ký runner bị mất kiểm soát; thu hồi token/session liên quan.

## 7. Cô lập process, user, container và VM

Các lớp cô lập không tương đương nhau. Cần hiểu chúng chia sẻ tài nguyên nào.

| Mô hình | Mức cô lập | Hạn chế cần nhớ |
|---|---|---|
| Nhiều job cùng user trên một host | Thấp | Dễ đọc file, process, home và credential của nhau |
| Mỗi job một OS user | Tốt hơn cho file permission | Vẫn chia sẻ kernel, host service, network và có thể là runtime |
| Container riêng trên cùng host | Tốt cho filesystem/process namespace | Chia sẻ kernel; cấu hình privileged, mount hoặc socket có thể phá ranh giới |
| VM riêng cho từng job | Mạnh hơn container đơn thuần | Vẫn phụ thuộc hypervisor, image, control plane và network |
| Pod riêng trên Kubernetes node | Tốt nếu policy chặt | Chia sẻ kernel/node; service account, hostPath, privileged và node access cần kiểm soát |
| Node/VM riêng theo trust class | Cô lập mạnh hơn giữa miền tin cậy | Tăng chi phí và độ phức tạp vận hành |

### Container không tự động là sandbox

Container job thường chạy trên runner host và chia sẻ kernel. Nếu job được mount Docker socket, hostPath, privileged capability hoặc thư mục hệ thống, nó có thể điều khiển host hoặc đọc dữ liệu ngoài container. Không mount socket container engine cho job không tin cậy. Không chạy privileged nếu không có nhu cầu được đánh giá và phê duyệt.

Kiểm soát container:

- Chạy non-root và dùng user namespace khi runtime hỗ trợ.
- Bỏ Linux capabilities không cần; bật seccomp/AppArmor/SELinux policy phù hợp.
- Dùng read-only root filesystem khi có thể; chỉ mount workspace và temp cần thiết.
- Giới hạn CPU, memory, process count và disk.
- Không mount host filesystem, Docker socket hoặc credential directory.
- Pin image theo digest và quét image trước khi dùng.
- Dọn container, volume và network sau job; xác minh không còn resource tồn dư.

### Kubernetes runner

Nếu runner chạy trên Kubernetes:

- Dùng namespace hoặc node pool riêng cho workload không tin cậy và workload phát hành.
- Áp dụng Pod Security Standards hoặc policy tương đương; tránh privileged pod và hostPath.
- Tắt automount service account token khi pod không cần gọi Kubernetes API.
- Nếu cần API, cấp service account riêng với Role/RoleBinding tối thiểu.
- Dùng NetworkPolicy để giới hạn egress và giao tiếp giữa namespace.
- Không đặt runner không tin cậy trên node có workload production nhạy cảm nếu không có lớp cô lập phù hợp.
- Dùng ephemeral pod và xóa PVC/local storage theo lifecycle.
- Giới hạn quyền của controller/autoscaler và bảo vệ credential bootstrap.
- Theo dõi pod bị tạo ngoài controller, node drift và service account token bất thường.

### VM runner

VM riêng cho từng job giảm chia sẻ kernel giữa workload, nhưng cần kiểm soát hypervisor, image, metadata service, network và disk lifecycle. Không cấp quyền truy cập hypervisor API hoặc metadata credential cho job. Dùng disk mã hóa và xóa key/disk sau job theo khả năng nền tảng.

## 8. Bảo vệ workspace, home directory và temporary files

Workspace chứa mã nguồn, dependency, output và file tạm. Trên runner dùng lại, cần giả định workspace có thể chứa dữ liệu từ job trước nếu không được làm sạch.

- Tạo workspace riêng theo run/job ID; không dùng chung thư mục writable giữa repository hoặc trust class.
- Đặt quyền filesystem để job chỉ đọc/ghi vùng được giao.
- Xóa workspace trước khi job bắt đầu và sau khi kết thúc; kiểm tra symlink/path traversal trước khi xóa.
- Không theo dõi hoặc tải file ẩn chứa credential từ home directory.
- Dọn temporary directory, socket, core dump và file cache cục bộ.
- Không cho job ghi vào thư mục agent, toolchain hoặc system PATH dùng chung.
- Xóa shell history và command transcript có thể chứa tham số nhạy cảm theo policy.
- Kiểm tra file ownership và permission trước khi tái sử dụng.
- Nếu job chạy mã không tin cậy trên host persistent, cách ly hoặc tái tạo host thay vì tin cleanup script.

Một thao tác xóa workspace cần xử lý symlink an toàn. Nếu job trước tạo symlink trỏ ra ngoài workspace, cleanup có thể xóa nhầm vùng hệ thống hoặc bỏ sót file. Dùng API/filesystem cleanup an toàn, giới hạn đường dẫn trong root được định nghĩa và kiểm tra canonical path trước khi xóa.

Không ghi secret vào file workspace nếu không cần. Nếu tool buộc phải nhận file credential, tạo file với permission tối thiểu, đặt trong thư mục tạm riêng và xóa ngay sau bước sử dụng. Việc xóa file không bảo đảm dữ liệu không còn trong snapshot, backup hoặc disk image; runner tạm thời và encrypted ephemeral storage giảm rủi ro này.

## 9. Quản lý process và dịch vụ tồn dư

Job có thể khởi chạy background process, daemon, local web server, container, browser hoặc child process rồi kết thúc mà không dừng chúng. Trên runner dùng lại, process đó có thể tiếp tục lắng nghe, giữ file hoặc can thiệp job kế tiếp.

Biện pháp:

- Gắn process vào job scope/cgroup/job object để có thể dừng toàn bộ cây process khi job kết thúc.
- Đặt timeout và giới hạn process count.
- Không chạy job dưới user có quyền tạo service hệ thống nếu không cần.
- Dọn container, network namespace, mount, socket và service tạm.
- Kiểm tra listener, scheduled task, cron, startup item và service mới trước khi tái sử dụng.
- Dùng runner tạm thời khi job cần chạy daemon hoặc tool không thể cleanup đáng tin cậy.
- Ghi log process còn tồn tại sau job và quarantine runner khi phát hiện.

Trên Windows, dùng job object hoặc cơ chế tương đương để quản lý process tree, tách service account, giới hạn quyền cài service và bảo vệ thư mục agent. Trên Linux, cgroup/systemd scope và user namespace có thể giúp giới hạn process, nhưng không thay thế việc cô lập host.

## 10. Credential và danh tính runner

Runner có thể có nhiều loại credential cùng lúc:

- Runner registration token hoặc agent authentication token.
- Token API của CI platform.
- GITHUB_TOKEN hoặc token job tương đương.
- OIDC identity token và credential STS.
- Registry credential, package token, SSH key hoặc signing credential.
- Cloud metadata credential hoặc service account token.
- Credential truy cập proxy, artifact store hoặc secret manager.

Nguyên tắc:

1. Runner identity chỉ được phép đăng ký, nhận job và báo trạng thái trong phạm vi được giao.
2. Job identity riêng theo repository, workflow, environment và nhiệm vụ.
3. Token ngắn hạn, audience/scope cụ thể và có thể thu hồi.
4. Chỉ cấp credential ở bước cần dùng; tránh đặt trong environment toàn job nếu không cần.
5. Không để runner registration credential có thể đọc bởi mã build.
6. Không cấp signing key cho runner chạy mã pull request.
7. Không để cloud metadata endpoint truy cập tự do từ container hoặc process không cần quyền.
8. Hủy session và xóa credential sau job; với persistent runner, xác minh cả agent và host state.
9. Theo dõi việc sử dụng credential và cảnh báo khi một runner identity xuất hiện từ môi trường bất thường.

Masking secret trong log chỉ giảm rò rỉ vô tình. Mã độc có thể mã hóa, chia nhỏ hoặc gửi secret qua network. Cách bảo vệ chính là không cấp secret cho workload không tin cậy, giới hạn egress và tách identity.

## 11. Network segmentation và egress control

Runner thường cần tải dependency và gửi artifact, nhưng không phải job nào cũng cần truy cập mọi endpoint nội bộ. Egress không giới hạn có thể cho phép mã độc gửi secret ra ngoài, dò dịch vụ nội bộ hoặc truy cập cloud metadata.

Thiết kế network theo trust class:

- Runner PR không tin cậy chỉ truy cập source, package proxy, test service và endpoint CI cần thiết.
- Runner build nội bộ có thể truy cập registry staging và dịch vụ scan được phê duyệt.
- Runner release có quyền upload artifact đến registry được chỉ định.
- Runner deploy chỉ truy cập API môi trường đích và identity provider cần thiết.
- Không cho runner không tin cậy truy cập production network, metadata service hoặc control plane quản trị.
- Dùng DNS resolver và proxy có log; hạn chế direct outbound nếu workload có thể hoạt động qua proxy.
- Chặn inbound từ Internet; chỉ cho control plane hoặc autoscaler kết nối theo kênh xác thực.
- Theo dõi kết nối bất thường, DNS tunnel, endpoint mới và lưu lượng tăng đột biến.

Allowlist hostname đơn thuần có thể không đủ nếu DNS thay đổi, redirect hoặc endpoint dùng chung. Khi phù hợp, kiểm soát cả hostname, IP range, TLS identity và đường đi qua proxy; quản lý cập nhật allowlist như một thay đổi bảo mật có review.

### Metadata service

Một số cloud VM có metadata endpoint cung cấp credential cho instance role. Nếu runner job có thể truy cập endpoint đó, mã trong job có thể lấy credential của VM. Dùng cơ chế metadata bảo vệ của provider, giới hạn hop hoặc yêu cầu token, và không gắn role có quyền rộng vào runner. Chặn metadata endpoint khỏi container/job không cần. Kiểm tra thực tế từ runner thay vì giả định firewall đã chặn.

## 12. Cache: tăng tốc nhưng không vượt ranh giới tin cậy

Cache có thể nằm trong runner, object store, CI service hoặc package proxy. Cache không phải nguồn chân lý và có thể chứa dữ liệu do job không tin cậy tạo ra.

Rủi ro:

- Job PR ghi cache rồi job release dùng lại.
- Cache key không bao gồm lockfile hoặc toolchain version.
- Cache chứa executable hoặc compiler output đã bị thay đổi.
- Cache restore từ prefix quá rộng.
- Runner persistent dùng cache cục bộ không được dọn.
- Cache artifact được chia sẻ qua repository hoặc trust class khác nhau.

Biện pháp:

- Tách cache theo repository và trust class; không cho job không tin cậy ghi cache mà job đặc quyền sử dụng.
- Đưa lockfile hash, toolchain version, OS/architecture và input quan trọng vào cache key.
- Ưu tiên cache dữ liệu có thể tái tạo; không cache credential, private key hoặc secret.
- Xác minh integrity hoặc tái tải package từ registry đáng tin cho build phát hành.
- Không thực thi binary cache nếu nguồn và digest không được xác minh.
- Đặt retention và quyền xóa/ghi rõ ràng; log cache writer và reader.
- Khi nghi cache bị đầu độc, quarantine cache và build lại trên runner sạch.

Cache dùng chung giữa job không tin cậy và job phát hành là một đường truyền dữ liệu vượt trust boundary. Nếu cần tối ưu hiệu năng, dùng cache proxy có xác minh nội dung và chính sách promote từ vùng không tin cậy sang vùng tin cậy.

## 13. Artifact và output rời khỏi runner

Artifact được tạo trên runner có thể tiếp tục tồn tại sau khi runner bị hủy. Vì vậy, lifecycle runner phải liên kết với lifecycle artifact.

Trước khi đưa output ra khỏi runner:

- Xác định artifact name, version, digest, source commit và run ID.
- Kiểm tra file list và kích thước; không xuất workspace hoặc thư mục home toàn bộ.
- Không đóng gói secret, token, credential cache, log nhạy cảm hoặc file cấu hình runner.
- Tạo SBOM và provenance khi quy trình yêu cầu.
- Ký hoặc attest artifact bằng danh tính riêng sau khi build đã qua gate.
- Lưu artifact vào registry có quyền ghi/đọc rõ ràng và immutable policy phù hợp.
- Kiểm tra artifact được tiêu thụ đúng digest, không tải lại theo tag có thể thay đổi.
- Không coi artifact từ job PR là artifact phát hành đáng tin chỉ vì nó được lưu trong artifact store.

Job deploy nên chạy trên runner hoặc identity riêng, lấy artifact theo digest, xác minh provenance/chữ ký và policy trước khi hành động. Không chuyển workspace trực tiếp giữa runner PR và runner production.

## 14. Runner group, label và quyền nhận job

Runner group và label thường dùng để định tuyến job đến máy phù hợp. Chúng không phải cơ chế xác thực workload độc lập. Nếu workflow không tin cậy có thể chọn label của runner đặc quyền hoặc repository không được giới hạn runner group, mã không tin cậy có thể được đưa đến pool có secret và network nhạy cảm.

Cần kiểm soát:

- Giới hạn runner group theo repository, organization hoặc project được phép.
- Không để mọi repository có thể sử dụng runner release/deploy.
- Đặt label theo năng lực và trust class; tránh label dễ đoán trở thành cơ chế cấp quyền duy nhất.
- Bảo vệ quyền tạo/sửa runner, group, label và autoscaler.
- Kiểm tra workflow source có được phép yêu cầu runner group đó không.
- Tách runner theo OS, toolchain, network zone và mức tin cậy.
- Không dùng một runner group cho PR không tin cậy và deployment production.
- Audit thay đổi group membership, repository access, label và runner registration.

Với GitHub Actions, self-hosted runner groups có thể giới hạn repository nào được phép dùng runner. Với GitLab, runner scope và protected runner settings cần được cấu hình phù hợp. Với Azure DevOps, agent pool security và pipeline permissions cần được rà soát. Tên gọi khác nhau nhưng nguyên tắc là xác định rõ ai được phép gửi job đến pool nào.

## 15. Runner tạm thời trên các nền tảng

Các nền tảng cung cấp các cơ chế khác nhau; cần xác minh semantics thực tế trước khi coi runner là ephemeral.

### GitHub Actions

GitHub-hosted runner thường cung cấp môi trường mới cho job và môi trường đó bị hủy sau job; cache và artifact vẫn có thể tồn tại ở dịch vụ riêng. Self-hosted runner có thể được cấu hình ephemeral để nhận một job rồi tự deregister. Tuy nhiên, ephemeral runner không tự bảo vệ secret trong lúc job chạy và không làm sạch dữ liệu đã gửi ra ngoài.

Khi dùng self-hosted runner:

- Dùng runner group giới hạn repository.
- Không chạy workflow PR công khai trên pool có quyền production.
- Dùng ephemeral runner hoặc VM mới cho workload không tin cậy và release nhạy cảm.
- Bảo vệ runner registration token và autoscaler.
- Không cấp quyền quản trị host cho job.
- Kiểm tra runner đã deregister và instance đã bị hủy sau job.

### GitLab CI/CD

GitLab runner có thể dùng executor shell, Docker, Kubernetes hoặc VM tùy triển khai. Shell executor chia sẻ host trực tiếp nên yêu cầu trust cao. Docker executor vẫn cần xem xét quyền host, socket và volume. Kubernetes executor có thể tạo pod theo job nhưng cần kiểm soát service account, namespace, node và network policy.

- Dùng runner scope và protected runner settings phù hợp.
- Không gán runner đặc quyền cho pipeline từ fork.
- Tách runner theo project/trust class.
- Xóa build directory và pod sau job; kiểm tra cache và volume.
- Giới hạn quyền runner manager và token đăng ký.

### Azure DevOps

Microsoft-hosted agents thường cung cấp môi trường mới cho mỗi job theo mô hình hosted agent. Self-hosted agents có thể giữ trạng thái và cần cleanup hoặc tái tạo. Agent pool security và pipeline permissions quyết định pipeline nào được dùng agent.

- Giới hạn pipeline nào được authorize dùng agent pool.
- Dùng agent mới hoặc VM scale set ephemeral cho workload nhạy cảm.
- Tách service connection và quyền theo môi trường.
- Bảo vệ agent service account, work folder và capability.
- Không cho job không tin cậy chạy trên máy có credential production.

### Jenkins

Jenkins agent có thể là static node, container hoặc pod được cấp theo job. Static agent thường có trạng thái lâu dài; container/pod agent cần được cấu hình để hủy sau build. Controller credential và agent connection là ranh giới quan trọng.

- Tách controller khỏi agent; không chạy build trên controller.
- Dùng agent tạm thời cho job không tin cậy.
- Dùng folder-scoped credentials và quyền job-to-job.
- Không chia sẻ workspace giữa trust class.
- Thu hồi agent secret khi node bị xâm nhập hoặc mất kiểm soát.

Đừng suy luận rằng tên executor hoặc tùy chọn “ephemeral” tự đảm bảo một job duy nhất. Hãy kiểm tra tài liệu phiên bản đang dùng, cấu hình autoscaler, deregistration, cleanup và thực hiện test chứng minh runner không còn nhận job sau khi kết thúc.

## 16. Quản lý autoscaler và bootstrap runner

Autoscaler có quyền tạo máy, đăng ký runner và gán job. Nếu autoscaler hoặc bootstrap script bị xâm nhập, attacker có thể tạo runner giả, dùng image sai hoặc đưa job vào sai pool.

Biện pháp:

- Chỉ autoscaler được phê duyệt mới có quyền tạo runner instance.
- Dùng workload identity riêng cho autoscaler; không lưu cloud admin key trong runner image.
- Pin image ID/digest và bootstrap artifact.
- Xác minh chữ ký hoặc provenance của image/agent package.
- Giới hạn network và API permission của instance bootstrap.
- Dùng registration token ngắn hạn, scope hẹp và one-time nếu nền tảng hỗ trợ.
- Không để runner tự đăng ký vào pool khác hoặc thay label/group.
- Giới hạn số instance, thời gian tồn tại và chi phí để giảm nguy cơ resource abuse.
- Ghi lại instance ID, runner ID, image version, job ID, repository và thời điểm tạo/hủy.
- Phát hiện instance không có job, runner mồ côi hoặc runner không bị deregister.

Bootstrap phải tránh tải script từ URL mutable. Nếu cần tải tool, dùng artifact có version/digest và xác minh trước khi chạy. Một image được ký vẫn cần được cập nhật khi có lỗ hổng; chữ ký chứng minh nguồn và tính toàn vẹn, không chứng minh image không có lỗi.

## 17. Kiểm tra runner sạch và phát hiện persistence

Với runner dùng lại, cần có quy trình kiểm tra trước khi nhận job mới. Các kiểm tra nên bao gồm:

- Agent binary/version và service configuration khớp baseline.
- Không có process, listener hoặc service lạ.
- Không có container, volume, mount hoặc network resource tồn dư.
- Workspace, temp, home và credential directory được làm sạch.
- Không có token, SSH key, cloud profile hoặc credential helper còn hiệu lực.
- PATH, shell profile, startup script, certificate store và proxy config không bị thay đổi.
- Host firewall, DNS, route và security agent còn đúng policy.
- Không có file thực thi hoặc binary mới ở thư mục dùng chung ngoài allowlist.
- Disk usage, process count và network traffic không có bất thường.
- Runner identity và group/label không bị thay đổi trái phép.

Các kiểm tra này giúp phát hiện drift nhưng không chứng minh tuyệt đối host sạch. Mã độc có thể ẩn trong kernel, firmware, agent hoặc process hợp lệ. Nếu job trước có quyền cao hoặc có dấu hiệu xâm nhập, quarantine và rebuild từ image chuẩn đáng tin cậy. Không chỉ chạy cleanup rồi tiếp tục nhận job.

### Kiểm thử xác nhận ranh giới

Có thể tạo test job trong môi trường sandbox để:

1. Ghi một marker file vào workspace và temp.
2. Tạo process nền có tên nhận diện.
3. Tạo container, volume và cache entry thử nghiệm.
4. Ghi credential giả vào thư mục test.
5. Kết thúc job.
6. Khởi chạy job kế tiếp và xác nhận marker, process, container, volume và credential không còn truy cập được.
7. Xác minh runner cũ đã deregister hoặc instance đã bị hủy.

Test này nên chạy định kỳ và sau thay đổi runner image, executor, cleanup script hoặc autoscaler. Không dùng secret thật trong test. Với ephemeral runner, xác minh instance ID đã bị xóa và không thể đăng ký/nhận job lại.

## 18. Giám sát và kiểm toán runner

Một audit trail cần liên kết:

runner ID/instance ID → image version → trust pool/group → repository → workflow/job run ID → actor/event → credential identity → network zone → artifact digest → teardown result

Theo dõi các sự kiện:

- Runner đăng ký hoặc deregister bất thường.
- Runner xuất hiện từ image/version không được phê duyệt.
- Runner group, label, repository access hoặc pool permission thay đổi.
- Runner nhận job từ repository hoặc event không thuộc trust class.
- Agent disconnect/reconnect bất thường hoặc có nhiều job chạy đồng thời ngoài cấu hình.
- Job cố truy cập secret, metadata endpoint, host socket hoặc network segment không cần.
- Process/service/container tồn dư sau job.
- Cleanup hoặc teardown thất bại.
- Runner không bị hủy sau thời hạn.
- Cache được ghi bởi workload không tin cậy rồi đọc bởi release/deploy.
- Credential được sử dụng sau khi job hoàn tất.
- Artifact được tạo mà không có runner/run ID hoặc provenance tương ứng.

Log cần được gửi ra nơi runner job không thể sửa hoặc xóa. Hạn chế ghi command line chứa secret, environment variable, raw token hoặc dữ liệu người dùng. Có thể lưu fingerprint của image, token ID, principal, scope và kết quả cleanup thay vì credential.

## 19. Ứng phó khi runner bị xâm nhập

Khi có dấu hiệu runner bị chiếm, coi mọi credential và output mà runner có thể truy cập là có khả năng bị lộ hoặc bị sửa.

1. **Cách ly runner:** ngừng nhận job, chặn network cần thiết và đánh dấu instance không tin cậy.
2. **Ngăn hành động tiếp diễn:** hủy pipeline liên quan, dừng promote/deploy và cách ly artifact chưa phát hành.
3. **Bảo toàn bằng chứng:** snapshot hoặc thu thập log theo quy trình điều tra trước khi hủy máy nếu điều kiện cho phép; ghi instance ID, job ID, image version và thời điểm.
4. **Thu hồi credential:** revoke runner token, job token, OIDC session, registry credential, SSH key và cloud session có thể đã bị truy cập.
5. **Truy vết:** tìm các job chạy trước/sau trên cùng host, cache được ghi/đọc, artifact digest và network destination.
6. **Đánh giá phạm vi:** xác định repository, environment, secret, registry và dịch vụ mà runner có thể truy cập.
7. **Rebuild:** tạo runner mới từ image đã xác minh; không tái sử dụng disk hoặc snapshot nghi vấn.
8. **Xác minh output:** kiểm tra artifact, provenance, chữ ký và digest; dựng lại từ nguồn sạch nếu cần.
9. **Khôi phục có kiểm soát:** chỉ đưa pool trở lại sau khi nguyên nhân được xử lý và test ranh giới pass.
10. **Cập nhật policy:** giảm quyền, tách trust pool, cải thiện egress, cleanup và giám sát.

Nếu runner persistent dùng chung giữa nhiều repository, điều tra tất cả workload có thể đã chạy trên host trong khoảng thời gian bị ảnh hưởng. Không giới hạn phạm vi ở job đã phát hiện dấu hiệu đầu tiên.

## 20. Ví dụ policy cho runner pool

Ví dụ sau là **mã giả mô tả chính sách**, không phải cấu hình của một nền tảng CI cụ thể:

```yaml
runner_pools:
  untrusted_pr:
    lifecycle: one_job_then_destroy
    allowed_events:
      - pull_request
    repositories: approved_public_repositories
    network:
      egress: allowlisted
      production_network: false
      cloud_metadata: blocked
    credentials:
      repository_token: read_only
      secrets: none
      signing: none
      deployment: none
    cache:
      write_shared_release_cache: false

  internal_build:
    lifecycle: ephemeral_preferred
    allowed_refs: protected_branches
    network:
      egress: approved_build_services
    credentials:
      repository: read_only
      registry: staging_scoped
      production: none
    cache:
      trust_domain: internal_build

  release:
    lifecycle: one_job_then_destroy
    allowed_workflows: reviewed_release_workflows
    require:
      - reviewed_source
      - required_security_gates
      - artifact_provenance
    credentials:
      registry: release_scoped
      signing: short_lived_workload_identity
      production: none

  production_deploy:
    lifecycle: one_job_then_destroy
    allowed_workflows: approved_deployment_workflows
    require:
      - approved_environment
      - verified_artifact_digest
      - valid_signature_and_provenance
    credentials:
      cloud: workload_identity
      scope: named_application_only
    network:
      egress: deployment_endpoints_only

persistent_pool:
  allowed_use: dedicated_trusted_workloads_only
  require:
    - separate_os_identity_per_job
    - cleanup_and_integrity_check
    - no_untrusted_pull_requests
    - credential_rotation
    - quarantine_on_cleanup_failure
```

Policy minh họa phân vùng runner theo trust class và quyền. Tổ chức cần chuyển các điều kiện thành cấu hình thực thi được trên CI platform, cloud, network và autoscaler. Nếu chỉ đặt tên pool mà không giới hạn repository, workflow, credential và network, policy chưa tạo ra ranh giới thực.

## 21. Lộ trình triển khai

Có thể triển khai theo thứ tự:

1. **Kiểm kê runner:** thu thập loại runner, host/VM/pod, owner, image, agent version, group/label, repository access và job history.
2. **Phân loại workload:** tách PR không tin cậy, build nội bộ, release/sign và production deploy.
3. **Đánh giá trạng thái tồn dư:** kiểm tra workspace, process, credential, container, cache, network và agent state sau job.
4. **Chuyển workload rủi ro cao:** dùng runner tạm thời cho PR không tin cậy, release và deployment.
5. **Hardening image/host:** tối thiểu hóa package, patch, user, service, runtime, firewall và agent.
6. **Giảm quyền:** tách runner identity, job token, secret, OIDC role và service connection theo nhiệm vụ.
7. **Phân đoạn network/cache:** giới hạn egress, metadata endpoint và chia cache theo trust domain.
8. **Tự động hóa lifecycle:** tạo, đăng ký, gán job, thu hồi, deregister, hủy và xác minh teardown.
9. **Bổ sung integrity check:** kiểm tra runner sạch trước khi nhận job; quarantine khi cleanup hoặc baseline fail.
10. **Kiểm toán và diễn tập:** thử persistence, cache poisoning, credential residue, runner registration giả và sự cố host compromise.

Đo hiệu quả bằng các chỉ số: tỷ lệ job nhạy cảm chạy trên runner ephemeral; số runner persistent nhận workload không đúng trust class; tỷ lệ teardown thành công; số credential còn hiệu lực sau job; số cache cross-trust-domain; thời gian patch image; và thời gian cách ly runner nghi vấn.

## 22. Danh sách kiểm tra trước khi cấp runner cho job

- [ ] Mỗi runner có owner, identity, image version, trust class và phạm vi repository rõ ràng.
- [ ] Job pull request không tin cậy không chạy trên runner persistent có secret hoặc quyền production.
- [ ] Runner ephemeral thực sự nhận một job rồi deregister và bị hủy.
- [ ] Runner registration token ngắn hạn, scope hẹp và không nằm trong image.
- [ ] Runner image tối thiểu, được patch, scan và xác minh nguồn.
- [ ] Agent chạy bằng service account quyền tối thiểu; job không sửa được agent hoặc host config.
- [ ] Mỗi job có workspace và temp riêng; cleanup được kiểm tra.
- [ ] Process, container, volume, socket và service tồn dư được dọn hoặc runner bị quarantine.
- [ ] Container không privileged và không mount host socket/hostPath khi không cần.
- [ ] Kubernetes service account, namespace, node pool và NetworkPolicy được giới hạn.
- [ ] Runner không truy cập cloud metadata hoặc production network khi không cần.
- [ ] Token, secret và OIDC session được cấp theo bước, ngắn hạn và thu hồi sau job.
- [ ] Cache không được chia sẻ từ job không tin cậy sang job release/deploy.
- [ ] Artifact rời runner có digest, provenance và nguồn run được xác minh.
- [ ] Runner group, label, pool permission và autoscaler được bảo vệ.
- [ ] Có audit record liên kết runner, job, repository, identity, artifact và teardown.
- [ ] Có kiểm thử chứng minh job sau không truy cập được trạng thái của job trước.
- [ ] Runner nghi bị xâm nhập được cách ly, credential thu hồi và instance rebuild.

## Kết luận

Runner là một ranh giới thực thi có quyền truy cập trực tiếp vào mã, credential, network và artifact. Runner tạm thời giảm nguy cơ trạng thái độc hại tồn tại giữa job khi instance thực sự bị hủy, nhưng vẫn cần hardening image, giới hạn quyền và bảo vệ dữ liệu được xuất ra ngoài. Runner dùng lại có thể đáp ứng nhu cầu kỹ thuật đặc biệt, song cần phân vùng workload, cô lập user/process/container, dọn trạng thái, kiểm tra integrity và quarantine khi không chứng minh được môi trường sạch.

Hãy chọn runner theo mức tin cậy của mã và quyền mà job cần. Tách PR không tin cậy khỏi release/deploy, cấp credential ngắn hạn theo nhiệm vụ, giới hạn network và cache, liên kết mọi artifact với runner/run ID, rồi kiểm chứng teardown. Khi vòng đời runner được kiểm soát từ lúc cấp phát đến lúc hủy, pipeline giảm được khả năng một job để lại quyền hoặc trạng thái cho job kế tiếp.
