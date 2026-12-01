# Mạng bridge mặc định và mạng bridge do người dùng tạo

Khi chạy hai container trên cùng một máy Docker, bạn có thể muốn chúng liên lạc với nhau qua HTTP hoặc TCP mà không phải mở cổng ra Internet. Docker cung cấp **bridge network** để giải quyết nhu cầu này. Tuy nhiên, hai kiểu bridge dễ bị nhầm: **mạng `bridge` mặc định** mà Docker Engine tạo sẵn và **user-defined bridge network** do bạn chủ động tạo bằng `docker network create` hoặc được Docker Compose tạo cho project.

Hai loại đều có thể kết nối container trên **cùng một Docker Engine**, nhưng khác biệt lớn nằm ở **DNS tên container, phạm vi cô lập, cách quản lý thành viên và khả năng vận hành theo nhóm ứng dụng**. Ví dụ, container thuộc user-defined bridge có thể gọi `http://api:3000` bằng tên `api` nếu cùng mạng; với default bridge, tên container thường không tự được phân giải theo cách đó.

Bài học thuộc chương **Mạng container** trong module Docker: nắm kiến trúc Docker Engine, image/container, network, volume, Dockerfile, BuildKit, Compose, kiểm soát tài nguyên, bảo mật và xử lý lỗi triển khai. Mạng đúng giúp frontend, API và database kết nối được với nhau nhưng không vô tình công bố dịch vụ nội bộ ra host hoặc mạng bên ngoài.

Sau bài này, bạn có thể:

- Phân biệt mạng `bridge` mặc định với user-defined bridge do `docker network create --driver bridge` tạo.
- Giải thích network namespace, địa chỉ IP container, bridge, NAT, port publishing và DNS service discovery ở mức thực hành.
- Chạy thí nghiệm chứng minh container thuộc default bridge thường **không** tự giải tên container, còn user-defined bridge có **embedded DNS**.
- Dùng `--network`, `docker network connect`/`disconnect`, `docker network inspect` để quản lý kết nối.
- Hiểu sự khác nhau giữa cổng ứng dụng lắng nghe, cổng nội bộ giữa container và cổng được publish ra host.
- Thiết kế mạng Compose mặc định và nhiều mạng tách frontend/backend.
- Chẩn đoán lỗi `connection refused`, `name not resolved`, `timeout`, IP thay đổi, kết nối tới `localhost` sai chỗ và host port trùng.

## 1. Docker bridge network là gì?

Trên Linux Docker Engine thông dụng, Docker dùng **network namespaces** để tách giao diện mạng, địa chỉ IP, bảng định tuyến và socket của từng container. Với bridge driver, container có thể được nối vào một virtual bridge trên host bằng các cặp virtual Ethernet (veth), cho phép các container cùng bridge trao đổi gói tin.

~~~mermaid
flowchart TB
    subgraph H["Một Docker Engine / Linux host"]
        B["Virtual bridge"]
        C1["Container api\nIP mạng riêng"]
        C2["Container database\nIP mạng riêng"]
        C1 --- B
        C2 --- B
        B --> F["Host network stack\nrouting / firewall / NAT"]
    end
    F --> E["Mạng bên ngoài khi được phép"]
~~~

Ở Docker Desktop trên Windows/macOS, bridge Linux thường nằm trong **VM/backend Linux**, không nhất thiết hiện thành interface `docker0` trên hệ điều hành host. Với rootless Docker hay các network drivers khác, chi tiết triển khai có thể khác. Người học nên dùng **Docker CLI** để quan sát mạng thay vì dựa vào tên interface trên laptop.

Bridge là cơ chế **một-host** theo cách dùng thông thường. Nếu hai container nằm trên hai Docker Engines khác nhau, user-defined bridge trên host A **không tự tạo** kết nối với bridge trên host B. Giao tiếp giữa nhiều host cần mạng/định tuyến/hệ thống điều phối hoặc overlay phù hợp.

### 1.1. Bridge, host và none là các chế độ khác nhau

| Driver/chế độ | Khái quát | Tình huống |
| --- | --- | --- |
| `bridge` | Mạng riêng cho container, có bridge trên Docker host/backend | Web, API, database cùng host |
| `host` | Container dùng network namespace của host trong những môi trường hỗ trợ | Trường hợp cần host networking có kiểm soát |
| `none` | Không gắn vào network driver phục vụ giao tiếp bên ngoài, chỉ còn các thành phần mạng cơ bản như loopback | Tác vụ cô lập mạng |
| `overlay` | Mạng có thể trải qua nhiều Docker hosts khi hạ tầng được cấu hình thích hợp | Một số mô hình multi-host/orchestration |

Phần còn lại tập trung vào **driver `bridge`**. Không nhầm “user-defined bridge” với `network_mode: host` hay Docker Compose tự xây dựng overlay.

### 1.2. Những gì container nhìn thấy

Một container có địa chỉ IP riêng trong subnet của bridge mà nó tham gia, cộng route và DNS phù hợp. Bên trong một container, `127.0.0.1` (`localhost`) chỉ chính **network namespace của container đó**, không phải máy host hoặc container khác.

Ví dụ API ở container `api` lắng nghe `0.0.0.0:3000`:

- Container cùng user-defined bridge thường gọi `http://api:3000`.
- Máy host có thể gọi `http://127.0.0.1:8080` nếu API đã được publish host port `8080` tương ứng.
- Từ container `frontend`, gọi `http://127.0.0.1:3000` sẽ kết nối vào **chính frontend**, không phải `api`.
- Nếu ứng dụng trong `api` chỉ lắng nghe `127.0.0.1:3000` của container đó, container khác thường **không thể** truy cập qua địa chỉ bridge IP của `api`.

Lựa chọn địa chỉ ứng dụng bind và cách khai báo network là hai yêu cầu tách biệt.

## 2. Default bridge và user-defined bridge khác nhau ra sao?

Docker Engine trên Linux thông thường có một network mang tên `bridge` được tạo sẵn. Khi bạn chạy container **mà không cung cấp `--network`**, Engine thường gắn container đó vào default `bridge`.

Bạn cũng có thể tạo một mạng cùng **bridge driver** nhưng do người dùng định nghĩa:

~~~bash
docker network create --driver bridge lesson-bridge
~~~

Hai mạng dùng cùng driver nhưng **không có cùng trải nghiệm khám phá dịch vụ**.

| Đặc điểm | Default `bridge` | User-defined bridge |
| --- | --- | --- |
| Khởi tạo | Docker Engine tạo sẵn | Người dùng/Compose tạo |
| Cách chọn lúc `docker run` | Thường là mặc định khi không đặt `--network` | Chọn bằng `--network lesson-bridge` |
| Phân giải **tên container** tự động | **Không** theo cách sử dụng mặc định | **Có** qua DNS Docker cho container cùng mạng |
| Khám phá dịch vụ theo tên | Bất tiện, dễ phải dùng IP hoặc legacy link | Thường dùng tên/alias service |
| Cô lập giữa nhóm ứng dụng | Nhiều container không chỉ định network sẽ cùng bridge | Tạo mạng riêng cho từng nhóm/phạm vi |
| Kết nối/ngắt mạng cho container đang chạy | Hạn chế hơn trong mô hình default; muốn đổi cấu hình thường dùng user-defined network | Hỗ trợ `docker network connect`/`disconnect` |
| Cấu hình subnet, gateway, các driver options | Cấu hình mặc định thiên về daemon-level | Có thể đặt riêng cho network lúc tạo |
| Liên lạc giữa container cùng mạng | Thường có thể dùng **IP**, tùy chính sách firewall | Dùng IP và tên DNS khi policy cho phép |
| Port publishing lên host | Dùng `-p`/`--publish` | Cũng dùng `-p`/`--publish` |
| Phạm vi cơ bản | Trong một Engine | Trong một Engine |

**Mặc định khuyến nghị:** ứng dụng gồm nhiều container nên dùng **user-defined bridge** hoặc network do Docker Compose tạo. Default `bridge` vẫn hữu ích để hiểu cơ chế và chạy thử nhanh, nhưng không thuận tiện cho định danh dịch vụ, chia nhóm ứng dụng hoặc vận hành lâu dài.

### 2.1. User-defined bridge có DNS nội bộ

Docker cung cấp một **embedded DNS server** cho container trên user-defined networks. Thường bạn có thể quan sát địa chỉ resolver `127.0.0.11` trong `/etc/resolv.conf` của container Linux thuộc mạng loại này. DNS dùng tên container và network aliases trong phạm vi network phù hợp.

Tên DNS/alias giúp tránh phải ghi cứng địa chỉ IP vì IP container có thể thay đổi sau recreate. Tuy nhiên:

- DNS chỉ giúp **tìm địa chỉ**; ứng dụng vẫn phải lắng nghe đúng cổng và network interface.
- Container phải thuộc **cùng network có thể phân giải**; tên của container ở network khác không tự xuất hiện.
- DNS trả lời theo trạng thái hiện tại; ứng dụng nên kết nối lại, retry/backoff khi container dịch vụ được thay thế.
- Không dùng DNS nội bộ như bằng chứng bảo mật tuyệt đối: container cùng mạng vẫn có thể tiếp cận các port nếu policy cho phép.

### 2.2. Default bridge không tự phân giải tên container

Với default `bridge`, một container thường không thể gõ `ping other-container` hoặc `wget http://other-container/` để tự tìm IP của container khác chỉ dựa vào tên Docker. Cách `--link` kiểu cũ từng thêm mapping/biến môi trường phục vụ một số trường hợp, nhưng **đã là cách làm cũ**; không nên thiết kế hệ thống mới dựa vào nó.

Default bridge vẫn có thể cho các container cùng mạng trao đổi qua **địa chỉ IP** nếu chính sách mạng cho phép, nên “không có name resolution” không đồng nghĩa “không kết nối được”.

## 3. Mô hình lưu lượng: container với container và container với host

~~~mermaid
flowchart LR
    subgraph N["User-defined bridge: lesson-bridge"]
        W["web:80"]
        A["api:3000"]
        DB["database:5432"]
        W <-->|"http://api:3000"| A
        A <-->|"database:5432"| DB
    end
    H["Host browser"] -->|"127.0.0.1:8086 -> web:80\nkhi dùng -p"| W
    O["External client"] -.->|"Không tự tới database chỉ vì cùng network"| DB
~~~

Sơ đồ mang tính kiến trúc; để truy cập được dịch vụ, phải có ứng dụng thực sự lắng nghe cổng và các quy tắc kết nối/đăng nhập phù hợp.

### 3.1. Cổng nội bộ không cần -p để container cùng mạng truy cập

Giả sử web gọi API trên `api:3000` và database trên `database:5432`. Nếu các container cùng bridge và dịch vụ lắng nghe trên interface có thể truy cập, việc **publish port ra host không phải điều kiện** để chúng liên lạc.

Thực tế, mở `-p 5432:5432` cho database chỉ để API truy cập là **không cần thiết và có thể tạo rủi ro**. API nên dùng tên DNS nội bộ và cổng container. Chỉ những dịch vụ cần nhận traffic từ host/mạng bên ngoài mới cần publish port phù hợp.

### 3.2. -p ánh xạ host port tới container port

Ví dụ:

~~~bash
docker run -d --name bridge-lab-public --network lesson-bridge -p 127.0.0.1:8086:80 nginx:alpine
~~~

Đây là ví dụ giải thích cú pháp; chỉ chạy **sau khi** đã tạo `lesson-bridge` ở phần 5. Nếu chạy trước, Docker sẽ báo network không tồn tại.

Ý nghĩa:

- `80`: cổng Nginx lắng nghe **trong container**.
- `8086`: cổng người dùng truy cập **trên host**.
- `127.0.0.1`: yêu cầu Docker publish ở loopback host, hạn chế truy cập trực tiếp từ mạng khác trong cấu hình thông thường.
- `lesson-bridge`: mạng mà container tham gia để trao đổi với container khác.

Sau khi chạy, truy cập `http://127.0.0.1:8086/` từ máy host phù hợp. Đó là **đường qua published port**, khác với `http://bridge-lab-public:80` từ container cùng network.

Nếu viết `-p 8086:80` mà không nêu host IP, Docker thường publish trên **tất cả giao diện host** theo cấu hình daemon/network driver, có thể làm dịch vụ truy cập được từ mạng ngoài. Đừng dùng kiểu publish rộng cho database, admin UI hoặc nội dung nhạy cảm mà không thiết kế firewall và authentication.

### 3.3. EXPOSE chỉ là metadata

Dockerfile:

~~~dockerfile
EXPOSE 3000
~~~

không tự publish port lên host. Chỉ thị này mô tả cổng ứng dụng dự kiến dùng. `docker run -p`, Compose `ports:` hoặc cấu hình mạng riêng mới quyết định cách host/mạng khác có thể truy cập.

Ngược lại, dù Dockerfile không có `EXPOSE`, bạn vẫn có thể publish cổng container nếu ứng dụng thực sự lắng nghe ở cổng đó.

## 4. Quan sát mạng bridge mặc định

Phần thực hành sử dụng `alpine:3.21` làm container client và `nginx:alpine` làm dịch vụ HTTP để không cần viết mã nguồn. Cần Docker Engine/CLI hoạt động và khả năng pull các image công khai. Chỉ dùng tên container có tiền tố `bridge-lab` để tránh đụng tài nguyên thật.

### 4.1. Liệt kê và inspect network có sẵn

~~~bash
docker network ls
docker network inspect bridge
docker network inspect --format '{{json .IPAM.Config}}' bridge
~~~

Trong môi trường Docker Engine hỗ trợ bridge driver, danh sách có thể có `bridge`, `host` và `none`. Kết quả `inspect bridge` mô tả driver, subnet, gateway, options và các endpoint/container đang kết nối, tùy môi trường.

**Không ghi cứng** một subnet như `172.17.0.0/16` vào code để kết nối container. Đây là giá trị thường gặp trên Linux nhưng có thể khác theo daemon config, mạng đang dùng và hệ điều hành backend.

### 4.2. Tạo một container web trên default bridge

~~~bash
docker run -d --name bridge-lab-default-web --network bridge nginx:alpine
docker ps --filter name=bridge-lab-default-web
docker inspect --format '{{json .NetworkSettings.Networks}}' bridge-lab-default-web
~~~

Lệnh `--network bridge` được viết tường minh để dễ học; trên Engine thông dụng, nếu bỏ lựa chọn network, container mới cũng thường được gắn vào default `bridge`. Lệnh không publish cổng Nginx ra host vì **không có `-p`**.

Lấy địa chỉ IP do Docker cấp:

~~~bash
docker inspect --format '{{range .NetworkSettings.Networks}}{{.IPAddress}}{{end}}' bridge-lab-default-web
~~~

Bạn có thể thấy một IP nội bộ như `172.17.0.2`, nhưng đây **chỉ là ví dụ**. IP có thể khác hoặc thay đổi sau recreate. Đừng sử dụng IP minh họa này nếu lệnh inspect trên máy bạn trả về giá trị khác.

### 4.3. Thử phân giải tên qua default bridge

~~~bash
docker run --rm --network bridge alpine:3.21 sh -c 'nslookup bridge-lab-default-web || echo "Default bridge khong co DNS ten container"'
~~~

Thông thường `nslookup bridge-lab-default-web` **không nhận được bản ghi DNS nội bộ do Docker tự tạo** ở default `bridge`. Kết quả có thể là lỗi phân giải tên hoặc phản hồi từ DNS ngoài không nhận diện tên này. Điều quan trọng là default bridge không tự cung cấp name discovery theo tên container giống user-defined bridge.

Trong khi đó, nếu các container được phép giao tiếp cùng bridge, địa chỉ IP vừa inspect vẫn có thể dùng để gửi HTTP. Thay `IP_NGINX` dưới đây bằng **IP thực** của `bridge-lab-default-web`:

~~~bash
docker run --rm --network bridge alpine:3.21 wget -qO- http://IP_NGINX/
~~~

Đây là lệnh có **placeholder** để người học thay thủ công; không chạy nguyên `IP_NGINX`. Khi hoạt động, Nginx trả về trang HTML mặc định. Bài học: vấn đề mặc định ở đây là **khám phá tên**, không phải mặc nhiên không có đường mạng.

Nếu IP truy cập không được, kiểm tra trạng thái Nginx, subnet, policy firewall/ICC và việc cả hai container có thực sự thuộc cùng `bridge`. Các chính sách mạng thay đổi có thể làm kết quả khác trường hợp mặc định.

### 4.4. Dọn container của thí nghiệm default bridge

~~~bash
docker stop bridge-lab-default-web
docker rm bridge-lab-default-web
~~~

Không cần xóa network `bridge` mặc định của Engine. Đây là thành phần mạng do Docker quản lý; bài học không thay đổi hoặc dọn default bridge.

## 5. Thí nghiệm user-defined bridge: gọi container bằng tên

Tạo mạng riêng cho lab:

~~~bash
docker network create --driver bridge lesson-bridge
docker network ls
docker network inspect lesson-bridge
~~~

Mạng `lesson-bridge` vẫn dùng **driver bridge**, nhưng Docker sẽ cấu hình DNS/service discovery riêng và cho phép quản lý các endpoint thuộc mạng này.

### 5.1. Nối web và client vào cùng network

~~~bash
docker run -d --name bridge-lab-web --network lesson-bridge nginx:alpine
docker run --rm --network lesson-bridge alpine:3.21 sh -c 'nslookup bridge-lab-web; wget -qO- http://bridge-lab-web/ | head -c 120'
~~~

Khi Nginx đã khởi động, `nslookup bridge-lab-web` thường phân giải tới IP của endpoint `bridge-lab-web` trên `lesson-bridge`. `wget` trả những byte đầu của trang Nginx. Không cần `docker run -p` để hai container **cùng mạng** giao tiếp.

Nếu thử quá nhanh sau khi start Nginx, request đầu có thể trả `connection refused`; hãy xem `docker logs bridge-lab-web` hoặc thử lại khi dịch vụ đã sẵn sàng. DNS phân giải được **không có nghĩa** HTTP server đã sẵn sàng nhận request.

### 5.2. Xem DNS bên trong container

~~~bash
docker run --rm --network lesson-bridge alpine:3.21 cat /etc/resolv.conf
~~~

Trên nhiều môi trường, bạn thấy `nameserver 127.0.0.11`, địa chỉ của embedded DNS trong network namespace. Docker quản lý resolver này để phân giải tên/alias các container có thể truy cập trên user-defined networks, và chuyển tiếp các yêu cầu DNS ngoài theo cấu hình.

Không nên cấu hình ứng dụng hard-code `127.0.0.11` như endpoint DNS cho mọi môi trường (Kubernetes, host networking, các runtime khác). Hãy dùng cơ chế DNS và tên service mà nền tảng điều phối cung cấp.

### 5.3. Kiểm tra tên, IP và endpoint

~~~bash
docker network inspect --format '{{json .Containers}}' lesson-bridge
docker inspect --format '{{json .NetworkSettings.Networks}}' bridge-lab-web
docker inspect --format '{{.HostConfig.NetworkMode}}' bridge-lab-web
~~~

Giữa các container, hãy dùng `bridge-lab-web:80` theo tên và **cổng dịch vụ nội bộ**, không dùng một IP cố định lâu dài. Khi container bị recreate, Docker có thể cấp IP mới, trong khi tên/alias được đăng ký lại nếu cấu hình được duy trì.

### 5.4. Kiểm tra cô lập hai mạng khác nhau

Tạo một mạng khác:

~~~bash
docker network create --driver bridge lesson-isolated
docker run --rm --network lesson-isolated alpine:3.21 sh -c 'nslookup bridge-lab-web || echo "Khong tim thay ten tren mang rieng"'
~~~

Container chỉ thuộc `lesson-isolated` không được tự động đăng ký tên `bridge-lab-web` từ `lesson-bridge` trong DNS của mình. Các quy tắc cô lập thường cũng ngăn kết nối trực tiếp giữa các bridge networks khác nhau khi không có cấu hình routing/port publishing bổ sung.

**Lưu ý:** không nên dùng lỗi DNS để chứng minh “không có bất kỳ đường mạng nào” trong mọi cấu hình. Host routing, published ports, container đa mạng, chính sách firewall và proxy ứng dụng có thể tạo thêm đường đi giữa những network vốn không chung DNS.

### 5.5. Network alias: nhiều tên cho cùng một endpoint

Khi tạo container, có thể đặt alias theo scope mạng:

~~~bash
docker run -d --name bridge-lab-backend --network lesson-bridge --network-alias api alpine:3.21 sleep 1200
docker run --rm --network lesson-bridge alpine:3.21 nslookup api
~~~

Trong mạng `lesson-bridge`, DNS có thể phân giải alias `api` tới endpoint `bridge-lab-backend`. Alias hữu ích khi tên container thay đổi hoặc khi áp dụng kiến trúc service.

Tuy nhiên, không dùng cùng alias cho nhiều container nếu ứng dụng ngầm yêu cầu một IP cố định. Nếu nhiều endpoint chia sẻ một alias, DNS có thể trả nhiều địa chỉ và thứ tự/đích được chọn không phải bảo đảm sticky session. Hãy thiết kế health check, retry, load balancing và session handling phù hợp.

## 6. Gắn thêm mạng cho container đang chạy

Một container có thể đồng thời kết nối nhiều user-defined networks. Ví dụ bạn có một công cụ chẩn đoán đang ở default `bridge` và cần kiểm tra web trên `lesson-bridge`:

~~~bash
docker run -d --name bridge-lab-client --network bridge alpine:3.21 sleep 1200
docker network connect lesson-bridge bridge-lab-client
docker inspect --format '{{json .NetworkSettings.Networks}}' bridge-lab-client
docker exec bridge-lab-client sh -c 'nslookup bridge-lab-web; wget -qO- http://bridge-lab-web/ | head -c 80'
~~~

Sau khi được kết nối vào `lesson-bridge`, client có thêm endpoint trên mạng mới và có thể phân giải tên `bridge-lab-web` trong phạm vi mạng đó. Đây là thay đổi của **container đang chạy**, không cần rebuild image.

Ngắt kết nối:

~~~bash
docker network disconnect lesson-bridge bridge-lab-client
docker inspect --format '{{json .NetworkSettings.Networks}}' bridge-lab-client
~~~

Khi đã ngắt khỏi `lesson-bridge`, client không còn endpoint trên mạng ấy. Nếu đang có TCP connections qua endpoint bị ngắt, kết nối có thể bị gián đoạn; không thao tác tùy tiện trong production.

**Lưu ý quyền và trách nhiệm:** kết nối thêm một container vào network backend là **mở thêm đường truy cập**. Không thêm container debug/CI vào mạng database production chỉ để tiện sử dụng mà không kiểm tra quyền và nhu cầu.

### 6.1. Container nhiều mạng không mặc nhiên là router

Một container được nối vào `frontend` và `backend` có thể truy cập dịch vụ ở cả hai mạng, nhưng Docker không mặc định biến container này thành bộ định tuyến chuyển tiếp mọi gói giữa hai mạng. Tuy nhiên, **ứng dụng chạy bên trong có thể proxy traffic**, nên multi-homing vẫn là một quyết định an toàn thông tin quan trọng.

Nếu một container proxy nằm trên cả mạng công khai lẫn mạng dữ liệu, phải kiểm soát service endpoints, authentication và nội dung nó được phép chuyển tiếp.

### 6.2. Dọn tạm các container và network của lab

Các lệnh sau chỉ nhắm vào tên tài nguyên đã tạo trong bài:

~~~bash
docker stop bridge-lab-client bridge-lab-web bridge-lab-backend
docker rm bridge-lab-client bridge-lab-web bridge-lab-backend
~~~

Chỉ chạy với các container thật sự đã tạo; nếu không có tên tương ứng, Docker sẽ báo không tìm thấy và có thể bỏ qua lệnh dành cho tài nguyên đó.

Nếu bạn đã thực hiện ví dụ publish port `bridge-lab-public` ở phần 3, container đó cũng phải được dừng/xóa **trước khi xóa mạng**:

~~~bash
docker stop bridge-lab-public
docker rm bridge-lab-public
~~~

Sau khi đã dọn mọi endpoint thuộc lab:

~~~bash
docker network rm lesson-bridge lesson-isolated
~~~

Chỉ xóa mạng của bài học khi không còn container **khác** sử dụng. Nếu `docker network rm` báo network đang có active endpoints, hãy `docker network inspect` để xác định thành viên; không ép xóa tài nguyên của người khác.

## 7. Docker Compose tạo user-defined bridge mặc định

Với Docker Compose chạy các service trên một Docker Engine, nếu không tự khai báo `networks:`, Compose thường tạo một **default network riêng cho project** và gắn các services vào đó. Đây về bản chất là một user-defined network do Compose quản lý, thường sử dụng bridge driver trên Engine thông dụng.

Ví dụ một file `compose.yaml` tự chứa:

~~~yaml
services:
  web:
    image: nginx:alpine
    ports:
      - "127.0.0.1:8086:80"

  client:
    image: alpine:3.21
    command: ["sleep", "3600"]
~~~

Ở thư mục chứa file, chạy:

~~~bash
docker compose -p bridge-compose-lab config
docker compose -p bridge-compose-lab up -d
docker compose -p bridge-compose-lab ps
docker compose -p bridge-compose-lab exec client sh -c 'nslookup web; wget -qO- http://web/ | head -c 120'
~~~

Trong project này, `client` có thể phân giải tên service `web` theo mạng Compose mặc định. **Không** cần `links:`, cũng không cần `ports:` ở service `web` chỉ để client gọi được `http://web:80`. Phần `ports:` ở ví dụ giúp **host** truy cập Nginx qua `http://127.0.0.1:8086/`.

Xem tên network:

~~~bash
docker network ls
docker network inspect bridge-compose-lab_default
~~~

Compose thường đặt tên network dựa trên tên project và network key, ví dụ `bridge-compose-lab_default`. Tên thực tế có thể thay đổi theo cấu hình `name:`, `networks.<name>.name` hoặc cơ chế project naming; nếu không chắc hãy lấy từ `docker network ls` và labels.

Dọn project:

~~~bash
docker compose -p bridge-compose-lab down
~~~

Compose thường gỡ container và mạng **do project quản lý**. Nó không tự xóa network external của project khác. Nếu một project có volume bền, `docker compose down` khác `docker compose down -v`; không dùng `-v` tùy tiện khi chỉ muốn dọn network/container.

### 7.1. Đừng gọi localhost để kết nối service khác

Giả sử service `web` có HTTP client muốn gọi một `api` container khác. Trong Compose, dùng:

~~~text
http://api:3000
~~~

không dùng:

~~~text
http://localhost:3000
~~~

vì `localhost` trong `web` là `web`. Đồng thời, không dùng host-published port `8086` để giao tiếp nội bộ nếu có thể gọi trực tiếp `web:80`. Dùng tên service giúp việc recreate/scale service linh hoạt hơn; IP có thể thay đổi nên ứng dụng phải xử lý reconnect khi endpoint được thay thế.

### 7.2. Service name, container name và alias

Trong Compose, **service name** là định danh thông thường để các containers cùng network tìm nhau. Có thể khai báo network alias bổ sung khi cần, nhưng nên chọn tên ổn định, tránh trùng trên cùng network.

Không cần đặt `container_name:` cho mọi service chỉ để DNS hoạt động. Việc cố định container name còn có thể hạn chế scale nhiều replica trong một số cách dùng Compose. Định danh service phù hợp hơn tên của từng container cụ thể.

## 8. Tách frontend và backend bằng nhiều user-defined bridges

Đối với ứng dụng gồm proxy, API và database trên cùng Engine, có thể chia thành hai mạng:

- `frontend`: nơi proxy và API giao tiếp.
- `backend`: nơi API và database giao tiếp.

Chỉ API tham gia **cả hai mạng** để nói chuyện với proxy và database. Proxy không tự có endpoint trực tiếp trên backend; database không tự thuộc frontend.

~~~mermaid
flowchart LR
    subgraph F["frontend bridge"]
        W["web (proxy)"]
        AF["api (frontend endpoint)"]
        W --- AF
    end
    subgraph B["backend bridge"]
        AB["api (backend endpoint)"]
        D["db"]
        AB --- D
    end
    AF --- A["Cùng container api"] --- AB
    H["Host / browser"] -->|"Published web port"| W
~~~

Ví dụ Compose **mô phỏng topology** bằng các container dễ kiểm tra:

~~~yaml
services:
  web:
    image: nginx:alpine
    ports:
      - "127.0.0.1:8087:80"
    networks:
      - frontend

  api:
    image: alpine:3.21
    command: ["sleep", "3600"]
    networks:
      - frontend
      - backend

  db:
    image: alpine:3.21
    command: ["sleep", "3600"]
    networks:
      - backend

networks:
  frontend:
    driver: bridge
  backend:
    driver: bridge
~~~

Lưu trong một **thư mục Compose riêng** thay vì ghi đè ví dụ phần 7. Ví dụ này **không chạy database thật**: `db` chỉ là Alpine đang ngủ để thử DNS, `api` cũng chỉ là container kiểm tra. Nó dạy phân đoạn mạng, không giả vờ là bộ ứng dụng production hoàn chỉnh.

Kiểm tra:

~~~bash
docker compose -p bridge-segment-lab up -d
docker compose -p bridge-segment-lab exec api nslookup db
docker compose -p bridge-segment-lab exec api nslookup web
~~~

Để kiểm tra từ `frontend` mà không phụ thuộc vào các tiện ích của image Nginx, dùng **container client Alpine tạm** trên network frontend; xác định tên network thực tế qua `docker network ls` nếu Compose đã tùy chỉnh cách đặt tên.

Ví dụ với BusyBox `nslookup`, chạy **trước khi dọn Compose project**:

~~~bash
docker run --rm --network bridge-segment-lab_frontend alpine:3.21 sh -c 'nslookup db || echo "db khong co trong DNS frontend"'
docker compose -p bridge-segment-lab down
~~~

Nếu service `db` chỉ thuộc `backend`, DNS của `frontend` không tự quảng bá `db`. Tuy nhiên, `api` có quyền truy cập cả hai networks và có thể chuyển tiếp lưu lượng ở cấp ứng dụng nếu nó được lập trình như vậy. Đây là **phân đoạn**, không phải chính sách bảo mật tuyệt đối.

### 8.1. Có cần publish database port không?

Nếu API và database cùng `backend`, API dùng:

~~~text
db:5432
~~~

với điều kiện thật sự có PostgreSQL lắng nghe tại cổng đó. Không cần:

~~~yaml
ports:
  - "5432:5432"
~~~

ở service database chỉ để API truy cập. Publish database port lên host mở thêm bề mặt tấn công; phải có lý do, giới hạn địa chỉ nguồn, authentication và chính sách mạng nếu cần dùng công cụ admin từ host.

### 8.2. internal: true có ý nghĩa gì?

Trong Compose, có thể cấu hình:

~~~yaml
networks:
  backend:
    internal: true
~~~

để yêu cầu tạo một **externally isolated network** theo cơ chế của Docker. Ý nghĩa thực tế tùy driver và phiên bản; trong nhiều môi trường, `internal` ngăn đường egress thông thường từ network đó ra mạng ngoài. Tuy nhiên, nếu container cũng gắn **mạng khác**, nó có thể có đường ra ngoài qua mạng kia. Và `internal: true` không thay thế firewall, authentication hoặc quyền tối thiểu giữa các container cùng backend network.

Không thêm `internal: true` một cách máy móc cho database hoặc API nếu ứng dụng cần gọi DNS, auth service hay các dịch vụ ngoài. Kiểm tra đường đi thực tế và những kết nối hợp lệ cần duy trì.

## 9. IPAM, subnet, gateway và tùy chọn bridge

Docker có thể tự chọn subnet cho user-defined bridge. Trong một số môi trường, bạn cần quy hoạch subnet để tránh trùng với mạng VPN, VPC, mạng văn phòng hoặc mạng do một Docker Engine khác quản lý.

Ví dụ **chỉ minh họa**:

~~~bash
docker network create --driver bridge --subnet 172.30.250.0/24 --gateway 172.30.250.1 lesson-custom-ipam
docker network inspect --format '{{json .IPAM.Config}}' lesson-custom-ipam
~~~

**Không chạy nguyên lệnh nếu chưa xác minh subnet không trùng với mạng thật.** Subnet `172.30.250.0/24` là ví dụ, có thể xung đột với VPN/host routing trong tổ chức của bạn. Khi trùng dải, container có thể mất đường tới dịch vụ host/VPN hoặc định tuyến gói không như mong đợi.

Nếu cần IP tĩnh cho một container, network phải có IPAM/subnet phù hợp và ứng dụng phải quản lý xung đột; nhưng với giao tiếp giữa service, **DNS name** thường phù hợp hơn IP gắn cứng.

### 9.1. Host bridge device và Docker network không đồng nghĩa

Trên Linux, default `bridge` thường dùng thiết bị `docker0`, còn các user-defined bridges có thể tạo interface bridge riêng. Tên, cấu hình và khả năng nhìn thấy trên host phụ thuộc hệ thống.

Docker bridge driver có các options nâng cao, ví dụ điều khiển inter-container connectivity, masquerade/NAT hoặc tên thiết bị bridge. Chỉ thay các tùy chọn này khi có mục tiêu rõ, hiểu ảnh hưởng firewall/routing và thử nghiệm ở môi trường tương đồng production. Tránh sửa thủ công iptables/nftables của Docker mà không hiểu cách Engine quản lý rules.

### 9.2. Cổng publish và NAT

Docker Engine thường cấu hình NAT/port forwarding để lưu lượng tới một **host port** được chuyển vào container port. Cơ chế cụ thể thay đổi theo môi trường, driver options và firewall backend.

Hệ quả vận hành:

- Host port được dùng bởi một process/container khác thì Docker có thể báo lỗi **port is already allocated** hoặc bind error.
- Bind `127.0.0.1` chỉ cho truy cập loopback trong cấu hình thông thường, nhưng phải kiểm tra phiên bản/phương án network khi áp dụng chính sách bảo mật nghiêm ngặt.
- Host `8086` và container `80` là hai cổng khác nhau; Nginx không cần thay cấu hình nghe sang 8086.
- Thao tác port publishing không thêm bản ghi DNS container vào default `bridge` và không làm hai user-defined networks tự gộp thành một.

### 9.3. IPv6, MTU và mạng công ty

Docker có thể hỗ trợ IPv6 cho bridge theo cấu hình daemon/network, nhưng cách cấp subnet, host routing, NAT và policy phải được thiết kế riêng; **không** mặc định mọi user-defined bridge đều có IPv6 hoạt động.

Một số vấn đề khó chẩn đoán còn do MTU trên VPN/tunnel khác host network, proxy được cấu hình cho daemon nhưng không cho container, hoặc firewall của hệ điều hành. Trước khi chỉnh MTU hoặc tắt firewall, thu thập bằng chứng đường truyền và phối hợp với người quản trị mạng.

## 10. Docker Desktop, rootless Docker và network của host

Một số hướng dẫn Linux nói “xem `docker0` trên host”, “ping trực tiếp IP container” hoặc “chỉnh iptables trên host”. Những bước này **không áp dụng nguyên xi** cho mọi môi trường Docker.

| Môi trường | Điều nên nhớ | Cách quan sát ưu tiên |
| --- | --- | --- |
| Docker Engine trên Linux | Bridge/veth, route và firewall thường nằm trên Linux host | `docker network inspect`, công cụ hệ thống theo quyền quản trị |
| Docker Desktop trên Windows/macOS | Linux containers hoạt động qua backend/VM, host không nhất thiết thấy `docker0` hoặc route trực tiếp tới IP bridge | `docker network inspect`, `docker run -p` và thử từ host qua published port |
| Docker Engine qua `docker context` từ xa | Container/network được tạo trên host của **daemon từ xa**, không phải laptop chạy CLI | `docker context ls`, `docker info`, inspect ở daemon đích |
| Rootless Docker | Network và forwarding có thể dùng cơ chế user-space, khác host daemon root thông thường | Docker CLI và tài liệu rootless theo bản Engine |
| CI runner hoặc builder Buildx riêng | Network trong bước `RUN` khi build không nhất thiết giống network của container runtime | Kiểm tra builder driver, Dockerfile build network và cấu hình CI |

Ví dụ kiểm tra context và daemon:

~~~bash
docker context ls
docker info --format '{{.Name}} {{.OSType}}/{{.Architecture}}'
docker network ls
~~~

### 10.1. Từ host tới container trên Docker Desktop

Thông thường, cách được Docker Desktop hỗ trợ rõ ràng để host truy cập ứng dụng trong Linux container là **publish port**:

~~~bash
docker run --rm -d --name bridge-lab-host-port -p 127.0.0.1:8090:80 nginx:alpine
~~~

Sau đó từ host truy cập:

~~~bash
curl http://127.0.0.1:8090/
~~~

Windows PowerShell cũ có thể dùng `curl` làm alias; chọn `curl.exe` nếu cần chính xác cú pháp curl. Sau khi thử:

~~~bash
docker stop bridge-lab-host-port
~~~

Vì container được chạy với `--rm`, nó thường được xóa khi dừng. Không cần dựa vào IP bridge ảo để từ Windows/macOS truy cập trực tiếp; địa chỉ backend có thể không được định tuyến từ hệ điều hành host.

### 10.2. Từ container tới dịch vụ trên host

Từ container, `127.0.0.1` là loopback của container. Docker Desktop thường cung cấp tên `host.docker.internal` để truy cập host từ container khi cấu hình cho phép. Trên Docker Engine Linux, một số phiên bản/thiết lập có thể hỗ trợ `--add-host host.docker.internal:host-gateway` để ánh xạ đường tới host.

Tuy nhiên, đây là **tình huống khác** với việc hai container liên lạc qua bridge; không thay `http://api:3000` bằng `host.docker.internal` nếu API đã là service cùng network. Việc từ container gọi host còn phụ thuộc host service lắng nghe đúng interface, firewall và policy mạng.

### 10.3. BuildKit networking khác runtime bridge

Một lệnh Dockerfile:

~~~dockerfile
RUN curl -fsSL https://example.com/
~~~

được thực thi trong **ngữ cảnh build** do BuildKit quản lý. Nó không đơn giản là một container đã được gắn `lesson-bridge`. Khi một bước build không truy cập được package registry, cần kiểm tra proxy, DNS, builder driver, network mode của build và chính sách CI; không mặc định kết nối `docker network connect lesson-bridge` sẽ sửa mạng cho BuildKit.

Không đưa password/token vào Dockerfile hoặc in chúng ra log để “debug mạng”; nếu bước build cần quyền tới repository, dùng BuildKit secret/SSH mount và policy tin cậy tương ứng.

## 11. Phân đoạn mạng là một phần của bảo mật, không phải toàn bộ

Bridge network giúp tổ chức đường kết nối và giảm việc mọi container không liên quan cùng nằm ở default `bridge`. Nhưng **nằm trên user-defined bridge không tự bảo vệ một container khỏi container khác cùng mạng**.

### 11.1. Kết nối nội bộ vẫn cần authentication

Khi hai container được phép liên lạc trên cùng bridge, các cổng lắng nghe trên interface nội bộ có thể được truy cập trực tiếp mà **không cần `-p`**. Vì vậy không suy rằng “database không publish port nên không cần mật khẩu”. Một container bị chiếm quyền trong cùng network có thể thử kết nối tới các dịch vụ nội bộ.

Các nguyên tắc:

1. Chỉ nối container vào networks thực sự cần.
2. Không publish database, cache, message broker hay admin API ra host nếu không cần.
3. Tại tầng ứng dụng, tiếp tục áp dụng authentication/authorization, TLS khi thích hợp và nguyên tắc quyền tối thiểu.
4. Không trao Docker socket hoặc quyền điều khiển Engine cho container không tin cậy.
5. Quản lý secrets qua cơ chế cấp phát an toàn, tránh bake vào image hoặc đặt trong URL/log.
6. Kiểm tra egress và các network policies cần thiết; DNS nội bộ không phải cơ chế chặn truy cập ra ngoài.

### 11.2. Cùng bridge thường có thể truy cập mọi port đang lắng nghe

Giả sử container `api` có cả HTTP port `3000` và debug port `9229` lắng nghe trên `0.0.0.0`. Nếu hai container cùng bridge có thể trao đổi tự do, container khác có thể tiếp cận **cả port debug**, ngay cả khi bạn chỉ `EXPOSE 3000` trong Dockerfile. `EXPOSE` không phải firewall.

Hãy cấu hình ứng dụng chỉ lắng nghe trên interface/port được phép, vô hiệu debug endpoints ở production và sử dụng kiểm soát mạng bổ sung khi yêu cầu isolation mạnh.

### 11.3. Không dựa vào IP container làm danh tính bảo mật

IP có thể thay đổi sau khi recreate; nhiều service có thể dùng cùng tên DNS/alias ở những network khác nhau; network có thể bị mở rộng thêm thành viên. Không dùng địa chỉ IP bridge như bằng chứng duy nhất rằng request đến từ một service được ủy quyền. Ưu tiên danh tính dịch vụ/application credential hoặc cơ chế xác thực có thể kiểm tra.

### 11.4. Published port chịu ảnh hưởng firewall và daemon config

Docker cấu hình các quy tắc forwarding/NAT/firewall theo driver và môi trường. Một firewall đơn giản ở host không nhất thiết áp dụng cùng đường đi cho lưu lượng **published container port**. Khi cần chính sách chặn ngoài máy, phải hiểu cách Docker Engine tích hợp với iptables/nftables, DOCKER-USER chain hoặc firewall backend tương ứng và xác minh từ một nguồn mạng độc lập.

Không chỉ chạy `curl localhost` rồi kết luận dịch vụ không bị truy cập từ LAN. Với hệ thống thật, kiểm thử đúng nguồn/đích và phối hợp đội network/security trước khi công khai port.

## 12. Quy trình chẩn đoán lỗi kết nối container

Chẩn đoán nên đi từ **mạng nào** tới **tên nào** rồi mới kiểm tra **TCP port** và **ứng dụng**. Một lỗi `connection refused` khác hẳn lỗi `no such host`.

~~~mermaid
flowchart TD
    A["Container A không gọi được container B"] --> B["Xác minh A/B đang running"]
    B --> C["Inspect Networks, Name, Aliases"]
    C --> D{"Cùng user-defined network?"}
    D -->|Không| E["Gắn đúng network / sửa Compose"]
    D -->|Có| F["Thử phân giải tên B"]
    F --> G{"DNS trả IP đúng?"}
    G -->|Không| H["Kiểm tra service name, alias, DNS, trạng thái endpoint"]
    G -->|Có| I["Thử TCP tới B:container-port"]
    I --> J{"Kết nối TCP mở?"}
    J -->|Không| K["Kiểm tra listener, bind address, port, firewall"]
    J -->|Có| L["Kiểm tra HTTP/protocol, auth, TLS, readiness"]
~~~

### 12.1. Thu thập trạng thái và mạng đang kết nối

~~~bash
docker ps -a
docker network ls
docker inspect --format '{{json .NetworkSettings.Networks}}' bridge-lab-web
docker network inspect lesson-bridge
docker logs --tail 100 bridge-lab-web
~~~

Các lệnh có tên `bridge-lab-web` và `lesson-bridge` chỉ chạy nếu tài nguyên lab còn tồn tại. Nếu đã dọn lab, thay bằng tên container/network thật và không tái tạo tài nguyên chỉ để “làm đẹp” log chẩn đoán.

Trong `docker inspect .NetworkSettings.Networks`, chú ý:

- **Tên network** mà container thực sự được gắn.
- **IPAddress/Gateway** của từng endpoint.
- **Aliases** được Docker hoặc Compose cấu hình.
- Trường hợp container gắn **nhiều networks**, mỗi network có IP và aliases riêng.

### 12.2. Kiểm tra DNS trong container

Khi có container Alpine tham gia user-defined bridge:

~~~bash
docker exec bridge-lab-client cat /etc/resolv.conf
docker exec bridge-lab-client nslookup bridge-lab-web
~~~

Container phải đang running và có công cụ `nslookup`. Với image tối giản như `scratch` hoặc distroless, có thể không có `sh`/`nslookup`. Nếu chính sách cho phép, dùng một **container debug tạm** trên cùng network:

~~~bash
docker run --rm --network lesson-bridge alpine:3.21 nslookup bridge-lab-web
~~~

Không nhầm `nslookup` không tồn tại với lỗi DNS. Và nếu tên được phân giải, vẫn phải kiểm tra HTTP/TCP.

### 12.3. Kiểm tra dịch vụ đang lắng nghe cổng nào

Nếu có quyền và image chứa công cụ:

~~~bash
docker exec bridge-lab-web sh -c 'netstat -lnt 2>/dev/null || echo "netstat khong co trong image"'
~~~

Nhiều image không có `netstat` hay `ss`, nhất là image được tối giản để production. Có thể dựa vào log ứng dụng, cấu hình service và kiểm tra từ container client. Với Nginx lab, mặc định web server lắng nghe cổng `80` khi đã sẵn sàng.

Các biểu hiện:

- **DNS lookup thất bại:** xem network, service name, alias, resolver.
- **Connection refused:** thường đã tới IP đích nhưng port không có listener hoặc bị từ chối; kiểm tra app đang chạy và bind interface.
- **Timeout:** có thể do định tuyến, firewall, policy, dịch vụ không phản hồi hoặc đường mạng bị mất; kiểm tra từng hop.
- **HTTP 401/403:** TCP/HTTP đã hoạt động; cần xem authentication/authorization.
- **TLS error:** TCP có thể đã tới service nhưng chứng chỉ/hostname/CA chain sai; sửa trust/config, không tắt TLS verify.

### 12.4. Kiểm tra port mapping từ host

~~~bash
docker port bridge-lab-public
docker inspect --format '{{json .NetworkSettings.Ports}}' bridge-lab-public
~~~

Kết quả cần phân biệt **container port** và **host binding**. Nếu không thấy mapping, kiểm tra khi tạo container có `-p` hay Compose `ports:` không; `EXPOSE` đơn lẻ không tạo mapping.

Nếu cần dịch vụ chỉ có thể truy cập từ host local, dùng ràng buộc địa chỉ như `127.0.0.1:8086:80` khi platform và chính sách đáp ứng, rồi kiểm tra từ cả loopback và một máy khác để xác minh độ phơi bày.

### 12.5. Không đặt tên/địa chỉ sai vào cấu hình

Một số lỗi cấu hình phổ biến:

| Gọi từ đâu | Địa chỉ sai dễ gặp | Địa chỉ thường đúng | Lý do |
| --- | --- | --- | --- |
| Container `web` gọi service `api` cùng Compose network | `localhost:3000` | `api:3000` | Localhost thuộc web |
| Container `api` gọi database `db` cùng backend | `127.0.0.1:5432` | `db:5432` | Database là container khác |
| Host browser gọi Nginx có `-p 8086:80` | `nginx:80` | `127.0.0.1:8086` | Host không tự dùng Docker embedded DNS |
| Container cùng bridge gọi Nginx | `127.0.0.1:8086` | `nginx:80` | Dùng DNS service và cổng nội bộ |
| App trong container bind vào `127.0.0.1:3000` | Container khác gọi `api:3000` bị refused | App bind `0.0.0.0:3000` khi cần truy cập qua bridge | Loopback chỉ trong container |
| CI/remote host truy cập published host port | `localhost:8086` trên máy CI | Hostname/IP của daemon host và port được cho phép | Localhost của CI không phải daemon |

Không phải mọi địa chỉ “thường đúng” đều hợp lệ trong mọi cấu hình. Điểm chung là phải xác định **tiến trình gửi request đang chạy ở network namespace nào** và dịch vụ đích được publish/định tuyến theo cơ chế gì.

## 13. Các ca vận hành điển hình

### Ca 1 — API không tìm được database theo tên

**Tình huống:** hai container được tạo bằng lệnh `docker run` không chỉ định network. API được cấu hình với hostname `database` nhưng log báo `getaddrinfo ENOTFOUND database` hoặc `Name does not resolve`.

**Phân tích:** cả hai có thể đã được gắn vào default `bridge`, nơi tên container không được tự phân giải. Trước khi thay credentials database, hãy kiểm tra:

~~~bash
docker inspect --format '{{.HostConfig.NetworkMode}}' API_CONTAINER
docker inspect --format '{{.HostConfig.NetworkMode}}' DATABASE_CONTAINER
~~~

Hai chuỗi `API_CONTAINER` và `DATABASE_CONTAINER` cần thay bằng tên thật. Cách sửa bền vững: tạo user-defined bridge, gắn hai container vào cùng network, dùng tên hoặc alias database thích hợp và thử lại DNS/port. Nếu dùng Compose, khai báo hai service cùng network và gọi bằng service name.

**Không** sửa bằng cách nhập IP của database vào file cấu hình rồi bỏ qua DNS: địa chỉ container có thể thay đổi sau recreate.

### Ca 2 — API gọi được database nhưng máy host không vào được web

**Tình huống:** `api` và `db` cùng network, nhưng trình duyệt trên host không vào được `http://127.0.0.1:3000`.

**Phân tích:** bridge nội bộ hoạt động không có nghĩa ứng dụng đã được **publish host port**. Kiểm tra container web/API có khai báo `-p` hoặc Compose `ports:` hay chưa, và ứng dụng có thực sự lắng nghe cổng nội bộ cũng như interface phù hợp không.

Đối với môi trường development, một cấu hình host-local thường hợp lý là:

~~~bash
docker run -d --name bridge-lab-webhost --network lesson-bridge -p 127.0.0.1:8086:80 nginx:alpine
~~~

Chỉ chạy khi đã có `lesson-bridge` và host port `8086` chưa được dùng. Để từ host gọi container, dùng `http://127.0.0.1:8086/`; để từ container cùng bridge gọi dịch vụ, dùng `http://bridge-lab-webhost:80/`. Không cần publish database ra host chỉ để sửa lỗi browser không vào được web.

### Ca 3 — Dịch vụ hoạt động hôm qua, hôm nay lỗi sau docker compose up

**Tình huống:** ứng dụng lưu cố định IP của `api`, rồi Compose recreate API sau khi thay image. Tên `api` vẫn có, nhưng IP có thể khác.

**Phân tích:** Docker/Compose thường duy trì DNS service name trên network, không cam kết duy trì IP endpoint của container được thay thế. Nếu kết nối TCP cũ bị đóng, client phải mở kết nối mới; nếu ứng dụng cache IP không đúng cách, có thể tiếp tục gọi địa chỉ cũ.

**Cách khắc phục:** dùng tên service thay IP cứng, cấu hình connection pooling/reconnect hợp lý, retry có backoff và kiểm tra readiness. DNS có thể trả IP mới nhưng không tự giải quyết mọi kết nối đã bị gián đoạn.

### Ca 4 — Chỉ một máy dùng VPN không truy cập được mạng bên ngoài

**Tình huống:** Docker network được tạo với subnet trùng dải mạng doanh nghiệp, chẳng hạn hai đường đều cần route tới `172.20.0.0/16`.

**Phân tích:** route trong network namespace hoặc host có thể đưa traffic vào bridge thay vì qua VPN, hoặc ngược lại. Đây không phải lỗi Docker DNS đơn thuần.

**Cách khắc phục:** kiểm tra subnet/IPAM của các network bằng `docker network inspect`, route/VPN của host và kế hoạch cấp phát CIDR. Thay mạng có **dải không xung đột** theo quy hoạch; tránh xóa/recreate network đang được nhiều service dùng nếu chưa có kế hoạch downtime.

### Ca 5 — Đặt cùng bridge nhưng database bị truy cập ngoài ý muốn

**Tình huống:** database container nằm trên cùng bridge với nhiều ứng dụng khác không cần database, hoặc đã publish port `-p 0.0.0.0:5432:5432`.

**Phân tích:** nằm trên user-defined bridge không tự chặn kết nối từ các thành viên cùng network; published port có thể đưa database ra interface host. Không thể dùng `EXPOSE` hoặc tên network như một access-control list.

**Cách khắc phục:** tách backend network, bỏ port publishing không cần thiết, chỉ gắn ứng dụng có nhu cầu vào backend, kết hợp authentication, TLS, quyền dữ liệu và firewall policy đã kiểm chứng. Nếu nghi dữ liệu/credential đã lộ, cần xử lý theo quy trình ứng phó sự cố chứ không chỉ đổi tên network.

## 14. Bài thực hành tổng hợp

### Bài A — Default bridge và tên container

1. Dùng `docker network ls`/`docker network inspect bridge` xác định default bridge và subnet mà Engine cấp.
2. Tạo `bridge-lab-default-web` trên mạng `bridge`, không publish host port.
3. Từ container Alpine cũng thuộc default `bridge`, thử `nslookup bridge-lab-default-web` và ghi nhận kết quả.
4. Dùng `docker inspect` lấy IP của Nginx, thử HTTP đến đúng **IP thực tế** từ container cùng bridge.
5. Giải thích vì sao **thử bằng IP có thể thành công trong khi thử bằng tên không được**.
6. Dừng/xóa container thử nghiệm nhưng không đụng vào network `bridge` mặc định.

### Bài B — Tạo user-defined bridge và gọi bằng DNS

1. Tạo `lesson-bridge` bằng `docker network create --driver bridge`.
2. Chạy `bridge-lab-web` trên `lesson-bridge`, thử `nslookup bridge-lab-web` và `wget http://bridge-lab-web/` từ container Alpine tạm.
3. Kiểm tra `/etc/resolv.conf`, giải thích vai trò của embedded DNS.
4. Tạo `lesson-isolated`, chứng minh container **chỉ** thuộc mạng này không được đăng ký tên Nginx từ mạng kia.
5. Thêm một container vào `lesson-bridge` bằng `docker network connect`, kiểm tra mạng/IP đã thay đổi, rồi `disconnect`.
6. Giải thích ý nghĩa của network aliases và sự khác nhau giữa service name với IP.

### Bài C — Phân biệt đường nội bộ và port publish

1. Tạo Nginx trên `lesson-bridge` với `-p 127.0.0.1:8086:80` khi host port còn trống.
2. Từ **host**, gọi `http://127.0.0.1:8086/`; từ container cùng network, gọi `http://bridge-lab-public:80/`.
3. Giải thích vì sao container khác không nên gọi `127.0.0.1:8086` để tới Nginx.
4. Nếu bạn xóa `-p`, dự đoán host còn truy cập được qua 8086 hay không, và container cùng bridge còn truy cập cổng 80 được không.
5. Nếu viết `-p 8086:80` không giới hạn host IP, đánh giá rủi ro với firewall/LAN và lý do phải xác minh đường truy cập từ máy khác.

### Bài D — Docker Compose và phân đoạn mạng

1. Chạy Compose ví dụ `web`/`client`, xác minh cả hai nằm trên default network của project.
2. Từ `client` gọi `web` bằng tên service mà không cần khai báo `links:`.
3. Chạy ví dụ có `frontend`, `backend` và các service `web`, `api`, `db` trong thư mục/project riêng.
4. Xác minh `api` nhìn thấy DNS name của cả `web` và `db`, còn container chỉ thuộc frontend không tự nhận DNS của `db`.
5. Giải thích vì sao phân đoạn network không tự loại bỏ nhu cầu authentication/TLS ở API và database.
6. Mô tả ảnh hưởng nếu muốn đặt `internal: true` trên backend và API vẫn cần gọi một dịch vụ bên ngoài.

### Bài E — Chẩn đoán theo triệu chứng

Với mỗi thông báo, nêu **bước kiểm tra đầu tiên** và cách khắc phục hợp lý:

| Triệu chứng | Câu hỏi người học phải trả lời |
| --- | --- |
| `getaddrinfo ENOTFOUND api` | Hai container có chung user-defined network và tên service đúng không? |
| `connect: connection refused` | IP/port đã tới đúng service chưa, app có lắng nghe trên interface phù hợp không? |
| `connection timed out` | Route, firewall, network segmentation, readiness hoặc đường ra ngoài có vấn đề không? |
| `port is already allocated` | Port host nào đang bị chiếm, cần đổi host port hay dừng process hợp lệ? |
| `curl localhost` trong container thất bại | Localhost thuộc container nào và có phải đang gọi nhầm service? |
| Web gọi được nhưng database lộ ra LAN | Có publish database host port hoặc gắn network quá rộng không? |
| Docker Desktop không thấy `docker0` | Bridge có nằm trong backend Linux VM, cần inspect qua CLI không? |

### Dọn tài nguyên sau bài thực hành

Kiểm tra trước:

~~~bash
docker ps -a --filter name=bridge-lab
docker network ls
docker compose -p bridge-compose-lab ps -a
docker compose -p bridge-segment-lab ps -a
~~~

Nếu đã tạo những tài nguyên lab tương ứng, dừng và dọn đúng tên:

~~~bash
docker stop bridge-lab-default-web bridge-lab-web bridge-lab-backend bridge-lab-client bridge-lab-public bridge-lab-webhost
docker rm bridge-lab-default-web bridge-lab-web bridge-lab-backend bridge-lab-client bridge-lab-public bridge-lab-webhost
docker network rm lesson-bridge lesson-isolated lesson-custom-ipam
docker compose -p bridge-compose-lab down
docker compose -p bridge-segment-lab down
~~~

**Không chạy nguyên cả khối** nếu bạn chỉ thực hiện một phần bài lab. Một số container/network có thể **không tồn tại** và Docker sẽ báo lỗi; hãy chọn đúng lệnh đối với tài nguyên đã tạo, kiểm tra `docker network inspect` khi network còn active endpoints. Không dùng `docker network prune` hay `docker system prune` trên Docker Engine dùng chung để dọn bài, và không xóa network `bridge` mặc định.

**Tiêu chí hoàn thành:** bạn giải thích được default `bridge` và user-defined bridge khác nhau ở DNS và phạm vi quản lý; chứng minh truy cập nội bộ bằng tên service trên user-defined bridge; phân biệt port container với published host port; dùng `docker network inspect`/`connect`/`disconnect`; đọc được cấu hình Compose networks; và khoanh vùng lỗi DNS, TCP, firewall, listener hay ứng dụng bằng bằng chứng thay vì đoán.

### Tài liệu tham khảo

- [Docker: Bridge network driver](https://docs.docker.com/engine/network/drivers/bridge/)
- [Docker: Networking overview](https://docs.docker.com/engine/network/)
- [Docker CLI: docker network create](https://docs.docker.com/reference/cli/docker/network/create/)
- [Docker CLI: docker network connect](https://docs.docker.com/reference/cli/docker/network/connect/)
- [Docker CLI: docker network disconnect](https://docs.docker.com/reference/cli/docker/network/disconnect/)
- [Docker CLI: docker network inspect](https://docs.docker.com/reference/cli/docker/network/inspect/)
- [Docker CLI: docker container run](https://docs.docker.com/reference/cli/docker/container/run/)
- [Docker Compose: Networking](https://docs.docker.com/compose/how-tos/networking/)
- [Docker Compose: Networks reference](https://docs.docker.com/reference/compose-file/networks/)
- [Docker: Packet filtering and firewalls](https://docs.docker.com/engine/network/packet-filtering-firewalls/)
- [Docker Desktop: Networking](https://docs.docker.com/desktop/features/networking/)
- [Docker Engine: Rootless mode](https://docs.docker.com/engine/security/rootless/)




