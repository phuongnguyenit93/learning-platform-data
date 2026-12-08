# Dùng Text và Dashboard list để tạo ngữ cảnh cùng điều hướng

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích vì sao một dashboard Grafana cần **ngữ cảnh và lối điều hướng** bên cạnh các biểu đồ metrics, logs, traces.
- Sử dụng **Text panel** để ghi mục tiêu dashboard, ý nghĩa chỉ số, phạm vi dữ liệu, hướng dẫn xử lý sự cố, liên kết runbook và các lưu ý về chất lượng telemetry.
- Dùng **Dashboard list panel** để dẫn người dùng đến các dashboard liên quan thông qua tìm kiếm, folder, tags, danh sách starred hoặc recently viewed theo khả năng của phiên bản.
- Phân biệt Dashboard list với **dashboard links**, **panel links** và **data links**; lựa chọn cách điều hướng cho đúng nhiệm vụ.
- Thiết kế một trang “cửa vào observability” có cấu trúc, dễ sử dụng, không lộ dữ liệu nhạy cảm và không tạo cảm giác sai về quyền truy cập.
- Kiểm tra đường liên kết, time range, dashboard variables, UID, permissions và hành vi sau khi dashboard được quản lý bằng provisioning.

## 1. Dashboard không chỉ là nơi đặt biểu đồ

Khi vận hành hệ thống, người xem dashboard thường cần trả lời ba câu hỏi theo thứ tự:

1. **Tôi đang nhìn dữ liệu của hệ thống và môi trường nào?**
2. **Các số liệu này có nghĩa gì và khi bất thường thì cần làm gì?**
3. **Tôi phải mở màn hình nào để điều tra sâu hơn?**

Một Time series có thể chỉ ra tỷ lệ HTTP 5xx tăng, một Stat có thể báo p95 latency cao, nhưng không tự giải thích **định nghĩa lỗi**, **SLO**, **đơn vị**, **người chịu trách nhiệm** hoặc **đường tới logs và traces**. Dashboard cũng có thể chứa nhiều liên kết nhưng không cho người dùng biết nên mở liên kết nào trước.

Grafana cung cấp hai loại visualization hữu ích cho tình huống này:

- **Text panel:** trình bày nội dung giải thích và hướng dẫn do người thiết kế biên soạn, thường ở dạng Markdown hoặc chế độ nội dung khác được phiên bản hỗ trợ.
- **Dashboard list panel:** liệt kê các dashboard mà người dùng có thể tìm hoặc mở theo cách lọc/danh sách được cấu hình.

Chúng không thay thế query PromQL/LogQL/TraceQL, nhưng giúp biến các panel rời rạc thành **một luồng ra quyết định**. Trong module thiết kế dashboard Grafana cho Prometheus, Loki, Tempo, đây là lớp giao diện nối từ *tín hiệu* tới *hành động*.

## 2. So sánh Text panel và Dashboard list

| Khía cạnh | Text panel | Dashboard list panel |
| --- | --- | --- |
| **Mục đích** | Giải thích, hướng dẫn, mô tả ngữ cảnh | Tìm và mở các dashboard liên quan |
| **Dữ liệu chính** | Nội dung do người thiết kế nhập | Metadata dashboard trong Grafana mà người dùng được phép thấy |
| **Thường hiển thị** | Mô tả SLI/SLO, runbook, lưu ý, links, quy trình | Danh sách dashboard theo search/tags/folder hoặc nhóm cá nhân hóa |
| **Tính động** | Chủ yếu là nội dung tĩnh; một số chế độ hỗ trợ biến dashboard | Kết quả thay đổi theo dashboard tồn tại, metadata, quyền và người xem |
| **Khi nào chỉnh** | Khi định nghĩa chỉ số, quy trình, owner hoặc link thay đổi | Khi chiến lược tìm kiếm/tags/folders hoặc cấu hình list thay đổi |
| **Không làm được** | Không tự chạy runbook hoặc bảo đảm telemetry khỏe | Không thay thế nội dung hướng dẫn, không tự cấp quyền dashboard |

Một cấu trúc phù hợp cho trang chủ observability:

~~~mermaid
flowchart TD
    A["Trang tổng quan Observability"] --> B["Text: phạm vi, SLO, cảnh báo và runbook"]
    A --> C["Metrics: Error rate, traffic, latency"]
    A --> D["Dashboard list: các dashboard liên quan"]
    C --> E["Explore Prometheus: kiểm chứng truy vấn"]
    D --> F["Dashboard checkout chi tiết"]
    D --> G["Dashboard logs và traces"]
    F --> H["Explore Loki: log theo thời gian/service"]
    G --> I["Explore Tempo: truy vấn và trace ID"]
    B --> J["Runbook và kênh liên hệ on-call"]
~~~

Điều quan trọng là **người sử dụng biết khi nào đọc hướng dẫn, khi nào so chỉ số, khi nào chuyển sang trang chi tiết**. Không nên thêm Text hoặc Dashboard list chỉ để lấp chỗ trống trong bố cục.

## 3. Những thông tin cần đặt vào Text panel

Text panel hữu ích nhất khi nội dung giúp người xem **diễn giải biểu đồ chính xác** hoặc thực hiện **hành động kế tiếp**.

### 3.1. Bối cảnh về hệ thống và phạm vi

Một đoạn giới thiệu ngắn nên nêu:

- Dịch vụ: ví dụ `checkout`.
- Môi trường: `production`, `staging` hoặc biến đang được chọn.
- Data sources: Prometheus cho metrics, Loki cho logs, Tempo cho traces (nếu đã cấu hình).
- Khoảng quan sát: dashboard time picker; nếu một panel có override time range thì ghi rõ.
- Đối tượng dùng: người trực on-call, SRE, developer hay nhóm vận hành liên quan.

Ví dụ:

~~~markdown
### Checkout – Production

Trang này theo dõi **traffic**, **HTTP 5xx rate** và **p95 latency**
của checkout trong khoảng thời gian đang chọn.

**Nguồn:** metrics từ Prometheus; dùng các trang chi tiết hoặc Explore
để kiểm tra logs trong Loki và traces trong Tempo.

**Lưu ý:** "No data" không đồng nghĩa "không có lỗi".
~~~

Đây là văn bản minh họa; trong hệ thống thật, không khẳng định dữ liệu thuộc production chỉ vì Text panel ghi như vậy. Phải đối chiếu UID data source, variables và labels của truy vấn.

### 3.2. Định nghĩa chỉ số và đơn vị

Một bảng nhỏ giúp người xem tránh nhầm **số lỗi**, **tốc độ lỗi** và **tỷ lệ lỗi**:

| Chỉ số | Ý nghĩa cần giải thích | Không được nhầm với |
| --- | --- | --- |
| Requests/s | Số request trung bình mỗi giây theo cửa sổ tính tốc độ | Tổng số requests của toàn khung dashboard |
| HTTP 5xx/s | Tốc độ request có status 5xx | Tỷ lệ HTTP 5xx phần trăm |
| HTTP 5xx rate (%) | Tỷ lệ 5xx trên tổng request cùng scope/cửa sổ | Số request thất bại tuyệt đối |
| p95 latency | Ước lượng percentile 95 của thời gian xử lý theo metric/histogram | Latency trung bình |
| Log lines containing timeout | Số dòng log khớp bộ lọc từ Loki | Số request timeout duy nhất |
| Trace duration | Thời lượng một trace hoặc span được lưu | Một SLO toàn bộ request khi traces có sampling |

Text panel chỉ nên tóm tắt những định nghĩa cần thiết. Tài liệu dài về phương pháp SLO có thể đặt ở runbook/wiki; một liên kết dễ truy cập thường hiệu quả hơn một khối văn bản khổng lồ.

### 3.3. Runbook và quy trình phản ứng sự cố

Người trực cần một đoạn ngắn trả lời **“Bước tiếp theo là gì?”**. Ví dụ:

~~~markdown
### Khi HTTP 5xx tăng

1. Xác nhận **environment**, **service**, time range và UID data source.
2. So Error rate (%) với Requests/s để đánh giá tác động.
3. Mở dashboard checkout chi tiết, khoanh vùng route/instance.
4. Mở logs của cùng thời gian trong Loki.
5. Nếu log có trace ID, mở trace trong Tempo để xem các spans.

Runbook: [Hướng dẫn điều tra checkout](https://docs.example.invalid/runbooks/checkout)
~~~

Địa chỉ `docs.example.invalid` chỉ là **placeholder để minh họa cú pháp link**, không phải trang nội bộ thực. Khi dùng thật, thay bằng URL đã xác nhận được phép chia sẻ và truy cập. Nội dung runbook nên do đội có trách nhiệm duy trì; Text panel chỉ nêu tóm tắt và đường dẫn.

### 3.4. Thông tin giới hạn và chất lượng dữ liệu

Không nên bỏ qua:

- Metric có thể trễ do scrape hoặc remote write.
- Traces có thể bị sampling; không phải request nào cũng có trace.
- Log streams phụ thuộc labels, tenant và thời gian lưu.
- Query hiển thị “No data” có thể do thời gian/nhãn/nguồn sai, không phải hệ thống hoàn toàn bình thường.
- Một SLO dùng cửa sổ xác định; màu xanh/vàng/đỏ của panel không tự là cảnh báo chủ động.

**Ngữ cảnh hữu ích là ngữ cảnh giúp người dùng không kết luận vượt quá bằng chứng.**

## 4. Soạn Text panel bằng Markdown

Ở những phiên bản Grafana hỗ trợ Text visualization, trình soạn thường cung cấp **Markdown mode** và có thể có **HTML hoặc Code mode**. Tên tab và khả năng cụ thể phụ thuộc phiên bản, cấu hình bảo mật và plugin.

Đối với tài liệu vận hành, **Markdown** thường là lựa chọn khởi đầu tốt vì:

- Dễ đọc, chỉnh sửa, review và lưu trong dashboard-as-code.
- Có heading, đoạn văn, bảng, danh sách, liên kết và nhấn mạnh.
- Ít phụ thuộc vào HTML/CSS tùy biến và chính sách sanitization.
- Phù hợp với nội dung ngắn được người vận hành dùng trong dashboard.

### 4.1. Cấu trúc khuyến nghị

Một Text panel hữu ích thường có bốn phần:

~~~markdown
### 1. Mục đích
Theo dõi lỗi và độ trễ checkout để nhận diện ảnh hưởng tới người dùng.

### 2. Phạm vi
Service: checkout
Environment: production
Thời gian: theo time picker chung của dashboard

### 3. Cách diễn giải
- HTTP 5xx rate (%) tính trên tổng requests cùng phạm vi.
- p95 latency là percentile, không phải trung bình.
- No data cần được xác minh riêng.

### 4. Khi bất thường
Mở dashboard chi tiết và runbook; sau đó tìm logs, trace ID liên quan.
~~~

Không cần đưa toàn bộ nội dung khóa học vào một Text panel. Với màn hình trực, phần hướng dẫn chính nên có thể đọc nhanh mà không phải cuộn qua nhiều đoạn dài.

### 4.2. Dùng tiêu đề và bảng vừa đủ

Text panel không phải nơi tái tạo cả một tài liệu kỹ thuật:

| Nên | Không nên |
| --- | --- |
| Một heading nêu rõ đối tượng | Nhiều heading mơ hồ như “Info”, “Notes”, “Other” |
| 2–5 câu giải thích phép đo chính | Chép nguyên nhiều trang tài liệu API |
| Bảng 2–4 cột mô tả đơn vị | Bảng rất rộng gây cuộn ngang khi xem trên laptop |
| Link runbook có tên hành động | Dán hàng loạt URL trần không giải thích |
| Ghi owner và ngày/quy trình kiểm tra khi có | Văn bản lỗi thời không ai chịu trách nhiệm |

### 4.3. HTML và vấn đề an toàn

Một số hệ thống cho phép HTML trong Text panel, nhưng Grafana thường có các giới hạn sanitization/security theo cài đặt. **Không nên giả định HTML tùy ý hoặc JavaScript nhúng luôn được chạy**. Không tìm cách tắt các cơ chế bảo vệ để nhúng script, biểu mẫu đăng nhập hoặc nội dung không đáng tin cậy vào dashboard.

Rủi ro thường gặp:

- Chèn liên kết tới trang giả mạo hoặc miền không được phê duyệt.
- Nhúng URL có bearer token, cookie, API key hoặc thông tin riêng tư trong query string.
- Chèn HTML/CSS phụ thuộc phiên bản làm vỡ layout.
- Dùng nội dung không được kiểm soát có thể làm người xem hiểu sai hoặc gặp rủi ro XSS nếu cấu hình không an toàn.

Ưu tiên Markdown và liên kết tới hệ thống tài liệu nội bộ có phân quyền. Nếu tổ chức cần HTML phức tạp, thực hiện review bảo mật và kiểm chứng trên phiên bản Grafana đang dùng.

## 5. Dashboard variables trong nội dung và đường liên kết

Dashboard thường có variables như `service`, `environment`, `cluster`. Text panel có thể hỗ trợ nội suy biến ở những chế độ hoặc phiên bản tương ứng; cần kiểm tra khả năng của visualization thực tế.

Ví dụ minh họa cách đề cập biến:

~~~markdown
**Dịch vụ đang chọn:** $service
**Môi trường đang chọn:** $environment
~~~

Nếu Grafana nội suy biến trong Text panel theo chế độ đang dùng, kết quả có thể hiển thị:

~~~text
Dịch vụ đang chọn: checkout
Môi trường đang chọn: production
~~~

Nếu text không được nội suy mà vẫn hiển thị chuỗi `$service`, hãy kiểm tra cú pháp, chế độ nội dung và khả năng của phiên bản, không tự cho rằng panel đã mang đúng ngữ cảnh. Ngay cả khi biến được nội suy thành “production”, backend vẫn cần được kiểm tra rằng query thật sự lọc đúng production.

### 5.1. Truyền context khi mở dashboard khác

Một link đến dashboard khác có thể kèm **time range** và các giá trị variable dưới dạng query parameters được Grafana hỗ trợ. Ví dụ minh họa URL dạng tương đối:

~~~text
/d/checkout-detail/checkout-detail?from=now-1h&to=now&var-service=checkout&var-environment=production
~~~

Trong đó:

- `checkout-detail` ở phần `/d/...` là UID **minh họa**, không phải UID được bảo đảm tồn tại.
- `from`, `to` chỉ rõ khoảng thời gian được đưa vào link ở ví dụ.
- `var-service`, `var-environment` phải khớp **tên variable được khai báo ở dashboard đích**.
- URL tương đối còn phụ thuộc cách triển khai Grafana, reverse proxy/subpath và cách điều hướng; không mặc định copy vào mọi hệ thống là hoạt động.

Đặc biệt, link này chứa khoảng tương đối `now-1h`, **không tự giữ chính xác khoảng tuyệt đối đang chọn ở dashboard nguồn**. Khi mục tiêu là tiếp tục điều tra tại đúng phút xảy ra sự cố, hãy dùng cơ chế chuyển time range/context của Grafana phù hợp với phiên bản, hoặc tạo link được nội suy từ thời gian hiện tại một cách có kiểm chứng.

### 5.2. Phân biệt truyền biến và phân quyền

Variable trên URL là **ngữ cảnh chọn dữ liệu**, không phải chứng cứ cấp quyền. Người nhận link vẫn cần:

1. Quyền xem dashboard đích.
2. Quyền Grafana sử dụng data source được gọi.
3. Quyền backend theo tenant hoặc dataset mà credential thực sự cho phép.

Đổi query parameter `var-environment=production` không tạo quyền truy cập production nếu hệ thống phân quyền đã được cấu hình đúng.

### 5.3. Đảm bảo link không đưa người dùng đi sai môi trường

Một Text panel có chữ “Logs Production” nhưng link tới dashboard logs staging vẫn gây nhầm lẫn. Khi đổi tên hoặc di chuyển dashboard, kiểm tra UID, URL, variable names và quyền thay vì chỉ sửa nhãn hiển thị.

Nếu dashboard đích không có variable `service`, việc truyền `var-service` có thể không có tác dụng như dự kiến. Cần mở link thật và xác nhận tiêu đề, bộ lọc và dữ liệu đầu ra.

## 6. Dashboard list panel hoạt động như thế nào?

**Dashboard list** là visualization dùng để hiển thị các đường dẫn tới dashboard khác. Thay vì tự viết từng URL trong Markdown, người thiết kế cấu hình những tiêu chí mà danh sách sẽ sử dụng để chọn dashboard.

Ví dụ: người trực mở trang “Observability – Overview” và thấy:

~~~text
Dashboards liên quan
  Checkout – Service overview
  Checkout – API details
  Checkout – Logs and traces
  Payments – Dependency health
~~~

Danh sách trên chỉ minh họa ý tưởng. Nội dung thực tế phụ thuộc những dashboard tồn tại, metadata (tên, tags, folder), điều kiện tìm kiếm và **quyền của người dùng đang xem**.

### 6.1. Những nguồn danh sách thường gặp

| Cách chọn | Ý nghĩa | Khi nào hữu ích |
| --- | --- | --- |
| **Search** | Tìm dashboard theo tên/điều kiện tìm kiếm hoặc bộ lọc được hỗ trợ | Trang danh mục cho một service/team |
| **Tags** | Lọc các dashboard mang tags phù hợp | Nhóm dashboard theo `observability`, `checkout`, `production` |
| **Folder** | Giới hạn hoặc tổ chức phạm vi dashboard được tìm | Dashboard của đội hạ tầng hoặc đội checkout |
| **Starred** | Dashboard đã được người đang xem đánh dấu yêu thích | Cửa vào cá nhân cho các trang thường dùng |
| **Recently viewed** | Dashboard người đang xem truy cập gần đây | Quay lại một trang vừa sử dụng |

Tên tùy chọn, khả năng kết hợp folder/tags/query và số lượng nguồn danh sách phụ thuộc phiên bản Grafana. Hãy kiểm tra các trường đang được cung cấp trong panel editor thay vì áp dụng một danh sách tùy chọn cố định cho mọi phiên bản.

### 6.2. Starred và Recently viewed mang tính cá nhân

**Starred** hoặc **Recently viewed** có thể cho kết quả khác nhau với hai người dùng cùng mở một dashboard. Một đội trưởng thấy 6 trang trong danh sách không chứng minh thành viên mới cũng thấy 6 trang ấy.

Do đó:

- Không dùng Starred làm danh mục **bắt buộc** mà mọi người phải thấy y hệt.
- Không dựa vào Recently viewed để hướng dẫn người mới mở một trang họ chưa truy cập.
- Nếu cần điều hướng chuẩn cho toàn đội, ưu tiên **Search + folder/tags** hoặc các link cố định được quản lý.
- Thử với tài khoản mới hoặc vai trò Viewer để phát hiện danh sách trống ngoài ý muốn.

### 6.3. Dashboard list không tự “quét” telemetry

List panel liệt kê **dashboard**, không phải Prometheus targets, log streams hoặc traces. Nó không kiểm tra sức khỏe backend và cũng không tạo dashboard mới từ metric. Nếu một dashboard ngừng hoạt động do UID data source sai, nó vẫn có thể xuất hiện trong danh sách cho tới khi metadata/dashboard bị thay đổi hoặc quyền lọc khác đi.

**Danh sách có dashboard** chỉ xác nhận đường điều hướng tồn tại; cần mở đích và kiểm chứng panel/truy vấn thật.

## 7. Thiết kế metadata để Dashboard list hữu ích

Dashboard list chỉ phát huy tác dụng khi các dashboard có tên và metadata nhất quán. Một quy ước minh họa:

| Dashboard title | Folder | Tags minh họa | Vai trò |
| --- | --- | --- | --- |
| Checkout – Overview | Applications | `checkout`, `overview`, `observability` | Tình trạng tổng quan |
| Checkout – API endpoints | Applications | `checkout`, `api`, `observability` | Khoanh vùng route/instance |
| Checkout – Logs & Traces | Investigations | `checkout`, `drilldown`, `observability` | Mở đường điều tra |
| Payments – Dependencies | Dependencies | `payments`, `dependency`, `observability` | Kiểm tra backend phụ thuộc |
| Infrastructure – Nodes | Infrastructure | `infrastructure`, `nodes`, `observability` | Điều tra tài nguyên |

Những tên folder/tags này chỉ là **thiết kế đề xuất**, không khẳng định chúng đã tồn tại trong một instance Grafana.

### 7.1. Quy tắc đặt tên

Tên tốt nói được **đối tượng + chức năng**: “Checkout – API endpoints” rõ hơn “Dashboard 3”. Nếu có nhiều môi trường, có thể đưa môi trường vào tên hoặc sử dụng variable và metadata phân loại, nhưng cần nhất quán và dễ nhận diện.

Không gắn tên “Production” lên một dashboard vốn cho phép xem cả staging mà không hiển thị biến environment rõ ràng. Tương tự, một dashboard được list dưới folder Applications chưa bảo đảm truy vấn của nó dùng đúng backend.

### 7.2. Quy tắc dùng tags

Tags giúp kết hợp nhiều chiều phân loại, nhưng nên có **từ vựng chuẩn**:

- `observability` mô tả nhóm mục đích.
- `checkout` mô tả service.
- `api` hoặc `drilldown` mô tả loại dashboard.
- `production` chỉ khi dashboard thực sự cố định phạm vi production hoặc chính sách tổ chức yêu cầu tag đó.

Không tạo các biến thể `Checkout`, `checkout-service`, `check_out` không có quy ước, vì bộ lọc tag có thể bỏ sót dashboard. Nên có owner kiểm soát cách gắn tags khi dashboard mới được tạo hoặc provision.

### 7.3. Folder không phải nhãn trực quan duy nhất

Folder còn có thể tham gia quản lý tổ chức và phân quyền dashboard. Khi chuyển một dashboard sang folder khác, kết quả tìm kiếm và quyền truy cập có thể thay đổi. Cần kiểm tra vai trò người dùng; không được coi một đường link trong Dashboard list là cách vượt qua quyền của folder đích.

## 8. Cấu hình Dashboard list theo quy trình

Một quy trình thường gặp trong Grafana:

1. Mở dashboard dùng làm trang điều hướng và chọn **Edit dashboard** hoặc thêm panel.
2. Thêm visualization **Dashboard list** trong các lựa chọn hiện có.
3. Đặt title rõ nghĩa, ví dụ **“Dashboard điều tra checkout”** hoặc **“Danh mục quan sát hệ thống”**.
4. Chọn cách lấy danh sách: Search, Starred, Recently viewed hoặc các nguồn được phiên bản hỗ trợ.
5. Nếu dùng Search, nhập điều kiện theo tên, tag, folder hoặc bộ lọc được editor cung cấp.
6. Chọn số mục tối đa, có hoặc không hiển thị headings, các tùy chọn trình bày nếu có.
7. Xem kết quả ngay trên panel; mở thử các dashboard trong danh sách.
8. **Apply và Save dashboard**, sau đó mở lại ở chế độ xem thông thường.
9. Thử với tài khoản/role mà người vận hành thực sự sử dụng.

Tên menu và các tùy chọn có thể khác theo phiên bản, Grafana Cloud/OSS/Enterprise hoặc giao diện đã tùy biến. Chỉ coi những điều kiện **thực sự đã chọn và kiểm tra được** là tiêu chí đang hoạt động.

### 8.1. Ví dụ: danh sách theo dịch vụ checkout

Mục tiêu: từ trang Overview có thể mở nhanh các dashboard chi tiết của checkout.

Thiết kế:

| Trường | Thiết lập gợi ý |
| --- | --- |
| Panel title | Checkout – Các dashboard liên quan |
| Source | Search |
| Tags | `checkout` và/hoặc `observability` theo quy tắc lọc đã thử |
| Folder | Applications/Investigations nếu cần và hỗ trợ |
| Headings | Bật nếu đang phối hợp nhiều nguồn danh sách |
| Max items | Chọn số vừa đủ để trang không bị cuộn quá dài |
| Vị trí | Bên cạnh hoặc bên dưới Text panel “Hướng dẫn điều tra” |

**Lưu ý về bộ lọc tags:** Cách các tag được kết hợp (và/hoặc, hay điều kiện tìm kiếm cụ thể) có thể khác theo phiên bản/tùy chọn. Đừng dựa vào cách diễn giải của tên trường; thử với một dashboard chỉ có tag `checkout` và một dashboard chỉ có tag `observability` để xác nhận phạm vi thực sự được chọn.

### 8.2. Ví dụ: trang cá nhân cho on-call

Ở một dashboard cá nhân, có thể đưa **Starred** và **Recently viewed** để người trực nhanh chóng trở lại trang đang dùng. Nhưng nếu đây là trang onboarding cho người mới, hai phần có thể trống.

Giải pháp là kết hợp:

- Một nhóm **danh mục chuẩn** dựa trên folder/tags hoặc links cố định.
- Một nhóm **truy cập gần đây/yêu thích** khi tính năng hỗ trợ.
- Text panel giải thích cách tìm dashboard chưa xuất hiện trong danh sách cá nhân.

Không quảng bá danh sách cá nhân là danh sách toàn bộ dashboard bắt buộc của tổ chức.

## 9. Dashboard list khác Dashboard links, Panel links và Data links

Khi cần điều hướng, Grafana có nhiều cơ chế; chọn sai sẽ gây dư thừa hoặc mất ngữ cảnh.

| Cơ chế | Gắn ở đâu? | Phù hợp để làm gì? |
| --- | --- | --- |
| **Dashboard list panel** | Một visualization hiển thị danh sách | Cung cấp danh mục dashboard có thể tìm/lọc |
| **Dashboard links** | Các link ở cấp dashboard (tùy cấu hình hiển thị) | Điều hướng từ một dashboard tới tập trang liên quan |
| **Panel links** | Link gắn với panel | Mở tài liệu, dashboard hoặc trang liên quan đến cả panel |
| **Data links** | Link gắn với giá trị, field hoặc một điểm dữ liệu | Drilldown theo service, route, timestamp hoặc trace ID của dữ liệu đang chọn |
| **Text panel links** | Nội dung Markdown/HTML đã được biên soạn | Runbook, mô tả hoặc vài link cố định có lời giải thích |

Ví dụ khi HTTP 5xx của route `/payments` tăng:

- **Dashboard list:** cho phép tìm “Checkout – API endpoints” trong danh mục.
- **Dashboard link:** mở một dashboard chi tiết từ thanh điều hướng của trang.
- **Panel link:** mở runbook hoặc dashboard liên quan đến panel error rate.
- **Data link:** mở đúng service/route và khoảng thời gian của điểm người trực vừa chọn.
- **Text panel:** giải thích vì sao cần mở logs rồi traces, và đường tới quy trình xử lý.

**Dashboard list không tự thay thế data links có ngữ cảnh.** Một mục “Checkout – Logs & Traces” trong danh sách chưa mặc định mang theo route, trace ID hoặc time range đang được người dùng điều tra. Cần kiểm tra cơ chế truyền thông số hoặc lựa chọn điều hướng khác nếu muốn giữ đúng context.

## 10. Thiết kế một trang điều hướng observability hoàn chỉnh

**Bối cảnh minh họa:** Một đội SRE quản lý checkout, inventory và payment. Người trực thường bắt đầu ở trang “Services – Overview”, sau đó mở dashboard chi tiết khi HTTP 5xx, latency hoặc resource saturation có dấu hiệu bất thường.

### 10.1. Bố cục đề xuất

~~~text
┌───────────────────────────────────────────────────────────────┐
│ Text: Trang này theo dõi gì, môi trường, owner, lưu ý No data │
├────────────────────────────────┬──────────────────────────────┤
│ Stat: HTTP 5xx (%)             │ Stat: p95 latency            │
│ Time series: Requests/s        │ Time series: Error rate      │
├────────────────────────────────┴──────────────────────────────┤
│ Text: Nếu lỗi tăng, đối chiếu traffic, route, logs và traces  │
├────────────────────────────────┬──────────────────────────────┤
│ Dashboard list: theo services  │ Dashboard list: điều tra     │
│ - Checkout – Overview          │ - Checkout – API endpoints   │
│ - Inventory – Overview         │ - Checkout – Logs & Traces   │
│ - Payments – Overview          │ - Payments – Dependencies   │
└────────────────────────────────┴──────────────────────────────┘
~~~

Bố cục chỉ là minh họa về vị trí, không phải một dashboard đã tạo. Trên màn hình hẹp, hai danh sách có thể cần xếp dọc để tránh cắt tên.

### 10.2. Nội dung Text panel đầu trang

~~~markdown
## Services – Observability Overview

**Mục đích:** Xác định nhanh dịch vụ có thay đổi về traffic,
HTTP 5xx và latency, rồi mở dashboard chi tiết.

**Phạm vi:** Chỉ kết luận theo dữ liệu và environment đang được chọn.
Màu đỏ trên panel là dấu hiệu cần kiểm tra; không đồng nghĩa đã
phát sinh một cảnh báo chủ động.

**Thiếu dữ liệu:** No data khác 0 lỗi. Kiểm tra data source,
time range, nhãn và telemetry trước khi khẳng định hệ thống khỏe.

**Khi bất thường:** mở dashboard chi tiết trong danh sách bên dưới,
sau đó dùng Explore Loki/Tempo theo cùng service và time range.
~~~

Nội dung nên có owner và liên kết runbook thực tế nếu tổ chức đã cung cấp. Không đưa mật khẩu, thông tin xác thực hoặc endpoint chứa token vào văn bản.

### 10.3. Dashboard list để làm mục lục

Trong ví dụ, một danh sách có thể giới hạn tới các dashboard mang tag `overview`, một danh sách khác giới hạn tới tag `drilldown`. Những tags này cần được gắn nhất quán ở **các dashboard đích**, không chỉ gõ vào panel list.

Nếu danh sách trống:

1. Kiểm tra dashboard đích có tồn tại không.
2. Kiểm tra tên và tags/folder có khớp điều kiện tìm kiếm không.
3. Kiểm tra người xem có quyền thấy dashboard đích không.
4. Kiểm tra nguồn list đang dùng Starred/Recently viewed thay vì Search.
5. Kiểm tra giới hạn số mục hoặc filter bổ sung.

Không kết luận “Grafana mất toàn bộ dashboards” chỉ vì list panel hiển thị rỗng.

## 11. Điều hướng giữa metrics, logs và traces

Text và Dashboard list giúp **người điều tra chọn đường đi**, nhưng phải thiết kế các dashboard và data sources đích đúng nghĩa.

### 11.1. Từ Prometheus metrics

Trên dashboard tổng quan, một panel Prometheus có thể dùng:

~~~promql
100 *
sum(rate(http_requests_total{service="checkout",environment="production",status=~"5.."}[5m]))
/
sum(rate(http_requests_total{service="checkout",environment="production"}[5m]))
~~~

Ví dụ trên là tỷ lệ HTTP 5xx phần trăm khi metric/labels có thật và mẫu số phù hợp. Khi không có request hoặc thiếu series, kết quả có thể không xác định hoặc rỗng. Text panel giải thích ý nghĩa và giới hạn; Dashboard list đưa người dùng tới trang endpoints để khoanh vùng nguyên nhân.

### 11.2. Sang Loki logs

Trong Explore Loki hoặc dashboard logs, người dùng có thể truy vấn:

~~~logql
{service_name="checkout", environment="production"} |= "error"
~~~

Đây là truy vấn minh họa; nhãn và message thực tế có thể khác. Nếu dashboard đích không tự nhận biến service/time range, cần chọn đúng bằng tay hoặc cấu hình link truyền context.

### 11.3. Sang Tempo traces

Một trang điều tra có thể hướng người dùng tìm traces theo thuộc tính:

~~~traceql
{ resource.service.name = "checkout" }
~~~

hoặc mở **trace ID có thật** từ log/exemplar khi có cấu hình liên kết. Không phải request nào cũng có trace do sampling, instrumentation hoặc retention. Dashboard list chỉ mở được trang đích; nó không tự tìm trace của request mà người dùng đang xem.

### 11.4. Đường đi điều tra có kiểm chứng

~~~mermaid
flowchart TD
    A["Overview: HTTP 5xx bất thường"] --> B["Text: đọc định nghĩa và hướng dẫn"]
    B --> C["Dashboard list: Checkout – API endpoints"]
    C --> D["Panel theo route: khoanh vùng /payments"]
    D --> E["Explore Loki: logs cùng service/time range"]
    E --> F{"Có trace ID và quyền Tempo?"}
    F -->|Có| G["Tempo trace view: kiểm tra spans"]
    F -->|Không| H["Kiểm tra sampling, labels, pipeline và dữ liệu khác"]
~~~

Trong vận hành thực tế, mỗi bước cần giữ đúng **environment, cluster, service, khoảng thời gian, tenant và quyền**. Một link mở đúng tên dashboard nhưng trỏ nhầm staging chưa giúp điều tra production.

## 12. Quyền truy cập và an toàn nội dung

### 12.1. Có link không đồng nghĩa có quyền

Dashboard list có thể hiển thị theo phạm vi mà Grafana cho phép người dùng thấy; khi mở trang đích, quyền folder/dashboard và data source/backend vẫn được áp dụng. Một Text panel có liên kết trực tiếp không tạo ra quyền bổ sung cho người nhận.

Hãy kiểm tra:

- Tài khoản Viewer có xem được dashboard điều hướng không?
- Viewer có thấy các trang bắt buộc trong Dashboard list không?
- Link có mở được dashboard đích hay bị từ chối?
- Trang đích có được phép truy vấn Prometheus/Loki/Tempo tương ứng không?
- Backend có cơ chế tenant và quyền riêng ngoài Grafana không?

**Không sử dụng dashboard list như danh mục tiết lộ tên các hệ thống nhạy cảm cho nhóm không được phép.** Nội dung và quyền cần được thiết kế cùng nhau.

### 12.2. Không đưa secrets hoặc dữ liệu cá nhân vào Text panel

Không ghi token API, mật khẩu, cookie, private key hoặc trace/log chứa thông tin nhạy cảm vào Markdown, links hoặc ví dụ trong dashboard được chia sẻ. URL chứa `token=...` có thể bị lộ qua lịch sử trình duyệt, logs, chia sẻ ảnh hoặc nguồn khác.

Một Text panel dùng để giải thích cách xử lý sự cố có thể dẫn người dùng tới công cụ được cấp quyền; nó không nên trở thành nơi cất secrets hoặc cung cấp lệnh nguy hiểm để chạy trên production.

### 12.3. Chú ý bảo mật khi dùng HTML

Chỉ dùng HTML tùy biến khi có yêu cầu chính đáng và chính sách của tổ chức cho phép. Khả năng render được nội dung HTML không có nghĩa nội dung đó an toàn hay được phê duyệt. Tránh nhúng script và không cố vô hiệu hóa sanitization để tạo tương tác thay cho các cơ chế được Grafana hỗ trợ.

## 13. Duy trì Text và Dashboard list khi dashboard-as-code

Trong một môi trường dùng **provisioning** hoặc dashboard-as-code, Text panel và Dashboard list là một phần cấu hình dashboard cần quản lý cùng các panel metrics khác.

### 13.1. Text panel dễ lỗi thời

Runbook có thể đổi URL, người phụ trách đổi nhóm, định nghĩa SLI đổi từ errors/s sang error rate (%). Nếu Text panel không được cập nhật đồng bộ, hướng dẫn sẽ **mâu thuẫn với biểu đồ**.

Một quy trình bảo trì hợp lý:

1. Gắn owner cho dashboard và nội dung hướng dẫn.
2. Review văn bản khi thay đổi instrumentation, SLO, quyền hoặc quy trình on-call.
3. Đảm bảo labels, unit và ngưỡng trong text khớp query thực tế.
4. Thử lại các liên kết runbook và dashboard đích.
5. Nếu dashboard được provision, sửa nguồn quản lý theo quy trình thay vì chỉ sửa trên UI và để lần đồng bộ sau ghi đè.

### 13.2. Dashboard list phụ thuộc metadata

Dashboard list giúp giảm việc duy trì thủ công từng URL, nhưng đổi lại dựa vào **tags/folders/names và quyền**. Khi đội tạo dashboard mới mà quên tag `observability`, dashboard có thể không được liệt kê. Khi xóa hoặc chuyển một dashboard sang folder khác, danh sách cũng có thể thay đổi.

Cần quy định:

- Ai duy trì tên và tags.
- Dashboard nào bắt buộc phải được tìm thấy từ trang tổng quan.
- Quy trình kiểm tra sau khi đổi folder hoặc quyền.
- Điều kiện xử lý dashboard đã ngừng sử dụng để không làm danh mục rối.

### 13.3. Trích đoạn cấu hình minh họa

Một dashboard JSON thường chứa một tập `panels`. Dưới đây là ví dụ tối giản nhằm minh họa **hai loại panel** và các trường cơ bản; không phải JSON đã kiểm chứng có thể import nguyên vẹn vào mọi phiên bản:

~~~json
{
  "panels": [
    {
      "type": "text",
      "title": "Hướng dẫn",
      "options": {
        "mode": "markdown",
        "content": "## Checkout\nTheo dõi HTTP 5xx và latency; mở runbook khi bất thường."
      }
    },
    {
      "type": "dashlist",
      "title": "Dashboard liên quan"
    }
  ]
}
~~~

Đối với Dashboard list, cấu trúc các trường `options` và cách mã hóa search/tags có thể thay đổi theo version/plugin. Hãy tạo một panel mẫu trong Grafana, dùng export JSON thực tế làm cơ sở và review trên đúng phiên bản triển khai. Không coi đoạn rút gọn trên là cấu hình provisioning hoàn chỉnh.

## 14. Các lỗi thiết kế thường gặp

| Sai lầm | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Text panel dài hơn toàn bộ dashboard | Người trực phải cuộn nhiều và bỏ qua thông tin chính | Tóm tắt, đưa tài liệu dài sang runbook |
| Text ghi “production” nhưng query thực tế chọn staging | Gây kết luận sai môi trường | Đối chiếu UID, variables và labels |
| Text giải thích HTTP 5xx/s thành tỷ lệ lỗi (%) | Sai đơn vị và ý nghĩa | Sửa định nghĩa theo query, bổ sung công thức |
| Nút/link runbook dẫn đến URL cũ | Đứt luồng điều tra | Gắn owner, kiểm tra links định kỳ |
| Dùng HTML không được review hoặc chứa secrets | Rủi ro bảo mật và mất khả năng tương thích | Ưu tiên Markdown, tuân thủ sanitization |
| Dashboard list chỉ dùng Starred trên trang onboarding | Người mới thấy danh sách trống | Có danh mục Search/folder/tags mặc định |
| Tags không đồng nhất giữa các dashboard | List bỏ sót trang hoặc chọn nhầm | Chuẩn hóa taxonomy và review metadata |
| Đặt filter quá rộng | Danh sách dài, khó tìm trang | Giới hạn theo service, folder hoặc loại dashboard |
| Đặt filter quá hẹp | Không tìm được dashboard đích | Kiểm tra dashboard tồn tại và điều kiện filter |
| Quên quyền Viewer | Người soạn thấy list nhưng người trực không thấy | Kiểm tra bằng role thực tế |
| Coi việc list chứa dashboard là kiểm chứng backend khỏe | Dashboard đích có thể No data hoặc lỗi | Mở đích, kiểm tra data source và query |
| Coi link tới dashboard logs là đường điều tra đã có context | Phải chọn lại service/time range | Kiểm tra biến đích và cơ chế truyền context |
| Copy URL dashboard có token | Rò rỉ credential | Dùng link nội bộ an toàn, không nhúng secrets |
| Chỉnh dashboard provisioned trên UI mà không sửa nguồn | Thay đổi có thể bị ghi đè | Thực hiện thay đổi tại nguồn cấu hình |
| Tạo nhiều đường điều hướng giống nhau | Dashboard khó đọc và tăng công bảo trì | Phân vai Text, Dashboard list và data links |
| Đặt Dashboard list ở cuối trang rất dài | Người trực không tìm thấy lối đi | Đặt gần vùng tổng quan hoặc khu vực cần quyết định |

## 15. Bài thực hành: xây trang cửa vào cho đội on-call

**Bối cảnh:** Một môi trường lab có Grafana, các dashboard metrics cho checkout/inventory/payment, logs qua Loki và traces qua Tempo. Người học được quyền chỉnh sửa một dashboard lab. Nếu hệ thống chưa có các dashboard đích, hãy thiết kế bài làm và đánh dấu **NOT TESTED** đối với các liên kết chưa thử được.

### Phần A — Tạo Text panel

1. Mở dashboard tổng quan hoặc tạo dashboard theo quyền lab.
2. Thêm Text visualization; chọn Markdown mode nếu có.
3. Viết tiêu đề “Services – Observability Overview”.
4. Ghi ngắn gọn mục đích, scope, nguồn metrics/logs/traces và cách đọc No data.
5. Ghi ít nhất ba bước điều tra khi HTTP 5xx tăng.
6. Thêm liên kết runbook thử nghiệm đã xác minh hoặc ghi chú rõ nếu chưa có.
7. Nếu dùng dashboard variables trong Text, thử thay giá trị `service`/`environment` và xem nội suy có hoạt động không.

### Phần B — Tạo Dashboard list

8. Tạo hoặc xác nhận metadata của ít nhất ba dashboard lab: Overview, API details và Logs & Traces.
9. Thêm Dashboard list panel với tiêu đề “Các dashboard liên quan”.
10. Cấu hình tìm kiếm theo tên/tags/folder mà phiên bản Grafana cung cấp.
11. Kiểm tra danh sách trả đúng các dashboard mong muốn.
12. Đặt số lượng mục và headings phù hợp để màn hình dễ đọc.
13. Thử Starred và Recently viewed nếu có; giải thích vì sao kết quả giữa hai tài khoản có thể khác.

### Phần C — Kiểm chứng hành trình điều tra

14. Trong overview, xác định một panel HTTP 5xx của checkout có time range rõ ràng.
15. Mở dashboard checkout chi tiết từ danh sách; kiểm tra dashboard đích thuộc đúng môi trường.
16. Mở Explore Loki ở cùng khoảng và service; kiểm tra bộ lọc `environment` đã được mang theo hay cần chọn lại.
17. Nếu có log chứa trace ID và quyền Tempo, mở trace tương ứng để kiểm tra.
18. Mở dashboard điều hướng bằng role Viewer hoặc role người trực trong lab; ghi nhận link nào không được phép hoặc không nhìn thấy.
19. Save dashboard, mở lại và xác nhận Text/Dashboard list giữ nguyên nội dung và hành vi.

### Phần D — Ghi nhận kết quả

| Phép kiểm tra | Kết quả cần ghi |
| --- | --- |
| Text giải thích đúng metrics, logs, traces | PASS / FAIL / NOT TESTED |
| Link runbook mở được và không chứa secrets | PASS / FAIL / NOT TESTED |
| Dashboard list tìm thấy các dashboard mục tiêu | PASS / FAIL / NOT TESTED |
| Viewer thấy được các mục cần dùng | PASS / FAIL / NOT TESTED |
| Link mở đúng dashboard/backend/environment | PASS / FAIL / NOT TESTED |
| Thời gian/variables được truyền hoặc chọn lại chính xác | PASS / FAIL / NOT TESTED |
| Drilldown Loki/Tempo hoạt động khi có dữ liệu | PASS / FAIL / NOT TESTED |
| Thay đổi đã lưu bền vững | PASS / FAIL / NOT TESTED |

**Tiêu chí đạt:** Trang tổng quan trả lời được ba câu hỏi **“Đây là dữ liệu gì?”**, **“Khi bất thường phải làm gì?”**, **“Tôi mở dashboard nào tiếp?”**. Người học phải phân biệt link điều hướng tồn tại với việc quyền và dữ liệu thật đã được xác minh; không đánh dấu PASS cho bước chưa thực hiện.

## 16. Checklist trước khi chia sẻ

- [ ] Text panel có tiêu đề, phạm vi service/environment, đơn vị và mục đích rõ ràng.
- [ ] Những tuyên bố về dữ liệu phù hợp với UID, query và labels thật.
- [ ] Runbook và liên hệ on-call (nếu có) đã được kiểm tra.
- [ ] Không chứa secrets, thông tin truy cập hoặc dữ liệu người dùng nhạy cảm.
- [ ] Dashboard list có quy tắc chọn rõ ràng, không phụ thuộc Starred/Recent khi cần danh mục chung.
- [ ] Tên, tags, folders của các dashboard được duy trì nhất quán.
- [ ] Các liên kết mở đúng trang và đúng môi trường; quyền Viewer đã kiểm tra.
- [ ] Khi yêu cầu giữ time range/variables, hành vi chuyển trang đã kiểm chứng thực tế.
- [ ] Có cách đi từ metrics sang logs và traces, không chỉ có tên dashboard.
- [ ] Text và Dashboard list còn dễ đọc trên màn hình hẹp.
- [ ] Nếu dashboard được provision, nội dung đã cập nhật tại nguồn quản lý.
- [ ] Đã Save dashboard và mở lại để kiểm chứng.
- [ ] Các bước chưa thử được được ghi là NOT TESTED, không tuyên bố hoàn tất.

## 17. Ghi nhớ

**Text panel giúp người xem hiểu “đang quan sát điều gì và cần làm gì”, còn Dashboard list giúp họ biết “nên mở dashboard nào tiếp theo”.** Một cái tạo **ngữ cảnh**, cái còn lại tạo **điều hướng**. Kết hợp đúng hai công cụ sẽ giúp một trang Grafana biến từ bộ sưu tập đồ thị thành điểm bắt đầu có tổ chức cho việc điều tra sự cố.

Text nên ngắn, chính xác, có runbook và chủ sở hữu; Dashboard list cần metadata, bộ lọc và quyền được kiểm tra. Đường link không tự bảo đảm giữ time range, service hoặc quyền truy vấn; người trực vẫn phải đối chiếu dashboard đích và telemetry thực từ Prometheus, Loki, Tempo. Một trang điều hướng tốt giúp người dùng tới **đúng nguồn, đúng môi trường, đúng thời gian và đúng bước điều tra** mà không ngụ ý vượt quá bằng chứng hiện có.
