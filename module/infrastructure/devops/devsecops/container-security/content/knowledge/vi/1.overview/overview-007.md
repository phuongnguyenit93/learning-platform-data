# Phòng thủ nhiều lớp và nguyên tắc đặc quyền tối thiểu trong bảo mật container

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích vì sao bảo mật container phải xuyên suốt chuỗi **build → phân phối image → triển khai → vận hành → ứng phó sự cố**, thay vì chỉ tập trung vào một công cụ quét lỗ hổng.
2. Phân biệt **phòng thủ nhiều lớp** (*defense in depth*) với **đặc quyền tối thiểu** (*principle of least privilege*) và chỉ ra cách hai nguyên tắc bổ trợ nhau.
3. Nhận diện các ranh giới tin cậy giữa mã nguồn, hệ thống CI/CD, registry, Kubernetes, máy chủ, tiến trình và dữ liệu.
4. Thiết kế quyền tối thiểu ở cấp image, Linux process, service account, mạng, secret và pipeline; nhận biết rủi ro khi cấp quyền vượt nhu cầu.
5. Áp dụng một cấu hình container/Pod minh họa, kiểm tra khả năng thực thi chính sách và diễn tập cách xử lý khi một lớp phòng vệ bị vượt qua.

**Bối cảnh module:** `DEVSECOPS_CONTAINER_SECURITY` hướng đến tư duy bảo mật container từ thiết kế image, quét lỗ hổng, SBOM và bảo vệ registry đến Linux privilege, secrets, chính sách Pod/Kubernetes, giám sát runtime và ứng phó sự cố. Bài này xây dựng khung tư duy để liên kết các kỹ thuật đó thành một hệ thống kiểm soát nhất quán.

## 1. Vì sao một lớp bảo vệ là chưa đủ?

Container đóng gói ứng dụng và phụ thuộc, nhưng thông thường **chia sẻ kernel của host**. Namespace cách ly một số góc nhìn của tiến trình (PID, mount, network, user...), cgroups kiểm soát việc dùng tài nguyên; các cơ chế này không tự động biến container thành một máy ảo độc lập. Một lỗ hổng trong ứng dụng, cấu hình runtime sai, token Kubernetes bị lộ hoặc quyền truy cập registry quá rộng vẫn có thể tạo đường tấn công.

Ví dụ dịch vụ API tiếp nhận dữ liệu từ Internet:

1. Một thư viện có lỗ hổng cho phép kẻ tấn công chạy lệnh trong tiến trình API.
2. Tiến trình chạy bằng `root`, có thêm Linux capabilities và được mount một thư mục nhạy cảm của host.
3. Pod tự động nhận service account token; service account có quyền đọc Secret ở nhiều namespace.
4. Pod được mở egress đến mọi địa chỉ, nên kẻ tấn công có thể tải thêm công cụ và chuyển dữ liệu ra ngoài.

Trong chuỗi này, quét CVE chỉ tác động đến bước 1. Nếu chưa thể vá ngay, **chạy bằng user không đặc quyền, bỏ capabilities, không mount host, hạn chế RBAC và egress** vẫn có thể ngăn hoặc thu hẹp hậu quả của các bước sau. Ngược lại, chỉ siết quyền chạy sẽ không phát hiện image độc hại được đưa vào registry từ pipeline đã bị chiếm quyền.

Ba loại kiểm soát cần phối hợp:

| Loại | Câu hỏi chính | Ví dụ trong container security |
| --- | --- | --- |
| **Ngăn chặn** (*preventive*) | Làm sao khiến thao tác nguy hiểm khó hoặc không thể thực hiện? | Image tối giản, signature verification, `runAsNonRoot`, seccomp, RBAC, NetworkPolicy |
| **Phát hiện** (*detective*) | Làm sao biết có lỗ hổng, thay đổi trái phép hoặc hành vi bất thường? | SCA/image scan, đối chiếu SBOM, audit log, cảnh báo tiến trình lạ, network flow |
| **Ứng phó/khôi phục** (*responsive/recovery*) | Khi sự cố đã xảy ra, làm sao cô lập và phục hồi an toàn? | Thu hồi token, cô lập workload, lưu bằng chứng, triển khai lại image đã xác minh |

Phòng thủ nhiều lớp không có nghĩa là mua nhiều sản phẩm có cùng tác dụng. **Các lớp phải bảo vệ những ranh giới khác nhau**, có trách nhiệm cụ thể và được kiểm chứng độc lập. Một lỗi cấu hình chung hoặc một tài khoản quản trị bị chiếm có thể vô hiệu hóa nhiều lớp cùng lúc, nên không được xem số lượng công cụ là bằng chứng an toàn.

## 2. Hai nguyên tắc nền tảng

### 2.1. Phòng thủ nhiều lớp (*defense in depth*)

Đây là cách sắp xếp nhiều biện pháp tại các điểm khác nhau của đường tấn công. Nếu lớp trước bị vượt qua, lớp sau vẫn có cơ hội **ngăn leo thang quyền, giảm vùng ảnh hưởng, phát hiện hành vi hoặc hỗ trợ phục hồi**.

```mermaid
flowchart LR
    A[Source & dependencies] --> B[CI / Build]
    B --> C[Registry]
    C --> D[Admission / Deployment]
    D --> E[Pod & Container]
    E --> F[Node / Kernel]
    E --> G[Network / Data / APIs]
    A -. Review, SCA .-> A
    B -. Isolated builder, signed artifacts .-> B
    C -. Immutable digest, restricted push .-> C
    D -. Policy & signature checks .-> D
    E -. Non-root, seccomp, no privilege escalation .-> E
    F -. Hardened node, patches, monitoring .-> F
    G -. RBAC, network policy, secret protection .-> G
```

Sơ đồ biểu diễn **điểm đặt kiểm soát**, không phải bảo đảm rằng mọi lớp đều chặn được một cuộc tấn công. Chẳng hạn, signature chứng minh image tương ứng với một danh tính ký đã được tin cậy theo chính sách; nó **không chứng minh mã bên trong không có lỗ hổng**. SBOM giúp biết thành phần của image để đánh giá rủi ro; nó **không tự chặn thực thi mã độc**.

### 2.2. Đặc quyền tối thiểu (*least privilege*)

Mỗi chủ thể chỉ được thực hiện **đúng hành động cần thiết trên đúng tài nguyên, trong đúng phạm vi và thời gian** để hoàn thành công việc. Chủ thể có thể là người dùng, tiến trình Linux, Pod, Kubernetes service account, robot CI hoặc tài khoản registry.

Một cách đặt câu hỏi nhất quán:

| Thành phần của quyền | Câu hỏi kiểm tra | Ví dụ |
| --- | --- | --- |
| **Ai?** (*subject*) | Danh tính nào thực sự cần quyền? | `catalog-api` service account riêng, không dùng tài khoản quản trị mặc định |
| **Làm gì?** (*action*) | Cần thao tác `get`, `list`, `update` hay `delete`? | API chỉ đọc một ConfigMap cần thiết, không cần đọc toàn bộ Secrets |
| **Ở đâu?** (*resource/scope*) | Trên resource, namespace, node hoặc đường mạng nào? | Chỉ namespace `app-prod`; chỉ đến database được chỉ định |
| **Khi nào?** (*time*) | Quyền phải tồn tại bao lâu? | Token CI ngắn hạn, hết hiệu lực sau lần build/deploy |
| **Chứng minh thế nào?** | Có kiểm thử và log để xác minh giới hạn? | Kiểm tra RBAC, Pod admission và các kết nối bị từ chối |

Tư duy thiết kế là **bắt đầu từ quyền không có**, sau đó mở từng quyền có căn cứ. Quyền cần xem xét định kỳ vì chức năng ứng dụng và kiến trúc thay đổi; quyền từng hợp lệ có thể trở nên dư thừa.

### 2.3. Hai nguyên tắc phối hợp ra sao?

Phòng thủ nhiều lớp trả lời **“đặt rào chắn ở đâu và xử lý thế nào khi một rào chắn thất bại?”**. Đặc quyền tối thiểu trả lời **“mỗi thành phần được phép làm đến đâu?”**. Có thể áp dụng đặc quyền tối thiểu ở nhiều lớp: token CI chỉ push một repository; image chạy bằng UID không đặc quyền; Pod không có quyền truy cập Kubernetes API; lưu lượng mạng chỉ đến dịch vụ phụ thuộc. Cách này làm ngắn đường tấn công và thu hẹp *blast radius* (vùng ảnh hưởng) khi một thành phần bị xâm nhập.

## 3. Xác định tài sản, ranh giới tin cậy và đường tấn công

Trước khi chọn công cụ, cần lập mô hình đe dọa tối thiểu cho một workload:

| Tài sản/ranh giới | Điều cần bảo vệ | Đường tấn công thường gặp | Câu hỏi kiểm soát |
| --- | --- | --- | --- |
| Mã nguồn và phụ thuộc | Tính toàn vẹn của source, dependency, build recipe | Dependency độc hại, pull request giả mạo | Ai được merge? Có kiểm tra thay đổi và khóa phiên bản/phụ thuộc? |
| Runner và hệ thống build | Credential, quyền ký, artefact đầu ra | Runner chia sẻ bị cài cắm, secret lộ trong log | Build có cô lập? Credential có ngắn hạn và giới hạn scope? |
| Image/registry | Tính xác thực, toàn vẹn và quyền phân phối image | Tag bị ghi đè, tài khoản push bị chiếm | Image được xác minh bằng digest/chữ ký trước deploy? |
| Control plane Kubernetes | Quyền tạo/sửa workload, đọc tài nguyên | Service account có Role/ClusterRole quá rộng | Ai có thể tạo Pod đặc quyền, mount volume hoặc đọc Secret? |
| Node và container runtime | Kernel, runtime socket, filesystem host | Escape container, mount Docker/containerd socket | Node có bản vá? Container có quyền host nào không? |
| Workload, mạng và dữ liệu | Dữ liệu ứng dụng, token, lưu lượng nội bộ | RCE, SSRF, chuyển tiếp ngang, rò rỉ Secret | Pod được phép truy cập những đích và tài nguyên nào? |
| Giám sát và khôi phục | Dấu vết tấn công, khả năng phát hiện/phục hồi | Log bị xóa, sự cố không có cảnh báo | Log có được chuyển ra ngoài workload, có quy trình xử lý? |

Ví dụ lập đường tấn công theo từng bước: **request không tin cậy → lỗ hổng ứng dụng → thực thi trong container → lấy token → gọi Kubernetes API → đọc Secret → truy cập dữ liệu**. Ở mỗi mũi tên, đặt một hoặc nhiều biện pháp ngăn chặn/phát hiện; khi thiếu biện pháp, ghi rõ đó là rủi ro cần ưu tiên.

## 4. Triển khai phòng thủ nhiều lớp theo vòng đời container

### 4.1. Trước và trong build: giảm nguy cơ tạo image không đáng tin

- **Nguồn và dependency:** review thay đổi bảo mật, hạn chế quyền merge, khóa phụ thuộc theo cơ chế thích hợp của hệ sinh thái, kiểm tra gói không tin cậy. Dùng SCA/image scanning để phát hiện CVE, nhưng ưu tiên xử lý dựa trên khả năng khai thác, mức độ tiếp xúc, ảnh hưởng và bản vá sẵn có; không chỉ nhìn con số CVSS.
- **Image tối giản:** dùng multi-stage build, chỉ sao chép artefact chạy cần thiết vào runtime image, loại bỏ compiler, package manager và shell khi ứng dụng không cần. Ít thành phần hơn thường làm giảm bề mặt tấn công và khối lượng cần vá.
- **Không nhúng secret:** không đặt token, private key, mật khẩu trong `ARG`, `ENV`, `RUN`, `COPY` hoặc file nằm trong build context. Xóa secret ở layer sau **không bảo đảm** secret biến mất khỏi các layer và cache trước. Khi build cần xác thực, dùng cơ chế secret mount của builder và chính sách cấp quyền ngắn hạn.
- **Builder tin cậy:** cô lập runner, giảm quyền truy cập registry/kho mã, cập nhật builder, kiểm soát plugin/action và tạo provenance/attestation khi hệ thống hỗ trợ.
- **Bản kê thành phần:** tạo SBOM gắn với chính xác image/digest. Dùng SBOM để đánh giá khi có CVE mới và kiểm tra thành phần qua các lần release; SBOM không thay thế scan hoặc review.

Ví dụ Dockerfile cho một dịch vụ Go chỉ cần chạy binary (phiên bản base image mang tính minh họa; dùng phiên bản đang được hỗ trợ, đã được đánh giá và pin digest trong môi trường thực tế):

```dockerfile
# syntax=docker/dockerfile:1
FROM golang:1.26-alpine AS build
WORKDIR /src

COPY go.mod go.sum ./
RUN go mod download
COPY . .
RUN CGO_ENABLED=0 go build -trimpath -o /out/api ./cmd/api

FROM gcr.io/distroless/static-debian12:nonroot
COPY --from=build --chown=65532:65532 /out/api /api
USER 65532:65532
EXPOSE 8080
ENTRYPOINT ["/api"]
```

Với Dockerfile trên, cần bảo đảm binary không yêu cầu shell hoặc thư viện động và ứng dụng có quyền đọc những file thực sự cần. `USER` là một lớp bảo vệ; khi chạy trên Kubernetes, vẫn phải cấu hình `securityContext`, chính sách admission và quyền mạng. Sử dụng `.dockerignore` để loại các tệp như `.git`, tài liệu nhạy cảm, artefact cục bộ khỏi build context.

### 4.2. Phân phối qua registry: chống thay thế và sử dụng image trái phép

- Phân quyền **pull** và **push** riêng cho từng repo và từng danh tính; runner chỉ push đích được giao, cluster chỉ pull image cần thiết. Không cấp quyền quản trị registry cho job build.
- Triển khai kết nối mã hóa, kiểm soát credential và rotation; ưu tiên danh tính workload/token ngắn hạn thay cho mật khẩu dùng chung lâu dài.
- Xem tag (`v1`, `stable`, `latest`) là **tên có thể thay đổi**; digest (`sha256:...`) xác định nội dung image. Triển khai bằng digest giúp xác định đúng artefact và hỗ trợ điều tra/rollback.
- Ký artefact/attestation và **xác minh tại điểm triển khai** theo chính sách tin cậy. Chỉ ký mà không có kiểm tra ở admission/deployment thì chưa tạo thành rào chắn thực thi.
- Scan image định kỳ, kể cả image cũ đang được sử dụng; xây quy trình chặn hoặc yêu cầu phê duyệt ngoại lệ có thời hạn đối với rủi ro nghiêm trọng. Giữ log push/pull và audit thay đổi chính sách registry.

### 4.3. Khi triển khai: biến nguyên tắc thành chính sách bắt buộc

- **Admission policy:** dùng Pod Security Admission (PSA), cùng policy engine như Kyverno/Gatekeeper nếu cần kiểm tra digest, registry cho phép, image signature, volume, nhãn hoặc các quy tắc đặc thù. PSA chỉ kiểm tra những tiêu chí Pod Security Standards liên quan; không tự xác thực chữ ký image.
- **Quyền Kubernetes:** service account riêng theo workload; dùng Role/RoleBinding cấp đúng verb/resource/namespace. Tránh bind `cluster-admin`, wildcard `*` hoặc sử dụng mặc định `default` khi không cần. Nếu ứng dụng không gọi API, tắt mount token tự động.
- **Quyền Linux:** chạy non-root; cấm privilege escalation; bỏ capabilities; chỉ thêm capability khi chứng minh cần; dùng seccomp mặc định và AppArmor/SELinux nếu được runtime/node hỗ trợ. Tránh `privileged: true`, `hostPID`, `hostNetwork`, hostPath tùy tiện và mount runtime socket.
- **Filesystem:** root filesystem read-only; chỉ mở vùng ghi cần thiết (ví dụ `/tmp` bằng `emptyDir`/tmpfs), volume mount read-only khi có thể. Tránh cho container quyền ghi vào thư mục hệ thống hoặc host.
- **Mạng:** mặc định chặn đường vào/ra không cần thiết, sau đó allowlist ứng dụng phụ thuộc. Kubernetes NetworkPolicy cần plugin mạng hỗ trợ thực thi; standard NetworkPolicy chủ yếu quy định kết nối theo Pod/namespace/IP/port, không mặc định cung cấp lọc tên miền hoặc mọi loại traffic ở lớp ứng dụng.
- **Tài nguyên:** đặt requests/limits, PID limit và quota phù hợp để giảm rủi ro cạn tài nguyên. Giới hạn CPU/RAM không thay thế kiểm soát an ninh, nhưng hỗ trợ giảm tác động của workload bất thường.

### 4.4. Trong runtime: quan sát hành vi, hạn chế leo thang

Tại thời điểm chạy, theo dõi thay đổi tiến trình và file, syscall bất thường, kết nối mạng mới, lệnh `exec` trái dự kiến, truy cập token hoặc metadata API không phù hợp. Một số cảm biến sử dụng audit kernel, eBPF hoặc cơ chế của runtime; cách thu thập và khả năng phát hiện phụ thuộc môi trường.

Khi xây luật cảnh báo, nên xuất phát từ **hành vi hợp lệ của workload**. Một container distroless chỉ chạy API có thể đáng nghi nếu xuất hiện shell hoặc `curl`; còn trong môi trường debug được phê duyệt, hành vi đó có thể hợp lệ. Cảnh báo phải có owner, hướng dẫn xử lý, thời gian lưu log và kênh phân loại false positive.

## 5. Đặc quyền tối thiểu theo từng phạm vi

| Phạm vi | Quyền dư thừa cần tránh | Thiết lập theo nguyên tắc tối thiểu |
| --- | --- | --- |
| User trong container | UID 0 không cần thiết | UID/GID không đặc quyền; file owner và quyền truy cập phù hợp |
| Linux capabilities | `CAP_SYS_ADMIN`, mọi capability mặc định không cần | `drop: ["ALL"]`, chỉ `add` capability được chứng minh cần |
| Privilege escalation | Setuid/setgid hoặc cơ chế cho phép tăng quyền | `allowPrivilegeEscalation: false`; kết hợp `no_new_privs` khi runtime hỗ trợ |
| Syscall/kernel | Quyền gọi syscall vượt nhu cầu | `seccompProfile: RuntimeDefault`; LSM profile phù hợp; cập nhật kernel |
| Filesystem/host | Ghi tùy ý root FS, mount host hoặc runtime socket | `readOnlyRootFilesystem`; volume tối thiểu, mount theo phạm vi hẹp |
| Kubernetes API | Token tự mount và RBAC đọc mọi Secret | Tắt automount khi không cần; Role/Binding thu hẹp theo namespace/resource/verb |
| Network | Pod vào/ra mọi nơi | Default-deny kết hợp allowlist các luồng cần thiết, quan sát flow |
| Secret | Secret trong image, log hoặc env dùng chung quá rộng | Secret manager, scope theo workload, hạn dùng/rotation, mount chỉ đọc |
| CI/CD và registry | Token quản trị chung, có quyền push mọi image | Danh tính per-job, token ngắn hạn, chỉ push/pull repo cần thiết |
| Người vận hành | Quyền truy cập cluster liên tục ở mức admin | RBAC theo chức năng, cấp quyền có thời hạn, audit hoạt động nhạy cảm |

**Điểm dễ nhầm:** `runAsNonRoot` không bảo đảm không có đường leo thang qua kernel; `readOnlyRootFilesystem` không khiến dữ liệu trong volume tự động read-only; `drop: ["ALL"]` không làm container an toàn nếu có lỗ hổng runtime hoặc mount nguy hiểm. Mỗi cấu hình bảo vệ một nhóm hành vi cụ thể, nên cần kiểm tra phối hợp.

## 6. Thực hành: bảo vệ một API chạy trên Kubernetes

**Tình huống:** dịch vụ `catalog-api` lắng nghe HTTP cổng `8080`, không gọi Kubernetes API, không cần quyền root, chỉ ghi file tạm trong `/tmp`, và chỉ cần kết nối đến một số dịch vụ phụ thuộc đã xác định. Mục tiêu là giảm quyền trước khi đưa vào production.

### 6.1. Áp chính sách namespace và Pod

Manifest sau cho thấy một cấu hình khởi đầu. Thay địa chỉ image và **digest hợp lệ** của release đã kiểm thử trước khi triển khai; dùng policy admission và chứng thực artefact của tổ chức để kiểm soát chính thức.

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: app-prod
  labels:
    pod-security.kubernetes.io/enforce: restricted
    pod-security.kubernetes.io/warn: restricted
    pod-security.kubernetes.io/audit: restricted
---
apiVersion: v1
kind: ServiceAccount
metadata:
  name: catalog-api
  namespace: app-prod
automountServiceAccountToken: false
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog-api
  namespace: app-prod
spec:
  replicas: 2
  selector:
    matchLabels:
      app: catalog-api
  template:
    metadata:
      labels:
        app: catalog-api
    spec:
      serviceAccountName: catalog-api
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        runAsGroup: 10001
        fsGroup: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: api
          image: registry.example.com/team/catalog-api@sha256:REPLACE_WITH_REAL_DIGEST
          ports:
            - containerPort: 8080
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop:
                - ALL
          resources:
            requests:
              cpu: 100m
              memory: 128Mi
            limits:
              cpu: 500m
              memory: 256Mi
          volumeMounts:
            - name: scratch
              mountPath: /tmp
      volumes:
        - name: scratch
          emptyDir:
            sizeLimit: 32Mi
```

Giải thích các lựa chọn quan trọng:

1. `restricted` yêu cầu nhiều điều kiện của Pod Security Standards khi tạo/cập nhật Pod; `warn` và `audit` giúp thấy vi phạm qua cảnh báo và audit event. Quy định cụ thể có thể khác theo phiên bản Kubernetes, vì vậy cần đối chiếu với version cluster đang dùng.
2. `runAsUser: 10001` và `runAsGroup: 10001` giả định image cùng dữ liệu của nó tương thích UID/GID này; `fsGroup: 10001` giúp cấp quyền theo nhóm đối với các volume được hỗ trợ. Kiểm tra quyền ghi `/tmp` trên cluster thực tế; chọn UID/GID và file permission phù hợp thay vì đổi sang `root` để né lỗi.
3. `allowPrivilegeEscalation: false`, `drop: [ALL]` và `RuntimeDefault` hạn chế các cách leo thang và thao tác kernel không cần thiết. Nếu tính năng hợp lệ bị chặn, xác định syscall/capability cụ thể rồi cân nhắc ngoại lệ tối thiểu có kiểm soát.
4. `readOnlyRootFilesystem: true` giữ phần root FS của image ở trạng thái read-only; `emptyDir` cung cấp riêng vùng `/tmp` có thể ghi. `emptyDir` có vòng đời cùng Pod và không phải kho dữ liệu bền vững. Giới hạn kích thước không thay cho giám sát và quota tài nguyên node.
5. `automountServiceAccountToken: false` làm giảm nguy cơ token Kubernetes bị lấy từ filesystem của Pod. Không cấp RoleBinding cho service account này nếu ứng dụng không cần gọi API; không nhầm việc “có tên service account” với “được cấp quyền”.

**Lưu ý về ví dụ:** Đây là một bản thiết kế tham khảo, chưa chứa Service, probe, imagePullSecret, chính sách ingress/egress cụ thể hoặc cấu hình secret/data store; bổ sung theo nhu cầu thực tế. Giá trị `REPLACE_WITH_REAL_DIGEST` là chỗ cần thay, không phải digest hợp lệ để chạy nguyên xi.

### 6.2. Chặn mặc định lưu lượng vào và ra

NetworkPolicy sau chọn các Pod trong namespace `app-prod` và mặc định chặn ingress/egress. Chỉ nên áp dụng sau khi đã xác định các luồng phục vụ ứng dụng, health check và DNS; tiếp đó tạo **allow policy** riêng cho từng đích hợp lệ.

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny
  namespace: app-prod
spec:
  podSelector: {}
  policyTypes:
    - Ingress
    - Egress
```

Các NetworkPolicy có hiệu lực **cộng gộp các luồng được cho phép**: một default-deny không ghi đè những allow policy khác đang tồn tại. Đồng thời, nếu CNI không thực thi NetworkPolicy thì YAML có thể được API server chấp nhận mà không thực sự chặn traffic. Cần thử kết nối được phép/bị từ chối và kiểm tra log/flow của dataplane. DNS thường cần được mở riêng; không giả định kube-dns có cùng namespace/label trên mọi cluster.

### 6.3. Đối chiếu cấu hình và quyền thực tế

Ví dụ lệnh kiểm tra sau khi đã thay digest và áp manifest ở môi trường thử nghiệm có quyền phù hợp:

```bash
# Kiểm tra policy label của namespace
kubectl get namespace app-prod --show-labels

# Xem trạng thái rollout và lý do Pod không được admission/schedule
kubectl -n app-prod rollout status deployment/catalog-api
kubectl -n app-prod describe deployment catalog-api
kubectl -n app-prod get events --sort-by=.lastTimestamp

# Xem cấu hình bảo mật đã khai báo trên Pod
kubectl -n app-prod get pods -l app=catalog-api -o yaml

# Xác minh service account không được cấp quyền đọc Secret
kubectl auth can-i get secrets \
  --as=system:serviceaccount:app-prod:catalog-api \
  -n app-prod

# Xem các chính sách mạng đang tồn tại
kubectl -n app-prod get networkpolicy
```

Kết quả `no` ở phép thử `kubectl auth can-i` là điều mong đợi **nếu** workload không cần quyền đọc Secret; nhưng nó không chứng minh đã khóa mọi loại tài nguyên hay tất cả namespace. Kiểm tra thêm các verb/resource/namespace quan trọng và các binding có sẵn. Trong phòng lab, dùng một Pod client được ủy quyền để thử **kết nối ứng dụng hợp lệ có đi qua được** và **kết nối không được phép có bị từ chối**; không dựa riêng vào việc manifest đã được `apply` thành công.

### 6.4. Nếu chạy Docker độc lập

Không có Kubernetes, cùng tư duy có thể được áp dụng tại lệnh chạy container:

```bash
docker run --rm \
  --user 10001:10001 \
  --read-only \
  --cap-drop=ALL \
  --security-opt=no-new-privileges:true \
  --pids-limit=128 \
  --memory=256m \
  --tmpfs /tmp:rw,nosuid,noexec,size=32m \
  --publish 127.0.0.1:8080:8080 \
  registry.example.com/team/catalog-api:v1.2.3
```

Lệnh trên giả định image chạy được bằng UID/GID được chọn và chỉ cần ghi `/tmp`. Địa chỉ publish `127.0.0.1` giới hạn cổng được xuất ra giao diện loopback của host; muốn đưa dịch vụ ra ngoài phải thiết kế lớp ingress/proxy thích hợp. Ví dụ dùng tag cho dễ đọc; trong triển khai cần thay bằng image được xác định và xác minh theo digest. Phân quyền Docker daemon/host cũng phải hạn chế vì người dùng có quyền điều khiển daemon thường có thể tạo container với quyền host rất cao.

## 7. Secrets, danh tính và quyền mạng: ba đường leo thang thường gặp

### 7.1. Secrets

Secret là tài sản cần giới hạn theo **đúng workload, phạm vi và vòng đời**. Không đưa secret vào source/image hoặc log. Kubernetes Secret là đối tượng trong API; nó không mặc nhiên tương đương một secret manager với quy trình rotation và kiểm soát truy cập đầy đủ. Với dữ liệu nhạy cảm, xem xét mã hóa dữ liệu Secret khi lưu trong etcd, hạn chế RBAC, audit truy cập và tích hợp kho bí mật bên ngoài khi phù hợp.

Tránh cấp cả tập secret của namespace chỉ vì ứng dụng cần một credential. Khi dùng volume chứa secret, giới hạn file/path và mount read-only; cân nhắc yêu cầu cập nhật/rotation và hành vi reload của ứng dụng. Secret dạng biến môi trường có thể thuận tiện nhưng thường không cập nhật động khi giá trị thay đổi, và có nguy cơ bị lộ qua các kênh chẩn đoán hoặc log không được quản lý.

### 7.2. Danh tính Kubernetes và cloud

Một Pod thường có thể dùng service account token để gọi Kubernetes API nếu token được mount. Một số môi trường còn gắn danh tính cloud cho Pod/node. Cần xem xét **cả quyền trong cluster và quyền ở hạ tầng ngoài cluster**: tắt token Kubernetes không đương nhiên thu hồi quyền truy cập cloud từ cơ chế workload identity khác. Mọi danh tính phải có danh sách thao tác và tài nguyên rõ ràng, log truy cập và cơ chế thu hồi khi bị lộ.

### 7.3. Kết nối mạng

Mạng mở hoàn toàn có thể biến một RCE giới hạn thành chuyển tiếp ngang hoặc rò rỉ dữ liệu. Lập ma trận luồng mạng theo nguồn, đích, protocol, port, mục đích; ví dụ `catalog-api → database:5432` và `catalog-api → DNS` nếu ứng dụng thực sự cần. Đối với kết nối đi Internet, cần kiểm soát bổ sung như proxy/egress gateway, DNS policy, firewall hoặc service mesh khi thích hợp. **Đừng đánh đồng NetworkPolicy với tường lửa ứng dụng (WAF) hoặc cơ chế lọc URL.**

## 8. Xây dựng kiểm soát có thể kiểm chứng

Một chính sách bảo mật chỉ hữu ích khi chứng minh được nó đang có hiệu lực. Nên phân biệt ba mức:

1. **Khai báo:** YAML, Dockerfile, policy repository chứa cấu hình mong muốn.
2. **Thực thi:** admission controller, container runtime, kernel, CNI và RBAC thực sự áp dụng cấu hình đó.
3. **Quan sát:** test chủ động, audit event, log, metrics và cảnh báo xác nhận hành vi hợp lệ vẫn hoạt động, hành vi ngoài phạm vi bị từ chối.

Ví dụ kiểm thử bảng sau trong môi trường thử nghiệm có kiểm soát:

| Giả định bảo mật | Phép thử tích cực | Phép thử từ chối | Bằng chứng cần lưu |
| --- | --- | --- | --- |
| API chạy non-root | Dịch vụ phục vụ cổng 8080 bình thường | Pod yêu cầu chạy root bị admission từ chối theo chính sách | Pod spec, admission event, kết quả kiểm thử |
| Root FS chỉ đọc | Ứng dụng ghi tệp tạm vào `/tmp` | Ghi thử vào đường dẫn trên root FS không mount writable bị lỗi | Log/test kết quả filesystem |
| Service account không có quyền đọc Secret | API khởi động mà không cần token | Yêu cầu `get secrets` dưới danh tính đó bị từ chối | `kubectl auth can-i`, log audit tương ứng |
| Mạng theo allowlist | API truy cập được database được phép | Kết nối đến đích không cho phép thất bại | Kết quả thử từ Pod, CNI flow log |
| Image đã xác minh | Image được phê duyệt được admission cho phép | Image không đúng chính sách trust/digest bị từ chối | Admission decision và thông tin release |

Khi thay đổi profile seccomp, mạng hoặc privilege, chạy regression test chức năng. Nếu ứng dụng lỗi sau hardening, hãy xác định chính xác quyền nào thiếu và vì sao; ghi lại ngoại lệ cùng chủ sở hữu, phạm vi và ngày xem xét lại. Không tắt toàn bộ lớp bảo vệ chỉ để xử lý nhanh một trường hợp cục bộ.

## 9. Mô hình sự cố: một lớp bị vượt qua thì điều gì xảy ra?

Giả sử hệ thống phát hiện tiến trình bất thường trong Pod `catalog-api`. Một kịch bản xử lý chuẩn cần cân bằng **cô lập nhanh** và **giữ dấu vết phục vụ điều tra**:

| Giai đoạn | Việc cần làm | Mục tiêu bảo mật |
| --- | --- | --- |
| **Phát hiện và xác nhận** | Đối chiếu alert runtime, log ứng dụng, audit Kubernetes, image digest, thay đổi triển khai và network flow | Xác định đây là hành vi bất thường thật, nhận diện Pod/node liên quan |
| **Giới hạn ảnh hưởng** | Tùy mức khẩn cấp, chặn đường egress nguy hiểm, thu hồi credential, cô lập workload/node theo quy trình đã phê duyệt | Ngăn chuyển tiếp ngang và rò rỉ tiếp diễn |
| **Giữ bằng chứng** | Thu thập thông tin Pod, image digest, sự kiện, log off-node, dữ liệu forensic theo khả năng và quy định tổ chức | Tránh mất dữ liệu dễ biến mất khi Pod bị xóa/thay mới |
| **Xác định nguyên nhân** | Kiểm tra CVE/app, cấu hình quyền, bí mật bị lộ, thay đổi pipeline/registry, phạm vi tài nguyên bị truy cập | Phân biệt điểm xâm nhập và quyền đã bị khai thác |
| **Khôi phục an toàn** | Vá lỗi, tạo image mới từ pipeline tin cậy, xác minh artefact, rotate token/secret bị ảnh hưởng và redeploy | Loại bỏ nguyên nhân và credential bị chiếm |
| **Rút kinh nghiệm** | Bổ sung kiểm soát/phép thử/cảnh báo, đặt người chịu trách nhiệm và thời hạn | Giảm xác suất lặp lại và rút ngắn thời gian phát hiện/khống chế |

Xóa Pod ngay có thể làm mất dữ liệu tạm hoặc bằng chứng runtime; ngược lại, trì hoãn cô lập khi dữ liệu đang rò rỉ sẽ làm tăng thiệt hại. Quyết định theo playbook, mức độ nghiêm trọng và khả năng giữ bằng chứng của nền tảng. Không coi “Pod đã restart” là xử lý xong nếu credential, image hoặc node vẫn bị ảnh hưởng.

## 10. Những sai lầm cần tránh

| Ngộ nhận | Vì sao sai | Cách tiếp cận đúng |
| --- | --- | --- |
| “Image quét sạch CVE thì an toàn.” | Quét không bao phủ cấu hình runtime, secret, quyền cloud và mọi kiểu lỗ hổng logic | Kết hợp scan với hardening, policy, giám sát và xử lý ngoại lệ |
| “Chạy non-root là đủ.” | Kernel, capability, volume host và RBAC vẫn là các đường tấn công khác | Kiểm soát đồng thời quyền process, hệ thống file, API và mạng |
| “Đã ký image thì không thể có mã độc.” | Chữ ký gắn artefact với nguồn ký được tin, nguồn đó cũng có thể bị xâm nhập | Bảo vệ danh tính ký, build provenance, xác minh policy và phân tích artefact |
| “RBAC chỉ là chuyện của quản trị viên.” | Pod hoặc CI thường có token có thể dùng để gọi API | Xem xét RBAC cho mọi danh tính người, workload và automation |
| “Đã có NetworkPolicy YAML là chắc chắn chặn.” | CNI có thể không thực thi, allow policy khác vẫn có hiệu lực | Kiểm tra năng lực CNI, trạng thái enforcement và luồng thực tế |
| “Đóng hết quyền là bảo mật nhất.” | Cấu hình không thể vận hành thường dẫn đến ngoại lệ rộng hoặc tắt kiểm soát | Bắt đầu default-deny, mở đúng chức năng và kiểm thử luồng hợp lệ |
| “Mọi cảnh báo runtime đều là xâm nhập.” | Build/debug/maintenance hợp lệ có thể tạo hành vi tương tự | Baseline theo workload, xác minh ngữ cảnh và tinh chỉnh chính sách |

## 11. Bài tập tình huống và tiêu chí hoàn thành

**Đề bài:** Một đội triển khai dịch vụ thanh toán lên Kubernetes. Container hiện chạy bằng `root`, dùng tag `latest`, Pod tự mount service account token mặc định, RBAC có quyền đọc Secret toàn namespace, mở egress tới mọi đích và ghi log ngay trong filesystem của container. Hệ thống đã có công cụ scan image hằng ngày.

**Yêu cầu thực hành:**

1. Vẽ một đường tấn công gồm ít nhất ba bước từ lỗ hổng ứng dụng đến tài sản quan trọng; đánh dấu biện pháp chặn/phát hiện tương ứng cho từng bước.
2. Lập ma trận quyền cần thiết của container, Kubernetes service account, CI runner và registry. Nêu quyền nào loại bỏ hoàn toàn, quyền nào phải hạn chế theo resource/namespace/thời gian.
3. Đề xuất thay đổi Dockerfile/Pod/NetworkPolicy và cơ chế phân phối image để giảm quyền, giữ chức năng thanh toán. Chỉ ra các dependency, đường ghi và luồng mạng phải allowlist.
4. Thiết kế ít nhất **một phép thử được phép** và **một phép thử bị từ chối** cho mỗi ranh giới: Linux/file system, Kubernetes API, mạng và image admission.
5. Xây dựng kịch bản phát hiện truy cập Secret bất thường, cô lập, thu hồi credential, bảo toàn log và redeploy image hợp lệ.

**Sản phẩm mong đợi:** sơ đồ đường tấn công; bảng quyền theo chủ thể–hành động–tài nguyên; manifest tham khảo; bảng kiểm thử với kết quả thực tế; kế hoạch ứng phó gồm owner và thứ tự xử lý. Bản hoàn thành đạt yêu cầu khi chứng minh được workload **vẫn phục vụ nghiệp vụ** và **không thực hiện được những thao tác nằm ngoài quyền đã cấp** trên nền tảng thử nghiệm.

## 12. Checklist áp dụng vào dự án

- [ ] Đã xác định workload, tài sản, các ranh giới tin cậy và các đường tấn công có khả năng xảy ra.
- [ ] Image có nguồn rõ ràng, thành phần tối thiểu, scan/SBOM gắn với digest và quy trình cập nhật vá lỗi.
- [ ] Registry/CI được phân quyền theo repo và công việc; artefact được xác minh khi triển khai.
- [ ] Container chạy non-root, bỏ capability không cần, tránh privilege escalation, seccomp phù hợp.
- [ ] Không dùng quyền host, mount nguy hiểm hoặc filesystem ghi rộng nếu chưa có lý do được phê duyệt.
- [ ] Service account và quyền cloud chỉ có các quyền cần thiết; token và secret được giới hạn vòng đời/phạm vi.
- [ ] Có chính sách mạng theo luồng nghiệp vụ, đã kiểm chứng việc CNI thực thi và các ngoại lệ.
- [ ] Log/audit/runtime alert được theo dõi ngoài workload; có người phụ trách và playbook ứng phó.
- [ ] Có thử nghiệm cả trường hợp được phép và bị từ chối, cùng cách xử lý lỗi chức năng sau hardening.

## Kết luận

**Phòng thủ nhiều lớp** làm giảm khả năng một điểm yếu duy nhất dẫn đến sự cố nghiêm trọng; **đặc quyền tối thiểu** giới hạn những gì kẻ tấn công có thể làm nếu giành quyền trong một thành phần. Trong container security, hai nguyên tắc phải được áp dụng liên tục từ source/build và registry đến Pod, kernel, network, secrets và ứng phó sự cố. Tiêu chí quyết định là **quyền thực tế được kiểm soát, hành vi bất thường được phát hiện và hệ thống có thể phục hồi có chứng cứ** — không chỉ là việc manifest có nhiều thuộc tính bảo mật hoặc bảng scan ít CVE.
