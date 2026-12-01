# Đối chiếu cơ chế secret giữa container chạy trực tiếp và Compose

## Bối cảnh và mục tiêu

Ứng dụng trong container thường cần thông tin nhạy cảm để kết nối database, xác thực với API, ký token hoặc truy cập dịch vụ bên ngoài. Dữ liệu có thể là mật khẩu, access token, private key, certificate hoặc credential. Nếu đưa trực tiếp vào image hay Dockerfile, giá trị có thể tồn tại trong image layer, build metadata, lịch sử lệnh hoặc registry lâu hơn thời gian dự kiến.

Khi chạy một container trực tiếp, người vận hành thường truyền biến môi trường hoặc mount file từ host. Với Docker Compose, có thể khai báo secret ở cấp project và chỉ cấp cho những service cần dùng. Trong Docker Swarm, secret là tài nguyên được quản lý riêng và được cấp cho service qua control plane của Swarm. Các cơ chế này có cách lưu trữ, phân phối, cấp quyền và vòng đời khác nhau.

Điểm cần phân biệt là cách khai báo secret trong Compose không tự động có cùng mức bảo vệ với Swarm secret. Khi chạy docker compose up trên một host, secret nguồn dạng file thường được triển khai bằng bind mount read-only từ host vào container. Swarm secret được quản lý bởi Swarm và phân phối cho task theo cơ chế riêng. Cần xác định đúng chế độ triển khai trước khi đánh giá cách bảo vệ dữ liệu.

Bài học thuộc chương **Cấu hình runtime và quản lý thông tin nhạy cảm** của module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**. Module giúp người học hiểu cách container đóng gói và cô lập ứng dụng qua image, layers, runtime, namespaces và cgroups; đồng thời thực hành xây dựng, phân phối, chạy image, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai.

Sau bài học, người học có thể:

- Phân biệt biến môi trường, bind-mounted secret file, Compose secrets và Swarm secrets.
- Truyền secret vào container chạy trực tiếp bằng file mount read-only.
- Hiểu giới hạn bảo mật của tùy chọn -e và --env-file.
- Khai báo secret trong Compose và chỉ cấp cho service cần sử dụng.
- Phân biệt docker compose up với triển khai service trên Docker Swarm.
- Dùng Docker Swarm secret qua docker secret và docker service.
- Nhận biết khác biệt trong cơ chế secret của Podman và Compose provider.
- Quản lý quyền file, UID/GID, đường dẫn mount và quyền đọc secret.
- Thiết kế quy trình cấp phát, thay mới, thu hồi và backup secret.
- Tránh đưa secret vào image, source control, command history và log.

## Secret là gì và cần bảo vệ điều gì?

Secret là dữ liệu mà người không được phép biết có thể dùng để truy cập tài nguyên hoặc giả mạo danh tính. Ví dụ:

- Mật khẩu database.
- API key hoặc OAuth client secret.
- Token truy cập registry hoặc dịch vụ cloud.
- Private key TLS hoặc SSH.
- Certificate và dữ liệu xác thực client.
- Khóa mã hóa dùng để bảo vệ dữ liệu ứng dụng.

Một cơ chế secret cần giải quyết nhiều giai đoạn:

1. **Nguồn lưu trữ:** secret được giữ ở đâu trước khi container chạy?
2. **Cấp phát:** chỉ workload hoặc service được phép mới nhận được secret.
3. **Trong container:** ứng dụng đọc secret qua file hay biến môi trường?
4. **Quyền truy cập:** user nào được đọc file hoặc giá trị?
5. **Quan sát và ghi log:** secret có bị lộ qua inspect, process listing, log hoặc crash dump không?
6. **Vòng đời:** làm mới, xoay vòng, thu hồi và xóa secret như thế nào?

Không có một cách truyền secret duy nhất phù hợp cho mọi môi trường. Cần phân biệt khả năng của container engine, Compose implementation và nền tảng orchestration đang dùng.

## Các cách truyền secret khi chạy container trực tiếp

### Truyền bằng biến môi trường

Có thể truyền một biến khi tạo container:

    docker run -d \
      --name api \
      -e DB_PASSWORD="example-value" \
      my-api:1.0

Hoặc dùng file môi trường:

    docker run -d \
      --name api \
      --env-file ./app.env \
      my-api:1.0

Cách này đơn giản và được nhiều framework hỗ trợ. Ứng dụng có thể đọc DB_PASSWORD từ environment mà không cần thay đổi cách khởi tạo.

Tuy nhiên, biến môi trường không phải một kho secret chuyên dụng:

- Giá trị có thể xuất hiện trong cấu hình container mà docker inspect trả về.
- Process có thể để lộ environment qua /proc hoặc công cụ chẩn đoán, tùy quyền truy cập và hệ điều hành.
- Giá trị có thể bị ghi vào log khi ứng dụng in toàn bộ environment.
- File app.env vẫn là file chứa secret trên host; cần bảo vệ quyền đọc và không commit vào source control.
- Giá trị có thể xuất hiện trong shell history nếu được gõ trực tiếp trên command line.
- Công cụ CI/CD có thể lưu command hoặc biến môi trường trong log nếu cấu hình không cẩn thận.

--env-file giúp quản lý nhiều biến thuận tiện hơn, nhưng không mã hóa file và không tự tạo cơ chế phân quyền secret. Nó là cách nạp environment, không phải secret manager.

Nếu dùng environment, hãy lấy giá trị từ secret store của nền tảng, giới hạn người có quyền inspect container, tránh in environment và đặt chính sách log phù hợp.

### Mount file secret từ host

Một cách khác là lưu secret trong file trên host và mount file vào container ở chế độ chỉ đọc:

    docker run -d \
      --name api \
      --mount type=bind,source=/srv/app-secrets/db_password,target=/run/secrets/db_password,readonly \
      my-api:1.0

Ứng dụng đọc nội dung từ đường dẫn:

    /run/secrets/db_password

Ưu điểm:

- Giá trị không cần xuất hiện trong environment của process.
- Có thể cấp riêng từng file cho từng container.
- Có thể dùng quyền file trên host để giới hạn người đọc.
- Mount readonly ngăn ứng dụng ghi đè file secret qua mount đó.
- Secret không cần được đóng gói vào image.

Những giới hạn cần hiểu:

- File nguồn vẫn tồn tại trên host và cần được bảo vệ.
- Người có quyền quản trị host hoặc quyền điều khiển Docker daemon có thể truy cập dữ liệu.
- Bind mount phụ thuộc đường dẫn host và cách host chia sẻ filesystem với Docker Desktop.
- Cần bảo đảm UID/GID của process trong container có quyền đọc file sau khi xét user namespace và mapping.
- Nếu thay nội dung file bằng cách thay thế inode, hành vi quan sát thay đổi có thể khác với việc ghi đè file hiện tại; cần có quy trình restart/recreate hoặc reload phù hợp.

Dùng --mount thường thể hiện rõ source, target và chế độ read-only. Source phải tồn tại và là đúng file cần mount. Tránh mount cả thư mục chứa nhiều secret nếu container chỉ cần một hoặc hai giá trị.

### Kiểm tra quyền đọc trong container

Giả sử ứng dụng chạy bằng UID 10001:

    docker run -d \
      --name api \
      --user 10001:10001 \
      --mount type=bind,source=/srv/app-secrets/db_password,target=/run/secrets/db_password,readonly \
      my-api:1.0

File nguồn cần có owner, group và mode cho phép UID/GID tương ứng đọc. Ví dụ, nếu file trên host chỉ cho owner đọc nhưng owner ID không ánh xạ tới UID 10001 trong container, ứng dụng có thể nhận Permission denied.

Kiểm tra:

    docker exec api id
    docker exec api ls -l /run/secrets
    docker exec api sh -c 'test -r /run/secrets/db_password'

Không in nội dung secret ra terminal chỉ để kiểm tra. Kiểm tra quyền đọc bằng test -r, hoặc để ứng dụng thực hiện thao tác xác thực thử nghiệm không ghi secret vào log.

### Hạn chế của container chạy trực tiếp với Docker

Docker Engine không cung cấp cùng giao diện secret resource cho lệnh docker run độc lập như cách Docker Swarm cấp secret cho service. Với container chạy trực tiếp, cách phổ biến là mount file từ host hoặc truyền environment. Nếu muốn dùng Swarm secret, workload cần được triển khai dưới dạng Swarm service.

Không nên nhầm RUN --mount=type=secret trong Dockerfile BuildKit với secret runtime. Build secret chỉ tồn tại trong một build step và phục vụ quá trình build; nó không tự được chuyển vào container sau khi image được tạo.

## Docker Compose secrets

### Khai báo secret ở cấp project

Compose cho phép khai báo secret ở top-level và cấp secret cho từng service. Ví dụ:

    services:
      api:
        image: my-api:1.0
        secrets:
          - db_password
        environment:
          DB_PASSWORD_FILE: /run/secrets/db_password

    secrets:
      db_password:
        file: ./secrets/db_password.txt

Trong ví dụ, secret có tên db_password. Service api được cấp secret này. Theo quy ước mặc định, file secret xuất hiện trong container tại:

    /run/secrets/db_password

Biến DB_PASSWORD_FILE chỉ truyền đường dẫn file cho ứng dụng. Ứng dụng cần hỗ trợ cách đọc file secret tương ứng. Nhiều image chính thức dùng quy ước biến *_FILE, nhưng đây là quy ước của ứng dụng/image, không phải tự động áp dụng cho mọi phần mềm.

Compose không tự cấp mọi secret khai báo ở top-level cho tất cả service. Chỉ service liệt kê secret trong phần secrets mới được gắn secret đó.

### File source trong Compose local

Khi chạy:

    docker compose up -d

với Docker Compose trên một host, secret khai báo bằng file thường được triển khai dưới dạng file mount read-only từ host vào container. Cơ chế này thuận tiện để quản lý cấu hình theo project, nhưng file nguồn vẫn nằm trên host.

Vì vậy, cần bảo vệ:

- File trong thư mục secrets/.
- Quyền đọc của user chạy Docker Compose.
- Backup và đồng bộ thư mục secret.
- Quyền truy cập repository và CI runner.
- Log của Compose và ứng dụng.
- Quy trình thay file và recreate/restart service.

Local Compose secrets giúp khai báo secret theo service và đường dẫn chuẩn, nhưng không tự mã hóa file nguồn trên host hay cung cấp đầy đủ tính năng quản lý secret phân tán của Swarm.

### Cấp secret cho từng service

Ví dụ ứng dụng API cần database password, còn web frontend không cần:

    services:
      web:
        image: my-web:1.0
        ports:
          - "8080:80"

      api:
        image: my-api:1.0
        secrets:
          - db_password
        environment:
          DB_PASSWORD_FILE: /run/secrets/db_password

      database:
        image: postgres:16
        secrets:
          - db_password
        environment:
          POSTGRES_PASSWORD_FILE: /run/secrets/db_password

    secrets:
      db_password:
        file: ./secrets/db_password.txt

Trong ví dụ, chỉ api và database được cấp secret. web không được gắn file đó. Cách khai báo theo service giúp giảm phạm vi workload có thể đọc credential.

Cần kiểm tra image database thực sự hỗ trợ biến POSTGRES_PASSWORD_FILE. Nếu image hoặc ứng dụng không hỗ trợ, phải dùng entrypoint hoặc cấu hình đọc file phù hợp; chỉ khai báo secret không tự khiến phần mềm đọc nó.

### Đặt target và quyền truy cập

Có thể chỉ định target trong service:

    services:
      api:
        image: my-api:1.0
        secrets:
          - source: db_password
            target: database_password

    secrets:
      db_password:
        file: ./secrets/db_password.txt

Secret được mount theo target đã chọn, mặc định dưới /run/secrets/. Đường dẫn chính xác cần thống nhất với cấu hình ứng dụng.

Compose Specification có các thuộc tính uid, gid, mode cho secret. Tuy nhiên, với Docker Compose local khi nguồn là file, việc triển khai qua bind mount có thể khiến các thuộc tính này không được áp dụng như mong đợi trên mọi nền tảng. Hãy kiểm tra implementation và quyền file nguồn trên host; không dựa duy nhất vào mode trong YAML để bảo đảm quyền truy cập.

### Nguồn secret từ environment

Compose Specification cũng định nghĩa nguồn secret lấy từ biến môi trường trong môi trường chạy Compose ở những implementation hỗ trợ:

    secrets:
      api_token:
        environment: API_TOKEN

    services:
      api:
        image: my-api:1.0
        secrets:
          - api_token

Secret vẫn được cấp cho service theo cơ chế secret mount mà implementation hỗ trợ. Giá trị nguồn vẫn phải được quản lý an toàn trong môi trường của tiến trình Compose. Không đưa literal token vào file YAML hoặc commit file .env chứa giá trị thật.

Khả năng hỗ trợ environment cho secret phụ thuộc phiên bản Compose/provider. Xác nhận bằng tài liệu và kiểm tra cấu hình thực tế trước khi dùng trong pipeline.

## Docker Compose local khác Docker Swarm secret

Đây là khác biệt quan trọng nhất khi đối chiếu hai cách triển khai.

| Tiêu chí | Docker Compose local (docker compose up) | Docker Swarm service secret |
|---|---|---|
| Đối tượng triển khai | Container do Compose quản lý trên engine/host | Service và task trong Swarm |
| Khai báo | Top-level secrets, service chọn secret | docker secret create, service tham chiếu secret |
| Nguồn file | Thường bind mount file từ host | Secret được nạp vào Swarm manager |
| Phân phối | Phụ thuộc host và file source | Swarm phân phối đến node chạy task theo control plane |
| Lưu trữ | File nguồn vẫn nằm trên host | Secret được quản lý trong Swarm; dữ liệu trong Raft log được mã hóa |
| Trong container | File secret read-only theo Compose implementation | File dưới /run/secrets trong task |
| Phạm vi cấp quyền | Service khai báo secret trong Compose | Service được cấu hình sử dụng secret |
| Thu hồi/cập nhật | Thay file và cập nhật container theo quy trình Compose | Secret object bất biến; tạo secret mới và cập nhật service |
| Phạm vi | Thường một host/project | Nhiều node trong Swarm |

Docker Swarm secret được thiết kế để quản lý dữ liệu nhạy cảm cho service. Secret được mã hóa trong Raft log và truyền qua kênh bảo mật của Swarm; trên Linux, secret được mount vào task trong filesystem ở bộ nhớ. Cần bảo vệ manager, node, backup và quyền truy cập control plane vì người có quyền quản trị phù hợp vẫn có thể cấp hoặc đọc secret.

Compose local secrets có cú pháp tương tự nhưng không nên suy ra cùng bảo đảm mã hóa/lưu trữ. Khi dùng docker compose up, hãy coi file nguồn là dữ liệu nhạy cảm trên host và quản lý quyền file, backup, CI và host security tương ứng.

### Tạo Swarm secret

Tạo secret từ file:

    docker secret create db_password ./secrets/db_password.txt

Hoặc đọc từ standard input:

    printf '%s' "$DB_PASSWORD" | docker secret create db_password -

Tên secret trong Swarm phải duy nhất trong phạm vi cluster. Nội dung secret được quản lý bởi Swarm; secret object không thể chỉnh sửa tại chỗ sau khi tạo.

Kiểm tra danh sách và metadata:

    docker secret ls
    docker secret inspect db_password

Inspect hiển thị metadata, không trả lại giá trị secret. Đây là chủ ý để tránh lộ nội dung qua lệnh inspect.

### Cấp secret cho Swarm service

Ví dụ tạo service:

    docker service create \
      --name api \
      --secret db_password \
      my-api:1.0

Secret mặc định được mount tại /run/secrets/db_password. Có thể đổi target và quyền theo tùy chọn secret của service:

    docker service create \
      --name api \
      --secret source=db_password,target=database_password,mode=0400 \
      my-api:1.0

Ứng dụng đọc file tại target được chỉ định. Quyền file cần phù hợp với user chạy tiến trình trong container và cấu hình của service.

### Cập nhật secret trong Swarm

Swarm secret là immutable. Không sửa nội dung của secret object đang tồn tại. Quy trình xoay vòng thường là:

1. Tạo secret mới với tên/version mới.
2. Cập nhật service để tham chiếu secret mới.
3. Chờ task mới chạy và kiểm tra ứng dụng kết nối thành công.
4. Xác nhận task cũ không còn cần secret cũ.
5. Xóa secret cũ khi không còn service nào tham chiếu và chính sách retention cho phép.

Ví dụ:

    docker secret create db_password_v2 ./secrets/db_password_v2.txt

    docker service update \
      --secret-rm db_password \
      --secret-add source=db_password_v2,target=db_password \
      api

Tên file bên trong container có thể giữ ổn định là db_password dù tên object Swarm đã đổi thành db_password_v2. Điều này giúp ứng dụng không cần đổi đường dẫn khi xoay vòng secret.

Không xóa secret cũ trước khi service đã chuyển thành công. Nếu service vẫn tham chiếu secret, engine sẽ từ chối hoặc rollout sẽ không đạt trạng thái mong muốn.

## So sánh trực tiếp: container chạy độc lập và Compose

### Cùng một ứng dụng đọc secret bằng file

Một cách thiết kế dễ chuyển giữa môi trường là để ứng dụng đọc secret từ file. Khi chạy trực tiếp, mount file host:

    docker run -d \
      --name api \
      --mount type=bind,source=/srv/app-secrets/db_password,target=/run/secrets/db_password,readonly \
      -e DB_PASSWORD_FILE=/run/secrets/db_password \
      my-api:1.0

Khi dùng Compose local:

    services:
      api:
        image: my-api:1.0
        secrets:
          - db_password
        environment:
          DB_PASSWORD_FILE: /run/secrets/db_password

    secrets:
      db_password:
        file: ./secrets/db_password

Khi dùng Swarm:

    docker service create \
      --name api \
      --secret source=db_password,target=db_password \
      -e DB_PASSWORD_FILE=/run/secrets/db_password \
      my-api:1.0

Ứng dụng giữ cùng đường dẫn và cách đọc file. Phần khác nhau nằm ở cách secret được tạo, lưu trữ, phân phối và cấp quyền ở tầng triển khai.

### Bảng chọn theo tình huống

| Tình huống | Cách phù hợp để cân nhắc |
|---|---|
| Một container chạy thử trên máy developer | Bind mount file riêng, read-only; dùng secret giả cho môi trường lab |
| Chạy container độc lập trên host có secret file được quản lý | Bind mount file read-only và kiểm soát quyền host |
| Nhiều service trong một project Compose local | Compose secrets, khai báo file source và cấp cho từng service |
| Triển khai service trên Docker Swarm | Swarm secrets qua docker secret và docker service |
| Cần secret từ cloud secret manager | Dùng integration/agent hoặc quy trình cấp phát được nền tảng hỗ trợ |
| Cần xoay vòng credential | Tạo version mới, cập nhật workload, xác minh rồi thu hồi version cũ |

Không nên dùng một file .env chứa credential lâu dài rồi coi nó tương đương secret manager. .env phù hợp cho cấu hình local và interpolation, nhưng file vẫn cần được bảo vệ như dữ liệu nhạy cảm.

## Podman secrets và Compose provider

Podman có lệnh quản lý secret riêng:

    podman secret create db_password ./secrets/db_password.txt
    podman secret ls
    podman secret inspect db_password

Có thể cấp secret cho container:

    podman run -d \
      --name api \
      --secret db_password \
      my-api:1.0

Theo cấu hình mặc định, secret thường được đưa vào container dưới dạng file ở /run/secrets/. Podman hỗ trợ các tùy chọn về target, UID/GID, mode và loại mount tùy phiên bản. Kiểm tra podman run --help và tài liệu phiên bản đang cài trước khi dựa vào một tùy chọn cụ thể.

Podman secret có vòng đời và backend lưu trữ riêng; không nên mặc định mức bảo vệ at-rest giống Swarm secret. Hãy kiểm tra driver, storage rootless/rootful và cách hệ điều hành bảo vệ dữ liệu secret.

Lệnh podman compose là wrapper gọi một Compose provider bên ngoài, chẳng hạn docker-compose hoặc podman-compose. Hỗ trợ secret và cách triển khai có thể phụ thuộc provider, phiên bản và backend. Cần xác minh implementation thực tế thay vì giả định mọi cấu hình Compose secrets chạy giống hệt Docker Compose.

## Quyền truy cập, user và filesystem

### Chạy non-root

Ứng dụng nên chạy với user không đặc quyền nếu có thể. Secret file cần được đọc bởi UID/GID của ứng dụng mà không mở rộng quyền cho user không liên quan.

Ví dụ Dockerfile:

    FROM alpine:3.20
    RUN addgroup -S -g 10001 app \
      && adduser -S -D -H -u 10001 -G app app
    USER 10001:10001
    CMD ["/app/server"]

Nếu secret mount có mode chỉ owner root đọc, process UID 10001 có thể không truy cập được. Cần thiết kế ownership/mode phù hợp với engine và nguồn secret, đồng thời tránh chmod rộng như 0644 cho file chứa mật khẩu.

### Read-only mount

Khi ứng dụng chỉ cần đọc secret, mount ở chế độ read-only. Điều này hạn chế ứng dụng sửa nội dung secret qua mount nhưng không ngăn tiến trình đọc và gửi nội dung ra ngoài nếu ứng dụng bị xâm nhập.

Read-only không thay thế authentication, network policy hoặc giới hạn quyền của process.

### Không ghi secret ra log

Các lỗi thường gây lộ secret:

- In toàn bộ environment khi startup.
- Log request header có Authorization.
- In nội dung file secret khi cấu hình sai.
- Đưa secret vào exception message.
- Ghi secret vào crash dump hoặc diagnostic bundle.
- Truyền secret như argument của process nếu công cụ giám sát có thể đọc command line.

Hãy log tên secret, trạng thái đã nạp hoặc mã lỗi đã được làm sạch; không log giá trị thực.

## Không đưa runtime secret vào image

Không viết secret trong Dockerfile:

    ENV DB_PASSWORD=real-password

Không copy file secret vào image:

    COPY secrets/db_password /run/secrets/db_password

Không truyền secret qua build argument thông thường:

    ARG DB_PASSWORD

Các cách này có thể để secret trong image history, layer, build metadata, cache hoặc registry. Việc xóa file ở một layer sau không xóa nội dung đã được lưu ở layer trước.

Nếu build step cần credential để tải private dependency, dùng BuildKit secret mount:

    # syntax=docker/dockerfile:1
    RUN --mount=type=secret,id=npm_token \
        NPM_TOKEN="$(cat /run/secrets/npm_token)" npm ci

Build secret chỉ được cấp trong build step và không tự xuất hiện trong image cuối nếu Dockerfile không chủ động ghi nó vào output. Đây là cơ chế build-time; runtime secret cần được cấp riêng khi chạy container.

## Quản lý vòng đời và xoay vòng secret

### Tạo và phân phối

Một quy trình quản lý secret nên:

1. Sinh secret bằng nguồn ngẫu nhiên hoặc hệ thống cấp credential.
2. Lưu trong secret manager hoặc kho được bảo vệ.
3. Cấp quyền tối thiểu cho người hoặc pipeline cần triển khai.
4. Truyền secret đến host/engine bằng kênh được bảo vệ.
5. Chỉ cấp cho service cần sử dụng.
6. Kiểm tra ứng dụng đọc secret mà không in nội dung ra log.

### Xoay vòng secret cho container trực tiếp

Với bind mount file, có thể cập nhật file nguồn theo quy trình atomic replacement hoặc tạo file version mới rồi cập nhật mount. Tuy nhiên, ứng dụng có thể giữ credential trong memory hoặc connection pool. Thay file không nhất thiết làm ứng dụng tự nạp lại giá trị.

Một quy trình an toàn:

- Cấp credential mới ở hệ thống đích.
- Cập nhật file nguồn hoặc mount sang file mới.
- Restart/recreate container hoặc yêu cầu ứng dụng reload theo khả năng hỗ trợ.
- Xác nhận kết nối mới thành công.
- Thu hồi credential cũ sau khi không còn client sử dụng.

Với environment variable, muốn đổi giá trị thường phải tạo container mới với environment mới. Thay file --env-file trên host không tự cập nhật environment của container đang chạy.

### Xoay vòng secret trong Compose

Với file-backed Compose secret, cập nhật file nguồn không bảo đảm mọi process bên trong container sẽ tự đọc lại giá trị. Tùy cách mount, thay thế file hoặc inode có thể không được container nhìn thấy như dự kiến. Hãy dùng quy trình recreate/redeploy service và xác minh đường dẫn, quyền file cùng trạng thái ứng dụng.

Có thể version hóa secret source:

    secrets:
      db_password_v2:
        file: ./secrets/db_password_v2.txt

    services:
      api:
        image: my-api:1.0
        secrets:
          - db_password_v2
        environment:
          DB_PASSWORD_FILE: /run/secrets/db_password_v2

Sau khi rollout thành công, xóa tham chiếu secret cũ khỏi cấu hình và thu hồi file cũ theo chính sách.

### Xóa và thu hồi

Xóa file khỏi thư mục dự án không tự xóa mọi bản sao đã được backup, cache, đồng bộ hoặc lưu trong hệ thống CI. Thu hồi credential ở hệ thống đích là bước cần thiết để ngăn giá trị cũ tiếp tục được sử dụng.

Đối với Swarm, tạo secret mới và cập nhật service vì secret object bất biến. Chỉ xóa secret cũ sau khi xác nhận không còn service tham chiếu và rollout hoàn tất.

## Bài thực hành: cùng ứng dụng, hai cách cấp secret

Mục tiêu là chạy cùng một ứng dụng demo đọc password từ file, trước bằng docker run với bind mount, sau bằng Compose secrets. Dùng secret giả trong lab; không dùng mật khẩu production.

### Bước 1: Tạo file secret giả

Tạo thư mục:

    mkdir -p secrets
    printf '%s' 'lab-only-password' > secrets/db_password.txt

Giới hạn quyền file trên Linux:

    chmod 600 secrets/db_password.txt

Thư mục và file phải được đặt ở vị trí phù hợp với Docker daemon và quyền truy cập của user chạy lệnh. Không commit file này vào Git. Thêm thư mục secrets/ vào .gitignore của dự án.

### Bước 2: Chuẩn bị ứng dụng đọc file

Ứng dụng demo cần đọc đường dẫn trong DB_PASSWORD_FILE. Pseudocode:

    secret_path = getenv("DB_PASSWORD_FILE")
    password = read_file(secret_path)
    connect_database(password)

Không log biến password hoặc nội dung file. Nếu ứng dụng không có hỗ trợ _FILE, hãy cấu hình code hoặc entrypoint đọc file và chuyển giá trị vào client database trong memory.

### Bước 3: Chạy trực tiếp bằng bind mount

    docker run --rm \
      --name secret-direct \
      --mount type=bind,source="$PWD/secrets/db_password.txt",target=/run/secrets/db_password,readonly \
      -e DB_PASSWORD_FILE=/run/secrets/db_password \
      my-api:1.0

Ứng dụng đọc secret từ file mount. Kiểm tra log chỉ nên cho biết đã đọc được file hoặc kết nối thành công; không in password.

Nếu process chạy non-root và không đọc được file, kiểm tra quyền file trên host, UID/GID container và mapping của Docker Desktop/rootless.

### Bước 4: Khai báo Compose secret

Tạo compose.yaml:

    services:
      api:
        image: my-api:1.0
        secrets:
          - db_password
        environment:
          DB_PASSWORD_FILE: /run/secrets/db_password

    secrets:
      db_password:
        file: ./secrets/db_password.txt

Chạy:

    docker compose config
    docker compose up -d
    docker compose ps
    docker compose logs api

Lệnh config giúp kiểm tra cấu trúc Compose đã được resolve. Không đưa giá trị secret vào YAML hoặc command interpolation. Xác nhận service api được gắn secret và ứng dụng đọc đúng đường dẫn.

### Bước 5: Kiểm tra mount mà không in secret

    docker compose exec api sh -c 'test -r /run/secrets/db_password'

Có thể inspect cấu hình mount qua container metadata. Không chạy cat /run/secrets/db_password trong log dùng chung hoặc terminal được ghi lại nếu nội dung là credential thật.

### Bước 6: Thử giới hạn quyền service

Tạo thêm service web không khai báo secrets. Kiểm tra container web không có file /run/secrets/db_password. Điều này minh họa secret chỉ được cấp cho service liệt kê nó.

### Bước 7: Dọn lab

    docker compose down

Không thêm -v nếu project có volume chứa dữ liệu cần giữ. Xóa file secret giả sau khi không còn cần:

    rm -f secrets/db_password.txt

Việc xóa file lab không thay thế quy trình thu hồi credential thật ở hệ thống đích.

## Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu chính xác |
|---|---|
| --env-file là secret manager | Đây là file nạp environment; file và giá trị vẫn cần được bảo vệ |
| Biến môi trường an toàn hơn file | Environment có thể lộ qua inspect, process diagnostics hoặc log |
| Docker Compose secrets luôn được mã hóa như Swarm secrets | Local Compose file source thường được triển khai bằng bind mount từ host |
| Khai báo secret top-level tự cấp cho mọi service | Mỗi service phải liệt kê secret cần sử dụng |
| EXPOSE hoặc secrets tự làm ứng dụng đọc credential | Ứng dụng phải đọc đúng đường dẫn hoặc biến cấu hình |
| Secret mount read-only ngăn ứng dụng làm lộ secret | Read-only chỉ ngăn ghi qua mount; process vẫn có thể đọc và gửi dữ liệu |
| Sửa file secret trên host luôn cập nhật process đang chạy | Ứng dụng có thể giữ giá trị trong memory; cần reload/restart theo quy trình |
| Xóa secret file là đã thu hồi credential | Cần thu hồi hoặc rotate credential ở hệ thống đích và kiểm tra bản sao |
| BuildKit secret là runtime secret | Build secret chỉ tồn tại trong build step; runtime cần cơ chế cấp riêng |
| Podman Compose luôn có hành vi giống Docker Compose | Provider và backend có thể khác; cần kiểm tra phiên bản và implementation |

## Ghi nhớ

Khi chạy container trực tiếp, cách phổ biến để cấp secret là truyền environment hoặc bind mount file từ host. Environment thuận tiện nhưng có thể lộ qua inspect, process diagnostics và log. File mount read-only giúp ứng dụng đọc secret qua đường dẫn mà không đóng gói giá trị vào image, nhưng file nguồn và quyền host vẫn phải được bảo vệ.

Docker Compose cho phép khai báo secret ở top-level và cấp riêng cho từng service. Với docker compose up local, file source thường được mount từ host vào /run/secrets; cú pháp Compose không tự tạo ra mức bảo vệ at-rest giống Docker Swarm. Swarm secret được quản lý qua docker secret, cấp cho service và phân phối theo cơ chế bảo mật của cluster; secret object bất biến nên cần tạo version mới khi xoay vòng.

Dùng một giao diện ứng dụng đọc secret từ file giúp chuyển đổi giữa direct run, Compose và Swarm dễ hơn. Hãy quản lý quyền UID/GID, mount read-only, log, backup, rotation và thu hồi ở từng lớp. Không đưa runtime secret vào Dockerfile, image layer, source control hoặc command history; chỉ cấp dữ liệu nhạy cảm cho đúng service cần dùng và xác minh ứng dụng đã nạp secret mà không tiết lộ nội dung.
