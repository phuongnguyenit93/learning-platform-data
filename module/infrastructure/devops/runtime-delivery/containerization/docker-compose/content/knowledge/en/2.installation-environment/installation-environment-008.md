# Xác minh tính năng được hỗ trợ theo phiên bản Compose và nền tảng

## Mục tiêu bài học

Sau bài học, bạn có thể:

- Xác định đúng phiên bản **Docker Compose CLI plugin**, Docker CLI/Engine và nền tảng mà ứng dụng thực sự chạy.
- Phân biệt một tính năng **có trong Compose Specification**, **được Compose CLI nhận diện**, và **hoạt động ở môi trường runtime hiện tại**.
- Tra cứu yêu cầu phiên bản tối thiểu cho các tính năng như `include`, `develop.watch`, `depends_on` nâng cao, `healthcheck.start_interval` và GPU.
- Kiểm tra tính tương thích bằng `docker compose config`, tài liệu lệnh và một thử nghiệm nhiều container tối giản.
- Lập bảng tương thích cho máy lập trình viên và runner CI để tránh lỗi chỉ xuất hiện sau khi triển khai.

Bài học thuộc chương **Cài đặt và môi trường** của module **DEVOPS_DOCKER_COMPOSE**. Trong module này, bạn dùng Docker Compose để khai báo và vận hành ứng dụng nhiều container với service, network, volume, biến môi trường và healthcheck, dựng stack phát triển hoặc kiểm thử tích hợp tái tạo được, quản lý phụ thuộc, secrets, dữ liệu bền vững và xử lý sự cố. Các chức năng đó phụ thuộc đồng thời vào **bản Compose đang chạy** và **đặc điểm nền tảng Docker được kết nối**.

## 1. Vì sao cùng một `compose.yaml` có thể hoạt động khác nhau?

Giả sử một thành viên dùng Docker Desktop mới trên macOS, còn CI dùng Docker Engine trên máy Linux với Compose plugin cũ. Cả hai có thể chạy được `docker compose version`, nhưng CI lại báo lỗi khi đọc thuộc tính `develop` hoặc không hiểu một tùy chọn dòng lệnh mới.

Để tìm nguyên nhân, cần xác định **năm lớp**:

| Lớp | Cần xác minh | Vì sao quan trọng? |
| --- | --- | --- |
| **Compose CLI plugin** | `docker compose version` | Quyết định những lệnh và thuộc tính Compose mà phiên bản CLI hiểu. |
| **Compose Specification** | Tài liệu thuộc tính của `compose.yaml` | Mô tả mô hình cấu hình chung; đặc tả được cập nhật liên tục, không có một số phiên bản YAML cố định cho mọi tính năng. |
| **Docker Engine/API** | `docker version`, `docker info` | Quyết định daemon có hỗ trợ thao tác container, network, volume, cgroup, GPU hoặc tài nguyên tương ứng không. |
| **Môi trường chạy** | Docker Desktop, Linux native, WSL 2, container mode và Docker context | Ảnh hưởng đến bind mount, đường dẫn host, mạng, secrets và cách kết nối thiết bị. |
| **Hệ điều hành/kiến trúc image** | Linux/Windows container; amd64/arm64 | Image, lệnh healthcheck và binary trong container phải tương thích với OS/CPU của môi trường thực thi. |

**Ba kết luận khác nhau** cần được ghi nhận riêng:

1. **CLI hỗ trợ**: phiên bản plugin đủ mới, có lệnh hoặc thuộc tính cần dùng.
2. **Cấu hình hợp lệ**: `docker compose config` đọc, nội suy và chuẩn hóa được các file.
3. **Tính năng chạy đúng**: Docker Engine, OS, phần cứng, network và image đáp ứng khi thực sự `up`.

Đạt mức 1 hoặc 2 **không tự động** chứng minh mức 3.

## 2. Thu thập thông tin phiên bản và nền tảng

Mở terminal sẽ dùng để triển khai stack. Chạy lần lượt:

```bash
# Compose CLI plugin
docker compose version
docker compose version --short

# Docker CLI và Engine: xem cả Client lẫn Server
docker --version
docker version

# Đang kết nối context/daemon nào?
docker context show
docker info
```

Lệnh `docker compose version --short` cho số phiên bản dễ lưu vào biên bản. Ví dụ minh họa:

```text
$ docker compose version
Docker Compose version v5.x.y

$ docker context show
desktop-linux
```

Kết quả trên chỉ là ví dụ về định dạng; **không cần phiên bản hoặc context trùng ví dụ**. Đặc biệt, không suy ra Docker Engine phiên bản nào chỉ từ phiên bản Compose.

Để in loại hệ điều hành và kiến trúc của **Docker daemon đang được kết nối**, có thể dùng:

```bash
docker info --format '{{.OSType}}/{{.Architecture}}'
```

Chẳng hạn `linux/x86_64` hoặc `linux/aarch64`, tùy Engine. Lệnh này truy vấn **daemon**, nên cần Docker Engine chạy và context có thể truy cập; nó không nhất thiết mô tả OS/CPU vật lý của laptop. Trên Windows hoặc macOS dùng Docker Desktop, daemon thường chạy trong máy ảo Linux; máy host và daemon vì thế có thể khác môi trường.

Kiểm tra kiến trúc của hệ điều hành **host** khi cần đối chiếu binary/image:

- Linux/macOS: `uname -m`.
- PowerShell trên Windows: `$env:PROCESSOR_ARCHITECTURE`.
- Nếu chạy trong WSL 2, `uname -m` phản ánh môi trường Linux/WSL; vẫn cần `docker info` để biết daemon thực tế.

### 2.1. Thông số tối thiểu nên ghi cho mỗi môi trường

| Mục | Ví dụ cách ghi |
| --- | --- |
| Máy/runner | `dev-windows-wsl2` hoặc `ci-linux-amd64` |
| Docker CLI | Giá trị từ `docker --version` |
| Compose plugin | Giá trị từ `docker compose version --short` |
| Docker Engine | Phần **Server** của `docker version` |
| Context | Giá trị `docker context show` |
| Daemon OS/architecture | Giá trị `docker info --format ...` |
| Tính năng cần dùng | `develop.watch`, `depends_on.condition`, `secrets`, v.v. |
| Kết quả kiểm tra | `CLI: PASS` / `config: PASS` / `runtime: PASS` hoặc lỗi cụ thể |

Không ghi một ô chung “Docker version” rồi dùng nó thay cho Compose plugin hoặc Docker Engine: đó là ba thành phần có vòng đời phát hành khác nhau.

## 3. Hiểu đúng phiên bản Compose và Compose Specification

### 3.1. `docker compose`, `docker-compose` và các thế hệ Compose

- **Compose v1 lịch sử**: thường gọi bằng `docker-compose` (có dấu nối); từng sử dụng các định dạng file v2.x/v3.x.
- **Compose v2 và Compose v5 hiện đại**: dùng `docker compose` thông qua Docker CLI, tuân theo **Compose Specification**. Theo tài liệu Docker, Compose v5 được phát hành năm 2025 và giữ tương thích chức năng với v2, đồng thời bổ sung Go SDK.
- Máy có `docker-compose --version` **không đồng nghĩa** máy có plugin `docker compose`; bài học này kiểm tra đúng cú pháp hai từ.

### 3.2. Không dùng trường `version:` để “bật” tính năng

Ví dụ cũ thường viết:

```yaml
version: "3.8"
services:
  api:
    image: nginx:alpine
```

Với Compose hiện đại, `version` ở đầu tệp đã **obsolete**: nó chỉ còn mang tính thông tin/tương thích ngược và có thể phát ra cảnh báo. Compose đọc file theo khả năng của **plugin hiện tại**, không chuyển sang một bộ parser cũ chỉ vì giá trị `version: "3.8"`. Vì thế nên viết:

```yaml
services:
  api:
    image: nginx:alpine
```

**Ví dụ phản chứng:** thêm `version: "3.8"` sẽ **không làm Compose cũ hiểu được** thuộc tính `develop.watch` mới. Cách xử lý là kiểm tra tài liệu yêu cầu phiên bản và nâng cấp CLI hoặc chọn phương án tương thích.

Nguồn: [Docker Docs — Version and name top-level elements](https://docs.docker.com/reference/compose-file/version-and-name/) và [History and development of Docker Compose](https://docs.docker.com/compose/intro/history/).

## 4. Xác minh yêu cầu phiên bản cho từng tính năng

Bảng sau là **ví dụ các mốc tối thiểu được tài liệu Docker công bố** cho thuộc tính/lệnh cụ thể, không phải danh sách đầy đủ mọi tính năng. Các mốc 2.x vẫn có ý nghĩa khi đọc tài liệu ở hệ Compose v5: hãy kiểm tra khả năng tương thích theo tài liệu hiện hành thay vì suy rằng major “5” làm mọi tính năng tương thích trên mọi nền tảng.

| Tính năng | Yêu cầu Compose tối thiểu được công bố | Trường hợp dùng |
| --- | --- | --- |
| `depends_on.<service>.restart: true` | **2.17.0** | Khởi động lại service phụ thuộc sau thao tác cập nhật/khởi động lại dependency được thực hiện rõ ràng qua Compose. |
| `depends_on.<service>.required: false` | **2.20.0** | Một dependency tùy chọn không bắt buộc stack thất bại khi không khả dụng. |
| `healthcheck.start_interval` | **2.20.2** | Cấu hình chu kỳ healthcheck riêng trong giai đoạn khởi động. |
| Top-level `include` | **2.20.3** | Ghép các tệp Compose theo cấu trúc module/dự án con. |
| `develop` và Compose Watch | **2.22.0** | Theo dõi mã nguồn để sync/rebuild khi lập trình. |
| `gpus` ở service | **2.30.0** | Yêu cầu thiết bị GPU cho container (còn phụ thuộc GPU/driver/runtime). |
| `post_start` / `pre_stop` | **2.30.0** | Chạy lifecycle hook gắn với start/stop của service. |
| `provider` ở service | **2.36.0** | Giao vòng đời service cho nhà cung cấp bên ngoài. |
| `pre_start` | **5.3.0** | Định nghĩa các bước khởi tạo trước khi service container bắt đầu. |

Nguồn kiểm chứng từng mục:

- [Compose services reference](https://docs.docker.com/reference/compose-file/services/) và [Workload specification: `depends_on`, `healthcheck`](https://docs.docker.com/reference/compose-file/workload-spec/).
- [Include how-to](https://docs.docker.com/compose/how-tos/multiple-compose-files/include/).
- [Compose Watch how-to](https://docs.docker.com/compose/how-tos/file-watch).
- [Container specification: `gpus`](https://docs.docker.com/reference/compose-file/container-spec/).
- [Lifecycle hooks how-to](https://docs.docker.com/compose/how-tos/lifecycle/).

**Lưu ý:** `depends_on.condition: service_healthy` và `healthcheck` có thể dùng để chờ dependency sẵn sàng. Không nên suy rằng chúng mới chỉ được hỗ trợ từ phiên bản của `depends_on.restart` hoặc `healthcheck.start_interval`: các dòng trong bảng đề cập **đúng thuộc tính con** có ghi mốc tối thiểu. Xác định yêu cầu theo thuộc tính cụ thể, thay vì áp một con số cho toàn bộ `depends_on` hay `healthcheck`.

### 4.1. Quy trình tra cứu một tính năng mới

Giả sử nhóm muốn dùng `develop.watch` cho dịch vụ API:

1. Ghi chính xác cú pháp cần dùng, ví dụ `services.api.develop.watch`.
2. Mở [Compose file reference](https://docs.docker.com/reference/compose-file/) hoặc trang hướng dẫn [Compose Watch](https://docs.docker.com/compose/how-tos/file-watch) để tìm mục **Requires**.
3. Chạy `docker compose version --short` trên **máy sẽ thực hiện lệnh**, không dựa vào phiên bản trên laptop khác.
4. Chạy `docker compose watch --help` để kiểm tra lệnh có tồn tại và những tùy chọn thực sự được cung cấp.
5. Tạo một file cấu hình có thuộc tính cần dùng, kiểm tra bằng `docker compose config -q`.
6. Nếu dự án cần tính năng đó khi chạy, tạo thử nghiệm nhỏ trên đúng OS/Engine/CPU rồi mới đưa vào stack thật.

Việc `watch --help` hiển thị được chỉ xác minh sự hiện diện của lệnh. Watch còn phụ thuộc filesystem, quyền ghi bên trong container, build context và ứng dụng có cơ chế cập nhật phù hợp.

## 5. Kiểm tra khả năng đọc cấu hình trước khi khởi chạy

Trong thư mục chứa `compose.yaml`, chạy:

```bash
# Parse, nội suy biến, chuẩn hóa file và kiểm tra cấu hình
docker compose config

# Chỉ trả mã thoát: 0 là hợp lệ, khác 0 là lỗi
docker compose config --quiet

# Các service và profile mà Compose nhận diện
docker compose config --services
docker compose config --profiles

# Khi cần kiểm tra mô hình sau khi merge/interpolation
docker compose config --format json
```

Nếu dùng nhiều tệp hoặc tệp ở đường dẫn khác, truyền tường minh:

```bash
docker compose -f compose.yaml -f compose.ci.yaml config --quiet
```

Thứ tự `-f` quan trọng vì file sau có thể ghi đè hoặc bổ sung file trước. Dùng chính **tổ hợp file, biến môi trường, profile và working directory** mà CI/dự án thực tế sử dụng. Nếu file yêu cầu biến nội suy chưa được cấp hoặc `env_file` không tồn tại, phải xử lý cấu hình môi trường trước khi kết luận tính năng không được hỗ trợ.

### 5.1. Ba giới hạn của `docker compose config`

- Lệnh xác minh **cấu trúc và cách Compose diễn giải cấu hình**. Nó không đảm bảo Docker Engine, network, driver hoặc GPU trên máy đích sẽ đáp ứng.
- Một thuộc tính được parser chấp nhận không có nghĩa mọi backend đều triển khai cùng hành vi. Ví dụ tài nguyên trong `deploy` và hỗ trợ thiết bị cần được xác minh riêng khi chạy thực tế.
- `config` có thể hiển thị các giá trị môi trường đã nội suy. **Không đăng nguyên output chứa mật khẩu, token hoặc dữ liệu nhạy cảm lên log công khai.** Có thể ưu tiên `--quiet` trong bước kiểm tra tự động.

Nếu Compose cảnh báo thuộc tính không được nhận diện, kiểm tra chính xác phiên bản plugin và tài liệu tính năng. Đừng dùng một file `version:` khác để lách cảnh báo.

### 5.2. Kiểm tra hành vi của profile

Tệp thử:

```yaml
services:
  api:
    image: nginx:alpine

  debug:
    image: busybox:1.36
    command: ["sh", "-c", "echo debugging"]
    profiles: ["debug"]
```

Các lệnh:

```bash
docker compose config --profiles
docker compose config --services
docker compose --profile debug config --services
```

Kỳ vọng: profile `debug` được nhận diện; khi kích hoạt profile, service `debug` được đưa vào cấu hình hoạt động cùng `api`. Có thể kiểm tra kết quả chuẩn hóa mà chưa chạy container. Khi chạy thực tế phải dùng đúng tham số `--profile debug` hoặc biến môi trường tương đương.

## 6. Đối chiếu tính năng với nền tảng

### 6.1. Bảng kiểm theo môi trường

| Môi trường | Vấn đề dễ gặp | Cách xác minh |
| --- | --- | --- |
| **Linux Engine native** | Quyền truy cập Docker socket, cgroup, filesystem của host, quyền file bind mount. | `docker info`; xác minh mount/UID và quyền thư mục bằng container thử. |
| **Docker Desktop trên macOS** | Linux daemon nằm trong VM; host path và kiến trúc arm64/amd64 ảnh hưởng bind mount và image. | `docker info`; kiểm tra chia sẻ thư mục và kiến trúc của image cần chạy. |
| **Docker Desktop trên Windows + WSL 2** | Lệnh chạy từ PowerShell và từ WSL có PATH/context/working directory khác; đường dẫn Windows và Linux khác. | Kiểm tra `docker compose version` và `docker context show` trong **đúng terminal** định chạy dự án. |
| **Windows containers** | Không dùng được một số tính năng dành cho Linux containers, trong đó có Compose secrets kiểu mount file. | Xem `docker info` để kiểm tra `OSType`; đọc giới hạn cụ thể của tính năng. |
| **CI runner hoặc remote Docker context** | Compose CLI trên runner và daemon đích có thể khác phiên bản, OS, kiến trúc; bind mount phía daemon có thể không thấy file trên runner. | Ghi cả phiên bản CLI lẫn Engine và context; thử cùng runner/daemon thật. |
| **Máy dùng GPU** | `gpus` có trong Compose nhưng host không có GPU, driver hoặc container runtime thích hợp. | Đối chiếu `docker info`, driver/runtime và thử container GPU theo tài liệu nhà cung cấp. |

### 6.2. Một số ví dụ giới hạn nền tảng quan trọng

**Network.** Trong cùng một Compose project, các service thường truy cập nhau qua **tên service** trên network chung, ví dụ `db:5432`. Khi container muốn kết nối dịch vụ đang chạy trên máy host, Docker Desktop cung cấp DNS đặc biệt `host.docker.internal`. Trên Linux Engine native, tính sẵn có và cách cấu hình tên này có thể khác. `network_mode: host` cũng có khác biệt theo OS, backend và cài đặt Docker Desktop; cần đọc hỗ trợ hiện hành, không suy từ việc file parse thành công. Tham khảo [Docker Desktop networking](https://docs.docker.com/desktop/features/networking/networking-how-tos/).

**Volumes/bind mounts.** Named volume do Docker quản lý thường phù hợp để lưu dữ liệu bền vững, còn bind mount sử dụng đường dẫn từ filesystem mà daemon có thể truy cập. Trên Docker Desktop, việc chia sẻ file qua VM và vị trí đặt source trong WSL có thể ảnh hưởng hiệu năng và quyền. Một file cấu hình hợp lệ nhưng trỏ tới thư mục không có ở phía daemon vẫn có thể gây lỗi khi chạy.

**Secrets.** Compose có thể cấp secret cho service dưới dạng file tại `/run/secrets/<name>` với Linux containers. Theo Docker Docs, cơ chế này **chỉ hỗ trợ Linux containers**, vì Windows containers không hỗ trợ kiểu bind mount một file đơn lẻ mà Compose dùng cho secrets. Đừng giả định `secrets` sẽ hoạt động với Windows container chỉ vì YAML hợp lệ. Ngoài ra, nguồn `secrets.<name>.environment` dành cho Compose không tương đương với khả năng của `docker stack deploy`. Tham khảo [Manage secrets securely in Docker Compose](https://docs.docker.com/compose/how-tos/use-secrets/).

**Image architecture.** Một Compose CLI đủ mới vẫn không tự biến image chỉ có `linux/amd64` thành image chạy native trên `linux/arm64`. Kiểm tra manifest/kiến trúc image và chính sách giả lập nếu dự án có máy Apple silicon hoặc runner ARM64.

**Healthcheck.** Compose/Engine có thể hỗ trợ `healthcheck`, nhưng lệnh kiểm tra như `curl`, `wget` hoặc `pg_isready` phải tồn tại **bên trong image**; chỉ khai báo YAML đúng chưa đảm bảo container trở thành `healthy`.

## 7. Thực hành: kiểm tra phụ thuộc và healthcheck trên runtime thật

Tạo thư mục thử nghiệm độc lập, sau đó tạo file `compose.yaml`:

```yaml
services:
  redis:
    image: redis:7-alpine
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 3s
      timeout: 2s
      retries: 10
      start_period: 5s

  worker:
    image: busybox:1.36
    command: ["sh", "-c", "echo redis-is-healthy; sleep 120"]
    depends_on:
      redis:
        condition: service_healthy
```

Ví dụ minh họa ba điều kiện: Compose đọc được `depends_on.condition`; Engine quản lý được container có healthcheck; service `worker` chỉ được tạo/khởi động sau khi `redis` được đánh giá healthy. Ví dụ dùng Linux images và cần Docker Engine chạy được Linux containers.

### Bước 1: kiểm tra parser (không cần chạy container)

```bash
docker compose -f compose.yaml config --quiet
docker compose -f compose.yaml config --services
```

Kỳ vọng: không báo lỗi, trả về hai service `redis` và `worker` khi liệt kê. Nếu bước này lỗi, kiểm tra cú pháp YAML, tên thuộc tính và phiên bản Compose trước.

### Bước 2: chạy thử trên Engine (có thể tải image từ registry)

```bash
docker compose -f compose.yaml up -d
docker compose -f compose.yaml ps -a
docker compose -f compose.yaml logs worker
```

Quan sát `redis` chuyển sang trạng thái healthy và log `worker` chứa dòng `redis-is-healthy`. Nếu lệnh tạo container lỗi, dùng `docker version` / `docker info`, kiểm tra registry, kiến trúc image, quyền truy cập daemon và log healthcheck. Nếu mất quá 120 giây, `worker` có thể tự thoát bình thường do lệnh `sleep` kết thúc; điều này không chứng minh Compose sai.

### Bước 3: dọn stack thử nghiệm

```bash
docker compose -f compose.yaml down
```

Lệnh trên dừng và xóa container/network thuộc project thử. Ví dụ **không khai báo named volume**, nên không yêu cầu xóa dữ liệu volume. Trong dự án thật, tránh tự ý dùng `down -v` vì tùy trường hợp có thể xóa dữ liệu bền vững.

### 7.1. Nếu muốn thêm tính năng phiên bản mới

Bạn có thể mở rộng bằng `develop.watch` khi nhóm cần cập nhật mã nguồn liên tục, hoặc dùng `include` để kết hợp nhiều Compose file. Với mỗi lựa chọn, xác minh đúng phiên bản tối thiểu trong phần 4, chạy `config`, rồi thực nghiệm trên môi trường mục tiêu. Không nên đưa cùng lúc nhiều thuộc tính mới vào một bài thử đầu tiên, vì sẽ khó xác định lỗi do parser hay runtime.

## 8. Kiểm tra trước khi đưa Compose vào CI

Với CI, hãy ghi nhận ba bước thành những kết quả **riêng biệt**:

1. **Fingerprint**: lưu phiên bản Docker CLI, Compose plugin, Docker Engine, context, OS và architecture vào log kỹ thuật.
2. **Static validation**: chạy `docker compose -f compose.yaml -f compose.ci.yaml config --quiet` với đúng tập biến môi trường và tệp CI sử dụng; nếu không dùng override, bỏ `-f compose.ci.yaml`.
3. **Integration smoke test**: trên runner có Engine và quyền phù hợp, khởi chạy stack tối thiểu, kiểm tra health/log và dọn bằng `docker compose down`.

Ví dụ lệnh tổng quát cho runner có sẵn Docker:

```bash
docker compose version --short
docker version
docker context show
docker info --format '{{.OSType}}/{{.Architecture}}'

docker compose -f compose.yaml config --quiet
```

Sau khi kiểm tra cấu hình thành công, job khác mới thử `up` và kiểm tra hành vi. Với stack phụ thuộc secrets, mạng nội bộ hoặc database, job cần cung cấp tài nguyên thử nghiệm riêng; chạy sai context hoặc thiếu secret không phải bằng chứng Compose CLI thiếu tính năng.

Có thể đặt yêu cầu “Compose plugin tối thiểu 2.22.0 hoặc bản tương thích mới hơn” trong tài liệu dự án nếu dùng Compose Watch. Tuy nhiên, khi tổ chức đã dùng Compose v5, hãy xác thực chính sách phiên bản theo các bản phát hành hiện hành và dùng một phép so sánh phiên bản có hỗ trợ đầy đủ định dạng/semver; **không so chuỗi văn bản** như `"2.9" > "2.22"` để quyết định khả năng hỗ trợ.

## 9. Những lỗi suy luận thường gặp

| Quan sát | Kết luận sai | Cách kết luận đúng |
| --- | --- | --- |
| `docker --version` in phiên bản | “Máy đã có mọi tính năng Compose.” | Kiểm tra riêng `docker compose version`. |
| `docker compose version` chạy được | “Docker Engine sẵn sàng và mọi stack chạy được.” | Kiểm tra `docker info` và thử runtime khi cần. |
| YAML có `version: "3.8"` | “Compose sẽ mở khóa đầy đủ tính năng file format 3.8.” | Trường `version` obsolete; khả năng parser phụ thuộc plugin. |
| `docker compose config -q` trả 0 | “GPU, secrets, mount, network chắc chắn chạy.” | Mới xác nhận mô hình cấu hình; thử trên backend/OS cụ thể. |
| Stack chạy trên máy lập trình viên | “CI runner cũng hỗ trợ.” | Đối chiếu Compose, Engine, context, OS, CPU và tài nguyên của CI. |
| Container khởi động được | “Dependency đã sẵn sàng phục vụ request.” | Dùng healthcheck phù hợp và `depends_on.condition: service_healthy` khi cần chờ readiness. |
| Docker Desktop và Linux đều là Docker | “Đường dẫn host, network và secrets có hành vi giống hệt.” | Kiểm tra những giới hạn của host/daemon/container OS. |
| Lệnh `watch` tồn tại | “Hot reload sẽ hoạt động cho mọi image.” | Xác minh thêm build context, watch rule, filesystem và quyền ghi trong container. |

## 10. Bài tập tự đánh giá

**Tình huống:** Nhóm muốn triển khai một stack gồm API, Redis, database, mạng nội bộ và named volume. Họ dự định dùng `depends_on.condition: service_healthy`, `healthcheck.start_interval`, file secret và Compose Watch. Môi trường phát triển là Docker Desktop trên Windows/WSL 2; CI chạy Linux Engine không có GPU.

Hãy hoàn thành các việc sau:

1. Ghi lại phiên bản Compose, Docker CLI, Engine, context và kiến trúc daemon trên **cả hai** môi trường.
2. Tra cứu yêu cầu phiên bản cụ thể cho `healthcheck.start_interval` và `develop.watch`; điền vào bảng “tính năng / phiên bản tối thiểu / phiên bản thực tế / kết luận”.
3. Xác minh secret ở dạng file có phù hợp với **container OS** mà stack sẽ chạy hay không.
4. Dùng `docker compose config --quiet` để kiểm tra file sau khi gộp override và nội suy biến, tránh in dữ liệu nhạy cảm ra log chia sẻ.
5. Chạy bài thử ở phần 7 để phân biệt một cấu hình được parse thành công với một stack vận hành thành công.
6. Đề xuất cách xử lý nếu Compose plugin trên CI cũ hơn mức tính năng yêu cầu: nâng cấp plugin/runner hoặc điều chỉnh cấu hình theo tính năng được hỗ trợ.

**Tiêu chí đạt:** Học viên đưa ra được kết luận có căn cứ ở **cả ba mức** — CLI, cấu hình, runtime — đồng thời xác định rõ môi trường, nguồn tra cứu và tình huống cần kiểm thử thực tế. Nếu chỉ nêu “Docker mới/cũ” mà không chỉ rõ Compose CLI và daemon đang dùng, câu trả lời chưa đủ.

## Tài liệu tham khảo

- [Docker Compose file reference](https://docs.docker.com/reference/compose-file/) — các thuộc tính của Compose Specification.
- [History and development of Docker Compose](https://docs.docker.com/compose/intro/history/) — lịch sử Compose v1, v2, v5 và định dạng file.
- [Version and name top-level elements](https://docs.docker.com/reference/compose-file/version-and-name/) — lý do `version` đã obsolete.
- [docker compose version](https://docs.docker.com/reference/cli/docker/compose/version/) — phiên bản plugin và tham số `--short`.
- [docker compose config](https://docs.docker.com/reference/cli/docker/compose/config/) — kiểm tra cú pháp, nội suy, merge, service/profile.
- [Workload specification](https://docs.docker.com/reference/compose-file/workload-spec/) — `depends_on` và `healthcheck`.
- [Compose Watch](https://docs.docker.com/compose/how-tos/file-watch) — yêu cầu Compose và điều kiện filesystem/container.
- [Include](https://docs.docker.com/compose/how-tos/multiple-compose-files/include/) — cơ chế tách Compose file và phiên bản yêu cầu.
- [Manage secrets securely in Docker Compose](https://docs.docker.com/compose/how-tos/use-secrets/) — giới hạn nền tảng đối với Compose secrets.
- [Docker Desktop networking](https://docs.docker.com/desktop/features/networking/networking-how-tos/) — khác biệt network và DNS đặc biệt trên Desktop.
