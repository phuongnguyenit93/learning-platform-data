# Phân biệt mạng máy chủ, mạng container và địa chỉ localhost

Bạn mở được Prometheus ở `http://localhost:9090` trên laptop, nhưng trong trang **Status → Targets**, một target `localhost:9100` lại báo **DOWN**. Trong khi đó, exporter trên chính laptop vẫn trả về metrics khi chạy `curl http://localhost:9100/metrics`. Cấu hình có sai không? Có thể **không sai cổng**, mà sai **ngữ cảnh mạng**: trình duyệt đang chạy trên máy chủ, còn Prometheus chạy trong một container riêng.

Trong chương **Cài đặt** của module **OBSERVABILITY_METRICS_PROMETHEUS**, bài này giúp xác định địa chỉ dùng cho scrape tùy vị trí triển khai Prometheus, exporter và ứng dụng. Đây là nền tảng của việc vận hành thu thập time series, service discovery, relabeling, kiểm tra `up`, cấu hình recording/alerting rules, lưu TSDB và kết nối Grafana. Không hiểu đúng mạng sẽ khiến những truy vấn PromQL chính xác vẫn nhận dữ liệu rỗng, vì **Prometheus chưa thu thập được mẫu nào**.

Sau bài học, bạn có thể:

- Giải thích vì sao `localhost` hoặc `127.0.0.1` chỉ đến **môi trường mạng của tiến trình gọi**, không tự động chỉ đến máy tính của người dùng.
- Phân biệt **host network**, **container bridge network**, **cổng nội bộ** và **cổng được publish**.
- Viết đúng target scrape khi Prometheus chạy **trên host**, **trong Docker Compose**, hoặc cần truy cập **exporter trên host từ container**.
- Chẩn đoán lỗi DNS, connection refused, timeout, HTTP status, đường dẫn `/metrics` và lỗi cấu hình bằng một quy trình có thể lặp lại.
- Hạn chế phơi bày cổng không cần thiết và chọn kiến trúc mạng phù hợp khi triển khai thật.

## 1. Quy tắc số một: địa chỉ được hiểu từ nơi phát ra kết nối

Trong mô hình pull, **Prometheus Server chủ động gửi HTTP request đến target**. Khi cấu hình:

~~~yaml
scrape_configs:
  - job_name: example
    static_configs:
      - targets: ["localhost:9100"]
~~~

Prometheus hiểu rằng: “Từ **môi trường mạng mà tiến trình Prometheus đang chạy**, hãy kết nối tới cổng TCP 9100 của loopback.” Cấu hình không nói “máy của người đang mở dashboard”.

Các khái niệm cốt lõi:

| Thuật ngữ | Nghĩa vận hành | Ví dụ |
|---|---|---|
| **Host / máy chủ** | Hệ điều hành chạy Docker Engine hoặc ứng dụng trực tiếp; với Docker Desktop, đường mạng còn đi qua lớp máy ảo/backend | Laptop Windows/macOS, Linux VM |
| **Container** | Tiến trình được cách ly; với chế độ bridge thông thường, nó ở một network namespace riêng | Container `prometheus`, container `exporter` |
| **Network namespace** | Phạm vi riêng của giao diện mạng, IP, tuyến đường và loopback | Mỗi container bridge có `lo` của chính mình |
| **`localhost`** | Tên được phân giải về địa chỉ loopback của **bên gọi** | `127.0.0.1` (IPv4), `::1` (IPv6) |
| **Container port** | Cổng mà ứng dụng lắng nghe **bên trong** container | `9090` của Prometheus |
| **Host port** | Cổng trên host được Docker chuyển tiếp đến một container port khi publish | `19090:9090` |
| **Service name** | Tên DNS nội bộ của dịch vụ trong mạng Docker Compose | `blackbox:9115` |
| **Scrape target** | Địa chỉ endpoint mà chính Prometheus phải kết nối để lấy mẫu | `api:8080`, `node-a:9100` |

Một máy có thể đồng thời có nhiều loopback: loopback của host, loopback container A, loopback container B và loopback bên trong một máy ảo. Chúng đều thường hiển thị là `127.0.0.1`, **nhưng không phải cùng đích**.

### Minh họa luồng kết nối

~~~mermaid
flowchart LR
    B["Trình duyệt trên host"] -->|"localhost:9090<br/>cổng publish"| H["Docker host / port mapping"]
    H -->|"9090"| P["Container Prometheus<br/>127.0.0.1 = chính Prometheus"]
    P -->|"blackbox:9115<br/>mạng Compose"| E["Container blackbox exporter<br/>127.0.0.1 = chính exporter"]
    P -.->|"localhost:9115 ❌<br/>quay lại chính Prometheus"| P
~~~

Trong sơ đồ:

- **Trình duyệt host → `localhost:9090`** có thể hoạt động vì container Prometheus đã **publish cổng 9090 ra host**.
- **Prometheus container → `blackbox:9115`** hoạt động khi hai service cùng một mạng Compose và exporter lắng nghe cổng 9115.
- **Prometheus container → `localhost:9115`** thường thất bại vì chỉ tìm cổng 9115 **trong container Prometheus**, chứ không sang exporter.

## 2. Bảng lựa chọn địa chỉ theo vị trí Prometheus và exporter

Giả sử exporter phục vụ HTTP `/metrics` trên **cổng nội bộ 9100**. Địa chỉ có thể khác tùy topology:

| Prometheus chạy ở đâu? | Exporter chạy ở đâu? | Target thường dùng | Điều kiện |
|---|---|---|---|
| Tiến trình trực tiếp trên host A | Tiến trình trên cùng host A | `localhost:9100` | Exporter lắng nghe loopback hoặc địa chỉ phù hợp trên host |
| Container `prometheus` ở Compose | Container `node-exporter` cùng mạng Compose | `node-exporter:9100` | DNS service name và cổng trong container |
| Host A | Container exporter trên host A | `localhost:19100` | Đã publish `127.0.0.1:19100:9100` |
| Container Prometheus | Tiến trình exporter trên host | `host.docker.internal:9100` | Docker Desktop hoặc cấu hình host-gateway phù hợp; dịch vụ host phải truy cập được |
| Host A | Exporter trên host B | `10.0.2.30:9100` hoặc DNS nội bộ | Mạng, firewall, listener và route cho phép |
| Container Prometheus trên host A | Container exporter ở **mạng Docker khác** | Tên/IP được định tuyến qua mạng dùng chung | Hai container phải có đường kết nối; service DNS chỉ dùng được trong mạng thích hợp |
| Container dùng `network_mode: host` trên Linux | Exporter chạy trực tiếp trên cùng Linux host | `localhost:9100` | Container chia sẻ network namespace với host; không áp dụng quy tắc bridge thông thường |

Đây là các **mẫu kiến trúc**, không phải cam kết mọi địa chỉ đều hoạt động trong mọi Docker Engine, hệ điều hành hoặc cấu hình bảo mật. Hãy kiểm tra đường đi mạng thực tế từ **Prometheus**.

## 3. Ba địa chỉ trông quen nhưng dễ bị dùng sai

### `localhost`, `127.0.0.1` và `::1`

Hai tên đầu thường dẫn đến loopback IPv4; `::1` là loopback IPv6. Chúng chỉ phục vụ các tiến trình trong cùng phạm vi mạng. DNS `localhost` có thể phân giải cả IPv4 và IPv6; nếu một ứng dụng chỉ bind IPv4 mà phía gọi ưu tiên IPv6, có thể cần kiểm tra cách phân giải và listener.

Nếu Prometheus chạy trong Docker Compose, cấu hình self-scrape đúng là:

~~~yaml
scrape_configs:
  - job_name: prometheus
    static_configs:
      - targets: ["localhost:9090"]
~~~

**Self-scrape** đúng vì chính Prometheus cũng phục vụ `/metrics` trong cùng container và cùng namespace với tiến trình scraper. Tuy nhiên, đổi target này thành một exporter container khác mà vẫn để `localhost` sẽ sai.

### `0.0.0.0`: địa chỉ bind, không phải tên đích target

`0.0.0.0:9100` trong cấu hình **listen/bind** có nghĩa là dịch vụ chấp nhận kết nối trên các giao diện IPv4 phù hợp của chính môi trường đó. Nó không có nghĩa “địa chỉ IP thực của host” và **không phải lựa chọn đáng tin để điền vào `targets`**.

Ví dụ phân biệt:

~~~text
Exporter listen: 0.0.0.0:9100
Prometheus scrape: node-exporter:9100       # Cùng mạng Compose
Prometheus scrape: 10.0.2.30:9100          # Một host từ xa
~~~

Bind mọi giao diện có thể làm dịch vụ bị truy cập từ nhiều nguồn hơn dự kiến. Không tự chuyển một exporter từ `127.0.0.1` sang `0.0.0.0` trên production mà chưa có firewall, giới hạn mạng và xác thực phù hợp.

### Tên service Compose: ổn định hơn địa chỉ IP container

Trong mạng Compose mặc định, một service tên `blackbox` thường được truy cập bằng `blackbox:9115`. Khi Docker tái tạo container, IP nội bộ có thể thay đổi nhưng tên service vẫn ổn định. Không cấu hình target scrape bằng IP bridge tạm như `172.18.0.5:9115` trừ khi bạn thực sự có cơ chế quản lý địa chỉ đó.

Tên `blackbox` được phân giải bởi DNS của mạng Docker **ở trong container cùng mạng**. Host máy tính thông thường **không tự phân giải** được tên DNS nội bộ ấy; `curl http://blackbox:9115` trên host có thể thất bại dù Prometheus trong Compose scrape bình thường.

## 4. Cổng nội bộ, `ports`, `expose` và đường đi của request

Xét Docker Compose:

~~~yaml
services:
  prometheus:
    image: prom/prometheus:latest
    ports:
      - "127.0.0.1:19090:9090"
~~~

Cú pháp <code>HOST_IP:HOST_PORT:CONTAINER_PORT</code> ở ví dụ là:

| Thành phần | Giá trị | Ý nghĩa |
|---|---|---|
| Host IP | `127.0.0.1` | Chỉ publish trên loopback host (trong cấu hình hỗ trợ) |
| Host port | `19090` | Cổng trình duyệt/công cụ trên host kết nối |
| Container port | `9090` | Cổng Prometheus thực sự lắng nghe bên trong container |

Vì vậy, trên host mở **`http://localhost:19090`** chứ không phải `localhost:9090`. Nhưng Prometheus **bên trong container** vẫn tự scrape qua **`localhost:9090`**. Không thay self-scrape thành `localhost:19090`: đó là cổng do host publish, không phải cổng nội bộ của Prometheus.

**`ports` và `expose` khác nhau:**

- `ports`: cấu hình Docker **publish** cổng container ra host, có thể đặt địa chỉ bind để hạn chế phạm vi.
- `expose`: khai báo cổng dịch vụ dùng nội bộ, **không publish cổng ra host**.
- Các container trên cùng user-defined network **có thể kết nối tới cổng mà ứng dụng đang lắng nghe** kể cả khi Compose không khai báo `expose` hay `ports`. `expose` không phải firewall và không tự tạo listener.

Nếu cần Prometheus đọc một exporter container trên cùng mạng, thông thường **không cần publish cổng exporter ra host**. Chỉ cần exporter lắng nghe đúng giao diện mạng container, ví dụ `0.0.0.0:9115`, và Prometheus scrape `blackbox:9115`.

Nếu khai báo `ports: ["9090:9090"]` mà không chỉ định host IP, Docker thường publish trên **tất cả giao diện host**. Với Prometheus UI hoặc exporter chứa thông tin vận hành, điều đó có thể làm tăng diện tấn công. Trong lab trên máy cá nhân có thể dùng `127.0.0.1:9090:9090`; với môi trường dùng chung nên đặt reverse proxy, TLS, xác thực và chính sách mạng phù hợp.

## 5. Lab Docker Compose: Prometheus scrape chính nó và exporter container

Ví dụ dưới đây dùng hai service: Prometheus và **blackbox exporter**. Ta scrape endpoint `/metrics` của chính exporter để minh họa khả năng kết nối; **chưa cấu hình phép probe** tới website khác.

**Cấu trúc thư mục lab:**

~~~text
prometheus-network-lab/
├── compose.yaml
└── prometheus.yml
~~~

### 5.1. File `compose.yaml`

~~~yaml
services:
  prometheus:
    image: prom/prometheus:latest
    volumes:
      - ./prometheus.yml:/etc/prometheus/prometheus.yml:ro
      - prometheus_data:/prometheus
    ports:
      - "127.0.0.1:9090:9090"
    restart: unless-stopped

  blackbox:
    image: prom/blackbox-exporter:latest
    restart: unless-stopped

volumes:
  prometheus_data:
~~~

Với Compose mặc định, cả hai service được đặt vào **mạng bridge riêng của project**, có DNS nội bộ theo service name. Service `blackbox` **không cần `ports`**, vì chỉ Prometheus trong cùng mạng truy cập.

Trong lab dùng tag `:latest` để đơn giản hóa cú pháp. Với production, nên **pin phiên bản hoặc digest image đã kiểm thử**, theo dõi thay đổi cấu hình khi nâng cấp, đồng thời quản lý backup/retention của volume TSDB.

### 5.2. File `prometheus.yml`

~~~yaml
global:
  scrape_interval: 15s
  evaluation_interval: 15s

scrape_configs:
  - job_name: prometheus
    static_configs:
      - targets: ["localhost:9090"]

  - job_name: blackbox-exporter
    static_configs:
      - targets: ["blackbox:9115"]
~~~

Tại sao hai target trên khác nhau?

- `localhost:9090` đi tới **chính tiến trình Prometheus trong container hiện tại**.
- `blackbox:9115` đi tới **container blackbox** qua DNS của mạng Compose và cổng mà exporter lắng nghe.

### 5.3. Chạy và kiểm tra

Trong thư mục chứa hai file:

~~~bash
docker compose config
docker compose up -d
docker compose ps
docker compose logs --tail=50 prometheus
~~~

Trên host, mở `http://localhost:9090/targets` để xem trạng thái target, hoặc mở giao diện Prometheus và chọn **Status → Targets**. Khi hai container chạy, cùng mạng và dịch vụ đã sẵn sàng, dự kiến:

~~~promql
up{job="prometheus"}
up{job="blackbox-exporter"}
~~~

Cả hai sẽ có giá trị **1** nếu những lần scrape gần nhất thành công. Thời điểm ngay khi khởi động, exporter có thể chưa sẵn sàng; cần xem trạng thái và thông báo lỗi cụ thể trước khi kết luận. `up=1` của blackbox exporter ở ví dụ chỉ xác nhận **endpoint /metrics của exporter được scrape**, không chứng minh rằng một HTTP probe tới website bất kỳ thành công; probe blackbox riêng có metric `probe_success` khi được cấu hình.

**Bảng dự đoán đường đi trong lab:**

| Lệnh/địa chỉ | Chạy từ đâu? | Kết quả dự kiến |
|---|---|---|
| Trình duyệt `http://localhost:9090` | Host | Vào UI Prometheus nhờ publish `9090:9090` trên loopback |
| Target `localhost:9090` | Container Prometheus | Self-scrape thành công |
| Target `blackbox:9115` | Container Prometheus | Scrape blackbox exporter qua mạng Compose |
| Target `localhost:9115` | Container Prometheus | Sai đích: tìm cổng 9115 trong chính container Prometheus |
| `http://localhost:9115/metrics` | Host | Thường không truy cập được vì blackbox **chưa publish** cổng 9115 |
| `http://blackbox:9115/metrics` | Host | Tên DNS Compose không mặc định có trên host |

Khi lab hoàn tất, có thể chạy `docker compose down` để dừng container và mạng. Không thêm `-v` nếu còn muốn giữ volume Prometheus; `docker compose down -v` sẽ xóa cả named volume được Compose quản lý và làm mất dữ liệu TSDB của lab.

## 6. Trường hợp A: Prometheus chạy trên host, exporter chạy trong Docker

Giả sử Prometheus được cài bằng binary trực tiếp trên host, còn exporter chạy trong container, lắng nghe cổng 9115. Vì Prometheus không nằm trong mạng Compose, tên `blackbox` thường không có trong DNS host. Giải pháp phổ biến cho lab là **publish cổng exporter**:

~~~yaml
services:
  blackbox:
    image: prom/blackbox-exporter:latest
    ports:
      - "127.0.0.1:19115:9115"
~~~

Khi đó, Prometheus chạy trên cùng host có thể dùng:

~~~yaml
scrape_configs:
  - job_name: local-blackbox
    static_configs:
      - targets: ["localhost:19115"]
~~~

Chú ý **19115 là cổng host**, còn **9115 là cổng container**. Một Prometheus chạy trên máy chủ khác **không** thể dùng `localhost:19115` để gọi vào host này: `localhost` của nó là máy chủ khác. Muốn scrape xuyên máy, cần địa chỉ mạng mà máy Prometheus truy cập được, cùng policy cổng và firewall thích hợp.

Trên một số môi trường Linux, host có thể truy cập trực tiếp IP bridge của container, nhưng IP đó dễ thay đổi và Docker Desktop có topology khác. Vì vậy hãy ưu tiên publish có kiểm soát hoặc một mạng/service discovery được quản lý, không đưa địa chỉ bridge tạm vào cấu hình production.

## 7. Trường hợp B: Prometheus container cần scrape exporter chạy trên host

Đây là tình huống gây nhầm phổ biến nhất:

~~~text
Trên HOST:      curl http://localhost:9100/metrics   -> thành công
Trong Prometheus container: target localhost:9100    -> UP = 0
~~~

Hai dòng có thể đúng đồng thời. Lý do: ở dòng thứ hai `localhost` trỏ về **container Prometheus** chứ không phải máy chủ.

### 7.1. Docker Desktop (Windows/macOS) và tên host nội bộ

Docker Desktop cung cấp tên DNS đặc biệt `host.docker.internal` để container kết nối tới **dịch vụ chạy trên host**. Thay target bằng:

~~~yaml
scrape_configs:
  - job_name: host-exporter
    static_configs:
      - targets: ["host.docker.internal:9100"]
~~~

Để hoạt động, tiến trình trên host phải thực sự lắng nghe ở cổng 9100 và **có thể được kết nối qua đường mạng container → host**. Nếu dịch vụ chỉ bind loopback host (`127.0.0.1)), tùy hệ điều hành và backend mạng, truy cập bằng địa chỉ host-gateway có thể không hoạt động. Hãy kiểm tra listener thực tế, cấu hình firewall và giới hạn giao diện; **không mặc định mở `0.0.0.0` khi chưa đánh giá bảo mật**.

`host.docker.internal` trong ngữ cảnh này là **tên chỉ host từ container**, không phải tên một container khác, không đồng nghĩa với `localhost`, và không được xem là DNS công cộng.

### 7.2. Docker Engine trên Linux và `host-gateway`

Trên Linux Docker Engine, tên `host.docker.internal` có thể **không được cấu hình mặc định**. Nếu cần, ánh xạ với special value `host-gateway`:

~~~yaml
services:
  prometheus:
    image: prom/prometheus:latest
    extra_hosts:
      - "host.docker.internal:host-gateway"
    volumes:
      - ./prometheus.yml:/etc/prometheus/prometheus.yml:ro
    ports:
      - "127.0.0.1:9090:9090"
~~~

File `prometheus.yml` có thể giữ target `host.docker.internal:9100`. `extra_hosts` giúp phân giải tên tới IP gateway phù hợp của Docker, **không tự cấu hình exporter lắng nghe, mở firewall hoặc chuyển tiếp cổng**. Hãy bảo đảm phiên bản Docker Engine hỗ trợ `host-gateway`, và kiểm tra đường kết nối từ container trong mạng thực tế.

### 7.3. Khi nào nên chuyển exporter vào cùng Compose?

Nếu exporter vốn phục vụ một dịch vụ container cùng project, cách ổn định nhất thường là **đặt exporter và Prometheus cùng mạng Compose rồi scrape bằng service name**, thay vì đi vòng qua host port và `host.docker.internal`. Đường đi ngắn hơn, không cần publish cổng chỉ để scrape, ít phụ thuộc nền tảng hơn.

Ngược lại, nếu exporter thực sự quan sát **máy host** (ví dụ exporter hệ điều hành), hãy cân nhắc mô hình cài exporter native trên host hoặc cấu hình container có quyền/truy cập tài nguyên host cần thiết. Việc container scrape được exporter **không chứng minh exporter đang đo tài nguyên host**, vì namespace tài nguyên có thể bị cô lập.

## 8. Container ở hai mạng khác nhau: vì sao tên service không tìm thấy?

Mạng Compose mặc định thuộc về một project. Hai project riêng thường có hai bridge network khác nhau; tên service của project A không mặc nhiên phân giải được từ container ở project B.

Ví dụ:

~~~text
network monitoring_default:  prometheus
network application_default: app, exporter

Prometheus -> exporter:9100    # chưa có đường mạng chung, dễ thất bại
~~~

Các cách xử lý có chủ đích:

1. Cho Prometheus và exporter tham gia **một user-defined network dùng chung** mà các project khai báo là external (được quản lý như một tài nguyên hạ tầng).
2. Dùng một điểm truy cập nội bộ đã publish và định tuyến được với policy phù hợp.
3. Trong môi trường orchestration lớn hơn, dùng **service discovery** hoặc dịch vụ mạng nội bộ ổn định thay vì tên container/địa chỉ IP tạm.

Không gắn mọi container vào cùng một bridge chỉ để giải quyết lỗi DNS; điều đó có thể làm mất phân vùng an toàn giữa hệ thống. Mục tiêu là **kết nối đúng các thành phần cần trao đổi**.

Nếu hai container đã ở cùng mạng nhưng vẫn không kết nối, kiểm tra exporter có bind `127.0.0.1` **bên trong chính container exporter** không. Một server chỉ listen loopback container có thể phục vụ request từ cùng container, nhưng **không nhận kết nối qua IP mạng container** của Prometheus.

## 9. `network_mode: host` và ngoại lệ của quy tắc localhost

Ở chế độ bridge thông thường, container có network namespace riêng. Với **host networking trên Linux**, container chia sẻ namespace mạng của host. Khi đó, `localhost` trong container có thể chỉ đến các dịch vụ đang lắng nghe loopback trên host, vì không còn ranh giới mạng bridge như trước.

~~~yaml
services:
  prometheus:
    image: prom/prometheus:latest
    network_mode: host
    volumes:
      - ./prometheus.yml:/etc/prometheus/prometheus.yml:ro
~~~

Lưu ý quan trọng:

- Không khai báo `ports` khi dùng `network_mode: host`; cơ chế publish port không áp dụng và Compose có thể báo cấu hình không hợp lệ.
- DNS service name của bridge Compose không còn hoạt động giống chế độ mặc định. Chuyển sang host mode **có thể sửa một target localhost nhưng làm hỏng các target dựa vào service name**.
- Host networking tăng mức tiếp xúc với hệ thống mạng của host; chỉ dùng khi có yêu cầu cụ thể, không coi đây là cách chữa chung cho mọi lỗi scrape.
- Docker Desktop có hỗ trợ host networking trong một số phiên bản/chế độ cấu hình, nhưng khả năng và giới hạn khác Linux host networking. Hãy đối chiếu phiên bản Docker Desktop và cấu hình hiện tại trước khi áp dụng; không mặc định các hệ điều hành hoạt động giống nhau.

## 10. Kubernetes: điểm khác quan trọng của loopback

Docker Compose không phải mô hình duy nhất. Trong Kubernetes, **các container cùng một Pod chia sẻ network namespace**, nên có thể kết nối tới nhau bằng `localhost:<port>` nếu container bên kia lắng nghe đúng cổng và cùng Pod. Tuy nhiên:

- Hai container ở **hai Pod khác nhau** có loopback riêng; `localhost` không đi tới Pod khác.
- Để truy cập một ứng dụng khác Pod, dùng Pod IP (không ổn định) hoặc thông thường dùng **Kubernetes Service DNS** và cổng Service được thiết kế.
- Một Prometheus chạy trong Pod không thể mặc định scrape exporter trên **node host** qua `localhost`; trường hợp `hostNetwork` hoặc kết nối tới node phải được thiết kế rõ ràng.

Ví dụ nếu Prometheus và application ở hai Pod khác nhau trong namespace `observability`, địa chỉ có thể có dạng `api.observability.svc.cluster.local:8080` khi Service `api` tồn tại và expose đúng cổng. Tên này được hiểu trong mạng/DNS Kubernetes, **không phải một DNS mặc định trên laptop**.

Quy tắc nhất quán trong cả Docker lẫn Kubernetes vẫn là: **xác định network namespace và DNS của bên phát request trước khi chọn target**.

## 11. Xác định lỗi scrape theo từng tầng

Khi Prometheus không lấy được metrics, tránh sửa ngay PromQL hoặc tăng `scrape_interval`. Hãy kiểm tra từ mạng đến ứng dụng:

~~~mermaid
flowchart TD
    A["Target DOWN hoặc No data"] --> B{"Target có trong<br/>Status → Targets?"}
    B -->|"Không"| C["Kiểm tra static_configs,<br/>discovery, relabeling"]
    B -->|"Có"| D{"Hostname phân giải<br/>từ Prometheus?"}
    D -->|"Không"| E["Kiểm tra DNS, mạng Compose,<br/>service name"]
    D -->|"Có"| F{"TCP tới đúng port<br/>có kết nối?"}
    F -->|"Không"| G["Kiểm tra listener, bind,<br/>publish, firewall, routes"]
    F -->|"Có"| H{"HTTP /metrics và<br/>payload hợp lệ?"}
    H -->|"Không"| I["Kiểm tra path, scheme,<br/>TLS, auth, response"]
    H -->|"Có"| J["Xem lỗi scrape cụ thể,<br/>labels, metric relabeling"]
~~~

### 11.1. Bắt đầu từ Prometheus UI và PromQL

Tại **Status → Targets** (hoặc đường dẫn `/targets`), quan sát:

- **Endpoint:** hostname, cổng, scheme và metrics path mà Prometheus thực sự sử dụng.
- **State:** target đang UP hay DOWN.
- **Last scrape / Last error:** thời điểm lần cuối và thông báo chính xác.
- **Labels:** các nhãn sau relabeling để biết có chọn nhầm job, instance hoặc environment không.

Trong expression browser:

~~~promql
# Target vẫn được cấu hình nhưng scrape gần nhất thất bại.
up{job="blackbox-exporter"} == 0

# Scrape thành công.
up{job="blackbox-exporter"} == 1

# Không có bất kỳ up series hiện hành nào của job (job chưa có target,
# target bị loại khỏi discovery hoặc series up đã stale).
absent(up{job="blackbox-exporter"})

# Thời gian thực hiện scrape, đơn vị giây.
scrape_duration_seconds{job="blackbox-exporter"}

# Số mẫu đọc được trước metric relabeling.
scrape_samples_scraped{job="blackbox-exporter"}
~~~

**`up=0` không phải `up` vắng mặt.** Khi target vẫn thuộc tập scrape nhưng HTTP/DNS/TCP/scrape không thành công, Prometheus thường ghi `up=0`. Khi target bị loại khỏi discovery hoặc chưa bao giờ được cấu hình, `up` có thể **không tồn tại**. Một dashboard “No data” chưa đủ để kết luận mạng lỗi; cũng có thể query lọc sai nhãn, rule không trả về series hoặc metric bị lọc trước ingestion.

### 11.2. Đọc thông báo lỗi theo nhóm

| Dấu hiệu tại target | Nguyên nhân thường gặp | Hướng kiểm tra |
|---|---|---|
| `lookup blackbox ... no such host` | DNS service name không có trong namespace/mạng hiện tại | Hai service có chung mạng không? Có đúng tên service? |
| `connect: connection refused` | IP đến được nhưng không có listener tại cổng, hoặc bị từ chối | Đúng cổng container/host chưa? Ứng dụng có bind đúng giao diện? |
| `context deadline exceeded` / timeout | Network policy, firewall, route, exporter treo hoặc quá tải | Kiểm tra kết nối TCP, latency, `scrape_timeout`, tải exporter |
| `server returned HTTP status 404` | HTTP đến được nhưng sai `metrics_path` | Kiểm tra `/metrics` hoặc path thực của exporter |
| `401` / `403` | Endpoint yêu cầu xác thực/quyền | Cấu hình scrape authentication được quản lý an toàn |
| TLS handshake / certificate error | Sai `scheme`, chứng chỉ hoặc tên server | Kiểm tra HTTPS, CA, SAN, server name |
| `unsupported Content-Type` / parse error | Payload không đúng định dạng metrics hoặc khai báo format không phù hợp | Kiểm tra response body, exporter và phiên bản Prometheus |
| `up=1` nhưng metric mong muốn không có | Exporter không xuất metric hoặc metric relabeling loại mẫu | Xem trực tiếp `/metrics`, nhãn metric và `metric_relabel_configs` |

Phân loại lỗi giúp tránh một thói quen nguy hiểm: khi thấy `up=0` thì mở mọi cổng hoặc tắt TLS. Hãy sửa **đúng tầng lỗi** và giữ nguyên những biện pháp bảo mật không liên quan.

## 12. Kiểm tra địa chỉ bằng công cụ phù hợp

### 12.1. Từ host

Các lệnh sau giúp xem cổng được publish, container có chạy và log của Prometheus:

~~~bash
docker compose ps
docker compose port prometheus 9090
docker compose logs --tail=100 prometheus
docker network ls
~~~

Trên Windows PowerShell, `curl` có thể là alias của lệnh khác; sử dụng `curl.exe` nếu cần đúng chương trình curl:

~~~powershell
curl.exe -v http://localhost:9090/-/ready
curl.exe -v http://localhost:9090/metrics
~~~

Hai lệnh trên chạy **trên host** và kiểm tra cổng Prometheus đã publish. Endpoint `/-/ready` trả về trạng thái readiness; `/metrics` trả về metrics tự thân của Prometheus. Chúng **không kiểm tra trực tiếp** khả năng Prometheus từ bên trong container truy cập exporter khác.

### 12.2. Từ cùng mạng container với Prometheus

Khi cần biết container Prometheus có kết nối được exporter không, hãy kiểm tra **từ cùng network namespace hoặc ít nhất cùng mạng Docker**. Một số image Prometheus tối giản không có `curl` hoặc shell để debug. Có thể chạy một container công cụ tạm thời trên **mạng Compose tương ứng**:

~~~bash
# Thay <project>_default bằng tên network thật trong "docker network ls".
docker run --rm --network <project>_default curlimages/curl:latest \
  -v http://blackbox:9115/metrics
~~~

Đây là lệnh minh họa cho một mạng Docker Compose mang tên mặc định theo project; dấu `<project>_default` **phải được thay bằng tên mạng thực**, không dán nguyên xi. Container debug cùng mạng giúp kiểm tra DNS và kết nối ở mức gần với Prometheus, nhưng nếu Prometheus sử dụng cấu hình proxy, `network_mode` khác hoặc network policy đặc biệt, kết quả có thể khác. Nếu cần độ chính xác tối đa, hãy kiểm tra ngay từ **network namespace** của tiến trình Prometheus bằng công cụ debug được phép.

Để xem container nào đang gắn vào một mạng:

~~~bash
docker network inspect <ten-network-thuc>
~~~

Không phụ thuộc IP trả về từ `docker network inspect` làm địa chỉ target dài hạn: IP container có thể đổi sau mỗi lần recreate.

### 12.3. Kiểm tra listener trước khi sửa `targets`

Khi báo connection refused, hãy xác minh **địa chỉ bind** và **cổng thực sự lắng nghe** của exporter. Ví dụ ở Linux:

~~~bash
ss -lnt
~~~

Đối chiếu listener `127.0.0.1:9100` với `0.0.0.0:9100` hoặc IP mạng cụ thể. Lệnh trên hiển thị socket lắng nghe trong namespace mà nó được chạy; nếu chạy trong một container khác, kết quả không đại diện cho host hoặc exporter container.

## 13. Bảo mật và hiệu năng khi thiết kế mạng scrape

Prometheus có thể thu thập thông tin nhạy cảm về hạ tầng qua các endpoint metrics. Một sơ đồ mạng “truy cập được” chưa chắc là một sơ đồ mạng **an toàn**.

- **Chỉ publish UI Prometheus khi cần:** trong lab có thể bind host `127.0.0.1:9090:9090`; production nên dùng mạng nội bộ, xác thực, TLS/reverse proxy hoặc các chính sách bảo vệ tương ứng.
- **Không publish exporter chỉ để Prometheus đọc:** nếu cả hai cùng mạng container, dùng tên service và container port; giữ bề mặt tấn công nhỏ.
- **Giới hạn quyền truy cập từ Prometheus tới target:** chỉ mở port/dải mạng cần cho scrape; kiểm tra firewall, security group và network policy.
- **Không coi `0.0.0.0` là giải pháp mặc định:** bind mọi giao diện chỉ sau khi hiểu client nào cần truy cập và đã có kiểm soát phù hợp.
- **Không đưa token, mật khẩu hoặc thông tin truy cập vào nhãn metrics:** nhãn được lưu trong TSDB, có thể xuất hiện trong dashboard và các hệ thống nhận từ xa.
- **Giữ tên target ổn định:** ưu tiên DNS/service discovery thay IP container tạm để giảm lỗi sau rollout.
- **Không khắc phục lỗi mạng bằng cách tăng `scrape_timeout` vô hạn:** quá nhiều target timeout dài làm tăng chi phí scrape, gây khó phân biệt mạng hỏng và exporter quá tải.

Mạng scrape cũng ảnh hưởng đến **nhãn `instance`**. Mặc định, Prometheus thường dùng địa chỉ target sau relabel làm nhãn `instance`. Thay `localhost:9100` bằng `host.docker.internal:9100` có thể tạo một danh tính series khác, ngay cả khi cùng exporter. Hãy chú ý khi đọc biểu đồ lịch sử, recording rules, alerting rules và cardinality: đổi tên target là thay đổi nhận diện series nếu không có nhãn `instance` được kiểm soát.

## 14. Bài thực hành đối chiếu ba kịch bản

### Kịch bản 1 — Prometheus và exporter đều ở container

Dùng lab Compose ở phần 5, xác nhận:

1. Trình duyệt trên host truy cập `http://localhost:9090`.
2. Target `localhost:9090` có `up=1` để Prometheus tự scrape.
3. Target `blackbox:9115` có `up=1` qua DNS Compose.
4. Đổi tạm target blackbox thành `localhost:9115` trong file **lab** và nạp lại cấu hình theo quy trình có kiểm tra. Quan sát `up=0` cùng lỗi kết nối nếu Prometheus không có listener cổng 9115. Khôi phục `blackbox:9115` và xác nhận hồi phục.

**Bài học:** cả hai chuỗi có thể cùng chữ `localhost` nhưng chỉ target self-scrape là đúng.

### Kịch bản 2 — Prometheus ở host, exporter ở container

Đặt Prometheus trực tiếp trên host và exporter được publish `127.0.0.1:19115:9115`. Target hợp lý là `localhost:19115`. Thử điền `blackbox:9115`: nếu host không có DNS cho tên Compose, Prometheus sẽ không phân giải được. Thử `localhost:9115`: host chỉ đến cổng 9115, **không phải** cổng publish 19115.

**Bài học:** khi đi từ host vào container qua publish, dùng **host port** và địa chỉ host.

### Kịch bản 3 — Prometheus ở container, exporter ở host

Giữ exporter native chạy trên host tại cổng 9100. So sánh:

1. Lệnh `curl http://localhost:9100/metrics` trên **host**.
2. Target `localhost:9100` trong **Prometheus container**.
3. Target `host.docker.internal:9100` sau khi có cấu hình Docker tương ứng và listener cho phép kết nối.

Nếu (1) thành công mà (2) thất bại, đó là hành vi đúng theo mạng bridge, không phải bằng chứng Prometheus bị lỗi. Nếu (3) vẫn thất bại, kiểm tra phân giải DNS, đường mạng, listener, firewall và khác biệt Docker Desktop/Linux trước khi thay đổi thêm.

### Câu hỏi tự kiểm tra

1. **Prometheus chạy trong container A, exporter chạy trong container B cùng Compose. Target nên là gì?** Tên service của B với cổng container, ví dụ `blackbox:9115`, không dùng `localhost:9115`.
2. **Host publish `127.0.0.1:19090:9090`. Trình duyệt trên host truy cập cổng nào?** `19090`; Prometheus tự scrape bên trong container vẫn dùng cổng `9090`.
3. **Exporter có `expose: ["9100"]` nhưng không có `ports`. Host chắc chắn curl được `localhost:9100` không?** Không; `expose` không publish.
4. **`up=0` có chắc đồng nghĩa “dịch vụ không tồn tại” không?** Không; target vẫn được cấu hình nhưng lần scrape thất bại. Cần xem Last Error.
5. **`0.0.0.0:9100` nên dùng ở vị trí nào?** Thường là địa chỉ **listen**, không phải target scrape.
6. **Trong Kubernetes, hai container cùng Pod có thể dùng localhost để nói chuyện không?** Có, vì chúng chia sẻ network namespace và ứng dụng phải listen đúng cổng. Hai Pod khác nhau thì không.
7. **Vì sao không nên pin IP bridge container trong `targets`?** IP có thể đổi sau recreate và service name/discovery ổn định hơn.
8. **Có nên bật `network_mode: host` để sửa mọi lỗi connection refused?** Không; nó thay đổi namespace mạng, cách DNS hoạt động và phạm vi truy cập, chỉ phù hợp nhu cầu cụ thể.

## 15. Tài liệu tham khảo chính thức

- [Prometheus – Installation](https://prometheus.io/docs/prometheus/latest/installation/): chạy Prometheus qua Docker, cấu hình và volume lưu TSDB.
- [Prometheus – Getting started](https://prometheus.io/docs/prometheus/latest/getting_started/): cấu hình self-scrape `localhost:9090`, kiểm tra `/metrics`.
- [Prometheus – Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): `scrape_configs`, target, relabeling, timeout và HTTP/TLS.
- [Docker – Networking in Compose](https://docs.docker.com/compose/how-tos/networking/): mạng mặc định, DNS theo service name, host port và container port.
- [Docker Desktop – Networking how-tos](https://docs.docker.com/desktop/features/networking/networking-how-tos/): kết nối từ container tới host bằng `host.docker.internal`.
- [Docker – Compose network_mode](https://docs.docker.com/compose/how-tos/networking/#change-the-network-mode): sự khác biệt giữa bridge và host networking.
- [Docker – Host network driver](https://docs.docker.com/engine/network/drivers/host/): chức năng và giới hạn của host network.

**Nguyên tắc kết luận:** Khi thiết lập một scrape target, đừng bắt đầu bằng việc hỏi “máy tôi mở được URL nào?”. Hãy hỏi **“tiến trình Prometheus đang chạy trong network namespace nào, DNS nào và phải đi qua cổng nào để tới exporter?”**. Câu trả lời quyết định phải dùng `localhost`, tên service Compose, địa chỉ host-gateway hay DNS/IP của máy từ xa. Khi kết nối đúng, các bước thiết kế nhãn, PromQL, recording/alerting rules và Grafana mới có dữ liệu thực để vận hành.
