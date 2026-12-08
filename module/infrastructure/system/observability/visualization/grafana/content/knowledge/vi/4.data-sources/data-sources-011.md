# Xác minh kết nối thành công và quyền đọc tập dữ liệu thực tế

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt **kết nối data source thành công** với **đọc được đúng tập dữ liệu thực tế** trong Grafana.
- Kiểm tra từng lớp: địa chỉ backend, xác thực, quyền truy vấn, ngôn ngữ truy vấn, dữ liệu thực và môi trường/tenant.
- Dùng Grafana Explore để kiểm chứng Prometheus, Loki và Tempo với truy vấn hoặc đối tượng dữ liệu đã biết.
- Chẩn đoán sự khác nhau giữa lỗi mạng, HTTP 401/403, cú pháp truy vấn, No data và chọn nhầm data source.
- Ghi lại bằng chứng kiểm thử, kiểm tra quyền của đúng vai trò vận hành và xác nhận các liên kết metrics–logs–traces.

## 1. Kết nối được chưa có nghĩa là đọc được dữ liệu

**Data source trong Grafana** là cấu hình để kết nối và truy vấn một backend bằng plugin tương ứng. Prometheus hoặc nguồn tương thích cung cấp metrics, Loki cung cấp logs, Tempo cung cấp traces. Grafana đặt kết quả truy vấn vào panels, Explore hoặc các liên kết điều tra; nó không tự tạo ra telemetry ứng dụng.

Thao tác **Save & test** trên trang cấu hình data source thường kiểm tra khả năng kết nối và một số đặc tính của API theo cách plugin hỗ trợ. Một thông báo thành công là tín hiệu tốt, nhưng **chưa chứng minh**:

- Backend đang thu thập dữ liệu của dịch vụ cần quan sát.
- Credential có quyền truy vấn tenant, namespace hoặc tập dữ liệu được yêu cầu.
- Panel đang dùng đúng UID của nguồn production thay vì staging.
- Truy vấn chọn đúng metric, log stream, trace attribute và khoảng thời gian.
- Dữ liệu được nhìn thấy phản ánh đúng môi trường, service và thời điểm điều tra.
- Người trực hệ thống có cùng quyền đọc như người quản trị vừa tạo data source.

Ví dụ, Grafana kết nối thành công với Loki của staging nhưng dashboard có nhãn “Production”. Các truy vấn vẫn có thể trả log; vấn đề là **log thuộc môi trường khác**. Đây là lỗi ngữ cảnh có thể khó phát hiện hơn một thông báo lỗi kết nối.

Mục tiêu kiểm chứng phải cụ thể: **Với đúng danh tính người dùng, đúng data source và đúng khoảng thời gian, tôi có đọc được metric, log hoặc trace đã biết là tồn tại của dịch vụ cần quan sát hay không?**

## 2. Những lớp kiểm chứng cần phân biệt

~~~mermaid
flowchart TD
    A["Xác định UID, plugin và backend dự kiến"] --> B{"Endpoint reachable?"}
    B -->|Không| C["Kiểm tra DNS, network, port, TLS, proxy"]
    B -->|Có| D{"Xác thực và API cho phép truy vấn?"}
    D -->|Không| E["Kiểm tra token, role, tenant, policy"]
    D -->|Có| F{"Truy vấn hợp lệ trả dữ liệu thực?"}
    F -->|Không| G["Kiểm tra query, nhãn, ingest, retention, time range"]
    F -->|Có| H{"Đúng service, môi trường và quyền?"}
    H -->|Không| I["Đối chiếu UID, labels, scope, user role"]
    H -->|Có| J["Kiểm tra panel, Explore và liên kết tín hiệu"]
~~~

| Lớp | Kiểm tra gì? | Kết luận được đến đâu? |
| --- | --- | --- |
| **Định danh** | Name, UID, type, endpoint, organization | Biết Grafana sẽ dùng kết nối nào, chưa biết dữ liệu có đúng không |
| **Mạng** | Host, port, DNS, TLS và proxy | Grafana có thể tiếp cận endpoint |
| **Xác thực** | Token, basic auth, TLS client certificate nếu có | Backend chấp nhận danh tính cho request thử |
| **Quyền truy vấn** | Thao tác API và quyền theo tenant/dataset | Request có được thực thi trong phạm vi đã cấp |
| **Dữ liệu thật** | Metric/log/trace có timestamp đã biết | Dữ liệu mục tiêu tồn tại và có thể đọc |
| **Đúng phạm vi** | Environment, service, cluster, tenant | Không bị lẫn giữa các hệ thống |
| **Tích hợp** | Panel, variables, Explore, links | Quy trình điều tra dùng đúng nguồn và giữ ngữ cảnh |

Một kiểm tra ở lớp trên không tự động xác nhận mọi lớp dưới. **Save & test thành công** chỉ là một điểm trong chuỗi. **No data** khác **403 Forbidden**; **trả về dữ liệu** cũng chưa bảo đảm đó là dữ liệu của đúng môi trường.

## 3. Chuẩn bị một dữ liệu kiểm chứng đã biết

Trước khi thử một data source, nên chọn một mẫu có thể đối chiếu. Một hệ thống checkout phục vụ production có thể dùng:

| Loại tín hiệu | Đối tượng kiểm chứng giả định | Điều cần biết trước |
| --- | --- | --- |
| Metrics | Counter http_requests_total của checkout | Tên metric, các nhãn service/environment, khoảng đã có request |
| Logs | Một dòng log checkout đã phát sinh | Tên label, message hoặc request ID, timestamp |
| Traces | Trace ID của một yêu cầu checkout | Trace có được xuất và lưu, có hay không sampling |

**Các tên và nhãn trên chỉ là ví dụ**. Không mặc định mọi ứng dụng đều xuất metric đó hay Loki có nhãn service_name. Người thực hành cần xác nhận tên telemetry từ instrumentation hoặc dữ liệu hiện có.

Nên chuẩn bị thêm:

1. Instance Grafana và organization sử dụng.
2. UID, type, name và endpoint của từng data source.
3. Môi trường, cluster, tenant và tên service cần xác minh.
4. Tài khoản hoặc role sẽ dùng khi vận hành thực tế.
5. Khoảng thời gian chứa dữ liệu kiểm chứng, ghi cả múi giờ.
6. Quyền được cấp và cách ghi bằng chứng không lộ token hoặc dữ liệu nhạy cảm.

Không nên thử bằng tài khoản quản trị rồi suy ra người có quyền Viewer cũng đọc được. Khả năng xem dashboard, khả năng sử dụng data source và quyền mà credential có ở backend là các vấn đề riêng.

## 4. Quy trình tổng quát trên Grafana

Tên menu tùy phiên bản, nhưng trong nhiều giao diện có thể vào **Connections → Data sources**, chọn nguồn cần kiểm tra.

**Bước 1 — Kiểm tra cấu hình.** Đối chiếu UID và URL với hệ thống đã dự kiến. Ví dụ:

| Thuộc tính | Ví dụ |
| --- | --- |
| Name | Metrics - Production |
| UID | metrics-prod |
| Type | prometheus |
| URL | http://prometheus:9090 |
| Scope | production / checkout |

Địa chỉ trên chỉ là **ví dụ lab**, nơi service Prometheus có thể được phân giải từ môi trường chạy Grafana. Nếu Grafana chạy trong container, địa chỉ localhost nhìn từ Grafana có thể là container Grafana, không phải Prometheus ở container khác. Hãy kiểm tra khả năng kết nối từ đúng môi trường gửi truy vấn.

**Bước 2 — Save & test.** Ghi lại thông báo thành công hoặc lỗi của plugin. Thành công có nghĩa bài kiểm tra plugin thực hiện đã qua, không đồng nghĩa quyền đọc mọi dữ liệu.

**Bước 3 — Explore.** Chọn đúng data source; kiểm tra một truy vấn đơn giản rồi đến truy vấn dữ liệu thật. Xem trạng thái request, series/dòng log/trace, labels và timestamp.

**Bước 4 — Xác nhận ngữ cảnh.** So kết quả với môi trường, service, tenant và khoảng thời gian dự kiến. Nếu các panel sử dụng biến lọc, cần kiểm tra giá trị biến đang chọn.

**Bước 5 — Xác nhận với người sử dụng thực.** Lặp phép thử bằng role đại diện cho đội trực vận hành; chỉ sử dụng tài khoản và quyền được cấp.

**Bước 6 — Kiểm tra dashboard.** Mở panel liên quan và links đến logs/traces; xác nhận chúng dẫn đến đúng UID, đúng tín hiệu và đúng khoảng điều tra.

## 5. Kiểm chứng Prometheus: thực thi truy vấn khác đọc metric thật

Trong Explore, chọn data source Prometheus production.

### 5.1. Bài thử tối thiểu

~~~promql
vector(1)
~~~

Nếu trả về vector có giá trị 1, đường thực thi PromQL đang hoạt động cho request đó. Tuy nhiên, **vector(1) không đọc telemetry ứng dụng**. Nó chỉ tạo giá trị ngay trong biểu thức.

### 5.2. Kiểm tra metric thu thập

Nếu Prometheus có scrape job checkout, thử:

~~~promql
up{job="checkout"}
~~~

Thông thường, giá trị 1 biểu thị lần scrape gần nhất thành công cho target tương ứng, giá trị 0 biểu thị scrape thất bại. Nhưng **up=1 không chứng minh nghiệp vụ checkout hoạt động tốt**. Không thấy series có thể do tên job khác hoặc metric không tồn tại trong phạm vi truy vấn.

### 5.3. Xem một metric ứng dụng đã xác nhận tồn tại

Ví dụ instrumentation xuất counter http_requests_total với các nhãn service và environment:

~~~promql
sum(
  rate(
    http_requests_total{
      service="checkout",
      environment="production"
    }[5m]
  )
)
~~~

Kết quả là tốc độ trung bình yêu cầu mỗi giây trong cửa sổ 5 phút. Cần chọn khoảng có hoạt động thật và đủ mẫu để tính rate.

Nếu truy vấn rỗng, có thể xem các series thực tế đang có:

~~~promql
http_requests_total{service="checkout"}
~~~

Kiểm tra nhãn environment, job, instance và thời điểm mẫu thay vì tự đổi tên nhãn theo suy đoán. Trong hệ thống lớn, nên giới hạn phạm vi và time range, tránh truy vấn không lọc trên metric có cardinality cao.

**Cách đánh giá:**

| Quan sát | Điều có thể suy ra |
| --- | --- |
| vector(1) trả kết quả, metric thực không có | Kết nối truy vấn hoạt động; cần kiểm tra tên metric, nhãn, thời gian, scrape và phạm vi |
| up có giá trị 1, counter ứng dụng không có | Scrape của một target hoạt động nhưng telemetry ứng dụng hoặc tên metric chưa được chứng minh |
| Bỏ filter environment thì có dữ liệu | Cần kiểm tra nhãn thực tế và nguy cơ truy vấn sai môi trường |
| rate rỗng nhưng raw counter có series | Cửa sổ tính quá ngắn, thiếu mẫu hoặc chọn khoảng không phù hợp |
| HTTP 401/403 | Tập trung xác định lớp xác thực/ủy quyền từ chối |

Đặc biệt, không diễn giải dữ liệu rỗng là **0 lỗi**. Kết quả rỗng có thể do không có series, trong khi 0 là một giá trị có nghĩa của một series thực tế.

## 6. Kiểm chứng Loki: đọc được dòng log và đúng tenant

Với Loki, hãy xác nhận có stream log thật. Trong Explore, chọn data source Loki tương ứng và tìm theo nhãn thực tế.

Ví dụ stream có nhãn service_name:

~~~logql
{service_name="checkout"}
~~~

Nếu có nhãn environment, lọc cụ thể:

~~~logql
{service_name="checkout", environment="production"}
~~~

Nếu muốn tìm một sự kiện timeout đã biết:

~~~logql
{service_name="checkout", environment="production"} |= "timeout"
~~~

Tìm không thấy từ timeout **không đồng nghĩa Loki không có quyền đọc**. Có thể request không gặp timeout. Hãy kiểm tra một dòng log đã được phát sinh và đối chiếu timestamp, nội dung và các nhãn.

Một phép đếm dòng log trong cửa sổ 5 phút:

~~~logql
sum(
  count_over_time(
    {service_name="checkout"}[5m]
  )
)
~~~

Kết quả này giúp quan sát sự xuất hiện logs theo thời gian. Tuy nhiên việc đếm được dòng log chưa kiểm tra được nội dung hay request ID cụ thể; nên đọc ít nhất một bản ghi thật trong Explore.

### Khi Loki kết nối được nhưng truy vấn rỗng

Kiểm tra các khả năng theo thứ tự:

- Service có thực sự phát log và collector đã gửi tới Loki không?
- Label là service_name, app hay một tên khác? Có nhãn environment không?
- Time range có phủ thời điểm ingest của log không? Dữ liệu đã quá retention chưa?
- Loki đang dùng tenant nào? Cấu hình proxy/credential có định tuyến tới đúng tenant được cấp không?
- Một số thông tin nằm trong **nội dung log**, chưa được tạo thành **stream label**; khi đó selector theo nhãn không khớp.

Ở các triển khai Loki đa tenant, header như X-Scope-OrgID có thể được sử dụng theo kiến trúc tenant và proxy xác thực. Không tùy ý sửa tenant để đọc dữ liệu ngoài quyền được cấp. Nếu có chính sách cách ly dữ liệu, cần kiểm tra đúng lớp backend hoặc proxy đang thực thi chính sách.

## 7. Kiểm chứng Tempo: cần mở một trace có thật

Với Tempo, điều có giá trị nhất là **đọc được một trace cụ thể**, không chỉ nhìn thấy data source hiện trong danh sách.

**Cách đáng tin cậy:** lấy trace ID của request kiểm chứng đã được instrument, sau đó mở Explore với data source Tempo và tìm theo trace ID. Cần đối chiếu service, spans, timestamp và thời lượng với request đã biết.

Nếu hệ thống hỗ trợ TraceQL và các resource attributes phù hợp, có thể tìm:

~~~traceql
{ resource.service.name = "checkout" }
~~~

Kết quả truy vấn tìm kiếm phụ thuộc việc instrument ứng dụng, khả năng search của Tempo, thuộc tính được gửi, giới hạn thời gian và cấu hình backend. Tùy chế độ sampling, không phải request nào cũng tạo trace được lưu trữ.

**Không thấy trace không tự động là lỗi quyền.** Traces có thể thiếu vì:

- Chưa truyền trace context qua các dịch vụ.
- Sampling loại bỏ request đang kiểm tra.
- Collector chưa gửi hoặc backend chưa lưu trace.
- Truy vấn tìm kiếm không khớp resource attribute thực tế.
- Trace đã quá retention, hoặc tenant/endpoint không đúng.
- Backend thực sự từ chối request do quyền hoặc credential.

Khi đã có **một trace ID chắc chắn được ghi nhận**, phép tra cứu có thể phân biệt tốt hơn giữa lỗi tìm kiếm, lỗi dữ liệu và lỗi kết nối. Nếu mở được trace, vẫn chưa đủ cơ sở kết luận mọi request đều được ghi trace.

## 8. Quyền đọc Grafana và quyền đọc backend là hai lớp

Không nên coi việc đăng nhập Grafana thành công là bằng chứng rằng backend cho phép truy vấn tất cả telemetry. Cần phân biệt:

**Quyền ở Grafana:** tài khoản người dùng thuộc tổ chức/team nào, có được xem dashboard, Explore hoặc sử dụng data source nào? Một số cơ chế cấp quyền chi tiết có thể phụ thuộc phiên bản, gói và cấu hình Grafana.

**Quyền ở backend:** Prometheus/Loki/Tempo hoặc gateway phía trước kiểm tra credential nào, tenant nào, policy nào? Trong nhiều cài đặt, Grafana server dùng credential đã cấu hình tại data source thay mặt người xem, nên danh tính mà backend thấy có thể là danh tính kỹ thuật. Một số tích hợp hỗ trợ chuyển tiếp danh tính/token người dùng theo cấu hình riêng; không được giả định đây là mặc định.

**Quyền với dataset:** ngay cả khi API cho phép query, hệ thống có thể chỉ cho đọc một subset (tenant, namespace, nhãn hoặc tổ chức) hoặc trả về dữ liệu được lọc. Vì thế không có 403 chưa đủ chứng minh người dùng được phép đọc toàn bộ dataset.

| Tình huống | Câu hỏi cần trả lời |
| --- | --- |
| Admin đọc được, on-call Viewer không đọc được | Khác quyền Grafana, data source, organization hay danh tính gửi backend? |
| Metrics đọc được, logs bị 403 | Credential, tenant hoặc backend policy của Loki có khác Prometheus không? |
| Dashboard production hiển thị staging | UID, URL và variables đang trỏ môi trường nào? |
| Người xem dashboard tự sửa query để bỏ filter environment | Filter đó là tiện ích truy vấn hay chính sách bảo mật được backend thực thi? |
| Chuyển từ log sang trace báo permission denied | Người xem có được phép truy vấn Tempo với data source UID đích không? |

**Biến dashboard không phải hàng rào bảo mật.** Việc mặc định chọn environment=production không bảo đảm cách ly dữ liệu nếu người xem có thể tự thay truy vấn. Khi có yêu cầu bảo vệ tenant hoặc môi trường, cần cấu hình quyền thực sự ở nơi chịu trách nhiệm cung cấp dữ liệu.

### An toàn khi thử kết nối

- Không dán token, mật khẩu, cookie hoặc header bí mật vào issue, file Markdown hay ảnh chụp dashboard.
- Dùng cơ chế lưu secret phù hợp của Grafana/plugin hoặc hạ tầng quản lý bí mật.
- Không tắt kiểm tra TLS certificate chỉ để vượt qua lỗi kết nối; kiểm tra CA, hostname và endpoint đúng.
- Không tự nâng quyền admin hoặc đổi tenant khi chưa được cấp phép.
- Ghi lại **loại lỗi và lớp từ chối**, thay vì sao chép nội dung nhạy cảm từ request.

## 9. Ma trận bằng chứng: từ health check tới dữ liệu thật

| Bài kiểm chứng | Prometheus | Loki | Tempo |
| --- | --- | --- | --- |
| **UID đúng** | metrics-prod | logs-prod | traces-prod |
| **Kết nối** | Health/test thành công | Health/test thành công | Health/test thành công |
| **Truy vấn tối thiểu** | vector(1) | Truy vấn stream theo nhãn hợp lệ | Trace lookup/search được backend hỗ trợ |
| **Dữ liệu đã biết** | Series metric checkout có timestamp | Dòng log checkout có timestamp | Trace checkout có ID và spans |
| **Môi trường** | Nhãn/nguồn production | Tenant/nhãn production | Tenant/service production |
| **Role vận hành** | Query trong Explore/panel được | Đọc log cần thiết được | Mở trace cần thiết được |
| **Liên kết** | Panel trỏ UID đúng | Mở đúng log cùng time range | Mở đúng trace của request |

Đối với từng ô kiểm tra, ghi **PASS / FAIL / NOT TESTED** và bằng chứng đi kèm. Không đánh dấu PASS khi mới tạo cấu hình mà chưa chạy truy vấn. Không thay NOT TESTED bằng PASS chỉ vì một phép thử khác đã đạt.

### Mẫu biên bản kiểm chứng

~~~text
Grafana instance: <định danh nội bộ>
Environment/tenant: production / <tenant được cấp quyền>
Người kiểm tra/role: on-call Viewer
Data source name/UID/type: Metrics - Production / metrics-prod / prometheus
Backend endpoint: <URL nội bộ, không kèm credential>
Thời điểm kiểm tra: <timestamp và timezone>
Save & test: PASS / FAIL / NOT TESTED
Explore query: <truy vấn đã thực sự chạy>
Time range: <khoảng chứa dữ liệu đã biết>
Kết quả: <số series/dòng log/trace; nhãn và timestamp xác minh>
Quyền đọc dữ liệu thực: PASS / FAIL / NOT TESTED
Liên kết dashboard: PASS / FAIL / NOT TESTED
Người phụ trách / vấn đề còn lại: <ghi ngắn gọn>
~~~

Đây là biểu mẫu minh họa, **chưa phải kết quả đã kiểm thử của một hệ thống thực**.

## 10. Phân biệt lỗi bằng triệu chứng

| Triệu chứng | Khả năng cần kiểm tra | Hành động tiếp |
| --- | --- | --- |
| Data source not found | UID sai hoặc bị xóa, organization khác | So UID trong panel và danh sách data source |
| Timeout, DNS failure, connection refused | Grafana không tới được endpoint | Kiểm tra DNS, port, mạng container, firewall, proxy |
| TLS/certificate error | CA, certificate chain hoặc hostname sai | Sửa trust/TLS và URL theo cấu hình chính thức |
| HTTP 401 | Thiếu, hết hạn hoặc sai thông tin xác thực | Kiểm tra credential và danh tính request tại lớp bị từ chối |
| HTTP 403 | Không đủ quyền ở Grafana, proxy hoặc backend | Xác định lớp trả 403, role, tenant, policy |
| Query syntax error | Ngôn ngữ hoặc metric/selector không hợp lệ | So plugin type và cú pháp PromQL/LogQL/TraceQL |
| Query chạy nhưng No data | Không có mẫu, sai nhãn, time range, ingest/retention, tenant | Dùng dữ liệu đã biết tồn tại và đối chiếu thời điểm |
| Dữ liệu hợp lệ nhưng sai môi trường | Chọn nhầm UID/backend hoặc variable | So URL/UID và labels thực tế |
| Logs có kết quả nhưng trace link không mở | Thiếu trace ID, UID Tempo sai, sampling hoặc quyền | Kiểm tra liên kết, ID, time range và backend |

### Quy trình tình huống: Save & test xanh nhưng panel checkout trống

Giả sử người trực nhận báo cáo HTTP 5xx lúc 14:10, dashboard production lại hiển thị No data.

1. **Đối chiếu UID:** kiểm tra panel trỏ metrics-prod và URL backend thuộc production; không dựa vào tên panel.
2. **Thử đường query:** chạy vector(1) trong Explore để xem truy vấn PromQL có thực thi được không.
3. **Thử metric thật:** kiểm tra một series đã biết đang được thu thập; xem nhãn và timestamp thực tế.
4. **Kiểm tra thời gian:** đặt time range bao quanh 14:10, chú ý múi giờ và cửa sổ rate.
5. **Kiểm tra quyền:** nếu có 401/403, xác định Grafana hay backend từ chối; thử bằng role của đội trực.
6. **Đối chiếu tín hiệu:** vào logs-prod để tìm log checkout cùng thời gian; với Tempo, thử mở trace ID có thật nếu đã có.
7. **Ghi lại bằng chứng:** kết quả nào PASS, FAIL, NOT TESTED, nguyên nhân và phần nào vẫn chưa xác minh.

Trong trường hợp không đủ telemetry để chứng minh nguyên nhân, phải ghi rõ giới hạn dữ liệu. Tránh suy đoán rằng ứng dụng không lỗi chỉ vì panel chưa hiển thị gì.

## 11. Bài thực hành có thể lặp lại

**Bối cảnh:** Một lab có Grafana, Prometheus, Loki và Tempo, với ứng dụng checkout có thể phát một request được nhận diện. Nếu lab chưa chạy, có thể thiết kế phép thử; các kết quả chưa chạy phải để trạng thái **NOT TESTED**.

1. Ghi name, UID, type, URL và môi trường của ba data source cho metrics, logs, traces; xác định đúng role vận hành.
2. Chạy Save & test cho từng nguồn; mô tả chính xác bước kiểm tra này chứng minh được điều gì.
3. Với Prometheus, chạy vector(1), sau đó một metric có dữ liệu đã biết. So sánh ý nghĩa hai kết quả và giải thích trường hợp rate rỗng.
4. Với Loki, tìm một log thực sự đã phát sinh; xác minh timestamp, nhãn service/environment và tenant được phép đọc.
5. Với Tempo, mở trace ID có thật hoặc tìm theo thuộc tính đã xác nhận; nêu ảnh hưởng của sampling và retention.
6. Thử truy vấn từ tài khoản có vai trò người trực, xác định rõ nếu xảy ra lỗi quyền ở Grafana hoặc backend.
7. Mở panel dashboard, sử dụng liên kết tới log rồi trace; xác minh UID nguồn đích và khoảng thời gian không bị thay sai.
8. Hoàn thành ma trận PASS/FAIL/NOT TESTED kèm bằng chứng; nêu ít nhất hai nguyên nhân khác nhau cho trường hợp No data.

**Tiêu chí đạt:** kiểm chứng bằng dữ liệu thật, đúng UID, đúng scope và đúng vai trò; phân biệt kết nối API với quyền đọc thực tế; không tự suy diễn kết quả thành công hoặc mở rộng quyền ngoài phạm vi được cấp.

## 12. Ghi nhớ

**Kết nối khỏe mạnh là điều kiện cần; đọc được dữ liệu thực tế mới giúp dashboard đáng tin.** Hãy đi theo thứ tự: **UID và backend đúng → endpoint truy cập được → xác thực và quyền hợp lệ → query chạy được → telemetry thật xuất hiện → service/environment/tenant đúng → người vận hành đọc được → panel và liên kết điều tra hoạt động**.

Prometheus cần xác nhận có metric thật với nhãn/timestamp kỳ vọng; Loki cần xác nhận đọc được stream và nội dung log; Tempo cần xác nhận mở được một trace đã biết. Dùng Explore để đối chiếu, ghi lại bằng chứng, bảo vệ thông tin xác thực và phân biệt lỗi quyền, lỗi truy vấn, thiếu dữ liệu với chọn nhầm môi trường. Các kiểm chứng này tạo nền tảng cho dashboard, variables, transformations và liên kết metrics–logs–traces khi phân tích sự cố.
