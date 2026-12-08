# Phân biệt Grafana OSS, Enterprise và Grafana Cloud

## 1. Mục tiêu bài học

Khi xây dựng hệ thống quan sát (*observability*), chọn đúng phiên bản Grafana ảnh hưởng trực tiếp đến cách triển khai, quyền truy cập, chi phí vận hành và tốc độ xử lý sự cố. Sau bài học này, người học có thể:

- Giải thích sự khác nhau giữa **Grafana OSS**, **Grafana Enterprise** và **Grafana Cloud**, đồng thời phân biệt phần mềm trực quan hóa với nơi thực sự lưu metrics, logs, traces.
- Xác định chức năng nào dùng chung và chức năng nào liên quan đến giấy phép thương mại, gói dịch vụ hoặc quyền của người dùng.
- So sánh việc tự vận hành Grafana với sử dụng nền tảng quan sát được quản lý; lựa chọn phù hợp với yêu cầu bảo mật, quy mô và ngân sách.
- Áp dụng các khái niệm vào luồng điều tra sự cố bằng **Explore, dashboard panels, variables, transformations** và liên kết giữa Prometheus, Loki, Tempo.
- Đưa ra phương án kiểm soát truy cập, cấu hình dạng mã (*provisioning*) và kiểm chứng một quyết định chọn nền tảng.

Trong phạm vi module **OBSERVABILITY_VISUALIZATION_GRAFANA**, Grafana được dùng để thiết kế dashboard, truy vấn và trực quan hóa metrics, logs, traces từ Prometheus, Loki, Tempo hoặc nguồn tương thích. Bài này tập trung vào **lựa chọn phiên bản và mô hình vận hành**; các thao tác dựng từng panel, viết truy vấn nâng cao và cấu hình phân quyền chi tiết sẽ được áp dụng sâu hơn trong các chủ đề tương ứng.

## 2. Trước hết, tách ba khái niệm dễ nhầm

**Grafana** là lớp kết nối, truy vấn, trình bày và tương tác với dữ liệu. Một **data source** là kết nối đến hệ thống chứa dữ liệu như Prometheus, Loki, Tempo, PostgreSQL hoặc dịch vụ đám mây. **Observability backend** là hệ thống nhận và lưu dữ liệu: ví dụ Prometheus/Mimir cho metrics, Loki cho logs, Tempo cho traces. Cài Grafana OSS hoặc Grafana Enterprise **không tự tạo ra** một hệ thống lưu trữ metrics, logs và traces đầy đủ.

Ba lựa chọn được so sánh ở đây thuộc **hai trục quyết định**:

1. **Phiên bản và quyền tính năng:** OSS cung cấp lõi nguồn mở; Enterprise bổ sung tính năng thương mại và hỗ trợ chính thức khi có giấy phép phù hợp.
2. **Mô hình vận hành:** OSS và Enterprise thường do nhóm của bạn tự triển khai; Grafana Cloud là dịch vụ được Grafana Labs quản lý, kết hợp giao diện Grafana với các dịch vụ observability liên quan.

> **Điểm quan trọng:** Grafana Enterprise có **bản cài đặt/binary Enterprise** có thể chạy miễn phí với tập tính năng lõi tương đương OSS. Muốn sử dụng các tính năng Enterprise có trả phí, cần kích hoạt **giấy phép Enterprise hợp lệ**. Việc nhìn thấy tên bản cài “Enterprise” không có nghĩa là hệ thống đã được cấp quyền RBAC nâng cao, báo cáo PDF hay premium plugins.

### Hai luồng kiến trúc điển hình

```mermaid
flowchart TB
    A[Ứng dụng / Kubernetes / hạ tầng] --> B[Instrumentation và bộ thu thập<br/>Prometheus, Grafana Alloy, OpenTelemetry]
    B --> C1[Metrics: Prometheus / Mimir tự vận hành]
    B --> C2[Logs: Loki tự vận hành]
    B --> C3[Traces: Tempo tự vận hành]
    C1 --> D[Grafana OSS hoặc Enterprise tự vận hành]
    C2 --> D
    C3 --> D
    B --> E[Grafana Cloud: endpoint ingest và dịch vụ<br/>metrics / logs / traces được quản lý]
    E --> F[Grafana UI trên Cloud]
```

Sơ đồ biểu diễn **hai phương án triển khai**, không bắt buộc phải dùng đồng thời: ở nhánh tự vận hành, đội ngũ chịu trách nhiệm hạ tầng và lưu trữ; ở nhánh Cloud, tổ chức vẫn phải cấu hình instrumentation, collector, thông tin xác thực và đường truyền để gửi dữ liệu. Grafana Cloud cũng có thể kết nối data source nằm ngoài dịch vụ Cloud; không phải mọi nguồn dữ liệu đều buộc chuyển lên Cloud.

## 3. Bảng so sánh nhanh

| Tiêu chí | Grafana OSS | Grafana Enterprise (đã có license) | Grafana Cloud |
|---|---|---|---|
| Hình thức | Phần mềm nguồn mở, tự triển khai | Phần mềm tự triển khai, mở rộng bằng giấy phép thương mại | Dịch vụ được quản lý (SaaS); có các gói Free, Pro, Enterprise của **dịch vụ Cloud** |
| Ai vận hành giao diện Grafana? | Nhóm sử dụng | Nhóm sử dụng | Grafana Labs vận hành dịch vụ; khách hàng quản trị cấu hình và quyền trong phạm vi gói |
| Dashboards, panels, Explore, variables, transformations | Có | Có | Có |
| Prometheus / Loki / Tempo data sources | Có; tự cấu hình kết nối | Có; tự cấu hình kết nối | Có; có các nguồn managed tương ứng được tích hợp/cấu hình sẵn |
| Nơi lưu telemetry | Backend do bạn tự vận hành hoặc dịch vụ bên ngoài | Backend do bạn tự vận hành hoặc dịch vụ bên ngoài | Có lựa chọn lưu telemetry trong dịch vụ managed của Cloud; cũng hỗ trợ nguồn ngoài |
| Alerting và dashboard provisioning cơ bản | Có | Có | Có, nhưng cách tự động hóa/quota phụ thuộc dịch vụ và gói |
| Quyền Viewer / Editor / Admin, quyền folder/dashboard | Có | Có | Có |
| RBAC chi tiết, quyền truy vấn theo data source | Không có tập tính năng Enterprise tương ứng | Có | Có theo khả năng và điều kiện của gói/dịch vụ |
| SAML, đồng bộ đội nhóm với identity provider | Không có các mở rộng Enterprise tương ứng | Có | Có theo khả năng và điều kiện của gói/dịch vụ |
| Audit, báo cáo PDF theo lịch, premium data source plugins | Không thuộc tập tính năng OSS | Có các tính năng tương ứng theo giấy phép | Nhiều tính năng Enterprise có trên Cloud; phải xác minh khả dụng và giới hạn theo gói |
| Nâng cấp, sao lưu, HA, scaling Grafana | Khách hàng đảm nhiệm | Khách hàng đảm nhiệm | Nhà cung cấp đảm nhiệm phần dịch vụ được quản lý; khách hàng vẫn quản trị dữ liệu, quyền và cấu hình |
| Hỗ trợ | Cộng đồng hoặc hợp đồng bên thứ ba | Hỗ trợ chính thức theo hợp đồng | Hỗ trợ và SLA tùy gói |
| Chi phí chính | Hạ tầng, lưu trữ, nhân lực vận hành và các dịch vụ liên quan | OSS cost + license/hợp đồng Enterprise + vận hành | Dung lượng ingest, lưu trữ/retention, mức sử dụng, người dùng và điều khoản gói tùy sản phẩm |

**Cách đọc bảng:** “Có” nghĩa là phiên bản cung cấp *năng lực* đó, không khẳng định tính năng đã được bật hoặc cấp quyền cho tài khoản cụ thể. Các gói Cloud, định mức, chính sách retention và danh sách tính năng thay đổi theo thời gian; hãy kiểm tra trang giá và tài liệu tính năng trước khi lập dự toán hay cam kết thiết kế.

## 4. Grafana OSS: toàn quyền triển khai lõi nguồn mở

Grafana OSS (*Open Source Software*) phù hợp khi tổ chức cần phần mềm trực quan hóa linh hoạt, có khả năng tự vận hành và muốn kiểm soát vị trí triển khai. Phần lõi Grafana OSS được phân phối theo **AGPLv3**; khi sử dụng hoặc chỉnh sửa phần mềm, cần tuân thủ điều khoản giấy phép liên quan.

### 4.1. Có thể làm được gì?

- Tạo **dashboard** và nhiều kiểu **panel** như time series, stat, table, logs; dùng **variables** để chọn môi trường, namespace, service và **transformations** để biến đổi kết quả truy vấn trước khi hiển thị.
- Dùng **Explore** để kiểm tra dữ liệu từng bước, truy vấn PromQL, LogQL hoặc TraceQL khi data source hỗ trợ; xây dựng liên kết dashboard và kết nối giữa tín hiệu khi được cấu hình đúng.
- Cấu hình **Grafana Alerting** và các kênh nhận cảnh báo được hỗ trợ; quản lý người dùng, team, tổ chức, vai trò cơ bản và quyền trên dashboard/folder.
- Kết nối nhiều data sources mã nguồn mở và plugin cộng đồng tương thích; quản lý một phần cấu hình bằng YAML, dashboard JSON, API hoặc công cụ Infrastructure as Code.

Ví dụ, một cụm Kubernetes nội bộ có Prometheus thu thập request rate, Loki chứa log ứng dụng và Tempo chứa trace. Grafana OSS đủ khả năng tạo dashboard hiển thị độ trễ p95, tỉ lệ lỗi, truy vấn log và mở trace điều tra nếu hạ tầng đã cung cấp dữ liệu và các liên kết được cấu hình.

### 4.2. Phần nào vẫn phải tự làm?

Đội vận hành phải lo triển khai, cập nhật phiên bản, TLS, bảo mật, secrets, khả dụng cao, sao lưu cấu hình/database của Grafana, thiết lập giám sát cho chính Grafana và khả năng truy cập các data source. Nếu tự triển khai cả Prometheus, Loki, Tempo thì còn phải vận hành các backend này, tính tài nguyên lưu trữ, retention và mở rộng truy vấn.

**Giới hạn về quyền:** vai trò cơ bản **Viewer, Editor, Admin** và quyền folder/dashboard là hữu ích, nhưng **không tương đương** với RBAC chi tiết hay giới hạn quyền truy vấn tại data source của Enterprise. Trong cùng một organization, người dùng có quyền truy cập Grafana thường có thể truy vấn các data source mà organization đã cấu hình nếu backend không áp đặt giới hạn độc lập. **Ẩn dashboard không phải là cơ chế bảo vệ dữ liệu tại nguồn.** Với hệ thống nhiều tenant hoặc dữ liệu nhạy cảm, cần kiểm soát ở backend, tách organization/instance hoặc chọn cơ chế phân quyền mạnh hơn.

### 4.3. Khi nào nên chọn OSS?

Nên cân nhắc OSS cho môi trường học tập, lab, nhóm kỹ thuật nhỏ, hệ thống nội bộ có đội hạ tầng tự vận hành, hoặc trường hợp giới hạn truy cập có thể đáp ứng bằng kiến trúc backend hiện có. OSS **không đồng nghĩa chi phí bằng 0**: thời gian của kỹ sư, máy chủ, cơ sở dữ liệu, log storage và công tác bảo trì vẫn là chi phí thực tế.

## 5. Grafana Enterprise: bổ sung quản trị và hỗ trợ, vẫn tự vận hành

Grafana Enterprise **kế thừa các khả năng lõi** của OSS. Khác biệt quan trọng nhất là tập tính năng phục vụ quản trị doanh nghiệp và hợp đồng hỗ trợ, **không phải** một kiểu dashboard hay ngôn ngữ truy vấn mới. Enterprise vẫn có thể kết nối Prometheus, Loki, Tempo và nhiều nguồn tương thích như OSS.

### 5.1. Những tính năng Enterprise tiêu biểu

| Nhóm năng lực | Giá trị thực tế |
|---|---|
| **RBAC chi tiết** | Gán quyền hành động/phạm vi cho user, team, service account; tạo vai trò tùy chỉnh, ví dụ được sửa dashboard của một nhóm nhưng không được quản lý data source |
| **Data source permissions** | Giới hạn ai có quyền `query`, `edit`, `admin` trên từng data source; giảm rủi ro truy cập ngoài nhiệm vụ |
| **SAML, team sync, LDAP mở rộng** | Tích hợp hệ thống danh tính và đồng bộ nhóm để vòng đời quyền truy cập theo cơ cấu tổ chức |
| **Audit logs** | Ghi nhận những thay đổi và hoạt động quản trị để phục vụ điều tra, quản trị và yêu cầu tuân thủ |
| **Reporting / PDF** | Xuất dashboard dưới dạng PDF, lập lịch gửi báo cáo tới đối tượng phù hợp |
| **Enterprise data source plugins** | Kết nối các nguồn thương mại được hỗ trợ bằng plugin premium, ví dụ một số hệ thống doanh nghiệp không thuộc plugin OSS |
| **Query caching, usage insights** | Giảm truy vấn lặp với data source được hỗ trợ; phân tích mức độ sử dụng dashboard |
| **Hỗ trợ thương mại** | Có kênh hỗ trợ, đào tạo và điều khoản hỗ trợ theo hợp đồng |

Danh sách chính xác thay đổi theo phiên bản, license và từng plugin. Tính năng như **query caching** không đảm bảo mọi loại data source đều được cache giống nhau; cần kiểm tra phạm vi hỗ trợ trước khi triển khai.

### 5.2. Tình huống phân quyền điển hình

Giả sử ba đội `payments`, `checkout`, `platform` sử dụng một Grafana. Đội `payments` cần xem dashboard thanh toán, nhưng không được truy vấn logs chứa dữ liệu từ hệ thống riêng của `platform`.

- **OSS:** có thể phân quyền folder/dashboard và thực thi giới hạn truy cập tại Loki/nguồn dữ liệu, hoặc phân tách nguồn và instance/organization. Chỉ đặt quyền xem folder không đủ ngăn mọi truy vấn ngoài dashboard.
- **Enterprise:** ngoài quyền folder, quản trị viên có thể đặt **data source permissions** và dùng **RBAC** để phân vai trò vận hành chính xác hơn.
- **Lưu ý cho cả hai:** quyền ở Grafana **không thay thế** cơ chế bảo vệ tenant, nhãn dữ liệu, bí mật kết nối và kiểm soát truy cập trực tiếp đến backend. Nếu một data source chung chứa dữ liệu của nhiều tenant, chỉ phân quyền theo *data source* chưa chắc đã cách ly được các tenant **bên trong** data source đó.

### 5.3. Giấy phép và trách nhiệm vận hành

Có thể tải bản Enterprise, chạy các khả năng lõi miễn phí, rồi kích hoạt license thương mại khi cần tính năng nâng cao. Để chạy Enterprise trả phí, cần bản dựng Enterprise và license hợp lệ; kiểm tra hoạt động thực tế của RBAC/reporting/plugins sau khi kích hoạt. License hết hạn có thể ảnh hưởng đến các tính năng premium, nên phải có quy trình theo dõi gia hạn.

Enterprise **không chuyển trách nhiệm vận hành hạ tầng** sang Grafana Labs: đội nội bộ vẫn quản lý máy chủ/container, database cấu hình, upgrade, HA, backup, khả năng truy cập data source và mọi thành phần observability tự triển khai. Đây là lựa chọn hợp lý khi có yêu cầu governance/hỗ trợ cao nhưng vẫn cần lưu và vận hành nền tảng trong môi trường tự quản lý.

## 6. Grafana Cloud: nền tảng observability được quản lý

Grafana Cloud cung cấp giao diện Grafana và hệ thống dịch vụ thu nhận, lưu, truy vấn dữ liệu quan sát. Thay vì tự triển khai toàn bộ stack, tổ chức có thể gửi telemetry tới các dịch vụ được Grafana Labs vận hành. Nền tảng sử dụng các công nghệ và giao thức quen thuộc: **PromQL** cho metrics kiểu Prometheus, **LogQL** cho Loki, **TraceQL** cho Tempo, **OpenTelemetry/OTLP** và nhiều phương thức tích hợp khác.

### 6.1. Trách nhiệm nào chuyển sang nhà cung cấp?

Grafana Labs đảm nhiệm vận hành, nâng cấp và mở rộng những **thành phần Cloud được quản lý**. Người dùng vẫn phải làm các việc sau:

- Cài instrumentation/exporters hoặc collector như **Grafana Alloy**, cấu hình gửi dữ liệu bằng `remote_write`, OTLP hay pipeline tương ứng.
- Quản trị API token, chính sách quyền, nhóm người dùng, mạng truy cập, nguồn dữ liệu bên ngoài và chất lượng telemetry.
- Kiểm soát cardinality, lượng logs/traces được gửi, nhãn chứa thông tin nhạy cảm, sampling, retention và mức tiêu thụ tài nguyên tính phí.
- Thiết kế dashboard, alerting, SLO/các quy trình xử lý sự cố phù hợp với hoạt động của tổ chức.

Một lỗi thường gặp là tạo tài khoản Cloud rồi kỳ vọng dashboard sẽ xuất hiện dữ liệu của ứng dụng **mà không cần instrumentation hoặc cấu hình đường gửi**. Cloud chỉ truy vấn được dữ liệu đã được gửi, kết nối và cấp quyền thành công.

### 6.2. Phân biệt “Grafana Enterprise” và “Grafana Cloud Enterprise”

**Grafana Enterprise** là phiên bản phần mềm thương mại, thường tự cài đặt và vận hành. **Grafana Cloud Enterprise** là **một gói thương mại của dịch vụ được quản lý**, có điều khoản và phạm vi triển khai/hỗ trợ riêng. Hai tên này không thể thay thế cho nhau; mua một gói Cloud không mặc nhiên cấp giấy phép để chạy Enterprise tự quản lý trong mọi môi trường, và ngược lại. Cần đọc rõ hợp đồng và phạm vi quyền sử dụng.

Cloud thường có các gói **Free, Pro và Enterprise** với hạn mức, thời gian lưu dữ liệu, hỗ trợ và chi phí khác nhau. Gói Free phù hợp làm quen hoặc thử nghiệm; Pro phù hợp mô hình self-service, tính phí theo mức dùng; Cloud Enterprise dành cho nhu cầu hợp đồng, quản trị hoặc triển khai lớn hơn. **Không ghi cứng mức GB, số người dùng, retention hay giá tiền** vào kiến trúc dài hạn vì các thông số này thay đổi; xem [bảng giá chính thức](https://grafana.com/pricing/) tại thời điểm ra quyết định.

### 6.3. Phạm vi dữ liệu và kết nối hybrid

Cloud **không bắt buộc** thay thế tất cả data source hiện hữu. Ví dụ, bạn có thể dùng giao diện Grafana Cloud để kết nối một Prometheus hoặc database riêng nếu đáp ứng mạng và xác thực; hoặc dùng OSS/Enterprise tự quản lý để truy vấn một backend được cung cấp từ Cloud khi dịch vụ và quyền truy cập cho phép.

Trước khi đưa logs/traces lên dịch vụ managed, cần xét nơi lưu dữ liệu, yêu cầu phân vùng khu vực, khả năng kết nối private, bảo vệ PII/secrets và chi phí truyền dữ liệu. Việc mua Cloud không tự động bảo đảm mọi yêu cầu chủ quyền dữ liệu hay tuân thủ: phải kiểm tra khu vực, điều khoản và tính năng cụ thể trong hợp đồng.

## 7. Cùng một nghiệp vụ điều tra sự cố trên cả ba lựa chọn

Một dịch vụ `checkout` có tỉ lệ HTTP 5xx tăng. Đội trực vận hành muốn từ dashboard đi tới log lỗi rồi xem trace của request bị ảnh hưởng.

### Bước 1: Metric phát hiện vấn đề

Panel trong dashboard dùng một truy vấn PromQL minh họa:

```promql
sum(rate(http_requests_total{job="checkout",code=~"5.."}[5m]))
/
sum(rate(http_requests_total{job="checkout"}[5m]))
```

Truy vấn trả về **tỉ lệ** lỗi (0–1), có thể hiển thị dưới dạng phần trăm bằng cấu hình panel. `http_requests_total`, `job`, `code` là tên giả định: phải thay bằng metric/label thực tế. Với cửa sổ ít request hoặc mẫu số bằng 0, cần xử lý dữ liệu thiếu/mẫu số 0 để tránh diễn giải sai. Dùng variable như `$environment` hoặc `$service` giúp một dashboard phục vụ nhiều nhóm, nhưng các variable chỉ là lựa chọn truy vấn, **không phải** cơ chế kiểm soát quyền.

### Bước 2: Mở log từ Loki

Trong **Explore**, chọn data source Loki và thử LogQL, ví dụ:

```logql
{service_name="checkout"} |= "ERROR"
```

Có thể lọc theo khoảng thời gian, namespace hoặc pod nếu các nhãn đã tồn tại. Label `service_name` và chuỗi `ERROR` cần khớp cách ứng dụng ghi logs. Nếu log có `trace_id`, cấu hình **derived fields** hoặc **correlations** để người điều tra nhấp từ một log line sang trace liên quan.

### Bước 3: Theo dấu request trong Tempo

Từ `trace_id`, mở trace trong Tempo; kiểm tra span bị lỗi, độ trễ giữa các dịch vụ và ngữ cảnh request. Có thể dùng TraceQL để tìm trace theo điều kiện khi nguồn Tempo hỗ trợ. Để điều hướng metric → trace hoặc log → trace hoạt động, cần cấu hình đúng **data links/correlations, exemplars hoặc trace-to-logs**, bảo đảm ứng dụng truyền và ghi cùng trace context. **Có ba data source cùng hiện diện không tự động tạo ra liên kết giữa chúng.**

### Bước 4: So sánh trải nghiệm và quyền quản trị

| Công việc | OSS | Enterprise | Cloud |
|---|---|---|---|
| Mở dashboard, đổi variable, truy vấn Explore | Thực hiện được với data source và quyền phù hợp | Tương tự | Tương tự |
| Hiển thị metrics/logs/traces và điều hướng liên tín hiệu | Phụ thuộc dữ liệu, plugin, cấu hình liên kết | Tương tự; có thêm tính năng quản trị thương mại | Tương tự; nguồn managed/tích hợp có thể giảm phần cấu hình backend |
| Chỉ cho đội checkout truy vấn Loki `checkout` | Cần kiểm soát ở backend hoặc kiến trúc tách nguồn/tenant | Có data source permissions; vẫn cần cách ly trong cùng backend khi cần | Có tính năng quyền theo điều kiện dịch vụ/gói; vẫn cần kiểm soát tenant và dữ liệu |
| Ai xử lý sự cố downtime của hạ tầng Grafana? | Đội tự vận hành | Đội tự vận hành, có hỗ trợ hợp đồng | Nhà cung cấp xử lý phần managed theo cam kết; đội sử dụng xử lý pipeline/data source của mình |

Ba lựa chọn có **cách điều tra dữ liệu tương đồng**. Giá trị thương mại chủ yếu nằm ở *quản trị, hỗ trợ và/hoặc vận hành được quản lý*, không nằm ở việc PromQL hay dashboard hoạt động theo ba cơ chế khác nhau.

## 8. Provisioning và tự động hóa theo mô hình triển khai

Khi dashboard và data source cần nhất quán giữa môi trường dev, staging, production, nên quản lý bằng mã và quy trình review.

### 8.1. OSS/Enterprise tự vận hành: ví dụ provisioning data source

Một file YAML đặt trong thư mục provisioning data sources của **Grafana server** có thể khai báo Prometheus, Loki và Tempo như sau:

```yaml
apiVersion: 1

datasources:
  - name: Prometheus
    uid: prometheus-main
    type: prometheus
    access: proxy
    url: http://prometheus:9090
    isDefault: true

  - name: Loki
    uid: loki-main
    type: loki
    access: proxy
    url: http://loki:3100

  - name: Tempo
    uid: tempo-main
    type: tempo
    access: proxy
    url: http://tempo:3200
```

Ví dụ giả định các service tương ứng có thể phân giải tên qua mạng nội bộ container/cluster; đây **không phải** URL mặc định dùng cho mọi môi trường. Với Docker, `localhost` trong Grafana container là chính container đó. Sau khi mount vào đúng đường dẫn provisioning và khởi động Grafana, cần kiểm tra **Save & test** hoặc gọi API/Explore để xác nhận truy vấn thành công. Nếu dùng authentication, lưu secrets qua secret manager hoặc biến môi trường an toàn; không commit password/token vào Git.

Dashboard cũng có thể được provision từ JSON thông qua cấu hình provider, ví dụ:

```yaml
apiVersion: 1

providers:
  - name: operations
    orgId: 1
    folder: Operations
    type: file
    options:
      path: /var/lib/grafana/dashboards
```

Với nhiều instance, cần đảm bảo cùng phiên bản cấu hình và cơ chế cập nhật nhất quán. Provisioning file là một phương thức phổ biến; API, Terraform và tính năng as-code khác có thể được chọn tùy triển khai và phiên bản.

### 8.2. Grafana Cloud: quản lý bằng API/Terraform và cấu hình dịch vụ

Trong Cloud, bạn không có quyền tự ý mount YAML vào filesystem của Grafana do nhà cung cấp vận hành như ví dụ tự triển khai. Thay vào đó, quản trị viên thường dùng giao diện Cloud, **Grafana HTTP API**, **Terraform provider** hoặc cách quản lý as-code được nền tảng hỗ trợ để tạo data source, dashboard, alerting và quyền tương ứng. Pipeline thu thập telemetry (Grafana Alloy/OTLP/Prometheus remote_write) vẫn được quản lý độc lập, thường ở hạ tầng phía khách hàng.

**Nguyên tắc chung:** mã hóa và version-control dashboard/data source/alert rule, tách thông tin bí mật khỏi cấu hình Git, kiểm tra quyền tối thiểu của service account, và xác nhận dữ liệu trên Explore trước khi coi dashboard là chính xác.

## 9. Chọn phiên bản dựa trên yêu cầu thực tế

### 9.1. Cây quyết định ngắn

```mermaid
flowchart TD
    A[Muốn Grafana mà không tự vận hành nền tảng?] -->|Có| B[Đánh giá Grafana Cloud]
    A -->|Không| C{Cần RBAC chi tiết, SAML/team sync,<br/>premium plugins, audit hay hỗ trợ thương mại?}
    C -->|Có| D[Đánh giá Grafana Enterprise + license]
    C -->|Không| E[Đánh giá Grafana OSS]
    B --> F[Kiểm tra data residency, mạng,<br/>retention, giá và hạn mức gói]
    D --> G[Kiểm tra license, hợp đồng,<br/>capacity và nguồn dữ liệu]
    E --> H[Kiểm tra năng lực vận hành,<br/>tách tenant và bảo vệ backend]
```

Đây là điểm xuất phát, không phải quy tắc tuyệt đối. Ví dụ, tổ chức có yêu cầu đặt dữ liệu on-premises cao nhưng không có nhóm vận hành mạnh cần nghiên cứu kỹ kiến trúc và khả năng triển khai/hợp đồng trước khi quyết định. Cũng có thể kết hợp nhiều giải pháp theo môi trường hoặc dự án.

### 9.2. Bốn tình huống tham khảo

| Bối cảnh | Phương án khởi đầu đáng đánh giá | Lý do và điều cần xác minh |
|---|---|---|
| Lab, đồ án, dev/test có Prometheus và Loki nội bộ | **OSS** | Đủ dashboard, Explore và alerting cơ bản; không cần hợp đồng thương mại, vẫn cần vận hành và dọn dữ liệu |
| Doanh nghiệp tự quản lý hạ tầng, nhiều đội, muốn SAML/RBAC, audit, PDF reports | **Enterprise** | Governance và hỗ trợ bổ sung; phải tính license, cơ sở dữ liệu, HA, backup, nâng cấp |
| Startup muốn bắt đầu quan sát ứng dụng nhanh, không có đội vận hành backend riêng | **Cloud Free/Pro** | Giảm gánh vận hành dịch vụ; đo ingest, retention, cardinality và chi phí khi tải tăng |
| Tổ chức nhiều nhóm và môi trường, cần hỗ trợ/chính sách Cloud theo hợp đồng | **Cloud Enterprise** | Đánh giá tính năng, địa điểm lưu dữ liệu, bảo mật, SLA và phạm vi hợp đồng cụ thể |

### 9.3. Checklist trước khi quyết định

1. **Dữ liệu:** metrics/logs/traces nằm ở đâu? Nguồn nào cần giữ nguyên? Khối lượng ingest, tốc độ tăng, retention và yêu cầu lưu vùng địa lý là bao nhiêu?
2. **Kết nối:** collector có thể gửi dữ liệu qua mạng nào? Có yêu cầu private networking, firewall, proxy, egress hoặc hạn chế OTLP/remote_write không?
3. **Phân quyền:** Viewer/Editor/Admin và folder permissions đã đủ chưa? Có cần giới hạn query data source, tách tenant, SSO, audit hoặc nguyên tắc least privilege không?
4. **Vận hành:** ai trực on-call cho Grafana/backend? Kế hoạch HA, backup, upgrade, khôi phục sau thảm họa và giám sát pipeline là gì?
5. **Chi phí:** so sánh tổng chi phí hạ tầng + nhân sự + license với dịch vụ Cloud + ingest/retention/queries + truyền dữ liệu; mô phỏng cả mức tăng tải.
6. **Khả năng thay đổi:** cách version-control dashboards, data source cấu hình, alert rules và di chuyển cấu hình giữa các môi trường có rõ ràng không?

## 10. Các hiểu lầm thường gặp

| Hiểu lầm | Diễn giải đúng |
|---|---|
| “Grafana OSS chỉ vẽ biểu đồ đơn giản.” | OSS vẫn có dashboard, nhiều loại panel, Explore, variables, transformations, alerting, plugin/data source và liên kết dữ liệu theo khả năng cấu hình. |
| “Cài bản Enterprise là đã có RBAC trả phí.” | Binary Enterprise có thể dùng miễn phí cho lõi; muốn dùng tính năng Enterprise phải có license phù hợp. |
| “Cloud chỉ là nơi host giao diện Grafana.” | Cloud còn có dịch vụ quan sát managed cho metrics, logs, traces và các sản phẩm liên quan. |
| “Cloud luôn đắt hơn OSS vì OSS miễn phí.” | OSS có chi phí máy chủ, lưu trữ, kỹ sư và xử lý sự cố; Cloud có chi phí theo gói/mức dùng. Phải so **tổng chi phí** trên nhu cầu thực. |
| “Giới hạn quyền trên dashboard thì không thể đọc dữ liệu nhạy cảm.” | Quyền dashboard và quyền truy vấn data source/backend là hai lớp khác nhau; cần phân quyền tại nguồn và tenant khi cần. |
| “Có Loki và Tempo là click log mở trace ngay.” | Phải ghi trace context vào telemetry, cấu hình derived fields/correlations và bảo đảm kết nối, quyền truy vấn tương ứng. |
| “Cloud đồng nghĩa dữ liệu luôn nằm ngoài hệ thống của tôi.” | Cloud có dịch vụ managed, nhưng cũng kết nối nguồn ngoài; đường đi và nơi lưu thực tế phụ thuộc kiến trúc triển khai. |

## 11. Tự kiểm tra sau bài học

**Tình huống A:** Ba kỹ sư dùng Prometheus và Loki đã có sẵn, tạo dashboard CPU/request rate và điều tra log trong một lab nội bộ. Không yêu cầu SAML, audit hay báo cáo PDF. **Bạn chọn khởi đầu ở đâu?**

**Gợi ý:** OSS đáp ứng phần lớn chức năng cần thiết; nên kiểm tra thêm quyền người dùng và năng lực vận hành.

**Tình huống B:** Một công ty tài chính chạy tất cả backend trong mạng riêng. Họ yêu cầu đồng bộ team với IdP, vai trò RBAC chi tiết, hạn chế truy vấn trên từng data source và có đội vận hành sẵn. **Yếu tố nào làm thay đổi lựa chọn?**

**Gợi ý:** Các yêu cầu quản trị làm Enterprise có license trở thành lựa chọn cần đánh giá; vẫn phải kiểm soát tenant và quyền ở nguồn dữ liệu.

**Tình huống C:** Nhóm sản phẩm cần metrics/logs/traces nhanh nhưng không muốn tự quản lý backend, trong khi lượng telemetry dao động lớn theo chiến dịch. **Phương án nào phù hợp và cần theo dõi gì?**

**Gợi ý:** Cloud là ứng viên; phải kiểm tra giới hạn gói, retention, ingest, cardinality, sampling, vùng dữ liệu và dự báo chi phí.

**Tình huống D:** Một đội dùng Grafana OSS và cấp quyền Viewer chỉ cho folder dashboard `checkout`. Họ tin rằng người dùng không thể truy vấn data source chứa logs của các đội khác. **Nhận định này có an toàn không?**

**Gợi ý:** Không. Folder permissions không tự hạn chế mọi truy vấn tới data source; cần kiểm tra quyền ở Grafana, backend và kiến trúc phân tách tenant.

## 12. Tài liệu đối chiếu chính thức

- [Grafana Enterprise: tính năng và phạm vi hỗ trợ](https://grafana.com/docs/grafana/latest/introduction/grafana-enterprise/).
- [Grafana Enterprise license: kích hoạt và điều kiện sử dụng](https://grafana.com/docs/grafana/latest/administration/enterprise-licensing/).
- [Grafana RBAC: Enterprise và Cloud](https://grafana.com/docs/grafana/latest/administration/roles-and-permissions/access-control/).
- [Data source management: quyền query/edit/admin](https://grafana.com/docs/grafana/latest/administration/data-source-management/).
- [Grafana Cloud: giới thiệu nền tảng managed](https://grafana.com/docs/grafana-cloud/learn-and-build/get-started/learn/).
- [Grafana provisioning: data sources và dashboards](https://grafana.com/docs/grafana/latest/administration/provisioning/).
- [Grafana data sources: Prometheus, Loki, Tempo và nguồn ngoài](https://grafana.com/docs/grafana/latest/datasources/).
- [Grafana Cloud pricing: gói và giới hạn hiện hành](https://grafana.com/pricing/).

**Kết luận bài học:** Cùng một kỹ năng sử dụng dashboard, Explore và liên kết metrics–logs–traces có thể áp dụng trên cả ba lựa chọn. Hãy chọn **OSS** khi cần lõi nguồn mở và chủ động vận hành; **Enterprise** khi cần tính năng quản trị/hỗ trợ thương mại trong môi trường tự vận hành; **Cloud** khi muốn nền tảng quan sát được quản lý. Luôn kiểm tra khả năng cấp quyền tại data source/backend và tổng chi phí thực tế trước khi chốt kiến trúc.
