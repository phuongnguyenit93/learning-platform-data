# Quan sát container, network và tài nguyên do Compose tạo

Khi chạy ứng dụng Docker Compose đầu tiên, điều quan trọng không chỉ là thấy trang web hoạt động mà còn là **biết Docker Engine đã tạo những tài nguyên nào, chúng liên hệ với nhau ra sao và điều gì xảy ra khi dừng hoặc xóa stack**. Từ một tệp `compose.yaml`, Compose có thể tạo nhiều container, một network chung, named volume để giữ dữ liệu; nó cũng kéo hoặc sử dụng image đã có sẵn và gắn nhãn tài nguyên để nhận diện project.

Bài này hướng dẫn một quy trình quan sát có thể thực hiện lại: **đọc mô hình → khởi động stack → xem container và service → kiểm tra network → kiểm tra volume/secret → theo dõi trạng thái → thử các lệnh vòng đời**. Ta sử dụng Compose CLI v2 (`docker compose`) cùng Docker CLI, dựa trên ví dụ PostgreSQL và giao diện web Adminer. Mục tiêu là xây dựng kỹ năng kiểm tra stack phát triển/kiểm thử tích hợp, trước khi chuyển sang xử lý sự cố phức tạp hơn.

## 1. Phân biệt mô hình Compose và tài nguyên Docker thực tế

Trong YAML, ta khai báo các **service** và tài nguyên logic. Khi áp dụng bằng `docker compose up`, Docker Engine hiện thực hóa chúng thành các tài nguyên runtime:

| Khái niệm trong Compose | Đối tượng cần quan sát | Lệnh phù hợp |
| --- | --- | --- |
| Project | Nhóm tài nguyên cùng phạm vi quản lý | `docker compose ls` |
| Service, ví dụ `db` | Một hoặc nhiều container của service | `docker compose ps -a` |
| Image của service | Image được container dùng; có thể chia sẻ giữa các project | `docker compose images`, `docker image ls` |
| Network mặc định | Docker network cho các service trao đổi nội bộ | `docker network ls`, `docker network inspect` |
| Named volume | Docker volume lưu dữ liệu qua lần tạo lại container | `docker volume ls`, `docker volume inspect` |
| Secret lấy từ file | Tệp được mount vào container sử dụng secret | `docker container inspect`, kiểm tra đường dẫn trong container |
| Healthcheck | Trạng thái `starting`, `healthy` hoặc `unhealthy` của container | `docker compose ps`, `docker container inspect` |
| Cổng được publish | Ánh xạ địa chỉ/cổng host đến cổng container | `docker compose ps`, `docker compose port` |

**Service không đồng nhất với container:** service là định nghĩa trong cấu hình; container là một thực thể có ID, image, mạng, mount và trạng thái chạy. Khi thay đổi cấu hình và gọi lại `up`, container có thể bị thay thế bằng container ID khác, trong khi tên service và volume được giữ.

**Project không đồng nhất với thư mục:** theo mặc định tên project thường xuất phát từ tên thư mục dự án, nhưng có thể được đặt rõ bằng `name`, `-p` hoặc cơ chế cấu hình tên project tương ứng. Bài này đặt tên project cố định để minh họa lệnh quan sát và tránh phụ thuộc tên thư mục.

## 2. Chuẩn bị ứng dụng mẫu để quan sát

Cần cài Docker Engine hoặc Docker Desktop, có lệnh `docker compose version` hoạt động. Các lệnh dưới đây chạy ở terminal trong thư mục mới tên tùy chọn, ví dụ `compose-observe-lab`. Cấu trúc tệp:

~~~text
compose-observe-lab/
├── compose.yaml
└── secrets/
    └── db_password.txt
~~~

Nội dung `compose.yaml`:

~~~yaml
name: observe-compose

services:
  db:
    image: postgres:16-alpine
    environment:
      POSTGRES_USER: demo
      POSTGRES_DB: demo_db
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password
    volumes:
      - pgdata:/var/lib/postgresql/data
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U \"$$POSTGRES_USER\" -d \"$$POSTGRES_DB\""]
      interval: 5s
      timeout: 3s
      retries: 10
      start_period: 10s

  adminer:
    image: adminer:4
    depends_on:
      db:
        condition: service_healthy
    environment:
      ADMINER_DEFAULT_SERVER: db
    ports:
      - "127.0.0.1:${ADMINER_PORT:-8080}:8080"

volumes:
  pgdata:

secrets:
  db_password:
    file: ./secrets/db_password.txt
~~~

Tạo `secrets/db_password.txt` chứa một mật khẩu mạnh, chỉ dùng cho môi trường lab và nằm trên một dòng. Không commit file này lên Git; thêm `secrets/` vào `.gitignore` nếu quản lý mã nguồn. Bảo vệ quyền đọc file tùy hệ điều hành. Secret dạng file của Compose không phải dịch vụ quản lý secret tập trung và không tự mã hóa file nguồn trên đĩa.

Lưu ý về cấu hình:

- `name: observe-compose` đặt tên project; những ví dụ tên tài nguyên bên dưới giả định **không** ghi đè tên này bằng `-p` hay `COMPOSE_PROJECT_NAME`.
- `db` là service PostgreSQL. Named volume `pgdata` giữ dữ liệu DB ở `/var/lib/postgresql/data`; service không xuất bản cổng `5432` ra host.
- `adminer` là giao diện quản trị DB. Chỉ cổng `8080` của container được công bố ra `127.0.0.1` của host; giá trị cổng host có thể đổi bằng biến `ADMINER_PORT`, mặc định `8080`.
- `depends_on` với `service_healthy` yêu cầu Compose đợi DB đạt trạng thái healthy khi khởi động Adminer. Healthcheck dùng `pg_isready`, cho biết khả năng nhận kết nối, chưa phải kiểm thử đăng nhập hay ứng dụng.
- **Không khai báo `networks`** vẫn có network mặc định: Compose tạo network riêng cho project và kết nối các service vào đó.
- `secrets` là cơ chế cấp file cho service `db`. Với nguồn `file` trong Compose chạy cục bộ, secret được mount như tệp vào container; không mong đợi nó xuất hiện như Docker Swarm secret qua `docker secret ls`.
- Dấu `$$` trong healthcheck yêu cầu Compose chuyển thành `$` để shell **bên trong container** đọc các biến `POSTGRES_USER` và `POSTGRES_DB`.

Sơ đồ tài nguyên sau khi `up` thành công:

~~~mermaid
flowchart LR
    H["Trình duyệt trên host<br/>127.0.0.1:8080"]
    subgraph N["Docker network: observe-compose_default"]
        A["Container service adminer<br/>cổng 8080"]
        D["Container service db<br/>PostgreSQL:5432"]
        A -->|"db:5432 qua DNS nội bộ"| D
    end
    V[("Named volume:<br/>observe-compose_pgdata")]
    S[["File secret trong db:<br/>/run/secrets/db_password"]]
    H -->|"Publish cổng host"| A
    D -->|"Mount thư mục dữ liệu"| V
    D -.->|"Đọc mật khẩu khởi tạo"| S
~~~

Sơ đồ mô tả **quan hệ logic**; Docker tạo container và endpoint mạng với ID và địa chỉ nội bộ cụ thể khi chạy. Các ID và IP đó có thể thay đổi sau khi tạo lại container, nên không nên hardcode trong ứng dụng.

## 3. Xem Compose dự định tạo gì trước khi khởi động

Chạy trong thư mục chứa `compose.yaml`:

~~~bash
docker compose version
docker compose config --services
docker compose config
~~~

`docker compose config --services` liệt kê các tên service (`db` và `adminer`). `docker compose config` hiển thị cấu hình Compose sau khi phân tích và nội suy biến. Ở bản cấu hình cuối, bạn sẽ thấy các network mặc định được bổ sung cho service và named volume được tham chiếu đúng.

Nếu lệnh `config` báo thiếu secret file, cú pháp YAML không hợp lệ hoặc cổng sai định dạng, sửa trước khi `up`. Các biến nội suy có thể lấy từ môi trường shell hoặc file `.env` theo quy tắc Compose. Nếu dùng file `.env`, ví dụ `ADMINER_PORT=8081` có thể chuyển cổng host mà không sửa YAML. Phân biệt `.env` dùng cho nội suy cấu hình với `environment` dùng truyền biến vào container.

**Lưu ý bảo mật:** `docker compose config` có thể hiển thị giá trị mật khẩu nếu bạn khai báo trực tiếp trong `environment`; không đăng đầu ra có thông tin nhạy cảm lên issue, chat nhóm hoặc CI log công khai. Ví dụ này dùng secret file, vì vậy cấu hình hiển thị đường dẫn nguồn thay vì nội dung file mật khẩu.

## 4. Khởi động rồi quan sát container

Chạy:

~~~bash
docker compose up -d --wait
docker compose ls
docker compose ps
docker compose ps -a
~~~

`up -d` khởi tạo project ở chế độ nền. Với bản Compose hỗ trợ `--wait`, lệnh sẽ đợi các service chạy hoặc healthy theo healthcheck của chúng. Nếu bản CLI không hỗ trợ `--wait`, dùng `docker compose up -d` rồi xem trạng thái bằng `ps` và `logs`. Kết quả dự kiến có **hai service**: `db` và `adminer`; số lượng container có thể thay đổi nếu bạn chủ động scale service.

| Cột/dữ liệu khi xem `docker compose ps` | Cách đọc |
| --- | --- |
| `NAME` | Tên container mà Docker Engine quản lý; thường gồm tên project, tên service và chỉ số. |
| `SERVICE` | Tên logic trong YAML, chẳng hạn `db` hoặc `adminer`. |
| `IMAGE` | Image mà container đang sử dụng. |
| `STATUS` | Đang chạy, đã dừng, hoặc kèm trạng thái healthcheck nếu có. |
| `PORTS` | Cổng được publish ra host. Chỉ Adminer có cấu hình `ports` trong ví dụ. |

Khác biệt giữa hai lệnh:

- `docker compose ps` tập trung các container đang chạy của project.
- `docker compose ps -a` còn hiển thị container đã dừng hoặc đã kết thúc, giúp nhận biết lỗi exit nhanh sau khi khởi động.

Thử:

~~~bash
docker compose ps -q db
docker compose ps -q adminer
docker compose logs --tail=50 db
docker compose logs --tail=50 adminer
~~~

`ps -q` trả **container ID** tương ứng service. ID là bằng chứng nhận diện một container cụ thể; sẽ đổi khi container được tạo lại. `logs` là dữ liệu tiến trình ghi ra stdout/stderr, hữu ích khi `STATUS` cho thấy lỗi. Khi muốn theo dõi liên tục, dùng `docker compose logs -f` và nhấn `Ctrl+C` để dừng xem log; điều này không đồng nghĩa dừng container đang chạy ở nền.

Mở **http://localhost:8080** nếu chưa thay `ADMINER_PORT`. Trong Adminer, chọn PostgreSQL, server `db`, user `demo`, database `demo_db`, mật khẩu đúng với nội dung file `secrets/db_password.txt`. Tên `db` được phân giải **bên trong network Compose**, không phải hostname mà trình duyệt trên host cần truy cập.

### Compose nhìn project; Docker CLI nhìn cả máy

Hai nhóm lệnh có phạm vi khác nhau:

~~~bash
docker compose ps -a
docker ps -a
docker ps -a --filter "label=com.docker.compose.project=observe-compose"
~~~

`docker ps -a` liệt kê container trên Docker Engine, kể cả những container không liên quan bài lab. `docker compose ps -a` giới hạn vào project Compose đang được chọn. Bộ lọc `label=com.docker.compose.project=observe-compose` giúp tìm đúng container thuộc project đó khi đang đứng ngoài thư mục lab.

Compose tự gắn một số **label** cho tài nguyên, điển hình:

- `com.docker.compose.project=observe-compose` — container thuộc project nào.
- `com.docker.compose.service=db` hoặc `adminer` — container thuộc service nào.

Để quan sát chi tiết, lấy tên hoặc ID qua `docker compose ps -a` / `ps -q` rồi chạy:

~~~bash
docker container inspect observe-compose-db-1
docker container inspect observe-compose-adminer-1
~~~

Ở đây dùng tên thường gặp khi project là `observe-compose` và mỗi service có một container; nếu tên trong `ps` khác, hãy thay bằng giá trị thực tế. Trong kết quả JSON, tìm các vùng `Id`, `Name`, `Config.Image`, `Config.Labels`, `State`, `NetworkSettings.Networks` và `Mounts`:

| Trường inspect | Thông tin quan sát |
| --- | --- |
| `Id`, `Name` | Định danh chính xác của container hiện tại. |
| `Config.Image` | Tên/tag image lúc tạo container. |
| `Config.Labels` | Nhãn project và service để tìm/nhóm container. |
| `State.Status` | Trạng thái runtime, ví dụ `running` hoặc `exited`. |
| `State.Health.Status` | Trạng thái healthcheck khi container có healthcheck. |
| `NetworkSettings.Networks` | Network và địa chỉ IP nội bộ mà container đang gắn. |
| `Mounts` | Những volume/bind mount/secret file được gắn vào container. |

**Đừng dựa vào IP nội bộ** để cấu hình kết nối cố định. Một lần tạo lại container có thể làm địa chỉ thay đổi; các service cùng network nên dùng tên DNS service như `db`.

## 5. Quan sát Docker network được Compose tạo

Vì YAML không có mục `networks` riêng, Compose tự thiết lập network mặc định. Trong tình huống không ghi đè tên project hoặc network, nó thường có tên:

~~~text
observe-compose_default
~~~

Các lệnh quan sát:

~~~bash
docker network ls
docker network ls --filter "label=com.docker.compose.project=observe-compose"
docker network inspect observe-compose_default
~~~

Lệnh `network ls` đầu tiên liệt kê toàn bộ network trên Docker Engine, có thể bao gồm `bridge`, `host`, `none` và network từ project khác. Bộ lọc label khoanh lại tài nguyên do project này quản lý. Trong `network inspect`, chú ý:

- `Name`: tên network.
- `Driver`: mặc định thường là `bridge` trên một Docker Engine đơn.
- `Labels`: project và tên network của Compose, giúp nhận diện nguồn gốc.
- `Containers`: danh sách endpoint/container đang kết nối, gồm ID, tên và IP trên network.
- `IPAM`: cấu hình cấp phát dải địa chỉ mạng nội bộ.

Đối chiếu `Containers` từ `docker network inspect` với `NAME` / `Id` của `docker compose ps` hoặc `docker container inspect`. Bạn sẽ thấy `db` và `adminer` cùng network. Trong Adminer, server `db` phân giải bằng DNS nội bộ để kết nối đến PostgreSQL cổng `5432`; không cần `ports` trên service DB.

**Hai loại kết nối khác nhau:**

| Nhu cầu | Đường đi đúng | Có cần `ports` trên `db`? |
| --- | --- | --- |
| Adminer trong project kết nối DB | `db:5432` qua Docker network | Không |
| Trình duyệt host mở giao diện Adminer | `127.0.0.1:8080` tới cổng `8080` của container | Không; chỉ Adminer publish cổng |
| Công cụ psql trên host kết nối DB trực tiếp | Một cổng DB được publish riêng hoặc cách kết nối khác | Có nếu chọn kết nối bằng host port; ví dụ hiện tại chưa publish |

Không thể suy từ việc `adminer` và `db` cùng project rằng mọi container trên máy đều truy cập DB bằng tên `db`. Tên service chỉ được phân giải giữa các container trên network phù hợp.

## 6. Quan sát named volume và secret

Trong Compose file, `pgdata` là **tên logic**. Khi Compose tạo named volume mặc định theo project, tên Docker Engine thường là:

~~~text
observe-compose_pgdata
~~~

Quan sát bằng:

~~~bash
docker volume ls
docker volume ls --filter "label=com.docker.compose.project=observe-compose"
docker volume inspect observe-compose_pgdata
docker container inspect observe-compose-db-1
~~~

Trong `docker volume inspect`, quan sát `Name`, `Driver`, `Mountpoint` và `Labels`. Trong `docker container inspect` của DB, tìm `Mounts` có đích `/var/lib/postgresql/data` và nguồn trỏ tới volume tương ứng. Hai góc nhìn phải khớp nhau: volume tồn tại ở Engine, còn container biết nơi volume được mount.

**Không chỉnh dữ liệu DB bằng cách sửa file trực tiếp ở `Mountpoint`.** Với Docker Desktop, mountpoint thường nằm trong môi trường Linux VM, không phải thư mục Windows/macOS có thể sửa trực tiếp. Với PostgreSQL, dùng SQL, công cụ quản trị và quy trình sao lưu/khôi phục để thao tác dữ liệu.

### Secret có phải Docker volume không?

Trong ví dụ, `db_password` được định nghĩa từ file host `./secrets/db_password.txt` và chỉ cấp cho `db`. PostgreSQL đọc nó tại đường dẫn `/run/secrets/db_password` nhờ biến `POSTGRES_PASSWORD_FILE`.

Có thể kiểm tra **sự tồn tại của file mà không in mật khẩu**:

~~~bash
docker compose exec db sh -c 'test -f /run/secrets/db_password && echo "secret file mounted"'
~~~

Nếu thành công, kết quả là dòng `secret file mounted`. Tránh `cat` hoặc in nội dung secret vào log/terminal chia sẻ. Với Compose CLI chạy cục bộ và secret lấy từ file, đây là file mount được quản lý theo cấu hình Compose; không dùng `docker secret ls` để kết luận nó có tồn tại hay không, vì lệnh đó dành cho Docker Swarm secrets. Cũng không nên nhầm secret mount với named volume `pgdata`: mục đích, vòng đời và cách truy cập của chúng khác nhau.

## 7. Kiểm tra image, trạng thái health và cổng

Để biết container dùng image nào và image nào đang có trong cache Engine:

~~~bash
docker compose images
docker image ls
docker compose ps
docker compose port adminer 8080
docker compose exec db pg_isready -U demo -d demo_db
~~~

`docker compose images` tập trung image của container thuộc project, trong khi `docker image ls` liệt kê image cục bộ trên Engine. Compose có thể tải image nếu thiếu, nhưng **image không phải tài nguyên độc quyền của project**: một image có thể được nhiều container/project sử dụng. `docker compose down` mặc định không xóa image.

`docker compose port adminer 8080` cho biết cổng nội bộ `8080` của service Adminer được ánh xạ ra địa chỉ/cổng nào trên host, dự kiến là `127.0.0.1:8080` nếu không thay biến. `docker compose ps` cũng có thể hiển thị ánh xạ đó ở cột `PORTS`.

Với `db`, healthcheck liên tục chạy lệnh `pg_isready` theo thông số interval/timeout. Khi vừa tạo container, trạng thái có thể là `starting`, sau đó `healthy`. Nếu healthcheck thất bại nhiều lần liên tiếp, trạng thái có thể là `unhealthy`:

- **Running**: tiến trình chính của container còn chạy.
- **Healthy**: lệnh kiểm tra sức khỏe thành công theo quy tắc đã khai báo.
- **Unhealthy**: container có thể vẫn running nhưng kiểm tra sức khỏe thất bại.

`depends_on: condition: service_healthy` chủ yếu ảnh hưởng thứ tự khởi động ban đầu. Nó không bảo đảm sau này DB mất kết nối thì Compose tự dừng/restart Adminer, cũng không tự sửa lỗi DB. Ứng dụng thực tế cần xử lý timeout/retry và theo dõi log/health.

## 8. Thử vòng đời tài nguyên: dừng, tạo lại, giữ và xóa

Quan sát thay đổi trạng thái sẽ giúp phân biệt **container**, **network**, **volume**, **image** và **file host**. Trước tiên, bảo đảm stack đang chạy. Thử dừng riêng service giao diện:

~~~bash
docker compose stop adminer
docker compose ps -a
docker compose start adminer
docker compose ps
~~~

Lúc `stop`, container Adminer chuyển sang stopped/exited, nhưng container DB và network/volume vẫn tồn tại. `start` khởi động container đã được tạo; nó **không áp dụng sửa đổi YAML** mới. Muốn cập nhật cấu hình, dùng `docker compose up -d`.

Để thấy dữ liệu DB bền vững qua lần xóa container, tạo dữ liệu thử:

~~~bash
docker compose exec db psql -U demo -d demo_db -c "CREATE TABLE IF NOT EXISTS observe_probe (id integer PRIMARY KEY);"
docker compose exec db psql -U demo -d demo_db -c "INSERT INTO observe_probe (id) VALUES (1) ON CONFLICT DO NOTHING;"
docker compose down
~~~

Sau `down`, kiểm tra tài nguyên:

~~~bash
docker compose ps -a
docker network ls --filter "label=com.docker.compose.project=observe-compose"
docker volume ls --filter "label=com.docker.compose.project=observe-compose"
docker image ls
~~~

Kết quả dự kiến: container và network do project tạo đã được xóa; **named volume** `observe-compose_pgdata` vẫn còn; image vẫn ở cache nếu chưa bị dọn bởi thao tác khác. Tệp `compose.yaml` và `secrets/db_password.txt` trên host cũng không bị xóa.

Bật stack và đọc lại dữ liệu:

~~~bash
docker compose up -d --wait
docker compose exec db psql -U demo -d demo_db -c "SELECT * FROM observe_probe;"
~~~

Dữ liệu còn hàng `id = 1` nếu dùng đúng project và volume cũ. Sau `down` rồi `up`, container được tạo mới nên container ID thay đổi, nhưng volume mang dữ liệu cũ được gắn lại. Cần phân biệt tên tài nguyên có thể lặp lại với **định danh container ID** của lần chạy.

| Lệnh | Container | Network của project | Named volume của project | Image |
| --- | --- | --- | --- | --- |
| `docker compose stop` | Dừng, chưa xóa | Giữ | Giữ | Giữ |
| `docker compose start` | Khởi động container đã có | Giữ | Giữ | Giữ |
| `docker compose up -d` | Tạo/khởi động/tạo lại khi cần | Tạo nếu thiếu | Tạo nếu thiếu, thường tái sử dụng volume cũ | Dùng/pull/build theo cấu hình |
| `docker compose down` | Xóa container project | Xóa network Compose quản lý không còn được sử dụng | **Giữ mặc định** | Giữ mặc định |
| `docker compose down --volumes` | Xóa container project | Xóa network Compose quản lý | **Xóa cả named volume khai báo và anonymous volume liên quan** | Giữ mặc định |

**Cẩn trọng:** `docker compose down --volumes` là thao tác phá hủy dữ liệu trong volume. Chỉ dùng để reset lab khi đã chắc chắn không cần dữ liệu. Nếu muốn giữ dữ liệu, kết thúc bằng `docker compose down`. Đừng nhầm `docker compose rm` hoặc `down` với thao tác xóa image hay xóa tất cả volume trên Engine.

### Một thí nghiệm quan sát khi thay cấu hình

Đổi cổng Adminer bằng cách tạo `.env` cạnh `compose.yaml` với dòng:

~~~dotenv
ADMINER_PORT=8081
~~~

Chạy:

~~~bash
docker compose config
docker compose up -d
docker compose ps
docker compose port adminer 8080
~~~

Compose sẽ áp dụng cấu hình publish cổng mới; container Adminer thường được tạo lại để áp dụng ánh xạ cổng, nên ID có thể đổi. Network và named volume tiếp tục được dùng. Không dùng `docker compose restart adminer` để áp dụng thay đổi `ports`, vì `restart` chỉ khởi động lại container hiện hữu. Lưu ý khi `up` tạo lại một service, có thể xảy ra gián đoạn ngắn.

## 9. Chẩn đoán từ quan sát thay vì đoán

Khi kết quả khác dự kiến, đi từ phạm vi project đến container và tài nguyên:

~~~bash
docker compose config
docker compose ls
docker compose ps -a
docker compose logs --tail=100 db
docker compose logs --tail=100 adminer
docker network ls --filter "label=com.docker.compose.project=observe-compose"
docker volume ls --filter "label=com.docker.compose.project=observe-compose"
~~~

| Triệu chứng | Nơi quan sát | Câu hỏi cần trả lời |
| --- | --- | --- |
| `up` báo thiếu secret file | `docker compose config` và đường dẫn `./secrets/db_password.txt` | File nguồn có đúng nơi và được Docker đọc được không? |
| Không mở được Adminer | `docker compose ps`, `port adminer 8080`, log Adminer | Service đã running chưa, host port có đúng và bị chiếm không? |
| Adminer không kết nối DB | `ps`/`logs db`, `network inspect` | Hai container có cùng network, DB healthy và server là `db` không? |
| DB chuyển unhealthy | `docker compose logs db`, `pg_isready`, `container inspect` | Healthcheck thất bại do quá trình khởi tạo, volume hay lỗi DB? |
| Có nhiều container trông tương tự | `docker ps -a` và label project/service | Chúng thuộc project Compose nào? |
| Không tìm thấy network sau `down` | `docker network ls` | Network thuộc project đã được xóa theo vòng đời, đây có thể là hành vi đúng. |
| Dữ liệu vẫn còn sau `down` | `docker volume ls`, `volume inspect` | Named volume được giữ mặc định, có đúng mục đích không? |
| Cổng thay đổi trong YAML nhưng runtime vẫn cũ | `docker compose config`, `compose ps` | Đã chạy lại `up -d` để áp dụng cấu hình hay mới chỉ `restart`? |

Không nên suy ra lỗi chỉ từ một trạng thái. Ví dụ, container `db` running nhưng unhealthy cho thấy tiến trình chính còn sống còn healthcheck không đạt; cần đối chiếu log và cấu hình. Tương tự, một network tồn tại nhưng không thấy endpoint nào có thể do các container đã dừng/xóa, cần xem thêm `ps -a`.

## 10. Bài tập kiểm tra kết quả

1. **Liệt kê tài nguyên.** Sau `up -d --wait`, ghi nhận số service, tên container, project, network, named volume và image; dùng label Compose để chứng minh chúng thuộc project `observe-compose`.
2. **Lần theo một kết nối.** Từ URL `http://localhost:8080`, xác định container nhận request, service nào kết nối PostgreSQL theo hostname `db`, network dùng chung và lý do DB không cần publish cổng ra host.
3. **Kiểm tra mount.** Từ `docker container inspect` của `db`, tìm `Mounts` và giải thích sự khác nhau giữa vị trí dữ liệu PostgreSQL, named volume `pgdata` và secret file `db_password`.
4. **Quan sát thay đổi trạng thái.** Dùng `stop adminer` và `start adminer`; so sánh `ps -a` trước/sau. Sau đó đổi `ADMINER_PORT` thành `8081`, chạy `up -d` và kiểm tra container ID/cổng đã thay đổi.
5. **Thử dữ liệu bền vững.** Tạo bảng/hàng `observe_probe`, chạy `down` rồi `up`; chứng minh container mới vẫn dùng dữ liệu cũ. Trả lời: điều gì sẽ khác khi dùng `down --volumes`?
6. **Giải thích một sai lệch.** Một container vẫn running nhưng healthcheck báo unhealthy. Hãy nêu hai nguồn dữ liệu chẩn đoán và lý do không thể kết luận rằng Compose đã tự khởi động lại container.

**Đạt yêu cầu khi bạn có thể:** phân biệt service và container; nhận diện project qua label; giải thích default network và DNS theo tên service; tìm image, cổng, mount, healthcheck bằng đúng lệnh; dự đoán tài nguyên nào còn lại sau `stop`, `down` và `down --volumes`.

## Ghi nhớ

Với một ứng dụng Docker Compose nhiều container, `compose.yaml` mô tả **mô hình mong muốn**, còn Docker Engine chứa **tài nguyên quan sát được**. Hãy dùng `docker compose ps/logs/images` để quan sát trong phạm vi project, rồi `docker container/network/volume inspect` để đối chiếu tới đối tượng runtime cụ thể. Container ID có thể thay đổi; network cung cấp kết nối và DNS nội bộ; named volume giữ dữ liệu qua vòng đời container; secret file có vai trò riêng; image có thể được dùng chung. Nắm được mối liên hệ và vòng đời của chúng là nền tảng để dựng stack phát triển/kiểm thử có thể tái tạo và xử lý sự cố có căn cứ.
