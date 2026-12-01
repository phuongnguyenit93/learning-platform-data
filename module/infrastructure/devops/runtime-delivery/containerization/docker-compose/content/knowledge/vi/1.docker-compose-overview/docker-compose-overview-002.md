# Phân biệt Docker Engine, Docker CLI, Dockerfile và Docker Compose

Khi bắt đầu với Docker, bốn tên gọi **Docker Engine**, **Docker CLI**, **Dockerfile** và **Docker Compose** thường xuất hiện trong cùng một quy trình. Chúng liên quan chặt chẽ nhưng đảm nhiệm những việc khác nhau: có thành phần **thực thi container**, thành phần **gửi lệnh**, một **tệp hướng dẫn tạo image**, và một **công cụ khai báo, vận hành cả ứng dụng gồm nhiều container**.

Trong chương **Tổng quan Docker Compose**, việc phân biệt đúng bốn thành phần này là nền tảng để dùng Compose khai báo §services§, §networks§, §volumes§, biến môi trường và §healthcheck§; dựng lại môi trường phát triển/kiểm thử tích hợp; xử lý phụ thuộc, dữ liệu bền vững, secrets và lỗi khi chạy.

## 1. Nhìn nhanh: mỗi thành phần trả lời câu hỏi gì?

| Thành phần | Bản chất | Câu hỏi chính | Ví dụ |
|---|---|---|---|
| **Docker Engine** | Nền tảng chạy container, cung cấp daemon và API | *Ai thực sự tạo, chạy, dừng, kết nối và quản lý container?* | Docker daemon (§dockerd§) quản lý container, image, network, volume. |
| **Docker CLI** | Công cụ dòng lệnh làm **client** của Docker Engine | *Tôi ra lệnh cho Docker như thế nào?* | §docker build§, §docker run§, §docker ps§, §docker logs§. |
| **Dockerfile** | Tệp văn bản mô tả các bước **build image** | *Image ứng dụng được tạo từ những gì?* | §FROM§, §WORKDIR§, §COPY§, §RUN§, §CMD§. |
| **Docker Compose** | Công cụ và mô hình cấu hình khai báo **ứng dụng nhiều service** | *Các container của ứng dụng cần được dựng và vận hành cùng nhau ra sao?* | §compose.yaml§, §docker compose up§, §docker compose down§. |

Điểm mấu chốt: **Dockerfile tạo ra công thức của image; Docker Engine chạy container từ image; Docker CLI và Docker Compose là hai cách yêu cầu Docker Engine thực hiện công việc.** Compose V2 thường được phân phối dưới dạng plugin của Docker CLI, được gọi bằng cú pháp §docker compose§.

### Image và container có khác nhau không?

- **Image** là gói bất biến theo nghĩa sử dụng thông thường, chứa filesystem, metadata và cấu hình mặc định để khởi tạo container. Image được build từ Dockerfile hoặc tải từ registry.
- **Container** là một phiên bản đang được tạo/chạy từ image, có trạng thái runtime, cấu hình môi trường và lớp ghi riêng. Một image có thể khởi tạo nhiều container.
- **Volume** tách dữ liệu cần giữ lâu dài khỏi vòng đời của container. Xóa và tạo lại container không mặc nhiên xóa named volume.

Một cách nhớ: Dockerfile mô tả **cách đóng gói**; Docker Engine thực hiện **việc chạy**; Docker CLI là **tay điều khiển**; Docker Compose mô tả **cả hệ thống cần chạy**.

## 2. Từng thành phần hoạt động như thế nào?

### 2.1. Docker Engine: bộ máy phía sau

Docker Engine là nền tảng container gồm API và daemon §dockerd§; các cơ chế runtime/build liên quan được dùng để thực thi yêu cầu. Engine chịu trách nhiệm quản lý vòng đời container, image, network và volume. Ví dụ, khi người dùng chạy §docker run§, Docker CLI chuyển yêu cầu đến Engine; Engine mới là nơi tạo và khởi động container.

Thông thường, CLI giao tiếp với Engine qua một Docker socket cục bộ; cũng có thể dùng Docker context để làm việc với Engine từ xa. Trên Docker Desktop, CLI có thể chạy trên máy người dùng trong khi Docker Engine cho Linux container chạy bên trong môi trường Linux do Docker Desktop quản lý.

Nếu Docker CLI đã cài nhưng không kết nối được Docker daemon, các lệnh cần Engine như §docker ps§ hoặc §docker compose up§ vẫn sẽ thất bại. Cài công cụ ra lệnh không đồng nghĩa có một Engine hoạt động.

### 2.2. Docker CLI: nơi người dùng gửi lệnh

Docker CLI là chương trình §docker§, nhận tham số và gọi Docker Engine API. Một số nhóm lệnh điển hình:

```bash
docker version                 # Kiểm tra phiên bản client và server (Engine)
docker image ls                # Liệt kê image
docker build -t demo-api ./api # Yêu cầu build image từ thư mục ./api
docker run --rm demo-api       # Tạo/chạy một container từ image
docker ps                      # Liệt kê container đang chạy
docker logs <container-name>   # Xem log của một container
```

§docker build§ sử dụng cơ chế build (thường là BuildKit trong các phiên bản Docker hiện đại); §docker run§ là yêu cầu chạy container. Hai thao tác này liên quan nhưng không phải một.

Docker CLI có thể quản lý container riêng lẻ và các tài nguyên khác, song khi ứng dụng có API, database, cache, network và volume, việc tự nhập nhiều lệnh §docker run§ dễ dẫn đến cấu hình khó lặp lại. Đó là vấn đề Compose giải quyết.

### 2.3. Dockerfile: chỉ dẫn build image

Dockerfile là **tệp đầu vào của quá trình build**, không phải một chương trình chạy container và cũng không phải cấu hình của toàn bộ stack.

Ví dụ Dockerfile cho ứng dụng Python:

```dockerfile
FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY app.py .
EXPOSE 8000
CMD ["python", "app.py"]
```

Ý nghĩa các lệnh thường gặp:

| Chỉ thị | Tác dụng |
|---|---|
| §FROM§ | Chọn base image. |
| §WORKDIR§ | Đặt thư mục làm việc khi build và chạy. |
| §COPY§ | Chép tệp từ build context vào image. |
| §RUN§ | Chạy lệnh **trong lúc build** (ví dụ cài thư viện). |
| §ENV§ | Đặt giá trị môi trường mặc định trong image (tránh ghi secrets vào đây). |
| §EXPOSE§ | Ghi nhận cổng ứng dụng dự kiến lắng nghe; **không** tự công bố cổng ra máy host. |
| §CMD§ | Đặt lệnh mặc định khi container được khởi chạy; có thể bị ghi đè lúc chạy. |

Lệnh §docker build -t demo-api ./api§ đọc Dockerfile trong build context §./api§ để tạo image có tag §demo-api§. Muốn chạy image đó vẫn cần §docker run§ hoặc một công cụ như Compose yêu cầu Engine tạo container.

Một Dockerfile có thể được nhiều cấu hình Compose sử dụng; ngược lại, Compose có thể dùng image có sẵn từ registry mà không cần Dockerfile.

### 2.4. Docker Compose: mô tả và vận hành một ứng dụng

Docker Compose khai báo **trạng thái mong muốn của một ứng dụng nhiều service** trong tệp YAML thường đặt tên §compose.yaml§ (tên §docker-compose.yml§ cũng được hỗ trợ). Mỗi service xác định container chạy image nào, cần biến môi trường nào, nối network ra sao, mount volume nào, có healthcheck và phụ thuộc nào.

Ví dụ khung cấu hình:

```yaml
services:
  api:
    build: ./api
    ports:
      - "8080:8000"
  db:
    image: postgres:17-alpine
volumes: {}
```

Khi chạy §docker compose up§, Compose đọc cấu hình, xác định image cần pull/build, tạo network/volume phù hợp, rồi yêu cầu Docker Engine tạo và khởi động các container. Compose cũng có lệnh xem trạng thái, log, thực thi lệnh trong service và thu dọn stack.

**Compose không phải Docker Engine và không thay thế daemon**: nếu Engine không sẵn sàng, Compose không thể tự chạy container. Compose cũng không mặc nhiên là một nền tảng điều phối nhiều host như Kubernetes; mục tiêu phổ biến là mô tả và vận hành một ứng dụng trên một Docker Engine/host phục vụ phát triển, kiểm thử và các triển khai phù hợp.

Trong Compose V2, dùng **§docker compose§** (có dấu cách). Cú pháp **§docker-compose§** (có dấu nối) gắn với công cụ độc lập đời cũ hoặc các bản cài tương thích; tài liệu và thực hành mới nên ưu tiên Compose V2. Tệp Compose hiện đại không cần trường top-level §version§.

## 3. Một lệnh đi qua hệ thống ra sao?

```mermaid
flowchart TD
    Dev["Người dùng / CI"]
    CLI["Docker CLI: docker build, docker run, docker ps"]
    Compose["Docker Compose V2: docker compose up"]
    DF["Dockerfile: công thức build"]
    CY["compose.yaml: mô hình services, networks, volumes"]
    Build["Build backend / BuildKit"]
    Engine["Docker Engine API + daemon"]
    Image[("Images")]
    Container[("Containers")]
    Network[("Networks")]
    Volume[("Volumes")]

    Dev --> CLI
    Dev --> Compose
    DF --> Build
    CLI -->|"Yêu cầu build"| Build
    Build -->|"Image đã build"| Image
    CY --> Compose
    Compose -->|"Yêu cầu build nếu cần"| Build
    CLI -->|"API: tạo/chạy/quản lý"| Engine
    Compose -->|"API: tạo/chạy/quản lý"| Engine
    Engine --> Image
    Engine --> Container
    Engine --> Network
    Engine --> Volume
```

Đọc sơ đồ theo hai luồng:

1. **§docker build -t demo-api ./api§:** CLI kích hoạt cơ chế build, lấy Dockerfile và build context để tạo image §demo-api§. Chưa có container ứng dụng nào bắt buộc phải chạy chỉ vì image được build thành công.
2. **§docker compose up --build -d§:** Compose đọc §compose.yaml§, build các service có §build:§ khi cần, chuẩn bị network/volume, rồi yêu cầu Engine chạy các container. Tham số §-d§ để stack chạy ở chế độ detached.

Lưu ý: việc chạy §docker compose build§ chỉ build image; lệnh §docker compose up§ mới hướng tới tạo/khởi động các service của stack.

## 4. Thực hành: API Python và PostgreSQL chạy bằng Compose

Ví dụ này mô phỏng một stack phát triển hoặc kiểm thử tích hợp nhỏ. Một API Python truy vấn PostgreSQL qua network nội bộ; database giữ dữ liệu trong named volume; API chỉ bắt đầu sau khi healthcheck của database đạt trạng thái healthy.

### 4.1. Bố cục dự án

```text
demo-compose/
├── compose.yaml
├── .env
└── api/
    ├── Dockerfile
    ├── requirements.txt
    └── app.py
```

Các tệp này là **ví dụ để thực hành**, không phải các tệp cần tạo trong thư mục nội dung bài học.

### 4.2. Định nghĩa image API bằng Dockerfile

Tạo §api/Dockerfile§:

```dockerfile
FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY app.py .
EXPOSE 8000
CMD ["python", "app.py"]
```

Nội dung §api/requirements.txt§:

```text
Flask>=3.1,<4
psycopg[binary]>=3.2,<4
```

Nội dung §api/app.py§:

```python
import os

import psycopg
from flask import Flask, jsonify

app = Flask(__name__)


@app.get("/")
def index():
    with psycopg.connect(
        host=os.environ["DB_HOST"],
        dbname=os.environ["DB_NAME"],
        user=os.environ["DB_USER"],
        password=os.environ["DB_PASSWORD"],
    ) as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT current_database(), current_user")
            database, user = cur.fetchone()

    return jsonify({
        "message": "Hello from Docker Compose",
        "database": database,
        "user": user,
    })


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8000)
```

Ở đây, Python HTTP server chạy ở cổng 8000 **bên trong** container API. Khi xử lý request, API kết nối tới PostgreSQL bằng hostname §db§ là tên service trên network do Compose quản lý; hostname §localhost§ bên trong container API sẽ trỏ về chính container API.

### 4.3. Khai báo cả stack trong compose.yaml

Tạo §compose.yaml§ ở thư mục gốc:

```yaml
services:
  db:
    image: postgres:17-alpine
    environment:
      POSTGRES_DB: demo
      POSTGRES_USER: demo
      POSTGRES_PASSWORD: ${DB_PASSWORD:?Set DB_PASSWORD in .env}
    volumes:
      - db_data:/var/lib/postgresql/data
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U demo -d demo"]
      interval: 5s
      timeout: 3s
      retries: 10

  api:
    build:
      context: ./api
    ports:
      - "127.0.0.1:8080:8000"
    environment:
      DB_HOST: db
      DB_NAME: demo
      DB_USER: demo
      DB_PASSWORD: ${DB_PASSWORD:?Set DB_PASSWORD in .env}
    depends_on:
      db:
        condition: service_healthy

volumes:
  db_data:
```

Tạo §.env§ **chỉ cho môi trường phát triển cục bộ**:

```dotenv
DB_PASSWORD=change-this-local-demo-password
```

Giải thích các thành phần quan trọng:

| Khai báo trong Compose | Vai trò |
|---|---|
| §services.api.build.context: ./api§ | Compose dùng §api/Dockerfile§ để build image cho API. |
| §services.db.image: postgres:17-alpine§ | Dùng image PostgreSQL có sẵn; service này không cần Dockerfile riêng. |
| §ports: "127.0.0.1:8080:8000"§ | Ánh xạ cổng 8080 trên **loopback host** đến cổng 8000 của container API. |
| §environment§ | Truyền cấu hình runtime cho container; riêng biểu thức §${DB_PASSWORD:?...}§ được Compose thay thế từ biến môi trường lúc đọc tệp. |
| §volumes: db_data:/var/lib/postgresql/data§ | Lưu dữ liệu PostgreSQL trong named volume, tách khỏi vòng đời container database. |
| §healthcheck§ | Cho Compose biết thời điểm §db§ phản hồi kiểm tra sẵn sàng đơn giản bằng §pg_isready§. |
| §depends_on: ... condition: service_healthy§ | Hoãn việc khởi tạo API đến khi §db§ báo healthy ở thời điểm startup. |
| §volumes.db_data§ | Khai báo named volume được Compose tạo và quản lý theo project. |

Compose tự tạo một default network cho project khi không chỉ định network riêng. Hai service trên cùng network có thể tìm nhau bằng tên service, nên từ API chỉ cần §DB_HOST=db§. Database không có mục §ports§ vì trong ví dụ, chỉ API cần được truy cập từ máy host.

**Về secrets:** §.env§ ở đây chỉ minh họa biến đầu vào cho môi trường local. §.env§ là cơ chế cung cấp giá trị cho phép nội suy trong Compose, **không phải kho secrets an toàn**; giá trị có thể xuất hiện khi hiển thị cấu hình hoặc kiểm tra môi trường container. Không commit mật khẩu thật, không hard-code thông tin nhạy cảm vào Dockerfile/image. Với môi trường thực tế, ưu tiên Compose §secrets§ (ứng dụng đọc từ file được mount trong §/run/secrets/...§), secret manager hoặc cơ chế quản lý bí mật của nền tảng triển khai.

### 4.4. Chạy và quan sát hệ thống

Từ thư mục §demo-compose/§, chạy:

```bash
docker version
docker compose version

docker compose config       # Kiểm tra và xem cấu hình sau nội suy
docker compose up --build -d
docker compose ps
docker compose logs --tail=50 api

curl http://127.0.0.1:8080/
```

Khi chạy thành công, HTTP response dự kiến có dạng:

```json
{
  "message": "Hello from Docker Compose",
  "database": "demo",
  "user": "demo"
}
```

Có thể kiểm tra PostgreSQL từ chính container của service:

```bash
docker compose exec db psql -U demo -d demo -c "SELECT 1;"
```

Các lệnh quan sát và gỡ lỗi thường dùng:

```bash
docker compose ps                     # Trạng thái của các service trong project
docker compose logs -f db             # Theo dõi log database
docker compose logs --tail=100 api    # Xem 100 dòng log API gần nhất
docker compose exec api sh            # Mở shell trong container API đang chạy
docker compose config --quiet         # Kiểm tra cấu hình, không in toàn bộ giá trị
```

Kết thúc bài thực hành:

```bash
docker compose down    # Dừng/xóa container và network do Compose tạo
```

Lệnh §docker compose down§ **không xóa named volume theo mặc định**. Nếu chủ ý xóa cả dữ liệu thử nghiệm, có thể dùng §docker compose down -v§; khi đó dữ liệu trên named volume §db_data§ sẽ mất. Hãy phân biệt việc xóa container với việc xóa dữ liệu bền vững.

Ứng dụng Flask chạy bằng server phát triển trong ví dụ; hệ thống production cần application server và cấu hình bảo mật, giám sát, backup thích hợp.

## 5. Nếu không dùng Compose, phải làm gì?

Với **một** ứng dụng độc lập, có thể dùng Docker CLI trực tiếp:

```bash
docker build -t demo-api ./api
docker run --rm -p 127.0.0.1:8080:8000 demo-api
```

Hai lệnh minh họa thao tác build và chạy, nhưng **chưa đủ để chạy API của ví dụ ở mục 4**, vì API còn cần PostgreSQL cùng biến môi trường và network tương ứng. Nếu tiếp tục làm hoàn toàn bằng §docker run§, người dùng phải tự thực hiện những việc như:

1. Tạo network để API phân giải được hostname của database.
2. Tạo volume để giữ dữ liệu PostgreSQL.
3. Chạy PostgreSQL với biến môi trường và volume tương ứng.
4. Chờ database sẵn sàng trước khi cho API kết nối.
5. Chạy API với cấu hình network, environment và port mapping phù hợp.
6. Quản lý việc dừng, tạo lại và thu dọn từng container/tài nguyên.

Compose đưa toàn bộ các quan hệ này vào một tệp khai báo và cho phép chạy lặp lại bằng §docker compose up§. Nhờ đó, các thành viên nhóm hoặc pipeline CI có thể tái tạo tương đối nhất quán một stack phát triển/kiểm thử, với điều kiện những đầu vào bên ngoài như image, biến môi trường và dữ liệu được kiểm soát.

## 6. Chọn công cụ theo nhiệm vụ

| Tình huống | Dùng thành phần nào? | Lý do |
|---|---|---|
| Cài thư viện Python vào image ứng dụng | **Dockerfile** với §RUN§ | Xác định các bước build được lưu trong image. |
| Build image từ Dockerfile | **Docker CLI** §docker build§ hoặc **Compose** §docker compose build§ | Hai giao diện này kích hoạt quy trình build. |
| Chạy một container thử nghiệm | **Docker CLI** §docker run§ | Thích hợp cho một container hoặc thử nhanh. |
| Chạy API + database + cache cùng cấu hình | **Docker Compose** §docker compose up§ | Khai báo các service và quan hệ của toàn stack. |
| Tạo/dừng container, image, network, volume thực tế | **Docker Engine** | Thành phần thực thi yêu cầu quản lý tài nguyên. |
| Truy cập service giữa các container theo tên §db§ | **Compose network** trên **Engine** | Compose khai báo cấu trúc; Engine thực hiện kết nối và phân giải tên. |
| Giữ database sau khi tạo lại container | **Compose volume** trên **Engine** | Compose yêu cầu mount; Engine quản lý dữ liệu volume. |
| Kiểm tra service đang khỏe trước khi phụ thuộc startup | **Compose** §healthcheck§ + §depends_on§ | Compose dùng trạng thái health của container để điều phối thứ tự khởi tạo. |
| Chạy stack lại sau khi sửa Dockerfile | §docker compose up --build -d§ | Build image mới và áp dụng thay đổi cần thiết cho service. |

Cần hiểu hai giới hạn thực tế:

- §depends_on§ điều phối thứ tự và, khi dùng §service_healthy§, kiểm tra độ sẵn sàng lúc khởi tạo. Nó **không đảm bảo ứng dụng luôn kết nối được database** khi database mất kết nối về sau; ứng dụng thực tế cần retry, timeout và xử lý lỗi hợp lý.
- Compose giúp môi trường tái tạo được cấu trúc, nhưng việc dùng image tag thay đổi theo thời gian, tải thư viện không khóa phiên bản hoặc phụ thuộc dữ liệu bên ngoài vẫn có thể làm kết quả giữa hai lần chạy khác nhau. Với CI quan trọng, nên ghim phiên bản/digest và quản lý cấu hình, dữ liệu đầu vào.

## 7. Những nhầm lẫn phổ biến

**“Đã có Dockerfile thì chỉ cần chạy §docker run§ trên Dockerfile.”** Sai: §docker run§ cần **image**. Dockerfile thường phải được build thành image trước (qua §docker build§ hoặc §docker compose build/up --build§).

**“§RUN§ trong Dockerfile sẽ được chạy mỗi khi container khởi động.”** Không đúng: §RUN§ thực thi trong **giai đoạn build**; §CMD§ hoặc §ENTRYPOINT§ xác định quá trình khởi động mặc định của container.

**“§EXPOSE 8000§ là đã truy cập được từ máy host.”** Không đúng: §EXPOSE§ chỉ mô tả cổng. Để host truy cập, cần publish cổng bằng §docker run -p§ hoặc §ports§ trong Compose.

**“Docker Compose thay thế Docker Engine.”** Không đúng: Compose gửi yêu cầu tới Engine, còn Engine xử lý vòng đời container và các tài nguyên runtime.

**“Một service trong Compose luôn là đúng một container.”** Một service là **định nghĩa** của một nhóm container có cùng cấu hình. Trong trường hợp thông thường §docker compose up§ tạo một container cho mỗi service; có thể scale một số service lên nhiều replica. Các ràng buộc như port host cố định phải được xử lý khi scale.

**“§localhost§ bên trong API là database ở container khác.”** Không đúng: §localhost§ thuộc network namespace của container hiện tại. Trên default network của Compose, kết nối tới service khác bằng tên service, ví dụ §db:5432§.

**“§depends_on§ bảo đảm ứng dụng không bao giờ lỗi kết nối.”** Không đúng: điều kiện §service_healthy§ chỉ làm tốt hơn việc chờ lúc startup; nó không thay thế xử lý lỗi trong ứng dụng.

**“§docker compose down§ luôn xóa database.”** Không đúng: dữ liệu đặt trong named volume thường vẫn tồn tại. §down -v§ mới chủ động xóa named volume do Compose quản lý; không dùng tùy tiện khi dữ liệu cần giữ.

**“Docker Compose tự bảo vệ mọi biến trong §.env§.”** Không đúng: §.env§ phục vụ nội suy biến, không được xem là secret manager. Với secrets, chọn cơ chế truyền và lưu trữ an toàn phù hợp.

## 8. Bài tập tự kiểm tra

Hãy xác định thành phần chính chịu trách nhiệm trong từng trường hợp; đáp án có thể có hơn một thành phần vì chúng phối hợp với nhau.

1. Bạn đổi thư viện trong §requirements.txt§ và muốn image ứng dụng cài lại thư viện. Cần sửa/chạy những gì?
2. Bạn muốn API và database giao tiếp bằng tên §db§, tự tạo network và volume mỗi lần dựng môi trường. Tệp nào nên khai báo điều này?
3. Lệnh §docker compose ps§ báo không kết nối được Docker daemon. Thành phần nào cần kiểm tra?
4. Một thành viên chạy §docker compose down§ rồi §docker compose up -d§ và thấy dữ liệu database vẫn còn. Tại sao?
5. Database chưa ready khi API được tạo. Có cấu hình nào giảm lỗi startup? Còn ứng dụng phải xử lý gì?

**Gợi ý đáp án:**

1. Sửa §requirements.txt§ được Dockerfile §COPY§ vào image; sau đó build lại bằng §docker build§ hoặc §docker compose up --build§. Khi ảnh hưởng đến image đang dùng, cần tạo lại container tương ứng để chạy image mới.
2. Khai báo trong §compose.yaml§ bằng §services§, §networks§ (nếu cần network tùy chỉnh) và §volumes§; Docker Compose phối hợp Engine để triển khai.
3. Kiểm tra Docker Engine/daemon và Docker context mà CLI/Compose đang dùng. Compose không thể tự khởi động container nếu Engine không khả dụng.
4. Vì database lưu trong **named volume**, §down§ mặc định không xóa volume này.
5. Dùng §healthcheck§ ở database cùng §depends_on: condition: service_healthy§ ở API để chờ readiness lúc startup; API vẫn cần retry, timeout và xử lý mất kết nối về sau.

---

**Kết luận:** **Dockerfile** mô tả cách tạo image; **Docker CLI** gửi các lệnh Docker; **Docker Engine** thực thi và quản lý container; **Docker Compose** khai báo và vận hành stack nhiều service bằng cách phối hợp các khả năng đó. Khi hiểu rõ ranh giới này, bạn có thể cấu hình, kiểm tra và khắc phục sự cố của một môi trường Docker Compose mà không nhầm giữa lỗi build image, lỗi daemon, lỗi cấu hình Compose hay lỗi ứng dụng bên trong container.
