# Loại bỏ mã nguồn riêng, credential và tệp thừa khỏi build context

## 1. Mục tiêu và phạm vi

Khi build image, Docker cần một tập hợp file làm đầu vào, gọi là **build context**. Với lệnh `docker build .`, thư mục hiện tại được dùng làm context; các file trong phạm vi đó có thể được Dockerfile tham chiếu bằng `COPY` hoặc `ADD`.

Nếu context chứa toàn bộ repository, file cấu hình cá nhân, credential, khóa riêng, bản build cũ, thư mục dependency hoặc dữ liệu thử nghiệm, những file này có thể bị chuyển đến builder, làm tăng thời gian build và mở rộng nguy cơ lộ dữ liệu. Một file không xuất hiện trong container đang chạy vẫn có thể đã được builder nhận, lưu trong cache, ghi vào log hoặc đưa vào image qua một lệnh copy quá rộng.

Bài học thuộc chương **An toàn image và nền tảng chuỗi cung ứng phần mềm** của module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**. Module giúp người học hiểu cách container đóng gói và cô lập ứng dụng thông qua image, layers, runtime, namespaces và cgroups, đồng thời thực hành xây dựng, phân phối và chạy image, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai. Kiểm soát build context là bước đầu để bảo vệ mã nguồn, credential và dữ liệu nội bộ trong chuỗi cung ứng image.

Sau bài học, người học có thể:

- Giải thích build context và phạm vi file mà Dockerfile được phép tham chiếu.
- Dùng `.dockerignore` để loại bỏ file không cần thiết hoặc nhạy cảm.
- Viết quy tắc include/exclude và xử lý thứ tự phủ định.
- Phân biệt build context, build cache, image layer và filesystem của container.
- Truyền credential cho build bằng BuildKit secret hoặc SSH mount.
- Tránh đưa secret vào build argument, environment, history và layer.
- Dùng `COPY` có chọn lọc và multi-stage build để giảm nội dung image cuối.
- Kiểm tra context, cấu hình CI và dấu vết nhạy cảm trước khi phát hành.

## 2. Build context là gì?

### 2.1. Context là đầu vào của quá trình build

Build context là tập hợp file và thư mục mà builder có thể sử dụng khi thực hiện Dockerfile. Với local directory context:

~~~bash
docker build -t orders-api:dev .
~~~

Dấu chấm cuối lệnh biểu thị thư mục hiện tại là build context. Dockerfile có thể tham chiếu các file bên trong context:

~~~dockerfile
WORKDIR /app
COPY package.json package-lock.json ./
COPY src/ ./src/
~~~

Đường dẫn nguồn của `COPY` và `ADD` được giải quyết tương đối với context. Dockerfile không thể dùng `../secrets/prod.env` để vượt ra ngoài context và lấy file ở thư mục cha. Ranh giới context giới hạn tập đầu vào mà builder có thể truy cập.

Có thể chỉ định Dockerfile và context riêng:

~~~bash
docker build -f docker/Dockerfile -t orders-api:dev .
~~~

Trong ví dụ, Dockerfile nằm ở `docker/Dockerfile` nhưng context vẫn là thư mục hiện tại. Vị trí Dockerfile và vị trí context là hai khái niệm khác nhau.

### 2.2. Vì sao cần thu hẹp context?

Context càng rộng thì càng có nhiều file cần được builder xem xét. BuildKit có thể tối ưu việc truyền và chỉ yêu cầu dữ liệu cần thiết cho build graph, nhưng loại bỏ file không cần vẫn giúp giảm phạm vi truy cập và rủi ro.

Context quá rộng có thể gây ra:

- **Lộ dữ liệu:** file .env, token, private key hoặc cấu hình nội bộ được gửi đến builder.
- **Đóng gói nhầm:** lệnh `COPY . .` đưa file không cần vào image.
- **Tăng thời gian build:** dependency đã cài, output cũ và file lớn làm tăng chi phí xử lý.
- **Cache kém hiệu quả:** thay đổi file không liên quan có thể làm vô hiệu hóa cache của một số bước build.
- **Khó kiểm toán:** không rõ những file nào thực sự cần để tạo artifact.
- **Mở rộng phạm vi tin cậy:** remote builder hoặc dịch vụ build bên ngoài có thể nhận dữ liệu riêng tư không cần thiết.

Chỉ đưa vào context những file cần thiết để tạo artifact. Nếu source code riêng cần cho bước compile, chỉ gửi phần source cần thiết đến builder được tin cậy. Nếu build từ artifact đã biên dịch, không đưa toàn bộ source repository vào context.

### 2.3. Context, build stage, image và container

| Phạm vi | Nội dung | Câu hỏi cần kiểm soát |
|---|---|---|
| Build context | File đầu vào mà builder có thể tham chiếu | Builder được nhận dữ liệu nào? |
| Build stages/cache | Kết quả trung gian và cache của từng lệnh build | Dữ liệu có xuất hiện trong layer hoặc cache không? |
| Final image | Manifest, config và các layer được phát hành | Người pull image có thể đọc được gì? |
| Container filesystem | Image, writable layer và mount lúc chạy | Ứng dụng nhìn thấy và ghi được dữ liệu nào? |

Multi-stage build có thể loại source khỏi final image nhưng không có nghĩa source đã bị loại khỏi build context. Nếu builder cần source để compile, builder vẫn phải nhận source đó. Nếu yêu cầu là builder bên ngoài không được nhận mã nguồn, hãy build artifact trong môi trường được phê duyệt rồi tạo context chỉ chứa artifact cần phát hành.

## 3. Chọn build context có chủ đích

### 3.1. Dùng thư mục context nhỏ

Giả sử repository có cấu trúc:

~~~text
orders-service/
├── services/
│   └── api/
│       ├── Dockerfile
│       ├── package.json
│       ├── package-lock.json
│       └── src/
├── docs/
├── infrastructure/
├── scripts/
├── local-backups/
├── .git/
└── .env
~~~

Nếu API chỉ cần nội dung trong `services/api`, có thể dùng thư mục đó làm context:

~~~bash
docker build \
  -f services/api/Dockerfile \
  -t orders-api:dev \
  services/api
~~~

Context khi đó chỉ gồm nội dung bên trong `services/api`. Đường dẫn `COPY` vẫn được tính từ context, không tính từ vị trí Dockerfile. Cách này giảm nguy cơ gửi docs, backup, infrastructure hoặc file môi trường của toàn repository đến builder.

### 3.2. Khi cần context ở root repository

Một số monorepo cần shared library hoặc file build chung ở root. Khi đó có thể giữ root làm context nhưng phải khai báo ignore policy rõ ràng và chỉ copy các đường dẫn cần thiết:

~~~bash
docker build \
  -f services/api/Dockerfile \
  -t orders-api:dev \
  .
~~~

Trong Dockerfile, ưu tiên:

~~~dockerfile
COPY shared/contracts/ ./shared/contracts/
COPY services/api/package.json services/api/package-lock.json ./services/api/
COPY services/api/src/ ./services/api/src/
~~~

Tránh `COPY . .` nếu repository có nhiều dự án hoặc dữ liệu ngoài phạm vi build. Nếu build cần một phần khác của repository, hãy ghi rõ đường dẫn đó và review cùng context policy.

### 3.3. Không thể COPY file nằm ngoài context

Giả sử context là `services/api`. Dockerfile không thể copy `../shared/contracts` nếu đường dẫn đó nằm ngoài context. Cần chọn root context lớn hơn hoặc tổ chức lại build input để các file cần thiết nằm trong một context được kiểm soát.

Không nên mở rộng context lên toàn bộ ổ đĩa hoặc thư mục cha rộng chỉ để xử lý lỗi COPY. Hãy chọn thư mục nhỏ nhất chứa đủ build input.

## 4. Dùng .dockerignore

### 4.1. Vai trò của .dockerignore

File `.dockerignore` nằm ở gốc build context và mô tả những đường dẫn cần loại khỏi context. Docker đọc file này trước khi gửi hoặc cung cấp context cho builder.

Ví dụ:

~~~text
# Version control và metadata local
.git
.git/**
**/.git
**/.git/**

# Credential và cấu hình môi trường
.env
.env.*
!.env.example
**/.aws
**/.ssh
**/*_rsa
**/*_ed25519
**/*.pem
**/*.key
**/*.p12
**/*.pfx
**/secrets/
**/credentials/

# Dependency và output sinh ra
node_modules/
**/node_modules/
target/
**/target/
build/
**/build/
dist/
**/dist/
.venv/
**/__pycache__/

# Log, cache và file hệ điều hành
**/*.log
**/.cache/
coverage/
**/coverage/
.DS_Store
Thumbs.db

# Dữ liệu local không thuộc build
local-backups/
test-results/
tmp/
~~~

Danh sách trên là ví dụ. Cần điều chỉnh theo ngôn ngữ, framework và cấu trúc repository. Không sao chép máy móc nếu ứng dụng thực sự cần một thư mục có tên tương tự.

### 4.2. Pattern và thứ tự quy tắc

`.dockerignore` hỗ trợ pattern để khớp file và thư mục:

- Mỗi dòng thường là một pattern.
- Dòng bắt đầu bằng `#` được dùng làm comment.
- Dấu `!` phủ định quy tắc loại trừ trước đó để giữ lại file hoặc thư mục.
- Thứ tự quy tắc có ý nghĩa; quy tắc khớp cuối cùng quyết định trạng thái include/exclude.
- `**` có thể khớp nhiều cấp thư mục.
- Pattern được chuẩn hóa và xử lý theo quy tắc ignore của Docker.

Ví dụ giữ file mẫu nhưng loại file môi trường thật:

~~~text
.env
.env.*
!.env.example
~~~

Kết quả mong muốn là `.env` và các file `.env.*` bị loại, còn `.env.example` được giữ lại. File mẫu không được chứa credential thật.

Ví dụ loại log nhưng giữ một file metadata cần cho build:

~~~text
**/*.log
!build-metadata.log
~~~

Quy tắc phủ định phải được đặt sau quy tắc loại trừ tương ứng. Nếu thư mục cha đã bị loại, việc chỉ phủ định file con có thể chưa đủ; cần bảo đảm đường dẫn cha cũng được giữ lại theo đúng cấu trúc cần thiết.

### 4.3. Pattern thư mục và file con

Một pattern như:

~~~text
node_modules/
~~~

loại thư mục dependency theo quy tắc pattern của Docker. Có thể viết thêm:

~~~text
**/node_modules/
~~~

để diễn đạt rõ ý định loại thư mục này ở nhiều cấp. Hãy kiểm tra trên context thực tế vì pattern tương đối, dấu gạch chéo và thứ tự phủ định có thể làm kết quả khác dự đoán.

### 4.4. .dockerignore không quét nội dung file

`.dockerignore` khớp tên đường dẫn, không đọc nội dung để phát hiện password hoặc token. Nếu credential được ghi trong một file source vẫn được giữ lại, file đó vẫn có thể vào context.

Cần phối hợp:

- Quy tắc loại file theo đường dẫn.
- Secret scanning để tìm credential trong nội dung file.
- Review Dockerfile để phát hiện lệnh copy quá rộng.
- Quản lý secret riêng trong CI và BuildKit.
- Quyền truy cập phù hợp cho builder và build logs.

### 4.5. Dockerfile-specific ignore file

Có thể tạo ignore file riêng cho một Dockerfile bằng cách đặt tên theo mẫu:

~~~text
Dockerfile
Dockerfile.dockerignore
build.Dockerfile
build.Dockerfile.dockerignore
~~~

Khi build bằng một Dockerfile cụ thể, file ignore tương ứng với Dockerfile có thể được dùng và có mức ưu tiên cao hơn .dockerignore ở gốc context. Ví dụ, `build.Dockerfile.dockerignore` áp dụng cho `build.Dockerfile`.

Cách này hữu ích khi cùng repository có nhiều image cần tập file khác nhau. Cần kiểm tra quy tắc ignore của từng Dockerfile để tránh một build vô tình dùng policy rộng hơn dự kiến.

### 4.6. Dockerfile và .dockerignore có quy tắc riêng

Dockerfile và file .dockerignore được builder nhận để thực hiện build, nhưng Docker không cho phép copy chính hai file này vào image bằng `COPY` hoặc `ADD`. Nếu cần lưu metadata build, hãy tạo file metadata riêng và chỉ đưa nội dung an toàn vào context.

Không nên xem việc file bị hạn chế copy là lý do để chứa secret trong Dockerfile hoặc .dockerignore. Nội dung hai file này vẫn cần được review như một phần của build configuration.

## 5. Loại bỏ credential và dữ liệu nhạy cảm

### 5.1. Những file cần xem xét loại khỏi context

Tùy hệ thống, cần xem xét:

- File môi trường local như `.env`, `.env.production`.
- Private key SSH, TLS certificate có private key và keystore.
- Credential cloud như thư mục `.aws`, `.azure` hoặc cấu hình CLI.
- Token registry, package manager và source control.
- File cấu hình database chứa username/password.
- File dump database, backup, export dữ liệu khách hàng.
- Log có request header, session cookie hoặc dữ liệu cá nhân.
- File cấu hình IDE có thông tin máy hoặc đường dẫn cá nhân.
- File test fixture chứa dữ liệu thật.
- File tạm, core dump và memory dump.

Tên file không phản ánh đầy đủ độ nhạy cảm. Token có thể nằm trong file không có chữ secret trong tên; dữ liệu cá nhân có thể nằm trong CSV hoặc log thông thường.

### 5.2. Không đặt secret trong source hoặc file cấu hình mẫu

Không commit credential thật vào repository, kể cả repository private. Quyền truy cập repository có thể thay đổi, bản clone có thể được lưu lâu dài và lịch sử Git có thể giữ lại nội dung đã xóa khỏi working tree.

File mẫu nên dùng placeholder rõ ràng:

~~~dotenv
DATABASE_HOST=db
DATABASE_USER=app_user
DATABASE_PASSWORD=replace-at-deploy-time
~~~

Placeholder không được là mật khẩu mặc định có thể sử dụng thật. Secret production cần được cung cấp từ secret manager hoặc cơ chế runtime phù hợp.

### 5.3. Nếu secret đã lọt vào Git

Thêm file vào .dockerignore chỉ ngăn file được đưa vào build context ở các lần build sau. Nó không xóa secret khỏi Git history, bản clone, artifact hoặc log đã tồn tại.

Nếu credential đã bị commit hoặc gửi đến builder:

1. Thu hồi hoặc rotate credential theo quy trình của hệ thống.
2. Xác định repository, branch, commit, builder và pipeline đã nhận dữ liệu.
3. Kiểm tra image, build cache, artifact, log và bản lưu có liên quan.
4. Làm sạch lịch sử Git nếu chính sách yêu cầu, đồng thời phối hợp với người dùng các bản clone.
5. Bổ sung secret scanning và ngăn tái diễn.

Xóa file khỏi commit mới không làm credential cũ mất hiệu lực. Rotate secret là bước cần thiết khi có khả năng bị lộ.

## 6. Truyền secret an toàn vào build

### 6.1. Tránh ARG và ENV cho credential

Không truyền password hoặc token qua Dockerfile ARG hay ENV:

~~~dockerfile
ARG NPM_TOKEN
ENV NPM_TOKEN=$NPM_TOKEN
RUN npm config set //registry.example.com/:_authToken=$NPM_TOKEN
~~~

Cách làm này có thể để lại dữ liệu trong image configuration, build metadata, history, layer hoặc log tùy lệnh và builder. Build argument không phải cơ chế quản lý secret. ENV thường trở thành cấu hình của image và có thể được đọc bởi người có quyền inspect image.

Tương tự, không dùng lệnh RUN echo "$TOKEN" > ... rồi xóa file ở layer sau. Xóa ở layer mới không loại bỏ nội dung khỏi layer trước; các layer trước vẫn có thể được truy cập từ image hoặc cache.

### 6.2. Dùng BuildKit secret mount

BuildKit hỗ trợ mount secret tạm thời trong một lệnh RUN. Ví dụ Dockerfile:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM node:22 AS build
WORKDIR /app

COPY package.json package-lock.json ./

RUN --mount=type=secret,id=npmrc,target=/root/.npmrc,required=true \
    npm ci

COPY src/ ./src/
RUN npm run build
~~~

Cung cấp secret khi build:

~~~bash
docker build \
  --secret id=npmrc,src="$HOME/.npmrc" \
  -t orders-api:build .
~~~

Secret được mount tạm trong phạm vi lệnh RUN và không tự động được commit thành nội dung của layer. Dockerfile không cần copy file credential vào image.

Tuy nhiên, lệnh build vẫn có thể làm lộ secret nếu script in nội dung ra log, copy file mount vào thư mục khác, tạo config chứa token hoặc ghi credential vào cache/artifact. Cần kiểm tra công cụ package manager và script được thực thi trong bước đó.

### 6.3. Dùng SSH mount cho private dependency

Khi build cần clone private Git repository, BuildKit hỗ trợ SSH forwarding:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.21 AS source
RUN apk add --no-cache git openssh-client
RUN --mount=type=ssh \
    git clone git@github.com:example/private-library.git /src/private-library
~~~

Build với SSH agent:

~~~bash
docker buildx build --ssh default -t app:build .
~~~

SSH mount chuyển tiếp quyền sử dụng SSH agent trong bước build mà không cần copy private key vào image. Builder vẫn có thể sử dụng quyền của agent trong lúc lệnh chạy, vì vậy chỉ cấp key hoặc agent có phạm vi quyền tối thiểu và dùng builder đáng tin cậy.

### 6.4. Secret build và secret runtime

Build secret chỉ dành cho thao tác build. Nếu ứng dụng cần password hoặc token khi container chạy, hãy dùng Docker secrets, orchestrator secret, secret manager hoặc cơ chế runtime được tổ chức phê duyệt. Không đóng gói credential runtime vào image chỉ để ứng dụng có thể đọc được.

## 7. Dùng COPY có chọn lọc

### 7.1. Tránh COPY toàn bộ context

Cấu hình đơn giản:

~~~dockerfile
WORKDIR /app
COPY . .
RUN npm ci
~~~

có thể copy cả file không cần thiết nếu .dockerignore chưa đầy đủ. Một file local mới được thêm vào repository cũng có thể vô tình lọt vào image trong lần build sau.

Nên chỉ định rõ file cần thiết:

~~~dockerfile
WORKDIR /app

COPY package.json package-lock.json ./
RUN npm ci

COPY tsconfig.json ./
COPY src/ ./src/
COPY public/ ./public/

RUN npm run build
~~~

Cách này làm rõ dependency của build và giúp review dễ hơn. Cần cập nhật Dockerfile khi build thực sự cần thêm file cấu hình hoặc asset mới.

### 7.2. Sắp xếp lệnh để tận dụng cache

Đưa file dependency manifest vào trước source code thường giúp giữ cache của bước cài dependency khi source thay đổi:

~~~dockerfile
COPY package.json package-lock.json ./
RUN npm ci
COPY src/ ./src/
RUN npm run build
~~~

Nếu dùng `COPY . .`, một thay đổi ở README hoặc log có thể làm thay đổi input checksum của lệnh và khiến cache bị vô hiệu hóa, tùy cách viết Dockerfile và builder. .dockerignore và COPY chọn lọc giúp build ổn định hơn.

### 7.3. Multi-stage build để loại source khỏi image cuối

Ví dụ:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM node:22 AS build
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci
COPY src/ ./src/
COPY tsconfig.json ./
RUN npm run build

FROM node:22-alpine AS runtime
WORKDIR /app
ENV NODE_ENV=production
COPY package.json package-lock.json ./
RUN npm ci --omit=dev
COPY --from=build /app/dist/ ./dist/
USER node
CMD ["node", "dist/main.js"]
~~~

Builder stage có source cần để compile. Runtime stage chỉ nhận artifact và dependency cần thiết để chạy. Nhờ vậy, source code và toolchain không nằm trong final image nếu không được copy sang.

Multi-stage build không tự loại source khỏi build context. Nếu builder chạy từ remote service, phần source được dùng để compile vẫn cần được cung cấp cho builder. Nếu yêu cầu bảo mật không cho builder bên ngoài nhận source, cần dùng builder nội bộ được tin cậy hoặc chuyển sang build artifact trong môi trường đã được phê duyệt.

## 8. Các file thừa thường nên loại

### 8.1. Version control và metadata

Thường loại .git, file editor, cache và metadata local. Git metadata có thể làm context lớn, tiết lộ branch/commit nội bộ hoặc chứa dữ liệu trong lịch sử nếu toàn bộ thư mục được copy vào image.

Không nên loại file version hoặc manifest mà build thực sự cần. Nếu cần commit SHA để gắn nhãn image, truyền một giá trị metadata không nhạy cảm qua pipeline và ghi vào OCI label theo chính sách; không cần copy toàn bộ .git vào runtime image.

### 8.2. Dependency đã cài và output cũ

Thường loại node_modules, .venv, target, build, dist, coverage và cache được sinh ở local nếu Dockerfile tự cài hoặc build chúng trong container.

Tuy nhiên, nếu pipeline chủ đích build từ artifact đã biên dịch, thư mục artifact có thể là đầu vào cần thiết. Khi đó hãy dùng context riêng chứa đúng artifact thay vì loại bỏ theo một pattern chung.

### 8.3. Dữ liệu test và backup

Không đưa backup database, fixture chứa dữ liệu thật, file export hoặc dump vào context nếu không cần cho build. Dữ liệu này có thể lớn, chứa thông tin cá nhân hoặc credential, và không nên được đưa đến builder chỉ vì nằm cạnh source.

Nếu test cần fixture, hãy dùng dữ liệu tổng hợp hoặc một context kiểm thử riêng có quyền truy cập được kiểm soát.

## 9. Git context, remote builder và CI

### 9.1. Git context không làm mất yêu cầu kiểm soát

Build có thể dùng Git URL làm context thay vì thư mục local. Builder có thể lấy repository hoặc revision được chỉ định. Khi dùng Git context, cần xác định:

- Repository và revision nào được build.
- Builder có quyền truy cập repository nào.
- Credential truy cập Git được cấp bằng cơ chế nào.
- File nào được gửi hoặc checkout vào môi trường build.
- Build có dùng submodule hoặc Git LFS không.
- Kết quả build có thể truy ngược về commit nào.

Git context không tự động loại secret khỏi repository. File nhạy cảm đã được commit vẫn có thể nằm trong source được checkout.

### 9.2. Remote builder là một ranh giới tin cậy

Khi dùng remote BuildKit builder hoặc dịch vụ CI bên ngoài, cần xem xét dữ liệu context có thể được truyền tới hạ tầng đó. Việc context không nằm trong final image không có nghĩa builder không từng nhận dữ liệu.

Chỉ gửi những file cần thiết và chọn builder theo chính sách bảo mật. Với mã nguồn riêng, kiểm tra quyền truy cập, vị trí lưu cache, retention, logging, encryption và cách xóa dữ liệu build theo hợp đồng hoặc cấu hình dịch vụ.

### 9.3. Kiểm soát context trong CI

Pipeline nên:

1. Checkout đúng repository và commit đã được phê duyệt.
2. Tạo context hoặc workspace tối thiểu.
3. Áp dụng .dockerignore và ignore file riêng cho Dockerfile nếu có.
4. Chạy secret scanning trước build.
5. Cấp secret qua secret store/BuildKit mount.
6. Dùng builder có quyền tối thiểu và được kiểm soát.
7. Build với Dockerfile cụ thể và context path rõ ràng.
8. Quét image, kiểm tra layer và metadata trước khi push.
9. Lưu build provenance, commit SHA và digest.
10. Xóa workspace/cache theo retention policy khi không còn cần.

Không in biến môi trường hoặc lệnh có chứa token vào log CI. Masking log là lớp hỗ trợ, không phải lý do để truyền secret qua tham số command line hoặc ghi ra file trong context.

## 10. Kiểm tra nội dung build context

### 10.1. Review .dockerignore và Dockerfile

Trước build, review các câu hỏi:

- Context path có phải thư mục nhỏ nhất chứa đủ input không?
- Có file .env, private key, token, backup hoặc dump không?
- Có .git, dependency local, cache, log và output cũ không?
- Có rule phủ định nào vô tình đưa file nhạy cảm trở lại không?
- Dockerfile có dùng COPY . . không?
- Các lệnh ADD có lấy remote URL hoặc archive ngoài dự kiến không?
- Có bước nào in secret hoặc copy secret mount sang filesystem không?

### 10.2. Xem cấu hình build và file được giữ lại

Có thể dùng:

~~~bash
docker buildx build --progress=plain -f Dockerfile .
~~~

Log progress giúp nhận diện bước build và lỗi, nhưng không phải công cụ chứng minh không có secret. Tránh bật debug hoặc in toàn bộ environment trong pipeline nếu không cần.

Có thể dùng công cụ liệt kê file trước khi build:

~~~bash
find . -type f -not -path './.git/*' -print
~~~

Đây là danh sách working tree trên máy, chưa phải phép mô phỏng hoàn chỉnh quy tắc .dockerignore. Cần review pattern hoặc dùng công cụ kiểm tra context phù hợp với pipeline để xác minh file thực sự được giữ lại.

### 10.3. Secret scanning và kiểm tra image

Dùng secret scanner trên source, lịch sử commit và artifact theo chính sách của tổ chức. Scanner có thể phát hiện token hoặc private key đã biết định dạng, nhưng không bảo đảm phát hiện mọi bí mật. Kết hợp scanner với kiểm soát file, code review và quản lý secret tập trung.

Có thể inspect cấu hình image và history:

~~~bash
docker image inspect orders-api:build
docker history --no-trunc orders-api:build
~~~

Kiểm tra filesystem bằng container hoặc công cụ image analysis phù hợp. Những lệnh này hỗ trợ phát hiện file và metadata đã đóng gói, nhưng không thay thế kiểm tra layer, build cache và log của builder.

Nếu phát hiện credential trong image hoặc layer, coi credential có khả năng đã lộ: rotate/thu hồi, xây lại image sạch và kiểm tra các bản đã push. Chỉ xóa file ở layer mới không loại bỏ dữ liệu khỏi layer cũ.

## 11. Ví dụ .dockerignore theo ứng dụng

Một ví dụ cho Node.js service:

~~~text
# Git và IDE
.git
**/.git
.vscode/
.idea/

# Secret và file môi trường
.env
.env.*
!.env.example
**/*.pem
**/*.key
**/*.p12
**/*.pfx
**/.ssh/
**/.aws/
**/secrets/

# Dependency local
node_modules/
**/node_modules/

# Output và cache
dist/
build/
coverage/
.npm/
**/.cache/

# Log và file tạm
**/*.log
tmp/
local-backups/
test-results/
.DS_Store
Thumbs.db
~~~

Nếu Dockerfile chạy npm ci trong build stage, không cần đưa node_modules trên máy phát triển vào context. Nếu dist là artifact được pipeline build trước và Dockerfile chỉ copy artifact đó vào runtime image, cần bỏ rule dist/ hoặc tạo context riêng chỉ chứa artifact đã được phê duyệt.

Ví dụ cho dự án Java dùng Maven:

~~~text
.git
**/.git
.idea/
.vscode/
.env
.env.*
!.env.example
**/*.pem
**/*.key
**/*.p12
**/secrets/
target/
**/target/
**/*.log
local-backups/
test-results/
~~~

Nếu Dockerfile thực hiện Maven build từ source thì loại target cũ để tránh copy nhầm output từ máy phát triển. Nếu pipeline build JAR bên ngoài và context chỉ chứa JAR, hãy tạo context riêng và không áp dụng rule loại artifact cần thiết.

## 12. Bài thực hành: thu hẹp context và truyền secret an toàn

Bài thực hành dùng một dự án giả lập. Không sử dụng credential thật.

### Bước 1: quan sát context ban đầu

Tạo một thư mục lab có các file:

~~~text
context-lab/
├── Dockerfile
├── .dockerignore
├── package.json
├── package-lock.json
├── src/
│   └── main.js
├── .env
├── .env.example
├── notes.txt
├── debug.log
└── node_modules/
~~~

File .env và thư mục node_modules chỉ dùng dữ liệu giả hoặc nội dung trống. Không đặt password thật vào lab.

### Bước 2: viết .dockerignore

~~~text
.env
.env.*
!.env.example
.git
**/.git
node_modules/
**/node_modules/
**/*.log
notes.txt
~~~

Quy tắc này loại file môi trường thật, Git metadata, dependency local, log và ghi chú. File mẫu .env.example được giữ lại nhưng phải dùng placeholder.

### Bước 3: dùng COPY có chọn lọc

~~~dockerfile
FROM node:22-alpine
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci
COPY src/ ./src/
CMD ["node", "src/main.js"]
~~~

Dockerfile chỉ copy manifest và source cần chạy. Không dùng COPY . ..

### Bước 4: build và kiểm tra

~~~bash
docker build --no-cache -t context-lab:dev .
docker image inspect context-lab:dev
docker history --no-trunc context-lab:dev
~~~

Xác nhận build thành công. Kiểm tra filesystem image bằng công cụ phù hợp để bảo đảm .env, debug.log, notes.txt và node_modules local không xuất hiện trong image.

### Bước 5: thử BuildKit secret mount

Tạo một file cấu hình giả nằm ngoài context, ví dụ .npmrc ở thư mục home, rồi dùng:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM node:22-alpine
WORKDIR /app
COPY package.json package-lock.json ./
RUN --mount=type=secret,id=npmrc,target=/root/.npmrc,required=true \
    npm ci
COPY src/ ./src/
CMD ["node", "src/main.js"]
~~~

Build:

~~~bash
docker build \
  --secret id=npmrc,src="$HOME/.npmrc" \
  -t context-lab:secret .
~~~

Chỉ thực hiện nếu môi trường lab có package registry và file secret giả phù hợp. Không in nội dung secret trong lệnh hoặc log. Sau build, inspect image và history để xác nhận file secret không được copy vào layer; đồng thời review script để bảo đảm nó không ghi credential sang file khác.

### Bước 6: dọn dẹp

~~~bash
docker image rm context-lab:dev context-lab:secret
~~~

Xóa file credential giả sau khi hoàn tất theo cách phù hợp với hệ điều hành. Không dùng thao tác dọn dẹp lab trên image hoặc file của workload thật.

## 13. Lỗi thường gặp và cách xử lý

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Secret xuất hiện trong image | File không bị ignore hoặc bị COPY | Loại khỏi context, dùng secret mount và build lại |
| File vẫn vào context dù đã có .gitignore | .gitignore không áp dụng cho Docker | Tạo .dockerignore riêng |
| Docker báo không tìm thấy file khi COPY | File bị loại khỏi context hoặc đường dẫn tính sai | Kiểm tra context root, pattern và COPY source |
| .env.example cũng bị loại | Rule phủ định đặt sai thứ tự hoặc pattern rộng | Đặt !.env.example sau rule loại |
| Build context quá lớn | Dependency, output, backup hoặc repository metadata còn trong context | Thu hẹp context và bổ sung ignore |
| Build trên CI khác local | Context path, Dockerfile-specific ignore hoặc file sinh trong pipeline khác nhau | Kiểm tra command, context và ignore file được chọn |
| BuildKit secret không đọc được | Sai secret ID, source path hoặc quyền | Kiểm tra --secret và target mount |
| Token xuất hiện trong build log | Script hoặc package manager in credential | Tắt verbose, mask log và sửa lệnh không in secret |
| Secret bị lộ dù đã xóa file ở layer cuối | Layer trước vẫn chứa dữ liệu | Rotate secret và build image sạch từ đầu |
| Source không có trong runtime image nhưng builder vẫn nhận source | Multi-stage chỉ loại source khỏi final stage | Dùng builder được tin cậy hoặc build artifact ở môi trường phù hợp |

## 14. Checklist trước khi build và phát hành

- Context path là thư mục nhỏ nhất đủ cho build.
- .dockerignore tồn tại ở gốc context và được review.
- Dockerfile-specific ignore file được kiểm tra nếu dự án có nhiều Dockerfile.
- Credential, private key, token, file môi trường thật và backup bị loại khỏi context.
- .git, dependency local, cache, log và output không cần thiết được loại.
- Rule phủ định không vô tình đưa file nhạy cảm trở lại.
- Dockerfile dùng COPY chọn lọc và hạn chế COPY . ..
- Secret build được cấp bằng BuildKit secret hoặc SSH mount.
- Không truyền secret qua ARG, ENV, command line hoặc log.
- Builder từ xa được phê duyệt để xử lý source và credential.
- CI chạy secret scanning và kiểm tra context trước build.
- Multi-stage build chỉ đưa artifact cần thiết vào final image.
- Image, layer, history và cache được kiểm tra theo chính sách.
- Nếu credential từng bị lộ, đã rotate/thu hồi trước khi phát hành lại.
- Provenance ghi nhận source revision và build process mà không chứa secret.

## 15. Kết luận

Build context là tập hợp đầu vào mà Docker builder có thể sử dụng. Chọn context nhỏ và dùng .dockerignore giúp loại mã nguồn không cần thiết, credential, backup, dependency local, cache và file tạm trước khi chúng đi vào quy trình build. Các quy tắc phủ định cần được đặt và review cẩn thận; .gitignore không thay thế .dockerignore.

Secret không nên được truyền qua Dockerfile ARG/ENV hoặc ghi vào layer rồi xóa ở bước sau. Dùng BuildKit secret mount cho credential cần trong một lệnh build và SSH mount cho truy cập Git riêng tư. Những cơ chế này giảm nguy cơ lưu secret vào layer nhưng không ngăn script in hoặc sao chép secret ra log, artifact hay file khác.

COPY chọn lọc và multi-stage build giúp giảm nội dung final image. Tuy nhiên, source dùng để compile vẫn có thể đã được gửi đến builder. Nếu mã nguồn riêng không được phép rời khỏi một môi trường tin cậy, cần kiểm soát builder hoặc chuyển sang build artifact trong môi trường đã được phê duyệt. Kết hợp context tối thiểu, ignore policy, secret management, scanning, review Dockerfile và kiểm tra image sẽ giúp giảm rò rỉ dữ liệu trong chuỗi cung ứng container.
