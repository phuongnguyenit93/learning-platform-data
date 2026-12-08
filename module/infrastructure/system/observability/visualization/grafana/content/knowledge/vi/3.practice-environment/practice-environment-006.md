# Tạo, lưu và mở lại dashboard tối thiểu

Trong Grafana, việc nhìn thấy một biểu đồ trên màn hình chỉnh sửa **chưa có nghĩa là dashboard đã được lưu**. Bài thực hành này xây dựng một dashboard nhỏ nhất có thể sử dụng: **một tên rõ ràng, một panel có truy vấn dữ liệu thật, khung thời gian hợp lý và một bản lưu có thể tìm lại, mở lại sau khi tải lại trang**.

Bài thuộc chương **Môi trường thực hành** của module **OBSERVABILITY_VISUALIZATION_GRAFANA**. Trong phạm vi module, Grafana dùng để truy vấn và trực quan hóa **metrics, logs và traces** từ **Prometheus, Loki, Tempo** hoặc các nguồn tương thích; về sau người học sẽ dùng Explore, panels, variables, transformations, liên kết tín hiệu, phân quyền và provisioning để điều tra sự cố. Ở bài này, chúng ta cố ý chỉ dùng **một panel metric từ Prometheus** để nắm vững vòng đời tạo → kiểm tra → lưu → tìm → mở lại trước khi xây dashboard phức tạp.

> **Kết quả cần đạt:** Sau khi thực hành, người học có thể chỉ ra một dashboard đã lưu trong Grafana, mở lại bằng đường dẫn hoặc từ danh sách Dashboards, và chứng minh rằng **tiêu đề, panel, truy vấn và cấu hình đã lưu** vẫn còn sau khi tải lại trang.

## 1. Mục tiêu và sản phẩm đầu ra

Sau bài học, người học có thể:

1. Phân biệt **data source**, **dashboard**, **panel** và **truy vấn** trong thao tác thực tế.
2. Tạo một dashboard mới, thêm panel **Time series** và chạy được truy vấn PromQL đơn giản.
3. Đặt tên panel, chọn khung thời gian, lưu dashboard vào folder mà mình có quyền ghi.
4. Tìm và mở lại dashboard đã lưu; phân biệt thay đổi tạm thời trên trình duyệt với cấu hình đã lưu.
5. Xử lý các lỗi thông dụng: thiếu quyền, không có data source, truy vấn không trả dữ liệu hoặc quên lưu dashboard.

**Sản phẩm đầu ra** là một dashboard tên ví dụ **Lab - Prometheus Targets**, chứa **một** panel tên **Số target scrape thành công**, với truy vấn **sum(up)**. Tên và số liệu hiển thị có thể khác ở môi trường thực tế; cấu trúc thực hành vẫn giữ nguyên.

### Dashboard, panel và data source khác nhau thế nào?

| Thành phần | Chức năng | Ví dụ trong bài |
|---|---|---|
| **Data source** | Kết nối Grafana tới nơi lưu và truy vấn dữ liệu | Prometheus đã được cấu hình |
| **Query** | Câu lệnh lấy dữ liệu từ data source | PromQL: **sum(up)** |
| **Panel** | Thành phần trực quan hóa kết quả truy vấn | Time series: “Số target scrape thành công” |
| **Dashboard** | Trang chứa một hoặc nhiều panel, bộ lọc và thiết lập | “Lab - Prometheus Targets” |
| **Folder** | Nơi tổ chức và phân quyền dashboard | Folder thực hành hoặc folder được cấp quyền |

Một panel có thể có nhiều truy vấn nhưng ở bài này chỉ cần **một truy vấn**. Một dashboard có thể có nhiều panel nhưng ta chỉ tạo **một panel** để dễ xác minh khi lưu.

## 2. Điều kiện trước khi bắt đầu

Cần có:

- Một Grafana instance truy cập được trên trình duyệt, chẳng hạn **http://localhost:3000** nếu phòng lab chạy Grafana ở máy của bạn; môi trường từ xa có thể dùng một URL khác.
- Tài khoản có quyền **tạo và lưu dashboard** trong ít nhất một folder. Một tài khoản chỉ có quyền xem có thể mở nhưng không lưu được dashboard.
- Một data source **Prometheus hoặc Prometheus-compatible** được Grafana cấu hình sẵn và có dữ liệu. Truy vấn mẫu sử dụng metric **up** do Prometheus sinh ra khi scrape các target.
- Trình duyệt hoạt động bình thường; nếu dùng nhiều tổ chức (organization), chọn đúng tổ chức được giao trước khi tạo dashboard.

Không cần cài thêm dashboard plugin, không cần cấu hình Loki/Tempo và không cần viết file provisioning để hoàn thành bài này. Các chức năng đó thuộc các bài nâng cao. Bài cũng không yêu cầu tạo alerts hoặc thay đổi quyền của hệ thống.

### 2.1. Kiểm tra nhanh quyền và nguồn dữ liệu

1. Đăng nhập vào Grafana.
2. Từ menu điều hướng, tìm **Connections → Data sources** hoặc mục **Data sources** tương đương trong phiên bản bạn dùng.
3. Xác nhận có data source **Prometheus** (hoặc nguồn tương thích) và người dùng có quyền truy vấn. Nếu nhìn thấy tên nhưng không truy vấn được, có thể thiếu quyền truy cập nguồn.
4. Nếu có nút **Explore**, chọn Prometheus và thử truy vấn **up** trong khoảng 15 phút hoặc 1 giờ gần nhất để biết có target nào đang được scrape hay không.

**Không có quyền xem Data sources?** Nếu đã có một data source Prometheus được chọn sẵn trong panel editor, bạn vẫn có thể kiểm tra bằng cách chạy truy vấn tại đó. Nếu cả panel lẫn Explore đều không truy vấn được, nhờ người quản trị phòng lab cấp nguồn phù hợp trước khi làm phần dữ liệu.

**Không thấy Prometheus?** Bài thực hành cần data source được chuẩn bị. Bạn có thể dùng nguồn tương thích hỗ trợ PromQL với metric **up**, hoặc chọn một metric đã biết trong nguồn được cấp rồi điều chỉnh tên truy vấn và panel. Không tự thêm URL/token giả hoặc suy đoán credentials.

### 2.2. Hiểu truy vấn dùng trong bài

~~~promql
sum(up)
~~~

- **up** là metric dạng gauge cho trạng thái lần scrape gần nhất của từng target do Prometheus quản lý; thông thường **1** là scrape thành công, **0** là scrape thất bại.
- **sum(up)** cộng giá trị hiện có của các chuỗi thời gian **up**, thường được hiểu là **số target đang scrape thành công tại từng thời điểm**.
- Nếu Prometheus có 4 target, trong đó 3 target scrape thành công và 1 target thất bại, **sum(up)** thường trả về **3** ở thời điểm đó.
- Nếu không có series **up** phù hợp trong khoảng truy vấn, kết quả có thể là **No data**. Điều đó không tương đương với số **0**. Một target đã biến mất khỏi danh sách scrape cũng có thể không còn được phản ánh trong phép cộng này.

Đây là **chỉ số minh họa kiểm tra đường dữ liệu Prometheus → Grafana**, không phải phép đo tình trạng sức khỏe toàn bộ ứng dụng và không phải định nghĩa SLI/SLO.

## 3. Sơ đồ luồng thực hành

~~~mermaid
flowchart LR
    A["Mở Grafana"] --> B["Tạo dashboard mới"]
    B --> C["Thêm Time series panel"]
    C --> D["Chọn Prometheus<br/>và truy vấn sum(up)"]
    D --> E["Đặt tên, kiểm tra kết quả"]
    E --> F["Apply / quay về dashboard"]
    F --> G["Save dashboard<br/>chọn tên và folder"]
    G --> H["Mở lại từ Dashboards<br/>hoặc đường dẫn"]
    H --> I{"Tiêu đề và panel<br/>còn nguyên?"}
    I -- "Có" --> J["Hoàn thành"]
    I -- "Không" --> K["Kiểm tra quyền, lưu và dữ liệu"]
    K --> G
~~~

Lưu ý có **hai mốc khác nhau**: thao tác **Apply** (hoặc hoàn tất chỉnh sửa panel) đưa thay đổi panel về màn hình dashboard; thao tác **Save dashboard** mới ghi cấu hình dashboard để có thể mở lại. Tên nút và vị trí có thể khác giữa các phiên bản Grafana.

## 4. Bước 1 — Tạo một dashboard mới

1. Mở Grafana và xác nhận đang ở đúng organization hoặc workspace.
2. Tìm mục **Dashboards** trong thanh điều hướng. Chọn **New → New dashboard**, hoặc nút **Create dashboard / + New dashboard** tương đương.
3. Quan sát một dashboard trống và nút **Add visualization** (hoặc **Add panel**). Đừng đóng màn hình khi chưa lưu: dashboard mới thường mới chỉ tồn tại trong phiên chỉnh sửa.
4. Chọn **Add visualization**. Khi được hỏi nguồn dữ liệu, chọn **Prometheus**.

**Quan sát:** Màn hình chỉnh sửa panel có vùng chọn data source, vùng truy vấn và vùng preview kết quả. Từ lúc này, người học đang chỉnh **panel đầu tiên** của dashboard, chưa tạo bản lưu dashboard có thể tra cứu độc lập.

**Tình huống khác giao diện:** Nếu menu không hiện đúng các tên ở trên, tìm đường dẫn theo chức năng tương đương: **tạo dashboard trống → thêm visualization → chọn data source**. Không cần tạo folder mới nếu bạn đã được cấp folder thực hành.

## 5. Bước 2 — Tạo panel metric đầu tiên

### 5.1. Viết và chạy truy vấn

Trong trình chỉnh sửa panel:

1. Kiểm tra data source hiển thị là **Prometheus** đã chọn.
2. Chuyển trình soạn truy vấn sang chế độ **Code** (nếu giao diện mặc định là Builder).
3. Nhập đúng truy vấn sau:

~~~promql
sum(up)
~~~

4. Chọn **Run queries**, **Refresh** hoặc thao tác chạy tương đương để xem preview.
5. Đặt khung thời gian ở góc giao diện thành **Last 1 hour** (1 giờ gần nhất). Khung 15 phút cũng có thể dùng khi có số liệu mới.
6. Kiểm tra preview hiển thị đường giá trị theo thời gian. Nếu truy vấn không có dữ liệu, hãy đọc mục khắc phục lỗi ở cuối bài trước khi tự đổi các tham số không liên quan.

### 5.2. Cấu hình trực quan hóa

Trong panel editor:

| Thuộc tính | Cấu hình gợi ý | Giải thích |
|---|---|---|
| **Visualization** | **Time series** | Dễ nhận ra thay đổi trong khoảng thời gian |
| **Title** | **Số target scrape thành công** | Mô tả đúng đại lượng đang hiển thị |
| **Unit** | **none / short** hoặc đơn vị đếm tương đương | Giá trị là số target, không phải phần trăm |
| **Query** | **sum(up)** | Một series giá trị đã tổng hợp |
| **Time range** | **Last 1 hour** | Có đủ mẫu gần đây để xem xu hướng |
| **Legend** | Tối giản, có thể ẩn nếu chỉ một series | Tránh nhiễu khi chỉ có một đường |
| **Thresholds** | Chưa cần đặt ngưỡng | Số target kỳ vọng phụ thuộc môi trường lab |

Ở panel này không nên dùng màu đỏ/xanh theo ngưỡng mặc định mà chưa biết **bao nhiêu target được kỳ vọng**. Giá trị 3 có thể bình thường khi có 3 target, nhưng cũng có thể thiếu target nếu kỳ vọng 4.

### 5.3. Đưa panel về dashboard

1. Chọn **Apply** hoặc hành động xác nhận tương đương trong panel editor.
2. Quay lại màn hình dashboard và xác nhận xuất hiện **một panel** với tên **Số target scrape thành công**.
3. Quan sát biểu đồ, khung thời gian và data source/query nếu mở lại chế độ chỉnh sửa.

**Kiểm tra tạm thời:** Nếu panel hiển thị chính xác nhưng chưa thực hiện bước **Save dashboard**, bạn mới chỉ xác minh **trạng thái trong phiên chỉnh sửa**. Tải lại trang ngay lúc này có thể làm mất cấu hình chưa lưu.

## 6. Bước 3 — Lưu dashboard

1. Trên màn hình dashboard, chọn **Save dashboard**, biểu tượng lưu hoặc **Save** (tùy phiên bản, có thể nằm góc trên bên phải).
2. Nếu Grafana yêu cầu **Dashboard title**, nhập **Lab - Prometheus Targets**.
3. Nếu được yêu cầu **Folder**, chọn folder thực hành mà tài khoản được phép lưu. Việc tạo folder mới chỉ cần làm khi bài lab yêu cầu và tài khoản có đủ quyền.
4. Nếu có **Description**, có thể nhập: **Dashboard thực hành tối thiểu dùng PromQL sum(up) để kiểm tra kết nối Prometheus.**
5. Nếu có hộp **Save changes** hoặc **Save dashboard** lần cuối, xác nhận lưu. Một số phiên bản yêu cầu hai thao tác: mở hộp thoại lưu và bấm xác nhận trong hộp thoại.
6. Chờ thao tác hoàn tất và kiểm tra có thông báo lưu thành công, URL dashboard được tạo, hoặc dashboard xuất hiện trong danh sách. Đừng coi việc đóng hộp thoại là bằng chứng đã lưu.

> **Cách hiểu đúng:** Bấm **Apply** ở panel giúp cập nhật nội dung đang chỉnh; bấm **Save** ở dashboard lưu cấu hình dashboard. Mỗi lần sửa panel, title, variable hoặc cấu hình dashboard về sau, cần lưu dashboard lại để thay đổi tồn tại bền vững.

### 6.1. Ghi lại đường dẫn

Sau khi đã lưu, sao chép URL dashboard từ thanh địa chỉ trình duyệt và ghi vào ghi chú cá nhân cho buổi thực hành. URL thông thường trỏ đến dashboard theo định danh và slug; đường dẫn cụ thể được Grafana tạo và có thể khác giữa các instance, không nên tự ghép tay.

Ví dụ **minh họa cấu trúc** (không phải URL thật):

~~~text
https://grafana.example.com/d/<dashboard-uid>/lab-prometheus-targets
~~~

Giá trị **<dashboard-uid>** trong ví dụ là phần giữ chỗ; URL thật phải lấy từ dashboard vừa lưu. Khi chia sẻ cho người khác, họ vẫn cần quyền truy cập Grafana, folder và data source tương ứng.

### 6.2. Một bản lưu thành công cần có gì?

Bản lưu tối thiểu phải có:

- Tên dashboard có thể tìm được trong danh sách.
- Folder hợp lệ.
- Ít nhất một panel với tiêu đề và cấu hình truy vấn.
- Mối liên kết đến data source (theo cấu hình môi trường).
- Một URL mở được dashboard đã lưu.

Không bắt buộc có dữ liệu tại **mọi thời điểm**. Dữ liệu được truy vấn lại khi mở dashboard; nội dung lưu là **cấu hình dashboard và panel**, không phải bản chụp cố định của biểu đồ.

## 7. Bước 4 — Mở lại và kiểm chứng bản lưu

Đây là bước phân biệt giữa người đã xem panel trên trình duyệt và người đã **hoàn thành vòng đời dashboard**.

### 7.1. Mở lại bằng danh sách Dashboards

1. Sau khi lưu, chuyển sang trang khác trong Grafana, chẳng hạn **Home** hoặc **Dashboards**.
2. Tại **Dashboards**, mở folder thực hành hoặc dùng **Search** để tìm **Lab - Prometheus Targets**.
3. Chọn dashboard đã tìm thấy.
4. Xác minh có đúng **một panel** tên **Số target scrape thành công** và không mất truy vấn **sum(up)**.

Nếu tên bị trùng với dashboard của bạn học khác, kiểm tra folder và URL/UID của dashboard vừa tạo.

### 7.2. Mở lại bằng đường dẫn đã lưu

1. Mở một tab mới hoặc dán URL dashboard đã sao chép.
2. Đăng nhập nếu Grafana yêu cầu.
3. Quan sát dashboard được tải từ server; tiêu đề, panel và cấu hình phải còn.
4. Tải lại trang (**Refresh trình duyệt**) một lần và xác minh nội dung vẫn tồn tại.

**Chú ý:** Bấm **Refresh** tại Grafana chủ yếu chạy lại truy vấn dữ liệu; tải lại trang trình duyệt kiểm chứng khả năng tải lại cấu hình đã lưu. Đây là hai thao tác khác nhau.

### 7.3. Kiểm tra ngay trong panel editor

Nếu có quyền chỉnh sửa:

1. Mở panel và chọn **Edit**.
2. Xem data source có đúng là Prometheus.
3. Xem truy vấn **sum(up)** còn nguyên, visualization vẫn là **Time series** và title vẫn đúng.
4. Thoát khỏi chế độ edit mà không thay đổi gì.

Nếu panel có tên đúng nhưng truy vấn thay đổi, hoặc mở lại mà panel biến mất, phần lưu cần được kiểm tra lại.

### 7.4. Phân biệt cấu hình lưu và trạng thái màn hình

| Thành phần | Điều cần hiểu khi mở lại |
|---|---|
| **Tên, panel, truy vấn, đơn vị, bố cục** | Có thể được lưu trong cấu hình dashboard |
| **Khung thời gian mặc định / refresh** | Có thể lưu theo dashboard nếu được đặt và lưu đúng thao tác |
| **Giá trị mới nhất trên biểu đồ** | Được truy vấn lại; có thể thay đổi theo thời gian |
| **Khung thời gian bạn đổi tạm trên giao diện** | Không phải lúc nào cũng là mặc định đã lưu |
| **Bộ lọc hoặc trạng thái qua query string trong URL** | Có thể ảnh hưởng trạng thái lúc mở mà không đổi cấu hình lưu |
| **Các sửa đổi chưa bấm Save** | Có thể bị mất khi tải lại trang hoặc thoát phiên |

Để kiểm tra khung thời gian mặc định, có thể mở dashboard từ danh sách thay vì dùng URL đã gắn tham số thời gian; khi cần kiểm chứng chính xác, xem thiết lập trong dashboard và thao tác lưu tương ứng.

## 8. Bước 5 — Thử sửa nhỏ rồi lưu lại

Bước này giúp người học nhận ra thao tác lưu **sau khi chỉnh sửa một dashboard đã tồn tại**.

1. Từ dashboard đã mở lại, vào chế độ **Edit** của panel.
2. Sửa tiêu đề từ **Số target scrape thành công** thành **Số target scrape thành công - Lab**.
3. Chọn **Apply** để quay về dashboard. Xem tiêu đề đã đổi trên trang.
4. Chọn **Save dashboard** một lần nữa và xác nhận.
5. Tải lại trang hoặc mở dashboard từ danh sách. Tiêu đề mới phải vẫn còn.

**Quan sát:** Nếu bỏ qua bước 4, có thể bạn vẫn thấy tiêu đề mới cho tới khi đổi trang, nhưng chưa bảo đảm người khác hoặc chính bạn thấy thay đổi đó ở lần mở kế tiếp.

Nếu Grafana hiển thị lịch sử phiên bản dashboard, bạn có thể quan sát có lần lưu mới. Giao diện/version history tùy cấu hình và không phải tiêu chí bắt buộc của bài này.

## 9. Kết quả mong đợi và bằng chứng hoàn thành

### 9.1. Tiêu chí đạt

| Hạng mục | Kết quả mong đợi | Cách tự xác minh |
|---|---|---|
| Truy cập Grafana | Đăng nhập và vào được giao diện dashboard | Mở Home/Dashboards |
| Data source | Chọn được Prometheus hoặc nguồn tương thích | Thấy tên nguồn trong panel editor |
| Truy vấn | **sum(up)** được chấp nhận và chạy | Preview không có lỗi cú pháp; dữ liệu xuất hiện nếu có target |
| Visualization | Một panel Time series có tên rõ ràng | Quan sát dashboard |
| Lưu | Dashboard có tên và nằm trong folder | Xuất hiện trong danh sách/tìm kiếm |
| Mở lại | Tiêu đề, panel và truy vấn được giữ | Mở lại từ Dashboards và tải lại trang |
| Chỉnh sửa & lưu lại | Tiêu đề mới không mất sau khi mở lại | Lặp lại bước 8 |

Nếu phòng lab chưa có dữ liệu **up**, vẫn cần khắc phục ở lớp data source/Prometheus để đạt mục tiêu “panel có dữ liệu thật”; việc thấy **No data** nhưng dashboard vẫn lưu được chỉ chứng tỏ **vòng đời lưu cấu hình** hoạt động.

### 9.2. Bằng chứng nên ghi cho buổi thực hành

- **Tên dashboard:** Lab - Prometheus Targets.
- **Folder/organization:** theo môi trường được cấp.
- **URL thật:** sao chép từ Grafana sau khi lưu.
- **Data source:** tên Prometheus thực tế đã chọn.
- **Truy vấn:** **sum(up)**.
- **Kết quả kiểm chứng:** có dữ liệu hay No data; nếu No data, đã xác định nguyên nhân chưa.
- **Mở lại:** đã kiểm tra sau khi tải lại trang; panel và tiêu đề còn hay không.

Không sao chép password, API key, session cookie hoặc thông tin bí mật vào báo cáo thực hành.

## 10. Khắc phục sự cố thường gặp

| Hiện tượng | Nguyên nhân có thể xảy ra | Cách kiểm tra và xử lý |
|---|---|---|
| Không thấy nút **New dashboard** / **Save** | Tài khoản chỉ có quyền xem hoặc bị giới hạn folder | Kiểm tra quyền trong tổ chức/folder; nhờ người quản trị cấp quyền tạo dashboard phù hợp |
| Không thấy Prometheus trong nguồn dữ liệu | Chưa cấu hình, sai organization hoặc không được cấp quyền | Kiểm tra data source đã được cấp cho lab; xác nhận đúng organization |
| Truy vấn báo lỗi | Sai tên metric, nhập nhầm ngôn ngữ, data source không hỗ trợ PromQL | Chọn đúng data source, chuyển Code nếu cần, thử **up** trước **sum(up)** |
| Panel hiển thị **No data** | Không có metric up, không có scrape target, thời gian ngoài phạm vi dữ liệu, nguồn không hoạt động | Thử **up** trong Explore, chỉnh Last 1 hour, kiểm tra trạng thái data source/target với quản trị lab |
| Panel hiển thị 0 | Target có thể đang scrape thất bại; không nhất thiết Grafana lỗi | So sánh giá trị **up** theo target, kiểm tra target status và thời điểm |
| Panel hiện biểu đồ nhưng sau tải lại bị mất | Chưa lưu dashboard hoặc chưa xác nhận hộp thoại Save | Quay về dashboard, thực hiện Save và xác minh trong danh sách |
| Không tìm thấy dashboard vừa lưu | Chọn nhầm folder/organization, bộ lọc tìm kiếm hoặc chưa lưu thành công | Kiểm tra URL thật, folder, Search và thông báo lưu |
| Dashboard mở được nhưng query báo thiếu data source | Data source bị xóa/đổi UID hoặc người xem thiếu quyền | Kiểm tra data source liên kết trong panel và quyền truy vấn |
| Mở lại thấy khung thời gian khác | Chỉ đổi thời gian tạm thời hoặc mở URL có tham số thời gian | Kiểm tra time picker, cài đặt mặc định được lưu và tham số trên URL |
| Dashboard không cho sửa | Quyền folder, dashboard được quản lý qua provisioning hoặc chính sách của lab | Chuyển sang dashboard thực hành được phép sửa; không sửa file provisioning ngoài phạm vi bài |
| Giá trị biểu đồ khác lúc vừa lưu | **sum(up)** là dữ liệu theo thời gian, được truy vấn lại khi mở | Kiểm tra timestamp và trạng thái target; đây thường là hành vi bình thường |

**Một phép kiểm tra nhanh khi gặp No data:**

~~~promql
up
~~~

Nếu **up** cũng không trả series thì chưa có căn cứ để coi **sum(up)** phải hiện số liệu. Nếu **up** có series nhưng **sum(up)** báo lỗi, kiểm tra chế độ truy vấn và việc nhập đúng biểu thức. Nếu nguồn trả 0, xem mỗi series **up** thay vì coi 0 là thiếu dữ liệu.

## 11. Bài tập mở rộng có kiểm soát

Chỉ làm các bài này sau khi bản tối thiểu đã được lưu và mở lại thành công.

### Bài tập A — Thay đổi khung thời gian

Đổi từ **Last 1 hour** sang **Last 6 hours**, quan sát biểu đồ và trả lời: thay đổi hiển thị do **dữ liệu được truy vấn trong khoảng lớn hơn** hay do truy vấn **sum(up)** đổi? Thử mở dashboard từ danh sách để xem thời gian mặc định có khác lựa chọn tạm thời không.

### Bài tập B — Quan sát theo từng target

Trong bản **thực hành riêng hoặc sau khi đã lưu bản gốc**, thử truy vấn:

~~~promql
up
~~~

So sánh số series và ý nghĩa với **sum(up)**:

- **up** giúp thấy từng target (nhãn **job**, **instance** nếu có).
- **sum(up)** gom thành một tổng, dễ xem ở mức khái quát nhưng che thông tin từng target.

Chỉ giữ thay đổi trong dashboard nếu bạn có ý định lưu; nếu không muốn ghi đè cấu hình tối thiểu, thoát mà không lưu.

### Bài tập C — Suy nghĩ về bước nâng cấp

Đề xuất **một** panel hoặc biến lọc cho từng nhu cầu: theo dõi trạng thái service từ Prometheus, xem lỗi gần đây từ Loki, hoặc xem trace chậm từ Tempo. Chưa cần tạo thêm panel ở bài này. Việc phân biệt metrics/logs/traces ở đây giúp chuẩn bị cho các bài Explore, variables, transformations và liên kết tín hiệu.

## 12. Câu hỏi tự kiểm tra

**Câu 1.** Bạn vừa thấy Time series hiển thị đúng nhưng chưa bấm Save dashboard. Có thể kết luận bài thực hành đã hoàn thành không?

**Câu 2.** Bạn bấm Apply sau khi sửa title panel. Sau đó tải lại trang và title cũ xuất hiện. Thao tác nào đã thiếu?

**Câu 3.** Truy vấn **sum(up)** hiện **No data**. Điều này có khẳng định tất cả target đang down không?

**Câu 4.** Bạn lưu dashboard vào folder A, sau đó tìm ở folder B không thấy. Nên làm gì trước khi tạo dashboard khác?

**Câu 5.** Vì sao một dashboard mở lại đúng cấu hình có thể hiển thị số target khác với lúc lưu?

### Đáp án gợi ý

1. **Chưa**. Cần lưu dashboard, chuyển trang, mở lại và xác minh cấu hình còn.
2. Cần **Save dashboard** và xác nhận lưu sau khi Apply.
3. **Không**. No data khác 0; cần kiểm tra có series **up**, khung thời gian và nguồn dữ liệu.
4. Kiểm tra folder, organization, Search và URL bản lưu đã tạo để tránh tạo bản trùng.
5. Dashboard lưu **cấu hình truy vấn**, còn kết quả là dữ liệu mới theo thời gian; trạng thái scrape và khoảng thời gian có thể thay đổi.

## 13. Checklist kết thúc buổi thực hành

- [ ] Tôi vào được Grafana và chọn đúng organization.
- [ ] Tôi đã chọn được data source Prometheus hợp lệ.
- [ ] Tôi đã tạo dashboard mới và thêm đúng một panel Time series.
- [ ] Tôi đã chạy truy vấn **sum(up)**; hiểu sự khác nhau giữa **0** và **No data**.
- [ ] Tôi đặt title panel và tiêu đề dashboard rõ ràng.
- [ ] Tôi bấm **Apply** (nếu có) và **Save dashboard**, xác nhận lưu.
- [ ] Tôi tìm thấy dashboard trong folder/danh sách Dashboards.
- [ ] Tôi mở lại bằng URL hoặc danh sách và tải lại trang thành công.
- [ ] Tôi xác nhận cấu hình truy vấn và tên panel vẫn còn; đã thử sửa nhỏ và lưu lại.
- [ ] Tôi ghi lại URL và kết quả kiểm tra mà không ghi thông tin đăng nhập.

## 14. Ghi nhớ

Chu trình thực hành cơ bản trong Grafana là **Tạo dashboard → Thêm panel → Chọn data source → Viết truy vấn → Kiểm tra hiển thị → Apply → Save dashboard → Rời trang → Mở lại → Xác minh**. Một dashboard được coi là lưu thành công khi **cấu hình của nó tồn tại qua lần mở lại**, kể cả khi số liệu truy vấn thay đổi theo thời gian.

Khi đã chắc chắn về chu trình này, người học mới nên mở rộng sang dashboard có nhiều panels, biến lọc, transformations, logs từ Loki, traces từ Tempo, data links, phân quyền folder và provisioning. Những tính năng này đều dựa trên cùng nguyên tắc: **tạo được cấu hình đúng, lưu được phiên bản cần dùng và mở lại được để phân tích sự cố khi cần**.
