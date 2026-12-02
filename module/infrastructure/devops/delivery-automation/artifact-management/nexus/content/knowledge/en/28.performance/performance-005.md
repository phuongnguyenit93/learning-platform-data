# Tối ưu đường truyền và cấu hình reverse proxy cho tệp lớn

## 1. Mục tiêu và bối cảnh

Nexus Repository thường nhận và phân phối artifact từ vài KB đến nhiều GB: Maven package, npm tarball, NuGet package, installer Raw và container image layer. Khi Nexus đặt sau reverse proxy hoặc load balancer, đường truyền có thêm nhiều hop. Cấu hình proxy không phù hợp có thể làm upload bị từ chối, download chậm, request timeout, ghi tạm ra disk quá nhiều hoặc client phải retry toàn bộ tệp.

Mục tiêu là giữ luồng dữ liệu ổn định từ client tới Nexus và ngược lại, kiểm soát tài nguyên proxy, giảm retry không cần thiết và duy trì tính toàn vẹn artifact.

Bài này hướng dẫn tối ưu request/response buffering, streaming, giới hạn request body, timeout, keepalive, HTTP/TLS, download lớn, HTTP Range/resume khi hỗ trợ, Docker/OCI upload, monitoring, benchmark, troubleshooting và rollout.

**Phạm vi:** Ví dụ minh họa Nexus Repository 3 sau reverse proxy Nginx. Directive proxy, connector, endpoint Docker, HTTP behavior và giới hạn upload phụ thuộc proxy/Nexus version, repository format, topology và client. Thử trên staging và kiểm tra tài liệu đúng version trước khi đổi production. Không coi một cấu hình Nginx chung là tối ưu cho mọi format.

## 2. Luồng dữ liệu và vị trí nghẽn

```mermaid
flowchart LR
    C["CI / Developer client"] --> P["Edge proxy / WAF"]
    P --> L["Load balancer"]
    L --> R["Reverse proxy"]
    R --> N["Nexus connector"]
    N --> D["Database metadata"]
    N --> B["Blob store"]
    N --> U["Upstream repository"]
    B --> N --> R --> L --> P --> C
```

Upload lớn đi theo client → proxy → Nexus → blob store; download đi theo hướng ngược lại. Mỗi hop có thể áp dụng TLS, buffer, body-size limit, idle timeout, rate limit hoặc connection limit.

Khi upload thất bại, xác định byte đã tới đâu:
- Client chưa kết nối được proxy.
- Proxy từ chối body do kích thước hoặc WAF policy.
- Proxy nhận body nhưng không chuyển tiếp tới Nexus.
- Nexus nhận request nhưng connector/repository từ chối.
- Nexus ghi blob thất bại do storage/quota.
- Response timeout sau khi server đã nhận xong, khiến client retry và tạo request trùng.

Không kết luận lỗi storage chỉ từ HTTP 502/504. Đối chiếu status, request ID, byte count và timestamp ở client, từng proxy hop và Nexus.

## 3. Đo baseline trước khi tối ưu

Chọn payload đại diện theo từng format và đo artifact size, số request đồng thời, upload/download duration, throughput, p50/p95/p99 latency, HTTP status, retry count, proxy upstream time, request time, bytes in/out, proxy temporary disk, memory, connection count, Nexus CPU/heap/GC và blob store read/write latency.

| Workload | Payload gợi ý | Concurrency | Metric cần ghi |
| --- | ---: | ---: | --- |
| Maven publish | 100–500 MB | 1, 5, 10 | Upload time, 4xx/5xx, proxy temp disk |
| npm tarball | 10–100 MB | 10, 30 | Download p95, cache hit, retry |
| Raw download | 1–5 GB | 1, 3 | Throughput, timeout, checksum |
| Docker push | Nhiều layer, tổng 1–5 GB | 1, 5 | Layer upload duration, retry, 413/5xx |
| Docker pull | Image nhiều layer | 5, 20 | Pull duration, read latency, egress |

Các dải kích thước chỉ là bộ test gợi ý. Dùng dữ liệu tương tự tải thật, tránh benchmark chỉ bằng file nhỏ.

### 3.1. Throughput không chỉ là băng thông

Throughput ở client phụ thuộc mắt xích chậm nhất: client, WAN, edge proxy, internal network, Nexus, blob store hoặc upstream. Proxy buffer có thể làm client upload nhanh vào proxy trong khi proxy tiếp tục ghi chậm xuống Nexus; client kết thúc chưa chắc artifact đã sẵn sàng trong repository.

Đo end-to-end tới khi client nhận response thành công và xác minh checksum từ endpoint consumer. Theo dõi proxy time và Nexus/storage time để biết thời gian nằm ở đâu.

## 4. Request buffering và streaming khi upload

Reverse proxy có thể buffer request body trước hoặc trong khi chuyển tiếp tới upstream. Hành vi phụ thuộc proxy và cấu hình.

### 4.1. Request buffering bật

Với buffering, proxy có thể nhận body vào memory/temp file rồi mới hoặc trong khi chuyển tiếp. Ưu điểm là tách tốc độ client khỏi upstream ở một mức độ, giảm phụ thuộc vào kết nối client khi backend xử lý và có thể cho phép proxy xử lý request theo behavior của nó.

Nhược điểm:
- Tốn temporary disk và I/O của proxy.
- Có thể tăng độ trễ trước khi upstream nhận đủ body.
- Nhiều upload lớn đồng thời có thể làm temp volume đầy.
- Client nhận kết nối thành công nhưng upstream vẫn đang xử lý.
- Retry nội bộ không mặc nhiên an toàn cho mọi HTTP method/upload semantics.

### 4.2. Request buffering tắt/streaming

Streaming chuyển body tới upstream khi dữ liệu đến, giảm nhu cầu lưu toàn bộ request ở temp storage. Tuy nhiên, upstream connection phải sống suốt transfer; client chậm có thể giữ worker/connection lâu; cancellation và slow client cần được kiểm tra; WAF/middleware cần đọc toàn bộ body có thể không tương thích.

Không tắt buffering trên toàn proxy chỉ vì artifact lớn. Có thể áp dụng theo location/repository sau khi test, giữ buffering ở endpoint khác.

### 4.3. Response buffering khi download

Response buffering điều tiết upstream/client speed nhưng tiêu tốn temp disk và có thể ảnh hưởng Range/resume/cache. Tắt buffering có thể stream byte tới client sớm hơn, nhưng giữ kết nối upstream lâu và tăng áp lực lên Nexus.

Quyết định dựa trên kích thước tệp, số download đồng thời, temporary disk, tốc độ client, hỗ trợ Range và cache/CDN phía trước.

## 5. Giới hạn kích thước request body

Nginx directive `client_max_body_size` giới hạn kích thước body mà server/location chấp nhận. Nếu thấp hơn file upload, proxy có thể trả HTTP 413 trước khi Nexus xử lý. Proxy/WAF/load balancer khác cũng có limit riêng.

Ví dụ cấu hình theo location:

```nginx
server {
    listen 443 ssl;
    server_name repo.example.org;

    location /repository/raw-releases/ {
        client_max_body_size 5g;
        proxy_pass http://nexus-upstream;
    }
}
```

Giá trị 5g chỉ minh họa. Chọn limit phù hợp artifact lớn nhất được phép, format/client, storage quota/headroom, số upload đồng thời và policy chống abuse. Không đặt limit vô hạn toàn server nếu chỉ một repository cần upload lớn. Tăng body limit không làm backend mạnh hơn.

## 6. Timeout và connection lifecycle

| Timeout | Vị trí | Tác động |
| --- | --- | --- |
| Client connect timeout | Client tới proxy | Không kết nối được endpoint |
| Proxy upstream connect timeout | Proxy tới Nexus | Không thiết lập upstream |
| Proxy read timeout | Proxy chờ upstream gửi dữ liệu | Transfer có thể bị ngắt khi không có dữ liệu trong khoảng timeout |
| Proxy send timeout | Proxy gửi body tới upstream | Upload chậm có thể bị ngắt |
| Load balancer idle timeout | LB | Kết nối không có dữ liệu quá lâu bị đóng |
| Client overall timeout | Package manager/CI | Toàn bộ operation bị dừng |

Trong Nginx, `proxy_read_timeout` và `proxy_send_timeout` thường mô tả khoảng giữa hai lần I/O liên tiếp, không phải hard cap tổng thời gian request. Kiểm tra tài liệu proxy version đang dùng.

Ví dụ:

```nginx
location /repository/raw-releases/ {
    proxy_connect_timeout 30s;
    proxy_send_timeout 600s;
    proxy_read_timeout 600s;
    proxy_pass http://nexus-upstream;
}
```

600 giây chỉ là ví dụ. Đặt timeout dựa trên transfer chậm nhất có thể chấp nhận, idle behavior và các hop khác. Timeout quá dài giữ connection lâu khi client treo; timeout quá ngắn tạo retry storm.

### 6.1. Đồng bộ timeout qua các hop

Nếu Nginx chờ 10 phút nhưng load balancer đóng kết nối sau 60 giây, transfer vẫn bị ngắt ở phút thứ nhất. Lập bảng timeout của client, CDN/WAF, LB, reverse proxy, Nexus connector và storage. Cấu hình tương thích và test bằng transfer kéo dài.

### 6.2. Keepalive và connection reuse

Keepalive giảm chi phí thiết lập TCP/TLS cho nhiều request tới cùng host. Tùy proxy, cấu hình upstream keepalive pool và HTTP version. Đảm bảo upstream hỗ trợ connection reuse; header connection không vô tình buộc đóng kết nối; pool size phù hợp concurrency/file descriptor; idle timeout giữa proxy/LB/upstream tương thích; không tạo quá nhiều connection tới Nexus.

Keepalive không tăng tốc đọc/ghi blob nếu storage là bottleneck; nó chủ yếu giảm overhead kết nối cho workload nhiều request nhỏ.

## 7. HTTP version, TLS và compression

### 7.1. HTTP/1.1 và HTTP/2

HTTP/2 multiplexing nhiều request trên một kết nối client-proxy, nhưng không đảm bảo mọi hop đều dùng HTTP/2. Nginx có thể nhận HTTP/2 từ client và proxy upstream bằng HTTP/1.1. Kiểm tra Nexus connector và proxy integration theo version.

Không bật protocol mới chỉ vì nghĩ nó luôn nhanh hơn. Benchmark cùng workload và kiểm concurrency, compatibility package client/Docker registry.

### 7.2. TLS

TLS tăng chi phí CPU/handshake nhưng bảo vệ credential và artifact. Tối ưu bằng TLS session resumption nếu phù hợp, certificate chain hợp lệ, TLS termination/re-encryption theo policy, keepalive và theo dõi handshake latency/CPU/lỗi certificate.

Không tắt certificate verification hoặc hạ TLS version để cải thiện benchmark. Nếu TLS kết thúc tại proxy, bảo vệ hop nội bộ bằng network controls hoặc TLS tới Nexus theo policy.

### 7.3. Compression

JAR, npm tarball, ZIP, image layer và package đã nén thường không giảm nhiều khi nén HTTP thêm; có thể tốn CPU và tăng latency. Text metadata/API response có thể hưởng lợi từ gzip/Brotli nếu client/proxy hỗ trợ.

Không áp compression cho mọi content type. Đo CPU, bytes transferred và latency; tránh nén nội dung đã nén hoặc mã hóa. Không thay đổi byte artifact trong quá trình proxy xử lý.

## 8. Download lớn, Range và resume

HTTP Range cho phép client yêu cầu một phần representation; server có thể trả 206 Partial Content nếu endpoint hỗ trợ. Resume phụ thuộc Nexus endpoint, proxy, cache và client.

Kiểm tra:
- Response có Accept-Ranges: bytes hay không.
- Range request trả 206 và Content-Range hợp lệ.
- ETag/validator ổn định qua lần tải.
- Proxy không strip Range/If-Range.
- Cache không trả partial response sai.
- Client thực sự resume thay vì tải lại từ đầu.

```bash
curl --fail --show-error \
  --header "Range: bytes=0-1048575" \
  --dump-header - \
  --output first-megabyte.bin \
  "https://repo.example.org/repository/raw-releases/tool/1.2.0/tool.tar.gz"
```

Nếu endpoint không hỗ trợ Range, server có thể trả toàn representation với 200 hoặc behavior khác. Không ghép các phần nếu chưa xác minh validator, offsets và final checksum. Sau resume, tính checksum toàn file theo manifest/release record tin cậy.

### 8.1. Retry và resume khác nhau

Retry gửi lại request sau lỗi; resume tiếp tục từ byte đã nhận nếu client/server hỗ trợ. Upload PUT/package publish không phải lúc nào cũng idempotent hoặc resumable. Kiểm API/client semantics trước khi bật automatic retry cho upload; tránh publish trùng hoặc ghi đè release.

## 9. Nginx reverse proxy: cấu hình minh họa

Ví dụ giữ public path và chuyển tới upstream Nexus. Nó minh họa các nhóm điều chỉnh; cần thay host/path/limit/timeout và xác nhận context path cùng connector.

```nginx
upstream nexus_backend {
    server nexus-internal:8081;
    keepalive 32;
}

server {
    listen 443 ssl;
    server_name repo.example.org;

    ssl_certificate     /etc/nginx/tls/repo-fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/repo-private-key.pem;

    location /repository/raw-releases/ {
        client_max_body_size 5g;

        proxy_http_version 1.1;
        proxy_set_header Connection "";

        proxy_set_header Host              $host;
        proxy_set_header X-Forwarded-Host  $host;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_set_header X-Forwarded-Port  $server_port;
        proxy_set_header X-Forwarded-For   $proxy_add_x_forwarded_for;

        proxy_connect_timeout 30s;
        proxy_send_timeout 600s;
        proxy_read_timeout 600s;

        proxy_request_buffering off;
        proxy_buffering off;

        proxy_pass http://nexus_backend;
    }
}
```

Đây là cấu hình minh họa cho một location Raw. Không copy nguyên block sang Docker connector, Maven, npm hoặc toàn bộ Nexus mà chưa đo/test. `proxy_request_buffering off` và `proxy_buffering off` thay đổi cách stream request/response; cần đánh giá temp storage, WAF, retry, slow clients và upstream connection occupancy.

### 9.1. Những điểm phải xác minh

- Context path và URI semantics của proxy_pass.
- Forwarded headers bị proxy biên ghi đè, không tin header client gửi.
- Upstream keepalive hoạt động theo Nginx version/config.
- Body-size limit khớp policy WAF/LB/Nexus.
- Timeout tương thích mọi hop.
- Buffering chỉ thay ở endpoint đã test.
- Storage và network đủ throughput cho concurrency dự kiến.
- Log không chứa Authorization, Cookie hoặc token.
- Không cache private/authorized content khi policy chưa kiểm soát.

## 10. Docker/OCI upload cần kiểm thử riêng

Docker push thường gửi nhiều request upload cho nhiều layer, có thể dùng upload session và nhiều bước request. Registry connector, token realm, path và port có thể khác UI/repository URL thông thường.

Tối ưu Docker:
- Xác định Docker connector/hostname/port và reverse proxy route.
- Kiểm body limit ở mọi hop với layer lớn nhất.
- Đảm bảo proxy không rewrite upload path/session token sai.
- Kiểm idle timeout trong quá trình upload và finalize/commit layer.
- Giữ TLS và Bearer challenge/token realm hoạt động.
- Theo dõi layer upload duration, retry, 401/403/413/5xx.
- Đánh giá concurrency push/pull và storage read/write throughput.

Không áp location Raw cho Docker nếu connector dùng port/host riêng. Test Docker login/push/pull bằng digest; status 200 cho một layer không chứng minh toàn image đã push hoàn chỉnh.

## 11. Cache và CDN cho download

Caching có thể giảm tải Nexus khi cùng artifact được tải nhiều lần. Tuy nhiên artifact repository có public/private content, version metadata và auth. Cache sai có thể phục vụ nội dung sai version hoặc làm rò rỉ artifact riêng tư.

Trước khi cache:
- Xác định repository/path immutable hay mutable metadata/tag.
- Phân biệt public và authenticated/private content.
- Kiểm cache key gồm host, path và query cần thiết.
- Xử lý Authorization/Cookie và cache bypass theo policy.
- Cấu hình TTL riêng cho release immutable và metadata mutable.
- Đảm bảo purge/invalidation khi policy cho overwrite.
- Test Range/206, ETag và conditional requests.
- Kiểm log/cache hit ratio mà không ghi secret.

Không cache response xác thực hoặc private repository mặc định. CDN không thay nguồn sự thật về checksum; consumer vẫn verify theo release manifest/lockfile.

## 12. Monitoring và cảnh báo

| Lớp | Metric/log | Tín hiệu bất thường |
| --- | --- | --- |
| Client/CI | Upload/download duration, retry, checksum failure | Transfer lặp lại hoặc hash mismatch |
| Edge proxy | Request time, bytes in/out, 413/429/499/502/504 | Body limit, abort, upstream timeout |
| Reverse proxy | Upstream connect/header/response time, temp disk | Nexus chậm hoặc temp volume đầy |
| Load balancer | Active connections, idle timeout, reset | Connection đóng giữa transfer |
| Nexus | Request p95/p99, status, repository/format | Backend error hoặc queue pressure |
| Blob store | Read/write latency, throughput, quota, errors | Storage bottleneck |
| Host | CPU, memory, disk I/O, network | Proxy/Nexus host saturation |

Tên log variable và metric tùy proxy/Nexus version. Nginx access log có thể ghi request time, upstream connect time và response time; tránh log credential hoặc query có token.

Cảnh báo dựa trên baseline:
- 413 tăng: body size policy không phù hợp.
- 499 tăng: client timeout/cancel hoặc network chập chờn.
- 502/504 tăng: upstream connection/response timeout.
- Temp disk cao: buffering hoặc nhiều transfer đồng thời.
- Transfer p95 tăng: bottleneck network, proxy hoặc blob store.
- Retry/checksum error tăng: transfer interruption hoặc content inconsistency.

## 13. Benchmark và tuning có kiểm soát

1. Chọn artifact test đủ lớn theo từng format.
2. Đo upload/download tuần tự trước.
3. Tăng concurrency theo nấc (ví dụ 1, 5, 10).
4. Ghi throughput, p95/p99, error, retry, proxy temp disk, CPU và blob latency.
5. Test mạng chậm/client abort và transfer gần timeout.
6. Test Range/resume nếu endpoint hỗ trợ.
7. Test Docker multi-layer push/pull riêng.
8. Tính checksum sau download.
9. So sánh và chọn cấu hình đáp ứng SLO/capacity.
10. Lưu config/version/test result để rollback.

Không benchmark production bằng cách upload file ngẫu nhiên vào release repository. Dùng repository test và credential giới hạn; cleanup artifact test theo policy riêng.

### 13.1. Tuning theo dấu hiệu

| Dấu hiệu | Thử nghiệm ưu tiên |
| --- | --- |
| 413 trước khi Nexus thấy request | So body limits qua proxy/WAF/LB |
| Proxy temp disk tăng mạnh | Đo buffering, temp path, concurrency; thử streaming có scope |
| 504 ở transfer dài | So timeout tất cả hop và upstream progress |
| Client abort 499 | Kiểm client timeout, network và download rate |
| Nexus khỏe nhưng throughput thấp | Kiểm proxy/network/storage backend |
| Storage latency cao | Giảm concurrency, điều tra backend I/O/quota |
| Nhiều request nhỏ chậm | Kiểm keepalive/TLS handshake |
| Docker push fail ở finalize | Kiểm upload session path, timeout và connector routing |

Chỉ thay một nhóm biến mỗi lần để biết tác động. Giữ baseline và rollback.

## 14. Troubleshooting

| Triệu chứng | Nguyên nhân có thể | Cách điều tra |
| --- | --- | --- |
| Upload 413 | client_max_body_size hoặc giới hạn WAF/LB | Xác định hop trả 413 và body size |
| Upload reset giữa chừng | Send timeout, LB idle timeout, network reset | Correlate connection và byte count |
| Download 504 | Proxy read timeout hoặc Nexus/storage chậm | Upstream time, Nexus request, blob read latency |
| 502 khi upload lớn | Upstream đóng kết nối, buffer/temp failure | Proxy error log, temp disk và Nexus log |
| 499 tăng | Client đóng kết nối trước proxy | Client timeout/retry và download rate |
| Proxy temp disk đầy | Request/response buffering và nhiều transfer | Buffer policy, temp path, disk quota |
| Throughput thấp dù CPU thấp | Network/storage bottleneck hoặc throttling | NIC, RTT, storage latency/queue |
| Resume file hỏng | Range/If-Range/ETag thay hoặc proxy cache sai | Status 206, Content-Range, validator, hash |
| Docker push lỗi nhưng Raw upload được | Connector/path/token realm khác | Registry endpoint, challenge, upload session |
| Upload thành công nhưng client timeout | Server nhận xong nhưng response bị cắt | Kiểm asset tồn tại và hash; tránh publish lại mù |
| Chỉ file lớn lỗi | Body limit, timeout, quota hoặc temp storage | Ngưỡng lỗi và giới hạn từng hop |
| Retry tạo nhiều publish | Client method không idempotent/resumable | Semantics, version policy và request ID |

### 14.1. Runbook transfer lớn thất bại

1. Ghi client, repository, format, artifact size, request ID và thời điểm.
2. Thu status/error body đã redaction.
3. Xác định hop trả lỗi: edge, WAF, LB, reverse proxy hay Nexus.
4. So request bytes received/sent và upstream timing.
5. Kiểm body-size limit, timeout, buffer/temp disk và connection reset.
6. Kiểm Nexus request/task logs và blob store capacity/latency.
7. Nếu server có thể đã nhận đủ artifact, tìm exact version/path và xác minh checksum trước retry.
8. Với Docker, kiểm upload session/layer/manifest digest.
9. Sửa một cấu hình trên staging, chạy lại cùng payload.
10. Rollout qua canary, theo dõi error/retry/latency và lưu rollback config.

Không retry upload release mù quáng khi chưa biết request trước đã commit hay chưa.

## 15. Tình huống thực hành

**Tình huống A.** Upload Raw 4 GB trả 413 ngay lập tức.

**Đáp án:** Xác định proxy/WAF/LB nào trả 413; kiểm body limit tương ứng. Điều chỉnh theo repository location và policy, test payload gần ngưỡng và lớn hơn ngưỡng.

**Tình huống B.** Upload đi được 70% rồi timeout sau đúng 60 giây.

**Đáp án:** Tìm hop có idle timeout 60 giây; so proxy send/read timeout, LB idle timeout và client timeout. Kiểm upstream còn nhận byte hay không trước retry.

**Tình huống C.** Proxy temporary volume đầy khi CI publish song song.

**Đáp án:** Đo request buffering, concurrency, temp file usage và disk I/O. Giảm concurrency hoặc thử streaming có scope; không tắt buffering toàn hệ thống khi chưa kiểm WAF/client semantics.

**Tình huống D.** Download 8 GB chậm, upload vẫn nhanh.

**Đáp án:** Tập trung response path: blob read latency, network egress, proxy response buffering, CDN/cache và client receive rate. Đo p95 throughput và thử Range nếu hỗ trợ.

**Tình huống E.** curl resume tạo file checksum sai.

**Đáp án:** Kiểm server trả 206, Content-Range và validator phù hợp; xác minh các đoạn cùng representation. Tải lại từ endpoint chuẩn nếu không chứng minh được các byte ghép đúng.

**Tình huống F.** Docker push trả 504 ở bước finalize layer nhưng Raw PUT thành công.

**Đáp án:** Docker connector dùng upload session/route riêng. Kiểm token realm, request path, timeout và proxy rewrite ở connector; không suy ra cấu hình Raw phù hợp.

**Tình huống G.** Client timeout nhưng artifact đã có trong Nexus.

**Đáp án:** Xác định server đã commit bằng exact path/version và checksum. Không publish lại cùng version mù quáng; ghi nhận response failure và điều chỉnh timeout/retry semantics.

## 16. Checklist nghiệm thu

- [ ] Có baseline upload/download theo format và kích thước thật.
- [ ] Xác định mọi proxy/WAF/LB hop và giới hạn từng hop.
- [ ] Request buffering/streaming chọn theo endpoint/workload.
- [ ] Temporary disk có quota, capacity alert và monitoring.
- [ ] Body-size limit đáp ứng artifact lớn nhất, không mở vô hạn.
- [ ] Connect/send/read/idle/client timeouts tương thích.
- [ ] Keepalive/connection reuse được benchmark và kiểm file descriptor.
- [ ] HTTP version, TLS và compression được kiểm compatibility/performance.
- [ ] Range/resume test bằng 206, Content-Range và checksum nếu dùng.
- [ ] Docker/OCI connector, upload session và token realm được test riêng.
- [ ] Proxy cache chỉ bật với content/auth policy đã review.
- [ ] Log có request/upstream timing nhưng không chứa credential.
- [ ] Nexus/blob store/host metrics được liên hệ với proxy metrics.
- [ ] Benchmark tăng concurrency theo nấc và có canary/rollback.
- [ ] Retry upload dựa trên idempotency và kiểm artifact đã commit.
- [ ] Có runbook cho 413, 499, 502, 504, temp disk full và checksum mismatch.

## 17. Kết luận

Tối ưu reverse proxy cho artifact lớn cần nhìn toàn bộ đường truyền từ client qua edge/WAF/load balancer, reverse proxy, Nexus connector tới blob store. Request/response buffering, body limit, timeout, keepalive, HTTP/TLS, compression và Range/resume ảnh hưởng tới hiệu năng và độ tin cậy; thay đổi một directive có thể chuyển áp lực từ proxy sang Nexus hoặc ngược lại.

Hãy đo baseline theo format/kích thước/concurrency, áp dụng cấu hình theo location/connector đã kiểm thử, theo dõi proxy temp disk và upstream timing cùng Nexus/blob metrics. Docker/OCI cần test riêng vì upload session và registry route có thể khác Raw/Maven. Sau transfer, xác minh artifact bằng checksum; khi timeout, kiểm xem server đã commit trước khi retry. Rollout theo canary với runbook và rollback giúp tăng throughput mà vẫn giữ tính toàn vẹn artifact.

