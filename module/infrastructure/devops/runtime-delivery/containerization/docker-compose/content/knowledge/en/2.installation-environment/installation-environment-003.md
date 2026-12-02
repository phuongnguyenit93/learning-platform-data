# Phân biệt lệnh `docker compose` với `docker-compose` trong tài liệu cũ

## Mục tiêu và bối cảnh

Khi đọc bài hướng dẫn Docker Compose viết từ nhiều năm trước, bạn thường thấy `docker-compose up -d`, trong khi tài liệu Docker hiện nay dùng `docker compose up -d`. Cả hai đều nhằm vận hành ứng dụng nhiều container theo một tệp Compose, nhưng **cách gọi lệnh phản ánh cách cài đặt và thế hệ công cụ khác nhau**. Sự khác biệt này ảnh hưởng đến việc cài đặt, script CI/CD, cách đặt tên container và một số tùy chọn tương thích.

Sau bài này, bạn có thể nhận diện lệnh trong tài liệu cũ, kiểm tra Compose được cài trên máy, chuyển các lệnh thông dụng sang cú pháp hiện đại và xử lý những tình huống phát sinh khi chuyển đổi.

## 1. Hai cách gọi thực chất khác nhau thế nào?

| Tiêu chí | `docker compose` (có dấu cách) | `docker-compose` (có dấu gạch nối) |
| --- | --- | --- |
| Cách chạy | Lệnh con của `docker` CLI, thường thông qua Compose CLI plugin | Tên một chương trình thực thi riêng hoặc lệnh tương thích/alias |
| Gắn với lịch sử | Cú pháp tiêu chuẩn từ Compose V2 (Go); Compose V5 vẫn dùng cú pháp này | Cú pháp gốc của Compose V1 (Python), phổ biến trong tài liệu cũ |
| Cài đặt phổ biến | Có sẵn cùng Docker Desktop; trên Linux có thể cài `docker-compose-plugin` | Bản V1 cũ, bản standalone mới hoặc alias tùy môi trường |
| Cách kiểm tra | `docker compose version` | `docker-compose version` hoặc `docker-compose --version` |
| Nên dùng cho tài liệu, script mới | **Có** | Chỉ dùng khi môi trường dự án yêu cầu tương thích |

**Điểm cần nhớ:** sự xuất hiện của chuỗi `docker-compose` **không đủ để kết luận đang chạy V1**. Docker vẫn cung cấp cách cài standalone để tương thích, và một số môi trường có alias chuyển lệnh gạch nối sang Compose hiện đại. Hãy kiểm tra **phiên bản thực sự đang chạy** trước khi chẩn đoán sự cố.

Lịch sử ngắn:

- **Compose V1:** viết bằng Python, gọi `docker-compose`. Docker đã ngừng duy trì V1.
- **Compose V2:** viết bằng Go, tích hợp với Docker CLI qua `docker compose`; sử dụng Compose Specification.
- **Compose V5:** xuất hiện năm 2025, tiếp tục dùng `docker compose`, có hành vi CLI tương đương V2; bổ sung SDK Go chính thức. Vì vậy tài liệu nói “dùng cú pháp V2” vẫn đúng về mặt lệnh dù máy trả về phiên bản V5.

Không nhầm **phiên bản công cụ Compose** (V1, V2, V5) với **giá trị `version: "3.8"` trong YAML**: giá trị `version` là dấu vết của các định dạng Compose file cũ, không phải phiên bản CLI đang chạy.

## 2. Kiểm tra môi trường trước khi làm theo hướng dẫn

Thực hiện trong terminal đã cài Docker CLI:

~~~bash
docker --version
docker compose version
docker-compose version
~~~

Diễn giải kết quả:

| Quan sát | Kết luận phù hợp | Hành động |
| --- | --- | --- |
| `docker compose version` in `Docker Compose version v2.x` hoặc `v5.x` | Đã có Compose hiện đại | Dùng `docker compose ...` |
| `docker-compose version` báo `1.29.2` hoặc `docker-compose version 1.x` | Đang có Compose V1 cũ | Lập kế hoạch chuyển sang Compose hiện đại |
| Cả hai lệnh đều chạy, bản `docker-compose` cũng in phiên bản mới | Có thể có standalone hoặc alias tương thích | Ưu tiên chuẩn hóa script sang `docker compose` |
| `docker compose` báo “is not a docker command” | Docker CLI hiện tại chưa tìm thấy Compose plugin | Cài hoặc sửa vị trí Compose plugin |
| `docker-compose` báo “command not found”/“not recognized” nhưng `docker compose` chạy | Không có chương trình riêng tên `docker-compose` | Thay cách gọi trong tài liệu/script cũ |
| `docker compose` chạy nhưng `up` báo không kết nối được Docker daemon | CLI/Compose đã có; Docker Engine chưa chạy hoặc context không truy cập được | Kiểm tra Docker Engine và Docker context |

Ví dụ kết quả minh họa (phiên bản cụ thể tùy máy):

~~~text
$ docker compose version
Docker Compose version v5.x.x

$ docker-compose version
docker-compose version 1.29.2, build ...
~~~

Đây là **hai chương trình có thể đồng thời tồn tại**. `docker --version` chỉ hiển thị phiên bản Docker CLI, không chứng minh Compose đã được cài.

### Cài Compose theo môi trường

- **Windows/macOS với Docker Desktop:** Docker Desktop thường đã tích hợp Compose; thử `docker compose version` trước.
- **Linux đã có Docker Engine và Docker CLI:** cài Compose plugin từ kho Docker chính thức. Trên Ubuntu/Debian đã cấu hình kho Docker, thông thường dùng:

~~~bash
sudo apt-get update
sudo apt-get install docker-compose-plugin
docker compose version
~~~

Lệnh cài gói phụ thuộc bản phân phối và kho gói đã cấu hình. Đối với Fedora/RHEL và các hệ dùng RPM, tham khảo hướng dẫn plugin tương ứng. Bản standalone dùng dấu gạch nối vẫn tồn tại cho nhu cầu tương thích, nhưng không phải lựa chọn mặc định được Docker khuyến nghị.

> **Lưu ý:** `docker plugin install` là cơ chế cài *Docker Engine plugin*, **không phải** lệnh cài Compose CLI plugin. Tránh dùng nhầm khi thấy chữ “plugin”.

## 3. Dịch các lệnh thường gặp trong tài liệu cũ

Giả sử thư mục dự án chứa `docker-compose.yml` hoặc `compose.yaml`:

| Trong tài liệu cũ | Cú pháp hiện đại | Công dụng |
| --- | --- | --- |
| `docker-compose up -d` | `docker compose up -d` | Tạo/khởi động các service dưới nền |
| `docker-compose up --build` | `docker compose up --build` | Build image khi cần và khởi động |
| `docker-compose down` | `docker compose down` | Dừng và gỡ container/network của project |
| `docker-compose ps` | `docker compose ps` | Xem container của project |
| `docker-compose logs -f web` | `docker compose logs -f web` | Theo dõi log của service `web` |
| `docker-compose exec web sh` | `docker compose exec web sh` | Mở shell trong container service đang chạy |
| `docker-compose run --rm web sh` | `docker compose run --rm web sh` | Tạo container chạy tác vụ một lần |
| `docker-compose build` | `docker compose build` | Build image cho các service |
| `docker-compose pull` | `docker compose pull` | Tải image |
| `docker-compose config` | `docker compose config` | Ghép, nội suy và kiểm tra cấu hình |
| `docker-compose -f docker-compose.yml up` | `docker compose -f docker-compose.yml up` | Chỉ định rõ tệp Compose |
| `docker-compose -p demo up -d` | `docker compose -p demo up -d` | Đặt tên project ổn định |

Đối với phần lớn lệnh thông dụng, thay `docker-compose` thành `docker compose` là điểm bắt đầu hợp lý. Tuy nhiên, **không nên tự động thay chuỗi trên toàn bộ kho mã mà không kiểm tra**: một số tùy chọn V1 đã đổi hoặc không còn được hỗ trợ.

Ví dụ, lệnh V1:

~~~bash
docker-compose scale web=3
~~~

thường được viết theo cú pháp hiện đại:

~~~bash
docker compose up -d --scale web=3
~~~

Lưu ý việc scale có thể xung đột với cổng host cố định hoặc `container_name` trong YAML; đó là vấn đề cấu hình service, không phải chỉ do thay dấu gạch nối.

## 4. Đọc tệp YAML cũ với Compose mới

Hai điều độc lập thường xuất hiện cùng nhau trong một hướng dẫn đời cũ:

1. **Tên chương trình:** `docker-compose` (gạch nối).
2. **Tên/tập tin cấu hình:** `docker-compose.yml`, đôi khi mở đầu bằng `version: "3"` hoặc `version: "3.8"`.

Compose hiện đại ưu tiên tệp `compose.yaml` (hoặc `compose.yml`), nhưng **vẫn nhận `docker-compose.yml` và `docker-compose.yaml`** để tương thích. Bạn không cần đổi tên tệp chỉ để dùng `docker compose`.

Ví dụ từ tài liệu cũ:

~~~yaml
version: "3.8"
services:
  web:
    image: nginx:alpine
    ports:
      - "8080:80"
~~~

Với Compose hiện đại, phần lớn cấu hình trên có thể viết như sau:

~~~yaml
services:
  web:
    image: nginx:alpine
    ports:
      - "8080:80"
~~~

Compose hiện đại dựa trên **Compose Specification**; khóa `version` cấp cao nhất mang tính lịch sử, không quyết định bộ tính năng mà CLI chọn và có thể phát cảnh báo “obsolete”. Có thể bỏ khóa đó khi chuẩn hóa YAML, nhưng cần kiểm tra cấu hình thực tế và các thuộc tính không còn tương thích. Những file định dạng *Compose file v1* rất cũ (không có khóa `services:`) cần được chuyển cấu trúc, không thể chỉ đổi tên lệnh.

Kiểm tra một file cũ mà không cần đổi tên:

~~~bash
docker compose -f docker-compose.yml config
docker compose -f docker-compose.yml config --quiet
~~~

Lệnh thứ nhất in cấu hình sau khi merge/nội suy; lệnh thứ hai chỉ kiểm tra tính hợp lệ và trả mã thoát. Với nhiều file, giữ đúng thứ tự `-f` vì file sau có thể ghi đè giá trị file trước:

~~~bash
docker compose -f compose.yaml -f compose.override.yaml config
~~~

## 5. Ví dụ thực hành: cùng một stack, hai cách gọi

Tạo tệp `compose.yaml` sau trong một thư mục thử nghiệm. Stack có Nginx, Redis, một volume lưu dữ liệu Redis và healthcheck cho Redis:

~~~yaml
name: compose-command-demo

services:
  web:
    image: nginx:alpine
    ports:
      - "8080:80"

  cache:
    image: redis:7-alpine
    command: ["redis-server", "--appendonly", "yes"]
    volumes:
      - redis_data:/data
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 5s
      timeout: 3s
      retries: 5

volumes:
  redis_data:
~~~

Compose tự tạo network mặc định cho project; các service trên mạng đó có thể phân giải nhau bằng tên service như `web`, `cache`. Ví dụ này dùng hai service độc lập để quan sát cách Compose vận hành; Nginx chưa được cấu hình để kết nối Redis.

Các lệnh dùng với Compose hiện đại:

~~~bash
# Xem cấu hình trước khi tạo tài nguyên
docker compose config

# Khởi động stack
docker compose up -d

# Xem trạng thái và healthcheck
docker compose ps

# Kiểm tra Redis từ trong container cache
docker compose exec cache redis-cli ping

# Xem log một service
docker compose logs --tail=30 cache

# Dừng và gỡ container, network của project
docker compose down
~~~

Nếu Redis hoạt động, `redis-cli ping` trả `PONG`; truy cập `http://localhost:8080` sau khi stack lên sẽ thấy trang mặc định của Nginx (nếu cổng 8080 đang trống). Volume tên `redis_data` **không bị xóa** bởi `docker compose down` thông thường.

Một tài liệu cũ có thể ghi cùng chuỗi công việc bằng `docker-compose config`, `docker-compose up -d`, `docker-compose ps` và `docker-compose down`. Ý nghĩa vận hành cơ bản tương đồng; sự tương thích cụ thể phụ thuộc phiên bản executable thực tế.

**Cẩn trọng với dữ liệu:** `docker compose down --volumes` (hoặc `down -v`) xóa cả named volumes do project quản lý; không dùng tùy chọn đó chỉ để “dọn” một môi trường có dữ liệu cần giữ.

## 6. Những khác biệt cần kiểm tra khi nâng cấp từ Compose V1

### 6.1. Tên container tự sinh: dấu gạch dưới thành dấu gạch ngang

Giả sử project là `shop` và service là `web`:

~~~text
Compose V1:       shop_web_1
Compose V2/V5:    shop-web-1
~~~

Nếu một script CI đang gọi thẳng `docker logs shop_web_1`, việc chuyển sang Compose mới có thể làm script không tìm thấy container. Ưu tiên dùng API theo **service và project**:

~~~bash
docker compose -p shop logs web
docker compose -p shop exec web sh
docker compose -p shop ps
~~~

Trong trường hợp cần duy trì tên cũ tạm thời, Compose hiện đại có `--compatibility`:

~~~bash
docker compose --compatibility -p shop up -d
~~~

Tùy chọn này giúp giữ cách phân tách tên container bằng dấu gạch dưới, **không bảo đảm mọi khác biệt giữa V1 và phiên bản mới đều biến mất**. Đặt kế hoạch sửa script về tên service thay vì phụ thuộc tên container cụ thể.

### 6.2. Lần khởi động đầu tiên sau chuyển đổi có thể tạo lại container

Khi thay công cụ chạy một project cũ đang hoạt động, Compose mới có thể tạo lại container để cập nhật tên và trạng thái nội bộ, kể cả khi dùng `--compatibility`. Vì vậy:

- Kiểm tra kế hoạch chuyển đổi trên môi trường thử nghiệm trước khi áp dụng cho stack có dữ liệu/người dùng.
- Xác nhận `name:`, `-p` hoặc `COMPOSE_PROJECT_NAME` để thao tác đúng project.
- Xác nhận các volume gắn đúng nơi và chuẩn bị backup dữ liệu cần thiết.
- Kiểm tra `docker compose config`, các biến môi trường, cổng host và healthcheck.
- Tránh chạy xen kẽ V1/V2/V5 để quản lý cùng một project trong quá trình di chuyển.

### 6.3. Tùy chọn, biến môi trường và nội suy

Một số lệnh/flag cũ như `docker-compose scale` và `docker-compose rm --all` không còn được chuyển nguyên xi sang CLI mới. Một số biến môi trường V1 (ví dụ `COMPOSE_HTTP_TIMEOUT`) cũng không còn tác dụng với Compose hiện đại. Ngoài ra, cách nội suy chuỗi có `$`, dấu nháy và biến trong `.env` có thể thay đổi ở các trường hợp biên.

Khi nâng cấp, dùng `docker compose config` để kiểm tra giá trị cuối cùng trước khi `up`. Đặc biệt chú ý credential, host/port, đường dẫn bind mount và giá trị có ký tự `$`. Không đưa secrets thật vào kết quả chia sẻ công khai.

## 7. Khắc phục lỗi khi làm theo hướng dẫn cũ

| Triệu chứng | Nguyên nhân thường gặp | Cách xử lý |
| --- | --- | --- |
| `docker-compose: command not found` | Chưa có binary/alias `docker-compose` | Thử `docker compose version`; nếu hoạt động, đổi cú pháp script |
| `docker: 'compose' is not a docker command` | Thiếu Compose CLI plugin hoặc Docker CLI không nhận diện plugin | Cài plugin theo tài liệu Docker và kiểm tra lại version |
| `Cannot connect to the Docker daemon` | Docker Engine chưa chạy hoặc đang chọn context sai | Khởi động Engine/Desktop; kiểm tra `docker context ls`, `docker info` |
| Cấu hình báo `version` đã obsolete | YAML chứa khóa phiên bản file lịch sử | Bỏ khóa `version` khi chuẩn hóa, sau đó chạy `docker compose config` |
| Script tìm `shop_web_1` nhưng Compose tạo `shop-web-1` | Quy tắc đặt tên container đổi từ V1 sang mới | Dùng lệnh theo service hoặc sửa script; `--compatibility` chỉ là giải pháp tạm |
| `no configuration file provided` | Chạy sai thư mục hoặc file không có tên Compose nhận diện | Dùng `-f path/to/docker-compose.yml` hoặc vào đúng thư mục |
| Port 8080 bị chiếm khi chạy ví dụ | Process/container khác dùng host port | Đổi vế trái của mapping `8080:80` thành cổng trống, rồi chạy lại |
| `docker compose config` báo thiếu biến | Shell hoặc `.env` chưa cấp biến cần nội suy | Tạo/cung cấp các biến môi trường đúng theo cấu hình, kiểm tra lại |

## 8. Quy trình chuyển một bài hướng dẫn cũ sang máy hiện đại

1. **Xác nhận khả năng chạy:** `docker compose version` phải thành công; kiểm tra Docker Engine bằng `docker info` nếu định khởi chạy container.
2. **Giữ nguyên nội dung ứng dụng lúc đầu:** nếu file đang tên `docker-compose.yml`, có thể dùng trực tiếp `docker compose -f docker-compose.yml ...`.
3. **Đổi các lệnh Compose thông dụng:** `docker-compose up/down/ps/logs/exec/config` thành `docker compose ...`; rà soát riêng các flag cũ.
4. **Xác thực file và biến:** chạy `docker compose -f docker-compose.yml config`, soát các giá trị đã nội suy và cảnh báo.
5. **Kiểm tra tác động runtime:** project name, tên container, tên volume, port mapping, dữ liệu, service dependencies/healthchecks.
6. **Thử với môi trường phát triển/kiểm thử:** dùng `up -d`, `ps`, `logs`; cập nhật script CI và tài liệu mới theo cùng một cách gọi.
7. **Chỉ sau khi xác nhận ổn định mới áp dụng cho môi trường dùng chung**, nhất là nơi có volume lưu trạng thái.

**Quy tắc thực hành:** trong tài liệu và automation mới, viết `docker compose`; khi gặp `docker-compose` trong hướng dẫn cũ, xem đó là tín hiệu cần kiểm tra phiên bản, sau đó chuyển cú pháp và xác minh các khác biệt thay vì coi mọi lệnh là tương đương tuyệt đối.

## Tài liệu tham khảo

- Docker Docs — [FAQ: sự khác nhau giữa `docker compose` và `docker-compose`](https://docs.docker.com/compose/support-and-feedback/faq/).
- Docker Docs — [Lịch sử Compose: V1, V2, V5 và phiên bản định dạng file](https://docs.docker.com/compose/intro/history/).
- Docker Docs — [Các phương thức cài Compose](https://docs.docker.com/compose/install/) và [cài Compose plugin trên Linux](https://docs.docker.com/compose/install/linux/).
- Docker Docs — [Standalone (legacy) và cú pháp `docker-compose`](https://docs.docker.com/compose/install/standalone/).
- Docker Docs — [Lệnh `docker compose` và các tùy chọn](https://docs.docker.com/reference/cli/docker/compose/), [cách Compose tìm tệp cấu hình](https://docs.docker.com/compose/intro/compose-application-model/).
- Docker Blog — [Compose V2: thay đổi tên container và hướng chuyển từ V1](https://www.docker.com/blog/announcing-compose-v2-general-availability/).
