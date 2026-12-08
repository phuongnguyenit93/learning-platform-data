# Xuất ảnh, PDF hoặc báo cáo theo ấn bản và dịch vụ hỗ trợ

> **Chương:** Chia sẻ và phân quyền  
> **Module:** OBSERVABILITY_VISUALIZATION_GRAFANA  
> **Phạm vi:** Thiết kế dashboard Grafana để truy vấn và trực quan hóa metrics, logs và traces từ Prometheus, Loki, Tempo hoặc nguồn tương thích. Người học sử dụng Explore, panels, variables, transformations, liên kết tín hiệu, phân quyền và provisioning. Bài học tập trung vào các cách xuất và phân phối thông tin từ Grafana: ảnh PNG, PDF, dữ liệu tải xuống và báo cáo theo lịch, đồng thời kiểm tra điều kiện ấn bản, gói dịch vụ, phiên bản và image rendering infrastructure.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **ảnh tĩnh**, **PDF**, **scheduled report**, **CSV/data export**, **dashboard URL** và **snapshot** theo mục đích sử dụng.
2. Giải thích vì sao xuất ảnh bằng renderer không đồng nghĩa hệ thống có tính năng tạo và gửi báo cáo PDF theo lịch.
3. Kiểm tra loại Grafana deployment, ấn bản, gói Cloud, giấy phép, phiên bản và plugin trước khi chọn quy trình chia sẻ.
4. Mô tả vai trò của Grafana image renderer, chế độ plugin hoặc remote rendering service, trình duyệt headless và đường callback vào Grafana.
5. Phân tích điều kiện để renderer tải được dashboard: datasource, xác thực, network, font, viewport, time range và resources.
6. Tạo yêu cầu xuất một panel hoặc dashboard có xác định biến, thời gian, quyền truy cập và đơn vị.
7. Đánh giá khi nào báo cáo PDF/scheduled email cần tính năng theo ấn bản/gói, và thiết kế phương án dự phòng khi không được hỗ trợ.
8. Phân biệt quyền đọc dashboard khi đang đăng nhập với khả năng người nhận mở file tĩnh đã gửi qua email.
9. Nhận diện các rủi ro về tenant isolation, dữ liệu nhạy cảm, external recipients, screenshots và data retention.
10. Kiểm tra các lỗi phổ biến: blank image, thiếu font tiếng Việt, query No data, timeout, Unauthorized, callback URL sai và report gửi nhầm khoảng thời gian.
11. Thiết kế bộ tiêu chí nghiệm thu cho ảnh/PDF/báo cáo, gồm chất lượng hiển thị, tính đúng dữ liệu, bảo mật và khả năng tái hiện.
12. Thực hành xuất artifact trong môi trường lab theo những capability thực sự có; đánh dấu BLOCKED/NOT APPLICABLE khi thiếu tính năng.

**Câu hỏi trung tâm:** “Cần chia sẻ điều gì, cho ai, ở thời điểm nào và dưới dạng nào — và Grafana đang triển khai có thực sự hỗ trợ cách xuất đó một cách an toàn, tái hiện được không?”

## 2. Sáu loại kết quả dễ bị gọi chung là “xuất dashboard”

Khi người dùng nói “export dashboard”, trước tiên xác định họ cần tệp ảnh, tài liệu, dữ liệu hay liên kết tới hệ thống đang chạy.

| Hình thức | Nội dung người nhận có | Có dữ liệu mới khi mở lại? | Năng lực cần kiểm tra |
|---|---|---|---|
| **URL/dashboard link** | Trang Grafana tương tác | Có, tùy query và time range | Quyền Grafana, datasource, network |
| **Ảnh PNG/JPEG** | Pixel của panel hoặc dashboard ở một thời điểm | Không | Trình duyệt chụp thủ công hoặc image renderer |
| **PDF** | Trang tài liệu có biểu đồ đã kết xuất | Không, trừ khi tạo lại | Browser Print to PDF hoặc reporting/PDF capability được hỗ trợ |
| **Scheduled report** | Thư định kỳ, link, file đính kèm hoặc nội dung report tùy cấu hình | Mỗi lần phát hành có thể dùng dữ liệu mới | Reporting feature theo edition/plan, scheduler và delivery |
| **CSV/data export** | Giá trị dữ liệu bảng/time series | Không; có thể phân tích tiếp | Panel/Explore download data và quyền truy vấn |
| **Snapshot** | Bản chụp dữ liệu/trạng thái dashboard theo cơ chế snapshot | Không tự cập nhật | Snapshot capability, chính sách bảo mật và lưu giữ |

**Các hình thức này không tương đương.** Ảnh/PDF có thể phù hợp báo cáo quản lý; CSV phù hợp xử lý số; URL tốt cho điều tra trực tiếp; snapshot có tác động bảo mật khác dashboard link được bảo vệ bằng đăng nhập.

### 2.1. Lựa chọn theo nhu cầu

| Nhu cầu | Lựa chọn hợp lý | Lưu ý |
|---|---|---|
| Đính kèm bằng chứng incident trong ticket | PNG panel hoặc PDF ngắn | Chốt khoảng thời gian tuyệt đối, ghi nguồn và thời điểm |
| Gửi SLO hàng tuần cho nhóm quản lý | Report PDF/email nếu edition hỗ trợ | Duyệt người nhận, lịch chạy, timezone và quyền |
| Người trực cần điều tra tiếp | Dashboard URL với variables/time | Không thay link bằng ảnh vì mất tương tác |
| Kiểm tra con số và tính toán bên ngoài | CSV/raw data export | Query, transformations, units và rounding |
| Tài liệu minh họa trong runbook | Ảnh đã che thông tin nhạy cảm | Ảnh chỉ mang tính thời điểm |
| Chia sẻ ra ngoài Grafana | Chỉ qua kênh được phê duyệt | Không mặc định dùng public snapshot |

### 2.2. Sản phẩm cuối phải nêu nguồn và thời gian

Một ảnh không có tên service, environment, time range hoặc timezone rất dễ bị hiểu sai. Báo cáo gửi đến người đọc cần trả lời được:

- Đây là dashboard/panel nào?
- Dữ liệu đến từ môi trường nào?
- Khi nào metric được truy vấn?
- Cửa sổ thời gian nào được dùng?
- Trạng thái No data, stale hoặc query error có xuất hiện không?
- Giá trị và đơn vị biểu diễn có ý nghĩa gì?

## 3. Ấn bản, gói dịch vụ và phiên bản quyết định khả năng xuất

Grafana được triển khai theo nhiều hình thức: tự quản trị, bản có tính năng doanh nghiệp, hoặc Grafana Cloud với các gói/dịch vụ khác nhau. Tên sản phẩm và quyền tính năng có thể thay đổi theo release.

**Không kết luận “Grafana nào cũng xuất PDF và gửi báo cáo định kỳ” chỉ vì trong một tài liệu hoặc video có nút Reporting.**

### 3.1. Ma trận định hướng

| Khả năng | Grafana tự quản trị thông thường | Grafana với reporting capability được cấp | Grafana Cloud |
|---|---|---|---|
| Dashboard link và quyền truy cập | Thường có | Thường có | Thường có |
| Chụp màn hình bằng trình duyệt người dùng | Có thể làm ở phía người dùng | Có thể làm | Có thể làm |
| Xuất ảnh do backend render | Cần kiểm tra/cấu hình image renderer và version | Cần renderer hoặc dịch vụ được tích hợp phù hợp | Phụ thuộc gói, khả năng managed service và môi trường |
| In thủ công ra PDF từ trình duyệt | Phụ thuộc trình duyệt/quyền | Có thể dùng | Có thể dùng |
| Tạo PDF report từ tính năng Grafana | Không nên mặc định có | Có thể có nếu license/cấu hình/phiên bản cho phép | Phụ thuộc gói/edition và tính năng đang cấp |
| Lập lịch và gửi report qua email | Không nên mặc định có | Có thể có nếu reporting/scheduler/delivery được hỗ trợ | Phụ thuộc gói và quyền |
| Export dữ liệu CSV | Có thể có ở panel/Explore tương ứng | Có thể có | Có thể có |
| Alert image attachments | Tùy renderer, notifier, rule và version | Tùy cấu hình | Tùy plan/config |
| Snapshot | Tùy capability và policy | Tùy capability và policy | Tùy capability và policy |

Bảng không phải một danh sách minimum versions hoặc cam kết entitlement. **Phải kiểm tra đúng bản Grafana, phiên bản, license/gói, plugin và tài liệu sản phẩm của deployment đang chạy** trước khi nghiệm thu.

### 3.2. Tính năng xuất ảnh khác reporting

- **Image rendering:** tạo raster image từ một panel hoặc dashboard qua trình duyệt tự động hoặc chế độ hỗ trợ.
- **Reporting:** quản lý biểu mẫu/nội dung, thời điểm tạo, file PDF/định dạng, danh sách người nhận và lịch gửi nếu tính năng tồn tại.
- **Notification images:** chèn/đính kèm ảnh minh họa vào cảnh báo theo khả năng của rule và contact point.

Một renderer hoạt động không tự biến bản Grafana OSS thành hệ thống scheduled reporting có đầy đủ quản trị lịch và email.

### 3.3. Cách ghi inventory capability

| Trường | Giá trị cần thu thập |
|---|---|
| Grafana deployment | Self-managed, licensed edition hoặc Cloud |
| Grafana version/build | Số phiên bản đầy đủ, không chỉ major |
| License/plan | Tên và trạng thái tính năng được cấp |
| Image renderer | Có/không; plugin, remote service hoặc managed |
| Renderer version | Phiên bản tương thích với Grafana server |
| Reporting UI/API | Có và người dùng được quyền hay không |
| Email/report delivery | SMTP hoặc dịch vụ delivery được hỗ trợ |
| Panel/dashboard export | Các menu thao tác thực tế |
| RBAC | Ai được đọc, tạo, sửa, gửi report |
| Datasource/plugin | Prometheus, Loki, Tempo và quyền từng nguồn |
| Limitations | Giới hạn kích thước, thời gian, số người nhận, lịch chạy |

### 3.4. Phân biệt “không có tính năng” với “không có quyền”

Một người Viewer có thể không nhìn thấy menu quản trị report dù sản phẩm có reporting. Cần kiểm tra đồng thời:

1. Feature có được cấp trong edition/plan không?
2. Feature có bật và cấu hình không?
3. Tài khoản đang dùng có role/permission phù hợp không?
4. Datasource cần render có quyền truy cập không?
5. License còn hợp lệ và deployment được hỗ trợ không?

Đừng nâng quyền người dùng lên Admin chỉ để kiểm thử nếu không thuộc quy trình lab được phê duyệt.

## 4. Trước khi xuất, xác định chất lượng dữ liệu

Một ảnh có thể rất đẹp nhưng phản ánh query sai hoặc dữ liệu cũ. Export chỉ là thay đổi cách trình bày, không phải phép kiểm định metric.

### 4.1. Checklist dữ liệu đầu vào

- Dashboard URL/UID đúng.
- Chọn đúng service, cluster, region, environment.
- Time range đã được xác định.
- Query Inspector không báo lỗi.
- Target Prometheus có mẫu mới.
- Loki/Tempo queries đang đọc đúng tenant nếu dùng.
- Units, thresholds và legends không gây hiểu sai.
- No data không bị zero-fill thành Healthy.
- Timezone được ghi rõ.
- Annotation hoặc deployment event có ngữ cảnh cần thiết.

### 4.2. Thời gian tương đối và tuyệt đối

Một ảnh “Last 1h” lúc 09:00 khác một ảnh “Last 1h” lúc 10:00. Với bằng chứng incident, nên chọn absolute range để tái hiện:

~~~text
From: 2026-12-08 09:00:00 UTC
To:   2026-12-08 10:00:00 UTC
Environment: lab
Service: checkout
Region: ap-southeast-1
~~~

Các giá trị chỉ minh họa; không liên quan dữ liệu production thật.

### 4.3. Dashboard có nhiều panels

Mỗi panel có thể query riêng và hoàn thành tại thời điểm hơi khác nhau. Khi report dài hoặc dashboard nặng, một số panel có thể render sau panels khác. Cần kiểm tra completion, timestamp và error states thay vì mặc định mọi panel là một ảnh chụp nguyên tử của toàn hệ thống.

## 5. Luồng tạo ảnh bằng Grafana image renderer

Image renderer thường sử dụng một trình duyệt tự động/headless để truy cập dashboard/panel, chạy giao diện và chụp ảnh. Tùy phiên bản và deployment, renderer có thể hoạt động theo plugin hoặc dịch vụ rendering độc lập; một số hình thức có thể thay đổi mức hỗ trợ/khuyến nghị theo thời gian.

~~~mermaid
sequenceDiagram
    participant User as Viewer hoặc hệ thống báo cáo
    participant Graf as Grafana server
    participant Render as Image rendering service
    participant Data as Datasource/backends
    User->>Graf: Yêu cầu tạo ảnh theo dashboard và context
    Graf->>Render: Gửi render job
    Render->>Graf: Truy cập callback URL và tải dashboard/panel
    Graf->>Data: Truy vấn Prometheus/Loki/Tempo
    Data-->>Graf: Dữ liệu và query status
    Graf-->>Render: Giao diện đã cập nhật
    Render-->>Graf: Ảnh PNG và trạng thái job
    Graf-->>User: Ảnh hoặc lỗi render
~~~

Đây là sơ đồ kiến trúc khái niệm. Cách query, xác thực và phân phối artifact phụ thuộc triển khai.

### 5.1. Ba điểm kỹ thuật thường bị nhầm

- **Grafana → renderer:** URL/dịch vụ để Grafana gửi yêu cầu render.
- **Renderer → Grafana:** callback/base URL mà Chromium trong renderer dùng để truy cập Grafana.
- **Grafana → datasource:** kết nối query tới Prometheus/Loki/Tempo; không đồng nghĩa renderer phải kết nối trực tiếp tới từng backend.

Renderer có thể render dashboard qua Grafana nhưng vẫn thất bại nếu callback URL không truy cập được từ container/service renderer.

### 5.2. Plugin image renderer

Một số phiên bản/triển khai hỗ trợ renderer như plugin. Cần kiểm tra:

- Plugin ID, phiên bản và compatibility requirement;
- Trạng thái cài đặt, quyền vận hành và plugin signing;
- Quy trình cập nhật;
- Chromium dependencies, fonts và OS/container support;
- Tài nguyên CPU/RAM;
- Khả năng được hỗ trợ trong phiên bản hiện tại.

Không mặc định plugin mode là cách tốt nhất hoặc còn được hỗ trợ trên mọi phiên bản.

### 5.3. Remote rendering service

Remote renderer là dịch vụ riêng mà Grafana gọi để tạo ảnh. Ưu điểm có thể gồm tách tài nguyên Chromium khỏi Grafana server và scale độc lập, nhưng cần:

- Network hai chiều cần thiết;
- Authentication token hoặc cơ chế bảo vệ tương đương;
- Callback URL Grafana từ renderer;
- Internal DNS và TLS;
- Resource/concurrency budget;
- Giám sát render failures;
- Quản lý images/versions phù hợp.

**Không mở renderer thành public endpoint không bảo vệ.**

### 5.4. Managed rendering

Ở một số dịch vụ managed/Cloud, nền tảng có thể cung cấp cơ chế kết xuất thay vì yêu cầu người dùng tự vận hành Chromium. Phải xem entitlement, cấu hình, giới hạn và UI thực tế. Không cố cài plugin vào dịch vụ managed nếu gói không cho phép.

## 6. Cấu hình rendering service: hiểu thay vì sao chép

Một deployment dùng remote renderer thường cần ít nhất đường từ Grafana tới renderer và đường callback ngược.

### 6.1. Mô hình cấu hình

Ví dụ **minh họa cấu trúc, không phải cấu hình production hoàn chỉnh**:

~~~ini
[rendering]
server_url = http://renderer.internal:8081/render
callback_url = http://grafana.internal:3000/
renderer_token = <MANAGED_SECRET>
~~~

Tên trường và cách cấu hình cần đối chiếu tài liệu chính thức của đúng Grafana/renderer version. Trong container, environment variables có thể được dùng để truyền các giá trị tương đương.

### 6.2. Giải thích từng địa chỉ

| Trường logic | Từ đâu truy cập | Dùng để làm gì |
|---|---|---|
| Renderer server URL | Grafana server | Gửi job tạo ảnh |
| Grafana callback URL | Renderer/headless browser | Tải dashboard/panel |
| Public Grafana URL | Trình duyệt người dùng | Mở trang từ bên ngoài |
| Datasource endpoint | Grafana server/backend plugin | Query telemetry |
| Renderer authentication | Grafana và renderer | Bảo vệ lời gọi render |

Một URL mở được từ laptop chưa chắc mở được từ container renderer. Trong Kubernetes hoặc Docker, localhost thường là chính container, không phải service khác.

### 6.3. Đừng dùng localhost sai ngữ cảnh

Ví dụ Grafana trong container A và renderer trong container B. Nếu cấu hình callback là localhost:3000, renderer có thể cố truy cập port 3000 **trong container B** và thất bại. Cần hostname mà renderer giải quyết được qua mạng nội bộ.

### 6.4. Reverse proxy và subpath

Nếu Grafana ở một subpath, ví dụ /grafana/, renderer có thể cần callback URL và Grafana root_url/serve_from_sub_path phù hợp. Kiểm tra redirect, cookies, TLS và URL rewriting.

### 6.5. Bí mật và authentication

Renderer token cần:

- Được tạo và lưu qua secret manager hoặc cơ chế bí mật được phê duyệt;
- Không ghi trực tiếp trong dashboard JSON hay ảnh;
- Không log công khai khi debug;
- Được rotate theo policy;
- Giới hạn đường truy cập renderer;
- Đồng bộ cấu hình giữa các bên có liên quan.

Không bỏ authentication chỉ để khắc phục lỗi Unauthorized.

### 6.6. Tránh các “fix” không an toàn

Không mặc định tắt TLS verification, mở anonymous admin, cho renderer chạy đặc quyền quá mức hoặc disable browser sandbox. Các thay đổi bảo mật lớn phải được review và chỉ thực hiện nếu được phép theo hướng dẫn hỗ trợ của nền tảng.

## 7. Renderer cần tài nguyên và font để tạo ảnh chất lượng

Trình duyệt headless có thể tiêu tốn CPU và RAM đáng kể, nhất là dashboard dài, nhiều panels hoặc nhiều truy vấn.

### 7.1. Các tài nguyên cần đo

- CPU và memory của renderer;
- Số render jobs đồng thời;
- Thời gian chờ trong queue;
- Thời gian khởi động Chromium;
- Thời gian tải dashboard;
- Query durations của panels;
- Dung lượng và kích thước ảnh;
- Tỷ lệ jobs timeout/error;
- Network latency tới Grafana;
- Số workers/replicas của rendering service.

### 7.2. Font tiếng Việt và ký tự đặc biệt

Nếu ảnh/PDF hiển thị dấu tiếng Việt thành hình vuông hoặc ký tự lỗi, kiểm tra:

- Font family của dashboard;
- Font được cài trong image renderer/browser host;
- Locale/encoding;
- Font fallback và Unicode coverage;
- Tên service, region và labels có ký tự đặc biệt;
- Cách PDF conversion nhúng/font raster hóa chữ.

Không “chữa” bằng cách bỏ dấu tiếng Việt trong dashboard trừ khi tổ chức có chuẩn hiển thị riêng.

### 7.3. Kích thước viewport

Một ảnh chụp viewport hẹp có thể:

- Ép panel xuống nhiều hàng;
- Cắt tên labels hoặc legend;
- Làm Table không hiện đủ cột;
- Co biểu đồ khiến threshold khó đọc;
- Tăng số trang PDF khi chuyển đổi.

Chọn resolution/aspect ratio phù hợp, kiểm tra cả desktop và file cuối. Tùy render capability, kích thước width/height có thể giới hạn hoặc thay đổi theo version.

### 7.4. Dashboard quá dài

Một dashboard với hàng chục panels có thể tạo ảnh cực cao, tốn tài nguyên và khó đọc. Với báo cáo quản lý, cân nhắc một dashboard/report-specific layout ngắn hơn gồm 5–10 panels trả lời câu hỏi cốt lõi thay vì cố đưa toàn bộ runbook dashboard vào một ảnh.

## 8. Xuất ảnh một panel: trường hợp phổ biến

Ảnh của một panel phù hợp với incident timeline, alert evidence hoặc slide tổng kết. Tuy nhiên đường thao tác phụ thuộc Grafana version, visualization và capability image rendering.

### 8.1. Quy trình thủ công có điều kiện

1. Mở dashboard và xác định time range, variables.
2. Kiểm tra panel query đang có dữ liệu.
3. Mở menu panel/Share/Export theo UI hiện có.
4. Nếu có tùy chọn render/export image, chọn và lưu ảnh.
5. Nếu không có, kiểm tra renderer/edition hoặc dùng ảnh chụp trình duyệt theo policy.
6. Xem ảnh đã lưu; không chỉ kiểm tra file tồn tại.
7. Đảm bảo title, units, timestamps và legend có thể đọc.
8. Redact giá trị nhạy cảm trước khi đưa vào ticket/tài liệu.

**Không giả định tất cả panels luôn có nút “Export PNG”.** Một số hình thức xuất là tính năng của UI, plugin hoặc renderer theo phiên bản.

### 8.2. Đặt tên file hữu ích

~~~text
checkout-error-ratio_prod_ap-southeast-1_2026-12-08T0900Z-1000Z.png
~~~

Tên file nên phản ánh service, environment và absolute range. Tránh ký tự đặc biệt khó dùng trên filesystem và không đưa PII vào filename.

### 8.3. Chú thích đi kèm ảnh

Nên ghi metadata ngoài ảnh hoặc trong caption:

| Trường | Ví dụ |
|---|---|
| Dashboard UID | checkout-overview |
| Panel | HTTP 5xx ratio |
| Data source | Prometheus prod |
| Query/window | 5-minute rate |
| From–to | 09:00–10:00 UTC |
| Exported at | 10:05 UTC |
| Variables | service=checkout, region=ap-southeast-1 |
| Notes | Query hợp lệ; dữ liệu mới tới 10:04 UTC |

Không cần phơi bày datasource URL nội bộ hay thông tin xác thực trong caption.

### 8.4. Ảnh tĩnh không có hover tooltip

Tooltip chi tiết và drill-down không còn tương tác. Nếu cần điều tra tiếp, đính kèm dashboard URL có quyền phù hợp cùng ảnh.

## 9. Xuất toàn dashboard dưới dạng ảnh

Ảnh cả dashboard hữu ích cho báo cáo ngắn nếu bố cục phù hợp. Đừng nhầm nó với việc export dashboard JSON.

### 9.1. Hai cách khác nhau

- Render server-side/managed khi tính năng được cung cấp;
- Chụp/in từ trình duyệt người dùng, vốn phụ thuộc viewport và quyền đăng nhập hiện có.

### 9.2. Bố cục cho ảnh

Một dashboard dùng cho vận hành có thể nhiều rows, collapsible sections và panels tương tác. Trước khi chụp:

- Mở các rows cần hiển thị;
- Chọn layout có thể đọc ở kích thước file cuối;
- Tránh legends bị tràn;
- Chỉnh panel title rõ ràng;
- Kiểm tra Table pagination/scroll position;
- Xem có panel đang Loading không;
- Đảm bảo không có overlay/menu che nội dung;
- Giữ time range hiện rõ hoặc ghi caption;
- Loại bỏ panels không liên quan nếu dùng bản report riêng.

### 9.3. Tránh dashboard bị cắt

Không suy rằng ảnh phần viewport bằng toàn dashboard. Nếu tính năng chỉ chụp phần đang hiển thị, hãy dùng cơ chế full-page có hỗ trợ hoặc chuyển sang PDF/report builder được cấp; luôn kiểm tra phần cuối dashboard có thực sự xuất hiện.

### 9.4. Không xuất ảnh “All services” bừa bãi

Variable All có thể tăng số series và thời gian render. Chọn scope theo nhu cầu người nhận; nếu phải xuất toàn bộ service, dùng layout/aggregation có giới hạn và benchmark.

## 10. PDF từ trình duyệt và PDF reporting có khác biệt

Một file có đuôi PDF chưa cho biết nó được tạo bằng tính năng nào.

### 10.1. Browser Print to PDF

Ở phía người dùng có trình duyệt, có thể sử dụng khả năng in ra PDF nếu policy cho phép:

1. Mở dashboard đã được cấp quyền.
2. Đặt absolute time range và variables.
3. Chọn bố cục browser thích hợp.
4. Dùng chức năng Print/Save as PDF của trình duyệt.
5. Kiểm tra pages, table clipping và font.
6. Lưu qua hệ thống được phê duyệt.

Ưu điểm: không đòi hỏi server có reporting scheduler. Giới hạn: không tự lập lịch, phụ thuộc trình duyệt/viewport/print CSS, trang có thể bị chia hoặc cắt không mong muốn.

### 10.2. PDF từ Grafana reporting feature

Khi edition/plan cho phép reporting, hệ thống có thể hỗ trợ chọn dashboard, định dạng, người nhận, lịch chạy hoặc tạo báo cáo theo yêu cầu. Tập tùy chọn cụ thể phụ thuộc Grafana release.

Ưu điểm có thể gồm:

- Layout nhất quán hơn theo cơ chế report;
- Tạo file ở phía dịch vụ;
- Lịch định kỳ;
- Email distribution;
- Template hoặc orientation/page options;
- Quản lý report definitions.

Không giả định tất cả các mục trên đều tồn tại hoặc được cấp trong mọi ấn bản.

### 10.3. PDF export và scheduled email không phải cùng một quyền

Một người dùng có thể được đọc dashboard nhưng không được tạo lịch báo cáo hoặc gửi email ra ngoài organization. Kiểm tra quyền riêng đối với reporting, recipient list, scheduling và file access.

### 10.4. So sánh phương án

| Phương án | Thao tác chính | Giới hạn cần nhớ |
|---|---|---|
| Browser Save as PDF | Người dùng in thủ công | Bố cục/viewport, không có lịch |
| Image → PDF thủ công | Chụp ảnh rồi đặt vào tài liệu | Chữ raster hóa, không còn tương tác |
| Grafana report/PDF feature | Tạo PDF theo feature được cấp | Edition, version, rendering, quyền, email |
| External reporting pipeline đã phê duyệt | Công cụ tổ chức quản lý tạo tài liệu | Phải tự vận hành auth, bảo mật, version, scheduler |

Không gán nhãn “Grafana built-in reporting” cho một script hoặc quy trình browser screenshot do nhóm tự xây.

## 11. Thiết kế bố cục PDF dễ đọc

PDF thường được đọc ở kích thước trang A4 hoặc Letter; layout dashboard desktop có thể không phù hợp.

### 11.1. Một báo cáo vận hành ngắn

~~~text
Trang 1: Mục tiêu + phạm vi
  - SLO / Availability
  - Request rate, 5xx, p95
  - Khoảng thời gian và environment

Trang 2: Phân tích thay đổi
  - Error breakdown theo service/region
  - Deployment annotations
  - Top dependencies

Trang 3: Điều tra sâu
  - Database pool/queue/timeout
  - Query latency và downstream errors
  - Link tới dashboard/runbook tương tác

Trang 4: Kết luận
  - Các quan sát
  - Giả thuyết/chứng cứ
  - Quyết định, owner và next actions
~~~

Đây là cấu trúc gợi ý; không phải format Grafana report tự động.

### 11.2. Ngăn cắt panel qua trang

Khi xuất:

- Kiểm tra orientation Portrait/Landscape;
- Giới hạn panels trên mỗi trang;
- Xem legend/table có rơi sang trang khác không;
- Giữ title đi cùng biểu đồ;
- Đặt font đủ lớn;
- Kiểm tra footer/page count và dashboard name nếu được hỗ trợ;
- Tránh xuất bảng dài hàng nghìn dòng thành PDF khó đọc.

### 11.3. Liên kết trong PDF

Tùy phương pháp tạo, links có thể còn clickable hoặc không. Không hứa rằng click vùng chart trong PDF sẽ mở Explore. Nếu cần navigation, cung cấp URL/text link rõ ràng và test ở PDF viewer đích.

### 11.4. Tiêu đề báo cáo phải nói rõ thời kỳ

Một báo cáo tên “Weekly Checkout Reliability” cần nêu tuần cụ thể, timezone, dữ liệu tính tới ngày nào và scope environment. Không đặt “Last 7 days” mà bỏ thời điểm phát hành khiến các lần đọc sau khó tái hiện.

## 12. Báo cáo theo lịch: hiểu đúng điều kiện hỗ trợ

Scheduled reporting thường liên quan đến tính năng được cấp theo edition/plan và quyền người dùng. Nó cần scheduler, renderer, lưu trữ tạm và cơ chế gửi.

### 12.1. Đầu vào của một report definition

| Thành phần | Nội dung |
|---|---|
| Tên report | Weekly Checkout Reliability |
| Dashboard UID | checkout-overview |
| Recipients | Nhóm email được phê duyệt |
| Frequency | Hằng tuần vào thời gian đã chọn |
| Timezone | Asia/Ho_Chi_Minh hoặc UTC theo policy |
| Time range | Tuần báo cáo hoặc relative window được kiểm tra |
| Variables | environment=prod, service=checkout |
| Format | PDF/attachment/inline tùy feature |
| Owner | Team observability |
| Access policy | Ai được tạo, sửa, xem, nhận report |
| Failure handling | Cách ghi lỗi render/delivery và retry |
| Retention | Thời hạn lưu file/email theo policy |

Không có những dữ kiện này thì một lịch báo cáo có thể tạo file đúng định dạng nhưng sai đối tượng hoặc sai khoảng thời gian.

### 12.2. Lịch chạy và timezone

Nếu report gửi lúc 09:00 thứ Hai giờ Việt Nam, khoảng “Last 7d” có thể kết thúc lúc 09:00 thứ Hai chứ không phải trọn tuần lịch. Muốn báo cáo tuần thứ Hai–Chủ nhật, kiểm tra tùy chọn calendar-based time range của phiên bản hoặc quy trình tạo mốc tuyệt đối.

Một lịch chạy quanh thời điểm đổi giờ mùa hè tại các timezone khác có thể khác UTC. Ghi rõ timezone và cách tính window.

### 12.3. Độ trễ ingest và đóng kỳ báo cáo

Nếu dữ liệu logs/metrics đến trễ, report tạo ngay khi kỳ vừa kết thúc có thể thiếu điểm cuối. Có thể chọn lịch phát hành sau thời gian đệm đã xác minh, hoặc ghi “data through” theo freshness. Không bịa rằng mọi dashboard được đồng bộ nguyên tử.

### 12.4. Kiểm tra người nhận

Phải kiểm tra danh sách email và nhóm phân phối được phê duyệt. File PDF tĩnh có thể tiếp tục tồn tại trong inbox ngay cả khi quyền Grafana của người nhận bị thu hồi sau đó.

### 12.5. Lịch chạy không tự sửa query

Nếu query trong dashboard bị thay đổi hoặc datasource mất, scheduler vẫn có thể tạo file lỗi/No data. Cần test report sau mỗi thay đổi dashboard, datasource và license.

## 13. Email/report delivery: thông tin nhạy cảm rời khỏi Grafana

Đây là rủi ro riêng của reporting so với dashboard link.

### 13.1. Dashboard URL yêu cầu xác thực; PDF gửi email có thể không

Khi người nhận có file PDF/PNG, họ có thể xem mà không cần truy cập Grafana. Việc xóa quyền xem dashboard không xóa file đã gửi.

Do đó cần:

- Xác định nhóm được phép nhận dữ liệu;
- Hạn chế external recipients;
- Áp dụng data classification;
- Redact PII/secrets;
- Xem xét mã hóa/kênh chia sẻ được phê duyệt;
- Chính sách lưu giữ và xóa;
- Kiểm soát forward/share và audit;
- Không đính kèm dữ liệu production nhạy cảm vào mailing list công khai.

### 13.2. Cơ chế gửi và lỗi cần theo dõi

- SMTP hoặc mail delivery integration;
- DNS/TLS/authentication tới mail service;
- Cấu hình sender/recipient;
- Attachment size limit;
- Retry behavior;
- Bounce/rejection;
- Quota/rate limits;
- Thời gian chạy report;
- Lịch báo cáo bị disable hoặc feature entitlement thay đổi.

### 13.3. Report job thành công chưa chắc email đến người nhận

Phân biệt:

1. Renderer tạo file thành công;
2. Reporting engine hoàn tất job;
3. Email service chấp nhận gửi;
4. Hộp thư người nhận nhận được;
5. Người nhận mở được file và dữ liệu đúng.

Mỗi tầng cần bằng chứng riêng nếu đây là báo cáo quan trọng.

## 14. Alert notification images: liên quan nhưng không phải báo cáo

Grafana Alerting ở các cấu hình được hỗ trợ có thể kèm hình ảnh minh họa panel trong thông báo, tùy edition, version, renderer, annotation liên kết và contact point.

### 14.1. Điều kiện khái niệm

- Alert rule có dashboard/panel context phù hợp;
- Image rendering đang hoạt động;
- Notification channel hỗ trợ ảnh hoặc link theo định dạng;
- Contact point được cấu hình;
- Quyền và tenant đúng;
- Không có dữ liệu nhạy cảm trong ảnh;
- Renderer có đủ tài nguyên khi nhiều alerts cùng fire.

### 14.2. Không suy rằng mọi notification đều có PNG

Một số contact points có thể chỉ hỗ trợ image URL, một số hỗ trợ attachment, một số không hỗ trợ ảnh. Chế độ và giới hạn có thể khác. Kiểm tra channel, rule và phiên bản, thay vì dùng report PDF feature để giải thích alert image.

### 14.3. Alert image khác snapshot theo lịch

Một ảnh alert là bằng chứng tại một trạng thái cảnh báo. Scheduled report là sản phẩm được phát hành theo lịch và scope khác. Không dùng ảnh alert như tài liệu thống kê tuần nếu nó không biểu diễn cả tuần.

## 15. Xuất CSV và dữ liệu panel

Khi mục tiêu là phân tích số liệu hoặc tái tính toán SLO, CSV có thể phù hợp hơn PDF.

### 15.1. CSV không phải dashboard image

CSV chứa các trường/time series/table rows, không chứa layout, màu, thresholds hoặc tương tác. Một panel có transformations có thể hiển thị giá trị khác raw query; tùy UI/version có thể có lựa chọn download raw data hoặc transformed data.

### 15.2. Quy trình rà soát CSV

1. Mở panel/Explore có dữ liệu.
2. Chọn thao tác Inspect/Data/Download nếu UI cung cấp.
3. Ghi rõ raw query hay transformed result.
4. Ghi time range và query parameters.
5. Kiểm tra timestamp timezone.
6. Kiểm tra đơn vị và kiểu số.
7. Kiểm tra missing/null values.
8. Lưu CSV theo phân loại dữ liệu được phép.

### 15.3. Ví dụ kiểm tra tính đúng

Một panel Prometheus có error ratio:

~~~promql
sum by (service) (
  rate(http_requests_total{status_code=~"5.."}[5m])
)
/
sum by (service) (
  rate(http_requests_total[5m])
)
~~~

Giá trị CSV có thể là 0.034 trong khi panel hiển thị 3.4%. Đó có thể là cùng đại lượng với unit formatting khác nhau, không nhất thiết là lỗi. Cần ghi rõ ratio và percent.

### 15.4. CSV cũng có rủi ro

Labels và log fields có thể chứa thông tin nhạy cảm. Không gửi CSV đầy đủ user IDs, hostnames nhạy cảm hoặc raw log content ngoài phạm vi được phép.

## 16. Dashboard snapshot không phải giải pháp thay thế mặc định cho PDF

Một số môi trường Grafana hỗ trợ tạo snapshot nhằm chia sẻ trạng thái/dữ liệu dashboard tại một thời điểm. Cơ chế, thời hạn và đường truy cập phụ thuộc deployment.

### 16.1. Snapshot có thể chứa dữ liệu tĩnh

Snapshot không tự cập nhật như dashboard live và có thể chứa dữ liệu đã được đưa vào artifact. Cần hiểu dữ liệu nào được lưu, ở đâu và ai có thể mở.

### 16.2. Rủi ro public snapshot

Public/external snapshot có thể được truy cập ngoài cơ chế dashboard RBAC thông thường. Không tạo public snapshot production khi chưa kiểm tra chính sách bảo mật, quy trình chấp thuận và loại dữ liệu bị đưa ra ngoài.

### 16.3. Snapshot không thay thế giao diện điều tra

Người trực cần query thời gian mới, filter service, drill-down Loki/Tempo thì dashboard URL có quyền là lựa chọn khác với snapshot. Một snapshot phù hợp chia sẻ kết quả cố định trong phạm vi cho phép.

## 17. Phân quyền: ai được xuất, xem, nhận và phân phối?

Xuất dữ liệu tạo ra một artifact có thể rời khỏi phạm vi kiểm soát tương tác của Grafana. Vì vậy role model phải phân biệt quyền **đọc** và quyền **phát hành**.

### 17.1. Các vai trò cần phân biệt

| Vai trò logic | Quyền nghiệp vụ cần cân nhắc |
|---|---|
| Dashboard Viewer | Xem dashboard và dữ liệu cho phép |
| Dashboard Editor | Thay panels/queries trong phạm vi được cấp |
| Reporting Creator | Tạo report definitions nếu feature/permission hỗ trợ |
| Reporting Scheduler/Admin | Quản lý lịch, recipients và delivery nếu được cấp |
| Datasource Administrator | Quản lý credential và data source policies |
| Security/Compliance reviewer | Duyệt phạm vi dữ liệu và external distribution |

Tên role/permission thật phụ thuộc Grafana edition/version và RBAC configuration. Bảng là mô hình trách nhiệm, không phải tên role cứng.

### 17.2. Không coi nút export là phép cho dữ liệu ra ngoài tự động

Nếu dashboard chứa thông tin production nhạy cảm, việc xuất và gửi có thể cần approval. UI cho phép tải ảnh không đồng nghĩa người dùng được phép forward file.

### 17.3. Viewer test

Nghiệm thu bằng user role mục tiêu:

- Mở được dashboard đã cấp;
- Query có dữ liệu đúng tenant;
- Có/không có menu export đúng theo policy;
- Không lộ datasource credentials;
- Không thể phát hành report tới người nhận ngoài quyền;
- File xuất không chứa thông tin vượt scope.

### 17.4. Datasource permissions khác folder permissions

Một người có quyền mở folder không nhất thiết có quyền truy vấn mọi Prometheus/Loki/Tempo datasource. Renderer có thể tải dashboard nhưng panel trả Unauthorized/No data. Cần kiểm tra cả hai.

## 18. Tenancy, variables và ranh giới dữ liệu

Một dashboard có biến tenant hoặc environment không đồng nghĩa ranh giới bảo mật được thực thi ở Grafana UI.

### 18.1. Ví dụ sai lầm

Một báo cáo được chạy với var-environment=prod và var-service=checkout, nhưng datasource chính đọc nhiều tenants và query thiếu tenant filter. File PDF có thể chứa dữ liệu ngoài phạm vi dự kiến.

### 18.2. Điều cần kiểm tra

- Organization và datasource tenant context;
- Quyền truy vấn backend;
- URL/datasource mapping khi render;
- Variables có giá trị thật;
- Không dùng All vô hạn;
- Query có selectors phù hợp;
- Log/trace filters dùng đúng tenant;
- Report recipient được phép xem toàn bộ kết quả.

### 18.3. Hành trình qua nhiều tín hiệu

Một dashboard Prometheus có link tới Loki/Tempo. Khi export thành ảnh/PDF, links có thể không còn tương tác. Nếu PDF chứa URL sang Explore, kiểm tra không lộ token, internal host nhạy cảm hoặc tenant query trái phép.

### 18.4. Service account cho automation

Nếu dùng automation được phê duyệt, service account chỉ có quyền cần thiết. Không dùng token Admin cá nhân lâu dài. Secrets phải được quản lý và rotate. API automation tạo report cần chính sách rate limiting và audit.

## 19. Giữ thời gian, timezone và variables khi xuất

Một trong những lỗi khó phát hiện là report đúng hình thức nhưng sai khoảng thời gian.

### 19.1. Absolute range cho incident

Khi lưu chứng cứ một incident:

~~~text
Dashboard UID: checkout-overview
Service: checkout
Environment: prod
Region: ap-southeast-1
From: 2026-12-08T09:00:00Z
To: 2026-12-08T10:00:00Z
Timezone displayed: UTC
Exported at: 2026-12-08T10:07:00Z
~~~

Ghi cả range và export time để tránh nhầm thời điểm dữ liệu.

### 19.2. Relative range cho report định kỳ

Với report hằng ngày, phải xác nhận “Last 24h” tính đến lúc nào. Nếu lịch chạy trễ hoặc report retry, cùng biểu thức relative có thể biểu diễn các cửa sổ khác nhau.

Nếu doanh nghiệp cần kỳ lịch cố định, kiểm tra cấu hình report time range/calendar capabilities hoặc sử dụng phương thức tạo absolute range được duyệt.

### 19.3. Timezone Việt Nam và UTC

Asia/Ho_Chi_Minh là UTC+07, không đổi giờ mùa hè. Khi so report nội bộ với telemetry timestamps UTC, ghi rõ múi giờ hiển thị và tránh lấy 00:00 local làm 00:00 UTC.

### 19.4. Variables single/multi/All

Một báo cáo có service=checkout khác service=All. Kiểm tra:

- Giá trị biến trước render;
- Query sau interpolation;
- Datasource variable;
- Multi-value regex matcher;
- Include All behavior;
- Kết quả trong file xuất;
- Phạm vi thông tin người nhận được phép nhận.

### 19.5. Dynamic dashboard state

Panel có row collapsed, table pagination, transformations hoặc dashboard variables phụ thuộc nhau có thể render khác tương tác của người dùng. Cần test đúng state xuất trong bản Grafana đang dùng.

## 20. Trạng thái No data, loading và query errors trong ảnh/PDF

Ảnh không phản ánh câu chuyện phía sau một panel trống. Phải kiểm tra tính đúng dữ liệu trước khi gửi.

### 20.1. Bốn trạng thái không thể đồng nhất

| Trạng thái | Ý nghĩa | Cách xử lý trước khi gửi |
|---|---|---|
| Zero hợp lệ | Có sample đo bằng 0 | Giữ nguyên; giải thích đơn vị |
| No data | Query không trả dữ liệu | Kiểm tra schema/time/permissions |
| Stale | Dữ liệu cũ hoặc Last not null | Hiển thị freshness và kiểm tra scrape |
| Query error | Lỗi datasource, timeout, syntax | Khắc phục hoặc ghi report failed |

### 20.2. Không phát hành PDF có panel lỗi mà không giải thích

Một báo cáo có 8 panels, trong đó 3 panels trống có thể gây hiểu sai. Nên định nghĩa acceptance criteria: bao nhiêu panels bắt buộc phải có dữ liệu, báo lỗi thế nào, có được gửi report partial không, ai nhận cảnh báo khi fail.

### 20.3. Data freshness

Với metrics, có thể dùng target health và sample timestamp. Với logs/traces, kiểm tra ingestion delay, retention và query result freshness. Renderer tải ảnh đúng nhưng datasource quá cũ vẫn làm báo cáo không đáng tin.

## 21. Troubleshooting renderer: phân tách đúng điểm lỗi

| Triệu chứng | Nguyên nhân thường gặp | Kiểm tra trước |
|---|---|---|
| Render endpoint không có | Feature/plugin/service chưa có hoặc version khác | Capability matrix và plugin logs |
| Request render timeout | Dashboard chậm, renderer thiếu resources, callback lỗi | Renderer logs, Grafana logs, query duration |
| Ảnh trắng hoặc trang đăng nhập | Callback URL, cookie/auth, proxy redirect | Browser access từ renderer tới Grafana |
| Render nhận 401/403 | Renderer auth token, dashboard/datasource RBAC | Token config, permissions, audit |
| Render nhận 404 | Sai dashboard UID, route/subpath hoặc panel ID | Canonical URL và UID |
| Ảnh thiếu panel | Viewport, collapsed row, render completion | Layout/state và render logs |
| Font tiếng Việt lỗi | Renderer host thiếu font | Fonts/locale của rendering image |
| Table bị cắt | Viewport/PDF layout/scroll | Kích thước và bố cục |
| Chỉ một số panels No data | Datasource mapping, query, permissions | Explore/query Inspector |
| Dashboard hoạt động browser, renderer không | Browser và renderer ở khác network/auth context | Callback, DNS, TLS, proxy |
| Chỉ lỗi khi nhiều jobs | Concurrency/memory/CPU/queue | Resource limits và metrics |
| Alert notification thiếu ảnh | Contact point/rule/renderer không hỗ trợ | Notification capability |
| Cloud report menu không có | Plan/role/feature chưa cấp | Entitlement, permissions |
| Email không đến | Mail service, recipient, quota, bounce | Reporting job và delivery logs |
| PDF sai time range | Relative time được giải quyết lúc chạy | Window/timezone/job execution |
| File chứa dữ liệu sai tenant | Query/datasource/role/scope | Tenant policy và filters |
| Report sau upgrade bị lỗi | Plugin/backend/edition behavior thay đổi | Version matrix, release notes, regression |

### 21.1. Trình tự điều tra đúng

1. Xác định loại chức năng: image rendering, reporting, print, CSV hay snapshot.
2. Xác minh feature được hỗ trợ và đã bật.
3. Kiểm tra Grafana server và renderer/plugin versions.
4. Mở dashboard trong UI với cùng role/time range/variables.
5. Chạy query trong Explore.
6. Kiểm tra renderer URL và callback network.
7. Kiểm tra logs và tình trạng CPU/RAM.
8. Kiểm tra quyền datasource và tenant.
9. Xác minh artifact cuối có dữ liệu.
10. Chạy lại smoke test với một dashboard nhỏ trong lab.

### 21.2. Bắt đầu từ một panel đơn giản

Nếu full dashboard render thất bại, thử một panel nhẹ với một Prometheus query ngắn trong lab. Nếu panel đơn giản vẫn lỗi, nguyên nhân có thể nằm ở rendering infrastructure. Nếu chỉ dashboard lớn lỗi, ưu tiên query cost, layout, timeout và resource budget.

## 22. Giám sát renderer và reporting pipeline

Hạ tầng tạo ảnh cũng là một dịch vụ cần vận hành. Một job lỗi có thể làm báo cáo hoặc alert mất ảnh ngay cả khi Grafana dashboard vẫn hoạt động.

### 22.1. SLI/SLO nội bộ cho rendering

Các chỉ số nên xem xét:

- Render success rate;
- Render job latency p50/p95;
- Queue wait;
- Jobs timed out;
- CPU/memory utilization;
- Chromium crashes;
- Callback HTTP errors;
- PDF generation failures;
- Scheduled job missed execution;
- Email delivery failures;
- Attachment size violations.

Metric names cụ thể tùy dịch vụ renderer/edition, nên kiểm tra exporter/monitoring thực tế.

### 22.2. Thử nghiệm sau thay đổi

Sau nâng cấp Grafana, renderer image, datasource plugin, proxy hoặc auth:

- Kiểm tra một panel PNG;
- Kiểm tra một dashboard dài;
- Kiểm tra font tiếng Việt;
- Kiểm tra callback qua proxy/subpath;
- Kiểm tra report PDF/lịch nếu được cấp;
- Kiểm tra email recipient test;
- Kiểm tra Viewer permissions;
- So time range/variables;
- Kiểm tra resource/latency.

### 22.3. Scale có kiểm soát

Không tăng số render workers liên tục khi backend metrics đang timeout. Renderer concurrency tăng có thể khiến Grafana và Prometheus phải phục vụ nhiều queries nặng đồng thời. Cần tổng ngân sách query và lịch phát hành tránh giờ cao điểm.

## 23. Thay thế khi không có scheduled reporting

Khi ấn bản không cung cấp báo cáo theo lịch, vẫn có phương án đáp ứng một phần nhu cầu, nhưng phải gọi đúng tên.

### 23.1. Phương án thủ công

- Chia sẻ dashboard URL có quyền;
- Dùng browser Print to PDF;
- Lưu PNG screenshot từ UI/browser nếu được phép;
- Tải CSV dữ liệu;
- Viết bản tóm tắt có links và screenshots đã redact.

Ưu điểm: ít phụ thuộc server feature. Giới hạn: thủ công, khó chuẩn hóa thời điểm phát hành và có sai sót con người.

### 23.2. Automation ngoài Grafana nếu tổ chức cho phép

Có thể xây quy trình tạo report riêng bằng công cụ/runner được phê duyệt, nhưng khi đó nhóm phải tự chịu trách nhiệm:

- Service account/RBAC;
- Browser/headless runtime hoặc report generator;
- Secret handling;
- Tính nhất quán time range;
- Recipient authorization;
- Email delivery;
- Logging/audit;
- Resource costs và retry;
- Kiểm thử sau Grafana upgrades;
- Quyền truy cập và bảo mật file.

Không mô tả đây là scheduled reporting built-in của Grafana nếu nó là giải pháp bên ngoài.

### 23.3. Không cố vượt giới hạn giấy phép

Nếu feature theo gói/edition chưa được cấp, không tìm cách vượt entitlement hoặc gọi API nội bộ không được hỗ trợ. Cần lựa chọn tính năng được cấp, nâng gói theo quy trình hoặc dùng workflow độc lập được phép.

## 24. Quy tắc thiết kế dashboard dành cho báo cáo

Dashboard dùng cho incident response và dashboard dành cho người nhận PDF có thể phục vụ hai mục tiêu khác nhau.

### 24.1. Ưu tiên câu hỏi rõ

Một report tốt có thể gồm:

- Availability và SLO;
- Request rate;
- Error ratio;
- p95/p99 latency;
- Phân rã theo region/service;
- Top dependencies;
- Ghi chú thay đổi hoặc incident;
- Nguồn dữ liệu và phạm vi thời gian;
- Đường dẫn tới dashboard để điều tra sâu.

Không cần đưa raw log lines hoặc toàn bộ traces vào PDF cho quản lý nếu không phục vụ quyết định.

### 24.2. Giữ panel titles giàu thông tin

“Latency” quá chung. “Checkout HTTP server p95 (5-minute window, seconds)” tốt hơn vì nói service, loại traffic, phép đo và đơn vị.

### 24.3. Giữ thông tin mà tooltip thường cung cấp

Người xem PDF không thể hover. Legend, color mapping, target/SLO threshold và annotations quan trọng cần có cách đọc trực tiếp.

### 24.4. Dùng Table có giới hạn

Nếu Table nhiều cột/hàng, hãy:

- Lọc scope;
- Hiển thị Top N với giải thích;
- Không lẫn Other vào tỷ lệ không cộng được;
- Bảo toàn nhóm service/region;
- Đặt units;
- Đưa dữ liệu đầy đủ vào CSV có kiểm soát nếu cần.

### 24.5. Tránh chồng quá nhiều hình thức báo cáo

Nếu dashboard có báo cáo tuần, PDF gửi mail và snapshot đồng thời, cần quản lý một source of truth cho queries. Không tạo ba bản cùng metric nhưng khác công thức, gây mâu thuẫn.

## 25. Ma trận lựa chọn phương thức xuất

| Tiêu chí | URL live | PNG thủ công | PDF thủ công | PDF/report theo dịch vụ | CSV |
|---|---|---|---|---|---|
| Đọc dữ liệu mới khi truy cập | Có | Không | Không | Không đối với file đã tạo | Không |
| Có interaction | Có | Không | Không hoặc rất giới hạn | Không hoặc rất giới hạn | Phân tích ngoài |
| Cần rendering service | Không, ngoài UI thường | Không bắt buộc nếu screenshot browser | Không bắt buộc nếu browser print | Tùy feature/cơ chế backend | Không bắt buộc |
| Có lịch gửi tự động | Không bản thân URL | Không | Không | Có nếu capability được cấp | Cần quy trình riêng |
| Có thể chia sẻ ngoài Grafana | Chỉ người có quyền | Có thể nếu policy cho phép | Có thể nếu policy cho phép | Có thể nếu policy cho phép | Có thể nếu policy cho phép |
| Dễ giữ time range | Có tham số | Phải kiểm tra | Phải kiểm tra | Phải cấu hình/test | Phải ghi metadata |
| Dễ kiểm tra lại query | Có Explore | Cần URL/metadata ngoài ảnh | Cần URL/metadata | Cần report metadata | Có thể cần query gốc |
| Nguy cơ dữ liệu tĩnh bị forward | Không như file đính kèm | Có | Có | Có | Có |

Một phương thức không “tốt nhất” tuyệt đối; chọn theo yêu cầu quyền, tính tương tác, lưu trữ và khả năng được cấp.

## 26. Lab: tạo ảnh/PDF và kiểm tra reporting capability

### 26.1. Điều kiện đầu vào

- Grafana lab có ít nhất một dashboard truy vấn Prometheus hoặc datasource tương thích;
- Có tài khoản Viewer và tài khoản được phép cấu hình nếu bài lab cần;
- Có thông tin Grafana version/edition và hình thức renderer;
- Có một panel Time series và một Table;
- Có dữ liệu lab không nhạy cảm;
- Nếu có Loki/Tempo, dùng để thử links nhưng không bắt buộc.

**Không gửi báo cáo chứa dữ liệu production tới địa chỉ thử nghiệm bên ngoài tổ chức.**

### 26.2. Bước A — Thu thập capability matrix

Điền các trường:

| Hạng mục | Kết quả |
|---|---|
| Grafana version/edition | Giá trị thực tế |
| Cloud plan/license | Theo quyền được phép xác minh |
| Renderer | Plugin/remote/managed/không có |
| Reporting UI | Có/không/không có quyền |
| PDF generation | Available/BLOCKED/NOT APPLICABLE |
| Scheduled email | Available/BLOCKED/NOT APPLICABLE |
| Dashboard image export | Available/BLOCKED |
| CSV export | Available/BLOCKED |
| Viewer role | Vai trò lab |
| Mail delivery | Có/không/không kiểm thử |

Nếu không có quyền xem license hoặc cấu hình, ghi BLOCKED: thiếu quyền xác minh, không đoán.

### 26.3. Bước B — Chuẩn bị dashboard đơn giản

Tạo dashboard lab:

- Tên: Checkout Report Lab;
- Scope: environment=lab, service=checkout;
- Time range: 1 giờ tuyệt đối;
- Panel 1: Request rate hoặc metric tương đương;
- Panel 2: Error ratio/latency nếu metric có thật;
- Panel 3: Table số liệu tổng hợp;
- Ghi UID dashboard.

Ví dụ PromQL nếu metric đã tồn tại:

~~~promql
sum by (service) (
  rate(http_requests_total{environment="lab"}[5m])
)
~~~

Nếu metric không tồn tại, dùng một metric lab có sẵn và ghi tên/semantics thật; không giả định data.

### 26.4. Bước C — Kiểm tra datasource và freshness

Mở Explore với cùng query, time range và role. Xác minh:

- Có samples mới;
- Không có query error;
- Unit requests/second hợp lý;
- Service filter đúng;
- No data không bị thay bằng zero giả;
- Query duration không quá lớn.

### 26.5. Bước D — Chụp một panel

Thử thao tác export image nếu capability có trong UI. Nếu không có, chọn browser screenshot theo policy.

Ghi:

- Method;
- Grafana version;
- Panel ID/title;
- File type;
- Resolution;
- Time range;
- Service/environment;
- Chất lượng fonts/legend.

**PASS:** tệp ảnh mở được và chứa đúng chart/labels/time range, không có thông tin nhạy cảm.

### 26.6. Bước E — Xuất PDF thủ công

Trong lab, dùng Print to PDF của trình duyệt nếu policy cho phép.

Kiểm tra:

- Bao nhiêu trang;
- Có cắt panel không;
- Table có đủ cột không;
- Font tiếng Việt;
- Legend;
- Title/service/time range;
- File mở được bằng PDF viewer.

**PASS:** PDF đọc được và dữ liệu nhất quán với dashboard tại thời điểm xuất.

### 26.7. Bước F — Thử server-side renderer nếu có

Chỉ khi renderer được triển khai/cấp:

1. Chọn panel nhẹ.
2. Kích hoạt render qua UI/workflow có hỗ trợ.
3. Kiểm tra ảnh tạo thành công.
4. So với browser screenshot.
5. Quan sát log/metrics của rendering job nếu được phép.
6. Thử role Viewer.
7. Thử Dashboard nhiều panels nếu phù hợp và an toàn tải.

Nếu thất bại, ghi log/triệu chứng mà không tắt các cơ chế bảo mật.

### 26.8. Bước G — Reporting theo lịch nếu được cấp

Nếu có reporting capability và quyền:

1. Tạo report lab;
2. Chọn dashboard UID và variables;
3. Chọn một lịch nhỏ/recipient nội bộ được phép;
4. Ghi timezone và time range;
5. Xem preview/test send nếu feature cung cấp;
6. Xác minh file và delivery;
7. Hủy/disable lịch lab khi kết thúc theo policy.

Nếu feature không có, ghi NOT APPLICABLE hoặc BLOCKED. Không tìm cách bật tính năng bằng cơ chế ngoài phạm vi.

### 26.9. Bước H — Thử lỗi có kiểm soát

Trong lab, chọn một panel thiếu metric hoặc một query hỏng không gây tải, xem renderer/PDF thể hiện No data và query error thế nào.

Không tắt datasource hoặc gây lỗi trên production chỉ để thực hành.

### 26.10. Bước I — Kiểm tra bảo mật

Với Viewer:

- Có mở được dashboard không?
- Có thể xuất artifact theo đúng policy không?
- Artifact có chứa tenant khác không?
- Có link/token/PII bị lộ không?
- Report recipient được giới hạn không?
- File được lưu ở đúng nơi không?

### 26.11. Bước J — Kết luận

Báo cáo:

- Phương thức có PASS;
- Phương thức BLOCKED/NOT APPLICABLE;
- Grafana edition/plan/version;
- Renderer deployment mode;
- Datasource và query;
- Time range/variables;
- Quyền của người xuất/nhận;
- Chất lượng file;
- Lỗi và phương án xử lý;
- Artifact retention/cleanup sau lab.

## 27. Case study: dashboard mở bình thường nhưng renderer trả ảnh trắng

### 27.1. Hiện tượng

Nhóm on-call mở dashboard Checkout từ laptop và thấy đầy đủ các panels. Nhưng hệ thống báo cáo tạo PNG trắng hoặc ảnh trang đăng nhập. Người dùng kết luận nhầm Grafana query lỗi.

### 27.2. Bối cảnh giả định

- Grafana chạy trong container A.
- Remote renderer chạy trong container B.
- Browser laptop truy cập Grafana qua https://grafana.example.com.
- Callback URL được cấu hình là http://localhost:3000/.
- Renderer cố truy cập localhost của chính container B.

### 27.3. Giả thuyết

- Callback URL không thể truy cập từ renderer.
- Reverse proxy redirect vào trang login.
- Renderer auth token không khớp.
- DNS/TLS/subpath sai.
- Rendering service không có fonts/resources.
- Dashboard quá nặng làm render timeout.
- Datasource permission khác với browser session.

### 27.4. Quy trình khắc phục

1. Đối chiếu Grafana logs và renderer logs.
2. Xác minh renderer service URL từ Grafana.
3. Xác minh callback URL từ network namespace của renderer.
4. Kiểm tra DNS/TLS/proxy redirects và authentication.
5. Kiểm tra dashboard/panel UID.
6. Thử một panel nhẹ.
7. Kiểm tra datasource query dưới quyền có hiệu lực.
8. Xác minh ảnh tạo ra có dữ liệu và labels.
9. Sửa cấu hình có review; không tắt bảo mật để né lỗi.
10. Chạy lại report smoke test.

### 27.5. Kết luận đúng mức

Nếu render một panel nhẹ vẫn ra trang đăng nhập và logs cho thấy callback redirect, nguyên nhân nhiều khả năng ở đường render authentication/callback, **không** ở PromQL. Hãy chứng minh bằng request/logs thực tế trước khi thay đổi cấu hình.

## 28. Case study: PDF gửi nhầm phạm vi dữ liệu

### 28.1. Hiện tượng

Một báo cáo tuần của dịch vụ checkout được gửi tới nhóm rộng. PDF hiển thị dữ liệu của cả production và staging vì variable environment=All được giữ từ dashboard mẫu. Người nhận tưởng report chỉ có production.

### 28.2. Nguyên nhân cần điều tra

- Report definition không pin variable environment;
- Multi-value/All được nội suy quá rộng;
- Query thiếu environment selector;
- Datasource trỏ vào tập dữ liệu nhiều environments;
- Preview chỉ được test với người tạo nhưng không test report job;
- Recipient list rộng hơn audience dự kiến;
- File không ghi rõ scope.

### 28.3. Cách khắc phục

1. Xác định người nhận và phạm vi dữ liệu đã lộ theo quy trình bảo mật.
2. Cập nhật report definition với environment=prod nếu policy yêu cầu.
3. Sửa query/variable để không vô tình mở All.
4. Chạy preview/test send với recipient nội bộ được phép.
5. Bổ sung scope trong title và metadata PDF.
6. Kiểm tra quyền datasource/tenant, không chỉ UI variable.
7. Cập nhật checklist báo cáo trước khi bật lại lịch.

### 28.4. Bài học

Một report PDF có thể vượt khỏi vòng kiểm soát RBAC của dashboard sau khi được gửi. Vì vậy tiêu chí “đúng dữ liệu, đúng người” quan trọng không kém tiêu chí “file tạo thành công”.

## 29. Ma trận nghiệm thu ảnh, PDF và reporting

| Test ID | Hạng mục | PASS khi |
|---|---|---|
| E-01 | Capability | Đã xác minh edition/plan/version/role |
| E-02 | Image renderer | Dịch vụ/plugin/managed mode đúng và được phép |
| E-03 | Callback connectivity | Renderer tải Grafana đúng host/subpath/auth |
| E-04 | Datasource mapping | Prometheus/Loki/Tempo đúng env/tenant |
| E-05 | Dashboard identity | UID và panel ID đúng |
| E-06 | Time range | Absolute/relative có ý nghĩa và tái hiện được |
| E-07 | Timezone | Múi giờ được ghi và dùng thống nhất |
| E-08 | Variables | Service, region, environment không bị mở rộng ngoài ý |
| E-09 | Metric semantics | Units, tỷ lệ và quantiles đúng |
| E-10 | Data freshness | Không dùng sample cũ như dữ liệu hiện tại |
| E-11 | No data/errors | Không che No data/query error |
| E-12 | PNG quality | Không bị cắt, fonts/legends đọc được |
| E-13 | PDF layout | Không chia/cắt panels khó hiểu |
| E-14 | Report schedule | Lịch và kỳ báo cáo đúng |
| E-15 | Email delivery | Test recipient nhận được file hợp lệ |
| E-16 | Recipients | Chỉ người được duyệt |
| E-17 | RBAC | Viewer/creator/report owner đúng permissions |
| E-18 | Tenancy | Không lộ dữ liệu ngoài scope |
| E-19 | Secrets/PII | Artifact và URLs đã rà soát |
| E-20 | Renderer load | Timeout/concurrency/resources trong giới hạn |
| E-21 | Failure handling | Có logs, retries/alerts khi job fail |
| E-22 | Retention | File được giữ/xóa theo policy |
| E-23 | Upgrade regression | Test lại sau đổi Grafana/plugin/renderer |
| E-24 | Runbook/link | Có đường quay lại dashboard live |
| E-25 | Cleanup | Lịch report thử nghiệm đã được xử lý |

Ghi PASS, FAIL, BLOCKED hoặc NOT APPLICABLE và bằng chứng. Một tệp PDF tồn tại trên đĩa chưa đủ chứng minh toàn bộ E-01 tới E-25 đạt.

## 30. Các sai lầm thường gặp

| Sai lầm | Vì sao nguy hiểm | Cách sửa |
|---|---|---|
| Đồng nhất image export với scheduled reporting | Có renderer không có nghĩa có scheduler | Kiểm tra edition/plan |
| Coi browser Print to PDF là built-in PDF report | Không có lịch/recipient management | Mô tả đúng quy trình |
| Chỉ test bằng Admin | Viewer/report role có thể lỗi | Test bằng role mục tiêu |
| Dùng localhost cho remote callback | Renderer truy cập container của chính nó | Dùng service DNS/network route hợp lệ |
| Tắt TLS/auth để render chạy | Mở lỗ hổng | Sửa network, token, certificate |
| Copy token vào dashboard JSON | Lộ secret | Secret management |
| Dùng All trong report nhạy cảm | Có thể lộ nhiều services/tenants | Pin scope, kiểm tra query |
| Gửi PDF tới mailing list rộng | File rời khỏi RBAC | Review recipients |
| Cho rằng xóa quyền Grafana xóa PDF đã gửi | File vẫn tồn tại ngoài hệ thống | Retention/compliance |
| Không ghi timezone | Hiểu sai kỳ báo cáo | Ghi UTC/local rõ |
| Dùng relative time khi tái hiện incident | Mỗi lần render khác window | Chọn absolute time |
| Không đọc file ảnh/PDF sau export | Có thể trắng, cắt, thiếu panel | Kiểm tra artifact trực quan |
| Thiếu font tiếng Việt | Nội dung khó đọc | Cài font phù hợp renderer |
| Render dashboard quá nhiều panel | Timeout và resource spike | Scope/layout chuyên cho report |
| Gửi báo cáo No data như Healthy | Che sự cố telemetry | Data freshness/error gates |
| Chỉ xem HTTP 200 của render job | Ảnh có thể sai dữ liệu | So query và artifact |
| Không theo dõi mail delivery | Report tạo xong nhưng không tới | Test job, mail logs và recipients |
| Không thử sau upgrade | Renderer/plugin có thể thay đổi | Regression E-01 đến E-25 |
| Xem snapshot như dashboard live | Dữ liệu tĩnh và có thể public | Dùng link có quyền khi cần live |
| Dùng PNG thay CSV để phân tích số | Mất giá trị gốc/độ chính xác | Xuất dữ liệu có metadata |

## 31. Bài tập tự đánh giá

### Bài tập A — Chọn hình thức

Một nhóm cần điều tra incident đang diễn ra, một nhóm khác chỉ cần xem SLO tuần đã kết thúc. Nhóm nào cần dashboard URL live, nhóm nào có thể dùng PDF? Hãy nêu ràng buộc về thời gian và quyền.

### Bài tập B — Edition và plan

Một Grafana self-managed hiển thị Time series nhưng không có menu Reporting. Có thể kết luận image renderer đã hỏng không? Cần kiểm tra tối thiểu những yếu tố nào?

### Bài tập C — Renderer network

Grafana trong container A, renderer trong container B. Callback URL là localhost:3000. Tại sao renderer có thể không tải được Grafana dù laptop mở bình thường?

### Bài tập D — Bí mật

Một người đề xuất gắn bearer token vào data link để renderer khỏi đăng nhập. Vì sao không an toàn? Đề xuất cách quản lý xác thực đúng.

### Bài tập E — Time window

Báo cáo gửi thứ Hai 09:00 giờ Việt Nam với Last 7d. Có chắc dữ liệu là trọn tuần thứ Hai–Chủ nhật không? Cần xác minh điều gì?

### Bài tập F — Ảnh sai scope

Một ảnh panel “Checkout errors” được tạo với service=All. Vì sao người xem có thể bị dẫn đến kết luận sai? Cần bổ sung metadata nào?

### Bài tập G — PDF cắt bảng

PDF có Table gồm 30 cột, các cột cuối không hiển thị. Nêu ba cách cải thiện bố cục hoặc dùng CSV đúng mục đích.

### Bài tập H — Fonts

Một PNG có tiêu đề tiếng Việt bị thiếu dấu. Bạn kiểm tra font ở laptop người dùng hay ở renderer trước? Vì sao?

### Bài tập I — Alert image

Contact point nhận alert text nhưng không có ảnh. Hãy liệt kê những dependency cần kiểm tra trước khi gọi đây là lỗi reporting.

### Bài tập J — Quyền chia sẻ

Một PDF được gửi cho người ngoài nhóm, sau đó quyền dashboard của họ bị thu hồi. PDF có tự biến mất khỏi hộp thư không? Hệ quả đối với quy trình bảo mật là gì?

### Bài tập K — No data

Report có ba panels No data nhưng tổng quan hiển thị màu xanh. Hãy đề xuất acceptance rule không phát hành báo cáo gây hiểu lầm.

### Bài tập L — Hiệu năng

Một dashboard 40 panels dùng refresh 5 giây, nhiều selectors All. Tạo báo cáo cho 200 recipients cùng giờ có thể gây vấn đề gì? Làm sao giảm tải?

### Bài tập M — Browser PDF và reporting

So sánh browser Print to PDF với báo cáo PDF được cấp theo ấn bản trên các trục: scheduling, rendering, recipients, audit, layout và quyền.

### Bài tập N — CSV

CSV từ PromQL có giá trị error ratio 0.037 nhưng ảnh panel hiển thị 3.7%. Có nhất thiết là mâu thuẫn không? Cần kiểm tra format/unit nào?

### Bài tập O — Test end-to-end

Viết một biên bản gồm dashboard UID, service, environment, from/to, Grafana version, renderer mode, file type, kết quả Viewer test và bằng chứng dữ liệu đúng.

## 32. Checklist cuối trước khi chia sẻ

- [ ] Đã chọn đúng hình thức: URL, image, PDF, scheduled report, CSV hoặc snapshot.
- [ ] Đã xác minh Grafana edition/plan, version và quyền tính năng.
- [ ] Đã ghi image renderer mode và version nếu dùng.
- [ ] Đã xác minh callback/network/auth giữa renderer và Grafana.
- [ ] Không sửa cấu hình bảo mật tùy tiện để render thành công.
- [ ] Đã kiểm tra Grafana datasource UID và tenant scope.
- [ ] Dashboard UID và panel ID đúng.
- [ ] Service, environment, region và variables đúng.
- [ ] Time range và timezone được chốt, có metadata.
- [ ] Query không báo lỗi.
- [ ] Metric units và calculations đúng.
- [ ] Data freshness được kiểm tra.
- [ ] No data, stale, zero và query error được phân biệt.
- [ ] Artifact không bị cắt chart, legend, table.
- [ ] Font tiếng Việt và ký tự đặc biệt đọc được.
- [ ] PDF pages/layout hợp lý.
- [ ] Report schedule sử dụng kỳ đúng.
- [ ] Recipient list được duyệt.
- [ ] Email/test delivery được xác nhận.
- [ ] File tĩnh được bảo vệ theo data classification.
- [ ] Không có PII, passwords, API keys hoặc tokens trong file/URL.
- [ ] Viewer/report creator đúng RBAC.
- [ ] Không lộ dữ liệu ngoài tenant hoặc environment.
- [ ] Renderer resource/concurrency trong budget.
- [ ] Có theo dõi render/report/mail failures.
- [ ] Có retry/escalation khi báo cáo không được gửi.
- [ ] Có retention/cleanup policy.
- [ ] Có dashboard URL/runbook để điều tra tiếp.
- [ ] Đã test sau upgrade hoặc thay đổi plugin.
- [ ] Các tính năng không có được ghi BLOCKED/NOT APPLICABLE, không giả định đã hỗ trợ.

## 33. Ghi nhớ

**Chia sẻ dashboard Grafana có nhiều hình thức, nhưng mức hỗ trợ không đồng nhất.** Dashboard URL giữ tương tác và quyền Grafana; ảnh PNG và PDF là bằng chứng tĩnh; CSV giữ giá trị dữ liệu để phân tích; snapshot mang chính sách chia sẻ và lưu giữ riêng; scheduled report chỉ dùng được khi ấn bản/gói, phiên bản, role và dịch vụ liên quan thực sự hỗ trợ.

Với server-side image rendering, phải kiểm tra plugin/remote/managed renderer, callback network, xác thực, tài nguyên Chromium, fonts và quyền datasource. Với PDF/reporting, phải kiểm tra phương thức tạo, bố cục, lịch, người nhận, kỳ dữ liệu và email delivery. Luôn xác minh artifact cuối hiển thị **đúng dữ liệu, đúng thời gian, đúng service và đúng đối tượng được phép nhận**, phân biệt No data với zero và lưu URL dashboard để người đọc có thể quay lại điều tra khi được cấp quyền.
