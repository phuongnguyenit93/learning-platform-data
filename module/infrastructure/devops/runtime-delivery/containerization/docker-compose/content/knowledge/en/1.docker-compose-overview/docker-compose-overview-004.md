# Hiểu cấu hình khai báo và cách Compose đưa ứng dụng về trạng thái mong muốn

Docker Compose cho phép mô tả **một ứng dụng gồm nhiều container** bằng YAML: từng service dùng image nào, giao tiếp qua network nào, mở cổng nào, lưu dữ liệu ở đâu và được xem là sẵn sàng trong điều kiện nào. Khi chạy `docker compose up`, Compose đọc cấu hình, đối chiếu với tài nguyên thuộc project hiện có trong Docker Engine, sau đó tạo, khởi động hoặc tạo lại những container cần thiết.

Đây là tinh thần **khai báo trạng thái mong muốn**: mô tả kết quả cần có, rồi để công cụ thực hiện những thao tác tương ứng. Điểm cần hiểu đúng là Compose **không phải bộ điều khiển liên tục** như Kubernetes. Sau khi `up -d` hoàn tất, Compose không tự động phát hiện rồi áp dụng mọi chỉnh sửa YAML, hoặc tự chữa mọi container unhealthy. Muốn áp dụng khai báo mới, người vận hành gọi lại lệnh phù hợp.

## 1. Từ chuỗi lệnh thủ công đến mô hình khai báo

Giả sử ứng dụng quản trị dữ liệu gồm PostgreSQL và Adminer. Khi chạy từng container thủ công, ta phải tự tạo network, cấp volume, truyền biến môi trường, cấu hình mật khẩu và canh thứ tự khởi động. Nếu container bị thay thế, phải tái lập đúng các tham số cũ.

Với Compose, cùng một ý định được biểu diễn trong `compose.yaml`:

| Tiếp cận | Cách nghĩ | Hệ quả |
| --- | --- | --- |
| Mệnh lệnh (imperative) | “Tạo network, tạo volume, chạy DB, đợi DB sẵn sàng, chạy web.” | Người vận hành duy trì chuỗi bước và xử lý ngoại lệ. |
| Khai báo (declarative) | “Phải có service `db` và `adminer`, cùng network nội bộ; DB có volume, web đợi DB healthy.” | Compose suy ra thao tác cần làm để đạt mô hình đó. |

**Trạng thái mong muốn** là mô hình được khai báo. **Trạng thái thực tế** là những container, network, volume cùng trạng thái hoạt động đang tồn tại. Compose giúp hai phía tiến gần nhau mỗi khi ta thực hiện `up`. Ví dụ, nếu container Adminer chưa tồn tại, Compose tạo mới; nếu định nghĩa cổng của nó đổi, Compose tạo lại container để áp dụng cấu hình mới; nếu không có thay đổi cần áp dụng, container có thể được tái sử dụng.

## 2. Mô hình mà Compose đọc và áp dụng

Một project thường dùng `compose.yaml` hoặc `compose.yml`. Từ các tệp cấu hình được chỉ định, Compose thực hiện:

1. Phân tích cú pháp YAML; hợp nhất các tệp Compose nếu được dùng; nội suy biến như `${ADMINER_PORT:-8080}` dựa trên biến shell và `.env` theo quy tắc ưu tiên của Compose.
2. Xây dựng mô hình project với service, network, volume, secret, cấu hình runtime và quan hệ phụ thuộc.
3. Khi gọi `docker compose up`, so mô hình với tài nguyên Docker hiện có trong project, tạo phần còn thiếu, khởi động container đang dừng hoặc tạo lại container có cấu hình/image thay đổi.
4. Khởi động các service theo quan hệ phụ thuộc, phản ánh kết quả qua `ps`, log và trạng thái healthcheck.

~~~mermaid
flowchart TD
    A["compose.yaml + biến môi trường + secret"] --> B["Mô hình Compose sau nội suy"]
    B --> C["Đối chiếu tài nguyên hiện có trong project"]
    C --> D{"Có thay đổi?"}
    D -->|Thiếu tài nguyên| E["Tạo network, volume, container"]
    D -->|Định nghĩa service hoặc image đổi| F["Tạo lại container bị ảnh hưởng"]
    D -->|Đã phù hợp| G["Giữ container hiện có"]
    E --> H["Khởi động theo phụ thuộc"]
    F --> H
    G --> H
    H --> I["Quan sát: ps / logs / healthcheck"]
~~~

**Project** là phạm vi định danh tài nguyên của một stack Compose. Hai thư mục dùng cùng tên project trên một Docker Engine có thể tác động lên cùng tập tài nguyên; hãy đặt tên project riêng cho các phiên bản môi trường bằng `name` hoặc tùy chọn `-p`.

| Thành phần YAML | Vai trò đối với trạng thái mong muốn |
| --- | --- |
| `services` | Định nghĩa những thành phần ứng dụng cần chạy dưới dạng container. |
| `image` / `build` | Chỉ ra image sử dụng hoặc cách build image của service. |
| `ports` | Ánh xạ cổng container ra host; khác với giao tiếp nội bộ giữa các service. |
| `environment` / `env_file` | Truyền cấu hình vào môi trường tiến trình container. |
| `networks` | Tạo kết nối giữa service, hỗ trợ phân giải DNS theo tên service. |
| `volumes` | Duy trì dữ liệu ngoài vòng đời container. |
| `secrets` | Cấp dữ liệu nhạy cảm qua tệp mount cho service được phép truy cập. |
| `healthcheck` | Xác định phép thử để đánh dấu healthy/unhealthy. |
| `depends_on` | Quy định thứ tự khởi động và điều kiện đợi phụ thuộc. |
| `restart` | Chính sách Docker Engine khởi động lại container sau khi tiến trình thoát. |

Một **service** là định nghĩa logic, còn một **container** là lần hiện thực hóa service ở runtime. Container có thể bị thay thế sau cập nhật, nhưng hostname service (ví dụ `db`) trong network Compose vẫn giúp các thành phần tìm thấy nhau mà không phụ thuộc vào IP container cụ thể.

## 3. Thực hành: stack PostgreSQL và Adminer

Mục tiêu: khai báo hai service, cho giao diện Adminer truy cập từ host, để DB chỉ lộ trên network nội bộ, lưu dữ liệu DB bền vững và đợi DB chấp nhận kết nối trước khi khởi động Adminer. Ví dụ hướng tới phát triển/kiểm thử; triển khai production cần thêm các biện pháp vận hành và an toàn phù hợp.

**Điều kiện:** Docker Engine/Docker Desktop và Docker Compose CLI phiên bản 2 đã được cài. Kiểm tra bằng `docker compose version`. Tạo thư mục:

~~~text
compose-lab/
├── compose.yaml
├── .env
└── secrets/
    └── db_password.txt
~~~

Nội dung tệp `compose.yaml`:

~~~yaml
name: compose-lab

services:
  db:
    image: postgres:16-alpine
    restart: unless-stopped
    environment:
      POSTGRES_USER: ${DB_USER:-demo}
      POSTGRES_DB: ${DB_NAME:-demo_db}
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password
    volumes:
      - pgdata:/var/lib/postgresql/data
    networks:
      - internal
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U \"$${POSTGRES_USER}\" -d \"$${POSTGRES_DB}\""]
      interval: 5s
      timeout: 3s
      retries: 10
      start_period: 10s

  adminer:
    image: adminer:4
    restart: unless-stopped
    depends_on:
      db:
        condition: service_healthy
    environment:
      ADMINER_DEFAULT_SERVER: db
    ports:
      - "127.0.0.1:${ADMINER_PORT:-8080}:8080"
    networks:
      - internal

networks:
  internal:
    driver: bridge

volumes:
  pgdata:

secrets:
  db_password:
    file: ./secrets/db_password.txt
~~~

Tệp `.env` chứa các giá trị không nhạy cảm:

~~~dotenv
DB_USER=demo
DB_NAME=demo_db
ADMINER_PORT=8080
~~~

Tạo tệp `secrets/db_password.txt` chứa **một mật khẩu riêng, mạnh, trên một dòng**. Không đưa tệp này vào Git; thêm `secrets/` vào `.gitignore`, cấp quyền đọc tệp phù hợp và quản lý bản sao lưu nếu cần. Compose secret lấy từ file cục bộ không tự biến thành kho lưu secret có mã hóa hoặc có cơ chế phân quyền tập trung.

### Vì sao khai báo như vậy?

- **`name: compose-lab`:** đặt tên project để các tài nguyên thuộc cùng một stack được nhận diện nhất quán.
- **`db`:** dùng PostgreSQL 16; named volume `pgdata` gắn tại đường dẫn dữ liệu PostgreSQL 16 là `/var/lib/postgresql/data`. DB không xuất bản cổng ra host; Adminer truy cập qua network `internal`.
- **`adminer`:** cổng `8080` trong container được ánh xạ tới `127.0.0.1:8080` trên host. Cú pháp này cho phép truy cập từ máy đang chạy Docker qua loopback, hạn chế công bố trên các interface bên ngoài.
- **DNS service:** `ADMINER_DEFAULT_SERVER: db` cho Adminer biết hostname PostgreSQL là tên service `db`. Không cần hardcode địa chỉ IP container, vốn có thể đổi sau khi tạo lại.
- **Healthcheck:** lệnh `pg_isready` kiểm tra PostgreSQL có đang chấp nhận kết nối. Nó **không** chứng minh thông tin đăng nhập chính xác, schema đã migration xong hay toàn bộ logic nghiệp vụ đã sẵn sàng.
- **`depends_on: condition: service_healthy`:** yêu cầu Compose đợi healthcheck của `db` thành công trước khi khởi động `adminer`. Đây là bảo đảm khi khởi động, không phải cơ chế tự phục hồi liên tục cho các lỗi phát sinh sau đó.
- **Secret file:** PostgreSQL official image hỗ trợ `POSTGRES_PASSWORD_FILE`. Compose mount secret ở `/run/secrets/db_password` cho service `db`; tránh nhúng mật khẩu trực tiếp vào YAML hoặc output nội suy.
- **Nội suy biến:** `${DB_NAME:-demo_db}` nghĩa là dùng giá trị được cung cấp, nếu thiếu hoặc rỗng thì dùng mặc định. Dấu `$$` trong healthcheck được Compose chuyển thành `$` để shell bên trong container đọc biến `POSTGRES_USER`/`POSTGRES_DB` tại thời điểm kiểm tra.
- **`restart: unless-stopped`:** Docker Engine có thể khởi động lại container khi tiến trình thoát. Một container còn chạy nhưng bị đánh dấu `unhealthy` **không tự động được restart** chỉ bởi healthcheck.

**Phân biệt `.env` và môi trường container:** `.env` được Compose sử dụng để nội suy các trường trong YAML; nó không mặc nhiên chuyển mọi biến vào container. Muốn đưa biến vào container cần khai báo qua `environment`, `env_file` hoặc cơ chế được hỗ trợ. Đối với dữ liệu nhạy cảm, ví dụ dùng secret mount thay vì giá trị mật khẩu trong `environment`.

### Chạy và kiểm chứng

Tại thư mục chứa `compose.yaml`, chạy:

~~~bash
docker compose version
docker compose config
docker compose up -d --wait
docker compose ps
~~~

`docker compose config` cho thấy cấu hình đã được nội suy và chuẩn hóa, rất hữu ích để phát hiện YAML sai, giá trị cổng không đúng hoặc biến chưa được khai báo. Chú ý: nếu cấu hình đưa mật khẩu trực tiếp vào biến môi trường, lệnh này có thể in giá trị đó ra terminal hoặc log được chia sẻ.

`docker compose up -d --wait` khởi động các service và đợi chúng đạt trạng thái running hoặc healthy theo healthcheck đã khai báo. Nếu bản Compose không hỗ trợ `--wait`, dùng `docker compose up -d` rồi kiểm tra bằng `docker compose ps` và log. Service `adminer` trong ví dụ không có healthcheck, nên trạng thái “running” của container chưa chắc giao diện web đã sẵn sàng phản hồi.

Trên máy chạy Docker, mở **http://localhost:8080**. Trong Adminer, chọn hệ PostgreSQL, server `db`, user `demo`, database `demo_db` và nhập mật khẩu từ `secrets/db_password.txt`. Tên `db` phân giải trong network container; host bên ngoài network này thường không phân giải được tên đó.

Có thể kiểm tra DB và xem log:

~~~bash
docker compose exec db pg_isready -U demo -d demo_db
docker compose logs --tail=100 db
~~~

Các lệnh trên giả định user và database là `demo`/`demo_db`. Nếu đổi biến ở `.env`, sửa đối số chẩn đoán tương ứng.

## 4. Cơ chế đối chiếu khi chạy lại `up`

| Trạng thái thực tế hoặc thay đổi | Hành vi dự kiến khi chạy `docker compose up -d` |
| --- | --- |
| Chưa có project | Tạo network, volume và container cần thiết; khởi động service theo phụ thuộc. |
| Service đang chạy và cấu hình/image hiện có không đổi | Có thể tái sử dụng container đang chạy. |
| Container của một service bị dừng | Khởi động lại container để phù hợp yêu cầu chạy service. |
| Ánh xạ cổng `adminer` bị đổi trong YAML/`.env` | Tạo lại container `adminer` với ánh xạ cổng mới. |
| Image hoặc cấu hình `db` đổi | Có thể tạo lại container DB nhưng vẫn gắn named volume hiện có. |
| Xóa service khỏi cấu hình | Container của định nghĩa cũ có thể trở thành orphan; cần quyết định dọn bằng `--remove-orphans`. |

Thử sửa `ADMINER_PORT=8080` trong `.env` thành `ADMINER_PORT=8081`, sau đó:

~~~bash
docker compose config
docker compose up -d
docker compose ps
~~~

Kết quả mong đợi: Adminer được xuất bản tại `127.0.0.1:8081` thay vì `127.0.0.1:8080`. Container Adminer có thể được tạo lại để thay đổi mapping; volume PostgreSQL vẫn được giữ. Nếu chỉ chạy `docker compose restart adminer` thì cấu hình cổng **không được cập nhật**, vì `restart` chỉ khởi động lại container đã có. Khi sửa YAML hoặc biến nội suy, sử dụng `up` để áp dụng mô hình mới.

Muốn chủ động dùng phiên bản image mới hơn từ registry, có thể chạy:

~~~bash
docker compose pull
docker compose up -d
~~~

Compose không tự kéo mọi image mới từ registry và áp dụng chúng chỉ vì có một bản image đã xuất hiện ở xa. Để tái tạo kết quả chính xác giữa các môi trường, nên pin phiên bản cụ thể hoặc digest thay cho tag `latest`. Dù image đã được pin, **nội dung runtime của volume và secret** vẫn là những đầu vào riêng cần chuẩn bị.

### Ba giới hạn dễ nhầm lẫn

1. **`depends_on` quản lý phụ thuộc lúc khởi động.** Nếu DB mất kết nối sau khi Adminer đã lên, `depends_on` không liên tục dừng, khởi động lại hoặc sửa ứng dụng thay ta. Ứng dụng cần timeout và retry kết nối hợp lý.
2. **`healthcheck` báo trạng thái, không tự sửa lỗi.** Container có thể `unhealthy` nhưng tiến trình PID 1 vẫn chạy. `restart: unless-stopped` không tự restart chỉ vì kết quả healthcheck thất bại.
3. **`up` là một lần áp dụng, không phải vòng điều khiển bất tận.** Chỉnh YAML không tự ảnh hưởng đến container đang chạy; phải thực thi lại `up`. Các thao tác tạo lại container có thể gây gián đoạn tạm thời, nhất là service có state.

## 5. Data volume tồn tại qua container mới, nhưng không tự thay đổi dữ liệu cũ

Named volume `pgdata` giúp dữ liệu PostgreSQL nằm ngoài vòng đời container. Thử thực hành khi dùng user/database mặc định:

~~~bash
docker compose exec db psql -U demo -d demo_db -c "CREATE TABLE IF NOT EXISTS compose_probe (id integer PRIMARY KEY);"
docker compose exec db psql -U demo -d demo_db -c "INSERT INTO compose_probe (id) VALUES (1) ON CONFLICT DO NOTHING;"
docker compose down
docker compose up -d --wait
docker compose exec db psql -U demo -d demo_db -c "SELECT * FROM compose_probe;"
~~~

Nếu giữ nguyên project và volume, truy vấn cuối cùng vẫn thấy hàng `id = 1`. Điều đó cho thấy **container và dữ liệu là hai vòng đời khác nhau**.

| Lệnh | Ảnh hưởng chính |
| --- | --- |
| `docker compose stop` | Dừng các container, giữ tài nguyên để chạy lại. |
| `docker compose start` | Khởi động các container đã được tạo trước đó, không cập nhật khai báo mới. |
| `docker compose up -d` | Áp dụng mô hình service hiện tại; có thể tạo hoặc tạo lại container nếu cần. |
| `docker compose down` | Xóa container và network do project tạo; mặc định **giữ named volume**. |
| `docker compose down --volumes` | Xóa thêm volume được Compose khai báo và anonymous volume liên quan; mất dữ liệu chưa sao lưu. |

**Lưu ý với PostgreSQL:** các biến `POSTGRES_USER`, `POSTGRES_DB` và mật khẩu khởi tạo của official image được dùng chủ yếu khi data directory **chưa có dữ liệu**. Thay đổi `DB_USER`, `DB_NAME` hay nội dung secret khi volume đã khởi tạo không tự sửa account, database hoặc password bên trong PostgreSQL. Muốn thay đổi phải thực hiện SQL, migration hay quy trình quản trị dữ liệu tương ứng; không xóa volume chỉ để ép khởi tạo lại khi còn dữ liệu cần giữ.

Vì vậy, một Compose file tái sử dụng được giúp tái tạo **topology và cấu hình chạy** của stack. Nó không tự tái tạo đúng schema, dữ liệu, tài khoản hiện có hay bảo đảm việc migration đã diễn ra.

## 6. Chẩn đoán khi trạng thái thực tế khác mong muốn

Quan sát từ cấu hình đã nội suy đến tài nguyên đang chạy:

~~~bash
docker compose config --services
docker compose config
docker compose ps --all
docker compose logs --tail=100 db
docker compose logs --tail=100 adminer
~~~

| Triệu chứng | Cần kiểm tra | Cách xử lý |
| --- | --- | --- |
| YAML lỗi hoặc biến không được nội suy như mong đợi | `docker compose config` | Rà soát indent, cú pháp `${VAR}`, `.env` và biến shell. |
| Không tìm thấy file secret | `secrets/db_password.txt` và đường dẫn trong YAML | Tạo file đúng đường dẫn rồi chạy `up` lại; không đưa mật khẩu vào Git. |
| Cổng host `8080` bị chiếm | Thông báo `up`, `docker compose ps` | Đổi `ADMINER_PORT` sang cổng còn trống rồi `up` lại. |
| `db` báo unhealthy | `docker compose logs db`, `pg_isready` | Kiểm tra quá trình DB khởi tạo, volume, tài nguyên và mật khẩu. |
| Adminer không kết nối được DB | `ADMINER_DEFAULT_SERVER`, network, log DB | Dùng server `db` từ container; kiểm tra DB đang chạy và tài khoản thực tế. |
| Đổi Compose file nhưng cổng vẫn cũ | `docker compose config` so với `ps` | Chạy `docker compose up -d`; `restart` không áp dụng YAML mới. |
| Xóa service trong YAML nhưng container vẫn còn | Danh sách orphan và tên project | Nếu chắc chắn không cần, chạy `docker compose up -d --remove-orphans`. |
| Đổi mật khẩu trong secret mà đăng nhập vẫn thất bại | Có dữ liệu PostgreSQL cũ trong volume không? | Quản trị mật khẩu bằng SQL/quy trình DB thay vì xóa dữ liệu. |

Đừng chia sẻ log hoặc output `docker compose config` nếu chúng chứa thông tin nhạy cảm. Khi có nhiều môi trường, xác minh tên project và những tệp `-f` được sử dụng trước khi kết luận một container thuộc stack nào.

## 7. Bài tập kiểm tra hiểu biết

1. **Dựng stack.** Chạy `config`, `up -d --wait`, `ps` và giải thích vì sao Adminer gọi được `db:5432` dù DB không có `ports`.
2. **Thay đổi trạng thái mong muốn.** Đổi `ADMINER_PORT` thành `8081`, chạy lại `up`, xác định service nào phải áp dụng lại cấu hình và kiểm tra địa chỉ web mới.
3. **Tạo sai lệch runtime.** Chạy `docker compose stop adminer`; xem `ps`; rồi chạy `docker compose up -d`. Giải thích vì sao Adminer được khởi động lại.
4. **Kiểm tra tính bền vững.** Tạo bảng/hàng `compose_probe`, chạy `down` rồi `up`, xác nhận dữ liệu còn. So sánh hậu quả nếu dùng `down --volumes`.
5. **Phân tích sự cố.** Nếu DB chuyển sang unhealthy sau khi Adminer đã khởi động, chỉ ra giới hạn của `depends_on`, `healthcheck` và `restart`. Đề xuất ít nhất một biện pháp ở tầng ứng dụng để xử lý kết nối bị đứt.

**Tiêu chí đạt:** đọc được mô hình khai báo và phụ thuộc; dự đoán khi nào Compose giữ, tạo hoặc tạo lại container; phân biệt running và healthy; hiểu sự khác nhau giữa vòng đời container và volume; dùng đúng lệnh quan sát/áp dụng khi YAML lệch với runtime.

Khi dọn lab nhưng muốn **giữ dữ liệu**, dùng `docker compose down`. Chỉ dùng `docker compose down --volumes` nếu chủ ý xóa toàn bộ dữ liệu thử nghiệm.

## Ghi nhớ

Docker Compose giúp khai báo và chạy lại stack nhiều container một cách nhất quán qua `services`, `networks`, `volumes`, biến môi trường, secret, healthcheck và phụ thuộc. `docker compose up` đưa các tài nguyên của project về gần trạng thái được khai báo **tại thời điểm chạy lệnh**. Vận hành đáng tin cậy vẫn đòi hỏi quản trị dữ liệu, bảo vệ secret, kiểm tra log/health, cơ chế ứng dụng tự phục hồi và quy trình cập nhật image phù hợp.
