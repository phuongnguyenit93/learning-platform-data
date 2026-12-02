# Tăng số bản sao bằng --scale và giới hạn khi đặt cổng hoặc tên cố định

Một ứng dụng HTTP có thể xử lý nhiều request hơn nếu chạy **nhiều container độc lập** cùng thực thi một service. Trong Docker Compose, lệnh `docker compose up -d --scale web=3` yêu cầu tạo và duy trì **ba bản sao (replica)** của service `web`. Nhưng nếu Compose khai báo `container_name: my-web` hoặc publish cố định host port `8080:80`, cấu hình nhiều replica có thể bị từ chối hoặc gây lỗi `port is already allocated`.

Vấn đề không nằm ở việc ba container cùng nghe **cổng 80 bên trong**: mỗi container có network namespace riêng. Xung đột xuất hiện khi nhiều container muốn chiếm **cùng một danh tính container** hoặc **cùng host IP, host port và giao thức**. Mặt khác, ngay cả khi cả ba replica chạy được, Docker Compose **không tự tạo một load balancer HTTP bên ngoài** và không tự đảm bảo rằng traffic được chia đều hay cập nhật kết nối khi replica thay đổi.

Bài học thuộc chương **Vận hành Compose** của module `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER`. Nội dung kết nối Docker Engine, image/container, bridge networking, volume, Dockerfile, BuildKit và Compose với các quyết định vận hành như tăng công suất, giới hạn tài nguyên, cô lập mạng, security hardening, logging và xử lý sự cố triển khai.

**Trọng tâm:** biết tăng/giảm replica đúng cách, hiểu **vì sao tên cố định và cổng host cố định ngăn scale**, và xây dựng phương án phục vụ lưu lượng an toàn thay vì chỉ làm cho lệnh không báo lỗi.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **service**, **project**, **container replica**, image, network và endpoint trong Compose.
2. Thực hành `docker compose up -d --scale SERVICE=N`; tăng, giảm và quan sát số replica thực tế.
3. Giải thích tại sao `container_name:` không tương thích với service nhiều bản sao.
4. Phân biệt **container port** với **published host port**, xác định xung đột `8080:80` và các cách sửa.
5. Dùng service name/DNS trên user-defined bridge để tìm nhiều endpoint mà không hard-code IP.
6. Biết lúc nào **không cần `ports:`**, lúc nào nên dùng host ports tự động và lúc nào cần reverse proxy/load balancer.
7. Sử dụng `docker compose ps`, `exec --index`, `logs --index`, `port --index`, `docker network inspect` và `docker inspect` để chẩn đoán.
8. Phân biệt tăng replica trên **một Docker Engine** với autoscaling/HA/cluster orchestration.
9. Đánh giá hệ quả đối với volumes, trạng thái ứng dụng, database, migration, CPU/RAM, healthcheck và bảo mật.
10. Hoàn thành lab với Nginx và Alpine, sau đó dọn đúng project mà không dùng prune diện rộng.

## 1. Scale trong Docker Compose thực sự thay đổi gì?

Compose mô tả một ứng dụng gồm các **services** trong `compose.yaml`. Mỗi service thường tương ứng một mẫu cấu hình tạo container: image, command, environment, network, mount, resource limits, restart policy. **Scale** nghĩa là yêu cầu nhiều container có cùng mẫu service đó.

Ví dụ:

~~~bash
docker compose -p scale-lab up -d --scale web=3
~~~

Ở đây:

- `docker compose`: CLI Compose V2.
- `-p scale-lab`: dùng project name xác định, tránh lẫn với project trong thư mục khác.
- `up`: tạo hoặc cập nhật và khởi động services.
- `-d`: chạy ở chế độ detached, trả terminal về cho người vận hành.
- `--scale web=3`: đặt **số bản sao mong muốn** của service `web` là 3.

Compose tạo **nhiều container**, không tạo một container có ba tiến trình ứng dụng do Docker Engine tự quản lý. Các container có lifecycle, filesystem writable layer, hostname, địa chỉ IP và logs riêng.

~~~mermaid
flowchart TD
    P["Compose project: scale-lab"] --> S["Service: web\nimage nginx:alpine"]
    S --> A["Replica web-1\ncontainer riêng"]
    S --> B["Replica web-2\ncontainer riêng"]
    S --> C["Replica web-3\ncontainer riêng"]
    A --> N["Compose default network"]
    B --> N
    C --> N
    X["Service client"] --> N
    N --> D["DNS tên service: web\nnhiều endpoint theo cấu hình"]
~~~

Đây là sơ đồ logic; tên container thực tế có thể mang dạng `scale-lab-web-1`, `scale-lab-web-2`, `scale-lab-web-3` nhưng không nên hard-code tên sinh ra làm định danh nghiệp vụ. Hãy dùng **service name** hoặc network alias phù hợp khi ứng dụng cần tìm backend.

### 1.1. Replica của Compose là nhiều instance cùng service

| Thành phần | Khi `--scale web=3` | Tính chất |
| --- | --- | --- |
| Service definition | Một block `services.web` | Mẫu cấu hình dùng cho các replica |
| Image | Thường cùng image reference/digest | Không phải ba image khác nhau |
| Container | Ba container riêng | Có PID 1, writable layer và trạng thái riêng |
| Hostname/ID | Riêng cho từng container | Có thể thay đổi khi recreate |
| Network endpoint | Mỗi replica có endpoint/IP | IP có thể đổi khi scale/recreate |
| Service DNS | Tên `web` theo network | Giúp client tìm endpoints |
| Host port | Tùy `ports:` | Không thể trùng cùng host binding |
| Mount | Phụ thuộc volume/bind config | Có thể chia sẻ dữ liệu ngoài ý muốn |
| CPU/RAM | Tiêu thụ theo từng container | Ba bản sao không có nghĩa host tự có thêm tài nguyên |

### 1.2. Scale ngang không phải scale dọc

**Horizontal scaling**: tăng số container, ví dụ từ 1 lên 3 replicas; thường nhằm xử lý nhiều kết nối/yêu cầu song song hoặc tăng khả năng chịu sự cố của từng process.

**Vertical scaling**: tăng CPU/RAM khả dụng cho một instance/container; không thay số replicas. Nếu app bị giới hạn bởi một khoá database duy nhất hoặc tài nguyên chung, tăng thêm containers chưa chắc cải thiện throughput.

**Autoscaling**: cơ chế bên ngoài theo dõi metrics rồi điều chỉnh số replicas theo chính sách. Một lệnh `--scale web=3` là **quyết định thủ công**, không tự tăng lên 5 khi CPU cao hoặc giảm xuống 1 khi ít traffic.

### 1.3. Phạm vi mặc định là một Docker Engine

Trong cách vận hành Compose thông thường, các replicas của một project được tạo trên **Docker Engine mà CLI đang điều khiển**. `docker compose up --scale` không phải scheduler phân phối workloads tự động lên nhiều nodes, không cung cấp failover khi toàn bộ host chết.

Nếu cần nhiều máy, rolling updates trên cluster, readiness-aware routing và autoscaling, phải lựa chọn kiến trúc điều phối phù hợp như Swarm/Kubernetes hoặc hệ thống quản lý khác. Lệnh `docker service scale` thuộc **Swarm**, không đồng nghĩa với `docker compose up --scale`.

## 2. Các lệnh scale và cách xác minh kết quả

Thực hành thông thường:

~~~bash
docker compose -p scale-lab config
docker compose -p scale-lab up -d --scale web=3
docker compose -p scale-lab ps
~~~

`docker compose config` kiểm tra mô hình Compose sau merge/interpolation; nó **không tự tạo container** và không bảo đảm host đủ tài nguyên hay published ports không xung đột.

Để tăng từ 3 lên 5:

~~~bash
docker compose -p scale-lab up -d --scale web=5
docker compose -p scale-lab ps
~~~

Để giảm từ 5 xuống 2:

~~~bash
docker compose -p scale-lab up -d --scale web=2
docker compose -p scale-lab ps -a
~~~

Compose sẽ đối chiếu số lượng mong muốn và xử lý số container dư/thiếu. **Scale down có thể dừng/xóa các replica**, làm ngắt kết nối hoặc mất dữ liệu chỉ nằm trong writable layer của chúng. Không xem lệnh giảm replicas là vô hại khi service có trạng thái.

### 2.1. Không nhầm up với restart, start hoặc run

| Lệnh | Mục đích | Có trực tiếp đặt số replicas? |
| --- | --- | --- |
| `docker compose up -d --scale web=3` | Đưa service lên với 3 replicas | **Có** |
| `docker compose up -d` | Đối chiếu service theo cấu hình hiện tại | Không có override CLI mới |
| `docker compose restart web` | Restart các containers hiện có của web | **Không** tự tăng số lượng |
| `docker compose start web` | Start các containers đã được tạo | **Không** tạo thêm replicas |
| `docker compose run --rm web ...` | Tạo container một lần để chạy tác vụ | **Không** phải thao tác scale service |
| `docker compose down` | Dừng/xóa containers và networks của project | Dọn project, không phải scale giảm thông thường |

Khi vận hành, không coi `docker compose run` là cách tạo replica phục vụ web lâu dài. Nó được thiết kế cho one-off commands; container do `run` tạo không tự thay thế thành viên chính thức của tập replicas trong service `up`.

### 2.2. Trạng thái mong muốn và trạng thái thực tế

Ví dụ bạn yêu cầu 3 replicas nhưng chỉ 2 đang `running` vì bản thứ ba lỗi cổng, thiếu RAM, mount sai hay crash. Kết quả `docker compose up` có thể báo lỗi hoặc một số containers ở trạng thái không như ý.

~~~bash
docker compose -p scale-lab ps -a
docker compose -p scale-lab logs --tail 100 web
docker compose -p scale-lab images
~~~

Không tuyên bố scale thành công chỉ vì chạy xong câu lệnh hay Compose file chứa số `3`. Hãy **kiểm đếm instances thực, kiểm tra health và thử request** từ client trên network thích hợp.

### 2.3. Tham chiếu từng replica qua index

Khi có nhiều replicas, Compose cung cấp tùy chọn `--index` cho một số lệnh:

~~~bash
docker compose -p scale-lab exec --index 1 -T web hostname
docker compose -p scale-lab exec --index 2 -T web hostname
docker compose -p scale-lab exec --index 3 -T web hostname
docker compose -p scale-lab logs --index 2 --tail 30 web
~~~

`-T` tắt cấp pseudo-TTY cho `exec`, hữu ích trong scripts/CI. `--index` trỏ tới replica theo chỉ số Compose ở thời điểm đó; sau khi scale down/up hoặc recreate, **không nên dựa vào index để làm định danh ổn định** cho người dùng/đơn hàng hay dữ liệu riêng.

Các lệnh trên chỉ áp dụng khi thật sự có các replicas tương ứng và đang chạy. Nếu service scale còn 2, lệnh `--index 3` có thể thất bại; hãy xem `docker compose ps -a` trước.

## 3. Vì sao container_name chặn scale?

Trong Compose, khai báo:

~~~yaml
services:
  web:
    image: nginx:alpine
    container_name: fixed-web-container
~~~

ấn định tên **Docker container cụ thể** là `fixed-web-container`. Nhưng trong cùng một Docker Engine, hai containers không thể cùng sở hữu một tên. Vì vậy, Compose **không cho scale service khai báo `container_name` lên hơn một container**.

~~~bash
docker compose -p scale-names-lab up -d --scale web=3
~~~

Với file ví dụ trên, Compose dự kiến báo lỗi cấu hình/số replicas vì service có `container_name`. Thông báo chính xác phụ thuộc phiên bản, nhưng đây là **ràng buộc được mô tả chính thức**, không phải vấn đề DNS hay tính toán số cổng.

### 3.1. Cách sửa đúng: bỏ container_name

~~~yaml
services:
  web:
    image: nginx:alpine
~~~

Sau khi bỏ `container_name`, Compose có thể tự đặt tên từng container theo **project + service + index**, tạo nhiều replicas độc lập:

~~~text
scale-names-lab-web-1
scale-names-lab-web-2
scale-names-lab-web-3
~~~

Đây là những tên **minh họa**; cách biểu diễn có thể thay đổi theo Compose CLI/compatibility mode. App không nên hard-code quy tắc đặt tên nội bộ này; dùng tên service `web` cho DNS trong mạng Compose.

### 3.2. Đổi container_name theo biến không tự tạo replica index

Một giải pháp tưởng đúng nhưng không phù hợp:

~~~yaml
services:
  web:
    image: nginx:alpine
    container_name: "my-web-${INDEX}"
~~~

Compose **không tự tạo một `INDEX` khác nhau cho từng replica** trong biểu thức nội suy nói trên. Nội suy xảy ra khi dựng model, nên một lần `up --scale web=3` vẫn có một tên cố định sau nội suy. Hãy bỏ `container_name` và quản lý service theo Compose labels/DNS.

### 3.3. Vẫn có thể quản trị đúng container khi không đặt tên

Bạn không cần tên tự đặt để đọc logs hoặc chạy lệnh:

~~~bash
docker compose -p scale-lab ps
docker compose -p scale-lab logs --tail 100 web
docker compose -p scale-lab exec --index 1 -T web hostname
docker compose -p scale-lab ps -q web
~~~

`docker compose ps -q web` cho container IDs để phối hợp với `docker inspect` khi cần. Trong dashboard, nên sử dụng labels như `com.docker.compose.project`/`com.docker.compose.service` và telemetry labels thay vì đoán tên container.

**Câu cần nhớ:** `container_name` phù hợp khi có lý do thực sự cần tên cho **một container**, nhưng tránh nó với một service cần tăng số replicas.

## 4. Container port trùng không phải host port trùng

Một container Nginx có thể nghe port `80`. Ba container đều có thể nghe port `80` **bên trong từng network namespace**.

~~~mermaid
flowchart LR
    subgraph HOST["Một Docker host"]
        C1["web-1\ncontainer port 80"]
        C2["web-2\ncontainer port 80"]
        C3["web-3\ncontainer port 80"]
        NET["Compose bridge network"]
        C1 --- NET
        C2 --- NET
        C3 --- NET
    end
    CLIENT["client container"] -->|"http://web:80"| NET
~~~

Khi một client cùng user-defined bridge gọi `http://web:80`, **không cần publish host ports** cho ba replicas. Compose DNS/service discovery cho phép client tìm các endpoints của service theo tên `web`. Việc phân phối request còn phụ thuộc DNS client, connection pooling, proxy và cơ chế retry, chứ không được bảo đảm chỉ bởi tên service.

### 4.1. Một số khái niệm thường bị trộn lẫn

| Cấu hình | Ý nghĩa | Có gây xung đột scale? |
| --- | --- | --- |
| Nginx nghe `0.0.0.0:80` **trong mỗi container** | Mỗi replica có socket riêng | **Không**, nếu namespace riêng |
| Dockerfile `EXPOSE 80` | Metadata về cổng ứng dụng | **Không** |
| Compose `expose: ["80"]` | Metadata phục vụ nội bộ; không publish host | **Không** |
| Compose **không có** `ports:` | Không đặt host port mapping | **Không** do published port |
| Compose `ports: ["8080:80"]` | Mỗi replica muốn host port 8080 | **Có** khi scale trên một host |
| Compose `ports: ["80"]` | Mỗi replica được cấp host port động | Thường **không** trùng, nhưng mở host ports |
| Compose `container_name: web-fixed` | Gán tên Docker container duy nhất | **Không thể** scale > 1 |

Lưu ý: `expose` **không phải** firewall. Container cùng network có thể truy cập các port ứng dụng đang lắng nghe dù chúng không được liệt kê ở `expose`, nếu policy cho phép.

### 4.2. Published port ánh xạ từ host tới từng replica

Định dạng ngắn:

~~~yaml
ports:
  - "127.0.0.1:18086:80"
~~~

nghĩa là:

- `127.0.0.1`: địa chỉ host yêu cầu bind.
- `18086`: host port.
- `80`: container port của Nginx.
- Giao thức mặc định: TCP.

Hai replicas cùng host không thể mặc nhiên cùng chiếm `127.0.0.1:18086/tcp`. Docker có thể báo `port is already allocated`, `bind: address already in use` hoặc lỗi setup networking tương ứng.

**Đừng sửa bằng cách** bỏ `127.0.0.1` để dùng `"18086:80"` mà không kiểm tra bảo mật. Điều đó thường publish trên nhiều host interfaces (wildcard), tăng phạm vi truy cập **nhưng vẫn trùng port** giữa các replicas.

### 4.3. Vì sao một host port cố định không tương đương container port?

~~~mermaid
flowchart TD
    H["Host TCP 127.0.0.1:18086"] --> M["Một published port mapping"]
    M --> A["web-1:80"]
    B["web-2:80"] -.->|"Cũng muốn 18086:80"| M
    C["web-3:80"] -.->|"Cũng muốn 18086:80"| M
    M -.-> E["Lỗi bind/port allocated\nkhi tạo mapping trùng"]
~~~

Sơ đồ chỉ ra lỗi **đăng ký host binding**. Ba containers có thể cùng nghe port 80, nhưng một mapping trực tiếp `127.0.0.1:18086/tcp` không tự biến thành load balancer cho nhiều backends.

Tình huống dùng **cùng số host port nhưng khác host IP** có thể không xung đột nếu các IP bindings thật sự khác nhau và hệ thống cho phép. Tuy nhiên, đây không phải phương án scale phổ quát: số interface/IP có hạn, cấu hình proxy/firewall phức tạp và nhiều Docker backends có khác biệt. Nên ưu tiên một proxy/ingress được thiết kế rõ ràng.

### 4.4. Ba phương án thiết kế khi service cần scale

| Phương án | Host binding | Giao tiếp | Khi nên dùng |
| --- | --- | --- | --- |
| **A. Không publish replicas** | Chỉ proxy/gateway publish host port | Proxy gọi service `web:80` trên Compose network | Mẫu thường phù hợp cho frontend/API nhiều replicas |
| **B. Host port tự động cho từng replica** | Mỗi replica được Docker cấp port khác nhau | Client/proxy phải biết từng host port | Lab/test, một số tool quản lý nhiều endpoint |
| **C. Dùng nhiều host ports tường minh riêng biệt** | Mỗi instance một port khác nhau | Phải định tuyến và quản lý mappings | Trường hợp nhỏ/có ràng buộc cố định, thường ít linh hoạt |

Không có phương án nào tự đảm bảo fairness, sticky sessions, readiness-aware routing hay retries. Chúng giải quyết **khâu lắng nghe và kết nối**, còn quản lý traffic phải thiết kế theo mục tiêu.

### 4.5. network_mode: host không phải đường vòng để né xung đột

Với host network mode trong môi trường hỗ trợ, container dùng không gian mạng của host theo mô hình phù hợp. Cách publish `-p` không còn ý nghĩa như bridge mapping, và nhiều bản sao của cùng app cố bind cùng `0.0.0.0:80` **vẫn có thể tranh chấp cổng host**.

Chuyển từ `bridge` sang `host` chỉ để lệnh scale không báo lỗi có thể mở rộng bề mặt truy cập, giảm cô lập mạng và làm cấu hình khó chuyển môi trường. Đây **không** phải cách sửa được khuyến nghị.

## 5. Lab A — Scale thành công khi không publish host ports

Lab sử dụng **Nginx** và **Alpine** trên một Docker Engine, không build image mới, không tạo volume và không mở host port. Mỗi Nginx replica ghi hostname của nó vào trang mặc định để người học nhận diện instance trả response.

**Điều kiện:** Docker Engine và plugin Compose V2 hoạt động, có thể pull `nginx:alpine` và `alpine:3.21`. Tạo một thư mục **riêng** ví dụ `compose-scale-lab` để đặt file `compose.yaml`; không thay file của ứng dụng thật.

### 5.1. Viết compose.yaml

~~~yaml
services:
  web:
    image: nginx:alpine
    # Chỉ dùng cho lab: file index được viết vào writable layer của mỗi replica.
    command:
      - sh
      - -c
      - "hostname > /usr/share/nginx/html/index.html; exec nginx -g 'daemon off;'"

  client:
    image: alpine:3.21
    command: ["sleep", "3600"]
~~~

**Không** khai báo `container_name` và **không** khai báo `ports:` ở service `web`. Nginx vẫn có thể lắng nghe port 80 trong từng container. Compose tạo default user-defined network cho project; `client` cùng network có thể phân giải tên service `web`.

Giải thích lệnh Nginx:

- `hostname` in hostname hiện tại của replica.
- Dấu `>` chuyển output vào `/usr/share/nginx/html/index.html` (tệp **trong container**, dùng cho lab).
- `exec nginx -g 'daemon off;'` chạy Nginx foreground thay cho shell, giúp PID 1 phản ánh vòng đời Nginx tốt hơn.
- Đây là cấu hình lab dùng filesystem ghi được của image; không dùng cách sửa index file trong runtime container production để lưu dữ liệu bền vững.

### 5.2. Kiểm tra cấu hình và tạo 3 replicas

Chạy trong thư mục chứa file:

~~~bash
docker compose version
docker compose -p scale-lab config
docker compose -p scale-lab up -d --scale web=3
docker compose -p scale-lab ps
~~~

Compose thường tạo ba container Nginx cùng service `web` và một container `client`. Kết quả có thể có các tên minh họa:

~~~text
scale-lab-web-1
scale-lab-web-2
scale-lab-web-3
scale-lab-client-1
~~~

Tên/ID được Engine cấp thực tế có thể khác; không viết application config phụ thuộc danh sách trên.

### 5.3. Xác minh từng replica có hostname riêng

~~~bash
docker compose -p scale-lab exec --index 1 -T web hostname
docker compose -p scale-lab exec --index 2 -T web hostname
docker compose -p scale-lab exec --index 3 -T web hostname
~~~

Các kết quả thường khác nhau vì đó là ba containers độc lập. Nếu lệnh thất bại, kiểm tra `docker compose -p scale-lab ps -a` và logs trước khi kết luận lỗi CLI.

Đọc trang HTML được từng replica ghi vào writable layer:

~~~bash
docker compose -p scale-lab exec --index 1 -T web cat /usr/share/nginx/html/index.html
docker compose -p scale-lab exec --index 2 -T web cat /usr/share/nginx/html/index.html
docker compose -p scale-lab exec --index 3 -T web cat /usr/share/nginx/html/index.html
~~~

Từ đây, bạn có bằng chứng file của từng replica được tạo **bên trong chính container đó**, không được Compose chia sẻ tự động qua named volume.

### 5.4. Thử DNS service name từ client

~~~bash
docker compose -p scale-lab exec -T client nslookup web
docker compose -p scale-lab exec -T client wget -qO- http://web:80/
~~~

Trong user-defined Compose network, tên `web` có thể phân giải tới các endpoints của service. `nslookup` có thể thấy nhiều địa chỉ IP tương ứng với các replicas. `wget` sẽ gọi một endpoint được chọn theo quá trình DNS/socket của client.

**Không suy luận rằng mỗi lần `wget` sẽ đến một replica khác.** Client có thể cache DNS, chọn cùng địa chỉ, tái sử dụng kết nối hoặc có các chính sách chọn endpoint riêng. Nếu chỉ thấy hostname của một replica trong nhiều lần request, **không đủ chứng minh** ba replicas không hoạt động. Hãy kiểm tra `compose ps`, `exec --index` và `network inspect`.

### 5.5. Xem network và nhiều endpoints

~~~bash
docker network ls
docker network inspect scale-lab_default
docker compose -p scale-lab ps -q web
~~~

Tên network `scale-lab_default` là trường hợp thông dụng khi dùng `-p scale-lab` và default network; nếu file Compose đổi `networks.name`, hãy lấy tên **thực** từ `docker network ls`/labels.

Sơ đồ vận hành:

~~~text
client container --DNS query "web"--> Docker embedded DNS
      |                         |-> endpoint web replica #1
      |                         |-> endpoint web replica #2
      |                         '--> endpoint web replica #3
      '--HTTP request to an address selected by client-->
~~~

Mạng/DNS giúp **khám phá** endpoints; chúng không thay thế toàn bộ chính sách load balancing cần thiết cho ứng dụng production.

### 5.6. Tăng lên 5 bản sao

~~~bash
docker compose -p scale-lab up -d --scale web=5
docker compose -p scale-lab ps -a
docker compose -p scale-lab exec --index 5 -T web hostname
~~~

Khi tăng lên 5, Compose cố tạo thêm các containers cần thiết. Nếu thiếu RAM, CPU, network IP hoặc cấu hình image lỗi, số replica thực tế có thể không đạt 5; đọc `ps -a` và `logs`.

### 5.7. Giảm về 2 bản sao

~~~bash
docker compose -p scale-lab up -d --scale web=2
docker compose -p scale-lab ps -a
~~~

Compose giảm số instances của service. Các replicas bị loại bỏ mất writable layers riêng; file `index.html` riêng của chúng cũng không được bảo toàn theo cách lưu trạng thái bền. Vì vậy lab này cố ý không dùng dữ liệu nghiệp vụ quan trọng.

Tránh viết ứng dụng dựa vào giả định “replica #3 luôn tồn tại” hoặc “scale down luôn xóa đúng index cao nhất theo mọi phiên bản”. Chọn logic theo service discovery và trạng thái lưu độc lập, không theo tên container.

### 5.8. Quan sát logs và thống kê tài nguyên

~~~bash
docker compose -p scale-lab logs --tail 30 web
docker compose -p scale-lab logs --index 1 --tail 20 web
docker compose -p scale-lab ps
docker stats --no-stream
~~~

Logs của service `web` có thể tổng hợp từ nhiều containers; `--index` giúp tập trung một bản sao nếu CLI hỗ trợ tùy chọn tương ứng. `docker stats` giúp thấy tổng và từng mức tiêu thụ CPU/RAM; **nhiều replicas không có nghĩa tổng mức sử dụng tài nguyên giữ nguyên**.

### 5.9. Dọn project lab

~~~bash
docker compose -p scale-lab down
~~~

Lệnh `down` thường dừng/xóa containers và networks của project. Không thêm `-v` khi không có nhu cầu xóa volumes; trên một ứng dụng thật, `down -v` có thể xóa dữ liệu bền. **Không dùng `docker system prune`** để dọn chỉ một lab.

## 6. Lab B — Scale thất bại vì cố định host port

Tạo **thư mục khác** ví dụ `compose-scale-fixed-port`, chứa một `compose.yaml` độc lập:

~~~yaml
services:
  web:
    image: nginx:alpine
    ports:
      - "127.0.0.1:18086:80"
~~~

Vì mỗi replica cùng muốn chiếm host binding `127.0.0.1:18086/tcp`, ví dụ này có thể chạy với một replica nhưng **không scale nhiều containers trên cùng Engine** theo cách publish port trực tiếp.

### 6.1. Chạy một bản sao

Trước khi chạy, bảo đảm host port `18086` **đang trống**, nếu không hãy chọn một port cao khác dành riêng cho lab. Không dừng dịch vụ của người khác để lấy cổng.

~~~bash
docker compose -p scale-fixed-port config
docker compose -p scale-fixed-port up -d --scale web=1
docker compose -p scale-fixed-port port web 80
~~~

Khi Nginx ready, từ host:

~~~bash
curl -f http://127.0.0.1:18086/
~~~

Lệnh trên xác minh host binding đang hoạt động với **một** backend container.

### 6.2. Thử tăng lên hai bản sao và quan sát lỗi có chủ ý

~~~bash
docker compose -p scale-fixed-port up -d --scale web=2
docker compose -p scale-fixed-port ps -a
~~~

Lệnh scale **dự kiến thất bại**, thường báo lỗi host port đã dùng khi tạo replica thứ hai. Một container có thể vẫn đang chạy và một container khác có thể ở trạng thái Created/Exited; không mặc định rằng lệnh thất bại đã tự dọn hết mọi tài nguyên.

Trường hợp này khác với việc cổng 80 **bên trong** container bị trùng. Hai container vẫn có network namespaces và IP riêng; Docker gặp vấn đề khi publish cả hai tới **cùng host port 18086**.

### 6.3. Không sửa bằng các thủ thuật nguy hiểm

Không nên:

- Dùng `network_mode: host` để “bỏ qua Docker NAT”; hai tiến trình vẫn có thể tranh chấp cùng listener port.
- Dùng `-p 18086:80` bỏ địa chỉ loopback; vẫn trùng port, lại có thể công bố ra LAN.
- Tắt host firewall hoặc chạy `--privileged`; đây không phải lỗi thiếu đặc quyền.
- Đổi host port của replica bằng cách tạo `container_name` khác nhau trong một service; `--scale` không cung cấp biến index tự động theo cách đó.
- Dừng một process bất kỳ đang dùng host port mà chưa xác định quyền sở hữu.

Cách khắc phục thường là **bỏ fixed published port khỏi các replicas**, rồi dùng proxy/gateway duy nhất để public dịch vụ hoặc cấp host port riêng có kiểm soát.

### 6.4. Dọn hậu quả sau khi kiểm tra

~~~bash
docker compose -p scale-fixed-port ps -a
docker compose -p scale-fixed-port down
~~~

Chỉ dọn project `scale-fixed-port` của lab. Nếu container đầu tiên vẫn chạy sau lỗi scale, `down` sẽ dọn nó theo phạm vi project. Không dùng prune hoặc xóa tất cả containers Nginx trên Docker Engine dùng chung.

## 7. Lab C — Scale thất bại vì container_name cố định

Trong **thư mục riêng** `compose-scale-fixed-name`, tạo:

~~~yaml
services:
  web:
    image: nginx:alpine
    container_name: my-fixed-web
~~~

Thử:

~~~bash
docker compose -p scale-fixed-name config
docker compose -p scale-fixed-name up -d --scale web=2
~~~

Compose **không cho scale** một service khai báo `container_name` vượt quá một container. Đây là một ràng buộc của Compose file, không phải lỗi ngẫu nhiên từ Docker host.

Để sửa, **xóa khóa `container_name`** khỏi Compose file:

~~~yaml
services:
  web:
    image: nginx:alpine
~~~

Sau đó:

~~~bash
docker compose -p scale-fixed-name config
docker compose -p scale-fixed-name up -d --scale web=2
docker compose -p scale-fixed-name ps
docker compose -p scale-fixed-name down
~~~

Nếu Compose trước đó có tạo một container với tên cố định, nó có thể còn tồn tại sau lần sửa tùy trạng thái/lifecycle. Hãy inspect theo **project** và xử lý bằng Compose CLI trước khi dùng `docker rm` trực tiếp; không xóa container không thuộc lab.

## 8. Host ports tự động: scale được nhưng chưa phải load balancing

Một phương án cho lab là để Engine cấp **một host port khác nhau** cho mỗi replica. Với cú pháp ngắn:

~~~yaml
services:
  web:
    image: nginx:alpine
    ports:
      - "80"
~~~

Trong Compose, `"80"` ở `ports` có nghĩa **publish container port 80 với host port được cấp động**, **không** phải chỉ mô tả cổng nội bộ. Cách này giúp tránh tranh chấp cùng một host port, nhưng host bindings có thể xuất hiện trên các interfaces mặc định, **không phù hợp với mọi yêu cầu bảo mật**.

### 8.1. Dùng host_ip loopback nếu backend hỗ trợ

Một biến thể dạng dài thể hiện rõ mục tiêu lab host-local:

~~~yaml
services:
  web:
    image: nginx:alpine
    ports:
      - target: 80
        host_ip: 127.0.0.1
        protocol: tcp
~~~

Đây là một **file thay thế** cho file ví dụ trước, không thêm hai danh sách `ports` cùng mục đích. Khi `published` không chỉ định, Compose/Engine sẽ chọn host port khả dụng theo triển khai. Một số network drivers/backends không hỗ trợ mọi tùy chọn `host_ip`; nếu báo lỗi, đừng bỏ giới hạn địa chỉ theo kiểu làm dịch vụ lộ ra mạng mà chưa review.

### 8.2. Kiểm tra các ports được cấp cho từng replica

Trong thư mục Compose đã chọn một trong hai cấu hình:

~~~bash
docker compose -p scale-dynamic-ports up -d --scale web=3
docker compose -p scale-dynamic-ports ps
docker compose -p scale-dynamic-ports port --index 1 web 80
docker compose -p scale-dynamic-ports port --index 2 web 80
docker compose -p scale-dynamic-ports port --index 3 web 80
~~~

Ví dụ kết quả **minh họa**, không phải port được cam kết:

~~~text
127.0.0.1:32781
127.0.0.1:32782
127.0.0.1:32783
~~~

Mỗi replica có host port riêng. Khi recreate container, các port động có thể thay đổi; **không** hard-code chúng vào mobile app, browser frontend hoặc DNS công khai. Nếu chọn cú pháp ngắn `"80"` thay vì long-form `host_ip: 127.0.0.1`, host address hiển thị có thể là wildcard theo mặc định (ví dụ `0.0.0.0`), không phải `127.0.0.1` như minh họa.

Kiểm tra host binding thật:

~~~bash
docker compose -p scale-dynamic-ports ps
docker compose -p scale-dynamic-ports port --index=1 web 80
~~~

`docker compose port --index` giúp tìm được published endpoint của **một replica**, không phải một cổng chung có load balancing cho cả service.

### 8.3. Khi nào phù hợp dùng dynamic ports?

Host ports tự động có thể hữu ích cho:

- Thử nghiệm nhiều instances trên một development host.
- Automation/test harness thu thập mapping sau khi tạo containers.
- Hệ thống quản lý endpoint có khả năng tự đăng ký service đúng ports được cấp.

Không nên dùng làm phương án mặc định để browser/mobile clients kết nối trực tiếp tới ba URLs có ports thay đổi liên tục. Với ứng dụng web, một **reverse proxy/ingress ổn định** thường dễ quản lý hơn, đồng thời có nơi cấu hình TLS/authentication, request routing, rate limit và observability.

### 8.4. Dọn lab

~~~bash
docker compose -p scale-dynamic-ports down
~~~

Không cần dùng `docker network prune` hoặc `docker system prune`. Đảm bảo chạy lệnh trong **đúng thư mục chứa file Compose** của `scale-dynamic-ports` và dùng đúng project name đã tạo.

## 9. Thiết kế đúng với proxy/ingress có một published endpoint

Đối với ứng dụng web nhiều replicas, một mẫu kiến trúc thường phù hợp là:

~~~mermaid
flowchart LR
    U["Browser hoặc API client"] -->|"https://app.example.com:443"| E["Edge proxy/ingress\nhost port 443"]
    subgraph NET["Compose backend network"]
        E -->|"http://web:80"| A["web replica #1"]
        E -->|"http://web:80"| B["web replica #2"]
        E -->|"http://web:80"| C["web replica #3"]
    end
    A --> D["External database/cache\nđược vận hành riêng"]
    B --> D
    C --> D
~~~

Trong mô hình này:

1. **Chỉ edge proxy** publish cổng từ Docker host ra nguồn cần phục vụ, ví dụ 443/TCP.
2. **Service web** có nhiều replicas trên user-defined network; không publish fixed host port cho mỗi replica.
3. Proxy biết cách **khám phá và cập nhật tập backend endpoints**, kiểm tra readiness và chuyển tiếp request.
4. Ứng dụng không lưu session/dữ liệu chỉ trong writable layer nếu các request của một user có thể vào nhiều replicas.
5. Reverse proxy áp dụng TLS, request limits, auth policy, header/trust configuration và logging theo yêu cầu.

Đây là **kiến trúc logic**, chưa phải một Compose file hoàn chỉnh cho production: bạn cần chọn một proxy/gateway có chiến lược DNS/service discovery phù hợp, health checks, timeout, load-balancing algorithm và quy tắc reconfiguration khi replicas thay đổi.

### 9.1. Tại sao không chỉ đặt nginx:alpine proxy đến web rồi xong?

Với một số reverse proxies, khai báo upstream theo tên `web` có thể dẫn tới việc tên được **phân giải chỉ tại startup hoặc được cache**. Khi scale từ 3 lên 5 hoặc recreate, IP backend thay đổi; một proxy không refresh endpoints có thể tiếp tục gửi request tới IP cũ.

Không khẳng định chỉ viết:

~~~nginx
upstream backend_pool {
    server web:80;
}
~~~

là đủ để bảo đảm traffic đến mọi replica mới. Đây chỉ là một **đoạn cấu hình minh họa**, còn hành vi DNS refresh/load balancing phụ thuộc version và cấu hình proxy, resolver, connection reuse và cách upstream được định nghĩa. Trong production, kiểm tra **cơ chế discovery động** do proxy thực sự hỗ trợ thay vì dựa vào mặc định khó đoán.

### 9.2. DNS service name không bảo đảm request nào cũng cân bằng

User-defined bridge thường cho phép tên `web` phân giải tới nhiều địa chỉ IP hiện hành. Nhưng:

- DNS resolution không đảm bảo round-robin HTTP requests theo tỉ lệ chính xác.
- Một TCP connection có thể phục vụ nhiều HTTP requests qua keep-alive, luôn tới một backend.
- DNS cache ở ứng dụng, runtime hoặc proxy có thể giữ IP cũ sau recreate.
- Replica chưa ready vẫn có thể tồn tại trong network; không mặc định Docker DNS loại bỏ nó chỉ vì `unhealthy`.
- Retry một request có side effect (POST thanh toán, tạo đơn) phải tuân thủ idempotency để tránh lặp tác vụ.

Để có cân bằng tải đúng nghĩa, cần một tầng **load balancer** hoặc client-aware discovery/retry được thiết kế với chính sách cụ thể. Không chỉ nhìn `nslookup web` có ba IP rồi kết luận traffic chia đều.

### 9.3. Healthcheck và readiness trong lúc scale

Compose hỗ trợ healthcheck cho từng container:

~~~yaml
services:
  web:
    image: nginx:alpine
    healthcheck:
      test: ["CMD-SHELL", "wget -qO- http://127.0.0.1:80/ >/dev/null || exit 1"]
      interval: 15s
      timeout: 3s
      retries: 3
      start_period: 10s
~~~

Đây là **mẫu thay thế/bổ sung nếu runtime image thực sự có `wget`** và endpoint đại diện cho khả năng phục vụ. Kiểm tra tool availability và thử nghiệm trước khi đưa vào production. Với API thật, nên dùng endpoint readiness phản ánh khởi tạo và các dependency thiết yếu, không phải chỉ đọc trang HTML nếu trang đó không nói lên gì về chức năng.

**Quan trọng:** container `unhealthy` không mặc nhiên bị Docker Engine restart, và Docker Compose không tự có đầy đủ cơ chế rút traffic khỏi upstream như một bộ điều phối cluster. Proxy hoặc thành phần định tuyến phải được cấu hình để không gửi request vào instance chưa sẵn sàng.

### 9.4. Tránh public nhiều cổng chỉ để dễ debug

Không publish tất cả replicas lên `0.0.0.0:HOSTPORT` cho tiện quan sát. Điều đó tăng số cổng phải bảo vệ bằng firewall, có thể bỏ qua authentication/TLS của proxy và làm lộ API debug/admin endpoints.

Khi cần kiểm tra nội bộ, có thể:

~~~bash
docker compose -p scale-lab exec --index 1 -T web hostname
docker compose -p scale-lab exec -T client wget -qO- http://web:80/
~~~

hoặc sử dụng một container debug được cấp quyền vào network tương ứng, **không nhất thiết publish ra host**. Không gắn Docker socket vào container ứng dụng chỉ để proxy tự đọc thông tin nếu chưa đánh giá rủi ro đặc quyền của Engine API.

## 10. Khai báo số replicas trong YAML và mức ưu tiên của CLI

Ngoài lệnh `--scale`, Compose Specification có thuộc tính `scale` ở service để khai báo số instance mong muốn:

~~~yaml
services:
  web:
    image: nginx:alpine
    scale: 3
~~~

Khi chạy `docker compose up -d` trong môi trường hỗ trợ, Compose có thể dựa trên `scale: 3` để tạo ba instances. Còn `docker compose up -d --scale web=5` **ghi đè giá trị service `scale` trong lần chạy lệnh đó**, theo mô tả của Docker CLI.

### 10.1. CLI override không phải cơ chế lưu ý định dài hạn

Một pipeline muốn duy trì ba replicas không nên chỉ ghi nhớ rằng “hôm trước có ai đó đã chạy `--scale web=3`” rồi thôi. Cần lưu **số replicas mong muốn** trong cấu hình/biến CI có kiểm soát, hoặc truyền `--scale` nhất quán ở mọi lần reconcile/deploy.

Ví dụ một lệnh triển khai rõ ràng:

~~~bash
docker compose -p scale-app up -d --scale web=3
~~~

Nếu muốn ấn định số lượng cho nhiều môi trường, có thể dùng cấu hình riêng hoặc một biến được validate rõ. Không đặt lệnh scale trong **shell history ngẫu nhiên** làm nguồn sự thật duy nhất.

### 10.2. deploy.replicas và service scale

Compose Deploy Specification có:

~~~yaml
services:
  web:
    image: nginx:alpine
    deploy:
      replicas: 3
~~~

`deploy.replicas` mô tả desired replicas theo đặc tả deploy; mức hỗ trợ các thuộc tính của `deploy` phụ thuộc runtime/CLI/target platform. Với Docker Compose chạy local, hành vi thực tế cần được kiểm tra theo phiên bản. Nếu **đồng thời** khai báo `scale` và `deploy.replicas`, đặc tả yêu cầu các giá trị đó phải **nhất quán**; đừng ghi `scale: 2` rồi `deploy.replicas: 5` và kỳ vọng Compose tự giải quyết.

**Phân biệt:** `docker compose up --scale` dành cho Compose project; `docker service scale` và `docker stack deploy` thuộc phạm vi Swarm, có scheduler/ingress khác. Kubernetes `replicas` lại thuộc một mô hình điều phối khác. Tên trường tương tự không đồng nghĩa các triển khai là như nhau.

### 10.3. Kết hợp nhiều services trong một lần up

Tùy Compose CLI, bạn có thể đưa nhiều yêu cầu `--scale`:

~~~bash
docker compose -p scale-app up -d --scale web=3 --scale worker=2
~~~

Lệnh minh họa chỉ chạy được nếu Compose file thật có cả `web` và `worker`. Với worker xử lý job, phải kiểm tra **tính đồng thời và idempotency**; tăng 2 workers không được làm một message bị xử lý hai lần nếu queue/acknowledgement không được thiết kế đúng.

## 11. Vấn đề dữ liệu bền và khối lượng công việc có trạng thái

Scale nhiều replicas thường dễ với một HTTP service **stateless**, nhưng không thể áp dụng máy móc cho database hoặc workload ghi vào cùng filesystem.

### 11.1. Writable layer của từng container là riêng biệt

Nếu `web-1` ghi file vào `/tmp/session.json` trong writable layer mà không có mount:

- `web-2` không tự nhìn thấy file của `web-1`.
- Request tiếp theo của cùng người dùng đến `web-3` có thể không đọc được session trước đó.
- Scale down/recreate `web-1` có thể làm mất file chỉ nằm trong writable layer đó.

Giải pháp thông thường là thiết kế service stateless, sử dụng external session/cache/database/object storage phù hợp, và bảo đảm read/write semantics đúng theo nghiệp vụ.

### 11.2. Một named volume không tự trở thành volume riêng cho mỗi replica

Ví dụ nguy hiểm nếu ứng dụng không hỗ trợ shared writes:

~~~yaml
services:
  web:
    image: example/app:1
    volumes:
      - app-data:/var/lib/app

volumes:
  app-data:
~~~

Nếu `web` được scale thành 3, cả ba replicas có thể cùng gắn **named volume `app-data`**. Điều đó **không** tự tạo ba volume độc lập và cũng không bảo đảm file locking, isolation hay tính nhất quán khi nhiều writers cùng thao tác. Với SQLite hoặc database data directory, concurrent writers không được hỗ trợ theo cách triển khai có thể gây corruption hoặc lock contention.

Đây là **đoạn mô tả rủi ro**, không phải lời khuyên dùng chung volume để scale stateful app. Chỉ chia sẻ volume khi **ứng dụng và storage driver** được thiết kế cho truy cập đồng thời với semantics chính xác; có backup và recovery plan.

### 11.3. Bind mount cũng có thể gây tranh chấp

Một cấu hình:

~~~yaml
volumes:
  - ./data:/var/lib/app
~~~

trong cùng service được scale có thể khiến nhiều containers cùng đọc/ghi **thư mục host**. Trên Docker Desktop, đường dẫn có thể qua VM/backend file sharing; latency và quyền file cũng khác máy Linux host. Không coi bind mount là giải pháp cluster storage chỉ vì các replicas cùng thấy đường dẫn.

### 11.4. Không scale database bằng cách tăng số container tự do

Nếu `db` là PostgreSQL/MySQL đơn lẻ, chỉ sửa:

~~~bash
docker compose -p scale-app up -d --scale db=3
~~~

không tạo ra một cụm database có replication, leader election, failover hay nhất quán dữ liệu. Nó có thể khiến nhiều processes tranh chấp data directory/host port và gây lỗi nghiêm trọng.

Scaling database đòi hỏi kiến trúc và công cụ **được database hỗ trợ**: primary/replicas, replication, backup/WAL, quorum/leader election khi thích hợp, kết nối client và migrations an toàn.

### 11.5. Job, cron, migration và thao tác chỉ được chạy một lần

Một service web có `command` chứa:

~~~text
migrate-schema && start-server
~~~

có thể chạy migration **trong cả ba replicas** khi scale. Nếu các migration không được thiết kế cho concurrent execution, có thể gây lock, ghi đè trạng thái hoặc tranh chấp DDL.

Phương án tốt hơn là tách migration thành **job one-off** có phối hợp triển khai/lock/transaction phù hợp, chạy trước khi cho replicas mới nhận traffic. Tương tự, nếu mỗi replica đều chạy cron gửi email lúc 00:00, ba replicas có thể gửi ba lần nếu không có distributed lock/leader election hoặc thiết kế idempotent.

**Tăng số bản sao nhân bản hành vi khởi động**, không chỉ nhân bản khả năng xử lý HTTP.

## 12. Session, cache, queue và idempotency sau khi scale

### 12.1. Session ở RAM từng replica

Nếu web app lưu session trong memory của từng container, request đăng nhập có thể vào `web-1`, còn request kế tiếp vào `web-2`. Người dùng thấy bị đăng xuất vì session chỉ có ở một process.

Có thể dùng shared session store, signed stateless tokens phù hợp, hoặc session affinity khi được thiết kế có chủ đích. Sticky sessions không thay thế backup/state replication: nếu replica chứa session chết, dữ liệu session tại RAM đó vẫn có thể mất.

### 12.2. Cache và consistency

Cache trong memory mỗi replica là **cache riêng**, nên dữ liệu có thể khác nhau giữa replicas sau khi update. Cần chọn TTL/invalidation/versioning; nếu đòi consistency cao, phải xác định contract. Không hiểu “cùng image, cùng service name” là “cùng memory”.

### 12.3. Queue workers và xử lý trùng

Tăng worker replicas thường có ích nếu queue hỗ trợ nhiều consumers. Nhưng với hệ thống *at-least-once delivery*, một job có thể được giao lại nếu worker crash trước ACK. Khi scale, nguy cơ race được bộc lộ rõ hơn.

Thiết kế:

- ACK/retry/backoff có kiểm soát.
- Idempotency key cho tác vụ side effect.
- Consumer groups/partition assignment theo semantics của broker.
- Giới hạn số lượng worker theo DB connection pool/third-party rate limit.
- Graceful shutdown để hoàn tất/nhả jobs khi scale down.

### 12.4. Connection pool tới database

Giả sử mỗi replica mở một pool 20 database connections. Nếu scale từ 2 lên 10, **số kết nối tối đa toàn service có thể tăng theo replica count**, làm database hết connection slots. Phải tính budget tổng và giới hạn đồng thời, không chỉ xem CPU của từng container.

Với backend phụ thuộc rate-limited API, việc scale N replicas cũng có thể nhân số request ra bên ngoài. Khi vận hành, cần metrics/quotas theo **toàn hệ thống**, không chỉ per-replica.

## 13. Năng lực host và giới hạn tài nguyên khi tăng replica

Scale từ một lên năm replicas không sinh ra CPU/RAM mới. Tất cả chạy trong phạm vi Docker Engine/host/backend đã chọn. Nếu mỗi replica cần bộ nhớ lớn, filesystem cache, connection pool hay log volume riêng, tổng áp lực tài nguyên có thể tăng đáng kể.

### 13.1. Kiểm tra capacity trước khi scale

Các câu hỏi quan trọng:

- Host còn đủ CPU, RAM, disk, inode, network IP và file descriptors không?
- Memory limits và OOM policy có khiến các replicas mới crash liên tục không?
- Database/Redis/queue/backends có đủ connections, IOPS, throughput và quotas không?
- Latency/throughput hiện tại đang bị nghẽn ở web tier hay ở dependency dùng chung?
- Service có thể start nhiều instances đồng thời mà không tranh chấp migration/lock/cron không?
- Replica mới đã ready trước khi nhận traffic chưa?

Docker CLI có thể hỗ trợ quan sát:

~~~bash
docker stats --no-stream
docker system df
docker compose -p scale-lab ps -a
docker compose -p scale-lab logs --tail 50 web
~~~

`docker system df` cho biết một phần dung lượng Docker-managed resources, **không** thay toàn bộ phép đo host disk usage, memory pressure hoặc filesystem quota. Đừng chạy `docker system prune` chỉ vì thấy disk usage tăng sau scale; có thể xóa image/cache/volume của ứng dụng khác.

### 13.2. Ví dụ ràng buộc tài nguyên một replica

Compose service có thể khai báo giới hạn theo khả năng runtime:

~~~yaml
services:
  web:
    image: nginx:alpine
    cpus: "0.50"
    mem_limit: 256m
    pids_limit: 128
~~~

Đây là **mẫu giới hạn**, không phải các giá trị khuyến nghị cho mọi app. Trên runtime/Compose version hỗ trợ, mỗi replica chịu giới hạn riêng; tổng nhu cầu và áp lực host vẫn tăng khi số replicas tăng. Với Java/JVM hoặc ứng dụng có nhiều worker threads, cần xem hiệu ứng memory limit, GC, thread count và OOM.

Các trường trong `deploy.resources` cũng cần hiểu theo Compose Deploy Specification và mức hỗ trợ của platform/CLI. Đừng dựa vào việc YAML có một trường mà không kiểm tra **runtime có thực sự áp giới hạn** hay không.

### 13.3. Bao nhiêu replica là đủ?

Không có công thức `replicas = số CPU` áp dụng cho mọi workload. Quyết định nên dựa trên:

1. Load test hoặc traffic thực tế, có percentiles latency (p50/p95/p99).
2. Throughput theo mỗi replica trong điều kiện healthy.
3. CPU/RAM/pool/DB metrics khi tăng N.
4. Thời gian startup, warm cache, health readiness và graceful shutdown.
5. Số bản sao cần để chịu lỗi process/container so với giới hạn host.
6. Chi phí tổng, nhu cầu dự phòng và giới hạn dependency.

Nếu throughput không tăng dù thêm replicas, hãy xác định bottleneck trước khi tiếp tục scale. Tăng nhiều web containers trong khi DB đã bão hòa có thể làm cả hệ thống chậm hơn.

## 14. Vận hành scale mà không gây gián đoạn không cần thiết

Lệnh `docker compose up -d --scale web=N` là cơ chế thay đổi số lượng container, **không tự cam kết zero-downtime deployment**. Các request đang xử lý có thể bị ngắt nếu replica bị stop/recreate, connection routing vẫn dùng endpoint cũ hoặc backend chưa ready.

### 14.1. Quy trình trước khi scale up

Một quy trình cơ bản:

1. **Xác định service cần scale** và chắc chắn nó hỗ trợ nhiều instances.
2. Kiểm tra `container_name`, `ports`, mounts, one-time startup tasks và cấu hình network.
3. Kiểm tra số replicas đang chạy và resource headroom.
4. Xác minh image digest/version, cấu hình environment/secrets tương thích giữa replicas.
5. Đảm bảo endpoint readiness hoạt động và proxy/router có cách nhận biết backends mới.
6. Tăng replicas theo bước phù hợp; kiểm tra `ps`, `logs`, readiness, traffic và latency.
7. Khi metrics không cải thiện hoặc lỗi tăng, chuẩn bị giảm về mức trước với plan phục hồi.

Ví dụ trong lab:

~~~bash
docker compose -p scale-lab ps -a
docker compose -p scale-lab up -d --scale web=3
docker compose -p scale-lab ps
docker compose -p scale-lab logs --tail 50 web
~~~

### 14.2. Chờ ready là trách nhiệm khác với scale

Tùy phiên bản Compose CLI, `docker compose up` có thể hỗ trợ `--wait` và `--wait-timeout` để đợi service đạt trạng thái running/healthy theo cơ chế CLI:

~~~bash
docker compose -p scale-lab up -d --scale web=3 --wait --wait-timeout 60
~~~

Việc đợi container `running` hoặc `healthy` **không tự chứng minh** load balancer đang đưa traffic tới đúng tập replicas. Healthcheck nội bộ có thể thành công khi ứng dụng chỉ bind loopback trong container, trong khi external client vẫn không kết nối được.

Trong production, cần thử từ **đường client thật** qua proxy/ingress, đồng thời đảm bảo trạng thái readiness có ý nghĩa với chức năng phục vụ. Healthcheck không được thiết kế đúng có thể gây false positive hoặc false negative.

### 14.3. Scale down cần graceful shutdown

Khi giảm số replicas, một instance có thể đang:

- Xử lý HTTP request dài.
- Giữ WebSocket/TCP keep-alive connections.
- Chạy job queue chưa ACK.
- Ghi file upload hoặc transaction.
- Giữ session/user state chỉ trong memory.

Nếu shutdown quá nhanh, người dùng nhận 502/503 hoặc dữ liệu dở dang. Compose cho phép cấu hình signal/grace period theo service, ví dụ:

~~~yaml
services:
  web:
    image: example/web:1
    stop_signal: SIGTERM
    stop_grace_period: 30s
~~~

Đây là **ví dụ cấu hình**, image `example/web:1` không được bảo đảm tồn tại. Ứng dụng cần **xử lý SIGTERM**, ngừng nhận request mới, hoàn tất công việc đang thực thi trong thời gian được phép, rồi exit; timeout chỉ là giới hạn, không khiến ứng dụng tự graceful nếu code không hỗ trợ.

Một proxy có chính sách drain connections và health-based endpoint removal sẽ cần phối hợp phù hợp với quá trình dừng instance. Compose alone không tự cung cấp đầy đủ drain/routing policy cho mọi tình huống.

### 14.4. Recreate khi thay image/config khác scale

Khi image hoặc Compose configuration thay đổi, `docker compose up` có thể dừng và recreate các container để áp dụng bản mới. Flags `--force-recreate` và `--no-recreate` thay đổi hành vi này theo mục đích, nhưng **không thay** việc thiết kế rollback và data migrations.

Lệnh:

~~~bash
docker compose -p scale-app up -d --scale web=3 --force-recreate
~~~

chỉ minh họa sự kết hợp; **không chạy trên production** khi chưa có kế hoạch downtime vì buộc recreate toàn bộ containers liên quan, ảnh hưởng kết nối và dữ liệu chỉ nằm trong writable layers. Với deploy zero-downtime nghiêm ngặt, dùng rolling/blue-green hoặc orchestration phù hợp, có kiểm thử cutover và rollback.

### 14.5. Scaling không đồng nghĩa high availability

Ba replicas trên **một host** có thể chịu lỗi một process/container nếu proxy có khả năng định tuyến tới hai instances còn lại. Nhưng nếu Docker Engine, host disk, network switch hoặc backend VM đó ngừng hoạt động, cả ba cùng mất.

Nếu mục tiêu là HA vượt qua sự cố host, cần **đa host**, load balancer ở cấp thích hợp, dữ liệu được bảo vệ và kế hoạch disaster recovery. Compose `--scale` một mình chỉ cung cấp **nhân bản instance cùng Engine**, không đủ cho fault tolerance cấp hạ tầng.

## 15. Chẩn đoán khi --scale không tạo đủ replicas

Tách thành hai nhóm:

- **Không thể tạo containers** do cấu hình: `container_name`, fixed ports, sai service, thiếu image, lỗi volume path hoặc resource constraints.
- **Containers đã tạo nhưng không phục vụ đúng**: crash loop, healthcheck unhealthy, DNS/route/load balancer sai, ứng dụng chỉ bind localhost, thiếu dependency hoặc stateful conflicts.

~~~mermaid
flowchart TD
    A["docker compose up --scale web=3"] --> B{"Compose có báo lỗi?"}
    B -->|Có| C{"Lỗi config/replicas?"}
    C -->|container_name| D["Bỏ container_name"]
    C -->|port allocated| E["Bỏ fixed host port hoặc thêm proxy"]
    C -->|Khác| F["Kiểm tra image, volume, network, Engine"]
    B -->|Không| G["docker compose ps -a"]
    G --> H{"Đủ 3 containers running?"}
    H -->|Không| I["logs, inspect State, OOM, startup"]
    H -->|Có| J{"Client gọi đúng service:port?"}
    J -->|Không| K["DNS/network/target port và bind address"]
    J -->|Có| L["Proxy readiness, latency, distribution, state"]
~~~

### 15.1. Bộ lệnh kiểm tra cấu hình và số instances

~~~bash
docker compose -p scale-lab config
docker compose -p scale-lab ps -a
docker compose -p scale-lab ps -q web
docker compose -p scale-lab logs --tail 100 web
docker compose -p scale-lab logs --index 1 --tail 50 web
~~~

Nếu dùng một project khác, thay **đồng thời** `-p` và thư mục Compose file phù hợp. Không nên chạy `-p scale-lab` trong thư mục một dự án khác vì Compose có thể hiểu cấu hình khác nhưng giữ tên project cũ, dẫn tới nguy cơ thao tác sai tài nguyên.

### 15.2. Kiểm tra tên cố định

Trong `compose.yaml`, tìm:

~~~yaml
services:
  web:
    container_name: my-fixed-web
~~~

Nếu có và muốn scale lớn hơn 1, loại bỏ thuộc tính đó, kiểm tra `docker compose config` rồi thử lại. Không đổi thành `container_name: my-fixed-web-1`; nó vẫn là một tên cố định dùng cho mọi replica.

### 15.3. Kiểm tra host port mapping

~~~bash
docker compose -p scale-dynamic-ports ps
docker compose -p scale-dynamic-ports port --index 1 web 80
docker compose -p scale-dynamic-ports port --index 2 web 80
~~~

Nếu lỗi `port is already allocated`, tìm container/process nào đang dùng host port bằng `docker ps` và công cụ socket của hệ điều hành như `ss`/`lsof` trên Linux hoặc `Get-NetTCPConnection` trên Windows. **Không kill process khi chưa xác định chủ sở hữu**.

Nếu service không có `ports:`, `docker compose port` có thể không trả mapping; đây là **bình thường** cho backend chỉ phục vụ nội bộ, không phải container không lắng nghe cổng.

### 15.4. Kiểm tra DNS và network membership

Trong lab có `client`:

~~~bash
docker compose -p scale-lab exec -T client nslookup web
docker compose -p scale-lab exec -T client wget -qO- http://web:80/
docker network inspect scale-lab_default
~~~

Nếu không phân giải được `web`:

- Client có ở đúng Compose project/network không?
- Có nhầm tên `web` với tên Docker container sinh tự động không?
- `web` đã được start và có endpoints trên mạng này chưa?
- Có cấu hình `network_mode: host`, `network_mode: none`, network external hoặc cô lập frontend/backend không?

Nếu DNS trả IP nhưng HTTP refused, kiểm tra ứng dụng thực sự listen trên **container port** và trên interface phù hợp. Một service chỉ bind `127.0.0.1` bên trong container có thể không nhận request từ container khác qua bridge.

### 15.5. Kiểm tra khi các request chỉ vào một replica

Nếu thử nhiều lần `wget http://web/` mà chỉ thấy hostname của một instance:

1. Xác nhận có đủ replicas bằng `compose ps`.
2. Xác nhận DNS có nhiều endpoints trong network phù hợp.
3. Kiểm tra client cache DNS và HTTP keep-alive.
4. Kiểm tra reverse proxy chọn upstream thế nào, có refresh endpoint list không.
5. Dùng metrics theo replica tại proxy/app để đánh giá phân phối request thực tế.

Đừng ngầm coi `nslookup` có ba records tức ba HTTP requests kế tiếp sẽ **mỗi cái đi một replica khác nhau**. Load balancing phải được kiểm chứng theo đúng giao thức và client.

### 15.6. Khi startup chỉ một replica thất bại

Nguyên nhân thường thấy:

- Script startup cố tạo tài nguyên cố định, như một lock file hoặc một host port ngoài ý muốn.
- Migration/schema init chạy đồng thời không có lock.
- Mỗi replica cần một đường dẫn mount riêng nhưng cấu hình dùng chung.
- Per-replica memory overhead vượt giới hạn host.
- Application không hỗ trợ nhiều instances (license, single-instance lock).
- Khác biệt thứ tự khởi động/dependency readiness.

Quan sát:

~~~bash
docker compose -p scale-lab ps -a
docker compose -p scale-lab logs --tail 100 web
docker stats --no-stream
~~~

Với ứng dụng thật, thu thập `docker inspect` theo container ID, exit code, OOMKilled, health logs và application traces. Không dùng `--restart=always` như giải pháp che vòng crash loop.

## 16. Các ca vận hành thường gặp

### Ca 1 — Muốn ba web servers nhưng cùng port 8080

**Hiện trạng:**

~~~yaml
services:
  web:
    image: nginx:alpine
    ports:
      - "8080:80"
~~~

**Phân tích:** ba replicas cùng muốn host port 8080, nên không có cơ chế tự chia tải qua mapping này.

**Hướng xử lý:** bỏ `ports` khỏi service `web` và dùng một reverse proxy/edge service publish host 8080 hoặc 443 với chính sách backend discovery và health. Trong dev/test cũng có thể dùng host ports động và thu thập mapping.

### Ca 2 — Có container_name để tiện theo dõi logs

**Hiện trạng:**

~~~yaml
services:
  web:
    image: nginx:alpine
    container_name: app-web
~~~

**Phân tích:** muốn cố định tên của một container trong khi lại cần nhiều containers.

**Hướng xử lý:** bỏ `container_name`. Dùng `docker compose logs web`, `docker compose exec --index`, `docker compose ps` và labels để định danh. Tên service `web` đủ cho client discovery trên network.

### Ca 3 — Đã chạy ba replicas nhưng request phân bố không đều

**Hiện trạng:** `docker compose ps` cho thấy ba containers đều running nhưng client gửi gần như toàn bộ request vào một instance.

**Phân tích:** client có thể cache DNS/connection, proxy có upstream list stale, LB algorithm đặt trọng số khác nhau, hoặc một replica unhealthy và bị loại. `--scale` không điều khiển thuật toán chia tải.

**Hướng xử lý:** đo requests per replica, kiểm tra proxy health checks và DNS refresh, cấu hình load-balancing policy đúng mục tiêu, đảm bảo app đủ stateless/retry. Không tăng replicas thêm trước khi hiểu vì sao traffic chưa phân phối.

### Ca 4 — Tăng web replicas làm DB cạn connections

**Hiện trạng:** latency tăng khi tăng từ 2 lên 8 web containers.

**Phân tích:** mỗi web instance có connection pool riêng. Tổng DB connections và query concurrency tăng; database có thể đạt giới hạn mặc dù web CPU còn rảnh.

**Hướng xử lý:** đặt pool budget tổng, đo DB/lock/IO, dùng pooling/proxy phù hợp và giảm query cost. Tăng web replicas không khắc phục database bottleneck.

### Ca 5 — Scale xuống còn một instance gây logout

**Hiện trạng:** session lưu trong memory của các containers; một số người dùng mất phiên đăng nhập sau `--scale web=1`.

**Phân tích:** các instances bị loại bỏ mất in-memory sessions; routing cũ cũng có thể tiếp tục trỏ đến endpoints đã ngừng.

**Hướng xử lý:** shared session store hoặc chiến lược token/session phù hợp, graceful drain, health-aware routing và kế hoạch tương thích khi đổi số replicas.

### Ca 6 — Service worker xử lý cùng một job hai lần

**Hiện trạng:** `--scale worker=3`, mỗi worker cùng đọc một bảng pending tasks và không có lock/claim logic.

**Phân tích:** thêm replicas có thể tạo race condition, không phải Docker tự phân chia database rows cho từng worker.

**Hướng xử lý:** queue/claim transaction có atomicity, idempotency keys, ACK semantics, distributed lock khi cần, và retry có giới hạn. Xác nhận chính sách xử lý trùng trước khi scale.

### Ca 7 — Thay image rồi các replicas cùng mất dữ liệu cục bộ

**Hiện trạng:** một service ghi uploads vào container writable layer, sau `up -d --scale` hoặc recreate, file không còn ở replica được thay thế.

**Phân tích:** writable layer đi theo vòng đời **một container**, không phải theo service. Scale/recreate làm lộ sai lầm chọn nơi lưu dữ liệu.

**Hướng xử lý:** di chuyển uploads sang storage phù hợp, backup/restore và xác minh quyền/consistency; không mount một data directory database chia sẻ cho mọi replica mà chưa có thiết kế concurrency.

## 17. Bảo mật và quản trị cấu hình khi scale

Thêm replicas cũng có nghĩa thêm **các tiến trình có quyền truy cập network, secret và dữ liệu**. Nếu mỗi instance có cùng credential, phạm vi ảnh hưởng khi một instance bị xâm nhập có thể mở rộng; nhưng không phải vì thế mà dùng một container có mọi quyền.

### 17.1. Không publish dịch vụ nội bộ khi không cần

Một mô hình Compose cần tránh:

~~~yaml
services:
  api:
    image: example/api:1
    ports:
      - "9000:9000"

  database:
    image: postgres:17
    ports:
      - "5432:5432"
~~~

Đây là mẫu **để phân tích rủi ro**, không phải cấu hình triển khai an toàn: khi không nêu host IP, Docker thường publish trên nhiều host interfaces. Không cần publish database ra host chỉ để `api` cùng network truy cập database. Khi `api` được scale, fixed host port `9000` còn gây xung đột.

Hướng thay thế:

- Chỉ edge proxy/gateway publish cổng cho nguồn client cần thiết.
- `api` và database dùng user-defined network theo ranh giới trust.
- App gọi database bằng tên service và **container port**.
- Database có authentication, quyền tối thiểu, TLS khi phù hợp và backup.
- Không đưa debugger/admin port ra network ngoài chỉ vì nhiều replicas khiến debug khó hơn.

### 17.2. Secrets và identity theo service

Compose có thể cấp một secret cho từng service được phép, nhưng scale service đó thường tạo nhiều instances cùng có quyền truy cập secret của service. Đừng xem `--scale` như một cơ chế tạo credential riêng cho mỗi container.

Nếu yêu cầu identity/credential riêng từng instance, cần giải pháp cấp phát danh tính workload thích hợp. Không cố sửa bằng cách đưa số replica vào secret name qua một biến `INDEX` không tồn tại trong Compose interpolation.

Ngoài ra:

- Không bake API keys vào image qua Dockerfile `ARG`/`ENV`.
- Kiểm soát quyền Docker Engine API; quyền điều khiển daemon rất nhạy cảm.
- Không mount Docker socket vào web container chỉ để nó “biết mình là replica thứ mấy”.
- Gắn `secrets` và `env_file` đúng service; không sao chép mọi thông tin nhạy cảm cho mọi replica.
- Tránh in biến môi trường, tokens hoặc private paths trong logs/debug output.

### 17.3. Image và provenance phải đồng nhất

Các replicas của cùng một lần triển khai nên chạy **phiên bản image và cấu hình dự kiến**. Mutable tags như `latest` có thể trỏ đến bytes khác nhau qua thời gian; một rolling/recreate không kiểm soát có thể tạo fleet hỗn hợp.

Quy trình phát hành nên có:

1. Build image bằng Dockerfile/BuildKit được kiểm soát.
2. Kiểm tra dependencies, SBOM/scanning/signatures/provenance theo chính sách.
3. Chọn image digest/tag bất biến theo release khi thích hợp.
4. Deploy có health/smoke tests và đo metrics.
5. Kiểm tra **mọi replica** dùng image/config đúng.
6. Chuẩn bị rollback và migrations tương thích với phiên bản cũ/mới.

Healthcheck thành công không chứng minh image an toàn; ngược lại, một image được scan thành công chưa bảo đảm app có thể serve request sau khi scale.

### 17.4. Cấu hình network và storage nên được review cùng số replicas

Tăng replicas làm tăng endpoints có quyền kết nối tới dependencies. Nếu có network `backend` chứa DB, chỉ các services thực sự cần nên được gắn vào. Một container phụ trợ/debug không nên được thêm vào backend production chỉ để tiện chạy curl.

Với bind mounts hoặc named volumes, kiểm tra:

- Các writers có được chia sẻ tệp/directory không?
- Storage driver có hỗ trợ semantics concurrency không?
- File owner/UID/GID của mọi replicas có nhất quán không?
- Docker Desktop và remote Engine có đường dẫn host khác nhau không?
- Backup/restore có được thử nghiệm trước khi scale stateful service không?

**Không** tăng replica cho database chỉ bằng cách thêm `--scale db=3` rồi hy vọng Docker tự tạo replication.

## 18. Bài thực hành củng cố

### Bài A — Tăng, giảm và quan sát replicas

1. Dùng lab `compose-scale-lab` ở phần 5.
2. Xác minh file không có `container_name` và service `web` không có `ports`.
3. Chạy `docker compose -p scale-lab up -d --scale web=3`.
4. Đọc `docker compose ps`; ghi nhận số container thuộc service `web`.
5. Chạy `docker compose exec --index 1/2/3` đúng cú pháp từng lệnh để kiểm tra hostname; giải thích vì sao chúng khác nhau.
6. Từ `client` thử `nslookup web` và `wget http://web:80/`.
7. Scale từ 3 lên 5, rồi giảm về 2; ghi nhận thay đổi về container instances.
8. Dọn project và giải thích vì sao file trong writable layer của replica bị loại bỏ không phải dữ liệu bền.

**Câu hỏi:** vì sao một request HTTP không cần đi qua host port khi client ở cùng Compose network? Số replicas trong YAML hoặc CLI có bảo đảm mọi instance healthy không?

### Bài B — Tìm nguyên nhân cố định container_name

Với cấu hình:

~~~yaml
services:
  web:
    image: nginx:alpine
    container_name: company-web
~~~

1. Dự đoán khi chạy `docker compose up -d --scale web=4`.
2. Phân biệt lỗi này với `port is already allocated`.
3. Sửa để được bốn replicas mà không cần dùng `container_name`.
4. Nêu lệnh xem logs của riêng replica #2.
5. Nêu lệnh xem hostname của replica #3.
6. Giải thích vì sao dùng `container_name: company-web-${INDEX}` vẫn không tự tạo tên riêng theo replica.

### Bài C — Thử và sửa lỗi host port cố định

Giả sử service:

~~~yaml
services:
  web:
    image: nginx:alpine
    ports:
      - "127.0.0.1:18086:80"
~~~

1. Xác minh host port `18086` còn trống; chạy một replica.
2. Thử scale thành hai và ghi nhận thông báo lỗi thực tế.
3. Giải thích vì sao cả hai containers vẫn có thể cùng nghe container port 80.
4. Đề xuất phương án A: bỏ `ports` và dùng proxy publish host port duy nhất.
5. Đề xuất phương án B: cấp mỗi replica một host port động, dùng `docker compose port --index` để đọc.
6. Đánh giá nguy cơ khi bỏ ràng buộc `127.0.0.1` trong `ports`.
7. Giải thích vì sao `--network host` hoặc `--privileged` không phải cách sửa.

### Bài D — Phân biệt DNS discovery và HTTP load balancing

Trong lab có ba replicas:

1. Dùng `nslookup web` từ `client` để quan sát IP endpoints.
2. Gọi `wget http://web/` nhiều lần và ghi nhận hostname được trả về.
3. Nếu tất cả request vào cùng replica, hãy trình bày ít nhất **ba giả thuyết** ngoài việc “scale thất bại”.
4. Nêu cách dùng `docker compose ps` và `exec --index` để xác nhận số containers độc lập.
5. Đề xuất cách cấu hình một reverse proxy có **dynamic backend discovery** và health-aware routing.
6. Giải thích vì sao proxy không refresh DNS/IP có thể gây lỗi sau recreate.

**Tiêu chí:** không dùng kết quả của một lệnh `wget` duy nhất để tuyên bố thuật toán cân bằng tải hoạt động tốt.

### Bài E — Đánh giá workload stateless và stateful

Với một hệ thống có:

~~~text
web API -> database
       -> Redis session cache
       -> object storage uploads
worker  -> message queue
~~~

Hãy quyết định service nào có thể thử `--scale N` trực tiếp và service nào cần điều kiện bổ sung:

- Web API có thể scale khi sessions/uploads không nằm riêng trong writable layer.
- Worker cần queue semantics, idempotency và graceful shutdown.
- Database cần kiến trúc replication/leader election/backup; không scale bằng cách copy data directory.
- Redis/cache cần hiểu mô hình replication/persistence và sự tồn tại của shared state.
- Migrations/cron cần điều phối một lần hoặc có distributed lock theo thiết kế.

Trình bày cách chọn giới hạn connections, số jobs đồng thời và nguồn tài nguyên host theo số replicas.

### Bài F — Thực hiện quy trình xử lý sự cố

Một người vận hành chạy:

~~~bash
docker compose up -d --scale api=4
~~~

nhưng kết quả:

~~~text
container api-1 running
container api-2 running
container api-3 exited
container api-4 created
~~~

Đây là **minh họa trạng thái**, không phải output nguyên văn của một phiên bản CLI. Nêu thứ tự điều tra:

1. `docker compose config` xem image, ports, container_name, mounts, network.
2. `docker compose ps -a` xác minh trạng thái thật.
3. `docker compose logs api` và logs riêng replica nếu cần.
4. `docker inspect` xem exit code, OOMKilled, health.
5. Kiểm tra host port và storage paths có trùng hay không.
6. Từ client cùng network thử DNS và ứng dụng, không nhầm service name với container name.
7. Đề xuất rollback/scale down nếu lỗi xảy ra ở production.

Đừng khẳng định đã đạt bốn replicas chỉ vì `up` trả quyền điều khiển terminal.

### Bài G — Thiết kế vận hành an toàn

Giả sử mong muốn ba web replicas trên một Docker host, public HTTPS cho người dùng và database chỉ được API truy cập nội bộ. Hãy vẽ sơ đồ thành phần và trả lời:

- Service nào publish port 443? Có cần publish `web` và `db` lên host không?
- Backend DNS/service discovery được sử dụng thế nào?
- Proxy có health-based endpoint selection và refresh IP không?
- Sessions, uploads và DB connection pools được xử lý thế nào?
- Khi scale down từ 3 xuống 1, cần graceful drain ra sao?
- Khi Docker host chết, hệ thống còn hoạt động không? Nếu không, cần gì để đạt HA?
- Credentials của các replicas được cấp từ đâu? Docker socket có được mount cho web không?

## 19. Checklist review trước và sau khi scale

| Hạng mục | Câu hỏi cần trả lời | Bằng chứng |
| --- | --- | --- |
| Service | Service name đúng, thuộc project nào? | `docker compose config`, `-p` |
| Replica count | Muốn N, hiện có bao nhiêu container running? | `docker compose ps -a` |
| container_name | Có khai báo tên container cố định? | Compose config |
| Host ports | Có cố publish cùng host port từ nhiều replicas? | `ports:`, `compose port`, `docker ps` |
| Internal ports | App có listen đúng cổng/interface? | Logs, request từ container cùng network |
| DNS | Tên service resolve được trên network? | `nslookup`, network inspect |
| Load balancer | Có tự phát hiện endpoints mới/loại instance lỗi? | Proxy config, request metrics |
| Readiness | Instance mới đã có thể serve request? | Healthcheck, smoke test |
| Data | Writable layer/session có bị phụ thuộc replica cụ thể? | Storage design, tests |
| Shared volumes | Có nguy cơ nhiều writers trên cùng data directory? | Volume config, filesystem semantics |
| One-time tasks | Migration, cron, mail jobs có chạy lặp N lần? | Startup logic, distributed locks |
| Resources | Host/DB/queue có headroom sau nhân N lần? | CPU/RAM, pools, DB metrics |
| Graceful drain | Scale down có xử lý SIGTERM và active requests? | Shutdown test, proxy policies |
| Security | Có mở thêm host ports/credentials quá rộng? | Port/network/secrets review |
| Deploy consistency | Image digests/config có thống nhất ở replicas? | Inspect, release manifest |
| Recovery | Có rollback, backup/restore, multi-host HA nếu cần? | Runbook và drill |

### Quy trình ra quyết định nhanh

~~~mermaid
flowchart TD
    A["Muốn scale SERVICE=N"] --> B{"Service hỗ trợ nhiều instances?"}
    B -->|Không hoặc chưa rõ| C["Kiểm tra stateful/session/cron/lock"]
    B -->|Có| D{"Có container_name?"}
    D -->|Có| E["Bỏ container_name"]
    D -->|Không| F{"Có fixed host port?"}
    F -->|Có| G["Chuyển sang proxy hoặc dynamic ports"]
    F -->|Không| H["Xác nhận network/DNS, readiness và state"]
    E --> F
    G --> H
    H --> I{"Host và dependency đủ tài nguyên?"}
    I -->|Không| J["Giảm mức scale hoặc nâng/thiết kế capacity"]
    I -->|Có| K["compose up -d --scale SERVICE=N"]
    K --> L["ps, logs, health, client smoke test"]
    L --> M{"Đạt yêu cầu hiệu năng và an toàn?"}
    M -->|Không| N["Điều tra, rollback/drain"]
    M -->|Có| O["Theo dõi metrics và ghi nhận kết quả"]
~~~

## 20. Tóm tắt và ghi nhớ

| Khẳng định | Đúng hay sai? | Lý do |
| --- | --- | --- |
| `--scale web=3` chạy ba containers cùng service | **Đúng** khi Compose/Engine tạo được đủ instances | Mỗi container có lifecycle riêng |
| Ba containers cùng nghe container port 80 gây trùng port | **Sai** với network namespaces độc lập | Container port không phải host binding |
| Có `container_name` vẫn scale lên ba được | **Sai** | Compose không scale service có tên container cố định vượt 1 |
| `ports: ["8080:80"]` cho ba replicas cùng host thì Docker tự LB | **Sai** | Các replicas tranh chấp cùng host port |
| `ports: ["80"]` chỉ khai báo cổng nội bộ | **Sai** | Đây là published host port được cấp động |
| Bỏ `ports` thì containers cùng network không kết nối được | **Sai** | Dùng service DNS và container port |
| DNS tên service có nhiều IP nghĩa HTTP chắc chắn chia đều | **Sai** | DNS, TCP connection reuse và proxy policies khác nhau |
| Tăng replica cũng nhân tài nguyên/pools và tác vụ startup | **Đúng** | Cần capacity và concurrency review |
| Scale database có nghĩa Docker tự thiết lập replication | **Sai** | Cần DB architecture riêng |
| Ba replicas trên một host đã đạt HA khi host chết | **Sai** | Tất cả phụ thuộc một host/Engine |

**Kết luận:** `docker compose up -d --scale web=3` là công cụ hữu ích để tăng số container cho một service có thể nhân bản. Muốn dùng đúng, phải **bỏ `container_name`**, tránh **fixed host ports trên nhiều replicas**, dùng **service DNS + proxy phù hợp**, và kiểm tra **readiness, traffic, dữ liệu, tài nguyên và bảo mật**. Scale đúng không dừng ở việc lệnh thành công; nó kết thúc khi người dùng nhận dịch vụ ổn định và hệ thống vẫn quản lý được vòng đời từng replica.

### Tài liệu tham khảo

- [Docker CLI: docker compose up, tùy chọn --scale](https://docs.docker.com/reference/cli/docker/compose/up/)
- [Docker CLI: docker compose scale](https://docs.docker.com/reference/cli/docker/compose/scale/)
- [Docker CLI: docker compose exec, tùy chọn --index](https://docs.docker.com/reference/cli/docker/compose/exec/)
- [Docker CLI: docker compose logs, tùy chọn --index](https://docs.docker.com/reference/cli/docker/compose/logs/)
- [Docker CLI: docker compose port](https://docs.docker.com/reference/cli/docker/compose/port/)
- [Docker CLI: docker compose ps](https://docs.docker.com/reference/cli/docker/compose/ps/)
- [Docker Compose: Networking and service discovery](https://docs.docker.com/compose/how-tos/networking/)
- [Compose file: services, container_name, scale, ports](https://docs.docker.com/reference/compose-file/services/)
- [Compose Deploy Specification: replicas and resources](https://docs.docker.com/reference/compose-file/deploy/)
- [Docker Engine: Bridge network driver](https://docs.docker.com/engine/network/drivers/bridge/)
- [Docker: Publish container ports](https://docs.docker.com/get-started/docker-concepts/running-containers/publishing-ports/)
- [Docker: Volumes and persistence](https://docs.docker.com/engine/storage/volumes/)
- [Dockerfile reference](https://docs.docker.com/reference/dockerfile/)
- [Docker: BuildKit build secrets](https://docs.docker.com/build/building/secrets/)




