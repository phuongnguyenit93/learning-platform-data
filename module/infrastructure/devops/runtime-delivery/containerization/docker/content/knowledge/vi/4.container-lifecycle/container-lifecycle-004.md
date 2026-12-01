# Đặt tên, nhận diện và lọc container bằng `docker ps`

Khi một Docker host có vài chục hoặc vài trăm container, câu hỏi đầu tiên khi vận hành thường là: **container nào đang chạy, container nào đã dừng, tên nào thuộc ứng dụng nào và làm sao tìm đúng container cần xử lý?** Docker cung cấp lệnh `docker ps` để quan sát danh sách container và bộ lọc để thu hẹp kết quả theo trạng thái, tên, ID, nhãn, image, mạng và các thuộc tính khác.

Bài này thuộc phần **Vòng đời container** của mô-đun Docker. Sau khi học, bạn có thể đặt tên có chủ đích, phân biệt tên với ID, hiểu các cột do `docker ps` hiển thị, tìm container đang chạy hoặc đã dừng, kết hợp các bộ lọc và dùng kết quả để chẩn đoán sự cố. Những kỹ năng này liên hệ trực tiếp đến việc chạy Docker Engine, triển khai bằng Compose, quan sát tài nguyên và xử lý lỗi vận hành.

## 1. Tên, ID và image: ba thứ khác nhau

Một container có nhiều thuộc tính để nhận diện:

| Thuộc tính | Ví dụ | Ý nghĩa | Có thay đổi không? |
| --- | --- | --- | --- |
| **Container name** | `shop-api-dev` | Tên thuận tiện cho con người và script | Có thể đổi bằng `docker rename`; tên có thể được tái sử dụng sau khi xóa container |
| **Container ID** | `4f3e2d1c0b9a...` | Định danh do Docker gán khi tạo container | Giữ nguyên khi restart/rename; container tạo lại có ID mới |
| **Image reference** | `nginx:stable-alpine` | Image dùng làm cơ sở tạo container | Nhiều container có thể dùng chung một image; tag không phải định danh container |
| **Label** | `app=shop`, `env=dev` | Metadata dạng khóa/giá trị để phân nhóm, lọc | Gắn trong lúc tạo container; không đổi trực tiếp trên container đã tồn tại |

Một **image** có thể sinh ra nhiều **container**. Mỗi container là một đối tượng với ID, tên, cấu hình, trạng thái và vòng đời riêng. Vì vậy, nhìn hai dòng cùng có `IMAGE=nginx:stable-alpine` **không có nghĩa** là chỉ có một container.

### Container name

Nếu không truyền `--name` lúc tạo, Docker thường tự sinh tên dễ đọc như `happy_turing`. Để vận hành thuận tiện, nên chỉ định tên mang ý nghĩa: `shop-api-dev`, `shop-db-test`, `billing-worker-1`.

```bash
# Tạo container có tên cụ thể:
docker run -d --name shop-api-dev nginx:stable-alpine

# Thao tác bằng tên:
docker logs shop-api-dev
docker stop shop-api-dev
docker start shop-api-dev

# Xóa container sau khi dừng:
docker stop shop-api-dev
docker rm shop-api-dev
```

Tên container phải **duy nhất trong phạm vi Docker daemon** ở một thời điểm. Nếu `shop-api-dev` đã tồn tại, `docker run --name shop-api-dev ...` sẽ báo **conflict** dù container cũ đang ở trạng thái `exited`. Tên chỉ được giải phóng khi container cũ bị xóa hoặc được đổi tên.

Có thể đổi tên mà không tạo lại container:

```bash
docker rename old-container new-container
```

Thay `old-container` và `new-container` bằng tên thực tế. Việc đổi tên giữ nguyên **container ID** và không tự đổi image hay làm mới dữ liệu. Tuy nhiên, các script, lệnh giám sát hoặc cấu hình đang tham chiếu tên cũ có thể cần điều chỉnh.

### Container ID

Docker gán **ID đầy đủ** khi tạo container, thường được biểu diễn dưới dạng chuỗi hex dài 64 ký tự. `docker ps` mặc định hiển thị **ID rút gọn** để dễ đọc; `--no-trunc` hiển thị đầy đủ.

```bash
docker ps
docker ps --no-trunc
docker inspect --format '{{.Id}}' shop-api-dev
```

Lệnh Docker thường chấp nhận một **tiền tố ID đủ để phân biệt duy nhất** container trong daemon, hoặc tên container. Nếu có nhiều ID trùng tiền tố, phải cung cấp thêm ký tự.

ID hữu ích khi cần tra cứu chính xác một lần tạo container cụ thể. Chẳng hạn, nếu nền tảng triển khai xóa `shop-api-dev` rồi tạo container mới cùng tên, container mới có **ID khác**. Đây là khác biệt quan trọng khi ghép log, sự kiện và sự cố theo vòng đời container.

## 2. Đọc kết quả `docker ps`

Hai câu lệnh cơ bản:

```bash
docker ps
docker ps -a
```

- `docker ps` (tương đương `docker container ls`) hiển thị container **đang hoạt động** theo mặc định; đây là lệnh thường dùng để xem container đang chạy.
- `docker ps -a` (hay `docker container ls --all`) hiển thị **toàn bộ container** thuộc Docker daemon hiện tại, bao gồm `created`, `exited` và các trạng thái khác.

Các cột thường gặp:

| Cột | Diễn giải | Ví dụ |
| --- | --- | --- |
| `CONTAINER ID` | ID rút gọn | `4f3e2d1c0b9a` |
| `IMAGE` | Image reference được ghi nhận cho container | `nginx:stable-alpine` |
| `COMMAND` | Lệnh khởi động được cấu hình, thường bị rút gọn | `\"nginx -g ...\"` |
| `CREATED` | Thời điểm container được **tạo** | `3 minutes ago` |
| `STATUS` | Trạng thái hiện tại và thông tin thời gian/exit code | `Up 2 minutes`, `Exited (7) 10 seconds ago` |
| `PORTS` | Cổng expose và các ánh xạ đã publish được Docker hiển thị | `127.0.0.1:18080->80/tcp` |
| `NAMES` | Tên container | `shop-api-dev` |

**`CREATED` khác `STATUS`.** Container có thể được tạo từ hôm qua, nhưng mới được `docker start` lại cách đây một phút. Khi đó thời gian tạo và thời gian chạy hiện tại không trùng nhau.

**`Up` không đồng nghĩa ứng dụng khỏe.** Nó chỉ cho biết container/tiến trình đang hoạt động. Ứng dụng có thể chưa sẵn sàng nhận request hoặc đang trả lỗi. Muốn theo dõi tình trạng ứng dụng, cần health check, log, metric và kiểm thử thực tế.

### Một số trạng thái cần nhận diện

| Trạng thái | Ý nghĩa thực tế |
| --- | --- |
| `created` | Đã tạo đối tượng container nhưng chưa bắt đầu chạy |
| `running` | Tiến trình chính trong container đang chạy |
| `paused` | Tiến trình đã bị tạm dừng bằng cơ chế pause |
| `restarting` | Docker đang thử khởi động lại theo cơ chế restart |
| `exited` | Tiến trình chính đã kết thúc; có thể thành công hoặc lỗi |
| `dead` | Trạng thái bất thường khi Docker chưa thể dọn dẹp container đúng cách |
| `removing` | Đang trong quá trình xóa container |

Trường `STATUS` hiển thị dạng thân thiện như `Up 5 minutes` hoặc `Exited (1)`; bộ lọc `status` sử dụng giá trị trạng thái logic như `running`, `exited`. Đừng đưa nguyên chuỗi `Up 5 minutes` vào `status=...`.

## 3. Bài thực hành: tạo một nhóm container có thể lọc

Các ví dụ dùng Docker CLI kết nối đến Docker Engine có quyền chạy Linux container và có khả năng kéo image từ registry. Tên có tiền tố `pslab-` để dễ nhận diện và dọn dẹp. Không cần cài Kubernetes hay Compose cho bài thực hành này.

### Bước 1: Tạo hai web container đang chạy

```bash
docker run -d --name pslab-web-dev \
  --label training=ps-lab \
  --label role=web \
  --label env=dev \
  -p 127.0.0.1:18080:80 \
  nginx:stable-alpine

docker run -d --name pslab-web-stage \
  --label training=ps-lab \
  --label role=web \
  --label env=stage \
  nginx:stable-alpine
```

Container `pslab-web-dev` publish cổng HTTP qua `127.0.0.1:18080` trên host; container `pslab-web-stage` không publish cổng ra host. Cả hai có nhãn `training=ps-lab`, `role=web`; nhãn `env` khác nhau để phục vụ truy vấn. Cổng `127.0.0.1:18080` chỉ truy cập qua loopback trên host theo ánh xạ đã khai báo, khi không có điều kiện mạng hoặc proxy khác làm thay đổi đường truy cập.

### Bước 2: Tạo ba container ở trạng thái khác nhau

```bash
# Tạo nhưng chưa start: trạng thái created.
docker create --name pslab-pending \
  --label training=ps-lab \
  busybox:stable sh -c 'echo waiting'

# Lệnh thoát thành công: trạng thái exited, mã 0.
docker run --name pslab-ok \
  --label training=ps-lab \
  busybox:stable sh -c 'echo ok'

# Lệnh cố ý thất bại: trạng thái exited, mã 7.
docker run --name pslab-fail \
  --label training=ps-lab \
  busybox:stable sh -c 'echo failed >&2; exit 7'
```

**Lưu ý:** lệnh cuối chủ động trả exit code `7`, không phải lỗi của tài liệu. Nếu terminal có cơ chế dừng script khi một lệnh trả nonzero, hãy chạy các lệnh lần lượt hoặc tách bước tạo container lỗi ra khỏi script tự động.

### Bước 3: So sánh các cách liệt kê

```bash
docker ps
docker ps -a
docker ps -a --filter 'label=training=ps-lab'
```

Kết quả mong đợi:

| Container | Trạng thái kỳ vọng | Có trong `docker ps`? | Có trong `docker ps -a`? |
| --- | --- | --- | --- |
| `pslab-web-dev` | `running` | Có | Có |
| `pslab-web-stage` | `running` | Có | Có |
| `pslab-pending` | `created` | Không | Có |
| `pslab-ok` | `exited` (0) | Không | Có |
| `pslab-fail` | `exited` (7) | Không | Có |

Thời gian và ID hiển thị sẽ khác nhau giữa các lần thực hành. Nếu web container đã tự thoát, kiểm tra `docker ps -a` và `docker logs pslab-web-dev` để xác định nguyên nhân. Nếu chạy lại bài, xóa những container `pslab-` cũ trước để tránh lỗi trùng tên.

## 4. Lọc theo tên và ID

### Lọc theo tên

```bash
# Tên chứa chuỗi pslab-web: có thể trả hai web container.
docker ps --filter 'name=pslab-web'

# Tìm tên chính xác trên Docker CLI hỗ trợ regex filter cho name.
docker ps -a --filter 'name=^/pslab-web-dev$'
```

Ở bộ lọc `name`, Docker có thể khớp **một phần tên**; do đó `name=api` có thể trả về `shop-api-dev`, `shop-api-stage` và `legacy-api`. Khi cần một container duy nhất, nên dùng tên đầy đủ, mẫu khớp chính xác phù hợp hoặc kiểm tra kết quả trước khi thực hiện thao tác thay đổi trạng thái.

Lưu ý dấu `/` trong mẫu `^/pslab-web-dev$`: đây là cách khớp tên nội bộ của container theo dạng mà Docker filter cung cấp, **không phải** đường dẫn file hay thư mục trong container.

### Lọc theo ID

```bash
# Xem ID đầy đủ của container:
docker inspect --format '{{.Id}}' pslab-web-dev

# Thay <id-prefix> bằng tiền tố ID có thật:
docker ps -a --filter 'id=<id-prefix>'
```

Bộ lọc `id` giúp tìm đối tượng cụ thể khi hệ thống logging hoặc giám sát ghi lại ID. Nó không nhận diện một *service* xuyên suốt các lần triển khai mới, vì mỗi container được tạo lại có ID mới.

### Lọc theo image tạo ra container

```bash
docker ps -a --filter 'ancestor=nginx:stable-alpine'
```

`ancestor` tìm các container được tạo từ image được chỉ định **hoặc image có quan hệ hậu duệ phù hợp**. Đây là cách rà soát container cùng họ image mà không phải biết tên từng container. Cần phân biệt image reference của container với tag hiện đang tồn tại trong local image store: tag có thể bị cập nhật, nên để truy vết bản phát hành chính xác, hãy kiểm tra image ID/digest qua `docker inspect` hoặc hệ thống quản lý bản phát hành.

## 5. Lọc theo trạng thái, exit code và health check

### Container đang chạy hoặc đã kết thúc

```bash
# Container đang chạy:
docker ps --filter 'status=running'

# Container đang ở trạng thái created:
docker ps -a --filter 'status=created'

# Mọi container đã kết thúc:
docker ps -a --filter 'status=exited'

# Chỉ những container đã thoát với mã 7:
docker ps -a --filter 'exited=7'
```

**`status=exited` và `exited=7` không tương đương.** Bộ lọc `status` chọn trạng thái tổng quát; bộ lọc `exited` chọn **exit code** của các container đã thoát. Trong phòng lab, `pslab-fail` phải xuất hiện ở truy vấn `exited=7`, còn `pslab-ok` có mã `0`.

Nếu một container không xuất hiện trong `docker ps`, điều đầu tiên cần thử là **`docker ps -a`**. Việc biến mất khỏi danh sách mặc định không có nghĩa là container đã bị xóa.

### Lọc health check

```bash
docker ps --filter 'health=healthy'
docker ps -a --filter 'health=unhealthy'
```

Bộ lọc `health` chỉ hữu ích khi container có cấu hình `HEALTHCHECK` trong image hoặc qua tùy chọn khởi tạo. Trạng thái sức khỏe có thể là `starting`, `healthy`, `unhealthy` hoặc `none` tùy cấu hình. Hai web container ở phòng lab **không được đảm bảo** có health check; vì vậy truy vấn `health=healthy` có thể không trả container nào.

Phân biệt:

- `running`: tiến trình chính còn chạy.
- `healthy`: các phép kiểm tra sức khỏe do cấu hình health check xác định đang đạt.
- **Ứng dụng sẵn sàng cho nghiệp vụ**: còn cần đánh giá đúng endpoint, dependency và mục tiêu vận hành; health check đơn giản không thay thế giám sát hệ thống.

## 6. Lọc theo label để quản lý theo ứng dụng, môi trường

Tên thường do con người đặt và có thể thay đổi; **label** là cách có cấu trúc hơn để gom container theo ứng dụng, môi trường hoặc nhóm phụ trách.

```bash
# Có nhãn training bất kể giá trị:
docker ps -a --filter 'label=training'

# Chỉ container của phòng lab:
docker ps -a --filter 'label=training=ps-lab'

# Chỉ môi trường dev:
docker ps -a --filter 'label=env=dev'

# Chỉ web container thuộc phòng lab đang chạy:
docker ps \
  --filter 'label=training=ps-lab' \
  --filter 'status=running'
```

Trong lệnh cuối, hai **loại bộ lọc khác nhau** (`label` và `status`) được kết hợp để thu hẹp kết quả. Với nhiều giá trị của **cùng một loại filter**, Docker có quy tắc hợp nhất theo từng bộ lọc; nên kiểm tra kết quả thực tế thay vì giả định mọi cặp `--filter` luôn được giao theo cùng một phép logic. Ví dụ, nếu muốn `running` **hoặc** `exited`, có thể lặp bộ lọc trạng thái:

```bash
docker ps -a --filter 'status=running' --filter 'status=exited'
```

Label được gán qua `--label key=value` khi tạo container hoặc trong cấu hình của công cụ quản lý. Không đưa mật khẩu, token hoặc thông tin nhạy cảm vào label vì metadata có thể hiển thị thông qua API/CLI, log hoặc hệ thống quan sát.

## 7. Một số bộ lọc khác hữu ích khi xử lý sự cố

| Bộ lọc | Ví dụ | Tác dụng |
| --- | --- | --- |
| `before` | `docker ps -a --filter 'before=pslab-web-stage'` | Container được **tạo trước** container tham chiếu |
| `since` | `docker ps -a --filter 'since=pslab-web-dev'` | Container được **tạo sau** container tham chiếu |
| `network` | `docker ps --filter 'network=bridge'` | Container gắn vào network được chỉ định |
| `volume` | `docker ps -a --filter 'volume=my-data'` | Container có gắn volume hoặc mount tương ứng theo bộ lọc Docker |
| `publish` | `docker ps --filter 'publish=80'` | Container publish cổng được chỉ định; có thể chỉ định giao thức khi cần |
| `expose` | `docker ps --filter 'expose=80'` | Container expose cổng tương ứng |

Các filter `before` và `since` so sánh **thứ tự tạo container**, không phải thời điểm bắt đầu chạy gần nhất và cũng không phải so sánh ngày tùy ý. Chúng cần một container tham chiếu mà Docker daemon hiện biết đến.

`publish` và `expose` khác nhau: ứng dụng có thể khai báo hoặc expose cổng bên trong container nhưng **chưa publish** ra host. Lệnh sau dùng để xem ánh xạ cổng thực tế của một container cụ thể:

```bash
docker port pslab-web-dev
```

Trong phòng lab, kết quả tương ứng cổng container `80/tcp` tới `127.0.0.1:18080` của host. Không nên suy ra ứng dụng thực sự phục vụ request chỉ từ việc có port mapping; kiểm tra thêm bằng HTTP request, log hoặc health check.

## 8. Điều chỉnh cách hiển thị kết quả

Ngoài lọc danh sách, `docker ps` hỗ trợ xuất kết quả ngắn gọn để đọc nhanh hoặc tích hợp vào script.

### Hiển thị ID, số lượng và toàn bộ thông tin

```bash
# ID container đang chạy (mỗi dòng một ID):
docker ps -q

# ID của toàn bộ container, kể cả đã dừng:
docker ps -aq

# Không rút gọn ID hoặc các trường bị giới hạn độ dài:
docker ps -a --no-trunc

# Hiển thị kích thước writable layer và virtual size:
docker ps -a --size

# Hiển thị container tạo gần đây nhất, kể cả đã dừng:
docker ps -a --latest

# Hiển thị tối đa 3 container tạo gần đây:
docker ps -a --last 3
```

**Đặc biệt lưu ý `-q`:** `docker ps -q` không trả ID của container đã dừng; muốn lấy tất cả cần `docker ps -aq`. Trong script vận hành, thiếu `-a` thường làm bỏ sót container lỗi hoặc container cần dọn dẹp.

Giá trị `SIZE` trong `docker ps -s` phản ánh phần dữ liệu ghi có thể phát sinh trong layer của container, cùng thông tin kích thước ảo có liên quan đến image. Đây **không phải** tổng dung lượng volume, cũng không phải số liệu CPU/RAM đang dùng. Để quan sát tài nguyên đang chạy, dùng công cụ như `docker stats` hoặc hệ thống giám sát tương ứng.

### Tự chọn cột bằng `--format`

Docker CLI sử dụng **Go template** để định dạng:

```bash
docker ps -a --format 'table {{.Names}}\t{{.Image}}\t{{.State}}\t{{.Status}}'

docker ps --format 'table {{.ID}}\t{{.Names}}\t{{.Ports}}'
```

Một số placeholder hữu ích: `{{.ID}}`, `{{.Names}}`, `{{.Image}}`, `{{.Command}}`, `{{.CreatedAt}}`, `{{.RunningFor}}`, `{{.State}}`, `{{.Status}}`, `{{.Ports}}`, `{{.Labels}}`, `{{.Networks}}`, `{{.Mounts}}`.

Để trích xuất nhãn cụ thể:

```bash
docker ps -a --format 'table {{.Names}}\t{{.Label "env"}}\t{{.Status}}'
```

Để xử lý bằng chương trình, có thể lấy JSON từng dòng:

```bash
docker ps -a --format '{{json .}}'
```

Mỗi dòng là một đối tượng JSON tương ứng **một container**, không phải mặc định một mảng JSON duy nhất. Nếu một script phải theo dõi nhiều môi trường, đừng phân tích cột bằng khoảng trắng cố định vì độ dài tên, image, port và status có thể khác nhau. Ưu tiên `--format` hoặc Docker Engine API.

## 9. Khi nào dùng `docker ps`, `docker inspect`, `docker logs`, `docker stats`?

`docker ps` là **bảng mục lục** để nhanh chóng tìm container; nó không phải nguồn thông tin chi tiết cho mọi sự cố.

| Nhu cầu | Lệnh phù hợp | Vì sao |
| --- | --- | --- |
| Liệt kê container đang hoạt động | `docker ps` | Thấy ID, tên, image, trạng thái, cổng |
| Tìm container đã thoát | `docker ps -a --filter 'status=exited'` | `docker ps` mặc định không liệt kê container đã kết thúc |
| Xác nhận ID, nhãn và cấu hình chính xác | `docker inspect CONTAINER` | Trả dữ liệu cấu hình và trạng thái chi tiết |
| Xem ứng dụng đã ghi gì trước khi thoát | `docker logs CONTAINER` | Thu log stdout/stderr của container nếu driver và cấu hình hỗ trợ |
| Xem CPU, RAM, mạng và I/O trong lúc chạy | `docker stats` | Quan sát tài nguyên runtime |
| Xem ánh xạ cổng | `docker port CONTAINER` | Trả thông tin published port cho container |
| Xem tiến trình | `docker top CONTAINER` | Kiểm tra tiến trình trong container |

Ví dụ chẩn đoán container `pslab-fail`:

```bash
docker ps -a --filter 'name=pslab-fail'
docker logs pslab-fail
docker inspect --format '{{.State.Status}} {{.State.ExitCode}}' pslab-fail
```

Kết quả dự kiến là `exited 7` (trạng thái và mã thoát). Lệnh `docker logs` cho thấy chuỗi `failed` mà chương trình đã ghi ra stderr. Trường hợp khác có thể không có log; cần dựa trên exit code, error field, restart count, events và môi trường chạy để phân tích thêm.

## 10. `docker ps` trong môi trường Docker Compose

Compose tạo và quản lý các container thuộc **project/service**. Tên do Compose tạo thường dựa trên tên project, service và chỉ số bản sao, chẳng hạn `shop-api-1`; nhưng cấu hình `container_name`, phiên bản Compose hoặc quy tắc đặt tên có thể làm kết quả khác đi. Vì vậy, không nên viết công cụ giám sát phụ thuộc tuyệt đối vào một mẫu tên.

```bash
# Trong thư mục dự án có compose.yaml:
docker compose ps
docker compose ps --all

# Quan sát toàn bộ container trong Docker daemon:
docker ps -a

# Truy vấn theo nhãn do Compose quản lý; thay shop, api cho phù hợp:
docker ps -a --filter 'label=com.docker.compose.project=shop'
docker ps -a --filter 'label=com.docker.compose.service=api'
```

`docker compose ps` tập trung vào các container của **Compose project**; `docker ps` nhìn trên toàn bộ Docker daemon/context hiện tại. Compose còn có các label như `com.docker.compose.project` và `com.docker.compose.service` để truy vấn ổn định hơn theo ý nghĩa triển khai.

Lệnh `docker compose up --force-recreate` hoặc quá trình cập nhật có thể xóa và tạo lại container. Tên trông giống trước nhưng **container ID thay đổi**; hệ thống giám sát cần gắn ID với thời gian/phiên triển khai, không xem ID là định danh bất biến của một service.

## 11. Những lỗi và hiểu nhầm phổ biến

| Hiện tượng | Nguyên nhân có thể | Cách xác minh và xử lý |
| --- | --- | --- |
| Không thấy container trong `docker ps` | Container đã `exited` hoặc chưa start | Thử `docker ps -a`, đọc `STATUS` |
| `docker run --name ...` báo conflict | Tên đã thuộc về một container, dù container đó đã dừng | `docker ps -a --filter 'name=...'`; dùng lại/đổi tên/xóa đối tượng cũ có chủ đích |
| Lệnh `docker ps` trên hai máy cho kết quả khác nhau | Khác Docker context, daemon, user permission hoặc host | `docker context show`, `docker info`; xác nhận daemon đích |
| `name=api` trả quá nhiều dòng | Bộ lọc tên có thể khớp chuỗi con | Dùng mẫu khớp chính xác và xem lại kết quả |
| Không thấy container exit code 7 | Dùng `docker ps` mà thiếu `-a`, hoặc lọc sai trường | `docker ps -a --filter 'exited=7'` |
| Hai dòng cùng IMAGE nhưng ID khác nhau | Hai container riêng từ một image | Dựa vào `CONTAINER ID` và `NAMES` |
| Container `Up` nhưng API không trả lời | Tiến trình còn sống nhưng ứng dụng, health hoặc network có vấn đề | `docker logs`, `docker port`, `docker inspect`, HTTP health check |
| Đã cập nhật image tag nhưng container vẫn như cũ | Container vẫn là đối tượng đã tạo từ image cũ | Kiểm tra image ID/digest trong `docker inspect`; triển khai lại có kiểm soát |
| Script thao tác nhầm container | Lọc tên rộng hoặc không kiểm tra danh sách | Dùng nhãn có quy ước, lọc nhiều điều kiện, xem trước kết quả |

### Lưu ý về Docker context và quyền truy cập

`docker ps` hiển thị các container được quản lý bởi **daemon mà Docker CLI đang kết nối**. Docker context có thể trỏ tới Docker Engine ở máy khác; Docker Desktop cũng có backend/context tùy cấu hình. Vì thế, kết quả rỗng không nhất thiết có nghĩa cả hạ tầng không có container.

```bash
docker context show
docker context ls
docker info --format '{{.Name}} {{.OSType}}'
```

Quyền truy cập Docker Engine/API trên nhiều hệ thống có thể tương đương quyền kiểm soát mạnh đối với host. Không cấp quyền Docker daemon bừa bãi chỉ để đọc `docker ps`. Đồng thời, tên container và label có thể xuất hiện trong công cụ quan sát; không đặt dữ liệu nhạy cảm vào đó.

## 12. Quy trình thao tác an toàn với container thực tế

Khi cần tìm một container trước khi restart, xem log hoặc xử lý sự cố, hãy thực hiện theo thứ tự:

1. **Xác nhận môi trường:** kiểm tra context/daemon, đặc biệt khi có local, staging và production.
2. **Liệt kê đầy đủ:** dùng `docker ps -a` nếu chưa chắc container đang chạy hay đã dừng.
3. **Thu hẹp có chủ đích:** lọc theo label, tên, trạng thái hoặc image. Xác nhận số dòng và thông tin trước khi tiếp tục.
4. **Đối chiếu ID:** dùng `docker inspect` để đảm bảo container hiện tại đúng phiên triển khai bạn muốn thao tác.
5. **Điều tra trước khi thay đổi:** xem `docker logs`, `docker inspect` và metric theo nhu cầu.
6. **Chỉ tác động lên đối tượng đã xác nhận:** stop/start/restart/remove là các hành động riêng, cần hiểu hậu quả với phiên chạy, dữ liệu và kết nối.

Ví dụ lọc đúng container đang chạy thuộc môi trường dev trong lab:

```bash
docker ps \
  --filter 'label=training=ps-lab' \
  --filter 'status=running' \
  --format 'table {{.ID}}\t{{.Names}}\t{{.Status}}'
```

Nếu cần chặt hơn theo môi trường, sử dụng `label=env=dev` cùng `status=running` và kiểm tra nhãn `training` qua `docker inspect`. Không nên tự động xóa mọi ID nhận được từ một truy vấn mới thử lần đầu.

### Dọn dẹp sau thực hành

Chỉ chạy lệnh sau nếu **chính bạn đã tạo** năm container phòng lab và không cần giữ chúng. `docker rm -f` dừng container đang chạy (nếu có) và **xóa đối tượng container**, bao gồm writable layer chưa được lưu riêng; volume được quản lý riêng không tự động bị xóa theo cùng một cách.

```bash
docker rm -f \
  pslab-web-dev \
  pslab-web-stage \
  pslab-pending \
  pslab-ok \
  pslab-fail

# Xác nhận không còn container thuộc nhãn phòng lab:
docker ps -a --filter 'label=training=ps-lab'
```

Khi chạy bài lab trên PowerShell, dấu `\` dùng nối dòng trong các đoạn `bash` **không phải cú pháp nối dòng PowerShell**. Có thể viết mỗi lệnh trên một dòng, hoặc thay cú pháp nối dòng đúng với shell đang dùng.

## 13. Tự kiểm tra kiến thức

**Câu 1.** Một container được đặt tên `shop-api`, dừng ở trạng thái `exited`. Lệnh `docker ps` không hiển thị nó. Container đã bị xóa chưa? Lệnh nào giúp xác định?

**Câu 2.** Bạn restart một container. Tên và ID có thay đổi không? Nếu xóa rồi tạo container mới cùng tên thì sao?

**Câu 3.** Có ba container gắn nhãn `team=payments`; chỉ một container đang chạy. Làm sao liệt kê cả ba? Làm sao chỉ lấy container đang chạy?

**Câu 4.** Phân biệt `docker ps -q` và `docker ps -aq`. Tại sao thiếu một ký tự có thể gây ra kết quả dọn dẹp hoặc báo cáo không đầy đủ?

**Câu 5.** Một container dùng image `nginx:stable-alpine` đang `Up 10 minutes` nhưng người dùng báo lỗi HTTP. Bạn kiểm tra tiếp bằng lệnh nào?

**Câu 6.** Khi một ứng dụng Compose được tái tạo, vì sao bộ giám sát chỉ lưu container ID sẽ khó xác định service tương ứng? Có nhãn nào hỗ trợ?

**Câu 7.** Chọn lệnh phù hợp để tìm tất cả container đã thoát với mã `7`, và lệnh để xem toàn bộ tên container cùng trạng thái theo định dạng tự chọn.

### Gợi ý đáp án

1. Chưa chắc bị xóa; `docker ps` mặc định tập trung container đang chạy. Dùng `docker ps -a` và lọc `name=shop-api`.
2. Restart giữ ID và tên; xóa rồi tạo lại tạo **ID mới**, dù tái sử dụng cùng tên.
3. `docker ps -a --filter 'label=team=payments'`; thêm `--filter 'status=running'` để chỉ xem đang chạy.
4. `-q` chỉ xuất ID; `-aq` gồm container đã dừng. Thiếu `-a` làm bỏ sót đối tượng không hoạt động.
5. Xem `docker logs`, `docker inspect`, `docker port`, kiểm tra health check, mạng và HTTP endpoint; `Up` không xác nhận ứng dụng khỏe.
6. Container có thể bị xóa/tạo mới nên ID thay đổi. Dùng nhãn `com.docker.compose.project` và `com.docker.compose.service` để liên hệ service.
7. `docker ps -a --filter 'exited=7'`; ví dụ `docker ps -a --format 'table {{.Names}}\t{{.Status}}'`.

**Điểm cần ghi nhớ:** tên giúp con người nhận diện; ID giúp theo dấu **một đối tượng container cụ thể**; label giúp quản lý **nhóm container**; `docker ps` cung cấp danh sách nhanh, còn `docker inspect` và các lệnh quan sát khác giúp xác minh sâu hơn. Luôn bắt đầu bằng việc kiểm tra đúng Docker daemon/context và dùng `-a` khi điều tra container đã dừng.
