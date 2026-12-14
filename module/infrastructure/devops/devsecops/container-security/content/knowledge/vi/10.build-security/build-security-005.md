# Cách ly công việc build khỏi host và các công việc khác

> **Module:** DEVSECOPS_CONTAINER_SECURITY  
> **Chương:** Bảo mật build  
> **Trọng tâm:** Thiết kế và kiểm chứng ranh giới bảo mật cho quá trình build container, từ máy chạy CI đến tiến trình biên dịch, dữ liệu, mạng, cache và đầu ra.

## 1. Vì sao build là một ranh giới bảo mật?

Một lệnh build image có thể thực thi mã tùy ý. Chẳng hạn, `RUN npm install` có thể chạy lifecycle script của package; `RUN make` có thể gọi shell script của mã nguồn; plugin của Maven, Gradle hay trình biên dịch cũng có thể thực hiện thao tác I/O. Pull request từ người đóng góp bên ngoài có thể thay đổi `Dockerfile`, script và dependency. Vì vậy, **mã được dùng để build phải được xem là đầu vào có thể không đáng tin**, ngay cả khi mục đích của pipeline chỉ là “biên dịch và kiểm tra”.

Ví dụ: một tổ chức chạy hai pipeline trên cùng một máy CI:

- Job A xây dựng image từ pull request chưa được duyệt.
- Job B tạo image bản phát hành và giữ token để đẩy image lên registry nội bộ.

Nếu Job A được truy cập Docker socket, thư mục làm việc, cache chứa dữ liệu nhạy cảm hoặc credential của Job B, việc phân tách tên job trong YAML CI không tạo ra ranh giới bảo mật thực sự. Job A có thể làm lộ bí mật, thao túng đầu ra của Job B hoặc chiếm tài nguyên khiến Job B không thể hoàn thành.

**Mục tiêu của cách ly build** gồm ba thuộc tính:

1. **Bí mật (confidentiality):** build không đọc được dữ liệu của host, các job khác và bí mật không được cấp.
2. **Toàn vẹn (integrity):** build không sửa được host, công cụ CI, cache/artefact của miền tin cậy khác hoặc kết quả phát hành.
3. **Sẵn sàng (availability):** một build lỗi, bị tấn công hoặc tiêu thụ tài nguyên quá mức không làm tê liệt runner và các build lân cận.

Cách ly build thuộc lớp bảo vệ của toàn bộ chuỗi cung ứng container: nguồn mã → build → image/SBOM → registry → workload chạy. Bài này tập trung vào **an toàn của môi trường thực thi build**. Việc quét lỗ hổng, ký image và giám sát runtime bổ trợ cho cách ly nhưng không thay thế được nó.

## 2. Mô hình tin cậy: cần cách ly cái gì khỏi cái gì?

### 2.1. Thuật ngữ

| Thành phần | Vai trò | Điều cần bảo vệ |
|---|---|---|
| **Host** | Máy vật lý hoặc VM chạy runner và builder | Kernel, filesystem, network, socket quản trị, tài khoản hệ thống |
| **CI runner** | Nhận job, checkout mã nguồn, gọi công cụ build | Token CI, workspace, cấu hình, quyền điều phối |
| **Builder** | Docker/BuildKit, Podman/Buildah hoặc công cụ tương đương | Tiến trình thực thi `RUN`, snapshot/layer, build cache |
| **Build context** | Tập file được cung cấp cho builder | Không để chứa khóa, token, `.env` hoặc tài liệu nội bộ ngoài nhu cầu |
| **Job khác** | Build đồng thời hoặc build trước/sau cùng runner | Workspace, kết quả kiểm thử, cache, credential |
| **Artifact/registry** | Nơi lưu và phân phối image đầu ra | Chỉ cho phép job phù hợp xuất bản hoặc sửa image |

Đừng nhầm ba cấp độ:

- **Cách ly job:** Job A không chạm vào tài nguyên/credential của Job B.
- **Cách ly builder:** Tiến trình `RUN` không tự động có quyền điều khiển host và daemon.
- **Cách ly hạ tầng:** Nếu container build bị xâm nhập hoặc khai thác lỗ hổng kernel, thiệt hại được giới hạn ở VM/nút chuyên biệt.

Container chia sẻ kernel với host; namespace và rootless giúp giảm quyền nhưng **không tạo cùng ranh giới như VM riêng**. Với mã chưa được tin cậy, VM tạm thời cho mỗi job hoặc nền tảng sandbox có cơ chế cách ly tương đương thường là lựa chọn mạnh hơn.

### 2.2. Sơ đồ luồng tin cậy

```mermaid
flowchart TD
    A["Pull request / mã nguồn chưa tin cậy"] --> B["CI scheduler"]
    B --> C["Runner ngắn hạn, riêng cho job"]
    subgraph S["Ranh giới sandbox của một job"]
      C --> D["Builder có đặc quyền tối thiểu"]
      D --> E["Tiến trình RUN trong sandbox"]
      D --> F["Workspace và cache theo phạm vi tin cậy"]
      E --> F
    end
    S --> G["Image / log / kết quả kiểm thử"]
    G --> H{"Có được phép phát hành?"}
    H -- "Không: PR" --> I["Chỉ báo cáo kết quả"]
    H -- "Có: nhánh tin cậy + kiểm duyệt" --> J["Job phát hành riêng, credential ngắn hạn"]
    J --> K["Registry"]
```

Điểm mấu chốt: **quyền xuất bản phải nằm ở một ranh giới tin cậy khác**, không phải được trao cho mọi job có thể build thành công.

### 2.3. Mô hình đe dọa tối thiểu

| Nguồn đe dọa | Đường tấn công | Tác động có thể xảy ra | Kiểm soát ưu tiên |
|---|---|---|---|
| Dockerfile/script từ PR lạ | Chạy lệnh độc hại trong `RUN` | Đọc dữ liệu host, tải mã độc, lấy token | Runner tạm thời; builder rootless; không cấp secret |
| Docker socket của host được mount vào job | Gọi API Docker tạo container gắn volume host | Có thể giành quyền điều khiển host Docker rootful | Không mount `/var/run/docker.sock` vào job không tin cậy |
| Build A và B chung workspace/cache | Đọc file tồn dư, đầu độc cache | Lộ thông tin, làm sai kết quả build khác | Workspace mới; cache theo miền tin cậy; dọn sau job |
| `--privileged` hoặc host namespace | Bỏ nhiều ranh giới container | Tăng bề mặt tấn công host/kernel | Từ chối mặc định; review ngoại lệ |
| Mạng egress tự do | Gửi mã nguồn/secret ra ngoài, liên hệ dịch vụ nội bộ | Rò rỉ dữ liệu hoặc di chuyển ngang | Chặn egress mặc định; chỉ mở endpoint cần dùng |
| Build “fork bomb” hoặc tải cực lớn | Bão hòa CPU, RAM, PID, đĩa | Các job và runner khác bị nghẽn | cgroups, quota, timeout, giới hạn song song |
| Runner tự quản lý tái sử dụng | Trạng thái độc hại còn qua nhiều job | Đánh cắp thông tin từ các job tiếp theo | Runner/VM dùng một lần, hủy và tạo mới |

## 3. Các lớp cách ly phải kết hợp

Một lớp bảo vệ riêng lẻ không đủ. Có thể thiết kế theo các trục sau:

### 3.1. Danh tính và đặc quyền

- Chạy runner/builder bằng **tài khoản dịch vụ riêng**, không dùng tài khoản quản trị host; tách danh tính giữa nhóm dự án hoặc cấp độ tin cậy.
- Ưu tiên **rootless** (user namespace ánh xạ UID/GID trong container về UID/GID không đặc quyền trên host). “root” bên trong user namespace không đồng nghĩa “root” của host.
- Không tự động cấp `sudo`, Docker group, socket daemon, `--privileged`, `CAP_SYS_ADMIN`, host PID/network/IPC hoặc mount hệ thống của host.
- Áp dụng seccomp, AppArmor/SELinux khi được hỗ trợ; vô hiệu hóa leo thang đặc quyền; bỏ capability không cần thiết.
- Phân biệt **rootless builder** với **chạy Docker CLI dưới user thường nhưng điều khiển Docker daemon rootful**: trường hợp sau vẫn có thể kiểm soát host thông qua daemon.

### 3.2. Namespace và hệ thống tệp

- PID, mount, user, IPC, network namespace hạn chế khả năng nhìn thấy và tác động vào tiến trình, mount, định danh và mạng bên ngoài.
- Chỉ mount thư mục nguồn cần thiết; mặc định read-only khi khả thi. Dùng volume tạm cho đầu ra, không đưa `/`, `/etc`, `/root`, `/var/run` hoặc home directory của host vào môi trường build.
- Mỗi job có workspace riêng, tạo mới và hủy sau khi xong; **không coi việc xóa thư mục sau job là đủ để chữa một runner đã bị chiếm quyền**.
- Loại bỏ file không cần khỏi build context bằng `.dockerignore`/`.containerignore`; giữ secret ở ngoài context. Loại bỏ khỏi context chỉ là giảm dữ liệu phơi lộ, không thay thế sandbox.

### 3.3. Mạng

- Phân biệt **mạng của tiến trình `RUN`** với **mạng của builder/runner** dùng để kéo base image, truy vấn dependency, registry và xuất cache.
- Cho phép egress theo nhu cầu, ví dụ chỉ tới mirror gói, registry hoặc proxy đã kiểm soát; chặn truy cập mạng nội bộ và metadata endpoint của cloud khi không cần.
- Ưu tiên hai pha: **fetch dependency có kiểm soát** trước, sau đó **build offline** từ nguồn đã khóa phiên bản và cache đáng tin cậy.
- Chính sách egress phải ở ranh giới hạ tầng (firewall/CNI/proxy) nếu muốn hạn chế cả daemon và runner; cờ `--network=none` ở lệnh build chỉ kiểm soát mạng của các lệnh `RUN` trong Docker/Podman.

### 3.4. Tài nguyên và vòng đời

- Áp dụng hạn mức CPU, RAM, PID, thời gian chạy, dung lượng workspace/ephemeral storage và số build đồng thời; theo dõi việc chạm quota.
- Tạo runner/VM/Pod mới cho mỗi job trong miền tin cậy thấp; kết thúc job thì xóa toàn bộ runtime và đĩa tạm.
- Tách pool runner cho PR, nhánh bảo vệ, job ký/phát hành và các tenant khác. Nếu dùng nút Kubernetes chung, vẫn phải đánh giá rủi ro chia sẻ kernel; namespace Kubernetes không tương đương VM riêng.

### 3.5. Cache, secret và quyền xuất bản

- Cache có thể chứa layer, dependency, mã nguồn hoặc dấu vết sinh ra khi build. Không chia sẻ cache **có quyền ghi** từ PR chưa tin cậy sang build phát hành.
- Dùng khóa/namespace cache theo dự án, nhánh tin cậy và quyền truy cập; kiểm soát quyền ghi, TTL và việc xác minh dependency. Với job đặc biệt nhạy cảm, bỏ cache hoặc dùng cache chỉ đọc đã được kiểm duyệt.
- Job PR không được giữ credential registry ghi, khóa ký, khóa cloud hoặc token CI có quyền cao.
- Trong build tin cậy cần secret, dùng cơ chế secret mount ngắn hạn, phạm vi nhỏ; không đưa secret qua `ARG`/`ENV` hoặc `COPY`. **Secret mount không bảo vệ bí mật khỏi lệnh `RUN` độc hại được cấp quyền đọc secret đó.**
- Tách job “build/test” và “publish/sign”; việc phát hành cần kiểm soát nhánh, duyệt thay đổi và cấp token vừa đủ, thời hạn ngắn.

## 4. Chọn ranh giới cách ly phù hợp

| Mô hình | Cách ly thực tế | Lợi ích | Giới hạn và trường hợp dùng |
|---|---|---|---|
| Job trên host chung, Docker daemon rootful chung | Yếu nếu job chạm được socket/daemon | Dễ triển khai | Chỉ cân nhắc với mã tin cậy và quyền rất hạn chế |
| Rootless Podman/Buildah hoặc rootless BuildKit với user riêng | Giảm quyền host; dựa vào kernel chung | Gọn, dễ tích hợp build | Cần user namespace/cấu hình OS; không bảo vệ khỏi mọi lỗi kernel |
| Container builder trong Pod Kubernetes, Pod Security Restricted | Giảm quyền Pod và giới hạn tài nguyên | Quản lý job quy mô lớn | Nút vẫn chia sẻ kernel; công cụ build phải tương thích cấu hình hạn quyền |
| VM/runner dùng một lần cho từng job | Ranh giới VM độc lập hơn với host | Thích hợp mã PR không tin cậy | Tốn thời gian/tài nguyên khởi tạo; vẫn cần khóa quyền truy cập và secret |
| Sandbox chuyên dụng (microVM hoặc runtime cách ly mạnh hơn) | Giảm phạm vi ảnh hưởng khi bị khai thác | Hợp môi trường nhiều tenant | Phải kiểm chứng cơ chế và giới hạn thực tế của sản phẩm |

**Quy tắc quyết định:** mã không tin cậy + cùng máy với secret/sản phẩm quan trọng → chọn runner/VM dùng một lần và **không cấp các credential đó** cho job. Rootless, seccomp, quota và network policy vẫn cần như các lớp bảo vệ bổ sung.

## 5. Thiết kế pipeline mẫu theo cấp độ tin cậy

Một phương án cho nhóm DevSecOps có PR cộng đồng và phát hành nội bộ:

1. **Nhận PR:** trigger trong miền “untrusted”; token chỉ đọc mã nguồn; không cung cấp secret; giới hạn thời gian và egress.
2. **Khởi tạo runner riêng:** VM tạm hoặc nút/Pod cô lập; workspace trống; nguồn hệ điều hành và builder đã cập nhật; không mount daemon socket của host.
3. **Fetch có kiểm soát:** kiểm chứng nguồn image/dependency; pin digest, lockfile; tải qua registry/mirror cho phép. Với build không cần internet, loại bỏ egress ở bước build.
4. **Build + test:** builder không đặc quyền; giới hạn filesystem, tiến trình, RAM/CPU, cache. Chỉ xuất log và báo cáo cho PR.
5. **Hủy runner:** xóa VM/Pod, workspace và thông tin xác thực ngắn hạn; giữ metadata cần cho audit.
6. **Phát hành riêng:** chỉ từ mã đã qua kiểm soát trên nhánh/tag được bảo vệ. Tạo lại hoặc kiểm chứng artifact trong môi trường tin cậy; tạo SBOM/chữ ký/attestation và đẩy registry bằng danh tính phát hành riêng.

Các câu hỏi bắt buộc trước khi cho một job chạy:

- Ai kiểm soát Dockerfile, script và dependency? Người ngoài có sửa được không?
- Job có được điều khiển daemon có thể gắn mount host không?
- Có dữ liệu/secret nào tồn tại trên runner trước, trong hoặc sau job?
- Job khác có thể đọc/ghi cùng cache, workspace, registry hay socket không?
- Khi chạy quá tài nguyên hoặc cố truy cập mạng, tầng nào thực thi giới hạn?
- Khi bị chiếm quyền, tổn thất lớn nhất bị giới hạn ở một job, một Pod, một VM hay cả nút CI?

## 6. Thực hành A — Build bằng Podman rootless và kiểm chứng cách ly

**Mục tiêu:** tạo image đơn giản trên Linux bằng tài khoản không phải root; chạy bước `RUN` không có kết nối mạng; xác nhận không thấy Docker socket mặc định và file chỉ tồn tại ngoài build context.

**Điều kiện:** máy lab Linux đã cài Podman và hỗ trợ rootless/user namespace; có kết nối mạng cho bước lấy base image; chạy bằng user thường. Không chạy lệnh lab bằng `sudo`. Ví dụ dùng Alpine 3.24 (nhánh còn được hỗ trợ tại thời điểm biên soạn) để dễ thực hành; trong hệ thống thực tế nên ghim image bằng digest đã xác minh, cập nhật base định kỳ.

### Bước 1. Kiểm tra quyền và chuẩn bị context

```bash
id -u
podman info --format '{{.Host.Security.Rootless}}'
podman unshare cat /proc/self/uid_map
```

Kỳ vọng: `id -u` khác `0`, thuộc tính rootless là `true`. Bảng ánh xạ UID giúp giải thích vì sao UID 0 trong container không mặc nhiên là UID 0 trên host. Nếu lệnh rootless lỗi, kiểm tra hỗ trợ user namespace, `/etc/subuid`, `/etc/subgid` và cấu hình Podman; không chuyển sang `sudo podman` chỉ để bỏ qua lỗi lab.

```bash
mkdir -p "$HOME/lab-build-isolation/context"
cd "$HOME/lab-build-isolation"
printf 'PRIVATE-HOST-DATA\n' > host-only.txt
printf 'Hello from an isolated build\n' > context/message.txt

cat > context/Containerfile <<'EOF'
FROM docker.io/library/alpine:3.24
WORKDIR /work
COPY message.txt ./message.txt
RUN test ! -S /var/run/docker.sock \
    && test ! -e /host-only.txt \
    && cat message.txt > /result.txt
CMD ["cat", "/result.txt"]
EOF
```

File `host-only.txt` nằm **ngoài** `context/`. Nó không được tự động gửi vào build context; đây là kiểm soát phạm vi dữ liệu, không phải bằng chứng một container có thể chống lại mọi cách khai thác host. Điều kiện `test ! -S /var/run/docker.sock` kiểm tra socket không được cấp vào môi trường `RUN` của bài lab.

### Bước 2. Pull base trước, rồi build offline

```bash
podman pull docker.io/library/alpine:3.24

podman build \
  --pull=never \
  --network=none \
  --no-cache \
  -f context/Containerfile \
  -t localhost/lab-build-isolation:v1 \
  context

podman run --rm --network=none localhost/lab-build-isolation:v1
```

Kỳ vọng: build thành công và container in `Hello from an isolated build`. Ở đây:

- `--pull=never` buộc build dùng base image đã có trong storage cục bộ; thiếu base thì **fail**, không âm thầm tải từ registry.
- `--network=none` giới hạn kết nối mạng của các chỉ thị `RUN`; bước `podman pull` phía trước vẫn cần mạng.
- `--no-cache` giúp bài lab thực sự chạy lại `RUN` để kiểm chứng; đây không phải cơ chế cách ly hoàn chỉnh.
- `context/` là giới hạn file đầu vào thông thường; muốn kiểm soát quyền host phải có rootless, quyền mount và sandbox thích hợp.

### Bước 3. Kiểm chứng âm tính: cố dùng mạng trong RUN

Tạo một Containerfile riêng trong **thư mục lab** để chủ động kiểm tra việc chặn egress:

```bash
cat > context/Containerfile.network-test <<'EOF'
FROM docker.io/library/alpine:3.24
RUN wget -T 3 -qO- https://example.com
EOF

if podman build \
     --pull=never --network=none --no-cache \
     -f context/Containerfile.network-test \
     -t localhost/lab-network-should-fail:v1 context; then
  echo "FAIL: kiem tra lai network namespace / cau hinh builder"
else
  echo "PASS: RUN khong truy cap duoc dich mang trong bai thu"
fi
```

Kỳ vọng: bước `RUN wget` thất bại do mạng/DNS không dùng được. **Đọc log để xác nhận đúng lý do**; lỗi khác như thiếu base image hoặc sai cú pháp không chứng minh cô lập mạng. Trong tình huống sản xuất, lệnh `--network=none` không chặn lưu lượng từ tiến trình runner hay daemon tới registry, cache remote và service khác; cần chính sách firewall/CNI bổ sung.

### Bước 4. Dọn môi trường lab

```bash
podman rmi localhost/lab-build-isolation:v1
rm -rf "$HOME/lab-build-isolation"
```

Chỉ chạy các lệnh dọn khi đang dùng đúng thư mục lab đã tạo. Không dùng `podman system prune` trên máy dùng chung vì có thể ảnh hưởng image/cache của công việc khác.

### Tiêu chí đạt của thực hành A

| Điều kiểm chứng | Bằng chứng đạt | Nếu không đạt |
|---|---|---|
| Build dùng tài khoản không đặc quyền | `id -u` khác 0, Podman báo rootless | Sửa môi trường rootless; không nâng quyền để “qua bài” |
| Không lộ Docker socket mặc định | Bước `RUN test ! -S ...` thành công | Kiểm tra volume mount, cấu hình builder, socket |
| Không dùng mạng khi `RUN` | Build cố `wget` thất bại vì không có mạng | Kiểm tra cờ `--network` và cơ chế mạng builder |
| Input giới hạn ở context | Chỉ `context/` được truyền cho builder | Thu hẹp context, thêm ignore file, audit dữ liệu |
| Không còn file lab sau khi dọn | Thư mục và image thử nghiệm được xóa | Dọn đúng tài nguyên được tạo trong lab |

## 7. Thực hành B — Một job Kubernetes bị giới hạn đặc quyền và egress

**Mục tiêu:** quan sát mức hạn quyền cơ bản của một Pod mô phỏng builder. Ví dụ dùng `busybox` để kiểm thử chính sách của môi trường, **chưa thực hiện build image thực**. Khi thay bằng BuildKit/Buildah rootless, phải kiểm thử tương thích user namespace, storage driver, volume tạm và seccomp cho builder cụ thể.

**Điều kiện:** có cluster lab, quyền tạo Namespace/Job/NetworkPolicy, có Pod Security Admission và CNI hỗ trợ NetworkPolicy. Mẫu dưới đây tạo namespace riêng `ci-build-sandbox`; không áp đặt chính sách lên namespace sản xuất.

Lưu thành `isolation-lab.yaml` trong môi trường thực hành:

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: ci-build-sandbox
  labels:
    pod-security.kubernetes.io/enforce: restricted
---
apiVersion: batch/v1
kind: Job
metadata:
  name: build-isolation-check
  namespace: ci-build-sandbox
spec:
  backoffLimit: 0
  activeDeadlineSeconds: 120
  ttlSecondsAfterFinished: 600
  template:
    spec:
      restartPolicy: Never
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        runAsGroup: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: sandbox
          image: docker.io/library/busybox:1.36
          command: ["/bin/sh", "-ec"]
          args:
            - |
              id
              test ! -S /var/run/docker.sock
              test ! -e /host-root
              echo "isolation checks passed"
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
          resources:
            requests:
              cpu: "100m"
              memory: "64Mi"
            limits:
              cpu: "1"
              memory: "128Mi"
---
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: deny-all
  namespace: ci-build-sandbox
spec:
  podSelector: {}
  policyTypes:
    - Ingress
    - Egress
```

Triển khai và kiểm chứng:

```bash
kubectl apply -f isolation-lab.yaml

kubectl wait -n ci-build-sandbox \
  --for=condition=complete job/build-isolation-check \
  --timeout=120s

kubectl logs -n ci-build-sandbox job/build-isolation-check

kubectl get pod -n ci-build-sandbox
kubectl get networkpolicy -n ci-build-sandbox
```

Kỳ vọng: log có `isolation checks passed`, Pod chạy dưới UID `10001`, không có Docker socket mount, policy mặc định không cho lưu lượng ingress/egress của Pod đã chọn. Pod Security `restricted` sẽ chặn nhiều cấu hình đặc quyền không phù hợp. Nếu kiểm chứng egress thực tế, hãy tạo một Pod thử riêng trong namespace, thực hiện truy cập TCP/DNS và kiểm tra kết quả; **việc NetworkPolicy tồn tại trong API chưa chứng minh CNI thực thi nó**.

Giải thích các thành phần:

- `automountServiceAccountToken: false` tránh tự động cung cấp token API Kubernetes cho tiến trình không cần gọi API.
- `runAsNonRoot`, `runAsUser`, `allowPrivilegeEscalation: false`, bỏ capability và `seccompProfile: RuntimeDefault` giúp giảm quyền của container.
- `readOnlyRootFilesystem` ngăn ghi vào root filesystem của container; builder thực tế cần volume tạm có giới hạn cho workspace và cache.
- Hạn CPU/RAM giới hạn một phần tác động DoS; còn cần quota cho ephemeral storage/PID và thời gian build ở tầng runtime/nút.
- `NetworkPolicy` dạng default-deny chặn cả DNS egress; khi cần tải dependency, thêm ngoại lệ hẹp cho DNS và proxy/registry được phê duyệt. NetworkPolicy chuẩn Kubernetes không phải firewall đầy đủ cho lưu lượng của chính node hoặc host network.
- Namespace/Pod không làm biến mất rủi ro chia sẻ kernel giữa các workload trên cùng node. Với PR độc hại có nguy cơ cao, dùng VM/nút chuyên biệt hoặc sandbox mạnh hơn.

Dọn lab sau khi đã lưu log cần thiết:

```bash
kubectl delete namespace ci-build-sandbox
```

Lệnh xóa **toàn bộ namespace lab**; chỉ dùng khi namespace này do bạn tạo riêng cho bài thực hành.

## 8. Ví dụ CI — Tách build pull request khỏi phát hành

Ví dụ sau chạy **kiểm tra build** khi có pull request trên runner GitHub-hosted loại VM tiêu chuẩn. Đoạn này không đẩy image, không truyền secret và chỉ cho workflow quyền đọc repository:

```yaml
name: isolated-pr-build

on:
  pull_request:

permissions:
  contents: read

jobs:
  build:
    runs-on: ubuntu-24.04
    timeout-minutes: 20
    steps:
      - uses: actions/checkout@v4
        with:
          persist-credentials: false

      - uses: docker/setup-buildx-action@v3

      - name: Build without publishing
        run: |
          docker buildx build \
            --network=none \
            --no-cache \
            --progress=plain \
            --file Dockerfile \
            --tag local/pr-build:check \
            .
```

**Điều kiện để ví dụ chạy thành công:** Dockerfile không cần tải gói qua mạng bên trong `RUN`, hoặc dependency đã được chuẩn bị theo phương thức được kiểm soát. `--network=none` không ngăn bước pull base image hay traffic của builder/runner. Nếu Dockerfile cần `npm install`, `apt-get` hoặc truy vấn package registry trong `RUN`, hãy thiết kế pha fetch riêng và kiểm chứng đầu vào trước khi build offline.

Một số lưu ý khi chuyển sang môi trường thực:

- Runner GitHub-hosted VM tiêu chuẩn được cấp cho từng job; **không suy rộng** đặc điểm này cho runner tự quản lý hay mọi nhãn runner. Không dùng runner tự quản lý tái sử dụng cho PR không đáng tin nếu chưa triển khai cách ly mạnh và hủy môi trường sau job.
- Workflow ví dụ dùng tag phiên bản của Action cho dễ đọc. Hệ thống sản xuất nên ghim action theo **full commit SHA đã kiểm duyệt** và cập nhật có kế hoạch.
- Tránh kết hợp trigger `pull_request_target` với checkout/execute mã của PR chưa tin cậy khi workflow có token hoặc secret quyền cao.
- Bản thân `docker/setup-buildx-action` không bảo đảm runner “rootless”; Docker CLI có thể điều khiển daemon có đặc quyền bên trong VM runner. **Ranh giới chính ở đây là VM/job tạm thời cùng chính sách credential**, ngoài giới hạn mạng của `RUN`.
- Tách job publish: chỉ chạy từ nhánh/tag được bảo vệ, dùng token registry ngắn hạn được cấp theo quyền tối thiểu, không lấy artifact thiếu xác minh từ job PR rồi phát hành trực tiếp.

## 9. Các cấu hình dễ hiểu nhầm

### “Container build đã cách ly khỏi host vì có container”

Không đúng nếu container được mount Docker socket của daemon rootful hoặc chạy `--privileged`. Điều khiển Docker daemon rootful thường cho phép thao tác hệ thống tệp host thông qua tính năng bind mount. Kể cả một builder chạy **bên trong container** (ví dụ driver `docker-container` của Buildx), vẫn phải xét quyền của daemon đã tạo builder đó.

### “Chạy rootless nghĩa là an toàn tuyệt đối”

Rootless giảm quyền của daemon/container đối với host nhờ user namespace, nhưng các tiến trình vẫn dựa trên kernel và tài nguyên chia sẻ. Cần cập nhật kernel/runtime, seccomp/LSM, quota, cô lập secret và quyết định xem job có cần VM riêng hay không. Một số cấu hình BuildKit rootless có đặc điểm mạng và storage riêng; không tự giả định rootless đồng nghĩa chặn egress.

### “Đặt --network=none là không còn đường ra mạng”

Đối với `docker buildx build` và `podman build`, tùy chọn này áp dụng cho `RUN`. Việc pull image, truy cập registry, cache và các thao tác do runner/daemon thực hiện cần kiểm soát riêng. Thêm nữa, nếu có ngoại lệ `network.host` hoặc chế độ privileged thì chính sách đang bị nới rộng, cần review.

### “Các job được tách bằng namespace Kubernetes nên không thể ảnh hưởng nhau”

Namespace Kubernetes phân vùng đối tượng và quyền API; các Pod vẫn có thể dùng cùng node/kernel, tài nguyên, CNI và đôi khi storage. Cần ràng buộc Pod Security, RBAC, NetworkPolicy, admission policy, node isolation và tài nguyên.

### “Dùng cache chung luôn an toàn vì chỉ lưu dependency”

Cache có thể chứa metadata/layer build và có thể bị ảnh hưởng bởi đầu vào của job trước. Job không tin cậy có quyền ghi cache được build release tiêu thụ có thể tạo vấn đề về toàn vẹn. Thiết kế quyền cache dựa trên **miền tin cậy và khả năng ghi**, không chỉ dựa trên tối ưu tốc độ.

### “Không truyền secret qua ENV là đủ”

Secret vẫn có thể rò rỉ nếu gắn mount vào một bước `RUN` chưa tin cậy, nếu token nằm trong filesystem runner, command log hoặc hệ thống cache. Ưu tiên không đưa secret vào build PR; với build tin cậy, cấp theo bước, giới hạn quyền và TTL, giữ secret ngoài image/layer.

## 10. Bộ tiêu chí kiểm chứng trước khi đưa vào CI sản xuất

| Tiêu chí | Phương pháp kiểm tra | Kết quả đạt |
|---|---|---|
| Phân vùng quyền theo nguồn mã | Kiểm tra workflow event, branch protection, runner labels | PR lạ không thể lấy token publish hoặc chạy trên runner nhạy cảm |
| Không tiếp xúc daemon rootful của host | Rà volume mount, socket, Docker group, quyền runner | Không có đường điều khiển daemon host trong job không tin cậy |
| Quyền tối thiểu | Kiểm tra effective UID/GID, capabilities, seccomp, Pod Security | Rootless/non-root theo thiết kế; không privileged, không leo thang |
| Workspace riêng cho từng job | Chạy hai job với file “canary” riêng, quan sát job sau | Job B không đọc/ghi được canary của A |
| Cache cách ly theo trust domain | Kiểm tra cấu hình cache exporter/importer và quyền ghi | PR không sửa cache mà release tin cậy tiêu thụ |
| Egress theo nhu cầu | Thử kết nối đến đích được phép và bị cấm, xem firewall/CNI logs | Đích cấm không truy cập được; đích cho phép hoạt động |
| Giới hạn tài nguyên | Kiểm tra quota, timeout và kết quả khi workload quá giới hạn | Job bị giới hạn/dừng, dịch vụ CI khác còn hoạt động |
| Secret và credential | Kiểm tra mount, env, log, permission token, TTL | Job PR không có secret; job publish chỉ có token phù hợp |
| Xóa trạng thái sau job | Kiểm tra hủy VM/Pod, volume tạm, session token | Không còn runner hoặc storage có thể tái sử dụng trái phép |
| Truy vết | Lưu job ID, source revision, builder version, kết quả kiểm tra | Có bằng chứng tái hiện và điều tra khi gặp sự cố |

**Bài kiểm tra canary đơn giản:** chạy Job A ghi chuỗi ngẫu nhiên vào workspace riêng; chạy Job B dưới danh tính khác, không cấp mount chung và kiểm tra không thể nhìn thấy chuỗi đó. Sau đó lặp lại với cache theo cấu hình thực. Nếu có thể đọc được dữ liệu không được chia sẻ có chủ đích, chưa đạt tiêu chí cách ly. Không dùng secret thật để làm canary.

### Phân tích tình huống

**Tình huống:** một nhóm dùng self-hosted runner chung. PR của đối tác có thể chỉnh `Dockerfile`. Workflow chạy `docker build` và container job có mount `/var/run/docker.sock`; sau PR, cùng runner chạy job phát hành có token push registry. Nhóm định bổ sung `--network=none` và xem như đã an toàn.

**Đánh giá:** vẫn tồn tại rủi ro quan trọng: socket daemon rootful có thể trao quyền mạnh trên host; runner tái sử dụng giữ trạng thái giữa hai cấp độ tin cậy; secret publish có thể bị đe dọa. `--network=none` chỉ áp dụng cho `RUN` và không khôi phục sự tin cậy cho host đã bị xâm nhập.

**Thiết kế sửa:** chuyển PR sang VM/runner dùng một lần, không có credential phát hành và không mount socket host nhạy cảm; builder có quyền tối thiểu và egress hạn chế; cache PR không có quyền ghi vào cache release; phát hành trên pool riêng sau kiểm duyệt với token ngắn hạn. Bổ sung kiểm tra canary, cấu hình policy và audit log trước khi bật lại pipeline.

### Câu hỏi tự kiểm tra

1. Vì sao `RUN make test` có thể được xem là thực thi mã không đáng tin?
2. Nếu một job chạy với UID khác root nhưng có quyền dùng `/var/run/docker.sock` của daemon rootful, nó đã thực sự hạn quyền host chưa?
3. Vì sao cần cách ly cache theo quyền ghi giữa PR và job release?
4. `--network=none` khi build chặn những luồng mạng nào và không chặn những luồng nào?
5. Nếu CI có nhiều tenant chia sẻ kernel, lúc nào nên cân nhắc VM hoặc sandbox mạnh hơn?

**Gợi ý đáp án:** (1) script/test/dependency có thể chạy lệnh tùy ý; (2) chưa, daemon vẫn có quyền mạnh; (3) tránh đầu độc dữ liệu build; (4) giới hạn mạng trong `RUN`, không thay thế egress policy cho runner/daemon; (5) khi build không đáng tin, có dữ liệu nhạy cảm hoặc cần ranh giới cách ly tenant mạnh hơn namespace container.

## 11. Tài liệu kỹ thuật tham khảo

- [Docker Engine Security — Docker daemon attack surface](https://docs.docker.com/engine/security/): rủi ro khi trao quyền điều khiển daemon và bind mount host.
- [Docker Rootless mode](https://docs.docker.com/engine/security/rootless/): daemon/container không chạy bằng root và yêu cầu user namespace.
- [Docker Buildx build reference](https://docs.docker.com/reference/cli/docker/buildx/build/): ý nghĩa `--network`, `--cache-*` và các tùy chọn build.
- [Podman build reference](https://docs.podman.io/en/latest/markdown/podman-build.1.html): `--network=none`, `--pull=never` và các chế độ build.
- [BuildKit rootless documentation](https://github.com/moby/buildkit/blob/master/docs/rootless.md): cấu hình và giới hạn của rootless BuildKit.
- [Kubernetes Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/): yêu cầu của mức `Restricted`.
- [Kubernetes NetworkPolicy](https://kubernetes.io/docs/concepts/services-networking/network-policies/): default-deny, điều kiện CNI và giới hạn thực thi.
- [GitHub Actions — Secure use reference](https://docs.github.com/en/actions/reference/security/secure-use): rủi ro runner tự quản lý và cách giảm quyền workflow.
- [GitHub Actions — Choosing the runner for a job](https://docs.github.com/en/actions/how-tos/write-workflows/choose-where-workflows-run/choose-the-runner-for-a-job): đặc điểm runner GitHub-hosted theo từng nhãn.

**Ghi nhớ:** Ranh giới an toàn của một hệ thống build được quyết định bởi **quyền mà mã build có thể đạt được, dữ liệu mà nó có thể chạm tới và tác động có thể tồn tại sau job**. Kiểm chứng ba điều đó bằng thử nghiệm thực tế quan trọng hơn việc chỉ nhìn thấy từ “container” trong cấu hình CI.
