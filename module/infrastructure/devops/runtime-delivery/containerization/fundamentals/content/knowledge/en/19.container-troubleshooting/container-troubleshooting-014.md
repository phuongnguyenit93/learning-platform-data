# Build hoặc ứng dụng chậm do cache, I/O bind mount hoặc CPU throttling

> **Chương:** Chẩn đoán các lỗi container thường gặp

Trong module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**, người học tìm hiểu cách container đóng gói và cô lập ứng dụng thông qua image, layers, runtime, namespaces và cgroups; đồng thời thực hành xây dựng, phân phối và chạy image, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai. Hiệu năng của container chịu ảnh hưởng bởi nhiều lớp: Docker build cache và cache của công cụ build, đường đi I/O giữa host với container qua bind mount, cùng giới hạn CPU do cgroups thực thi.

Khi build image lâu hoặc ứng dụng chạy chậm, tăng CPU hay xóa toàn bộ cache ngay thường không giải quyết đúng nguyên nhân. Cần xác định chậm ở giai đoạn nào, đo CPU và I/O, kiểm tra cache có được tái sử dụng, đánh giá vị trí dữ liệu đang mount và đọc bộ đếm throttling của cgroup. Sau đó thay đổi từng yếu tố và đo lại để biết cải thiện đến từ đâu.

Bài này hướng dẫn phân biệt ba nhóm vấn đề: cache làm build nhanh hoặc chậm, bind mount gây độ trễ I/O và CPU throttling khiến process phải chờ quota. Các ví dụ dùng Docker CLI và Compose; cách đọc cgroups tập trung vào Linux host, đồng thời lưu ý khác biệt khi Docker chạy trong Docker Desktop hoặc WSL 2.

## 1. Phân biệt ba nhóm triệu chứng

Trước tiên, xác định thao tác nào đang chậm:

- **Build image chậm:** lệnh build mất nhiều thời gian ở một hoặc nhiều instruction, tải dependency lặp lại, gửi context lớn hoặc không tái sử dụng layer cache.
- **Ứng dụng chậm khi đọc/ghi tệp:** startup, import module, truy cập source, database file hoặc file watcher chậm khi dữ liệu đi qua bind mount.
- **Ứng dụng chậm do CPU:** request xử lý lâu, throughput thấp hoặc worker backlog tăng trong khi cgroup bị giới hạn quota CPU hay host thiếu CPU.

Một container có thể gặp đồng thời nhiều nguyên nhân. Ví dụ, ứng dụng Node.js mount toàn bộ repository từ ổ đĩa host, quét hàng chục nghìn tệp khi startup và bị giới hạn ở 0,5 CPU. Khi đó thời gian khởi động có thể gồm cả chi phí metadata I/O, CPU throttling và dependency cache chưa được chuẩn bị.

| Triệu chứng | Dấu hiệu gợi ý | Công cụ bắt đầu |
|---|---|---|
| Build lặp lại rất lâu | Nhiều layer cài dependency chạy lại dù source chỉ đổi | Build output, buildx plain progress |
| Build context lớn | Bước gửi context mất lâu hoặc dung lượng context cao | .dockerignore, build log |
| Ứng dụng chậm khi truy cập nhiều tệp | I/O wait hoặc metadata operations cao, nhất là qua bind mount | iostat, pidstat, so sánh bind mount với volume |
| CPU usage cao và throttling tăng | Cgroup dùng hết quota trong nhiều chu kỳ | docker stats, cpu.stat, cpu.max |
| CPU usage thấp nhưng ứng dụng vẫn chậm | Có thể chờ I/O, lock, dependency hoặc quota nhỏ | PSI, I/O metrics, application tracing |
| Startup chậm sau mỗi lần recreate | Cache nằm trong writable layer hoặc volume chưa được giữ | Volume mapping, log startup, cache location |

Không kết luận từ một ảnh chụp số liệu. Hãy lấy baseline, chạy cùng workload trong cùng điều kiện và so sánh nhiều mẫu.

## 2. Lập baseline trước khi tối ưu

Ghi lại những thông tin đủ để lặp lại phép đo:

1. Lệnh build đầy đủ, Dockerfile, build context và builder đang sử dụng.
2. Image tag/digest, trạng thái cache và thời gian từng bước build.
3. Cấu hình CPU limit, số CPU host và số replica.
4. Các bind mount, named volume, đường dẫn host và chế độ read/write.
5. Thời gian startup, request latency, throughput, error rate và queue depth.
6. Phiên bản Docker Engine/Desktop, hệ điều hành host và môi trường WSL nếu có.

Xem container đang chạy:

```bash
docker ps
docker stats --no-stream
```

Lấy cấu hình mount và giới hạn CPU của một container:

```bash
docker inspect api-service
```

Có thể chỉ in một số trường:

```bash
docker inspect --format \
  'Image={{.Config.Image}} CPUQuota={{.HostConfig.CpuQuota}} CPUPeriod={{.HostConfig.CpuPeriod}} NanoCpus={{.HostConfig.NanoCpus}} Mounts={{json .Mounts}}' \
  api-service
```

Lưu lại kết quả cùng thời điểm đo. Nếu thay đổi đồng thời CPU limit, volume type và build cache, sẽ khó xác định yếu tố nào tạo ra khác biệt.

## 3. Build cache của Docker hoạt động ra sao?

Docker xây dựng image từ các instruction trong Dockerfile. Mỗi instruction tạo hoặc sử dụng một layer và builder có thể tái sử dụng kết quả trước đó nếu đầu vào liên quan không thay đổi.

Ví dụ:

```dockerfile
FROM node:22-alpine
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci
COPY src/ ./src/
RUN npm run build
CMD ["node", "dist/index.js"]
```

Nếu chỉ thay đổi tệp trong src/, builder có thể tái sử dụng các bước trước COPY src/, bao gồm layer cài dependency. Nếu thay đổi package-lock.json, bước copy manifest và npm ci bị ảnh hưởng nên các bước sau có thể phải chạy lại.

Cache key phụ thuộc instruction và các đầu vào mà builder dùng để đánh giá instruction. Những yếu tố như nội dung tệp được copy, build arguments, mount hoặc trạng thái nguồn có thể ảnh hưởng việc tái sử dụng cache theo loại instruction và builder. Không nên giả định chỉ cần Dockerfile có cùng dòng lệnh là layer chắc chắn được dùng lại.

### 3.1. Sắp xếp instruction để giữ cache

Đặt các đầu vào ít thay đổi trước, các tệp source thay đổi thường xuyên sau:

```dockerfile
FROM node:22-alpine
WORKDIR /app

COPY package.json package-lock.json ./
RUN npm ci

COPY src/ ./src/
COPY public/ ./public/
RUN npm run build
```

Nếu đặt COPY . . trước RUN npm ci, mọi thay đổi trong context không bị ignore có thể làm layer copy thay đổi và khiến dependency installation phải chạy lại. Tách manifest/lockfile ra trước giúp cache dependency ổn định hơn.

Thứ tự cần phù hợp ứng dụng. Nếu script cài dependency cần thêm file cấu hình hoặc workspace manifest, hãy copy đủ những file đó trước khi chạy package manager. Với monorepo, dependency graph có thể phụ thuộc nhiều manifest và lockfile ở các thư mục con.

### 3.2. Giảm build context

Một context quá lớn có thể làm tăng thời gian đóng gói, truyền tới builder và tính toán checksum. Loại các tệp không cần cho build bằng .dockerignore.

Ví dụ:

```gitignore
.git
node_modules
coverage
tmp
*.log
.env
.env.*
dist
```

Không sao chép mù quáng ví dụ này vào mọi dự án. Nếu Dockerfile cần thư mục dist/ đã build từ host thì không được ignore nó. Nếu Dockerfile cần file cấu hình mẫu, giữ file đó; secret thật nên được truyền bằng cơ chế secret phù hợp thay vì đưa vào context.

Khi build log cho thấy thời gian load context đáng kể, xem xét:

- Thư mục dependency cục bộ như node_modules/, .venv/ hoặc .gradle/.
- Output build cũ và thư mục test coverage.
- Repository metadata như .git/ nếu build không cần.
- File log, cache của IDE và tệp tạm.
- Secret, certificate private và dữ liệu local không thuộc artifact.

Context nhỏ hơn thường giúp giảm thời gian truyền và giảm nguy cơ vô tình gửi dữ liệu nhạy cảm đến builder.

## 4. Nhận biết cache hit và cache miss trong build log

Dùng plain progress để xem instruction nào được thực thi lại:

```bash
docker build --progress=plain -t orders-api:dev .
```

Với buildx:

```bash
docker buildx build --progress=plain \
  --tag orders-api:dev \
  .
```

BuildKit thường hiển thị trạng thái CACHED cho bước được tái sử dụng. Khi một bước không được cache, xem instruction đó và những đầu vào đã thay đổi trước nó.

Một số nguyên nhân cache miss phổ biến:

- Nội dung tệp được COPY hoặc ADD đã thay đổi.
- Instruction hoặc thứ tự instruction thay đổi.
- Build argument được dùng trong bước đó thay đổi.
- Base image được cập nhật hoặc builder cần resolve đầu vào khác.
- Cache đã bị prune hoặc builder mới chưa có cache tương ứng.
- Một bước phụ thuộc vào đầu vào không ổn định hoặc kết quả bên ngoài.

Nếu package manager tải lại dependency ở mọi build, kiểm tra xem layer chứa manifest và lockfile có được cache không. Nếu bước build ứng dụng chạy lại nhưng cài dependency được cache, đó có thể là hành vi bình thường khi source thay đổi.

### 4.1. Phân biệt cache build với cache của package manager

Có ít nhất hai loại cache khác nhau:

- **Docker layer cache:** lưu kết quả của instruction để builder tái sử dụng.
- **Package manager cache:** lưu archive hoặc metadata của dependency để lần cài sau không phải tải lại từ network.

Một layer cài dependency có thể bị invalidated nhưng package manager cache vẫn được giữ nếu dùng cache mount. Ngược lại, Docker layer có thể được tái sử dụng hoàn toàn nên package manager không chạy lần nữa.

BuildKit hỗ trợ cache mount để lưu cache của công cụ giữa các lần build mà không đưa cache đó vào final image:

```dockerfile
# syntax=docker/dockerfile:1
FROM node:22-alpine
WORKDIR /app

COPY package.json package-lock.json ./
RUN --mount=type=cache,target=/root/.npm \
    npm ci

COPY src/ ./src/
RUN npm run build
```

Cache mount chỉ hoạt động khi builder hỗ trợ BuildKit và cú pháp Dockerfile tương ứng. Cache có thể bị xóa, không nên coi đó là nơi lưu dependency bắt buộc hoặc dữ liệu duy nhất của ứng dụng. Lệnh npm ci vẫn cài đúng theo lockfile; cache chỉ giúp giảm tải lại package khi phù hợp.

Ví dụ với apt:

```dockerfile
# syntax=docker/dockerfile:1
FROM debian:bookworm-slim

RUN --mount=type=cache,target=/var/cache/apt,sharing=locked \
    --mount=type=cache,target=/var/lib/apt,sharing=locked \
    apt-get update \
    && apt-get install -y --no-install-recommends curl ca-certificates \
    && rm -rf /var/lib/apt/lists/*
```

Cấu hình cache mount cần tuân theo semantics của package manager và image nền. Không xóa hoặc giữ cache tùy tiện nếu làm sai tính nhất quán của package metadata.

## 5. Khi nào dùng --no-cache và khi nào không?

--no-cache buộc builder thực thi lại các bước thay vì tái sử dụng Docker layer cache:

```bash
docker build --no-cache --progress=plain -t orders-api:debug .
```

Dùng tùy chọn này khi cần xác minh build có thực sự tái lập từ đầu, điều tra một kết quả cache đáng ngờ hoặc kiểm tra việc cập nhật package. Nó làm build lâu hơn và có thể khiến package manager tải lại dependency.

--no-cache không:

- Làm context root rộng hơn.
- Khôi phục tệp đã bị .dockerignore loại.
- Sửa đường dẫn COPY sai.
- Tự cập nhật digest base image đã pin.
- Tự xóa package manager cache mount.
- Làm ứng dụng đang chạy nhanh hơn.

--pull yêu cầu builder kiểm tra/tải base image theo reference hiện tại:

```bash
docker build --pull -t orders-api:debug .
```

Nếu Dockerfile pin một digest cũ, --pull vẫn lấy nội dung của digest đó. Muốn nhận bản vá mới, phải cập nhật base image reference có chủ đích rồi build và kiểm tra lại.

Không nên dùng --no-cache như mặc định cho mọi lần build. Hãy giữ cache có kiểm soát để tăng tốc, còn build sạch là một phép kiểm tra riêng khi cần.

## 6. Quản lý cache builder và cache dùng chung

Có thể xem dung lượng cache theo builder:

```bash
docker buildx du
```

Một số môi trường dùng lệnh builder cổ điển:

```bash
docker builder du
```

Khả năng và cú pháp có thể khác theo phiên bản Docker. Nếu lệnh không được hỗ trợ, kiểm tra builder đang chọn và phiên bản CLI/Engine.

Dọn cache:

```bash
docker buildx prune
```

Hoặc:

```bash
docker builder prune
```

Prune làm mất cache có thể tái sử dụng và khiến những lần build sau chậm hơn. Không chạy lệnh prune diện rộng trên builder dùng chung khi chưa biết cache thuộc về workload nào hoặc có pipeline đang cần nó. Nếu cần giải phóng dung lượng, xem trước phạm vi và dùng filter phù hợp với chính sách môi trường.

## 7. Bind mount và đường đi I/O

Bind mount gắn một đường dẫn cụ thể trên host vào một đường dẫn bên trong container.

Ví dụ:

```bash
docker run --rm \
  --mount type=bind,source="$(pwd)/src",target=/app/src \
  node:22-alpine \
  ls -la /app/src
```

Với bind mount, thao tác đọc/ghi trong container đi qua filesystem của host hoặc lớp chia sẻ filesystem mà nền tảng container cung cấp. Trên Linux native, đường dẫn thường nằm trên cùng kernel và filesystem host. Trên Docker Desktop, container chạy trong môi trường Linux VM; bind mount phải đi qua cơ chế chia sẻ giữa host và VM. Đặc tính và chi phí phụ thuộc OS, filesystem, Docker Desktop version và loại đường dẫn.

Các workload dễ nhạy với bind mount:

- Package manager quét và đọc hàng nghìn tệp nhỏ.
- Runtime import nhiều module khi startup.
- Bundler hoặc compiler theo dõi và stat nhiều tệp.
- File watcher theo dõi thay đổi trên cây thư mục lớn.
- Database hoặc ứng dụng ghi đồng bộ nhiều tệp nhỏ vào bind mount.
- Test suite tạo/xóa nhiều file tạm.

Không phải mọi bind mount đều chậm. Mount một file cấu hình nhỏ hoặc thư mục source ít truy cập có thể hoàn toàn phù hợp. Hãy đo đúng workload thay vì suy ra chỉ từ việc có bind mount.

## 8. Phân biệt bind mount, named volume và filesystem của container

| Kiểu lưu trữ | Vị trí dữ liệu | Trường hợp thường dùng |
|---|---|---|
| Writable layer | Layer ghi của container | Tệp tạm, dữ liệu có vòng đời gắn với container |
| Bind mount | Đường dẫn cụ thể trên host | Source code, cấu hình hoặc dữ liệu cần truy cập trực tiếp từ host |
| Named volume | Do Docker quản lý | Database data, dependency cache, dữ liệu cần tồn tại qua recreate |

Named volume thường hữu ích khi ứng dụng cần truy cập nhiều tệp nhỏ và dữ liệu không cần chỉnh sửa trực tiếp từ host. Trên Docker Desktop, volume do Docker quản lý có thể tránh một số chi phí chia sẻ filesystem host-VM so với bind mount, tùy kiến trúc và phiên bản.

Ví dụ named volume cho dữ liệu ứng dụng:

```bash
docker volume create orders-data

docker run -d \
  --name orders-db \
  --mount type=volume,source=orders-data,target=/var/lib/orders \
  postgres:16
```

Bind mount phù hợp khi developer cần sửa source trên host và thấy thay đổi trong container. Named volume phù hợp hơn cho dữ liệu nội bộ như database files hoặc dependency cache. Không đổi database storage từ bind mount sang volume khi chưa có kế hoạch backup, copy và xác minh dữ liệu.

## 9. Tối ưu bind mount cho môi trường phát triển

Một cấu hình development có thể mount source code nhưng đặt dependency trong named volume:

```yaml
services:
  api:
    image: node:22-alpine
    working_dir: /workspace
    command: sh -c "npm ci && npm run dev"
    volumes:
      - .:/workspace
      - node_modules:/workspace/node_modules
    ports:
      - "3000:3000"

volumes:
  node_modules:
```

Trong cấu hình này:

- Source code được bind mount để developer sửa trên host.
- node_modules nằm trong named volume, tránh thay thế dependency trong container bằng thư mục node_modules trên host.
- Named volume giữ dependency qua lần recreate container.
- Khi lockfile thay đổi, cần chạy lại quy trình cài dependency phù hợp.

Nếu dùng lệnh npm ci mỗi lần container khởi động, dependency vẫn được cài lại và có thể làm startup chậm. Có thể tách bước cài dependency thành một lần có kiểm soát, dùng image development đã cài sẵn hoặc kiểm tra lockfile trước khi cài. Không bỏ qua việc cài lại khi lockfile thực sự thay đổi.

### 9.1. Mount chỉ thư mục cần thiết

Tránh bind mount toàn bộ home directory hoặc repository lớn nếu ứng dụng chỉ cần source và một vài file cấu hình. Ví dụ:

```yaml
services:
  api:
    volumes:
      - ./src:/workspace/src
      - ./config:/workspace/config:ro
```

Mount read-only cho cấu hình nếu ứng dụng không cần sửa file đó. Giảm số lượng file được chia sẻ giúp hạn chế metadata scan và tránh container vô tình ghi ngược vào source.

### 9.2. Không mount đè lên dữ liệu quan trọng trong image

Khi mount một thư mục lên đường dẫn đã có nội dung trong image, nội dung ở vị trí đích bị che khuất trong thời gian mount. Ví dụ, mount thư mục host rỗng vào /app/node_modules có thể làm dependency đã cài trong image không còn nhìn thấy.

Nếu ứng dụng không tìm thấy module sau khi bật bind mount, kiểm tra mount target có che mất nội dung đã build trong image hay không. Dùng named volume riêng cho dependency hoặc chọn target phù hợp.

### 9.3. File watcher và polling

Một số watcher cần nhận filesystem events từ host qua lớp chia sẻ filesystem. Nếu event không được truyền ổn định, công cụ có thể dùng polling. Polling kiểm tra tệp định kỳ, tạo thêm I/O và CPU usage, đặc biệt với repository lớn.

Nếu dev server chậm:

- Kiểm tra số lượng tệp được watcher theo dõi.
- Loại node_modules, build output và thư mục generated khỏi watcher.
- Dùng native file events khi môi trường hỗ trợ ổn định.
- Chỉ bật polling khi cần và điều chỉnh interval hợp lý.
- Đặt dependency trong named volume nếu phù hợp.
- So sánh thời gian phản hồi khi source nằm trong filesystem Linux của WSL 2 với khi nằm trên filesystem Windows được chia sẻ.

Với WSL 2, vị trí source trong filesystem Linux thường có đặc tính I/O khác so với đường dẫn được truy cập qua /mnt/c hoặc mount Windows. Đo trong môi trường thực tế và tuân theo hướng dẫn Docker Desktop/WSL cho phiên bản đang dùng.

## 10. Đo I/O thay vì đoán

Trên Linux host, một số công cụ hữu ích:

```bash
iostat -xz 1
```

Hiển thị thống kê thiết bị block theo chu kỳ. Chú ý latency, queue và mức sử dụng thiết bị; một giá trị utilization cao không tự nó chứng minh container cụ thể là nguyên nhân.

```bash
pidstat -d 1
```

Theo dõi I/O theo process nếu sysstat đã được cài.

```bash
vmstat 1
```

Quan sát run queue, memory, swap và I/O wait ở cấp host.

```bash
docker stats --no-stream api-service
```

Kết hợp với application metrics để xác định request nào bị chậm. Nếu cần, chạy phép đo đọc/ghi nhỏ trên cùng loại mount trong môi trường lab và so sánh:

- Bind mount của thư mục host.
- Named volume.
- Filesystem nội bộ container.
- Đường dẫn trên WSL filesystem nếu đang dùng Docker Desktop/WSL.

Không chạy benchmark ghi phá hủy trên thư mục dữ liệu production hoặc volume chứa dữ liệu thật. Dùng thư mục tạm và workload đại diện, ghi rõ kích thước file, số lượng file, concurrency và cache state.

## 11. CPU throttling là gì?

Cgroups cho phép giới hạn lượng CPU mà một nhóm process có thể sử dụng. Docker có thể cấu hình giới hạn CPU bằng --cpus, --cpu-quota, --cpu-period hoặc các tùy chọn tương ứng của Compose.

Ví dụ:

```bash
docker run -d \
  --name api-limited \
  --cpus=0.5 \
  orders-api:2.4
```

Giới hạn 0,5 CPU thường được thực thi bằng quota trong một chu kỳ CFS bandwidth. Khi các process trong cgroup dùng hết quota trước khi chu kỳ tiếp theo bắt đầu, kernel throttles chúng cho đến chu kỳ mới. Ứng dụng có thể bị giảm throughput hoặc tăng latency dù host vẫn có CPU rảnh ở thời điểm khác.

CPU throttling khác với CPU usage cao:

- CPU usage đo lượng CPU đã sử dụng.
- Throttling phản ánh việc cgroup bị ngăn chạy vì hết quota.
- CPU pressure phản ánh task phải chờ CPU, có thể do quota hoặc cạnh tranh với workload khác.
- CPU weight/shares quyết định tỷ trọng tương đối khi cạnh tranh, không phải hard cap như quota.

## 12. Quan sát CPU bằng docker stats và inspect

Theo dõi container:

```bash
docker stats api-limited
```

Lấy một mẫu:

```bash
docker stats --no-stream api-limited
```

docker stats hữu ích để xem CPU percentage và memory usage. Nó không hiển thị đầy đủ số chu kỳ CFS bị throttled. CPU% cũng không phải phần trăm thời gian request bị chặn.

Xem cấu hình CPU:

```bash
docker inspect --format \
  'NanoCpus={{.HostConfig.NanoCpus}} CpuQuota={{.HostConfig.CpuQuota}} CpuPeriod={{.HostConfig.CpuPeriod}} Cpuset={{.HostConfig.CpusetCpus}}' \
  api-limited
```

Các trường có thể bằng 0 khi không cấu hình limit tương ứng. NanoCpus thể hiện mức CPU theo số CPU; CpuQuota và CpuPeriod thể hiện quota và chu kỳ. CpusetCpus giới hạn tập CPU mà process được phép chạy. Cần đối chiếu với cgroup thực tế và cấu hình parent cgroup.

Nếu dùng Compose, cấu hình resource limit phải phù hợp với chế độ Compose và nền tảng triển khai. Ví dụ phần khai báo cho môi trường hỗ trợ:

```yaml
services:
  api:
    image: orders-api:2.4
    cpus: 0.5
```

Kiểm tra cấu hình sau deploy bằng docker inspect, vì file Compose là đầu vào khai báo; runtime configuration mới là thứ kernel thực thi.

## 13. Đọc cpu.stat trong cgroups v2

Trên Linux host dùng cgroups v2, hierarchy thường được mount tại /sys/fs/cgroup. Tìm PID host của container:

```bash
PID=$(docker inspect --format '{{.State.Pid}}' api-limited)
cat /proc/$PID/cgroup
```

Dòng unified thường có dạng:

```text
0::/system.slice/docker-<container-id>.scope
```

Đường dẫn sau 0:: xác định cgroup tương ứng trong hierarchy. Sau khi xác định mountpoint và đường dẫn thực tế, đọc:

```bash
cat /sys/fs/cgroup/PATH_TO_CONTAINER/cpu.max
cat /sys/fs/cgroup/PATH_TO_CONTAINER/cpu.stat
cat /sys/fs/cgroup/PATH_TO_CONTAINER/cpu.pressure
```

Ví dụ cpu.max:

```text
50000 100000
```

Cgroup được cấp quota 50.000 microsecond trong chu kỳ 100.000 microsecond, tương đương 0,5 CPU trung bình. Nếu trường đầu là max, cgroup không có quota CPU ở cấp đó.

Ví dụ cpu.stat:

```text
usage_usec 184250000
user_usec 153000000
system_usec 31250000
nr_periods 12000
nr_throttled 3400
throttled_usec 87500000
```

Các trường thường gặp:

- usage_usec: tổng CPU time đã dùng.
- user_usec: CPU time ở user mode.
- system_usec: CPU time ở kernel mode.
- nr_periods: số chu kỳ quota đã diễn ra.
- nr_throttled: số chu kỳ có throttling.
- throttled_usec: thời gian throttling được ghi nhận, tính bằng microsecond.

Tên trường và tập trường phụ thuộc kernel. Hãy đọc file thực tế trên host.

### 13.1. Tính delta theo thời gian

Các bộ đếm trong cpu.stat là tích lũy. Lấy hai mẫu cách nhau một khoảng thời gian rồi tính:

```text
Delta periods = periods_sample_2 - periods_sample_1
Delta throttled = throttled_sample_2 - throttled_sample_1
Throttled period ratio = Delta throttled / Delta periods × 100%
```

Ví dụ:

| Bộ đếm | Mẫu 1 | Mẫu 2 |
|---|---:|---:|
| nr_periods | 1000 | 1600 |
| nr_throttled | 100 | 340 |
| throttled_usec | 2.000.000 | 9.000.000 |

Trong khoảng lấy mẫu:

- Delta periods = 600.
- Delta throttled = 240.
- Tỷ lệ chu kỳ bị throttled = 40%.
- Delta throttled time = 7.000.000 microsecond.

Tỷ lệ này cho biết phần chu kỳ có throttling theo bộ đếm, không phải phần trăm request bị chậm. Đối chiếu với CPU usage, latency p95/p99, throughput, queue depth và số thread runnable.

### 13.2. Đọc CPU pressure

Nếu kernel expose PSI cho cgroup:

```bash
cat /sys/fs/cgroup/PATH_TO_CONTAINER/cpu.pressure
```

Ví dụ:

```text
some avg10=12.50 avg60=8.20 avg300=4.10 total=18300000
```

some cho biết có ít nhất một task bị stall do thiếu CPU. avg10, avg60, avg300 là tỷ lệ stall trung bình trong các cửa sổ thời gian; total là thời gian stall tích lũy.

CPU pressure không chỉ do quota. Nó cũng có thể đến từ host contention hoặc cpuset. Nếu nr_throttled tăng cùng PSI, quota có thể là một phần nguyên nhân. Nếu throttling không tăng nhưng PSI cao, kiểm tra host load, cpuset và các cgroup khác.

## 14. Cgroups v1 và khác biệt về chỉ số

Ở cgroups v1, CPU controller thường cung cấp:

| File | Ý nghĩa |
|---|---|
| cpu.cfs_quota_us | Quota CPU trong một chu kỳ |
| cpu.cfs_period_us | Độ dài chu kỳ |
| cpu.stat | nr_periods, nr_throttled, throttled_time |
| cpu.shares | Trọng số CPU tương đối |
| cpuacct.usage | Tổng CPU time, thường tính bằng nanosecond |

Tìm controller path từ /proc/PID/cgroup và mountpoint tương ứng bằng findmnt -t cgroup. CPU và cpuacct có thể nằm trong hierarchy riêng.

Ví dụ:

```bash
cat CPU_CGROUP_PATH/cpu.cfs_quota_us
cat CPU_CGROUP_PATH/cpu.cfs_period_us
cat CPU_CGROUP_PATH/cpu.stat
```

## 15. Xác định CPU throttling có phải nguyên nhân chính không

Kết hợp nhiều tín hiệu:

| Dấu hiệu | Nhận định có thể | Việc tiếp theo |
|---|---|---|
| CPU% cao, throttling tăng, latency tăng | Quota có thể thấp so với tải | Kiểm tra cpu.max, tăng quota có kiểm soát hoặc tối ưu CPU |
| CPU% thấp, throttling tăng | Quota nhỏ hoặc workload burst hết quota sớm | Xem quota/period, concurrency và mẫu theo thời gian |
| CPU% cao, throttling không tăng | CPU đang được sử dụng nhưng chưa chạm quota | Kiểm tra host capacity và CPU pressure |
| CPU pressure cao, throttling không tăng | Cạnh tranh CPU hoặc cpuset | Xem host load, cpuset và workload khác |
| CPU% thấp, PSI thấp, latency cao | Nguyên nhân có thể là I/O, lock hoặc dependency | Đo I/O và tracing ở ứng dụng |

Không tăng CPU limit chỉ để làm CPU% thấp đi. Nếu bottleneck là I/O bind mount hoặc database, thêm CPU có thể không cải thiện request latency và còn tăng tải cho dependency.

## 16. Đo thời gian build theo từng giai đoạn

Dùng --progress=plain và ghi thời gian từng instruction. Một quy trình phân tích:

1. Xác định bước đầu tiên mất thời gian đáng kể.
2. Xem bước đó là tải network, cài dependency, compile, copy context hay chạy test.
3. Kiểm tra bước có được cache ở lần build tiếp theo không.
4. Thay đổi một đầu vào nhỏ để xác định layer nào bị invalidated.
5. Đo lại sau khi sắp xếp Dockerfile hoặc thêm cache mount.

Nếu build chậm ở RUN npm ci, kiểm tra network, package manager cache và lockfile. Nếu chậm ở COPY . . hoặc load context, kiểm tra context size và .dockerignore. Nếu compile chậm, kiểm tra CPU quota của builder, số worker và tài nguyên host.

BuildKit builder có thể chạy trong container hoặc VM riêng tùy driver. CPU limit của ứng dụng runtime không nhất thiết là CPU limit của builder. Khi build chậm, kiểm tra tài nguyên của builder/host thay vì suy ra từ docker stats của một container ứng dụng khác.

## 17. Bài lab: so sánh bind mount với named volume

Mục tiêu là so sánh cùng một workload đọc nhiều tệp trên hai loại mount trong môi trường thử nghiệm.

Tạo thư mục dữ liệu có nhiều tệp nhỏ trên host, ví dụ:

```bash
mkdir -p io-lab/files
for n in $(seq 1 2000); do
  printf 'sample-%s\n' "$n" > "io-lab/files/file-$n.txt"
done
```

Tạo named volume:

```bash
docker volume create io-lab-data
```

Copy dữ liệu mẫu vào volume bằng container dùng một lần:

```bash
docker run --rm \
  --mount type=bind,source="$(pwd)/io-lab/files",target=/source,readonly \
  --mount type=volume,source=io-lab-data,target=/target \
  alpine:3.20 \
  sh -c 'cp -R /source/. /target/'
```

Đo thời gian liệt kê/đọc qua bind mount:

```bash
time docker run --rm \
  --mount type=bind,source="$(pwd)/io-lab/files",target=/data,readonly \
  alpine:3.20 \
  sh -c 'find /data -type f -exec cat {} \; >/dev/null'
```

Đo tương tự trên named volume:

```bash
time docker run --rm \
  --mount type=volume,source=io-lab-data,target=/data,readonly \
  alpine:3.20 \
  sh -c 'find /data -type f -exec cat {} \; >/dev/null'
```

Lặp lại mỗi phép đo vài lần, ghi môi trường và thứ tự chạy. Kết quả có thể khác đáng kể giữa Linux native, Docker Desktop và WSL 2; lần chạy đầu cũng có thể chịu ảnh hưởng page cache. Đây là lab so sánh trong cùng môi trường, không phải benchmark phổ quát.

Thu dọn sau khi xác nhận không còn cần dữ liệu thử nghiệm:

```bash
docker volume rm io-lab-data
rm -rf io-lab
```

Chỉ chạy lệnh xóa trên đúng thư mục lab vừa tạo. Không thay đường dẫn bằng thư mục dữ liệu thật.

## 18. Bài lab: quan sát CPU throttling

Chạy một workload CPU trong container với quota thấp ở môi trường thử nghiệm:

```bash
docker run -d --name cpu-lab \
  --cpus=0.5 \
  alpine:3.20 \
  sh -c 'while :; do :; done'
```

Theo dõi CPU:

```bash
docker stats --no-stream cpu-lab
```

Lấy PID host và đọc membership:

```bash
PID=$(docker inspect --format '{{.State.Pid}}' cpu-lab)
cat /proc/$PID/cgroup
```

Trên host cgroups v2, tìm thư mục cgroup tương ứng rồi đọc cpu.max, cpu.stat và cpu.pressure. Chờ một khoảng thời gian rồi đọc lại cpu.stat; so sánh delta của nr_periods, nr_throttled và throttled_usec.

Dừng lab:

```bash
docker rm -f cpu-lab
```

Không chạy vòng lặp CPU trên host production hoặc máy dùng chung. Dù container bị giới hạn, workload vẫn tiêu thụ CPU và có thể ảnh hưởng các process khác.

## 19. Tối ưu theo nguyên nhân đã xác nhận

### 19.1. Nếu build cache không được tái sử dụng

- Sắp xếp Dockerfile để copy manifest/lockfile trước source.
- Giữ dependency lockfile và cài theo chế độ reproducible.
- Dùng .dockerignore để giảm context và loại file không liên quan.
- Dùng BuildKit cache mount cho package manager nếu phù hợp.
- Kiểm tra base image reference, build arguments và cache backend.
- Cấu hình cache-to/cache-from cho CI nếu builder dùng một lần.
- Chỉ dùng --no-cache khi cần chẩn đoán hoặc xác minh build sạch.

### 19.2. Nếu bind mount là bottleneck

- Mount đúng thư mục source cần thiết, không mount toàn bộ ổ đĩa.
- Đặt dependency lớn trong named volume hoặc image development.
- Dùng volume cho database và dữ liệu cần I/O ổn định.
- Exclude thư mục dependency/build output khỏi file watcher.
- Kiểm tra đường dẫn source trên Docker Desktop/WSL.
- Dùng read-only mount cho cấu hình không cần sửa.
- Tránh chạy benchmark hoặc database workload nặng trên bind mount khi có lựa chọn storage phù hợp hơn.

### 19.3. Nếu CPU throttling là bottleneck

- Xác minh quota và period trong runtime/cgroup.
- So sánh delta throttling với latency và throughput.
- Tối ưu thuật toán, serialization, logging và vòng lặp bận.
- Điều chỉnh concurrency để tránh quá nhiều thread runnable.
- Tăng CPU quota nếu host còn capacity và số liệu chứng minh cần thiết.
- Cân nhắc thêm replica khi ứng dụng stateless và dependency còn dư năng lực.
- Đo lại sau mỗi thay đổi.

Không tăng đồng thời quota, số replica và concurrency mà không đo. Nhiều replica hơn có thể làm database hoặc downstream service quá tải.

## 20. Những nhầm lẫn cần tránh

- **Build cache không phải application cache.** Layer cache giúp build; cache trong ứng dụng có vòng đời và semantics riêng.
- **--no-cache không sửa context sai.** Tệp ngoài context hoặc bị ignore vẫn không thể được COPY.
- **Pull base image không tự thay container đang chạy.** Container phải được recreate từ image mới.
- **Bind mount không luôn chậm.** Chi phí phụ thuộc filesystem, OS, workload và nền tảng.
- **Named volume không phải bản backup.** Dữ liệu volume vẫn cần backup/restore và quản lý vòng đời.
- **Mount có thể che nội dung trong image.** Kiểm tra target nếu dependency biến mất sau khi mount.
- **CPU% không cho biết throttling đầy đủ.** Đọc cpu.stat và quota trong cgroup.
- **CPU weight không phải quota cứng.** Weight chỉ ảnh hưởng phân chia CPU tương đối khi cạnh tranh.
- **Counter là tích lũy.** Tính delta theo thời gian, không so sánh số tuyệt đối giữa container khác tuổi đời.
- **CPU pressure có thể do host contention.** Không quy mọi pressure cho quota của container.
- **Builder và ứng dụng có thể chạy trong các cgroup khác nhau.** Đo đúng tiến trình đang chậm.
- **Một phép đo đơn lẻ không đủ.** Lặp lại với cùng dữ liệu, workload và điều kiện cache.

## 21. Checklist điều tra build hoặc ứng dụng chậm

### Build

- [ ] Đã ghi lệnh build, Dockerfile, context và builder.
- [ ] Đã xem plain progress để xác định instruction chậm.
- [ ] Đã xác định layer nào cache hit hoặc cache miss.
- [ ] Đã kiểm tra thứ tự COPY manifest, lockfile và source.
- [ ] Đã kiểm tra context size và .dockerignore.
- [ ] Đã kiểm tra package manager cache và cache mount.
- [ ] Đã kiểm tra base image, build arguments và cache backend.
- [ ] Đã tách phép thử --no-cache khỏi build thông thường.

### Bind mount và I/O

- [ ] Đã liệt kê mount source/target và mode bằng docker inspect.
- [ ] Đã xác định filesystem host và môi trường Docker Desktop/WSL nếu có.
- [ ] Đã đo workload đọc/ghi đại diện.
- [ ] Đã so sánh bind mount với named volume trong cùng điều kiện.
- [ ] Đã kiểm tra file watcher, polling và số lượng tệp.
- [ ] Đã kiểm tra mount có che thư mục dependency trong image không.
- [ ] Đã xác nhận dữ liệu cần giữ được lưu ở volume phù hợp và có backup.

### CPU

- [ ] Đã kiểm tra CPU limit và cpuset.
- [ ] Đã đọc docker stats và runtime configuration.
- [ ] Đã xác định PID host và cgroup path.
- [ ] Đã đọc cpu.max/cpu.stat hoặc file cgroups v1 tương ứng.
- [ ] Đã tính delta throttling qua nhiều mẫu.
- [ ] Đã đọc CPU PSI nếu có.
- [ ] Đã đối chiếu latency, throughput, queue depth và host load.
- [ ] Đã đo lại sau khi thay quota hoặc concurrency.

## 22. Kết luận

Build chậm cần được phân tích từ cache layer, package manager cache, thứ tự Dockerfile và kích thước build context. Ứng dụng chậm khi truy cập tệp cần được kiểm tra đường đi I/O qua bind mount, đặc biệt trong Docker Desktop và WSL 2; named volume thường là lựa chọn phù hợp cho dependency hoặc dữ liệu nội bộ cần truy cập nhiều. CPU throttling cần được xác minh bằng quota và bộ đếm cgroup, không thể kết luận chỉ từ CPU percentage.

Hãy đo baseline, thay đổi từng yếu tố và so sánh lại trên cùng workload. Cách tiếp cận này giúp phân biệt cache miss, I/O bottleneck và CPU quota, đồng thời tránh xóa cache, tăng tài nguyên hoặc thay kiểu mount khi chưa có bằng chứng.



