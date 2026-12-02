# Cấu trúc Compose YAML

## Đọc lỗi schema và xử lý trường cấu hình không được hỗ trợ

Docker Compose cho phép mô tả ứng dụng nhiều container bằng một hoặc nhiều tệp YAML. Khi một khóa bị viết sai, đặt không đúng cấp, có kiểu dữ liệu không hợp lệ hoặc thuộc tính chưa được phiên bản Compose đang dùng hỗ trợ, công cụ thường dừng ngay ở bước đọc cấu hình. Việc hiểu **lỗi nằm ở cú pháp YAML, schema Compose hay lúc thực thi** giúp sửa đúng nguyên nhân và tránh thay đổi tùy tiện các service khác.

Trong module **DEVOPS_DOCKER_COMPOSE**, người học sử dụng Compose để khai báo và vận hành service, network, volume, biến môi trường, healthcheck, phụ thuộc và secrets, hướng tới stack phát triển hoặc kiểm thử tích hợp có thể tái tạo. Bài này xây dựng một quy trình kiểm tra cấu hình trước khi chạy stack, đọc các thông báo lỗi thường gặp và lựa chọn cách sửa đối với **trường cấu hình không được hỗ trợ**.

### 1. Kết quả cần đạt

Sau bài này, bạn cần có khả năng:

1. Đọc thông báo lỗi và xác định **tệp**, **khóa**, **cấp cấu trúc** và **nhóm lỗi**.
2. Phân biệt YAML không phân tích được, cấu trúc không khớp schema Compose, tham chiếu tài nguyên sai và lỗi runtime.
3. Sửa khóa cấu hình sai chính tả, sai cấp, sai kiểu; hiểu quy tắc service-level và top-level.
4. Xử lý thuộc tính chưa được hỗ trợ do khác phiên bản Compose, hiểu vai trò của Compose Specification và cảnh báo về trường **version**.
5. Sử dụng **docker compose config** để xác minh cấu hình hiệu lực, rồi mới **up**, **ps** và **logs** khi cần kiểm tra hệ thống đang chạy.
6. Áp dụng quy trình này trong dự án có nhiều service, network, volume, healthcheck, biến môi trường và secrets mà không làm mất dữ liệu.

### 2. Xác định lớp lỗi trước khi sửa

Có thể xem quá trình kiểm tra một tệp Compose qua bốn bước:

~~~mermaid
flowchart TD
    A["Đọc compose.yaml"] --> B{"Cú pháp YAML hợp lệ?"}
    B -- "Không" --> C["Sửa dấu : / thụt dòng / cấu trúc YAML"]
    B -- "Có" --> D["Nội suy biến, hợp nhất các tệp Compose"]
    D --> E{"Schema và quan hệ cấu hình hợp lệ?"}
    E -- "Không" --> F["Sửa tên khóa, cấp, kiểu, tham chiếu hoặc phiên bản tính năng"]
    E -- "Có" --> G["docker compose config: hợp lệ"]
    G --> H["docker compose up"]
    H --> I{"Container và ứng dụng chạy đúng?"}
    I -- "Không" --> J["Kiểm tra Engine, image, ports, healthcheck, ps/logs"]
    I -- "Có" --> K["Stack hoạt động"]
~~~

| Lớp lỗi | Dấu hiệu thường thấy | Ví dụ | Công cụ giúp xác định |
|---|---|---|---|
| **Parser YAML** | Báo dòng/cột, không thể phân tích mapping hoặc sequence | Thiếu dấu **:**, sai thụt dòng, trùng khóa | Trình soạn thảo YAML; **docker compose config** |
| **Schema Compose** | Thông báo kiểu **Additional property ... is not allowed**, **unsupported config option**, **must be a ...** | **port** thay vì **ports**; đặt **environment** sai nơi | **docker compose config --quiet** |
| **Ngữ nghĩa/tham chiếu** | Báo service hoặc network không tồn tại, định nghĩa xung đột | Service tham chiếu network chưa khai báo | **docker compose config**; kiểm tra tên trong YAML |
| **Khả năng hỗ trợ theo phiên bản** | Một tùy chọn hợp lệ theo tài liệu mới nhưng CLI cũ không hiểu | Trường mới bổ sung vào Compose Specification | **docker compose version**; đối chiếu tài liệu tương ứng phiên bản |
| **Runtime** | Cấu hình qua bước kiểm tra nhưng **up** thất bại hoặc container **unhealthy** | Port đã bị chiếm, không pull được image, process lỗi | **docker compose ps**, **docker compose logs** |

**Lưu ý:** Nội dung và cách diễn đạt lỗi phụ thuộc vào phiên bản Docker Compose và tình huống cụ thể. Dòng ví dụ trong bài là **mẫu lỗi minh họa**, không phải thông báo phải trùng từng chữ trên mọi máy. Điều quan trọng là nhận ra **đường dẫn đến khóa**, **kiểu cấu hình được đòi hỏi** và **giá trị thực tế**.

### 3. Quy trình chẩn đoán an toàn

Đầu tiên, đứng tại thư mục chứa cấu hình Compose:

~~~bash
docker compose version
docker compose config --quiet
docker compose config
~~~

- **docker compose version**: xác định Compose plugin đang được gọi.
- **docker compose config --quiet**: xử lý và kiểm tra cấu hình, chỉ báo lỗi/cảnh báo khi cần; **không khởi chạy container**.
- **docker compose config**: xem cấu hình hiệu lực sau khi Compose đọc tệp, hợp nhất cấu hình và nội suy các biến môi trường.

Khi dự án sử dụng tệp cụ thể hoặc nhiều tệp, kiểm tra **đúng bộ tệp được dùng để chạy**:

~~~bash
docker compose -f compose.yaml config --quiet
docker compose -f compose.yaml -f compose.dev.yaml config --quiet
docker compose -f compose.yaml -f compose.dev.yaml config
~~~

Hai lệnh sau chỉ có ý nghĩa khi dự án **thực sự có** tệp **compose.dev.yaml**; nếu không, dùng lệnh đầu. Các tệp bổ sung có thể ghi đè hoặc mở rộng giá trị của tệp trước đó, vì vậy một tệp hợp lệ khi đứng riêng chưa chắc cho kết quả mong muốn khi ghép với tệp khác.

Nếu cần định dạng dễ phân tích bằng công cụ, Compose v2 hỗ trợ:

~~~bash
docker compose config --format json
~~~

**Không chia sẻ nguyên văn đầu ra cấu hình nếu có secret hoặc biến nhạy cảm.** Bản cấu hình hiệu lực có thể chứa giá trị từ môi trường hoặc đường dẫn tới tệp secret. Không đưa mật khẩu, token hay nội dung bí mật vào báo cáo lỗi công khai.

Với lỗi runtime, chỉ sau khi cấu hình hợp lệ mới chuyển sang:

~~~bash
docker compose up -d
docker compose ps
docker compose logs --tail=80
~~~

Cú pháp hợp lệ **không** đảm bảo image tải được, port host còn trống, container kết nối được database hoặc healthcheck thành công. Hai giai đoạn này có bộ công cụ xử lý khác nhau.

### 4. Cấu trúc mẫu hợp lệ để đối chiếu

Giả sử ta muốn kiểm tra cấu hình một web server và một Redis dùng chung network, với dữ liệu Redis lưu trong named volume. Tạo tệp **compose.yaml** tại thư mục thực hành:

~~~yaml
name: schema-lab

services:
  web:
    image: nginx:alpine
    ports:
      - "127.0.0.1:8080:80"
    networks:
      - backend

  cache:
    image: redis:7-alpine
    command: ["redis-server", "--appendonly", "yes"]
    networks:
      - backend
    volumes:
      - cache_data:/data
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 5s
      timeout: 3s
      retries: 5

networks:
  backend:

volumes:
  cache_data:
~~~

Chạy:

~~~bash
docker compose config --quiet
docker compose config --services
~~~

Khi tệp hợp lệ, lệnh thứ nhất không in lỗi; lệnh thứ hai liệt kê **web** và **cache**.

Hãy quan sát **ba cấp quan trọng** trong ví dụ:

| Vị trí | Ví dụ | Ý nghĩa |
|---|---|---|
| **Gốc (top-level)** | **services**, **networks**, **volumes**, **name** | Định nghĩa toàn project và nhóm tài nguyên |
| **Dưới từng service** | **services.web.image**, **services.cache.volumes** | Cấu hình riêng cho container của service |
| **Dưới thuộc tính service** | **services.cache.healthcheck.test** | Tham số cụ thể của thuộc tính đó |

Tên **backend** tại **networks.backend** là khai báo tài nguyên mạng. Mục **services.web.networks** và **services.cache.networks** là các chỗ **tham chiếu** đến mạng đã định nghĩa. Tương tự, **volumes.cache_data** khai báo named volume; **services.cache.volumes** chỉ ra vị trí mount volume trong container.

**Ghi chú về mục đích ví dụ:** Nginx chưa gọi Redis; hai service được dùng để minh họa cách khai báo đúng cấu trúc và tham chiếu network/volume. Một ứng dụng thực sự sử dụng Redis sẽ cần client Redis và cấu hình hostname **cache** qua mạng chung.

### 5. Lỗi nhóm 1: YAML chưa phân tích được

Đây là lỗi xảy ra **trước** bước đánh giá schema Compose. Ví dụ:

~~~yaml
services:
  web:
    image nginx:alpine
    ports:
      - "8080:80"
~~~

Dòng **image nginx:alpine** thiếu dấu **:** sau tên khóa. Parser có thể báo lỗi kiểu **could not find expected ':'** hoặc **mapping values are not allowed in this context** kèm vị trí dòng/cột. Sửa thành:

~~~yaml
services:
  web:
    image: nginx:alpine
    ports:
      - "8080:80"
~~~

Một lỗi tương tự là đặt **ports** sai mức thụt lề:

~~~yaml
services:
  web:
    image: nginx:alpine
  ports:
    - "8080:80"
~~~

Đoạn trên **vẫn có thể là YAML hợp lệ** nhưng lại mang nghĩa **ports là một service mới**, trong khi Compose yêu cầu mỗi service là một mapping cấu hình. Lúc này lỗi đã chuyển sang **schema**. Cần thụt **ports** vào cùng cấp với **image** dưới **web**.

Khi đọc thông báo YAML, kiểm tra theo thứ tự: dấu **:**, dấu gạch đầu dòng **-**, số khoảng trắng ở mỗi cấp, dấu nháy đóng/mở, rồi các khóa bị lặp. YAML phải dùng **dấu cách** để thụt lề, không dùng tab. Chỉ dựa vào con số dòng lỗi có thể gây nhầm: parser thường phát hiện lỗi tại **dòng sau** vị trí thực sự thiếu ký tự.

### 6. Lỗi nhóm 2: khóa hợp lệ về YAML nhưng không thuộc schema

Một tệp YAML có thể được parser chấp nhận nhưng Compose không biết ý nghĩa của khóa đó. Ví dụ lỗi đánh máy:

~~~yaml
services:
  web:
    image: nginx:alpine
    port:
      - "8080:80"
~~~

Khóa **port** ở đây không phải thuộc tính hợp lệ của service Compose. Tùy phiên bản, thông báo có thể tương tự:

~~~text
validating compose.yaml: services.web Additional property port is not allowed
~~~

Phần quan trọng cần đọc là:

- **services.web**: lỗi nằm trong định nghĩa service **web**, không phải ở top-level.
- **Additional property port**: trường gây lỗi là **port**.
- **is not allowed**: schema không chấp nhận khóa này tại vị trí hiện tại.

Cách sửa là đổi **port** thành **ports**:

~~~yaml
services:
  web:
    image: nginx:alpine
    ports:
      - "8080:80"
~~~

Một số lỗi đánh máy tương tự gồm:

| Viết sai | Khóa đúng | Đặt ở đâu? |
|---|---|---|
| **service** | **services** | Top-level |
| **port** | **ports** | Dưới service |
| **enviroment** | **environment** | Dưới service |
| **depend_on** | **depends_on** | Dưới service |
| **healthchecks** | **healthcheck** | Dưới service |
| **network** | **networks** | Top-level hoặc dưới service, với cấu trúc tương ứng |
| **volume** | **volumes** | Top-level hoặc dưới service, với cấu trúc tương ứng |

**Không sửa lỗi bằng cách tự tạo khóa tương tự bên cạnh khóa sai.** Hãy đối chiếu một thuộc tính với schema ở đúng vị trí nó xuất hiện, sửa khóa gốc và chạy lại **docker compose config --quiet**.

### 7. Lỗi nhóm 3: trường đúng tên nhưng sai cấp

Ví dụ khai báo định nghĩa mạng ở bên trong service:

~~~yaml
services:
  web:
    image: nginx:alpine
    networks:
      - backend
    backend: {}
~~~

Khóa **backend** nằm trực tiếp dưới **services.web** và không phải thuộc tính service hợp lệ. Định nghĩa mạng **backend** phải đặt ở top-level:

~~~yaml
services:
  web:
    image: nginx:alpine
    networks:
      - backend

networks:
  backend:
~~~

Cần phân biệt:

- **networks** dưới **service**: danh sách hoặc mapping những mạng mà service cần tham gia.
- **networks** ở **top-level**: nơi khai báo cấu hình của từng network (driver, external, name...).
- **volumes** dưới **service**: danh sách hoặc mapping mount (ví dụ **cache_data:/data**).
- **volumes** ở **top-level**: nơi khai báo named volume (driver, external, name...).

Nếu một trường có tên đúng nhưng vẫn nhận thông báo **Additional property ...**, hãy xem **toàn bộ đường dẫn tới nó**. Lỗi thường nằm ở mức thụt lề hoặc cách đặt khối, không nhất thiết ở tên trường.

### 8. Lỗi nhóm 4: đúng khóa nhưng sai kiểu dữ liệu

Schema định nghĩa kiểu dữ liệu cho từng thuộc tính: chuỗi, số, boolean, danh sách hoặc mapping. Ví dụ:

~~~yaml
services:
  web:
    image: nginx:alpine
    ports: "8080:80"
~~~

**ports** yêu cầu một **danh sách**, không phải chuỗi đơn. Có thể nhận lỗi kiểu **services.web.ports must be a list** hoặc thông báo kiểm tra kiểu khác. Cấu hình đúng:

~~~yaml
services:
  web:
    image: nginx:alpine
    ports:
      - "8080:80"
~~~

Một lỗi kiểu khác là viết sai cấu trúc **environment**:

~~~yaml
services:
  web:
    image: nginx:alpine
    environment:
      - HTTP_PORT: 8080
~~~

Danh sách **environment** nếu dùng dạng list thì từng phần tử là chuỗi kiểu **KEY=VALUE**; nếu dùng dạng mapping thì mỗi biến là một khóa riêng. Đoạn sai trên tạo **list chứa mapping**. Hai cách đúng:

~~~yaml
services:
  web:
    image: nginx:alpine
    environment:
      HTTP_PORT: "8080"
      LOG_LEVEL: debug
~~~

Hoặc:

~~~yaml
services:
  web:
    image: nginx:alpine
    environment:
      - HTTP_PORT=8080
      - LOG_LEVEL=debug
~~~

Quy tắc thực hành: khi giá trị là một danh sách, dùng **-** cho các phần tử; khi là mapping, dùng **tên: giá trị**. Nên đặt giá trị cổng, boolean dạng biến môi trường trong dấu nháy nếu cần bảo toàn như chuỗi, ví dụ **HTTP_PORT: "8080"** hoặc **FEATURE_ENABLED: "false"**.

### 9. Lỗi nhóm 5: khóa đúng nhưng tham chiếu sai tài nguyên

Ví dụ web tham gia một mạng chưa được khai báo:

~~~yaml
services:
  web:
    image: nginx:alpine
    networks:
      - backned

networks:
  backend:
~~~

**backned** và **backend** là hai tên khác nhau. Compose có thể báo service tham chiếu một **undefined network**. Đây không phải lỗi parser YAML hay schema của tên khóa **networks**; đây là lỗi **tham chiếu**.

Sửa giá trị dưới service:

~~~yaml
services:
  web:
    image: nginx:alpine
    networks:
      - backend

networks:
  backend:
~~~

Với **depends_on**, một lỗi tương tự xuất hiện khi service tham chiếu dependency không tồn tại:

~~~yaml
services:
  web:
    image: nginx:alpine
    depends_on:
      - databse
  database:
    image: postgres:16-alpine
~~~

Ở đây **databse** là lỗi chính tả của **database**. Sửa tên trong **depends_on** thay vì tự tạo thêm service **databse**. Nếu dùng **depends_on** với điều kiện **service_healthy**, service phụ thuộc phải có healthcheck thích hợp; cấu hình được chấp nhận không có nghĩa rằng phụ thuộc sẽ tự sẵn sàng ở runtime.

Đối với **volumes**, hãy kiểm tra tên bên trái trong mount và nơi khai báo named volume ở top-level. Nếu cần volume tồn tại sẵn ngoài project, dùng **external** theo đúng cấu trúc và xác minh tài nguyên thực sự tồn tại trên Docker Engine.

### 10. Lỗi nhóm 6: trường không được phiên bản Compose hỗ trợ

Không phải mọi trường được mô tả trong tài liệu hiện hành đều có trong mọi bản Compose đã cài. Compose Specification phát triển theo thời gian; tính năng mới có thể yêu cầu một phiên bản Compose plugin tối thiểu.

Khi gặp thông báo **unsupported config option** hoặc **Additional property ... is not allowed** dù bạn tin rằng trường đã được hỗ trợ, hãy kiểm tra:

1. Đang dùng lệnh **docker compose** (Compose v2 plugin) hay CLI cũ **docker-compose**? Đây là hai dòng công cụ khác nhau, có thể hỗ trợ tính năng khác nhau.
2. **docker compose version** đang trả phiên bản nào? Docker Engine có phiên bản riêng; cập nhật Engine chưa chắc tương đương cập nhật plugin.
3. Tên trường có đúng, đúng cấp và đúng kiểu không? Phần lớn lỗi **Additional property** là lỗi cấu trúc, không phải do phiên bản.
4. Tính năng có được hỗ trợ trong phiên bản Compose đang dùng không? Đối chiếu phần yêu cầu phiên bản của tài liệu Compose tương ứng.
5. Nếu plugin quá cũ, có thể **cập nhật Compose** theo quy trình quản trị môi trường hoặc **viết lại cấu hình bằng các tính năng đã được plugin đó hỗ trợ**.

**Không sửa bằng cách đoán và thay trường top-level version.** Với Compose v2 hiện đại, trường **version** top-level chỉ còn mang tính tương thích lịch sử và có thể phát cảnh báo **obsolete**; nó không chọn một schema cũ/mới để mở khóa tính năng.

Ví dụ:

~~~yaml
version: "3.8"
services:
  web:
    image: nginx:alpine
~~~

Nếu Compose báo **the attribute version is obsolete**, cách xử lý hợp lý là bỏ dòng **version** nếu dự án không có công cụ cũ phụ thuộc nó:

~~~yaml
services:
  web:
    image: nginx:alpine
~~~

Một cảnh báo **obsolete** không tương đương với lỗi schema và thường không ngăn **config** hoặc **up** chạy. Ngược lại, một plugin quá cũ vẫn có thể không hỗ trợ thuộc tính mới dù tệp ghi **version: "3.8"**.

**Trường tự định nghĩa:** Compose cho phép các extension field bắt đầu bằng **x-**, thường để giữ metadata hoặc tái sử dụng cấu hình YAML, ví dụ:

~~~yaml
x-owner: team-devops

services:
  web:
    image: nginx:alpine
~~~

Khóa **x-owner** được chấp nhận như extension, nhưng Compose **không tự biến nó thành hành vi của container**. Không đổi một thuộc tính sai thành **x-...** chỉ để che lỗi nếu bạn thực sự muốn tính năng đó có hiệu lực.

### 11. Nội suy biến: lỗi giá trị cấu hình hay lỗi schema?

Compose có thể nội suy biến môi trường trong một số giá trị của tệp YAML. Chẳng hạn:

~~~yaml
services:
  web:
    image: nginx:alpine
    ports:
      - "127.0.0.1:${WEB_PORT:-8080}:80"
~~~

Ở đây **WEB_PORT** được lấy từ môi trường hoặc tệp **.env** mà Compose sử dụng cho quá trình nội suy; nếu không được đặt, giá trị mặc định là **8080**. Nếu muốn override cho lab, tạo **.env**:

~~~dotenv
WEB_PORT=8081
~~~

Chạy **docker compose config** để xem kết quả hiệu lực. Nếu một biến thiếu **mà không có mặc định**, Compose có thể cảnh báo và thay bằng chuỗi rỗng; một trường như **ports** vì thế có thể trở thành giá trị sai hoặc mang nghĩa không mong muốn. Dùng cú pháp yêu cầu biến bắt buộc khi phù hợp:

~~~yaml
services:
  web:
    image: nginx:alpine
    ports:
      - "127.0.0.1:${WEB_PORT:?WEB_PORT is required}:80"
~~~

Khi **WEB_PORT** không được thiết lập hoặc rỗng, Compose báo lỗi rõ ràng thay vì tiếp tục với giá trị không phù hợp.

Đừng nhầm:

- **.env** dùng để cung cấp biến cho bước **nội suy cấu hình Compose**.
- **environment** dưới một service dùng để truyền biến môi trường cho **tiến trình trong container**.
- **secrets** được khai báo và cấp quyền cho service để mount dữ liệu bí mật dưới dạng tệp; không nên in thông tin nhạy cảm trong báo cáo cấu hình.

Nếu **docker compose config** báo biến chưa được đặt, hãy truy vết **tên biến**, **tệp .env/thư mục project được dùng**, **giá trị mặc định** và **các tệp -f**; không tự kết luận schema không hỗ trợ thuộc tính đang chứa biến đó.

### 12. Schema hợp lệ nhưng cấu hình có thể không được áp dụng như mong đợi

Đạt **docker compose config --quiet** mới xác nhận Compose đọc và hiểu cấu hình tại thời điểm đó; chưa xác nhận hành vi thực tế:

- **ports** hợp lệ nhưng cổng host có thể bị chương trình khác chiếm khi **up**.
- **image** hợp lệ nhưng registry không truy cập được, tag không tồn tại hoặc kiến trúc image không phù hợp.
- **healthcheck** có cấu trúc đúng nhưng lệnh kiểm tra không tồn tại trong image, dẫn tới **unhealthy**.
- **depends_on** có thể kiểm soát điều kiện lúc khởi tạo, nhưng không bảo đảm phụ thuộc luôn hoạt động sau đó.
- **volumes** có thể khai báo đúng nhưng đường dẫn bind mount, quyền truy cập hoặc dữ liệu ứng dụng gặp vấn đề khi chạy.
- **secrets** có thể khai báo đúng nhưng tệp nguồn thiếu hoặc container không đọc được đường dẫn dự kiến.

Phân biệt **Compose hiểu cấu hình** và **Docker Engine/ứng dụng vận hành đúng**. Nếu đã qua **config**, hãy chuyển trọng tâm sang **docker compose ps**, **docker compose logs**, healthcheck, filesystem và kết nối mạng, thay vì tiếp tục đổi schema trong vô định.

### 13. Bài thực hành sửa lỗi theo từng bước

Dùng cấu hình hợp lệ ở mục 4 làm **bản gốc**. Mỗi lần chỉ tạo **một lỗi**, chạy **docker compose config --quiet**, ghi nhận thông báo, sửa lại rồi chạy **config** lần nữa. Không cần xóa container hoặc volume để làm bài này.

| Lượt | Thay đổi cố ý trong compose.yaml | Cần quan sát | Cách sửa |
|---|---|---|---|
| **A** | Xóa dấu **:** sau **image** | Parser YAML báo lỗi | Khôi phục cú pháp **image: nginx:alpine** |
| **B** | Đổi **ports** thành **port** trong web | Lỗi thuộc tính không được phép dưới **services.web** | Đổi lại **ports** |
| **C** | Đổi **ports** từ danh sách thành chuỗi | Lỗi kiểu dữ liệu | Đổi thành **ports: ["127.0.0.1:8080:80"]** |
| **D** | Chuyển **backend: {}** vào dưới **services.web** | Lỗi sai cấp cấu trúc | Định nghĩa lại ở **networks.backend** top-level |
| **E** | Đổi tên mạng web dùng thành **backned** | Lỗi tham chiếu network | Dùng lại **backend** |
| **F** | Thêm **version: "3.8"** ở top-level | Có thể có cảnh báo **obsolete** | Xóa **version** nếu không phụ thuộc công cụ cũ |
| **G** | Đổi port host 8080 thành biểu thức **${WEB_PORT:?WEB_PORT is required}** khi chưa đặt biến | Lỗi nội suy biến bắt buộc | Đặt **WEB_PORT** hợp lệ hoặc sử dụng mặc định có chủ đích |

**Lưu ý ở lượt A:** nếu xóa dấu **:** mà vô tình tạo một YAML vẫn hợp lệ theo cách diễn giải khác, thông báo có thể ở lớp schema; hãy đọc cấu trúc thực tế thay vì dựa vào giả định. Ở lượt G, cần chắc chắn biến **WEB_PORT** không được đặt trong shell hoặc .env; nếu biến đã tồn tại, lỗi sẽ không xảy ra.

Lượt kết thúc, khôi phục cấu hình chuẩn và kiểm tra:

~~~bash
docker compose config --quiet
docker compose config --services
docker compose up -d
docker compose ps
docker compose down
~~~

Nếu môi trường cho phép chạy container và cổng 8080 đang trống, **web** phục vụ Nginx trên **http://127.0.0.1:8080**. Service **cache** dùng network chung và volume **cache_data**. **docker compose down** mặc định giữ named volume; **không** dùng **down -v** chỉ để kiểm tra lỗi schema vì tùy chọn này có thể xóa dữ liệu volume.

### 14. Bảng tra nhanh từ thông báo tới hành động

| Thông báo hoặc dấu hiệu | Hiểu thế nào? | Hành động đầu tiên |
|---|---|---|
| **mapping values are not allowed**, **could not find expected ...** | YAML parser không đọc được cấu trúc | Kiểm tra dấu **:**, thụt dòng, dấu nháy quanh vị trí lỗi |
| **Additional property X is not allowed** | Thuộc tính **X** sai tên, sai cấp hoặc chưa được hỗ trợ | Đọc toàn bộ đường dẫn; so tên/cấp/phiên bản với Compose Specification |
| **unsupported config option for services...** | CLI không nhận thuộc tính ở vị trí chỉ định | Xác nhận dùng Compose v2, đúng tên khóa và phiên bản cần thiết |
| **must be a list / mapping / string** | Giá trị không đúng kiểu schema yêu cầu | Đổi kiểu YAML, không chỉ sửa tên khóa |
| **refers to undefined network / service / volume** | Tên tài nguyên được tham chiếu không trùng khai báo | So sánh tên hai bên và vị trí khai báo |
| **The ... variable is not set** | Biến dùng khi nội suy chưa được cung cấp | Kiểm tra shell, **.env**, giá trị mặc định và các tệp Compose |
| **version is obsolete** | Trường **version** mang tính lịch sử | Xóa trường nếu dự án dùng Compose v2 và không cần tương thích công cụ cũ |
| **port is already allocated** | Cấu hình được chấp nhận nhưng Docker không bind được cổng host | Xác định tiến trình chiếm cổng hoặc đổi cổng host |
| **unhealthy / exited** | Container hoặc healthcheck gặp lỗi runtime | **docker compose ps**, **docker compose logs**, kiểm tra lệnh/ứng dụng |

Khi gửi lỗi cho đồng đội, nên cung cấp **phiên bản Compose**, câu lệnh đã chạy, thông báo lỗi đầy đủ, đoạn cấu hình tối thiểu quanh thuộc tính bị lỗi và bước tái hiện. Loại bỏ mật khẩu, token, giá trị secret và dữ liệu nhạy cảm.

### 15. Câu hỏi tự kiểm tra

1. **Tại sao YAML có thể hợp lệ nhưng Compose vẫn báo lỗi?** Vì cú pháp YAML chỉ xác nhận cấu trúc dữ liệu; Compose còn yêu cầu tên khóa, vị trí và kiểu theo schema cũng như tham chiếu hợp lệ.
2. **Khi thấy Additional property ports is not allowed, có phải ports luôn sai?** Không. **ports** là khóa hợp lệ dưới một service, nhưng nếu được đặt nhầm ở top-level hoặc dưới nơi không chấp nhận nó thì đường dẫn schema vẫn có thể báo lỗi.
3. **Có nên đổi version từ "3.8" thành "2" để dùng một thuộc tính mới?** Không. Compose v2 hiện đại dựa trên Compose Specification và trường **version** top-level không phải công tắc chọn schema/tính năng.
4. **Trường x-custom có chạy cấu hình tùy ý cho container không?** Không. **x-** là extension field; chỉ việc chấp nhận cú pháp không tạo hành vi runtime tương ứng.
5. **Khi config --quiet thành công nhưng API không kết nối được Redis, cần làm gì?** Kiểm tra service đang chạy, network chung, hostname service, cổng nội bộ, healthcheck và log; đây thường là lỗi vận hành/kết nối, không còn là lỗi schema đơn thuần.
6. **Tại sao cần xem kết quả hợp nhất nhiều tệp?** Vì cấu hình hiệu lực có thể thay đổi sau khi kết hợp các tệp **-f** và nội suy biến; kiểm tra riêng một tệp có thể không phản ánh stack thực sự được chạy.

**Tiêu chí hoàn thành:** người học xử lý được từng lỗi trong bài thực hành bằng **docker compose config --quiet**, giải thích đúng parser/schema/tham chiếu/phiên bản/runtime và có thể trả lại một **compose.yaml** hợp lệ, rõ cấu trúc, không thay đổi hoặc xóa volume chỉ vì lỗi ở khâu kiểm tra cấu hình.

Kỹ năng đọc lỗi schema giúp đội ngũ DevOps sửa các tệp Compose có hệ thống, đặc biệt khi mở rộng stack nhiều service, network, volume, biến môi trường, healthcheck và secrets qua nhiều môi trường phát triển và kiểm thử tích hợp.
