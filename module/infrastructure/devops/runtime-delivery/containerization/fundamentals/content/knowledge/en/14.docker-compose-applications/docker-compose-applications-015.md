# Mở rộng số container của service và xử lý xung đột cổng host

> **Chương:** Chạy ứng dụng nhiều container bằng Docker Compose

Trong module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**, người học tìm hiểu cách container đóng gói và cô lập ứng dụng thông qua image, layers, runtime, namespaces và cgroups; đồng thời thực hành xây dựng, phân phối và chạy image, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai. Khi ứng dụng cần phục vụ nhiều request hoặc xử lý nhiều job đồng thời, có thể chạy nhiều container từ cùng một service để tăng năng lực xử lý và duy trì dịch vụ khi một instance gặp lỗi.

Docker Compose hỗ trợ mở rộng số container của service bằng tùy chọn `--scale`. Tuy nhiên, mỗi replica là một container riêng, có địa chỉ mạng và vòng đời riêng. Nếu tất cả replica cùng yêu cầu bind một host port cố định, Docker không thể gắn nhiều container vào cùng một endpoint host IP, port và protocol. Vì vậy, cần thiết kế đường truy cập phù hợp: giao tiếp nội bộ qua service name, cấp host port động khi thật sự cần truy cập từng replica, hoặc đặt reverse proxy/load balancer ở phía trước.

## 1. Replica là gì và khi nào cần scale?

Một service trong Compose mô tả cách tạo container: image hoặc build context, command, environment, network, volume, health check và các thuộc tính runtime khác. Khi scale service lên nhiều replica, Compose tạo nhiều container dựa trên cùng định nghĩa service.

Ví dụ service `api` có thể có ba container:

```mermaid
flowchart TB
    C["Docker Compose project"] --> S["Service: api"]
    S --> A["api-1"]
    S --> B["api-2"]
    S --> D["api-3"]
    A --> N["Docker network"]
    B --> N
    D --> N
    N --> DB["Service: db"]
```

Các replica dùng chung cấu hình service nhưng mỗi container có:

- Container ID và tên riêng.
- Network endpoint và địa chỉ IP riêng.
- Process tree và filesystem writable layer riêng.
- Log và trạng thái riêng.
- Các volume được mount theo định nghĩa service.
- Cùng image và các giá trị cấu hình được khai báo, trừ phần được cấp riêng bởi nền tảng hoặc ứng dụng.

Scale phù hợp với service stateless hoặc service đã được thiết kế để chạy nhiều instance. Ví dụ: API stateless, web frontend, worker xử lý message độc lập, tác vụ chuyển đổi file hoặc consumer có cơ chế phân phối công việc.

Không nên scale một service chỉ vì CPU cao mà chưa tìm nguyên nhân. Nút thắt có thể nằm ở database, giới hạn kết nối, lock, storage, external API hoặc cấu hình tài nguyên. Thêm replica có thể làm tăng tải lên dependency và khiến hệ thống kém ổn định hơn.

## 2. Scale service bằng Docker Compose

### 2.1. Dùng --scale

Lệnh phổ biến:

```bash
docker compose up -d --scale api=3
```

Lệnh yêu cầu Compose đưa service `api` về ba container. Nếu project chưa chạy, Compose tạo và khởi chạy các service cần thiết. Nếu service đang chạy với một hoặc hai container, Compose điều chỉnh số lượng để đạt ba replica.

Có thể scale nhiều service trong cùng lệnh:

```bash
docker compose up -d \
  --scale api=3 \
  --scale worker=4
```

Tên sau `--scale` là tên service trong Compose file, không phải tên container. Số lượng là số replica mong muốn, không phải số container tăng thêm. Ví dụ, từ ba lên năm dùng `--scale api=5`.

### 2.2. Scale up và scale down

Scale up:

```bash
docker compose up -d --scale api=5
```

Compose tạo thêm container để đạt năm replica.

Scale down:

```bash
docker compose up -d --scale api=2
```

Compose loại bỏ số container dư để còn hai replica. Việc giảm replica có thể kết thúc process đang xử lý request hoặc job trên container bị loại bỏ. Ứng dụng cần hỗ trợ graceful shutdown, drain request, ack/requeue message và lưu trạng thái công việc phù hợp.

Không dựa vào thứ tự tên replica để quyết định container nào sẽ bị loại bỏ. Nếu mỗi replica giữ dữ liệu cục bộ trong writable layer, dữ liệu đó có thể mất khi container bị xóa. Dữ liệu cần tồn tại lâu dài phải được lưu trong database, object storage hoặc volume được thiết kế cho nhiều instance.

### 2.3. Kiểm tra số lượng replica

Xem service và trạng thái container:

```bash
docker compose ps
docker compose ps api
```

Xem cả container đã dừng:

```bash
docker compose ps --all
```

Có thể xem số container thuộc service qua danh sách container của project. Tên container thường có dạng kết hợp project, service và chỉ số replica, ví dụ `orders-api-1`, `orders-api-2`, `orders-api-3`. Không nên hard-code tên container vào cấu hình ứng dụng vì container có thể được tạo lại và tên/ID có thể thay đổi theo vòng đời project.

Xem log của toàn bộ replica thuộc service:

```bash
docker compose logs --tail=100 api
```

Theo dõi log trực tiếp:

```bash
docker compose logs -f api
```

Compose gom log theo container và gắn nhãn tên service/container để dễ nhận diện replica phát sinh thông báo.

## 3. Cấu hình service có thể scale

Một service stateless cơ bản:

```yaml
services:
  api:
    image: orders-api:2.4
    environment:
      APP_ENV: production
      HTTP_PORT: "8080"
    expose:
      - "8080"
    networks:
      - app-net

networks:
  app-net:
```

Scale service:

```bash
docker compose up -d --scale api=3
```

Trong ví dụ này, `api` không khai báo host port cố định. Các container tham gia cùng network và có thể giao tiếp với các service khác trong project qua service discovery của Docker.

### 3.1. Không đặt container_name cố định

Không đặt `container_name` cố định cho service cần nhiều replica:

```yaml
services:
  api:
    image: orders-api:2.4
    container_name: orders-api
```

Một tên container cố định chỉ có thể thuộc về một container tại một thời điểm. Compose không thể tạo nhiều replica cùng dùng tên đó. Khi scale service có `container_name`, Compose sẽ từ chối hoặc không thể tạo thêm replica theo yêu cầu.

Hãy để Compose tự đặt tên container. Nếu cần định danh cho log hoặc telemetry, dùng hostname/container metadata hoặc biến môi trường được cấp theo cơ chế phù hợp; không gắn logic nghiệp vụ vào chỉ số replica.

### 3.2. Service phải hỗ trợ chạy song song

Trước khi scale, xác nhận ứng dụng có thể chạy nhiều instance:

- Request có phụ thuộc session lưu trong memory của một process không?
- Job có thể được hai worker nhận cùng lúc không?
- Có dùng file cục bộ làm trạng thái dùng chung không?
- Có ghi vào cùng một volume hoặc file mà không có khóa không?
- Có giới hạn số connection tới database hoặc API bên ngoài không?
- Có cơ chế idempotency, retry và xử lý duplicate không?

Với API có session, nên chuyển session sang store dùng chung hoặc dùng cơ chế xác thực stateless phù hợp. Với worker, dùng queue có semantics rõ và thiết kế xử lý message an toàn khi giao lại. Với tác vụ có trạng thái, lưu trạng thái ở dependency dùng chung và bảo đảm thao tác đồng thời được kiểm soát.

## 4. Vì sao host port cố định gây xung đột?

Xét cấu hình:

```yaml
services:
  api:
    image: orders-api:2.4
    ports:
      - "8080:8080"
```

Mapping này yêu cầu mỗi container bind host port `8080` và chuyển traffic đến container port `8080`. Khi scale thành ba replica:

```bash
docker compose up -d --scale api=3
```

Cả ba container cùng muốn chiếm một endpoint host `0.0.0.0:8080/tcp`. Một host endpoint không thể được bind độc quyền bởi nhiều mapping container giống nhau. Docker có thể tạo được một container rồi thất bại khi tạo replica tiếp theo với lỗi port đã được cấp hoặc đang được sử dụng.

Mô hình xung đột:

```text
Host 0.0.0.0:8080/TCP
        |
        +----> api-1:8080
        |
        +----> api-2:8080   Xung đột cùng host endpoint
        |
        +----> api-3:8080   Xung đột cùng host endpoint
```

Xung đột được xét theo tổ hợp địa chỉ bind trên host, port và protocol. Cùng một số port có thể được dùng cho TCP và UDP riêng biệt, nhưng hai container không thể cùng chiếm một host IP/port/protocol giống nhau bằng các mapping độc lập thông thường.

Không phải container port gây xung đột. Nhiều container có thể cùng lắng nghe `8080` bên trong network namespace riêng. Vấn đề phát sinh ở host port khi nhiều replica cùng yêu cầu một endpoint host.

## 5. Phân biệt container port và host port

Container port thuộc network namespace của từng container. Do đó, các replica có thể cùng lắng nghe một cổng:

| Replica | Địa chỉ container | Listener |
|---|---|---|
| `api-1` | `172.20.0.2` | `0.0.0.0:8080/TCP` |
| `api-2` | `172.20.0.3` | `0.0.0.0:8080/TCP` |
| `api-3` | `172.20.0.4` | `0.0.0.0:8080/TCP` |

Các địa chỉ trên chỉ minh họa; IP thực do Docker network cấp.

Host port thuộc network namespace của máy host. Nếu muốn publish từng replica ra host, mỗi replica phải có host endpoint không xung đột, hoặc phải có một thành phần trung gian nhận traffic tại một host port ổn định rồi phân phối đến các replica.

Ứng dụng trong container cũng cần bind vào địa chỉ phù hợp. Với service nhận traffic từ Docker network, listener thường cần bind `0.0.0.0:8080` bên trong container. Nếu chỉ bind `127.0.0.1:8080`, request đến địa chỉ IP của container có thể không tới được listener.

## 6. Cách 1: Không publish host port, dùng service discovery nội bộ

Đây thường là cách đơn giản nhất khi các service chỉ cần giao tiếp với nhau trong cùng Docker network.

Ví dụ:

```yaml
services:
  api:
    image: orders-api:2.4
    expose:
      - "8080"
    networks:
      - backend

  worker:
    image: orders-worker:2.4
    environment:
      API_URL: http://api:8080
    networks:
      - backend

networks:
  backend:
```

Scale API:

```bash
docker compose up -d --scale api=3
```

Worker sử dụng hostname service `api` và container port `8080`. Docker cung cấp DNS nội bộ cho các service trên network. Các replica có endpoint riêng nhưng cùng tham gia service discovery theo tên service.

`expose` giúp mô tả các cổng nội bộ mà service dự kiến sử dụng; nó không publish host port. Trong user-defined network, container cùng network có thể kết nối đến listener của nhau ngay cả khi không khai báo `expose`. Việc khai báo này chủ yếu làm cấu hình rõ ràng hơn.

Không dùng IP container cố định trong cấu hình client. IP có thể thay đổi khi container được recreate hoặc scale. Dùng service name để tránh phụ thuộc vào địa chỉ tạm thời.

Service discovery cung cấp cách tìm endpoint; nó không đồng nghĩa ứng dụng tự động phân phối request hoàn hảo giữa mọi replica. Client hoặc proxy cần xử lý nhiều endpoint, retry và health phù hợp. Hành vi DNS cache và cách chọn địa chỉ phụ thuộc client runtime.

## 7. Cách 2: Publish host port động cho từng replica

Nếu cần truy cập từng container trực tiếp từ host để debug hoặc thử nghiệm, có thể không chỉ định host port. Docker sẽ cấp một host port khả dụng cho mỗi container.

Ví dụ Compose:

```yaml
services:
  api:
    image: orders-api:2.4
    ports:
      - "8080"
```

Scale:

```bash
docker compose up -d --scale api=3
```

Mỗi replica lắng nghe container port `8080`, còn Docker cấp host port động riêng cho từng container. Các port được cấp có thể khác nhau giữa những lần tạo lại.

Xem mapping:

```bash
docker compose ps
```

Hoặc xem mapping của service:

```bash
docker compose port api 8080
```

Khi có nhiều replica, kiểm tra danh sách container và mapping của từng container; không giả định một host port duy nhất đại diện cho toàn bộ replica. Host port động hữu ích cho lab và chẩn đoán nhưng không phù hợp làm endpoint cố định cho client production.

Nếu cần truy cập từ máy khác, kiểm tra địa chỉ bind mà Docker sử dụng, firewall và route. Không đưa host port động vào cấu hình client lâu dài vì port có thể thay đổi khi container được tạo lại.

## 8. Cách 3: Đặt reverse proxy hoặc load balancer phía trước

Trong triển khai ứng dụng web, mô hình thường dùng là chỉ publish một cổng của reverse proxy hoặc load balancer. Các replica API không publish host port; proxy kết nối đến service qua Docker network.

Sơ đồ:

```mermaid
flowchart TB
    U["Client"] --> P["Reverse proxy :80/:443"]
    P --> N["Docker network"]
    N --> A["api replica 1 :8080"]
    N --> B["api replica 2 :8080"]
    N --> C["api replica 3 :8080"]
```

Compose minh họa:

```yaml
services:
  proxy:
    image: nginx:alpine
    ports:
      - "80:80"
    networks:
      - frontend
      - backend
    depends_on:
      - api

  api:
    image: orders-api:2.4
    expose:
      - "8080"
    networks:
      - backend

networks:
  frontend:
  backend:
```

Scale API:

```bash
docker compose up -d --scale api=3
```

Proxy chỉ chiếm host port `80` (và có thể `443` nếu cấu hình TLS). Các API replica dùng cùng container port `8080` trong network riêng. Cấu hình upstream của proxy phải nhận diện các replica đang hoạt động và phân phối request theo chính sách mong muốn.

Ví dụ trên chỉ thể hiện cấu trúc network; image proxy cần được cung cấp cấu hình upstream tương ứng. Không giả định mọi proxy tự động phát hiện replica mới chỉ vì service name tồn tại. Cần chọn cơ chế discovery phù hợp, như DNS resolver động, template/config reload, Docker provider hoặc control plane của load balancer.

### 8.1. Chọn thuật toán phân phối

Load balancer có thể phân phối request theo:

- **Round robin:** lần lượt chọn các backend.
- **Least connections:** ưu tiên backend có ít kết nối đang mở.
- **Weighted balancing:** phân phối theo trọng số năng lực.
- **Hash hoặc affinity:** giữ một client/session gắn với backend theo khóa.

Không phải thuật toán nào cũng phù hợp mọi ứng dụng. Với API stateless, round robin thường đủ cho tải đơn giản. Với kết nối dài, WebSocket hoặc request có thời gian xử lý khác nhau, cần cân nhắc least connections hoặc chính sách khác. Session affinity chỉ nên dùng khi thật sự cần và hiểu rõ tác động khi replica bị thay thế.

### 8.2. Health check và loại backend không khỏe

Load balancer nên ngừng gửi request đến replica không khỏe. Có thể dùng health check trong Compose để quan sát trạng thái container:

```yaml
services:
  api:
    image: orders-api:2.4
    healthcheck:
      test: ["CMD", "curl", "-f", "http://localhost:8080/health"]
      interval: 10s
      timeout: 3s
      retries: 3
```

Ví dụ này yêu cầu image có `curl`; nếu image không có, dùng health check command phù hợp với runtime của ứng dụng. Health status của Docker không tự cấu hình mọi reverse proxy. Proxy cần được nối với cơ chế kiểm tra backend tương ứng.

`depends_on` có thể kiểm soát thứ tự khởi chạy và, khi dùng điều kiện health phù hợp, chờ dependency healthy trong phạm vi Compose hỗ trợ. Nó không thay thế health check và cơ chế retry của ứng dụng khi dependency thay đổi trạng thái sau đó.

## 9. Cách 4: Cấp host port khác nhau cho từng instance

Có thể gán các host port khác nhau nếu tạo từng instance như những service riêng biệt:

```yaml
services:
  api-a:
    image: orders-api:2.4
    ports:
      - "18081:8080"

  api-b:
    image: orders-api:2.4
    ports:
      - "18082:8080"

  api-c:
    image: orders-api:2.4
    ports:
      - "18083:8080"
```

Cách này giúp mỗi instance có endpoint host cố định, phù hợp với lab hoặc một hệ thống nhỏ cần truy cập trực tiếp từng node. Tuy nhiên, các instance là ba service riêng biệt nên phải quản lý cấu hình lặp, scale và cập nhật riêng. Đây không phải cách mở rộng một service bằng `--scale`.

Với một service được scale, không thể đặt một host port cố định khác nhau cho từng replica bằng một mapping duy nhất trong định nghĩa service. Hãy dùng host port động hoặc reverse proxy/load balancer nếu cần mở rộng linh hoạt.

## 10. Cổng host, địa chỉ bind và protocol

Xung đột port không chỉ xét số port. Docker cần bind một endpoint gồm địa chỉ host, port và protocol.

Ví dụ hai mapping có thể cùng dùng số port `8080` nếu bind trên hai địa chỉ host khác nhau:

```bash
docker run -d --name api-local \
  -p 127.0.0.1:8080:8080/tcp \
  orders-api:2.4

docker run -d --name api-lan \
  -p 192.0.2.20:8080:8080/tcp \
  orders-api:2.4
```

`192.0.2.20` chỉ là địa chỉ tài liệu minh họa. Địa chỉ bind phải thực sự được gán cho host. Cách này không giải quyết việc scale nhiều replica cùng bind một địa chỉ host cụ thể và một port giống nhau.

TCP và UDP là hai protocol khác nhau. Một ứng dụng có thể publish cả hai trên cùng số port:

```yaml
services:
  dns:
    image: dns-image:1.0
    ports:
      - "127.0.0.1:1053:53/udp"
      - "127.0.0.1:1053:53/tcp"
```

Đây là một service duy nhất công bố hai protocol. Nếu scale nhiều replica, mỗi replica vẫn cần host endpoint riêng cho từng protocol hoặc cần một kiến trúc front-end phân phối traffic phù hợp.

### 10.1. Bind vào loopback không giải quyết xung đột giữa replica

Ví dụ:

```yaml
services:
  api:
    image: orders-api:2.4
    ports:
      - "127.0.0.1:8080:8080"
```

Bind vào `127.0.0.1` giới hạn phạm vi truy cập trên host, nhưng khi scale ba replica, cả ba vẫn yêu cầu cùng `127.0.0.1:8080/tcp`. Chỉ thay `0.0.0.0` bằng `127.0.0.1` không làm endpoint đó trở nên dùng chung được.

Muốn giữ loopback và scale nhiều replica, dùng host port động hoặc chỉ publish một proxy trên loopback rồi để proxy truy cập các API replica qua Docker network.

## 11. Lưu ý về volume và dữ liệu khi scale

Compose áp dụng cùng khai báo volume cho các replica của một service. Nếu nhiều replica mount cùng named volume ở chế độ ghi, chúng có thể cùng đọc/ghi vào một vùng dữ liệu.

Điều này phù hợp khi ứng dụng được thiết kế để chia sẻ filesystem và xử lý đồng thời an toàn. Nó nguy hiểm nếu mỗi replica giả định rằng file hoặc thư mục là riêng tư và không có process khác sửa cùng lúc.

Các trường hợp cần đánh giá:

- File upload có tên trùng nhau giữa các request.
- File tạm hoặc cache cục bộ được dùng như trạng thái nghiệp vụ.
- SQLite hoặc database file được nhiều process truy cập.
- Job worker cùng sửa một file trạng thái.
- Log file được nhiều process ghi đồng thời.
- Volume backend không hỗ trợ semantics khóa hoặc chia sẻ cần thiết.

Với API stateless, nên lưu file upload trong object storage hoặc dịch vụ lưu trữ dùng chung được thiết kế cho truy cập đồng thời. Với database, dùng database service riêng và cơ chế replication/clustering của chính database; không scale database container như một web API stateless.

Dữ liệu cần gắn riêng cho từng replica đòi hỏi chiến lược định danh và vòng đời storage rõ ràng. Compose local không tự biến một volume dùng chung thành một hệ thống lưu trữ stateful có khả năng phân vùng và đồng bộ.

## 12. Giới hạn tài nguyên và khả năng thực sự của scale

Scale tăng số process/container nhưng không tự tăng tài nguyên vật lý của host. Ba replica có thể cùng tranh CPU, memory, file descriptor, network bandwidth và connection pool.

Trước khi tăng replica, kiểm tra:

- CPU và memory hiện tại của host.
- CPU/memory request hoặc limit nếu nền tảng hỗ trợ.
- Số connection tối đa của database.
- Rate limit của external API.
- Số worker thread/process bên trong mỗi container.
- Thời gian xử lý và độ dài queue.
- Khả năng của load balancer và network.

Nếu mỗi API replica mở 30 connection database, scale từ hai lên mười replica có thể làm tăng connection từ 60 lên 300. Database có thể trở thành nút thắt dù API còn nhiều CPU trống.

Scale theo số liệu: latency, throughput, error rate, queue depth, CPU, memory và dependency saturation. Tăng replica từng bước, quan sát tác động và có khả năng scale down khi tải giảm.

## 13. Scale worker và xử lý công việc song song

Worker thường dễ scale hơn API vì không cần publish host port. Các replica cùng kết nối đến broker hoặc queue và nhận job theo semantics của hệ thống.

Ví dụ:

```yaml
services:
  worker:
    image: orders-worker:2.4
    environment:
      QUEUE_NAME: orders
    networks:
      - backend
    restart: unless-stopped

networks:
  backend:
```

Chạy bốn worker:

```bash
docker compose up -d --scale worker=4
```

Mỗi worker nhận job từ queue. Broker quyết định cách phân phối message; Compose chỉ tạo số container theo yêu cầu. Cần bảo đảm:

- Job có thể retry an toàn.
- Handler idempotent hoặc có cơ chế chống xử lý trùng.
- Ack chỉ sau khi công việc hoàn tất theo semantics của broker.
- Worker xử lý SIGTERM, ngừng nhận job mới và drain job đang chạy.
- Job dài có checkpoint hoặc khả năng tiếp tục nếu worker bị thay thế.
- Số worker không vượt quá năng lực broker và dependency.

Scale down worker sẽ kết thúc một số container. Nếu worker không xử lý graceful shutdown, job đang chạy có thể bị gián đoạn và phải được giao lại theo cấu hình queue.

## 14. Scale service bằng trường deploy.replicas

Compose file có thể mô tả số replica mong muốn bằng `deploy.replicas` trong những triển khai hỗ trợ:

```yaml
services:
  api:
    image: orders-api:2.4
    deploy:
      replicas: 3
```

Có thể điều chỉnh số lượng trực tiếp bằng CLI:

```bash
docker compose up -d --scale api=5
```

Tùy chọn `--scale` ghi đè số replica được khai báo trong `deploy.replicas` cho lần thao tác đó. Hãy chọn một nguồn cấu hình chính để tránh khó hiểu khi số replica trong file và lệnh triển khai khác nhau.

Compose CLI và các nền tảng điều phối khác nhau có thể hỗ trợ các thuộc tính `deploy` ở mức khác nhau. Nếu cần hành vi portable, kiểm tra phiên bản Compose và môi trường triển khai thực tế. Không nhầm `deploy.replicas` của Compose với việc scheduler cluster tự động scale theo CPU; Compose local không cung cấp autoscaling dựa trên metric.

## 15. Quan sát từng replica và chẩn đoán xung đột port

### 15.1. Xem trạng thái và tên container

```bash
docker compose ps --all
```

Danh sách cho biết container nào đang chạy, dừng hoặc lỗi. Nếu chỉ có một replica trong khi yêu cầu ba, xem trạng thái và thông báo lỗi của những lần tạo container thất bại.

### 15.2. Xem log theo service và container

```bash
docker compose logs --tail=100 api
docker compose logs -f api
```

Nếu log nhiều replica bị trộn, nhận diện tên container trong prefix của từng dòng. Có thể xem log một container cụ thể bằng Docker CLI:

```bash
docker logs --tail=100 orders-api-2
```

Tên container ví dụ cần thay bằng tên thực tế trong `docker compose ps`.

### 15.3. Xem mapping cổng

```bash
docker compose ps
docker compose port api 8080
docker ps --format "table {{.Names}}\t{{.Ports}}"
```

`docker compose port` giúp xem host mapping của service port. Với nhiều replica dùng port host động, đối chiếu danh sách từng container trong `docker compose ps` và cột `PORTS` của `docker ps`.

### 15.4. Kiểm tra host port đang được sử dụng

Trên Linux:

```bash
sudo ss -lntup
docker ps --format "table {{.Names}}\t{{.Ports}}"
```

Trên Windows có thể dùng:

```powershell
Get-NetTCPConnection -LocalPort 8080
Get-NetUDPEndpoint -LocalPort 8080
```

Docker có thể dùng NAT rules thay vì tiến trình user-space listen trên host port. Vì vậy, không thấy process trong `ss` hoặc `Get-NetTCPConnection` không tự chứng minh port chưa được Docker publish. Kiểm tra cả Docker container mapping và firewall/NAT.

### 15.5. Nhận diện lỗi port đã được cấp

Thông báo lỗi có thể nói rằng port đã được allocated, address already in use hoặc không thể bind endpoint. Trình tự xử lý:

1. Xem service nào đang publish host port bị trùng.
2. Kiểm tra container/project cũ còn tồn tại không.
3. Kiểm tra tiến trình host đang dùng port.
4. Xác nhận host IP và protocol của mapping.
5. Chọn host port khác, bỏ host port để dùng dynamic allocation, hoặc bỏ publish ở replica.
6. Chạy lại `docker compose up -d --scale ...`.
7. Kiểm tra đủ số replica và mapping sau khi khởi chạy.

Không xóa container hoặc process của project khác chỉ để giải phóng port khi chưa xác định chủ sở hữu.

## 16. Quy trình thực hành: scale API và xử lý port conflict

Bài thực hành dùng một API mẫu lắng nghe TCP port `8080` trong container. Thay image bằng image thử nghiệm của bạn nếu cần.

### Bước 1: Tạo cấu hình có host port cố định

```yaml
services:
  api:
    image: hashicorp/http-echo:1.0.0
    command: ["-listen=:8080", "-text=hello"]
    ports:
      - "18080:8080"
```

Cấu hình này chỉ minh họa xung đột host port. Image phải có khả năng lắng nghe port `8080` như command đã khai báo.

### Bước 2: Khởi chạy một replica

```bash
docker compose up -d --scale api=1
docker compose ps
```

Xác nhận một container hoạt động và host port `18080` được publish.

### Bước 3: Thử scale lên ba

```bash
docker compose up -d --scale api=3
```

Vì mọi replica đều yêu cầu cùng host endpoint `18080/tcp`, Compose không thể bind mapping đó cho tất cả container. Quan sát lỗi và trạng thái project; không kết luận scale thành công chỉ dựa trên việc một container còn chạy.

### Bước 4: Bỏ host port cố định

Sửa service để không có `ports`:

```yaml
services:
  api:
    image: hashicorp/http-echo:1.0.0
    command: ["-listen=:8080", "-text=hello"]
    expose:
      - "8080"
```

Khởi chạy lại:

```bash
docker compose up -d --scale api=3
docker compose ps
```

Các replica có thể cùng lắng nghe container port `8080` trong network riêng. Service khác trong project truy cập qua tên `api` và port `8080`.

### Bước 5: Nếu cần host truy cập từng replica

Dùng mapping container port đơn lẻ để Docker cấp host port động:

```yaml
services:
  api:
    image: hashicorp/http-echo:1.0.0
    command: ["-listen=:8080", "-text=hello"]
    ports:
      - "8080"
```

Tạo lại ba replica và xem các host port được cấp:

```bash
docker compose up -d --scale api=3
docker compose ps
```

Các host port có thể thay đổi sau khi recreate. Chỉ dùng cách này cho debug hoặc client có thể nhận endpoint động. Với ứng dụng production, đặt reverse proxy/load balancer ở phía trước thường phù hợp hơn.

### Bước 6: Thu dọn

```bash
docker compose down
```

Lệnh này dừng và xóa container cùng network do project quản lý. Named volume được giữ mặc định; không thêm `-v` nếu không có chủ đích xóa dữ liệu.

## 17. Lỗi thường gặp và cách xử lý

**Scale lên nhưng chỉ có một replica chạy.** Kiểm tra lỗi tạo container trong output của `docker compose up`, đặc biệt host port cố định, `container_name`, volume mount hoặc image startup.

**Lỗi port already allocated.** Nhiều replica đang yêu cầu cùng host IP/port/protocol. Bỏ host port cố định, dùng port động hoặc đặt load balancer phía trước.

**Đã bỏ `ports` nhưng service khác không kết nối được.** Kiểm tra hai service có cùng Docker network không, ứng dụng có bind `0.0.0.0` trong container không và client có dùng đúng service name/container port không.

**Host truy cập được một replica nhưng không biết replica còn lại.** Dùng `docker compose ps` và mapping từng container. Nếu cần endpoint ổn định, dùng reverse proxy thay vì để client ghi nhớ host port động.

**Scale worker làm job bị xử lý hai lần.** Kiểm tra ack/retry, visibility timeout, lock, idempotency và hành vi graceful shutdown. Compose chỉ tạo replica, không bảo đảm semantics của queue.

**Replica ghi đè file của nhau.** Nhiều container có thể mount cùng volume. Tách dữ liệu theo key/namespace, dùng storage hỗ trợ concurrency hoặc chuyển trạng thái sang dịch vụ dữ liệu phù hợp.

**Scale nhiều replica làm database quá tải.** Tính tổng connection pool, giới hạn query và throughput. Giảm số replica hoặc giới hạn pool mỗi container, sau đó scale theo metric.

**Proxy chỉ gửi request đến một replica.** Kiểm tra cách proxy resolve service name, cache DNS, danh sách upstream và health check. Không giả định service discovery tự tạo load balancing theo thuật toán mong muốn.

**Replica mới khởi động nhưng nhận request quá sớm.** Dùng health check/readiness phù hợp, retry khi dependency chưa sẵn sàng và cấu hình load balancer chỉ gửi traffic đến backend khỏe.

**Không thể scale service có `container_name`.** Bỏ tên container cố định để Compose tự đặt tên riêng cho từng replica.

## 18. Checklist trước khi scale service

Trước khi tăng hoặc giảm replica, xác nhận:

- [ ] Service có thể chạy song song nhiều instance.
- [ ] Không khai báo `container_name` cố định.
- [ ] Không có host port cố định bị dùng chung giữa các replica.
- [ ] Service-to-service traffic dùng Docker network và service name.
- [ ] Có reverse proxy/load balancer nếu cần endpoint host ổn định.
- [ ] Nếu dùng host port động, client có thể nhận và sử dụng endpoint thay đổi.
- [ ] Ứng dụng bind đúng interface và container port.
- [ ] Volume dùng chung có semantics đọc/ghi an toàn cho nhiều instance.
- [ ] Session, cache, lock và job state không chỉ nằm trong memory cục bộ.
- [ ] Database connection pool và giới hạn dependency phù hợp tổng số replica.
- [ ] Health check và graceful shutdown hoạt động.
- [ ] Đã xác định cách quan sát log, trạng thái và mapping của từng replica.
- [ ] Có metric để đánh giá hiệu quả scale up/scale down.
- [ ] Đã kiểm tra tác động khi giảm replica và kết thúc công việc đang chạy.

## 19. Kết luận

Docker Compose mở rộng số container của một service bằng `docker compose up -d --scale SERVICE=N`. Các replica dùng chung định nghĩa service nhưng có container ID, network endpoint và vòng đời riêng. Service stateless hoặc worker được thiết kế cho xử lý song song thường phù hợp để scale; service stateful cần chiến lược dữ liệu và đồng bộ rõ ràng.

Xung đột host port xảy ra khi nhiều replica cùng bind một host IP, port và protocol. Container port có thể giống nhau giữa các replica vì mỗi container có network namespace riêng. Với giao tiếp nội bộ, dùng service name trên Docker network và không publish host port. Nếu cần truy cập trực tiếp, có thể cấp host port động; nếu cần endpoint ổn định cho client, đặt reverse proxy hoặc load balancer trước các replica. Luôn kiểm tra số lượng container, health, log, mapping và năng lực của dependency sau mỗi lần scale.

