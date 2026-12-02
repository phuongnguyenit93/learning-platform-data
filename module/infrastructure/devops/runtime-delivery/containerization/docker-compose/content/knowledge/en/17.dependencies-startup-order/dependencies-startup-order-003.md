# Sử dụng điều kiện service_started và hiểu giới hạn

Trong chương **Phụ thuộc và thứ tự chạy** thuộc module **DEVOPS_DOCKER_COMPOSE**, các service của ứng dụng thường không hoạt động độc lập. API cần database, worker cần message broker, frontend cần backend. Docker Compose cho phép khai báo thứ tự khởi động bằng `depends_on`, trong đó **`service_started`** là điều kiện cơ bản.

Điều kiện này giải quyết một phần bài toán: **Compose khởi động dependency trước dependent**, nhưng **không chờ ứng dụng bên trong dependency sẵn sàng phục vụ**. Container có thể đã ở trạng thái `running` trong khi tiến trình còn khởi tạo, nạp secret, chạy migration hoặc chưa mở cổng. Hiểu đúng giới hạn đó giúp tránh các lỗi `connection refused` ngẫu nhiên khi dựng stack phát triển/kiểm thử tích hợp.

Bài học hướng dẫn cú pháp `service_started`, so sánh với `service_healthy` và `service_completed_successfully`, rồi thực hành trên stack Nginx–Alpine–Redis với network, environment, named volume và healthcheck. Sau đó, bạn sẽ có quy trình chẩn đoán và lựa chọn phương án đảm bảo readiness phù hợp.

## 1. Định nghĩa quan hệ phụ thuộc trong Docker Compose

`depends_on` được khai báo ở **service phụ thuộc**. Trong ví dụ dưới, `worker` cần Compose xử lý `web` trước:

```yaml
services:
  web:
    image: nginx:stable-alpine

  worker:
    image: alpine:3.20
    depends_on:
      - web
    command: ["sh", "-c", "sleep 3600"]
```

Đây là cú pháp **ngắn** của `depends_on`. Cú pháp dài tương ứng:

```yaml
services:
  web:
    image: nginx:stable-alpine

  worker:
    image: alpine:3.20
    depends_on:
      web:
        condition: service_started
    command: ["sh", "-c", "sleep 3600"]
```

Ở hai cấu hình:

- `worker` là *dependent*, tức service phụ thuộc.
- `web` là *dependency*, tức service cần được khởi động trước.
- Với `service_started`, Compose khởi động container `web` trước rồi mới khởi động `worker`.
- **Không có yêu cầu healthcheck thành công hay HTTP trả 200** trong điều kiện này.
- Khi dừng/xóa các service của project theo đồ thị phụ thuộc, Compose thường xử lý service phụ thuộc trước rồi mới dependency.

`depends_on` **không tự tạo kết nối mạng**, không tự cấp tên DNS toàn cục và không tự bảo đảm ứng dụng đã đọc xong cấu hình hoặc secrets. Hai service muốn kết nối trực tiếp vẫn cần network phù hợp, đúng tên/cổng và quyền truy cập.

### Sơ đồ diễn biến

```mermaid
sequenceDiagram
    participant C as Docker Compose
    participant W as web container
    participant P as probe container
    C->>W: Create/start web
    W-->>C: Container started/running
    Note over W: App có thể còn đang khởi tạo
    C->>P: Start probe vì service_started đã thỏa
    P->>W: HTTP request
    W-->>P: Có thể connection refused
    Note over W: Nginx bắt đầu listen :80 muộn hơn
    P->>W: Thử lại nếu có retry
    W-->>P: HTTP 200
```

Mọi bước điều phối của Compose trong sơ đồ đều có thể **đúng thứ tự**, nhưng lần request đầu vẫn thất bại. Đây không phải một mâu thuẫn; nó phản ánh khác biệt giữa **container started** và **application ready**.

## 2. service_started kiểm tra điều kiện nào?

Một container có **trạng thái vòng đời** như created, running hoặc exited. Nếu có `healthcheck`, nó còn có **trạng thái sức khỏe** như starting, healthy hoặc unhealthy. Đây là hai lớp thông tin riêng.

| Khái niệm | Điều nó xác nhận | Điều nó không xác nhận |
|---|---|---|
| Container `created` | Đối tượng container đã được tạo. | Tiến trình ứng dụng đã chạy. |
| Container `running` / `started` | Tiến trình chính đã được start, container đang chạy. | Ứng dụng đã mở cổng, DB đã sẵn sàng, migration đã hoàn tất. |
| Health `starting` | Chưa có kết quả healthcheck thành công/đã ổn định theo cấu hình. | Service đủ sẵn sàng cho request nghiệp vụ. |
| Health `healthy` | Lệnh healthcheck **của service đó** đang thỏa tiêu chí. | Toàn bộ chức năng nghiệp vụ đều ổn hoặc sẽ luôn khỏe. |
| Health `unhealthy` | Kiểm tra sức khỏe không thành công theo ngưỡng đã cấu hình. | Container chắc chắn đã dừng; nó vẫn có thể running. |
| Container `exited` | Tiến trình chính đã kết thúc. | Job đã hoàn tất thành công; còn phải xem exit code. |

**`service_started` chỉ chờ dependency được start.** Nếu bạn thêm healthcheck vào service `db` nhưng vẫn khai báo `condition: service_started` ở API, Compose **không tự chuyển** yêu cầu thành chờ healthy.

Ví dụ cơ sở dữ liệu:

1. Docker Engine start container PostgreSQL.
2. Entrypoint còn tạo data directory, user, database hoặc chạy init script.
3. Container `running`, nhưng PostgreSQL có thể chưa nhận kết nối.
4. Compose cho API start vì `service_started` đã thỏa.
5. API thử `db:5432` quá sớm, nhận lỗi.

**Đừng suy luận:** “Tôi có `depends_on: [db]` nên API chắc chắn không gặp lỗi kết nối.” `depends_on` không thay thế retry/reconnect của ứng dụng khi dependency khởi động chậm hoặc bị ngắt kết nối sau đó.

## 3. So sánh các condition của depends_on

Dạng dài của `depends_on` có ba điều kiện quan trọng:

| Điều kiện | Compose chờ điều gì? | Tình huống phù hợp |
|---|---|---|
| `service_started` | Container của dependency được start. | Chỉ cần thứ tự cơ bản; dependent có khả năng tự chờ/retry hoặc chưa sử dụng dependency ngay. |
| `service_healthy` | Dependency có `healthcheck` và đạt trạng thái `healthy`. | Backend/API cần chờ dấu hiệu readiness kỹ thuật trước khi khởi chạy. |
| `service_completed_successfully` | Một job dependency chạy xong **với exit code 0**. | Migration/init dữ liệu hữu hạn phải hoàn tất trước service khác. |

Ví dụ **minh họa cú pháp**, chưa chạy độc lập được vì API là image giả và database thiếu thông tin khởi tạo:

```yaml
services:
  db:
    image: postgres:16-alpine
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U demo -d demo"]
      interval: 5s
      retries: 10

  api:
    image: example.invalid/team/api:dev
    depends_on:
      db:
        condition: service_healthy
```

Điều kiện `service_healthy` chỉ có ích khi healthcheck thực sự đo điều dependent cần. Một lệnh healthcheck luôn trả exit code 0 không làm ứng dụng sẵn sàng. Với `service_completed_successfully`, dependency phải là **job kết thúc được**; không thể dùng nó để chờ một web server/database thông thường chạy mãi.

## 4. Lab: cố ý để container started nhưng ứng dụng chưa ready

Ta tạo khoảng trễ **15 giây giữa lúc container Nginx running và lúc tiến trình Nginx bắt đầu lắng nghe**. Điều này cho phép quan sát `service_started` mà không cần trông chờ database khởi động chậm một cách tình cờ.

Stack gồm:

- **`web`**: Nginx với `sleep 15` trước khi chạy server, có HTTP healthcheck và publish cổng chỉ ở loopback host.
- **`probe`**: Alpine thử HTTP từ network Compose ngay lúc start; sau đó giữ container chạy để tiếp tục kiểm tra.
- **`cache`**: Redis có healthcheck và named volume bền vững, minh họa thành phần dữ liệu trong stack. `probe` chỉ phụ thuộc `web` trong lab cơ bản.

### 4.1. Tạo file compose.yaml

Trong một thư mục riêng, ví dụ `started-vs-ready-lab`, tạo `compose.yaml`:

```yaml
name: started-vs-ready-lab

services:
  web:
    image: nginx:stable-alpine
    command:
      - /bin/sh
      - -c
      - "sleep 15; exec nginx -g 'daemon off;'"
    ports:
      - "127.0.0.1:8093:80"
    healthcheck:
      test: ["CMD-SHELL", "wget -q -O /dev/null http://127.0.0.1:80/ || exit 1"]
      interval: 3s
      timeout: 2s
      retries: 10
      start_period: 20s
    networks:
      - app_net

  probe:
    image: alpine:3.20
    depends_on:
      web:
        condition: service_started
    environment:
      WEB_URL: http://web:80
    command:
      - /bin/sh
      - -c
      - |
        echo "probe: container started"
        if wget -q -O /dev/null "$${WEB_URL}"; then
          echo "probe: first HTTP request succeeded"
        else
          echo "probe: first HTTP request failed; web might not be ready"
        fi
        while true; do sleep 30; done
    networks:
      - app_net

  cache:
    image: redis:7-alpine
    command: ["redis-server", "--appendonly", "yes"]
    volumes:
      - redis_data:/data
    healthcheck:
      test: ["CMD", "redis-cli", "PING"]
      interval: 5s
      timeout: 3s
      retries: 10
    networks:
      - app_net

networks:
  app_net:

volumes:
  redis_data:
```

Phân tích từng phần:

| Cấu hình | Vai trò |
|---|---|
| `name: started-vs-ready-lab` | Định danh project; network/volume thường nhận tiền tố theo project. |
| `web.command` có `sleep 15` | Container đã `running` nhờ shell, nhưng **Nginx chưa start** trong khoảng đợi. |
| `probe.depends_on.web.condition: service_started` | Compose chỉ chờ container `web` được start, không chờ HTTP healthy. |
| `environment.WEB_URL` | Địa chỉ service nội bộ `http://web:80` để `probe` gọi, không cần host port. |
| `"$${WEB_URL}"` | `$$` ngăn nội suy Compose; shell bên trong `probe` đọc biến WEB_URL ở runtime. |
| `web.healthcheck` | Dùng `wget` trong container `web` để kiểm tra HTTP ở cổng 80. |
| `start_period: 20s` | Cho phép một giai đoạn khởi tạo; các lần check thất bại trong giai đoạn đó chưa bị tính như lỗi thông thường. |
| `redis_data:/data` | Dữ liệu Redis ở named volume, độc lập với đồ thị phụ thuộc. |
| `app_net` | Network chung cho DNS service name; `depends_on` **không** thay thế network membership. |

**An toàn:** Nginx chỉ publish `127.0.0.1:8093:80` ở host. Redis không publish cổng, dùng cho lab cô lập. Khi làm việc với hệ thống thật, cần authentication, secrets và cấu hình network phù hợp; Compose không tự bảo đảm bảo mật dữ liệu.

### 4.2. Chuẩn bị image rồi chạy

Tại thư mục chứa `compose.yaml`:

```bash
docker compose version
docker compose config --quiet
docker compose config --services
docker compose pull
docker compose up -d
docker compose ps --all
```

`docker compose pull` được chạy trước để giảm nhiễu do thời gian download image. Nó **không** start container. Nếu Docker Engine remote, image được kéo về Engine đích.

Sau khi `up -d`, xem log:

```bash
docker compose logs --timestamps --tail=30 probe
docker compose logs --timestamps --tail=30 web
```

Khi `probe` chạy trong lúc Nginx còn đợi 15 giây, log có thể là:

```text
probe: container started
wget: can't connect to remote host (172.x.x.x): Connection refused
probe: first HTTP request failed; web might not be ready
```

Dòng lỗi cụ thể thay đổi theo môi trường. Nếu Compose/máy chạy quá chậm để `probe` kịp gọi trong khoảng 15 giây, request đầu có thể thành công; đó là khác biệt **thời điểm thực thi**, không phải sự thay đổi định nghĩa `service_started`. Điều cần quan sát là **Compose không chờ Nginx healthy trước khi start `probe`**.

Khi Nginx đã bắt đầu lắng nghe và đạt healthcheck, thử lại:

```bash
docker compose exec probe wget -q -O /dev/null http://web:80
docker compose ps --all
curl -I http://127.0.0.1:8093
```

Từ container `probe`, bạn dùng **tên service và cổng container `web:80`**. Từ máy host, bạn dùng **cổng đã publish 8093**. Việc container giao tiếp được với nhau cần network chung, còn thứ tự start chỉ do `depends_on` mô tả.

### 4.3. Giải thích kết quả

Nếu request đầu của `probe` thất bại:

1. Container `web` **đã được khởi động**, nên `service_started` thỏa.
2. Shell trong `web` vẫn đang `sleep`; Nginx chưa bind cổng 80.
3. `probe` thử kết nối trong giai đoạn này và gặp lỗi.
4. Khi Nginx khởi chạy, kết nối thử lại có thể thành công.

Vì thế, lỗi trên **không chứng minh Compose xử lý sai đồ thị phụ thuộc**. Nó chỉ cho thấy **container started khác application ready**. Thay IP, publish thêm cổng hoặc restart liên tục không giải quyết tận gốc vấn đề.

## 5. Thay service_started bằng service_healthy

Để so sánh, đổi **một chỗ** trong service `probe`:

```yaml
  probe:
    image: alpine:3.20
    depends_on:
      web:
        condition: service_healthy
    # Giữ nguyên environment, command, networks từ lab ban đầu.
```

Đoạn trên là **phần cấu hình cần sửa**, không phải service hoàn chỉnh để thay cả block. Với `condition: service_healthy`, Compose chờ healthcheck `web` đạt healthy trước khi start `probe`.

Để kiểm thử từ đầu trong lab mà **giữ volume Redis**, dùng:

```bash
docker compose down
docker compose config --quiet
docker compose up -d
docker compose logs --timestamps --tail=30 probe
docker compose ps --all
```

Ở lần chạy này, `probe` sẽ start sau khi HTTP healthcheck của Nginx thành công. Request đầu thường trả kết quả tốt hơn so với `service_started`.

**Giới hạn vẫn còn:** `service_healthy` chỉ chờ tiêu chí healthcheck đạt ở thời điểm khởi động. Nó **không tự đảm bảo** dependency vẫn healthy mãi, không chứng minh schema/database đã đúng, và không tự retry mọi request của dependent sau đó. Với Nginx, healthcheck kiểm tra một URL; với database hoặc broker cần phép thử phù hợp với dependency thực tế.

### Thiết kế healthcheck có ý nghĩa

- **HTTP service:** gọi endpoint readiness đúng, không chỉ kiểm tra container còn running.
- **Redis:** `redis-cli PING` xác nhận Redis phản hồi cơ bản, không đảm bảo toàn bộ dữ liệu/ACL.
- **PostgreSQL:** `pg_isready` báo server có chấp nhận kết nối, không chứng minh migration đã hoàn tất.
- **API:** endpoint `/ready` có thể kiểm tra thành phần thiết yếu ở mức phù hợp, nhưng tránh tạo healthcheck quá nặng khiến chính hoạt động kiểm tra làm quá tải ứng dụng.

Một healthcheck luôn trả `exit 0` có thể làm `service_healthy` đánh dấu xanh quá sớm và che giấu nguyên nhân lỗi.

## 6. Retry và reconnect vẫn cần thiết sau startup

`depends_on` điều phối **một giai đoạn startup** theo hoạt động Compose. Trong khi ứng dụng chạy, nhiều sự kiện có thể làm dependency không còn truy cập được:

- Redis/PostgreSQL restart vì sự cố hoặc thay image.
- Network bị gián đoạn; DNS service vẫn là định danh logic nhưng socket TCP đã mở có thể mất.
- Dependency trở nên unhealthy sau khi API/worker đã start.
- Secret rotation, migration hoặc quyền dữ liệu thay đổi làm request thất bại.
- Service được scale hoặc recreate, IP endpoint thay đổi.

Dependent nên có **timeout, retry/backoff có giới hạn, reconnect và xử lý lỗi rõ ràng**. Đừng mặc định một lần `service_healthy` thành công sẽ bảo vệ ứng dụng khỏi sự cố runtime.

### Ví dụ một vòng chờ có timeout

Đây là đoạn shell **minh họa** để chờ một HTTP endpoint có sẵn trong biến `WEB_URL`. Nó không phải lệnh do `depends_on` tự thực thi:

```sh
attempt=1
max_attempts=10

while [ "$attempt" -le "$max_attempts" ]; do
  if wget -q -O /dev/null "$WEB_URL"; then
    echo "Dependency is responding"
    break
  fi

  echo "Not ready, attempt $attempt/$max_attempts"
  sleep 2
  attempt=$((attempt + 1))
done

if [ "$attempt" -gt "$max_attempts" ]; then
  echo "Dependency did not become ready" >&2
  exit 1
fi

# Sau đây mới thực thi công việc chính.
```

Nếu đưa đoạn shell vào chuỗi `command` của Compose, phải chú ý **escape dấu đô la bằng `$$`** tại những chỗ muốn shell runtime xử lý; hoặc cung cấp script độc lập qua image/bind mount. Không copy nguyên đoạn code `sh` vào chuỗi YAML mà quên quy tắc nội suy Compose.

Ở production, cơ chế retry thường nên ở **ứng dụng hoặc client library** và có giới hạn về số lần thử/timeout, theo dõi lỗi và trạng thái phụ thuộc.

## 7. Những ý nghĩa khác dễ nhầm

### 7.1. restart policy khác restart trong depends_on

| Cấu hình | Ý nghĩa | Không tự giải quyết |
|---|---|---|
| `depends_on: web: condition: service_started` | Sắp xếp dependency được start trước dependent. | Readiness và sự cố kết nối runtime. |
| `depends_on: web: condition: service_healthy` | Chờ healthcheck của web đạt healthy trước dependent. | Sức khỏe liên tục sau startup. |
| `restart: unless-stopped` ở **cấp service** | Quy tắc Docker Engine tự restart container trong những tình huống phù hợp. | Không bảo đảm dependency healthy trước mỗi lần restart runtime. |
| `restart: true` **nằm trong depends_on của một dependency** | Với Compose hỗ trợ, có thể restart dependent khi dependency bị cập nhật/restart qua **thao tác Compose tường minh**. | Không tự xử lý mọi lần dependency crash/restart do runtime. |
| Retry/backoff trong application | Thử kết nối lại khi dependency tạm không sẵn sàng. | Không thay thế network, secret, port và healthcheck đúng. |

**Vị trí thụt lề rất quan trọng**. `restart: true` trong long syntax của `depends_on` không có cùng ý nghĩa với `restart: unless-stopped` ở cấp service.

### 7.2. service_completed_successfully dành cho job hữu hạn

Một migration job chạy một lần cần **kết thúc với exit code 0** trước khi API start; `service_started` không đủ để đảm bảo migration đã chạy xong.

Ví dụ khái niệm:

```yaml
services:
  migrate:
    image: example.invalid/team/migrations:dev
    command: ["sh", "-c", "./run-migrations.sh"]

  api:
    image: example.invalid/team/api:dev
    depends_on:
      migrate:
        condition: service_completed_successfully
```

Các image và script ở đây là **placeholder để giảng giải cấu trúc**, không phải một ứng dụng có thể chạy trực tiếp. Trong dự án thật, migration cần idempotency, rollback, quyền DB phù hợp và quy tắc xử lý khi thất bại.

### 7.3. Không thể tự suy ra mạng chung từ quan hệ phụ thuộc

`depends_on` không tự nối hai service vào cùng network. Nếu service phụ thuộc và dependency nằm trên hai network tách biệt, tên service có thể không được phân giải từ container gọi. Để API kết nối database, vẫn cần:

- Network có đường kết nối hợp lệ.
- Hostname service như `db`, không hard-code container IP.
- Đúng cổng **bên trong container**.
- Environment, secret/credential và cấu hình TLS nếu cần.

Tương tự, một container database chạy theo đúng thứ tự nhưng thiếu file secret hoặc bị lỗi volume permission vẫn có thể thất bại lúc ứng dụng khởi tạo.

### 7.4. Dependency vòng và profiles

Đồ thị phụ thuộc cần một thứ tự hợp lệ. Nếu `api` cần `worker` start trước và `worker` lại cần `api` start trước, đó là **vòng phụ thuộc**, không giải quyết được bằng cách thay đổi condition.

Khi dùng `profiles`, một dependency có thể không được kích hoạt trong cấu hình hiệu lực của lần gọi. Hãy kiểm tra tổ hợp profile và service; không nên mặc định mọi service trong YAML đều được chạy. Ở phiên bản Compose có hỗ trợ, dạng dài có `required: false` để thể hiện một dependency **không bắt buộc** và cảnh báo khi vắng mặt; đừng dùng tùy chọn này để che việc thiếu một service thực sự cần cho nghiệp vụ.

### 7.5. Sửa Compose rồi restart có đủ không?

Không nên mặc định `docker compose restart` áp dụng mọi thay đổi của `depends_on`, healthcheck, environment hoặc mount. Restart thường khởi động lại **container hiện có với cấu hình cũ**. Sau khi sửa `compose.yaml`, dùng `docker compose up -d` để Compose đối chiếu và tạo lại container khi cần. Trong lab, `down` rồi `up -d` giúp quan sát trọn vẹn đồ thị khởi động từ trạng thái mới.

## 8. Chẩn đoán với docker compose CLI

Một chuỗi kiểm tra thực tế:

```bash
# Xác nhận cấu hình và tên service.
docker compose config --quiet
docker compose config --services

# Chạy stack, bao gồm các dependency.
docker compose up -d
docker compose ps --all

# So mốc thời gian khởi động giữa service.
docker compose logs --timestamps --tail=100 web
docker compose logs --timestamps --tail=100 probe

# Thử kết nối thật từ container phụ thuộc.
docker compose exec probe wget -q -O /dev/null http://web:80
```

| Quan sát | Nguyên nhân cần nghĩ tới | Bước kiểm tra tiếp theo |
|---|---|---|
| `probe` start sau `web`, request đầu lỗi | `service_started` đã thỏa nhưng ứng dụng web chưa ready. | Xem healthcheck, HTTP listener, retry. |
| `web` running và health `starting` | Tiến trình còn khởi tạo hoặc đợi healthcheck. | Đối chiếu `sleep 15` với log và trạng thái. |
| `web` unhealthy | HTTP healthcheck chưa đạt tiêu chí. | Kiểm tra command, cổng nội bộ và log Nginx. |
| `web` healthy nhưng `probe` lỗi | Có thể URL, network, DNS, quyền hoặc chức năng nghiệp vụ khác sai. | Kiểm tra `WEB_URL`, network, log dependent. |
| `probe` chưa start với `service_healthy` | Compose đang chờ dependency healthy hoặc dependency báo lỗi. | Xem `ps --all`, `logs web` và healthcheck. |
| Service crash ngay sau khi started | Tiến trình có lỗi runtime dù trước đó đã được start. | Xem exit code, log và restart policy. |
| Config thay đổi nhưng restart vẫn cho hành vi cũ | Container không được tái tạo. | Dùng `up -d` hoặc recreate phù hợp. |

Ở phiên bản Compose hỗ trợ `docker compose up --wait`, lệnh `up` có thể chờ service đạt trạng thái `running` hoặc `healthy` theo điều kiện kiểm tra của Compose trước khi trả về. **`--wait` không tự tạo healthcheck**, và với service không có healthcheck thì trạng thái running vẫn chưa chắc là readiness nghiệp vụ.

Để xem healthcheck chi tiết, có thể sử dụng `docker inspect` trên **ID container thực tế**:

```bash
docker compose ps --all
docker compose ps -q web
```

Lấy ID `web` từ lệnh trên rồi chạy `docker inspect` và xem `State.Health`. Không cần hard-code tên container có dạng project-service-index vì nó có thể khác do project name, service name hoặc cấu hình. Tránh in thông tin nhạy cảm qua healthcheck log.

## 9. Vòng đời stack và dữ liệu Redis

Thứ tự khởi động và lưu trữ bền vững là **hai vấn đề tách biệt**. Với `cache` trong lab, ghi một key:

```bash
docker compose exec cache redis-cli SET lesson:startup retained
docker compose exec cache redis-cli GET lesson:startup
```

Sau đó:

```bash
docker compose down
docker compose up -d
docker compose exec cache redis-cli GET lesson:startup
```

Nếu dữ liệu được Redis ghi xuống named volume `redis_data` theo AOF và dừng bình thường, key vẫn còn sau khi container/network được tạo lại. `service_started` không quyết định việc dữ liệu có được giữ hay không; nhiệm vụ đó thuộc volume và cơ chế bền vững của ứng dụng.

**Không dùng `docker compose down --volumes` để sửa lỗi dependency chưa ready.** Cờ `--volumes` có thể xóa named volume của project, làm mất dữ liệu kiểm thử, nhưng không thay đổi bản chất điều kiện `service_started`.

Khi dừng stack để kiểm tra lại, dùng `docker compose down` hoặc `stop` tùy bạn cần giữ container hay không. Nếu môi trường CI chạy nhiều project đồng thời, kiểm tra đúng project name và Docker context trước khi xóa tài nguyên.

## 10. Chọn điều kiện nào cho từng tình huống?

Hãy trả lời theo thứ tự:

1. **Dependent chỉ cần biết dependency đã start?** Nếu dependent tự chờ/kết nối lại hoặc chưa dùng dependency ngay, `service_started` có thể đủ.
2. **Dependent cần một tín hiệu readiness trước khi start?** Dùng `service_healthy` với healthcheck đo đúng khả năng cần thiết.
3. **Một tác vụ hữu hạn phải chạy xong?** Dùng `service_completed_successfully` cho migration/init job có exit code 0.
4. **Nếu dependency đứt kết nối sau khi start?** Ứng dụng vẫn phải có retry/reconnect, timeout và xử lý lỗi; thay condition không đủ.
5. **Bạn đang chạy test CI có thời hạn?** Cần giới hạn thời gian chờ, thu thập `logs`/health status khi thất bại và cleanup ngay cả nếu bài test lỗi.
6. **Các service có kết nối được với nhau không?** Kiểm tra DNS/network, cổng container và secrets; dependency graph không tự xây dựng những yếu tố này.

Một stack thực tế có thể phối hợp nhiều điều kiện khác nhau, ví dụ DB phải healthy, migration phải hoàn tất, nhưng frontend chỉ cần API đã start. Đừng áp dụng `service_started` cho mọi dependency chỉ vì cú pháp ngắn dễ viết.

## 11. Bài thực hành tự kiểm tra

**Bài 1 — Đọc condition.** Với `probe.depends_on.web.condition: service_started`, Compose chờ sự kiện nào? Nếu `web` có healthcheck thì `service_started` có tự chờ healthy không?

**Bài 2 — Tái hiện race.** Vì sao `web` có thể running trong lúc shell đang `sleep 15`, còn `probe` gặp connection refused khi gọi HTTP? Đây có phải Compose sai thứ tự không?

**Bài 3 — So sánh service_healthy.** Đổi condition thành `service_healthy`, dùng `down`/`up -d` rồi xem log có timestamp. Sự kiện nào khiến Compose cho `probe` start?

**Bài 4 — Healthcheck có ý nghĩa.** Nếu healthcheck chỉ chạy `exit 0`, tại sao Compose có thể báo healthy dù API chưa kết nối database được? Bạn sẽ kiểm tra điều gì tốt hơn?

**Bài 5 — Sau startup.** Khi cache/DB restart lúc worker đang chạy, `service_started` có tự xử lý kết nối hỏng không? Hãy mô tả retry, timeout và reconnect cần có trong client.

**Bài 6 — Ghép ba condition.** Hãy chọn `service_started`, `service_healthy` hay `service_completed_successfully` cho các nhu cầu: (a) chỉ cần thứ tự, (b) chờ DB trả kết quả healthcheck, (c) migration đã exit code 0.

**Bài 7 — Network.** Hai container có `depends_on` nhưng ở hai network tách biệt có tự phân giải tên nhau không? Vì sao trong lab `probe` dùng `web:80` thay vì host port 8093?

**Bài 8 — Biến runtime.** Vì sao command trong `compose.yaml` dùng `"$${WEB_URL}"` thay vì `"${WEB_URL}"` để shell container đọc biến ở `environment`?

**Bài 9 — Dữ liệu bền vững.** Sau `down` rồi `up -d`, vì sao Redis key vẫn có thể còn? Tại sao `down --volumes` không phải biện pháp chữa readiness?

**Bài 10 — Tích hợp CI.** Pipeline chạy `up -d` rồi test API và thỉnh thoảng lỗi. Hãy thiết kế cách chờ readiness, đặt timeout, lưu log khi thất bại, và cleanup dù test fail.

### Dọn lab

Trong đúng thư mục Compose đang dùng:

```bash
docker compose down
```

Theo mặc định, lệnh này xóa container/network do Compose quản lý nhưng giữ named volume Redis. Nếu chưa muốn xóa dữ liệu test, không thêm `--volumes`.

## 12. Ghi nhớ

- **`depends_on` dạng ngắn tương ứng với `condition: service_started`**: Compose khởi động dependency trước dependent, **không đảm bảo ứng dụng ready**.
- **Container running khác application healthy**. `service_healthy` cùng healthcheck phù hợp có thể giảm race lúc startup, nhưng không bảo đảm chức năng nghiệp vụ mãi đúng.
- **`service_completed_successfully`** phù hợp cho job hữu hạn như migration đã chạy xong với exit code 0.
- **`depends_on` không thay thế network, secrets, volumes hay retry**. Ứng dụng phải xử lý dependency mất kết nối sau startup.
- **Kiểm tra log, healthcheck, cổng và kết nối thực tế** trước khi chọn cách sửa; không hard-code IP hoặc xóa dữ liệu để che lỗi startup.
