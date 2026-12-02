# Vai trò của BuildKit so với giao diện docker build

Khi gõ `docker build -t demo:1.0 .`, chúng ta đang sử dụng **giao diện lệnh** để yêu cầu Docker xây dựng image. Nhưng câu lệnh không tự giải thích toàn bộ công việc phía sau: ai phân tích Dockerfile, ai quyết định bước nào có thể chạy song song, ai quản lý cache và ai xuất image thành kết quả?

Trong hệ sinh thái Docker hiện đại, cần phân biệt ba thành phần:

- **`docker build`**: câu lệnh người dùng gọi qua Docker CLI, tiếp nhận Dockerfile, build context và các tùy chọn.
- **BuildKit**: bộ máy thực thi bản dựng (*build engine/backend*), phân tích đồ thị thao tác, giải quyết dependency, sử dụng cache và tạo kết quả.
- **Buildx**: plugin CLI cung cấp lệnh `docker buildx ...` để sử dụng BuildKit và quản lý nhiều builder, driver, cache, nền tảng CPU/OS và cách xuất kết quả.

Đây là nội dung mở đầu của chương **BuildKit và Buildx** trong module `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER`. Hiểu đúng ranh giới giữa chúng giúp xử lý các câu hỏi thực tế: vì sao thay đổi Dockerfile ảnh hưởng cache, vì sao `docker build` và `docker buildx build` có thể chọn builder khác nhau, tại sao build thành công nhưng `docker images` không thấy image, và cách kiểm soát secret, tài nguyên, kiến trúc CPU khi đưa image lên registry.

## 1. Một lệnh build, nhiều tầng trách nhiệm

```mermaid
flowchart TB
    USER["Developer hoặc CI/CD"]
    CLI["Docker CLI<br/>docker build"]
    BX["Buildx plugin<br/>docker buildx build / builder management"]
    DK["BuildKit backend<br/>buildkitd, solver, cache"]
    FRONT["Dockerfile frontend<br/>Dockerfile → LLB"]
    CTX["Build context<br/>nguồn, .dockerignore, named context"]
    EXPORT["Exporter<br/>image / registry / local artifact"]
    OUT["Image store hoặc registry<br/>hay tập tệp đầu ra"]
    USER --> CLI
    USER --> BX
    CLI --> DK
    BX --> DK
    CTX --> FRONT
    FRONT -->|"Đồ thị LLB"| DK
    DK --> EXPORT
    EXPORT --> OUT
```

Sơ đồ mô tả **phân tách vai trò**, không phải thứ tự lời gọi cố định cho mọi phiên bản Docker. Ở nhiều bản Docker CLI hiện đại, lệnh `docker build` cũng đi qua phần tích hợp Buildx/BuildKit; Buildx không nhất thiết là một tiến trình luôn nằm “giữa” CLI và BuildKit theo một tuyến duy nhất.

| Thành phần | Câu hỏi nó trả lời | Ví dụ |
| --- | --- | --- |
| Docker CLI / `docker build` | Người dùng yêu cầu build **cái gì**, từ context nào, với tag/tùy chọn gì? | `docker build -t api:1.0 .` |
| Dockerfile frontend | Cú pháp Dockerfile có nghĩa gì, các thao tác build phụ thuộc nhau ra sao? | `FROM`, `COPY`, `RUN`, `# syntax=...` |
| BuildKit solver | Bước nào cần chạy, bước nào lấy từ cache, bước nào có thể song song? | LLB graph, cache key, thực thi thao tác |
| Builder | Môi trường BuildKit cụ thể, có driver, worker, cache và platform hỗ trợ | Builder `default`, builder dùng `docker-container` |
| Buildx | Chọn/quản lý builder và trình bày tùy chọn build nâng cao | `docker buildx ls`, `buildx create`, `buildx build` |
| Exporter | Kết quả đi đâu sau khi build xong? | `--load`, `--push`, `--output` |

**Điểm quan trọng:** *Dockerfile là mô tả đầu vào, `docker build` là một giao diện yêu cầu, BuildKit là bộ máy thực thi, Buildx là công cụ điều phối và mở rộng khả năng dùng bộ máy đó.*

## 2. docker build: giao diện sử dụng, không phải toàn bộ build engine

Cú pháp phổ biến:

```bash
docker build -t hello:1.0 -f Dockerfile .
```

Ở đây:

- `docker build` là lệnh được đưa vào Docker CLI.
- `-t hello:1.0` yêu cầu gắn tên/tag cho kết quả image.
- `-f Dockerfile` chọn Dockerfile.
- Dấu `.` cuối cùng chọn **build context**. Nó không phải `WORKDIR` trong Dockerfile.
- CLI giao tiếp với môi trường Docker/builder để thực hiện yêu cầu; nó không tự biến thành một container build và không tự chạy mọi chỉ thị Dockerfile bằng shell trên host.

Một giao diện CLI còn lo việc xử lý đối số, chọn context/builder, xác thực khi cần và trả thông báo/lỗi. Phần tính toán dependency, tải layer và thực thi các bước build thuộc backend mà CLI gọi đến.

### 2.1. Tại sao chạy docker build không đồng nghĩa “legacy builder”?

Docker từng có *legacy builder* trước BuildKit. Trên các bản Docker Engine/CLI hiện đại dành cho Linux containers, BuildKit thường là backend mặc định của `docker build`; Buildx được tích hợp hoặc sử dụng theo cơ chế của phiên bản đang cài.

Vì vậy:

- Thấy lệnh **`docker build`** không có nghĩa Docker đang dùng legacy builder.
- Thấy output có các bước `[internal] load build definition`, `resolve image config` hoặc `CACHED` thường cho thấy cách hiển thị theo BuildKit.
- Build Windows containers, bản Docker cũ hoặc cấu hình builder đặc biệt có thể có hành vi khác. Không nên phát biểu rằng mọi máy ở mọi thời điểm đều sử dụng cùng một backend.
- Biến môi trường `DOCKER_BUILDKIT` đã từng được dùng để chọn BuildKit hay đường build cũ trong một số môi trường, nhưng không phải cách xác định duy nhất và các cơ chế legacy có thể bị hạn chế/loại bỏ tùy phiên bản. Đừng xây pipeline mới dựa vào giả định legacy builder luôn sẵn có.

Muốn kiểm tra thực tế, dùng các lệnh công khai của CLI và xem thông tin builder thay vì suy đoán từ tên lệnh:

```bash
docker version
docker buildx version
docker buildx ls
docker buildx inspect
```

`docker buildx version` cũng là cách phát hiện máy có plugin Buildx hay chưa. Nếu lệnh không tồn tại, cần kiểm tra cách cài Docker CLI/Buildx của môi trường đó, thay vì khẳng định Docker Engine bị hỏng.

### 2.2. docker build khác docker buildx build ở đâu?

Trong nhiều bản Docker CLI hiện đại, cả hai đều có thể sử dụng BuildKit nhưng khác nhau ở **giao diện điều khiển và cách chọn builder**:

| Tiêu chí | `docker build` | `docker buildx build` |
| --- | --- | --- |
| Mục đích chính | Lệnh build quen thuộc, tương thích workflow truyền thống | Giao diện Buildx đầy đủ cho BuildKit |
| Backend phổ biến | BuildKit trên Docker hiện đại | BuildKit |
| Chọn builder | Thường dùng builder mặc định của Docker context, trừ khi có chỉ định/biến phù hợp | Thường dùng builder được Buildx chọn hoặc chỉ định bằng `--builder` |
| Quản lý builder | Không phải nhóm lệnh quản lý builder | Có `buildx create`, `ls`, `use`, `inspect`, `rm` |
| Multi-platform, cache/export | Khả năng thực tế phụ thuộc CLI/backend/driver | Có giao diện rõ ràng cho `--platform`, `--cache-to`, `--cache-from`, `--output`, `--push`, `--load` |
| Kết quả image sau build | Thường xuất vào image store local với builder mặc định thích hợp | Phụ thuộc driver và exporter; builder riêng có thể không tự `--load` |

**Cẩn thận:** chọn một builder bằng `docker buildx use` không bảo đảm mọi lần gọi `docker build` sẽ lập tức dùng builder đó. Theo tài liệu Docker, `docker build` thường ưu tiên default builder gắn với Docker Engine/context, trừ khi chỉ định qua `--builder` hoặc cơ chế hỗ trợ. Khi cần kết quả có thể tái lập, chọn builder **tường minh**.

## 3. BuildKit làm gì phía sau Dockerfile?

BuildKit không chỉ là cách in log nhanh hơn. Nó thay đổi mô hình tổ chức công việc build thành một **đồ thị thao tác có dependency**, giúp thực thi, cache và xuất kết quả linh hoạt.

### 3.1. Dockerfile frontend và LLB

Với Dockerfile thông thường, frontend đọc chỉ thị và chuyển thành một biểu diễn cấp thấp gọi là **LLB (Low-Level Build)**. BuildKit solver xử lý đồ thị LLB để biết thao tác nào phụ thuộc thao tác nào.

```mermaid
flowchart LR
    DF["Dockerfile + build context"] --> FE["Dockerfile frontend"]
    FE --> LLB["LLB: đồ thị thao tác"]
    LLB --> S["BuildKit solver"]
    S --> CACHE["Cache key / cache records"]
    S --> WORK["Worker thực thi"]
    WORK --> RESULT["Build result"]
    CACHE --> S
```

Điều này mang lại nhiều khả năng:

- **Giải quyết dependency**: bước chỉ được thực thi khi đầu vào cần thiết sẵn sàng.
- **Thực thi song song**: những phần thực sự độc lập của đồ thị có thể chạy đồng thời, thay vì mọi bước luôn nối đuôi nhau.
- **Bỏ qua stage không cần thiết**: nếu build target chỉ cần một nhánh, BuildKit có thể tránh thực thi nhánh không dùng đến.
- **Cache theo nội dung/đầu vào thao tác**: có thể tái sử dụng kết quả phù hợp, không chỉ “trùng số dòng Dockerfile”.
- **Trao đổi cache và đầu ra với backend ngoài**: cache có thể nhập/xuất qua các cơ chế hỗ trợ, phục vụ CI với worker ngắn hạn.

Không phải Dockerfile nào cũng được build nhanh hơn ở mọi trường hợp. Nếu bước duy nhất tốn thời gian là một lệnh `RUN` không thể chia nhỏ hoặc phải tải dữ liệu mới, BuildKit không tự làm thuật toán của ứng dụng nhanh hơn.

### 3.2. Dockerfile frontend và chỉ thị # syntax

Đầu Dockerfile có thể có parser directive:

```dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.21
WORKDIR /app
RUN echo "hello" > message.txt
CMD ["cat", "/app/message.txt"]
```

Dòng `# syntax=...` chỉ định frontend Dockerfile được BuildKit dùng khi môi trường hỗ trợ. Frontend quyết định cú pháp các chỉ thị build, ví dụ những dạng `RUN --mount` đặc biệt; **không phải lệnh cài BuildKit vào image runtime**.

Cần phân biệt:

- **Frontend**: hiểu cú pháp Dockerfile và xây biểu diễn thao tác.
- **BuildKit backend**: thực hiện thao tác theo đồ thị, cache và export.
- **Image runtime**: kết quả cuối được dùng bởi Docker Engine/container; không có lý do phải chứa BuildKit chỉ vì image được build bằng BuildKit.

Trong dự án production, nên kiểm soát frontend syntax version theo chính sách ổn định của tổ chức và kiểm tra mức hỗ trợ builder thực tế.

### 3.3. BuildKit và cache layer khác nhau như thế nào?

Một Dockerfile:

```dockerfile
FROM node:22-alpine
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci --omit=dev
COPY src/ ./src/
CMD ["node", "src/server.js"]
```

Đặt tệp dependency manifest trước source code để khi chỉ sửa `src/`, builder thường có thể tái sử dụng kết quả tải dependency. Tuy nhiên, cache còn phụ thuộc **nội dung tệp, câu lệnh, cấu hình môi trường/build args, platform, base image và backend**.

Lưu ý:

- `RUN` thực thi lệnh; cache của `RUN` không tự biết mọi tài nguyên từ mạng có thay đổi. Một lệnh lấy phiên bản “latest” bên ngoài có thể bị cache che đi nếu đầu vào Dockerfile không đổi.
- Sửa `.dockerignore` hoặc build context có thể ảnh hưởng tập đầu vào của `COPY`.
- `--no-cache` yêu cầu bỏ qua cache build theo khả năng builder, nhưng không nhất thiết khiến mọi base image được tải mới; việc lấy base mới cần cân nhắc `--pull`.
- Cache **đúng/sai về mặt nghiệp vụ** là trách nhiệm của cách mô tả đầu vào build, không chỉ của engine.

### 3.4. Cache mount khác layer cache

BuildKit cung cấp mount tạm cho bước `RUN`:

```dockerfile
# syntax=docker/dockerfile:1
FROM node:22-alpine
WORKDIR /app
COPY package.json package-lock.json ./
RUN --mount=type=cache,target=/root/.npm \
    npm ci --omit=dev
COPY src/ ./src/
CMD ["node", "src/server.js"]
```

Cache mount cho `/root/.npm` giúp tái sử dụng các gói npm đã tải khi lệnh cài dependency **phải chạy lại**. Nội dung cache mount không được dùng như một phần cần thiết của image cuối và không nên coi đó là nơi lưu trữ bền vững cho dữ liệu nghiệp vụ.

**So sánh:**

| Cơ chế | Mục đích | Khi nào phát huy tác dụng? |
| --- | --- | --- |
| Layer/instruction cache | Tái sử dụng kết quả build trước khi đầu vào không đổi | Bước `RUN` có thể được bỏ qua hoàn toàn |
| `RUN --mount=type=cache` | Tái sử dụng dữ liệu tải/biên dịch cho lần chạy lại của một bước | `RUN` chạy lại nhưng cache thư viện/gói còn hữu ích |
| External cache `--cache-to` / `--cache-from` | Đưa metadata/cache cần thiết qua các lần build hoặc runner khác | CI chạy trên máy mới hoặc builder mới có quyền truy cập cache |
| `.dockerignore` / copy chọn lọc | Giảm đầu vào không cần thiết và vô hiệu hóa cache ngoài ý muốn | Trước lúc builder xử lý context/COPY |

Những cơ chế này bổ trợ nhau, không thay thế nhau.

## 4. Buildx quản lý builder như thế nào?

Một **builder** là một môi trường BuildKit được Buildx biết đến. Nó có **driver** quyết định BuildKit chạy ở đâu, được quản lý như thế nào và hỗ trợ xuất/cất kết quả ra đâu.

Các lệnh quan sát trước khi thay đổi gì:

```bash
docker buildx version
docker buildx ls
docker buildx inspect
```

Ví dụ tên builder `default` thường xuất hiện và gắn với Docker Engine hiện tại. Tuy nhiên, máy người học có thể có nhiều Docker contexts, builder được tạo từ trước hoặc Docker Desktop quản lý backend; không dựa vào tên cố định để kết luận.

### 4.1. Một số driver phổ biến

| Driver | BuildKit chạy ở đâu? | Tình huống thường gặp | Điểm cần nhớ |
| --- | --- | --- | --- |
| `docker` | BuildKit tích hợp với Docker Engine | Build local mặc định trên nhiều máy | Thường tiện cho build và đưa kết quả vào local image store |
| `docker-container` | BuildKit daemon chạy trong container do Buildx quản lý | Builder chuyên dụng, cache và multi-platform linh hoạt | Image build có thể **không tự xuất vào local Docker image store** |
| `remote` | Kết nối đến BuildKit daemon đã được triển khai riêng | Builder tập trung/host build khác | Cần cấu hình địa chỉ, auth và quyền của backend |
| `kubernetes` | Worker BuildKit được quản lý qua Kubernetes khi plugin/cluster hỗ trợ | CI/build phân tán theo cluster | Cần RBAC, resource policy và bảo mật backend tương ứng |

Các driver có khả năng và giới hạn khác nhau về platform, cache exporter, output và loại worker. **Không phải mọi tùy chọn khả dụng giống nhau trên mọi driver và Docker Engine version.**

### 4.2. Tạo builder dùng docker-container

Trên máy được phép tạo builder mới:

```bash
docker buildx create \
  --name learn-buildkit \
  --driver docker-container \
  --use

docker buildx inspect --bootstrap
docker buildx ls
```

Giải thích:

- `create`: đăng ký một builder có tên `learn-buildkit`.
- `--driver docker-container`: yêu cầu dùng backend BuildKit chạy qua container.
- `--use`: chọn builder đó cho các lệnh Buildx phù hợp.
- `inspect --bootstrap`: khởi tạo/kiểm tra backend, có thể tạo hoặc start container BuildKit; khác một lệnh chỉ đọc metadata.
- `ls`: quan sát danh sách builder, driver, endpoint và trạng thái.

Nếu môi trường rootless, Docker Desktop hoặc CI bị giới hạn quyền, thao tác bootstrap có thể cần cấu hình hoặc quyền đặc biệt. Không tự tạo builder trên host production nhiều người dùng nếu chưa có quyền quản trị tương ứng.

### 4.3. Builder được chọn ảnh hưởng cache và kết quả

Khi đổi builder, bạn có thể thấy:

- Cache đã có ở builder A **không tự có** ở builder B.
- Danh sách platform hỗ trợ khác nhau tùy worker.
- Kết quả build thành công nhưng **không có image trong `docker image ls`** nếu builder chưa export theo cách phù hợp.
- `docker build` và `docker buildx build` có thể chọn backend khác do quy tắc chọn builder.

Để tránh mơ hồ trong CI, gọi builder tường minh:

```bash
docker buildx build \
  --builder learn-buildkit \
  --load \
  -t learn-buildkit-demo:1.0 \
  .
```

Lệnh `--load` thích hợp cho kết quả image **một platform** dùng để chạy/test trên máy local. Với build multi-platform và một số kiểu image store, `--push` hoặc một exporter khác phù hợp hơn (chi tiết ở phần sau).

## 5. Thực hành: một Dockerfile, hai giao diện build

Mục tiêu: build một ứng dụng Go nhỏ, quan sát BuildKit, sau đó build với builder riêng và thấy ý nghĩa của `--load`. Ví dụ dùng Linux containers; cần Docker Engine/Buildx, quyền build và khả năng tải base images nếu chúng chưa được cache.

### 5.1. Chuẩn bị dự án

```text
buildkit-lab/
├── Dockerfile
├── go.mod
└── main.go
```

Nội dung `go.mod`:

```text
module example.com/buildkit-lab

go 1.24
```

Nội dung `main.go`:

```go
package main

import "fmt"

func main() {
    fmt.Println("hello from a BuildKit build")
}
```

Nội dung `Dockerfile`:

```dockerfile
# syntax=docker/dockerfile:1
FROM golang:1.24-alpine AS build
WORKDIR /src
COPY go.mod main.go ./
RUN --mount=type=cache,target=/root/.cache/go-build \
    CGO_ENABLED=0 GOOS=linux go build -o /out/demo .

FROM alpine:3.21 AS runtime
COPY --from=build /out/demo /usr/local/bin/demo
USER 65532:65532
ENTRYPOINT ["/usr/local/bin/demo"]
```

**Vì sao ví dụ phù hợp?**

- `# syntax=docker/dockerfile:1` chọn frontend Dockerfile phù hợp với tính năng BuildKit.
- Stage `build` có Go toolchain; stage `runtime` chỉ nhận binary đã biên dịch.
- `RUN --mount=type=cache,target=/root/.cache/go-build` cho phép tái sử dụng cache biên dịch Go khi có thể.
- `CGO_ENABLED=0` tránh phụ thuộc libc trong ví dụ Go thuần này.
- `USER 65532:65532` cho runtime chạy bằng UID/GID không phải root. Chương trình chỉ in thông điệp và không cần ghi file.
- Base image `alpine:3.21` của stage cuối đủ để thực thi binary, nhưng việc BuildKit tạo image **không làm BuildKit xuất hiện trong image runtime**.

### 5.2. Build bằng docker build

Đứng trong thư mục `buildkit-lab`:

```bash
docker build --progress=plain -t learn-buildkit-demo:docker .
docker image inspect -f '{{.Config.Entrypoint}}' learn-buildkit-demo:docker
docker run --rm learn-buildkit-demo:docker
```

Dòng output mong đợi của container:

```text
hello from a BuildKit build
```

`--progress=plain` yêu cầu hiển thị output build theo kiểu văn bản, tiện xem bước nào lấy cache. Tùy phiên bản CLI/backend, cách trình bày log có thể khác nhau; nếu tùy chọn không được hỗ trợ, dùng `docker build -t ... .` rồi kiểm tra kết quả.

Lặp lại build:

```bash
docker build --progress=plain -t learn-buildkit-demo:docker .
```

Bạn thường thấy một số bước có trạng thái cache hit. Đây là **dấu hiệu có thể tái sử dụng kết quả phù hợp**, không phải cam kết rằng mọi bước được cache trên mọi máy.

### 5.3. Build bằng Buildx với builder riêng

Nếu đã tạo `learn-buildkit` ở phần 4:

```bash
docker buildx build \
  --builder learn-buildkit \
  --progress=plain \
  --load \
  -t learn-buildkit-demo:buildx \
  .

docker image inspect learn-buildkit-demo:buildx
docker run --rm learn-buildkit-demo:buildx
```

Nếu không có `--load` hoặc exporter tương ứng, builder `docker-container` có thể chỉ giữ kết quả trong bộ nhớ/cache của builder mà **không đưa image đã tag vào image store của Docker Engine local**.

Đó là lý do lệnh build có thể báo thành công, nhưng `docker run learn-buildkit-demo:buildx` lại đi tìm image trên registry và không thấy image vừa build: kết quả **chưa được export tới nơi Docker Engine local sử dụng**. Bổ sung `--load` khi mục tiêu là chạy image **single-platform** tại máy local.

### 5.4. Thay tệp nguồn và quan sát cache

Trong `main.go`, sửa thông điệp được in ra (ví dụ thêm từ `v2`), rồi build lại:

```bash
docker buildx build \
  --builder learn-buildkit \
  --progress=plain \
  --load \
  -t learn-buildkit-demo:buildx .
```

Các bước `COPY` và `RUN go build` có thể phải chạy lại do file nguồn thay đổi, trong khi việc tải base image và các phần độc lập phù hợp vẫn có thể được cache. Cache mount có thể giúp compiler tái sử dụng dữ liệu giữa những lần chạy `go build`.

Đừng chỉ so thời gian một lần build đầu và một lần build sau rồi kết luận thay đổi nào nhanh hơn: hiệu ứng tải base image, mạng, cache nóng/lạnh, CPU host, thiết lập Buildx driver và BuildKit version đều ảnh hưởng. Muốn đo thực nghiệm, giữ các điều kiện đầu vào nhất quán và so sánh nhiều lần.

### 5.5. Dọn môi trường thực hành

Nếu không còn dùng image và builder vừa tạo:

```bash
docker image rm \
  learn-buildkit-demo:docker \
  learn-buildkit-demo:buildx

docker buildx rm learn-buildkit
```

Chỉ thực hiện với **builder `learn-buildkit` do chính bài thực hành tạo**. Xóa builder có thể làm mất cache/metadata build riêng của builder đó, nên phải kiểm tra có người khác hoặc job CI nào đang sử dụng nó hay không. Không chạy các lệnh dọn toàn bộ Docker system, BuildKit cache hoặc volume trên máy chia sẻ chỉ để kết thúc bài tập.

## 6. Đích xuất kết quả: --load, --push và --output

**Build thành công** chỉ có nghĩa backend hoàn thành bản dựng và exporter được chọn xử lý kết quả theo cấu hình. Nó **không đồng nghĩa image chắc chắn xuất hiện trong kho image local**.

| Cách xuất | Ý nghĩa | Khi nào dùng |
| --- | --- | --- |
| Mặc định với driver `docker` thường gặp | Thường đưa image vào image store local của Docker Engine | Build rồi chạy ngay trên host local |
| `--load` | Xuất image theo cơ chế nạp vào image store local (thường `type=docker`) | Test image single-platform tại máy build |
| `--push` | Xuất image lên registry đã chỉ định | CI/CD, triển khai từ registry |
| `--output type=local,dest=...` | Xuất tệp kết quả build ra thư mục trên máy client theo cơ chế hỗ trợ | Lấy binary/artifact từ build |
| `--output type=oci,dest=...` | Xuất định dạng OCI layout/archive theo cấu hình cụ thể | Trao đổi artifact/đóng gói theo quy trình |
| Không chỉ định output thích hợp với builder riêng | Kết quả có thể còn trong cache của builder, không phải image local | Không phù hợp nếu bước kế tiếp cần `docker run` local |

Ví dụ xuất binary hoặc tập tệp mà không cần container runtime:

```dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.21 AS artifact
RUN mkdir -p /out && printf 'generated\n' > /out/result.txt

FROM scratch AS export
COPY --from=artifact /out/ /
```

Build và export tệp:

```bash
docker buildx build \
  --target export \
  --output type=local,dest=./exported \
  .
```

Sau build, dự kiến `./exported/result.txt` xuất hiện ở máy **đang chạy CLI/build output handler**. Đường dẫn này minh họa exporter kiểu local; khi dùng builder remote hoặc Docker Desktop, cần hiểu nơi output thực tế được ghi dựa trên cơ chế exporter của client/driver.

### 6.1. Build đa nền tảng

Docker image multi-platform thường là một **image index/manifest list** tham chiếu tới các image theo platform, ví dụ `linux/amd64` và `linux/arm64`.

Ví dụ minh họa triển khai **chỉ khi đã có registry và quyền push**:

```bash
docker buildx build \
  --builder learn-buildkit \
  --platform linux/amd64,linux/arm64 \
  -t registry.example.com/my-team/demo:1.0 \
  --push \
  .
```

`registry.example.com/my-team/demo:1.0` là placeholder, không phải registry thực tế của bài tập. Lệnh này có thể cần builder hỗ trợ các platform tương ứng; build cross-platform qua QEMU/binfmt, multi-node builder hoặc cross-compilation có đặc điểm và hiệu năng khác nhau. Không mặc định mọi builder đều build được mọi OS/architecture.

Có thể xem platform của builder:

```bash
docker buildx inspect --bootstrap
```

Và xem manifest image đã push:

```bash
docker buildx imagetools inspect registry.example.com/my-team/demo:1.0
```

Lệnh `imagetools inspect` cần image có thật và được phép truy cập. **Mặc định của nhiều image store “classic”** không hỗ trợ nạp một multi-platform index bằng `--load` theo cách thông thường, trong khi image store dựa trên containerd ở các môi trường hiện đại có thể hỗ trợ multi-platform tốt hơn. Khi mục tiêu là phân phối image đa nền tảng, `--push` lên registry có hỗ trợ là cách thường dùng và giảm mơ hồ.

## 7. BuildKit tối ưu hiệu năng theo cách nào?

### 7.1. Song song hóa những nhánh độc lập

Một Dockerfile nhiều stage:

```dockerfile
FROM alpine:3.21 AS tools
RUN echo "tools" > /tools.txt

FROM alpine:3.21 AS docs
RUN echo "docs" > /docs.txt

FROM alpine:3.21 AS release
COPY --from=tools /tools.txt /tools.txt
COPY --from=docs /docs.txt /docs.txt
CMD ["sh"]
```

Hai stage `tools` và `docs` không phụ thuộc nhau cho tới khi `release` cần kết quả. BuildKit có thể tổ chức thực thi phù hợp với DAG, thay vì bắt buộc thực hiện mọi bước một cách tuần tự theo thứ tự văn bản. Tuy nhiên, khả năng thực sự chạy đồng thời còn phụ thuộc builder, tài nguyên CPU/RAM, driver, cache và giới hạn workers.

Khi chỉ build một target không cần một stage khác, BuildKit có thể bỏ qua stage không liên quan. Điều này giúp Dockerfile nhiều stage dễ tái sử dụng, nhưng không thay thế nhu cầu thiết kế dependency hợp lý.

### 7.2. Truyền build context có chọn lọc

BuildKit có thể tối ưu trao đổi dữ liệu của context với builder, nhất là trong các trường hợp chỉ cần một phần của source. Dù vậy, **`.dockerignore` vẫn cần thiết** để loại credential, cache và output không dùng đến.

```dockerignore
**/.git
**/node_modules
**/.env
**/.env.*
**/*.pem
**/*.key
**/dist
**/coverage
```

Một build context rất nhỏ **không chứng minh** nó không chứa secret. Ngược lại, context lớn đôi khi chứa dữ liệu hợp lệ; đánh giá cần dựa trên tệp thực sự cần để build và giới hạn quyền truy cập builder.

### 7.3. External cache cho CI ngắn hạn

Với runner CI tạo mới mỗi lần, local cache thường không tồn tại qua các job. BuildKit hỗ trợ cơ chế export/import cache qua nhiều backend, ví dụ registry cache khi driver hỗ trợ:

```bash
docker buildx build \
  --builder learn-buildkit \
  --cache-from type=registry,ref=registry.example.com/my-team/demo:buildcache \
  --cache-to type=registry,ref=registry.example.com/my-team/demo:buildcache,mode=max \
  -t registry.example.com/my-team/demo:1.0 \
  --push .
```

Đây là **lệnh tham khảo**, chỉ chạy khi registry, quyền xác thực, driver và chính sách bảo mật đã được thiết lập. Cache exporter hỗ trợ khác nhau giữa driver; một số tính năng yêu cầu backend/build driver thích hợp.

Với cache trên registry:

- Người build cần quyền đọc/ghi repository cache.
- Dữ liệu cache có thể chứa layer hoặc thông tin build trung gian nhạy cảm nếu Dockerfile xử lý secret sai.
- Nhập cache từ nguồn không đáng tin cậy là vấn đề cần kiểm soát như mọi artifact của chuỗi cung ứng.
- Cần đặt chiến lược tag, retention, invalidation và quyền truy cập để tránh cache phình to hoặc bị ghi đè ngoài ý muốn.

## 8. BuildKit liên quan bảo mật và chuỗi cung ứng ra sao?

BuildKit mở rộng cách cấp input và tạo metadata, nhưng **không tự biến Dockerfile nguy hiểm thành an toàn**.

### 8.1. Không dùng ARG hoặc ENV để đưa secret

Những cách như:

```dockerfile
ARG TOKEN
ENV API_TOKEN=$TOKEN
```

không phải giải pháp bảo vệ secret: dữ liệu có thể lộ qua cấu hình image, build history, attestation hoặc log tùy quá trình build. `COPY` secret vào một layer rồi `RUN rm` ở layer sau cũng không xóa được byte đã có ở layer trước.

Khi bước build cần thông tin nhạy cảm, BuildKit có cơ chế secret mount:

```dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.21
RUN --mount=type=secret,id=build_token,required=true \
    test -s /run/secrets/build_token
```

Và cách truyền vào builder:

```bash
docker buildx build \
  --secret id=build_token,src=/path/to/allowed/token-file \
  --load -t secret-check:local .
```

Đường dẫn `/path/to/allowed/token-file` chỉ là placeholder. Không đưa secret thật vào dự án thử nghiệm hoặc in nội dung token lên màn hình. Secret mount không được tự động đóng gói vào layer cuối, nhưng **script build vẫn có khả năng cố ý ghi hoặc gửi secret ra ngoài**; vì thế chỉ chạy code build đáng tin cậy.

BuildKit cũng hỗ trợ SSH mount cho những trường hợp build cần truy cập repository qua SSH, với quyền và thời hạn được quản trị.

### 8.2. Builder là một vùng tin cậy

Với builder chạy từ xa, môi trường build có thể nhận **source code, context, secret được cấp và artifact trung gian** theo quy trình. Hãy đặt các câu hỏi:

- Ai vận hành builder, ai có quyền chạy Dockerfile và điều khiển BuildKit daemon?
- Cache và artifact tạm được lưu ở đâu, trong bao lâu?
- Có dùng container build chung cho code không tin cậy với code production không?
- Secret có giới hạn theo job/repository, có bị in vào log hoặc layer không?
- Image base, Dockerfile frontend và output registry có được kiểm soát theo digest/chính sách tổ chức không?

Chạy BuildKit qua container/worker riêng giúp tăng linh hoạt quản trị, **không đồng nghĩa tự cô lập an toàn mọi workload**. Đánh giá quyền của daemon, host, worker, network, volume và registry vẫn cần thiết.

### 8.3. Provenance, SBOM và xác minh artifact

Buildx có các tùy chọn hỗ trợ attestation/provenance và SBOM khi backend/output phù hợp, ví dụ `--provenance` hoặc `--sbom`. Mục đích là bổ sung thông tin về quá trình xây image và thành phần phần mềm để tăng khả năng truy vết.

Nhưng:

- Khả năng tạo/lưu/đẩy attestation phụ thuộc phiên bản Buildx/BuildKit, driver và kiểu output.
- Không nên giả định attestation được giữ nguyên khi chỉ `--load` vào mọi loại local image store.
- SBOM không thay thế quét lỗ hổng, kiểm thử, ký image và chính sách phát hành.
- Khi bảo mật được ưu tiên, cần xác định rõ **image digest**, provenance, quyền builder và đường đi artifact tới registry/triển khai.

## 9. Chẩn đoán các lỗi dễ nhầm

| Triệu chứng | Khả năng liên quan | Cách xác minh |
| --- | --- | --- |
| `docker buildx` không tồn tại | CLI chưa cài/nhận plugin Buildx, bản cũ hoặc packaging đặc biệt | `docker version`, `docker buildx version`, kiểm tra cài đặt plugin |
| `docker build` dùng cache khác `docker buildx build` | Hai lệnh chọn builder/driver khác nhau | `docker buildx ls`, tùy chọn `--builder`, Docker context |
| Build thành công nhưng `docker image ls` không thấy tag | Builder `docker-container` chưa export image vào local store | Dùng `--load` cho single-platform hoặc `--push` khi phát hành |
| `docker run` thử pull dù vừa build | Kết quả không được `--load` hoặc tag/context không khớp | `docker image inspect TAG`, `docker context show` |
| `RUN --mount=type=cache` không được nhận | Frontend/BuildKit hoặc cú pháp Dockerfile không phù hợp | `# syntax=docker/dockerfile:1`, `docker buildx version`, builder |
| `COPY` không thấy file | Context sai, file bị `.dockerignore` loại hoặc source ngoài context | Xem lệnh build, `.dockerignore` và path của `COPY` |
| Build multi-platform báo unsupported platform | Builder/worker/QEMU/binfmt/cross-compiler chưa phù hợp | `docker buildx inspect --bootstrap`, `--platform` |
| `--load` multi-platform lỗi trên máy này nhưng hoạt động ở máy khác | Khác driver/image store hoặc khả năng hỗ trợ multi-platform | Kiểm tra driver, Docker Engine image store và exporter |
| BuildKit cache không được tái sử dụng | Input/args/base image đổi, builder khác hoặc cache bị prune | Xem output `--progress=plain`, builder, cache importer/exporter |
| `--cache-to type=registry` không hỗ trợ | Driver hoặc cấu hình image store chưa hỗ trợ exporter đó | Xem driver trong `buildx ls`, chọn builder phù hợp |
| `buildx inspect --bootstrap` không start được | BuildKit container/daemon thiếu quyền, tài nguyên hoặc bị policy chặn | Kiểm tra Docker Engine, log backend, quyền context |
| Image tag có nhưng không chạy được trên CPU hiện tại | Sai platform/architecture hoặc image index thiếu platform phù hợp | `docker image inspect`, manifest registry, `--platform` |
| `RUN` lấy package cũ do cache | Bước build được tái sử dụng dù tài nguyên bên ngoài thay đổi | Pin phiên bản, cập nhật đầu vào có kiểm soát và xem chính sách cache |
| Cache registry giúp build nhanh nhưng gây lo ngại lộ dữ liệu | Có thể có layer trung gian hoặc metadata nhạy cảm | Rà soát Dockerfile, secret mounts, ACL, retention và dữ liệu export |

### 9.1. Quy trình kiểm tra nhanh

```bash
# 1. Xác định CLI và Docker context
docker version
docker context show

# 2. Xác định Buildx và các builder
docker buildx version
docker buildx ls
docker buildx inspect

# 3. Xác định image đã được export tới đâu
docker image ls
docker image inspect learn-buildkit-demo:buildx

# 4. Khi cần xem rõ từng bước cache
docker buildx build --progress=plain --load -t learn-buildkit-demo:check .
```

Nếu `docker image inspect` báo không tìm thấy tag sau khi build bằng builder riêng, hãy kiểm tra exporter trước khi thử sửa Dockerfile. Nếu `docker buildx build` chọn sai backend, dùng `--builder TEN_BUILDER` một cách rõ ràng.

### 9.2. Những câu hỏi trước khi tối ưu

1. **Build đang chạy ở đâu?** Docker Engine tích hợp, BuildKit container, builder remote hay Kubernetes?
2. **Ai quản lý cache?** Local theo builder hay external cache có vòng đời/ACL riêng?
3. **Đầu vào nào thật sự thay đổi?** Source code, dependency manifest, base image, build args hay Dockerfile?
4. **Đầu ra phải đi đâu?** Local image store, registry multi-platform hay một thư mục artifact?
5. **Dữ liệu nhạy cảm có đi vào builder?** Có tệp secret trong context, `ARG/ENV`, mount secret hoặc token registry?
6. **Cách xác minh kết quả là gì?** Run/test image theo platform phù hợp, kiểm tra digest/attestation và bước triển khai.

## 10. Bài tập tự kiểm tra

1. **`docker build` có phải một build engine độc lập với BuildKit không?** Không. Nó là giao diện lệnh; các bản Docker hiện đại thường dùng BuildKit làm backend.
2. **Buildx có thay Dockerfile không?** Không. Buildx là plugin quản lý/gọi builder; Dockerfile frontend vẫn diễn giải Dockerfile để BuildKit xử lý.
3. **LLB là gì?** Biểu diễn đồ thị thao tác cấp thấp mà BuildKit solver sử dụng để giải quyết dependency và cache.
4. **Vì sao `docker buildx ls` quan trọng khi hai máy build ra kết quả/hiệu năng khác nhau?** Nó cho biết builder/driver/endpoint/platform có thể khác nhau.
5. **Build `docker-container` báo thành công nhưng không có image local, phải kiểm tra gì?** Exporter; dùng `--load` để nạp image single-platform hoặc `--push` khi phát hành registry.
6. **Tại sao dùng `--push` cho image multi-platform?** Registry có thể chứa index/manifest tham chiếu các image theo từng platform; khả năng `--load` phụ thuộc local image store.
7. **Cache mount có giống layer cache không?** Không. Layer cache có thể bỏ qua một bước, còn cache mount giúp tái sử dụng dữ liệu khi bước đó chạy lại.
8. **Vì sao build trên runner CI mới thường chậm hơn build ở máy đã dùng nhiều lần?** Local cache của builder có thể chưa có; external cache được cấu hình đúng sẽ hỗ trợ.
9. **`ARG TOKEN` có phải cách truyền secret an toàn không?** Không. Nên dùng BuildKit secret/SSH mount, giới hạn quyền và tránh ghi secret vào log/layer.
10. **Chỉ đổi từ `docker build` sang `docker buildx build` có bảo đảm build nhanh và bảo mật hơn không?** Không. Cần xem backend, driver, input, cache, tài nguyên, Dockerfile và chính sách truy cập.
11. **`docker buildx inspect --bootstrap` chỉ đọc trạng thái?** Không hẳn. Nó có thể khởi tạo/khởi động backend BuildKit.
12. **Build xong `docker image ls` thấy tag có đủ chứng minh image đúng không?** Không. Cần kiểm tra nội dung, runtime test, platform, artifact digest và các tiêu chí phát hành.

## Tài liệu tham khảo

- [Docker Docs – BuildKit](https://docs.docker.com/build/buildkit/): kiến trúc BuildKit, LLB, cache và khả năng tối ưu build.
- [Docker Docs – Docker Build overview](https://docs.docker.com/build/concepts/overview/): các thành phần và luồng thao tác build.
- [Docker Docs – Builders](https://docs.docker.com/build/builders/): builder instances, cách lựa chọn và hành vi của `docker build` so với `docker buildx build`.
- [Docker Docs – Build drivers](https://docs.docker.com/build/builders/drivers/): driver `docker`, `docker-container`, `kubernetes`, `remote`.
- [Docker Docs – Buildx build](https://docs.docker.com/reference/cli/docker/buildx/build/): tùy chọn `--builder`, `--platform`, `--load`, `--push`, `--output` và cache.
- [Docker Docs – Optimize cache usage](https://docs.docker.com/build/cache/optimize/): tổ chức Dockerfile, context và cache mounts.
- [Docker Docs – Build secrets](https://docs.docker.com/build/building/secrets/): secret mount và SSH mount.
- [Docker Docs – Multi-platform builds](https://docs.docker.com/build/building/multi-platform/): image nhiều nền tảng và chiến lược xây dựng.

**Mô hình ghi nhớ:** `docker build` là **cửa vào CLI**; Dockerfile frontend diễn giải cách build; **BuildKit là bộ máy thực thi, cache và export**; **Buildx giúp chọn/quản lý builder và sử dụng các khả năng nâng cao**. Khi điều tra hay tối ưu, hãy xác định **builder nào**, **cache nào**, **đầu vào nào** và **exporter nào** trước khi thay đổi Dockerfile hoặc kết luận image đã sẵn sàng triển khai.
