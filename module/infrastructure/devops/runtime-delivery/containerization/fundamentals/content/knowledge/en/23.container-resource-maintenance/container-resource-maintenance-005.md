# Dọn cache build và cân nhắc chi phí build lại

## Bối cảnh và mục tiêu

Build image container thường lặp lại nhiều lần trong quá trình phát triển, kiểm thử và phát hành. Mỗi lần build có thể tải base image, cài package, biên dịch source, tạo layer và lưu kết quả trung gian. Build cache giúp tái sử dụng những bước có input chưa thay đổi để giảm thời gian, băng thông và tài nguyên CPU.

Theo thời gian, cache có thể tăng dung lượng đáng kể. Nhiều branch, tag, builder, CI job và kiến trúc khác nhau tạo ra các cache record riêng. Cache cũ có thể không còn được dùng nhưng vẫn chiếm disk trên máy developer, Docker Desktop VM, CI runner hoặc builder dùng chung.

Dọn cache giúp thu hồi dung lượng, nhưng xóa cache quá thường xuyên khiến các lần build sau phải tải dependency và chạy lại những bước tốn kém. Trong môi trường CI, điều đó có thể làm tăng thời gian pipeline, số phút runner, chi phí registry/network và thời gian chờ của nhóm phát triển. Trong môi trường có builder dùng chung, dọn nhầm cache còn ảnh hưởng build của nhiều dự án.

Vì vậy, cần cân bằng ba mục tiêu:

- **Ổn định dung lượng:** giữ cache trong ngân sách và tránh làm đầy filesystem.
- **Hiệu quả build:** giữ lại cache còn giá trị để tái sử dụng.
- **Tính đúng đắn và bảo mật:** không phụ thuộc cache không đáng tin, không để dữ liệu nhạy cảm tồn tại ngoài thời hạn cần thiết.

Bài học thuộc chương **Bảo trì tài nguyên và giữ môi trường thực hành ổn định** của module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**. Module giúp người học hiểu cách container đóng gói và cô lập ứng dụng thông qua image, layers, runtime, namespaces và cgroups, đồng thời phân biệt container với máy ảo. Người học thực hành xây dựng, phân phối và chạy image, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai.

Sau bài học, người học có thể:

- Phân biệt image layer, build cache record, cache mount và image runtime.
- Hiểu vì sao cache tăng dung lượng và vì sao một số cache vẫn được giữ lại.
- Đo dung lượng cache theo builder và trên Docker host.
- Dùng docker builder prune hoặc docker buildx prune đúng phạm vi.
- Phân biệt dọn build cache với dọn image, container, volume và registry artifact.
- Chọn filter, keep-storage và lịch dọn phù hợp với workload.
- Thiết kế Dockerfile để tận dụng cache có hiệu quả.
- Dùng cache mount cho package manager và compiler.
- Chia sẻ cache giữa CI jobs bằng cache import/export.
- Đánh giá chi phí cold build so với chi phí giữ cache.
- Xây dựng chính sách retention, cleanup và kiểm chứng sau dọn dẹp.

## Build cache là gì?

### Layer cache và cache record

Khi BuildKit xử lý Dockerfile, mỗi instruction và các input liên quan có thể tạo ra kết quả có thể tái sử dụng. Nếu input của một bước không thay đổi và cache record còn tồn tại, BuildKit có thể dùng lại kết quả thay vì thực thi bước đó lần nữa.

Ví dụ:

    FROM node:22
    WORKDIR /app
    COPY package.json package-lock.json ./
    RUN npm ci
    COPY . .
    RUN npm run build

Nếu chỉ source code thay đổi, các bước trước COPY . . có thể tiếp tục dùng cache. Bước copy source và các bước sau đó cần thực thi lại.

Cache record không nhất thiết là một image hoàn chỉnh có thể chạy. Nó là dữ liệu build trung gian mà BuildKit dùng để tái sử dụng kết quả của một bước. Một số cache record tham chiếu layer snapshot; một số khác giữ metadata hoặc dữ liệu trung gian.

### Cache key và invalidation

BuildKit quyết định có thể tái sử dụng cache hay không dựa trên nội dung instruction, build context, mount, build arguments và các input liên quan.

Các thay đổi thường làm cache bị invalidated:

- Nội dung file được COPY hoặc ADD thay đổi.
- Một instruction RUN thay đổi.
- Build argument ảnh hưởng đến bước build thay đổi.
- Base image hoặc stage dependency thay đổi.
- File được dùng làm input cho một stage thay đổi.
- Một stage trước đó không còn cache phù hợp.

Khi một bước bị invalidated, những bước phụ thuộc phía sau thường phải chạy lại. Vì vậy, thứ tự instruction trong Dockerfile ảnh hưởng đáng kể đến tỷ lệ cache hit.

Không phải mọi thứ xuất hiện trong lệnh RUN đều tự động được theo dõi như input. Ví dụ, package repository ở bên ngoài có thể thay đổi theo thời gian dù Dockerfile không đổi. Nếu cần cập nhật package, cần có quy trình refresh có chủ đích thay vì giả định cache tự phát hiện mọi thay đổi từ internet.

### Cache không phải dữ liệu runtime

Cần phân biệt các loại dữ liệu:

| Thành phần | Mục đích | Có nên dọn bằng build cache prune? |
|---|---|---|
| Build cache record/layer | Tái sử dụng kết quả các bước build | Có |
| Cache mount | Giữ dữ liệu tạm cho package manager/compiler | Có thể được quản lý cùng cache builder; kiểm tra hành vi và scope |
| Image runtime | Chạy container hoặc làm artifact phát hành | Không, trừ khi chủ động dọn image riêng |
| Container | Instance đang chạy hoặc đã dừng | Không |
| Volume | Dữ liệu ứng dụng cần giữ | Không |
| Registry image/cache artifact | Phân phối image hoặc cache giữa builder | Không bị xóa chỉ bởi prune local builder |
| CI cache backend | Chia sẻ cache giữa job | Có chính sách và lệnh riêng của backend |

Dọn build cache không đồng nghĩa xóa image đang chạy. Ngược lại, xóa image không nhất thiết xóa hết cache build. Cần xác định đúng loại dữ liệu trước khi chạy lệnh cleanup.

## Vì sao cache tăng dung lượng?

### Nhiều thay đổi tạo nhiều cache record

Một repository có nhiều branch và dependency khác nhau có thể tạo ra nhiều trạng thái build. Mỗi lần thay đổi base image, package lockfile, build argument hoặc source có thể tạo cache mới.

Cache cũ vẫn có thể được giữ lại vì BuildKit chưa cần giải phóng ngay hoặc record còn được xem là hữu ích. Cache không tự biến mất ngay sau khi branch bị xóa.

### Nhiều platform và builder

Build multi-platform có thể tạo cache riêng cho các stage và platform khác nhau. Builder docker-container, Kubernetes hoặc remote có cache storage riêng. Chuyển builder không nhất thiết dùng lại cache của builder trước đó.

Một máy có nhiều Docker context hoặc nhiều builder có thể có nhiều vùng cache độc lập. Dọn cache của builder đang chọn không tự động dọn cache trên mọi endpoint khác.

### Cache mount chứa dữ liệu lớn

Ví dụ:

    RUN --mount=type=cache,target=/root/.cache/go-build \
        go build ./...

Cache mount có thể giữ dữ liệu compiler hoặc package manager giữa các lần build. Với npm, pip, apt, cargo hoặc Go, thư mục cache có thể tăng theo số dependency và version đã tải.

Cache mount không được đưa vào filesystem cuối của image theo cách thông thường, nhưng vẫn tiêu thụ storage của builder. Nếu cache mount tích lũy dữ liệu không còn cần thiết, cần có chính sách cleanup phù hợp.

### Build cache ở CI và registry

CI runner có thể export cache sang registry hoặc backend cache của CI. Dù local runner đã bị hủy, cache remote vẫn tồn tại và có thể chiếm quota hoặc dung lượng registry.

Cần theo dõi riêng:

- Local builder cache.
- Registry cache reference.
- CI cache key và retention.
- Artifact image đã phát hành.
- Cache trên builder dùng chung.

Lệnh docker buildx prune chỉ xử lý cache của builder được chọn; nó không tự xóa cache artifact trong registry hoặc backend CI.

## Đo dung lượng trước khi dọn

### Xem dung lượng Docker tổng thể

Chạy:

    docker system df
    docker system df -v

Kết quả cho biết dung lượng image, container, volume và build cache. Dạng verbose cung cấp thêm thông tin theo resource.

Đây là điểm bắt đầu để xác định build cache có phải nguồn chiếm disk lớn hay không. Nếu image hoặc volume chiếm phần lớn dung lượng, dọn build cache sẽ không giải quyết được vấn đề chính.

### Xem dung lượng build cache của Buildx

Có thể dùng:

    docker buildx du
    docker buildx du --verbose

Lệnh hiển thị mức sử dụng cache của builder hiện tại hoặc builder được chỉ định theo khả năng phiên bản Buildx. Xem các record, dung lượng và trạng thái sử dụng để xác định cache nào chiếm nhiều.

Trước khi dọn builder cụ thể:

    docker buildx ls
    docker buildx inspect --bootstrap

Ghi lại tên builder, driver, endpoint và node. Nếu builder dùng remote hoặc Kubernetes driver, dữ liệu cache có thể nằm trên hạ tầng khác máy local.

### Xem cache theo builder

Có thể chọn builder khi kiểm tra hoặc dọn cache bằng option builder tương ứng nếu phiên bản lệnh hỗ trợ. Tránh giả định cache của builder default là toàn bộ cache trong môi trường.

Ví dụ:

    docker buildx du --builder dev-builder

Nếu lệnh không hỗ trợ option trong phiên bản đang cài, chọn builder bằng docker buildx use rồi kiểm tra lại. Trong CI, ghi rõ builder trong job để tránh thao tác nhầm scope.

### Kiểm tra filesystem host

Trên Linux:

    df -h
    df -i
    docker info --format '{{.DockerRootDir}}'

Nếu cần xác định thư mục nào chiếm dung lượng, dùng công cụ host phù hợp:

    sudo du -xhd1 /var/lib/docker

Đường dẫn DockerRootDir có thể khác mặc định. Không giả định Docker data luôn nằm ở /var/lib/docker; rootless Docker, Docker Desktop và cấu hình custom có layout riêng.

Trên Docker Desktop, Docker data thường nằm trong virtual disk của môi trường Linux. Dọn cache có thể giải phóng dung lượng bên trong filesystem đó nhưng file virtual disk trên host không nhất thiết thu nhỏ ngay lập tức. Cách reclaim/compact phụ thuộc phiên bản Docker Desktop và nền tảng; hãy kiểm tra hướng dẫn của môi trường trước khi thao tác disk image.

## Chọn lệnh dọn cache đúng phạm vi

### docker builder prune

Lệnh:

    docker builder prune

xóa build cache không còn được giữ theo chính sách builder hiện tại. Lệnh thường hỏi xác nhận trước khi thực hiện.

Có thể buộc thực hiện không hỏi:

    docker builder prune --force

Chỉ dùng --force trong script hoặc quy trình đã có scope rõ ràng. Không nên đưa prune rộng vào lịch chạy tự động nếu chưa đo tác động đến build tiếp theo.

### Dọn cache không còn được tham chiếu

Có thể yêu cầu xóa toàn bộ cache không được sử dụng:

    docker builder prune --all

Tùy phiên bản, --all mở rộng phạm vi cache được phép xóa, bao gồm cache không còn được tham chiếu bởi build hiện tại. Kiểm tra help của phiên bản đang dùng trước khi dựa vào chi tiết hành vi.

Lệnh này không phải thao tác xóa container, volume hoặc image runtime. Tuy nhiên, lần build sau có thể phải chạy lại nhiều bước hơn.

### docker buildx prune

Buildx có lệnh riêng để dọn cache của builder:

    docker buildx prune

Xem help:

    docker buildx prune --help

Một số option thường gặp tùy phiên bản:

- --all: mở rộng tập cache được phép xóa.
- --filter: giới hạn cache record theo điều kiện.
- --keep-storage: đặt mục tiêu dung lượng cache cần giữ.
- --force: không hỏi xác nhận.

Ví dụ chỉ xóa cache cũ hơn một khoảng thời gian:

    docker buildx prune --filter "until=168h"

Ví dụ đặt mục tiêu giữ lại khoảng 10 GB cache:

    docker buildx prune --keep-storage 10GB

Các filter và cách diễn giải keep-storage phụ thuộc phiên bản Buildx/BuildKit. Đọc docker buildx prune --help và xác nhận output dự kiến trước khi đưa vào automation.

Có thể chỉ định builder:

    docker buildx prune --builder dev-builder

Nếu đang dùng builder remote hoặc builder dùng chung, xác minh endpoint và quyền trước khi dọn.

### Dọn cache của builder cụ thể

Một workflow có thể:
1. Liệt kê builder bằng docker buildx ls.
2. Inspect builder cần dọn.
3. Xem dung lượng bằng docker buildx du.
4. Chọn filter hoặc keep-storage.
5. Chạy prune trên đúng builder.
6. Đo lại dung lượng và chạy build thử.

Không dọn cache của builder dùng chung khi chưa thống nhất retention với nhóm sở hữu. Một job cleanup có thể làm mất cache nóng của nhiều dự án.

## Phân biệt build cache prune và system prune

### docker system prune có phạm vi rộng hơn

Lệnh:

    docker system prune

có thể xóa:
- Container đã dừng.
- Network không được container nào sử dụng.
- Image dangling.
- Build cache không còn được sử dụng theo phạm vi mặc định.

Tùy chọn -a mở rộng việc xóa image không được container tham chiếu:

    docker system prune -a

Tùy chọn --volumes có thể xóa volume không được container sử dụng:

    docker system prune -a --volumes

Đây là lệnh cleanup hệ thống Docker, không phải lệnh chỉ dọn build cache. Volume có thể chứa dữ liệu quan trọng dù hiện tại không có container gắn vào. Không dùng --volumes nếu chưa xác định volume nào có thể xóa.

### Chọn lệnh theo mục tiêu

| Mục tiêu | Lệnh phù hợp |
|---|---|
| Dọn build cache của builder hiện tại | docker builder prune |
| Dọn cache theo builder Buildx cụ thể | docker buildx prune --builder ... |
| Xem cache trước khi dọn | docker buildx du |
| Xem dung lượng Docker theo loại resource | docker system df -v |
| Dọn container đã dừng, network không dùng, image dangling và cache theo phạm vi system prune | docker system prune |
| Dọn image không được container tham chiếu | Xem xét docker image prune -a hoặc system prune -a |
| Dọn volume không còn được container sử dụng | Chỉ dùng volume prune/system prune --volumes sau khi kiểm kê và xác nhận |

Không chọn system prune chỉ vì build cache tăng. Chọn lệnh hẹp nhất giải quyết đúng vấn đề.

## Cache mount và layer cache

### Layer cache

Layer cache lưu kết quả của các bước build. Khi input của bước không đổi, BuildKit có thể dùng lại kết quả.

Ví dụ Dockerfile có thể sắp xếp dependency trước source:

    COPY package.json package-lock.json ./
    RUN npm ci
    COPY . .
    RUN npm run build

Nếu source thay đổi nhưng lockfile không đổi, bước npm ci có thể được cache. Nếu COPY . . được đặt trước npm ci, thay đổi source có thể làm invalidated bước cài dependency không cần thiết.

### Cache mount

Cache mount giữ dữ liệu mà một lệnh build có thể tái sử dụng giữa các lần chạy, ví dụ package download hoặc compiler cache:

    RUN --mount=type=cache,target=/root/.npm \
        npm ci

Hoặc Go:

    RUN --mount=type=cache,target=/root/.cache/go-build \
        go build ./...

Cache mount không được commit vào image layer theo cách thông thường. Nó tồn tại trong storage của builder và có thể được chia sẻ giữa các lần build theo cache ID và scope.

Cache mount có thể bị xóa khi builder prune hoặc khi storage được quản lý lại. Build phải hoạt động đúng ngay cả khi cache mount trống; cache chỉ là tối ưu hiệu năng, không được là dependency bắt buộc để tạo artifact đúng.

### Cache ID và scope

Có thể đặt id riêng:

    RUN --mount=type=cache,id=go-build,target=/root/.cache/go-build \
        go build ./...

ID giúp phân tách cache giữa dự án hoặc loại build. Với package manager, có thể dùng sharing mode phù hợp nếu nhiều build cùng truy cập cache. Việc chia sẻ cần xét khả năng ghi đồng thời và tính nhất quán của công cụ.

Không dùng chung cache mount giữa những môi trường không tin cậy nếu dữ liệu cache có thể bị sửa để ảnh hưởng build khác.

### Cache mount không phải bí mật

Không lưu credential lâu dài trong cache mount. Cache có thể tồn tại lâu hơn một build và được tái sử dụng bởi build khác. Dùng BuildKit secret mount để cấp secret trong thời gian cần thiết:

    RUN --mount=type=secret,id=npmrc,target=/root/.npmrc \
        npm ci

Secret mount không được đưa vào image layer theo cách thông thường, nhưng lệnh build vẫn có thể vô tình in hoặc copy secret ra output. Không ghi secret vào cache, log hoặc artifact.

## Thiết kế Dockerfile để giảm chi phí build

### Đặt input ít thay đổi trước

Một Dockerfile hiệu quả thường:
1. Chọn base image.
2. Copy manifest dependency.
3. Cài dependency.
4. Copy source.
5. Build artifact.
6. Copy artifact sang runtime stage tối giản.

Ví dụ:

    FROM node:22 AS build
    WORKDIR /app
    COPY package.json package-lock.json ./
    RUN npm ci
    COPY . .
    RUN npm run build

    FROM node:22-slim AS runtime
    WORKDIR /app
    COPY --from=build /app/dist ./dist
    COPY --from=build /app/package.json ./
    CMD ["node", "dist/server.js"]

Khi chỉ source thay đổi, bước cài dependency có thể dùng cache. Khi package lockfile thay đổi, bước npm ci cần chạy lại.

### Dùng .dockerignore

Build context lớn làm tăng thời gian gửi context và có thể làm cache bị invalidated bởi file không liên quan.

Ví dụ:

    .git
    node_modules
    dist
    coverage
    .env
    *.log
    tmp
    .cache

Chỉ loại bỏ file không cần cho build. Nếu Dockerfile cần một file trong danh sách ignore, phải điều chỉnh quy tắc phù hợp. Không đưa secret vào build context nếu không cần.

### Multi-stage build

Multi-stage build giúp tách compiler và công cụ build khỏi runtime image. Nó cũng làm rõ stage nào cần cache:

    FROM golang:1.24 AS build
    WORKDIR /src
    COPY go.mod go.sum ./
    RUN go mod download
    COPY . .
    RUN CGO_ENABLED=0 go build -o /out/api ./cmd/api

    FROM scratch
    COPY --from=build /out/api /api
    ENTRYPOINT ["/api"]

Cache của build stage có thể lớn hơn runtime image rất nhiều. Dọn cache không làm thay đổi image đã push, nhưng build tiếp theo có thể phải tải compiler image và compile lại.

### Không dùng --no-cache như lịch dọn dẹp

Lệnh:

    docker build --no-cache .

hoặc:

    docker buildx build --no-cache .

yêu cầu bỏ qua việc tái sử dụng layer cache cho build đó. Nó không có nghĩa xóa toàn bộ cache storage hiện có. Nếu mục tiêu là thu hồi disk, dùng lệnh prune đúng builder.

Không chạy --no-cache mặc định cho mọi CI build nếu không có lý do. Nó làm mất lợi ích của cache và tăng thời gian/chi phí build.

### Phân biệt --pull và --no-cache

- --pull yêu cầu kiểm tra/pull base image theo tham chiếu đã khai báo.
- --no-cache bỏ qua cache của các bước build.
- Prune xóa cache record theo scope builder.
- Thay digest trong FROM thay đổi input base image đã pin.

Nếu Dockerfile dùng tag có thể di chuyển, --pull có thể nhận base image mới theo tag. Nếu FROM đã pin digest, --pull không tự chuyển sang digest mới. Cập nhật digest vẫn cần thay đổi Dockerfile.

## Cache trong CI và registry

### Vì sao cần cache export/import?

CI runner thường là môi trường tạm thời. Nếu mỗi job dùng một builder sạch, local cache của job trước có thể biến mất. Export cache cho phép job sau nhập cache từ registry hoặc backend được hỗ trợ.

Ví dụ dùng registry cache:

    docker buildx build \
      --cache-from type=registry,ref=registry.example.com/team/api:buildcache \
      --cache-to type=registry,ref=registry.example.com/team/api:buildcache,mode=max \
      --tag registry.example.com/team/api:2.4.0 \
      --push \
      .

ref buildcache là cache artifact, không phải tag image runtime để deploy. Tách tên cache và image release để tránh nhầm lẫn.

### Cache mode

Với registry cache, mode=min thường xuất cache phù hợp cho kết quả build cuối; mode=max có thể lưu thêm cache của các stage trung gian để tăng khả năng tái sử dụng trong multi-stage build. Cache nhiều hơn có thể tăng dung lượng registry và chi phí lưu trữ.

Chọn mode dựa trên:
- Thời gian build cold/warm.
- Số stage và khả năng dùng lại stage.
- Dung lượng cache export.
- Số pipeline cùng dùng cache.
- Retention của registry.
- Thời gian và chi phí tải cache.

### Cache backend khác

BuildKit có thể hỗ trợ nhiều cache backend tùy phiên bản và môi trường, chẳng hạn local directory, registry hoặc cache service của CI. Cú pháp và tính năng phụ thuộc Buildx/BuildKit và nền tảng CI.

Trước khi dùng backend, kiểm tra:
- Runner có quyền đọc/ghi cache.
- Cache key không xung đột giữa project hoặc trust boundary.
- Backend có quota và retention rõ ràng.
- Cache có thể bị invalidated hoặc thay thế.
- Pipeline vẫn build được khi cache không tồn tại.

### Cache và ranh giới tin cậy

Cache có thể chứa intermediate output, package đã tải hoặc artifact build. Chỉ chia sẻ cache giữa pipeline có nguồn code và quyền tin cậy phù hợp.

Không cho pull request từ fork không tin cậy ghi đè cache mà pipeline phát hành production sẽ nhập lại. Phân quyền cache read/write, tách namespace/ref theo project và branch, và không lưu secret trong cache.

## Cân nhắc chi phí giữ cache và build lại

### Chi phí giữ cache

Cache tiêu thụ:
- Disk trên workstation hoặc builder.
- Storage của registry/CI cache backend.
- Chi phí replication và backup.
- Thời gian quản trị retention.
- Rủi ro lưu intermediate artifact lâu hơn cần thiết.

Cache quá lớn có thể gây disk pressure, khiến builder không tạo được layer mới hoặc node khác thiếu dung lượng.

### Chi phí build lại

Build cold có thể cần:
- Pull base image và package.
- Tải dependency từ registry/package repository.
- Chạy compiler, bundler, test hoặc code generation.
- Tạo layer và export image.
- Push artifact mới.
- Tiêu thụ CPU, memory, disk và thời gian CI runner.

Build lại nhiều lần có thể tăng thời gian pipeline và chi phí runner. Nếu package repository chậm hoặc giới hạn tốc độ, build cold còn dễ gặp lỗi mạng hơn.

### So sánh theo tổng chi phí

Một cách đơn giản để cân nhắc:

    Tổng chi phí cache =
      chi phí storage + chi phí quản trị + rủi ro lưu trữ

    Tổng chi phí build lại =
      CPU/runner time + network transfer + thời gian chờ
      + chi phí cơ hội do pipeline chậm

Không cần tính thành tiền chính xác cho mọi dự án. Có thể bắt đầu bằng thời gian build, cache size, cache hit rate, runner minutes và tần suất build.

Ví dụ:

| Chỉ số | Có cache | Cold build |
|---|---:|---:|
| Thời gian build | 3 phút | 14 phút |
| Dung lượng cache | 6 GB | 0 GB |
| CI runner time mỗi lần | 3 phút | 14 phút |
| Tần suất build | 40 lần/ngày | 40 lần/ngày |

Trong ví dụ, giữ 6 GB cache có thể tiết kiệm khoảng 440 phút runner mỗi ngày so với cold build. Đây chỉ là phép tính minh họa; số thực tế phụ thuộc cache hit, concurrency và kích thước build.

### Khi nào nên giữ cache lâu hơn?

- Dự án build thường xuyên.
- Compiler hoặc dependency tải về lớn.
- Build multi-stage hoặc multi-platform tốn nhiều thời gian.
- Builder dùng chung cho nhiều job.
- Network đến package repository không ổn định.
- Cache có tỷ lệ hit cao và dung lượng nằm trong ngân sách.

### Khi nào nên dọn cache sớm hơn?

- Builder sắp hết disk.
- Cache thuộc branch hoặc release đã hết vòng đời.
- Cache không còn được dùng hoặc hit rate rất thấp.
- Cache chứa intermediate artifact cần retention ngắn.
- Builder sắp được thay thế hoặc chuyển môi trường.
- Cần giải phóng storage cho workload ưu tiên cao hơn.

Không nên đặt chính sách "xóa cache mỗi đêm" mà không đo build cost. Lịch dọn cần phù hợp với tần suất build và ngân sách storage.

## Xây dựng chính sách cleanup

### Phân loại cache theo giá trị

Có thể phân loại:

| Loại cache | Giá trị tái sử dụng | Chính sách gợi ý |
|---|---|---|
| Cache nóng của main branch | Cao | Giữ trong ngân sách builder |
| Cache của release branch đang hỗ trợ | Cao | Giữ theo thời hạn hỗ trợ |
| Cache của feature branch đã merge | Thấp dần | Có thể expire sau một khoảng thời gian |
| Cache của build thử nghiệm ngắn hạn | Thấp | Retention ngắn |
| Cache multi-platform dùng chung | Có thể cao | Theo dõi theo builder/platform |
| Cache CI remote | Phụ thuộc key và pipeline | Quản lý bằng retention/quota backend |

### Dùng filter thay vì xóa toàn bộ

Ví dụ xóa cache cũ hơn bảy ngày:

    docker buildx prune --filter "until=168h"

Ví dụ dọn cache không còn được sử dụng theo phạm vi rộng hơn:

    docker buildx prune --all

Nếu builder có keep-storage, đặt mục tiêu giữ cache trong ngân sách:

    docker buildx prune --keep-storage 10GB

Cú pháp chính xác và ngữ nghĩa filter cần được xác nhận bằng help của phiên bản đang cài. Chạy lần đầu thủ công và xem output trước khi đưa vào lịch tự động.

### Lịch cleanup có kiểm soát

Một quy trình định kỳ có thể:
1. Đo dung lượng builder.
2. Kiểm tra filesystem còn trống.
3. So sánh cache usage với ngân sách.
4. Xác định builder hoặc node có áp lực.
5. Prune cache cũ hoặc không được sử dụng theo filter.
6. Đo lại dung lượng.
7. Chạy một build đại diện để xác nhận builder vẫn hoạt động.
8. Theo dõi thời gian build sau cleanup.

Nếu builder vẫn còn nhiều dung lượng và cache hit cao, không cần dọn chỉ vì đã đến lịch. Lịch là thời điểm đánh giá; ngưỡng và giá trị cache mới quyết định hành động.

### Ngưỡng dung lượng và headroom

Đặt cảnh báo trước khi filesystem đầy. Ví dụ:
- Cảnh báo khi builder cache vượt ngân sách dự án.
- Cảnh báo khi disk còn trống thấp hơn headroom vận hành.
- Cảnh báo khi cache tăng nhanh hơn baseline.
- Cảnh báo khi build thất bại do no space left on device.
- Theo dõi cache export size và registry quota.

Headroom cần tính cả image layers, container writable layer, log, temporary files và cache mount. Không dùng toàn bộ dung lượng disk làm ngân sách cache.

## Quy trình dọn cache an toàn

### Bước 1: Xác định môi trường và builder

    docker context show
    docker buildx ls
    docker buildx inspect --bootstrap

Xác định Docker context, builder hiện tại, driver, endpoint và node. Nếu dùng remote hoặc Kubernetes driver, xác minh đúng môi trường trước khi dọn.

### Bước 2: Đo dung lượng và loại dữ liệu

    docker system df -v
    docker buildx du --verbose
    df -h

Phân biệt build cache với image, container, volume và registry cache. Nếu disk bị chiếm bởi volume hoặc log, buildx prune không giải quyết nguyên nhân.

### Bước 3: Xác định cache có thể bỏ

Xem record cũ, dung lượng và builder ownership. Hỏi:
- Cache thuộc dự án/branch nào?
- Có pipeline nào đang dùng không?
- Có thể tái tạo với chi phí bao nhiêu?
- Có cache remote để import lại không?
- Có retention hoặc yêu cầu forensic nào không?

Không dọn builder dùng chung nếu chưa xác định owner và ảnh hưởng.

### Bước 4: Chọn scope và filter

Chọn builder cụ thể, filter theo thời gian hoặc keep-storage. Bắt đầu với phạm vi hẹp. Tránh system prune rộng khi mục tiêu chỉ là build cache.

### Bước 5: Thực hiện prune

Ví dụ:

    docker buildx prune \
      --builder dev-builder \
      --filter "until=168h"

Nếu phiên bản không hỗ trợ kết hợp option như ví dụ, đọc help và thực hiện theo cú pháp thực tế. Không dùng --force trong lần đầu nếu chưa xác minh scope.

### Bước 6: Xác minh sau cleanup

    docker buildx du
    docker system df -v
    df -h

Xác nhận dung lượng giảm và filesystem còn headroom. Sau đó chạy một build đại diện, đo thời gian và xem cache hit/miss để đánh giá chi phí thực tế.

### Bước 7: Cập nhật chính sách

Nếu cache bị tăng lại nhanh, xem xét Dockerfile ordering, build context, cache mount, builder concurrency và cache export/import. Cleanup chỉ xử lý dung lượng hiện tại; tối ưu build giúp giảm tốc độ tăng và chi phí lâu dài.

## Bài thực hành: đo và dọn cache Buildx

Mục tiêu là quan sát dung lượng cache, thực hiện prune có giới hạn và so sánh chi phí build trước/sau.

### Bước 1: Xem builder

    docker buildx ls
    docker buildx inspect --bootstrap

Ghi tên builder và driver đang dùng.

### Bước 2: Đo cache và Docker storage

    docker buildx du --verbose
    docker system df -v
    df -h

Ghi cache usage, image size, container/volume usage và dung lượng filesystem còn trống.

### Bước 3: Tạo cache bằng một build lặp lại

Dùng project lab có Dockerfile ổn định:

    docker buildx build \
      --builder default \
      --tag local/cache-lab:1 \
      --load \
      .

Chạy lại cùng lệnh và ghi thời gian. Lần thứ hai thường có cơ hội dùng cache nếu input không đổi và builder còn giữ record.

### Bước 4: Thay đổi một input

Sửa một file source hoặc build input rồi build lại. Quan sát stage nào được cache và stage nào phải chạy lại. Nếu thay đổi lockfile, bước cài dependency có thể bị invalidated; nếu chỉ thay source, dependency layer có thể được dùng lại.

### Bước 5: Dọn cache cũ có giới hạn

Trong môi trường lab, xem help:

    docker buildx prune --help

Sau đó thử filter theo thời gian hoặc keep-storage phù hợp. Không chạy system prune --volumes để làm bài lab này.

### Bước 6: Đo lại và build lại

    docker buildx du --verbose
    docker buildx build \
      --builder default \
      --tag local/cache-lab:1 \
      --load \
      .

Ghi thời gian build sau cleanup và so sánh với lần build có cache. Không kỳ vọng mọi stage đều cold nếu cache mount hoặc cache remote vẫn tồn tại.

### Bước 7: Kết luận

So sánh:
- Dung lượng cache thu hồi.
- Thời gian build trước và sau.
- Lượng dependency phải tải lại.
- Cache hit rate.
- Dung lượng disk còn trống.

Từ kết quả, đề xuất ngân sách cache và retention phù hợp cho dự án.

## Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu chính xác |
|---|---|
| Build cache là image runtime | Cache record là dữ liệu trung gian; image runtime là artifact riêng |
| Dọn build cache xóa container đang chạy | Prune build cache không phải lệnh xóa container |
| docker system prune chỉ dọn cache | Nó có thể xóa container dừng, network không dùng và image dangling |
| --volumes là tùy chọn vô hại | Có thể xóa volume không được container sử dụng nhưng chứa dữ liệu cần giữ |
| --no-cache giải phóng disk | Nó bỏ qua cache cho một lần build, không phải lệnh prune |
| --pull tự cập nhật digest đã pin | Digest vẫn cố định; cần đổi digest để nhận nội dung mới |
| Cache mount được đóng gói vào image | Cache mount là storage builder dùng trong build, không phải layer runtime thông thường |
| Cache luôn phải giữ vô thời hạn | Cache cần ngân sách và retention |
| Xóa cache càng thường xuyên càng tốt | Cold build có thể tăng thời gian, network và chi phí runner |
| Prune một builder dọn mọi builder | Cache có scope theo builder/endpoint |
| Local prune xóa cache registry | Cache remote có retention và lệnh quản lý riêng |
| Cache hit chứng minh artifact an toàn | Vẫn cần scan, test và kiểm soát nguồn input |
| Cache chia sẻ giữa mọi branch luôn an toàn | Cần phân tách trust boundary và quyền ghi cache |
| Dung lượng Docker giảm nghĩa file virtual disk host nhỏ ngay | Docker Desktop virtual disk có thể cần cơ chế reclaim/compact riêng |

## Ghi nhớ

Build cache giúp tái sử dụng kết quả các bước build, còn cache mount giữ dữ liệu package/compiler để giảm công việc lặp lại. Chúng khác image runtime, container, volume và cache artifact trên registry/CI. Dùng docker system df, docker buildx du và df để xác định dữ liệu nào đang chiếm dung lượng trước khi dọn.

Dùng docker builder prune hoặc docker buildx prune cho build cache và xác minh builder scope. docker system prune có phạm vi rộng hơn; thêm --volumes có thể xóa dữ liệu volume không còn được container tham chiếu. Không dùng lệnh rộng khi mục tiêu chỉ là cache.

Giữ cache có giá trị giúp giảm cold build, tải dependency và chi phí runner. Dọn cache giúp giữ headroom và kiểm soát storage. Đánh giá bằng cache hit rate, thời gian build, dung lượng cache, tần suất build và chi phí storage/network. Thiết kế Dockerfile để ổn định dependency layers, dùng cache mount đúng mục đích, export/import cache cho CI khi cần và đặt retention theo builder/project. Sau cleanup, đo lại dung lượng và chạy build đại diện để xác nhận môi trường vẫn hoạt động với chi phí chấp nhận được.
