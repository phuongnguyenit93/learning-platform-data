# Nhập và xuất bộ nhớ đệm giữa các máy chạy

Trong CI/CD, mỗi pipeline thường chạy trên một **runner** mới. Sau khi job kết thúc, filesystem và cache cục bộ của runner có thể bị xóa. Một bản dựng Dockerfile đã mất vài phút tải dependencies, biên dịch hoặc tạo assets lại phải làm từ đầu ở runner kế tiếp, dù mã nguồn gần như không đổi. **BuildKit và Buildx** cho phép **xuất (export)** dữ liệu cache ra một nơi có thể chia sẻ và **nhập (import)** cache đó khi build ở một máy/builder khác, giúp tái sử dụng kết quả những bước không thay đổi.

Bài học thuộc chương **BuildKit và Buildx**, trong module `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER`. Kiến thức này kết nối với Docker Engine, image/layer, Dockerfile, registry, Compose và mục tiêu tối ưu bản dựng, kiểm soát chi phí CI, bảo mật chuỗi cung ứng cũng như xử lý lỗi triển khai. Trọng tâm không chỉ là các cờ `--cache-from`/`--cache-to`, mà còn là **chọn backend, quản lý phạm vi cache, bảo vệ quyền ghi và kiểm chứng cache hit thực tế**.

## 1. Vì sao cache cục bộ không đủ cho nhiều runner?

Một builder BuildKit có **cache nội bộ**: kết quả các thao tác build trước, dependency graph, snapshot filesystem và metadata cần thiết để tái sử dụng. Khi cùng builder chạy lại một bước có các đầu vào liên quan không đổi, nó có thể dùng kết quả đã lưu thay vì thực thi bước đó.

Trong CI dùng runner tạm thời, cache có thể mất khi runner/job kết thúc:

```mermaid
flowchart TD
    R1["Runner A: builder A"] --> B1["Build image lần 1"]
    B1 --> IC1["Cache nội bộ builder A"]
    IC1 --> EXP["Xuất cache ra backend chung"]
    EXP --> STORE["Registry / artifact / GHA cache"]
    STORE --> IMP["Nhập cache"]
    IMP --> R2["Runner B: builder B"]
    R2 --> B2["Build image lần 2, tái sử dụng bước phù hợp"]
```

Nếu không có backend chia sẻ, runner B không tự nhìn thấy cache nằm trong dữ liệu cục bộ của runner A. Ngược lại, nếu hai job thật sự dùng **cùng builder và cache còn tồn tại**, có thể không cần import/export từ xa. Do đó cần hiểu vòng đời của runner trước khi chọn giải pháp.

**Ba khái niệm cần phân biệt:**

| Khái niệm | Chức năng | Vòng đời thường gặp |
| --- | --- | --- |
| **Cache nội bộ của builder** | Lưu kết quả build trong vùng lưu trữ do builder quản lý | Phụ thuộc builder/worker và chính sách dọn dẹp |
| **Cache export** | Đóng gói hoặc công bố metadata/snapshot cache tới một backend | Phụ thuộc registry, object/artifact storage hoặc cache service |
| **Cache import** | Đọc cache đã công bố để tìm kết quả phù hợp cho build mới | Chỉ xảy ra nếu build được cấu hình nguồn import |

Cache là **gợi ý tối ưu**, không phải image triển khai, không phải volume dữ liệu ứng dụng và không phải bằng chứng bảo mật độc lập.

## 2. BuildKit quyết định cache hit như thế nào?

BuildKit mô hình hóa Dockerfile và những nguồn cần thiết dưới dạng một đồ thị công việc, thường được biểu diễn qua các thao tác nội bộ như LLB. Mỗi bước có đầu vào và quan hệ phụ thuộc với các bước trước. Khi có bản ghi cache phù hợp, builder có thể tái sử dụng kết quả.

Ví dụ:

```dockerfile
FROM node:22-alpine
WORKDIR /app

COPY package.json package-lock.json ./
RUN npm ci --omit=dev

COPY src/ ./src/
CMD ["node", "src/server.js"]
```

Nếu chỉ sửa `src/server.js`, các bước `COPY package*.json` và `RUN npm ci` **có thể** giữ cache. Ngược lại, đổi `package-lock.json` thường làm thay đổi đầu vào bước cài dependencies, khiến builder phải chạy lại bước liên quan.

Cache có thể không còn hợp lệ do:

- Nội dung file được `COPY`/`ADD` thay đổi, hoặc tập file trong build context thay đổi.
- Chỉ thị Dockerfile hoặc những build arguments có liên quan thay đổi.
- Base image/lớp đầu vào thay đổi, ví dụ tag được cập nhật sang digest mới.
- Target platform, cấu hình stage, mount hoặc input khác thay đổi.
- Cache không tồn tại, bị dọn, không đọc được, không được export hoặc không được import.

Không coi cache key đơn giản là hash của **một dòng văn bản Dockerfile**; builder xét đồ thị phụ thuộc và những dữ liệu có liên quan. Với lệnh `RUN` tải dữ liệu không khóa phiên bản từ mạng, kết quả cũng có thể thay đổi theo nguồn bên ngoài. **Cache hit không đảm bảo build tái lập đúng mục tiêu** nếu các đầu vào đó không được kiểm soát.

### `CACHED` khác với “build đã thành công”

Log BuildKit thường biểu diễn các bước được tái sử dụng bằng `CACHED` hoặc trạng thái tương ứng. Điều này nghĩa là bước đó không cần chạy lại theo đường đi thông thường của build hiện tại; không tự chứng minh image đã được quét CVE, kiểm thử ứng dụng, ký hoặc triển khai đúng môi trường.

Muốn có bản phát hành tin cậy, vẫn cần kiểm thử, xác minh digest và provenance phù hợp ngay cả khi mọi bước đều cache hit.

## 3. `--cache-from` và `--cache-to`: nguyên tắc sử dụng

Với `docker buildx build`, hai tùy chọn chủ chốt là:

```bash
docker buildx build \
  --cache-from type=BACKEND,... \
  --cache-to type=BACKEND,... \
  --tag my-app:dev \
  .
```

- **`--cache-from`**: cấu hình nguồn cache mà builder sẽ **nhập/đọc** để tìm kết quả build đã có.
- **`--cache-to`**: cấu hình đích mà builder sẽ **xuất/ghi** cache sau quá trình build.
- **`--tag` (`-t`)**: tên tham chiếu cho image output, **không phải nơi lưu cache**.
- **Dấu `.` cuối lệnh**: build context, không phải cache directory.

Với backend `registry` hoặc `local`, thường có thể khai báo cả nguồn và đích. Chẳng hạn:

```bash
docker buildx build \
  --cache-from type=local,src=./.build-cache \
  --cache-to type=local,dest=./.build-cache-new,mode=max \
  --load \
  -t my-app:dev .
```

Ví dụ giả định thư mục `./.build-cache` đã tồn tại và chứa một bản cache hợp lệ; `./.build-cache-new` là đích mới. `--load` nạp **image output** vào Docker image store cục bộ, không phải thao tác “load cache”. Với driver và cấu hình hỗ trợ, bạn có thể xuất cache độc lập với việc xuất image.

**Import và export không phải một cặp sao chép mù.** Cache được xét tính phù hợp với build graph; kết quả không khớp sẽ bị bỏ qua. Một cache cũ vẫn có thể hữu ích cho những bước không đổi, nhưng không được ép builder tái sử dụng kết quả khi đầu vào đã khác.

## 4. Chọn backend cache theo hạ tầng

Buildx/BuildKit hỗ trợ các kiểu cache backend khác nhau; tập backend hoạt động thực tế phụ thuộc **driver, phiên bản builder, cấu hình Docker Engine và dịch vụ bên ngoài**.

| Backend | Cú pháp cơ bản | Phù hợp với | Điểm cần chú ý |
| --- | --- | --- | --- |
| **`local`** | `type=local,src=...` / `type=local,dest=...` | Cache artifact hoặc thư mục chia sẻ giữa job | Phải chuyển/thực sự mount dữ liệu sang runner khác |
| **`registry`** | `type=registry,ref=...` | CI nhiều runner, registry đã có sẵn | Cần push/pull cache artifact và quyền registry |
| **`inline`** | `--cache-to type=inline` | Cache đi cùng image được push | Chỉ hỗ trợ lượng cache kiểu `min` và import từ tham chiếu image |
| **`gha`** | `type=gha,scope=...` | GitHub Actions | Cần môi trường Actions/API, quota, phạm vi chia sẻ phù hợp |
| **`s3` / `azblob`** | Backend tương ứng khi builder hỗ trợ | Một số hạ tầng object storage | Tính khả dụng và mức ổn định tùy phiên bản; cần xác nhận tài liệu/cấu hình trước khi dùng |

Không chọn backend chỉ từ việc tên nó xuất hiện trong CLI help. Ví dụ, **driver `docker` mặc định** có các giới hạn exporter; nhiều backend cache ngoại vi yêu cầu bật **containerd image store** trong Engine hoặc dùng driver khác như **`docker-container`**. `docker-container` thường là lựa chọn rõ ràng cho bài thực hành có cache từ xa.

### 4.1. Cache nội bộ và `inline`

Với inline cache, metadata cache được gắn với image output được phát hành. Khi một runner khác kéo thông tin từ image ở registry, nó có thể dùng chính tham chiếu image làm nguồn cache:

```bash
docker buildx build \
  --cache-to type=inline \
  --push \
  -t registry.example.com/team/app:1.2.0 .
```

Lần build sau:

```bash
docker buildx build \
  --cache-from type=registry,ref=registry.example.com/team/app:1.2.0 \
  --push \
  -t registry.example.com/team/app:1.2.1 .
```

Đây là ví dụ **cú pháp**, giả định registry, repository, credential và Dockerfile đã được cấu hình. Với inline cache, người dùng nhập cache thông qua `type=registry` trỏ đến **image có chứa inline cache**, không qua `type=inline` để import.

Ưu điểm: không phải quản lý tag cache riêng. Hạn chế: inline chỉ xuất cache kiểu **`min`**, có thể không đủ để tái sử dụng toàn bộ bước trung gian trong multi-stage build. Khi cần cache của nhiều stage, `registry` với `mode=max` thường phù hợp hơn.

### 4.2. Registry cache riêng

Backend `registry` ghi dữ liệu cache tới một tham chiếu artifact ở registry:

```bash
docker buildx build \
  --cache-from type=registry,ref=registry.example.com/team/app:buildcache \
  --cache-to type=registry,ref=registry.example.com/team/app:buildcache,mode=max \
  --push \
  -t registry.example.com/team/app:1.2.0 .
```

Lưu ý:

- `app:1.2.0` là **image ứng dụng** được push để triển khai.
- `app:buildcache` là **tham chiếu lưu cache**, không nên coi là image runtime để chạy.
- Registry/BuildKit cần hỗ trợ media type và cơ chế cache export đang dùng.
- CI cần credential hợp lệ: quyền **đọc** cache để import, quyền **ghi** cache để export; không mặc định cấp quyền ghi cho mọi nhánh.

Nếu hai job cùng ghi vào một tham chiếu `:buildcache` mà không phối hợp, bản ghi của job này có thể thay thế kết quả của job khác. Thiết kế **phạm vi cache (scope)** và cách đặt tag là một phần của vận hành CI.

## 5. `mode=min` và `mode=max`: lựa chọn khi xuất cache

Các backend hỗ trợ chế độ export có thể dùng tham số `mode`:

| Chế độ | Nội dung điển hình được export | Tình huống |
| --- | --- | --- |
| `mode=min` | Cache cần cho các layer/kết quả thuộc image cuối được xuất | Artifact đơn giản; muốn giảm dung lượng cache |
| `mode=max` | Bao gồm nhiều kết quả trung gian hơn, kể cả những stage không nằm trong image cuối | Multi-stage, build có bước cài dependencies/biên dịch tốn kém |

Ví dụ Dockerfile:

```dockerfile
FROM golang:1.24-alpine AS build
WORKDIR /src
COPY go.mod go.sum ./
RUN go mod download
COPY . .
RUN CGO_ENABLED=0 go build -o /out/server ./cmd/server

FROM alpine:3.21
COPY --from=build /out/server /server
CMD ["/server"]
```

Khi dùng `mode=min`, các kết quả trung gian của stage `build` có thể **không được giữ đủ** để runner mới tái sử dụng bước `go mod download`. Với `mode=max`, backend có thể lưu cache nhiều bước trong stage `build`, giúp các lần build tiếp theo đạt tỷ lệ hit tốt hơn.

Điểm đánh đổi:

- `mode=max` thường **tăng kích thước và chi phí lưu trữ/truyền cache**.
- Các snapshot từ build stage được export có thể **chứa dữ liệu nhạy cảm** nếu Dockerfile đã ghi secret vào filesystem. `mode=max` vì vậy cần kiểm soát quyền đọc nghiêm ngặt.
- `mode=min` không được bảo đảm đủ cho mọi cache hit; nhưng thường đơn giản hơn với image một stage.
- **Inline cache chỉ hỗ trợ mức `min`**. Nếu cần toàn bộ cache trung gian, dùng backend như `registry` hoặc `local` hỗ trợ `max`.

Không đánh giá `mode=max` luôn nhanh hơn; cần đo kích thước cache và thời gian upload/download trong CI. Với build nhỏ, thời gian export cache có thể vượt phần thời gian tiết kiệm được.

## 6. Chọn builder và kiểm tra khả năng hỗ trợ

Docker CLI `buildx` quản lý một hoặc nhiều **builder instance**. Mỗi builder có driver riêng và phạm vi cache nội bộ riêng. Kiểm tra trạng thái trước:

```bash
docker version
docker buildx version
docker buildx ls
```

Có thể tạo builder dùng driver `docker-container` để dùng các backend ngoại vi rõ ràng:

```bash
docker buildx create \
  --name cache-demo-builder \
  --driver docker-container

docker buildx inspect cache-demo-builder --bootstrap
```

Lệnh tạo builder ở đây chỉ minh họa; không nên chạy nếu đã có builder tên đó hoặc tổ chức quản lý builder dùng chung. `--bootstrap` khởi động/kiểm tra môi trường builder. Nếu dùng `--builder cache-demo-builder` khi build, bạn không nhất thiết phải thay builder mặc định bằng `--use`.

Ví dụ:

```bash
docker buildx build \
  --builder cache-demo-builder \
  --progress=plain \
  --load \
  -t demo:local .
```

`--load` thích hợp với image **một nền tảng** trong cấu hình Docker image store thông thường. Với image multi-platform, thường dùng `--push` tới registry hoặc output format phù hợp; không giả định `--load` làm việc cho mọi manifest list và backend lưu trữ.

### Driver không tương thích thường biểu hiện thế nào?

Một số cấu hình có thể báo lỗi tương tự:

```text
Cache export is not supported for the docker driver
```

Khi gặp, đừng cố sửa Dockerfile một cách ngẫu nhiên. Trước hết hãy xem:

1. Builder đang được chọn và driver hiện dùng (`docker buildx ls`).
2. Docker Engine/Buildx/BuildKit có hỗ trợ backend đó không.
3. Containerd image store đã được bật nếu cần với driver `docker`.
4. CI thực tế có sử dụng builder vừa tạo hay vẫn gọi builder mặc định.

**Không nên tự động thay cấu hình Engine production** chỉ để bật một backend cache trong bài thực hành; có thể chọn builder thử nghiệm riêng.

## 7. Thực hành đầy đủ: chuyển cache từ builder A sang builder B

Bài tập này không yêu cầu registry hoặc credential. Ta dùng hai builder `docker-container` có vùng cache nội bộ độc lập và **backend `local`** để minh họa luồng xuất/nhập; trong CI, thư mục cache được chuyển qua artifact storage hoặc mount chia sẻ giữa runner.

### Điều kiện và phạm vi

Cần Docker Engine hoặc Docker Desktop chạy Linux containers, Docker CLI có Buildx, quyền tạo builder và khả năng tải image nền `alpine:3.21`. Làm trong thư mục riêng `remote-cache-lab/`, không trùng với dự án production.

Nếu các builder tên `cache-lab-a`/`cache-lab-b` đã tồn tại, chọn tên khác; không xóa hoặc tái sử dụng builder không thuộc bài tập.

### Bước 1 — Tạo ứng dụng và Dockerfile

Tạo file `deps.txt`:

```text
example-dependency=v1
```

Tạo file `run.sh`:

```sh
#!/bin/sh
echo "Image built with BuildKit cache"
cat /app/deps.sha256
```

Tạo `Dockerfile`:

```dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.21 AS prepare
WORKDIR /src

COPY deps.txt ./deps.txt
RUN mkdir -p /out \
    && sha256sum deps.txt > /out/deps.sha256

FROM alpine:3.21 AS runtime
WORKDIR /app

COPY --from=prepare /out/deps.sha256 ./deps.sha256
COPY run.sh ./run.sh

CMD ["sh", "/app/run.sh"]
```

Stage `prepare` xử lý đầu vào `deps.txt`; stage `runtime` chỉ lấy file kết quả và `run.sh`. Bước `RUN` trong ví dụ ngắn để dễ thực hành, nhưng tương ứng với những bước đắt hơn như biên dịch native code hoặc cài dependency trong hệ thống thực.

Tạo `.dockerignore`:

```dockerignore
.git
.env
.env.*
*.log
.buildkit-cache
```

Dòng `.buildkit-cache` rất quan trọng: thư mục export cache sẽ nằm cạnh Dockerfile nhưng **không nên trở thành đầu vào `COPY` hoặc bị đưa vào context** khi build lại.

### Bước 2 — Tạo hai builder riêng

```bash
docker buildx create --name cache-lab-a --driver docker-container
docker buildx create --name cache-lab-b --driver docker-container

docker buildx inspect cache-lab-a --bootstrap
docker buildx inspect cache-lab-b --bootstrap
docker buildx ls
```

Kiểm tra rằng hai builder đều sẵn sàng. Nếu máy thiếu quyền hoặc Docker Engine đang dùng cấu hình không hỗ trợ, không tiếp tục với lệnh phá hủy để “sửa” trạng thái; xử lý đúng lỗi môi trường.

### Bước 3 — Build với A và export cache

```bash
docker buildx build \
  --builder cache-lab-a \
  --progress=plain \
  --cache-to type=local,dest=./.buildkit-cache,mode=max \
  --load \
  -t cache-lab:first .
```

Kết quả mong đợi:

- Builder A đọc Dockerfile, sử dụng base image và chạy những bước cần thiết.
- Image output `cache-lab:first` được nạp vào Engine vì có `--load`.
- Thư mục `./.buildkit-cache` chứa **đối tượng cache export** theo định dạng do backend `local` ghi, thường gồm OCI metadata/index và blobs.
- Thư mục đó **không tự được chia sẻ với máy khác**. Muốn runner B truy cập, phải chuyển qua artifact storage, một share phù hợp hoặc giải pháp backend chung.

Kiểm tra image chạy:

```bash
docker run --rm cache-lab:first
```

Kết quả dự kiến có dòng `Image built with BuildKit cache` và checksum của `deps.txt`.

### Bước 4 — Build với B và import từ cache local

```bash
docker buildx build \
  --builder cache-lab-b \
  --progress=plain \
  --cache-from type=local,src=./.buildkit-cache \
  --load \
  -t cache-lab:second .
```

Vì builder B là instance riêng, cache nội bộ ban đầu của nó không phải cache của A. Nó có thể đọc cache export từ thư mục `.buildkit-cache`; nếu đầu vào giống nhau, log BuildKit **dự kiến cho thấy các bước được tái sử dụng** thay vì chạy lại.

Tìm những dấu hiệu như `importing cache`, `CACHED` hoặc các bước giải quyết từ cache trong output `--progress=plain`. Nội dung và định dạng chính xác của log thay đổi theo phiên bản BuildKit; không nên chỉ so thời gian chạy rồi kết luận là import đã hoạt động.

```bash
docker run --rm cache-lab:second
```

Hai image có thể cùng kết quả ứng dụng dù được build bằng **hai builder khác nhau**. Mục đích là chứng minh có thể **mang cache metadata và kết quả** sang builder mới.

### Bước 5 — Kiểm tra invalidation có chọn lọc

Chỉ thay `deps.txt` thành:

```text
example-dependency=v2
```

Build lại bằng builder B:

```bash
docker buildx build \
  --builder cache-lab-b \
  --progress=plain \
  --cache-from type=local,src=./.buildkit-cache \
  --load \
  -t cache-lab:changed .
```

Vì nguồn của `COPY deps.txt` đổi, bước này và các bước phụ thuộc phải được tính toán lại. Một số bước không liên quan có thể vẫn cache hit. Đây là hành vi đúng: **import cache không ép kết quả cũ ghi đè lên đầu vào mới**.

Bước này không `--cache-to`, vì mục tiêu là quan sát invalidation chứ chưa cập nhật artifact cache. Trong CI thật, nên xuất cache mới với một đích hoặc tag có quản lý phiên bản/scope rõ ràng.

### Bước 6 — Dọn tài nguyên của bài tập

Sau khi chắc chắn chỉ đang thao tác với tài nguyên bài tập:

```bash
docker image rm cache-lab:first cache-lab:second cache-lab:changed
docker buildx rm cache-lab-a cache-lab-b
```

Chỉ xóa những image/builder **do chính bài tập tạo**. Thư mục `.buildkit-cache` là dữ liệu trên host, có thể xóa thủ công sau khi xác nhận đúng đường dẫn và không còn công việc dùng tới; không dùng lệnh xóa đệ quy ở một thư mục chưa được xác minh.

**Tương đương trên hai máy vật lý:** chạy bước export trên runner A, upload toàn bộ cache directory sang artifact storage, tải và giải nén thành `./.buildkit-cache` ở runner B, sau đó chạy câu lệnh import. Việc chuyển thư mục, quyền truy cập và thời gian lưu artifact phụ thuộc hệ thống CI đang dùng; Docker không tự thực hiện bước chuyển file này.

## 8. Registry cache trong CI nhiều runner

Khi các runner có kết nối mạng tới registry chung, backend `registry` thường tránh được việc chuyển artifact directory thủ công.

Ví dụ tham chiếu giả định:

```text
registry.example.com/team/orders-api:1.4.2
registry.example.com/team/orders-api:buildcache-main
registry.example.com/team/orders-api:buildcache-feature-x
```

`registry.example.com` chỉ là placeholder; cần dùng registry thực và xác nhận đã đăng nhập hợp lệ.

### Build từ nhánh chính, đọc/ghi cache được bảo vệ

```bash
APP_REF=registry.example.com/team/orders-api:1.4.2
CACHE_REF=registry.example.com/team/orders-api:buildcache-main

docker buildx build \
  --builder cache-demo-builder \
  --platform linux/amd64 \
  --cache-from "type=registry,ref=$CACHE_REF" \
  --cache-to "type=registry,ref=$CACHE_REF,mode=max" \
  --tag "$APP_REF" \
  --push .
```

Ví dụ dùng cú pháp **Bash/sh**. Nó chỉ phù hợp với runner thuộc nhánh/đường triển khai đã được cấp quyền ghi cache và image; đừng copy chạy nguyên lệnh với registry mẫu. Khi chạy PowerShell, cần điều chỉnh cách dùng biến.

Trong cách tổ chức trên:

- **Registry cache tag** là một đích riêng cho kết quả build, không phải image ứng dụng.
- `--push` xuất image ứng dụng đã build tới registry.
- `mode=max` đặc biệt hữu ích khi có nhiều stage, nhưng phải xét dung lượng và nguy cơ intermediate artifacts.
- Những lần build sau cùng môi trường có thể import từ tag `:buildcache-main` mà không cần cùng host.

### Branch feature: đọc cache chính nhưng ghi vào nhánh riêng

Một runner ở nhánh feature có thể đọc cache đã được tin cậy từ main:

```bash
docker buildx build \
  --builder cache-demo-builder \
  --cache-from type=registry,ref=registry.example.com/team/orders-api:buildcache-feature-x \
  --cache-from type=registry,ref=registry.example.com/team/orders-api:buildcache-main \
  --cache-to type=registry,ref=registry.example.com/team/orders-api:buildcache-feature-x,mode=max \
  --push \
  -t registry.example.com/team/orders-api:feature-x .
```

Ví dụ minh họa cho CI có quyền phát hành ở nhánh feature. Với pull request không đáng tin, **không cấp quyền ghi chung** vào cache nhánh chính hoặc tag image production. Nếu PR đến từ fork, thường nên import cache được cho phép và **bỏ `--cache-to`/`--push`** hoặc xuất vào không gian tách biệt, tùy chính sách.

Các tham chiếu cache theo nhánh phải được đặt tên hợp lệ, không dùng nguyên văn tên branch có dấu `/` hoặc ký tự không phù hợp trong tag. CI cần chuẩn hóa tên và đặt chính sách dọn cache của nhánh cũ để tránh chi phí lưu trữ tăng mãi.

### Cache không phải artifact triển khai

Đừng gán cùng một tag cho **image runtime** và **registry cache** của BuildKit theo cách khiến một đối tượng ghi đè đối tượng kia. Dùng hai tham chiếu khác nhau (`:1.4.2` và `:buildcache-main`) để tránh nhầm lẫn. Luôn triển khai bằng image đã được duyệt và ghi lại digest tương ứng, không dùng tag `buildcache`.

## 9. Sử dụng GitHub Actions cache backend (`gha`)

Trong GitHub Actions, Buildx có backend `gha` để sử dụng dịch vụ cache của Actions theo điều kiện môi trường và phiên bản hỗ trợ. Backend này thuận tiện khi không muốn mở rộng kho registry chỉ để lưu cache.

Một workflow tối giản:

```yaml
name: Build with BuildKit cache

on:
  push:
    branches: [main]
  pull_request:

jobs:
  build:
    runs-on: ubuntu-latest
    permissions:
      contents: read
    steps:
      - name: Checkout source
        uses: actions/checkout@v4

      - name: Configure Buildx
        uses: docker/setup-buildx-action@v3

      - name: Build image and reuse cache
        uses: docker/build-push-action@v6
        with:
          context: .
          push: false
          tags: cache-example:ci
          cache-from: type=gha,scope=cache-example
          cache-to: type=gha,scope=cache-example,mode=max
```

Workflow chỉ mang tính ví dụ và cần kiểm tra phiên bản action, chính sách quyền, cache quota và backend API tại thời điểm sử dụng. GitHub Actions có **quy tắc phạm vi truy cập cache theo branch/event**; pull request từ fork và các nhánh khác có thể không cùng quyền đọc/ghi. Không thiết kế cache dùng chung như một kênh cho mã không đáng tin ghi vào nguồn mà pipeline production sẽ nạp.

`scope=cache-example` phân biệt cache của ứng dụng hoặc Dockerfile. Nếu một repository có nhiều image cùng dùng scope mặc định, các bản export có thể thay thế nhau; hãy đặt scope riêng cho từng artifact hoặc nhóm build có chủ đích.

Khi gọi `docker buildx build --cache-to type=gha,...` **thủ công** trong một job, cần bảo đảm các biến môi trường/credential runtime mà GitHub Actions cung cấp đã được chuyển tới Buildx theo cơ chế hỗ trợ. Các action `docker/build-push-action` xử lý phần tích hợp này trong những trường hợp thông thường; một terminal bên ngoài GitHub Actions **không mặc nhiên dùng được** backend `gha`.

### Hạn chế vận hành của cache service

Không xem GitHub Actions cache là kho lưu trữ artifact vĩnh viễn. Dữ liệu có thể bị thu hồi theo retention/quota hoặc do policy của GitHub; API có thể giới hạn tần suất. Nếu cache mất, **build phải vẫn đúng**, chỉ chậm hơn. Quy trình phát hành cần có khả năng hoàn tất khi cache miss.

## 10. Cache mount trong Dockerfile khác remote layer cache

BuildKit hỗ trợ mount tạm, ví dụ:

```dockerfile
# syntax=docker/dockerfile:1
FROM python:3.12-slim
WORKDIR /app

COPY requirements.txt ./

RUN --mount=type=cache,target=/root/.cache/pip \
    pip install -r requirements.txt

COPY src/ ./src/
CMD ["python", "src/app.py"]
```

`RUN --mount=type=cache` cấp một **vùng dữ liệu ghi được do builder quản lý** cho bước `RUN`, thường dùng để tái sử dụng downloads giữa những lần thực thi lệnh. Điều này khác với **cache kết quả bước/layer** mà `--cache-to`/`--cache-from` truyền giữa builders.

| Loại cache | Dùng để làm gì? | Có tự được chuyển đầy đủ khi export layer cache? |
| --- | --- | --- |
| **Layer/result cache** | Bỏ qua bước đã có kết quả tương thích | Đây là mục tiêu chính của backend `local`/`registry`/`gha` |
| **Cache mount (`RUN --mount=type=cache`)** | Giữ dữ liệu như package download cache giữa lần chạy bước `RUN` | **Không mặc định** được chuyển như một nội dung image/layer cache |
| **Image layers** | Nội dung filesystem được xuất trong image cuối | Thuộc artifact image, không đồng nhất toàn bộ build cache |
| **CI artifact cache directory** | Nơi lưu dữ liệu backend `local` để chuyển giữa runner | Chỉ được chia sẻ nếu CI upload/download đúng |

Ví dụ runner B import layer cache từ registry và có thể **bỏ qua toàn bộ lệnh `RUN pip install`** nếu cache hit. Nhưng nếu `RUN pip install` buộc chạy lại, vùng `/root/.cache/pip` của cache mount trên runner B **có thể rỗng** dù registry layer cache đã import thành công.

Nếu cần chia sẻ package download cache riêng, phải thiết kế cách lưu cache mount hoặc dùng proxy/package mirror phù hợp. Đừng mặc định `--cache-to type=registry,mode=max` đồng nghĩa export mọi nội dung mutable cache mount.

### Build secret và cache key

Mount `type=secret` khác `type=cache`. Secret không được tự chép vào image, nhưng **nội dung secret không mặc nhiên tham gia khóa invalidation** của bước `RUN` như một đầu vào thông thường. Nếu thay token/credential làm thay đổi kết quả cần build, phải thiết kế cache invalidation rõ ràng mà không đưa secret vào metadata hay lệnh build công khai.

Tránh đưa token qua `ARG`, `ENV`, `LABEL` hoặc `COPY`; đặc biệt với `mode=max`, cache export có thể chứa intermediate filesystem snapshot có dữ liệu nhạy cảm nếu Dockerfile đã làm rò rỉ từ trước.

## 11. Bảo mật và tính tin cậy của remote cache

**Remote cache là đầu vào của build từ một hệ thống bên ngoài runner hiện tại.** Vì vậy nó cần quản trị tương tự các nguồn artifact và dependency được sử dụng trong pipeline.

### 11.1. Phân quyền đọc/ghi tách biệt

- Pipeline production/main được phép **ghi** cache có phạm vi bảo vệ khi đã chạy theo quy trình tin cậy.
- Pull request không đáng tin chỉ có thể **đọc** những cache đã cho phép, hoặc dùng cache riêng theo nhánh/job.
- Tag cache có chủ sở hữu, retention và cơ chế phân tách theo project/platform.
- Credential registry có phạm vi tối thiểu, không xuất hiện trong Dockerfile hoặc build log.

Một nhánh không tin cậy có thể cố ghi cache có nội dung không mong muốn, thay đổi tag cache hoặc dùng cache làm kênh lưu dữ liệu nhạy cảm. Không coi checksum nội dung **thay thế chính sách quyền ghi và provenance**.

### 11.2. `mode=max` và intermediate layers

Một Dockerfile nhiều stage có thể tạo file tạm, compiler outputs hoặc dữ liệu ở stage build mà image runtime cuối không giữ. Với `mode=max`, một số kết quả của stage trung gian được xuất vào cache backend. Điều này tạo rủi ro nếu:

```dockerfile
# Không thực hành:
RUN echo "sensitive-token" > /tmp/token.txt
RUN rm /tmp/token.txt
```

Dù stage cuối không chứa file đó, cache hoặc layer trung gian có thể vẫn chứa dữ liệu. Nếu secret thực đã bị rò rỉ trong build hoặc cache, cần thu hồi/rotate credential, điều tra phạm vi phát tán và tạo lại artifact sạch; xóa một tag cache không bảo đảm xóa mọi bản sao.

### 11.3. Cache không chứng minh provenance

Một cache hit không chứng minh bước build đã chạy trên runner được tin cậy hoặc đang dùng dependency hợp lệ. Image release vẫn cần:

1. Pin/kiểm soát base image và package dependencies.
2. Xác minh provenance/attestation và chữ ký nếu policy yêu cầu.
3. Tạo hoặc liên kết SBOM với đúng digest.
4. Chạy test và vulnerability scan trên artifact cuối.
5. Phân quyền cache và registry theo nguyên tắc tối thiểu.
6. Ghi logs để điều tra việc import/export cache khi pipeline có bất thường.

Hãy tách **tính đúng của build** khỏi **tốc độ build**. Cache miss là vấn đề hiệu năng; cache nguồn không tin cậy có thể trở thành rủi ro integrity hoặc lộ dữ liệu.

## 12. Cache nhiều platform, nhiều branch và nhiều Dockerfile

Một dự án có thể build các mục tiêu khác nhau:

```text
linux/amd64
linux/arm64
debug
release
api
worker
main
feature/*
```

Nếu mọi job cùng ghi `app:buildcache`, khả năng cache bị ghi đè, thay đổi liên tục và mất lợi ích tăng lên. Cần chọn phạm vi cache rõ ràng.

**Một số nguyên tắc:**

- Đặt cache theo **ứng dụng/service** nếu các service ít chia sẻ bước build.
- Tách cache theo **nhánh hoặc nhánh bảo vệ** để tránh PR ghi đè cache production.
- Với multi-platform, xác định cache backend/manifest hỗ trợ các platform và theo dõi cache hit trên từng kiến trúc. Không suy luận image `amd64` có thể chạy thay cho `arm64`.
- Có thể đọc **nhiều nguồn `--cache-from`** để tận dụng cache nhánh hiện tại và nhánh chính.
- Dọn cache nhánh cũ theo chính sách registry/artifact storage; cache cũ không cần tồn tại vô thời hạn.

Ví dụ import từ nhiều nguồn:

```bash
docker buildx build \
  --cache-from type=registry,ref=registry.example.com/team/app:cache-feature \
  --cache-from type=registry,ref=registry.example.com/team/app:cache-main \
  --tag app:test \
  --load .
```

Ví dụ giả định hai tham chiếu cache thực sự tồn tại và được phép đọc. Builder sẽ xét những kết quả phù hợp; không có cam kết mọi nguồn import đều cache hit. Với image nhiều nền tảng, cần xuất image bằng output phù hợp thay vì mặc định dùng `--load` như ví dụ một nền tảng.

## 13. Chẩn đoán khi đã import nhưng vẫn build lại

| Hiện tượng | Nguyên nhân thường gặp | Cách kiểm tra |
| --- | --- | --- |
| Log không có thông tin import cache | Không truyền `--cache-from`, dùng nhầm builder hoặc backend không được hỗ trợ | `docker buildx ls`, `--progress=plain`, tham số build |
| Lỗi không hỗ trợ `--cache-to` | Builder driver/Engine chưa hỗ trợ backend | Dùng `docker-container` hoặc cấu hình image store phù hợp |
| Không tìm thấy cache registry | Sai `ref`, cache chưa được push hoặc thiếu quyền | Xác nhận registry/tag, login và pull permissions |
| Cache import thành công nhưng `RUN` vẫn chạy | Input/cache key thay đổi, base digest khác, cache không gồm stage cần thiết | So Dockerfile, context, platform, `mode=min/max` |
| Multi-stage không nhận cache phần build | Chỉ export `min` hoặc inline cache | Thử backend hỗ trợ `mode=max`, đo dung lượng |
| Runner B đọc cache local thất bại | Thư mục `src` chưa được chuyển tới B hoặc artifact giải nén sai | Kiểm tra cache directory/index/blobs và path |
| Cache local ngày càng phình | Những blob cache cũ được giữ lại qua nhiều lần export | Quản lý artifact theo phiên/rotation, dọn có kiểm soát |
| Hai nhánh làm cache kém ổn định | Cùng ghi một tag/scope | Dùng tag riêng cho nhánh và main |
| `gha` không hoạt động ngoài Actions | Thiếu runtime env/API/token hoặc backend không được hỗ trợ | Kiểm tra runner, action tích hợp, Buildx/BuildKit |
| Image build đúng nhưng không thấy bằng `docker image ls` | Buildx không xuất image về local store | Thêm `--load` cho image đơn nền tảng hoặc `--push` nếu cần registry |
| Cache hit nhưng dependency đã lỗi thời | Tải phụ thuộc không khóa phiên bản hoặc cache giữ bước cũ | Pin dependency, cập nhật có chủ đích và invalidation |
| Dùng `--no-cache` nhưng mong có cache hit | `--no-cache` yêu cầu không dùng cache của các bước build | Bỏ tùy chọn khi đo tốc độ có cache |
| Export cache rất chậm | `mode=max` lớn, registry/network chậm hoặc artifacts nhiều | Đo riêng thời gian export/import, giảm phạm vi/cache size |
| Export cache báo lỗi quyền | CI chỉ có read permission hoặc token hết hạn | Sửa phân quyền theo scope, không chia sẻ secret rộng |
| Thay code không làm invalid cache đúng như mong đợi | Dockerfile không thực sự đọc file đó hoặc build context/ignore khác | Kiểm tra `-f`, context, `.dockerignore`, inputs |
| Bản cache nghi bị nhiễm dữ liệu nhạy cảm | Dockerfile đã ghi secret vào intermediate layer hoặc metadata | Thu hồi credential, cô lập backend, rebuild an toàn |

### Quy trình debug ngắn gọn

1. Ghi **Builder name/driver** và xác nhận Docker context đang kết nối.
2. Dùng `--progress=plain` để xem có **import cache** và bước nào `CACHED`.
3. Xác nhận cache backend tồn tại, credential đủ quyền, ref/scope đúng.
4. So sánh **base image digest, platform, build args, Dockerfile, context, ignore rules** và stage.
5. Đối chiếu chế độ export (`min`/`max`) với cache của intermediate stages.
6. Đo thời gian **build, import, export** riêng; cache hit chưa chắc khiến tổng CI nhanh.
7. Nếu cache miss vẫn nghi ngờ, thử build có cache nội bộ trên cùng builder để tách vấn đề **key invalidation** khỏi vấn đề **truyền cache qua backend**.

Đừng dùng `docker system prune -a` hoặc `docker buildx prune` trên host chia sẻ chỉ để “thử lại”: chúng có thể xóa nhiều cache/image đang được workflow khác dùng. Với bài tập, ưu tiên builder riêng và chỉ dọn đúng tài nguyên đã tạo.

## 14. Checklist áp dụng cho CI/CD production

| Câu hỏi | Tiêu chí đạt |
| --- | --- |
| Có thực sự cần remote cache? | Runner ephemeral hoặc builder phân tán làm mất cache nội bộ |
| Backend nào phù hợp? | Local artifact, registry, inline hay GHA theo hạ tầng và mức lưu trữ |
| Driver/phiên bản hỗ trợ chưa? | Đã kiểm tra Buildx/BuildKit và backend hoạt động |
| Cache ref/scope có được đặt rõ? | Theo image, branch, platform hoặc pipeline theo nhu cầu |
| Có tách quyền đọc/ghi? | Không cho PR không tin cậy ghi cache nhánh bảo vệ |
| `mode=min` hay `max` hợp lý? | Dựa vào multi-stage, dung lượng và thời gian export |
| Secret được cấp an toàn? | BuildKit secrets/SSH mount, không lưu trong layers/cache |
| Cache dùng chung có retention/quota? | Có dọn cache cũ và theo dõi chi phí |
| Build thiếu cache có còn đúng? | Có thể build từ source khi cache miss |
| Các dependency có khóa phiên bản? | Base/lockfile và chiến lược cập nhật rõ |
| Image output có được xuất đúng? | Có `--load`, `--push` hoặc output phù hợp |
| Có bằng chứng về hiệu quả? | Log cache hit, thời gian build trước/sau, dung lượng cache |
| Có quy trình chứng thực artifact? | Digest, scan, SBOM/provenance/chữ ký theo policy |
| Có kịch bản rollback/khắc phục cache hỏng? | Có thể tạm bỏ cache, cô lập backend và build mới |

## 15. Câu hỏi tự kiểm tra

1. Vì sao CI runner tạm thời thường không tái sử dụng được cache nội bộ của lần build trước?
2. `--cache-from` và `--cache-to` có vai trò khác nhau như thế nào?
3. Image output `--push`/`--load` khác với cache export ở điểm nào?
4. `type=local` giúp chuyển cache giữa hai máy bằng cách nào? Có tự đồng bộ file hay không?
5. Khi nào `type=registry` tiện hơn cache local?
6. Inline cache có ưu điểm gì và vì sao chưa đủ cho mọi bước trong multi-stage build?
7. `mode=min` và `mode=max` khác nhau ở mức dữ liệu trung gian được export ra sao?
8. Vì sao driver `docker` có thể không hỗ trợ backend cache mà `docker-container` hỗ trợ?
9. Hai builder khác nhau trên cùng một máy có thể chứng minh cơ chế export/import cache không?
10. Nếu một file trong context thay đổi, tại sao import cache không thể ép bước `COPY` cũ được tái sử dụng?
11. `RUN --mount=type=cache` khác với remote layer cache như thế nào?
12. Vì sao cache mount của `pip` có thể rỗng ở runner B dù runner B import layer cache thành công?
13. Vì sao nên dùng scope riêng cho nhiều image khi lưu cache bằng GitHub Actions?
14. Điều gì xảy ra nếu nhiều nhánh cùng ghi vào một registry cache tag?
15. Vì sao pull request không đáng tin không nên có quyền ghi cache chính của production?
16. `mode=max` làm tăng rủi ro lộ dữ liệu intermediate như thế nào?
17. Dùng `--no-cache` ảnh hưởng ra sao đến việc đo hiệu quả remote cache?
18. Với multi-platform builds, tại sao cần xét platform và cách xuất manifest/image?
19. Làm sao chẩn đoán tình huống đã import cache nhưng build vẫn chạy lại một stage?
20. Vì sao cache hit không thay thế kiểm thử, vulnerability scan và xác minh nguồn gốc artifact?

**Ghi nhớ:** `docker buildx build --cache-to` **xuất** dữ liệu cache từ builder, còn `--cache-from` **nhập** cache về lần build mới. `local` phù hợp khi có bước chuyển artifact; `registry` phù hợp với nhiều runner; `inline` tiện nhưng giới hạn ở cache `min`; `gha` gắn với hệ sinh thái GitHub Actions. Thiết kế cache phải xét **driver, `mode=min/max`, phạm vi branch/platform, quyền truy cập, dung lượng và tuổi thọ dữ liệu**. Cache giúp build nhanh hơn, nhưng tính đúng và an toàn của image vẫn phải được xác minh độc lập.
