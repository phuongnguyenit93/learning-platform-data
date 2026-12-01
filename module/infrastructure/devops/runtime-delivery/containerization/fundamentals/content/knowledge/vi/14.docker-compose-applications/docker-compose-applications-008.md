# Nội suy biến và kiểm tra cấu hình đã hợp nhất bằng compose config

## Bối cảnh và mục tiêu

Một ứng dụng thường chạy ở nhiều môi trường như máy developer, kiểm thử, staging và production. Các môi trường có thể khác nhau về image tag, cổng publish, hostname database, tên project hoặc đường dẫn cấu hình. Nếu sao chép nhiều file Compose gần giống nhau, cấu hình dễ lệch và khó biết chính xác mô hình nào sẽ được triển khai.

Docker Compose hỗ trợ **nội suy biến** để thay giá trị trong file Compose bằng biến từ môi trường hoặc file env. Compose cũng có lệnh **docker compose config** để đọc các file đầu vào, nội suy biến, hợp nhất các file override và hiển thị mô hình cấu hình cuối cùng theo dạng chuẩn hóa.

Ba việc cần phân biệt:

- **Nội suy biến** quyết định giá trị nào được đưa vào mô hình Compose trước khi triển khai.
- **Hợp nhất cấu hình** kết hợp file Compose cơ sở với các file override theo thứ tự.
- **compose config** cho phép xem và kiểm tra mô hình đã resolve mà không tạo hoặc khởi chạy container.

Bài học thuộc chương **Chạy ứng dụng nhiều container bằng Docker Compose** của module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**. Module giúp người học hiểu cách container đóng gói và cô lập ứng dụng qua image, layers, runtime, namespaces và cgroups; đồng thời thực hành xây dựng, phân phối, chạy image, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai.

Sau bài học, người học có thể:

- Phân biệt file .env dùng cho nội suy với env_file dùng để truyền environment vào container.
- Hiểu thứ tự ưu tiên giữa shell environment, file env và giá trị mặc định.
- Dùng biểu thức bắt buộc, mặc định và thay thế trong Compose.
- Phân biệt biến chưa được đặt với biến được đặt thành chuỗi rỗng.
- Escape dấu dollar để trì hoãn việc mở rộng biến đến shell bên trong container.
- Hợp nhất nhiều file Compose bằng tùy chọn -f.
- Giải thích vì sao Compose nội suy từng file trước khi merge.
- Dùng docker compose config để xem mô hình đã hợp nhất và phát hiện lỗi cấu hình.
- Kiểm tra riêng environment dùng cho nội suy mà không làm lộ secret.
- Phân biệt kiểm tra cấu hình với việc xác nhận ứng dụng chạy đúng lúc runtime.

## Nội suy biến trong Compose là gì?

Compose có thể thay thế biểu thức biến trong giá trị của file Compose trước khi tạo container. Ví dụ:

    services:
      api:
        image: example/api:${IMAGE_TAG}

Nếu môi trường có IMAGE_TAG=1.4.2, Compose sẽ tạo mô hình với image example/api:1.4.2. Nếu biến không được đặt và không có giá trị mặc định, Compose thường hiển thị cảnh báo rồi thay bằng chuỗi rỗng.

Nội suy giúp giữ một cấu trúc Compose chung trong khi thay đổi các giá trị theo môi trường. Thay vì sửa trực tiếp YAML, người vận hành cung cấp các biến phù hợp khi chạy lệnh.

### Biến được lấy từ đâu?

Nguồn nội suy chính gồm:

1. Biến môi trường trong shell nơi chạy lệnh Compose.
2. File env được chỉ định bằng tùy chọn --env-file.
3. File .env mặc định mà Compose tìm trong project directory khi không có --env-file.

Biến đã được đặt trong shell có độ ưu tiên cao hơn giá trị tương ứng trong file env. Khi chỉ định nhiều file --env-file, file được liệt kê sau có thể ghi đè giá trị từ file trước; biến shell vẫn có độ ưu tiên cao hơn các file đó.

Ví dụ file .env:

    IMAGE_TAG=1.0
    APP_ENV=development

Trong shell:

    export IMAGE_TAG=1.1

Chạy:

    docker compose config

Giá trị IMAGE_TAG được lấy từ shell là 1.1, còn APP_ENV có thể lấy từ file .env là development nếu không có giá trị shell tương ứng.

Có thể chọn file env khác:

    docker compose --env-file .env.staging config

Hoặc xếp chồng nhiều file:

    docker compose \
      --env-file .env \
      --env-file .env.staging \
      config

Giá trị trong file được đọc sau có thể ghi đè giá trị trong file trước. Cách này hữu ích khi file cơ sở chứa giá trị chung và file theo môi trường chỉ thay các biến cần thiết.

### File .env không tự động trở thành environment của container

Đây là nhầm lẫn phổ biến. File .env mặc định chủ yếu cung cấp giá trị để Compose nội suy mô hình. Việc một biến có trong .env không có nghĩa biến đó tự xuất hiện trong environment của mọi container.

Muốn đưa giá trị vào container, khai báo rõ trong service:

    services:
      api:
        image: example/api:${IMAGE_TAG}
        environment:
          APP_ENV: ${APP_ENV:-development}

Hoặc khai báo env_file ở cấp service:

    services:
      api:
        image: example/api
        env_file:
          - ./config/api.env

Hai cấu hình giải quyết hai mục đích khác nhau:

| Cấu hình | Mục đích |
|---|---|
| File .env ở project level | Cung cấp biến cho nội suy Compose |
| --env-file trên lệnh Compose | Chọn file cung cấp biến cho nội suy |
| environment trong service | Đặt biến môi trường cho container |
| env_file trong service | Nạp các biến từ file vào environment của container |

Một file có thể được dùng cho nhiều mục đích nếu được khai báo tương ứng, nhưng không nên giả định hai cơ chế tự động thay thế nhau.

### Thứ tự ưu tiên khi dựng environment của container

Thứ tự ưu tiên nội suy Compose và thứ tự ưu tiên environment bên trong container là hai quy tắc khác nhau. Khi nhiều nguồn cùng đặt một biến trong container, có thể ghi nhớ theo thứ tự khái quát sau, từ cao xuống thấp:

1. Giá trị truyền trực tiếp bằng tùy chọn `-e` của `docker compose run`.
2. Giá trị được đặt qua `environment` hoặc `env_file` sau khi nội suy từ shell hay nguồn env của Compose.
3. Giá trị khai báo trong `environment` của service.
4. Giá trị đọc từ `env_file` của service.
5. Giá trị `ENV` được đóng gói trong image.

Trong cùng một service, `environment` có ưu tiên cao hơn `env_file`, kể cả khi giá trị trong `environment` là chuỗi rỗng. Nếu khai báo nhiều file trong `env_file`, file đứng sau có thể ghi đè giá trị trùng tên từ file trước. Có thể dùng dạng ngắn hoặc dạng dài của `env_file`; dạng dài ở các phiên bản Compose hỗ trợ còn cho phép điều khiển các thuộc tính như `required` và `format`.

Ví dụ:

    services:
      api:
        image: example/api
        env_file:
          - ./config/common.env
          - ./config/staging.env
        environment:
          APP_ENV: staging

Trong ví dụ, file staging.env có thể ghi đè biến từ common.env; APP_ENV được khai báo trong environment tiếp tục có ưu tiên cao hơn giá trị cùng tên từ các file đó. Giá trị environment cuối cùng còn có thể bị ghi đè bởi `docker compose run -e` khi chạy lệnh run cho service.

Không dùng thứ tự này để suy luận nguồn biến nội suy của image hoặc port. Các biểu thức trong Compose model được giải quyết trước khi Compose dựng environment của container.

## Cú pháp biểu thức biến

Compose hỗ trợ các biểu thức tương tự shell parameter expansion ở một tập cú pháp xác định. Các biểu thức thường dùng gồm:

| Cú pháp | Hành vi |
|---|---|
| ${VAR} | Thay bằng giá trị VAR; nếu không đặt, Compose cảnh báo và dùng chuỗi rỗng |
| ${VAR:-default} | Dùng default nếu VAR chưa đặt hoặc có giá trị rỗng |
| ${VAR-default} | Dùng default nếu VAR chưa đặt; nếu VAR được đặt rỗng thì giữ chuỗi rỗng |
| ${VAR:?message} | Báo lỗi nếu VAR chưa đặt hoặc rỗng |
| ${VAR?message} | Báo lỗi nếu VAR chưa đặt; giá trị rỗng vẫn được chấp nhận |
| ${VAR:+replacement} | Dùng replacement nếu VAR đã đặt và không rỗng; nếu không thì dùng chuỗi rỗng |
| ${VAR+replacement} | Dùng replacement nếu VAR đã đặt, kể cả khi giá trị rỗng |

Dấu hai chấm tạo khác biệt quan trọng: dạng có dấu hai chấm xét cả trạng thái rỗng, còn dạng không có dấu hai chấm chỉ xét biến có được đặt hay không.

### Giá trị mặc định với :- và -

Dùng dạng có dấu hai chấm khi biến chưa đặt hoặc rỗng đều cần nhận giá trị mặc định:

    services:
      api:
        environment:
          APP_ENV: ${APP_ENV:-development}

Nếu APP_ENV không tồn tại hoặc được đặt thành chuỗi rỗng, giá trị kết quả là development.

Dùng dạng không có dấu hai chấm khi chỉ muốn mặc định cho biến chưa được đặt:

    services:
      api:
        environment:
          APP_ENV: ${APP_ENV-development}

Nếu APP_ENV tồn tại nhưng rỗng, Compose giữ chuỗi rỗng. Điều này hữu ích khi chuỗi rỗng là một giá trị có ý nghĩa riêng trong cấu hình.

### Bắt buộc phải cung cấp biến

Với thông tin không thể thiếu như image tag hoặc tên registry, có thể dùng biểu thức bắt buộc:

    services:
      api:
        image: ${REGISTRY:?REGISTRY must be set}/team/api:${IMAGE_TAG:?IMAGE_TAG is required}

Nếu REGISTRY hoặc IMAGE_TAG chưa được đặt hay rỗng, Compose dừng quá trình resolve và hiển thị thông báo. Đây là cách fail fast để tránh vô tình tạo cấu hình thiếu thông tin.

Dạng không có dấu hai chấm:

    ${DB_HOST?DB_HOST must be set}

chỉ yêu cầu biến được đặt. Nếu DB_HOST được đặt thành chuỗi rỗng, biểu thức vẫn chấp nhận giá trị đó.

### Thay thế có điều kiện với + và :+

Có thể dùng dấu cộng để chọn một giá trị khi biến đã được đặt:

    services:
      api:
        environment:
          DEBUG_LABEL: ${DEBUG:+debug-enabled}

Nếu DEBUG được đặt và không rỗng, kết quả là debug-enabled. Nếu DEBUG chưa đặt hoặc rỗng, kết quả là chuỗi rỗng.

Dạng ${DEBUG+debug-enabled} chỉ cần DEBUG tồn tại, kể cả giá trị rỗng.

Những biểu thức này hữu ích cho nhãn hoặc cờ tùy chọn. Với cấu hình quan trọng, nên dùng biểu thức bắt buộc và thông báo lỗi rõ ràng.

## Quy tắc file env và giá trị có dấu nháy

File env có cú pháp riêng, không hoàn toàn giống YAML. Ví dụ:

    IMAGE_TAG=1.4.2
    APP_ENV=staging
    API_LABEL="public api"
    LITERAL_VALUE='${NOT_EXPANDED}'
    EMPTY_VALUE=

Một số quy tắc đáng chú ý:

- Giá trị không đặt trong dấu nháy hoặc đặt trong dấu nháy kép có thể được nội suy biến.
- Giá trị trong dấu nháy đơn được coi là literal, không nội suy.
- Dấu nháy bao quanh giá trị được loại bỏ khi parse.
- Comment có thể được đặt sau khoảng trắng theo quy tắc file env; ký tự # nằm liền trong giá trị có thể được coi là một phần giá trị.
- Biến có thể tham chiếu biến khác theo thứ tự và quy tắc parse của Compose.
- Chuỗi rỗng như EMPTY_VALUE= là biến đã được đặt nhưng không có nội dung.

Ví dụ:

    BASE_DOMAIN=example.internal
    API_HOST=api.${BASE_DOMAIN}
    RAW_TEMPLATE='${RUNTIME_VALUE}'

API_HOST có thể được nội suy thành api.example.internal. RAW_TEMPLATE giữ nguyên phần biểu thức vì được đặt trong dấu nháy đơn.

Khi file env chứa giá trị có khoảng trắng, ký tự đặc biệt hoặc dấu nháy, hãy kiểm tra kết quả bằng compose config. Không đoán kết quả chỉ từ cách nhìn dòng văn bản.

### Nhiều file env

Ví dụ:

    # .env
    APP_ENV=development
    IMAGE_TAG=dev
    LOG_LEVEL=debug

    # .env.production
    APP_ENV=production
    IMAGE_TAG=2.8.0

Lệnh:

    docker compose --env-file .env --env-file .env.production config

sử dụng giá trị từ file .env.production cho các biến trùng tên, trong khi LOG_LEVEL vẫn có thể lấy từ file trước. Nếu shell đã export APP_ENV, giá trị shell vẫn ưu tiên.

Nhiều file env giúp tái sử dụng cấu hình chung, nhưng cần ghi rõ thứ tự trong script CI/CD để kết quả không phụ thuộc cách người vận hành nhớ lệnh.

## Escape dấu dollar và phân biệt thời điểm nội suy

Compose nội suy biểu thức biến khi đọc mô hình. Đôi khi ứng dụng hoặc shell bên trong container cần nhận nguyên văn biểu thức để tự mở rộng sau này.

Dùng hai dấu dollar để escape việc nội suy của Compose:

    services:
      worker:
        image: alpine:3.20
        command: sh -c 'echo "$$HOSTNAME"'

Compose chuyển $$ thành một dấu dollar literal trong command. Shell bên trong container nhận $HOSTNAME và mở rộng biến khi container chạy.

Nếu viết một dấu dollar:

    command: sh -c 'echo "$HOSTNAME"'

Compose có thể cố nội suy HOSTNAME trước khi shell trong container được chạy. Nếu biến không có trong môi trường Compose, giá trị có thể bị thay bằng chuỗi rỗng và xuất hiện cảnh báo.

### Khi cần giữ template cho ứng dụng

Ví dụ ứng dụng tạo file cấu hình từ template và cần giữ nguyên biến runtime:

    services:
      api:
        image: example/api
        command: sh -c 'envsubst < /templates/app.conf > /run/app.conf && exec /app/server'

Nếu template được đưa vào Compose dưới dạng giá trị YAML có chứa biến, phải escape dấu dollar ở nơi Compose đọc mô hình. Nhờ đó, biến được chuyển tiếp đến tiến trình trong container thay vì bị Compose thay sớm.

Hãy xác định rõ biến thuộc giai đoạn nào:

- Biến của shell gọi docker compose.
- Biến dùng để nội suy Compose model.
- Biến môi trường của container.
- Biến được shell hoặc ứng dụng bên trong container mở rộng lúc runtime.

Nhiều lỗi cấu hình xuất hiện vì nhầm lẫn giữa các giai đoạn này.

## Nội suy áp dụng cho giá trị, không tự áp dụng cho mọi key

Compose nội suy các giá trị trong mô hình YAML. Không nên giả định tên key cũng được thay thế.

Ví dụ, với labels, nếu muốn nội suy tên label, dùng dạng list:

    services:
      api:
        labels:
          - "${LABEL_PREFIX:-com.example}.role=api"

Dạng mapping key có biến có thể không được nội suy như mong đợi:

    services:
      api:
        labels:
          ${LABEL_PREFIX}.role: api

Khi cần nội suy key, hãy dùng cú pháp list theo tài liệu Compose. Sau đó kiểm tra mô hình cuối bằng compose config.

## Hợp nhất nhiều file Compose

### File cơ sở và file override

Một dự án có thể dùng file cơ sở:

    # compose.yaml
    services:
      api:
        image: example/api:${IMAGE_TAG:-latest}
        environment:
          APP_ENV: ${APP_ENV:-development}
        ports:
          - "8080:8080"

Và file dành cho production:

    # compose.prod.yaml
    services:
      api:
        environment:
          APP_ENV: production
          LOG_LEVEL: info
        ports:
          - "127.0.0.1:8080:8080"

Chạy với hai file:

    docker compose \
      -f compose.yaml \
      -f compose.prod.yaml \
      config

Compose hợp nhất các mô hình theo thứ tự file. File được chỉ định sau có thể bổ sung hoặc ghi đè cấu hình của file trước theo quy tắc merge của Compose.

Với scalar như image hoặc environment value cùng key, giá trị override có thể thay giá trị cơ sở. Với mapping, các key được kết hợp và key trùng được xử lý theo quy tắc merge. Với sequence như ports hoặc volumes, quy tắc kết hợp phụ thuộc loại thuộc tính; không nên giả định mọi danh sách đều được thay thế hoàn toàn. Hãy xem output config để xác nhận.

### Nội suy diễn ra trước khi merge

Compose nội suy từng file độc lập trước khi hợp nhất các file. Vì vậy, một biến được dùng trong file cơ sở không được định nghĩa bằng một key của file override theo cách có thể chờ đến sau merge.

Ví dụ, nếu compose.yaml có:

    services:
      api:
        image: example/api:${IMAGE_TAG}

và compose.prod.yaml khai báo một service environment hoặc extension có tên tương tự, điều đó không tạo ra biến IMAGE_TAG cho giai đoạn nội suy. IMAGE_TAG phải đến từ shell hoặc nguồn env mà Compose dùng để nội suy.

Đây là lý do nên quản lý biến môi trường ở nguồn env riêng, không dựa vào việc một file override sẽ cung cấp giá trị cho biểu thức nằm trong file khác.

### Thứ tự file có ý nghĩa

Các lệnh sau có thể tạo mô hình khác nhau:

    docker compose -f compose.yaml -f compose.prod.yaml config

    docker compose -f compose.prod.yaml -f compose.yaml config

Thứ tự merge đã thay đổi nên giá trị cuối có thể khác. Đưa đúng thứ tự file vào script triển khai và giữ cùng lệnh trong quy trình kiểm thử.

### Đường dẫn trong file override

Khi hợp nhất nhiều file, đường dẫn tương đối được phân giải theo quy tắc project/base Compose file của lệnh, thường dựa trên file Compose cơ sở đầu tiên, không nên giả định mỗi override tự đổi thư mục gốc đường dẫn. Với cấu trúc project phức tạp, hãy xem đường dẫn tuyệt đối trong output config và dùng --project-directory khi cần xác định thư mục project rõ ràng.

## Dùng docker compose config

### Lệnh cơ bản

Chạy:

    docker compose config

Lệnh đọc các file Compose, áp dụng nội suy biến, hợp nhất file theo thứ tự, chuẩn hóa cấu trúc và hiển thị mô hình kết quả. Output thường biểu diễn đầy đủ các giá trị mặc định và cấu hình đã resolve.

Lệnh này không tạo container, không khởi chạy service và không chứng minh ứng dụng có thể kết nối database hoặc phục vụ request. Nó kiểm tra mô hình Compose trước khi triển khai.

### Kiểm tra cấu hình mà không in toàn bộ output

Có thể kiểm tra tính hợp lệ và chỉ nhận exit code:

    docker compose config --quiet

Hoặc:

    docker compose config -q

Nếu cấu hình hợp lệ, lệnh kết thúc thành công. Nếu file sai cú pháp, biến bắt buộc thiếu hoặc mô hình không hợp lệ, lệnh trả lỗi.

Đây là lựa chọn phù hợp trong CI khi chỉ cần fail pipeline nếu cấu hình không hợp lệ, tránh lưu toàn bộ mô hình đã resolve vào log.

### Xem biến dùng cho nội suy

Dùng:

    docker compose config --environment

Lệnh hiển thị các biến môi trường Compose dùng trong quá trình nội suy. Nó hữu ích để tìm vì sao IMAGE_TAG hoặc APP_ENV nhận giá trị không mong muốn.

Tuy nhiên, nếu môi trường có biến nhạy cảm, output có thể làm lộ giá trị. Không gửi output nguyên vẹn vào log CI công khai, ticket hoặc chat. Chỉ kiểm tra tên và giá trị không nhạy cảm, hoặc redaction trước khi lưu.

### Không nội suy để xem biểu thức gốc

Có thể dùng:

    docker compose config --no-interpolate

Tùy chọn này giữ nguyên các biểu thức biến trong mô hình output, hữu ích khi muốn xem cấu trúc Compose trước khi thay giá trị. Nó không cho biết cấu hình hiệu lực sau nội suy.

Các tùy chọn khác như --no-env-resolution hoặc --no-path-resolution có thể hữu ích khi muốn kiểm tra mô hình mà không resolve một số nguồn env hoặc đường dẫn. Khả năng cụ thể phụ thuộc phiên bản Docker Compose; xem docker compose config --help trên môi trường thực tế.

### Output JSON

Có thể xuất dạng JSON:

    docker compose config --format json

Dạng JSON phù hợp cho công cụ kiểm tra tự động, script policy hoặc xử lý với jq. Ví dụ:

    docker compose config --format json | jq '.services | keys'

Lệnh này lấy danh sách tên service sau khi hợp nhất. Không đưa output JSON có secret vào hệ thống lưu log không được bảo vệ.

### Xem service, image và volume

Một số dạng output chọn lọc có thể giúp kiểm tra mô hình:

    docker compose config --services
    docker compose config --images
    docker compose config --volumes

Các tùy chọn này giúp liệt kê service, image và volume mà Compose nhận diện. Chúng hữu ích khi pipeline cần xác nhận một service hoặc image có mặt trong mô hình cuối.

### Kiểm tra file override theo môi trường

Ví dụ quy trình staging:

    docker compose \
      --env-file .env.staging \
      -f compose.yaml \
      -f compose.staging.yaml \
      config -q

Sau đó có thể xem mô hình đã resolve khi cần điều tra:

    docker compose \
      --env-file .env.staging \
      -f compose.yaml \
      -f compose.staging.yaml \
      config

Cần dùng cùng tập file, thứ tự và nguồn env trong bước kiểm tra và bước up. Nếu kiểm tra một mô hình nhưng triển khai bằng một lệnh khác, kết quả kiểm tra không còn đại diện cho cấu hình thực tế.

## Phân biệt config, config --environment và các lệnh runtime

| Lệnh | Mục đích | Có khởi chạy container? |
|---|---|---|
| docker compose config | Hiển thị mô hình sau nội suy và merge | Không |
| docker compose config -q | Kiểm tra tính hợp lệ, không in mô hình đầy đủ | Không |
| docker compose config --environment | Hiển thị nguồn biến dùng cho nội suy | Không |
| docker compose config --no-interpolate | Hiển thị mô hình mà không thay biểu thức biến | Không |
| docker compose up -d | Tạo hoặc cập nhật container và chạy service | Có |
| docker compose ps | Xem trạng thái container thuộc project | Không tạo service mới |
| docker compose logs | Xem log service | Không |
| docker compose exec | Chạy lệnh trong container đang chạy | Có tương tác với runtime hiện có |

Một cấu hình hợp lệ không đồng nghĩa image đã tồn tại, registry truy cập được, secret có thể đọc, port không xung đột hoặc ứng dụng đã healthy. Sau bước config cần các bước kiểm tra runtime phù hợp.

## Kiểm tra giá trị sau nội suy

### Ví dụ project hoàn chỉnh

File .env:

    REGISTRY=registry.example.com
    IMAGE_TAG=2.4.1
    APP_ENV=staging
    API_PORT=8080
    DB_HOST=database

File compose.yaml:

    services:
      api:
        image: ${REGISTRY:?registry is required}/team/api:${IMAGE_TAG:?image tag is required}
        environment:
          APP_ENV: ${APP_ENV:-development}
          DB_HOST: ${DB_HOST:?database host is required}
        ports:
          - "127.0.0.1:${API_PORT:-8080}:8080"
        depends_on:
          - database

      database:
        image: postgres:16
        environment:
          POSTGRES_DB: appdb

Kiểm tra:

    docker compose config -q
    docker compose config

Mô hình kết quả cần có image registry.example.com/team/api:2.4.1, APP_ENV là staging, DB_HOST là database và host port 8080 bind vào loopback.

File .env chỉ cung cấp biến cho nội suy. DB_HOST và APP_ENV xuất hiện trong container vì chúng được khai báo trong service environment. Nếu bỏ các khai báo này, chỉ riêng việc đặt biến trong .env không truyền chúng vào container.

### Thử trường hợp thiếu biến bắt buộc

Bỏ IMAGE_TAG khỏi nguồn env và chạy:

    docker compose config -q

Compose phải báo lỗi do biểu thức IMAGE_TAG yêu cầu giá trị. Pipeline có thể dùng exit code này để dừng trước bước deploy.

### Thử giá trị rỗng

Đặt:

    IMAGE_TAG=

Nếu Compose dùng:

    image: example/api:${IMAGE_TAG:-latest}

kết quả là example/api:latest.

Nếu dùng:

    image: example/api:${IMAGE_TAG-latest}

giá trị rỗng được giữ lại vì biến đã được đặt. Kết quả có thể trở thành reference không hợp lệ. Hãy chọn toán tử theo ý nghĩa của biến.

## Bảo vệ dữ liệu nhạy cảm khi kiểm tra config

Output của docker compose config có thể chứa giá trị environment sau nội suy. Nếu Compose model có:

    services:
      api:
        environment:
          DB_PASSWORD: ${DB_PASSWORD}

thì output config có thể hiển thị password thực. Vì vậy:

- Không lưu output config đầy đủ trong log CI công khai.
- Không đính kèm output có secret vào ticket hoặc chat không được phép.
- Dùng config -q khi chỉ cần xác nhận cấu trúc hợp lệ.
- Ưu tiên cấp secret bằng file hoặc secret mechanism thay vì đưa password vào environment nếu ứng dụng và nền tảng hỗ trợ.
- Redact giá trị nhạy cảm trước khi lưu artifact kiểm tra.
- Hạn chế quyền đọc file .env, env_file và output cấu hình.
- Không commit file env có credential thật vào source control.

Lệnh config --environment cũng có thể hiển thị biến nhạy cảm trong môi trường Compose. Chỉ dùng khi cần điều tra và kiểm soát nơi output được hiển thị.

Nội suy biến là một tính năng cấu hình, không phải cơ chế mã hóa hay secret management. Đối với secret, hãy dùng quy trình lưu trữ và cấp phát phù hợp với nền tảng.

## Tích hợp vào CI/CD

Một pipeline có thể kiểm tra cấu hình trước khi build hoặc deploy:

    docker compose \
      --env-file .env.ci \
      -f compose.yaml \
      -f compose.ci.yaml \
      config -q

Nếu lệnh thành công, pipeline có thể tiếp tục các bước build/test. Trước deploy, chạy cùng một tập file và nguồn env:

    docker compose \
      --env-file .env.production \
      -f compose.yaml \
      -f compose.production.yaml \
      config -q

    docker compose \
      --env-file .env.production \
      -f compose.yaml \
      -f compose.production.yaml \
      up -d

Nên bảo đảm:

1. File Compose và thứ tự file được version control.
2. Giá trị env theo môi trường được cấp từ secret/config store.
3. Biến bắt buộc dùng biểu thức fail-fast.
4. CI kiểm tra config bằng cùng lệnh sẽ dùng để deploy.
5. Output chứa secret không bị lưu vào log/artifact không bảo vệ.
6. Phiên bản Docker Compose được cố định hoặc kiểm tra tương thích.
7. Sau deploy, pipeline kiểm tra trạng thái service và health endpoint.

Có thể lưu lệnh triển khai trong script để tránh mỗi người chạy một thứ tự -f hoặc --env-file khác nhau.

## Những lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Cảnh báo biến không được đặt | Tên biến sai hoặc nguồn env chưa được nạp | Kiểm tra shell, .env và --env-file |
| Image reference có tag rỗng | Biến không được đặt và không có default | Dùng toán tử mặc định hoặc bắt buộc |
| Giá trị từ shell không giống .env | Shell có độ ưu tiên cao hơn file env | Kiểm tra export và config --environment |
| Biến có trong .env nhưng container không thấy | Chưa khai báo environment hoặc service env_file | Thêm environment hoặc env_file đúng service |
| File env service không tìm thấy | Đường dẫn tương đối sai hoặc file thiếu | Kiểm tra project path và env_file |
| Override không thay giá trị như mong muốn | Thứ tự -f hoặc quy tắc merge khác dự kiến | Xem docker compose config |
| Biến trong file override không ảnh hưởng file base | Compose nội suy từng file trước khi merge | Đưa biến vào shell hoặc nguồn env dùng chung |
| Shell trong container nhận chuỗi rỗng | Compose đã nội suy biến quá sớm | Escape bằng $$ |
| Key label không được nội suy | Nội suy chỉ áp dụng cho giá trị | Dùng list syntax cho labels |
| Config hợp lệ nhưng service không chạy | Image, secret, port hoặc dependency runtime có lỗi | Tiếp tục kiểm tra pull, up, logs, ps và health |
| Output config lộ password | Environment có secret và output được lưu lại | Dùng -q hoặc redaction, giới hạn log |

### Quy trình chẩn đoán theo thứ tự

1. Xác nhận đúng project directory và file Compose được chọn.
2. Kiểm tra biến có tồn tại trong shell hoặc nguồn env dự kiến.
3. Dùng config --environment khi cần xem nguồn biến, nhưng tránh in secret.
4. Dùng config --no-interpolate để kiểm tra biểu thức gốc.
5. Dùng config -q để xác nhận mô hình có hợp lệ.
6. Dùng config để xem giá trị sau nội suy và merge trong môi trường được bảo vệ.
7. Nếu có nhiều file, kiểm tra thứ tự -f và đường dẫn.
8. Sau khi config đạt, mới kiểm tra image, secret, network và trạng thái runtime.

## Bài thực hành tổng hợp

Mục tiêu là dùng cùng một file Compose cho development và staging, kiểm tra các biến được nội suy, sau đó xem cấu hình đã hợp nhất mà không khởi chạy container.

### Bước 1: Tạo file Compose cơ sở

Tạo compose.yaml:

    services:
      api:
        image: ${REGISTRY:-docker.io}/example/api:${IMAGE_TAG:?IMAGE_TAG is required}
        environment:
          APP_ENV: ${APP_ENV:-development}
          LOG_LEVEL: ${LOG_LEVEL:-debug}
        ports:
          - "127.0.0.1:${API_PORT:-8080}:8080"

      worker:
        image: ${REGISTRY:-docker.io}/example/worker:${IMAGE_TAG:?IMAGE_TAG is required}
        environment:
          APP_ENV: ${APP_ENV:-development}

### Bước 2: Tạo file override staging

Tạo compose.staging.yaml:

    services:
      api:
        environment:
          APP_ENV: staging
          LOG_LEVEL: info

      worker:
        environment:
          APP_ENV: staging

### Bước 3: Tạo file env cho staging

Tạo .env.staging:

    REGISTRY=registry.example.com
    IMAGE_TAG=2.4.1
    APP_ENV=staging
    API_PORT=8180
    LOG_LEVEL=warning

Không đưa credential thật vào file lab. Nếu cần secret, dùng giá trị giả và cơ chế secret riêng.

### Bước 4: Kiểm tra biến dùng cho nội suy

    docker compose --env-file .env.staging config --environment

Quan sát các biến REGISTRY, IMAGE_TAG, APP_ENV, API_PORT và LOG_LEVEL. Nếu dùng shell export cùng tên, giá trị shell có thể ưu tiên hơn file.

### Bước 5: Kiểm tra mô hình đã hợp nhất

    docker compose \
      --env-file .env.staging \
      -f compose.yaml \
      -f compose.staging.yaml \
      config

Xác nhận:

- Image api và worker dùng registry.example.com.
- Tag image là 2.4.1.
- APP_ENV của service là staging.
- LOG_LEVEL cuối cùng là info theo override staging.
- Host port của api là 8180 và bind vào loopback.

### Bước 6: Kiểm tra mà không in mô hình

    docker compose \
      --env-file .env.staging \
      -f compose.yaml \
      -f compose.staging.yaml \
      config -q

Lệnh thành công cho biết mô hình Compose hợp lệ. Nó chưa chứng minh image tồn tại hoặc service có thể khởi chạy.

### Bước 7: Thử thiếu biến bắt buộc

Tạo một file env khác không có IMAGE_TAG rồi chạy config -q. Compose cần báo lỗi do biểu thức bắt buộc. Ghi nhận thông báo và khôi phục file env sau bài thử.

### Bước 8: Thử escape dollar

Thêm một service lab:

    services:
      shell-lab:
        image: alpine:3.20
        command: sh -c 'echo "$$HOSTNAME"'

Dùng config để quan sát command sau nội suy. Compose cần giữ một dấu dollar để shell bên trong container mở rộng HOSTNAME khi chạy.

### Bước 9: Dọn lab

Bài thực hành chỉ dùng config nên không tạo container. Xóa các file lab khi không còn cần, đồng thời giữ lại file Compose cơ sở nếu muốn tiếp tục các bài học sau.

## Ghi nhớ

Compose nội suy biến khi đọc từng file Compose. Nguồn biến gồm shell environment, file được chỉ định bằng --env-file hoặc .env mặc định. Shell có độ ưu tiên cao hơn file env; file env được liệt kê sau có thể ghi đè file trước. File .env phục vụ nội suy, còn environment và env_file trong service mới quyết định biến nào được truyền vào container.

Dùng :- khi muốn default cho cả biến chưa đặt và biến rỗng; dùng - khi chỉ muốn default cho biến chưa đặt. Dùng :? hoặc ? để yêu cầu biến bắt buộc. Escape bằng $$ khi muốn shell trong container nhận dấu dollar để mở rộng ở runtime. Nội suy chủ yếu áp dụng cho giá trị, không tự thay key YAML.

Khi có nhiều file -f, Compose nội suy từng file trước rồi mới merge theo thứ tự. docker compose config hiển thị mô hình đã resolve và chuẩn hóa; config -q kiểm tra hợp lệ mà không in toàn bộ output. config --environment giúp điều tra nguồn biến nhưng có thể làm lộ giá trị nhạy cảm. Cấu hình hợp lệ chưa chứng minh service chạy thành công, nên sau đó vẫn cần kiểm tra image, secret, network, logs và health của workload.
