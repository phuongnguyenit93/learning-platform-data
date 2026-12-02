# Xử lý giới hạn kích thước yêu cầu và thời gian tải lên

> **Chương:** Mạng và TLS. **Học phần:** DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_NEXUS — học vận hành Sonatype Nexus Repository để quản lý, phân phối và kiểm soát artifact trong chuỗi build/phát hành, gồm hosted/proxy/group repository, Maven, npm, Docker registry, chính sách lưu giữ, quyền truy cập, CI/CD, sao lưu và xử lý sự cố.

## 1. Bài toán: upload lớn thất bại trước khi artifact vào Nexus

Một pipeline build image container 2,4 GB và publish lên Nexus. Package vài chục MB vẫn upload thành công, nhưng image lớn bị lỗi sau vài phút. Có lần client nhận HTTP 413, lần khác nhận 504 Gateway Timeout hoặc kết nối bị reset. Retry liên tục không giải quyết được và có thể tạo thêm tải cho Nexus.

Đường upload thường qua nhiều lớp: package manager/Docker client, load balancer hoặc WAF, reverse proxy/Ingress, TLS termination/network, Nexus Repository, blob store và storage backend. Mỗi lớp có thể giới hạn request body, thời gian nhận body, thời gian gửi tới upstream, thời gian chờ response, dung lượng tạm và băng thông. Giới hạn nhỏ nhất hoặc timeout ngắn nhất có thể quyết định kết quả.

Sau bài này, người học có thể:

1. Xác định lớp phát sinh lỗi 413/408/502/504 khi upload artifact.
2. Phân biệt request body limit với buffer, timeout, quota và dung lượng blob store.
3. Cấu hình NGINX reverse proxy/Ingress cho upload lớn theo đúng phạm vi.
4. Phân biệt timeout inbound upload với timeout HTTP outbound của Nexus proxy repository.
5. Kiểm thử upload theo kích thước/tốc độ, xác minh checksum và theo dõi log.
6. Thiết kế retry, staging, capacity và giới hạn theo repository mà không mở quá rộng toàn hệ thống.

Tên host, repository, kích thước và cấu hình trong bài là ví dụ. Giá trị production phải dựa trên workload, hạ tầng và phiên bản thực tế.

## 2. Hiểu đường đi của một upload

```mermaid
flowchart LR
    C["Client / CI"] --> LB["Load balancer / WAF"]
    LB --> RP["NGINX / Ingress"]
    RP --> N["Nexus Repository"]
    N --> B["Blob store"]
    B --> S["Disk / object storage"]
    RP -. "413 / 408 / 504" .-> E["Proxy rejects or times out"]
    N -. "4xx / 5xx" .-> F["Nexus rejects or fails"]
    S -. "I/O / capacity" .-> G["Storage failure"]
```

Một request chỉ thành công khi các lớp chấp nhận kích thước, duy trì kết nối đủ lâu, xử lý body đúng và ghi được dữ liệu xuống storage. Không có một tham số duy nhất trong Nexus thay thế cấu hình của reverse proxy, Ingress, load balancer và client.

### 2.1. Phân biệt các loại giới hạn

| Khái niệm | Ý nghĩa | Nơi có thể đặt giới hạn |
| --- | --- | --- |
| Maximum request body | Tổng kích thước body tối đa của một request | NGINX client_max_body_size, Ingress proxy-body-size, WAF |
| Buffer size | Dữ liệu giữ trong RAM trước khi ghi/chuyển tiếp | Proxy body buffer, request buffering |
| Temporary disk | Nơi lưu body khi proxy buffer | NGINX client body temp path, container ephemeral storage |
| Client body timeout | Thời gian chờ giữa các lần đọc body từ client | NGINX client_body_timeout |
| Proxy send timeout | Thời gian chờ giữa các lần ghi request tới upstream | NGINX proxy_send_timeout |
| Proxy read timeout | Thời gian chờ giữa các lần đọc response từ upstream | NGINX proxy_read_timeout |
| Application processing | Thời gian Nexus xử lý upload/commit asset | Nexus application/JVM |
| Storage capacity | Free space, quota, IOPS và giới hạn object store | Blob store/backend |
| Client timeout | Thời gian client chờ response/giữ kết nối | Docker, Maven, npm, curl, CI runner |

Một file 2 GB không cần 2 GB RAM chỉ vì upload. Buffering có thể ghi body xuống temporary disk hoặc stream dữ liệu, nhưng đổi chế độ buffering sẽ ảnh hưởng retry, disk I/O và behavior của proxy.

### 2.2. Ba nhóm timeout

- **Client-to-proxy:** client có gửi body đủ đều để proxy không timeout không?
- **Proxy-to-Nexus:** proxy có gửi body tới upstream đều và chờ upstream phản hồi đủ lâu không?
- **Nexus-to-remote:** Nexus có chờ remote registry khi thực hiện proxy/cache request outbound không?

Hai nhóm đầu ảnh hưởng upload vào Nexus. Nhóm thứ ba liên quan Nexus lấy nội dung từ remote repository và được cấu hình bằng HTTP Request and Proxy Settings. Tăng outbound Request Timeout không sửa lỗi upload inbound do NGINX hoặc Ingress trả về.

## 3. Đọc mã lỗi để khoanh vùng

HTTP status là manh mối, không phải bằng chứng duy nhất. Đối chiếu response header, request ID, access/error log và thời điểm lỗi ở từng lớp.

| Triệu chứng | Nguyên nhân thường gặp | Nơi kiểm tra trước |
| --- | --- | --- |
| 413 Request Entity Too Large / Content Too Large | Body vượt max body size | WAF, load balancer, NGINX, Ingress |
| 408 Request Timeout | Proxy không nhận header/body đủ nhanh | Client network, client_body_timeout, gateway |
| 499 trong NGINX log | Client đóng kết nối trước khi proxy hoàn tất | Client timeout/cancel, CI job timeout, network |
| 502 Bad Gateway | Upstream đóng/reset, response không hợp lệ hoặc không kết nối được | NGINX error log, Nexus log, network |
| 503 Service Unavailable | Nexus/upstream quá tải hoặc không sẵn sàng | Health, thread pool, storage, load balancer |
| 504 Gateway Timeout | Proxy chờ upstream quá thời gian | proxy_read_timeout/proxy_send_timeout và Nexus |
| Connection reset / broken pipe | Một lớp đóng socket giữa lúc truyền | Log hai đầu, firewall/LB idle timeout, client |
| HTTP 4xx từ Nexus | Sai auth, quyền, repository, format hoặc request | Nexus response/log và repository privilege |
| HTTP 5xx từ Nexus | Lỗi application, database, blob store hoặc backend | Nexus application log và storage health |

413 thường xảy ra trước khi Nexus nhận đầy đủ request. Nếu NGINX access/error log ghi 413 nhưng Nexus request log không có request tương ứng, thay đổi giới hạn ở Nexus sẽ không giúp.

NGINX trả 408 khi client không truyền request body trong khoảng timeout. 499 là mã log nội bộ thường thấy khi client đóng kết nối trước khi NGINX trả response; đây không phải HTTP status do Nexus tạo. Xem [NGINX core module](https://nginx.org/en/docs/http/ngx_http_core_module.html).

## 4. Xác định request size tối đa theo đường đi

Trước khi thay cấu hình, lập bảng mọi hop:

| Lớp | Tham số/nguồn | Việc cần làm |
| --- | --- | --- |
| Client/CI | Upload timeout, body size, retry | Đọc cấu hình và log |
| WAF/API gateway | Max body, idle/request timeout | Kiểm tra policy hạ tầng |
| Load balancer | Request/idle timeout, max payload | Kiểm tra từng listener |
| NGINX/Ingress | client_max_body_size hoặc proxy-body-size | Kiểm tra config/annotation |
| Nexus | Auth, repository format, application health | Kiểm tra response và log |
| Blob store | Free space/quota/IOPS | Kiểm tra backend metrics |

Nếu có CDN, WAF, external ingress, service mesh hoặc nhiều reverse proxy nối tiếp, phải tính đủ từng lớp. Body limit 10 GB ở Ingress không giúp nếu WAF phía trước chỉ cho 1 GB.

### 4.1. Chọn giới hạn theo workload

Xác định kích thước lớn nhất dự kiến theo từng loại artifact, tổng số upload đồng thời, tốc độ mạng tối thiểu, kích thước nén/không nén, cách client chia layer/chunk, temporary disk, blob store quota và yêu cầu bảo mật/DoS.

Đặt giới hạn cao hơn artifact lớn nhất có dự phòng hợp lý, nhưng giới hạn càng cao thì một client có thể tiêu thụ nhiều network, temporary disk và storage hơn. Kết hợp rate/concurrency control thay vì chỉ tăng max body.

## 5. Cấu hình NGINX reverse proxy cho upload lớn

Tài liệu Sonatype về reverse proxy đưa ví dụ NGINX với client_max_body_size 1G, proxy_request_buffering off, proxy_send_timeout 120 và proxy_read_timeout 300. Đây là ví dụ, không phải con số bắt buộc cho mọi môi trường. Sonatype cũng lưu ý proxy_buffering off trong cấu hình reverse proxy. Xem [Run Behind a Reverse Proxy](https://help.sonatype.com/en/run-behind-a-reverse-proxy.html).

### 5.1. Ví dụ cấu hình

Ví dụ virtual host dùng TLS tại NGINX và forward tới Nexus chạy nội bộ port 8081:

```nginx
server {
    listen 443 ssl;
    server_name repo.example.internal;

    ssl_certificate     /etc/nginx/tls/repo-fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/repo-key.pem;

    # Limit request body for this virtual host.
    client_max_body_size 8g;
    client_body_timeout 300s;

    location / {
        proxy_pass http://127.0.0.1:8081;
        proxy_http_version 1.1;

        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto https;

        # Stream the request body to Nexus.
        proxy_request_buffering off;
        proxy_buffering off;

        proxy_connect_timeout 30s;
        proxy_send_timeout 3600s;
        proxy_read_timeout 3600s;
    }
}
```

Các giá trị 8g và 3600s chỉ dùng để minh họa. Chọn theo artifact lớn nhất, network, concurrency, storage và security policy. Nếu Nexus được expose dưới context path, virtual host và proxy_pass phải giữ đúng context path theo hướng dẫn Sonatype; không copy location / cho deployment đang dùng /nexus.

### 5.2. Ý nghĩa directive

| Directive | Vai trò |
| --- | --- |
| client_max_body_size | Giới hạn tổng request body client gửi vào NGINX. Vượt mức trả 413 |
| client_body_timeout | Thời gian giữa hai lần NGINX đọc body từ client |
| proxy_request_buffering off | Chuyển body tới Nexus khi nhận thay vì chờ buffer toàn bộ request |
| proxy_buffering off | Không buffer response từ upstream theo cách mặc định |
| proxy_connect_timeout | Giới hạn thời gian thiết lập kết nối tới Nexus |
| proxy_send_timeout | Giới hạn khoảng thời gian giữa hai lần ghi request tới Nexus |
| proxy_read_timeout | Giới hạn khoảng thời gian giữa hai lần đọc response từ Nexus |

NGINX định nghĩa client_body_timeout, proxy_send_timeout và proxy_read_timeout theo khoảng thời gian giữa các thao tác I/O liên tiếp; chúng **không phải tổng thời lượng truyền file**. Nếu body tiếp tục được truyền đều, request có thể kéo dài hơn timeout đó. Nếu không có dữ liệu/response trong khoảng quy định, proxy đóng kết nối. Xem [NGINX core module](https://nginx.org/en/docs/http/ngx_http_core_module.html) và [NGINX proxy module](https://nginx.org/en/docs/http/ngx_http_proxy_module.html).

### 5.3. Request buffering: bật hay tắt?

Khi proxy_request_buffering bật (mặc định trong NGINX HTTP proxy), NGINX đọc body từ client trước rồi mới gửi tới upstream. Body lớn có thể dùng temporary file. Cách này tách client chậm khỏi upstream nhưng phát sinh disk I/O và cần dung lượng temporary đủ lớn.

Khi proxy_request_buffering off, NGINX chuyển body tới upstream ngay khi nhận. Cách này tránh buffer toàn bộ body trước khi chuyển; đổi lại, nếu đã bắt đầu gửi body tới upstream, request thường không thể chuyển sang upstream khác để retry. Kết nối tới Nexus cần ổn định trong suốt quá trình upload.

- Dùng off cho upload lớn nếu đã kiểm tra streaming tương thích với Nexus và proxy.
- Nếu dùng on, giám sát temp filesystem và đủ dung lượng/inode cho upload đồng thời.
- Không coi request buffering là công cụ tăng max body; client_max_body_size vẫn áp dụng.
- Thử upload bình thường, upload chậm, client ngắt giữa chừng và retry.

## 6. Kubernetes Ingress NGINX

Nếu Nexus chạy sau ingress-nginx, cấu hình thường nằm trong annotation của Ingress hoặc ConfigMap controller. Ví dụ:

```yaml
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: nexus
  namespace: artifacts
  annotations:
    nginx.ingress.kubernetes.io/proxy-body-size: "8g"
    nginx.ingress.kubernetes.io/proxy-read-timeout: "3600"
    nginx.ingress.kubernetes.io/proxy-send-timeout: "3600"
    nginx.ingress.kubernetes.io/proxy-connect-timeout: "30"
    nginx.ingress.kubernetes.io/proxy-request-buffering: "off"
spec:
  ingressClassName: nginx
  rules:
    - host: repo.example.internal
      http:
        paths:
          - path: /
            pathType: Prefix
            backend:
              service:
                name: nexus
                port:
                  number: 8081
```

Manifest minh họa; TLS secret, service port, context path và ingress class phải khớp cluster thực tế. Không thay toàn bộ Ingress production bằng ví dụ này nếu chưa hợp nhất với cấu hình hiện có.

Với ingress-nginx, proxy-body-size ánh xạ tới NGINX client_max_body_size; proxy-read-timeout và proxy-send-timeout đo khoảng giữa thao tác I/O, không phải tổng thời lượng truyền file. Có thể đặt trong annotation hoặc ConfigMap controller. Tránh tăng giới hạn toàn controller nếu chỉ một hostname/repository cần upload lớn. Xem [ingress-nginx ConfigMap](https://github.com/kubernetes/ingress-nginx/blob/main/docs/user-guide/nginx-configuration/configmap.md).

Kiểm tra cấu hình sau khi apply:

```bash
kubectl -n artifacts describe ingress nexus
kubectl -n ingress-nginx get configmap
kubectl -n ingress-nginx logs deploy/ingress-nginx-controller --since=30m
```

Namespace, deployment và ConfigMap phụ thuộc cluster. Xác nhận ingress controller đã reload config; không giả định manifest apply thành công đồng nghĩa NGINX đã dùng giá trị mới.

## 7. HTTP settings của Nexus: inbound và outbound

Đây là điểm dễ nhầm khi xử lý upload.

### 7.1. HTTP Request and Proxy Settings là outbound

Mục Settings → HTTP trong Nexus quản lý request HTTP/HTTPS mà Nexus tự gửi tới remote servers, ví dụ khi proxy repository tải component từ upstream. Tài liệu Sonatype ghi các mặc định:

| Setting | Giá trị mặc định trong tài liệu |
| --- | --- |
| Connection/Socket Retry Attempts | 2 |
| Connection/Socket Timeout | 20 giây |
| Request Timeout | 20 giây |
| Keep Alive Duration | 30 giây |
| Buffer Size | 8 KB |

Connection/Socket Timeout điều khiển thời gian thiết lập kết nối remote; Request Timeout điều khiển thời gian Nexus chờ response sau khi kết nối. Đây là **outbound remote request settings**, không phải request-body maximum của endpoint upload vào Nexus.

Nếu proxy repository timeout khi tải package từ upstream, kiểm tra mục này và network outbound. Nếu NGINX trả 413 khi client push file vào hosted repository, kiểm tra reverse proxy/Ingress body limit trước. Xem [HTTP Request and Proxy Settings](https://help.sonatype.com/en/http-request-and-proxy-settings.html).

### 7.2. Không tăng mọi timeout cùng lúc

Tăng timeout có thể giúp artifact lớn qua mạng chậm, nhưng cũng làm connection/session tồn tại lâu hơn khi upstream treo hoặc client cố tình gửi chậm. Hãy xác định timeout của đúng hop, đặt theo bandwidth tối thiểu và thời gian xử lý đo được, thêm margin, giữ connect timeout ngắn hơn timeout truyền dữ liệu, giới hạn concurrency/request rate và thử trường hợp Nexus/backend không phản hồi.

## 8. Blob store, temporary disk và dung lượng

Một request có thể qua proxy nhưng vẫn thất bại khi Nexus lưu asset. Đừng nhầm HTTP max body với storage capacity.

| Thành phần | Rủi ro |
| --- | --- |
| NGINX client body temp path | Hết dung lượng khi buffering request |
| NGINX proxy temp path | Hết dung lượng khi buffer response lớn |
| Container ephemeral storage | Pod bị eviction hoặc filesystem đầy |
| Nexus data directory | Thiếu chỗ cho application data/logs |
| Blob store filesystem | Hết block/inode, quota hoặc mount read-only |
| Object storage | Quota, throttling, latency hoặc credential lỗi |
| JVM heap | Pressure do workload/concurrency; không phải nơi lưu toàn bộ artifact |

Không đặt NGINX temp path và Nexus blob store trên cùng volume nhỏ mà không tính peak usage. Nếu buffering off, temporary body file có thể ít hơn nhưng blob store vẫn cần dung lượng cho blob, metadata và upload được commit.

### 8.1. Ước tính temporary capacity

Giả sử 6 CI job upload đồng thời, mỗi artifact 4 GB. Nếu proxy buffer request body xuống temp disk, worst-case body đang buffer có thể cần khoảng:

```text
6 × 4 GB = 24 GB
```

Đây là ước tính sơ bộ, chưa gồm filesystem overhead, log, response temp, retry và headroom. Nếu proxy streaming body, nhu cầu temp cho request có thể thấp hơn; blob store vẫn phải chịu tổng bytes được lưu. Dung lượng blob store còn phụ thuộc số version retention, replication/object versioning và backup.

## 9. Upload lớn an toàn trong CI/CD

```mermaid
flowchart TD
    A["Build artifact vào staging"] --> B["Tính size + SHA-256"]
    B --> C["Kiểm tra ngưỡng và quota"]
    C --> D["Upload vào hosted staging repo"]
    D --> E["Kiểm tra HTTP status"]
    E --> F["Download/HEAD và đối chiếu digest"]
    F --> G{"Hash và metadata hợp lệ?"}
    G -- "Không" --> H["Giữ evidence, đánh dấu failed"]
    G -- "Có" --> I["Promote hoặc publish release"]
```

Khuyến nghị:

- Tính size/hash trước upload và ghi build ID.
- Chỉ upload artifact cần thiết; loại file tạm/duplicate khỏi bundle.
- Dùng repository staging hoặc path versioned, không ghi đè release stable.
- Dùng token publisher riêng; không cấp quyền quản trị repository cho build job.
- Sau upload, tải lại hoặc kiểm tra asset metadata và đối chiếu SHA-256.
- Chỉ promote sau khi test, scan, approval và verify hoàn tất.
- Retry có backoff; không retry vô hạn với 413, 401 hoặc 403.
- Với 5xx/reset, kiểm tra PUT/push có thể đã commit một phần hoặc hoàn tất phía server hay chưa.

### 9.1. Phân biệt lỗi có thể retry

| Lỗi | Retry? | Hành động |
| --- | --- | --- |
| 413 | Không | Sửa body limit tại lớp trả 413 |
| 401/403 | Không | Sửa credential/permission |
| 400/404 | Không | Sửa request, repository, path hoặc format |
| 408/429 | Có điều kiện | Backoff, kiểm tra rate limit/request status |
| 502/503/504 | Có điều kiện | Kiểm tra upstream/Nexus/storage trước retry |
| Connection reset | Có điều kiện | Kiểm tra server đã nhận/commit artifact chưa |
| Hash mismatch | Không promote | Giữ evidence, tải lại và xác minh artifact |

Retry upload không luôn idempotent theo semantics của mọi package format. Với package version bất biến hoặc Docker manifest/layer, kiểm tra trạng thái repository trước khi gửi lại. Không tăng retry count để che lỗi cấu hình cố định.

## 10. Kiểm thử có kiểm soát

Thử trên repository lab và file vô hại. Không dùng production release path để tạo upload lỗi có chủ đích.

### 10.1. Tạo file test

Linux:

```bash
fallocate -l 256M upload-test-256m.bin
sha256sum upload-test-256m.bin
```

PowerShell:

```powershell
$path = "upload-test-256m.bin"
$size = 256MB
$stream = [System.IO.File]::Create($path)
try {
    $stream.SetLength($size)
}
finally {
    $stream.Dispose()
}
Get-FileHash $path -Algorithm SHA256
```

File sparse có thể không tiêu thụ cùng lượng dung lượng vật lý như file có nội dung thật. Khi benchmark băng thông/I/O, tạo file với dữ liệu thực hoặc công cụ sinh dữ liệu được phê duyệt.

### 10.2. Upload bằng curl

```bash
curl --fail-with-body --show-error --silent \
  --user "$NEXUS_USER:$NEXUS_PASSWORD" \
  --upload-file ./upload-test-256m.bin \
  --write-out "HTTP=%{http_code} SIZE_UPLOAD=%{size_upload} TIME=%{time_total}\n" \
  "https://repo.example.internal/repository/raw-upload-lab/network-test/upload-test-256m.bin"
```

Credential phải được cấp qua secret manager/runtime environment, không ghi vào shell history hoặc pipeline log. Nếu credential có ký tự đặc biệt, dùng credential helper hoặc file bảo vệ phù hợp; không tự nối password vào command line trên máy dùng chung.

### 10.3. Xác minh download và checksum

```bash
curl --fail --location --show-error \
  --output ./downloaded.bin \
  "https://repo.example.internal/repository/raw-upload-lab/network-test/upload-test-256m.bin"

sha256sum upload-test-256m.bin downloaded.bin
```

Hai digest phải khớp. Kiểm tra HTTP status riêng cho upload và download. Nếu upload client timeout, kiểm tra repository trước khi gửi lại; server có thể đã nhận file nhưng response bị mất trên đường về.

### 10.4. Ma trận test

| Test | Cách thực hiện | Kết quả mong đợi |
| --- | --- | --- |
| Dưới body limit | Upload 100 MB khi limit 1 GB | Thành công |
| Vượt body limit | Upload 1,1 GB khi limit 1 GB trong lab | Proxy trả 413 |
| Upload chậm | Giới hạn tốc độ client ở mức đã chọn | Không timeout nếu khoảng ngắt nhỏ hơn timeout |
| Client dừng giữa chừng | Ngắt client trong lab | Request bị hủy; không promote artifact dở |
| Nexus chậm | Mô phỏng delay có kiểm soát | Proxy timeout đúng config, log xác định hop |
| Storage gần đầy | Dùng test environment có quota | Cảnh báo và lỗi storage rõ ràng |
| Upload đồng thời | Chạy nhiều job theo workload | Throughput ổn định, không đầy temp disk |
| Verify sau upload | GET/HEAD và hash | Size/hash đúng |

## 11. Quan sát log và metrics theo từng lớp

Ghi request correlation ID xuyên qua load balancer, NGINX/Ingress và Nexus nếu hạ tầng hỗ trợ. Không ghi credential hoặc nội dung secret.

| Nơi | Dấu hiệu cần xem |
| --- | --- |
| Client/CI | Start/end, bytes sent, timeout, retry, exit code |
| WAF/LB | HTTP status, request size, duration, rule ID, idle timeout |
| NGINX | access status/bytes/request time, error log, upstream status/time |
| Ingress | Annotation/config effective, controller events/logs, pod restart |
| Nexus | Request/application log, repository ID, auth principal, exception |
| Blob store | Free bytes/inodes, IOPS, latency, throttling, quota |
| JVM/host | CPU, heap, GC pause, thread pressure, network/socket |

Các câu hỏi khi điều tra:

1. Request đã tới Nexus chưa?
2. Lớp nào trả status cuối cùng?
3. Lỗi xảy ra ở byte offset hoặc thời điểm nào?
4. Request body được buffer ở RAM, temp disk hay streaming?
5. Nexus có tạo asset/blob hoặc commit component trước khi client timeout không?
6. Retry có upload lại cùng nội dung hay tạo asset/version mới?
7. Storage có đủ dung lượng và hiệu năng ở giờ cao điểm không?

Không chỉ dựa vào response browser; trình duyệt có thể hiển thị lỗi 413 không đầy đủ. Dùng curl/client log cùng proxy/server logs.

## 12. Checklist vận hành và thay đổi cấu hình

Trước khi tăng giới hạn:

- Có thống kê kích thước artifact P50/P95/P99 và maximum thực tế.
- Đã xác định lớp trả 413/408/502/504.
- Đã kiểm tra mọi proxy hop, WAF và load balancer.
- Đã kiểm tra temp disk, ephemeral storage, blob store quota, inode và IOPS.
- Đã đánh giá concurrency, bandwidth và nguy cơ DoS.
- Đã chọn scope cấu hình theo host/path thay vì global nếu có thể.

Khi thay đổi:

1. Lưu config hiện tại và change record.
2. Thay đổi ở staging/lab trước.
3. Validate cú pháp NGINX bằng nginx -t hoặc validate manifest/Ingress.
4. Reload/reconcile controller theo quy trình nền tảng.
5. Upload test dưới ngưỡng, sát ngưỡng và trên ngưỡng.
6. Kiểm tra response, Nexus logs, bytes, temp disk và hash.
7. Theo dõi sau triển khai; giữ rollback config.

Sau thay đổi, đặt cảnh báo cho upload quá lâu, temp disk cao, 413/5xx tăng và blob store gần đầy. Review lại khi thêm CDN/WAF/Ingress hoặc thay client version. Ghi rõ owner và lý do của mỗi exception về kích thước/timeout.

## 13. Bài thực hành: cho phép upload artifact 2 GB qua NGINX

**Bối cảnh lab:** Nexus self-hosted chạy tại 127.0.0.1:8081, expose qua NGINX HTTPS ở repo.example.internal. Raw hosted repository raw-upload-lab dùng cho bài thực hành. Upload 2 GB bị NGINX trả 413 do body limit thấp; sau khi tăng body limit, upload chậm vẫn có thể timeout.

### Thực hiện

1. **Baseline:** ghi current client max body, NGINX/Ingress body size, proxy timeout, WAF/LB settings và blob store free space.
2. **Xác định 413:** kiểm tra NGINX error log và xác nhận Nexus không nhận request hoàn chỉnh.
3. **Chọn limit:** dựa trên artifact lớn nhất được duyệt, đặt body limit đủ margin ở đúng virtual host/location.
4. **Chọn buffering:** quyết định request buffering on/off; ghi nhận tác động tới temp disk và retry.
5. **Timeout:** cấu hình client body timeout, proxy send/read timeout theo tốc độ thấp nhất và thời gian xử lý đo được; hiểu đây là inactivity interval.
6. **Storage:** kiểm tra NGINX temp path và blob store capacity/IOPS trước upload đồng thời.
7. **Reload:** validate config, reload NGINX và xác nhận worker/controller đã nhận config mới.
8. **Upload:** dùng curl đẩy file test 2 GB vào Raw hosted lab, ghi HTTP code, bytes và duration.
9. **Verify:** tải lại file và so SHA-256; kiểm tra repository asset và request log.
10. **Fault test:** thử upload chậm, client cancel và response timeout trong lab; xác định request đã commit hay chưa trước retry.
11. **Concurrency:** chạy số upload đồng thời dự kiến; quan sát temp disk, CPU, storage và latency.
12. **Rollback:** phục hồi config cũ và xác nhận limit/security behavior trở lại đúng policy.
13. **Runbook:** ghi limit theo workload, timeout từng hop, owner, log location và bước chẩn đoán.

### Phiếu nghiệm thu

| Mã | Điều kiện PASS | Bằng chứng |
| --- | --- | --- |
| NET-UP-01 | Xác định hop trả 413 | NGINX/LB log và request ID |
| NET-UP-02 | Body limit đủ cho artifact 2 GB theo policy | Config review và test |
| NET-UP-03 | Timeout đúng lớp, hiểu interval semantics | Config và slow-upload test |
| NET-UP-04 | Request buffering được chọn có lý do | Architecture note và temp-disk metrics |
| NET-UP-05 | Upload 2 GB hoàn tất | Client log và HTTP success |
| NET-UP-06 | Download lại có hash khớp | SHA-256 evidence |
| NET-UP-07 | Upload đồng thời không đầy temp disk/blob store | Capacity metrics |
| NET-UP-08 | Retry không tạo release sai hoặc ghi đè release | Repository state và release record |
| NET-UP-09 | Có cảnh báo 413/5xx, timeout và storage pressure | Alert/dashboard |
| NET-UP-10 | Có rollback và runbook | Change record/runbook |

**Câu hỏi tự kiểm tra:** Vì sao tăng timeout outbound trong Nexus không giải quyết 413 ở NGINX? client_max_body_size khác client_body_timeout thế nào? proxy_send_timeout và proxy_read_timeout đo khoảng thời gian nào? Khi nào nên tắt proxy_request_buffering? Nếu client timeout sau khi server đã nhận file thì trước retry cần kiểm tra gì? Vì sao max body limit cần đặt ở từng hop? Blob store quota khác request body limit ra sao?

Người học đạt yêu cầu khi xác định đúng lớp giới hạn, cấu hình upload lớn có phạm vi, kiểm thử tải lại bằng checksum và chứng minh hệ thống còn đủ temporary storage, blob capacity và khả năng chịu tải đồng thời.

## 14. Tài liệu tham khảo chính thức

- [Sonatype — Run Behind a Reverse Proxy](https://help.sonatype.com/en/run-behind-a-reverse-proxy.html): cấu hình Apache/NGINX cho Nexus, max upload body, request buffering và timeout.
- [Sonatype — HTTP Request and Proxy Settings](https://help.sonatype.com/en/http-request-and-proxy-settings.html): outbound remote HTTP connection/request timeout, retry và defaults.
- [NGINX — HTTP Core Module](https://nginx.org/en/docs/http/ngx_http_core_module.html): client_max_body_size, client_body_timeout và request body handling.
- [NGINX — HTTP Proxy Module](https://nginx.org/en/docs/http/ngx_http_proxy_module.html): proxy_request_buffering, proxy_send_timeout, proxy_read_timeout và buffering.
- [Kubernetes ingress-nginx — ConfigMap](https://github.com/kubernetes/ingress-nginx/blob/main/docs/user-guide/nginx-configuration/configmap.md): proxy-body-size, proxy-read-timeout và proxy-send-timeout.
