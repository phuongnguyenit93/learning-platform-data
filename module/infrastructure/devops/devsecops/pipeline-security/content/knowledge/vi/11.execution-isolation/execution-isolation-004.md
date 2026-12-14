# Rủi ro của chế độ privileged và gắn Docker socket máy chủ

Pipeline CI/CD thường cần build container image, chạy integration test hoặc khởi tạo dịch vụ phụ trợ. Một cách triển khai tiện lợi là chạy job trong container rồi bật `privileged` hoặc mount Docker socket của máy chủ vào container để job có thể điều khiển Docker daemon. Cách này làm giảm đáng kể ranh giới giữa job và host. Mã build có thể do pull request, dependency hoặc script trong repository điều khiển; nếu mã đó nhận quyền điều khiển daemon hoặc quyền hệ thống rộng, nó có thể tác động đến container khác, filesystem, credential và tài nguyên của máy chủ runner.

`privileged` và Docker socket là hai cơ chế khác nhau nhưng đều có thể trao quyền rất lớn. Privileged mode nới lỏng nhiều giới hạn của container, thường bao gồm capabilities và quyền thiết bị. Docker socket cho phép client gửi yêu cầu đến daemon; daemon thường có quyền quản trị host nên người điều khiển socket có thể yêu cầu daemon thực hiện thao tác vượt khỏi container client. Chỉ bỏ một tùy chọn hoặc đổi mount thành read-only không đủ nếu job vẫn có thể gọi API quản trị của daemon.

Thiết kế an toàn cần xác định job thực sự cần làm gì, tách build khỏi host runtime, dùng builder rootless hoặc builder từ xa trong VM riêng, giới hạn quyền daemon nếu bắt buộc phải cung cấp và không để mã không tin cậy dùng chung host với workload nhạy cảm.

## 1. Container không tự động là ranh giới bảo mật hoàn chỉnh

Container thông thường cô lập một số góc nhìn về process, filesystem, network và tài nguyên, nhưng vẫn dùng kernel của host. Runtime dựa vào namespaces, cgroups, capabilities, seccomp, AppArmor/SELinux và quyền mount để tạo ranh giới. Nếu cấu hình bỏ các giới hạn này, container có thể tiến gần đến quyền của host.

Một job container có thể chạy script từ repository, cài package có hook, thực thi compiler plugin hoặc chạy test do contributor đề xuất. Nếu job được cấp thêm quyền hệ thống, một lỗi trong mã ứng dụng hoặc dependency có thể tác động đến môi trường runner. Điều này đặc biệt nguy hiểm khi runner được tái sử dụng hoặc đồng thời phục vụ nhiều repository.

Các ranh giới cần xem xét riêng:

- **Process và namespace:** job có nhìn thấy process, PID, network hoặc IPC của host không?
- **Filesystem và mount:** job có thể đọc/ghi thư mục host, home, credential, workspace khác hoặc volume quản trị không?
- **Capabilities:** job có quyền quản trị kernel, mount, network hoặc thiết bị không?
- **Syscall và LSM:** seccomp, AppArmor hoặc SELinux có giới hạn hành vi không?
- **Device access:** job có thể mở thiết bị block, thiết bị debug, GPU hoặc thiết bị host khác không?
- **Runtime control:** job có thể điều khiển Docker/containerd hoặc dịch vụ quản trị container khác không?
- **Network:** job có truy cập metadata endpoint, subnet quản trị hoặc API control plane không?

Một cấu hình container chỉ được coi là cách ly khi các đường truy cập này được kiểm soát ở runtime thực tế. Việc container có tên, image riêng hoặc user không phải root không chứng minh nó không thể điều khiển host.

## 2. `privileged` thay đổi điều gì

Trong Docker, tùy chọn `--privileged` yêu cầu runtime cấp cho container quyền rộng hơn nhiều so với cấu hình thông thường. Tùy phiên bản runtime và hệ điều hành, chế độ này có thể cấp gần như toàn bộ Linux capabilities, mở quyền truy cập nhiều thiết bị của host, nới lỏng device restrictions và thay đổi một số giới hạn bảo vệ mặc định. Nó thường được dùng để chạy system tool, Docker daemon bên trong container hoặc tác vụ cần tương tác sâu với kernel.

Không nên hiểu `privileged` là một capability đơn lẻ. Đây là chế độ cấu hình tổng hợp, tác động đến nhiều lớp bảo vệ cùng lúc. Vì vậy, rất khó review theo nguyên tắc least privilege: người vận hành không thể dễ dàng trả lời chính xác job cần quyền nào và quyền nào đang được cấp thừa.

Các rủi ro thường gặp:

- Container có thêm quyền kernel và thiết bị mà job build thông thường không cần.
- Một lỗi trong process có thể khai thác bề mặt host rộng hơn.
- Job có thể thao tác với thiết bị hoặc mount mà container bình thường không được phép.
- Cấu hình privileged thường đi kèm các ngoại lệ khác như hostPath, host namespace hoặc quyền quản trị runtime.
- Runner persistent có thể bị thay đổi trạng thái và ảnh hưởng đến job chạy sau.
- Mã không tin cậy có thể sử dụng quyền cao trong khi job đang giữ token, secret hoặc credential.

Không phải mọi runtime đều triển khai `privileged` giống hệt nhau. Cần xem tài liệu và cấu hình của runtime cụ thể. Dù vậy, với pipeline, nên coi `privileged` là ngoại lệ có rủi ro cao và không bật cho job xử lý mã chưa tin cậy.

## 3. Vì sao Docker socket của host có quyền rất lớn

Docker daemon thường chạy với quyền root trên Linux host hoặc với quyền điều khiển môi trường container tương đương trên nền tảng tương ứng. Docker client không tự tạo container; nó gửi yêu cầu qua API đến daemon. Nếu job có thể truy cập Unix socket như `/var/run/docker.sock`, job có thể yêu cầu daemon tạo, chạy, dừng hoặc cấu hình container.

Một client có quyền gọi API quản trị daemon có thể yêu cầu daemon thực hiện thao tác trên tài nguyên mà client container không trực tiếp nhìn thấy. Tùy cấu hình, điều đó có thể bao gồm tạo container với bind mount vào filesystem host, truy cập network của host, đọc image/volume khác hoặc thay đổi container đang chạy. Vì daemon thực hiện thao tác bằng quyền của chính nó, ranh giới UID của container client không còn là biện pháp bảo vệ đủ mạnh.

Do đó, quyền truy cập Docker socket thường được xem gần tương đương quyền quản trị host. Không cấp socket cho job chỉ vì nó cần chạy lệnh `docker build` hoặc `docker compose`. Hãy chọn builder được thiết kế cho CI, hoặc chuyển thao tác build sang một máy/VM chuyên dụng.

## 4. Bind mount Docker socket không giống mount một file dữ liệu

Unix domain socket là endpoint giao tiếp. Khi job kết nối đến socket, nó có thể gửi request theo Docker Engine API. Quyền truy cập socket vì vậy cấp khả năng yêu cầu daemon hành động; đây không đơn thuần là quyền đọc một file.

Một số cấu hình mount socket ở chế độ read-only, ví dụ `-v /var/run/docker.sock:/var/run/docker.sock:ro`. Cờ read-only ở mount không biến Docker API thành API chỉ đọc. Nó chủ yếu hạn chế thao tác filesystem đối với mount point; client vẫn có thể kết nối và gửi request nếu quyền socket và daemon cho phép. Muốn giới hạn API phải dùng cơ chế authorization/API proxy có allowlist thật sự, không dựa vào mount flag.

Quyền Unix socket cũng cần được đánh giá. Trên nhiều hệ thống, socket thuộc `root` và một nhóm như `docker`; thành viên nhóm đó có thể điều khiển daemon. Đưa user job vào nhóm `docker` thường trao quyền rất rộng, dù user không có UID 0.

## 5. So sánh privileged mode và Docker socket binding

Hai cách có điểm khác nhau nhưng cùng có thể phá vỡ cách ly host:

| Cơ chế | Quyền được mở rộng | Rủi ro chính | Hướng xử lý |
|---|---|---|---|
| `privileged: true` | Nới lỏng nhiều giới hạn của container, capabilities và device access | Job có bề mặt tương tác kernel/host lớn | Tránh dùng; xác định quyền cụ thể hoặc chuyển sang VM riêng |
| Mount Docker socket host | Điều khiển daemon của host qua API | Daemon có thể thực hiện thao tác với quyền host | Không mount cho job; dùng builder riêng hoặc API hẹp có authorization |
| Thêm user vào nhóm `docker` | Cho phép kết nối socket theo quyền nhóm | Quyền tương đương người điều khiển daemon | Không thêm user job; tách runtime hoặc builder |
| Docker-in-Docker privileged | Chạy daemon bên trong job nhưng thường cần quyền đặc biệt | Job có quyền cao; cấu hình network/storage có thể phức tạp | Chỉ dùng trên runner/VM tạm thời riêng nếu không có lựa chọn phù hợp hơn |
| Remote Docker daemon | Điều khiển daemon qua network API | Credential hoặc endpoint bị lộ có thể cho quyền quản trị daemon từ xa | TLS/mTLS, network isolation, authorization và daemon chuyên dụng |

Không nên coi Docker-in-Docker (DinD) là an toàn mặc định. Nó tránh việc job gọi trực tiếp daemon host nếu daemon thực sự chạy trong môi trường riêng, nhưng cách triển khai phổ biến có thể yêu cầu privileged mode và vẫn tạo rủi ro nếu daemon dùng chung kernel/host hoặc runner persistent. Phải đánh giá ranh giới VM, quyền, storage và network của daemon đó.

## 6. Những đường tác động từ socket đến host

Khi job có quyền điều khiển Docker daemon, các nhóm tác động có thể gồm:

- **Filesystem:** daemon có thể mount các đường dẫn host vào container mới hoặc thao tác với volume do host quản lý.
- **Process:** daemon có thể khởi chạy container và tiến trình khác với cấu hình do client yêu cầu.
- **Network:** daemon có thể kết nối container vào network của host hoặc network nội bộ mà job ban đầu không được cấp.
- **Credential:** container mới có thể được cấu hình để đọc file credential hoặc socket mà host cho phép daemon mount.
- **Image và volume:** job có thể đọc, ghi, xóa hoặc thay đổi image/volume mà các job khác sử dụng.
- **Runner integrity:** job có thể thay đổi cấu hình runtime, cache, container nền hoặc dữ liệu phục vụ job tiếp theo.

Tác động cụ thể phụ thuộc daemon rootless/rootful, user namespace, authorization plugin, filesystem permission, network và cấu hình host. Không giả định mọi daemon đều có quyền như nhau; hãy kiểm tra identity thực tế của daemon và phạm vi tài nguyên mà daemon quản lý.

## 7. Rủi ro khi runner được chia sẻ hoặc tái sử dụng

Nếu runner xử lý pull request không tin cậy rồi tiếp tục chạy job release, một lần truy cập privileged/socket có thể làm nhiễm môi trường cho các lần chạy sau. Job có thể thay đổi image cache, volume, cấu hình daemon, binary trên host hoặc trạng thái runner agent. Việc xóa workspace không đảm bảo khôi phục host về trạng thái sạch.

Rủi ro tăng khi:

- Nhiều repository hoặc nhóm có mức tin cậy khác nhau dùng chung runner.
- Runner có credential cloud, registry hoặc deployment tồn tại lâu.
- Cache và volume được chia sẻ giữa job.
- Job chạy song song và có thể nhìn thấy container/network của nhau.
- Runner agent và job process dùng chung user hoặc filesystem.
- Cleanup chỉ chạy trong bước cuối và có thể bị bỏ qua khi job bị kill.

Với job có khả năng chạy mã ngoài, ưu tiên runner ephemeral hoặc VM tạm thời. Nếu buộc phải dùng runner persistent, phân vùng theo trust domain, tách user/volume/network, không cấp host socket và có quy trình tái tạo runner sau dấu hiệu bất thường.

## 8. Anti-pattern: mount Docker socket vào job build

Ví dụ sau là cấu hình rủi ro cao trên Linux host:

```sh
# KHÔNG dùng cho job xử lý mã không tin cậy
docker run --rm \
  --privileged \
  -v /var/run/docker.sock:/var/run/docker.sock \
  -v "$PWD:/workspace" \
  ci-builder:latest
```

Job vừa được cấp privileged mode vừa được truy cập daemon host. Nó có thể điều khiển daemon và có nhiều quyền kernel/thiết bị hơn mức cần thiết. Việc mount workspace hiện tại cũng cần được đánh giá vì job có thể sửa file trên host thông qua volume.

Không khắc phục bằng cách chỉ thêm `:ro` vào socket mount, đổi tên container hoặc chạy client dưới UID khác. Các thay đổi đó không loại bỏ quyền gọi Docker API nếu socket vẫn có thể truy cập. Cần bỏ đường điều khiển daemon host hoặc chuyển nó sang một ranh giới được thiết kế riêng.

## 9. Các lựa chọn thay thế để build container image

Có nhiều cách build image mà không cần trao Docker socket host cho job:

| Phương án | Cách hoạt động | Điểm cần kiểm soát |
|---|---|---|
| Rootless BuildKit | Builder chạy dưới user không đặc quyền và dùng cơ chế rootless | User namespace, cache, network, secret mount và quyền publish |
| Rootless Buildah/Podman | Công cụ build image không cần daemon rootful theo cấu hình phù hợp | Storage driver, user namespace, network và filesystem permission |
| Remote builder cô lập | Job gửi build context đến builder riêng qua API xác thực | Builder identity, source provenance, quyền theo job và dọn môi trường |
| VM builder tạm thời | Mỗi build chạy trong VM riêng, daemon chỉ phục vụ VM đó | Image VM, metadata identity, network, volume và vòng đời VM |
| Dịch vụ build được quản lý | Nhà cung cấp thực hiện build trong môi trường được quản lý | Trust policy, service account, log, provenance và quyền artifact |

Không có lựa chọn nào tự động an toàn. Builder vẫn thực thi Dockerfile hoặc build script do repository cung cấp, nên cần giới hạn secret, egress và cache. Với mã pull request ngoài, builder phải tách khỏi credential phát hành và môi trường production.

## 10. Rootless BuildKit và builder không dùng daemon host

Rootless BuildKit có thể chạy builder dưới user không đặc quyền, giảm nhu cầu cấp quyền root cho daemon trên host. Trong CI, có thể chạy BuildKit trong container hoặc VM riêng, truyền build context qua một kênh có kiểm soát và xuất image qua registry. Cấu hình chính xác phụ thuộc kernel, snapshotter, user namespace và runtime.

Khi triển khai rootless builder:

- Dùng image builder được ghim theo digest và cập nhật theo quy trình.
- Chạy dưới UID/GID riêng, không có quyền quản trị host.
- Không mount Docker socket hoặc credential directory của host.
- Dùng secret mount tạm thời cho dependency riêng tư; không truyền secret qua `ARG`/`ENV` hoặc build context.
- Giới hạn network egress và quyền đọc/ghi registry.
- Phân vùng cache theo repository và trust domain.
- Ghi provenance gắn với commit, workflow, builder identity và artifact digest.
- Hủy builder hoặc workspace sau job nếu mức tin cậy yêu cầu.

Rootless không có nghĩa là không còn rủi ro. Job vẫn có thể thực thi mã độc trong builder, đầu độc cache của chính trust domain hoặc lấy secret mà job được cấp. Hãy tách build không tin cậy khỏi publish/sign/deploy và chỉ quảng bá artifact sau khi kiểm tra.

## 11. Remote builder cần ranh giới và xác thực riêng

Remote builder có thể giúp tách daemon khỏi runner điều phối. Tuy nhiên, API builder là bề mặt điều khiển nhạy cảm. Nếu mọi job dùng chung một credential quản trị builder, việc chuyển socket thành TCP API chỉ thay đổi giao thức, không giảm quyền.

Một thiết kế remote builder cần:

- Endpoint chỉ truy cập qua network riêng hoặc gateway có xác thực.
- TLS và xác thực client mạnh, ưu tiên workload identity hoặc credential ngắn hạn.
- Authorization theo repository, workflow, job hoặc tenant; giới hạn thao tác và tài nguyên.
- Builder ephemeral hoặc workspace tách biệt giữa job.
- Không chia sẻ cache ghi được giữa job khác trust domain.
- Không mount host path hoặc socket host vào build container.
- Giới hạn egress, CPU, memory, disk và thời gian chạy.
- Log/audit ghi job ID, source revision, builder identity, cache và artifact digest.
- Xóa dữ liệu tạm và credential sau khi job kết thúc.

Nếu builder API không hỗ trợ quyền theo job, hãy đặt gateway hoặc pool builder riêng theo trust domain. Không mở cổng Docker API không xác thực trên network nội bộ; network private không thay thế xác thực và authorization.

## 12. Khi nào Docker-in-Docker có thể được cân nhắc

Một số toolchain hoặc test yêu cầu Docker daemon thực sự. DinD có thể chạy daemon trong container dịch vụ riêng thay vì dùng socket host. Tuy nhiên, nhiều cấu hình DinD yêu cầu privileged mode để truy cập tính năng kernel hoặc storage driver. Điều đó làm tăng rủi ro đối với host chạy service container.

Chỉ cân nhắc DinD khi:

- Runner là VM hoặc máy tạm thời dành riêng cho một job hoặc một trust domain.
- Daemon trong job không chia sẻ socket với daemon host.
- Job không xử lý mã không tin cậy cùng với secret hoặc credential nhạy cảm.
- Network và storage của daemon được giới hạn, không mount thư mục host tùy ý.
- Image DinD được ghim theo digest và cập nhật thường xuyên.
- Credential registry chỉ có quyền cần thiết và thời hạn ngắn.
- Runner/VM bị hủy sau job và không tái sử dụng trạng thái daemon.

Nếu DinD cần privileged mode, phải đánh giá nó như một ngoại lệ quyền cao. Tách runner khỏi các workload khác và không coi service container là ranh giới VM độc lập.

## 13. Socket proxy không tự động biến daemon thành an toàn

Một proxy có thể đứng giữa job và Docker API để giới hạn endpoint được gọi. Đây chỉ là biện pháp hữu ích nếu proxy thực sự hiểu API, kiểm tra request và chặn thao tác nguy hiểm. Một proxy chỉ chuyển tiếp TCP hoặc chỉ ẩn một số lệnh trong giao diện CLI không tạo ra authorization đáng tin cậy.

Nếu phải dùng proxy:

- Chỉ bật các API cần thiết; mặc định từ chối endpoint khác.
- Xác thực caller theo job identity, không chỉ theo địa chỉ IP.
- Kiểm tra HTTP method, API path, request body, mount, network và runtime flags.
- Chặn tạo container privileged, host PID/network, hostPath, device access và bind mount nhạy cảm.
- Không cho phép tạo container tùy ý có thể truy cập socket hoặc tài nguyên host khác.
- Giới hạn image, registry, volume và network theo policy.
- Ghi audit request và quyết định cho phép/từ chối.
- Kiểm thử bypass qua API version khác, endpoint ít dùng hoặc trường cấu hình lồng nhau.

Việc allowlist một số API Docker phức tạp vì nhiều endpoint có thể tạo ra tác động tương đương. Nếu không thể chứng minh proxy chặn được các đường tương đương, không cung cấp quyền điều khiển daemon host cho job. Ưu tiên builder chuyên dụng có giao diện hẹp hơn Docker Engine API.

## 14. Docker socket qua TCP và bảo vệ endpoint từ xa

Docker daemon có thể được cấu hình lắng nghe TCP. Nếu endpoint không có TLS hoặc authorization phù hợp, bất kỳ máy nào truy cập được có thể điều khiển daemon. Không bind Docker API vào `0.0.0.0` hoặc mạng nội bộ rộng với giả định rằng firewall sẽ luôn bảo vệ nó.

Nếu buộc phải dùng TCP endpoint:

- Bật TLS với xác thực client; quản lý và xoay vòng certificate.
- Bind vào interface/network riêng, không công khai ra Internet.
- Áp dụng firewall/security group chỉ cho builder client được phép.
- Dùng authorization plugin hoặc gateway có policy theo caller và API operation.
- Không chia sẻ client certificate có quyền quản trị giữa các repository/job.
- Giới hạn thời gian credential và theo dõi kết nối, API call.
- Đánh giá daemon identity và phạm vi quyền của daemon host.

TLS bảo vệ kênh và xác thực peer; nó không tự giới hạn quyền của client đã xác thực. Nếu certificate đại diện cho quyền quản trị toàn daemon, job vẫn có thể gây tác động lớn. Authorization phải được thiết kế riêng.

## 15. Không nhầm quyền read-only với API chỉ đọc

Có hai lớp thường bị nhầm:

- Read-only mount giới hạn thao tác filesystem trên mount point.
- Read-only API policy giới hạn những hành động mà client được phép gọi.

Với Unix socket, client cần kết nối đến endpoint để gửi request. Mount socket `:ro` không tự tạo danh sách API chỉ đọc. Tương tự, việc đặt workspace ở chế độ read-only không giới hạn daemon nếu job vẫn có quyền yêu cầu daemon tạo container hoặc mount tài nguyên khác.

Nếu cần quan sát Docker daemon, dùng công cụ monitoring/API có quyền đọc được thiết kế riêng hoặc export metrics/log. Không cấp socket quản trị rồi hy vọng client chỉ gọi lệnh `docker ps`.

## 16. Kubernetes: privileged container và mount Docker socket qua hostPath

Trên Kubernetes, `securityContext.privileged: true` có thể cấp quyền rộng cho container. Một Pod cũng có thể mount socket runtime của node hoặc Docker socket qua `hostPath`. Khi đó, container có thể điều khiển runtime trên node và tác động đến các workload khác, tùy runtime và cấu hình node.

Các cấu hình cần tránh cho job CI thông thường:

- `privileged: true`.
- `hostPath` trỏ đến `/var/run/docker.sock`, containerd socket hoặc thư mục quản trị node.
- `hostPID`, `hostNetwork`, `hostIPC` nếu không có nhu cầu được phê duyệt.
- `allowPrivilegeEscalation: true` và capabilities rộng.
- Service account có quyền quản trị cluster hoặc đọc secret rộng.

Ví dụ Pod job với quyền hạn chế:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: ci-build
spec:
  automountServiceAccountToken: false
  hostNetwork: false
  hostPID: false
  hostIPC: false
  containers:
    - name: build
      image: build-tool@sha256:APPROVED_DIGEST
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        privileged: false
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
        seccompProfile:
          type: RuntimeDefault
      resources:
        limits:
          cpu: "2"
          memory: 4Gi
```

Đây là ví dụ cấu hình cơ bản; cần thêm workspace volume riêng, NetworkPolicy, Pod Security Admission và chính sách node phù hợp. Nếu build cần daemon, dùng builder service hoặc VM chuyên dụng thay vì mount socket của node vào Pod.

## 17. Admission policy để ngăn cấu hình nguy hiểm

Trong cluster Kubernetes, nên có admission policy kiểm tra Pod được tạo bởi runner controller. Policy có thể từ chối workload CI thông thường nếu có privileged mode, hostPath nhạy cảm, host namespace, capability bị cấm hoặc service account không được phê duyệt.

Các điểm cần kiểm soát:

- Chỉ namespace/node pool dành riêng mới được chạy workload có ngoại lệ.
- Chặn hostPath đến Docker/containerd socket và thư mục hệ thống nhạy cảm.
- Chặn privileged container và capability quản trị theo baseline.
- Bắt buộc non-root, no privilege escalation và seccomp profile khi tương thích.
- Chỉ cho phép service account đã được định nghĩa; tắt auto-mount token nếu không cần.
- Giới hạn image registry và yêu cầu digest thay vì tag mutable cho runner/build image.
- Ghi audit policy violation và người/automation tạo Pod.

Không chỉ dựa vào cấu hình trong YAML do repository cung cấp. Admission controller cần thực thi policy ở cluster, vì job có thể sửa manifest trước khi gửi hoặc chọn một template khác.

## 18. Phân vùng runner theo trust domain

Nếu một tác vụ thật sự cần privileged mode hoặc Docker daemon, đặt nó trong pool riêng. Không chạy pull request từ fork trên cùng host với job release hoặc deploy. Runner pool nên có identity, network, cache, image và vòng đời riêng.

| Pool | Công việc | Chính sách |
|---|---|---|
| PR/untrusted | Lint, test và scan mã đề xuất | Không privileged, không host socket, không secret phát hành, runner ephemeral |
| Protected build | Build từ commit đã hợp nhất và được bảo vệ | Builder rootless hoặc VM riêng, cache protected, quyền artifact giới hạn |
| Container build | Build image cần daemon hoặc tính năng kernel đặc biệt | Builder/VM chuyên dụng, không dùng socket host của runner điều phối |
| Release/signing | Ký và publish artifact | Runner riêng, identity ký giới hạn, artifact digest/provenance đã xác minh |
| Deploy | Triển khai vào environment | Runner hoặc agent deploy riêng, credential ngắn hạn và approval |
| Runner administration | Cập nhật daemon, agent và image runner | Chỉ nhóm nền tảng quản trị; không nhận job build thông thường |

Label runner không tạo ra cách ly nếu mọi pool dùng chung host, daemon, socket hoặc credential. Cần kiểm tra scheduler, quyền chọn label và cấu hình thực tế của node.

## 19. Quản lý credential của Docker daemon và registry

Job build image có thể cần đăng nhập registry để kéo base image hoặc đẩy kết quả. Không lưu credential registry trong image builder, Docker config dùng chung hoặc home directory của host. Cấp token ngắn hạn cho đúng job và giới hạn repository/action.

Thực hành:

- Dùng workload identity/OIDC để lấy credential ngắn hạn khi registry hỗ trợ.
- Tách quyền pull base image khỏi quyền push image phát hành.
- Chỉ cho phép push vào namespace/repository của dự án.
- Không đưa token vào command-line argument hoặc log.
- Dùng Docker credential helper tạm thời trong workspace riêng, không dùng helper của host.
- Xóa config tạm và credential sau job; hủy runner nếu có nguy cơ lưu sót.
- Không để job untrusted truy cập credential của daemon/builder hoặc registry release.

Nếu daemon cần credential để pull image, hãy cấp cho daemon/builder qua cơ chế được quản lý. Không vì daemon cần xác thực mà chia sẻ toàn bộ `~/.docker/config.json` của host với job.

## 20. Kiểm tra cấu hình và quyền hiệu lực

Review file workflow hoặc lệnh `docker run` là cần thiết nhưng chưa đủ. Runtime có thể thêm mount, capability, network hoặc quyền từ daemon config, runner controller và host. Hãy kiểm tra trạng thái thực tế.

Danh sách kiểm tra:

- Container có `Privileged=true` hay không.
- Capabilities hiệu lực, bounding set và `NoNewPrivs`.
- Các mount, đặc biệt `/var/run/docker.sock`, containerd socket, `/`, `/run`, home và credential directories.
- PID/network/IPC namespace và host namespace flags.
- Device mappings và quyền mở thiết bị.
- User, supplementary groups và user namespace mapping.
- Seccomp profile, AppArmor/SELinux enforcement.
- Daemon identity, socket permission, API listener và authorization plugin.
- Network route từ job đến daemon, metadata và subnet quản trị.
- Runner pool, cache namespace và các job khác có thể chia sẻ host.

Có thể dùng cấu hình inspection của Docker hoặc Kubernetes để xác nhận trạng thái container/Pod; không in secret hoặc nội dung credential ra log. Với socket, kiểm tra cả mount và khả năng gọi API. Một socket không xuất hiện trong `docker inspect` của job không có nghĩa job không thể truy cập qua proxy hoặc endpoint TCP khác.

## 21. Kiểm thử phòng thủ trong môi trường an toàn

Tạo một job canary không có secret thật và không có quyền cloud/production để xác minh policy. Mục tiêu là chứng minh job không thể điều khiển daemon host hoặc nhận privileged access.

Kiểm tra có thể gồm:

- Xác nhận `/var/run/docker.sock` và containerd socket không được mount vào job không tin cậy.
- Xác nhận user job không thuộc nhóm có quyền truy cập socket host.
- Xác nhận Docker API remote không thể truy cập từ network job nếu không được phép.
- Xác nhận container không chạy privileged và capabilities đã bị drop theo policy.
- Xác nhận hostPath, host namespace và device mapping không xuất hiện ngoài allowlist.
- Xác nhận job không thể đọc home, credential store hoặc file cấu hình daemon của host.
- Xác nhận builder riêng không chia sẻ cache/workspace với job khác trust domain.
- Xác nhận runner/VM được hủy hoặc làm sạch sau job.

Không thử tạo container mount host hoặc truy cập dữ liệu thật trên runner production để chứng minh rủi ro. Dùng môi trường thử nghiệm, identity giả và tài nguyên canary. Ghi kết quả pass/fail cùng runner image digest, runtime version và policy version.

## 22. Xử lý khi phát hiện job đã dùng privileged mode hoặc host socket

Nếu một job không tin cậy đã chạy privileged hoặc có thể gọi Docker daemon host, hãy coi runner có khả năng đã bị tác động. Dừng job và ngăn scheduler cấp thêm việc cho runner; xác định các job khác chạy cùng host, daemon hoặc volume trong khoảng thời gian liên quan.

Quy trình ứng phó:

1. Ghi nhận runner ID, host/VM ID, workflow, run ID, commit và thời gian.
2. Cô lập runner khỏi scheduler và network; không tái sử dụng host cho job đặc quyền.
3. Xác định privileged flag, socket mount, daemon endpoint, user/group, capabilities và host mounts thực tế.
4. Kiểm tra daemon events, runtime logs, container/volume/image changes và audit host.
5. Đánh giá credential mà runner hoặc daemon có thể truy cập; revoke/rotate nếu có khả năng lộ.
6. Kiểm tra artifact, cache và image được tạo trong khoảng thời gian nghi ngờ; quarantine nếu cần.
7. Tái tạo runner từ image sạch hoặc VM mới, cập nhật policy và bỏ đường socket/privileged không cần thiết.
8. Chạy canary verification trước khi mở lại pool.
9. Ghi lại nguyên nhân, phạm vi, quyết định và biện pháp ngăn tái diễn.

Không chỉ xóa container của job rồi tiếp tục dùng host. Nếu daemon đã có quyền thao tác filesystem hoặc trạng thái host, cần đánh giá tính toàn vẹn của máy và tái tạo khi không thể chứng minh máy sạch.

## 23. Checklist trước khi cho job chạy trên Docker runner

Trước khi chạy pipeline trên runner có Docker/container runtime, hãy xác nhận:

- [ ] Job không dùng `privileged` nếu không có ngoại lệ được phê duyệt.
- [ ] Không mount Docker/containerd socket của host vào job xử lý mã không tin cậy.
- [ ] User job không thuộc nhóm `docker` hoặc nhóm quản trị runtime trên host.
- [ ] Không dùng hostPath, host PID/network/IPC hoặc thiết bị host ngoài allowlist.
- [ ] Container chạy non-root, drop capabilities và dùng seccomp/LSM phù hợp.
- [ ] Root filesystem và workspace được giới hạn; không mount credential/home của host.
- [ ] Build image dùng rootless builder, remote builder hoặc VM chuyên dụng khi phù hợp.
- [ ] Nếu dùng DinD, daemon nằm trong runner/VM riêng và không chia sẻ socket host.
- [ ] Remote Docker API được bảo vệ bằng TLS, authentication, authorization và network policy.
- [ ] Socket proxy nếu có thực thi allowlist API và chặn các request tương đương quyền host.
- [ ] Registry credential ngắn hạn, quyền pull/push tách biệt và không lưu trong image.
- [ ] Runner pool được phân vùng theo mức tin cậy và runner nhạy cảm có vòng đời ephemeral.
- [ ] Admission policy chặn Pod privileged hoặc hostPath không được phép.
- [ ] Quyền hiệu lực được kiểm tra bằng inspection và canary job.
- [ ] Có runbook cô lập runner, thu hồi credential và tái tạo host khi phát hiện lạm dụng.

## 24. Nguyên tắc áp dụng

Không cấp `privileged` hoặc Docker socket host cho job chỉ vì nó cần build container. Privileged mode mở rộng nhiều quyền kernel và thiết bị; Docker socket cho phép điều khiển daemon thường có quyền quản trị host. Mount socket ở chế độ read-only không biến Docker API thành API chỉ đọc, và thêm user vào nhóm `docker` cũng không tạo ra ranh giới an toàn.

Ưu tiên builder rootless, BuildKit/Buildah không dùng daemon host, remote builder có authorization hoặc VM tạm thời dành riêng cho build. Nếu cần DinD hay quyền đặc biệt, tách runner khỏi workload khác, giới hạn network/credential/cache, hủy môi trường sau job và yêu cầu phê duyệt ngoại lệ. Kiểm tra quyền thực tế ở runtime, ngăn job untrusted tiếp cận daemon và có quy trình cô lập/tái tạo runner khi phát hiện lạm dụng. Đây là cách giữ hoạt động build linh hoạt mà vẫn bảo vệ host runner và các bước phát hành có quyền cao.
