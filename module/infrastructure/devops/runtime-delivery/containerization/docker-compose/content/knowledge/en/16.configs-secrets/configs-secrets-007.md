# Ngăn lưu tệp bí mật trong Git, image hoặc artifact chia sẻ

> **Module:** `DEVOPS_DOCKER_COMPOSE`  
> **Chương:** Configs và secrets  
> **Bài học:** Ngăn lưu tệp bí mật trong Git, image hoặc artifact chia sẻ

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Xác định các loại dữ liệu cần bảo vệ: mật khẩu, API token, private key, credential của registry, file chứa chứng chỉ và dữ liệu xác thực khác.
2. Giải thích vì sao `.gitignore`, `.dockerignore`, Docker Compose `secrets` và trình quản lý bí mật giải quyết **những bề mặt rủi ro khác nhau**, không thay thế cho nhau.
3. Phân biệt **`configs` dành cho cấu hình không nhạy cảm** và **`secrets` dành cho giá trị nhạy cảm** được cấp vào container theo nhu cầu.
4. Ngăn secret lọt vào Git, Git history, Docker build context, image layer, build cache, log, crash dump và gói artifact được chia sẻ.
5. Dùng **BuildKit secret mount** khi bước build cần credential; không nhúng credential vào Dockerfile `ARG`, `ENV` hoặc `COPY`.
6. Xây dựng stack Node.js + PostgreSQL trong Docker Compose, cấp hai secret độc lập cho hai service, cấu hình API bằng `configs`, dùng network/volume/healthcheck và kiểm tra quyền truy cập thực tế.
7. Viết checklist phát hành và CI để phát hiện sai sót **trước khi push image hoặc upload artifact**, đồng thời biết các bước ứng phó nếu một secret đã bị lộ.

## 1. Vấn đề: “Đã dùng Compose secrets, vậy sao token vẫn xuất hiện trên Git?”

Một đội phát triển có thể khai báo:

~~~yaml
services:
  api:
    image: example/api:dev
    secrets:
      - api_token

secrets:
  api_token:
    file: ./secrets/api_token.txt
~~~

Điều này cho biết Compose sẽ cấp file bí mật cho service `api` khi chạy, nhưng **không có nghĩa** file `./secrets/api_token.txt` đã được bảo vệ khỏi mọi hình thức rò rỉ.

Ví dụ, token vẫn có thể lộ nếu:

- Tệp nguồn đã được commit vào Git từ trước.
- Một script đóng gói toàn bộ repository, bao gồm thư mục `secrets/`, thành ZIP rồi upload lên CI artifact storage.
- Build context bao gồm file bí mật và Dockerfile có lệnh `COPY . .`.
- Người lập trình dùng `ARG TOKEN` hoặc `ENV TOKEN` để đưa token vào image.
- CI bật shell tracing hoặc in `docker compose config` / `printenv` chứa dữ liệu nhạy cảm.
- Một ứng dụng đọc token rồi vô tình ghi vào log, exception hoặc HTTP response.

**Compose secrets là cơ chế cấp dữ liệu bí mật cho container cần sử dụng nó, không phải công cụ tự động xóa bí mật khỏi Git, image hoặc artifact đã tồn tại.**

Bài học này theo một nguyên tắc quan trọng:

> **Dữ liệu bí mật phải được quản lý từ nguồn đến nơi sử dụng.** Không để nó đi qua những kênh dành cho mã nguồn, image hoặc gói chia sẻ rộng nếu không thật sự cần.

## 2. Nhận diện thông tin nào không nên commit hoặc đóng gói

Không chỉ chuỗi có tên `PASSWORD` mới là secret.

| Loại dữ liệu | Ví dụ | Hậu quả có thể xảy ra nếu lộ |
| --- | --- | --- |
| Mật khẩu database | Mật khẩu của PostgreSQL/MySQL | Truy cập hoặc sửa dữ liệu |
| API token | Token gọi dịch vụ thứ ba | Giả mạo yêu cầu, phát sinh chi phí, truy cập tài nguyên |
| Private key | SSH private key, khóa ký JWT | Đăng nhập hoặc giả mạo chữ ký |
| Credential registry | Docker registry username/password hoặc access token | Pull/push image trái phép |
| Cloud credentials | Service account key, access key | Truy cập dịch vụ đám mây |
| File cấu hình có nhúng credential | `.npmrc` chứa auth token, `.pypirc`, URL có password | Lộ credential dù tên file không có từ “secret” |
| TLS private key | `server.key` | Rủi ro mạo danh dịch vụ |
| Session cookie, refresh token | Cookie/token người dùng | Chiếm phiên nếu còn hiệu lực |
| Debug dump | Core dump, HTTP trace, log request headers | Lộ bí mật đã đi qua tiến trình |
| Dữ liệu cá nhân hoặc sản xuất | Snapshot DB, export CSV | Vi phạm quyền riêng tư, hợp đồng hoặc pháp luật |

Ngược lại, những thông tin như cổng dịch vụ, tên network, feature flag hoặc hostname nội bộ **không mặc định là secret**, mặc dù vẫn có thể là cấu hình cần kiểm soát. Phân loại theo nội dung và tác động khi lộ, không chỉ theo phần mở rộng hoặc tên file.

### Các nơi bí mật dễ bị lưu ngoài ý muốn

~~~mermaid
flowchart TD
    S["Nguồn secret / secret manager"] --> C["Cấp bí mật đúng thời điểm"]
    C --> R["Container được cấp quyền"]
    G["Git + history"] -.->|"Không đưa secret vào"| S
    B["Build context / image layers"] -.->|"Không nhúng secret"| S
    A["CI artifact / ZIP / TAR"] -.->|"Không đóng gói secret"| S
    L["Logs / test reports / tracing"] -.->|"Không in secret"| S
    R --> P["Ứng dụng sử dụng bí mật"]
~~~

Mục tiêu không phải “đặt secret vào một chỗ có tên khó đoán”, mà là giảm số lượng bản sao và điểm truy cập đến mức cần thiết.

## 3. Phân biệt `configs`, `secrets`, `environment` và `env_file`

Docker Compose cung cấp nhiều cơ chế cấu hình, nhưng chúng có mục đích khác nhau.

| Cơ chế | Mục đích chính | Có nên chứa secret? | Cách ứng dụng tiếp nhận |
| --- | --- | --- | --- |
| `configs` | Cấp nội dung file cấu hình cho service | **Không** dùng cho credential nhạy cảm | Đọc file tại target được mount |
| `secrets` | Cấp file bí mật cho **service được cấp quyền** | **Có**, với quản lý nguồn an toàn | Đọc file tại `/run/secrets/<name>` hoặc target được khai báo |
| `environment` | Cấp biến môi trường runtime | Tránh dùng cho giá trị bí mật khi có lựa chọn tốt hơn | Tiến trình đọc biến env |
| `env_file` trong service | Nạp tập biến môi trường runtime | Tránh chứa mật khẩu/token trong file dễ chia sẻ | Tiến trình đọc biến env |
| `.env` / CLI `--env-file` | Nguồn biến **nội suy Compose YAML** | Không xem là secret manager | Compose thay biến vào cấu hình |
| Dockerfile `ENV` | Giá trị mặc định trong metadata image | **Không** chứa secret | Image cung cấp biến khi chạy |
| Dockerfile `ARG` | Tham số build-time | **Không** dùng cho secret | Builder sử dụng trong quá trình build |

### 3.1. Configs phù hợp cho gì?

Ví dụ:

~~~yaml
services:
  api:
    image: example/api:tested
    configs:
      - source: app_settings
        target: /etc/app/settings.json

configs:
  app_settings:
    file: ./config/settings.json
~~~

Với `config/settings.json`:

~~~json
{
  "displayName": "Catalog API",
  "featureEnabled": true
}
~~~

Đây là dữ liệu cấu hình **không nhạy cảm**. `configs` giúp cung cấp file theo giao diện nhất quán; nó không tự biến nội dung đó thành bí mật, không phải kho mã hóa secret.

Trong môi trường Docker Compose chạy local, configs có thể được triển khai bằng file mount từ host. Quyền sở hữu/chmod của file mount phải xét theo platform/Compose phiên bản thực tế; các tùy chọn `uid`/`gid`/`mode` trong long syntax không nên được xem là cơ chế bảo mật tuyệt đối khi nguồn là file bind mount.

### 3.2. Secrets phù hợp cho gì?

~~~yaml
services:
  api:
    image: example/api:tested
    secrets:
      - api_token

secrets:
  api_token:
    file: ./secrets/api_token.txt
~~~

Service `api` được cấp secret tên `api_token`, thường đọc ở đường dẫn:

~~~text
/run/secrets/api_token
~~~

Một service khác trong cùng Compose file **không tự nhận secret này** nếu không khai báo quyền truy cập. Bí mật không tự được đưa vào biến môi trường hoặc in ra command line.

Tuy nhiên, khi dùng Docker Compose cục bộ với nguồn `file`, **file nguồn trên host vẫn tồn tại** và cần được bảo vệ bằng quyền filesystem, chính sách truy cập, quy trình cấp phát và cleanup. Không suy ra rằng mọi secret cục bộ đều đã được mã hóa tại chỗ hoặc được quản lý như Docker Swarm secrets.

### 3.3. Hai lớp không thay thế nhau

- Config có thể được commit nếu nội dung đã được phân loại là **không nhạy cảm**.
- Secret nên được cấp riêng cho từng môi trường và từng service, không nằm trong mã nguồn hoặc image.
- Cấu hình runtime bằng `environment` vẫn hữu ích cho `DB_HOST=db` hay `LOG_LEVEL=info`; không nên vì vậy mà đưa toàn bộ credential vào `environment`.
- File chứa bí mật dùng lúc **build image** cần cơ chế riêng của BuildKit, không tự động được bảo vệ bởi `services.<name>.secrets` ở runtime.

## 4. Ngăn Git lưu secret ngay từ đầu

### 4.1. Tách cây thư mục mã nguồn và file bí mật

Ví dụ dự án:

~~~text
secret-safety-lab/
├── compose.yaml
├── .gitignore
├── .dockerignore
├── .env.example
├── .env
├── api/
│   ├── Dockerfile
│   └── server.js
├── config/
│   └── settings.json
├── secrets/
│   ├── api_token.txt
│   └── db_password.txt
└── out/
    └── (artifact sinh từ CI, không commit)
~~~

Trong repo được quản lý Git, có thể **commit** `compose.yaml`, `.env.example`, `api/Dockerfile`, `api/server.js`, `config/settings.json` sau khi đã review; **không commit** `.env`, `secrets/` và artifact có thể chứa thông tin nhạy cảm.

### 4.2. Viết `.gitignore` ngay khi tạo repo

~~~gitignore
# Giá trị môi trường local
.env
.env.*
!.env.example

# Bí mật và khóa
secrets/
*.pem
*.key
*.p12

# Output có thể chứa bản sao thông tin runtime
out/
artifacts/
coverage/
*.log
~~~

Các mẫu trên là **lưới phòng ngừa ban đầu**, không thể thay cho kiểm tra nội dung. Một tệp `settings.json` hoặc `test-results.xml` cũng có thể chứa token nếu ứng dụng/test đã ghi vào đó.

Việc cho phép `.env.example` là chủ ý: file này chỉ nên có **tên biến, chú thích và giá trị giả**. Không copy mật khẩu thật sang `.env.example` rồi coi là an toàn chỉ vì tên có hậu tố `example`.

### 4.3. Kiểm tra Git bỏ qua file đúng như mong đợi

Trong một **Git repository**, có thể dùng:

~~~bash
git check-ignore -v -- secrets/api_token.txt
git check-ignore -v -- secrets/db_password.txt
git status --short --ignored
git ls-files -- secrets/
~~~

- `git check-ignore -v` chỉ ra quy tắc nào đang ignore đường dẫn.
- `git status --short --ignored` giúp thấy file nào bị ignore; không cần đọc nội dung secret.
- `git ls-files -- secrets/` liệt kê các file trong thư mục đó **đã được Git track**.

Mục tiêu đối với thư mục `secrets/` là `git ls-files -- secrets/` **không trả tên file nào**. Những lệnh trên chỉ có ý nghĩa khi đang ở repo Git; bài lab nếu chưa `git init` thì chưa có Git index để kiểm tra.

### 4.4. `.gitignore` không bảo vệ file đã được track

Nếu một secret đã bị commit/tracked từ trước, thêm quy tắc `secrets/` vào `.gitignore` **không tự loại file khỏi index hoặc Git history**.

Để ngừng track **bản sao ở những commit tiếp theo** nhưng giữ file local:

~~~bash
git rm --cached -- secrets/api_token.txt
git commit -m "Stop tracking local API token"
~~~

Đây là ví dụ thao tác trên repo do bạn quản lý, cần kiểm tra đúng đường dẫn trước khi chạy. **Nó không xóa secret khỏi lịch sử commit cũ**, bản clone cũ, pull request cache, remote backup hoặc artifact đã phát hành.

Nếu credential đã lộ qua Git, hãy ưu tiên **thu hồi/rotate credential ngay**. Việc viết lại Git history (ví dụ bằng công cụ chuyên dụng như `git filter-repo`) là công việc có tác động lên collaborators, branches và CI, cần phối hợp với chủ sở hữu repository; dù làm xong cũng không thể bảo đảm mọi bản sao đã biến mất.

### 4.5. Pre-commit và secret scanning

Có thể cấu hình hook/pre-commit và pipeline scanner để ngăn commit/push vô ý. Một scanner thường cần:

- Phát hiện mẫu private key, token format và credential đã biết.
- Phân tích file mới lẫn file thay đổi.
- Giữ false positive ở mức có thể xử lý; review ngoại lệ có lý do.
- Không in **giá trị token nguyên văn** vào log scanner hoặc báo cáo công khai.
- Không thay thế chính sách hạn chế quyền truy cập và rotation.

Secret scanning là **phát hiện**, không phải biện pháp chứng minh repo không chứa bí mật. Một token tùy biến hoặc file nhị phân mã hóa không đúng quy trình có thể lọt qua mọi mẫu.

## 5. Ngăn secret lọt vào Docker build context

### 5.1. Docker build context là gì?

Khi Dockerfile build image với context `.`, builder được cung cấp nội dung từ build context sau khi áp dụng các quy tắc ignore tương ứng. Nếu tệp bí mật nằm trong context và không bị loại trừ, nó có thể được gửi đến builder và trở thành nguồn của `COPY` hoặc một bước build khác.

Ví dụ nguy hiểm:

~~~dockerfile
FROM node:22-alpine
WORKDIR /app
COPY . .
CMD ["node", "api/server.js"]
~~~

Nếu `secrets/api_token.txt` nằm trong context và không bị loại, `COPY . .` có thể **đưa secret vào image**. Secret vẫn có thể được lấy ra từ image ngay cả khi container runtime không có quyền truy cập file nguồn trên host.

### 5.2. Dùng `.dockerignore` tại đúng build context

Với Compose:

~~~yaml
services:
  api:
    build:
      context: .
      dockerfile: api/Dockerfile
~~~

tệp `.dockerignore` thông thường cần nằm ở **gốc build context**, tức thư mục chứa `compose.yaml` trong ví dụ này:

~~~dockerignore
.git
.env
.env.*
!.env.example
secrets/
out/
artifacts/
coverage/
node_modules/
**/*.pem
**/*.key
**/*.p12
~~~

Việc này ngăn các tệp phù hợp được đưa vào build context qua quy trình thông thường. Tuy nhiên:

- Phải kiểm tra **build context thật** của từng service, không mặc định tất cả dùng context `.`.
- Dockerfile-specific ignore file và các quy tắc ưu tiên có thể tồn tại trong dự án phức tạp; cần xem cấu hình thật.
- `.dockerignore` không ảnh hưởng tới việc Git đã track file, không lọc ZIP artifact và không xóa bí mật đã nằm trong image cũ.
- Không thể bù đắp một script build chủ động tải credential từ network rồi nhúng vào layer chỉ bằng `.dockerignore`.
- Một tệp không có tên “secret” vẫn có thể chứa giá trị nhạy cảm. Phải review nội dung và luồng dữ liệu.

### 5.3. Ưu tiên `COPY` theo danh sách cần thiết

Thay vì:

~~~dockerfile
COPY . .
~~~

với ví dụ API JavaScript thuần, dùng:

~~~dockerfile
COPY api/server.js /app/server.js
~~~

Khi cần nhiều file để build, hãy copy những thành phần cần thiết và dùng `.dockerignore` như **lớp bảo vệ bổ sung**. Việc copy theo allowlist giảm xác suất đưa nhầm artifact hoặc tệp bí mật vào image.

### 5.4. “Copy rồi xóa ở layer sau” vẫn có thể lộ

Không dùng cách sau để “che” secret:

~~~dockerfile
FROM alpine:3.21
COPY secrets/api_token.txt /tmp/api_token.txt
RUN rm /tmp/api_token.txt
~~~

Ngay cả khi file biến mất khỏi filesystem cuối cùng của container, layer trước có thể vẫn giữ nội dung. Người có quyền truy cập image/layers hoặc cache có thể khôi phục nó.

**Hành động đúng là không đưa secret vào build context/layer từ đầu**, hoặc dùng BuildKit secret mount nếu một bước build bắt buộc cần xác thực.

## 6. Không dùng Dockerfile `ARG` hay `ENV` làm nơi giữ credential

### 6.1. Tại sao `ARG` không phải kho secret?

Một ví dụ không an toàn:

~~~dockerfile
FROM alpine:3.21
ARG PRIVATE_TOKEN
RUN echo "$PRIVATE_TOKEN" > /tmp/token
~~~

Kể cả khi sau đó xóa file, giá trị token có thể bị lộ qua lệnh build, provenance, cache metadata, history hoặc artifacts phát sinh, tùy cách build và cấu hình xuất kết quả.

Tương tự, đừng đưa token trực tiếp vào lệnh CLI:

~~~bash
docker build --build-arg PRIVATE_TOKEN=actual-token-value .
~~~

Dòng này có nguy cơ xuất hiện trong shell history, danh sách tiến trình, CI command logs và metadata. Đây là **ví dụ hành vi phải tránh**, không phải bước thực hành.

### 6.2. Vì sao `ENV` trong image nguy hiểm?

~~~dockerfile
FROM alpine:3.21
ENV PRIVATE_TOKEN=actual-token-value
~~~

`ENV` là metadata của image và được cung cấp cho container khi chạy. Giá trị có thể bị xem qua image inspection và những hệ thống có quyền truy cập registry/image.

Không bao giờ hard-code giá trị thực vào Dockerfile `ENV`, kể cả repository là private. Quyền của private repo, registry và CI runner có thể thay đổi theo thời gian.

### 6.3. BuildKit secret mount cho nhu cầu build-time

Giả sử quá trình cài package cần file cấu hình registry riêng có token. Dockerfile **minh họa**, sử dụng BuildKit:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM node:22-alpine AS build
WORKDIR /app

COPY api/package.json api/package-lock.json ./

RUN --mount=type=secret,id=private_npmrc,target=/root/.npmrc \
    npm ci --omit=dev

COPY api/ .
~~~

Ở đây:

- `private_npmrc` được mount tạm trong đúng bước `RUN`.
- Nội dung secret không được nhúng vào Dockerfile `ARG` hoặc `ENV`.
- File secret không tự có trong image cuối **chỉ vì được mount** vào bước build.
- Quy trình cài package vẫn có thể làm lộ credential nếu script tự copy file, in token hoặc đưa nó vào output. BuildKit secret mount giảm rủi ro mặc định nhưng không thay thế review script.

Cấu hình Compose tương ứng cho **build secret**:

~~~yaml
services:
  api:
    build:
      context: .
      dockerfile: api/Dockerfile.private
      secrets:
        - private_npmrc

secrets:
  private_npmrc:
    file: ./secrets/.npmrc
~~~

Đoạn này là ví dụ tách biệt, **không phải** Dockerfile của lab runnable ở phần sau; muốn dùng thật phải có `api/package.json`, lockfile và file Dockerfile `api/Dockerfile.private` tương ứng.

Phân biệt hai vị trí:

| Khai báo Compose | Giai đoạn | Ai sử dụng? |
| --- | --- | --- |
| `services.api.build.secrets` | Build image | Bước Dockerfile `RUN --mount=type=secret` |
| `services.api.secrets` | Runtime | Tiến trình trong container, thường ở `/run/secrets/...` |

Một service cần token lúc runtime không tự được cấp token ở build-time; ngược lại, build secret không mặc định được cấp cho container chạy. **Chỉ khai báo ở giai đoạn thật sự cần**.

## 7. Ngăn bí mật lọt vào CI logs, test reports và artifact chia sẻ

Ngay cả khi Git và image sạch, một pipeline vẫn có thể tạo ra bản sao bí mật trong những file thứ cấp.

### 7.1. Các đường rò rỉ phổ biến

| Kênh | Tình huống gây lộ | Biện pháp |
| --- | --- | --- |
| CI console log | `set -x`, in lệnh chứa token hoặc `printenv` | Tắt tracing khi thao tác secret; không echo giá trị |
| Test report | Assertion/exception chèn full request headers | Redact Authorization, Cookie và thông tin định danh |
| Crash/core dump | Tiến trình dump memory chứa token | Giới hạn quyền tạo/truy cập/retention |
| ZIP/TAR artifact | Đóng gói cả thư mục dự án, gồm `secrets/` | Tạo allowlist các đường dẫn được phép phát hành |
| Container logs | App log password trong URL DB | Log hostname/trạng thái, không log credential |
| Image build logs | `RUN cat /run/secrets/...` hoặc script cài gói in token | Không in nội dung secret; review script build |
| Generated config | Tool tạo `dist/config.json` với credential | Tách config không nhạy cảm khỏi token runtime |
| Docker image history | ARG, ENV hoặc lệnh ghi secret vào layer | Dùng secret mount; rebuild và rotate nếu đã lộ |
| Build cache | Layer/cache được chia sẻ chứa dữ liệu nhạy cảm | Không đưa secret vào layer; kiểm soát quyền cache |
| Debug artifacts | HAR, packet trace, snapshot UI | Redact và hạn chế chia sẻ/retention |

**Nguyên tắc:** artifact cần chứa đúng đầu ra phục vụ test/phát hành, không được coi là bản sao mặc định của toàn bộ workspace.

### 7.2. Đóng gói từ danh sách cho phép

Một cách đóng gói mã nguồn mẫu trên môi trường Unix:

~~~bash
mkdir -p out
tar -czf out/release-source.tgz \
  compose.yaml \
  api/Dockerfile \
  api/server.js \
  config/settings.json \
  .env.example \
  .dockerignore
~~~

Lệnh trên cố tình **không** thêm `.env` hoặc thư mục `secrets/`. Đây là **artifact nguồn minh họa**, không chứa secret runtime nên môi trường nhận artifact phải tự cấp secret hợp lệ khi triển khai.

Xem **danh sách file** bên trong trước khi upload:

~~~bash
tar -tzf out/release-source.tgz
~~~

Không dựa vào tên file `release-source.tgz` để kết luận nội dung an toàn. Tệp trong allowlist vẫn có thể chứa secret nếu đã bị chỉnh nhầm; cần quy trình review/scanning thích hợp.

Tránh đóng gói bằng cách thiếu kiểm soát:

~~~bash
tar -czf out/everything.tgz .
~~~

Lệnh này có nguy cơ cuốn theo `secrets/`, `.env`, `.git` và cả artifacts trước đó. Đây là **phản ví dụ**, không nên chạy trong repo chứa dữ liệu nhạy cảm.

### 7.3. Không in toàn bộ cấu hình đã nội suy khi có secret

~~~bash
docker compose config --quiet
~~~

Lệnh `config --quiet` giúp kiểm tra cấu trúc mà không xuất toàn bộ mô hình cấu hình, nhưng **không phải secret scanner**. Nếu YAML có giá trị nhạy cảm được nội suy vào `environment`, lệnh `docker compose config` thông thường có thể đưa chúng ra output. Một số phiên bản/cơ chế có xử lý hiển thị khác nhau; **không dựa vào redaction mặc định như một cam kết bảo mật**.

Người viết pipeline nên giới hạn log, tránh `env`/`printenv` toàn bộ, và chỉ log những thông tin không nhạy cảm như image tag đã xác minh, health status hoặc số lượng test đạt.

### 7.4. Kiểm tra artifact trước khi chia sẻ

Tối thiểu cần kiểm tra:

1. **Danh sách file**: không có `.env`, `secrets/`, private key hay file credential.
2. **Nội dung**: không có token nhúng trong source, config, HTML/JS build output, logs và test reports.
3. **Quyền truy cập**: ai có thể tải artifact từ CI, trong bao lâu và qua liên kết nào.
4. **Nguồn gốc**: artifact được sinh từ commit và pipeline nào.
5. **Thời gian lưu**: chính sách retention hợp lý; dọn artifact nhạy cảm theo quy trình khi sự cố xảy ra.

Nên chạy secret scanner trên **artifact đã tạo**, không chỉ repository. Điều này đặc biệt quan trọng với frontend bundler có thể đưa biến môi trường build-time vào JavaScript phát hành.

## 8. Thực hành: Stack Node API + PostgreSQL với `configs` và `secrets`

Phần này là ví dụ đầy đủ có thể dựng trên Docker Engine chạy Linux containers/Docker Desktop có Compose plugin. Mục tiêu là chứng minh:

- Mỗi service chỉ nhận **secret của chính nó**.
- File cấu hình không nhạy cảm được cấp qua `configs`.
- Không cần `COPY` secret vào image hoặc đặt mật khẩu trực tiếp trong `environment`.
- PostgreSQL có named volume, network nội bộ và healthcheck.
- API expose endpoint kiểm tra sẵn sàng nhưng **không in token**.

Ví dụ dùng token và mật khẩu **giả, chỉ dành cho lab**. Không dùng chúng cho hệ thống thật.

### 8.1. Chuẩn bị cấu trúc

~~~text
secret-safety-lab/
├── compose.yaml
├── .dockerignore
├── .gitignore
├── .env.example
├── .env
├── api/
│   ├── Dockerfile
│   └── server.js
├── config/
│   └── settings.json
├── secrets/
│   ├── api_token.txt
│   └── db_password.txt
└── out/
    └── (được tạo khi cần đóng gói)
~~~

Trên Bash/Zsh:

~~~bash
mkdir -p secret-safety-lab/api secret-safety-lab/config secret-safety-lab/secrets
cd secret-safety-lab
umask 077
printf '%s' 'demo-api-token-change-me' > secrets/api_token.txt
printf '%s' 'demo-db-password-change-me' > secrets/db_password.txt
~~~

Trên PowerShell:

~~~powershell
New-Item -ItemType Directory -Force secret-safety-lab\api | Out-Null
New-Item -ItemType Directory -Force secret-safety-lab\config | Out-Null
New-Item -ItemType Directory -Force secret-safety-lab\secrets | Out-Null
Set-Location secret-safety-lab

$utf8NoBom = New-Object System.Text.UTF8Encoding($false)
[System.IO.File]::WriteAllText(
  (Join-Path (Get-Location) 'secrets/api_token.txt'),
  'demo-api-token-change-me',
  $utf8NoBom
)
[System.IO.File]::WriteAllText(
  (Join-Path (Get-Location) 'secrets/db_password.txt'),
  'demo-db-password-change-me',
  $utf8NoBom
)
~~~

Trên PowerShell/Windows, việc viết file bằng `WriteAllText` **không tự đặt ACL hạn chế tương đương `umask 077` trên Linux**. Với secret thật, cấp quyền bằng cơ chế quản trị của hệ điều hành hoặc secret manager, không dựa vào tên thư mục `secrets`.

### 8.2. `.gitignore` và `.dockerignore`

**`.gitignore`:**

~~~gitignore
.env
.env.*
!.env.example
secrets/
out/
artifacts/
coverage/
*.pem
*.key
~~~

**`.dockerignore` tại gốc build context `.`:**

~~~dockerignore
.git
.env
.env.*
!.env.example
secrets/
out/
artifacts/
coverage/
node_modules/
**/*.pem
**/*.key
~~~

Hai file có vai trò khác nhau:

- `.gitignore` ngăn Git thêm file **chưa được track** theo những mẫu này.
- `.dockerignore` ngăn các file phù hợp vào Docker **build context**.
- Không file nào xóa dữ liệu khỏi Git history hoặc image đã được push.
- Không file nào làm artifact `tar -czf ... .` tự loại secret.

### 8.3. `.env.example` và `.env`

Nội dung `.env.example`:

~~~dotenv
# Chỉ chứa cấu hình không nhạy cảm
API_PORT=8080
~~~

Sao chép thành `.env`:

~~~bash
cp .env.example .env
~~~

Trên PowerShell:

~~~powershell
Copy-Item .env.example .env
~~~

`API_PORT` dùng để nội suy port trên host. **Không** thêm `DB_PASSWORD` hoặc token thật vào `.env.example`.

### 8.4. Config không nhạy cảm `config/settings.json`

~~~json
{
  "displayName": "Secret Safety Lab",
  "featureEnabled": true
}
~~~

Nội dung này dùng qua Compose `configs`. Nếu tương lai bạn thêm credential vào JSON, file đó **không còn là config an toàn để commit**. Phân loại lại dữ liệu và di chuyển credential sang secret.

### 8.5. `api/Dockerfile`

~~~dockerfile
FROM node:22-alpine

WORKDIR /app
RUN mkdir -p /etc/app

COPY --chown=node:node api/server.js /app/server.js

USER node
EXPOSE 3000
CMD ["node", "/app/server.js"]
~~~

Dockerfile dùng `COPY` cho **một file mã nguồn được phép**. Không có `COPY secrets/`, `ARG TOKEN` hoặc `ENV API_TOKEN`.

Trong dự án production, nên pin base image đã xác minh bằng digest thích hợp và quản lý cập nhật dependency. Tag `node:22-alpine` ở đây ưu tiên dễ đọc cho lab, không phải bảo đảm build bất biến theo thời gian.

### 8.6. `api/server.js`

~~~javascript
const fs = require('node:fs');
const http = require('node:http');
const net = require('node:net');

const settings = JSON.parse(
  fs.readFileSync('/etc/app/settings.json', 'utf8')
);

// Chỉ kiểm tra secret có thể đọc và không rỗng.
// Tuyệt đối không ghi token ra log, response hoặc lỗi.
const token = fs.readFileSync('/run/secrets/api_token', 'utf8').trim();
if (!token) {
  throw new Error('Required API token is empty');
}

const dbHost = process.env.DB_HOST || 'db';
const dbPort = Number(process.env.DB_PORT || 5432);

function dbTcpReachable() {
  return new Promise((resolve) => {
    const socket = net.connect({host: dbHost, port: dbPort});
    socket.setTimeout(2000);
    let finished = false;
    const finish = (result) => {
      if (finished) return;
      finished = true;
      socket.destroy();
      resolve(result);
    };
    socket.once('connect', () => finish(true));
    socket.once('timeout', () => finish(false));
    socket.once('error', () => finish(false));
  });
}

const server = http.createServer(async (req, res) => {
  if (req.url !== '/health') {
    res.writeHead(404, {'Content-Type': 'text/plain'});
    res.end('Not found');
    return;
  }

  const reachable = await dbTcpReachable();
  res.writeHead(reachable ? 200 : 503, {
    'Content-Type': 'application/json'
  });
  res.end(JSON.stringify({
    service: settings.displayName,
    ready: reachable
  }));
});

server.listen(3000, '0.0.0.0', () => {
  console.log('API listening on port 3000');
});
~~~

Điều đáng chú ý:

- Token được đọc từ file runtime và **không xuất hiện** trong HTTP response hoặc log.
- API chỉ mở một TCP connection để kiểm tra cổng DB; nó **không đăng nhập, truy vấn SQL hoặc chứng minh quyền DB**.
- `settings.displayName` là dữ liệu config đã được phân loại không nhạy cảm.
- Trong ứng dụng thật, secret có thể được dùng để xác thực với upstream hoặc ký yêu cầu. Không đưa token vào URL, exception, metrics label hoặc debug output.

### 8.7. `compose.yaml`

~~~yaml
name: secret_safety_lab

services:
  api:
    image: secret-safety-api:dev
    build:
      context: .
      dockerfile: api/Dockerfile
    ports:
      - "127.0.0.1:${API_PORT:-8080}:3000"
    environment:
      DB_HOST: db
      DB_PORT: "5432"
    secrets:
      - api_token
    configs:
      - source: app_settings
        target: /etc/app/settings.json
    networks:
      - backend
    depends_on:
      db:
        condition: service_healthy
    healthcheck:
      test:
        - CMD
        - node
        - -e
        - "fetch('http://127.0.0.1:3000/health').then(r => process.exit(r.ok ? 0 : 1)).catch(() => process.exit(1))"
      interval: 5s
      timeout: 3s
      retries: 5
      start_period: 10s

  db:
    image: postgres:17-alpine
    environment:
      POSTGRES_USER: app
      POSTGRES_DB: appdb
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password
    volumes:
      - pg_data:/var/lib/postgresql/data
    networks:
      - backend
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U app -d appdb"]
      interval: 5s
      timeout: 3s
      retries: 10
      start_period: 10s

networks:
  backend: {}

volumes:
  pg_data: {}

configs:
  app_settings:
    file: ./config/settings.json

secrets:
  api_token:
    file: ./secrets/api_token.txt
  db_password:
    file: ./secrets/db_password.txt
~~~

### 8.8. Giải thích ranh giới truy cập

| Tài nguyên | Được cấp cho | Không tự được cấp cho |
| --- | --- | --- |
| `api_token` | Service `api` | `db` |
| `db_password` | Service `db` | `api` |
| `app_settings` config | Service `api` | `db` |
| `pg_data` named volume | Service `db` | `api` |
| `backend` network | Cả `api` và `db` | Container khác không được gắn network |

Việc API và DB cùng network chỉ cho phép giao tiếp đến những cổng ứng dụng được lắng nghe; nó **không tự chia sẻ secret hoặc volume**.

API không được cấp mật khẩu database vì bài lab chỉ thử TCP. Nếu một API thật cần truy vấn SQL, cần thiết kế credential **riêng cho API với quyền database tối thiểu**, không tự sao chép mật khẩu admin của DB sang mọi service.

### 8.9. Chạy stack và kiểm tra mà không in secret

~~~bash
docker compose config --quiet
docker compose build api
docker compose up -d
docker compose ps
~~~

Nếu Compose plugin có `up -d --wait`, có thể dùng để đợi trạng thái running/healthy; nếu không, hãy quan sát `docker compose ps` và healthcheck.

Kiểm tra endpoint:

~~~bash
curl -fsS http://127.0.0.1:8080/health
~~~

Kết quả minh họa khi DB TCP sẵn sàng:

~~~json
{
  "service": "Secret Safety Lab",
  "ready": true
}
~~~

**Không có token hoặc mật khẩu trong response.**

Kiểm tra quyền được cấp **mà không đọc nội dung file secret**:

~~~bash
docker compose exec api sh -c 'test -r /run/secrets/api_token && echo "api_token readable"'
docker compose exec api sh -c 'test ! -e /run/secrets/db_password && echo "db_password not granted to api"'
docker compose exec db sh -c 'test -r /run/secrets/db_password && echo "db_password readable"'
docker compose exec db sh -c 'test ! -e /run/secrets/api_token && echo "api_token not granted to db"'
docker compose exec api sh -c 'test -r /etc/app/settings.json && echo "settings config readable"'
~~~

Những lệnh này chỉ kiểm tra tồn tại/quyền đọc và in **nhãn kết quả**, không in giá trị bí mật.

Nếu một phép thử “không được cấp” thất bại, kiểm tra cấu hình và mount của service. Đừng tiếp tục in secret ra terminal để debug.

### 8.10. Kiểm tra secret không bị copy vào image

Vì Dockerfile của API chỉ `COPY api/server.js` và build context loại `secrets/`, image API không được thiết kế để chứa secret runtime. Có thể thử:

~~~bash
docker run --rm --entrypoint sh secret-safety-api:dev \
  -c 'test ! -e /run/secrets/api_token && echo "runtime secret absent from image container"'
~~~

Lệnh trên chạy image **không có Compose secret mount**, nên `/run/secrets/api_token` không nên tồn tại. Đây là phép kiểm tra đường dẫn, **không phải bằng chứng tuyệt đối** rằng không có bản sao secret ở lớp khác hoặc trong image history.

Để đánh giá image phát hành, hãy kết hợp review Dockerfile, build context, secret scanning image/layers, kiểm tra metadata và chính sách cache/registry. Các lệnh inspect có thể hiển thị biến nhạy cảm nếu build sai; chỉ chạy trên môi trường kiểm soát và không tự đưa output lên log công khai.

### 8.11. Dọn lab và dữ liệu bền vững

~~~bash
docker compose down
~~~

`down` thông thường giữ named volume `pg_data`. File nguồn `secrets/api_token.txt` và `secrets/db_password.txt` vẫn nằm trên host; Compose không tự xóa chúng. Nếu đây là file demo, dọn theo chính sách của bạn sau khi lab kết thúc.

Không dùng `down -v` khi dữ liệu PostgreSQL còn quan trọng. Trên môi trường thật, vòng đời secret và volume phải được quản lý riêng.

## 9. Secret file trong Compose local: hiểu rõ giới hạn bảo vệ

Cơ chế `secrets` giúp **quản lý quyền truy cập theo service** và tránh đặt giá trị nhạy cảm trực tiếp trong image/Compose YAML. Nhưng nó có giới hạn cần biết.

### 9.1. File nguồn trên host vẫn phải được bảo vệ

Với:

~~~yaml
secrets:
  api_token:
    file: ./secrets/api_token.txt
~~~

tệp nguồn có thể vẫn là file văn bản thông thường trên host. Ai có quyền đọc file nguồn hoặc quyền quản trị phù hợp với Docker Engine có thể tiếp cận secret.

Biện pháp quan trọng:

- Chỉ tạo file trong môi trường có quyền truy cập phù hợp.
- Hạn chế ACL/permission trên host.
- Không đưa source file lên network share tùy tiện.
- Không backup đồng bộ vào nơi công khai theo mặc định.
- Xóa bản demo không cần giữ và rotate credential khi cần.
- Trong CI/production, cân nhắc secret manager và cơ chế cấp phát tạm thời theo chính sách tổ chức.

### 9.2. Runtime file không tự biến thành biến môi trường

Service được cấp file `/run/secrets/api_token`; ứng dụng phải **đọc file** hoặc dùng biến dạng `*_FILE` mà image hỗ trợ. Docker Compose không tự tạo biến `API_TOKEN` có chứa nội dung secret.

Ví dụ image PostgreSQL hỗ trợ:

~~~yaml
environment:
  POSTGRES_PASSWORD_FILE: /run/secrets/db_password
~~~

Giá trị biến là **đường dẫn file**, không phải mật khẩu. Không phải mọi image đều hỗ trợ cách đặt `_FILE`; hãy kiểm tra tài liệu của image hoặc tự triển khai logic đọc file.

### 9.3. Long syntax và quyền file cần kiểm chứng

~~~yaml
services:
  api:
    image: example/api:tested
    secrets:
      - source: api_token
        target: api_token
~~~

Long syntax cho phép diễn đạt nguồn/đích, và một số thuộc tính quyền theo Compose Specification. Tuy nhiên, trên Docker Compose local với nguồn `file` triển khai bằng bind mount, `uid`/`gid`/`mode` không phải lúc nào được áp dụng như kỳ vọng. Đừng dựa vào chỉ một trường YAML để kết luận tệp secret chỉ đọc được bởi một UID nhất định.

Hãy kiểm tra quyền **trong container thực**, chính sách của host và nhu cầu của tiến trình non-root. Đừng dùng `chmod 777` cho file bí mật để giải quyết nhanh lỗi truy cập.

### 9.4. Thay secret không có nghĩa mọi tiến trình tự cập nhật

Ứng dụng có thể chỉ đọc secret **một lần khi startup** như ví dụ Node. Nếu secret được rotate, tiến trình còn chạy có thể vẫn sử dụng giá trị cũ. Cách Compose local mount file, việc thay nội dung/tệp nguồn và cơ chế inotify cũng ảnh hưởng khả năng thấy thay đổi.

Quy trình rotation an toàn cần xác định:

1. Tạo credential mới.
2. Cấp lại file secret vào nguồn được quản lý.
3. Đảm bảo service đọc lại secret bằng cách được hỗ trợ; có thể cần **recreate/restart có kiểm soát**.
4. Kiểm tra chức năng với credential mới.
5. Thu hồi credential cũ.
6. Ghi nhận thay đổi trong audit log mà không in giá trị bí mật.

Không dựa vào giả định mọi secret sẽ “hot reload” chỉ vì file trên host đã đổi.

## 10. Từ Git đến registry: kiểm soát toàn bộ chuỗi cung ứng

Một quy trình phát hành cần quan sát nhiều lớp:

~~~mermaid
flowchart LR
    C["Source + Git"] --> B["Docker build context"]
    B --> I["Image + build cache"]
    I --> R["Registry"]
    C --> T["CI test + logs"]
    T --> A["Artifacts chia sẻ"]
    S["Secret manager / file được cấp an toàn"] -->|"Runtime secrets"| D["Container được cấp quyền"]
    R --> D
~~~

Một secret có thể đi lạc vào bất kỳ nút nào nếu quy trình cho phép copy/in nó.

### Kiểm soát tại mỗi chặng

| Chặng | Kiểm tra trước khi chuyển tiếp | Ví dụ sai sót |
| --- | --- | --- |
| Trước commit | `.gitignore`, tracked files, secret scan | Mật khẩu thêm vào `config.json` |
| Trước Docker build | `.dockerignore` và review `COPY` | Build context chứa `secrets/` |
| Trong Docker build | Secret mount build-time, không ARG/ENV credential | Token xuất hiện trong layer |
| Trước push image | Review history/metadata, image scanner | Image có file `.npmrc` |
| Khi chạy container | Grant secret theo service, kiểm tra mount | Mọi service đều nhận DB password |
| Trước upload artifact | Allowlist đường dẫn, secret scan artifact | ZIP chứa `.env` và log token |
| Sau phát hành | Retention, audit, rotation | Artifact public giữ token cũ |
| Khi sự cố | Revoke/rotate, điều tra phạm vi lộ | Chỉ xóa commit mà không thu hồi token |

**Tính tái hiện của môi trường phát triển/CI không yêu cầu công bố cùng giá trị secret.** Ta cần cùng **cách cấp secret, tên mount, quyền, luồng ứng dụng và bài test**; credential thực nên khác theo môi trường và có vòng đời riêng.

## 11. CI pipeline an toàn: kiểm tra gì trước khi build và upload?

Một pipeline mẫu có thể thực hiện các bước sau. Đây là **quy trình tổng quát**, không phụ thuộc nhà cung cấp CI cụ thể.

### 11.1. Chuẩn bị dữ liệu

- Checkout đúng commit.
- Cấp `secrets/api_token.txt` và `secrets/db_password.txt` từ secret manager hoặc CI secret store đến workspace **chỉ trong thời gian job cần**.
- Không in secret bằng `echo`, `cat`, `printenv` hoặc shell tracing.
- Đặt quyền file/ACL phù hợp với runner và container runtime.
- Chọn project name riêng nếu nhiều jobs chia sẻ Docker Engine.

### 11.2. Kiểm tra trước Docker build

Trong repo Git, kiểm tra không track các file bí mật đã biết:

~~~bash
git ls-files -- secrets/
git check-ignore -v -- secrets/api_token.txt
git check-ignore -v -- secrets/db_password.txt
docker compose config --quiet
~~~

Kiểm tra bằng kết quả đường dẫn, không bằng cách in nội dung. Nếu output `git ls-files -- secrets/` chứa đường dẫn, phải **dừng quy trình phát hành để điều tra**; không coi `.gitignore` đã sửa được lịch sử.

Đồng thời, dùng secret scanner được cấu hình cho repo và artifact. Scanner cần chạy trước push/upload, trả trạng thái lỗi nếu phát hiện vấn đề chưa được xử lý.

### 11.3. Build và chạy kiểm tra tích hợp

~~~bash
docker compose build api
docker compose up -d
docker compose ps
~~~

Trong CI, thay việc kiểm tra bằng tay bằng bài test tự động:

- API health trả status thành công, không chứa token.
- API đọc được `api_token` nhưng không được cấp `db_password`.
- DB đọc được `db_password` nhưng không được cấp `api_token`.
- PostgreSQL healthy và có dữ liệu trong named volume nếu test cần.
- Không có secret trong image build output/metadata theo công cụ kiểm tra.

Dùng đúng Docker context và đúng flags `--env-file`/`-p` giữa các lệnh; một project name khác có thể khiến CI kết nối tới stack hoặc volume khác.

### 11.4. Đóng gói artifact từ allowlist

Ví dụ source artifact:

~~~bash
mkdir -p out
tar -czf out/release-source.tgz \
  compose.yaml \
  api/Dockerfile \
  api/server.js \
  config/settings.json \
  .env.example \
  .dockerignore
tar -tzf out/release-source.tgz
~~~

Chỉ upload sau khi rà soát danh sách và scanner. Không dùng lại artifact cũ chưa được xác minh. Nếu pipeline cần phát hành **image**, push đúng image đã được scan, không cần đính kèm file secret cùng image.

### 11.5. Cleanup job

- Gỡ container/network do job tạo, theo đúng project name.
- Xóa file secret tạm theo quy trình runner và chính sách dữ liệu.
- Không upload toàn bộ workspace sau khi chạy test.
- Hạn chế quyền xem artifacts/logs và đặt retention phù hợp.
- Không giả định xóa file trong container cũng xóa bản copy trên runner, Git history, image hoặc registry.
- Với runner dùng chung, không xóa bừa volume/cache của job khác.

Mặc dù ví dụ lab dùng nguồn secret là file, trên hạ tầng production hãy ưu tiên cấp credential theo vòng đời ngắn, quyền tối thiểu và cơ chế audit của secret manager.

## 12. Nếu secret đã lộ: Xử lý sự cố theo đúng thứ tự

Đây là tình huống **incident**, không chỉ là lỗi `.gitignore`.

### Bước 1 — Giới hạn tác động ngay

- Xác định secret nào đã lộ, hệ thống nào sử dụng nó và quyền mà nó cấp.
- Thu hồi hoặc rotate credential theo quy trình quản trị. Với private key hay token có quyền rộng, cần ưu tiên hơn việc dọn file.
- Nếu có khả năng đang bị khai thác, thông báo đội phụ trách bảo mật/vận hành và áp dụng biện pháp hạn chế truy cập phù hợp.

### Bước 2 — Tìm các bản sao có thể còn

- Git working tree, index, commit history, pull request và các bản clone.
- Docker images đã build, layers, registry tags/digests và build cache.
- CI artifacts, test reports, logs, shell history, crash dumps.
- File secret đã sao chép sang máy, volume hoặc container khác.
- Cache/CDN và hệ thống lưu trữ bên ngoài nếu artifact đã được chia sẻ.

Không cần **in nguyên credential** để xác định phạm vi: dùng đường dẫn, loại dữ liệu, metadata và kết quả scanner được redact theo quy trình.

### Bước 3 — Loại bỏ nguồn gây rò rỉ

Ví dụ:

- Sửa Dockerfile để không `COPY` secret và không dùng `ARG`/`ENV` chứa token.
- Thêm `.dockerignore`/`.gitignore` đúng vị trí.
- Đổi cách CI build/package theo allowlist.
- Di chuyển credential từ config thường sang secret manager hoặc Compose `secrets`.
- Sửa logging/test framework để redact header, cookie, token và DB URL.

Nếu bí mật đã nằm trong image layer, **xóa file ở một layer mới không đủ**. Cần build sạch từ nguồn đã sửa, kiểm tra image mới và xử lý image/cache/registry cũ theo chính sách có thể thực hiện.

### Bước 4 — Xử lý lịch sử và các bản sao cũ

Viết lại lịch sử Git hoặc xóa artifact ở remote có thể giúp giảm khả năng truy cập các bản sao đã biết, nhưng không đảm bảo mọi người đã tải trước đó đều mất bản copy. Do đó **rotation/revocation vẫn là hành động cốt lõi**.

Khi cần force-push history rewrite, hãy phối hợp với repository owner vì có thể ảnh hưởng branch protection, collaborator clones, CI và các mã tham chiếu commit.

### Bước 5 — Phòng ngừa tái diễn

- Thêm kiểm tra tự động vào pre-commit và CI.
- Phân quyền và cấp secret theo service/nhu cầu.
- Kiểm tra nội dung artifact và image sau build.
- Giảm retention logs/artifacts chứa dữ liệu không cần thiết.
- Thực hành tình huống credential rotation và restore dịch vụ.
- Ghi nhận nguyên nhân, thay đổi quy trình và người chịu trách nhiệm.

**Không coi việc đổi tên file hoặc chuyển secret sang thư mục `secrets/` là hoàn tất ứng phó.** Quyền của credential đã lộ mới là rủi ro phải xử lý.

## 13. Các lỗi thường gặp và cách xác minh

| Triệu chứng | Nguyên nhân khả dĩ | Hướng xử lý |
| --- | --- | --- |
| `.gitignore` đã thêm mà secret vẫn có trong commit | File đã được track từ trước | `git ls-files`; ngừng track, rotate và xử lý history theo quy trình |
| `docker compose config` hiển thị password | Password đang được nội suy vào `environment` hoặc config YAML | Chuyển sang file secret; tránh in cấu hình ra log |
| Image chứa `secrets/api_token.txt` | Build context không ignore hoặc Dockerfile `COPY . .` | Chỉnh context/`.dockerignore`/`COPY`; rebuild sạch, rotate nếu cần |
| Xóa secret ở layer sau nhưng scanner vẫn phát hiện | Secret vẫn nằm trong layer trước/cache | Loại khỏi build từ đầu và thay image đã phát hành |
| Service `api` báo không tìm thấy `/run/secrets/api_token` | Chưa grant secret, sai tên/target, file nguồn thiếu | Kiểm tra `services.api.secrets` và top-level `secrets` |
| Service `db` không thấy mật khẩu | Sai `POSTGRES_PASSWORD_FILE` hoặc file source không đọc được | Kiểm tra đường dẫn, quyền mount, logs không in secret |
| Non-root container không đọc được secret | Quyền file host/mount không phù hợp | Kiểm tra runtime/OS, không dùng `chmod 777` |
| File config chứa token thật | Nhầm `configs` với kho secret | Tách phần nhạy cảm ra `secrets` và rotate |
| Test report chứa Authorization header | Test framework log full HTTP request | Redact trước khi ghi/upload |
| CI artifact có `.env` | Đóng gói cả workspace thay vì allowlist | Đổi script package; scan artifact |
| Token biến mất sau sửa source nhưng image cũ vẫn có | Registry/cache/image đã phát hành lưu bản cũ | Xử lý từng nơi lưu, rebuild, thay image và rotate |
| Đổi nội dung secret file mà app vẫn dùng token cũ | Ứng dụng đọc một lần, runtime chưa reload | Kế hoạch rotate và recreate/restart có kiểm soát |
| Hai service đều đọc được mọi secret | Cấu hình cấp quyền quá rộng hoặc cùng dùng volume/file chung | Chỉ grant từng secret cho service cần |
| Scanner không báo nhưng token vẫn lộ | Scanner thiếu pattern hoặc có ngoại lệ sai | Review dữ liệu nhạy cảm và phạm vi artifacts |
| Dockerfile dùng `ARG` để truyền password | Build-time argument bị hiểu nhầm là cơ chế bảo mật | Dùng BuildKit secret mount |
| DB bị lộ ra host dù secret được cấp đúng | Network/`ports` quá rộng hoặc auth yếu | Phân tách network, giới hạn publish, auth và TLS |

### Luồng chẩn đoán theo vị trí lộ

~~~text
Bí mật xuất hiện ở đâu?
         │
         ├── Git → tracked files, history, clone, rotation
         │
         ├── Image → context, .dockerignore, COPY, ARG/ENV, layers/cache
         │
         ├── CI artifact → package script, allowlist, report/log scan
         │
         └── Runtime → secret grants, mounts, app logs, env/inspect
                              │
                              ▼
                    Giảm quyền + rotate nếu lộ
                              │
                              ▼
                    Kiểm chứng lại trước phát hành
~~~

Một công cụ chỉ quan sát được **một lớp**. Ví dụ `docker compose config --quiet` không scan Git history; `git check-ignore` không scan image layers; `docker image inspect` không chứng minh artifact ZIP không chứa secret.

## 14. Checklist review trước khi push image hoặc chia sẻ artifact

| Câu hỏi | Bằng chứng hoặc hành động |
| --- | --- |
| Có file bí mật trong Git index không? | `git ls-files -- secrets/` rỗng, review file tracked khác |
| `.gitignore` có đúng phạm vi? | `git check-ignore -v` với file thử |
| File đã từng bị commit không? | Kiểm tra lịch sử theo quy trình, rotate nếu đã lộ |
| `.dockerignore` nằm đúng context? | So sánh `build.context` và vị trí ignore file |
| Dockerfile có `COPY . .` không kiểm soát? | Review allowlist file và mọi đường copy |
| Có `ARG`/`ENV` chứa credential không? | Loại khỏi Dockerfile và build invocation |
| Build cần xác thực? | Dùng BuildKit secret mount, không ghi vào layer/log |
| `configs` có chứa dữ liệu nhạy cảm không? | Review JSON/YAML đã commit |
| Runtime secrets chỉ cấp cho service cần? | Soát `services.*.secrets` và kiểm tra mount |
| Source secret có quyền host an toàn? | ACL/mode, secret manager, cleanup |
| Ứng dụng có log hoặc trả về token không? | Redaction tests và review error paths |
| Image đã được scan trước push? | Kết quả scanner trên artifact/image thực |
| Artifact chỉ chứa file allowlist? | `tar -tzf` hoặc danh sách file ZIP |
| CI logs/artifacts có retention hợp lý? | Chính sách quyền xem và tự xóa |
| Token có đường rotation/revocation không? | Runbook và người chịu trách nhiệm |
| Database có network và storage phù hợp? | Không publish DB không cần thiết, named volume, backup |
| CI có tái hiện mà không chia sẻ credential thật? | Cùng cấu trúc mount và bài test, secret cấp riêng |

Một kết quả “pipeline xanh” chưa đủ nếu credential đã đi vào image hay artifact. Điều kiện chấp nhận phải có **bằng chứng không cố tình đóng gói/ghi log secret**, đồng thời có cơ chế xử lý sự cố khi scanner hoặc kiểm toán phát hiện rò rỉ.

## 15. Bài tập và tình huống tự kiểm tra

**Bài 1 — Phân loại.** Trong `config/settings.json` có feature flag và `private_api_key`. Phần nào phù hợp đưa vào Compose `configs`, phần nào phải chuyển sang `secrets`? Vì sao tên file `settings.json` không quyết định tính bảo mật?

**Bài 2 — Git ignore.** Tệp `secrets/db_password.txt` đã được commit tuần trước. Sau đó bạn thêm `secrets/` vào `.gitignore`. File đã biến mất khỏi Git history chưa? Nêu thao tác ngừng track và hành động quan trọng nhất với password đã lộ.

**Bài 3 — Build context.** Compose dùng `build.context: .`, Dockerfile có `COPY . .`, repository có `secrets/api_token.txt`. Những điểm nào có thể làm token nằm trong image? Nêu hai lớp phòng ngừa ở Dockerfile và `.dockerignore`.

**Bài 4 — Layer.** Một Dockerfile `COPY` token vào `/tmp/token`, sau đó dùng `RUN rm /tmp/token`. Vì sao image vẫn có nguy cơ bị khôi phục token từ layer? Cách xử lý đúng là gì?

**Bài 5 — Build-time vs runtime.** Một bước `npm ci` cần auth từ private package registry, còn ứng dụng chạy không cần token đó. Nên dùng `build.secrets` hay `services.api.secrets`? Nêu cách mount vào đúng bước build.

**Bài 6 — Tách quyền.** Với stack ở mục 8, API có nên được đọc `db_password` không? PostgreSQL có nên được đọc `api_token` không? Viết các phép kiểm tra dùng `test -r` hoặc `test ! -e` mà không in nội dung bí mật.

**Bài 7 — Cấu hình và bí mật.** So sánh hai file `config/settings.json` và `secrets/api_token.txt` trong lab. File nào được phép xuất hiện trong source artifact allowlist? Việc mount cả hai là read-only có đủ để coi chúng có mức nhạy cảm bằng nhau không?

**Bài 8 — CI artifact.** Một script dùng `tar -czf release.tgz .` rồi upload cho tester. Liệt kê những file có thể bị cuốn vào và thiết kế một lệnh đóng gói theo danh sách cho phép.

**Bài 9 — Log.** Một API log toàn bộ request headers để debug. Header `Authorization` xuất hiện trong report CI. Bạn sẽ sửa hành vi log, cleanup artifact và credential ra sao?

**Bài 10 — Image metadata.** Vì sao `ENV DB_PASSWORD=...` trong Dockerfile là nguy hiểm ngay cả khi image được push lên private registry? `docker image inspect` có thể cho biết loại thông tin nào?

**Bài 11 — Rotation.** Mật khẩu database đã bị commit lên nhánh có nhiều người pull. Viết thứ tự ưu tiên giữa revoke/rotate, sửa source/CI, xử lý history và thông báo sự cố. Vì sao xóa commit không thay thế rotation?

**Bài 12 — Thực hành lab.** Dựng Node API + PostgreSQL ở mục 8, dùng `curl /health` và kiểm tra service-specific secrets. Hãy chứng minh endpoint không trả token, trong khi API vẫn đọc được file token và DB đọc được file password.

**Bài 13 — Kiểm tra file trên image.** Chạy image API không có Compose mount và xác nhận không thấy `/run/secrets/api_token`. Giải thích vì sao phép thử này có ích nhưng vẫn không thay thế image/layer scanner.

**Bài 14 — Phân tích sai lầm.** Một người bảo “Đã thêm `.dockerignore` nên không cần `.gitignore`” và người khác bảo “Đã thêm `.gitignore` nên artifact `tar .` sẽ an toàn”. Giải thích hai nhận định sai ở đâu.

**Bài 15 — CI và môi trường.** Thiết kế pipeline kiểm thử nhiều container: checkout, lấy secret từ secret manager, kiểm tra Git, build image, cấp secrets, chạy healthcheck, đóng gói artifact theo allowlist và cleanup. Chỉ rõ ở những bước nào **không được in credential**.

**Bài 16 — Sự cố thực tế.** Một token xuất hiện trong Git history, container logs và image đã push. Hãy lập danh sách ba nơi phải xử lý, thứ tự ưu tiên theo rủi ro và cách kiểm chứng sau khi token được thay thế.

**Tiêu chí hoàn thành:** Bạn phân biệt đúng `configs` và `secrets`, biết cách ngăn secret được track hoặc đi vào build context/layer/artifact, sử dụng secret mount build-time và runtime đúng phạm vi, kiểm tra bằng lệnh không tiết lộ giá trị, và trình bày được quy trình rotation khi có sự cố.

## Kết luận

**Bảo vệ secret là một quá trình xuyên suốt**, không phải chỉ đặt tệp vào thư mục `secrets/` hay khai báo `secrets:` trong Compose. `.gitignore` giảm nguy cơ commit file mới, `.dockerignore` giảm nguy cơ gửi file vào build context, BuildKit secret mount bảo vệ dữ liệu cần dùng trong lúc build, còn Compose runtime `secrets` giúp cấp file cho đúng container. **Không cơ chế nào tự bảo vệ Git history, image layer, CI log và artifact đã phát hành.** Vì vậy, cần review Dockerfile, dùng allowlist khi đóng gói, giới hạn quyền service, kiểm tra trước khi push/upload, và lập kế hoạch revoke/rotate ngay khi credential có dấu hiệu lộ. Khi kết hợp configs không nhạy cảm, secrets được cấp đúng phạm vi, network/volume/healthcheck và kiểm soát CI, nhóm có thể dựng stack Docker Compose phát triển hoặc kiểm thử tích hợp có khả năng tái tạo mà không phải sao chép credential bí mật vào những nơi dùng để chia sẻ.
