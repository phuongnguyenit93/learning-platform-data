# Phân biệt kết nối từ Grafana server với truy cập từ trình duyệt

## 1. Mục tiêu và bối cảnh

Trong module **OBSERVABILITY_VISUALIZATION_GRAFANA**, người học thiết kế dashboard Grafana để truy vấn và trực quan hóa metrics, logs, traces từ **Prometheus, Loki, Tempo** hoặc nguồn tương thích; sử dụng Explore, panels, variables, transformations và liên kết giữa các tín hiệu để phân tích sự cố hệ thống. Muốn dashboard hoạt động ổn định, trước tiên phải hiểu **ai thực sự gửi request đến datasource, request đi qua mạng nào, và thành phần nào đang xác thực**.

Bài thuộc chương **Nguồn dữ liệu** tập trung vào một nhầm lẫn rất phổ biến: **“Tôi mở được URL Prometheus trong trình duyệt, vì sao Grafana vẫn báo không kết nối được?”** Hai phép thử đó có thể đi từ hai máy hoặc hai vùng mạng khác nhau, dùng DNS, chứng chỉ và thông tin xác thực khác nhau. Kết quả của phép thử này không bảo đảm kết quả của phép thử kia.

Sau bài học, người học có thể:

- Vẽ được đường đi của truy vấn khi Grafana dùng **server-side proxy/backend datasource** và khi một thành phần frontend truy cập API **trực tiếp từ trình duyệt**.
- Giải thích ý nghĩa của `localhost`, hostname nội bộ, cổng, DNS, TLS, CORS, proxy và firewall trong từng mô hình.
- Chọn đúng URL datasource cho Grafana chạy trên máy vật lý, Docker Compose hoặc Kubernetes.
- Đọc thông báo lỗi từ **Save & test**, Explore, panel và trình duyệt để xác định **bên nào** không kết nối được.
- Hiểu ảnh hưởng đối với **Grafana-managed alerting**, quyền truy cập, bí mật xác thực và provisioning.

> **Lưu ý phiên bản:** Một số bản Grafana cũ có lựa chọn **Access: Server / Browser** trong cấu hình datasource. Ở nhiều phiên bản và plugin hiện đại, việc truy vấn đi qua Grafana backend/proxy và không còn nút chọn Browser trực tiếp. Vì vậy, hãy hiểu **hai mô hình kết nối** trước; đừng cố tìm một nút “Browser” nếu giao diện hiện tại không hỗ trợ.

## 2. Ai kết nối tới ai?

Ở mô hình thường gặp với datasource Prometheus, Loki hoặc Tempo, browser **không** gọi thẳng API datasource. Browser gửi yêu cầu đến **Grafana server**, Grafana server gọi datasource rồi trả dữ liệu về cho frontend. Một số plugin hoặc tích hợp đặc thù có thể gửi request từ frontend trực tiếp tới endpoint bên ngoài, nhưng không nên mặc định mọi datasource đều làm được điều đó.

```mermaid
flowchart TB
    U[Trình duyệt người dùng] -->|HTTPS: tải UI và gửi query| G[Grafana server / backend]
    G -->|HTTP(S): proxy hoặc backend query| P[Prometheus / metrics]
    G -->|HTTP(S): proxy hoặc backend query| L[Loki / logs]
    G -->|HTTP(S): proxy hoặc backend query| T[Tempo / traces]
    U -.->|Chỉ với tích hợp hỗ trợ truy cập trực tiếp| X[API datasource bên ngoài]
```

Phân biệt ba đường mạng:

1. **Người dùng → Grafana:** Browser phải truy cập được địa chỉ Grafana, thường qua reverse proxy, VPN, SSO và HTTPS.
2. **Grafana → Datasource:** Tiến trình Grafana hoặc thành phần backend/plugin phải phân giải được hostname của datasource, kết nối đúng cổng, qua firewall/network policy và xác thực với datasource.
3. **Browser → Datasource (nếu có):** Browser phải truy cập trực tiếp được endpoint và chịu ràng buộc **same-origin policy, CORS, mixed content**, chứng chỉ tin cậy ở máy người dùng và cơ chế đăng nhập dành cho frontend.

Điểm quan trọng: **Grafana không mặc nhiên lưu trữ metrics, logs hay traces** và cũng không tự scrape mọi target. Ví dụ, Prometheus thu thập metrics theo cấu hình scrape của chính nó; Grafana gửi truy vấn đến API truy vấn Prometheus. Luồng dữ liệu **ứng dụng → backend quan sát** là chuyện khác với luồng **Grafana → backend quan sát**.

## 3. So sánh server-side và browser-direct

| Khía cạnh | Grafana server/backend truy cập datasource | Trình duyệt truy cập trực tiếp datasource |
| --- | --- | --- |
| Nơi chạy request đến datasource | Tiến trình Grafana, plugin backend hoặc hạ tầng backend tương ứng | Trình duyệt của mỗi người dùng |
| URL datasource được phân giải ở đâu? | Tại máy/container/pod Grafana | Tại máy người dùng |
| Mạng cần thông | Grafana server → datasource | Máy người dùng → datasource |
| DNS nội bộ như `prometheus.monitoring.svc.cluster.local` | Dùng được nếu Grafana nằm trong mạng/DNS phù hợp | Thường không phân giải được từ Internet hoặc máy ngoài cluster |
| `localhost` | Chỉ máy/network namespace của tiến trình Grafana | Chỉ máy/network namespace của browser người dùng |
| CORS của datasource | Không áp dụng cho HTTP server-to-server theo cơ chế CORS trình duyệt | Thường bắt buộc khi gọi API khác origin |
| TLS/trust store | Tin cậy chứng chỉ ở môi trường backend Grafana | Tin cậy chứng chỉ ở máy và browser người dùng |
| Secrets/credentials | Có thể lưu ở cấu hình bí mật phía server theo khả năng plugin | Không nên đặt bí mật dùng chung trong JavaScript hoặc browser |
| Grafana-managed alerting | Cần đường truy vấn thực thi được ở backend và datasource/plugin hỗ trợ alerting | Chỉ có đường gọi từ browser không đủ để backend đánh giá alert |
| Độ ổn định | Phụ thuộc kết nối cố định giữa các thành phần server | Có thể khác theo VPN, proxy, DNS và chính sách trên từng máy người dùng |

Không nên xem cột thứ hai như một công tắc phổ quát: **khả năng truy cập trực tiếp và chế độ truy vấn phụ thuộc từng datasource plugin và phiên bản Grafana**. Một dashboard có thể tải bình thường trong trình duyệt nhưng query lỗi vì Grafana backend không kết nối được tới datasource.

### 3.1. Request nhìn thấy trong Developer Tools có nghĩa gì?

Trong tab **Network** của DevTools, bạn có thể thấy browser gửi request tới đường dẫn như `/api/ds/query` hoặc một endpoint proxy datasource trên **domain Grafana**. Điều đó chứng minh browser **đang gọi Grafana**, chưa chứng minh browser gọi trực tiếp Prometheus/Loki/Tempo. Grafana có thể tiếp tục gửi request khác tới backend mà DevTools phía browser không nhìn thấy.

Chỉ khi **Request URL** thực sự là domain của datasource bên ngoài (và plugin hỗ trợ cách này), mới có cơ sở nói browser gọi trực tiếp. Cần xem chính xác **hostname và origin** của request, không kết luận từ việc payload chứa PromQL hoặc URL nội bộ.

## 4. `localhost`: cùng chữ, khác máy

`localhost`, `127.0.0.1` và `::1` thường trỏ đến **chính môi trường thực thi đang thực hiện kết nối**. Với Docker/Kubernetes, mỗi container/pod có thể có network namespace riêng. Đây là nguồn gốc của nhiều lỗi cấu hình datasource.

Giả sử:

- Browser chạy trên laptop nhân viên.
- Grafana chạy trong container `grafana`.
- Prometheus chạy trong container `prometheus` trên cùng Docker Compose network.
- Cổng Prometheus có thể được publish ra máy host để debug.

Khi đó:

| URL | Khi nhập từ đâu | Máy/endpoint thực sự được nhắm đến |
| --- | --- | --- |
| `http://localhost:9090` | Browser trên laptop chạy Prometheus local hoặc host publish cổng 9090 | Cổng 9090 của laptop/host mà browser đang chạy |
| `http://localhost:9090` | Grafana container | Cổng 9090 **bên trong namespace của container Grafana**, không phải container Prometheus |
| `http://prometheus:9090` | Grafana container cùng Compose network | Service/container Prometheus được DNS nội bộ của mạng Compose phân giải |
| `http://prometheus:9090` | Browser ngoài Compose network | Thường **không** phân giải được hostname `prometheus` |

**Kết luận thực hành:** nếu Grafana và Prometheus là hai service Compose cùng mạng, URL datasource thường là **`http://prometheus:9090`** (tên service và port thực tế), dù người dùng truy cập giao diện Prometheus trên host qua `http://localhost:9090`.

Nếu Grafana chạy **trực tiếp trên máy host** và Prometheus publish cổng 9090 ở host đó, `http://localhost:9090` có thể đúng. Nếu Grafana ở container và nguồn ở host, hostname `host.docker.internal` có thể dùng trên Docker Desktop và một số cấu hình khác, **nhưng không có trên mọi môi trường Linux**; cần xác minh routing/binding cụ thể.

### 4.1. Ví dụ Docker Compose (để đọc đường mạng)

```yaml
services:
  grafana:
    image: grafana/grafana
    ports:
      - "3000:3000"
    # Cùng default Compose network với prometheus.
  prometheus:
    image: prom/prometheus
    ports:
      - "9090:9090"  # Chỉ cần nếu host phải truy cập Prometheus.
```

Với bố cục minh họa này, datasource Prometheus trong Grafana có thể dùng:

```text
http://prometheus:9090
```

`prometheus` là **service name** trong DNS mạng Compose. `9090` ở đây là cổng **bên trong** service. Cấu hình chạy thực tế vẫn cần tệp Prometheus, quyền mạng, volume, lifecycle và bảo vệ endpoint thích hợp; đoạn Compose chỉ minh họa địa chỉ, chưa phải một stack hoàn chỉnh.

### 4.2. Trong Kubernetes

Một datasource trong cluster có thể được Grafana truy cập qua Service DNS, chẳng hạn:

```text
http://prometheus.monitoring.svc.cluster.local:9090
```

Ví dụ này giả định có Service tên `prometheus` trong namespace `monitoring` và cổng 9090. **Không suy ra tên Service từ tên Deployment/Pod**: hãy kiểm tra Service và cổng thật trong cluster. Grafana chạy ngoài cluster có thể không phân giải hoặc kết nối được domain `svc.cluster.local`; lúc đó cần con đường mạng hợp lệ khác (private networking, gateway, tunnel được quản lý hoặc dịch vụ công khai có kiểm soát).

## 5. Tại sao URL mở được trên browser mà Grafana vẫn lỗi?

Hai phép thử sử dụng **điểm xuất phát khác nhau**:

- Nhập URL Prometheus/Loki vào **thanh địa chỉ browser** kiểm tra máy người dùng → endpoint. Việc này còn có thể đi qua VPN, proxy doanh nghiệp hoặc một phiên đăng nhập sẵn trong browser.
- Nhấn **Save & test** trên datasource, hoặc chạy query trong **Explore** qua Grafana backend, kiểm tra Grafana → endpoint và khả năng API/credentials của datasource. Một số plugin có đường health check riêng; thao tác test thành công vẫn chưa bảo đảm mọi truy vấn và mọi quyền đều hoạt động.
- Truy cập **UI Grafana** thành công chỉ xác nhận browser → Grafana; không chứng minh Grafana → Prometheus/Loki/Tempo hoạt động.

Ví dụ cụ thể:

**Tình huống A:** Browser trên laptop vào `http://localhost:9090` và thấy giao diện Prometheus. Grafana chạy trong container; datasource cũng đặt `http://localhost:9090`. Grafana báo `connection refused` vì tại container Grafana không có process nghe cổng 9090. Cần đặt URL theo địa chỉ **Prometheus mà Grafana container truy cập được**.

**Tình huống B:** Grafana chạy trong Kubernetes, datasource đặt `http://prometheus.monitoring.svc.cluster.local:9090`. Dashboard hoạt động, nhưng nhân viên gõ URL đó vào browser laptop thì không mở được. Điều này **không chứng minh datasource hỏng**; host DNS trong cluster không nhất thiết công khai ra laptop.

**Tình huống C:** Một plugin/frontend cố gọi `https://metrics.example.internal` trực tiếp từ browser. Browser bị CORS hoặc VPN/DNS chặn, trong khi server Grafana có thể gọi endpoint bình thường. Cần xác định plugin hỗ trợ backend proxy hay không; tránh mở CORS đại trà chỉ để “sửa” một cấu hình sai đường đi.

## 6. DNS, port, routing và firewall: xác định lỗi theo tầng

Khi Grafana không truy vấn được, hãy đi từ **địa chỉ đích** đến **quyền truy cập API**, không thay URL ngẫu nhiên.

| Triệu chứng từ kết nối Grafana → datasource | Nguyên nhân có thể | Hướng kiểm tra |
| --- | --- | --- |
| `no such host` / không phân giải tên | Grafana không dùng được DNS hoặc hostname đó | Kiểm tra hostname, Service/Compose network, DNS resolver **từ Grafana** |
| `connection refused` | Đích có thể đến được nhưng không có process nghe cổng, port sai, service chưa sẵn sàng | Kiểm tra cổng, bind address, trạng thái tiến trình và route |
| `i/o timeout` / `context deadline exceeded` | Firewall/network policy, route hoặc backend quá chậm | Kiểm tra routing, proxy, egress và độ trễ từ môi trường Grafana |
| `401 Unauthorized` | Thiếu/sai thông tin đăng nhập, token hết hạn | Kiểm tra cấu hình auth của datasource và quyền backend |
| `403 Forbidden` | Có danh tính nhưng thiếu quyền, chính sách chặn hoặc gateway từ chối | Kiểm tra scope/role, ACL và response thực |
| `404 Not Found` | URL/path API sai hoặc qua reverse proxy không đúng prefix | Kiểm tra base URL, reverse proxy rewrite, endpoint datasource |
| `502/503/504` | Reverse proxy/gateway hoặc upstream có lỗi, không sẵn sàng hoặc timeout | Đọc logs tương ứng, phân biệt Grafana gateway với backend datasource |
| `x509: certificate signed by unknown authority` | Grafana backend không tin CA ký chứng chỉ datasource | Cấu hình CA/trust store hợp lệ cho backend; xác minh hostname và chain |
| Browser báo `CORS` hoặc `Mixed Content` | Request trực tiếp từ browser bị chính sách browser chặn | Xác định Request URL và đường truy cập trực tiếp; xét khả năng dùng backend proxy |
| Query có kết quả `No data` nhưng không báo network error | Query chạy được nhưng không có series/traces/logs khớp | Xem time range, labels, tenant, retention, scrape và permissions |

Thông báo lỗi có thể được bọc lại bởi plugin, gateway hoặc phiên bản Grafana. Vì vậy hãy xem **HTTP response, query error và log phù hợp**, không chỉ dựa vào một chuỗi chữ.

### 6.1. Phép thử từ đúng nơi phát sinh request

Nếu Grafana chạy trong container cùng mạng với Prometheus, ví dụ truy vấn readiness từ **môi trường có cùng đường mạng với Grafana**:

```bash
# Chạy trong một shell/debug container có cùng mạng phù hợp.
curl -fsS --connect-timeout 3 http://prometheus:9090/-/ready

# Kiểm tra API query Prometheus thực tế.
curl -fsS --get --data-urlencode 'query=up' http://prometheus:9090/api/v1/query
```

Nếu hai lệnh chạy được trên **máy laptop** nhưng không chạy được từ môi trường Grafana, cần xử lý DNS, cổng, network policy hoặc định tuyến **từ Grafana**. Đường `/-/ready` là ví dụ cho **Prometheus**; API/health endpoint của Loki, Tempo hoặc datasource khác cần được kiểm tra theo sản phẩm và triển khai thực tế.

Với Kubernetes, có thể kiểm tra Service/port trước:

```bash
kubectl -n monitoring get svc
```

Sau đó sử dụng quyền truy cập thích hợp để chạy một công cụ HTTP/DNS trong pod có cùng điều kiện mạng như Grafana hoặc debug pod tương đương. Container Grafana production có thể **không cài curl, wget hoặc nslookup**; thiếu công cụ không phải bằng chứng mạng hỏng. Không bật truy cập công khai hay thay firewall tùy tiện chỉ để thử.

## 7. CORS, TLS và mixed content thuộc về phía nào?

### 7.1. CORS chỉ là quy tắc của trình duyệt

CORS (*Cross-Origin Resource Sharing*) quyết định trình duyệt có cho JavaScript đọc response từ origin khác hay không. Chẳng hạn UI ở `https://grafana.example.com` gọi trực tiếp `https://metrics.example.com` là **cross-origin**; API đích cần trả về các CORS headers phù hợp nếu plugin thật sự gửi request từ browser.

Với đường **browser → Grafana → datasource**, browser chỉ giao tiếp với origin Grafana; HTTP request **từ Grafana backend sang datasource** không bị browser áp CORS. **Thêm `Access-Control-Allow-Origin: *` vào Prometheus không chữa được lỗi DNS hoặc `connection refused` giữa Grafana và Prometheus**. Cũng không nên dùng wildcard CORS tùy tiện cho API có thông tin xác thực.

### 7.2. Mixed content và HTTPS

Nếu trang Grafana chạy trên **HTTPS** mà JavaScript trong browser cố gọi trực tiếp API **HTTP**, browser thường chặn active mixed content. Khi request đi qua Grafana backend, browser chỉ thấy HTTPS tới Grafana; việc backend có thể dùng HTTP nội bộ hay không là vấn đề **mạng nội bộ và chính sách bảo mật** riêng. Trong môi trường sản xuất, ưu tiên mã hóa đường truyền khi có yêu cầu bảo mật hoặc đi qua mạng không đáng tin.

Nếu datasource dùng HTTPS với chứng chỉ CA nội bộ, **Grafana server** cần tin CA đó khi backend mở kết nối; cài CA trên laptop nhân viên không tự sửa được chứng chỉ của môi trường Grafana. Chiều ngược lại, browser mở trang Grafana qua HTTPS thì **trình duyệt** phải tin chứng chỉ của domain Grafana.

### 7.3. Reverse proxy, URL prefix và proxy công ty

Proxy/Gateway có thể thêm tiền tố đường dẫn như `/prometheus/`, chuyển hướng, yêu cầu auth riêng hoặc chặn một số HTTP methods. Endpoint truy cập qua browser UI của hệ thống quan sát **chưa chắc** là API URL đúng để Grafana query. Xác minh đường dẫn API cuối cùng và cấu hình rewrite bằng một phép truy vấn mẫu. Nếu mạng Grafana đi qua HTTP proxy doanh nghiệp, cấu hình proxy/no-proxy cần được đánh giá ở **nơi chạy Grafana**; không suy từ thiết lập proxy của laptop.

## 8. Xác thực, phân quyền và vị trí lưu bí mật

Có ít nhất hai lớp xác thực riêng:

1. **Người dùng → Grafana:** người dùng đăng nhập Grafana bằng tài khoản, SSO hoặc phương thức khác; quyền dashboard/folder/data source quyết định họ được phép xem và truy vấn gì.
2. **Grafana → Datasource:** Grafana backend dùng cấu hình kết nối riêng như Basic Auth, API token, OAuth/identity forwarding hoặc chứng chỉ, tùy datasource plugin và hệ thống đích.

Đăng nhập Grafana thành công **không mặc định** cấp quyền đọc tất cả dữ liệu Prometheus/Loki/Tempo. Tương tự, mở được giao diện datasource trong browser nhờ cookie/VPN riêng **không tự cung cấp** token đó cho Grafana server.

Với backend datasource, thông tin nhạy cảm nên được quản lý bằng cơ chế secrets/secure configuration của Grafana hoặc hệ thống quản lý bí mật được tổ chức phê duyệt. Browser có thể nhìn thấy **query và dữ liệu trả về** qua DevTools, nhưng không có nghĩa browser được phép đọc bí mật cấu hình lưu phía server. Với frontend truy cập trực tiếp, **không nhúng token quản trị hoặc khóa dùng chung** vào JavaScript, URL, variable hay cấu hình công khai.

**Câu hỏi bảo mật khi chọn đường truy cập:** liệu mỗi người dùng có cần được cấp quyền trực tiếp trên datasource, hoặc hệ thống muốn tập trung kiểm soát quyền tại Grafana? Câu trả lời phụ thuộc plugin, mô hình tenancy, RBAC và yêu cầu kiểm toán. Không coi proxy là một cơ chế phân quyền dữ liệu đầy đủ nếu backend credentials được chia sẻ rộng: cần có chính sách phân quyền đúng ở từng lớp.

## 9. Cấu hình datasource và lưu ý provisioning

Trong giao diện Grafana, người có quyền quản trị datasource thường vào khu vực **Connections / Data sources** (tên menu thay đổi theo phiên bản), chọn Prometheus, Loki, Tempo hoặc plugin tương ứng, nhập URL mà **Grafana backend có thể truy cập**, cấu hình auth/TLS rồi chạy **Save & test**.

Với deployment Docker Compose giả định ở phần 4, một ví dụ provisioning datasource Prometheus là:

```yaml
apiVersion: 1

datasources:
  - name: Prometheus
    type: prometheus
    uid: prometheus-main
    access: proxy
    url: http://prometheus:9090
    isDefault: true
    editable: false
```

Đây là **ví dụ cấu hình Grafana datasource provisioning**, không phải cấu hình Prometheus. `access: proxy` biểu thị cách truy cập từ phía Grafana trong những cấu hình hỗ trợ trường này; nhiều datasource hiện đại sử dụng backend mặc định và có thể không hiển thị tùy chọn tương ứng trên UI. `url` phải được thay bằng hostname/port **thực** từ môi trường chạy Grafana. `editable: false` ngăn chỉnh sửa datasource từ UI trong các cấu hình hỗ trợ; cập nhật cần đi qua nguồn provisioning rồi đồng bộ/restart theo cơ chế vận hành.

Với Loki và Tempo, cùng nguyên tắc về **địa chỉ được Grafana server nhìn thấy** nhưng port, URL prefix, auth, tenant headers và API khác Prometheus. Các giá trị minh họa thường gặp trong mạng Compose là `http://loki:3100` và `http://tempo:3200`; không dùng chúng khi tên service hoặc port triển khai khác.

**Provisioning không giải quyết đường mạng:** một YAML cấu hình đúng cú pháp nhưng hostname chỉ tồn tại trên laptop hoặc network khác vẫn không kết nối được. Ngược lại, mở được UI datasource không bảo đảm tài khoản/token được Grafana dùng có quyền query API.

## 10. Tác động đến Explore, panels, variables và alerting

Cùng một datasource có thể được dùng ở nhiều nơi:

| Tính năng | Truy vấn hoặc thao tác | Liên hệ đến đường kết nối |
| --- | --- | --- |
| **Explore** | Thử PromQL, LogQL, TraceQL hoặc xem dữ liệu theo datasource | Request thường đi qua Grafana/backend plugin; kiểm tra lỗi query theo datasource |
| **Panel** | Vẽ time series, logs, table, traces hoặc visualization khác | Panel có thể trống khi query backend lỗi dù UI dashboard tải được |
| **Dashboard variables** | Query danh sách label/job/service hoặc giá trị lọc | Variable query vẫn cần đường truy cập và quyền API phù hợp |
| **Transformations** | Chuyển đổi kết quả sau khi query | Không sửa được lỗi DNS, timeout, 401 ở datasource |
| **Data links/trace correlations** | Chuyển từ metric sang log/trace, giữ thời gian và ngữ cảnh | Link có thể mở UI nhưng truy vấn đích vẫn cần quyền mạng và dữ liệu tồn tại |
| **Grafana-managed alerting** | Đánh giá biểu thức trên backend theo lịch, ngay cả khi không ai mở dashboard | Cần backend hỗ trợ alert evaluation và truy cập được datasource; đường chỉ hoạt động trong browser không đủ |

Lưu ý: việc một datasource chạy được trong Explore **không tự chứng minh** tất cả dạng alerting đều hỗ trợ. Một số plugin/loại query và tính năng alerting có giới hạn khác nhau; cần kiểm tra khả năng backend query và hỗ trợ alert của datasource cụ thể.

Bốn tình huống thực hành giúp tránh nhầm:

- **Panel hiển thị “No data”:** đây có thể là query không có dữ liệu theo time range/label, không nhất thiết là lỗi mạng. Hãy thử query gọn trong Explore và xem thông báo cụ thể.
- **Variables trống:** nếu variable query bị lỗi 403 hoặc không có quyền đọc metadata labels, các panel phụ thuộc biến có thể trống. Kiểm tra cả variable lẫn panel.
- **Đổi visualization:** từ Time series sang Stat không biến mất lỗi kết nối; cần sửa nguồn query trước.
- **Alerts không đánh giá được:** nếu plugin chỉ query được trong browser hoặc backend không có route tới datasource, Grafana-managed alerting không thể dựa vào thao tác mở UI của một người dùng để hoàn thành lịch đánh giá.

## 11. Quy trình xử lý sự cố từng bước

Áp dụng quy trình dưới đây khi **Data source test**, Explore hoặc panel báo lỗi kết nối.

```mermaid
flowchart TD
    A[Explore/panel hoặc Save & test lỗi] --> B[Kiểm tra Request URL và loại lỗi]
    B --> C{Có request trực tiếp từ browser tới datasource?}
    C -->|Có| D[Kiểm tra DNS/VPN/CORS/TLS phía browser và khả năng plugin]
    C -->|Không, qua Grafana| E[Kiểm tra URL và mạng từ Grafana backend]
    E --> F{DNS và TCP tới port hoạt động?}
    F -->|Không| G[Sửa hostname/port/routing/firewall]
    F -->|Có| H[Kiểm tra TLS, auth, API path, quyền và query]
    D --> I[Thử lại query trong Explore]
    G --> I
    H --> I
    I --> J{Query trả dữ liệu mong đợi?}
    J -->|Không| K[Kiểm tra thời gian, labels, tenant, retention và instrumentation]
    J -->|Có| L[Kiểm tra panels, variables và alerts]
```

### Bước 1. Xác định nơi thất bại

Ghi lại datasource, URL không chứa secrets, nơi xảy ra lỗi (Save & test/Explore/panel/alert), thời gian và mã HTTP/loại lỗi. Tránh chia sẻ token, cookie, authorization headers hoặc URL có mật khẩu trong ticket và ảnh chụp.

### Bước 2. Xác định đường request

Quan sát Network của browser: request đi tới **Grafana origin** hay domain datasource? Nếu tới Grafana, kiểm tra tiếp backend logs và kết nối từ runtime Grafana. Không chạy `curl` trên laptop rồi kết luận rằng container Grafana kết nối được.

### Bước 3. Kiểm tra URL theo deployment

- **Grafana trên host:** dùng địa chỉ backend đi được từ host, có thể là loopback nếu datasource thực sự ở cùng host.
- **Grafana trong Docker Compose:** dùng service DNS và cổng container trên network chia sẻ.
- **Grafana trong Kubernetes:** dùng đúng Service, namespace, port, network policy; xác minh tại runtime Grafana.
- **Grafana Cloud/hosted:** datasource private cần phương án kết nối private được dịch vụ hỗ trợ hoặc gateway/đường mạng phù hợp; không coi hostname nội bộ của laptop/cluster là tự truy cập được từ cloud.

### Bước 4. Kiểm tra API và xác thực

Sau khi DNS/TCP ổn, xác minh TLS, base path, method, token/tenant headers, quyền query. Phân biệt kết nối thành công tới trang HTML với gọi thành công **API truy vấn**. Với Prometheus có thể kiểm tra endpoint `/api/v1/query` và biểu thức `up` nếu phù hợp; với Loki/Tempo phải dùng API query tương ứng.

### Bước 5. Kiểm tra ngữ nghĩa dữ liệu

Ngay cả khi request thành công, có thể không có dữ liệu do lựa chọn time range, nhãn sai, target chưa scrape, log retention, trace sampling, tenant khác hoặc query quá hẹp. Quay lại Explore để so sánh một query gọn với query trong panel.

### Bước 6. Xác minh trên toàn chuỗi

Sau khi sửa đúng nguyên nhân, chạy **Save & test** nếu có, query trong **Explore**, quan sát panel theo thời gian phù hợp, kiểm tra variable phụ thuộc và quy trình alert nếu có. Tránh đánh dấu “đã sửa” khi mới chỉ mở được UI Grafana hoặc endpoint readiness trên laptop.

## 12. Case study: sự cố kết nối Prometheus trong Docker

Một nhóm phát triển có dashboard Grafana chạy tại `http://localhost:3000` trên máy host. Trong cùng Compose project, Grafana và Prometheus là hai service riêng. Kỹ sư mở `http://localhost:9090` từ browser và thấy Prometheus vẫn hoạt động. Nhưng trong Grafana, datasource Prometheus cũng đặt `http://localhost:9090` và panel hiện lỗi kết nối.

**Phân tích theo đường request:**

1. Browser → `localhost:3000`: kết nối đến cổng Grafana đã publish trên host, thành công.
2. Browser → `localhost:9090`: kết nối đến cổng Prometheus đã publish trên host, thành công.
3. Grafana container → `localhost:9090`: trỏ về **container Grafana**, không trỏ đến service Prometheus; kết nối thất bại nếu không có tiến trình nghe cổng đó.
4. Grafana container → `prometheus:9090`: dùng DNS Compose và cổng nội bộ của service Prometheus; đây là đích phù hợp **nếu hai service cùng mạng**.

Sửa URL datasource thành `http://prometheus:9090`, xác minh DNS và API từ mạng Grafana, rồi thử `up` trong Explore. Nếu query trả dữ liệu, kiểm tra dashboard và các biến. **Không cần** làm cho hostname `prometheus` phân giải được ở browser laptop để dashboard hoạt động theo đường backend.

Ngược lại, nếu team chuyển Grafana sang một máy khác ngoài Compose network, `prometheus:9090` có thể không còn hợp lệ: phải thiết kế kết nối mới dựa trên mạng giữa hai hệ thống. Một URL datasource đúng là **địa chỉ đúng từ nơi chạy phần gửi request**, chứ không phải địa chỉ tiện gõ nhất trên máy người dùng.

## 13. Bài tập tự kiểm tra

Hãy lập một bảng cho deployment mà bạn đang học, điền **nơi chạy browser, Grafana server, datasource, URL query, DNS và chính sách truy cập**. Sau đó trả lời những câu sau:

1. Nếu browser truy cập được `http://localhost:9090` nhưng Grafana trong container không truy cập được, cần kiểm tra namespace/hostname nào đầu tiên?
2. Trong DevTools, request gửi tới `https://grafana.example.com/api/ds/query`. Có thể khẳng định browser gọi trực tiếp Prometheus không? Vì sao?
3. Dashboard mở được nhưng panel ghi `x509: certificate signed by unknown authority`. Cần kiểm tra trust store ở đâu nếu query đi qua Grafana backend?
4. Browser nhận lỗi CORS khi gọi trực tiếp API ngoài origin. Việc mở CORS trên datasource có chữa `connection refused` giữa Grafana server và datasource không?
5. Vì sao một datasource chỉ được truy cập bằng JavaScript trong browser có thể không phù hợp cho Grafana-managed alerting?
6. Sau khi sửa kết nối, những bước nào xác minh được rằng datasource không chỉ có mạng mà còn trả về dữ liệu đúng cho panel?

**Checklist trước khi hoàn thành:** nêu được sơ đồ browser → Grafana → datasource, chỉ ra hai nghĩa khác nhau của `localhost`, xác định nơi phát sinh ít nhất một lỗi DNS/TCP/TLS/CORS/auth, dùng Explore xác minh một query thực và phân biệt vấn đề kết nối với **No data**. Khi làm được các thao tác này, người học đã có nền tảng để cấu hình datasource Prometheus, Loki, Tempo an toàn và điều tra dashboard có phương pháp.

