# Phân biệt bố cục tự sắp xếp với lưới tùy chỉnh theo phiên bản

## 1. Mục tiêu bài học

Trong chương **Bố cục linh hoạt** của module **OBSERVABILITY_VISUALIZATION_GRAFANA**, kỹ sư thiết kế dashboard Grafana để trực quan hóa metrics, logs, traces từ Prometheus, Loki, Tempo hoặc các nguồn tương thích. Một dashboard có thể chứa Stat về sức khỏe dịch vụ, Time series về lưu lượng, Heatmap phân bố latency, Table top lỗi, logs và liên kết sang trace. **Bố cục** quyết định người trực vận hành nhìn thấy điều gì trước, các panel có dễ đọc trên màn hình khác nhau không, và việc thêm/bớt panel có làm hỏng bố cục hay không.

Grafana có hai cách bố trí panel cần phân biệt:

1. **Auto grid** — bố cục **tự sắp xếp**: Grafana điều chỉnh kích thước và vị trí panel để lấp đầy lưới theo các quy tắc tổng thể, thay vì người dùng định vị riêng từng panel.
2. **Custom layout** — **lưới tùy chỉnh**: người dùng chủ động kéo thả và thay đổi chiều rộng, chiều cao của từng panel để tạo thứ bậc thông tin.

Những lựa chọn này **phụ thuộc phiên bản, dashboard schema và chế độ chỉnh sửa**. Trên Grafana đời cũ, người dùng chủ yếu gặp lưới cố định kiểu truyền thống; ở các bản có **Dynamic dashboards**, Auto grid và Custom là hai chế độ bố cục rõ ràng. Không nên hướng dẫn “nhấp Auto grid” mà không kiểm tra môi trường có tính năng ấy.

Sau bài, người học có thể:

- Giải thích ưu/nhược của Auto grid và Custom theo **khả năng đọc, tính linh hoạt, màn hình nhỏ và công bảo trì**.
- Nhận biết bố cục đang dùng và khả năng chuyển đổi bằng giao diện Grafana phù hợp phiên bản.
- Điều chỉnh **Min column width, Max columns, Row height** trong Auto grid khi tùy chọn được cung cấp; biết vì sao không thể tùy ý kéo góc từng panel.
- Thao tác **di chuyển, thay đổi kích thước** panel trong Custom và nhận diện lưới cổ điển `gridPos`.
- Lựa chọn vị trí cho các panel quan trọng khi điều tra sự cố, thay vì chỉ sắp xếp để “đẹp mắt”.
- Kết hợp **Rows, Tabs, Variables, Repeat** và **Show/hide rules** một cách có điều kiện theo phiên bản.
- Kiểm tra dashboard khi chuyển bố cục, trên các kích thước màn hình khác nhau và với tài khoản Viewer.
- Giữ ổn định nội dung dashboard khi quản lý JSON, provisioning và nâng cấp Grafana.

> **Phạm vi:** Bài tập trung vào **panel layout** và cách kiểm chứng khả năng theo phiên bản. Các truy vấn PromQL/LogQL minh họa chỉ chạy khi có data source/labels phù hợp. Auto grid không tự tạo metrics, Custom không thay đổi dữ liệu nguồn, và layout không phải cơ chế phân quyền.

## 2. “Bố cục” là gì, khác “visualization” và “query” như thế nào?

Một dashboard có ba lớp cần tách:

| Lớp | Chịu trách nhiệm | Ví dụ |
|---|---|---|
| **Query / Data source** | Chọn dữ liệu và phép tính | PromQL tính request/s; LogQL lọc logs; Tempo tra trace |
| **Visualization / Panel** | Trình bày dữ liệu bên trong một panel | Stat, Time series, Table, Heatmap, Logs |
| **Dashboard layout** | Quyết định vị trí, kích thước, thứ tự và nhóm panel | Auto grid, Custom, Rows, Tabs |

Chuyển Time series từ Custom sang Auto grid **không đổi biểu thức PromQL**, không tự sửa unit hay threshold. Nó thay đổi **không gian trình bày**, có thể khiến legend, tên trục, tooltip, bảng và các thông tin quan trọng bị cắt/ngắt theo cách khác.

Ví dụ một Stat “HTTP 5xx = 6,2%” cần đủ lớn để đọc từ xa; một Table liệt kê 40 pod DOWN cần đủ rộng cho tên pod/namespace và đủ cao để đọc nhiều hàng; một Time series cần trục thời gian đủ rộng để thấy đỉnh lỗi. Bố trí cả ba panel trong những ô kích thước đồng nhất có thể tiện quản lý, nhưng không phải lúc nào tối ưu cho phân tích sự cố.

### 2.1. Thứ bậc quan sát nên đi từ tổng quan đến nguyên nhân

Một cách tổ chức thực tế:

~~~mermaid
flowchart TD
    A[Hàng đầu: 4 Stat<br/>Traffic / 5xx / p95 / Targets DOWN] --> B[Hàng giữa: Time series<br/>traffic, error rate, latency]
    B --> C[Phần điều tra: Logs / Table<br/>top errors, pods, deployments]
    C --> D[Explore / Tempo traces<br/>liên kết và phân tích chi tiết]
~~~

Người trực thường cần trả lời ba câu hỏi theo thứ tự:

1. **Có sự cố không?** — Stat, error rate, trạng thái nguồn.
2. **Sự cố bắt đầu khi nào, tác động ở đâu?** — Time series, Table/Heatmap, variables.
3. **Vì sao xảy ra?** — logs, traces, drilldown trong Explore.

Bố cục hợp lý giúp câu trả lời xuất hiện theo thứ tự ấy. Dùng Auto hay Custom là **quyết định phương tiện**, không phải mục đích cuối.

## 3. Nhận biết khả năng bố cục theo phiên bản Grafana

Giao diện và tên tùy chọn thay đổi theo các giai đoạn phát triển. Cần kiểm tra **phiên bản Grafana đang chạy**, edition, tính năng được bật và loại dashboard đang chỉnh sửa; tuyệt đối không suy ra chỉ từ hình ảnh một bài hướng dẫn cũ.

| Mốc phát triển | Trải nghiệm bố cục cần lưu ý | Khuyến nghị |
|---|---|---|
| **Grafana cổ điển** (đặc biệt các bản trước Dynamic dashboards) | Lưới panel có thể kéo/thay kích thước thủ công, thường lưu bằng `gridPos` trong Classic JSON | Dùng quy trình drag-and-drop truyền thống; không tìm Auto grid nếu UI không có |
| **Grafana 12.0** (2025) | Dynamic dashboards và schema mới xuất hiện ở giai đoạn **experimental** | Không coi mọi cài đặt Grafana 12 đều có Auto grid; kiểm tra cấu hình/feature flags và chính sách production |
| **Grafana 12.4** (đầu 2026) | Dynamic dashboards với Auto grid, Custom, Tabs, Show/hide ở giai đoạn **public preview** | Học khả năng, nhưng kiểm tra độ ổn định/điều kiện hỗ trợ của bản đang dùng |
| **Grafana 13.0** (tháng 4/2026) | Dynamic dashboards đạt **general availability**; Auto grid và Custom là hai kiểu panel layout chính | Có thể thiết kế Auto/Custom theo dashboard/nhóm khi UI hỗ trợ |
| **Grafana 13.2** (tháng 8/2026) | Giao diện chỉnh sửa Auto grid có chỉ báo và nhắc khi người dùng cố resize thủ công | Dùng thông báo để chỉnh cấu hình Auto hoặc chuyển Custom |

**Chú ý:** số phiên bản chỉ giúp định hướng khả năng, không bảo đảm cấu hình của một Grafana Cloud/self-managed cụ thể. Bản vá, feature flags, quyền, dashboard được import và phiên bản tài liệu có thể khác. Một số tài liệu giao diện có thể mô tả **mặc định khởi tạo** khác nhau; khi thực hành hãy **nhìn trực tiếp Layout đang được chọn**, không dựa vào giả định “dashboard mới luôn là Auto” hay “luôn là Custom”.

Nguồn chính thức cho các mốc: [Dynamic dashboards ở Grafana 12 (experimental)](https://grafana.com/whats-new/2025-04-10-dynamic-dashboards/), [Public preview 12.4](https://grafana.com/whats-new/2026-01-14-dynamic-dashboards-in-public-preview/), [General availability 13.0](https://grafana.com/whats-new/2026-04-08-dynamic-dashboards-is-now-generally-available/), [Cải tiến UI Auto layout 13.2](https://grafana.com/whats-new/2026-08-05-improved-auto-layout-indication-when-editing-dashboards/).

### 3.1. Cách kiểm tra nhanh trong môi trường thật

1. Xem phiên bản Grafana qua mục **About**, phần quản trị hoặc thông tin do người vận hành cung cấp; vị trí có thể khác giữa bản.
2. Mở **một dashboard thử nghiệm**, không sửa ngay dashboard production quan trọng.
3. Chọn **Edit**, mở **Dashboard options** hoặc chọn vùng/row/tab chứa panels.
4. Tìm mục **Layout**, **Auto grid**, **Custom** hoặc chế độ tương ứng.
5. Nếu chỉ thấy panel drag-and-drop truyền thống mà không có lựa chọn layout, ghi lại trạng thái đó và dùng phần **lưới tùy chỉnh cổ điển** của bài.
6. Kiểm tra quyền: tài khoản **Viewer** có thể xem nhưng không nhất thiết có quyền chỉnh dashboard; đừng nhầm thiếu nút Edit do quyền với thiếu tính năng Auto grid.

**Đầu ra của bước kiểm tra:** ghi ngắn `Version / Layout selector có hoặc không / Layout hiện tại / Có thể edit không` trước khi làm bài thực hành.

## 4. Auto grid: Grafana tự bố trí các panel

Trong **Auto grid**, Grafana quản lý vị trí và kích thước panels nhằm tạo lưới đồng đều theo không gian hiện có. Khi màn hình hoặc số panels thay đổi, layout có thể tự điều chỉnh để phù hợp các ràng buộc đã thiết lập.

Nên bắt đầu với Auto grid khi:

- Dashboard có nhiều panel **cùng mức ưu tiên**, kích thước gần tương đương.
- Cần dùng chung trên desktop, laptop và màn hình có chiều rộng khác nhau.
- Panel **lặp theo variable**, số panel có thể thay đổi.
- Muốn giảm công sức kéo chỉnh từng ô khi thêm/xóa một panel.
- Muốn sử dụng **Show/hide rules** và để layout tự lấp không gian sau khi panel bị ẩn, nếu phiên bản hỗ trợ.

### 4.1. Tham số thường gặp của Auto grid

| Tùy chọn | Ý nghĩa | Ví dụ tư duy |
|---|---|---|
| **Min column width** | Chiều rộng tối thiểu mong muốn cho mỗi panel/cột | Stat có thể dùng ô hẹp hơn Table dài |
| **Max columns** | Giới hạn số cột tối đa trong một hàng | Không để 8 ô rất bé trên màn hình lớn |
| **Row height** | Chiều cao hàng theo preset hoặc giá trị tùy chỉnh | Time series cần cao hơn các Stat nhỏ |
| **Fill screen** | Tùy chọn lấp chiều cao màn hình khi bản đang dùng cung cấp | Phù hợp màn hình quan sát tập trung |
| **Auto fit** | Một số phiên bản/thử nghiệm hỗ trợ cao theo nội dung, nhất là Table/Text | Không coi là luôn có hoặc luôn ổn định |

Không nên sao chép nguyên **giá trị pixel** từ màn hình 4K sang laptop. Trước hết xác định **độ rộng đủ đọc nhãn, tooltip và legend**, rồi thử một số chiều rộng màn hình thật. Một thiết lập Max columns chỉ định **trần**, không nhất thiết số cột cố định trong mọi cửa sổ.

**Ví dụ minh họa, không phải cấu hình bắt buộc:** dùng **Max columns = 3**, min column width đủ cho Time series, row height `Standard`. Trên màn hình đủ rộng có thể hiển thị ba panel mỗi hàng; khi thu hẹp màn hình, Auto grid có thể giảm số cột để giữ kích thước panel dễ đọc.

### 4.2. Minh họa bố cục tự động

~~~text
Màn hình rộng (ví dụ)
+-----------------+-----------------+-----------------+
| Service traffic | HTTP 5xx %      | p95 latency     |
+-----------------+-----------------+-----------------+
| Pod health      | Error logs      | Deploy events   |
+-----------------+-----------------+-----------------+

Màn hình hẹp (cùng những panels, minh họa cách tái xếp)
+----------------------+----------------------+
| Service traffic      | HTTP 5xx %           |
+----------------------+----------------------+
| p95 latency          | Pod health           |
+----------------------+----------------------+
| Error logs           | Deploy events        |
+----------------------+----------------------+
~~~

Số cột thực và cách phân bố do **phiên bản, cấu hình Auto grid và kích thước container** quyết định. Ví dụ ASCII chỉ mô tả nguyên lý, không phải bảo đảm Grafana sẽ có đúng thứ tự trên mọi thiết bị.

### 4.3. Vì sao kéo góc panel không thay đổi chiều rộng?

Trong Auto grid, việc resize một panel **không phải thao tác chính để thiết kế kích thước riêng**. Nếu cố kéo góc, một số phiên bản hiển thị lời nhắc:

- **Edit auto layout:** thay Min column width, Max columns, Row height hoặc tham số Auto tương ứng.
- **Switch to custom layout:** chuyển sang Custom để kích thước/vị trí panel được điều khiển riêng.

Đây là hành vi hợp lý, **không nhất thiết là lỗi giao diện hoặc lỗi quyền**. Trước khi báo bug “không resize được”, hãy kiểm tra chế độ Layout của vùng chứa panel.

### 4.4. Giới hạn của Auto grid

Auto grid có thể kém phù hợp khi:

- Một **Time series chính** cần rộng gấp đôi Stat cạnh bên.
- Bảng logs/trace details chứa text dài, nhiều cột hoặc nhiều hàng cần chiều rộng/chiều cao riêng.
- Dashboard cần **bản đồ/canvas lớn** cùng các ô nhỏ xung quanh.
- Người dùng yêu cầu một bố cục cố định, có thứ bậc thị giác rất cụ thể.

Khi đó có thể chuyển vùng phù hợp sang **Custom**, hoặc chia dashboard bằng Rows/Tabs nếu phiên bản cho phép. Không cần đổi toàn bộ dashboard sang Custom chỉ vì một nhóm panel cần ưu tiên khác; hãy kiểm tra **layout của từng vùng chứa**.

## 5. Custom layout: lưới tùy chỉnh theo ý định người thiết kế

Trong **Custom**, người biên tập có thể **kéo thả** và **resize** từng panel. Đây là trải nghiệm tương tự lưới dashboard truyền thống của Grafana, phù hợp khi chiều rộng hoặc chiều cao của mỗi panel phải khác nhau.

Nên chọn Custom khi:

- Một biểu đồ lỗi/latency phải chiếm phần lớn màn hình vì đây là tín hiệu chính.
- Nhóm KPI (Stat) chỉ cần những ô nhỏ; Table và Logs cần những ô lớn.
- Bố cục “trái: metrics, phải: context” giúp điều tra tốt hơn.
- Cần duy trì chiều rộng tương đối cố định của một panel đặc biệt trong một row.
- Có bản thiết kế/dashboard vận hành đã kiểm chứng và muốn giữ vị trí ưu tiên.

### 5.1. Minh họa phân bố bất đối xứng

~~~text
+------------------------------------------------+-----------------------+
| HTTP 5xx & request rate — Time series (rộng)   | 5xx % — Stat          |
|                                                +-----------------------+
|                                                | p95 latency — Stat    |
+---------------------------+--------------------+-----------------------+
| Pods DOWN — Table         | Error logs / Loki                          |
|                           |                                            |
+---------------------------+--------------------------------------------+
~~~

Ý tưởng không nằm ở việc chính xác mỗi panel có bao nhiêu pixels, mà là **đặt panel quan trọng nhất trong tầm mắt**, dành không gian cho nhãn dài và thông tin điều tra.

### 5.2. Cách resize và di chuyển trong Custom

1. Mở dashboard ở **Edit mode**.
2. Chọn Layout = **Custom** tại dashboard hoặc nhóm chứa panels, nếu có chế độ này.
3. Để thay kích thước, kéo **góc dưới–phải** của panel khi UI hỗ trợ.
4. Để đổi vị trí, kéo panel bằng tiêu đề/điểm điều khiển tương ứng tới vị trí mới; chờ vị trí đích được đánh dấu rồi thả.
5. Quan sát panel khác có dịch chuyển, che lấp hoặc dồn xuống không.
6. Lưu dashboard, thoát Edit và kiểm tra ở chế độ xem, cả laptop lẫn màn hình lớn.

Trên phiên bản cổ điển, thao tác có thể là **drag/resize** trực tiếp trên lưới mà không cần mở sidebar Layout. Với Dynamic dashboards, có thể cần chọn **đúng container** trước khi thay layout. Hãy coi tên lệnh là định hướng, không phải chỉ dẫn khẳng định mọi bản giống nhau.

### 5.3. Rủi ro khi Custom

- Panel bố trí hợp màn hình lớn nhưng **chú giải/trục bị chật** trên laptop.
- Thêm một panel vào giữa làm những panel bên dưới dịch chuyển và kéo dài trang.
- Các panel có chiều cao không đều khiến Table/Logs mất cân đối với biểu đồ kế bên.
- Người vận hành hiểu nhầm thứ tự đọc nếu vị trí panel không đi theo luồng điều tra.
- Chuyển sang Auto có thể mất **ý định bố trí riêng**; cần sao lưu/so sánh trước khi chuyển.

Với Custom, cần dành thời gian kiểm tra **ít nhất hai kích thước màn hình** và thao tác khi dashboard có nhiều panel hơn lúc thiết kế.

## 6. So sánh Auto grid và Custom theo tiêu chí cụ thể

| Tiêu chí | **Auto grid** | **Custom layout** |
|---|---|---|
| Ai định vị panel? | Grafana theo các quy tắc chung | Người biên tập theo từng panel |
| Điều chỉnh kích thước riêng | Không phải thao tác chính; dùng cấu hình Auto hoặc đổi chế độ | Kéo góc/chỉnh kích thước thủ công |
| Chiều rộng các panel | Thường theo lưới tự cân chỉnh | Có thể đặt panel rộng/hẹp khác nhau |
| Khi đổi kích thước màn hình | Tự bố trí lại theo ràng buộc | Dựa vào lưới và hành vi responsive của UI, cần kiểm thử |
| Khi thêm/xóa nhiều panel | Ít công căn chỉnh | Có thể cần chỉnh lại vị trí |
| Panel có vai trò ngang nhau | Thường rất phù hợp | Làm được nhưng tốn công hơn |
| Panel phải nổi bật/chiếm nhiều không gian | Khó kiểm soát riêng | Phù hợp hơn |
| Repeated panels | Dễ thích ứng với tập panel biến động | Có quy tắc repeat riêng tùy phiên bản |
| Show/hide panel theo rules | Được hỗ trợ trong chế độ Dynamic Auto grid phù hợp | Các tài liệu Dynamic hiện hành **không hỗ trợ show/hide rules cho panel trong Custom** |
| Tính di động giữa các bản Grafana | Cần có Dynamic dashboards/Auto grid | Kiểu lưới thủ công quen thuộc từ Grafana cổ điển |
| Nguy cơ chính | Panel không đủ cao/rộng cho nội dung đặc biệt | Layout kém linh hoạt khi màn hình thay đổi |

**Không có “chế độ tốt nhất” cho mọi dashboard.** Nếu dashboard cần 12 Stat giống nhau, Auto grid thường gọn. Nếu cần một biểu đồ latency chiếm hai phần ba chiều ngang và một Table chiếm phần còn lại, Custom có thể phù hợp hơn.

### 6.1. Phép thử quyết định

~~~mermaid
flowchart TD
    A[Thiết kế nhóm panel mới] --> B{Phiên bản có Auto grid?}
    B -->|Không| C[Custom / lưới cổ điển]
    B -->|Có| D{Các panel cần kích thước<br/>rất khác nhau?}
    D -->|Có| E[Custom layout]
    D -->|Không| F{Có repeat / show-hide<br/>hoặc nhiều màn hình?}
    F -->|Có| G[Auto grid]
    F -->|Không| H[Thử Auto và Custom<br/>chọn theo khả năng đọc]
    C --> I[Kiểm tra dashboard ở View mode]
    E --> I
    G --> I
    H --> I
~~~

Đây là **cây quyết định hướng dẫn**, không phải giới hạn kỹ thuật bắt buộc. Nếu Custom đã đọc tốt trên các màn hình cần phục vụ, không cần đổi chỉ vì Auto mới hơn. Nếu Auto làm mất thông tin quan trọng, cần đổi cấu hình hoặc nhóm panel.

## 7. Lưới cổ điển và định dạng JSON: hiểu để không chỉnh sai

Các dashboard kiểu **Classic JSON** trong Grafana truyền thống lưu vị trí panel bằng đối tượng `gridPos`. Một ví dụ **minh họa cấu trúc**:

~~~json
{
  "id": 7,
  "type": "timeseries",
  "title": "Checkout - HTTP 5xx rate",
  "gridPos": {
    "x": 0,
    "y": 0,
    "w": 16,
    "h": 9
  }
}
~~~

Trong **Classic grid**:

- `x`: vị trí bắt đầu theo chiều ngang.
- `y`: vị trí bắt đầu theo chiều dọc.
- `w`: chiều rộng, đo theo **đơn vị cột của lưới 24 cột**.
- `h`: chiều cao theo đơn vị lưới; tài liệu Classic mô tả mỗi đơn vị khoảng **30 px**.

Ví dụ `x=0, w=16` nghĩa panel chiếm **16 trong 24 cột** của lưới cổ điển. Nó **không phải** 16 pixels, 16% chiều rộng hay “16 cột” của Auto grid. Auto grid hiện đại có cấu hình **Max columns** riêng và có thể điều chỉnh theo màn hình; **đừng nhầm hai hệ tọa độ**.

### 7.1. Ba họ dashboard JSON cần phân biệt

Tài liệu Grafana về dashboard JSON phân biệt:

| Họ schema | Đặc trưng | Cảnh giác |
|---|---|---|
| **Classic** | JSON dashboard truyền thống, có `panels` và thường `gridPos` | Phù hợp tài liệu/export/dashboard cũ |
| **V1 Resource** | Bọc kiểu Kubernetes resource, `spec` chứa mô hình Classic | API/provisioning có wrapper khác Classic thuần |
| **V2 Resource** | Mô hình hiện đại với `elements`, `layout`, `variables`, `timeSettings`; hỗ trợ advanced layouts | Không sửa bằng cách giả định có `panels[].gridPos` đúng như Classic |

Việc Grafana 13 chuyển Dynamic dashboards sang sử dụng schema mới giúp các layout nâng cao có mô hình dữ liệu riêng. **Không nên chép nguyên object `gridPos` vào V2 JSON** rồi chờ Grafana tạo Auto grid. Nếu tổ chức quản lý dashboards as code bằng API/Terraform/Git Sync, cần chọn **API version/schema** tương ứng và kiểm thử ở instance đích.

Nguồn đọc thêm: [Grafana — Dashboard JSON model](https://grafana.com/docs/grafana/latest/visualizations/dashboards/build-dashboards/view-dashboard-json-model/) và [Grafana — Dashboard HTTP API v1/v2](https://grafana.com/docs/grafana/latest/developer-resources/api-reference/http-api/dashboard/).

### 7.2. Khi nâng cấp hoặc import dashboard cũ

1. **Sao lưu/export** dashboard hiện tại trong định dạng phù hợp trước khi chỉnh/sửa provisioning.
2. Ghi nhận phiên bản Grafana và schema của file được export.
3. Sau khi mở/import trong phiên bản mới, xác nhận **Layout** của dashboard/Rows/Tabs.
4. So **số lượng panel, query, data source UID, variables, time range và data links**, không chỉ nhìn vị trí.
5. Kiểm thử cả Auto/Custom và thao tác chỉnh sửa trong một **bản sao dashboard lab**.
6. Nếu đội có CI/provisioning, cập nhật chính thức cấu hình trong nguồn version control, không sửa tay trong UI rồi để lần sync tiếp theo ghi đè.

Grafana công bố Dynamic dashboards đã GA từ v13.0 và dashboard cũ được sử dụng cùng engine/schema mới theo cơ chế tương thích của sản phẩm. Tuy nhiên **không được đồng nhất “Grafana có thể mở dashboard” với “mọi hình thức JSON cũ hoàn toàn tương đương V2 khi chỉnh và export”**; đặc biệt cần kiểm tra quy trình provisioning và plugin của tổ chức.

## 8. Rows và Tabs: bố cục phân nhóm khác với kiểu lưới panel

**Rows** và **Tabs** giúp tổ chức **nhóm nội dung**:

- **Row**: chia dashboard thành các phần theo chiều dọc, có thể thu gọn/mở rộng trong những phiên bản hỗ trợ.
- **Tab**: chia nội dung theo các ngữ cảnh ở dạng thẻ, như Overview, Metrics, Logs, Traces.

Chúng không đồng nghĩa với Auto/Custom. Trong Dynamic dashboards, một **nhóm có các panels** có thể chọn **Auto grid hoặc Custom** tùy cấu trúc và phiên bản. Có những cấp nhóm bên ngoài dùng Rows/Tabs, nhóm bên trong mới chọn kiểu panel layout.

Ví dụ dashboard cho checkout:

~~~text
Service Health
  Overview [Tab]
    [Auto grid] Traffic Stat | 5xx Stat | p95 Stat | Targets DOWN
  Metrics [Tab]
    [Custom]  Time series traffic và lỗi (rộng)
              Time series latency, CPU (hẹp)
  Logs [Tab]
    [Auto/Custom] Table top lỗi | Logs panel
  Traces [Tab]
    [Custom] Truy vết bằng liên kết/metadata phục vụ điều tra
~~~

Đây là **bản thiết kế gợi ý**, không phải mô tả một dashboard đã tạo. Việc lồng Rows/Tabs, số cấp và có thể chọn Auto/Custom ở mỗi cấp tùy **phiên bản và mô hình grouping**. Trước khi thực hiện, xem [Grafana — Dashboard groupings](https://grafana.com/docs/grafana/latest/visualizations/dashboards/build-dashboards/create-dashboard/dashboard-groupings/).

### 8.1. Khi nào Rows/Tabs giúp hơn việc kéo panel?

- Dashboard dài hàng trăm hàng: dùng Tabs để tách mục tiêu điều tra, thay vì ép tất cả panel vào một trang cuộn dài.
- Một nhóm cần KPI/overview đơn giản, nhóm khác cần log/trace chi tiết: mỗi nhóm có thể có layout phù hợp.
- Những panel cùng nhiệm vụ nên xuất hiện cạnh nhau để người xem biết chúng liên quan.
- Khi biến môi trường/service thay đổi, người xem vẫn nhận biết **đang ở tab/row nào**.

**Không dùng Tabs để giấu hoàn toàn tín hiệu khẩn cấp**: một cảnh báo lỗi 5xx nghiêm trọng cần có dấu hiệu rõ ở Overview, dù log/trace chi tiết nằm ở tab khác.

## 9. Show/hide rules: mối liên hệ quan trọng với Auto grid

Trong Dynamic dashboards được Grafana hỗ trợ, **Show/hide rules** cho phép ẩn/hiện panel, Row hoặc Tab dựa trên điều kiện, ví dụ:

1. **Query result:** panel trả dữ liệu hay không.
2. **Template variable:** biến `service` hoặc `environment` đang chọn giá trị nào.
3. **Time range less than:** khoảng thời gian dashboard ngắn hơn ngưỡng cấu hình.

Tài liệu Grafana hiện hành nêu rõ **Show/hide rules cho panel chỉ hỗ trợ khi panel thuộc Auto grid layout**. Khi dùng Custom, không nên hứa có thể cấu hình tương đương trên mọi phiên bản. Auto grid giúp **tự lấp lại không gian** khi panel bị ẩn, thay vì để khoảng trống bố cục.

### 9.1. Ví dụ show/hide theo khả năng có dữ liệu

Dashboard có panel **Trace search results** chỉ hữu ích nếu Tempo trả dữ liệu phù hợp. Trong phiên bản có show/hide:

- Chọn container **Auto grid**.
- Chọn panel, mở **Show/hide rules** trong sidebar.
- Cấu hình **Show when Query result → Has data** nếu có lựa chọn tương ứng.
- Đổi `service` hoặc time range và xem panel xuất hiện/biến mất đúng mong muốn.

**Rủi ro quan trọng:** không nên ẩn **mọi** panel khi No data nếu nhóm trực hệ thống phải nhận ra **mất telemetry**. “Không có metrics” có thể là sự cố scrape, quyền, retention hoặc cấu hình nguồn; nếu ẩn mất panel, dashboard trông trống nhưng không rõ lý do.

Đối với panel giám sát quan trọng, nên có một Stat/alert rõ ràng về **khả năng thu thập dữ liệu** (ví dụ `up`, freshness) và không dùng show/hide thay thế xử lý No data.

### 9.2. Show/hide không phải phân quyền

Ẩn Logs panel khi `environment=staging` chỉ thay giao diện dashboard; nếu backend/data source vẫn cho phép truy cập production, người dùng có thể tìm dữ liệu qua con đường khác. Phải kiểm soát bằng **Grafana RBAC, data source permissions và quyền backend/tenant**. Không đặt dữ liệu nhạy cảm trong panel rồi dựa vào quy tắc ẩn để “bảo vệ” chúng.

## 10. Repeat panels và bố cục thay đổi theo variable

Grafana có thể **Repeat** panel/row/tab theo các giá trị được chọn từ **multi-value variable**, ví dụ `$service` chọn checkout, payments, catalog. Số đối tượng chọn thay đổi từ một sang năm có thể làm số panel xuất hiện thay đổi.

**Auto grid** thường thích hợp khi nhiều panel lặp có hình dạng tương đương; việc sắp tự động giúp giảm thao tác căn chỉnh.

**Custom** cho phép bố trí nhóm panel lặp theo quy tắc riêng của phiên bản. Trong trải nghiệm Grafana hiện đại, khi repeat theo chiều ngang có thể có tùy chọn **Max per row** hoặc **Repeat direction** ở Custom; không mặc định những tùy chọn đó áp dụng y hệt trong Auto grid.

Ví dụ:

~~~text
Chọn service=checkout
  [Checkout traffic]

Chọn service=checkout,payments,catalog
  [Checkout traffic] [Payments traffic] [Catalog traffic]
~~~

Khi số service quá lớn, dashboard có thể phát hàng chục query tới Prometheus/Loki và làm chậm cả trình duyệt lẫn backend. **Repeat không làm dữ liệu được tính miễn phí**. Hãy cân nhắc thay bằng một Time series phân nhóm service hoặc Table top N nếu mục tiêu là so sánh toàn bộ.

### 10.1. Nếu panel lặp bị lệch

1. Xác định layout của vùng chứa Repeat panel: Auto hay Custom.
2. Xem giá trị và số lượng selections của variable; tránh dùng `All` quá rộng.
3. Nếu Custom, kiểm tra Repeat direction/Max per row và vị trí panel gốc (khi phiên bản hỗ trợ).
4. Nếu Auto, kiểm tra Min column width/Max columns/Row height.
5. Reload dashboard và thử với các lựa chọn 1, 3, 8 services.
6. Đọc kết quả bằng tài khoản Viewer để bảo đảm panel có quyền query đúng data source.

## 11. Chọn bố cục theo nội dung metrics, logs, traces

Các loại visualization có **yêu cầu diện tích khác nhau**. Một dashboard tốt không biến mọi panel thành hình chữ nhật đồng kích thước khi thông tin bên trong khác nhau.

| Nội dung | Đặc điểm đọc | Khuyến nghị bố cục ban đầu |
|---|---|---|
| **Stat** request/s, HTTP 5xx, p95 | Một số lớn + tên/đơn vị | Auto grid với các ô đều và đủ rộng |
| **Time series** nhiều đường, legend | Cần trục X và tooltip đọc được | Custom rộng hoặc nhóm Auto với min width phù hợp |
| **Heatmap** latency histogram | Màu, thang, trục Y, nhiều buckets | Panel đủ rộng/cao; Custom nếu cần chiếm trọng tâm |
| **Table** top pods/errors | Nhiều cột, tên dài, phân trang | Custom để ưu tiên chiều rộng/chiều cao hoặc Auto fit nếu hỗ trợ |
| **Logs** từ Loki | Dòng dài, nhãn, thời gian, trace_id | Không ép panel quá thấp, cần thao tác mở rộng log |
| **Trace waterfall** hoặc đường sang Tempo | Nhiều spans hoặc chi tiết điều tra | Dùng Explore/trang chuyên sâu, tránh panel quá chật |
| **Text/Runbook** | Mô tả ngưỡng, link SOP | Vùng nhỏ đủ đọc; cân nhắc Rows/Tabs |

### 11.1. Một bố cục Custom cho trực sự cố

~~~text
+-----------------------+-----------------------+----------------------+
| Traffic (Stat)        | HTTP 5xx % (Stat)     | p95 (Stat)           |
+-----------------------+-----------------------+----------------------+
| Prometheus: error rate Time series (panel rất rộng)           |
+-----------------------------------+--------------------------+
| Latency p95 / saturation Time      | Top failing services     |
| series                             | Table                    |
+-----------------------------------+--------------------------+
| Loki error logs / trace links — vùng rộng và cao              |
+--------------------------------------------------------------+
~~~

Đây là thiết kế minh họa; trong Custom bạn quyết định kích thước và vị trí thật. Nếu cần Auto grid và những panel cùng mức ưu tiên, có thể chia thành **những nhóm Auto khác nhau** để mỗi nhóm dùng cấu hình phù hợp.

### 11.2. Ví dụ PromQL để kiểm chứng các panel không đổi khi đổi layout

**Request rate** (khi metric đã được instrument):

~~~promql
sum(rate(http_requests_total{service="checkout"}[5m]))
~~~

**Tốc độ HTTP 5xx** (không phải phần trăm):

~~~promql
sum(
  rate(http_requests_total{service="checkout",code=~"5.."}[5m])
)
~~~

**p95 latency** từ classic histogram:

~~~promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(
      http_request_duration_seconds_bucket{service="checkout"}[5m]
    )
  )
)
~~~

Chuyển Auto grid ↔ Custom **không thay đổi những biểu thức này**. Tuy nhiên, độ rộng/chiều cao panel có thể ảnh hưởng tùy chọn query như **Max data points, interval hiển thị** hoặc cách panel trình bày; nếu cần so hai layout một cách công bằng, đối chiếu query thật, time range, step/interval và đơn vị bằng **Query inspector**, không chỉ nhìn hình đường.

### 11.3. Logs và trace drilldown

Nếu Loki đã ingest logs có label `service_name`:

~~~logql
{service_name="checkout"} |= "ERROR"
~~~

Khi phát hiện spike trong metrics, mở Explore với **cùng time range UTC** rồi lọc logs. Nếu log có `trace_id` và Tempo chứa trace, dùng data link/correlation hoặc tra Trace ID trong Explore. Bố cục đẹp không tự liên kết metrics–logs–traces; cần cấu hình đúng **data source UID, trace context và quyền**.

## 12. Lab A — Thực nghiệm Auto grid trên dashboard thử

### 12.1. Điều kiện

Cần Grafana có **Dynamic dashboards / Auto grid** đang được hỗ trợ và tài khoản đủ quyền sửa dashboard. Có thể sử dụng:

- Prometheus đã scrape dữ liệu thật.
- Data source thử phù hợp mà tổ chức cho phép, nếu chưa có service checkout.
- Những panel hiện có có thể được dùng để tập bố cục; **không cần tạo hay sửa backend dữ liệu**.

Không chạy lab này trực tiếp trên dashboard production duy nhất. Nên **duplicate/copy** vào folder lab hoặc xuất bản sao theo UI của phiên bản hiện tại.

### 12.2. Bước thực hành

1. Mở dashboard lab ở **Edit**. Ghi phiên bản Grafana và Layout hiện tại.
2. Trong Dashboard options, chọn **Auto grid** cho vùng chứa panels thích hợp.
3. Thêm 6 panel có tiêu đề rõ: Traffic, 5xx, p95, CPU, Pods DOWN và Errors/Table. Dùng metric thật hoặc data source thử; không cần thay đổi truy vấn gốc khi so layout.
4. Đặt **Max columns** phù hợp, ví dụ **3** nếu tùy chọn có trong bản.
5. Thử **Min column width** với preset rộng/hẹp; quan sát panel tự đổi số cột khi thay cửa sổ trình duyệt.
6. Thử **Row height** Short/Standard/Tall nếu có; ghi cảm nhận khi đọc Time series và Table.
7. Cố kéo góc một panel. Nếu thấy thông báo `Edit auto layout` hoặc `Switch to custom layout`, ghi lại ý nghĩa; đừng báo lỗi.
8. Nếu tính năng Show/hide khả dụng, thử một quy tắc **theo variable** trên một panel không quan trọng; kiểm tra có khoảng trống bất thường không.
9. Lưu và mở dashboard trong View mode, thử ở chiều rộng desktop và laptop.

### 12.3. Kết quả mong đợi

- Tất cả panel còn đầy đủ query, title và data source.
- Panel tự điều chỉnh vị trí/kích thước khi màn hình thay đổi; không cần di chuyển từng panel.
- Các tham số Auto có ảnh hưởng nhìn thấy, nhưng một panel không được tự do thay kích thước riêng như trong Custom.
- Tình huống ẩn panel (nếu hỗ trợ) không làm những panel còn lại bị ngắt luồng đọc một cách khó giải thích.
- Các số liệu/đơn vị được đọc đúng; nếu Table/legend quá chật, cần thay min width/row height hoặc thiết kế lại nhóm.

## 13. Lab B — So sánh Custom trong cùng bộ panel

### 13.1. Chuẩn bị bản sao để so công bằng

Tạo bản sao của dashboard lab hoặc một nhóm Custom riêng chứa **cùng panel và cùng query**. Giữ cùng data source, variable selection, time range và refresh khi so.

### 13.2. Bước thực hành

1. Mở bản sao ở Edit, chọn Layout = **Custom** cho vùng chứa phù hợp.
2. Kéo panel **Time series lỗi** thành ô rộng nhất để dễ nhìn spike và chú giải.
3. Đặt ba **Stat** traffic, 5xx và p95 thành một hàng nhỏ hơn.
4. Cho **Table Pods DOWN** đủ rộng để hiện namespace/pod name mà không cắt khó đọc.
5. Nếu có Logs, đặt panel cao hơn để đọc nhiều dòng log mà không cuộn quá nhiều.
6. Thêm một panel mới, quan sát ảnh hưởng đến vị trí các panel cũ.
7. Thu hẹp cửa sổ xuống kích thước laptop và kiểm tra title, legend, trục Y và tooltip.
8. Lưu, reload và thử mở View mode; so với bản Auto grid trên cùng time range.

### 13.3. So sánh dựa trên tiêu chí quan sát

| Phép thử | Auto grid | Custom | Kết luận của người học |
|---|---|---|---|
| Đọc ba Stat từ xa | ? | ? | Cách nào ít mất chú giải hơn? |
| Xem 5xx spike trên Time series | ? | ? | Cách nào đủ rộng để thấy xu hướng? |
| Đọc tên pod và log dài | ? | ? | Cách nào hạn chế cắt chữ? |
| Thêm panel thứ 7 | ? | ? | Cần chỉnh tay bao nhiêu? |
| Đổi cửa sổ desktop → laptop | ? | ? | Panel nào trở nên khó đọc? |
| Lặp panel theo nhiều services | ? | ? | Layout nào dễ kiểm soát hơn? |

Điền nhận xét từ **quan sát trên instance thật**, không chỉ đánh dấu “Auto tốt” hoặc “Custom tốt”. Người học phải nêu được **trade-off** theo loại panel và kịch bản sử dụng.

## 14. Chuyển layout trên dashboard có sẵn: kiểm tra trước và sau

Đổi layout không chỉ là đổi một nút. Nếu dashboard đã phục vụ nhóm on-call, cần bảo toàn khả năng đọc và thao tác của người dùng:

1. **Sao lưu hoặc tạo bản sao** dashboard trước khi thử thay đổi.
2. Ghi inventory: số panel, Row/Tab, loại visualization, UID data source và variables quan trọng.
3. Ghi hiện trạng: screenshot/view ở hai kích thước màn hình, độ cao của Table/Logs, mức rõ của legends.
4. Chuyển layout tại **đúng vùng chứa**; một dashboard có thể có nhiều tầng grouping.
5. Kiểm tra **show/hide**, repeat và các panel phụ thuộc variable; không giả định chúng giữ nguyên cách trình bày khi chuyển.
6. Chuyển environment/service và time range; so kết quả metrics/logs trước/sau.
7. Kiểm tra quyền Viewer và liên kết sang Explore/Tempo.
8. Lưu dashboard có mô tả thay đổi, dùng quy trình versioning/provisioning của tổ chức.

### 14.1. Tại sao vị trí đã lưu có thể đổi?

Trong Custom/Classic, các panels có vị trí/kích thước thủ công. Trong Auto, người thiết kế chọn **quy tắc** thay vì tọa độ của từng ô. Khi chuyển từ Custom sang Auto, những lựa chọn như panel rộng hai phần ba hàng có thể **không được giữ theo cùng ý nghĩa**; khi chuyển ngược, cần kiểm tra kích thước tạo ra có phù hợp không.

**Đừng chuyển qua lại nhiều lần trên dashboard production chỉ để thử**. Hãy kiểm tra trên bản sao, đặc biệt khi dashboard được quản lý as code; phiên bản/schema có thể ảnh hưởng cách dữ liệu được serialize/export.

### 14.2. Đừng nhầm lỗi query với lỗi layout

Sau khi đổi layout, panel có thể báo `No data`. Trước khi kết luận “Auto grid làm mất metrics”:

- Mở **Explore** chạy query tương đương ở cùng time range/tenant.
- Kiểm tra data source UID, environment/service variables, quyền backend.
- Xem Query inspector để tìm lỗi query, timeout, step hoặc transformations.
- Xác nhận panel chỉ thay **diện tích hiển thị** chứ không bị xóa/ẩn bởi quy tắc show/hide.
- Kiểm tra query thuộc panel có nằm trong Tab/Row đang bị thu gọn/ẩn không.

Một panel **đang bị ẩn** khác với một panel **bị xóa**, và cả hai khác với một panel **có query trả No data**. Phải phân biệt ba trạng thái đó khi giao dashboard.

## 15. Khả năng đọc trên nhiều thiết bị và hiệu năng

### 15.1. Desktop, laptop, màn hình NOC

| Kịch bản | Ưu tiên thiết kế |
|---|---|
| **Màn hình NOC lớn** | KPI dễ nhìn từ xa, các tín hiệu ưu tiên ở hàng đầu, hạn chế quá nhiều chữ |
| **Laptop 13–15 inch** | Không để legends/trục/tooltip bị cắt, giảm số cột khi cần |
| **Màn hình hẹp/tablet** | Kiểm tra layout phản ứng khi thiếu không gian, tránh thiết kế chỉ đọc được trên 4K |
| **Chia sẻ ảnh/screenshot** | Có title, time range, unit và tên environment rõ; đừng chỉ dựa vào vị trí panel |
| **Xem nhiều services qua repeat** | Kiểm tra số query, số panels và thời gian render khi chọn nhiều values |

Một bảng “Pods DOWN” có 10 cột không trở nên dễ đọc chỉ vì Auto grid cho nó một ô hẹp. Cần giảm cột, đặt Table ở Tab/Row riêng, hoặc chuyển nhóm sang Custom để dành không gian phù hợp.

### 15.2. Layout không làm truy vấn rẻ hơn

Auto grid có thể cải thiện **bố trí**, nhưng không bảo đảm giảm CPU/IO của Prometheus/Loki/Tempo. Một dashboard có 40 panels có thể tạo nhiều query, nhất là khi auto-refresh hoặc repeat theo multi-value.

- Giới hạn số panels thực sự cần trong trang tổng quan.
- Đặt time range và refresh interval theo tính chất dữ liệu.
- Giảm cardinality bằng filter/aggregation tại query backend.
- Với logs/traces, dùng drilldown sang Explore thay vì bắt dashboard tổng quan quét toàn bộ lịch sử.
- Đối chiếu Query inspector, thời gian render và số query trước/sau thay layout.

**Show/hide** là quyết định hiển thị; không nên tự giả định panel bị ẩn luôn **không gửi query** hoặc tương đương thay đổi chi phí backend. Hành vi thực tế tùy phiên bản/cơ chế thực thi; đo và kiểm chứng khi tối ưu.

## 16. Quyền, provisioning và tính nhất quán của dashboard

### 16.1. Quyền sửa layout

Một tài khoản Viewer có thể xem dashboard nhưng không có quyền vào Edit hoặc Save. Tài khoản Editor cũng có thể bị hạn chế bởi quyền folder/dashboard hay chính sách tổ chức. Nếu không thấy lựa chọn Layout, cần phân biệt:

- **Không có quyền Edit**.
- **Đang xem dashboard đời cũ/chưa có Dynamic layout**.
- **Đang chọn panel thay vì đúng Row/Tab/dashboard container**.
- **Bản Grafana/feature flag/plugin không cung cấp tùy chọn**.

Layout không được dùng để giới hạn việc xem dữ liệu nhạy cảm. Ẩn Row/Tab hay panel bằng show/hide **không bảo đảm** phân quyền backend.

### 16.2. Dashboard as code

Nếu dashboard do provisioning/Terraform/Git Sync quản lý, người dùng sửa layout trong UI có thể bị cấu hình phiên bản trong Git **ghi đè** khi đồng bộ. Thực hiện thay đổi trong pipeline được tổ chức chấp nhận:

1. Xác định dashboard thuộc **Classic/V1 hay V2 schema**.
2. Dùng đúng định dạng JSON/API/CRD mà phiên bản và công cụ provisioning hỗ trợ.
3. Thử Auto/Custom và export/import trong môi trường thử.
4. Giữ ổn định **dashboard UID, panel references, data source UIDs, variables, links**.
5. Lưu thay đổi layout như một commit/review có mô tả vì sao tối ưu khả năng đọc.

Theo tài liệu Grafana hiện hành, **V2 Resource** hỗ trợ layout nâng cao, trong khi các dashboard kiểu Classic dùng `panels` và `gridPos`. Không thao tác trực tiếp vào `gridPos` khi nguồn quản trị đang dùng schema V2. Xem [Grafana — Provisioning dashboards](https://grafana.com/docs/grafana/latest/administration/provisioning/).

## 17. Bảng chẩn đoán nhanh

| Triệu chứng | Khả năng cao | Hướng kiểm tra |
|---|---|---|
| Không có tùy chọn **Auto grid** | Grafana đời cũ, Dynamic chưa hỗ trợ, quyền/chế độ chỉnh sửa khác | Kiểm tra version, feature availability, Edit và Layout container |
| Kéo góc panel không resize | Panel ở **Auto grid** | Chỉnh auto layout hoặc chuyển Custom |
| Auto grid hiển thị ít cột hơn dự kiến | Min column width lớn hoặc màn hình hẹp | Kiểm tra min width, max columns và kích thước cửa sổ |
| Panels quá thấp, Table khó đọc | Row height nhỏ / nội dung quá dài | Tăng row height, dùng Custom hoặc nhóm riêng |
| Đổi sang Custom thì panel chồng/đẩy nhau | Tọa độ/kích thước thủ công và cách lưới sắp | Resize/reorder trong Edit, kiểm tra ở View |
| Chuyển Custom → Auto làm mất bố cục “Time series lớn” | Auto dùng quy tắc chung, không giữ ý định kích thước riêng | Giữ nhóm đó Custom hoặc thiết kế lại các nhóm |
| Một panel không hiển thị dù query còn | Show/hide rule, Tab/Row đang ẩn hoặc selection khác | Kiểm tra Content outline, rules, variables |
| Panel biến mất khi Query trả No data | Quy tắc show/hide theo Query result | Đánh giá có nên hiển thị No data để nhận diện mất telemetry |
| Các ô Repeat quá nhiều | Variable Multi/All có nhiều lựa chọn | Giảm options, tổng hợp trong một panel, kiểm tra hiệu năng |
| Chỉ Admin resize được, Viewer không | Quyền chỉnh dashboard | Xem folder/dashboard permissions và vai trò |
| Dashboard có `gridPos` nhưng không có Auto | Classic schema/lưới đời cũ | Kiểm tra JSON model và version trước khi đổi |
| Sau import layout đổi hoặc mất tabs | Khác schema/version/khả năng import | So Classic/V1/V2, backup và kiểm thử round-trip |
| Query chậm hơn sau khi thêm Repeat panels | Số queries tăng, không chỉ do kích thước panel | Inspect request count, time range và refresh |
| Đổi màn hình thì tooltip/legend bị cắt | Panel hẹp hoặc chart nhiều series | Tăng min width/Custom width, giảm series, chỉnh legend |
| Dashboard logs production nhưng metrics staging | Data source/variables/tenant không nhất quán | Kiểm tra UID, labels, time range trong Explore |

## 18. Bài tập kiểm tra hiểu biết

### Bài tập A — Chọn Auto hay Custom

Dashboard có 12 Stats cùng kích thước, được dùng trên NOC 4K và laptop. Thỉnh thoảng có thêm hai Stats khi phát hành service mới.

**Câu hỏi:** chọn loại layout nào trước và vì sao?

**Định hướng:** **Auto grid** nếu phiên bản hỗ trợ, vì các panel đồng cấp, số lượng có thể thay đổi, cần phù hợp nhiều kích thước màn hình. Điều chỉnh Min column width, Max columns và Row height; vẫn phải kiểm thử khả năng đọc.

### Bài tập B — Một Time series lớn và các Stat nhỏ

Dashboard cần một đồ thị lỗi chiếm phần lớn hàng, bên phải là hai Stat nhỏ; dưới có Table logs khá rộng.

**Định hướng:** **Custom** thường hợp hơn vì từng panel cần kích thước khác nhau. Có thể tách Overview Auto và Details Custom qua Rows/Tabs nếu phiên bản hỗ trợ.

### Bài tập C — Vì sao không kéo được góc?

Người dùng vào Edit, đặt tay lên góc panel nhưng không resize; Grafana hiện thông báo với hai lựa chọn “Edit auto layout” và “Switch to custom layout”.

**Đáp án:** panel đang thuộc **Auto grid**. Đổi thông số Auto để ảnh hưởng cả lưới hoặc chuyển sang Custom để resize riêng; không vội kết luận lỗi JS/trình duyệt.

### Bài tập D — Đọc `gridPos` đúng

Một panel Classic có:

~~~json
{
  "gridPos": {
    "x": 12,
    "y": 0,
    "w": 12,
    "h": 8
  }
}
~~~

**Hỏi:** `w=12` là 12 pixels hay 12 trong lưới 24 cột? Có thể chép y nguyên vào một V2 Auto layout không?

**Đáp án:** là **12 đơn vị chiều rộng của lưới Classic gồm 24 cột**; `h=8` theo đơn vị cao lưới Classic. V2 có mô hình `layout` riêng; không chép `gridPos` như cấu hình Auto.

### Bài tập E — Panel No data bị ẩn

Một dashboard dùng Auto grid và Show/hide rule “Hide if No data”. Đúng lúc Prometheus mất scrape, panel CPU biến mất. Người trực thấy dashboard ít panel hơn và nghĩ không có vấn đề.

**Yêu cầu:** nêu rủi ro và hướng khắc phục.

**Định hướng:** việc ẩn panel có thể che giấu **mất telemetry**. Không ẩn các tín hiệu sống còn một cách vô điều kiện; cần panel/alert giám sát `up`, freshness và phân biệt Query error/No data với giá trị 0 hợp lệ.

### Bài tập F — Repeat và số panel

Dashboard có panel lặp theo variable `service`. Người dùng chọn `All` gồm 30 service rồi dashboard trở nên chậm.

**Định hướng:** 30 panel lặp có thể tạo nhiều queries/renders. Hạn chế selection, dùng Time series phân nhóm hoặc Table top N, xem backend/query cost; đổi Custom ↔ Auto không tự xóa tải.

### Bài tập G — Phiên bản và sao lưu

Một đội muốn áp dụng Auto grid theo tài liệu mới cho dashboard Grafana 11 được quản lý bằng Classic JSON và provisioning.

**Định hướng:** **không giả định** Grafana 11 có Auto grid. Xác nhận version, lộ trình nâng cấp/migration, schema và khả năng import; tạo backup, thử ở environment test, không thay đổi file Classic một cách tùy tiện.

### Bài tập H — Kiểm thử sau khi đổi layout

Một dashboard Custom chuyển sang Auto. Dữ liệu p95 trông khác trước dù query editor vẫn ghi cùng PromQL.

**Định hướng:** kiểm tra **time range**, variable selection, data source UID, query step/Max data points, width panel/legend và Query inspector. Layout có thể làm cách lấy mẫu hoặc hiển thị khác; chưa đủ bằng chứng nói backend thay đổi latency.

### Checklist hoàn thành

- [ ] Biết xác định phiên bản Grafana và kiểm tra có Auto grid/Custom trong Edit.
- [ ] Phân biệt Auto tự bố trí và Custom kéo thả/resize từng panel.
- [ ] Biết điều chỉnh Min column width, Max columns, Row height nếu Auto hỗ trợ.
- [ ] Hiểu `gridPos` thuộc Classic grid và khác schema V2.
- [ ] Biết chọn layout theo Stat, Time series, Table, Logs và Heatmap.
- [ ] Biết Rows/Tabs là **phân nhóm**, không phải đồng nghĩa với Auto/Custom.
- [ ] Hiểu Show/hide rules và nguy cơ che No data; không dùng ẩn panel làm bảo mật.
- [ ] Hiểu Repeat có thể tăng số panel và chi phí query.
- [ ] Đã thử dashboard ở nhiều kích thước màn hình và ở View mode.
- [ ] Biết sao lưu, kiểm tra import/provisioning trước khi đổi layout production.

## 19. Tài liệu tham khảo chính thức

- [Grafana — Create dashboards (Auto grid, Custom, Repeat, Show/hide)](https://grafana.com/docs/grafana/latest/visualizations/dashboards/build-dashboards/create-dashboard/).
- [Grafana — Dashboard groupings (Rows và Tabs)](https://grafana.com/docs/grafana/latest/visualizations/dashboards/build-dashboards/create-dashboard/dashboard-groupings/).
- [Grafana — Dashboard JSON model (Classic, V1, V2)](https://grafana.com/docs/grafana/latest/visualizations/dashboards/build-dashboards/view-dashboard-json-model/).
- [Grafana — Dashboard HTTP API v1/v2](https://grafana.com/docs/grafana/latest/developer-resources/api-reference/http-api/dashboard/).
- [Grafana — Provisioning](https://grafana.com/docs/grafana/latest/administration/provisioning/).
- [Grafana — Dynamic dashboards experimental (2025)](https://grafana.com/whats-new/2025-04-10-dynamic-dashboards/).
- [Grafana — Dynamic dashboards public preview, 12.4 (2026)](https://grafana.com/whats-new/2026-01-14-dynamic-dashboards-in-public-preview/).
- [Grafana — Dynamic dashboards GA, 13.0 (2026)](https://grafana.com/whats-new/2026-04-08-dynamic-dashboards-is-now-generally-available/).
- [Grafana — Improved Auto layout indication, 13.2 (2026)](https://grafana.com/whats-new/2026-08-05-improved-auto-layout-indication-when-editing-dashboards/).
- [Grafana — Prometheus data source](https://grafana.com/docs/grafana/latest/datasources/prometheus/).
- [Grafana — Loki data source](https://grafana.com/docs/grafana/latest/datasources/loki/).
- [Grafana — Tempo data source](https://grafana.com/docs/grafana/latest/datasources/tempo/).

**Ghi nhớ:** **Auto grid** dùng **quy tắc chung để Grafana tự sắp xếp các panels**, phù hợp những nhóm panel đồng cấp, có số lượng biến động hoặc nhiều kích thước màn hình. **Custom layout** dùng **lưới cho phép điều khiển kích thước/vị trí từng panel**, phù hợp khi cần một đồ thị chính lớn, Stat nhỏ, Table/Logs rộng và một thứ bậc quan sát rõ. **Phiên bản Grafana quyết định tính năng nào thực sự có**, còn dữ liệu đúng, quyền đúng và khả năng đọc khi điều tra sự cố mới quyết định dashboard có hữu ích hay không.
