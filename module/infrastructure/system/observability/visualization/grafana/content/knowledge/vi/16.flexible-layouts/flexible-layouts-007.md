# Thiết lập khả năng hiển thị có điều kiện theo tính năng phiên bản trong Grafana

## 1. Vấn đề: một bố cục không phù hợp cho mọi môi trường

Một dashboard Grafana phục vụ điều tra sự cố thường chứa nhiều loại panel: **Time series** từ Prometheus, **Logs** từ Loki, truy cập **traces** ở Tempo, **Stat/Gauge** tóm tắt trạng thái và bảng chi tiết theo service. Trong môi trường production, cả ba nguồn dữ liệu có thể sẵn sàng; trong môi trường thử nghiệm, đôi khi chỉ có metrics. Với người trực ca, màn hình tổng quan cần gọn; với người điều tra, màn hình cần nhiều panel chi tiết.

Nảy sinh câu hỏi: **có thể cho một panel hoặc một nhóm panel xuất hiện khi thỏa điều kiện, và ẩn đi khi không cần không?** Câu trả lời phụ thuộc vào **phiên bản Grafana, loại dashboard/schema, tính năng đang bật, plugin và cách triển khai**. Không nên mặc định mọi hệ thống Grafana đều có cùng một cơ chế “conditional visibility”.

Bài học thuộc chương **Bố cục linh hoạt** của mô-đun `OBSERVABILITY_VISUALIZATION_GRAFANA`. Người học thiết kế dashboard để truy vấn và trực quan hóa metrics, logs, traces từ Prometheus, Loki, Tempo hoặc nguồn tương thích; sử dụng Explore, panels, variables, transformations, liên kết tín hiệu, phân quyền và provisioning để phân tích sự cố hệ thống.

### Kết quả học tập

Sau bài này, người học có thể:

1. Phân biệt **ẩn/hiện có điều kiện** với **ẩn dữ liệu**, **thu gọn row**, **lặp panel**, **đổi quyền** và **thay bố cục theo kích thước màn hình**.
2. Kiểm tra khả năng hỗ trợ điều kiện hiển thị trên **đúng phiên bản/instance Grafana** trước khi cấu hình.
3. Thiết kế quy tắc hiển thị theo **chế độ xem, nguồn telemetry sẵn sàng hoặc nhu cầu điều tra**, có trạng thái dự phòng rõ.
4. Chọn phương án phù hợp khi chưa có hỗ trợ gốc: **rows thu gọn, dashboard riêng và data links, repeat theo biến**, hoặc bố cục tĩnh có thông báo `No data` minh bạch.
5. Hiểu ranh giới giữa **dashboard variable**, **query/transformations**, **quyền truy cập** và **feature flags**.
6. Kiểm thử tính tương thích, hiệu năng, accessibility và provisioning trước khi triển khai production.

> **Nguyên tắc:** Chỉ cấu hình **conditional visibility trực tiếp** sau khi xác nhận tính năng thực sự hiện diện trong **bản Grafana và loại dashboard đang chạy**. Nếu không có, dùng bố cục dự phòng có thể kiểm chứng. **Không coi query trả rỗng là panel đã được ẩn**.

## 2. “Hiển thị có điều kiện” là điều kiện gì?

Trong thiết kế dashboard có nhiều tình huống giống nhau về bề ngoài nhưng khác cơ chế:

| Nhu cầu | Điều kiện ví dụ | Ý nghĩa muốn đạt |
|---|---|---|
| **Chế độ xem** | `view=overview` hoặc `view=details` | Ẩn bớt bảng chi tiết ở chế độ tổng quan |
| **Nguồn telemetry sẵn có** | Môi trường đã tích hợp Loki/Tempo | Chỉ đưa ra giao diện phân tích logs/traces khi khả dụng |
| **Ngữ cảnh chọn biến** | `service=checkout`; loại tài nguyên là `database` | Đổi nhóm panel theo loại đối tượng đang phân tích |
| **Trạng thái người dùng lựa chọn** | `show_advanced=true` | Người trực chủ động mở khu vực chuyên sâu |
| **Quy mô danh sách** | Biến chọn một hoặc nhiều `pod` | Tạo số panel lặp theo đối tượng được chọn |
| **Độ rộng màn hình** | Desktop so với màn hình hẹp | Sắp xếp/responsive layout để vẫn đọc được |
| **Quyền xem dữ liệu** | Người xem thiếu quyền Loki | Backend **từ chối truy vấn** theo quyền; không phải điều kiện hình thức |

Ba dòng cuối thường bị nhầm với nhau. **Repeat panel** tạo nhiều bản panel theo giá trị biến; **responsive layout** thay cách bố trí; **RBAC** giới hạn quyền đọc dữ liệu. Chúng không tự tương đương một quy tắc như “chỉ hiện panel Trace khi `show_traces=true`”.

### 2.1. Phân biệt bốn cấp độ ẩn/hiện

| Cấp độ | Ví dụ | Panel có biến mất khỏi bố cục? | Có chặn truy cập dữ liệu không? |
|---|---|---|---|
| **Ẩn giá trị/series** | Filter trong query hoặc transformation | **Không nhất thiết**; panel có thể vẫn chiếm chỗ | **Không** |
| **Thu gọn row** | Người dùng bấm mở/đóng nhóm “Chi tiết” | Ẩn phần nội dung row khi thu gọn theo cơ chế UI; row vẫn hiện | **Không** |
| **Hiển thị phần tử theo điều kiện** | Chỉ hiện panel khi điều kiện `view=details` đúng | **Có**, nếu instance thật sự hỗ trợ cơ chế đó | **Không** |
| **Giới hạn quyền** | Không cho người dùng truy vấn tenant production | Hành vi UI tùy quyền, nhưng đây là cơ chế **bảo vệ backend** | **Có**, nếu được cấu hình đúng ở Grafana/backend |

**Cảnh báo:** Ẩn một panel hoặc row không bảo đảm dữ liệu nhạy cảm không xuất hiện trong **query response, Inspect, dashboard JSON, liên kết, trình duyệt hoặc API**. Bảo mật phải được thực thi ở **nguồn, tenant và quyền truy cập**, không ở điều kiện hiển thị.

## 3. Tại sao phải xét tính năng theo phiên bản?

Grafana phát triển nhanh: một khả năng bố cục có thể chỉ tồn tại trên loại dashboard mới, nằm sau **feature toggle**, được triển khai theo đợt trong một dịch vụ, cần quyền chỉnh sửa cụ thể hoặc không có ở một bản phát hành khác. Ngoài ra, dashboard được **provision** bằng JSON/config phải dùng schema mà instance đích hiểu.

Vì vậy, không nên lập tài liệu theo kiểu “mọi Grafana đều có nút Show/Hide condition ở cùng vị trí”. Tên menu, schema và khả năng hiển thị có điều kiện **phải được xác minh trên môi trường đích**. Bài này cố ý không gán một phiên bản cố định cho tính năng chưa được kiểm chứng ở instance người học.

### 3.1. Năm điều cần xác nhận

1. **Phiên bản Grafana thực chạy:** kiểm tra phần thông tin sản phẩm/instance hoặc nguồn quản trị được phép xem. Đừng suy từ hình ảnh trong tài liệu của môi trường khác.
2. **Loại dashboard và schema:** dashboard theo định dạng/kiểu được triển khai có hỗ trợ chức năng đang tìm hay không? Hai loại dashboard trong cùng hệ sinh thái có thể khác khả năng.
3. **Tính năng đang bật:** có feature flag/preview/experimental setting cần quản trị viên kích hoạt không? Chỉ dùng tên flag đã kiểm chứng trong tài liệu đúng phiên bản.
4. **Khả năng của data source/plugin:** Loki Logs panel, Tempo trace links, visualization và transformations tương ứng có được cài đặt/cấp quyền không?
5. **Cách lưu và triển khai:** thao tác UI có được lưu, export và import/provision trên instance khác mà giữ nguyên hành vi không?

### 3.2. Phân biệt ba lớp “có hỗ trợ”

| Lớp | Câu hỏi cần trả lời | Ví dụ |
|---|---|---|
| **Có tính năng ở phiên bản?** | Bản Grafana hỗ trợ cơ chế điều kiện hiển thị trực tiếp không? | Cần xác minh trên bản đang chạy |
| **Đã bật và dùng được?** | Feature có được bật cho loại dashboard, tổ chức và quyền hiện tại không? | Có bản hỗ trợ nhưng UI không hiện vì chưa bật |
| **Có dữ liệu để trình bày?** | Data source và telemetry có trả kết quả không? | Tempo chưa được instrument, nên không có traces |

Ba câu trả lời có thể khác nhau. Ví dụ **Grafana hỗ trợ conditional panel visibility** nhưng môi trường staging **chưa có Tempo**; cần điều kiện hoặc fallback phù hợp. Ngược lại, có **Tempo** không chứng minh Grafana phiên bản đó cho phép tự động ẩn panel theo biến.

```mermaid
flowchart TD
    A[Muốn ẩn/hiện panel<br/>theo điều kiện]
    B{Instance có hỗ trợ<br/>conditional visibility gốc?}
    C[Chọn điều kiện được UI/schema hỗ trợ<br/>và thử trạng thái đúng/sai]
    D{Cần thay bằng fallback?}
    E[Rows thu gọn<br/>hoặc dashboard Tổng quan / Chi tiết]
    F[Repeat theo biến nếu mục tiêu<br/>là tạo số panel theo đối tượng]
    G[Kiểm thử quyền, No data,<br/>export/provision và hiệu năng]
    A --> B
    B -->|Có và đã bật| C --> G
    B -->|Không / chưa xác minh| D
    D -->|Gọn bố cục| E --> G
    D -->|Lặp đối tượng| F --> G
```

## 4. Quy tắc nền tảng: hiển thị khác dữ liệu và quyền

Trước khi cấu hình, nên tách rõ **ba loại điều kiện**:

### 4.1. Điều kiện hiển thị

Ví dụ: “Chỉ hiện bảng p95 latency theo pod khi người xem chọn `view=details`”. Đây là yêu cầu **giao diện**: panel có xuất hiện trong bố cục hay không. Muốn triển khai nguyên nghĩa, cần cơ chế native/extension đã kiểm chứng hoặc điều hướng sang bố cục khác.

### 4.2. Điều kiện truy vấn

Ví dụ:

```promql
sum by (pod) (
  rate(
    http_requests_total{
      environment="prod",
      service=~"${service:regex}"
    }[$__rate_interval]
  )
)
```

Query có thể trả nhiều/ít/không có series khi biến `service` đổi. Nhưng **panel vẫn có thể hiện với “No data” và giữ ô bố cục**. Một câu query không trả kết quả **không tương đương** với lệnh hide panel.

### 4.3. Điều kiện phân quyền

Ví dụ: “Người dùng staging không được truy cập metrics production”. Đây là yêu cầu **bảo mật**, phải được thực hiện qua tài khoản backend, tenant, datasource permissions, folder/dashboard permissions và policy phù hợp. Đổi biến `environment`, hide row hay bỏ link không được xem là hàng rào bảo mật.

**Hệ quả:** Một dashboard có thể đồng thời cần cả ba: panel **chỉ hiện khi chọn Details**, query **lọc đúng service** và backend **chặn tenant không được phép**. Không thay thế một lớp bằng lớp khác.

## 5. Thiết kế điều kiện đúng từ góc nhìn người dùng

Một hệ thống nên có quy tắc **dễ giải thích** cho người trực, tránh tạo dashboard lúc có lúc không mà không biết lý do.

### 5.1. Ví dụ dashboard giám sát checkout

Giả sử một dashboard có hai chế độ:

- **Overview:** HTTP throughput, 5xx ratio, p95 latency, queue utilization và danh sách cảnh báo liên quan.
- **Details:** thêm error breakdown theo route, p95 theo pod, logs timeout, liên kết traces và các bảng chẩn đoán.

Các điều kiện có thể được mô tả **ở mức thiết kế**:

| Phần tử | Điều kiện mong muốn | Lý do | Fallback nếu không hỗ trợ |
|---|---|---|---|
| Bộ ba throughput/5xx/p95 | **Luôn hiển thị** | Tín hiệu chính để định hướng | Giữ các panel ở hàng đầu |
| Bảng lỗi theo route | `view = details` | Không làm rối Overview | Row “Chi tiết”, mặc định thu gọn |
| Logs timeout | `view = details` và Loki đã cấu hình | Chỉ cần khi điều tra logs | Link “Mở logs trong Explore” hoặc dashboard Logs |
| Phân tích traces | `view = details` và Tempo đã cấu hình | Không nên hiện trace panel rỗng khi chưa tích hợp | Link đến dashboard/traces riêng nếu được phép |
| Panel theo từng pod | `pod` có các lựa chọn, và người dùng cần so pod | Độ chi tiết thay đổi theo service | Repeat panels/rows theo biến pod đã xác minh |
| Hướng dẫn “Chưa tích hợp Tempo” | Chỉ khi cần thông báo thiếu telemetry | Phân biệt “không có dữ liệu” với “không cài tính năng” | Text panel hoặc thông tin trong mô tả/dashboard |

### 5.2. Những điều kiện không nên ngầm suy ra

Không tự hiểu “Tempo không trả trace trong Last 15m” là “môi trường không tích hợp Tempo”. Có thể do **sampling**, **retention**, **truy vấn sai**, **chưa có request**, **quyền** hoặc **ingestion delay**. Tương tự, một Loki query không có log ERROR không chứng minh Loki đã hỏng. Muốn dùng điều kiện “nguồn được tích hợp”, nên dựa trên **capability/config đã xác minh**, không suy ngược từ dữ liệu rỗng của một query.

Một điều kiện khó hiểu như “ẩn panel khi p95 p95 thấp hơn ngưỡng” còn có thể che tín hiệu nền và làm người dùng bỏ lỡ xu hướng. Khi trạng thái là dữ liệu vận hành quan trọng, **giữ panel và hiển thị giá trị/ngưỡng** thường tốt hơn tự động ẩn.

## 6. Nếu instance có hỗ trợ native conditional visibility

Mục này chỉ áp dụng **sau khi người học xác minh** phiên bản/loại dashboard đang có cơ chế hiển thị có điều kiện cho **đúng loại phần tử** muốn điều khiển. Không có một cú pháp JSON hay tên menu phổ quát giữa mọi phiên bản.

### 6.1. Quy trình cấu hình ở mức khái niệm

1. **Xác nhận khả năng:** mở dashboard thử nghiệm trên instance đích, kiểm tra giao diện chỉnh sửa của panel/row/element có tùy chọn điều kiện hiển thị hay không. Chỉ dựa vào tùy chọn thực sự có sẵn, không đoán từ tài liệu khác phiên bản.
2. **Xác định nguồn điều kiện:** ví dụ variable `view` kiểu Custom có hai giá trị `overview` và `details`, hoặc một trường/capability được cơ chế đó thực sự hỗ trợ.
3. **Tạo một quy tắc nhỏ:** chọn phần tử thử nghiệm, cấu hình hiển thị khi `view` là `details` **nếu UI hỗ trợ dạng so sánh này**.
4. **Kiểm tra hai nhánh:** `view=overview` → phần tử không xuất hiện; `view=details` → phần tử xuất hiện. Quan sát **khoảng trống trên lưới** có được thu hồi hay chỉ có nội dung bên trong bị ẩn.
5. **Kiểm tra phụ thuộc:** biến lọc data source, query và data links không bị thay đổi sai khi chuyển chế độ.
6. **Kiểm tra lưu/tải:** lưu, rời dashboard, mở lại; export/import hoặc provision theo quy trình nếu dùng mã.
7. **Kiểm tra quyền:** người có quyền view nhưng không có quyền edit vẫn xem được trạng thái mong muốn; backend vẫn kiểm soát truy cập dữ liệu.
8. **Đối chiếu trên các instance đích:** production/staging hoặc các phiên bản khác nhau; tính năng có thể chỉ hoạt động ở một dashboard/schema nhất định.

### 6.2. Pseudocode quy tắc — KHÔNG phải cấu hình Grafana để import

Đây là **mô tả thiết kế**, tuyệt đối không dán như JSON dashboard thực:

```yaml
# PSEUDOCODE: không phải schema của bất kỳ phiên bản Grafana cụ thể nào.
dashboard:
  variable:
    name: view
    values: [overview, details]
  elements:
    - id: checkout-summary
      visible_when: always
    - id: checkout-by-pod
      visible_when: "view == details"
    - id: checkout-logs
      visible_when: "view == details AND capability.loki == true"
    - id: checkout-traces
      visible_when: "view == details AND capability.tempo == true"
```

Mỗi điều kiện trên chỉ trở thành cấu hình thực nếu **UI/schema của instance hỗ trợ đúng phép toán, loại biến và kiểu phần tử**. Không suy rằng chỉ cần thêm khóa `visible_when` vào JSON là Grafana sẽ hiểu; một instance có thể **bỏ qua, từ chối hoặc biểu diễn khác** trường không thuộc schema của nó.

### 6.3. Khi cơ chế native có hạn chế

Ngay cả khi tồn tại lựa chọn hiển thị có điều kiện, cần xác minh cụ thể:

- Điều kiện được hỗ trợ là **theo variable**, **theo giá trị field**, **theo trạng thái phần tử** hay nguồn khác?
- Có hỗ trợ kết hợp `AND/OR` hay chỉ một điều kiện?
- Hỗ trợ **panel**, **row**, **section** hay chỉ một số loại element?
- Ẩn có **loại phần tử khỏi lưới bố cục** hay chỉ đổi khả năng hiển thị?
- Khi chuyển trạng thái, query bị ngừng hay vẫn chạy? Không suy ngầm rằng hide đồng nghĩa tiết kiệm backend.
- Condition có hoạt động trong **kiosk, share, embed, snapshot, export** và dashboard được provision hay không?

Nếu một nhu cầu quan trọng không được cơ chế native hỗ trợ, hãy đổi thiết kế theo fallback; **không dựng điều kiện bằng JSON không được công nhận**.

## 7. Fallback 1: rows thu gọn — cách tổ chức rõ ràng, không phải auto-hide

Một **row** có thể nhóm nhiều panel thuộc cùng chủ đề. Ở những bố cục/phiên bản Grafana có row thu gọn, người dùng có thể **mở hoặc đóng** vùng chi tiết. Đây là cơ chế phù hợp cho dashboard nhiều tín hiệu mà không muốn cuộn qua toàn bộ panel khi trực ca.

### 7.1. Cấu trúc gợi ý

```text
Dashboard: Checkout observability

[Luôn thấy]  HTTP requests/s | HTTP 5xx ratio | p95 latency
[Luôn thấy]  Queue utilization | Sức khỏe thu thập dữ liệu

[Row: Lỗi theo route        ▼ có thể thu gọn]
    Error ratio by route
    Top error responses

[Row: Logs và traces        ▼ có thể thu gọn]
    Loki timeout logs
    Data links sang Tempo / trace details

[Row: Tài nguyên theo pod   ▼ có thể thu gọn]
    CPU usage by pod
    Memory usage by pod
```

Nếu phiên bản đang chạy cho phép row **mặc định đóng**, bố cục ban đầu sẽ gọn hơn. Nhưng **row collapsed không phải quy tắc tự động theo `view`**; người dùng vẫn phải chủ động mở/đóng, hoặc thao tác của phiên bản cụ thể quyết định trạng thái. Không viết “Loki chưa có dữ liệu nên row tự biến mất” nếu chưa có cơ chế điều kiện gốc thực sự làm việc đó.

### 7.2. Khi nào fallback row phù hợp?

- Người trực muốn **giảm nhiễu giao diện** nhưng vẫn giữ đường đến chi tiết.
- Cùng một dashboard cần phục vụ cả **Overview** và **Investigation**.
- Tổ chức có nhiều phiên bản Grafana khác nhau, nhưng đều hỗ trợ row tương thích.

**Rủi ro:** Khi row đóng, người xem có thể không nhận ra thông tin quan trọng trong phần chi tiết. Vì thế, các KPI cảnh báo chính và tín hiệu `No data` cần được đưa lên **hàng luôn nhìn thấy**, không chỉ nằm trong row đóng.

## 8. Fallback 2: tách dashboard Tổng quan và Chi tiết

Khi cần hai bố cục thật sự khác nhau, **hai dashboard có mục đích rõ** thường đáng tin hơn một dashboard tự động hide nhiều vùng bằng cơ chế không được hỗ trợ.

| Dashboard | Nội dung | Dùng khi nào |
|---|---|---|
| **Checkout – Overview** | Throughput, 5xx, p95, queue, sức khỏe nguồn | Theo dõi chung và xác định thời điểm bất thường |
| **Checkout – Details** | Breakdown theo route/pod, logs, traces, bảng chi tiết | Điều tra sau khi tìm được giai đoạn nghi vấn |
| **Checkout – Logs** (nếu cần) | Loki Explore và các bộ lọc chuyên sâu | Làm việc sâu với log mà không kéo chậm Overview |

Từ Overview, người dùng bấm **data link hoặc dashboard link** tới Details; nên truyền **service, environment, thời gian**, và các biến hỗ trợ đúng tên ở dashboard đích.

### 8.1. Ví dụ link biểu diễn ý tưởng

```text
/d/checkout-details/checkout-details?var-service=checkout&var-environment=prod
```

Khi tạo liên kết thật, ưu tiên tùy chọn Grafana hỗ trợ **giữ current time range và current variables**; không tự nối các giá trị có ký tự `&` hoặc `#` mà không URL-encode. Một URL có `var-service` **không cấp quyền** truy cập dữ liệu nếu người dùng thiếu quyền ở backend.

### 8.2. Ưu và nhược điểm

**Ưu điểm:** tương thích với nhiều phiên bản hơn, dễ kiểm thử quyền và giới hạn dữ liệu, panel tổng quan không phải gánh mọi query đắt tiền. Mỗi dashboard có thể được version control/provision riêng.

**Nhược điểm:** mất một thao tác chuyển trang; cần giữ query và field conventions nhất quán, tránh dashboard Overview và Details dùng hai định nghĩa khác nhau cho `5xx ratio` hoặc `p95`.

## 9. Fallback 3: lặp panel hoặc row theo dashboard variable

Grafana có khả năng **repeat panel/row** ở những phiên bản/loại dashboard hỗ trợ. Ví dụ người xem chọn các giá trị của biến `pod`, và bố cục lặp một panel **CPU usage** cho từng pod.

Đây là cơ chế **số lượng phần tử phụ thuộc danh sách lựa chọn**, không đồng nghĩa một biểu thức điều kiện chung như `show_logs = true`.

### 9.1. Ví dụ lặp theo pod

1. Tạo biến `pod` trả các pod thuộc `service="checkout"` và `environment="prod"`.
2. Bật Multi-value nếu muốn xem nhiều pod, giới hạn lựa chọn để không sinh hàng trăm panel.
3. Tạo panel CPU usage có query lọc đúng pod và nhãn.
4. Nếu phiên bản hỗ trợ **Repeat** cho loại panel, chọn biến `pod`, cấu hình hướng lặp/số panel mỗi hàng khi giao diện cho phép.
5. Chọn một, hai, nhiều pod; kiểm tra số panel được sinh và độ nhất quán title/unit.

Ví dụ PromQL minh họa:

```promql
sum by (pod) (
  rate(
    container_cpu_usage_seconds_total{
      environment="prod",
      pod=~"${pod:regex}"
    }[$__rate_interval]
  )
)
```

Query trên cho **CPU cores**, không tự là phần trăm CPU; chỉ chọn unit Percent nếu có phép chia cho capacity/quota phù hợp. Với repeat, cần bảo đảm mỗi bản panel đọc **đúng giá trị pod** theo cách Grafana thực sự nội suy biến khi lặp, thay vì tạo nhiều panel cùng query tổng hợp.

### 9.2. Những giới hạn cần nhớ

- Khi không chọn pod, hành vi repeat có thể khác theo phiên bản/cài đặt; không dựa vào việc “zero panels” như một tính năng hide có điều kiện.
- Chọn `All` có thể mở rộng hàng chục/hàng trăm pod, làm dashboard nặng và tốn query.
- Repeat row không làm biến mất/không cho truy vấn những dữ liệu không được phân quyền; nó chỉ tổ chức giao diện.
- Không lặp panel **Loki logs** chỉ để giả lập quyền xem logs; quyền backend vẫn phải chặn truy cập nếu cần.

## 10. Fallback 4: trạng thái “không khả dụng” minh bạch thay vì ẩn mù

Một môi trường staging chưa có Tempo không phải lỗi của dashboard; nhưng nếu panel đơn giản hiển thị `No data`, người xem không biết **chưa tích hợp** hay **tín hiệu đang hỏng**.

Thiết kế tốt nên có **trạng thái năng lực**:

| Trạng thái | Ý nghĩa | Cách hiển thị gợi ý |
|---|---|---|
| **Đã tích hợp + có dữ liệu** | Datasource/telemetry hoạt động trong phạm vi truy vấn | Cho phép điều tra; liên kết đến Explore/traces |
| **Đã tích hợp + không có kết quả** | Query không trả series/trace trong khoảng đang chọn | Hiện `No data`; kiểm tra time range, labels, sampling, ingest |
| **Chưa tích hợp** | Môi trường chưa được cấu hình nguồn này | Ghi “Logs/Traces chưa được cấu hình cho môi trường” |
| **Không đủ quyền** | Người xem không được phép truy vấn datasource/tenant | Hiện thông tin quyền phù hợp, không hướng dẫn vượt qua |
| **Nguồn lỗi** | Datasource unreachable, auth lỗi, query lỗi | Hiện trạng thái lỗi nguồn, điều tra pipeline |

Nếu không có hỗ trợ native hide, một **Text panel hướng dẫn** hoặc **dashboard link có nhãn** giúp người xem hiểu năng lực môi trường tốt hơn một panel rỗng không giải thích. Khi có điều kiện hide, vẫn nên hiển thị **tín hiệu thông báo vì sao nguồn vắng mặt**, đặc biệt với dữ liệu quan trọng.

### 10.1. Vì sao filter/transformations không nên dùng để giả lập hide panel?

Query lọc `environment=prod` khi người dùng chọn staging có thể trả rỗng. Transformation `Filter data by values` có thể bỏ mọi hàng. Nhưng **panel container và chi phí query có thể vẫn tồn tại**. Việc đổi `No value` thành chuỗi rỗng cũng không nhất thiết bỏ panel khỏi grid.

Không lấy việc một panel không có giá trị, không có legend hoặc nền trong suốt làm bằng chứng rằng tính năng **conditional visibility** đã hoạt động. Cần thử trạng thái UI: panel có còn trong cấu trúc bố cục, khoảng trống, keyboard navigation và query lifecycle không?

## 11. Biến dashboard: dùng cho chế độ xem, không lạm dụng làm logic ứng dụng

Giả sử tạo Custom variable `view` có hai values:

```text
Name:   view
Values: overview,details
Default: overview
```

Đây là **đầu vào rõ ràng cho người dùng**. Nếu instance hỗ trợ native conditional visibility theo variable, có thể dùng `view` để điều khiển quy tắc được UI cho phép. Nếu **không hỗ trợ**, biến tự nó chỉ giữ lựa chọn, **không tự ẩn/hiện panel**; cần row collapsed hoặc điều hướng sang dashboard Details.

### 11.1. Phân biệt variable điều khiển bố cục và variable lọc dữ liệu

| Variable | Vai trò | Dùng trong query? | Tác động bố cục khi không có native hide? |
|---|---|---|---|
| `view` | Chế độ Overview/Details | Không bắt buộc; nên giữ như metadata giao diện | **Không tự tạo điều kiện ẩn** |
| `service` | Chọn service cần quan sát | Có, theo nhãn thực | Chỉ đổi dữ liệu |
| `environment` | Chọn môi trường | Có, theo quyền/tenant | Chỉ đổi dữ liệu |
| `pod` | Chọn một/nhiều pod | Có | Có thể điều khiển **repeat** nếu được cấu hình |
| `datasource` | Chọn data source khi plugin hỗ trợ | Có thể | Không chứng minh nguồn telemetry đã tích hợp |

Một biến lọc dữ liệu có thể bị sử dụng ở PromQL/LogQL bằng định dạng khác nhau (`=~"${service:regex}"` cho Multi-value). Cần kiểm tra các query thực gửi qua Query inspector; **filter sai không nên được xử lý bằng cách ẩn cả panel**.

### 11.2. Không dùng trạng thái biến làm “quyền”

Một người dùng có thể sửa `var-environment=prod` trong URL hoặc thay dashboard variable bằng giá trị khác. Vì vậy, “chỉ hiện traces khi `show_traces=true`” là **thiết kế tương tác**, không phải cơ chế cho phép/không cho phép đọc traces. Phân quyền phải nằm ở data source/tenant/backend và folder/dashboard thích hợp.

## 12. Kịch bản tích hợp Prometheus, Loki và Tempo

**Bối cảnh giả định:** dịch vụ `checkout` chạy trong `prod` và `staging`. Cả hai có metrics Prometheus; chỉ `prod` được cấu hình Loki và Tempo đầy đủ. Người trực muốn một dashboard vận hành ở cả hai môi trường.

### 12.1. Phần metrics luôn hiển thị

HTTP requests/s:

```promql
sum(
  rate(
    http_requests_total{
      service="checkout",
      environment="${environment}"
    }[$__rate_interval]
  )
)
```

Tỷ lệ HTTP 5xx:

```promql
sum(
  rate(http_requests_total{
    service="checkout",
    environment="${environment}",
    status=~"5.."
  }[$__rate_interval])
)
/
sum(
  rate(http_requests_total{
    service="checkout",
    environment="${environment}"
  }[$__rate_interval])
)
```

Các metric/labels này là **ví dụ**, cần xác minh trong Explore. HTTP 5xx ratio trả tỷ số **0–1** khi mẫu số hợp lệ; unit tương ứng của Grafana là Percent (0.0–1.0). Không tự biến `No data` thành 0% lỗi nếu staging thiếu instrumentation hoặc scrape.

### 12.2. Khối logs chỉ nên có khi hữu ích

Một LogQL tìm log timeout:

```logql
{service="checkout", environment="${environment}"} |= "timeout"
```

Đây là **log query**; thích hợp với Logs visualization/Explore. Nếu prod có Loki còn staging chưa có, lựa chọn phải rõ ràng:

- **Native:** chỉ ẩn/hiện khối logs theo capability đã xác minh **nếu tính năng/điều kiện thực được hỗ trợ**.
- **Fallback:** đặt một row Logs thu gọn hoặc một dashboard Logs riêng; trên staging ghi rõ “Loki chưa tích hợp” thay vì cho rằng không có lỗi.
- **Không nên:** chạy query trả rỗng ở staging rồi dùng một transformation khiến nội dung panel biến mất và coi đó là kiểm soát hiển thị.

### 12.3. Khối traces theo Tempo

Ví dụ tìm traces của service bằng TraceQL:

```traceql
{ resource.service.name = "checkout" }
```

Traces có thể bị sampling, đến muộn hoặc hết retention. **Không có trace kết quả** không chứng minh Tempo chưa tích hợp hay dịch vụ không có request. Muốn mở request cụ thể, dùng liên kết `trace_id` từ log/exemplar nếu telemetry và plugin hỗ trợ; tính năng trace search/drilldown cần được kiểm chứng theo bản plugin đang dùng.

### 12.4. Kiến trúc bố cục đề xuất

```mermaid
flowchart TD
    A[Dashboard Checkout<br/>service + environment + time]
    M[Metrics summary<br/>Prometheus, luôn thấy]
    D{Có cơ chế visibility gốc<br/>và capability được xác nhận?}
    L[Khối Logs / Loki]
    T[Khối Traces / Tempo]
    R[Fallback: row thu gọn<br/>hoặc dashboard Details]
    A --> M
    A --> D
    D -->|Có| L
    D -->|Có| T
    D -->|Không| R
    L --> E[Explore / điều tra]
    T --> E
    R --> E
```

Hình trên mô tả **lựa chọn thiết kế**, không khẳng định một màn hình Grafana bất kỳ hỗ trợ tất cả các nhánh. Khi liên kết qua dashboard khác, luôn kiểm tra **time range**, tên biến, nhãn thực và quyền truy vấn của người xem.

## 13. Conditional visibility và hiệu năng query

Một dashboard có 30 panel Loki/Tempo có thể nặng nếu chúng đều chạy query trong lúc người trực chỉ xem ba KPI. Nhưng **ẩn một panel không đồng nghĩa query chắc chắn không chạy**. Tùy renderer/phiên bản/plugin và cách widget được quản lý, truy vấn có thể được thực hiện, hủy hoặc trì hoãn khác nhau. Phải **đo/kiểm tra bằng công cụ của Grafana và backend** khi hiệu năng là yêu cầu.

### 13.1. Cách kiểm chứng thay vì giả định

1. Ghi nhận thời gian mở dashboard, số requests và tải datasource khi ở chế độ Overview.
2. Chuyển sang Details hoặc mở row; quan sát query thực sự phát sinh qua Query inspector/telemetry của backend.
3. Kiểm tra refresh interval, dashboard time range và các nguồn nặng (Loki quét log lớn, TraceQL tìm kiếm nhiều trace).
4. Thử trạng thái panel/row bị ẩn hoặc thu gọn: có giảm truy vấn hay không?
5. Nếu không giảm, cân nhắc **dashboard Details riêng** để cách ly truy vấn nặng thay vì dựa vào hide.
6. Giới hạn Multi-value/All, số panel repeat và dữ liệu trả về; không sử dụng trạng thái visibility thay cho giới hạn query.

### 13.2. Tiêu chí thiết kế

| Tình huống | Thiết kế thường hợp lý |
|---|---|
| Overview được mở thường xuyên | Chỉ đặt KPI quan trọng và query nhẹ ở trang đầu |
| Query logs/traces tốn tài nguyên | Mở qua link Explore hoặc dashboard Details khi cần |
| Nhiều pod thay đổi liên tục | Repeat theo biến có giới hạn hoặc Table Top N |
| Màn hình giám sát cố định | Bố cục ổn định, màu/ngưỡng rõ, không ẩn tín hiệu quan trọng |
| Người dùng di động | Kiểm tra responsive layout trên màn hình hẹp; không nhầm với điều kiện feature |

## 14. Provisioning và kiểm tra tương thích trước khi phát hành

### 14.1. Không lưu một khóa JSON giả định rồi hy vọng “tự hoạt động”

Khi dashboard được quản lý bằng **provisioning hoặc dashboard-as-code**, mọi thuộc tính hiển thị có điều kiện phải xuất phát từ **schema và tính năng được hỗ trợ**. Nếu bản chạy chưa hỗ trợ, việc thêm trường tùy ý như `visible_when` (pseudocode ở mục 6) **không phải cách bật tính năng**.

Các bước quản lý đề xuất:

1. Ghi lại **phiên bản Grafana, loại dashboard, trạng thái tính năng và plugin** của môi trường đích.
2. Xây một dashboard thử chỉ có một điều kiện hiển thị.
3. Lưu/export cấu hình theo cách Grafana hỗ trợ, xem cách phiên bản đó biểu diễn quy tắc **thật**.
4. Đưa bản cấu hình được xuất/kiểm chứng vào version control, review thay đổi JSON/schema, query và quyền.
5. Import/provision trên instance staging **đúng phiên bản/cấu hình tương thích**, kiểm tra cả hai trạng thái của điều kiện.
6. Kiểm tra lần đồng bộ tiếp theo không ghi đè thao tác UI ngoài dự kiến.
7. Chuẩn bị **fallback** rõ: row thu gọn hoặc hai dashboard riêng khi tính năng chưa có ở một môi trường.

### 14.2. Không nhầm preview với cam kết ổn định

Nếu một khả năng nằm trong **preview/feature toggle**, chưa được bảo đảm trên mọi instance hoặc không tương thích với quy trình provisioning hiện có, đội vận hành cần cân nhắc:

- Có được phép kích hoạt tính năng đó trên production không?
- Có cơ chế rollback hoặc dashboard dự phòng không?
- Giao diện có hoạt động trên viewer/kiosk/embed không?
- Có giới hạn khi xuất/nhập dashboard hoặc nâng/hạ phiên bản không?
- Có người phụ trách kiểm thử sau mỗi lần nâng cấp không?

Không nên dùng một cơ chế hiển thị chưa được kiểm chứng làm **điểm phụ thuộc duy nhất** để người trực nhận biết mất telemetry hoặc lỗi hệ thống.

## 15. Ma trận kiểm thử các trạng thái

Giả sử dự án có `view=overview/details` và môi trường `prod/staging`:

| Trường hợp | Nguồn telemetry | Hiển thị mong muốn | Điều phải kiểm tra |
|---|---|---|---|
| Overview + prod | Prometheus, Loki, Tempo đầy đủ | KPI luôn thấy; chi tiết ẩn/thu gọn theo thiết kế | Có thể mở Details mà vẫn giữ time range |
| Details + prod | Đầy đủ | Logs/traces/pod breakdown truy cập được | Đúng service, đúng quyền, dữ liệu có thể tra cứu |
| Overview + staging | Chỉ Prometheus | KPI vẫn thấy, trạng thái logs/traces được giải thích | Không nhầm “chưa tích hợp” với “không có lỗi” |
| Details + staging | Chỉ Prometheus | Fallback rõ, không dùng link hỏng hoặc sai tenant | Có hướng dẫn thay thế nếu truy vấn logs/traces không khả dụng |
| Viewer thiếu quyền Tempo | Tempo có dữ liệu nhưng viewer không được phép | Trải nghiệm có thông báo phù hợp, truy cập bị chặn ở backend | UI ẩn không phải điều kiện bảo mật |
| Nguồn Tempo lỗi tạm thời | Đã tích hợp nhưng đang hỏng | Hiển thị lỗi/freshness, không gọi là “chưa cài” | Phân biệt capability và health |
| Môi trường Grafana khác phiên bản | Native rule không được hỗ trợ ở một instance | Fallback được chọn và hoạt động | Không dùng schema không tương thích |
| Chọn All pod | Có rất nhiều series/pod | Số panel/query được giới hạn | Repeat không làm quá tải |

### 15.1. Checklist xác minh UI và dữ liệu

- [ ] Đã kiểm tra **phiên bản, dashboard type, feature flags, plugin** ở instance đích?
- [ ] Đã phân biệt điều kiện **giao diện**, **filter dữ liệu** và **quyền truy cập**?
- [ ] Nếu dùng native visibility, đã thử **đúng/sai** và kiểm tra **khoảng trống layout**?
- [ ] Nếu không hỗ trợ, đã chọn row collapsed/dashboard khác thay vì giả lập bằng No data?
- [ ] Các KPI mất dữ liệu/sức khỏe nguồn luôn có thể được người trực nhận biết?
- [ ] `view`/`environment`/`service`/`pod` có vai trò riêng và nội suy đúng query?
- [ ] Chuyển Overview → Details có giữ **From/To**, timezone và biến cần thiết?
- [ ] Quyền backend/tenant vẫn bảo vệ dữ liệu khi URL/variables thay đổi?
- [ ] Đã so số query/thời gian tải để biết hide/row collapse có thực sự giảm tải không?
- [ ] Đã kiểm tra accessibility, keyboard navigation, mobile/kiosk khi phù hợp?
- [ ] Dashboard JSON/provisioning được xuất/kiểm tra trên phiên bản mục tiêu?
- [ ] Có đường dự phòng khi tính năng preview bị tắt hoặc bản Grafana khác không hỗ trợ?

## 16. Bài thực hành: thiết kế dashboard linh hoạt cho hai môi trường

**Bối cảnh giả định:** đội SRE quản lý `checkout` ở `prod` và `staging`. Prod có Prometheus/Loki/Tempo; staging chỉ instrument metrics. Đội sử dụng hai instance Grafana có khả năng hỗ trợ bố cục khác nhau. Nhiệm vụ là có **Overview gọn**, **Details đủ thông tin**, không ngụy trang thiếu telemetry và không phụ thuộc tính năng không được chứng thực.

### Phần A — Khảo sát tính năng

1. Xác định phiên bản, loại dashboard, plugin và tính năng được bật ở **từng instance**.
2. Tạo dashboard thử với một panel văn bản tên `Visibility test`. Nếu UI có tùy chọn hiển thị có điều kiện theo biến, thử với `view=overview/details`. Nếu không có, **không** nhập pseudocode `visible_when` vào JSON.
3. Ghi lại kết quả: panel có biến mất khỏi lưới hay chỉ nội dung không hiển thị? Có hoạt động sau reload/export không?
4. Chọn một **fallback** có thể triển khai được trên cả hai instance.

### Phần B — Thiết kế khu vực Overview

5. Tạo Time series `HTTP requests/s` và `5xx ratio` từ Prometheus; có thể thêm p95 nếu ứng dụng xuất histogram phù hợp.
6. Đặt unit `requests/s` và `Percent (0.0–1.0)` đúng kiểu query; không nhân 100 hai lần.
7. Thêm chỉ số/signal về **độ tươi metrics** để phân biệt No data với giá trị 0 thật.
8. Đảm bảo các chỉ số quan trọng vẫn hiện khi chọn `view=details` hoặc đang thu gọn row.

### Phần C — Thiết kế khu vực Details

9. Thêm bảng lỗi theo route/pod, Loki Logs query và data link tới Tempo khi dữ liệu có và được phép xem.
10. Nếu native visibility được hỗ trợ, cấu hình điều kiện **đã kiểm chứng** để phần chi tiết chỉ xuất hiện ở trạng thái mong muốn; thử cả hai nhánh.
11. Nếu không hỗ trợ, tạo row **“Điều tra chi tiết”** có thể thu gọn hoặc dashboard **“Checkout – Details”** riêng.
12. Thêm mô tả rõ ràng khi `environment=staging` chưa có Loki/Tempo. Đừng coi kết quả rỗng là “không có lỗi”.
13. Nếu lặp panel theo `pod`, thử chọn một, hai, nhiều pod và All; giới hạn số lượng hợp lý để tránh quá nhiều query.

### Phần D — Kiểm thử vận hành

14. Từ một spike ở Overview, mở Details với **đúng khoảng tuyệt đối** và biến `service/environment`; tìm log timeout và trace ID khi có.
15. Kiểm tra với một tài khoản viewer không có quyền data source production: thay URL/variable không được cho phép đọc dữ liệu bị chặn.
16. Thử tạm mất kết nối Loki trên prod: hiển thị **lỗi nguồn** thay vì thông báo “Loki chưa tích hợp”.
17. Kiểm tra thời gian tải và query count khi row đóng/mở hoặc điều kiện hiển thị chuyển trạng thái.
18. Lưu/export dashboard theo quy trình, kiểm thử import/provision trên instance đích và ghi fallback đã chọn.

### Tiêu chí đạt

| Năng lực | Bằng chứng |
|---|---|
| Phân biệt khái niệm | Nêu được native visibility khác filter/No data/repeat/collapse/RBAC |
| Kiểm tra phiên bản | Có ghi phiên bản, loại dashboard, trạng thái tính năng/plugin |
| Thiết kế điều kiện | Hiểu điều kiện Overview/Details là **yêu cầu giao diện** |
| Fallback | Có row thu gọn hoặc dashboard riêng chạy được khi không có native hide |
| Metrics | Query Prometheus và đơn vị đúng, không che missing telemetry |
| Logs/traces | Biết Loki/Tempo có thể thiếu do triển khai, quyền, sampling hoặc ingest |
| Data links | Giữ service, environment, time range khi drilldown |
| Bảo mật | Có kiểm tra permission ở datasource/backend, không dựa vào hide |
| Hiệu năng | Không suy rằng phần tử bị ẩn chắc chắn ngừng query |
| Provisioning | Cấu hình đúng schema được version đích hỗ trợ, có fallback |

## 17. Tự kiểm tra

1. Một panel Prometheus trả `No data` sau khi đổi biến service. Có thể kết luận panel đã được “conditional hide” không?
2. `view=details` là một Custom variable. Khi phiên bản Grafana không hỗ trợ điều kiện hiển thị theo biến, nó có tự làm row biến mất không?
3. Row collapsed và native conditional visibility khác nhau ở điểm nào?
4. Vì sao **repeat panel theo pod** không nên dùng như một cách chung để bật/tắt khu vực Logs?
5. Prod có Tempo nhưng query không tìm được traces trong 10 phút. Có thể kết luận Tempo chưa tích hợp không?
6. Ẩn một panel chứa dữ liệu nhạy cảm có thay thế datasource/tenant permission không?
7. Vì sao dashboard Overview và Details nên giữ **absolute time range** khi điều tra một sự cố cũ?
8. Nếu một schema không hỗ trợ `visible_when` (pseudocode bài này), bạn có nên thêm khóa đó vào JSON provisioning không?
9. Khi panel được ẩn, có thể mặc nhiên khẳng định backend không nhận query nữa không?
10. Khi nâng cấp Grafana, cần kiểm tra những gì ngoài “panel có còn hiện không”?

**Gợi ý:** (1) không, chỉ là kết quả query; (2) không; (3) collapsed là nhóm UI được đóng/mở, native visibility là quy tắc chỉ dùng khi hỗ trợ; (4) repeat quản lý số bản panel theo lựa chọn; (5) không, còn sampling/retention/quyền/time range; (6) không; (7) giữ đúng giai đoạn sự cố; (8) không; (9) không; (10) tính năng, schema, query lifecycle, quyền, dữ liệu, link, layout và provisioning.

## 18. Ghi nhớ

**Thiết lập khả năng hiển thị có điều kiện theo tính năng phiên bản** nghĩa là thiết kế dashboard linh hoạt **dựa trên khả năng đã được kiểm chứng của Grafana đang chạy**, không dựa vào một nút hay khóa JSON được tưởng tượng là có ở mọi phiên bản. Cần phân biệt **ẩn/hiện phần tử**, **filter dữ liệu**, **repeat**, **row collapse**, **responsive layout** và **phân quyền**. Nếu instance hỗ trợ native visibility, hãy kiểm tra điều kiện, trạng thái đúng/sai, bố cục và export/provision. Nếu không, dùng **rows thu gọn hoặc dashboard Tổng quan/Chi tiết với data links**; đặt trạng thái thiếu telemetry rõ ràng thay vì làm panel rỗng “biến mất”. Dù chọn cách nào, các truy vấn Prometheus/Loki/Tempo vẫn phải đúng đơn vị và thời gian, quyền vẫn phải được bảo vệ ở backend, và tính tương thích phải được kiểm tra khi nâng cấp hoặc triển khai qua provisioning.
