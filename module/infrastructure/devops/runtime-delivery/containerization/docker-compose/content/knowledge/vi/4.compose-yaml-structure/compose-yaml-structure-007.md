# Sử dụng YAML anchor, alias và extension field `x-*` để giảm lặp

## Mục tiêu và tình huống sử dụng

Trong chương **Cấu trúc Compose YAML** của module **DEVOPS_DOCKER_COMPOSE**, ta khai báo các `services`, `networks`, `volumes`, biến môi trường, healthcheck và phụ thuộc giữa nhiều container. Khi stack có nhiều service cùng dùng image, chính sách restart, biến môi trường hoặc logging, sao chép các đoạn YAML giống nhau dễ tạo ra lỗi: sửa một service nhưng quên các service còn lại.

Compose hỗ trợ các tính năng tái sử dụng của YAML và **extension field** để giảm lặp trong **cùng một tệp Compose**. Bài này tập trung vào bốn ký hiệu:

- `&ten`: khai báo **anchor** (đặt tên cho một giá trị hoặc khối YAML).
- `*ten`: dùng **alias** để tham chiếu giá trị đã đặt anchor.
- `<<: *ten`: **merge mapping**, chèn các cặp khóa–giá trị của mapping chung vào mapping hiện tại.
- `x-...`: **extension field**, nơi lưu cấu hình phụ trợ được Compose chấp nhận nhưng không trực tiếp dùng làm cấu hình dịch vụ.

Sau bài học, bạn sẽ biết cách viết cấu hình lặp một lần, cho từng service bổ sung hoặc ghi đè đúng phần cần thiết, kiểm tra YAML sau khi Compose xử lý và nhận diện các trường hợp cách dùng anchor gây hiểu nhầm.

## 1. Phân biệt anchor, alias, merge và extension

| Thành phần | Cú pháp | Công dụng | Do ai xử lý? |
| --- | --- | --- | --- |
| Anchor | `&common` | Đặt tên cho một node YAML | YAML parser |
| Alias | `*common` | Tái sử dụng node đã đặt tên | YAML parser |
| Merge key | `<<: *common` | Nhập các khóa từ một **mapping** vào mapping khác | YAML parser với hỗ trợ merge |
| Extension field | `x-common:` | Để cấu hình dùng chung ở vị trí hợp lệ, không tạo tài nguyên | Compose |
| Service | `services.web:` | Định nghĩa container/service cần chạy | Compose |

Ví dụ ngắn nhất:

~~~yaml
x-common-env: &common-env
  APP_ENV: development
  LOG_LEVEL: info

services:
  web:
    image: alpine:3.21
    command: ["sleep", "3600"]
    environment:
      <<: *common-env
      APP_ROLE: web

  worker:
    image: alpine:3.21
    command: ["sleep", "3600"]
    environment:
      <<: *common-env
      APP_ROLE: worker
~~~

Ở đây, `x-common-env` chứa mapping môi trường dùng chung. `&common-env` đặt tên cho mapping đó. Mỗi service sử dụng `<<: *common-env` để nhận `APP_ENV`, `LOG_LEVEL`, rồi thêm `APP_ROLE` riêng. Sau khi xử lý merge, kết quả có ý nghĩa tương đương:

~~~yaml
services:
  web:
    image: alpine:3.21
    command: ["sleep", "3600"]
    environment:
      APP_ENV: development
      LOG_LEVEL: info
      APP_ROLE: web

  worker:
    image: alpine:3.21
    command: ["sleep", "3600"]
    environment:
      APP_ENV: development
      LOG_LEVEL: info
      APP_ROLE: worker
~~~

Ví dụ đầu gọn hơn khi có nhiều service hoặc nhiều trường chung. `x-common-env` **không phải một service**, không tạo container và không tự đưa biến vào container nào; chỉ những service thực sự tham chiếu `*common-env` mới nhận các giá trị này.

## 2. Anchor `&` và alias `*`: dùng lại nguyên giá trị

Anchor được gắn vào **giá trị ở phía sau** ký hiệu `&`; alias `*ten` tham chiếu lại giá trị đó.

~~~yaml
x-app-image: &app-image "python:3.12-alpine"

services:
  web:
    image: *app-image
    command: ["python", "-m", "http.server", "8080"]

  worker:
    image: *app-image
    command: ["python", "-c", "print('worker started')"]
~~~

Cả hai service lấy cùng một chuỗi image, nên khi cần nâng phiên bản image bạn sửa một chỗ. Tương tự, alias có thể tái sử dụng cả mapping hoặc sequence:

~~~yaml
x-common-dns: &common-dns
  - 1.1.1.1
  - 8.8.8.8

services:
  diagnostic:
    image: alpine:3.21
    command: ["sleep", "3600"]
    dns: *common-dns
~~~

Trong ví dụ DNS, `*common-dns` thay thế **toàn bộ** danh sách ở trường `dns`; đây là **tham chiếu nguyên sequence**, chưa phải thao tác ghép thêm phần tử.

Các quy tắc quan trọng:

1. Tên anchor viết liền sau ký hiệu `&` và tên alias viết liền sau `*`: `&env`, `*env`.
2. Anchor phải được **định nghĩa trước khi alias sử dụng** trong cùng tài liệu YAML.
3. Anchor và alias là tính năng YAML, không phải một kiểu biến có thể truy cập từ tiến trình trong container.
4. Tên anchor chỉ có hiệu lực trong tài liệu YAML đang được phân tích; không thể tham chiếu trực tiếp một anchor từ tệp Compose khác.
5. Compose giải quyết anchor/alias **trước nội suy biến môi trường**. Không dùng `${TEN_BIEN}` để động hóa **tên** anchor hoặc alias; biến môi trường vẫn có thể xuất hiện trong các giá trị YAML thông thường.

## 3. Merge `<<`: nhận mặc định và ghi đè theo service

Khi cần kế thừa một số thuộc tính nhưng đặt thêm thuộc tính riêng, dùng merge key `<<`.

~~~yaml
x-common-service: &common-service
  image: python:3.12-alpine
  restart: unless-stopped
  init: true

services:
  web:
    <<: *common-service
    command: ["python", "-m", "http.server", "8080"]
    ports:
      - "8080:8080"

  worker:
    <<: *common-service
    command: ["python", "-u", "-c", "import time; time.sleep(3600)"]
    restart: "no"
~~~

Sau merge:

- `web` nhận `image`, `restart: unless-stopped`, `init: true`, rồi thêm `command` và `ports`.
- `worker` cũng nhận `image` và `init`, nhưng **ghi đè** `restart` thành `"no"`.
- `<<` hoạt động trên **các khóa cùng cấp** của mapping. Khóa được khai báo trực tiếp tại service có ưu tiên hơn khóa có cùng tên đến từ anchor.

### Không có deep merge tự động cho mapping lồng nhau

Đây là lỗi dễ gặp khi đưa `environment`, `healthcheck`, `labels` hoặc `depends_on` vào khối dùng chung.

~~~yaml
x-defaults: &defaults
  image: alpine:3.21
  environment:
    APP_ENV: development
    LOG_LEVEL: info

services:
  worker:
    <<: *defaults
    command: ["sleep", "3600"]
    environment:
      APP_ROLE: worker
~~~

**Kết quả:** `worker.environment` chỉ có `APP_ROLE: worker`; `APP_ENV` và `LOG_LEVEL` **không tự giữ lại**. Bởi vì merge ở cấp service nhìn thấy khóa `environment` do service tự khai báo và thay **toàn bộ giá trị mapping** được đưa vào từ `x-defaults`.

Cách đúng khi muốn **thêm một biến mà vẫn giữ các biến chung** là đặt anchor riêng ở cấp mapping `environment` và merge ngay tại cấp đó:

~~~yaml
x-env: &env
  APP_ENV: development
  LOG_LEVEL: info

x-defaults: &defaults
  image: alpine:3.21
  restart: unless-stopped

services:
  worker:
    <<: *defaults
    command: ["sleep", "3600"]
    environment:
      <<: *env
      APP_ROLE: worker
~~~

Kết quả môi trường cuối cùng gồm `APP_ENV`, `LOG_LEVEL`, `APP_ROLE`. Đây là **merge tường minh ở từng cấp**, không phải deep merge tự động.

### Ghi đè một khóa trong mapping đã merge

~~~yaml
x-env: &env
  LOG_LEVEL: info
  APP_ENV: development

services:
  web:
    image: alpine:3.21
    command: ["sleep", "3600"]
    environment:
      <<: *env
      LOG_LEVEL: debug
~~~

`web` nhận `APP_ENV: development` và `LOG_LEVEL: debug`. Việc ghi đè khóa hiện ngay dưới `environment` giúp người đọc nhận ra ngoại lệ của service.

### Merge từ nhiều mapping

Compose chấp nhận cấu trúc merge nhiều nguồn:

~~~yaml
x-env-base: &env-base
  APP_ENV: development

x-env-observability: &env-observability
  LOG_LEVEL: info
  METRICS_ENABLED: "true"

services:
  web:
    image: alpine:3.21
    command: ["sleep", "3600"]
    environment:
      <<: [*env-base, *env-observability]
      APP_ROLE: web
~~~

Nên thiết kế các mapping nguồn **không trùng khóa** để dễ đọc. Khi trùng khóa, thứ tự merge YAML có quy tắc ưu tiên riêng; các khóa khai báo trực tiếp tại service vẫn có ưu tiên cao nhất. Nếu cấu hình phức tạp, xem kết quả `docker compose config` để xác nhận giá trị thực tế.

## 4. Giới hạn: merge chỉ áp dụng cho mapping, không ghép list

YAML có hai kiểu cấu trúc chính:

- **Mapping:** các cặp `KEY: value`, ví dụ `environment: { LOG_LEVEL: info }`.
- **Sequence:** danh sách có dấu `-`, ví dụ `ports: ["8080:80"]`.

**`<<` chỉ merge mapping.** Không thể dùng `<<` để tự nối các phần tử của `ports`, `volumes`, `command`, `dns` hoặc các danh sách khác.

Ví dụ không hợp lệ về ý định ghép danh sách:

~~~yaml
x-common-ports: &common-ports
  - "8080:80"

services:
  web:
    image: nginx:alpine
    ports:
      <<: *common-ports  # Sai: ports phải là sequence, << không ghép list
      - "8443:443"
~~~

Kể cả khi bạn có thể dùng alias để **thay nguyên danh sách**:

~~~yaml
x-common-dns: &common-dns
  - 1.1.1.1
  - 8.8.8.8

services:
  web:
    image: nginx:alpine
    dns: *common-dns
~~~

bạn vẫn không thể viết `dns: [*common-dns, 9.9.9.9]` để tự động trải phẳng danh sách: alias nằm trong một sequence khác, dẫn đến **sequence lồng nhau**, không đúng loại mà trường `dns` cần.

Tùy yêu cầu, có thể khai báo từng list rõ ràng ở service hoặc dùng cơ chế **hợp nhất nhiều Compose file** (ví dụ `-f compose.yaml -f compose.dev.yaml`). Cơ chế hợp nhất nhiều file có quy tắc riêng của Compose, **khác** hoàn toàn với YAML merge key `<<`.

**Lưu ý riêng về `environment`:** trường này chấp nhận cả dạng mapping (`FOO: bar`) và dạng danh sách (`- FOO=bar`). Muốn dùng `<<` để thừa kế từng biến, hãy chọn **dạng mapping**, không dùng dạng danh sách.

## 5. Extension field `x-*`: nơi đặt các mảnh cấu hình tái sử dụng

Trong Compose, các khóa không được nhận diện thường gây lỗi kiểm tra cấu hình. Riêng những khóa có tiền tố **`x-`** được phép dùng làm extension field, ở cấp trên cùng hoặc ở những vị trí phù hợp trong cấu trúc Compose. Compose **bỏ qua chính các field này** khi diễn giải cấu hình ứng dụng.

~~~yaml
x-team-owner: platform-team
x-app-defaults: &app-defaults
  restart: unless-stopped
  init: true

services:
  web:
    <<: *app-defaults
    image: nginx:alpine
    x-documentation: "Phục vụ giao diện dev"
~~~

Trong ví dụ:

- `x-team-owner` và `x-documentation` là metadata tùy ý, không tự làm thay đổi hành vi container.
- `x-app-defaults` là nơi lưu mapping chung. Vì `web` **chủ động** đưa `*app-defaults` vào bằng `<<`, `restart` và `init` trở thành thuộc tính thực của `web`.
- Nếu chỉ khai báo `x-app-defaults` mà **không có service nào tham chiếu**, chính sách restart sẽ không tự áp dụng cho service nào cả.

Cách đặt tên giúp file dễ đọc là `x-app-env`, `x-common-service`, `x-logging`, `x-healthcheck-redis`. Đây là tên do nhóm dự án tự chọn, **không phải khóa cấu hình Compose có tác dụng riêng**.

Có thể dùng extension field cho metadata của công cụ ngoài Docker, nhưng cần kiểm tra tài liệu của công cụ đó trước khi dựa vào chúng. Với Docker Compose thuần, `x-*` không phải nơi khai báo thay thế cho `secrets`, `volumes` hay `networks`.

## 6. Bài thực hành đầy đủ: web, worker, cache dùng chung cấu hình

Mục tiêu của lab là dựng stack có **3 service**, mặc định mạng nội bộ của Compose, named volume, biến môi trường và healthcheck:

- `web` chạy HTTP server thử nghiệm bằng Python.
- `worker` chạy tiến trình nền và in thông tin từ biến môi trường.
- `cache` chạy Redis có healthcheck và lưu dữ liệu trong named volume.

`web` và `worker` chia sẻ image, restart policy và `depends_on`, nhưng có `command`, `APP_ROLE` và `LOG_LEVEL` riêng. Không cần tạo Dockerfile hay viết mã ứng dụng ngoài tệp Compose.

### Bước 1: Tạo tệp `compose.yaml`

~~~yaml
name: compose-anchor-lab

# Mapping biến môi trường dùng chung.
x-app-env: &app-env
  APP_ENV: development
  CACHE_HOST: cache
  LOG_LEVEL: info

# Các thuộc tính dùng chung cho web và worker.
x-app-defaults: &app-defaults
  image: python:3.12-alpine
  restart: unless-stopped
  depends_on:
    cache:
      condition: service_healthy

# Mảnh cấu hình healthcheck.
x-redis-health: &redis-health
  test: ["CMD", "redis-cli", "ping"]
  interval: 5s
  timeout: 3s
  retries: 5

services:
  web:
    <<: *app-defaults
    command: ["python", "-m", "http.server", "8080", "--directory", "/tmp"]
    environment:
      <<: *app-env
      APP_ROLE: web
      LOG_LEVEL: debug
    ports:
      - "8088:8080"

  worker:
    <<: *app-defaults
    command:
      - python
      - "-u"
      - "-c"
      - "import os,time; print('worker ready, cache=' + os.getenv('CACHE_HOST','?')); time.sleep(3600)"
    environment:
      <<: *app-env
      APP_ROLE: worker

  cache:
    image: redis:7-alpine
    command: ["redis-server", "--appendonly", "yes"]
    volumes:
      - cache_data:/data
    healthcheck: *redis-health

volumes:
  cache_data:
~~~

Trong YAML trên, các mảnh `x-*` nằm **trước** `services:` để các alias được định nghĩa trước khi sử dụng. Điều này không có nghĩa extension phải luôn đặt đầu file, nhưng cách bố trí đó dễ đọc và tránh lỗi chưa định nghĩa anchor.

### Bước 2: Kiểm tra và xem kết quả mở rộng

Đảm bảo Docker Engine đang chạy và Compose khả dụng:

~~~bash
docker compose version
docker compose config --quiet
docker compose config
docker compose config --services
~~~

`config --quiet` kiểm tra cấu hình, còn `config` in cấu hình đã được Compose phân tích và chuẩn hóa. Hãy tìm:

| Service | Giá trị cần nhìn thấy trong cấu hình đã phân tích |
| --- | --- |
| `web` | `image: python:3.12-alpine`, `restart: unless-stopped`, `CACHE_HOST: cache`, `APP_ROLE: web`, `LOG_LEVEL: debug` |
| `worker` | Cùng image và restart policy, `APP_ROLE: worker`, `LOG_LEVEL: info` |
| `cache` | Image Redis, `healthcheck.test` dùng `redis-cli ping`, volume `cache_data` |

Lệnh `config --services` liệt kê **ba service `web`, `worker`, `cache`**. Không có service tên `x-app-env` hay `x-app-defaults`, vì các khóa đó chỉ là extension field.

**Giới hạn của kiểm tra:** `docker compose config` xác thực cấu trúc và nội suy giá trị, nhưng không kiểm tra cổng host có trống, image có tải được hoặc ứng dụng có chạy khỏe hay không. Với dữ liệu nhạy cảm, không dán đầu ra `config` lên nơi công khai vì có thể chứa giá trị môi trường đã được nội suy.

### Bước 3: Khởi động và quan sát

~~~bash
docker compose up -d
docker compose ps
docker compose logs --tail=20 worker
docker compose exec web printenv LOG_LEVEL
docker compose exec web printenv APP_ROLE
docker compose exec worker printenv LOG_LEVEL
docker compose exec worker printenv CACHE_HOST
docker compose exec cache redis-cli PING
~~~

Kết quả kỳ vọng:

- Log `worker` có dòng bắt đầu bằng `worker ready, cache=cache`.
- `web` có `LOG_LEVEL=debug` và `APP_ROLE=web`.
- `worker` có `LOG_LEVEL=info` và `CACHE_HOST=cache`.
- Redis trả `PONG`, sau đó `web` và `worker` được Compose khởi động khi `cache` đạt trạng thái healthy theo điều kiện `depends_on`.

Trong trình duyệt, `http://localhost:8088` có thể hiển thị trang liệt kê thư mục trống do HTTP server của Python phục vụ `/tmp`. Cổng 8088 cần chưa bị ứng dụng khác chiếm; nếu đã sử dụng, đổi vế trái trong `"8088:8080"` thành cổng trống.

**Giới hạn ví dụ:** `CACHE_HOST=cache` là cấu hình hostname trên network Compose; `worker` trong lab chỉ in biến này, chưa chứa mã kết nối và đọc/ghi Redis. Healthcheck của Redis chứng minh Redis trả lời `PING`, không chứng minh một ứng dụng bất kỳ đã thực hiện thành công mọi nghiệp vụ với cache.

### Bước 4: Thử ghi đè một biến để thấy hiệu quả merge

Sửa trong service `worker`:

~~~yaml
environment:
  <<: *app-env
  APP_ROLE: worker
  LOG_LEVEL: warning
~~~

Chạy:

~~~bash
docker compose config
docker compose up -d
docker compose exec worker printenv LOG_LEVEL
docker compose exec web printenv LOG_LEVEL
~~~

Kết quả mong đợi là `worker` nhận `warning` còn `web` giữ `debug`. Các biến khác vẫn được nhận từ anchor chung. Khi sửa cấu hình, `docker compose up -d` sẽ tạo lại container cần thiết để áp dụng thay đổi; `docker compose start` không thay thế bước này.

### Bước 5: Dọn tài nguyên lab

~~~bash
docker compose down
~~~

`down` gỡ container/network của project nhưng giữ named volume `cache_data`. Chỉ nếu **chắc chắn không cần dữ liệu thí nghiệm**, dùng:

~~~bash
docker compose down -v
~~~

`-v` còn xóa named volume do project quản lý. Tùy tình trạng container, thao tác thứ hai có thể không còn gì cần xóa ngoài volume; với stack thực tế cần xác nhận project và dữ liệu trước khi chạy.

## 7. Ba tình huống thường gây lỗi

### Tình huống A: Alias dùng trước anchor

~~~yaml
services:
  web:
    image: *app-image

x-app-image: &app-image "nginx:alpine"
~~~

YAML parser sẽ báo alias chưa được định nghĩa. Đặt `x-app-image` **trước** `services`, hoặc định nghĩa anchor ở một nơi xuất hiện trước alias.

### Tình huống B: Ghi đè một mapping lồng nhau làm mất cấu hình

~~~yaml
x-service: &service
  environment:
    APP_ENV: development
    LOG_LEVEL: info

services:
  worker:
    <<: *service
    image: alpine:3.21
    command: ["sleep", "3600"]
    environment:
      APP_ROLE: worker
~~~

`worker` **không còn** `APP_ENV` và `LOG_LEVEL`. Cần anchor riêng cho `environment` và merge bằng `<<: *env` **bên trong** `environment`, như ở phần 3.

### Tình huống C: Muốn dùng anchor xuyên hai file Compose

Giả sử `compose.yaml` khai báo:

~~~yaml
x-app-common: &app-common
  restart: unless-stopped
~~~

Bạn **không thể** ở file `compose.dev.yaml` viết:

~~~yaml
services:
  web:
    <<: *app-common  # Alias không tồn tại trong tài liệu YAML này
~~~

Kể cả khi chạy `docker compose -f compose.yaml -f compose.dev.yaml config`, Compose vẫn phải phân tích YAML của từng tệp, nên alias của một tệp không tự xuất hiện trong tệp còn lại. Nếu cần tái sử dụng **giữa nhiều file**, hãy tìm hiểu `-f` để hợp nhất model Compose hoặc `extends`/`include` theo trường hợp sử dụng. **Đừng đồng nhất** merge mapping của YAML (`<<`) với merge nhiều file do Compose thực hiện.

## 8. Checklist khi thiết kế cấu hình tái sử dụng

| Cần kiểm tra | Cách xử lý |
| --- | --- |
| Khối nào thật sự lặp lại? | Chỉ đưa những thuộc tính giống nhau, ổn định vào `x-* &anchor`. |
| Khối dùng chung là mapping hay sequence? | Dùng `<<` cho mapping; dùng alias nguyên khối cho sequence. |
| Service có ghi đè `environment`, `healthcheck`, `labels`? | Nhớ YAML merge ở cấp cha chỉ ghi đè nguyên khóa; muốn thêm khóa con phải merge bên trong mapping con. |
| Có đặt anchor trước alias? | Đặt mảnh chung ở đầu file hoặc trước nơi được dùng. |
| Có đặt alias trong file khác? | Không tham chiếu xuyên file; dùng cơ chế nhiều-file Compose thích hợp. |
| Có nhầm extension thành cấu hình thực? | `x-*` không có hiệu lực nếu không được tham chiếu vào trường Compose hợp lệ. |
| Có giá trị `${VAR}` trong khối chung? | Nội suy vẫn diễn ra trên giá trị; kiểm tra biến trước khi `up`. |
| Có dùng `x-*` để cất mật khẩu thật? | Không; `x-*` không mã hóa và không phải secret store. Ưu tiên cơ chế `secrets` và quản lý bí mật phù hợp. |
| Có quá nhiều tầng alias khiến khó đọc? | Giữ các fragment nhỏ, tên rõ nghĩa, ghi chú khi cần; xem kết quả `docker compose config`. |

Một vài lưu ý bổ sung về YAML:

- Với biến môi trường dạng mapping, giá trị như `true`, `false`, `yes`, `no` nên được đặt trong dấu nháy khi muốn chúng là **chuỗi**, ví dụ `FEATURE_ENABLED: "true"`.
- Các giá trị `${VAR}` có thể nội suy từ môi trường shell hoặc `.env` theo quy tắc Compose, nhưng `.env` không tự tương đương trường `environment:` của service.
- Tái sử dụng YAML chỉ giúp quản lý **cấu hình tĩnh**, không thay thế việc kiểm tra các image, network, phụ thuộc và healthcheck khi stack thực sự chạy.

## 9. Tự kiểm tra

**Câu 1:** Vai trò của `x-app-defaults` là gì?  
**Trả lời:** Là extension field chứa mảnh cấu hình; bản thân nó không tạo container. Khi service dùng `<<: *app-defaults`, các khóa trong mapping chung được áp dụng vào service.

**Câu 2:** `&base`, `*base` và `<<: *base` khác nhau thế nào?  
**Trả lời:** `&base` đặt tên, `*base` dùng lại nguyên giá trị, còn `<<: *base` nhập các khóa của một mapping vào mapping hiện tại.

**Câu 3:** Service nhận `environment` mặc định từ anchor service, nhưng tự khai báo lại `environment`. Các biến cũ có tự giữ không?  
**Trả lời:** Không. Đó là ghi đè nguyên khóa `environment`; cần merge riêng ở cấp mapping `environment` nếu muốn giữ các khóa cũ.

**Câu 4:** Có thể dùng `<<` để nối hai danh sách `ports` không?  
**Trả lời:** Không. YAML merge key chỉ dùng cho mapping; alias có thể tái sử dụng **toàn bộ** sequence.

**Câu 5:** Có thể dùng `*common` trong `compose.dev.yaml` để trỏ đến `&common` khai báo trong `compose.yaml` không?  
**Trả lời:** Không. Anchor/alias có phạm vi của tài liệu YAML; muốn tái sử dụng qua các file, dùng chức năng hợp nhất hoặc kế thừa của Compose.

## Tài liệu tham khảo

- Docker Docs — [Fragments: YAML anchors và aliases](https://docs.docker.com/reference/compose-file/fragments/): ký hiệu `&`, `*`, merge key và thứ tự nội suy.
- Docker Docs — [Extensions `x-*`](https://docs.docker.com/reference/compose-file/extension/): nơi lưu cấu hình dùng chung, kết hợp anchor với extension.
- Docker Docs — [Compose file reference](https://docs.docker.com/reference/compose-file/): cấu trúc `services`, `volumes`, `networks`, `secrets` và các thuộc tính.
- Docker Docs — [Merge Compose files](https://docs.docker.com/reference/compose-file/merge/): cơ chế ghép **nhiều file**, tách biệt với YAML merge key.
- Docker Docs — [Use multiple Compose files](https://docs.docker.com/compose/how-tos/multiple-compose-files/): `-f`, `extends`, `include` theo nhu cầu.
- Docker Docs — [`docker compose config`](https://docs.docker.com/reference/cli/docker/compose/config/): xác minh cấu hình sau khi Compose phân tích.
