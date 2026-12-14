# Phân biệt image, container, registry, runtime và orchestrator

Khi triển khai một ứng dụng bằng container, chúng ta thường nghe các câu như “build Docker”, “đẩy container lên registry”, “Kubernetes chạy image” hay “containerd điều phối Pod”. Những cách nói tắt này dễ khiến người mới học nhầm lẫn giữa **gói phần mềm**, **tiến trình đang chạy**, **nơi phân phối gói**, **thành phần thực thi** và **hệ thống điều phối**. Trong DevSecOps, nhầm lẫn về ranh giới trách nhiệm có thể làm bỏ sót điểm kiểm soát bảo mật.

Bài học này xây dựng mô hình tư duy cho **DEVSECOPS_CONTAINER_SECURITY**: bảo vệ workload từ khi tạo image, phân phối qua registry, khởi chạy bằng container runtime đến vận hành bằng orchestrator. Đây là nền tảng để học tiếp về quét lỗ hổng, SBOM, chữ ký image, quyền Linux, chính sách Pod/Kubernetes, secrets, quan sát runtime và ứng phó sự cố.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích chính xác **image, container, registry, runtime, orchestrator** và quan hệ giữa chúng.
2. Phân biệt **image bất biến theo nội dung** với **trạng thái có thể ghi của container**, cũng như **tag** với **digest**.
3. Mô tả đường đi từ mã nguồn → image → registry → node → tiến trình trong container.
4. Xác định nơi Docker Engine, containerd, CRI-O, runc, kubelet, Pod và Kubernetes tham gia vào quá trình vận hành.
5. Gắn từng lớp với các kiểm soát bảo mật phù hợp và chọn bước kiểm tra khi gặp lỗi triển khai.

## 2. Bức tranh tổng quan: năm khái niệm, năm vai trò

Hãy hình dung dịch vụ web cần chạy ba bản sao:

- **Image** là gói đã đóng sẵn ứng dụng cùng các tệp, thư viện và cấu hình khởi động cần thiết.
- **Registry** là kho lưu trữ và phân phối image cho máy phát triển, hệ thống CI/CD và các node.
- **Runtime** là phần mềm trên máy chạy workload, lấy/chuẩn bị image và tạo môi trường thực thi tiến trình theo cấu hình được yêu cầu.
- **Container** là một phiên chạy cụ thể của image: có tiến trình, tài nguyên, không gian cô lập và trạng thái riêng.
- **Orchestrator** là hệ thống duy trì trạng thái mong muốn ở quy mô nhiều workload/node: chọn node, yêu cầu tạo container, phát hiện lỗi và thay thế bản sao.

| Khái niệm | Bản chất | Ví dụ điển hình | Câu hỏi nó trả lời | Điểm kiểm soát bảo mật chính |
|---|---|---|---|---|
| **Image** | Tập nội dung và metadata dùng làm mẫu khởi chạy | OCI image xây từ Dockerfile | “Ứng dụng sẽ chạy từ những gì?” | Base image, thư viện, cấu hình mặc định, quét CVE, SBOM, provenance |
| **Container** | Một hoặc nhiều tiến trình được cô lập và cấp tài nguyên trên host | Container web đang lắng nghe cổng 8080 | “Phiên thực thi nào đang tồn tại?” | User, capabilities, filesystem, mạng, secrets, hành vi tiến trình |
| **Registry** | Dịch vụ lưu trữ/phân phối image và artifact liên quan | GHCR, Harbor, Amazon ECR | “Image được lấy từ đâu, ai được đẩy/lấy?” | Xác thực, phân quyền, TLS, chống sửa tag, chữ ký, nhật ký truy cập |
| **Runtime** | Phần mềm trên node quản lý vòng đời và thực thi container | containerd, CRI-O; runc/crun ở lớp thấp | “Hệ điều hành tạo/chạy container bằng cách nào?” | Cô lập Linux, cấu hình bảo mật, bản vá runtime/host, quan sát tiến trình |
| **Orchestrator** | Hệ thống khai báo và duy trì trạng thái mong muốn | Kubernetes | “Chạy bao nhiêu bản sao, ở node nào, phục hồi ra sao?” | RBAC, admission, Pod Security, NetworkPolicy, quota, service account |

**Một image có thể sinh ra nhiều container.** Các container dùng chung nội dung image ban đầu nhưng có định danh, tiến trình, tài nguyên và phần ghi phát sinh riêng. Registry không phải container đang chạy; orchestrator không trực tiếp thay kernel tạo cơ chế cô lập.

## 3. Image: gói nội dung dùng để tạo container

### 3.1. Bên trong image có gì?

Một OCI container image thường gồm:

- **Layers:** các lớp nội dung filesystem, chẳng hạn hệ thống nền, thư viện và tệp ứng dụng. Nhiều image có thể dùng chung layer.
- **Image configuration:** cấu hình mặc định như lệnh khởi động, biến môi trường, working directory, user, cổng mô tả và một số metadata.
- **Manifest:** mô tả những blob/layer và config cấu thành image; trường hợp hỗ trợ nhiều kiến trúc có thể dùng image index trỏ tới các manifest theo nền tảng.

Nội dung được định danh bằng **digest** (ví dụ SHA-256). Khi nội dung thay đổi, digest tương ứng thay đổi. Vì vậy, nói “image bất biến” là nói đến **nội dung được tham chiếu bằng digest**, không có nghĩa tên gắn tag luôn cố định.

Ví dụ một tham chiếu image:

~~~text
ghcr.io/example-org/catalog-api:1.0.0
|----- registry -----| | repo | |tag|

ghcr.io/example-org/catalog-api@sha256:<digest-64-ky-tu-hex>
|----- registry -----| | repo | |---- digest ----|
~~~

**Tag** như **1.0.0** hay **latest** là nhãn tiện đọc và có thể được trỏ lại sang image khác nếu registry cho phép; **digest** nhận diện nội dung manifest cụ thể. Pin theo digest giúp lần triển khai sau không vô tình kéo một nội dung mới dưới tag cũ. Tuy nhiên, digest **không tự chứng minh** ai đã build image hay image có an toàn: còn cần kiểm tra chữ ký, nguồn gốc build và nội dung.

### 3.2. Image không phải container

Image có thể được build, scan, ký, lưu và sao chép khi chưa có tiến trình nào chạy. Image có thể chứa cấu hình mặc định nhưng **chưa sử dụng CPU/RAM để chạy ứng dụng**. Khi runtime tạo container từ image, nó chuẩn bị filesystem, môi trường và khởi động tiến trình. Một phần ghi dành riêng cho container có thể được ghép lên filesystem chỉ đọc từ image; các thay đổi trong phần ghi đó không tự sửa image gốc.

Hệ quả bảo mật:

- Lỗ hổng trong package của image có thể tồn tại **trước khi** có container chạy; nên quét image trong CI và khi image nằm trong registry.
- Secret ghi vào Dockerfile, layer, biến môi trường build hoặc lịch sử build có nguy cơ tồn tại trong artifact. **Không nhúng token, mật khẩu, private key vào image**; dùng cơ chế cấp secret an toàn ở build/runtime.
- User mặc định và lệnh khởi động trong image ảnh hưởng đến tư thế bảo mật của container, nhưng chính sách lúc chạy vẫn có thể áp đặt thêm hạn chế.
- Image đã được kiểm tra hôm nay chưa chắc còn đáp ứng chính sách vào tháng sau; cần theo dõi CVE mới và có quy trình rebuild/redeploy.

## 4. Registry: kho phân phối image, không phải nơi chạy ứng dụng

Registry triển khai giao thức phân phối artifact, cho phép client **push** và **pull** manifest/layer. Một registry có thể chứa nhiều repository; mỗi repository có nhiều tag/digest. Ví dụ **ghcr.io/example-org/catalog-api** là repository, còn **:1.0.0** là tag.

Đường đi phổ biến:

1. CI build image, chạy kiểm tra và xác định artifact đạt yêu cầu.
2. Client xác thực với registry và push các blob/manifest cần thiết.
3. Node hoặc máy phát triển xác thực (nếu cần), yêu cầu manifest theo tag/digest và tải các blob còn thiếu.
4. Runtime sử dụng nội dung đã tải để chuẩn bị filesystem và khởi chạy container.

Registry có thể tích hợp quét lỗ hổng, lưu artifact SBOM, chữ ký hoặc chính sách giữ image, nhưng **khả năng cụ thể phụ thuộc sản phẩm và cách cấu hình**. Không mặc định rằng image nằm trong registry đã được quét, có chữ ký hay được phê duyệt.

Các lớp bảo vệ quan trọng cho registry:

| Rủi ro | Kiểm soát phù hợp |
|---|---|
| Token push bị lộ, kẻ tấn công ghi đè tag | Token phạm vi tối thiểu, vòng đời ngắn, phân quyền đọc/ghi tách biệt, MFA cho tài khoản người dùng, bảo vệ/immutable tag |
| Kéo image giả mạo hoặc sai phiên bản | Registry được phép dùng, pin digest, xác minh chữ ký/provenance, kiểm tra tại admission |
| Truyền thông không an toàn | HTTPS/TLS, kiểm soát chứng chỉ và cấu hình trust |
| Image có package lỗi thời hoặc độc hại | Quét định kỳ, quy tắc chặn phát hành, SBOM, quản lý ngoại lệ và cập nhật image |
| Thiếu khả năng điều tra sự cố | Audit push/pull, nhật ký thay đổi quyền, lưu dấu vết digest và danh tính pipeline phát hành |

**Nhớ:** Registry phân phối *artifact*. Nó không tự chạy tiến trình ứng dụng, quyết định số bản sao hay thay thế container gặp lỗi.

## 5. Container: phiên thực thi cụ thể của image

Trên Linux, container thường là tập tiến trình chạy trên **kernel của host**, tận dụng nhiều cơ chế:

- **Namespaces:** giới hạn góc nhìn về tiến trình, mount, mạng, hostname, IPC, user… tùy cấu hình.
- **cgroups:** theo dõi hoặc giới hạn tài nguyên như CPU, bộ nhớ, số tiến trình.
- **Capabilities:** chia quyền root Linux thành các quyền nhỏ hơn; có thể bỏ những quyền không cần.
- **seccomp, AppArmor, SELinux:** giảm phạm vi system call và hành vi mà tiến trình được phép thực hiện, tùy khả năng nền tảng.
- **Filesystem/mount và networking:** cung cấp các lớp filesystem, volume, giao diện mạng/port cho phiên chạy.

Đây là **cô lập ở cấp hệ điều hành**, không tương đương máy ảo có kernel độc lập. Container chạy với root, privileged mode, host namespaces hoặc mount nhạy cảm có thể làm tăng đáng kể ảnh hưởng khi bị khai thác. Cơ chế cô lập chỉ hiệu quả trong phạm vi cấu hình thực tế và bản vá của host.

Một container thường có:

- **Container ID** và trạng thái vòng đời: created, running, stopped/exited...
- **Image tham chiếu** và cấu hình lúc chạy: user, args, env, mounts, limits, network.
- **Tiến trình chính** và các tiến trình con; khi tiến trình chính kết thúc, container thường kết thúc.
- **Phần filesystem có thể ghi** của phiên chạy; dữ liệu cần bền vững nên dùng lưu trữ phù hợp (ví dụ volume), không dựa vào writable layer của container bị thay thế.

Trong Kubernetes, **Pod** là đơn vị triển khai/lập lịch nhỏ nhất: Pod có thể chứa **một hoặc nhiều container** chia sẻ một số tài nguyên như network namespace và volume theo cấu hình. Vì vậy, “Pod” và “container” không đồng nghĩa.

## 6. Runtime: thành phần biến cấu hình thành tiến trình container

“Container runtime” đôi khi được dùng cho nhiều lớp phần mềm. Nên phân biệt:

| Lớp | Ví dụ | Vai trò |
|---|---|---|
| Runtime/quản lý container cấp cao | **containerd**, **CRI-O** | Quản lý image, snapshot, vòng đời container và tương tác với node; cung cấp giao diện phù hợp để kubelet yêu cầu thao tác |
| Runtime OCI cấp thấp | **runc**, **crun** | Từ mô tả OCI runtime, thiết lập cơ chế cô lập và thực thi tiến trình container trên Linux |
| Giao diện Kubernetes sử dụng | **CRI (Container Runtime Interface)** | API để **kubelet** giao tiếp với runtime tương thích |
| Công cụ phát triển/quản lý | **Docker CLI/Engine** | Build, quản lý image/container trên host; Docker Engine thường dùng containerd và runtime OCI bên dưới |

Điểm cần hiểu:

1. **Docker CLI không phải runtime cấp thấp.** Lệnh Docker gửi yêu cầu cho Docker Engine; engine và các thành phần bên dưới xử lý thao tác.
2. **containerd không phải Kubernetes.** Nó vận hành container trên node; Kubernetes quyết định workload cần được duy trì theo khai báo.
3. **runc không phải registry.** Nó không đóng vai trò kho phân phối image.
4. **CRI không phải OCI.** CRI là giao diện kubelet–runtime; chuẩn OCI mô tả các định dạng image/runtime và cách container được thực thi.
5. **Runtime container khác với công cụ phát hiện mối đe dọa lúc chạy.** Ví dụ, một hệ thống quan sát syscall/hành vi container có thể phát hiện bất thường; việc quan sát này bổ sung cho runtime chứ không thay runtime.

Trong một cluster Kubernetes, một luồng đơn giản là **kubelet → CRI → containerd/CRI-O → runc/crun → tiến trình container**. Luồng thực tế còn có thành phần mạng, volume, sandbox Pod và nhiều bước chuẩn bị khác.

## 7. Orchestrator: duy trì trạng thái mong muốn

Orchestrator như **Kubernetes** giải quyết bài toán vận hành **nhiều** container trên **nhiều** máy. Người vận hành khai báo, ví dụ: “dịch vụ web có hai bản sao, mỗi bản sao chạy image X, có giới hạn CPU/RAM và chính sách bảo mật Y”. Kubernetes liên tục so sánh thực tế với trạng thái mong muốn và cố gắng đưa hệ thống về trạng thái đó.

Các thành phần Kubernetes cần nhận diện:

- **API server:** nhận và kiểm soát yêu cầu tạo/cập nhật tài nguyên.
- **Scheduler:** chọn node phù hợp cho Pod chưa được gán node.
- **Controllers:** duy trì trạng thái mong muốn, ví dụ Deployment yêu cầu số replica nhất định.
- **Kubelet trên node:** theo dõi Pod đã được gán, gọi runtime qua CRI và báo trạng thái.
- **Container runtime trên node:** thực hiện các tác vụ tạo/chạy/dừng container, quản lý image/sandbox theo yêu cầu.

Orchestrator cung cấp các cơ chế như rolling update, tự thay thế Pod không còn đáp ứng trạng thái mong muốn, cấu hình mạng, khai báo volume và quản lý nhiều workload. Nó **không có nghĩa** mọi container được khởi chạy đều bảo mật. Muốn áp chính sách cần cấu hình RBAC, admission, Pod Security, NetworkPolicy, service account, quản lý secret và quyền node phù hợp.

## 8. Một hành trình end-to-end: từ build đến chạy

~~~mermaid
flowchart LR
    A["Mã nguồn + Dockerfile"] --> B["CI / Build image"]
    B --> C["OCI image<br/>layers + config + manifest"]
    C --> D["Registry<br/>repository + tag/digest"]
    E["Deployment / Pod spec"] --> F["Kubernetes control plane"]
    F --> G["Node: kubelet"]
    G -->|"CRI: pull / create / start"| H["containerd hoặc CRI-O"]
    D -->|"Phân phối image"| H
    H --> I["runc hoặc crun"]
    I --> J["Container đang chạy<br/>process + isolation + resources"]
~~~

Trình tự đúng để đọc sơ đồ:

1. **Build:** công cụ build tạo OCI image từ source, Dockerfile và các dependency. Kết quả là artifact có thể lưu trữ.
2. **Kiểm tra/phát hành:** pipeline kiểm tra lỗ hổng, secret, SBOM, provenance/chữ ký theo chính sách rồi đẩy image vào registry.
3. **Khai báo:** người vận hành tạo Deployment/Pod spec tham chiếu tới image, số bản sao, tài nguyên và security context.
4. **Điều phối:** Kubernetes nhận spec, admission đánh giá theo chính sách được cấu hình; scheduler chọn node và kubelet theo dõi Pod được gán.
5. **Kéo và thực thi:** kubelet gọi runtime qua CRI; runtime tải/chuẩn bị image từ registry, tạo sandbox và khởi động container qua các thành phần bên dưới.
6. **Vận hành:** kubelet và controllers theo dõi trạng thái; hệ thống quan sát runtime có thể phát hiện hành vi bất thường trong khi workload đang chạy.

**Chỗ đặt kiểm soát không thể hoán đổi:** Quét lỗ hổng ở CI/registry không thể thay thế giới hạn Linux lúc chạy; chạy dưới non-root không thể chứng minh image đến từ pipeline tin cậy; RBAC Kubernetes không thay việc bảo vệ token push registry.

## 9. Thực hành A: một image tạo ra một container bằng Docker

Ví dụ sau dùng web server đơn giản của Python để quan sát vòng đời image/container. **Chỉ dùng ứng dụng minh họa này trong phòng lab**, không dùng Python **http.server** làm web server production. Máy lab cần Docker Engine/Docker Desktop chạy chế độ Linux containers.

### Bước 1 — Tạo nội dung và Dockerfile

Tạo thư mục **public** với tệp **public/index.html**:

~~~html
<!doctype html>
<html lang="vi">
  <meta charset="utf-8">
  <title>Container Security Lab</title>
  <h1>Xin chào từ container!</h1>
</html>
~~~

Tạo **Dockerfile** ở thư mục cha của **public**:

~~~dockerfile
FROM python:3.13-slim
WORKDIR /srv
COPY --chown=10001:10001 public/ /srv/public/
USER 10001:10001
EXPOSE 8080
CMD ["python", "-m", "http.server", "8080", "--bind", "0.0.0.0", "--directory", "/srv/public"]
~~~

Giải thích: **FROM** chọn image nền; **COPY** thêm tệp ứng dụng; **USER** đặt UID/GID không phải root; **CMD** mô tả tiến trình chính. **EXPOSE** là metadata mô tả cổng, **không tự xuất bản cổng lên host**. Trong production, cần kiểm tra và pin digest cho base image, áp quy trình rebuild, và lựa chọn ứng dụng/server phù hợp.

### Bước 2 — Build và xem image

Chạy tại thư mục chứa Dockerfile:

~~~bash
docker build -t devsecops/web-lab:0.1 .
docker image ls devsecops/web-lab
docker image inspect devsecops/web-lab:0.1
~~~

**Kết quả cần quan sát:** một image có repository/tag và image ID. Đến đây chưa có container của ứng dụng được tạo. Image ID cục bộ và registry manifest digest có liên hệ đến nội dung nhưng **không phải lúc nào cũng là cùng một định danh**.

### Bước 3 — Tạo container và áp giới hạn

~~~bash
docker run -d --name web-lab -p 127.0.0.1:8080:8080 --read-only --cap-drop=ALL --security-opt no-new-privileges --pids-limit 100 --memory 128m --cpus 0.5 devsecops/web-lab:0.1
docker ps
docker logs web-lab
docker exec web-lab id
docker inspect web-lab
~~~

Mở **http://127.0.0.1:8080** để xem trang demo. Bạn vừa tạo **một container** từ image **devsecops/web-lab:0.1**. **docker exec ... id** cho thấy UID/GID tiến trình; **docker inspect** cho thấy image tham chiếu, cấu hình runtime, tài nguyên và mạng.

Giải thích các giới hạn được yêu cầu:

| Tuỳ chọn | Ý nghĩa |
|---|---|
| **-p 127.0.0.1:8080:8080** | Chỉ publish cổng qua loopback của host trong ví dụ lab |
| **--read-only** | Mount root filesystem của container ở chế độ chỉ đọc |
| **--cap-drop=ALL** | Bỏ Linux capabilities mặc định; chỉ cấp lại quyền thật sự cần nếu có |
| **--security-opt no-new-privileges** | Ngăn tiến trình giành thêm đặc quyền qua các cơ chế như setuid |
| **--pids-limit**, **--memory**, **--cpus** | Hạn chế số tiến trình, bộ nhớ và CPU của phiên chạy |

Các tuỳ chọn này bổ sung cho cấu hình kernel/host; chúng **không bảo đảm cô lập tuyệt đối**. Ứng dụng thực tế có thể cần một mount ghi được cho thư mục tạm, hoặc cần thêm quyền đã được đánh giá.

### Bước 4 — Phân biệt thay đổi ở container và ở image

~~~bash
docker image ls devsecops/web-lab
docker ps -a --filter name=web-lab
docker stop web-lab
docker rm web-lab
docker image ls devsecops/web-lab
~~~

Sau khi dừng/xóa **web-lab**, image **devsecops/web-lab:0.1** vẫn tồn tại. Nếu chạy lại cùng image, Docker sẽ tạo **container ID mới**. Thay đổi trong writable layer của container cũ không tự đi vào image mới.

### Bước 5 — Phân phối image qua registry (tuỳ chọn)

Thay **example-org** bằng namespace registry bạn có quyền push:

~~~bash
docker tag devsecops/web-lab:0.1 ghcr.io/example-org/web-lab:0.1
docker login ghcr.io
docker push ghcr.io/example-org/web-lab:0.1
docker pull ghcr.io/example-org/web-lab:0.1
docker image inspect ghcr.io/example-org/web-lab:0.1 --format '{{json .RepoDigests}}'
~~~

Registry cần quyền truy cập phù hợp; một image private còn yêu cầu thông tin pull credentials ở phía cluster. **RepoDigests** thường xuất hiện sau khi image gắn với registry qua pull/push. Hãy ghi lại digest thực tế để triển khai bằng tham chiếu dạng **ghcr.io/example-org/web-lab@sha256:...**. Không dùng chuỗi ví dụ **example-org** hoặc digest giả trong workload thật.

## 10. Thực hành B: Kubernetes điều phối container

Giả sử image ở bước trên đã được push lên registry mà cluster có thể truy cập. Tạo tệp **deployment.yaml**:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web-lab
spec:
  replicas: 2
  selector:
    matchLabels:
      app: web-lab
  template:
    metadata:
      labels:
        app: web-lab
    spec:
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        runAsGroup: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: web
          image: ghcr.io/example-org/web-lab:0.1
          imagePullPolicy: IfNotPresent
          ports:
            - containerPort: 8080
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
          resources:
            requests:
              cpu: 50m
              memory: 64Mi
            limits:
              cpu: 250m
              memory: 128Mi
~~~

**Chú ý:** đổi tên image thành đường dẫn thật của bạn. Đối với môi trường cần tính tái lập và kiểm soát nguồn gốc, thay tham chiếu tag trong trường **image** bằng **digest thực tế** đã xác minh. Image private cần cấu hình **imagePullSecrets** hoặc danh tính node/workload theo cơ chế của nền tảng. Cấu hình non-root ở đây tương thích với Dockerfile lab; áp rập khuôn cho image chạy root mặc định có thể khiến Pod không khởi động.

~~~bash
kubectl apply -f deployment.yaml
kubectl get deployments,pods -l app=web-lab
kubectl rollout status deployment/web-lab
kubectl describe deployment web-lab
kubectl logs deployment/web-lab
kubectl port-forward deployment/web-lab 8080:8080
~~~

Với cổng được forward, mở **http://127.0.0.1:8080**. Dùng **Ctrl+C** để kết thúc port-forward rồi dọn lab bằng lệnh:

~~~bash
kubectl delete -f deployment.yaml
~~~

Quan sát sự phân công:

| Bạn đã yêu cầu | Thành phần chịu trách nhiệm chính |
|---|---|
| “Cần hai bản sao” | Deployment controller duy trì số replica mong muốn |
| “Đặt mỗi Pod ở node phù hợp” | Kubernetes scheduler |
| “Đưa Pod đã được gán node vào hoạt động” | Kubelet của node |
| “Lấy image và khởi chạy container” | Runtime qua CRI, cùng các runtime OCI và thành phần hỗ trợ |
| “Tiến trình web thực sự xử lý kết nối” | Các container được runtime tạo trên node |
| “Chặn Pod không đạt chính sách an toàn” | Admission/Pod Security và các policy bổ sung được **cấu hình** |

Ở ví dụ này, **hai Pod** do Deployment điều phối thường chứa **mỗi Pod một container**. Nếu một tiến trình bị lỗi, kubelet/runtime xử lý khởi động lại theo Pod restart policy; nếu Pod không còn tồn tại hoặc cần thay thế, controller tiếp tục duy trì số bản sao mong muốn. Khả năng phục hồi phụ thuộc trạng thái và cấu hình thực tế, không phải mọi lỗi đều được chữa khỏi bằng restart.

## 11. Ai chịu trách nhiệm ở từng lớp bảo mật?

Trong quy trình DevSecOps, đặt kiểm soát vào đúng chặng giúp tránh “đã quét image nên workload chắc chắn an toàn”:

| Chặng / tài sản | Mối đe doạ tiêu biểu | Kiểm soát và bằng chứng cần có |
|---|---|---|
| **Source và build → image** | Base image chứa CVE, dependency bị đầu độc, lộ secret trong layer | Kiểm tra dependency/secret, multi-stage build khi hữu ích, giảm package, non-root mặc định, SBOM, scan, provenance |
| **Image → registry** | Tag bị đổi, token CI bị lộ, artifact giả mạo | Quyền push tối thiểu, tag protection, registry audit, ký image và xác minh chữ ký/digest |
| **Registry → cluster** | Kéo sai image, dùng version không được duyệt | Danh sách registry cho phép, pin digest, admission kiểm tra chữ ký/provenance, chính sách scan |
| **Runtime → container** | Lạm dụng root/capabilities, container escape, khai thác kernel | Seccomp, AppArmor/SELinux, non-root, no-new-privileges, read-only filesystem, giảm mounts, vá node/runtime |
| **Orchestrator và Pod** | Pod privileged, quyền API quá rộng, lateral movement | RBAC, Pod Security Admission, admission policy, service account tối thiểu, NetworkPolicy, giới hạn tài nguyên |
| **Workload đang hoạt động** | Truy cập secret bất thường, shell lạ, kết nối ra ngoài bất thường | Audit, logs/metrics, giám sát hành vi runtime, cảnh báo và quy trình cô lập/điều tra |

**SBOM** là bản kê thành phần phần mềm, giúp phân tích tác động khi phát hiện lỗ hổng mới; nó không tự loại bỏ lỗ hổng. **Chữ ký image** có thể giúp xác minh artifact theo danh tính và chính sách trust được cấu hình; chữ ký không thay thế scan và kiểm tra cấu hình lúc chạy. **Runtime monitoring** phát hiện hành vi khi tiến trình đã chạy; nó không thay việc kiểm tra nguồn gốc image trước triển khai.

## 12. Chẩn đoán nhanh: sự cố thuộc lớp nào?

Các lỗi bề ngoài đều có thể hiện là “ứng dụng không chạy”, nhưng điểm điều tra khác nhau:

| Hiện tượng | Lớp ưu tiên kiểm tra | Lý do thường gặp | Bước xác minh |
|---|---|---|---|
| **ImagePullBackOff / ErrImagePull** | Image reference, registry, mạng đến registry | Sai repository/tag/digest; thiếu quyền pull; DNS/TLS lỗi; image không có nền tảng phù hợp | Xem sự kiện Pod, kiểm tra tên image/credential, thử pull bằng danh tính phù hợp |
| **CrashLoopBackOff** | Container / tiến trình ứng dụng | Lệnh khởi động lỗi, cấu hình thiếu, tiến trình thoát, probe làm restart | Xem logs hiện tại và logs phiên trước, exit code, cấu hình env/mount/probe |
| **CreateContainerConfigError / CreateContainerError** | Cấu hình Pod, runtime trên node | Secret/config thiếu, security context không hợp lệ, lỗi tạo container | Xem Pod events và trạng thái kubelet/runtime |
| **Pending vì chưa được schedule** | Orchestrator / tài nguyên node | Thiếu CPU/RAM, taint, affinity, quota, policy | Xem Events và điều kiện scheduling |
| **Image chạy được nhưng bị chặn triển khai** | Admission / policy | Registry không được phép, thiếu chữ ký, security context vi phạm chính sách | Xem lỗi từ API/admission và nội dung policy |
| **Đang chạy nhưng hành vi đáng ngờ** | Workload/runtime security | Shell bất thường, truy cập file nhạy cảm, kết nối mạng lạ | Xem runtime alerts, audit, network logs; xử lý theo quy trình sự cố |

Lệnh tham khảo cho Kubernetes:

~~~bash
kubectl get pods -o wide
kubectl describe pod <ten-pod>
kubectl logs <ten-pod> -c <ten-container>
kubectl logs <ten-pod> -c <ten-container> --previous
kubectl get events --sort-by=.lastTimestamp
~~~

Không suy luận “runtime lỗi” chỉ từ việc Pod không Ready. Phải tách **kéo image**, **tạo container**, **tiến trình khởi động**, **readiness**, **scheduling** và **policy** dựa trên events, status và logs.

## 13. Những nhầm lẫn phổ biến cần tránh

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| “Build container rồi push container lên registry.” | Thông thường ta **build và push image**; container là phiên chạy tạo từ image. |
| “Đổi tag chắc chắn không đổi nội dung.” | Tag có thể bị gán lại. Muốn nhận diện nội dung cụ thể, dùng digest và kiểm tra trust. |
| “Image đã quét sạch nên container không thể bị tấn công.” | Scan không tìm được mọi lỗi; lúc chạy vẫn cần cô lập, phân quyền, secrets, mạng và giám sát. |
| “Container là VM nhỏ với kernel riêng.” | Container Linux thường chia sẻ kernel host; ranh giới cô lập khác VM. |
| “containerd là công cụ thay Kubernetes để scale Pod.” | containerd xử lý container trên node; Kubernetes duy trì trạng thái và quyết định placement. |
| “Một Pod luôn bằng một container.” | Pod có thể chứa nhiều container chia sẻ network/volume theo cấu hình. |
| “Kubernetes tự làm image trở nên an toàn.” | Chính sách an toàn cần được **thiết kế, bật và thực thi**, và còn phụ thuộc image, runtime, node. |
| “Secret để trong biến ENV của Dockerfile không nằm trong image.” | Giá trị secret trong quá trình build có thể rò rỉ qua metadata/layer/history/cache; dùng cơ chế secret phù hợp. |

## 14. Tình huống tự kiểm tra

**Tình huống 1.** Cùng image **catalog-api@sha256:...** chạy thành ba container trên ba node. Tại sao chúng có thể có logs và IP khác nhau?

**Gợi ý đáp án:** Digest xác định image; mỗi container/Pod là phiên chạy riêng, có định danh, môi trường mạng, tiến trình, filesystem ghi và logs riêng. Kubernetes quyết định node và thiết lập mạng theo cấu hình cluster.

**Tình huống 2.** CI quét image thành công nhưng Pod bị từ chối vì thiếu **allowPrivilegeEscalation: false**. Vấn đề nằm ở đâu?

**Gợi ý đáp án:** Admission/Pod security context ở lớp orchestrator. Scan image không tự kiểm tra hoặc áp mọi yêu cầu cấu hình Pod lúc chạy.

**Tình huống 3.** Đội phát triển push lại tag **1.0** với nội dung khác. Một node dùng cache cũ, node khác pull bản mới. Làm sao giảm rủi ro?

**Gợi ý đáp án:** Quản lý tag bất biến, triển khai theo digest đã xác minh và có quy trình phát hành/rollout rõ ràng. **imagePullPolicy** không thay việc pin digest.

**Tình huống 4.** Pod ở trạng thái **ImagePullBackOff** nhưng developer chạy image được trên laptop. Bạn kiểm tra gì trước?

**Gợi ý đáp án:** Image reference trong Pod, registry, quyền pull của node/Pod, DNS/TLS/kết nối đến registry, platform/architecture và Events của Pod. Quyền đăng nhập registry trên laptop không tự được chuyển sang cluster.

**Tình huống 5.** Một container chạy root, mount socket của Docker host và được cấp privileged mode. Vì sao giới hạn ở image không đủ?

**Gợi ý đáp án:** Quyền lúc chạy và khả năng điều khiển host có thể vượt xa những gì image mô tả. Cần loại bỏ mount/privileged không cần thiết, giảm quyền runtime, kiểm soát admission và bảo vệ node.

## 15. Ghi nhớ để học các bài DevSecOps tiếp theo

Hãy luôn hỏi **“Tôi đang bảo vệ artifact, kênh phân phối, tiến trình, cơ chế thực thi hay hệ thống điều phối?”**

- **Image:** *cái gì sẽ được chạy* → thành phần phần mềm, nguồn gốc, SBOM và scan.
- **Registry:** *lấy artifact ở đâu, ai được phân phối* → auth, quyền, digest, chữ ký và audit.
- **Runtime:** *host dùng cơ chế nào để chạy* → Linux isolation, giới hạn đặc quyền, vá và cấu hình runtime.
- **Container:** *phiên chạy đang làm gì* → tiến trình, quyền, secret, filesystem, mạng và dấu hiệu bất thường.
- **Orchestrator:** *ai quyết định chạy ở đâu, bao nhiêu, theo chính sách nào* → scheduler, controllers, RBAC, admission và chính sách workload.

Năm lớp này tạo nên một chuỗi bảo mật liên tục. Một hệ thống container vững chắc cần kiểm soát **trước khi build, khi phát hành, trước khi admission và trong suốt runtime**, đồng thời có đủ dấu vết để xác minh, phát hiện và ứng phó khi xảy ra sự cố.
