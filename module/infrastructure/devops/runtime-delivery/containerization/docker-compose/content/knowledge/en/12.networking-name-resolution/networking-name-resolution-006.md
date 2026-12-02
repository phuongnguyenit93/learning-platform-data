# Kết nối tới external network có sẵn trong Docker Compose

> **Module:** `DEVOPS_DOCKER_COMPOSE`  
> **Chương:** Mạng và phân giải tên  
> **Bài học:** Kết nối tới external network có sẵn

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích **external network** là gì, ai tạo, ai quản lý và vì sao Compose cần kết nối vào mạng đã tồn tại.
2. Viết đúng cú pháp `networks.<key>.external: true`, `name` và `services.<service>.networks`.
3. Phân biệt **khóa mạng trong YAML**, **tên network thật trên Docker Engine**, **tên project**, **service name** và **network alias**.
4. Dựng **hai Compose project độc lập** cùng nối vào một user-defined bridge network, kiểm tra khả năng phân giải tên và kết nối TCP/HTTP qua mạng nội bộ.
5. Nhận diện sự khác nhau giữa việc truy cập service qua **Docker DNS và cổng container** với việc publish cổng ra host qua `ports`.
6. Dự đoán đúng vòng đời external network khi chạy `up`, `down`; tránh xóa mạng vẫn được project khác sử dụng.
7. Chẩn đoán lỗi `network not found`, sai Docker context, sai alias, mạng không cùng Engine và xung đột tên DNS trên mạng chia sẻ.
8. Thiết kế kết nối mạng có kiểm soát cho stack phát triển hoặc kiểm thử tích hợp, không vô tình mở database và secret-bearing service cho các project không cần truy cập.

## 1. Vấn đề thực tế: Hai stack phải giao tiếp nhưng có vòng đời riêng

Một nhóm phát triển có thể chạy:

- **Project A — catalog:** service web/API cung cấp thông tin sản phẩm.
- **Project B — integration-test:** một service kiểm thử cần gọi API của catalog.
- **Project C — monitoring:** một service khác thỉnh thoảng kiểm tra sức khỏe API.

Mỗi project có `compose.yaml` riêng, được khởi động và dọn độc lập. Nếu chỉ dùng **default network** của từng project, các service thuộc những project khác nhau thường không cùng một mạng để phân giải tên và kết nối trực tiếp.

Ví dụ, project catalog có network mặc định tương tự `catalog_demo_default`, còn project test có `observer_demo_default`. Container trong network này không mặc nhiên tìm được service `catalog` ở network kia qua Docker DNS.

Có hai cách thiết kế thường gặp:

1. Publish một cổng của catalog lên host, để service kiểm thử gọi qua địa chỉ host. Cách này liên quan host port, firewall và có thể khó tái tạo giữa laptop với CI.
2. Tạo một **user-defined network dùng chung**, cho service của cả hai project gắn vào; gọi nhau bằng **tên service hoặc network alias** và **cổng bên trong container**.

Bài này tập trung vào cách thứ hai: một network **đã tồn tại bên ngoài quyền quản lý vòng đời của từng Compose project**, được khai báo bằng `external: true`.

### “External” trong Compose có nghĩa là gì?

External network **không đồng nghĩa mạng Internet hoặc public network**. Từ *external* ở đây có nghĩa: **network không do Compose project hiện tại tạo và sở hữu**. Nó có thể là bridge network nội bộ trên cùng Docker Engine, một overlay network được quản trị riêng hoặc một loại network được platform hỗ trợ.

Một external network có thể chỉ phục vụ traffic cục bộ giữa containers trên một Engine; không nhất thiết có cổng public và không tự làm service truy cập được từ Internet.

## 2. So sánh network được Compose quản lý và external network

| Thuộc tính | Network do Compose tạo/quản lý | External network |
| --- | --- | --- |
| Khai báo thường gặp | `networks: {backend: {}}` | `networks: {shared: {external: true, name: ...}}` |
| Ai tạo? | Compose khi `up`, nếu cần | Quản trị viên, bootstrap script, công cụ hạ tầng hoặc thao tác thủ công trước đó |
| Tên trên Engine | Thường có tiền tố tên project | Là tên có sẵn được lookup; không tự thêm tiền tố project |
| Khi `up` | Compose có thể tạo network mới | Compose tra cứu network đã tồn tại và kết nối service |
| Khi `down` | Compose thường xóa network do project quản lý nếu có thể | Compose **không xóa** external network |
| Dùng chung project | Thường là mạng riêng theo project | Có thể được nhiều Compose project hoặc container độc lập cùng sử dụng |
| Nhãn sở hữu | Network do Compose tạo thường có nhãn `com.docker.compose.project` | Không mặc định mang nhãn của từng project kết nối vào |
| Trách nhiệm quản lý | Gắn với vòng đời Compose project | Tách khỏi vòng đời từng project; phải có quy trình provisioning, bảo mật và cleanup riêng |

**Điểm cốt lõi:** `external: true` là một **hợp đồng về quyền sở hữu**. Compose *sử dụng* network nhưng không tạo hoặc xóa nó thay cho bạn.

### Vì sao cần hiểu vòng đời?

Nếu project A dừng và chạy `docker compose down`, project B có thể vẫn cần mạng dùng chung đó. Việc Compose không xóa external network là hành vi có chủ đích.

Ngược lại, một lệnh quản trị như `docker network rm <network>` có thể làm mất kết nối hoặc thất bại nếu network còn container gắn vào. Không coi mạng chia sẻ là “rác” chỉ vì một project đã kết thúc.

## 3. Cú pháp khai báo external network

### 3.1. Một service kết nối vào network có sẵn

Giả sử trên Docker Engine đã tồn tại network tên `team_shared_bridge`:

~~~yaml
services:
  app:
    image: nginx:1.27-alpine
    networks:
      - shared

networks:
  shared:
    external: true
    name: team_shared_bridge
~~~

Giải thích từng phần:

- `services.app.networks: [shared]`: gắn **service `app`** vào network có khóa `shared`.
- `networks.shared` ở cấp gốc: định nghĩa tài nguyên mạng mà cấu hình Compose tham chiếu.
- `external: true`: không tạo hoặc quản lý vòng đời network này; Compose yêu cầu network phải tồn tại sẵn.
- `name: team_shared_bridge`: tên **thực tế trên Docker Engine** mà Compose tìm.

Cùng một project có thể kết nối nhiều service vào network này, nhưng **chỉ những service đã khai báo kết nối** mới tham gia network đó khi chúng không có cấu hình mạng khác.

### 3.2. Khóa YAML khác tên network thật

Trong ví dụ trên:

| Khái niệm | Giá trị |
| --- | --- |
| Khóa network ở Compose YAML | `shared` |
| Tên thực tế trên Engine | `team_shared_bridge` |
| Khóa service ở Compose YAML | `app` |
| Tên project | Do `name:`, `-p`, `COMPOSE_PROJECT_NAME` hoặc quy tắc mặc định quyết định |

Bạn có thể đặt khóa YAML là `partner_net` thay vì `shared`, miễn tham chiếu trong service đúng khóa và `name` vẫn chỉ network thật.

Nếu bỏ `name`:

~~~yaml
networks:
  team_shared_bridge:
    external: true
~~~

Compose sẽ dùng **chính khóa `team_shared_bridge`** làm tên mạng cần tìm. Cả hai cách đều hợp lệ nếu tên/khóa được sử dụng nhất quán.

### 3.3. Có thể nội suy tên network

~~~yaml
services:
  app:
    image: nginx:1.27-alpine
    networks:
      - shared

networks:
  shared:
    external: true
    name: "${SHARED_NETWORK_NAME:?Set SHARED_NETWORK_NAME}"
~~~

Ví dụ tệp `.env`:

~~~dotenv
SHARED_NETWORK_NAME=team_shared_bridge
~~~

Compose sẽ nội suy tên network. Nếu biến thiếu hoặc rỗng, biểu thức `:?` báo lỗi sớm khi đọc cấu hình.

**Lưu ý quan trọng:** `.env` chỉ giúp **cung cấp tên**, không tạo network. Nếu giá trị tồn tại nhưng trên Engine không có network đó, `docker compose up` vẫn thất bại.

### 3.4. Không kết hợp các thuộc tính tạo network với `external: true`

Đây là cấu hình **không nên sử dụng**:

~~~yaml
networks:
  shared:
    external: true
    name: team_shared_bridge
    driver: bridge
    ipam:
      config:
        - subnet: 172.30.0.0/24
~~~

Khi `external: true`, các thông số như `driver` hoặc `ipam` là trách nhiệm của nơi **đã tạo network**. Compose Specification yêu cầu bỏ những thuộc tính khác ngoài `name` trong khai báo external network; Compose có thể từ chối tệp YAML ở trên là không hợp lệ.

Cách đúng là:

~~~yaml
networks:
  shared:
    external: true
    name: team_shared_bridge
~~~

Sau đó kiểm tra network hiện hữu với `docker network inspect`. Nếu driver/subnet chưa đúng, cần thay đổi quy trình tạo/quản trị network, không cố ép thông số tạo mới vào khối external.

### 3.5. `name` mà không có `external` không tương đương

~~~yaml
networks:
  shared:
    name: team_shared_bridge
~~~

Cấu hình này đặt **tên cố định** cho network nhưng **vẫn để Compose quản lý** nó, khác với việc dùng `external: true`. Điều này có thể gây xung đột quyền sở hữu hoặc vòng đời giữa các project.

Nếu mục tiêu là **tham chiếu tài nguyên đã được quản trị riêng**, phải ghi rõ `external: true`.

## 4. Điều kiện tiên quyết: Network phải tồn tại trên đúng Docker Engine

Bài thực hành sau giả định bạn đang dùng **Linux containers trên một Docker Engine** hoặc Docker Desktop chạy Linux container VM. Trên Windows containers hoặc hạ tầng có network driver riêng, quy trình tạo network có thể khác.

### 4.1. Kiểm tra Docker context

~~~bash
docker context show
docker info
~~~

Docker CLI có thể đang trỏ đến Engine ở máy khác. Network phải tồn tại **trên Engine mà lệnh Compose sẽ kết nối**, không chỉ tồn tại trên laptop nơi bạn đang chỉnh file.

Ví dụ, bạn tạo network ở context `default` nhưng sau đó chuyển sang remote Docker context, thì external network có cùng tên **không tự đi theo**. Hai Docker Engines có những tập network độc lập.

### 4.2. Kiểm tra network có tồn tại hay chưa

~~~bash
docker network ls
docker network inspect team_shared_bridge
~~~

Lệnh `docker network inspect` trả về metadata như tên, driver, scope và những container đang tham gia. Nếu network chưa tồn tại, lệnh trả lỗi; đừng tiếp tục `up` rồi cố sửa bằng cách thêm `driver` vào YAML external.

Đối với bài lab chạy trên Docker Engine Linux cục bộ, tạo network **một lần**:

~~~bash
docker network create --driver bridge team_shared_bridge
~~~

Sau đó kiểm tra:

~~~bash
docker network inspect team_shared_bridge
~~~

Không chạy lệnh tạo lại nếu network đã tồn tại. Tên network phải duy nhất trong phạm vi Engine; việc tạo trùng tên có thể thất bại hoặc gây nhầm lẫn khi lựa chọn tài nguyên. Với hệ thống chia sẻ, hãy xác định ai sở hữu network và không tạo/xóa tùy tiện.

### 4.3. Tại sao dùng user-defined bridge?

Trên một Docker Engine chạy Linux, **user-defined bridge network** cho phép các container được gắn vào mạng phân giải tên các container/service và liên lạc qua mạng nội bộ. Nó phù hợp để thực hành giao tiếp giữa hai Compose project trên **cùng Engine**.

Một bridge network cục bộ **không tự nối xuyên hai Docker Engines**. Nếu project A ở host X và project B ở host Y, chỉ đặt tên network giống nhau không làm chúng thuộc cùng một L2 network. Muốn giao tiếp đa host cần thiết kế hạ tầng, driver hoặc dịch vụ mạng phù hợp, không thể giải quyết bằng riêng `external: true`.

## 5. Thực hành: Hai Compose project cùng kết nối external network

Ví dụ có hai file Compose và một network dùng chung. **Bạn chỉ cần Docker Engine với Linux containers và Docker Compose plugin**; không cần source code hoặc Dockerfile riêng.

- Project **catalog_demo** chạy Nginx làm HTTP service.
- Project **observer_demo** chạy Alpine để kiểm tra phân giải tên và gọi HTTP.
- Cả hai tham gia network thật tên **`training_shared_bridge`**, được tạo **trước** khi Compose `up`.

### 5.1. Cấu trúc thư mục minh họa

~~~text
external-network-lab/
├── catalog.compose.yaml
└── observer.compose.yaml
~~~

Tạo một thư mục làm việc mới và đặt terminal ở đó. Trong thực hành, tạo hai file với nội dung dưới đây; không cần tạo file `.env` nếu dùng tên network cố định.

### 5.2. Tạo network dùng chung một lần

~~~bash
docker network inspect training_shared_bridge
~~~

Nếu network chưa có, tạo nó trên Engine Linux đang dùng:

~~~bash
docker network create --driver bridge training_shared_bridge
~~~

Xác minh:

~~~bash
docker network inspect training_shared_bridge
~~~

Bạn nên thấy `Name` đúng `training_shared_bridge` và `Driver` là `bridge` trong ví dụ này. Trong dự án thật, network có thể được tạo bằng công cụ hạ tầng trước khi pipeline chạy.

### 5.3. File A: `catalog.compose.yaml`

~~~yaml
name: catalog_demo

services:
  catalog:
    image: nginx:1.27-alpine
    networks:
      shared:
        aliases:
          - catalog-entry

networks:
  shared:
    external: true
    name: training_shared_bridge
~~~

Giải thích:

- Service `catalog` chạy Nginx lắng nghe cổng **80 bên trong container**.
- Network key `shared` tham chiếu network thật `training_shared_bridge`.
- Alias `catalog-entry` là tên bổ sung để các container **cùng network** có thể phân giải và kết nối đến service này.
- Không có `ports` vì **observer gọi trực tiếp qua network nội bộ**, không qua cổng host.
- Nginx không cần biết project `observer_demo`; việc tìm service bằng DNS dựa trên **network mà hai container chia sẻ**.

### 5.4. File B: `observer.compose.yaml`

~~~yaml
name: observer_demo

services:
  probe:
    image: alpine:3.21
    command: ["sleep", "3600"]
    networks:
      - shared

networks:
  shared:
    external: true
    name: training_shared_bridge
~~~

Project B không khai báo service `catalog`, nhưng `probe` tham gia cùng network và có thể gọi HTTP qua hostname `catalog-entry`.

### 5.5. Sơ đồ giao tiếp

~~~mermaid
flowchart TB
    subgraph A["Project catalog_demo"]
      C["Service catalog<br/>Nginx :80<br/>alias: catalog-entry"]
    end
    subgraph B["Project observer_demo"]
      P["Service probe<br/>Alpine"]
    end
    N[("External network<br/>training_shared_bridge")]
    P --- N
    C --- N
    P -->|"http://catalog-entry:80/"| C
~~~

Mũi tên HTTP biểu thị kết nối nội bộ trong network. Hai project vẫn có thể được `up` và `down` độc lập.

### 5.6. Kiểm tra cấu hình và khởi động từng project

~~~bash
docker compose -f catalog.compose.yaml config --quiet
docker compose -f observer.compose.yaml config --quiet

docker compose -f catalog.compose.yaml up -d
docker compose -f observer.compose.yaml up -d

docker compose -f catalog.compose.yaml ps
docker compose -f observer.compose.yaml ps
~~~

`config --quiet` kiểm tra cấu hình Compose có thể phân tích được. Nó **không bảo đảm** external network đã tồn tại; lỗi thiếu network thường xuất hiện khi `up` cố kết nối.

Giữ đúng tên project như trong `name:`. Nếu bạn dùng `-p` để override project name, hãy dùng lại cùng `-p` khi `ps`, `logs` hoặc `down`.

### 5.7. Kiểm tra DNS và HTTP bên trong network

Từ container `probe`:

~~~bash
docker compose -f observer.compose.yaml exec probe nslookup catalog-entry
~~~

Alpine dùng BusyBox, có công cụ `nslookup` trong các image thông dụng; kết quả sẽ cho biết tên `catalog-entry` có thể được phân giải trong network. Một kết quả DNS thành công **chưa chứng minh** ứng dụng trên cổng 80 đã sẵn sàng.

Gọi HTTP thực tế:

~~~bash
docker compose -f observer.compose.yaml exec probe wget -qO- http://catalog-entry:80/
~~~

Nếu Nginx đang chạy, lệnh sẽ in nội dung trang chào mặc định. Đây là bằng chứng **đã phân giải tên, kết nối TCP tới cổng container và nhận HTTP response**, không cần publish cổng 80 lên host.

Bạn cũng có thể thử hostname theo service key:

~~~bash
docker compose -f observer.compose.yaml exec probe wget -qO- http://catalog:80/
~~~

Trên user-defined network dùng chung, Compose thường đăng ký service name để các container cùng network dùng được. Trong hệ thống nhiều project, alias đặt rõ và duy nhất thường giúp tránh va chạm với các service cũng tên `catalog`.

### 5.8. Inspect network và xác định container tham gia

~~~bash
docker network inspect training_shared_bridge
~~~

Quan sát phần `Containers` trong kết quả JSON. Network thường có kết nối của cả container `catalog` và `probe`.

Muốn lấy tên/ID container từ Compose thay vì tự đoán:

~~~bash
docker compose -f catalog.compose.yaml ps -q catalog
docker compose -f observer.compose.yaml ps -q probe
~~~

Lưu ý: `docker network inspect` cho biết các container đang **gắn** vào network, không bảo đảm chúng healthy hoặc các cổng ứng dụng đang nhận request. Kết hợp inspect với `ps`, `logs` và bài kiểm tra HTTP.

### 5.9. Dọn từng project nhưng giữ external network

~~~bash
docker compose -f observer.compose.yaml down
docker compose -f catalog.compose.yaml down
docker network inspect training_shared_bridge
~~~

Sau hai lệnh `down`, external network **vẫn tồn tại**. Đây là kết quả mong đợi.

Nếu network này **do bạn tạo riêng cho bài lab**, không còn container/project nào sử dụng và bạn có quyền sở hữu rõ ràng, mới cân nhắc xóa bằng:

~~~bash
docker network rm training_shared_bridge
~~~

**Không chạy lệnh xóa trên network dùng chung của nhóm hoặc CI khi chưa xác nhận mọi bên đã ngừng sử dụng.** Khi network vẫn có container nối vào, Docker thường từ chối xóa; không cố tháo container của người khác chỉ để hoàn thành cleanup.

## 6. Phân giải tên trên external network hoạt động như thế nào?

Docker cung cấp DNS nội bộ trên user-defined network, thường qua resolver của container (trên Docker Engine Linux phổ biến là địa chỉ resolver được khai báo trong `/etc/resolv.conf`). Compose sử dụng tính năng này để service gọi nhau bằng tên.

Với ví dụ ở trên, cả `catalog` và `probe` cùng nối vào `training_shared_bridge`. Khi container `probe` hỏi địa chỉ của `catalog-entry`, Docker DNS có thể trả về địa chỉ của endpoint service `catalog` trên network đó.

### 6.1. Tên service và alias có phạm vi network

Một alias khai báo như:

~~~yaml
services:
  catalog:
    image: nginx:1.27-alpine
    networks:
      shared:
        aliases:
          - catalog-entry
~~~

có hiệu lực đối với container **chia sẻ network `shared`**. Nó không tự tạo tên DNS công cộng, không ghi vào DNS Internet và không được tự động phân giải trên mọi network khác.

Nếu cùng service nối hai network, alias được khai báo ở network nào thì có phạm vi ở network đó.

### 6.2. Tránh trùng tên giữa nhiều project

Giả sử hai project độc lập cùng có service tên `api` và cùng nối vào `training_shared_bridge`. Các container có thể cùng quảng bá tên `api` trên mạng chia sẻ. Trường hợp tên/alias trùng, việc tên trỏ tới endpoint nào **không nên được coi là xác định** cho yêu cầu chọn đúng ứng dụng.

Một cách tổ chức có chủ đích:

~~~yaml
services:
  api:
    image: nginx:1.27-alpine
    networks:
      shared:
        aliases:
          - catalog-api-dev
~~~

Project khác có thể dùng alias riêng như `billing-api-dev`. Chọn alias **ổn định và duy nhất trong phạm vi network chia sẻ**; khi chạy nhiều lượt CI song song, nên đưa mã job/run vào alias hoặc tách network theo job.

Không đặt `container_name` cố định để “giải quyết DNS”. Thuộc tính này làm giới hạn khả năng scale một service nhiều replicas và dễ va chạm tên trên cùng Engine. Service name/alias và network là cơ chế thích hợp cho Compose.

### 6.3. Địa chỉ IP container không phải định danh ổn định

Khi `docker compose up --force-recreate` hoặc cập nhật image, container có thể bị thay và nhận **IP mới**. Tên service/alias thường được gắn với endpoint hiện có trên network, giúp ứng dụng không phải hard-code IP.

Tuy nhiên, một kết nối TCP đang mở đến container cũ có thể bị ngắt. Ứng dụng cần retry có giới hạn, kiểm tra DNS lại khi cần và xử lý mất kết nối. DNS của Docker không thay thế healthcheck, service discovery có quản lý nâng cao hoặc cơ chế load balancing phù hợp trong hệ thống lớn.

### 6.4. DNS phân giải được không có nghĩa HTTP sẵn sàng

Khi `nslookup` trả về IP, đó mới là bước tên được giải quyết. Để kiểm tra dịch vụ:

~~~bash
docker compose -f observer.compose.yaml exec probe wget -qO- http://catalog-entry:80/
~~~

Nếu `wget` thất bại dù DNS thành công, cần kiểm tra container `catalog`, cổng nó lắng nghe, firewall/chính sách mạng nếu có, và trạng thái ứng dụng.

## 7. Gọi cổng container hay cổng host?

Đây là lỗi thường gặp khi kết nối giữa Compose projects.

Giả sử service web:

~~~yaml
services:
  catalog:
    image: nginx:1.27-alpine
    ports:
      - "127.0.0.1:8085:80"
    networks:
      - shared
~~~

- `8085` là cổng được publish trên **host**.
- `80` là cổng **bên trong container**, nơi Nginx lắng nghe.
- Hai container trên cùng user-defined network nên gọi `http://catalog:80` hoặc alias tương ứng.
- Từ trình duyệt trên host có thể gọi `http://127.0.0.1:8085` nếu máy host và publish rule cho phép.

Không gọi `http://catalog:8085` chỉ vì `8085` xuất hiện bên trái port mapping. Trừ khi ứng dụng thực sự lắng nghe cổng 8085 bên trong container, cách gọi đó thường sai.

### Có cần `ports` để container khác truy cập không?

**Không.** Nếu cả hai container thuộc cùng network và ứng dụng lắng nghe trên interface/cổng phù hợp, chúng có thể liên lạc qua cổng nội bộ mà không publish cổng đó ra host.

`expose` có thể dùng để khai báo/document cổng dự kiến cho container, nhưng **không phải cơ chế firewall chặn các container khác cùng network**. Không dùng việc bỏ `ports` hoặc `expose` làm thay thế cho phân đoạn network và xác thực.

### Vì sao `localhost` gây lỗi?

Trong container `probe`, `127.0.0.1` hoặc `localhost` là loopback **của chính container probe**, không phải container `catalog` và không mặc định là máy host.

Sai khi muốn gọi catalog:

~~~text
http://localhost:80
~~~

Đúng trong mạng dùng chung của ví dụ:

~~~text
http://catalog-entry:80
~~~

Tương tự, một service API muốn kết nối PostgreSQL trong network Compose thường dùng `DB_HOST=db` và cổng container `5432`, không dùng cổng host publish của database.

## 8. Kết nối external network không có nghĩa chia sẻ mọi tài nguyên

External network giúp **container có tuyến kết nối và DNS chung**. Nó **không tự chia sẻ**:

- Named volume hoặc bind mount.
- Environment variables của service khác.
- File secret hoặc mật khẩu database.
- Host filesystem, process namespace hay container lifecycle.
- Healthcheck và `depends_on` giữa hai project khác nhau.

Ví dụ, project A khai báo secret tên `db_password`; project B cùng mạng **không tự được cấp file** `/run/secrets/db_password` của A. Nhưng nếu database của A đang lắng nghe cổng TCP trên mạng chia sẻ, B **có thể thử kết nối đến cổng đó**. Vì vậy network topology vẫn là phần quan trọng của bảo mật.

### 8.1. Không dùng `depends_on` để chờ service ngoài project

Trong project `observer_demo`, cách sau là không đúng nếu `catalog` không thuộc mô hình Compose của chính project:

~~~yaml
services:
  probe:
    image: alpine:3.21
    depends_on:
      - catalog
~~~

`depends_on` giải quyết phụ thuộc giữa **service được khai báo trong cùng Compose application**, không phải cơ chế đăng ký/chờ service của một project khác chỉ vì chúng cùng external network.

Khi kết nối giữa các project độc lập:

- Provision network trước.
- Khởi động producer theo quy trình điều phối nếu có.
- Đợi endpoint thực sự sẵn sàng với timeout/retry có kiểm soát.
- Thiết kế client xử lý mất kết nối ngay cả sau khi producer từng healthy.

### 8.2. Healthcheck qua mạng và retry

Một kiểm thử kết nối nội bộ có giới hạn, chạy từ `probe`:

~~~bash
docker compose -f observer.compose.yaml exec probe sh -c 'for i in 1 2 3 4 5; do if wget -qO- http://catalog-entry:80/ >/dev/null; then echo ready; exit 0; fi; sleep 2; done; echo unavailable >&2; exit 1'
~~~

Lệnh thử tối đa năm lần, nghỉ hai giây giữa những lần lỗi. Đây là **phép kiểm tra HTTP** có giới hạn; thời gian đợi và URL phải được điều chỉnh theo ứng dụng thật. Nếu producer chưa khởi động thì kết quả thất bại là hợp lý.

Không coi `docker compose up -d --wait` của một project là cơ chế bảo đảm service của **project khác** đã healthy. Tham số `--wait` (khi được phiên bản Compose hỗ trợ) quan sát những service thuộc project mà lệnh đang quản lý.

## 9. Bảo mật: Network chia sẻ là vùng tin cậy rộng hơn

Một external network giúp nhiều project nhìn thấy nhau, nhưng đó cũng là **mở rộng phạm vi kết nối mạng**. Nếu project kiểm thử, proxy và database đều nối vào cùng network, các container có thể truy cập các cổng đang mở của nhau mà không cần publish port lên host.

Đây là lý do nên **chỉ gắn service cần giao tiếp** vào network dùng chung.

### 9.1. Tách network dùng chung và backend nội bộ

Ví dụ **minh họa kiến trúc** cho một ứng dụng API + PostgreSQL:

~~~yaml
services:
  api:
    image: example/api:tested-tag
    environment:
      DB_HOST: db
      DB_PORT: "5432"
    networks:
      - shared
      - backend

  db:
    image: postgres:17-alpine
    environment:
      POSTGRES_USER: app
      POSTGRES_DB: appdb
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password
    volumes:
      - dbdata:/var/lib/postgresql/data
    networks:
      - backend

networks:
  shared:
    external: true
    name: training_shared_bridge
  backend: {}

volumes:
  dbdata: {}

secrets:
  db_password:
    file: ./secrets/db_password.txt
~~~

Ở đây:

- `api` kết nối **cả** network dùng chung và network riêng `backend`.
- `db` chỉ nối vào `backend`, không trực tiếp tham gia `training_shared_bridge`.
- Container thuộc project ngoài, chỉ nối vào `shared`, không có đường kết nối trực tiếp qua shared network đến endpoint `db` trong thiết kế này.
- `api` có thể truy cập `db:5432` qua `backend`.
- Mật khẩu database được cấp bằng secret file, không viết trực tiếp trong YAML.

**Lưu ý:** image `example/api:tested-tag` là chỗ giữ vị trí, không phải image được đảm bảo tồn tại; ví dụ này minh họa **network segmentation**, không phải stack runnable hoàn chỉnh. Một API thực tế phải có chương trình lắng nghe, xác thực và healthcheck phù hợp.

### 9.2. Những điều external network không tự bảo vệ

- Các service cùng network có thể tìm hoặc thử kết nối tới những cổng đang lắng nghe.
- Network không thay thế authentication, authorization, TLS hoặc quyền truy cập database.
- Chia sẻ network với container không tin cậy làm tăng rủi ro scan, lateral movement và giả mạo tên/alias.
- Alias DNS là công cụ định tuyến tên, **không phải định danh bảo mật đã xác thực**.
- `external: true` không tự biến network thành private hay chặn egress ra Internet.

Khi cần cách ly thực sự, hãy kiểm soát ai được phép gắn network, phân đoạn container, giới hạn cổng/đường truy cập và xác thực ở tầng ứng dụng. Network `internal: true` là một khái niệm khác của Docker; không dùng nó thay thế máy móc cho external network và đừng trộn các thuộc tính tạo network vào khai báo external.

## 10. Dùng external network trong CI và kiểm thử tích hợp

Một pipeline có thể cần nhiều Compose projects tham gia cùng một network: stack ứng dụng, stack kiểm thử, hoặc mock service tách riêng. Điều quan trọng là network phải được **tạo/chuẩn bị trước** và cleanup không xóa mạng đang được job khác sử dụng.

### 10.1. Không hard-code một network dùng chung cho mọi job nếu cần cô lập

Nếu hai job CI đồng thời cùng dùng `training_shared_bridge`, chúng có thể gặp:

- Hai service cùng tên `api` hoặc alias giống nhau, tạo kết quả DNS không mong muốn.
- Job này gọi nhầm API của job kia.
- Dữ liệu hoặc traffic kiểm thử đi lẫn.
- Một job dọn nhầm tài nguyên của job khác.
- Xung đột host port nếu cả hai cùng publish cổng host, dù tên project khác nhau.

Trong CI dùng chung Docker Engine, nên tạo **network riêng theo job/run** khi mỗi job cần môi trường độc lập, chẳng hạn `ci_shared_42`, rồi cả hai Compose projects thuộc cùng lượt test tham gia network đó.

### 10.2. Nội suy tên network theo job

Trong cả hai file Compose, thay khai báo network thành:

~~~yaml
networks:
  shared:
    external: true
    name: "${SHARED_NETWORK_NAME:?SHARED_NETWORK_NAME is required}"
~~~

Ở bước bootstrap của CI, cấp **cùng một giá trị** cho hai project. Ví dụ trên Bash/Zsh:

~~~bash
export SHARED_NETWORK_NAME=ci_shared_42
docker network create --driver bridge "$SHARED_NETWORK_NAME"
~~~

Thay `42` bằng ID job thực tế đã được chuẩn hóa làm tên network hợp lệ. Đây là ví dụ cho runner Linux, và giả định network đó chưa tồn tại. Trong hệ thống thật, cần quy trình đảm bảo tính duy nhất, xử lý retry và điều kiện chạy đồng thời.

Cả lệnh producer và consumer phải nhận **cùng nguồn nội suy**:

~~~bash
docker compose -f catalog.compose.yaml -p catalog_ci_42 config --quiet
docker compose -f observer.compose.yaml -p observer_ci_42 config --quiet

docker compose -f catalog.compose.yaml -p catalog_ci_42 up -d
docker compose -f observer.compose.yaml -p observer_ci_42 up -d
~~~

Sau khi kiểm thử, dọn **đúng hai project**:

~~~bash
docker compose -f observer.compose.yaml -p observer_ci_42 down
docker compose -f catalog.compose.yaml -p catalog_ci_42 down
~~~

Cuối cùng, network riêng của job có thể được xóa bởi bước cleanup **khi đã xác minh không còn container dùng nó**, đúng ownership và Docker context. Lệnh xóa network nên thuộc quy trình quản lý tài nguyên của CI, không rải rác trong từng Compose project.

### 10.3. Lưu ý về Docker context và host

Một user-defined bridge trên Engine A không tự hiện ở Engine B. Nếu pipeline tạo network ở runner A nhưng Compose dùng remote context trỏ Engine B, `up` không tìm được network. Hãy xác minh:

~~~bash
docker context show
docker network inspect "$SHARED_NETWORK_NAME"
~~~

trước khi chạy stack. Trên PowerShell, cú pháp biến môi trường khác với Bash; ví dụ ở trên dành cho shell Linux.

Nếu pipeline chạy multi-host, hãy thiết kế kết nối qua các dịch vụ mạng/registry/service discovery phù hợp. Không giả định chỉ cùng tên external network là đủ.

## 11. Các lỗi thường gặp khi gắn external network

| Triệu chứng | Nguyên nhân khả dĩ | Cách xử lý |
| --- | --- | --- |
| `network ... declared as external, but could not be found` | Network chưa được tạo trên Engine đang dùng, hoặc sai `name` | `docker context show`, `docker network ls`, `docker network inspect TÊN`; bootstrap network trước |
| `network not found` dù laptop có network | CLI đang trỏ Docker context khác | Kiểm tra Engine hiện hành, không suy từ laptop |
| `config` hợp lệ nhưng `up` lỗi | Cấu trúc YAML đúng nhưng external network thực tế chưa tồn tại | Inspect và tạo network trước; `config` không thay quy trình provisioning |
| Có `name` nhưng project vẫn tạo network mới | Quên `external: true` | Thêm `external: true` khi thực sự dùng network do bên ngoài quản lý |
| Compose báo không chấp nhận thuộc tính network | Đặt `driver`, `ipam` hoặc thuộc tính tạo mới cùng `external: true` | Để lại `external: true` và `name`; quản lý driver/IPAM lúc tạo network |
| `probe` không phân giải được `catalog-entry` | Hai service không cùng network, alias sai hoặc producer chưa tạo | `docker network inspect`, kiểm tra `services.*.networks` và `aliases` |
| `nslookup` thành công nhưng `wget` lỗi | Service chưa chạy, ứng dụng không lắng nghe đúng interface/cổng hoặc chưa sẵn sàng | `docker compose ps`, `logs`, healthcheck và cổng container |
| Gọi `localhost` không tìm được service khác | `localhost` chỉ container hiện tại | Dùng service name/alias trong cùng network |
| Gọi `catalog:8085` lỗi | Nhầm host published port với cổng container | Dùng `catalog:80` nếu ứng dụng lắng nghe cổng 80 |
| Hai project gọi nhầm service | Trùng service name/alias trên shared network | Đặt alias duy nhất hoặc tách network theo project/job |
| `depends_on` tới service ngoài project báo lỗi | Service không được khai báo trong cùng Compose application | Đợi/retry endpoint external thay vì khai báo dependency không tồn tại |
| `down` xong network vẫn còn | Đó là external network, không thuộc vòng đời project | Đây là hành vi đúng; chỉ xóa qua quy trình quản trị riêng |
| Network có nhưng container khác không kết nối được | Network khác Engine, driver/scope không phù hợp hoặc bị chính sách chặn | Kiểm tra `Driver`/`Scope`/`Containers` và hạ tầng runtime |
| External network dùng chung gây lo ngại bảo mật | Đã gắn nhiều service không cần thiết vào cùng mạng | Phân đoạn shared/backend, hạn chế service tham gia, xác thực ở ứng dụng |

### Quy trình chẩn đoán theo lớp

~~~text
Xác định đúng Docker context / Engine
                 │
                 ▼
docker network inspect <tên network thật>
                 │
                 ▼
Xác minh external: true và name trong từng Compose file
                 │
                 ▼
docker compose config --quiet
                 │
                 ▼
docker compose up -d + ps + logs
                 │
                 ▼
docker network inspect (xem container đã gắn?)
                 │
                 ▼
nslookup alias → wget/curl tới CỔNG CONTAINER
                 │
                 ▼
Kiểm tra readiness, quyền truy cập và trùng alias
~~~

Đừng thay `ports`, `container_name` hoặc `privileged` khi chưa biết lỗi thuộc DNS, network ownership, cổng ứng dụng hay Docker context. Các lựa chọn đó giải quyết những vấn đề hoàn toàn khác nhau.

## 12. Checklist review trước khi dùng external network

| Câu hỏi | Kỳ vọng |
| --- | --- |
| Network do ai tạo và sở hữu? | Có quy trình bootstrap/Infrastructure rõ ràng |
| Đã tồn tại ở đúng Engine chưa? | `docker network inspect` trả về network đúng tên |
| Driver/scope phù hợp chưa? | Tương thích với container và host thực tế |
| `external: true` và `name` đã khai báo đúng chưa? | Không lẫn thuộc tính `driver`/`ipam` tại khối external |
| Những service nào cần tham gia? | Chỉ service có nhu cầu giao tiếp thật |
| Tên/alias có trùng với project khác? | Alias duy nhất trong phạm vi shared network, nhất là trên CI |
| Ứng dụng dùng cổng nào? | Dùng cổng **container** cho liên lạc qua network |
| Có cần publish port ra host không? | Không publish chỉ để các container cùng network liên lạc |
| Database/secret-bearing service có bị lộ trực tiếp? | Có network segmentation và xác thực phù hợp |
| Dự kiến service khởi động theo thứ tự nào? | Có healthcheck/retry bên ngoài project khi cần |
| Ai được quyền xóa network? | Cleanup tách riêng, không xóa nếu còn bên khác đang dùng |
| Chạy CI song song có an toàn không? | Network/project/alias theo job hoặc cơ chế cô lập tương đương |

External network nên là **một lựa chọn kiến trúc có chủ đích**, không phải cách mặc định để kết nối mọi container trên một Docker Engine.

## 13. Bài tập tự kiểm tra

**Bài 1 — Phân biệt ownership.** Giải thích vì sao `docker compose down` không xóa network khai báo bằng `external: true`. Nếu network được quản trị bởi nhóm hạ tầng, ai nên quyết định thời điểm xóa?

**Bài 2 — Viết cấu hình đúng.** Trên Engine đã có network tên `corp_shared_bridge`. Viết YAML để service `web` tham gia network đó với khóa nội bộ `shared`. Nêu vì sao `driver: bridge` không nên nằm trong khai báo external.

**Bài 3 — Dịch tên.** Với:

~~~yaml
services:
  api:
    image: nginx:1.27-alpine
    networks:
      - partner
networks:
  partner:
    external: true
    name: integration_hub
~~~

Hãy xác định khóa network trong Compose, tên network thực trên Docker Engine, và điều kiện nào để `docker compose up` thành công.

**Bài 4 — DNS và cổng.** Project A chạy Nginx trên cổng container 80, publish `127.0.0.1:8085:80`. Project B cùng external network cần gọi Nginx. URL nào đúng: `http://localhost:8085`, `http://catalog:8085` hay `http://catalog:80`? Giải thích.

**Bài 5 — Hai project.** Tạo hai file Compose ở mục 5. Khởi động, gọi `nslookup catalog-entry` rồi `wget http://catalog-entry:80/` từ `probe`. Dừng riêng project observer. Network và project catalog có còn tồn tại/hoạt động không?

**Bài 6 — Trùng alias.** Hai Compose projects cùng đưa alias `api` lên một external network. Vì sao kết quả DNS có thể không đúng ý định? Hãy đề xuất tên alias hoặc sơ đồ network để tránh va chạm.

**Bài 7 — External không có nghĩa public.** Một network `bridge` được tạo thủ công và chỉ dùng bởi container trên cùng Docker Engine. Vì sao nó vẫn có thể là `external: true`? External trong câu này mô tả điều gì?

**Bài 8 — Segmentation.** Thiết kế stack API + PostgreSQL: chỉ API nối vào `shared`, cả API và DB nối vào `backend` do Compose quản lý. Giải thích điều gì sẽ xảy ra nếu đưa DB vào `shared` nữa.

**Bài 9 — CI.** Hai job test chạy song song trên cùng Engine. Hãy đề xuất tên network theo job, cách truyền `SHARED_NETWORK_NAME` vào cả hai Compose projects, lệnh kiểm tra tồn tại và kế hoạch cleanup không ảnh hưởng job còn lại.

**Bài 10 — Chẩn đoán.** `docker compose config --quiet` thành công nhưng `up` báo external network không tồn tại. Hãy nêu ít nhất ba bước kiểm tra và lý do `config` pass vẫn không bảo đảm resource đã được tạo.

**Tiêu chí hoàn thành:** Bạn khai báo đúng external network, biết cách tạo và inspect network trước khi `up`, chứng minh hai project cùng network kết nối qua tên/alias và cổng container, đồng thời giải thích rõ ranh giới vòng đời, bảo mật và trách nhiệm cleanup.

## Kết luận

`external: true` cho phép Docker Compose **tham gia một network đã tồn tại**, thay vì tạo, đặt tên theo project và xóa network đó trong vòng đời của stack. Tính năng này hữu ích khi nhiều Compose projects cần giao tiếp qua Docker DNS với tên service hoặc alias. Để vận hành an toàn, hãy xác minh network trên đúng Docker Engine, khai báo `name` rõ ràng, sử dụng **cổng container thay vì cổng publish của host**, tránh trùng alias và chỉ nối những service thực sự cần thiết. Kết hợp network dùng chung với network riêng cho database, secrets, healthcheck và cơ chế retry giúp dựng môi trường phát triển/kiểm thử tích hợp có thể tái tạo mà không làm mất kiểm soát quyền sở hữu hay bảo mật tài nguyên.
