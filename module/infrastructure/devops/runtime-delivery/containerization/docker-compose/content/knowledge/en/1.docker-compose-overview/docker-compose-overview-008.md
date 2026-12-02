# Tổng quan Docker Compose

## Điều kiện tiên quyết và lộ trình thực hành Compose

Docker Compose là công cụ khai báo và vận hành **ứng dụng gồm nhiều container** bằng một tệp cấu hình YAML. Thay vì chạy riêng từng lệnh `docker run` để tạo ứng dụng, cơ sở dữ liệu, network và volume, ta mô tả các thành phần dưới dạng **service**, sau đó dùng `docker compose` để khởi tạo và quản lý cả stack.

Trong module **DEVOPS_DOCKER_COMPOSE**, mục tiêu không dừng ở việc chạy một tệp `compose.yaml`. Người học cần biết cách dựng lại môi trường phát triển hoặc kiểm thử tích hợp, tổ chức service–network–volume, truyền biến môi trường, chờ service sẵn sàng bằng healthcheck, quản lý secret và dữ liệu bền vững, cũng như chẩn đoán các sự cố khi chạy.

Bài này làm rõ những kiến thức và công cụ cần chuẩn bị, đề xuất thứ tự học, đồng thời cung cấp một bài thực hành nền tảng có thể chạy từ đầu đến cuối. Stack ví dụ gồm **API Python** và **PostgreSQL**: API kết nối cơ sở dữ liệu qua mạng nội bộ Compose; PostgreSQL lưu dữ liệu trong named volume; cả hai dùng healthcheck; mật khẩu đi qua secret dạng tệp.

### 1. Những kiến thức cần có trước khi bắt đầu

| Kiến thức | Cần hiểu ở mức nào? | Liên hệ với Compose |
|---|---|---|
| Container và image | Image là khuôn mẫu; container là tiến trình chạy từ image | `image`, `build`, vòng đời container |
| Dockerfile | Biết `FROM`, `WORKDIR`, `COPY`, `RUN`, `CMD` | Compose có thể build image của service |
| Cổng mạng và địa chỉ | Phân biệt cổng trong container, cổng trên máy host và `localhost` | `ports`, kết nối service với service |
| Hệ thống tệp | Hiểu dữ liệu trong lớp ghi của container có thể mất khi container bị thay thế | `volumes`, bind mount, dữ liệu bền vững |
| YAML | Biết thụt dòng bằng dấu cách, mapping, list và chuỗi | Cấu trúc `compose.yaml` phụ thuộc chính xác vào YAML |
| Biến môi trường | Biết tên biến, giá trị, phạm vi của tiến trình và tệp `.env` | Tách cấu hình khỏi image |
| Terminal | Chạy lệnh, chuyển thư mục, xem mã thoát và log | Kiểm tra, khởi động, dừng và sửa lỗi stack |

Người mới không cần thành thạo Kubernetes hay viết ứng dụng phức tạp. Tuy nhiên, nên thực hành một container đơn trước: `docker run --rm hello-world`, xem kết quả rồi giải thích được Docker client đã yêu cầu Docker Engine làm gì.

### 2. Chuẩn bị máy và kiểm tra môi trường

Chọn một trong hai cách cài Docker phù hợp với hệ điều hành:

- **Windows/macOS:** Docker Desktop, bật chế độ **Linux containers**. Trên Windows dùng backend WSL 2 khi được hỗ trợ, đồng thời bật các khả năng ảo hóa cần thiết.
- **Linux:** Docker Engine và **Docker Compose plugin** (Compose v2). Tài liệu này dùng lệnh `docker compose` có dấu cách, không dùng CLI `docker-compose` v1 đã cũ.

Cần có kết nối Internet cho lần tải image và package đầu tiên, trình soạn thảo hỗ trợ UTF-8/YAML, một thư mục dự án có quyền ghi và cổng TCP **8000** chưa bị chương trình khác sử dụng. Với bài thực hành hai service, nên dành vài GB dung lượng trống và khoảng 4 GB RAM khả dụng trở lên; máy yếu hơn vẫn có thể chạy nhưng khởi tạo image/database chậm hơn. Cấu hình tài nguyên là gợi ý cho lab, không phải điều kiện kỹ thuật cố định của Compose.

Mở terminal và kiểm tra:

```bash
docker version
docker compose version
docker info
docker run --rm hello-world
```

**Kỳ vọng:** `docker version` hiện thông tin client và server; `docker compose version` trả về Compose v2; `docker info` truy cập được Docker daemon; `hello-world` chạy thành công và tự xóa container khi kết thúc.

Nếu thấy `Cannot connect to the Docker daemon`, hãy kiểm tra Docker Desktop/daemon đang chạy và Docker context hiện tại trước khi sửa YAML. Nếu `docker compose` không được nhận diện, cần cài hoặc cập nhật **Compose plugin**. Lỗi không thể kéo image thường liên quan kết nối mạng, registry hoặc proxy; lỗi quyền truy cập socket trên Linux liên quan cấu hình quyền dùng Docker Engine. Không khắc phục lỗi quyền bằng cách tùy tiện cấp quyền rộng cho toàn bộ hệ thống.

### 3. Tư duy đúng trước khi viết `compose.yaml`

Compose mô tả **trạng thái mong muốn** của một ứng dụng trong một project. Các thực thể cốt lõi có vai trò khác nhau:

| Thành phần | Vai trò | Câu hỏi nên đặt ra |
|---|---|---|
| `services` | Định nghĩa container cần chạy, image/build, lệnh, cấu hình | Có những tiến trình nào và mỗi tiến trình làm việc gì? |
| `networks` | Cho phép các service giao tiếp theo tên service | Service nào cần nhìn thấy nhau? |
| `volumes` | Tách dữ liệu cần lưu khỏi vòng đời container | Dữ liệu nào phải còn sau khi container bị thay thế? |
| `environment` | Truyền cấu hình vào tiến trình trong container | Giá trị này có khác giữa các môi trường không? |
| `secrets` | Gắn dữ liệu nhạy cảm dưới dạng tệp cho service cần dùng | Service nào thực sự cần đọc bí mật này? |
| `healthcheck` | Kiểm tra mức sẵn sàng theo điều kiện được định nghĩa | Làm sao biết tiến trình đã phục vụ được yêu cầu? |
| `depends_on` | Điều phối thứ tự và điều kiện khởi tạo service | Service phụ thuộc cần đạt trạng thái nào trước khi bắt đầu? |

Ví dụ quan trọng: API gọi `db:5432` vì **`db` là tên service được phân giải bằng DNS trong network của Compose**. `localhost` bên trong container API chỉ trỏ về **chính container API**, không trỏ về container PostgreSQL hay máy host. Trường `ports` chỉ cần khi muốn công bố cổng cho bên ngoài network Compose; việc API truy cập database nội bộ không đòi hỏi publish cổng database ra host.

`depends_on` với điều kiện `service_healthy` có thể chờ database vượt healthcheck khi khởi động. Nó **không** thay thế chiến lược xử lý mất kết nối và thử lại trong ứng dụng sau khi hệ thống đã chạy. Tương tự, healthcheck tốt phải kiểm tra điều kiện ứng dụng thực sự cần, thay vì chỉ kiểm tra PID còn tồn tại.

### 4. Bài lab: dựng stack API + PostgreSQL

Tạo thư mục `compose-lab` và các tệp bên dưới. Các tệp được lưu dưới dạng **UTF-8 không có BOM**; YAML dùng dấu cách, không dùng tab.

```text
compose-lab/
├── compose.yaml
├── .env
├── .gitignore
├── secrets/
│   └── db_password.txt
└── api/
    ├── Dockerfile
    ├── requirements.txt
    └── app.py
```

#### 4.1. Cấu hình biến môi trường và secret

Tạo `.env`:

```dotenv
POSTGRES_DB=compose_lab
POSTGRES_USER=labuser
```

Tạo `secrets/db_password.txt` chứa **một dòng** mật khẩu mẫu chỉ dùng cho lab:

```text
compose-lab-local-password
```

Thêm `.gitignore` để tránh vô tình commit cấu hình local và bí mật:

```gitignore
.env
secrets/
```

Trong project thực tế, nên đưa tệp `.env.example` chỉ chứa tên biến và giá trị giả vào repository; mỗi thành viên tự tạo `.env` và secret riêng. Compose tự dùng `.env` trong ngữ cảnh project để **thay thế biểu thức `${...}` khi xử lý cấu hình**. Việc có một giá trị trong `.env` không tự động làm biến ấy xuất hiện bên trong mọi container: phải khai báo qua `environment` hoặc `env_file` cho service cần dùng. Secret khai báo ở top-level cũng chỉ được mount vào service được cấp quyền trong `secrets` của service đó.

#### 4.2. Viết ứng dụng API nhỏ

Tạo `api/requirements.txt`:

```text
psycopg[binary]==3.2.9
```

Tạo `api/app.py`:

```python
import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import psycopg


def check_database():
    password = Path(os.environ["DB_PASSWORD_FILE"]).read_text(
        encoding="utf-8"
    ).strip()
    with psycopg.connect(
        host=os.environ["DB_HOST"],
        dbname=os.environ["DB_NAME"],
        user=os.environ["DB_USER"],
        password=password,
        connect_timeout=3,
    ) as conn:
        with conn.cursor() as cursor:
            cursor.execute("SELECT current_database()")
            return cursor.fetchone()[0]


class Handler(BaseHTTPRequestHandler):
    def respond(self, status, data):
        body = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path not in ("/", "/health"):
            return self.respond(404, {"error": "not found"})

        try:
            database_name = check_database()
        except Exception as exc:
            self.log_error("Database unavailable: %s", exc)
            return self.respond(503, {"status": "unhealthy"})

        if self.path == "/health":
            return self.respond(200, {"status": "ok"})
        return self.respond(200, {
            "message": "Docker Compose da san sang",
            "database": database_name,
        })


if __name__ == "__main__":
    ThreadingHTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
```

Endpoint `/health` trả **HTTP 200** khi API truy vấn được database, trả **HTTP 503** khi kết nối lỗi. Đây là kiểm tra phục vụ đúng nhu cầu của bài lab. Trong ứng dụng sản xuất, cần cân nhắc chi phí healthcheck và phân biệt readiness/liveness để không biến gián đoạn ngắn của database thành vòng lặp khởi động lại không cần thiết.

Tạo `api/Dockerfile`:

```dockerfile
FROM python:3.12-slim

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY app.py .

EXPOSE 8000
CMD ["python", "app.py"]
```

Image Python được dùng để chạy code; `psycopg` là thư viện client PostgreSQL. Mỗi lần thay đổi `app.py`, cần build lại image để đưa code mới vào container theo cấu hình hiện tại.

#### 4.3. Viết cấu hình Compose

Tạo `compose.yaml`:

```yaml
name: compose-lab

services:
  db:
    image: postgres:16-alpine
    environment:
      POSTGRES_DB: ${POSTGRES_DB:-compose_lab}
      POSTGRES_USER: ${POSTGRES_USER:-labuser}
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password
    volumes:
      - db_data:/var/lib/postgresql/data
    networks:
      - backend
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U \"$$POSTGRES_USER\" -d \"$$POSTGRES_DB\""]
      interval: 5s
      timeout: 3s
      retries: 12
      start_period: 15s

  api:
    build:
      context: ./api
    environment:
      DB_HOST: db
      DB_NAME: ${POSTGRES_DB:-compose_lab}
      DB_USER: ${POSTGRES_USER:-labuser}
      DB_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password
    depends_on:
      db:
        condition: service_healthy
    ports:
      - "127.0.0.1:8000:8000"
    networks:
      - backend
    healthcheck:
      test: ["CMD", "python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=2)"]
      interval: 10s
      timeout: 3s
      retries: 3
      start_period: 10s

networks:
  backend:

volumes:
  db_data:

secrets:
  db_password:
    file: ./secrets/db_password.txt
```

Hãy nhận diện từng quyết định trong cấu hình:

1. `db` dùng image PostgreSQL có sẵn; `api` được build từ Dockerfile trong thư mục `api`.
2. Cả hai service nằm trên network `backend`; API dùng `DB_HOST=db` để truy cập PostgreSQL qua cổng nội bộ mặc định 5432.
3. Chỉ API publish cổng `8000`, được bind vào `127.0.0.1` trên máy host để giảm khả năng truy cập ngoài máy khi thực hành.
4. Named volume `db_data` gắn vào thư mục dữ liệu PostgreSQL, nhờ đó việc xóa và tạo lại container không mặc nhiên xóa dữ liệu.
5. PostgreSQL đọc mật khẩu qua `POSTGRES_PASSWORD_FILE`; API đọc cùng secret qua đường dẫn `DB_PASSWORD_FILE`. Compose mount secret tại `/run/secrets/db_password` trong từng service đã khai báo.
6. `depends_on` chờ `db` được đánh giá `healthy` trước khi bắt đầu `api`. Healthcheck của API kiểm thử truy vấn database thông qua `/health`.

Ký hiệu `$$POSTGRES_USER` và `$$POSTGRES_DB` trong chuỗi healthcheck có chủ đích: `$$` giữ lại ký tự `$` sau bước nội suy của Compose, để shell **trong container `db`** đọc các biến môi trường ở thời điểm kiểm tra. Nếu viết một `$` trực tiếp, Compose có thể cố thay thế biến ở máy host.

**Phạm vi bảo mật:** secret dạng tệp trong Docker Compose local giúp tránh đưa mật khẩu thẳng vào `environment` và giới hạn service nào được mount tệp. Nó không tự tạo hệ thống quản lý secret tập trung hoặc tự động xoay vòng mật khẩu. Dữ liệu bí mật trong tệp nguồn phải được bảo vệ bằng quyền tệp, quy trình phân phối và kho secret phù hợp với môi trường thực tế.

#### 4.4. Kiểm tra, khởi động và xác nhận stack

Trong thư mục `compose-lab`, chạy theo thứ tự:

```bash
docker compose config --quiet
docker compose config --services
docker compose up -d --build
docker compose ps
docker compose logs --tail=50 db api
```

- `config --quiet` kiểm tra cú pháp và cách Compose diễn giải cấu hình; lệnh chỉ kiểm tra cấu hình, **không chứng minh ứng dụng sẽ chạy đúng**.
- `config --services` phải liệt kê `db` và `api`.
- `up -d --build` tạo/build image cần thiết, network, volume và container rồi chạy ở chế độ nền.
- `ps` cho biết trạng thái từng container và, khi healthcheck đã chạy, thông tin `healthy`/`unhealthy`.
- `logs` cho phép kiểm tra lỗi khởi tạo ứng dụng hoặc database.

Sau khi `api` sẵn sàng, truy cập bằng trình duyệt hoặc terminal:

```bash
curl http://127.0.0.1:8000/
curl http://127.0.0.1:8000/health
```

Trên Windows PowerShell phiên bản có alias `curl`, có thể gọi `curl.exe` để nhận hành vi CLI tương đương. Kết quả mong đợi ở `/` có trường `database` là `compose_lab`; `/health` trả `{"status": "ok"}`. Nếu container vừa khởi động, có thể cần kiểm tra lại `docker compose ps` sau vài giây vì healthcheck chạy theo chu kỳ.

#### 4.5. Kiểm chứng dữ liệu bền vững

Tạo và ghi một bảng nhỏ trong PostgreSQL:

```bash
docker compose exec db psql -U labuser -d compose_lab -c "CREATE TABLE IF NOT EXISTS demo (id integer PRIMARY KEY, note text NOT NULL);"
docker compose exec db psql -U labuser -d compose_lab -c "INSERT INTO demo (id, note) VALUES (1, 'ghi ben vung') ON CONFLICT (id) DO UPDATE SET note = EXCLUDED.note;"
docker compose exec db psql -U labuser -d compose_lab -c "SELECT * FROM demo;"
```

Các lệnh này giả định giữ nguyên `POSTGRES_DB=compose_lab` và `POSTGRES_USER=labuser` trong `.env`; nếu đổi hai giá trị đó, hãy dùng tên tương ứng khi gọi `psql`. Tiếp theo, dừng và xóa container/network của project rồi dựng lại:

```bash
docker compose down
docker compose up -d
docker compose exec db psql -U labuser -d compose_lab -c "SELECT * FROM demo;"
```

**Kỳ vọng:** bản ghi `1 | ghi ben vung` vẫn còn. Lý do là `docker compose down` mặc định không xóa named volume `db_data`. Trong lab, chỉ khi thực sự muốn xóa dữ liệu đã lưu và khởi tạo database từ đầu, mới chạy:

```bash
docker compose down -v
```

**Cảnh báo:** tùy chọn `-v` xóa các named volume do Compose khai báo cho project và các anonymous volume gắn với container được xóa; dữ liệu trong đó có thể không khôi phục được nếu không có bản sao lưu. Không dùng lệnh này trên project chứa dữ liệu cần giữ.

Một điểm dễ gặp: các biến `POSTGRES_USER`, `POSTGRES_DB` và mật khẩu khởi tạo chủ yếu được PostgreSQL entrypoint sử dụng **khi thư mục dữ liệu còn trống**. Đổi `.env` hoặc secret sau khi volume đã được khởi tạo không tự đổi tên database, user hay mật khẩu đang có. Với hệ thống cần giữ dữ liệu, hãy thực hiện migration/lệnh SQL quản trị phù hợp thay vì xóa volume.

### 5. Lộ trình thực hành đề xuất

Không nên học tất cả tùy chọn Compose cùng lúc. Lộ trình sau đi từ một service tối giản đến stack nhiều service có khả năng tái tạo và kiểm thử:

| Chặng | Nội dung cần thực hành | Tiêu chí hoàn thành |
|---|---|---|
| **0. Kiểm tra công cụ** | Xác minh Docker Engine, Compose plugin, image pull và terminal | `docker compose version`, `docker info`, `hello-world` thành công |
| **1. Một service** | Khai báo `image` hoặc `build`, `ports`, `command`; chạy `up`, xem `ps` và `logs` | Dùng một lệnh Compose để bật/tắt được ứng dụng đơn |
| **2. Nhiều service và network** | Thêm database hoặc cache; gọi nhau qua tên service; phân biệt cổng nội bộ và cổng host | API gọi được `db:5432` mà không publish cổng DB |
| **3. Cấu hình theo môi trường** | Dùng `.env`, `${VAR}`, `environment`; kiểm tra `docker compose config` | Giải thích được biến nào được Compose nội suy và biến nào vào container |
| **4. Dữ liệu bền vững** | Dùng named volume; so sánh `down` và `down -v`; nhận diện bind mount | Tạo lại container mà dữ liệu DB vẫn còn |
| **5. Phụ thuộc và sức khỏe** | Viết healthcheck, `depends_on: condition: service_healthy`; gây lỗi kết nối | Nhìn thấy `healthy`/`unhealthy`, biết dùng log để tìm nguyên nhân |
| **6. Secret và kiểm thử tích hợp** | Mount secret, tránh hardcode; gọi endpoint API và xác nhận DB thực sự hoạt động | Khởi tạo stack mới từ cấu hình, secret local và một lệnh kiểm thử |
| **7. Tái tạo và xử lý sự cố** | Build lại, kéo image, xóa/recreate container, đọc cấu hình hiệu lực | Một người khác có thể dựng và chẩn đoán cùng stack theo hướng dẫn |

Khi hoàn thành chặng 7, có thể mở rộng lên worker xử lý hàng đợi, Redis, message broker, cấu hình nhiều profile (`profiles`), bind mount source code để phát triển nhanh, hoặc pipeline CI chạy integration test. Mỗi phần mở rộng nên có một mục tiêu đo được và cách kiểm tra độc lập.

### 6. Các lệnh cần sử dụng thành thạo

| Lệnh | Tác dụng thường dùng |
|---|---|
| `docker compose config` | Hiển thị cấu hình sau nội suy, hỗ trợ phát hiện cấu hình sai |
| `docker compose up -d --build` | Build khi cần và khởi chạy các service ở chế độ nền |
| `docker compose ps` | Xem container, trạng thái, cổng publish |
| `docker compose logs -f api` | Theo dõi log của service `api`; nhấn Ctrl+C để dừng xem log |
| `docker compose exec db sh` | Mở shell trong container `db` đang chạy |
| `docker compose run --rm api ...` | Tạo container chạy tác vụ một lần từ cấu hình service `api` |
| `docker compose restart api` | Khởi động lại container của service `api` hiện tại |
| `docker compose stop` | Dừng container nhưng giữ tài nguyên project để chạy lại |
| `docker compose down` | Xóa container và network do Compose tạo, mặc định giữ named volume |
| `docker compose down -v` | Dọn cả volume của project khi có chủ đích xóa dữ liệu lab |

`docker compose run` tạo container cho tác vụ một lần, có hành vi khác `exec` (chạy lệnh bên trong container đang có). Nếu mục tiêu là kiểm tra tiến trình đang phục vụ request, ưu tiên `exec`; nếu chạy migration/test job độc lập, cân nhắc `run --rm` và hiểu tác động lên service phụ thuộc.

### 7. Kịch bản lỗi điển hình và cách điều tra

| Dấu hiệu | Nguyên nhân thường gặp | Cách kiểm tra hoặc xử lý |
|---|---|---|
| `docker compose` không tìm thấy | Compose plugin chưa được cài, CLI sai phiên bản | Kiểm tra `docker compose version`, cài/đổi phiên bản plugin phù hợp |
| Không kết nối được daemon | Docker Engine chưa chạy, context sai hoặc thiếu quyền | Xem `docker info`, trạng thái Desktop/daemon và quyền truy cập |
| YAML parse error hoặc biến rỗng | Sai thụt dòng, dùng tab, biến chưa khai báo | `docker compose config`; kiểm tra `.env` và chính tả khóa YAML |
| API báo `connection refused` tới DB | Dùng `localhost`, sai host/port hoặc DB chưa sẵn sàng | Dùng `DB_HOST=db`, xem `docker compose ps` và `logs db` |
| API trạng thái `unhealthy` | `/health` trả mã lỗi; DB lỗi hoặc secret không khớp | `docker compose logs api db`, kiểm tra secret được mount và thông số kết nối |
| `port is already allocated` | Cổng 8000 trên host đang được dùng | Dừng tiến trình chiếm cổng hoặc đổi vế trái `127.0.0.1:8001:8000` |
| DB mất dữ liệu | Dùng `down -v`, ghi ngoài volume hoặc đổi project/volume | Kiểm tra `volumes` và tên project; khôi phục backup nếu đã xóa dữ liệu |
| Đổi secret nhưng DB từ chối mật khẩu | PostgreSQL đã khởi tạo user với mật khẩu cũ trong volume | Quản trị user/mật khẩu trong DB; không kỳ vọng biến khởi tạo tự cập nhật |
| API vẫn chạy code cũ | Code được `COPY` vào image nhưng chưa build lại | `docker compose up -d --build api` rồi kiểm tra log |

Khi sự cố xảy ra, đi từ **cấu hình hiệu lực** (`config`) đến **trạng thái container** (`ps`), **log** (`logs`) và cuối cùng là **lệnh kiểm tra bên trong container** (`exec`). Phân biệt ba vấn đề: Compose đọc được tệp nhưng không tạo được tài nguyên; container chạy nhưng service chưa healthy; service healthy nhưng kết quả nghiệp vụ không đúng. Ba vấn đề đó cần cách sửa khác nhau.

### 8. Tiêu chí tự đánh giá sau bài học

Hãy thử thực hiện lại bài lab trong một thư mục mới hoặc trên một máy khác với các tệp cấu hình, mã nguồn và secret local được tạo đúng hướng dẫn:

1. Giải thích được vì sao API dùng `db` để kết nối PostgreSQL, và vì sao PostgreSQL không cần trường `ports`.
2. Chạy thành công `docker compose config --quiet` và `docker compose up -d --build`; xác nhận `/` trả tên database và `/health` trả HTTP 200.
3. Chỉ ra chỗ sử dụng `environment`, `.env`, `secrets`, `networks`, `volumes`, `healthcheck` và `depends_on` trong `compose.yaml`.
4. Tạo một bản ghi, chạy `down` rồi `up` và chứng minh dữ liệu vẫn tồn tại.
5. Cố ý đổi `DB_HOST` thành một tên không tồn tại, quan sát triệu chứng, dùng `ps`/`logs` để chẩn đoán rồi khôi phục cấu hình.
6. Diễn giải vì sao phải bảo vệ secret và vì sao `down -v` cần được dùng có chủ đích.

Đạt các tiêu chí trên nghĩa là đã có nền tảng để thực hành Docker Compose trong phát triển và kiểm thử tích hợp: một stack có thể dựng lại, kiểm tra được phụ thuộc và tình trạng hoạt động, bảo vệ dữ liệu cần lưu, đồng thời có quy trình điều tra khi service không chạy đúng. Trước khi dùng cho production, cần bổ sung kế hoạch backup/restore, giám sát, giới hạn tài nguyên, quản trị secret và chính sách cập nhật image phù hợp với hệ thống đích.
