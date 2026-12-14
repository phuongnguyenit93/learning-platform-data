# Tránh đưa bí mật vào ARG, ENV và lệnh build

> **Bối cảnh:** Bài học thuộc chương **Dockerfile an toàn** của mô-đun **DEVSECOPS_CONTAINER_SECURITY**. Mô-đun xây dựng tư duy bảo mật container xuyên suốt quá trình thiết kế/build image, quét lỗ hổng và SBOM, bảo vệ registry, giới hạn đặc quyền Linux, secrets, chính sách Pod/Kubernetes, giám sát runtime và ứng phó sự cố. Ở bài này, trọng tâm là **không đưa mật khẩu, token và khóa riêng vào những nơi có thể được ghi lại hoặc phân phối cùng image trong quá trình build**.

**Nguyên tắc xuyên suốt:** `ARG` và `ENV` là cơ chế cấu hình build/runtime, **không phải kênh bí mật**. Một secret xuất hiện trong Dockerfile, build argument, image history, layer, cache, log, build attestation hoặc CI workspace có thể tồn tại lâu hơn dự kiến và bị người khác đọc được. Khi build thật sự cần xác thực, ưu tiên **BuildKit secret/SSH mount dùng trong đúng một thao tác**, kết hợp CI identity, quyền tối thiểu, đầu vào tin cậy, kiểm tra output và cơ chế thu hồi credential.

## 1. Mục tiêu học tập

Sau bài, người học có thể:

1. Nhận diện secret trong `ARG`, `ENV`, `RUN`, `COPY`, build context, Docker history, layers, cache, provenance và CI logs.
2. Giải thích vì sao xóa file ở layer sau, dùng multi-stage hoặc đặt biến ở builder stage **chưa chắc xóa mọi dấu vết của secret**.
3. Chọn cơ chế BuildKit `RUN --mount=type=secret` hoặc `--mount=type=ssh` theo nhu cầu lấy private packages/code, thay cho `--build-arg` mang credential.
4. Dùng `.dockerignore`, allowlist `COPY`, quyền file, short-lived token và cô lập build runner để giảm rủi ro.
5. Phân biệt **build-time secret**, **runtime secret** và **metadata không bí mật**; hiểu cách cấp secret lúc chạy container/Kubernetes mà không bake vào image.
6. Kiểm tra artifact bằng các bước không làm lộ secret: build checks, image inspect/history, scanner, SBOM và provenance review.
7. Viết kế hoạch xử lý khi secret đã bị bake vào image, đưa lên registry, log hoặc cache.

## 2. Tình huống mở đầu: token không còn trong filesystem nhưng vẫn bị lộ

Giả sử đội phát triển ứng dụng `orders-api` sử dụng private package registry. Dockerfile ban đầu:

~~~dockerfile
# VÍ DỤ KHÔNG AN TOÀN: không sử dụng cho hệ thống thật.
FROM node:22-bookworm-slim
ARG NPM_TOKEN
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm config set //registry.example.invalid/:_authToken=$NPM_TOKEN \
    && npm ci
RUN npm config delete //registry.example.invalid/:_authToken
COPY . .
CMD ["node", "server.js"]
~~~

Pipeline gọi:

~~~bash
# VÍ DỤ SAI: chuyển credential qua build argument.
docker build --build-arg NPM_TOKEN="$NPM_TOKEN" -t orders-api:lab .
~~~

Người viết nghĩ token an toàn vì lệnh sau đã xóa cấu hình. Nhưng có nhiều vấn đề:

- `ARG`/giá trị có thể xuất hiện trong thông tin build, history hoặc provenance tùy builder và cơ chế xuất metadata; không được coi là bí mật.
- Package manager có thể ghi auth config vào **filesystem layer ở bước `RUN` đầu**, dù lệnh `RUN` sau xóa khỏi filesystem hợp nhất.
- Những công cụ log/build error có thể đưa một phần command/config ra stdout/stderr.
- Nếu `COPY . .` kéo theo `.npmrc`, `.env` hay credentials, dữ liệu có thể lọt vào layer khác.
- Cache builder/CI và image đã push có thể được giữ lâu hơn sau khi source code được sửa.

**Kết luận:** “Token không còn thấy khi chạy `ls` trong container cuối” **không** chứng minh token chưa từng vào image/caches/logs. Đối tượng cần kiểm soát là **toàn bộ build pipeline và các artifact được tạo ra**, không chỉ filesystem đang nhìn thấy.

## 3. Phân loại đúng dữ liệu: cái gì là bí mật?

| Dữ liệu | Bí mật? | Cách xử lý thích hợp |
|---|---|---|
| Access token của private registry | **Có** | Secret mount hoặc credential helper với scope/thời hạn tối thiểu |
| Mật khẩu database/Redis | **Có** | Thường chỉ cần ở **runtime**, lấy từ secret manager |
| SSH private key | **Có** | Không `COPY`/`ARG`; cân nhắc SSH agent forwarding được kiểm soát khi build cần Git |
| Cloud access key, bearer token | **Có** | Prefer workload/CI identity ngắn hạn; không đưa image/lịch sử |
| TLS private key hoặc client certificate có private key | **Có** | Cấp theo kênh bí mật, quyền file hạn chế và rotation |
| API hostname, project name | Không nhất thiết | Có thể là cấu hình, nhưng vẫn cần phân loại tính nhạy cảm nội bộ |
| Public CA certificate | Thường không phải secret | Có thể cần trong image nếu đúng chain/trust policy |
| Public certificate **không có private key** | Thường công khai | Xác minh người nhận và dữ liệu trong cert nếu nội bộ |
| Source commit SHA, version, build timestamp | Thường không phải secret | Có thể dùng `ARG`/`LABEL`, provenance; không lộ data không cần thiết |
| `NODE_ENV=production` hoặc `APP_PORT=8080` | Thường không phải secret | `ENV` phù hợp khi muốn giữ cấu hình mặc định trong image |
| `.env` chứa token thật | **Có** | Không gửi vào build context, không commit, dùng secret management |

**Phân biệt:** Một chuỗi cấu hình có thể không phải secret nhưng vẫn là dữ liệu nhạy cảm theo chính sách tổ chức. Không coi mọi URL đều công khai. Ngược lại, **không gọi mọi biến môi trường là secret**; điều quan trọng là **giá trị có cần bảo mật hay không**.

### 3.1. Ba thời điểm cần secret

1. **Build-time authentication:** Tải một package riêng, clone một repository được phép, lấy dependency từ internal artifact registry.
2. **Runtime authentication:** Ứng dụng gọi database, cloud API, queue hoặc payment service sau khi container khởi chạy.
3. **Operational credential:** CI ký image, push registry hoặc cập nhật deployment. Credential này có thể **chỉ cần trên runner** và không nên truyền vào `docker build`.

Không tự động cấp tất cả ba loại cho Dockerfile. Hãy hỏi: *Lệnh nào thật sự cần credential? Có thể chuyển bước đó ra trước/sau build? Có cơ chế identity ngắn hạn và chỉ đọc không?*

## 4. Những nơi secret có thể lưu lại

~~~mermaid
flowchart TD
    A["CI secret / token"] --> B{"Truyền vào build bằng cách nào?"}
    B -->|"ARG / ENV / inline RUN"| C["Build commands / metadata"]
    B -->|"COPY file credential"| D["Layer filesystem"]
    B -->|"BuildKit secret/SSH mount"| E["Mount tạm trong RUN"]
    C --> F["History / config / attestation / logs"]
    D --> G["Image blob / registry / cache"]
    E --> H{"Build command có sao chép/in secret?"}
    H -->|"Có"| F
    H -->|"Có"| G
    H -->|"Không"| I["Mount biến mất sau RUN"]
    F --> J["Người có quyền xem artifact/log"]
    G --> J
~~~

Những bề mặt cần rà:

- **Source repository và build context:** `.env`, `.npmrc`, `pip.conf`, SSH key, kubeconfig, cloud credential, `settings.xml`, các file được sinh trước build.
- **Dockerfile/build options:** `ARG`, `ENV`, `RUN` với chuỗi inline, `COPY`, `ADD`, build secrets mount không dùng đúng cách.
- **Image config/history/layers:** metadata và layer cũ vẫn tồn tại dù filesystem hiện tại trông đã sạch.
- **Builder cache:** local/shared/remote cache, cache exports, cache mounts và intermediate stages.
- **Build logs/artifact:** shell debug/tracing, package-manager output, CI artifacts, pipeline summary và build provenance.
- **Runtime/deployment:** environment của container, Pod spec, Secret volume, logs, crash dumps, metrics/traces.
- **Registry và máy đích:** image đã push/mirror/cached, bản backup, scanner copies, tar export.

**Không có một công cụ đơn lẻ** quét chắc chắn hết mọi bề mặt. Kiểm toán cần kết hợp policy build, scanner, kiểm tra artifacts và kiểm soát quyền truy cập dữ liệu.

## 5. `ARG` không phải kho secret

### 5.1. `ARG` dùng làm gì?

`ARG` khai báo biến phục vụ quá trình build; ví dụ:

~~~dockerfile
ARG TARGETOS
ARG TARGETARCH
ARG APP_VERSION
RUN echo "Building version: $APP_VERSION"
~~~

`ARG` có scope và lifetime theo Dockerfile stage/build. Một số `ARG` có thể không xuất hiện trong `ENV` cuối cùng, nhưng **đừng suy ra giá trị của nó được giữ bí mật**. Người có quyền xem build logs, history, provenance hoặc builder metadata tùy cách build có thể thu được giá trị.

### 5.2. Mẫu sai với token

~~~dockerfile
# KHÔNG AN TOÀN.
ARG PRIVATE_TOKEN
RUN git clone "https://token:$PRIVATE_TOKEN@git.example.invalid/team/private.git"
~~~

Rủi ro:

- Token có thể nằm trong **command/process arguments**, shell traces, Git logs, URL của remote hoặc history.
- Không nên nhúng token vào URL; credential có thể bị lưu dưới dạng remote URL hoặc báo lỗi.
- Dùng `ARG` để truyền credential không cung cấp cơ chế mount tạm riêng cho secret.

### 5.3. Dùng `ARG` cho dữ liệu không bí mật

~~~dockerfile
ARG APP_VERSION
ARG SOURCE_REVISION
LABEL org.opencontainers.image.version="${APP_VERSION}" \
      org.opencontainers.image.revision="${SOURCE_REVISION}"
~~~

Version/revision có thể được ghi vào metadata để truy vết, **nhưng những trường này vẫn là claims cần đối chiếu provenance**. Không đặt token trong build arg kể cả nếu `ARG` không được dùng trực tiếp trong `RUN`.

### 5.4. Tự hỏi trước khi thêm `--build-arg`

| Câu hỏi | Cách quyết định |
|---|---|
| Giá trị có phải secret không? | Nếu có, **không dùng `ARG`** |
| Giá trị cần cho build hay runtime? | Runtime secret nên cấp khi chạy |
| Có thể biểu diễn bằng public version/digest không? | Dùng `ARG` non-secret, verify input |
| Có nguy cơ xuất hiện trong provenance/history? | Coi `ARG` là có thể quan sát |
| Secret có thể thay bằng identity hoặc short-lived token? | Ưu tiên giới hạn quyền và thời gian |

## 6. `ENV` giữ giá trị trong image configuration

### 6.1. Cấu hình tiện dụng nhưng không bí mật

~~~dockerfile
# Phù hợp với dữ liệu không bí mật.
ENV NODE_ENV=production
ENV APP_PORT=8080
~~~

`ENV` đặt biến môi trường cho các instruction phía sau và thường tồn tại trong **image configuration** của image được phát hành. Người có quyền inspect/pull image có thể xem nhiều thông tin cấu hình này. Khi container chạy, process/environment còn có những đường quan sát tùy quyền OS/runtime.

### 6.2. Mẫu sai

~~~dockerfile
# KHÔNG AN TOÀN: giá trị sẽ thành một phần image metadata.
ENV DATABASE_PASSWORD="replace-with-real-secret"
ENV PAYMENT_API_TOKEN="replace-with-real-token"
~~~

Không sửa bằng:

~~~dockerfile
# VẪN KHÔNG AN TOÀN: chuyển từ ARG sang ENV không làm nó bí mật.
ARG TOKEN
ENV PAYMENT_API_TOKEN=$TOKEN
~~~

Trong trường hợp này, token có thể nằm trong image config và metadata. Kể cả khi trong một stage sau bạn ghi `ENV PAYMENT_API_TOKEN=`, vẫn cần phân tích **lịch sử metadata/layers và builder/cache** của các stage liên quan.

### 6.3. Runtime environment variables cũng không phải tuyệt đối bí mật

Truyền một secret qua env **lúc container chạy** khác với bake vào Dockerfile: nó không nhất thiết nằm trong image artifact. Tuy nhiên, env có thể xuất hiện trong process environment, runtime inspect, debug output, crash reporting hoặc qua quyền Kubernetes/CRI.

Với secret thật, ưu tiên phương án runtime secret/identity phù hợp:

- Secrets manager hoặc workload identity khi dịch vụ hỗ trợ.
- Secret được mount dưới dạng file/volume có phân quyền, thay vì thông tin trong image.
- Biến môi trường chỉ khi ứng dụng bắt buộc cần, kèm kiểm soát quyền đọc Pod/container metadata và rotation.

**Kubernetes Secret không tự được mã hóa an toàn chỉ vì manifest dùng base64.** Cần RBAC, encryption at rest khi được tổ chức yêu cầu, hạn chế read/exec, phân quyền node và lifecycle secret.

## 7. `RUN` với chuỗi bí mật inline: rò rỉ vào history và logs

### 7.1. Các anti-pattern cần loại bỏ

~~~dockerfile
# KHÔNG AN TOÀN: secret được nhúng trực tiếp trong Dockerfile.
RUN curl -H "Authorization: Bearer hard-coded-token" \
    https://packages.example.invalid/private/archive.tgz \
    -o /tmp/archive.tgz

# KHÔNG AN TOÀN: token đi qua ARG và shell command.
ARG REPO_TOKEN
RUN curl -H "Authorization: Bearer $REPO_TOKEN" \
    https://packages.example.invalid/private/archive.tgz \
    -o /tmp/archive.tgz

# KHÔNG AN TOÀN: viết credential vào file thuộc image layer.
RUN printf '%s\n' 'password=hard-coded-password' > /root/.config/auth
~~~

Vấn đề có thể gồm:

- Secret tồn tại trong Dockerfile/source hoặc source review history.
- Command có thể hiện ở build history, logs hoặc provenance tùy builder.
- Khi shell mở rộng token, giá trị có thể xuất hiện trong process arguments của chương trình con.
- HTTP client, package manager hoặc script có thể ghi credential vào file cấu hình, logs hoặc cache.
- Token có thể bị gửi tới endpoint khác nếu URL bị thay đổi hoặc không xác minh TLS.

**Không giải quyết bằng cách che output** (ví dụ redirect toàn bộ stderr) rồi cho rằng secret an toàn. Độ tin cậy phụ thuộc cách **cung cấp, sử dụng và thu hồi credential**, không phải chỉ đầu ra trông sạch.

### 7.2. Shell tracing là một rủi ro

Trong CI, tùy shell/tool, `set -x` hoặc chế độ debug có thể in lệnh sau khi mở rộng biến. Một số CI platform che những giá trị secret đã biết, nhưng masking có giới hạn với encoding, substring, biến đổi định dạng, output từ công cụ và hành vi bất thường.

Hạn chế debug output khi dùng credential, dùng redaction phù hợp, kiểm soát quyền đọc logs và **không phụ thuộc masking làm lớp bảo vệ duy nhất**.

## 8. Xóa file sau khi `COPY` không xóa layer cũ

### 8.1. Sai lầm phổ biến

~~~dockerfile
# KHÔNG AN TOÀN.
FROM alpine:3.21
COPY .env /tmp/.env
RUN ./configure-private.sh /tmp/.env
RUN rm -f /tmp/.env
~~~

`COPY` tạo một filesystem diff trong layer; `RUN rm` ở layer sau đánh dấu file bị loại khỏi filesystem hợp nhất nhưng không nhất thiết loại bytes của **layer trước** trong image/blob được phân phối.

Tương tự:

~~~dockerfile
# KHÔNG AN TOÀN.
COPY id_ed25519 /root/.ssh/id_ed25519
RUN git clone git@example.invalid:team/private.git /src/private
RUN rm -f /root/.ssh/id_ed25519
~~~

**Không bao giờ copy SSH private key thật** vào build stage được chia sẻ, image layer hoặc registry chỉ để clone source.

### 8.2. Dọn trong cùng `RUN` có tốt hơn không?

Nếu secret xuất hiện trong **một file tạm tạo và xóa trong cùng `RUN`**, có thể tránh lưu file đó trong final filesystem diff của instruction ấy trong một số tình huống, nhưng vẫn tồn tại rủi ro ở **command/history, logs, cache mounts, failure artifacts, process args và công cụ build**. Đây **không phải thay thế** cho BuildKit secret mount.

Thay vì cố bảo đảm “xóa thật sạch”, hãy thiết kế để **secret chưa từng được đưa vào image filesystem layer**.

### 8.3. Multi-stage build không xóa mọi rủi ro

Multi-stage giúp builder tools và một số intermediate files không nằm trong **final runtime image** nếu chỉ copy output cần thiết. Tuy vậy:

- Build cache có thể giữ intermediate layers/stages.
- Build logs/attestations có thể chứa claims hoặc dữ liệu nhạy cảm nếu truyền sai.
- Artifact được `COPY --from=build` có thể **mang theo secret** nếu tool ghi token vào output.
- Người có quyền truy cập build cache/runner có thể xem dữ liệu trong intermediate stage tùy hệ thống.

**Không coi việc chuyển `ARG TOKEN` sang builder stage là bản vá đủ.** Hãy dùng secret mount, hạn chế output và kiểm tra final artifact/CI caches.

## 9. BuildKit secret mount: chọn kênh cấp secret đúng

### 9.1. Nguyên tắc

BuildKit hỗ trợ:

~~~dockerfile
RUN --mount=type=secret,id=repo_credential,required=true \
    ./fetch-dependency.sh /run/secrets/repo_credential
~~~

Theo cơ chế này, build client cung cấp secret theo ID; BuildKit đưa secret vào **mount tạm cho đúng `RUN`**. Theo mặc định, nếu không chỉ định target, secret được đọc tại `/run/secrets/<id>`. Nó **không được tự động ghi vào image layer** chỉ vì đã mount; giá trị secret cũng không được dùng làm yếu tố cache key mặc định.

Những điều kiện phải ghi rõ:

1. **Secret phải có thực** khi build, dùng `required=true` để fail rõ nếu thiếu.
2. Process ở bước `RUN` có quyền đọc đúng mount target, không đòi quyền root ngoài nhu cầu.
3. Build command **không copy/in/nhúng token vào artifact hoặc log**.
4. Lệnh truy cập endpoint tin cậy, xác minh TLS/SSH host key và package integrity.
5. Secret chỉ có scope/read access và thời gian tồn tại đủ cho tác vụ.
6. Sau build, scanner/reviewer kiểm tra final image và các artifact được xuất.

**Secret mount không phải sandbox cho mã build độc hại.** Lệnh `RUN` đang đọc secret có thể cố ý gửi nó qua mạng hoặc ghi vào layer; chỉ cấp credential cho pipeline và dependency/tooling đáng tin.

### 9.2. Hai cách đưa secret từ build client

Ví dụ với một file credential đã được tạo/provision trên runner bằng kênh được phép:

~~~bash
# File credential tồn tại trước build; không commit hoặc in nội dung.
docker buildx build \
  --secret id=repo_credential,src=/path/to/secure/credential-file \
  --tag orders-api:lab .
~~~

Nếu CI cung cấp token qua một biến môi trường có kiểm soát:

~~~bash
# REPO_TOKEN đã được CI cấp, không echo hoặc ghi vào build logs.
docker buildx build \
  --secret id=repo_credential,env=REPO_TOKEN \
  --tag orders-api:lab .
~~~

`/path/to/secure/credential-file` là placeholder, không tự tạo hoặc yêu cầu copy một file production. Tùy Docker/Buildx version, `--secret` hỗ trợ phân biệt `type=file`/`type=env` và các trường `src`/`env`. Cần theo tài liệu phiên bản thực tế và xác nhận secret **không nằm trong build command arguments dưới dạng giá trị**, chỉ nằm trong nguồn secret được truy cập theo ID.

### 9.3. Đường mount và vòng đời

~~~dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.21 AS build
WORKDIR /work
COPY ./scripts/fetch-dependency.sh ./fetch-dependency.sh
RUN --mount=type=secret,id=repo_credential,target=/run/secrets/repo_credential,required=true \
    ./fetch-dependency.sh /run/secrets/repo_credential
~~~

Đây là ví dụ cú pháp **phụ thuộc script giả định**. Script phải kiểm soát destination output, không in credential, không đưa nó vào URL/config được ghi ra layer và phải xác minh endpoint/artifact. Đường mount chỉ sẵn trong `RUN`; instruction khác không mặc định có secret. Nếu script tạo file chứa credential, file ấy **vẫn có thể được commit vào layer**.

### 9.4. Secret mount không mặc nhiên vô hiệu hóa cache

BuildKit thường **không dùng nội dung secret làm cache key**. Đổi token nhưng giữ Dockerfile/source inputs có thể khiến layer được dùng lại từ cache mà không thực thi lại lệnh đọc secret. Điều này đúng khi bí mật chỉ là **phương tiện xác thực** và content dependency được khóa bằng digest/lockfile; nhưng có thể bất ngờ nếu output thay đổi theo account hoặc repository ACL.

Các cách kiểm soát:

- Dùng lockfile/digest có thể verify cho artifact được tải.
- Tách credential identity khỏi lựa chọn nội dung.
- Khi thực sự cần chạy lại bước, sử dụng cơ chế cache invalidation được builder/version hỗ trợ **không đưa secret vào cache key/log**.
- Không giả định rotation credential tự khiến mọi dependent layer rebuild.

## 10. Ví dụ npm: private registry mà không bake `.npmrc`

### 10.1. Anti-pattern

~~~dockerfile
# KHÔNG AN TOÀN.
ARG NPM_TOKEN
RUN echo "//registry.example.invalid/:_authToken=$NPM_TOKEN" > /root/.npmrc
RUN npm ci
RUN rm -f /root/.npmrc
~~~

Token bị chuyển qua `ARG` và file được ghi vào một filesystem layer. Xóa ở layer khác không bảo đảm loại khỏi image/blob/cache.

### 10.2. Cách dùng secret mount

Trên CI runner, một file `npmrc` chứa registry credentials được cấp tạm thời theo chính sách. Dockerfile:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM node:22-bookworm-slim AS build
WORKDIR /src
COPY package.json package-lock.json ./

# .npmrc chứa credential chỉ được mount cho lệnh cài dependencies.
RUN --mount=type=secret,id=npmrc,target=/root/.npmrc,required=true \
    npm ci

COPY ./src ./src
COPY ./tsconfig.json ./tsconfig.json
RUN npm run build
RUN npm prune --omit=dev

FROM node:22-bookworm-slim AS runtime
ENV NODE_ENV=production
WORKDIR /app
COPY --from=build /src/package.json ./package.json
COPY --from=build /src/node_modules ./node_modules
COPY --from=build /src/dist ./dist
USER 10001:10001
EXPOSE 8080
CMD ["node", "dist/server.js"]
~~~

Build client:

~~~bash
# Chỉ chạy trên runner đã được phép, file npmrc được tạo qua secret store.
docker buildx build \
  --secret id=npmrc,src=/path/to/temporary/npmrc \
  --tag orders-api:lab .
~~~

**Điều kiện của ví dụ:**

- `package.json`, `package-lock.json`, `src`, `tsconfig.json` tồn tại; build script tạo `dist/server.js`.
- Dùng phiên bản Node/base được tổ chức hỗ trợ, pin digest và scan image; tag trên chỉ minh họa.
- `npm ci` có thể chạy lifecycle install scripts; các script của dependency có quyền truy cập secret mount trong **cùng `RUN`**. Phải tin nguồn dependency, cân nhắc kiểm soát scripts theo nhu cầu và kiểm toán supply chain.
- NPM có thể ghi metadata/cache/log hoặc artifacts chứa credential nếu công cụ/script sai; kiểm tra output và không sao chép `.npmrc` vào final image.
- Nếu `npm prune` hoặc `COPY` mang file sinh ra có token vào final, secret mount **không giải quyết được**. Kiểm tra `node_modules`/`dist` và các package scripts.
- Image final có thể thiếu native runtime libraries hoặc quyền ghi volume; kiểm thử ứng dụng non-root trên final image thực.
- Đảm bảo CI secret file không nằm trong build context và không bị export thành artifact.

### 10.3. Không copy toàn bộ home directory

Không dùng `COPY /root/.npm /app/.npm` hoặc `COPY --from=build /root /root` để “tiết kiệm thời gian”. Home directory của builder có thể chứa npm cache, credentials, SSH data và tool config. Chỉ copy allowlisted runtime artifacts và quét những gì thực sự chuyển sang final.

## 11. Ví dụ pip/Python: private index qua secret file

### 11.1. Anti-pattern

~~~dockerfile
# KHÔNG AN TOÀN.
ARG PIP_INDEX_URL
RUN pip install --index-url "$PIP_INDEX_URL" -r requirements.txt
~~~

Nếu `PIP_INDEX_URL` chứa username/password/token, nó là **secret**, có thể xuất hiện ở build arg, logs, process argv hoặc cấu hình pip. Không đưa credential vào URL/build args rồi tin rằng HTTPS sẽ che khỏi local metadata.

### 11.2. Cài bằng pip.conf được mount tạm

~~~dockerfile
# syntax=docker/dockerfile:1
FROM python:3.13-slim-bookworm AS wheels
WORKDIR /build
COPY requirements.txt .
RUN --mount=type=secret,id=pipconf,target=/etc/pip.conf,required=true \
    python -m pip wheel --no-cache-dir \
      --wheel-dir /wheels -r requirements.txt

FROM python:3.13-slim-bookworm AS runtime
WORKDIR /app
COPY requirements.txt .
# Bind-mount wheels của stage trước chỉ cho RUN, không lưu wheel cache
# thành một layer riêng rồi xóa ở layer tiếp theo.
RUN --mount=type=bind,from=wheels,source=/wheels,target=/wheels,ro \
    python -m pip install --no-index --no-cache-dir \
      --find-links=/wheels -r requirements.txt
COPY ./app ./app
USER 10001:10001
CMD ["python", "-m", "app"]
~~~

Lệnh build:

~~~bash
docker buildx build \
  --secret id=pipconf,src=/path/to/temporary/pip.conf \
  --tag python-app:lab .
~~~

**Giải thích và giới hạn:**

- Builder có quyền đọc file cấu hình index riêng ở `/etc/pip.conf` trong đúng `RUN`. Không đưa credential vào `ARG` hay URL hiển thị.
- Các lệnh pip/script do dependencies cung cấp vẫn có thể đọc secret trong bước ấy; cần đánh giá nguồn packages, hashes/lockfile và install-time code.
- Dữ liệu wheel đầu ra **không được chứa credential**. Quét artifact và bảo vệ cache của CI.
- Wheels native phải tương thích phiên bản Python, platform, ABI/glibc và runtime libraries ở final image.
- BuildKit bind mount yêu cầu Dockerfile frontend/BuildKit phù hợp; tùy phiên bản có thể cần cách tổ chức stage khác nhưng không được tạo/lưu bí mật trong layers.
- Cần có `requirements.txt` được kiểm soát và module `app`. Với production, khóa dependency và hash/integrity theo khả năng công cụ.

### 11.3. Không trộn runtime secret với dependency auth

Token vào private package index chỉ cần ở bước tải dependency, **không nên tồn tại khi Python app chạy**. Nếu ứng dụng cần database password ở runtime, hãy cấp qua secret manager/mounted Secret riêng, không đưa mật khẩu đó vào pip configuration hoặc image.

## 12. Git/SSH: chuyển quyền truy cập qua agent thay vì copy private key

### 12.1. Mẫu sai

~~~dockerfile
# KHÔNG AN TOÀN.
COPY id_ed25519 /root/.ssh/id_ed25519
RUN git clone git@git.example.invalid:team/private-lib.git /work/private-lib
RUN rm -f /root/.ssh/id_ed25519
~~~

Private key có thể tồn tại trong layer cũ và build context. Không gửi private key bằng `ARG` hoặc biến `SSH_PRIVATE_KEY` rồi ghi ra file trong `RUN`.

### 12.2. BuildKit SSH mount

Dockerfile:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.21 AS fetch
RUN apk add --no-cache git openssh-client
WORKDIR /work

# SSH host key phải được pin/verify bằng chính sách tổ chức trước đó.
COPY ./trusted-ssh-known-hosts /etc/ssh/ssh_known_hosts
RUN --mount=type=ssh,id=default,required=true \
    git clone git@git.example.invalid:team/private-lib.git ./private-lib
~~~

Build client trên CI runner có SSH agent đã được cấp quyền:

~~~bash
docker buildx build --ssh default --tag private-build:lab .
~~~

**Tác dụng:** BuildKit chuyển tiếp quyền tương tác với SSH agent/socket được hỗ trợ cho đúng bước `RUN`, không yêu cầu copy private key vào image layer. Điều đó **không cho phép bỏ qua kiểm soát**:

- Identity/key của agent chỉ nên có quyền đọc đúng repository, thời gian ngắn.
- File `trusted-ssh-known-hosts` phải được cung cấp và xác minh trước; không tự lấy host key qua một kết nối chưa xác thực rồi tin ngay.
- Không dùng `StrictHostKeyChecking=no` hoặc tắt xác minh danh tính Git server để chữa lỗi.
- `git clone` lấy source không tin cậy vẫn có thể có build scripts gây hại; kiểm tra commit/tag và dependency integrity.
- Không sao chép `.git`/Git config chứa thông tin nhạy cảm vào runtime image.
- SSH agent forwarding vẫn cho phép process được cấp quyền **yêu cầu agent thực hiện các thao tác ký/xác thực** trong phạm vi key, nên cần cô lập builder và không chạy mã untrusted cùng lúc.

### 12.3. Khi không cần SSH agent

Đối với public repository hoặc dependency có bản phát hành được ký/digest pin, ưu tiên tải artifact công khai và kiểm tra integrity. Với private repository, nếu hệ thống hỗ trợ short-lived repository access token qua kênh secret thích hợp, lựa chọn phương thức phù hợp với threat model. Không biến mọi tác vụ thành `git clone` runtime chỉ để tránh xây image.

## 13. `.dockerignore`, build context và phạm vi `COPY`

### 13.1. Tại sao build context nguy hiểm?

Khi build từ một thư mục, công cụ builder nhận **build context** theo cơ chế và file ignore được cấu hình. Với Dockerfile:

~~~dockerfile
# KHÔNG NÊN DÙNG nếu context chưa được quản lý.
COPY . /app
~~~

Context có thể vô tình bao gồm:

- `.env` hoặc `.env.production` chứa database/API token.
- `.npmrc`, `pip.conf`, `settings.xml`, `gradle.properties` chứa repository credentials.
- `.aws/credentials`, `.docker/config.json`, kubeconfig, SSH private key.
- `.git` history, Git remote URL hoặc files từng chứa secret.
- Log/test artifacts, cache, backup và file tạm của developer.
- Generated output chứa key/credential, mặc dù source ban đầu không có.

`COPY .` làm việc sao chép vào image rất rộng, vượt ngoài nhu cầu của runtime. Một file bị loại khỏi final runtime stage nhưng nằm trong builder stage vẫn có thể lưu ở build cache/intermediate artifacts.

### 13.2. `.dockerignore` nên mặc định loại các đường nhạy cảm

Ví dụ tham khảo, cần điều chỉnh theo repository:

~~~dockerignore
.git
.env
.env.*
**/.env
**/.env.*
.aws
.ssh
id_rsa
id_ed25519
*.pem
*.key
*.p12
*.pfx
.npmrc
**/.npmrc
pip.conf
**/pip.conf
kubeconfig
**/kubeconfig
.docker/config.json
test-results
coverage
*.log
tmp
~~~

Lưu ý:

1. `.dockerignore` chỉ là **giảm dữ liệu context**, không phải cơ chế tạo kho secret. Pattern/đường dẫn có semantics phụ thuộc công cụ, Dockerfile-specific ignore files và loại build context; cần kiểm thử.
2. Không đưa thực tế một file private key vào repository rồi nghĩ rằng ignore làm nó an toàn: phải xóa khỏi history theo playbook và rotate key nếu có nguy cơ lộ.
3. File public certificate hoặc lockfile có thể cần cho build; không áp quy tắc quá rộng khiến build sai mà không điều tra.
4. Khi dùng remote Git/URL/additional contexts, phải đánh giá cách builder lấy context và credential cho từng nguồn.
5. **Allowlist `COPY`** thường an toàn hơn chỉ dựa vào blacklist.

### 13.3. Ưu tiên sao chép từng phần

~~~dockerfile
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci --omit=dev
COPY ./src ./src
COPY ./public ./public
~~~

Đoạn trên chỉ minh họa phạm vi `COPY`; nếu dependencies cần private registry, phải bổ sung **secret mount** cho chính lệnh `npm ci`. Không chạy đoạn này với private credentials mà quên mount. Với project khác, liệt kê đúng source/build artifacts cần thiết, không mặc định mọi `public` là công khai an toàn.

## 14. Build cache và cache export: vòng đời lâu hơn một lệnh build

### 14.1. Những nơi cache có thể tồn tại

| Loại | Vai trò | Rủi ro nếu build từng ghi secret |
|---|---|---|
| Local builder cache | Tái dùng intermediate layers và kết quả `RUN` | Có thể giữ layer/file từng chứa credential |
| CI runner filesystem | Workspace, home, credential file tạm | Có thể bị job kế tiếp đọc khi cùng principal |
| Shared/remote cache | Tăng tốc giữa runner/build | Đẩy artifact trung gian cho người có quyền đọc cache |
| Registry cache | Cache metadata/layers được publish qua backend hỗ trợ | Có thể chứa intermediate content nếu build sai |
| Cache mount của package manager | Giữ downloaded packages/config | Tool có thể ghi access metadata/credentials |
| Build logs/artifacts | Phục vụ debug/audit | Một dòng log có thể lộ token dù image sạch |

**Không khẳng định** mọi Docker build đều export toàn bộ intermediate layers; điều này phụ thuộc BuildKit, exporter, cache mode và cấu hình. Tuy nhiên, khi secret từng bị bake vào layer, phải **kiểm kê các nơi có thể tồn tại** thay vì chỉ xóa final tag.

### 14.2. `--mount=type=cache` không thay `type=secret`

~~~dockerfile
# Cấu hình package cache có thể tái dùng giữa build.
RUN --mount=type=cache,target=/root/.cache/pip \
    python -m pip wheel -r requirements.txt -w /wheels
~~~

Cache mount phục vụ **hiệu năng** và có thể giữ output qua build; nó không phải kênh cấp credential an toàn. Nếu package manager ghi token vào cache, cache cũng trở thành nguồn lộ dữ liệu. Khi dùng cả cache và secret:

- Secret phải ở **mount riêng kiểu secret**.
- Cache content và permission phải được đánh giá, đặc biệt trên shared builder.
- Không export credential vào artifact; dùng integrity check cho package.
- Đối với multi-tenant/untrusted builds, ưu tiên tách builder/cache theo trust boundary.

### 14.3. Xử lý cache khi credential bị lộ

Sau khi phát hiện secret đã ghi vào layer:

1. **Thu hồi/rotate credential trước**, không coi cache prune là biện pháp ngăn lạm dụng tức thời.
2. Xác định builder, cache exporter, registry repositories và CI artifact có thể chứa dữ liệu.
3. Tạm ngừng chia sẻ cache bị nghi nhiễm, bảo toàn bằng chứng cần thiết.
4. Làm sạch theo quy trình của từng backend sau khi có kế hoạch rollback/retention.
5. Rebuild artifact sạch và verify digest mới, đảm bảo signer/SBOM/provenance mới.

Không chạy `docker builder prune -a` hoặc `docker system prune -a --volumes` trên host production/shared runner mà không có phê duyệt: có thể làm mất dữ liệu và phá workload hoặc khả năng rollback.

## 15. Build provenance, image history và logs: thông tin còn sống lâu

### 15.1. Lý do build args và history phải được xem như công khai

Docker/BuildKit có thể ghi Dockerfile commands, build options, material metadata hoặc attestations tùy phiên bản và cấu hình. Những dữ liệu này hữu ích cho audit nguồn gốc, nhưng trở thành bề mặt lộ credential nếu truyền secret qua `ARG`/`ENV`/inline shell.

**Không suy ra** rằng secret chắc chắn luôn xuất hiện trong mọi history/provenance field của mọi builder. Quy tắc đúng hơn là: **có những cơ chế có thể ghi lại giá trị ấy, nên không đưa secret vào các trường không được thiết kế làm secret**.

### 15.2. Lệnh đọc thông tin image (cẩn trọng với output)

Trên VM lab có image giả đã kiểm soát:

~~~bash
# Thay <image-lab> bằng image được phép xem.
docker image inspect <image-lab> \
  --format '{{json .Config.Env}}'

docker image inspect <image-lab> \
  --format '{{json .Config.Labels}}'

docker history --no-trunc <image-lab>
~~~

**Cảnh báo:** Output của inspect/history có thể hiển thị chính bí mật đang điều tra. Không copy/paste vào chat, ticket, terminal recording hay CI log công khai. Khi báo cáo, chỉ nêu **trường, loại rò rỉ, vị trí bằng chứng và fingerprint đã được xử lý phù hợp**, không đăng token thật.

### 15.3. Đọc build logs và attestations

Để kiểm tra:

- Cấu hình verbosity/tracing có in giá trị biến môi trường/command không?
- Package manager có in URL có credential hay nội dung file auth không?
- CI có masking thực, nhưng còn lộ qua encoded/partial/chunked output không?
- Attestation/provenance có lưu tham số build hoặc nguồn mà không được redacted không?
- Artifact có được export cùng logs/tar/cache không, quyền đọc và thời hạn lưu là gì?

Đừng giải quyết bằng cách tắt hết provenance/SBOM và logs — như vậy mất khả năng truy vết. Hãy **loại secret khỏi luồng metadata ngay từ thiết kế** và giữ logs có redaction, retention đúng.

## 16. Bảo vệ CI runner: secret mount chỉ mạnh bằng môi trường cấp secret

### 16.1. Những ranh giới tin cậy cần xét

| Thành phần | Câu hỏi review | Hướng bảo vệ |
|---|---|---|
| Repository/PR | Ai được sửa Dockerfile/CI workflow? | Protected branches, code review, release job riêng |
| Runner | Job tin cậy và không tin cậy có chia sẻ user/host? | Ephemeral/isolated runners, workload identity |
| Builder daemon | BuildKit/socket được cấp quyền gì? | Giới hạn owner/socket, không chia sẻ rootful daemon tùy tiện |
| Secrets source | Token ai cấp, scope và TTL thế nào? | Short-lived token, repo/package read-only, dynamic credentials |
| Package registry | Có verify TLS, tên gói, hash/digest không? | Trusted index, lockfile, signature/checksum theo policy |
| Cache | Shared cho những project/tenant nào? | Tách cache theo trust boundary, audit exporter |
| Network | Build command có thể gửi secret đi đâu? | Egress policy/proxy, dependency allowlist khi phù hợp |
| Logging | Ai xem logs/artifacts/provenance? | Redaction, ACL, retention |
| Signing/push | Credential để ký/push có hiện diện trong `RUN`? | Giữ ngoài Docker build; release job có quyền riêng |

### 16.2. Untrusted pull requests không được tự nhận credential

Nếu người gửi PR có thể sửa Dockerfile và pipeline vẫn cấp private registry token, họ có thể thêm một `RUN` đọc BuildKit secret mount rồi gửi nội dung tới endpoint ngoài. **Mount tạm không ngăn hành vi cố ý của mã build có quyền đọc secret**.

Giải pháp thiết kế:

1. PR/untrusted build **không nhận secret** hoặc nhận credential giả/được scope theo sandbox.
2. Chỉ workflow từ protected ref sau review mới được quyền gọi secrets/release builder.
3. Pipeline release không dùng Dockerfile tùy ý từ PR chưa review với production signing/push credentials.
4. Mã chạy lúc `npm ci`, `pip install` và các install scripts phải được đánh giá như **code execution trong bước được cấp secret**.
5. Egress của builder và quyền đọc cache/artifact phải phù hợp threat model.

### 16.3. Ưu tiên identity ngắn hạn

Khi nền tảng hỗ trợ, CI có thể xác thực tới artifact registry bằng identity/federation hoặc token ngắn hạn thay vì giữ password dài hạn. Dù vậy, identity token vẫn là **secret trong thời gian hiệu lực**; không đưa vào Dockerfile, history hoặc URL. Scope chỉ nên đủ đọc đúng package hoặc thực hiện đúng thao tác push/sign được phép.

### 16.4. Không mount Docker socket vào build container thường

Socket của Docker daemon, đặc biệt rootful daemon, là API đặc quyền cao. Việc đưa socket vào một container chạy mã không tin cậy có thể cho phép thao tác image/volume/host tùy quyền daemon. **Rootless daemon socket cũng cần bảo vệ** vì actor có quyền socket có thể thao tác trong phạm vi tài khoản host quản lý daemon.

Sử dụng builder architecture/capability được tổ chức duyệt, tách quyền build và release, không mở socket permission đại trà để “giúp CI chạy”.

## 17. Secret runtime: đừng giải quyết vấn đề build bằng cách bake vào image

### 17.1. Ví dụ ứng dụng cần database credential khi chạy

Nếu `orders-api` chỉ cần mật khẩu database sau khi container khởi chạy, Dockerfile nên **không có** `ARG DATABASE_PASSWORD` hay `ENV DATABASE_PASSWORD` với giá trị thật.

~~~dockerfile
# Runtime image không mang credential database.
FROM gcr.io/distroless/static-debian12:nonroot
COPY --chown=0:0 ./dist/orders-api /orders-api
USER 65532:65532
ENTRYPOINT ["/orders-api"]
~~~

Khi deploy trên Kubernetes, có thể mount một Secret đã được provision theo chính sách:

~~~yaml
# Trích đoạn Pod spec: Secret đã tồn tại, không đưa giá trị vào YAML này.
spec:
  automountServiceAccountToken: false
  containers:
    - name: app
      image: registry.example.invalid/team/orders-api@sha256:<digest-da-duyet>
      volumeMounts:
        - name: db-credential
          mountPath: /run/secrets/orders
          readOnly: true
  volumes:
    - name: db-credential
      secret:
        secretName: orders-api-db
~~~

Đây chỉ là **trích đoạn minh họa**, không phải manifest áp dụng độc lập. Cần kiểm tra secret tồn tại, RBAC/namespace, quyền đọc file với **UID/GID non-root**, mount paths, rotation và cách ứng dụng đọc credential. Trường `automountServiceAccountToken: false` phù hợp khi app không cần gọi Kubernetes API; nếu cần, dùng ServiceAccount/RBAC scope tối thiểu.

### 17.2. Mounted secret không phải phép màu

Một process có quyền đọc Secret file có thể đọc và gửi nó đi nếu bị chiếm. Cần:

- Kiểm soát identity/service account, RBAC và Pod/container permissions.
- Ngăn secrets bị in vào logs/traces hoặc exception.
- Xử lý rotation (app reload/restart theo cơ chế phù hợp).
- Giới hạn network egress và quyền bên ngoài.
- Dùng secret manager / workload identity nếu đáp ứng kiến trúc.

**Không đưa secret runtime vào Docker image** chỉ để đơn giản hóa deploy; như vậy mỗi môi trường phải chia sẻ/đóng băng cùng credential và làm khó rotation.

### 17.3. ENV runtime có trường hợp hợp lệ, nhưng cần đánh giá

Một số phần mềm chỉ chấp nhận secret qua environment variable. Khi không thể thay giao diện ứng dụng, có thể cấp từ runtime secret theo policy nhưng phải hiểu ai có quyền inspect process/Pod metadata, đọc env trong runtime hoặc logs. **Chuyển từ image ENV sang runtime env** thường tránh lưu secret trong image artifact, nhưng chưa tạo bảo mật tuyệt đối. Không coi base64 của Kubernetes Secret là mã hóa đủ.

## 18. Build checks, scan và cách xác minh an toàn

### 18.1. Kiểm tra Dockerfile bằng linter/build checks

Một số Dockerfile/BuildKit versions có build checks như `SecretsUsedInArgOrEnv` nhằm cảnh báo các khóa `ARG`/`ENV` có tên gợi ý secret. Ví dụ cần được cảnh báo:

~~~dockerfile
ARG AWS_SECRET_ACCESS_KEY
ENV API_TOKEN="hard-coded-value"
~~~

Lưu ý:

- Check dựa vào heuristics/tên biến/cú pháp, có thể **false positive** hoặc **bỏ sót** tên biến vô hại che giấu secret.
- Không chỉ dựa vào linter, vì `COPY .`, script install, package manager và artifacts vẫn có thể ghi secret.
- Tùy phiên bản Docker/Buildx, có thể dùng `docker build --check .` hoặc linter được CI cài đặt; xác minh support trước khi gắn thành gate.
- Kết hợp secret scanning trên source, dependency lock, image/layers và CI artifacts theo quyền/retention phù hợp.

### 18.2. Thang xác minh ba lớp

| Lớp | Điều kiểm tra | Bằng chứng | Giới hạn |
|---|---|---|---|
| **Source/build config** | Không có credential trong Dockerfile, ARG, ENV, COPY, build args | Code review, Dockerfile checks, .dockerignore | Không thấy script runtime sẽ làm gì |
| **Artifact/build outputs** | Image config/history/layers, builder caches, logs, attestations không có secret | Scanner/reviewer xử lý output an toàn | Scanner có thể bỏ sót encoding/binary |
| **Runtime** | Secret được inject đúng identity, không nằm trong image, có rotation | K8s/CRI audit, secret-manager logs, runtime policy | Process bị chiếm vẫn có thể đọc secret được cấp |

Không in secret thật để chứng minh scanner tìm thấy; dùng **giá trị giả có prefix rõ** trong VM lab rồi xóa theo quy trình.

### 18.3. Kiểm tra layer history trước khi push

~~~bash
# Với artifact lab, output có thể nhạy cảm: chỉ đọc trong môi trường an toàn.
docker history --no-trunc <image-lab>
docker image inspect <image-lab> --format '{{json .Config.Env}}'
docker image inspect <image-lab> --format '{{json .Config.Labels}}'
~~~

Với các image được build bằng Docker BuildKit, cần kiểm tra thêm build attestations, exported cache, CI logs và filesystem content qua công cụ image scanner được duyệt. **Không đăng raw history/config nếu phát hiện credential.**

### 18.4. Quy tắc nghiệm thu

Không đánh dấu PASS chỉ vì token không xuất hiện trong output `docker history`: nó có thể vẫn ở layer blob, cache, source, artifact, log hoặc được mã hóa/biến đổi. Chỉ đánh dấu đạt khi **đường cấp secret dùng cơ chế đúng, build inputs được kiểm soát, artifact được scan/review, builder/CI tin cậy và credential được quản trị**.

## 19. Khi đã lộ secret: phản ứng theo vòng đời credential

### 19.1. Tình huống giả lập

~~~text
08:00 Developer commit Dockerfile có ARG PRIVATE_TOKEN.
08:05 CI build và push image digest A lên registry nội bộ.
08:10 CI log/history có dấu hiệu token xuất hiện.
08:30 Một runner khác pull digest A.
09:00 Nhóm Security phát hiện, source đã được sửa nhưng tag vẫn trỏ A.
~~~

**Không thể kết luận token đã an toàn chỉ vì source được sửa.** Digest A vẫn có thể nằm trong registry, node cache hoặc scanner copy; build history, CI logs, cache và git history cũng có thể chứa dữ liệu liên quan.

### 19.2. Thứ tự xử lý ưu tiên

1. **Phân loại credential:** Token nào, issuer, phạm vi quyền, thời hạn, hệ thống được phép, có đọc/ghi/xóa dữ liệu không?
2. **Thu hồi hoặc rotate ngay theo playbook**, ưu tiên làm mất giá trị credential bị lộ. Nếu là key dùng lâu dài, thay bằng identity/token ngắn hạn.
3. **Giới hạn việc tiếp tục phát tán:** Tạm dừng push/rollout image liên quan, gắn quarantine và kiểm soát ACL logs/cache/artifacts; tránh xóa bằng chứng điều tra.
4. **Điều tra đường lộ:** Source commit/history, Dockerfile, ARG/ENV/RUN, layer blobs, intermediate images, local/remote cache, CI logs, provenance, package manager config, registry mirrors.
5. **Tìm nơi tiếp xúc:** Ai có quyền pull image/cache/log và những node/workload nào đã nhận digest bị ảnh hưởng?
6. **Đánh giá khả năng lạm dụng:** Registry/cloud audit, access patterns, hoạt động lạ, dịch vụ/dữ liệu đã bị tác động; không suy đoán “chưa thấy log tức là chưa có truy cập”.
7. **Sửa tận gốc:** Đổi sang BuildKit secret/SSH mount hoặc CI identity, chỉnh `.dockerignore` và `COPY`, review mã build và bảo vệ workflow.
8. **Rebuild và phát hành digest mới:** Tạo SBOM, scan và provenance/chữ ký mới; verify artifact không còn secret theo các nguồn kiểm tra phù hợp.
9. **Quản trị retention:** Retire/quarantine digest cũ và dọn cache/artifacts theo policy sau khi bảo toàn chứng cứ, đánh giá phụ thuộc rollback.
10. **Hậu kiểm:** Bổ sung CI gates, alert, owner, kiểm tra rotation và diễn tập lại với dữ liệu giả.

### 19.3. Xóa image không thu hồi credential

**Đừng dùng** “xóa tag/digest khỏi registry” như biện pháp duy nhất. Người khác có thể đã pull bytes, sao chép cache hoặc lưu logs. Từ lúc secret bị lộ phải **giả định giá trị không còn đáng tin**, rotate/revoke theo phạm vi và đánh giá hoạt động bằng audit.

### 19.4. Khi dữ liệu lộ là khóa ký hoặc cloud credential

Mức ảnh hưởng có thể vượt một repository: người có khóa ký có thể tạo artifact trông hợp lệ; cloud key có thể truy cập dữ liệu ngoài CI. Playbook phải xét **key revocation/identity trust policy, các artifact đã ký trong khoảng nghi vấn, cloud API logs, blast radius và thông báo cần thiết**. Không tự xóa signing evidence hoặc bỏ qua phiên bản artifact đã phát hành.

## 20. Hai luồng xác thực dễ bị nhầm: Git context và `RUN`

### 20.1. Build context được lấy trước khi chạy Dockerfile

Khi Docker builder tải **remote Git context** cần auth, một số phiên bản BuildKit hỗ trợ pre-flight secrets như `GIT_AUTH_TOKEN` hoặc `GIT_AUTH_HEADER` để lấy source. Các secret này có vai trò **xác thực quá trình fetch context**, khác với secret mount được một lệnh `RUN` đọc.

Không mặc định token dùng để lấy Git context sẽ xuất hiện tại `/run/secrets/...` trong mọi lệnh `RUN`; cũng không dùng `ARG GIT_AUTH_TOKEN` để ép token vào Dockerfile.

### 20.2. Trước hay trong build?

| Nhu cầu | Thời điểm | Cơ chế định hướng | Kiểm soát cần có |
|---|---|---|---|
| Fetch remote Git context | Trước xử lý Dockerfile build steps | Builder-supported pre-flight Git auth secret | Source URL, protected revision, trust CI/remote builder |
| Git clone bên trong `RUN` | Trong một build step | SSH mount/agent hoặc secret mount phù hợp | Host key verify, access scope, cache và logs |
| Cài private npm/pip package trong `RUN` | Trong build step | Secret mount cho package manager config | Lock/hash, install scripts, không ghi token |
| Push image vào registry | Sau/tại output export | Registry auth của CI/build client | Push IAM riêng, chỉ release job |
| Ký image hoặc phát attestation | Giai đoạn release | CI signing identity riêng | Signer trust, subject digest |
| Đọc database password | Sau khi deploy | Runtime secrets/identity | RBAC, rotation, filesystem/network policy |

**Tránh cấp quá nhiều quyền:** Job chỉ cần pull private package thì không có lý do nhận token có quyền push/xóa registry hoặc quyền ký production image.

### 20.3. Remote builder là một phần threat model

Khi build chạy trên máy/cluster từ xa, secret có thể được truyền tới builder trong cơ chế được tool hỗ trợ. **Kênh truyền secret không làm một builder không đáng tin trở thành đáng tin**. Cần xác minh danh tính remote builder, ACL, audit, cơ chế cô lập tenant, phiên bản engine và khả năng export cache trước khi cấp credential.

## 21. Bài thực hành an toàn

Thực hành trên VM/lab hoặc CI sandbox riêng có Docker/BuildKit và **chỉ dùng token giả không có quyền truy cập thật**. Không in/copy real secret để minh họa; không xóa image/cache trên host production để tái hiện sự cố.

### Lab A — Phân loại ARG/ENV

Đọc Dockerfile:

~~~dockerfile
FROM alpine:3.21
ARG APP_VERSION
ARG REGISTRY_PASSWORD
ENV APP_PORT=8080
ENV PAYMENT_TOKEN="test-value"
LABEL org.opencontainers.image.version="${APP_VERSION}"
~~~

**Câu hỏi:**

1. Biến nào thích hợp làm `ARG`?
2. Những biến nào **không** được đưa vào `ARG`/`ENV` với credential thật?
3. `PAYMENT_TOKEN="test-value"` có phải token thật không? Vì sao vẫn nên tránh đặt một mẫu thiết kế credential như vậy?
4. Nếu token thực chỉ cần sau khi chạy container thì cấp thế nào?

**Đáp án:** `APP_VERSION` thường là metadata không bí mật; `APP_PORT` là config thông thường. `REGISTRY_PASSWORD` và `PAYMENT_TOKEN` thuộc lớp secret khi có giá trị thật: không bake vào image. Một giá trị giả không gây lộ quyền thật nhưng **truyền thông sai mô hình bảo mật** nếu copy sang production; nên chuyển runtime token sang secret manager/mount phù hợp.

### Lab B — Giải thích layer sau đã xóa mà secret vẫn có thể còn

~~~dockerfile
# VÍ DỤ SAI với file giả trong môi trường cô lập.
FROM alpine:3.21
COPY toy-credential.txt /tmp/credential.txt
RUN cat /tmp/credential.txt > /root/package-auth
RUN rm -f /tmp/credential.txt /root/package-auth
CMD ["true"]
~~~

**Yêu cầu:**

- Chỉ rõ layer nào có thể mang file credential.
- Vì sao `rm` ở layer sau không đủ?
- Image history, cache, exported artifacts, log còn có thể rủi ro gì?
- Thiết kế lại bằng `RUN --mount=type=secret` và xác nhận lệnh sử dụng không ghi token ra output.

**Gợi ý:** `COPY`/`RUN` tạo filesystem changes; layer trước có thể được phân phối/cache. Xóa ở bước sau chỉ ẩn file trong final merged filesystem. Dùng token giả không có quyền, không pull/đăng image này ngoài lab.

### Lab C — Sửa Dockerfile npm không an toàn

Đầu vào:

~~~dockerfile
ARG NPM_TOKEN
RUN echo "//registry.example.invalid/:_authToken=$NPM_TOKEN" > /root/.npmrc
RUN npm ci
RUN rm -f /root/.npmrc
~~~

**Đầu ra cần viết:**

1. Cấu trúc `RUN --mount=type=secret,id=npmrc,target=/root/.npmrc,required=true ...`.
2. Lệnh build client `--secret id=npmrc,src=<file-cua-CI>`.
3. Biện pháp không ghi `.npmrc` vào build context/copy artifact.
4. Cách kiểm tra lifecycle scripts và cache/logs.
5. Kiểm chứng final stage chỉ chứa runtime dependencies, không chứa file auth.

**Gợi ý:** Không chỉ chuyển `NPM_TOKEN` thành biến `ENV`; phải bỏ luồng token qua Dockerfile, dùng file tạm do CI cấp và kiểm tra package manager behavior.

### Lab D — Sửa pip với private index

Cho:

~~~dockerfile
ARG PIP_INDEX_URL
RUN pip install --index-url "$PIP_INDEX_URL" -r requirements.txt
~~~

**Câu hỏi:** Vì sao URL chứa mật khẩu/token là secret? Thay bằng mount file gì? Khi builder tạo wheel rồi chuyển sang final stage, còn điểm nào có thể làm lộ credential?

**Đáp án:** URL có thể nằm trong ARG/log/process arguments. Mount pip config tạm trong `RUN`, yêu cầu package hashes/lockfile và kiểm tra wheel/config/cache/log. Không copy toàn bộ home builder sang final. Nếu extension native cần thư viện, vẫn phải đảm bảo image final chạy đúng.

### Lab E — SSH key và host-key verification

Cho một nhóm dùng:

~~~dockerfile
COPY id_ed25519 /root/.ssh/id_ed25519
RUN GIT_SSH_COMMAND='ssh -o StrictHostKeyChecking=no' \
    git clone git@git.example.invalid:team/private.git /src/private
~~~

**Yêu cầu:** Xác định **hai sai lầm độc lập** và thiết kế thay thế.

**Đáp án:** (1) Copy private key vào layer; (2) bỏ xác thực host SSH. Dùng BuildKit SSH mount với agent/key scope tối thiểu, host key được pin/verify từ kênh tin cậy; xác minh revision/commit của source. Không in private key trong logs hoặc commit vào repo.

### Lab F — Kiểm tra giới hạn của secret mount

Một builder có:

~~~dockerfile
RUN --mount=type=secret,id=repo_token,required=true \
    ./scripts/download-private-package.sh /run/secrets/repo_token
~~~

Script được quyền đọc token, nhưng một thay đổi PR có thể thêm đoạn ghi token ra output build.

**Câu hỏi:**

1. BuildKit có tự ngăn script cố ý đọc và gửi token đi không?
2. Vì sao PR chưa review không nên được cấp secret thật?
3. Cần kiểm soát quyền sửa workflow, runner, network egress và dependency scripts ra sao?
4. Nếu token bị lộ, thứ tự revoke/quarantine/điều tra/rebuild thế nào?

**Đáp án:** Mount tạm chỉ giảm nguy cơ **persist tự động**, không hạn chế những hành vi hợp lệ mà process có quyền đọc token có thể thực hiện. Không chạy mã không tin cậy trong cùng bước được cấp credential; áp protected workflows, short-lived token và isolate builder.

### Lab G — Ma trận vị trí secret

Phân loại những nơi sau:

| Vị trí | Có phù hợp cho secret thật? | Lý do cần nêu |
|---|---|---|
| `ARG PRIVATE_TOKEN` | Không | Không được thiết kế cho secret; metadata/history/provenance |
| `ENV PASSWORD=...` trong Dockerfile | Không | Image config giữ giá trị |
| `COPY .env` vào builder | Không | Layer/context/cache |
| `RUN --mount=type=secret` | Có điều kiện | Mount tạm; process vẫn có thể ghi/in/gửi |
| `RUN --mount=type=ssh` | Có điều kiện | Agent forwarding, repo/host trust, runner isolation |
| Build client registry auth để push | Có điều kiện | CI identity, quyền tối thiểu, không chuyển vào Dockerfile |
| Kubernetes Secret volume | Có điều kiện | RBAC, permissions, node security, rotation |
| Public CA cert được review | Thường không phải secret | Integrity/trust quan trọng hơn confidentiality |

**Bài tập nâng cao:** Chỉ ra ai có quyền đọc từng nơi và secret tồn tại bao lâu. Một câu trả lời đúng phải mô tả **trust boundary**, không chỉ điền Có/Không.

### Lab H — Tạo kế hoạch kiểm tra image an toàn

Đội cần phát hành `orders-api` và muốn xác minh không có secret. Hãy lập bảng:

| Bề mặt | Phương thức kiểm tra | Kết quả mong đợi | Owner |
|---|---|---|---|
| Source/Dockerfile | Code review + linter | Không credential trong ARG/ENV/COPY/RUN |
| Build context | `.dockerignore` và allowlist COPY | Không file config/key thật |
| CI credentials | Secret provider + IAM | Read-only, TTL ngắn, protected workflow |
| BuildKit mount | Đọc Dockerfile và logs redacted | Secret chỉ tồn tại trong RUN cần thiết |
| Image config/history | Inspect trên artifact lab | Không lưu giá trị/token |
| Filesystem/layers | Scanner theo policy | Không token/pem/private configs |
| Cache/provenance/logs | Audit và scan theo quyền | Không credential được export/persist |
| Runtime | Secret mount/identity | Không secret trong image |
| Incident readiness | Revoke/rotate drill | Có owner, thời gian phản ứng và log |

**Kết quả:** Ghi PASS/FAIL/UNKNOWN dựa vào bằng chứng; không đánh dấu PASS vì công cụ duy nhất báo “no findings”.

### Lab I — Diễn tập credential đã phát hành

Giả sử token pull package có giá trị thật từng được đưa vào `ARG` và image A đã push tới registry, chạy trong hai CI runners và một staging Pod.

**Yêu cầu:** Lập playbook có:

1. Phân loại quyền và thời hạn token; thu hồi/rotate.
2. Tìm builder/cache, registry/mirrors, logs, source history, CI artifacts, runtime node.
3. Ghi người chịu trách nhiệm, giới hạn truy cập evidence và thời điểm quan sát.
4. Rebuild digest B từ pipeline sửa lỗi và verify mọi chứng cứ.
5. Kiểm tra staging chuyển sang digest B và A không còn được phép triển khai.
6. Đánh giá hoạt động registry/cloud để phát hiện dùng token bất thường.

**Không dùng token thật trong lab.** Với sự cố thật, ưu tiên containment và chính sách điều tra thay vì sao chép giá trị credential vào ticket.

## 22. Thiết kế mẫu: pipeline an toàn hơn cho `orders-api`

### 22.1. Yêu cầu kỹ thuật và an ninh

Một đội xây Node.js API cần:

- Tải dependency từ private npm registry.
- Tạo JavaScript bundle, chạy non-root trong final image.
- Runtime gọi database bằng secret cấp khi deploy.
- CI ký image, tạo SBOM và provenance theo chính sách.
- Registry chỉ nhận release từ workflow được bảo vệ.
- Không ghi token vào Dockerfile, image, cache xuất hoặc logs.

### 22.2. Phân tách quyền theo vòng đời

~~~mermaid
flowchart TD
    A["Protected source + lockfile"] --> B["CI build runner"]
    C["Package read-only token, TTL ngắn"] --> D["BuildKit secret mount ở npm ci"]
    B --> D
    D --> E["Build/runtime artifact"]
    E --> F["Image scan + SBOM + provenance"]
    F --> G["Registry push bởi release identity riêng"]
    G --> H["Digest verify/sign/admission"]
    H --> I["Container non-root"]
    J["Runtime DB secret / workload identity"] --> I
    I --> K["Logs, runtime monitoring, rotation"]
~~~

Phân biệt ba principal: **CI fetch package**, **CI push/sign release**, **ứng dụng runtime đọc DB secret**. Không cần cho token của (2) và (3) vào `RUN` của Dockerfile.

### 22.3. Các bước của pipeline có thể kiểm toán

| Bước | Kiểm soát chủ chốt | Bằng chứng |
|---|---|---|
| Chuẩn bị | Protected workflow, source review, pinned base/dependencies | VCS commit/review + build definition |
| Cấp auth package | CI phát file npmrc/identity ngắn hạn cho runner | Issuer/scope/TTL, không ghi giá trị |
| Build | `--secret id=npmrc`, builder cô lập, `.dockerignore` và allowlist COPY | Build config và secret mount review |
| Kiểm tra | Source, layer, image config, cache/log/provenance scanning | Scan report có phạm vi/giới hạn |
| Công bố | Image index/manifest digest, SBOM, chữ ký và provenance | Release record gắn digest |
| Triển khai | Digest pinning, non-root, secret runtime, policy network | Pod spec + observed imageID |
| Vận hành | Secret rotation, advisory/CVE, audit, monitoring | Runbook và runtime observations |

**Tiêu chí nhận:** CI build thành công **không đủ**. Phải chứng minh secret chỉ được cấp ở nơi cần, final image không chứa credential, runtime nhận secret đúng quyền, artifact được phát hành qua identity tin cậy và có kế hoạch thu hồi.

### 22.4. Khi pipeline không cần credential để build

Đây là phương án tốt nhất nếu khả thi: dependency đã được mirror/allowlist từ artifact nội bộ theo cơ chế identity của builder hoặc image có thể build offline với package đã được kiểm chứng. Không thêm token chỉ vì mẫu Dockerfile trên Internet làm vậy.

**Giảm số bước cần đọc secret** cũng giảm cơ hội lộ. Đôi khi tách fetch private artifact sang bước CI chuyên trách, kiểm tra digest rồi truyền **output không nhạy cảm** vào build context là hợp lý; nhưng phải bảo đảm output không chứa credential, CI artifacts/cache được phân quyền và tính toàn vẹn được verify.

## 23. Những ngộ nhận phổ biến

| Ngộ nhận | Cách hiểu đúng |
|---|---|
| “`ARG` không nằm trong final ENV nên an toàn để chứa token.” | ARG không dành cho secret; history/provenance/logs/command có thể lộ. |
| “`ENV` biến mất khi container dừng.” | Dockerfile ENV thường được lưu trong image config và phát tán cùng image. |
| “Xóa credential bằng `RUN rm` ở layer sau đã xóa sạch.” | Layer cũ/cache và metadata có thể giữ dữ liệu. |
| “Multi-stage luôn xóa mọi dấu vết builder secret.” | Cache, logs, provenance, intermediate artifacts hoặc output copy vẫn có thể chứa secret. |
| “BuildKit secret mount tự ngăn mã build độc hại đọc token.” | Chính process có quyền dùng secret vẫn có thể gửi hoặc ghi nó đi. |
| “Secret mount luôn khiến bước build chạy lại khi token đổi.” | Nội dung secret thường không thuộc cache key; cần quản trị cache và artifact integrity. |
| “`--mount=type=cache` tương đương secret mount.” | Cache giữ dữ liệu để tái sử dụng; không phải đường cấp secret riêng. |
| “Masking CI logs là đủ, dù token ở build arguments.” | Redaction có thể thiếu; phải loại token khỏi arguments/metadata. |
| “Token được đưa trong URL HTTPS thì host không thấy được.” | URL có thể hiện ở argv, logs, git remote/config và metadata cục bộ. |
| “Git private key có thể COPY rồi xóa sau.” | Private key có thể nằm trong layer hoặc build context/cache. |
| “Tắt SSH host-key checking giúp an toàn vì không lộ key.” | Không xác minh server tạo rủi ro kết nối nhầm/giả mạo. |
| “`.dockerignore` là kho secret.” | Nó giảm context, không thay secret store và rotation. |
| “Scanner báo zero findings nghĩa là chắc chắn sạch.” | Coverage, encoding và những nơi ngoài image có thể bị bỏ sót. |
| “Secret runtime cấp qua ENV luôn an toàn tuyệt đối.” | Env có thể bị đọc bởi actor có quyền runtime/process; dùng RBAC/rotation. |
| “Kubernetes Secret base64 là mã hóa an toàn.” | Base64 chỉ là encoding; cần storage/RBAC/node/transport controls. |
| “Rootless Docker làm secret trong layer không thể đọc.” | Người có quyền image/registry/cache vẫn có thể đọc artifact; rootless giải quyết ranh giới khác. |
| “Chỉ xóa image khỏi registry là đã xử lý token lộ.” | Token vẫn có thể đã bị sao chép; revoke/rotate và điều tra là ưu tiên. |
| “Một short-lived token không cần bảo vệ.” | Trong thời gian hiệu lực, token vẫn có thể bị lạm dụng; hạn chế scope và quan sát. |
| “Không nên tạo provenance vì nó có thể lộ build arguments.” | Nên loại secret khỏi build arguments, giữ provenance đáng tin và kiểm soát nội dung/cấp quyền. |
| “Secret scanner thay code review.” | Scanner là một lớp, cần review logic fetch/dependency/install scripts và CI trust boundary. |

## 24. Checklist nghiệm thu Dockerfile và pipeline không bake secret

- [ ] Phân loại build-time, runtime và signing/publishing credentials; chỉ cấp cho bước thực sự cần.
- [ ] Không có token/password/private key thật trong source, Dockerfile, `ARG`, `ENV`, inline `RUN` hoặc `LABEL`.
- [ ] Không có `--build-arg` hoặc URL chứa credential thật trong CI logs, process argv hoặc build config.
- [ ] Nếu cần private package, dùng BuildKit `type=secret`/`type=ssh` đúng nhu cầu và phiên bản được hỗ trợ.
- [ ] Secret mounts dùng `required=true` khi thiếu secret phải fail; target path chỉ đọc được bởi process cần thiết.
- [ ] Không copy hoặc in secret mount ra image files, log, package config có thể persist hoặc artifacts.
- [ ] `.dockerignore` bao phủ `.env`, SSH keys, npm/pip/auth configs và file backup; đã kiểm tra context thực.
- [ ] Dockerfile sử dụng allowlist `COPY` khi có thể, không mang builder home/cache/test data vào final stage.
- [ ] Multi-stage tách compiler/toolchain và final runtime artifacts, kiểm tra cả intermediate/exported cache.
- [ ] Không cài dependency từ nguồn không tin cậy trong `RUN` có quyền đọc credential rộng.
- [ ] Private package deps có lockfile/hash/digest và TLS/SSH server identity được xác minh.
- [ ] CI release workflow chỉ chạy từ protected source/ref, có review Dockerfile/CI definition.
- [ ] PR chưa tin cậy không được quyền đọc package/signing/push secrets production.
- [ ] Builder/cache được cô lập theo trust boundary, không mở Docker socket cho các job lạ.
- [ ] Credential được cấp tối thiểu quyền, TTL ngắn và có owner/rotation/revocation.
- [ ] Builder logs, history, image config, provenance, cache exporter và CI artifacts được scan/redact/retained theo policy.
- [ ] Không đăng raw output inspect/history nếu đang điều tra secret thật.
- [ ] Dockerfile build checks/linter được tích hợp với code review và image/secret scanners.
- [ ] Final image được pin digest, scan CVE/SBOM, ký/provenance, không chứa file credential.
- [ ] Runtime secret được cấp qua cơ chế secret/identity, không baked vào image và không dùng chung qua mọi môi trường.
- [ ] App chạy non-root, có secret path ownership phù hợp, hạn chế capabilities, network và runtime metadata access.
- [ ] Có kịch bản lỗi khi secret thiếu/hết hạn và cơ chế rotation, không hard-code fallback password.
- [ ] Runbook sự cố yêu cầu revoke/rotate trước, điều tra artifact/cache/log và rebuild digest mới.
- [ ] Đã diễn tập bằng **token giả không có quyền**; báo cáo nêu phạm vi kiểm tra và các điều chưa chắc chắn.

## 25. Quy trình review Dockerfile trước mỗi release

Một cuộc review ngắn nhưng có bằng chứng có thể theo thứ tự:

1. **Liệt kê credential:** Application và build steps nào cần auth? Credential của ai, scope/TTL và mục đích?
2. **Đánh dấu sink có rủi ro:** `ARG`, `ENV`, `RUN`, `COPY`, `ADD`, package manager, shell scripts, artifact/cache exporter.
3. **Đánh giá trust của code thực thi khi có secret:** Dockerfile, npm lifecycle scripts, pip/build hooks, Git hooks/build plugins, remote builder và egress.
4. **Thay cơ chế cấp auth:** CI credential provider → secret/SSH mount hoặc pre-flight auth theo tài liệu engine; runtime auth để dành cho deployment.
5. **Giới hạn filesystem/context:** `.dockerignore`, allowlist `COPY`, multi-stage, không lưu builder home và generated secrets.
6. **Kiểm chứng build:** Linter/build checks, image inspect/history, SBOM/secret scan, CI log/artifact/cache review và provenance.
7. **Verify phát hành:** Chữ ký/provenance subject khớp digest, registry IAM/policy, image runtime non-root và secret mount đúng.
8. **Kiểm tra khả năng ứng phó:** Ai revoke credential, ai quarantine image và nơi nào có thể còn cached artifact?

### 25.1. Bảng quyết định nhanh

| Nhu cầu | Nên dùng | Không nên dùng |
|---|---|---|
| Ghi version/revision image | `ARG` non-secret + OCI `LABEL` được CI cấp | `ENV` chứa auth token để ghi provenance |
| Tải private npm dependency | `RUN --mount=type=secret` chứa npmrc được CI cấp | `ARG NPM_TOKEN` + `RUN echo` vào layer |
| Tải private Python package | `RUN --mount=type=secret` với pip.conf | Build arg chứa URL có password |
| Clone private Git repo | `RUN --mount=type=ssh` hoặc auth secret theo cơ chế hỗ trợ | `COPY` SSH private key và tắt host key verification |
| Build context từ private Git | Pre-flight Git auth của builder khi được hỗ trợ | Chèn credential vào Dockerfile/URL đã log |
| Push/sign image | CI release credentials ngoài Dockerfile | Cấp quyền push/sign cho mọi `RUN` |
| App kết nối database | Runtime Secret/workload identity | Bake password bằng Dockerfile `ENV` |
| Kiểm tra rò rỉ | Multi-layer checks + scanner + review | Chỉ chạy `ls` trong final container |
| Secret đã lộ | Revoke/rotate, containment, audit, rebuild | Chỉ xóa file ở layer sau hoặc xóa tag |

## 26. Tổng kết

**Bí mật cần được cấp đúng lúc, đúng quyền và không trở thành một phần của container image.** `ARG` là tham số build; `ENV` tạo môi trường cấu hình có thể tồn tại trong image; `RUN`, `COPY` và các script có thể để dấu vết trong filesystem layer, history, logs, cache hoặc artifacts. Vì thế việc gõ `rm` hoặc chuyển sang multi-stage chưa đủ để bảo đảm một credential chưa từng bị lưu lại.

Phương pháp hiệu quả hơn là:

- **Thiết kế lại luồng build** để các token chỉ xuất hiện ở bước cần xác thực, qua BuildKit `secret`/`ssh` hoặc cơ chế identity được hỗ trợ.
- **Bảo vệ code và môi trường có quyền đọc secret**: CI protected workflows, dependency integrity, builder isolation, network egress và cache.
- **Giữ runtime secrets khỏi image** bằng secret manager/mounted volumes/workload identity; ứng dụng non-root và RBAC/network controls vẫn cần được đánh giá.
- **Đo và kiểm toán** image config/history/layers, builder caches, provenance, CI logs và artifact outputs mà không phát tán token khi kiểm tra.
- **Thu hồi ngay khi bị lộ**, xác định blast radius, rebuild digest sạch và lưu bằng chứng theo incident policy.

Trong **DEVSECOPS_CONTAINER_SECURITY**, tránh đưa bí mật vào Dockerfile là một mắt xích của cả chuỗi supply-chain và runtime security. **“Không thấy secret trong container đang chạy” khác “secret chưa từng rơi vào artifact hoặc pipeline.”** Hãy luôn hỏi: *Ai có thể đọc nó, lúc nào, trong bao lâu, bằng cơ chế nào, và còn bản sao ở đâu?*

## Tài liệu tham khảo chính thức

1. [Docker — Build secrets](https://docs.docker.com/build/building/secrets/): BuildKit secret mounts, SSH mounts và Git authentication for remote contexts.
2. [Docker — Dockerfile reference](https://docs.docker.com/reference/dockerfile/): `ARG`, `ENV`, `RUN --mount`, `COPY` và Dockerfile syntax.
3. [Docker — Build checks](https://docs.docker.com/build/checks/): kiểm tra Dockerfile, trong đó có các quy tắc cảnh báo secret ở `ARG`/`ENV` theo phiên bản hỗ trợ.
4. [Docker — SecretsUsedInArgOrEnv build check](https://docs.docker.com/reference/build-checks/secrets-used-in-arg-or-env/): vì sao ARG/ENV không phù hợp để truyền bí mật.
5. [Docker — Build context](https://docs.docker.com/build/concepts/context/): cách builder nhận context và xử lý `.dockerignore`.
6. [Docker — Multi-stage builds](https://docs.docker.com/build/building/multi-stage/): tách build stage và runtime stage.
7. [Docker — Build cache optimization](https://docs.docker.com/build/cache/optimize/): cache mounts, cache exporters và các đánh đổi.
8. [Docker — Build attestations](https://docs.docker.com/build/metadata/attestations/): provenance/SBOM và metadata của build.
9. [Kubernetes — Secrets](https://kubernetes.io/docs/concepts/configuration/secret/): secret object, mounted secrets, runtime use và các hạn chế bảo mật.
10. [Kubernetes — Good practices for Kubernetes Secrets](https://kubernetes.io/docs/concepts/security/secrets-good-practices/): quyền truy cập, quản trị secret và security practices.
11. [OWASP — Docker Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Docker_Security_Cheat_Sheet.html): nguyên tắc hardening container liên quan.
12. [SLSA](https://slsa.dev/): mô hình tin cậy build, provenance và supply-chain threat model.
13. [NIST SP 800-190 — Application Container Security Guide](https://csrc.nist.gov/pubs/sp/800/190/final): bảo vệ image, registry, container runtime và host.

> **Lưu ý triển khai:** Các tham số BuildKit/Buildx, Dockerfile build checks, mount semantics, cách xuất provenance, registry cache và Kubernetes Secrets phụ thuộc phiên bản công cụ/OS/runtime. Hostname, token và path trong bài là **ví dụ học tập**, không có credential thật. Hãy kiểm tra tài liệu theo phiên bản production, quyền của builder/runner, code có khả năng đọc secret, lộ trình rotate và phương án rollback trước khi áp dụng.
