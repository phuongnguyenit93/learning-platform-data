# Điều chỉnh seccomp theo hành vi thực tế của ứng dụng

## Mục tiêu học tập và bối cảnh

Trong chương **Chính sách kernel** của module `DEVSECOPS_CONTAINER_SECURITY`, bài này hướng dẫn thiết kế, kiểm thử và vận hành **seccomp profile dựa trên những system call (*syscall*) mà ứng dụng container thực sự cần**. Đây là bước chuyển từ cách làm “bật một bộ lọc chung rồi hy vọng không có lỗi” sang một quy trình có bằng chứng: **quan sát hành vi → xác định nhu cầu → giới hạn syscall → kiểm thử âm/dương → triển khai dần → giám sát và cập nhật**.

Module tập trung bảo mật container suốt chu trình **build, phân phối và vận hành**, bao gồm image tối giản, quét lỗ hổng, SBOM, registry, đặc quyền Linux, secrets, chính sách Pod/Kubernetes, runtime monitoring và ứng phó sự cố. Seccomp bổ sung một lớp giảm thiểu rủi ro **tại ranh giới giữa process trong container và kernel của node**. Nó không thay thế image signing, vá lỗi, kiểm soát danh tính hay cách ly mạng.

Sau bài học, người học có thể:

1. Giải thích cơ chế seccomp-BPF, những gì bộ lọc có thể quan sát, hành động có thể trả về và các giới hạn thiết kế.
2. Phân biệt `RuntimeDefault`, `Localhost`, `Unconfined` trên Kubernetes và seccomp profile khi chạy Docker độc lập.
3. Lập danh sách syscall theo **đường chạy thực tế** của ứng dụng: khởi động, tải thư viện, xử lý request, kết nối mạng, thực hiện tác vụ nền, nhận signal và tắt tiến trình.
4. Chuyển dữ liệu quan sát thành policy theo nguyên tắc đặc quyền tối thiểu, tránh cho phép mọi syscall chỉ vì xuất hiện một lần mà chưa rõ nguyên nhân.
5. Thiết kế phép thử xác nhận chức năng hợp lệ vẫn chạy và hành vi bị cấm được kernel từ chối, đồng thời biết cách xử lý lỗi `EPERM`, `ENOSYS`, crash hoặc sự khác biệt giữa node/runtime.
6. Xây quy trình phân phối profile trên node, canary rollout, quản lý ngoại lệ, giám sát và ứng phó khi có vấn đề.

> **Nguyên tắc:** Seccomp chỉ nên cho phép những syscall **được xác minh cần thiết**, nhưng cắt bỏ quá nhanh các syscall thiết yếu có thể làm ứng dụng lỗi lúc khởi động hoặc trong tình huống hiếm. **Một profile “chặt” nhưng chưa kiểm thử không đồng nghĩa an toàn hoặc sẵn sàng vận hành.**

## 1. Vì sao seccomp quan trọng với bảo mật container?

Một process thực hiện phần lớn thao tác đặc quyền thông qua **system call** để yêu cầu kernel làm việc: mở file, thiết lập socket, tạo tiến trình, thay quyền, quản lý memory mapping hoặc thao tác tài nguyên. Container thường chia sẻ kernel với node, nên một lỗ hổng trong ứng dụng hoặc thư viện có thể tạo cơ hội gửi các syscall mà chức năng bình thường không bao giờ cần.

**Seccomp** (*secure computing*) với chế độ **seccomp filtering** cho phép kernel đánh giá mỗi lời gọi syscall của process bằng bộ lọc BPF được nạp trước đó. Bộ lọc có thể **cho phép**, **từ chối với mã lỗi**, **ghi log**, **kết thúc process/thread** hoặc dùng một số cơ chế xử lý đặc biệt tùy kernel/runtime. Trong hệ sinh thái container, seccomp profile được container runtime chuyển thành bộ lọc cho các process của container.

```mermaid
flowchart LR
    IN[Input / request từ bên ngoài] --> APP[Process ứng dụng trong container]
    APP -->|syscall số N + đối số| FILTER[Seccomp filter trong kernel]
    FILTER -->|ALLOW| KERNEL[Kernel xử lý syscall]
    FILTER -->|ERRNO / KILL / TRAP| DENY[Chặn hoặc trả lỗi]
    KERNEL --> RESOURCE[File / network / process / memory]
    APP -.-> ID[UID/GID + Linux capabilities]
    APP -.-> LSM[AppArmor / SELinux]
    APP -.-> NS[Namespaces + cgroups]
```

Sơ đồ minh họa **các lớp bảo vệ bổ trợ**; seccomp không thay các kiểm tra quyền file, capabilities hay LSM do kernel thực hiện. Một syscall được `ALLOW` chỉ có nghĩa **đã qua bộ lọc seccomp**, không bảo đảm thao tác đó được các kiểm tra còn lại cho phép.

### 1.1. Threat scenario cần được giảm thiểu

Giả sử `catalog-api` chạy trong một Pod thường, nhận HTTP qua ingress và truy cập database. Nếu ứng dụng có lỗ hổng dẫn đến thực thi mã dưới UID của tiến trình, actor có thể thử dùng những syscall không phục vụ chức năng HTTP/database. Khi seccomp profile từ chối các nhóm syscall nhạy cảm không cần thiết, một số đường tấn công bị thu hẹp, dù lỗi ứng dụng vẫn phải được sửa và các quyền file/IAM/network vẫn cần giới hạn.

Một threat statement hữu ích:

> **T-SYSCALL-01:** Actor khai thác lỗi xử lý input, giành quyền chạy mã trong process `catalog-api`. Nếu runtime cho phép những syscall tương tác kernel ngoài chức năng ứng dụng, actor có thể thử sử dụng bề mặt kernel/namespace/thiết bị không cần thiết, làm tăng nguy cơ ảnh hưởng container hoặc node. Cần kiểm chứng các syscall ứng dụng dùng và chính sách seccomp đang có hiệu lực.

Ở đây **không khẳng định** mọi syscall nhạy cảm đều khai thác được kernel, và cũng không khẳng định chặn một syscall sẽ ngăn được toàn bộ container escape. Threat model phải ghi rõ các điều kiện cần, quyền bổ sung và rủi ro còn lại.

### 1.2. Seccomp lọc cái gì, không lọc cái gì?

| Seccomp có thể đánh giá | Điều seccomp **không** tự làm được | Hướng kiểm soát bổ sung |
| --- | --- | --- |
| Số syscall và kiến trúc ABI | Nội dung đường dẫn file được trỏ tới bởi con trỏ `char *` | Quyền filesystem, read-only mounts, AppArmor/SELinux |
| Giá trị đối số scalar có sẵn trong `seccomp_data` | Nội dung động của buffer, JSON request, chuỗi hostname/FQDN | Kiểm tra input, authn/authz, network policy |
| Quyết định cho phép/từ chối syscall | Biết một lời gọi được phép có đúng “ý định nghiệp vụ” không | Application authorization, audit và runtime detection |
| Một số loại thao tác qua syscall cụ thể | Kiểm soát Kubernetes API permissions của ServiceAccount | RBAC, credential scope, admission policy |
| Bề mặt syscall mà process tiếp cận | Cô lập hoàn toàn kernel khỏi container | Namespace, user namespace, capabilities, node patching |
| Trạng thái filter của process | Đảm bảo image, dependency hay signing identity đáng tin | Secure build, SCA, SBOM, provenance và registry policy |

**Lưu ý kỹ thuật:** Classic seccomp-BPF nhìn thấy số syscall, kiến trúc và một tập đối số dạng số nguyên do kernel cung cấp; nó không thể tùy tiện giải tham chiếu con trỏ đến nội dung bộ nhớ của ứng dụng. Do đó không nên cố viết rule kiểu “`openat` chỉ đọc đường dẫn `/etc/app/config.yml`” bằng seccomp thuần. Muốn kiểm soát đường dẫn, phải dùng cơ chế phù hợp với chính sách filesystem/LSM hoặc thay đổi thiết kế ứng dụng.

## 2. Những khái niệm kernel và hành động filter phải hiểu trước khi chỉnh policy

### 2.1. Filter áp dụng cho process và được kế thừa

Seccomp là một cơ chế ở mức process/thread; bộ lọc được thiết lập và có thể được kế thừa qua việc tạo process/thread hoặc `execve` theo các điều kiện kernel. Process cũng có thể chồng thêm những filter hạn chế hơn; một filter mới **không thể đơn giản nới lỏng** một hạn chế đã có hiệu lực. Container runtime thường chuẩn bị seccomp trước khi chạy chương trình chính, vì vậy các syscall khởi động và tải thư viện cũng phải phù hợp policy.

Đừng nghĩ seccomp chỉ áp dụng cho request HTTP sau khi ứng dụng đã sẵn sàng. Bộ lọc có thể ảnh hưởng cả shell wrapper, dynamic linker, runtime Java/Go/Node.js, init process, background worker, signal handler và shutdown path.

### 2.2. Những action thường gặp

| Hành động seccomp/libseccomp | Kết quả tổng quát | Khi nào cân nhắc | Rủi ro khi dùng sai |
| --- | --- | --- | --- |
| `SCMP_ACT_ALLOW` | Cho syscall chạy tiếp qua những lớp kiểm tra kernel khác | Syscall được xác minh cần thiết | Allow không đồng nghĩa thao tác an toàn trong mọi ngữ cảnh |
| `SCMP_ACT_ERRNO` | Trả lỗi theo mã `errno`, thường dùng `EPERM` hoặc mã được cấu hình | Giai đoạn hardening, từ chối có thể quan sát/khôi phục | Ứng dụng có thể không handle lỗi; một số libc có logic fallback theo `ENOSYS` thay vì `EPERM` |
| `SCMP_ACT_KILL_PROCESS` | Kernel kết thúc cả thread group/process theo semantics của action | Yêu cầu từ chối nghiêm ngặt, đã test đầy đủ | Có thể gây outage/DoS nếu syscall hợp lệ bị cấm |
| `SCMP_ACT_KILL_THREAD` | Kết thúc thread vi phạm, không nhất thiết toàn process | Một số trường hợp đặc thù | Runtime đa luồng có thể hỏng hoặc khó chẩn đoán |
| `SCMP_ACT_TRAP` | Gửi tín hiệu `SIGSYS`, có thể kích hoạt xử lý do ứng dụng cung cấp | Tình huống chẩn đoán/thiết kế chuyên biệt | Ứng dụng không có handler có thể dừng; phức tạp với signal handling |
| `SCMP_ACT_LOG` | Ghi thông tin sự kiện theo hỗ trợ kernel và **cho phép syscall** | Quan sát trước khi chặn, nếu nền tảng hỗ trợ | **Không phải một deny rule**; log có thể bị thiếu nếu audit/logging không bật |
| `SCMP_ACT_TRACE` | Cơ chế phối hợp với ptrace tracer | Debug có kiểm soát, không dùng làm baseline | Phụ thuộc tracer/điều kiện kernel, tăng phức tạp và bề mặt lỗi |
| `SCMP_ACT_NOTIFY` | Chuyển yêu cầu tới bộ giám sát userspace theo cơ chế user notification | Thiết kế sandbox/mediation đặc thù | Không mặc định là biện pháp ủy quyền an toàn; race, lỗi supervisor và phạm vi xử lý cần đánh giá |

Tên action ở trên là cách biểu diễn thường gặp trong **Docker/libseccomp profile**; tập action thực tế được kernel, libseccomp và runtime hỗ trợ có thể khác. Không lấy danh sách này để suy ra mọi Kubernetes node đều chạy được một action bất kỳ.

### 2.3. `ERRNO` nào trả về có thể thay đổi hành vi ứng dụng

Hai dạng trả lỗi cần đặc biệt lưu ý:

- **`EPERM` (*Operation not permitted*):** ứng dụng có thể coi đây là lỗi quyền và dừng chức năng; nhiều rule deny mặc định trả về mã tương tự.
- **`ENOSYS` (*Function not implemented*):** một số libc/runtime dùng lỗi này để biết syscall không được kernel hỗ trợ rồi thử đường thay thế. Ví dụ các chương trình khác phiên bản có thể thử một syscall mới trước khi fallback sang syscall cũ. **Chỉ chọn `ENOSYS` khi đã hiểu và kiểm thử logic fallback**, không dùng để che giấu chặn syscall có rủi ro.

Không nên đổi từ `EPERM` sang `ENOSYS` một cách hàng loạt chỉ để tránh báo lỗi. Việc trả về mã khác nhau có thể ảnh hưởng đường xử lý và tính đúng đắn của ứng dụng; nếu một syscall vốn cần thiết cho nghiệp vụ, ưu tiên thiết kế rule cho phép đúng phạm vi trong điều kiện chấp nhận được.

### 2.4. Kiến trúc và đối số syscall

Một tên syscall có thể khác theo **ABI/kiến trúc** (x86-64, ARM64, các ABI 32-bit) hoặc thay đổi theo phiên bản libc/kernel. Profile cần xử lý đúng `architectures` và các tên syscall mà libseccomp nhận diện. Trên hệ hỗ trợ nhiều ABI, việc chỉ xét syscall number mà quên kiến trúc dễ dẫn đến lọc sai.

Seccomp có thể đối chiếu một số đối số **số nguyên** bằng các phép so sánh mà profile/runtime hỗ trợ, nhưng rule theo tham số rất dễ lỗi nếu không nắm chính xác bit flag, số thứ tự argument, ABI và sự khác biệt giữa các call. Với syscall nhận con trỏ đến một cấu trúc phức tạp, bộ lọc cơ bản không thể kiểm tra nội dung cấu trúc đó theo ý người viết rule.

**Nguyên tắc thiết kế:** bắt đầu bằng rule theo syscall-name đã quan sát; chỉ dùng argument filtering khi có mục tiêu cụ thể, bằng chứng và bài test cho cả giá trị hợp lệ lẫn không hợp lệ.

## 3. Các lựa chọn seccomp trong Docker và Kubernetes

### 3.1. `RuntimeDefault`, `Localhost`, `Unconfined`

Trên Kubernetes, `seccompProfile` là một phần của `securityContext` ở mức Pod hoặc container. Các loại profile phổ biến:

| `type` | Ý nghĩa | Khi phù hợp | Điểm cần lưu ý |
| --- | --- | --- | --- |
| `RuntimeDefault` | Dùng seccomp profile mặc định mà container runtime cung cấp | **Baseline khuyến nghị** cho phần lớn workload | Nội dung profile có thể khác giữa runtime, phiên bản và phân phối node; phải kiểm thử trên hạ tầng thật |
| `Localhost` | Dùng profile đã có dưới seccomp profile root của kubelet trên node | Workload cần policy tùy biến đã qua kiểm thử | Phải phân phối đúng file đến **mọi node** có thể chạy Pod, đồng bộ phiên bản và quyền truy cập |
| `Unconfined` | Không đặt giới hạn seccomp từ profile tương ứng | Chỉ dùng khi có ngoại lệ được phê duyệt và giải thích rõ | Tăng bề mặt syscall; không nên là giải pháp mặc định cho ứng dụng lỗi |

Kubernetes có thể kế thừa cấu hình seccomp từ Pod xuống container; cấu hình tại container có thể ghi đè lựa chọn ở mức Pod cho container đó. Một số trường hợp phụ thuộc cài đặt kubelet và runtime khi `seccompProfile` không được khai báo; **không nên coi việc bỏ field là bằng chứng `RuntimeDefault` đã được thực thi**. Viết tường minh profile trong PodSpec, hoặc xác minh kubelet seccomp-default policy đã được bật và hoạt động theo tiêu chuẩn tổ chức.

**Ví dụ áp dụng `RuntimeDefault` tại cấp Pod:**

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: catalog-api-seccomp-baseline
  namespace: security-lab
spec:
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: api
      image: registry.example.com/catalog/api@sha256:REPLACE_WITH_VALID_DIGEST
      securityContext:
        allowPrivilegeEscalation: false
        capabilities:
          drop:
            - ALL
```

Đây là **manifest minh họa**, thiếu Service/NetworkPolicy/resource limits và image digest thật. Cần dùng image đã duyệt, điều chỉnh cho nhu cầu nghiệp vụ, thử chạy trong namespace được cấp phép; kết quả sẽ phụ thuộc vào runtime default policy cụ thể. Nếu namespace áp `restricted`, các yêu cầu Pod Security Standards khác cũng phải được đáp ứng.

### 3.2. `Localhost` sử dụng file profile trên node

Ví dụ chọn profile riêng cho một container của workload:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: report-worker
  namespace: security-lab
spec:
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: worker
      image: registry.example.com/report/worker@sha256:REPLACE_WITH_VALID_DIGEST
      securityContext:
        allowPrivilegeEscalation: false
        capabilities:
          drop:
            - ALL
        seccompProfile:
          type: Localhost
          localhostProfile: profiles/report-worker-v3.json
```

Trong một cấu hình kubelet thông dụng, `profiles/report-worker-v3.json` được resolve **tương đối dưới seccomp profile root của kubelet**, thường là `/var/lib/kubelet/seccomp/` trên Linux. Đường dẫn chính xác có thể tùy cấu hình kubelet/phân phối hệ điều hành; **file này không được lấy tự động từ image hoặc ConfigMap chỉ vì Pod khai `Localhost`**. Quy trình vận hành phải:

1. Xác định vị trí seccomp profile root và format profile mà CRI/runtime trên node chấp nhận.
2. Đưa profile đến node bằng cơ chế tin cậy, quyền file thích hợp, theo dõi checksum/revision; không cho workload bình thường tự sửa file policy trên host.
3. Bảo đảm mỗi node có thể schedule Pod đều sở hữu phiên bản profile tương thích; nếu chưa có, tạm ràng buộc scheduling đến node pool đã được chuẩn bị.
4. Kiểm tra Pod thực sự được tạo, runtime nạp profile và chức năng hoạt động; chuẩn bị kế hoạch rollback.

Không nên đổi một Pod từ `Localhost` sang `Unconfined` âm thầm khi một node thiếu file. Cách an toàn là **báo lỗi triển khai và sửa khâu phân phối profile**, hoặc có quy trình ngoại lệ rõ ràng nếu quyết định vận hành khác.

### 3.3. Docker độc lập và profile JSON

Docker cho phép chọn seccomp profile qua `--security-opt` tùy phiên bản/runtime:

```bash
# Áp profile từ một file JSON đã được review ở máy chạy Docker.
docker run --rm \
  --security-opt seccomp=./profiles/catalog-profile.json \
  registry.example.com/catalog/api:lab

# Cấu hình bỏ seccomp — chỉ tham khảo để nhận diện cách làm rủi ro,
# KHÔNG chọn làm cách chữa lỗi trong production.
docker run --rm --security-opt seccomp=unconfined \
  registry.example.com/catalog/api:lab
```

Đường `./profiles/catalog-profile.json` là **đường giả định** của file ở môi trường Docker lab, không phải file đã được tạo trong bài này. Các command là ví dụ để học cú pháp; phải thay image bằng artefact test được phép trước khi thực hiện. Docker daemon/runtime có thể có policy mặc định; cần quan sát cấu hình đã áp và không mặc định mọi Docker version cung cấp cùng danh sách syscall cho phép.

### 3.4. Quan hệ với Pod Security Admission và `privileged`

Với Pod Security Standards ở mức **Restricted**, seccomp profile phải tuân thủ các loại được cho phép (`RuntimeDefault`, `Localhost` theo quy định tương ứng); `Unconfined` không đáp ứng yêu cầu Restricted. Mức **Baseline** có các hạn chế khác và không nên được suy là luôn buộc phải khai `RuntimeDefault` giống Restricted. Việc enforce phụ thuộc nhãn namespace, phiên bản PSS, exemptions và admission configuration.

**Container `privileged: true` là một trường hợp đặc biệt nghiêm trọng**: runtime thường nới/bỏ qua nhiều cơ chế sandbox, bao gồm seccomp. Đừng dựa vào `seccompProfile: RuntimeDefault` để hợp thức hóa `privileged: true`. Kiểm soát quan trọng là **cấm privileged đối với workload thông thường** qua admission, rồi mới bổ sung seccomp theo chức năng.

## 4. Quy trình điều chỉnh seccomp theo hành vi thực tế

Mục tiêu không phải sinh ngay một `allowlist` từ vài phút tracing, mà là tạo **một hồ sơ syscall có bằng chứng, đủ các trạng thái hoạt động và đủ test để phát hiện hồi quy**.

```mermaid
flowchart TD
    A[Chốt phạm vi, kiến trúc, rủi ro] --> B[Chọn baseline RuntimeDefault]
    B --> C[Quan sát syscall trên môi trường kiểm soát]
    C --> D[Phân loại syscall cần thiết / tùy chọn / đáng nghi]
    D --> E[Soạn profile và điều kiện chặn]
    E --> F[Test hợp lệ: startup + nghiệp vụ + shutdown]
    F --> G[Test âm: syscall không cần bị chặn]
    G --> H{Đạt functional + security criteria?}
    H -->|Không| I[Đọc evidence, sửa rule hoặc sửa ứng dụng]
    I --> E
    H -->|Có| J[Canary theo node/runtime/kiến trúc]
    J --> K[Giám sát + versioning + rollback]
    K --> L[Đánh giá lại khi release hoặc kernel/runtime đổi]
    L --> C
```

### Bước 1 — Xác định chính xác workload và điều kiện vận hành

Một profile của web API không nhất thiết phù hợp cho database, JVM batch worker, Go service tĩnh hay image có shell init wrapper. Ghi rõ:

| Trường | Ví dụ cần có | Vì sao ảnh hưởng syscall |
| --- | --- | --- |
| Image digest | `sha256:<digest-thật>` | Thay image/base layer có thể đổi libc, entrypoint và công cụ đi kèm |
| Runtime/CRI | containerd, CRI-O, Docker tùy môi trường | `RuntimeDefault` và format policy được áp có thể khác |
| Kiến trúc node | `amd64`, `arm64` hoặc tập được hỗ trợ | ABI syscall và implementation path có thể khác |
| Ứng dụng/runtime | Go, JVM, Node.js, Python, Rust, C/C++... | Garbage collector, thread creation, JIT, signal, dynamic loader có nhu cầu riêng |
| Entrypoint/init | Binary trực tiếp, `tini`, shell wrapper | Process phụ có thể phát sinh syscall không thấy trong test chương trình chính |
| Nghiệp vụ | HTTP, batch, queue, xuất report, upload, TLS | Các đường xử lý kích hoạt socket, filesystem, process/file operations khác nhau |
| Môi trường | Startup, canary, recovery, autoscale, shutdown | Có syscall chỉ phát sinh khi lỗi, rollover hoặc nhận signal |
| Tài sản rủi ro | Node kernel, database, secret, kết nối nội bộ | Giúp ưu tiên syscall/đường tấn công cần giới hạn |

Đối với workload gồm nhiều container trong cùng Pod, **không mặc định một profile duy nhất phù hợp mọi container**. Có thể khai `RuntimeDefault` ở Pod và đặt `Localhost` riêng cho một container được kiểm chứng, nhưng phải đánh giá process của từng container/init container.

### Bước 2 — Chọn baseline trước khi tinh chỉnh

Nếu ứng dụng chưa có profile tùy biến, hãy kiểm tra trước khả năng chạy với `RuntimeDefault` trên đúng nền tảng production dự kiến. Bộ lọc mặc định thường đã loại bỏ một số thao tác kernel nhạy cảm trong khi giữ phần lớn syscall thông dụng. Một profile tự chế có `SCMP_ACT_ALLOW` làm mặc định và chỉ chặn một syscall có thể **yếu hơn đáng kể** so với `RuntimeDefault`.

Chọn chiến lược cần cân nhắc:

- **Giữ `RuntimeDefault`:** thường phù hợp nếu không có đe dọa đặc thù và không có lý do chi phí/bảo đảm để vận hành profile riêng. Đây vẫn là lựa chọn bảo mật có chủ đích.
- **Tăng độ chặt theo baseline đã biết:** review profile gốc được runtime hỗ trợ, đánh giá những syscall cần hạn thêm, bảo đảm không làm mất các deny rule đang có. Việc “bổ sung deny” phải tuân thủ semantics và format của công cụ.
- **Allowlist ứng dụng:** hợp lý khi ứng dụng ổn định, phạm vi test tốt, độ bao phủ cao và có năng lực duy trì profile. Chi phí kiểm thử và hồi quy thường lớn hơn.
- **Quan sát trước khi enforce:** sử dụng tracing/audit phù hợp trong lab để biết phần hành vi chưa ghi nhận. Chế độ log-only nếu có hỗ trợ không phải lớp phòng vệ thay thế cho profile enforce.

### Bước 3 — Thu thập syscall qua các kịch bản thực tế

Lập danh sách đầy đủ các đường chạy, không chỉ happy path:

1. **Startup:** dynamic linker, DNS initialization, đọc config, load certificate, thiết lập thread pool, khởi tạo logger, tải plugin.
2. **Nghiệp vụ chính:** nhận request, truy vấn database, serializing data, đọc/ghi file tạm, gửi response, TLS/HTTP2/stream.
3. **Biến thể nghiệp vụ:** payload lớn, định dạng khác, upload/download, truy vấn chậm, xử lý nhiều kết nối đồng thời.
4. **Failure/recovery:** database timeout, DNS failure, network reconnect, hết file descriptor, rate limit, lỗi read-only volume, retry logic.
5. **Vận hành:** readiness/liveness probe, log rotation, certificate rotation, SIGTERM/graceful shutdown, restart, config reload, autoscale.
6. **Đường hiếm:** nạp thư viện tùy chọn, tạo child process, backup/export, JIT, sinh thread khi tải cao, fallback theo kernel/libc.

Các phép quan sát phải diễn ra trong **môi trường được ủy quyền**, dùng dữ liệu giả hoặc được làm sạch. Nhiều công cụ trace có thể thu đường dẫn, tên file, tham số hoặc nội dung buffer chứa secret, nên kết quả cần được bảo vệ và giới hạn retention.

### Bước 4 — Chọn công cụ quan sát thích hợp và hiểu độ lệch của dữ liệu

Có nhiều nguồn thu thập hành vi; chúng **không hoàn toàn tương đương nhau**:

| Cách quan sát | Cung cấp gì? | Điểm mạnh | Điểm hạn chế |
| --- | --- | --- | --- |
| `strace` hoặc tracer syscall tương đương | Lời gọi syscall theo tiến trình, argument/return và thời điểm theo tùy chọn | Phù hợp tái hiện hành vi trong lab, dễ gắn vào test | Gắn tracer có thể cần quyền `ptrace`, tăng overhead và thay đổi timing; có nguy cơ ghi secret |
| eBPF tracing có kiểm soát | Sự kiện syscall/process theo khả năng kernel và chương trình quan sát | Có thể quan sát trên node mà không thay image | Cần quyền/kỹ năng node; thiết kế không đúng dễ thiếu sự kiện hoặc tăng tải |
| Audit/SECCOMP events | Một số hành động filter, ID tiến trình, syscall và lý do theo chính sách logging | Hữu ích khi phân tích deny và policy drift | `SCMP_ACT_ERRNO` không bảo đảm có log; audit configuration quyết định visibility |
| Runtime/Kubernetes logs | Container start failure, admission error, application error | Tìm dấu hiệu lỗi chức năng và deploy | Không tự cung cấp danh sách syscall đã được thực thi |
| Unit/integration/end-to-end tests | Bằng chứng nghiệp vụ hoạt động hay thất bại | Xác nhận profile không phá chức năng | Không cho biết toàn bộ syscall nếu không kết hợp tracer |

Ví dụ **chạy ứng dụng thử nghiệm dưới `strace` trong môi trường Linux lab** (không nhắm tới container production):

```bash
# Lệnh minh họa: thay ./app và --test-mode bằng binary/đối số trong lab.
# -f theo dõi các process con; -c tổng hợp syscall và kết quả.
strace -f -c -o syscall-summary.txt ./app --test-mode

# Khi cần chẩn đoán chi tiết trong lab, thu log riêng theo PID.
# Tracing có thể chứa thông tin nhạy cảm; hạn truy cập và retention.
strace -ff -tt -o syscall-trace ./app --test-mode
```

Các file log trên chỉ là **đầu ra dự kiến khi người học tự chạy lệnh trong lab**; bài học này không tạo các file đó. `strace` có thể không được cài trong image tối giản hoặc bị chính seccomp/LSM/ptrace policy hạn chế. **Không bật `privileged`, `SYS_PTRACE` hoặc `Unconfined` trên production chỉ để tracer chạy.** Nếu cần thu dữ liệu từ workload thực, dùng quy trình/agent quan sát của platform đã được phê duyệt, giảm tối đa dữ liệu nhạy cảm.

Một mẫu thống kê theo kịch bản có thể ghi như sau (số chỉ minh họa, không phải kết quả đo thực):

| Kịch bản | Nhóm syscall có thể xuất hiện | Điều cần xác minh |
| --- | --- | --- |
| Startup | `execve`, `openat`, `mmap`, `mprotect`, `brk`, `futex`, `getrandom` | Loader/runtime nào sử dụng? Có fallback khi syscall bị từ chối không? |
| HTTP server | `socket`, `bind`, `listen`, `accept4`, `read`, `write`, `epoll_wait` hoặc biến thể | Framework/kiến trúc dùng cơ chế I/O nào? |
| TLS/DNS | `connect`, `sendto`, `recvfrom`, `getsockopt`, `clock_gettime` | DNS resolver và TLS library thực tế dùng lời gọi nào? |
| Tạo thread | `clone`, `clone3`, `set_robust_list`, `futex`, `rseq` hoặc biến thể | Phiên bản libc/language runtime có yêu cầu gì? |
| Ghi log/file | `openat`, `newfstatat`, `write`, `fsync`, `renameat2` hoặc biến thể | Log ra stdout hay lưu file? Có xoay vòng/batch không? |
| Graceful shutdown | `rt_sigaction`, `rt_sigprocmask`, `tgkill`, `exit_group` hoặc biến thể | Runtime và init wrapper xử lý SIGTERM thế nào? |

Tên syscall trong bảng là **ví dụ theo nhóm chức năng**. Không phải mọi ứng dụng đều gọi toàn bộ các syscall đó, và cùng một nghiệp vụ có thể dùng syscall khác trên ARM64/amd64 hoặc libc/kernel khác.

### Bước 5 — Phân loại syscall trước khi tạo rule

Với từng syscall đã thu, nên ghi ít nhất năm câu hỏi:

1. **Ai gọi?** Process chính, dynamic linker, init container, thư viện, child process, sidecar hay công cụ debug?
2. **Đường nào kích hoạt?** Startup, request bình thường, một tính năng ít dùng, shutdown, lỗi, instrumentation hay tool trace?
3. **Có thực sự cần?** Chức năng nào sẽ lỗi nếu chặn; có cách đổi ứng dụng/binary để tránh không?
4. **Rủi ro khi cho phép?** Có mở bề mặt kernel/namespace/device nhạy cảm không; những kiểm soát khác vẫn chặn được gì?
5. **Bằng chứng và owner?** Có trace/test nào, trên phiên bản image nào, ai xác minh, mức độ chắc chắn ra sao?

Một bảng quyết định mẫu:

| Nhóm quyết định | Ví dụ | Hành động khuyến nghị |
| --- | --- | --- |
| **Thiết yếu và hợp lệ** | `read`/`write` cho I/O; `futex` cho runtime đa luồng | Giữ theo chính sách phù hợp, có positive test |
| **Chỉ cần trong trường hợp cụ thể** | Tạo process con để chuyển đổi tài liệu | Kiểm soát bằng thiết kế và test nhánh chức năng; cân nhắc tách workload |
| **Chỉ xuất hiện do instrumentation** | Syscall của tracer/debugger chứ không phải ứng dụng | Không mở profile production chỉ để hỗ trợ debug |
| **Bị nghi ngờ/không có nhu cầu** | Thao tác quản trị kernel hoặc namespace không thuộc nghiệp vụ API | Giữ bị chặn; kiểm chứng bằng negative test an toàn |
| **Chưa hiểu** | Syscall mới sau cập nhật libc/runtime | Điều tra, xác nhận fallback, chạy test trên image/kiến trúc tương ứng; không tự allow |

**Đừng nhầm “syscall xuất hiện trong trace” với “syscall đó phải được cho phép trong mọi release”.** Ứng dụng hoặc runtime có thể thử một syscall mới, nhận `ENOSYS` và tự fallback; cũng có thể có phần mềm instrumentation hoặc mã không mong muốn. Tracing là bằng chứng để đặt câu hỏi, không tự động sinh danh sách allow không cần review.

### Bước 6 — Viết policy, thử trong lab và kiểm tra đường thất bại

Khi danh sách đã được review, tạo profile có **default action**, rule theo syscall và kiến trúc. Ưu tiên bắt đầu với profile được runtime hỗ trợ, thay đổi có chủ đích, lưu cùng phiên bản image/policy. Sau đó:

- Chạy **test dương**: ứng dụng khởi động, API/scheduled job hoạt động, DNS/TLS/database chạy, xử lý lỗi và shutdown đúng.
- Chạy **test âm**: một syscall đã chọn bị chặn, thu đúng errno hoặc tín hiệu tùy action; không suy từ một test sang các syscall khác.
- Kiểm tra **vùng ảnh hưởng**: CPU/latency, restart rate, OOM, readiness, log lỗi, security audit, số node/kubernetes runtime.
- Ghi **bằng chứng**: image digest, policy hash/revision, kiến trúc, kernel/libseccomp/runtime, kịch bản test, expected/observed, timestamp, owner.

### Bước 7 — Canary và vòng lặp bảo trì

Lần đầu đưa profile riêng vào production nên thực hiện qua môi trường tương đương, sau đó **canary theo node pool/kiến trúc/runtime**, theo dõi chỉ số ứng dụng và tỷ lệ syscall deny nếu có dữ liệu. Không triển khai toàn bộ cluster một lúc rồi khắc phục bằng cách tắt seccomp hàng loạt. Nếu có lỗi, rollback về **profile trước đó đã được duyệt** hoặc `RuntimeDefault` đã kiểm thử; mọi ngoại lệ nới lỏng cần ghi rõ thời hạn và phê duyệt.

Việc cập nhật image, libc, Go/JVM/Node runtime, kernel, CRI hoặc thay đổi tính năng ứng dụng có thể làm bộ syscall khác đi. Nên gắn thay đổi này với yêu cầu **chạy lại profiling/functional tests** cho những đường thực thi bị ảnh hưởng.

## 5. Thực hành lab: dùng một rule từ chối vô hại để kiểm tra seccomp có được áp dụng

Trước khi xây allowlist nghiêm ngặt, người học nên biết cách tạo **một negative test có thể giải thích được**. Một ví dụ đơn giản: cố ý từ chối syscall `uname` trong một container thử nghiệm, rồi gọi chương trình sử dụng syscall đó. Đây là bài học về **kiểm chứng cơ chế**, không phải profile bảo vệ production.

### 5.1. Profile JSON chỉ dành cho lab

```json
{
  "defaultAction": "SCMP_ACT_ALLOW",
  "syscalls": [
    {
      "names": ["uname"],
      "action": "SCMP_ACT_ERRNO",
      "errnoRet": 1
    }
  ]
}
```

Giả sử người học lưu nội dung này thành `seccomp-deny-uname-lab.json` ở máy Docker lab, với Docker/libseccomp phiên bản chấp nhận schema tương ứng. `errnoRet: 1` đại diện mã `EPERM` trên Linux. **`defaultAction: SCMP_ACT_ALLOW` cho phép các syscall còn lại**, nên profile lab này **kém chặt hơn** nhiều baseline `RuntimeDefault`; tuyệt đối không chuyển thẳng vào production.

### 5.2. Kiểm thử đối chứng trên Docker lab

```bash
# Ví dụ sử dụng image có lệnh uname; chỉ chạy trong môi trường lab được phép.
# Thay image bằng một digest được duyệt và chứa tiện ích uname.
docker run --rm \
  --security-opt seccomp=./seccomp-deny-uname-lab.json \
  registry.example.com/security-lab/tools:approved uname -a

# Đối chứng với profile thông thường của Docker.
docker run --rm \
  registry.example.com/security-lab/tools:approved uname -a
```

**Kết quả kỳ vọng:** lệnh dùng profile lab bị lỗi liên quan `Operation not permitted` khi thực thi syscall `uname`; đối chứng bình thường trả về thông tin hệ thống (nếu chính sách khác cho phép). Thực tế có thể khác nếu image không có binary, daemon từ chối schema/profile, policy khác chặn trước, hoặc môi trường đang chạy rootless/runtime giới hạn. Nếu lỗi xảy ra **trước khi ứng dụng khởi động**, chưa thể kết luận chính syscall thử nghiệm đã bị từ chối.

**Cách đánh giá:** ghi exit code, stderr, image digest, Docker/runtime version và policy file hash. Một test có kết quả “container không chạy” vì sai reference/image không được coi là bằng chứng seccomp hoạt động. Dùng `uname` làm negative test vì đây là lời gọi có thể kiểm soát trong lab, không phải vì việc cấm `uname` luôn là một yêu cầu có giá trị cao cho mọi ứng dụng.

### 5.3. Có thể dùng cách thử này trên Kubernetes không?

Có thể, nhưng khi dùng `Localhost`, **profile phải tồn tại đúng đường dẫn và định dạng trên node**. Cần có một namespace lab, image đã duyệt và quyền triển khai phù hợp. Tạo một Pod test trỏ đến file `Localhost`, thử syscall trong container, so sánh với Pod dùng `RuntimeDefault`, rồi thu quyết định/runtime log. Không tự giả định file trong máy developer hoặc ConfigMap đã nằm dưới seccomp root của kubelet.

Nếu policy của cluster yêu cầu `restricted`, `Localhost` có thể là kiểu seccomp phù hợp, nhưng Pod còn phải đáp ứng các điều kiện PSS khác như non-root, caps drop và no privilege escalation. Tạo một Pod bị admission từ chối vì `privileged`, host namespace hay thiếu securityContext **không chứng minh** seccomp profile tùy biến đã được áp dụng.

## 6. Từ lab sang allowlist đúng nghĩa: quy tắc và vấn đề tương thích

Để hardening thực sự theo hành vi, một profile thường phải **từ chối những syscall không cần và cho phép syscall cần thiết**. Tuy nhiên, chính sách `defaultAction: SCMP_ACT_ERRNO` với vài tên syscall đơn giản có thể không đủ để chạy ngay cả binary nhỏ vì loader, libc, runtime, signal và thread management còn cần nhiều syscall khác.

### 6.1. Ví dụ cấu trúc allowlist — không phải profile production hoàn chỉnh

```json
{
  "defaultAction": "SCMP_ACT_ERRNO",
  "defaultErrnoRet": 1,
  "syscalls": [
    {
      "names": [
        "read", "write", "close", "exit", "exit_group",
        "rt_sigreturn", "futex", "clock_gettime", "getpid"
      ],
      "action": "SCMP_ACT_ALLOW"
    }
  ]
}
```

Đây là **khung để giải thích** mặc định từ chối và chỉ mở một nhóm syscall; nó **không đủ để khởi động một ứng dụng web thực** và có thể không chạy được cả ví dụ hello-world dùng dynamic linker. Các trường như `defaultErrnoRet`, tên syscall và danh sách kiến trúc phải được kiểm tra với phiên bản Docker/libseccomp/CRI thực tế. Một profile production đầy đủ cần được xây từ baseline tương thích, kèm kiến trúc và tất cả trường hợp sử dụng đã kiểm chứng; không nên copy đoạn này để triển khai.

**Cách đi đúng:**

1. Lấy baseline tương thích với runtime đang vận hành hoặc một policy đã được tổ chức duyệt; xác minh schema và cách xử lý syscall mới/chưa biết.
2. Ghi syscall đã quan sát theo image digest, process và kịch bản test; review syscall nào có thể bỏ hoàn toàn.
3. Phân biệt rule **chặn theo danh sách nhạy cảm** và **allowlist với mặc định deny**; không coi hai chiến lược có cùng mức bảo vệ.
4. Chỉ đưa profile mới sang canary khi test dương bao phủ startup, nghiệp vụ, lỗi và shutdown; test âm xác minh chặn theo đúng policy.
5. Nếu syscall cần có logic fallback, xác định rõ errno mong đợi và kiểm thử trên chính libc/runtime đang chạy.

### 6.2. Ví dụ các nhóm syscall cần xem xét theo rủi ro

| Nhóm thao tác | Syscall đại diện | Tình huống cần xem xét | Đánh giá đúng |
| --- | --- | --- | --- |
| Tạo/điều khiển namespace | `unshare`, `setns`, `clone`/`clone3` theo flag | API không có lý do tạo namespace mới | Kiểm tra thread/process creation của runtime; không chặn bừa `clone` nếu ứng dụng cần thread |
| Quản trị mount | `mount`, `umount2`, `pivot_root` | Ứng dụng thường không cần quản lý mount | Xem mount namespace/capabilities và setup của entrypoint |
| Giao diện kernel nhạy cảm | `bpf`, `perf_event_open` | Một số exporter/agent có nhu cầu đặc thù, API thường không | Từ chối nếu không cần; nếu cần, tách agent với quyền có kiểm soát |
| Module hoặc kernel control | `init_module`, `finit_module`, `delete_module`, `reboot` | Không thuộc nhiệm vụ của dịch vụ nghiệp vụ | Giữ bị hạn chế bằng nhiều lớp, không chỉ seccomp |
| Thao tác quyền và danh tính | `setuid`, `setgid`, `capset`, `prctl` | Một số init/runtime dùng để hạ quyền | Tránh chặn khiến process không hạ được quyền; test entrypoint và runtime |
| Mở file | `openat`, `openat2`, `statx`, `newfstatat` | Hầu như mọi ứng dụng truy cập filesystem | Không thể kiểm tra path bằng seccomp thuần; dùng DAC/LSM/mount |
| Socket/network | `socket`, `connect`, `bind`, `sendto`, `recvfrom` | API cần giao tiếp mạng hợp lệ | NetworkPolicy/firewall/authz phù hợp để kiểm soát endpoint |
| Thread/memory | `futex`, `mmap`, `mprotect`, `rseq` | Rất phổ biến trong runtime đa luồng/JIT | Có thể thiết yếu, phải test hiệu năng và signal handling |

**Lưu ý:** Đây không phải bảng “cho phép/chặn mặc định” áp dụng đồng loạt. Các syscall có thể cần hoặc không tùy ngôn ngữ, runtime, kernel, cấu hình và luồng nghiệp vụ. Với một số syscall cho phép lọc theo argument flags, cần đánh giá chuẩn ABI và hành vi trước khi viết rule tinh vi.

### 6.3. Syscall mới và tính tương thích ngược

Ứng dụng có thể được build bằng libc/runtime mới hơn hoặc chạy trên kernel mới hơn, dẫn đến các lời gọi mới như một số biến thể quản lý process, filesystem hay I/O. Một bộ lọc trả `EPERM` có thể khiến thư viện **không fallback** như khi kernel trả `ENOSYS`, hoặc một binary mới có thể bắt đầu yêu cầu syscall không tồn tại trong allowlist cũ.

Chính sách thay đổi cần gắn với **bộ ba** `image/runtime revision × kernel/CRI version × architecture`. Nếu tổ chức dùng nhiều loại node, phải xác minh tương ứng; không thể lấy một trace trên `amd64` rồi suy ra các syscall/ABI trên `arm64` giống hệt.

### 6.4. Tránh “học nhầm” hành vi nguy hiểm vào policy

Một tracer ghi lại những syscall đã xuất hiện, kể cả từ code ngoài ý muốn, debug tool hoặc một dependency không được phê duyệt. Nếu tự động cho phép tất cả syscall từng quan sát, policy có nguy cơ **hợp thức hóa** hành vi không cần thiết. Vì vậy mọi thay đổi nới rule phải qua review: process nào gọi, vì sao, tính năng nào cần, bằng chứng nào xác nhận và có giải pháp thiết kế nào khác không.

## 7. Kiểm chứng seccomp trên Kubernetes: từ manifest đến hiệu lực runtime

Trong Kubernetes, việc có `seccompProfile` trên template là **bằng chứng cấu hình mong muốn**, chưa chứng minh container đang chạy với profile dự kiến. Đường kiểm chứng nên đi qua:

1. **Deployment/PodSpec** được API server lưu đúng `type`/`localhostProfile`.
2. **Admission** không cho cấu hình trái chính sách (ví dụ `Unconfined` trong namespace Restricted), đồng thời không chặn Pod hợp lệ vì một nguyên nhân khác.
3. **Node đã có profile Localhost đúng revision** và CRI/runtime thực sự nạp được profile.
4. **Process đã chạy dưới seccomp** và functional tests được thực hiện đúng workload/container.
5. **Negative test** chứng minh syscall được chọn bị từ chối với kết quả như policy thiết kế.

### 7.1. Các lệnh kiểm tra khai báo có thể dùng an toàn

Ví dụ với quyền đọc được cấp cho namespace `security-lab`:

```bash
# Xem seccompProfile và các thuộc tính securityContext của Pod thực tế.
kubectl -n security-lab get pod <pod-name> -o yaml

# Xem template của Deployment, cần đối chiếu với các Pod đã rollout.
kubectl -n security-lab get deployment <deployment-name> -o yaml

# Xem chính sách Pod Security Admission đang khai báo trên namespace.
kubectl get namespace security-lab --show-labels

# Xem Pod events nếu có lỗi tạo/khởi động container.
kubectl -n security-lab get events --sort-by=.lastTimestamp

# Xem trạng thái Pod và node đang được schedule.
kubectl -n security-lab get pods -o wide
```

Thay các placeholder bằng đối tượng thật. **Cần review từng container/init container**, vì seccomp tại cấp container có thể ghi đè giá trị cấp Pod. Khi `Localhost` không tồn tại trên node, các lỗi khởi tạo Pod có thể liên quan runtime profile loading; đừng chẩn đoán mọi lỗi `CreateContainerError` là do thiếu syscall.

### 7.2. Kiểm tra trạng thái seccomp từ process, không chỉ từ YAML

Trên Linux, `/proc/<pid>/status` có thể hiển thị trường `Seccomp` và `Seccomp_filters` (nếu kernel hỗ trợ). Một số giá trị thường gặp của `Seccomp` là `0` không bật, `1` strict mode, `2` filter mode. Tuy nhiên, **giá trị `2` chỉ cho biết process đang dùng bộ lọc seccomp**, không cho biết **rule nào** đã được áp dụng hoặc profile có đúng revision hay không.

Trong lab, nếu image có công cụ cần thiết và đủ quyền đọc:

```bash
# Ví dụ từ bên trong môi trường Linux lab, quan sát process mục tiêu.
# Khi /proc/1 là ứng dụng chính trong PID namespace đang xét:
grep -E '^Seccomp:|^Seccomp_filters:' /proc/1/status
```

Nhiều image distroless không có `grep` hoặc shell; một số runtime không đặt process ứng dụng làm PID 1, và quyền đọc `/proc` cũng bị hạn chế. Có thể dùng agent quan sát/node telemetry chính thức trong môi trường đã được phép. **Không cấp privileged hoặc mở hostPID chỉ để đọc một trường trạng thái** nếu có cách kiểm chứng khác.

`Seccomp: 2` cũng có thể xuất hiện do filter **khác** với profile người học muốn đánh giá (ví dụ runtime default hoặc filter do ứng dụng tự nạp). Do đó phải kết hợp manifest, runtime configuration, profile revision và test âm được thiết kế riêng.

### 7.3. Kiểm tra admission của `Unconfined`

Nếu namespace lab đã `enforce: restricted`, có thể tạo một yêu cầu **server dry-run** dùng một Pod có đầy đủ điều kiện Restricted khác nhưng đặt `seccompProfile.type: Unconfined`. Kỳ vọng là admission từ chối với lý do **seccomp không đạt Restricted**.

```yaml
# seccomp-unconfined-negative-test.yaml — chỉ dùng trong lab.
apiVersion: v1
kind: Pod
metadata:
  name: seccomp-unconfined-negative-test
  namespace: security-lab
spec:
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile:
      type: Unconfined  # VI PHẠM CHỦ ĐÍCH
  containers:
    - name: test
      image: registry.example.com/security-lab/test@sha256:REPLACE_WITH_VALID_DIGEST
      securityContext:
        privileged: false
        allowPrivilegeEscalation: false
        capabilities:
          drop:
            - ALL
```

```bash
# Chỉ thực hiện trong namespace thử nghiệm đã được ủy quyền.
kubectl apply --dry-run=server -f seccomp-unconfined-negative-test.yaml
```

**Giải thích:** Pod hợp lệ về seccomp dùng `RuntimeDefault` hoặc một `Localhost` đã cài và được duyệt, còn Pod này chủ đích yêu cầu `Unconfined`. Nếu lỗi do RBAC, YAML không hợp lệ, image policy hoặc namespace chưa tồn tại thì **không tính PASS** cho test seccomp. Server-side dry-run kiểm tra một phần đường API/admission và **không thay thế** việc chạy profile trên node; các admission webhook có giới hạn riêng với dry-run.

### 7.4. Ma trận chấp nhận: kiểm thử cả chiều dương và âm

| Yêu cầu | Positive test | Negative test | Bằng chứng cần lưu |
| --- | --- | --- | --- |
| `SEC-SC-01`: API dùng `RuntimeDefault` | App khởi động, xử lý request, TLS, DB, SIGTERM bình thường | Pod `Unconfined` bị PSA Restricted từ chối | PodSpec, policy namespace, event, log chức năng |
| `SEC-SC-02`: worker dùng Localhost đã duyệt | Worker xử lý job, retry, shutdown trên mọi node pool mục tiêu | Rule lab chủ đích chặn syscall test không cần thiết | Profile hash, node, image digest, expected/observed |
| `SEC-SC-03`: không bị mất chức năng hiếm | Stress test, retry DB, reconnect, log rollover pass | Thiếu syscall thiết yếu trong profile test phải lộ lỗi rõ và được phân loại | Coverage, test report, errno/tracing trong lab |
| `SEC-SC-04`: không được nới profile tùy tiện | Release mới giữ policy phù hợp khi không có thay đổi đã duyệt | Profile chuyển sang `Unconfined` hoặc default allow ngoài policy bị chặn trong CI/admission | Policy diff, PR approval, CI result |
| `SEC-SC-05`: giám sát/rollback có hiệu lực | Canary không tăng lỗi/latency; alert test đến đúng owner | Profile thiếu file ở node test không được âm thầm fallback sang unconfined | Kubelet/CRI event, observability report, rollback record |

Những tiêu chí này cần được tùy chỉnh theo ứng dụng, runtime và rủi ro tổ chức. **Positive test không chứng minh chặn rủi ro**, còn **negative test không chứng minh app còn hoạt động khi có tải cao**; phải có cả hai.

## 8. Chẩn đoán khi một ứng dụng lỗi do seccomp

Seccomp chặn syscall có thể xuất hiện dưới nhiều biểu hiện: process không khởi động, startup timeouts, một tính năng báo `Operation not permitted`, crash do `SIGSYS`, kết nối thất bại hoặc một dependency không thực hiện được fallback. Chẩn đoán phải phân biệt **policy seccomp** với **RBAC, filesystem permissions, capabilities, network, AppArmor/SELinux hoặc cấu hình ứng dụng**.

### 8.1. Quy trình triage có bằng chứng

1. **Chốt thời điểm và phạm vi:** workload/container nào, image digest, node/architecture, profile ID/hash, kernel/CRI version và lỗi xuất hiện từ release nào?
2. **Đọc lỗi quan sát được:** Pod events, application logs, exit code, readiness/liveness, signal và thông tin container runtime. `EPERM` là tín hiệu nhưng có thể đến từ nhiều rào chắn, không riêng seccomp.
3. **So sánh với baseline:** chạy cùng image/cấu hình trong môi trường lab trên node tương ứng, với `RuntimeDefault` và profile tùy biến, giữ các điều kiện khác giống nhau ở mức có thể.
4. **Thu syscall evidence** bằng tracer/audit đã được cấp phép; kiểm tra syscall, argument/errno và đường chạy gây lỗi. Nếu action trả `ERRNO`, **không mặc định kernel log có bản ghi**.
5. **Phân loại nguyên nhân:** syscall thực sự cần thiết, behavior bất thường, fallback bị ảnh hưởng bởi errno, khác ABI/libc, profile thiếu file, hay control khác đã từ chối?
6. **Sửa tối thiểu và kiểm thử hồi quy:** thêm rule đúng phạm vi hoặc sửa ứng dụng/entrypoint; chạy lại test chức năng, negative test và review bảo mật.
7. **Triển khai theo quy trình thay đổi:** profile có revision mới, canary, ngưỡng rollback, lưu kết quả và xác định residual risk.

### 8.2. Bảng dấu hiệu thường gặp

| Triệu chứng | Nguyên nhân **có thể** | Cách xác minh | Tránh kết luận sai |
| --- | --- | --- | --- |
| `Operation not permitted` (`EPERM`) | Seccomp `ERRNO`, quyền file, LSM hoặc thiếu capability | Tracing/errno, kiểm tra process policy và DAC/capabilities | `EPERM` không chứng minh seccomp đã từ chối |
| `Function not implemented` (`ENOSYS`) | Kernel không hỗ trợ syscall hoặc filter giả lập không hỗ trợ | Đối chiếu kernel/libc và profile errno, test fallback | Không coi `ENOSYS` luôn là lỗ hổng hoặc bug ứng dụng |
| Process chết với `SIGSYS` | Seccomp `TRAP` hoặc hành động khác có semantics tương ứng | Signal, audit, profile action, stack trace nếu có | Không phán đoán từ exit code mà thiếu event/trace |
| Lỗi chỉ trên ARM64/nhóm node | ABI/arch profile khác, runtime/kernel khác | Test matrix theo node architecture và CRI | Không copy syscall number giữa kiến trúc |
| Pod lỗi tạo container khi `Localhost` | File thiếu/sai đường dẫn/schema không tương thích hoặc các lỗi runtime khác | Kubelet/CRI errors, node profile inventory | Không chữa bằng `Unconfined` vô thời hạn |
| API pass happy path nhưng lỗi lúc shutdown | Chưa test signal/child process/log flush | Thử SIGTERM/graceful shutdown và tracing | Không chỉ chạy startup rồi công bố profile đạt |
| Latency/tỷ lệ restart tăng sau rollout | Syscall bị lỗi và retry, ứng dụng fallback, hoặc vấn đề khác | So sánh canary/control, metrics, profile revision | Không đổ lỗi seccomp trước khi đối chiếu |

### 8.3. Ví dụ: runtime thử `clone3` rồi fallback

Một thư viện hoặc runtime có thể thử `clone3` khi kernel hỗ trợ, nhưng chọn đường thay thế khi nhận `ENOSYS`. Nếu profile tùy biến trả `EPERM` cho `clone3`, phần mềm có thể coi là lỗi quyền thay vì kernel không hỗ trợ và không dùng fallback, làm chức năng tạo process/thread bị lỗi.

Đường xử lý đúng là **xác minh hành vi của đúng phiên bản libc/runtime**, xem việc cho phép `clone3` có phù hợp mục tiêu bảo mật không, có rule argument hợp lệ không, và có thể dùng errno dành riêng để hỗ trợ fallback trong điều kiện được duyệt hay không. Không phải cứ thấy `clone3` trong trace là mở toàn bộ quyền tạo namespace/process không kiểm soát. Cần thử trên mỗi kiến trúc/phiên bản được hỗ trợ và lưu bằng chứng.

### 8.4. Sai lầm khi xem log seccomp

**Không phải mọi syscall bị từ chối sẽ được ghi lại trong audit log.** Các kernel action, cài đặt `/proc/sys/kernel/seccomp/actions_logged` (nếu có), audit subsystem và cấu hình runtime quyết định điều gì được ghi. `SCMP_ACT_LOG` cho phép syscall đi tiếp trong khi log theo khả năng nền tảng, nên **log một syscall không tự chứng minh nó bị chặn**. Để xác định enforcement, cần kết hợp test âm có kiểm soát và chứng cứ về action/errno/tín hiệu.

## 9. Điều chỉnh seccomp trong CI/CD và quy trình phát hành

Một profile riêng là **một phần của cấu hình bảo mật triển khai**: phải được version control, review và gắn với image/workload release thay vì tồn tại như file JSON tùy ý trên một node.

### 9.1. Những điều nên kiểm tra sớm trong CI

| Giai đoạn | Đầu vào/việc cần kiểm tra | Ngưỡng quyết định |
| --- | --- | --- |
| PR/code review | Thay `seccompProfile`, policy file, OCI JSON, thư viện/runtime | Có owner bảo mật, không chuyển `Unconfined`/default allow ngoài approval |
| Build/image | Image digest, SBOM, dependency/runtime version | Có cơ sở xác định các syscall có thể đổi theo bản phát hành |
| Policy validation | JSON schema và tên syscall, architecture, action/errno phù hợp | Từ chối profile không hợp lệ, không tự bỏ seccomp để job xanh |
| Unit/integration tests | Kịch bản chức năng chính, lỗi và shutdown dưới policy | Yêu cầu pass trước release; kết quả thiếu phải `INCONCLUSIVE` |
| Staging/admission | Namespace PSS, profile Localhost đã phân phối, Pod thực sự chạy | Pod hợp lệ được chạy; `Unconfined`/rule vi phạm bị chặn |
| Canary | Lỗi app, latency, restart, node/runtime diversity, deny evidence | Không có hồi quy vượt ngưỡng tổ chức xác lập; rollback được thử |
| Runtime | Policy drift, kernel/runtime update, phiên bản profile trên node | Alert về nới quyền hoặc thiếu profile, lập kế hoạch tái kiểm tra |

**Luồng tư duy:**

```mermaid
flowchart LR
    SRC[Source + dependency] --> BUILD[Build image + SBOM]
    BUILD --> PROF[Đánh giá syscall & profile revision]
    PROF --> CI[Profile validation + functional/negative tests]
    CI --> REG[Registry + artefact trust]
    REG --> ADMIT[Admission + node Localhost profile]
    ADMIT --> CANARY[Canary runtime]
    CANARY --> MON[Observability / rollback]
    MON -. Khi thay release hoặc node .-> PROF
```

Seccomp không thay thế quét lỗ hổng image hoặc SBOM: scanner cho biết rủi ro thành phần đã biết; seccomp giảm syscall surface nếu process bị khai thác. Image có chữ ký nhưng policy Unconfined vẫn chứa rủi ro runtime; profile seccomp tốt nhưng image độc hại vẫn có thể thực hiện nhiều hành vi qua các syscall đã cho phép.

### 9.2. Bản ghi evidence cho một profile release

```yaml
# Mẫu hồ sơ kiểm chứng, không phải Kubernetes resource và chưa có test thật.
verification_id: SEC-SC-VERIFY-EXAMPLE-01
service: catalog-api
environment: security-lab
image_digest: sha256:REPLACE_WITH_REAL_DIGEST
profile_type: Localhost
profile_path: profiles/catalog-api-v3.json
profile_hash: REPLACE_WITH_REVIEWED_PROFILE_SHA256
platform:
  architecture: amd64
  kernel_version: REPLACE_WITH_OBSERVED_VERSION
  runtime_version: REPLACE_WITH_OBSERVED_CRI_VERSION
tests:
  - id: functional-startup
    expected: PASS
    observed: NOT_RUN
  - id: functional-http-and-database
    expected: PASS
    observed: NOT_RUN
  - id: functional-recovery-and-shutdown
    expected: PASS
    observed: NOT_RUN
  - id: seccomp-deny-selected-syscall
    expected: DENIED
    observed: NOT_RUN
status: INCONCLUSIVE
owner: platform-security
evidence_reference: REPLACE_WITH_SECURE_TEST_REPORT
```

Chỉ khi test thật đã được thực hiện, `observed` mới được ghi kết quả và trạng thái có thể chuyển sang `PASS`/`FAIL`. Không nhúng trace chứa secret, token hoặc thông tin nhạy cảm vào issue công khai. Với profile Localhost, cần lưu **checksum và phương thức phân phối đến node** để có thể xác minh file đang chạy tương ứng phiên bản đã review.

### 9.3. Quản lý file Localhost trên nhiều node

Một cluster có thể có node mới được autoscaler thêm, node được thay sau sự cố hoặc node ARM64/amd64 xen kẽ. Nếu profile không được phân phối đến node mới, workload có thể không khởi động. Để tránh drift:

1. Duy trì **manifest danh mục profile**: tên, hash, chủ sở hữu, image/workload liên quan, architecture/runtime compatibility và trạng thái phê duyệt.
2. Sử dụng cơ chế node provisioning/config management hoặc operator/DaemonSet chuyên trách **được bảo vệ** để phân phối file; quyền ghi vào kubelet seccomp root phải hạn chế.
3. Kiểm tra profile có mặt trước khi schedule workload `Localhost`, hoặc chọn node pool đã sẵn sàng theo quy trình orchestration.
4. Thu event lỗi tải profile và cảnh báo; không fallback im lặng sang `Unconfined`.
5. Rollout policy theo revision có thể rollback; khi gỡ file cũ, xác minh không còn workload sử dụng nó.

Không dùng Pod application tự mount hostPath để sửa seccomp policy trên host. Nếu agent quản lý profile cần quyền node, đây là **một workload quyền cao** phải được threat-modeling, hạn quyền, xác minh nguồn image và giám sát riêng.

## 10. Rollout theo rủi ro và cơ chế rollback

Seccomp là chính sách tại kernel boundary; một rule sai có thể khiến chức năng chính hoạt động trong kiểm thử ngắn nhưng lỗi khi tải cao, xử lý signal hoặc phục hồi kết nối. Do đó nên xem việc nâng profile giống thay đổi hành vi runtime của ứng dụng.

### 10.1. Các giai đoạn triển khai khuyến nghị

| Giai đoạn | Phạm vi | Điều kiện chuyển tiếp | Điểm cần quan sát |
| --- | --- | --- | --- |
| **Chuẩn bị** | Threat model, image digest và policy có owner | Có mục tiêu bảo vệ, test plan, rollback và node inventory | Baseline profile thực tế và khả năng hỗ trợ runtime |
| **Development/lab** | Một workload tương đương, dữ liệu giả | Functional + negative tests pass, không có lỗi chưa phân loại | Syscall trace, lỗi `errno`, trạng thái process |
| **Integration/staging** | Workload gần production, dependency giả hoặc được phê duyệt | Startup/recovery/shutdown, load test và đối chứng pass | Latency, restart, liveness/readiness, app errors |
| **Canary** | Một phần Pod/node, đủ đại diện các kiến trúc/runtime | Không vi phạm SLO/guardrails và không có denied syscall cần thiết | Error budget, performance, incidents, node events |
| **Mở rộng có kiểm soát** | Tăng tỉ lệ rollout theo nhóm workload | Dữ liệu từ canary ổn định, owner phê duyệt | Drift profile trên node, logs và trace sampling |
| **Theo dõi định kỳ** | Tất cả workload chịu chính sách | Có cadence review và trigger đánh giá lại | Kernel/runtime/image update, thay feature, CVE mới |

**Không dùng một mẫu canary duy nhất làm bằng chứng hỗ trợ mọi kiến trúc.** Nếu production có `amd64` và `arm64`, hoặc có nhiều loại CRI/libseccomp, phải có ma trận test tương ứng. Một profile có thể chạy trên node A nhưng không được hỗ trợ hoặc khác hiệu lực ở node B.

### 10.2. Quyết định rollback

Chuẩn bị trước câu trả lời cho ba tình huống:

- **Profile mới gây hồi quy chức năng:** quay về revision trước được duyệt cho đúng workload/node pool, xác nhận Pod hồi phục, lưu trace để sửa tối thiểu.
- **Profile mới không được nạp trên một nhóm node:** dừng mở rộng rollout, sửa phân phối profile hoặc scheduling; không nới tất cả Pod thành `Unconfined`.
- **Phát hiện syscall nguy hiểm đang được dùng trái dự kiến:** không tự động mở syscall để dịch vụ chạy tiếp; xem nguồn gọi và khả năng image/ứng dụng bị thay, đánh giá security incident nếu có tín hiệu phù hợp.

Các lựa chọn rollback phải đáp ứng chính sách rủi ro tổ chức; rollback về một profile đã biết không thể làm biện pháp bảo vệ “tạm thời vĩnh viễn”. Nếu quyết định chấp nhận rủi ro để duy trì dịch vụ, phải ghi **owner, thời hạn, điều kiện bù và phép xác minh lại**.

## 11. Ngoại lệ seccomp và nguyên tắc đặc quyền tối thiểu

Một ứng dụng có thể cần syscall mà policy tổ chức đang chặn, ví dụ một agent quan sát node sử dụng giao diện BPF hoặc một tác vụ đặc thù tương tác kernel. Câu trả lời không nên là “bật `Unconfined` cho cả namespace”. Trước tiên cần hỏi:

1. Syscall đó có thật sự cần cho nhiệm vụ đã được phê duyệt hay chỉ là tác dụng phụ của thư viện, agent hoặc tracer?
2. Có thể tách thành một **workload chuyên trách quyền cao** thay vì cấp cho API có Internet ingress không?
3. Có cơ chế khác ít quyền hơn, chẳng hạn metrics API, device plugin, Kubernetes API được kiểm soát, hoặc thay đổi thiết kế ứng dụng không?
4. Có thể giới hạn profile theo **một container, image digest, namespace, node pool và phiên bản** thay vì nới global không?
5. Linux capabilities, LSM, user namespace, network/IAM và node patching có làm giảm đáng kể rủi ro còn lại không?
6. Ai phê duyệt, ai kiểm thử, đến khi nào phải đánh giá lại khi kernel/runtime hoặc image thay đổi?

### 11.1. Mẫu hồ sơ ngoại lệ

```yaml
# Chỉ là hồ sơ quản trị, KHÔNG PHẢI Kubernetes manifest.
exception_id: EX-SECCOMP-EXAMPLE-01
service: node-observer
scope:
  namespace: platform-observability
  container: observer
  node_pool: reviewed-observability-nodes
  image_digest: sha256:REPLACE_WITH_APPROVED_DIGEST
baseline_profile: RuntimeDefault
requested_change: allow_specific_reviewed_syscall_under_localhost_profile
syscall_name: REPLACE_WITH_CONFIRMED_SYSCALL
justification: REPLACE_WITH_VERIFIED_FUNCTIONAL_NEED
alternatives_considered:
  - use_a_supported_metrics_API
  - split_privileged_component_from_application
compensating_controls:
  - least_privilege_capabilities_and_RBAC
  - approved_image_provenance_and_registry_permissions
  - node_and_runtime_monitoring
verification:
  - functional_positive_test
  - unauthorized_syscall_negative_test
  - canary_rollback_test
owner: platform-engineering
risk_approver: designated-security-owner
expiry: REPLACE_WITH_APPROVED_DATE
review_trigger: application_or_kernel_or_CRI_upgrade
```

Trước khi phê duyệt phải xác định `syscall_name`, argument constraints nếu cần, bằng chứng tính năng và phạm vi tác động. Không lưu trường `allow all syscalls` làm ngoại lệ mặc định. Hồ sơ cần liên kết với policy file được review, test report và ngày hết hạn.

### 11.2. Seccomp không thay thế các lớp bảo vệ khác

Một profile dù chặt vẫn có các syscall bình thường như `read`, `write`, `openat`, `connect` nếu ứng dụng cần chúng. Qua các syscall hợp lệ đó, process bị chiếm có thể vẫn đọc file có quyền, gửi dữ liệu đến endpoint có thể kết nối hoặc gọi Kubernetes/cloud API bằng token của nó. Cần kết hợp:

- **Non-root**, `allowPrivilegeEscalation: false`, capabilities tối thiểu và tránh `privileged`.
- **Mount/volume có scope hẹp**, root filesystem read-only khi khả thi, không mount runtime socket/hostPath nhạy cảm.
- **Kubernetes RBAC, ServiceAccount token mount, cloud IAM và secrets** theo nhu cầu thật.
- **NetworkPolicy/CNI, Service authentication/authorization** và kiểm thử egress/ingress thực tế.
- **Build/registry controls:** scan image, SBOM, provenance, chữ ký/trust policy, quyền CI/registry push tối thiểu.
- **Runtime telemetry và incident response** để nhận biết hành vi bất thường ngay cả khi syscall được phép.

Nguyên tắc *defense in depth* đòi hỏi các kiểm soát giải quyết **những ranh giới khác nhau**, không chỉ nhân đôi một scanner rồi cho rằng có thêm lớp bảo vệ kernel.

## 12. Giám sát và phát hiện drift trong quá trình vận hành

Seccomp có hai loại rủi ro cần giám sát song song: **quyền bị nới ngoài dự kiến** (security regression) và **syscall hợp lệ bị từ chối** (availability/functionality regression).

| Nguồn tín hiệu | Điều cần theo dõi | Hành động khi bất thường |
| --- | --- | --- |
| GitOps/PodSpec drift | `RuntimeDefault` thành `Unconfined`, thay `Localhost` path, thiếu `seccompProfile` | Kiểm tra actor deploy, review commit/policy và chặn rollout trái quy định |
| Admission/audit | Pod bị từ chối do seccomp policy, thay namespace PSS label, exemption mới | Phân biệt test hợp lệ với deploy sai/khả năng lạm dụng |
| Kubelet/CRI logs | Không load được Localhost profile, seccomp schema không tương thích | Ngăn silent fallback, sửa node image/profile distribution |
| App logs, SLO metrics | Tăng `EPERM`, `ENOSYS`, `SIGSYS`, 5xx, restart, latency | Triage theo image/profile/node/feature flag; cân nhắc rollback |
| Syscall audit/runtime sensor | Syscall nhạy cảm hoặc hành vi mới theo dữ liệu được phép thu | Kiểm chứng nguồn, đường thực thi, sự kiện giả và khả năng compromise |
| Node/profile inventory | Checksum profile khác giữa node, file thiếu hoặc revision cũ | Hạn schedule/khôi phục profile, thực hiện reconcile có kiểm soát |

### 12.1. Thông tin nên có trong mỗi alert

Một sự kiện hữu ích phải trả lời được **ở đâu, cái gì, ai và bằng chứng nào**:

```text
cluster / node / architecture / kernel & runtime version
namespace / Pod UID / container / workload owner
image digest / entrypoint / ServiceAccount
seccomp type / Localhost path / profile hash
syscall name & architecture (nếu có dữ liệu đúng)
action / errno / signal / timestamp
application impact / request or job correlation (nếu có thể và an toàn)
linked deployment change / CI run / exception ID
```

Việc ghi syscall arguments không kiểm soát có thể làm lộ tên file, credential hoặc dữ liệu nghiệp vụ, nên cần lọc, che thông tin và đặt retention/permission phù hợp. Không chỉ báo “syscall deny tăng” nếu không có owner và quy trình xử lý; một alert chưa được chuyển tới người trực sẽ không tạo ra năng lực ứng phó.

### 12.2. Phân biệt sự cố chức năng với sự cố bảo mật

**Tình huống A — đổi libc làm app lỗi:** Sau khi nâng image, `catalog-api` phát sinh `EPERM` trên một đường thread initialization. Logs và trace trong staging chỉ ra profile mới chưa xét syscall runtime. Không có bằng chứng xâm nhập; đây là hồi quy chức năng cần rollback và sửa policy có kiểm soát.

**Tình huống B — workload đột ngột chuyển `Unconfined`:** Một deployment production đổi seccomp từ `RuntimeDefault` sang `Unconfined`, không có change ticket/exception. Dù ứng dụng vẫn chạy bình thường, đây là **security configuration drift**. Phải kiểm tra danh tính deploy, thay đổi Git/CI, lý do và mức độ ảnh hưởng; khôi phục chính sách và điều tra nếu có dấu hiệu compromise.

**Tình huống C — syscall nhạy cảm xuất hiện không mong đợi:** Runtime monitoring phát hiện pattern syscall nằm ngoài baseline của một API công khai. Cần xác minh tính chính xác của event, process phát sinh, thời gian, image digest, quyền và các tín hiệu đi kèm; chưa thể kết luận “container escape” chỉ từ một sự kiện.

## 13. Ứng phó sự cố liên quan seccomp

Khi phát hiện policy bị nới lỏng, lỗi runtime do filter hoặc syscall bất thường, quy trình xử lý có thể theo các bước:

| Bước | Hành động | Mục đích và giới hạn |
| --- | --- | --- |
| **Xác nhận** | Đối chiếu PodSpec, node, runtime, profile checksum, image digest, thời gian triển khai và nguồn alert | Biết rõ lỗi policy thật hay dữ kiện sai; tránh kết luận chỉ từ một log |
| **Phân loại** | Quyền bị mở ngoài quy định, chức năng bị chặn, hay nghi vấn bị khai thác? | Chọn mức khẩn cấp phù hợp |
| **Giảm tác động** | Dừng rollout, rollback profile được duyệt; cô lập workload/node khi nghi compromise theo quy trình | Không biến `Unconfined` thành cách xử lý mặc định khiến rủi ro tăng |
| **Bảo toàn bằng chứng** | Giữ audit, CI/registry event, PodSpec, profile file/hash, runtime logs, tracing an toàn | Có khả năng tái hiện và phân tích nguyên nhân, hạn lộ dữ liệu |
| **Xác định nguyên nhân** | Thay syscall của ứng dụng, profile thiếu trên node, actor deploy nới quyền, lỗi runtime hoặc hoạt động bất thường | Phân biệt bug và hành vi tấn công |
| **Sửa và khôi phục** | Chỉnh ứng dụng hoặc profile đúng phạm vi, cập nhật node/profile distribution, revocation nếu credential bị lộ | Giữ chức năng và thu hẹp syscall surface |
| **Tái kiểm chứng** | Functional tests + negative tests + canary + quan sát SLO | Chỉ đóng issue khi có bằng chứng policy hoạt động thật |
| **Cải tiến** | Cập nhật threat model, policy, release gate, playbook và review exception | Giảm khả năng tái diễn |

**Đặc biệt:** Nếu có bằng chứng node/kernel bị xâm nhập, chỉ chỉnh file seccomp hoặc restart Pod không đủ để khẳng định node đã an toàn. Cần kích hoạt quy trình điều tra node, đánh giá workload cùng node và credential liên quan; cân nhắc reimage/redeploy đáng tin theo chính sách incident response của tổ chức.

## 14. Bài thực hành tổng hợp: tinh chỉnh seccomp cho `report-api`

### 14.1. Bối cảnh giả định

Một dịch vụ `report-api` chạy trong Kubernetes namespace `reports-prod`, nhận HTTPS từ ingress, đọc dữ liệu từ PostgreSQL và tạo báo cáo theo yêu cầu. Ứng dụng gồm một HTTP server và một chức năng export ít được gọi; trong quá trình tạo báo cáo, chương trình có thể khởi chạy một công cụ chuyển đổi file. CI build image, tạo SBOM, scan image và push registry. Production sử dụng hai nhóm node `amd64` và `arm64`, cùng một CRI nhưng chưa chắc cùng kernel/libseccomp revision.

Nhóm vận hành muốn từ `RuntimeDefault` chuyển sang `Localhost` profile chặt hơn, chỉ cho phép syscall cần thiết theo chức năng. Ban đầu có những thông tin sau:

- Các đường API đọc báo cáo và health check đã được kiểm thử dưới `RuntimeDefault`.
- Chưa có test tự động cho **export báo cáo**, lỗi database, timeout, SIGTERM và rolling update.
- Một nhóm developer đã thu `strace` trên máy `amd64`, thấy các syscall liên quan I/O, memory, thread, socket và process creation; chưa có xác nhận những syscall đó thuộc process chính hay công cụ export.
- Profile `Localhost` bản thử nghiệm được phân phối trên một số node `amd64` nhưng **chưa** phân phối trên `arm64`.
- Khi chạy test export, ứng dụng đôi khi ghi `EPERM`, nhưng chưa có trace chỉ ra syscall và nguồn của lỗi.
- Một đề xuất xử lý tạm là `seccompProfile.type: Unconfined` cho toàn namespace.

**Đây là tình huống giả định**, không khẳng định có lỗ hổng hoặc sự cố production. Học viên phải phân biệt điều đã biết, điều cần kiểm tra và quyết định chưa được phép thực hiện.

### 14.2. Nhiệm vụ thực hành

1. Viết một threat scenario từ RCE trong API đến bề mặt syscall/kernel, nêu actor, foothold, điều kiện và tác động có thể có. Không giả định RCE đồng nghĩa node root.
2. Chọn **mức baseline ban đầu** và giải thích vì sao chưa được dùng profile `Localhost` thử nghiệm để rollout toàn cluster. Đánh giá tính phù hợp của đề xuất `Unconfined`.
3. Lập **ma trận hoạt động** gồm startup, HTTP happy path, export thành công/thất bại, database timeout, TLS/DNS, stress, SIGTERM, shutdown và restart; phân bổ owner, phương pháp thu syscall, nguồn evidence.
4. Phân loại những syscall xuất hiện trong trace thành nhóm cần thiết, chỉ dùng bởi công cụ export, có khả năng chỉ là instrumentation, nhạy cảm không cần thiết và unknown cần điều tra.
5. Tạo **bảng policy changes**: từ `RuntimeDefault` tới profile đề xuất, lý do từng thay đổi, syscall/argument nếu có, kiến trúc/runtime ảnh hưởng, phép thử hồi quy.
6. Tạo **một negative test an toàn** (ví dụ profile lab chặn `uname`) để kiểm tra filter được áp; nêu rõ nó không phải bản policy production.
7. Chẩn đoán `EPERM` bằng một quy trình có bằng chứng, phân biệt seccomp với quyền file, LSM, capabilities và lỗi ứng dụng.
8. Thiết kế kế hoạch rollout theo nhóm node, đảm bảo profile file đã được phân phối/kiểm tra trước khi schedule Pod; có rollback và trigger tái đánh giá.
9. Viết ba yêu cầu bảo mật đo được, mỗi yêu cầu có **positive test**, **negative test** và tiêu chí chấp nhận.
10. Lập một hồ sơ evidence giả định ban đầu ở trạng thái `INCONCLUSIVE`; chỉ chuyển sang `PASS` khi test thật được thực hiện trong môi trường có quyền.

### 14.3. Worksheet gợi ý

| Scenario / chức năng | Process / syscall cần xác minh | Độ chắc chắn | Profile action đề xuất | Positive test | Negative test / evidence | Owner |
| --- | --- | --- | --- | --- | --- | --- |
| Startup API | Dynamic linker, thread init, config/secret file access | Chưa xác minh đầy đủ | Bắt đầu `RuntimeDefault`; chỉ thu hẹp sau profiling | Pod ready và log startup bình thường | Kiểm tra seccomp status, profile revision | App/Platform |
| HTTP read/report | Socket, event loop, TLS, DB access | Có test chức năng, thiếu syscall coverage | Giữ những syscall xác nhận cần | Gọi API và đối chiếu dữ liệu | Thử syscall lab được chặn, không đổi API policy | App/Security |
| Export báo cáo | Process creation, file I/O, syscall công cụ phụ | Unknown | Chưa mở syscall mới khi chưa rõ | Export đúng định dạng và checksum | Thu trace/errno trong lab; kiểm tra quyền file/LSM | App/Platform |
| Database retry | Socket reconnect, timer, signal | Unknown | Chưa kết luận | DB tạm lỗi rồi phục hồi thành công | Kiểm tra event và retry khi profile enforce | SRE |
| Graceful shutdown | Signal handling, log flush, child process wait | Unknown | Chưa kết luận | SIGTERM hoàn tất trong grace period | Theo dõi exit code, restart và log flush | SRE |
| ARM64 deployment | ABI và node profile compatibility | Chưa có profile trên node | **Không schedule bản Localhost mới** đến node chưa chuẩn bị | Test trên ARM64 lab thành công | Missing-profile scenario bị phát hiện, không fallback im lặng | Platform |

Lưu ý rằng “chưa kết luận” **không phải bằng chứng syscall phải được allow**. Mọi quyết định nới quyền cần lý do chức năng và test bảo mật tương ứng.

### 14.4. Đáp án định hướng cho một số quyết định

**Quyết định 1 — Không chọn `Unconfined` cho cả namespace:** Chuyển mọi Pod sang `Unconfined` làm mất hàng rào syscall của các workload không liên quan, có thể vi phạm PSS Restricted và làm tăng rủi ro khi có RCE. Cách xử lý hợp lý là **giữ `RuntimeDefault` đã kiểm thử**, tạm hoãn rollout profile `Localhost` mới, điều tra `EPERM` trong lab và chỉ phê duyệt thay đổi có scope.

**Quyết định 2 — Tracing phải bao phủ export:** Đường export ít dùng có thể gọi `execve`, process creation, filesystem hoặc thư viện mới. Một allowlist xây chỉ từ health check và HTTP read dễ làm export lỗi. Không tự allow mọi process-related syscall; thử chức năng export, ghi process tree và xác định syscall cần thiết, đối chiếu với baseline và khả năng thay công cụ.

**Quyết định 3 — Test trên hai kiến trúc:** Profile `Localhost` phải có mặt và tương thích trên từng node group. Đối với ARM64, cần test profile/schema và tất cả đường nghiệp vụ; nếu profile chưa sẵn sàng, chưa cho workload dùng `Localhost` schedule đến node đó. Việc pin workload về AMD64 chỉ là giải pháp vận hành có kiểm soát nếu đủ capacity/HA và được phê duyệt, không thay cho kế hoạch hỗ trợ ARM64.

**Quyết định 4 — `EPERM` chưa đủ để kết luận:** Một ghi log `EPERM` có thể đến từ filesystem, capabilities, LSM hoặc seccomp. Dùng trace trong lab kết hợp profile revision, test đối chứng và audit để xác định syscall nào bị chặn. Nếu là syscall cần cho export, thay đổi rule phải có review và test hồi quy; nếu chỉ phát sinh từ mã ngoài dự kiến, có thể giữ chặn và điều tra nguồn mã.

### 14.5. Mẫu acceptance criteria cho yêu cầu cụ thể

**`SEC-SC-APP-01`:** `report-api` production phải chạy bằng `RuntimeDefault` hoặc `Localhost` profile đã được duyệt, **không dùng `Unconfined` hoặc `privileged` ngoài ngoại lệ có owner và thời hạn**.

```gherkin
Feature: Enforce seccomp policy for report-api

Scenario: Approved image and profile work correctly
  Given image digest is approved and the required profile is present on the node
  And the Pod is in a namespace with the expected admission policy
  When the application starts and processes the approved test suite
  Then startup, HTTP, export, retry and shutdown checks pass
  And the runtime profile revision is recorded as evidence

Scenario: Unconfined workload is rejected
  Given the namespace enforces Pod Security Standards Restricted
  When a Pod with seccompProfile.type Unconfined is submitted
  Then admission rejects the request for a seccomp-related reason
  And the rejection record includes environment and policy context
```

**`SEC-SC-APP-02`:** Profile `Localhost` chỉ được dùng trên node có file cùng hash/revision đã được phê duyệt. **Positive:** worker chạy được trên các node trong phạm vi test. **Negative:** thiếu profile phải được phát hiện và xử lý, không tự chuyển `Unconfined`.

**`SEC-SC-APP-03`:** CI/release không được nới seccomp action hay thêm syscall vào allowlist khi thiếu owner/security review và test coverage. **Positive:** PR có review, policy hợp lệ, functional và security tests pass. **Negative:** PR chuyển profile sang `SCMP_ACT_ALLOW` mặc định trái chính sách bị gate từ chối.

### 14.6. Tiêu chí đánh giá bài thực hành

| Tiêu chí | Đạt khi |
| --- | --- |
| **Mô hình đúng** | Nêu actor, quyền T0, syscall surface và các rào chắn bổ sung; không coi seccomp là container VM |
| **Trace coverage** | Có startup, main path, rare path, failure, signal/shutdown và đủ kiến trúc cần hỗ trợ |
| **Lựa chọn profile** | Biết giá trị của RuntimeDefault và rủi ro của Unconfined/default allow |
| **Quyết định rule** | Từng thay đổi có lý do, evidence, owner, ABI và regression test |
| **Kiểm chứng** | Có positive/negative tests và phân biệt static/admission/runtime evidence |
| **Xử lý lỗi** | Tách `EPERM` từ seccomp với các quyền khác, không mở syscall tùy tiện |
| **Triển khai** | Canary, node distribution, rollback, expiry/exceptions và theo dõi drift rõ ràng |

## 15. Sai lầm phổ biến khi tinh chỉnh seccomp

| Sai lầm | Vì sao nguy hiểm | Cách sửa |
| --- | --- | --- |
| Chỉ trace startup rồi chặn mọi syscall không thấy | Tính năng hiếm, xử lý lỗi hoặc shutdown có thể hỏng | Thu theo nhiều kịch bản, đo coverage và test hồi quy |
| Biến toàn bộ syscall đã thấy thành allowlist | Hợp thức hóa instrumentation/đường mã ngoài ý muốn | Review process nguồn, mục đích và rủi ro trước khi allow |
| Dùng `SCMP_ACT_ALLOW` làm mặc định rồi cho rằng đã có hardening | Các syscall chưa liệt kê vẫn được phép | Phân biệt lab test và policy production; giữ baseline mạnh |
| Copy syscall names/numbers giữa AMD64 và ARM64 | ABI/đường chạy khác khiến lọc sai hoặc crash | Kiểm thử theo architecture, kernel/libseccomp/runtime cụ thể |
| Coi `RuntimeDefault` giống hệt giữa mọi runtime | Nội dung default có thể khác | Review runtime version và test trên node thực tế |
| Coi `Seccomp: 2` trong `/proc` chứng minh profile tùy biến đúng | Chỉ biết có filter, không biết revision/rules | Kết hợp PodSpec, profile hash và negative test |
| Thấy `EPERM` là mở syscall ngay | Lỗi có thể do DAC/LSM/capabilities; có thể là hành vi không mong đợi | Triage bằng trace/audit và quyền hiệu dụng |
| Dùng `ENOSYS` cho mọi syscall bị chặn | Có thể đổi logic ứng dụng và che giấu đường rủi ro | Chỉ dùng khi hiểu fallback và có test |
| Đòi seccomp chặn `openat` theo tên file | Seccomp-BPF không đọc đường dẫn chuỗi từ con trỏ | Dùng filesystem permissions, mounts, LSM và ứng dụng |
| Bật privileged để tool trace chạy trong production | Mở nhiều rào chắn hơn, trái mục tiêu của seccomp | Quan sát ở lab hoặc bằng agent được phê duyệt |
| Bỏ seccomp để giải quyết missing Localhost file | Làm nới quyền production và che lỗi phân phối node | Quản lý profile theo revision, inventory và scheduling |
| Không có negative test | Không biết chính sách đã chặn đúng syscall chưa | Thêm test vô hại trong lab với expected errno/action |
| Dùng action kill sớm mà chưa test đường lỗi | Một syscall hợp lệ bị chặn có thể gây outage | Dùng chiến lược phù hợp giai đoạn, thêm functional/failure tests |
| Thấy log syscall rồi cho rằng syscall đã bị chặn | Action `LOG` có thể cho phép syscall | Xác minh action, kết quả return và evidence runtime |
| Có seccomp nên bỏ RBAC/NetworkPolicy/scan image | Các bề mặt không thuộc phạm vi seccomp vẫn mở | Bảo vệ nhiều lớp, liên kết với threat model và supply chain |

## 16. Checklist thiết kế, phát hành và vận hành

- [ ] Đã xác định workload, image digest, entrypoint, ngôn ngữ/runtime, kiến trúc node và phiên bản kernel/CRI liên quan.
- [ ] Đã đánh giá rủi ro syscall cụ thể theo tài sản và threat scenario, không chỉ chọn policy vì công cụ có sẵn.
- [ ] `RuntimeDefault` được áp tường minh hoặc có bằng chứng kubelet/runtime mặc định phù hợp; không suy từ field bị bỏ trống.
- [ ] Đã cấm `Unconfined` và `privileged` cho workload thông thường bằng admission phù hợp; có negative test ở namespace mục tiêu.
- [ ] Nếu dùng `Localhost`, mọi node có thể schedule Pod đã có profile hợp lệ, hash/revision được kiểm tra và kế hoạch rollback tồn tại.
- [ ] Có danh sách syscall của startup, main business path, đường ít dùng, lỗi, retry, TLS/DNS, signal và shutdown.
- [ ] Tracing/audit thực hiện trong môi trường có quyền; dữ liệu nhạy cảm được lọc và giới hạn retention.
- [ ] Từng syscall/rule mới được review: nguồn gọi, mục đích nghiệp vụ, ABI, quyền kernel, rủi ro và lựa chọn thay thế.
- [ ] Đã phân biệt profile lab mặc định allow với profile enforce production; không deploy snippet đào tạo làm baseline.
- [ ] Có positive test chứng minh chức năng hợp lệ, negative test xác nhận kernel từ chối syscall được chọn và acceptance criteria rõ ràng.
- [ ] Đã kiểm tra `EPERM`/`ENOSYS`/`SIGSYS`, khả năng fallback, và không đánh đồng lỗi quyền khác với seccomp.
- [ ] Ma trận test bao phủ kiến trúc, runtime và node pool thực tế; không chỉ thử trên máy developer.
- [ ] CI kiểm tra schema/policy diff, code review, functional regression và trust của image/registry; release gắn profile revision với image.
- [ ] Canary giám sát lỗi, latency, restart, denial/audit evidence và có owner cùng ngưỡng rollback.
- [ ] Ngoại lệ có phạm vi, người phê duyệt, thời hạn, kiểm soát bù và trigger tái đánh giá; không nới toàn namespace vô thời hạn.
- [ ] Runtime monitoring/audit phát hiện `Unconfined`, mất profile, syscall mới và profile checksum drift; có playbook ứng phó.
- [ ] Khi thay dependency, image, libc/runtime, kernel, CRI, kiến trúc hay luồng nghiệp vụ, profile được đánh giá và thử lại.

## Kết luận

**Điều chỉnh seccomp theo hành vi thực tế** không phải việc sao chép một danh sách syscall cố định mà là xây dựng **chính sách dựa trên hiểu biết về ứng dụng, kernel và môi trường triển khai**, kèm test có thể phản chứng. Quy trình bền vững là **bắt đầu với `RuntimeDefault`, quan sát đúng các đường thực thi, phân loại syscall theo nhu cầu, hạn quyền có chủ đích, kiểm thử tích cực và tiêu cực, phân phối profile `Localhost` nhất quán, canary và liên tục tái kiểm chứng**.

Trong `DEVSECOPS_CONTAINER_SECURITY`, seccomp giúp giảm một phần bề mặt tấn công kernel khi container bị khai thác, nhưng phải đi cùng **non-root, capabilities tối thiểu, seccomp/LSM enforcement, RBAC, secrets, mạng, image provenance, registry protection, runtime monitoring và ứng phó sự cố**. Một profile tốt là profile **được chứng minh vừa đủ chức năng, chặn được hành vi cần chặn, có người chịu trách nhiệm và có khả năng bảo trì khi phần mềm hoặc nền tảng thay đổi**.
