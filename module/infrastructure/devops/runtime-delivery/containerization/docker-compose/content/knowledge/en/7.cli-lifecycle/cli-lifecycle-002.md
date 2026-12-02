# Phân biệt stop, restart, down và rm theo tài nguyên bị tác động

Trong chương **Vòng đời và lệnh CLI** của module **DEVOPS_DOCKER_COMPOSE**, một câu hỏi vận hành thường gặp là: *“Tôi chỉ muốn dừng ứng dụng một lúc, khởi động lại để xử lý lỗi, hay xóa các container để dựng môi trường sạch — nên dùng lệnh nào?”* Chọn sai lệnh có thể làm gián đoạn cả stack, gây nhầm lẫn khi thay đổi cấu hình hoặc làm mất dữ liệu thử nghiệm.

Bài học tập trung vào **`docker compose stop`, `restart`, `down` và `rm`** theo đúng loại tài nguyên chúng tác động: container, network, named volume, anonymous volume và image. Các ví dụ hướng tới stack phát triển/kiểm thử tích hợp có service, biến môi trường, healthcheck và dữ liệu bền vững; đồng thời chỉ ra hệ quả khi sử dụng secrets và thay đổi cấu hình.

## 1. Nhìn nhanh: bốn lệnh có mục đích khác nhau

- **`docker compose stop`**: dừng container đang chạy của service được chọn; **giữ nguyên container** để có thể bật lại bằng `start`.
- **`docker compose restart`**: dừng rồi khởi động lại container của service; **không tạo lại container để áp dụng thay đổi Compose**.
- **`docker compose down`**: dừng và **xóa container cùng các network do Compose quản lý** cho stack; mặc định giữ named volume và image.
- **`docker compose rm`**: **xóa các container service đã dừng**, thường dùng cho một hoặc vài service, trong khi giữ network/project còn lại; mặc định không xóa volume.

Một cách hình dung vòng đời:

```mermaid
flowchart LR
    A["Container đang chạy"] -->|"docker compose stop"| B["Container đã dừng"]
    B -->|"docker compose start"| A
    A -->|"docker compose restart"| A
    B -->|"docker compose rm"| C["Không còn container"]
    A -->|"docker compose down"| D["Không còn container + network của project"]
    B -->|"docker compose down"| D
    C -->|"docker compose up -d"| E["Container mới"]
    D -->|"docker compose up -d"| E
```

Sơ đồ chỉ mô tả trạng thái **container và network**. Volume và image có vòng đời riêng; `down` mặc định **không xóa named volume**.

## 2. Ma trận tài nguyên bị tác động

Bảng dưới đây giả định: chạy với cùng project và cùng file `compose.yaml`, không có cờ xóa volume/image, container của service đang tồn tại, network do Compose tạo và named volume được khai báo trong file.

| Tài nguyên/hành vi | `stop` | `restart` | `down` | `rm` |
|---|---|---|---|---|
| Tiến trình trong container | Dừng | Dừng rồi chạy lại | Dừng | Chỉ xóa container **đã dừng** theo mặc định; dùng `-s` nếu cần dừng trước |
| Đối tượng container hiện có | **Giữ** ở trạng thái stopped | **Giữ** container, khởi động lại | **Xóa** container của stack | **Xóa** container service được chọn |
| Container ID | Giữ nguyên | Giữ nguyên khi restart thông thường | Không còn; `up` sau đó tạo container mới | Không còn với container được xóa |
| Network do Compose tạo | Giữ | Giữ | **Xóa** network được quản lý, nếu không còn endpoint cản trở | Giữ |
| Named volume | Giữ | Giữ | **Giữ mặc định** | **Giữ mặc định** |
| Anonymous volume gắn với container | Giữ cùng container | Giữ cùng container | Không xóa mặc định, nhưng lần `up` sau **không tự gắn lại** volume vô danh cũ | Giữ mặc định; `rm -v` có thể xóa anonymous volume gắn với container |
| Image | Giữ | Giữ | Giữ mặc định | Giữ |
| Cấu hình/biến môi trường mới sửa | Không áp dụng cho container cũ | **Không áp dụng** cho container cũ | Lần `up` sau đọc lại cấu hình để tạo container | Lần `up` sau tạo container mới theo cấu hình hiện tại |
| Phạm vi thường dùng | Có thể chỉ rõ từng service | Có thể chỉ rõ từng service | Dọn stack/project | Có thể chỉ rõ từng service |

**Cần nhớ về “giữ dữ liệu”:** Dữ liệu ở **named volume** tồn tại độc lập với container; dữ liệu chỉ ghi trong **writable layer** của container có thể mất khi container bị xóa (`down` hoặc `rm`). **Bind mount** trỏ tới file/thư mục trên host không bị các lệnh này tự xóa khỏi host. Vì vậy, một service “có volume” vẫn có thể mất những dữ liệu được ghi *ngoài* đường dẫn mount.

### Trường hợp có cờ bổ sung

| Lệnh/cờ | Tác động bổ sung quan trọng |
|---|---|
| `docker compose down --volumes` (hoặc `-v`) | Xóa **named volume khai báo trong `volumes:`** của project và anonymous volume gắn với container bị xóa; có nguy cơ mất dữ liệu. |
| `docker compose rm --volumes` (hoặc `-v`) | Xóa **anonymous volume gắn với container được rm**; không mặc định xóa named volume của project. |
| `docker compose rm --stop` (hoặc `-s`) | Dừng container đang chạy trước khi xóa. |
| `docker compose rm --force` (hoặc `-f`) | Bỏ bước hỏi xác nhận khi xóa; **không đồng nghĩa** với tự động dừng container. |
| `docker compose down --rmi local` | Ngoài container/network, xóa image không có tag tùy chỉnh theo chính sách của tùy chọn `local`. |
| `docker compose down --rmi all` | Xóa image được service sử dụng; cần tải/build lại khi chạy sau. |
| `docker compose down --remove-orphans` | Xóa thêm container của cùng project mà service không còn trong cấu hình đang xét. |

Volume hoặc network được khai báo `external: true` là tài nguyên bên ngoài project: **Compose không xóa chúng bằng `down --volumes`**. Dù vậy, dữ liệu ứng dụng vẫn phải có kế hoạch backup và quyền truy cập phù hợp.

## 3. Stack mẫu: Nginx và Redis có dữ liệu bền vững

Để kiểm nghiệm từng lệnh, tạo thư mục riêng, chẳng hạn `lifecycle-lab`, với file `compose.yaml`:

```yaml
name: lifecycle-lab

services:
  web:
    image: nginx:stable-alpine
    ports:
      - "127.0.0.1:8096:80"

  cache:
    image: redis:7-alpine
    command: ["redis-server", "--appendonly", "yes"]
    volumes:
      - cache_data:/data
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 5s
      timeout: 3s
      retries: 10

volumes:
  cache_data:
```

Các đặc điểm quan trọng:

- `web` công bố Nginx ở `http://localhost:8096`, chỉ trên loopback host.
- `cache` là Redis, không publish cổng ra host; container `web` và `cache` có thể phân giải tên service trong **default network** do Compose tạo. Nginx trong ví dụ chỉ minh họa một service độc lập, **không tự dùng Redis**.
- `command: ["redis-server", "--appendonly", "yes"]` bật cơ chế ghi nhật ký AOF của Redis để lưu dữ liệu vào `/data`.
- `cache_data` là **named volume**, cho phép Redis tái sử dụng dữ liệu sau khi xóa/tạo lại container.
- `healthcheck` gọi `redis-cli ping`; kết quả healthy là tín hiệu Redis phản hồi, **không đảm bảo toàn bộ luồng nghiệp vụ đã sẵn sàng**.

Mở terminal tại đúng thư mục chứa `compose.yaml` rồi chạy:

```bash
docker compose version
docker compose config --quiet
docker compose up -d
docker compose ps --all
```

Nếu cấu hình hợp lệ và image tải được, `web` và `cache` sẽ chạy. Để tạo một giá trị cần giữ qua các lần dừng/xóa container:

```bash
docker compose exec cache redis-cli SET lesson:marker retained
docker compose exec cache redis-cli GET lesson:marker
```

Kết quả kỳ vọng của `GET` là `"retained"`. Lệnh Redis được chạy bên trong container `cache`. Đối với các bước tiếp theo, **không dùng `down -v`** khi còn muốn giữ dữ liệu này.

## 4. docker compose stop: dừng nhưng giữ container

### Cú pháp

```bash
docker compose stop
docker compose stop web
```

Không truyền tên service thì Compose dừng các service của project trong phạm vi lệnh. Truyền `web` để chỉ dừng Nginx; Redis tiếp tục chạy.

Thực hành:

```bash
docker compose stop web
docker compose ps --all
docker compose start web
docker compose ps
```

Sau `stop web`, container `web` chuyển sang stopped/exited; cổng 8096 không còn được Nginx phục vụ. **Container vẫn tồn tại**, nên `start web` có thể chạy lại nó, giữ cấu hình được tạo lúc trước.

#### Điều gì còn tồn tại sau stop?

- Container và cấu hình hiện tại của nó: **còn**.
- Network Compose và các endpoint liên quan: tài nguyên network **còn**; không cần tạo lại cả stack.
- Named volume `cache_data`: **còn**.
- Image Nginx/Redis: **còn**.
- File Compose, file `.env`, file secret nguồn và thư mục bind mount trên host: không bị Compose xóa.

`stop` gửi yêu cầu kết thúc tiến trình theo cơ chế dừng container; Docker dành một khoảng chờ trước khi buộc kết thúc nếu tiến trình không thoát. Với database hoặc worker có công việc đang chạy, cần tính đến khả năng dừng chưa kịp flush dữ liệu hoặc hoàn tất job. Có thể cấu hình thời gian chờ phù hợp qua `stop_grace_period` của service và tùy chọn timeout hỗ trợ trên CLI.

**Trường hợp nên dùng:** tạm ngừng một thành phần để chẩn đoán hoặc tiết kiệm tài nguyên mà dự định mở lại nguyên container cũ.

## 5. docker compose restart: khởi động lại container hiện có

### Cú pháp

```bash
docker compose restart
docker compose restart cache
```

`restart` dừng và khởi động lại tiến trình container. Trạng thái container được làm mới, nhưng **không có bước thay container theo cấu hình Compose mới**. Đây là khác biệt quan trọng với `docker compose up -d`.

Thử với Redis:

```bash
docker compose ps -q cache
docker compose restart cache
docker compose ps -q cache
docker compose exec cache redis-cli GET lesson:marker
```

Hai lần `docker compose ps -q cache` thường trả về **cùng container ID**, vì thao tác chỉ restart container hiện có. Giá trị `lesson:marker` vẫn được giữ.

### Vì sao restart không áp dụng thay đổi environment?

Giả sử ban đầu service được tạo với `environment: MODE=development`, sau đó bạn đổi file Compose thành `MODE=testing`. Chạy:

```bash
docker compose restart
```

sẽ **không làm mới** environment của container đã tạo. Docker khởi động lại container với cấu hình container cũ. Để Compose so khớp và tái tạo service khi cần, hãy dùng:

```bash
docker compose config --quiet
docker compose up -d
```

Tương tự, nếu sửa `ports`, mount, image hoặc command, **`restart` không phải lệnh áp dụng cấu hình mới**. `docker compose up -d` có thể tái tạo container khi phát hiện thay đổi; `--force-recreate` là tùy chọn khi cần cưỡng bức tạo lại dù không phát hiện khác biệt.

### Restart không tương đương với restart policy

- **`docker compose restart`** là một thao tác CLI bạn chủ động gọi.
- **`restart: unless-stopped`**, `on-failure`… trong cấu hình service là **chính sách restart của Docker Engine** trong các điều kiện tương ứng.

Chính sách restart không thay thế điều kiện healthcheck, giám sát nghiệp vụ hoặc cơ chế retry khi dependency mất kết nối.

**Trường hợp nên dùng:** tiến trình cần khởi động lại để phục hồi tạm thời hoặc nạp lại dữ liệu mà ứng dụng tự đọc lúc startup, và **không** cần đổi cấu hình container.

## 6. docker compose down: tháo cả stack và network

### Cú pháp

```bash
docker compose down
```

`down` dừng rồi **xóa container của service trong project** và **xóa các network do Compose tạo cho project** (nếu có thể xóa). Named volume được giữ theo mặc định; image cũng được giữ. Không nên đồng nhất `down` với “xóa sạch mọi thứ”.

Thực hành bảo toàn dữ liệu:

```bash
docker compose down
docker compose ps --all
docker volume ls
docker compose up -d
docker compose exec cache redis-cli GET lesson:marker
```

Sau `down`, `docker compose ps --all` không còn liệt kê hai container đã xóa. `docker volume ls` vẫn có named volume của project, thường mang tên tương tự `lifecycle-lab_cache_data`. Khi chạy lại `up -d`, Compose tạo container và network mới, đồng thời tái sử dụng volume; giá trị Redis vẫn là `"retained"`.

**Điểm cần lưu ý khi có network ngoài project:** `down` không xóa network khai báo `external: true`. Nếu một network do Compose quản lý còn container từ bên ngoài đang kết nối, Docker có thể không xóa được network cho đến khi endpoint liên quan được tháo gỡ.

### Cờ --volumes thay đổi đáng kể kết quả

```bash
docker compose down --volumes
```

Cờ này yêu cầu xóa **named volume được khai báo** ở mục `volumes:` và **anonymous volume gắn với container**. Với ví dụ này, `cache_data` bị xóa, nên Redis không còn dữ liệu `lesson:marker` khi tạo volume mới.

Vì thế, **chỉ chạy `down --volumes` khi đã chấp nhận xóa dữ liệu**, chẳng hạn muốn đặt lại môi trường thử nghiệm từ đầu. Với database, volume cần thiết có thể chứa dữ liệu, log transaction, migration và trạng thái kiểm thử tích hợp.

### Cờ --remove-orphans

Nếu từng xóa hoặc đổi tên service trong `compose.yaml` mà container của service cũ vẫn thuộc cùng project, có thể xuất hiện **orphan container**. Khi đã xác minh không còn cần service đó, dùng:

```bash
docker compose down --remove-orphans
```

`down` thông thường tập trung vào các service hiện còn trong cấu hình; `--remove-orphans` mở rộng phạm vi tới container thuộc project nhưng service không còn được khai báo. Hãy kiểm tra chính xác project name và các file `-f`/profile trước khi dọn.

**Trường hợp nên dùng:** kết thúc một stack dev/test, cần tháo container và network để dựng lại. Nếu cần giữ dữ liệu, không thêm `--volumes`.

## 7. docker compose rm: xóa container đã dừng có chọn lọc

### Cú pháp và điều kiện

```bash
docker compose rm web
docker compose rm -f web
docker compose rm -s -f web
```

- **`rm web`**: xóa container **đã dừng** của service `web`; có thể hỏi xác nhận.
- **`rm -f web`**: bỏ câu hỏi xác nhận. `-f` trong lệnh này là `--force` về xác nhận, **không phải** tự dừng container.
- **`rm -s -f web`**: yêu cầu **dừng nếu cần** trước khi xóa và bỏ bước xác nhận.

`rm` không xóa network Compose theo cách `down` làm; không xóa image và **giữ named volume** theo mặc định. Khi chỉ muốn thay container của một service, `rm` là lựa chọn có phạm vi hẹp hơn `down`.

Thực hành an toàn:

```bash
docker compose stop web
docker compose rm -f web
docker compose ps --all
docker compose up -d web
docker compose ps --all
```

Trong quá trình này `cache` vẫn có thể chạy và sử dụng `cache_data`. Sau `rm web`, container `web` không còn, nhưng default network vẫn được duy trì; `up -d web` tạo container mới cho service `web`.

### rm -v có xóa dữ liệu của cache_data không?

`docker compose rm -v` chỉ yêu cầu dọn **anonymous volume gắn với container bị xóa**. Named volume được khai báo `cache_data` trong ví dụ **không bị xóa chỉ vì `rm -v`**. Tuy vậy, dữ liệu đặt trong writable layer của container bị xóa sẽ mất; vì thế vẫn cần biết chính xác ứng dụng ghi dữ liệu ở đâu.

**Trường hợp nên dùng:** xóa container đã dừng của một service, giải quyết container cũ không còn cần thiết, hoặc chuẩn bị cho lần `up` tạo container mới mà không tháo toàn bộ project.

## 8. Khi nào dùng up, start, stop, restart, down hay rm?

Dù trọng tâm là bốn lệnh, hai lệnh `up` và `start` giúp hiểu toàn bộ vòng đời:

| Bạn muốn | Lệnh thường phù hợp | Vì sao? |
|---|---|---|
| Tạm dừng tất cả service, giữ nguyên container | `docker compose stop` | Sau đó có thể `start` lại. |
| Tạm dừng riêng web, giữ cache chạy | `docker compose stop web` | Chỉ tác động service được chọn. |
| Chạy lại container đã stop mà giữ cấu hình cũ | `docker compose start` | Khởi động các container đã tạo, không tạo mới. |
| Khởi động lại tiến trình để thử xử lý lỗi | `docker compose restart cache` | Restart trong cùng container, không đọc lại cấu hình để tái tạo. |
| Áp dụng image/ports/environment đã sửa trong Compose | `docker compose up -d` | Đối chiếu và tái tạo container khi cần. |
| Xóa một container service đã dừng để tạo lại sau | `docker compose rm -f web` | Không tháo network hoặc service khác. |
| Dừng và gỡ toàn bộ stack dev/test, vẫn giữ dữ liệu named volume | `docker compose down` | Xóa container/network được quản lý, giữ volume mặc định. |
| Reset stack **và dữ liệu** có thể bỏ | `docker compose down --volumes` | Xóa cả volume trong phạm vi được quản lý. |

Thực tế, một **restart lỗi** có thể chỉ là cách chữa triệu chứng. Nếu service không healthy, cần dùng `docker compose logs`, `docker compose ps --all`, kiểm tra biến môi trường, quyền trên volume, thứ tự phụ thuộc và lỗi ứng dụng thay vì gọi `restart` liên tục.

## 9. Hệ quả thực tế đối với environment, healthcheck, secrets và CI

### 9.1. Biến môi trường và secrets

Nếu file `.env` hoặc khai báo `environment` đổi sau khi container được tạo, `stop`/`start`/`restart` sẽ không nạp lại phần cấu hình container đó. `up -d` mới có cơ hội thay thế container để áp dụng thay đổi. Với secret dạng file trong Compose, hành vi cập nhật nội dung phụ thuộc cách mount và cách ứng dụng đọc file; **không giả định `restart` sẽ cập nhật mọi secret**, cần kiểm tra cơ chế secret và quy trình xoay vòng phù hợp.

`down` hoặc `rm` không xóa file `.env` hoặc file secret nguồn trên host; nhưng container mới được tạo sau đó có thể nhận cấu hình/secret khác. Tránh ghi mật khẩu vào log, command line và output chia sẻ trong quá trình kiểm thử.

### 9.2. Healthcheck và phụ thuộc service

`restart` chỉ tác động container mục tiêu. Nếu web phụ thuộc vào database/cache, **restart database không tự đảm bảo web vẫn giữ được phiên kết nối**. Ứng dụng cần retry/backoff. Healthcheck giúp đánh giá tình trạng container; tuy nhiên, trạng thái `healthy` không chứng minh toàn bộ chức năng nghiệp vụ hoạt động tốt.

Khi `down` rồi `up`, các container được tạo mới và có thể được gán địa chỉ IP khác trong network Compose. Service khác nên kết nối qua **tên DNS service** (ví dụ `cache`) thay vì hard-code IP container.

### 9.3. CI và kiểm thử tích hợp có thể tái tạo

Một quy trình CI thông thường:

```bash
docker compose config --quiet
docker compose up -d
docker compose ps --all
# Chạy bộ integration test của dự án tại đây.
docker compose down
```

Đối với CI thật, cần bảo đảm bước cleanup vẫn được thực thi khi test thất bại, chọn project name riêng khi nhiều job chạy đồng thời và chủ động xử lý orphan nếu cấu hình service thay đổi. Chỉ thêm `down --volumes` khi môi trường test được phép xóa dữ liệu. Nếu dùng `up -d` để kiểm thử dịch vụ có healthcheck, hãy chờ điều kiện sẵn sàng phù hợp trước khi chạy test, thay vì chỉ dựa vào việc lệnh `up` trả prompt.

## 10. Câu hỏi và bài thực hành tự kiểm tra

**Bài 1 — Nhận diện tài nguyên:** Với stack `web + cache` đã chạy, điền “giữ”, “dừng”, “xóa” vào trạng thái container, network và volume sau mỗi lệnh `stop`, `restart`, `down`, `rm`. Đối chiếu với ma trận ở mục 2.

**Bài 2 — Kiểm tra container ID:** Chạy `docker compose ps -q cache`, `docker compose restart cache` và `docker compose ps -q cache` lần nữa. Vì sao container ID thường không đổi? Sau đó so với `docker compose down`, `docker compose up -d` và kiểm tra ID mới.

**Bài 3 — Bảo toàn dữ liệu:** Ghi Redis key `lesson:marker`; kiểm tra nó sau `stop/start`, `restart` và `down/up`. Giải thích vai trò của `cache_data` và lý do không thử `down --volumes` khi còn muốn giữ key.

**Bài 4 — Xóa chọn lọc:** Chạy `docker compose stop web`, `docker compose rm -f web` rồi `docker compose up -d web`. Kiểm tra `cache` vẫn chạy và dữ liệu Redis không đổi. Cách này khác gì với `down`?

**Bài 5 — Đổi cổng không có hiệu lực:** Đổi cổng host của `web` trong `compose.yaml` từ `8096` sang `8097`. Chạy `docker compose restart web` rồi quan sát cổng; tiếp tục chạy `docker compose up -d web`. Giải thích vì sao lệnh sau mới áp dụng thay đổi. Kiểm tra bằng `docker compose ps` và truy cập địa chỉ loopback tương ứng.

Sau bài thực hành, để giữ lại dữ liệu mà không duy trì các container:

```bash
docker compose down
```

Chỉ khi chắc chắn muốn xóa hoàn toàn dữ liệu của ví dụ mới dùng `docker compose down --volumes`.

## 11. Ghi nhớ

- **`stop`** dừng container, giữ container, network, volume và image.
- **`restart`** khởi động lại container hiện có; **không áp dụng** image, port hoặc environment mới sửa trong Compose.
- **`down`** dừng và xóa container/network do Compose quản lý; **giữ named volume mặc định**, nhưng **`down --volumes` có thể xóa dữ liệu**.
- **`rm`** xóa container service đã dừng có chọn lọc; `-s` dừng trước, `-f` bỏ xác nhận, `-v` liên quan anonymous volume.
- **`up -d`** là lựa chọn để đối chiếu cấu hình và tạo/tái tạo container khi cần. Luôn phân biệt dữ liệu trong writable layer, named/anonymous volume, bind mount và tài nguyên external trước khi xóa bất kỳ container nào.
