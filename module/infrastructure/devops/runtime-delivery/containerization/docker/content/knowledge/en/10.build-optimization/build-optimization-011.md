# Cân bằng số layer, độ rõ ràng và hiệu quả bộ nhớ đệm

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt **Dockerfile instruction**, **filesystem layer**, **image layer**, **BuildKit cache record** và **build context**; tránh đánh đồng “ít dòng Dockerfile” với “image tốt”.
- Giải thích vì sao vị trí của `COPY` và `RUN` ảnh hưởng đến khả năng tái sử dụng cache khi mã nguồn, lockfile hoặc base image thay đổi.
- Chọn khi nào nên **gộp lệnh** để tránh lưu dữ liệu trung gian vào layer, và khi nào nên **tách lệnh** để tăng độ rõ ràng, khả năng chẩn đoán và cache hit.
- Dùng `.dockerignore`, multi-stage build và `RUN --mount=type=cache` đúng mục đích để giảm chi phí build và kích thước image runtime.
- Đọc log BuildKit, `docker image history` và thống kê dung lượng để đo sự khác biệt thay vì chỉ đếm số layer.
- Nhận diện rủi ro liên quan tới cache CI, base image, dependency, dữ liệu nhạy cảm và khả năng tái lập bản dựng.

## 1. Bài toán tối ưu bản dựng không chỉ là “ít layer nhất”

Hãy xét một đội phát triển ứng dụng web. Dockerfile có thể tạo image chạy được nhưng mỗi lần sửa một file giao diện, pipeline lại phải cài toàn bộ dependency. Đội thử gộp tất cả lệnh vào một `RUN` thật dài để “giảm layer”; kết quả image có thể ít lớp hơn, nhưng build vẫn tốn thời gian, log khó đọc và lỗi khó khoanh vùng.

Ngược lại, nếu mọi thao tác nhỏ đều là một `RUN` riêng, image có thể giữ lại dữ liệu tạm của bước trước, làm tăng kích thước dù bước sau đã xóa file. Cả hai thái cực đều không tối ưu.

Trong Docker, cần cân bằng **ít nhất bốn mục tiêu**:

| Mục tiêu | Câu hỏi thực tế | Sai lầm thường gặp |
| --- | --- | --- |
| **Kích thước image cuối** | Image runtime cần tải và lưu bao nhiêu dữ liệu? | Chỉ đếm layer; xóa file ở layer sau rồi nghĩ byte cũ biến mất. |
| **Tốc độ build** | Thay đổi nhỏ có khiến bước tốn kém phải chạy lại không? | `COPY . .` quá sớm hoặc gộp mọi bước thành một khối không thể cache riêng. |
| **Độ rõ ràng và khả năng bảo trì** | Người khác có biết bước nào tải dependency, bước nào build và bước nào dọn dẹp? | `RUN` quá dài với thao tác không liên quan; xử lý lỗi khó truy vết. |
| **Tính tái lập và an toàn** | Một commit/lockfile có tạo artifact dự đoán được và không rò secret không? | Dùng tag trôi nổi, tải URL không kiểm tra, copy secret vào image/cache. |

Không có một ngưỡng cố định như “Dockerfile tối ưu phải có tối đa năm layer”. Quyết định hợp lý phụ thuộc ứng dụng, tần suất thay đổi, mạng registry, cấu hình builder và mục tiêu vận hành.

## 2. Hiểu đúng ba khái niệm: instruction, layer và cache

### 2.1. Instruction là lệnh trong Dockerfile

Ví dụ:

~~~dockerfile
FROM alpine:3.21
WORKDIR /app
COPY hello.txt ./hello.txt
RUN tr '[:lower:]' '[:upper:]' < hello.txt > upper.txt
CMD ["cat", "/app/upper.txt"]
~~~

Mỗi dòng như `FROM`, `WORKDIR`, `COPY`, `RUN`, `CMD` là một **instruction**. Không phải instruction nào cũng tạo thêm nội dung filesystem:

- `COPY` và `ADD` thường tạo thay đổi filesystem.
- `RUN` thực hiện lệnh trong môi trường build và có thể tạo hoặc thay đổi file.
- `ENV`, `CMD`, `ENTRYPOINT`, `EXPOSE`, `LABEL` chủ yếu cập nhật metadata/config.
- `WORKDIR` thiết lập thư mục làm việc và có thể làm xuất hiện thư mục mới nếu chưa tồn tại.

Vì vậy, **số instruction không nhất thiết bằng số filesystem layer**. Thông tin hiển thị ở `docker image history` còn bao gồm các mục lịch sử cấu hình không có layer filesystem.

### 2.2. Filesystem layer ghi lại thay đổi

Image OCI/Docker thường có các layer hệ thống tệp chỉ đọc, được kết hợp để tạo cái nhìn filesystem cuối cùng. Một layer có thể chứa file được thêm, sửa, hoặc chỉ dẫn xóa/che file (*whiteout*) từ layer trước.

~~~mermaid
flowchart TB
    A["Base image layers<br/>Alpine / thư viện"] --> B["Layer: COPY manifest"]
    B --> C["Layer: RUN cài dependency"]
    C --> D["Layer: COPY source"]
    D --> E["Layer: RUN biên dịch"]
    E --> F["Image runtime<br/>filesystem hợp nhất + config"]
~~~

Sơ đồ là mô hình khái niệm của một build đơn giản, không khẳng định mọi Dockerfile hay mọi backend luôn xuất ra chính xác năm layer. BuildKit có đồ thị nội bộ và các khả năng tối ưu riêng; cache record cũng không phải lúc nào ánh xạ một-một tới layer cuối cùng được phân phối.

**Hệ quả quan trọng:** Nếu layer A đã chứa file lớn, layer B xóa file đó, filesystem hợp nhất sẽ không còn hiển thị file nhưng byte của layer A vẫn có thể tồn tại trong image. Vì vậy nên tránh đưa dữ liệu trung gian/secret vào layer ban đầu, thay vì hy vọng xóa ở lệnh sau.

### 2.3. Cache của BuildKit là kết quả tính toán có thể tái sử dụng

BuildKit giải Dockerfile thành đồ thị thao tác và lưu các kết quả phù hợp để không phải tính lại bước có đầu vào tương đương. Các nguồn liên quan có thể gồm instruction, cấu hình môi trường build, snapshot đầu vào, nội dung file từ context và những tham số khác.

~~~mermaid
flowchart LR
    A["Base image"] --> B["COPY package manifest"]
    B --> C["RUN install"]
    C --> D["COPY mã nguồn"]
    D --> E["RUN build"]
    E --> F["Image cuối"]
    G["Sửa mã nguồn"] -. "Thường chỉ làm thay đổi<br/>các nút sau COPY source" .-> D
    H["Sửa lockfile"] -. "Làm thay đổi<br/>nhánh dependency và các bước sau" .-> B
~~~

Một cache hit có thể tiết kiệm thời gian cài package, compile hoặc truy xuất nội dung, ngay cả khi số layer cuối cùng không đổi. **Layer count** và **cache efficiency** là hai câu hỏi liên quan nhưng khác nhau.

## 3. Cache invalidation: điều gì làm một bước phải chạy lại?

Trong mô hình phổ biến:

1. Builder xét base image và các chỉ thị theo quan hệ phụ thuộc.
2. Với một `COPY`, nội dung/metadata file nguồn có liên quan đến checksum của bước.
3. Với một `RUN` thông thường, builder có thể tái sử dụng kết quả cũ nếu instruction và các đầu vào liên quan không thay đổi.
4. Khi một bước có kết quả mới, **những bước phụ thuộc vào kết quả ấy** có thể mất khả năng tái sử dụng cache.

Đừng hình dung cache đơn giản là “Docker so sánh chuỗi lệnh rồi luôn chạy lại nếu lệnh có tải mạng”. Ví dụ:

~~~dockerfile
FROM alpine:3.21
RUN apk add --no-cache ca-certificates
~~~

Nếu build lại và các đầu vào cache vẫn tương đương, bước `RUN apk add` có thể được lấy từ cache, **không truy cập lại kho package** chỉ vì bên ngoài có bản cập nhật. Do đó việc cập nhật dependency cần quy trình có chủ đích (pin version, cập nhật base image/lockfile, chính sách cache phù hợp).

### Trường hợp không nên suy luận quá mức

- **Thời gian sửa file (mtime)** tự nó thường không nằm trong checksum cache cho `ADD`/`COPY`; đổi timestamp không nhất thiết buộc builder chạy lại.
- Một `RUN` không khai báo nguồn dữ liệu bên ngoài theo cách builder theo dõi có thể vẫn cache hit dù registry/package server bên ngoài đã thay đổi.
- Cache key có thể phụ thuộc platform, giá trị `ARG`/`ENV` được sử dụng, snapshot stage trước và tùy chọn mount.
- Cache có thể bị xóa hoặc không được import trên một runner CI mới, dù Dockerfile không đổi.
- Kết quả khác nhau giữa lần build có cache và lần build sạch có thể là dấu hiệu build chưa tái lập; cần kiểm tra nguồn và dependency.

**Nguyên tắc:** Dùng cache để tăng tốc, nhưng **dùng lockfile/digest/chính sách nguồn** để quản lý tính tái lập. Cache không phải hệ thống đảm bảo dependency mới nhất hoặc an toàn nhất.

## 4. Thứ tự COPY/RUN: đặt đầu vào ít đổi trước

Ví dụ một dự án Node.js:

~~~text
service/
├── Dockerfile
├── package.json
├── package-lock.json
├── src/
│   └── server.js
└── .dockerignore
~~~

### 4.1. Cách sắp xếp kém hiệu quả khi source thay đổi thường xuyên

~~~dockerfile
FROM node:22-alpine
WORKDIR /app
COPY . .
RUN npm ci --omit=dev
CMD ["node", "src/server.js"]
~~~

Nếu chỉ sửa `src/server.js`, đầu vào của `COPY . .` thay đổi. Bước `RUN npm ci` phụ thuộc snapshot sau COPY nên có thể phải chạy lại dù `package-lock.json` không đổi. Điều này đặc biệt tốn kém khi dependency lớn hoặc mạng package registry chậm.

### 4.2. Cách sắp xếp thường hiệu quả hơn

~~~dockerfile
# syntax=docker/dockerfile:1
FROM node:22-alpine
WORKDIR /app

COPY package.json package-lock.json ./
RUN npm ci --omit=dev

COPY src/ ./src/
CMD ["node", "src/server.js"]
~~~

Khi chỉ sửa source:

- Bước copy manifest và bước cài dependency có thể **cache hit**.
- Bước copy source và mọi bước phụ thuộc source nhận dữ liệu mới.

Khi thay đổi lockfile:

- Bước cài dependency cần tính lại.
- Các bước phụ thuộc tiếp theo có thể phải tính lại vì snapshot nền thay đổi.

Đây là ví dụ minh họa, cần có `package-lock.json` đúng phiên bản npm và ứng dụng có thể chạy với chỉ những file được copy. Với monorepo, workspace hay package manager khác, các file cần copy trước bước install phải bao gồm **mọi manifest/lockfile/workspace config ảnh hưởng dependency**, không thể áp dụng máy móc đúng hai file.

### 4.3. Đừng tách COPY theo số file một cách cực đoan

Nguyên tắc không phải “mỗi file một COPY”. Nếu hai file luôn thay đổi cùng nhau hoặc cùng thuộc một nhóm dependency, gom chúng trong một instruction dễ đọc:

~~~dockerfile
COPY package.json package-lock.json ./
~~~

Ngược lại, file nội dung có tần suất đổi cao nên được copy **sau** các bước cài dependency đắt đỏ. Mục tiêu là chọn **ranh giới cache hữu ích**, không phải tối đa số lệnh COPY.

## 5. Khi nào nên gộp nhiều thao tác vào một RUN?

Gộp lệnh có ý nghĩa khi các thao tác **phụ thuộc chặt**, cần dọn dữ liệu trung gian trong cùng filesystem snapshot hoặc cần cùng một trạng thái package index.

### 5.1. Ví dụ Debian/Ubuntu: cập nhật danh mục và cài package cùng bước

~~~dockerfile
FROM debian:bookworm-slim
RUN apt-get update \
    && apt-get install -y --no-install-recommends ca-certificates curl \
    && rm -rf /var/lib/apt/lists/*
~~~

Lý do:

- `apt-get update` tải package index mà `apt-get install` cần.
- Đặt chúng **trong cùng RUN** giúp tránh reuse một lớp index cũ trong khi lệnh install phía sau dùng dữ liệu không còn phù hợp.
- Xóa `/var/lib/apt/lists/*` trong **cùng RUN** tránh giữ danh mục tải xuống trong layer đã ghi vào image.
- `--no-install-recommends` giới hạn package kéo theo khi phù hợp.

Không nên tách thành ba `RUN` chỉ để từng câu lệnh trông ngắn hơn:

~~~dockerfile
# Mẫu kém hiệu quả cho nhiều tình huống
RUN apt-get update
RUN apt-get install -y curl
RUN rm -rf /var/lib/apt/lists/*
~~~

Ở ví dụ tách, dữ liệu danh mục có thể tồn tại trong layer trước dù bước sau đã xóa; nguy cơ tái dùng index lỗi thời cũng cao hơn.

**Ghi chú:** Cấu hình cache mount APT, quyền user, hệ thống package và base image có thể thay đổi cách xử lý package index. Ví dụ trên là mẫu cơ bản, không đảm bảo image luôn được cập nhật hay phù hợp mọi distro.

### 5.2. Ví dụ Alpine: dùng tính năng của package manager

~~~dockerfile
FROM alpine:3.21
RUN apk add --no-cache ca-certificates curl
~~~

`apk add --no-cache` là cách thường dùng để tránh lưu package index theo dạng cache thường trực vào filesystem image. Không cần copy nguyên mẫu `apt-get` sang Alpine vì mỗi package manager có cơ chế khác nhau.

### 5.3. Khi cần giải nén/xóa file tạm, tránh trải qua nhiều layer

Ví dụ giả định một archive đã được đưa vào stage:

~~~dockerfile
FROM alpine:3.21
COPY bundle.tar.gz /tmp/bundle.tar.gz
RUN mkdir -p /opt/app \
    && tar -xzf /tmp/bundle.tar.gz -C /opt/app \
    && rm /tmp/bundle.tar.gz
~~~

**Lưu ý:** Dù lệnh extract và xóa nằm chung `RUN`, file `bundle.tar.gz` đã được `COPY` vào **layer trước** nên byte của archive vẫn có thể tồn tại trong image. Nếu archive lớn, cần dùng chiến lược khác như:

- Multi-stage: archive chỉ tồn tại trong stage chuẩn bị; stage runtime chỉ `COPY --from` các file cần thiết.
- `ADD` cho một archive **tar cục bộ** được kiểm tra, nếu muốn tự giải nén mà không lưu một bản archive riêng trong filesystem cuối.
- Cơ chế mount/build context phù hợp của BuildKit khi có yêu cầu cao hơn về tối ưu artifact.

**Bài học quan trọng:** “Gộp lệnh xóa vào cùng RUN” chỉ thu hồi file **được tạo trong cùng layer đó**; nó không xóa ngược byte đã được ghi vào layer trước.

## 6. Khi nào nên tách RUN thành các bước độc lập?

Gộp toàn bộ Dockerfile vào một lệnh `RUN` cũng có nhược điểm:

~~~dockerfile
# Mẫu minh họa không nên áp dụng máy móc
RUN install-system-deps \
    && install-app-deps \
    && compile-app \
    && run-tests \
    && copy-artifacts \
    && clean-everything
~~~

Đây là **pseudocode**, các tên lệnh không phải công cụ có sẵn. Một thay đổi nhỏ trong source có thể khiến toàn bộ khối được thực thi lại và log rất khó phân chia nguyên nhân thất bại.

Nên tách theo **đơn vị thay đổi và chi phí**:

~~~dockerfile
# Mẫu ý tưởng cho một dự án thực sự có các script tương ứng
COPY package.json package-lock.json ./
RUN npm ci

COPY src/ ./src/
RUN npm run build
RUN npm test
~~~

Khi chỉ sửa source, bước cài dependency thường được reuse; build và test chạy lại theo dữ liệu mới. Đặt `npm test` trong Dockerfile hay ở pipeline riêng là quyết định thiết kế: nhiều đội chạy test ở một stage build riêng để tránh đưa test tools và artifact vào image runtime.

| Nên gộp | Nên tách |
| --- | --- |
| Cập nhật package index và cài package cần index đó. | Cài dependency không phụ thuộc source và biên dịch source thường thay đổi. |
| Tạo file tạm, xử lý và dọn file **trong cùng bước**. | Kiểm thử và đóng gói có đầu vào/chu kỳ thay đổi khác nhau, khi cách tách giúp cache và quan sát. |
| Các thao tác tạo một artifact không có ý nghĩa ở trạng thái trung gian. | Các bước đắt đỏ và độc lập mà kết quả có thể tái sử dụng. |
| Chuỗi thao tác ngắn, dễ kiểm tra lỗi và cùng một mục tiêu. | Các bước mang trách nhiệm khác nhau hoặc cần log, số liệu riêng. |

**Tiêu chí quyết định:** Tách khi cache reuse hoặc độ rõ ràng mang lại lợi ích; gộp khi cần tránh lưu dữ liệu trung gian và các thao tác là một đơn vị logic. Không dùng một quy tắc duy nhất cho mọi Dockerfile.

## 7. Multi-stage build: tối ưu thứ được phân phối, không chỉ lớp build

Khi một ứng dụng cần compiler, test framework hay hàng trăm package để build nhưng chỉ cần artifact để chạy, **multi-stage build** thường hiệu quả hơn việc cố gộp nhiều `RUN` trong một stage.

Ví dụ ứng dụng frontend có các script `npm ci` và `npm run build` thực sự tạo thư mục `dist/`:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM node:22-alpine AS build
WORKDIR /src

COPY package.json package-lock.json ./
RUN npm ci
COPY . .
RUN npm run build

FROM nginx:alpine AS runtime
COPY --from=build /src/dist/ /usr/share/nginx/html/
EXPOSE 80
~~~

Đây là **mẫu dành cho dự án có công cụ build tạo `dist/`**, không phải image chạy được nếu source/manifest chưa có. Khi triển khai cần xét cấu hình Nginx, route SPA, cổng, user, phiên bản base image và pin digest.

~~~mermaid
flowchart LR
    A["Build stage<br/>Node/npm, source, tests, build cache"] -->|"COPY --from=build /src/dist"| B["Runtime stage<br/>Nginx + file tĩnh"]
    C["node_modules / compiler / file tạm"] -. "Không tự chuyển sang stage cuối" .-> B
~~~

Lợi ích:

1. **Giảm phạm vi image runtime:** chỉ chuyển artifact và những runtime dependency cần thiết.
2. **Giữ build tools ra khỏi image cuối** nếu stage cuối không kế thừa build stage.
3. **Giảm bề mặt tấn công và dữ liệu phân phối**, khi base runtime phù hợp.
4. **Tái sử dụng cache cho bước cài dependency** trong build stage.

**Cẩn thận:** Stage build/cache có thể vẫn tồn tại trên builder dưới dạng dữ liệu cache. Multi-stage không có nghĩa secret được COPY vào build stage trở nên an toàn để lộ trong máy build, registry cache hay log. Đừng đưa bí mật vào image ở bất kỳ stage nào.

## 8. Giảm build context với .dockerignore

Một số nguyên nhân khiến build chậm không nằm trong layer mà nằm ở **dữ liệu gửi cho builder**: repository lớn, `node_modules` local, log, artifact cũ, thư mục `.git` hoặc dataset không liên quan.

Ví dụ `.dockerignore` đặt tại root của build context:

~~~dockerignore
.git
node_modules
dist
coverage
*.log
.env
.env.*
secrets/
tmp/
~~~

Tác dụng:

- Loại file không cần thiết khỏi context được cấp cho builder.
- Giảm nguy cơ `COPY . .` kéo nhầm file phát triển và credential.
- Hạn chế nguồn thay đổi thường xuyên làm mất cache khi chúng không phải đầu vào build hợp lệ.

**Không copy mù quáng ví dụ này:** Nếu đang build từ artifact `dist/` đã tạo sẵn, đừng ignore `dist` rồi dùng `COPY dist/ ...`. Nếu builder cần metadata Git, cần đánh giá riêng cách cấp nguồn và giới hạn bảo mật. Hãy đọc Dockerfile thực tế và chỉ ignore những gì không cần.

### Thư mục chứa Dockerfile không đồng nghĩa root của context

~~~bash
docker build -f deploy/Dockerfile -t myapp:test .
~~~

Trong lệnh này, `deploy/Dockerfile` là file mô tả build nhưng dấu `.` ở cuối vẫn là build context. `COPY package.json ...` đọc từ context, **không mặc định từ thư mục `deploy/`**. Đây là điểm cần xác nhận trước khi kết luận rằng thay đổi một file đã làm cache miss.

## 9. BuildKit cache mount: tái sử dụng dữ liệu tải về mà không đóng gói vào image

Một cache hit hoàn toàn giúp bỏ qua một bước build; **cache mount** lại hữu ích khi bước build **vẫn phải chạy** nhưng package manager có thể tận dụng nội dung đã tải trước đó.

Ví dụ với npm trong một stage build:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM node:22-alpine
WORKDIR /app

COPY package.json package-lock.json ./
RUN --mount=type=cache,target=/root/.npm \
    npm ci --cache /root/.npm --prefer-offline

COPY src/ ./src/
CMD ["node", "src/server.js"]
~~~

Trong ví dụ:

- `RUN --mount=type=cache,target=/root/.npm` yêu cầu BuildKit cấp vùng cache dùng ở thời điểm chạy bước RUN.
- npm có thể tái sử dụng tarball/metadata trong cache khi lockfile hoặc bước install thay đổi.
- Nội dung cache mount **không phải mặc nhiên là một phần của filesystem layer cuối**.
- Nếu builder mới hoặc cache đã bị dọn, bước install phải vẫn hoạt động được khi có quyền truy cập registry phù hợp.

**Không nhầm hai lớp cache:**

| Loại cache | Cache hit nghĩa là gì? | Khi nào hữu ích? |
| --- | --- | --- |
| **Cache kết quả bước BuildKit** | Builder có thể bỏ qua toàn bộ bước và dùng lại kết quả trước. | Instruction và đầu vào không đổi. |
| **Cache mount (ví dụ npm)** | Bước có thể chạy lại nhưng dùng dữ liệu tải được từ lần trước. | Lockfile thay đổi ít, package mới/chung có thể tái sử dụng. |

Cache mount là **trạng thái mutable** của builder, không phải nguồn dữ liệu bất biến cần tin cậy tuyệt đối. Cơ chế chia sẻ và khóa cache giữa các job có thể cần các tùy chọn như `sharing=locked` cho công cụ không an toàn khi truy cập đồng thời. Không giả định cache mount luôn tồn tại hay luôn được export giống layer cache.

### Các ví dụ package manager khác

Với Go, một stage có thể dùng:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM golang:1.25-alpine AS build
WORKDIR /src
COPY go.mod go.sum ./
RUN --mount=type=cache,target=/go/pkg/mod \
    go mod download
COPY . .
RUN --mount=type=cache,target=/root/.cache/go-build \
    go build -o /out/app .
~~~

Mẫu yêu cầu module Go hợp lệ và toolchain/base image phù hợp. Nó cho thấy có thể **tách module download khỏi thay đổi source**, đồng thời tận dụng cache của module và compiler. Cần cân nhắc version Go phù hợp với `go.mod` và mục tiêu kiến trúc.

Không dùng cùng một target cache mount cho mọi package manager: mỗi công cụ có đường dẫn và quy tắc khóa khác nhau.

## 10. Tối ưu cache trong CI/CD: local, registry và phạm vi tin cậy

Trên máy lập trình viên, builder thường giữ cache qua các lần build. Trong CI, mỗi job có thể chạy trên runner mới, khiến việc tái sử dụng cache cục bộ không còn. BuildKit/Buildx hỗ trợ các cách **import/export cache** cho những môi trường phù hợp.

Một ví dụ dùng cache registry:

~~~bash
# CHỈ LÀ MẪU: cần đăng nhập, registry thật và quyền push;
# không chạy nguyên xi vì địa chỉ example.invalid là placeholder.
docker buildx build \
  --cache-from type=registry,ref=registry.example.invalid/team/app:buildcache \
  --cache-to type=registry,ref=registry.example.invalid/team/app:buildcache,mode=max \
  --tag registry.example.invalid/team/app:1.0 \
  --push \
  .
~~~

Đặc điểm cần nhớ:

- `--cache-from` yêu cầu builder thử dùng dữ liệu cache từ nơi lưu trữ bên ngoài.
- `--cache-to` xuất dữ liệu cache khi build thành công, trong giới hạn backend/driver hỗ trợ.
- `mode=max` có thể lưu cache cho nhiều bước/stage hơn `mode=min`, đổi lại tốn dung lượng và có thể làm tăng phạm vi dữ liệu được lưu.
- `--push` đưa image kết quả lên registry; ví dụ này **không dành cho việc chạy lab local**.

**Điều kiện:** Dockerfile frontend, Buildx driver, image store và registry phải hỗ trợ kiểu exporter/importer được chọn. Một số cấu hình Docker driver cần containerd image store để hỗ trợ các cache backend cụ thể; đừng sao chép lệnh trên rồi giả định chạy được ở mọi Docker Desktop/Engine.

### Không đưa cache từ nguồn không tin cậy vào build nhạy cảm

Cache registry hoặc cache giữa các nhánh có thể bị chỉnh sửa bởi tài khoản có quyền ghi. Với CI/CD, cần giới hạn:

- Ai được **đẩy cache** cho nhánh phát hành và ai được **import cache**.
- Việc dùng chung cache giữa job chạy mã không tin cậy và job có quyền ký/push artifact.
- Thời gian lưu, dung lượng, chính sách dọn cache và khả năng truy vết.
- Đặc quyền của runner, quyền registry và credentials.

Cache không phải chữ ký, attestation hay bằng chứng image sạch. Cần kết hợp lockfile, source verification, SBOM, provenance, quét lỗ hổng và chính sách phát hành.

## 11. Bảo mật secret khi tối ưu cache và layer

Một anti-pattern nguy hiểm:

~~~dockerfile
# KHÔNG LÀM: secret có thể tồn tại trong image layer/history/cache
FROM alpine:3.21
COPY access-token.txt /tmp/access-token.txt
RUN echo "using secret" && rm /tmp/access-token.txt
~~~

Vì `COPY` đã tạo một filesystem layer chứa file secret, xóa ở layer sau không bảo đảm bí mật biến mất khỏi image hoặc dữ liệu build. Tương tự, đưa token bằng `ARG` hoặc `ENV` có thể làm lộ giá trị qua metadata, logs hoặc lịch sử.

Với BuildKit, sử dụng **secret mount** cho bước cần secret trong quá trình build:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.21
RUN --mount=type=secret,id=build_credential \
    test -s /run/secrets/build_credential
~~~

Lệnh `RUN` trên chỉ minh họa rằng secret có thể xuất hiện **tạm thời trong bước build**; build sẽ thất bại nếu không cấp secret phù hợp. Nó không in giá trị secret hoặc lưu vào artifact.

Một workflow thực tế có thể cấp bằng tham số `docker build --secret id=build_credential,src=...` với file ngoài context và chính sách secret của CI; tránh copy file secret vào context chỉ để build.

### Secret và cache invalidation

Nội dung của BuildKit secret mount **thường không tự được đưa vào cache key** của bước `RUN`. Nếu secret thay đổi, một bước cache hit có thể không chạy lại. Đây là tính chất cần hiểu, không phải bug mà ta nên “sửa” bằng cách ghi secret vào `ARG`.

Nếu đầu ra build phải thay đổi khi một credential hoặc cấu hình bảo mật đổi, hãy thiết kế đầu vào **không nhạy cảm** để kiểm soát cache invalidation hoặc tổ chức lại pipeline. Tuyệt đối không in secret ra log, không viết secret vào package cache và không lưu bí mật trong image final.

## 12. Đo lường: cache hit, thời gian, size và dung lượng chia sẻ

Một thay đổi Dockerfile chỉ nên được gọi là tối ưu khi giải quyết được mục tiêu cụ thể. Hãy đo trước và sau trên cùng điều kiện:

~~~bash
# Quan sát bước nào thực thi, bước nào sử dụng cache
docker build --progress=plain -t myapp:measure .

# Xem image và lịch sử lớp
docker image ls myapp
docker image history myapp:measure
docker image inspect --format 'Size={{.Size}} Layers={{json .RootFS.Layers}}' myapp:measure

# Đọc thống kê storage của Docker Engine
docker system df --verbose
~~~

`myapp`, `myapp:measure` chỉ là tham chiếu minh họa; bạn cần có Dockerfile và context phù hợp. Khi có Buildx builder, `docker buildx du` có thể giúp xem dung lượng build cache theo backend đang chọn.

### Không nhầm các loại kích thước

| Chỉ số | Diễn giải | Điểm dễ nhầm |
| --- | --- | --- |
| `SIZE` từ `docker image ls` | Kích thước image được Docker báo cáo. | Không phải số byte duy nhất trên đĩa nếu nhiều image chia sẻ layer. |
| `RootFS.Layers` | Danh sách DiffID của filesystem layers. | Không phải danh sách mọi instruction hoặc mọi cache record. |
| `docker image history` | Các mục lịch sử và size được báo theo image. | Một số instruction chỉ thay đổi metadata; lịch sử không ánh xạ 1-1 với layer. |
| `docker system df --verbose` | Dung lượng Docker theo loại đối tượng, khả năng chia sẻ/tái sử dụng. | Cách tính phụ thuộc storage/backend; không hoàn toàn bằng dung lượng ổ đĩa host. |
| `docker buildx du` | Dung lượng cache của builder được chọn. | Build cache có thể tồn tại dù image cuối đã được xóa hoặc không còn tag. |
| Thời gian build | Tổng thời gian thực trên một runner, với mạng/cache cụ thể. | Build lạnh, build nóng, CPU và network khác nhau cho số đo rất khác. |

### Một thí nghiệm đo hợp lý

Lặp lại cùng một phép thử:

1. **Build lạnh**: builder không có cache phù hợp (hoặc cache không được import).
2. **Build nóng**: lặp lại y hệt mà không thay source.
3. **Chỉ sửa mã ứng dụng**: kỳ vọng cache dependency còn hiệu lực.
4. **Chỉ sửa lockfile/manifest**: kỳ vọng bước cài dependency được tính lại.
5. **Đổi base image hoặc platform**: đánh giá lại phạm vi cache và output.

Ghi lại thời gian, các bước `CACHED`/executed, image size, mạng package registry và mức sử dụng cache. Tránh dùng một phép đo duy nhất trong điều kiện CI runner/network không ổn định để đưa ra kết luận tuyệt đối.

## 13. Thực hành tự chứa: thấy rõ cache hit/miss bằng hai file văn bản

Bài lab này chỉ cần Docker Engine Linux và image `alpine:3.21`. Không cần cài Node/Go lên máy local. Hãy làm trên Docker Engine **local hoặc môi trường lab được phép**, tránh context production.

### Bước 1 — Tạo build context

Trong thư mục mới `layer-cache-lab/`, tạo bốn file:

~~~text
layer-cache-lab/
├── Dockerfile
├── deps.txt
├── app.txt
└── .dockerignore
~~~

Nội dung `deps.txt`:

~~~text
dependency-set-v1
~~~

Nội dung `app.txt`:

~~~text
hello-app-v1
~~~

Nội dung `.dockerignore`:

~~~dockerignore
.git
*.log
tmp/
~~~

### Bước 2 — Viết Dockerfile có hai ranh giới cache rõ ràng

~~~dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.21
WORKDIR /work

# Phần này tương tự bước xử lý dependency ít đổi
COPY deps.txt ./deps.txt
RUN tr '[:lower:]' '[:upper:]' < deps.txt > deps-result.txt

# Phần này tương tự bước xử lý mã ứng dụng hay đổi
COPY app.txt ./app.txt
RUN cat deps-result.txt app.txt > result.txt

CMD ["cat", "/work/result.txt"]
~~~

Ý tưởng:

- `RUN tr ...` mô phỏng thao tác phụ thuộc vào `deps.txt` nhưng không phụ thuộc `app.txt`.
- `RUN cat ...` tạo artifact cuối, phụ thuộc cả kết quả dependency và source.
- Tách các bước này **làm ví dụ cache** chứ không nhằm giảm số layer tối đa.

### Bước 3 — Build lần đầu

Trong thư mục chứa `layer-cache-lab/`:

~~~bash
docker build --progress=plain -t layer-cache-lab:1.0 ./layer-cache-lab
docker run --rm layer-cache-lab:1.0
~~~

Đầu ra ứng dụng sẽ tương tự:

~~~text
DEPENDENCY-SET-V1
hello-app-v1
~~~

Lần build đầu có thể cần tải Alpine từ registry; những bước chưa có cache sẽ thực thi.

### Bước 4 — Build lại không đổi input

~~~bash
docker build --progress=plain -t layer-cache-lab:1.0 ./layer-cache-lab
~~~

Quan sát log BuildKit: phần lớn các bước có thể xuất hiện `CACHED` vì input không đổi. Đây là build nóng (*warm build*). Không suy ra builder luôn có cache: cache có thể bị xóa hoặc nằm ở builder khác.

### Bước 5 — Chỉ đổi file app.txt

Sửa `layer-cache-lab/app.txt`:

~~~text
hello-app-v2
~~~

Build lại:

~~~bash
docker build --progress=plain -t layer-cache-lab:1.0 ./layer-cache-lab
docker run --rm layer-cache-lab:1.0
~~~

Điều cần quan sát:

- Các bước `COPY deps.txt` và `RUN tr ...` thường **giữ cache hit**.
- `COPY app.txt` và `RUN cat ...` cần thể hiện đầu vào mới.
- Output vẫn bắt đầu bằng `DEPENDENCY-SET-V1`, nhưng dòng ứng dụng đổi thành `hello-app-v2`.

### Bước 6 — Đổi file deps.txt

Sửa `layer-cache-lab/deps.txt`:

~~~text
dependency-set-v2
~~~

Build và chạy lại:

~~~bash
docker build --progress=plain -t layer-cache-lab:1.0 ./layer-cache-lab
docker run --rm layer-cache-lab:1.0
~~~

Bước `COPY deps.txt` và `RUN tr ...` phải phản ánh đầu vào mới; những bước phụ thuộc phía sau cũng cần xét lại cache theo trạng thái mới. Output bây giờ tương tự:

~~~text
DEPENDENCY-SET-V2
hello-app-v2
~~~

### Bước 7 — Thử anti-pattern và đối chiếu

Chỉ để học, thay nhóm lệnh đầu bằng:

~~~dockerfile
COPY . .
RUN tr '[:lower:]' '[:upper:]' < deps.txt > deps-result.txt
RUN cat deps-result.txt app.txt > result.txt
~~~

Khi `app.txt` đổi, đầu vào của `COPY . .` đổi, khiến bước `RUN tr ...` ở sau có nguy cơ bị thực thi lại **dù deps.txt không đổi**. So sánh log của hai bố cục để thấy cache boundary quan trọng hơn việc chỉ đếm số instruction.

Muốn chạy lại thử nghiệm có so sánh rõ, khôi phục hai file text về trạng thái đầu, lưu Dockerfile bản trước/biến thể một cách riêng trong môi trường học của bạn, rồi build lần lượt trong cùng điều kiện. Không cần xoá toàn bộ cache của hệ thống để hiểu hiệu ứng này.

### Bước 8 — Dọn dẹp riêng tài nguyên lab

~~~bash
docker image ls layer-cache-lab
docker image history layer-cache-lab:1.0
docker image rm layer-cache-lab:1.0
~~~

`docker image rm` gỡ tham chiếu image của bài lab khi không có container giữ nó; **build cache vẫn có thể tồn tại**. Không dùng `docker system prune -a` hoặc `docker builder prune -a` trên Docker Engine đang dùng chung chỉ để dọn một bài tập.

## 14. Trường hợp thực tế: mất cache mỗi lần đổi một dòng code

Giả sử CI chạy lệnh:

~~~bash
docker build --progress=plain -t api:ci .
~~~

Dockerfile ban đầu:

~~~dockerfile
FROM node:22-alpine
WORKDIR /app
COPY . .
RUN npm ci --omit=dev
RUN npm run build
CMD ["node", "dist/main.js"]
~~~

Vấn đề: mỗi commit sửa `src/` khiến `COPY . .` đổi, các bước phía sau dễ mất cache. Dockerfile được chỉnh:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM node:22-alpine AS build
WORKDIR /app
COPY package.json package-lock.json ./
RUN --mount=type=cache,target=/root/.npm \
    npm ci --cache /root/.npm --prefer-offline
COPY src/ ./src/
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

**Đây là mẫu cần điều chỉnh theo dự án**, không phải cấu hình chạy được với mọi ứng dụng. Nó giả định `npm run build` tạo `dist/main.js`, runtime chỉ cần dependency production, UID `node` và quyền đọc các file phù hợp. Cần kiểm tra rằng dependency/asset runtime ngoài `dist` đã được copy đầy đủ và có cơ chế pin version phù hợp.

Từ mẫu này, đội có thể đánh giá:

1. `COPY package*.json` sớm để giữ cache install khi source đổi.
2. Cache mount giúp npm tái sử dụng gói khi install phải chạy lại.
3. Multi-stage tách công cụ build khỏi artifact runtime.
4. Runtime `npm ci --omit=dev` có thể là bước đắt và lặp; nếu nhu cầu tối ưu cao, cần đánh giá cách xây dựng dependency tree và stage phù hợp, **không tự giả định COPY thẳng `node_modules` luôn tương thích giữa mọi base image/architecture**.
5. `USER node` giảm đặc quyền nhưng không thay thế các kiểm soát bảo mật runtime khác.

**Cân bằng:** Bước runtime install thêm thời gian build, nhưng có thể giúp chỉ cài production dependencies. Không thể quyết định “tối ưu” chỉ từ số layer hay số lệnh `RUN`; cần đo image size, cold/warm build, correctness và security của artifact cuối.

## 15. Chẩn đoán khi tối ưu nhưng kết quả không như mong đợi

| Triệu chứng | Giả thuyết cần kiểm tra | Hướng xử lý |
| --- | --- | --- |
| Thay source làm `npm ci` chạy lại | `COPY . .` trước install hoặc manifest nguồn thay đổi. | Copy manifest/lockfile trước; source sau; xem BuildKit log. |
| Build luôn chậm dù lặp lại y hệt | Builder khác, cache bị dọn, flags vô hiệu cache, input biến động. | Kiểm tra builder/context, `--no-cache`, `ARG`, `.dockerignore`, policy CI. |
| Cache hit nhưng dependency vẫn cũ | Bước cài package được reuse; server package ngoài không phải đầu vào có thể quan sát. | Cập nhật lockfile/base/dependency có chủ đích, chính sách rebuild định kỳ. |
| Image vẫn lớn sau `RUN rm -rf` | Dữ liệu nằm trong layer trước hoặc runtime chứa công cụ build. | Gộp tạo/xóa trong cùng RUN khi phù hợp; dùng multi-stage để chọn artifact. |
| Tăng số layer nhưng build nhanh hơn | Ranh giới cache phù hợp hơn với tần suất thay đổi. | Chấp nhận thêm layer nếu size/độ rõ ràng và hiệu quả tổng thể tốt hơn. |
| Một RUN quá dài khó sửa | Các tác vụ không liên quan bị gộp và mất cache cùng nhau. | Tách theo nhóm dependency/build/test; giữ nhóm xử lý file tạm cùng RUN. |
| Cache mount không giảm thời gian | Không có gói tái sử dụng, path sai, cache trống/khác builder. | Xác minh đường dẫn package manager và log; đo nhiều lần. |
| `COPY` báo file không tìm thấy | Source bị ignore hoặc context sai. | Kiểm tra đường dẫn build context, `.dockerignore` và stage source. |
| Cache CI registry không được import/export | Driver/backend hoặc quyền registry không hỗ trợ, sai ref. | Kiểm tra Buildx driver, image store, authentication, cache ref và chính sách lưu. |
| Multi-stage runtime thiếu thư viện | Chỉ COPY binary mà bỏ shared libraries hoặc assets cần runtime. | Kiểm tra dependency thực tế, base runtime và kiến trúc; chạy integration test. |
| Secret vẫn có trong image history | Secret đưa qua COPY/ARG/ENV hoặc script đã ghi vào artifact. | Gỡ secret khỏi pipeline, rotate credential nếu đã lộ, dùng secret mount đúng cách. |
| Lệnh dọn cache gây chậm toàn đội | Dùng prune diện rộng trên builder dùng chung. | Đặt retention/budget có giám sát; chỉ dọn dữ liệu được phê duyệt. |

### Quy trình điều tra theo bằng chứng

1. **Xác định đúng Docker context và Buildx builder.** Nếu CI và laptop dùng builder khác, cache hit khác nhau là bình thường.
2. **Đọc log `--progress=plain`.** Bước nào thật sự chạy lại? Bước nào được ghi `CACHED`?
3. **Kiểm tra đầu vào.** Source/manifest/lockfile, `ARG`/`ENV`, base image/platform, context và file ignore.
4. **Kiểm tra loại cache.** Cache bước, cache mount hay cache registry; chúng có vòng đời khác nhau.
5. **Đo kích thước và tính đúng đắn.** Image có chứa đúng artifact và dependency không? Test có chạy và ứng dụng khởi động được không?
6. **Thay đổi một ranh giới build mỗi lần.** So sánh cold/warm build và chi phí vận hành trước khi kết luận.

## 16. Câu hỏi tự kiểm tra

**Câu 1.** Một Dockerfile có mười dòng nhưng chỉ vài filesystem layer. Điều này có thể xảy ra không?

*Gợi ý:* Có. Không phải mọi instruction tạo layer filesystem; nhiều chỉ thị thay đổi metadata/config và BuildKit có mô hình cache riêng.

**Câu 2.** Vì sao `COPY . .` trước `RUN npm ci` thường làm giảm cache reuse khi source đổi?

*Gợi ý:* Toàn bộ context được copy trở thành đầu vào cho bước install; sửa source có thể thay đổi snapshot phụ thuộc và buộc install chạy lại.

**Câu 3.** Vì sao nên đặt `apt-get update` và `apt-get install` trong cùng `RUN`?

*Gợi ý:* Tránh tách trạng thái package index với bước cài package, đồng thời có thể xóa index trong cùng layer thay vì giữ ở layer trước.

**Câu 4.** Đã `COPY big.tar.gz` vào image, `RUN tar -xzf` rồi xóa tar trong cùng RUN. Byte archive có chắc biến mất khỏi image không?

*Gợi ý:* Không. File đã nằm trong layer của COPY; xóa ở layer sau không xóa dữ liệu của layer trước.

**Câu 5.** Hai Dockerfile có số layer cuối bằng nhau. Một file có cache hit tốt khi đổi source, file còn lại phải cài dependency. File nào tốt hơn?

*Gợi ý:* Phụ thuộc mục tiêu, nhưng file cache hit tốt hơn thường có lợi về thời gian build; còn phải đánh giá size, correctness và độ rõ ràng.

**Câu 6.** Khi `RUN --mount=type=cache,target=/root/.npm` được dùng, npm cache có mặc nhiên nằm trong image runtime không?

*Gợi ý:* Không. Cache mount là dữ liệu mutable của builder dùng ở build step, không mặc nhiên được ghi vào final filesystem layer.

**Câu 7.** Đổi nội dung BuildKit secret có chắc làm bước RUN liên quan chạy lại không?

*Gợi ý:* Không. Nội dung secret mount thường không nằm trong cache key. Cần thiết kế cache invalidation bằng đầu vào không nhạy cảm nếu cần.

**Câu 8.** Vì sao multi-stage tốt hơn việc cố gộp toàn bộ bước build và chạy vào một RUN?

*Gợi ý:* Stage runtime có thể chỉ chứa artifact và dependency cần chạy, không cần kéo toàn bộ compiler/source/tool build vào image cuối.

**Câu 9.** Vì sao không nên dùng `docker image ls` cộng SIZE của mọi dòng để kết luận mức chiếm đĩa?

*Gợi ý:* Image có thể dùng chung layer và nhiều tag có thể cùng image ID; xem thêm `docker system df --verbose`.

**Câu 10.** Trong CI, cache registry từ pull request không tin cậy có nên dùng trực tiếp cho job phát hành có quyền ký/push không?

*Gợi ý:* Không nên mặc định. Cache cần phân chia theo ranh giới tin cậy, kiểm soát quyền ghi/import và vẫn cần kiểm chứng artifact phát hành.

## 17. Checklist thiết kế Dockerfile cân bằng

Trước khi đánh dấu Dockerfile là “đã tối ưu”, hãy tự kiểm tra:

- [ ] Build context có phạm vi vừa đủ; `.dockerignore` loại bỏ file thừa và secret không cần thiết.
- [ ] Manifest/lockfile và bước cài dependency được đặt trước source thường thay đổi, nếu đúng dependency graph của dự án.
- [ ] Những thao tác tạo và dọn dữ liệu tạm được tổ chức trong **cùng layer** khi cần tránh giữ byte thừa.
- [ ] Dockerfile không gộp những bước độc lập vào một `RUN` khổng lồ chỉ vì mục tiêu giảm đếm layer.
- [ ] Multi-stage được cân nhắc nếu runtime không cần compiler, source hoặc test tool.
- [ ] Cache mount đặt đúng target của package manager, và build vẫn hoạt động khi cache rỗng.
- [ ] CI cache có chính sách import/export, quyền và retention rõ ràng.
- [ ] Không lưu secret bằng `COPY`, `ARG` hoặc `ENV`; BuildKit secret/SSH mount được dùng khi thực sự cần.
- [ ] Base image/dependency được kiểm soát phiên bản, cập nhật bảo mật và provenance phù hợp.
- [ ] Đã đo cold build, warm build, source-only rebuild, image size và khả năng chạy đúng của artifact.

Checklist này là **hướng dẫn review**. Có những dự án rất nhỏ không cần multi-stage hoặc cache registry; có những dự án lớn cần quy trình BuildKit/CI phức tạp hơn. Tính phù hợp quan trọng hơn việc có nhiều kỹ thuật trên giấy.

## 18. Tổng kết

**Số layer không phải chỉ số tối ưu độc lập.** Điều cần cân bằng là kích thước image runtime, thời gian build, độ rõ ràng của Dockerfile, khả năng tái sử dụng cache, tính tái lập và bảo mật. Đừng tối ưu bằng cách gộp toàn bộ `RUN`, cũng đừng tách mọi câu lệnh thành layer riêng. Hãy nhóm thao tác theo **trách nhiệm và vòng đời dữ liệu**, sắp xếp file nguồn theo **tần suất thay đổi**, dùng multi-stage để giới hạn artifact cuối và tận dụng BuildKit cache một cách có kiểm soát.

Với hệ thống Docker thực tế, hãy thiết lập thói quen **đo bằng BuildKit logs và số liệu image/storage** trước và sau mỗi thay đổi, đồng thời chạy kiểm tra chức năng. Một Dockerfile đáng bảo trì và dễ giải thích thường đem lại hiệu quả bền vững hơn một Dockerfile “ít layer nhất” nhưng khó debug và dễ rò rỉ dữ liệu.

## Tài liệu tham khảo chính thức

- [Docker Docs — Optimize cache usage in builds](https://docs.docker.com/build/cache/optimize/): sắp xếp layer, `.dockerignore`, cache mounts và external cache.
- [Docker Docs — Build cache invalidation](https://docs.docker.com/build/cache/invalidation/): điều kiện cache hit/miss, kiểm tra source và các giới hạn.
- [Docker Docs — Build cache backends](https://docs.docker.com/build/cache/backends/): cache import/export và điều kiện hỗ trợ.
- [Docker Docs — Multi-stage builds](https://docs.docker.com/build/building/multi-stage/): tách build stage và runtime stage với `COPY --from`.
- [Docker Docs — Dockerfile reference](https://docs.docker.com/reference/dockerfile/): `RUN`, `COPY`, `WORKDIR`, BuildKit mounts và Dockerfile frontend.
- [Docker Docs — Build context](https://docs.docker.com/build/concepts/context/): build context và `.dockerignore`.
- [Docker Docs — Build secrets](https://docs.docker.com/build/building/secrets/): secret mount và SSH mount.
- [Docker Docs — docker image history](https://docs.docker.com/reference/cli/docker/image/history/) và [docker system df](https://docs.docker.com/reference/cli/docker/system/df/): kiểm tra lớp và dung lượng image.
