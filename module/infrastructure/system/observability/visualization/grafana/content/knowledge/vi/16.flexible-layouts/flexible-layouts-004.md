# Tổ chức nội dung bằng hàng hoặc tab khi được hỗ trợ

## 1. Bài toán: một dashboard nhiều tín hiệu nhưng vẫn tìm được điều quan trọng

Trong chương **Bố cục linh hoạt** của module **OBSERVABILITY_VISUALIZATION_GRAFANA**, người học thiết kế dashboard Grafana để truy vấn và trực quan hóa **metrics** từ Prometheus, **logs** từ Loki, **traces** từ Tempo hoặc nguồn tương thích. Một dashboard vận hành có thể đồng thời theo dõi lưu lượng HTTP, lỗi 5xx, độ trễ p95, hàng đợi, CPU, log timeout, trace chậm và thông tin triển khai. Khi mọi panel đặt nối tiếp không có cấu trúc, người xem phải cuộn liên tục, dễ bỏ qua cảnh báo và khó nhớ panel nào liên quan đến giả thuyết sự cố.

**Rows (hàng/nhóm theo chiều dọc)** và **Tabs (thẻ/nhóm theo ngữ cảnh)** giúp chia nội dung thành các khu vực có mục đích. Chúng là công cụ **tổ chức và điều hướng dashboard**, không thay đổi ngữ nghĩa metrics, không tự sửa query và không thay thế quyền truy cập data source. Bố cục phải giúp người vận hành chuyển từ **phát hiện dấu hiệu → khoanh vùng → đối chiếu metrics/logs/traces → lưu bằng chứng**.

Sau bài học, bạn có thể:

1. Chọn **Row**, **Tab**, hoặc kết hợp chúng dựa trên nhu cầu theo dõi và giới hạn phiên bản Grafana.
2. Tạo, đặt tên, sắp xếp, thu gọn/mở rộng hàng; tổ chức các tab theo service, loại tín hiệu hay câu hỏi điều tra.
3. Phân biệt cách **nhóm nội dung** với cách **xếp panel** bằng Custom layout hoặc Auto grid.
4. Sử dụng lồng ghép Rows/Tabs, Content outline, variables, repeated sections và quy tắc hiển thị có kiểm soát **khi phiên bản hỗ trợ**.
5. Tránh lỗi một tab ẩn gây hiểu nhầm “không có sự cố”, hoặc một row thu gọn bị tưởng là đã ngừng truy vấn backend.
6. Kiểm tra tính nhất quán về **thời gian, data source UID, unit, labels, quyền, data links và hiệu năng** giữa các nhóm.
7. Dựng một dashboard mẫu Grafana phục vụ điều tra lỗi checkout, lưu và xác minh cấu hình sau khi mở lại.

> **Nguyên tắc:** Row giúp chia trang theo các phần có thể đọc tuần tự; Tab giúp chuyển giữa các **ngữ cảnh không cần xuất hiện đồng thời**. Không nên dùng Tab chỉ để che bớt lỗi thiết kế query, hoặc dùng Row chỉ để tạo thêm tiêu đề trang trí.

## 2. Kiểm tra khả năng hỗ trợ trước khi thiết kế

### 2.1. Rows là cơ chế lâu đời; Tabs phụ thuộc thế hệ dashboard

Grafana đã hỗ trợ **Rows** trong dashboard truyền thống từ trước tính năng Dynamic dashboards. Với các bản cũ, bạn có thể gặp hành vi thêm Row, di chuyển panel vào hàng và thu gọn bằng tiêu đề hàng. Tuy nhiên tên menu, mô hình cấu hình và cách hiển thị có thể khác bản mới.

**Tabs như một loại nhóm dashboard gốc** được đưa vào chương trình **Dynamic dashboards**: thử nghiệm ở Grafana 12.0 (2025), public preview ở Grafana 12.4 (đầu 2026), và **general availability trong Grafana 13.0 (tháng 4/2026)**. Tài liệu dòng Grafana 13/later mô tả Rows, Tabs, nhóm lồng nhau, bố cục Auto/Custom và các tùy chọn điều khiển nội dung. Không giả định một Grafana 11.x hoặc mọi bản 12.x đều có trải nghiệm tương tự.

| Môi trường Grafana | Rows | Tabs theo mô hình nhóm mới | Cách tiếp cận an toàn |
| --- | --- | --- | --- |
| Dashboard giao diện cũ, thường trước 12 | Thường có | Không mặc định | Dùng Rows và dashboard links nếu không có nút Tabs |
| Grafana 12.x | Có | Tùy minor version và feature configuration; từng ở experimental/public preview | Xác nhận trên bản đang chạy, cân nhắc rủi ro tính năng preview |
| Grafana 13+ với Dynamic dashboards | Có | Được mô tả là tính năng chính thức trong tài liệu dòng mới | Kiểm tra khả năng thực tế, quyền Edit, layout engine và dữ liệu sau migration |
| Dashboard có plugin hoặc yêu cầu quản trị riêng | Tùy layout được phép | Tùy phiên bản/plugin/config | Xem UI thật, không sao chép thiết lập không được hỗ trợ |

**Thông tin phiên bản không thay thế kiểm chứng UI.** Tính năng có thể bị giới hạn bởi cấu hình triển khai, chế độ tương thích, quyền và các thay đổi về sản phẩm. Để nhận diện, thử vào **Edit dashboard** và quan sát phần thêm/chia nhóm panel. Nếu không thấy **Add tab / Group into tabs**, đừng tự sửa JSON dashboard bằng cách đoán trường.

### 2.2. Ba bước preflight trước khi thay bố cục

1. Xác nhận **Grafana version**, loại dashboard, quyền Edit của tài khoản và liệu dashboard có đang do **provisioning/GitOps** quản lý.
2. Dùng **Edit** để kiểm tra có hành động **Add row**, **Add tab**, **Group panels**, **Content outline**, **Auto grid/Custom** hoặc tên tương đương không.
3. Nếu Tabs không hỗ trợ, lựa chọn kế hoạch dự phòng: **Rows có tiêu đề rõ + dashboard links** (ví dụ Overview → Logs → Traces) hoặc tổ chức theo folder và các dashboard riêng.

Không nâng cấp hệ thống hoặc bật tính năng thử nghiệm trong production chỉ để hoàn thành bài lab nếu chưa có quy trình thay đổi và backup/migration được chấp thuận.

## 3. Row và Tab khác nhau ở quyết định thông tin nào?

| Tiêu chí | **Row** | **Tab** |
| --- | --- | --- |
| Cách xem | Các phần xếp dọc, thường cùng tồn tại trên trang và có thể thu gọn/mở rộng | Người xem chọn một ngữ cảnh/thẻ để thấy nhóm nội dung tương ứng |
| Dùng tốt khi | Quy trình giám sát tuần tự, từ KPI → chi tiết → phụ thuộc | Nội dung dành cho các service/nhóm công việc hoặc chế độ điều tra tương đối độc lập |
| Tín hiệu nên luôn thấy | Row **Overview** đặt đầu trang và mở sẵn | Nên đặt KPI tối quan trọng ở vùng chung hoặc tab mặc định dễ thấy, không giấu cảnh báo |
| Chuyển ngữ cảnh | Cuộn đến hàng, mở/đóng hàng | Chọn thẻ cần xem |
| Ưu điểm | Giữ liên hệ giữa nhiều phần trên cùng một trang | Giảm độ dài trang và chuyển nhanh giữa các bộ panel |
| Nguy cơ | Quá nhiều hàng và tiêu đề mơ hồ vẫn phải cuộn | Tab khác có dữ liệu quan trọng nhưng người xem không mở nên dễ bỏ sót |
| Thu gọn | Row thường hỗ trợ collapse | Tab thường chỉ hiển thị nội dung thẻ đang chọn |
| Điều kiện phụ thuộc | Tổ chức hierarchy và trạng thái collapse | Phải kiểm tra khả năng hỗ trợ tabs, liên kết/trạng thái selected |
| Dùng với variables | Có thể dùng dashboard variables, section-level variables nếu bản hỗ trợ | Tương tự, nhưng không tự có time range độc lập |

**Khi cần so sánh trực tiếp hai biểu đồ:** nếu đặt chúng ở **hai tabs khác nhau**, người xem thường không nhìn cả hai cùng lúc. Hãy để hai biểu đồ trong **cùng row/tab**, hoặc dùng Explore Split View cho điều tra có tính so sánh. Tabs là công cụ chuyển ngữ cảnh, không phải cơ chế so sánh song song.

### 3.1. Phân biệt hai chiều tổ chức

- **Chiều nghiệp vụ:** Overview / HTTP / Dependencies / Logs / Traces / Capacity.
- **Chiều kỹ thuật:** Prometheus / Loki / Tempo.
- **Chiều sở hữu:** API Gateway / Checkout / Payment / Database.

Không nhất thiết biến cả ba chiều thành ba tầng Tabs/Rows. Với người vận hành đang trực ca, phân chia theo **câu hỏi điều tra** thường hữu ích hơn tên backend: ví dụ “Lỗi & độ trễ”, “Dependency”, “Log bằng chứng” có thể kéo dữ liệu từ nhiều nguồn nhưng được đặt cạnh nhau đúng mục tiêu.

## 4. Kiến trúc dashboard mẫu: Checkout Incident Investigation

Giả sử đội SRE quản lý `checkout`, `payment` và cơ sở dữ liệu. Khi checkout tăng 5xx, họ muốn:

- Nhận biết mức ảnh hưởng trong vòng vài giây.
- Xem service nào và dependency nào liên quan.
- Tìm log lỗi và trace ID cụ thể.
- So trước/sau deploy mà không lẫn môi trường.
- Có khu vực capacity riêng cho kỹ sư hạ tầng.

Một thiết kế minh họa dùng **Rows**:

~~~text
Dashboard: Checkout Observability
Variables: environment, cluster, service
Time range: Last 1 hour (có thể cố định absolute lúc postmortem)

▼ Row 1 — Sức khỏe dịch vụ (mở mặc định)
   [Error rate %] [Requests/s] [p95 latency] [SLO status]
   [5xx vs total requests qua thời gian]

▼ Row 2 — Dependencies
   [Payment p95] [Database latency] [Timeout rate]
   [Dữ liệu cùng time range để đối chiếu]

▶ Row 3 — Logs (có thể thu gọn khi chưa điều tra sâu)
   [Loki error logs] [Query context/trace_id]

▶ Row 4 — Traces và liên kết bằng chứng
   [Link tới Tempo/Explore] [Ví dụ trace chậm]

▶ Row 5 — Hạ tầng & capacity
   [CPU/Memory] [Pod restarts] [Queue depth]
~~~

Thiết kế với **Tabs** ở phiên bản hỗ trợ:

~~~text
Dashboard: Checkout Incident Workspace
Global: environment, cluster, time range
KPI quan trọng: [5xx %] [Requests/s] [p95]  (nếu layout cho vùng chung)

Tabs: [Overview] [Dependencies] [Logs & Traces] [Capacity]

Tab Overview:
    [HTTP metrics] [Errors] [Service breakdown]
Tab Dependencies:
    [Payment latency] [DB duration] [Timeouts]
Tab Logs & Traces:
    [Loki errors] [Trace IDs và links tới Tempo]
Tab Capacity:
    [CPU] [Memory] [Pod restarts] [Queue depth]
~~~

**Lưu ý mô hình:** tùy dashboard layout, không phải lúc nào bạn cũng có thể đặt các KPI ở một vùng đứng ngoài các Tabs cùng cấp. Nếu layout hiện tại yêu cầu cùng một loại grouping ở cấp đầu tiên, dùng **Row "Tóm tắt"** chứa KPI và một **Row "Điều tra"** chứa các Tabs. Không dựa vào ví dụ ký tự như một khẳng định về cây bố cục của mọi phiên bản.

## 5. Cấu trúc nhóm lồng nhau: tổ chức vừa đủ, không làm mê cung

Theo tài liệu dashboard groupings của Grafana ở nhánh mới, có thể lồng:

- **Rows trong Rows**.
- **Rows trong Tabs**.
- **Tabs trong Rows**.
- Không lồng **Tab trực tiếp vào Tab**. Nếu cần tổ chức sâu hơn, có thể đặt **Tab → Row → Tabs** khi layout hiện tại cho phép.

Tài liệu hiện tại mô tả giới hạn mức lồng nhóm; hãy kiểm tra **version cụ thể** và UI thay vì mặc định một số mức cố định cho mọi bản. Cây sâu có thể thỏa giới hạn kỹ thuật nhưng vẫn làm người xem khó tìm nội dung.

~~~mermaid
flowchart TD
  D[Dashboard: Checkout Workspace] --> R1[Row: KPI chung]
  D --> R2[Row: Điều tra]
  R1 --> P1[Stat: 5xx và SLO]
  R1 --> P2[Time series: p95]
  R2 --> T1[Tab: Metrics]
  R2 --> T2[Tab: Logs và Traces]
  R2 --> T3[Tab: Capacity]
  T1 --> P3[HTTP và dependency panels]
  T2 --> R3[Row: Logs]
  T2 --> R4[Row: Trace links]
  R3 --> P4[Loki logs]
  R4 --> P5[Tempo/Explore links]
  T3 --> P6[CPU và queue depth]
~~~

### 5.1. Quy tắc đặt tên một cấp nhìn là hiểu

Tên nhóm nên trả lời **câu hỏi của người xem**, ví dụ:

| Tên mơ hồ | Tên có ích hơn | Lợi ích |
| --- | --- | --- |
| Row 1 | Sức khỏe checkout — HTTP & SLO | Xác định nhóm và mục đích |
| Row 2 | Phụ thuộc — Payment & Database | Biết sẽ gặp những tín hiệu gì |
| Tab A | Logs & Traces — Bằng chứng request | Dẫn người dùng tới chi tiết sự cố |
| More | Hạ tầng — CPU, Memory & Restarts | Tránh “mục khác” không có định hướng |
| Misc | Chẩn đoán chuyên sâu (chỉ mở khi cần) | Giảm tìm kiếm mù |

Nên giữ khoảng **một vài nhóm cấp cao có nghĩa** và chỉ thêm tầng lồng khi có nhiều panel thật sự cần chia. Một dashboard dài với 20 tabs, mỗi tab 1 panel, có thể kém dùng hơn 4 Rows được đặt tên tốt.

### 5.2. Ràng buộc lồng nhóm cần kiểm tra

Tài liệu Grafana dòng mới nêu ở một cấp lồng, **sibling groupings thường cùng loại** (các Rows hoặc các Tabs), còn group bên trong có thể đổi loại theo quy tắc. Cũng có giới hạn về Tab không chứa trực tiếp Tab. Khi dùng thao tác **Ungroup/Convert**, Grafana có thể yêu cầu chuyển toàn bộ nhóm cùng cấp sang một dạng. Vì vậy:

1. Phác cây bố cục trước khi nhấn Add/Group.
2. Chọn các Tabs làm nhánh con của một Row nếu muốn giữ KPI Row riêng.
3. Không ép cùng cấp vừa Row vừa Tab khi UI không cho.
4. Tạo dashboard thử nghiệm trước khi di chuyển nhiều panel đang dùng trong production.

## 6. Tạo Row trong giao diện Grafana

### 6.1. Quy trình cho dashboard mới

1. Mở **Dashboards → New dashboard** hoặc một dashboard thử nghiệm có quyền Edit.
2. Thêm ít nhất một panel `Error rate` từ Prometheus, xác minh query trả dữ liệu và đặt đúng unit.
3. Chọn **Edit** dashboard. Ở giao diện Rows kiểu cổ điển, tìm thao tác **Add row**; trong giao diện mới, tìm **Add new element → Group into rows / Add row** hoặc nút **Group panels**.
4. Tạo Row với tiêu đề **Sức khỏe dịch vụ — HTTP & SLO**.
5. Đưa các panel `Error rate`, `Request rate`, `p95 latency` vào Row đó bằng group/move phù hợp.
6. Thêm Row **Phụ thuộc — Payment & DB** và đưa các panels phụ thuộc vào.
7. Thêm Row **Logs và bằng chứng** cho Loki/links tới Tempo.
8. Lưu dashboard, quay về View mode, thử đóng/mở từng Row.
9. Tải lại dashboard để xác minh nội dung, thứ tự nhóm và hành vi collapse/expand.

Một số bản hỗ trợ thao tác **Group selected panels**: chọn nhiều panel rồi nhóm vào một Row. Đừng kéo một panel qua ranh giới grouping mà không xác minh nó đã thuộc nhóm đích; sử dụng **Content outline** khi có để kiểm tra cây.

### 6.2. Trạng thái collapse dùng để làm gì?

Một Row thường có tiêu đề có thể mở/đóng:

~~~text
▼ Sức khỏe dịch vụ
    [Error rate] [Throughput] [Latency]

▶ Logs & Traces
    (Nội dung được thu gọn ở giao diện)
~~~

Thu gọn hữu ích khi:

- Người trực ca muốn đọc KPI đầu trang trước.
- Phần log dài chỉ cần mở khi metrics cho thấy bất thường.
- Màn hình laptop/mobile có ít chiều cao.
- Dashboard được chia sẻ cho nhiều vai trò, nhưng người xem vẫn có thể mở phần chuyên sâu.

**Không mặc định collapse đồng nghĩa backend không nhận query.** Chi phí query phụ thuộc Grafana version, cách render, refresh/repeat, cache và plugin. Thu gọn giúp **ẩn bố cục**; nếu cần xác nhận tiết kiệm request, đo bằng Query Inspector/network/Stats hoặc công cụ giám sát nguồn trước và sau. Không coi collapse là cách kiểm soát quyền hay cách chắc chắn để tránh truy vấn nặng.

### 6.3. Đừng đánh đồng Row với một panel trống làm tiêu đề

Không nên chèn nhiều Text panels chỉ để tạo các dòng phân cách giống Row. Row có ý nghĩa **container grouping**, cho phép quản lý nhóm, collapse/repeat hoặc hierarchy tùy phiên bản. Text panel hợp lý cho **hướng dẫn sử dụng, mô tả định nghĩa SLO**; nó không thay vai trò quản lý cấu trúc của một Row.

## 7. Tạo Tab khi bản Grafana hỗ trợ

### 7.1. Preflight dành riêng cho Tabs

Trong Edit mode:

1. Kiểm tra có **Add tab / Group into tabs** trong thanh công cụ hoặc menu group hay không.
2. Kiểm tra quyền sửa dashboard/folder và điều kiện tương thích layout.
3. Nếu dashboard cũ được mở qua mô hình migration, lưu bản sao hoặc có bản xuất/backup đã được phê duyệt trước khi đổi nhiều nhóm.
4. Nếu tính năng thuộc preview/experimental của phiên bản đang chạy, chỉ thử trong môi trường bài lab; **không giả định an toàn cho production**.

### 7.2. Quy trình tạo các Tab

Ví dụ người học muốn ba Tabs:

~~~text
[Overview] [Dependencies] [Investigation]
~~~

Thực hiện:

1. Chọn **Edit** dashboard.
2. Nếu cần, dùng Row cha tên **Điều tra sự cố** để chứa các Tabs, nhất là khi muốn giữ một Row KPI chung ở phía trên.
3. Tại grouping phù hợp, chọn **Add tab** hoặc **Group into tabs**.
4. Đổi tên Tab thứ nhất thành **Overview** và đặt các panel HTTP metrics.
5. Thêm **Dependencies**, đặt payment/database metrics.
6. Thêm **Investigation**, đặt Loki log panels và liên kết Tempo trace.
7. Chuyển qua lại giữa ba Tabs, xác minh panel nào hiển thị và panel nào không bị chuyển nhầm nhóm.
8. Kiểm tra tab mặc định/đang chọn, khả năng giữ trạng thái khi refresh và URL điều hướng **trên đúng phiên bản**.
9. Lưu, mở lại từ link mới, kiểm tra cả khi người xem không có quyền Edit.

**Không giả định tên Tab đang chọn luôn được đưa vào URL**, hoặc link mở tới panel trong Tab ẩn tự mở đúng Tab. Hành vi navigation/deep link có thể thay đổi; phải thử một link cụ thể với tài khoản người xem.

### 7.3. Tránh giấu tín hiệu quan trọng

Tabs không nên làm người xem bỏ qua sự cố ở tab chưa mở. Ví dụ error rate > 5% chỉ hiển thị trong Tab `Dependencies` mà dashboard mặc định mở `Overview`, người trực ca có thể không nhận ra. Hãy giữ **health KPI** ở khu vực mặc định hoặc chung, hoặc bổ sung điều hướng/trạng thái được xác minh; **Grafana Alerting** vẫn phải chạy riêng với điều kiện cảnh báo, không phụ thuộc người dùng chọn Tab.

### 7.4. Nếu không có Tabs, làm gì?

Không cần giả lập Tabs bằng các plugin bên ngoài không được tổ chức phê duyệt. Ba phương án dự phòng:

| Phương án | Khi phù hợp | Giới hạn |
| --- | --- | --- |
| **Rows** | Muốn một dashboard duy nhất, dễ bảo trì | Người xem cần cuộn, có thể thu gọn để giảm độ dài |
| **Dashboard links** | Các ngữ cảnh lớn có quyền/owner khác nhau | Phải quản lý nhiều dashboard và chuyển biến/time range qua URL |
| **Drilldown Explore** | Người vận hành cần truy vấn tương tác và so sánh nhanh | Explore không phải bố cục báo cáo cố định |

Nếu hai dashboard liên kết với nhau, ghi rõ **service, environment, time range, data source** để tránh đọc nhầm hai ngữ cảnh.

## 8. Auto grid và Custom layout: vấn đề khác với Rows/Tabs

Rows/Tabs trả lời “**Panel thuộc nhóm nào?**”. Auto grid/Custom trả lời “**Các panel xếp như thế nào trong nhóm?**”. Trong mô hình layout mới, một nhóm có thể chứa các panel với kiểu layout riêng.

| Thuộc tính | **Custom layout** | **Auto grid layout** |
| --- | --- | --- |
| Kích cỡ và vị trí panel | Có thể chỉnh riêng theo lưới và kéo/thả | Tự chia lưới theo các thông số bố cục |
| Màn hình có nhiều kích thước | Cần kiểm thử các breakpoint/kích thước sử dụng thực | Tự co dãn, thích hợp dashboard xem nhiều thiết bị |
| KPI có kích thước khác nhau | Dễ ưu tiên một time series lớn | Phù hợp khi các thẻ/panels có quy cách tương đối đều |
| Có thể kéo chỉnh từng panel | Thường có | Không phải cách chính; thay cấu hình layout để điều chỉnh |
| Show/hide rules | Tùy version, có thể không hỗ trợ ở Custom | Mô hình mới mô tả hỗ trợ trong Auto grid |
| Nguy cơ | Panel nhỏ khó đọc, khoảng trắng không hợp lý | Panel dồn quá nhiều cột, mất ngữ cảnh so sánh |

### 8.1. Chọn Auto grid cho dashboard KPI

Ví dụ tab `Overview` chứa 4 Stat panels và 2 Time series. Khi người dùng xem laptop, Auto grid có thể điều chỉnh số cột dựa trên **Min column width, Max columns, Row height** khi các tùy chọn này được hỗ trợ. Đây là lựa chọn tốt nếu cần responsive layout mà không muốn đặt kích thước thủ công.

### 8.2. Chọn Custom để giữ mối quan hệ trực quan

Để so sánh **5xx rate** bên trái với **Loki error logs** bên phải, người điều tra có thể muốn hai panel lớn có tỷ lệ cố định và đồng bộ trục thời gian. Custom layout giúp dành diện tích cho log list hoặc trace view thay vì mỗi panel đồng kích thước.

**Đừng nhầm cùng chiều rộng panel với cùng units.** Một đường `req/s`, một bảng log entries và một trace timeline không dùng chung trục Y; mỗi panel cần title, unit và tooltip đúng.

## 9. Dashboard layout không sửa truy vấn PromQL, LogQL hay TraceQL

Một Row hoặc Tab chỉ nhóm các panels. Các queries bên trong vẫn sử dụng data source, selectors, transformations, variables và khoảng thời gian của chúng theo cấu hình thực.

### 9.1. Ví dụ Prometheus cho khu Overview

Giả sử metric `http_requests_total` có các nhãn `service`, `environment`, `code`. Query error rate theo tỷ lệ `0–1`:

~~~promql
sum(rate(http_requests_total{
  service="checkout",
  environment="staging",
  code=~"5.."
}[5m]))
/
sum(rate(http_requests_total{
  service="checkout",
  environment="staging"
}[5m]))
~~~

Dùng **Unit: Percent (0.0–1.0)** để hiển thị 5% nếu raw ratio = 0.05. Nếu muốn số phần trăm 0–100, nhân 100 trong PromQL và đổi Unit sang **Percent (0–100)**. Không để Row header hoặc Tab name làm người xem quên rằng query có thể thiếu series khi mẫu số không có traffic.

Query p95 latency từ classic histogram, nếu metric và buckets thật có:

~~~promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(
      http_request_duration_seconds_bucket{
        service="checkout",
        environment="staging"
      }[5m]
    )
  )
)
~~~

Kết quả duration có unit **seconds**, không phải percent. Số liệu trong hai panels phải được tính từ cùng phạm vi service/environment nếu muốn so sánh tương quan.

### 9.2. Ví dụ Loki cho khu Investigation

~~~logql
{service_name="checkout", environment="staging"}
| json
| level="error"
~~~

Tên stream labels và JSON fields phải được xác minh trên Loki thật. Khi chuyển từ Tab `Overview` sang `Investigation`, **time range** của dashboard thường vẫn dùng chung; kiểm tra xem panel log có override time riêng không. Không suy ra “không có lỗi” từ một bảng log trống nếu pipeline logs, quyền, retention hoặc parsing chưa được xác minh.

### 9.3. Tempo và data links

Một trace ID được ghi trong log có thể dẫn đến Tempo nếu **derived fields, data links hoặc correlations** đã được cấu hình. Một Row `Traces` có thể chứa liên kết hoặc panel thích hợp; không mặc định phiên bản nào cũng nhúng toàn bộ trace view trong dashboard. Khi người dùng mở trace:

- Giữ hoặc truyền khoảng thời gian điều tra phù hợp.
- Đảm bảo Tempo data source UID và quyền truy cập đúng.
- Đối chiếu trace ID/thời điểm log, không chỉ so tên service.
- Không biến trace IDs thành Prometheus labels có cardinality rất cao.

### 9.4. Query Inspector là bằng chứng, Row/Tab là cấu trúc

Một panel `p95 checkout` có thể trả No data vì metric thiếu trong production. Việc di chuyển panel sang Tab khác **không sửa nguồn dữ liệu**. Kiểm tra theo thứ tự:

~~~mermaid
flowchart TD
    A[Panel không có dữ liệu] --> B{Có data source đúng và quyền?}
    B -- Không --> B1[Kiểm tra UID/roles/backend]
    B -- Có --> C{Query/labels/time range đúng?}
    C -- Không --> C1[Explore + Query Inspector]
    C -- Có --> D{Có raw data/frame?}
    D -- Không --> D1[Kiểm tra scrape/ingest/retention]
    D -- Có --> E[Kiểm tra transformations/visualization]
    E --> F[Kiểm tra panel nằm đúng Row/Tab và đang hiển thị]
~~~

## 10. Nguyên tắc đặt phần quan trọng trước, chi tiết sau

### 10.1. Thứ tự đọc trong một dashboard sự cố

Một trình tự thường hữu ích:

1. **Impact:** tỷ lệ lỗi, throughput, latency, số đối tượng bị ảnh hưởng.
2. **Scope:** service, cluster, route, pod và môi trường.
3. **Hypotheses:** downstream timeout, CPU saturation, restart, deployment change.
4. **Evidence:** logs và trace IDs.
5. **Deep diagnosis:** slow traces, queue depth, cardinality, underlying nodes.

Thứ tự này không nhất thiết tương đương một Tab cho mỗi bước. **Row KPI đầu trang** có thể luôn mở; các Tabs/Rows còn lại phục vụ các nhánh điều tra. Người dùng phải xem được câu hỏi “Có sự cố nào cần ưu tiên?” trước khi cần biết chi tiết “Sự cố nằm ở backend nào?”.

### 10.2. Cỡ panel đi theo quyết định

| Tín hiệu | Hình thức phù hợp | Bố cục đề xuất |
| --- | --- | --- |
| Error rate (%), request rate, p95 | Stat/Gauge nhỏ cùng Time series lớn | KPI row đầu trang |
| Logs Loki có nhiều dòng | Logs visualization đủ chiều rộng | Tab/Row Investigation, mở khi cần |
| Pod restarts | Time series/Stat với annotation | Row Capacity hoặc Dependencies |
| Traces | Link/trace view khi có hỗ trợ | Investigation, giữ bối cảnh |
| Query definitions/SLO explanation | Text panel ngắn | Nằm gần các KPI liên quan, không chiếm toàn trang |
| Long retention comparison | Time series theo khoảng lịch sử | Tab riêng hoặc dashboard link |

Tại mỗi nhóm, nên có một **câu mô tả mục đích**. Ví dụ “Những panel này cùng lọc environment và service, trừ phần capacity tổng cluster” để tránh người xem so nhầm hai nguồn không cùng population.

## 11. Variables và filters: phạm vi dashboard hay phạm vi nhóm?

### 11.1. Dashboard-level variables

Một dashboard có các biến chung:

~~~text
environment = staging
cluster     = cluster-a
service     = checkout
Time range  = Last 1 hour
~~~

Khi các panel trong nhiều Rows/Tabs sử dụng cùng biến `service` và `environment`, người xem có thể chuyển nhanh sang service khác. Nhưng **điều kiện nội suy nằm trong từng query panel**; một biến tồn tại trên thanh công cụ không có nghĩa mọi query đều tự lọc theo nó.

Ví dụ query Prometheus:

~~~promql
sum(rate(http_requests_total{
  environment=~"${environment:regex}",
  service=~"${service:regex}"
}[$__rate_interval]))
~~~

Và Loki:

~~~logql
{environment=~"${environment:regex}", service_name=~"${service:regex}"}
| json
| level="error"
~~~

Đây chỉ là ví dụ khi metrics/logs có nhãn tương ứng. Với Text/Constant/Query/Data source variables, phải xem cú pháp nội suy và nguồn tương thích ở chính panel. Chọn `All` hoặc Multi-value có thể mở rộng dữ liệu vượt dự kiến nếu không giới hạn tenant/cluster.

### 11.2. Section-level variables và filters (nếu phiên bản hỗ trợ)

Tài liệu Grafana dashboard groupings dòng mới mô tả **variables/filters ở cấp Row hoặc Tab**. Chúng cho phép một nhóm dùng phạm vi riêng, ví dụ:

~~~text
Global dashboard:
  environment = production
  time range  = Last 1 hour

Row "API Gateway":
  instance = gateway-01

Row "Database":
  instance = postgres-02
~~~

Ở các bản hỗ trợ, panel trong một grouping có thể ưu tiên **section-level variable/filter** rồi sử dụng dashboard-level variable khi không có định nghĩa ở nhóm. Cần kiểm tra thứ tự ưu tiên, trường hợp trùng tên và quan hệ với các nhóm lồng nhau trên đúng phiên bản. Đừng mặc định mỗi tab có một time range độc lập chỉ vì có variables riêng: tài liệu hiện tại mô tả **cùng dashboard time range** được chia sẻ giữa các groupings.

### 11.3. Tại sao phân phạm vi theo nhóm hữu ích?

Một số dashboard muốn cùng quan sát Gateway và Database nhưng mỗi hệ có label `instance` khác nhau. Nếu dùng một dashboard variable `instance` chung, người dùng chỉ chọn được giá trị phù hợp với một hệ ở mỗi thời điểm; panel còn lại có thể No data. Section variables giúp dùng **hai instance khác nhau nhưng cùng thời gian**.

| Nhu cầu | Dashboard variable | Section variable (nếu có) |
| --- | --- | --- |
| Đổi môi trường của toàn dashboard | Phù hợp | Dễ gây phân mảnh nếu override thiếu kiểm soát |
| So Gateway và DB trên hai instances riêng | Có thể cần hai tên khác nhau | Phù hợp khi muốn cùng tên điều khiển nhưng scope tách biệt |
| Muốn tất cả panels cùng service để đối chiếu tín hiệu | Phù hợp | Cẩn thận không override service âm thầm |
| So dữ liệu cùng giờ trong hai Tabs | Time range chung | Không mặc định thay time range độc lập |

**Checklist biến nhóm:** chọn hai groupings, đổi một section variable, xác minh chỉ panel cần thiết đổi query; kiểm tra các panels khác vẫn cùng time range và đúng data source UID.

### 11.4. Không coi variable là phân quyền

Dù Row tên `Production` có biến `environment=production`, người dùng vẫn có thể sửa URL/query trong giới hạn quyền thật. **Grafana folder/dashboard permissions**, **data source permissions**, backend ACL và tenant isolation phải được thiết kế độc lập. Một Tab ẩn không được dùng làm nơi chứa dữ liệu mật cho người không được phép xem.

## 12. Repeat Rows/Tabs và điều kiện hiển thị: tính năng nâng cao có rủi ro

### 12.1. Nhóm lặp theo variable

Ở các phiên bản hỗ trợ, **Repeat by variable** có thể tạo nhiều panels/Rows/Tabs dựa trên **Multi-value variable**. Ví dụ biến `service` được chọn:

~~~text
service = [checkout, payment, inventory]
~~~

Thiết kế một Row mẫu có 5xx rate, throughput, p95, sau đó lặp theo `service` có thể sinh ba Rows:

~~~text
▼ Checkout — 5xx / throughput / p95
▼ Payment  — 5xx / throughput / p95
▼ Inventory — 5xx / throughput / p95
~~~

Nếu bản hỗ trợ repeated Tabs, thay vào đó có thể có:

~~~text
[Checkout] [Payment] [Inventory]
~~~

**Chú ý:** những nhóm sinh ra là **thể hiện động của template**, không nên xem như từng phần có cấu hình chỉnh sửa độc lập bền vững. Khả năng edit trực tiếp các bản lặp, cách lưu vị trí, thứ tự và số mục phát sinh tùy phiên bản. Với **All** chứa hàng trăm service, có thể tạo quá nhiều nhóm và queries, khiến dashboard khó vận hành.

### 12.2. Giới hạn số nhóm và scope khi lặp

Trước khi bật repeat:

1. Kiểm tra variable thực sự hỗ trợ **Multi-value** và options là tập mong muốn.
2. Thử 1 service rồi 2 services, đếm nhóm được sinh.
3. Giới hạn số chọn và cardinality, đặc biệt với pods/instances thay đổi liên tục.
4. Kiểm tra query của nhóm lặp chỉ lọc **giá trị tương ứng**, không lặp cùng query All cho mỗi nhóm.
5. Tải lại dashboard và xác nhận tên, số nhóm và cách sắp xếp.
6. Nếu dùng **Dashboard special data source** để lấy dữ liệu từ panel khác, kiểm tra kỹ các tham chiếu. Tài liệu Grafana ghi nhận trường hợp repeated groups có panel dùng `-- Dashboard --` vẫn tham chiếu **panel gốc**, không phải panel tương ứng trong bản lặp.

Vì thế nếu cần một bộ biến đổi dữ liệu riêng giữa các panels **trong từng service**, hãy xác minh refIds/source panel thay vì tin rằng copy Row tự động tạo đồ thị độc lập hoàn toàn.

### 12.3. Show/hide rules khi tính năng hỗ trợ

Trong mô hình layout mới, có thể có quy tắc:

- **Template variable**: ẩn/hiện một panel, Row hoặc Tab theo giá trị variable.
- **Time range less than**: ẩn/hiện tùy độ rộng khoảng thời gian.
- **Query result**: quy tắc `Has data`/`No data` cho **panel** ở các phiên bản hỗ trợ, **không mặc định** áp dụng cho toàn Row hoặc Tab.

Theo tài liệu hiện tại, tính năng show/hide phụ thuộc **layout hỗ trợ**; Auto grid hỗ trợ còn Custom có hạn chế. Kiểm tra điều kiện ngay trong editor, không tuyên bố một rule hoạt động ở mọi loại layout.

Ví dụ: chỉ hiển thị panel **Log chi tiết** nếu time range ngắn hơn 1 giờ và biến `mode` bằng `investigation`. Đây là cách giảm độ nhiễu của UI, **không có nghĩa bắt buộc tiết kiệm truy vấn** hoặc tạo quyền bảo mật.

### 12.4. Ẩn panel không chứng minh không có dữ liệu

Nếu một panel bị ẩn bởi rule `Has data/No data`, người xem có thể không biết liệu:

- Query thực sự trả `No data`.
- Query lỗi permission/timeout.
- Rule đang dùng một variable chọn sai.
- Panel bị ẩn do time range vượt ngưỡng.
- Dữ liệu đã được transformation loại bỏ.

Cần có một **KPI/trạng thái rõ ở vùng luôn hiển thị** hoặc thông điệp/đường dẫn thay thế để tránh biến “ẩn” thành “OK”. Đối với alert thực sự, dùng **Grafana Alerting** với quy tắc đánh giá độc lập, không dựa vào UI selected Tab.

## 13. Hiệu năng: không mặc định nhóm ẩn làm backend nhẹ hơn

### 13.1. Một dashboard lớn có nhiều chi phí khác nhau

Một dashboard gồm 40 panels có thể tạo chi phí từ:

| Tầng | Nguyên nhân | Điều cần kiểm tra |
| --- | --- | --- |
| Trình duyệt | Render biểu đồ, logs dài, nhiều DOM/layout | CPU/memory client và responsiveness |
| Grafana server | Query coordination, transforms, panel rendering workflow | Query Inspector, request/status khi có |
| Prometheus | PromQL rộng, rate trên nhiều series, high cardinality | Query duration/series count, backend metrics |
| Loki | Log selector quá rộng, range dài, parse nhiều dòng | Query volume, scan/timeout, limits |
| Tempo | Tìm traces trên phạm vi lớn hoặc nhiều service | Search limits, retention, sampling |
| Variable query | Một loạt label-values queries khi tải/đổi filters | Refresh policy, số options, query timings |

Một Row collapse giúp **ít phải xem** hơn, nhưng nếu đang quan tâm tiết kiệm tài nguyên, cần **đo** sau khi thực hiện, bởi Grafana version và plugin có thể tải dữ liệu ẩn khác nhau.

### 13.2. Phép đo trước và sau

Một bài kiểm chứng công bằng:

1. Cố định **data source, service, environment, absolute time range, refresh interval**.
2. Mở dashboard với tất cả Rows/Tabs ở trạng thái đã định; ghi số request và thời gian query từ công cụ được phép như Query Inspector, Stats hoặc giám sát backend.
3. Thu gọn Row hoặc đổi Tab, ghi lại thay đổi **số query thực thi** khi refresh.
4. Đổi lại trạng thái, kiểm tra có prefetch/cache/refresh theo nhóm không.
5. Thử trên tài khoản người dùng mục tiêu, trình duyệt và bản Grafana thực tế.
6. Báo cáo rõ “đã đo giảm X requests” hoặc “chỉ giảm lượng nội dung nhìn thấy”; không suy một từ một.

Đừng dùng **mở/đóng Row** như biện pháp bảo đảm giảm chi phí cho Prometheus khi chưa có kết quả đo.

### 13.3. Cách giảm tải có thể kiểm chứng hơn

- Lọc `environment`/`service`/`cluster` ngay trong PromQL/LogQL; tránh All quá rộng.
- Thu hẹp time range hoặc điều chỉnh query step/rate window có ý thức.
- Dùng panels/stat tóm tắt, chỉ drilldown Explore khi cần logs/traces chi tiết.
- Chuyển dashboard quá lớn thành nhiều dashboard chuyên biệt có links nếu các nhóm có owner/chu kỳ truy vấn khác nhau.
- Giảm số repeated services/pods và số variable queries.
- Xác minh transformations không giữ các field/series không cần thiết.
- Sử dụng phù hợp caching/recording rules khi kiến trúc cho phép, không đòi hỏi chính layout thay đổi dữ liệu.

## 14. Navigation, data links và bối cảnh điều tra

### 14.1. Content outline giúp tìm nhóm

Trong giao diện dashboard mới, **Content outline** cho phép xem cây dashboard, Rows, Tabs và Panels. Khi dashboard có hàng chục phần, outline là công cụ định hướng tốt hơn cuộn tìm tiêu đề. Nếu một mục không xuất hiện, xác minh có bị ẩn bởi rule, group cấu trúc không đúng hoặc bản Grafana không hỗ trợ outline.

### 14.2. Từ Row/Tab sang Explore

Giả sử Tab `Investigation` chứa Loki logs nhưng người điều tra muốn so với Prometheus:

1. Từ panel lỗi, dùng liên kết/Explore theo tính năng có sẵn.
2. Ghi lại query PromQL hoặc LogQL thực tế, time range và UID data source.
3. Mở Explore Split View nếu cần đặt hai nguồn cạnh nhau.
4. Từ log có `trace_id`, mở Tempo nếu derived field/data link đã cấu hình.
5. Quay lại dashboard bằng link thích hợp, kiểm tra variable selections và time range không thay đổi ngoài ý muốn.

**Một Tab không phải một Explore session**; khi thay query Explore, đừng mặc định panel trong dashboard tự được cập nhật hay những biến dashboard được chuyển nguyên trạng.

### 14.3. Khi chuyển thành nhiều dashboards thay vì nhiều Tabs

Một mục lớn như **Database Capacity** có thể thuộc đội khác và cần nhiều query nặng. Nếu Tabs không hỗ trợ hoặc governance đòi quyền folder khác nhau, tạo dashboard chuyên biệt và dùng **Dashboard links**. Cần kiểm tra:

- Link có truyền đúng **time range/variables** không?
- Data source của dashboard đích có cùng môi trường/tenant không?
- User có quyền truy cập folder, dashboard và backend không?
- Breadcrumb/tên tiêu đề có giúp quay về dashboard overview?
- Dashboard đích có query mà user không được phép xem không?

**Tabs trong cùng dashboard không tạo vùng ACL riêng theo nhóm.** Nếu hai đối tượng người xem có quyền khác nhau, đừng dùng Tabs để giả lập bảo mật.

## 15. Khả năng sử dụng, màn hình nhỏ và accessibility

### 15.1. Thứ tự, ngôn ngữ và nhãn có ích hơn màu sắc

Một dashboard tên `Checkout Incident Investigation` nhưng các Tabs chỉ có tên `A`, `B`, `C` làm người vận hành mất thời gian tìm. Hãy dùng:

- Tên **ngắn và cụ thể** như `Overview`, `Dependencies`, `Logs & Traces`.
- Tiêu đề panel mô tả metric + unit + window, ví dụ `HTTP 5xx / requests (%) — rate 5m`.
- Ngưỡng màu và SLO được giải thích trong panel description; không dựa vào “xanh/đỏ” là nguồn thông tin duy nhất.
- Thứ tự từ tác động khách hàng tới chẩn đoán sâu.
- Một mục “Cách sử dụng dashboard” ngắn nếu người xem cần biết rằng có nội dung bị thu gọn hoặc nằm ở Tab khác.

### 15.2. Màn hình nhỏ

Với desktop, tab bar có thể chứa đủ bốn Tabs; trên màn hình hẹp, tiêu đề có thể bị cắt hoặc overflow. Auto grid cho panel bên trong có thể giúp responsive, nhưng thanh Tabs và menu nhóm vẫn cần thử trên thiết bị thật.

Thử ít nhất:

1. Màn hình desktop lớn.
2. Laptop có chiều ngang hẹp.
3. Nếu nhóm trực vận hành dùng điện thoại, thử chế độ di động của Grafana thực tế.

Đặc biệt với log panels, giữ chiều rộng đủ cho timestamp, labels và message. Một Row chứa 8 plots nhỏ đặt cạnh nhau có thể thỏa Grid nhưng không phục vụ điều tra vì tooltip và legends chồng lên nhau.

### 15.3. Keyboard, screen reader và màu

Không mặc định toàn bộ thao tác drag/drop hoặc chọn Tab đều dễ tiếp cận trên mọi trình duyệt. Thử:

- Dùng bàn phím để chuyển giữa Row headers/Tabs và các panels nếu được hỗ trợ.
- Đọc tiêu đề/description không dựa vào vị trí màu.
- Độ tương phản ở theme sáng/tối.
- Tên rõ ràng thay cho emoji-only tabs.
- Không đặt cảnh báo chỉ ở Tab bị ẩn/ngoài vùng cuộn mà không có chỉ báo tổng hợp.

Việc chọn layout phù hợp không thay thế những bước kiểm tra accessibility cụ thể trên Grafana version đang dùng.

## 16. Chỉnh sửa, ungroup, xóa và quản lý dashboard có provisioning

### 16.1. Ungroup không giống Delete

Ở bố cục nhóm mới, **Ungroup** có nghĩa loại bỏ tầng nhóm nhưng **giữ panels**, đồng thời có thể phải chuyển kiểu layout/nhóm con cho hợp lệ. **Delete grouping** có thể xóa cả nhóm và **các panels nằm trong nó**. Trước khi thao tác trên dashboard đang dùng:

1. Lưu hoặc xuất bản sao phù hợp với chính sách của nhóm.
2. Ghi lại số panel, panel titles và một vài UID/IDs quan trọng.
3. Thử **Ungroup** trên dashboard bản sao nếu chỉ muốn di chuyển panel lên cấp cha.
4. Nếu có nested rows/tabs, xem yêu cầu **Convert to Rows/Tabs** hoặc Auto/Custom trước khi xác nhận.
5. Kiểm tra các **repeat options**: ungroup có thể làm mất cấu hình repeat ở nhóm đang bỏ.
6. Sau thao tác, đếm lại panels và kiểm tra queries/data links/variables vẫn đúng.

Không bấm Delete chỉ vì muốn bỏ một đường viền/trang nhóm. **Ungroup** và **Delete** có hậu quả dữ liệu dashboard rất khác nhau.

### 16.2. Row headers có thể được ẩn ở layout mới

Tài liệu mới mô tả tùy chọn **Hide row header**. Khi ẩn tiêu đề, các panels có thể trông như không thuộc Row. Nhưng Row ẩn header **không thể collapse** trong chế độ được mô tả. Vì vậy, nếu mục tiêu là thu gọn nhóm logs/capacity, không ẩn tiêu đề hàng đó chỉ để trông “gọn”.

Tùy chọn **Fill screen** ở Row (khi có) điều chỉnh kích thước thể hiện, không phải cấu hình security hay thời gian query.

### 16.3. Dashboard JSON: cẩn thận giữa kiểu cũ và bố cục mới

Grafana có nhiều thế hệ mô hình lưu dashboard:

- Dashboard truyền thống thường thể hiện Row bằng các phần tử panel kiểu `row` và dữ liệu vị trí `gridPos`.
- Bố cục **Dynamic dashboards** dùng cấu trúc layout/groupings mới để biểu diễn Rows, Tabs, Auto grid, visibility và nesting.
- Cấu trúc cụ thể có thể thay đổi sau migration/upgrade; **không tự dựng JSON có các khóa `tabs`/`rows` theo suy đoán** rồi import vào production.

Khi dashboard được quản lý bằng GitOps/provisioning:

| Hạng mục | Điều phải xác minh |
| --- | --- |
| Schema/version | Có đúng định dạng dashboard của Grafana đích không? |
| Dashboard UID | Không vô tình tạo dashboard mới hoặc ghi đè dashboard khác |
| Panel identity | Panel IDs/refIds và data links còn nhất quán không? |
| Group hierarchy | Panels nằm đúng Row/Tab, không có group rỗng ngoài ý muốn |
| Data sources | UIDs thật và quyền truy vấn tồn tại ở môi trường đích |
| Variables | Defaults, Multi/All và section-level scopes nếu có |
| Repeat/visibility | Các rules được hỗ trợ và hoạt động sau import |
| Rollback | Có bản export/phiên bản Git để khôi phục khi thay layout lỗi |

**Không có JSON mẫu “dùng cho mọi phiên bản”** được giả định trong bài này. Hãy xuất mô hình từ **một dashboard do chính Grafana mục tiêu tạo và lưu**, so diff sau khi đổi Rows/Tabs, sau đó mới tích hợp vào pipeline.

### 16.4. Phân quyền trong dashboard

Nhóm panel chỉ là giao diện. Muốn tách dashboard cho các đội có quyền khác nhau, dùng **folder/dashboard permissions, data source permissions và backend roles**. Dù Tab nào đó không hiển thị, data source/queries trong cấu hình vẫn có thể cần được bảo vệ ở backend. Đừng dựa vào collapse/show-hide/section variables để chống truy cập không được phép.

## 17. Bảng chẩn đoán lỗi Rows/Tabs

| Triệu chứng | Nguyên nhân khả dĩ | Kiểm tra/cách xử lý |
| --- | --- | --- |
| Không thấy nút Add tab | Grafana version cũ, feature config hoặc quyền/layout | Xem version và UI Edit, dùng Rows/links nếu không hỗ trợ |
| Không thể tạo Tab trong Tab | Cấu trúc lồng không được phép | Đặt Row trung gian nếu phù hợp và được hỗ trợ |
| Không thể trộn Row và Tab ở cùng cấp | Sibling groupings dùng cùng loại | Chọn một loại nhóm ở cấp đó hoặc dùng Row cha chứa Tabs |
| Panel bị “mất” sau khi group | Nằm ở Tab khác, Row thu gọn hoặc grouping bị ẩn | Mở Content outline và kiểm tra hierarchy |
| Panel biến mất sau Delete row/tab | Xóa grouping kèm descendants | Khôi phục từ bản sao/Git/version theo quy trình |
| Ungroup xong mất cấu hình repeat | Repeat config gắn với group đã bỏ | Tạo lại repeat có chủ đích, kiểm tra thông báo |
| Row header biến mất, không thu gọn được | Bật Hide row header | Hiển thị header nếu cần collapse |
| Row gọn nhưng Prometheus vẫn chạy queries | Collapse không bảo đảm dừng query | Đo backend requests; tối ưu query hoặc chia dashboard |
| Đổi service nhưng chỉ một Tab đổi | Queries/section variables scopes khác nhau | Xem nội suy và section vs dashboard variables |
| Hai Tabs có cùng time range nhưng khác mốc | Panel-level time overrides hoặc timezones khác | Kiểm tra panel query options và timestamp |
| Show/hide rule không có | Layout Custom hoặc phiên bản chưa hỗ trợ | Kiểm tra Auto grid, loại rule và version |
| Tab ẩn bị tưởng không có sự cố | Chỉ xem Tab hiện hành | KPI tổng hợp/alert riêng, nhãn điều hướng rõ |
| Sau import bố cục lệch | Schema/layout engine khác version, conversion | Export trên bản đích, kiểm tra migration và rollback |
| Logs rỗng khi mở Tab | Loki selector/retention/quyền/ingestion | Query Inspector và Explore; không đổ lỗi ngay cho Tab |
| Link tới Tempo không mở | Derived field/UID/quyền/time range sai | Kiểm tra trace ID, link encoding và data source |
| Dashboard tải chậm do repeated tabs | Multi/All quá nhiều hoặc queries nặng | Giới hạn variable options, đo query count |
| Một panel trong repeated group lấy dữ liệu panel gốc | `-- Dashboard --` datasource reference không tự remap | Dùng nguồn/query độc lập hoặc kiểm tra refs cho từng bản lặp |

## 18. Bài thực hành A — Chọn Row hay Tab từ yêu cầu thật

### 18.1. Đề bài

Đội SRE có một dashboard quan sát `checkout`. Dữ liệu cần trình bày:

| Nhóm thông tin | Số panels | Đặc điểm |
| --- | ---: | --- |
| KPI 5xx, request rate, p95, SLO | 4 | Phải xem ngay khi mở |
| Dependency payment và database | 3 | Xem khi đã biết sự cố cần khoanh vùng |
| Loki error logs | 2 | Cần không gian rộng, có thể dài |
| Traces/Tempo links | 2 | Chỉ mở khi điều tra request cụ thể |
| CPU, RAM, pod restarts, queue | 4 | Chủ yếu cho đội hạ tầng |
| Deployment annotations và runbook | 2 | Hữu ích khi nhiều giả thuyết còn mở |

**Yêu cầu:** thiết kế tối đa **hai tầng điều hướng** nếu phù hợp, bảo đảm KPI luôn dễ thấy; nêu phương án khi Grafana có Tabs và khi chỉ có Rows.

### 18.2. Đáp án gợi ý: có Tabs

~~~text
Dashboard — Checkout Incident Workspace
Global variables: environment, service; shared time range

Row 1: KPI chung (4 panels, mở mặc định)
Row 2: Điều tra
  Tab "Dependencies": 3 panels + deployment annotation
  Tab "Evidence": 2 Loki logs + 2 trace links
  Tab "Capacity": 4 panels
  Tab "Runbook": hướng dẫn xử lý và liên kết
~~~

**Giải thích:** Row KPI duy trì trạng thái tổng quan. Row điều tra đóng vai trò parent để các Tabs không xung đột về kiểu grouping ở cấp đầu. Người xem điều hướng theo **công việc cần làm**, không cần biết backend bên trong.

Nếu phiên bản yêu cầu giới hạn nesting/nhóm khác, điều chỉnh trong UI và ghi lại. Không cố tạo cấu trúc ngoài khả năng hỗ trợ.

### 18.3. Đáp án gợi ý: không có Tabs

~~~text
Dashboard — Checkout Incident Workspace

▼ Row "KPI chung" (4 panels)
▶ Row "Dependencies" (3 panels)
▶ Row "Evidence — Loki & Tempo" (4 panels)
▶ Row "Capacity" (4 panels)
▶ Row "Runbook & Deploy" (2 panels)
~~~

Cấu trúc này ưu tiên Rows có tiêu đề rõ, mặc định mở KPI và đóng các khu vực chuyên sâu. Nếu logs/traces quá nặng hoặc dành cho nhóm có quyền khác nhau, chuyển thành **dashboard riêng với dashboard links** thay vì một Row khổng lồ.

### 18.4. Câu hỏi phản biện

1. Tại sao không giấu error rate vào Tab `Evidence`?
2. Nếu người dùng cần thấy payment timeout **cùng lúc** với 5xx rate, nên đặt ở đâu?
3. Nếu `Capacity` đòi quyền source khác, Tab có đủ bảo mật không?
4. Nếu một Row có 20 panels, collapse có bảo đảm giảm số query không?
5. Nếu thay `service` ở cấp dashboard nhưng Tab `Evidence` có section variable riêng, cần kiểm tra gì?

**Trả lời định hướng:** KPI cần dễ thấy; hai biểu đồ cần so trực tiếp nên đặt cùng vùng hoặc dùng Explore Split View; Tabs không tạo ACL; collapse cần đo hiệu năng; section variable có thể override/fallback và phải kiểm tra query sau nội suy.

## 19. Bài thực hành B — Tạo, kiểm tra và bàn giao dashboard

### 19.1. Điều kiện thực hành

- Có Grafana đã cấu hình ít nhất một data source có dữ liệu hoặc có môi trường học được cấp sẵn.
- Người học có quyền tạo/sửa dashboard thử nghiệm.
- Có thể dùng Prometheus `up` nếu không có metric ứng dụng; nếu dữ liệu Loki/Tempo không tồn tại, ghi **chưa thử được** và dùng panels placeholder có mô tả thay vì bịa logs/traces.
- Nếu Tabs không có trên bản đang dùng, làm phương án Rows và nêu giới hạn phiên bản. Không tự bật tính năng preview ở production.

### 19.2. Các bước

1. Tạo dashboard `Checkout Layout Lab` và đặt time range `Last 30 minutes`, sau đó có thể chọn một khoảng tuyệt đối để kiểm thử tái hiện.
2. Tạo 4 panels đơn giản: `up` (Prometheus), một query metrics app thật nếu có, một panel mô tả trạng thái Loki và một panel hướng dẫn liên kết Tempo.
3. Nhóm 2 panels metrics vào Row `Sức khỏe`. Nhóm 2 panels còn lại vào Row `Investigation`.
4. Thu gọn/mở rộng `Investigation`, xác nhận các panels vẫn có thể mở lại, không bị xóa.
5. Nếu bản hỗ trợ Tabs, dùng Row `Investigation` làm cha và tạo hai Tabs: `Logs`, `Traces`. Chuyển đúng panel vào từng Tab.
6. Kiểm tra nội dung bằng **Content outline** nếu có, ghi số panels và cấu trúc cây.
7. Chuyển `Investigation` giữa Auto grid/Custom (nếu có), quan sát sự thay đổi kích cỡ panel và số cột.
8. Tạo một dashboard variable `environment` chỉ khi telemetry có nhãn tương ứng; nếu không, dùng variable mẫu cho giao diện mà không gắn vào query và ghi giới hạn.
9. Nếu có section-level variables, thử dùng một biến cấp nhóm với giá trị khác và đối chiếu phạm vi ảnh hưởng; không đổi time range của một group rồi suy đó là độc lập khi thực chất time range chung.
10. Nếu có repeat/conditional show-hide, thử trên bản sao nhỏ, dùng một/two variable values; không bật All với danh sách lớn.
11. Lưu, tải lại, chuyển tabs/collapse, kiểm tra URL dashboard, time range và quyền View.
12. Mở Query Inspector cho ít nhất một panel thực, xác minh raw data, source UID và filter không đổi khi chỉ thao tác grouping.

### 19.3. Bảng kết quả cần ghi

~~~text
Dashboard UID/folder:
Grafana version và chế độ layout:
Có Row? Có Tab? Bằng chứng UI:
Sơ đồ hierarchy sau lưu:
Tên từng Row/Tab và panel trực thuộc:
KPI có dễ thấy khi mở mặc định không?
Time range và timezone:
Data source UIDs, queries/refIds:
Variables cấp dashboard và cấp grouping (nếu hỗ trợ):
Auto/Custom mode:
Repeat/show-hide và giới hạn đã kiểm chứng:
Hành vi sau collapse/switch tab:
Số request backend trước/sau (nếu đo):
Quyền thử nghiệm và lỗi còn tồn tại:
Kết luận: PASS / FAIL / CHƯA XÁC MINH:
~~~

**Tiêu chí đạt:** Rows/ Tabs hiển thị đúng nhóm panel; các panels/query không mất sau lưu và tải lại; người học giải thích được vì sao chọn bố cục, phiên bản đang hỗ trợ gì, và vì sao một nhóm ẩn **không đồng nghĩa** telemetry hoặc quyền không tồn tại.

### 19.4. Bài tập nâng cao: refactor một dashboard dài

Có một dashboard cũ với 18 panels xếp liên tục, sáu panel nặng LogQL và hai panels dùng `-- Dashboard --` data source. Người học cần:

- Vẽ cây bố cục mới với **Row KPI** và nhóm Investigation.
- Chọn Rows hay Tabs tùy khả năng hỗ trợ.
- Xác định các panels nào cần ở cùng Tab/Row để so sánh trực tiếp.
- Trước khi repeat groups, nhận diện rủi ro `-- Dashboard --` references.
- Thiết kế kế hoạch đo query cost thay vì giả định collapse sẽ tự giảm tải.
- Lập phương án rollback từ dashboard backup/Git.

Đáp án hợp lý có thể khác nhau theo quyền, số nguồn và cách người xem làm việc. Được đánh giá bằng **lý do lựa chọn, bằng chứng Inspector và giới hạn được nói rõ**.

## 20. Checklist và nguồn tham khảo

### 20.1. Checklist kiểm tra trước khi công bố

- [ ] Đã xác minh phiên bản Grafana, layout engine và quyền Edit.
- [ ] Nếu dùng Tabs, bản mục tiêu thực sự hỗ trợ trong môi trường này; không dựa trên UI screenshot bản khác.
- [ ] KPI quan trọng ở vị trí dễ thấy ngay khi mở dashboard.
- [ ] Tên Rows/Tabs thể hiện công việc, service hoặc loại tín hiệu rõ ràng.
- [ ] Cấu trúc nhóm không vi phạm quy tắc nesting/sibling của phiên bản hiện tại.
- [ ] Các panels cần so sánh cùng lúc không bị tách qua hai Tabs mà không có công cụ so sánh khác.
- [ ] Row collapse/expand hoạt động sau lưu và tải lại; panel không vô tình bị xóa.
- [ ] Auto grid/Custom được chọn theo mục tiêu và thiết bị sử dụng.
- [ ] Variable scopes, section filters và current values được kiểm tra sau khi đổi Tab/Row.
- [ ] Time range, units, service/environment và data source UID của các nhóm được ghi rõ.
- [ ] Repeat và conditional visibility chỉ dùng khi phiên bản/layout hỗ trợ; kiểm soát cardinality.
- [ ] Không coi collapse/hidden tab là cơ chế bảo mật hoặc biện pháp chắc chắn để dừng queries.
- [ ] Quyền ở folder/dashboard/data source và backend được thiết lập độc lập.
- [ ] Các liên kết Explore/Loki/Tempo giữ đúng trace ID, variable values và time range.
- [ ] Ungroup/Delete được phân biệt và có bản sao trước khi đổi cấu trúc đang vận hành.
- [ ] JSON/provisioning được xuất/so sánh từ **Grafana mục tiêu**, có phương án rollback.
- [ ] Dashboard đã được xem trên màn hình người dùng thực tế và với role View.
- [ ] Các panels còn trả kết quả phù hợp qua Query Inspector, không chỉ “nhìn có hình”.
- [ ] Người học có thể giải thích khi nào **Rows đủ**, khi nào **Tabs có ích**, và khi nào nên tách thành dashboards khác nhau.

**Kết luận:** Rows tổ chức luồng đọc dọc và hỗ trợ thu gọn; Tabs tạo các ngữ cảnh có thể chuyển nhanh khi phiên bản hỗ trợ. Khi kết hợp hợp lý với **Auto grid/Custom**, variables, data links và truy vấn có scope rõ, dashboard Grafana trở thành giao diện điều tra sự cố thay vì một trang chứa nhiều biểu đồ không liên kết. Phải xem việc nhóm panel là **thiết kế thông tin**, không phải cách sửa dữ liệu hay ranh giới quyền truy cập.

### 20.2. Tài liệu chính thức

Các nguồn dưới đây giúp đối chiếu **version**, hành vi groupings và giao diện hiện tại:

- Grafana — Dashboard panel groupings, Rows/Tabs, nesting, section variables, ungroup: https://grafana.com/docs/grafana/latest/visualizations/dashboards/build-dashboards/create-dashboard/dashboard-groupings/
- Grafana — Create dashboards, Auto grid/Custom, repeat/show-hide: https://grafana.com/docs/grafana/latest/visualizations/dashboards/build-dashboards/create-dashboard/
- Grafana — Panels and visualizations: https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/
- Grafana — Configure panel options và repeating panels: https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/configure-panel-options/
- Grafana — Dashboard variables: https://grafana.com/docs/grafana/latest/visualizations/dashboards/variables/
- Grafana — Prometheus data source: https://grafana.com/docs/grafana/latest/datasources/prometheus/
- Grafana — Loki data source: https://grafana.com/docs/grafana/latest/datasources/loki/
- Grafana — Tempo data source: https://grafana.com/docs/grafana/latest/datasources/tempo/
- Grafana — Dynamic dashboards (experimental, Grafana 12.0, 2025-04-10): https://grafana.com/whats-new/2025-04-10-dynamic-dashboards/
- Grafana — Dynamic dashboards public preview (12.4, 2026-01-14): https://grafana.com/whats-new/2026-01-14-dynamic-dashboards-in-public-preview/
- Grafana — Dynamic dashboards GA (Grafana 13, 2026-04-08): https://grafana.com/whats-new/2026-04-08-dynamic-dashboards-is-now-generally-available/

Các trang `latest` có thể mô tả cách bố trí mới hơn instance trong bài lab. Khi có khác biệt, ghi **version thực tế, trạng thái hỗ trợ, query context và kết quả thao tác đã kiểm chứng**. Không giả định demo/screenshot trên tài liệu là bằng chứng rằng Grafana người học đã bật cùng tính năng.

