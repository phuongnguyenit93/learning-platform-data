# Khả năng tái sử dụng stage và cách đặt tên stage trong Dockerfile

## 1. Mục tiêu và phạm vi

Dockerfile nhiều stage (multi-stage build) cho phép chia quá trình tạo image thành nhiều stage có mục đích riêng. Một stage có thể chuẩn bị dependency, stage khác chạy kiểm thử, stage tiếp theo biên dịch ứng dụng, còn stage cuối chỉ chứa các thành phần cần thiết để chạy production. Các stage có thể kế thừa từ stage trước hoặc lấy artifact từ stage khác.

Khả năng tái sử dụng stage giúp tránh lặp lại những bước chuẩn bị giống nhau, giữ các môi trường build và test nhất quán, đồng thời hỗ trợ tạo nhiều loại image từ cùng một source tree. Việc đặt tên stage rõ ràng giúp Dockerfile dễ đọc, dễ bảo trì và ít phụ thuộc vào thứ tự khai báo.

Bài học thuộc module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**, tập trung vào cách container đóng gói và cô lập ứng dụng thông qua image, layers, runtime, namespaces và cgroups, đồng thời phân biệt container với máy ảo. Người học thực hành xây dựng, phân phối và chạy image, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai. Multi-stage build góp phần tạo image runtime gọn, giảm thành phần không cần thiết và làm rõ đường đi từ mã nguồn đến artifact được triển khai.

Sau bài học, người học có thể:

- Giải thích stage trong Dockerfile và quan hệ phụ thuộc giữa các stage.
- Đặt tên stage bằng cú pháp AS và tham chiếu stage bằng tên.
- Tái sử dụng stage làm base cho stage khác hoặc lấy artifact qua COPY --from.
- Tạo các target build như test, build và runtime từ một Dockerfile.
- Phân biệt tái sử dụng stage với cache và layer dùng chung.
- Thiết kế Dockerfile nhiều stage dễ đọc, dễ bảo trì và phù hợp CI/CD.

## 2. Stage trong Dockerfile là gì?

Một stage bắt đầu bằng chỉ thị FROM. Các chỉ thị tiếp theo như WORKDIR, COPY, RUN, ENV, ARG, USER và các chỉ thị cấu hình khác được áp dụng trong stage đó cho đến khi gặp FROM tiếp theo hoặc kết thúc Dockerfile.

Ví dụ có hai stage:

~~~dockerfile
FROM golang:1.24-alpine
WORKDIR /src
COPY . .
RUN go build -o /out/server ./cmd/server

FROM alpine:3.21
COPY --from=0 /out/server /usr/local/bin/server
ENTRYPOINT ["/usr/local/bin/server"]
~~~

Stage đầu dùng image Go để biên dịch chương trình. Stage thứ hai dùng Alpine làm môi trường chạy và chỉ lấy file thực thi từ stage đầu. Compiler, source tree và các công cụ build không được đưa vào filesystem của stage cuối nếu không có chỉ thị sao chép chúng.

Mỗi FROM mở đầu một stage mới. Stage có thể bắt đầu từ:

- Một image nền trong registry, ví dụ alpine, nginx hoặc golang.
- Một stage đã khai báo trước đó trong cùng Dockerfile.
- Một image ngoài được tham chiếu trực tiếp bằng COPY --from.
- Một named build context được cung cấp cho builder trong các cấu hình build phù hợp.

Stage là đơn vị trong quá trình build. Nó không phải container đang chạy và tên stage không trở thành tên container hoặc tên image khi chạy ứng dụng.

## 3. Đặt tên stage bằng AS

### 3.1. Cú pháp cơ bản

Có thể đặt tên cho stage ngay sau image nền bằng từ khóa AS:

~~~dockerfile
FROM golang:1.24-alpine AS build
WORKDIR /src
COPY . .
RUN go build -o /out/server ./cmd/server
~~~

Trong ví dụ này, build là tên stage. Tên stage có thể được dùng ở các stage sau để kế thừa filesystem hoặc làm nguồn cho COPY --from.

Một số quy ước hữu ích:

- Dùng tên ngắn, mô tả đúng mục đích như deps, test, build, package, runtime.
- Viết tên stage bằng chữ thường để thống nhất và dễ nhận diện.
- Mỗi tên nên thể hiện một trách nhiệm chính.
- Tránh tên chung chung như stage1, temp hoặc final nếu có thể dùng tên cụ thể hơn.
- Không đặt tên trùng nhau; tên duy nhất giúp tham chiếu rõ ràng và tránh nhầm lẫn.

Tên stage là định danh dùng trong phạm vi Dockerfile. Nó không bắt buộc trùng với tên image hoặc tag mà người dùng đặt bằng tùy chọn -t.

### 3.2. Vì sao nên dùng tên thay cho chỉ số?

Docker cho phép tham chiếu stage theo vị trí số bắt đầu từ 0. Ví dụ:

~~~dockerfile
FROM golang:1.24-alpine
WORKDIR /src
COPY . .
RUN go build -o /out/server ./cmd/server

FROM alpine:3.21
COPY --from=0 /out/server /usr/local/bin/server
~~~

Cách dùng chỉ số hoạt động, nhưng khi thêm hoặc sắp xếp lại stage, chỉ số có thể thay đổi và tham chiếu dễ bị sai. Đặt tên stage làm ý định rõ hơn:

~~~dockerfile
FROM golang:1.24-alpine AS build
WORKDIR /src
COPY . .
RUN go build -o /out/server ./cmd/server

FROM alpine:3.21 AS runtime
COPY --from=build /out/server /usr/local/bin/server
~~~

Khi stage build được di chuyển trong Dockerfile, tham chiếu build vẫn giữ nguyên. Tên mô tả vai trò cũng giúp người đọc hiểu ngay file được lấy từ đâu.

### 3.3. Tên stage và tên target

Tên stage có thể được dùng với tùy chọn --target để yêu cầu builder dừng ở một stage cụ thể:

~~~bash
docker build --target build -t orders-api:build .
~~~

Ở đây build là tên stage và cũng là target được chọn. Tag orders-api:build là tên image đầu ra do người dùng đặt. Ba khái niệm cần phân biệt:

| Khái niệm | Ví dụ | Vai trò |
|---|---|---|
| Stage name | build | Định danh stage bên trong Dockerfile |
| Build target | --target build | Chọn stage cần build làm kết quả |
| Image tag | orders-api:build | Tên tham chiếu đến image được tạo |

## 4. Hai cách tái sử dụng stage

Có hai cách phổ biến để một stage sử dụng kết quả từ stage khác.

### 4.1. Dùng stage làm base bằng FROM

Một stage có thể bắt đầu từ stage đã đặt tên:

~~~dockerfile
FROM node:22-alpine AS base
WORKDIR /app
COPY package*.json ./
RUN npm ci

FROM base AS test
COPY . .
RUN npm test

FROM base AS build
COPY . .
RUN npm run build
~~~

Stage test và build đều kế thừa filesystem, WORKDIR và các thiết lập đã được tạo trong base. Dependency được cài một lần trong stage base, sau đó các stage con có thể sử dụng lại kết quả đó.

Khi dùng FROM base, stage mới bắt đầu từ trạng thái của base như một image nền. Các chỉ thị tiếp theo trong stage mới tiếp tục bổ sung hoặc thay đổi trạng thái đó. Việc thay đổi ở stage con không sửa ngược stage base hoặc stage anh em.

Cách này phù hợp khi nhiều stage cần chung một nền tảng, chẳng hạn:

- Dependency đã được cài.
- Bộ công cụ build và cấu hình compiler.
- Source code đã được chuẩn bị.
- Một bộ chứng thư hoặc tiện ích build dùng chung.
- Các thiết lập môi trường thống nhất cho test và build.

Cần lưu ý: nếu stage base chứa compiler, package manager hoặc công cụ kiểm thử, các stage kế thừa nó cũng mang theo những thành phần đó. Không nên dùng trực tiếp stage build làm runtime production nếu mục tiêu là giảm kích thước và bề mặt tấn công.

### 4.2. Lấy file từ stage bằng COPY --from

COPY --from sao chép tệp hoặc thư mục từ một stage khác mà không bắt buộc stage nhận phải kế thừa toàn bộ filesystem của stage nguồn.

~~~dockerfile
FROM golang:1.24-alpine AS build
WORKDIR /src
COPY . .
RUN go build -o /out/server ./cmd/server

FROM alpine:3.21 AS runtime
WORKDIR /app
COPY --from=build /out/server /app/server
ENTRYPOINT ["/app/server"]
~~~

Stage runtime bắt đầu từ Alpine độc lập. Nó chỉ lấy file /out/server từ stage build. Các thư mục source, compiler, cache và dependency chỉ phục vụ biên dịch không được sao chép vào runtime trừ khi có chỉ thị khác.

COPY --from có thể tham chiếu:

- Tên stage đã khai báo, ví dụ COPY --from=build.
- Chỉ số stage, ví dụ COPY --from=0.
- Tên image ngoài, ví dụ COPY --from=nginx:1.27-alpine.
- Named context được truyền cho builder trong trường hợp được hỗ trợ.

Đường dẫn nguồn trong stage được tính từ root filesystem của stage đó. Đường dẫn đích được tính theo WORKDIR hoặc là đường dẫn tuyệt đối. Hãy kiểm tra artifact thực sự nằm ở đâu trước khi sao chép.

### 4.3. Kết hợp FROM và COPY --from

Một Dockerfile có thể dùng cả hai cơ chế. FROM dùng chung nền tảng và dependency; COPY --from chuyển đúng artifact cần thiết sang một stage độc lập:

~~~dockerfile
FROM node:22-alpine AS base
WORKDIR /app
COPY package*.json ./
RUN npm ci

FROM base AS test
COPY . .
RUN npm test

FROM base AS build
COPY . .
RUN npm run build

FROM nginx:1.27-alpine AS runtime
COPY --from=build /app/dist/ /usr/share/nginx/html/
~~~

Stage test và build kế thừa dependency từ base. Stage runtime không kế thừa base mà sử dụng image nginx riêng, sau đó chỉ lấy thư mục kết quả build. Đây là một cách phân chia rõ ràng giữa môi trường phát triển/build và môi trường phục vụ nội dung production.

## 5. Mô hình Dockerfile nhiều stage có thể tái sử dụng

Một Dockerfile thực tế có thể tổ chức thành các stage theo vai trò:

~~~mermaid
flowchart TD
    A["base: runtime build tools và cấu hình chung"] --> B["deps: cài dependency"]
    B --> C["test: chạy unit/integration checks"]
    B --> D["build: biên dịch hoặc tạo artifact"]
    D --> E["runtime: image chạy production"]
    D --> F["debug: image có công cụ chẩn đoán"]
    C --> G["CI test target"]
    E --> H["Production image"]
    F --> I["Debug image"]
~~~

Mỗi stage có một trách nhiệm và các mối quan hệ được thể hiện qua FROM hoặc COPY --from. Một số stage có thể cùng kế thừa base hoặc deps; stage runtime chỉ nhận artifact cần thiết từ build.

### 5.1. Stage base

Stage base thường chứa cấu hình chung như WORKDIR, biến môi trường phục vụ build hoặc các tiện ích cần thiết. Không nên đưa mọi công cụ vào base chỉ vì tiện. Hãy xác định thành phần nào thực sự cần dùng chung và stage nào cần kế thừa chúng.

### 5.2. Stage deps

Stage deps chuẩn bị thư viện và package theo manifest/lock file. Tách bước này khỏi bước sao chép toàn bộ source giúp tận dụng build cache khi mã nguồn thay đổi nhưng dependency không đổi.

Ví dụ:

~~~dockerfile
FROM node:22-alpine AS deps
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci
~~~

Khi package manifest không đổi, builder có thể tái sử dụng kết quả cài dependency. Nếu manifest thay đổi, bước cài đặt được thực thi lại để phản ánh dependency mới.

### 5.3. Stage test

Stage test kế thừa dependency, sao chép source và chạy kiểm thử:

~~~dockerfile
FROM deps AS test
COPY . .
RUN npm test
~~~

Nếu test thất bại, lệnh build target test trả về lỗi và pipeline có thể dừng trước khi phát hành image. Stage test có thể cài thêm công cụ kiểm thử riêng nếu cần; những công cụ đó không phải tự động xuất hiện trong runtime stage.

### 5.4. Stage build

Stage build tạo artifact từ source:

~~~dockerfile
FROM deps AS build
COPY . .
RUN npm run build
~~~

Artifact có thể là thư mục dist, file binary, JAR, bundle frontend hoặc các file đã biên dịch khác. Cần xác định chính xác đầu ra để stage runtime có thể sao chép.

### 5.5. Stage runtime

Stage runtime bắt đầu từ image nền phù hợp với lúc chạy và chỉ sao chép artifact:

~~~dockerfile
FROM nginx:1.27-alpine AS runtime
COPY --from=build /app/dist/ /usr/share/nginx/html/
~~~

Với ứng dụng server, runtime có thể là JRE hoặc một image hệ điều hành tối giản có đủ thư viện runtime. Nên chạy bằng user không đặc quyền khi khả thi, cấu hình port và health check phù hợp, đồng thời tránh sao chép source hoặc compiler nếu ứng dụng không cần chúng khi chạy.

### 5.6. Stage debug

Có thể tạo stage debug riêng để thêm shell, curl, công cụ quan sát hoặc symbol phục vụ điều tra:

~~~dockerfile
FROM runtime AS debug
USER root
RUN apk add --no-cache curl
USER 101
~~~

Stage debug kế thừa runtime rồi bổ sung công cụ. Image production vẫn có thể được build từ target runtime và không cần chứa các tiện ích debug. Cần bảo đảm image debug cũng có chính sách quyền phù hợp và không được phát hành nhầm thay cho image production.

## 6. Ví dụ hoàn chỉnh: build, test và runtime cho ứng dụng Node.js

Ví dụ sau minh họa cách dùng chung dependency giữa test và build, sau đó chỉ đưa artifact frontend vào image nginx:

~~~dockerfile
# syntax=docker/dockerfile:1

FROM node:22-alpine AS deps
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci

FROM deps AS test
COPY . .
RUN npm test

FROM deps AS build
COPY . .
RUN npm run build

FROM nginx:1.27-alpine AS runtime
COPY --from=build /app/dist/ /usr/share/nginx/html/
~~~

Các quan hệ trong ví dụ:

- deps là stage chuẩn bị dependency.
- test kế thừa deps, bổ sung source và chạy test.
- build kế thừa deps, bổ sung source và tạo thư mục dist.
- runtime dùng nginx làm nền tảng riêng và chỉ sao chép dist từ build.

Build target test:

~~~bash
docker build --target test -t web-app:test .
~~~

Build target build để kiểm tra artifact:

~~~bash
docker build --target build -t web-app:build .
~~~

Build image runtime mặc định:

~~~bash
docker build -t web-app:1.0 .
~~~

Stage cuối cùng trong Dockerfile là runtime, vì vậy nếu không chỉ định --target, Docker build stage cuối làm kết quả. Trong pipeline, có thể chạy target test trước, sau đó build target runtime để tạo image phát hành. Nếu runtime stage không phụ thuộc test stage, việc build runtime không tự động chạy test; pipeline phải gọi target test như một bước riêng hoặc thiết kế quan hệ phụ thuộc phù hợp.

## 7. Chọn stage bằng --target

Tùy chọn --target chọn một stage làm kết quả build:

~~~bash
docker build --target test -t app:test .
docker build --target build -t app:build .
docker build --target runtime -t app:1.0 .
~~~

Điều này cho phép một Dockerfile hỗ trợ nhiều mục tiêu:

| Target | Mục đích | Thành phần đầu ra |
|---|---|---|
| deps | Kiểm tra hoặc cache dependency | Môi trường đã cài dependency |
| test | Chạy kiểm thử | Stage chứa source, dependency và kết quả test |
| build | Tạo artifact | Môi trường build và artifact |
| runtime | Phát hành production | Chỉ thành phần cần thiết để chạy ứng dụng |
| debug | Điều tra lỗi | Runtime cộng công cụ chẩn đoán |

Với BuildKit, builder chỉ xây dựng các stage cần thiết để tạo target được chọn và có thể bỏ qua stage không nằm trong dependency graph của target. Vì vậy, một stage test độc lập không nhất thiết được chạy khi build target runtime. Đây là lý do pipeline cần yêu cầu rõ các target kiểm thử.

Các builder cũ có thể xử lý stage theo cách khác, chẳng hạn thực hiện các stage đứng trước target dù target không phụ thuộc trực tiếp. Hành vi này là một trong những khác biệt giữa legacy builder và BuildKit; nên dùng BuildKit và kiểm tra phiên bản/cấu hình builder đang chạy.

## 8. Tái sử dụng stage và build cache

Tái sử dụng stage và cache có liên quan nhưng là hai khái niệm khác nhau.

- **Tái sử dụng stage** là thiết kế Dockerfile để một stage kế thừa hoặc lấy artifact từ stage khác.
- **Build cache** là cơ chế builder lưu kết quả bước build và dùng lại khi đầu vào tương ứng không thay đổi.
- **Layer dùng chung trong image** là nội dung filesystem có thể được nhiều image tham chiếu và tái sử dụng khi digest giống nhau.

Một stage được tham chiếu nhiều lần không có nghĩa mọi lệnh trong stage luôn được chạy lại. Builder có thể dùng cache nếu cache key và đầu vào phù hợp. Ngược lại, dù Dockerfile có stage dùng chung, thay đổi dependency manifest hoặc lệnh build có thể làm mất cache của các bước sau.

Ví dụ:

~~~dockerfile
FROM node:22-alpine AS deps
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci

FROM deps AS build
COPY . .
RUN npm run build

FROM deps AS test
COPY . .
RUN npm test
~~~

Cả build và test có thể dùng chung kết quả bước npm ci. Nếu package-lock.json thay đổi, bước cài dependency cần chạy lại. Nếu chỉ source thay đổi, builder có thể tái sử dụng cache cài dependency nhưng chạy lại bước COPY và lệnh build/test.

### 8.1. Sắp xếp chỉ thị để tận dụng cache

Các tệp dependency manifest thường thay đổi ít hơn source code. Vì vậy, nên sao chép manifest và cài dependency trước khi sao chép toàn bộ source:

~~~dockerfile
COPY package.json package-lock.json ./
RUN npm ci
COPY . .
RUN npm run build
~~~

Nếu dùng COPY . . trước npm ci, mọi thay đổi trong build context có thể làm mất cache của bước cài dependency, kể cả thay đổi ở tệp không liên quan đến dependency.

Tệp .dockerignore giúp loại node_modules, thư mục output, repository metadata, log và các tệp không cần khỏi build context. Điều này giảm dữ liệu phải gửi đến builder và tránh vô tình làm thay đổi cache do tệp cục bộ không liên quan.

### 8.2. Cache mount không phải artifact của stage

BuildKit hỗ trợ cache mount cho các package manager hoặc compiler cần cache tạm:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM node:22-alpine AS deps
WORKDIR /app
COPY package.json package-lock.json ./
RUN --mount=type=cache,target=/root/.npm npm ci
~~~

Cache mount giữ dữ liệu cache ngoài filesystem layer của image. Nó có thể tăng tốc build nhưng không được xem là dependency runtime và không được tự động sao chép vào image cuối. Artifact ứng dụng vẫn phải được tạo trong stage và chuyển sang stage tiếp theo bằng COPY --from nếu cần.

## 9. Dùng stage từ image ngoài và named context

### 9.1. COPY --from từ image ngoài

COPY --from không chỉ tham chiếu stage trong cùng Dockerfile. Nó có thể lấy file từ image ngoài:

~~~dockerfile
FROM alpine:3.21 AS runtime
COPY --from=nginx:1.27-alpine /etc/nginx/mime.types /etc/nginx/mime.types
~~~

Cách này hữu ích khi cần lấy một artifact hoặc file cấu hình đã có trong image khác mà không cần kế thừa toàn bộ image đó. Nên pin image theo tag ổn định hoặc digest phù hợp với chính sách chuỗi cung ứng để tránh kết quả build thay đổi ngoài dự kiến.

### 9.2. Named build context

BuildKit cho phép cung cấp named context khi chạy docker buildx build. Dockerfile có thể tham chiếu named context như một nguồn cho COPY --from trong các trường hợp được hỗ trợ.

Ví dụ minh họa:

~~~bash
docker buildx build --build-context docs=./documentation .
~~~

Trong Dockerfile:

~~~dockerfile
FROM nginx:1.27-alpine AS runtime
COPY --from=docs / /usr/share/nginx/html/docs/
~~~

Named context giúp tách nguồn tài liệu hoặc artifact phụ khỏi thư mục build context mặc định. Cần dùng đúng tên context được truyền khi build; nếu thiếu context, bước COPY tương ứng sẽ thất bại.

## 10. Stage, ARG và cấu hình nền tảng

### 10.1. ARG dùng trong FROM

ARG có thể được khai báo trước FROM để tham số hóa image nền:

~~~dockerfile
ARG NODE_IMAGE=node:22-alpine
FROM $NODE_IMAGE AS deps
ARG NODE_IMAGE
WORKDIR /app
~~~

Trong ví dụ này, stage sử dụng base image đã xác định rõ. Nếu cần chọn image nền theo build argument, giá trị ARG phải nằm trong phạm vi toàn cục trước FROM và được tham chiếu trong FROM. Để dùng giá trị đó trong RUN của stage, cần khai báo ARG lại bên trong stage.

Các stage kế thừa từ một stage có thể kế thừa các ARG đã khai báo trong stage cha theo quy tắc của Dockerfile. Hãy khai báo rõ những ARG cần dùng ở phạm vi stage để người đọc dễ theo dõi.

### 10.2. Nền tảng build và runtime

Khi build image đa nền tảng, có thể dùng các automatic platform ARG như BUILDPLATFORM, TARGETPLATFORM, TARGETOS và TARGETARCH với BuildKit. Một số công cụ biên dịch hỗ trợ cross-compile để stage build chạy trên nền tảng của builder nhưng tạo artifact cho nền tảng đích.

Ví dụ Go minh họa:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM --platform=$BUILDPLATFORM golang:1.24-alpine AS build
WORKDIR /src
COPY go.mod go.sum ./
RUN go mod download
COPY . .

ARG TARGETOS
ARG TARGETARCH
RUN CGO_ENABLED=0 GOOS=$TARGETOS GOARCH=$TARGETARCH go build -o /out/server ./cmd/server

FROM scratch AS runtime
COPY --from=build /out/server /server
ENTRYPOINT ["/server"]
~~~

Ở đây stage build chạy trên BUILDPLATFORM, còn TARGETOS và TARGETARCH xác định nền tảng artifact cần tạo. Stage runtime dùng scratch và chỉ nhận binary. Ví dụ giả định ứng dụng Go có thể biên dịch tĩnh với cấu hình đã chọn; ứng dụng cần thư viện native hoặc CGO có thể cần base image runtime và toolchain phù hợp.

## 11. Những lỗi thường gặp khi tái sử dụng stage

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| COPY --from không tìm thấy stage | Tên stage sai hoặc chưa được khai báo | Kiểm tra chính tả và thứ tự khai báo; dùng tên stage rõ ràng |
| Build target runtime không chạy test | Test stage không nằm trong dependency graph của runtime | Gọi riêng --target test trong pipeline hoặc thiết kế quan hệ cần thiết |
| Image cuối chứa compiler và source | Runtime kế thừa stage build thay vì image nền sạch | Tạo runtime stage riêng và COPY --from artifact cần thiết |
| Cache cài dependency thường xuyên bị mất | Sao chép toàn bộ source trước manifest hoặc build context quá rộng | Sao chép manifest trước, dùng .dockerignore |
| Stage con không tìm thấy file | Đường dẫn nguồn trong COPY --from không đúng | Kiểm tra WORKDIR, output path và filesystem của stage nguồn |
| Thêm stage làm tham chiếu sai | Dùng chỉ số stage thay vì tên | Dùng AS và COPY --from bằng tên |
| Stage kế thừa quá nhiều công cụ | Base stage gom cả build và runtime dependency | Chia stage theo mục đích và chỉ kế thừa phần cần thiết |
| Build target khác nhau tạo kết quả không nhất quán | Stage dùng ENV/ARG hoặc dependency không được cố định | Pin base image, lock dependency và khai báo cấu hình rõ |
| COPY --from image ngoài tải sai artifact | Đường dẫn hoặc tag image nguồn không đúng | Kiểm tra nội dung image nguồn và pin phiên bản/digest |

### 11.1. Stage test không tự chạy khi build runtime

Giả sử Dockerfile có test và runtime là hai nhánh cùng kế thừa deps:

~~~dockerfile
FROM deps AS test
COPY . .
RUN npm test

FROM nginx:1.27-alpine AS runtime
COPY --from=build /app/dist/ /usr/share/nginx/html/
~~~

Nếu runtime không phụ thuộc test, builder không cần thực hiện stage test để tạo runtime. CI nên chạy cả hai lệnh:

~~~bash
docker build --target test -t app:test .
docker build --target runtime -t app:1.0 .
~~~

Hoặc tổ chức dependency graph sao cho bước xác minh bắt buộc nằm trên đường phụ thuộc của target phát hành. Lựa chọn phụ thuộc yêu cầu pipeline và thời gian build.

### 11.2. Runtime vô tình kế thừa build toolchain

Nếu viết:

~~~dockerfile
FROM build AS runtime
COPY . .
ENTRYPOINT ["/app/server"]
~~~

Runtime kế thừa toàn bộ filesystem của build, bao gồm compiler, source và các công cụ có trong stage đó. Nếu muốn image cuối gọn, nên bắt đầu runtime từ image nền riêng rồi COPY --from=build các artifact cần thiết.

## 12. Quy trình thiết kế và kiểm tra Dockerfile nhiều stage

Có thể triển khai theo trình tự sau:

1. **Liệt kê artifact:** xác định đầu ra cần có cho test, build, runtime, debug hoặc migration.
2. **Nhóm dependency chung:** tìm những bước chuẩn bị mà nhiều stage cần dùng, chẳng hạn cài package hoặc tải module.
3. **Đặt tên stage theo vai trò:** dùng deps, test, build, runtime và debug thay cho chỉ số.
4. **Thiết kế quan hệ phụ thuộc:** dùng FROM stage để kế thừa trạng thái chung; dùng COPY --from để lấy đúng artifact.
5. **Giữ runtime tối thiểu:** bắt đầu từ base image phù hợp và chỉ sao chép file cần chạy.
6. **Tối ưu cache:** sao chép manifest trước source, giới hạn build context và dùng cache mount khi phù hợp.
7. **Xác định target:** quyết định pipeline cần build test, build artifact, runtime hay debug ở từng bước.
8. **Pin đầu vào:** cố định base image, dependency lock và nguồn artifact ngoài để build có thể truy vết.
9. **Kiểm tra image đầu ra:** inspect image, xác nhận user, entrypoint, CMD, kích thước và các file cần thiết.
10. **Thử chạy:** khởi chạy image runtime, kiểm tra health, log, signal và khả năng hoạt động trên nền tảng đích.

Các lệnh kiểm tra thường dùng:

~~~bash
# Xây dựng target kiểm thử
docker build --target test -t app:test .

# Xây dựng image runtime
docker build --target runtime -t app:1.0 .

# Xem tiến trình build chi tiết (Buildx)
docker buildx build --target runtime --progress=plain .
~~~

Buildx với BuildKit có thể cung cấp thông tin tiến trình build chi tiết. Có thể dùng --progress=plain để xem từng bước và xác định stage nào được thực thi hoặc lấy cache.

## 13. Checklist đặt tên và tái sử dụng stage

Trước khi hoàn tất Dockerfile, hãy kiểm tra:

- Mỗi stage có tên mô tả vai trò và không trùng nhau.
- Tham chiếu stage dùng tên thay cho chỉ số số học khi có thể.
- Các stage dùng chung dependency kế thừa từ stage phù hợp.
- Stage runtime chỉ nhận artifact cần thiết qua COPY --from.
- Build tool, test tool và source không bị đưa vào runtime ngoài ý muốn.
- Target test được gọi rõ ràng trong CI; không giả định build runtime tự chạy test.
- Cache được tối ưu bằng thứ tự COPY và build context hợp lý.
- ARG, ENV và platform được khai báo đúng phạm vi stage.
- Image ngoài và named context có nguồn rõ ràng, phiên bản có thể truy vết.
- Image cuối được kiểm tra và chạy thử trên nền tảng đích.

## 14. Kết luận

Stage trong Dockerfile chia quá trình build thành các môi trường có mục đích riêng. Đặt tên bằng AS giúp tham chiếu ổn định và dễ đọc. FROM stage cho phép stage mới kế thừa filesystem cùng cấu hình từ stage đã có; COPY --from lấy chọn lọc artifact từ stage hoặc image khác. Tùy chọn --target giúp tạo riêng image test, build, runtime hoặc debug từ cùng một Dockerfile.

Tái sử dụng stage giúp giảm lặp lại và chia sẻ các bước chuẩn bị, trong khi build cache giúp tránh thực thi lại những bước có đầu vào không đổi. Hai cơ chế này phối hợp nhưng không đồng nhất. Với BuildKit, chỉ các stage thuộc dependency graph của target được chọn mới cần build, vì vậy pipeline phải gọi target test rõ ràng nếu muốn bảo đảm kiểm thử đã chạy.

Một Dockerfile nhiều stage tốt có tên stage dễ hiểu, quan hệ phụ thuộc rõ ràng, cache hợp lý và runtime chỉ chứa thành phần cần thiết. Cách tổ chức này giúp build nhanh hơn, image phát hành gọn hơn, giảm bề mặt tấn công và làm cho quy trình CI/CD dễ kiểm soát.
