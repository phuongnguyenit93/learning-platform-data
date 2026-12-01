# Dừng ứng dụng và phân biệt giữ lại container với gỡ bỏ tài nguyên

## Mục tiêu bài học

Trong chương **Ứng dụng Compose đầu tiên** của module **DEVOPS_DOCKER_COMPOSE**, bạn đã biết Docker Compose mô tả và vận hành ứng dụng nhiều container thông qua các service, network, volume và cấu hình môi trường. Khi cần kết thúc buổi thực hành, bảo trì service hoặc làm sạch môi trường kiểm thử, bước tiếp theo là chọn **đúng cách dừng ứng dụng**.

Sau bài này, bạn có thể:

- Phân biệt `docker compose stop`, `start`, `up`, `down` và `down -v`.
- Giải thích container, network, volume, image và dữ liệu sẽ ra sao sau mỗi lệnh.
- Dừng rồi khởi động lại một stack **không mất container cũ**, hoặc gỡ stack để tạo lại từ cấu hình.
- Tự kiểm chứng dữ liệu Redis còn hay mất khi dừng, gỡ container và xóa volume.
- Chọn lệnh phù hợp khi phát triển ứng dụng hoặc dọn môi trường kiểm thử tích hợp.

**Ý chính:** *Dừng tiến trình container* khác với *xóa container*; *xóa container* lại khác với *xóa dữ liệu trong volume*. Ba hành động không có cùng hậu quả.

## 1. Nhìn vào các tài nguyên Compose tạo ra

Giả sử `compose.yaml` mô tả hai service `web` và `cache`, một network mặc định và một named volume dành cho Redis. Khi chạy:

~~~bash
docker compose up -d
~~~

Compose có thể tạo và khởi động các tài nguyên:

| Tài nguyên | Vai trò | Nếu dừng container thì còn không? |
| --- | --- | --- |
| **Container** | Một thực thể được tạo từ image để chạy từng service; có trạng thái `running`, `exited`... | **Có**, chuyển sang trạng thái dừng |
| **Network của project** | Cho các service liên lạc với nhau bằng tên service | **Có** |
| **Named volume** | Lưu dữ liệu bên ngoài lớp ghi của container, ví dụ dữ liệu Redis ở `/data` | **Có** |
| **Image** | Mẫu để tạo container, ví dụ `redis:7-alpine` | **Có** |
| **Bind mount** | Đường dẫn hoặc file trên máy host được gắn vào container | **Có**, file gốc trên host vẫn tồn tại |
| **Lớp ghi của container** | Những thay đổi file chỉ tồn tại trong container, không nằm trong volume/bind mount | **Có nếu giữ container; mất khi xóa container** |

Compose xác định tập tài nguyên cần quản lý dựa vào *project*. Project name có thể đặt bằng trường `name:` trong YAML, tùy chọn `-p` hoặc `COMPOSE_PROJECT_NAME`; nếu không đặt, Compose suy từ ngữ cảnh thư mục. Vì vậy phải chạy lệnh trong **đúng project** để tránh thấy “mất” volume hoặc container do vô tình dùng tên project khác.

### Sơ đồ vòng đời

~~~mermaid
flowchart TD
    A["docker compose up -d<br/>Container đang chạy"] -->|"docker compose stop"| B["Container dừng<br/>Container / network / volume còn"]
    B -->|"docker compose start"| A
    A -->|"docker compose down"| C["Đã xóa container và network<br/>Named volume còn"]
    B -->|"docker compose down"| C
    C -->|"docker compose up -d"| A
    A -->|"docker compose down -v"| D["Đã xóa container, network<br/>và volume do Compose quản lý"]
    B -->|"docker compose down -v"| D
    D -->|"docker compose up -d"| E["Container và volume mới<br/>Dữ liệu cũ trong volume đã mất"]
~~~

Sơ đồ thể hiện trường hợp **volume do Compose tạo và không khai báo `external: true`**. Volume ngoài, bind mount và image có quy tắc riêng được giải thích ở phần sau.

## 2. `docker compose stop`: dừng service nhưng giữ container

~~~bash
docker compose stop
~~~

Lệnh dừng các container service đang chạy của project, **không xóa** container đó. Compose vẫn giữ tài nguyên liên quan để có thể khởi động lại:

- Container ở trạng thái `exited`, với cấu hình và lớp ghi hiện có được giữ lại.
- Network do project tạo vẫn còn.
- Named/anonymous volume và dữ liệu trong chúng vẫn còn.
- Image vẫn còn trên máy.
- Tiến trình ứng dụng ngừng chạy; cổng TCP trên host do container đang lắng nghe được giải phóng.

Ví dụ sau khi `up -d`:

~~~bash
docker compose stop
docker compose ps -a
docker compose start
docker compose ps
~~~

`docker compose ps -a` cho phép nhìn thấy container đã dừng. `docker compose start` khởi động **chính những container đã tồn tại**, không tạo container mới. Nó phù hợp khi muốn nghỉ buổi thực hành rồi tiếp tục với cấu hình/container như cũ.

Bạn có thể thao tác một service mà không dừng cả stack:

~~~bash
docker compose stop web
docker compose start web
~~~

Các service còn lại có thể vẫn chạy. Tuy nhiên, nếu chúng phụ thuộc vào `web`, ứng dụng tổng thể có thể tạm thời không hoạt động đúng; cần chú ý `depends_on`, healthcheck và logic kết nối lại của ứng dụng.

**Giới hạn quan trọng:** `docker compose start` không tạo container chưa có, cũng không tự áp dụng thay đổi mới trong `compose.yaml`, image hoặc biến môi trường của container. Nếu cấu hình đã đổi, thường dùng `docker compose up -d` để Compose đối chiếu cấu hình và tạo lại container khi cần.

### Dừng êm và thời gian chờ

Thông thường, Docker yêu cầu tiến trình chính trong container dừng êm trước khi cưỡng bức kết thúc nếu vượt thời gian chờ. Bạn có thể đặt thời gian chờ khi thực thi:

~~~bash
docker compose stop --timeout 30
~~~

Hoặc cấu hình `stop_grace_period: 30s` cho service trong YAML khi ứng dụng cần thời gian đóng kết nối/ghi dữ liệu. Với database, worker xử lý hàng đợi hoặc các service đang ghi file, việc dừng êm giúp giảm nguy cơ thao tác dở dang.

## 3. `docker compose down`: dừng và gỡ container/network

~~~bash
docker compose down
~~~

Khác với `stop`, `down` **dừng rồi xóa container service** của project và những network không phải external do Compose quản lý, bao gồm network mặc định.

Theo mặc định, `down` **không xóa**:

- Named volume khai báo trong phần `volumes:` của Compose file.
- Anonymous volume, dù volume ẩn danh cũ **không được tự động gắn lại** vào container mới khi `up`.
- Volume và network được khai báo `external: true`.
- Dữ liệu/file trong bind mount trên host.
- Image đã tải hoặc build, trừ khi chọn thêm tùy chọn xóa image.

Hệ quả là sau `down`, `docker compose start` **không thể khởi động lại stack cũ**, vì container đã bị gỡ. Muốn chạy tiếp phải tạo lại container:

~~~bash
docker compose down
docker compose up -d
~~~

Với named volume giữ nguyên, các container mới có thể gắn lại volume cũ và tiếp tục dùng dữ liệu. Ngược lại, mọi file đã ghi **chỉ vào lớp ghi của container** mà không lưu trong volume/bind mount sẽ mất khi container bị xóa.

> **Phân biệt về log:** `docker compose logs` đọc log của container hiện có. Khi `down` xóa container, không còn container cũ để tra cứu log qua lệnh này; nếu cần điều tra sự cố, hãy lưu log quan trọng hoặc chuyển log đến hệ thống thu thập tập trung trước khi gỡ stack.

## 4. `docker compose down -v`: gỡ cả dữ liệu volume thuộc project

~~~bash
docker compose down --volumes
# Viết ngắn:
docker compose down -v
~~~

`-v` yêu cầu Compose xóa thêm:

1. **Named volume** được khai báo trong phần `volumes:` của Compose file và do project quản lý.
2. **Anonymous volume** gắn với những container bị gỡ.

Điều này thường **xóa vĩnh viễn dữ liệu ứng dụng trong các volume đó**: database, cache lưu bền vững, file tải lên... Sau đó `up -d` sẽ tạo volume mới, với dữ liệu ban đầu của image hoặc ứng dụng.

Những thứ `down -v` **không tự xóa** gồm: volume `external: true` (Compose không sở hữu), thư mục bind mount trên host và image (trừ khi có tùy chọn `--rmi`). Nếu một volume còn được container khác sử dụng, Docker cũng có thể từ chối xóa nó.

**Không dùng `down -v` như bước dọn dẹp mặc định** ở stack có dữ liệu quan trọng. Hãy kiểm tra file Compose, tên project, volume được gắn và bản sao lưu trước khi chạy. Trong môi trường kiểm thử tích hợp cần dữ liệu sạch mỗi lượt, `down -v` có thể là lựa chọn đúng nếu dữ liệu kiểm thử có thể tạo lại.

## 5. Bảng đối chiếu các lệnh

Bảng sau giả sử stack đã được tạo bằng `up`, có network mặc định và một named volume `cache_data` do Compose quản lý, không phải external.

| Sau khi thực thi | `stop` | `down` | `down -v` |
| --- | --- | --- | --- |
| Tiến trình service đang chạy | Dừng | Dừng | Dừng |
| Container service còn tồn tại | **Có**, trạng thái dừng | **Không** | **Không** |
| Lớp ghi của container | **Giữ** | **Mất** | **Mất** |
| Network mặc định của project | **Giữ** | **Gỡ** | **Gỡ** |
| Named volume `cache_data` | **Giữ** | **Giữ** | **Xóa** |
| Dữ liệu trong named volume | **Giữ** | **Giữ** | **Mất** |
| Anonymous volume | **Giữ và có thể dùng lại với container cũ** | **Thường còn, nhưng không tự gắn lại khi tạo container mới** | **Xóa volume gắn với container bị gỡ** |
| Dữ liệu bind mount trên host | **Giữ** | **Giữ** | **Giữ** |
| Image | **Giữ** | **Giữ** | **Giữ** |
| Lệnh đưa app chạy lại | `docker compose start` | `docker compose up -d` | `docker compose up -d`, dữ liệu volume đã reset |

Một số lệnh liên quan dễ nhầm:

| Lệnh | Dùng khi nào? | Khác biệt chính |
| --- | --- | --- |
| `docker compose up -d` | Tạo và chạy stack hoặc áp dụng cấu hình mới | Có thể tạo lại container khi cấu hình/image thay đổi |
| `docker compose start` | Chạy lại container đã được tạo nhưng đang dừng | Không tạo container mới |
| `docker compose stop` | Tạm dừng hoạt động, muốn giữ container | Không xóa tài nguyên |
| `docker compose restart` | Khởi động lại container hiện có | Không tự áp dụng chỉnh sửa Compose file |
| `docker compose down` | Gỡ stack, giữ dữ liệu named volume để dựng lại | Xóa container/network của project |
| `docker compose down -v` | Reset stack và dữ liệu volume do project quản lý | Có thể gây mất dữ liệu |
| `docker compose rm` | Xóa **container service đã dừng** | Không tương đương `down`: network project vẫn có thể còn; `rm -v` tác động anonymous volume |
| `docker compose pause` / `unpause` | Tạm đóng băng/tiếp tục tiến trình | Khác `stop`; container vẫn tồn tại dưới trạng thái paused |

## 6. Thực hành: quan sát dữ liệu Redis qua ba cách kết thúc

Bài thực hành dưới đây sử dụng ứng dụng hai container, gồm **Nginx** làm `web` và **Redis** làm `cache`. Cấu hình có network mặc định, named volume, port mapping và healthcheck. Redis bật AOF để lưu dữ liệu xuống `/data`; nhờ đó có thể quan sát rõ sự khác biệt giữa giữ và xóa volume.

**Điều kiện:** Docker Engine/Desktop đang chạy, terminal gọi được `docker compose version`, kết nối Internet để tải image lần đầu và cổng host 8088 chưa bị chiếm. Dùng thư mục thực hành riêng, tránh nhầm với project khác.

### Bước 1: Tạo `compose.yaml`

~~~yaml
name: compose-stop-lab

services:
  web:
    image: nginx:alpine
    ports:
      - "8088:80"

  cache:
    image: redis:7-alpine
    command: ["redis-server", "--appendonly", "yes"]
    volumes:
      - cache_data:/data
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 5s
      timeout: 3s
      retries: 5
    stop_grace_period: 30s

volumes:
  cache_data:
~~~

Tại sao có `cache_data:/data`? Vì Redis ghi tệp AOF vào `/data`, named volume `cache_data` cho phép dữ liệu tồn tại độc lập với vòng đời container. Compose mặc định cũng tạo network cho project; trong network đó, các service có thể kết nối nhau qua hostname `web` hoặc `cache` nếu ứng dụng được cấu hình dùng đến.

Các lệnh dưới đây chạy **trong cùng thư mục chứa `compose.yaml`**. Trên máy đã có project mang tên `compose-stop-lab`, hãy đổi trường `name:` thành tên riêng trước khi bắt đầu.

### Bước 2: Khởi động stack và ghi dữ liệu

~~~bash
docker compose config --quiet
docker compose up -d
docker compose ps
docker compose exec cache redis-cli PING
docker compose exec cache redis-cli SET lesson_state "du-lieu-can-giu"
docker compose exec cache redis-cli GET lesson_state
~~~

Kết quả kỳ vọng: `PING` trả `PONG`, `SET` trả `OK`, `GET` trả `"du-lieu-can-giu"` (cách hiển thị dấu nháy tùy bản `redis-cli`). Khi truy cập `http://localhost:8088`, Nginx hiển thị trang mặc định.

Dùng các lệnh sau để xem container và tài nguyên thuộc project, không nhầm với project khác trên cùng Docker Engine:

~~~bash
docker compose ps -a
docker network ls --filter label=com.docker.compose.project=compose-stop-lab
docker volume ls --filter label=com.docker.compose.project=compose-stop-lab
~~~

### Bước 3: `stop` rồi `start` — giữ nguyên container

~~~bash
docker compose stop
docker compose ps -a
docker compose start
docker compose ps
docker compose exec cache redis-cli GET lesson_state
~~~

Quan sát:

- Ngay sau `stop`, container còn trong `ps -a` nhưng không chạy; service không còn phục vụ request.
- `start` khởi động các container cũ.
- `GET lesson_state` vẫn trả `"du-lieu-can-giu"`, vì container và volume còn nguyên.

Thử dừng riêng frontend và khởi động lại:

~~~bash
docker compose stop web
docker compose ps -a
docker compose start web
~~~

Redis vẫn có thể chạy khi `web` bị dừng. Đây là ví dụ vì sao thao tác theo service đôi khi thích hợp hơn dừng toàn bộ ứng dụng.

### Bước 4: `down` rồi `up` — container mới, dữ liệu còn

~~~bash
docker compose down
docker compose ps -a
docker network ls --filter label=com.docker.compose.project=compose-stop-lab
docker volume ls --filter label=com.docker.compose.project=compose-stop-lab
~~~

Lúc này `docker compose ps -a` không còn liệt kê container của project; network mặc định của project đã bị gỡ. **Named volume vẫn có thể được liệt kê**.

Khởi động lại và truy vấn:

~~~bash
docker compose up -d
docker compose exec cache redis-cli GET lesson_state
~~~

Kết quả kỳ vọng vẫn là `"du-lieu-can-giu"`. Compose tạo container/network mới nhưng gắn lại named volume `cache_data` vốn được giữ lại sau `down`.

Nếu ở bước này bạn chỉ chạy `docker compose start` ngay sau `down`, lệnh không thể tạo stack vì container cũ đã bị gỡ. Đó là tình huống phân biệt rõ `start` với `up`.

### Bước 5: `down -v` rồi `up` — dữ liệu bị xóa

**Chỉ thực hiện với project `compose-stop-lab` ở trên và dữ liệu thử nghiệm có thể xóa.**

~~~bash
docker compose down -v
docker volume ls --filter label=com.docker.compose.project=compose-stop-lab
docker compose up -d
docker compose exec cache redis-cli GET lesson_state
~~~

Kết quả kỳ vọng: khóa `lesson_state` **không còn** (Redis thông thường in `(nil)`). Lý do: `down -v` đã xóa named volume cũ; `up` sau đó tạo volume mới rỗng.

Dọn sạch các tài nguyên vừa tạo sau khi kết thúc buổi thực hành:

~~~bash
docker compose down -v
~~~

**Điểm cần ghi nhớ từ thí nghiệm:** việc dữ liệu Redis có tồn tại sau `down` không phải do Redis “nhớ” container cũ, mà do **named volume được giữ lại và gắn vào container mới**.

## 7. Chọn lệnh theo tình huống thực tế

| Nhu cầu | Lệnh thường dùng | Lý do |
| --- | --- | --- |
| Nghỉ buổi học, muốn chạy tiếp cùng container | `docker compose stop` → `start` | Giữ container, lớp ghi và volume |
| Dừng tạm một service để kiểm tra | `docker compose stop web` → `start web` | Các service khác không bắt buộc phải dừng |
| Sửa YAML/image rồi áp dụng lại stack | `docker compose up -d` | Kiểm tra thay đổi và tạo lại container khi cần |
| Hạ stack dev để giải phóng container/network, giữ database | `docker compose down` | Named volume còn để dựng lại |
| Xóa dữ liệu bài test, dựng môi trường sạch từ đầu | `docker compose down -v` → `up -d` | Reset named/anonymous volume do Compose quản lý |
| Chỉ muốn xóa container đã dừng, giữ network project | `docker compose rm` | Xóa container bị dừng mà không teardown toàn bộ project |
| Muốn dọn cả image của stack | Xem xét `docker compose down --rmi ...` | **Không phải** hành vi mặc định của `down`; cần đánh giá image có dùng nơi khác hay không |

Trong môi trường tích hợp, các service thường có **phụ thuộc, biến môi trường, secrets và dữ liệu bền vững**. Việc dùng `down -v` trên stack có PostgreSQL/MySQL/Redis hoặc ứng dụng lưu tệp có thể làm mất trạng thái không thể tái tạo. Luôn phân biệt dữ liệu kiểm thử có thể sinh lại với dữ liệu cần giữ, và bảo đảm dữ liệu cần giữ được lưu trong named volume/bind mount đã kiểm soát, kèm sao lưu phù hợp.

## 8. Những nhầm lẫn và sự cố thường gặp

### “Đã `stop` mà sao `docker ps` không thấy container?”

`docker ps` mặc định chỉ hiển thị container đang chạy. Kiểm tra container đã dừng bằng:

~~~bash
docker compose ps -a
docker ps -a
~~~

Lệnh đầu xem trong project Compose; lệnh thứ hai xem trên Docker Engine. Sau `down`, container bị xóa nên không còn xuất hiện ở cả hai danh sách.

### “Chạy `start` sau `down` nhưng ứng dụng không lên”

`start` chỉ khởi động container **đã tồn tại**. Sau `down`, cần:

~~~bash
docker compose up -d
~~~

### “Đã `down` mà `docker volume ls` vẫn có volume?”

Đó là hành vi mặc định: `down` giữ named volume và không chủ động xóa anonymous volume. Nếu muốn xóa **dữ liệu thử nghiệm có thể bỏ**, có thể dùng `down -v` trong lúc stack còn được quản lý bằng đúng project và file Compose. Không chạy lệnh xóa volume bừa bãi với môi trường có dữ liệu thật.

### “`down -v` mà thư mục dữ liệu trên host vẫn còn?”

Nếu Compose dùng bind mount như `./db-data:/var/lib/postgresql/data`, đó là **thư mục host**, không phải Docker named volume. `down -v` không xóa thư mục host. Tương tự, volume khai báo `external: true` không do Compose sở hữu nên không bị xóa bởi `down -v`.

### “`stop` xong sửa `compose.yaml` rồi `start`, vì sao cấu hình chưa đổi?”

`start` dùng container cũ. Hãy dùng:

~~~bash
docker compose config
docker compose up -d
~~~

Compose sẽ đánh giá lại cấu hình và có thể tạo lại container. Với service có dữ liệu quan trọng, bảo đảm volume gắn đúng chỗ trước khi cho phép tạo lại.

### “`down` rồi `up` nhưng dữ liệu cũ biến mất dù chưa dùng `-v`?”

Những khả năng cần kiểm tra:

1. Ứng dụng ghi dữ liệu vào lớp ghi container, **không** vào volume/bind mount.
2. Dữ liệu nằm trong anonymous volume, nên container mới **không tự gắn lại** volume cũ.
3. Tên project hoặc tên volume đã đổi, khiến container mới dùng một named volume khác.
4. Đường mount thay đổi; ứng dụng ghi sang đường dẫn khác.
5. Ứng dụng tự khởi tạo/xóa dữ liệu do cấu hình startup, không trực tiếp do `down`.

Kiểm tra YAML, `docker compose config`, `docker volume ls` và log startup trước khi kết luận Docker đã xóa volume.

### “Dừng ứng dụng bằng Ctrl+C có giống `down` không?”

Khi chạy **attached mode**:

~~~bash
docker compose up
~~~

Nhấn Ctrl+C làm Compose dừng các container đang chạy trong phiên attached; hành vi cơ bản giống **dừng** chứ không phải gỡ container và xóa volume. Với `docker compose up -d`, lệnh thoát sau khi khởi động và container tiếp tục chạy dưới nền, nên đóng terminal không tương đương `down`.

## 9. Tự kiểm tra kiến thức

1. Sau `docker compose stop`, cần dùng lệnh nào để chạy lại **chính container cũ**? **Đáp án:** `docker compose start`.
2. Muốn gỡ container và network nhưng giữ database trong named volume, chọn lệnh nào? **Đáp án:** `docker compose down`.
3. Muốn reset dữ liệu thử nghiệm trong named volume và tạo lại từ đầu, chọn lệnh nào? **Đáp án:** `docker compose down -v`, sau đó `docker compose up -d`.
4. `docker compose down` có xóa image `redis:7-alpine` không? **Đáp án:** Không theo mặc định; chỉ xóa image khi có thêm tùy chọn phù hợp, như `--rmi`.
5. Vì sao `down` giữ anonymous volume nhưng `up` lại có thể không thấy dữ liệu cũ? **Đáp án:** Anonymous volume không có tên ổn định để Compose tự gắn lại vào container được tạo mới.

**Quy tắc chọn lệnh:** muốn **tạm nghỉ và dùng tiếp container cũ**, chọn `stop/start`; muốn **gỡ stack rồi dựng lại, vẫn giữ dữ liệu bền vững**, chọn `down/up`; chỉ khi thật sự muốn **xóa dữ liệu volume do Compose quản lý**, mới dùng `down -v`.

## Tài liệu tham khảo

- Docker Docs — [`docker compose stop`](https://docs.docker.com/reference/cli/docker/compose/stop/) và [`docker compose start`](https://docs.docker.com/reference/cli/docker/compose/start/): dừng/khởi động container hiện có.
- Docker Docs — [`docker compose down`](https://docs.docker.com/reference/cli/docker/compose/down/): các tài nguyên bị xóa theo mặc định, `-v`, `--rmi`, external volume/network.
- Docker Docs — [`docker compose up`](https://docs.docker.com/reference/cli/docker/compose/up/): tạo, khởi động và tạo lại container khi cấu hình thay đổi.
- Docker Docs — [`docker compose rm`](https://docs.docker.com/reference/cli/docker/compose/rm/): xóa container đã dừng và quy tắc với anonymous volume.
- Docker Docs — [Compose FAQ](https://docs.docker.com/compose/support-and-feedback/faq/): phân biệt `up`, `run`, `start`.
- Docker Docs — [Compose Quickstart](https://docs.docker.com/compose/gettingstarted/): ví dụ dữ liệu Redis tồn tại sau `down` và được reset bằng `down -v`.
