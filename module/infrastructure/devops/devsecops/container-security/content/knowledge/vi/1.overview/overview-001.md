# Container là gì và bảo mật container giải quyết vấn đề nào

> **Học phần:** `DEVSECOPS_CONTAINER_SECURITY` — Bảo mật container trong suốt quá trình thiết kế, xây dựng image, phân phối, triển khai và vận hành workload.  
> **Chương:** Tổng quan.  
> **Mục tiêu của bài:** Hiểu bản chất của container, nhận diện tài sản và ranh giới tin cậy, giải thích vì sao container cần một chiến lược bảo mật riêng và biết áp dụng những biện pháp phòng vệ đầu tiên.

## 1. Vấn đề cần giải quyết

Hãy hình dung một nhóm phát triển đóng gói API xử lý đơn hàng vào image, đẩy image lên registry và triển khai thành nhiều Pod trên Kubernetes. Dịch vụ chạy ổn định, các máy chủ ít gặp xung đột thư viện và việc mở rộng rất nhanh. Nhưng một số câu hỏi vẫn chưa có lời giải:

- Image được xây dựng từ mã nguồn và thư viện nào? Có phụ thuộc bị cài mã độc hoặc mang lỗ hổng đã biết không?
- Ai có quyền đẩy đè image lên registry? Workload đang chạy có đúng image đã được kiểm tra hay không?
- Một tiến trình bị khai thác bên trong container có thể đọc secrets, truy cập hệ thống tệp của node, gọi Kubernetes API hay kết nối tới dịch vụ khác không?
- Khi xuất hiện hành vi bất thường lúc chạy, ai phát hiện, cô lập, điều tra và khôi phục workload?

**Bảo mật container** là tập hợp các nguyên tắc, cấu hình, kiểm soát và hoạt động vận hành nhằm giảm khả năng những rủi ro trên xảy ra và hạn chế hậu quả khi một lớp phòng vệ thất bại. Nó bao trùm **phần mềm được đóng gói, hệ thống tạo và lưu image, hạ tầng chạy container, cơ chế điều phối, quyền truy cập và giám sát runtime**.

Điểm mấu chốt: **đóng gói ứng dụng thành container không tự làm ứng dụng trở nên an toàn**. Container giúp triển khai nhất quán và tạo một số ranh giới cô lập; chất lượng của các ranh giới đó phụ thuộc vào kernel, runtime, cấu hình, quyền và cách vận hành.

Sau bài này, người học có thể:

1. Phân biệt **image**, **container**, **registry**, **runtime**, **host** và **Pod**.
2. Giải thích vai trò của Linux namespaces, cgroups và những hạn chế của cô lập container.
3. Vẽ được đường đi của một image từ mã nguồn đến workload đang chạy; gắn rủi ro và biện pháp kiểm soát ở từng chặng.
4. Nhận diện các tình huống nguy hiểm như chạy với đặc quyền cao, nhúng secrets vào image, dùng image không xác thực, gắn Docker socket hay cho phép mạng quá rộng.
5. Đọc được cấu hình giới hạn quyền cơ bản của container/Pod và diễn giải mục đích từng lựa chọn.
6. Nêu quy trình phản ứng đầu tiên khi nghi ngờ container đã bị xâm nhập.

## 2. Container thực chất là gì?

### 2.1. Container không phải một máy ảo thu nhỏ

**Container** là một hoặc nhiều tiến trình được khởi chạy cùng những thiết lập cô lập và giới hạn tài nguyên nhất định. Trên Linux, chúng vẫn sử dụng **kernel của hệ điều hành host**. Container nhìn thấy một môi trường riêng về tiến trình, mạng, filesystem và một số tài nguyên, nhưng không sở hữu kernel riêng.

Ví dụ: cùng một node Linux có thể chạy ba container API, worker và reverse proxy. Mỗi container có không gian tiến trình và filesystem riêng, trong khi việc thực thi system call cuối cùng vẫn đi qua kernel dùng chung của node đó.

Các thành phần cần phân biệt:

| Thành phần | Chức năng | Điểm cần quan tâm về bảo mật |
|---|---|---|
| **Dockerfile/định nghĩa build** | Mô tả cách tạo image | Base image, quyền người dùng, lệnh build, secrets và nội dung được sao chép |
| **Image** | Tập hợp lớp filesystem và metadata để khởi chạy ứng dụng | Phụ thuộc, lỗ hổng, dữ liệu nhạy cảm, tính toàn vẹn và nguồn gốc |
| **Container** | Phiên chạy của image với tiến trình và cấu hình runtime | Quyền Linux, syscall, mount, mạng, tài nguyên, secrets |
| **Registry** | Kho lưu trữ và phân phối image | Xác thực, phân quyền push/pull, kiểm tra chữ ký, thay đổi tag |
| **Container runtime** | Thành phần tạo và quản lý container | Lỗ hổng runtime, cấu hình cô lập, bản vá host |
| **Host/node** | Hệ điều hành và tài nguyên thực chạy container | Kernel dùng chung, quyền root, filesystem, tài nguyên máy |
| **Pod (Kubernetes)** | Đơn vị triển khai gồm một hay nhiều container cùng chia sẻ một số tài nguyên như network namespace | Service account, Pod security, các volume, khả năng giao tiếp giữa container trong Pod |

Một **image** là khuôn mẫu bất biến theo nội dung khi xác định bằng digest; một **container** là thực thể chạy từ khuôn mẫu đó, có thêm cấu hình, vùng ghi và trạng thái. Một image có thể sinh nhiều container. **Tag** như `api:stable` là tên tham chiếu có thể bị chuyển sang nội dung khác; **digest** như `sha256:...` định danh nội dung image cụ thể.

> **Ghi nhớ:** Bảo vệ source code nhưng bỏ qua build pipeline, registry hoặc cấu hình runtime vẫn để lại đường tấn công tới ứng dụng đang chạy.

### 2.2. Những cơ chế Linux đứng sau sự cô lập

| Cơ chế | Nó giúp làm gì? | Điều nó **không** tự bảo đảm |
|---|---|---|
| **Namespaces** | Tạo góc nhìn riêng cho tiến trình (PID, mount, network, IPC, UTS; user namespace nếu bật) | Không ngăn mọi tương tác với kernel; cấu hình chia sẻ host namespace làm giảm cô lập |
| **cgroups** | Theo dõi và giới hạn CPU, bộ nhớ, số tiến trình cùng tài nguyên được hỗ trợ | Không chứng minh ứng dụng không độc hại; chỉ giảm một số kiểu chiếm tài nguyên |
| **Linux capabilities** | Chia nhỏ quyền đặc biệt của root để cấp/drop chính xác hơn | Vẫn nguy hiểm nếu cấp các quyền mạnh như `CAP_SYS_ADMIN` hoặc cho phép `--privileged` |
| **seccomp** | Lọc những system call tiến trình được phép thực hiện | Không thay thế việc vá lỗ hổng hay kiểm soát network/filesystem |
| **AppArmor/SELinux** | Áp chính sách kiểm soát truy cập bắt buộc khi host hỗ trợ và được cấu hình | Không có hiệu quả nếu profile/chính sách không được bật hoặc quá rộng |
| **User namespaces/rootless** | Ánh xạ danh tính trong container sang danh tính ít quyền hơn ở host hoặc chạy daemon không cần root | Vẫn cần kiểm soát mount, socket, kernel, network và các quyền khác |

Chẳng hạn, tiến trình có UID 0 **bên trong** container không mặc nhiên có toàn quyền trên host. Tuy nhiên, nó vẫn đáng quan tâm: nếu không có user namespace thích hợp, được gắn đường dẫn host quan trọng, được cấp capability mạnh hoặc có lỗ hổng kernel/runtime, khả năng vượt phạm vi container có thể tăng đáng kể.

Một ví dụ đặc biệt nguy hiểm là **mount Docker socket** (`/var/run/docker.sock`) vào container. Nếu tiến trình truy cập được daemon Docker với quyền mạnh, nó có thể yêu cầu daemon tạo container mới và truy cập tài nguyên host. Chỉ thay UID của ứng dụng thường không giải quyết được rủi ro cấp quyền thông qua socket này.

### 2.3. Container và máy ảo khác nhau ở đâu?

| Tiêu chí | Container Linux thông thường | Máy ảo (VM) |
|---|---|---|
| Kernel | Dùng chung kernel host | Có kernel guest riêng |
| Đơn vị cô lập chính | Tiến trình và tài nguyên do kernel quản lý | Hệ điều hành guest chạy trên hypervisor |
| Khởi động, mật độ | Thường nhanh, nhẹ, nhiều workload mỗi host | Thường tốn tài nguyên hơn |
| Ranh giới bảo mật | Phụ thuộc chặt vào kernel, runtime và cấu hình | Có thêm ranh giới hypervisor/guest; vẫn có lỗ hổng và cấu hình sai |
| Vận hành | Cần quản trị image, runtime, orchestrator, policies | Cần quản trị image VM, guest OS, hypervisor, mạng |

Không nên hiểu “VM luôn an toàn” hay “container luôn không an toàn”. Lựa chọn phụ thuộc mô hình đe dọa, mức độ tin cậy giữa các workload, yêu cầu đa thuê bao và khả năng quản trị. Với workload ít tin cậy, có thể cần tăng mức cô lập bằng node riêng, VM hoặc giải pháp sandbox chuyên dụng.

## 3. Container đi từ mã nguồn đến production như thế nào?

```mermaid
flowchart LR
    A["Mã nguồn và phụ thuộc"] --> B["CI / Build image"]
    B --> C["Quét image + tạo SBOM"]
    C --> D["Ký / ghi nhận nguồn gốc"]
    D --> E["Registry"]
    E --> F["Xác minh + policy trước deploy"]
    F --> G["Node / Pod / Container runtime"]
    G --> H["Giám sát + phản ứng sự cố"]
    H -. "Phản hồi và khắc phục" .-> A
```

Diễn giải một vòng đời cơ bản:

1. **Thiết kế và viết mã:** chọn thư viện, base image, cấu hình ứng dụng và cách nhận secrets.
2. **Build:** pipeline dùng Dockerfile hoặc công cụ tương đương để tạo image. Đây là nơi cần bảo vệ môi trường build, dependency, biến nhạy cảm và nguồn đầu vào.
3. **Kiểm tra và tạo bằng chứng:** quét lỗ hổng, tìm secrets, tạo **SBOM** (Software Bill of Materials: danh mục thành phần phần mềm), kiểm tra cấu hình, ghi nhận thông tin nguồn gốc/provenance và có thể ký image.
4. **Phân phối:** đẩy image tới registry với quyền phù hợp; quản lý tag, digest, quyền xóa/sửa và chính sách lưu giữ.
5. **Triển khai:** Kubernetes hoặc công cụ khác tham chiếu image; chính sách xác minh nguồn gốc, quyền chạy, network, volume và service account được áp dụng.
6. **Runtime:** kernel, runtime và orchestrator vận hành container; hệ thống quan sát phát hiện hành vi bất thường, cung cấp bằng chứng và hỗ trợ ứng phó.
7. **Duy trì:** khi phát hiện CVE, cấu hình sai hoặc xâm nhập, tạo image mới đã sửa, triển khai lại và điều tra nguyên nhân.

Toàn bộ luồng này là **chuỗi cung ứng phần mềm** của workload container. Nếu một mắt xích bị chiếm quyền, kẻ tấn công có thể cung cấp một image có vẻ hợp lệ ở các bước phía sau.

## 4. Bảo mật container giải quyết những vấn đề nào?

### 4.1. Rủi ro từ chính image và phần mềm bên trong

Một image có thể chứa:

- Thư viện hoặc gói hệ điều hành có **lỗ hổng CVE** đã công bố.
- Dependency độc hại hoặc base image bị thay đổi ngoài ý muốn.
- Công cụ không cần thiết như shell, trình biên dịch, trình quản lý gói, làm tăng bề mặt tấn công.
- Khóa riêng, token, mật khẩu, file `.env` hay thông tin cấu hình bị vô tình sao chép vào layer.
- Ứng dụng có lỗi logic, lỗi xác thực hoặc lỗ hổng chưa có CVE.

Một điểm dễ bỏ sót: **xóa secret ở Dockerfile layer sau không bảo đảm secret đã biến mất khỏi các layer trước**. Nếu file nhạy cảm từng được `COPY` hoặc ghi vào layer, người có image có thể tìm lại dữ liệu đó. Không đưa secret vào build context; dùng cơ chế secret dành cho build và secret lúc chạy khi cần.

**SBOM** giúp trả lời “trong image có những thành phần gì, phiên bản nào?”; **scanner** giúp tìm vấn đề đã biết trong phạm vi dữ liệu và khả năng phân tích của nó. SBOM không phải bằng chứng vô hại; scanner có thể bỏ sót lỗ hổng, cho kết quả sai hoặc chưa biết một CVE mới. Cần theo dõi bản vá và đánh giá ngữ cảnh khai thác thực tế.

### 4.2. Rủi ro bị đánh tráo image trên đường phân phối

Nếu pipeline hoặc registry bị chiếm quyền, kẻ tấn công có thể đẩy image bị cấy mã độc rồi chuyển tag `production` sang image đó. Workload mới có thể kéo image ngoài ý muốn mà không thấy thay đổi trong deployment manifest.

Các biện pháp giảm rủi ro gồm:

- Giới hạn **ai được push, pull, xóa, sửa tag**; dùng tài khoản dịch vụ có phạm vi tối thiểu.
- Dùng **digest** để triển khai đúng nội dung đã kiểm tra; quản lý bất biến tag khi phù hợp.
- Kiểm tra **chữ ký image/attestation và chuỗi tin cậy** theo chính sách của tổ chức.
- Bảo vệ CI/CD runner, token, quyền release và thông tin xuất xứ của artifact.
- Thiết lập chính sách cho phép registry/image được tin cậy, lưu audit log thay đổi.

**Digest** giải quyết vấn đề định danh nội dung, còn **chữ ký và provenance** hỗ trợ trả lời “ai/từ đâu tạo ra nội dung này?”. Ký image không chứng minh mã không có lỗi; nó giúp tránh tin nhầm artifact không đúng nguồn.

### 4.3. Rủi ro từ quyền chạy quá lớn

Một ứng dụng bị khai thác có thể gây hậu quả lớn hơn nếu chạy root, có `--privileged`, bật `allowPrivilegeEscalation`, được gắn đường dẫn nhạy cảm của host, hoặc có service account được cấp quyền Kubernetes quá rộng.

Các lớp giới hạn thường dùng:

- Chạy với **UID/GID không phải root** và cân nhắc user namespaces/rootless.
- **Không bật privileged** trừ khi đã có lý do rõ ràng và đánh giá riêng.
- **Drop capabilities** không dùng, chỉ thêm từng quyền thực sự cần thiết.
- Chặn **privilege escalation**, áp `seccomp: RuntimeDefault` và cơ chế MAC nếu hạ tầng hỗ trợ.
- Đặt root filesystem **read-only**; cấp đúng vùng ghi tạm thời tối thiểu.
- Giới hạn đường dẫn mount, service account, RBAC và network.
- Thiết lập giới hạn CPU, bộ nhớ, PID để giảm tác động của việc chiếm tài nguyên.

Không có một cờ cấu hình nào bảo vệ mọi thứ. Ví dụ, `readOnlyRootFilesystem` ngăn ghi lên lớp root của container nhưng ứng dụng vẫn có thể ghi vào volume được mount có quyền ghi; quyền đó phải được kiểm soát riêng.

### 4.4. Rủi ro mất secrets và di chuyển ngang

Ứng dụng thường phải lấy mật khẩu cơ sở dữ liệu, API token hoặc khóa chứng thực. Khi container bị xâm nhập, kẻ tấn công có thể tìm secrets trong filesystem, environment, volume, log hoặc truy cập hệ thống cấp secrets bằng danh tính của workload.

Biện pháp cần kết hợp:

1. **Không nhúng secrets vào image, source, CI logs hoặc lệnh build.**
2. Cấp đúng secret cho đúng workload; ưu tiên cơ chế cấp phát an toàn, luân chuyển và thời hạn sống phù hợp.
3. Tránh tự động gắn token Kubernetes API cho Pod **không cần** dùng API (`automountServiceAccountToken: false`).
4. Hạn chế network egress/ingress để container bị chiếm quyền khó kết nối tới đích tùy ý hoặc dịch vụ nội bộ khác.
5. Giới hạn quyền tài khoản dịch vụ ở mức tài nguyên và thao tác thực sự cần.

Secrets đặt trong biến môi trường không tự động an toàn: chúng có thể lộ qua quyền đọc tiến trình, dump lỗi, log hoặc các công cụ debug. Chọn cơ chế cấp và tiêu hủy secrets theo mô hình đe dọa của hệ thống.

### 4.5. Rủi ro chỉ xuất hiện khi ứng dụng đang chạy

Image có thể vượt qua scanner rồi ứng dụng vẫn bị khai thác thông qua endpoint, thư viện runtime, hành vi người dùng hoặc cấu hình mạng. Vì vậy còn cần:

- Theo dõi **tiến trình lạ**, shell được tạo bất thường, system call đáng ngờ hoặc cố ghi vào đường dẫn nhạy cảm.
- Phát hiện kết nối đến tên miền/IP không mong đợi, quét mạng nội bộ hoặc truy cập Kubernetes API trái với chức năng ứng dụng.
- Theo dõi thay đổi file, truy cập secret, mức CPU/bộ nhớ/PID và lỗi bất thường.
- Cảnh báo có ngữ cảnh (workload nào, image digest gì, node nào, danh tính nào) và có quy trình ứng phó.

**Quét trước khi deploy** và **giám sát khi chạy** giải quyết các lớp rủi ro khác nhau; cả hai cần thiết.

## 5. Tư duy theo tài sản, đối thủ và ranh giới tin cậy

Trước khi chọn công cụ, hãy đặt ba câu hỏi:

- **Cần bảo vệ gì?** Dữ liệu khách hàng, token, khóa ký, artifact phát hành, tài khoản CI/CD, registry, Kubernetes API, node và các dịch vụ nội bộ.
- **Ai hoặc điều gì có thể gây hại?** Dependency bị cấy mã, tài khoản registry bị lộ, người dùng khai thác API, workload nội bộ bị chiếm quyền hoặc nhân sự vô tình cấu hình sai.
- **Từ đâu sang đâu có sự chuyển mức tin cậy?** Internet → API; source ngoài → build; build → registry; registry → cluster; container → host; workload → API server; Pod → cơ sở dữ liệu.

Ví dụ với API đơn hàng:

```mermaid
flowchart TD
    U["Người dùng Internet"] -->|HTTPS| API["Pod API đơn hàng"]
    API -->|Danh tính ứng dụng + network| DB[("Cơ sở dữ liệu đơn hàng")]
    CI["CI/CD"] --> REG["Registry nội bộ"]
    REG -->|Pull theo digest| API
    API -. "Chạy trên" .-> NODE["Node Linux / kernel dùng chung"]
    API -. "Token nếu được cấp" .-> K8S["Kubernetes API"]
```

Giả sử có lỗi thực thi mã từ xa (RCE) trên API. Để phân tích **hậu quả**, không dừng ở câu “container bị hack”. Hãy lần theo các bước tiếp theo:

| Điểm chuyển | Câu hỏi phân tích | Kiểm soát quan trọng |
|---|---|---|
| Internet → ứng dụng | Kẻ tấn công có thể gọi chức năng nào? | Xác thực, kiểm tra đầu vào, vá ứng dụng, hạn chế lưu lượng |
| Ứng dụng → tiến trình/container | Tiến trình chạy với UID, capabilities nào? | Non-root, seccomp, drop capabilities, chặn tăng quyền |
| Container → filesystem/mount | Có file hay volume nhạy cảm nào ghi/đọc được? | Read-only rootfs, volume tối thiểu, secrets có phạm vi |
| Container → network | Có thể tới DB, metadata service hoặc mạng khác không? | NetworkPolicy, firewall/egress policy, xác thực từng dịch vụ |
| Pod → Kubernetes API | Token có tự gắn? RBAC cho phép làm gì? | Tắt auto-mount khi không dùng, RBAC tối thiểu |
| Container → host | Có hostPath, host namespace, socket hoặc đặc quyền mạnh không? | Hạn chế mount/privileged, vá kernel/runtime, cô lập node |

Bài học của mô hình trên: **giả định đôi khi lớp ứng dụng sẽ bị xâm nhập**, rồi thiết kế để sự cố khó lan sang dữ liệu, các Pod khác và host.

## 6. Các lớp phòng vệ theo vòng đời DevSecOps

### 6.1. Trước và trong khi build: giảm nguy cơ từ nguồn vào

- Chọn base image có nguồn rõ ràng, còn được bảo trì và ít thành phần cần thiết.
- Dùng **multi-stage build** để không đưa trình biên dịch, công cụ debug và dependency build sang image cuối.
- Rà soát dependency, lockfile, Dockerfile và build context (ví dụ `.dockerignore`).
- Chạy kiểm tra secret, SCA/dependency scan, image vulnerability scan và tạo SBOM trong CI.
- Ưu tiên build tái lập theo khả năng, ghi nhận nguồn build và cố định input quan trọng.
- Quản lý token/secret build bằng cơ chế secret của pipeline/build engine, không truyền vào `ARG`/`ENV` khi có nguy cơ lưu vết.
- Đưa bản sửa vào **image mới** và kiểm tra lại; không coi việc sửa thủ công trong một container đang chạy là cách phát hành.

Minh họa Dockerfile cho một ứng dụng Go nhỏ có entrypoint `./cmd/api`:

```dockerfile
# Minh họa; trong dự án thực tế chọn bản còn được hỗ trợ và
# cố định base image bằng digest đã kiểm chứng trong CI.
FROM golang:1.25-alpine AS builder
WORKDIR /src

COPY go.mod go.sum ./
RUN go mod download

COPY . .
RUN CGO_ENABLED=0 go build -trimpath -o /out/api ./cmd/api

# Image runtime không chứa toolchain Go.
FROM gcr.io/distroless/static-debian12:nonroot
COPY --from=builder /out/api /api
USER 65532:65532
ENTRYPOINT ["/api"]
```

Thiết kế trên giới hạn bề mặt tấn công: toolchain ở lại stage build, tiến trình chạy không phải root và image cuối có ít công cụ phụ. **Chưa thể kết luận image an toàn** chỉ từ Dockerfile: vẫn phải quét các thành phần, kiểm tra mã ứng dụng, provenance và cấu hình chạy. Đổi tag `golang:1.25-alpine` và image runtime sang digest đã xác minh tại thời điểm phát hành; ví dụ này cố ý không bịa một giá trị SHA-256.

### 6.2. Khi lưu trữ và phân phối: giữ đúng artifact

Yêu cầu tối thiểu cho registry ở môi trường sản xuất thường gồm:

- Xác thực mạnh và phân quyền riêng cho tài khoản build/push, deploy/pull và admin.
- Kết nối mã hóa, audit log, cơ chế xoay vòng và thu hồi credential.
- Chính sách giữ image, kiểm soát xóa và cơ chế ngăn thay đổi artifact/tag khi phù hợp.
- Quét tại thời điểm push và quét lại khi có thông tin lỗ hổng mới.
- Đẩy **SBOM**, chữ ký và provenance liên kết với đúng digest; xác minh trước khi chạy theo chính sách.

Ví dụ tham chiếu `registry.example.com/team/api@sha256:<digest>` biểu thị một image theo nội dung. Chuỗi `<digest>` chỉ là chỗ điền thông số và **không phải giá trị hợp lệ để chạy**; thay bằng digest thật do công cụ build/registry cung cấp.

### 6.3. Khi triển khai: thực thi chính sách trước khi Pod chạy

Trong Kubernetes, cân nhắc kết hợp:

- **Pod Security Standards** (`Baseline` hoặc `Restricted` tùy workload), thực thi bằng Pod Security Admission và/hoặc công cụ chính sách tương thích.
- `securityContext`: UID non-root, seccomp, drop capabilities, không cho tăng quyền, root filesystem chỉ đọc.
- **RBAC** và service account tối thiểu; không tự gắn token nếu không dùng Kubernetes API.
- **NetworkPolicy** cho ingress/egress và phân đoạn workload; xác nhận CNI thực sự thực thi chính sách.
- Quy tắc xác minh image registry, digest, chữ ký/provenance và điều kiện bảo mật của workload.
- Quotas, requests/limits và cấu hình node phù hợp.

Chú ý: **Pod Security Admission không thay thế RBAC, NetworkPolicy, kiểm tra chữ ký hay kiểm soát node**. Việc thiết lập `restricted` chỉ đóng một nhóm rủi ro nhất định.

### 6.4. Lúc chạy: kiểm soát hành vi và khả năng phản ứng

Đội vận hành cần có đủ dữ liệu để liên kết một sự kiện với **namespace, Pod, container, image digest, node, service account, thời gian và thay đổi vừa triển khai**. Tín hiệu đáng quan tâm gồm khởi chạy shell lạ trong workload chỉ chạy API, ghi vào đường dẫn hệ thống, yêu cầu quyền nguy hiểm, kết nối outbound mới hoặc truy cập secret không thường thấy.

Cảnh báo nên đi cùng quy trình điều tra và phản ứng. Không nên chỉ bật quá nhiều rule rồi để cảnh báo tồn đọng; cần hiệu chỉnh theo hành vi hợp lệ của workload và có người chịu trách nhiệm xử lý.

### 6.5. Bảng tổng hợp: ở đâu, làm gì, kiểm chứng thế nào?

| Chặng | Rủi ro đại diện | Biện pháp | Minh chứng cần lưu |
|---|---|---|---|
| Thiết kế | Image quá lớn, ứng dụng cần root vô cớ | Image tối giản, quyền tối thiểu, threat model | Dockerfile, quyết định thiết kế |
| Build | Thư viện lỗi, secret trong layer, CI bị chiếm | SCA, image scan, secret scan, build bảo vệ | Kết quả scan, log CI, SBOM |
| Phân phối | Đổi tag, push trái phép | RBAC registry, digest, ký và xác minh | Digest, chữ ký, audit |
| Deploy | Pod privileged, token/volume không cần thiết | Pod security, policy, RBAC, NetworkPolicy | Manifest, policy decision, admission log |
| Runtime | RCE, khai thác kernel, lateral movement | Seccomp, hạn quyền, cập nhật host, giám sát | Event, metrics, log, trạng thái node |
| Sự cố | Mất bằng chứng, credential tiếp tục bị lạm dụng | Cô lập, bảo toàn chứng cứ, rotate secrets, rebuild | Timeline, IOC, bản khắc phục và hậu kiểm |

## 7. Ví dụ: giới hạn quyền cho một Pod Kubernetes

Ví dụ dưới đây minh họa nhiều lớp kiểm soát cơ bản cho một API chỉ nghe cổng 8080 và có thể cần thư mục tạm `/tmp`.

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: demo-api
  namespace: demo-secure
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 65532
    runAsGroup: 65532
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: api
      # Thay <digest> bằng sha256 thực tế của image đã được kiểm tra.
      image: registry.example.com/team/api@sha256:<digest>
      ports:
        - containerPort: 8080
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      resources:
        requests:
          cpu: "100m"
          memory: "128Mi"
        limits:
          cpu: "500m"
          memory: "256Mi"
      volumeMounts:
        - name: temporary
          mountPath: /tmp
  volumes:
    - name: temporary
      emptyDir:
        sizeLimit: 64Mi
```

**Ý nghĩa của từng nhóm trường:**

- `runAsNonRoot`, `runAsUser`, `runAsGroup`: tiến trình ứng dụng dùng UID/GID cụ thể không phải root; image và quyền file phải tương thích.
- `seccompProfile: RuntimeDefault`: dùng bộ lọc system call mặc định của runtime; ứng dụng cần được kiểm thử để xác định có syscall hợp lệ nào bị chặn.
- `allowPrivilegeEscalation: false`: hạn chế tiến trình giành quyền cao hơn thông qua các cơ chế thường gặp.
- `capabilities.drop: ["ALL"]`: loại bỏ các capability bổ sung mặc định và chỉ nên thêm lại một quyền cụ thể nếu thật sự cần.
- `readOnlyRootFilesystem: true`: giảm vùng ghi trên filesystem của image; ứng dụng chỉ có vùng ghi tạm minh họa tại `/tmp`.
- `automountServiceAccountToken: false`: không gắn token Kubernetes API tự động khi API không cần tương tác control plane.
- `requests`/`limits`: quản lý và giới hạn tài nguyên, góp phần giảm tác động lên node; không phải ranh giới bảo mật hoàn chỉnh.
- Image theo **digest**: cố định artifact triển khai; cần thêm kiểm tra provenance/chữ ký nếu mô hình tin cậy yêu cầu.

Đây là **mẫu minh họa**, không thể áp nguyên xi cho mọi ứng dụng. Phải tạo namespace, thay image/digest hợp lệ, kiểm tra hệ thống cấp cổng, ghi file, DNS, logging và kiểm thử chức năng. Một số app cần volume khác; nếu cấp thêm, hãy chỉ cấp đường dẫn và quyền thực sự cần.

Để thấy mạng là lớp phòng vệ riêng, một NetworkPolicy từ chối mặc định trong namespace có thể viết:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny
  namespace: demo-secure
spec:
  podSelector: {}
  policyTypes:
    - Ingress
    - Egress
```

Chính sách này chọn toàn bộ Pod trong namespace và khai báo cách ly ingress/egress. Sau đó cần **bổ sung rule cho các luồng hợp lệ**, kể cả DNS nếu workload cần tra cứu tên miền. NetworkPolicy chỉ có tác dụng thực tế khi giải pháp mạng/CNI của cluster hỗ trợ và thực thi nó. Chính sách mạng không thay thế xác thực ở cấp ứng dụng.

## 8. Bài thực hành tư duy và kiểm tra an toàn

### 8.1. Tình huống A: “Container đã quét CVE và có kết quả xanh”

Nhóm phát triển khẳng định có thể deploy vì scanner không phát hiện lỗ hổng mức nghiêm trọng cao. Tuy nhiên image vẫn chạy root, có thể truy cập secret của cơ sở dữ liệu, và Pod dùng service account đủ quyền đọc Secret ở mọi namespace.

**Cách phân tích:**

1. Kết quả quét có thể có ích cho lỗ hổng **đã biết** trong phạm vi scanner; nó không xác nhận cấu hình runtime hay lỗi logic đều an toàn.
2. Rủi ro tiếp theo đến từ **quyền trong Pod** và danh tính Kubernetes, dù image không có CVE được scanner báo.
3. Yêu cầu chạy non-root, rà soát capabilities, tắt token nếu không cần hoặc thu hẹp RBAC; giới hạn network và quyền đọc secret.
4. Sau khi chỉnh, xác minh hành vi ứng dụng và khả năng truy cập bị chặn đúng như thiết kế.

**Kết luận bài học:** “Không có CVE được báo” khác với “không còn đường tấn công đáng kể”.

### 8.2. Tình huống B: “Đã xóa mật khẩu khỏi Dockerfile”

Một Dockerfile ban đầu sao chép `.env` vào image. Ở lệnh `RUN` phía sau, tác giả xóa file đó trước khi push. Mật khẩu có thể vẫn tồn tại trong layer trước hoặc đã in vào log build.

**Xử lý đúng:** thu hồi và xoay vòng mật khẩu đã lộ; loại secret khỏi source/build context và build history; sửa `.dockerignore`, dùng secret tại build/runtime đúng cách; phát hành image mới và kiểm tra lại. Chỉ xóa file ở một layer sau chưa đủ.

### 8.3. Tình huống C: “Image tag giống hệt bản đã phê duyệt”

Một lần deploy dùng `registry.example.com/team/api:prod`. Sau khi phê duyệt, một tài khoản CI bị đánh cắp đã push nội dung mới tới cùng tag. Manifest không thay đổi nhưng Pod khởi chạy sau có thể dùng image khác.

**Giảm thiểu:** triển khai theo **digest của image được phê duyệt**; thiết lập quyền registry tối thiểu và bảo vệ tài khoản CI; ký/kiểm tra nguồn gốc artifact nếu có quy trình; ghi lại digest tại deploy và so sánh với artifact đã scan.

### 8.4. Tình huống D: “Pod bị RCE nhưng dịch vụ vẫn chạy”

Một API bị thực thi mã từ xa. Công cụ runtime phát hiện tiến trình shell lạ, có kết nối ra ngoài và cố đọc token.

Các bước phản ứng ưu tiên:

1. **Xác định phạm vi:** namespace, Pod, node, image digest, thời điểm, danh tính và dịch vụ liên quan.
2. **Ngăn lan rộng:** cô lập luồng mạng/workload theo quy trình, hạn quyền credential, tạm dừng rollout nếu cần; tránh làm mất bằng chứng trước khi thu thập phù hợp.
3. **Bảo toàn bằng chứng:** lưu log, event, metadata triển khai, network telemetry và dấu hiệu xâm nhập; lưu dữ liệu nhạy cảm trong khu vực truy cập hạn chế.
4. **Xử lý hậu quả:** xác định secret/token có khả năng lộ và xoay vòng; kiểm tra các Pod, node và tài nguyên bị ảnh hưởng.
5. **Khắc phục gốc rễ:** sửa lỗi RCE, build image tin cậy mới, kiểm tra lại policy và triển khai thay thế từ nguồn sạch.
6. **Hậu kiểm:** lập timeline, cập nhật phát hiện, test và guardrail để ngăn lặp lại.

**Không coi việc xóa Pod là toàn bộ quy trình xử lý sự cố:** dấu vết, credential bị đánh cắp và nguyên nhân trong source/pipeline có thể vẫn tồn tại.

## 9. Checklist khởi đầu cho một workload

Dùng bảng dưới đây khi review lần đầu. Mức ưu tiên thực tế tùy dữ liệu, phơi bày mạng, khả năng khai thác và tác động nếu bị xâm nhập.

| Câu hỏi review | Dấu hiệu đạt ở mức cơ bản |
|---|---|
| Image lấy từ đâu? | Có nguồn, owner, phiên bản/digest và quy trình cập nhật rõ ràng |
| Có biết những thành phần bên trong? | Có SBOM, quét định kỳ và cơ chế xử lý cảnh báo |
| Có lộ secrets ở build/image không? | Không có secret trong Dockerfile, layer, repo, log; có cơ chế cấp secret an toàn |
| Registry được bảo vệ thế nào? | Push/pull có phân quyền, audit; artifact triển khai được xác minh |
| Tiến trình dùng quyền gì? | Non-root khi khả thi, drop capabilities, không privileged không cần thiết |
| Ghi vào những đâu? | Rootfs read-only khi khả thi, writable volume có phạm vi rõ ràng |
| Pod có token/quyền Kubernetes gì? | Không tự mount token nếu không dùng; RBAC tối thiểu |
| Network cho phép những luồng nào? | Chỉ ingress/egress cần thiết; policy được CNI thực thi |
| Host và runtime có được duy trì? | Có cập nhật bảo mật, baseline và phân tách workload theo mức tin cậy |
| Có biết khi nào hành vi thay đổi? | Có log/telemetry, cảnh báo hiệu chỉnh và người trực xử lý |
| Có phương án khi xảy ra sự cố? | Có cách cô lập, giữ bằng chứng, rotate secret và rebuild từ nguồn sạch |

Một cách ưu tiên dễ nhớ là: **loại bỏ đường tấn công rõ ràng trước**, sau đó **giảm quyền để hạn chế hậu quả**, tiếp đến **bảo vệ tính toàn vẹn artifact** và **thiết lập khả năng phát hiện, phản ứng**. Đây là quá trình lặp lại theo vòng đời phát triển, không phải một bước kiểm tra duy nhất trước phát hành.

## 10. Những ngộ nhận thường gặp

| Ngộ nhận | Cách hiểu chính xác |
|---|---|
| “Ở trong container là cách ly hoàn toàn với host.” | Container Linux chia sẻ kernel host và có thể bị ảnh hưởng bởi quyền/mount/runtime. |
| “Image nhỏ thì chắc chắn an toàn.” | Image nhỏ thường giảm bề mặt tấn công nhưng vẫn có thể chứa lỗ hổng ứng dụng hoặc secret. |
| “Chạy non-root là đủ.” | Vẫn phải kiểm soát capabilities, socket, mount, network, token, kernel và ứng dụng. |
| “Có SBOM nghĩa là đã xử lý CVE.” | SBOM là danh mục thành phần; cần scanner, đánh giá, bản vá và theo dõi. |
| “Ký image nghĩa là không có malware.” | Chữ ký xác minh chủ thể/chuỗi tin cậy đã ký; không thay thế đánh giá nội dung. |
| “Tag có tên `prod` luôn là cùng một image.” | Tag có thể được trỏ lại; digest định danh nội dung. |
| “Dùng `restricted` đã bảo vệ toàn cluster.” | Còn cần RBAC, network, node, registry, runtime monitoring và ứng phó sự cố. |
| “Xóa Pod bị tấn công là hết sự cố.” | Có thể còn credential lộ, node ảnh hưởng, lỗ hổng trong code và dấu vết phải bảo toàn. |

## 11. Tự kiểm tra mức hiểu

**Câu 1.** Vì sao hai container khác nhau trên một Linux node vẫn có thể ảnh hưởng đến nhau?  
**Gợi ý trả lời:** Chúng chia sẻ kernel và có thể chia sẻ thêm mạng, volume, giới hạn tài nguyên hoặc quyền tùy cấu hình. Cô lập dựa vào nhiều cơ chế kernel/runtime chứ không tuyệt đối.

**Câu 2.** Một SBOM có thể trả lời câu hỏi nào? Câu hỏi nào nó không tự trả lời?  
**Gợi ý trả lời:** SBOM giúp liệt kê thành phần, phiên bản/phụ thuộc. Nó không tự chứng minh ứng dụng không có lỗ hổng, image được build từ nguồn đáng tin hay container đang chạy an toàn.

**Câu 3.** Vì sao nên tham chiếu image bằng digest khi triển khai?  
**Gợi ý trả lời:** Digest gắn tham chiếu với nội dung cụ thể, giảm nguy cơ tag được chuyển sang artifact khác giữa kiểm tra và deploy. Vẫn cần xác minh nguồn gốc và quyền registry.

**Câu 4.** Nếu ứng dụng không gọi Kubernetes API, việc nào nên làm với service account token?  
**Gợi ý trả lời:** Tránh tự động mount token, chẳng hạn `automountServiceAccountToken: false`, đồng thời kiểm tra RBAC để giảm nguy cơ credential bị lạm dụng.

**Câu 5.** Vì sao có quét image trong CI rồi vẫn cần runtime monitoring?  
**Gợi ý trả lời:** Quét chủ yếu xem xét thành phần/lỗ hổng và chính sách tại thời điểm kiểm tra; hành vi khi chạy, khai thác ứng dụng, quyền, kết nối mạng và bất thường thực tế cần được giám sát riêng.

## 12. Thuật ngữ cần nắm

- **OCI (Open Container Initiative):** Bộ đặc tả mở cho các định dạng image, runtime và phân phối artifact trong hệ sinh thái container.
- **Image digest:** Mã băm nội dung dùng để tham chiếu chính xác một artifact, thường có dạng `sha256:...`.
- **SBOM:** Danh mục các thành phần phần mềm; hỗ trợ truy vết phụ thuộc và xác định phạm vi ảnh hưởng khi có lỗ hổng.
- **CVE:** Mã định danh lỗ hổng đã được công bố; có CVE không đồng nghĩa mọi môi trường đều khai thác được, và không có CVE được báo không đồng nghĩa an toàn.
- **Least privilege:** Chỉ cấp quyền, tài nguyên và kết nối thực sự cần cho nhiệm vụ.
- **Supply-chain security:** Bảo vệ đầu vào, công cụ, quy trình, người và artifact từ nguồn đến triển khai.
- **Admission policy:** Chính sách đánh giá và có thể từ chối workload không thỏa điều kiện trước khi được chấp nhận vào cluster.
- **Runtime security:** Kiểm soát và quan sát container khi đang chạy, phát hiện và ứng phó hành vi có hại.
- **Defense in depth:** Nhiều lớp phòng vệ độc lập tương đối để khi một lớp bị vượt qua vẫn hạn chế hậu quả.

## 13. Tóm lược kết nối sang các bài tiếp theo

Một workload container an toàn cần trả lời liên tục bốn câu hỏi:

1. **Ta đang chạy thứ gì?** Image nào, nguồn nào, SBOM nào, có lỗ hổng gì?
2. **Nó đến từ đâu và có bị đổi không?** Ai build, ký, đẩy, phê duyệt; digest và provenance có được xác minh không?
3. **Nó được phép làm gì?** UID, capabilities, syscall, secrets, service account, network, volume và tài nguyên được giới hạn ra sao?
4. **Ta biết và làm gì khi nó bị xâm nhập?** Dữ liệu giám sát, cảnh báo, phạm vi ảnh hưởng, cô lập, bảo toàn bằng chứng, xoay vòng credential và khôi phục từ nguồn tin cậy thế nào?

Các bài học sâu hơn sẽ lần lượt làm rõ kỹ thuật thiết kế image, quét lỗ hổng và SBOM, bảo vệ registry, giới hạn đặc quyền Linux, bảo vệ secrets, chính sách Pod/Kubernetes, theo dõi runtime và ứng phó sự cố. Điểm xuất phát quan trọng nhất là hiểu **container là một tiến trình được cô lập có điều kiện trên hạ tầng dùng chung**, nên bảo mật phải đi cùng **toàn bộ vòng đời** thay vì chỉ xuất hiện ở bước quét image.

