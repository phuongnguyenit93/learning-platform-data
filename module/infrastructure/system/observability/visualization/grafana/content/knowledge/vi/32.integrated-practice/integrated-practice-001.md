# Tạo dashboard đầu tiên từ dữ liệu mẫu đến panel đã lưu

Một dashboard Grafana đầu tiên cần chứng minh được toàn bộ đường đi: **có nguồn dữ liệu → query trả kết quả → panel trình bày đúng → dashboard được lưu → mở lại vẫn còn nội dung**. Nếu chỉ kéo một biểu đồ lên màn hình rồi rời trang, người học chưa kiểm tra được phần quan trọng nhất: cấu hình có được lưu vào đúng dashboard và người khác có thể mở lại hay không.

Bài thực hành thuộc chương **Thực hành tổng hợp** của module **OBSERVABILITY_VISUALIZATION_GRAFANA**. Module hướng dẫn thiết kế dashboard Grafana để truy vấn và trực quan hóa **metrics, logs và traces** từ Prometheus, Loki, Tempo hoặc nguồn tương thích; người học sử dụng Explore, panels, variables, transformations, liên kết tín hiệu, phân quyền và provisioning để phân tích sự cố hệ thống. Bài này dẫn dắt từ dữ liệu mẫu an toàn đến dashboard đầu tiên có panel đã lưu, rồi mở rộng sang variables, transformations và các nguồn telemetry thật.

> **Kết quả cuối:** Tạo dashboard **Service Health – Lab**, có ít nhất một panel Time series và một panel Stat lấy dữ liệu giả lập từ **TestData DB**, đặt time range, lưu vào folder, mở lại và xác nhận dữ liệu/panel vẫn tồn tại. Người học biết phân biệt panel đang chỉnh sửa với dashboard đã được lưu.

## 1. Mục tiêu học tập

Sau bài thực hành, người học có thể:

1. Mở Grafana và xác định organization, folder cùng quyền cần thiết.
2. Tìm hoặc thêm datasource **TestData DB** để tạo dữ liệu mẫu mà không cần backend production.
3. Tạo dashboard mới và thêm visualization.
4. Chọn đúng datasource, scenario và query.
5. Cấu hình panel Time series với tiêu đề, legend, đơn vị và khoảng thời gian.
6. Tạo panel Stat từ cùng nguồn dữ liệu và chọn phép rút gọn phù hợp.
7. Sắp xếp panel trên dashboard và đặt time range mặc định.
8. Lưu dashboard, chọn folder, xác nhận title và UID.
9. Mở lại dashboard sau reload để kiểm tra tính bền vững của cấu hình.
10. Dùng Explore, Query inspector và Inspect Data để kiểm tra dữ liệu.
11. Phân biệt dữ liệu mẫu giả lập với telemetry thật.
12. Biết khi nào cần dùng variables và transformations.
13. Mở rộng dashboard sang Prometheus, Loki và Tempo theo cùng nguyên tắc.
14. Ghi nhận lỗi, sửa theo từng lớp và đánh giá dashboard theo tiêu chí hoàn thành.

## 2. Phạm vi và quy ước của lab

Lab sử dụng **Grafana UI** và datasource TestData DB. Dữ liệu được sinh bởi plugin để học cấu hình panel. Tên menu, biểu tượng và vị trí nút có thể thay đổi theo Grafana version/edition, nhưng luồng chính vẫn là chọn datasource, query, visualization và lưu dashboard.

| Thành phần | Lựa chọn trong lab | Ý nghĩa |
|---|---|---|
| Grafana | Instance lab được cấp | Nơi tạo dashboard |
| Datasource | TestData DB | Sinh dữ liệu minh họa |
| Scenario | Random Walk hoặc scenario time series tương đương | Tạo chuỗi giá trị theo thời gian |
| Dashboard | Service Health – Lab | Tập hợp panels |
| Panel 1 | Time series | Quan sát xu hướng |
| Panel 2 | Stat | Hiển thị giá trị rút gọn |
| Time range | Last 15 minutes | Quan sát dữ liệu gần đây |
| Refresh | Off lúc đầu | Tránh nhầm auto-refresh với việc lưu |
| Folder | Training / Lab (nếu có) | Tổ chức dashboard |

### 2.1. Vì sao dùng dữ liệu mẫu?

- Không cần kết nối Prometheus/Loki/Tempo đang chạy thật.
- Không cần token hay credential production.
- Có thể lặp lại bài tập và tạo lỗi có kiểm soát.
- Tách kỹ năng Grafana UI khỏi việc cài đặt backend telemetry.
- Cho phép tập trung vào panel, field, time range và thao tác lưu.

### 2.2. Dữ liệu mẫu không phải dữ liệu vận hành

Random Walk là dữ liệu giả lập. Giá trị thay đổi không đại diện latency, traffic hay error rate thật. Không dùng dashboard lab để đưa ra quyết định production hoặc đánh giá SLO.

### 2.3. Quyền tối thiểu cần có

Người học cần quyền đăng nhập và xem Grafana, tạo hoặc chỉnh datasource trong lab nếu datasource chưa có, tạo dashboard và lưu vào folder được phép, query datasource TestData DB. Nếu không có quyền tạo datasource, dùng datasource TestData đã được giảng viên provision. Không yêu cầu cấp quyền admin production chỉ để hoàn thành lab.

## 3. Kiến trúc thao tác

~~~mermaid
flowchart TD
    U["Người học / Grafana UI"] --> DS["TestData DB datasource"]
    DS --> Q["Scenario: Random Walk"]
    Q --> F["Query result / data frame"]
    F --> P1["Panel 1: Time series"]
    F --> P2["Panel 2: Stat"]
    P1 --> D["Dashboard Service Health – Lab"]
    P2 --> D
    D --> S["Save dashboard"]
    S --> R["Reload / reopen"]
    R --> V["Verify saved panels"]
~~~

Mỗi bước có bằng chứng riêng:
- Datasource: có thể chọn được và query chạy.
- Panel: có data frame và visualization hợp lệ.
- Dashboard: có title/folder và trạng thái đã lưu.
- Reload: panel vẫn còn sau khi rời khỏi trang.

## 4. Chuẩn bị trước khi tạo dashboard

1. Mở Grafana bằng URL của môi trường lab.
2. Đăng nhập bằng tài khoản được cấp.
3. Xác nhận organization/instance đúng.
4. Kiểm tra bạn đang ở môi trường lab, không phải production.
5. Xác định folder được phép lưu dashboard.
6. Mở một tab riêng để ghi lại tên dashboard và folder dự kiến.
7. Không dán credential, token hoặc dữ liệu cá nhân vào panel.

### 4.1. Kiểm tra folder

Trong menu **Dashboards**, xem các folders hiện có. Nếu có folder **Training** hoặc **Lab**, chọn folder được giảng viên chỉ định. Nếu chưa có folder và bạn có quyền tạo, có thể tạo folder **Training** theo quy trình của lab.

### 4.2. Nếu không có quyền Save

Nếu UI chỉ cho xem dashboard hoặc nút Save bị vô hiệu hóa:
- Kiểm tra bạn có đúng account không.
- Kiểm tra quyền folder.
- Hỏi owner/giảng viên về folder lab.
- Không tìm cách ghi vào folder production hoặc đổi role ngoài quy trình.

## 5. Bước 1 — Tìm datasource TestData DB

Grafana thường cung cấp plugin datasource **TestData DB** để sinh dữ liệu giả lập phục vụ thử nghiệm. Tùy phiên bản và cách cài đặt, datasource có thể đã xuất hiện trong danh sách hoặc cần được quản trị viên cài/enable.

### 5.1. Tìm datasource đã có

1. Mở **Connections → Data sources** (hoặc mục Data sources tương ứng).
2. Tìm datasource có tên **TestData DB**, **TestData** hoặc tên lab do giảng viên đặt.
3. Mở datasource và xác nhận plugin type là TestData.
4. Nếu datasource đã được cấu hình sẵn, ghi lại tên hiển thị và UID nếu UI cho xem.
5. Không sửa endpoint/credential của datasource được quản trị viên provision nếu không có yêu cầu.

### 5.2. Thêm datasource mới nếu được phép

1. Chọn **Add new data source**.
2. Tìm **TestData DB** trong danh sách plugin.
3. Chọn plugin TestData DB.
4. Đặt tên dễ nhận biết, ví dụ **TestData – Grafana Lab**.
5. Nếu form không yêu cầu endpoint hay credential, giữ cấu hình mặc định.
6. Chọn **Save & test** nếu nút này có trong phiên bản đang dùng.
7. Xác nhận Grafana báo datasource được cấu hình hoặc health check thành công.

Không cài plugin từ nguồn không được phê duyệt. Nếu TestData DB không xuất hiện, yêu cầu administrator enable plugin hoặc cung cấp datasource lab sẵn có.

### 5.3. Ghi nhớ về UID

Tên hiển thị giúp người dùng chọn datasource. UID là định danh Grafana dùng trong các tham chiếu dashboard. Không tự đặt UID theo tên nếu datasource đã tồn tại; khi dashboard được lưu, Grafana sẽ lưu reference tương ứng.

## 6. Bước 2 — Tạo dashboard mới

Có hai đường đi UI phổ biến:
- **Dashboards → New → New dashboard**.
- **Create (+) → Dashboard → Add visualization**.

Chọn **New dashboard** để bắt đầu từ trang trống.

### 6.1. Đặt tên dashboard

Ở bước đầu, Grafana có thể hiển thị dashboard trống với nút **Add visualization** hoặc **Add a new panel**. Chưa cần lưu ngay nếu chưa có nội dung; bạn có thể thêm panel trước rồi lưu dashboard lần đầu.

Tên dự kiến:

~~~text
Service Health – Lab
~~~

### 6.2. Không nhầm dashboard với panel

- **Dashboard** là tài nguyên chứa nhiều panels, variables, time settings và links.
- **Panel** là một ô hiển thị query và visualization.
- **Visualization** là cách biểu diễn data frame: Time series, Stat, Table, Gauge, Logs…

Tạo panel chưa đồng nghĩa dashboard đã được lưu.

## 7. Bước 3 — Thêm panel đầu tiên

1. Chọn **Add visualization**.
2. Grafana yêu cầu chọn datasource.
3. Chọn **TestData – Grafana Lab** hoặc datasource TestData có sẵn.
4. Chờ panel editor mở.
5. Xác nhận datasource đang chọn ở query editor.
6. Nếu query editor yêu cầu chọn scenario, tiếp tục bước kế tiếp.

Nếu danh sách không có TestData, quay lại bước 1 và kiểm tra plugin/datasource. Không chọn Prometheus chỉ vì tên quen thuộc khi lab chưa provision Prometheus.

## 8. Bước 4 — Chọn scenario Random Walk

TestData DB cung cấp các scenario dữ liệu mẫu. Một scenario time series thường dùng là **Random Walk**. Tên hoặc cách hiển thị scenario có thể khác giữa phiên bản plugin.

1. Trong Query editor, chọn scenario **Random Walk**.
2. Giữ các giá trị mặc định ban đầu.
3. Chọn query/run nếu UI yêu cầu.
4. Quan sát phần preview hoặc biểu đồ.
5. Xác nhận kết quả có điểm theo thời gian.
6. Nếu scenario có lựa chọn số series, bắt đầu với số nhỏ để panel dễ đọc.

### 8.1. Random Walk biểu diễn điều gì?

Random Walk tạo chuỗi số liệu giả lập thay đổi theo thời gian. Nó giúp thực hành trục thời gian, trục giá trị, legend, tooltip, time range và cách panel xử lý nhiều series. Nó không mô phỏng chính xác phân phối traffic hoặc latency production.

### 8.2. Nếu scenario không hiện đúng tên

Plugin có thể đổi tên scenario hoặc danh sách scenario theo phiên bản. Chọn scenario có mô tả tạo time series giả lập. Nếu không có scenario phù hợp, dùng datasource TestData đã provision hoặc hỏi giảng viên; không thay bằng một backend production chưa được cấp quyền.

### 8.3. Kiểm tra dữ liệu trước khi chỉnh panel

- Query không có error.
- Có ít nhất một series.
- Có trường thời gian.
- Có trường số.
- Khoảng thời gian đang chọn chứa dữ liệu.

Nếu query không có kết quả, kiểm tra scenario trước khi chỉnh visualization.

## 9. Bước 5 — Chọn Time series visualization

Trong phần visualization của panel:
1. Chọn **Time series**.
2. Quan sát đường dữ liệu.
3. Đặt title là **Sample signal over time**.
4. Đặt description là **Synthetic TestData DB Random Walk for Grafana practice**.
5. Giữ unit phù hợp với dữ liệu giả lập; nếu không có đơn vị nghiệp vụ, chọn None/short.
6. Để decimals mặc định trong lần đầu.
7. Bật legend nếu có nhiều series.
8. Đặt legend placement phù hợp với kích thước panel.
9. Kiểm tra tooltip khi di chuột trên đường biểu diễn.
10. Kiểm tra trục thời gian và trục giá trị.

### 9.1. Đọc biểu đồ

| Thành phần | Ý nghĩa |
|---|---|
| Trục X | Timestamp của samples |
| Trục Y | Giá trị số của series |
| Đường | Chuỗi giá trị theo thời gian |
| Legend | Tên series |
| Tooltip | Giá trị tại timestamp được chọn |
| Time picker | Cửa sổ thời gian dashboard truy vấn |

### 9.2. Chọn unit đúng

Random Walk không có đơn vị nghiệp vụ như milliseconds hoặc requests/second. Đừng gắn unit latency/throughput chỉ để biểu đồ trông giống dashboard thật. Unit phải theo ý nghĩa dữ liệu.

### 9.3. Thresholds

Ở panel đầu tiên, chưa cần thêm threshold nếu dữ liệu giả lập không có contract ngưỡng. Threshold tùy ý có thể làm màu xanh/đỏ nhưng không chứng minh tình trạng hệ thống.

## 10. Bước 6 — Kiểm tra query và data frame

Trước khi lưu, xác minh dữ liệu.

### 10.1. Query inspector

Mở **Inspect → Query** hoặc **Query inspector**:
- Xác nhận datasource là TestData.
- Xem query/scenario đã chọn.
- Kiểm tra request không báo lỗi.
- Kiểm tra duration và response nếu UI cung cấp.
- Xem data frame hoặc thông tin kết quả.

### 10.2. Inspect Data

Mở **Inspect → Data**:
- Có field thời gian không?
- Có field số không?
- Có series/labels nào?
- Giá trị có thay đổi theo timestamp không?
- Có null hoặc empty frame bất thường không?

### 10.3. Vì sao kiểm tra cả query và data?

Một panel có thể hiển thị một đường mặc định nhưng không đúng datasource bạn nghĩ. Query inspector xác minh request; Inspect Data xác minh output. Đây là cách tránh đánh giá chỉ bằng hình dạng biểu đồ.

## 11. Bước 7 — Tạo panel Stat thứ hai

Panel Stat giúp tóm tắt một giá trị từ cùng chuỗi dữ liệu. Ta dùng nó để thực hành giảm dữ liệu.

1. Quay lại dashboard.
2. Chọn **Add → Visualization**.
3. Chọn lại datasource TestData.
4. Chọn cùng scenario Random Walk (hoặc clone panel đầu tiên rồi đổi visualization).
5. Chọn visualization **Stat**.
6. Đặt title **Latest sample value**.
7. Trong Value options, chọn phép tính **Last** hoặc **Last not null** nếu phù hợp với phiên bản.
8. Chọn unit None/short.
9. Kiểm tra giá trị được hiển thị.

### 11.1. Last và Last not null

- **Last** lấy giá trị cuối theo frame.
- **Last not null** bỏ qua giá trị null ở cuối nếu có.

Tên calculation có thể khác theo phiên bản. Xác minh trong UI và không dùng phép Reduce nếu query đã trả một giá trị đơn.

### 11.2. Reduce ở visualization và Transformation

Stat có thể reduce nhiều samples thành một giá trị trong **Value options**. Transformation **Reduce** là bước biến đổi data frame trước visualization. Hai khái niệm liên quan nhưng không phải lúc nào cũng là cùng một thao tác hoặc cùng output shape.

### 11.3. Khi nào Stat phù hợp?

Stat phù hợp với một giá trị tóm tắt như giá trị mới nhất, tổng request trong cửa sổ, error ratio hiện tại hoặc số service đang healthy. Trong lab này, con số chỉ là Random Walk; không đặt nhãn “Healthy services” cho dữ liệu không mang ý nghĩa đó.

## 12. Bước 8 — Sắp xếp layout

1. Trở lại dashboard.
2. Kéo panel Time series lên hàng đầu.
3. Đặt Stat ở cạnh hoặc bên dưới.
4. Điều chỉnh chiều rộng/chiều cao bằng handle của panel.
5. Đặt Time series rộng hơn Stat nếu cần xem xu hướng.
6. Giữ tiêu đề ngắn và mô tả đủ ngữ cảnh.
7. Kiểm tra dashboard ở chiều rộng trình duyệt thường dùng.

| Panel | Kích thước gợi ý | Vai trò |
|---|---|---|
| Sample signal over time | Rộng | Quan sát xu hướng |
| Latest sample value | Hẹp | Tóm tắt giá trị cuối |

Kích thước thực tế tùy màn hình và số panels; không có grid width bắt buộc cho mọi dashboard. Hai panels là đủ cho bài đầu tiên; mỗi panel nên trả lời một câu hỏi cụ thể.

## 13. Bước 9 — Đặt time range và refresh

Ở time picker trên dashboard:
1. Chọn **Last 15 minutes**.
2. Xác nhận hai panels dùng cùng dashboard time range.
3. Giữ auto-refresh **Off** trong bước kiểm tra lưu.
4. Nếu cần quan sát cập nhật liên tục, có thể chọn 30s hoặc 1m sau khi hiểu chi phí và dữ liệu mới.
5. Không đặt refresh 1s chỉ để thấy đường Random Walk chuyển động.

Time range quyết định cửa sổ dữ liệu được truy vấn. Nó không thay đổi datasource hoặc lưu dashboard. Refresh chạy lại query; Save dashboard lưu cấu hình dashboard/panels. Dữ liệu mẫu có thể được sinh lại khi query, nhưng điều đó không có nghĩa dashboard được lưu.

## 14. Bước 10 — Lưu dashboard lần đầu

Đây là bước quan trọng nhất của bài.

1. Chọn **Save dashboard** (biểu tượng Save hoặc Ctrl/Cmd+S tùy UI).
2. Trong hộp thoại Save, nhập title **Service Health – Lab** nếu chưa đặt.
3. Chọn folder **Training** hoặc folder lab được chỉ định.
4. Xem message/description nếu form có.
5. Không thay UID bằng tay nếu không có yêu cầu.
6. Chọn **Save**.
7. Nếu Grafana hỏi xác nhận overwrite, dừng lại và kiểm tra dashboard UID/folder; chỉ xác nhận nếu bạn đang cập nhật đúng dashboard của lab.
8. Chờ thông báo lưu thành công.
9. Ghi URL dashboard sau khi lưu.

### 14.1. UID và title

- Title là tên hiển thị.
- UID là định danh dashboard trong URL/API.
- Grafana thường tạo UID khi dashboard được lưu lần đầu.
- UID ổn định giúp cập nhật đúng dashboard bằng provisioning/API.

Không coi title là khóa duy nhất và không dùng UID của dashboard khác.

### 14.2. Folder và quyền

Dashboard có thể lưu thành công trong folder bạn có quyền, nhưng người khác chưa chắc có quyền xem folder đó. Bài lab cần xác minh folder access ở bước kiểm tra cuối.

## 15. Bước 11 — Mở lại để chứng minh dashboard đã lưu

Không dừng ngay sau thông báo Save.

1. Sao chép URL dashboard.
2. Quay về Dashboards/folder đã chọn.
3. Mở **Service Health – Lab** từ danh sách.
4. Xác nhận Time series và Stat vẫn xuất hiện.
5. Mở lại từng panel và kiểm tra datasource/scenario.
6. Chọn Inspect Data để xác nhận query còn chạy.
7. Reload trình duyệt một lần.
8. Xác nhận title, folder và layout không bị mất.
9. Kiểm tra time range mặc định hoặc range đang lưu theo cấu hình.
10. Nếu có quyền Viewer test, mở bằng role đó để xác nhận quyền xem.

**Đạt yêu cầu lưu** khi dashboard có thể mở lại từ danh sách và cấu hình panel vẫn còn. Chỉ thấy biểu đồ trước khi rời trang chưa đủ.

## 16. Bước 12 — Phân biệt thay đổi đã lưu và thay đổi chưa lưu

Sau khi mở lại:
- Chỉnh title của một panel nhưng chưa Save.
- Quan sát UI có dấu hiệu thay đổi chưa lưu hoặc prompt Save.
- Reload trang nếu muốn kiểm tra bản đã lưu; thao tác này có thể bỏ thay đổi chưa lưu.
- Mở lại dashboard và xác nhận title trở về phiên bản đã lưu.
- Thử thay đổi một thuộc tính trong lab, Save, reload và xác nhận nó được giữ.

Không thử trên dashboard production hoặc dashboard người khác đang sở hữu.

## 17. Bước 13 — Dùng Explore để kiểm tra cùng datasource

1. Mở **Explore**.
2. Chọn TestData datasource.
3. Chọn scenario Random Walk.
4. Chạy query và xác nhận có dữ liệu.
5. So sánh time range với dashboard.
6. Trở lại dashboard và mở panel Query inspector.
7. So sánh datasource/scenario/query options.

Explore là nơi điều tra query độc lập; dashboard là nơi kết hợp query, variables, transformations, visualization và layout.

## 18. Bước 14 — Tạo variable khi chuyển sang dữ liệu Prometheus

TestData Random Walk không nhất thiết có label service/environment để lọc. Không tạo variable giả chỉ để làm dropdown. Khi chuyển sang Prometheus có label phù hợp, hãy tạo variable thực sự dùng trong query.

### 18.1. Điều kiện

Datasource Prometheus đã được provision trong lab và có metric/label:
- Metric `up`.
- Label `service`.
- Giá trị ví dụ `checkout`, `payment`.

### 18.2. Tạo query variable

1. Mở dashboard settings.
2. Chọn **Variables**.
3. Chọn **Add variable**.
4. Name: `service`.
5. Type: **Query**.
6. Data source: Prometheus lab.
7. Query: `label_values(up, service)`.
8. Refresh: On dashboard load (hoặc option phù hợp).
9. Chọn Preview values.
10. Lưu variable.

### 18.3. Dùng variable trong PromQL

~~~promql
sum by (service) (
  rate(http_requests_total{service="$service"}[$__rate_interval])
)
~~~

Nếu cho phép multi-value, cân nhắc regex matcher:

~~~promql
sum by (service) (
  rate(http_requests_total{service=~"$service"}[$__rate_interval])
)
~~~

Kiểm tra query đã nội suy bằng Query inspector. Cú pháp variable query có thể thay đổi theo datasource/plugin/version; xác nhận trong Prometheus variable editor của instance.

### 18.4. Variable không phải security boundary

Dropdown service chỉ giúp lọc query ở UI. Backend phải thực thi tenant/access policy. Không dùng variable để cho người dùng chọn tenant mà họ không có quyền.

## 19. Bước 15 — Thử một transformation có kiểm soát

Transformation dùng khi query trả dữ liệu cần đổi cấu trúc trước visualization.

### 19.1. Bài tập với Reduce

1. Clone panel Time series trong lab.
2. Mở tab Transformations.
3. Chọn **Reduce** nếu có trong phiên bản.
4. Chọn mode phù hợp, ví dụ reduce series thành một hàng.
5. Chọn calculation Last hoặc Mean.
6. Quan sát data frame đầu ra.
7. Đổi visualization sang Table hoặc Stat.
8. So sánh với panel Stat dùng Value options.
9. Xóa/khôi phục transformation nếu không còn cần.

### 19.2. Bài tập Organize fields

Với một query Table có nhiều fields:
- Đổi tên field rõ nghĩa.
- Ẩn field không cần trình bày.
- Sắp xếp thứ tự cột.
- Kiểm tra transformation không loại nhầm field được visualization sử dụng.

### 19.3. Kiểm tra trước và sau transform

Mở Inspect Data nếu hỗ trợ để so sánh fields/rows. Transformation thay đổi dữ liệu trình bày trong panel; nó không sửa dữ liệu gốc trong Prometheus/Loki/Tempo và không phải cơ chế phân quyền.

## 20. Bước 16 — Mở rộng dashboard sang logs và traces

Khi đã hiểu cách tạo panel và lưu dashboard, có thể thêm các nguồn telemetry thật trong lab.

### 20.1. Loki Logs panel

Điều kiện: Loki datasource đã được cấp và có labels mẫu. Thêm panel, chọn Loki và query ví dụ:

~~~logql
{service="checkout", env="dev"} |= "error"
~~~

Chọn Logs visualization hoặc Table phù hợp với query result. Kiểm tra label selector, time range, tenant, permission, event time và ingestion delay. Raw logs không được chứa dữ liệu nhạy cảm.

### 20.2. Tempo Trace panel / Explore link

Điều kiện: Tempo datasource và trace mẫu đã có. Query ví dụ:

~~~traceql
{
  resource.service.name = "checkout"
}
~~~

Tùy plugin/version, dùng TraceQL editor, search UI hoặc trace ID lookup. Kiểm tra service attributes, sampling, retention và tenant. Không coi không tìm thấy trace là bằng chứng datasource hỏng.

### 20.3. Prometheus Metrics panel

Khi có Prometheus datasource và metric lab:

~~~promql
sum by (service) (
  rate(http_requests_total{env="dev"}[$__rate_interval])
)
~~~

Kiểm tra metric name, labels, scrape interval và rate window. Đặt panel title có unit đúng như Requests/sec nếu query thật sự trả rate theo giây.

### 20.4. Một dashboard có nhiều datasource

Dashboard có thể chứa panel Prometheus metrics, panel Loki logs, panel Tempo traces và Stat tổng hợp từ một query metrics. Mỗi panel/target cần datasource đúng. Thành công ở Prometheus không chứng minh Loki/Tempo đang hoạt động.

## 21. Bước 17 — Liên kết metrics, logs và traces

Sau khi có dữ liệu thật trong lab, thử điều tra một service:

1. Chọn panel metrics có service label.
2. Nhận diện khoảng thời gian error/latency tăng.
3. Mở Loki panel/Explore cùng service và time range.
4. Tìm log error tương ứng.
5. Lấy trace ID từ log hoặc exemplar nếu pipeline hỗ trợ.
6. Mở trace trong Tempo.
7. Xác nhận service, time range và trace ID trùng sự kiện.
8. Ghi nhận nếu derived fields, trace-to-logs hoặc data links chưa được cấu hình.

Liên kết tín hiệu phụ thuộc cấu hình datasource và instrumentation. Không phải dashboard JSON nào cũng tự tạo đầy đủ correlation.

## 22. Bước 18 — Thêm mô tả và ngữ cảnh vận hành

Một panel dễ hiểu cần title mô tả đại lượng, description nêu nguồn dữ liệu và ý nghĩa, unit đúng, legend rõ, time range phù hợp, threshold có căn cứ và link/Explore path nếu có ích.

Ví dụ description tốt: **Synthetic random-walk signal from TestData DB; used only to verify panel rendering and dashboard save.**

Mô tả không nên nói “checkout healthy” khi panel chỉ dùng dữ liệu giả lập.

## 23. Bước 19 — Lưu lần cuối và xác minh

Sau khi thêm panels/variables/transforms:
1. Chọn Save dashboard.
2. Đọc phần thay đổi hoặc message nếu Grafana hiển thị.
3. Xác nhận folder và title.
4. Lưu.
5. Mở lại dashboard.
6. Kiểm tra mọi panel.
7. Kiểm tra variable options nếu đã thêm.
8. Kiểm tra Query inspector và Inspect Data.
9. Kiểm tra quyền Viewer nếu lab yêu cầu.
10. Ghi dashboard UID/URL để nộp bài.

Không lưu secrets, access tokens hoặc raw production payload vào dashboard description hay JSON.

## 24. Bước 20 — Đọc dashboard JSON sau khi lưu (tùy chọn)

Nếu có quyền xem JSON model:
1. Mở Dashboard settings/JSON Model theo phiên bản.
2. Tìm root uid, title, panels nếu là Classic model.
3. Trong panel, xem type, title, datasource và targets.
4. Xác nhận datasource reference thuộc TestData.
5. Tìm panel ID và grid position.
6. Không chỉnh JSON nếu mục tiêu chỉ là quan sát.

Ví dụ fragment minh họa, **không phải file import hoàn chỉnh**:

~~~json
{
  "uid": "service-health-lab",
  "title": "Service Health – Lab",
  "panels": [
    {
      "id": 1,
      "type": "timeseries",
      "title": "Sample signal over time",
      "datasource": {
        "type": "grafana-testdata-datasource",
        "uid": "testdata-lab-uid"
      }
    }
  ]
}
~~~

UID trong ví dụ là placeholder minh họa. Grafana sẽ dùng UID thật của datasource trong instance. Dashboard model có thể khác giữa Classic, V1 Resource và V2 Resource.

### 24.1. Vì sao xem JSON hữu ích?

Nó giúp người học thấy dashboard có identity; panel có type và ID; datasource được tham chiếu; panel title/layout/query được lưu thành cấu hình; dashboard JSON không nhúng toàn bộ metrics/logs/traces của backend.

## 25. Bước 21 — Export hoặc provisioning (mở rộng)

Đối với dashboard-as-code, sau khi lab lưu thành công, có thể export dashboard JSON theo workflow Grafana version, đưa file vào repository được quản lý, review datasource UID và folder mapping, provision dashboard từ file qua provider config, và provision datasource riêng với UID ổn định.

Đây là bước mở rộng, không bắt buộc để hoàn thành mục tiêu “panel đã lưu” trong UI. Không commit datasource credentials hoặc secrets vào repository.

## 26. Troubleshooting khi thực hành

| Triệu chứng | Nguyên nhân khả dĩ | Cách kiểm tra |
|---|---|---|
| Không thấy TestData DB | Plugin chưa có hoặc bị disable | Kiểm tra datasource list, hỏi admin lab |
| Không tạo được datasource | Thiếu quyền | Dùng datasource lab đã provision |
| Save & test failed | Plugin/config/instance issue | Đọc error; không đổi backend production |
| Query editor không hiện scenario | Chọn sai datasource hoặc plugin version | Xác nhận datasource type |
| Random Walk không trả data | Scenario/time range/query chưa chạy | Chọn scenario, run query, xem inspector |
| Panel trắng | Query error hoặc data frame không phù hợp | Inspect Query và Inspect Data |
| Stat hiện nhiều giá trị | Chưa chọn Reduce calculation | Chọn Last/Last not null hoặc Reduce |
| Stat luôn là 0 | Field/aggregation không phù hợp | Xem raw values và calculation |
| Time series trống | Thiếu time/numeric field hoặc range | Inspect Data và time picker |
| Unit hiển thị vô lý | Chọn unit nghiệp vụ cho data giả | Đặt None/short hoặc unit đúng |
| Panel mất sau reload | Dashboard chưa được Save | Lưu lại và mở từ folder |
| Save báo overwrite | Trùng dashboard UID | Xác minh đúng tài nguyên trước khi xác nhận |
| Không thấy dashboard trong folder | Lưu nhầm folder hoặc thiếu quyền | Kiểm tra folder và URL |
| Viewer không mở được | Folder/dashboard permission | Kiểm tra quyền với owner |
| Variable trống | Datasource/query/label không đúng | Preview values và Query inspector |
| Loki panel No data | Sai labels/time/tenant hoặc chưa ingest | Dùng Explore với selector tối thiểu |
| Tempo link không mở | UID/trace ID/tenant/link config sai | Kiểm tra Tempo Explore |
| Transformation làm mất field | Filter/join/organize sai | Inspect Data trước/sau |
| Thay đổi không tồn tại sau reopen | Chưa lưu hoặc provisioning ghi đè | Xác định source of truth |

### 26.1. Thứ tự xử lý khi panel trống

1. Xác nhận datasource đã chọn.
2. Xác nhận scenario/query.
3. Chạy query trong editor.
4. Mở Query inspector.
5. Xem data frame bằng Inspect Data.
6. Xác nhận time range.
7. Kiểm tra visualization và transformations.
8. Chỉ sau đó mới kiểm tra quyền/plugin sâu hơn.

## 27. Bài nộp và tiêu chí đánh giá

Người học nộp dashboard URL hoặc UID, ảnh chụp dashboard có ít nhất hai panels, tên datasource dùng trong lab, time range mặc định, mô tả cách đã lưu và mở lại, kết quả Inspect Data hoặc Query inspector đã loại bỏ thông tin nhạy cảm, và một lỗi gặp phải cùng cách xác định lớp nguyên nhân.

| Tiêu chí | Điểm |
|---|---:|
| Chọn đúng TestData datasource và query chạy | 15 |
| Panel Time series có title/field/time range đúng | 15 |
| Panel Stat dùng calculation phù hợp | 15 |
| Dashboard có layout rõ và tên/folder đúng | 10 |
| Save và reopen thành công | 20 |
| Dùng inspector xác minh data/query | 10 |
| Giải thích được khác biệt dữ liệu mẫu và telemetry thật | 5 |
| Nêu được cách mở rộng variables/Prometheus/Loki/Tempo | 10 |
| **Tổng** | **100** |

### 27.1. Mức đạt

- **90–100:** Dashboard được lưu, mở lại đúng, kiểm tra được query/data frame và giải thích rõ.
- **75–89:** Dashboard lưu được, có panels hợp lệ nhưng phần kiểm chứng hoặc giải thích còn thiếu.
- **60–74:** Có panel chạy nhưng chưa chứng minh được dashboard đã lưu bền vững.
- **Dưới 60:** Chưa hoàn thành luồng datasource → query → panel → save → reopen.

## 28. Thực hành mở rộng — Tạo dashboard service health từ ba tín hiệu

Sau khi hoàn thành TestData lab, người học có thể thực hiện phiên bản nâng cao trên môi trường telemetry lab được cấp:

1. Tạo panel Prometheus cho request rate hoặc error ratio.
2. Tạo panel Loki cho recent error logs.
3. Tạo panel Tempo để tìm trace theo service.
4. Tạo variable service từ label/attribute có thật.
5. Giữ cùng dashboard time range và xác nhận semantics timestamp.
6. Thêm link từ metric/log tới trace nếu có trace ID.
7. Kiểm tra quyền Viewer cho từng datasource.
8. Lưu dashboard và mở lại.
9. Ghi rõ mỗi panel dùng datasource UID nào.
10. Xác minh dữ liệu từng nguồn riêng, sau đó mới kiểm tra correlation.

Không dùng dữ liệu production nếu chưa được cấp quyền và không đưa log/trace có thông tin cá nhân vào ảnh chụp bài nộp.

## 29. Câu hỏi tự kiểm tra

**Câu 1.** Vì sao lab dùng TestData DB thay vì yêu cầu kết nối ngay Prometheus production?

**Câu 2.** Datasource khác dashboard và panel như thế nào?

**Câu 3.** Random Walk dùng để luyện tập điều gì?

**Câu 4.** Vì sao không nên gắn unit milliseconds cho Random Walk nếu không có contract?

**Câu 5.** Panel đã xuất hiện trên màn hình có nghĩa dashboard đã lưu chưa?

**Câu 6.** Save dashboard lần đầu cần xác nhận những gì?

**Câu 7.** Vì sao phải mở lại dashboard sau Save?

**Câu 8.** Query inspector và Inspect Data khác nhau ở điểm nào?

**Câu 9.** Khi nào Stat panel cần Last hoặc Last not null?

**Câu 10.** Reduce transformation khác Value options của Stat thế nào?

**Câu 11.** Vì sao time range không đồng nghĩa refresh interval?

**Câu 12.** Khi nào cần tạo query variable service?

**Câu 13.** Variable có thể thay thế backend authorization không?

**Câu 14.** Khi nào dùng transformation Organize fields?

**Câu 15.** Vì sao Hide field không bảo vệ dữ liệu nhạy cảm?

**Câu 16.** Vì sao một Prometheus panel chạy không chứng minh Loki và Tempo chạy?

**Câu 17.** Một Loki panel No data nên bắt đầu kiểm tra từ đâu?

**Câu 18.** Một Tempo trace không tìm thấy có thể do sampling hoặc retention không?

**Câu 19.** Dashboard JSON có chứa toàn bộ samples metrics không?

**Câu 20.** Những bằng chứng nào chứng minh bài lab đã hoàn thành?

### Gợi ý đáp án

1. TestData giúp học UI/query/panel/save mà không phụ thuộc backend production.
2. Datasource kết nối dữ liệu; panel chứa query và visualization; dashboard nhóm panels/settings.
3. Time series, legend, tooltip, time range và data frame.
4. Vì dữ liệu không mang ý nghĩa đơn vị milliseconds.
5. Chưa; cần Save và mở lại.
6. Title, folder, đúng dashboard, overwrite prompt và thông báo lưu.
7. Để xác nhận cấu hình tồn tại sau khi rời trang/reload.
8. Query inspector xem request/response; Inspect Data xem fields/rows/values.
9. Khi cần rút nhiều samples thành giá trị cuối.
10. Value options giảm dữ liệu cho Stat; Reduce transformation biến đổi frame trước visualization.
11. Time range là cửa sổ truy vấn; refresh là tần suất chạy lại query.
12. Khi datasource có label service thật và query variable có thể liệt kê chúng.
13. Không; backend phải thực thi quyền.
14. Khi cần đổi tên, ẩn hoặc sắp xếp field.
15. Dữ liệu gốc vẫn có thể có trong backend/response.
16. Mỗi nguồn có UID, endpoint, tenant, pipeline và quyền riêng.
17. Selector tối thiểu, time range, labels, tenant và ingestion.
18. Có; sampling có thể không giữ trace, retention có thể xóa.
19. Không; JSON chủ yếu lưu cấu hình query/visualization và references.
20. Dashboard URL/UID, hai panels, Save/reopen, inspector và tiêu chí đánh giá.

## 30. Checklist hoàn thành lab

- [ ] Đăng nhập đúng Grafana lab.
- [ ] Xác nhận folder và quyền lưu.
- [ ] Tìm hoặc tạo TestData DB datasource theo quyền.
- [ ] Chọn scenario time series Random Walk hoặc tương đương.
- [ ] Query trả kết quả và không có lỗi.
- [ ] Tạo panel Time series.
- [ ] Đặt title và description phản ánh dữ liệu giả lập.
- [ ] Chọn unit đúng hoặc None.
- [ ] Kiểm tra time field, numeric field và legend.
- [ ] Dùng Query inspector kiểm tra request/response.
- [ ] Dùng Inspect Data kiểm tra raw fields/values.
- [ ] Tạo panel Stat từ cùng nguồn.
- [ ] Chọn Last/Last not null phù hợp.
- [ ] Sắp xếp layout rõ ràng.
- [ ] Đặt time range mặc định.
- [ ] Không bật refresh quá nhanh khi không cần.
- [ ] Save dashboard vào đúng folder.
- [ ] Xác nhận title và UID/URL.
- [ ] Mở dashboard từ danh sách.
- [ ] Reload và xác nhận panels vẫn tồn tại.
- [ ] Kiểm tra quyền Viewer nếu được yêu cầu.
- [ ] Không dùng dữ liệu mẫu để tuyên bố service healthy.
- [ ] Chỉ thêm variables khi nguồn có labels/values thật.
- [ ] Kiểm tra transformations bằng Inspect Data.
- [ ] Phân biệt panel query và dashboard save.
- [ ] Ghi lại lỗi và cách khắc phục.
- [ ] Lưu bằng chứng đã loại bỏ secrets/PII.

## 31. Tài liệu tham khảo chính thức

1. **Grafana — Build dashboards:** https://grafana.com/docs/grafana/latest/visualizations/dashboards/build-dashboards/ — tạo dashboard và quản lý panels.
2. **Grafana — Add and edit panels:** https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/ — tạo visualization, cấu hình field và panel.
3. **Grafana — TestData data source:** https://grafana.com/docs/grafana/latest/datasources/testdata/ — dùng dữ liệu giả lập để thử dashboards.
4. **Grafana — Save dashboards:** https://grafana.com/docs/grafana/latest/visualizations/dashboards/build-dashboards/save-dashboard/ — lưu dashboard và quản lý thay đổi.
5. **Grafana — Explore:** https://grafana.com/docs/grafana/latest/visualizations/explore/ — chạy query độc lập và điều tra telemetry.
6. **Grafana — Panel inspector:** https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/panel-inspector/ — inspect query, stats và data.
7. **Grafana — Dashboard variables:** https://grafana.com/docs/grafana/latest/visualizations/dashboards/variables/ — tạo và sử dụng dashboard variables.
8. **Grafana — Transform data:** https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/query-transform-data/transform-data/ — biến đổi data frames.
9. **Grafana — Prometheus query editor:** https://grafana.com/docs/grafana/latest/datasources/prometheus/query-editor/ — truy vấn Prometheus từ panel.
10. **Grafana Loki — LogQL:** https://grafana.com/docs/loki/latest/query/ — truy vấn logs.
11. **Grafana Tempo — TraceQL:** https://grafana.com/docs/tempo/latest/traceql/ — truy vấn traces.

Tên menu, khả năng plugin và đường dẫn docs có thể thay đổi theo Grafana version/edition. Dùng UI và tài liệu tương ứng với instance đang học.

## 32. Ghi nhớ

**Một dashboard đầu tiên hoàn chỉnh phải đi qua toàn bộ vòng đời.** Chọn datasource, chạy query, xác minh data frame, cấu hình visualization, lưu dashboard, rồi mở lại. Chỉ nhìn thấy biểu đồ trong panel editor chưa chứng minh cấu hình đã được lưu.

**TestData DB giúp luyện quy trình an toàn và lặp lại được.** Random Walk là tín hiệu giả lập để thực hành Time series, Stat, time range, legend, Inspect Data và Save. Nó không đại diện sức khỏe của ứng dụng. Khi chuyển sang Prometheus, Loki và Tempo, phải kiểm tra riêng datasource UID, query language, labels/attributes, tenant, quyền và độ trễ của từng nguồn.

**Lưu dashboard là một thao tác có thể kiểm chứng.** Ghi title/folder/URL, mở lại từ danh sách, reload và kiểm tra panels. Sau đó mới mở rộng variables, transformations và liên kết tín hiệu. Một dashboard tốt không chỉ trông đúng ở lần tạo đầu: nó phải được lưu vào đúng nơi, có thể mở lại, và giúp người vận hành hiểu rõ nguồn dữ liệu cũng như giới hạn của những gì đang nhìn thấy.
