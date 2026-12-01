# Nhận diện phạm vi phát triển, kiểm thử và triển khai trên một máy chủ

## 1. Vì sao cần phân biệt ba phạm vi?

Docker Compose cho phép mô tả một ứng dụng gồm nhiều container trong một hoặc nhiều tệp YAML: những dịch vụ nào cần chạy, cách chúng giao tiếp qua network, nơi lưu dữ liệu bằng volume, biến môi trường, healthcheck và thứ tự phụ thuộc. Cùng một mô hình `ứng dụng + cơ sở dữ liệu + dịch vụ phụ trợ` có thể xuất hiện trên laptop lập trình viên, trong pipeline kiểm thử hoặc trên máy chủ chạy thật. Tuy nhiên, **mục tiêu vận hành của ba môi trường không giống nhau**, nên không thể lấy nguyên mọi lựa chọn cấu hình ở môi trường này áp dụng sang môi trường kia.

Bài này tập trung vào câu hỏi: **Khi nào Docker Compose phù hợp cho phát triển, kiểm thử tích hợp và triển khai trên một máy chủ?** Người học sẽ biết xác định ranh giới trách nhiệm của Compose, chọn cấu hình phù hợp từng môi trường, xử lý phụ thuộc và dữ liệu, đồng thời nhận ra các dấu hiệu cần một giải pháp điều phối nhiều máy chủ.

Giả sử nhóm xây dựng một API quản lý hàng tồn kho dùng PostgreSQL. Ba nhu cầu thường gặp:

- **Phát triển:** lập trình viên chỉnh sửa mã, chạy API và PostgreSQL nhanh, xem log và debug tại máy cá nhân.
- **Kiểm thử tích hợp:** CI khởi tạo một stack độc lập, chạy bộ test với database sạch, trả mã thoát cho pipeline rồi dọn tài nguyên.
- **Triển khai trên một máy chủ:** một VPS hoặc máy nội bộ chạy API và PostgreSQL lâu dài, lưu dữ liệu qua các lần cập nhật, có giám sát, sao lưu và phương án khôi phục.

Compose có thể mô tả và vận hành cả ba trường hợp; điều cần thay đổi là **chính sách về mã nguồn/image, cổng truy cập, dữ liệu, bí mật, vòng đời và mức độ sẵn sàng**.

## 2. Docker Compose quản lý được gì, và đâu là ranh giới?

Với lệnh `docker compose`, người vận hành có thể:

1. Khai báo `services`: image hoặc cách build, command, environment, ports, healthcheck, restart.
2. Khai báo `networks`: các service gọi nhau bằng **tên service** trong cùng network, ví dụ `db:5432`, thay vì dựa vào IP container thay đổi sau khi tạo lại.
3. Khai báo `volumes`: tách dữ liệu cần giữ khỏi vòng đời container, đặc biệt quan trọng với database.
4. Khởi tạo, theo dõi, cập nhật và gỡ một **project Compose** với `up`, `ps`, `logs`, `exec`, `pull`, `down`.
5. Phối hợp việc khởi động bằng `depends_on` và `healthcheck`; hỗ trợ đưa môi trường trở về trạng thái có thể tái tạo.

Compose thường làm việc với **một Docker Engine/context tại một thời điểm**. Nó không tự biến một máy chủ thành cụm chịu lỗi: nếu máy vật lý hoặc VPS hỏng, mọi container trên máy đó có thể cùng ngừng chạy. `restart: unless-stopped` chỉ giúp khởi động lại container khi Docker Engine còn hoạt động và restart policy áp dụng; nó không cung cấp máy dự phòng, tự chuyển tải sang host khác hay bảo đảm không mất dữ liệu.

> **Nguyên tắc lựa chọn:** Compose rất phù hợp khi cần quản lý nhiều container thành một ứng dụng với chi phí vận hành đơn giản, đặc biệt ở máy phát triển, môi trường test tạm thời và một host triển khai quy mô phù hợp. Yêu cầu chịu lỗi nhiều host, tự phân phối workload và failover tự động nằm ngoài phạm vi tự thân của Compose.

## 3. Bảng so sánh phạm vi sử dụng

| Tiêu chí | Phát triển (development) | Kiểm thử tích hợp (integration test/CI) | Triển khai một máy chủ (single-host deployment) |
| --- | --- | --- | --- |
| Mục tiêu | Phản hồi nhanh khi sửa mã, dễ quan sát và debug | Kết quả lặp lại được, cô lập và tự động hóa | Dịch vụ chạy ổn định, cập nhật và khôi phục được |
| Nguồn chạy ứng dụng | Thường `build` tại chỗ, bind mount mã nguồn, hot reload | Build từ commit hoặc dùng image được CI tạo ra | Ưu tiên image đã build, kiểm thử và gắn tag/digest rõ ràng |
| Vòng đời | Bật/tắt theo phiên làm việc | Tạo → chờ sẵn sàng → test → dọn sạch | Chạy dài hạn, có lịch bảo trì và kế hoạch rollback |
| Dữ liệu | Dữ liệu mẫu; có thể giữ hoặc reset theo nhu cầu | Dữ liệu riêng mỗi lần chạy; thường xóa sau test | Volume/dữ liệu bền vững; có backup và thử restore |
| Ports | Có thể mở cổng debug trên `127.0.0.1` | Tránh publish nếu test gọi bằng tên service | Chỉ publish cổng cần thiết; cân nhắc reverse proxy và TLS |
| Bí mật | Giá trị phát triển riêng, không commit | Credentials tạm thời do CI cấp | Quản trị secrets và quyền truy cập chặt chẽ |
| Tín hiệu thành công | API chạy, thao tác phát triển thuận tiện | Exit code của test và báo cáo kiểm thử | Health, log, metric, độ ổn định và khôi phục |
| Mất host | Không phải rủi ro hệ thống sản xuất | Có thể chạy lại job | Là điểm lỗi đơn; cần chấp nhận rủi ro hoặc đổi kiến trúc |

Một file Compose có thể chia sẻ phần mô tả cốt lõi, nhưng việc giữ **cấu hình riêng theo mục tiêu** giúp tránh các lỗi như vô tình mount thư mục mã nguồn lên máy sản xuất hoặc xóa volume database thật khi dọn môi trường test.

## 4. Mô hình chung và cách phân tách cấu hình

Sử dụng một cấu hình nền `compose.yaml`, sau đó bổ sung `compose.dev.yaml`, `compose.test.yaml` hoặc `compose.prod.yaml` tùy bối cảnh. Các tên file này chỉ là quy ước minh họa; khi dùng nhiều file cần truyền thứ tự qua `-f`. Các phần ghi sau có thể bổ sung hoặc ghi đè giá trị phần trước theo quy tắc merge của Compose.

```mermaid
flowchart TB
    Base["compose.yaml<br/>app, db, network, volume, healthcheck"]
    Base --> Dev["compose.dev.yaml<br/>build, mount mã nguồn, debug"]
    Base --> Test["compose.test.yaml<br/>test runner, data tạm"]
    Base --> Prod["compose.prod.yaml<br/>image cố định, restart, cổng hạn chế"]
```

### 4.1. Tệp nền minh họa

```yaml
# compose.yaml
services:
  app:
    image: ${APP_IMAGE:-demo-api:dev}
    environment:
      DB_HOST: db
      DB_PORT: "5432"
      DB_NAME: demo
      DB_USER: demo
      DB_PASSWORD: ${DB_PASSWORD:?Phai_dat_DB_PASSWORD}
    depends_on:
      db:
        condition: service_healthy
    networks:
      - backend
    healthcheck:
      test: ["CMD", "/app/healthcheck"]
      interval: 10s
      timeout: 3s
      retries: 5
      start_period: 20s

  db:
    image: postgres:16
    environment:
      POSTGRES_USER: demo
      POSTGRES_DB: demo
      POSTGRES_PASSWORD: ${DB_PASSWORD:?Phai_dat_DB_PASSWORD}
    volumes:
      - db_data:/var/lib/postgresql/data
    networks:
      - backend
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U demo -d demo"]
      interval: 5s
      timeout: 3s
      retries: 10

networks:
  backend:

volumes:
  db_data:
```

Đây là **mẫu kiến trúc để điều chỉnh cho dự án thực tế**, không phải ứng dụng hoàn chỉnh có thể chạy ngay. Image `demo-api:dev` phải được build ở môi trường dev/test hoặc thay bằng image đã phát hành; image ứng dụng phải thật sự có chương trình `/app/healthcheck` kiểm tra trạng thái API (hoặc sửa lệnh healthcheck cho phù hợp). PostgreSQL dùng healthcheck `pg_isready` để báo database đã chấp nhận kết nối.

Các điểm quan trọng:

- `app` kết nối `db` tại tên DNS **`db`**, cổng nội bộ `5432`; không cần publish cổng database ra host.
- `depends_on` với `service_healthy` chờ healthcheck của `db` thành công trước khi tạo/chạy `app` theo điều kiện này. Nó **không** thay thế migration, kiểm tra schema, dữ liệu seed hay cơ chế retry khi kết nối mất về sau.
- `db_data` là named volume giữ dữ liệu khi container được tạo lại. Nếu xóa volume, dữ liệu nằm trong volume đó cũng mất; volume **không phải bản sao lưu**.
- `${DB_PASSWORD:?...}` yêu cầu người vận hành cung cấp biến khi Compose nội suy cấu hình; đây là ví dụ đơn giản cho dev/test. Đưa password vào environment vẫn có thể khiến nó xuất hiện trong cấu hình đã nội suy hoặc metadata container, nên cần cách quản trị secret thích hợp ở production.
- `backend` là network riêng của project; service trong cùng network truy cập nhau qua tên service. Chỉ service nào thật sự cần kết nối mới nên tham gia network tương ứng.

Trước khi chạy, kiểm tra cấu hình đã ghép:

```bash
docker compose --env-file .env.dev \
  -f compose.yaml -f compose.dev.yaml config
```

Lệnh `config` giúp phát hiện YAML lỗi, biến môi trường bị thiếu và kết quả merge. Kết quả có thể hiển thị giá trị nhạy cảm đã nội suy, vì vậy **không đăng log đầu ra chứa secret lên nơi công khai**.

## 5. Phát triển: tối ưu vòng lặp sửa mã → chạy → debug

Trong môi trường dev, tốc độ thay đổi quan trọng hơn tính bất biến của image. Một nhóm dùng API Node.js có thể khai báo phần riêng:

```yaml
# compose.dev.yaml
services:
  app:
    build: .
    image: demo-api:dev
    command: ["npm", "run", "dev"]
    volumes:
      - ./:/app
      - /app/node_modules
    ports:
      - "127.0.0.1:3000:3000"
```

Ở đây:

- `build: .` sử dụng Dockerfile của dự án; command và thư mục `/app` giả định ứng dụng Node được thiết kế tương ứng.
- Bind mount `./:/app` đưa thay đổi mã nguồn trên máy vào container, giúp công cụ dev hỗ trợ hot reload. Mount `/app/node_modules` riêng tránh thư mục dependency của máy host che khuất dependency Linux bên trong container (cách này cần được điều chỉnh tùy dự án).
- `127.0.0.1:3000:3000` chỉ xuất bản API trên loopback của host, tránh mở nhầm cổng phát triển cho cả mạng.
- Database có thể lưu qua `db_data` để tái sử dụng dữ liệu giữa các phiên; nếu cần chạy test với dữ liệu sạch thì chủ động reset ở **project thử nghiệm**, không xóa volume dùng chung.

Ví dụ file `.env.dev` cục bộ (không commit giá trị thật):

```dotenv
DB_PASSWORD=dev_only_password
```

Lệnh thường dùng:

```bash
# Tạo/build và chạy stack phát triển
docker compose --env-file .env.dev \
  -f compose.yaml -f compose.dev.yaml up --build -d

# Kiểm tra trạng thái; theo dõi log API
docker compose --env-file .env.dev \
  -f compose.yaml -f compose.dev.yaml ps
docker compose --env-file .env.dev \
  -f compose.yaml -f compose.dev.yaml logs -f app

# Tắt stack; mặc định vẫn giữ named volume
docker compose --env-file .env.dev \
  -f compose.yaml -f compose.dev.yaml down
```

**Ranh giới nhận diện:** nếu ưu tiên là xem log ngay, reload khi sửa file, mở công cụ debug, dùng dữ liệu mẫu và có thể tắt tùy lúc, đó là **phát triển**. Không nên coi bind mount mã nguồn hay mật khẩu demo là cấu hình vận hành production.

## 6. Kiểm thử tích hợp: cô lập, lặp lại được và tự dọn tài nguyên

Kiểm thử tích hợp cần xác minh nhiều thành phần làm việc cùng nhau: API thực sự kết nối database, migration hoạt động, request tạo bản ghi rồi đọc lại cho kết quả đúng. Compose hữu ích vì runner CI có thể dựng chính các service phụ thuộc của ứng dụng cho một job.

### 6.1. Khai báo test runner

Giả sử dự án Node có script `npm run test:integration`, API phục vụ HTTP ở cổng nội bộ `3000` và `/app/healthcheck` đã được định nghĩa trong image.

```yaml
# compose.test.yaml
services:
  app:
    build: .
    image: demo-api:test

  test:
    build: .
    image: demo-api:test
    profiles: ["test"]
    command: ["npm", "run", "test:integration"]
    environment:
      API_BASE_URL: http://app:3000
    depends_on:
      app:
        condition: service_healthy
    networks:
      - backend
```

`test` gọi API qua `http://app:3000` trên network nội bộ nên không cần ánh xạ cổng API ra host. `profiles: ["test"]` giữ service chạy test khỏi vòng `up` thông thường, và bật nó chỉ khi yêu cầu.

### 6.2. Một lượt test trong CI

Giả sử `BUILD_ID` là mã job chỉ chứa ký tự hợp lệ cho project name, và `.env.test` chứa password **riêng cho test**:

```dotenv
DB_PASSWORD=test_only_password
```

```bash
# Mỗi job có tên project riêng để cô lập container/network/volume
docker compose -p ci-1234 --env-file .env.test \
  -f compose.yaml -f compose.test.yaml --profile test \
  up --build --abort-on-container-exit --exit-code-from test

# Chỉ dọn project test tạm thời sau khi đã lưu kết quả test
docker compose -p ci-1234 --env-file .env.test \
  -f compose.yaml -f compose.test.yaml --profile test \
  down --volumes --remove-orphans
```

Trong pipeline thực tế, dùng cùng một project name duy nhất cho cả hai lệnh, bảo đảm bước `down` chạy ngay cả khi test thất bại (ví dụ qua bước cleanup/finally của CI), và **giữ exit code của lệnh test** làm kết quả job. Tùy CI và yêu cầu thu thập log, có thể lưu `docker compose logs` trước khi dọn.

Lệnh `--exit-code-from test` dùng mã thoát của service `test` làm kết quả lệnh `up`; `--abort-on-container-exit` kết thúc lượt chạy khi một container dừng. Nếu cần nhiều bộ test hoặc thu thập artifact, thiết kế bước điều phối tương ứng thay vì giả định một service test đáp ứng mọi nhu cầu.

### 6.3. Điều kiện để test đáng tin cậy

1. **Cô lập:** dùng project name khác nhau, không trùng host ports, không trỏ tới database development/production. Compose thường đặt tên container, network và named volume kèm project; tránh đặt `container_name` cố định hoặc dùng volume external trỏ vào tài nguyên chung khi cần cô lập.
2. **Trạng thái ban đầu rõ ràng:** dùng database mới, chạy migration và seed fixture có kiểm soát. Healthcheck database chỉ cho biết tiến trình sẵn sàng nhận kết nối, không chứng minh schema đã chuẩn bị xong.
3. **Tái tạo được:** khóa phiên bản dependency, image và đầu vào test; không dùng image `latest` tùy ý nếu kết quả cần lặp lại.
4. **Trả kết quả cho CI:** kết thúc test bằng mã 0 khi thành công, khác 0 khi thất bại; giữ báo cáo/log nếu cần rồi dọn riêng project test.

**Ranh giới nhận diện:** nếu stack có tuổi thọ bằng một lượt kiểm thử, chấp nhận xóa dữ liệu sau job và phải trả kết quả máy đọc được cho pipeline, đó là **kiểm thử tích hợp**. Tùy mục tiêu, kiểm thử có thể chạy trên máy cá nhân, runner CI hoặc máy build riêng; gọi là test vì **mục đích và vòng đời**, không vì nó chạy ở vị trí nào.

## 7. Triển khai trên một máy chủ: ổn định và có kế hoạch khôi phục

Một ứng dụng nội bộ, demo cho khách hàng hoặc sản phẩm nhỏ có thể phù hợp với một máy chủ Docker chạy Compose nếu tổ chức **chấp nhận giới hạn về tính sẵn sàng**. Thêm cấu hình vận hành:

```yaml
# compose.prod.yaml
services:
  app:
    image: ${APP_IMAGE:?Phai_dat_APP_IMAGE}
    restart: unless-stopped
    ports:
      - "127.0.0.1:3000:3000"

  db:
    restart: unless-stopped
```

Biến `APP_IMAGE` phải trỏ tới image đã phát hành, ví dụ `registry.example.org/team/demo-api:1.8.3` (địa chỉ **minh họa**); có thể cố định bằng digest để xác định nội dung image chính xác. Mẫu này giả định reverse proxy/TLS chạy trên **chính host** và chuyển request tới `127.0.0.1:3000`. Nếu reverse proxy cũng ở trong Compose, thường đặt nó và `app` trên network phù hợp và chỉ publish cổng 80/443 của proxy. Đừng vô tình public cổng database.

### 7.1. Vận hành một bản phát hành

```bash
# Kiểm tra file đã ghép trước khi áp dụng
docker compose --env-file .env.prod \
  -f compose.yaml -f compose.prod.yaml config --quiet

# Lấy image và áp dụng cấu hình tại host đích
docker compose --env-file .env.prod \
  -f compose.yaml -f compose.prod.yaml pull
docker compose --env-file .env.prod \
  -f compose.yaml -f compose.prod.yaml up -d --wait

# Quan sát trạng thái, lỗi và xác minh API
docker compose --env-file .env.prod \
  -f compose.yaml -f compose.prod.yaml ps
docker compose --env-file .env.prod \
  -f compose.yaml -f compose.prod.yaml logs --tail=100 app
```

`up -d --wait` chờ các service đạt trạng thái chạy/healthy theo điều kiện được Compose hỗ trợ; vẫn cần **smoke test từ bên ngoài** để xác nhận đường đi thực tế qua proxy, TLS, xác thực và các chức năng chính. Đảm bảo healthcheck trong image thật sự hoạt động: một healthcheck sai khiến service báo unhealthy dù ứng dụng vẫn phục vụ, còn một healthcheck quá nông có thể bỏ sót lỗi chức năng.

### 7.2. Trước khi gọi là triển khai production

| Câu hỏi kiểm tra | Điều cần chuẩn bị |
| --- | --- |
| Máy chủ mất điện hoặc reboot thì sao? | Docker khởi động cùng host; restart policy phù hợp; quy trình kiểm tra lại sau sự cố |
| Database hoặc ổ đĩa hỏng thì sao? | Lịch backup ngoài volume/ngoài host và **thử khôi phục định kỳ**; theo dõi dung lượng |
| Cập nhật phiên bản lỗi thì sao? | Lưu image/tag trước đó và quy trình rollback; đánh giá migration database có tương thích rollback hay không |
| Có ai truy cập được cổng dịch vụ? | Firewall, TLS/reverse proxy, chỉ mở cổng cần thiết, không publish Postgres trực tiếp |
| Mật khẩu/token được cung cấp thế nào? | Dùng cơ chế quản lý secret phù hợp, giới hạn quyền đọc file/CI; không commit `.env.prod` |
| Tài nguyên host có đủ không? | Dự trù CPU, RAM, disk, I/O, log rotation, giám sát và cảnh báo |
| Ứng dụng sẵn sàng hay chỉ `running`? | Healthcheck đúng mục tiêu, metric/log, smoke test và cảnh báo khi service lỗi |
| Có xử lý được schema change không? | Migration là một bước triển khai có kiểm soát, có backup và phương án quay lại |

Compose hỗ trợ khai báo `secrets` từ file hoặc nguồn phù hợp để mount vào `/run/secrets/...` **nếu ứng dụng/image hỗ trợ đọc secret qua file**; ví dụ PostgreSQL hỗ trợ biến `POSTGRES_PASSWORD_FILE`. Tuy nhiên, khi nguồn secret là file plaintext trên host, Compose **không tự mã hóa hoặc xoay vòng bí mật**. Quyền file, phương thức cung cấp và sao lưu secret vẫn là trách nhiệm vận hành. Không lấy ví dụ `DB_PASSWORD` trong environment ở trên làm chuẩn bảo mật bắt buộc cho production.

### 7.3. Rollback và giới hạn chịu lỗi

Nếu phiên bản mới gây lỗi, có thể đặt lại `APP_IMAGE` về bản image trước và áp dụng lại `docker compose up -d`, **sau khi** đánh giá tính tương thích dữ liệu. Khi migration đã thay đổi schema không thể đảo ngược, chỉ đổi image cũ có thể không đủ; cần kế hoạch phục hồi database đã thử nghiệm.

Không dùng `docker compose down --volumes` cho project production để `khởi động lại từ đầu`: tùy cấu hình, lệnh này **xóa named volumes khai báo trong project**, có thể làm mất dữ liệu. `down` thông thường cũng làm gián đoạn dịch vụ vì gỡ container/network; khi chỉ cần áp dụng phiên bản mới, `up -d` là thao tác thường gặp hơn.

Một máy chủ duy nhất còn là điểm lỗi chung cho ứng dụng, database và các service phụ. Nếu yêu cầu không gián đoạn khi host chết, phân phối replica qua nhiều node hoặc tự động chuyển dịch vụ sang máy khác, cần thiết kế kiến trúc và nền tảng điều phối thích hợp; bản thân Compose không bảo đảm các khả năng đó.

## 8. Những đặc điểm dùng chung nhưng mang ý nghĩa khác nhau

### 8.1. `depends_on` và healthcheck

Với `depends_on: condition: service_healthy`, Compose kiểm tra trạng thái health trước khi khởi chạy service phụ thuộc theo lần dựng stack. Nhưng:

- Database `healthy` chưa có nghĩa migration xong; test runner phải đợi đủ điều kiện nghiệp vụ.
- Healthcheck chỉ tốt khi lệnh kiểm tra phản ánh đúng mức sẵn sàng. Nếu image không có `curl`, `wget` hoặc script được khai báo, healthcheck sẽ lỗi.
- Kết nối có thể mất **sau khi** ứng dụng đã chạy. Ứng dụng cần timeout, retry có giới hạn và xử lý lỗi; Compose không thay thế cơ chế phục hồi kết nối trong code.

### 8.2. Network và ports

- `ports` nối cổng host với cổng container, ví dụ `127.0.0.1:3000:3000`. Nó phục vụ truy cập từ bên ngoài network Compose; container cùng network thường dùng trực tiếp `app:3000`.
- `expose` có thể ghi chú cổng nội bộ nhưng không bắt buộc để hai container cùng network truy cập nhau; không nên nhầm nó với publish ra host.
- Publish `5432:5432` cho Postgres chỉ khi có nhu cầu cụ thể và đã giới hạn truy cập. Thông thường app và test runner giao tiếp với `db:5432` qua network nội bộ là đủ.
- Nhiều project Compose trên một host có thể dùng cùng cổng container nhưng **không thể cùng bind một host IP:port** tại cùng thời điểm. Đây là nguyên nhân phổ biến khiến hai job CI chạy song song xung đột.

### 8.3. Volume và vòng đời dữ liệu

| Thao tác | Kết quả thường gặp |
| --- | --- |
| `docker compose stop` | Dừng container, không chủ động gỡ named volume |
| `docker compose down` | Gỡ container và network của project; giữ named volume theo mặc định |
| `docker compose down --volumes` | Gỡ cả named volume khai báo trong project và anonymous volume gắn với container; nguy hiểm khi chứa dữ liệu cần giữ |
| `docker compose up -d` sau sửa image/config | Tạo hoặc tạo lại container cần thiết; named volume được gắn lại nếu không bị xóa |

Vì vậy, test cần cleanup mạnh để bảo đảm dữ liệu sạch; production cần kỷ luật backup và tránh lệnh phá hủy volume. Hai môi trường có thể dùng **cùng cú pháp**, nhưng chính sách dữ liệu khác nhau hoàn toàn.

### 8.4. Biến môi trường và secrets

Phân biệt ba khái niệm:

1. File `.env` hoặc tùy chọn `--env-file` chủ yếu cung cấp giá trị **để Compose nội suy** ký hiệu `${VARIABLE}` và một số thiết lập Compose; chúng không tự động bảo đảm mọi biến đều có trong container.
2. `environment` hoặc `env_file` của **service** mới quy định biến nào được đưa vào môi trường tiến trình container.
3. `secrets` thường đưa giá trị vào file bên trong container thay vì biến environment, nhưng an toàn cuối cùng phụ thuộc nguồn secret, quyền file và cách ứng dụng sử dụng.

Môi trường dev có thể dùng mật khẩu giả, CI nên cấp giá trị tạm thời và không tái sử dụng production credentials; production cần nguồn secret đáng tin cậy, tránh lộ qua Git, log và bản cấu hình xuất ra.

## 9. Quy trình chọn phạm vi trong thực tế

Khi nhận yêu cầu `hãy dockerize hệ thống bằng Compose`, hãy hỏi lần lượt:

1. **Ai sử dụng stack và trong bao lâu?** Lập trình viên chạy theo buổi → dev; CI chạy theo job → test; người dùng cuối phụ thuộc dịch vụ liên tục → deployment.
2. **Dữ liệu có thể xóa không?** Nếu có và phải cô lập mỗi lần chạy → test. Nếu cần giữ để phát triển → volume dev. Nếu là dữ liệu thật → backup/restore, bảo vệ volume và kế hoạch migration.
3. **Mã nguồn thay đổi theo cách nào?** Dev thường bind mount/hot reload; test chạy commit xác định; triển khai dùng image đã xác minh với phiên bản rõ ràng.
4. **Đường truy cập và yêu cầu bảo mật là gì?** Debug port thường chỉ loopback; test giao tiếp trong network; triển khai thực tế cần TLS, firewall và kiểm soát quyền.
5. **Nếu host hỏng, mức gián đoạn có được chấp nhận không?** Nếu **không**, một stack Compose trên một host chưa đáp ứng yêu cầu; đánh giá mô hình nhiều host, lưu trữ và cơ chế khôi phục phù hợp.

### Tình huống A: Nhóm ba người làm API trên laptop

Chọn Compose cho **phát triển**: `app + db`, bind mount mã, cổng API loopback, log trực tiếp, password phát triển riêng. Dữ liệu có thể lưu ở volume để tiện kiểm tra thủ công. Không cần tự động failover giữa laptop.

### Tình huống B: Mỗi pull request phải chạy test API–PostgreSQL

Chọn Compose cho **kiểm thử tích hợp**: mỗi job một project name, build từ commit, test chạy qua network nội bộ, database có migration/fixture riêng, lấy exit code của test và dọn `down --volumes` trên project test. Không dùng dữ liệu dev hoặc production.

### Tình huống C: Ứng dụng nội bộ nhỏ chạy trên một VPS

Có thể chọn Compose cho **triển khai một máy chủ** nếu chấp nhận rủi ro mất host: image được pin, restart policy, reverse proxy/TLS, secrets, backup/restore, healthcheck, theo dõi log/disk và kế hoạch cập nhật. Compose giúp đơn giản hóa vận hành nhưng **không làm VPS thành cụm high availability**.

### Tình huống D: Dịch vụ thanh toán bắt buộc tiếp tục chạy nếu một host bị hỏng

Không xem cấu hình Compose trên một máy là đủ. Cần thiết kế khả năng chịu lỗi liên host, database/volume phù hợp, cân bằng tải và nền tảng điều phối hoặc giải pháp hạ tầng đáp ứng SLA. Compose vẫn có thể hữu ích để phát triển hoặc test các thành phần của hệ thống này.

## 10. Lỗi thường gặp và cách xử lý

| Hiện tượng | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| API báo `connection refused` lúc khởi động | Database chưa sẵn sàng hoặc app dùng `localhost` thay vì `db` | Dùng DNS service, healthcheck phù hợp, retry trong app; kiểm tra migration |
| CI job thứ hai lỗi `port is already allocated` | Hai project cùng publish một host port | Hạn chế publish trong test; dùng tên project riêng và network nội bộ |
| Sửa mã mà container không phản ánh thay đổi | Không bind mount hoặc dev process không hot reload | Kiểm tra cấu hình override, mount path và lệnh dev |
| Database `mất dữ liệu` sau cleanup | Đã dùng `down --volumes` với project chứa dữ liệu cần giữ | Kiểm tra project/file trước khi dọn; quản lý backup/restore; không dùng lệnh này cho production |
| App chạy `Up` nhưng client không gọi được | Healthcheck quá nông, bind cổng sai, firewall/proxy/TLS lỗi | Kiểm tra `ps`, `logs`, `ports`, proxy, rồi thử request từ ngoài host |
| Hai môi trường dùng nhầm database | Credential, volume external hoặc endpoint chia sẻ | Tách project, networks, dữ liệu, secrets và quy trình phát hành |
| Deploy đã `restart` nhưng host mất thì tất cả vẫn ngừng | Restart policy chỉ tác động ở mức container/Engine | Đánh giá yêu cầu failover nhiều host và kiến trúc phù hợp |

Để phân tích sự cố, bắt đầu bằng `docker compose ... ps`, `logs --tail=100 <service>`, `config`, và nếu cần `exec` vào service để kiểm tra DNS/port nội bộ. Luôn truyền **cùng project name, env file và bộ `-f`** với lần `up` để tránh nhìn nhầm stack.

## 11. Bài luyện tập nhận diện phạm vi

**Bài 1.** Pipeline chạy 20 nhánh cùng lúc. Mỗi nhánh cần PostgreSQL độc lập, test tự quyết định pass/fail; lỗi bind cổng `5432` xảy ra liên tục. Hãy chọn phạm vi, đề xuất cách gọi service và cách cleanup.

**Gợi ý đáp án:** Đây là kiểm thử tích hợp. Dùng `-p` riêng cho mỗi job, gọi database qua `db:5432` trong project network, không publish `5432` lên host nếu không cần. Lưu kết quả test rồi `down --volumes` **đúng project test**.

**Bài 2.** API trên VPS cần duy trì dữ liệu bán hàng. Một người đề xuất `docker compose down -v && docker compose up -d` mỗi khi phát hành. Hãy chỉ ra rủi ro và quy trình tốt hơn.

**Gợi ý đáp án:** `down -v` có thể xóa volume database. Cần backup đã kiểm chứng, image có phiên bản rõ ràng, migration có kiểm soát, `pull` và `up -d` theo kế hoạch, kiểm tra health/smoke test và khả năng rollback.

**Bài 3.** Khách hàng yêu cầu ứng dụng luôn phục vụ dù máy chủ chính chết. Hãy giải thích vì sao thêm `restart: always` vào Compose chưa đáp ứng điều kiện.

**Gợi ý đáp án:** Restart policy chỉ khởi động lại container trên Engine còn hoạt động theo chính sách tương ứng; không tạo máy dự phòng, sao chép dữ liệu, chuyển mạng hoặc điều phối failover sang host khác. Cần thiết kế high availability nhiều host.

## 12. Checklist trước khi áp dụng Compose

- [ ] Xác định rõ đây là dev, test hay triển khai trên một host và người chịu trách nhiệm vận hành.
- [ ] Dịch vụ, network, volume, cổng và healthcheck phản ánh đúng nhu cầu môi trường.
- [ ] Mọi service phụ thuộc có cách xử lý readiness và lỗi kết nối về sau.
- [ ] Project name và tài nguyên test được cô lập; không dùng chung dữ liệu sản xuất.
- [ ] Có quy tắc rõ ràng cho volume: giữ dữ liệu gì, xóa khi nào, backup/restore ra sao.
- [ ] Image, biến môi trường và secret có nguồn tin cậy, không hardcode credential thật vào Git.
- [ ] Có bước `config`, `ps`, `logs` và kiểm tra chức năng sau `up`.
- [ ] Nếu là production, đã xác định khả năng downtime khi host hỏng và điều kiện cần chuyển sang kiến trúc chịu lỗi.

**Ghi nhớ:** Docker Compose là công cụ khai báo và vận hành stack nhiều container hiệu quả trong cả ba bối cảnh. Việc chọn đúng phạm vi nằm ở **mục tiêu và yêu cầu vận hành**: dev ưu tiên vòng lặp sửa mã, test ưu tiên cô lập/tái lập, triển khai một host ưu tiên vận hành bền vững và khôi phục; yêu cầu high availability nhiều máy chủ cần được giải quyết ở cấp kiến trúc rộng hơn.
