# Giao tiếp giữa service bằng tên DNS và cổng nội bộ

Trong chương **Chạy ứng dụng nhiều container bằng Docker Compose**, các thành phần của một ứng dụng thường chạy ở những container riêng: frontend, API, database, cache và message broker. Docker Compose tạo mạng cho các service và cung cấp DNS nội bộ để chúng tìm nhau bằng tên ổn định. Nhờ đó, ứng dụng có thể kết nối tới service khác bằng tên service và cổng mà tiến trình bên trong container đang lắng nghe.

Với **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**, cần hiểu ranh giới giữa image, container, network namespace và cổng dịch vụ để tổ chức ứng dụng nhiều container có thể triển khai và thay thế độc lập. Một service trong Compose thường gọi service khác qua tên DNS trên network chung, chẳng hạn API kết nối database bằng database:5432. Cổng publish như 15432:5432 dành cho client bên ngoài Docker truy cập qua host; nó không phải cổng mà API cần dùng khi giao tiếp nội bộ.

## 1. Compose network tạo nền tảng giao tiếp giữa service

Khi chạy một project Docker Compose, Compose thường tạo một network mặc định cho project. Các service trong project được kết nối vào network đó nếu không khai báo network riêng. Trên network này, Docker cung cấp DNS nội bộ để service có thể phân giải tên service thành địa chỉ IP của container tương ứng.

Ví dụ một project có ba service:

~~~yaml
services:
  frontend:
    image: example/frontend:1.0

  api:
    image: example/api:1.0

  database:
    image: postgres:17
~~~

Compose tạo network mặc định của project và kết nối cả ba service vào đó. Trong network này:

- frontend có thể kết nối tới api bằng hostname api.
- api có thể kết nối tới database bằng hostname database.
- database có thể được truy cập từ api qua cổng PostgreSQL bên trong container.
- Các service không cần biết IP container được cấp cụ thể.

Ứng dụng API có thể cấu hình:

~~~text
DB_HOST=database
DB_PORT=5432
~~~

hoặc dùng URL:

~~~text
jdbc:postgresql://database:5432/catalog
~~~

Tên service được Compose đăng ký trong DNS nội bộ của Docker network. Khi container được tạo lại và nhận IP mới, service name vẫn là tên dùng để tìm service. Điều này giúp cấu hình không phụ thuộc vào IP tạm thời.

### 1.1. Service name là địa chỉ logic

Tên service trong file Compose là tên logic để các service khác tìm nhau. Ví dụ:

~~~yaml
services:
  order-api:
    image: example/order-api:1.0

  order-db:
    image: postgres:17
~~~

Service order-api kết nối database qua hostname order-db. Tên này không phải tên image, tên container đầy đủ hay địa chỉ IP.

Nên đặt service name ngắn, dễ hiểu, dùng chữ thường, chữ số và dấu gạch ngang. Tên ổn định giúp cấu hình dễ đọc và giảm phụ thuộc vào chi tiết runtime.

### 1.2. DNS chỉ hoạt động trong network chung

Một service chỉ phân giải và kết nối được tới service khác qua DNS của Docker khi chúng có một network chung. Nếu hai service nằm trên hai network tách biệt, tên service của bên kia không tự động khả dụng.

Ví dụ:

~~~yaml
services:
  frontend:
    image: example/frontend:1.0
    networks:
      - frontend-net

  database:
    image: postgres:17
    networks:
      - backend-net

networks:
  frontend-net:
  backend-net:
~~~

frontend và database không có network chung. frontend không thể dùng hostname database để kết nối trực tiếp. Nếu cần API làm trung gian, hãy đặt API vào cả frontend-net và backend-net.

## 2. Tên DNS và cổng nội bộ

Khi một service gọi service khác, địa chỉ kết nối thường có dạng:

~~~text
<service-name>:<container-port>
~~~

Ví dụ:

| Client service | Service đích | Hostname | Cổng nội bộ |
|---|---|---|---:|
| frontend | api | api | 8080 |
| api | database | database | 5432 |
| api | redis | redis | 6379 |
| worker | rabbitmq | rabbitmq | 5672 |
| api | object-store | object-store | 9000 |

Địa chỉ được dùng là tên DNS của service đích và cổng mà ứng dụng trong container đích đang lắng nghe.

Ví dụ:

~~~text
http://api:8080
database:5432
redis:6379
rabbitmq:5672
~~~

Không thêm localhost vào hostname khi kết nối tới service khác. localhost trong container client trỏ tới chính container client, không phải service đích.

### 2.1. Cổng nội bộ khác cổng host

Giả sử API trong container lắng nghe cổng 8080 và được publish ra host bằng:

~~~yaml
services:
  api:
    image: example/api:1.0
    ports:
      - "18080:8080"
~~~

Có hai đường truy cập:

- Client chạy trên host gọi localhost:18080.
- Service khác cùng network gọi api:8080.

Cổng 18080 là cổng host. Cổng 8080 là cổng container. API không cần gọi cổng host 18080 để giao tiếp nội bộ.

Sơ đồ:

~~~text
Client trên host
      |
      v
localhost:18080
      |
      v
Docker port publishing
      |
      v
api container :8080
      ^
      |
      | api:8080 qua Compose network
      |
frontend container
~~~

Nếu frontend chạy trong container và gọi api:18080, kết nối có thể thất bại vì 18080 thuộc host. Dùng api:8080 để đi trực tiếp qua network nội bộ.

### 2.2. Ví dụ database có host port riêng

~~~yaml
services:
  api:
    image: example/catalog-api:1.0
    environment:
      DB_HOST: database
      DB_PORT: "5432"

  database:
    image: postgres:17
    ports:
      - "127.0.0.1:15432:5432"
~~~

API kết nối database qua database:5432. Người phát triển trên host có thể dùng localhost:15432 để kết nối bằng công cụ database client.

Không dùng database:15432 từ API, vì 15432 là cổng host. Cũng không dùng localhost:15432 từ API, vì localhost là loopback của container API.

Nếu không cần truy cập PostgreSQL từ host, có thể bỏ phần ports của database. Các service cùng network vẫn giao tiếp được qua cổng 5432 của container database.

## 3. Publish port không cần thiết cho giao tiếp nội bộ

Một service có thể nhận kết nối từ các service khác trên cùng network mà không khai báo ports.

Ví dụ:

~~~yaml
services:
  api:
    image: example/api:1.0
    expose:
      - "8080"

  database:
    image: postgres:17
~~~

api có thể nhận kết nối từ service khác trên network chung ở cổng 8080, ngay cả khi không có ports. Trong Docker, các container trên cùng network có thể kết nối tới cổng mà tiến trình bên kia đang lắng nghe; không cần publish cổng ra host.

### 3.1. EXPOSE và expose trong Compose

Dockerfile có thể ghi:

~~~dockerfile
EXPOSE 8080
~~~

EXPOSE là metadata mô tả cổng dự kiến của ứng dụng trong image. Nó không tự tạo port mapping trên host và không phải firewall rule.

Compose có thể khai báo:

~~~yaml
services:
  api:
    expose:
      - "8080"
~~~

expose ghi nhận các cổng nội bộ mà service dự kiến cung cấp. Nó không publish cổng ra host. Trên network Docker, expose không phải điều kiện bắt buộc để service khác kết nối tới cổng ứng dụng đang lắng nghe.

Muốn host truy cập, dùng ports:

~~~yaml
services:
  api:
    ports:
      - "127.0.0.1:8080:8080"
~~~

### 3.2. Không publish mọi service

Chỉ publish những service cần client bên ngoài Docker truy cập, ví dụ web frontend hoặc API gateway. Database, cache và message broker thường chỉ cần giao tiếp nội bộ.

Việc không publish port giúp giảm các đường truy cập từ host và mạng bên ngoài. Tuy nhiên, nó không thay thế xác thực, phân quyền hoặc network segmentation giữa các service.

## 4. Cấu hình network tường minh trong Compose

Với ứng dụng nhỏ, network mặc định của project thường đủ. Khi ứng dụng có nhiều tầng hoặc cần giới hạn service nào được giao tiếp, hãy khai báo network riêng.

Ví dụ tách frontend và backend:

~~~yaml
services:
  frontend:
    image: example/frontend:1.0
    ports:
      - "127.0.0.1:8080:80"
    networks:
      - frontend-net

  api:
    image: example/api:1.0
    environment:
      DB_HOST: database
      DB_PORT: "5432"
    networks:
      - frontend-net
      - backend-net

  database:
    image: postgres:17
    networks:
      - backend-net

networks:
  frontend-net:
  backend-net:
~~~

Mô hình kết nối:

~~~text
Host browser
     |
 localhost:8080
     |
     v
+------------------+
| frontend         |
| frontend-net     |
+--------+---------+
         |
         | api:8080
         v
+------------------+
| api              |
| frontend-net     |
| backend-net      |
+--------+---------+
         |
         | database:5432
         v
+------------------+
| database         |
| backend-net      |
+------------------+
~~~

Trong thiết kế này:

- frontend và api cùng frontend-net nên frontend phân giải được api.
- api và database cùng backend-net nên api phân giải được database.
- frontend không tham gia backend-net nên không thể trực tiếp dùng DNS nội bộ của backend-net để tới database.
- api là thành phần nối giữa hai tầng.

Đây là cách tổ chức network theo vai trò. Cần nhớ một service gắn vào nhiều network có thể giao tiếp qua từng network mà nó tham gia; việc gắn API vào cả hai network có chủ đích tạo đường nối giữa các tầng.

### 4.1. Network internal

Có thể khai báo network backend không có đường ra ngoài:

~~~yaml
networks:
  backend-net:
    internal: true
~~~

Network internal hữu ích cho database hoặc service chỉ cần giao tiếp trong phạm vi network đó. Nó hạn chế kết nối bên ngoài theo đặc tính network của Docker.

Nếu một container đồng thời tham gia network khác có đường ra ngoài, container đó vẫn có thể giao tiếp qua network còn lại. Vì vậy, internal: true không phải chính sách firewall toàn diện cho mọi đường mạng của container.

### 4.2. Network external dùng chung giữa nhiều project

Mặc định, Compose tạo network theo phạm vi project. Hai project Compose riêng biệt thường có các default network riêng và không tự phân giải service name của nhau.

Nếu cần chia sẻ một network, có thể tạo network trước:

~~~bash
docker network create shared-services
~~~

Sau đó khai báo external network trong các file Compose:

~~~yaml
networks:
  shared-services:
    external: true
    name: shared-services
~~~

Các service được gắn vào shared-services có thể giao tiếp qua DNS nội bộ của network chung. Cần đặt tên service hoặc alias không xung đột và kiểm soát rõ project nào được tham gia network này.

Không nên đưa mọi service của mọi project vào một network dùng chung nếu không cần. Network chung làm tăng phạm vi có thể phân giải và kết nối giữa các workload.

## 5. Network alias và tên thay thế

Một service có thể có alias trên network. Alias cho phép các client dùng tên logic khác với service name.

Ví dụ:

~~~yaml
services:
  database:
    image: postgres:17
    networks:
      backend-net:
        aliases:
          - catalog-db
          - primary-database

  api:
    image: example/api:1.0
    environment:
      DB_HOST: catalog-db
    networks:
      - backend-net

networks:
  backend-net:
~~~

Trên backend-net, API có thể phân giải catalog-db hoặc primary-database để tìm service database.

Alias có phạm vi theo network. Một service có thể có alias khác nhau trên các network khác nhau. Không nên dùng alias trùng nhau cho các service không liên quan trên cùng network vì kết quả phân giải có thể không rõ ràng.

### 5.1. Alias ổn định cho endpoint logic

Alias hữu ích khi client cần một tên logic như primary-database hoặc payments-api. Khi backend được thay thế, có thể duy trì alias cho service mới trong cùng network.

Tuy nhiên, alias không tự thực hiện failover có trạng thái hay đồng bộ dữ liệu. Nếu chuyển database primary, cần có quy trình promotion, đảm bảo tính nhất quán và cập nhật endpoint logic theo kiến trúc database.

## 6. DNS thay đổi khi container được tạo lại

Container thường nhận địa chỉ IP từ Docker network khi được tạo. IP này có thể thay đổi sau khi container bị xóa và tạo lại. Vì vậy, không nên lưu IP container cố định trong file cấu hình.

Dùng:

~~~text
http://api:8080
database:5432
~~~

thay vì:

~~~text
http://172.20.0.5:8080
172.20.0.6:5432
~~~

Khi container được tạo lại, Docker DNS có thể trả về địa chỉ mới cho tên service. Ứng dụng nên dùng DNS service name và có khả năng kết nối lại khi backend thay đổi.

### 6.1. Connection pool và DNS cache

Một ứng dụng có thể phân giải DNS một lần rồi giữ kết nối TCP trong connection pool. Nếu container đích được thay thế, kết nối cũ có thể bị đóng hoặc trở nên không sử dụng được. Việc tên DNS ổn định không có nghĩa kết nối TCP cũ tự chuyển sang container mới.

Client nên có:

- Timeout kết nối và đọc.
- Retry có giới hạn với backoff.
- Khả năng tạo lại connection khi kết nối cũ bị đóng.
- Chính sách DNS cache phù hợp với runtime.
- Health check hoặc readiness phản ánh khả năng kết nối dependency.

Không retry vô hạn và không retry mọi thao tác ghi nếu chưa biết thao tác có idempotent hay không. Với giao dịch có thể đã được server xử lý trước khi kết nối đứt, cần cơ chế idempotency hoặc đối soát.

### 6.2. Scaling một service

Compose có thể chạy nhiều replica của một service:

~~~bash
docker compose up -d --scale api=3
~~~

Tên service api là endpoint logic của nhóm replica. DNS trên network có thể trả các địa chỉ của các container thuộc service đó. Client phải xử lý việc kết nối tới các địa chỉ và trường hợp một replica bị thay thế.

Không nên giả định DNS round-robin luôn tạo cân bằng tải hoàn hảo hoặc giữ session. Nếu cần cân bằng tải, health-aware routing, sticky session hoặc circuit breaking, hãy dùng reverse proxy/load balancer phù hợp.

Tránh khai báo container_name cố định cho service cần scale. container_name yêu cầu tên container cụ thể và không phù hợp với nhiều replica cùng một service.

## 7. Service phải lắng nghe đúng interface và cổng

DNS phân giải đúng không đồng nghĩa ứng dụng đã sẵn sàng nhận kết nối. Service đích phải có tiến trình đang lắng nghe ở cổng nội bộ và interface phù hợp.

Giả sử API lắng nghe trên 127.0.0.1:8080 bên trong container. Một container khác kết nối tới api:8080 qua IP của container API, không đi qua loopback của API. Nếu server chỉ bind loopback, kết nối từ container khác sẽ thất bại.

Với service cần nhận kết nối từ network, thường phải bind vào:

~~~text
0.0.0.0:8080
~~~

0.0.0.0 là địa chỉ wildcard IPv4 trong network namespace của container. Nó cho phép tiến trình lắng nghe trên các interface IPv4 phù hợp. Quyền truy cập vẫn được kiểm soát bởi network, firewall và các chính sách khác.

### 7.1. Ví dụ cấu hình server

Node.js:

~~~javascript
server.listen(8080, "0.0.0.0");
~~~

Spring Boot có thể dùng:

~~~properties
server.address=0.0.0.0
server.port=8080
~~~

Nếu framework mặc định bind mọi interface thì không cần đặt lại. Hãy kiểm tra cấu hình cụ thể và trạng thái listener thực tế.

### 7.2. Cổng service phải khớp

Nếu API lắng nghe 8080 nhưng client gọi api:80, DNS vẫn đúng nhưng kết nối tới sai cổng. Kiểm tra đồng thời:

- Cổng tiến trình server đang lắng nghe.
- Cổng container mà client cần gọi.
- Cổng host được publish nếu có client bên ngoài.
- Biến môi trường hoặc file cấu hình đã thực nhận.

Không lấy cổng host trong phần ports rồi dùng làm cổng nội bộ một cách máy móc.

## 8. Khởi động theo thứ tự và readiness của dependency

Các service thường có quan hệ phụ thuộc. API cần database; worker cần message broker; frontend cần API. Compose có thể điều khiển thứ tự khởi động bằng depends_on.

Ví dụ dạng ngắn:

~~~yaml
services:
  api:
    image: example/api:1.0
    depends_on:
      - database

  database:
    image: postgres:17
~~~

Dạng ngắn giúp Compose khởi động database trước api theo thứ tự phụ thuộc. Tuy nhiên, database có thể đã tạo process nhưng chưa sẵn sàng nhận truy vấn. depends_on dạng ngắn không bảo đảm database đã healthy trước khi API thực hiện kết nối.

### 8.1. Chờ health check

Khai báo health check cho database và dùng điều kiện service_healthy:

~~~yaml
services:
  api:
    image: example/api:1.0
    depends_on:
      database:
        condition: service_healthy

  database:
    image: postgres:17
    environment:
      POSTGRES_USER: app
      POSTGRES_PASSWORD: local-dev-password
      POSTGRES_DB: catalog
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U app -d catalog"]
      interval: 5s
      timeout: 3s
      retries: 10
      start_period: 10s
~~~

Compose chờ database đạt trạng thái healthy trước khi khởi động api theo điều kiện này. Ví dụ chỉ dùng password minh họa cho môi trường lab; môi trường thật cần secret mechanism phù hợp.

### 8.2. Readiness không thay thế retry trong ứng dụng

depends_on giải quyết một phần thứ tự khởi động của project. Nó không bảo đảm dependency sẽ luôn sẵn sàng trong toàn bộ vòng đời container.

Database có thể restart, network có thể gián đoạn hoặc connection pool có thể mất kết nối. Ứng dụng vẫn cần:

- Timeout cho connect và query.
- Retry có giới hạn khi lỗi có thể phục hồi.
- Backoff và jitter khi nhiều client cùng reconnect.
- Health/readiness state phù hợp.
- Xử lý lỗi khi dependency không khả dụng.
- Không làm mất dữ liệu khi request được gửi lại.

Không dùng liveness check phụ thuộc database để tự restart mọi API khi database đang gặp sự cố. Readiness và dependency monitoring thường phù hợp hơn cho tình huống này.

## 9. Ví dụ hoàn chỉnh: frontend, API, PostgreSQL và Redis

Một ứng dụng catalog có bốn service:

- frontend phục vụ giao diện web.
- api xử lý nghiệp vụ.
- database lưu dữ liệu chính.
- redis làm cache.

Compose:

~~~yaml
services:
  frontend:
    image: example/catalog-frontend:1.0
    ports:
      - "127.0.0.1:8080:80"
    environment:
      API_BASE_URL: http://localhost:18080
    networks:
      - frontend-net
    depends_on:
      - api

  api:
    image: example/catalog-api:1.0
    ports:
      - "127.0.0.1:18080:8080"
    environment:
      HTTP_PORT: "8080"
      DB_HOST: database
      DB_PORT: "5432"
      REDIS_HOST: redis
      REDIS_PORT: "6379"
    networks:
      - frontend-net
      - backend-net
    depends_on:
      database:
        condition: service_healthy
      redis:
        condition: service_started

  database:
    image: postgres:17
    environment:
      POSTGRES_DB: catalog
      POSTGRES_USER: app
      POSTGRES_PASSWORD: local-dev-password
    volumes:
      - catalog-data:/var/lib/postgresql/data
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U app -d catalog"]
      interval: 5s
      timeout: 3s
      retries: 10
    networks:
      - backend-net

  redis:
    image: redis:7-alpine
    networks:
      - backend-net

volumes:
  catalog-data:

networks:
  frontend-net:
  backend-net:
    internal: true
~~~

Có một điểm cần chú ý trong ví dụ frontend: API_BASE_URL=http://localhost:18080 dành cho JavaScript chạy trong trình duyệt trên host, vì API được publish ở cổng 18080 của host. Biến này chỉ có tác dụng nếu image frontend có cơ chế đưa cấu hình runtime vào ứng dụng phía trình duyệt; nhiều ứng dụng frontend tĩnh cần tạo file cấu hình runtime hoặc cấu hình URL trong lúc build. Nếu frontend là server-side application chạy bên trong container và chính tiến trình đó gọi API, phải dùng http://api:8080. URL được dùng ở đâu phụ thuộc vị trí tiến trình client.

Đường kết nối nội bộ:

- API gọi database:5432.
- API gọi redis:6379.
- Frontend container gọi api:8080 nếu request được thực hiện từ tiến trình frontend trong container.
- Browser trên host gọi localhost:8080 theo port mapping frontend; nếu browser gọi API trực tiếp, dùng localhost:18080 theo port mapping của API.

Database và Redis chỉ nằm trên backend-net, không được publish port ra host trong ví dụ. API tham gia cả hai network để nhận request từ frontend và truy cập backend services.

Trong môi trường thật, thay password minh họa bằng secret phù hợp, cấu hình health check cho Redis nếu phụ thuộc trạng thái sẵn sàng và kiểm tra các biến runtime của frontend/API.

## 10. Giao tiếp giữa các project Compose

Mặc định, network của mỗi Compose project được đặt trong phạm vi project. Nếu project A có service api và project B có service database, hai service không tự động phân giải tên nhau chỉ vì chúng cùng chạy trên một Docker host.

Có hai cách phổ biến:

1. Đưa các service cần giao tiếp vào cùng một external network được quản lý rõ ràng.
2. Đưa các thành phần cần liên kết vào cùng một Compose project nếu chúng thuộc cùng vòng đời triển khai.

Ví dụ tạo network dùng chung:

~~~bash
docker network create platform-net
~~~

Project A:

~~~yaml
services:
  api:
    image: example/api:1.0
    networks:
      - platform-net

networks:
  platform-net:
    external: true
    name: platform-net
~~~

Project B:

~~~yaml
services:
  database:
    image: postgres:17
    networks:
      platform-net:
        aliases:
          - shared-database

networks:
  platform-net:
    external: true
    name: platform-net
~~~

API có thể dùng hostname shared-database nếu cả hai project cùng tham gia platform-net.

Network external có vòng đời độc lập với project Compose. Compose không tạo hoặc xóa network này khi chạy up/down như network do project quản lý. Quản trị viên cần tạo, phân quyền và dọn dẹp nó theo quy trình riêng.

## 11. DNS service và bảo mật mạng

Service name giúp tìm endpoint, nhưng DNS không phải cơ chế xác thực. Biết tên database không đồng nghĩa client được phép đọc dữ liệu; tuy nhiên, nếu hai service cùng network và port đang mở, chúng thường có đường kết nối mạng tới nhau.

Một số nguyên tắc:

- Chỉ gắn service vào network mà nó cần.
- Tách network frontend và backend khi có lợi cho ranh giới truy cập.
- Không publish database, cache hoặc broker ra host nếu không cần.
- Bật authentication và authorization ở tầng ứng dụng/protocol.
- Dùng TLS khi yêu cầu bảo mật đường truyền, kể cả trong network nội bộ nếu threat model cần.
- Giới hạn quyền của container và tránh chạy tiến trình bằng root nếu không cần.
- Không coi tên DNS hoặc network alias là bí mật.
- Kiểm tra service đa network vì nó có thể làm cầu nối giữa các vùng mạng.

Nếu một service bị xâm nhập, network segmentation có thể hạn chế số endpoint mà kẻ tấn công tiếp cận được. Tuy nhiên, một service được gắn nhiều network vẫn có thể giao tiếp trên từng mạng đó; cần thiết kế topology có chủ đích.

## 12. Các lệnh kiểm tra DNS và kết nối

Khi một service không kết nối được service khác, kiểm tra từ đúng container client.

### 12.1. Xem service và trạng thái container

~~~bash
docker compose ps
~~~

Xem service nào đang chạy, exited hoặc unhealthy. Một service chưa khởi động không thể nhận kết nối dù DNS có thể đã được cấu hình.

### 12.2. Kiểm tra network

~~~bash
docker compose config
docker network ls
docker network inspect project_backend-net
~~~

Tên network thực tế thường được Compose gắn project prefix, trừ khi dùng name hoặc external name. Dùng docker network ls để xác định đúng tên trước khi inspect.

Kiểm tra hai container có tham gia network chung hay không. Nếu không có network chung, service name không tạo đường kết nối giữa chúng.

### 12.3. Kiểm tra DNS từ container client

Nếu image có getent:

~~~bash
docker compose exec api getent hosts database
~~~

Hoặc dùng công cụ DNS trong container chẩn đoán cùng network:

~~~bash
docker run --rm --network project_backend-net busybox:1.36 nslookup database
~~~

Nếu tên không phân giải được, kiểm tra service name, network membership và alias. Image production tối giản có thể không cài nslookup, curl hoặc getent; không cần cài chúng chỉ để chạy trong production. Có thể dùng một container debug tạm thời với quyền và network phù hợp.

### 12.4. Kiểm tra cổng đích

~~~bash
docker compose exec api sh
~~~

Từ shell của api, thử kết nối database:5432 hoặc redis:6379 bằng client có sẵn. Nếu image không có shell, dùng công cụ chẩn đoán tạm trong network.

Phân biệt lỗi:

| Kết quả | Nguyên nhân có thể |
|---|---|
| DNS name not found | Service không cùng network, sai tên hoặc alias |
| Connection refused | Địa chỉ tới được nhưng không có tiến trình lắng nghe ở cổng đó |
| Timeout | Firewall, route, service quá tải hoặc gói tin không nhận phản hồi |
| Authentication failed | Network đã kết nối; credential hoặc quyền ứng dụng sai |
| HTTP 404/500 | Kết nối đã tới HTTP server; lỗi ở route hoặc xử lý ứng dụng |

### 12.5. Kiểm tra port publishing

~~~bash
docker compose port api 8080
~~~

Lệnh này cho biết host port được ánh xạ cho cổng container đã chỉ định. Nó hữu ích khi client trên host cần truy cập service.

Đối với giao tiếp service-to-service, vẫn dùng tên service và container port. Không dùng kết quả host port làm địa chỉ nội bộ.

## 13. Lỗi cấu hình thường gặp

**Dùng localhost để gọi service khác.** localhost trỏ tới chính container client. Dùng service name trên network chung.

**Dùng host port thay cho container port.** Service nội bộ gọi api:8080 nếu API lắng nghe 8080 trong container, không gọi api:18080 khi 18080 là host port.

**Hai service không có network chung.** DNS service không khả dụng giữa hai network tách biệt. Gắn chúng vào một network chung có chủ đích.

**DNS phân giải đúng nhưng connection refused.** Tiến trình có thể chưa chạy, bind sai interface hoặc cổng không đúng. Kiểm tra listener và log.

**Ứng dụng bind 127.0.0.1 trong container.** Service khác không thể kết nối qua IP container. Bind vào interface phù hợp như 0.0.0.0 nếu ứng dụng cần nhận kết nối từ network.

**Dùng IP container cố định.** IP có thể thay đổi sau recreate. Dùng DNS service name hoặc network alias.

**depends_on được xem là readiness.** Dạng ngắn chủ yếu sắp thứ tự khởi động. Dùng healthcheck và condition phù hợp, đồng thời triển khai retry trong ứng dụng.

**Publish database để API truy cập.** API cùng network có thể gọi database:5432 mà không cần publish cổng ra host.

**Dùng container_name cho service cần scale.** Tên cố định cản trở việc chạy nhiều replica. Dùng service name và DNS.

**Hai project Compose không thấy nhau.** Mỗi project có network riêng theo mặc định. Tạo external network chung nếu cần giao tiếp.

**DNS cache giữ IP cũ sau recreate.** Client hoặc connection pool có thể giữ kết quả cũ. Xử lý reconnect và DNS cache phù hợp.

**Cho rằng expose là firewall.** expose không thay thế firewall hoặc network policy. Cần kiểm soát network membership và xác thực ứng dụng.

## 14. Quy trình thiết kế giao tiếp service

Khi thêm một service vào ứng dụng Compose, thực hiện theo trình tự:

1. Xác định service nào là client và service nào là server.
2. Xác định cổng tiến trình server thực sự lắng nghe bên trong container.
3. Đặt hai service vào cùng network nếu cần giao tiếp.
4. Chọn service name hoặc network alias ổn định.
5. Cấu hình client dùng hostname và container port.
6. Chỉ publish port nếu client bên ngoài Docker cần truy cập.
7. Kiểm tra server bind vào interface có thể nhận kết nối từ network.
8. Khai báo healthcheck và dependency startup nếu cần.
9. Bổ sung timeout, retry và reconnect trong ứng dụng.
10. Giới hạn network membership theo nguyên tắc tối thiểu.
11. Kiểm tra DNS, route, port và authentication từ đúng client container.
12. Thử nghiệm khi service được recreate hoặc scale.

Không hard-code IP runtime vào file cấu hình. Không dùng host port cho kết nối nội bộ. Hãy ghi rõ service name, container port và network mà client cần tham gia.

## 15. Bài thực hành: kiểm tra DNS giữa các service và API gọi database

Bài lab dùng Docker Compose để tạo ba service trên một network chung. Cần có Docker Engine hoặc Docker Desktop và một image API có endpoint phù hợp. Phần cấu hình minh họa có thể điều chỉnh theo ứng dụng thực tế.

### 15.1. Tạo file Compose

~~~yaml
services:
  frontend:
    image: nginx:alpine
    ports:
      - "127.0.0.1:8080:80"
    networks:
      - app-net

  api:
    image: example/catalog-api:1.0
    environment:
      DB_HOST: database
      DB_PORT: "5432"
    networks:
      - app-net
    depends_on:
      database:
        condition: service_healthy

  database:
    image: postgres:17
    environment:
      POSTGRES_DB: catalog
      POSTGRES_USER: app
      POSTGRES_PASSWORD: lab-password
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U app -d catalog"]
      interval: 5s
      timeout: 3s
      retries: 10
    volumes:
      - db-data:/var/lib/postgresql/data
    networks:
      - app-net

networks:
  app-net:

volumes:
  db-data:
~~~

Mật khẩu lab chỉ dùng trong môi trường thực hành cục bộ. Trong môi trường thật, dùng secret mechanism và không commit credential vào repository.

### 15.2. Khởi động ứng dụng

~~~bash
docker compose up -d
docker compose ps
~~~

Compose tạo network và khởi động service theo dependency đã khai báo.

### 15.3. Kiểm tra DNS database từ API

Nếu API image có getent:

~~~bash
docker compose exec api getent hosts database
~~~

Nếu không có, chạy container debug:

~~~bash
docker run --rm --network <project>_app-net busybox:1.36 nslookup database
~~~

Thay tên network bằng tên thực tế lấy từ docker network ls.

### 15.4. Kiểm tra kết nối database

Từ API container, dùng database client hoặc công cụ kiểm tra TCP có sẵn để kết nối database:5432. Không dùng localhost:5432 hoặc cổng host đã publish.

### 15.5. Kiểm tra host access

Từ host, truy cập:

~~~bash
curl http://127.0.0.1:8080
~~~

Đây là cổng frontend được publish. Database không publish port nên client host không thể dùng localhost để truy cập database qua mapping chưa được khai báo.

### 15.6. Thử recreate database

~~~bash
docker compose up -d --force-recreate database
~~~

Quan sát API reconnect tới database qua tên service. IP container có thể thay đổi; hostname database vẫn ổn định. Kiểm tra log API và xác nhận connection pool phục hồi.

### 15.7. Dọn môi trường lab

~~~bash
docker compose down
~~~

Named volume db-data được giữ mặc định. Chỉ dùng docker compose down -v khi muốn xóa dữ liệu lab và đã xác nhận không cần giữ lại.

## 16. Checklist giao tiếp giữa service

- [ ] Các service cần giao tiếp có ít nhất một network chung.
- [ ] Client dùng service name hoặc network alias làm hostname.
- [ ] Client dùng cổng container mà tiến trình server đang lắng nghe.
- [ ] Không dùng localhost để gọi service khác.
- [ ] Không dùng host port cho giao tiếp nội bộ.
- [ ] Server bind vào interface phù hợp trong network namespace.
- [ ] Chỉ publish port cho service cần truy cập từ host hoặc bên ngoài.
- [ ] Đã hiểu EXPOSE và expose không thay thế ports.
- [ ] Network được tách theo tầng và nguyên tắc tối thiểu.
- [ ] External network chỉ được dùng khi cần chia sẻ giữa project.
- [ ] Alias không trùng và có phạm vi network rõ ràng.
- [ ] Ứng dụng xử lý reconnect khi container đích được thay thế.
- [ ] depends_on không bị nhầm với bảo đảm dependency luôn sẵn sàng.
- [ ] Có timeout, retry và health/readiness phù hợp.
- [ ] Không dùng container_name cố định cho service cần scale.
- [ ] Đã kiểm tra DNS, port, route và authentication từ đúng client.
- [ ] Database/cache không bị publish ra host ngoài nhu cầu.

## 17. Kết luận

Docker Compose tạo DNS nội bộ cho các service cùng tham gia một network. Client có thể dùng service name hoặc network alias làm hostname và kết nối tới cổng mà ứng dụng đích lắng nghe bên trong container, chẳng hạn api:8080 hoặc database:5432. Cơ chế này giữ cấu hình ổn định khi container được tạo lại và IP thay đổi.

Cần phân biệt cổng container với cổng host được publish. Giao tiếp nội bộ thường không cần ports; chỉ publish khi client ngoài Docker cần truy cập. Network riêng giúp giới hạn service nào có thể tìm và kết nối nhau, còn health check, timeout, retry và reconnect giúp ứng dụng chịu được vòng đời thay đổi của container. Khi thiết kế theo service name, container port và network membership rõ ràng, ứng dụng nhiều container dễ triển khai, mở rộng và chẩn đoán hơn.
