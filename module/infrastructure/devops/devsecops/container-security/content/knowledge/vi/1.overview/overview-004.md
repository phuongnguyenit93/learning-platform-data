# Vòng đời từ mã nguồn đến container đang chạy

Một container đang phục vụ người dùng là kết quả của nhiều bước nối tiếp nhau: mã nguồn được quản lý và kiểm tra, hệ thống CI tạo image, image được đánh giá và phát hành lên registry, orchestrator tiếp nhận cấu hình triển khai, node tải artifact và runtime khởi chạy tiến trình. Mỗi bước tạo ra một loại bằng chứng và có một nhóm rủi ro riêng.

Trong **DEVSECOPS_CONTAINER_SECURITY**, cần nhìn toàn bộ hành trình này như một chuỗi bảo mật liên tục. Một image ít lỗ hổng vẫn có thể bị thay thế trên đường phân phối; một image đã ký vẫn có thể được chạy với quyền quá cao; một container được cô lập tốt vẫn có thể chứa ứng dụng có lỗi logic. Vì vậy, bảo vệ container bắt đầu từ lúc thay đổi mã nguồn và tiếp tục đến khi workload kết thúc.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Mô tả các giai đoạn từ commit mã nguồn đến tiến trình container đang chạy.
2. Phân biệt đầu vào build, image, SBOM, chữ ký, provenance, tham chiếu tag/digest và cấu hình triển khai.
3. Xác định các điểm kiểm soát bảo mật ở source, CI, build, registry, admission, node và runtime.
4. Giải thích cách Kubernetes yêu cầu node khởi chạy container qua kubelet và Container Runtime Interface (CRI).
5. Đọc dấu hiệu lỗi theo từng giai đoạn và xác định bằng chứng cần thu thập.
6. Thiết kế một luồng phát hành có thể truy vết từ commit đến image digest và workload đang chạy.

## 2. Bản đồ vòng đời

Một luồng phổ biến trong môi trường Kubernetes:

~~~mermaid
flowchart TD
    A["Mã nguồn, dependency, cấu hình build"] --> B["Commit / Pull Request"]
    B --> C["CI: kiểm tra source và dependency"]
    C --> D["Build image OCI"]
    D --> E["Kiểm tra image, tạo SBOM và provenance"]
    E --> F["Ký image / gắn attestations"]
    F --> G["Push image lên registry"]
    G --> H["Deployment tham chiếu image digest"]
    H --> I["Kubernetes API và admission"]
    I --> J["Scheduler chọn node"]
    J --> K["Kubelet gọi runtime qua CRI"]
    G -->|"Pull theo digest"| K
    K --> L["Runtime chuẩn bị sandbox, filesystem và cấu hình"]
    L --> M["Khởi chạy tiến trình container"]
    M --> N["Probe, logs, metrics và runtime monitoring"]
~~~

Mỗi mũi tên là một ranh giới cần kiểm soát. Ví dụ, CI kiểm tra commit và build output; registry quản lý quyền phân phối; admission đánh giá cấu hình triển khai; runtime và kernel thực hiện cô lập tiến trình. Không một công cụ đơn lẻ nào bao phủ đầy đủ các ranh giới này.

### 2.1. Các đối tượng cần truy vết

| Đối tượng | Ý nghĩa | Dùng để trả lời |
|---|---|---|
| Commit SHA | Phiên bản mã nguồn đã được chốt | Image được tạo từ thay đổi mã nào? |
| CI run/build ID | Một lần chạy pipeline với đầu vào và kết quả xác định | Ai hoặc quy trình nào đã tạo artifact? |
| Build context | Tập tệp được gửi vào builder | Có tệp ngoài dự kiến hoặc secret lọt vào build không? |
| Image tag | Nhãn dễ đọc gắn với image | Bản phát hành được gọi tên thế nào? |
| Image digest | Định danh nội dung manifest theo hash | Chính xác nội dung image nào được triển khai? |
| SBOM | Danh sách thành phần phần mềm trong artifact | Image chứa package/thư viện nào? |
| Provenance | Tuyên bố về nguồn và quy trình tạo artifact | Artifact được build từ source, builder và tham số nào? |
| Signature/attestation | Bằng chứng được ký bởi danh tính tin cậy | Artifact hoặc tuyên bố có đến từ nguồn được chấp nhận không? |
| Deployment revision | Phiên bản cấu hình workload đã triển khai | Cluster được yêu cầu chạy image và cấu hình nào? |
| Container ID | Định danh phiên chạy cụ thể | Tiến trình/container đang điều tra là phiên nào? |

Các đối tượng trên liên kết với nhau nhưng không thay thế nhau. SBOM không chứng minh image được build từ commit nào; digest không chứng minh người build đáng tin; chữ ký chỉ có giá trị khi danh tính ký và chính sách xác minh được kiểm soát.

## 3. Giai đoạn 1 — Quản lý mã nguồn và đầu vào build

### 3.1. Bảo vệ điểm bắt đầu

Mã nguồn, Dockerfile, file lock dependency và pipeline definition đều có thể làm thay đổi nội dung image hoặc cách image được phát hành. Một thay đổi độc hại trong pipeline có thể nguy hiểm tương đương một thay đổi độc hại trong ứng dụng.

Các thực hành nên áp dụng:

- Dùng pull request/code review và bảo vệ nhánh chính; giới hạn ai được phê duyệt thay đổi pipeline, Dockerfile và cấu hình phát hành.
- Bật kiểm tra secret trong repository và lịch sử commit. Khi phát hiện credential đã bị commit, cần thu hồi/rotate credential; xóa khỏi commit mới không làm credential cũ tự mất hiệu lực.
- Khóa phiên bản dependency bằng lockfile và quản lý cập nhật có kiểm soát. Kiểm tra package đến từ nguồn tin cậy, đặc biệt với dependency có script cài đặt.
- Kiểm tra mã nguồn và dependency bằng các bước phù hợp như SAST, phân tích dependency, kiểm tra license và kiểm tra secret.
- Giữ Dockerfile, file cấu hình build và workflow trong kiểm soát phiên bản; review quyền của runner và secret mà runner có thể truy cập.
- Tách pipeline build pull request từ fork không tin cậy khỏi môi trường có quyền push image hoặc ký artifact.

### 3.2. Build context và .dockerignore

Khi chạy lệnh build, client gửi **build context** cho builder. Nếu context chứa .env, private key, thư mục .git, cache hoặc tệp cá nhân, những tệp đó có thể bị gửi vào môi trường build. Chúng chỉ trở thành một phần image nếu các lệnh build đưa chúng vào layer, nhưng việc gửi context rộng vẫn làm tăng bề mặt rủi ro và có thể để lộ dữ liệu cho builder/log/cache.

Ví dụ .dockerignore:

~~~text
.git
.env
.env.*
!.env.example
secrets/
*.pem
*.key
__pycache__/
.venv/
node_modules/
coverage/
dist/
~~~

Điều chỉnh danh sách theo cấu trúc dự án. Đừng loại bỏ nhầm dependency hoặc file cần thiết để build. .dockerignore giảm dữ liệu được gửi vào build context; nó không thay thế kiểm tra secret và cũng không bảo vệ secret đã được commit hoặc được cung cấp qua một kênh khác.

### 3.3. Những câu hỏi cần trả lời trước khi build

1. Source đến từ repository và commit nào?
2. Dependency có lockfile và nguồn tải được kiểm soát không?
3. Builder có được cập nhật và cô lập khỏi workload production không?
4. Build có nhận secret nào? Secret được cấp trong thời gian cần thiết hay bị ghi vào build argument, environment hoặc layer?
5. Pipeline từ pull request không tin cậy có thể truy cập quyền push/ký không?

## 4. Giai đoạn 2 — CI kiểm tra và tạo image

### 4.1. CI làm gì?

Continuous Integration (CI) tự động lấy source ở một commit, chuẩn bị dependency, chạy kiểm tra và gọi công cụ build. Kết quả build thường là một OCI image gồm manifest, config và các layer filesystem.

Các nhóm kiểm tra có mục tiêu khác nhau:

| Kiểm tra | Phạm vi | Ví dụ vấn đề có thể phát hiện |
|---|---|---|
| Unit/integration test | Hành vi ứng dụng | Logic lỗi, API không hoạt động |
| SAST | Mã nguồn | Lỗi lập trình hoặc mẫu code rủi ro |
| Secret scanning | Source, lịch sử và tệp liên quan | Token, private key, mật khẩu bị lộ |
| Dependency/SCA scan | Thư viện và package được khai báo | Phiên bản dependency có CVE hoặc license không phù hợp |
| Dockerfile/linter scan | Cấu hình build | Chạy root, base image không được duyệt, cấu hình thiếu an toàn |
| Image scan | Filesystem/package trong image đã build | CVE trong OS package, runtime library hoặc application package |

Một bước kiểm tra không thay cho bước khác. SAST không nhìn thấy toàn bộ package trong image cuối; image scan không hiểu đầy đủ lỗi logic trong source; unit test không chứng minh image được ký bởi pipeline đáng tin.

### 4.2. Thiết kế Dockerfile an toàn hơn

Ví dụ minh họa ứng dụng Python có cấu trúc requirements.txt và thư mục app/. Phiên bản base image trong ví dụ chỉ mang tính minh họa; khi phát hành thực tế, cần dùng phiên bản được tổ chức phê duyệt và cân nhắc pin digest.

~~~dockerfile
# syntax=docker/dockerfile:1.7
FROM python:3.13-slim AS dependencies
WORKDIR /build
COPY requirements.txt .
RUN python -m venv /opt/venv \
    && /opt/venv/bin/pip install --no-cache-dir -r requirements.txt

FROM python:3.13-slim AS runtime
ENV PATH="/opt/venv/bin:$PATH" \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1
WORKDIR /app
RUN groupadd --system --gid 10001 app \
    && useradd --system --uid 10001 --gid app app
COPY --from=dependencies /opt/venv /opt/venv
COPY --chown=10001:10001 app/ /app/
USER 10001:10001
EXPOSE 8080
CMD ["python", "-m", "my_service"]
~~~

Các lựa chọn trong ví dụ:

- **Multi-stage build:** stage cài dependency tách khỏi stage chạy ứng dụng. Chỉ phần cần thiết được sao chép sang image runtime.
- **Base image gọn:** giảm package và công cụ không cần thiết. Image nhỏ hơn thường dễ kiểm kê và giảm số thành phần phải cập nhật, nhưng vẫn phải đánh giá tính phù hợp và nguồn gốc.
- **Non-root:** tiến trình ứng dụng mặc định chạy bằng UID/GID riêng.
- **Exec form của CMD:** khởi chạy tiến trình trực tiếp, hỗ trợ tín hiệu dừng tốt hơn dạng shell command trong nhiều trường hợp.
- **Không COPY secret:** image không chứa tệp credential hoặc cấu hình môi trường riêng.

Ví dụ cần có requirements.txt đã khóa phiên bản và module my_service thực sự tồn tại. Trong dự án khác, thay lệnh build/chạy và UID/GID cho phù hợp. Non-root ở image là một lớp mặc định; Kubernetes security context vẫn nên tái khẳng định chính sách lúc chạy.

### 4.3. Cấp secret cho build đúng cách

Không truyền mật khẩu, token hoặc private key bằng ARG hay ENV nếu chúng chỉ cần trong lúc build. Giá trị có thể xuất hiện trong metadata, log, cache hoặc layer tùy cách công cụ sử dụng.

Với Docker BuildKit, có thể mount secret tạm thời cho đúng bước cần dùng:

~~~dockerfile
# syntax=docker/dockerfile:1.7
FROM python:3.13-slim AS dependencies
WORKDIR /build
COPY requirements.txt .
RUN --mount=type=secret,id=pip_config,target=/etc/pip.conf \
    python -m pip install --no-cache-dir -r requirements.txt
~~~

Build với secret được cấp từ máy/runner:

~~~bash
docker buildx build \
  --secret id=pip_config,src=/secure/path/pip.conf \
  --tag registry.example.com/team/my-service:build-123 .
~~~

Secret mount giúp không phải lưu giá trị như một phần của layer image theo cách thông thường, nhưng lệnh build vẫn có thể làm rò rỉ secret nếu in ra log, sao chép nội dung sang tệp khác hoặc gửi nó đến dịch vụ không tin cậy. Runner phải có quyền tối thiểu, thời gian sống ngắn và cơ chế thu hồi credential.

## 5. Giai đoạn 3 — Đánh giá image trước khi phát hành

Sau build, cần kiểm tra **image cuối cùng** sẽ được phân phối. Image scan nên dùng đúng digest hoặc artifact đầu ra của build để tránh scan một tag đã bị trỏ sang nội dung khác.

### 5.1. Quét lỗ hổng

Ví dụ với Trivy:

~~~bash
trivy image --severity HIGH,CRITICAL --exit-code 1 \
  registry.example.com/team/my-service:build-123
~~~

Lệnh minh họa đặt pipeline thất bại khi có phát hiện ở hai mức độ được chọn. Chính sách thật cần xét thêm khả năng khai thác, mức độ phơi lộ, package có bản vá hay chưa, ngoại lệ được phê duyệt và thời hạn xử lý. Không nên sao chép một ngưỡng severity cho mọi dịch vụ mà không đánh giá bối cảnh.

Quét image có giới hạn:

- Cơ sở dữ liệu CVE có thể chưa có thông tin mới nhất hoặc có thể đánh giá nhầm phiên bản package.
- Package không được nhận diện, mã ứng dụng tự viết và lỗi cấu hình không phải lúc nào cũng được phát hiện.
- Một CVE có thể không khai thác được trong cách workload sử dụng, nhưng điều đó cần bằng chứng và ngoại lệ có người chịu trách nhiệm.
- Image sạch ở thời điểm build có thể phát sinh rủi ro mới khi lỗ hổng được công bố sau đó.

Vì vậy, lưu kết quả scan cùng image digest, thời điểm quét, phiên bản scanner/database và trạng thái xử lý phát hiện. Lập lịch quét lại image đang được triển khai để đánh giá CVE mới.

### 5.2. Tạo SBOM

Software Bill of Materials (SBOM) là bản kê thành phần phần mềm trong một artifact. SBOM có thể ghi package, phiên bản, quan hệ dependency và định danh khác theo định dạng như SPDX hoặc CycloneDX.

Ví dụ dùng Syft tạo SBOM SPDX JSON:

~~~bash
syft registry.example.com/team/my-service:build-123 \
  -o spdx-json=sbom.spdx.json
~~~

SBOM hữu ích khi:

- Xác định dịch vụ nào có package bị ảnh hưởng bởi CVE mới.
- Kiểm tra dependency trực tiếp và bắc cầu.
- Phục vụ đánh giá license và yêu cầu chuỗi cung ứng phần mềm.
- Đối chiếu thành phần giữa hai bản phát hành.

SBOM chỉ phản ánh những gì công cụ có thể nhận diện trong artifact tại thời điểm tạo. Nó không chứng minh package an toàn, không chứng minh source đã được review và không thay thế scan.

### 5.3. Provenance và chữ ký

**Provenance** ghi lại thông tin về quy trình tạo artifact, chẳng hạn source repository/commit, builder, tham số và các đầu vào build. **Chữ ký** giúp bên nhận xác minh artifact hoặc attestation được tạo/khẳng định bởi danh tính mà họ tin cậy.

Một quy trình tin cậy cần:

1. Xác định danh tính được phép build và ký (ví dụ workload identity của CI).
2. Bảo vệ quyền truy cập khóa hoặc cơ chế ký; không lưu khóa riêng trong source.
3. Ràng buộc provenance với đúng image digest.
4. Kiểm tra danh tính, issuer, repository, workflow và điều kiện build khi xác minh.
5. Áp chính sách từ chối artifact không đạt điều kiện trước khi triển khai.

Ví dụ minh họa ký và xác minh bằng Cosign với khóa công khai/riêng được quản lý an toàn:

~~~bash
IMAGE_REF=registry.example.com/team/my-service@sha256:<digest-thuc-te>

cosign sign --key cosign.key "$IMAGE_REF"
cosign verify --key cosign.pub "$IMAGE_REF"
~~~

Thay placeholder bằng digest thật. Không commit cosign.key vào repository. Môi trường thực tế có thể dùng keyless signing và danh tính OIDC của CI; khi đó cần kiểm tra chính sách issuer/identity và workflow. Chữ ký hợp lệ chỉ chứng minh một danh tính đã ký nội dung được tham chiếu; bên triển khai vẫn phải xác định danh tính đó có được tin cậy hay không.

### 5.4. Tạo điều kiện phát hành

Một image có thể được phép phát hành khi các điều kiện theo chính sách của tổ chức đã đạt, ví dụ:

- Build đến từ commit/nhánh được chấp nhận.
- Test bắt buộc thành công.
- Không có secret bị phát hiện chưa xử lý.
- Image scan đạt ngưỡng và ngoại lệ còn hiệu lực.
- SBOM và provenance được tạo, gắn với đúng digest.
- Chữ ký xác minh được bằng trust policy.
- Artifact được định danh và lưu dấu vết đủ để truy ngược.

Đây là **release gate**. Gate nên có chủ sở hữu, log quyết định, lý do từ chối và quy trình xử lý ngoại lệ có thời hạn. Một dòng PASS chung chung mà không liên kết đến commit và digest sẽ khó dùng khi điều tra.

## 6. Giai đoạn 4 — Phân phối image qua registry

Sau khi đạt gate, pipeline push image và metadata liên quan lên registry. Registry là điểm phân phối artifact; node sẽ lấy image từ đây khi cần.

### 6.1. Tag và digest trong phát hành

Ví dụ:

~~~text
registry.example.com/team/my-service:1.4.2
registry.example.com/team/my-service@sha256:<digest>
~~~

Tag **1.4.2** dễ đọc nhưng có thể bị gán lại nếu registry không ngăn việc ghi đè. Digest nhận diện nội dung manifest cụ thể. Đối với triển khai có yêu cầu truy vết, nên ghi tag phục vụ con người và dùng digest làm tham chiếu triển khai.

Một lần phát hành có thể có:

- Tag phiên bản để tra cứu và giao tiếp.
- Digest bất biến của artifact được phê duyệt.
- SBOM, chữ ký và provenance gắn với digest đó.
- Kết quả scan và quyết định release gate.

Nếu tag bị đổi sau khi CI kiểm tra, hệ thống triển khai theo tag có thể nhận nội dung khác với nội dung đã phê duyệt. Pin digest giúp loại bỏ sự mơ hồ này.

### 6.2. Bảo vệ registry

| Rủi ro | Kiểm soát |
|---|---|
| Tài khoản pipeline bị chiếm quyền push image độc hại | Token ngắn hạn, quyền push theo repository, tách quyền push và pull, bảo vệ danh tính CI |
| Người dùng ghi đè tag đã phát hành | Immutable/protected tags, phân quyền ghi, audit thay đổi |
| Node kéo image từ nguồn giả mạo | Danh sách registry cho phép, TLS, pin digest và xác minh chữ ký |
| Image cũ vẫn tồn tại và có CVE mới | Quét định kỳ, chính sách retention, quy trình cập nhật và thu hồi |
| Không biết ai đã phân phối artifact | Audit push/pull, lưu danh tính và thời điểm truy cập |

Không giả định rằng mọi registry tự động quét, ký hoặc chặn image. Cần xác nhận tính năng sản phẩm, bật policy tương ứng và kiểm tra bằng một tình huống thử nghiệm.

## 7. Giai đoạn 5 — Khai báo triển khai và kiểm tra admission

Trong Kubernetes, người vận hành thường khai báo workload bằng Deployment, StatefulSet, Job hoặc loại tài nguyên phù hợp. Manifest chứa image reference, số bản sao, cấu hình container, probes, tài nguyên và security context.

Ví dụ Deployment tham chiếu image theo digest:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: my-service
spec:
  replicas: 2
  selector:
    matchLabels:
      app: my-service
  template:
    metadata:
      labels:
        app: my-service
    spec:
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        runAsGroup: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: app
          image: registry.example.com/team/my-service@sha256:<digest-thuc-te>
          imagePullPolicy: IfNotPresent
          ports:
            - name: http
              containerPort: 8080
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
          resources:
            requests:
              cpu: 100m
              memory: 128Mi
            limits:
              cpu: 500m
              memory: 256Mi
          startupProbe:
            httpGet:
              path: /health/startup
              port: http
            periodSeconds: 5
            failureThreshold: 30
          readinessProbe:
            httpGet:
              path: /health/ready
              port: http
            periodSeconds: 5
          livenessProbe:
            httpGet:
              path: /health/live
              port: http
            periodSeconds: 10
~~~

Placeholder digest phải được thay bằng digest thật đã được phê duyệt. Các endpoint probe là ví dụ; ứng dụng phải triển khai chúng đúng ngữ nghĩa. readOnlyRootFilesystem yêu cầu ứng dụng không ghi tùy tiện vào root filesystem; nếu cần thư mục tạm hoặc dữ liệu ghi, khai báo volume/mount có quyền phù hợp.

### 7.1. API server và admission

Khi manifest được gửi đến Kubernetes API:

1. API server xác thực người gửi và kiểm tra quyền RBAC.
2. Request đi qua các bước admission được cấu hình.
3. Admission policy có thể kiểm tra registry, digest, chữ ký/provenance, security context, nhãn hoặc các yêu cầu khác.
4. Nếu policy từ chối, tài nguyên không được chấp nhận và chưa có Pod nào được tạo từ yêu cầu đó.
5. Nếu được chấp nhận, đối tượng workload được lưu để controllers xử lý.

Kubernetes không mặc định tự xác minh mọi chữ ký image chỉ vì image có chữ ký. Việc xác minh cần cơ chế admission/policy hoặc thành phần tích hợp được cấu hình. Tương tự, Pod Security Admission có thể thực thi các chuẩn Pod Security theo namespace, nhưng không tự thay toàn bộ chính sách chuỗi cung ứng như provenance.

### 7.2. Scheduler và controller

- Deployment controller quan sát số replica thực tế so với số replica mong muốn và tạo/điều chỉnh ReplicaSet.
- ReplicaSet controller tạo Pod theo template.
- Scheduler chọn node phù hợp dựa trên tài nguyên, taint/toleration, affinity và các điều kiện lập lịch.
- Sau khi Pod được gán node, kubelet trên node đó theo dõi và thực hiện yêu cầu tạo Pod.

Scheduler không tải image và không trực tiếp tạo tiến trình container. Nó quyết định **Pod được đặt ở node nào**.

## 8. Giai đoạn 6 — Node kéo image và runtime khởi chạy container

Đây là lúc artifact đã được phê duyệt trở thành workload thực thi trên một máy cụ thể.

### 8.1. Kubelet và CRI

Kubelet là agent trên mỗi node Kubernetes. Khi nhận Pod được gán node, kubelet phối hợp với container runtime qua **Container Runtime Interface (CRI)**. Runtime phổ biến gồm containerd và CRI-O; chúng quản lý image và vòng đời container, thường sử dụng runtime OCI cấp thấp như runc hoặc crun để thiết lập và thực thi container.

Luồng rút gọn:

~~~text
Deployment / Pod được API chấp nhận
            |
            v
Scheduler gán Pod cho node
            |
            v
Kubelet trên node
            |
            | CRI
            v
containerd hoặc CRI-O
            |
            +---- lấy manifest/layers từ registry nếu cần
            |
            v
Runtime OCI (ví dụ runc)
            |
            v
Tiến trình container bắt đầu chạy
~~~

CRI là giao diện kubelet–runtime. OCI định nghĩa các chuẩn liên quan đến image và runtime. Hai khái niệm này có quan hệ nhưng không đồng nghĩa.

### 8.2. Kéo và chuẩn bị image

Runtime cần có các layer của image. Nếu nội dung chưa có trên node, runtime/client lấy manifest và blob từ registry theo image reference. Với registry riêng tư, node phải có danh tính/quyền pull phù hợp, ví dụ thông qua imagePullSecrets hoặc cơ chế credential của nền tảng.

Các điểm cần xác minh:

- Tên registry, repository và digest đúng với release record.
- Node có DNS, kết nối TLS và quyền pull.
- Image hỗ trợ kiến trúc/nền tảng của node.
- Credential có phạm vi tối thiểu và không bị ghi vào log.
- Chính sách xác minh chữ ký/provenance được thực thi tại nơi dự kiến.

Digest cho phép phát hiện nội dung không khớp với định danh nội dung. Tuy nhiên, xác minh digest không chứng minh artifact đến từ builder đáng tin. Việc xác minh chữ ký và provenance cần được thực hiện riêng theo trust policy.

### 8.3. Tạo sandbox và cấu hình cô lập

Trong Kubernetes, runtime chuẩn bị sandbox cho Pod và tạo container theo cấu hình. Tùy runtime và cấu hình node, các công việc có thể bao gồm:

- Thiết lập network namespace và tích hợp với plugin mạng (CNI).
- Chuẩn bị filesystem từ image layers và writable layer.
- Mount volume, projected ConfigMap/Secret hoặc các tài nguyên được khai báo.
- Thiết lập namespace, cgroups và giới hạn CPU/bộ nhớ/PID.
- Áp dụng user, Linux capabilities, seccomp và cơ chế LSM như AppArmor/SELinux nếu được cấu hình.
- Thiết lập biến môi trường, working directory, command/args và các thiết lập khác.

Không phải mọi chi tiết đều do cùng một tiến trình thực hiện; runtime, kubelet, CNI, CSI và các thành phần node phối hợp theo cấu hình cluster.

### 8.4. Khởi chạy tiến trình

Runtime khởi chạy entrypoint/command của container. Trên Linux, container thường chia sẻ kernel của host và được cô lập bằng các cơ chế hệ điều hành. Container không mặc nhiên có kernel riêng như máy ảo.

Tại thời điểm này, cần bảo đảm:

- Tiến trình chạy dưới UID/GID ít đặc quyền nhất có thể.
- Không bật privileged mode nếu workload không có yêu cầu đã được đánh giá.
- Bỏ Linux capabilities không cần thiết và chặn nâng quyền.
- Dùng filesystem chỉ đọc nếu tương thích; mount vùng ghi riêng cho dữ liệu cần thiết.
- Chỉ mount socket, host path, thiết bị và namespace của host khi thực sự cần.
- Cấp secret theo đúng workload và thời gian cần thiết; giới hạn khả năng đọc/truy cập.
- Có request/limit tài nguyên và chính sách mạng phù hợp.

**Container ở trạng thái Running chưa đồng nghĩa ứng dụng đã sẵn sàng phục vụ.** Tiến trình có thể đã tồn tại nhưng chưa kết nối được dependency, chưa nạp cấu hình hoặc chưa mở cổng.

## 9. Giai đoạn 7 — Kiểm tra sức khỏe và quan sát runtime

Khi tiến trình đã chạy, hệ thống cần đánh giá khả năng phục vụ và theo dõi hành vi.

### 9.1. Phân biệt các trạng thái

| Khái niệm | Ý nghĩa | Tác động |
|---|---|---|
| Container process running | Tiến trình chính đang tồn tại | Chưa chứng minh ứng dụng sẵn sàng |
| Startup probe thành công | Ứng dụng đã hoàn tất giai đoạn khởi động theo kiểm tra | Cho phép các probe tiếp theo hoạt động theo cấu hình |
| Readiness probe thành công | Pod đủ điều kiện nhận traffic theo readiness | Endpoint/controller dịch vụ có thể đưa Pod vào phục vụ |
| Liveness probe thất bại đủ ngưỡng | Kubernetes coi container không còn khỏe theo cấu hình | Kubelet có thể khởi động lại container |

Probe cần kiểm tra đúng điều cần đo. Readiness thường kiểm tra khả năng nhận traffic; liveness nên phát hiện tình trạng tiến trình cần restart. Nếu liveness phụ thuộc quá nhiều vào một dịch vụ ngoài, sự cố dependency có thể khiến hàng loạt container restart liên tục.

### 9.2. Thu thập dấu vết

Để nối workload đang chạy về đúng artifact, nên lưu:

- Commit SHA và CI run/build ID.
- Image digest, tag phát hành và registry repository.
- Kết quả scan, SBOM, provenance, chữ ký và quyết định admission.
- Deployment revision, Pod UID, node name, container ID.
- Thời điểm start/restart, exit code, reason và sự kiện kubelet.
- Logs ứng dụng, metrics tài nguyên, audit Kubernetes và cảnh báo runtime.

Khi điều tra, bắt đầu bằng Pod và container ID đang gặp sự cố, sau đó lần ngược về image digest, release record, CI run và commit. Không chỉ dựa vào tên tag vì tag có thể đã thay đổi.

### 9.3. Giám sát hành vi bất thường

Các tín hiệu có thể cần cảnh báo:

- Tiến trình shell hoặc công cụ quản trị xuất hiện trong container không có nhu cầu đó.
- Tiến trình con, binary hoặc thay đổi filesystem khác với baseline.
- Kết nối mạng đến đích hiếm gặp hoặc vượt ngoài luồng nghiệp vụ.
- Truy cập bất thường tới service account token, metadata endpoint hoặc secret mount.
- Tăng đột biến CPU, bộ nhớ, số tiến trình hoặc lỗi syscall.
- Container liên tục restart hoặc thay đổi trạng thái không giải thích được.

Runtime monitoring bổ sung cho image scan và admission. Nó giúp phát hiện những gì xảy ra sau khi khởi chạy; nó không thay thế bảo vệ source, registry hay cấu hình Pod.

## 10. Thực hành: theo dõi một bản phát hành từ build đến Kubernetes

Phần thực hành dùng Docker/Buildx, Trivy, Syft, Cosign và Kubernetes. Cần có quyền với registry thử nghiệm và cluster lab. Tên registry, namespace, digest và credential dưới đây là placeholder; thay bằng giá trị của môi trường được phép sử dụng.

### Bước 1 — Build image có định danh theo commit

Trong CI, lấy commit SHA từ hệ thống quản lý source. Ví dụ lệnh shell:

~~~bash
GIT_SHA="$(git rev-parse --short=12 HEAD)"
IMAGE_TAG="registry.example.com/team/my-service:$GIT_SHA"

docker buildx build --pull --load --tag "$IMAGE_TAG" .
docker image inspect "$IMAGE_TAG"
~~~

--pull yêu cầu kiểm tra/cập nhật base image theo tham chiếu đã khai báo; --load nạp image vào Docker Engine cục bộ cho các bước scan tiếp theo trên builder phù hợp. Với pipeline multi-platform hoặc push trực tiếp, cách xuất artifact có thể khác.

### Bước 2 — Quét và tạo SBOM

~~~bash
trivy image --severity HIGH,CRITICAL --exit-code 1 "$IMAGE_TAG"
syft "$IMAGE_TAG" -o spdx-json=sbom.spdx.json
~~~

Lưu kết quả cùng build ID và image reference. Nếu scan thất bại, đọc finding, xác minh package/version và áp dụng chính sách ngoại lệ có người phê duyệt nếu cần. Không xóa hoặc bỏ qua finding chỉ để pipeline xanh.

### Bước 3 — Push image và lấy digest

~~~bash
docker login registry.example.com
docker push "$IMAGE_TAG"
docker buildx imagetools inspect "$IMAGE_TAG"
~~~

Lấy digest manifest từ kết quả registry/tooling và lưu thành release record. Đừng tự tạo digest bằng cách hash một file tar tùy ý: digest triển khai phải là digest manifest của image theo registry.

### Bước 4 — Ký và xác minh artifact

Với lab dùng khóa được quản lý an toàn:

~~~bash
IMAGE_DIGEST_REF="registry.example.com/team/my-service@sha256:<digest-thuc-te>"

cosign sign --key cosign.key "$IMAGE_DIGEST_REF"
cosign verify --key cosign.pub "$IMAGE_DIGEST_REF"
~~~

Khi dùng môi trường production, khóa ký phải được bảo vệ hoặc thay bằng danh tính ký ngắn hạn phù hợp. Quy trình xác minh cần kiểm tra danh tính ký và policy, không chỉ kiểm tra rằng “có chữ ký”.

### Bước 5 — Triển khai đúng digest

Thay digest trong Deployment mẫu ở phần trước bằng digest vừa ghi nhận, rồi chạy:

~~~bash
kubectl apply -f deployment.yaml
kubectl rollout status deployment/my-service
kubectl get pods -l app=my-service -o wide
kubectl describe pods -l app=my-service
kubectl logs deployment/my-service
~~~

Nếu cluster yêu cầu xác minh chữ ký qua admission, cần cấu hình policy tương ứng trước khi triển khai. Một lệnh cosign verify chạy thủ công trên máy phát triển không tự biến thành chính sách cưỡng chế trong cluster.

### Bước 6 — Đối chiếu artifact và workload

Ghi lại image ID/digest mà Pod sử dụng, container ID, Pod UID và node. So sánh digest với release record. Kiểm tra security context thực tế, trạng thái probe, events và logs. Nếu manifest khai báo digest đã phê duyệt nhưng workload quan sát được khác, dừng phát hành và điều tra nguồn thay đổi.

## 11. Đọc lỗi theo giai đoạn của vòng đời

| Triệu chứng | Giai đoạn nghi vấn | Bằng chứng cần xem |
|---|---|---|
| CI không checkout/build được | Source, runner hoặc build context | Commit, quyền repository, log runner, .dockerignore, dependency |
| Build thành công nhưng image scan thất bại | Đánh giá image | Finding, package path, CVE database, chính sách severity và ngoại lệ |
| Push bị từ chối | Registry/authentication | Quyền token, repository, quota, TLS và audit log |
| ImagePullBackOff / ErrImagePull | Node kéo image | Pod Events, image reference, registry credential, DNS/TLS, kiến trúc image |
| Pod bị admission từ chối | Policy triển khai | Thông báo API server, RBAC, Pod Security, chữ ký/digest và policy |
| Pod Pending | Scheduling | Events, requests/limits, quota, taint/toleration, affinity |
| CreateContainerError | Kubelet/runtime/cấu hình Pod | Kubelet events, mount, security context, runtime logs |
| CrashLoopBackOff | Entry point/ứng dụng lúc chạy | Logs hiện tại và trước đó, exit code, command, env, volume, probe |
| Container Running nhưng Pod NotReady | Readiness/dependency | Readiness probe, endpoint, network, dependency và app logs |
| Workload chạy nhưng có hành vi bất thường | Runtime/host/workload | Runtime alerts, audit, process tree, network flow, file access và node events |

Các trạng thái trên là dấu hiệu định hướng, không phải kết luận nguyên nhân. Ví dụ CrashLoopBackOff cho biết container đã restart nhiều lần theo backoff; cần đọc exit code/logs để biết tiến trình thoát vì cấu hình, ứng dụng hay nguyên nhân khác.

## 12. Các điểm kiểm soát bảo mật xuyên suốt

| Ranh giới | Câu hỏi bảo mật | Bằng chứng nên giữ |
|---|---|---|
| Source → CI | Ai thay đổi code/pipeline? Dependency có tin cậy không? | Commit, review, kết quả SAST/SCA/secret scan |
| CI → image | Builder và đầu vào build có được kiểm soát? | Build ID, builder identity, build parameters, provenance |
| Image → release | Artifact có lỗ hổng/secret không? Có thể kiểm chứng thành phần và nguồn gốc không? | Scan report, SBOM, digest, signature, attestations |
| Release → registry | Ai được push/ghi đè/phân phối? | Audit log, quyền token, tag policy, registry digest |
| Registry → cluster | Có triển khai đúng artifact được duyệt không? | Image digest, pull identity, admission decision |
| Control plane → node | Pod có quyền và tài nguyên phù hợp không? | Manifest revision, RBAC, policy result, scheduling events |
| Runtime → process | Tiến trình được cô lập và giới hạn thế nào? | Effective security context, runtime config, node/kernel version |
| Process → operation | Ứng dụng có hành vi bất thường không? | Logs, metrics, audit, runtime alerts và incident timeline |

Một kiểm soát hiệu quả cần gắn với chủ sở hữu và hành động rõ ràng. Ví dụ: “scan image” chưa đủ cụ thể; cần biết scanner nào, scan digest nào, ngưỡng nào, ai xử lý ngoại lệ, kết quả được lưu ở đâu và cluster có chặn artifact không đạt hay không.

## 13. Tình huống tự kiểm tra

**Tình huống 1.** Pipeline scan my-service:1.2.0 đạt, nhưng sau đó tag này bị ghi đè trước khi cluster pull. Cluster triển khai image mới. Vì sao việc scan trước đó không bảo đảm nội dung chạy đúng?

**Gợi ý đáp án:** Tag có thể thay đổi nội dung được tham chiếu. Cần phát hành theo digest, bảo vệ tag và xác minh chữ ký/provenance theo chính sách.

**Tình huống 2.** Image có chữ ký hợp lệ nhưng Pod yêu cầu privileged: true và mount /var/run của host. Có thể chấp nhận chỉ vì chữ ký hợp lệ không?

**Gợi ý đáp án:** Không. Chữ ký xác minh nguồn/danh tính theo trust policy; admission và runtime security phải đánh giá quyền Pod, host mounts và nhu cầu nghiệp vụ riêng.

**Tình huống 3.** Lệnh kubectl get pods hiển thị Running, nhưng Service không gửi traffic đến Pod. Nên xem gì?

**Gợi ý đáp án:** Readiness probe, EndpointSlice/Service selector, cổng ứng dụng, network policy và logs. Running chỉ phản ánh tiến trình/container đang tồn tại.

**Tình huống 4.** Node không kéo được image private, nhưng developer pull được image trên laptop. Vì sao?

**Gợi ý đáp án:** Danh tính và credential trên laptop không tự được chia sẻ với node/Pod. Kiểm tra imagePullSecrets hoặc cơ chế cấp quyền pull của cluster, cùng DNS/TLS/kết nối registry.

**Tình huống 5.** SBOM của image không liệt kê package bị ảnh hưởng bởi CVE mới. Có thể kết luận workload không bị ảnh hưởng không?

**Gợi ý đáp án:** Chưa thể. Kiểm tra độ bao phủ SBOM, cách package được đóng gói, dependency không được nhận diện, binary vendored và dữ liệu scanner. SBOM là bằng chứng thành phần theo công cụ/thời điểm, không phải bảo đảm tuyệt đối.

## 14. Checklist phát hành từ source đến runtime

Trước khi cho phép workload đi vào hoạt động, đội phát triển và vận hành có thể dùng checklist sau:

- [ ] Source commit và thay đổi pipeline đã được review; dependency có lockfile/nguồn tin cậy.
- [ ] Build runner được cô lập và chỉ có quyền cần thiết; secret không bị nhúng vào image hoặc log.
- [ ] Build context được giới hạn; Dockerfile dùng base image được phê duyệt và giảm package không cần thiết.
- [ ] Ứng dụng chạy non-root nếu tương thích; image cuối không chứa công cụ build/secret không cần thiết.
- [ ] Test, SAST, secret scan, dependency scan và image scan đã chạy theo policy.
- [ ] SBOM và provenance được tạo, liên kết với đúng image digest.
- [ ] Chữ ký được tạo bởi danh tính tin cậy; quy tắc xác minh được xác định.
- [ ] Registry có TLS, quyền push/pull tối thiểu, audit và bảo vệ tag.
- [ ] Deployment tham chiếu digest đã phê duyệt; admission kiểm tra các policy cần thiết.
- [ ] Pod có security context, requests/limits, probes, quyền service account và chính sách mạng phù hợp.
- [ ] Node/runtime được vá và có cấu hình cô lập phù hợp; credential pull được quản lý an toàn.
- [ ] Logs, metrics, audit và runtime monitoring đủ để truy vết container về image digest và CI run.
- [ ] Có quy trình cập nhật, rollback theo digest đã biết và ứng phó khi phát hiện artifact/workload độc hại.

Checklist cần được điều chỉnh theo mức độ quan trọng của workload và nền tảng sử dụng. Nếu một mục không áp dụng, ghi rõ lý do, người phê duyệt và thời hạn xem xét lại.

## 15. Ghi nhớ

Vòng đời từ mã nguồn đến container đang chạy là chuỗi chuyển giao giữa nhiều thành phần:

- **Source và CI** xác định đầu vào, kiểm tra thay đổi và tạo artifact.
- **Builder** biến source/dependency thành image.
- **Scan, SBOM, provenance và chữ ký** cung cấp bằng chứng về thành phần, rủi ro và nguồn gốc artifact.
- **Registry** lưu trữ và phân phối image.
- **Admission và orchestrator** quyết định cấu hình nào được chấp nhận và workload được đặt ở đâu.
- **Kubelet và runtime** tải/chuẩn bị image, thiết lập cô lập và khởi chạy tiến trình.
- **Probe và monitoring** đánh giá khả năng phục vụ, ghi nhận trạng thái và phát hiện hành vi bất thường.

Để bảo vệ container, hãy duy trì liên kết có thể kiểm chứng giữa **commit → build → image digest → release evidence → deployment revision → Pod/container đang chạy**. Khi có sự cố, chuỗi liên kết này giúp xác định artifact nào được tạo từ đâu, ai đã phê duyệt, cluster đã triển khai gì và tiến trình thực tế đang làm gì.
