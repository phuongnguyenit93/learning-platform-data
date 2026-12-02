# Tạo compose.yaml cho một dịch vụ đơn giản

Một dự án có thể bắt đầu chỉ bằng một container, nhưng khi tự chạy `docker run`, chúng ta phải nhớ image, cổng, mount, môi trường và các tùy chọn mỗi lần khởi động. **Docker Compose** gom những khai báo đó vào tệp `compose.yaml` để nhóm phát triển có thể dùng chung, kiểm tra và dựng lại ứng dụng bằng một lệnh.

Bài học thuộc phần **Ứng dụng Compose đầu tiên** của module **DEVOPS_DOCKER_COMPOSE**. Ta sẽ tạo một dịch vụ web Nginx, mở nó trong trình duyệt, quan sát container, thay trang mặc định bằng file của mình và thực hành vòng đời cấu hình. Mặc dù Compose được thiết kế để vận hành ứng dụng nhiều container, bắt đầu với **một service** giúp nhìn rõ vai trò của tệp khai báo trước khi thêm database, network riêng, volume bền vững, phụ thuộc, secrets hay kiểm thử tích hợp.

## 1. Kết quả cần đạt

Sau bài này, bạn có thể:

1. Tạo đúng tệp `compose.yaml` với cấu trúc `services` và một service.
2. Giải thích `image` và `ports`, phân biệt cổng của máy host với cổng bên trong container.
3. Dùng `docker compose config` để kiểm tra khai báo; dùng `up`, `ps`, `logs` và `down` để vận hành.
4. Tùy chỉnh trang web bằng bind mount mà không phải build image.
5. Nhận biết sự khác nhau giữa biến để Compose nội suy cấu hình và biến truyền vào container.
6. Xử lý các lỗi cơ bản khi chạy một stack có thể tái tạo.

### Điều kiện tiên quyết

- Đã cài Docker Engine kèm Docker Compose plugin hoặc Docker Desktop có Compose, và Docker daemon đang chạy.
- Terminal chạy được `docker compose version`; có thể dùng PowerShell, Terminal, Bash hoặc shell tương đương.
- Máy host còn trống cổng TCP `8080` (hoặc bạn có thể chọn cổng khác).
- Có quyền tạo tệp văn bản trong thư mục thực hành. Ví dụ cần kết nối mạng ở lần đầu để tải image Nginx nếu máy chưa có sẵn.

Kiểm tra trước:

```bash
docker --version
docker compose version
docker info
```

Nếu `docker info` báo không kết nối được daemon, hãy khởi động Docker Desktop hoặc dịch vụ Docker trước khi tiếp tục. Các lệnh `docker compose` ở phần sau đều chạy **trong thư mục chứa `compose.yaml`**.

## 2. Tạo cấu trúc thư mục đầu tiên

Tạo thư mục thực hành tùy ý, ví dụ:

```text
hello-compose/
└── compose.yaml
```

Tệp `compose.yaml` là tên mặc định được Compose nhận diện trong thư mục làm việc. Có thể dùng `compose.yml` hoặc chỉ định đường dẫn bằng `-f`; ở bài này chúng ta thống nhất sử dụng `compose.yaml` để các lệnh ngắn gọn.

Dán nội dung sau vào **`hello-compose/compose.yaml`**:

```yaml
name: hello-compose

services:
  web:
    image: nginx:stable-alpine
    ports:
      - "127.0.0.1:8080:80"
```

Chỉ với **một tệp và một service**, Compose đã đủ thông tin để khởi chạy trang chào mặc định của Nginx. Không cần tạo Dockerfile hay viết mã ứng dụng riêng.

### Từng dòng có nghĩa gì?

| Dòng/khóa | Ý nghĩa | Nếu thay đổi |
| --- | --- | --- |
| `name: hello-compose` | Đặt tên **Compose project** để nhóm tài nguyên và tránh nhầm với project khác | Đổi tên project thường làm thay đổi tên container/network do Compose sinh |
| `services:` | Danh sách các **service** của ứng dụng; mỗi tên service có một bản khai báo | Có thể thêm `db`, `api` ở bài sau |
| `web:` | Tên service; Compose mặc định tạo một container cho service này | Có thể đặt `frontend` hoặc tên ngắn dễ hiểu |
| `image: nginx:stable-alpine` | Dùng image Nginx trên Alpine Linux để tạo container | Có thể chọn tag hoặc image khác tương thích |
| `ports:` | Khai báo ánh xạ cổng từ host đến container | Bỏ đi thì trình duyệt trên host không truy cập qua ánh xạ này |
| `"127.0.0.1:8080:80"` | Host lắng nghe **127.0.0.1:8080**, chuyển đến cổng **80** trong container | Đổi `8080` để chọn cổng ngoài mà không cần đổi cổng Nginx |

**Vì sao dùng `127.0.0.1`?** Ta muốn trang thực hành chỉ được công bố qua giao diện loopback của máy host, tránh vô tình mở cổng trên mọi địa chỉ mạng. Nếu viết `"8080:80"`, cấu hình thường công bố cổng trên tất cả các interface của host, tùy cài đặt môi trường. Với Docker chạy trên máy chủ từ xa, `localhost` trong URL đề cập máy chạy Docker, không nhất thiết là máy cá nhân của bạn.

Sơ đồ lưu lượng:

```mermaid
flowchart LR
    B["Trình duyệt trên Docker host"] -->|"http://localhost:8080"| H["Host 127.0.0.1:8080"]
    H -->|"ports"| C["Container của service web"]
    I["Image nginx:stable-alpine"] -->|"tạo từ"| C
    C -->|"Nginx lắng nghe"| P["Container port 80"]
    C --- N["Network mặc định của project"]
```

Một số điểm về cú pháp YAML cần nhớ:

- Thụt đầu dòng bằng **dấu cách**, thống nhất hai dấu cách mỗi cấp. Không dùng tab.
- `services` là một **mapping**, tên service `web` là một khóa nằm bên dưới.
- `ports` là **danh sách**; dấu `-` bắt đầu một phần tử.
- Đặt chuỗi ánh xạ cổng trong dấu nháy kép để YAML không diễn giải nhầm giá trị.
- Với Docker Compose hiện đại, không cần viết khóa `version:` ở đầu tệp; Compose dựa trên Compose Specification.

### Phân biệt project, service, image và container

Trong ví dụ:

- **Project**: `hello-compose`.
- **Service**: `web` (khai báo cách chạy).
- **Image**: `nginx:stable-alpine` (mẫu phần mềm).
- **Container**: thực thể được tạo khi chạy `up`, thường mang tên dạng `hello-compose-web-1`.
- **Network**: Compose tự tạo mạng `default` của project, thường tên `hello-compose_default`.

Container chưa tồn tại chỉ vì tệp đã được lưu. Nó được tạo khi Compose triển khai cấu hình. Bài này **chưa cần named volume** vì Nginx mặc định chỉ phục vụ trang demo và chưa có dữ liệu nghiệp vụ phải lưu lâu dài.

## 3. Kiểm tra cấu hình trước khi chạy

Từ thư mục `hello-compose`:

```bash
docker compose config
```

Compose sẽ phân tích tệp, chuẩn hóa một số giá trị và in cấu hình thực tế sau khi xử lý. Hãy tìm `services.web.image` và ánh xạ `ports` trong kết quả.

Nếu chỉ muốn kiểm tra hợp lệ mà không in toàn bộ cấu hình, dùng:

```bash
docker compose config --quiet
```

Khi hợp lệ, lệnh thường không in gì và kết thúc thành công. Nếu lỗi cú pháp, Compose sẽ trả lỗi liên quan đến vị trí hoặc kiểu dữ liệu. **Lệnh `config` không dựng container**; nó giúp phát hiện nhiều lỗi khai báo trước khi khởi chạy.

Ví dụ lỗi thụt đầu dòng:

```yaml
# SAI: image và ports không nằm trong service web
services:
  web:
  image: nginx:stable-alpine
  ports:
    - "127.0.0.1:8080:80"
```

Sửa bằng cách đặt `image` và `ports` sâu hơn `web:` đúng hai khoảng trắng như ví dụ đầy đủ. Khi gặp lỗi YAML, sửa cấu trúc khai báo trước, sau đó chạy lại `docker compose config --quiet`.

## 4. Khởi chạy dịch vụ web

Chạy:

```bash
docker compose up -d
```

Các bước Compose thực hiện về nguyên tắc:

1. Đọc và xử lý `compose.yaml`.
2. Dùng image Nginx có sẵn hoặc tải nó về nếu cần.
3. Tạo network mặc định cho project nếu chưa có.
4. Tạo container theo cấu hình service `web`.
5. Khởi chạy Nginx, ánh xạ `127.0.0.1:8080` của host đến cổng `80` trong container.

Tùy chọn `-d` (*detached*) để container chạy ở nền, terminal trả về cho bạn sau khi thực hiện lệnh. Không có `-d`, `docker compose up` gắn trực tiếp terminal với output của các container cho đến khi dừng.

Kiểm tra trạng thái:

```bash
docker compose ps
```

Bạn cần thấy container của service `web` đang ở trạng thái chạy, với ánh xạ cổng ngoài `8080` đến cổng trong `80`. Có thể xem log của chính service:

```bash
docker compose logs --tail=30 web
```

Giải thích: `web` là **tên service** được khai báo trong tệp, nên Compose tự tìm container liên quan. Khi cần theo dõi log liên tục, dùng `docker compose logs -f web` và dừng việc theo dõi bằng Ctrl+C; Ctrl+C khi theo dõi logs không đồng nghĩa với xóa container đang chạy nền.

### Xác minh bằng trình duyệt

Trên máy chạy Docker, mở:

```text
http://localhost:8080
```

Nếu cấu hình đúng, bạn sẽ thấy trang chào mặc định của Nginx. Khi đó có thể khẳng định image đã chạy thành container, Nginx trong container nhận kết nối cổng `80` và ánh xạ host `8080` hoạt động.

Có thể dùng lệnh HTTP trên các máy có `curl`:

```bash
curl -I http://localhost:8080
```

Trên Windows PowerShell cũ, `curl` có thể là alias của lệnh khác; muốn dùng chương trình cURL cụ thể hãy thử `curl.exe -I http://localhost:8080`. Kết quả HTTP `200 OK` cho trang mặc định là dấu hiệu mong đợi.

## 5. Quan sát và vận hành vòng đời dịch vụ

Bộ lệnh dưới đây đủ dùng cho vòng thực hành đầu tiên:

| Lệnh | Kết quả chính | Dữ liệu / tài nguyên |
| --- | --- | --- |
| `docker compose up -d` | Tạo hoặc cập nhật và chạy service theo khai báo | Có thể tạo lại container nếu cấu hình/image thay đổi |
| `docker compose ps` | Xem container thuộc project | Không thay đổi tài nguyên |
| `docker compose logs web` | Xem log của service `web` | Không thay đổi tài nguyên |
| `docker compose stop` | Dừng container nhưng giữ lại | Có thể khởi động lại bằng `start` |
| `docker compose start` | Chạy lại container đã được tạo trước đó | Không tạo mới service chưa có container |
| `docker compose restart web` | Khởi động lại container hiện hữu của service | **Không áp dụng** các thay đổi cấu hình mới cần tạo lại container |
| `docker compose down` | Dừng, xóa container và network do Compose tạo | Mặc định không xóa image và named volume; ví dụ này không có named volume |

Thử theo thứ tự:

```bash
docker compose stop
docker compose ps
docker compose start
docker compose ps
```

Sau khi `start`, trang `http://localhost:8080` hoạt động trở lại.

**Thay đổi khai báo:** Chẳng hạn sửa cổng host từ `8080` thành `8081`. Để Compose áp dụng cấu hình mới, chạy `docker compose up -d` rồi mở `http://localhost:8081`. Chỉ dùng `docker compose restart` sẽ không thay ánh xạ cổng của container đã được tạo.

**Dọn tài nguyên thực hành:** Khi muốn gỡ project, chạy:

```bash
docker compose down
```

Lệnh này thường xóa container và network mặc định của project nhưng giữ image đã tải. Lần sau chạy `docker compose up -d`, Compose tạo container và network cần thiết trở lại. Tránh thêm `-v` vào lệnh `down` nếu trong project tương lai có volume chứa dữ liệu muốn giữ.

## 6. Tùy chỉnh trang mà không cần build image

Trang Nginx mặc định cho biết container chạy được, nhưng một ứng dụng thực tế cần file nội dung của mình. Để thực hành cách Compose đưa file từ host vào container, hãy dùng **bind mount**.

Sau khi chạy `docker compose down` (hoặc dừng stack), tạo thư mục `site` cùng cấp với `compose.yaml` và một tệp `index.html`:

```text
hello-compose/
├── compose.yaml
└── site/
    └── index.html
```

Nội dung `site/index.html`:

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <title>Compose đầu tiên</title>
</head>
<body>
  <h1>Xin chào từ Docker Compose!</h1>
  <p>Trang này nằm trên máy host và được Nginx trong container phục vụ.</p>
</body>
</html>
```

Thêm `volumes` cho service `web`:

```yaml
name: hello-compose

services:
  web:
    image: nginx:stable-alpine
    ports:
      - "127.0.0.1:8080:80"
    volumes:
      - ./site:/usr/share/nginx/html:ro
```

Giải thích:

- `./site` là thư mục **trên máy host**, tính tương đối từ nơi chứa tệp Compose trong ví dụ một tệp.
- `/usr/share/nginx/html` là nơi Nginx trong image phục vụ các file tĩnh mặc định.
- `:ro` mount ở chế độ **read-only** bên trong container, vì Nginx chỉ cần đọc nội dung.
- Bind mount che các file có sẵn tại đích mount của image trong thời gian mount tồn tại; vì vậy hãy tạo `site/index.html` trước khi chạy để không gặp trang trống hoặc `403 Forbidden`.

Áp dụng:

```bash
docker compose config --quiet
docker compose up -d
```

Tải lại trang `http://localhost:8080`; bạn sẽ thấy tiêu đề **“Xin chào từ Docker Compose!”**. Thử sửa nội dung `site/index.html` và tải lại: thường không cần build image hay tạo container mới vì file được đọc trực tiếp qua bind mount. Trình duyệt có thể cache trang; hãy làm mới trang nếu chưa thấy thay đổi.

**Vì sao bài này dùng bind mount thay vì named volume?** Bind mount phù hợp khi muốn chỉnh sửa file nguồn HTML trên máy host. Với dữ liệu bền vững của database trong stack nhiều service, named volume thường được dùng để lưu dữ liệu độc lập với container. Đây là hai cách mount khác nhau; cả hai đều không làm “ghi đè” image gốc.

## 7. Dùng biến để đổi cổng mà không sửa cấu hình nhiều lần

Khi hai người dùng chung một `compose.yaml`, người này có thể cần cổng `8080`, người kia chọn `8081`. Compose hỗ trợ **nội suy biến** vào khai báo.

Thay dòng `ports` bằng:

```yaml
ports:
  - "127.0.0.1:${WEB_PORT:-8080}:80"
```

Tạo tệp `.env` cùng cấp với `compose.yaml`:

```dotenv
WEB_PORT=8081
```

Tại thời điểm xử lý cấu hình, Compose dùng `WEB_PORT` từ môi trường hoặc tệp `.env` phù hợp và thay vào chuỗi cổng. Cú pháp `${WEB_PORT:-8080}` có nghĩa: nếu biến không được đặt hoặc rỗng, lấy giá trị mặc định `8080`.

Kiểm tra kết quả:

```bash
docker compose config
docker compose up -d
docker compose ps
```

Bây giờ truy cập `http://localhost:8081` nếu `WEB_PORT=8081` được áp dụng. Nếu thay biến rồi chỉ chạy `restart`, ánh xạ cổng không nhất thiết đổi vì phải tạo lại container; dùng `up -d`.

### Phân biệt nội suy Compose và biến môi trường container

| Cách dùng | Ai đọc biến? | Tác dụng |
| --- | --- | --- |
| `${WEB_PORT:-8080}` trong `ports` | Compose, **trước khi tạo container** | Chọn cổng host |
| Tệp `.env` bên cạnh Compose | Compose dùng làm một nguồn giá trị nội suy theo quy tắc ưu tiên | Không mặc định đưa mọi biến trong `.env` vào container |
| Khóa `environment:` trong service | Compose chuyển các giá trị đã xác định vào môi trường của container | Chỉ có tác dụng với phần mềm thực sự đọc biến đó |
| Khóa `env_file:` | Compose đọc tệp môi trường và truyền giá trị vào container | Phục vụ cấu hình tiến trình bên trong container |

**Nginx không tự đổi cổng đang lắng nghe chỉ vì có biến `WEB_PORT`.** Ở ví dụ này biến chỉ được Compose dùng để đổi cổng **host**; Nginx vẫn lắng nghe cổng `80` trong container.

Tệp `.env` không phải kho secrets an toàn: không lưu và commit mật khẩu thật, token hay khóa truy cập vào ví dụ thực tế. Bài học hiện tại không cần secrets; trong stack nhiều service hãy dùng cơ chế cấp secrets và quản lý quyền truy cập phù hợp. Khi kiểm tra cấu hình bằng `docker compose config`, cẩn thận với dữ liệu có thể được in ra sau khi nội suy.

## 8. Tùy chọn: thêm healthcheck đơn giản

Một container ở trạng thái **running** chỉ cho biết tiến trình chính còn chạy; nó chưa khẳng định trang web phản hồi HTTP. Compose có thể khai báo **healthcheck** để Docker kiểm tra tình trạng ứng dụng.

Nếu dùng image `nginx:stable-alpine`, có thể thêm dưới service `web`:

```yaml
    healthcheck:
      test: ["CMD-SHELL", "wget -q -O /dev/null http://127.0.0.1/ || exit 1"]
      interval: 10s
      timeout: 3s
      retries: 3
      start_period: 5s
```

Đây là đoạn **bổ sung bên trong service `web`**, đặt cùng cấp thụt dòng với `image`, `ports` và `volumes`. Nó dùng tiện ích `wget` của image nền Alpine để thử HTTP từ **bên trong container**, nên truy cập `127.0.0.1:80` tại đó, không phải cổng host `8080` hoặc `8081`.

Các trường:

- `test`: lệnh kiểm tra; trả mã thoát `0` khi thành công, khác `0` khi lỗi.
- `interval`: khoảng cách thông thường giữa các lần kiểm tra.
- `timeout`: giới hạn thời gian mỗi lần kiểm tra.
- `retries`: số lần kiểm tra lỗi liên tiếp trước khi đánh dấu unhealthy.
- `start_period`: khoảng thời gian ưu tiên để dịch vụ khởi động, chưa tính các lần thất bại vào ngưỡng unhealthy theo cách thông thường.

Chạy lại `docker compose up -d` rồi xem `docker compose ps` để quan sát trạng thái health. Nếu thay sang image tối giản không có `wget`, phép kiểm tra trên sẽ lỗi ngay cả khi Nginx vẫn hoạt động; hãy chọn lệnh healthcheck phù hợp công cụ có trong image. **Healthcheck không tự khởi động lại ứng dụng** và cũng không thay thế theo dõi lỗi ở tầng HTTP từ bên ngoài.

## 9. Mẫu compose.yaml sau các bước mở rộng

Nếu đã thực hiện cả phần bind mount, nội suy cổng và healthcheck, tệp cuối cùng sẽ là:

```yaml
name: hello-compose

services:
  web:
    image: nginx:stable-alpine
    ports:
      - "127.0.0.1:${WEB_PORT:-8080}:80"
    volumes:
      - ./site:/usr/share/nginx/html:ro
    healthcheck:
      test: ["CMD-SHELL", "wget -q -O /dev/null http://127.0.0.1/ || exit 1"]
      interval: 10s
      timeout: 3s
      retries: 3
      start_period: 5s
```

Kèm hai tệp: `site/index.html` và `.env` (nếu muốn chọn cổng khác mặc định). Đây vẫn là **một project, một service, một container** ở mức triển khai mặc định. Compose tự cung cấp network mặc định; chưa cần khai báo `networks:` hoặc `volumes:` cấp cao nhất cho bài tập này.

Với nhu cầu **kiểm thử tích hợp có thể tái tạo**, hãy hiểu giới hạn của image tag: `nginx:stable-alpine` có thể trỏ đến bản image mới trong tương lai. Trong môi trường CI hoặc production cần lặp lại chính xác, có thể khóa image bằng digest hoặc phiên bản phù hợp, lưu cấu hình trên hệ thống quản lý mã nguồn và tránh phụ thuộc vào file không được theo dõi. Bind mount nội dung trang từ host cũng khiến kết quả phụ thuộc vào thư mục `site`; đảm bảo chia sẻ đầy đủ thư mục này.

## 10. Xử lý sự cố thường gặp

| Triệu chứng | Khả năng nguyên nhân | Cách xử lý |
| --- | --- | --- |
| `no configuration file provided` | Đang chạy lệnh ngoài thư mục có `compose.yaml` | Chuyển vào đúng thư mục hoặc dùng `docker compose -f path/to/compose.yaml ...` |
| `services must be a mapping` hoặc lỗi YAML | Sai thụt dòng, cấu trúc `services` không phải mapping | Đối chiếu mẫu đúng và chạy `docker compose config --quiet` |
| Không kết nối được Docker daemon | Docker chưa khởi động hoặc tài khoản không có quyền truy cập | Mở Docker Desktop / kiểm tra daemon và cấu hình quyền |
| `bind: address already in use` | Cổng `8080` trên host bị tiến trình khác sử dụng | Dừng tiến trình chiếm cổng hoặc đổi cổng host sang `8081` |
| Không tải được image | Mạng, registry, proxy hoặc tên image/tag không hợp lệ | Kiểm tra kết nối mạng, tag, quyền truy cập registry rồi thử lại |
| Trình duyệt không mở được trang | Container chưa chạy hoặc sai cổng được công bố | Xem `docker compose ps`, `logs web` và cấu hình `ports` sau nội suy |
| Trang trả `403` hoặc không thấy HTML tùy chỉnh | Bind mount vào thư mục `site` rỗng, thiếu `index.html` hoặc file bị chặn quyền đọc | Kiểm tra đường dẫn, file thực tế và quyền truy cập |
| Thay `ports` rồi `restart` nhưng cổng cũ vẫn hiện | `restart` không tạo container từ cấu hình mới | Chạy `docker compose up -d` |
| Container báo `unhealthy` dù tiến trình đang chạy | Lệnh healthcheck lỗi, HTTP chưa sẵn sàng hoặc thiếu `wget` trong image | Kiểm tra lệnh healthcheck, log container và công cụ bên trong image |

Khi gặp lỗi, hãy kiểm tra theo trình tự sau thay vì đoán:

```bash
docker compose config
docker compose ps
docker compose logs --tail=50 web
docker compose images
```

- Nếu `config` lỗi: sửa tệp YAML hoặc biến nội suy.
- Nếu `ps` không có container: chạy `up -d` và xem thông báo lỗi.
- Nếu container thoát hoặc web trả lỗi: đọc `logs web`.
- Nếu container chạy nhưng không truy cập được: kiểm tra ánh xạ cổng thực tế trong `ps`, URL, cổng host và firewall/môi trường mạng.

## 11. Tự kiểm tra kiến thức

**Câu 1.** Trong cấu hình `"127.0.0.1:8080:80"`, số `8080` và `80` ứng với đâu?

<details>
<summary>Đáp án</summary>

`8080` là cổng trên loopback của máy host; `80` là cổng Nginx đang lắng nghe bên trong container. Thay cổng host không nhất thiết thay cổng container.
</details>

**Câu 2.** Chỉ lưu `compose.yaml` có làm container tự khởi chạy không?

<details>
<summary>Đáp án</summary>

Không. Tệp chỉ là bản khai báo. Chạy `docker compose up -d` để Compose tạo hoặc cập nhật tài nguyên và chạy service.
</details>

**Câu 3.** Thay `ports` rồi chạy `docker compose restart web` đã đủ chưa?

<details>
<summary>Đáp án</summary>

Chưa. `restart` chỉ khởi động lại container hiện có. Hãy chạy `docker compose up -d` để áp dụng cấu hình cần tạo lại container.
</details>

**Câu 4.** Vì sao sửa `site/index.html` có thể thấy kết quả sau khi tải lại trang mà không cần build image?

<details>
<summary>Đáp án</summary>

Vì `./site` được bind mount vào thư mục Nginx phục vụ file tĩnh. Container đọc file từ thư mục host thông qua mount; bản image gốc không bị sửa.
</details>

**Câu 5.** Tệp `.env` có tự đưa mọi biến của nó vào môi trường container không?

<details>
<summary>Đáp án</summary>

Không. `.env` là một nguồn cho Compose nội suy biểu thức trong cấu hình. Nếu muốn truyền biến vào container, cần khai báo `environment` hoặc `env_file` phù hợp.
</details>

## 12. Ghi nhớ và bước tiếp theo

1. **`compose.yaml` là nguồn khai báo**: có thể lưu, so sánh phiên bản và dùng chung giữa các thành viên.
2. **`services.web` mô tả cách chạy**; image là mẫu, container là thực thể được tạo khi chạy `up`.
3. **`ports` nối host với container**; ánh xạ cổng host không đồng nghĩa với cổng Nginx lắng nghe bên trong.
4. **`config → up → ps/logs → down`** là chu trình ngắn nhất để xác minh và vận hành bài Compose đầu tiên.
5. **Bind mount, nội suy biến và healthcheck** là những bước mở rộng độc lập, giúp thực hành sát với nhu cầu phát triển và kiểm thử.

Khi đã hiểu một service, bạn có thể thêm service thứ hai (ví dụ API hoặc PostgreSQL), dùng tên service trên network chung để kết nối, khai báo named volume cho dữ liệu bền vững, xác định `depends_on` kết hợp healthcheck và đưa secrets ra khỏi các giá trị hard-code. Những phần đó mở rộng cùng mô hình cấu hình bạn vừa tạo, thay vì thay đổi cách Compose hoạt động.
