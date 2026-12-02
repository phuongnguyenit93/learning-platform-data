# Thực hành ghép ứng dụng, cơ sở dữ liệu và mạng riêng bằng Compose

Trong chương **Chạy ứng dụng nhiều container bằng Docker Compose**, một hệ thống thường gồm nhiều thành phần có trách nhiệm khác nhau: ứng dụng xử lý nghiệp vụ, cơ sở dữ liệu lưu trạng thái và các dịch vụ hỗ trợ. Docker Compose mô tả các thành phần này trong một file cấu hình, tạo network để chúng giao tiếp, mount volume để lưu dữ liệu và điều khiển vòng đời của cả stack bằng một nhóm lệnh thống nhất.

Với module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**, người học cần hiểu cách container đóng gói và cô lập ứng dụng thông qua image, layers, runtime, namespaces và cgroups; đồng thời thực hành xây dựng, phân phối và chạy image, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai. Bài học xây dựng một stack mẫu gồm API được build từ Dockerfile và PostgreSQL dùng image có sẵn. API và database giao tiếp qua mạng backend riêng; chỉ API công bố cổng ra host; dữ liệu database được giữ trong named volume.

Sau bài học, người học có thể:

- Mô hình hóa ứng dụng, database, network và volume trong một Compose project.
- Kết hợp service build từ Dockerfile với service dùng image có sẵn.
- Tạo mạng riêng để giới hạn thành phần có thể truy cập database.
- Dùng service name làm hostname thông qua DNS nội bộ của Compose.
- Giữ dữ liệu database trong named volume qua vòng đời container.
- Quản lý thông tin xác thực bằng secret mount phù hợp với môi trường.
- Khai báo healthcheck và điều kiện khởi động theo trạng thái sẵn sàng.
- Khởi chạy, kiểm tra, cập nhật, dừng và dọn stack mà không vô tình xóa dữ liệu.

## 1. Mô hình ứng dụng nhiều container

Một ứng dụng web đơn giản có thể được chia thành:

- **API:** xử lý request, nghiệp vụ và truy vấn dữ liệu.
- **Database:** lưu dữ liệu có trạng thái, ví dụ PostgreSQL.
- **Network:** cung cấp kết nối riêng giữa các service.
- **Volume:** giữ dữ liệu database bên ngoài writable layer của container.

Mô hình thực hành:

~~~mermaid
flowchart LR
    CLIENT["Máy phát triển / client"] -->|"127.0.0.1:8080"| API["api container"]
    subgraph COMPOSE["Docker Compose project"]
        API --- FRONT["frontend network"]
        API --- BACK["backend network (internal)"]
        DB["db container"] --- BACK
        DB --- VOL[("database-data volume")]
    end
~~~

API tham gia cả frontend network và backend network. Cổng API được publish trên loopback của host để client phát triển truy cập. Database chỉ tham gia backend network, không publish port ra host. Volume được gắn vào thư mục dữ liệu của PostgreSQL.

Thiết kế này giảm số đường truy cập trực tiếp tới database. Các container không tham gia backend network không thể dùng DNS service name của database để kết nối qua mạng Compose đó.

## 2. Chuẩn bị cấu trúc dự án

Tổ chức thư mục ví dụ:

~~~text
catalog-stack/
  compose.yaml
  .env
  .gitignore
  secrets/
    db_password.txt
  api/
    Dockerfile
    .dockerignore
    package.json
    package-lock.json
    server.js
~~~

Trong bài thực hành:

- Thư mục api chứa source và Dockerfile của ứng dụng.
- compose.yaml mô tả các service, network, volume và secret.
- secrets/db_password.txt chứa mật khẩu dùng trong môi trường thực hành.
- .dockerignore giới hạn file được gửi vào build context.

Không commit mật khẩu thật, file .env chứa credential hoặc private key vào Git. Với môi trường production, dùng secret manager hoặc hệ thống cấp secret phù hợp với nền tảng triển khai.

## 3. Tạo Dockerfile cho API

Ví dụ dưới đây dùng Node.js để minh họa một service ứng dụng. Nếu dự án dùng Java, Go, Python hoặc runtime khác, thay Dockerfile và lệnh khởi chạy theo ứng dụng thực tế.

~~~dockerfile
FROM node:22-alpine

WORKDIR /app

COPY package*.json ./
RUN npm ci --omit=dev

COPY . .

ENV NODE_ENV=production
ENV PORT=8080

USER node

EXPOSE 8080
CMD ["node", "server.js"]
~~~

API cần:

- Lắng nghe trên 0.0.0.0 bên trong container để nhận kết nối qua container interface.
- Đọc hostname database từ biến môi trường DB_HOST.
- Dùng cổng nội bộ 5432 để kết nối PostgreSQL.
- Đọc password từ file secret được mount, nếu ứng dụng hỗ trợ cách cấu hình này.
- Có endpoint health như /health để kiểm tra tiến trình và dependency theo thiết kế của ứng dụng.

Nếu server chỉ bind 127.0.0.1 bên trong container, các container khác và port publishing có thể không truy cập được server đó. Hãy bind vào interface container phù hợp.

### Giới hạn build context

Tạo api/.dockerignore:

~~~text
node_modules
.git
.env
secrets
*.pem
*.key
coverage
dist
~~~

Danh sách cần điều chỉnh theo cấu trúc dự án. Mục tiêu là không gửi dependency đã cài trên host, file build output cũ hoặc credential không cần thiết vào builder.

## 4. Tạo file secret cho database

Tạo file mật khẩu cho môi trường thực hành:

~~~bash
mkdir -p secrets
printf '%s' 'replace-with-a-local-development-password' > secrets/db_password.txt
~~~

Trên Linux, giới hạn quyền đọc file:

~~~bash
chmod 600 secrets/db_password.txt
~~~

Trên Windows, dùng ACL của filesystem để giới hạn tài khoản được đọc file. File-backed secret trong Docker Compose được mount vào container theo cấu hình secret; cách lưu và bảo vệ file nguồn vẫn là trách nhiệm của người vận hành.

Thêm đường dẫn vào .gitignore:

~~~text
secrets/
.env
~~~

Compose secrets ở chế độ local thường lấy nguồn từ file và mount file đó vào service được cấp quyền sử dụng. Đây là cơ chế tiện cho phát triển và triển khai trên một Docker host; nó không tự biến file nguồn thành một secret manager tập trung.

## 5. Khai báo stack trong compose.yaml

Tạo compose.yaml:

~~~yaml
services:
  api:
    image: local/catalog-api:dev
    build:
      context: ./api
      dockerfile: Dockerfile
    environment:
      PORT: "8080"
      DB_HOST: db
      DB_PORT: "5432"
      DB_NAME: catalog
      DB_USER: catalog
      DB_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password
    ports:
      - "127.0.0.1:8080:8080"
    networks:
      - frontend
      - backend
    depends_on:
      db:
        condition: service_healthy
    restart: unless-stopped

  db:
    image: postgres:16
    environment:
      POSTGRES_DB: catalog
      POSTGRES_USER: catalog
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password
    volumes:
      - database-data:/var/lib/postgresql/data
    networks:
      - backend
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U catalog -d catalog"]
      interval: 5s
      timeout: 3s
      retries: 10
      start_period: 10s
    restart: unless-stopped

networks:
  frontend:
    driver: bridge
  backend:
    driver: bridge
    internal: true

volumes:
  database-data:

secrets:
  db_password:
    file: ./secrets/db_password.txt
~~~

Đây là cấu hình trung tâm của bài thực hành. Mỗi phần có vai trò riêng:

| Thành phần | Cấu hình | Mục đích |
|---|---|---|
| API image | image và build | Đặt tag image cục bộ và build từ Dockerfile |
| Database image | postgres:16 | Dùng image PostgreSQL đã phát hành |
| frontend | bridge | Kết nối API với client qua port publishing |
| backend | bridge, internal | Mạng riêng cho API và database |
| database-data | named volume | Giữ dữ liệu PostgreSQL |
| db_password | file-backed secret | Cấp password cho đúng service cần dùng |
| healthcheck | pg_isready | Kiểm tra PostgreSQL đã sẵn sàng nhận kết nối |

## 6. Hiểu hai mạng frontend và backend

Compose tạo network riêng cho project. Trong cấu hình trên:

- API tham gia frontend và backend.
- Database chỉ tham gia backend.
- Client từ host truy cập API qua port đã publish.
- API truy cập database qua hostname db trên backend network.
- Database không có port publishing và không được nối vào frontend network.

Backend có thuộc tính internal: true. Network này được tạo để cô lập kết nối ra ngoài network bên ngoài theo đặc tính của Docker Engine. Database vẫn giao tiếp được với API vì cả hai cùng tham gia backend.

Mạng frontend và backend không có nghĩa frontend là mạng Internet công khai. Port publishing trên API chỉ bind vào 127.0.0.1 của host trong ví dụ, nên chỉ host local truy cập được qua loopback. Nếu cần truy cập từ máy khác, phải thay bind address có chủ đích và điều chỉnh firewall.

### Service name là hostname

Compose cung cấp DNS nội bộ cho các service cùng network. Trong cấu hình trên, API dùng:

~~~text
DB_HOST=db
DB_PORT=5432
~~~

Tên db được phân giải tới địa chỉ container database trên backend network. Không dùng localhost để API kết nối database vì localhost trong API container là chính API container.

Không hard-code IP container. IP có thể thay đổi khi container được recreate; service name là tên ổn định trong phạm vi Compose network.

### Vì sao database không publish port?

Database chỉ cần nhận kết nối từ API trên backend network. Không khai báo:

~~~yaml
ports:
  - "5432:5432"
~~~

giúp tránh mở cổng database trực tiếp trên host. Nếu cần công cụ quản trị từ máy phát triển, có thể dùng một container client tham gia backend network hoặc tạm thời publish cổng chỉ trên loopback host trong môi trường kiểm soát.

## 7. Volume bảo vệ dữ liệu database

Trong service db:

~~~yaml
volumes:
  - database-data:/var/lib/postgresql/data
~~~

database-data là named volume do Compose quản lý. PostgreSQL ghi dữ liệu vào đường dẫn /var/lib/postgresql/data trong container; Docker lưu dữ liệu trên volume bên ngoài writable layer của container.

Khi container database được thay thế:

- Container cũ có thể bị xóa.
- Image PostgreSQL có thể được nâng cấp theo kế hoạch.
- Named volume database-data vẫn tồn tại nếu không bị xóa.
- Container mới gắn lại volume ở đúng destination để đọc dữ liệu.

Không thay đổi destination tùy tiện khi nâng cấp image. PostgreSQL image có thể có quy ước đường dẫn dữ liệu theo phiên bản; hãy kiểm tra tài liệu image và kế hoạch nâng cấp database trước khi đổi major version.

Kiểm tra volume:

~~~bash
docker compose exec db sh -c 'ls -ld /var/lib/postgresql/data'
docker volume ls
docker volume inspect project_database-data
~~~

Thay project bằng Compose project name thực tế. Tên volume thường có tiền tố project name; dùng docker volume ls hoặc docker compose config để xác định đúng tên.

## 8. Secret được cấp riêng cho API và database

Trong Compose, secret được khai báo ở cấp cao nhất:

~~~yaml
secrets:
  db_password:
    file: ./secrets/db_password.txt
~~~

Sau đó chỉ service cần đọc secret mới khai báo:

~~~yaml
secrets:
  - db_password
~~~

Trong container, secret thường được mount tại /run/secrets/db_password. Image PostgreSQL chính thức hỗ trợ biến POSTGRES_PASSWORD_FILE để đọc mật khẩu từ file. Ứng dụng API cần có logic đọc DB_PASSWORD_FILE; biến này là quy ước cấu hình của ứng dụng mẫu, không phải tính năng tự động của mọi image.

Không truyền password trực tiếp qua command line nếu có thể tránh, vì giá trị có thể xuất hiện trong lịch sử shell hoặc danh sách tiến trình. Cũng không ghi secret vào image bằng Dockerfile.

## 9. Healthcheck và thứ tự khởi động

Container ở trạng thái running chưa chắc dịch vụ bên trong đã sẵn sàng. Database cần thời gian khởi tạo, kiểm tra filesystem và bắt đầu nhận kết nối.

Healthcheck:

~~~yaml
healthcheck:
  test: ["CMD-SHELL", "pg_isready -U catalog -d catalog"]
  interval: 5s
  timeout: 3s
  retries: 10
  start_period: 10s
~~~

pg_isready kiểm tra PostgreSQL có nhận kết nối hay chưa.

API khai báo:

~~~yaml
depends_on:
  db:
    condition: service_healthy
~~~

Compose chờ healthcheck của db báo healthy trước khi tạo hoặc khởi chạy API theo điều kiện dependency này. Đây là kiểm soát thứ tự khởi động, không bảo đảm database sẽ luôn khỏe trong toàn bộ vòng đời ứng dụng.

Ứng dụng vẫn nên có retry/backoff khi kết nối database, vì database có thể restart hoặc mất kết nối sau khi API đã chạy.

## 10. Xác thực cấu hình trước khi khởi chạy

Trong thư mục chứa compose.yaml:

~~~bash
docker compose config --quiet
docker compose config --services
docker compose config
~~~

Các lệnh giúp kiểm tra cú pháp YAML, tên service và cấu hình sau khi Compose hợp nhất. Cần tránh chia sẻ output đã resolve nếu nó chứa thông tin nhạy cảm.

Kiểm tra các file được tham chiếu:

~~~bash
test -f api/Dockerfile
test -f secrets/db_password.txt
~~~

Trên PowerShell, có thể dùng:

~~~powershell
Test-Path api/Dockerfile
Test-Path secrets/db_password.txt
~~~

Nếu đường dẫn context, Dockerfile hoặc secret file không tồn tại, Compose có thể báo lỗi trước khi tạo stack.

## 11. Build API và pull image database

Build service API:

~~~bash
docker compose build api
~~~

Pull image PostgreSQL:

~~~bash
docker compose pull db
~~~

Có thể kiểm tra image:

~~~bash
docker compose images
docker image inspect local/catalog-api:dev
docker image inspect postgres:16
~~~

API được build từ context ./api và gắn tag local/catalog-api:dev. Database dùng image postgres:16 lấy từ registry hoặc image store đã có.

Trong môi trường offline, cần nạp sẵn image PostgreSQL và các base image cần cho API build bằng quy trình phân phối artifact được kiểm soát. pull_policy: never có thể được dùng khi muốn Compose không thử pull, với điều kiện image đã tồn tại cục bộ.

## 12. Khởi chạy toàn bộ stack

Chạy:

~~~bash
docker compose up -d
~~~

Compose sẽ:

1. Tạo network frontend và backend nếu chưa tồn tại.
2. Tạo named volume database-data nếu chưa tồn tại.
3. Tạo container database và API theo cấu hình.
4. Chờ điều kiện healthcheck của database trước khi khởi chạy API.
5. Publish cổng API trên loopback host.

Kiểm tra trạng thái:

~~~bash
docker compose ps
docker compose ps --all
~~~

Xem log:

~~~bash
docker compose logs --tail=100 db
docker compose logs --tail=100 api
~~~

Theo dõi log trực tiếp:

~~~bash
docker compose logs -f api db
~~~

Nếu API chưa lên, xem log database trước để xác định healthcheck, credential hoặc khởi tạo volume có vấn đề hay không.

## 13. Kiểm tra network và DNS nội bộ

Xem network:

~~~bash
docker network ls
docker compose ps
~~~

Inspect network backend. Thay tên bằng tên thực tế được liệt kê:

~~~bash
docker network inspect project_backend
~~~

Kiểm tra service database được gắn vào backend network và API được gắn vào cả hai network.

Từ API container, kiểm tra DNS:

~~~bash
docker compose exec api getent hosts db
~~~

Nếu image API không có getent, dùng công cụ DNS hoặc container chẩn đoán được gắn vào cùng backend network.

Kiểm tra cổng PostgreSQL từ API:

~~~bash
docker compose exec api sh -c 'nc -vz db 5432'
~~~

Lệnh cần netcat trong image. Nếu image production không có công cụ này, dùng một container debug riêng trên backend network. Không cần thêm công cụ debug vào image production chỉ để kiểm tra một lần.

## 14. Kiểm tra kết nối API và database

Từ host, gọi API:

~~~bash
curl -i http://127.0.0.1:8080/health
~~~

Nếu ứng dụng có endpoint health, kết quả cần thể hiện trạng thái ứng dụng theo định nghĩa của endpoint. Một HTTP 200 không tự chứng minh mọi thao tác database đều hoạt động nếu health endpoint chỉ kiểm tra tiến trình.

Kiểm tra database bằng psql bên trong service:

~~~bash
docker compose exec db psql -U catalog -d catalog -c "SELECT 1;"
~~~

Một cách khác là dùng ứng dụng API thực hiện query kiểm tra thông qua cấu hình secret file. Kiểm tra log API để xác nhận ứng dụng đã kết nối đúng host db và database catalog.

## 15. Database không được truy cập trực tiếp từ host

Trong cấu hình hiện tại, service db không có ports. Vì vậy, lệnh sau từ host thường không kết nối được:

~~~bash
psql -h 127.0.0.1 -p 5432 -U catalog -d catalog
~~~

Đó là chủ đích của mạng riêng: database chỉ nhận kết nối từ các container trên backend network.

Để chạy công cụ quản trị, có thể thực thi psql bên trong container database:

~~~bash
docker compose exec db psql -U catalog -d catalog
~~~

Hoặc chạy một container client tạm thời trên backend network, dùng cùng secret và xóa container sau khi hoàn tất. Không cần mở port database ra mọi interface chỉ để thuận tiện cho một thao tác quản trị.

Nếu cần kết nối từ host trong môi trường phát triển, có thể bind cổng vào loopback:

~~~yaml
db:
  ports:
    - "127.0.0.1:5432:5432"
~~~

Đây là lựa chọn có chủ đích cho local development. Xóa cấu hình này khỏi môi trường cần giữ database hoàn toàn nội bộ.

## 16. Kiểm tra volume và tính bền vững dữ liệu

Kiểm tra mount của database:

~~~bash
docker inspect --format '{{json .Mounts}}' "$(docker compose ps -q db)"
~~~

Xác nhận:

- Type là volume.
- Source trỏ tới named volume của project.
- Destination là thư mục dữ liệu PostgreSQL.
- Mount không ở chế độ read-only.

Có thể tạo dữ liệu kiểm thử qua API hoặc psql, sau đó recreate container database:

~~~bash
docker compose up -d --force-recreate db
~~~

Kiểm tra lại dữ liệu sau khi database healthy. Recreate container không xóa named volume nếu cấu hình vẫn tham chiếu cùng volume.

Không dùng docker compose down -v khi muốn giữ database-data. Lệnh down mặc định xóa container và network của project nhưng giữ named volume.

## 17. Cập nhật service và thay đổi cấu hình

Khi thay đổi source API:

~~~bash
docker compose build api
docker compose up -d --no-deps api
~~~

--no-deps tránh khởi động lại dependency của API khi chỉ cần thay service đó. Chỉ dùng khi database và các dependency đang hoạt động ổn định.

Khi thay đổi cấu hình Compose hoặc cần recreate service:

~~~bash
docker compose up -d
~~~

Compose so sánh cấu hình và cập nhật container cần thiết. Volume tiếp tục được giữ nếu tên và khai báo volume không thay đổi.

Khi nâng cấp major version PostgreSQL, không chỉ đổi tag image. Cần đọc hướng dẫn nâng cấp của PostgreSQL, xác định tương thích định dạng dữ liệu, backup và migration. Image database mới có thể không khởi động với data directory được tạo bởi major version cũ.

## 18. Dừng stack và cleanup an toàn

Dừng và xóa container/network của project:

~~~bash
docker compose down
~~~

Named volume được giữ mặc định. Có thể khởi động lại:

~~~bash
docker compose up -d
~~~

Chỉ xóa volume khi chủ đích loại bỏ dữ liệu:

~~~bash
docker compose down -v
~~~

Lệnh này có thể xóa named volume do Compose quản lý và anonymous volume liên quan. Trước khi chạy, xác định project, volume và trạng thái backup. Không đặt lệnh này trong script cleanup mặc định nếu volume chứa dữ liệu cần giữ.

Kiểm tra danh sách volume trước và sau thao tác:

~~~bash
docker volume ls
docker volume inspect project_database-data
~~~

Thay project bằng Compose project name thực tế.

## 19. Backup trước khi thay đổi lớn

Named volume giúp dữ liệu tồn tại qua vòng đời container, nhưng không thay thế backup. Volume vẫn có thể bị xóa nhầm, filesystem hỏng hoặc migration làm thay đổi dữ liệu.

Trước khi nâng cấp:

- Dùng công cụ backup nhất quán của database.
- Với PostgreSQL, cân nhắc pg_dump hoặc phương thức physical backup phù hợp với quy mô và yêu cầu phục hồi.
- Xác minh backup có thể đọc và thực hiện restore thử vào môi trường riêng.
- Ghi nhận phiên bản image, schema và thời điểm backup.
- Dừng hoặc phối hợp writer để tránh backup không nhất quán.

Không nên chỉ tar thư mục dữ liệu của database đang hoạt động mà không có cơ chế snapshot/backup nhất quán. Một archive filesystem có thể chứa các file ở trạng thái không đồng bộ.

## 20. Chẩn đoán lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| API không resolve được db | Hai service không cùng network hoặc sai service name | docker compose config, network inspect |
| Connection refused tới db:5432 | PostgreSQL chưa listen, sai port hoặc service chưa healthy | logs db, healthcheck, pg_isready |
| API báo authentication failed | Secret không khớp hoặc app đọc sai file | Kiểm tra secret source, DB_PASSWORD_FILE và log |
| API không khởi động vì db chưa sẵn sàng | Thiếu healthcheck/depends_on condition hoặc app thiếu retry | compose config, logs và retry logic |
| Host truy cập db:5432 thất bại | Database không publish port | Đây là hành vi dự kiến; dùng exec hoặc client trên backend |
| API không truy cập được từ host | Sai port mapping, bind address hoặc app chỉ listen localhost trong container | docker compose ps, logs api, listener |
| Database mất dữ liệu sau recreate | Dữ liệu không nằm trong named volume hoặc volume name thay đổi | docker inspect Mounts, docker volume ls |
| Permission denied trên data directory | UID/GID hoặc owner/mode không khớp | id, stat, logs db |

Khi chẩn đoán, đi từ cấu hình tới network, DNS, listener, xác thực và dữ liệu. Không thay đổi đồng thời nhiều lớp vì sẽ khó xác định nguyên nhân.

## 21. Những nhầm lẫn thường gặp

**“Các service trong Compose phải publish port mới gọi được nhau.”** Container cùng network gọi nhau bằng service name và container port. Port publishing dành cho kết nối từ bên ngoài network tới service.

**“Dùng localhost để API gọi database.”** Localhost trong API container là chính API. Dùng service name db trên network chung.

**“depends_on bảo đảm database luôn sẵn sàng.”** depends_on điều khiển thứ tự và có thể chờ healthcheck nếu khai báo condition phù hợp. Ứng dụng vẫn cần xử lý mất kết nối sau khi khởi động.

**“Không publish port nghĩa là database không có network.”** Database vẫn có network backend và API vẫn có thể kết nối.

**“internal network là firewall đầy đủ.”** Internal network giới hạn kết nối theo đặc tính Docker network, nhưng không thay thế authentication, TLS, host firewall và kiểm soát quyền trong ứng dụng.

**“Compose down sẽ xóa dữ liệu.”** down mặc định giữ named volume. down -v mới yêu cầu xóa volume thuộc phạm vi Compose.

**“Volume có nghĩa là dữ liệu đã được backup.”** Volume chỉ tách dữ liệu khỏi container. Cần backup, restore test và chính sách retention.

**“Container db healthy nghĩa là API truy vấn nghiệp vụ thành công.”** Healthcheck database chỉ kiểm tra một khía cạnh sẵn sàng. Cần kiểm tra kết nối và thao tác ở tầng ứng dụng.

## 22. Bài thực hành tổng hợp

Thực hiện theo trình tự:

1. Tạo cấu trúc catalog-stack với api, compose.yaml và secrets.
2. Viết Dockerfile cho API và .dockerignore phù hợp.
3. Tạo file secret mật khẩu database và bảo vệ quyền đọc.
4. Khai báo service api build từ Dockerfile và service db dùng postgres image.
5. Khai báo frontend network và backend network có internal true.
6. Chỉ gắn db vào backend; gắn api vào cả hai network.
7. Không publish port database; chỉ publish API trên loopback host.
8. Gắn named volume database-data vào thư mục dữ liệu PostgreSQL.
9. Khai báo healthcheck và depends_on condition service_healthy.
10. Chạy docker compose config --quiet để kiểm tra cấu hình.
11. Build API, pull PostgreSQL và chạy docker compose up -d.
12. Kiểm tra service, health, log, DNS db và kết nối port 5432 từ API.
13. Tạo một bản ghi thử trong database qua API hoặc psql.
14. Recreate container database, kiểm tra dữ liệu vẫn tồn tại.
15. Chạy docker compose down rồi up lại, xác minh volume vẫn được gắn.
16. Kiểm tra database không được publish ra host.

Kết quả mong đợi:

- API có thể được truy cập qua 127.0.0.1:8080.
- API phân giải hostname db và kết nối PostgreSQL qua backend network.
- Database không có port publish ra host.
- Dữ liệu trong database-data còn sau khi recreate container.
- Stack có thể dừng và khởi động lại mà không mất named volume.

## 23. Kiểm tra mức độ hiểu bài

Hãy giải thích hoặc thực hiện các tình huống sau:

1. Vì sao API và database phải cùng tham gia một network để giao tiếp bằng service name?
2. Vì sao database không cần khai báo ports nếu chỉ API truy cập?
3. Nếu API tham gia cả frontend và backend nhưng database chỉ tham gia backend, client từ frontend có thể kết nối trực tiếp database qua backend network không?
4. internal: true thay đổi đặc tính mạng backend như thế nào và những lớp bảo mật nào vẫn cần thiết?
5. Vì sao DB_HOST nên là db thay vì IP container hoặc localhost?
6. Healthcheck pg_isready khác trạng thái container running như thế nào?
7. Vì sao depends_on với service_healthy vẫn không thay thế retry logic trong API?
8. Nếu đổi project name, Compose có thể tạo volume mới như thế nào và làm sao giữ tên volume ổn định?
9. Vì sao không nên publish port database ra mọi interface trong một stack chỉ cần API truy cập?
10. Sau khi recreate container database, cần kiểm tra những gì để chứng minh dữ liệu còn nguyên?

## 24. Ghi nhớ

- Compose kết hợp service, image, network, volume, secret và healthcheck trong một mô hình triển khai có thể tái lập.
- Service cùng network có thể gọi nhau bằng service name; không cần publish port để giao tiếp nội bộ.
- Mạng backend internal giúp giới hạn database vào nhóm service được kết nối với network đó.
- Chỉ publish cổng của thành phần cần truy cập từ host; database có thể giữ hoàn toàn trong backend network.
- Named volume giữ dữ liệu database qua vòng đời container, nhưng cần giữ ổn định tên volume và mount destination.
- Secret file phải được bảo vệ ở host và chỉ cấp cho service cần đọc; không đưa credential vào image.
- Healthcheck và depends_on giúp điều khiển thứ tự khởi động, còn ứng dụng vẫn cần retry khi dependency thay đổi trạng thái.
- Xác minh cấu hình, service, network, DNS, health, volume và log sau khi khởi chạy hoặc cập nhật.
- Backup và kiểm tra restore là yêu cầu riêng; named volume không tự thay thế chiến lược backup.
- Cleanup phải phân biệt docker compose down với docker compose down -v để tránh xóa dữ liệu ngoài ý muốn.
