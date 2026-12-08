# Làm quen chế độ xem, chế độ sửa và trình biên tập panel

## 1. Mục tiêu của buổi thực hành

Trong module **OBSERVABILITY_VISUALIZATION_GRAFANA**, Grafana được dùng để truy vấn và trực quan hóa **metrics, logs và traces** từ Prometheus, Loki, Tempo hoặc nguồn dữ liệu tương thích. Người vận hành thường bắt đầu bằng việc **xem dashboard** để nhận ra triệu chứng, chuyển sang **Explore** để điều tra và chỉ vào **chế độ sửa** khi cần cải thiện cách hiển thị hoặc truy vấn. Chương **Môi trường thực hành** giúp người học làm chủ những thao tác đó trước khi xây dựng dashboard phức tạp với variables, transformations, liên kết tín hiệu, phân quyền và provisioning.

Sau bài này, người học có thể:

- Phân biệt **chế độ xem dashboard**, **chế độ sửa dashboard** và **trình biên tập một panel**; biết trường hợp nào nên dùng Explore.
- Đọc các điều khiển quan trọng ở chế độ xem: phạm vi thời gian, làm mới dữ liệu, biến lọc và menu panel.
- Mở trình biên tập, xác định nơi chọn datasource, viết query, chọn visualization và cấu hình các tùy chọn hiển thị.
- Tạo hoặc sửa một panel thử nghiệm; xác minh khác biệt giữa **áp dụng thay đổi vào dashboard đang sửa** và **lưu dashboard để giữ thay đổi**.
- Nhận biết giới hạn quyền truy cập và các trường hợp dashboard do provisioning quản lý.

> **Phạm vi:** tên nút và vị trí thanh công cụ có thể khác đôi chút giữa các phiên bản Grafana hoặc cấu hình của tổ chức. Hãy nhận diện **chức năng** (`Edit`, `Add visualization`, `Queries`, `Save dashboard`, ...) thay vì chỉ dựa vào vị trí cố định trên màn hình.

## 2. Ba mức thao tác cần phân biệt

Grafana có nhiều màn hình liên quan nhưng mục đích khác nhau. Bảng dưới mô tả trạng thái thường gặp khi làm việc với một dashboard:

| Nơi thao tác | Câu hỏi chính | Những việc thực hiện | Tác động |
| --- | --- | --- | --- |
| **Dashboard – chế độ xem (View)** | Điều gì đang xảy ra? | Chọn thời gian, xem panel, đổi variables, xem chi tiết và mở liên kết điều tra | Chủ yếu thay đổi cách **đọc** dữ liệu; không phải chỉnh cấu trúc dashboard |
| **Dashboard – chế độ sửa (Edit)** | Dashboard cần bố trí những gì? | Thêm/xóa/sắp xếp panels, rows, chỉnh thông tin dashboard, mở editor của panel | Tạo **bản chỉnh sửa chưa lưu** cho dashboard |
| **Panel editor** | Panel này lấy dữ liệu và hiển thị thế nào? | Chọn datasource, chỉnh query, transformations, loại biểu đồ, đơn vị, legend, thresholds, overrides, links | Thay đổi **một panel** trong bản dashboard đang chỉnh sửa |
| **Explore** | Truy vấn nào giúp kiểm chứng giả thuyết? | Thử PromQL/LogQL/TraceQL, đổi thời gian, xem log/trace và chi tiết query | Là môi trường điều tra; thay đổi tại đây **không tự cập nhật** panel trên dashboard |

Một hành trình phổ biến:

```mermaid
flowchart TD
    A[Xem dashboard] --> B[Đổi time range và variables]
    B --> C{Cần điều tra sâu?}
    C -->|Có| D[Explore: thử truy vấn, xem logs hoặc traces]
    D --> A
    C -->|Cần sửa dashboard| E[Dashboard Edit]
    A -->|Có quyền sửa| E
    E --> F[Panel editor]
    F --> G[Áp dụng hoặc quay về dashboard đang sửa]
    G --> H{Đã kiểm tra đúng?}
    H -->|Chưa| F
    H -->|Đúng| I[Lưu dashboard]
    I --> J[Mở lại để xác minh]
```

**Điểm cần nhớ:** *xem*, *chỉnh sửa trên màn hình* và *lưu lâu dài* là những bước khác nhau. Việc đóng panel editor hoặc nhìn thấy một biểu đồ mới trên dashboard chưa chắc có nghĩa thay đổi đã được lưu.

## 3. Chuẩn bị môi trường thực hành

Người học cần một phiên Grafana có thể đăng nhập, ít nhất một datasource dùng để xem dữ liệu và **quyền sửa dashboard trong không gian thực hành** nếu muốn thực hiện phần tạo panel. Môi trường có thể gồm:

| Thành phần | Dùng để làm gì? | Điều kiện cần kiểm tra |
| --- | --- | --- |
| **Grafana** | Truy cập dashboard, Explore, panel editor | Mở được giao diện và có quyền phù hợp |
| **Prometheus hoặc datasource metrics tương thích** | Query và vẽ time series | Datasource xuất hiện trong danh sách, query chạy được |
| **Loki** (tùy chọn) | Xem logs trong Explore/panel hỗ trợ | Có log streams và labels thực tế |
| **Tempo** (tùy chọn) | Điều tra traces, liên kết từ logs hoặc metrics | Có traces và được cấu hình làm datasource |

Đây là bài thực hành **giao diện**, không yêu cầu phải có đồng thời cả Prometheus, Loki và Tempo. Phần thực hành chính dùng Prometheus vì có thể tạo một chuỗi dữ liệu kiểm thử ngay cả khi chưa instrument ứng dụng. Nếu không có Prometheus, dùng datasource metrics khác mà môi trường cung cấp, hoặc dùng **TestData DB** nếu quản trị viên đã bật; giao diện và ngôn ngữ query sẽ khác theo datasource.

**Trước khi sửa:** mở một dashboard dành riêng cho học tập hoặc tạo một bản sao bằng chức năng **Save as** nếu được cấp quyền. Không thực hành thay đổi trực tiếp trên dashboard vận hành chung. Nếu dashboard được quản lý từ file provisioning/Git, giao diện có thể không cho lưu, hoặc thay đổi có thể bị cấu hình gốc ghi đè ở lần đồng bộ sau.

## 4. Làm quen chế độ xem dashboard

Ở menu điều hướng Grafana, vào **Dashboards**, tìm dashboard được giao và mở nó. Chế độ xem là nơi người dùng tập trung trả lời câu hỏi vận hành mà không phải hiểu ngay chi tiết truy vấn của từng panel.

Những thành phần cần nhận diện:

| Thành phần | Thao tác | Lưu ý diễn giải |
| --- | --- | --- |
| **Tên dashboard, thư mục, breadcrumbs** | Xác định dashboard/không gian đang xem | Hai dashboard có tên gần giống có thể khác môi trường |
| **Time range picker** | Chọn `Last 15 minutes`, `Last 1 hour` hoặc khoảng tuyệt đối | Đổi thời gian sẽ thay đổi những điểm dữ liệu được truy vấn |
| **Refresh** | Chạy lại dữ liệu; chọn tự làm mới nếu phù hợp | Refresh dày đặc có thể gây tải lên datasource |
| **Dashboard variables** | Lọc `environment`, `cluster`, `service`... nếu dashboard có cấu hình | Một biến không hiện trên mọi dashboard; lọc sai có thể cho kết quả rỗng |
| **Panel title và legend** | Xem mục đích và các chuỗi dữ liệu | Đọc đúng đơn vị như `%`, `ms`, `req/s` |
| **Panel menu (`...` hoặc menu cạnh tiêu đề)** | Mở `Inspect`, `Edit` nếu có quyền, liên kết và các hành động panel | Tùy phiên bản/permission, một số mục có thể không xuất hiện |
| **Panel links / data links** | Mở dashboard hoặc ngữ cảnh điều tra liên quan | Đích liên kết phụ thuộc cấu hình của tác giả dashboard |

Hãy thử chọn `Last 1 hour`, sau đó `Last 6 hours`, rồi quay lại khoảng ban đầu. Nếu có biến `service`, chọn hai giá trị khác nhau và quan sát tiêu đề, legend, dữ liệu rỗng hay có. Di chuột trên time series để xem tooltip; dùng legend để xác định series; thử kéo chọn một khoảng trên đồ thị nếu visualization hỗ trợ để phóng to trục thời gian.

**Bốn câu hỏi khi đọc một panel:** panel đo *cái gì*, trên *đối tượng nào*, trong *khung thời gian nào*, với *đơn vị nào*? Chẳng hạn `up` của Prometheus là trạng thái scrape thành công của target, không tự động chứng minh API đó phục vụ người dùng bình thường. Một đường thẳng bằng 0 cũng khác một panel **No data**; cần hiểu query và datasource trước khi kết luận.

### 4.1. Inspect thay vì đoán

Khi một đồ thị có vẻ bất thường, mở menu panel → **Inspect** (hoặc tính năng xem dữ liệu/query tương đương) nếu quyền và phiên bản cho phép. Trong các màn hình inspect, người dùng có thể thấy dữ liệu trả về, thông tin query hoặc thống kê yêu cầu, tùy loại panel. Đây là cách kiểm tra xem dữ liệu đã sai ở nguồn, ở query, hay chỉ hiển thị chưa phù hợp.

**Ví dụ:** một panel tên “Error rate” báo 0 nhưng Inspect không có series. Không có dữ liệu trả về **không đồng nghĩa** tỷ lệ lỗi bằng 0%; cần kiểm tra biến `service`, time range và kết nối datasource.

## 5. Vào chế độ sửa dashboard

Để sửa bố cục hoặc panel, dùng nút **Edit** trên dashboard nếu có; tùy phiên bản, có thể mở panel menu → **Edit** để đi thẳng vào editor của panel đó. Chế độ sửa dashboard thường cung cấp thao tác thêm visualization, di chuyển, thay đổi kích thước, quản lý rows hoặc cấu hình dashboard.

Trước khi thao tác, xác định:

1. **Bạn có quyền sửa không?** Vai trò `Viewer` thường chỉ xem; quyền `Editor`/`Admin` hoặc phân quyền chi tiết theo folder/dashboard có thể cho phép sửa. Tên vai trò không thay thế việc kiểm tra quyền thực tế tại dashboard.
2. **Bạn đang sửa bản nào?** Nếu là dashboard của cả nhóm, hãy làm việc trên bản sao trong thư mục thực hành. Nút **Save as** có thể tạo một dashboard mới khi được phép.
3. **Dashboard có được provision từ code không?** Môi trường dùng provisioning và Git có thể yêu cầu sửa cấu hình nguồn rồi đồng bộ lại; có nơi không cho lưu trực tiếp hoặc sẽ ghi đè các chỉnh sửa UI.
4. **Có bản thay đổi chưa lưu không?** Grafana có thể hiển thị dấu hiệu thay đổi hoặc hỏi khi rời trang; hãy kiểm tra trước khi chuyển sang dashboard khác.

Chế độ **Edit** cấp phép thao tác bố cục, nhưng **panel editor** là nơi sửa truy vấn và cách trực quan hóa. Nếu không tìm thấy `Edit`, kiểm tra quyền và trạng thái dashboard trước; không cần tìm đường vòng để thay đổi dashboard đã được tổ chức khóa.

## 6. Cấu trúc trình biên tập panel

Từ dashboard thực hành, chọn **Edit**, rồi **Add visualization** (hoặc `Add` → `Visualization` theo phiên bản) để mở editor tạo panel. Với panel có sẵn, dùng panel menu → **Edit**. Một panel thường gồm các khu vực chức năng:

| Khu vực | Cấu hình thường gặp | Câu hỏi nên tự hỏi |
| --- | --- | --- |
| **Datasource và Queries** | Chọn Prometheus/Loki/...; query builder hoặc code editor; query options; chạy query | Truy vấn nguồn nào, có đúng metric/labels và khoảng thời gian không? |
| **Preview** | Bản xem trước biểu đồ sau query và tùy chọn hiện tại | Kết quả có đúng dạng dữ liệu mình kỳ vọng? |
| **Transformations** | Filter, organize fields, join, reduce, rename tùy dữ liệu | Có cần chuyển đổi kết quả để hiển thị, và phép đổi này có làm sai ý nghĩa không? |
| **Visualization** | Time series, Stat, Table, Logs, Gauge, Heatmap... tùy datasource và plugin | Loại biểu đồ có phù hợp câu hỏi vận hành? |
| **Panel options** | Tiêu đề, mô tả, liên kết panel | Người xem có hiểu panel mà không cần hỏi người viết? |
| **Standard options** | Unit, decimals, min/max, display name, màu | Đơn vị và cách làm tròn có làm sai lệch nhận thức? |
| **Thresholds, value mappings, overrides** | Màu/ngưỡng, đổi cách hiển thị trạng thái, cấu hình riêng cho từng field | Ngưỡng có cơ sở SLO/capacity hay chỉ là số tùy ý? |
| **Data links** | Liên kết tới URL, dashboard hoặc Explore có ngữ cảnh | Có đường đi điều tra tiếp theo khi nhìn thấy bất thường? |

Vị trí tab `Queries`, `Transformations`, danh sách visualization và nút xác nhận có thể thay đổi giữa các phiên bản. Trong Grafana, việc chọn **visualization** không tự làm dữ liệu hợp lệ: query phải trả về kiểu dữ liệu thích hợp. Ví dụ, time series cần giá trị theo thời gian, còn table phù hợp các hàng và cột có nhãn rõ ràng.

### 6.1. Khác nhau giữa query, transformation và field options

Hãy hình dung một panel hiển thị số request theo `job`:

- **Query** (thực hiện ở datasource) chọn và tổng hợp dữ liệu. Với Prometheus, `sum by (job) (up)` trả về số target được scrape thành công trong mỗi job tại thời điểm truy vấn; đây không phải throughput ứng dụng.
- **Transformation** (thực hiện trên kết quả datasource trong Grafana) có thể lọc trường, đổi tên trường hoặc sắp xếp cột của bảng; không thay thế các phép tính PromQL như `rate()` hay phép gộp histogram đúng ngữ nghĩa.
- **Field options** quyết định cách trình bày kết quả, như số chữ số thập phân, đơn vị `short`, tên series hoặc màu. Chúng không sửa dữ liệu thật ở Prometheus.

**Cảnh báo:** transformation join giữa hai query khác labels, trục thời gian hoặc số mẫu có thể tạo giá trị rỗng hoặc ghép sai. Hãy xem dữ liệu gốc trước khi áp dụng transformation và kiểm tra lại trong **Preview/Inspect**.

## 7. Thực hành chính: tạo panel thử nghiệm với Prometheus

Bài tập này chỉ dùng một dashboard thử nghiệm và một truy vấn cơ bản, đủ để trải nghiệm cả chế độ xem, chế độ sửa và panel editor. Giả định Grafana có datasource Prometheus hoạt động và bạn được quyền lưu dashboard trong thư mục thực hành.

### Bước 1: Xem trạng thái ban đầu

Mở dashboard thực hành ở **View**, chọn `Last 1 hour` và `Refresh` thủ công. Xem ít nhất một panel có sẵn, ghi lại tên, đơn vị, time range và datasource nếu có thể Inspect. Nếu đang bắt đầu từ dashboard rỗng, ghi nhận tên và thư mục thay vì cố tìm panel không tồn tại.

### Bước 2: Tạo nơi chỉnh sửa

Nếu dashboard hiện có được chia sẻ cho nhóm, tạo bản sao bằng **Save as** nếu thao tác này được cho phép; đặt tên dễ nhận biết, chẳng hạn **Grafana Lab - Panel Editor**. Nếu bạn có quyền tạo dashboard mới trong thư mục thực hành, có thể chọn **Dashboards** → **New dashboard** và làm trên dashboard mới. Nếu cả hai đường đều bị chặn vì quyền, dừng phần ghi và tiếp tục học bằng chế độ xem hoặc Explore; phần kết quả không được coi là đã lưu.

### Bước 3: Mở panel editor

Vào **Edit** trên dashboard thực hành, chọn **Add visualization** (hoặc hành động tương đương), rồi chọn datasource **Prometheus**. Trong khu vực **Queries**, chuyển sang chế độ viết PromQL (`Code`) nếu editor đang ở chế độ builder và nhập:

```promql
up
```

`up` là gauge có giá trị `1` khi lần scrape gần nhất của target thành công và `0` khi thất bại, theo từng target/labels. Nếu Prometheus hoạt động nhưng không có series `up` trong phạm vi query, để kiểm tra **đường đi truy vấn và giao diện** bạn có thể tạm dùng:

```promql
vector(1)
```

`vector(1)` tạo một vector tức thời chứa mẫu dữ liệu có giá trị 1 tại mỗi thời điểm đánh giá của Prometheus. Trong **range query**, Grafana thường biểu diễn thành đường ngang bằng 1; đó là dữ liệu thử nghiệm, **không đo sức khỏe của bất kỳ dịch vụ nào**. Với datasource khác Prometheus, hai biểu thức trên không nhất thiết có hiệu lực.

Chạy query hoặc chờ preview cập nhật. Nếu chưa thấy đường dữ liệu, kiểm tra datasource, time range, query mode (range/instant), kết nối tới backend và thông báo lỗi. **Đừng đánh đồng “No data” với đường 0**.

### Bước 4: Chọn loại visualization và định dạng

Chọn **Time series** và đặt:

| Tùy chọn | Giá trị gợi ý | Vì sao |
| --- | --- | --- |
| Panel title | `Prometheus target scrape status` | Nói đúng metric `up` đang đo |
| Description | `1 = scrape thành công; 0 = scrape thất bại; không thay thế application SLI` | Tránh diễn giải sai |
| Unit | `none` hoặc `short` | `up` không có đơn vị vật lý |
| Decimals | `0` | Giá trị trạng thái 0/1 |
| Legend | Hiện `job`/`instance` nếu datasource trả về nhiều series | Nhìn rõ target nào đang được đo |
| Time range | Giữ `Last 1 hour` | Đối chiếu trực tiếp với chế độ xem ban đầu |

Chỉ cấu hình legend theo **nhãn thực tế**; `vector(1)` không có `job` hay `instance` để phân biệt. Chưa cần đặt thresholds đỏ/xanh cho bài này. Nếu muốn thử, hãy luôn ghi chú ý nghĩa ngưỡng và kiểm tra xem nó ứng với giá trị 0/1 hay quy tắc nghiệp vụ thật.

### Bước 5: Thử một thay đổi và đọc Preview

Đổi visualization tạm sang **Stat**, quan sát cách cùng query được rút về một hoặc nhiều giá trị; tùy panel và cấu hình reduction, Stat có thể hiển thị giá trị gần nhất thay vì toàn bộ diễn biến. Sau đó đổi lại **Time series**. Hãy chỉ ra: **query không đổi**, nhưng cách người xem nhận thông tin đã đổi. Nếu có nhiều series `up`, hãy chú ý chúng có thể xuất hiện thành nhiều stat/đường riêng biệt; không ngầm cộng hoặc gộp chúng khi chưa có mục đích.

### Bước 6: Áp dụng rồi lưu dashboard

Khi Preview đúng, dùng **Apply** hoặc thao tác xác nhận/quay về dashboard edit tương ứng với phiên bản Grafana đang chạy. Quan sát panel đã xuất hiện trên dashboard ở trạng thái **chỉnh sửa**. Tiếp theo, dùng **Save dashboard** (một số giao diện hiển thị nút `Save` hoặc biểu tượng lưu), nhập ghi chú thay đổi nếu giao diện yêu cầu và xác nhận.

Phân biệt rõ hai mốc:

| Mốc | Điều đã xảy ra | Điều chưa được bảo đảm |
| --- | --- | --- |
| Panel được áp dụng vào dashboard đang Edit | Panel hiện trên bản chỉnh sửa của dashboard | Chưa chắc cấu hình đã lưu vĩnh viễn |
| Dashboard được Save thành công | Cấu hình dashboard được lưu theo quyền và cơ chế lưu của môi trường | Chưa bảo đảm datasource có số liệu thật hoặc bản provisioned không ghi đè về sau |

### Bước 7: Xác minh sau khi lưu

Rời chế độ Edit về **View**, tải lại dashboard bằng cơ chế bình thường của trình duyệt hoặc mở lại từ danh sách Dashboards. Kiểm tra panel **vẫn tồn tại**, tên/mô tả đúng và query trả về dữ liệu theo time range. Mở panel menu → **Edit** một lần nữa để xem truy vấn đã được giữ nguyên; không cần chỉnh sửa tiếp. Nếu panel biến mất sau reload, kiểm tra xem thao tác Save đã thành công hay chưa, có lưu vào dashboard bản sao hay không, và dashboard có bị provisioning quản lý không.

## 8. Thực hành bổ sung: thay đổi panel hiện có

Khi đã quen tạo panel, hãy thử sửa một panel **trong dashboard thực hành**:

1. Từ **View**, mở menu panel → **Edit**; nếu menu chỉ có `Inspect` hoặc không có `Edit`, kiểm tra quyền.
2. Xem datasource và câu query **trước khi sửa**. Ví dụ một panel yêu cầu/giây có thể dùng `rate()` trên counter, không thể thay bằng `sum(http_requests_total)` mà giữ nguyên ý nghĩa.
3. Đổi riêng **panel title** thành tiêu đề rõ đối tượng và đơn vị, ví dụ `Checkout requests/s` nếu query thực sự đo checkout RPS. Đặt mô tả cho bộ lọc environment/route.
4. Thử hiển thị và kiểm tra Preview. Nếu muốn đổi đơn vị từ `s` sang `ms`, dùng field unit/scale phù hợp với **đơn vị của dữ liệu gốc**; việc đổi nhãn hiển thị đơn thuần không sửa số liệu.
5. Áp dụng thay đổi vào dashboard, Save, mở lại View và xác minh. Ghi lại tên dashboard, tên panel, query và hành vi sau reload.

Nếu chỉ muốn thử một truy vấn khác để xác định tại sao panel trống, hãy thử trong **Explore** trước khi thay query của dashboard chung. Explore phù hợp với thao tác thăm dò, còn panel trên dashboard cần truy vấn ổn định và có mục đích rõ ràng.

## 9. Nhìn sang Loki và Tempo trong cùng quy trình

Một người vận hành không nhất thiết dựng panel cho mọi loại dữ liệu. Metrics từ Prometheus thường hiển thị ở Time series/Stat; logs từ Loki thường phù hợp **Logs** hoặc bảng tổng hợp; traces từ Tempo hữu ích khi mở **Explore/trace view** để phân tích span. Liên kết giữa các tín hiệu giúp tiếp tục điều tra từ một panel lỗi hoặc độ trễ.

Ví dụ **chỉ khi** Loki đã có stream mang label `service_name="checkout"`, có thể thử LogQL trong Explore:

```logql
{service_name="checkout"} |= "error"
```

Đây là phép lọc dòng chứa chuỗi `error`, **không** phải định nghĩa chính xác “mọi request lỗi”. Để tạo panel liên quan, chọn datasource Loki và visualization phù hợp, kiểm tra thời gian và nhãn thực có. Không copy nguyên truy vấn nếu pipeline dùng `service`, `app` hoặc label khác.

Với Tempo, chọn datasource ở **Explore**, tìm trace theo khả năng tìm kiếm của backend, rồi xem service/spans và thời gian chờ. Một panel metrics có thể có **data link/exemplar** mở trace tương ứng nếu hệ thống được cấu hình correlation và các trường trace ID phù hợp. Việc hiển thị link không đồng nghĩa link hoạt động: hãy mở thử ở một mốc dữ liệu thực để xác minh time range, trace ID và quyền truy cập.

Hai lưu ý khi xây dựng panel liên quan nhiều datasource:

- **Thời gian nhất quán:** logs/traces có retention và sampling khác metrics; khi tìm một sự cố lúc 09:00, hãy giữ đúng khoảng thời gian đó ở Explore. Không tìm thấy trace có thể do sampling/retention hoặc chưa instrument.
- **Nhãn nhất quán:** `job`, `service`, `service_name`, `resource.service.name` không mặc nhiên là cùng một nhãn trên mọi datasource. Cần map đúng theo cấu hình telemetry của môi trường.

## 10. Các lỗi giao diện dễ gặp và cách xử lý

| Triệu chứng | Nguyên nhân thường gặp | Kiểm tra và xử lý |
| --- | --- | --- |
| Không thấy nút `Edit` | Thiếu quyền sửa, dashboard/không gian bị khóa hoặc giao diện khác phiên bản | Kiểm tra quyền được cấp, panel menu; nhờ quản trị viên cung cấp thư mục thực hành phù hợp |
| Editor không thấy datasource mong muốn | Datasource chưa cấu hình, chưa được cấp quyền hoặc không hỗ trợ loại truy vấn | Kiểm tra danh sách datasource sẵn có và quyền truy cập |
| Panel hiển thị **No data** | Không có series trong time range, variable lọc sai, label/query sai | Thử `up`/`vector(1)` trên Prometheus, bỏ lọc, tăng time range, xem Inspect/Explore |
| Panel hiển thị lỗi query | Sai PromQL/LogQL hoặc backend không phản hồi | Xem thông báo lỗi, kiểm tra cú pháp và query trong Explore |
| Số liệu khác với kỳ vọng | Sai đơn vị, nhầm instant/range, transformation gây mất field, gộp series sai | So query nguồn và Preview/Inspect, kiểm tra unit và transformation từng bước |
| Đổi biểu đồ mà dữ liệu không đổi | Visualization chỉ đổi cách hiển thị | Chọn dạng biểu đồ phù hợp; chỉ sửa query nếu câu hỏi đo lường thay đổi |
| Panel có trên màn hình nhưng mất sau reload | Chỉ áp dụng trong editor, chưa Save; Save thất bại; nhầm bản sao | Xác minh thông báo lưu, dashboard UID/tên/thư mục, quyền và provisioning |
| Dashboard bị quay về cấu hình cũ | Dashboard được provision hoặc đồng bộ từ nguồn khác | Thực hiện chỉnh sửa ở nguồn được tổ chức quy định hoặc dùng bản sao thực hành |
| Refresh liên tục khiến dashboard chậm | Quá nhiều panel, query nặng hoặc refresh quá dày | Giảm tần suất, giới hạn time range/series và kiểm tra chi phí query |

### 10.1. Một số phân biệt quan trọng khi chẩn đoán

- **`0` không phải `No data`:** `0` là giá trị trả về; `No data` là thiếu chuỗi/kết quả phù hợp.
- **`View` không phải `Edit`:** thay đổi time range hay dashboard variables thường nhằm xem một lát cắt dữ liệu; không tạo ra một định nghĩa panel mới.
- **`Apply` không phải `Save dashboard`:** thay đổi trong panel editor cần được lưu ở mức dashboard nếu muốn tồn tại sau khi tải lại.
- **`Inspect` không phải `Edit`:** Inspect giúp kiểm tra dữ liệu hiện có; Edit có thể thay truy vấn và cấu hình panel.
- **`Explore` không phải panel đã lưu:** thử truy vấn trong Explore không tự cập nhật panel; cần chủ động chuyển truy vấn đã xác minh vào editor.

## 11. Phân quyền, thay đổi an toàn và provisioning

Dashboard là tài sản vận hành chung. Chế độ sửa cho phép thay đổi query, loại hiển thị, tên và liên kết điều tra, nên cần tuân theo phạm vi cấp quyền. Trong một hệ thống có phân quyền chi tiết, quyền có thể đến từ **organization role**, folder/dashboard permissions hoặc RBAC; hai người xem cùng dashboard có thể thấy các hành động khác nhau.

Nếu dashboard được **provisioned từ file hoặc Git**, nguồn cấu hình có thể là “source of truth”. Một số cấu hình chặn ghi từ UI; cấu hình khác cho phép ghi nhưng có thể bị ghi đè khi hệ thống đồng bộ. Bởi vậy trước khi chỉnh một dashboard dùng chung, kiểm tra nguồn quản lý của dashboard và quy trình thay đổi. Trong bài học này, bản sao hoặc dashboard thực hành có quyền lưu là đích phù hợp nhất.

Các thao tác sửa **query** cũng có hệ quả vận hành: một query quét hàng triệu series có thể ảnh hưởng datasource; transformation nhiều dòng có thể làm trình duyệt chậm. Ưu tiên query nhỏ, khoảng thời gian hẹp và không đặt auto-refresh quá ngắn khi chưa cần. Không dùng nhãn biến động theo request ID hoặc user ID như cách chia chuỗi metrics, vì cardinality có thể tăng rất cao.

## 12. Kết quả mong đợi và bài tập tự kiểm tra

Kết thúc bài thực hành, người học nên có một dashboard thực hành đã lưu (nếu có quyền) và ghi lại được:

| Tiêu chí | Cách tự xác minh |
| --- | --- |
| Phân biệt được ba chế độ | Nêu đúng thao tác chỉ có trong View, trong Dashboard Edit và trong panel editor |
| Đọc được một panel | Giải thích metric, time range, đơn vị, datasource và các variables có liên quan |
| Tạo được một panel Prometheus | Query `up` (hoặc `vector(1)` thử nghiệm) có preview; tiêu đề và visualization phù hợp |
| Hiểu đường đi lưu | Chỉ ra lúc Apply/quay về dashboard Edit và lúc Save dashboard; reload thấy panel còn tồn tại |
| Biết dùng Explore | Thử một query và giải thích vì sao thay đổi đó chưa sửa dashboard |
| Xử lý được sự cố căn bản | Phân biệt `0`, `No data`, lỗi query và quyền không đủ |
| Biết giới hạn kỹ thuật | Nhận biết trường hợp phân quyền/provisioning chặn lưu và việc cần kiểm tra datasource thực tế |

**Bài tập mở rộng:** trên bản sao thực hành, tạo hai panel dùng cùng truy vấn `up`: một panel **Time series** để xem trạng thái scrape thay đổi theo thời gian, một panel **Stat** để xem giá trị được rút gọn tại thời điểm gần nhất. So sánh hai cách trình bày: khi nào người vận hành cần lịch sử để thấy gián đoạn thoáng qua, và khi nào cần trạng thái hiện tại? Sau đó mở Explore, thử `sum by (job) (up)` để quan sát việc tổng hợp khác với biểu diễn nguyên các series. Không ghi dashboard là “healthy” chỉ vì các target có giá trị `up=1`.

**Điều cốt lõi của bài:** chế độ xem phục vụ **quan sát**, chế độ sửa dashboard phục vụ **tổ chức nội dung**, trình biên tập panel phục vụ **định nghĩa truy vấn và cách hiển thị**; Explore phục vụ **điều tra**. Người vận hành cần biết mình đang ở đâu và khi nào một thay đổi thực sự đã được lưu.
