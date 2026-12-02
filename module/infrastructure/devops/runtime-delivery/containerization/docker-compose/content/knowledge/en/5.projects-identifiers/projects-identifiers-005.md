# Nhận diện tên container, network và volume được Compose sinh

Trong chương **Project và định danh**, một kỹ năng quan trọng là nhìn từ `compose.yaml` để dự đoán các tài nguyên Docker Compose sẽ tạo, sau đó nhận diện đúng chúng trong Docker Engine. Một stack có hai service có thể tạo hai container, một network và một named volume; Compose còn gắn **label** để biết tài nguyên thuộc project, service hoặc cấu hình mạng/volume nào.

Nắm rõ cách đặt tên giúp bạn vận hành ứng dụng nhiều container, kiểm tra cấu hình và healthcheck, xử lý va chạm tên, giữ dữ liệu bền vững và dựng lại môi trường phát triển hoặc kiểm thử tích hợp. Bài này tập trung vào **tên project, tên service và quy tắc đặt tên tài nguyên**, rồi thực hành quan sát và xác nhận bằng lệnh Docker.

## 1. Tên trong YAML và tên của tài nguyên đang chạy

Xét một cấu hình Compose có project `identity-lab`, service `web` và `cache`, một volume logic `cache_data` và network mặc định. Có ít nhất ba lớp định danh cần phân biệt:

| Lớp | Ví dụ | Ai sử dụng? |
| --- | --- | --- |
| **Tên project** | `identity-lab` | Compose nhóm tài nguyên và chọn phạm vi của lệnh `up`, `ps`, `down`. |
| **Tên logic trong Compose** | Service `cache`, network `default`, volume `cache_data` | YAML và service dùng để tham chiếu, nối mạng và mount. |
| **Tên tài nguyên trong Docker Engine** | `identity-lab-cache-1`, `identity-lab_default`, `identity-lab_cache_data` | Docker CLI hiển thị khi liệt kê hoặc inspect container/network/volume. |

Cùng một tên logic `cache_data` có thể được Compose triển khai thành tên Engine khác khi đổi tên project. **Tên service** không phải là **tên container**: một service có thể có nhiều container (replicas), mỗi container mang ID riêng và có thể bị thay thế khi cấu hình thay đổi.

Quy tắc thường thấy với Docker Compose CLI v2, khi bạn **không đặt tên tùy chỉnh**:

| Tài nguyên | Quy tắc thông thường | Ví dụ với project `identity-lab` |
| --- | --- | --- |
| Container của service | `<project>-<service>-<index>` | `identity-lab-web-1`, `identity-lab-cache-1` |
| Network mặc định | `<project>_default` | `identity-lab_default` |
| Network logic đặt tên riêng, ví dụ `backend` | `<project>_<network-key>` | `identity-lab_backend` |
| Named volume, ví dụ `cache_data` | `<project>_<volume-key>` | `identity-lab_cache_data` |

Dấu nối trong tên container Compose v2 là **gạch ngang** (`-`), còn tên network và named volume mặc định dùng **gạch dưới** (`_`) để ngăn tên project với key logic. Đây là quy tắc đặt tên của công cụ, không phải khóa API bảo đảm mọi cấu hình đều như vậy. Các trường `container_name`, `name`, `external`, tùy chọn compatibility, số bản sao hoặc cách khởi chạy container một lần có thể thay đổi kết quả.

Ví dụ này dùng Compose v2. Tên container kiểu cũ từ Compose v1 thường có dấu gạch dưới (`project_service_1`); không nên suy đoán một môi trường đang dùng phiên bản nào chỉ từ một ví dụ trong tài liệu. Hãy kiểm tra bằng `docker compose version` và đọc tên thực từ `docker compose ps`.

~~~mermaid
flowchart TD
    P["Project: identity-lab"]
    P --> W["Service: web"]
    P --> C["Service: cache"]
    P --> N["Network logic: default"]
    P --> V["Volume logic: cache_data"]
    W --> CW["Container: identity-lab-web-1"]
    C --> CC["Container: identity-lab-cache-1"]
    N --> DN["Network: identity-lab_default"]
    V --> DV["Volume: identity-lab_cache_data"]
    CW -.->|Kết nối| DN
    CC -.->|Kết nối| DN
    CC -.->|Mount /data| DV
~~~

## 2. Project name được lấy từ đâu?

**Project name** là khóa định danh của một ứng dụng Compose trên một Docker Engine. Nó có ảnh hưởng trực tiếp đến tên container, network, named volume khi các tài nguyên dùng cơ chế đặt tên mặc định.

Theo thứ tự ưu tiên thường dùng của Docker Compose CLI:

1. Tùy chọn dòng lệnh `-p` hoặc `--project-name`, ví dụ `docker compose -p demo-a up -d`.
2. Biến môi trường `COMPOSE_PROJECT_NAME`.
3. Trường `name:` ở cấp gốc trong Compose file; nếu ghép nhiều file bằng `-f`, giá trị `name` có hiệu lực sau cùng theo thứ tự hợp nhất.
4. Tên thư mục project chứa Compose file (hoặc tên thư mục liên quan file đầu tiên nếu dùng `-f`); có thể điều chỉnh ngữ cảnh bằng `--project-directory`.
5. Nếu không chỉ định Compose file, tên thư mục làm việc hiện tại có thể được dùng theo cách Compose tìm cấu hình.

Ví dụ đặt tên tường minh:

~~~yaml
name: identity-lab

services:
  web:
    image: nginx:alpine
~~~

Khi chạy `docker compose up -d` với cấu hình này, tên project là `identity-lab` nếu không có `-p` hay biến môi trường ưu tiên cao hơn. Lệnh sau **ghi đè tên project cho lần gọi đó**, ngay cả khi YAML có `name`:

~~~bash
docker compose -p identity-review config
~~~

Lệnh `config` chỉ phân tích/hiển thị mô hình, không tạo container. Quan sát giá trị `name`, tên network/volume được chuẩn hóa, sau đó so với kết quả `docker compose config` không có `-p`. Với `-p identity-review`, tài nguyên mặc định khi được tạo sẽ mang tiền tố `identity-review`.

Tên project hợp lệ nên dùng chữ thường, chữ số, dấu gạch ngang hoặc gạch dưới; bắt đầu bằng chữ thường hoặc chữ số. Khi tên thư mục chứa ký tự không hợp lệ, đặt tên project rõ bằng `name` hoặc `-p`.

### Vì sao tên project ảnh hưởng đến thao tác vận hành?

Nếu hai người cùng dùng project `identity-lab` trên **cùng Docker Engine**, dù chạy ở hai thư mục khác nhau, họ có thể vô tình quản lý cùng tập tài nguyên. Ngược lại, hai project khác tên có thể chạy song song với container/network/volume riêng, trừ khi cấu hình chủ động dùng tài nguyên chung.

Ví dụ: `docker compose -p test-a up -d` và `docker compose -p test-b up -d` sẽ dự định tạo hai bộ tài nguyên đặt tên khác nhau. Tuy nhiên, **nếu cả hai cùng publish một cổng host cố định**, ví dụ `127.0.0.1:8080`, stack thứ hai có thể khởi động lỗi vì cổng đã bị chiếm. Đổi tên project không tự cấp cổng host riêng.

Khi thiết kế CI hoặc nhiều môi trường kiểm thử tích hợp, chọn project name ổn định trong từng lần chạy nhưng khác giữa các lần cần cô lập. Đồng thời quản lý cổng, volume/secret ngoài project và chính sách dọn dẹp.

## 3. Lab: dự đoán tên trước khi chạy

Bài thực hành dùng **Nginx** để có giao diện web, **Redis** làm service có dữ liệu và healthcheck. Hai service kết nối qua network mặc định; Redis lưu dữ liệu trong named volume. Không cần đưa cổng Redis ra host.

Điều kiện: Docker Engine/Docker Desktop đang chạy và Docker Compose CLI v2 đã cài. Tạo thư mục `identity-lab`, đặt tệp sau vào `compose.yaml`:

~~~yaml
name: identity-lab

services:
  web:
    image: nginx:alpine
    ports:
      - "127.0.0.1:${WEB_PORT:-8080}:80"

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
  cache_data: {}
~~~

Đọc mô hình trước:

- `name` định danh project là `identity-lab`.
- `services.web` và `services.cache` là **tên logic** của hai service.
- Không có mục `networks` hay khai báo mạng riêng trên service, nên Compose dùng network mặc định cho project.
- `cache_data` trong `volumes` cấp gốc là **named volume logic**. Container `cache` mount volume này tại `/data`.
- `WEB_PORT` là biến để nội suy cổng **host**; khi chưa đặt, dùng `8080`. Nó không đổi tên container/network/volume.
- `healthcheck` của Redis dùng lệnh `redis-cli ping`; dấu trạng thái healthy/unhealthy giúp quan sát runtime, không phải phần của tên.
- `--appendonly yes` bật AOF của Redis để dữ liệu có thể được lưu bền vững trong `/data` cho thử nghiệm.

Không có `container_name`, network `name` hay volume `name` tùy chỉnh, nên ta dự đoán:

| Loại | Tên dự đoán |
| --- | --- |
| Project | `identity-lab` |
| Container web | `identity-lab-web-1` |
| Container cache | `identity-lab-cache-1` |
| Network mặc định | `identity-lab_default` |
| Named volume | `identity-lab_cache_data` |

**Lưu ý:** các tên dự đoán dựa trên Compose v2 với cấu hình hiện tại, mỗi service một container và không có override tên project. Việc triển khai có thể bị ảnh hưởng bởi nền tảng, phiên bản CLI, tùy chọn chạy hoặc tài nguyên đã có. Các lệnh quan sát ở mục tiếp theo là nguồn xác nhận tên thật.

## 4. Chạy Compose và đối chiếu các tên thực tế

Trong thư mục chứa `compose.yaml`, chạy:

~~~bash
docker compose version
docker compose config
docker compose up -d --wait
docker compose ls
docker compose ps -a
~~~

`docker compose config` đọc và chuẩn hóa cấu hình. `docker compose up -d --wait` tạo/khởi động stack rồi đợi các service running hoặc healthy tùy healthcheck; nếu phiên bản Compose không có `--wait`, dùng `docker compose up -d` và kiểm tra `ps`/`logs`. Khi image chưa tồn tại cục bộ, Compose có thể cần tải image từ registry.

Sau khi chạy thành công, mở **http://localhost:8080** trên máy đang chạy Docker (hoặc cổng khác nếu đặt `WEB_PORT`). Nginx trả trang mặc định. Redis không cần công bố cổng `6379` ra host vì chỉ được sử dụng qua Docker network trong lab.

### Lệnh Compose: nhìn từ project

~~~bash
docker compose ls
docker compose ps -a
docker compose ps -q web
docker compose ps -q cache
docker compose logs --tail=30 cache
~~~

- `docker compose ls` liệt kê các project Compose đang được nhận diện, kèm tên và trạng thái tổng quan.
- `docker compose ps -a` hiển thị container thuộc project được chọn, gồm **NAME**, **SERVICE**, **STATUS**, **PORTS**.
- `docker compose ps -q cache` in container ID của service `cache`. ID khác tên và sẽ thay đổi nếu container bị tạo lại.
- `docker compose logs` lấy log theo service; tên `cache` là key logic trong Compose chứ không cần tên container được sinh.

Một container thường có dạng `identity-lab-cache-1`, nhưng Docker Engine cũng cấp một **ID** duy nhất tại thời điểm tạo. Đừng lưu ID hoặc địa chỉ IP nội bộ vào cấu hình ứng dụng để dùng lâu dài; chúng có thể thay đổi sau khi chạy lại `up` hoặc tạo lại container.

### Lệnh Docker: nhìn từ toàn Engine

~~~bash
docker container ls -a
docker container ls -a --filter "label=com.docker.compose.project=identity-lab"
docker network ls
docker network ls --filter "label=com.docker.compose.project=identity-lab"
docker volume ls
docker volume ls --filter "label=com.docker.compose.project=identity-lab"
~~~

Lệnh không có `--filter` sẽ thấy cả tài nguyên từ project khác trên Engine. Lệnh có bộ lọc label khoanh vùng những tài nguyên được Compose gắn nhãn của project `identity-lab`. Đây là cách hữu ích khi bạn làm việc ngoài thư mục chứa `compose.yaml`, hoặc có nhiều môi trường dùng các tên service giống nhau.

**Điểm cần nhớ:** một Docker image, chẳng hạn `redis:7-alpine`, có thể được nhiều container/project dùng chung. Tên image không mặc nhiên có tiền tố project; `docker compose down` thông thường cũng không xóa image đã tải.

## 5. Dùng label để nhận diện đúng project và service

**Label** là metadata key–value được Docker lưu cho tài nguyên. Compose gắn một số label bắt đầu bằng `com.docker.compose.` để liên kết Docker Engine resource với project và đối tượng logic.

Các label quan trọng:

| Tài nguyên | Label hay gặp | Ý nghĩa |
| --- | --- | --- |
| Container | `com.docker.compose.project` | Tên project sở hữu container. |
| Container | `com.docker.compose.service` | Tên service tương ứng trong YAML. |
| Container | `com.docker.compose.container-number` | Số thứ tự bản sao của service khi Compose quản lý. |
| Network | `com.docker.compose.project` | Project tạo network nội bộ đó. |
| Network | `com.docker.compose.network` | Tên network logic, ví dụ `default`. |
| Named volume | `com.docker.compose.project` | Project tạo named volume đó. |
| Named volume | `com.docker.compose.volume` | Tên volume logic, ví dụ `cache_data`. |

Compose còn có thể gắn các label nội bộ khác; hãy tập trung vào các label trên để đối chiếu. Label giúp tránh việc suy luận sai do tên tài nguyên đã được tùy biến.

Quan sát trực tiếp:

~~~bash
docker container inspect identity-lab-cache-1
docker network inspect identity-lab_default
docker volume inspect identity-lab_cache_data
~~~

Lệnh `inspect` trả JSON. Trong `docker container inspect`, tìm `Config.Labels`; trong `docker network inspect` và `docker volume inspect`, tìm `Labels`. Tên minh họa ở trên là tên dự đoán, vì vậy nếu `docker compose ps` cho thấy tên khác, hãy thay bằng tên/ID thực tế.

Bạn cũng có thể lọc đồng thời theo project và service:

~~~bash
docker container ls -a --filter "label=com.docker.compose.project=identity-lab" --filter "label=com.docker.compose.service=cache"
~~~

Đây là cách nhận diện chính xác hơn tìm chuỗi `cache` trong tên: các project khác cũng có thể dùng service cùng tên, và container có thể mang `container_name` khác quy tắc mặc định.

**Phạm vi label:** các volume hoặc network được khai báo `external: true` tồn tại độc lập; chúng không nhất thiết có label `com.docker.compose.project` của project đang sử dụng. Vì vậy, bộ lọc label của project chỉ thể hiện tài nguyên Compose quản lý/gắn nhãn, không bảo đảm liệt kê mọi tài nguyên bên ngoài mà service đang tham chiếu.

## 6. Container: tên, ID, service, số thứ tự và DNS

Với Compose CLI v2 thông thường:

~~~text
identity-lab-web-1
  └── project: identity-lab
  └── service: web
  └── index:   1
~~~

Chỉ số `1` là số thứ tự của container do service tạo; không biểu thị phiên bản của image. Khi tăng replicas cho service phù hợp để scale, các container thường có `-1`, `-2`, v.v. Khi dùng `docker compose run` để tạo container chạy một lệnh, quy tắc tên có thể khác container từ `up`.

**Tên service là định danh phù hợp để các container giao tiếp.** Trong network mặc định, một container khác cùng mạng có thể kết nối Redis qua hostname `cache` và cổng nội bộ `6379`. Tên `identity-lab-cache-1` là tên container ở Engine và không nên được hardcode làm endpoint ứng dụng; Compose DNS theo tên service ổn định hơn khi container thay đổi.

Kiểm tra trong container Redis:

~~~bash
docker compose exec cache redis-cli ping
docker compose exec cache redis-cli -h cache ping
~~~

Nếu Redis hoạt động bình thường, cả hai lệnh trả `PONG`. Lệnh thứ hai dùng hostname `cache` trong network, minh họa DNS theo tên service. Bạn không cần publish Redis ra host để các container cùng network liên lạc với nhau.

### Khi đặt `container_name` thủ công

Compose cho phép:

~~~yaml
services:
  web:
    image: nginx:alpine
    container_name: company-web-dev
~~~

Khi đó container được đặt tên `company-web-dev` thay vì tên `<project>-<service>-1` thông thường. Tuy nhiên:

- Tên container thủ công phải không trùng với container hiện có trên cùng Docker Engine.
- Một service có `container_name` **không thể được scale lên nhiều container** bằng Compose.
- Nó làm giảm tính linh hoạt khi chạy nhiều project cùng định nghĩa trên một Engine.

Với stack dùng trong phát triển nhóm hoặc CI, mặc định nên **để Compose tự sinh tên container**, rồi thao tác bằng `docker compose exec web ...`, `docker compose logs web` và label project/service. Chỉ đặt `container_name` khi có nhu cầu vận hành thực sự và đã chấp nhận hạn chế về tên toàn cục.

## 7. Network: tên mặc định, tên logic và ngoại lệ

Vì ví dụ không khai báo network riêng, Compose tạo một network mặc định tên `identity-lab_default`. Hai service `web` và `cache` tham gia mạng này.

~~~bash
docker network inspect identity-lab_default
docker compose ps -a
~~~

Trong kết quả network inspect, hãy tìm:

- `Name`: tên network thực tế trên Docker Engine.
- `Driver`: với Docker Engine đơn lẻ, network mặc định của Compose thường dùng driver `bridge`.
- `Labels`: xác minh `com.docker.compose.project=identity-lab` và `com.docker.compose.network=default`.
- `Containers`: các endpoint container gắn vào mạng, thường có tên, ID và địa chỉ IP nội bộ.
- `IPAM`: thông tin cấu hình/cấp phát địa chỉ mạng.

Khi muốn chủ động tạo network logic `backend`, sửa cấu hình theo dạng:

~~~yaml
services:
  web:
    image: nginx:alpine
    networks:
      - backend
  cache:
    image: redis:7-alpine
    networks:
      - backend

networks:
  backend: {}
~~~

Trong ví dụ biến thể này, Compose thường tạo network `identity-lab_backend`. Khi **mọi service đều khai báo network riêng** và không service nào dùng `default`, Compose không cần tạo network mặc định chỉ vì có project.

Hai cấu hình khác cần phân biệt:

~~~yaml
# Biến thể A: đặt tên Docker network cố định
networks:
  backend:
    name: shared-dev-backend
~~~

~~~yaml
# Biến thể B: tham chiếu Docker network đã tồn tại
networks:
  backend:
    external: true
    name: shared-dev-backend
~~~

- Với `name: shared-dev-backend`, tên network thực được dùng **nguyên văn**, không tự thêm `identity-lab_`. Compose có thể quản lý network đó như tài nguyên của project nếu không khai báo external.
- Với `external: true`, network phải **đã tồn tại**; Compose sử dụng nó, không tự tạo hoặc xóa network bên ngoài khi `down`.
- Tên cố định hoặc dùng chung không mặc nhiên cô lập giữa các project. Nếu nhiều project cùng dùng network, quyền kết nối cần được cân nhắc.

Ví dụ biến thể chỉ minh họa cơ chế định danh; muốn thực hành, hãy dùng cấu hình Compose đầy đủ và kiểm tra resource đã tồn tại trước khi gọi `up`.

## 8. Volume: tên mặc định, dữ liệu bền vững và tên ngoại lệ

Trong lab, YAML có:

~~~yaml
services:
  cache:
    volumes:
      - cache_data:/data

volumes:
  cache_data: {}
~~~

`cache_data` là **key logic** trong Compose; named volume Docker do Compose tạo có tên thông thường `identity-lab_cache_data`. Nó được mount vào `/data` trong container Redis.

~~~bash
docker volume ls --filter "label=com.docker.compose.project=identity-lab"
docker volume inspect identity-lab_cache_data
docker container inspect identity-lab-cache-1
~~~

Trong `docker volume inspect`, đọc `Name`, `Driver`, `Mountpoint` và `Labels`. Trong `docker container inspect`, tìm `Mounts` với `Type: volume`, `Name: identity-lab_cache_data` và `Destination: /data`. Hai góc nhìn xác nhận volume ở Engine thực sự đang được container sử dụng.

Với Docker Desktop, `Mountpoint` có thể nằm trong máy ảo Linux; không coi đây là đường dẫn nên chỉnh sửa bằng trình quản lý file trên host. Nếu muốn thao tác dữ liệu Redis, hãy dùng Redis CLI hoặc cách sao lưu/khôi phục phù hợp, không sửa trực tiếp file dữ liệu trong volume.

### Ba cách chỉ định nơi lưu dữ liệu

| Cách khai báo | Ví dụ | Tên Docker/đặc điểm |
| --- | --- | --- |
| Named volume do project tạo | `cache_data:/data` cùng `volumes: {cache_data: {}}` | Thường là `identity-lab_cache_data`; Compose quản lý vòng đời khai báo. |
| Named volume với tên cố định | `volumes.cache_data.name: shared-cache-data` | Tên thực là `shared-cache-data`, không có tiền tố project. |
| Bind mount | `./local-data:/data` | Tham chiếu đường dẫn host, **không** tạo named volume `identity-lab_cache_data`. |

Hai biến thể về volume:

~~~yaml
# Biến thể A: project định nghĩa volume nhưng tên thực cố định
volumes:
  cache_data:
    name: shared-cache-data
~~~

~~~yaml
# Biến thể B: dùng named volume đã tồn tại từ bên ngoài
volumes:
  cache_data:
    external: true
    name: existing-redis-data
~~~

- `name` ở cấp volume thay đổi tên Docker Engine, không đổi key `cache_data` để service tham chiếu trong YAML.
- `external: true` yêu cầu volume tồn tại sẵn; Compose không tạo hoặc xóa volume đó.
- Nếu một volume có tên cố định được dùng giữa nhiều project, có thể xảy ra **chia sẻ dữ liệu** dù project name khác nhau.
- Bind mount sử dụng một đường dẫn host; trong `docker container inspect` thường thấy `Mounts.Type: bind`. Nó không xuất hiện như named volume trong `docker volume ls`.

**Phân biệt với secret:** secret khai báo từ file host được mount như file cho container sử dụng; không nên gọi nó là named volume chỉ vì cả hai đều xuất hiện trong `Mounts`. Đối với Compose thông thường, secret file không đồng nghĩa một Docker Swarm secret có thể tìm bằng `docker secret ls`.

## 9. Thử vòng đời: tên nào còn sau `stop`, `down`?

Cần hiểu mối quan hệ giữa tên tài nguyên và dữ liệu để tránh xóa nhầm hoặc tưởng môi trường đã mất hết.

Trước hết ghi một giá trị vào Redis (đã bật AOF trong lab):

~~~bash
docker compose exec cache redis-cli SET course:identity "saved"
docker compose exec cache redis-cli GET course:identity
~~~

Kết quả dự kiến của lệnh đọc là `"saved"`. Tiếp theo, lần lượt:

~~~bash
docker compose stop
docker compose ps -a
docker network ls --filter "label=com.docker.compose.project=identity-lab"
docker volume ls --filter "label=com.docker.compose.project=identity-lab"
~~~

`stop` dừng container nhưng không xóa chúng, network hoặc named volume. Sau đó:

~~~bash
docker compose start
docker compose ps
docker compose down
docker compose ps -a
docker network ls --filter "label=com.docker.compose.project=identity-lab"
docker volume ls --filter "label=com.docker.compose.project=identity-lab"
~~~

Thông thường sau `down`, container và default network do project tạo không còn, nhưng named volume `identity-lab_cache_data` vẫn tồn tại. Image dùng chung vẫn ở local cache nếu bạn không chủ động xóa. Điều này đúng với một stack đã được tạo bình thường và không có tài nguyên ngoại lệ bên ngoài đang ảnh hưởng quá trình xóa.

Khởi động lại và kiểm tra dữ liệu:

~~~bash
docker compose up -d --wait
docker compose exec cache redis-cli GET course:identity
docker compose ps -a
~~~

Giá trị Redis vẫn có thể đọc được khi volume cũ được gắn lại. Tên container `identity-lab-cache-1` có thể xuất hiện trở lại, **nhưng container ID là ID mới** sau khi `down` xóa container cũ. Không dùng lại ID đã ghi trước `down` như thể đó là đối tượng hiện tại.

| Lệnh | Container | Network do project tạo | Named volume do project tạo |
| --- | --- | --- | --- |
| `docker compose stop` | Dừng, giữ lại | Giữ | Giữ |
| `docker compose start` | Khởi động container cũ | Giữ | Giữ |
| `docker compose up -d` | Tạo mới/khởi động/tạo lại khi cần | Tạo nếu thiếu | Tạo nếu thiếu, dùng lại nếu đã có |
| `docker compose down` | Xóa container của project | Thường xóa network project | **Giữ mặc định** |
| `docker compose down --volumes` | Xóa container của project | Xóa network project | **Xóa cả named volume khai báo và anonymous volume liên quan** |

Chỉ dùng `docker compose down --volumes` khi **chủ ý xóa dữ liệu** và đã kiểm tra không cần sao lưu. Compose không tự xóa network/volume được khai báo `external: true`. Tên project bị đổi có thể khiến Compose nhìn sang volume **khác**, làm ứng dụng tưởng dữ liệu biến mất trong khi volume project cũ vẫn nằm trên Engine.

## 10. Những trường hợp tên dự đoán không khớp thực tế

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra/xử lý |
| --- | --- | --- |
| Container tên không bắt đầu bằng tên thư mục | Có `name`, `-p`, `COMPOSE_PROJECT_NAME` hoặc `container_name` | Xem `docker compose config`, `docker compose ps`, `docker container inspect`. |
| Container có tên `project_service_1` thay vì `project-service-1` | Compose v1 hoặc chế độ tương thích đặt tên | Kiểm tra `docker compose version`; dùng service name/label thay vì phụ thuộc dấu phân cách. |
| Không thấy `project_default` | Các service đều gắn network riêng hoặc dùng network tùy tên/external | Xem `docker compose config`, `docker network ls` và `inspect`. |
| Volume có tên không kèm project | Có `volumes.<key>.name` hoặc `external: true` | Đọc cấu hình volume và `docker volume inspect`. |
| `docker volume ls` không thấy dữ liệu bind mount | Dữ liệu nằm ở đường dẫn host, không phải named volume | Kiểm tra `Mounts.Type` trong `docker container inspect`. |
| Hai project gây lỗi trùng tên container | Có `container_name` cố định | Bỏ override hoặc đặt tên khác, tránh phụ thuộc container name. |
| Hai project khác tên nhưng data vẫn dùng chung | Dùng volume/network cố định hoặc external chung | Kiểm tra `name`/`external` và các mount thực tế. |
| Project khác nhau nhưng cổng host va chạm | Cùng publish một địa chỉ/cổng host | Đổi host port, cấu hình biến môi trường hoặc tổ chức port mapping. |
| Container tên “cũ” vẫn tồn tại sau khi đổi tên service | Container trở thành orphan theo project | Xác nhận ownership rồi cân nhắc `docker compose up -d --remove-orphans`. |
| `down` rồi lên lại thấy container ID khác | Container đã bị xóa và tạo mới | Đối chiếu service/label/volume thay vì ID cũ. |

Một điều dễ nhầm là **cấu hình đã có tên logic nhưng tài nguyên chưa được tạo**. `docker compose config` chỉ kiểm tra mô hình; `docker compose up` mới yêu cầu Docker Engine tạo và khởi động tài nguyên. Tương tự, service nằm dưới `profiles` có thể chưa được kích hoạt, nên không nhất thiết có container sau một lần `up` mặc định.

Khi làm việc với stack nhiều service, đừng dùng `docker rm` hoặc `docker volume rm` bằng tên đoán nếu chưa xem các label, mount và nhu cầu giữ dữ liệu. Quan sát bằng Compose CLI trước, dùng Docker CLI khi cần chi tiết cấp Engine.

## 11. Bài tập củng cố

**Bài 1 — Dự đoán theo project.** Với Compose mẫu `identity-lab`, hãy viết tên dự đoán của hai container, default network và named volume. Giải thích vì sao container dùng dấu `-` nhưng network/volume dùng dấu `_` theo quy tắc thông thường Compose v2.

**Bài 2 — Xác minh bằng label.** Sau khi `up -d`, liệt kê container/network/volume theo label project. Dùng `docker container inspect` và `docker volume inspect` để chỉ ra một trường khớp giữa tên logic trong YAML với đối tượng Engine.

**Bài 3 — Thay tên project mà chưa tạo stack.** Chạy `docker compose -p identity-review config`. Hãy dự đoán tên container/network/volume nếu sau đó chạy `up` với `-p identity-review`. Giải thích vì sao lệnh `config` chưa tạo tài nguyên và vì sao hai project có thể xung đột cổng host `8080` khi chạy đồng thời.

**Bài 4 — Phân biệt tên và ID.** Ghi container ID của `cache` bằng `docker compose ps -q cache`. Dùng `down` và `up` lại, quan sát tên container và ID. Giải thích vì sao không nên dùng ID hoặc IP nội bộ làm định danh ứng dụng lâu dài.

**Bài 5 — Xác định ngoại lệ.** Xét cấu hình:

~~~yaml
name: identity-lab

services:
  cache:
    image: redis:7-alpine
    networks:
      - shared
    volumes:
      - cache_data:/data

networks:
  shared:
    external: true
    name: existing-dev-network

volumes:
  cache_data:
    name: chosen-redis-volume
~~~

Hãy trả lời: `existing-dev-network` phải được tạo bởi ai, Compose có xóa nó khi `down` không, volume có tên Engine nào, và volume đó có được tự thêm tiền tố `identity-lab_` không? Gợi ý: phân biệt `external: true` với `name:`.

**Bài 6 — Giữ dữ liệu kiểm thử.** Tạo khóa Redis như mục 9, chạy `down` và khởi động lại. Kiểm tra khóa, sau đó giải thích hậu quả nếu dùng `down --volumes` hoặc đổi tên project mà không chuyển volume cũ.

**Tiêu chí đạt:** bạn đọc được tên project/service/network/volume trong YAML, dự đoán đúng tên tài nguyên mặc định trên Compose v2, tìm được tên thực và label bằng Docker CLI, phân biệt trường hợp dùng `name`/`external`/`container_name`, và chọn được cách quản lý vòng đời tài nguyên mà không làm mất dữ liệu ngoài ý muốn.

## Ghi nhớ

Tên project là **ranh giới quản lý chính** của Docker Compose, còn tên service, network và volume là các key logic trong cấu hình. Với quy tắc mặc định của Compose v2, container thường mang dạng `<project>-<service>-<index>`, network dạng `<project>_<network>` và named volume dạng `<project>_<volume>`. Khi có cấu hình đặt tên tùy chỉnh hoặc tài nguyên external, tên thực có thể khác. Dùng `docker compose ps` và label `com.docker.compose.*` để xác nhận ownership, `docker network/volume/container inspect` để xem tài nguyên chi tiết, và dùng **tên service** cho giao tiếp nội bộ. Hiểu định danh và vòng đời của từng tài nguyên giúp dựng stack nhiều container có thể tái tạo và xử lý sự cố đáng tin cậy.
