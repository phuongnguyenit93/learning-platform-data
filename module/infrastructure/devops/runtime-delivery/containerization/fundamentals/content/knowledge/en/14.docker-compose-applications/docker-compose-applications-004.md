# Chạy, dừng, tạo lại và xóa stack với các lệnh Compose

> **Chương:** Chạy ứng dụng nhiều container bằng Docker Compose

Trong module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**, người học tìm hiểu cách container đóng gói và cô lập ứng dụng thông qua image, layers, runtime, namespaces và cgroups; đồng thời thực hành xây dựng, phân phối và chạy image, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai. Một ứng dụng thường gồm nhiều thành phần như web server, API, worker, database và cache. Docker Compose giúp mô tả các thành phần đó trong một cấu hình thống nhất và quản lý vòng đời của chúng theo một project.

Vận hành một stack Compose không chỉ là chạy `docker compose up`. Người triển khai cần biết kiểm tra cấu hình, tải hoặc build image, khởi chạy service, theo dõi log, dừng và tiếp tục container, tạo lại khi cấu hình thay đổi, mở rộng số replica và xóa tài nguyên khi kết thúc môi trường. Đặc biệt, cần hiểu rõ lệnh nào giữ lại container, lệnh nào xóa container và lệnh nào có thể xóa volume chứa dữ liệu.

## 1. Stack Compose và project

Docker Compose đọc một hoặc nhiều file cấu hình, thường là `compose.yaml` hoặc `docker-compose.yml`, rồi quản lý các service được mô tả trong đó. Một service có thể tạo một hoặc nhiều container. Compose cũng quản lý network và volume được khai báo cho project.

Ví dụ cấu trúc:

```text
orders-platform/
├── compose.yaml
├── compose.override.yaml
├── .env
├── api/
│   └── Dockerfile
└── worker/
    └── Dockerfile
```

File Compose có thể mô tả API và worker:

```yaml
services:
  api:
    build: ./api
    ports:
      - "8080:8080"
    depends_on:
      - db

  worker:
    build: ./worker
    depends_on:
      - db

  db:
    image: postgres:16
    environment:
      POSTGRES_DB: orders
      POSTGRES_USER: orders_app
      POSTGRES_PASSWORD: change-me
    volumes:
      - db-data:/var/lib/postgresql/data

volumes:
  db-data:
```

Đây là ví dụ minh họa cấu trúc. Trong môi trường thật, password cần được cấp qua secret phù hợp; không lưu mật khẩu production trực tiếp trong file Compose hoặc repository.

Compose nhóm tài nguyên theo **project name**. Các container, network và volume do Compose tạo thường mang tên dựa trên project và resource name. Nhờ đó, hai project có thể dùng cùng tên service như `api` hoặc `db` mà vẫn được tách biệt nếu project name khác nhau.

Project name có thể được xác định bằng:

- Tùy chọn `-p` hoặc `--project-name`.
- Biến môi trường `COMPOSE_PROJECT_NAME`.
- Trường `name` trong Compose file ở các phiên bản hỗ trợ.
- Tên thư mục project theo quy tắc mặc định của Compose.

Khi thao tác với stack, cần dùng nhất quán project name và các file cấu hình. Nếu chạy `up` với project name này nhưng chạy `down` với project name khác, lệnh có thể tác động đến một nhóm tài nguyên khác hoặc không tìm thấy stack cần quản lý.

## 2. Chọn Compose file và project trước khi chạy lệnh

Nếu thư mục hiện tại chứa `compose.yaml`, Compose thường tự tìm file đó. Có thể chỉ định file tường minh bằng `-f`:

```bash
docker compose -f compose.yaml config
docker compose -f compose.yaml up -d
```

Có thể kết hợp nhiều file. Compose hợp nhất các file theo thứ tự chỉ định; file sau bổ sung hoặc ghi đè cấu hình theo quy tắc merge:

```bash
docker compose \
  -f compose.yaml \
  -f compose.production.yaml \
  config
```

File override có thể thay image tag, environment, port hoặc resource limit cho môi trường cụ thể. Khi dùng nhiều file, hãy chạy các lệnh vận hành với cùng danh sách `-f` theo cùng thứ tự để bảo đảm chúng thao tác trên cùng cấu hình hiệu lực.

Đặt project name rõ ràng:

```bash
docker compose -p orders-staging -f compose.yaml up -d
```

Dùng cùng project name khi xem trạng thái hoặc dừng stack:

```bash
docker compose -p orders-staging -f compose.yaml ps
docker compose -p orders-staging -f compose.yaml stop
```

Trong CI/CD, nên đặt project name theo môi trường hoặc theo một định danh triển khai đã được quy ước. Tránh để nhiều pipeline cùng thao tác vào một project name nếu chúng có thể chạy đồng thời.

## 3. Kiểm tra cấu hình trước khi thay đổi stack

Trước khi chạy, xác nhận Compose file hợp lệ và các giá trị nội suy đã được cung cấp:

```bash
docker compose config
```

Lệnh này hiển thị cấu hình sau khi Compose đã hợp nhất file và nội suy biến. Để chỉ kiểm tra tính hợp lệ mà không cần in toàn bộ cấu hình, các phiên bản Compose hỗ trợ có thể dùng:

```bash
docker compose config -q
```

Cần cẩn thận khi chia sẻ output `docker compose config`: giá trị biến được nội suy có thể chứa endpoint nội bộ hoặc thông tin nhạy cảm. Không đưa output có secret vào ticket, log CI công khai hoặc chat không được phép.

Kiểm tra các service Compose nhận diện:

```bash
docker compose config --services
```

Kiểm tra project đang chọn:

```bash
docker compose ls
```

`docker compose ls` liệt kê các Compose project mà Docker CLI nhận diện. Nếu có nhiều môi trường, dùng project name rõ ràng để tránh thao tác nhầm.

## 4. Tải image và build service

Một service có thể dùng image đã có trên registry hoặc được build từ Dockerfile.

### 4.1. Pull image trước khi chạy

Tải image được khai báo trong Compose file:

```bash
docker compose pull
```

Chỉ tải image của một service:

```bash
docker compose pull api
```

`pull` tải image nhưng không tạo hoặc khởi chạy container. Lệnh hữu ích khi muốn chuẩn bị image trước một đợt triển khai hoặc kiểm tra khả năng truy cập registry.

Nếu file dùng tag thay đổi như `latest`, nội dung image có thể thay đổi giữa các lần pull. Với triển khai cần khả năng tái lập, nên dùng tag version rõ ràng hoặc digest theo chính sách phát hành.

### 4.2. Build image từ Compose

Build các service có trường `build`:

```bash
docker compose build
```

Build một service:

```bash
docker compose build api
```

Có thể yêu cầu build lại mà không dùng cache:

```bash
docker compose build --no-cache api
```

`--no-cache` làm build lại các bước mà không tái sử dụng build cache thông thường; nó không tự xóa cache của builder. Chỉ dùng khi cần kiểm tra build sạch hoặc khi cache gây vấn đề.

### 4.3. Build và khởi chạy cùng lúc

Lệnh:

```bash
docker compose up -d --build
```

yêu cầu Compose build các service có cấu hình build rồi tạo hoặc cập nhật container và chạy chúng ở chế độ nền. Đây là lựa chọn thường dùng trong môi trường phát triển và triển khai đơn giản.

Nếu service dùng `image` nhưng không có `build`, Compose cần image tương ứng đã có hoặc có thể pull theo cấu hình và tùy chọn đang dùng. Có thể tải image trước bằng `docker compose pull`, sau đó mới chạy `up`.

## 5. Khởi chạy stack bằng docker compose up

`up` là lệnh chính để tạo và khởi chạy các service:

```bash
docker compose up
```

Ở chế độ foreground, Compose gắn với output của các container để hiển thị log. Nhấn Ctrl+C sẽ yêu cầu các container dừng theo quy trình stop của Compose; lệnh kết thúc sau khi quá trình dừng hoàn tất.

Để chạy stack ở chế độ nền:

```bash
docker compose up -d
```

Tùy chọn `-d` hoặc `--detach` trả quyền điều khiển terminal sau khi các container được tạo và khởi chạy. Có thể xem log riêng bằng `docker compose logs`.

Khởi chạy một service và các dependency được Compose quản lý:

```bash
docker compose up -d api
```

Mặc định, Compose có thể khởi chạy các service mà service được chọn phụ thuộc vào thông qua `depends_on`. Nếu muốn chỉ thao tác service mà không khởi chạy dependency, có thể dùng `--no-deps` khi hiểu rõ các dependency đã sẵn sàng.

### 5.1. Compose quyết định tạo lại container khi nào?

Khi chạy `up`, Compose so sánh cấu hình service và image với container hiện tại. Nếu phát hiện thay đổi cần áp dụng, Compose có thể dừng và tạo lại container liên quan. Các volume được mount vẫn được giữ theo cấu hình, nên dữ liệu nằm trong volume thường tồn tại qua lần recreate.

Ví dụ thay đổi:

- Image tag hoặc image ID.
- Environment.
- Port mapping.
- Volume mount.
- Network hoặc một số thuộc tính service.
- Cấu hình command hoặc entrypoint.

`up` không đơn giản là khởi động lại mọi container. Nó có thể giữ container không thay đổi và tạo lại container bị ảnh hưởng.

### 5.2. Không tạo lại container đang tồn tại

Tùy chọn `--no-recreate` yêu cầu Compose không tạo lại container đã tồn tại, ngay cả khi cấu hình service hoặc image có thay đổi:

```bash
docker compose up -d --no-recreate
```

Tùy chọn này hữu ích khi cần khởi chạy service còn thiếu nhưng muốn giữ nguyên các container hiện có. Tuy nhiên, cấu hình mới có thể chưa được áp dụng vào những container đang tồn tại.

### 5.3. Buộc tạo lại container

Dùng `--force-recreate` khi cần thay container hiện tại:

```bash
docker compose up -d --force-recreate
```

Có thể áp dụng cho một service:

```bash
docker compose up -d --force-recreate api
```

Compose dừng và tạo lại container theo cấu hình hiện tại. Dữ liệu trong volume được giữ nếu volume vẫn được mount như cũ. Dữ liệu chỉ nằm trong writable layer của container có thể mất khi container bị xóa và tạo mới.

Nếu cần thay anonymous volume cùng container, xem xét `--renew-anon-volumes` (`-V`). Không dùng tùy chọn này khi chưa hiểu ứng dụng đang lưu dữ liệu ở đâu.

### 5.4. Loại bỏ container mồ côi

Khi một service bị xóa khỏi Compose file, container cũ có thể vẫn còn trong project. Dùng:

```bash
docker compose up -d --remove-orphans
```

Compose sẽ loại bỏ các container thuộc project nhưng không còn được khai báo trong cấu hình hiện tại. Trước khi dùng ở môi trường có nhiều file override hoặc profile, xác nhận cấu hình render đúng để tránh xóa service mà bạn vẫn cần.

## 6. Theo dõi trạng thái sau khi khởi chạy

Xem trạng thái các service:

```bash
docker compose ps
```

Xem cả container đã dừng:

```bash
docker compose ps --all
```

Xem log của toàn project:

```bash
docker compose logs
```

Theo dõi log liên tục:

```bash
docker compose logs -f
```

Chỉ xem log của API, giới hạn số dòng:

```bash
docker compose logs --tail=100 -f api
```

Xem các tiến trình bên trong container:

```bash
docker compose top
```

Mở shell hoặc chạy lệnh trong container đang chạy:

```bash
docker compose exec api sh
```

Nếu image không có shell, dùng executable có sẵn trong image hoặc lệnh chẩn đoán mà ứng dụng hỗ trợ. `exec` yêu cầu container đang chạy; nếu container đã dừng, cần điều tra log và trạng thái trước.

Để xem port đã publish:

```bash
docker compose port api 8080
```

Các lệnh quan sát giúp xác nhận service đã tạo, process còn chạy, log có lỗi và port được công bố như mong đợi.

## 7. Dừng stack mà vẫn giữ container

Dùng `stop` để dừng service nhưng giữ lại container:

```bash
docker compose stop
```

Dừng một service:

```bash
docker compose stop worker
```

Dừng với thời gian chờ cụ thể:

```bash
docker compose stop --timeout 30
```

Compose gửi stop signal đến tiến trình trong container và chờ trong thời gian cho phép. Nếu tiến trình chưa thoát, runtime có thể cưỡng bức kết thúc theo cơ chế stop timeout.

Container sau khi stop vẫn tồn tại. Có thể xem bằng `docker compose ps --all` và khởi chạy lại bằng `docker compose start`.

`stop` phù hợp khi cần tạm ngừng ứng dụng, bảo trì hoặc giữ nguyên container để tiếp tục sau đó. Nó không xóa container, network hay volume.

## 8. Khởi động lại container đã dừng

Dùng `start` để khởi chạy các container đã tồn tại nhưng đang dừng:

```bash
docker compose start
```

Khởi chạy một service:

```bash
docker compose start api
```

`start` không tạo container mới và không áp dụng các thay đổi mới trong Compose file. Nếu vừa sửa environment, image, port hoặc volume trong file, hãy dùng `docker compose up -d` để Compose đánh giá và áp dụng cấu hình.

### 8.1. Phân biệt start và up

| Lệnh | Mục đích | Tạo container mới? | Áp dụng thay đổi cấu hình? |
|---|---|---:|---:|
| `docker compose start` | Khởi động container đã tồn tại và đang dừng | Không | Không |
| `docker compose up -d` | Tạo và khởi chạy stack theo cấu hình | Có khi cần | Có, bằng cách recreate service bị ảnh hưởng |
| `docker compose restart` | Restart container hiện tại | Không | Không |
| `docker compose stop` | Dừng nhưng giữ container | Không | Không |

Nếu container chưa từng được tạo hoặc đã bị xóa, `start` không thể tạo lại nó. Dùng `up` để tạo container từ cấu hình.

## 9. Restart service và giới hạn của lệnh restart

Dùng:

```bash
docker compose restart
```

Hoặc restart một service:

```bash
docker compose restart api
```

Có thể đặt timeout:

```bash
docker compose restart --timeout 30 api
```

`restart` dừng rồi khởi động lại container hiện tại. Nó không đọc lại và áp dụng thay đổi trong Compose file như một lần recreate. Ví dụ, nếu sửa `environment` trong `compose.yaml`, chạy `restart` không làm container nhận environment mới. Dùng `docker compose up -d` để áp dụng thay đổi cấu hình.

Restart có ích khi cần khởi động lại process sau một sự cố tạm thời hoặc sau thao tác quản trị bên trong container. Không dùng restart như một cách thay thế cho quy trình triển khai phiên bản image mới.

## 10. Dừng cưỡng bức bằng kill

`docker compose kill` gửi signal trực tiếp đến container:

```bash
docker compose kill api
```

Mặc định, lệnh thường gửi `SIGKILL`. Có thể chỉ định signal khác:

```bash
docker compose kill --signal SIGTERM api
```

Đây là thao tác mạnh, đặc biệt khi dùng SIGKILL vì ứng dụng không có cơ hội xử lý graceful shutdown. Ưu tiên `stop` trong vận hành bình thường để ứng dụng có thời gian đóng kết nối và hoàn tất công việc. Dùng `kill` khi cần gửi tín hiệu cụ thể hoặc xử lý tình huống khẩn cấp.

## 11. Tạo lại service sau khi thay đổi image hoặc cấu hình

Một quy trình cập nhật thường gồm:

1. Sửa mã nguồn hoặc cấu hình.
2. Build image mới hoặc pull image mới.
3. Kiểm tra Compose config.
4. Chạy `up -d` để Compose tạo lại container bị ảnh hưởng.
5. Kiểm tra trạng thái, log và health.
6. Xác nhận ứng dụng phục vụ đúng phiên bản.

Ví dụ build và cập nhật API:

```bash
docker compose config -q
docker compose build api
docker compose up -d api
docker compose ps
docker compose logs --tail=100 api
```

Nếu image nằm trên registry:

```bash
docker compose pull api
docker compose up -d api
```

Nếu cần chắc chắn container API được tạo lại:

```bash
docker compose up -d --force-recreate api
```

Compose có thể tạo lại service phụ thuộc nếu cấu hình hoặc dependency yêu cầu. Để tránh tác động không mong muốn, hiểu rõ `depends_on` và dùng `--no-deps` chỉ khi dependency đã được quản lý riêng và sẵn sàng.

### 11.1. Tạo container mà chưa chạy

`create` tạo container cho các service nhưng không khởi chạy:

```bash
docker compose create
```

Sau đó có thể chạy:

```bash
docker compose start
```

Cách này hữu ích trong một số quy trình chuẩn bị hoặc kiểm tra, nhưng phần lớn thao tác thông thường có thể dùng `up` để tạo và chạy trong một bước.

### 11.2. Chạy lệnh một lần với run

`run` tạo container tạm cho một service để chạy lệnh riêng:

```bash
docker compose run --rm api npm run migrate
```

Container one-off được tạo theo cấu hình service nhưng chạy command được chỉ định. `--rm` xóa container one-off sau khi lệnh kết thúc. Theo mặc định, `run` không publish các port của service để tránh xung đột; nếu cần port, có thể dùng `--service-ports`.

Không nhầm `run` với `up`: `run` dành cho tác vụ một lần như migration, import dữ liệu hoặc lệnh quản trị; `up` quản lý các service chạy lâu dài của project.

## 12. Xóa container và stack

Có nhiều mức độ xóa khác nhau. Chọn lệnh theo tài nguyên cần loại bỏ và kiểm tra tác động đến dữ liệu trước khi thực hiện.

### 12.1. Xóa container đã dừng bằng rm

`docker compose rm` xóa các container service đang dừng:

```bash
docker compose rm
```

Có thể yêu cầu xác nhận tự động:

```bash
docker compose rm -f
```

Nếu container chưa dừng, có thể dùng `-s` để stop trước khi xóa:

```bash
docker compose rm -s -f api
```

Tùy chọn `-v` yêu cầu xóa anonymous volume được gắn với container bị xóa. Đọc kỹ danh sách container và volume trước khi dùng. `rm` không xóa các named volume được khai báo trong top-level `volumes` theo mặc định.

### 12.2. Xóa stack bằng down

Dùng:

```bash
docker compose down
```

Lệnh này dừng và xóa container của project cùng các network do Compose tạo và quản lý trong project. Nó không xóa image theo mặc định và không xóa named volume theo mặc định.

Có thể xóa container mồ côi của project:

```bash
docker compose down --remove-orphans
```

Các network hoặc volume được khai báo là `external` không bị Compose xóa. Bind mount trỏ đến thư mục hoặc file trên host cũng không bị `down` xóa.

### 12.3. Xóa volume với down -v

Tùy chọn `-v` hoặc `--volumes` yêu cầu Compose xóa named volume được khai báo trong Compose file và anonymous volume gắn với container:

```bash
docker compose down --volumes
```

Đây là thao tác có thể xóa dữ liệu database, file upload hoặc dữ liệu ứng dụng. Chỉ dùng khi chủ đích loại bỏ dữ liệu của môi trường, đã xác nhận volume thuộc đúng project và có backup nếu cần.

Compose không xóa external volume. Bind mount cũng không bị xóa; dữ liệu trong thư mục host vẫn tồn tại.

Trước khi xóa, xem volume:

```bash
docker volume ls
docker compose config
```

Không suy ra rằng dữ liệu đã an toàn chỉ vì container đã bị xóa. Dữ liệu có thể nằm trong named volume, anonymous volume, bind mount hoặc storage bên ngoài.

### 12.4. Xóa image cùng stack

`down` không xóa image theo mặc định. Compose có tùy chọn `--rmi` để xóa image được dùng bởi service:

```bash
docker compose down --rmi local
```

Giá trị `local` giới hạn việc xóa các image không có custom tag theo quy tắc của Compose; `all` có phạm vi rộng hơn và có thể xóa image được service tham chiếu. Chỉ dùng khi đã xác nhận image không cần cho container hoặc project khác. Image có thể được chia sẻ bởi nhiều container/project.

## 13. Profiles và chạy một phần stack

Compose profiles cho phép nhóm service tùy chọn. Ví dụ:

```yaml
services:
  api:
    image: orders-api:2.4

  db:
    image: postgres:16

  adminer:
    image: adminer
    profiles:
      - debug
```

Chạy stack mặc định:

```bash
docker compose up -d
```

Chạy thêm service thuộc profile `debug`:

```bash
docker compose --profile debug up -d
```

Profiles hữu ích cho công cụ debug, migration UI hoặc dịch vụ chỉ dùng trong development. Trước khi chạy `down`, `up` hoặc `--remove-orphans`, hãy bảo đảm đang chọn đúng project, file và profile để tránh nhầm môi trường.

## 14. Mở rộng số lượng container của service

Nếu service phù hợp để chạy nhiều replica, có thể dùng `--scale`:

```bash
docker compose up -d --scale worker=3
```

Lệnh trên yêu cầu Compose chạy ba container cho service `worker`. Khi scale, mỗi replica cần có tên và tài nguyên riêng. Tránh khai báo `container_name` cố định cho service cần scale vì nhiều container không thể cùng dùng một tên.

Không phải service nào cũng có thể scale an toàn. Cần xem xét:

- Ứng dụng có hỗ trợ nhiều instance không?
- Các instance có dùng chung volume ghi hay không?
- Job có cơ chế khóa hoặc phân phối để tránh xử lý trùng không?
- Host port có bị xung đột giữa các replica không?
- Load balancer hoặc service discovery có phân phối traffic không?

Một service có `ports` host cố định có thể không scale được nhiều replica trên cùng host vì tất cả container tranh cùng host port. Dùng reverse proxy, load balancer hoặc cơ chế publish phù hợp để phân phối traffic.

## 15. Chu trình vận hành stack mẫu

Giả sử project có service `api`, `worker` và `db`.

### Khởi chạy lần đầu

```bash
docker compose config -q
docker compose pull
docker compose up -d
```

Nếu có service dùng `build`, có thể dùng `docker compose up -d --build` thay cho pull các image đó.

### Kiểm tra sau khi chạy

```bash
docker compose ps
docker compose logs --tail=100
docker compose top
```

Kiểm tra health status, log lỗi, port mapping và khả năng kết nối giữa các service. `depends_on` kiểm soát thứ tự tạo/khởi chạy theo cấu hình nhưng không tự bảo đảm mọi dependency đã sẵn sàng phục vụ nếu không có health condition phù hợp và ứng dụng retry kết nối.

### Tạm dừng môi trường

```bash
docker compose stop
```

Container vẫn còn và có thể được khởi động lại:

```bash
docker compose start
```

### Cập nhật API

```bash
docker compose build api
docker compose up -d api
docker compose logs --tail=100 -f api
```

Compose tạo lại container API nếu image hoặc cấu hình cần cập nhật. Xác nhận health và log trước khi kết luận triển khai thành công.

### Xóa môi trường thử nghiệm

```bash
docker compose down
```

Lệnh này xóa container và network do project quản lý, giữ lại named volume mặc định. Nếu mục tiêu là xóa cả dữ liệu thử nghiệm, kiểm tra volume và chỉ sau khi xác nhận mới dùng:

```bash
docker compose down -v
```

Không dùng `down -v` trên môi trường production nếu chưa có phê duyệt và kế hoạch bảo vệ dữ liệu.

## 16. Tác động của các lệnh đến container, network, volume và image

| Lệnh | Container | Network của project | Named volume | Image |
|---|---|---|---|---|
| `up -d` | Tạo/chạy; có thể recreate khi cần | Tạo nếu thiếu | Tạo nếu thiếu, giữ volume hiện có | Dùng image hiện tại; có thể build/pull theo tùy chọn |
| `stop` | Dừng, giữ lại | Giữ | Giữ | Giữ |
| `start` | Chạy container đã tồn tại | Giữ | Giữ | Giữ |
| `restart` | Restart container hiện tại | Giữ | Giữ | Giữ |
| `rm` | Xóa container đã dừng | Giữ | Named volume thường giữ | Giữ |
| `down` | Dừng và xóa container project | Xóa network project do Compose quản lý | Giữ mặc định | Giữ |
| `down -v` | Dừng và xóa container | Xóa network project | Xóa named/anonymous volume thuộc phạm vi lệnh | Giữ mặc định |
| `down --rmi local` | Dừng và xóa container | Xóa network project | Giữ mặc định | Xóa image local theo quy tắc tùy chọn |

Bảng mô tả hành vi thường gặp của Docker Compose. External resource, bind mount, profile, phiên bản Compose và các tùy chọn bổ sung có thể làm thay đổi phạm vi. Luôn kiểm tra cấu hình hiệu lực và tên project trước khi thực hiện thao tác xóa.

## 17. Phân biệt Compose với Docker Swarm stack

`docker compose` quản lý ứng dụng Compose trên Docker context hiện tại. Trong khi đó, `docker stack deploy`, `docker stack services` và `docker stack rm` thuộc mô hình Docker Swarm.

Ví dụ lệnh Swarm:

```bash
docker stack deploy -c compose.yaml orders
docker stack services orders
docker stack rm orders
```

Đây là các lệnh khác với `docker compose up` và `docker compose down`. Swarm triển khai service theo cluster, scheduler và desired state trên các node; Compose CLI thông thường quản lý project trên một Docker context. Không dùng lẫn lộn lệnh của hai mô hình khi chưa xác định nền tảng triển khai.

Một số thuộc tính trong Compose file có thể được hỗ trợ khác nhau giữa Compose local và Swarm stack. Trước khi chuyển file, cần kiểm tra compatibility và cách nền tảng diễn giải cấu hình.

## 18. Lỗi thường gặp khi vận hành

**Chạy `start` nhưng container không có thay đổi cấu hình mới.** `start` chỉ chạy container đã tồn tại. Dùng `up -d` để Compose áp dụng cấu hình và recreate khi cần.

**Chạy `restart` sau khi sửa env nhưng ứng dụng vẫn dùng giá trị cũ.** `restart` không tái tạo container environment. Dùng `up -d` sau khi cập nhật cấu hình.

**`up` không dùng image mới vừa build.** Kiểm tra service có trường `build` hay chỉ dùng `image`, tag đang tham chiếu và kết quả build. Dùng `docker compose build` hoặc `pull` phù hợp, rồi chạy `up`.

**Không thấy service trong `ps`.** Kiểm tra project name, file `-f`, profile và thư mục hiện tại. Dùng `docker compose ls` để xác định project đang tồn tại.

**`down` không xóa dữ liệu database.** Named volume được giữ mặc định. Xác định volume và backup trước khi quyết định xóa bằng `down -v`.

**Sau `down`, lần `up` sau không thấy dữ liệu trong anonymous volume cũ.** Anonymous volume không được bảo đảm tự gắn lại vào container mới. Dữ liệu quan trọng nên dùng named volume hoặc storage được quản lý rõ ràng.

**Không xóa được network.** Network có thể là external hoặc đang được container ngoài project sử dụng. Kiểm tra resource ownership và container đang kết nối.

**Không thể scale service.** Kiểm tra `container_name`, host port cố định, volume dùng chung và khả năng chạy nhiều instance của ứng dụng.

**Container bị xóa ngoài ý muốn khi dùng `--remove-orphans`.** Cấu hình đang dùng có thể thiếu service được khai báo ở file khác hoặc profile khác. Kiểm tra đầy đủ các file `-f` và project name trước khi chạy.

**Log bị trộn giữa nhiều môi trường.** Dùng project name riêng, chọn service cụ thể và dùng `--tail` hoặc timestamp để giới hạn log cần xem.

## 19. Checklist vận hành an toàn

Trước mỗi thao tác vòng đời stack, xác nhận:

- [ ] Đang đứng ở đúng thư mục Compose project.
- [ ] Đã chọn đúng project name bằng `-p` hoặc `COMPOSE_PROJECT_NAME`.
- [ ] Đã chỉ định đầy đủ file `-f` và đúng thứ tự merge.
- [ ] Đã kiểm tra cấu hình render bằng `docker compose config`.
- [ ] Đã xác nhận image cần pull hoặc build.
- [ ] Đã xem trạng thái service, log và health sau khi chạy.
- [ ] Hiểu khác biệt giữa `stop`, `start`, `restart`, `up` và `down`.
- [ ] Biết service nào sẽ bị recreate khi chạy `up`.
- [ ] Dữ liệu quan trọng nằm trong named volume hoặc storage bền vững.
- [ ] Đã kiểm tra external volume, bind mount và volume sẽ bị xóa.
- [ ] Không dùng `down -v` nếu chưa xác nhận chủ đích xóa dữ liệu.
- [ ] Đã kiểm tra profile và orphan trước khi dọn stack.
- [ ] Đã xác nhận lệnh đang dùng là Compose local hay Swarm.

## 20. Kết luận

Docker Compose cung cấp các lệnh riêng cho từng giai đoạn vòng đời: `up` tạo và chạy stack, `stop` dừng nhưng giữ container, `start` chạy lại container đã có, `restart` khởi động lại container hiện tại, `rm` xóa container đã dừng và `down` dừng rồi xóa container cùng network của project. Khi cấu hình hoặc image thay đổi, `up` là lệnh dùng để áp dụng thay đổi và tạo lại service cần thiết.

Cần phân biệt rõ vòng đời container với vòng đời dữ liệu. Named volume được giữ khi chạy `down` thông thường và chỉ bị xóa khi dùng tùy chọn volume tương ứng; bind mount trên host vẫn tồn tại. Trước mỗi thao tác, kiểm tra project name, Compose file, trạng thái service và phạm vi tài nguyên. Vận hành đúng các lệnh này giúp triển khai, bảo trì và thu dọn stack có thể dự đoán được mà vẫn bảo vệ dữ liệu cần giữ.

