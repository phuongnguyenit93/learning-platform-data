# Khai báo ports bằng cú pháp ngắn và cú pháp đầy đủ trong Docker Compose

Trong Docker Compose, service có thể chạy đúng, kết nối được với database trên network nội bộ nhưng trình duyệt ở máy host vẫn không mở được trang web. Một nguyên nhân rất thường gặp là khai báo sai **ánh xạ cổng** (*port publishing*). Chẳng hạn ứng dụng nghe cổng `80` bên trong container, còn bạn muốn truy cập từ máy host qua `8080`: hai con số này có vai trò khác nhau và phải đặt đúng vị trí trong `ports`.

Bài học thuộc chương **Cổng và truy cập** của module **DEVOPS_DOCKER_COMPOSE**. Ta sẽ làm chủ hai cách khai báo `services.<service>.ports`: **cú pháp ngắn** dạng chuỗi và **cú pháp đầy đủ** dạng mapping, biết cách chọn cổng host, cổng container, giao thức và địa chỉ bind, sau đó kiểm tra qua một stack nhiều service. Nội dung gắn với yêu cầu xây dựng môi trường phát triển/kiểm thử tích hợp có thể tái tạo, hạn chế vô tình mở database hay công cụ quản trị ra mạng ngoài.

## 1. Mục tiêu và mô hình kết nối

Sau bài này, bạn có thể:

1. Giải thích ý nghĩa của `HOST_IP:HOST_PORT:CONTAINER_PORT/PROTOCOL` và viết đúng các dạng rút gọn.
2. Dùng cú pháp đầy đủ với `target`, `published`, `host_ip` và `protocol`; nhận biết ý nghĩa của `name`, `app_protocol` và `mode`.
3. Chuyển một khai báo ngắn sang dạng đầy đủ tương đương về ánh xạ cổng.
4. Phân biệt **publish cổng cho host** với **kết nối service-to-service** qua mạng Docker; hiểu vai trò giới hạn của `EXPOSE` và `expose:`.
5. Chọn bind `127.0.0.1` thay vì mở trên tất cả interface khi chỉ cần phát triển cục bộ.
6. Dùng `docker compose config`, `ps`, `port`, `logs` và HTTP request để xác minh cổng thực tế.
7. Khoanh vùng lỗi xung đột cổng, nhầm cổng, DNS, chương trình chỉ nghe loopback và khác biệt TCP/UDP.

Sơ đồ căn bản:

```mermaid
flowchart LR
    H["Trình duyệt trên host"] -->|"127.0.0.1:8080"| P["Docker: ánh xạ ports"]
    P -->|"container:80"| W["Nginx service web"]
    A["Container api cùng network"] -->|"web:80"| W
```

Trình duyệt **trên host** đi qua cổng đã publish, còn container **cùng network** thường gọi trực tiếp tên service và **cổng ứng dụng bên trong container**. Hai đường truy cập này độc lập về mục đích.

## 2. Ba thành phần của một ánh xạ cổng

Ví dụ ngắn nhất nên học thuộc:

```yaml
services:
  web:
    image: nginx:stable-alpine
    ports:
      - "127.0.0.1:8080:80"
```

Phân tích:

| Phần | Giá trị | Nghĩa |
| --- | --- | --- |
| `127.0.0.1` | **Host IP** | Docker publish cổng trên địa chỉ loopback của máy host |
| `8080` | **Published/host port** | Cổng mà client phía host sử dụng |
| `80` | **Target/container port** | Cổng mà Nginx đang lắng nghe trong container |
| `tcp` (mặc định) | **Protocol** | Ánh xạ TCP, phù hợp với HTTP trong ví dụ |

Khi chạy service, trình duyệt trên cùng máy host dùng `http://127.0.0.1:8080/`. Một container khác cùng network có thể gọi `http://web:80/` mà **không cần dùng cổng `8080`**.

**Quan trọng:** khai báo `ports` không làm tiến trình bên trong container tự chuyển sang cổng khác. Nếu chương trình thật sự nghe cổng `3000`, bạn phải map **tới `3000`**, ví dụ `"8080:3000"`. Nếu ứng dụng chỉ nghe trên `127.0.0.1` **bên trong container**, container khác hoặc đường publish tới interface mạng của container vẫn có thể không kết nối được; ứng dụng thường cần nghe `0.0.0.0` hoặc interface phù hợp.

## 3. Cú pháp ngắn: một chuỗi mô tả ánh xạ

Trong Compose, `ports` là **danh sách**. Cú pháp ngắn dùng từng phần tử chuỗi:

```yaml
ports:
  - "HOST_IP:HOST_PORT:CONTAINER_PORT/PROTOCOL"
```

Các thành phần `HOST_IP`, `HOST_PORT` và `/PROTOCOL` có thể được rút gọn tùy mục đích. **Luôn đặt dấu nháy** quanh dạng chuỗi có dấu hai chấm để tránh YAML diễn giải ngoài ý muốn, đặc biệt với một số giá trị giống định dạng thời gian.

### 3.1. Các cách viết thường dùng

| Cú pháp ngắn | Ý nghĩa | Tình huống |
| --- | --- | --- |
| `"8080:80"` | Publish cổng host `8080` tới cổng container `80`; host IP không chỉ định | Demo cần truy cập từ bên ngoài container |
| `"127.0.0.1:8080:80"` | Bind trên loopback host, map `8080 → 80` | **Ưu tiên cho lab chạy cục bộ** |
| `"80"` | Publish cổng container `80` lên **cổng host được Docker cấp tự động** | Tránh chọn cố định cổng host, cần truy vấn cổng thực tế |
| `"8080:8080"` | Cổng host và cổng container trùng số | Ứng dụng nghe `8080` bên trong |
| `"5353:53/udp"` | Chuyển UDP host `5353` tới UDP container `53` | Service thật sự xử lý UDP, ví dụ DNS |
| `"127.0.0.1:5353:53/udp"` | Map UDP, giới hạn địa chỉ bind phía host | Kiểm thử UDP trên host |
| `"8000-8002:8000-8002"` | Dải cổng host ánh xạ từng cổng sang dải target tương ứng | Khi ứng dụng cần nhiều cổng liên tiếp |

Trong ví dụ UDP, `ports` **chỉ tạo mapping**; container vẫn phải có tiến trình đang lắng nghe UDP cổng `53`. Thêm `/udp` không biến một HTTP server chỉ hỗ trợ TCP thành server UDP.

Cú pháp chỉ ghi `"80"` hữu ích khi không muốn cố định cổng host. Nhưng vì cổng publish được Docker chọn, **không được đoán địa chỉ truy cập**; xem `docker compose port SERVICE 80` hoặc `docker compose ps` sau khi container chạy.

### 3.2. Protocol: mặc định TCP, UDP phải khai rõ

Hai dòng sau tương đương về ý nghĩa giao thức:

```yaml
ports:
  - "127.0.0.1:8080:80"
```

```yaml
ports:
  - "127.0.0.1:8080:80/tcp"
```

Nếu service cung cấp cả TCP và UDP ở cùng một cổng số, cần khai báo **hai mapping riêng**:

```yaml
ports:
  - "127.0.0.1:5353:53/tcp"
  - "127.0.0.1:5353:53/udp"
```

Cặp khai báo trên **chỉ minh họa quy tắc cú pháp**; không nên dán vào lab Nginx, vì Nginx của bài chỉ phục vụ HTTP/TCP. TCP và UDP là hai giao thức riêng; việc dùng cùng số cổng ở hai protocol không có nghĩa có cùng một endpoint ứng dụng.

### 3.3. Vì sao dấu nháy quan trọng?

Viết an toàn:

```yaml
ports:
  - "8080:80"
  - "127.0.0.1:8081:80"
```

Tránh thói quen:

```yaml
# KHÔNG KHUYẾN NGHỊ: dễ gây diễn giải YAML không như mong muốn
ports:
  - 8080:80
```

Một số chuỗi dạng cổng có dấu `:` có thể bị YAML parser hiểu thành kiểu đặc biệt trong ngữ cảnh nhất định. Kể cả khi một trường hợp không dấu nháy tình cờ được phân tích đúng, **chuỗi có dấu nháy rõ ràng, ổn định và dễ xem lại hơn**.

## 4. Cú pháp đầy đủ: mapping với các trường tường minh

Khi muốn một khai báo có cấu trúc rõ ràng, dùng **long syntax**:

```yaml
services:
  web:
    image: nginx:stable-alpine
    ports:
      - target: 80
        published: "8080"
        host_ip: "127.0.0.1"
        protocol: tcp
```

Khai báo này tương đương **về ánh xạ cổng** với:

```yaml
ports:
  - "127.0.0.1:8080:80/tcp"
```

### 4.1. Những thuộc tính chính

| Thuộc tính | Ví dụ | Vai trò | Bắt buộc? |
| --- | --- | --- | --- |
| `target` | `80` | Cổng trong container nhận kết nối | **Có** với một entry long syntax |
| `published` | `"8080"` | Cổng host công bố ra ngoài; có thể là dải cổng được hỗ trợ | Không, Docker có thể cấp cổng host động |
| `host_ip` | `"127.0.0.1"` | Địa chỉ phía host để bind cổng publish | Không; nếu bỏ qua, phạm vi bind theo mặc định của Docker/nền tảng |
| `protocol` | `tcp` hoặc `udp` | Giao thức mạng của mapping | Không; mặc định là `tcp` |
| `name` | `web-http` | Tên mô tả mapping trong cấu hình | Không |
| `app_protocol` | `http` | Gợi ý giao thức tầng ứng dụng cho công cụ hiểu Compose | Không |
| `mode` | `host` hoặc `ingress` | Chế độ publish trong những nền tảng hỗ trợ các chế độ triển khai tương ứng | Không |

**Quy ước kiểu dữ liệu:** `target` là cổng **dạng số**; `published` trong Compose Specification được biểu diễn dạng **chuỗi**, vì có thể là cổng đơn hoặc dải. Nên viết `published: "8080"` và `host_ip: "127.0.0.1"`.

Khai báo đầy đủ kèm metadata mô tả:

```yaml
services:
  web:
    image: nginx:stable-alpine
    ports:
      - name: web-http
        target: 80
        published: "8080"
        host_ip: "127.0.0.1"
        protocol: tcp
        app_protocol: http
```

`app_protocol: http` là **metadata mô tả** và không tự bật HTTP, TLS, reverse proxy hoặc healthcheck; ứng dụng vẫn phải thực sự nói HTTP. `name` giúp công cụ và người đọc nhận diện ánh xạ, không thay tên service và không phải hostname DNS.

### 4.2. mode không phải network_mode

Trường `mode` được mô tả trong Compose Specification với giá trị như `ingress` hoặc `host`, có ý nghĩa đáng chú ý trong các cơ chế triển khai kiểu Swarm/ingress. Nó **không đồng nghĩa** với:

```yaml
network_mode: host
```

`network_mode: host` là lựa chọn chế độ mạng của **container**, không phải thuộc tính ánh xạ cổng. Khi dùng host networking, mapping `ports` trở nên không phù hợp và Compose có thể báo lỗi nếu khai đồng thời. Vì thế **đừng thêm `mode: host` hoặc `network_mode: host` chỉ vì bạn muốn trình duyệt truy cập `localhost`**; cách đơn giản cho lab vẫn là `ports` với `host_ip: "127.0.0.1"`.

Tùy phiên bản Compose và nền tảng triển khai, các trường mở rộng có thể được hỗ trợ hoặc xử lý khác nhau. Kiểm tra bằng `docker compose version` và `docker compose config` trước khi dùng cho production.

### 4.3. Published port động hoặc theo dải

Cú pháp đầy đủ cũng cho phép bỏ `published`:

```yaml
ports:
  - target: 80
    protocol: tcp
```

Khi khởi chạy, Docker có thể chọn một host port còn khả dụng. Trường hợp này tương tự mục đích của short syntax `"80"`. Truy vấn mapping thực tế bằng `docker compose port web 80`.

Với các bản Compose hỗ trợ dải published port, có thể mô tả:

```yaml
ports:
  - target: 80
    published: "8080-8085"
    protocol: tcp
```

Đây là **dải lựa chọn cổng host cho một target port**, không phải yêu cầu một tiến trình Nginx tự mở đồng thời sáu cổng bên trong. Trước khi xây bài kiểm thử phụ thuộc một cổng cố định, phải xác định cổng host được gán thực tế.

## 5. Khi nào dùng cú pháp ngắn, khi nào dùng cú pháp đầy đủ?

| Nhu cầu | Cú pháp phù hợp | Vì sao |
| --- | --- | --- |
| Demo một web service `8080 → 80` | Ngắn: `"127.0.0.1:8080:80"` | Dễ đọc, ít trường |
| Khai báo nhiều cổng TCP/UDP đơn giản | Ngắn hoặc đầy đủ | Chọn một phong cách nhất quán trong project |
| Cần giải thích `target`, `published`, `host_ip` riêng cho đội vận hành | **Đầy đủ** | Giảm nhầm cổng host/container |
| Cần metadata `name`, `app_protocol` | **Đầy đủ** | Cú pháp ngắn không biểu diễn các trường mô tả này |
| Cần host port do Docker chọn | Ngắn `"80"` hoặc dài với `target: 80` | Luôn truy vấn cổng đã publish |
| Chạy bài test trên CI có thể tái tạo | Một trong hai, nhưng đặt cổng có chủ đích hoặc truy vấn cổng động | Tránh hard-code khi port host không cố định |
| Hạn chế truy cập chỉ từ host | Cả hai, thêm `127.0.0.1` | Tránh mở ra mọi địa chỉ host ngoài ý muốn |

Không có một cú pháp “mạnh hơn” về bảo mật. **Nguy cơ đến từ những địa chỉ/cổng bạn publish**, không phải dấu hai chấm hay số dòng YAML. Cú pháp đầy đủ đặc biệt hữu ích ở cấu hình phức tạp, còn dạng ngắn rất phù hợp với một đến hai cổng đơn giản.

## 6. Ports khác expose, EXPOSE và traffic nội bộ

Xét một ứng dụng ba service:

```mermaid
flowchart LR
    B["Trình duyệt trên máy host"] -->|"8080"| F["frontend:80"]
    F -->|"api:3000 trên network"| A["api:3000"]
    A -->|"db:5432 trên network"| D["db:5432"]
```

Chỉ `frontend` cần công bố cổng ra host. `api` và `db` có thể chỉ giao tiếp nội bộ theo tên service trên network Compose chung.

| Cơ chế | Ví dụ | Nó có publish cổng ra host không? |
| --- | --- | --- |
| `ports:` trong service | `"127.0.0.1:8080:80"` | **Có** |
| `expose:` trong service | `- "3000"` | **Không** |
| `EXPOSE 3000` trong Dockerfile | Metadata của image | **Không** |
| Chương trình nghe cổng `3000` trong container | Process runtime | **Không tự publish** |
| Network chung giữa `frontend` và `api` | Docker DNS + kết nối nội bộ | **Không yêu cầu** publish cổng |

**Kết luận:** Để `frontend` gọi API, thường chỉ cần cả hai trên một network và API lắng nghe `0.0.0.0:3000` trong container. Đừng mở `ports: "3000:3000"` chỉ để hai service Compose có thể nói chuyện với nhau.

Với database, việc publish `5432` hoặc `3306` ra mọi interface có thể tăng rủi ro bị truy cập ngoài ý muốn. Nếu chỉ API/worker cần kết nối database, **thường không khai `ports` ở service DB**; vẫn dùng hostname `db` và cổng nội bộ `5432` trên network.

## 7. Thực hành: cùng một web service, hai cú pháp ports

Ta dựng hai Nginx chạy giống nhau nhưng công bố ra host ở **hai cổng khác nhau**:

- `web-short`: dùng **cú pháp ngắn**, host `127.0.0.1:8080` → container `80`.
- `web-long`: dùng **cú pháp đầy đủ**, host `127.0.0.1:8081` → container `80`.
- `probe`: Python client chạy một lần trên cùng network, gọi cả hai service **bằng tên và cổng container `80`**, không dùng host port.

### 7.1. Tạo compose.yaml

Tạo thư mục `ports-lab` và lưu một tệp `compose.yaml`:

```yaml
name: ports-lab

services:
  web-short:
    image: nginx:stable-alpine
    ports:
      - "127.0.0.1:8080:80"
    networks:
      - lab
    healthcheck:
      test: ["CMD-SHELL", "wget -q -O /dev/null http://127.0.0.1/ || exit 1"]
      interval: 5s
      timeout: 3s
      retries: 10

  web-long:
    image: nginx:stable-alpine
    ports:
      - name: web-long-http
        target: 80
        published: "8081"
        host_ip: "127.0.0.1"
        protocol: tcp
        app_protocol: http
    networks:
      - lab
    healthcheck:
      test: ["CMD-SHELL", "wget -q -O /dev/null http://127.0.0.1/ || exit 1"]
      interval: 5s
      timeout: 3s
      retries: 10

  probe:
    image: python:3.12-alpine
    profiles:
      - tools
    networks:
      - lab
    depends_on:
      web-short:
        condition: service_healthy
      web-long:
        condition: service_healthy
    command:
      - python
      - -c
      - |
        import urllib.request

        for service in ("web-short", "web-long"):
            url = f"http://{service}:80/"
            with urllib.request.urlopen(url, timeout=5) as response:
                print(f"{service}: HTTP {response.status} at {url}")

networks:
  lab:
```

**Vì sao cấu hình này phù hợp với bài học?**

- Hai Nginx cùng dùng image và cùng phục vụ **cổng `80` bên trong container**. Chúng không xung đột, vì mỗi container có không gian mạng riêng.
- Chúng được công bố qua **host port khác nhau** (`8080` và `8081`), nên có thể chạy đồng thời.
- Hai mapping đều bind `127.0.0.1` trên host cho mục đích thực hành cục bộ.
- `probe` không có `ports`. Nó chỉ cần network `lab` và gọi `web-short:80`/`web-long:80`.
- `profiles: [tools]` giúp `probe` không tự chạy trong lệnh `up -d` mặc định; ta gọi trực tiếp bằng `docker compose run --rm probe`.
- Healthcheck cung cấp điều kiện `service_healthy` để `probe` chỉ chạy sau khi Nginx đã phản hồi HTTP.
- Không có mật khẩu hoặc dữ liệu bền vững trong lab. Với stack thực tế cần secrets hoặc database volume, chúng vẫn là cấu hình độc lập với `ports`.

**Tính tương thích:** Nếu plugin Compose trên máy bạn không hỗ trợ các trường metadata tùy chọn `name`/`app_protocol`, kiểm tra `docker compose version`; có thể bỏ hai trường đó mà vẫn giữ nguyên phép ánh xạ `target/published/host_ip/protocol`.

### 7.2. Kiểm tra cấu hình trước khi chạy

Đứng trong thư mục `ports-lab`:

```bash
docker compose version
docker compose config --quiet
docker compose config
```

Trong output chuẩn hóa của `docker compose config`, mỗi phần tử `ports` có thể hiển thị thành mapping với `target`, `published`, `host_ip` và `protocol`, kể cả khi bạn viết bằng cú pháp ngắn. Hãy đối chiếu hai service:

| Service | Host IP | Published port | Target port | Protocol |
| --- | --- | --- | --- | --- |
| `web-short` | `127.0.0.1` | `8080` | `80` | TCP |
| `web-long` | `127.0.0.1` | `8081` | `80` | TCP |

Dòng output và cách chuẩn hóa có thể khác theo phiên bản Compose. Điều cần xác nhận là **đúng cổng host, đúng cổng container và đúng địa chỉ bind**.

**Lưu ý bảo mật:** `docker compose config` có thể in giá trị môi trường đã được nội suy trong một project thật. Bài này không có secret, nhưng khi kiểm tra YAML production nên hạn chế chia sẻ toàn bộ output; `config --quiet` phù hợp để kiểm tra cú pháp mà không in cả mô hình.

### 7.3. Khởi động hai service web

```bash
docker compose up -d web-short web-long
docker compose ps
```

Nếu host port `8080` hoặc `8081` đã bị chiếm, Docker có thể báo lỗi bind. Khi đó thay **host port** của service tương ứng, ví dụ `"127.0.0.1:8082:80"` và `published: "8083"`, rồi kiểm tra cấu hình và chạy lại. **Không cần đổi target `80`**, vì Nginx vẫn nghe cổng đó bên trong container.

Để truy vấn mapping thực tế thay vì chỉ nhìn cấu hình:

```bash
docker compose port web-short 80
docker compose port web-long 80
```

Kết quả mong đợi tương ứng với `127.0.0.1:8080` và `127.0.0.1:8081`. Địa chỉ/định dạng output có thể khác trong môi trường Docker đặc thù; lấy cổng từ kết quả thực tế nếu cần tự động hóa.

Thử HTTP từ host:

```bash
curl -I http://127.0.0.1:8080/
curl -I http://127.0.0.1:8081/
```

Nếu PowerShell của bạn có alias `curl` thay cho chương trình cURL, dùng `curl.exe -I http://127.0.0.1:8080/` và tương tự cho cổng 8081. Cả hai URL thường trả HTTP `200` và các header của Nginx.

### 7.4. Kiểm chứng traffic container-to-container

Chạy client một lần:

```bash
docker compose run --rm probe
```

Kết quả mong đợi tương tự:

```text
web-short: HTTP 200 at http://web-short:80/
web-long: HTTP 200 at http://web-long:80/
```

**Không có `8080` hay `8081` trong URL của `probe`.** Đó là vì client đang ở cùng Docker network và gọi trực tiếp vào cổng trong container. Việc Nginx có publish cổng nào cho host không làm thay đổi cách gọi nội bộ này.

Có thể kiểm tra lại khi Nginx đang chạy:

```bash
docker compose ps
docker compose logs --tail=20 web-short
docker compose logs --tail=20 web-long
```

Các lệnh `logs` không tạo mapping cổng mới; chúng chỉ giúp xem tiến trình có báo lỗi hay không.

### 7.5. Thử bài toán cổng host động

Thay riêng mapping của `web-short` thành:

```yaml
ports:
  - "80"
```

Đây là **đoạn thay thế** bên trong service `web-short`, không phải một `compose.yaml` độc lập. Chạy:

```bash
docker compose config --quiet
docker compose up -d web-short
docker compose port web-short 80
```

Docker sẽ chọn một cổng publish phù hợp trên host. Cổng ấy **không nhất thiết là `8080`** và có thể thay đổi sau khi recreate container. Muốn viết bài kiểm thử tự động truy cập từ host, hãy đọc cổng thực tế do Compose báo thay vì mã hóa cứng `8080`.

Trong khi đó, `probe` vẫn gọi `http://web-short:80/` được vì cổng nội bộ của Nginx không thay đổi. Đây là một minh họa rõ ràng cho sự độc lập giữa **published port** và **target port**.

### 7.6. Dọn môi trường

```bash
docker compose down
```

Lab chỉ có container và network, không khai báo named volume. Với project khác có PostgreSQL/Redis và named volume giữ dữ liệu, **không dùng `docker compose down -v` trừ khi chủ động muốn xóa dữ liệu**.

## 8. Bảo mật khi publish cổng

Một cấu hình “chạy được” chưa chắc đã có phạm vi truy cập đúng.

### 8.1. Phân biệt bind loopback và mọi interface

```yaml
# Chỉ bind loopback host: thường phù hợp cho dev local
ports:
  - "127.0.0.1:8080:80"
```

```yaml
# Không chỉ định host IP: có thể publish trên các interface rộng hơn
ports:
  - "8080:80"
```

Với cấu hình thứ hai, Docker thường bind trên các địa chỉ mà daemon/nền tảng cấu hình cho publishing; trong môi trường phổ biến có thể gồm `0.0.0.0`, nghĩa là mọi interface IPv4 phù hợp. Đừng giả định rằng vì bạn thử bằng `localhost` thì dịch vụ chỉ có thể được truy cập từ máy đó.

**Không nên** dựa duy nhất vào `127.0.0.1` cho một hệ thống có rủi ro cao; hành vi cụ thể còn chịu ảnh hưởng phiên bản Engine, môi trường Docker Desktop/VM, network mode và các quy tắc chuyển tiếp. Cần kết hợp firewall, xác thực ứng dụng, phân quyền truy cập host và kiểm thử từ đúng vị trí mạng.

### 8.2. Chỉ publish service thực sự cần truy cập từ host

Một stack thường có:

```yaml
services:
  web:
    image: nginx:stable-alpine
    ports:
      - "127.0.0.1:8080:80"

  db:
    image: postgres:16-alpine
    # Không có ports: nếu chỉ service nội bộ cần kết nối.
```

Đây là **ví dụ minh họa quyết định publish**, chưa phải cấu hình PostgreSQL chạy độc lập vì còn thiếu biến khởi tạo. Nếu API và DB cùng network Compose, API dùng `db:5432`; không cần mở `5432` ra host chỉ để API truy cập.

Khi dùng công cụ quản trị database, dashboard debug hoặc Adminer, cần cân nhắc giới hạn loopback, cơ chế đăng nhập và quyền truy cập phù hợp; không publish rộng ra Internet theo thói quen.

### 8.3. Port không thay thế secrets, TLS hay healthcheck

- `ports` xác định **đường vào và cổng đích**, không tự mã hóa traffic bằng TLS.
- `app_protocol: https` hoặc `http` chỉ là metadata; không tự tạo chứng chỉ hay bật TLS.
- `healthcheck` kiểm tra khả năng đáp ứng theo phép thử định nghĩa; không tự chặn truy cập trái phép.
- `depends_on` điều phối thứ tự/điều kiện khởi động; không thay mapping cổng.
- `secrets` cấp dữ liệu nhạy cảm theo kênh tương ứng; không nên để token/mật khẩu trong URL được ghi log khi kiểm tra cổng.

## 9. Những lỗi thường gặp và cách xử lý

| Hiện tượng | Nguyên nhân có thể | Hướng kiểm tra |
| --- | --- | --- |
| Trình duyệt gọi `localhost:8080` nhưng không có phản hồi | Service chưa chạy, mapping sai hoặc ứng dụng không nghe cổng target | `docker compose ps`, `port`, `logs`, xác nhận cổng nội bộ |
| `port is already allocated` / `address already in use` | Host port đã có chương trình/container khác dùng | Đổi published port hoặc giải quyết tiến trình đang chiếm cổng |
| Đã dùng `"8080:80"` nhưng thử `web:8080` từ container khác | Nhầm host port với target port | Trong network Compose dùng `web:80` |
| Dùng `localhost:8080` từ một container khác | `localhost` trỏ về container gọi, không phải host/web container | Dùng tên service và target port trên network chung |
| `docker compose config` báo lỗi ở `ports` | YAML sai cấp, thiếu dấu gạch đầu dòng hoặc field long syntax không hợp lệ | Đối chiếu `services.<name>.ports` và chạy `config --quiet` |
| Ghi `published: 8080` và một phiên bản/tool báo sai kiểu | `published` được mô tả là chuỗi trong spec | Dùng `published: "8080"` |
| Đặt `target: 8080` nhưng Nginx chỉ nghe `80` | Target port sai | Map đến cổng tiến trình thật sự đang lắng nghe |
| TCP hoạt động, UDP không hoạt động | Chỉ khai báo TCP hoặc ứng dụng không phục vụ UDP | Kiểm tra `/udp` / `protocol: udp` và tiến trình nghe UDP |
| Service khác cùng network gọi được, host không gọi được | Chưa publish `ports` hoặc bind interface khác | Kiểm tra mapping và địa chỉ được publish |
| Host gọi được nhưng máy khác không gọi được | Bind `127.0.0.1`, firewall hoặc hạ tầng không chuyển tiếp cổng | Xác định chủ đích cho phép truy cập từ mạng ngoài trước khi đổi bind |
| Cổng ngẫu nhiên đổi sau recreate | Không đặt published host port cố định | Dùng `docker compose port SERVICE TARGET` để truy vấn |
| Trình duyệt tới được Nginx nhưng báo HTTP 404/502 | Cổng có thể đúng; lỗi path/routing/upstream | Xem log ứng dụng/proxy, backend DNS và healthcheck |
| Khai `network_mode: host` cùng `ports` | Hai cơ chế mạng không phù hợp để ghép như bridge publish | Chọn một chiến lược mạng, không dùng host networking cho bài map port |
| Lệnh `run` không mở `ports` như khi `up` | `docker compose run` mặc định không publish service ports | Dùng `up` cho web lâu dài; `run --service-ports` khi cần và hiểu nguy cơ xung đột |
| Hai replica cùng bind host port cố định | Các container tranh cùng cổng trên một host | Xem lại scale, cổng động hoặc dùng reverse proxy/load balancer |

### Quy trình điều tra theo tầng

1. **Cấu hình:** `docker compose config` có cho thấy đúng `host_ip`, `published`, `target` và `protocol` không?
2. **Container:** `docker compose ps` có báo service đang chạy không; host mapping hiện là gì?
3. **Port thật:** `docker compose port web 80` trả địa chỉ và cổng nào?
4. **Tiến trình:** chương trình trong container có đang nghe đúng target port và đúng interface không?
5. **Network:** client nằm trên host hay trong container khác? Nếu trong container, hai service có chia sẻ network không?
6. **Ứng dụng:** nếu đã kết nối TCP nhưng nhận `4xx/5xx`, kiểm tra routing, healthcheck, dependency, secrets và log thay vì sửa bừa `ports`.

## 10. Bài tập tự kiểm tra

**Câu 1.** Giải thích `"127.0.0.1:8080:80"`: số nào là host port và số nào là cổng trong container?

**Đáp án:** Host IP là `127.0.0.1`; host/published port là `8080`; target/container port là `80`. Cú pháp không ghi protocol nên dùng TCP mặc định.

**Câu 2.** Hãy chuyển `"127.0.0.1:8080:80/tcp"` sang long syntax.

**Đáp án:**

```yaml
ports:
  - target: 80
    published: "8080"
    host_ip: "127.0.0.1"
    protocol: tcp
```

**Câu 3.** Một service dùng `ports: ["8080:3000"]`. Tiến trình trong container vẫn lắng nghe `3000`. Container khác cùng network nên gọi hostname và cổng nào?

**Đáp án:** Dùng `service-name:3000`, ví dụ `http://api:3000/`. `8080` chỉ là published port trên host.

**Câu 4.** Nếu `ports: ["80"]`, địa chỉ `http://localhost:80/` trên host có chắc đúng không?

**Đáp án:** Không. Compose/Docker sẽ chọn cổng host khả dụng; phải xem `docker compose port SERVICE 80` hoặc `ps` rồi dùng cổng thực tế.

**Câu 5.** Đặt `app_protocol: http` trong long syntax có tự mở HTTP server không?

**Đáp án:** Không. Đây là metadata mô tả giao thức tầng ứng dụng; tiến trình trong container phải thực sự phục vụ HTTP trên target port.

**Câu 6.** Vì sao hai service Nginx đều nghe container port `80` nhưng vẫn có thể chạy đồng thời trên một Docker host?

**Đáp án:** Mỗi container có không gian mạng riêng. Chúng chỉ xung đột nếu cố publish cùng tổ hợp host IP/host port/protocol không thể chia sẻ; đặt `8080:80` và `8081:80` là hợp lệ.

**Câu 7.** Bạn chỉ muốn API truy cập PostgreSQL trong Compose. Có cần khai `ports: ["5432:5432"]` cho database không?

**Đáp án:** Không. Nếu API và DB ở cùng network, API gọi `db:5432` nội bộ. Chỉ publish cổng DB khi có nhu cầu truy cập từ ngoài Docker network và đã cân nhắc bảo mật.

**Câu 8.** Hãy viết short syntax ánh xạ UDP host port `5353` tới UDP container port `53`, chỉ bind loopback host.

**Đáp án:**

```yaml
ports:
  - "127.0.0.1:5353:53/udp"
```

Mapping sẽ chỉ hữu ích nếu service thực sự phục vụ UDP tại cổng `53`.

**Câu 9.** Service có `ports: ["127.0.0.1:8080:80"]`, nhưng một container khác vẫn gọi được `web:80`. Có phải cấu hình loopback bị bỏ qua?

**Đáp án:** Không. `127.0.0.1` giới hạn **địa chỉ publish trên host**, không cắt kết nối **nội bộ giữa các container cùng network**. Đây là hai đường kết nối khác nhau.

**Câu 10.** Sau khi đổi cổng host từ `8080` sang `8081` trong Compose, liệu chỉ chạy `docker compose restart web` là đủ?

**Đáp án:** Không nên dựa vào `restart`, vì thay đổi `ports` là thay đổi cấu hình container cần tạo lại. Dùng `docker compose up -d web` để Compose áp dụng mapping mới, rồi kiểm tra bằng `docker compose port web 80`.

## 11. Tổng kết

- `ports` dùng để **publish cổng container ra host**, không phải điều kiện bắt buộc cho kết nối giữa các service trên cùng Docker network.
- **Cú pháp ngắn** như `"127.0.0.1:8080:80/tcp"` phù hợp với ánh xạ đơn giản; **luôn đặt trong dấu nháy**.
- **Cú pháp đầy đủ** dùng `target`, `published`, `host_ip`, `protocol` và có thể bổ sung metadata `name`, `app_protocol`; `mode` có ngữ nghĩa triển khai riêng, không phải `network_mode`.
- **Target port** phải là cổng ứng dụng thật sự lắng nghe trong container; **published port** là cổng mà client phía host dùng.
- **Chỉ publish những gì cần thiết**, ưu tiên loopback cho lab cục bộ; đừng mở database/management UI ra mọi interface chỉ để các container giao tiếp.
- Dùng `docker compose config`, `ps` và `port SERVICE TARGET` để kiểm tra mapping; khi cần áp dụng thay đổi cổng, dùng `up -d` thay vì chỉ `restart`.
- `ports` không thay thế network, healthcheck, phụ thuộc, TLS, secrets hoặc phân quyền; chúng cần được thiết kế phối hợp trong stack phát triển/kiểm thử tích hợp.

### Tài liệu tham khảo chính thức

- [Docker Docs — Compose services: ports](https://docs.docker.com/reference/compose-file/services/#ports)
- [Docker Docs — Networking in Compose](https://docs.docker.com/compose/how-tos/networking/)
- [Docker Docs — Docker Compose CLI: port](https://docs.docker.com/reference/cli/docker/compose/port/)
- [Docker Docs — Publishing and exposing ports](https://docs.docker.com/get-started/docker-concepts/running-containers/publishing-ports/)
- [Docker Docs — Bridge network driver](https://docs.docker.com/engine/network/drivers/bridge/)

Khi xác định được **ai đang gọi, từ mạng nào, tới cổng nào**, bạn sẽ biết phải khai báo `ports` theo dạng ngắn hay đầy đủ, hoặc không cần publish cổng nào cả. Đó là bước quan trọng để Compose vừa dễ kiểm thử, vừa hạn chế mở rộng bề mặt truy cập không cần thiết.
