# Sử dụng up --wait theo khả năng của Compose CLI

Trong chương **Sức khỏe và khởi động lại** của module **DEVOPS_DOCKER_COMPOSE**, một vấn đề thường xuất hiện trong phát triển và kiểm thử tích hợp là: `docker compose up -d` đã trả về thành công, nhưng API, database hoặc web server vẫn chưa thực sự sẵn sàng. Bộ kiểm thử khởi chạy ngay lúc đó có thể gặp `connection refused`, lỗi HTTP 503 hoặc timeout dù vài giây sau dịch vụ lại hoạt động bình thường.

Với **Docker Compose CLI có hỗ trợ**, tùy chọn **`docker compose up --wait`** cho phép lệnh `up` chờ project đạt trạng thái **running hoặc healthy** theo trạng thái của từng service, thay vì chỉ dừng ở bước tạo/khởi động container. Trong một stack có healthcheck được thiết kế đúng, đây là công cụ rất hữu ích để giảm lỗi chạy quá sớm. Tuy nhiên, **`--wait` không tự tạo healthcheck, không xác minh mọi chức năng nghiệp vụ, không tự sửa ứng dụng unhealthy và không thay thế retry trong runtime**.

Bài học này giúp bạn kiểm tra **khả năng của đúng Compose CLI đang sử dụng**, dùng `--wait` và `--wait-timeout` có chủ đích, so sánh với `depends_on`, thực hành trên stack nhiều container, rồi thiết kế phương án dự phòng cho CLI chưa hỗ trợ tùy chọn đó.

## 1. Tại sao up -d thành công chưa chắc ứng dụng ready?

Hãy hình dung stack gồm `web`, `cache` và `client`:

1. Docker tạo network, volume và container.
2. Container `web` bắt đầu chạy tiến trình shell để chuẩn bị, nhưng Nginx chưa lắng nghe cổng 80.
3. Container `cache` khởi động Redis, có thể cần thời gian nạp dữ liệu từ volume.
4. `docker compose up -d` hoàn tất phần điều phối khởi động rồi trả quyền điều khiển cho terminal.
5. Bộ kiểm thử gọi `http://web:80` quá sớm và gặp lỗi.

Ở bước 4, Compose có thể đã làm đúng việc được yêu cầu. Vấn đề là **container running** không đồng nghĩa **ứng dụng ready**.

```mermaid
sequenceDiagram
    participant CI as Script / CI
    participant Compose as Docker Compose
    participant Web as web
    participant Cache as cache
    CI->>Compose: up -d
    Compose->>Web: Start container
    Compose->>Cache: Start container
    Compose-->>CI: Lệnh up hoàn tất
    Note over Web,Cache: Có thể vẫn đang khởi tạo
    CI->>Web: Test HTTP ngay
    Web-->>CI: Có thể connection refused
    Note over Web,Cache: Healthcheck đạt sau đó
```

Khi sử dụng `up --wait` ở Compose CLI hỗ trợ, bước trả về được đặt sau một cổng kiểm tra trạng thái của project. Đặc biệt với service **có healthcheck**, Compose có thể chờ đến khi kết quả kiểm tra báo `healthy`.

## 2. Trước hết phải kiểm tra Compose CLI có hỗ trợ --wait

Không nên giả định mọi máy đồng đội hoặc runner CI có cùng một phiên bản Compose. Có hai kiểu lệnh dễ thấy:

- **`docker compose`**: cú pháp của Docker Compose CLI/plugin hiện đại (Compose V2).
- **`docker-compose`**: cú pháp công cụ Compose standalone/đời cũ có thể còn trong một số môi trường; không được mặc nhiên coi nó hỗ trợ mọi tùy chọn của V2.

Để kiểm tra chính **CLI đang dùng**, chạy:

```bash
docker compose version
docker compose up --help
```

Trong phần trợ giúp của những bản Compose CLI hỗ trợ, tìm:

```text
--wait
--wait-timeout
```

Thông thường:

| Tùy chọn | Vai trò |
|---|---|
| `docker compose up --wait` | Chờ project ở trạng thái `running` hoặc `healthy` theo trạng thái của các service; **ngầm sử dụng chế độ detached**. |
| `docker compose up -d --wait` | Cũng dùng cơ chế chờ, viết `-d` tường minh để script dễ đọc. |
| `docker compose up -d --wait --wait-timeout 90` | Đặt giới hạn thời gian chờ khoảng **90 giây** cho bước chờ project. |
| `docker compose up -d` | Tạo/khởi động container ở nền, **không chờ tất cả service healthy** theo cơ chế `--wait`. |

**Không tự đoán một số phiên bản tối thiểu** rồi áp dụng cho mọi máy: gói Compose có thể được phân phối/đóng gói khác nhau và quyền hỗ trợ tùy chọn phải được xác minh bằng `docker compose up --help` trên chính runner hoặc workstation đang chạy.

Nếu CLI báo `unknown flag: --wait` hoặc phần trợ giúp không có tùy chọn, đừng cố lặp lại lệnh đó. Hãy nâng cấp Compose theo chính sách môi trường hoặc dùng **quy trình chờ readiness có timeout** ở phần 7.

**Đừng nhầm `docker compose wait` với `docker compose up --wait`.** Lệnh `docker compose wait` có mục đích chờ **container dừng**, không phải chờ service đạt readiness. Đặt sai lệnh này vào pipeline chờ HTTP/database có thể làm job treo cho tới khi container kết thúc.

## 3. up --wait thực sự chờ điều gì?

Compose CLI phân biệt **trạng thái container** và **trạng thái healthcheck**:

| Service | Trạng thái hiện tại | Khi dùng `up --wait` | Ý nghĩa thực tế |
|---|---|---|---|
| `web` có healthcheck | Container running, health `starting` | Thông thường vẫn phải chờ. | Chưa có bằng chứng HTTP endpoint đã đáp ứng. |
| `web` có healthcheck | Health `healthy` | Service đáp ứng điều kiện chờ. | Đạt đúng bài kiểm tra healthcheck đã viết. |
| `web` có healthcheck | Health `unhealthy` | Không thể coi service đã đạt readiness. | Cần xem command healthcheck, log và trạng thái ứng dụng. |
| `client` không có healthcheck | Container `running` | Running có thể đã đủ để đạt điều kiện chờ. | Không chứng minh client đã kết nối dependency hoặc làm xong công việc. |
| `cache` có healthcheck Redis PING | `healthy` | Đạt điều kiện chờ theo healthcheck. | Redis phản hồi PING; chưa chắc mọi dữ liệu, ACL hay tác vụ ứng dụng đều đúng. |
| Job ngắn hạn | Kết thúc sau khi chạy xong | Không nên mặc định dùng quy tắc chờ service lâu dài cho job này. | Cần thiết kế job/migration và kiểm tra exit code riêng. |

**Quy tắc thực hành:** Khi muốn `--wait` có ý nghĩa readiness cho một service, hãy **khai báo healthcheck thực sự đo được khả năng mà người dùng service cần**. Nếu service không có healthcheck, `--wait` nhìn chung chỉ có thể dựa vào việc container đang chạy.

### Các mốc thời gian khác nhau

```mermaid
flowchart LR
    A["Tạo container"] --> B["Container running"]
    B --> C["Ứng dụng khởi tạo"]
    C --> D["Healthcheck healthy"]
    D --> E["Integration test nghiệp vụ"]
    F["up -d"] -.-> B
    G["up --wait"] -.-> D
    H["Test runner"] -.-> E
```

Sơ đồ chỉ là mô hình khái niệm. Với **service không khai báo healthcheck**, `--wait` có thể đạt ngay tại `running`, không chờ đến ô `healthy`. Với service có healthcheck, cần hiểu chính xác phép thử đó kiểm tra những gì.

## 4. Lab hoàn chỉnh: Nginx khởi động chậm, Redis healthy và Alpine không healthcheck

Ta dựng một project gồm ba service để dễ quan sát sự khác biệt:

- **`web`**: Nginx cố ý đợi **12 giây** trước khi chạy server; có HTTP healthcheck.
- **`cache`**: Redis bật AOF, lưu dữ liệu vào named volume và có healthcheck `PING`.
- **`client`**: Alpine chạy nền và nhận endpoint các service qua biến môi trường, **không có healthcheck** để thấy rằng `running` không đồng nghĩa đã kiểm chứng chức năng của client.

Ba service nằm chung network `app_net` để gọi nhau bằng DNS service name. Không cần publish cổng Redis ra host. Từ Docker host chỉ publish Nginx trên loopback để tiện thực hành.

### 4.1. Tạo compose.yaml

Tạo một thư mục `wait-lab` riêng và file `compose.yaml`:

```yaml
name: wait-lab

services:
  web:
    image: nginx:stable-alpine
    command:
      - /bin/sh
      - -c
      - "sleep 12; exec nginx -g 'daemon off;'"
    ports:
      - "127.0.0.1:${WEB_PORT:-8094}:80"
    healthcheck:
      test: ["CMD-SHELL", "wget -q -O /dev/null http://127.0.0.1:80/ || exit 1"]
      interval: 3s
      timeout: 2s
      retries: 10
      start_period: 15s
    networks:
      - app_net

  cache:
    image: redis:7-alpine
    command: ["redis-server", "--appendonly", "yes"]
    volumes:
      - cache_data:/data
    healthcheck:
      test: ["CMD", "redis-cli", "PING"]
      interval: 5s
      timeout: 3s
      retries: 10
    networks:
      - app_net

  client:
    image: alpine:3.20
    command: ["sh", "-c", "while true; do sleep 3600; done"]
    environment:
      WEB_URL: http://web:80
      CACHE_HOST: cache
      CACHE_PORT: "6379"
    networks:
      - app_net

networks:
  app_net:

volumes:
  cache_data:
```

Những điểm cần hiểu trước khi chạy:

| Thành phần | Tác động |
|---|---|
| `sleep 12; exec nginx ...` | Container `web` ở trạng thái running nhờ shell nhưng Nginx chưa phục vụ HTTP trong khoảng đợi. |
| `web.healthcheck` | Kiểm tra HTTP **bên trong container** ở cổng 80; trả exit code 0 khi thành công. |
| `start_period: 15s` | Cung cấp khoảng khởi động cho healthcheck; một lần kiểm tra thành công có thể đánh dấu healthy ngay trong giai đoạn này. |
| `cache.healthcheck` | Kiểm tra Redis phản hồi `PING`; không chứng minh nghiệp vụ đã xử lý tất cả yêu cầu. |
| `client` không có healthcheck | `up --wait` không thể suy ra client đã gọi web/cache thành công chỉ từ trạng thái running. |
| `cache_data:/data` | Named volume lưu Redis AOF; tồn tại độc lập với vòng đời container. |
| `127.0.0.1:8094:80` | Host gọi port 8094; container khác dùng `web:80` trên network. |
| `WEB_URL`, `CACHE_HOST` | Environment của client thể hiện cách kết nối qua tên service, không hard-code IP. |

**Lưu ý:** Redis trong lab không cấu hình mật khẩu và không publish port. Chỉ dùng trong môi trường thực hành cô lập; ứng dụng thật cần credential/secrets, network isolation và quyền truy cập phù hợp. Trường `WEB_PORT` dùng nội suy Compose trước khi tạo container, có thể đổi nếu port host đang bị chiếm.

### 4.2. Kiểm tra cấu hình và chuẩn bị image

Tại thư mục `wait-lab`:

```bash
docker compose version
docker compose up --help
docker compose config --quiet
docker compose config --services
docker compose pull
```

`docker compose pull` chỉ chuẩn bị image trên Docker Engine, không tạo container; kéo image trước giúp kết quả thí nghiệm ít bị nhiễu bởi thời gian download. Nếu `docker compose up --help` không liệt kê `--wait`, dùng phần **phương án dự phòng** ở mục 7, thay vì chạy bước có cờ không được hỗ trợ.

### 4.3. Khởi chạy với --wait

Khi Compose CLI có hỗ trợ:

```bash
docker compose up -d --wait --wait-timeout 90
```

Trong trường hợp thông thường, CLI sẽ không hoàn tất thành công bước chờ cho đến khi:

- `web` qua thời gian khởi tạo và healthcheck HTTP đạt `healthy`.
- `cache` có healthcheck trả `healthy`.
- `client` được tạo/start và ở trạng thái `running`; do không có healthcheck, đó là mức kiểm tra của Compose dành cho service này.

**Không phải cứ chờ đúng 12 giây:** lịch kiểm tra, lịch khởi động các container, trạng thái cache/image và thời gian ứng dụng phản hồi đều ảnh hưởng mốc hoàn tất. `--wait-timeout 90` đặt giới hạn để script không phải chờ vô hạn; nó không có nghĩa container chắc chắn healthy sau đúng 90 giây.

Sau đó kiểm tra:

```bash
docker compose ps --all
docker compose logs --timestamps --tail=50 web
docker compose logs --timestamps --tail=50 cache
```

`web` và `cache` dự kiến có trạng thái health `healthy` nếu hai ứng dụng hoạt động bình thường. `client` thường chỉ hiện trạng thái running vì không định nghĩa healthcheck.

### 4.4. Kiểm tra từ đúng vị trí của client

Từ **container `client`**, thử HTTP và xem biến cấu hình:

```bash
docker compose exec client printenv WEB_URL
docker compose exec client wget -q -O /dev/null http://web:80
docker compose exec client printenv CACHE_HOST
```

Địa chỉ `web:80` được phân giải trên network Compose, không cần dùng host port 8094. Từ **Docker host**, kiểm tra:

```bash
curl -I http://127.0.0.1:8094
```

Kiểm tra Redis bằng client có trong image Redis:

```bash
docker compose exec cache redis-cli PING
```

Kết quả `PONG` thể hiện Redis trả lời lệnh `PING`. Nếu muốn kiểm thử kết nối Redis **từ container `client`**, phải có công cụ Redis client hoặc ứng dụng thực sự ở đó; lệnh `wget` HTTP không thể thay thế protocol Redis.

**Quan trọng:** Các lệnh thử HTTP, Redis và nghiệp vụ **sau** `up --wait` vẫn có ích. Chúng kiểm tra thêm con đường thực tế từ client tới dependency, vượt ra ngoài phép thử healthcheck có thể được chạy cục bộ trong từng container.

### 4.5. So sánh với up -d không có --wait

Tháo và dựng lại stack trong môi trường lab, giữ lại named volume:

```bash
docker compose down
docker compose up -d
docker compose ps --all
```

Ngay sau `up -d`, có thể thấy `web` running nhưng health `starting`, do Nginx còn đợi trước khi lắng nghe HTTP. Nếu gọi `web:80` ngay thời điểm này, lệnh có thể thất bại. Kết quả phụ thuộc **tốc độ host và thời điểm kiểm tra**; không nên viết test khẳng định request đầu tiên bắt buộc phải lỗi trên mọi máy.

Sau khi Nginx thực sự ready:

```bash
docker compose exec client wget -q -O /dev/null http://web:80
docker compose ps --all
```

So sánh hai lần chạy: `up -d` khởi động mà **không thực hiện cùng bước chờ readiness của `--wait`**; `up -d --wait` có thêm cổng kiểm tra trạng thái project.

## 5. Thử nghiệm timeout: --wait không thể sửa service unhealthy

Một trong các bài học quan trọng là **cờ chờ không chữa được healthcheck sai hoặc ứng dụng lỗi**. Trong lab, bạn có thể cố ý sửa healthcheck của `web` thành lệnh luôn thất bại:

```yaml
  web:
    # Giữ nguyên các trường image, command, ports, networks...
    healthcheck:
      test: ["CMD-SHELL", "exit 1"]
      interval: 3s
      timeout: 2s
      retries: 10
      start_period: 15s
```

Đây là **đoạn cần thay trong service web**, không phải một file Compose đầy đủ. Từ cấu hình đã sửa, thử:

```bash
docker compose up -d --force-recreate --wait --wait-timeout 30
```

Do healthcheck luôn exit code 1, `web` không thể đạt healthy; lệnh chờ sẽ thất bại (có thể do timeout hoặc service được xác định unhealthy, tùy phiên bản Compose và thời điểm). **Không dựa vào một chuỗi thông báo lỗi duy nhất**; kiểm tra exit code của lệnh và trạng thái/log thực tế.

`--force-recreate` chỉ dùng trong lab để đảm bảo chạy lại container với cấu hình hiện hành. Nó có thể ngắt kết nối đang mở; không lạm dụng trong hệ thống đang phục vụ người dùng.

Khi lệnh thất bại:

```bash
docker compose ps --all
docker compose logs --timestamps --tail=100 web
```

Đừng suy luận rằng các container đã được xóa chỉ vì `up --wait` thất bại; hãy kiểm tra `ps --all` và chủ động cleanup theo quy trình. **Khôi phục healthcheck HTTP** ở mục 4 rồi chạy lại:

```bash
docker compose up -d --wait --wait-timeout 90
```

Nếu đã chỉnh file cấu hình hoặc image và ứng dụng không áp dụng thay đổi như mong đợi, kiểm tra Compose có recreate service tương ứng chưa. Với thay đổi đã được Compose nhận diện, `up -d` có thể tạo lại container; `docker compose restart` đơn thuần không phải lệnh cập nhật mọi thay đổi Compose YAML.

## 6. Phân biệt up --wait, depends_on, restart và compose wait

Các cơ chế liên quan **không thay thế được nhau**:

| Cơ chế | Mục tiêu | Giới hạn |
|---|---|---|
| `docker compose up -d` | Tạo/khởi động các container service ở nền. | Không chờ tất cả ứng dụng ready. |
| `docker compose up -d --wait` | Chờ trạng thái running/healthy của các service trong project, khi CLI hỗ trợ. | Service không healthcheck có thể chỉ cần running; không tự kiểm thử nghiệp vụ. |
| `depends_on: [cache]` | Điều phối thứ tự dependency được start trước dependent. | Tương ứng điều kiện `service_started`, không chờ health mặc định. |
| `depends_on: cache: condition: service_healthy` | Chờ **dependency cụ thể** healthy trước khi start dependent. | Là quan hệ startup; không giám sát health liên tục của mọi service. |
| `restart: unless-stopped` ở cấp service | Docker Engine có thể restart container khi tiến trình chính thoát theo chính sách. | **Không tự restart** container chỉ vì healthcheck chuyển sang unhealthy. |
| `docker compose restart SERVICE` | Khởi động lại container/service đã có. | Không tự đọc lại toàn bộ environment/mount/config thay đổi như recreate. |
| `docker compose wait` | Chờ container của service **dừng**. | **Không phải** cờ chờ ứng dụng healthy. |

### up --wait và depends_on: service_healthy nên dùng cùng nhau khi nào?

Ví dụ một API chỉ được start sau khi database healthy:

```yaml
services:
  db:
    image: postgres:16-alpine
    # Trong dự án thật cần cấu hình DB và healthcheck đầy đủ.

  api:
    image: example.invalid/team/api:dev  # Image giả để minh họa
    depends_on:
      db:
        condition: service_healthy
```

Đây chỉ là **sơ đồ cú pháp**, không phải file để chạy ngay: image API là placeholder và DB còn thiếu environment, secret, healthcheck cụ thể.

`depends_on: condition: service_healthy` điều phối **API chờ một dependency** trong lúc Compose khởi động. `up --wait` là bước chờ trạng thái **project** trước khi command kết thúc. Trong một project thật, bạn có thể cần cả hai: API chỉ start sau khi database healthy, còn pipeline chỉ bắt đầu integration test khi các service có healthcheck đều đạt tiêu chí.

### up --wait không tự restart container unhealthy

Docker có thể báo container **running (unhealthy)**. Điều này không có nghĩa tiến trình chính đã thoát. Các restart policy thông dụng như `always` hoặc `unless-stopped` chủ yếu xử lý tình huống container dừng/tiến trình chính thoát theo quy tắc của Docker Engine, **không tự kích hoạt restart chỉ vì healthcheck thất bại**.

Nếu healthcheck luôn thất bại vì endpoint sai hoặc secret thiếu, thêm restart policy không chữa được nguyên nhân. Hãy đọc log, kiểm tra command/credential và sửa ứng dụng/healthcheck.

## 7. Phương án dự phòng khi Compose CLI không có --wait

Trong một số runner CI hoặc máy phát triển cũ, `docker compose up --help` có thể không liệt kê `--wait`. Khi đó:

1. Dùng `docker compose up -d` để khởi động stack.
2. **Tự kiểm tra readiness** bằng một phép thử phản ánh luồng mà test sẽ dùng.
3. Đặt **timeout hoặc số lần thử tối đa**, không dùng vòng lặp vô hạn.
4. Nếu hết hạn, in `ps` và `logs` để chẩn đoán; trả mã lỗi cho pipeline.
5. Bảo đảm cleanup luôn được gọi trong khối finally/after_script của CI.

### 7.1. Ví dụ Bash cho Linux, macOS hoặc runner có Bash

Giả sử dùng nguyên lab ở mục 4, shell là **Bash**:

```bash
docker compose up -d

ready=0
for attempt in $(seq 1 30); do
  if docker compose exec -T client wget -q -O /dev/null http://web:80 \
     && docker compose exec -T cache redis-cli PING >/dev/null; then
    ready=1
    break
  fi

  echo "Stack not ready, attempt $attempt/30"
  sleep 2
done

if [ "$ready" -ne 1 ]; then
  echo "Readiness timeout" >&2
  docker compose ps --all
  docker compose logs --tail=100 web cache client
  exit 1
fi

echo "Stack ready for integration tests"
```

Phép thử trên chạy **từ container client** tới Nginx và kiểm tra Redis. Nó kiểm tra luồng thực tế tốt hơn việc chỉ đợi 30 giây theo một `sleep` cố định. Tùy chọn `exec -T` tắt cấp phát pseudo-TTY, hữu ích trong CI.

Vòng lặp có tối đa 30 lần thử, mỗi lần trễ 2 giây **ngoài** thời gian thực thi các lệnh. Nếu cần thời hạn cứng, còn phải cấu hình timeout cho chính từng request/lệnh kiểm tra; đừng mặc định “30 × 2 giây” là tổng thời gian tối đa chính xác trong mọi môi trường.

### 7.2. Ví dụ PowerShell trên Windows

Nếu runner dùng **PowerShell**, không copy vòng lặp Bash nguyên văn:

```powershell
docker compose up -d

$ready = $false
for ($attempt = 1; $attempt -le 30; $attempt++) {
    docker compose exec -T client wget -q -O /dev/null http://web:80 *> $null
    $webOk = $LASTEXITCODE -eq 0

    docker compose exec -T cache redis-cli PING *> $null
    $cacheOk = $LASTEXITCODE -eq 0

    if ($webOk -and $cacheOk) {
        $ready = $true
        break
    }

    Start-Sleep -Seconds 2
}

if (-not $ready) {
    docker compose ps --all
    docker compose logs --tail=100 web cache client
    throw "Stack readiness timeout"
}
```

Đây là phương án tương đương về logic; môi trường CI thật cần tích hợp bước cleanup trong cơ chế after/finally riêng, thay vì trông chờ lệnh `down` chạy nếu script đã throw/exit.

### 7.3. Nếu bộ kiểm thử không thể chạy trong container?

Một test runner chạy **trên host** có thể kiểm tra cổng đã publish:

```bash
curl --fail --silent --show-error http://127.0.0.1:8094/
```

Nhưng nó **không trực tiếp chứng minh** các service nội bộ như Redis có thể được truy cập từ API container. Ngược lại, gọi `web:80` từ client container không chứng minh firewall/LAN route của một máy ngoài host hoạt động. Hãy đặt readiness probe đúng **đường mạng** mà hệ thống hoặc test thật sẽ sử dụng.

**Điểm cốt lõi của fallback:** dùng các phép kiểm tra có thời hạn và có ý nghĩa, không dùng `docker compose wait` thay thế cho `up --wait` và không thêm `sleep 60` như một cách chữa chung mọi lỗi.

## 8. Dùng up --wait trong CI cho stack kiểm thử tích hợp

Một trình tự hợp lý, khi runner xác nhận Compose CLI có hỗ trợ `--wait`:

```bash
docker compose -p ci-example -f compose.yaml config --quiet
docker compose -p ci-example -f compose.yaml up -d --wait --wait-timeout 90
docker compose -p ci-example -f compose.yaml ps --all

# Bộ test thật của dự án chạy ở đây.
docker compose -p ci-example -f compose.yaml exec -T client wget -q -O /dev/null http://web:80

# Cleanup phải được CI bảo đảm chạy cả khi một bước phía trên lỗi.
docker compose -p ci-example -f compose.yaml down
```

Trong ví dụ, `ci-example` chỉ là tên project minh họa. Khi nhiều job chạy song song trên cùng Engine, nên tạo project name **duy nhất cho mỗi job** và dùng lại **cùng `-p`, `-f`, profile và biến môi trường** cho cả up, kiểm thử, log và down. Nếu không, một job có thể xung đột port/volume hoặc cleanup nhầm project khác.

**Lệnh `down` nằm cuối đoạn Bash không tự bảo đảm sẽ được chạy khi một lệnh test thất bại** nếu shell/runner dừng script ngay. Trong CI thực, hãy đặt cleanup ở `finally`, `after_script` hoặc job teardown được cấu hình để chạy dù test fail.

Nếu không muốn publish cổng host cho các job chạy song song, bộ kiểm thử có thể chạy trong một container cùng Compose network và gọi service theo tên DNS. Với pipeline cần truy cập host port, cấp port riêng theo job hoặc dùng cơ chế cấp cổng động và đọc lại bằng `docker compose port`.

### Bảo vệ dữ liệu và secrets trong test

- Redis/PostgreSQL cần dữ liệu bền vững qua recreate thì dùng **named volume**, không dựa vào writable layer của container.
- `docker compose down` mặc định giữ named volume; chỉ thêm `--volumes` nếu dữ liệu test thật sự dùng một lần và đã xác minh đúng project.
- Secret runtime (database password, API token) phải được cấp từ secret store/file an toàn; **`--wait` không kiểm tra bí mật có đúng hay không**, trừ khi healthcheck thực tế cần nó.
- Không in password/token vào healthcheck, URL, `docker compose config` công khai hoặc log pipeline.
- Khi healthcheck thất bại vì config/credential, hãy đọc log có kiểm soát và tránh “sửa” bằng cách bỏ healthcheck để test chạy tiếp.

## 9. Chẩn đoán khi up --wait chậm, timeout hoặc thất bại

Bộ lệnh kiểm tra cơ bản:

```bash
docker compose version
docker compose up --help
docker compose config --quiet
docker compose ps --all
docker compose logs --timestamps --tail=100 web
docker compose logs --timestamps --tail=100 cache
docker compose logs --timestamps --tail=100 client
```

Nếu cần xem trạng thái healthcheck cụ thể, có thể dùng:

```bash
docker compose ps -q web
```

Lấy container ID thực tế từ lệnh trên, rồi thay `WEB_CONTAINER_ID` trong lệnh dưới bằng ID đó:

```bash
docker inspect --format '{{json .State.Health}}' WEB_CONTAINER_ID
```

Đừng hard-code tên container vì project name và cách đặt tên có thể khác nhau giữa các môi trường. Output healthcheck có thể chứa stdout/stderr của các probe; không đưa bí mật vào lệnh healthcheck.

### Bảng suy luận theo triệu chứng

| Triệu chứng | Khả năng cần kiểm tra | Hướng xử lý |
|---|---|---|
| `unknown flag: --wait` | CLI không hỗ trợ cờ này. | Kiểm tra `up --help`, nâng cấp nếu được phép hoặc dùng fallback bounded polling. |
| `up -d` thành công nhưng `web` còn `starting` | Container running nhưng Nginx chưa ready. | Đọc healthcheck, log và thử HTTP sau khi khởi động. |
| `up --wait` hết timeout | Healthcheck chưa đạt, dependency chậm, lỗi mount/secret hoặc timeout đặt quá ngắn. | Dùng `ps --all`, `logs`, kiểm tra healthcheck thực chất; không chỉ tăng timeout vô hạn. |
| `web` `unhealthy` | HTTP probe lỗi, Nginx chưa lắng nghe hoặc cấu hình sai. | Kiểm tra command, cổng nội bộ, log và mã thoát probe. |
| `client` running nhưng test của client vẫn lỗi | Không có healthcheck cho client; `--wait` chỉ biết container running. | Chạy test/healthcheck phản ánh luồng client tới dependencies. |
| Redis healthy nhưng test API thất bại | Redis PING không kiểm thử toàn bộ auth/data/quyền hoặc test cần service khác. | Kiểm tra các dependency và nghiệp vụ mà API cần. |
| `--wait` thành công rồi service crash | `--wait` chỉ là cổng kiểm tra startup, không giám sát liên tục. | Xem restart policy, log, metric và thiết kế retry. |
| `docker compose wait` không trả về | Đang chờ container **stop**, không phải chờ healthy. | Dùng `up --wait` nếu có, hoặc readiness polling. |
| CI chạy hai stack nhưng gặp lỗi bind port | Cùng publish host port dù project name khác nhau. | Cấp cổng khác hoặc cho test kết nối nội bộ qua Compose network. |

### Đánh giá healthcheck trước khi tăng wait-timeout

Healthcheck có các tham số:

```yaml
healthcheck:
  test: ["CMD-SHELL", "wget -q -O /dev/null http://127.0.0.1:80/ || exit 1"]
  interval: 3s
  timeout: 2s
  retries: 10
  start_period: 15s
```

- **`test`**: phải trả exit code 0 khi đạt yêu cầu và nonzero khi thất bại.
- **`interval`**: khoảng cách thông thường giữa các lần probe.
- **`timeout`**: thời hạn cho **một lần probe**.
- **`retries`**: số lần thất bại liên tiếp dùng để đánh giá unhealthy theo quy tắc healthcheck.
- **`start_period`**: giai đoạn khởi động được xử lý đặc biệt với failure; **không phải độ trễ bắt buộc trước khi healthy**.

Nếu Nginx lắng nghe chậm nhưng bình thường, `start_period`/timeout phù hợp giúp tránh unhealthy giả. Nhưng nếu ứng dụng sai port hoặc secret thiếu, tăng `--wait-timeout` chỉ kéo dài thời gian chờ trước khi báo lỗi.

## 10. Giới hạn quan trọng và cách tránh ngộ nhận

### 10.1. up --wait không thay thế depends_on

`depends_on` mô tả **thứ tự và điều kiện khởi động giữa các service**. `up --wait` mô tả **khi nào lệnh up trả về cho người gọi**. Nếu API phải chờ DB healthy trước lúc start, khai báo `depends_on: condition: service_healthy`. Nếu script CI phải chờ cả project đạt các điều kiện running/healthy, dùng `up --wait` khi hỗ trợ. Hai cơ chế có thể phối hợp, không nên nhầm là một.

### 10.2. up --wait không có nghĩa “test thành công”

Một healthcheck `redis-cli PING` không chứng minh dữ liệu đã được migrate, user có quyền truy cập, TLS đúng hay API có chức năng nghiệp vụ mong muốn. Sau bước wait cần vẫn chạy **integration tests thực sự**, có assertion, timeout và ghi log khi lỗi.

### 10.3. up --wait không khôi phục service khi unhealthy

`--wait` không tự restart, tái tạo, rollback hoặc thay thế container đang unhealthy. Các restart policy thông thường cũng không tự restart chỉ vì healthcheck unhealthy. Hãy kiểm tra nguyên nhân healthcheck failure, process exit, quyền mount/volume, network, secret và cấu hình ứng dụng.

### 10.4. up --wait không phải giám sát liên tục

Sau khi lệnh trả về, service có thể mất kết nối bất kỳ lúc nào. Ứng dụng phải có timeout, reconnect/retry, cơ chế phục hồi và giám sát thích hợp. DNS service name giúp tránh hard-code IP khi container recreate, nhưng kết nối TCP cũ vẫn có thể bị ngắt.

### 10.5. up --wait chỉ có ý nghĩa trong đúng Compose project/context

Kết quả phụ thuộc vào **Docker Engine**, project name, file Compose, profiles và biến môi trường của lần gọi đó. Nếu pipeline dùng `-p ci-123` khi up nhưng quên `-p` khi kiểm tra/log/down, dữ liệu quan sát có thể thuộc một project khác. Trước cleanup hay sửa trạng thái, kiểm tra context và áp dụng cùng bộ tham số.

## 11. Bài thực hành tự kiểm tra

**Bài 1 — Kiểm tra khả năng CLI.** Trên máy thực hành, dùng hai lệnh nào để xác nhận Compose CLI hỗ trợ `up --wait` và `--wait-timeout`? Khi CLI trả `unknown flag`, cần làm gì thay vì ép chạy tiếp?

**Bài 2 — Phân biệt running và healthy.** Vì sao `web` trong lab có thể running trong khoảng `sleep 12` dù HTTP chưa trả kết quả? `up --wait` có healthcheck sẽ chờ điều gì?

**Bài 3 — Service không healthcheck.** `client` đã running nhưng chưa kiểm tra HTTP từ `client`. Vì sao `up --wait` không thể tự khẳng định đường kết nối `client → web` hoạt động? Bạn sẽ bổ sung kiểm tra nào?

**Bài 4 — Giới hạn thời gian chờ.** So sánh `up -d`, `up -d --wait` và `up -d --wait --wait-timeout 90`. Cờ nào xác định giới hạn cho bước chờ? Nó có thay thế timeout của từng HTTP request không?

**Bài 5 — Thử healthcheck thất bại.** Đổi `web.healthcheck.test` thành `exit 1`, chạy với `--wait-timeout 30` và quan sát kết quả. Tại sao tăng timeout không chữa được một healthcheck luôn thất bại?

**Bài 6 — Phân biệt các lệnh gần tên.** Giải thích vì sao `docker compose wait` không phải một cách khác để đợi web healthy. `depends_on: condition: service_healthy` khác `up --wait` ở phạm vi nào?

**Bài 7 — Chọn readiness probe.** Redis `PING` thành công nhưng integration test về quyền truy cập dữ liệu lỗi. Bạn sẽ bổ sung phép thử nghiệp vụ ra sao và vì sao không nên biến healthcheck thành kiểm thử end-to-end rất nặng?

**Bài 8 — CLI cũ và fallback.** Với môi trường không hỗ trợ `--wait`, hãy mô tả vòng lặp kiểm tra có số lần thử tối đa, timeout cho request, log chẩn đoán và cleanup khi thất bại. Tại sao `sleep 60` cố định kém phù hợp?

**Bài 9 — CI song song.** Hai job chạy cùng Docker Engine, mỗi job có project name khác nhưng cùng publish cổng host 8094. Vì sao vẫn xảy ra xung đột? Làm cách nào để integration test chỉ dùng DNS service trên network mà không publish cổng host?

**Bài 10 — Dữ liệu Redis và cleanup.** Ghi key vào Redis, chạy `down` và `up -d --wait` rồi đọc lại. Vì sao key còn nếu AOF/volume hoạt động bình thường? Hậu quả của `down --volumes` là gì?

**Bài 11 — Unhealthy và restart.** Container `web` vẫn running nhưng health báo unhealthy. Vì sao thêm `restart: unless-stopped` không tự bảo đảm nó restart do healthcheck thất bại? Bạn cần kiểm tra những lớp thông tin nào?

### Kết thúc lab

Khi hoàn tất, ở **đúng thư mục dự án và đúng project**:

```bash
docker compose down
```

Lệnh `down` mặc định xóa container/network do Compose quản lý nhưng **giữ named volume `cache_data`**. Chỉ chủ động xóa volume khi chắc chắn không cần dữ liệu test; không dùng `--volumes` như biện pháp chữa lỗi healthcheck.

## 12. Ghi nhớ

- **`docker compose up --wait`** (và `--wait-timeout`) chỉ dùng khi **Compose CLI đang chạy thực sự hỗ trợ**; kiểm tra bằng `docker compose version` và `docker compose up --help`.
- **`up --wait` chờ service running hoặc healthy** theo cấu hình; với service **có healthcheck**, nó hữu ích để đợi healthy; không có healthcheck thì running có thể là đủ.
- **`up -d`, `depends_on`, `up --wait` và `docker compose wait` có ý nghĩa khác nhau**. Đặc biệt `docker compose wait` chờ container dừng, không phải readiness.
- **`--wait-timeout` đặt giới hạn cho bước chờ, không tự khắc phục service unhealthy**. Khi lỗi, kiểm tra `ps`, `logs`, healthcheck và exit code.
- **Readiness kỹ thuật không thay thế kiểm thử nghiệp vụ hoặc phục hồi runtime**. Dùng healthcheck có ý nghĩa, retry/reconnect, secrets/volume đúng và cleanup CI đáng tin cậy.
