# Xuất bản và kéo image qua Nexus container registry

Trong chuỗi build và phát hành, container image là artifact cần được quản lý giống Maven package hoặc npm package. Developer và CI/CD cần một registry có kiểm soát để publish image, phân quyền push/pull, truy xuất đúng phiên bản và triển khai lại image đã được kiểm chứng. Sonatype Nexus Repository có thể cung cấp Docker hosted repository để lưu image nội bộ và phân phối chúng cho các môi trường triển khai.

Bài thực hành này hướng dẫn tạo một Docker hosted repository, cấu hình endpoint và xác thực, build image mẫu, push lên Nexus, pull lại bằng Docker client và xác minh nội dung. Bài cũng kiểm tra lỗi thường gặp về TLS, Docker Bearer Token Realm, quyền repository, tag và reverse proxy. Toàn bộ thao tác nên được thực hiện trên repository lab riêng; không dùng repository production để thử tag, credential hoặc chính sách ghi đè.

Sau khi hoàn thành, người học có thể:

- Tạo Docker hosted repository và cung cấp endpoint mà Docker client truy cập được.
- Cấu hình Docker Bearer Token Realm và quyền push/pull theo nguyên tắc tối thiểu.
- Build, tag, login, push và pull image qua Nexus.
- Xác minh image bằng digest, image ID và một lần chạy container thực tế.
- Phân tích các lỗi xác thực, TLS, port, tag và reverse proxy.
- Ghi lại bằng chứng để đưa luồng publish/pull vào CI/CD.

## 1. Mục tiêu và kiến trúc bài lab

Trong bài này, Nexus lưu image trong một Docker hosted repository. Docker client kết nối tới một endpoint riêng của repository bằng hostname và port. Endpoint có thể là Docker HTTPS connector được cấu hình trong Nexus hoặc hostname HTTPS do reverse proxy công bố. Ví dụ xuyên suốt bài dùng `registry.lab.example.net:18444`; hãy thay bằng hostname và port của môi trường thực tế.

```mermaid
flowchart LR
  DEV[Developer / CI runner]
  BUILD[Docker build]
  REG[HTTPS registry endpoint]
  NEXUS[Nexus Docker hosted repository]
  STORE[(Nexus blob store)]
  RUN[Deployment host]
  DEV --> BUILD
  BUILD -->|tag + push| REG
  REG --> NEXUS
  NEXUS --> STORE
  RUN -->|pull image| REG
  REG --> NEXUS
```

Luồng chính:

1. Quản trị viên tạo repository Docker hosted và endpoint.
2. Người dùng đăng nhập vào endpoint bằng tài khoản được cấp quyền.
3. Docker build tạo image và gắn tag có hostname/port của Nexus.
4. Docker push upload manifest và các layer đến Nexus.
5. Máy triển khai pull tag hoặc digest từ Nexus.
6. Container chạy từ image đã pull và được kiểm tra bằng HTTP response.

Trong bài lab, dùng tag phiên bản rõ ràng như `1.0.0` và `1.0.1`. Tag `latest` có thể thay đổi theo thời gian, vì vậy không nên dùng nó làm định danh duy nhất cho release production.

## 2. Chuẩn bị môi trường

### 2.1. Điều kiện cần

- Một Nexus Repository 3 đang hoạt động và tài khoản có quyền quản trị repository/security.
- Docker Engine hoặc Docker Desktop đã cài trên máy build; Docker CLI truy cập được daemon.
- Một hostname mà Docker client phân giải được, ví dụ `registry.lab.example.net`.
- Một cổng Docker connector hoặc reverse proxy endpoint được mở từ máy build và máy triển khai.
- Chứng chỉ TLS hợp lệ cho hostname registry; Docker daemon phải tin CA cấp chứng chỉ.
- Quyền tạo repository, realm, user/role và đọc log Nexus nếu cần điều tra.

Kiểm tra công cụ:

```bash
docker version
docker info
```

`docker version` cần hiển thị cả Client và Server. Nếu chỉ thấy Client hoặc lệnh không kết nối được daemon, hãy khởi động Docker Engine/Desktop trước khi tiếp tục.

### 2.2. Chọn endpoint registry

Có hai cách triển khai phổ biến:

| Cách | Mô tả | Khi phù hợp |
|---|---|---|
| Docker connector của Nexus | Gán cổng HTTP hoặc HTTPS riêng cho Docker hosted repository; client dùng `hostname:port` | Lab hoặc môi trường có thể mở port riêng cho từng repository |
| Reverse proxy HTTPS | Reverse proxy công bố hostname/port HTTPS và chuyển tiếp đúng Docker request đến connector backend | Production cần hostname chuẩn, TLS tập trung, firewall và routing chung |

Bài lab giả định endpoint client dùng HTTPS. Có thể dùng HTTPS connector nếu đã cấu hình certificate cho Nexus theo hướng dẫn phiên bản đang chạy, hoặc reverse proxy HTTPS trỏ đến Docker connector nội bộ. Không cấu hình Docker daemon thành insecure registry trên máy production để bỏ qua lỗi certificate. Nếu lab buộc phải thử HTTP trong mạng cô lập, chỉ dùng môi trường tạm và không mang cấu hình insecure sang production.

Ví dụ biến dùng trong các lệnh:

```bash
export NEXUS_REGISTRY="registry.lab.example.net:18444"
export IMAGE_PATH="lab/hello-nexus"
export IMAGE_TAG="1.0.0"
```

Trong PowerShell, có thể khai báo tương đương:

```powershell
$NEXUS_REGISTRY = "registry.lab.example.net:18444"
$IMAGE_PATH = "lab/hello-nexus"
$IMAGE_TAG = "1.0.0"
```

Các ví dụ Bash bên dưới dùng biến môi trường để tránh lặp hostname. Khi chạy trên PowerShell, thay biến theo cú pháp `$NEXUS_REGISTRY` hoặc nhập giá trị cụ thể.

### 2.3. Kiểm tra DNS và TLS trước khi cấu hình repository

Xác nhận hostname phân giải đến reverse proxy hoặc máy chủ Nexus đúng. Kiểm tra cổng endpoint mở từ cả máy build và máy triển khai. Với Linux Docker Engine, CA nội bộ có thể được cài cho registry cụ thể tại:

```text
/etc/docker/certs.d/registry.lab.example.net:18444/ca.crt
```

Tên thư mục phải khớp chính xác hostname và port mà Docker client dùng. Sau khi cập nhật trust store, khởi động lại Docker daemon nếu nền tảng yêu cầu. Với Docker Desktop, cài CA theo cơ chế trust certificate của hệ điều hành/Docker Desktop và khởi động lại Docker Desktop nếu cần.

Kiểm tra certificate và SNI từ máy build:

```bash
openssl s_client \
  -connect registry.lab.example.net:18444 \
  -servername registry.lab.example.net \
  -showcerts </dev/null
```

Certificate cần có SAN khớp `registry.lab.example.net`, còn hạn và có chain mà Docker daemon tin cậy. Nếu endpoint nằm sau reverse proxy, kiểm tra proxy gửi đúng `Host` và forwarded headers, đồng thời không rewrite sai Docker API path.

## 3. Tạo Docker hosted repository trong Nexus

Đăng nhập giao diện Nexus bằng tài khoản quản trị và thực hiện:

1. Mở **Administration → Repositories**.
2. Chọn **Create repository**.
3. Chọn loại **docker (hosted)**.
4. Đặt tên repository, ví dụ `docker-hosted`.
5. Chọn blob store phù hợp với môi trường lab.
6. Cấu hình Docker connector. Với mô hình dùng port riêng, nhập một cổng chưa được dịch vụ khác sử dụng, ví dụ HTTPS connector `18444` nếu Nexus đã được cấu hình TLS phù hợp. Nếu dùng reverse proxy, cấu hình connector backend theo sơ đồ đã chọn và chỉ cho proxy truy cập cổng đó.
7. Chọn deployment policy. Với release image, ưu tiên **Disable redeploy** để tag đã phát hành không bị ghi đè ngoài ý muốn. Nếu lab cần thử push lại cùng tag, tạo repository thử nghiệm riêng và ghi rõ chính sách đó.
8. Lưu repository và kiểm tra trạng thái hoạt động.

Tên `docker-hosted` là tên cấu hình trong Nexus. Khi dùng connector port riêng, Docker client thường dùng hostname/port connector làm registry authority; tên repository không cần lặp lại trong image path. Ví dụ image path sẽ là `registry.lab.example.net:18444/lab/hello-nexus:1.0.0`, không phải `registry.lab.example.net:18444/repository/docker-hosted/...`.

Nếu triển khai Docker qua reverse proxy thay vì connector port trực tiếp, đường dẫn image phụ thuộc chiến lược routing đã cấu hình (port mapping, subdomain/host mapping hoặc path-based routing). Hãy dùng đúng endpoint mà quản trị viên công bố và kiểm tra tài liệu Docker reverse proxy của đúng phiên bản Nexus. Không trộn path của REST API hoặc giao diện web với Docker registry endpoint.

### 3.1. Kiểm tra repository và connector

Sau khi lưu, xác nhận:

- Repository có format Docker và type hosted.
- Connector port không xung đột với cổng ứng dụng Nexus hoặc dịch vụ khác.
- Endpoint từ máy build kết nối được qua TLS.
- Blob store được chọn và còn đủ dung lượng.
- Deployment policy phù hợp với tag release.
- Reverse proxy/firewall chuyển tiếp đúng port, method, header và body lớn nếu có.

Nếu repository không khởi động hoặc connector không bind được port, xem log Nexus và kiểm tra port conflict trước khi thay đổi firewall. Không mở port quản trị Nexus ra Internet chỉ để Docker client có thể push image.

## 4. Bật Docker Bearer Token Realm và cấp quyền

Docker client dùng quy trình xác thực registry theo Bearer Token. Trong Nexus, cần bật **Docker Bearer Token Realm** để Docker client có thể thực hiện `docker login` và nhận token phù hợp.

1. Mở **Administration → Security → Realms**.
2. Tìm **Docker Bearer Token Realm** trong danh sách Available.
3. Chuyển realm sang danh sách Active và lưu cấu hình.
4. Nếu hệ thống đã dùng các realm khác, giữ nguyên các realm cần thiết và kiểm tra thứ tự theo tài liệu xác thực của phiên bản Nexus.

### 4.1. Tạo user/role cho lab

Tạo một user chuyên dụng, ví dụ `lab-docker-publisher`, hoặc dùng service account được quản lý bởi hệ thống CI. Không dùng tài khoản admin trong Docker login hoặc pipeline.

Tạo role chỉ cấp quyền trên repository `docker-hosted`. Các privilege phổ biến có dạng:

| Privilege | Mục đích |
|---|---|
| `nx-repository-view-docker-docker-hosted-browse` | Duyệt repository và metadata |
| `nx-repository-view-docker-docker-hosted-read` | Pull image/manifest/layer |
| `nx-repository-view-docker-docker-hosted-add` | Push nội dung mới |
| `nx-repository-view-docker-docker-hosted-edit` | Cập nhật metadata/nội dung theo thao tác được repository hỗ trợ |

Gán quyền browse/read cho nhóm chỉ pull. Gán thêm add/edit cho publisher cần push. Tên privilege phải khớp repository name và loại repository thực tế; kiểm tra danh sách privilege được Nexus tạo cho repository trong giao diện. Không cấp quyền delete hoặc quyền quản trị toàn hệ thống cho pipeline nếu không cần.

Nếu Docker push bị 403 trong khi login thành công, kiểm tra quyền add/edit trên đúng repository. `docker login` thành công chỉ chứng minh bước xác thực registry; nó không chứng minh user có quyền push vào repository.

## 5. Tạo image mẫu

Tạo một thư mục lab, ví dụ `nexus-docker-lab`, với hai file sau.

**Dockerfile**

```dockerfile
FROM nginx:alpine
COPY index.html /usr/share/nginx/html/index.html
```

**index.html**

```html
<!doctype html>
<html lang="vi">
<head><meta charset="utf-8"><title>Nexus Docker Lab</title></head>
<body>
  <h1>Image da duoc publish qua Nexus</h1>
  <p>Artifact: lab/hello-nexus</p>
  <p>Version: 1.0.0</p>
</body>
</html>
```

Image nền `nginx:alpine` cần có sẵn trên máy hoặc được pull từ nguồn tin cậy trước khi build. Nếu tổ chức yêu cầu mọi dependency đi qua Nexus, cấu hình Docker proxy/group repository cho image nền và pull từ endpoint group được phê duyệt. Lab này tập trung vào push/pull image nội bộ qua Docker hosted repository.

Build image:

```bash
docker build -t nexus-lab-web:1.0.0 .
docker image inspect nexus-lab-web:1.0.0
```

Ghi lại trường `Id` từ `docker image inspect`; đây là image config ID, hữu ích để so sánh image local trước và sau khi pull. Nó khác manifest digest do registry trả về.

## 6. Đăng nhập và tag image cho Nexus

### 6.1. Đăng nhập

Đăng nhập bằng endpoint registry đã cấu hình:

```bash
docker login registry.lab.example.net:18444
```

Docker CLI sẽ hỏi username và password/token. Nhập credential của `lab-docker-publisher` hoặc service account. Tránh đặt password trực tiếp trong command line vì có thể bị lưu trong shell history hoặc lộ qua danh sách process. Trong CI/CD, dùng secret store hoặc credential binding của nền tảng build.

Kết quả mong đợi là `Login Succeeded`. Docker lưu credential theo cơ chế credential store/helper của môi trường. Không commit `config.json` chứa thông tin xác thực vào repository mã nguồn.

### 6.2. Tag image

Gắn tag có hostname/port của registry:

```bash
docker tag nexus-lab-web:1.0.0 \
  registry.lab.example.net:18444/lab/hello-nexus:1.0.0
```

Kiểm tra tag:

```bash
docker images registry.lab.example.net:18444/lab/hello-nexus
```

Docker image reference có cấu trúc:

```text
<registry-host>:<port>/<image-path>:<tag>
```

Với ví dụ trên:

- Registry host: `registry.lab.example.net`
- Port: `18444`
- Image path: `lab/hello-nexus`
- Tag: `1.0.0`

Không thêm `https://` vào image reference hoặc `docker login` authority. Docker tự dùng HTTPS mặc định khi registry không được cấu hình là insecure.

## 7. Push image lên Nexus

Chạy:

```bash
docker push registry.lab.example.net:18444/lab/hello-nexus:1.0.0
```

Docker client upload các layer chưa có trên registry rồi publish manifest/tag. Khi push thành công, output thường hiển thị digest của manifest, ví dụ `sha256:...`. Lưu digest này vào biên bản lab.

Kiểm tra trong Nexus:

1. Mở **Browse** và chọn repository `docker-hosted`.
2. Tìm component/image `lab/hello-nexus` và tag `1.0.0`.
3. Kiểm tra asset/manifest xuất hiện, thời điểm cập nhật và kích thước nếu giao diện cung cấp.
4. So sánh digest từ output `docker push` với thông tin registry hiển thị nếu có.

Nếu repository không xuất hiện image, kiểm tra Docker client đã push đúng hostname/port, connector có map tới đúng repository và push không bị reverse proxy chuyển nhầm sang Nexus web port.

## 8. Pull image từ Nexus và xác minh

### 8.1. Pull lại từ registry

Để kiểm tra registry thực sự lưu và phân phối image, thực hiện pull bằng đúng image reference:

```bash
docker pull registry.lab.example.net:18444/lab/hello-nexus:1.0.0
```

Để có bằng chứng mạnh hơn, dùng một Docker daemon sạch trên máy triển khai hoặc runner khác chưa từng có image này. Nếu dùng cùng máy lab, có thể xóa tag Nexus local trước khi pull:

```bash
docker image rm registry.lab.example.net:18444/lab/hello-nexus:1.0.0
docker pull registry.lab.example.net:18444/lab/hello-nexus:1.0.0
```

Không dùng `docker system prune -a` trên máy dùng chung để làm sạch bài test; lệnh này có thể xóa image/cache phục vụ workload khác. Dùng runner/daemon riêng là cách kiểm chứng tốt hơn.

### 8.2. So sánh image ID và digest

Sau pull, kiểm tra image ID:

```bash
docker image inspect \
  --format '{{.Id}}' \
  registry.lab.example.net:18444/lab/hello-nexus:1.0.0
```

Image ID phải khớp ID đã ghi nhận từ image build ban đầu nếu nội dung image không thay đổi. Digest manifest do registry công bố là một định danh khác với image config ID; hãy lưu riêng digest từ output push hoặc lệnh kiểm tra manifest được Docker client hỗ trợ.

Kiểm tra metadata image:

```bash
docker image inspect \
  registry.lab.example.net:18444/lab/hello-nexus:1.0.0
```

Xác nhận repository tag đúng, architecture/OS đúng và image config tương ứng với bản build vừa publish.

### 8.3. Chạy container smoke test

Chạy container từ image đã pull:

```bash
docker run -d --rm \
  --name nexus-lab-check \
  -p 8088:80 \
  registry.lab.example.net:18444/lab/hello-nexus:1.0.0
```

Kiểm tra nội dung HTTP:

```bash
curl -fsS http://localhost:8088/
```

Kết quả phải chứa nội dung trang `Nexus Docker Lab`. Sau khi kiểm tra, dừng container:

```bash
docker stop nexus-lab-check
```

Nếu không truy cập được cổng 8088, kiểm tra container status, log, port mapping và firewall local. Nếu container chạy nhưng trả trang mặc định của NGINX, kiểm tra `index.html` có được copy vào đúng path trong image và build context có chứa file đó.

## 9. Kiểm thử phiên bản mới và chính sách tag

Sửa `index.html` để hiển thị version `1.0.1`, build image mới, tag và push:

```bash
docker build -t nexus-lab-web:1.0.1 .
docker tag nexus-lab-web:1.0.1 \
  registry.lab.example.net:18444/lab/hello-nexus:1.0.1
docker push registry.lab.example.net:18444/lab/hello-nexus:1.0.1
docker pull registry.lab.example.net:18444/lab/hello-nexus:1.0.1
```

Xác nhận tag `1.0.0` vẫn pull được và tag `1.0.1` chứa nội dung mới. Nếu repository dùng Disable redeploy, push lại cùng tag đã tồn tại cần bị từ chối theo policy; đây là hành vi mong muốn đối với release bất biến. Khi cần sửa image, build version/tag mới thay vì ghi đè tag đã phát hành.

Trong quy trình release, lưu đồng thời:

- Image reference có tag, ví dụ `registry.lab.example.net:18444/lab/hello-nexus:1.0.1`.
- Manifest digest do registry trả về.
- Commit SHA hoặc build number tạo ra image.
- Thời điểm push, pipeline/job và tài khoản/service account thực hiện.
- Kết quả pull và smoke test ở môi trường triển khai.

Đối với deploy production, cân nhắc pin image bằng digest `image@sha256:...` để bảo đảm cùng một nội dung được triển khai khi tag có thể thay đổi. Tag giúp con người đọc phiên bản; digest xác định chính xác manifest.

## 10. Tích hợp vào CI/CD

Pipeline cần thực hiện các bước tương tự lab nhưng credential phải được cấp từ secret store và quyền của service account chỉ giới hạn vào repository cần thiết.

Ví dụ Bash minh họa:

```bash
set -euo pipefail

REGISTRY="registry.lab.example.net:18444"
IMAGE="${REGISTRY}/team-a/payment-api"
TAG="${GIT_COMMIT_SHA}"

printf '%s' "$NEXUS_DOCKER_PASSWORD" | \
  docker login "$REGISTRY" \
    --username "$NEXUS_DOCKER_USERNAME" \
    --password-stdin

docker build -t "${IMAGE}:${TAG}" .
docker push "${IMAGE}:${TAG}"

docker logout "$REGISTRY"
```

Ví dụ giả định runner có biến `NEXUS_DOCKER_USERNAME`, `NEXUS_DOCKER_PASSWORD` và `GIT_COMMIT_SHA` do CI secret/context cung cấp. Không ghi giá trị thật vào YAML pipeline hoặc output. Tên image path cần được tổ chức thống nhất với team/project và role repository tương ứng.

Pipeline release có thể thêm bước kiểm tra:

1. Xác minh push exit code thành công.
2. Thu digest từ output hoặc công cụ registry được tổ chức phê duyệt.
3. Pull image trên runner/deployment test sạch.
4. Chạy smoke test hoặc scan image theo policy.
5. Publish metadata release gồm tag, digest, commit và build URL.
6. Logout và bảo đảm credential không còn trong workspace dùng chung.

Không dùng tài khoản admin hoặc token cá nhân dài hạn trong CI. Cấp service account riêng, rotate credential và thu hồi quyền khi pipeline/người sở hữu không còn sử dụng.

## 11. Chẩn đoán lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| `x509: certificate signed by unknown authority` | Docker daemon không tin CA của registry hoặc proxy không gửi full chain | Cài CA vào trust store của Docker host/daemon; kiểm tra SAN và chain; khởi động lại daemon nếu cần |
| `no basic auth credentials` hoặc `unauthorized: authentication required` | Chưa login, credential sai, Docker Bearer Token Realm chưa active hoặc token hết hạn | Kiểm tra realm, endpoint authority, credential và thời gian hệ thống; login lại |
| `denied: requested access to the resource is denied` hoặc HTTP 403 | User thiếu browse/read/add/edit hoặc role gắn sai repository | Kiểm tra privilege trên đúng Docker hosted repository; tách quyền pull và push |
| `connection refused` / timeout | Sai port, connector chưa bind, firewall hoặc DNS sai | Kiểm tra repository connector, port listener, DNS và đường mạng từ client |
| HTTP 404 khi push/pull | Dùng sai registry port/path hoặc proxy route nhầm backend | Xác minh image reference, connector và reverse proxy strategy; không thêm `/repository/<name>` vào port connector mode |
| HTTP 400 khi push manifest | Proxy rewrite body/path/header, Docker API version hoặc repository routing không phù hợp | Kiểm tra request qua reverse proxy, log Nexus và cấu hình Docker connector |
| HTTP 413 hoặc upload timeout | Reverse proxy giới hạn body/timeout quá thấp | Tăng body-size limit và timeout phù hợp; kiểm tra buffering và network throughput |
| Push cùng tag bị từ chối | Deployment policy đang Disable redeploy | Dùng tag/version mới; chỉ bật redeploy ở repository thử nghiệm nếu có lý do |
| Push thành công nhưng image không thấy trong Browse | Push đến connector/repository khác, sai quyền hoặc giao diện đang lọc sai | Kiểm tra endpoint/port, repository name và component path |
| Pull thành công trên máy build nhưng thất bại trên máy deploy | Máy build có cache local; máy deploy thiếu CA, credential hoặc network route | Pull từ daemon sạch; cài trust CA và cấp quyền read cho deployment identity |
| Docker login redirect sai hostname/port | `Host`/`X-Forwarded-Host` không đúng hoặc reverse proxy cấu hình sai | Chuẩn hóa external host/port, forwarded headers và Docker routing theo phiên bản Nexus |

Khi cần chẩn đoán, ghi lại command, endpoint authority, thời điểm, status code và request ID. Không chia sẻ password, token hoặc header `Authorization` trong ticket/log. Kiểm tra log reverse proxy và Nexus theo cùng timestamp để xác định lỗi phát sinh ở client, proxy, connector hay repository.

## 12. Dọn dẹp môi trường lab

Sau khi hoàn thành và lưu bằng chứng:

1. Dừng container `nexus-lab-check` nếu còn chạy.
2. Đăng xuất khỏi registry bằng `docker logout registry.lab.example.net:18444`.
3. Xóa image lab local nếu không cần dùng nữa; không xóa image nền đang được workload khác sử dụng.
4. Xóa repository/user/role lab chỉ khi xác nhận không còn pipeline hoặc người học khác phụ thuộc.
5. Nếu giữ repository lab để học tiếp, ghi lại tag, credential owner, policy redeploy và thời hạn cleanup.

Không xóa blob hoặc file trong thư mục dữ liệu Nexus bằng thao tác filesystem. Nếu cần loại bỏ image lab khỏi Nexus, dùng giao diện/API được hỗ trợ và kiểm tra cleanup/compaction theo quy trình riêng.

## 13. Tiêu chí hoàn thành bài lab

| Hạng mục | Bằng chứng đạt |
|---|---|
| Docker hosted repository | Repository `docker-hosted` hoạt động và có connector/endpoint được xác nhận |
| TLS | Docker daemon kết nối HTTPS mà không tắt xác minh certificate |
| Authentication | `docker login` thành công với user/service account không phải admin |
| Authorization | Publisher push được; user chỉ pull không thể push nếu policy phân quyền như thiết kế |
| Build và tag | Image được build và có image reference đúng hostname/port/path/tag |
| Push | `docker push` hoàn tất; Nexus Browse hiển thị image/tag; digest được ghi nhận |
| Pull | Pull được từ daemon sạch hoặc sau khi xóa tag local có kiểm soát |
| Integrity | Image ID khớp; manifest digest được lưu riêng và không nhầm với image config ID |
| Runtime | Container chạy được và HTTP smoke test trả nội dung mong đợi |
| Versioning | Tag mới được push; tag cũ vẫn pull được; redeploy behavior đúng policy |
| CI/CD | Pipeline dùng secret store, service account tối thiểu quyền và lưu digest/build metadata |

## 14. Bài tập mở rộng

1. Tạo một user chỉ có quyền browse/read và chứng minh user đó pull được nhưng push bị từ chối.
2. Tạo một repository Docker proxy/group để cache image nền được phê duyệt; cấu hình client pull image nền qua endpoint group rồi build image nội bộ.
3. Đặt deployment policy Disable redeploy và thử push lại tag đã có; ghi nhận response và xác nhận tag cũ không bị thay thế.
4. Chuyển endpoint từ connector port sang reverse proxy HTTPS; kiểm tra lại certificate, `Host`, forwarded headers và Docker login.
5. Dùng digest thay cho tag trong manifest triển khai; xác minh deployment kéo đúng image bất biến.
6. Tích hợp image scan và policy gate trước bước promote image sang repository release.

## Tài liệu tham khảo

- [Sonatype - Docker Registry](https://help.sonatype.com/en/docker-registry.html): tạo Docker repository, connector và các chế độ định tuyến.
- [Sonatype - Docker Repository Configuration](https://help.sonatype.com/en/docker-repository-configuration.html): cấu hình Docker hosted/proxy repository.
- [Sonatype - Docker Reverse Proxy Strategies](https://help.sonatype.com/en/docker-repository-reverse-proxy-strategies.html): port mapping, host/subdomain mapping và path-based routing.
- [Sonatype - Authentication](https://help.sonatype.com/en/authentication.html): realm xác thực và cơ chế xác thực client.
- [Sonatype - Privileges](https://help.sonatype.com/en/privileges.html): phân quyền repository theo format và thao tác.
- [Sonatype - Repository Types](https://help.sonatype.com/en/repository-types.html): khác biệt giữa hosted, proxy và group repository.
- [Docker - docker login](https://docs.docker.com/reference/cli/docker/login/): đăng nhập registry và quản lý credential.
- [Docker - docker push](https://docs.docker.com/reference/cli/docker/image/push/): publish image lên registry.
- [Docker - docker pull](https://docs.docker.com/reference/cli/docker/image/pull/): tải image từ registry.
- [Docker - Verify repository client certificates](https://docs.docker.com/engine/security/certificates/): cấu hình CA/certificate trust cho registry.
