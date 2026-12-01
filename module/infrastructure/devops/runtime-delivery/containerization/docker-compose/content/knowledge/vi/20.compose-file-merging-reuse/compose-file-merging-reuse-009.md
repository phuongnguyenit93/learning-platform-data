# Nhận diện cổng, volume hoặc biến môi trường bị giữ lại ngoài dự kiến

Trong chương **Ghép và tái sử dụng cấu hình**, một nguy cơ khó phát hiện của Docker Compose là: bạn đã tạo file override để chuyển từ môi trường phát triển sang kiểm thử hoặc triển khai, nhưng **cổng publish cũ, bind mount của môi trường phát triển hoặc biến môi trường cũ vẫn còn trong cấu hình cuối cùng**. Lý do là Docker Compose không đơn giản thay toàn bộ service ở file trước bằng service cùng tên ở file sau. Nó **ghép các mô hình cấu hình theo quy tắc của từng trường**.

Ví dụ, file nền khai báo `ports: ["127.0.0.1:8080:8000"]`; file production bổ sung `ports: ["127.0.0.1:8088:8000"]`. Nhiều người mong cổng `8088` thay cổng `8080`. Nhưng vì đây là **hai port mapping khác nhau theo khóa định danh** của Compose, cả hai có thể được giữ lại. Tương tự, nếu file nền mount `./dev-notes:/opt/dev-notes:ro`, file override chỉ nhắc đến `app_data:/data`, bind mount phát triển không tự biến mất. Một biến `TRACE_ENABLED=true` ở file nền cũng có thể tiếp tục tồn tại nếu file sau không ghi đè hoặc xóa nó rõ ràng.

Bài học hướng dẫn bạn đọc **kết quả ghép thật** bằng `docker compose -f ... -f ... config`, hiểu quy tắc ghép `ports`, `volumes` và `environment`, phát hiện sự kế thừa ngoài dự kiến, rồi xử lý bằng override/`!reset`/`!override` phù hợp với phiên bản Compose. Lab sử dụng **API Python, PostgreSQL, network nội bộ, secret file, named volume và healthcheck** để giữ đúng bối cảnh vận hành stack nhiều container có thể tái tạo.

## 1. File sau không phải bản thay thế nguyên vẹn của file trước

Ví dụ lệnh:

~~~bash
docker compose -f compose.yaml -f compose.prod.yaml config
~~~

Compose lần lượt đọc những file được chỉ định và tạo ra **một mô hình project sau khi merge**. Quy tắc tổng quát, với nhiều ngoại lệ theo loại trường:

- **Mapping** (đối tượng có key): thường được **merge theo key**. Key không có trong file sau vẫn giữ giá trị từ file trước; key trùng tên được xử lý theo quy tắc tương ứng.
- **Giá trị đơn/scalar**: khi cùng thuộc tính được định nghĩa ở file sau, giá trị mới thường ghi đè giá trị trước.
- **Sequence/list**: nhiều danh sách được **nối thêm hoặc ghép theo khóa duy nhất**, không tự thay toàn bộ.
- **Một số trường có quy tắc riêng**: `ports` và `volumes` có định danh phục vụ merge; `command`, `entrypoint` và `healthcheck.test` có quy tắc thay thế đặc biệt.
- **Trường vắng mặt** trong override không có nghĩa là xóa nó khỏi mô hình đã có.

Sơ đồ:

~~~mermaid
flowchart TD
    A["compose.yaml (nền)<br/>ports 8080, bind dev-notes,<br/>TRACE_ENABLED=true"]
    B["compose.prod.yaml (override)<br/>ports 8088, volume /data,<br/>APP_MODE=production"]
    A --> M["Merge Compose theo quy tắc từng trường"]
    B --> M
    M --> C["Mô hình cuối<br/>ports 8080 + 8088,<br/>bind dev-notes còn,<br/>TRACE_ENABLED còn"]
    C --> V["docker compose ... config"]
    V --> Q{"Có tài nguyên ngoài dự kiến?"}
    Q -->|"Có"| F["Chỉnh file, dùng reset/override<br/>hoặc tách stack theo phạm vi"]
    Q -->|"Không"| U["Mới xem xét up/deploy"]
~~~

**Nguyên tắc kiểm soát rủi ro:** đánh giá **mô hình sau merge**, không suy đoán chỉ từ file cuối cùng. Một override trông “tối giản” không có nghĩa kết quả triển khai đã loại bỏ mọi thành phần phát triển.

### Bảng quy tắc cần thuộc

| Cấu hình | Cách ghép đáng chú ý | Rủi ro nếu hiểu nhầm |
| --- | --- | --- |
| `environment` | Merge mapping theo **tên biến**; key cũ vẫn tồn tại nếu không bị ghi đè/xóa | Biến debug/endpoint cũ/feature flag tiếp tục được cấp. |
| `ports` | Dùng khóa duy nhất gồm `ip`, `target`, `published`, `protocol`; mapping khác khóa thường được giữ thêm | Publish cả cổng cũ lẫn mới, kể cả cổng từng dự định chỉ dành cho dev. |
| `volumes` của service | Xử lý phần tử theo **đường dẫn đích trong container** (`target`) | Mount ở target khác vẫn được giữ, khiến host data dev xuất hiện trong prod. |
| `labels` | Merge key-value; key cũ có thể tồn tại | Label debug/routing/monitoring bị giữ lại. |
| `networks` ở service | Merge tài nguyên/network theo quy tắc tương ứng | Service còn tham gia network không còn dự định dùng. |
| `command`, `entrypoint` | Có quy tắc thay thế riêng, không ghép từng phần như một danh sách thông thường | Dễ dự đoán nhầm với `ports`, vốn có uniqueness riêng. |
| `configs` và `secrets` | Các tài nguyên được cấp cho service có thể được ghép theo target | File config/secret cũ vẫn được mount nếu không xóa rõ. |

Bảng này giúp hình thành trực giác, nhưng **chi tiết quyết định vẫn là mô hình Compose cuối do CLI đang dùng xuất ra**. Đặc biệt với các tùy chọn mới hoặc file nhiều tầng, hãy dùng `config` để xác minh.

## 2. Thứ tự `-f` và phạm vi của việc ghép

Khi chạy:

~~~bash
docker compose -f compose.yaml -f compose.dev.yaml -f compose.local.yaml config
~~~

file đầu tiên là nền; các file sau lần lượt bổ sung/ghi đè theo quy tắc Compose. Đổi thứ tự có thể làm thay đổi kết quả:

~~~bash
docker compose -f compose.prod.yaml -f compose.yaml config
~~~

Không nên đảo thứ tự tùy tiện vì trường scalar như `environment.APP_MODE` có thể nhận giá trị không mong muốn; các danh sách cũng có thể kết hợp khác dự kiến.

Một số cách chọn file:

| Cách gọi | Ý nghĩa |
| --- | --- |
| `docker compose config` | Sử dụng tập file Compose được phát hiện/chọn trong bối cảnh hiện tại. |
| `docker compose -f compose.yaml -f compose.dev.yaml config` | Ghép hai file theo thứ tự đã ghi. |
| `docker compose -f compose.yaml -f compose.prod.yaml up -d` | Áp dụng **mô hình đã ghép**, không chỉ file prod. |
| `docker compose -f compose.yaml -f compose.prod.yaml -f compose.clean.yaml config` | Ghép thêm một lớp làm sạch/cố định những trường cần thay hoàn toàn. |
| `COMPOSE_FILE=...` | Có thể chọn tập Compose file qua biến điều khiển CLI; cần biết nguồn và thứ tự. |

**Tính nhất quán của lệnh:** nếu đã kiểm tra bằng `-f compose.yaml -f compose.prod.yaml config`, hãy dùng **chính bộ file và thứ tự đó** khi chạy `up`, `down`, `ps`, `logs`. Nếu chạy `docker compose up` mà bỏ `-f`, Compose có thể dùng một tập file khác với thứ bạn vừa kiểm tra.

### Nội suy biến và đường dẫn có thể gây hiểu nhầm

- Nội suy biểu thức như `${APP_PORT:-8080}` được xử lý **theo từng file trước khi merge**, không phải một bước templating chung sau khi mọi file đã ghép xong.
- Nguồn biến nội suy có thể là shell, `.env` hoặc file qua `--env-file`; môi trường container vẫn do `environment`/`env_file` của service quyết định.
- Với các file được ghép bằng `-f`, đường dẫn tương đối trong cấu hình thường được phân giải theo **file Compose nền đầu tiên** (hoặc project directory được chỉ định), không tùy ý theo vị trí file override. Vì vậy file override ở thư mục khác có thể mount nhầm source.
- Ghép file không có nghĩa biến `.env` được truyền tự động vào mọi container.

Một lỗi kiểm thử phổ biến: `config` ở laptop chạy với shell có `APP_MODE=staging`, nhưng CI chạy với biến khác. Luôn dùng **đúng nguồn nội suy và project directory của môi trường đích** khi thẩm định.

## 3. Quy tắc `ports`: cổng mới có thể chỉ được *thêm*, không thay cổng cũ

Giả sử file nền:

~~~yaml
services:
  api:
    ports:
      - "127.0.0.1:8080:8000"
~~~

Override:

~~~yaml
services:
  api:
    ports:
      - "127.0.0.1:8088:8000"
~~~

Sau khi merge, mô hình có thể chứa cả hai mapping:

~~~yaml
services:
  api:
    ports:
      - target: 8000
        published: "8080"
        host_ip: 127.0.0.1
        protocol: tcp
      - target: 8000
        published: "8088"
        host_ip: 127.0.0.1
        protocol: tcp
~~~

Đây là **trích đoạn minh họa sau chuẩn hóa**; cách trình bày/thứ tự phần tử có thể khác theo phiên bản CLI. Cả hai cùng tới container port `8000` nhưng khác `published`, nên **không phải cùng khóa duy nhất**.

Khóa so sánh uniqueness đối với port gồm:

~~~text
(host_ip, container_target, published_host_port, protocol)
~~~

Trong đặc tả Compose, các thành phần thường được gọi là `ip`, `target`, `published` và `protocol`. Khi thay đổi một thành phần thuộc khóa này, đừng mặc định phần tử sau sẽ “thay” phần tử trước.

### Nguy cơ khi chuyển từ local sang mạng rộng

Nếu file nền có:

~~~yaml
ports:
  - "127.0.0.1:8080:8000"
~~~

và override có:

~~~yaml
ports:
  - "0.0.0.0:8088:8000"
~~~

kết quả có thể có **hai địa chỉ publish**: loopback host ở `8080` và mọi địa chỉ IPv4 host thích hợp ở `8088`. Thay đổi thứ hai không làm port đầu tiên biến mất. Khi endpoint có dữ liệu nhạy cảm, điều này tăng bề mặt truy cập ngoài dự kiến.

**Đừng nhầm `ports` với giao tiếp giữa container.** Service cùng network thường gọi `api:8000`; publish port dành cho host hoặc khách ngoài host. Nếu DB chỉ phục vụ API, thông thường không cần `ports` trên DB. Việc thêm mapping để “sửa” lỗi `localhost` giữa hai container là sai lớp vấn đề.

### Lệnh kiểm tra port cuối cùng

~~~bash
docker compose -f compose.yaml -f compose.prod.yaml config
~~~

Sau khi thực sự khởi động trong môi trường test, có thể kiểm tra tiếp:

~~~bash
docker compose -f compose.yaml -f compose.prod.yaml ps
docker compose -f compose.yaml -f compose.prod.yaml port api 8000
~~~

Nếu một container port được publish nhiều cách, `docker compose port` có thể chỉ hiển thị một binding tùy tùy chọn/phiên bản. Vì vậy **không dùng duy nhất lệnh `port` để kết luận không có mapping thứ hai**; hãy kiểm tra toàn bộ `config`, `ps` và nếu cần `docker inspect` (phần `NetworkSettings.Ports`/`HostConfig.PortBindings`).

## 4. Quy tắc `volumes`: đích mount quan trọng hơn tên source

Với các phần tử `services.<service>.volumes`, Compose dùng **đường dẫn mount đích trong container** để nhận diện phần tử duy nhất trong quá trình merge.

### Trường hợp A — khác target: cả hai mount vẫn tồn tại

File nền:

~~~yaml
services:
  api:
    volumes:
      - "./dev-notes:/opt/dev-notes:ro"
~~~

Override:

~~~yaml
services:
  api:
    volumes:
      - "app_data:/data"
~~~

Hai đích khác nhau (`/opt/dev-notes` và `/data`), vì vậy sau merge có thể vẫn có **cả bind mount dev-notes và named volume app_data**. File override không khai báo bind mount cũ **không đồng nghĩa** bind mount đã bị xóa.

Trường hợp này đặc biệt nguy hiểm nếu mount source chứa file cấu hình/credential chỉ dùng khi phát triển hoặc nếu CI deploy lên host không có thư mục `dev-notes`, khiến đường dẫn bind sai hoặc bị tạo nhầm theo cú pháp/implementation.

### Trường hợp B — cùng target: phần tử sau có thể thay phần tử trước

File nền:

~~~yaml
services:
  api:
    volumes:
      - "app_data:/data"
~~~

Override:

~~~yaml
services:
  api:
    volumes:
      - "./test-data:/data"
~~~

Cả hai cùng target `/data`. Compose xử lý chúng theo target này; phần tử sau có thể thay mount trước ở cùng target, thay vì gắn cả hai vào cùng một chỗ. **Hệ quả cần để ý:** service có thể chuyển từ named volume bền vững sang bind mount của host, làm thay đổi dữ liệu quan sát được và quyền ghi.

Nếu override muốn thay toàn bộ danh sách mount, **chỉ đổi một target không đủ** khi các mount khác target vẫn còn.

### Các loại mount dễ gây hiểu nhầm

| Mount | Vai trò | Rủi ro nếu còn sau merge |
| --- | --- | --- |
| `app_data:/data` | Named volume giữ dữ liệu | Service có thể dùng lại volume cũ ngoài dự định. |
| `./dev-notes:/opt/dev-notes:ro` | Bind mount file của host vào container | Dữ liệu phát triển/đường dẫn host bị kéo sang môi trường khác. |
| `./src:/app:rw` | Hot reload source code | Source host ghi đè nội dung image đã build. |
| `./secrets:/run/secrets:ro` | Bind một thư mục nhạy cảm | Có nguy cơ mở rộng quyền đọc hơn mức cần thiết. |
| `type: tmpfs, target: /tmp` | Dữ liệu tạm theo vòng đời container | Không bền vững; không tương đương named volume. |

Dockerfile có `VOLUME` hoặc image đã có dữ liệu tại đường dẫn mount cũng không sửa được lỗi chọn nhầm source. Mount có thể che file sẵn có trong image. Khi đụng tới database, **không dùng `down --volumes`** để “làm sạch” cấu hình ghép: lệnh đó có thể xóa dữ liệu cần giữ.

## 5. Quy tắc `environment`: biến thiếu trong override vẫn được kế thừa

File nền:

~~~yaml
services:
  api:
    environment:
      APP_MODE: "development"
      LOG_LEVEL: "debug"
      TRACE_ENABLED: "true"
      LEGACY_ENDPOINT: "http://legacy.internal.invalid:9090"
~~~

File override:

~~~yaml
services:
  api:
    environment:
      APP_MODE: "production"
      LOG_LEVEL: "warn"
~~~

Kết quả thông thường:

~~~yaml
environment:
  APP_MODE: production
  LOG_LEVEL: warn
  TRACE_ENABLED: "true"
  LEGACY_ENDPOINT: http://legacy.internal.invalid:9090
~~~

Chỉ `APP_MODE` và `LOG_LEVEL` bị ghi đè. **`TRACE_ENABLED` và `LEGACY_ENDPOINT` vẫn còn**. File override bỏ hai key cũ đi không phải phép xóa. Đây là một rủi ro vận hành lớn: log verbose, endpoint thử nghiệm, flag debug hoặc cấu hình tích hợp sai có thể tiếp tục đi vào container.

### Đừng nhầm environment runtime với biến nội suy

Có hai cơ chế khác nhau:

~~~dotenv
# .env của Compose CLI
APP_MODE=local
~~~

~~~yaml
# compose.yaml
services:
  api:
    environment:
      APP_MODE: "${APP_MODE:-development}"
~~~

Trong trường hợp này, `.env` cung cấp giá trị để nội suy `environment.APP_MODE`. File sau có thể ghi đè `APP_MODE` thành `production`. Nhưng **một biến chỉ được ghi trong `.env`, không tham chiếu hay đưa qua `env_file`, không tự xuất hiện trong container**.

Nếu trong file override bạn đặt `environment: {}`, mapping rỗng **không có nghĩa xóa toàn bộ environment ở file trước**. Để xóa cần cơ chế reset/override tường minh hoặc tổ chức lại các file sao cho cấu hình phát triển không nằm ở lớp nền.

### Cẩn trọng với null và chuỗi rỗng

Không xem các thao tác sau là tương đương:

~~~yaml
environment:
  LEGACY_ENDPOINT: ""
~~~

~~~yaml
environment:
  LEGACY_ENDPOINT:
~~~

~~~yaml
environment:
  LEGACY_ENDPOINT: !reset null
~~~

- `""` là **chuỗi rỗng**, vẫn có thể được cấp cho tiến trình.
- `null` hoặc key không có giá trị tường minh có ngữ nghĩa phân giải/loại biến khác tùy nguồn và trạng thái environment; không được dùng như một “lệnh xóa config inherited” đáng tin cậy.
- `!reset null` là **custom YAML tag của Compose** để đặt trường về giá trị mặc định/xóa theo quy tắc merge, trên các phiên bản hỗ trợ.

Hãy xem trực tiếp `docker compose ... config` và môi trường container sau `up`; không chỉ đọc diff YAML rồi suy luận.

## 6. Lab: tạo lỗi cấu hình bị giữ lại và tự phát hiện trước khi `up`

Lab có những đặc điểm:

- `api` chạy Python HTTP server, có healthcheck, network và named volume `app_data`.
- `db` dùng PostgreSQL trên network backend, secret file cho mật khẩu và named volume `db_data`.
- `compose.yaml` chứa cấu hình nền có cổng local `8080`, một **bind mount dùng cho phát triển** và các biến `TRACE_ENABLED`, `LEGACY_ENDPOINT`.
- `compose.prod.yaml` cố thay môi trường bằng cổng `8088` và `APP_MODE=production`, nhưng **cố ý không xóa** bind mount, cổng và biến cũ.
- `compose.clean.yaml` minh họa cách khắc phục trên Compose hỗ trợ `!reset`/`!override`.

**Đây là lab cố tình chứa cấu hình không mong muốn để quan sát.** Mọi port được publish trong phần thực hành chính chỉ bind `127.0.0.1`, không cần mở dịch vụ cho LAN/Internet. Không dùng file “prod” của lab làm template triển khai thật nếu chưa xem kết quả merge.

### 6.1. Cấu trúc

~~~text
compose-merge-lab/
├── compose.yaml
├── compose.prod.yaml
├── compose.clean.yaml
├── .env
├── dev-notes/
│   └── README.txt
└── secrets/
    └── db_password.txt
~~~

Tạo `dev-notes/README.txt` với một dòng không nhạy cảm như:

~~~text
This is a development-only bind mount.
~~~

Tạo `secrets/db_password.txt` với **một mật khẩu thử nghiệm mạnh**, một dòng, chỉ phục vụ lab. Không commit file secret, không in nội dung secret ra log hoặc terminal chia sẻ; thêm `secrets/` vào `.gitignore`. Nếu file không có, Compose có thể thất bại khi tạo service `db`, là lỗi chuẩn bị môi trường khác với lỗi merge.

`.env`:

~~~dotenv
APP_MODE=development
~~~

**Lưu ý:** `APP_MODE` trong file này chỉ đóng vai trò nguồn nội suy. Container API nhận `APP_MODE` vì `compose.yaml` sẽ khai báo nó dưới `environment`.

### 6.2. File nền `compose.yaml`

~~~yaml
name: compose-merge-lab

services:
  db:
    image: postgres:16-alpine
    environment:
      POSTGRES_USER: labuser
      POSTGRES_DB: labdb
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password
    volumes:
      - db_data:/var/lib/postgresql/data
    networks:
      - backend
    healthcheck:
      test:
        - CMD-SHELL
        - 'pg_isready -U "$$POSTGRES_USER" -d "$$POSTGRES_DB"'
      interval: 5s
      timeout: 3s
      retries: 10
      start_period: 10s

  api:
    image: python:3.12-alpine
    command:
      - python
      - -m
      - http.server
      - "8000"
      - --bind
      - "0.0.0.0"
      - --directory
      - /data
    environment:
      APP_MODE: "${APP_MODE:-development}"
      LOG_LEVEL: "debug"
      TRACE_ENABLED: "true"
      LEGACY_ENDPOINT: "http://legacy.internal.invalid:9090"
      DB_HOST: "db"
    ports:
      - "127.0.0.1:8080:8000"
    volumes:
      - app_data:/data
      - ./dev-notes:/opt/dev-notes:ro
    networks:
      - backend
    depends_on:
      db:
        condition: service_healthy
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/', timeout=2)"
      interval: 5s
      timeout: 3s
      retries: 10
      start_period: 5s

networks:
  backend: {}

volumes:
  app_data: {}
  db_data: {}

secrets:
  db_password:
    file: ./secrets/db_password.txt
~~~

**Vai trò các thành phần:**

| Thành phần | Mục đích |
| --- | --- |
| `db` | Minh họa service phụ thuộc có secret, healthcheck và dữ liệu bền vững. |
| `api` | Service cần kiểm tra việc ghép ports, volumes và environment. |
| `app_data:/data` | Named volume dùng làm thư mục HTTP server phục vụ; không cần file sẵn. |
| `./dev-notes:/opt/dev-notes:ro` | Bind mount dev cố tình đặt ở lớp nền để quan sát việc bị giữ lại. |
| `127.0.0.1:8080:8000` | Host port dev; không tự bị xóa nếu override thêm host port khác. |
| `TRACE_ENABLED` và `LEGACY_ENDPOINT` | Biến dev cũ, không được Python http.server dùng nhưng vẫn tồn tại trong môi trường container. |
| `DB_HOST=db` | Hostname service trên network backend; Python http.server cũng không tự dùng biến này để truy vấn DB. |

**Quan trọng:** Python `http.server` không đọc `LOG_LEVEL`, `TRACE_ENABLED` hay `DB_HOST` một cách mặc định; các biến ấy được dùng để chứng minh **giá trị môi trường được truyền vào container**. Trong ứng dụng thật, code/framework phải chủ động đọc biến. Lab tách biệt hành vi Compose merge khỏi nghiệp vụ database.

### 6.3. File override `compose.prod.yaml`

~~~yaml
services:
  api:
    environment:
      APP_MODE: "production"
      LOG_LEVEL: "warn"
    ports:
      - "127.0.0.1:8088:8000"
    volumes:
      - app_data:/data
~~~

File override **không** nhắc lại `TRACE_ENABLED`, `LEGACY_ENDPOINT` hoặc bind mount `/opt/dev-notes`. Điều này cố ý đặt ra ba kỳ vọng sai:

1. “File prod chỉ còn cổng `8088`.” — Sai nếu port `8080` không bị xóa theo quy tắc merge.
2. “Prod chỉ mount named volume `/data`.” — Sai vì bind mount `/opt/dev-notes` có target khác.
3. “Prod chỉ có hai biến APP_MODE và LOG_LEVEL.” — Sai vì environment được merge theo key.

Không chạy ngay `up`: trước hết hãy **dự đoán và kiểm tra mô hình cuối**.

## 7. Kiểm tra cấu hình đã ghép và phát hiện tài nguyên bị giữ lại

Trong thư mục lab:

~~~bash
docker compose version
docker compose -f compose.yaml -f compose.prod.yaml config -q
docker compose -f compose.yaml -f compose.prod.yaml config
~~~

Kết quả `config` sẽ có nội dung tương đương với trích đoạn sau (Compose có thể sắp xếp/chuẩn hóa khác tùy phiên bản):

~~~yaml
services:
  api:
    environment:
      APP_MODE: production
      DB_HOST: db
      LEGACY_ENDPOINT: http://legacy.internal.invalid:9090
      LOG_LEVEL: warn
      TRACE_ENABLED: "true"
    ports:
      - target: 8000
        published: "8080"
        host_ip: 127.0.0.1
        protocol: tcp
      - target: 8000
        published: "8088"
        host_ip: 127.0.0.1
        protocol: tcp
    volumes:
      - type: volume
        source: app_data
        target: /data
      - type: bind
        source: /absolute/path/to/dev-notes
        target: /opt/dev-notes
        read_only: true
~~~

Đây là trích đoạn **diễn giải**, không phải output nguyên văn cần khớp từng dòng. Tên volume thực tế có thể được chuẩn hóa theo project, đường dẫn bind mount được chuyển thành absolute và thứ tự phần tử có thể khác. **Điều cần kiểm tra là có hay không ba thứ không mong muốn**: `8080`, `/opt/dev-notes`, `TRACE_ENABLED`/`LEGACY_ENDPOINT`.

### Checklist trước khi triển khai

| Câu hỏi | Phép kiểm tra trên mô hình ghép | Nếu sai thì sao? |
| --- | --- | --- |
| Có port nào ngoài cổng mong muốn không? | Xem **toàn bộ** `services.api.ports` | Không `up`; reset/override danh sách trước. |
| Cổng có bind đúng host IP không? | Xem `host_ip` và `published` | Tránh vô ý publish ra `0.0.0.0` hoặc host IP không phù hợp. |
| Có bind mount của dev không? | Xem **toàn bộ** `services.api.volumes`, từng `target` và `source` | Loại mount không được phép khỏi mô hình cuối. |
| Có biến debug/endpoint cũ không? | Xem **toàn bộ** `services.api.environment` | Xóa tường minh hoặc dùng cấu hình nền tối thiểu. |
| Config/secret nào được mount? | Xem `configs`/`secrets` và grant theo service | Chỉ cấp file cần thiết; không chia sẻ qua network một cách mặc định. |
| Dữ liệu DB có bị đổi volume không? | Xem `services.db.volumes` và tên volume | Không khởi tạo lại/xóa dữ liệu ngoài dự kiến. |
| Các file YAML có dùng đúng nguồn biến không? | Chạy `config` với đúng shell/`--env-file` của môi trường | Tránh khác biệt giữa laptop và CI. |

### Kiểm tra giá trị tại runtime là bước sau

Nếu dùng môi trường lab cục bộ và chỉ publish qua loopback, có thể chạy:

~~~bash
docker compose -f compose.yaml -f compose.prod.yaml up -d --wait
docker compose -f compose.yaml -f compose.prod.yaml ps
docker compose -f compose.yaml -f compose.prod.yaml exec api printenv APP_MODE
docker compose -f compose.yaml -f compose.prod.yaml exec api printenv TRACE_ENABLED
docker compose -f compose.yaml -f compose.prod.yaml exec api printenv LEGACY_ENDPOINT
docker compose -f compose.yaml -f compose.prod.yaml exec api sh -c 'ls -ld /data /opt/dev-notes'
curl -I http://127.0.0.1:8080/
curl -I http://127.0.0.1:8088/
~~~

Dự kiến `APP_MODE=production`, nhưng `TRACE_ENABLED=true` và `LEGACY_ENDPOINT=http://legacy.internal.invalid:9090` **vẫn tồn tại**. Cả host port `8080` và `8088` có thể truy cập HTTP server của API. Thư mục `/opt/dev-notes` vẫn là bind mount từ host.

**Không có nghĩa port 8080/8088 luôn sẵn trong mọi host:** nếu port đã bị chiếm, `up` có thể thất bại. Trong trường hợp đó, có thể kiểm tra merge chỉ bằng `config` hoặc chọn cổng khác sau khi sửa cả file và kiểm chứng lại. Thực hành không cần mở `0.0.0.0` hay mở cổng DB lên host.

Nếu muốn xem tất cả binding thay vì chỉ một endpoint:

~~~bash
docker compose -f compose.yaml -f compose.prod.yaml ps -q api
~~~

Dùng ID thật của API với `docker container inspect <API_CONTAINER_ID>`, xem `HostConfig.PortBindings`/`NetworkSettings.Ports`, `Mounts` và `Config.Env`. **Không đăng toàn bộ `inspect` công khai nếu environment có thể chứa dữ liệu nhạy cảm.**

## 8. Cách khắc phục: `!reset` và `!override`

Trên các phiên bản Docker Compose hỗ trợ custom tags tương ứng, bạn có thể dùng:

- **`!reset`**: yêu cầu đưa một thuộc tính về giá trị mặc định hoặc loại một giá trị kế thừa khi ghép.
- **`!override`**: yêu cầu thay **toàn bộ thuộc tính** bằng giá trị được chỉ định, bỏ quy tắc merge thông thường cho trường đó.

`!override` cần Docker Compose **2.24.4 hoặc mới hơn**. Tính hỗ trợ `!reset`/`!override` cũng phụ thuộc Compose implementation đang dùng. Nếu CI hoặc máy đồng đội chạy Compose phiên bản cũ, **không dùng các tag này trước khi xác minh khả năng hỗ trợ**. Hãy kiểm tra `docker compose version` và `docker compose ... config -q` trên môi trường đích.

### 8.1. Xóa port kế thừa rồi thay bằng danh sách port duy nhất

Khi muốn giữ **một port mới** và loại hết port cũ:

~~~yaml
services:
  api:
    ports: !override
      - "127.0.0.1:8088:8000"
~~~

Dạng này nói rõ “`ports` cuối cùng chỉ chứa mapping được nêu”, thay vì nối danh sách theo unique key.

Nếu muốn **không publish port nào**, một cách khác:

~~~yaml
services:
  api:
    ports: !reset []
~~~

Với `!reset []`, giá trị cuối của trường `ports` trở về danh sách rỗng, thay vì một danh sách rỗng thông thường có nguy cơ không loại được các phần tử từ file trước.

### 8.2. Loại bind mount cũ

Nếu chỉ muốn mount `app_data:/data`:

~~~yaml
services:
  api:
    volumes: !override
      - "app_data:/data"
~~~

Việc dùng `!override` cho danh sách `volumes` loại những mount target khác đã khai báo ở file nền. Nếu không cần mount nào, có thể thử `volumes: !reset []` trên bản Compose hỗ trợ.

**Cẩn thận:** thay hoàn toàn danh sách volumes có thể vô tình loại **named volume chứa dữ liệu** nếu viết sai nội dung. Chỉ áp dụng khi đã kiểm kê từng mount cần giữ, đặc biệt ở service database. Dùng `config` để so kết quả trước khi recreate.

### 8.3. Xóa key environment kế thừa

Với key không muốn tồn tại:

~~~yaml
services:
  api:
    environment:
      TRACE_ENABLED: !reset null
      LEGACY_ENDPOINT: !reset null
~~~

Trên implementation hỗ trợ, `!reset null` yêu cầu reset/xóa giá trị kế thừa của hai key này. **Đây không tương đương** `TRACE_ENABLED: ""` (vẫn là biến chuỗi rỗng). Kiểm tra `config` để xác nhận biến không còn trong môi trường mô hình cuối. Nếu thấy key vẫn còn, đừng tự kết luận đã an toàn; xem phiên bản/cách thể hiện của Compose và chọn cấu hình khác.

Một phương án khác là thay toàn bộ mapping, nhưng phải kê đủ biến cần giữ:

~~~yaml
services:
  api:
    environment: !override
      APP_MODE: production
      LOG_LEVEL: warn
      DB_HOST: db
~~~

Cách này có lợi khi muốn một **allowlist** biến runtime rõ ràng. Nhưng nếu bỏ sót biến bắt buộc như `DB_HOST`, ứng dụng sẽ lỗi; cần kiểm tra dependency/runtime sau merge.

## 9. File `compose.clean.yaml`: khắc phục ba trường hợp trong lab

Tạo file thứ ba với nội dung:

~~~yaml
services:
  api:
    ports: !override
      - "127.0.0.1:8088:8000"
    volumes: !override
      - app_data:/data
    environment:
      TRACE_ENABLED: !reset null
      LEGACY_ENDPOINT: !reset null
~~~

Điểm quan trọng là **file clean dùng sau file prod** để xử lý phần còn kế thừa:

~~~bash
docker compose -f compose.yaml -f compose.prod.yaml -f compose.clean.yaml config -q
docker compose -f compose.yaml -f compose.prod.yaml -f compose.clean.yaml config
~~~

Kết quả mong đợi:

| Thuộc tính | Chỉ nền + prod | Nền + prod + clean |
| --- | --- | --- |
| Host port API | `8080` **và** `8088` | Chỉ `8088` |
| Mount `app_data:/data` | Có | Có |
| Bind `./dev-notes:/opt/dev-notes:ro` | **Còn** | **Không còn** |
| `APP_MODE` | `production` | `production` |
| `LOG_LEVEL` | `warn` | `warn` |
| `DB_HOST` | `db` | `db` |
| `TRACE_ENABLED` | **Còn** | Bị xóa/reset |
| `LEGACY_ENDPOINT` | **Còn** | Bị xóa/reset |

Đối với các trường key-value như environment, cách biểu diễn cuối có thể khác theo Compose version; **điều kiện đạt là key bị reset không được cấp lại cho container**.

### Kiểm tra trên runtime mới thay vì suy luận từ config

Khi đã xác nhận `config` đúng:

~~~bash
docker compose -f compose.yaml -f compose.prod.yaml -f compose.clean.yaml up -d --wait
docker compose -f compose.yaml -f compose.prod.yaml -f compose.clean.yaml ps
docker compose -f compose.yaml -f compose.prod.yaml -f compose.clean.yaml exec api printenv APP_MODE
docker compose -f compose.yaml -f compose.prod.yaml -f compose.clean.yaml exec api sh -c 'if printenv TRACE_ENABLED >/dev/null; then echo unexpected; else echo absent; fi'
docker compose -f compose.yaml -f compose.prod.yaml -f compose.clean.yaml exec api sh -c 'if [ -e /opt/dev-notes/README.txt ]; then echo unexpected; else echo absent; fi'
curl -I http://127.0.0.1:8088/
~~~

Dự kiến cổng `8088` hoạt động, biến `TRACE_ENABLED` không tồn tại, file từ bind dev-notes không còn được mount vào API. Cổng `8080` không còn được **project API này** publish sau khi Compose thực sự recreate container theo cấu hình mới; nó vẫn có thể được một process/project khác trên host sử dụng, nên `curl` tới cổng ấy không phải bằng chứng duy nhất về container đang giữ binding.

**Quan trọng:** `docker compose restart api` chỉ khởi động lại container hiện tại. Nó không bảo đảm áp dụng thay đổi `ports`/`volumes`/`environment` mới. Dùng `up -d` với **đúng cả ba file** để Compose đối chiếu và tạo lại container khi cần. Cần kiểm tra `ps`/`inspect` ở runtime sau đó.

### Vì sao không nên chạy nhiều bộ file lẫn lộn?

Nếu lúc tạo service dùng:

~~~bash
docker compose -f compose.yaml -f compose.prod.yaml up -d
~~~

nhưng lúc kiểm tra lại dùng:

~~~bash
docker compose -f compose.yaml -f compose.prod.yaml -f compose.clean.yaml config
~~~

bạn đang so một **mô hình mong muốn đã sạch** với **container thực tế có thể vẫn được tạo từ mô hình cũ**. Muốn kết luận “đã xóa port/mount/env” phải kiểm tra đúng tập file khi thực thi `up` và quan sát container mới.

## 10. Nếu CLI không hỗ trợ `!override` thì sao?

Một số hệ thống có phiên bản Compose cũ hoặc implementation khác không hiểu custom YAML tags. Trường hợp đó, **không được coi việc bỏ key khỏi override như một phép xóa**. Có các hướng xử lý có chủ đích:

1. **Đưa cấu hình chỉ dùng cho dev vào file dev**. File nền chỉ chứa những thành phần dùng chung thật sự; `compose.dev.yaml` bổ sung port dev, bind source, debug env. File prod **không ghép file dev**, vì vậy không cần xóa những thứ chưa từng xuất hiện trong file nền.
2. **Dùng một file triển khai hoàn chỉnh riêng** thay cho mô hình base + override nếu khác biệt nhiều và quy tắc merge gây khó kiểm soát. Khi đó việc không ghép file dev/base chứa cổng không cần dùng sẽ loại nguy cơ kế thừa.
3. **Nâng phiên bản Compose** theo quy trình của tổ chức và xác minh CLI/runner, rồi dùng `!override`/`!reset` khi thực sự hỗ trợ.
4. **Đánh giá lại các điểm ghép**: tùy trường, một override dùng cùng khóa định danh (ví dụ volume cùng target) có thể ghi đè một phần tử; nhưng đây **không thay thế giải pháp xóa cả danh sách** nếu tồn tại nhiều target/port không mong muốn.

### Mẫu tổ chức an toàn hơn: nền tối thiểu và file theo môi trường

File `compose.yaml` nên chứa những mục **mọi môi trường đều dùng**:

~~~yaml
services:
  api:
    image: example/api:1.0
    environment:
      DB_HOST: db
    networks:
      - backend

networks:
  backend: {}
~~~

File `compose.dev.yaml` mới chứa cấu hình phát triển:

~~~yaml
services:
  api:
    ports:
      - "127.0.0.1:8080:8000"
    volumes:
      - "./src:/app:rw"
    environment:
      APP_MODE: development
      LOG_LEVEL: debug
      TRACE_ENABLED: "true"
~~~

File `compose.prod.yaml` chỉ bổ sung giá trị cần cho prod:

~~~yaml
services:
  api:
    ports:
      - "127.0.0.1:8088:8000"
    environment:
      APP_MODE: production
      LOG_LEVEL: warn
~~~

Hai cách gọi độc lập:

~~~bash
docker compose -f compose.yaml -f compose.dev.yaml config
docker compose -f compose.yaml -f compose.prod.yaml config
~~~

**Không ghép cả dev và prod với nhau.** Khi file nền không có mount/cổng dev, file prod không cần xóa chúng nữa. Đây thường là thiết kế dễ review và tương thích với nhiều phiên bản Compose hơn việc phải “dọn sạch” nhiều lớp override.

Các đoạn mẫu trên chỉ minh họa cấu trúc file, không phải stack runnable: image `example/api:1.0` và service `db` chưa được định nghĩa đầy đủ. Lab runnable ở mục 6 mới là nơi kiểm tra thực hành.

## 11. Giới hạn của `!reset`: không thay thế thiết kế config sạch

Custom tags hữu ích, nhưng không giải quyết mọi vấn đề:

- Bạn vẫn phải biết **đúng key/field** cần reset. Nếu file nền có một mount khác chưa liệt kê, nó có thể vẫn được giữ.
- Reset `ports` không tự thu hồi network access nội bộ: container cùng network vẫn có thể gọi cổng container.
- Xóa `environment.SECRET_NAME` không tự chứng minh secret không còn qua file mount, Dockerfile `ENV`, sidecar hoặc file khác.
- Xóa `volumes` ở một service có thể gây mất đường dẫn dữ liệu ứng dụng hoặc làm container mới nhìn vào storage khác; việc này **không tự xóa named volume cũ**, nhưng có thể khiến ứng dụng trông như mất dữ liệu.
- Một số trường, danh sách hoặc custom tag có hành vi khác theo phiên bản; luôn kiểm tra bằng `config` và sau đó bằng runtime thực tế.
- Đổi lệnh `-f`, profile hoặc project name có thể tạo/kiểm tra một mô hình khác. Ghi lại command chính xác đã dùng để build/test/deploy.

### Phát hiện cấu hình “vắng mặt” có chủ đích

Thay vì chỉ hỏi “trong override đã khai báo gì?”, hãy viết danh sách **điều tuyệt đối không được còn**:

~~~text
Production policy:
- Không publish host port 8080.
- Không bind mount ./dev-notes hoặc ./src.
- Không cấp TRACE_ENABLED.
- Không cấp LEGACY_ENDPOINT.
- Không publish PostgreSQL port 5432 ra host.
- Giữ DB_HOST=db và named volume database.
~~~

Từng điều kiện phải được kiểm tra trên **mô hình cuối**. Khi có thể tự động hóa, chạy parser YAML/JSON phù hợp và viết assertion trong CI theo schema Compose đã chuẩn hóa; tránh kiểm tra bằng một `grep` đơn lẻ khi thứ tự/kiểu dữ liệu có thể thay đổi. Bài này không yêu cầu viết công cụ QA chuyên biệt, nhưng khuyến nghị rõ cách đánh giá “allowlist/denylist” trước `up`.

## 12. Đường dẫn, profiles, extends và các cấu trúc tái sử dụng

Nguy cơ kế thừa không chỉ có khi dùng hai file `-f`. Trong Compose còn những cơ chế tái sử dụng hoặc chọn service:

| Cơ chế | Mục đích | Điểm cần kiểm tra |
| --- | --- | --- |
| `-f file1 -f file2` | Ghép nhiều Compose files theo thứ tự | Port/mount/env sau merge và đường dẫn source. |
| YAML anchors/aliases | Tái sử dụng đoạn YAML trong một file | Không nhầm YAML anchor merge với Compose file merge; phạm vi anchor thuộc YAML document. |
| `x-*` extension fields | Định nghĩa cấu hình tái sử dụng cho tooling/anchors | Key được merge vào service có thể mang biến/debug flag ngoài ý muốn. |
| `extends` | Kế thừa cấu hình từ service khác/tệp khác theo quy tắc Compose | Xem mô hình service sau khi áp dụng kế thừa; không chỉ xem phần con. |
| `include` | Tổ chức nhiều mô hình Compose thành phần | Khác với merge `-f`; có ngữ nghĩa namespace/đường dẫn riêng, cần kiểm tra phiên bản và mô hình cuối. |
| `profiles` | Chọn nhóm service được bật | Profile không tự xóa port/env của một service đang được bật. |
| `COMPOSE_FILE` | Chọn tập file qua biến CLI | CI và laptop có thể ghép bộ file khác nhau. |

**Không dùng các cơ chế này thay cho việc kiểm tra mô hình cuối.** Ví dụ, YAML anchor có thể giúp viết ít dòng hơn nhưng vẫn đưa `TRACE_ENABLED` vào một service không cần; khi nội dung anchor đã được triển khai, kết quả cuối vẫn cần được xác nhận.

### Cảnh báo về đường dẫn trong nhiều file

Giả sử file nền ở `/workspace/app/compose.yaml`, còn file override ở `/workspace/app/deploy/compose.prod.yaml` và ghi:

~~~yaml
volumes:
  - "./data:/data"
~~~

Trong ghép bằng `-f` thông thường, `./data` có thể được hiểu tương đối với **project directory/base file** chứ không phải thư mục `deploy`. Nếu không kiểm tra, bạn có thể mount nhầm `/workspace/app/data` thay vì `/workspace/app/deploy/data`. Vì vậy xem `services.<name>.volumes[].source` sau khi chạy `docker compose ... config`.

Không thay đổi toàn bộ source path sang tuyệt đối một cách máy móc: điều này có thể làm Compose file kém portable giữa developer/CI. Hãy định nghĩa quy ước project directory và kiểm tra bằng CLI trong môi trường thực.

## 13. Gỡ lỗi từng lớp: mô hình ghép hay container cũ?

Khi thấy port, mount hoặc env “không chịu biến mất”, kiểm tra theo thứ tự:

1. **Đúng bộ file?** Lệnh có đủ `-f` và đúng thứ tự không? Có `COMPOSE_FILE`/`--env-file`/`-p`/profile ảnh hưởng không?
2. **Sau merge còn không?** Chạy `docker compose ... config`. Nếu trường vẫn còn, lỗi nằm ở **quy tắc merge hoặc thiết kế file**, chưa phải runtime.
3. **Model đã sạch nhưng container còn cũ?** Đã chạy `up` áp dụng thay đổi chưa, hay chỉ `restart`?
4. **Đang xem đúng project/container?** Kiểm tra tên project, service, ID, labels và volume; có thể đang nhìn tài nguyên của project khác.
5. **Tài nguyên có thể tồn tại nhưng không còn gắn?** Named volume/bind source và port host không hoàn toàn có cùng lifecycle. Không xóa dữ liệu chỉ vì mount đã bị loại khỏi config.
6. **Môi trường container khác mô hình?** Xem user, ENV từ image, `environment`, `env_file`, container ID và thời điểm recreate; đừng chia sẻ secrets từ inspect.

Bảng chẩn đoán:

| Triệu chứng | Lớp sai khả dĩ | Hướng khắc phục |
| --- | --- | --- |
| File prod khai báo `8088`, `config` còn `8080` | Merge sequence `ports` | Dùng `!override` hoặc đưa port dev ra khỏi file nền. |
| `config` chỉ còn `8088`, nhưng `ps`/`inspect` vẫn còn `8080` | Container được tạo bằng mô hình cũ | `up -d` với **đúng tập file mới**, kiểm tra recreate. |
| `/opt/dev-notes` vẫn mount trong prod | Mount khác target được giữ | `volumes: !override` hoặc chỉ khai báo bind dev ở file dev. |
| `app_data:/data` biến thành `./test-data:/data` | Hai mount có cùng target `/data` | Xem target, source và yêu cầu dữ liệu; không xóa volume cũ. |
| `TRACE_ENABLED` vẫn là `true` | Mapping `environment` kế thừa key | `!reset null` hoặc allowlist `environment: !override`. |
| Key environment có giá trị rỗng thay vì biến mất | Dùng `""` để “xóa” | Phân biệt unset/empty/reset; kiểm tra runtime. |
| File override trong thư mục con mount sai host path | Quy tắc base path khi dùng `-f` | Đọc source absolute sau `config`, thống nhất project directory. |
| `!override` bị báo YAML error | CLI không hỗ trợ custom tag | Kiểm tra Compose version; thiết kế lại cấu trúc dev/prod. |
| `docker compose up` chạy project khác lúc review | Thiếu `-f`/`-p` hoặc COMPOSE_FILE thay đổi | Chuẩn hóa lệnh trong script CI; xem project name. |
| Environment trong container không đổi sau sửa YAML | Chỉ chạy `restart` | Dùng `up -d` để áp dụng cấu hình/recreate. |
| DB “mất” dữ liệu sau thay volumes | Gắn volume khác, không phải dữ liệu tự biến mất | Kiểm tra nguồn mount/volume name và backup trước khi can thiệp. |
| DB port `5432` xuất hiện ngoài host | `ports` kế thừa không mong muốn ở service db | Bỏ publish khỏi nền, reset/override ở đúng service, xác minh host IP. |
| Secret/config cũ vẫn được mount | Grant của service còn từ file nền/extends | Kiểm tra `configs`/`secrets` ở mô hình cuối, gỡ có chủ đích. |

Lệnh chẩn đoán cho lab:

~~~bash
docker compose -f compose.yaml -f compose.prod.yaml config -q
docker compose -f compose.yaml -f compose.prod.yaml config
docker compose -f compose.yaml -f compose.prod.yaml ps -a
docker compose -f compose.yaml -f compose.prod.yaml logs --tail=60 api
docker compose -f compose.yaml -f compose.prod.yaml logs --tail=60 db
docker compose -f compose.yaml -f compose.prod.yaml ps -q api
~~~

Khi quan sát container hiện có, lấy ID thật từ `ps -q` và dùng `docker container inspect <ID>`, đối chiếu `Config.Env`, `Mounts`, `NetworkSettings.Ports` và `State`. **Đừng paste toàn bộ metadata chứa biến nhạy cảm** vào nơi công khai.

## 14. Rủi ro bảo mật và dữ liệu bền vững khi kế thừa nhầm

### Cổng và địa chỉ bind

Một port mapping còn sót có thể mở thêm endpoint ngoài ý muốn. Nếu host bind `0.0.0.0` hoặc không chỉ định host IP, phạm vi tiếp cận có thể rộng hơn loopback; cần kiểm tra firewall, routing và chính sách nền tảng. **Bind loopback không thay thế authentication**, nhưng khi chỉ cần dùng trên host thì vẫn nên tránh publish rộng.

### Bind mount và secrets

Một bind mount dev có thể vô tình đưa source code, file cấu hình hoặc file credential từ host vào container mới. Ngay cả mount `:ro` vẫn có **quyền đọc** đối với process trong container. Đừng để thư mục chứa secret của developer ở lớp nền mà chỉ kỳ vọng file prod không nhắc tới thì nó biến mất.

Docker Compose có `secrets` để cấp dữ liệu nhạy cảm theo service, nhưng grant trong cấu hình cũng có thể bị kế thừa; cần kiểm tra **đúng service nào còn đọc được secret**. Không xem `.env` là kho bí mật: giá trị đưa vào `environment` có thể bị lộ qua công cụ inspect hoặc log.

### Named volume

Nếu thay mount target/source ngoài dự kiến, container có thể đọc dữ liệu từ volume không đúng, hoặc một volume cũ vẫn nằm trên Engine nhưng không còn được gắn. **Không dùng `docker compose down --volumes` như một cách sửa merge**, vì nó có thể xóa dữ liệu database. Khi cần đổi storage, phải có kế hoạch backup/migration và xác minh tên project/volume.

### CI/CD và kiểm soát thay đổi

Trước bước `up`/deploy, pipeline nên render mô hình cuối bằng **đúng bộ file/thứ tự và nguồn env**. Kiểm tra chính sách allowlist cổng, mount, secret, environment, hostname và resource names. Khi tách dev/staging/prod, nên có khác biệt **được khai báo rõ**, không phụ thuộc vào việc vắng mặt của key trong override.

## 15. Bài tập thực hành

**Bài 1 — Dự đoán merge.** Với `compose.yaml` và `compose.prod.yaml` của lab, trước khi chạy lệnh hãy lập bảng các cổng, mount và biến môi trường dự kiến của API. Sau đó so với `docker compose -f compose.yaml -f compose.prod.yaml config`. Có bao nhiêu điều khác kỳ vọng ban đầu?

**Bài 2 — Hai cổng cùng tới một target.** Vì sao mapping `127.0.0.1:8080:8000` và `127.0.0.1:8088:8000` có thể cùng tồn tại, dù cùng cổng container `8000`? Nêu các thành phần của uniqueness key đối với `ports`.

**Bài 3 — Bind mount bị giữ lại.** File override chỉ khai báo `app_data:/data` nhưng vẫn còn `./dev-notes:/opt/dev-notes:ro`. Hãy giải thích sự khác nhau giữa hai `target`, rồi dùng `config` tìm source/target của từng mount.

**Bài 4 — Cùng target thay nguồn.** Thử override `./test-data:/data` thay cho `app_data:/data` trên môi trường lab riêng. Theo quy tắc uniqueness của `volumes`, điều gì xảy ra? Tại sao không nên áp dụng thay mount như vậy với database thật mà chưa sao lưu?

**Bài 5 — Biến vắng mặt không bị xóa.** Dự đoán cuối cùng của `APP_MODE`, `LOG_LEVEL`, `TRACE_ENABLED` và `LEGACY_ENDPOINT`. Dùng `config` và `docker compose exec api printenv` để chứng minh sự khác biệt giữa ghi đè giá trị và **không khai báo lại key**.

**Bài 6 — Trị rỗng, null và reset.** So ý nghĩa `TRACE_ENABLED: ""`, `TRACE_ENABLED:` và `TRACE_ENABLED: !reset null`. Trong môi trường có phiên bản Compose hỗ trợ, hãy xác minh khóa nào thực sự biến mất thay vì còn giá trị rỗng.

**Bài 7 — Cố định danh sách ports.** Dùng `ports: !override` chỉ còn `127.0.0.1:8088:8000`. Kiểm tra `config` và `ps` sau `up`. Vì sao chỉ dùng `ports: []` trong file override thường không đủ để xóa mọi port inherited?

**Bài 8 — Cố định danh sách volumes.** Dùng `volumes: !override` chỉ còn `app_data:/data`, giữ nguyên đường dẫn dữ liệu cần lưu. Chạy `config` xác minh bind dev đã biến mất. Có thể kiểm tra runtime mount bằng trường `Mounts` nào của `docker inspect`?

**Bài 9 — Environment allowlist.** Thay toàn bộ `environment` bằng `!override` chỉ còn `APP_MODE`, `LOG_LEVEL` và `DB_HOST`. Có biến nào có thể vô tình thiếu nếu ứng dụng thực sự dùng nhiều biến hơn ví dụ? Hãy đề xuất checklist kiểm tra dependencies.

**Bài 10 — Phiên bản cũ.** CLI của CI không hỗ trợ `!override`. Thiết kế lại `compose.yaml`, `compose.dev.yaml` và `compose.prod.yaml` để file nền không chứa debug port/volume/env. Vì sao cách này giảm nhu cầu reset?

**Bài 11 — Đường dẫn tương đối.** File override nằm trong `deploy/` và chứa `./files:/data`. Khi dùng `-f compose.yaml -f deploy/compose.prod.yaml`, source bind được phân giải từ đâu theo quy tắc file nền? Hãy dùng `config` thay vì đoán.

**Bài 12 — Dữ liệu bền vững.** Sau khi chuyển từ named volume `app_data` sang bind mount cùng `target`, ứng dụng trông như mất dữ liệu. Vì sao không nên chạy `down --volumes`? Những lệnh và metadata nào giúp tìm đúng volume cũ?

**Bài 13 — Audit bảo mật.** Một file dev đã publish `0.0.0.0:9090:9090` cho trang quản trị, còn file prod chỉ thêm `443`. Hãy xác định nguy cơ khi ghép hai file và trình tự chặn triển khai nếu cổng `9090` còn trong `config`.

**Bài 14 — Config/secret cũ.** Service base có grant `secrets: - debug_token`; prod không khai báo grant đó. Nó có chắc đã bị xóa không? Đề xuất cách kiểm tra và quy tắc chỉ cấp secret cần thiết.

**Bài 15 — Quy trình staging.** Viết checklist CI: xác định tập `-f`/thứ tự, nội suy từ đúng env, render `config`, kiểm tra port/host_ip, volume target/source, environment và grants, mới chạy `up -d --wait` rồi kiểm tra `ps`/`inspect` và endpoint. Nêu vì sao test chỉ một cổng không đủ.

**Tiêu chí đạt:** bạn nhận diện được việc **cổng khác khóa được thêm**, **volume khác target được giữ** và **environment key vắng mặt tiếp tục kế thừa**; biết dùng `docker compose config` với đúng bộ file để phát hiện; phân biệt mô hình cuối và container đang chạy; dùng `!reset`/`!override` có kiểm soát hoặc tách cấu hình dev/prod; không làm lộ secret, publish cổng hoặc mất dữ liệu ngoài dự kiến.

## Ghi nhớ

**Trong Docker Compose, file override không tự thay nguyên service.** `ports` thường ghép theo bộ khóa `ip/target/published/protocol`, `volumes` theo `target`, còn `environment` theo tên biến. Vì vậy **một cổng, bind mount hoặc biến không được nhắc lại vẫn có thể còn trong mô hình cuối**. Trước khi chạy stack, luôn xem `docker compose -f ... -f ... config` bằng đúng thứ tự file và nguồn env dự định triển khai. Khi cần xóa/thay toàn bộ, dùng `!reset`/`!override` trên CLI hỗ trợ hoặc thiết kế lại file nền tối thiểu với override dev/prod tách biệt. Sau khi đổi cấu hình, chạy `up` để Compose có thể tạo lại container rồi kiểm tra `ps`/`inspect`; không dùng `restart`, `down --volumes` hoặc việc bỏ key khỏi YAML như một phép sửa ngầm an toàn.
