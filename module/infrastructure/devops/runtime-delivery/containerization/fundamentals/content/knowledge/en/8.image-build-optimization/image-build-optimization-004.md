# Xác định nguyên nhân cache hit hoặc cache miss

Khi build một Docker image nhiều lần, có bước được tái sử dụng từ lần build trước và có bước phải chạy lại. **Cache hit** xảy ra khi BuildKit hoặc builder tìm được kết quả cache phù hợp với đầu vào của một bước build; **cache miss** xảy ra khi không có kết quả phù hợp và bước đó cần được thực thi lại. Biết chính xác bước nào bị miss và vì sao giúp giảm thời gian build, tránh tải dependency không cần thiết và giữ quy trình phát hành ổn định.

Trong module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**, người học thực hành xây dựng, phân phối và chạy image, đồng thời tối ưu layers và filesystem. Cache build là một phần quan trọng của quy trình đó: cách sắp xếp Dockerfile, nội dung build context, base image, build arguments và cấu hình builder đều ảnh hưởng đến khả năng tái sử dụng kết quả.

## 1. Cache trong quá trình build image hoạt động như thế nào?

Dockerfile mô tả một chuỗi thao tác để tạo image. Mỗi chỉ thị có thể tạo ra một trạng thái filesystem hoặc cấu hình mới. Khi build lại, builder kiểm tra xem kết quả của từng bước có thể được tái sử dụng hay không. Nếu cache key của bước hiện tại khớp với một kết quả cache có sẵn, builder dùng lại kết quả đó mà không thực thi lại thao tác tương ứng.

Với BuildKit, quá trình build được biểu diễn thành đồ thị các thao tác (LLB graph). Mỗi thao tác có đầu vào và phụ thuộc riêng. Khi một đầu vào thay đổi, chỉ các thao tác phụ thuộc vào đầu vào đó cần được tính lại; các nhánh độc lập vẫn có thể dùng cache. Cách diễn đạt “từng dòng Dockerfile là một layer” hữu ích ở mức nhập môn, nhưng không mô tả đầy đủ mọi thao tác BuildKit, đặc biệt với mount, stage và build graph.

```mermaid
flowchart TD
    A[Đọc Dockerfile và build context] --> B[Tạo các thao tác build và cache key]
    B --> C{Có kết quả cache phù hợp?}
    C -->|Có: cache hit| D[Tái sử dụng kết quả]
    C -->|Không: cache miss| E[Thực thi thao tác]
    E --> F[Lưu kết quả vào build cache]
    D --> G[Chuyển sang thao tác phụ thuộc tiếp theo]
    F --> G
    G --> H[Hoàn tất image]
```

Cache build là cơ chế tối ưu thời gian. Nó không thay đổi ý nghĩa mong muốn của Dockerfile: nếu cache bị xóa, builder khác được dùng hoặc build trên máy mới, image vẫn phải có thể được tạo lại từ các đầu vào khai báo.

## 2. Cache hit và cache miss nhìn thấy ở đâu?

Khi dùng BuildKit qua Buildx, có thể bật log dạng dễ đọc bằng:

```bash
docker buildx build --progress=plain -t demo-app:dev .
```

Trong output, một bước được tái sử dụng thường có trạng thái `CACHED`:

```text
 => CACHED [build 2/5] WORKDIR /src
 => CACHED [build 3/5] COPY package*.json ./
 => [build 4/5] RUN npm ci
 => [build 5/5] COPY . .
```

Các bước không có `CACHED` đang được thực thi trong lần build này. Nếu dùng builder cổ điển hoặc phiên bản CLI cũ, thông báo có thể có dạng `Using cache`. Hình thức log thay đổi theo builder và phiên bản, nhưng nguyên tắc vẫn là xác định thao tác nào được tái sử dụng và thao tác nào chạy lại.

Không nên chỉ nhìn thời gian tổng thể để kết luận cache có hoạt động. Một bước `RUN` có thể được thực thi rất nhanh, còn bước `CACHED` vẫn có thể xuất hiện trong một build tổng thể chậm vì tải base image, tải cache từ registry, xuất image hoặc đẩy image lên registry tốn thời gian.

### 2.1. Đọc từ bước miss đầu tiên

Khi một Dockerfile có nhiều bước phụ thuộc tuần tự, một thay đổi ở bước sớm có thể làm mất cache của nhiều bước sau. Vì vậy, hãy tìm **bước đầu tiên** không còn `CACHED`, sau đó kiểm tra đầu vào và trạng thái cha của bước đó.

Ví dụ:

```text
 => CACHED [1/6] FROM python:3.12-slim
 => CACHED [2/6] WORKDIR /app
 => CACHED [3/6] COPY requirements.txt .
 => [4/6] RUN pip install -r requirements.txt
 => [5/6] COPY src/ ./src/
 => [6/6] CMD ["python", "-m", "app"]
```

Nếu bước `RUN pip install` bị miss, bước `COPY src` và các bước phụ thuộc phía sau cũng có thể phải chạy lại vì trạng thái đầu vào của chúng đã thay đổi. Không có nghĩa mọi bước trong toàn bộ build graph đều mất cache; nhánh độc lập có thể tiếp tục được tái sử dụng.

## 3. Cache key được xác định từ những yếu tố nào?

Cache key là định danh dùng để so khớp thao tác build với kết quả đã lưu. Cách tạo key phụ thuộc loại thao tác và builder. Những yếu tố thường quan trọng gồm:

- Chỉ thị hoặc thao tác build cùng các tham số của nó.
- Trạng thái đầu vào từ bước trước, bao gồm filesystem và metadata liên quan.
- Nội dung hoặc metadata của file được dùng bởi `COPY`, `ADD` và một số loại mount đầu vào.
- Giá trị build argument hoặc environment được sử dụng trong thao tác.
- Base image và trạng thái của stage được tham chiếu.
- Cấu hình mount, secret ID và các tùy chọn liên quan theo quy tắc cache của BuildKit.

Không có một chuỗi cache key duy nhất mà người dùng luôn nhìn thấy trong log. Cách hữu ích để chẩn đoán là xác định loại đầu vào mà thao tác sử dụng, rồi kiểm tra xem đầu vào nào đã thay đổi so với lần build trước.

### 3.1. `COPY` và `ADD`: thay đổi file nguồn

Với `COPY` và `ADD`, Docker tính checksum từ các file nguồn được dùng trong thao tác. Nếu nội dung hoặc metadata liên quan thay đổi, cache của thao tác có thể bị miss. Thay đổi `mtime` đơn thuần của file không được dùng để quyết định cache invalidation cho `COPY`/`ADD` theo quy tắc Docker hiện hành.

Ví dụ:

```dockerfile
COPY package.json package-lock.json ./
RUN npm ci
COPY src/ ./src/
```

Nếu chỉ sửa file trong `src/`, thao tác `COPY package*.json` và `RUN npm ci` có thể tiếp tục hit cache; thao tác `COPY src/` sẽ miss. Đây là lý do nên tách file khai báo dependency khỏi source code thay đổi thường xuyên.

Một file nằm trong build context nhưng không được Dockerfile sử dụng thường không làm mọi bước build mất cache. Tuy nhiên, nếu file được copy bằng một mẫu rộng như `COPY . .`, thay đổi file đó có thể làm cache của thao tác COPY bị miss. File được loại trừ bởi `.dockerignore` không được gửi như đầu vào thông thường của build context.

### 3.2. `RUN`: lệnh giống nhau chưa chắc phản ánh trạng thái bên ngoài

Với một `RUN` thông thường, Docker so khớp lệnh và trạng thái đầu vào của thao tác. Docker không tự kiểm tra xem nội dung một repository package, URL hay dịch vụ bên ngoài đã thay đổi kể từ lần build trước hay chưa.

Ví dụ:

```dockerfile
RUN apt-get update
RUN apt-get install -y curl
```

Nếu Dockerfile và trạng thái đầu vào không đổi, `RUN apt-get update` có thể hit cache dù repository đã có phiên bản package mới. Cache phản ánh kết quả của lần chạy trước, không phải trạng thái mới nhất của Internet.

Để cập nhật package index và cài package trong cùng một thao tác, thường dùng:

```dockerfile
RUN apt-get update && apt-get install -y --no-install-recommends curl \
    && rm -rf /var/lib/apt/lists/*
```

Việc gộp lệnh giúp tránh tái sử dụng một package index cũ trong khi bước cài đặt chạy riêng. Tuy vậy, nếu toàn bộ thao tác `RUN` vẫn hit cache thì lệnh không được chạy lại. Khi cần cập nhật có chủ đích, hãy dùng chiến lược cache bust phù hợp hoặc `--no-cache`.

### 3.3. `ARG` và `ENV`

`ARG` có thể truyền giá trị vào quá trình build. Khi giá trị ARG được sử dụng trong một thao tác, thay đổi giá trị có thể làm cache của thao tác đó và các bước phụ thuộc bị miss. Với Dockerfile, việc khai báo `ARG` tự nó không nhất thiết làm mất cache ngay; ảnh hưởng bắt đầu tại lần sử dụng giá trị theo quy tắc của builder.

Ví dụ:

```dockerfile
ARG APP_VERSION=1.0
RUN echo "Building version ${APP_VERSION}" > /app-version.txt
```

Build lần đầu:

```bash
docker build --build-arg APP_VERSION=1.0 -t demo-app:1.0 .
```

Build với giá trị khác:

```bash
docker build --build-arg APP_VERSION=1.1 -t demo-app:1.1 .
```

Thay đổi `APP_VERSION` làm thao tác sử dụng ARG cần được tính lại. Nếu ARG được dùng trong `FROM`, nó có thể làm thay đổi base image của stage và ảnh hưởng các thao tác tiếp theo trong stage đó.

`ENV` là cấu hình môi trường được ghi vào image. Thay đổi một chỉ thị `ENV` có thể làm thay đổi cấu hình và trạng thái đầu vào của các thao tác phía sau. Không nên dùng `ARG` hoặc `ENV` để truyền secret nhạy cảm; hãy dùng secret mount của BuildKit.

### 3.4. `FROM` và base image

Base image là một đầu vào quan trọng. Tag như `python:3.12-slim` có thể được cập nhật để trỏ đến digest mới. Nếu build tiếp tục dùng cùng một digest, cache dựa trên base image đó có thể được tái sử dụng. Nếu tag được phân giải sang digest mới, trạng thái nền thay đổi và các bước phụ thuộc có thể miss.

Hai tùy chọn thường bị nhầm:

- `--pull`: yêu cầu kiểm tra và tải phiên bản base image mới hơn theo tham chiếu, nếu có.
- `--no-cache`: không tái sử dụng cache của các bước build.

`--pull` không đồng nghĩa với việc vô hiệu hóa toàn bộ cache. Nếu base image được kiểm tra vẫn có cùng digest và các đầu vào khác không đổi, các bước phù hợp vẫn có thể hit cache. Ngược lại, `--no-cache` không tự đảm bảo một tag base image đã được cập nhật; dùng `--pull` khi mục tiêu là kiểm tra base image mới.

## 4. Vì sao cache miss lan sang các bước phía sau?

Một bước build nhận trạng thái đầu vào từ các bước phụ thuộc trước đó. Khi một thao tác tạo ra trạng thái mới, cache key của thao tác tiếp theo có thể thay đổi vì đầu vào của nó đã khác. Do đó, một cache miss ở đầu chuỗi thường kéo theo miss ở các bước sau.

Ví dụ Dockerfile chưa tối ưu:

```dockerfile
FROM node:22-alpine
WORKDIR /app
COPY . .
RUN npm ci
RUN npm run build
CMD ["node", "dist/server.js"]
```

Vì `COPY . .` đứng trước bước cài dependency, thay đổi một file source hoặc tài liệu cũng có thể làm bước COPY miss và kéo theo `npm ci` chạy lại.

Có thể sắp xếp lại:

```dockerfile
FROM node:22-alpine
WORKDIR /app

COPY package.json package-lock.json ./
RUN npm ci

COPY src/ ./src/
COPY public/ ./public/
RUN npm run build

CMD ["node", "dist/server.js"]
```

Khi chỉ sửa source, bước copy manifest dependency và `npm ci` có thể được tái sử dụng. Các bước copy source và build ứng dụng sẽ chạy lại. Cách sắp xếp này đặt những đầu vào ít thay đổi lên trước và đầu vào thay đổi thường xuyên xuống sau.

Không phải lúc nào cũng nên tách mọi lệnh thành nhiều layer. Mục tiêu là tách theo nhóm đầu vào và phụ thuộc hợp lý, cân bằng giữa khả năng tái sử dụng cache, kích thước image, tính dễ đọc và yêu cầu bảo trì.

## 5. Build context và `.dockerignore` ảnh hưởng đến cache ra sao?

Build context là tập file được gửi cho builder để sử dụng trong quá trình build. Với lệnh:

```bash
docker buildx build -t demo-app:dev .
```

dấu `.` xác định thư mục context. Dockerfile có thể chỉ dùng một phần context qua `COPY` hoặc `ADD`, nhưng nếu dùng `COPY . .`, nhiều file trong context có thể trở thành đầu vào của thao tác đó.

`.dockerignore` loại các file không cần thiết khỏi context thông thường. Ví dụ:

```text
.git
node_modules
dist
coverage
*.log
.env
```

Điều này giúp giảm dữ liệu gửi đến builder, tránh đưa file không cần thiết vào image và hạn chế những thay đổi không liên quan làm mất cache của các thao tác COPY rộng.

Không nên bỏ qua file cấu hình hoặc lockfile thật sự cần cho build. Nếu `.dockerignore` loại `package-lock.json`, lệnh `COPY package*.json ./` có thể không còn nhận được đầu vào mong đợi và build có thể thất bại.

Với named build context hoặc `COPY --from`, hãy kiểm tra đúng nguồn được tham chiếu. Một thay đổi ở stage nguồn có thể làm thao tác COPY từ stage đó và các bước phụ thuộc bị miss, trong khi các stage độc lập vẫn có thể dùng cache.

## 6. Cache mount và secret mount trong BuildKit

BuildKit cung cấp các loại mount cho thao tác `RUN`. Chúng có ảnh hưởng khác với việc tạo layer filesystem thông thường.

### 6.1. Cache mount

`RUN --mount=type=cache` tạo vùng lưu trữ cache có thể được tái sử dụng giữa các lần thực thi build. Ví dụ:

```dockerfile
# syntax=docker/dockerfile:1
FROM node:22-alpine
WORKDIR /app

COPY package.json package-lock.json ./
RUN --mount=type=cache,target=/root/.npm npm ci

COPY src/ ./src/
RUN npm run build
```

Cache mount có thể giữ dữ liệu tải xuống của npm để lần `npm ci` tiếp theo, khi phải thực thi, không cần tải lại toàn bộ package. Tuy nhiên, cache mount không phải là một layer dữ liệu ứng dụng được đóng gói vào image. Nội dung mount có thể bị dọn bởi builder và không được xem là nguồn dữ liệu bền vững.

Nếu chính thao tác `RUN` hit cache, lệnh không chạy lại; cache mount không buộc lệnh phải thực thi chỉ vì muốn kiểm tra nội dung mới. Cache mount chủ yếu tăng tốc một thao tác khi thao tác đó cần chạy.

### 6.2. Secret mount

BuildKit secret mount cho phép cung cấp secret trong lúc build mà không ghi secret vào layer image theo cách truyền qua ARG hoặc ENV:

```dockerfile
# syntax=docker/dockerfile:1
RUN --mount=type=secret,id=npmrc,target=/root/.npmrc \
    npm ci
```

Secret có thể được truyền khi build:

```bash
docker buildx build \
  --secret id=npmrc,src=$HOME/.npmrc \
  -t private-app:dev .
```

Nội dung secret không được dùng làm cache key theo cách khiến thay đổi nội dung tự động vô hiệu hóa cache. Nếu secret thay đổi nhưng thao tác build vẫn được cache hit, lệnh có thể không chạy lại với secret mới. Nếu cần buộc thao tác chạy lại sau khi thay credential, dùng một cache-busting input không nhạy cảm hoặc vô hiệu hóa cache cho build đó; không truyền giá trị secret vào ARG để làm cache buster.

## 7. Cache cục bộ, builder khác và remote cache

Cache có thể nằm trong builder đang sử dụng. Nếu chuyển sang builder khác, máy CI mới hoặc môi trường build mới, cache cục bộ có thể không tồn tại. Kết quả là build miss dù Dockerfile và source không thay đổi.

BuildKit hỗ trợ import và export cache để chia sẻ kết quả giữa các lần build. Ví dụ với registry cache:

```bash
docker buildx build \
  --cache-from type=registry,ref=registry.example.com/team/api:buildcache \
  --cache-to type=registry,ref=registry.example.com/team/api:buildcache,mode=max \
  -t registry.example.com/team/api:latest \
  --push .
```

`--cache-from` nạp cache đã xuất trước đó; `--cache-to` xuất kết quả cache của lần build hiện tại. `mode=max` yêu cầu xuất nhiều cache record hơn, hữu ích với multi-stage build khi muốn tái sử dụng cả những stage trung gian. Cần kiểm tra loại cache exporter và registry đang dùng có được builder hỗ trợ hay không.

Remote cache giúp CI runner mới vẫn tái sử dụng kết quả từ lần build trước. Tuy nhiên, cache cần được quản lý theo nhánh, môi trường và quyền truy cập phù hợp. Không nên để cache của một nhánh không tin cậy ghi đè cache được pipeline phát hành tin cậy sử dụng.

## 8. Quy trình xác định nguyên nhân cache hit hoặc cache miss

Khi một build bất ngờ chậm hoặc một bước liên tục chạy lại, thực hiện theo trình tự sau.

### Bước 1: Xác nhận builder và lệnh build

Ghi lại lệnh build, builder đang dùng, build context, Dockerfile, build arguments, target stage và các tùy chọn cache. Với Buildx, kiểm tra builder:

```bash
docker buildx ls
docker buildx inspect
```

Nếu lần trước dùng builder khác, máy khác hoặc CI runner khác, có thể cache cục bộ không còn được chia sẻ.

### Bước 2: Hiển thị log chi tiết

```bash
docker buildx build --progress=plain -t demo-app:debug .
```

Ghi lại bước đầu tiên không có `CACHED`. Không chỉ xem bước cuối cùng; các bước sau có thể miss do phụ thuộc vào một trạng thái đầu vào đã thay đổi từ trước.

### Bước 3: Xác định loại đầu vào của bước miss

Đối chiếu bước đó với các câu hỏi:

- Có phải chỉ thị Dockerfile hoặc tham số của nó vừa thay đổi?
- Có file được `COPY` hoặc `ADD` bị sửa, thêm, xóa hoặc đổi metadata liên quan không?
- File đó có nằm trong build context và không bị `.dockerignore` loại bỏ không?
- Có ARG/ENV nào được dùng trong bước và giá trị vừa thay đổi không?
- Base image có được phân giải sang digest mới không?
- Stage nguồn, mount hoặc build context được tham chiếu có thay đổi không?
- Builder có cache cục bộ hoặc remote cache phù hợp không?

### Bước 4: Kiểm tra thay đổi file và context

Xem diff trong hệ thống quản lý phiên bản:

```bash
git status --short
git diff -- Dockerfile .dockerignore package.json package-lock.json
```

Kiểm tra các file mà thao tác COPY thực sự sử dụng. Một file thay đổi trong repository nhưng không được dùng trong thao tác có thể không ảnh hưởng cache của thao tác đó. Ngược lại, `COPY . .` có thể khiến thay đổi tài liệu hoặc file log không liên quan làm miss cache.

### Bước 5: So sánh build với và không có cache

Để xác định thời gian thực thi thực tế và xem lệnh có thể chạy thành công khi không dùng cache:

```bash
docker buildx build --no-cache --progress=plain -t demo-app:no-cache .
```

`--no-cache` là phép thử chẩn đoán và có thể làm build lâu hơn đáng kể. Không nên dùng nó mặc định trong pipeline nếu không có yêu cầu cụ thể.

Nếu nghi ngờ base image thay đổi, thử:

```bash
docker buildx build --pull --progress=plain -t demo-app:pull-check .
```

So sánh kết quả với build thông thường để biết cache miss đến từ thay đổi base image hay từ đầu vào khác. Có thể kết hợp `--pull` và `--no-cache` khi cần cả cập nhật base image lẫn buộc thực thi lại các bước.

### Bước 6: Sửa cấu trúc Dockerfile hoặc cấu hình cache

Sau khi xác định nguyên nhân, chọn cách xử lý phù hợp:

- Tách dependency manifest khỏi source code để thay đổi source không làm cài lại dependency.
- Thu hẹp `COPY` theo đúng thư mục hoặc file cần thiết.
- Bổ sung `.dockerignore` cho file không liên quan.
- Sắp xếp các bước ít thay đổi lên trước, bước thay đổi thường xuyên xuống sau.
- Dùng cache mount cho package manager hoặc compiler khi thao tác phải chạy lại.
- Cấu hình remote cache cho CI runner mới.
- Dùng cache bust có chủ đích khi cần cập nhật dữ liệu bên ngoài.

## 9. Các tình huống cache hit/miss thường gặp

| Tình huống | Kết quả thường thấy | Nguyên nhân |
|---|---|---|
| Không thay đổi Dockerfile và đầu vào build | Nhiều bước hit cache | Cache key và trạng thái đầu vào vẫn khớp |
| Chỉ sửa source được copy ở bước cuối | Các bước dependency phía trước có thể hit; COPY/build source miss | Đầu vào của bước cuối thay đổi |
| Sửa lockfile được COPY trước bước cài package | COPY lockfile và các bước phụ thuộc miss | Nội dung file đầu vào thay đổi |
| Sửa file không liên quan nhưng dùng `COPY . .` | COPY và các bước sau có thể miss | File thuộc tập đầu vào của thao tác COPY rộng |
| Sửa file đã bị `.dockerignore` loại trừ | Thường không ảnh hưởng thao tác COPY thông thường | File không nằm trong context được dùng |
| Chạy lại `RUN apt-get update` với cùng lệnh | Có thể hit cache | Docker không tự kiểm tra trạng thái repository bên ngoài |
| Thay giá trị ARG được dùng trong RUN | Bước sử dụng ARG và các bước phụ thuộc có thể miss | Giá trị đầu vào của thao tác thay đổi |
| Tag base image được cập nhật sang digest mới | Các bước phụ thuộc base image có thể miss | Trạng thái nền thay đổi |
| Chuyển sang builder mới không có cache import | Nhiều bước miss | Cache cục bộ không có ở builder mới |
| Import remote cache tương thích | Có thể hit cache trên CI runner mới | Builder tìm được cache record đã xuất |
| Nội dung secret thay đổi | Không tự động làm cache miss chỉ vì secret content | Secret content không được dùng làm cache key |
| Nội dung cache mount thay đổi | Không tự động làm layer cache miss | Cache mount là vùng cache phụ trợ, không phải nội dung layer đầu ra |

## 10. Những nhầm lẫn cần tránh

**Cho rằng `CACHED` nghĩa là dữ liệu bên ngoài mới nhất.** Cache chứng minh builder có kết quả phù hợp với đầu vào được theo dõi, không chứng minh repository package hoặc URL bên ngoài không thay đổi.

**Cho rằng một cache miss làm mất toàn bộ cache.** Thường chỉ thao tác miss và các thao tác phụ thuộc cần tính lại. Nhánh độc lập vẫn có thể được tái sử dụng.

**Cho rằng `--pull` và `--no-cache` giống nhau.** `--pull` kiểm tra base image; `--no-cache` yêu cầu không dùng cache cho các bước build.

**Cho rằng cache mount làm layer cache luôn miss.** Cache mount có thể giữ dữ liệu tải xuống giữa những lần lệnh thực thi, nhưng bản thân nó không buộc lệnh RUN phải chạy lại.

**Cho rằng secret thay đổi sẽ tự làm build chạy lại.** Nội dung secret không tự động làm mất hiệu lực cache; cần có cơ chế cache bust không chứa secret nếu thực sự cần chạy lại thao tác.

**Cho rằng mọi file trong repository đều ảnh hưởng cache.** Chỉ các file trở thành đầu vào của thao tác build mới ảnh hưởng cache key của thao tác đó; `.dockerignore` và phạm vi COPY rất quan trọng.

## 11. Thực hành: tìm bước làm mất cache

Tạo một thư mục thử nghiệm với các file sau:

```text
cache-lab/
├── Dockerfile
├── package.json
├── package-lock.json
└── src/
    └── index.js
```

Dockerfile mẫu:

```dockerfile
FROM node:22-alpine
WORKDIR /app

COPY package.json package-lock.json ./
RUN npm ci

COPY src/ ./src/
RUN node --check src/index.js

CMD ["node", "src/index.js"]
```

Build lần đầu:

```bash
docker buildx build --progress=plain -t cache-lab:1 .
```

Build lại mà không sửa file:

```bash
docker buildx build --progress=plain -t cache-lab:2 .
```

Quan sát các bước có trạng thái `CACHED`. Tiếp theo, chỉ sửa `src/index.js` rồi build lại. Bước copy dependency và `npm ci` có thể vẫn hit cache, còn copy source và bước kiểm tra cú pháp sẽ chạy lại.

Cuối cùng, sửa `package-lock.json` rồi build lại. Bước copy lockfile và `npm ci` sẽ cần được tính lại; các bước sau phụ thuộc vào kết quả dependency mới cũng có thể miss.

Thử thêm một file `notes.txt` và quan sát. Vì Dockerfile không dùng `COPY . .` mà chỉ copy hai nhóm đầu vào cụ thể, file ghi chú không được dùng trong các thao tác COPY này và thường không làm chúng mất cache.

## 12. Ghi nhớ

- Cache hit là tái sử dụng kết quả của thao tác build khi cache key và đầu vào phù hợp; cache miss là phải thực thi lại thao tác.
- Hãy đọc log `--progress=plain` và tìm bước miss đầu tiên để lần theo nguyên nhân.
- `COPY`/`ADD` phụ thuộc nội dung và metadata liên quan của file nguồn; thay đổi `mtime` đơn thuần không làm cache invalidation theo quy tắc Docker hiện hành.
- `RUN` thông thường không tự kiểm tra trạng thái mới của repository hoặc dịch vụ bên ngoài.
- Thay đổi ARG được sử dụng, base image, build context, stage hoặc trạng thái đầu vào có thể làm cache miss.
- Cache miss ở bước trước có thể làm các bước phụ thuộc phía sau miss; nhánh độc lập vẫn có thể hit.
- Sắp xếp dependency manifest trước source code và thu hẹp COPY để giữ cache cho các bước ổn định.
- `.dockerignore` giảm context và loại file không cần thiết khỏi đầu vào build.
- Cache mount tăng tốc lệnh khi lệnh thực thi; remote cache giúp chia sẻ cache giữa builder và CI runner.
- `--pull` kiểm tra base image mới; `--no-cache` buộc các bước build không tái sử dụng cache.
- Nội dung secret không tự động làm cache miss; dùng cache-busting input không nhạy cảm khi cần chạy lại thao tác.

Khi đọc được bước cache miss đầu tiên và xác định đúng đầu vào đã thay đổi, người vận hành có thể điều chỉnh Dockerfile, build context hoặc cấu hình builder để tăng tỷ lệ cache hit mà vẫn giữ kết quả build có thể tái lập.
