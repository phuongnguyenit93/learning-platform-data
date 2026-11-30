# Đăng nhập, gắn tên image, đẩy và kéo image

> **Chương:** Container
> **Học phần:** `DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_NEXUS`
> **Bối cảnh:** Sonatype Nexus Repository quản lý, phân phối và kiểm soát artifact trong chuỗi build/phát hành. Bài thực hành Docker CLI với hosted, proxy và group repository, gồm xác thực, tag, push, pull, digest, TLS và tích hợp CI/CD.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:
1. Phân biệt Docker repository với registry endpoint mà Docker CLI sử dụng.
2. Xác định connector, hostname, port và TLS theo cấu hình Nexus/reverse proxy.
3. Đăng nhập bằng credential/token đúng quyền.
4. Gắn tag local image theo hostname/port và namespace.
5. Push vào Docker hosted, pull từ hosted/proxy/group và kiểm tra manifest.
6. Dùng digest thay cho tag có thể thay đổi trong release/deploy.
7. Chẩn đoán lỗi auth, TLS, routing, privilege, rate limit và manifest/layer.
8. Thiết kế CI/CD với credential tối thiểu và xác minh image sau publish.

## 2. Docker registry endpoint trong Nexus

Docker CLI giao tiếp với **Docker Registry HTTP API**. Nexus lưu Docker image bằng repository kiểu **hosted**, cache registry ngoài bằng **proxy**, hoặc kết hợp qua **group**. Docker CLI cần một **Docker connector/endpoint** do administrator cấu hình.

| Kiểu endpoint | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| Hostname + connector port | `nexus.example.internal:18443` | Cổng HTTPS gắn với Docker repository |
| Hostname khác | `registry.example.internal:5001` | DNS/reverse proxy tới connector |
| Subdomain routing | `docker-hosted.example.internal` | Ingress định tuyến theo hostname |
| Path-based routing | `nexus.example.internal` + Docker path đã cấu hình | Reverse proxy định tuyến nhiều repository |

**Không dùng URL UI hoặc URL Maven làm Docker registry endpoint.** Maven có thể dùng URL dạng `https://nexus.example.internal/repository/maven-public/`; Docker CLI thường cần hostname (và port nếu có), dạng `host[:port]`. Cách ánh xạ repository name, connector hoặc path phụ thuộc cấu hình Nexus/reverse proxy.

### 2.1. Kiến trúc logic

```mermaid
flowchart TB
    CLIENT["Docker CLI / CI runner"] --> DNS["DNS + TLS"]
    DNS --> RP["Reverse proxy / ingress"]
    RP --> NX["Nexus Repository"]
    NX --> HOST["docker-hosted (hosted)"]
    NX --> PROXY["dockerhub-proxy (proxy)"]
    NX --> GROUP["docker-public (group)"]
    PROXY --> UP["Docker Hub / upstream"]
    GROUP --> HOST
    GROUP --> PROXY
```

Sơ đồ logic, không phải cấu hình connector cố định. Connector có thể gắn trực tiếp vào repository; ingress có thể định tuyến theo hostname hoặc path. Kiểm tra kiến trúc thực tế trước khi tạo lệnh Docker.

### 2.2. Hosted, proxy và group

| Loại | Mục đích | Thao tác thường dùng |
| --- | --- | --- |
| **Hosted** | Lưu image do tổ chức build/phát hành | Push và pull |
| **Proxy** | Cache image từ registry remote như Docker Hub | Pull |
| **Group** | Endpoint đọc hợp nhất nhiều Docker repository | Pull |

Mô hình cơ bản là **push vào hosted** và **pull từ hosted/proxy/group**. Không mặc định group nhận push; writable group chỉ dùng khi edition/license và cấu hình Nexus hỗ trợ, có writable member rõ ràng. Khi chưa xác nhận, publish trực tiếp vào hosted.

## 3. Chuẩn bị trước khi chạy Docker CLI

Nhận các thông tin từ Nexus administrator:

| Thông tin | Ví dụ | Mục đích |
| --- | --- | --- |
| Docker hosted endpoint | `nexus.example.internal:18443` | Push image nội bộ |
| Docker group endpoint | `nexus.example.internal:18445` | Pull qua group |
| Docker proxy endpoint | `nexus.example.internal:18444` | Pull qua proxy |
| TLS certificate/CA | CA nội bộ được tin cậy | Xác minh server |
| Username/token | CI service account | Xác thực |
| Namespace/project | `platform` hoặc `payments` | Phân loại image |
| Repository policy | Quy tắc tag/release | Kiểm soát phát hành |

Port là ví dụ; administrator phải cấu hình connector, firewall và reverse proxy.

### 3.1. Kiểm tra client và endpoint

```bash
docker version
docker info
nslookup nexus.example.internal
curl -I https://nexus.example.internal:18443/v2/
```

Registry có thể trả `200 OK` hoặc `401 Unauthorized` kèm `WWW-Authenticate`; điều đó có thể bình thường với endpoint yêu cầu đăng nhập. Mục tiêu là xác nhận DNS, mạng, chứng chỉ và API phản hồi, không phải chứng minh account có quyền push. Không chia sẻ output `docker info` hoặc HTTP headers công khai nếu có thông tin nhạy cảm.

### 3.2. TLS

Ưu tiên HTTPS với certificate có hostname khớp và chain tin cậy. Nếu Nexus dùng CA nội bộ, cài CA theo policy Docker Engine/host. Không tắt xác minh TLS hoặc dùng `curl -k`. Không đưa endpoint HTTPS vào danh sách insecure registry chỉ vì certificate chưa được cài đúng. HTTP chỉ nên dùng trong lab cô lập có phê duyệt.

## 4. Đăng nhập (docker login)

Giả sử connector HTTPS của hosted là `nexus.example.internal:18443`:

```bash
docker login nexus.example.internal:18443
```

Docker CLI hỏi username/password/token tương tác. Trong CI, dùng `--password-stdin`:

```bash
printf '%s' "$NEXUS_DOCKER_TOKEN" |
  docker login nexus.example.internal:18443 \
    --username "$NEXUS_DOCKER_USER" \
    --password-stdin
```

- `NEXUS_DOCKER_USER` và `NEXUS_DOCKER_TOKEN` lấy từ secret manager.
- Token chỉ có quyền push tới hosted/project cần thiết.
- Không ghi token trong Dockerfile, build argument, Git, command history hoặc log.
- Docker lưu thông tin xác thực trong credential store/config; runner cần logout hoặc hủy môi trường theo policy.

Nếu dùng subdomain routing, endpoint có thể là `docker-hosted.example.internal`, không cần port. Dùng hostname administrator công bố, không thay bằng địa chỉ pod/Jetty.

### 4.1. Đăng nhập để pull từ group

Nếu group endpoint là `nexus.example.internal:18445`:

```bash
docker login nexus.example.internal:18445
```

Login thành công không đồng nghĩa account có quyền đọc mọi repository/member. Cấu hình privilege phù hợp và kiểm thử bằng identity read-only giống production consumer, không dùng admin để kết luận.

### 4.2. Docker Bearer Token Realm

Nexus Repository 3 sử dụng cơ chế xác thực registry tương thích Docker. Administrator cần bật/cấu hình **Docker Bearer Token Realm** theo hướng dẫn phiên bản nếu mô hình auth yêu cầu. Khi gặp lỗi token, kiểm tra realm, reverse proxy header/path forwarding, TLS/hostname/port, token expiry và repository privilege. Không đưa token/password vào ticket hoặc log.

## 5. Gắn tên image với Docker hosted (docker tag)

### 5.1. Cấu trúc image reference

```text
[registry-host[:port]/]namespace/image-name:tag
nexus.example.internal:18443/platform/orders-api:1.7.3
```

| Phần | Giá trị | Ý nghĩa |
| --- | --- | --- |
| Registry host | `nexus.example.internal` | Docker endpoint |
| Port | `18443` | Connector/ingress port |
| Namespace | `platform` | Nhóm/team/project |
| Image | `orders-api` | Tên image |
| Tag | `1.7.3` | Nhãn có thể thay đổi |

Docker CLI nhận diện registry host khi thành phần đầu có dấu chấm, dấu hai chấm hoặc là `localhost`. Nếu bỏ host/port, Docker mặc định Docker Hub. Namespace không phải hostname registry.

### 5.2. Tag local image

```bash
docker build -t orders-api:1.7.3 .
docker tag orders-api:1.7.3 \
  nexus.example.internal:18443/platform/orders-api:1.7.3
docker image ls orders-api
docker image inspect \
  nexus.example.internal:18443/platform/orders-api:1.7.3
```

`docker tag` tạo tên tham chiếu khác cho cùng local image ID; không build lại và chưa upload lên Nexus. Trước push, xác minh image đúng commit/version/platform và không chứa `.env`, credential, private key hoặc file debug không được phép.

### 5.3. Quy ước tag

Ví dụ:

```text
1.7.3
1.7.3-rc.2
sha-<short-commit>
build-<run-id>
```

Khuyến nghị tag release theo SemVer/quy ước truy nguyên; ghi commit/build ID trong label/attestation; tránh chỉ dùng `latest`, `dev` hoặc `stable` cho production; không overwrite release ngoài quy trình; lưu digest registry trả về sau push.

## 6. Đẩy image lên Docker hosted (docker push)

Sau khi login vào endpoint hosted và tag đúng hostname/port:

```bash
docker push nexus.example.internal:18443/platform/orders-api:1.7.3
```

Docker có thể hiển thị layer với trạng thái `Preparing`, `Waiting`, `Pushed` hoặc `Layer already exists`. Khi push thành công, registry lưu manifest/layer; layer đã có có thể không cần tải lại.

**Không dùng URL group/proxy làm đích push** trừ khi writable group được hỗ trợ và cấu hình rõ. Mô hình thông thường publish trực tiếp vào Docker hosted.

### 6.1. Kiểm tra sau push

Xác minh trên UI/API phù hợp với phiên bản:
1. Repository là Docker hosted đúng endpoint.
2. Namespace và image name khớp.
3. Tag/version xuất hiện.
4. Manifest/layer tải được bằng read identity.
5. Digest khớp release record.
6. Retention/cleanup không xóa image phục vụ deploy/rollback.

Không chỉ dựa vào search UI; pull lại bằng Docker client và xác minh digest.

### 6.2. Push nhiều tag

```bash
docker tag orders-api:1.7.3 \
  nexus.example.internal:18443/platform/orders-api:sha-4f31c2a
docker push nexus.example.internal:18443/platform/orders-api:sha-4f31c2a
```

Nhiều tag có thể trỏ cùng digest. Build mới có thể di chuyển tag; ghi mapping tag → digest trong release manifest.

### 6.3. Image đa kiến trúc

```bash
docker buildx build \
  --platform linux/amd64,linux/arm64 \
  --tag nexus.example.internal:18443/platform/orders-api:1.7.3 \
  --push .
```

Registry và phiên bản Nexus/reverse proxy cần hỗ trợ manifest tương ứng. Kiểm tra image index/digest và từng platform; image chạy trên laptop AMD64 không chứng minh manifest ARM64 tồn tại.

## 7. Kéo image từ hosted, proxy và group (docker pull)

### 7.1. Pull từ hosted

```bash
docker pull nexus.example.internal:18443/platform/orders-api:1.7.3
```

Đây là readback sau publish. Nên thực hiện trên runner/job riêng bằng read-only identity và so digest với release record trước deploy.

### 7.2. Pull từ Docker Hub proxy

Ví dụ proxy endpoint `nexus.example.internal:18444` và administrator đã cấu hình remote Docker Hub:

```bash
docker login nexus.example.internal:18444
docker pull nexus.example.internal:18444/library/alpine:3.20
```

`library/` thường dùng cho Docker Hub official images không namespace. Mapping image name tới remote phụ thuộc Docker Index và connector/routing. Dùng endpoint/tên image administrator đã kiểm chứng. Proxy chỉ phục vụ nội dung đã cache hoặc tải được từ upstream; image chưa từng cache có thể không pull được khi upstream outage/rate limit.

### 7.3. Pull từ Docker group

Giả sử group endpoint `nexus.example.internal:18445`:

```bash
docker login nexus.example.internal:18445
docker pull nexus.example.internal:18445/platform/orders-api:1.7.3
docker pull nexus.example.internal:18445/library/alpine:3.20
```

Group có thể tìm image nội bộ qua hosted và image public qua proxy theo member order/format. Kiểm tra connector, namespace mapping, member order, quyền read và trạng thái proxy. **Group thường dùng cho pull; publisher nên push vào hosted.**

### 7.4. Pull theo digest

```bash
docker pull \
  nexus.example.internal:18445/platform/orders-api@sha256:<digest-thuc-te>
```

`<digest-thuc-te>` là placeholder phải thay bằng digest registry xác nhận. Production nên dùng digest đã kiểm thử/ký duyệt. Nếu group trả manifest khác hosted, kiểm tra member order và nguồn thực tế.

## 8. Xác minh image sau push

### 8.1. Phân biệt tag, image ID và digest

- **Tag:** bí danh dễ đọc như `1.7.3`; có thể di chuyển.
- **Image ID/config digest:** định danh cấu hình image local; không nhất thiết giống manifest digest trên registry.
- **Manifest digest:** digest manifest/index trên registry; dùng pin nội dung phân phối.
- **Layer digest:** digest từng layer; nhiều image có thể tái sử dụng layer.

Không so local image ID trực tiếp với registry manifest digest rồi kết luận image thay đổi.

### 8.2. Xem digest từ registry

```bash
docker buildx imagetools inspect \
  nexus.example.internal:18443/platform/orders-api:1.7.3
```

Có thể dùng công cụ OCI như `skopeo inspect` nếu đã cài. Kết quả có thể biểu diễn digest index hoặc manifest platform tùy image.

### 8.3. Kiểm tra RepoDigests sau pull

```bash
docker image inspect \
  --format '{{json .RepoDigests}}' \
  nexus.example.internal:18443/platform/orders-api:1.7.3
```

So digest với release record đã bảo vệ. Nếu không khớp, dừng deploy và điều tra tag, endpoint, manifest negotiation, multi-platform index và nguồn group.

### 8.4. Digest không thay thế chữ ký/policy

Digest chỉ xác định bytes, không chứng minh ai tạo image hoặc image an toàn. Production nên cân nhắc ký OCI image bằng cosign/signing service, verify identity, gắn SBOM/scan/provenance đúng digest, quét final image và giới hạn quyền push. Nexus không mặc nhiên tự ký hoặc xác minh mọi image; khả năng lưu OCI artifacts/signature cần kiểm tra theo phiên bản/tích hợp.

## 9. Credential và CI/CD

### 9.1. Tách identity

| Identity | Endpoint | Quyền phù hợp |
| --- | --- | --- |
| Build/publish CI | Docker hosted | Push project/repository cần thiết |
| Verifier | Hosted/group read endpoint | Read-only |
| Deployment runner | Group/hosted | Pull image đã duyệt |
| Developer | Group/hosted | Read; publish nếu được cấp |
| Nexus administrator | UI/API | Quản lý connector, repository, role, policy |

Không dùng account admin chung cho build/deployment. Thu hồi token khi runner thay thế hoặc nghi ngờ bị lộ.

### 9.2. Pipeline shell mẫu

```bash
set -euo pipefail
: "$NEXUS_DOCKER_USER"
: "$NEXUS_DOCKER_TOKEN"
REGISTRY="nexus.example.internal:18443"
IMAGE="$REGISTRY/platform/orders-api"
TAG="$RELEASE_VERSION"

printf '%s' "$NEXUS_DOCKER_TOKEN" |
  docker login "$REGISTRY" \
    --username "$NEXUS_DOCKER_USER" \
    --password-stdin
docker build --pull -t "orders-api:$TAG" .
docker tag "orders-api:$TAG" "$IMAGE:$TAG"
docker push "$IMAGE:$TAG"
docker logout "$REGISTRY"
```

Ví dụ rút gọn. Production cần pin base image theo digest, chạy test/secret scan/SBOM/vulnerability gate, không truyền secret qua ARG/ENV, dùng BuildKit secrets khi cần, lưu digest/release record và verify image bằng read identity trước deploy. Dùng runner ephemeral hoặc credential store phù hợp; logout không xóa mọi bản credential đã bị log/cache.

### 9.3. Không để secret trong image

Không copy `.npmrc`, Maven `settings.xml`, SSH key/cloud credential vào build context; không đưa password vào `ARG`/`ENV`; không in toàn bộ môi trường khi debug. Xóa file ở layer sau không xóa bytes của layer trước. Dùng `.dockerignore`, BuildKit secret mounts và token ngắn hạn. Nếu secret đã nằm trong layer được push, revoke/rotate và build image sạch.

## 10. Connector và reverse proxy

Administrator cần xác minh connector port thuộc repository nào, port bind đúng interface, firewall cho phép client, TLS kết thúc ở đâu, external hostname khớp auth/token và ingress chuyển đúng `/v2/`, manifest, blob, token paths. Không trùng connector port và không trỏ registry hostname tới trang UI nếu thiếu Docker routing.

Một số triển khai dùng cùng hostname cho nhiều Docker repository qua path. Điều này cần reverse proxy/Nexus được cấu hình theo mô hình phiên bản hỗ trợ. Không tự ghép đường dẫn Maven `/repository/docker-hosted/` vào image name nếu chưa được cung cấp Docker path routing.

Docker push có thể truyền layer lớn. Reverse proxy cần body limit/timeout phù hợp. Khi gặp `413`, `502`, `504` hoặc connection reset, kiểm tra ingress và Nexus logs; đừng kết luận ngay là lỗi tag/quyền.

## 11. Xử lý lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách điều tra |
| --- | --- | --- |
| `unauthorized: authentication required` | Sai token, realm chưa bật, endpoint sai | Kiểm tra endpoint, Bearer Token Realm, credential |
| `denied: requested access to the resource is denied` | Thiếu quyền push/read | Kiểm tra privilege, namespace, role và hosted target |
| `x509: certificate signed by unknown authority` | Docker host chưa tin CA | Cài CA, kiểm tra chain |
| Certificate hostname mismatch | SAN không chứa hostname client dùng | Dùng endpoint đúng hoặc certificate phù hợp |
| `http: server gave HTTP response to HTTPS client` | HTTPS/HTTP hoặc routing sai | Kiểm tra connector/TLS |
| `manifest unknown` | Sai image/tag, chưa push, mapping sai | Pull direct hosted, kiểm tra manifest |
| `name unknown: repository ... not found` | Sai namespace/path hoặc quyền | Xác minh image name, connector, privilege |
| Push `413 Request Entity Too Large` | Reverse proxy giới hạn body | Điều chỉnh giới hạn ingress theo policy |
| Push `502/504`/timeout | Proxy/Nexus, timeout, storage I/O | Đối chiếu ingress/Nexus logs/backend |
| Pull proxy `429 Too Many Requests` | Docker Hub quota/rate limit | Kiểm tra Docker Index, auth/quota/cache |
| Proxy `503` | Upstream unavailable/auto-block | Kiểm tra trạng thái proxy/upstream |
| Tag đúng nhưng digest khác | Tag bị ghi lại, group chọn member khác | So digest hosted/proxy/group |
| `no space left on device` | Blob store/filesystem/PVC hoặc inode hết | Kiểm tra bytes/inodes, cleanup/quota |
| Admin pull được nhưng CI fail | Role/privilege/token/realm | Thử identity CI và xem auth log |
| Docker không gọi đúng `/v2/` | Connector/path routing sai | Test endpoint, hostname, port, rewrite |
| Image chỉ chạy một kiến trúc | Thiếu image index/platform manifest | Kiểm tra Buildx inspect và `--platform` |

### 11.1. Khoanh vùng theo tầng

1. Endpoint: hostname, port, DNS, connector và `/v2/`.
2. TLS: CA, SAN, TLS termination, reverse proxy.
3. Authentication: Bearer Token Realm, token, header forwarding.
4. Authorization: role/privilege cho push hay pull.
5. Image reference: registry prefix, namespace, image, tag/digest.
6. Repository: hosted/proxy/group, member order, Docker Index, remote URL.
7. Backend: blob store, disk/inode, DB, network và upstream rate limit.
8. Client/cache: local image/layer, manifest/platform, credential helper.
9. Xác minh: pull bằng read identity và so digest/release record.

### 11.2. Lệnh chẩn đoán

```bash
curl -i https://nexus.example.internal:18443/v2/
docker image ls
docker image inspect nexus.example.internal:18443/platform/orders-api:1.7.3
docker buildx imagetools inspect nexus.example.internal:18443/platform/orders-api:1.7.3
docker pull nexus.example.internal:18445/platform/orders-api:1.7.3
```

Không gửi output chứa token/headers nhạy cảm. Lọc thông tin xác thực trước khi chia sẻ log verbose/debug.

## 12. Bài thực hành: đăng nhập, tag, push và pull

### 12.1. Điều kiện lab

- Nexus lab có Docker hosted `docker-hosted` và connector HTTPS, ví dụ `nexus.example.internal:18443`.
- Có thể có Docker proxy `dockerhub-proxy` và Docker group `docker-public` với endpoint riêng `18444`/`18445`.
- Có image demo không chứa secret.
- User lab có quyền push hosted và read hosted/group; không dùng admin mọi bước.
- Docker Engine/CLI đã cài và host tin cậy TLS CA.

Hostname/port là placeholder; thay bằng endpoint administrator cung cấp.

### 12.2. Bước A — Đăng nhập

```bash
docker login nexus.example.internal:18443
```

Đăng nhập account lab; xác minh thành công và ghi endpoint. Không để password/token trong shell history/log.

### 12.3. Bước B — Build và tag

Dockerfile demo:

```dockerfile
FROM nginx:1.27-alpine
COPY ./site/ /usr/share/nginx/html/
```

Production cần pin base image bằng digest sau kiểm định. Build/tag:

```bash
docker build -t web-demo:1.0.0 .
docker tag web-demo:1.0.0 \
  nexus.example.internal:18443/lab/web-demo:1.0.0
```

### 12.4. Bước C — Push hosted

```bash
docker push nexus.example.internal:18443/lab/web-demo:1.0.0
```

Ghi tag, thời điểm, runner và commit. Xác minh image trong Docker hosted qua UI/API phù hợp.

### 12.5. Bước D — Pull bằng read identity

```bash
docker logout nexus.example.internal:18443
docker login nexus.example.internal:18445
docker pull nexus.example.internal:18445/lab/web-demo:1.0.0
```

Nếu kiểm tra trực tiếp hosted, dùng hosted endpoint thay cho group.

### 12.6. Bước E — Xác minh digest

```bash
docker buildx imagetools inspect nexus.example.internal:18445/lab/web-demo:1.0.0
docker image inspect --format '{{json .RepoDigests}}' nexus.example.internal:18445/lab/web-demo:1.0.0
```

So digest với release record. Ghi rõ digest thuộc index hay platform manifest nếu đa kiến trúc.

### 12.7. Bước F — Thử proxy

```bash
docker login nexus.example.internal:18444
docker pull nexus.example.internal:18444/library/alpine:3.20
```

Thử lại để quan sát cache. Nếu upstream tạm ngắt trong lab, so sánh image đã cache với image chưa từng pull. Không gây outage trên proxy production.

### 12.8. Phiếu kết quả

| Bước | Kết quả cần ghi | Bằng chứng |
| --- | --- | --- |
| Login hosted | Thành công/thất bại | Endpoint và log đã lọc secret |
| Tag image | Tên tag đầy đủ | `docker image ls` |
| Push hosted | Manifest/layer upload | Output Docker, Nexus hosted |
| Pull bằng read account | Thành công | Output pull, endpoint |
| Pull group | Đúng source/content | Digest và group config |
| Pull proxy | Thành công/lỗi upstream | Remote state/cache |
| Digest verification | Khớp/không khớp baseline | Registry digest/release record |
| Cleanup runner | Credential được xử lý | CI job outcome |

**Tiêu chí đạt:** push chỉ tới hosted; pull qua group/hosted bằng read identity; digest khớp release record; TLS được xác minh và secret không xuất hiện trong image/log.

## 13. Quy ước tag và vòng đời image

Quy ước nên gồm:
- **Release tag:** version như `1.7.3`.
- **Candidate tag:** `1.7.3-rc.2` cho staging.
- **Commit tag:** `sha-4f31c2a` để truy nguyên.
- **Floating tag:** `stable`, `latest`, `dev` cho môi trường phù hợp.
- **Digest pin:** triển khai đúng bytes đã duyệt.

Docker cleanup phải thận trọng vì tag, manifest và layer có quan hệ tham chiếu. Xóa tag không nhất thiết giải phóng mọi layer ngay; compact/thu hồi phụ thuộc phiên bản/backend. Không xóa trực tiếp blob files.

## 14. Tình huống vận hành

### 14.1. Login thành công nhưng push bị denied

CI login tới hosted thành công nhưng push `platform/orders-api:1.7.3` trả `denied`. Xác thực không chứng minh account có quyền ghi hosted path. Kiểm tra privilege upload, namespace, version policy và credential runner; không cấp admin.

### 14.2. Pull hosted được nhưng group lỗi

Kiểm tra group membership, thứ tự, connector/path mapping, tên image và read identity. Test direct hosted trước khi kết luận image bị mất.

### 14.3. Proxy Docker Hub trả 429

Kiểm tra Docker Index, remote authentication, quota, cache hit và runner có thực sự dùng Nexus. Xác minh tag/digest/platform đã cache; cân nhắc credential upstream và lịch build. Không khẳng định tăng cache age sẽ sửa mọi rate limit.

### 14.4. Tag production còn nhưng digest thay đổi

Một account push lại tag `1.7.3`; CD pull tag nhận digest mới. Bảo vệ quyền push, deploy digest đã duyệt, kiểm tra audit log và phát hành version mới thay vì ghi đè âm thầm.

### 14.5. Reverse proxy chặn upload layer lớn

Push image lớn báo `413`. Kiểm tra body size limit, buffering, timeout và ingress logs. Điều chỉnh theo policy, xác minh trong lab.

### 14.6. Image chỉ chạy một kiến trúc

Kiểm tra image index, platform entries, digest từng kiến trúc và Buildx output. Publish index đầy đủ và deploy digest đã kiểm tra.

## 15. Checklist triển khai

- [ ] Docker hosted/proxy/group đúng vai trò.
- [ ] Connector/hostname/port hoặc subdomain/path routing đã được cấp và kiểm thử.
- [ ] Endpoint `/v2/` phản hồi; DNS/firewall/TLS hợp lệ.
- [ ] Docker client tin CA; không tắt xác minh TLS.
- [ ] Docker Bearer Token Realm và reverse proxy auth/header forwarding phù hợp.
- [ ] CI publisher có quyền push hosted; verifier/CD chỉ cần read.
- [ ] Image reference đúng `registry-host[:port]/namespace/name:tag`.
- [ ] Push hosted; pull từ endpoint đã cấu hình.
- [ ] Tag theo release policy; không overwrite ngoài quy trình.
- [ ] Base image kiểm định/pin digest; final image không chứa secret.
- [ ] Digest registry gắn với commit/build/provenance.
- [ ] CD deploy digest đã duyệt, không chỉ `latest`.
- [ ] Multi-architecture index/platform được kiểm tra.
- [ ] Reverse proxy cho phép layer upload/download lớn và timeout phù hợp.
- [ ] Đã test push, readback, pull group/proxy và auth/TLS trong lab.
- [ ] Có retention/backup/cleanup cho manifest/layer phục vụ rollback.
- [ ] Log không chứa token; runner ephemeral/cleanup đúng policy.

## 16. Tài liệu tham khảo

Đối chiếu theo phiên bản Nexus Repository, Docker Engine/CLI và ingress:

1. [Sonatype — Docker Registry](https://help.sonatype.com/en/docker-registry.html): Docker hosted/proxy/group.
2. [Sonatype — Docker Repository Configuration](https://help.sonatype.com/en/docker-repository-configuration.html): connector, Docker Index, remote storage.
3. [Sonatype — Grouping Docker Repositories](https://help.sonatype.com/en/grouping-docker-repositories.html): Docker group và members.
4. [Sonatype — Realms](https://help.sonatype.com/en/realms.html): authentication realms và Docker Bearer Token Realm.
5. [Docker Docs — docker login](https://docs.docker.com/reference/cli/docker/login/): đăng nhập registry và `--password-stdin`.
6. [Docker Docs — docker tag](https://docs.docker.com/reference/cli/docker/image/tag/): image reference và tag.
7. [Docker Docs — docker push](https://docs.docker.com/reference/cli/docker/image/push/): push image.
8. [Docker Docs — docker pull](https://docs.docker.com/reference/cli/docker/image/pull/): pull image.
9. [OCI Distribution Specification](https://github.com/opencontainers/distribution-spec): Registry HTTP API, manifests và blobs.
10. [Docker Docs — Buildx imagetools inspect](https://docs.docker.com/reference/cli/docker/buildx/imagetools/inspect/): kiểm tra manifest/index.

## 17. Tổng kết

Để dùng Docker với Nexus, cần phân biệt **repository logic** với **Docker registry endpoint**. Docker CLI đăng nhập bằng hostname/port hoặc hostname qua ingress; image reference phải bắt đầu bằng endpoint đó. Pipeline thường **push vào Docker hosted**, còn developer/deployment runner **pull từ hosted, proxy hoặc group** theo nhu cầu. TLS, authentication và quyền repository cần được cấu hình riêng và kiểm chứng bằng identity thực tế.

Sau push, pull lại bằng account read-only và kiểm tra digest trên registry. Tag giúp chọn version nhưng có thể thay đổi; digest xác định manifest/index được phân phối. Endpoint rõ ràng, quyền tối thiểu, image được kiểm định, digest pinning và retention rollback giúp Nexus trở thành điểm phân phối container đáng tin cậy cho chuỗi build và triển khai.
