# Kiểm soát image bên ngoài qua mirror hoặc pull-through cache

## 1. Bối cảnh và mục tiêu

Trong hệ thống container, workload thường sử dụng image từ Docker Hub, GitHub Container Registry, Quay hoặc registry của đối tác. Chỉ một lệnh **docker pull**, **FROM** trong Dockerfile hay manifest Kubernetes **image: docker.io/library/nginx:...** cũng có thể khiến máy build hoặc node production kết nối trực tiếp ra Internet để tải manifest và layer. Việc này tạo ra nhiều thách thức: nguồn cung ứng khó kiểm soát, giới hạn tốc độ tải, gián đoạn mạng, chi phí băng thông, thất thoát thông tin truy cập và thiếu bằng chứng image nào đã được phê duyệt.

**Registry mirror** và **pull-through cache** là hai cơ chế đặt một điểm truy cập nội bộ giữa công cụ container và registry bên ngoài. Chúng có thể giảm lưu lượng đến upstream và tăng khả năng quan sát, đồng thời hỗ trợ tổ chức thiết kế điểm kiểm soát. Tuy nhiên, **có cache không đồng nghĩa image đã an toàn hoặc được phê duyệt**: vẫn phải kiểm tra digest, chữ ký, nguồn gốc, SBOM, lỗ hổng và chính sách triển khai.

Bài học thuộc chương **Bảo vệ registry** của module **DEVSECOPS_CONTAINER_SECURITY**. Nó kết nối việc kiểm soát nguồn image ở giai đoạn build/phân phối với các biện pháp bảo vệ workload khi chạy như hạn chế đặc quyền Linux, quản lý secrets, chính sách Pod/Kubernetes, giám sát runtime và ứng phó sự cố.

**Sau khi học, bạn có thể:**

1. Phân biệt registry mirror, pull-through cache, proxy HTTP thông thường và registry lưu image nội bộ.
2. Thiết kế luồng kiểm soát image từ upstream tới builder/node: định tuyến, quyền, TLS, cache và policy gate.
3. Triển khai lab một Docker Distribution registry ở chế độ pull-through cache cho image Docker Hub công khai.
4. Cấu hình Docker Engine, BuildKit và containerd theo đặc điểm từng runtime, hiểu khi nào có fallback.
5. Ghim digest, kiểm tra chữ ký/attestation và phân tách cache với kho image đã phê duyệt.
6. Vận hành cache: metrics, timeout, tag thay đổi, quyền truy cập, dung lượng, sự cố và rollback.

### Một tình huống thực tế

Một đội DevOps có 50 runner CI và nhiều node Kubernetes, đều tải base image công khai từ Docker Hub. Mỗi khi pipeline chạy hoặc node mở rộng, các máy gửi yêu cầu ra ngoài. Team muốn tập trung tải qua **mirror.corp.example**, giảm lỗi rate limit, ghi nhận nguồn image, không để node production tải các image chưa được cho phép.

Bước đầu hợp lý là có **pull-through cache** cho nhu cầu hiệu năng, sau đó đặt **điểm phê duyệt image** và chính sách chặn đường truy cập ngoài. Nếu chỉ thêm một mirror mà vẫn cho phép fallback trực tiếp tới Docker Hub, mục tiêu “chỉ dùng nguồn đã kiểm soát” có thể chưa đạt.

## 2. Các khái niệm cần phân biệt

| Khái niệm | Cách hoạt động | Trường hợp sử dụng | Giới hạn cần hiểu |
| --- | --- | --- | --- |
| **Registry mirror** | Registry endpoint thay thế mà client/container runtime có thể ưu tiên khi tải | Tăng tốc, định tuyến qua hạ tầng gần node | Một số client có thể fallback sang upstream |
| **Pull-through cache** | Registry proxy tải artifact từ upstream khi cache miss và giữ lại để phục vụ các lần sau | Giảm tải upstream, tăng cache hit, quan sát lưu lượng | Cache miss vẫn cần upstream; không tự phê duyệt nội dung |
| **Registry nội bộ (hosted)** | Lưu image do tổ chức push/import hoặc build; có namespace và RBAC riêng | Lưu image release và artifact được phê duyệt | Không tự động tải mọi image ngoài |
| **Proxy HTTP/HTTPS** | Chuyển tiếp request mạng, có thể không hiểu OCI manifest/layer | Kiểm soát egress chung | Không mặc nhiên cung cấp cache/semantics của OCI registry |
| **Danh sách image phê duyệt** | Tập digest/reference đã qua kiểm tra chính sách | Chặn image chưa review tại CI/Kubernetes | Cần quy trình cập nhật, thu hồi và thực thi ở nhiều điểm |

**Mirror là khái niệm về định tuyến; pull-through cache là hành vi lưu trữ nội dung khi proxy tới upstream.** Một dịch vụ có thể vừa là mirror được cấu hình trong runtime, vừa hoạt động như pull-through cache phía server.

Một image có tên **docker.io/library/alpine:3.21** gồm registry, repository và tag. Tag có thể thay đổi theo thời gian. Digest **sha256:...** là định danh theo nội dung của manifest, phù hợp hơn để khóa bản phát hành, truy vết kết quả scan và kiểm chứng nguồn gốc.

### Luồng cache hit/miss

~~~mermaid
sequenceDiagram
    participant N as Builder hoặc Kubernetes node
    participant M as Mirror / pull-through cache nội bộ
    participant U as Registry upstream
    participant S as Hệ thống kiểm tra policy
    N->>M: Yêu cầu manifest + layer
    alt Cache miss
        M->>U: Kết nối upstream qua egress được cấp
        U-->>M: Manifest / blob
        M->>M: Xác minh digest theo giao thức và lưu cache
    else Cache hit
        M->>M: Tra cứu artifact đã lưu
    end
    M-->>N: Trả manifest / layer
    N->>S: Kiểm tra digest / chữ ký / policy
    S-->>N: Cho phép hoặc chặn
~~~

Đây là mô hình khái niệm. Thứ tự policy có thể nằm ở CI trước khi publish image, admission khi tạo Pod, hoặc trước khi container runtime kéo image. Trường hợp nào cũng cần phân biệt **cache dữ liệu** với **quyết định tin cậy**.

## 3. Threat model: mirror giải quyết được gì và chưa giải quyết gì?

### 3.1. Các mối đe dọa đáng quan tâm

- **Dependency confusion / image không rõ nguồn:** Dockerfile hoặc manifest tham chiếu sai namespace, image giả mạo hoặc tag ngoài quy trình.
- **Tag mutable:** Image cùng tag ngày hôm nay có thể khác digest ngày mai; cache có thể tái kiểm tra tag, thay đổi theo upstream và chính sách TTL.
- **Image độc hại hoặc có CVE:** Cache lưu image hợp lệ về mặt giao thức nhưng chứa mã độc/lỗ hổng.
- **Bypass:** Runtime bỏ qua mirror hoặc tự chuyển sang upstream khi mirror lỗi, đi ngược quy tắc kiểm soát.
- **Rò rỉ credential:** Cấu hình proxy lưu token upstream hoặc mirror trả artifact riêng tư cho người không có quyền.
- **TLS/MITM:** Client kết nối mirror bằng HTTP hoặc tin CA không được kiểm soát; dữ liệu và định danh có thể bị đánh tráo.
- **Cache poisoning/tampering:** Storage của mirror bị sửa hoặc registry thiếu kiểm soát quyền ghi, gây sai lệch nội dung hoặc metadata.
- **Thiếu tính sẵn sàng:** Mirror trở thành điểm lỗi tập trung; khi upstream mất kết nối, cache miss vẫn thất bại.
- **Thiếu truy vết:** Không ghi lại digest thực tế, nguồn upstream, builder/node và thời điểm policy được kiểm tra.

### 3.2. Biện pháp tương ứng

| Mối lo | Kiểm soát chính | Mirror/cache hỗ trợ ở đâu? |
| --- | --- | --- |
| Lưu lượng và rate limit | Pull-through cache, quota, sizing, backoff | Có thể giảm request/layer trùng lặp |
| Chỉ dùng nguồn cho phép | Allowlist registry/repository/digest, CI và admission policy, egress policy | Tạo điểm truy cập tập trung, không đủ nếu có bypass |
| Toàn vẹn artifact | Digest và xác minh signature/attestation | Giao thức OCI dùng digest; vẫn cần trust policy riêng |
| Image chứa CVE | Quét image/SBOM, SLA vá, chặn digest vi phạm | Cung cấp vị trí để kết hợp scan/quarantine |
| Lộ thông tin xác thực | RBAC, token ngắn hạn, vault, TLS, không chia sẻ credential upstream | Mirror phải bảo vệ credential server-side |
| Mirror mất kết nối | HA, cache warming, monitoring, phương án suy giảm | Cache hit có thể hữu ích nhưng không đảm bảo offline cho tag mới |
| Khó điều tra sự cố | Audit log, mapping source→digest→policy→deployment | Tập trung log và metadata |

**Kết luận vận hành:** Chỉ cài mirror thường chưa đáp ứng yêu cầu “workload phải sử dụng image được phê duyệt”. Muốn đảm bảo cần thêm chính sách reference/digest, xác minh artifact và chặn đường egress trực tiếp tới upstream tại cấp mạng, proxy hoặc nền tảng.

## 4. Kiến trúc tham chiếu cho doanh nghiệp

~~~mermaid
flowchart LR
    subgraph Internal["Mạng nội bộ / cluster"]
        CI["CI builder"] --> M["Mirror/Pull-through cache<br/>TLS + auth + logs"]
        NODE["Kubernetes node / CRI"] --> M
        M --> SCAN["Scan, signature, SBOM,<br/>policy decision"]
        SCAN --> A["Registry release<br/>image đã phê duyệt"]
        NODE --> A
    end
    M --> FW["Egress gateway<br/>allowlist upstream"]
    FW --> U["Registry upstream"]
    P["Admission / deploy policy"] --> NODE
    P --> A
~~~

Mô hình gồm hai loại kho lưu:

1. **Mirror/cache phục vụ tải từ bên ngoài:** Chỉ cho dịch vụ cache được phép kết nối upstream; cache có thể giữ artifact chưa được review.
2. **Registry release/approved phục vụ production:** Chứa các digest đã được kiểm tra policy, chữ ký và SBOM. Node production ưu tiên kéo ở kho này theo image reference nội bộ.

Trong một số sản phẩm registry, hai chức năng có thể cùng chạy trong một hệ thống nhưng ở project/namespace có chính sách khác nhau. Không dựa vào tên "mirror" để mặc định rằng mọi artifact đã được phê duyệt.

**Luồng chuẩn đề xuất:**

1. Developer khai báo base image và version có chủ đích, tốt nhất khóa digest.
2. CI tải qua mirror/cache nội bộ có TLS và audit.
3. CI xác minh nguồn/digest, chạy scan lỗ hổng, kiểm tra signature/provenance và tạo hoặc kiểm tra SBOM.
4. Artifact đạt policy được *promote* hoặc sao chép theo digest tới registry release.
5. Manifest Kubernetes sử dụng digest trong registry đã được phê duyệt; admission controller kiểm tra registry và thuộc tính tin cậy.
6. Node kéo image qua kết nối nội bộ; runtime security tiếp tục áp dụng sau khi image chạy.

## 5. Cách registry định danh image và tác động của cache

Xét ba cách tham chiếu:

~~~text
alpine:3.21
docker.io/library/alpine:3.21
registry.corp.example/approved/alpine@sha256:<DIGEST>
~~~

Hai dòng đầu có thể dẫn tới cùng repository upstream nếu Docker dùng Docker Hub mặc định; nhưng **tag** có thể thay đổi. Dòng thứ ba chỉ image trong registry nội bộ theo **digest**. Chuỗi **<DIGEST>** là placeholder và phải thay bằng digest thật của manifest tương ứng.

### Digest và platform

Một image đa kiến trúc có thể dùng **image index/manifest list** trỏ tới nhiều manifest cho **linux/amd64**, **linux/arm64**, v.v. Khi pin digest, cần phân biệt digest của index với digest của manifest theo platform. Một lần scan chỉ một kiến trúc chưa chắc bảo vệ mọi node khác kiến trúc.

~~~bash
# Xem manifest hoặc index để xác định platform/digest.
docker buildx imagetools inspect docker.io/library/alpine:3.21

# Tham chiếu theo digest đã phê duyệt, thay DIGEST thật.
docker pull docker.io/library/alpine@sha256:<DIGEST>
~~~

Trong shell, ký hiệu **<DIGEST>** là ký hiệu tài liệu, không phải cú pháp lệnh hợp lệ nếu giữ nguyên; khi chạy phải thay toàn bộ phần placeholder, không để dấu ngoặc nhọn/góc.

**Image đã được cache không phải image bất biến chỉ vì từng được tải.** Tag upstream có thể đổi; pull-through cache có thể tái xác thực manifest theo thời gian. Với release cần tính tái lập, nên pin digest và lưu bằng chứng kiểm tra đi kèm digest đó.

## 6. Triển khai lab pull-through cache cho Docker Hub

Lab dùng Docker Distribution Registry ở chế độ **proxy**, cache các image công khai từ Docker Hub. Nó tập trung vào cơ chế tải và lưu trữ; **không** yêu cầu credential thật. Các dịch vụ registry khác (ví dụ Harbor Proxy Cache) có cấu hình riêng và phải đánh giá compatibility cho upstream tương ứng.

**Yêu cầu:** Docker Engine, Docker Compose v2, quyền chạy container và kết nối Internet tới Docker Hub. Lab thực hiện trên máy cá nhân/runner test, không trên node production. Cổng chỉ bind **127.0.0.1:5000**; chỉ dùng HTTP loopback để tránh phải tạo chứng chỉ trong lab. Môi trường thật bắt buộc dùng HTTPS với chứng chỉ tin cậy và phân quyền.

### 6.1. Tạo cấu hình proxy cho Distribution

Trong thư mục lab riêng, tạo file **registry-config.yml**:

~~~yaml
version: 0.1
log:
  level: info
storage:
  filesystem:
    rootdirectory: /var/lib/registry
http:
  addr: :5000
proxy:
  remoteurl: https://registry-1.docker.io
~~~

Giải thích:

- **storage.filesystem** lưu cache vào volume của registry; không dùng filesystem container tạm cho dữ liệu cần tồn tại.
- **proxy.remoteurl** chọn upstream Docker Hub registry endpoint.
- Cấu hình này **không** thêm account upstream; chỉ thực hành với image public.
- Dữ liệu trong cache có thể tiếp tục tồn tại trên volume sau khi container dừng.
- Không cấu hình TLS trong container lab vì cổng chỉ phục vụ loopback. Triển khai thật cần TLS từ client đến mirror (trực tiếp hoặc reverse proxy), xác thực/ủy quyền và bảo vệ storage.

Docker Distribution pull-through cache chủ yếu được thiết kế cho Docker Hub; muốn proxy registry khác, phải kiểm tra sản phẩm, phiên bản, cơ chế token và hỗ trợ endpoint trước khi áp dụng. Không giả định cứ thay URL upstream là mọi sản phẩm OCI tương thích.

### 6.2. Chạy registry bằng Docker Compose

Tạo file **compose.yml** trong cùng thư mục:

~~~yaml
services:
  mirror:
    image: registry:2
    container_name: mirror-lab-008
    ports:
      - "127.0.0.1:5000:5000"
    volumes:
      - ./registry-config.yml:/etc/docker/registry/config.yml:ro
      - mirror-data:/var/lib/registry

volumes:
  mirror-data:
~~~

Khởi động và kiểm tra cổng Registry API:

~~~bash
docker compose up -d
docker compose ps

# Registry V2 API trả mã thành công khi endpoint khả dụng.
curl -i http://127.0.0.1:5000/v2/
~~~

Kết quả thông thường là **HTTP 200** và body rỗng hoặc **{}**. Nếu cổng đã được ứng dụng khác dùng, đổi cổng ở cả Compose và câu lệnh kiểm tra. Không mở cổng HTTP lab ra Internet.

### 6.3. Pull image qua cache

Image Docker Hub chính thức cần namespace **library/** khi truy cập API registry đầy đủ:

~~~bash
# Lần 1: mirror có thể phải tải manifest/layer từ Docker Hub.
docker pull 127.0.0.1:5000/library/alpine:3.21

# Xem image và digest được client ghi nhận.
docker image inspect 127.0.0.1:5000/library/alpine:3.21 \
  --format '{{json .RepoDigests}}'

# Gỡ tag/image local test để lần pull sau phải trao đổi với registry.
docker image rm 127.0.0.1:5000/library/alpine:3.21

# Lần 2: dữ liệu đã cache có thể được phục vụ từ mirror.
docker pull 127.0.0.1:5000/library/alpine:3.21

# Theo dõi request và lỗi ở dịch vụ mirror.
docker compose logs --tail=100 mirror
~~~

**Quan sát cần ghi:** Số lần pull, thời gian, các request từ mirror đến upstream (nếu log/metrics thể hiện), digest manifest được trả về và độ trễ. Việc pull lần hai nhanh hơn không tự chứng minh cache hit: Docker Engine và network cũng có cache riêng. Nếu muốn đo chính xác cache hit/miss, cần metrics/log của registry cùng thống kê lưu trữ, không chỉ thời gian chạy lệnh.

Với tag, mirror có thể kiểm tra lại trạng thái upstream để phát hiện cập nhật, nên ngay cả khi layer đã được cache vẫn có request metadata ra ngoài. Vì vậy **cache ấm không đồng nghĩa hệ thống sẽ pull được hoàn toàn offline**.

### 6.4. Thử đường truy cập trực tiếp tới mirror

Trong lab, reference **127.0.0.1:5000/library/alpine:3.21** buộc Docker client gọi mirror. Kiểm tra phản ứng khi mirror dừng:

~~~bash
docker compose stop mirror

# Lệnh sau cần kết nối mirror; được kỳ vọng báo lỗi kết nối.
docker pull 127.0.0.1:5000/library/alpine:3.21

# Khởi động lại sau negative test.
docker compose start mirror
~~~

**Chú ý:** Phép thử này chứng minh cách dùng *reference trực tiếp*, không chứng minh rằng cấu hình **registry-mirrors** của Docker Engine hoặc containerd không thể tự fallback sang upstream. Fail-closed phải được xác minh riêng bằng thử nghiệm egress và policy của runtime.

### 6.5. Thu hồi tài nguyên lab

~~~bash
# Dừng container registry và gỡ network compose.
docker compose down

# Nếu chủ ý xóa cache lab: CHỈ dùng trong thư mục lab đã xác nhận owner.
docker compose down --volumes

# Nếu image chỉ phục vụ lab và không còn cần:
docker image rm 127.0.0.1:5000/library/alpine:3.21
~~~

Không dùng **docker compose down --volumes** cho registry đang phục vụ người khác: thao tác này xóa named volume cache của project. Việc xóa image local không thu hồi artifact đã tải hoặc cached ở registry khác. Ghi lại tên volume và dự án trước khi dọn.

## 7. Cấu hình Docker Engine sử dụng mirror

Mô hình dùng đường dẫn trực tiếp yêu cầu mọi Dockerfile và lệnh pull đổi reference. Docker Engine cũng hỗ trợ **registry-mirrors** ở cấp daemon, chủ yếu cho các lần pull từ Docker Hub.

Ví dụ cấu hình trên một daemon Linux:

~~~json
{
  "registry-mirrors": [
    "https://mirror.corp.example"
  ]
}
~~~

Thông thường file thuộc **/etc/docker/daemon.json** trên Linux; Docker Desktop quản lý Docker Engine settings qua giao diện riêng. Sau khi cập nhật cấu hình cần áp dụng/restart daemon theo quy trình của môi trường và kiểm tra:

~~~bash
docker info
docker pull docker.io/library/alpine:3.21
~~~

**Lưu ý quan trọng:**

- **registry-mirrors** do daemon dùng, không phải một quy tắc Kubernetes admission hay một firewall.
- Cấu hình mirror của Docker Engine chủ yếu áp dụng Docker Hub, không mặc nhiên rewrite mọi registry khác.
- Tùy client/runtime, mirror lỗi có thể khiến pull thử endpoint upstream; chỉ đổi cấu hình mirror chưa đủ để bảo đảm mọi image đều đi qua mirror.
- Dùng **HTTPS** và certificate chain được node tin cậy; không bật **insecure-registries** cho mirror production chỉ để vượt lỗi TLS.
- **docker info** giúp xem cấu hình mirror được daemon nhận; để chứng minh thực sự không bypass cần kiểm tra network egress và log của mirror.

**Cấu hình bảo mật mạnh hơn:** Định tuyến image đã duyệt bằng reference nội bộ và kiểm soát outbound DNS/network từ node; chỉ service cache/registry được phép kết nối upstream. Nếu mirror không khả dụng, yêu cầu production ưu tiên fail-closed thay vì tự lùi về nguồn Internet không kiểm soát.

## 8. BuildKit/Buildx có builder riêng

Một lỗi thường gặp: Docker daemon đã có mirror nhưng **docker buildx build** vẫn tải base image từ upstream. Nguyên nhân có thể là builder sử dụng driver **docker-container** hoặc remote BuildKit với cấu hình registry riêng.

Ví dụ tạo file **buildkitd.toml** cho BuildKit builder:

~~~toml
[registry."docker.io"]
  mirrors = ["mirror.corp.example"]
~~~

Tạo builder với cấu hình vừa định nghĩa:

~~~bash
docker buildx create \
  --name secure-buildkit \
  --driver docker-container \
  --buildkitd-config ./buildkitd.toml

docker buildx inspect --builder secure-buildkit --bootstrap

docker buildx build \
  --builder secure-buildkit \
  --progress=plain \
  -t app:build \
  .
~~~

Khi dùng Dockerfile:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM docker.io/library/alpine:3.21
CMD ["echo", "hello from mirror-aware builder"]
~~~

Builder cần tin CA của mirror theo cấu hình BuildKit/node; file **buildkitd.toml** nói trên minh họa định tuyến, không tự cài chứng chỉ hay cấp credential. Docker Buildx có cơ chế bổ sung chứng chỉ trong cấu hình builder tùy driver và phiên bản; thiết lập TLS phải được kiểm tra thực tế.

**Điểm cần thử:** Builder sử dụng đúng mirror không? Khi chặn đường egress trực tiếp tới Docker Hub, cache miss sẽ thành công qua mirror và thất bại có kiểm soát khi mirror không hoạt động? Log backend nào chứng minh request đi qua mirror? Nếu tổ chức yêu cầu production image được phê duyệt, kết quả build vẫn phải scan/sign và promote tới registry release.

Không xóa hoặc sửa builder của nhóm khác để thử nghiệm. Builder trong ví dụ chỉ nên tạo trên môi trường lab/CI riêng và gỡ bằng **docker buildx rm secure-buildkit** sau khi không còn được sử dụng.

## 9. Containerd và Kubernetes: mirror ở cấp node

Kubernetes **imagePullSecrets** giải quyết xác thực tới registry theo image reference, không tự biến tất cả request thành request qua mirror. Việc chọn mirror tùy container runtime trên từng node. Cluster dùng containerd cần cấu hình resolver của containerd/CRI và kiểm tra phiên bản.

Một mẫu cấu hình **hosts.toml** cho namespace **docker.io**:

~~~toml
# Thư mục ví dụ: /etc/containerd/certs.d/docker.io/hosts.toml
server = "https://registry-1.docker.io"

[host."https://mirror.corp.example"]
  capabilities = ["pull", "resolve"]
~~~

Ý nghĩa:

- **docker.io** là namespace registry được runtime nhận từ image reference.
- Mirror được cho phép phục vụ **pull** và **resolve** (manifest/tag). Không cấp **push** cho mirror chỉ đọc.
- Trường **server** trỏ upstream; ở mẫu này containerd có thể dùng upstream nếu mirror không dùng được. Đây là cấu hình **ưu tiên mirror**, không phải fail-closed.
- Nơi đặt **hosts.toml**, cách bật **config_path** và cấu trúc plugin CRI thay đổi theo phiên bản containerd; cần đọc cấu hình node/runtime hiện dùng và áp dụng qua quản trị node/cluster. Không giả định chép file là đủ cho mọi bản phát hành.
- Mirror phải có TLS hợp lệ và network/DNS ổn định từ từng node. Nếu CA riêng của tổ chức, cài trust chain theo cơ chế của runtime và hệ điều hành.

**Thử trên node test, không trên production trước:** Cấu hình được áp dụng lên mọi node trong node pool dự kiến, khởi động lại runtime khi cần theo tài liệu phiên bản, pull image mới bằng cơ chế CRI (ví dụ **crictl pull**) và đối chiếu mirror log. Sau đó mô phỏng mirror lỗi và xem có fallback upstream hay không. Phải có đường rollback cấu hình node.

### Hai mô hình cho production Kubernetes

**A. Transparent mirror:** Manifest vẫn ghi **docker.io/...**, runtime ưu tiên mirror. Thuận tiện với workload cũ, nhưng admission controller chỉ nhìn reference upstream; cần chính sách network và runtime để đảm bảo mirror không bị bypass.

**B. Explicit internal registry:** Manifest dùng **registry.corp.example/approved/app@sha256:...**. Admission policy có thể giới hạn registry/prefix/digest rõ hơn, dễ kiểm soát provenance và release. CI chịu trách nhiệm import/promote image từ nguồn ngoài, scan/SBOM/sign trước khi đưa vào namespace được phép.

Mô hình B phù hợp hơn khi cần một ranh giới tin cậy nghiêm ngặt. Mô hình A hữu ích để tập trung cache/egress, nhưng không nên bị nhầm với chính sách phê duyệt image.

## 10. Biến cache thành một phần của chính sách image

### 10.1. Danh sách nguồn được phép

Tổ chức nên quản lý một danh sách bao gồm:

- Registry upstream được phép dùng và đường egress của dịch vụ cache.
- Repository hoặc namespace được phép (ví dụ **docker.io/library/alpine**, không mở toàn bộ public registry nếu yêu cầu chặt).
- Digest đã review; owner và lý do sử dụng.
- Ngày scan, kết quả CVE, ngoại lệ có thời hạn, trạng thái hết hỗ trợ.
- Chữ ký/attestation của đơn vị cung cấp hoặc của pipeline nội bộ.
- Liên kết tới SBOM và image đã promote theo digest.

**Ví dụ policy ở mức thiết kế:**

~~~yaml
# Minh họa cấu trúc nội bộ; không phải file policy chạy trực tiếp cho một admission controller.
approvedImages:
  - repository: registry.corp.example/approved/alpine
    digest: sha256:REPLACE_WITH_VERIFIED_DIGEST
    platforms: ["linux/amd64", "linux/arm64"]
    status: approved
    owner: platform-security
    requireSignature: true
    requireSBOM: true
~~~

Dùng controller thực tế như Kyverno/Gatekeeper hoặc công cụ của tổ chức cần chuyển ví dụ này sang schema/rule cụ thể và kiểm thử admission. Không coi đây là manifest Kubernetes hợp lệ.

### 10.2. CI/CD: xác minh rồi promote

Một pipeline điển hình:

~~~mermaid
flowchart TD
    A["Định nghĩa nguồn upstream và version"] --> B["Pull qua mirror nội bộ"]
    B --> C["Resolve manifest và digest"]
    C --> D["Signature/provenance verification"]
    D --> E["SBOM + vulnerability scan + policy"]
    E -->|PASS| F["Copy/promote theo digest vào registry approved"]
    E -->|FAIL| X["Quarantine/block, tạo ticket"]
    F --> G["Ký hoặc lưu bằng chứng release"]
    G --> H["Deploy bằng digest + admission"]
~~~

Các công cụ có thể gồm **skopeo**, **crane**, **oras**, scanner và công cụ xác minh chữ ký như **cosign**; lệnh cụ thể phụ thuộc registry/credential/sigstore và chính sách tin cậy. Ví dụ cú pháp kiểm tra digest bằng Docker Buildx:

~~~bash
docker buildx imagetools inspect docker.io/library/nginx:1.27
~~~

Khi dùng công cụ sao chép manifest đa nền tảng giữa registry, cần bảo toàn index, từng manifest và các artifact đi kèm (signature/SBOM/attestation). Không mặc định **docker tag; docker push** bảo toàn đầy đủ manifest đa kiến trúc và mọi referrer. So sánh digest trước và sau theo đối tượng thực sự được promote, và xác minh lại signature nếu việc sao chép làm thay đổi manifest/digest.

### 10.3. Tags, pull policy và admission

- Dùng tag cố định theo semver có kiểm soát dễ đọc hơn **latest**, nhưng tag vẫn có thể bị cập nhật.
- Dùng **@sha256:digest** để ràng buộc artifact, kiểm tra platform phù hợp.
- **imagePullPolicy: Always** yêu cầu runtime kiểm tra registry khi tạo container, nhưng **không** bảo đảm image đáng tin cậy hay tag không đổi.
- Policy cho phép registry hostname phải cân nhắc transparent mirror: reference có thể vẫn là **docker.io**, dù thực tế request đi qua mirror.
- Kiểm tra chữ ký yêu cầu trust root, identity/issuer hoặc khóa công khai được quản lý, không chỉ “có chữ ký bất kỳ”.

## 11. Bảo mật chính dịch vụ mirror/cache

Mirror là điểm tập trung lưu trữ và lưu lượng; nếu bị chiếm quyền nó có thể phát tán artifact sai hoặc làm lộ nguồn dữ liệu nội bộ.

### 11.1. Quyền truy cập và credential

- **Client→mirror:** TLS, xác thực nếu nội dung không công khai, quyền read-only đối với consumer, phân quyền thao tác quản trị/xóa.
- **Mirror→upstream:** Egress chỉ tới domain/endpoint được phép. Nếu upstream cần credential, lưu trong secret manager, cấp quyền tối thiểu, xoay vòng và không viết plaintext vào Git/manifest.
- **CI và node:** Token pull riêng theo môi trường, giảm quyền; node production không nên có quyền push lên cache/release.
- **Kho riêng tư:** Không cache rồi phân phối cho mọi client chỉ vì proxy upstream đã xác thực bằng một tài khoản tập trung. Cần đảm bảo từng client chỉ nhìn nội dung được phép; cân nhắc tách project/cache cho các tenant hoặc dùng registry có RBAC phù hợp.
- **Audit:** Ghi repository, digest, status, latency, account/identity, source IP, cache hit/miss khi backend hỗ trợ; tránh ghi token, Authorization header hoặc bí mật vào log.

### 11.2. Mạng và TLS

- Đặt mirror trong mạng nội bộ với TLS chứng chỉ hợp lệ; bảo vệ private key máy chủ và CA chain.
- Giới hạn inbound chỉ từ node/runner có nhu cầu; chỉ mở outbound của mirror tới upstream đã phê duyệt.
- Triển khai DNS/egress policy để các node production không thể bypass mirror và đi trực tiếp tới public registry.
- Xác định có/không chấp nhận fallback. Với yêu cầu compliance nghiêm, fail-closed thường phù hợp hơn; nhưng cần HA và playbook sự cố để tránh outage.
- Không tắt xác minh TLS, bỏ qua hostname, hoặc cấu hình **insecure-registries** trên production như phương án sửa nhanh.
- Cân nhắc mTLS hoặc identity-aware proxy nếu nhiều môi trường/tenant và mức độ nhạy cảm yêu cầu.

### 11.3. Storage, tính sẵn sàng và toàn vẹn

- Bảo vệ backend storage của cache: encryption at rest nếu yêu cầu, ACL, hạn quyền xóa, backup và kiểm soát thay đổi cấu hình.
- Giám sát capacity, GC, log, lỗi upstream, thời gian resolve manifest và độ trễ tải layer.
- Thiết kế HA phù hợp sản phẩm registry: không tự chạy nhiều instance cùng ghi vào một filesystem chưa hỗ trợ đồng bộ.
- Hệ thống cần phân biệt blob/manifest cache với dữ liệu release đã được phê duyệt; không dọn cache bằng xóa toàn bộ registry release.
- Có kế hoạch nâng cấp, kiểm tra compatibility Registry HTTP API v2/OCI artifact/referrers và từng upstream.

## 12. Kỹ thuật kiểm chứng mirror không bị bypass

Một mirror “có hoạt động” chưa đủ. Cần cả test điều hướng, kiểm tra bảo mật và test thất bại.

| Kịch bản | Cách kiểm tra | Điều kiện đạt |
| --- | --- | --- |
| Cache miss | Pull digest chưa có cache từ môi trường test | Mirror kết nối upstream được phép, lưu/trả manifest và layer hợp lệ |
| Cache hit | Pull lặp lại qua mirror | Dữ liệu có thể được tái sử dụng; metrics/log hỗ trợ quan sát |
| DNS/TLS | Kiểm tra chứng chỉ và host từ runner/node | Chứng chỉ hợp lệ, không vô hiệu hóa TLS |
| Bypass upstream | Chặn egress trực tiếp từ một node test, vẫn cho mirror egress | Node chỉ pull qua đường hợp lệ; không có request trực tiếp upstream |
| Mirror outage | Dừng mirror trong test có kiểm soát | Phản ứng theo chính sách: fail-closed hoặc fallback được ghi nhận |
| Tag thay đổi | Dùng repository test với tag mutable | Phát hiện digest mới và chạy lại policy gate |
| Digest bị chặn | Tạo record digest vi phạm trong policy test | CI/admission từ chối, dù blob có sẵn trong cache |
| Multi-platform | Pull ở node amd64 và arm64 | Đúng index/manifest, policy áp dụng cho cả hai |
| Credential | Dùng identity thiếu quyền | Mirror/release registry từ chối truy cập; log không lộ token |
| Cache quá hạn | Giả lập TTL/GC theo môi trường lab | Có thể quan sát cache miss và phục hồi an toàn |

**Không dùng firewall của cluster production cho thử nghiệm đột ngột.** Chọn namespace/node lab, môi trường staging hoặc quy trình change đã được duyệt; ghi kết quả với ảnh hưởng mạng thực tế.

### Quy trình kiểm chứng không bypass

1. Ghi tên image/reference trên Dockerfile hoặc Pod manifest và xác định runtime/driver thực sự dùng.
2. Xác nhận client/node sử dụng DNS/TLS endpoint nội bộ.
3. Theo dõi access log/metrics mirror trong lúc pull image *chưa có cache*.
4. Theo dõi network egress trên node hoặc egress gateway: node không được kết nối trực tiếp upstream nếu policy yêu cầu.
5. Tạm làm mirror không khả dụng trong staging và kiểm tra runtime có tự fallback.
6. Kiểm tra admission/policy có chặn digest không hợp lệ kể cả khi mirror đã cache blob.
7. Ghi lại kết quả PASS/FAIL, cấu hình, thời điểm, owner và kế hoạch sửa lỗi.

Nếu chỉ kiểm tra **docker info** có dòng Registry Mirrors, chưa thể kết luận mọi builder và mọi node Kubernetes đã được bảo vệ.

## 13. Xử lý sự cố thường gặp

| Hiện tượng | Nguyên nhân có thể | Hướng kiểm tra |
| --- | --- | --- |
| Docker pull vẫn chạm Docker Hub | Mirror chỉ cấu hình trên daemon khác, builder riêng, fallback hoặc image không thuộc Docker Hub | Xem daemon/BuildKit driver, endpoint, egress và mirror log |
| Pull báo **x509: certificate signed by unknown authority** | CA của mirror chưa được trust | Cài CA theo đúng daemon/runtime; kiểm tra chain/hostname |
| Mirror trả **401 Unauthorized** | Thiếu token/credential phía client hoặc upstream; RBAC không phù hợp | Kiểm tra auth flow và quyền; không in token trong log |
| Mirror trả **429 Too Many Requests** | Upstream rate limit hoặc mirror không có cache nóng | Quan sát log upstream/quota, giảm request, cân nhắc pre-warming theo policy |
| Pull tag nhưng digest khác lần trước | Tag mutable, cache tái kiểm tra upstream, mirror khác nhau | Pin digest và kiểm tra manifest/source |
| Image đa kiến trúc lỗi trên một node | Chỉ có artifact một platform, copy thiếu image index | Kiểm tra manifest index và mọi platform, dùng công cụ copy phù hợp |
| Cache ấm nhưng offline pull lỗi | Manifest tag cần revalidate, thiếu blob/platform, cache bị GC | Kiểm tra digest, TTL, đầy đủ artifact và chiến lược offline riêng |
| Disk mirror đầy | Cache growth/retention không phù hợp, blob không được GC | Kiểm kê storage, triển khai GC/retention theo sản phẩm |
| Image scan PASS nhưng deploy bị chặn | Policy trust khác, digest đã đổi, signature không khớp | Đối chiếu digest, thời điểm scan, issuer/identity |
| Node pull sai registry | hosts.toml/CRI config không được nạp trên mọi node | Kiểm tra config_path, runtime version và rolling update |

**Chẩn đoán theo lớp:** client/daemon → DNS/TLS → mirror auth → cache storage → upstream auth/egress → manifest/platform → policy/scanner. Tránh tắt TLS hoặc mở hết outbound khi chưa xác định lớp lỗi.

## 14. Ứng phó khi phát hiện image độc hại đã được cache

Nếu một digest độc hại hoặc có lỗ hổng nghiêm trọng xuất hiện trong mirror, đừng coi việc xóa cache là đủ. Các node có thể đã pull và chạy image đó.

1. **Khoanh vùng:** Xác định image reference và digest thật, manifest/index/platform liên quan, thời điểm cache lấy về, builder/CI job và pod/node đã sử dụng.
2. **Ngăn phân phối tiếp:** Chặn digest/repository trong policy, quarantine image ở registry và hạn quyền truy cập upstream nếu cần.
3. **Đánh giá workload:** Kiểm tra deployment, imageID trên Pod/container runtime; xác định nơi đang chạy digest đáng ngờ.
4. **Thay thế artifact:** Build/promote image đã vá, có SBOM, chữ ký và policy PASS; rollout theo quy trình.
5. **Dọn bản sao:** Xử lý blob/tag/cache local và remote theo cơ chế registry, GC, backup, TTL; cân nhắc image còn tồn tại trong node cache và các hệ thống khác.
6. **Kiểm tra runtime:** Rà soát sự kiện bất thường, quyền service account, secret đã tiếp xúc, hành vi mạng, log và dấu hiệu bị khai thác.
7. **Học từ sự cố:** Cập nhật allowlist digest, rule scan, chính sách tag, thời gian tái xác minh và kịch bản kiểm thử bypass.

**Minh họa:** Một image **nginx:1.27** được cache tuần trước, sau đó upstream tag đổi. Một build mới nhận digest khác khi dùng tag. Nếu pipeline chỉ so khớp tên tag và không kiểm tra digest/chữ ký, kết quả build có thể thay đổi âm thầm. Quy trình đúng là pin digest đã duyệt, quét lại và chỉ promote artifact đáp ứng policy.

## 15. Bài thực hành tổng hợp cho nhóm platform security

**Đề bài:** Một cluster Kubernetes và các runner CI đang kéo trực tiếp image **docker.io/library/alpine** và **docker.io/library/nginx**. Công ty muốn tập trung lưu lượng ra ngoài, giới hạn registry cho production và có bằng chứng đảm bảo image release đã qua kiểm tra.

Hãy thực hiện tại môi trường lab/staging:

1. **Vẽ luồng hiện tại:** Ai kéo image, tại đâu, bằng runtime nào, đường egress nào và credential nào được dùng?
2. **Dựng cache:** Dùng Docker Distribution lab trong mục 6; chứng minh pull thông qua **127.0.0.1:5000/library/alpine:3.21** và quan sát log.
3. **Định tuyến builder:** Viết **buildkitd.toml** cho builder Docker-container thử nghiệm; chứng minh **FROM docker.io/library/alpine:3.21** sử dụng mirror dự kiến.
4. **Thiết kế kiểm soát Kubernetes:** Mô tả transparent mirror ở containerd và explicit approved registry. Chọn giải pháp production theo yêu cầu fail-closed.
5. **Ghim nội dung:** Lấy digest thực tế của image đa kiến trúc, ghi lại nền tảng, giả lập kiểm tra scan/signature/SBOM và điều kiện promote.
6. **Thử sai:** Kích hoạt một digest bị policy từ chối và kiểm tra vẫn bị chặn dù cache đã chứa artifact. Mô phỏng mirror outage ở staging.
7. **Đề xuất vận hành:** Xác định owner, metric, SLO, dung lượng lưu, TTL, retention/GC, backup và phương án khôi phục khi upstream lỗi.

### Bảng nghiệm thu

| Tiêu chí | Bằng chứng cần nộp |
| --- | --- |
| Mirror trả image hợp lệ | Output pull và logs/cấu hình mirror |
| Không dùng HTTP production | Kiến trúc TLS/certificate, ACL, chính sách egress |
| Giới hạn bypass | Kết quả test egress/fallback từ node/builder test |
| Artifact bất biến | Digest, index/platform và mapping tới nguồn upstream |
| Policy tách khỏi cache | Rule chặn image vi phạm, kết quả negative test |
| SBOM/scan/chữ ký | Record kiểm tra theo digest và cơ chế cập nhật |
| Vận hành ổn định | Tài liệu cache sizing, metrics, alert, GC/retention, incident plan |

### Các câu hỏi tự kiểm tra

1. Mirror cấu hình trong **daemon.json** có tự khiến mọi **docker buildx** và mọi node Kubernetes sử dụng mirror không? Vì sao?
2. Vì sao một pull-through cache có tỷ lệ cache hit cao chưa chắc cho phép hệ thống hoạt động offline?
3. Vì sao image **registry.corp.example/cache/alpine:3.21** vẫn phải được quét và xác minh dù registry nằm nội bộ?
4. Khi manifest dùng tag, đâu là rủi ro nếu tag upstream thay đổi? Digest giải quyết phần nào?
5. Nếu node vẫn được phép kết nối **registry-1.docker.io**, điều gì có thể xảy ra lúc mirror bị lỗi?
6. Khi triển khai ở cluster nhiều kiến trúc, cần xác minh điều gì ngoài việc image chạy trên máy amd64?
7. Vì sao xóa blob khỏi cache không tự dừng các Pod đã chạy image chứa lỗ hổng?

## 16. Checklist triển khai và vận hành

### Thiết kế

- [ ] Danh sách upstream, repository, image digest được phê duyệt và owner rõ ràng.
- [ ] Chọn mô hình transparent mirror hay approved registry theo yêu cầu kiểm soát.
- [ ] Thiết kế chặn bypass, DNS, TLS và cơ chế fail-closed/fallback.
- [ ] Tách môi trường production, staging, pull cache và release registry khi cần.
- [ ] Xác định quyền đọc, quyền ghi, quyền quản trị và identity giữa client/mirror/upstream.

### CI và chuỗi cung ứng

- [ ] Docker Engine, BuildKit builder và runtime Kubernetes được cấu hình/kiểm tra riêng.
- [ ] Dockerfile và Kubernetes manifest dùng digest đã kiểm tra ở các điểm release.
- [ ] Có bước scan lỗ hổng, xác minh signature/provenance và SBOM theo digest.
- [ ] Pipeline promote bảo toàn manifest multi-platform và các artifact liên quan.
- [ ] Admission/policy chặn image không thuộc tập cho phép dù đã cache.

### Vận hành

- [ ] Theo dõi cache hit/miss, storage, HTTP errors, upstream rate limit và latency.
- [ ] Credential upstream lưu qua secret manager, token giới hạn quyền và vòng đời.
- [ ] Mirror có HTTPS/CA hợp lệ, audit logs có thời hạn và không chứa secret.
- [ ] Retention và GC được thử nghiệm với cache data; có backup/HA phù hợp sản phẩm.
- [ ] Có quy trình sự cố mirror outage, tag thay đổi, CVE nghiêm trọng và digest bị thu hồi.
- [ ] Negative test đã chứng minh fallback/egress đúng chính sách trên builder và node.

## 17. Ghi nhớ

- **Registry mirror** giúp định tuyến; **pull-through cache** giúp lưu lại nội dung đã tải. Cả hai không tự làm image trở nên đáng tin.
- Muốn kiểm soát image bên ngoài, cần **TLS + RBAC + audit + egress control + policy digest/signature/SBOM/scan**, không dừng ở cấu hình một endpoint.
- Docker Engine, BuildKit và containerd có các cấu hình mirror khác nhau; luôn thử trên từng loại builder/node đang sử dụng.
- Tag có thể thay đổi và cache có thể phục vụ phiên bản khác theo thời gian; dùng **digest** cùng bằng chứng kiểm tra để khóa release.
- Dữ liệu trong cache, image release, log và node local có vòng đời khác nhau. Khi có sự cố, phải chặn phân phối, thay workload và xử lý các bản sao ở toàn bộ hệ thống.
