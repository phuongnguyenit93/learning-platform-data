# Kết hợp nhiều tệp cấu hình và sử dụng profiles cho tác vụ tùy chọn

Một ứng dụng nhiều container thường cần cấu hình khác nhau giữa môi trường phát triển, kiểm thử và production. Docker Compose cho phép ghép nhiều tệp Compose theo thứ tự để tạo ra một mô hình triển khai cuối cùng, đồng thời dùng profiles để bật các service chỉ cần trong một số tình huống như migration, seed dữ liệu, debug hoặc kiểm thử. Hiểu đúng thứ tự merge, quy tắc ghi đè, đường dẫn và cách kích hoạt profile giúp cấu hình có thể tái sử dụng mà vẫn dễ kiểm tra.

Trong module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**, người học tìm hiểu cách container đóng gói và cô lập ứng dụng qua image, layers, runtime, namespaces và cgroups, đồng thời thực hành xây dựng, phân phối và chạy image, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai. Bài này tập trung vào cách Compose hợp nhất nhiều tệp cấu hình và quản lý service tùy chọn bằng profiles trong quy trình phát triển, kiểm thử và vận hành.

## 1. Vì sao cần nhiều tệp Compose?

Một file Compose duy nhất có thể mô tả toàn bộ ứng dụng, nhưng theo thời gian các môi trường thường có yêu cầu khác nhau:

- **Phát triển:** mount source code, bật hot reload, mở cổng debug và tăng mức log.
- **Kiểm thử:** chạy test runner, mock service, coverage hoặc database riêng.
- **Production:** dùng image đã build, policy restart, resource limit, secret và cấu hình mạng phù hợp.
- **Tác vụ vận hành:** chạy migration, seed dữ liệu, backup, kiểm tra hoặc công cụ debug theo yêu cầu.

Nếu sao chép toàn bộ file Compose cho từng môi trường, các cấu hình chung dễ bị lệch nhau. Khi sửa port, health check hoặc volume, người vận hành phải cập nhật nhiều bản sao.

Compose hỗ trợ ghép một file nền với các file override:

~~~text
compose.yaml
    |
    +---- compose.dev.yaml
    |
    +---- compose.test.yaml
    |
    +---- compose.prod.yaml
    |
    v
Mô hình Compose cuối cùng
    |
    +---- services
    +---- networks
    +---- volumes
    +---- configs / secrets
~~~

File nền giữ cấu hình dùng chung. File override chỉ mô tả những khác biệt của môi trường hoặc mục đích chạy cụ thể. Khi gọi Compose, thứ tự các file quyết định file nào được áp dụng trước và file nào có quyền ghi đè sau.

## 2. Ghép nhiều file bằng tùy chọn -f

Dùng nhiều tùy chọn **-f** để chỉ định các file theo thứ tự:

~~~bash
docker compose -f compose.yaml -f compose.dev.yaml up -d
~~~

Compose đọc file đầu tiên làm cấu hình nền, sau đó áp dụng file tiếp theo lên mô hình đã có. Có thể thêm nhiều file:

~~~bash
docker compose \
  -f compose.yaml \
  -f compose.dev.yaml \
  -f compose.local.yaml \
  up -d
~~~

Thứ tự ở đây có ý nghĩa:

1. Đọc compose.yaml.
2. Merge compose.dev.yaml vào mô hình.
3. Merge compose.local.yaml lên kết quả trước đó.
4. Thực thi lệnh up với mô hình cuối cùng.

File được chỉ định sau có thể thay thế một số giá trị của file trước, bổ sung cấu hình hoặc thêm service mới. Nếu đảo thứ tự file, kết quả có thể khác.

Nên ghi thứ tự file rõ ràng trong script, Makefile hoặc tài liệu triển khai. Tránh để mỗi thành viên tự ghép file theo cách khác nhau vì có thể tạo ra môi trường chạy không giống nhau.

## 3. Ví dụ cấu trúc file nền và file override

Giả sử ứng dụng có API và PostgreSQL. File nền khai báo cấu hình chung:

~~~yaml
services:
  api:
    image: example/api:1.0
    build:
      context: .
    environment:
      APP_ENV: production
      LOG_LEVEL: info
    ports:
      - "8080:8080"
    depends_on:
      db:
        condition: service_healthy
    networks:
      - app-net

  db:
    image: postgres:16
    environment:
      POSTGRES_DB: app
      POSTGRES_USER: app
      POSTGRES_PASSWORD: local-only-example
    volumes:
      - db-data:/var/lib/postgresql/data
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U app -d app"]
      interval: 5s
      timeout: 3s
      retries: 10
    networks:
      - app-net

networks:
  app-net:

volumes:
  db-data:
~~~

File phát triển có thể thay image/build target, mount source và bật log chi tiết:

~~~yaml
services:
  api:
    build:
      target: development
    environment:
      APP_ENV: development
      LOG_LEVEL: debug
    volumes:
      - .:/workspace
    command: ["./scripts/dev-server"]
~~~

Chạy môi trường phát triển:

~~~bash
docker compose \
  -f compose.yaml \
  -f compose.dev.yaml \
  up --build
~~~

File nền vẫn mô tả các service và phụ thuộc chung. File dev chỉ thay đổi phần cần thiết cho workflow phát triển.

## 4. Quy tắc merge của Compose

Compose không đơn giản thay toàn bộ service bằng nội dung của file sau. Cách merge phụ thuộc kiểu dữ liệu:

| Kiểu cấu hình | Hành vi thường gặp |
|---|---|
| Mapping như environment, labels, deploy.resources | Merge theo key; key ở file sau có thể ghi đè giá trị cùng key |
| Scalar như image, command, working_dir | Giá trị file sau thay giá trị trước |
| Sequence như một số danh sách command/entrypoint hoặc danh sách cấu hình | Thường nối thêm phần tử theo quy tắc của Compose |
| Các phần tử có khóa duy nhất như volumes, secrets, configs và ports | Có quy tắc merge theo thuộc tính định danh của từng phần tử |
| Service mới | Được bổ sung vào mô hình cuối cùng |

Ví dụ file nền:

~~~yaml
services:
  api:
    environment:
      LOG_LEVEL: info
      FEATURE_A: "true"
    command: ["./server"]
~~~

File override:

~~~yaml
services:
  api:
    environment:
      LOG_LEVEL: debug
      FEATURE_B: "true"
    command: ["./server", "--dev"]
~~~

Environment được merge theo key: LOG_LEVEL thành debug, FEATURE_A vẫn còn và FEATURE_B được thêm. Command là thuộc tính được thay theo quy tắc của Compose, nên cần kiểm tra mô hình kết quả thay vì đoán.

Với ports, volumes và các mục có khóa định danh, hành vi merge có thể không giống cách nối list thông thường. Ví dụ hai port có cùng thuộc tính định danh có thể được merge/ghi đè theo quy tắc riêng. Nếu mục tiêu là thay hoàn toàn danh sách, hãy dùng cơ chế reset/override được phiên bản Compose hỗ trợ hoặc thiết kế file nền để không khai báo giá trị cần thay thế.

## 5. Dùng !reset và !override khi cần thay thế rõ ràng

Một số phiên bản Docker Compose hỗ trợ YAML tags **!reset** và **!override** để điều khiển merge:

- **!reset:** đặt thuộc tính về giá trị rỗng/mặc định của nó.
- **!override:** thay thế hoàn toàn giá trị từ file trước bằng giá trị mới, thay vì áp dụng quy tắc merge thông thường.

Ví dụ muốn bỏ danh sách port được khai báo trong file nền:

~~~yaml
services:
  api:
    ports: !reset []
~~~

Ví dụ muốn thay toàn bộ danh sách port:

~~~yaml
services:
  api:
    ports: !override
      - "127.0.0.1:8081:8080"
~~~

Các tag này cần phiên bản Docker Compose hỗ trợ; kiểm tra phiên bản trước khi dùng trong pipeline hoặc môi trường của nhóm. Nếu cần tương thích rộng với nhiều phiên bản, cân nhắc tổ chức cấu hình nền/override để tránh phụ thuộc tag mới.

Không dùng !reset hoặc !override chỉ để làm file override ngắn hơn. Hãy dùng khi thật sự muốn loại bỏ hoặc thay thế toàn bộ giá trị đã kế thừa.

## 6. Đường dẫn được phân giải theo file Compose gốc

Khi ghép nhiều file, đường dẫn tương đối thường được phân giải theo thư mục gốc của file Compose đầu tiên được chỉ định, không phải theo vị trí của từng file override.

Ví dụ:

~~~text
project/
  compose.yaml
  compose.dev.yaml
  config/
  data/
~~~

Trong compose.dev.yaml:

~~~yaml
services:
  api:
    volumes:
      - ./config:/app/config:ro
      - ./data:/app/data
~~~

Khi chạy:

~~~bash
docker compose -f project/compose.yaml -f project/compose.dev.yaml up
~~~

Các đường dẫn ./config và ./data được tính theo project base path của file Compose đầu tiên, tức thư mục project trong ví dụ. Không mặc định rằng đường dẫn trong file override luôn tương đối với thư mục chứa file override.

Có thể dùng **--project-directory** để chỉ định thư mục project base khi cần:

~~~bash
docker compose \
  --project-directory ./project \
  -f ./project/compose.yaml \
  -f ./project/compose.dev.yaml \
  config
~~~

Kiểm tra đường dẫn sau khi Compose render cấu hình, đặc biệt với bind mount, env_file, build context và Dockerfile.

## 7. Biến môi trường cho nội suy và env_file của service

Compose có hai khái niệm thường bị nhầm:

- **File .env hoặc --env-file:** cung cấp biến để Compose nội suy giá trị trong file Compose.
- **Thuộc tính env_file của service:** đưa các biến từ file vào môi trường của container.

Ví dụ file .env:

~~~dotenv
IMAGE_TAG=1.4.2
HOST_PORT=8080
~~~

File Compose:

~~~yaml
services:
  api:
    image: example/api:$IMAGE_TAG
    ports:
      - "$HOST_PORT:8080"
~~~

Các giá trị được dùng khi Compose nội suy mô hình. Không nên mặc định rằng mọi biến trong .env sẽ tự động xuất hiện trong environment của container.

Muốn đưa biến vào container, khai báo:

~~~yaml
services:
  api:
    env_file:
      - ./env/common.env
      - ./env/api.env
~~~

Nếu một biến được khai báo trong nhiều file env_file, giá trị ở file được liệt kê sau có thể ghi đè giá trị trước theo quy tắc của Compose. Giá trị khai báo trực tiếp trong environment có độ ưu tiên cao hơn env_file.

Shell environment của tiến trình gọi Compose cũng có thể ảnh hưởng nội suy. Khi cần kết quả tái lập, kiểm soát biến môi trường đầu vào và chỉ định file env rõ ràng:

~~~bash
docker compose \
  --env-file .env.staging \
  -f compose.yaml \
  -f compose.staging.yaml \
  config
~~~

Không đưa mật khẩu, token hoặc private key vào file .env được commit. Dùng secret mechanism phù hợp cho dữ liệu nhạy cảm.

## 8. Xem mô hình cuối cùng bằng docker compose config

Trước khi chạy stack, hãy render mô hình cuối cùng:

~~~bash
docker compose \
  -f compose.yaml \
  -f compose.dev.yaml \
  config
~~~

Lệnh này giúp kiểm tra:

- File YAML có hợp lệ và các trường có đúng cấu trúc không.
- Các file đã được merge theo đúng thứ tự chưa.
- Biến nội suy có được thay bằng giá trị mong muốn không.
- Đường dẫn build context, env_file và bind mount đã được phân giải ra sao.
- Port, volume, network, dependency và profile có đúng không.

Các tùy chọn hữu ích:

~~~bash
docker compose -f compose.yaml -f compose.dev.yaml config -q
docker compose -f compose.yaml -f compose.dev.yaml config --services
docker compose -f compose.yaml -f compose.dev.yaml config --profiles
~~~

Tùy chọn -q kiểm tra cấu hình mà không in toàn bộ mô hình. --services liệt kê service; --profiles liệt kê profile được khai báo. Cấu hình render có thể chứa giá trị đã nội suy, kể cả dữ liệu nhạy cảm nếu người vận hành đưa secret vào biến; không chia sẻ output nguyên vẹn lên log hoặc ticket công khai.

## 9. Profiles giải quyết vấn đề gì?

Profiles cho phép đánh dấu một số service là tùy chọn. Service không khai báo profiles luôn được đưa vào mô hình chạy mặc định. Service có profiles chỉ được bật khi profile tương ứng được kích hoạt hoặc khi được nhắm mục tiêu trực tiếp theo quy tắc của lệnh Compose.

Các tác vụ phù hợp với profiles:

- Migration database.
- Seed dữ liệu thử nghiệm.
- Debugger hoặc admin UI.
- Test runner và công cụ kiểm thử tích hợp.
- Công cụ backup, kiểm tra hoặc maintenance.
- Monitoring phụ trợ chỉ dùng ở một số môi trường.

Profiles không phải cách thay thế file override. Override thay đổi cấu hình của service hoặc project theo môi trường; profiles điều khiển service tùy chọn nào được tham gia một lần chạy.

## 10. Khai báo profile cho service tùy chọn

Ví dụ service migration:

~~~yaml
services:
  api:
    image: example/api:1.0
    depends_on:
      db:
        condition: service_healthy

  db:
    image: postgres:16
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U app"]
      interval: 5s
      timeout: 3s
      retries: 10

  migrate:
    image: example/api:1.0
    command: ["./app", "migrate"]
    profiles:
      - maintenance
    depends_on:
      db:
        condition: service_healthy
~~~

Khi chạy stack bình thường:

~~~bash
docker compose up -d
~~~

Các service api và db được khởi chạy; migrate không tự chạy vì profile maintenance chưa được kích hoạt.

Khi cần migration:

~~~bash
docker compose --profile maintenance run --rm migrate
~~~

Lệnh này chạy tác vụ migration theo profile maintenance. Sau khi hoàn tất, container one-off được xóa nhờ --rm; các service dependency cần thiết có thể được khởi chạy theo mô hình Compose.

Tách migration thành service tùy chọn giúp tránh chạy migration ngoài ý muốn mỗi lần khởi động toàn bộ ứng dụng. Tuy nhiên, quy trình release cần quy định rõ khi nào migration được chạy, ai chịu trách nhiệm và cách xử lý khi migration thất bại.

## 11. Kích hoạt profiles bằng CLI và environment

Có thể bật một hoặc nhiều profile:

~~~bash
docker compose --profile debug up -d
docker compose --profile debug --profile maintenance up
~~~

Hoặc dùng biến môi trường **COMPOSE_PROFILES**:

~~~bash
COMPOSE_PROFILES=debug,maintenance docker compose up
~~~

Trên PowerShell:

~~~powershell
$env:COMPOSE_PROFILES = "debug,maintenance"
docker compose up
~~~

Profile được kích hoạt ở cấp lệnh Compose. Nếu dùng nhiều terminal hoặc script, hãy kiểm tra biến COMPOSE_PROFILES để tránh vô tình bật thêm service.

Có thể dùng wildcard để kích hoạt mọi profile:

~~~bash
docker compose --profile "*" config
~~~

Kích hoạt tất cả profile hữu ích khi kiểm tra mô hình đầy đủ, nhưng không nên dùng mặc định trong production vì có thể bật debugger, test runner hoặc công cụ maintenance không cần thiết.

## 12. Service không có profile và service có profile

Quy tắc tổng quát:

| Cấu hình service | Hành vi mặc định |
|---|---|
| Không khai báo profiles | Được bật khi chạy project |
| Có profiles: [debug] | Chỉ được bật khi profile debug được kích hoạt hoặc service được nhắm mục tiêu trực tiếp theo lệnh phù hợp |
| Có nhiều profile | Được bật khi ít nhất một profile trong danh sách được kích hoạt |
| Service dependency không có profile | Có thể được khởi chạy khi service tùy chọn cần nó |
| Service dependency có profile riêng chưa bật | Cần kích hoạt profile tương ứng hoặc thiết kế lại dependency để mô hình hợp lệ |

Ví dụ service debug:

~~~yaml
services:
  api:
    image: example/api:1.0

  adminer:
    image: adminer:latest
    profiles:
      - debug
    ports:
      - "127.0.0.1:8081:8080"
~~~

Chạy mặc định không bật adminer:

~~~bash
docker compose up -d
~~~

Bật công cụ debug khi cần:

~~~bash
docker compose --profile debug up -d
~~~

Nên giới hạn cổng debug vào loopback khi chỉ dùng trên máy local. Không bật service quản trị hoặc debug công khai trên production nếu không có kiểm soát truy cập phù hợp.

## 13. Kết hợp nhiều file với profiles

Hai cơ chế có thể dùng cùng lúc:

~~~bash
docker compose \
  -f compose.yaml \
  -f compose.dev.yaml \
  --profile debug \
  up -d
~~~

Trong ví dụ:

- compose.yaml cung cấp service và cấu hình nền.
- compose.dev.yaml thay đổi cấu hình cho phát triển.
- profile debug bật service debug đã được khai báo trong mô hình hợp nhất.

Profile không phải một file cấu hình độc lập. Một service có thể được khai báo trong file nền rồi được bổ sung hoặc điều chỉnh trong override file; cuối cùng profile của service quyết định điều kiện bật service đó.

Nếu file override thêm một service mới có profile, service đó không tự chạy trong lần up thông thường. Ngược lại, nếu file override thay đổi một service không có profile thành có profile, hành vi mặc định của stack có thể thay đổi đáng kể. Hãy kiểm tra mô hình cuối cùng bằng config.

## 14. Tổ chức file cho môi trường phát triển và production

Một cấu trúc dự án có thể như sau:

~~~text
project/
  compose.yaml
  compose.dev.yaml
  compose.test.yaml
  compose.prod.yaml
  compose.tools.yaml
  env/
    common.env.example
    dev.env.example
  scripts/
    migrate.sh
    seed.sh
~~~

Vai trò gợi ý:

| File | Nội dung |
|---|---|
| compose.yaml | Service cốt lõi, network, volume và health check dùng chung |
| compose.dev.yaml | Bind mount source, build target dev, port debug, log chi tiết |
| compose.test.yaml | Test runner, dependency giả lập và cấu hình test |
| compose.prod.yaml | Image release, restart policy, resource và cấu hình production |
| compose.tools.yaml | Service công cụ tùy chọn, thường kết hợp profiles |
| env/*.env.example | Mẫu biến không nhạy cảm cho từng môi trường |

Không cần tạo một file cho mọi biến thể nhỏ. Quá nhiều override làm khó hiểu thứ tự merge và tăng khả năng cấu hình bị trôi. Chỉ tách file khi có ranh giới môi trường hoặc mục đích sử dụng rõ ràng.

## 15. Chọn tên project và quản lý tài nguyên theo môi trường

Compose dùng project name để nhóm container, network và volume. Khi chạy cùng file ở nhiều môi trường, project name khác nhau giúp tránh xung đột tài nguyên:

~~~bash
docker compose -p app-dev -f compose.yaml -f compose.dev.yaml up -d
docker compose -p app-test -f compose.yaml -f compose.test.yaml up -d
~~~

Có thể chọn project name bằng tùy chọn -p, biến COMPOSE_PROJECT_NAME hoặc cấu hình name trong project theo quy tắc Compose. Thứ tự ưu tiên cụ thể phụ thuộc cách đặt tên và CLI; dùng -p rõ ràng trong script thường dễ kiểm soát.

Khi project name khác nhau, tên resource do Compose tạo có thể được prefix khác nhau. Named volume và network dùng chung external resource cần được khai báo có chủ đích, tránh vô tình tạo bản sao riêng hoặc xóa nhầm tài nguyên đang dùng.

## 16. Chạy tác vụ migration, seed và test theo nhu cầu

Profiles đặc biệt hữu ích cho tác vụ không nên chạy mỗi lần up:

~~~yaml
services:
  db:
    image: postgres:16

  migrate:
    image: example/api:1.0
    command: ["./app", "migrate"]
    profiles: ["maintenance"]
    depends_on:
      - db

  seed:
    image: example/api:1.0
    command: ["./app", "seed"]
    profiles: ["maintenance"]
    depends_on:
      - db

  integration-test:
    image: example/test-runner:1.0
    command: ["./run-integration-tests"]
    profiles: ["test"]
    depends_on:
      - db
~~~

Chạy migration:

~~~bash
docker compose --profile maintenance run --rm migrate
~~~

Chạy seed:

~~~bash
docker compose --profile maintenance run --rm seed
~~~

Chạy integration test:

~~~bash
docker compose --profile test run --rm integration-test
~~~

Nếu service migration và seed cùng profile maintenance, lệnh bật profile rồi up toàn bộ có thể khởi chạy cả hai service. Khi chỉ muốn một tác vụ, nhắm trực tiếp service bằng run hoặc dùng một profile riêng cho mỗi nhóm tác vụ. Cân nhắc idempotency để chạy lại không tạo dữ liệu trùng hoặc làm hỏng trạng thái.

## 17. Quy trình kiểm tra trước khi triển khai

Một quy trình an toàn nên render cấu hình trước:

~~~bash
docker compose \
  -p app-prod \
  --env-file .env.prod \
  -f compose.yaml \
  -f compose.prod.yaml \
  config -q
~~~

Liệt kê service và profile:

~~~bash
docker compose \
  -f compose.yaml \
  -f compose.prod.yaml \
  config --services

docker compose \
  -f compose.yaml \
  -f compose.prod.yaml \
  config --profiles
~~~

Sau khi xác nhận cấu hình:

~~~bash
docker compose \
  -p app-prod \
  --env-file .env.prod \
  -f compose.yaml \
  -f compose.prod.yaml \
  up -d
~~~

Khi cần chạy maintenance:

~~~bash
docker compose \
  -p app-prod \
  --env-file .env.prod \
  -f compose.yaml \
  -f compose.prod.yaml \
  --profile maintenance \
  run --rm migrate
~~~

Giữ nhất quán project name, file list và env file giữa các lệnh. Nếu chạy migration bằng một project name khác, service có thể kết nối vào database hoặc volume khác ngoài dự kiến.

## 18. Kiểm tra trạng thái sau khi chạy

Xem service:

~~~bash
docker compose -f compose.yaml -f compose.prod.yaml ps
~~~

Xem log:

~~~bash
docker compose -f compose.yaml -f compose.prod.yaml logs --tail=100 api
~~~

Xem các service được cấu hình:

~~~bash
docker compose -f compose.yaml -f compose.prod.yaml config --services
~~~

Nếu một service profile không xuất hiện trong lần chạy mặc định, đó có thể là hành vi đúng. Khi service cần thiết không được tạo, kiểm tra profile đã bật chưa, service có được khai báo trong file đang dùng không và dependency có profile riêng hay không.

Service chạy một lần như migration có thể kết thúc với trạng thái exited sau khi hoàn thành thành công. Đây không nhất thiết là lỗi; kiểm tra exit code và log của tác vụ.

## 19. Lỗi thường gặp khi merge file và dùng profiles

| Hiện tượng | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| Giá trị override không như mong đợi | Thứ tự -f bị đảo hoặc quy tắc merge không phải thay toàn bộ | Kiểm tra lệnh và output của compose config |
| Port bị giữ thêm thay vì thay thế | Danh sách ports được merge theo quy tắc phần tử có khóa | Dùng !override nếu phiên bản hỗ trợ hoặc điều chỉnh file nền |
| Bind mount trỏ sai thư mục | Đường dẫn tương đối được tính theo file Compose gốc | Kiểm tra config đã render và project directory |
| Biến nội suy rỗng | Thiếu biến shell/.env hoặc chọn sai --env-file | Kiểm tra đầu vào nội suy và dùng config |
| Biến có trong .env nhưng container không thấy | Nhầm file nội suy với env_file của service | Khai báo environment/env_file rõ ràng |
| Service tùy chọn không chạy | Profile chưa được kích hoạt | Thêm --profile hoặc COMPOSE_PROFILES |
| Debug tool vô tình chạy trên production | Profile bị bật trong environment/script dùng chung | Kiểm tra COMPOSE_PROFILES và giới hạn file triển khai |
| Dependency không khởi động | Dependency có profile riêng chưa được kích hoạt hoặc điều kiện health chưa đạt | Kiểm tra graph dependency và profile |
| Migration chạy nhiều lần | Tác vụ nằm trong profile được bật cùng toàn bộ service | Dùng run nhắm service, bảo đảm idempotency |
| Hai môi trường dùng chung volume ngoài ý muốn | Project name hoặc external volume cấu hình sai | Kiểm tra project name và volume inspect |
| Compose version không nhận !override | CLI plugin cũ | Nâng cấp Compose hoặc dùng cấu trúc tương thích |

## 20. Bảo vệ dữ liệu nhạy cảm trong nhiều file cấu hình

Nhiều file Compose không phải cơ chế bảo vệ secret. Nếu file override chứa password hoặc token, người có quyền đọc file vẫn có thể lấy được dữ liệu đó.

Nên:

- Commit file Compose và file env mẫu không chứa bí mật.
- Đưa file env thật vào .gitignore và giới hạn quyền đọc.
- Không đưa secret vào image build, ARG hoặc layer.
- Dùng Compose secrets hoặc secret manager phù hợp với nền tảng.
- Tránh in output config đã nội suy vào log công khai.
- Không dùng profile như ranh giới bảo mật; profile chỉ điều khiển service được bật.
- Giới hạn port của công cụ debug và admin vào loopback hoặc mạng quản trị.
- Kiểm tra cấu hình cuối cùng trước khi chạy trên production.

## 21. Checklist thiết kế nhiều file và profiles

Trước khi chia sẻ hoặc triển khai Compose project, hãy xác nhận:

- File nền chứa service và tài nguyên cốt lõi dùng chung.
- Mỗi override có mục đích rõ ràng: dev, test, production hoặc local.
- Thứ tự file -f được ghi cố định trong script/runbook.
- Quy tắc merge của scalar, mapping và sequence đã được kiểm tra.
- Đường dẫn tương đối được phân giải đúng theo project base.
- Biến nội suy và environment của container được phân biệt rõ.
- File env chứa secret không bị commit hoặc in ra log.
- Service không có profile chỉ gồm workload cần chạy mặc định.
- Migration, seed, debug và test runner được gắn profile phù hợp.
- Dependency của service profile được khai báo và kích hoạt đúng.
- Profile debug/maintenance không bị bật ngoài ý muốn trên production.
- Project name và external volume/network được kiểm soát giữa môi trường.
- docker compose config -q và config output đã được kiểm tra.
- Quy trình chạy tác vụ một lần có kiểm tra exit code và idempotency.

## Kết luận

Compose hỗ trợ kết hợp nhiều file bằng các tùy chọn -f theo thứ tự từ cấu hình nền đến override. Quy tắc merge phụ thuộc kiểu thuộc tính, vì vậy cần render mô hình cuối cùng bằng docker compose config để xác nhận giá trị, đường dẫn và biến nội suy. Profiles cho phép giữ các service như migration, seed, debug và test ở trạng thái tùy chọn cho đến khi được kích hoạt. Dùng file nền cho cấu hình chung, override cho khác biệt môi trường và profiles cho service theo nhu cầu giúp Compose project dễ tái sử dụng, kiểm tra và vận hành hơn.
