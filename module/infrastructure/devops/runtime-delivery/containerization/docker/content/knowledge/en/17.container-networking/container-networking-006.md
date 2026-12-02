# DNS nội bộ và tìm dịch vụ theo tên trên mạng phù hợp

## 1. Vì sao container cần tìm nhau bằng tên thay vì IP?

Giả sử một hệ thống gồm `frontend`, `api` và `database`. Container có thể bị xóa rồi tạo lại sau mỗi lần deploy, khiến **địa chỉ IP nội bộ thay đổi**. Nếu ứng dụng lưu cứng IP cũ của `api` trong source code hoặc biến môi trường, request có thể thất bại dù service mới đã khởi động đúng.

Docker giải quyết phần quan trọng của vấn đề bằng **DNS nội bộ trên các mạng hỗ trợ tự động phân giải tên**: container có thể truy cập một service bằng tên ổn định trong phạm vi mạng chung, ví dụ:

```text
http://api:8080
postgresql://database:5432
http://web:80
```

Tên trong ví dụ là tên logic; port là **cổng mà tiến trình lắng nghe bên trong container đích**, không tự động là port được publish ra host.

Bài thuộc chương **Mạng container** của module `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER`. Hiểu phạm vi DNS giúp phát triển và triển khai bằng Docker Engine/Compose, lựa chọn mạng phù hợp giữa các dịch vụ, giảm phụ thuộc IP ngẫu nhiên, chẩn đoán lỗi kết nối và xây dựng nguyên tắc phân đoạn mạng an toàn. Kiến thức này kết nối với image, container lifecycle, runtime configuration, logging và security assurance khi vận hành ứng dụng.

Sau bài học, bạn có thể:

1. Phân biệt mạng `bridge` mặc định với **user-defined bridge network** về phân giải tên tự động.
2. Mô tả vai trò của **Docker embedded DNS** trên mạng tự định nghĩa và quan hệ với DNS bên ngoài.
3. Dùng **container name**, **Compose service name** và **network alias** đúng phạm vi.
4. Tạo mạng, kết nối container, thử `nslookup`/`wget` và kiểm tra network qua Docker CLI.
5. Chọn đúng network khi một service kết nối nhiều mạng, không nhầm `localhost` hay host-published port với địa chỉ service.
6. Hiểu vì sao giải quyết DNS thành công **không đồng nghĩa** TCP connection hoặc ứng dụng đã sẵn sàng.
7. Xác định lỗi do thiếu mạng chung, sai tên/alias, sai port, container chưa khởi động, ứng dụng bind loopback, DNS cache hoặc phân quyền.
8. Áp dụng Docker Compose với `networks`, `aliases`, kiểm thử và các lưu ý bảo mật.

> **Phạm vi:** Ví dụ dùng Linux containers, Docker Engine chạy ở chế độ bridge network phổ biến và Docker Compose v2. Hành vi chi tiết có thể khác với `network_mode: host`, `none`, network plugins, Swarm overlay hoặc các nền tảng orchestration khác. Các bước thực hành chỉ nên chạy trong môi trường lab, không xóa hoặc kết nối lại mạng đang phục vụ production.

## 2. Mô hình: tên → DNS → IP trong phạm vi mạng → cổng dịch vụ

Khi một container truy cập `http://web:80`, có ít nhất **hai cơ chế riêng**:

1. **Phân giải tên**: client cố chuyển tên `web` thành một hoặc nhiều địa chỉ IP có thể định tuyến trong mạng mà container tham gia.
2. **Kết nối ứng dụng**: client mở kết nối TCP tới địa chỉ vừa nhận ở **port 80**; tiến trình web phải lắng nghe trên interface phù hợp và chấp nhận request.

```mermaid
flowchart LR
    Client["Container probe\nmạng app_net"] --> Resolver["Docker embedded DNS\nphân giải tên web"]
    Resolver --> Record["IP của web\ntrên app_net"]
    Client --> TCP["TCP tới IP:80"]
    Record --> TCP
    TCP --> Web["Container web\nứng dụng lắng nghe :80"]
```

Nếu **DNS không tìm thấy tên**, request thường lỗi trước khi thử kết nối. Nếu **DNS tìm được IP nhưng cổng không lắng nghe**, lỗi thường là `connection refused` hoặc timeout tùy tình huống. Nếu TCP kết nối được mà HTTP vẫn lỗi, cần xem ứng dụng, URL/path, quyền, TLS hoặc dependency khác.

Câu hỏi trọng tâm của bài: **“Client và đích có thực sự cùng tham gia một Docker network cho phép chúng tìm nhau theo tên không?”**

### 2.1. DNS không phải cơ chế mạng duy nhất

Có thể truy cập container bằng IP nếu hai bên có đường đi phù hợp, nhưng IP container **không phải định danh ổn định** để lưu cứng. Ngoài DNS, một kết nối còn phụ thuộc mạng ảo, route, firewall/policy, port, tiến trình lắng nghe và giao thức.

DNS nội bộ giải bài toán **tên ↔ địa chỉ**, không tự mở port, không thay cấu hình `listen` của ứng dụng, không xác thực TLS, không cấp quyền đăng nhập database và không tự bảo đảm tải cân bằng hay độ sẵn sàng.

## 3. Default bridge khác user-defined bridge về DNS như thế nào?

Docker Engine trên Linux thường có network tên `bridge` (default bridge). Tuy nhiên, nếu muốn hai container **tự phân giải nhau bằng tên** một cách rõ ràng, cách khuyến nghị là tạo **user-defined bridge network**.

| Tiêu chí | Default `bridge` | User-defined `bridge` |
| --- | --- | --- |
| Ví dụ kết nối | `docker run --network bridge ...` hoặc dùng mặc định | `docker network create team-net` rồi `--network team-net` |
| Tự phân giải container name qua DNS nội bộ | **Không có cơ chế tự động như user-defined** | **Có**, với tên/alias trong phạm vi mạng |
| Container giao tiếp bằng IP | Có thể, nếu kết nối mạng cho phép | Có thể |
| Thêm/bớt container vào mạng | Mô hình cấu hình hạn chế hơn; nên dùng mạng riêng | Có `docker network connect`/`disconnect` |
| Phạm vi phân đoạn dịch vụ | Mọi container sử dụng bridge mặc định cùng mạng chung | Có thể tạo nhiều mạng cho từng nhóm |
| Khuyến nghị cho ứng dụng nhiều service | Không nên dựa vào tên container tự động | **Ưu tiên** user-defined networks/Compose networks |

**Lưu ý lịch sử:** Legacy `--link` từng hỗ trợ một số cách khám phá tên trên default bridge, nhưng không phải thiết kế mới được khuyến nghị. Với hệ thống hiện đại, dùng **user-defined networks** và DNS nội bộ thay vì `--link` hoặc sửa `/etc/hosts` bằng tay.

### 3.1. Tạo network riêng

```bash
docker network create --driver bridge dns-lesson-net
docker network inspect dns-lesson-net
```

Lệnh tạo network tạo **một đối tượng Docker network mới** trong daemon được kết nối; không liên quan trực tiếp tới mạng của laptop nếu CLI đang trỏ daemon từ xa. Network này có thể có subnet/gateway riêng do Docker quản lý.

Nếu mạng `dns-lesson-net` đã tồn tại, lệnh tạo lại sẽ lỗi; không xóa network cũ khi chưa chắc nó thuộc bài lab. Nếu làm việc trên host dùng chung, nên chọn tên tiền tố lab đủ riêng và kiểm tra `docker network ls` trước.

### 3.2. Vì sao nên dùng network riêng cho từng nhóm dịch vụ?

Giả sử có hệ thống:

```mermaid
flowchart TD
    Browser["Trình duyệt/host"] --> Front["Frontend\nfront_net"]
    Front --> API["API\nfront_net + data_net"]
    API --> DB["Database\ndata_net"]
    Other["Container thuộc mạng khác"] -. "Không tự dùng DNS name db" .-> DB
```

Nếu frontend chỉ tham gia `front_net`, database chỉ tham gia `data_net`, và API là service được kết nối **cả hai**, thì:

- Frontend có thể tìm `api` trên `front_net`.
- API có thể tìm `db` trên `data_net`.
- Frontend **không tự động** phân giải `db` hoặc trực tiếp kết nối database qua network `data_net`, vì hai bên không có mạng chung.
- API là tiến trình ứng dụng có quyền kết nối hai mạng; điều này không đồng nghĩa Docker tự động biến API thành router/L3 forwarding giữa hai mạng.

Đây là phân tách theo **nhu cầu giao tiếp**, hữu ích cho nguyên tắc least privilege. Tuy vậy, có mạng chung cũng không đủ chứng minh dịch vụ được phép truy cập dữ liệu; authentication, authorization và TLS vẫn quan trọng.

## 4. Docker embedded DNS hoạt động ở đâu?

Trên **user-defined Docker networks** hỗ trợ discovery, Docker cung cấp bộ phân giải DNS nội bộ cho container. Trong môi trường Linux container thông thường, địa chỉ resolver được thể hiện là `127.0.0.11` trong `/etc/resolv.conf` của container:

```bash
# Chỉ cần chạy trên môi trường lab.
docker run --rm --network dns-lesson-net \
  busybox:1.36 cat /etc/resolv.conf
```

Bạn có thể thấy:

```text
nameserver 127.0.0.11
```

Đây là **dạng output minh họa**, không phải yêu cầu mọi môi trường/version đều phải có nội dung y hệt. Các dòng `search`, `options` và cách daemon/rootless/host network cấu hình DNS có thể khác nhau.

### 4.1. `127.0.0.11` không phải DNS public

`127.0.0.11` là địa chỉ loopback đặc biệt được Docker dùng cho embedded DNS **bên trong network namespace của container**, không phải máy chủ DNS public để cấu hình trên laptop. Docker có thể trả lời tên container/alias thuộc các user-defined networks mà container client tham gia.

Đối với tên ngoài Docker như `example.org`, DNS nội bộ thường **chuyển tiếp** truy vấn không thuộc tên nội bộ tới DNS upstream được daemon/container cấu hình, nếu policy và network cho phép. Embedded DNS không bảo đảm container có Internet hoặc mọi upstream đều reachable.

### 4.2. Cấu hình DNS upstream khác service discovery nội bộ

Các tùy chọn như `--dns` hoặc cấu hình `dns:` của Compose ảnh hưởng đến DNS servers cho truy vấn tên bên ngoài theo cơ chế Docker/driver. Chúng **không tạo network chung** giữa hai container, và không phải giải pháp khi service name `db` không tồn tại trong mạng client đang tham gia.

Tương tự, `--dns-search` hay `--dns-opt` có thể tác động cách client resolver thử tên; nó không cấp thêm kết nối mạng. Khi gỡ lỗi, phải phân biệt **tên Docker service nội bộ** với **FQDN bên ngoài**.

### 4.3. `/etc/hosts` khác dynamic Docker DNS

Docker cũng tạo `/etc/hosts` trong container để quản lý hostname/loopback và có thể thêm mục từ `--add-host` hoặc Compose `extra_hosts`. Tuy nhiên, file này **không phải danh sách cập nhật động của tất cả service** như DNS được Docker cung cấp.

```bash
docker run --rm --network dns-lesson-net \
  busybox:1.36 cat /etc/hosts
```

Một entry tĩnh từ `--add-host myserver:192.0.2.10` chỉ tạo mapping hostname/IP ở container đó. Nó **không** nối container vào `myserver` network, không bảo đảm IP còn đúng sau redeploy và không tự mở route/cổng kết nối.

## 5. Tên container, tên service và network alias

Docker cho phép nhiều loại tên; chúng có phạm vi và vòng đời khác nhau.

| Loại tên | Ví dụ | Được dùng như thế nào? |
| --- | --- | --- |
| Container name | `dns-lesson-web` | Có thể phân giải từ container cùng user-defined network khi Docker hỗ trợ |
| Compose service name | `web`, `api`, `db` | Cách đặt địa chỉ khuyến nghị giữa services **cùng Compose network** |
| Network alias | `backend`, `database-ro` | Tên phụ cho endpoint **trong từng network** cụ thể |
| Container hostname | `hostname: worker-01` | Tên host bên trong container; không nên giả định tự tạo alias tìm được trên mọi network |
| Hostname tĩnh từ `extra_hosts` | `legacy-db` | Mapping IP tĩnh trong `/etc/hosts` của container đã cấu hình |
| Public DNS name | `api.example.com` | Phân giải qua DNS bên ngoài, chịu DNS upstream/route/firewall khác |

### 5.1. Name scope: phải có mạng chung

Giả sử container `web` tham gia network `frontend` còn `db` tham gia network `backend`. Một container `client` chỉ ở `frontend` có thể phân giải `web`, nhưng không tự nhận DNS record `db` thuộc mạng `backend`.

Nếu muốn `client` tìm `db`, cần một thiết kế mạng có **shared network** được phép, hoặc cung cấp endpoint thông qua gateway/proxy/service khác. Không “chữa lỗi DNS” bằng cách thêm IP tĩnh vào `/etc/hosts` để vượt qua ranh giới mạng không phù hợp.

### 5.2. Network alias chỉ có ý nghĩa trên network được gắn

Ví dụ một container có tên `api-service` và alias `backend` trên network `app_net`. Các container khác **cùng app_net** có thể dùng `backend` như một tên để tìm endpoint đó. Nhưng một container chỉ ở `isolated_net` không tự phân giải `backend`.

Tương tự, một container kết nối hai mạng có thể có **alias khác nhau cho từng mạng**. Điều này hữu ích khi cùng một service xuất hiện dưới các vai trò logic khác nhau, nhưng cần thiết kế alias tránh gây nhầm lẫn.

### 5.3. Không dựa vào alias trùng tên để chọn container chính xác

Có thể có nhiều endpoint cùng đăng ký một alias trên cùng network. Docker có thể trả về nhiều địa chỉ hoặc chọn các record tương ứng, nhưng **không bảo đảm thứ tự ổn định hoặc health-aware load balancing** cho mọi chế độ network. Nếu cần routing dựa trên health, session affinity, retry, TLS hoặc policy phức tạp, hãy dùng load balancer/service mesh/proxy phù hợp.

Đặc biệt, hai Compose projects cùng nối vào một external network và cùng dùng alias `api` có thể tạo **xung đột tên** không rõ ràng. Nên đặt tên dịch vụ/alias theo phạm vi đã quản trị, tránh coi service name là namespace toàn cục.

## 6. Lab Docker CLI: cùng network thì tìm được tên, khác network thì không

Bài thực hành này sử dụng hai mạng `bridge` do bạn tự tạo, một container `nginx` làm web server và các container `busybox` ngắn hạn làm client. Không cần viết Dockerfile, không bind mount, không publish cổng ra host và không truy cập dữ liệu ứng dụng thật.

### 6.1. Xác nhận Docker context và tạo mạng

```bash
docker context ls
docker version
docker network ls

# Nếu đã tạo dns-lesson-net ở mục 3, không tạo lại.
docker network create --driver bridge dns-lesson-net
docker network create --driver bridge dns-lesson-isolated
```

Các lệnh `network create` tạo mạng trong **Docker Engine đang kết nối**. Nếu tên đã tồn tại, kiểm tra bằng `docker network inspect`; không xóa mạng của người khác vì lệnh tạo báo trùng.

### 6.2. Chạy web container trên mạng chính

```bash
docker run -d --rm \
  --name dns-lesson-web \
  --network dns-lesson-net \
  nginx:alpine
```

Image `nginx:alpine` thường chạy Nginx lắng nghe trên **port 80 bên trong container**. Lệnh không có `-p`, vì client sẽ truy cập **từ cùng Docker network**.

```bash
docker ps --filter name=dns-lesson-web
docker network inspect dns-lesson-net
```

Nếu Nginx không khởi động, kiểm tra `docker logs dns-lesson-web` trước khi thử DNS/HTTP. Nếu container name đã có, chọn tên lab khác hoặc xác minh quyền sở hữu; không buộc xóa một container ngoài bài học.

### 6.3. Phân giải tên từ client cùng mạng

```bash
docker run --rm \
  --network dns-lesson-net \
  busybox:1.36 nslookup dns-lesson-web
```

Kết quả thường gồm một địa chỉ IP thuộc subnet `dns-lesson-net`. IP có thể thay đổi sau khi tạo lại web container, nhưng **tên `dns-lesson-web`** có thể tiếp tục phân giải miễn là container/endpoint tương ứng có mặt trên mạng.

Thử HTTP qua tên:

```bash
docker run --rm \
  --network dns-lesson-net \
  busybox:1.36 wget -qO- http://dns-lesson-web:80
```

Kết quả mong đợi là HTML trang Nginx mặc định. Tại đây:

- `dns-lesson-web` là **hostname do Docker DNS giải quyết trong mạng**.
- `80` là cổng container Nginx lắng nghe.
- Không cần `docker run -p 8080:80` để hai container trên cùng mạng trò chuyện.

### 6.4. Cố ý kiểm tra từ một network khác

```bash
# Thử nghiệm dự kiến không tìm thấy tên nội bộ từ mạng tách biệt.
docker run --rm \
  --network dns-lesson-isolated \
  busybox:1.36 nslookup dns-lesson-web
```

Thông thường truy vấn không nhận được bản ghi Docker DNS nội bộ cho `dns-lesson-web`, vì client không tham gia `dns-lesson-net`. Công cụ `nslookup` có thể trả mã thoát khác 0: đây là **kết quả dự kiến của bài kiểm tra cô lập**.

**Ngoại lệ cần hiểu:** Nếu một DNS upstream ngoài Docker tình cờ phân giải được chính chuỗi tên ấy, một công cụ có thể hiện IP bên ngoài. Điều đó **không chứng minh** container đã tham gia mạng của web. Phải kiểm tra địa chỉ IP và network membership, không kết luận chỉ từ việc `nslookup` in ra một địa chỉ.

Một client nằm ở default bridge cũng không được tự động cấp cơ chế tìm container name của `dns-lesson-net`:

```bash
docker run --rm \
  --network bridge \
  busybox:1.36 nslookup dns-lesson-web
```

Đừng chuyển toàn bộ dịch vụ sang default bridge chỉ vì muốn “một mạng chung”. Hãy khai báo chính xác network thực sự cần chia sẻ.

### 6.5. Đọc metadata kết nối mạng

```bash
docker inspect --format \
  '{{json .NetworkSettings.Networks}}' dns-lesson-web

docker network inspect \
  --format '{{json .Containers}}' \
  dns-lesson-net
```

`.NetworkSettings.Networks` của container cho thấy các network endpoint, IP và aliases liên quan. `docker network inspect` cho thấy cấu hình network và những container đang kết nối theo driver/phiên bản.

Khi điều tra, đối chiếu cả hai phía: **client có tham gia network nào** và **server có tham gia network nào**. Một network cùng subnet hoặc tên na ná **không đồng nghĩa** hai container đang ở chung một Docker network.

### 6.6. Thử thêm network alias trên một mạng mới

Sau khi đã chạy `dns-lesson-web`:

```bash
docker network create --driver bridge dns-lesson-extra

# Gắn container web đang chạy vào mạng thứ hai,
# với alias chỉ có ý nghĩa trên dns-lesson-extra.
docker network connect \
  --alias private-web \
  dns-lesson-extra \
  dns-lesson-web

docker run --rm \
  --network dns-lesson-extra \
  busybox:1.36 nslookup private-web

docker run --rm \
  --network dns-lesson-extra \
  busybox:1.36 wget -qO- http://private-web:80
```

Alias `private-web` được đăng ký **trên `dns-lesson-extra`**. Client chỉ ở `dns-lesson-net` không tự được cấp alias đó chỉ vì cả hai network cùng chứa một container web:

```bash
# Dự kiến alias private-web không thuộc scope mạng này.
docker run --rm \
  --network dns-lesson-net \
  busybox:1.36 nslookup private-web
```

Container web giờ có **hai network endpoints**. Docker không tự động biến nó thành router hoặc DNS server cho toàn bộ các network khác.

### 6.7. Dọn đối tượng đúng phạm vi bài lab

Sau khi đã xong, chỉ dọn những container và network **bạn vừa tạo**:

```bash
docker stop dns-lesson-web
docker network rm dns-lesson-extra
docker network rm dns-lesson-isolated
docker network rm dns-lesson-net
```

Container được chạy với `--rm` sẽ tự xóa sau khi dừng. Nếu network báo `has active endpoints`, nghĩa là còn container kết nối: **kiểm tra `docker network inspect` rồi xác định quyền sở hữu**, không dùng lệnh cưỡng bức xóa tài nguyên đang phục vụ workload khác.

Không dùng `docker network prune` hoặc `docker system prune` để dọn một lab nhỏ trên máy dùng chung.

## 7. Trong Docker Compose, tên service là địa chỉ nội bộ ưu tiên

Docker Compose thường tạo một **user-defined network mặc định** cho project khi service không khai báo `networks` riêng. Các service cùng network đó có thể truy cập nhau bằng **service name**, không cần biết IP container được cấp.

### 7.1. Một Compose project nhỏ có web và client

Tạo `compose.yaml` trong một thư mục lab riêng:

```yaml
services:
  web:
    image: nginx:alpine

  probe:
    image: busybox:1.36
    command: ["sh", "-c", "sleep 3600"]
```

Khởi tạo:

```bash
docker compose config
docker compose up -d
docker compose ps
```

Compose thường tạo network tên gần dạng `<project>_default` (tên chính xác phụ thuộc project name và cấu hình). Container web và probe cùng tham gia network này.

Từ container `probe`:

```bash
docker compose exec probe nslookup web
docker compose exec probe wget -qO- http://web:80
```

**Tên `web` là service name Compose**, không phải IP cố định và cũng không cần trùng với một `container_name` thủ công. Đây là cách thường được khuyến nghị trong cấu hình kết nối container nội bộ.

Dọn riêng project lab sau khi thử:

```bash
docker compose down
```

`docker compose down` thông thường xóa các container và network do project này tạo. Tránh thêm `--volumes` nếu không chủ động muốn xóa các volume do project quản lý. Nếu cùng thư mục/project name đang được ứng dụng khác dùng, không chạy `down` trước khi xác nhận phạm vi.

### 7.2. Không nhất thiết phải đặt `container_name`

Với Compose, service `web` có thể được Docker đặt tên container thực tế gồm project/service/index. Các tên container có thể thay đổi sau `up --force-recreate`, và nhiều bản sao cùng service có thể tồn tại khi scale.

Ứng dụng khác trong Compose nên dùng:

```text
http://web:80
```

thay vì cố đoán tên như `project-web-1` hoặc chép IP từ `docker inspect`. Đặt `container_name` cố định không cần thiết còn có thể gây xung đột và hạn chế khả năng scale service của Compose.

### 7.3. Khi service đổi IP sau recreate

Ví dụ bạn cập nhật image web và chạy lại `docker compose up -d`, Compose có thể tạo container web mới với IP khác nhưng **service name `web` vẫn là điểm khám phá logic** trên network.

Client không nên cache IP vô thời hạn; cách xử lý kết nối tới service đã bị thay còn phụ thuộc DNS TTL, cache resolver của ngôn ngữ lập trình và connection pools. Khi kết nối cũ bị đóng, ứng dụng cần retry/re-resolve phù hợp thay vì giữ một socket tới địa chỉ đã mất.

## 8. Compose custom networks: service nào được phép tìm service nào?

Với ứng dụng có nhiều nhóm mạng, khai báo `networks` để phản ánh đúng sơ đồ kết nối.

### 8.1. Ví dụ cô lập service ở hai mạng

Nếu đã làm lab ở mục 7, hãy chạy `docker compose down` cho project thử nghiệm, rồi **thay** nội dung `compose.yaml` bằng ví dụ sau, không ghép hai cấu hình vào một file.

```yaml
services:
  web:
    image: nginx:alpine
    networks:
      frontend:
        aliases:
          - public-web

  probe:
    image: busybox:1.36
    command: ["sh", "-c", "sleep 3600"]
    networks:
      - frontend

  isolated:
    image: busybox:1.36
    command: ["sh", "-c", "sleep 3600"]
    networks:
      - backend

networks:
  frontend:
  backend:
```

Sơ đồ:

```mermaid
flowchart LR
    Probe["probe"] --> Front["frontend network"]
    Web["web\nalias public-web"] --> Front
    Iso["isolated"] --> Back["backend network"]
    Front -. "Không tự động phân giải tên qua mạng khác" .-> Back
```

Trong cùng thư mục chỉ có một file Compose lab này, thử:

```bash
docker compose config
docker compose up -d

docker compose exec probe nslookup web
docker compose exec probe nslookup public-web
docker compose exec probe wget -qO- http://public-web:80

# Thử nghiệm thường thất bại vì isolated không tham gia frontend.
docker compose exec isolated nslookup web
```

Kết quả mong đợi:

- `probe` phân giải được cả `web` và alias `public-web`; HTTP kết nối thành công.
- `isolated` **không được Docker DNS cấp record của web từ frontend network**, vì nó chỉ ở backend.
- Trong một số môi trường có DNS upstream đặc biệt, truy vấn tên trùng với tên bên ngoài có thể tạo output không mong đợi; xác nhận thêm network membership thay vì suy diễn từ một lệnh đơn.

Sau lab, dùng `docker compose down` chỉ trên project thử nghiệm.

### 8.2. Container/service tham gia hai mạng

Trong hệ thống ba tầng, API có thể cần frontend và backend cùng lúc:

```yaml
services:
  web:
    image: nginx:alpine
    networks:
      - frontend

  api:
    image: example/api:1.0
    networks:
      - frontend
      - backend

  db:
    image: postgres:17-alpine
    networks:
      - backend

networks:
  frontend:
  backend:
```

**Đây là sơ đồ cấu trúc, không phải stack chạy được nguyên văn:** `example/api:1.0` là image giả định, PostgreSQL còn cần thông tin khởi tạo/secret và data volume phù hợp. Không dùng cấu hình này để triển khai production khi chưa hoàn thiện credential, persistence và healthcheck.

Từ `web`, tên `api` thuộc `frontend` có thể phân giải; từ `api`, tên `db` thuộc `backend` có thể phân giải. `web` không cần trực tiếp nhìn thấy `db`. Khi một service tham gia nhiều network, Docker DNS có thể trả lời các tên mà client được phép thấy trên những mạng nó kết nối.

### 8.3. Network alias trong Compose là network-scoped

```yaml
services:
  api:
    image: example/api:1.0
    networks:
      frontend:
        aliases:
          - public-api
      backend:
        aliases:
          - internal-api

networks:
  frontend:
  backend:
```

Ở đây `public-api` chỉ dành cho các client cùng `frontend`, còn `internal-api` chỉ dành cho client cùng `backend`. Một client tham gia cả hai có thể nhìn thấy cả hai alias, nhưng Docker không bắt buộc trả một địa chỉ duy nhất khi nhiều endpoints/aliases trùng tên.

### 8.4. Compose default network và custom networks không tự trộn

Nếu một service khai báo rõ `networks: [frontend]` còn một service khác **không** khai báo `networks`, Compose sẽ gắn service thứ hai vào **default network** của project, không mặc nhiên gắn thêm vào `frontend`.

Do đó, hai service có thể ở **cùng Compose project nhưng không có network chung**. Khi gặp lỗi `no such host`, không dừng ở việc “hai service nằm trong cùng file Compose”; hãy kiểm tra chính xác `docker compose config` và network attachments của từng container.

## 9. DNS name, container port, host port và localhost khác nhau

Một lỗi rất phổ biến là service trong container cố gọi `http://localhost:8080` vì host máy tính truy cập ứng dụng bằng port 8080. Trong network namespace của container, `localhost` / `127.0.0.1` thường là **chính container đang gọi**, không phải container web và không phải Docker host.

### 9.1. Ví dụ publish port

```yaml
services:
  web:
    image: nginx:alpine
    ports:
      - "127.0.0.1:8080:80"

  probe:
    image: busybox:1.36
    command: ["sh", "-c", "sleep 3600"]
```

Trong cấu hình này:

| Nơi gửi request | URL phù hợp | Vì sao? |
| --- | --- | --- |
| Từ **container `probe`** cùng Compose network | `http://web:80` | Docker DNS giải `web`, port 80 là **container port** |
| Từ **Docker host** hỗ trợ mapping này | `http://127.0.0.1:8080` | Port 8080 của host được publish tới port 80 container |
| Từ **container `probe`** gọi `http://localhost:8080` | **Không đúng** để truy cập web | `localhost` là network namespace của probe |
| Từ service ở network khác chỉ biết `web` | Thường không giải được tên | Không có Docker network chung để discovery |

Cú pháp `127.0.0.1:8080:80` giới hạn publish port ở loopback host (trong các điều kiện/version hỗ trợ). Đây là mẫu **an toàn hơn** khi chỉ cần host local thử nghiệm, nhưng các chi tiết Docker Desktop, host routing, network gateway và policy có thể ảnh hưởng khả năng truy cập; vẫn cần review cấu hình firewall và runtime.

### 9.2. Không cần publish port cho giao tiếp nội bộ

Hai container trên cùng user-defined network có thể kết nối tới **cổng lắng nghe bên trong container** mà không cần khai báo `ports`. `EXPOSE` trong Dockerfile hoặc `expose` trong Compose là thông tin/documentation/metadata; nó **không phải firewall rule** và không thay thế việc ứng dụng thực sự lắng nghe.

Mặt khác, khai báo `ports` không tự tạo bản ghi DNS cho một container vốn không chia sẻ mạng với client. Host publishing và service discovery là hai chuyện khác nhau.

### 9.3. Ứng dụng phải lắng nghe ở interface phù hợp

Nếu ứng dụng trong web container chỉ bind `127.0.0.1:8080` **bên trong chính web container**, client ở container khác thường không thể kết nối tới IP network của web ở cổng 8080, kể cả DNS `web` đã phân giải đúng.

Trong môi trường container, ứng dụng cần lắng nghe trên interface/địa chỉ thích hợp, thường là `0.0.0.0:8080` khi phải nhận kết nối từ container khác. Không nhầm `0.0.0.0` của tiến trình trong container với việc tự publish cổng đó ra Internet: ranh giới host exposure còn phụ thuộc `ports`, các network attachments và policy.

### 9.4. Hostname của Docker host không phải Compose service name

`host.docker.internal` thường dùng cho mục đích truy cập dịch vụ **trên host** ở một số môi trường Docker Desktop hoặc khi được cấu hình hỗ trợ. Nó không thay thế `web`/`api` trên Compose network. Trên Linux Engine thuần, tính khả dụng và cách cấu hình hostname này có thể khác; không nên mặc định ở mọi hệ thống.

Nếu cần một container nói chuyện với service khác trong Compose, ưu tiên `http://ten-service:container-port` khi cả hai thuộc network thích hợp, thay vì vòng qua host-published port.

## 10. DNS discovery không đồng nghĩa service đã sẵn sàng

Tên service có thể phân giải thành công trước khi ứng dụng đã mở port hoặc hoàn tất khởi tạo. Ví dụ database container bắt đầu chạy nhưng vẫn còn thực hiện recovery, tạo schema hoặc đọc file cấu hình; client tìm được hostname `db` nhưng kết nối ban đầu vẫn thất bại.

### 10.1. Phân biệt bốn trạng thái

| Trạng thái | Điều nó xác nhận | Điều nó chưa xác nhận |
| --- | --- | --- |
| Có endpoint trong Docker network | Container được nối vào một network | Service đã lắng nghe đúng port |
| `nslookup db` thành công | Tên phân giải được từ client đang thử | TCP/UDP port đích mở, app đã ready |
| TCP connect thành công | Có tiến trình/phần mềm nhận kết nối | Giao thức/đăng nhập/truy vấn nghiệp vụ thành công |
| Healthcheck ứng dụng thành công | Một phép kiểm tra được thiết kế báo trạng thái tốt | Mọi dependency/tình huống nghiệp vụ đều bảo đảm 100% |

**Ví dụ lỗi kinh điển:** backend khởi động và truy cập `http://api:8080`; DNS trả IP nhưng API chưa listen. Bắt lỗi “connection refused” là vấn đề readiness/network port, không nên giải bằng cách hard-code IP container.

### 10.2. `depends_on` chỉ là cơ chế thứ tự, không phải DNS router

Trong Compose, khai báo:

```yaml
services:
  api:
    image: example/api:1.0
    depends_on:
      - db

  db:
    image: example/database:1.0
```

giúp Compose điều phối **thứ tự tạo/start** của service phụ thuộc theo semantics hỗ trợ; nó **không tự bảo đảm database đã sẵn sàng nhận truy vấn**. Hai image ở trên chỉ là placeholder về cấu trúc, không chạy nguyên văn.

Nếu cần chờ readiness ở lúc khởi tạo, Compose hỗ trợ điều kiện theo `healthcheck` trên những phiên bản phù hợp. Ví dụ ở dạng mẫu:

```yaml
services:
  web:
    image: nginx:alpine
    healthcheck:
      test: ["CMD-SHELL", "wget -q -O /dev/null http://127.0.0.1:80/"]
      interval: 5s
      timeout: 2s
      retries: 5

  probe:
    image: busybox:1.36
    command: ["sh", "-c", "sleep 3600"]
    depends_on:
      web:
        condition: service_healthy
```

Cơ chế trên yêu cầu `web` có healthcheck được thực thi thành công trước khi Compose khởi tạo service phụ thuộc theo điều kiện. Công cụ `wget` phải có sẵn trong image web được dùng; image/tag thay đổi có thể làm healthcheck cần chỉnh sửa. Cách kiểm tra thực tế phải phù hợp ứng dụng, chứ không mặc định endpoint `/` phản ánh mọi dependency.

**Quan trọng:** Ngay cả khi khởi động có readiness gate, một service vẫn có thể trở nên unhealthy sau đó. Ứng dụng client nên có **timeout, retry có giới hạn, backoff** và cơ chế reconnect; không giả định DNS hay `depends_on` tự bảo đảm kết nối vĩnh viễn.

### 10.3. IP thay đổi khi recreate: đừng cache mãi

Khi container được thay thế, địa chỉ của endpoint có thể thay. DNS logic service name có thể cập nhật theo endpoint mới, nhưng:

- Ứng dụng có thể lưu IP trong cache/resolver quá lâu.
- HTTP client hoặc database connection pool có thể giữ một kết nối TCP cũ.
- Một tiến trình có thể chỉ phân giải DNS một lần lúc khởi động.
- Nhiều service replicas có thể tạo nhiều bản ghi; thứ tự trả về không phải cam kết routing ổn định.

Do đó, chiến lược đúng là **dùng tên service**, cấu hình cache phù hợp với runtime của ngôn ngữ/framework, đóng/bỏ kết nối hỏng và thử phân giải lại. Không sửa file `/etc/hosts` bằng IP vừa đọc được từ một lần `docker inspect` để “ổn định” kết nối.

### 10.4. Khi scale service, DNS không phải load balancer đầy đủ

Compose có thể tạo nhiều bản sao của một service nếu cấu hình/driver cho phép, ví dụ:

```bash
# Ví dụ trên project có service web và không đặt container_name cố định.
docker compose up -d --scale web=2
```

Các endpoint `web` có thể được DNS trả về như nhiều địa chỉ tùy cơ chế network và phiên bản Docker. Tuy nhiên, DNS resolution **không bảo đảm** lựa chọn endpoint khỏe mạnh, cân bằng yêu cầu công bằng, session affinity, retry hoặc bảo vệ kết nối cũ. Với production cần availability/load balancing rõ ràng, cân nhắc reverse proxy/load balancer hoặc nền tảng orchestration tương ứng.

Nếu service publish một host port cố định, scale nhiều replica có thể gặp **xung đột host port**; cần thay thiết kế exposure qua proxy/ingress thay vì giả định Compose tự cho cả hai nghe cùng host:port.

## 11. Chẩn đoán lỗi DNS nội bộ theo thứ tự

Một lỗi “không gọi được service” cần được tách thành ba nhóm: **không có record DNS**, **không có đường đi/port**, và **ứng dụng không phục vụ**.

### 11.1. Quy trình kiểm tra theo lớp

**Bước 1 — Kiểm tra Docker daemon, service và network.** Đừng giả định Docker CLI và service đang nằm trên cùng daemon chỉ vì dùng cùng một terminal.

```bash
docker context ls
docker version
docker network ls
docker ps
```

Nếu dùng Compose:

```bash
docker compose config
docker compose ps
```

**Bước 2 — Xác minh client và đích có mạng chung.** Với container cụ thể:

```bash
docker inspect \
  --format '{{json .NetworkSettings.Networks}}' \
  dns-lesson-web

docker network inspect dns-lesson-net
```

Với Compose, tìm tên container thực tế bằng `docker compose ps` rồi kiểm tra network attachments. Nếu hai bên không chung network, sửa **cấu hình network**, không thêm DNS server bên ngoài để thử may rủi.

**Bước 3 — Kiểm tra resolver và tên từ bên trong client.**

```bash
# Với Compose project có service probe và web:
docker compose exec probe cat /etc/resolv.conf
docker compose exec probe nslookup web
```

`nslookup` giúp kiểm tra DNS trực tiếp. Một số ứng dụng dùng resolver/`/etc/hosts` khác nhau, nên kết quả `nslookup` và cách thư viện phân giải tên trong ứng dụng có thể khác khi có static hosts entries hoặc cache.

**Bước 4 — Kiểm tra kết nối tới cổng trong container.**

```bash
docker compose exec probe wget -qO- http://web:80
```

Nếu DNS ra IP nhưng HTTP báo refused/timeout, tìm hiểu web process đang listen ở đâu, container port có đúng không, network/firewall có cho đi qua không, app đã sẵn sàng chưa.

**Bước 5 — Kiểm tra ứng dụng và log.**

```bash
docker compose logs --tail=100 web
docker compose ps
```

Nếu dùng container độc lập, có thể dùng `docker logs dns-lesson-web`. Log ứng dụng giúp phân biệt lỗi startup, thiếu config, crash loop, TLS hoặc dependency.

**Bước 6 — Kiểm tra cache, thời điểm recreate và alias.** Nếu vừa thay container hoặc thay mạng, thử query mới, kiểm tra record IP, xung đột alias và cách app giữ connection pool.

### 11.2. Bảng triệu chứng → nguyên nhân

| Triệu chứng | Nghi vấn chính | Kiểm tra/sửa |
| --- | --- | --- |
| `lookup web on 127.0.0.11:53: no such host` | Service name không có trên network client, service chưa có endpoint hoặc gõ sai tên | `docker compose config`, `network inspect`, service/aliases |
| `nslookup db` lỗi từ frontend | Frontend không cùng network với db | Xem topology, chỉ nối các service thực sự cần giao tiếp |
| Hai service cùng Compose file nhưng không phân giải được | Một service dùng default, một service dùng network riêng | Kiểm tra `services.*.networks` và default network |
| Cùng mạng mà `nslookup` không thấy alias | Alias khai báo trên network khác hoặc container chưa recreate | `docker inspect` endpoints, alias per-network |
| `nslookup web` thành công, `wget` refused | Ứng dụng chưa listen hoặc bind `127.0.0.1` trong container | Kiểm tra listening address/port, healthcheck, logs |
| DNS thành công nhưng request timeout | Firewall/route, kết nối treo, backend quá tải hoặc port sai | Kiểm tra TCP path, resource, logs và timeout |
| Từ host truy cập `localhost:8080` được, từ container thì không | `localhost` trong client container là chính client | Dùng `http://web:80` trên network chung |
| Truy cập `web:8080` không được khi publish `8080:80` | Dùng **host port** thay vì **container port** | Dùng `web:80`; host dùng `127.0.0.1:8080` |
| `127.0.0.11` xuất hiện nhưng DNS ngoài Internet lỗi | Không có upstream/egress, DNS policy hoặc proxy bị hạn chế | Kiểm tra daemon DNS/upstream và network/firewall; không suy service discovery hỏng |
| Tên resolve đến IP lạ | Trùng alias, network khác, DNS upstream hoặc stale cache | Xem record và network attachment, tránh tên quá chung |
| Kết nối đứt sau recreate | Client giữ IP/socket cũ | Retry/re-resolve, timeout và lifecycle handling |
| `docker compose exec probe` không chạy | Service probe chưa chạy hoặc đã thoát | `docker compose ps`, start đúng service, xem log |
| Service khởi động theo `depends_on` mà vẫn kết nối DB lỗi | Startup order không phải readiness | Healthcheck gate và retry/backoff |
| DNS nội bộ không hoạt động với default `bridge` | Không tự động giải container name như mạng do người dùng tạo | Chuyển sang user-defined bridge |
| Container dùng `network_mode: host` nhưng không resolve `web` | Không tham gia Compose user-defined network DNS scope | Dùng đúng network mode/topology; host mode có DNS khác |
| Có record DNS nhưng HTTP trả 401/403/500 | Đây là lỗi auth/ứng dụng, không phải phân giải tên | Xem service logs, credentials và protocol |

### 11.3. Đừng xử lý mọi lỗi bằng cách ghi đè DNS

Các cách sửa dễ gây nợ kỹ thuật:

- Thêm IP container hiện tại vào `extra_hosts` hoặc `/etc/hosts` để “ổn định” service discovery.
- Thêm `--dns=8.8.8.8` khi lỗi thực ra do hai container **không chung network**.
- Publish database ra toàn bộ host interfaces chỉ để frontend gọi được `db`.
- Mặc định mở firewall hoặc dùng `--privileged` khi nguyên nhân là app chưa listen.
- Xóa toàn bộ Docker networks/containers trên host khi một Compose project cấu hình sai `networks`.

Thay vào đó, **xác định đúng tầng xảy ra lỗi** và thay đổi có phạm vi nhỏ nhất có thể kiểm chứng.

## 12. Giới hạn, bảo mật và quyền truy cập qua network

### 12.1. Tên DNS không phải quyền truy cập

Nếu client phân giải được `db` và kết nối tới port 5432, điều đó chỉ cho biết đường mạng cho phép; nó **không có nghĩa** client được phép đọc dữ liệu database. Hệ thống vẫn cần:

- Xác thực người dùng/service và quyền tối thiểu trên database/API.
- Mã hóa kết nối/TLS phù hợp, kiểm tra certificate/hostname khi cần.
- Secrets management; không nhúng password vào image, Compose file công khai hay log.
- Giới hạn kết nối, timeout, rate limiting và audit logs.
- Phân đoạn network theo chức năng và quản trị lifecycle aliases.

**Không coi DNS service name là một danh tính bảo mật có thể dùng thay chứng chỉ hoặc token.** Tên DNS có thể xung đột, thay đổi endpoint hoặc bị cấu hình sai; authentication phải được xác định bằng chính sách riêng.

### 12.2. Kết nối mạng tối thiểu theo chức năng

Một cách bố trí hợp lý cho ứng dụng ba tầng:

| Service | Network nên tham gia | Dịch vụ thường cần tìm |
| --- | --- | --- |
| Frontend / reverse proxy | `frontend` | `api` |
| API | `frontend` và `backend` | `db`, cache hoặc các service nền |
| Database | `backend` | Không cần kết nối vào `frontend` |
| Job worker có nhiệm vụ backend | `backend` | `db`, queue theo nhu cầu |
| Công cụ giám sát | Network chuyên dụng hoặc endpoint thu thập riêng | Chỉ các target telemetry được cho phép |

Không để mọi container cùng `default` network chỉ cho dễ DNS nếu như vậy mở rộng bề mặt truy cập không cần thiết. Nhưng cũng không tách quá mức mà không xác định đường giao tiếp ứng dụng, vì service có thể không tìm thấy dependency.

### 12.3. `internal: true` không phải biện pháp cô lập toàn diện

Compose hỗ trợ:

```yaml
networks:
  backend:
    internal: true
```

Tùy driver, internal network giảm/giới hạn khả năng kết nối ra ngoài mạng đó. **Không đồng nghĩa** service tuyệt đối không có kết nối bên ngoài khi cùng container còn tham gia một network khác có egress, và không thay thế firewall/security policy toàn hệ thống. Tính năng này cũng không tự tạo DNS record cho các service **không tham gia backend**.

### 12.4. Không publish database chỉ để hỗ trợ DNS

Với app và database trên một user-defined network, app có thể dùng `db:5432` khi database lắng nghe đúng interface/port. Không bắt buộc khai báo:

```yaml
ports:
  - "5432:5432"
```

cho database chỉ phục vụ nội bộ. Publish port có thể làm dịch vụ tiếp cận được từ host hoặc các interface khác tùy bind address/firewall, tạo bề mặt tấn công không cần thiết. Chỉ publish khi thật sự có consumer bên ngoài Docker network và có policy bảo vệ rõ ràng.

### 12.5. DNS aliases trùng nhau có thể gây lỗi routing hoặc nhầm dữ liệu

Khi nhiều container chia sẻ alias `db` trên cùng network, client có thể nhận endpoint không mong đợi. Đặc biệt trong external network được nhiều Compose projects dùng chung, tránh alias quá chung như `prod`, `api`, `db` nếu không có quản trị namespace.

Một đường phân tích an toàn là xác định owner của network, các endpoint đang attached và aliases mà Docker ghi nhận; không giả định tên trong Compose file mang tính duy nhất trên toàn host hoặc toàn tổ chức.

## 13. Các chế độ network khác và giới hạn phạm vi Docker DNS

### 13.1. `--network none`

Container có `--network none` không có kết nối Docker network thông thường ngoài loopback; vì vậy không thể dựa vào user-defined network service discovery để truy cập một container khác.

```bash
# Lab ngắn: chỉ xem interface/hosts, không thực hiện kết nối.
docker run --rm --network none busybox:1.36 cat /etc/hosts
```

Nếu cần dùng service discovery nội bộ, phải chọn một network mode thực sự kết nối container vào mạng chung.

### 13.2. `--network host`

Ở chế độ host network trên những nền tảng hỗ trợ, container dùng network stack của host thay vì network namespace bridge riêng. Điều này làm thay đổi semantics của `localhost`, port binding và DNS resolver; nó **không tự tham gia** Compose bridge network để sử dụng service name `web`.

Đừng dùng host mode chỉ để tránh hiểu Docker DNS. Nó làm giảm mức cách ly network và có các hạn chế/phụ thuộc platform, nhất là trên Docker Desktop. Cần cân nhắc security, port collisions và mục tiêu vận hành trước khi sử dụng.

### 13.3. User-defined bridge là phạm vi Docker Engine, không phải toàn bộ cluster

Hai Docker Engines trên hai host khác nhau có thể đều có mạng tên `app_net` nhưng đó **không tự động** là một mạng L2/L3 chung hoặc một DNS namespace dùng chung. Embedded DNS của bridge network cục bộ không biến thành service discovery xuyên host chỉ nhờ mạng trùng tên.

Để kết nối nhiều node, cần giải pháp được thiết kế cho multi-host: registry và endpoint networking đúng kiến trúc, orchestrator như Swarm/Kubernetes, overlay network tương ứng hoặc external service discovery/load balancer. Không áp dụng trực tiếp tất cả quy tắc container name của bridge cho Kubernetes Service DNS.

### 13.4. Swarm overlay có cơ chế discovery riêng

Trong Docker Swarm, service discovery có thể sử dụng **virtual IP (VIP)** hoặc chế độ **DNS round robin** tùy endpoint mode. Khi đó tên **Swarm service** và cách client nhận IP có thể khác với container name trên user-defined bridge.

Bài này tập trung DNS nội bộ của Docker Engine và Docker Compose trên các network phù hợp; nếu triển khai Swarm, cần đọc endpoint mode, overlay network và policy riêng của môi trường, không suy từ một thử nghiệm `docker network create --driver bridge`.

## 14. Bài tập tình huống và thiết kế mạng

### 14.1. Tình huống A — Frontend tìm được API nhưng không thấy database

Compose có ba service: frontend trên network `public`, database trên network `private`, API trên **cả hai**. Frontend gọi `http://api:8080` thành công nhưng `nslookup db` thất bại.

**Câu hỏi:** Đây có phải lỗi không? Nếu frontend không có nhu cầu trực tiếp truy cập database, việc không thấy `db` là **kết quả phù hợp với phân đoạn mạng**. Hãy vẽ sơ đồ và chỉ ra client nào nên kết nối network nào. Vì sao không cần publish database ra host?

### 14.2. Tình huống B — HTTP qua host được nhưng container-to-container không được

Trên host, `curl http://127.0.0.1:8080` thành công với mapping `127.0.0.1:8080:80`. Trong container `probe`, request `http://localhost:8080` bị refused.

**Câu hỏi:** `localhost` của container `probe` đang chỉ đâu? Nếu `probe` và `web` cùng Compose network, URL nào dùng đúng **service name và container port**? Vì sao `EXPOSE 80` trong Dockerfile không phải điều kiện đủ hay cần cho service discovery?

### 14.3. Tình huống C — Đổi container không làm service name đổi

CI tái tạo `api`, IP thay đổi từ địa chỉ cũ sang địa chỉ mới. Một Java client giữ DNS cache lâu và connection pool không tự kết nối lại, gây timeout.

**Câu hỏi:** Vì sao lưu IP không phù hợp với container lifecycle? Bạn sẽ thiết kế timeout/retry và cache/re-resolve thế nào? Khi nào cần kiểm tra TTL, thư viện HTTP hoặc database driver?

### 14.4. Tình huống D — Hai Compose projects chung external network

Project A và B đều định nghĩa alias `api` trên một external network. Sau một đợt deploy, client đôi lúc kết nối sai môi trường.

**Câu hỏi:** Tại sao alias có thể xung đột? Có nên dựa vào thứ tự IP DNS trả về để chọn đúng project không? Đề xuất quy tắc đặt alias có namespace và mạng tách biệt cho môi trường.

### 14.5. Tình huống E — DNS trả IP đúng nhưng ứng dụng không mở port

`nslookup api` thành công nhưng `wget http://api:8080` báo `connection refused`. Log API cho thấy ứng dụng chỉ bind `127.0.0.1:8080` bên trong container.

**Câu hỏi:** Vì sao truy cập bằng container IP không tới loopback-only listener? Cấu hình listen address nào phù hợp khi service cần nhận kết nối từ container khác? Có cần publish port ra host không?

### 14.6. Tình huống F — DNS nội bộ chạy, DNS Internet thất bại

Container nằm trên user-defined bridge và phân giải `web` thành công, nhưng `nslookup example.org` thất bại.

**Câu hỏi:** Sự khác nhau giữa embedded DNS nội bộ và upstream DNS là gì? Cần kiểm tra egress, internal network, DNS upstream, firewall/proxy ở tầng nào? Vì sao thêm Docker service vào `/etc/hosts` không giải quyết vấn đề tên công khai?

## 15. Câu hỏi ôn tập và checklist trước triển khai

### 15.1. Câu hỏi tự kiểm tra

1. Vì sao IP container không nên được lưu cứng trong cấu hình giữa các service?
2. User-defined bridge khác default `bridge` thế nào về container name resolution?
3. Docker embedded DNS thường được thấy ở địa chỉ nào trong Linux container có user-defined network?
4. `127.0.0.11` thuộc DNS public hay resolver nội bộ của Docker?
5. Khi truy vấn tên công khai, Docker có thể sử dụng DNS upstream ra sao?
6. Container name, Compose service name và network alias khác nhau thế nào?
7. Một alias được khai báo trên `frontend` có được tự dùng từ container chỉ ở `backend` không?
8. Hai service cùng file Compose nhưng không cùng network có tự tìm được tên nhau không?
9. Vì sao client ở container không nên gọi `localhost:8080` để tìm service `web`?
10. Trong mapping `8080:80`, client cùng Compose network nên dùng port nào?
11. `EXPOSE` và `ports` có tự kích hoạt DNS service discovery không?
12. App chỉ bind `127.0.0.1` bên trong container có nhận được kết nối từ container khác bằng container IP không?
13. Vì sao `nslookup` thành công chưa chứng minh API/database đã sẵn sàng?
14. `depends_on` và `healthcheck` phục vụ những mục đích nào?
15. Vì sao cần thiết kế retry/re-resolve sau khi container được recreate?
16. Khi scale service, DNS có bảo đảm cân bằng tải theo health và session không?
17. `docker inspect .NetworkSettings.Networks` và `docker network inspect` giúp xác minh điều gì?
18. Vì sao `--dns` không giải quyết lỗi thiếu network chung giữa container?
19. Có thể dùng một user-defined bridge cùng tên trên hai Docker Engines để tự động khám phá service xuyên host không?
20. Vì sao service DNS name không tự thay thế authentication/TLS hoặc network security policy?

### 15.2. Checklist tìm dịch vụ bằng tên đúng mạng

- [ ] Đã xác nhận Docker context và daemon chứa các container cần kết nối.
- [ ] Các service tham gia **ít nhất một user-defined network chung** theo đúng topology.
- [ ] Không dựa vào tính năng tự phân giải tên của default `bridge` hoặc legacy `--link`.
- [ ] Tên client sử dụng là container name/service name/network alias hợp lệ trên mạng client tham gia.
- [ ] Không có alias trùng gây mơ hồ trên external networks hoặc giữa Compose projects.
- [ ] `docker compose config` và `docker network inspect` phản ánh đúng network attachments.
- [ ] `nslookup ten-service` chạy **từ container client**, không chỉ từ host.
- [ ] URL dùng **container port**, không lẫn host-published port và `localhost`.
- [ ] Ứng dụng đích lắng nghe ở interface có thể kết nối từ network.
- [ ] Có readiness/healthcheck phù hợp và retry/reconnect khi service khởi động chậm hoặc bị recreate.
- [ ] Không publish cổng nội bộ ra host nếu không có nhu cầu rõ ràng.
- [ ] Các network được phân đoạn theo quyền truy cập tối thiểu; secrets và TLS được quản trị riêng.
- [ ] Đã xác minh hành vi DNS cache, scale và xung đột alias trong môi trường vận hành thực tế.
- [ ] Không suy diễn cơ chế discovery xuyên host từ bridge network cục bộ.

**Ghi nhớ:** Docker giúp các container **cùng user-defined network** tìm nhau bằng **tên container, Compose service name hoặc network alias** trong phạm vi mạng phù hợp. Trên những mạng này, Docker embedded DNS thường được container nhìn thấy ở `127.0.0.11`. Để gọi service, hãy dùng **`ten-service:container-port`**, không hard-code IP và không nhầm `localhost`/host port. DNS chỉ giải tên; một kết nối thành công còn phụ thuộc network, listener, readiness, quyền truy cập và khả năng phục hồi khi container thay đổi.
