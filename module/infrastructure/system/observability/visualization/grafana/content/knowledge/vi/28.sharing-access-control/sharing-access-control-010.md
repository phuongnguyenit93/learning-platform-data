# Kiểm tra dữ liệu, liên kết và thông tin nhạy cảm trước khi chia sẻ

## 1. Mục tiêu bài học

Trong chương **Chia sẻ và phân quyền** của module **OBSERVABILITY_VISUALIZATION_GRAFANA**, Grafana giúp nhóm vận hành thiết kế dashboard để truy vấn, trực quan hóa và liên kết **metrics**, **logs** và **traces** từ Prometheus, Loki, Tempo hoặc nguồn tương thích. Một dashboard có thể rất hữu ích cho điều tra sự cố nhưng cũng có thể vô tình công khai service nội bộ, dữ liệu khách hàng, trace attributes, URL truy vấn hoặc một môi trường mà người nhận không được phép xem.

Chia sẻ dashboard không đơn giản là sao chép URL. Người chia sẻ phải xác minh **ai sẽ nhận, họ được phép xem gì, hình thức chia sẻ giữ lại dữ liệu nào, liên kết dẫn tới đâu và bản sao dữ liệu tồn tại bao lâu**. Những kiểm tra này phải thực hiện **trước** khi gửi link, snapshot, ảnh, CSV, JSON hay báo cáo.

Sau bài học, người học có thể:

1. Phân biệt **internal link**, externally shared dashboard, snapshot, embed và các định dạng export.
2. Xác định mức phân loại dữ liệu của panel, biến, annotations, logs, traces và nội dung xuất ra.
3. Kiểm tra truy vấn Prometheus/Loki/Tempo để tránh lẫn environment, tenant hoặc thông tin nhận dạng.
4. Phát hiện thông tin nhạy cảm trong labels, log lines, span attributes, exemplars, text panels và links.
5. Rà soát URL, time range, variables, dashboard/panel UID, data links và đích mở Explore.
6. Giải thích tại sao **quyền xem dashboard** khác với **quyền truy vấn data source/backend**.
7. Đánh giá rủi ro của chế độ chia sẻ công khai, snapshots và bản sao tĩnh PDF/PNG/CSV/JSON.
8. Thử nghiệm với tài khoản Viewer và người không có quyền, không dùng quyền Admin làm bằng chứng thay thế.
9. Lập biên bản kiểm duyệt, quy trình phê duyệt, giới hạn thời gian và phương án thu hồi chia sẻ.
10. Hoàn thành lab và checklist nghiệm thu cho các tình huống chia sẻ nội bộ và chia sẻ ra ngoài.

> **Lưu ý về phiên bản:** tính năng và nhãn trong Grafana OSS, Enterprise và Cloud không hoàn toàn giống nhau. Chia sẻ ra ngoài, reporting, panel embedding và data source permissions có các điều kiện hỗ trợ khác nhau. Hãy kiểm tra phiên bản/edition và chính sách tổ chức trước khi áp dụng. Các URL, tenants, service và dữ liệu trong bài chỉ là ví dụ giả lập; không dùng secrets hoặc dữ liệu khách hàng thật trong lab.

## 2. Tư duy an toàn: chia sẻ một phạm vi dữ liệu, không chỉ một giao diện

Khi gửi một dashboard, người gửi thường chú ý biểu đồ chính. Nhưng người nhận còn có thể thấy **legend**, **hover tooltip**, **table rows**, **annotations**, **variable options**, **panel descriptions**, **đường dẫn**, hoặc file đã được xuất.

### 2.1. Những câu hỏi kiểm duyệt nền tảng

1. **Ai nhận?** Đồng đội cùng organization, người của team khác, nhà thầu, khách hàng hay người ngoài Internet?
2. **Được xem gì?** Một service/tenant, toàn cluster, lịch sử một incident hay dữ liệu hoạt động liên tục?
3. **Qua kênh nào?** Internal link có xác thực, externally shared link, snapshot, ảnh, CSV, PDF, JSON hoặc report?
4. **Dữ liệu có thể tiết lộ gì?** Tên khách hàng, địa chỉ IP, route chứa ID, business volume, số lượng giao dịch, kiến trúc nội bộ, trace baggage?
5. **Link dẫn tới đâu?** Cùng tenant, cùng environment và time range, hay mở Explore/Tempo/Loki ở nơi khác?
6. **Có thu hồi được không?** Link công khai có thể bị vô hiệu hóa, nhưng bản PDF/screenshot đã tải thì không thể tự thu lại.

### 2.2. Ba lớp kiểm soát khác nhau

| Lớp | Ví dụ | Nó kiểm soát gì? |
|---|---|---|
| **Quyền và ranh giới dữ liệu** | Folder permissions, data source permissions, backend tenant | Ai có thể truy cập, truy vấn dữ liệu nào |
| **Định nghĩa dashboard** | Selectors, variables, transformations, links, annotations | Dashboard hiển thị/truy vấn tập nào |
| **Hình thức phân phối** | Internal link, externally shared link, snapshot, PNG/PDF/CSV | Dữ liệu được chuyển cho ai và tồn tại dưới dạng nào |

Không dùng một lớp để suy ra lớp khác. Ví dụ, filter `service="checkout"` trong panel **không tự bảo đảm** người dùng chỉ được truy vấn service đó từ data source. Ngược lại, folder có permission đúng không giúp giữ bí mật bản screenshot đã gửi công khai.

### 2.3. Lưu đồ quyết định trước khi gửi

~~~mermaid
flowchart TD
    A[Có yêu cầu chia sẻ dashboard] --> B[Xác định người nhận và mục đích]
    B --> C[Phân loại dữ liệu và phạm vi]
    C --> D{Người nhận thuộc tổ chức và có quyền?}
    D -->|Có| E[Kiểm internal link, permissions, variables và links]
    D -->|Không| F[Kiểm chính sách: có cho phép dữ liệu ra ngoài?]
    F -->|Không| G[Dừng: tìm cách chia sẻ bản đã được duyệt]
    F -->|Có| H[Chọn kênh phù hợp, giảm/loại thông tin nhạy cảm]
    E --> I[Test bằng quyền người nhận]
    H --> I
    I --> J{Dữ liệu, liên kết và phạm vi đều đúng?}
    J -->|Không| K[Sửa nguồn, quyền, query hoặc cách chia sẻ]
    K --> I
    J -->|Có| L[Phê duyệt, giới hạn thời gian, ghi log quyết định]
    L --> M[Gửi và theo dõi khả năng thu hồi]
~~~

## 3. So sánh các hình thức chia sẻ Grafana

Không có một hình thức chia sẻ nào phù hợp với mọi trường hợp. Đặc biệt, **“link có quyền”** khác hẳn **“anyone with the link”**.

| Hình thức | Ai xem được? | Dữ liệu có thể lộ | Kiểm tra đặc biệt |
|---|---|---|---|
| **Internal dashboard/panel link** | Người có quyền truy cập Grafana và tài nguyên liên quan | Dữ liệu người đó được phép query; URL có thể chứa labels/variables | Quyền Viewer, data source/backend, query string |
| **Externally shared dashboard — Anyone with the link** | Ai có URL khi chia sẻ đang hoạt động | Kết quả của các queries được cho phép trên dashboard | Phê duyệt công khai, scope, refresh, tải backend, revoke |
| **Externally shared — specific people** | Người nhận đã được mời, nếu feature/edition hỗ trợ | Dữ liệu hiển thị của dashboard cho danh sách được cấp | Điều kiện preview, email/cookie, thu hồi quyền |
| **Snapshot** | Người có link snapshot; có thể là công khai | Dữ liệu metrics và series names đã ghi vào snapshot | Có PII không, nơi lưu, thời hạn, quyền xóa |
| **PDF/PNG/report** | Bất cứ ai nhận được file/hình | Nội dung nhìn thấy, có thể được lưu/chuyển tiếp | Nơi nhận, watermark/nhãn, retention, redaction |
| **CSV/data export** | Người có file | Có thể gồm giá trị, cột, labels và dữ liệu chi tiết hơn ảnh | Kiểm tra file thực tế, không tin vào giao diện đã ẩn cột |
| **Dashboard JSON export** | Người có JSON | Queries, datasource references, URLs, variables, text/link definitions | Review source, endpoints, metadata và literal values |
| **Panel embed** | Tùy cơ chế auth/anonymous, edition và cấu hình | Panel data hiển thị trong website khác | iframe origin, auth, cookie, CORS/CSP, quyền |

### 3.1. Internal link

Trong Grafana, chọn **Share → Share internally** hoặc thao tác chia sẻ nội bộ tương ứng. Internal link thường cần người nhận có quyền **Viewer** phù hợp; **chỉ có URL không tự tạo quyền**. Tùy phiên bản, menu cho phép **Lock time range** để chuyển relative range sang absolute range, và **Shorten link**.

Link rút gọn vẫn là một đường dẫn có thể bị chuyển tiếp và có thể dẫn đến dữ liệu nhạy cảm khi người nhận có quyền. **Rút gọn không phải biện pháp bảo mật hoặc cơ chế phân quyền**.

### 3.2. Externally shared dashboard

Tính năng này trước đây được gọi là **Public dashboards**. Với tùy chọn **Anyone with the link**, người có URL có thể xem nội dung được chia sẻ mà không cần đăng nhập organization, cho đến khi quyền chia sẻ bị tạm dừng hoặc thu hồi. Dashboard chia sẻ ra ngoài ở chế độ **read-only**; theo tài liệu Grafana, nó chỉ chạy các queries được lưu trong dashboard, không cho phép tùy ý gửi mọi truy vấn qua cơ chế chia sẻ đó.

Điều này **không làm cho nội dung an toàn để công khai**: các queries được lưu vẫn có thể trả dữ liệu mật, lộ quy mô nghiệp vụ hoặc tiêu tốn chi phí backend. Các hạn chế của externally shared dashboard còn có thể làm một số panels không hoạt động giống giao diện nội bộ; cần thử riêng trước khi publish.

### 3.3. Snapshot

Snapshot của Grafana loại bỏ truy vấn và panel links, nhưng vẫn chứa **giá trị và series names đang hiển thị**; người có link có thể xem. Có thể tạo snapshot tại instance hoặc trên dịch vụ snapshot bên ngoài khi được bật. Đừng xem câu “loại bỏ sensitive query details” là bằng chứng rằng toàn bộ dữ liệu đã được ẩn danh.

### 3.4. Export và report

PDF và reporting tùy thuộc edition/tính năng; export ảnh có thể cần image renderer. JSON là **định nghĩa dashboard**, CSV là **dữ liệu truy vấn được xuất**; chúng khác nhau về mức rủi ro. Dù bản export không còn kết nối Grafana, người nhận vẫn có thể mở, lưu hoặc chia sẻ lại nội dung.

### 3.5. Embed không tự phá hay tạo quyền

Panel embed dùng iframe không mặc nhiên làm panel công khai. Trong Grafana OSS/Enterprise, người xem thường phải đăng nhập trừ khi instance cấu hình anonymous access phù hợp; Grafana Cloud không hỗ trợ các khả năng embed/anonymous tương tự theo tài liệu chia sẻ. Đừng bật anonymous access toàn instance chỉ để embed một panel mà chưa được đánh giá rủi ro.

## 4. Lập inventory và phân loại dữ liệu cần bảo vệ

Trước khi bấm Share, hãy liệt kê những thứ **hiển thị trực tiếp hoặc có thể tải/xuất**. Dữ liệu observability không phải lúc nào cũng “chỉ là số kỹ thuật”.

### 4.1. Ví dụ các mức phân loại

| Mức minh họa | Ví dụ | Hình thức chia sẻ |
|---|---|---|
| **Công khai được duyệt** | Tình trạng dịch vụ tổng hợp đã được kiểm duyệt | Có thể cân nhắc external link sau approval |
| **Nội bộ** | Traffic tổng theo vùng, tên service, deployment times | Internal link cho người được phân quyền |
| **Hạn chế** | Per-tenant metrics, customer identifier, order volume, trace ID | Chỉ nhóm có quyền/nhu cầu và thời hạn cụ thể |
| **Bí mật/nghiêm ngặt** | Access tokens, session cookies, mật khẩu, payload PII, thông tin xác thực | Không đưa vào dashboard/share/export; xử lý qua công cụ bảo mật được duyệt |

Đây là **mô hình minh họa**, không thay chính sách phân loại dữ liệu của tổ chức. Một số nơi coi topology, hostnames hay business metrics là thông tin hạn chế.

### 4.2. Những vị trí thường bị bỏ sót

- **Panel title/description:** tên dự án bí mật, tên tenant, customer ID hoặc sự kiện nội bộ.
- **Legend và hover tooltip:** label `customer_id`, `account_id`, `pod`, `instance`, địa chỉ private IP.
- **Bảng (Table):** cột bị ẩn trên UI nhưng vẫn có trong raw query/CSV ở một số cấu hình.
- **Variables:** option list có toàn bộ tenants hoặc service names, mặc dù default chỉ chọn một.
- **Annotations:** nội dung release ticket, tên người thực hiện, đường dẫn đến commit/ticket.
- **Loki log lines:** email, token, authorization header, order number, nội dung request.
- **Tempo spans:** request/response attributes, `http.url`, `user.id`, baggage, exception stack.
- **Exemplars:** trace ID/correlation links dẫn tới dữ liệu chi tiết.
- **Links:** query parameters, Explore state, dashboard UID, URL nội bộ, liên kết sang web bên ngoài.
- **Exports:** JSON queries, CSV fields, PDF/PNG hiển thị và metadata của file.

### 4.3. Data minimization

Chỉ chia sẻ đủ để người nhận giải quyết mục tiêu. Ví dụ với khách hàng cần biết availability theo dịch vụ, có thể chỉ cần **availability tổng hợp và thời gian incident**, không cần danh sách trace IDs, per-customer labels hoặc log lines.

Ưu tiên **một dashboard đã được tạo riêng để chia sẻ** với tập dữ liệu giới hạn, thay vì cố che vài cột trên dashboard vận hành nội bộ vốn được thiết kế cho SRE có quyền rộng.

### 4.4. Redaction không chỉ là che bằng giao diện

Thay màu chữ trùng nền, ẩn legend bằng override hoặc xóa khỏi screenshot **không phải cơ chế kiểm soát truy cập**. Nếu dữ liệu nhạy cảm còn tồn tại trong data source/query response, cần giới hạn từ **nguồn, tenant, query và quyền**. Khi cần gửi file, tạo bản đã qua kiểm duyệt và kiểm tra **chính file xuất ra**.

### 4.5. Danh sách duyệt nội dung

~~~text
Tên dashboard / UID / folder:
Owner:
Mục đích chia sẻ:
Đối tượng nhận:
Data classification:
Nguồn Prometheus / Loki / Tempo:
Tenant/environment được phép:
Panels, legends, tables cần review:
Variables / annotations / text cần review:
Link destinations / exports cần review:
Hình thức chia sẻ được đề nghị:
Người phê duyệt:
Ngày hết hạn / phương án thu hồi:
~~~

## 5. Kiểm tra Prometheus metrics và labels trước khi chia sẻ

Prometheus metrics thường mang labels xác định series. Labels hữu ích cho debug nhưng cũng có thể tiết lộ **tên khách hàng, hệ thống, địa chỉ host hoặc thông tin giao dịch**.

### 5.1. Kiểm tra scope ngay từ truy vấn

Ví dụ dashboard lab chỉ được phép xem checkout tại environment `lab`:

~~~promql
sum by (service) (
  rate(http_requests_total{
    environment="lab",
    service="checkout"
  }[5m])
)
~~~

Nếu bỏ selector `environment="lab"`, kết quả có thể gộp staging và production (nếu data source chứa cả hai). **Tổng hợp** có thể che nguồn gốc dữ liệu; không được suy ra “dashboard này chỉ là lab” từ title.

### 5.2. Kiểm tra labels, không chỉ giá trị

Trong Explore hoặc panel Inspect, kiểm tra label set thật:

~~~promql
count by (environment, service) (
  http_requests_total
)
~~~

Query minh họa này cho biết các combination theo labels trong nguồn hiện tại. Khi data source có nhiều tenants, labels có thể không bao gồm đầy đủ ranh giới truy cập; tenant thường còn nằm ở **backend header/tenant identifier**. Không coi một label filter là cơ chế bảo mật thay cho phân vùng tenant ở backend.

### 5.3. Đừng đưa identifier có độ phân giải cao vào label

Labels kiểu `user_id`, `email`, `session_id`, `order_id` hoặc raw request path chứa ID vừa có rủi ro lộ dữ liệu, vừa làm tăng cardinality Prometheus. Thay bằng route template như `/orders/{orderId}` trong thiết kế instrumentation, dùng dimension được phép, và hạn chế dữ liệu không cần thiết **trước khi ingest**.

### 5.4. Aggregation và denominator

Một panel ghi “2% errors” có thể không cho biết nó tính trên routes nào hay environment nào. Trước khi chia sẻ, kiểm tra:

- Tử số/mẫu số có cùng service, region và environment không?
- Counter rate dùng cửa sổ hợp lý chưa?
- Panel có `All` hoặc multi-value selection không?
- Missing series/No data có bị biểu diễn thành zero không?
- Legend/unit có tiết lộ labels hoặc tạo cách hiểu sai không?

Không gộp dữ liệu của nhiều khách hàng rồi tuyên bố tỷ lệ này thuộc **một khách hàng cụ thể**.

### 5.5. Recording rules và metric có nguồn gốc không rõ

Khi dashboard dùng recording rule, hãy truy tìm định nghĩa rule và label population. Một tên rule trông an toàn không chứng minh rằng nó chỉ gồm dữ liệu công khai. Nếu chưa xác minh được định nghĩa/ownership, coi đó là **chưa đủ điều kiện chia sẻ ra ngoài**.

## 6. Kiểm tra Loki logs: một dòng có thể tiết lộ nhiều hơn biểu đồ

Logs chứa thông tin phục vụ debug nên thường có mức nhạy cảm cao hơn metrics tổng hợp. Một dòng log có thể bao gồm `email`, URL đầy đủ, query string, IP, authorization header, cookie, dữ liệu thanh toán hoặc stack trace chứa giá trị người dùng.

### 6.1. Kiểm tra log stream và nhãn

Ví dụ LogQL ở môi trường lab:

~~~logql
{service_name="checkout", environment="lab"} |= "timeout"
~~~

Trước khi chia sẻ, xác minh:

- `service_name` và `environment` đúng nghĩa; tenant có được kiểm soát ở backend không?
- Kết quả có log lines thuộc service hoặc namespace khác không?
- Có field text hoặc label nhận dạng cá nhân không?
- Có hiện log context/stack trace quá rộng so với nhu cầu người nhận không?
- Retention có khác giữa staging/prod khiến người xem suy luận nhầm không?

### 6.2. Không dùng filter hiển thị như biện pháp ngăn truy cập

Một LogQL query có thể lọc và định dạng nội dung hiển thị:

~~~logql
{service_name="checkout", environment="lab"}
| json
| level="error"
| line_format "level={{.level}} component={{.component}}"
~~~

Đây chỉ là ví dụ định dạng **dữ liệu trả về qua query**, không phải bằng chứng đã xóa trường nhạy cảm khỏi log storage. Nếu data source còn cho phép người dùng gửi truy vấn khác, họ có thể lấy log lines gốc trong phạm vi quyền. Để bảo vệ dữ liệu, phải kết hợp **redaction tại nguồn/ingestion, backend tenant và query authorization**.

### 6.3. Raw logs khác log count

Nếu mục tiêu chỉ là cho thấy số sự kiện lỗi, cân nhắc dùng **LogQL metric query**:

~~~logql
sum(
  count_over_time(
    {service_name="checkout", environment="lab"} |= "timeout" [5m]
  )
)
~~~

Kết quả là **số log entries khớp filter trong 5 phút**, không tự bằng số HTTP requests lỗi. Khi chia sẻ bảng log chi tiết, cần thêm bước duyệt từng dòng/field; khi chỉ chia sẻ số tổng hợp, vẫn phải xem labels và filter.

### 6.4. Dữ liệu do ứng dụng ghi vào log

Tốt nhất **không ghi secrets ngay từ đầu**: kiểm soát serializers, logging middleware, HTTP header sanitization, request body logging và error formatting. Các key như `Authorization`, `Cookie`, `Set-Cookie`, `access_token`, `password` và `api_key` cần cơ chế redaction phù hợp; danh sách cụ thể phụ thuộc schema của ứng dụng.

Đừng cho rằng dữ liệu nhạy cảm chỉ xuất hiện trong field có tên rõ ràng. Một token có thể nằm trong free-text message, raw URL, exception hoặc query parameter.

### 6.5. Kiểm tra khi liên kết từ dashboard sang Logs Explore

Một data link từ metrics có thể truyền service/environment/time range vào Loki Explore. Nếu link lọc không đủ, người xem có thể vô tình mở **toàn bộ stream của namespace**. Cần thử với **Viewer có đúng quyền**, không chỉ nhìn query của tác giả.

## 7. Kiểm tra Tempo traces: spans, attributes và exemplars

Tempo lưu traces gồm nhiều spans, chứa quan hệ gọi giữa services và attributes của request. Trong môi trường được instrument tốt, đó là công cụ điều tra mạnh; trong một bản chia sẻ không phù hợp, đó cũng là nơi lộ nội dung endpoint, identifier hoặc metadata nhạy cảm.

### 7.1. Những trường cần review

| Nơi xuất hiện | Ví dụ minh họa | Rủi ro |
|---|---|---|
| Resource attributes | `service.name`, `deployment.environment`, `host.name` | Topology, tên hệ thống nội bộ |
| Span attributes | `http.route`, `url.full`, `db.statement` | URL chứa ID, câu SQL có giá trị nhạy cảm |
| Exception events | Stack trace, error message | Payload, paths, tokens trong exception |
| Baggage/context | Trường custom propagated | ID cá nhân/tenant lan sang nhiều spans |
| Span links | Trace ID / span ID | Dẫn sang trace chi tiết ngoài phạm vi |
| Search tags | `customer.id`, `session.id` | Identifier có thể được tìm qua query |

Không phải mọi attribute đều nhạy cảm. Cần phân loại theo chính sách thực tế và liệu nó đủ để suy ra danh tính, hoạt động nghiệp vụ hoặc kiến trúc nội bộ không.

### 7.2. TraceQL minh họa với scope rõ

~~~traceql
{
  resource.service.name = "checkout"
  && resource.deployment.environment = "lab"
  && span:kind = server
}
~~~

Tên attributes là minh họa. Nếu instrumentation dùng conventions khác, phải kiểm tra trace thực tế. Việc query có filter environment **không thay thế** quyền tenant trong Tempo backend.

### 7.3. Không suy từ một trace ra toàn bộ traffic

Trace storage thường chịu sampling và retention. Exemplar từ Prometheus có thể trỏ tới một trace **đại diện**; một trace chứa lỗi không chứng minh mọi request gặp lỗi. Khi chia sẻ trace hoặc screenshot span:

1. Xác minh trace thuộc incident và môi trường được phép.
2. Duyệt tất cả spans/attributes có thể mở rộng, không chỉ top-level duration.
3. Ẩn hoặc loại dữ liệu nhạy cảm **ở nguồn/bản sao được duyệt**, không chỉ thu nhỏ ảnh.
4. Ghi rõ caveat sampling, retention và population.
5. Kiểm tra quyền khi mở trace ID trên Tempo/Explore.

### 7.4. Trace-to-logs và trace-to-metrics

Cấu hình liên kết tương quan có thể truyền trace ID, service, span tags sang Loki hoặc Prometheus. Cần xét cả **đích của liên kết**:

- Trace ID có mở đúng Tempo tenant không?
- Query Loki từ trace có mở nhiều log streams hơn phạm vi đã được duyệt không?
- Liên kết sang Prometheus có giữ đúng environment không?
- Có raw attribute hoặc identifier nhạy cảm được nhúng thẳng vào URL không?

Một dashboard metrics “đã lọc sạch” vẫn chưa an toàn để chia sẻ nếu người nhận có thể nhấp sang log/traces chưa được kiểm soát.

## 8. Variables, annotations, panels và transformations

Không chỉ dữ liệu vẽ trên biểu đồ mới cần được kiểm duyệt. Các thành phần giao diện và những phép biến đổi cũng có thể tiết lộ thông tin hoặc thay đổi phạm vi truy vấn.

### 8.1. Dashboard variables

Ví dụ variable `environment` có options `lab`, `staging` và `production`. Một link nội bộ có thể đặt mặc định `lab` nhưng người nhận vẫn thấy dropdown `production` nếu variable query liệt kê cả hai và data source cho phép truy vấn.

Kiểm tra:

1. Options của mỗi variable có đưa ra tenant/service không nên xuất hiện không?
2. Default value có đúng đối tượng nhận không?
3. Multi-value và **All** có tăng phạm vi ngoài mục đích chia sẻ không?
4. Query của variable có dùng đúng data source UID và backend tenant không?
5. Chained variables có thể vượt scope sau khi người xem đổi biến cha không?
6. Text box variable có chèn raw user input vào URL hoặc query không?

### 8.2. PromQL và All

~~~promql
sum by (service) (
  rate(http_requests_total{
    environment=~"$environment",
    service=~"$service"
  }[$__rate_interval])
)
~~~

Regex matcher `=~` phù hợp với nhiều kiểu multi-value/All interpolation trong Grafana; nhưng **không biến lựa chọn All thành ranh giới bảo mật**. Nếu dữ liệu của cả production và lab cùng nằm trong một nguồn mà Viewer được query, họ có thể có khả năng đọc rộng hơn tập đang được chọn trên dashboard.

### 8.3. Annotations và sự kiện vận hành

Annotations có thể chứa thời điểm deploy, release tags, ticket links, tên người thực hiện hoặc mô tả sự cố. Đặc biệt cần review:

- Manual annotations do người dùng tạo.
- Annotation queries lấy từ data source riêng.
- Tag-based annotations có thể kéo sự kiện từ nhiều dashboards.
- Links sang issue tracker hoặc runbook chứa thông tin nhạy cảm.

Một panel chỉ hiển thị “Deployed by …” có thể tiết lộ danh tính người vận hành hoặc tên dự án nội bộ khi xuất ảnh công khai.

### 8.4. Text panel và biến trong mô tả

Text panel có thể chứa URL trực tiếp, Markdown link, HTML tùy chính sách Grafana hoặc mô tả nội bộ. Rà tất cả text và link destinations trước khi chia sẻ. Không nhúng secret vào panel dù nó nằm trong vùng có thể collapse hoặc có điều kiện hiển thị.

### 8.5. Transformations và hidden fields

Grafana transformations, overrides hoặc organize fields có thể ẩn cột trên bảng, nhưng **ẩn ở tầng visualization không phải permission boundary**. Người có quyền thích hợp có thể xem dữ liệu gốc qua Inspect/Explore hoặc xuất dữ liệu tùy tính năng.

Ví dụ nguồn query trả cả `customer_email` và `amount` nhưng bảng chỉ hiện `amount`. Nếu định chia sẻ ra ngoài, phải **bỏ `customer_email` khỏi dữ liệu truy vấn/nguồn được phép**, không chỉ dùng Hide column.

### 8.6. Field mappings và units

Value mapping “No data → Healthy”, đổi đơn vị hoặc dùng reducer `Max` nhưng title ghi “current” có thể khiến người nhận hiểu sai tình trạng sự cố. Kiểm duyệt chất lượng dữ liệu cũng là **kiểm soát rủi ro quyết định sai**.

## 9. Kiểm tra mọi URL trước khi gửi

URL dashboard có thể chứa lựa chọn variables, time range, thông tin điều hướng hoặc giá trị trong query string. Một link tưởng như vô hại có thể tiết lộ bối cảnh hệ thống ngay trong kênh chat, browser history, hệ thống theo dõi click hoặc screenshot.

### 9.1. Cấu trúc URL minh họa

~~~text
https://grafana.example.invalid/d/checkout-health/service-health
  ?orgId=1
  &from=2026-12-08T02:00:00.000Z
  &to=2026-12-08T03:00:00.000Z
  &var-environment=lab
  &var-service=checkout
~~~

Đây là URL minh họa, không phải đường dẫn cần mở. Một URL có thể có `var-<name>` cho dashboard variables và tham số `from`/`to` để chọn thời gian; cách biểu diễn chính xác tùy Grafana/version và trạng thái link.

### 9.2. Checklist link

| Thành phần | Kiểm tra | Rủi ro nếu bỏ sót |
|---|---|---|
| Scheme/host | HTTPS, domain đúng Grafana đích | Gửi nhầm website/instance |
| Dashboard UID | Đúng dashboard, không phải bản test/prod khác | Lộ dữ liệu ngoài mục tiêu |
| Organization | Org/tenant người nhận có quyền | Mở nhầm organization |
| `from`/`to` | Incident đã chọn, timezone được hiểu đúng | Điều tra sai thời điểm |
| `var-environment` | Chỉ phạm vi được duyệt | Staging/prod lẫn nhau |
| `var-service`/`var-cluster` | Không chứa khách hàng/host bí mật | Leak trong URL/chat logs |
| `var-datasource` | Trỏ nguồn đích đúng tenant | Dashboard có số nhưng sai nguồn |
| Query string khác | Không có token, password, raw PII | Secret leak qua link |
| Redirect đích | Không đi tới host ngoài allowlist | Chuyển dữ liệu sang bên thứ ba |
| Short link | Không coi là secret | Có thể bị forward/copy |

### 9.3. Cấm đưa secrets vào URL

Không nhúng `api_key`, `Authorization`, session cookies, query có token, basic auth hoặc raw customer identifiers trong query parameters. URL có thể xuất hiện trong browser history, server/proxy logs hoặc hệ thống xem trước link trong chat.

**Shorten link không làm secret biến mất về mặt rủi ro**: link rút gọn có thể trỏ tới một URL có nội dung hoặc bộ lọc không được phép chia sẻ.

### 9.4. Kiểm tra data links sang nguồn khác

Với một Time series có exemplar hoặc data link:

1. Mở link từ **đúng panel và điểm dữ liệu**.
2. Xác minh link đi tới domain/Grafana org mong muốn.
3. Kiểm tra destination source (Prometheus/Loki/Tempo) và UID.
4. Xác minh environment, service, tenant, time range còn đúng.
5. Xem URL đích có chứa giá trị nhạy cảm từ labels hoặc field values không.
6. Kiểm tra người nhận với đúng quyền có mở được không.
7. Quay lại dashboard để bảo đảm đường điều tra còn logic.

Không chỉ kiểm link từ overview: panel lặp theo variable, rows ẩn, table cells và annotations cũng có thể chứa link riêng.

### 9.5. Link thuộc incident lịch sử

Khi chia sẻ một incident đã kết thúc, dùng tùy chọn **Lock time range** nếu phù hợp để chuyển từ relative time sang absolute time. Nếu gửi `Last 15 minutes` vào ngày hôm sau, người nhận không còn thấy cùng sự kiện.

Nhưng absolute time cũng có thể tiết lộ thời điểm triển khai hoặc sự cố nhạy cảm. Phải xét cả tính đúng đắn và phân loại dữ liệu.

## 10. Kiểm tra permission theo nhiều lớp

Grafana có nhiều phạm vi quyền: organization roles, folders, dashboards, data sources và backend. Không nên dùng một tài khoản Admin mở thành công làm bằng chứng rằng người nhận sẽ truy cập đúng và an toàn.

### 10.1. Folder và dashboard permissions

Theo cơ chế Grafana, **folder permissions** được kế thừa xuống subfolders/resources. Một người có quyền cao ở parent folder thường không thể bị giảm quyền chỉ bằng việc cấu hình subfolder. Khi chia sẻ, kiểm tra các quyền `View`, `Edit`, `Admin` thực tế và nguồn gốc kế thừa của chúng.

Ví dụ:

~~~text
Operations/                    (Team Ops: Edit)
  ├── Production/              (kế thừa Team Ops: Edit)
  │     └── checkout-health
  └── Training/                (kế thừa Team Ops: Edit)
        └── checkout-lab
~~~

Đây là sơ đồ minh họa inheritance, không phải cấu hình thực tế. **Không mong hạ quyền ở Training có thể tự thu hồi quyền đã thừa kế từ Operations**; cần thiết kế lại cấu trúc permission nếu phạm vi cần tách biệt.

### 10.2. Quyền query data source

Trong Grafana Enterprise/Cloud, **data source permissions** có thể giới hạn ai được Query/Edit/Admin nguồn dữ liệu. Theo tài liệu Grafana, mặc định người dùng trong cùng organization có thể query các data sources của organization nếu không có giới hạn bổ sung. Vì vậy:

- Không coi “chỉ có quyền xem dashboard X” là bảo đảm “chỉ có thể query dữ liệu trên X”.
- Cần áp dụng datasource permissions khi edition/tính năng hỗ trợ.
- Dùng backend authorization, tenant isolation và cơ chế bảo vệ dữ liệu theo yêu cầu.
- Không trộn dữ liệu nhiều tenants vào một nguồn mở rộng nếu không có cơ chế kiểm soát truy vấn phù hợp.

### 10.3. Backend/tenant là biên bảo mật thực sự

Prometheus/Mimir, Loki và Tempo có thể có cơ chế xác thực, tenant headers hoặc quyền backend riêng. Một dashboard variable filter `environment="lab"` **không thể thay thế** quy định ai được query production.

Trong hệ thống nhiều tenants, test bắt buộc gồm:

1. Tài khoản thuộc tenant A xem được dữ liệu A cần thiết.
2. Tài khoản A không truy vấn được dữ liệu của tenant B qua cơ chế được phép.
3. Data links không trỏ nhầm sang nguồn đã có quyền rộng của người tạo dashboard.
4. Tài khoản không có quyền nhận thông báo/từ chối đúng, không lộ dữ liệu trong errors.

### 10.4. Chia sẻ nội bộ không cấp quyền mới

Chỉ gửi internal link **không** làm người nhận có quyền. Nếu họ báo Access denied, kiểm tra folder/dashboard role và data source/backend policies. Không cấp quyền Admin để “khắc phục nhanh” khi chỉ cần View hoặc Query vào một nguồn cụ thể.

### 10.5. Kiểm tra trên tài khoản thực

Đừng giả định “Viewer” ở hai teams có cùng quyền vì còn kế thừa folder, data source và tenant. Dùng tài khoản lab đại diện hoặc tài khoản kiểm thử được tổ chức cho phép, với permission set **giống người nhận**. Kiểm tra cả trường hợp **không có quyền** để xác minh hệ thống từ chối thích hợp.

## 11. Khi cần chia sẻ công khai: đánh giá thêm rủi ro và hạn chế

Chỉ bật **Share externally → Anyone with the link** khi chính sách tổ chức cho phép và đã được phê duyệt. Với dữ liệu production, nên bắt đầu từ một dashboard đã được thiết kế và kiểm duyệt cho công khai, thay vì dùng trực tiếp dashboard trực vận hành.

### 11.1. Những điều cần biết về externally shared dashboards

Theo tài liệu Grafana hiện hành:

- Link loại **Anyone with the link** có thể được bất kỳ người nào sở hữu URL mở.
- Bản chia sẻ là **read-only** và chỉ thực thi tập queries đã lưu trong dashboard, không cho tùy tiện chạy mọi query qua bề mặt chia sẻ đó.
- **Variables và queries chứa variables không được hỗ trợ** trong externally shared dashboards theo giới hạn được tài liệu liệt kê.
- Exemplars không được hiển thị trong bản externally shared.
- Có giới hạn đối với **annotations**, frontend data sources, Grafana Live, library panels và một số kiểu data source.
- Việc chia sẻ công khai có thể làm tăng số lượt query và tải lên data sources.

Vì vậy, một dashboard nội bộ dựa trên `$service`, `$environment` hoặc `$datasource` có thể **không chạy đúng khi chia sẻ công khai**, dù bản nội bộ chạy ổn. Không dựa vào variable dropdown để áp giới hạn dữ liệu công khai: hãy tạo bản dashboard riêng với queries có scope **cố định và được phê duyệt**, rồi kiểm tra hành vi thực tế.

### 11.2. Nguy cơ đặc biệt từ annotations

Tài liệu Grafana cảnh báo rằng một số **tag-based annotation queries** có thể trả annotations khớp tag từ **nhiều dashboards trong cùng organization**, không chỉ dashboard đang chia sẻ. Khi công khai, annotations từ dashboards không công khai cũng có thể xuất hiện.

Trước khi bật chia sẻ:

1. Kiểm từng annotation query, tags và data source.
2. Nếu không có nhu cầu bắt buộc, **tắt hiển thị annotations** trong bản công khai.
3. Nếu cần annotations, chỉ dùng nguồn và tập sự kiện được duyệt; thử bằng link người ngoài.
4. Không tin rằng “dashboard X không public” sẽ tự bảo vệ annotation của X khi query theo tag.

### 11.3. Chia sẻ cho người cụ thể

Tùy phiên bản/edition, Grafana Enterprise hoặc Cloud có lựa chọn **Only specific people** qua email; tài liệu tại thời điểm soạn nêu tính năng này ở **private preview**. Không viết runbook giả định mọi Grafana đều hỗ trợ hoặc cơ chế lời mời luôn giống nhau. Phải kiểm tra availability, vòng đời link, cookie/browser binding và cách revoke trước khi dùng.

Nếu người nhận cần truy cập lâu dài theo vai trò, một tài khoản được quản lý qua identity provider/SSO với least privilege thường dễ kiểm soát hơn một link công khai không giới hạn đối tượng.

### 11.4. Checklist bắt buộc trước “Anyone with the link”

| Câu hỏi | PASS khi |
|---|---|
| Có phê duyệt công khai? | Owner và security/data owner đồng ý theo quy trình |
| Dashboard chỉ chứa dữ liệu cho phép công khai? | Đã review từng panel, legends, annotations, text |
| Có variables/queries không được hỗ trợ? | Đã bỏ hoặc thay bằng queries scope cố định trên dashboard riêng |
| Có raw logs/traces hoặc link sang nguồn nội bộ? | Đã loại hoặc thiết kế lại để không lộ chi tiết |
| Có link external không mong muốn? | Đã kiểm host/redirect và bỏ giá trị nhạy cảm |
| Time range và retention có hợp lý? | Không vô tình cung cấp lịch sử vượt phạm vi |
| Có cơ chế ngừng chia sẻ? | Biết vị trí Pause/Revoke và người chịu trách nhiệm |
| Có đánh giá tải/chi phí query? | Đã giới hạn truy vấn, refresh và rate/caching theo khả năng |
| Đã thử link như người không đăng nhập? | Có bằng chứng bằng trình duyệt/tài khoản thử nghiệm hợp lệ |

### 11.5. Vòng đời public link

Grafana cho phép quản lý **Shared dashboards** và thao tác **Pause**, **Resume**, **Revoke** với externally shared link theo tính năng được hỗ trợ. Khi không còn nhu cầu, phải thu hồi kịp thời. Tuy vậy, người đã xem có thể giữ screenshot, file hoặc nội dung đã sao chép; **revoke URL không xóa các bản sao đó**.

## 12. Snapshot, PDF, PNG, CSV và JSON: kiểm tra chính bản xuất

Bản sao tĩnh thường dễ chuyển tiếp hơn link có xác thực. Một khi tệp rời Grafana, folder permissions hoặc data source permissions **không còn kiểm soát trực tiếp người có file**.

### 12.1. Snapshot

Grafana snapshot loại bỏ queries và panel links, để lại dữ liệu và series names đã hiển thị. Tùy cấu hình, snapshot có thể lưu trên instance hoặc dịch vụ snapshot bên ngoài; người có link có thể xem.

**Điều cần kiểm:**

- Series names có chứa customer/tenant/host identifier không?
- Có hover data/legend/annotations mà ảnh chụp tĩnh không thể hiện hết không?
- Có URL hoặc text panel tiết lộ thông tin ngoài mong muốn không?
- Snapshot sẽ lưu ở đâu, ai có thể truy cập, có cho phép gửi bên ngoài không?
- Có thời hạn hoặc phương án xóa phù hợp không?
- Khi hết hạn, có cần xác minh bản đã bị xóa đúng không?

Một snapshot không phải “bản dashboard đã ẩn danh”. Nếu có khách hàng thật trong legends thì việc bỏ query không giúp ẩn danh tên khách hàng.

### 12.2. PDF và PNG

PNG/PDF có thể ghi lại toàn bộ bề mặt hiển thị vào một file. Khi export:

1. Đặt đúng environment và time range.
2. Kiểm tra mọi panel, đặc biệt Tables, legends, annotations, error messages.
3. Xem bản preview và **file đã xuất**, không chỉ dashboard trên trình duyệt.
4. Loại bỏ raw identifiers hoặc tạo bản redacted được duyệt.
5. Gắn phân loại/chủ sở hữu khi quy trình tổ chức yêu cầu.
6. Lưu và gửi qua kênh được phép, xác định thời gian lưu file.

Không cho rằng một tên file chung như `grafana-report.pdf` làm dữ liệu bên trong an toàn. PDF/reporting là tính năng có điều kiện theo edition/cấu hình; không đưa ra hướng dẫn tự bật dịch vụ khi thiếu quyền.

### 12.3. CSV và dữ liệu bảng

CSV xuất từ panel/Inspect có thể chứa labels, fields, timestamps hoặc raw data tùy kiểu export và transformations. Một bảng trong dashboard có thể trông đã “ẩn email”, nhưng file CSV vẫn cần được kiểm tra. Nếu cần chia sẻ số tổng hợp, tốt hơn là **query một dataset tổng hợp chỉ gồm các cột được phép**, rồi xuất đúng dataset đó.

Ví dụ bảng được phép chia sẻ:

~~~csv
time_window,service,http_5xx_ratio_percent
2026-12-08T02:00:00Z,checkout,1.2
2026-12-08T02:05:00Z,checkout,0.8
~~~

Các con số trong ví dụ là giả lập. Không thêm `customer_email`, `session_id` hoặc raw trace ID nếu không được phép.

### 12.4. JSON export

Dashboard JSON có thể chứa queries, datasource identifiers, URLs, variable defaults, annotation definitions, panel descriptions và text. Nó thường không kèm raw time series như CSV, nhưng vẫn có thể lộ **kiến trúc, tên metrics, cách truy vấn tenant và endpoint nội bộ**.

Nếu phải đưa template JSON cho bên ngoài:

- Review toàn bộ nội dung và biến bí mật thành placeholder được duyệt.
- Tránh chia sẻ literal credentials hoặc token trong fields/query/URL.
- Xem lựa chọn **Share dashboard with another instance** khi export, nhưng **không giả định tùy chọn này tự xóa mọi thông tin nhạy cảm**.
- Import thử vào môi trường lab để xác minh đã portable và không còn tham chiếu nội bộ ngoài phạm vi.

### 12.5. Reports theo lịch

Scheduled reporting có thể gửi dữ liệu mới **định kỳ** cho danh sách người nhận. Đây là nguồn lộ dữ liệu lâu dài nếu nhân sự nghỉ việc, email group thay đổi hoặc dashboard bắt đầu chứa field mới.

Định kỳ rà **recipient list, lịch gửi, kênh phân phối, tình trạng quyền và nhu cầu tiếp tục**. Khi incident kết thúc hoặc không còn nhu cầu chia sẻ, phải dừng report và đánh giá các file đã gửi.

### 12.6. Không thể thu hồi hoàn toàn bản sao

| Kênh | Có thể ngăn truy cập về sau? | Có thể lấy lại mọi bản sao đã nhận? |
|---|---|---|
| Internal link | Thường có thể đổi quyền hoặc xóa resource | Không, nếu người nhận đã chụp/xuất dữ liệu |
| External link | Có thể pause/revoke theo feature | Không bảo đảm |
| Snapshot | Có thể xóa/hết hạn tại nơi lưu hỗ trợ | Không bảo đảm |
| CSV/PDF/PNG/JSON | Có thể xóa bản trên kênh quản lý | Không bảo đảm bản đã tải/chuyển tiếp |

**Nguyên tắc:** chỉ chia sẻ dữ liệu khi chấp nhận được rủi ro nó được người nhận lưu lại; quyền thu hồi không thay thế bước kiểm duyệt ban đầu.

## 13. Quy trình kiểm duyệt trước khi chia sẻ

### 13.1. Quy trình bảy cổng

| Cổng | Việc cần làm | Kết quả |
|---|---|---|
| **G1 — Mục đích** | Xác định câu hỏi người nhận cần trả lời | Nhu cầu và nhóm người nhận |
| **G2 — Phân loại** | Inventory panels, labels, logs, spans, annotations, exports | Data classification |
| **G3 — Phạm vi** | Xác minh tenant, environment, service, range và data source UID | Scope statement |
| **G4 — Quyền** | Kiểm folder/dashboard, data source/backend và role thực | Access matrix |
| **G5 — Links** | Kiểm URL params, dashboard/Explore/Tempo/Loki destinations | Link test evidence |
| **G6 — Kiểu chia sẻ** | Kiểm snapshot/export/public limitations, retention và redaction | Artifact hoặc link được duyệt |
| **G7 — Phê duyệt/test** | Kiểm với đúng persona, ghi owner/expiry/revoke | Go/No-go |

Nếu một cổng không đạt, **dừng chia sẻ**, sửa nguồn hoặc chọn hình thức ít rủi ro hơn. Không lấy việc “cần xử lý gấp” làm lý do bỏ qua quy tắc bảo vệ secrets/PII.

### 13.2. Rà toàn bộ trạng thái có thể truy cập

Kiểm tra nhiều hơn trạng thái mặc định:

1. Mặc định variables và time range.
2. Chọn Multi-value/All.
3. Thay service/region/environment.
4. Mở hover tooltip, legend và Table rows.
5. Mở annotations, repeat panels, hidden/collapsed rows.
6. Nhấp data links và panel links.
7. Mở panel Inspect/Explore khi role người nhận có quyền.
8. Xuất file đúng hình thức dự định rồi kiểm duyệt file.
9. Xem bằng tài khoản nhận và tài khoản không có quyền (để test từ chối).

### 13.3. Kiểm toán sau khi thay đổi dashboard

Một dashboard được duyệt hôm nay có thể không còn an toàn sau khi tác giả thêm panel Logs, annotation hoặc variable mới. Mỗi khi query, datasource, labels, links hoặc quyền thay đổi, cần **review lại trạng thái chia sẻ**, nhất là dashboard public/scheduled report.

### 13.4. Biên bản phê duyệt mẫu

~~~text
Share review ID:
Dashboard title / UID / folder:
Owner / reviewer:
Audience / purpose:
Edition/version:
Classification:
Sources: Prometheus / Loki / Tempo / others:
Tenant/environment/service allowed:
Data fields/labels reviewed:
Variables/All behavior:
Annotations reviewed:
Links and destinations:
Share type: internal / external / snapshot / report / export
Access test role:
Public-view test required?:
Artifacts attached (redacted):
Findings and mitigations:
Approval: GO / NO-GO / NEEDS REVIEW
Expiration / review date:
Revoke owner / procedure:
~~~

Đừng đưa mật khẩu, raw PII, token hoặc dữ liệu production nhạy cảm vào biên bản này. Lưu chứng cứ đã được ẩn danh theo quy trình tổ chức.

## 14. Lab A: kiểm tra trước khi chia sẻ nội bộ

### 14.1. Mục tiêu và môi trường

Một nhóm on-call cần chia sẻ dashboard **Checkout health — Lab** cho nhóm hỗ trợ nội bộ để họ nhìn thấy HTTP error ratio và p95 trong một incident giả lập. Họ **không** cần xem raw customer logs hoặc traces có thông tin nhạy cảm.

Điều kiện thực hành:

- Grafana lab có quyền tạo/sửa dashboard và một folder test.
- Data source Prometheus chứa metrics tổng hợp giả lập hoặc dữ liệu demo được duyệt.
- Loki/Tempo là tùy chọn; nếu có, sử dụng logs/traces **không chứa dữ liệu thật**.
- Có một tài khoản Viewer được cấp quyền tương đương người nhận và một tài khoản khác không được cấp.
- Người học không cần bật external sharing hay anonymous access.

### 14.2. Bước 1 — Xác định dữ liệu được phép

Cho phép chia sẻ:

- Request rate tổng theo service.
- Tỷ lệ HTTP 5xx tổng theo service.
- p95 duration tổng hợp theo route template.
- Khoảng incident đã được duyệt.

Không chia sẻ:

- Email, customer/order/session identifiers.
- Raw log lines chứa request content.
- Traces với token/header/PII.
- Hostnames/tenants khác phạm vi lab.

### 14.3. Bước 2 — Chuẩn bị query metrics

Ví dụ truy vấn error ratio dựa trên counter giả lập:

~~~promql
100 *
sum(rate(http_requests_total{
  environment="lab",
  service="checkout",
  status=~"5.."
}[5m]))
/
sum(rate(http_requests_total{
  environment="lab",
  service="checkout"
}[5m]))
~~~

Chỉ có thể dùng query khi metric/labels thực sự có trong lab. Kiểm tra denominator có traffic và tử số có series; không đổi `No data` thành `0` mà không xác minh lý do.

### 14.4. Bước 3 — Inventory các trường

Trong panel editor và Inspect:

1. Xem query và datasource UID.
2. Xác minh labels, unit, legend, tooltip.
3. Duyệt mọi variable options (`service`, `environment`, `region`).
4. Xem annotations và text panels.
5. Kiểm data links sang Logs/Tempo/Explore.
6. Xem người nhận có thể mở raw data hoặc nguồn khác theo quyền hiện tại không.

Nếu phát hiện một label chứa customer identifier, phải sửa nguồn/query/permission; không chỉ xóa label khỏi legend và xem như đã bảo vệ.

### 14.5. Bước 4 — Tạo link nội bộ

1. Chọn environment `lab`, service `checkout` và absolute time range phù hợp với incident giả lập.
2. Dùng **Share → Share internally**.
3. Kiểm **Lock time range** nếu cần người nhận xem đúng cùng khoảng.
4. Copy link sau khi rà host, UID, `from/to` và `var-...` parameters.
5. Chỉ gửi link qua kênh nội bộ được tổ chức phê duyệt.

Mọi thông số ngày/giờ phải được kiểm tra bằng timezone rõ ràng; đừng suy rằng `09:00` trên laptop người gửi luôn là `09:00` của người nhận.

### 14.6. Bước 5 — Thử bằng Viewer

Đăng nhập tài khoản Viewer test hoặc dùng phiên riêng không có session Admin. Xác nhận:

- Viewer mở được đúng dashboard nhưng không được sửa ngoài quyền.
- Giá trị và time range giống bản đã kiểm duyệt.
- Không thể nhìn thấy dashboards/tenants không thuộc phạm vi được cấp.
- Khi nhấp links, nếu Viewer không có quyền logs/traces thì truy cập phải bị từ chối rõ, không vô tình mở với quyền của Admin.
- Một tài khoản không được cấp quyền không xem được dashboard qua internal link.

**Lưu ý:** nếu Viewer có quyền data source rộng, bài thử phải ghi riêng kết quả và chuyển cho người quản trị đánh giá; thành công khi mở dashboard không tự động đồng nghĩa ranh giới dữ liệu đã chặt.

### 14.7. Tiêu chí đạt

| Điều kiện | PASS khi |
|---|---|
| Scope | Chỉ checkout/lab và khoảng được duyệt |
| Content | Không có PII/secrets trong panel/legend/annotations |
| Links | Không sang sai environment/tenant |
| Viewer | Mở đúng chức năng trong quyền |
| Unauthorized | Không được cấp quyền chỉ từ URL |
| Handoff | Có owner và mô tả ngắn về metric limits |

**Kết quả:** một internal link có thể chia sẻ an toàn theo quyền hiện hành cùng biên bản kiểm tra dữ liệu, links và vai trò.

## 15. Lab B: xét duyệt trước khi chia sẻ ra ngoài

Bài này là **diễn tập phê duyệt**, không yêu cầu bật dashboard công khai thật. Nếu môi trường lab được phép và có tính năng external sharing, nhóm có thể thử trên dashboard **chỉ dùng dữ liệu tổng hợp hoàn toàn giả lập**, nhưng phải tuân thủ quy trình approval và thu hồi ngay sau thử nghiệm.

### 15.1. Đề bài

Một đối tác muốn biết trạng thái sẵn sàng của checkout nhưng không có tài khoản nội bộ. Nhóm đề xuất gửi dashboard trực vận hành đã có sẵn, gồm Prometheus metrics, Loki logs, Tempo traces, variable `customer` và deploy annotations.

**Câu hỏi:** có thể chọn Anyone with the link rồi gửi ngay không?

**Đáp án:** **không**. Dashboard ban đầu có các dữ liệu và chức năng không phù hợp công khai. Cần yêu cầu của data owner/security, phân loại dữ liệu, bản tổng hợp riêng, review query/links/annotations và phương án thu hồi.

### 15.2. Bước 1 — Thiết kế dashboard chuyên cho bên ngoài

Tạo bản sao có UID riêng trong folder riêng, giới hạn:

- Availability tổng hợp theo dịch vụ đã được phép chia sẻ.
- Incident start/end và trạng thái được duyệt.
- Không có raw Logs/TraceQL hoặc exemplar links tới Tempo.
- Không có `customer` variable, per-tenant selectors hay annotations không kiểm duyệt.
- Không có data source variable cho phép đổi sang production raw.
- Không có text/URL hiển thị hạ tầng nội bộ hoặc token.

Với external sharing, các queries chứa variables có thể không được hỗ trợ; nên dùng **query scope cố định** đến data source/tenant phù hợp thay vì dựa vào dropdown như cơ chế lọc.

### 15.3. Bước 2 — Kiểm tra câu chuyện dữ liệu

Giả sử dashboard chỉ hiển thị:

| Thông tin | Được phép? | Caveat |
|---|---|---|
| Uptime percentage tổng hợp đã duyệt | Có điều kiện | Nêu công thức, kỳ đo và exclusions |
| HTTP 5xx ratio tổng | Có điều kiện | Không gọi là % khách hàng lỗi |
| Server names và private IP | Không trong ví dụ lab | Làm lộ topology |
| Raw log với order ID | Không | Chứa identifier |
| Trace ID/attributes nội bộ | Không | Dẫn sang request chi tiết |
| Deploy annotation từ toàn org | Không | Có thể lộ sự kiện từ dashboards khác |

Mỗi mục phải có chủ sở hữu xác nhận; “trông vô hại” chưa đủ để chia sẻ công khai.

### 15.4. Bước 3 — Kiểm tra limitations

Nếu instance hỗ trợ external sharing, kiểm:

1. Dashboard không phụ thuộc variables/queries chứa variables bị unsupported.
2. Không kỳ vọng exemplars, frontend datasource panels hoặc library panels hoạt động như nội bộ.
3. Tắt hoặc review annotations, đặc biệt tag-based queries.
4. Giới hạn frequency/time range và tác động lên backend.
5. Biết nơi xem Shared dashboards và nơi **Pause/Revoke**.
6. Dùng URL test không đăng nhập để xem chính xác nội dung người ngoài nhìn thấy.

Đừng bật chế độ công khai nếu tổ chức không cho phép. Trong trường hợp đó, hoàn thành lab bằng **bản thiết kế review và quyết định NO-GO**.

### 15.5. Bước 4 — Phê duyệt và phạm vi thời hạn

Biên bản phải có:

- Business purpose và người nhận.
- Danh sách metrics/fields được duyệt.
- Owner và reviewer/security/data owner.
- Thời điểm dự kiến bật chia sẻ, thời điểm review/thu hồi.
- Người chịu trách nhiệm kiểm link công khai và tải backend.
- Cách xử lý nếu phát hiện lộ dữ liệu.

### 15.6. Bước 5 — Nghiệm thu và thu hồi

Nếu được phép thử chia sẻ công khai trên dữ liệu giả lập:

1. Ghi link và trạng thái ban đầu.
2. Kiểm nội dung bằng browser không đăng nhập.
3. Kiểm rằng chỉ bản tổng hợp được duyệt có thể xem.
4. Dùng chức năng Pause/Revoke sau lab.
5. Mở lại link thử để xác nhận đã từ chối.
6. Ghi thời điểm và người hoàn thành việc thu hồi.

**Không dùng dữ liệu production hoặc PII thật** cho lab; không tạo một link công khai thật nếu không có quyền/phê duyệt.

### 15.7. Kết quả lab

Kết quả hợp lệ có thể là:

- **GO có điều kiện:** dashboard chỉ chứa dữ liệu đã duyệt, phiên bản hỗ trợ, quyền chia sẻ và rollback rõ.
- **NO-GO:** không thể bảo đảm dữ liệu, annotations, links hoặc quyền.
- **NEEDS REVIEW:** còn phụ thuộc quyền backend, data owner hoặc chưa xác minh giới hạn phiên bản.

Không chấm FAIL cho người học chọn **NO-GO đúng căn cứ**; đó là một quyết định bảo vệ dữ liệu.

## 16. Lab C: kiểm duyệt file xuất và link drilldown

Lab này kết hợp một tình huống thường gặp: nhóm muốn gửi screenshot cho đồng đội, nhưng người xem đã có thể nhấp từ dashboard sang một trace nhiều thông tin hơn.

### 16.1. Mục tiêu

Xác minh rằng nội dung **được nhìn thấy, được xuất ra và được truy cập qua liên kết** đều nằm trong phạm vi cho phép, chứ không chỉ là màn hình đầu tiên.

### 16.2. Dữ liệu giả lập

Giả sử Grafana lab có:

- Time series: request rate checkout/lab.
- Table: `time`, `service`, `status_code`, `account_reference` (giả lập).
- Loki logs chứa `request_id` giả lập.
- Tempo traces có `resource.service.name`.
- Một data link từ table sang Logs Explore.

Các values trong lab không được trùng dữ liệu khách hàng thật.

### 16.3. Bước 1 — Review dữ liệu nguồn

Kiểm tra table query trả những fields nào. Nếu muốn xuất file chỉ chứa tổng hợp, tạo query chỉ gồm fields đã được duyệt. Đừng chỉ dùng transformation Hide trên `account_reference` rồi tin CSV chắc chắn đã sạch.

### 16.4. Bước 2 — Xuất PNG/CSV/JSON thử nghiệm

Trong môi trường hỗ trợ tương ứng:

1. Xuất ảnh hoặc dùng screenshot với vùng xem đã được duyệt.
2. Mở file xuất thực tế, xem labels, bảng, annotations và text.
3. Xuất CSV từ panel/Inspect nếu được phép; xem headers và tất cả fields.
4. Export JSON dashboard lab nếu cần; review query expressions, source UIDs và URLs.
5. Đánh dấu từng bản là **SAFE / NEEDS REDACTION / DO NOT SHARE**.

Không lưu bản có field nhạy cảm vào một thư mục hoặc kênh mở cho bên ngoài chỉ để “kiểm tra sau”.

### 16.5. Bước 3 — Kiểm links

- Nhấp link sang Loki Explore và xác minh service, environment, tenant, time range.
- Nếu mở trace ID, kiểm quyền Tempo và span attributes.
- Xem URL có identifier, token hoặc query raw text chưa được phép không.
- Thử link với Viewer tương đương người nhận.
- Kiểm link rút gọn không đổi scope hoặc bị chuyển tới host lạ.

### 16.6. Bước 4 — Sửa và kiểm lại

Nếu thấy field `account_reference` trong CSV, cách xử lý đúng là sửa query/source hoặc tạo bản aggregate-only rồi **xuất lại**. Nếu link sang Loki mở logs quá rộng, sửa scope/permissions/data link rồi **thử lại bằng Viewer**. Không chỉ chỉnh screenshot mà bỏ qua kênh dữ liệu khác.

### 16.7. Kết quả lab

| Artifact/hành trình | Tiêu chí PASS |
|---|---|
| Screenshot/PNG | Không có PII, nội dung/legend đúng scope |
| CSV | Chỉ fields được phép, không raw identifiers |
| JSON | Không lộ secrets, URLs/queries đã được review |
| Internal link | Đúng Grafana instance, role, time range |
| Loki drilldown | Đúng stream và tenant, không mở rộng ngoài quyền |
| Tempo drilldown | Đúng trace/tenant, attributes đã được phân loại |
| Biên bản | Có reviewer, quyết định và actions đã hoàn thành |

**Điểm kết thúc:** người học phải chứng minh được một bản artifact đã xuất **thực sự an toàn**, không chỉ hứa rằng dashboard gốc trông an toàn.

## 17. Ma trận kiểm thử nghiệm thu trước khi chia sẻ

Sử dụng ma trận này để kiểm tra thống nhất giữa các teams. Chọn đúng môi trường và đối tượng chia sẻ; những tiêu chí **Not applicable** cần có lý do, không được ghi PASS khi chưa thử.

| ID | Kịch bản kiểm thử | Điều kiện đạt | Mức ưu tiên |
|---|---|---|---|
| S01 | Panel mở với environment mặc định | Đúng scope được duyệt | Bắt buộc |
| S02 | Chọn All/multi-value | Không mở phạm vi dữ liệu ngoài mục đích/quyền | Bắt buộc |
| S03 | Kiểm legend và hover | Không có identifier/secret nhạy cảm | Bắt buộc |
| S04 | Kiểm Table/Inspect | Không có raw fields vượt phạm vi cho người nhận | Bắt buộc |
| S05 | Kiểm annotations | Không lộ ticket/deploy/users/khác dashboard | Bắt buộc |
| S06 | Kiểm logs Loki | Đúng tenant, không raw PII/token | Bắt buộc nếu có |
| S07 | Kiểm traces Tempo | Đúng tenant, attributes/links được phân loại | Bắt buộc nếu có |
| S08 | Kiểm datasource UID | Mỗi panel/variable đúng source/tenant | Bắt buộc |
| S09 | Kiểm internal URL | Host, org, UID, time range, vars đúng | Bắt buộc với internal link |
| S10 | Kiểm data link | Đích Logs/Tempo/dashboard giữ đúng ngữ cảnh | Bắt buộc nếu có |
| S11 | Viewer được cấp quyền | Xem đúng dữ liệu, không cần Admin | Bắt buộc |
| S12 | Người không được cấp quyền | Không truy cập được bằng internal link | Bắt buộc |
| S13 | External public view | Chỉ có dữ liệu công khai, không lộ annotation ngoài scope | Bắt buộc nếu public |
| S14 | Snapshot | Chỉ series/values được duyệt, thời hạn và nơi lưu rõ | Bắt buộc nếu snapshot |
| S15 | CSV/PNG/PDF/JSON | Kiểm từng file thực tế, không lộ PII/secret | Bắt buộc nếu export |
| S16 | Link revocation | Có owner, quy trình pause/revoke và kiểm tra | Bắt buộc nếu external |
| S17 | Reporting recipients | Danh sách nhận và lịch gửi được duyệt | Bắt buộc nếu report |
| S18 | Query load/cost | Không tạo tải hoặc chi phí bất thường | Cần thiết với external |
| S19 | No data/partial data | Không bị biến thành 0/healthy gây hiểu nhầm | Bắt buộc |
| S20 | Thay đổi dashboard sau duyệt | Kích hoạt lại review khi scope/query/link mới | Bắt buộc |

### 17.1. Chấm kết quả

| Trạng thái | Ý nghĩa |
|---|---|
| **PASS** | Có bằng chứng đã kiểm và đáp ứng điều kiện |
| **FAIL** | Có bằng chứng dữ liệu/link/quyền sai |
| **BLOCKED** | Không có môi trường/quyền/dữ liệu để xác minh |
| **N/A** | Không áp dụng cho hình thức chia sẻ; có lý do |
| **NEEDS REVIEW** | Cần data owner/security hoặc xác nhận tính năng phiên bản |

**Quy tắc GO/NO-GO:** Không được GO nếu còn FAIL hoặc BLOCKED tại tiêu chí an toàn bắt buộc. Một số lỗi chất lượng hiển thị nhỏ có thể được ghi thành follow-up nội bộ, nhưng lỗi secrets, PII, sai tenant hoặc quyền công khai **phải xử lý trước khi chia sẻ**.

### 17.2. Lưu bằng chứng an toàn

Không copy raw customer logs hay token vào ticket review. Ghi:

- Test case ID, ngày/giờ, dashboard UID/version.
- Role/test tenant và nguồn dữ liệu giả lập.
- Kết quả thực tế đã được ẩn danh.
- Nguồn gốc issue (panel/link/query).
- Người kiểm và hành động cần làm.

Với biến `All`, ghi cụ thể tập lựa chọn được cho phép và hành vi quan sát; không chỉ ghi “đã thử All”.

### 17.3. Kiểm tra hai chiều

Kiểm tra **cho phép** và **từ chối**:

1. Người được phép mở đúng dashboard/nguồn.
2. Người không được phép **không** mở được bằng đường dẫn trực tiếp.
3. Người có quyền vào dashboard A không vì vậy nhìn thấy data source/tenant B trái phép.
4. Nếu cùng một URL được dùng ở hai roles, kết quả phải phù hợp từng role, không phải giống hệt nội dung chỉ vì URL giống nhau.

## 18. Khi đã chia sẻ nhầm: xử lý và thu hồi

Mục tiêu của quy trình này là **hạn chế tiếp tục lộ thông tin, ghi nhận phạm vi và phối hợp theo chính sách xử lý sự cố**, không phải lặng lẽ xóa dấu vết.

### 18.1. Các tình huống cần phản ứng

- Dán internal link hoặc CSV chứa raw PII vào kênh chat có người ngoài.
- Bật **Anyone with the link** trên dashboard còn log/trace nhạy cảm.
- Publish snapshot có customer identifiers trong legends.
- Scheduled report đang gửi đến email không còn được phép.
- Data link của dashboard công khai dẫn tới nguồn/host ngoài mong muốn.
- Phát hiện biến hoặc annotation làm lộ dữ liệu tenant khác.

### 18.2. Các bước khuyến nghị

1. **Ngừng phân phối:** không gửi tiếp link/artifact, báo người phụ trách.
2. **Thu hồi quyền còn hiệu lực:** pause/revoke externally shared link hoặc xóa snapshot theo tính năng hỗ trợ; dừng report.
3. **Khoanh phạm vi:** dữ liệu nào, time range, URL, người nhận, quyền truy cập và thời gian chia sẻ.
4. **Báo cáo:** thông báo cho data owner/security/incident response theo quy trình tổ chức, giữ chứng cứ cần thiết và không mở rộng rò rỉ.
5. **Xử lý secrets:** nếu có token/password/API key bị lộ, kích hoạt quy trình **rotate/revoke credentials** tương ứng.
6. **Sửa nguyên nhân:** remove field từ nguồn, chỉnh query/permissions, tenant isolation, annotations hoặc link.
7. **Rà lại:** kiểm với role và browser không đăng nhập khi phù hợp, xác minh link đã bị từ chối và bản mới không rò rỉ.
8. **Hậu kiểm:** bổ sung bài học vào checklist, automation/CI và yêu cầu review khi dashboard thay đổi.

### 18.3. Không khẳng định “đã an toàn” chỉ vì link 404

Sau khi revoke, link có thể ngừng hoạt động nhưng người nhận trước đó vẫn có thể đã chụp hình, tải CSV, copy log hoặc chia sẻ lại file. Vì vậy bản báo cáo sự cố phải phân biệt:

- **Quyền truy cập còn tồn tại** (đã khóa hay chưa).
- **Dữ liệu đã từng được truy cập/phân phối** (mức độ chưa chắc chắn).
- **Các bản sao ngoài hệ thống** (không thể bảo đảm đã xóa hết).

### 18.4. Không tự xóa logs audit hoặc chứng cứ

Nếu có sự cố nhạy cảm, tuân thủ chính sách lưu giữ chứng cứ và thông báo của tổ chức. Xóa dashboard/report mà không ghi nhận có thể làm khó xác định ai đã truy cập và trong thời gian nào. Người làm lab không tự khởi tạo truy vấn trên dữ liệu mật để “kiểm tra mức lộ” khi chưa được phép.

## 19. Troubleshooting: triệu chứng và cách kiểm tra

| Triệu chứng | Giả thuyết | Cách xử lý an toàn |
|---|---|---|
| Internal link báo Access denied | Thiếu folder/dashboard/data source/backend permission | Kiểm role và inheritance; không cấp Admin tùy tiện |
| Dashboard đúng nhưng trace mở sai | Data link/Tempo UID/tenant không đồng nhất | Kiểm link, trace ID, tenant và time range |
| URL có email hoặc token | Variable/query parameter lấy raw value | Dừng chia sẻ, bỏ field, rotate credential nếu đã lộ |
| Snapshot vẫn hiện khách hàng | Series names/tooltip đã chứa identifier | Xóa snapshot, sửa nguồn/labels và xuất bản đã duyệt |
| PDF trông sạch nhưng CSV có thêm cột | UI hide/transform không loại khỏi dữ liệu xuất | Kiểm CSV thực, sửa query/source hoặc export sanitized dataset |
| Public dashboard No data | Variables, query variables hoặc data sources không hỗ trợ | Review limitations; dùng bản dashboard riêng có scope cố định |
| Public dashboard lộ deploy note lạ | Tag-based annotation query từ nơi khác | Tắt/review annotations và thu hồi nếu lộ |
| Người nhận thấy production dù link đặt lab | Variable All, default hoặc datasource trỏ prod | Rà selectors, datasource UID và quyền backend |
| Link rút gọn đã gửi nhưng sai thời gian | Relative range không được khóa | Dùng absolute time range, tạo link đúng và gửi đính chính |
| Viewer xem được nguồn ngoài dashboard | Data source query permission quá rộng | Áp quyền nguồn/tenant, không chỉ folder |
| Report vẫn gửi sau sự cố | Lịch/recipient list chưa được dừng | Dừng report, review người nhận và các bản đã phát |
| Query external tăng tải backend | Tần suất access/cache/refresh không kiểm soát | Pause share, kiểm monitoring/cost và giới hạn hợp lệ |
| Public link thu hồi nhưng ảnh vẫn lưu hành | Người nhận đã copy/screenshot | Xử lý theo incident policy, không hứa thu hồi mọi bản |
| Panel No data được xem là 0 lỗi | Thiếu telemetry hoặc query sai | Phân biệt missing/zero, bổ sung scrape/ingest health |
| Mới thêm Logs panel sau approval | Scope đã thay nhưng review chưa cập nhật | Tạm ngừng chia sẻ và duyệt lại toàn dashboard |
| Không thấy Share externally | Edition/role/tính năng chưa được bật | Kiểm docs và quyền; không tìm cách bypass |

### 19.1. Quy trình khi có nghi vấn dữ liệu sai phạm vi

~~~mermaid
flowchart TD
    A[Phát hiện link hoặc panel đáng ngờ] --> B{Có thể chứa secret/PII/sai tenant?}
    B -->|Có| C[Dừng chia sẻ, liên hệ owner/security]
    B -->|Không rõ| D[Kiểm query, variables, legends và URL]
    D --> E{Đã xác minh an toàn?}
    E -->|Chưa| C
    E -->|Rồi| F[Test bằng role người nhận]
    C --> G[Thu hồi kênh chia sẻ nếu cần]
    G --> H[Phân loại dữ liệu và xử lý incident]
    H --> I[Sửa nguồn/quyền/links, review lại]
    F --> J[GO khi các cổng kiểm đều PASS]
    I --> J
~~~

Nhánh đi tới GO chỉ hợp lệ **sau khi các biện pháp được phê duyệt và kiểm thử lại**. Nếu có incident đang điều tra, không tự kết thúc chỉ vì dashboard đã hiển thị đúng.

## 20. Bài tập tự kiểm tra và checklist cuối bài

### Bài tập A — Link nội bộ có tự cấp quyền không?

**Tình huống:** người trực gửi internal dashboard link cho một nhà thầu. Nhà thầu không thuộc folder và không có tài khoản tương ứng.

**Câu hỏi:** chỉ cần biết URL thì họ có xem được không?

**Đáp án:** không phải theo cơ chế internal link thông thường. Người nhận cần được cấp quyền hợp lệ với dashboard và các nguồn dữ liệu liên quan. Không tự chuyển sang public link để né lỗi Access denied.

### Bài tập B — Link rút gọn chứa gì?

**Tình huống:** URL đầy đủ chứa `var-customer` là ID khách hàng nội bộ. Người dùng rút gọn link rồi cho rằng không còn rủi ro lộ identifier.

**Đáp án:** sai. Link rút gọn không được xem như biện pháp bảo mật; nó vẫn dẫn tới dashboard với trạng thái/query cần kiểm soát. Phải bỏ identifier khỏi thông tin được chia sẻ, điều chỉnh source/scope và kiểm duyệt trước khi gửi.

### Bài tập C — Snapshot “đã ẩn query”

**Tình huống:** snapshot đã loại bỏ queries và panel links nhưng legend hiển thị email.

**Đáp án:** không an toàn. Snapshot vẫn công khai visible metrics/series names, nên email vẫn bị lộ. Dừng/xóa snapshot và tạo bản aggregate/ẩn danh được duyệt.

### Bài tập D — Hide column

**Tình huống:** Table panel query có `customer_email` nhưng dùng transformation để ẩn cột. Nhóm muốn xuất CSV cho đối tác.

**Đáp án:** không được giả định CSV an toàn. Phải kiểm file thực tế và loại trường nhạy cảm khỏi dataset/query/nguồn được xuất; ẩn cột không phải access control.

### Bài tập E — Query có variable

**Tình huống:** dashboard nội bộ dùng `$service`/`$environment`, sau đó định bật Anyone with the link.

**Đáp án:** externally shared dashboards có giới hạn về variables/queries chứa variables. Cần thiết kế bản chuyên chia sẻ với scope cố định và kiểm tra behavior thực tế, cùng phê duyệt public sharing.

### Bài tập F — Annotation lộ từ dashboard khác

**Tình huống:** externally shared dashboard hiển thị một deploy annotation thuộc dự án khác dù dashboard kia không được chia sẻ.

**Đáp án:** có thể do tag-based annotation query lấy matched annotations từ các dashboards cùng organization. Cần thu hồi nếu có rò rỉ, tắt/review annotations, giới hạn dữ liệu và thử lại trước khi mở công khai.

### Bài tập G — Trace ID và logs

**Tình huống:** metrics dashboard chỉ chứa error ratio tổng, nhưng data link từ điểm metric mở raw Loki logs có thông tin cá nhân.

**Đáp án:** dashboard chưa đủ an toàn để chia sẻ rộng. Kiểm links, permissions và backend tenant; loại hoặc thay drilldown, hoặc chỉ cho đối tượng có quyền thích hợp. Không suy rằng metrics tổng hợp bảo vệ các đích liên kết.

### Bài tập H — Viewer mở được dashboard nhưng query được data source khác

**Tình huống:** Viewer chỉ được phân quyền folder Checkout nhưng có khả năng vào Explore và query Prometheus chứa nhiều services.

**Đáp án:** quyền folder/dashboard không tự giới hạn mọi truy vấn data source. Cần đánh giá data source permissions theo edition và backend tenant/authorization; giới hạn truy cập thực sự theo policy.

### Bài tập I — External link đã revoke

**Tình huống:** sau khi revoke public link, đội vận hành tuyên bố không còn rủi ro vì link trả lỗi.

**Đáp án:** chưa đủ. Người nhận có thể đã lưu screenshot, CSV hoặc dữ liệu trước khi revoke. Phải đánh giá phạm vi đã lộ, xử lý incident và rotate secrets nếu cần.

### Bài tập J — URL sai time range

**Tình huống:** người trực gửi link `Last 15 minutes` để minh họa incident buổi sáng. Đồng đội mở vào hôm sau thì không thấy spike.

**Đáp án:** nên khóa absolute range khi cần chia sẻ một sự kiện lịch sử và nêu timezone. Sau đó kiểm lại URL/permission bằng người nhận.

### Bài tập K — Kiểm tra CSV và JSON

**Tình huống:** một nhóm nói “dashboard export không có dữ liệu thật nên JSON và CSV đều an toàn như nhau”.

**Đáp án:** sai. JSON có thể mang queries, URLs, identifiers, variables; CSV có thể mang giá trị/labels/raw fields. Mỗi artifact cần review nội dung thực trước khi gửi.

### Bài tập L — No data có phải dịch vụ ổn?

**Tình huống:** panel HTTP errors không trả series, trong khi Prometheus scrape target đang down. Một người chuẩn bị gửi thông điệp “0% lỗi”.

**Đáp án:** không hợp lệ. Thiếu dữ liệu/telemetry không phải zero. Kiểm scrape/series, time range và mẫu số; báo trạng thái chưa đủ dữ liệu, tránh diễn giải sai.

### Bài tập M — Chọn GO hay NO-GO?

**Tình huống:** cần gấp gửi public dashboard cho khách hàng, nhưng chưa kiểm annotation tags và một panel LogQL hiển thị raw logs.

**Đáp án:** **NO-GO** cho bản đó. Tạo bản tổng hợp giới hạn scope, xóa/kiểm duyệt logs và annotations, xin phê duyệt rồi mới chia sẻ qua kênh phù hợp.

### Bài tập N — Tài khoản Admin thử thành công

**Tình huống:** Admin kiểm các links thành công nhưng Viewer báo Access denied ở Tempo.

**Đáp án:** đây là vấn đề về trải nghiệm/quyền thực tế của Viewer cần xác minh. Không coi test Admin là PASS và không cấp Admin để khắc phục. Kiểm datasource permissions/backend access hoặc tạo đường điều tra được phép cho Viewer.

### Checklist nhanh trước khi nhấn Share

**Mục đích và dữ liệu**

- [ ] Xác định người nhận, mục đích và hình thức chia sẻ phù hợp.
- [ ] Có phân loại dữ liệu và phê duyệt khi chia sẻ ngoài tổ chức.
- [ ] Đã review labels, legends, tooltips, tables, text panels và annotations.
- [ ] Prometheus queries chỉ đo scope được duyệt, không trộn tenants/environments.
- [ ] Loki logs không chứa secrets, PII hoặc raw request data ngoài phạm vi.
- [ ] Tempo traces không lộ attributes/baggage/exception nhạy cảm.
- [ ] Không coi UI hide hoặc LogQL line formatting là ranh giới bảo mật.

**Quyền và liên kết**

- [ ] Folder/dashboard permissions đã rà inheritance.
- [ ] Data source/backend tenant permissions phù hợp người nhận.
- [ ] Test bằng Viewer tương đương và tài khoản không có quyền.
- [ ] Link host, dashboard UID, `from/to`, `var-...` và datasource đúng.
- [ ] Data links/annotations không dẫn sang nội dung vượt phạm vi.
- [ ] Link không chứa tokens, credentials hay identifiers không được phép.
- [ ] Không coi short link là bảo mật; đã khóa time range nếu cần.

**Cách chia sẻ và artifact**

- [ ] Nếu external: đã duyệt public scope, kiểm variables/annotation limitations, tải/cost.
- [ ] Nếu snapshot: đã review visible values/series names, nơi lưu và thời hạn.
- [ ] Nếu PNG/PDF/CSV/JSON: đã kiểm nội dung của **file đã xuất**.
- [ ] Nếu report định kỳ: recipient list, schedule và review date hợp lệ.
- [ ] Có owner, người phê duyệt, review date và quy trình pause/revoke.
- [ ] Có biên bản PASS/FAIL/NEEDS REVIEW và không còn lỗi bảo mật bắt buộc.

## 21. Tài liệu tham khảo chính thức

### Chia sẻ và xuất bản Grafana

- [Grafana — Share dashboards and panels](https://grafana.com/docs/grafana/latest/visualizations/dashboards/share-dashboards-panels/): internal links, snapshots, PDF/PNG/JSON export và panel embed.
- [Grafana — Externally shared dashboards](https://grafana.com/docs/grafana/latest/visualizations/dashboards/share-dashboards-panels/shared-dashboards/): public/external access, limitations, annotations, pause và revoke.
- [Grafana — Dashboard best practices](https://grafana.com/docs/grafana/latest/visualizations/dashboards/build-dashboards/best-practices/): xác định audience, scope, mục đích và quản trị dashboard.
- [Grafana — Configure data links](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/configure-data-links/): links và truyền variables/time range sang đích.
- [Grafana — Dashboard links](https://grafana.com/docs/grafana/latest/visualizations/dashboards/build-dashboards/manage-dashboard-links/): chia sẻ ngữ cảnh giữa dashboards.

### Quyền truy cập và bảo vệ dữ liệu

- [Grafana — Roles and permissions](https://grafana.com/docs/grafana/latest/administration/roles-and-permissions/): organization roles và phạm vi quyền.
- [Grafana — Folder access control](https://grafana.com/docs/grafana/latest/administration/roles-and-permissions/folder-access-control/): kế thừa quyền, View/Edit/Admin trên folder/resources.
- [Grafana — Manage dashboard permissions](https://grafana.com/docs/grafana/latest/administration/user-management/manage-dashboard-permissions/): quyền theo dashboard và folder.
- [Grafana — Data source management](https://grafana.com/docs/grafana/latest/administration/data-source-management/): data source query permissions, Label Based Access Control và cấu hình quản trị.
- [Grafana — Provisioning and secure JSON data](https://grafana.com/docs/grafana/latest/administration/provisioning/): sử dụng cách lưu credentials/secret settings phù hợp.

### Metrics, logs và traces

- [Prometheus — Data model](https://prometheus.io/docs/concepts/data_model/): labels và time series.
- [Prometheus — Metric and label naming](https://prometheus.io/docs/practices/naming/): quy ước tên và labels.
- [Grafana Loki — LogQL](https://grafana.com/docs/loki/latest/query/): log stream selectors và filters.
- [Grafana Tempo — TraceQL](https://grafana.com/docs/tempo/latest/traceql/): traces, spans và attributes.
- [OpenTelemetry — Handling sensitive data](https://opentelemetry.io/docs/security/handling-sensitive-data/): nguyên tắc kiểm soát dữ liệu nhạy cảm trong telemetry pipeline.

**Ghi nhớ:** **kiểm tra trước khi chia sẻ phải bao gồm cả dữ liệu, quyền và đường đi của liên kết**. Internal link không tự cấp quyền; externally shared dashboards và snapshots có thể tạo bề mặt công khai; CSV/PDF/PNG/JSON có thể tồn tại ngoài Grafana sau khi được gửi. Hãy rà **Prometheus labels, Loki logs, Tempo attributes, variables, annotations, exports và data links**, kiểm soát đúng tenant/source, thử bằng Viewer thật và chuẩn bị phương án thu hồi. Không coi filter, short link, hidden column hoặc việc snapshot bỏ query là cơ chế bảo mật. Một dashboard chỉ nên được chia sẻ khi nội dung và hình thức phân phối đều đã được phê duyệt theo phạm vi dữ liệu cho phép.
