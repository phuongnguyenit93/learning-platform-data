# Cấu hình địa chỉ, xác thực và TLS cho Grafana data source theo môi trường triển khai

## 1. Mục tiêu và bối cảnh

Trong Grafana, một **data source** mô tả cách Grafana kết nối và truy vấn một hệ thống dữ liệu: Prometheus cho metrics, Loki cho logs, Tempo cho traces hoặc một nguồn tương thích. Dù query PromQL, LogQL hay TraceQL đúng cú pháp, dashboard và Explore vẫn không lấy được dữ liệu nếu data source dùng sai địa chỉ, thiếu quyền truy cập hoặc không thiết lập được kết nối TLS.

Đây là chủ đề của chương **Nguồn dữ liệu** trong mô-đun `OBSERVABILITY_VISUALIZATION_GRAFANA`: học cách kết nối có kiểm soát đến các backend quan sát để sau đó thiết kế panels, variables, transformations, liên kết metrics–logs–traces, phân quyền và provisioning phục vụ điều tra sự cố.

Sau bài học, người học có thể:

1. Xác định **địa chỉ backend mà tiến trình Grafana thực sự truy cập được** trong local, Docker Compose, Kubernetes hoặc môi trường có gateway.
2. Phân biệt **authentication**, **authorization**, **tenant routing** và **TLS**; chọn cách cấu hình tương ứng với backend và điểm chấm dứt TLS.
3. Thiết lập data source qua giao diện hoặc provisioning, xử lý thông tin bí mật bằng cơ chế phù hợp.
4. Kiểm chứng kết nối từ tầng DNS/network đến query trong Explore và định vị lỗi như `401`, `403`, `404`, `502`, timeout hay lỗi chứng chỉ.

### Chuỗi kết nối cần hiểu

```mermaid
flowchart LR
    U[Người dùng trình duyệt]
    G[Grafana server<br/>backend / data source proxy]
    X[Ingress hoặc gateway<br/>nếu có]
    B[(Prometheus / Loki / Tempo)]
    U -->|HTTPS tới Grafana| G
    G -->|HTTP(S), xác thực, TLS| X
    X -->|Kết nối nội bộ theo triển khai| B
```

Thông thường, truy vấn của các data source tích hợp được gửi qua **Grafana server/data source proxy** đến backend. Vì vậy, địa chỉ nhập trong data source thường phải truy cập được **từ môi trường chạy Grafana**, không chỉ từ laptop của người dùng. Chi tiết proxy, endpoint và chế độ xác thực có thể thay đổi theo plugin/phiên bản; cần kiểm tra cấu hình thực tế trước khi áp dụng.

**Hai kết nối TLS độc lập:** trình duyệt → Grafana và Grafana → backend. Bật HTTPS cho trang Grafana **không có nghĩa** kết nối Grafana → Prometheus/Loki/Tempo cũng tự dùng HTTPS. Nếu có reverse proxy hoặc gateway, còn phải xét đoạn từ gateway → backend.

## 2. Địa chỉ data source: chọn theo vị trí của Grafana

### 2.1. Quy tắc quan trọng nhất của `localhost`

`localhost` hoặc `127.0.0.1` chỉ **chính môi trường mạng đang thực hiện kết nối**:

- Grafana chạy trực tiếp trên laptop: `http://localhost:9090` có thể trỏ đến Prometheus cũng chạy trên laptop.
- Grafana chạy trong **container riêng**: `localhost:9090` trỏ về **container Grafana**, không trỏ đến Prometheus ở container khác hoặc máy host.
- Grafana chạy trong **pod Kubernetes**: `localhost:9090` trỏ về **network namespace của pod Grafana**, không trỏ đến Prometheus ở pod/Service khác.

Với Docker Compose chung network, sử dụng **service name** làm hostname, ví dụ `http://prometheus:9090`, `http://loki:3100`, `http://tempo:3200`. Đây là **cổng ví dụ thường gặp**; giá trị chính xác phụ thuộc cấu hình từng service. Khi chạy trong Kubernetes, dùng DNS của Service, ví dụ `http://prometheus.monitoring.svc.cluster.local:9090`, miễn là Service thực sự expose cổng và giao thức đó.

| Môi trường | Grafana chạy ở đâu? | Ví dụ URL trong data source | Điều kiện phải kiểm tra |
|---|---|---|---|
| Laptop/dev đơn giản | Cùng máy với backend | `http://localhost:9090` | Grafana truy cập trực tiếp backend ở loopback |
| Docker Compose | Container Grafana cùng Compose network | `http://prometheus:9090` | Tên service DNS phân giải; cổng trong container là 9090 |
| Docker với backend trên máy host | Container Grafana, backend ở host | `http://host.docker.internal:9090` nếu nền tảng hỗ trợ | Cơ chế host DNS/network của Docker trên nền tảng đó; backend lắng nghe được |
| Kubernetes nội bộ | Grafana pod truy cập Service | `http://prometheus.monitoring.svc.cluster.local:9090` | Đúng namespace, Service, cổng, NetworkPolicy và protocol |
| Staging qua HTTPS gateway | Grafana có đường mạng đến gateway | `https://metrics.staging.example.internal` | DNS, CA, route, chứng thực và endpoint phù hợp |
| Production/managed | Grafana truy cập private endpoint hoặc managed gateway | `https://metrics.prod.example.internal` | Chính sách egress, firewall, certificate, auth, quota và tenant |

Những hostname `example.internal` chỉ dùng minh họa, không phải endpoint có thật. Đường dẫn URL cho data source thường là **base URL** của backend/gateway phù hợp plugin; không tùy tiện thêm `/api/v1/query` hoặc `/loki/api/v1/query_range` khi plugin tự ghép API path. Nếu gateway đặt backend dưới một **URL prefix**, phải bảo đảm proxy và plugin cùng hiểu prefix đó.

### 2.2. URL từ góc nhìn mạng, không từ góc nhìn trình duyệt

Giả sử người vận hành mở dashboard tại `https://grafana.prod.example.internal` và Prometheus chỉ có địa chỉ `http://prometheus.monitoring.svc:9090` trong cluster. Trình duyệt của người vận hành có thể **không mở được** URL nội bộ kia, nhưng Grafana server trong cluster vẫn kết nối được. Ngược lại, laptop truy cập được `http://localhost:9090` không chứng minh Grafana server ở cluster cũng thấy Prometheus đó.

Khi cần kiểm tra, xác định cụ thể:

1. **Nguồn kết nối:** container, pod hoặc VM nơi Grafana server chạy.
2. **Đích kết nối:** Service/pod/gateway thực hiện API backend, đúng hostname và port.
3. **Đường truyền:** DNS, route, firewall/NetworkPolicy, proxy, TLS và xác thực trên đường đi.
4. **API mà plugin kỳ vọng:** Prometheus, Loki và Tempo dùng API khác nhau; truy cập được TCP port chưa đủ.

## 3. Các lớp cấu hình độc lập: giao thức, xác thực và TLS

| Lớp | Nó trả lời câu hỏi gì? | Ví dụ |
|---|---|---|
| **URL / transport** | Grafana kết nối đến hostname, port, path và giao thức nào? | `https://logs.prod.example.internal` |
| **DNS & network** | Tên có phân giải và có đường đến port đích? | Pod Grafana được phép egress tới gateway |
| **TLS server verification** | Endpoint có chứng chỉ hợp lệ cho hostname đó không? | CA tin cậy, certificate SAN chứa tên được dùng |
| **Client authentication** | Backend/gateway biết Grafana là client nào bằng cách nào? | Basic Auth, bearer token, mTLS certificate |
| **Authorization** | Danh tính đó được phép đọc dữ liệu nào? | Tài khoản/token có quyền truy vấn metric/log/trace |
| **Tenant/organization routing** | Query thuộc tenant nào? | Header `X-Scope-OrgID` ở deployment có hỗ trợ multi-tenancy |
| **Grafana permission** | Người dùng nào được xem/sửa data source, dashboard hoặc truy vấn? | Quyền theo tổ chức, folder, dashboard hoặc data source tùy phiên bản |

Các lớp này không thay thế nhau. Ví dụ, certificate TLS hợp lệ chỉ xác minh danh tính endpoint và bảo vệ kênh truyền; nó **không tự cấp quyền** truy vấn Loki. Header chỉ định tenant cũng **không phải** cơ chế xác thực an toàn nếu gateway không kiểm tra client và ràng buộc client với tenant được phép.

## 4. Cấu hình xác thực: chọn đúng điểm bảo vệ backend

### 4.1. Không xác thực, Basic Auth và bearer token

Một môi trường dev cô lập có thể dùng HTTP không authentication để học tập. Tuy nhiên, hệ thống production thường cần xác thực, đặc biệt khi backend đi qua gateway hoặc managed service.

| Cơ chế | Grafana cần cấu hình | Dùng khi | Chú ý |
|---|---|---|---|
| **Không auth ở backend** | URL và TLS nếu cần | Sandbox tin cậy hoặc backend được bảo vệ bằng cơ chế mạng khác | Không mặc định endpoint công khai an toàn |
| **Basic Auth** | Username và password trong trường bảo mật của data source | Backend/gateway hỗ trợ Basic Auth | Chỉ truyền qua kênh HTTPS thích hợp; tài khoản nên chỉ có quyền đọc |
| **Bearer token / API key** | Header `Authorization: Bearer <token>` hoặc trường xác thực plugin hỗ trợ | Gateway/managed backend yêu cầu token | Không ghi token vào URL hoặc dashboard JSON; giới hạn scope, xoay vòng token |
| **Custom header** | Tên và giá trị header theo hợp đồng backend | Một gateway cần header auth hoặc tenant | Header `X-Scope-OrgID` không mặc nhiên là xác thực |
| **Mutual TLS (mTLS)** | Client certificate, private key, CA server khi cần | Gateway/backend yêu cầu chứng chỉ client | Client key là bí mật; cần gia hạn và quản lý danh tính chứng chỉ |

Trong UI Grafana, các tùy chọn thường nằm trong phần authentication/TLS hoặc custom HTTP headers của cấu hình từng data source. Tên và vị trí trường có thể thay đổi theo plugin/phiên bản. Với mật khẩu, token hay private key, nhập vào **secure fields** do Grafana hỗ trợ và giới hạn quyền quản trị. Cấu hình qua provisioning cần sử dụng `secureJsonData` cùng cơ chế cung cấp bí mật bên ngoài repository.

**OAuth identity forwarding** (nếu data source/plugin hỗ trợ) dùng danh tính người dùng đang đăng nhập theo ngữ cảnh khác với **service token cố định** của Grafana. Không bật chuyển tiếp token chỉ vì Grafana đăng nhập qua OAuth; cần xác nhận backend thực sự chấp nhận token, audience và phân quyền người dùng. Tính năng alerting/automation có thể không có ngữ cảnh token người dùng giống phiên tương tác.

### 4.2. Grafana permission khác quyền backend

Cho phép người dùng xem một dashboard không đồng nghĩa data source được phép truy vấn mọi tenant của backend. Ngược lại, một service token có quyền quá rộng có thể khiến người dùng qua Grafana tiếp cận dữ liệu vượt phạm vi mong đợi nếu không thiết lập kiểm soát phù hợp.

Trong hệ thống nhiều nhóm hoặc tenant, phải phối hợp **quyền trong Grafana**, **cấu hình data source** và **quyền/tenant tại gateway/backend**. Cân nhắc dùng data source và thông tin xác thực riêng theo môi trường hoặc phạm vi dữ liệu, tuân thủ nguyên tắc quyền tối thiểu. Không dùng Grafana variable như `tenant=$tenant` để coi đó là rào chắn bảo mật: người có quyền chạy query có thể thay đổi truy vấn, trong khi backend/gateway mới là nơi cần cưỡng chế tenant.

## 5. TLS: tin cậy server, CA nội bộ và mutual TLS

### 5.1. Phân biệt những trường thường thấy

| Trường hoặc khái niệm | Tác dụng | Khi nào dùng? |
|---|---|---|
| **`https://`** | Kết nối HTTPS đến endpoint | Khi backend hoặc gateway phục vụ TLS |
| **CA certificate** | Xác minh certificate chain của server dùng CA nào | Server dùng CA nội bộ/private CA Grafana chưa tin cậy |
| **Server name / SNI** | Xác minh tên endpoint và chọn virtual host TLS | Hostname/SNI cần khớp certificate SAN và routing gateway |
| **Client certificate & key** | Chứng minh danh tính **Grafana client** với server | Backend yêu cầu mTLS |
| **Skip TLS verification** | Bỏ kiểm tra danh tính server | Chỉ có thể là chẩn đoán ngắn hạn ở môi trường cô lập; không phải sửa lỗi sản xuất |

Nếu truy cập `https://metrics.prod.example.internal`, chứng chỉ server cần còn hạn, được ký bởi CA tin cậy và có tên `metrics.prod.example.internal` trong **Subject Alternative Name (SAN)**. Chỉ thêm CA không sửa được lỗi **hostname mismatch**. Nếu certificate của gateway chỉ hợp lệ cho tên ingress công khai mà Grafana dùng DNS service nội bộ khác, cần chọn hostname phù hợp hoặc thiết kế lại TLS routing/chứng chỉ.

Nếu Grafana không tin cậy CA nội bộ, nên cấu hình CA certificate/trust store hoặc trường CA của plugin, tùy deployment. **Không dùng `tlsSkipVerify: true` như cấu hình mặc định để làm `Save & test` xanh**: bỏ xác minh server khiến kết nối có thể bị chuyển hướng mà client không phát hiện đúng danh tính đích.

### 5.2. TLS termination và encryption giữa các hop

```mermaid
flowchart LR
    G[Grafana server]
    I[HTTPS gateway / ingress]
    P[(Backend API)]
    G -->|TLS 1: certificate của gateway| I
    I -->|HTTP nội bộ hoặc TLS 2| P
```

Nếu HTTPS dừng ở gateway, đoạn gateway → backend có thể là HTTP hoặc HTTPS riêng. Lựa chọn phụ thuộc ranh giới tin cậy và chính sách mạng, nhưng cần **ghi rõ điểm kết thúc TLS**. Đặt `https://` ở URL Grafana chỉ bảo vệ hop Grafana → gateway, không tự bảo đảm hop phía sau được mã hóa. Với mTLS, cần biết chứng chỉ client được xác minh ở gateway hay trực tiếp ở backend.

### 5.3. Tình huống lỗi certificate thường gặp

| Biểu hiện | Ý nghĩa khả dĩ | Cách khắc phục đúng |
|---|---|---|
| `x509: certificate signed by unknown authority` | CA phát hành chưa được Grafana tin cậy | Cấu hình CA hợp lệ hoặc trust store cho tiến trình Grafana |
| `x509: certificate is valid for ..., not ...` | Hostname URL không nằm trong SAN | Dùng tên hợp lệ, cấu hình DNS/SNI hoặc phát hành chứng chỉ đúng tên |
| `certificate has expired or is not yet valid` | Hạn chứng chỉ hoặc đồng hồ hệ thống sai | Gia hạn certificate, kiểm tra thời gian hệ thống |
| `tls: bad certificate` hoặc handshake failure | Có thể thiếu/sai client cert, key hoặc yêu cầu mTLS | Kiểm tra certificate chain, private key, trust policy và TLS config hai đầu |
| Redirect HTTP → HTTPS ngoài dự kiến | URL/gateway/ingress không đồng bộ | Dùng base URL và scheme đúng, kiểm tra upstream route |

## 6. Thiết lập thủ công một data source trong Grafana

Giả sử có ba endpoint nội bộ thuộc môi trường `staging`:

| Data source | Plugin type | URL ví dụ | Cấu hình truy cập giả định |
|---|---|---|---|
| `metrics-staging` | Prometheus | `https://metrics.staging.example.internal` | Bearer token đọc metrics; CA tin cậy |
| `logs-staging` | Loki | `https://logs.staging.example.internal` | Bearer token đọc logs; có thể cần tenant header |
| `traces-staging` | Tempo | `https://traces.staging.example.internal` | Bearer token đọc traces; có thể cần tenant header |

Các URL và phương thức xác thực trong bảng **là giả định cho ví dụ**, không phải mặc định của Prometheus, Loki hay Tempo. Mỗi hệ thống có thể dùng xác thực riêng, gateway hoặc không bật auth. Trước khi cấu hình, hãy hỏi người quản trị điểm kết nối và cơ chế kiểm soát đang áp dụng.

Quy trình trong giao diện (tên menu có thể khác theo phiên bản Grafana):

1. Vào khu vực **Connections / Data sources**, tạo nguồn mới và chọn đúng plugin Prometheus, Loki hoặc Tempo.
2. Đặt **tên dễ nhận diện môi trường** và cân nhắc **UID ổn định** nếu dashboard/provisioning tham chiếu bằng UID.
3. Nhập **base URL** mà Grafana server truy cập được; kiểm tra scheme `http://`/`https://`, hostname, port và prefix khi dùng gateway.
4. Thiết lập **Basic Auth / custom header / token / mTLS** theo yêu cầu backend. Chỉ cung cấp quyền đọc cần thiết, lưu bí mật bằng cơ chế được hỗ trợ.
5. Nếu dùng HTTPS với CA nội bộ, cấu hình **CA certificate**; chỉ bật client certificate/key khi **server thực sự yêu cầu mTLS**. Giữ xác minh server TLS bật.
6. Sử dụng **Save & test** hoặc chức năng kiểm tra tương đương. Đọc thông báo lỗi cụ thể, không coi kết quả kiểm tra cơ bản là xác nhận mọi query sẽ hoạt động.
7. Mở **Explore**, chọn data source, chạy truy vấn có dữ liệu thực và kiểm tra cả khoảng thời gian, tenant, quyền truy vấn, nhãn và retention.
8. Sau khi cả ba nguồn hoạt động, thử liên kết **log có trace ID → Tempo** hoặc **exemplar metric → trace** nếu telemetry và cấu hình data links hỗ trợ.

**Lưu ý:** Khi giao diện che giá trị secure fields sau khi lưu, đó là hành vi bảo vệ bí mật; đừng cố truy xuất hoặc sao chép giá trị đã lưu ra dashboard JSON. Việc đổi token, rotate key hoặc đổi CA nên thực hiện theo quy trình quản trị bí mật của môi trường.

## 7. Khác biệt quan trọng giữa Prometheus, Loki và Tempo

| Backend | Kiểm tra sau khi kết nối | Vấn đề riêng dễ gặp |
|---|---|---|
| **Prometheus** | Query trong Explore như `up` khi metric tồn tại; kiểm tra nhãn và scrape targets bằng công cụ backend khi có quyền | `Save & test` thành công nhưng metric không được scrape; thiếu `job`/`instance`, query nhầm tenant hoặc đường API |
| **Loki** | Xem stream label và chạy LogQL với selector thực sự khớp dữ liệu | Label/tenant khác môi trường; gateway yêu cầu `X-Scope-OrgID`; ingest logs thất bại hoặc query ngoài retention |
| **Tempo** | Tìm một trace ID đã biết hoặc tìm trace theo thuộc tính thật trong Explore | Không có traces vì sampling, không propagate trace ID, không có searchable attributes hoặc trace đã hết retention |

Ví dụ truy vấn **PromQL** trong Explore:

```promql
sum by (job) (up)
```

Kết quả chỉ phản ánh các scrape targets xuất hiện trong dữ liệu `up`. Không thấy series có thể do query scope hoặc không tồn tại metric, chưa đủ để khẳng định backend đang ngừng hoạt động.

Ví dụ truy vấn **LogQL** (chỉ đúng nếu Loki stream thực sự có nhãn `service`):

```logql
{service="checkout"} |= "error"
```

Lỗi `no data` có thể do selector quá hẹp hoặc thời gian chưa phù hợp, dù data source kết nối bình thường. Header tenant phải được cấu hình theo hợp đồng gateway và quyền backend. Không coi `X-Scope-OrgID` là quyền truy cập chỉ bằng cách người dùng tự nhập một giá trị khác.

Ví dụ truy vấn **TraceQL** để tìm traces có resource attribute tương ứng:

```traceql
{ resource.service.name = "checkout" }
```

TraceQL hoặc truy vấn bằng trace ID có thể không thấy trace vì chưa ingest, sampling, search scope, quyền, retention hoặc thiếu thuộc tính. **Không dùng việc tìm thấy một trace để chứng minh dữ liệu metrics/logs cũng đầy đủ**.

## 8. Provisioning: nhất quán giữa dev, staging và production

Trong môi trường có nhiều Grafana instance, cấu hình data source thủ công dễ làm lệch URL, quyền và TLS. **Provisioning** cho phép quản lý data source bằng file cấu hình được version control và triển khai cùng môi trường. Những **bí mật thực** phải được cung cấp qua cơ chế quản trị secrets (ví dụ environment variables do secret manager/Kubernetes Secret inject), không commit vào repository.

### 8.1. Ví dụ một file data source provisioning

Ví dụ dưới đây mô tả **Prometheus qua HTTPS gateway**, dùng Bearer token từ environment variable. Giả định gateway đã có certificate được Grafana tin cậy (CA công khai hoặc trust store đã thiết lập):

```yaml
apiVersion: 1

datasources:
  - name: metrics-prod
    uid: metrics-prod
    type: prometheus
    access: proxy
    url: https://metrics.prod.example.internal
    editable: false
    jsonData:
      httpMethod: POST
      timeInterval: 15s
      tlsSkipVerify: false
      httpHeaderName1: Authorization
    secureJsonData:
      httpHeaderValue1: "Bearer $PROMETHEUS_READ_TOKEN"
```

Trong ví dụ, **`PROMETHEUS_READ_TOKEN` là tên biến môi trường để Grafana thay thế khi load provisioning**; cần cấp giá trị thực cho tiến trình Grafana từ nguồn bí mật của môi trường. Không đặt token thật vào YAML. Ở cấu hình provisioning Grafana, dấu `$` có ý nghĩa nội suy; nếu bí mật chứa ký tự `$`, cần tuân thủ quy tắc escape/variable substitution của phiên bản Grafana đang dùng để tránh thay đổi giá trị. `editable: false` hạn chế chỉnh sửa nguồn đã provision qua UI; cập nhật cấu hình qua quy trình triển khai.

Nếu dùng **Basic Auth** thay vì Bearer, ví dụ các trường tương ứng là:

```yaml
basicAuth: true
basicAuthUser: grafana-readonly
secureJsonData:
  basicAuthPassword: "$PROMETHEUS_BASIC_AUTH_PASSWORD"
```

Đây là một **phần cấu hình thay thế cơ chế xác thực** trong một mục data source, không phải file provisioning đầy đủ để ghép nguyên xi vào ví dụ Bearer bên trên. Tránh bật đồng thời nhiều cơ chế nếu gateway không yêu cầu.

Nếu sử dụng **CA riêng** hoặc **mTLS**, các tùy chọn Grafana data source hỗ trợ thường bao gồm:

```yaml
jsonData:
  tlsSkipVerify: false
  tlsAuthWithCACert: true
  tlsAuth: true
secureJsonData:
  tlsCACert: "$OBS_CA_PEM"
  tlsClientCert: "$GRAFANA_CLIENT_CERT_PEM"
  tlsClientKey: "$GRAFANA_CLIENT_KEY_PEM"
```

Đây là **đoạn tùy chọn bổ sung có điều kiện**, không được bật mTLS nếu endpoint không yêu cầu. Các biến `*_PEM` phải được cấp đúng **nội dung PEM** theo định dạng mà plugin và cơ chế provisioning chấp nhận; không nhầm giá trị PEM với đường dẫn file. Tùy plugin/phiên bản, cấu hình TLS có thể có trường hoặc hành vi khác nhau; hãy kiểm tra sau khi triển khai.

### 8.2. Ma trận môi trường và ranh giới bí mật

| Thuộc tính | Local/dev | Staging | Production |
|---|---|---|---|
| **URL** | Service name hoặc localhost đúng ngữ cảnh | Service nội bộ hoặc HTTPS gateway của staging | Private endpoint hoặc HTTPS gateway production |
| **Chứng chỉ** | HTTP trong sandbox hoặc CA test | CA staging được tin cậy; xác minh TLS bật | CA tin cậy, chứng chỉ và SAN đúng, giám sát expiry |
| **Thông tin xác thực** | Token thử nghiệm giới hạn phạm vi nếu cần | Identity/token chỉ đọc của staging | Identity/token riêng production, rotate và audit |
| **Tenant/namespace** | Dataset phát triển | Tenant staging | Tenant production có enforcement tại backend/gateway |
| **Quản lý secrets** | Biến môi trường test không commit | Secret manager/Kubernetes Secret tương ứng | Secret manager, quyền tối thiểu, kiểm soát vòng đời key |
| **Quyền thay đổi** | Nhóm phát triển trong sandbox | Theo quy trình kiểm thử | Qua review/configuration as code và kiểm soát quyền |

Không sao chép token production sang dev để sửa nhanh lỗi xác thực. Không dùng chung data source tên mơ hồ `prometheus` cho nhiều môi trường nếu việc lựa chọn sai có thể dẫn đến kết luận sai về sự cố. Nên gắn tên hoặc nhãn môi trường rõ ràng, dùng UID ổn định trong từng deployment và kiểm tra dashboard đang trỏ đúng UID/data source.

### 8.3. Thứ tự triển khai và cập nhật

1. Tạo DNS, Service/gateway, network policy và TLS cho backend trước.
2. Cấp identity và read-only permission phù hợp từng nguồn, từng tenant.
3. Cấp secrets cho tiến trình Grafana, bảo đảm cơ chế nội suy hoạt động và secret không rò rỉ vào nhật ký.
4. Triển khai provisioning, sau đó xác minh data source thực tế có URL, UID, authentication/TLS như mong đợi.
5. Kiểm tra query trong Explore bằng tài khoản có quyền phù hợp; thử cả metrics, logs, traces và liên kết tín hiệu.
6. Khi rotate token/cert hoặc đổi endpoint, cập nhật nguồn cấu hình, triển khai lại theo quy trình và kiểm chứng sau thay đổi.

## 9. Chẩn đoán sự cố theo lớp, không sửa mò TLS hay query

| Triệu chứng | Lớp cần kiểm tra | Cách xác minh và hướng xử lý |
|---|---|---|
| `lookup ... no such host` | DNS | Tên không phân giải từ pod/container Grafana; kiểm tra Service, namespace, DNS và hostname |
| `connection refused` | TCP/port | Backend chưa lắng nghe, port sai hoặc gateway không expose; kiểm tra protocol và cổng thực tế |
| `i/o timeout`, `context deadline exceeded` | Network / backend | NetworkPolicy/firewall, route, proxy, gateway hoặc backend quá tải; kiểm tra latency và điểm nghẽn |
| `401 Unauthorized` | Authentication | Header/token/password thiếu, hết hạn, sai audience hoặc gateway từ chối; xác nhận danh tính đúng |
| `403 Forbidden` | Authorization / tenant | Identity đã được nhận diện nhưng không đủ quyền, sai tenant hoặc policy từ chối |
| `404 Not Found` | URL/path/API | Base path/gateway route sai, plugin gọi API vào endpoint không hỗ trợ; kiểm tra URL và reverse proxy |
| `502/503/504` | Gateway/upstream | Gateway không liên hệ được backend, upstream không sẵn sàng hoặc timeout; xem gateway/backend logs |
| `x509: unknown authority` | TLS trust | Cấu hình đúng CA hoặc trust chain, giữ xác minh TLS bật |
| `x509: valid for ..., not ...` | TLS hostname | Sửa hostname/SNI hoặc cấp lại certificate có SAN đúng |
| TLS handshake failure / bad certificate | TLS/mTLS | Kiểm tra client cert/key, CA và chính sách TLS hai bên |
| `Save & test` OK nhưng Explore `No data` | Query / ingest / scope | Kiểm tra time range, labels, target scrape, tenant, retention, sampling và quy trình ingest |
| Một nguồn chạy, nguồn khác thất bại | Kết nối/backend riêng | Mỗi plugin có endpoint, auth, tenant và API riêng; so sánh cấu hình từng nguồn |

### Quy trình phân tầng

```mermaid
flowchart TD
    A[Panel / Explore lỗi] --> B{DNS & TCP từ Grafana đến backend OK?}
    B -- Không --> C[Sửa URL, service, DNS, network, port]
    B -- Có --> D{TLS handshake và server verification OK?}
    D -- Không --> E[Sửa CA, SAN, thời hạn, mTLS]
    D -- Có --> F{Auth & quyền / tenant OK?}
    F -- Không --> G[Sửa identity, token, role, tenant routing]
    F -- Có --> H{Đúng API path và query có dữ liệu?}
    H -- Không --> I[Kiểm tra plugin, path, time, labels, ingest]
    H -- Có --> J[Kiểm tra panel, transformations, variables, links]
```

Đừng vội bật “Skip TLS verify” khi thấy `401`: `401` là lỗi xác thực của HTTP, trong khi bỏ xác minh TLS chỉ tác động đến việc kiểm chứng danh tính server. Tương tự, tăng timeout không sửa được lỗi DNS hoặc sai `X-Scope-OrgID`.

### Phân biệt truy vấn thành công với cấu hình an toàn

Một cấu hình có thể trả dữ liệu nhưng vẫn chưa đạt yêu cầu vận hành: token có quyền quá rộng; dữ liệu production bị truy cập bằng nguồn dành cho staging; proxy truyền HTTP qua mạng không phù hợp; TLS verification bị tắt; hoặc dashboard tham chiếu data source có UID không ổn định. Vì vậy, kiểm tra cuối cùng cần bao gồm **đường mạng, quyền, tenant, TLS, nguồn bí mật và tính đúng đắn của dữ liệu**.

## 10. Tình huống thực hành: từ Docker Compose lên Kubernetes production

**Bối cảnh:** ở máy dev, nhóm chạy Grafana, Prometheus, Loki và Tempo dưới Docker Compose. Dashboard theo dõi `checkout` hoạt động khi URL data source là `http://prometheus:9090`, `http://loki:3100`, `http://tempo:3200`. Khi chuyển Grafana sang Kubernetes production, nhóm giữ nguyên các URL này, sau đó thay bằng `https://metrics.prod.example.internal` và nhận lỗi certificate lẫn `403`.

Hãy giải quyết theo thứ tự:

1. **Lập bảng đường kết nối** của từng backend trong Kubernetes: Grafana pod nằm ở namespace nào, Service/gateway của Prometheus/Loki/Tempo có tên và port nào, network policy có cho phép egress không. Giải thích vì sao tên `prometheus` từ Compose không tự tồn tại trong cluster.
2. **Phân loại lỗi:** certificate do CA nội bộ chưa được tin cậy hay do hostname SAN sai? Chỉ ra cách sửa từng loại mà không bỏ xác minh TLS.
3. **Xử lý `403`:** kiểm tra identity, token scope, quyền đọc backend, tenant header (nếu cần), gateway policy. Trình bày vì sao thay đổi CA không cấp thêm quyền đọc.
4. **Thiết kế provisioning:** đặt URL riêng theo môi trường, token được inject từ secret manager, không lưu token thật trong repository, giữ UID nhất quán và tắt chỉnh sửa UI ở nguồn được quản lý bằng mã khi phù hợp.
5. **Kiểm chứng sau triển khai:** chạy một PromQL có dữ liệu, một LogQL theo nhãn thật và tìm một trace ID được biết là tồn tại; thử chuyển từ log sang trace nếu pipeline có trace context.
6. **Ghi nhận bằng chứng:** lưu bảng URL, loại auth, phương thức xác minh TLS, quyền/tenant, cách test và kết quả cho từng data source, không ghi lại mật khẩu hoặc token.

**Tiêu chí hoàn thành:** người học phân biệt được `localhost`/service DNS giữa môi trường; xác định đúng URL theo đường mạng thực tế; xử lý riêng TLS, auth, authorization và tenant; kiểm chứng không chỉ bằng `Save & test` mà còn bằng query thật trong Explore; bảo vệ secrets và mô tả rõ cách provisioning khi chuyển môi trường.

## 11. Ghi nhớ

**URL phải đúng theo vị trí chạy Grafana; authentication xác định danh tính client; authorization quyết định client được đọc gì; TLS xác minh endpoint và bảo vệ kênh truyền; tenant routing xác định phạm vi dữ liệu khi backend hỗ trợ.** Các yếu tố này được cấu hình và kiểm chứng độc lập cho Prometheus, Loki, Tempo. Thiết lập data source vững chắc là tiền đề cho dashboard, variables, transformations, liên kết metrics–logs–traces và phân tích sự cố có thể tin cậy. Khi vận hành nhiều môi trường, dùng provisioning, UID rõ ràng, secret management và quy trình kiểm tra từ network đến Explore để giảm lỗi cấu hình lặp lại.
