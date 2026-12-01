# Cố định hoặc kiểm soát phiên bản image để tái hiện môi trường với Docker Compose

## Mục tiêu học tập

Một file `compose.yaml` có thể giữ nguyên trong nhiều tháng, nhưng hai lần `docker compose up` vào những thời điểm khác nhau vẫn có thể chạy **hai bộ binary khác nhau**. Nguyên nhân thường là image tag có thể thay đổi, ví dụ `:latest`, `:stable`, `:1.28-alpine`, hoặc một pipeline âm thầm build lại cùng một tên tag. Ngược lại, dùng một digest bất biến giúp chỉ rõ **artifact nào** được chạy, nhưng chưa tự giải quyết tính nhất quán của cấu hình, kiến trúc CPU, volume, dữ liệu, credentials và hệ thống bên ngoài.

Trong chương **Bảo trì và nâng cấp** của module `DEVOPS_DOCKER_COMPOSE`, bài học này trình bày cách **cố định hoặc kiểm soát phiên bản image** cho ứng dụng nhiều container, để môi trường dev, CI, staging và production có thể biết rõ mình đang chạy gì, thay đổi theo release có chủ đích, và phục hồi về artifact đã biết khi cần.

Sau bài học, bạn có thể:

1. Phân biệt **image repository**, **tag**, **image ID**, **registry manifest digest**, **multi-platform image index**, **container ID** và **Compose service definition**.
2. Giải thích vì sao tag trông có vẻ “cố định phiên bản” vẫn có thể bị publisher đẩy lại; vì sao `image: nginx:latest` và `image: nginx:1.28-alpine` có mức kiểm soát khác nhau nhưng **chưa bằng pin digest**.
3. Xác định giới hạn của việc cố định image: tag/digest không tự khóa Docker context, Compose version, environment, secret, network, host bind mount, named volume hoặc database state.
4. Biết cách dùng `docker image inspect`, `docker compose images`, `docker inspect` và công cụ kiểm tra registry manifest phù hợp để xác minh **image dự định** khác **image container thực sự đang chạy**.
5. Phân biệt tác động của `docker build`, `docker compose pull`, `docker compose up -d`, `docker compose restart` và các chính sách pull.
6. Dựng lab Compose có API Python, gateway Nginx, named volume, healthcheck và smoke test; thực hành chạy image v1/v2, đổi tag và chụp image ID/container ID trước–sau.
7. Thiết kế pipeline build → test → publish → xác minh digest → promote cùng artifact sang staging/prod, thay vì build lại từng môi trường.
8. Đưa ra chính sách cập nhật image định kỳ theo rủi ro bảo mật, compatibility, provenance, SBOM, CVE và rollback window.
9. Chẩn đoán môi trường “drift” do tag bị ghi đè, cache image, thứ tự pull/up, khác platform, nội suy biến hoặc Docker daemon khác.
10. Viết checklist release/rollback có bằng chứng: source commit, image digest/platform, Compose config hiệu lực, kết quả health/smoke, volume và dữ liệu bền vững.

> **Giới hạn:** Các tag public trong lab (`python:3.12-alpine`, `nginx:1.28-alpine` và `alpine:3.22`) là ví dụ để người học có thể xây dựng trên một Docker Engine được cấp quyền. Chúng **không phải digest bất biến** và không được khẳng định luôn là phiên bản bảo mật mới nhất. Không copy tag hoặc digest placeholder trong bài vào production mà chưa kiểm chứng phiên bản, lỗ hổng, platform và chính sách registry thực tế.

## 1. “Cùng file Compose” chưa chắc “cùng môi trường”

Xem một service:

~~~yaml
services:
  gateway:
    image: nginx:latest
    ports:
      - "127.0.0.1:8080:80"
~~~

Trong tuần đầu, `nginx:latest` có thể được registry trả về một image. Sau một bản phát hành mới, **cùng tag** có thể trỏ tới image khác. Nếu host A đã cache image cũ và host B pull image mới, hai host có thể chạy binary khác nhau dù YAML giống hệt nhau.

Một trường hợp khác:

~~~yaml
services:
  gateway:
    image: nginx:1.28-alpine
~~~

Cách này chọn dòng phiên bản rõ hơn `latest`; bạn đã giới hạn một phần phạm vi cập nhật. Tuy nhiên, tag `1.28-alpine` vẫn có thể được cập nhật để nhận patch và rebuild base image trong cùng nhánh. Vì vậy **tag có cấu trúc version không phải bằng chứng nội dung image bất biến**.

### Bốn kiểu “giống nhau” cần tách biệt

| Bạn kiểm tra điều gì? | Cùng giá trị có chứng minh image giống nhau không? | Vì sao? |
|---|---|---|
| `compose.yaml` có cùng nội dung | **Không** | Registry tag, env interpolation và daemon cache có thể khác. |
| `services.api.image` cùng tag | **Không** | Tag có thể bị gán sang manifest/image khác. |
| `.Config.Image` của hai container cùng chuỗi tag | **Không** | Đây thường là reference tại lúc tạo; tag đó có thể đã thay đổi từ sau. |
| `.Image`/image ID của hai container trên cùng kiến trúc/context | **Mạnh hơn** | Chỉ rõ image local mà container đang dùng, nhưng không mô tả toàn bộ runtime/nguồn registry. |
| Registry digest đã xác minh + platform | **Mạnh cho image artifact** | Reference tới nội dung manifest/index; vẫn cần xét image index con và môi trường chạy. |
| Image digest + Compose config + runtime data giống nhau | **Vẫn chưa bảo đảm ứng dụng hành xử y hệt** | Thời gian, network, external APIs, host kernel, CPU, dữ liệu bên ngoài và nondeterminism vẫn ảnh hưởng. |

**Nguyên tắc:** Cần biết **artifact nào chạy** trước, sau đó mới khẳng định khả năng tái hiện môi trường ở mức ứng dụng.

## 2. Định danh Docker image: repository, tag, digest và image ID

### 2.1. Repository và tag

Một image reference thường có dạng:

~~~text
registry.example.com/team/api:1.8.3
~~~

- `registry.example.com`: registry hostname.
- `team/api`: repository/namespace.
- `1.8.3`: tag, tức **tên trỏ tới một artifact** theo trạng thái registry ở thời điểm truy cập.

Tag khác nhau có thể trỏ tới cùng một image. Một tag cũng có thể được cập nhật hoặc chuyển sang manifest khác nếu registry không bật chính sách immutable tag/protected release.

| Kiểu tag | Lợi thế | Rủi ro |
|---|---|---|
| `:latest`, `:stable` | Thuận tiện khám phá bản mới. | Có thể thay đổi không báo trước, không biết bản nào từng chạy. |
| `:main`, `:dev`, `:nightly` | Dễ theo dõi nhánh môi trường phát triển. | Thường được ghi đè theo mỗi lần build. |
| `:1`, `:1.28` | Giữ trong nhánh major/minor có chủ đích. | Patch/base rebuild vẫn có thể thay đổi nội dung. |
| `:1.28.3-alpine` | Mô tả release cụ thể hơn. | Registry vẫn có thể thay cùng tag; base/OS patch cũng ảnh hưởng. |
| `:<commit-sha>` | Trace về source revision. | Nếu CI cho phép ghi đè tag, cùng commit vẫn có thể build ra image khác. |
| Tag bất biến do registry enforcement | Giảm nguy cơ người khác ghi đè reference đã publish. | Vẫn cần provenance, security scanning, platform và retention. |
| `@sha256:<digest>` | Chọn manifest/index theo nội dung đã xác minh. | Cần biết digest nào, platform nào và quy trình cập nhật khi có CVE. |

Một cách làm tốt là **dùng cả tag dễ đọc và digest trong release metadata**, nhưng deployment thực tế tham chiếu digest đã phê duyệt, chứ không chỉ dựa vào tag hiển thị.

### 2.2. Image ID trong Docker Engine

Trên host có image:

~~~bash
docker image inspect nginx:1.28-alpine \
  --format 'image_id={{.Id}} tags={{json .RepoTags}} digests={{json .RepoDigests}}'
~~~

`.Id` thường là digest của image configuration trong image store local. Nó rất hữu ích để biết container đang dùng artifact nào, nhưng không được nhầm máy móc với digest của **registry image manifest**, vốn chỉ một đối tượng khác trong OCI/Docker image format.

Nếu image chưa có ở host, `docker image inspect` không tìm thấy là bình thường. Với registry private, việc pull cần authentication và network; không phải mọi lỗi inspect đều là “manifest không tồn tại”.

### 2.3. Manifest digest và cú pháp pin

Một reference triển khai bất biến về nội dung có dạng:

~~~yaml
services:
  api:
    image: "registry.example.com/team/api@sha256:<DIGEST_DA_XAC_MINH>"
~~~

**Đây là placeholder, không thể chạy trực tiếp.** Giá trị `<DIGEST_DA_XAC_MINH>` phải được lấy từ artifact đã build/push, đối chiếu nguồn tin cậy và registry đích. Đừng tự tạo chuỗi 64 ký tự ngẫu nhiên rồi gọi đó là digest đúng.

Registry có thể lưu manifest cho từng platform hoặc image index/manifest list chứa nhiều platform. Vì vậy một digest ở cấp **index** có thể dẫn tới các image khác nhau cho `linux/amd64` và `linux/arm64`, đều thuộc cùng index đã pin.

### 2.4. Platform là một phần của hợp đồng tái hiện

Ví dụ:

~~~yaml
services:
  api:
    image: "registry.example.com/team/api@sha256:<VERIFIED_INDEX_DIGEST>"
    platform: linux/amd64
~~~

Nếu image thực hỗ trợ `linux/amd64`, cấu hình này chỉ rõ platform được chọn. Nó có thể cần cơ chế emulation trên host ARM; hiệu năng và khả năng tương thích kernel/system call vẫn phải được test. Không buộc tất cả môi trường chạy `amd64` chỉ để dễ so sánh nếu tổ chức thực sự phát hành image ARM và yêu cầu native execution.

**Vấn đề:** Một digest **index** khóa tập manifest được phép chọn, còn một digest **platform-specific manifest** khóa artifact của platform đó. Khi báo cáo release, ghi rõ digest thuộc cấp nào và platform thực tế chạy.

### 2.5. Container ID là định danh runtime, không phải image

Một container được recreate sẽ có `.Id` mới. Container mới có thể sử dụng **cùng image ID** nếu chỉ thay environment, port hoặc mount.

Ngược lại, một người build/pull image mới dưới cùng tag nhưng **chưa recreate container** thì image ID được tag trỏ tới trên daemon có thể đã đổi, còn container cũ vẫn dùng image ID cũ.

Trước khi kết luận cập nhật thành công, đo cả:

~~~bash
cid="$(docker compose -p your-project -f compose.yaml ps -q api)"

docker inspect --format \
  'container={{.Id}} image_id={{.Image}} image_ref={{.Config.Image}} created={{.Created}}' \
  "$cid"
~~~

`your-project` chỉ là tên minh họa; thay bằng project thực sự đang điều tra. Nếu `cid` rỗng, phải kiểm tra `ps -a` và trạng thái service trước khi inspect.

## 3. Tag có thể bị đẩy lại: chuỗi thay đổi dẫn đến drift

~~~mermaid
sequenceDiagram
    participant CI as Build pipeline
    participant R as Image registry
    participant A as Host A
    participant B as Host B

    CI->>R: push team/api:stable → digest X
    A->>R: pull team/api:stable
    R-->>A: digest X
    Note over A: Container đang chạy từ X
    CI->>R: push lại team/api:stable → digest Y
    B->>R: pull team/api:stable
    R-->>B: digest Y
    Note over B: Container mới chạy từ Y
    Note over A,B: Cùng Compose image tag<br/>nhưng binary có thể khác nhau
~~~

Trong một tổ chức, đây không nhất thiết là “bug Docker”: tag `stable` được dùng chính để nhận bản mới. Vấn đề là **không ghi rõ policy**. Nếu môi trường cần ổn định, phải chọn release ID/digest, kiểm soát pull và audit. Nếu môi trường muốn tự động theo dõi tag nổi, phải chấp nhận và giám sát drift, có test/rollout/rollback rõ ràng.

Một sự cố điển hình:

1. CI đẩy `company/api:staging` → digest X.
2. Staging server A đã chạy X.
3. CI đẩy lại cùng tag `staging` → digest Y.
4. Một container trên server B được tạo sau pull, chạy Y.
5. Hai server đều báo `image: company/api:staging`, nhưng behavior khác nhau.

**Biện pháp:** Đưa digest hoặc release artifact ID vào deployment metadata, hiển thị version/digest trong báo cáo, kiểm tra trạng thái container thực tế và so sánh với manifest đã phê duyệt.

## 4. Docker Compose làm gì khi build, pull, up hoặc restart?

| Lệnh | Tác động chính | Có tự cập nhật container đang chạy không? |
|---|---|---|
| `docker build -t repo:tag ...` | Tạo image local và gán tag. | **Không.** Container cũ vẫn chạy image ID cũ. |
| `docker compose build api` | Build theo `services.api.build` nếu được khai báo. | **Không.** Cần bước recreate/up thích hợp. |
| `docker compose pull api` | Tải image registry cho service. | **Không.** Chỉ chuẩn bị image. |
| `docker compose up -d` | Tạo/reconcile model mong muốn, có thể recreate service khi image/config khác. | **Có thể.** Không đồng nghĩa zero-downtime. |
| `docker compose restart api` | Dừng và start lại container hiện tại. | **Không đổi image hoặc runtime env đã tạo.** |
| `docker compose up --force-recreate ...` | Cố ý recreate dù không cần vì model. | **Có.** Tăng downtime/blast radius nếu dùng bừa. |
| `docker compose up --no-recreate ...` | Giữ instance đã tồn tại, không recreate. | **Không áp dụng image/config mới** cho container cũ. |
| `docker compose down` | Xóa container/network của project; thường giữ named volume. | Không phải lệnh deploy an toàn mặc định. |
| `docker compose down -v` | Có thể xóa cả named/anonymous volume thuộc phạm vi project. | **Nguy hiểm cho dữ liệu cần giữ.** |

### 4.1. Tại sao chỉ `pull` chưa đủ?

Khi host có container chạy image ID X:

~~~bash
docker compose pull api
~~~

registry có thể trả về image Y dưới cùng tag; nhưng container cũ vẫn dùng X. Lệnh cần thiết tiếp theo khi đã review model đích thường là:

~~~bash
docker compose up -d --no-build
~~~

Nếu image/config hiệu lực đổi theo cách Compose nhận diện, Compose sẽ recreate container liên quan. Cần kiểm tra `docker compose ps -a`, container `.Image` và smoke thực tế — **không chỉ tin exit code 0**.

Trong lab ở dưới, image API là image **build local**. Không chạy `docker compose pull api` đối với `imagepin-api:...` vì nó không được publish lên một registry; dùng `docker build` rồi `up --no-build`.

### 4.2. `pull_policy` và ranh giới chính sách

Compose hỗ trợ `pull_policy` trong mô hình service, với các giá trị/chế độ tùy bản Compose, ví dụ:

~~~yaml
services:
  gateway:
    image: nginx:1.28-alpine
    pull_policy: missing
~~~

`missing` thường chỉ tải image khi local cache chưa có; riêng các tag như `latest` có thể được xử lý đặc biệt theo Compose version. `always` yêu cầu kiểm tra/pull từ registry mỗi lần phù hợp policy, còn `never` chỉ dùng image đã có local và sẽ fail nếu thiếu.

**Điều cốt lõi:** `pull_policy: never` hoặc một local cache lâu ngày **không làm image an toàn hay được vá CVE**. `pull_policy: always` cũng **không làm tag thành bất biến**; nó có thể khiến môi trường tự nhận bản mới dưới cùng tag. Hãy xác định mục tiêu ổn định hay cập nhật trước khi chọn policy và kiểm tra support của phiên bản Compose mục tiêu.

Các lệnh CLI cũng có tùy chọn pull ở những phiên bản nhất định; đừng trộn ngẫu nhiên policy trong file với `up --pull ...`/`pull` mà chưa xem hướng dẫn và effective behavior trên runner.

### 4.3. `image` và `build` cùng xuất hiện cần chiến lược rõ

Một service có thể khai báo cả:

~~~yaml
services:
  api:
    image: team/api:dev
    build: ./api
~~~

Compose có thể cân nhắc pull/build theo `pull_policy`, tùy lệnh và phiên bản. Nếu muốn lab dev build từ source, gọi `docker compose build` hoặc `up --build` tường minh với config thích hợp.

Nếu muốn production **chỉ chạy artifact đã build và test**, tránh khai báo `build` trong mô hình deployment production, dùng reference digest đã duyệt, `pull` rõ ràng và `up --no-build`. Như vậy không có việc rebuild ngầm tại host production rồi chạy artifact chưa đi qua CI.

## 5. Thế nào là “pin phiên bản” đủ tốt cho từng môi trường?

| Môi trường | Mục tiêu chính | Policy đề xuất theo rủi ro |
|---|---|---|
| Laptop dev | Dễ cập nhật nhưng tránh bất ngờ khi debug | Tag release rõ hoặc digest cho dependency nhạy cảm; cho phép update có chủ đích. |
| Test/CI | Re-run cùng source/artifact để tái hiện lỗi | Build từ commit đã biết; ghi image ID/digest và runner platform; tốt hơn dùng digest cho service phụ thuộc. |
| Staging | Xác minh **đúng artifact** sắp đưa vào prod | Pull digest đã publish và ký/scan theo policy; cùng image với prod, khác runtime config. |
| Production | Hạn chế drift và có rollback nhanh | Digest immutable được phê duyệt, image provenance/scan, CI-controlled promotion, logs/metrics và rollback window. |
| Demo/workshop disposable | Dễ học, giới hạn rủi ro | Tag phiên bản cụ thể, ghi chú không bảo đảm bất biến; tuyệt đối không dùng secrets/dữ liệu thật. |

Không có một quy tắc “cứ pin digest thì không cần cập nhật nữa”. Pin giúp kiểm soát **khi nào và cái gì thay**, nhưng nếu bỏ qua lịch nâng cấp image nền/dependency, bạn có thể giữ một digest có lỗ hổng đã công bố quá lâu.

### 5.1. Kiểm soát phiên bản là quản lý **thay đổi có chủ đích**

Một chính sách phát hành hoàn chỉnh bao gồm:

- Source revision và CI job ID tạo image.
- Repository và immutable digest sau push.
- Base image digest/OS packages và dependency lock khi build.
- Platform(s) đã build/test.
- SBOM, chữ ký/provenance và kết quả vulnerability scanning phù hợp.
- Release note về behavior, env, secret, network và migration.
- Review/approval trước promote staging → prod.
- Registry retention để rollback còn pull được image cũ.
- Lịch rebuild khi base image/security patches thay đổi.
- Bằng chứng runtime: container ID, image ID và smoke/health.

Image digest là **một điểm neo cho artifact**, không phải toàn bộ định nghĩa môi trường.

## 6. Cấu trúc lab Compose kiểm chứng tag và image ID

Ta dựng một stack nhiều container **không cần private registry hoặc Docker socket mount**:

- `api`: Python HTTP server đóng dấu `APP_RELEASE` ở **image build** và nhận `APP_CHANNEL` từ **runtime environment**.
- `gateway`: Nginx HTTP reverse proxy tới hostname `api` trên Docker network, chỉ publish loopback host port.
- `seed`: one-shot Alpine job tạo marker trong named volume `app_state`, chỉ chạy khi được gọi.
- `smoke`: one-shot Python job kiểm tra release, channel, marker thông qua gateway; trả nonzero khi assertion fail.
- `backend`: user-defined network.
- `app_state`: named volume dùng cho dữ liệu giả lập, chỉ đọc từ API.

### 6.1. Cây file

~~~text
compose-image-pinning-lab/
├── compose.yaml
├── .env.rel-001
├── .env.rel-002
├── .env.mutable-001
├── .env.mutable-002
├── .gitignore
├── api/
│   ├── Dockerfile
│   ├── .dockerignore
│   └── server.py
├── nginx/
│   └── default.conf
├── tests/
│   └── smoke.py
└── artifacts/
~~~

**Các file `.env.*` trong lab chỉ chứa giá trị demo không nhạy cảm.** `artifacts/` chỉ dùng để ghi nhận đầu ra lab, không chứa dữ liệu người dùng. Với production, không lưu PAT, DB passwords, SSH keys hoặc full Docker config trong .env rồi commit.

### 6.2. `.gitignore`

~~~gitignore
artifacts/
.env.local
.env.production
secrets/
__pycache__/
*.pyc
~~~

`.gitignore` không thể thu hồi secret đã từng commit; khi lộ credential phải rotate/revoke theo chính sách.

## 7. Mã Python API cho lab

### 7.1. `api/Dockerfile`

~~~dockerfile
FROM python:3.12-alpine

ARG APP_RELEASE=rel-001

WORKDIR /app

ENV APP_RELEASE=${APP_RELEASE} \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

COPY server.py /app/server.py

EXPOSE 8000
CMD ["python", "-u", "/app/server.py"]
~~~

**Thiết kế cố ý:** `APP_RELEASE` được gắn vào image lúc build; `APP_CHANNEL` không có trong image mà do Compose truyền khi tạo container. Như vậy hai endpoint sẽ giúp chứng minh “binary/image nào” khác “runtime config nào”.

`FROM python:3.12-alpine` là tag có thể thay đổi, **chỉ dùng để minh họa local build**. Khi phát hành thật, phải lấy digest base đã xác minh, kiểm tra policy cập nhật, dependency/provenance và nền tảng build. Build cùng commit hai ngày khác nhau trên một base tag đã đổi vẫn có thể tạo artifact khác nhau.

Không dùng Dockerfile `ARG`/`ENV` để cất secret; giá trị build có thể xuất hiện trong metadata/cache/history.

### 7.2. `api/.dockerignore`

~~~dockerignore
__pycache__/
*.pyc
.env
.env.*
secrets/
artifacts/
~~~

Lệnh build sử dụng `api/` làm context, nên file ignore phải ở **api/.dockerignore**. Không để credentials trong context dù đã thêm ignore; người dùng có thể thay đổi Dockerfile/ignore trong một build khác.

### 7.3. `api/server.py`

~~~python
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit
import json
import os

APP_RELEASE = os.environ.get("APP_RELEASE", "unknown")
APP_CHANNEL = os.environ.get("APP_CHANNEL", "unspecified")
RECORD_PATH = "/data/record.txt"


class Handler(BaseHTTPRequestHandler):
    def send_json(self, status, payload):
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        path = urlsplit(self.path).path

        if path == "/healthz":
            self.send_json(200, {"status": "ready"})
            return

        if path == "/version":
            self.send_json(200, {
                "release": APP_RELEASE,
                "channel": APP_CHANNEL,
            })
            return

        if path == "/record":
            try:
                with open(RECORD_PATH, encoding="utf-8") as file:
                    marker = file.read().strip()
            except (FileNotFoundError, PermissionError):
                self.send_json(503, {"error": "record unavailable"})
                return

            self.send_json(200, {"marker": marker})
            return

        self.send_json(404, {"error": "not found"})

    def log_message(self, fmt, *args):
        print("api:", fmt % args, flush=True)


if __name__ == "__main__":
    print(
        f"API listening on :8000 release={APP_RELEASE}",
        flush=True,
    )
    ThreadingHTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
~~~

API dùng thư viện chuẩn, không cần pip packages. Volume chứa file tĩnh nên ta không cần DB server nóng; đây là **lab image/version**, không phải hướng dẫn backup database production.

### 7.4. Ý nghĩa endpoint

| Endpoint | Điều kiểm tra | Không chứng minh |
|---|---|---|
| `GET /healthz` | Process còn phục vụ HTTP. | Image phiên bản đúng, dữ liệu volume đủ, nghiệp vụ đúng. |
| `GET /version` | Giá trị image `APP_RELEASE` và runtime `APP_CHANNEL`. | Artifact đã ký hoặc không có CVE. |
| `GET /record` | API có đọc được marker từ named volume. | Tất cả dữ liệu nghiệp vụ/backup nhất quán. |

`APP_RELEASE` là nhãn lab, không phải một chữ ký bảo mật. Một image độc hại có thể tự khai sai release string. Vì vậy ngoài response cần đối chiếu **image ID/digest** và provenance theo nguồn tin cậy.

## 8. Nginx gateway dùng Docker DNS khi API được recreate

File `nginx/default.conf`:

~~~nginx
server {
    listen 80;
    server_name _;

    # Docker embedded DNS của user-defined network.
    resolver 127.0.0.11 valid=5s ipv6=off;
    resolver_timeout 3s;

    location / {
        set $backend "api:8000";
        proxy_pass http://$backend;

        proxy_http_version 1.1;
        proxy_set_header Host $host;
        proxy_connect_timeout 3s;
        proxy_read_timeout 10s;
    }
}
~~~

Nginx được cấu hình dynamic name resolution để giảm rủi ro giữ IP cũ khi Compose tạo lại API container. Vì `proxy_pass` có biến nhưng không có URI mới, nó chuyển tiếp đường dẫn request đang nhận tới API.

Điều này giúp lab dễ quan sát **hai lần cập nhật liên tiếp** mà không cần reload gateway thủ công sau mỗi lần container IP thay đổi. Tuy vậy, DNS refresh **không bảo đảm zero-downtime**: request có thể fail trong thời gian API bị stop/recreate/start, và gateway có thể tạm `unhealthy`.

## 9. `compose.yaml` hoàn chỉnh: network, volume, healthcheck và tools

~~~yaml
services:
  api:
    image: "${APP_IMAGE:?Set APP_IMAGE}"
    environment:
      APP_CHANNEL: "${APP_CHANNEL:?Set APP_CHANNEL}"
      PYTHONDONTWRITEBYTECODE: "1"
    user: "65534:65534"
    read_only: true
    tmpfs:
      - /tmp
    volumes:
      - type: volume
        source: app_state
        target: /data
        read_only: true
    networks:
      - backend
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/healthz', timeout=2)"
      interval: 5s
      timeout: 3s
      retries: 8
      start_period: 5s

  gateway:
    image: nginx:1.28-alpine
    ports:
      - "127.0.0.1:${WEB_PORT:-8080}:80"
    volumes:
      - ./nginx/default.conf:/etc/nginx/conf.d/default.conf:ro
    networks:
      - backend
    depends_on:
      api:
        condition: service_healthy
    healthcheck:
      test: ["CMD-SHELL", "wget -q -O /dev/null http://127.0.0.1/version || exit 1"]
      interval: 5s
      timeout: 3s
      retries: 8
      start_period: 5s

  seed:
    image: alpine:3.22
    profiles: ["tools"]
    network_mode: none
    volumes:
      - app_state:/data
    command:
      - sh
      - -ec
      - |
        if [ -e /data/record.txt ]; then
          echo "STOP: record already exists" >&2
          exit 8
        fi
        printf '%s\n' 'DEMO-RECORD-001' > /data/record.txt
        chmod 644 /data/record.txt
        echo "SEED_OK"

  smoke:
    image: python:3.12-alpine
    profiles: ["tests"]
    networks:
      - backend
    environment:
      EXPECTED_RELEASE: "${EXPECTED_RELEASE:?Set EXPECTED_RELEASE}"
      EXPECTED_CHANNEL: "${APP_CHANNEL:?Set APP_CHANNEL}"
    volumes:
      - ./tests/smoke.py:/tests/smoke.py:ro
    depends_on:
      gateway:
        condition: service_healthy
    command: ["python", "-u", "/tests/smoke.py"]

networks:
  backend:

volumes:
  app_state:
~~~

**Giải thích theo service:**

- `api` chỉ đọc `app_state`, chạy UID không đặc quyền và filesystem read-only. Những hạn chế này giảm quyền trong container, **không** hạn chế quyền người điều khiển Docker daemon.
- `gateway` là service duy nhất publish host port, bind loopback để lab không được mở công khai ngoài mạng.
- `seed` dùng network none, ghi marker **một lần**, từ chối overwrite; được gọi có chủ đích theo profile. Không cho nó chạy mặc định mỗi lần deploy, vì lệnh seed có thể che vấn đề volume bị thay/đổi project.
- `smoke` có image riêng và test riêng. Nó nhận `EXPECTED_RELEASE` từ env file nhưng **không** tự làm thay `api.APP_RELEASE` nằm trong image.
- `app_state` là named volume bền vững theo project. Khi API bị recreate để dùng image mới, không cần xóa volume. `down -v` vẫn nguy hiểm vì có thể xóa dữ liệu này.
- **Chính gateway và smoke cũng dùng image tags**. Muốn tái hiện production thật, phải kiểm soát digest của **mọi image service**, không chỉ API.

### Không nhầm thay image với thay data

Nếu `APP_IMAGE` đổi từ `rel-001` sang `rel-002`, API có thể cần recreate. Nhưng named volume `app_state` không bị “nâng version” theo image, và marker trong volume vẫn còn. Nếu image mới thay data schema, cần migration/backup/compatibility policy riêng.

## 10. Smoke test kiểm tra image release, runtime channel và volume

File `tests/smoke.py`:

~~~python
import json
import os
from urllib.request import urlopen

EXPECTED_RELEASE = os.environ["EXPECTED_RELEASE"]
EXPECTED_CHANNEL = os.environ["EXPECTED_CHANNEL"]

with urlopen("http://gateway/version", timeout=8) as response:
    assert response.status == 200
    observed = json.load(response)

assert observed["release"] == EXPECTED_RELEASE, observed
assert observed["channel"] == EXPECTED_CHANNEL, observed

with urlopen("http://gateway/record", timeout=8) as response:
    assert response.status == 200
    record = json.load(response)

assert record["marker"] == "DEMO-RECORD-001", record

print(
    "SMOKE_OK",
    json.dumps(observed, ensure_ascii=False),
    flush=True,
)
~~~

Hai assertions giúp bắt trường hợp deploy sai:

1. Image mới đã được chạy nhưng `APP_CHANNEL` vẫn là giá trị cũ.
2. Runtime config mới được recreate nhưng image ID/release vẫn cũ.

Kết quả smoke pass chỉ chứng minh những endpoint và dữ liệu mà bài kiểm tra. Nó **không** thay image signature verification, vulnerability scan hoặc kiểm thử nghiệp vụ đầy đủ.

## 11. Bốn file env giúp tách điều nào thay đổi

### 11.1. `.env.rel-001`

~~~dotenv
APP_IMAGE=imagepin-api:rel-001
APP_CHANNEL=dev-demo
EXPECTED_RELEASE=rel-001
WEB_PORT=8080
~~~

### 11.2. `.env.rel-002`

~~~dotenv
APP_IMAGE=imagepin-api:rel-002
APP_CHANNEL=dev-demo
EXPECTED_RELEASE=rel-002
WEB_PORT=8080
~~~

Hai file trên đổi **image reference**; chúng giữ `APP_CHANNEL` và host port cố định để cô lập nguyên nhân khác biệt khi cập nhật API.

### 11.3. `.env.mutable-001`

~~~dotenv
APP_IMAGE=imagepin-api:lab-current
APP_CHANNEL=mutable-lab
EXPECTED_RELEASE=rel-001
WEB_PORT=8080
~~~

### 11.4. `.env.mutable-002`

~~~dotenv
APP_IMAGE=imagepin-api:lab-current
APP_CHANNEL=mutable-lab
EXPECTED_RELEASE=rel-002
WEB_PORT=8080
~~~

Trong cặp file mutable, **`APP_IMAGE` và `APP_CHANNEL` giống hệt nhau**; chỉ `EXPECTED_RELEASE` của **smoke test** thay đổi để phản ánh release kỳ vọng. Chúng ta sẽ **gán lại local tag `lab-current`** từ image `rel-001` sang image `rel-002`, rồi quan sát Compose có phát hiện image ID mới và recreate API không.

Điểm cần hiểu: `EXPECTED_RELEASE` nằm ở `services.smoke.environment`, không phải `services.api.environment`. Việc thay biến này chỉ làm thay model của service one-shot `smoke`; **nó không làm thay model runtime của API**. Khi API recreate dù `api.image` vẫn cùng tag, bằng chứng quan trọng là **image ID/tag mapping đã đổi**.

### Kiểm tra các file env trước khi thực hành

Cây thư mục ở mục 6.1 liệt kê đủ bốn file: `.env.rel-001`, `.env.rel-002`, `.env.mutable-001` và `.env.mutable-002`. Dùng hai file mutable riêng để quan sát cùng tag chuyển image ID **mà không cần sửa tay một env file giữa các lần thử**.

Khi chuyển kịch bản, luôn truyền đúng file trong `--env-file` và kiểm tra effective `docker compose config` trước khi gọi `up`.

### Không trộn env file với credential store

`--env-file` chỉ cấp biến để Compose nội suy mô hình, không phải secret vault. File lab không có token. Trong môi trường thật, registry authentication phải được quản lý qua Docker CLI/credential helper/CI identity, còn DB/API runtime secrets được cấp riêng cho service có quyền sử dụng.

Nếu shell đã export `APP_IMAGE` hoặc `APP_CHANNEL`, giá trị shell có thể **ghi đè** file env theo precedence của Compose. Vì vậy mọi lần đo phải kiểm tra effective config và tránh môi trường shell bị ô nhiễm.

## 12. Build hai image release từ cùng mã nguồn

Đặt terminal ở thư mục `compose-image-pinning-lab`, đã tạo đủ file:

~~~bash
docker context show
docker version
docker compose version

docker build \
  --build-arg APP_RELEASE=rel-001 \
  -t imagepin-api:rel-001 \
  -f api/Dockerfile api

docker build \
  --build-arg APP_RELEASE=rel-002 \
  -t imagepin-api:rel-002 \
  -f api/Dockerfile api
~~~

Ở đây:

- `-f api/Dockerfile` chọn Dockerfile.
- `api` cuối lệnh là **build context**.
- `APP_RELEASE` là build arg công khai làm hai image có giá trị `ENV APP_RELEASE` khác nhau.
- `-t imagepin-api:rel-001` và `:rel-002` là **local tags** để lab chọn image.
- Không có Docker registry private, nên không cần `docker login` và không cần push.
- Có thể cần network để Docker tải base image lần đầu. Không có Internet/registry permission thì build có thể fail trước khi lab chạy.

### Kiểm tra image IDs thay vì chỉ tin tag

~~~bash
docker image inspect imagepin-api:rel-001 \
  --format 'rel-001 image_id={{.Id}}'

docker image inspect imagepin-api:rel-002 \
  --format 'rel-002 image_id={{.Id}}'
~~~

Với Dockerfile trên và build arg khác nhau, hai image thường có image ID khác nhau. Nếu output không như vậy, hãy kiểm tra build command, Docker context và việc `APP_RELEASE` có thực sự được đưa vào image environment.

**Giới hạn của thí nghiệm:** Hai image khác nhau về giá trị `APP_RELEASE` không chứng minh source code đã đổi. Mục đích chỉ để tạo hai image artifacts dễ phân biệt; ở công ty, release version phải gắn với source revision, test result, build provenance và artifact digest.

### Base tag có thể thay khi build lại

Ngay cả với cùng `APP_RELEASE=rel-001` và cùng source, một lần build sau này có thể tạo image khác vì `python:3.12-alpine` đã được cập nhật, build environment khác hoặc công cụ thay đổi.

Trong pipeline production, pin base image digest đã xác minh hoặc khóa base resolution theo policy; ghi output artifact digest và provenance. Nếu cần nhận security patch, **cố ý cập nhật digest**, build/test lại và promote bản mới — không để drift không được quan sát.

## 13. Hàm gọi Compose và snapshot trước/sau

Để luôn dùng cùng project trong một phiên lab, định nghĩa Bash function:

~~~bash
dc() {
  local env_file="$1"
  shift
  docker compose \
    -p imagepin-lab \
    --env-file "$env_file" \
    -f compose.yaml \
    "$@"
}
~~~

**Lưu ý:** `-p imagepin-lab` cố định project/container/volume trong phiên thử. Trên một Docker daemon đang chia sẻ với project khác, phải chọn project và image tags **riêng**, không dùng lab để ghi đè image tag đang được workload khác sử dụng. Với project đã tồn tại từ một lần thử cũ, cần inspect volume/container trước khi chạy seed; không xóa tài nguyên chỉ để có một màn demo sạch.

### Tạo artifact directory chỉ cho kết quả lab

~~~bash
mkdir -p artifacts
~~~

### Hàm snapshot

~~~bash
snapshot() {
  local env_file="$1"
  local name cid

  echo "=== Compose snapshot: $env_file ==="
  dc "$env_file" ps -a

  for name in api gateway; do
    cid="$(dc "$env_file" ps -q "$name")"

    if [ -z "$cid" ]; then
      echo "$name: no running container"
      continue
    fi

    docker inspect --format \
      '{{.Name}} container_id={{.Id}} image_id={{.Image}} image_ref={{.Config.Image}} created={{.Created}} started={{.State.StartedAt}}' \
      "$cid"
  done
}
~~~

Giải thích:

| Field | Giá trị quan sát được | Chỉ ra điều gì? |
|---|---|---|
| `container_id` | `.Id` | ID đổi nếu container instance mới được tạo. |
| `image_id` | `.Image` | Image thực sự được container này sử dụng. |
| `image_ref` | `.Config.Image` | Reference tại thời điểm tạo; tag có thể trỏ nội dung khác về sau. |
| `created` | `.Created` | Thời điểm container instance được tạo. |
| `started` | `.State.StartedAt` | Thời điểm process gần nhất được khởi động, kể cả restart trong cùng container. |

Đừng chỉ so `StartedAt` để kết luận container đã được recreate: một restart process có thể đổi thời điểm start nhưng giữ cùng container ID/image ID.

### Xác nhận mô hình trước mọi lần up

~~~bash
dc .env.rel-001 config -q
dc .env.rel-001 config --images
dc .env.rel-001 config --services
~~~

`config -q` kiểm tra cú pháp/mô hình sau nội suy; `config --images` có thể liệt kê các image references, **không xác minh registry digest hiện tại**, và `config --services` cho biết những services tồn tại trong model.

Trong hệ thống thật, output đầy đủ của `docker compose config` có thể chứa giá trị nội suy nhạy cảm. Không tự động upload lên CI public logs.

## 14. Kịch bản A — chạy release rel-001 và ghi lại chứng cứ

### 14.1. Khởi tạo marker của volume (một lần)

~~~bash
dc .env.rel-001 --profile tools run --rm -T seed
~~~

Kỳ vọng:

~~~text
SEED_OK
~~~

Nếu seed báo `STOP: record already exists`, có thể volume từ lần trước **đang chứa dữ liệu**. Không chạy `docker compose down -v` để ép seed pass; thay vào đó inspect project/volume hoặc chọn project lab mới một cách có kiểm soát.

### 14.2. Chạy stack

~~~bash
dc .env.rel-001 up -d --no-build
dc .env.rel-001 ps -a
dc .env.rel-001 logs --no-color --timestamps --tail=80 api gateway
~~~

Khi gateway/API healthy:

~~~bash
curl -i http://127.0.0.1:8080/version
curl -i http://127.0.0.1:8080/record

dc .env.rel-001 --profile tests run --rm -T smoke
snapshot .env.rel-001
~~~

Kỳ vọng `GET /version`:

~~~json
{
  "release": "rel-001",
  "channel": "dev-demo"
}
~~~

Và smoke:

~~~text
SMOKE_OK {"release": "rel-001", "channel": "dev-demo"}
~~~

### 14.3. Ghi container và image IDs

~~~bash
api_001="$(dc .env.rel-001 ps -q api)"
gateway_001="$(dc .env.rel-001 ps -q gateway)"

docker inspect --format '{{.Image}}' "$api_001" \
  > artifacts/api-image-id-001.txt

docker inspect --format '{{.Id}}' "$api_001" \
  > artifacts/api-container-id-001.txt
~~~

`artifacts/` giữ chứng cứ trong workspace lab. Không lưu token/secret hoặc raw inspect JSON vào thư mục upload public.

**Ghi chú:** Nginx và API có thể dùng image IDs khác nhau, nhưng đó là điều hiển nhiên. Quan sát quan trọng ở kịch bản tiếp theo là **API trước/sau**, còn gateway là service so sánh có đổi hay không.

## 15. Kịch bản B — chuyển sang rel-002 có image tag riêng

Trước khi update, kiểm tra mô hình:

~~~bash
dc .env.rel-002 config -q
dc .env.rel-002 config --images

docker image inspect imagepin-api:rel-002 \
  --format '{{.Id}}'
~~~

Thực hiện:

~~~bash
dc .env.rel-002 up -d --no-build

curl -i http://127.0.0.1:8080/version
dc .env.rel-002 --profile tests run --rm -T smoke
snapshot .env.rel-002
~~~

Kỳ vọng response:

~~~json
{
  "release": "rel-002",
  "channel": "dev-demo"
}
~~~

### 15.1. So sánh IDs

~~~bash
api_002="$(dc .env.rel-002 ps -q api)"
gateway_002="$(dc .env.rel-002 ps -q gateway)"

printf 'API recreated? %s\n' \
  "$([ "$api_001" != "$api_002" ] && echo yes || echo no)"

printf 'Gateway recreated? %s\n' \
  "$([ "$gateway_001" != "$gateway_002" ] && echo yes || echo no)"
~~~

**Kỳ vọng trong lab chuẩn:**

- API container ID **đổi** vì image reference của service đã đổi.
- `api` dùng image ID của `imagepin-api:rel-002`, không phải v1.
- Gateway có thể **giữ nguyên container ID** vì image/config của gateway không thay. Nhưng gateway vẫn có thể trả lỗi HTTP tạm thời trong lúc API stop/recreate.
- Named volume `app_state` vẫn giữ marker `DEMO-RECORD-001`. Thay image không có lý do tự xóa named volume.
- Image `imagepin-api:rel-001` vẫn có thể tồn tại local hoặc trong registry cho mục đích rollback; không auto-prune trong cửa sổ release.

Nếu gateway bị recreate, kiểm tra những nguyên nhân ngoài thay API: image Nginx được pull cập nhật, config hash của gateway thay, flag `--force-recreate`/dependency restart, thao tác song song trên cùng daemon hoặc Compose version. **Bằng chứng runtime được ưu tiên hơn dự đoán.**

### 15.2. Image mới không bảo đảm ứng dụng mới khỏe

Một API image có thể có binary khác nhưng lỗi khi khởi động, không đọc được volume, hoặc không tương thích schema. Vì thế chỉ thấy `image_id` khác chưa thể tuyên bố deploy PASS; healthcheck và smoke vẫn cần thiết.

## 16. Kịch bản C — **cùng tag** nhưng local image ID bị thay

Đây là phần chứng minh rõ nhất tại sao tag không đủ.

### 16.1. Gán tag `lab-current` cho image rel-001

~~~bash
docker image tag imagepin-api:rel-001 imagepin-api:lab-current

docker image inspect imagepin-api:lab-current \
  --format 'before image_id={{.Id}}'
~~~

Đưa cùng Compose project về model dùng tag `lab-current`:

~~~bash
dc .env.mutable-001 config -q
dc .env.mutable-001 up -d --no-build

curl -i http://127.0.0.1:8080/version
dc .env.mutable-001 --profile tests run --rm -T smoke
snapshot .env.mutable-001
~~~

Kỳ vọng API chạy `rel-001` với `APP_CHANNEL=mutable-lab`, vì đây là image hiện được tag `lab-current` trỏ tới.

Chụp dữ kiện:

~~~bash
api_mutable_before="$(dc .env.mutable-001 ps -q api)"

docker inspect --format \
  'container={{.Id}} used_image_id={{.Image}} image_ref={{.Config.Image}}' \
  "$api_mutable_before"
~~~

### 16.2. Gán lại **cùng tag** cho image rel-002

~~~bash
docker image tag imagepin-api:rel-002 imagepin-api:lab-current

docker image inspect imagepin-api:lab-current \
  --format 'after image_id={{.Id}}'
~~~

**Chưa gọi `up`.** Lúc này local tag `imagepin-api:lab-current` trỏ tới image ID rel-002, nhưng container `api` đang chạy vẫn dùng image ID rel-001.

Kiểm chứng khoảng chênh đó trước khi recreate:

~~~bash
docker inspect --format '{{.Image}}' "$api_mutable_before"

curl -i http://127.0.0.1:8080/version
~~~

Kỳ vọng API vẫn trả `rel-001` trong khi `docker image inspect imagepin-api:lab-current` trả về image ID rel-002.

**Đây là drift giữa tag reference hiện tại và artifact của container đang chạy**, không phải Docker tự ý đổi binary của process đang chạy.

### 16.3. Cho Compose reconcile trên cùng tag

~~~bash
dc .env.mutable-002 config -q
dc .env.mutable-002 up -d --no-build

curl -i http://127.0.0.1:8080/version
dc .env.mutable-002 --profile tests run --rm -T smoke
snapshot .env.mutable-002
~~~

Đối chiếu:

~~~bash
api_mutable_after="$(dc .env.mutable-002 ps -q api)"

printf 'API container changed? %s\n' \
  "$([ "$api_mutable_before" != "$api_mutable_after" ] && echo yes || echo no)"

docker inspect --format \
  'container={{.Id}} used_image_id={{.Image}} image_ref={{.Config.Image}}' \
  "$api_mutable_after"
~~~

**Kỳ vọng với Compose v2 thông thường:** API bị recreate do image ID được tag `lab-current` trỏ tới đã đổi, mặc dù `api.image` và `APP_CHANNEL` không đổi. Sau `up`, `/version` trả `rel-002` và smoke mới pass.

Một phiên bản/lệnh/pull policy cụ thể có thể làm hành vi khác. Nếu container không recreate, hãy kiểm tra `docker compose version`, effective image, image ID và các tùy chọn đang dùng; không kết luận tag là bất biến chỉ vì một lần thử không đổi.

### 16.4. Bài học áp dụng cho registry tag

Trên registry, tương tự việc gán lại local tag là **push một manifest mới vào cùng tag**. Một máy chưa pull bản mới có thể vẫn chạy X, máy đã pull và reconcile có thể chạy Y.

Sự khác biệt: local `docker image tag` **không đẩy** image lên registry. Lab chứng minh cơ chế reference/tag và container image ID trên một daemon; muốn kiểm chứng behavior của registry thật cần một repository test được cấp quyền và audit các lần push/pull.

## 17. Rollback về artifact đã biết mà không xóa volume

Trong lab, sau `rel-002` hoặc tag mutable, trở lại reference `rel-001` đã build trước:

~~~bash
dc .env.rel-001 config -q
dc .env.rel-001 up -d --no-build

curl -i http://127.0.0.1:8080/version
dc .env.rel-001 --profile tests run --rm -T smoke
snapshot .env.rel-001
~~~

Kỳ vọng:

~~~json
{
  "release": "rel-001",
  "channel": "dev-demo"
}
~~~

API container có thể bị recreate lần nữa. `app_state` vẫn tồn tại; không dùng `down -v` để rollback release.

### Rollback theo tag cũ không đủ nếu tag đã bị ghi đè

Trong registry production, nếu tag `release-001` từng trỏ digest X rồi bị gán lại Y, việc đổi Compose về `release-001` không chắc tái tạo artifact X.

**Vì vậy một release manifest nên giữ immutable digest X và runtime config revision tương ứng.** Rollback có nghĩa trở về **đúng image digest + đúng config**, không chỉ đổi chữ trên tag.

### Rollback binary có thể không rollback dữ liệu

Nếu image mới đã chạy database migration hoặc ghi state theo schema mới, artifact cũ có thể không còn đọc được dữ liệu hiện tại. Trước rollback, phải đánh giá backward compatibility, migration, backup/PITR và yêu cầu business continuity.

Trong lab chỉ có marker file read-only nên không phát sinh schema migration; đó là giới hạn rõ ràng của bài thực hành.

## 18. Registry digests: lấy từ đâu, kiểm tra thế nào?

Với image local do `docker build` tạo, có thể **chưa có** `RepoDigests` của registry:

~~~bash
docker image inspect imagepin-api:rel-001 \
  --format 'id={{.Id}} repo_digests={{json .RepoDigests}}'
~~~

Nếu `RepoDigests` rỗng, **không tự suy một registry digest từ local image ID**. Hãy phân biệt output của image store với manifest digest thực sự được registry trả sau push/pull.

### 18.1. Quy trình registry cho artifact phát hành

1. CI build image từ commit được duyệt, chạy unit/integration tests.
2. CI push image lên registry với **tag build ID/commit SHA**, có policy không ghi đè.
3. CI đọc **digest được registry xác nhận** sau push, ghi vào release manifest cùng platform(s).
4. CI/registry kiểm tra image provenance/signature/SBOM/vulnerability policies.
5. Deploy dùng reference `registry/repo@sha256:digest`, không suy từ tên tag.
6. Trước `up`, pull đúng digest và kiểm tra thành công.
7. Sau `up`, đối chiếu container `.Image`, model effective và smoke/health để chắc artifact đang chạy.
8. Giữ digest bản trước trong registry đủ lâu cho rollback.

### 18.2. Ví dụ kiểm tra manifest registry

Khi đã có registry/repository/image tag thật và được cấp quyền, có thể dùng một công cụ có khả năng inspect manifest, chẳng hạn:

~~~bash
docker buildx imagetools inspect \
  registry.example.com/team/api:release-001
~~~

Đây là **cú pháp minh họa**, không phải lệnh đảm bảo chạy với repository placeholder. `buildx imagetools` cần Docker CLI plugin hỗ trợ, registry có thể yêu cầu login, và output phụ thuộc manifest/index.

Với Docker image đã pull, có thể quan sát:

~~~bash
docker image inspect \
  registry.example.com/team/api:release-001 \
  --format 'id={{.Id}} repo_digests={{json .RepoDigests}}'
~~~

Lệnh thứ hai chỉ hoạt động nếu local Engine có image theo reference tương ứng. `RepoDigests` giúp nối repository với digest biết được, nhưng **không phải bằng chứng độc lập** rằng runtime container đang dùng đúng artifact nếu chưa inspect container.

### 18.3. Không tự tạo digest từ tag hoặc tên release

Một lỗi nghiêm trọng là viết:

~~~dotenv
APP_IMAGE=registry.example.com/team/api@sha256:some-release-name
~~~

Cú pháp này **không hợp lệ** vì phần digest cần giá trị theo chuẩn hash thực. Một lỗi khác là lấy hash của source Git commit rồi gắn vào `@sha256:...`, như thể source commit hash là manifest digest. **Git commit SHA, image config ID và registry manifest digest là những định danh cho đối tượng khác nhau**.

### 18.4. Digest pin không có nghĩa bỏ scan/update

Nếu digest X có lỗ hổng bảo mật, không đổi X tại registry như cách sửa. Hãy build image Y mới từ base/dependencies đã cập nhật, test/scan/approve, rồi thay digest từ X sang Y trong release config, chạy rollout và giữ đường rollback theo chính sách.

Pin digest giúp làm thay đổi **có kiểm soát**, không nên biến thành lý do để bỏ trì hoãn vá lỗ hổng.

## 19. Dùng **một artifact**, không build lại ở từng môi trường

Một anti-pattern thường gặp:

~~~text
Dev build  -> dev tag
Staging build lại từ source -> staging tag
Production build lại từ source -> prod tag
~~~

Ngay cả khi ba job checkout **cùng commit**, các build này có thể dùng base image, dependency mirror, package version, compiler, filesystem timestamps hoặc builder khác nhau. Vì thế “cùng source commit” **không tự bảo đảm** ba image artifacts giống nhau.

### Luồng promotion tốt hơn

~~~mermaid
flowchart TD
    A["Commit được duyệt"] --> B["CI build một release artifact"]
    B --> C["Unit/integration tests + security checks"]
    C --> D["Push registry immutable release"]
    D --> E["Lấy manifest/index digest đã xác minh"]
    E --> F["Staging pull digest + test"]
    F --> G{"Staging đạt policy?"}
    G -->|Có, approval| H["Production pull chính digest ấy"]
    G -->|Không| I["Dừng promotion, sửa và build release mới"]
    H --> J["Health, smoke, metrics và evidence"]
    J --> K["Giữ digest cũ cho rollback"]
~~~

Ý nghĩa:

- **Build một lần, triển khai nhiều lần** dùng cùng artifact digest theo platform.
- Dev/test/staging/prod có thể dùng **cấu hình runtime khác nhau** và dữ liệu khác nhau, nhưng biết chính xác binary nào đang chạy.
- Một lần cập nhật image là **một release có metadata**, không phải hành động “pull latest cho đến khi hết lỗi”.
- Rollback phải dùng **digest và config revision tương ứng**, không chỉ gõ lại một tag có thể đã bị đẩy lại.

### 19.1. Release manifest mẫu

~~~yaml
release_id: example-release-001
source_commit: "<reviewed-commit>"
compose_revision: "<reviewed-config-commit>"
images:
  api:
    ref: "registry.example.com/team/api@sha256:<verified-api-digest>"
    platform: linux/amd64
  gateway:
    ref: "docker.io/library/nginx@sha256:<verified-gateway-digest>"
    platform: linux/amd64
tests:
  integration: passed
  supply_chain_policy: reviewed
rollback:
  previous_release_id: example-release-000
~~~

Đây là **mẫu metadata minh họa**, không phải file đang tồn tại trong lab. Những `<...>` là placeholders chưa được xác minh.

Ở production cần ghi thêm tên Docker context/host, service versions, dữ liệu/migration state, secret revision metadata (không phải secret contents) và thời điểm phê duyệt. Không đưa DB password hoặc registry PAT vào release manifest.

### 19.2. Mẫu Compose production tham chiếu digest

~~~yaml
services:
  api:
    image: "${API_IMAGE:?Approved immutable API image required}"
    platform: "${API_PLATFORM:-linux/amd64}"
    environment:
      APP_CHANNEL: "${APP_CHANNEL:?Environment required}"
    networks:
      - backend
    # healthcheck, volume và runtime secrets theo service thực tế.

  gateway:
    image: "${GATEWAY_IMAGE:?Approved gateway digest required}"
    networks:
      - backend

networks:
  backend:
~~~

File env của một release có thể chứa:

~~~dotenv
API_IMAGE=registry.example.com/team/api@sha256:<verified-api-digest>
GATEWAY_IMAGE=docker.io/library/nginx@sha256:<verified-nginx-digest>
APP_CHANNEL=staging
API_PLATFORM=linux/amd64
~~~

**Không chạy nguyên mẫu trên**: image placeholders không tồn tại; gateway thiếu ports/proxy config/healthcheck của ứng dụng thật. Nó chỉ minh họa **cấu trúc reference bất biến cho từng service**.

### 19.3. Pin một service thôi chưa đủ

Một stack có API pin digest nhưng Redis, DB, message broker hoặc gateway vẫn ở `:latest` có thể gặp drift do một dependency bị cập nhật. Release plan cần kiểm soát **toàn bộ image trong model hiệu lực**, kể cả one-shot migrations, test tools và sidecars có ảnh hưởng đến dữ liệu/môi trường.

Một phát hành chỉ định update API không nên âm thầm update DB image. Nếu có CVE bắt buộc update DB, hãy đưa vào release scope riêng với backup, compatibility và migration review.

## 20. Ví dụ CI build/publish với digest được trả về

Một mẫu GitHub Actions **minh họa**, sử dụng repository GHCR của một tổ chức giả định. Chỉ kích hoạt thủ công trên branch/workflow được tổ chức tin cậy, không cấp token publish cho code pull request chưa được review.

~~~yaml
name: Publish immutable Compose API image

on:
  workflow_dispatch:

permissions:
  contents: read

jobs:
  publish:
    runs-on: ubuntu-latest
    permissions:
      contents: read
      packages: write

    outputs:
      image_digest: ${{ steps.build.outputs.digest }}

    steps:
      - uses: actions/checkout@v4

      - uses: docker/setup-buildx-action@v3

      - uses: docker/login-action@v3
        with:
          registry: ghcr.io
          username: ${{ github.actor }}
          password: ${{ secrets.GITHUB_TOKEN }}

      - name: Build and push approved image
        id: build
        uses: docker/build-push-action@v6
        with:
          context: ./api
          push: true
          tags: ghcr.io/example-org/imagepin-api:${{ github.sha }}
          build-args: |
            APP_RELEASE=${{ github.sha }}
          platforms: linux/amd64

      - name: Record registry digest
        run: |
          echo "Digest output is available for the release manifest."
          test -n "${{ steps.build.outputs.digest }}"
~~~

Các ràng buộc trước khi dùng trong dự án thật:

- Thay `example-org` bằng namespace registry **được phê duyệt** và chuẩn hóa theo yêu cầu registry.
- `GITHUB_TOKEN` phải được cấp quyền publish đúng package/repository. `packages: write` ở workflow chưa đủ nếu registry/package access policy không cho phép.
- `build-push-action` trả digest của artifact được push trong output tương ứng; phải ghi lại reference đầy đủ `registry/repo@sha256:...` và loại manifest/index để deploy.
- Workflow chỉ minh họa build/push. **Nó chưa chạy integration tests, SBOM/signing, CVE gates hoặc deploy**; phải bổ sung các job/gates phù hợp trước khi production promotion.
- CI thật nên pin GitHub Actions bằng **commit SHA đã xác minh** theo policy supply-chain, và có kế hoạch cập nhật dependencies/actions. Các tag `@v3`/`@v6` giúp ví dụ dễ đọc, không phải bảo chứng nội dung action bất biến.
- Không cấp credentials production Docker daemon cho job chỉ làm nhiệm vụ publish image.
- Với multi-platform artifacts, xây cả platform được hỗ trợ và test từng platform quan trọng; không tự kết luận cùng digest index nghĩa cùng kiến trúc binary.

### 20.1. Một job deploy nên có quyền khác

Job publisher cần `push` đúng repository; job staging/prod thường chỉ cần `pull` cùng quyền thao tác Docker daemon/context **được cấp riêng**. Không chia một token admin registry cho cả CI test, publish và production.

Nếu dùng robot token ở CLI, cách nhập an toàn hơn so với `-p <password>` là:

~~~bash
printf '%s' "$REGISTRY_READ_TOKEN" |
  docker login registry.example.com \
    --username "$REGISTRY_READ_USER" \
    --password-stdin
~~~

Đây là mẫu cú pháp; không có token thật trong bài. Không bật `set -x`, không in biến secret vào logs, không mount Docker client credential vào app container. `docker logout` xóa credential cục bộ tùy store/helper nhưng **không revoke** server-side token đã bị lộ.

### 20.2. Đối chiếu manifest digest sau publish

Nếu digest do CI publish được ghi vào release manifest, staging/prod phải pull **đúng digest đó**. Không dùng quy trình “cứ chạy `docker compose pull` với `:staging` rồi xem có cập nhật gì” làm bằng chứng cùng artifact.

Khi pipeline cần tái hiện một lỗi từ tháng trước, registry phải còn giữ digest đã release; retention/prune của registry cũng là một phần chính sách rollback.

## 21. Script kiểm tra image và smoke trong lab

Tạo **tùy chọn** `ops/verify-release.sh` (thư mục `ops/` nằm ngoài cây tối thiểu; chỉ tạo nếu muốn chạy). Script này không build lại, không pull một tag local chưa publish và không tự xóa named volume. Mục tiêu là **chụp bằng chứng image ID + container ID**, đồng thời bảo toàn mã thoát gốc nếu config/up/test lỗi.

~~~bash
#!/usr/bin/env bash
set -Eeuo pipefail

env_file="${1:-.env.rel-002}"

case "$env_file" in
  .env.rel-001|.env.rel-002|.env.mutable-001|.env.mutable-002)
    ;;
  *)
    echo "Only approved lab env files are accepted" >&2
    exit 2
    ;;
esac

mkdir -p artifacts

compose=(
  docker compose
  -p imagepin-lab
  --env-file "$env_file"
  -f compose.yaml
)

on_exit() {
  local original_rc="$1"
  trap - EXIT

  if [ "$original_rc" -ne 0 ]; then
    "${compose[@]}" ps -a \
      > artifacts/failed-ps.txt 2>&1 || true

    "${compose[@]}" logs --no-color --timestamps --tail=100 \
      > artifacts/failed-services.log 2>&1 || true
  fi

  # Không down: người học cần inspect IDs sau kịch bản.
  exit "$original_rc"
}

trap 'on_exit "$?"' EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

"${compose[@]}" config -q \
  > artifacts/config-check.log 2>&1

"${compose[@]}" up -d --no-build \
  > artifacts/up.log 2>&1

cid="$("${compose[@]}" ps -q api)"
test -n "$cid"

docker inspect --format \
  'container={{.Id}} image_id={{.Image}} image_ref={{.Config.Image}} created={{.Created}}' \
  "$cid" > artifacts/api-runtime.txt

"${compose[@]}" --profile tests run --rm -T smoke \
  > artifacts/smoke.log 2>&1

cat artifacts/smoke.log
echo "VERIFICATION_PASS env=$env_file"
~~~

Chạy:

~~~bash
mkdir -p ops artifacts
# Lưu mã script trên vào ops/verify-release.sh.
bash ops/verify-release.sh .env.rel-002
~~~

### Phân tích script

- `set -Eeuo pipefail` đảm bảo lệnh bắt buộc fail không bị bỏ qua vô tình.
- `trap EXIT` ghi chẩn đoán nếu fail rồi giữ `original_rc`, không lấy mã thành công của `logs` hay `up` làm trạng thái test.
- `docker inspect --format` chỉ lấy field cần thiết, không dump toàn bộ environment/labels/mount credentials.
- `run --rm -T smoke` dùng một container one-shot; stdout/stderr được ghi vào `smoke.log` trước khi container bị xóa.
- Không có `down -v` vì đó là thao tác phá dữ liệu volume và làm mất container cần inspect.
- File artifact cố định có thể bị ghi đè giữa các lần chạy; trong CI thật phải dùng workspace/run ID tách biệt.
- Script chỉ đo lab local image; **không phải image provenance validator** hay security scanner.

Khi chạy production, phải thêm preflight context/registry, image digest allowlist, backup/migration, secret, RBAC, rollout, business smoke read-only và approval. Không copy script lab nguyên trạng vào môi trường có dữ liệu người dùng.

## 22. Bảo trì định kỳ: pin digest nhưng vẫn cập nhật lỗ hổng

Một môi trường có thể tái hiện tốt nhưng bảo trì kém nếu pin một image cũ mãi mãi. Cần phân biệt hai mục tiêu:

- **Reproducibility:** Biết rõ artifact nào đang chạy để điều tra/rollback.
- **Patch management:** Quyết định khi nào thay artifact để nhận bản sửa bảo mật và bug fix.

Hai mục tiêu không đối lập. Hãy **tạo digest mới có chủ đích** qua pipeline thay vì để một tag nổi tự thay ở production không có review.

### 22.1. Vòng đời image được quản lý

| Giai đoạn | Hoạt động | Bằng chứng |
|---|---|---|
| Discover | Theo dõi upstream base image/dependency và CVE/advisory có liên quan. | Báo cáo, severity, affected versions. |
| Triage | Đánh giá exploitability, exposure và tác động workload thật. | Quyết định ưu tiên, owner, deadline theo policy. |
| Build | Cập nhật base/dependency, build artifact mới. | Source commit, build input, image digest. |
| Verify | Unit/integration/security/compatibility tests. | CI results, SBOM/scan/provenance. |
| Stage | Pull đúng digest, thử network/secret/volume/migration. | Staging config, health, smoke. |
| Promote | Approval và production rollout có giới hạn. | Release manifest, logs, runtime image IDs. |
| Observe | Theo dõi errors, latency, restart/OOM, chức năng nghiệp vụ. | Dashboards, alert và rollback decision. |
| Retire | Thu hồi images không còn dùng khi hết rollback window. | Registry retention/audit, không prune bừa. |

### 22.2. Không đồng nhất CVE với quyết định nâng cấp máy móc

Một advisory có thể ảnh hưởng một thư viện mà image có cài nhưng ứng dụng không dùng; hoặc một lỗi nghiêm trọng có đường exploit rất gần với workload. Quyết định theo policy cần xét mức độ ảnh hưởng, điều kiện khai thác, khả năng giảm thiểu, thời hạn và mức độ chắc chắn của scanner.

Ngược lại, một scan “không thấy CVE” **không chứng minh image hoàn toàn an toàn**. Provenance, signature, dependency integrity, cấu hình chạy không đặc quyền và network policy vẫn cần thiết.

### 22.3. Update cadence cho môi trường ổn định

Ví dụ nguyên tắc (không phải SLA áp dụng cho mọi tổ chức):

- Security-critical: có luồng khẩn theo đánh giá rủi ro.
- Bảo trì định kỳ: xem image digest/base dependency mới theo cadence của nhóm.
- Runtime/database major upgrade: cần compatibility, migration, backup và rollback riêng.
- Thử nghiệm dev: có thể cho phép tag dễ thay đổi hơn nhưng phải biết đang chạy image ID nào.
- Prod: không tự pull `latest` vào giờ cao điểm rồi hy vọng mọi service vẫn tương thích.

Mỗi thay đổi digest phải có release evidence và đường rollback phù hợp.

## 23. Vì sao digest pin vẫn chưa cho “môi trường y hệt”?

Các lớp sau có thể khác nhau dù image digest không đổi:

| Lớp | Ví dụ drift | Cách ghi nhận/kiểm soát |
|---|---|---|
| Docker Engine/Compose CLI | Version khác, merge/pull behavior khác. | Ghi Engine/Compose version, test model trên runtime mục tiêu. |
| CPU/platform | AMD64 vs ARM64; index chọn manifest con khác. | Ghi `platform` và manifest digest tương ứng. |
| Host kernel/OS security | Kernel, cgroup, seccomp/AppArmor/SELinux. | Document host baseline và policy runtime. |
| Compose interpolation | `APP_CHANNEL` khác do shell env ghi đè `--env-file`. | Kiểm tra effective model và nguồn biến. |
| Secrets/configs | Password, certificate hoặc feature flag được rotate. | Version/identity metadata, không lưu secret plaintext. |
| Bind mounts | Source file đã đổi trên daemon host. | Kiểm soát source/config revision; hạn chế production bind mounts. |
| Named volumes | DB data, Redis cache, migration state đã thay. | Backup/recovery point, schema version, migration tests. |
| Networks và external services | DNS, latency, API third-party behavior. | Integration tests, service contracts, metrics. |
| Resources | CPU/RAM, disk quota, OOM, filesystem permissions. | Resource policy, metrics và platform checks. |
| Thời gian/đầu vào | Đồng hồ, random seed, test data. | Synthetic datasets, deterministic test assumptions. |

**Kết luận:** Digest pin là điều kiện mạnh cho **artifact reproducibility**, còn **environment reproducibility** cần kiểm soát model, runtime, data và các phụ thuộc ngoài.

### 23.1. Cấu hình không tự được pin bởi image

Ví dụ hai deployment cùng digest X nhưng:

~~~dotenv
APP_CHANNEL=staging
~~~

và:

~~~dotenv
APP_CHANNEL=production
~~~

là hai runtime environments khác nhau. Điều đó thường có chủ đích. Vấn đề không phải phải làm mọi biến giống nhau, mà là **biết rõ và review những khác biệt được cho phép**.

### 23.2. Volumes có thể giữ schema cũ hoặc data mới

Cập nhật image database từ digest X sang Y không có nghĩa dữ liệu trong named volume tự tương thích. Với database upgrade, cần đánh giá format/schema, migration, backup và khả năng downgrade. Một rollback image không làm transaction đã ghi biến mất.

### 23.3. Không lạm dụng bind mounts trong production

Nếu image đã pin digest nhưng source code thực thi được bind mount từ host lên `/app`, code mà container chạy có thể **khác** code nằm trong image đó. Trong môi trường phát hành, tránh bind mount source code phát triển và giới hạn external config file theo revision/approval.

## 24. Troubleshooting khi môi trường không tái hiện được

| Triệu chứng | Giả thuyết cần kiểm tra | Chứng cứ/lệnh ưu tiên |
|---|---|---|
| Hai host cùng tag nhưng hành vi khác | Tag đã được cập nhật giữa hai lần pull; cache khác. | `docker image inspect`, container `.Image`, registry manifest digest. |
| `docker compose pull` thành công nhưng app cũ | Container chưa được recreate. | `docker inspect .Image`, `compose up`/`ps -a`. |
| `docker compose restart` vẫn ra version cũ | Restart không đổi image/container config. | Container ID, `.Image`, `.Created`, `.StartedAt`. |
| Build hai lần cùng commit ra digest khác | Base tag/dependency/toolchain/platform/build metadata drift. | Build logs, base digest, lockfile, provenance. |
| `APP_IMAGE=rel-002` nhưng app trả rel-001 | Sai env precedence/context/project, image tag trỏ cũ, chưa recreate. | `config`, `image inspect`, `ps -q`, `inspect .Image`. |
| Cùng image tag, API ID đột ngột đổi | Tag chuyển image ID, config thay hoặc force flag. | Image IDs trước/sau, effective model, Compose events. |
| `manifest unknown` khi pull digest | Reference sai, manifest không còn trong registry hoặc provider policy. | Release manifest, registry audit/retention, exact repo+digest. |
| `no matching manifest` cho platform | Image index thiếu architecture yêu cầu. | Manifest/index inspect, `platform`/host arch. |
| `unauthorized`/`denied` | Docker CLI credential hoặc registry scope thiếu. | Registry host, repository grant, `DOCKER_CONFIG`, login identity. |
| CI pull được nhưng production fail | Khác principal, token scope, platform, registry network hoặc digest. | CI/prod identity và exact image ref; đừng tăng quyền bừa. |
| `config -q` pass nhưng image không tồn tại | `config` chưa pull và chưa xác minh manifest. | `pull` với đúng reference, registry access. |
| Digest pin nhưng app behavior khác | Runtime env, secrets, volume data, external API, CPU/kernel khác. | Config diff, platform/host metadata, data/schema, smoke. |
| Nginx 502 sau API recreate | API không ready, DNS cache/upstream IP cũ. | Gateway/API logs, DNS resolver và healthcheck. |
| `image inspect` RepoDigests rỗng | Local build chưa có registry manifest digest. | Registry publish flow; đừng coi local ID là manifest. |
| Prod tự nâng DB khi chỉ deploy API | `pull` toàn stack với tag nổi làm image DB đổi. | Release scope, pinned digests cho mọi service. |
| Rollback tag không ra binary cũ | Tag cũ đã bị ghi đè hoặc artifact bị xóa. | Digest cũ trong manifest, registry retention, backup. |
| Smoke pass nhưng security scanner fail | Code hoạt động nhưng artifact chưa đạt security gate. | Policy, advisory/provenance và image dependencies. |
| Volume data mất sau update | Sai project/context, mount sai, hoặc `down -v`. | `docker volume inspect`, `container .Mounts`, audit, backup. |

### Trình tự kiểm tra ngắn

1. Ghi **thời điểm**, source commit, Docker context và Compose project.
2. Đọc effective `docker compose config` bằng **đúng** `--env-file` và `-f` của invocation.
3. Xem `image` reference của từng service và registry digest kỳ vọng.
4. Xem image ID mà container thực tế dùng bằng `docker inspect .Image`.
5. So với image ID của tag local hiện tại; nếu khác, có thể image đã được pull/build nhưng container chưa được thay.
6. Kiểm tra platform, image manifest/index và registry/credential scope khi có lỗi pull.
7. Đọc `ps -a`, healthcheck, service logs và smoke để biết release có phục vụ đúng không.
8. Đối chiếu runtime environment/volume/state; đừng xóa data chỉ vì binary version sai.
9. Nếu không đạt, thu bằng chứng trước khi rollout lại hoặc rollback có kiểm soát.

## 25. Các anti-pattern về quản lý version image

### A — Chỉ ghi `:latest` trong Compose

Dễ phát triển nhanh nhưng khó xác định artifact khi incident. **Sửa:** Dùng tag phiên bản rõ cho dev, digest/release manifest cho môi trường cần ổn định.

### B — Cứ `docker compose pull` toàn bộ rồi `up` vào production

Có thể nâng cả gateway, database hoặc sidecar ngoài ý muốn do moving tags. **Sửa:** Chốt image digests cho toàn bộ release, kiểm soát đúng tập service cần thay và có compatibility/backup.

### C — Tin `restart` áp dụng image mới

`restart` không thay container image ID. **Sửa:** Build/pull → review effective model → `up` khi cần → inspect IDs → health/smoke.

### D — Dùng cùng tag commit SHA nhưng cho phép ghi đè

Tên tag trông immutable nhưng registry vẫn có thể nhận push lại. **Sửa:** Bật immutable tag policy, ghi digest từ registry và deploy theo digest.

### E — Build source riêng trên staging/prod

Có thể chọn base/dependency khác thời điểm CI test. **Sửa:** Build một artifact có provenance, promote cùng digest và chỉ thay runtime config được review.

### F — Pin digest mãi không vá CVE

Reproducibility tốt nhưng security maintenance bỏ quên. **Sửa:** Theo dõi advisory, build digest mới có chủ đích, test và phát hành.

### G — Chỉ pin API, bỏ qua DB và gateway

Các image phụ thuộc có thể drift, làm API chạy lỗi dù không đổi source. **Sửa:** Ghi manifest của toàn stack và compatibility matrix.

### H — Pin digest nhưng mount source host lên `/app`

Binary thực thi có thể bị source bind mount che đi. **Sửa:** Không mount code dev vào production và kiểm soát external config revisions.

### I — Có digest nhưng không ghi platform

Một index digest có thể chọn manifest khác giữa AMD64/ARM64. **Sửa:** Ghi platform tương ứng và test trên runtime mục tiêu.

### J — Dùng `docker image prune -a` ngay sau rollout

Có thể mất artifact rollback local hoặc ảnh hưởng image khác trên daemon chung. **Sửa:** Retention/cleanup theo ownership và rollback window, không prune tùy tiện.

### K — In `docker inspect` hoặc config đầy đủ lên public artifact

Có thể chứa environment/host mounts/token. **Sửa:** Chỉ log allowlist fields (IDs, status, release metadata), giữ credentials riêng.

## 26. Bài tập thực hành

### Bài A — Tách tag, image ID và container ID

Từ `rel-001`, chụp image ID bằng `docker image inspect` và container ID/image ID bằng `docker inspect`. Giải thích mỗi ID đại diện cho đối tượng nào.

**Tiêu chí đạt:** Không gọi local image ID là registry manifest digest khi chưa có push/pull evidence.

### Bài B — Build không tự thay process

Khi stack đang chạy `rel-001`, build image `rel-002` nhưng chưa gọi `up`. Kiểm tra `/version`.

**Tiêu chí đạt:** Image mới tồn tại local nhưng container API cũ vẫn phục vụ release cũ.

### Bài C — Hai tag release riêng

Chuyển từ `.env.rel-001` sang `.env.rel-002` bằng `up -d --no-build`. So container IDs, image IDs và smoke.

**Tiêu chí đạt:** API recreate và dùng image mới; named volume marker còn nguyên.

### Bài D — Gán lại cùng tag `lab-current`

Làm tuần tự `tag rel-001 -> lab-current`, run, `tag rel-002 -> lab-current`, rồi inspect container trước `up` và sau `up`.

**Tiêu chí đạt:** Chứng minh tên tag không đổi nhưng image ID đích đổi; container cũ không tự cập nhật khi chỉ retag.

### Bài E — Giải thích tag version vẫn có thể mutable

So `nginx:latest`, `nginx:1.28-alpine`, tag commit SHA không được bảo vệ và digest đã xác minh. Xếp thứ tự mức độ kiểm soát artifact và nêu giới hạn.

### Bài F — Local image chưa có `RepoDigests`

Build image lab, xem `RepoDigests`. Vì sao không thể dùng `.Id` để suy một registry manifest digest chắc chắn?

### Bài G — Hai kiến trúc CPU

Một release được pin index digest nhưng host A là AMD64 và host B là ARM64. Điều gì có thể khác? Ghi metadata nào và test gì để tuyên bố hỗ trợ cả hai?

### Bài H — `pull_policy: always` so với `never`

Mô tả behavior khi registry tag `stable` được cập nhật, image local cũ đã tồn tại và daemon offline. Cách nào tăng tính cập nhật, cách nào tăng khả năng sử dụng cache? Vì sao cả hai đều không thay pin digest/maintenance policy?

### Bài I — Chẩn đoán pull đã xong mà app vẫn cũ

Một CI log ghi pull image Y thành công, nhưng `/version` và container `.Image` vẫn là X. Đề xuất chuỗi lệnh kiểm tra và bước reconcile đúng.

### Bài J — Promote một artifact

Thiết kế pipeline build/test/push một lần, ghi registry digest, staging test, production pull cùng digest. Nêu quyền registry riêng cho publisher và deployer.

### Bài K — CVE trong image đã pin

Một digest production cũ chứa dependency có lỗ hổng nghiêm trọng. Thiết kế luồng cập nhật digest mới, security gates, compatibility test và rollback window.

### Bài L — Pin API nhưng dependency drift

Gateway và Redis vẫn dùng moving tags. Một lần pull/up nâng cả hai service. Hãy thiết kế release manifest mới và cách giảm blast radius.

### Bài M — Digest cùng nhưng behavior khác

Hai container API dùng cùng digest, nhưng `APP_CHANNEL`, volume marker và external API endpoints khác. Tại sao không thể gọi đây là hai runtime hoàn toàn giống nhau?

### Bài N — Rollback không làm schema tự quay về

Một image v2 đã chạy migration dữ liệu; rollback image v1 thất bại. Nêu compatibility/backup/PITR/expand-contract cần chuẩn bị trước release.

### Bài O — Bảo vệ secret và image provenance

Một pipeline đưa registry token qua build arg và chỉ lưu `tag:stable`. Nêu rủi ro và đề xuất registry identity, secret mounts, digest và artifact provenance.

### Bài P — Script CI giữ exit code

Trong `ops/verify-release.sh`, giả sử `smoke` fail nhưng lệnh `logs` chụp được đầy đủ. Vì sao mã thoát job vẫn phải là failure của smoke, không phải 0 của logs?

### Bài Q — Shared daemon và project name

Hai jobs có project names khác nhau nhưng cùng xây `imagepin-api:lab-current` trên một Docker daemon. Có thể xảy ra điều gì? Đề xuất per-job tag/runner cô lập và metadata đầy đủ.

### Bài R — Quyết định dọn image sau rollback window

Sau vài đợt release, image store/registry chứa nhiều digest cũ. Thiết kế retention phù hợp RTO và sự cố security, không dùng prune rộng trên daemon chung.

## 27. Câu hỏi ôn tập

1. Vì sao file Compose không đổi mà binary container có thể đổi?
2. Tag `latest` khác tag `1.28-alpine` ở mức độ lựa chọn release như thế nào?
3. Vì sao cả hai tag này vẫn có thể mutable?
4. Image ID khác registry manifest digest ở cấp đối tượng nào?
5. Container `.Config.Image` có thể giống nhau dù `.Image` khác không?
6. Image index digest có thể dẫn tới các binary platform khác nhau như thế nào?
7. Vì sao phải ghi `linux/amd64`/`linux/arm64` khi quản lý multi-platform release?
8. `docker compose config -q` có chứng minh image digest tồn tại trên registry không?
9. Vì sao `docker compose pull` không tự cập nhật process container hiện hữu?
10. `docker compose restart` có thay image ID của container không?
11. Khi nào `up` có thể recreate container dù YAML `image` giữ nguyên tag?
12. Khi nào `up --no-recreate` không phù hợp với release image mới?
13. `pull_policy: always` có làm tag thành immutable không?
14. `pull_policy: never` có tự vá CVE cho image đã cache không?
15. Khi `image` và `build` cùng tồn tại, cần kiểm soát điều gì trước production deploy?
16. Vì sao image build cùng source commit ở hai thời điểm có thể cho artifact khác nhau?
17. Vì sao `APP_RELEASE` trong lab khác `APP_CHANNEL`?
18. Vì sao named volume không tự bị xóa khi API image được recreate?
19. Tại sao gateway ID giữ nguyên không đồng nghĩa không có downtime?
20. Vì sao tag có commit SHA vẫn có thể bị ghi đè nếu registry không enforce immutable tags?
21. Phát hành theo digest giúp rollback chính xác hơn theo tag ở điểm nào?
22. Trong CI, ai cần quyền registry push và ai chỉ cần pull?
23. `docker login --password-stdin` tránh rủi ro nào?
24. Vì sao không nên mount Docker socket vào API chỉ để pull private image?
25. Vì sao digest pin chưa thay image provenance/signature?
26. Vì sao một image scan “không có CVE” chưa chứng minh hệ thống an toàn?
27. Làm sao quản lý security patches khi image được pin digest?
28. Vì sao phải ghi phiên bản cả Redis, gateway và test tools trong stack?
29. Nếu pin image nhưng bind mount source code dev, reproducibility còn bị ảnh hưởng thế nào?
30. Docker context và project name có vai trò gì trong việc xác minh đúng container?
31. Những field nào đủ để phân biệt image mới đã pull với image container đang chạy?
32. Rollback image có tự rollback database data/schema không?
33. Khi nào image store/prune có thể cản trở rollback?
34. Một release manifest tối thiểu nên ghi những thuộc tính nào?
35. Điều kiện nào để tuyên bố hai môi trường dùng cùng artifact nhưng có runtime config được chấp nhận khác nhau?

## 28. Checklist nâng cấp image có kiểm soát trong Docker Compose

| Điểm cần xác nhận | Bằng chứng/đầu ra |
|---|---|
| Đúng host/daemon/context? | `docker context show`, server identity được duyệt. |
| Đúng project name và bộ Compose files? | `-p`, `-f` và thứ tự/working directory. |
| Nguồn nội suy được kiểm soát? | `--env-file` và shell precedence; không in secrets. |
| Image nào thuộc release lần này? | Danh sách services/image refs có phạm vi rõ. |
| Tag là mutable hay immutable theo registry policy? | Chính sách registry, audit và release history. |
| Digest có lấy từ registry artifact thật? | CI push output/manifest inspect, không suy từ tên tag. |
| Digest là index hay platform manifest? | Platform/architecture metadata. |
| Image provenance/scan/SBOM đạt policy? | Kết quả supply-chain/security gate và approval. |
| Cả dependency images đã được kiểm soát? | Redis/DB/gateway/tool images, không chỉ API. |
| Config effect hợp lệ? | `docker compose config -q` đúng invocation. |
| Không rebuild trên production ngoài ý muốn? | Không `build` trong model deploy, `--no-build` và approved artifact. |
| Registry credentials ít quyền? | Publisher write riêng; deployer pull riêng. |
| Runtime secrets tách khỏi build/registry auth? | Grants/identity theo service, không hard-code. |
| Volume dữ liệu và schema có kế hoạch? | Backup, migration/compatibility, restore test. |
| Trước deploy có baseline IDs/digests? | Container ID, image ID, release manifest. |
| Pull/build đã hoàn tất trước reconcile? | Pull đúng digest hoặc image local lab đã build. |
| Lệnh `up` có phạm vi ảnh hưởng rõ? | Flags, dependency graph, release plan. |
| Readiness/smoke sau deploy đạt? | Health + assertion version/channel/data. |
| Runtime container dùng image dự kiến? | `docker inspect .Image`/manifest mapping đã đối chiếu. |
| Có theo dõi errors/latency/restart sau rollout? | Logs/metrics và thời hạn quan sát. |
| Đã giữ digest cũ đủ cho rollback? | Registry retention, credential pull, config revision. |
| Có kiểm soát CVE và lịch cập nhật digest? | Security maintenance cadence, owner và gates. |
| Nếu fail có lưu bằng chứng trước rollback? | Logs, ps, filtered inspect, test results. |
| Không chạy prune/`down -v` tùy tiện? | Ownership và data retention policy. |
| Release được ghi nhận có thể tái hiện? | Commit, registry digest, platform, config revision, CI run ID. |

**Ghi nhớ:** **Tên tag là một tham chiếu, không phải bằng chứng image bất biến.** Muốn tái hiện môi trường Docker Compose, phải quản lý toàn bộ image references, kiểm tra **registry digest/platform** khi phát hành, và đo **image ID container thực sự đang dùng** sau `pull/build → up`. `docker compose restart` không cập nhật image; `docker compose up` có thể recreate service cần thiết, nhưng không đảm bảo zero-downtime hay rollback data. Dùng một artifact đã build/test/push, promote cùng digest qua staging/prod, giữ runtime config/volume/secret có kiểm soát và chủ động cập nhật digest mới khi có security fixes. **Reproducibility và bảo trì bảo mật phải đi cùng nhau.**




