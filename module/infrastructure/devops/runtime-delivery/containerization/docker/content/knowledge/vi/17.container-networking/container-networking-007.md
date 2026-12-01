# Nhiều mạng cho một container và tách luồng giao tiếp

Một hệ thống Docker có ba vai trò: web frontend nhận yêu cầu từ người dùng, API xử lý nghiệp vụ và database lưu dữ liệu. Cách nhanh nhất có thể là đặt cả ba container vào cùng một Docker network. Tuy nhiên, khi đó frontend cũng có thể thử kết nối trực tiếp đến database, dù kiến trúc mong muốn mọi truy cập dữ liệu phải đi qua API.

Một phương án tốt hơn là đặt **frontend và API trên mạng phía trước**, **API và database trên mạng phía sau**. API tham gia **hai mạng cùng lúc**, còn frontend và database chỉ tham gia mạng phù hợp với vai trò của mình. Trong Docker, đây là cách sử dụng **nhiều network attachments cho một container** để tổ chức đường đi của lưu lượng.

Bài thuộc chương **Mạng container** trong module Docker. Nội dung tập trung vào mạng bridge do người dùng tạo, định danh và DNS trong từng mạng, `docker network connect/disconnect`, cách Compose khai báo nhiều mạng, kiểm thử kết nối và những giới hạn bảo mật quan trọng của mô hình container đa mạng.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích vì sao một container có thể tham gia nhiều Docker network và có địa chỉ IP khác nhau trên từng mạng.
2. Thiết kế sơ đồ **front network → API đa mạng → back network** để tổ chức luồng giao tiếp.
3. Tạo, gắn và tháo network cho container bằng `docker network create`, `docker network connect` và `docker network disconnect`.
4. Phân biệt tên container, DNS alias theo network, IP của endpoint, địa chỉ loopback và cổng công bố ra host.
5. Kiểm tra network attachments bằng `docker inspect`, `docker network inspect` và phép thử từ **đúng container nguồn**.
6. Viết cấu hình Docker Compose sử dụng nhiều mạng, `networks` và `internal: true` đúng mục đích.
7. Hiểu giới hạn của việc phân mạng: một container nằm trên hai mạng có thể chủ động chuyển tiếp dữ liệu ở **mức ứng dụng**, và chỉ thêm mạng không tự tạo security policy hoàn chỉnh.
8. Chẩn đoán lỗi DNS, sai network, route/default gateway, bind address, port publishing hoặc network isolation.

## 1. Một container tham gia nhiều mạng nghĩa là gì?

Trên Docker Engine Linux, một container thông thường có **network namespace** riêng. Namespace này chứa các network interfaces, địa chỉ IP, bảng định tuyến và trạng thái socket của container. Khi container được nối vào một Docker network dạng bridge, Docker thiết lập một endpoint và giao diện mạng tương ứng.

Một container có thể có nhiều endpoint, ví dụ:

```text
Container: api
  lo                 127.0.0.1
  interface trên front_net   172.x.x.x
  interface trên back_net    172.y.y.y
```

Các địa chỉ IP chỉ là ví dụ; **Docker có thể cấp giá trị khác** tùy subnet, thứ tự tạo network và cấu hình IPAM.

**Các điều cần nhớ:**

- Container vẫn là **một container**, một tiến trình ứng dụng và thường là **một network namespace**; nó không biến thành hai container khi nối thêm mạng.
- Mỗi network attachment có endpoint, IP, DNS aliases và cấu hình liên quan của **riêng mạng đó**.
- Hai container có thể liên lạc trực tiếp qua Docker network khi chúng cùng tham gia mạng, ứng dụng đang lắng nghe trên địa chỉ/cổng phù hợp và chính sách mạng cho phép.
- Một container nằm trên **hai mạng** có thể trực tiếp truy cập các dịch vụ ở **cả hai mạng**, không cần đưa toàn bộ các container khác lên chung một mạng.

```mermaid
flowchart LR
    W["Web frontend"] --- F["front_net"]
    F --- A["API: tham gia hai mạng"]
    A --- B["back_net"]
    B --- D["Database"]
```

Trong sơ đồ, frontend và database không cùng một mạng. API là điểm tiếp xúc với hai phía.

**Quan trọng:** sơ đồ chỉ thể hiện *kết nối network*, không mặc định API là router hoặc gateway IP. Một ứng dụng API có thể **nhận HTTP request phía trước rồi mở TCP connection tới database ở phía sau**. Đó là chuyển tiếp luồng xử lý ở **mức ứng dụng**, khác với cấu hình kernel để chuyển tiếp IP packet giữa hai network.

## 2. User-defined bridge là điểm bắt đầu phù hợp

Docker thường có network `bridge` mặc định, nhưng khi xây một hệ thống nhiều service trên một Docker Engine, nên ưu tiên **user-defined bridge networks** để quản lý nhóm container và DNS dễ hiểu hơn.

Tạo hai mạng riêng:

```bash
docker network create --driver bridge demo_front
docker network create --driver bridge demo_back
```

Đây là hai network được Docker quản lý trên **Docker daemon hiện tại**. Kiểm tra:

```bash
docker network ls
docker network inspect demo_front
docker network inspect demo_back
```

### Phân biệt default bridge và user-defined bridge

| Khía cạnh | Network `bridge` mặc định | User-defined bridge |
| --- | --- | --- |
| Tạo network | Docker thường tạo sẵn | `docker network create` hoặc Compose |
| DNS theo tên container | Không có cơ chế phân giải tên tự động tiện lợi như user-defined bridge; các cơ chế cũ có giới hạn | Có DNS tích hợp cho container cùng network |
| Nhóm container theo ứng dụng | Kém rõ ràng nếu nhiều dự án dùng chung | Dễ phân biệt front/back, môi trường hoặc dự án |
| Kết nối/tháo network khi container đang chạy | Không linh hoạt bằng mô hình user-defined | Hỗ trợ `docker network connect/disconnect` |
| Chính sách giao tiếp | Phụ thuộc driver/daemon | Cách ly theo network ở mức Docker bridge thông thường, vẫn cần kiểm tra các đường khác |

Docker sử dụng DNS tích hợp cho các container trên user-defined networks, thường thông qua địa chỉ resolver **`127.0.0.11` bên trong container**. Một container có thể tra tên các endpoint thuộc những network mà chính nó tham gia.

Đừng xem tên container là tên DNS toàn cục: **phân giải tên có phạm vi theo network**. Một container chỉ ở `demo_front` không tự tra được tên một service chỉ nối `demo_back`.

### Network không đồng nghĩa host Internet

Một user-defined bridge thông thường có thể cho phép container đi ra mạng ngoài qua cơ chế routing/NAT của Docker khi host cho phép. Không nên hiểu “tách thành hai bridge” nghĩa từng service đã bị cấm Internet. Cơ chế `internal: true`, cấu hình firewall, proxy và chính sách egress cần được xem xét riêng.

## 3. Thiết kế tách luồng: web, API và database

Xét ba service:

| Service | Network được tham gia | Luồng giao tiếp được thiết kế |
| --- | --- | --- |
| `web` | `front_net` | Gửi request tới `api` |
| `api` | `front_net` và `back_net` | Nhận request từ web; truy cập `db` |
| `db` | `back_net` | Chỉ nhận kết nối phục vụ dữ liệu từ các peer hợp lệ |

Một số đường đi dự kiến:

```text
web → api  : Có đường kết nối qua front_net
api → db   : Có đường kết nối qua back_net
web → db   : Không có đường kết nối trực tiếp trong topology bridge mặc định
```

Phát biểu cuối có **điều kiện**: frontend không có attachment trên back network và không có đường thay thế được mở bởi host, port publishing, proxy, routing hoặc chính sách đặc biệt. Mô hình mạng là **một lớp phân tách**, không phải tuyên bố bảo đảm an ninh tuyệt đối trong mọi cấu hình Docker/host.

### Tại sao API phải ở cả hai mạng?

Giả sử API cần truy cập PostgreSQL qua TCP 5432. Nếu API chỉ ở front network còn database chỉ ở back network, API thông thường không thể phân giải và mở kết nối trực tiếp tới database chỉ dựa trên tên `db`.

Khi nối API vào back network, endpoint đó có thể nhận DNS của `db` trong back network. Ứng dụng API vẫn phải:

- Có đúng hostname, port và credential database.
- Dùng giao thức/TLS phù hợp yêu cầu.
- Chỉ lắng nghe cổng HTTP cần thiết cho web.
- Không cung cấp endpoint làm lộ cơ sở dữ liệu hoặc cho phép request tùy ý từ bên ngoài.

### API đa mạng không tự động là firewall

Container API có thể chủ động kết nối đến nhiều dịch vụ. Nếu ứng dụng bị xâm nhập, kẻ tấn công có thể tận dụng quyền truy cập mạng của API để cố kết nối tới backend. Cần kết hợp phân tách network với **authentication, authorization, secret handling, least privilege và giám sát**.

Mặt khác, chỉ vì API thuộc hai mạng, Docker **không tự động bật IP forwarding giữa hai network**. Việc một ứng dụng trên API làm reverse proxy, HTTP gateway hoặc TCP proxy là hành vi ở lớp ứng dụng; nếu có cấu hình chuyển tiếp IP chủ động, đó là một cơ chế khác với mặc định.

## 4. Các lệnh tạo, gắn, tháo và quan sát network

### Khởi chạy container trên một mạng

```bash
docker run -d --name demo_api \
  --network demo_front \
  nginx:stable-alpine
```

Container `demo_api` được tạo trên `demo_front`. Docker không bắt buộc mỗi container chỉ có một network.

### Nối thêm network khi container đang tồn tại

```bash
docker network connect demo_back demo_api
```

Sau lệnh này, `demo_api` tham gia cả hai mạng. Xem các attachments:

```bash
docker inspect demo_api \
  --format '{{json .NetworkSettings.Networks}}'
```

Dữ liệu có thể chứa tên network, địa chỉ IP, gateway, MAC và aliases. Các trường này giúp chứng minh container đang tham gia những mạng nào.

### Kiểm tra một network từ phía Docker Engine

```bash
docker network inspect demo_front
docker network inspect demo_back
```

Trong output, xem danh sách containers/endpoints đang nối vào mạng tương ứng. Lệnh này và `docker inspect` bổ sung cho nhau:

- `docker inspect CONTAINER`: góc nhìn **một container có những network nào**.
- `docker network inspect NETWORK`: góc nhìn **network có những endpoint/container nào**.

### Ngắt kết nối một network

```bash
docker network disconnect demo_back demo_api
```

Sau khi ngắt, endpoint của API trong `demo_back` không còn, nên những kết nối mạng qua endpoint đó sẽ bị ảnh hưởng. Việc disconnect một network có thể làm gián đoạn request hoặc kết nối TCP đang hoạt động; không coi đây là thao tác không tác động chỉ vì container vẫn chạy.

Kết nối lại nếu cần:

```bash
docker network connect demo_back demo_api
```

**Lưu ý vận hành:** network connect/disconnect là thao tác thay đổi cấu hình runtime của container hiện có. Khi container được recreate bởi Compose hoặc công cụ quản lý khác, nguồn cấu hình khai báo mới quyết định network attachments, không phải mọi thay đổi thủ công được giữ mãi.

## 5. Lab tự chạy: ba container trên hai mạng

Bài lab dùng **hai image công khai**: `alpine:3.21` làm client kiểm thử và `nginx:stable-alpine` làm hai HTTP service. Nginx trong lab đóng vai **API** và **backend HTTP giả lập**, **không phải database thật**; mục tiêu chỉ là kiểm tra đường đi TCP/HTTP giữa các network.

Yêu cầu: Docker Engine hoặc Docker Desktop chạy Linux containers, quyền tải hai image nếu chưa có và không có tài nguyên trùng các tên `netlab_front`, `netlab_back`, `netlab_web`, `netlab_api`, `netlab_data`. Nếu chúng đã thuộc dự án khác, **đổi toàn bộ tên trong bài lab**, không xóa tài nguyên không phải của bạn.

Bài lab **không publish port ra host** và không yêu cầu quyền `--privileged`, nên phù hợp để học sơ đồ kết nối trước khi cấu hình môi trường production.

### Bước 1 – Tạo hai network tách biệt

```bash
docker network create --driver bridge netlab_front
docker network create --driver bridge netlab_back
```

Kiểm tra:

```bash
docker network inspect netlab_front \
  --format 'name={{.Name}} driver={{.Driver}}'

docker network inspect netlab_back \
  --format 'name={{.Name}} driver={{.Driver}}'
```

### Bước 2 – Tạo ba container

Container web chỉ ở mạng front:

```bash
docker run -d --name netlab_web \
  --network netlab_front \
  alpine:3.21 sleep 600
```

Container API ban đầu chỉ ở front:

```bash
docker run -d --name netlab_api \
  --network netlab_front \
  nginx:stable-alpine
```

Container backend giả lập chỉ ở back:

```bash
docker run -d --name netlab_data \
  --network netlab_back \
  nginx:stable-alpine
```

Ở thời điểm này, `netlab_api` và `netlab_data` chưa có chung network. Bạn chưa cần sửa Nginx config; trang mặc định chỉ đóng vai endpoint HTTP cho test.

### Bước 3 – API tham gia thêm back network

```bash
docker network connect netlab_back netlab_api
```

Kiểm tra danh sách network:

```bash
docker inspect netlab_web \
  --format '{{json .NetworkSettings.Networks}}'

docker inspect netlab_api \
  --format '{{json .NetworkSettings.Networks}}'

docker inspect netlab_data \
  --format '{{json .NetworkSettings.Networks}}'
```

Kết quả mong đợi:

| Container | `netlab_front` | `netlab_back` |
| --- | --- | --- |
| `netlab_web` | Có | Không |
| `netlab_api` | Có | Có |
| `netlab_data` | Không | Có |

### Bước 4 – Web gọi API bằng tên qua front network

Alpine chứa BusyBox với tiện ích `wget` ở nhiều image Alpine tiêu chuẩn. Thử HTTP từ chính container web:

```bash
docker exec netlab_web sh -c \
  'wget -q -O /dev/null http://netlab_api/ && echo WEB_TO_API_OK'
```

Kết quả mong đợi:

```text
WEB_TO_API_OK
```

Không cần dùng IP của container hay `-p 8080:80`, vì request nằm **giữa hai container trên cùng user-defined bridge network**.

Nếu `wget` không có ở một biến thể image đã thay đổi, dùng công cụ HTTP client tương ứng hoặc image kiểm tra đã được phép. Kết luận dựa trên phép thử thực sự, không chỉ dựa trên việc lệnh có trong tài liệu.

### Bước 5 – API gọi backend qua back network

```bash
docker exec netlab_api sh -c \
  'wget -q -O /dev/null http://netlab_data/ && echo API_TO_DATA_OK'
```

Kết quả mong đợi:

```text
API_TO_DATA_OK
```

Container `netlab_api` có DNS/endpoint ở mạng back nên có thể tìm và truy cập `netlab_data`. Đây là luồng **API → backend** mà kiến trúc chủ định cho phép.

### Bước 6 – Web không có đường trực tiếp đến backend

```bash
docker exec netlab_web sh -c \
  'if wget -q -T 2 -O /dev/null http://netlab_data/; then
     echo UNEXPECTED_WEB_TO_DATA
     exit 1
   else
     echo EXPECTED_NO_DIRECT_PATH
   fi'
```

Trong topology demo, web chỉ ở front, data chỉ ở back, nên phép thử thường **không truy cập được** backend trực tiếp. Thất bại có thể xảy ra ngay ở DNS vì web không biết tên `netlab_data`, hoặc ở mức kết nối tùy cấu hình.

**Không diễn giải quá mức:** test này chứng minh **đường đi cụ thể từ web tới tên `netlab_data`** thất bại trong môi trường hiện tại. Để đánh giá an ninh đầy đủ cần xét cả IP routing, host port publishing, proxy, những network khác và các cơ chế điều khiển truy cập.

### Bước 7 – Thử ngắt kết nối back của API

```bash
docker network disconnect netlab_back netlab_api
```

Kiểm tra lại:

```bash
docker exec netlab_api sh -c \
  'if wget -q -T 2 -O /dev/null http://netlab_data/; then
     echo UNEXPECTED_API_TO_DATA
     exit 1
   else
     echo EXPECTED_DISCONNECTED
   fi'
```

API vẫn ở front nên web có thể tiếp tục gọi `http://netlab_api/`, nhưng API mất đường trực tiếp tới backend giả lập. Nối lại:

```bash
docker network connect netlab_back netlab_api
```

Các ứng dụng có connection pool dài hạn hoặc DNS caching cần xử lý sự kiện ngắt và nối lại có kiểm soát; không giả định mọi TCP session tự phục hồi.

### Bước 8 – Dọn đúng tài nguyên lab

Chỉ sau khi chắc chắn các tên tài nguyên trên được tạo **bởi chính bài lab** và không được dự án khác dùng:

```bash
docker rm -f netlab_web netlab_api netlab_data
docker network rm netlab_front netlab_back
```

Lệnh `docker network rm` thường từ chối xóa network còn endpoint đang gắn. Không dùng `docker system prune` hoặc xóa network dự án khác để kết thúc bài thực hành.

**Kết quả cần đạt:** bạn có thể nhìn thấy một container thuộc hai mạng, kiểm chứng hai luồng được thiết kế cho phép và một luồng không có network attachment chung.

## 6. Tên DNS và alias có phạm vi theo network

User-defined networks hỗ trợ DNS nội bộ để container giao tiếp theo tên thay vì phụ thuộc địa chỉ IP có thể đổi.

Trong lab:

- `netlab_web` có thể tra `netlab_api` qua `netlab_front`.
- `netlab_api` có thể tra `netlab_data` qua `netlab_back`.
- `netlab_web` không tự có bản ghi DNS cho `netlab_data` nếu hai container không có chung network.

### Khác biệt giữa IP và tên service

Khi recreate container, địa chỉ IP có thể thay đổi. Vì vậy các service thường nên cấu hình:

```text
API_URL=http://api:8080
DATABASE_HOST=db
DATABASE_PORT=5432
```

thay vì hardcode `172.x.x.x`. Những giá trị trên chỉ là ví dụ; DNS chỉ hoạt động khi các service ở network phù hợp và ứng dụng thật đang lắng nghe đúng cổng.

Docker/Compose có thể cấp **network alias** riêng cho từng attachment. Ví dụ:

```bash
docker network connect --alias backend-api netlab_back netlab_api
```

Dòng ví dụ chỉ sử dụng khi API **chưa** gắn `netlab_back`; nếu đã gắn, cần disconnect hoặc cấu hình đúng quá trình tạo, tránh áp dụng hai lần mà không kiểm tra. Alias `backend-api` chỉ có ý nghĩa ở network đã được gắn tương ứng.

**Cần tránh trùng alias:** nếu nhiều endpoint cùng dùng một alias trong một network, tên đó có thể trả về nhiều địa chỉ/endpoint và không bảo đảm luôn chọn một container cụ thể. Không dùng cùng một tên mơ hồ để đại diện hai service có vai trò khác nhau.

### Địa chỉ loopback không phải địa chỉ của container khác

`localhost` hoặc `127.0.0.1` bên trong container trỏ về **network namespace của chính container đó**. Nếu web gọi `http://localhost:8080`, nó không tự gọi API ở một container khác.

Với Docker user-defined bridge, dùng **tên service/container/alias** và cổng mà tiến trình đích thực sự lắng nghe. Một ứng dụng chỉ bind `127.0.0.1` bên trong container có thể không nhận kết nối từ container khác qua địa chỉ network interface của nó. Để phục vụ peer trên network phù hợp, ứng dụng thường cần lắng nghe `0.0.0.0` hoặc địa chỉ interface tương ứng, đồng thời đặt kiểm soát truy cập thích hợp.

## 7. Cổng nội bộ, `EXPOSE` và port publishing không giống network membership

Một lỗi phổ biến là “đã thêm API vào back network mà database vẫn không truy cập được, chắc phải publish port 5432”. Thực tế, hai container cùng network có thể giao tiếp qua **container port** trực tiếp, không cần mở port ra host.

### Ba thứ cần phân biệt

| Cấu hình | Tác dụng | Có cần để hai container cùng network giao tiếp? |
| --- | --- | --- |
| Ứng dụng listen trên một cổng | Tiến trình nhận kết nối thực sự | **Có**, tại địa chỉ/cổng phù hợp |
| Dockerfile `EXPOSE 8080` | Metadata mô tả cổng ứng dụng dự kiến dùng | **Không bắt buộc**; không tự tạo listener hoặc publish |
| `docker run -p 8080:8080` / Compose `ports` | Công bố cổng container qua địa chỉ/cổng host | **Không** cho giao tiếp container-to-container thông thường |
| Network attachment chung | Cung cấp đường kết nối ở network phù hợp | Thường **cần** để truy cập trực tiếp theo tên trong topology bridge |
| Firewall, auth, TLS | Giới hạn và bảo vệ luồng truy cập | Cần xét theo rủi ro vận hành |

Ví dụ từ máy host vào Nginx của một container:

```bash
docker run -d --name web-publish-demo \
  --network demo_front \
  -p 127.0.0.1:8080:80 \
  nginx:stable-alpine
```

`127.0.0.1:8080:80` yêu cầu publish cổng 80 của container ra **loopback của host Docker daemon** theo cách backend hỗ trợ. Đây là luồng **host → container**; khác với web trong cùng network gọi `http://web-publish-demo:80`.

**Cảnh báo bảo mật:** nếu publish trên `0.0.0.0`/mọi interface, dịch vụ có thể lộ rộng hơn dự kiến tùy firewall và môi trường. Với loopback trên Docker Desktop hoặc một số phiên bản/đường mạng, cần kiểm chứng khả năng truy cập từ các máy khác theo môi trường thực tế. Đừng dựa vào mô tả ngắn của cổng để khẳng định chắc chắn Internet không thể truy cập.

### Hai network không tự đóng cổng đã publish

Nếu backend `db` chỉ nối back network nhưng bạn publish cổng DB ra host, client bên ngoài các Docker network vẫn **có thể có đường truy cập qua host** nếu chính sách host cho phép. Điều này phá vỡ mục tiêu “frontend không trực tiếp tới DB” theo cách khác.

Với service dữ liệu nội bộ, thường **không cần `ports`**; chỉ cần network attachment back và cấu hình ứng dụng. Dùng cổng publish chỉ khi có nhu cầu quản trị được kiểm soát, kèm giới hạn nguồn truy cập và xác thực.

## 8. Docker Compose: khai báo front/back trong cấu hình mong muốn

Trong ứng dụng nhiều service, Compose giúp khai báo network membership thay vì dựa vào những lệnh `docker network connect` thủ công sau khi khởi chạy.

Ví dụ tự chứa với ba service tương tự bài lab:

```yaml
services:
  web:
    image: alpine:3.21
    command: ["sleep", "3600"]
    networks:
      - front

  api:
    image: nginx:stable-alpine
    networks:
      front:
        aliases:
          - public-api
      back:
        aliases:
          - internal-api

  data:
    image: nginx:stable-alpine
    networks:
      - back

networks:
  front:
    driver: bridge
  back:
    driver: bridge
```

Chạy tại thư mục có `compose.yaml`:

```bash
docker compose config
docker compose up -d
docker compose ps
```

Kiểm tra từ service web:

```bash
docker compose exec web sh -c \
  'wget -q -O /dev/null http://api/ && echo WEB_TO_API_OK'
```

Kiểm tra từ service API:

```bash
docker compose exec api sh -c \
  'wget -q -O /dev/null http://data/ && echo API_TO_DATA_OK'
```

Theo mặc định, Compose thường đặt tên network gắn với **project**, ví dụ `myproject_front` và `myproject_back`. Đừng giả định network Docker tên `front` sẽ tồn tại nguyên dạng trừ khi cấu hình đặt `name` tường minh. Luôn dùng `docker compose config` và `docker network ls` để xác định tên thực tế.

### Alias khác nhau trên từng network

Trong ví dụ, API có alias `public-api` trên front và `internal-api` trên back. Các alias có **phạm vi network**:

- Web ở front có thể tìm `api` hoặc `public-api`.
- Data ở back có thể tìm `api` hoặc `internal-api`.
- Web **không tự tìm thấy** `internal-api` chỉ vì alias đó được cấu hình ở attachment back.

Tên service mặc định thường đủ cho phần lớn hệ thống Compose; alias nên được dùng khi có nhu cầu tương thích tên miền nội bộ hoặc tách rõ vai trò.

### Dọn Compose mà không xóa dữ liệu không liên quan

```bash
docker compose down
```

Lệnh này gỡ container và các network do project tạo theo cơ chế Compose, không nhất thiết gỡ external networks hoặc named volumes theo cùng cách. Không dùng `docker compose down -v` nếu dự án có dữ liệu cần giữ. Với hệ thống production, tránh chạy những lệnh dừng/xóa chỉ để kiểm tra network.

## 9. `internal: true`: giới hạn truy cập bên ngoài của một network

Compose hỗ trợ thuộc tính `internal` khi khai báo network:

```yaml
networks:
  front:
    driver: bridge
  back:
    driver: bridge
    internal: true
```

Mục đích của network internal là **cô lập network đó khỏi kết nối external theo cơ chế Docker network driver**, thay vì tạo một bridge có kết nối ngoài thông thường.

Đây là một công cụ thiết kế hữu ích cho tầng dữ liệu, nhưng cần hiểu giới hạn:

- Service chỉ ở back internal thường không có đường đi thông thường ra ngoài thông qua network đó.
- Service **đa mạng** như API vẫn có attachment ở front; nó có thể có đường đi ra ngoài qua network khác nếu front cho phép.
- API có thể nhận request ở front rồi mở kết nối tới data ở back. `internal: true` không chặn hành vi ứng dụng này.
- Không coi `internal: true` là cơ chế xác thực database, chính sách egress đầy đủ, hay đảm bảo chống mọi truy cập qua host/daemon/port publishing.
- Network isolation có thể chịu ảnh hưởng của cấu hình Docker Engine, firewall và backend network. Cần kiểm thử đúng môi trường triển khai.

**Không dùng `internal: true` nếu backend cần tự truy cập Internet để tải cập nhật, gọi API ngoài, gửi telemetry hoặc DNS bên ngoài mà chưa có thiết kế thay thế.** Hãy tách nhu cầu egress thành đường rõ ràng thay vì mở tất cả traffic vì một chức năng nhỏ.

## 10. Một container trên hai mạng có thể “nối” chúng đến mức nào?

Đây là chỗ cần phân biệt **reachability** với **forwarding**.

### Reachability: bản thân API nói chuyện với hai mạng

Tiến trình chạy trong API có thể tạo socket đến web ở front hoặc database ở back. Ứng dụng nhận HTTP request từ web rồi thực hiện SQL query tới DB là một luồng hợp pháp.

```mermaid
flowchart LR
    C["Web client"] -->|"HTTP request"| A["API application"]
    A -->|"SQL query"| D["Database"]
    D -->|"SQL result"| A
    A -->|"HTTP response"| C
```

Đây là **truyền dữ liệu qua logic ứng dụng**. Không có yêu cầu phải cho web truy cập IP backend.

### Forwarding/proxy: ứng dụng có thể mở đường ngoài ý muốn

Nếu API chạy một HTTP proxy không kiểm soát destination, client ở front có thể gửi yêu cầu khiến API truy cập tài nguyên back. Tương tự, một ứng dụng bị khai thác SSRF có thể trở thành phương tiện dò quét hoặc truy cập dịch vụ nội bộ.

Khi đó, **network separation không đủ**: cần kiểm tra URL allowlist, xác thực yêu cầu, phân quyền database, quản lý secrets và hardening của service đa mạng.

### IP routing không tự được cấu hình để cho hai mạng giao tiếp

Không nên suy ra rằng “API có hai network interface” nghĩa Docker lập tức định tuyến toàn bộ IP packets từ front sang back. Để một container hoạt động như router ở lớp IP có thể cần IP forwarding, routing, firewall/NAT và các quyền kernel/network thích hợp. Docker không mặc định biến mọi container đa mạng thành một router IP công khai cho tất cả peers.

Ngược lại, không lấy việc mặc định thiếu IP forwarding làm đảm bảo an ninh: các **đường khác** như published port, host routing, reverse proxy hoặc ứng dụng đa mạng vẫn có thể nối lưu lượng.

## 11. Default gateway và nhiều đường ra ngoài

Khi container gắn nhiều network, nó có thể có:

- Nhiều địa chỉ IP thuộc các subnet khác nhau.
- Những route trực tiếp tới các subnet mà interface thuộc về.
- Một **default gateway** được chọn để đi tới địa chỉ không thuộc các route cụ thể, tùy cấu hình Docker network/endpoint.

Trong một số môi trường, khi thêm hoặc tháo network, **lựa chọn default gateway có thể thay đổi**. Nếu ứng dụng dựa vào đường egress cụ thể (proxy, registry, monitoring), thay đổi này có thể gây lỗi kết nối dù DNS vẫn giải được.

### Quan sát thực tế

Trên image có tiện ích `ip`:

```bash
ip address
ip route
```

Trong container tương ứng:

```bash
docker exec CONTAINER sh -c 'ip route'
```

Nếu image không có `ip` hoặc là distroless, dùng container kiểm tra hợp lệ hoặc quan sát cấu hình endpoint bằng `docker inspect`; không nên cài thêm cả toolchain mạng vào production image chỉ để debug một lần.

Các phiên bản Docker Engine/Compose phù hợp có cơ chế ưu tiên gateway cho từng network attachment, chẳng hạn **`gw-priority`** ở CLI và **`gw_priority`** trong Compose. Cần xác minh khả năng hỗ trợ và cú pháp của phiên bản đang vận hành trước khi áp dụng. Đừng nhầm `priority` của Compose với `gw_priority`: thứ tự ưu tiên kết nối không mặc nhiên chọn default gateway.

### Default route không quyết định đường tới mọi service

Nếu API có endpoint trong `back_net`, nó thường có route trực tiếp đến subnet back. Gói tới IP database trong subnet đó có thể đi qua interface back dù default gateway trỏ về front. Do đó, khi chẩn đoán egress cần phân biệt:

- Kết nối đến **subnet trực tiếp** của network.
- Kết nối đến **Internet hoặc mạng ngoài** qua default route.
- Các route được thêm đặc biệt do tổ chức hoặc network driver.

## 12. Vòng đời network và thay đổi cấu hình runtime

Một container có thể được nối hoặc tháo network mà không build lại image:

```bash
docker network connect demo_back demo_api
docker network disconnect demo_back demo_api
```

Nhưng có ba hệ quả vận hành:

1. **Kết nối hiện hành:** socket, database pool hoặc stream phụ thuộc endpoint bị tháo có thể ngắt. Ứng dụng cần retry/healthcheck phù hợp.
2. **IP/DNS:** khi endpoint thay đổi, địa chỉ IP, route và các bản ghi DNS/alias có thể thay. Không hardcode IP trong cấu hình ứng dụng.
3. **Declarative drift:** nếu Compose định nghĩa API chỉ nằm trên front nhưng người vận hành thêm back bằng CLI, lần recreate sau có thể đưa container về đúng topology trong file Compose và làm mất attachment thủ công.

Thay network membership là một thay đổi kiến trúc vận hành, không phải chỉ là lệnh sửa lỗi tạm thời. Nếu cần duy trì, hãy cập nhật Compose hoặc hệ thống orchestration được quản trị.

### Khi nào cần mạng riêng cho nhiều môi trường?

Các network `staging_front` và `production_front` là hai miền Docker khác nhau nếu được tạo độc lập. Nhưng dùng chung Docker Engine vẫn có các mặt phẳng quản trị/host nên không thể xem đây là sự cách ly tương đương hai máy hoặc hai tài khoản hạ tầng tách biệt. Với workload nhạy cảm, cân nhắc ranh giới cấp host/cluster và chính sách tổ chức.

## 13. Không phải network driver nào cũng có cùng mô hình

Bài này tập trung vào **user-defined bridge networks** trên Docker Engine Linux. Docker còn các chế độ/driver khác:

| Chế độ/driver | Bối cảnh | Lưu ý đối với container đa mạng |
| --- | --- | --- |
| `bridge` | Kết nối giữa containers trên cùng Docker Engine | Phù hợp nhất cho lab front/back và Compose local |
| `overlay` | Giao tiếp qua nhiều Docker hosts trong Swarm hoặc hạ tầng overlay phù hợp | Cần thiết lập hạ tầng/control plane tương ứng, không thay bằng một bridge local |
| `host` | Container chia sẻ network namespace của host (trên môi trường hỗ trợ) | Không còn mô hình interface riêng theo bridge như trong lab; port publishing không hoạt động theo cùng cách |
| `none` | Container không có kết nối mạng Docker thông thường ngoài loopback | Không phải mô hình mặc định cho container cần nhiều attachments |
| `macvlan` / `ipvlan` | Tích hợp container vào mạng L2/L3 bên ngoài theo thiết kế mạng | Cần cấu hình vật lý, switch/router, host reachability và policy |
| Plugin network khác | Mạng do nền tảng/CNI/plugin quản lý | Quy tắc DNS, routing, policy phụ thuộc driver |

Không suy ra rằng các lệnh hoặc hành vi DNS user-defined bridge sẽ giống mọi driver. Đặc biệt, **hai bridge ở hai Docker hosts khác nhau không tự kết nối thành một mạng chung**. Khi triển khai nhiều host, cần overlay hoặc giải pháp kết nối, discovery và routing phù hợp.

## 14. Bảo mật và thiết kế mạng theo nguyên tắc quyền tối thiểu

Việc tách network giúp hạn chế số container có kết nối trực tiếp, nhưng một mô hình production cần nhiều lớp bảo vệ:

- **Chỉ nối service vào những network thực sự cần.** Web không cần back network nếu mọi truy cập dữ liệu đi qua API.
- **Hạn chế port publishing.** Không publish database ra mọi interface của host chỉ vì cần API truy cập DB.
- **Không đặt niềm tin tuyệt đối vào API đa mạng.** API có đường tới back nên cần giới hạn quyền database, secret và các đường gọi ra ngoài.
- **Mã hóa và xác thực giao tiếp phù hợp.** Docker bridge không thay thế TLS/mTLS hoặc xác thực ứng dụng.
- **Giảm quyền container:** tránh `--privileged`, `NET_ADMIN` hoặc Docker socket nếu không có yêu cầu thật sự; giới hạn syscall/capabilities và filesystem theo chính sách.
- **Kiểm soát egress:** nếu container không cần Internet, xem xét `internal`, firewall và chính sách egress phù hợp; test từ đúng service.
- **Giám sát luồng và audit:** lưu topology, endpoint, log kết nối thất bại, thay đổi Docker network/Compose và version được triển khai.
- **Không coi DNS là cơ chế phân quyền.** Không phân giải được tên `db` chưa chắc mọi đường truy cập qua IP, host hoặc proxy đều bị chặn.
- **Phân tách dữ liệu và quyền runtime:** network separation không thay quyền file, volume, IAM hay database authorization.
- **Tránh cấu hình mơ hồ:** tên network/alias rõ ràng, default gateway có chủ đích, không dùng tên trùng giữa dự án.

Mô hình tốt là một **đường giao tiếp nhỏ, có giải thích được và có thể kiểm chứng**; không phải một sơ đồ có nhiều network nhất.

## 15. Chẩn đoán khi container kết nối sai dịch vụ

Khi gặp lỗi, hãy xác định **container nguồn, container đích, cổng đích và đúng network**. Đừng chỉ kiểm tra bằng `curl localhost` từ host vì đó là đường đi khác với request container-to-container.

```mermaid
flowchart TD
    A["Không kết nối được service"] --> B["Ghi nguồn, đích, hostname, cổng"]
    B --> C["docker inspect / network inspect"]
    C --> D{"Có network chung?"}
    D -->|"Không"| E["Sửa network membership/Compose"]
    D -->|"Có"| F["Thử phân giải DNS từ container nguồn"]
    F --> G{"Hostname phân giải đúng?"}
    G -->|"Không"| H["Kiểm tra alias, scope, tên Compose"]
    G -->|"Có"| I["Thử TCP/HTTP tới cổng đích"]
    I --> J{"Kết nối được?"}
    J -->|"Không"| K["Xem listener bind, port, firewall, route, policy"]
    J -->|"Có"| L["Xem ứng dụng: auth, TLS, protocol, timeout"]
```

### Bộ lệnh quan sát

```bash
docker context show
docker network ls
docker network inspect NETWORK
docker inspect CONTAINER --format '{{json .NetworkSettings.Networks}}'

# Nếu container có công cụ phù hợp:
docker exec CONTAINER sh -c 'cat /etc/resolv.conf'
docker exec CONTAINER sh -c 'nslookup SERVICE'
docker exec CONTAINER sh -c 'wget -q -O /dev/null http://SERVICE:PORT/ && echo OK'
```

Thay `NETWORK`, `CONTAINER`, `SERVICE` và `PORT` bằng giá trị thật. Không mặc định container production có shell, `nslookup` hay `wget`. Dùng diagnostic container trên cùng network trong môi trường được phép, hoặc quan sát từ ứng dụng thông qua log/healthcheck.

### Bảng triệu chứng thường gặp

| Triệu chứng | Nguyên nhân có thể | Hướng xác minh |
| --- | --- | --- |
| `Could not resolve host: db` | Container nguồn không ở network của `db`, alias sai, service chưa gắn network | `docker inspect` hai container, `docker network inspect`, DNS từ nguồn |
| `Connection refused` | Đã đến host đích nhưng không có listener ở cổng, hoặc service chỉ bind loopback | Kiểm tra ứng dụng `listen`, cổng container, logs |
| Kết nối timeout | Network path, firewall, egress policy, route hoặc dịch vụ không trả lời | Thử DNS riêng, TCP riêng, kiểm tra routing/policy |
| Host gọi được qua `localhost:8080`, container khác gọi `localhost:8080` không được | Loopback thuộc namespace riêng | Gọi bằng service name trên network chung |
| Container cùng network mà không gọi được bằng IP | Listener, firewall, policy hoặc network driver; không chỉ DNS | Kiểm tra ứng dụng và endpoint IP thực tế |
| Thêm network rồi ứng dụng mất egress | Default gateway/route đã thay đổi | Kiểm tra routes và gateway priority |
| Service Docker Compose có tên network lạ | Compose thêm tiền tố project | `docker compose config`, `docker network ls` |
| Dùng `-p` mà service dữ liệu vẫn không giao tiếp | Publish là host → container; lỗi có thể nằm ở listener/network/auth | Kiểm tra đường container-to-container trực tiếp |
| `internal: true` nhưng API vẫn ra Internet | API còn tham gia network khác có đường ra | Inspect toàn bộ attachments và route |
| DNS tên service trả nhiều IP khác nhau | Nhiều replicas hoặc alias trùng | Kiểm tra endpoints, alias và kỳ vọng load balancing |
| Đổi image nhưng container vẫn nằm network cũ | Container chưa recreate hoặc config drift | Kiểm tra container ID và Compose config thực tế |
| Kết nối đứt sau `docker network disconnect` | Endpoint/route thay đổi trong khi kết nối đang tồn tại | Ghi lại thay đổi, reconnect/retry, kiểm tra pool |
| Không thấy traffic giữa hai host khác nhau | User-defined bridge chỉ nằm trong phạm vi một Docker daemon | Thiết kế overlay/VPN/route/service discovery |
| Web vẫn truy cập DB dù chỉ thuộc front network | DB publish ra host hoặc tồn tại proxy/route khác | Kiểm tra tất cả network, ports, host policy, DNS/IP |

### Phân biệt lỗi theo từng lớp

**Tên không giải được**: bắt đầu từ membership/DNS/alias. **Tên giải được nhưng không bắt tay TCP**: kiểm tra listener, port và đường mạng. **TCP kết nối được nhưng HTTP/SQL lỗi**: xem authentication, TLS, schema, ứng dụng và timeout. Phân tách như vậy giúp tránh sửa Docker network khi nguyên nhân thật sự là mật khẩu DB hoặc application routing.

## 16. Bài tập tự kiểm tra

**Bài 1 – Sơ đồ hai mạng.** Cho `web` chỉ ở `front`, `api` ở `front` và `back`, `db` chỉ ở `back`. Những service nào có attachment chung? Vì sao API có thể kết nối tới DB nhưng web không nên kết nối trực tiếp?

**Bài 2 – DNS trong container.** Web chạy trong container A và cấu hình `API_URL=http://localhost:8080`, trong khi API chạy container B ở cùng user-defined bridge. Vì sao web không gọi được API? Sửa hostname như thế nào?

**Bài 3 – Gắn mạng runtime.** Một container đang chạy ở `front`. Viết lệnh gắn thêm `back`, kiểm tra kết quả và tháo `back`. Điều gì có thể xảy ra với kết nối TCP đang sử dụng `back`?

**Bài 4 – Publish port.** DB ở `back` nhưng được cấu hình `ports: ["5432:5432"]`. Phân tích vì sao network isolation không còn đủ để khẳng định DB chỉ API truy cập được.

**Bài 5 – Compose aliases.** API có alias `public-api` trên front và `internal-api` trên back. Web chỉ ở front. Web có thể dựa vào alias nào? Vì sao alias không phải DNS name toàn cục?

**Bài 6 – Network internal.** API thuộc cả front (có egress ngoài) và back (`internal: true`); DB chỉ thuộc back. Việc back internal có đảm bảo API không thể truy cập Internet không? Vì sao?

**Bài 7 – Routing.** Sau khi nối thêm network, API vẫn tra tên DB được nhưng một request đến dịch vụ bên ngoài bị timeout. Bạn sẽ kiểm tra gateway/route và mạng nào trước?

**Bài 8 – Security.** Web không thể tra tên DB nhưng ứng dụng API có endpoint `/proxy?url=...` cho phép request tùy ý. Rủi ro gì tồn tại dù topology mạng đã phân tách?

**Bài 9 – Hai Docker hosts.** Host A có user-defined bridge tên `front`, host B cũng có bridge tên `front`. Hai container trên hai host có tự động cùng một network không? Khi nào cần overlay hoặc một lớp kết nối khác?

### Đáp án định hướng

1. Web–API chung `front`, API–DB chung `back`; web và DB không chung network. API nói chuyện ở tầng ứng dụng với hai phía.
2. `localhost` của web là chính web. Dùng tên service/container hoặc alias API trên network chung và cổng listener của API.
3. `docker network connect back CONTAINER`, kiểm tra bằng `docker inspect`, rồi `docker network disconnect back CONTAINER`. TCP sessions có thể bị gián đoạn.
4. `ports` mở đường qua host ngoài membership của back network tùy firewall/địa chỉ bind; tránh publish DB khi không cần và dùng xác thực/TLS.
5. Web dùng `api` hoặc `public-api` theo scope front; `internal-api` là alias của attachment back.
6. Không. API có thể dùng route qua front; internal hạn chế đường external của chính back network, không biến API đa mạng thành service không thể egress.
7. Kiểm tra `docker inspect` cho các networks, route/default gateway của API, chính sách egress và thứ tự ưu tiên gateway trên phiên bản Engine/Compose đang dùng.
8. SSRF/open proxy có thể giúp web/attacker yêu cầu API kết nối đến DB hoặc dịch vụ nội bộ; cần xác thực, allowlist, quyền tối thiểu và kiểm soát egress.
9. Không. Hai bridge local thuộc hai daemon khác nhau; cần mạng overlay hoặc hệ thống routing/discovery phù hợp.

## Ghi nhớ

**Một container có thể tham gia nhiều Docker network, nhưng mỗi network attachment có phạm vi địa chỉ và DNS riêng.** Sử dụng hai user-defined bridge để tách đường web → API và API → database là một mẫu kiến trúc hữu ích. `docker network connect/disconnect` giúp thay đổi attachment, còn Compose giúp khai báo và tái tạo topology một cách nhất quán.

Tuy nhiên, **network separation không tự tạo firewall tuyệt đối**: published ports, host routing, proxy, ứng dụng đa mạng và quyền của Docker daemon có thể tạo các đường giao tiếp khác. Hãy kiểm chứng bằng `docker inspect`, `docker network inspect`, DNS và thử kết nối **từ đúng container nguồn**; đồng thời áp dụng xác thực, TLS, hạn chế egress và nguyên tắc quyền tối thiểu.

Khi kiến trúc được mô tả rõ bằng Dockerfile/Compose, được kiểm thử ở đúng môi trường và có kế hoạch xử lý route/DNS khi thay đổi network membership, bạn sẽ kiểm soát tốt hơn luồng giao tiếp giữa các thành phần, giảm mức độ phơi lộ của dịch vụ dữ liệu và chẩn đoán sự cố triển khai Docker hiệu quả hơn.
