# Tách build secret khỏi biến môi trường thông thường của job

> **Chương:** Đưa image vào quy trình tích hợp và phân phối liên tục

Trong module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**, người học tìm hiểu cách container đóng gói và cô lập ứng dụng thông qua image, layers, runtime, namespaces và cgroups; đồng thời thực hành xây dựng, phân phối và chạy image, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai. Khi pipeline build image cần truy cập package registry riêng, repository nội bộ hoặc dịch vụ ký artifact, nó có thể cần token, mật khẩu hay khóa SSH. Những thông tin này là **build secret**: dữ liệu nhạy cảm chỉ được cấp cho đúng bước build cần dùng.

Biến môi trường thông thường của CI job có phạm vi rộng hơn. Một biến được khai báo ở cấp job có thể xuất hiện trong nhiều step, được kế thừa bởi tiến trình con, bị in ra khi debug hoặc vô tình được chuyển thành build argument. Nếu đưa secret vào Dockerfile bằng ARG, ENV hoặc COPY, giá trị có thể bị lưu trong metadata, image layer, log hay artifact. Cần tách việc quản lý secret của CI khỏi cách Docker builder nhận secret: CI lấy secret từ kho bảo mật và cấp cho bước build trong thời gian ngắn; BuildKit mount secret vào đúng instruction RUN; lệnh build dùng secret mà không ghi nó vào filesystem kết quả hoặc output.

Bài này trình bày cách thiết kế luồng đó với BuildKit, Docker Buildx và Docker Compose, cách dùng file secret, nguồn secret từ environment, SSH agent, cùng các bước kiểm tra để bảo đảm secret không lọt vào image, cache, log hoặc artifact.

## 1. Phân biệt build secret, biến môi trường và runtime secret

Các loại dữ liệu có thể cùng xuất hiện trong một pipeline nhưng có mục đích và vòng đời khác nhau:

| Loại dữ liệu | Dùng khi nào | Phạm vi mong muốn |
|---|---|---|
| Biến cấu hình job | Chọn tag image, tên service, chế độ build, đường dẫn artifact | Job hoặc step cần dùng |
| Build secret | Xác thực package registry, tải dependency riêng, truy cập source riêng trong lúc build | Một instruction hoặc một giai đoạn build |
| Runtime secret | Ứng dụng xác thực với database, API hoặc dịch vụ khi container chạy | Container/service runtime cần dùng |
| Build argument | Tham số không nhạy cảm ảnh hưởng cách build | Những instruction cần tham số |
| Image configuration | Cấu hình mặc định không bí mật như WORKDIR, USER, ENTRYPOINT | Image và container tạo từ image |

Ví dụ:

- **IMAGE_TAG=commit-abc123** là biến cấu hình job thông thường.
- Token đọc package private là build secret.
- Mật khẩu database của ứng dụng là runtime secret.
- **NODE_ENV=production** có thể là cấu hình build hoặc runtime tùy cách ứng dụng sử dụng, nhưng không phải secret.

Không đưa mật khẩu database runtime vào build chỉ vì pipeline đang có sẵn biến đó. Image nên chứa chương trình và dependency cần chạy; thông tin xác thực runtime được cung cấp khi triển khai bằng secret store của nền tảng.

## 2. Vì sao không truyền secret qua ARG hoặc ENV?

Một cách làm dễ viết nhưng nguy hiểm:

```dockerfile
FROM node:22-alpine
ARG NPM_TOKEN
ENV NPM_TOKEN=$NPM_TOKEN
RUN npm ci
```

Build:

```bash
docker build --build-arg NPM_TOKEN="$NPM_TOKEN" .
```

Cách này không phù hợp cho dữ liệu nhạy cảm. Build argument và environment trong Dockerfile có thể xuất hiện trong image metadata, lịch sử build, provenance hoặc các hệ thống quan sát build tùy builder và cấu hình. ENV còn lưu giá trị trong image configuration và được kế thừa khi container chạy. Việc xóa biến ở instruction sau không bảo đảm xóa dấu vết khỏi các layer hoặc metadata trước đó.

Các cách sau cũng cần tránh:

- Chạy lệnh echo để in token trong log.
- Ghi token vào file trong image rồi xóa file ở layer sau.
- COPY file .env chứa credential vào image.
- Gửi secret qua --build-arg, kể cả khi định xóa ARG ngay sau đó.
- Đặt secret trong URL có user/password vì URL có thể xuất hiện trong log.
- Dùng set -x, shell tracing hoặc lệnh debug in toàn bộ environment.
- Đóng gói file credential vào artifact trung gian rồi chuyển sang job khác mà không có kiểm soát.

Một file được tạo trong layer rồi xóa ở layer tiếp theo vẫn có thể còn trong layer trước đó. Vì vậy, xóa secret sau khi copy không phải biện pháp xử lý đáng tin cậy.

## 3. BuildKit secret mount hoạt động như thế nào?

BuildKit cung cấp secret mount cho một instruction RUN. Secret được truyền từ client hoặc CI runner đến builder, rồi được mount tạm thời vào tiến trình của instruction đó. Secret không tự động được commit vào filesystem layer như một file thông thường.

Sơ đồ luồng:

```mermaid
flowchart TD
    A["CI secret store"] --> B["Build job lấy secret có kiểm soát"]
    B --> C["docker buildx --secret"]
    C --> D["BuildKit secret provider"]
    D --> E["RUN --mount=type=secret"]
    E --> F["Package manager xác thực và tải dependency"]
    F --> G["Image layer chỉ chứa kết quả build"]
    G --> H["Scan, ký và push image"]
```

Có ba phần cần khớp nhau:

1. **Nguồn secret ở phía client:** file hoặc environment variable do CI cung cấp.
2. **ID của secret:** tên định danh dùng trong lệnh build và Dockerfile, ví dụ **npmrc**.
3. **Mount trong Dockerfile:** instruction RUN khai báo secret ID và vị trí cần dùng.

Ví dụ Dockerfile:

```dockerfile
# syntax=docker/dockerfile:1
FROM node:22-alpine AS build
WORKDIR /app

COPY package.json package-lock.json ./

RUN --mount=type=secret,id=npmrc,target=/root/.npmrc,required=true \
    npm ci

COPY src/ ./src/
RUN npm run build
```

Trong ví dụ:

- **id=npmrc** phải khớp với ID khi gọi docker buildx build.
- **target=/root/.npmrc** mount nội dung secret vào file cấu hình npm.
- **required=true** khiến build báo lỗi nếu secret không được cung cấp.
- File chỉ có mặt trong instruction RUN đó; các instruction khác không tự nhìn thấy mount này.
- npm ci sử dụng cấu hình để xác thực, còn file secret không được đưa vào final image chỉ vì đã mount.

BuildKit secret mount mặc định được mount chỉ đọc. Tuy nhiên, lệnh được chạy vẫn có thể chủ động đọc, in, sao chép hoặc ghi lại nội dung secret. Cơ chế mount giảm nguy cơ lưu nhầm; nó không thay thế việc viết lệnh build an toàn.

## 4. Truyền secret từ file

Nguồn file thường là lựa chọn dễ kiểm soát vì CI có thể cung cấp file secret tạm thời hoặc secret được materialize từ vault.

Ví dụ biến NPMRC_FILE chỉ chứa đường dẫn tới file credential:

```bash
docker buildx build \
  --secret id=npmrc,src="$NPMRC_FILE" \
  --tag registry.example.com/orders/api:ci \
  .
```

Phía Dockerfile:

```dockerfile
# syntax=docker/dockerfile:1
FROM node:22-alpine
WORKDIR /app

COPY package.json package-lock.json ./

RUN --mount=type=secret,id=npmrc,target=/root/.npmrc,required=true \
    npm ci
```

Nội dung file .npmrc bí mật có thể chứa token truy cập registry. File đó nên được tạo hoặc cấp từ secret manager của CI, có quyền đọc hạn chế và vòng đời ngắn. Không commit file có token vào repository.

Một .npmrc không chứa secret vẫn có thể được commit nếu chỉ định registry và cấu hình công khai. Khi cần, mount file xác thực riêng vào đúng đường dẫn mà package manager đọc. Không để file credential thật lọt vào build context.

### 4.1. Kiểm soát file secret trong CI

Nếu CI cấp file secret:

- Đặt file ở thư mục tạm do runner quản lý.
- Chỉ build step cần dùng mới nhận đường dẫn file.
- Hạn chế quyền đọc của file theo cơ chế runner hỗ trợ.
- Không in nội dung file trong log.
- Xóa file tạm sau build nếu CI không tự dọn.
- Không upload file secret như artifact hoặc cache.
- Không dùng chung file secret giữa các job không liên quan.

Nếu CI chỉ cung cấp secret dưới dạng chuỗi, có thể materialize nó thành file tạm với quyền hạn chế hoặc dùng nguồn environment trực tiếp của BuildKit. Tránh đưa nội dung secret vào command line literal vì command có thể bị lưu trong shell history hoặc process diagnostics.

## 5. Truyền secret từ environment variable

Buildx hỗ trợ lấy secret từ environment variable của tiến trình gọi lệnh:

```bash
docker buildx build \
  --secret id=npmrc,env=NPMRC_CONTENT \
  --tag registry.example.com/orders/api:ci \
  .
```

Trong ví dụ, NPMRC_CONTENT là biến môi trường chứa nội dung file cấu hình xác thực; id=npmrc là ID mà Dockerfile dùng. Phía Dockerfile vẫn mount thành file:

```dockerfile
RUN --mount=type=secret,id=npmrc,target=/root/.npmrc,required=true \
    npm ci
```

Cách này không đưa secret thành build argument hoặc ENV của image. Tuy nhiên, biến nguồn vẫn tồn tại trong environment của tiến trình CI được cấp secret. Vì vậy, hãy giới hạn biến ở step build, tránh export ở cấp toàn job hoặc toàn pipeline nếu không cần.

Với Dockerfile frontend hỗ trợ secret mount vào environment, có thể dùng:

```dockerfile
# syntax=docker/dockerfile:1.10
RUN --mount=type=secret,id=npm_token,env=NPM_TOKEN,required=true \
    npm ci
```

Trong dạng này, BuildKit đưa secret vào environment của riêng lệnh RUN. Dùng cú pháp frontend tương thích với phiên bản builder; nếu cần tính tương thích rộng, mount thành file thường là cách rõ ràng và phổ biến.

Không nhầm --secret id=...,env=... của lệnh build với --build-arg. Cả hai đều có thể nhận dữ liệu từ environment của CI, nhưng chỉ secret được khai báo bằng --secret mới đi qua cơ chế secret provider và mount của BuildKit.

## 6. Ví dụ hoàn chỉnh: cài dependency từ npm private registry

Giả sử ứng dụng dùng package private và cần .npmrc để xác thực. Repository có cấu trúc:

```text
orders-api/
├── Dockerfile
├── .dockerignore
├── package.json
├── package-lock.json
└── src/
    └── index.js
```

Dockerfile:

```dockerfile
# syntax=docker/dockerfile:1
FROM node:22-alpine AS build
WORKDIR /app

COPY package.json package-lock.json ./

RUN --mount=type=secret,id=npmrc,target=/root/.npmrc,required=true \
    npm ci

COPY src/ ./src/
RUN npm run build

FROM node:22-alpine AS runtime
WORKDIR /app
ENV NODE_ENV=production
COPY --from=build /app/dist/ ./dist/
CMD ["node", "dist/index.js"]
```

.dockerignore:

```gitignore
.git
node_modules
.env
.env.*
.npmrc
coverage
*.log
```

Ở đây, .npmrc chứa credential không thuộc repository và bị loại khỏi build context. CI cấp một file credential riêng rồi chạy:

```bash
docker buildx build \
  --secret id=npmrc,src="$NPMRC_FILE" \
  --tag registry.example.com/orders/api:1.2.0 \
  --push \
  .
```

Build stage sử dụng secret để tải dependency. Runtime stage chỉ nhận artifact cần chạy. Không có instruction nào copy file credential vào image.

Ví dụ này giả định lệnh build tạo thư mục dist/ và ứng dụng có thể chạy từ artifact đó. Nếu ứng dụng cần production dependencies ở runtime, hãy thiết kế thêm bước cài production dependencies hoặc copy đúng tập dependency cần thiết; không copy credential chỉ để giải quyết dependency runtime.

## 7. Giới hạn phạm vi secret trong CI job

Secret manager của CI là nơi lưu và kiểm soát quyền truy cập. BuildKit là cơ chế chuyển secret vào đúng instruction build. Hai lớp này cần được cấu hình cùng nhau.

Một job nên:

1. Lấy secret từ secret store theo quyền của repository, environment hoặc workload.
2. Chỉ expose secret cho step build cần xác thực.
3. Gọi Buildx với --secret.
4. Không truyền secret vào step test, lint hoặc publish nếu các bước đó không cần.
5. Không in environment hoặc file secret khi xử lý lỗi.
6. Thu hồi hoặc hết hạn credential theo chính sách sau khi sử dụng.

Ví dụ pipeline tổng quát, trong đó CI_SECRET_FILE_NPMRC là đường dẫn file do CI secret store cấp:

```yaml
steps:
  - name: Build and publish image
    env:
      NPMRC_FILE: $CI_SECRET_FILE_NPMRC
      IMAGE_TAG: $CI_COMMIT_SHA
    run: |
      docker buildx build \
        --secret id=npmrc,src="$NPMRC_FILE" \
        --tag "registry.example.com/orders/api:$IMAGE_TAG" \
        --push \
        .
```

Tên biến và cú pháp nội suy secret phụ thuộc CI provider. Ví dụ này mô tả cách truyền một secret file đã được runner materialize; cần ánh xạ CI_SECRET_FILE_NPMRC sang đúng secret file trong hệ thống CI thực tế.

Nếu CI chỉ cung cấp secret dạng environment variable:

```yaml
steps:
  - name: Build image
    env:
      NPMRC_CONTENT: $CI_SECRET_NPMRC_CONTENT
    run: |
      docker buildx build \
        --secret id=npmrc,env=NPMRC_CONTENT \
        --tag "$IMAGE_TAG" \
        .
```

Biến secret chỉ được cấp trong step build. Không khai báo nó ở cấp workflow/job nếu các step khác không cần truy cập. Nếu provider chỉ hỗ trợ khai báo ở cấp job, tạo job riêng cho build nhạy cảm và giới hạn quyền của job đó.

### 7.1. Tránh secret trong log

Nhiều CI provider che một số secret đã đăng ký trong log, nhưng masking không phải ranh giới bảo mật duy nhất. Secret có thể bị biến đổi, encode, cắt nhỏ hoặc in qua công cụ khác nên không được che đúng cách.

Không dùng:

```bash
env
printenv
set -x
echo "$NPMRC_CONTENT"
cat "$NPMRC_FILE"
```

Không bật debug trace trong step xử lý secret trừ khi đã xác định cách loại bỏ dữ liệu nhạy cảm. Khi lỗi xác thực, chỉ in mã lỗi, package name và thông tin không nhạy cảm; không in request header hoặc nội dung credential.

### 7.2. Hạn chế quyền của credential

Token dùng trong build nên có quyền tối thiểu:

- Chỉ đọc package hoặc repository cần thiết.
- Chỉ truy cập namespace/project cụ thể.
- Có thời hạn ngắn và khả năng thu hồi.
- Không dùng token cá nhân có quyền quản trị nếu token deploy/read-only đủ dùng.
- Tách credential giữa môi trường development, staging và production khi chính sách yêu cầu.
- Không cấp secret cho build từ pull request không đáng tin cậy.

Đặc biệt, pipeline build từ fork hoặc pull request bên ngoài có thể chạy mã do người gửi thay đổi. Nếu build step nhận secret, mã độc trong Dockerfile hoặc script package có thể đọc secret mount và gửi ra ngoài. Không cấp secret cho build không tin cậy. Dùng job riêng có phê duyệt hoặc bỏ qua bước truy cập private resource đối với nguồn không đáng tin cậy.

## 8. Dùng SSH mount cho dependency hoặc source riêng

Nếu build cần clone Git repository riêng qua SSH, không copy private key vào image. BuildKit hỗ trợ SSH mount để chuyển tiếp SSH agent hoặc socket cho một instruction.

Dockerfile:

```dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.20 AS source
RUN apk add --no-cache git openssh-client
RUN mkdir -p -m 0700 /root/.ssh
RUN --mount=type=ssh,id=default \
    git clone git@github.com:example/private-library.git /src/private-library
```

Build:

```bash
docker buildx build \
  --ssh default="$SSH_AUTH_SOCK" \
  --tag app:dev \
  .
```

SSH agent forwarding cho phép tiến trình dùng agent để xác thực mà không cần copy private key vào layer. Cấu hình known_hosts và xác minh host key theo chính sách bảo mật; không tắt kiểm tra host key để làm build qua nhanh hơn.

SSH mount và secret mount phục vụ mục đích khác nhau:

- Secret mount phù hợp với token, file cấu hình xác thực hoặc credential dạng dữ liệu.
- SSH mount phù hợp với SSH agent/socket khi công cụ cần giao thức SSH.
- Cả hai đều cần được giới hạn ở instruction thực sự cần truy cập.

## 9. Build secret trong Docker Compose

Compose hỗ trợ khai báo secret ở cấp project và cấp cho build service. Ví dụ dùng environment variable làm nguồn:

```yaml
services:
  api:
    build:
      context: .
      secrets:
        - npmrc

secrets:
  npmrc:
    environment: NPMRC_CONTENT
```

Dockerfile:

```dockerfile
# syntax=docker/dockerfile:1
FROM node:22-alpine
WORKDIR /app

COPY package.json package-lock.json ./
RUN --mount=type=secret,id=npmrc,target=/root/.npmrc,required=true \
    npm ci
```

Compose chuyển secret vào build theo ID npmrc. Secret source vẫn phải được cung cấp an toàn trong environment của lệnh Compose; tránh đặt nội dung token trực tiếp trong file Compose được commit.

Có thể dùng file source nếu CI cung cấp credential dưới dạng file và Compose version hỗ trợ cấu hình source tương ứng. Đọc tài liệu Compose của phiên bản đang dùng để xác nhận cú pháp và giới hạn. Build secret ở đây chỉ phục vụ build; nếu container runtime cần secret thì khai báo runtime secret riêng, không mặc định rằng build secret sẽ có mặt trong container sau deploy.

## 10. Secret không tự động an toàn chỉ vì dùng mount

BuildKit không commit mount secret vào layer theo cách thông thường, nhưng command được chạy có thể làm rò rỉ secret.

Các ví dụ rủi ro:

```dockerfile
RUN --mount=type=secret,id=token \
    cat /run/secrets/token
```

```dockerfile
RUN --mount=type=secret,id=token \
    cp /run/secrets/token /app/token.txt
```

```dockerfile
RUN --mount=type=secret,id=token \
    curl -H "Authorization: Bearer $(cat /run/secrets/token)" \
      https://example.invalid/debug
```

Ví dụ đầu in secret ra build log. Ví dụ thứ hai ghi secret vào layer. Ví dụ thứ ba có thể đưa secret vào command diagnostics, proxy log hoặc endpoint ngoài ý muốn. Không thực hiện các thao tác này trong build thật.

Một lệnh dùng secret an toàn nên:

- Đọc secret từ mount đúng vị trí.
- Chỉ dùng để xác thực với endpoint đã định.
- Không in giá trị hoặc header nhạy cảm.
- Không sao chép file secret vào thư mục output.
- Không đưa secret vào generated config, source map hoặc debug bundle.
- Chỉ tạo artifact cần thiết cho runtime.
- Thất bại rõ ràng nếu secret thiếu hoặc không hợp lệ.

Nếu package manager tạo file config có token trong home directory, kiểm tra hành vi của công cụ và bảo đảm file đó không bị copy vào stage sau. Tốt nhất là dùng secret mount làm config file trực tiếp, để công cụ đọc mà không cần ghi credential vào filesystem layer.

## 11. Build cache và vòng đời secret

BuildKit không đưa nội dung secret mount vào cache key theo cách thông thường. Điều này tránh việc thay đổi token làm lộ giá trị qua cache metadata, nhưng cũng có nghĩa là đổi secret không nhất thiết làm instruction chạy lại nếu các đầu vào khác không thay đổi.

Ví dụ: layer npm ci đã được cache. Token registry hết hạn và được thay mới. Nếu build step được cache hoàn toàn, package manager có thể không chạy lại nên pipeline chưa thực sự kiểm tra token mới.

Cần phân biệt:

- Nếu secret chỉ dùng để xác thực và artifact được xác định hoàn toàn bởi lockfile, có thể tái sử dụng cache hợp lệ.
- Nếu cần xác minh credential mới hoặc quyền truy cập mới, buộc bước cần thiết chạy lại trong phép thử có kiểm soát.
- Nếu output build phụ thuộc vào nội dung được cấp quyền bởi secret, hãy dùng một cache-busting identifier không nhạy cảm hoặc thiết kế lại đầu vào để cache phản ánh thay đổi cần thiết.
- Không dùng chính giá trị secret làm cache key hoặc build argument.

Ví dụ dùng biến phiên bản cache không nhạy cảm:

```dockerfile
ARG PRIVATE_DEPENDENCY_REVISION=1
RUN --mount=type=secret,id=npmrc,target=/root/.npmrc,required=true \
    npm ci
```

Khi cần làm mới kết quả, thay PRIVATE_DEPENDENCY_REVISION bằng mã phiên bản hoặc revision không bí mật để invalidated bước tương ứng. Không đưa token vào ARG này.

Có thể kiểm tra build có thực sự chạy lại bằng plain progress:

```bash
docker buildx build --progress=plain \
  --secret id=npmrc,src="$NPMRC_FILE" \
  --tag app:debug \
  .
```

Đừng xóa toàn bộ cache chỉ để xác minh một token nếu có cách chạy lại đúng stage hoặc instruction cần kiểm tra. Cache có thể được dùng chung bởi nhiều build và việc prune rộng có thể làm pipeline khác chậm đi.

## 12. Secret trong multi-stage build

Multi-stage build giúp tách môi trường build khỏi runtime image. Tuy nhiên, chỉ dùng nhiều stage không tự bảo đảm secret an toàn. Cần kiểm tra các lệnh copy artifact giữa stage.

Ví dụ:

```dockerfile
# syntax=docker/dockerfile:1
FROM node:22-alpine AS build
WORKDIR /app

COPY package.json package-lock.json ./
RUN --mount=type=secret,id=npmrc,target=/root/.npmrc,required=true \
    npm ci

COPY src/ ./src/
RUN npm run build

FROM node:22-alpine AS runtime
WORKDIR /app
ENV NODE_ENV=production
COPY --from=build /app/dist/ ./dist/
CMD ["node", "dist/index.js"]
```

Runtime stage chỉ nhận thư mục dist/. Không dùng COPY --from=build /root/ /root/ hoặc copy toàn bộ build home nếu trong đó có file cấu hình chứa credential. Cần kiểm tra nội dung output và layer của từng stage.

Nếu cần dependency runtime, chỉ copy đúng thư mục hoặc cài lại dependency production bằng một bước phù hợp. Không chuyển file secret từ build stage sang runtime stage.

## 13. Phân biệt build secret với runtime secret

Một package token có thể chỉ cần khi build. Ngược lại, ứng dụng có thể cần API key khi chạy. Không nên dùng một biến duy nhất cho cả hai giai đoạn.

Ví dụ build secret:

```bash
docker buildx build \
  --secret id=npmrc,src="$NPMRC_FILE" \
  --tag registry.example.com/orders/api:1.2.0 \
  --push \
  .
```

Ví dụ runtime secret trong Compose:

```yaml
services:
  api:
    image: registry.example.com/orders/api:1.2.0
    secrets:
      - database_password

secrets:
  database_password:
    file: ./secrets/database_password.txt
```

Với runtime secret, ứng dụng đọc file secret được nền tảng mount vào container theo cơ chế Compose/runtime. File nguồn cần được quản lý ngoài repository và có quyền truy cập phù hợp. Không đưa mật khẩu database vào Dockerfile hoặc build secret nếu ứng dụng chỉ cần nó khi chạy.

Nếu một credential thực sự cần ở cả build và runtime, đánh giá xem có thể dùng hai credential riêng với quyền và thời hạn khác nhau không. Ví dụ, token chỉ đọc package registry dùng khi build; credential database chỉ có quyền trên database của môi trường production dùng khi runtime.

## 14. Quản lý secret rotation và thu hồi

Secret có thể bị lộ, hết hạn hoặc cần xoay vòng định kỳ. Quy trình rotation nên có các bước:

1. Tạo credential mới với quyền tối thiểu.
2. Cập nhật secret store của CI.
3. Chạy build thử nghiệm để xác minh builder nhận được secret mới.
4. Triển khai artifact theo quy trình release.
5. Xác nhận pipeline và workload không còn dùng credential cũ.
6. Thu hồi credential cũ.
7. Kiểm tra log, cache, artifact và repository để xác định có dấu vết rò rỉ hay không.
8. Ghi lại thời điểm, phạm vi và người chịu trách nhiệm rotation.

Không ghi token mới vào source control để thay token cũ. Nếu phát hiện secret đã bị commit, xóa khỏi file hiện tại là chưa đủ; cần thu hồi ngay credential và xử lý lịch sử repository/artifact theo quy trình ứng phó sự cố.

Build secret mount giúp giảm khả năng secret bị lưu trong image, nhưng không thể thu hồi một token đã bị lệnh build hoặc dependency độc hại gửi ra ngoài. Hãy dùng token có scope nhỏ, thời hạn ngắn và chỉ cấp cho build đáng tin cậy.

## 15. Kiểm tra image và log sau build

Sau khi build, kiểm tra các lớp có khả năng lưu dữ liệu:

- Image configuration và environment.
- Image history.
- Nội dung filesystem của final stage.
- Build log và CI step output.
- Build cache và exported cache.
- SBOM, provenance và artifact phụ.
- File tạm trong workspace của runner.
- Registry metadata và build record.

Một số lệnh kiểm tra:

```bash
docker image inspect registry.example.com/orders/api:1.2.0
docker history --no-trunc registry.example.com/orders/api:1.2.0
```

Có thể chạy container dùng một lần để kiểm tra đường dẫn không mong muốn trong final image:

```bash
docker run --rm --entrypoint sh \
  registry.example.com/orders/api:1.2.0 \
  -c 'find / -maxdepth 4 -name ".npmrc" -o -name "token.txt" 2>/dev/null'
```

Lệnh trên chỉ minh họa kiểm tra các tên file cụ thể; cần mở rộng theo vị trí và loại secret có thể bị ghi. Không in nội dung file nghi ngờ ra log. Dùng scanner hoặc công cụ kiểm tra secret phù hợp trên image và repository.

Kiểm tra image history không đủ để chứng minh không có secret: secret có thể nằm trong file layer, metadata khác, artifact hoặc log. Cần scan cả filesystem/layers và kiểm tra pipeline output.

## 16. Xử lý khi build secret không hoạt động

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Build báo không tìm thấy secret | Sai ID hoặc chưa truyền --secret | Đối chiếu ID ở CLI và Dockerfile |
| File mount không tồn tại | Sai target, thiếu nguồn file hoặc secret optional | Kiểm tra đường dẫn và đặt required=true |
| Package manager báo 401/403 | Token hết hạn, sai scope hoặc registry URL | Kiểm tra quyền token mà không in token |
| Build thành công local nhưng CI thất bại | CI chưa cấp secret hoặc runner dùng sai builder | Kiểm tra secret mapping và BuildKit availability |
| Secret mới nhưng build không chạy lại | Instruction được lấy từ cache | Kiểm tra cache hit và chạy lại step có kiểm soát |
| Token xuất hiện trong image | Dùng ARG/ENV/COPY hoặc lệnh đã ghi file | Kiểm tra Dockerfile, layer và final stage |
| Token xuất hiện trong log | Shell trace, echo hoặc package manager debug | Tắt tracing và giới hạn output |
| Build từ pull request không có secret | Chính sách CI chặn secret với nguồn không tin cậy | Thiết kế job riêng hoặc bỏ bước truy cập private resource |

Khi điều tra lỗi xác thực, không yêu cầu developer gửi token vào chat, ticket hoặc log. Chỉ cần xác minh token có tồn tại, còn hạn và có đúng scope bằng cơ chế kiểm tra an toàn của secret manager hoặc registry.

## 17. Checklist thiết kế build secret an toàn

### Secret store và CI job

- [ ] Secret được lưu trong secret manager của CI hoặc vault được phê duyệt.
- [ ] Credential có scope tối thiểu và thời hạn phù hợp.
- [ ] Chỉ build step cần thiết được cấp secret.
- [ ] Build từ fork hoặc nguồn không tin cậy không nhận secret.
- [ ] Không bật shell trace hoặc in toàn bộ environment trong step nhạy cảm.
- [ ] File secret tạm có quyền hạn chế và được dọn sau khi dùng.

### Dockerfile và BuildKit

- [ ] Builder hỗ trợ BuildKit và cú pháp Dockerfile đang dùng.
- [ ] Secret được truyền bằng --secret, không qua --build-arg.
- [ ] ID secret trong CLI khớp với RUN --mount=type=secret.
- [ ] Mount chỉ xuất hiện ở instruction cần xác thực.
- [ ] Dùng required=true khi thiếu secret phải làm build thất bại.
- [ ] Lệnh build không in hoặc copy secret vào filesystem output.
- [ ] Multi-stage build chỉ copy artifact cần thiết sang runtime stage.
- [ ] SSH private key được chuyển tiếp bằng SSH mount khi phù hợp, không copy vào image.

### Artifact và vận hành

- [ ] .dockerignore loại credential file và secret local khỏi context.
- [ ] Image config, history và filesystem đã được kiểm tra.
- [ ] Log, cache và artifact trung gian không chứa secret.
- [ ] Build report/SBOM/provenance không chứa credential.
- [ ] Build cache được kiểm soát và rotation được xem xét.
- [ ] Runtime secret được cấp riêng lúc triển khai.
- [ ] Có quy trình rotation và thu hồi credential.
- [ ] Có bằng chứng build sử dụng đúng cơ chế secret mà không lưu giá trị vào image.

## 18. Kết luận

Tách build secret khỏi biến môi trường thông thường của job là việc giới hạn thời điểm, phạm vi và nơi credential được sử dụng. CI nên lấy secret từ secret store, cấp cho đúng build step và truyền qua BuildKit bằng --secret hoặc SSH mount. Dockerfile khai báo RUN --mount=type=secret để package manager hoặc công cụ build đọc credential trong instruction cần thiết. Giá trị secret không nên đi qua ARG, ENV, COPY, command output hoặc artifact.

Sau build, kiểm tra image configuration, history, filesystem, log, cache và artifact; đồng thời xác minh runtime secret được cấp riêng khi container triển khai. Dùng credential có quyền tối thiểu, hạn ngắn, giới hạn build từ nguồn tin cậy và có quy trình rotation. Cơ chế mount giảm nguy cơ lưu nhầm secret, còn an toàn cuối cùng phụ thuộc vào quyền CI, mã build và cách lệnh sử dụng credential.

