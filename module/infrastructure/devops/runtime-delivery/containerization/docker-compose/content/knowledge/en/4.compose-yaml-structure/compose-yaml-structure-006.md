# Phân biệt cú pháp ngắn với cú pháp đầy đủ của cùng thuộc tính trong Docker Compose

> **Module:** `DEVOPS_DOCKER_COMPOSE`  
> **Chương:** Cấu trúc Compose YAML  
> **Chủ đề:** Phân biệt cú pháp ngắn với cú pháp đầy đủ của cùng thuộc tính

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Nhận diện **short syntax** (cú pháp ngắn) và **long syntax** (cú pháp đầy đủ) trong tệp `compose.yaml`.
2. Diễn giải đúng ý nghĩa của các trường hợp điển hình: `ports`, `volumes`, `depends_on`, `networks`, `environment`, `build`, `secrets` và `env_file`.
3. Chuyển một thuộc tính từ dạng ngắn sang dạng đầy đủ **mà giữ nguyên hành vi mong muốn**, đồng thời nhận biết trường bổ sung nào làm thay đổi hành vi.
4. Sử dụng `docker compose config` để quan sát cấu hình mà Compose phân tích, thay vì chỉ nhìn hình thức YAML.
5. Tránh các lỗi khó phát hiện về địa chỉ bind, quyền ghi, readiness, đường dẫn tương đối, biến môi trường và secrets khi triển khai stack phát triển/kiểm thử tích hợp.

## 1. Vì sao cùng một thuộc tính có nhiều cách viết?

Docker Compose dùng YAML để khai báo các service, network, volume, biến môi trường, healthcheck và nhiều tài nguyên khác. Một số thuộc tính hỗ trợ cả biểu diễn **ngắn, súc tích** và biểu diễn **đầy đủ, có cấu trúc**. Điều này giúp file dễ đọc khi nhu cầu đơn giản, đồng thời cho phép khai báo thêm chi tiết khi cần.

Ví dụ, cả hai biểu diễn sau đều yêu cầu publish cổng **8080 trên máy host** đến cổng **80 trong container**, ràng buộc địa chỉ host là `127.0.0.1`:

**Cú pháp ngắn:**

~~~yaml
services:
  web:
    image: nginx:alpine
    ports:
      - "127.0.0.1:8080:80"
~~~

**Cú pháp đầy đủ:**

~~~yaml
services:
  web:
    image: nginx:alpine
    ports:
      - target: 80
        published: "8080"
        host_ip: 127.0.0.1
        protocol: tcp
~~~

Trong ví dụ trên, giao thức TCP là mặc định, vì vậy khai báo `protocol: tcp` chỉ làm rõ ý định. Dạng đầy đủ dùng từng khóa riêng nên thuận tiện hơn khi muốn mô tả thêm các thuộc tính hỗ trợ.

**Điểm cốt lõi:** “ngắn” và “đầy đủ” mô tả **cách biểu diễn dữ liệu YAML**, không phải hai chế độ chạy Docker khác nhau. Khi hai biểu diễn diễn đạt cùng các lựa chọn, Compose sẽ hướng tới cùng cấu hình chạy. Nhưng nếu bản đầy đủ bổ sung điều kiện, quyền hay tùy chọn khác mặc định, **hành vi sẽ khác**.

### Phân biệt hình thức trong YAML

- **Chuỗi:** `"127.0.0.1:8080:80"` là một giá trị scalar, Compose tự phân tích các thành phần bên trong.
- **Danh sách:** `- backend` là một phần tử trong list, thường dùng khi thuộc tính chỉ cần tên.
- **Mapping:** `backend: {}` hoặc `target: 80` là các cặp khóa–giá trị, cho phép biểu diễn nhiều trường con.
- **Mapping lồng nhau:** `depends_on: db: condition: service_healthy` chỉ là cách mô tả ngắn bằng văn bản; trong YAML thực tế phải thụt lề mỗi cấp.

Dù chọn cách nào, YAML vẫn phải đúng cấp thụt lề bằng spaces; không sử dụng tab để thụt lề.

## 2. Bảng đối chiếu các thuộc tính thường gặp

| Thuộc tính | Dạng ngắn thường gặp | Dạng đầy đủ tương ứng | Khi nên dùng đầy đủ |
| --- | --- | --- | --- |
| `ports` | Chuỗi `HOST:CONTAINER` | Mapping `target`, `published`, `host_ip`, `protocol` | Muốn thể hiện rõ IP bind, giao thức, cổng |
| `volumes` | Chuỗi `SOURCE:TARGET[:MODE]` | Mapping `type`, `source`, `target`, `read_only` và tùy chọn theo loại mount | Muốn diễn đạt chính xác bind/volume, quyền và tùy chọn mount |
| `depends_on` | Danh sách tên service | Mapping tên service → `condition` và các thuộc tính hỗ trợ | Muốn chờ `service_healthy` hoặc tác vụ hoàn thành |
| `networks` | Danh sách tên mạng | Mapping tên mạng → options | Muốn aliases hoặc cấu hình kết nối riêng |
| `environment` | Danh sách `KEY=VALUE` | Mapping `KEY: VALUE` | Muốn dễ đọc và quản lý từng biến |
| `build` | Đường dẫn context dạng chuỗi | Mapping `context`, `dockerfile`, `args`, ... | Muốn chọn Dockerfile hoặc tham số build riêng |
| `secrets` | Danh sách tên secret | Danh sách mapping `source`, `target`, ... | Muốn điều khiển tên/đường dẫn tệp secret trong container |
| `env_file` | Danh sách đường dẫn tệp | Danh sách mapping `path` và các tùy chọn được Compose hỗ trợ | Muốn xử lý tệp tùy chọn hoặc định dạng cụ thể |

**Không phải mọi thuộc tính Compose đều có cả hai biểu diễn.** Ví dụ `healthcheck` chủ yếu là một mapping chứa `test`, `interval`, `timeout` và các trường kiểm tra; không có dạng chuỗi ngắn tương đương cho toàn bộ healthcheck. Cũng không nên nhầm mọi cách viết “một dòng” của YAML với short syntax được Compose Specification hỗ trợ.

## 3. `ports`: từ chuỗi cổng sang mapping rõ nghĩa

### 3.1. Hai cách biểu diễn tương đương

**Ngắn:**

~~~yaml
services:
  api:
    image: nginx:alpine
    ports:
      - "127.0.0.1:8080:80/tcp"
~~~

**Đầy đủ:**

~~~yaml
services:
  api:
    image: nginx:alpine
    ports:
      - target: 80
        published: "8080"
        host_ip: 127.0.0.1
        protocol: tcp
~~~

Đọc các khóa:

- `target` là cổng **bên trong container** mà ứng dụng lắng nghe.
- `published` là cổng được công bố trên máy host. Dùng chuỗi để diễn đạt rõ cổng và tránh các quy tắc ép kiểu YAML không cần thiết.
- `host_ip` là địa chỉ host mà Docker bind cổng; `127.0.0.1` giới hạn giao diện loopback trong cấu hình thông dụng.
- `protocol` là `tcp` hoặc `udp`; nếu bỏ qua thì mặc định là TCP.

### 3.2. Lỗi dễ nhầm

~~~yaml
ports:
  - "8080:80"
~~~

Biểu diễn này publish cổng mà không chỉ rõ IP host, nên Docker thường bind trên các giao diện host theo cấu hình Engine. Đây **không tương đương** với `"127.0.0.1:8080:80"` nếu mục tiêu là chỉ cho phép truy cập từ máy cục bộ.

Không đảo ngược `target` và `published`: trong `"8080:80"`, **8080 là cổng host**, còn **80 là cổng container**. Các service liên lạc với nhau qua mạng Docker thường dùng **tên service + cổng container**, không dùng cổng publish của host.

Nếu cần publish một cổng UDP, phải khai báo giao thức tương ứng, ví dụ `"127.0.0.1:5353:53/udp"` hoặc `protocol: udp`. Không nên đổi cú pháp và vô tình bỏ qua giao thức.

## 4. `volumes`: từ chuỗi mount sang khai báo loại và quyền

### 4.1. Named volume: hai cách tương đương

**Ngắn:**

~~~yaml
services:
  db:
    image: postgres:17-alpine
    volumes:
      - "db_data:/var/lib/postgresql/data"

volumes:
  db_data: {}
~~~

**Đầy đủ:**

~~~yaml
services:
  db:
    image: postgres:17-alpine
    volumes:
      - type: volume
        source: db_data
        target: /var/lib/postgresql/data

volumes:
  db_data: {}
~~~

Cả hai đều mount **named volume** `db_data` vào đường dẫn dữ liệu của PostgreSQL. Docker quản lý vị trí vật lý của named volume; dữ liệu thường còn lại khi container bị xóa và tạo lại.

### 4.2. Bind mount ở chế độ chỉ đọc

**Ngắn:**

~~~yaml
services:
  api:
    image: alpine:3
    command: ["sleep", "infinity"]
    volumes:
      - "./config:/app/config:ro"
~~~

**Đầy đủ:**

~~~yaml
services:
  api:
    image: alpine:3
    command: ["sleep", "infinity"]
    volumes:
      - type: bind
        source: ./config
        target: /app/config
        read_only: true
~~~

Ở đây:

- `type: bind` khẳng định dữ liệu đến từ một đường dẫn trên host.
- `source: ./config` là đường dẫn nguồn tương đối tới thư mục dự án Compose.
- `target: /app/config` là đường dẫn bên trong container.
- `read_only: true` tương ứng với hậu tố `:ro`.

Mặc định mount có thể ghi nếu không có `:ro` hay `read_only: true`; quyền ở hệ thống file thực tế vẫn có thể giới hạn thêm.

### 4.3. Khi đầy đủ biểu đạt được nhiều hơn

Cú pháp đầy đủ hỗ trợ những tùy chọn theo từng kiểu mount, chẳng hạn:

~~~yaml
services:
  api:
    image: alpine:3
    command: ["sleep", "infinity"]
    volumes:
      - type: bind
        source: ./config
        target: /app/config
        read_only: true
        bind:
          create_host_path: false
~~~

`bind.create_host_path: false` yêu cầu không âm thầm tạo thư mục nguồn nếu đường dẫn trên host không tồn tại. Tùy chọn này hữu ích trong kiểm thử tích hợp vì lỗi thiếu cấu hình phải được phát hiện sớm, thay vì ứng dụng vô tình nhận một thư mục rỗng. Để chạy ví dụ, phải tạo `./config` trước.

**Lưu ý:** Cú pháp ngắn của bind mount có thể có hành vi tạo đường dẫn nguồn còn thiếu để tương thích với cách dùng cũ; vì thế hai biểu diễn ở đây **không còn hoàn toàn tương đương** khi thêm `create_host_path: false`.

### 4.4. Named volume, bind mount và dữ liệu bền vững

| Phân loại | Ví dụ `source` | Phù hợp với |
| --- | --- | --- |
| Named volume | `db_data` | Dữ liệu database cần tồn tại khi container được tạo lại |
| Bind mount | `./config` | Mã nguồn, cấu hình cần sửa trực tiếp trên host |
| Read-only bind | `./config` + `read_only: true` | Cấp cấu hình cho ứng dụng nhưng tránh ghi từ container |

Không dùng `docker compose down -v` cho database cần giữ dữ liệu: tùy chọn `-v` có thể xóa named volume. Cú pháp đầy đủ không tự bảo đảm dữ liệu an toàn; cách quản lý backup, migration và vòng đời volume vẫn là vấn đề riêng.

## 5. `depends_on`: khác biệt quan trọng nhất là điều kiện sẵn sàng

### 5.1. Dạng ngắn và mapping tương đương

**Ngắn:**

~~~yaml
services:
  api:
    image: nginx:alpine
    depends_on:
      - db
  db:
    image: postgres:17-alpine
    environment:
      POSTGRES_PASSWORD: local-demo-only
~~~

**Đầy đủ có cùng ý nghĩa về thứ tự khởi động:**

~~~yaml
services:
  api:
    image: nginx:alpine
    depends_on:
      db:
        condition: service_started
  db:
    image: postgres:17-alpine
    environment:
      POSTGRES_PASSWORD: local-demo-only
~~~

Cả hai biểu diễn đều yêu cầu Compose xử lý phụ thuộc `db` trước `api` khi khởi động stack. Tuy nhiên, **container được khởi động không đồng nghĩa database đã sẵn sàng nhận kết nối**. Đây là hạn chế chung của hai ví dụ trên.

Mật khẩu viết trực tiếp trong ví dụ này chỉ để rút ngắn hình minh họa cú pháp; trong stack thực hành nên dùng `secrets`.

### 5.2. Dạng đầy đủ thêm readiness

Khi API phải chờ PostgreSQL sẵn sàng ở thời điểm khởi tạo, dùng `condition: service_healthy` kết hợp healthcheck thực sự ở `db`:

~~~yaml
services:
  api:
    image: nginx:alpine
    depends_on:
      db:
        condition: service_healthy

  db:
    image: postgres:17-alpine
    environment:
      POSTGRES_USER: app
      POSTGRES_DB: appdb
      POSTGRES_PASSWORD: local-demo-only
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U $$POSTGRES_USER -d $$POSTGRES_DB"]
      interval: 5s
      timeout: 3s
      retries: 10
      start_period: 10s
~~~

Ký hiệu `$$` được Compose dùng để giữ dấu `$` cho shell bên trong container, tránh nội suy biến `POSTGRES_USER`/`POSTGRES_DB` từ môi trường máy host.

Tại đây, dạng đầy đủ **đã thêm hành vi mới**: Compose chờ healthcheck `db` báo healthy trước khi khởi tạo service phụ thuộc. Nó không tương đương với dạng ngắn chỉ chờ service started.

**Giới hạn cần hiểu:** `depends_on` không giám sát và đảm bảo kết nối mãi mãi sau khi ứng dụng đã chạy. Database có thể ngắt kết nối ở bất kỳ thời điểm nào; ứng dụng vẫn cần timeout, retry có kiểm soát và xử lý lỗi. Healthcheck `pg_isready` xác nhận PostgreSQL chấp nhận kết nối, nhưng không phải bài kiểm thử đầy đủ về đăng nhập hay tính đúng đắn của nghiệp vụ.

### 5.3. Khi nào dùng `service_completed_successfully`?

Với tác vụ chạy một lần, ví dụ job migration cần hoàn tất trước khi API chạy, dạng đầy đủ có thể sử dụng `condition: service_completed_successfully`:

~~~yaml
services:
  api:
    image: nginx:alpine
    depends_on:
      migrate:
        condition: service_completed_successfully

  migrate:
    image: alpine:3
    command: ["sh", "-c", "echo 'migration demo completed'"]
~~~

Đây chỉ minh họa quan hệ giữa **job hoàn tất thành công** và service phụ thuộc. Lệnh `echo` không thực hiện migration thật; ứng dụng thực tế phải cung cấp chương trình migration và điều kiện kết thúc đúng. Cú pháp ngắn `depends_on: [migrate]` không diễn đạt được yêu cầu chờ job hoàn tất thành công này.

## 6. `networks`: danh sách tên mạng và mapping cấu hình mạng

### 6.1. Hai cách tương đương

**Ngắn:**

~~~yaml
services:
  api:
    image: nginx:alpine
    networks:
      - backend

networks:
  backend: {}
~~~

**Đầy đủ:**

~~~yaml
services:
  api:
    image: nginx:alpine
    networks:
      backend: {}

networks:
  backend: {}
~~~

Trong cả hai, service `api` được nối vào mạng `backend`. Compose tạo mạng ở cấp project nếu mạng chưa có và cấu hình không khai báo nó là external.

### 6.2. Dạng đầy đủ có thể thêm alias

~~~yaml
services:
  api:
    image: nginx:alpine
    networks:
      backend:
        aliases:
          - internal-api

networks:
  backend: {}
~~~

Alias cho phép các service khác cùng mạng `backend` phân giải `internal-api` đến service `api`. Việc thêm alias thay đổi khả năng truy cập bằng tên, vì vậy cấu hình này **khác** ví dụ ngắn ở trên.

Tên service vốn đã là tên DNS thường dùng giữa các container cùng mạng. Alias nên được sử dụng có chủ đích để phục vụ cấu hình của thành phần phụ thuộc, không tự tạo khi không cần thiết.

### Cẩn thận với trường `networks` ở hai cấp

- `services.api.networks` mô tả **service kết nối với những mạng nào**.
- `networks` ở cấp gốc khai báo **tài nguyên mạng** của Compose project.

Đây là hai vị trí cấu hình khác nhau, không phải cú pháp ngắn và đầy đủ của cùng một trường. Lỗi thụt lề khiến `backend` bị đặt sai cấp thường dẫn đến YAML hợp lệ nhưng cấu hình Compose không hợp lệ.

## 7. `environment`: danh sách `KEY=VALUE` và mapping khóa–giá trị

### 7.1. Hai cách tương đương

**Ngắn:**

~~~yaml
services:
  api:
    image: alpine:3
    command: ["sh", "-c", "env | sort"]
    environment:
      - DB_HOST=db
      - DB_PORT=5432
      - APP_DEBUG=false
~~~

**Đầy đủ:**

~~~yaml
services:
  api:
    image: alpine:3
    command: ["sh", "-c", "env | sort"]
    environment:
      DB_HOST: db
      DB_PORT: "5432"
      APP_DEBUG: "false"
~~~

Ở cả hai, ứng dụng nhận ba biến môi trường dưới dạng chuỗi trong container. Mapping dễ đọc khi số biến tăng lên; danh sách `KEY=VALUE` thuận tiện khi chuyển đổi từ các lệnh shell.

**Bẫy YAML:** Giá trị như `false`, `true`, `123` có thể bị parser hiểu theo kiểu dữ liệu khác chuỗi nếu không có dấu nháy. Để giữ ý nghĩa biến môi trường, nên viết `APP_DEBUG: "false"` và `DB_PORT: "5432"` ở dạng mapping.

### 7.2. Nội suy biến: cả hai dạng đều có thể dùng

~~~yaml
services:
  api:
    image: alpine:3
    command: ["env"]
    environment:
      DB_HOST: db
      DB_PORT: "${DB_PORT:-5432}"
~~~

`${DB_PORT:-5432}` là biểu thức **nội suy của Compose**. Compose lấy giá trị từ shell hoặc nguồn `.env` phù hợp; nếu biến chưa có hoặc rỗng thì dùng mặc định `5432`. Sau khi nội suy, `environment` là phần đưa giá trị vào container.

Phân biệt ba thứ thường bị nhầm:

| Thành phần | Thời điểm áp dụng | Vai trò |
| --- | --- | --- |
| `.env` cạnh project | Khi Compose phân tích cấu hình | Cung cấp giá trị để nội suy YAML |
| `environment` trong service | Khi tạo container | Cấp biến môi trường cho tiến trình container |
| `env_file` trong service | Khi tạo container | Đọc hàng loạt biến từ tệp và đưa vào môi trường container |

Biến xuất hiện trong `.env` **không tự động xuất hiện trong mọi container**. Nếu chỉ cần cung cấp giá trị cho một service, có thể dùng `environment` hoặc `env_file`. Tránh đưa password/token nhạy cảm vào bản YAML hoặc cấu hình chia sẻ.

## 8. `build`: một đường dẫn hay một cấu trúc build

### 8.1. Hai cách tương đương trong trường hợp đơn giản

**Ngắn:**

~~~yaml
services:
  api:
    build: .
~~~

**Đầy đủ:**

~~~yaml
services:
  api:
    build:
      context: .
~~~

Cả hai dùng thư mục hiện tại làm **build context**, tìm Dockerfile mặc định theo quy tắc build. Build context quyết định những file nào có thể được gửi đến Docker build; nên dùng `.dockerignore` để loại các tệp không cần thiết và secret.

### 8.2. Dạng đầy đủ bổ sung tùy chọn

~~~yaml
services:
  api:
    build:
      context: ./api
      dockerfile: Dockerfile.dev
      args:
        APP_MODE: development
~~~

Trong ví dụ này:

- `context: ./api` chỉ định thư mục làm ngữ cảnh build.
- `dockerfile: Dockerfile.dev` chọn Dockerfile khác mặc định, được phân giải theo ngữ cảnh build.
- `args` cấp giá trị build-time cho các `ARG` tương ứng trong Dockerfile; nó không tự động cấp biến runtime cho container.

Vì context và Dockerfile đã đổi, **không thể nói** cấu hình mới hoàn toàn tương đương `build: .`. Điều quan trọng là biết mỗi trường mới thay đổi gì. Không truyền secret bằng `build.args` trong dự án thật vì giá trị có thể xuất hiện trong metadata/lịch sử build; dùng cơ chế build secrets phù hợp.

## 9. `secrets` và `env_file`: hai ví dụ dễ bị nhầm với biến môi trường

### 9.1. Secret cấp cho service

Giả sử ở cấp gốc đã có:

~~~yaml
secrets:
  db_password:
    file: ./secrets/db_password.txt
~~~

**Dạng ngắn trong service:**

~~~yaml
services:
  db:
    image: postgres:17-alpine
    secrets:
      - db_password
~~~

**Dạng đầy đủ tương ứng:**

~~~yaml
services:
  db:
    image: postgres:17-alpine
    secrets:
      - source: db_password
        target: db_password
~~~

Với container Linux, hai cách này cung cấp secret dưới tên `db_password`, mặc định được đọc tại `/run/secrets/db_password`. `source` là tên secret đã khai báo; `target` chỉ định tên hoặc đường dẫn tệp secret trong container theo quy tắc của Compose.

Dạng đầy đủ có thể dùng `target` khác để đổi vị trí/tên tệp mà ứng dụng đọc. Khi đổi target, hãy cập nhật biến như `POSTGRES_PASSWORD_FILE` cho khớp:

~~~yaml
services:
  db:
    image: postgres:17-alpine
    environment:
      POSTGRES_PASSWORD_FILE: /run/secrets/postgres_pass
    secrets:
      - source: db_password
        target: postgres_pass

secrets:
  db_password:
    file: ./secrets/db_password.txt
~~~

Ở đây mật khẩu vẫn lấy từ tệp nguồn `./secrets/db_password.txt`, nhưng được mount trong container với tên `postgres_pass`. Việc dùng long syntax không tự mã hóa tệp trên host; chính sách bảo vệ file và hệ thống cấp phát secrets vẫn quan trọng.

### 9.2. `env_file`: đường dẫn ngắn và cấu trúc `path`

Giả sử có tệp `./api.env` chứa các biến không nhạy cảm:

~~~dotenv
DB_HOST=db
DB_PORT=5432
~~~

**Ngắn:**

~~~yaml
services:
  api:
    image: alpine:3
    env_file:
      - ./api.env
~~~

**Đầy đủ:**

~~~yaml
services:
  api:
    image: alpine:3
    env_file:
      - path: ./api.env
~~~

Hai cách đều nạp biến từ cùng tệp vào môi trường container. Trong các phiên bản Compose hỗ trợ cấu trúc đầy đủ cho `env_file`, các trường bổ sung có thể kiểm soát liệu file có bắt buộc tồn tại hoặc cách diễn giải nội dung; khi dùng các trường nâng cao, phải kiểm tra khả năng hỗ trợ của Compose plugin trong môi trường chạy.

**Cần nhớ:** `env_file` của service dùng để cấp biến **cho container**. File `.env` mặc định của Compose thường được dùng để **nội suy trong tệp YAML**. Chúng có thể trùng đường dẫn theo lựa chọn của người viết, nhưng là hai cơ chế khác nhau.

### 9.3. `configs` cũng có cách viết tương tự

Khi cần cung cấp tệp cấu hình không nhạy cảm bằng Compose `configs`, có thể cấp bằng tên:

~~~yaml
services:
  api:
    image: alpine:3
    command: ["sleep", "infinity"]
    configs:
      - app_settings

configs:
  app_settings:
    file: ./settings.yaml
~~~

Hoặc chỉ rõ source/target:

~~~yaml
services:
  api:
    image: alpine:3
    command: ["sleep", "infinity"]
    configs:
      - source: app_settings
        target: /etc/app/settings.yaml

configs:
  app_settings:
    file: ./settings.yaml
~~~

Cách thứ hai **thay đổi vị trí mount** so với vị trí mặc định của cú pháp ngắn; do đó không phải ví dụ chuyển đổi tương đương tuyệt đối. `configs` dành cho dữ liệu cấu hình; không nên dùng để thay thế `secrets` khi có mật khẩu hoặc token nhạy cảm.

## 10. Thực hành chuyển đổi một stack nhỏ

Ta bắt đầu với hai service: `db` chạy PostgreSQL, `adminer` cung cấp giao diện quản trị database. Việc đặt cả hai lên một mạng nội bộ, lưu dữ liệu trong volume và chỉ publish giao diện Adminer ra loopback là tình huống thực tế trong môi trường dev.

**Phiên bản dùng cú pháp ngắn khi có thể:**

~~~yaml
services:
  db:
    image: postgres:17-alpine
    environment:
      POSTGRES_USER: app
      POSTGRES_DB: appdb
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    volumes:
      - db_data:/var/lib/postgresql/data
    secrets:
      - db_password
    networks:
      - backend
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U app -d appdb"]
      interval: 5s
      timeout: 3s
      retries: 10

  adminer:
    image: adminer:latest
    depends_on:
      - db
    environment:
      ADMINER_DEFAULT_SERVER: db
    ports:
      - "127.0.0.1:8080:8080"
    networks:
      - backend

networks:
  backend: {}

volumes:
  db_data: {}

secrets:
  db_password:
    file: ./secrets/db_password.txt
~~~

Cấu hình sử dụng cú pháp ngắn cho `volumes`, `secrets`, `networks`, `depends_on` và `ports`; `environment` đang ở dạng mapping. Các trường `healthcheck` không có dạng ngắn tương ứng cho toàn bộ khối cấu hình.

**Phiên bản chuyển các thuộc tính sang cú pháp đầy đủ, giữ ý nghĩa ban đầu:**

~~~yaml
services:
  db:
    image: postgres:17-alpine
    environment:
      POSTGRES_USER: app
      POSTGRES_DB: appdb
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    volumes:
      - type: volume
        source: db_data
        target: /var/lib/postgresql/data
    secrets:
      - source: db_password
        target: db_password
    networks:
      backend: {}
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U app -d appdb"]
      interval: 5s
      timeout: 3s
      retries: 10

  adminer:
    image: adminer:latest
    depends_on:
      db:
        condition: service_started
    environment:
      ADMINER_DEFAULT_SERVER: db
    ports:
      - target: 8080
        published: "8080"
        host_ip: 127.0.0.1
        protocol: tcp
    networks:
      backend: {}

networks:
  backend: {}

volumes:
  db_data: {}

secrets:
  db_password:
    file: ./secrets/db_password.txt
~~~

Ở đây, `depends_on.db.condition: service_started` giữ cùng ý nghĩa khởi động như danh sách `- db`. Nếu muốn bảo đảm Adminer chỉ được khởi tạo sau khi database qua healthcheck, **chủ động đổi** thành `condition: service_healthy`; đây là một cải tiến chức năng, không đơn thuần đổi hình thức.

### Chuẩn bị và chạy

Tạo file secret trước khi chạy Compose. Trong Bash/Zsh:

~~~bash
mkdir -p secrets
printf '%s' 'local-demo-only-password' > secrets/db_password.txt
~~~

Với PowerShell, tránh BOM khi ghi file:

~~~powershell
New-Item -ItemType Directory -Force secrets | Out-Null
[System.IO.File]::WriteAllText(
  (Join-Path (Get-Location) "secrets/db_password.txt"),
  "local-demo-only-password",
  (New-Object System.Text.UTF8Encoding($false))
)
~~~

Không commit tệp mật khẩu vào Git. Tệp ở trên chỉ phục vụ môi trường phát triển cục bộ.

Dùng **một phiên bản Compose tại một thời điểm** làm nội dung `compose.yaml`, sau đó:

~~~bash
docker compose config --quiet
docker compose config
docker compose up -d
docker compose ps
docker compose logs --tail=50 db
~~~

Kết nối Adminer tại `http://127.0.0.1:8080` với hệ quản trị PostgreSQL, server `db`, người dùng `app`, mật khẩu từ tệp secret, database `appdb`. Đăng nhập thành công sẽ cho thấy service trên cùng mạng Docker có thể giao tiếp bằng tên DNS `db`.

**Không chạy đồng thời hai phiên bản trên cùng project và cổng host 8080.** Khi thử đổi cú pháp, sửa `compose.yaml` rồi chạy lại Compose với project hiện có. Nếu lưu hai phiên bản ở hai file tách biệt, dùng lệnh `docker compose -f <file> config` để kiểm tra từng tệp; đường dẫn secret trong hai file cần được đặt tương ứng với vị trí file Compose.

### Quan sát cấu hình đã được chuẩn hóa

`docker compose config` đọc, kiểm tra, nội suy và hiển thị cấu hình sau khi Compose xử lý. Trong đầu ra, một số thuộc tính ngắn có thể xuất hiện ở dạng mapping dài, giúp hiểu rõ `target`, `published`, `source` hoặc `condition` được Compose suy ra. Đây là cách tốt để rà soát chuyển đổi.

Tuy nhiên, **không nên so sánh bằng văn bản thuần từng dòng** rồi kết luận hai phiên bản không tương đương: thứ tự, giá trị mặc định và cách công cụ in YAML có thể khác. Hãy đối chiếu ý nghĩa các khóa và kiểm tra hành vi quan trọng như cổng publish, vị trí mount, điều kiện phụ thuộc.

Nếu chạy trên CI, có thể dùng `docker compose config --quiet` để phát hiện lỗi cú pháp trước khi dựng stack; sau đó cần test kết nối, readiness và dữ liệu bền vững riêng. Phân tích cấu hình không chứng minh image tải được hoặc ứng dụng hoạt động.

Dọn stack sau khi thực hành:

~~~bash
docker compose down
~~~

Lệnh này không xóa named volume theo mặc định. **Chỉ dùng `docker compose down -v` nếu chủ động muốn xóa dữ liệu của volume**.

## 11. Những nhầm lẫn phổ biến khi chuyển giữa hai dạng

| Tình huống | Sai lầm | Cách hiểu đúng |
| --- | --- | --- |
| Chuyển `ports` | Đổi `8080:80` thành `target: 8080, published: 80` | `target` là cổng trong container, `published` là cổng host |
| Bỏ `127.0.0.1` | Coi `"8080:80"` giống `"127.0.0.1:8080:80"` | Phạm vi địa chỉ host được bind có thể thay đổi |
| Chuyển `volumes` | Đổi từ `type: bind` sang `type: volume` | Hai loại nguồn lưu trữ khác nhau, không tương đương |
| Đổi `:ro` | Quên `read_only: true` | Container có thể có quyền ghi vào mount |
| Chuyển `depends_on` | Coi `service_healthy` giống `service_started` | `service_healthy` cần healthcheck thành công |
| Chuyển `networks` | Nhầm khai báo mạng cấp gốc và mạng gắn vào service | Cần khai báo đúng ở cả hai cấp khi dùng mạng có tên |
| Chuyển `environment` | Để `DEBUG: false` hoặc `PORT: 8080` không có nháy | Nên biểu diễn giá trị biến môi trường ở dạng chuỗi |
| Chuyển `secrets` | Đổi `target` mà không đổi đường dẫn ứng dụng đọc | Tệp secret trong container sẽ có tên/đường dẫn mới |
| Chuyển `build` | Sửa `context` hoặc `dockerfile` rồi cho rằng tương đương | Build có thể dùng tệp nguồn hoặc Dockerfile khác |
| So sánh hai file | Chỉ dựa vào số dòng YAML | Cần xem dữ liệu sau `config` và test hành vi quan trọng |

**Quy trình an toàn khi chuyển đổi:**

1. Đọc giá trị của thuộc tính dạng ngắn và xác định **ý nghĩa từng phần**.
2. Viết bản đầy đủ với trường bắt buộc và các mặc định cần giữ; không tự thêm tùy chọn chưa được yêu cầu.
3. Chạy `docker compose config --quiet`, rồi xem `docker compose config` để kiểm tra giá trị đã được phân tích.
4. Kiểm tra lại điểm có tác động khi vận hành: host IP/cổng, kiểu mount/quyền, hostname trong network, readiness và đường dẫn secret.
5. Với stack phát triển hoặc kiểm thử, xác minh bằng `docker compose up -d`, `ps`, `logs` và một kiểm thử kết nối thực tế.

## 12. Bài tập tự kiểm tra

**Bài 1 — Đổi cổng:** Chuyển `"127.0.0.1:8081:8080"` thành long syntax. Chỉ rõ giá trị của `target`, `published` và `host_ip`. Sau đó thử đổi `host_ip` và giải thích phạm vi truy cập thay đổi thế nào.

**Bài 2 — Quyền mount:** Chuyển `"./config:/etc/app:ro"` sang mapping đầy đủ. Giải thích chuyện gì xảy ra nếu quên `read_only`, và thêm `bind.create_host_path: false` khi muốn phát hiện thiếu thư mục nguồn.

**Bài 3 — Phụ thuộc:** Hai cấu hình sau có tương đương không?

~~~yaml
# A
depends_on:
  - db
~~~

~~~yaml
# B
depends_on:
  db:
    condition: service_healthy
~~~

Trả lời dựa trên thời điểm ứng dụng được tạo và vai trò của healthcheck. Đề xuất phương án xử lý khi DB mất kết nối sau khi API đã chạy.

**Bài 4 — Biến môi trường:** Viết lại:

~~~yaml
environment:
  - DB_HOST=db
  - DB_PORT=5432
  - APP_DEBUG=false
~~~

thành mapping bảo đảm các giá trị là chuỗi. Giải thích sự khác nhau giữa `.env`, `env_file` và `environment`.

**Bài 5 — Secrets:** Chuyển `secrets: [db_password]` trong service thành dạng đầy đủ. Sau đó đổi `target` thành `postgres_pass`, cập nhật `POSTGRES_PASSWORD_FILE` và giải thích vì sao đường dẫn trong container thay đổi dù tệp nguồn không đổi.

**Bài 6 — Đối chiếu cấu hình:** Dùng hai phiên bản Compose ở mục 10, kiểm tra `config`, xác nhận port publish, named volume, network, secret và thứ tự khởi động có cùng ý nghĩa. Sau đó chỉ đổi `condition` sang `service_healthy`, quan sát khác biệt mong đợi khi database cần thời gian khởi tạo.

**Tiêu chí hoàn thành:** Bạn phân biệt được phần nào là **chuyển đổi biểu diễn tương đương** và phần nào là **thay đổi hành vi**, đọc được cả hai dạng, và biết cách kiểm tra stack thật bằng Compose CLI.

## Kết luận

Cú pháp ngắn tối ưu cho cấu hình đơn giản; cú pháp đầy đủ biểu diễn rõ các thành phần và mở đường cho những lựa chọn vận hành chi tiết hơn. Giá trị của việc hiểu cả hai nằm ở **khả năng đọc đúng và chuyển đổi mà không vô tình đổi hành vi**: một cổng có thể bind ra giao diện khác, một mount có thể trở thành ghi được, hay một dependency có thể chờ readiness thay vì chỉ chờ container started. Khi thiết kế stack nhiều container với service, network, volume, biến môi trường, healthcheck và secrets, hãy chọn cách viết dễ kiểm tra nhất cho nhóm và luôn xác minh bằng `docker compose config` cùng kiểm thử phù hợp.
