# Đẩy image lên registry và chạy lại theo digest

Trong môi trường development, lập trình viên thường chạy `docker build -t my-api:latest .` rồi `docker run my-api:latest`. Nhưng khi chuyển image từ máy build sang máy triển khai, dùng cùng một **tag** chưa chắc chạy cùng một artifact: tag có thể được đẩy lại, registry có thể giữ một manifest mới, máy đích có thể dùng cache khác hoặc chọn manifest cho một kiến trúc CPU khác. Khi release có sự cố, lệnh “quay về tag cũ” cũng không bảo đảm lấy lại chính xác image đã kiểm thử.

Bài thuộc chương **Thực hành tổng hợp** của module Docker về Docker Engine, image/container, Dockerfile, BuildKit, registry, Compose, network, bảo mật chuỗi cung ứng và vận hành/khôi phục. Ta sẽ thực hiện đường đi **build → tag → push → xác định manifest digest → pull theo digest → chạy lại → chứng minh tag có thể thay đổi → triển khai và rollback có bằng chứng**.

Lab chính dùng một API Python nhỏ và một Docker Registry chạy **chỉ ở loopback của một Docker Engine sandbox**. Không cần tài khoản cloud hay đẩy image lên namespace công khai. Phần mở rộng mô tả cách dùng HTTPS registry có xác thực, multi-platform image, Compose và quy trình release production.

**Kết quả học tập:** người học lấy được hai manifest digest khác nhau (`D1` cho v1 và `D2` cho v2), chứng minh tag `:demo` trỏ sang v2 sau khi push lại, nhưng khi chạy `repository@D1` vẫn nhận v1 nếu manifest cũ còn tồn tại. Người học phân biệt registry manifest/index digest với local image ID, kiểm quyền push/pull và lập được kế hoạch lưu giữ artifact để rollback.

> **Nguyên tắc:** Tag là **tên tham chiếu có thể di chuyển**; digest là **định danh theo nội dung manifest/index**. Pin digest giúp chọn đúng đối tượng trong registry, nhưng vẫn cần nguồn tin cậy, platform compatibility, chữ ký/provenance, policy retention và dữ liệu runtime phù hợp.

## 1. Vấn đề cần giải: cùng tag chưa chắc cùng image

Giả sử pipeline A build v1 rồi push:

~~~text
registry.example.com/team/api:release
    └── sha256:D1
~~~

Sau đó pipeline B push v2 vào **cùng tag**:

~~~text
registry.example.com/team/api:release
    └── sha256:D2
~~~

Một máy deploy pull `:release` trước lần push v2, máy khác pull sau đó có thể chạy hai image khác nhau. Ngược lại:

~~~text
registry.example.com/team/api@sha256:D1
~~~

yêu cầu đúng manifest/index có digest `D1` nếu registry vẫn cung cấp nó, không tự chuyển sang `D2` khi tag thay đổi.

~~~mermaid
flowchart LR
    B1["Build v1"] --> M1["Manifest D1"]
    B2["Build v2"] --> M2["Manifest D2"]
    TAG["Tag :release"] -->|"Trước push v2"| M1
    TAG -.->|"Sau push v2"| M2
    PIN["Reference @sha256:D1"] --> M1
    M1 --> R1["Container v1"]
    M2 --> R2["Container v2"]
~~~

Sơ đồ mô tả các **thời điểm khác nhau**, không phải tag đồng thời trỏ hai đối tượng.

### 1.1. Phân biệt các định danh

| Khái niệm | Đối tượng | Lưu ý |
|---|---|---|
| Registry hostname | Máy chủ/endpoint image registry | DNS/TLS và identity phải đúng |
| Repository `team/api` | Không gian lưu các artifact | Có quyền push/pull riêng |
| Tag `:v1`, `:demo`, `:latest` | Tên tham chiếu manifest/index | Có thể retarget nếu policy cho phép |
| `@sha256:<64 hex>` | Digest manifest hoặc OCI index | Đổi nội dung đổi digest; có thể bị xóa theo retention |
| Image ID từ `docker image inspect .Id` | Hash image config của local Engine | **Không tự bằng** manifest digest |
| OCI image index | Danh sách manifests cho các platforms | Digest của index khác digest platform manifest |
| Layer digest | Nội dung layer blob | Khác manifest/index digest |
| Container ID | Instance chạy cụ thể | Thay khi recreate |
| Compose image reference | Ý định chọn image | Không chứng minh instance đã chạy digest nào |

**Không điền local image ID vào `repository@sha256:...` nếu chưa chứng minh đó là registry manifest digest.** Cả hai dùng SHA-256 nhưng định danh những đối tượng khác nhau.

### 1.2. Tại sao dùng digest?

- **Tái lập:** reference `@sha256` chọn cùng manifest/index content.
- **Kiểm toán:** liên kết đúng artifact với source commit, builder, SBOM, scan, signature và approval.
- **Promotion:** tránh build lại cho production khiến bytes thay đổi.
- **Rollback:** lưu reference v1 để yêu cầu đúng manifest cũ.
- **Chẩn đoán:** so sánh release record với image thực trong Engine.
- **Chuỗi cung ứng:** ký/xác minh artifact đã được duyệt trước khi deploy.

Digest **không khóa** runtime environment, data volumes, DB schema, DNS, host kernel, secrets và cấu hình CPU/RAM. Chọn đúng image là điều kiện cần nhưng chưa đủ để rollback ứng dụng.

## 2. Mục tiêu lab và phạm vi được phép

### 2.1. Yêu cầu môi trường

- Docker Engine chạy Linux containers, Docker CLI và khả năng build image từ Dockerfile.
- Có thể pull `python:3.12-alpine` và `registry:2` từ nguồn được cho phép, hoặc chúng đã được cấp phát hợp lệ.
- Có quyền tạo registry container, một named volume lab và hai API containers trên **Engine sandbox riêng**.
- Host loopback ports **5005, 18091 và 18092** chưa được sử dụng; nếu trùng, chọn ports khác và sửa nhất quán.
- Docker CLI, registry container và lệnh push/pull phải thực hiện tới **cùng Engine sandbox**, có thể dùng `127.0.0.1:5005` để truy cập registry.
- Với Windows/macOS Docker Desktop, local port forwarding của VM/WSL cần được kiểm. Với remote Docker context, `localhost` laptop và daemon host **khác nhau**.
- Một thư mục mới chỉ chứa các file lab, không bao gồm code/secrets từ production.

### 2.2. Những thao tác không làm

- Không push image lên Docker Hub/registry doanh nghiệp khi chưa có quyền.
- Không sửa Docker daemon `insecure-registries` để mở HTTP registry cho cả mạng.
- Không tắt TLS verification trên HTTPS registry thật.
- Không đưa registry token vào Dockerfile, build-arg, command history, image hoặc Git.
- Không dùng `--privileged`, host networking hoặc mount Docker socket để chữa lỗi push/pull.
- Không xóa artifact, volume hay container ngoài tên thuộc lab đã xác nhận.
- Không đẩy lại mutable tag ở repository production có chính sách immutable.
- Không chạy `docker system prune -a --volumes` làm cleanup.

### 2.3. Vì sao chọn loopback HTTP?

Docker Engine trong nhiều cấu hình xử lý insecure registry ở dải **127.0.0.0/8** cho mục đích development. Registry lab chỉ được publish:

~~~text
127.0.0.1:5005 (Docker host) → registry container:5000
~~~

Đây **không phải** cấu hình cho registry production. Nếu Engine sandbox không chấp nhận HTTP loopback, **dừng hoặc dùng HTTPS registry đã được cấp phép**; không sửa chính sách daemon production và không bind cổng 5005 ra mọi interface.

## 3. Luồng build, push và pull theo digest

~~~mermaid
flowchart TB
    SRC["app.py + Dockerfile"] --> BUILD["docker build / BuildKit"]
    BUILD --> LOCAL["Local repo:demo"]
    LOCAL --> PUSH["docker push"]
    PUSH --> REG["Registry loopback 127.0.0.1:5005"]
    REG --> TAG["Tag :demo → D1 hoặc D2"]
    REG --> PULL["docker pull repo@sha256:D1"]
    PULL --> RUN["docker run --pull=always @D1"]
    RUN --> HTTP["curl 127.0.0.1:18091"]
    REG --> CD["Compose pinned image@digest"]
~~~

- `build` tạo artifact trong builder/Engine; `tag` đặt tên tham chiếu local.
- `push` gửi blobs/manifest và cập nhật tag theo registry policy.
- `pull` lấy manifest/layers về Engine đích (có thể tái sử dụng blobs đã cache).
- `run` tạo container instance từ image.
- `repository@sha256` chọn manifest/index, không phải local image ID.
- `docker compose up` có thể recreate container để áp dụng image/config khác; `restart` không phải thao tác đổi image.

## 4. Tạo mã ứng dụng lab

Trong thư mục riêng tên `docker-registry-digest-lab`, tạo hai file:

~~~text
docker-registry-digest-lab/
├── app.py
└── Dockerfile
~~~

Không đặt data production, `.env` chứa secret, SSH keys hoặc credentials vào build context.

### 4.1. `app.py`

~~~python
import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

VERSION = os.environ.get("APP_VERSION", "unset")


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path not in ("/", "/healthz"):
            self.send_error(404)
            return

        body = json.dumps(
            {"status": "ok", "version": VERSION},
            separators=(",", ":"),
        ).encode("utf-8") + b"\n"

        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


if __name__ == "__main__":
    server = ThreadingHTTPServer(("0.0.0.0", 8080), Handler)
    print(f"listen=0.0.0.0:8080 version={VERSION}", flush=True)
    server.serve_forever()
~~~

Endpoint `/` và `/healthz` trả JSON có trường `version`. API không dùng DB, secrets, volume hoặc dependency khác. Python `http.server` chỉ dành cho lab nội bộ, không phải HTTP server production.

### 4.2. `Dockerfile`

~~~dockerfile
FROM python:3.12-alpine

ARG APP_VERSION=v1
ENV APP_VERSION=${APP_VERSION} \
    PYTHONDONTWRITEBYTECODE=1

WORKDIR /app
COPY --chown=10001:10001 app.py /app/app.py

USER 10001:10001
EXPOSE 8080

HEALTHCHECK --interval=10s --timeout=3s --start-period=5s --retries=3 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8080/healthz',timeout=2).close()"

STOPSIGNAL SIGTERM
CMD ["python", "-u", "/app/app.py"]
~~~

- `APP_VERSION` là dữ liệu không nhạy cảm, dùng để tạo hai image versions v1/v2. Không dùng `ARG`/`ENV` để cấp password.
- `COPY --chown` và `USER` cho phép chạy non-root.
- `EXPOSE 8080` chỉ là metadata, không publish host port.
- `HEALTHCHECK` kiểm local loopback của container, **không chứng minh** ingress/registry hoạt động.
- `STOPSIGNAL` định nghĩa tín hiệu dừng; server demo chưa có cơ chế production traffic drain.
- Base image đang dùng tag tiện cho học tập; production cần review/pin base digest.

### 4.3. Build context phải được kiểm

`docker build .` gửi build context tới builder tương ứng; trong lab nó chỉ gồm hai file. Dự án thật nên có `.dockerignore` bỏ `.git`, logs, keys, `.env`, artifacts và data không cần thiết. `.dockerignore` giảm dữ liệu đưa vào builder nhưng không thay secret management.

## 5. Preflight Engine, names và host ports

~~~bash
docker context show
docker version
docker info --format 'name={{.Name}} os={{.OperatingSystem}} arch={{.Architecture}}'
docker ps -a
docker volume ls
~~~

Xác nhận **không có tài nguyên của người khác** mang các tên dự kiến:

~~~text
Container: digest-lab-registry
Container: digest-lab-v1
Container: digest-lab-v2
Named volume: digest-lab-registry-data
Repository: 127.0.0.1:5005/digest-lab/api
Host ports: 5005, 18091, 18092
~~~

Nếu tên trùng, chọn namespace mới và cập nhật toàn bộ lệnh; không xóa container/volume không phải của mình.

Kiểm loopback nếu chưa có registry lab:

~~~bash
# Kết nối này thường fail trước khi lab registry được tạo.
curl -i --connect-timeout 2 http://127.0.0.1:5005/v2/
~~~

Nếu nhận response từ một registry đã có, **không tạo registry khác trên port này**. Đối với Engine remote, chạy phép kiểm từ vị trí **Docker host** phù hợp, không suy từ localhost laptop.

## 6. Khởi động registry chỉ trên loopback

Chỉ trên Engine sandbox đã kiểm tra:

~~~bash
docker run -d \
  --name digest-lab-registry \
  --restart no \
  --publish 127.0.0.1:5005:5000 \
  --volume digest-lab-registry-data:/var/lib/registry \
  registry:2
~~~

Lệnh tạo một registry container và named volume riêng. Volume giữ blobs/manifests qua quá trình thay tag hoặc restart registry; nó **không phải bản backup off-host**.

### 6.1. Kiểm registry hoạt động

~~~bash
docker ps --filter name=digest-lab-registry
docker logs --tail 30 digest-lab-registry
docker port digest-lab-registry 5000
curl -i --connect-timeout 3 http://127.0.0.1:5005/v2/
~~~

Registry V2 bình thường thường trả HTTP 200 cho `GET /v2/` với body `{}` hoặc rỗng tùy bản phân phối. Nếu không nhận được phản hồi, kiểm đúng Engine/host/network trước. Trên PowerShell dùng `curl.exe` nếu `curl` bị ánh xạ thành cmdlet.

### 6.2. Không mở HTTP registry ra ngoài

Local registry trong bài **không có auth và không dùng HTTPS**. Vì vậy mapping là loopback-only:

~~~text
HOST_BIND_IP=127.0.0.1
HOST_PORT=5005
CONTAINER_PORT=5000
~~~

Không đổi thành `0.0.0.0:5005:5000` để chạy từ laptop khác hoặc qua LAN. Docker Desktop/remote Engine có thể có khác biệt port forwarding; nếu không thể kết nối, dừng để điều chỉnh topology lab **trong phạm vi được phép**, không mở một dịch vụ upload image không xác thực ra Internet.

Nếu `docker push` trả thông báo kiểu `http: server gave HTTP response to HTTPS client`, Engine có thể không chấp nhận HTTP endpoint. **Không thêm insecure-registries CIDR trên production**. Dùng sandbox phù hợp hoặc HTTPS registry do người quản trị cung cấp.

## 7. Build v1 và gắn image tag đích

Trong thư mục có `Dockerfile` và `app.py`. Với Linux/macOS Bash/WSL:

~~~bash
REPO="127.0.0.1:5005/digest-lab/api"
REF="${REPO}:demo"

docker build --build-arg APP_VERSION=v1 -t "${REF}" .
docker image inspect "${REF}" \
  --format 'local_image_id={{.Id}} platform={{.Os}}/{{.Architecture}}'
~~~

`docker build` tạo image local, chưa gửi dữ liệu đến registry. `APP_VERSION=v1` được đưa vào environment image nên API có thể xuất v1 khi chạy.

Với **Windows PowerShell**, thay cách gán biến Bash bằng:

~~~powershell
$ref = "127.0.0.1:5005/digest-lab/api:demo"
docker build --build-arg APP_VERSION=v1 -t $ref .
docker image inspect $ref --format '{{.Id}} {{.Os}}/{{.Architecture}}'
~~~

Hai câu lệnh tạo image với full reference:

~~~text
registry endpoint: 127.0.0.1:5005
repository path:  digest-lab/api
tag:              demo
~~~

### 7.1. Tag local khác với push

`docker image ls` chỉ thể hiện các image references trên Engine đó. `docker tag SOURCE TARGET` gắn thêm tên cho **cùng image** trong image store, nhưng không tạo manifest trên registry.

Ví dụ kỹ thuật độc lập:

~~~bash
# Chỉ có tác dụng nếu local image digest-lab-api:v1 thật sự tồn tại:
docker tag digest-lab-api:v1 127.0.0.1:5005/digest-lab/api:demo
~~~

Lab này build thẳng vào full reference nên không cần tag lại. Để đưa artifact lên server, **phải dùng `docker push`**.

### 7.2. Chú ý builder khi dùng Buildx

Với `docker buildx build` và builder chạy kiểu `docker-container`, output build có thể nằm trong builder cache mà **không tự load vào local image store**. Cần chọn output thích hợp, chẳng hạn `--load` cho single-platform image hoặc `--push` khi được phép đẩy trực tiếp. Không coi “BuildKit build success” là bằng chứng image đã xuất hiện trên registry.

## 8. Push v1 và ghi nhận manifest digest D1

Bash:

~~~bash
docker push "${REF}"
~~~

PowerShell:

~~~powershell
docker push $ref
~~~

Trong log `docker push`, tìm dòng tổng kết tương tự:

~~~text
demo: digest: sha256:<D1_IS_64_REAL_HEX_CHARACTERS> size: <MANIFEST_BYTES>
~~~

Đây chỉ là **hình thức output**. Digest thật gồm tiền tố `sha256:` và **64 ký tự hex**; nó phải lấy từ kết quả push/registry của chính bạn, không copy placeholder.

Phiếu ghi lại:

~~~text
Repository: 127.0.0.1:5005/digest-lab/api
Tag: demo
Build arg: APP_VERSION=v1
Registry manifest digest D1: sha256:<64-hex-từ-output-push>
Build platform: <linux/amd64-hoặc-linux/arm64>
Build time / source revision: [điền]
Docker context / Engine identity: [điền]
~~~

### 8.1. RepoDigests là bằng chứng đối chứng

~~~bash
docker image inspect "${REF}" --format '{{json .RepoDigests}}'
~~~

Kết quả có thể chứa:

~~~text
["127.0.0.1:5005/digest-lab/api@sha256:<digest>"]
~~~

`RepoDigests` là danh sách reference theo digest Engine biết. Cùng image có thể có **nhiều** RepoDigests do đã push/pull từ các repositories khác. Hãy chọn entry đúng registry/repository; không mặc định lấy entry đầu.

### 8.2. Tìm digest bằng Registry HTTP API

Trên host thực có quyền truy cập loopback registry:

~~~bash
curl -sSI \
  -H 'Accept: application/vnd.oci.image.manifest.v1+json, application/vnd.docker.distribution.manifest.v2+json, application/vnd.oci.image.index.v1+json, application/vnd.docker.distribution.manifest.list.v2+json' \
  http://127.0.0.1:5005/v2/digest-lab/api/manifests/demo
~~~

Header `Docker-Content-Digest: sha256:...` nếu được registry trả về là digest của **representation manifest/index đã chọn**. Registry/Accept media type hoặc cách chuyển đổi manifest có thể làm kết quả khác khi truy vấn loại manifest khác. Vì vậy khi so sánh cần lưu **request media type và response**.

Nếu Docker Registry API được bảo vệ bằng auth/TLS ở môi trường thật, cần làm theo cơ chế challenge/token của registry, **không** bỏ authentication để tiện kiểm manifest.

### 8.3. Kiểm tham chiếu v1 trước bước tiếp

~~~text
[ ] Push kết thúc exit code 0
[ ] Repo path đúng registry lab
[ ] D1 là sha256 với 64 ký tự hex
[ ] App version expected là v1
[ ] Registry còn cung cấp image manifest/index D1
[ ] Có quyền pull từ Engine sandbox
~~~

Chưa có D1 thật thì **dừng**, không chuyển sang bước run `@sha256` bằng cách dùng image ID local hoặc digest placeholder.

## 9. Pull và chạy v1 **theo digest D1**

### 9.1. Gán chính xác digest đã đọc được

Với Bash/WSL/macOS, **thay placeholder bằng D1 thật**:

~~~bash
D1="sha256:REPLACE_WITH_EXACT_64_HEX_DIGEST_V1"
PIN_V1="${REPO}@${D1}"
printf 'pinned_v1=%s\n' "${PIN_V1}"
~~~

Với PowerShell:

~~~powershell
$d1 = "sha256:REPLACE_WITH_EXACT_64_HEX_DIGEST_V1"
$pinV1 = "127.0.0.1:5005/digest-lab/api@" + $d1
Write-Output $pinV1
~~~

Giá trị sau khi thay phải đúng dạng:

~~~text
127.0.0.1:5005/digest-lab/api@sha256:0123...(64 hex)
~~~

**Lưu ý:** `:demo` không cần xuất hiện trong pinned reference. Nếu muốn vừa giữ tag vừa giữ digest, OCI/Docker image reference còn có dạng `repository:tag@sha256:...`, trong đó digest mới là selector quyết định nội dung khi được resolver hỗ trợ; lab dùng `repository@sha256` để tránh nhầm lẫn.

### 9.2. Pull artifact cụ thể

Bash:

~~~bash
docker pull "${PIN_V1}"
~~~

PowerShell:

~~~powershell
docker pull $pinV1
~~~

Nếu thành công, Docker đã có thể lấy manifest/layers đúng digest từ registry hoặc xác nhận các blobs tương ứng trong content store. Có thể không tải lại tất cả layer khi cache đã có; **điều đó không làm mất ý nghĩa lựa chọn manifest theo digest**.

### 9.3. Run v1 qua pinned reference

Bash:

~~~bash
docker run --pull=always -d --rm \
  --name digest-lab-v1 \
  --publish 127.0.0.1:18091:8080 \
  "${PIN_V1}"
~~~

PowerShell:

~~~powershell
docker run --pull=always -d --rm --name digest-lab-v1 -p 127.0.0.1:18091:8080 $pinV1
~~~

`--pull=always` yêu cầu Docker kiểm/pull reference từ registry trước khi tạo container; nó giúp phép thử rõ ràng hơn việc chỉ chạy một image đã có local cache. Với một số Engine/registry, việc xác thực nội dung vẫn có thể tái dùng cached blobs.

### 9.4. Kiểm HTTP và runtime evidence

Từ Docker host có published port:

~~~bash
docker ps --filter name=digest-lab-v1
docker logs --tail 20 digest-lab-v1
curl -i http://127.0.0.1:18091/healthz
~~~

Kỳ vọng có JSON chứa:

~~~json
{"status":"ok","version":"v1"}
~~~

App có thể chưa ready ngay khi `docker run -d` hoàn tất; kiểm logs/health rồi retry có giới hạn. Trên PowerShell dùng `curl.exe -i ...`.

Đối chiếu reference mà container được tạo từ:

~~~bash
docker inspect digest-lab-v1 \
  --format 'requested_image={{.Config.Image}} image_config_id={{.Image}}'
~~~

`Config.Image` thường là image reference truyền khi tạo container; `.Image` là **image configuration ID**. Không diễn giải `.Image` như registry manifest digest D1. Kết luận đúng cần ghép **pinned reference + bằng chứng registry + actual container**.

### 9.5. Định nghĩa “chạy lại”

Có hai thao tác khác nhau:

- **Restart cùng container:** `docker restart digest-lab-v1` dừng/khởi động instance đã tạo; nó **không pull lại tag và không chọn image khác**.
- **Recreate từ pinned image:** dừng container rồi `docker run --pull=always ... repo@D1` (hoặc Compose recreate với image pin) tạo instance mới có cùng manifest target.

Trong bài này, mục tiêu “chạy lại theo digest” là **recreate từ reference có digest xác định**, không chỉ restart một container cũ.

## 10. Build v2 và cố ý chuyển mutable tag `:demo`

### 10.1. Thay đổi nội dung image bằng build arg

Trong cùng thư mục app/Dockerfile, giữ nguyên source và build lại với `APP_VERSION=v2`:

~~~bash
docker build --build-arg APP_VERSION=v2 -t "${REF}" .
docker push "${REF}"
~~~

Trong PowerShell:

~~~powershell
docker build --build-arg APP_VERSION=v2 -t $ref .
docker push $ref
~~~

**Đây là minh họa tag mutable trên registry lab**, không phải khuyến nghị overwrite release tag production. Registry có tag immutability sẽ từ chối thay đổi; đó là một chính sách bảo vệ tốt.

### 10.2. Ghi nhận digest D2

Lấy digest từ dòng `docker push` lần thứ hai:

~~~text
demo: digest: sha256:<D2_IS_64_REAL_HEX_CHARACTERS> size: <MANIFEST_BYTES>
~~~

Trong Bash:

~~~bash
D2="sha256:REPLACE_WITH_EXACT_64_HEX_DIGEST_V2"
PIN_V2="${REPO}@${D2}"
printf 'D1=%s\nD2=%s\n' "${D1}" "${D2}"
~~~

Kết quả mong đợi `D1 != D2` vì `APP_VERSION` đã chuyển từ `v1` sang `v2`, làm thay đổi image config và manifest; nếu bằng nhau, kiểm `Dockerfile`, build args, builder output và registry before/after thay vì giả định phép thử đạt.

PowerShell:

~~~powershell
$d2 = "sha256:REPLACE_WITH_EXACT_64_HEX_DIGEST_V2"
$pinV2 = "127.0.0.1:5005/digest-lab/api@" + $d2
Write-Output $d1
Write-Output $d2
~~~

### 10.3. Kiểm tag hiện trỏ v2

~~~bash
# Manifest digest từ registry tag 'demo' được kỳ vọng là D2.
curl -sSI \
  -H 'Accept: application/vnd.oci.image.manifest.v1+json, application/vnd.docker.distribution.manifest.v2+json' \
  http://127.0.0.1:5005/v2/digest-lab/api/manifests/demo
~~~

Tag `demo` sau push v2 **trỏ tới artifact v2**. Trong registry cụ thể, tag mutation có thể bị policy chặn, và có thể có caching/content negotiation; cần đọc response và log push trước khi kết luận.

### 10.4. Chạy container mới bằng mutable tag

Bash:

~~~bash
docker run --pull=always -d --rm \
  --name digest-lab-v2 \
  --publish 127.0.0.1:18092:8080 \
  "${REF}"
curl -i http://127.0.0.1:18092/healthz
~~~

PowerShell:

~~~powershell
docker run --pull=always -d --rm --name digest-lab-v2 -p 127.0.0.1:18092:8080 $ref
curl.exe -i http://127.0.0.1:18092/healthz
~~~

Kỳ vọng body:

~~~json
{"status":"ok","version":"v2"}
~~~

### 10.5. So sánh hai container chạy song song

~~~bash
curl -s http://127.0.0.1:18091/healthz
curl -s http://127.0.0.1:18092/healthz
~~~

Kỳ vọng lần lượt v1 và v2, dù tag `demo` đã được đẩy sang v2. Container v1 không tự đổi image chỉ vì tag registry thay đổi. **Một container đã khởi chạy không định kỳ kiểm tag để tự cập nhật.**

## 11. Chạy lại v1 bằng D1 **sau khi tag đã đổi**

Đây là bước quyết định của bài học.

### 11.1. Xác nhận đã lưu bằng chứng v1

Trước khi dừng `digest-lab-v1`, hãy lưu kết quả `curl`, digest D1 và reference. Sau đó với container lab riêng:

~~~bash
docker stop digest-lab-v1
~~~

Vì container tạo bằng `--rm`, Docker sẽ xóa container sau khi dừng. Registry container và named volume chứa manifest D1 **không bị xóa**.

### 11.2. Recreate từ đúng pinned reference D1

Bash:

~~~bash
docker run --pull=always -d --rm \
  --name digest-lab-v1 \
  --publish 127.0.0.1:18091:8080 \
  "${PIN_V1}"

curl -i http://127.0.0.1:18091/healthz
~~~

PowerShell:

~~~powershell
docker run --pull=always -d --rm --name digest-lab-v1 -p 127.0.0.1:18091:8080 $pinV1
curl.exe -i http://127.0.0.1:18091/healthz
~~~

**Kỳ vọng v1**, mặc dù `:demo` hiện trỏ tới v2. Nếu registry đã xóa/garbage-collect manifest D1 hoặc chặn quyền pull, pull D1 sẽ fail; digest cố định **không bảo đảm artifact luôn được lưu giữ**. Đó chính là lý do retention/rollback artifacts phải được kiểm trước release.

### 11.3. Bảng kết quả bắt buộc

| Thời điểm/URL | Image reference được dùng | Kỳ vọng |
|---|---|---|
| Trước v2 push, `:demo` | `repo:demo` → D1 | v1 |
| Sau v2 push, `:demo` | `repo:demo` → D2 | v2 |
| Sau v2 push, `@D1` | `repo@sha256:D1` | **v1** |
| Sau v2 push, `@D2` | `repo@sha256:D2` | **v2** |
| Restart container v1 cũ | Container instance cũ | Không tự chuyển v2 |
| Recreate bằng `@D1` | Instance mới từ manifest D1 | v1 nếu digest còn truy xuất được |

### 11.4. Không nhầm “content addressing” với chữ ký bảo mật

Một digest đúng chứng minh **manifest bytes được định danh nhất quán**. Nó không trả lời: ai đã build, base image an toàn không, image có backdoor không, nguồn code có đúng commit được duyệt không. Cần signature/attestation/provenance và trust policy riêng.

## 12. Đưa digest vào Docker Compose và kiểm recreate

Lệnh `docker run` phù hợp để chứng minh từng image; trong một project có API/database/reverse proxy, cần **lưu pinned reference trong cấu hình triển khai được version**. Compose có thể sử dụng `image: repository@sha256:digest` thay vì tag mutable.

### 12.1. Dừng v2 demo để trả lại host port 18092

Phần trước đã tạo container `digest-lab-v2` trên port 18092. Sau khi lưu evidence, dừng **đúng container lab** trước khi tạo Compose service dùng cùng port:

~~~bash
docker stop digest-lab-v2
~~~

Không dừng `digest-lab-registry`: Compose sẽ pull artifact từ registry tại `127.0.0.1:5005`. Có thể giữ `digest-lab-v1` chạy ở port 18091 để đối chứng.

### 12.2. File `compose.pin.yaml`

Trong cùng thư mục lab, tạo file thứ ba:

~~~yaml
name: digest-lab-compose

services:
  api:
    image: "${IMAGE_BY_DIGEST:?IMAGE_BY_DIGEST must be an approved repository@sha256 reference}"
    pull_policy: always
    user: "10001:10001"
    read_only: true
    cap_drop:
      - ALL
    security_opt:
      - no-new-privileges:true
    ports:
      - "127.0.0.1:18092:8080"
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8080/healthz',timeout=2).close()"
      interval: 10s
      timeout: 3s
      retries: 3
      start_period: 5s
~~~

Compose project có tên `digest-lab-compose`, riêng với container registry tạo bằng `docker run`. Nếu project trùng với tài nguyên có sẵn, đổi tên trước khi tiếp tục.

**Vì sao `pull_policy: always`?** Trong lab, ta muốn chứng minh Compose có thể liên hệ registry với reference đã chọn. Với production, policy pull/cache phải xét network, availability và digest pin; không nhất thiết chọn `always` cho mọi workload offline. Nó cũng không tự xác thực publisher hoặc image signature.

### 12.3. File `.env.pin` chứa reference, không chứa secret

Viết đúng một dòng theo **D1 thật đã thu thập**:

~~~dotenv
IMAGE_BY_DIGEST=127.0.0.1:5005/digest-lab/api@sha256:REPLACE_WITH_EXACT_64_HEX_DIGEST_V1
~~~

Đây **không phải** digest hợp lệ để chạy nguyên văn. File chỉ chứa image reference không bí mật. Với production, không để password/token trong `.env.pin` và không copy file env chứa secrets vào source repository.

### 12.4. Kiểm model trước khi chạy

~~~bash
docker compose -f compose.pin.yaml --env-file .env.pin config --quiet
docker compose -f compose.pin.yaml --env-file .env.pin config --images
docker compose -f compose.pin.yaml --env-file .env.pin config --services
~~~

Lệnh `config --images` phải hiện `127.0.0.1:5005/digest-lab/api@sha256:D1` đúng 64 ký tự hex thực. `config --quiet` kiểm model/interpolation, **không** chứng minh registry còn image hoặc có quyền pull. Không đưa `docker compose config` đầy đủ lên ticket nếu file thực có environment/secrets nhạy cảm.

### 12.5. Chạy Compose bằng pinned digest v1

~~~bash
docker compose -f compose.pin.yaml --env-file .env.pin up -d
docker compose -f compose.pin.yaml --env-file .env.pin ps
curl -i http://127.0.0.1:18092/healthz
~~~

Nếu app ready và registry còn D1, kỳ vọng JSON trả `"version":"v1"` dù tag `:demo` đã di chuyển sang D2. Cú pháp Compose không tự chỉnh image digest theo tag: nó dùng **pinned reference** mà người vận hành chọn.

### 12.6. Thay D1 bằng D2 như một release có kiểm soát

Trong `.env.pin`, sửa duy nhất giá trị:

~~~dotenv
IMAGE_BY_DIGEST=127.0.0.1:5005/digest-lab/api@sha256:REPLACE_WITH_EXACT_64_HEX_DIGEST_V2
~~~

Kiểm và áp dụng:

~~~bash
docker compose -f compose.pin.yaml --env-file .env.pin config --images
docker compose -f compose.pin.yaml --env-file .env.pin up -d
docker compose -f compose.pin.yaml --env-file .env.pin ps
curl -i http://127.0.0.1:18092/healthz
~~~

Kỳ vọng API v2. Vì image reference thay đổi, Compose có thể **recreate** container để áp dụng model mới. `docker compose restart` chỉ restart container hiện tại; nó **không đọc lại reference D2 để thay image container** như một lệnh update.

### 12.7. Rollback v2 → v1 theo digest

Khôi phục `IMAGE_BY_DIGEST` từ D2 về **D1**, chạy lại `config --images` rồi `up -d`. Nếu registry còn D1 và app/data tương thích, HTTP ở port 18092 sẽ trả v1.

**Điều cần ghi:** rollback image không tự rollback database migration, persistent volumes, secrets, external requests hoặc DNS/ingress. Mô hình Python lab không có DB nên an toàn hơn production ở điểm đó.

### 12.8. Vì sao không dùng `latest` trong Compose release record?

Tag `latest` hoặc `demo` có thể thay đổi mà Compose file không đổi. Nếu pipeline chỉ lưu `image: repository:latest`, audit cần thêm bước xác định manifest thực ở thời điểm deploy. Với `@sha256`, mục tiêu artifact được ghi trực tiếp và có thể so sánh giữa staging/production. Dù vậy vẫn phải giữ bản release config, signatures, platform và registry availability.

## 13. Registry thực: namespace, quyền push/pull và HTTPS/TLS

Registry lab local không có đăng nhập; **đừng lấy nó làm mô hình bảo mật production**.

### 13.1. Những thông tin cần trước khi push thật

| Mục | Kiểm cần thiết |
|---|---|
| Registry hostname | Endpoint đúng DNS và certificate, không trùng staging/prod |
| Namespace/repository | Thuộc tổ chức/nhóm được cấp phép; tránh public nhầm |
| Registry policy | Tag immutable/mutable, retention, quota, rate limits, vulnerability policy |
| Push identity | CI identity chỉ có push repo được phép, có audit |
| Pull identity | Deployer/Engine chỉ có pull những repos cần |
| Credential | Token ngắn hạn, secret store/credential helper, không log |
| Artifact | Đúng source commit/platform/digest, scan/SBOM/provenance |
| Transport | HTTPS/TLS tin cậy, không bỏ CA/SAN verification |
| Rollback | D1 được giữ lại và pull được theo digest |
| Approval | Chủ sở hữu release/security cho phép thay artifact |

### 13.2. Đăng nhập an toàn

Với human user và registry đã được phép:

~~~bash
docker login registry.example.com
~~~

Tùy provider, Docker CLI có thể hướng dẫn device code, username/password hoặc personal access token. Với CI/CD, nên dùng **token riêng, scope hẹp, thời hạn ngắn, có rotation**, đưa vào `docker login --password-stdin` thông qua một kênh secret management đáng tin; không ghi token literal vào command text hay image metadata.

Credential helper/keychain giúp tránh lưu auth material dưới dạng dễ giải mã trong `~/.docker/config.json`. Base64 trong file cấu hình **không phải mã hóa bí mật**.

### 13.3. Gắn tên registry thật chỉ khi có quyền

Ví dụ mô hình, **không chạy nguyên văn và không push lên namespace chưa được duyệt**:

~~~text
SOURCE_IMAGE=127.0.0.1:5005/digest-lab/api:demo
TARGET_IMAGE=registry.example.com/approved-sandbox/team/api:training-v2
~~~

Về kỹ thuật:

~~~bash
# CHỈ MINH HỌA cho môi trường sandbox registry do bạn sở hữu.
docker tag SOURCE_IMAGE TARGET_IMAGE
docker push TARGET_IMAGE
~~~

Trong shell, phải thay `SOURCE_IMAGE` và `TARGET_IMAGE` bằng reference thực. Push lên **repository khác** có thể sinh manifest digest khác tùy registry/recompression/representation, dù image config ID giống; xác minh **digest tại registry đích** thay vì copy D2 của registry lab làm “bằng chứng production”.

### 13.4. Pull từ Engine khác và credential propagation

Một máy deploy có thể cần auth registry riêng; `docker login` trên laptop không mặc nhiên thiết lập credential store cho toàn bộ CI runners/remote deployment hosts.

- Docker CLI thường gửi registry auth theo request pull/push; Engine remote vẫn cần DNS/network/TLS đến registry.
- Compose/Scheduler/Swarm có cơ chế và phạm vi phân phối auth riêng; không suy rằng file `~/.docker/config.json` của developer sẽ có trên mọi worker.
- Không mount Docker client config chứa token vào application container.
- Nếu sử dụng Docker Swarm `docker service create/update` hoặc `docker stack deploy`, cần đánh giá cơ chế `--with-registry-auth` theo quyền/risks và phiên bản, **không in secrets ra logs**.
- Nếu registry trả `401`/`403`, kiểm identity/repository scope, token expiry và policy; không chuyển sang admin token một cách tùy tiện.

### 13.5. Đừng dùng insecure registry để “cho push thành công”

Ở registry production, yêu cầu HTTPS, certificate chain hợp lệ, hostname/SAN đúng và quản lý khóa/cert phù hợp. Nếu chứng chỉ không được tin cậy, cần cấp CA chính xác cho daemon/client thay vì tắt verification. Registry lab HTTP loopback là **ngoại lệ học tập** bị giới hạn, không phải khuyến nghị triển khai private registry trên LAN.

## 14. Multi-platform images và hai lớp digest cần biết

### 14.1. Single-platform manifest

Bài chính dùng `docker build` cho platform của Engine lab. Reference `repository@sha256:D1` thường trỏ tới một **image manifest** của một platform, ví dụ `linux/amd64`. Manifest tham chiếu image config và layer blobs.

~~~mermaid
flowchart TD
    TAG["repo:demo"] --> M["Image manifest D1"]
    M --> CONFIG["Image config digest C1"]
    M --> LAYER1["Layer digest L1"]
    M --> LAYER2["Layer digest L2"]
~~~

`docker image inspect .Id` thường tương ứng với config digest C1, **khác** manifest D1.

### 14.2. Multi-platform image index

Một registry tag có thể trỏ đến một OCI index hoặc Docker manifest list:

~~~mermaid
flowchart TD
    TAG["repo:1.0.0"] --> IDX["Image index digest I"]
    IDX --> A["Manifest digest M-amd64"]
    IDX --> R["Manifest digest M-arm64"]
    A --> ACFG["Config + layers amd64"]
    R --> RCFG["Config + layers arm64"]
~~~

Cả Linux AMD64 và ARM64 có thể pull **cùng index digest I** nhưng nhận **child platform manifest khác nhau** theo platform đã chọn. Vì vậy “cùng index digest” bảo đảm cùng index content/platform mapping, **không có nghĩa cả hai máy chạy cùng bytes của executable/layers**.

### 14.3. Xem manifest/index của registry đã cấp phép

~~~bash
# Ví dụ tham chiếu được tổ chức cho phép, thay repo/tag thật:
docker buildx imagetools inspect registry.example.com/team/api:1.0.0
~~~

Lệnh có thể hiển thị top-level digest, media type và các platform manifests. Nếu không có Buildx, cần cài/cấp đúng plugin theo chính sách chứ không suy metadata từ `docker image ls`.

### 14.4. Multi-platform build là bài nâng cao

Khi có builder hỗ trợ native workers hoặc emulation phù hợp, có thể dùng:

~~~bash
# MẪU CHO REGISTRY/REPO ĐƯỢC PHÉP VÀ BUILDER MULTI-PLATFORM.
docker buildx build \
  --platform linux/amd64,linux/arm64 \
  -t registry.example.com/approved-sandbox/team/api:1.0.0 \
  --push .
~~~

**Không chạy nguyên văn**: registry path là ví dụ, cần Dockerfile dependencies tương thích, builder configured, quyền push và security approval. Không mặc định Docker Desktop/host hiện tại build cross-platform được.

Sau push, kiểm index digest, manifest con và signatures/provenance theo platform. Tại máy deploy, cần xác minh `linux/amd64` hoặc `linux/arm64` đúng host; `docker run --platform` chỉ chọn platform có sẵn và có thể đòi emulation khi khác native.

### 14.5. Rủi ro khi ghi nhầm digest

- Ghi `image config ID` thay vì `manifest/index digest`: reference pull có thể không tồn tại.
- Ghi child manifest AMD64 rồi deploy ARM64: `no matching manifest/platform` hoặc không chạy được.
- Ghi index digest nhưng chỉ verify một child platform: có thể bỏ sót vấn đề ở child khác.
- Copy digest của **registry nguồn** cho registry đích khi đã thay representation: không được suy bằng nhau; kiểm registry đích.
- Dùng tag mutable sau approval: có thể deploy artifact khác nếu tag đã đổi.

## 15. Kiểm bằng chứng supply chain trên đúng digest

Digest giải quyết **định danh nội dung**. Security assurance của image còn yêu cầu bằng chứng **nguồn gốc và tính phù hợp**.

### 15.1. Các lớp kiểm tra

| Bằng chứng | Giải đáp | Không chứng minh |
|---|---|---|
| SHA-256 manifest/index digest | Chọn đúng manifest content | Publisher đáng tin |
| Registry TLS/identity | Đường kết nối đúng server tin cậy | Image code không độc hại |
| Digital signature | Artifact đã được ký bằng identity/key được tin theo policy | Không có CVE/runtime exploit |
| Provenance attestation | Build từ nguồn/quy trình/builder nào | Tự động đúng mọi dependency |
| SBOM | Danh sách thành phần software đã ghi nhận | Mọi dependency đều an toàn |
| Vulnerability scan | CVE theo DB/policy tại thời điểm scan | Không có zero-day |
| Runtime hardening | UID/capabilities/seccomp/resource limits | Digest chắc chắn mới nhất |
| Registry immutability/retention | Giảm tag drift, giữ artifact cũ | Backup dữ liệu ứng dụng |

### 15.2. Chuỗi kiểm soát trước khi release

~~~mermaid
flowchart LR
    SRC["Source commit đã review"] --> BUILD["CI/BuildKit: build artifact"]
    BUILD --> DIGEST["Record digest + platform"]
    DIGEST --> SCAN["SBOM / scan / secret checks"]
    SCAN --> VERIFY["Verify signature + provenance policy"]
    VERIFY --> GATE{"Artifact được duyệt?"}
    GATE -->|"Không"| HOLD["HOLD"]
    GATE -->|"Có"| PROMOTE["Promote same artifact"]
    PROMOTE --> DEPLOY["Deploy by repository@digest"]
    DEPLOY --> RUNTIME["Verify running instance + SLO"]
~~~

**Không khẳng định có bằng chứng chữ ký/provenance nếu chưa chạy công cụ verify/trust policy thực.** Lab này tập trung digest semantics; không thực hiện ký image. Hệ thống thật có thể dùng OCI signatures/attestations, Cosign hoặc cơ chế được tổ chức chọn, và **trust root/identity policy phải do tổ chức xác định**.

### 15.3. Tại sao signing/trust policies cần tách khỏi tag?

Nếu policy phê duyệt `repo:release` mà tag thay đổi sau approval, sự đồng ý có thể áp vào artifact mới ngoài dự kiến. Approval nên ràng buộc **digest và platform**. Với multi-platform index cần kiểm index và policy với các child manifests có liên quan.

## 16. Registry retention, garbage collection và rollback

### 16.1. Digest cố định không có nghĩa artifact tồn tại vĩnh viễn

Một registry có thể áp dụng retention, delete, garbage collection, quota, cleanup, account suspension hoặc thay đổi quyền. Sau khi tag `demo` chuyển D1→D2, manifest D1 có thể bị giữ hoặc bị loại bỏ tùy registry/configuration và lịch cleanup.

Vì vậy rollback theo D1 **chỉ hoạt động khi registry hoặc approved mirror vẫn cung cấp D1** và Engine có quyền pull/platform phù hợp.

### 16.2. Quy tắc giữ release artifact

- Giữ danh sách **D1/D2 + registry/repo + platform** trong release manifest.
- Đặt retention lock/immutable release tags hoặc repository policy phù hợp.
- Kiểm trực tiếp `docker pull repository@D1` từ môi trường recovery được cấp phép.
- Có registry mirror/offsite copy được kiểm duyệt nếu RTO đòi hỏi.
- Lưu signature/provenance/SBOM/scan evidence theo đúng digest.
- Không xóa blobs/repo chỉ vì tag đã trỏ sang D2.
- Khi cần thu hồi artifact độc hại, xử lý theo quy trình revoke/quarantine **và xác định đường rollback an toàn khác**.

### 16.3. Rollback container khác restore data

Trong lab không có database nên đổi Compose reference từ D2 về D1 là phép thử đủ. Ở production:

~~~text
Image v2  ──> DB schema v2
    |
    └── Rollback image → v1
           └── Có thể không đọc được DB schema v2
~~~

Cần có kế hoạch schema compatibility (expand–migrate–contract), backup nhất quán, RPO/RTO, config/secrets version và rollback traffic. **Không dùng manifest digest như phương án backup database.**

### 16.4. Khi rollback v1 có CVE

Image v1 từng được duyệt nhưng có thể xuất hiện CVE hoặc revoked signing key sau đó. Trước khi rollback phải đánh giá security exposure và business risk theo incident policy. Nếu không an toàn, phương án đúng có thể là **fix-forward** hoặc rollback sang bản image khác đã được kiểm tra, không nhất thiết về D1 ban đầu.

## 17. Tự động hóa build–push–deploy theo digest trong CI/CD

Lab đã thực hiện từng bước thủ công để thấy các loại reference. Trong CI/CD, có thể tự động hóa nhưng không được đánh mất **bằng chứng artifact nào thực sự được duyệt**.

~~~mermaid
flowchart TD
    SRC["Reviewed source commit"] --> BUILD["BuildKit build / tests"]
    BUILD --> PUSH["Push đến registry được phép"]
    PUSH --> CAP["Lấy digest do registry trả"]
    CAP --> VERIFY["Scan / SBOM / signature / provenance"]
    VERIFY --> GATE{"Đạt release policy?"}
    GATE -->|"Không"| HOLD["HOLD"]
    GATE -->|"Có"| PROMOTE["Promote exact digest"]
    PROMOTE --> DEPLOY["Deploy repo@digest"]
    DEPLOY --> SMOKE["Business smoke + runtime verification"]
    SMOKE -->|"Fail"| REC["Rollback/repair theo runbook"]
    SMOKE -->|"Pass"| RECORD["Lưu deployment evidence"]
~~~

### 17.1. Hồ sơ release mẫu

~~~yaml
release_id: DIGEST-LAB-EXAMPLE
environment: sandbox
source_revision: REPLACE_WITH_COMMIT
registry: 127.0.0.1:5005
repository: digest-lab/api
requested_tag: demo
approved_manifest_digest: sha256:REPLACE_WITH_REAL_64_HEX_DIGEST
platform: linux/amd64
builder_identity: REPLACE_WITH_REAL_BUILDER
signature_status: NOT_VERIFIED_IN_LAB
sbom_status: NOT_GENERATED_IN_LAB
target_engine: REPLACE_WITH_ENGINE
compose_project: digest-lab-compose
runtime_reference: REPLACE_WITH_REPO_AT_DIGEST
smoke_test_status: NOT_RUN
rollback_digest: sha256:REPLACE_WITH_PREVIOUS_DIGEST
decision: HOLD
~~~

Không ghi `signature_status: PASS` hoặc `smoke_test_status: PASS` chỉ vì tài liệu mô tả kết quả kỳ vọng. Các trường là **kho chứa chứng cứ cần xác minh**, không phải chứng cứ tự phát sinh.

### 17.2. Build once và promote đúng artifact

Nếu staging và production build lại từ cùng commit, base image, build tool và dependencies có thể đổi, làm hai digest khác nhau. Vì thế nên **build once, promote exact validated artifact** khi khả thi. Nếu copy/mirror/rebase tạo manifest mới, xác minh digest và bằng chứng của artifact **tại registry đích** trước deploy.

### 17.3. Những gate quan trọng

| Gate | Bằng chứng | Khi thiếu/sai |
|---|---|---|
| Source/build identity | Commit, builder và workflow | HOLD |
| Digest | Push output/registry manifest, repo đúng | HOLD |
| Platform | Đúng OS/arch, index/child manifests khi cần | HOLD |
| Publisher | Registry trust, signature/provenance | HOLD |
| Security | SBOM, CVE/secret/licensing checks | HOLD |
| Registry access | CI push scope, CD pull scope, TLS | HOLD |
| Runtime target | Docker context/Engine/Compose image reference | HOLD |
| Data | Secrets, volumes, DB schema/backup | HOLD |
| Rollback | Previous digest còn pull được, RPO/RTO | HOLD |
| Business test | HTTP/end-to-end/metrics theo SLO | HOLD |

**Không có một lệnh `docker push` hay `docker compose config` nào thay toàn bộ gate.**

### 17.4. Credential của CI không được rơi vào image/log

CI push identity và CD pull identity nên tách nhau. Token nên có scope nhỏ, thời hạn ngắn, qua secret manager/credential helper. Không dùng `docker login -p PASSWORD_LITERAL`, in `~/.docker/config.json` ra log, ghi secret trong `ARG/ENV` hay mount Docker socket vào container app không đáng tin.

## 18. Chẩn đoán sự cố push/pull/deploy theo tầng

| Lỗi/triệu chứng | Tầng có thể lỗi | Cách xác minh và xử lý |
|---|---|---|
| `Cannot connect to Docker daemon` | Context/socket/SSH | Xác minh Engine identity và quyền |
| Registry `/v2/` connection refused | Network/registry process | Kiểm registry container và host port 5005 |
| HTTP registry bị gọi như HTTPS | Transport policy | Chỉ dùng sandbox localhost được phép; registry thật dùng TLS |
| `x509 unknown authority` | PKI/trust chain | Cấp đúng CA, không bỏ TLS verify |
| `401 unauthorized` | Chưa auth/token hết hạn | Cấp credential theo policy |
| `403 denied` | Repository scope hoặc policy | Kiểm namespace, không dùng admin token bừa |
| `manifest unknown` | Repo/tag/digest sai, đã xóa hoặc GC | Kiểm registry manifest và retention |
| Overwrite tag bị từ chối | Immutable tag policy | Tạo release tag mới, không phá chính sách |
| `no matching manifest for linux/arm64` | Platform | Build đúng platform hoặc index phù hợp |
| Local image ID khác D1 | So sai đối tượng SHA | Phân biệt config ID với manifest digest |
| Tag pull ra v2 nhưng container vẫn v1 | Runtime chưa recreate | Kiểm actual container và Compose model |
| `docker compose restart` không lên v2 | Lifecycle | `up` để áp dụng image reference mới |
| D1 pull fail sau overwrite tag | Retention, xóa manifest hoặc quyền | Kiểm D1 trên registry/mirror |
| Registry push thành công, HTTP app lỗi | Runtime config/port/secret/DB/cgroup | Xem logs và business health |
| Host curl fail trên remote Engine | Localhost không cùng máy | Kiểm ở daemon host, không mở HTTP registry ra mạng |
| Host port 18092 bị chiếm | Conflict | Dừng đúng container lab cũ hoặc chọn port khác |

### 18.1. Chỉ đọc trước khi sửa

~~~bash
docker context show
docker ps -a
docker images
docker logs --tail 50 digest-lab-registry
docker port digest-lab-registry 5000
curl -i http://127.0.0.1:5005/v2/
~~~

Trong shell Bash đã đặt `REF`:

~~~bash
docker image inspect "${REF}" --format '{{json .RepoDigests}}'
~~~

Với Compose:

~~~bash
docker compose -f compose.pin.yaml --env-file .env.pin config --quiet
docker compose -f compose.pin.yaml --env-file .env.pin config --images
docker compose -f compose.pin.yaml --env-file .env.pin ps
~~~

`docker compose config --quiet` kiểm model, không kiểm chữ ký, certificate registry hoặc runtime response. Không chia sẻ logs/config/inspect chứa credentials thật ra ticket công khai.

### 18.2. Push thành công không có nghĩa deploy thành công

`docker push` đưa artifact tới registry; nó không tạo/recreate application container. `docker pull` chuẩn bị artifact trong Engine; nó cũng không bảo đảm app listening/healthy. `docker compose up` hoặc orchestrator thực hiện runtime action; cần **smoke từ client thực và metrics** mới kết luận service đạt.

### 18.3. Pull đúng digest chưa chứng minh image an toàn

Image có thể được push hợp lệ nhưng chứa mã độc, base image EOL hoặc dependency dễ bị tấn công. Manifest digest chỉ đảm bảo định danh; security policy cần review source, provenance, signature/SBOM/scan và quyền runtime đúng chính artifact đó.

## 19. Runbook phát hành và rollback theo digest

### 19.1. Trước release

1. Kiểm Docker context/Engine đích và registry/repository có quyền.
2. Ghi commit, Dockerfile/base image, builder, platform.
3. Build/test image và scan theo chính sách; không để secret vào context.
4. Push và lưu **manifest digest do registry trả**.
5. Xác minh approved digest, signature/provenance và retention.
6. Đảm bảo Engine đích pull được đúng `repo@digest`.
7. Kiểm Compose/config/secret/volume/DB schema/backup/ingress.
8. Lưu previous digest, nguồn pull, cấu hình trước release và quyền rollback.
9. Chỉ chuyển từ HOLD sang APPROVED nếu các gate bắt buộc đạt.

### 19.2. Trong release

1. Deploy bằng `repository@digest`, không dùng tag mutable làm source of truth.
2. Kiểm Compose rendered model/orchestrator spec chứa đúng digest.
3. So container runtime/reference với approved artifact và platform.
4. Gọi HTTP/business từ đúng client, kiểm errors/latency/log/metrics.
5. Nếu thất bại, dừng rollout, phân loại lỗi image/config/network/data.
6. Rollback/repair theo runbook và quyền được duyệt, không xóa volume.
7. Lưu evidence cả trước và sau thay đổi.

### 19.3. Sau release

~~~text
Release ID: [điền]
Registry/repository: [điền]
Approved digest: [điền]
Deployed reference: [điền]
Platform: [điền]
Docker Engine/context: [điền]
Container/service IDs: [điền]
Config/secret versions: [chỉ reference]
Database schema/backup: [điền]
Smoke test: PASS / FAIL / NOT_RUN
Performance/SLO: PASS / FAIL / NOT_RUN
Previous digest pullable: YES / NO / UNKNOWN
Owner/approver: [điền]
~~~

Nếu chưa đo, giữ `NOT_RUN`/`UNKNOWN`, không tự điền PASS theo ví dụ.

## 20. Nghiệm thu lab: ba thuộc tính độc lập

| Thuộc tính | Bằng chứng bắt buộc |
|---|---|
| **Registry có artifact thật** | `docker push` v1 và v2 kèm D1/D2, không chỉ `docker image ls` |
| **Tag mutable đã chuyển** | `repo:demo` ban đầu D1 rồi D2; tag mới chạy HTTP v2 |
| **Digest pin giữ đúng phiên bản** | Sau tag chuyển D2, recreate `repo@D1` vẫn HTTP v1 |

Bảng ghi kết quả:

| Test | Kỳ vọng | Bằng chứng người học |
|---|---|---|
| Docker context | Đúng Engine sandbox | [điền] |
| Registry loopback | `GET /v2/` HTTP 200 | [điền] |
| Build v1 | Image version v1 | [điền] |
| Push v1 | D1 64 hex hợp lệ | [điền] |
| Pull/run D1 | HTTP v1 ở 18091 | [điền] |
| Push v2 cùng `:demo` | D2 khác D1 | [điền] |
| Run tag mới | HTTP v2 ở 18092 | [điền] |
| Recreate từ D1 | HTTP **v1** dù tag đã là v2 | [điền] |
| Compose pin D1 | `config --images` chứa D1; HTTP v1 | [điền] |
| Compose pin D2 | Image D2; HTTP v2 | [điền] |
| Compose rollback D1 | Image D1; HTTP v1 | [điền] |
| Security | Không public HTTP registry, không privileged | [điền] |

Nếu registry HTTP loopback không được hỗ trợ, có tag immutable hay không có quyền sử dụng Engine, ghi `SKIPPED/BLOCKED` với command và error đã redaction; **không bịa output PASS**.

## 21. Dọn dẹp an toàn và bảo vệ bằng chứng D1/D2

Dọn sau khi hoàn thành lab và đã lưu **digest D1/D2, log push, phiên bản HTTP trước/sau và Compose pinned reference**. Dọn tài nguyên phải dựa trên **inventory**, không chạy prune trên toàn Engine.

### 21.1. Xác minh đúng Engine/project

~~~bash
docker context show
docker ps -a
docker volume ls
docker images
~~~

Chỉ dọn khi xác nhận những tên `digest-lab-*` thực sự do bạn tạo và không bị người khác sử dụng. Với remote Docker context, các volume/container thuộc **remote Engine host**. Nếu bất kỳ tên nào trùng hệ thống không phải lab, dừng và nhờ quản trị viên xác định owner.

### 21.2. Dừng Compose service trước

Trong thư mục chứa `compose.pin.yaml`:

~~~bash
docker compose -f compose.pin.yaml --env-file .env.pin down
~~~

Lệnh này chỉ quản lý Compose project `digest-lab-compose`, không phải registry container tạo trực tiếp bởi `docker run`. Không thêm `--volumes` vào thao tác dọn mặc định.

### 21.3. Dừng hai API containers nếu còn chạy

~~~bash
docker ps -a --filter name=digest-lab-
~~~

Chỉ với container lab vẫn tồn tại:

~~~bash
docker stop digest-lab-v1
docker stop digest-lab-v2
~~~

Các API containers được tạo bằng `docker run --rm` nên dừng sẽ xóa instance. `docker stop` báo “no such container” nếu `digest-lab-v2` đã dừng từ trước là điều có thể xảy ra; không chuyển sang `docker rm -f` trên tên container không thuộc bài.

### 21.4. Xóa registry container, **mặc định giữ named volume**

~~~bash
docker stop digest-lab-registry
docker rm digest-lab-registry
docker volume inspect digest-lab-registry-data
~~~

Sau `docker rm`, named volume chứa manifests D1/D2 vẫn có thể tồn tại. Nó giúp tái hiện bài lab sau này bằng cách dựng lại registry container trên cùng volume. **Giữ volume không tạo bản backup off-host**; mất host có thể mất cả registry lab.

### 21.5. Xóa volume nếu đã xác nhận không cần artifact

Chỉ khi chắc chắn `digest-lab-registry-data` được tạo riêng cho lab này, không chứa dữ liệu cần giữ, không còn container đang mount và bạn đã lưu evidence:

~~~bash
# XÓA DỮ LIỆU REGISTRY LAB — chỉ chạy khi được phép.
docker volume rm digest-lab-registry-data
~~~

Sau đó D1/D2 có thể **không còn pull được** từ registry lab vừa xóa; đây là kết quả dự kiến. Không dùng `docker volume prune`, `docker image prune -a` hay `docker system prune -a --volumes` để dọn “sạch” những tài nguyên khác của host.

### 21.6. Có cần xóa images trong Engine?

Không bắt buộc. Docker có thể giữ v1/v2/base image ở local cache. Việc dọn image cần chính sách disk/retention và kiểm những containers đang tham chiếu image; không xóa image đang phục vụ service khác chỉ vì nó có layer giống bài lab.

## 22. Tình huống production: cùng tag, khác digest và sai platform

**Bối cảnh:** CI build API Java bằng BuildKit trên Linux AMD64, push `registry.example.com/team/api:stable`. Staging triển khai lúc 08:00 khi tag trỏ `D1`. Một pipeline khác push lại `:stable` lúc 09:00 thành `D2` nhưng không có bản ghi approval. Production pull `:stable` lúc 09:30 và chạy một image khác staging. Một worker ARM64 khác lại báo `no matching manifest` vì artifact chỉ có AMD64. Khi production xuất hiện lỗi, quản trị viên định rollback bằng `docker compose restart`, rồi phát hiện API vẫn lỗi. Registry retention đã xóa manifest D1 sau khi tag không còn trỏ đến nó.

### 22.1. Phân tách các sự cố

| Sự cố | Nguyên nhân cần kiểm | Tác động |
|---|---|---|
| Staging v1, production v2 | Mutable tag trôi D1→D2 | Artifact được test khác artifact deploy |
| ARM64 pull fail | Không có image index/child ARM64 | Worker không chạy được |
| Restart vẫn lỗi | Restart không thay image/container config | Không rollback được bằng restart |
| D1 không pull được | Retention/GC đã xóa manifest | Digest cố định nhưng artifact không còn |
| Release không có approval D2 | Thiếu supply-chain/change-control gate | Không xác minh được tác giả/builder/image đúng |
| Rollback app chưa chắc sửa hết | Config/DB schema cũng có thể đã đổi | Cần kế hoạch phục hồi toàn hệ thống |

### 22.2. Đề xuất quy trình khắc phục

1. Dừng rollout, giữ logs/manifest evidence, không xóa cache/volumes.
2. Đối chiếu `:stable` hiện trả digest nào, lưu media type/index/platform.
3. Kiểm D1 có còn ở registry/mirror/backup hay không; **không bịa lại D1 từ config ID**.
4. Xác định image version của từng container đang chạy và platform thực.
5. Nếu D1 còn và được duyệt, deploy reference `repo@D1` bằng recreate có kiểm soát.
6. Nếu D1 không còn, quyết định fix-forward hoặc một bản rollback artifact khác **đã được duyệt**; không pull image ngẫu nhiên.
7. Thiết lập artifact promotion cùng digest giữa staging/prod.
8. Build/test đa platform hoặc giới hạn scheduling đúng platform có hỗ trợ.
9. Bật immutability/retention cho release artifact, record signature/provenance và có monitor.
10. Kiểm business SLO, dữ liệu/DB schema và khả năng rollback trước khi đóng incident.

### 22.3. Không nhầm backup image với backup dữ liệu

Giữ manifest D1 giúp truy xuất image v1, nhưng **không hoàn tác database transaction hoặc schema migration**. Những yếu tố này cần backup/restore/RPO/RTO riêng; nếu DB v2 không còn tương thích v1, rollback image đơn thuần có thể gây lỗi khác.

### 22.4. Bằng chứng tối thiểu một incident record

~~~text
Release/incident ID: [điền]
Expected digest + platform: [điền]
Observed tag digest before/after: [điền]
Actual container references and IDs: [điền]
Registry response + media type: [điền]
Signature/provenance approval result: [điền]
Previous manifest still pullable?: [điền]
DB schema/config/secret versions: [điền]
Business error and SLO: [điền]
Root cause, corrective action, rollback result: [điền]
~~~

## 23. Bài tập và rubric đánh giá

### 23.1. Nhiệm vụ bắt buộc

Người học tự thực hiện các bước của bài **trên Engine sandbox** và nộp:

1. `Dockerfile` và `app.py` cho API có version v1/v2.
2. Kết quả dựng registry loopback, không expose ra LAN/Internet.
3. Push v1 với log `D1` và repository đúng.
4. Pull/run `repository@D1`, HTTP trả v1.
5. Push v2 cùng mutable tag `:demo`, log `D2` khác D1.
6. HTTP container chạy tag hiện tại trả v2.
7. Recreate `repository@D1` sau khi tag đã đổi, HTTP vẫn trả v1.
8. Compose pin theo D1 và D2, rồi rollback D1 bằng `up` thay vì `restart`.
9. Bảng phân biệt local image ID, manifest digest và index digest.
10. Đề xuất đăng nhập registry thật qua TLS/pull-only/push-scoped identities và retention.
11. Bảng chẩn đoán khi registry trả 401, TLS error, manifest unknown hoặc platform mismatch.
12. Cleanup chỉ với tài nguyên lab, không prune toàn Engine.

### 23.2. Rubric 100 điểm

| Tiêu chí | Điểm tối đa | Điều kiện đạt |
|---|---:|---|
| Sandbox, context, scope an toàn | 10 | Đúng Engine, loopback-only, không chạm production |
| Dockerfile/ứng dụng và bản build v1 | 10 | Image chạy non-root, trả JSON version v1 |
| Push + ghi D1 đúng | 15 | Manifest digest thật từ registry |
| Pin/pull/run v1 theo D1 | 15 | Reference đúng và HTTP v1 |
| Tag mutable v1→v2 | 10 | D2 khác D1, tag pull trả v2 |
| Recreate D1 sau tag đổi | 10 | HTTP vẫn v1 và có evidence |
| Compose pin/rollback | 10 | D1→D2→D1 dùng up/recreate, không chỉ restart |
| Phân biệt image/config/index/platform | 5 | Không dùng local image ID thay manifest digest |
| Registry auth, supply chain, retention | 10 | HTTPS/IAM/approval, giữ artifact rollback |
| Cleanup và báo cáo trước/sau | 5 | Không xóa volume/image ngoài lab |
| **Tổng** | **100** | Bằng chứng thật, không tự điền PASS |

Nếu HTTP loopback registry bị policy cấm hoặc Engine không cho phép tạo registry container, ghi `BLOCKED/SKIPPED` với chứng cứ và trình bày phương án dùng HTTPS sandbox registry. Không được hạ security policy chỉ để lấy đủ điểm.

### 23.3. Bài tập mở rộng

**A. Hai máy khác nhau:** dùng registry HTTPS sandbox và hai Engines có quyền độc lập. Build/push trên Engine A, pull `repo@D1` trên Engine B, verify version v1 và cho biết layer cache ở B có ảnh hưởng tới digest selector không.

**B. Hai CPU architectures:** publish một OCI image index cho `linux/amd64` và `linux/arm64`, ghi index digest và hai child manifest digests. Phân tích vì sao cùng index digest không đồng nghĩa executable bytes giống nhau.

**C. Retention:** tạo kế hoạch giữ ít nhất ba release đã phê duyệt, kiểm khả năng pull từng digest, mô phỏng trên giấy việc registry GC D1 và ứng phó RTO/RPO.

**D. Supply-chain approval:** định nghĩa các gates kiểm publisher identity, signature, provenance, SBOM, CVE, secrets, platform và previous digest pullability. Giải thích khi nào release phải HOLD dù `docker push` thành công.

## 24. Câu hỏi tự kiểm tra

- **Tag và digest có cùng ý nghĩa không?** Không; tag có thể retarget, digest định danh nội dung manifest/index.
- **`docker tag` có upload image lên registry không?** Không, cần `docker push`.
- **`docker image ls` có chứng minh registry đã nhận image không?** Không.
- **D1 lấy từ `docker image inspect .Id` có chắc đúng không?** Không; `.Id` thường là config ID, khác manifest digest.
- **RepoDigests có thể chứa nhiều giá trị không?** Có, phải chọn đúng repository.
- **`docker push` thành công có chứng minh app đã deployed không?** Không.
- **Tag `:demo` chuyển sang D2 thì container đang chạy D1 có tự thành v2 không?** Không.
- **`docker restart` có pull tag mới không?** Không theo ý nghĩa recreate image.
- **Sau v2 push, `repository@D1` thường chọn image nào?** Image manifest D1, nếu registry còn cung cấp.
- **Có thể pull theo digest nếu registry đã xóa D1 không?** Không bảo đảm; cần retention/mirror.
- **Có thể chạy lại bằng D1 nhưng môi trường/DB khác làm app hỏng không?** Có.
- **Digest có thay chữ ký/provenance không?** Không.
- **Registry HTTPS có thay thế vulnerability scanning không?** Không.
- **Có nên tắt TLS verify để push lên registry thật không?** Không.
- **Có nên mở registry HTTP lab ra `0.0.0.0` không?** Không.
- **Registry 401/403 có nhất thiết do sai digest không?** Không; có thể credentials/IAM scope.
- **Tag immutable bị từ chối overwrite thì có nên tắt immutability không?** Không; dùng release tag mới theo policy.
- **Multi-platform index digest có bằng child image manifest digest không?** Không.
- **`docker run --platform` có luôn chạy được kiến trúc khác host không?** Không; có thể thiếu manifest/emulation.
- **Sao same index digest trên AMD64/ARM64 có executable bytes khác?** Vì index trỏ child manifests khác.
- **`docker compose restart` có áp dụng `image: repo@D2` vừa đổi không?** Không; cần up/recreate.
- **`docker compose config --images` chứng minh image đã được pull chưa?** Không; chỉ liệt kê reference trong model.
- **`pull_policy: always` tự xác thực image signature không?** Không.
- **Rollback image có undo schema migration hoặc external writes không?** Không.
- **Dùng cùng digest giữa staging/prod có bảo đảm cùng runtime config không?** Không.
- **Nên lưu những gì cho audit?** Repo/digest/platform, commit/build, signatures, registry, target, runtime reference, data/config, approval và smoke.
- **Trong bài lab, nên xóa named volume ngay khi còn muốn test D1 không?** Không; volume chứa registry manifests.
- **Có được coi output ví dụ `sha256:<...>` là digest thật không?** Không.
- **Kết quả nào chứng minh mục tiêu chính?** Sau tag chuyển D2, recreate từ `repo@D1` vẫn trả v1.

**Kết luận:** Đẩy image lên registry và chạy lại theo digest gồm **hai hợp đồng phải xác minh**: registry thật sự giữ đúng manifest/index content, và môi trường triển khai thật sự chọn `repository@sha256:<digest>` đã được phê duyệt. Tag thuận tiện cho con người nhưng có thể đổi; digest giữ định danh nội dung khi artifact còn tồn tại. Lab v1→D1, v2→D2 và recreate D1 sau khi tag đã đổi giúp chứng minh khác biệt đó. Với production, tính tái lập còn cần **platform compatibility, signature/provenance, IAM/TLS, registry retention, dữ liệu/config và rollback có kiểm chứng**; chỉ có digest không tự tạo HA hoặc bảo đảm application an toàn.

## Tài liệu tham khảo chính thức

- [Docker Docs — Docker image push](https://docs.docker.com/reference/cli/docker/image/push/): image references và push.
- [Docker Docs — Docker image pull](https://docs.docker.com/reference/cli/docker/image/pull/): lấy image theo tag/digest.
- [Docker Docs — Docker image tag](https://docs.docker.com/reference/cli/docker/image/tag/): gắn tên tham chiếu local.
- [Docker Docs — Docker container run](https://docs.docker.com/reference/cli/docker/container/run/): tạo container từ image reference.
- [Docker Docs — Docker login](https://docs.docker.com/reference/cli/docker/login/): registry auth và credential helpers.
- [Docker Docs — Docker Buildx imagetools inspect](https://docs.docker.com/reference/cli/docker/buildx/imagetools/inspect/): inspect registry manifest/index.
- [Docker Docs — Multi-platform builds](https://docs.docker.com/build/building/multi-platform/): multi-architecture image/index.
- [Docker Docs — Build attestations](https://docs.docker.com/build/metadata/attestations/): provenance/SBOM.
- [Docker Docs — Dockerfile best practices](https://docs.docker.com/build/building/best-practices/): bảo mật/reproducibility của build.
- [Docker Docs — Docker Compose image/service reference](https://docs.docker.com/reference/compose-file/services/): `image` và `pull_policy`.
- [Docker Docs — docker compose config](https://docs.docker.com/reference/cli/docker/compose/config/): interpolation và kiểm model.
- [Docker Docs — Docker Compose up](https://docs.docker.com/reference/cli/docker/compose/up/): tạo/recreate services theo model.
- [Docker Docs — Docker contexts](https://docs.docker.com/engine/manage-resources/contexts/): đúng Engine local/remote.
- [OCI Image Specification](https://github.com/opencontainers/image-spec): manifest, index, config và layer content descriptors.
- [OCI Distribution Specification](https://github.com/opencontainers/distribution-spec): Registry API và nội dung manifest/blob.

Output/semantics cụ thể có thể phụ thuộc phiên bản Docker Engine/Compose/Buildx, registry distribution, platform, backend network và retention policy. Khi dùng cho môi trường thật, **xác minh trên đúng Engine/registry được cấp quyền, ghi digest thực từ registry và kiểm bằng chứng runtime**, không lấy giá trị placeholder hoặc kết quả kỳ vọng trong bài làm bằng chứng triển khai thành công.
