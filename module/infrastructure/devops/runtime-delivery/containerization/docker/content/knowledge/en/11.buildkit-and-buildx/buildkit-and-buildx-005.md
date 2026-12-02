# Cache mount cho dữ liệu được dùng lại khi dựng

Khi build một Docker image, nhiều bước `RUN` phải tải lại những dữ liệu giống nhau: gói npm, wheel Python, module Go, chỉ mục APT hoặc artifact Maven. Docker/BuildKit có thể bỏ qua toàn bộ bước nếu **layer cache** còn hợp lệ. Nhưng khi một bước buộc phải chạy lại, ta vẫn muốn **tái sử dụng những tệp đã tải ở lần trước** thay vì tải từ đầu. Đây là mục đích của **BuildKit cache mount**, khai báo bằng `RUN --mount=type=cache` trong Dockerfile.

Cache mount giúp tăng tốc bản dựng, giảm lưu lượng truy cập registry/package repository và tránh để cache tải package trở thành một phần không cần thiết của image runtime. Tuy nhiên, cache không phải nguồn dữ liệu có bảo đảm tồn tại vĩnh viễn, không phải nơi lưu secret, cũng không đồng nghĩa layer cache sẽ luôn được tái sử dụng.

Bài học thuộc chương **BuildKit và Buildx** của Docker. Chủ đề liên quan trực tiếp đến Dockerfile, image/layer, BuildKit builder, Buildx, tối ưu build, bảo mật chuỗi cung ứng, giới hạn tài nguyên và việc triển khai image qua registry hoặc Docker Compose.

Sau bài này, bạn có thể:

- Phân biệt **layer cache**, **cache mount**, **build cache xuất/nhập bên ngoài** và **volume của container runtime**.
- Dùng `RUN --mount=type=cache,target=...` để cache dữ liệu trung gian khi build.
- Chọn `id`, `sharing=shared|locked|private`, `uid`, `gid`, `mode` phù hợp.
- Tạo Dockerfile dùng cache mount cho pip, npm và APT; hiểu vì sao các package manager cần cách cấu hình khác nhau.
- Xác minh cache được dùng lại qua log/đo thời gian và giải thích hành vi trên CI, builder mới hoặc khi cache bị dọn.
- Xác định rủi ro về tính tái lập, dữ liệu nhạy cảm, nhiễm độc cache, tiêu thụ đĩa và build đồng thời.

## 1. Vì sao đã có layer cache mà vẫn cần cache mount?

Hãy xét một bước:

~~~dockerfile
COPY requirements.txt .
RUN pip install -r requirements.txt
~~~

Nếu input và cấu hình phù hợp cache của bước `RUN` không đổi, BuildKit có thể tái sử dụng kết quả build trước: **không chạy pip**, không cần tải package. Nhưng khi `requirements.txt` thay đổi, bước cài dependency phải chạy lại. Nếu pip không có cache tải package, nó có thể tải lại rất nhiều gói vốn không thay đổi.

Với cache mount:

~~~dockerfile
# syntax=docker/dockerfile:1
RUN --mount=type=cache,target=/root/.cache/pip \
    pip install -r requirements.txt
~~~

Khi bước `RUN` cần thực thi lại, pip có thể tìm dữ liệu đã tải trong `/root/.cache/pip` từ các bản dựng trước dùng cùng cache phù hợp. Bước vẫn phải kiểm tra và cài dependency theo danh sách mới, nhưng không nhất thiết phải tải mọi artifact lần nữa.

~~~mermaid
flowchart TD
    A["Build Dockerfile"] --> B{"Layer cache của RUN còn hợp lệ?"}
    B -->|Có| C["Dùng lại kết quả layer; không chạy RUN"]
    B -->|Không| D["Chạy lại RUN với cache mount"]
    E["Cache mount từ các lần build trước"] --> D
    D --> F{"Gói cần dùng có trong cache hợp lệ?"}
    F -->|Có| G["Tái sử dụng file tải trước"]
    F -->|Không| H["Tải từ package repository"]
    G --> I["Cài dependency và tạo kết quả build"]
    H --> I
~~~

Hai tầng cache khác nhau và **bổ sung** cho nhau:

| Đặc điểm | Layer cache | Cache mount |
| --- | --- | --- |
| Dùng khi nào? | Có thể bỏ qua bước build còn hợp lệ | Hỗ trợ **bước buộc phải chạy lại** |
| Dữ liệu lưu | Kết quả/snapshot của bước build | Thư mục cache do công cụ bên trong `RUN` sử dụng |
| Cách dùng | BuildKit quản lý tự động dựa trên input/cache key | Khai báo tường minh `RUN --mount=type=cache` |
| Ví dụ | Không phải chạy lại `npm ci` nếu lockfile không đổi | npm có thể tận dụng cache tải package nếu `npm ci` phải chạy lại |
| Có tự là một phần của final image? | Kết quả của bước có thể thuộc image | **Nội dung cache mount không tự commit** vào image layer |
| Có được bảo đảm còn mãi? | Không | Không |

Nói ngắn gọn: **layer cache giảm số lần phải chạy lệnh; cache mount giảm công việc phải làm khi lệnh vẫn cần chạy**.

## 2. Cache mount hoạt động thế nào?

BuildKit tạo hoặc tái sử dụng một khu vực lưu trữ cache, sau đó **mount khu vực ấy vào đường dẫn trong filesystem của bước RUN**. Trong thời gian lệnh chạy, package manager có thể đọc và ghi dữ liệu vào đây. Khi bước hoàn tất, kết quả filesystem bên ngoài vùng mount có thể trở thành một phần của layer image, còn nội dung **nằm trong cache mount** vẫn thuộc bộ nhớ cache do builder quản lý.

Ví dụ:

~~~dockerfile
RUN --mount=type=cache,target=/root/.npm npm ci
~~~

Kết quả của `npm ci` được tách làm hai phần:

- Các dependency được cài vào `node_modules` (nếu không mount đường dẫn này) thuộc filesystem của kết quả build, để runtime hoặc stage tiếp theo sử dụng.
- Các tarball/cache npm ghi vào `/root/.npm` thuộc **cache mount**; những tệp này không tự được gói vào image chỉ vì lệnh `npm ci` đã tải chúng.

~~~mermaid
flowchart LR
    A["RUN npm ci"] --> B["/app/node_modules"]
    A --> C["/root/.npm"]
    B --> D["Filesystem diff cho bước RUN"]
    C --> E["BuildKit cache mount"]
    D --> F["Image hoặc stage tiếp theo"]
    E -.->|"Dùng lại ở build khác"| A
~~~

**Quan trọng:** cache mount chỉ tồn tại trong ngữ cảnh build. Nó không phải một named volume của `docker run`, không phải bind mount từ host theo mặc định và không có đường dẫn bảo đảm có thể đọc trên máy Windows/macOS của Docker Desktop. Khu vực lưu thực tế phụ thuộc builder và driver.

### 2.1. Cache mount không phải kho dữ liệu bền

BuildKit có thể dọn cache qua garbage collection, khi `buildx prune` được gọi hoặc khi builder bị xóa/thay mới. Một runner CI ngắn hạn thường khởi đầu với cache mount trống. Bởi vậy, **một bản dựng đúng phải thành công cả khi cache trống**, nếu các nguồn dependency cần thiết vẫn truy cập được.

Không đặt duy nhất một file cấu hình, artifact đầu ra hay source code bắt buộc bên trong cache mount rồi giả định nó sẽ luôn có mặt ở lần build sau. Cache mount là **tối ưu hiệu năng**, không phải cơ chế lưu trữ nguồn dữ liệu chính.

## 3. Cú pháp RUN --mount=type=cache

Cú pháp thường dùng:

~~~dockerfile
# syntax=docker/dockerfile:1
RUN --mount=type=cache,target=/đường/dẫn/cache \
    command
~~~

Đây là cú pháp Dockerfile frontend được BuildKit xử lý. `# syntax=docker/dockerfile:1` ở đầu Dockerfile giúp chọn frontend Dockerfile phù hợp; phiên bản Docker/Buildx của môi trường vẫn cần hỗ trợ tính năng đó.

Các tham số thiết yếu:

| Tham số | Ý nghĩa | Ví dụ / lưu ý |
| --- | --- | --- |
| `type=cache` | Chọn loại mount làm cache | Bắt buộc trong biểu thức |
| `target` (hoặc `dst`) | Đường dẫn cache bên trong bước `RUN` | `target=/root/.cache/pip` |
| `id` | Định danh khu vực cache để tái sử dụng | `id=python-pip-downloads`; mặc định liên quan tới `target` |
| `sharing=shared` | Cho phép nhiều bước/build truy cập cùng cache theo cơ chế chia sẻ | Mặc định; chỉ phù hợp công cụ hỗ trợ đồng thời |
| `sharing=locked` | Yêu cầu các writer truy cập lần lượt, chờ khóa | Hữu ích cho APT |
| `sharing=private` | Khi cần ghi đồng thời, sử dụng cache riêng để tránh tranh chấp | Đổi lấy mức dùng đĩa lớn hơn |
| `uid`, `gid` | Owner số khi tạo thư mục cache mới | Phục vụ `RUN` thực thi với non-root |
| `mode` | Quyền của thư mục cache mới | Ví dụ `mode=0755` |
| `ro` / `readonly` | Mount chỉ đọc khi thực sự muốn đọc mà không ghi cache | Không phù hợp công cụ cần cập nhật cache |

Ví dụ có cấu hình rõ:

~~~dockerfile
RUN --mount=type=cache,id=python-pip-downloads,target=/root/.cache/pip,sharing=shared \
    python -m pip install -r requirements.txt
~~~

**Đường dẫn target phải đúng với công cụ.** Nếu pip ghi cache ở `/home/app/.cache/pip` mà Dockerfile lại mount `/root/.cache/pip`, mount có thể gần như không có tác dụng. Hãy kiểm tra biến môi trường và cấu hình cache của package manager.

### 3.1. Vai trò của id

`id` là cách đặt tên cache trong phạm vi builder, cho phép các bước hợp lệ chia sẻ một cache thay vì mỗi target tạo một khu vực khó kiểm soát.

~~~dockerfile
RUN --mount=type=cache,id=team-app-npm,target=/root/.npm \
    npm ci
~~~

Chọn ID rõ nghĩa để tránh việc vô ý chia sẻ giữa các dependency khác hệ sinh thái hoặc các nhóm không cùng mức tin cậy. Không nhúng secret vào ID. Một ID giống nhau **không có nghĩa** hai builder khác máy sẽ dùng chung dữ liệu: trạng thái cache phụ thuộc builder và việc chia sẻ/export cache.

### 3.2. Lựa chọn sharing phù hợp

| Chế độ | Hành vi mong muốn | Khi cân nhắc |
| --- | --- | --- |
| `shared` | Nhiều build có thể dùng cùng khu vực cache đồng thời | Cache được package manager quản lý an toàn khi truy cập đồng thời |
| `locked` | Writer sau chờ writer trước kết thúc | APT hoặc công cụ dùng database/lock không chịu đồng thời |
| `private` | Tách khu vực ghi khi có cạnh tranh | Công cụ không hỗ trợ dùng chung; đánh đổi tái sử dụng và dung lượng |

Không phải cứ `shared` là an toàn cho mọi trình quản lý package. Khi build song song, cache hỏng hoặc báo lỗi khóa file, cần xác minh tài liệu của công cụ và chuyển sang `locked` hoặc `private` phù hợp thay vì xóa cache liên tục.

### 3.3. UID/GID và lệnh chạy non-root

Ví dụ Alpine dùng người dùng `10001`:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.21

RUN addgroup -S -g 10001 appgroup \
    && adduser -S -D -H -u 10001 -G appgroup appuser \
    && mkdir -p /home/appuser \
    && chown 10001:10001 /home/appuser

USER 10001:10001
RUN --mount=type=cache,id=demo-nonroot-cache,target=/home/appuser/.cache,uid=10001,gid=10001,mode=0755 \
    sh -c 'echo "cache entry" > /home/appuser/.cache/example.txt'

CMD ["id"]
~~~

`uid`/`gid`/`mode` áp dụng khi thư mục cache được tạo. Chúng **không bảo đảm tự động đổi owner của mọi file đã tồn tại** trong một cache được tái sử dụng. Nếu bạn đổi UID của ứng dụng giữa hai lần build, cần đánh giá quyền nội dung cũ và có thể dùng ID cache mới cho chính sách quyền mới.

## 4. Bài thực hành chính: cache mount cho pip

Tạo thư mục `pip-cache-lab` gồm ba file:

~~~text
pip-cache-lab/
├── Dockerfile
├── requirements.txt
└── app.py
~~~

`requirements.txt` (phiên bản minh họa để thí nghiệm; dự án thực tế cần kiểm tra và khóa dependency theo chính sách):

~~~text
idna==3.10
~~~

`app.py`:

~~~python
import idna

print("IDNA version:", idna.__version__)
print("ASCII:", idna.encode("ví-dụ.vn").decode("ascii"))
~~~

`Dockerfile`:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM python:3.13-slim

WORKDIR /app
COPY requirements.txt ./

# Cache các artifact tải về của pip, nhưng không đưa cache đó vào image.
RUN --mount=type=cache,id=pip-cache-lab,target=/root/.cache/pip \
    python -m pip install --disable-pip-version-check -r requirements.txt

COPY app.py ./
CMD ["python", "app.py"]
~~~

Build:

~~~bash
docker buildx build --progress=plain --load -t pip-cache-lab:1 .
docker run --rm pip-cache-lab:1
~~~

Đối với builder thường dùng để build một platform, `--load` giúp nạp image đã build vào image store của Docker Engine để `docker run` sử dụng. Trên một số driver/thiết lập, `docker build` hoặc `docker buildx build` cũng có thể tự nạp image; `--load` được khai báo để thí nghiệm rõ ràng. Bài này không build nhiều platform cùng một lúc.

### 4.1. Phép thử nào chứng minh cache mount có ích?

1. **Build đầu:** nếu builder chưa có layer/cache, bước pip tải và cài package từ index.
2. **Build lại không đổi file:** BuildKit có thể lấy nguyên layer đã cache, vì vậy pip **không chạy**. Đây là bằng chứng layer cache, chưa phải bằng chứng tái sử dụng nội dung cache mount.
3. **Buộc chạy lại bước pip:** tạo một thay đổi có kiểm soát ở danh sách dependency hoặc sử dụng chế độ không lấy layer cache, trong khi giữ builder và cache mount. Quan sát việc package manager dùng lại những artifact đã có.
4. **So sánh thời gian và log:** sử dụng `--progress=plain`, lưu thời gian chạy và dữ liệu tải nếu cần. Tốc độ phụ thuộc registry, mạng, phiên bản pip và trạng thái cache.

Ví dụ buộc thực thi lại các bước:

~~~bash
docker buildx build --progress=plain --no-cache --load -t pip-cache-lab:2 .
~~~

`--no-cache` yêu cầu không tái sử dụng **layer cache** thông thường cho các bước; cache mount vẫn có thể được tận dụng khi còn dữ liệu trong cùng builder. Tuy nhiên, pip cũng có cơ chế revalidation, và không phải mọi artifact luôn được tái sử dụng, nên **không thể cam kết** lượt thứ hai nhanh hơn theo một tỷ lệ cố định.

Sau đó chạy:

~~~bash
docker run --rm pip-cache-lab:2
docker image inspect --format '{{.Size}}' pip-cache-lab:1
docker image inspect --format '{{.Size}}' pip-cache-lab:2
~~~

Hai image có thể có kích thước rất gần nhau; nội dung cache mount không được cộng vào layer image. **Điểm cần so sánh chính** là công việc tải lại khi pip thực thi, không phải luôn là size của image đầu và image sau.

### 4.2. Vì sao không dùng --no-cache-dir với pip cache mount?

Lệnh pip:

~~~bash
python -m pip install --no-cache-dir -r requirements.txt
~~~

vô hiệu hóa cache download/build thông thường của pip. Nếu bạn **đã mount** `/root/.cache/pip` nhằm tái sử dụng cache pip giữa các lần build thì dùng `--no-cache-dir` sẽ làm mục tiêu đó không đạt được. Hai chiến lược đều có thể hợp lý, nhưng trong bối cảnh khác nhau:

| Chiến lược | Ưu điểm | Giới hạn |
| --- | --- | --- |
| Không dùng mount, `pip --no-cache-dir` | Tránh lưu cache tải trong image layer | Bước cài lại có thể phải tải lại nhiều gói |
| `RUN` tạo và dọn cache trong cùng bước | Không giữ cache pip trong layer cuối | Cache không được dùng lại ở bước chạy sau |
| BuildKit cache mount + pip cache bật | Vừa không commit cache vào image, vừa có thể dùng lại ở build khác | Cần quản lý builder/cache/quyền/CI |

Khi muốn tối ưu **thời gian build lặp lại**, cache mount là lựa chọn đáng thử. Khi xây image trong môi trường không giữ builder cache, lợi ích có thể ít hơn.

## 5. Cache mount cho npm

Trong dự án Node.js đã có `package.json` và `package-lock.json`, Dockerfile có thể tách bước cài dependency ra khỏi bước copy mã nguồn:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM node:24-alpine

WORKDIR /app
COPY package.json package-lock.json ./

RUN --mount=type=cache,id=myapp-npm-cache,target=/root/.npm \
    npm ci --omit=dev

COPY src/ ./src/
CMD ["node", "src/server.js"]
~~~

Trong ví dụ:

- `npm ci` sử dụng lockfile để cài phiên bản dependency theo khai báo của dự án.
- `/root/.npm` là cache tải package của npm khi chạy với root trong image này; dữ liệu cache mount không được tự commit vào layer.
- `node_modules` nằm ở `/app/node_modules` và **vẫn được cài vào filesystem layer**, vì ứng dụng cần nó khi chạy.
- `COPY src/` đặt sau bước cài dependency để sửa mã nguồn thông thường không làm mất layer cache của bước `npm ci`.

Đây là ví dụ **dành cho dự án Node.js đã có lockfile và mã nguồn**, không phải đoạn Dockerfile tự chạy nếu thiếu các file đó. Khi package manager chạy với non-root và cache ở home khác, phải sửa `target` và quyền tương ứng. Nếu build frontend chỉ cần `node_modules` ở stage builder, có thể dùng multi-stage để copy artifact cuối sang runtime stage thay vì mang tất cả dependency build đi cùng.

**Không nhầm cache tải với node_modules:** nếu bạn mount `/app/node_modules` thành cache rồi không copy/install dependency vào kết quả image, runtime có thể thiếu module. Chỉ chọn `target` sau khi hiểu đầu ra nào phải thuộc **artifact cuối**, đầu ra nào chỉ dùng để tăng tốc.

## 6. Cache mount cho APT: vì sao cần sharing=locked?

APT lưu nhiều dạng dữ liệu và có cơ chế khóa nội bộ. Chạy hai thao tác APT cùng lúc trên một cache shared có thể dẫn đến tranh chấp. Vì vậy tài liệu Docker thường minh họa APT với `sharing=locked`.

Ví dụ với Debian:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM debian:bookworm-slim

# Một số Docker base image xóa apt cache sau install;
# bỏ chính sách đó nếu chủ đích dùng cache mount để tái sử dụng.
RUN rm -f /etc/apt/apt.conf.d/docker-clean

RUN --mount=type=cache,target=/var/cache/apt,sharing=locked \
    --mount=type=cache,target=/var/lib/apt,sharing=locked \
    apt-get update \
    && apt-get install -y --no-install-recommends ca-certificates
~~~

Các điểm chính:

1. `/var/cache/apt` có thể lưu gói `deb`; `/var/lib/apt` chứa dữ liệu trạng thái/chỉ mục liên quan.
2. `sharing=locked` làm các bước/build cần ghi cùng cache chờ nhau để giảm tranh chấp.
3. Một số image nền có file `docker-clean` khiến cache APT bị dọn tự động sau thao tác cài đặt; nếu dùng cache mount, phải hiểu và điều chỉnh chính sách này.
4. `apt-get update` và `apt-get install` nên được thực hiện cùng bước, để bộ chỉ mục dùng khi cài phù hợp với nguồn package ở thời điểm build.
5. Các package đã cài vẫn là một phần của filesystem image; chỉ dữ liệu tại những đường dẫn mount cache mới tách khỏi layer.

Ví dụ này tối ưu **cache giữa các lần build trên một builder**, không phải khuyến nghị bỏ qua kiểm tra cập nhật bảo mật. Build cần chính sách cập nhật base image, package repository và dependency; dùng dữ liệu cache cũ không được phép thay thế việc xác minh package hợp lệ.

Nếu mục tiêu đơn giản chỉ là **image nhỏ** và builder không giữ cache, giải pháp dọn APT index trong cùng `RUN` có thể đủ. Khi chủ đích dùng cache mount, không thể đồng thời xóa toàn bộ nội dung tại đường dẫn cache rồi kỳ vọng lần sau tái sử dụng được.

## 7. Cache mount cho các hệ sinh thái khác

Nguyên lý áp dụng được với những công cụ có thư mục cache rõ ràng:

| Hệ sinh thái | Cache thường gặp | Đầu ra runtime cần phân biệt |
| --- | --- | --- |
| Go modules | `/go/pkg/mod`, cache build dưới `GOCACHE` | Binary biên dịch hoặc source/runtime artifact |
| Rust/Cargo | `/usr/local/cargo/registry`, `/usr/local/cargo/git` | Binary trong `target` hoặc bản copy sang runtime stage |
| Maven | `/root/.m2/repository` | JAR/WAR artifact của ứng dụng |
| Gradle | `/root/.gradle/caches` | JAR/distribution được build |
| pip | `/root/.cache/pip` khi dùng root và cấu hình mặc định | Package đã cài trong environment |
| npm | `/root/.npm` khi dùng root và cấu hình mặc định | `node_modules` hoặc output bundler |

Ví dụ Maven với project đã có `pom.xml`:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM maven:3.9-eclipse-temurin-21 AS build
WORKDIR /src
COPY pom.xml ./
RUN --mount=type=cache,target=/root/.m2/repository \
    mvn -B dependency:go-offline
COPY src/ ./src/
RUN --mount=type=cache,target=/root/.m2/repository \
    mvn -B package
~~~

Hai bước `RUN` cùng `target` có thể dùng chung cache Maven trong builder. **Lưu ý:** đây chỉ là **stage build** minh họa cho dự án Maven thực tế; một Dockerfile đầy đủ còn cần stage runtime, artifact cần copy, lệnh chạy và kiểm thử.

Không nên áp dụng máy móc cùng cache ID cho nhiều phiên bản toolchain hoặc nền tảng có thể sinh nội dung không tương thích. Nếu dự án phải build Linux/amd64 và Linux/arm64, hãy xác định cache nào là artifact phụ thuộc kiến trúc, cách tách ID/builder hoặc cơ chế cache theo platform để tránh tái sử dụng nhầm dữ liệu.

## 8. Builder, Buildx và giới hạn phạm vi cache

`docker buildx` có thể làm việc với nhiều builder, ví dụ driver `docker`, `docker-container` hoặc builder từ xa. Cache mount do **builder đang thực thi build** quản lý, không tự trở thành một “volume toàn cục” chia sẻ cho mọi máy và runner.

Kiểm tra:

~~~bash
docker buildx version
docker buildx ls
docker buildx inspect --bootstrap
~~~

Các lệnh này cho biết bản Buildx, danh sách builder và trạng thái builder đang chọn. Nếu bạn chuyển sang một builder mới hoặc một CI runner hoàn toàn khác, có thể cache mount trống dù tag image và Dockerfile giống nhau.

### 8.1. Cache mount khác external cache export/import

Buildx hỗ trợ xuất/nhập **build cache** qua các backend như registry hoặc local, khi môi trường và driver hỗ trợ. Ví dụ ý tưởng cho CI với registry đáng tin cậy:

~~~bash
docker buildx build --cache-from type=registry,ref=registry.example.com/team/app:buildcache --cache-to type=registry,ref=registry.example.com/team/app:buildcache,mode=max --tag registry.example.com/team/app:1 --push .
~~~

Đây là **cú pháp minh họa**, không chạy được nếu chưa có registry, repository, credentials, builder và quyền push phù hợp. Không dùng cache ref không kiểm soát trong pipeline thật.

Điểm dễ nhầm: external cache `--cache-to/--cache-from` chủ yếu dùng để tái sử dụng **kết quả build/layer cache**. **Không mặc định giả định nội dung bên trong `RUN --mount=type=cache` được đóng gói và khôi phục đầy đủ qua external layer cache** trên mọi driver, backend hay phiên bản BuildKit. Nếu pipeline cần phục hồi cache của package manager trên runner mới, phải thiết kế và thử nghiệm chiến lược cache đó riêng, đồng thời kiểm soát quyền truy cập và tránh lưu dữ liệu nhạy cảm.

### 8.2. Runner CI tạm thời và cache “nguội”

Một tình huống thường gặp:

~~~text
Developer laptop:
  build #1 -> tải dependency, cache mount có dữ liệu
  build #2 -> khi RUN chạy lại, tận dụng cache mount

CI runner dùng một lần:
  job #1 -> builder mới, cache mount có thể trống
  job #2 -> builder khác, cache mount có thể lại trống
~~~

Điều này không chứng minh Dockerfile cache mount sai. Nó cho thấy phạm vi tồn tại của builder và chiến lược lưu cache chưa đáp ứng mong muốn. Đo cache hit, thời gian tải package, chi phí lưu trữ và rủi ro chia sẻ trước khi thêm cơ chế lưu cache phức tạp vào CI.

## 9. Tính đúng đắn, bảo mật và tính tái lập

Cache mount chỉ nên là **nguồn tăng tốc có thể mất bất cứ lúc nào**. Một build đúng không được phụ thuộc vào file cache do một lần build trước tự tạo mà không có nguồn thay thế.

### 9.1. Không dùng cache thay lockfile và kiểm tra tính toàn vẹn

Ví dụ `npm ci` dựa vào `package-lock.json`; pip/Poetry có thể dùng các cơ chế pin version và hash; Maven/Gradle có cơ chế kiểm soát artifact và checksum tùy thiết lập. Cache chứa bản đã tải, **không tự chứng minh artifact đó đáng tin cậy**.

Rủi ro phổ biến:

- Dependency không được pin, lần build khác tải phiên bản mới dù có cache.
- Dùng chung cache giữa các project không cùng mức tin cậy, dẫn tới nguy cơ cache poisoning hoặc dùng nhầm artifact.
- Cache từ platform/toolchain khác được áp dụng không thích hợp.
- Package repository đổi dữ liệu, hết hạn token hoặc không sẵn sàng trong khi cache đang rỗng.
- Bước build vô tình lấy kết quả trước đó từ cache như một **nguồn sự thật**, khiến build sạch không tái lập được.

Khi cần tính tái lập cao, ưu tiên khóa version/digest, kiểm tra tính toàn vẹn, dùng package repository tin cậy và chạy thử **cold build** định kỳ.

### 9.2. Cache mount không dành để chứa secret

Không đặt token, private key, mật khẩu hay file xác thực bền vững vào cache mount với kỳ vọng rằng “nó không vào image nên chắc chắn an toàn”. Cache mount có thể tồn tại giữa nhiều lần build, được dùng chung trong builder và khó quản lý vòng đời như kho bí mật.

Để cung cấp secret tại thời điểm build, dùng **BuildKit secret mount** hoặc SSH mount phù hợp:

~~~dockerfile
# syntax=docker/dockerfile:1
RUN --mount=type=secret,id=registry_token,required=true \
    sh -c 'test -r /run/secrets/registry_token'
~~~

Đây là ví dụ cú pháp; bước trên cần được cấp secret khi build và không nên chạy nếu không có secret của môi trường thực hành. `type=secret` khác `type=cache`: secret được cung cấp cho một bước theo cơ chế chuyên dụng, không dùng khu vực cache lưu dài hạn. Ứng dụng vẫn phải tránh ghi lại giá trị secret ra layer, cache, log hoặc artifact.

**Bảo vệ builder:** người có quyền quản trị builder/daemon có thể tiếp cận nhiều dữ liệu build. Không coi `sharing=private` hoặc `uid/gid` là lớp cách ly bảo mật đầy đủ giữa những tenant không tin cậy; cần phân chia builder, quyền truy cập và cache theo chính sách tổ chức.

### 9.3. Cache không phải file hệ thống cần copy vào image

Một lỗi thiết kế là mount cache ở chính đường dẫn chứa **đầu ra bắt buộc** của ứng dụng, rồi quên sao chép artifact ra bên ngoài mount. Ví dụ dùng cache mount cho toàn bộ `/app/dist` và kỳ vọng `dist` sẽ xuất hiện trong final image. Vì nội dung mount không tự commit vào image layer, artifact có thể mất khi bước build kết thúc.

Quy tắc thiết kế:

- Cache mount cho **file có thể tái tạo** và chỉ giúp tăng tốc: download cache, module cache, index, compiler cache.
- Đầu ra cần dùng ở runtime phải được tạo/lưu trong filesystem không bị cache mount che, rồi copy sang stage runtime nếu dùng multi-stage.
- Với công cụ có cache và output cùng một thư mục, phải hiểu cấu hình của công cụ hoặc tách đường dẫn trước khi mount.

## 10. Đo lường và chẩn đoán cache mount

**Không thể kết luận cache mount hiệu quả chỉ vì build thứ hai nhanh.** Build thứ hai có thể hoàn toàn sử dụng layer cache. Hãy phân biệt kết quả.

| Quan sát | Giải thích có khả năng | Cách kiểm tra |
| --- | --- | --- |
| Bước `RUN` hiển thị `CACHED` | BuildKit dùng layer cache, không chạy package manager | Dùng `--progress=plain`, tạo thay đổi khiến bước phải chạy |
| Bước `RUN` chạy nhưng tải ít hơn | Cache mount có thể chứa artifact phù hợp | Xem log package manager, mạng, lượng dữ liệu tải |
| Mỗi lần CI đều tải toàn bộ | Builder mới/cache không được duy trì | Kiểm tra runner và `docker buildx ls` |
| Báo `permission denied` khi ghi cache | UID/GID/mode không phù hợp; cache cũ thuộc user khác | Xem `USER` của bước RUN, `target` và các tùy chọn owner |
| APT báo lock đang được giữ | Build khác cùng ghi dữ liệu APT | Dùng `sharing=locked` cho các cache APT liên quan |
| Dùng cache nhưng image vẫn lớn | Artifact/package cài vào filesystem layer vẫn lớn hoặc cache viết sai target | Phân tích `docker history`, image size, vị trí tool thực sự ghi |
| Không có thay đổi thời gian build | Mạng/local repository nhanh, cache ít hit hoặc không đúng đường dẫn | Quan sát log và đo riêng bước cần tối ưu |
| Dọn builder xong cache biến mất | GC/prune đã loại bỏ dữ liệu cache | Đây là tình huống hợp lệ; build phải tái tạo được |
| Cache dùng nhiều ổ đĩa | Builder lưu nhiều thế hệ dependency/artifact | Kiểm tra disk usage và chính sách GC theo quyền |
| Build nhiều architecture cho kết quả lạ | Cache chứa artifact phụ thuộc platform/toolchain | Xem ID, toolchain, builder và cách chia sẻ theo platform |

### 10.1. Các lệnh quan sát

~~~bash
docker buildx ls
docker buildx inspect --bootstrap
docker buildx du
docker system df
docker system df -v
~~~

`docker buildx du` cho biết mức dùng đĩa của cache builder đang xét khi phiên bản/driver hỗ trợ, còn `docker system df` mô tả dữ liệu Docker local như image, container, volume và build cache theo khả năng Engine. Không cộng máy móc những con số này thành “dung lượng image push lên registry”: cache builder và image artifact có vòng đời khác nhau.

### 10.2. Dọn cache có kiểm soát

~~~bash
docker buildx prune
~~~

Lệnh trên **có thể xóa cache builder** (tùy vào các tùy chọn và bước xác nhận), khiến những bản build tiếp theo phải tính toán/tải lại. Chỉ dùng trên builder bạn quản lý và hiểu tác động tới các pipeline khác. Không dùng `docker system prune -a --volumes` để “reset cache mount” trên môi trường dùng chung: lệnh dọn diện rộng có thể ảnh hưởng image, container và volume chứa dữ liệu quan trọng.

Với sự cố dữ liệu package nghi bị nhiễm độc, không chỉ dựa vào prune: cần xác minh dependency nguồn, checksum, quyền truy cập repository, lockfile và build artifact.

## 11. Những hiểu lầm cần tránh

**“Cache mount biến dữ liệu cache thành layer image.”** Không. Nội dung viết *vào cache mount* không tự commit vào filesystem diff. Package đã cài ngoài mount vẫn có thể nằm trong image và làm image lớn.

**“Build thứ hai nhanh chứng minh mount được sử dụng lại.”** Không hẳn. Nếu `RUN` không chạy, đó là layer cache. Cần buộc bước chạy lại mà vẫn giữ builder/cache mount để kiểm tra khả năng tái sử dụng tải package.

**“--no-cache xóa mọi cache.”** Không. Tùy chọn này chủ yếu ngăn tái sử dụng layer cache cho build đang chạy; không phải lệnh bảo đảm xóa toàn bộ cache mounts của builder, log, registry artifacts hoặc secret.

**“Dùng cùng id thì các runner CI chia sẻ dữ liệu.”** Không tự động. `id` giúp chọn khu vực cache trong phạm vi builder; các builder độc lập thường không có cùng trạng thái cache mount.

**“sharing=shared luôn nhanh và tốt nhất.”** Không. Một số công cụ như APT cần khóa và nên dùng `sharing=locked`. Chạy song song có thể cần đánh đổi giữa tốc độ và tính toàn vẹn dữ liệu.

**“Cache mount tạo build reproducible.”** Không. Tính tái lập phụ thuộc lockfile, nguồn dependency, toolchain, platform, checksum, môi trường và chính sách build. Cache chỉ hỗ trợ hiệu năng.

**“Không đưa cache vào image thì lưu secret trong đó cũng an toàn.”** Không. Cache có vòng đời và phạm vi chia sẻ riêng, không được thiết kế là kho bí mật. Dùng secret/SSH mount chuyên dụng.

## 12. Bài thực hành tổng hợp

### Bài A: Nhận diện layer cache và cache mount

1. Tạo `pip-cache-lab` với ba file ở phần 4 rồi build lần đầu bằng `docker buildx build --progress=plain --load`.
2. Chạy lại build **không đổi input**, ghi nhận bước nào được báo `CACHED`.
3. Build với `--no-cache` trên cùng builder, quan sát bước pip phải chạy lại và có thể tận dụng các file trong cache mount.
4. Giải thích tại sao hai loại cache có thể cải thiện hai giai đoạn khác nhau và vì sao không thể kết luận chỉ từ thời gian tổng.

### Bài B: Sửa Dockerfile dùng npm cache sai cách

Xét đoạn Dockerfile:

~~~dockerfile
FROM node:24-alpine
WORKDIR /app
COPY . .
RUN npm ci --omit=dev
RUN rm -rf /root/.npm
CMD ["node", "src/server.js"]
~~~

Hãy đề xuất thay đổi:

- Thêm `.dockerignore` để chặn `node_modules`, secret, file cache không cần thiết.
- Copy `package.json` và `package-lock.json` trước khi cài dependency.
- Dùng `RUN --mount=type=cache,target=/root/.npm npm ci --omit=dev`.
- Copy mã nguồn sau bước cài dependency; chỉ giữ artifact runtime cần thiết.
- Không cần `RUN rm -rf /root/.npm` ở layer sau nếu cache tải package đã được đặt trên BuildKit cache mount.

### Bài C: Chọn sharing và ownership

1. Giải thích vì sao mẫu APT nên sử dụng `sharing=locked` thay vì cho phép mọi writer dùng chung mà không có khóa.
2. Với một `RUN` chạy bằng `USER 10001:10001`, hãy thêm `uid=10001,gid=10001` vào cache mount.
3. Nêu điều xảy ra nếu cache cũ chứa file thuộc UID khác; giải thích vì sao chỉ đổi `uid` trên cấu hình mount không chắc sửa được tất cả.
4. So sánh ba chế độ `shared`, `locked` và `private` theo đồng thời, dung lượng và khả năng tái sử dụng.

### Bài D: Thiết kế cache cho CI và bảo mật

Giả sử laptop build nhanh nhưng CI runner dùng một lần vẫn tải dependency ở mỗi job. Hãy:

1. Kiểm tra builder nào thực thi build bằng `docker buildx ls`.
2. Phân biệt external layer cache `--cache-to/--cache-from` và dữ liệu bên trong `RUN --mount=type=cache`.
3. Đề xuất cách đo trước/sau, giới hạn chi phí lưu cache, xác minh builder/driver và tránh giả định cache mount được export tự động.
4. Giải thích tại sao private registry token phải cấp qua secret mount, không ghi trong cache download chia sẻ.
5. Nêu cách xử lý khi cache bị xóa: build vẫn phải tải lại artifact và hoàn thành đúng từ những nguồn được phép.

### Tiêu chí hoàn thành

Bài thực hành đạt khi bạn giải thích được **layer cache giúp bỏ qua bước**, còn **cache mount giúp bước chạy lại tái sử dụng dữ liệu**; viết được Dockerfile có cache mount đúng đường dẫn và quyền, chọn chế độ chia sẻ phù hợp, xác minh được qua Buildx và không phụ thuộc vào cache cho tính đúng đắn hay lưu secret. Đây là nền tảng để tối ưu Dockerfile/BuildKit trong phát triển và CI/CD mà vẫn bảo đảm tính bảo trì, tái lập và an toàn của image phát hành.

### Tài liệu tham khảo

- [Dockerfile reference: RUN --mount=type=cache](https://docs.docker.com/reference/dockerfile/#run---mounttypecache)
- [Docker: Optimize build cache](https://docs.docker.com/build/cache/optimize/)
- [Docker: Cache mounts](https://docs.docker.com/build/cache/optimize/#use-cache-mounts)
- [Docker: Build cache backends](https://docs.docker.com/build/cache/backends/)
- [Docker: Cache invalidation](https://docs.docker.com/build/cache/invalidation/)
- [Docker: BuildKit overview](https://docs.docker.com/build/buildkit/)
- [Docker: Buildx CLI reference](https://docs.docker.com/reference/cli/docker/buildx/)
- [Docker: Build secrets](https://docs.docker.com/build/building/secrets/)
- [Docker: Multi-stage builds](https://docs.docker.com/build/building/multi-stage/)
