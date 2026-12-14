# Ngăn công việc tiếp cận metadata hoặc thông tin xác thực của máy chủ

Runner CI/CD thực thi mã từ repository, pull request, dependency và script build. Trong khi đó, máy chủ chạy runner có thể sở hữu những thông tin có giá trị cao hơn nhiều so với quyền mà một job cần: cloud instance identity, credential của agent, khóa SSH, token điều khiển runner, socket của container runtime, thông tin quản trị và endpoint metadata của máy ảo. Nếu job không tin cậy truy cập được các tài nguyên này, nó có thể vượt khỏi phạm vi workspace và sử dụng danh tính của máy chủ để đọc dữ liệu hoặc thay đổi hạ tầng.

Cách ly thực thi phải bảo đảm mã trong job chỉ nhìn thấy tài nguyên được cấp cho job đó. Việc chạy một lệnh trong container chưa tự động tạo ra ranh giới an toàn: container có thể dùng chung kernel, nhận mount của host, chạy với quyền đặc biệt, dùng network của host hoặc truy cập dịch vụ metadata qua mạng. Cần kết hợp runner tạm thời, ranh giới VM hoặc container phù hợp, quyền hệ điều hành tối thiểu, giới hạn mạng, kiểm soát metadata service và quản lý credential riêng cho từng job.

## 1. Vì sao metadata và credential của máy chủ là mục tiêu quan trọng

Máy chủ runner thường được cấp danh tính để tải image, truy cập registry, gửi trạng thái về CI control plane hoặc lấy cấu hình vận hành. Trên cloud, máy ảo có thể gắn instance profile, managed identity hoặc service account. Nền tảng có thể cung cấp thông tin này qua metadata service. Trên máy tự quản lý, credential có thể nằm trong file cấu hình, biến môi trường, agent socket, credential helper hoặc dịch vụ cục bộ.

Nếu một job đọc được các thông tin đó, phạm vi tác động có thể vượt xa repository đang build. Ví dụ, token của runner có thể cho phép đăng ký hoặc điều khiển runner; credential cloud có thể cho phép đọc object storage; socket Docker có thể cho phép điều khiển daemon và tạo container có quyền cao; khóa SSH của host có thể cho phép đăng nhập vào máy khác. Một job kiểm thử pull request khi đó có thể trở thành điểm khởi đầu để chiếm quyền hạ tầng.

Các tài sản cần bảo vệ gồm:

- **Metadata máy ảo:** thông tin instance, project/account, zone, network, identity và credential tạm thời.
- **Credential cloud:** instance profile, managed identity, service account token, access key và session credential.
- **Credential của runner:** token đăng ký, token giao tiếp với control plane, private key hoặc file cấu hình agent.
- **Thông tin xác thực trên host:** SSH key, credential helper, kubeconfig, file cloud CLI, chứng thư và biến môi trường.
- **Socket và endpoint đặc quyền:** Docker/containerd socket, SSH agent socket, system management socket và dịch vụ cục bộ.
- **Thông tin kernel/host:** process, namespace, mount, file descriptor, `/proc`, `/sys` và dữ liệu hệ thống có thể tiết lộ thông tin nhạy cảm.

Không phải mọi metadata đều là secret. Tên instance hoặc zone có thể chỉ là thông tin định danh, nhưng metadata service đôi khi cũng cung cấp credential có thể dùng để xác thực. Vì vậy, cần đánh giá cả dữ liệu mô tả và khả năng lấy credential từ endpoint đó.

## 2. Mô hình ranh giới tin cậy trên runner

Một runner có thể gồm host OS, runner agent, container runtime, container của job, workspace, cache, network và credential được cấp. Mỗi thành phần có quyền khác nhau. Nếu job chạy trực tiếp trên host hoặc có quyền điều khiển runtime, nó có thể tiếp cận tài nguyên nằm ngoài container.

```mermaid
flowchart TB
    subgraph Host[Máy chủ runner được quản trị]
      Agent[Runner agent và credential điều khiển]
      Runtime[Container runtime / VM manager]
      HostCred[Host identity và file credential]
      Metadata[Metadata service / host-local endpoint]
      subgraph JobBoundary[Ranh giới thực thi của một job]
        Job[Build/test code]
        Workspace[Workspace và dữ liệu được cấp]
      end
      Agent --> Runtime
      Runtime --> JobBoundary
      Job --> Workspace
    end
    Job -. phải bị chặn .-> HostCred
    Job -. phải bị chặn .-> Metadata
    Job -. không được điều khiển .-> Agent
    Job -. không được điều khiển .-> Runtime
```

Mục tiêu là cho phép job sử dụng workspace, toolchain, dependency và credential riêng của nó, đồng thời chặn đường truy cập đến host identity, metadata và control plane. Ranh giới này phải tồn tại cả ở filesystem, process, network và quyền kernel. Chỉ ẩn file bằng cách không mount vào container không đủ nếu container vẫn chạy privileged hoặc có thể truy cập host namespace.

Hãy xác định rõ mức tin cậy của từng job. Pull request từ fork và mã do người đóng góp chưa được tin cậy kiểm soát cần môi trường cô lập nhất. Job build từ nhánh được bảo vệ có thể nhận quyền đọc dependency hoặc ghi artifact trong phạm vi, nhưng vẫn không cần credential quản trị host. Job deploy có thể cần danh tính triển khai riêng, nhưng danh tính đó phải được cấp cho job deploy chứ không phải danh tính chung của máy runner.

## 3. Nhận diện đường truy cập metadata và credential

Trước khi harden runner, lập danh sách các đường mà job có thể dùng để lấy thông tin xác thực. Đừng chỉ tìm endpoint metadata. Một host credential có thể bị lộ qua file mount, biến môi trường, process environment, socket hoặc quyền truy cập filesystem.

| Đường truy cập | Ví dụ | Kiểm soát chính |
|---|---|---|
| Metadata qua network | Metadata service của cloud, endpoint link-local hoặc proxy nội bộ | Chặn egress từ job, giới hạn route, cấu hình metadata service và kiểm thử từ đúng network namespace |
| File credential | File cloud CLI, kubeconfig, SSH key, credential helper | Không mount home/credential directory của host; quyền file tối thiểu; dùng danh tính riêng cho job |
| Biến môi trường | Cloud access key, token agent, secret của service | Không truyền host environment vào job; allowlist biến được phép |
| Process và `/proc` | Môi trường hoặc command line của tiến trình khác | PID namespace, user namespace, quyền hệ điều hành và runner tách biệt |
| Socket | Docker socket, containerd socket, SSH agent socket | Không mount socket host vào job; dùng dịch vụ trung gian có quyền hẹp khi thật sự cần |
| Mount của host | `/`, `/run`, `/var/run`, home, thư mục cấu hình hoặc volume dữ liệu | Cấm mount host tùy ý; chỉ cấp volume riêng cho job |
| Kubernetes service account | Token được mount trong pod runner | Tắt auto-mount nếu không cần; dùng service account riêng và token ngắn hạn |
| Credential của agent | Runner registration hoặc control-plane token | Giữ trong tiến trình agent; không chia sẻ filesystem/process với job; rotate khi nghi lộ |

Đường truy cập có thể kết hợp. Ví dụ, container không có file credential nhưng có thể gọi metadata endpoint; hoặc job không truy cập được metadata trực tiếp nhưng có thể điều khiển Docker daemon của host để tạo container khác với mount rộng. Đánh giá phải theo đường đi thực tế, không theo giả định về cấu hình mặc định.

## 4. Bảo vệ metadata service của cloud

Metadata service thường cung cấp thông tin về máy ảo và có thể cung cấp credential của instance identity. Một số nền tảng dùng địa chỉ link-local hoặc endpoint nội bộ; việc endpoint không công khai trên Internet không có nghĩa mọi tiến trình trong máy đều không thể truy cập. Container có thể tiếp cận endpoint nếu network namespace, route hoặc proxy cho phép.

Các biện pháp phòng vệ cần kết hợp:

- Không gắn instance role hoặc managed identity có quyền rộng vào runner chạy mã không tin cậy.
- Nếu runner cần cloud identity, tạo identity riêng với quyền tối thiểu và giới hạn tài nguyên cụ thể.
- Cấu hình chế độ bảo vệ metadata mạnh nhất mà nền tảng hỗ trợ, chẳng hạn yêu cầu cơ chế phiên/token cho metadata request khi có.
- Giới hạn hop/route hoặc khả năng truy cập metadata từ container theo cơ chế của nhà cung cấp; không coi một cấu hình hop limit đơn lẻ là ranh giới đầy đủ.
- Chặn job network namespace truy cập metadata endpoint nếu job không cần, bằng firewall hoặc network policy phù hợp.
- Tránh proxy metadata chung mà mọi container có thể gọi; nếu có proxy, xác thực caller và chỉ trả về thông tin đúng workload.
- Không dùng `hostNetwork` hoặc chế độ mạng host cho job không tin cậy nếu việc đó mở đường đến endpoint của host.
- Kiểm thử từ chính container/job và network namespace sẽ chạy mã, không chỉ từ shell quản trị host.

Ví dụ trên AWS: yêu cầu IMDSv2 giúp giảm một số kiểu truy cập metadata không mong muốn bằng cách yêu cầu session token; cấu hình hop limit và network isolation có thể bổ sung lớp bảo vệ cho container. IMDSv2 không thay thế quyền IAM tối thiểu, cô lập runner hoặc kiểm soát đường mạng. Nếu job có thể lấy token IMDSv2 hợp lệ qua đường truy cập được phép, nó vẫn có thể dùng credential tương ứng.

Trên các cloud khác, managed identity hoặc metadata endpoint có quy tắc riêng. Hãy áp dụng hướng dẫn hardening chính thức của nhà cung cấp và xác minh quyền của identity được gắn với máy. Không giả định endpoint, header hay cơ chế token của một cloud áp dụng cho cloud khác.

## 5. Không cấp host identity rộng cho runner chạy mã không tin cậy

Một runner dùng chung cho nhiều loại job có thể được gắn identity để kéo image hoặc ghi log. Nếu identity đó có quyền rộng, mọi job có khả năng tiếp cận credential đều có thể kế thừa quyền của máy. Cách thiết kế tốt hơn là tách vai trò của host khỏi danh tính workload.

Ví dụ, host chỉ cần quyền tối thiểu để đăng ký với control plane hoặc lấy image runner. Job build cần đọc dependency thì nhận token đọc package có thời hạn ngắn. Job publish nhận danh tính ghi vào namespace phát hành. Job deploy nhận danh tính chỉ triển khai một ứng dụng vào một environment đã phê duyệt. Không dùng một instance role có quyền đọc mọi secret và triển khai mọi dịch vụ cho tất cả job.

Nếu runner bắt buộc phải có identity cloud để vận hành, hãy:

- Tách runner pool theo mức tin cậy và nhiệm vụ.
- Dùng identity riêng cho từng pool, không dùng role quản trị chung.
- Giới hạn quyền host identity vào thao tác bootstrap/vận hành thực sự cần.
- Không cho process job đọc credential của agent hoặc host.
- Cấp credential nghiệp vụ qua federation theo danh tính job, không qua identity mặc định của máy.
- Theo dõi API call của host identity để phát hiện job sử dụng quyền ngoài nhiệm vụ.

## 6. Cô lập runner bằng máy ảo tạm thời

Với mã từ pull request ngoài, dependency chưa tin cậy hoặc build có quyền nhạy cảm, runner dạng VM tạm thời tạo ranh giới mạnh hơn container chia sẻ kernel. Mỗi job nhận một VM hoặc môi trường máy mới từ image sạch; sau khi job kết thúc, môi trường bị hủy thay vì tái sử dụng cho job khác.

Mô hình này giúp giảm nguy cơ dữ liệu, tiến trình, credential hoặc thay đổi kernel từ job trước ảnh hưởng job sau. Nó cũng giúp giới hạn việc job đọc filesystem và process của host runner. Tuy nhiên, VM vẫn cần cấu hình đúng: không gắn volume host chứa secret, không cấp metadata identity rộng, không chia sẻ agent credential, không mở network quản trị và không cho job dùng thiết bị hoặc socket host tùy ý.

Các thực hành cần có:

- Tạo VM từ image được quản lý, đã vá và không chứa credential dài hạn.
- Gắn nhãn hoặc ID job để theo dõi vòng đời và audit.
- Cấp CPU, memory, disk và network theo nhu cầu.
- Dùng danh tính tạm thời riêng cho VM hoặc job, giới hạn theo repository/workflow nếu có.
- Giữ runner agent control plane tách khỏi process chạy mã người dùng.
- Hủy VM, disk tạm và credential phiên sau khi hoàn tất; xác minh cleanup thành công.
- Không đưa snapshot của VM chứa dữ liệu job hoặc secret vào image dùng chung.

Runner tạm thời không loại bỏ mọi rủi ro. Một job có thể exfiltrate dữ liệu được cấp trong lúc chạy hoặc lạm dụng quyền hợp lệ của chính job. Vì vậy, vẫn cần hạn chế secret, network egress, artifact và quyền của workload.

## 7. Cô lập container và giảm quyền kernel

Container có ích để chuẩn hóa môi trường, nhưng container chia sẻ kernel với host. Nếu container chạy privileged, có capability rộng hoặc mount host, ranh giới có thể bị phá vỡ. Đối với job không tin cậy, cần cấu hình container theo nguyên tắc ít quyền nhất.

Các kiểm soát thường dùng:

- Chạy non-root và dùng user namespace/rootless mode khi nền tảng hỗ trợ.
- Bỏ toàn bộ Linux capabilities mặc định rồi chỉ thêm capability thật sự cần.
- Không dùng `--privileged`; tránh `CAP_SYS_ADMIN` và capability quản trị tương đương.
- Bật seccomp profile hạn chế syscall và AppArmor/SELinux policy phù hợp.
- Dùng root filesystem read-only; cấp `tmpfs` hoặc volume tạm riêng cho thư mục cần ghi.
- Giới hạn CPU, memory, process count và disk để giảm tác động của job lỗi hoặc độc hại.
- Không chia sẻ PID, IPC hoặc network namespace của host.
- Không mount `/var/run/docker.sock`, containerd socket hoặc socket quản trị host.
- Không mount thư mục home, credential store, `/run`, `/etc` hoặc root filesystem của host.
- Chạy container với filesystem và network riêng cho từng job; hủy sau khi kết thúc.

Ví dụ cấu hình Docker minh họa:

```sh
docker run --rm \
  --user 10001:10001 \
  --read-only \
  --cap-drop ALL \
  --security-opt no-new-privileges:true \
  --security-opt seccomp=ci-job-seccomp.json \
  --pids-limit 256 \
  --memory 4g \
  --cpus 2 \
  --tmpfs /tmp:rw,noexec,nosuid,nodev,size=512m \
  --network ci-job-net \
  --mount type=bind,src="$JOB_WORKSPACE",dst=/workspace,rw \
  ci-runner-job@sha256:APPROVED_DIGEST
```

Đây là mẫu minh họa, cần điều chỉnh theo toolchain và runtime. `$JOB_WORKSPACE` phải là thư mục riêng của job đã được xác minh. Mạng `ci-job-net` cần có policy egress; chỉ đặt tên network riêng không tự chặn metadata endpoint. Không thêm Docker socket hoặc mount host để “sửa nhanh” lỗi build nếu chưa đánh giá quyền thực tế.

## 8. Không chia sẻ Docker socket hoặc container runtime socket

Docker socket thường cho phép client điều khiển daemon chạy với quyền cao trên host. Nếu job có thể gửi lệnh đến daemon, nó có thể yêu cầu tạo container mới với mount hoặc quyền rộng hơn, từ đó truy cập tài nguyên host. Vì vậy, mount `/var/run/docker.sock` vào job tương đương cấp quyền rất lớn, dù container job không chạy root.

Nếu pipeline cần build image, cân nhắc:

- Dùng builder chạy trong VM riêng hoặc dịch vụ build tách biệt.
- Dùng rootless BuildKit hoặc builder có ranh giới quyền phù hợp.
- Cấp quyền build theo job, giới hạn registry và network.
- Không để builder chia sẻ socket điều khiển host với job không tin cậy.
- Dùng daemon hoặc builder tạm thời, xóa trạng thái sau job.
- Nếu buộc phải dùng dịch vụ build từ xa, xác thực client, giới hạn quyền và kiểm tra nguồn build.

Không coi một proxy socket là an toàn chỉ vì nó ẩn API của daemon. Proxy cần allowlist API, kiểm soát đối số và bảo đảm không có thao tác nào cho phép tạo container với host mount, privileged mode hoặc quyền tương đương host. Ưu tiên builder có thiết kế cách ly rõ ràng thay vì tự viết proxy tùy biến.

## 9. Kiểm soát file, process và biến môi trường của host

Job không nên nhìn thấy home directory của tài khoản runner, file cấu hình cloud CLI, SSH key hoặc biến môi trường vận hành. Một số công cụ CI truyền toàn bộ environment host vào container hoặc chạy script trực tiếp dưới tài khoản agent; điều này có thể vô tình làm lộ credential.

Hãy áp dụng:

- Tạo user hệ điều hành riêng cho agent và không dùng tài khoản quản trị.
- Tách process agent khỏi process job bằng user, namespace, VM hoặc dịch vụ trung gian.
- Truyền environment theo allowlist; không kế thừa toàn bộ host environment.
- Không mount home directory, `.ssh`, `.aws`, `.config`, kubeconfig hoặc credential store của host.
- Hạn chế quyền đọc `/proc` và process khác; dùng PID namespace và cấu hình hệ điều hành phù hợp.
- Không để job có quyền đọc file descriptor hoặc socket của agent.
- Giữ runner registration token và control-plane credential trong agent; không đưa vào workspace hoặc biến môi trường job.
- Làm sạch workspace và temporary file sau job, hoặc hủy môi trường tạm thời.

Biến môi trường có thể bị lộ qua debug dump, crash report, child process hoặc `/proc` tùy quyền và cấu hình kernel. Không truyền secret host vào môi trường job chỉ vì công cụ cần một biến có cùng tên. Nếu job cần secret nghiệp vụ, cấp riêng qua secret manager với quyền giới hạn.

## 10. Ngăn truy cập SSH agent và credential helper của host

SSH agent socket cho phép process yêu cầu agent ký xác thực bằng khóa mà không cần đọc private key. Nếu job được mount socket, nó có thể sử dụng danh tính SSH của host trong thời gian agent chấp nhận yêu cầu. Tương tự, credential helper của Git hoặc cloud CLI có thể cung cấp token cho người gọi trong cùng user context.

Không chia sẻ SSH agent socket, Git credential helper, cloud CLI cache hoặc keychain của host với job không tin cậy. Nếu job cần clone repository riêng tư, cấp token read-only hoặc credential ngắn hạn cho đúng repository. Nếu cần SSH, tạo key tạm hoặc certificate ngắn hạn có principal và command restriction phù hợp, rồi thu hồi sau job. Không dùng khóa SSH quản trị của runner để checkout mã cho mọi job.

Kiểm tra cả socket mount và biến môi trường trỏ đến socket như `SSH_AUTH_SOCK`. Xóa biến không đủ nếu socket vẫn được mount và có thể tìm thấy. Ngược lại, không mount socket nhưng để file credential có quyền đọc rộng cũng vẫn gây lộ.

## 11. Bảo vệ Kubernetes service account và pod identity

Runner có thể chạy trong Kubernetes. Pod thường có service account identity; tùy cấu hình, token có thể được tự động mount vào filesystem. Nếu job không cần gọi Kubernetes API, không nên cấp token đó.

Các kiểm soát:

- Đặt `automountServiceAccountToken: false` cho pod/job không cần Kubernetes API.
- Dùng service account riêng cho runner agent và job; không dùng service account quản trị của node hoặc namespace.
- Nếu workload identity được dùng, giới hạn trust theo namespace, service account, audience và workload identity đã được xác minh.
- Cấp token projected ngắn hạn với audience phù hợp khi job thực sự cần API.
- Dùng RBAC quyền tối thiểu; tránh `cluster-admin` và quyền đọc secret toàn namespace.
- Không cho pod job chạy `privileged`, dùng `hostPID`, `hostIPC`, `hostNetwork` hoặc mount hostPath nhạy cảm.
- Áp dụng Pod Security Standards, admission policy và NetworkPolicy theo khả năng cluster.
- Tách namespace hoặc node pool cho job không tin cậy và workload nền tảng.

Ví dụ Pod spec minh họa cho job không cần Kubernetes API:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: isolated-ci-job
spec:
  automountServiceAccountToken: false
  hostNetwork: false
  hostPID: false
  hostIPC: false
  containers:
    - name: job
      image: ci-job@sha256:APPROVED_DIGEST
      securityContext:
        runAsNonRoot: true
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      resources:
        limits:
          cpu: "2"
          memory: 4Gi
```

Đây là ví dụ nền tảng Kubernetes; cần bổ sung volume workspace, seccomp profile, network policy và các trường phù hợp với cluster. Nếu runner agent cần service account token, hãy chạy agent trong workload riêng và không đưa token của agent vào pod chạy mã người dùng.

## 12. Giới hạn network egress từ job

Chặn truy cập metadata qua network là một phần quan trọng của cách ly. Job thường chỉ cần truy cập một số dịch vụ: source control, package registry, artifact store hoặc test endpoint. Nếu job có quyền truy cập mọi địa chỉ, nó có thể thử kết nối metadata service, host management endpoint hoặc hệ thống nội bộ.

Thiết kế egress theo allowlist:

- Chỉ cho phép host và port cần thiết để tải source, dependency và gửi kết quả.
- Chặn các dải địa chỉ link-local và endpoint metadata của cloud từ network namespace của job khi không cần.
- Chặn mạng quản trị, control plane, node management và subnet nội bộ không liên quan.
- Không để DNS tùy ý hoặc proxy chung trở thành đường vòng đến địa chỉ bị chặn.
- Tách network của runner agent khỏi network của job; agent chỉ mở kết nối cần thiết đến CI control plane.
- Ghi log các kết nối bị từ chối và cảnh báo khi job liên tục dò endpoint metadata hoặc host.

Network policy cần được áp dụng ở lớp thực sự kiểm soát đường đi: host firewall, hypervisor/vSwitch, CNI policy, egress gateway hoặc cloud network policy. Một firewall trong container có thể bị bỏ qua nếu container có quyền thay đổi network hoặc dùng host network. Kiểm tra cả IPv4, IPv6, DNS, proxy và route của runner.

Không nên chỉ chặn một địa chỉ metadata cố định nếu nền tảng có endpoint thay thế, proxy hoặc route nội bộ. Dùng tài liệu của nhà cung cấp để xác định toàn bộ đường truy cập và kiểm thử trong môi trường thực tế.

## 13. Tách runner agent khỏi mã của job

Runner agent thường có token hoặc chứng thư để đăng ký runner, nhận job, gửi log và cập nhật trạng thái. Nếu mã job có thể đọc bộ nhớ, file cấu hình hoặc socket của agent, nó có thể chiếm quyền điều khiển runner hoặc giả mạo các job khác.

Các nguyên tắc:

- Chạy agent trong user hoặc service boundary riêng với job process.
- Giữ token điều khiển trong agent và không export vào environment của job.
- Hạn chế quyền của agent; dùng token ngắn hạn hoặc cơ chế đăng ký tạm thời nếu nền tảng hỗ trợ.
- Không cho job truy cập file cấu hình, log nhạy cảm, socket hoặc process của agent.
- Dùng runner ephemeral hoặc tự động deregister và hủy runner sau một job.
- Theo dõi đăng ký runner mới, thay đổi label, thay đổi pool và hoạt động bất thường.
- Không chạy job từ fork trên runner persistent có quyền hoặc dữ liệu của job khác.

Nếu nền tảng yêu cầu agent và job chạy trên cùng máy, hãy dùng cơ chế cách ly mà nền tảng hỗ trợ và kiểm tra quyền filesystem/process. Việc chỉ chạy agent dưới một tài khoản khác có thể chưa đủ nếu job có quyền root hoặc có thể truy cập host namespace.

## 14. Phân vùng runner theo mức độ tin cậy

Không nên dùng một runner pool cho mọi loại công việc. Job từ pull request công khai, build nhánh nội bộ, publish artifact và deploy production có mức tin cậy và quyền khác nhau. Phân vùng runner giúp đặt chính sách mạng, identity, image và lưu trữ phù hợp.

| Nhóm runner | Loại công việc | Ranh giới và quyền cần có |
|---|---|---|
| Untrusted PR | Lint, test và scan mã đề xuất | Runner tạm thời, không có secret phát hành, egress hạn chế, không chia sẻ cache với release |
| Trusted build | Build commit đã hợp nhất và được bảo vệ | VM/container riêng, quyền đọc source và ghi artifact build trong namespace riêng |
| Release/signing | Tạo provenance, ký và publish | Pool tách biệt, signer identity giới hạn, không chạy mã pull request chưa tin cậy |
| Deployment | Triển khai artifact đã xác minh | Runner tạm thời hoặc môi trường deploy riêng, credential ngắn hạn, phê duyệt và quyền theo environment |
| Runner administration | Cập nhật agent, image và cấu hình runner | Chỉ nhóm nền tảng truy cập; không nhận job build thông thường |

Label runner không tự tạo ra ranh giới bảo mật nếu mọi job vẫn chạy trên cùng host hoặc cùng credential. Phải xác minh cách scheduler chọn runner, quyền quản trị label và khả năng job tự yêu cầu pool đặc quyền. Không để input từ pull request chọn runner có quyền cao.

## 15. Metadata proxy và trường hợp job thật sự cần metadata

Một số workload có thể cần metadata không nhạy cảm, ví dụ zone hoặc instance ID để chẩn đoán. Cách đơn giản nhất vẫn là truyền giá trị cần thiết qua cấu hình được kiểm soát thay vì cho job truy cập metadata endpoint đầy đủ.

Nếu phải cung cấp metadata qua proxy:

- Chỉ trả về các trường cụ thể đã được cho phép, không proxy toàn bộ metadata tree.
- Không chuyển tiếp endpoint lấy credential hoặc token phiên.
- Xác thực workload gọi proxy bằng danh tính riêng; không chỉ dựa vào địa chỉ IP.
- Giới hạn audience, namespace, job ID hoặc identity theo chính sách.
- Chặn truy cập trực tiếp từ job đến metadata service gốc.
- Ghi audit cho trường dữ liệu được yêu cầu, workload và kết quả.
- Không để proxy có quyền trả về host credential cho mọi container.

Proxy tự viết có thể tạo thêm bề mặt tấn công. Nếu không có yêu cầu rõ ràng và khả năng kiểm thử, hãy không cấp metadata cho job. Nếu nhà cung cấp cung cấp workload identity hoặc metadata proxy được quản lý, ưu tiên cơ chế có chính sách caller rõ và được hỗ trợ.

## 16. Kiểm thử rằng job không thể tiếp cận tài nguyên host

Không nên kết luận runner an toàn chỉ từ file cấu hình. Cần kiểm thử bằng job kiểm tra có chủ đích trong môi trường không sản xuất, không dùng credential thật. Mục tiêu là xác minh các đường truy cập đã được chặn và bảo đảm việc kiểm tra không tự làm lộ thông tin nhạy cảm.

Các kiểm tra phòng thủ có thể gồm:

- Xác nhận container không nhìn thấy host home, credential directory, SSH key hoặc file cấu hình agent.
- Xác nhận biến môi trường của job không chứa host credential hoặc token control plane.
- Xác nhận job không thể mở Docker/containerd socket hoặc socket quản trị khác.
- Xác nhận job không dùng host PID/network/IPC namespace và không có hostPath nhạy cảm.
- Xác nhận route/network policy chặn metadata endpoint và subnet quản trị theo thiết kế.
- Xác nhận service account token không được mount khi job không cần Kubernetes API.
- Xác nhận process job không thể đọc process environment hoặc file descriptor của agent.
- Xác nhận job sau không nhìn thấy file, cache, process hoặc credential còn sót từ job trước.
- Xác nhận runner và volume được hủy hoặc làm sạch sau khi job hoàn tất.

Kiểm thử metadata nên dùng một môi trường canary không có quyền thật hoặc identity giả với quyền không đáng kể. Xác nhận endpoint bị chặn bằng trạng thái kết nối và log policy, không in nội dung metadata hoặc credential vào job log. Không thử truy xuất credential production để chứng minh khả năng truy cập.

## 17. Giám sát và phát hiện hành vi truy cập host bất thường

Giám sát cần bao phủ cả runner host, network và dịch vụ đích. Một job có thể không lấy được metadata nhưng vẫn thử truy cập nhiều endpoint hoặc tìm socket trên host. Các hành vi này có thể là dấu hiệu mã độc, dependency bị xâm nhập hoặc cấu hình job sai.

Các tín hiệu nên theo dõi:

- Kết nối từ job đến địa chỉ metadata, link-local, subnet quản trị hoặc endpoint host bị cấm.
- Thử mở Docker/containerd socket, SSH agent socket hoặc file credential ngoài workspace.
- Thay đổi mount, namespace, capability, seccomp hoặc cấu hình network bất thường.
- Job cố đọc `/proc` hoặc process khác, truy cập home directory hay credential path của agent.
- Runner đăng ký bất thường, thay đổi label/pool hoặc có nhiều job không liên quan trên cùng host.
- API call của host identity không phù hợp với nhiệm vụ runner.
- Job cố lưu credential vào artifact, cache hoặc log.

Log cần gắn với repository, workflow, run ID, job ID, runner ID và image digest. Không ghi giá trị secret hoặc token. Khi có dấu hiệu xâm nhập, cô lập runner, thu hồi credential có thể bị ảnh hưởng, bảo toàn bằng chứng cần thiết và đánh giá các job chạy trên cùng host hoặc pool.

## 18. Xử lý khi phát hiện job đã truy cập metadata hoặc host credential

Nếu job đã đọc được metadata chứa credential hoặc file credential của host, hãy coi credential đó có khả năng bị lộ. Dừng job và các job cùng ranh giới có thể bị ảnh hưởng; thu hồi hoặc xoay vòng credential tại hệ thống đích; kiểm tra API audit log và xác định hành động đã thực hiện.

Quy trình ứng phó:

1. Cô lập runner khỏi scheduler và network theo quy trình, tránh job mới được gán vào.
2. Ghi nhận runner ID, host/VM identity, image digest, job/run IDs và thời điểm.
3. Thu hồi host credential, metadata-issued session hoặc token bị ảnh hưởng; tạo identity thay thế có quyền hẹp.
4. Kiểm tra log cloud/IAM/registry/secret manager để tìm truy cập bất thường.
5. Xác định job khác chạy cùng host, cache, volume hoặc runner pool có thể đã tiếp cận credential.
6. Quarantine artifact và cache được tạo trong khoảng thời gian nghi ngờ; xác minh provenance và nội dung.
7. Hủy hoặc tái tạo runner từ image sạch; sửa network, mount, namespace và quyền trước khi đưa vào pool.
8. Chạy lại các kiểm tra cách ly bằng canary identity; chỉ mở pool sau khi kiểm soát đạt.
9. Ghi nhận nguyên nhân gốc, bản sao credential, hành động thu hồi và kết quả xác minh.

Nếu credential là danh tính của máy chủ dùng cho nhiều dịch vụ, đánh giá mọi tài nguyên nằm trong quyền của nó. Nếu runner agent token bị lộ, xem xét đăng ký runner trái phép, thay đổi label và khả năng điều khiển job khác. Không chỉ xoay credential cloud nếu đường lộ là runner control plane.

## 19. Checklist thiết kế runner không truy cập host metadata

Trước khi cho phép job không tin cậy chạy trên runner, hãy xác nhận:

- [ ] Host không mang identity cloud rộng hoặc credential quản trị không cần thiết.
- [ ] Metadata service bị chặn khỏi job network namespace nếu job không cần truy cập.
- [ ] Metadata protection của nhà cung cấp được bật và cấu hình đúng; không dựa vào một lớp đơn lẻ.
- [ ] Job không được dùng host network, host PID/IPC hoặc mount host nhạy cảm.
- [ ] Container chạy non-root, không privileged, capabilities được drop và syscall bị giới hạn phù hợp.
- [ ] Docker/containerd socket và socket quản trị không được chia sẻ với job.
- [ ] Home, SSH, cloud CLI, kubeconfig và credential store của host không được mount.
- [ ] Host environment và process/agent credential không được truyền cho job.
- [ ] Kubernetes service account token bị tắt auto-mount khi không cần; RBAC và workload identity được giới hạn.
- [ ] Runner agent được tách khỏi mã job và credential control plane không thể đọc từ job.
- [ ] Runner, workspace, cache và volume được phân vùng theo mức tin cậy; job nhạy cảm dùng môi trường tạm thời.
- [ ] Network egress chỉ cho phép endpoint cần thiết và có log từ chối.
- [ ] Có kiểm thử canary chứng minh đường truy cập host/metadata bị chặn mà không làm lộ credential.
- [ ] Có giám sát, quy trình cô lập runner và thu hồi credential khi phát hiện truy cập bất thường.

## 20. Nguyên tắc áp dụng

Hãy xem metadata service, host identity, runner agent credential, file cấu hình và socket quản trị là tài sản của máy chủ. Job chỉ được tiếp cận những tài nguyên được cấp rõ ràng cho nhiệm vụ của nó. Với mã không tin cậy, ưu tiên runner VM tạm thời; nếu dùng container, giảm quyền kernel, cấm privileged mode và host mount, tách namespace, không chia sẻ socket runtime hoặc credential của host.

Chặn metadata endpoint và mạng quản trị từ job bằng kiểm soát mạng ở lớp phù hợp, đồng thời cấu hình metadata protection và identity tối thiểu trên máy. Tách agent khỏi process job, cấp credential nghiệp vụ qua federation hoặc secret manager theo danh tính job, và kiểm thử từ chính môi trường thực thi. Khi phát hiện job đã tiếp cận host credential, thu hồi credential, cô lập runner, điều tra log và tái tạo môi trường sạch trước khi đưa runner trở lại hoạt động.
