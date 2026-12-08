# Phân biệt một frame, nhiều frame và nhiều chuỗi trong cùng kết quả

Một panel Grafana hiển thị ba đường trên biểu đồ. Liệu backend đã trả về **ba data frame**? Không nhất thiết. Cũng có trường hợp một truy vấn trả về **hai frame**, nhưng panel chỉ hiển thị **một đường** hoặc hiển thị một **bảng** chứ không vẽ đường nào. Để thiết kế dashboard đúng và dùng transformations an toàn, cần tách bạch ba khái niệm: **query**, **data frame** và **series (chuỗi dữ liệu)**.

Bài học thuộc chương **Mô hình dữ liệu** của module **OBSERVABILITY_VISUALIZATION_GRAFANA**. Grafana có thể truy vấn metrics, logs và traces từ **Prometheus, Loki, Tempo** hoặc nguồn tương thích rồi hiển thị chúng bằng panels, Explore, variables, transformations và liên kết tín hiệu. Hiểu rõ cấu trúc dữ liệu trả về giúp chọn visualization, biến đổi kết quả, nối dữ liệu giữa nhiều nguồn và tránh đưa ra kết luận sai khi điều tra sự cố.

> **Nguyên tắc cốt lõi:** **Data frame là cấu trúc lưu các field có cùng số hàng; series là một tập các điểm dữ liệu có thể được vẽ theo một chiều như thời gian.** Một frame có thể biểu diễn **không có, một hoặc nhiều series** tùy schema và visualization. Một kết quả chứa nhiều frame cũng không có nghĩa mỗi frame tương ứng đúng một series.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích **query**, **query result**, **data frame**, **field**, **row**, **label** và **series** khác nhau thế nào.
2. Phân biệt trực quan **một frame có một series**, **một frame có nhiều series**, **nhiều frame mỗi frame một series**, và **một frame chứa dữ liệu dạng long**.
3. Đọc kết quả theo các dạng **wide, long và multi-frame time series**; không suy số series chỉ từ số frame.
4. Kiểm tra dữ liệu thực tế bằng **Inspect → Data / JSON**, phân biệt raw query result và kết quả sau transformations khi giao diện cho phép.
5. Chọn **Time series, Table, Stat/Reduce** và transformations phù hợp mà không làm mất nhãn, lệch timestamp hoặc ghép sai series.
6. Chẩn đoán các lỗi phổ biến như bảng xuất hiện thay vì đường, frame thiếu time field, nhiều series trùng tên, kết quả join có null hay số đường thay đổi.

## 2. Khái niệm nền tảng: query, frame, field và series

### 2.1. Một query không đồng nghĩa một frame hay một series

Trong một panel, người dùng có thể tạo các query **A, B, C**. Mỗi query gửi yêu cầu đến một data source, nhưng dữ liệu nhận về có thể được chuyển thành **một hoặc nhiều data frame**. Sau đó, visualization sử dụng các field phù hợp để dựng một hoặc nhiều series hoặc hiển thị bảng.

~~~mermaid
flowchart TD
    Q["Panel: Query A"] --> D["Data source<br/>Prometheus / Loki / SQL ..."]
    D --> R["Kết quả query"]
    R --> F1["Frame 1<br/>Fields, rows, labels"]
    R --> F2["Frame 2<br/>Fields, rows, labels"]
    F1 --> T["Transformations (nếu có)"]
    F2 --> T
    T --> V["Visualization"]
    V --> C["0 / 1 / nhiều đường thời gian<br/>hoặc bảng, stat, heatmap ..."]
~~~

Sơ đồ mô tả **các bước logic**. Kết quả của một nguồn có thể chỉ có một frame, hoặc nhiều frame; transformations có thể đổi số lượng và hình dạng frame trước khi panel vẽ. Không có quy tắc cố định “**mỗi query = một frame = một đường**”.

### 2.2. Data frame trong Grafana là gì?

Data frame là cấu trúc dữ liệu kiểu bảng có **một tập field (cột)**; mỗi field có **tên**, **kiểu dữ liệu**, **mảng giá trị**, và có thể có **labels** cùng **cấu hình hiển thị/metadata**. Các field trong cùng frame có **cùng số phần tử**, tương ứng với các hàng.

Ví dụ frame có ba field:

| Time (kiểu time) | checkout (kiểu number) | payment (kiểu number) |
|---|---:|---:|
| 10:00:00 | 12 | 7 |
| 10:01:00 | 18 | 8 |
| 10:02:00 | 10 | 6 |

Frame này có **3 field**, **3 hàng** và (khi biểu diễn Time series theo cách thường gặp) **2 numeric series**: checkout và payment. **Time** là tọa độ X dùng chung, không phải đường thứ ba.

Các kiểu field thường gặp:

| Kiểu field | Giá trị điển hình | Vai trò thường gặp |
|---|---|---|
| **Time** | Timestamp | Trục thời gian hoặc dấu thời gian của sự kiện |
| **Number** | 12, 0.8, 350 | Giá trị metric, thời lượng, số lượng |
| **String** | checkout, ERROR, /orders | Phân loại, thuộc tính, nội dung log |
| **Boolean** | true, false | Trạng thái hoặc thuộc tính logic |
| **Others** | Kiểu dữ liệu do plugin/phiên bản hỗ trợ | Cần visualization tương thích để biểu diễn |

Không phải mọi data frame đều có cột Time. Ví dụ, kết quả SQL liệt kê **service, owner, runbook_url** vẫn là một frame hợp lệ để hiển thị Table, nhưng không tạo được đường thời gian chỉ từ các cột đó.

### 2.3. Series là gì?

Trong ngữ cảnh **Time series**, một series là một tập điểm gồm **timestamp → giá trị** và một **định danh**. Định danh thường được suy từ tên field, labels và cấu hình display name.

Ví dụ:

- **http_requests_total{service="checkout",region="apac"}**
- **http_requests_total{service="checkout",region="eu"}**

Đây là **hai series** vì nhãn **region** khác nhau. Chúng có thể xuất hiện trong hai frame độc lập, hoặc được trình bày dưới dạng hai field số trong một frame; điều quan trọng là **hai tập giá trị riêng để vẽ**, không phải số lượng container.

Một series có thể có nhiều điểm; **nhiều điểm trên cùng một đường không có nghĩa nhiều series**. Ngược lại, nhiều cột số theo cùng timestamp trong một frame có thể tạo nhiều series.

### 2.4. Bảng phân biệt các cấp

| Cấp | Câu hỏi để nhận diện | Ví dụ |
|---|---|---|
| **Query** | Truy vấn nào được gửi đến backend? | A: PromQL **sum by (service) (...)** |
| **Query result** | Backend/adapter trả dữ liệu gì? | Hai tập dữ liệu theo hai giá trị service |
| **Frame** | Dữ liệu đang được đóng gói thành các field/hàng nào? | Một frame Time, checkout, payment; hoặc hai frame Time, Value |
| **Field** | Cột có kiểu, tên, labels gì? | **Value** number có label service=checkout |
| **Series** | Những tập điểm nào được visualization xem là các chuỗi độc lập? | Đường checkout và đường payment |
| **Panel** | Dữ liệu cuối cùng được hiển thị ra sao? | Time series với hai đường, hoặc Table |

> **Chỉ nhìn số đường trên biểu đồ không cho biết số frame gốc; chỉ nhìn số frame cũng không chứng minh số series cuối cùng.** Cần kiểm tra field và transformations.

## 3. Trường hợp A — Một frame có một series

Giả sử có một frame chứa hai field, mỗi field ba giá trị:

| Time | Value |
|---|---:|
| 10:00 | 5 |
| 10:01 | 8 |
| 10:02 | 6 |

Nếu **Time** là field kiểu time và **Value** là number, panel Time series thường tạo **một đường** gồm ba điểm. Trong Grafana, tên đường có thể lấy từ tên field hoặc display name.

Mô hình dữ liệu minh họa (rút gọn để thấy cấu trúc, **không phải JSON xuất trực tiếp từ Grafana**):

~~~json
{
  "frame": "A",
  "fields": [
    {"name": "Time", "type": "time", "values": ["10:00", "10:01", "10:02"]},
    {"name": "Value", "type": "number", "values": [5, 8, 6]}
  ]
}
~~~

**Lưu ý:** Giá trị Time trong ví dụ JSON là chuỗi để dễ đọc; khi làm việc với data frame thật, Grafana sử dụng kiểu thời gian/timestamp phù hợp. Ba hàng phải có giá trị Time/Value tương ứng. Field **Value** có thể có label, chẳng hạn **service=checkout**; label là metadata giúp đặt tên và phân biệt series, **không nhất thiết là một cột riêng**.

**Khi nào gặp?** Một query tổng hợp trả đúng một nhóm, chẳng hạn metric request rate cho toàn dịch vụ.

~~~promql
sum(rate(http_requests_total{service="checkout"}[5m]))
~~~

Truy vấn này thường tạo **một series** ở mỗi thời điểm truy vấn, nếu dữ liệu tồn tại. Tuy nhiên số frame do Grafana tạo vẫn phụ thuộc data source, loại truy vấn (**range/instant**) và định dạng kết quả.

## 4. Trường hợp B — Một frame có nhiều series (wide time series)

Giả sử một frame có một field Time chung và hai field số:

| Time | checkout | payment |
|---|---:|---:|
| 10:00 | 5 | 3 |
| 10:01 | 8 | 4 |
| 10:02 | 6 | 2 |

**Kết luận:** **1 frame, 3 field, 3 hàng, 2 series** nếu dùng Time series theo cấu trúc wide này.

~~~json
{
  "frame": "wide",
  "fields": [
    {"name": "Time", "type": "time", "values": ["10:00", "10:01", "10:02"]},
    {"name": "checkout", "type": "number", "values": [5, 8, 6]},
    {"name": "payment", "type": "number", "values": [3, 4, 2]}
  ]
}
~~~

Một cách hình dung:

~~~mermaid
flowchart LR
    F["1 frame<br/>Time | checkout | payment"] --> C["Series checkout<br/>5, 8, 6"]
    F --> P["Series payment<br/>3, 4, 2"]
    C --> V["Time series panel"]
    P --> V
~~~

Đây là dạng **wide**: các series dùng **cùng một cột Time**; mỗi series nằm ở field number riêng. Wide rất tiện cho so sánh nhiều đường cùng các mốc thời gian.

### 4.1. Wide không phải luôn có dữ liệu tại mọi ô

Nếu checkout không có mẫu ở 10:01, dữ liệu có thể là:

| Time | checkout | payment |
|---|---:|---:|
| 10:00 | 5 | 3 |
| 10:01 | null | 4 |
| 10:02 | 6 | 2 |

**null khác 0**: null có nghĩa thiếu/không có giá trị tại ô; 0 là một giá trị đo thực sự. Cách vẽ khoảng trống, nối đường qua null hoặc coi null là giá trị khác phụ thuộc cấu hình panel và transformation. Không tự biến null thành 0 nếu mục tiêu là phân tích sự cố.

### 4.2. Wide và vấn đề đồng bộ thời gian

Để các series chia sẻ một field Time trong wide frame, chúng cần được biểu diễn trên **tập timestamp chung** (có thể chứa null cho series không có mẫu tại một mốc). Hai backend hoặc hai target có nhịp lấy mẫu khác nhau có thể cần bước căn chỉnh trước khi xuất dưới dạng wide.

Việc có cùng frame không làm các phép đo diễn ra **cùng thời điểm ngoài thực tế**; phải xem nguồn timestamp và phương pháp căn chỉnh.

## 5. Trường hợp C — Nhiều frame, mỗi frame có một series (multi-frame)

Giả sử Grafana nhận hai frame độc lập:

**Frame A**

| Time | Value (label service=checkout) |
|---|---:|
| 10:00:00 | 5 |
| 10:01:00 | 8 |
| 10:02:00 | 6 |

**Frame B**

| Time | Value (label service=payment) |
|---|---:|
| 10:00:30 | 3 |
| 10:01:30 | 4 |
| 10:02:30 | 2 |

Kết quả là **2 frame**, **mỗi frame có hai field**, và thường có **2 series** khi Time series visualization xử lý từng frame như một tập Time + numeric field.

Ví dụ JSON mô tả logic:

~~~json
{
  "frames": [
    {
      "name": "checkout",
      "fields": [
        {"name": "Time", "type": "time", "values": ["10:00:00", "10:01:00", "10:02:00"]},
        {"name": "Value", "type": "number", "labels": {"service": "checkout"}, "values": [5, 8, 6]}
      ]
    },
    {
      "name": "payment",
      "fields": [
        {"name": "Time", "type": "time", "values": ["10:00:30", "10:01:30", "10:02:30"]},
        {"name": "Value", "type": "number", "labels": {"service": "payment"}, "values": [3, 4, 2]}
      ]
    }
  ]
}
~~~

**Khác biệt lớn so với wide:** Frame A và B **không bắt buộc có cùng số hàng hoặc cùng timestamp**. Mỗi frame tự đảm bảo các field nội bộ có số phần tử bằng nhau.

Khi vẽ, panel Time series có thể hiển thị hai đường trên trục thời gian chung. Nhưng một transformation join theo **timestamp trùng tuyệt đối** sẽ không tìm được các hàng trùng nhau trong ví dụ trên; đó là vấn đề ở **phép ghép**, không phải bằng chứng backend mất dữ liệu.

### 5.1. Multi-frame không đồng nghĩa một frame luôn có một series

Mỗi frame trong ví dụ chỉ có một field số. Nhưng một kết quả cũng có thể có:

- **Frame A:** Time, checkout, payment → hai series.
- **Frame B:** Time, inventory → một series.

Kết quả có **2 frame nhưng 3 series**, và có thể có thêm field string/metadata không sinh thêm đường. Do đó **nhiều frame** chỉ mô tả cách chia dữ liệu thành các container.

### 5.2. Một query vẫn có thể sinh nhiều frame

Trong Prometheus, một truy vấn theo nhiều giá trị label có thể cho nhiều series:

~~~promql
sum by (service) (
  rate(http_requests_total{env="prod"}[5m])
)
~~~

Nếu thực tế chỉ có **checkout** và **payment**, query trên cho hai series theo **service**. Plugin/data source và chế độ hiển thị có thể đóng gói thành **hai frame** hoặc dạng wide/long sau bước chuyển đổi; **không được khẳng định số frame cố định chỉ từ cú pháp PromQL**.

Ngược lại, **hai query A và B** có thể được transformations ghép thành **một frame** cuối cùng. Số query không phải số frame.

## 6. Trường hợp D — Một frame long chứa nhiều nhóm series

Không phải mọi dữ liệu nhiều series đều được trả theo hai cột số như wide. Một bảng **long** có thể chứa **Time**, **nhãn phân loại** và **Value**:

| Time | service | Value |
|---|---|---:|
| 10:00 | checkout | 5 |
| 10:00 | payment | 3 |
| 10:01 | checkout | 8 |
| 10:01 | payment | 4 |
| 10:02 | checkout | 6 |
| 10:02 | payment | 2 |

**Một frame, ba field, sáu hàng**. Cột **service** cho biết hàng thuộc nhóm nào. Nếu kết quả được chuẩn bị/diễn giải thành time series theo nhãn phân loại, nó tương ứng với **hai chuỗi**: checkout và payment. Nếu dùng Table, nó vẫn có thể chỉ là **một bảng sáu hàng**.

Dạng logic:

~~~json
{
  "frame": "long",
  "fields": [
    {"name": "Time", "type": "time", "values": ["10:00", "10:00", "10:01", "10:01", "10:02", "10:02"]},
    {"name": "service", "type": "string", "values": ["checkout", "payment", "checkout", "payment", "checkout", "payment"]},
    {"name": "Value", "type": "number", "values": [5, 3, 8, 4, 6, 2]}
  ]
}
~~~

Dữ liệu time series dạng long thường cần **được sắp xếp theo Time** và có các cột phân nhóm phù hợp để Grafana chuyển/chuẩn hóa sang dạng sử dụng được trên biểu đồ. Tùy nguồn và visualization, cần cấu hình **format** hoặc dùng **Prepare time series** / **Partition by values** (nếu có trong phiên bản sử dụng).

**Chú ý về labels:** Cột string **service** của một bảng long **không đồng nhất** với metadata **labels** của field number trong frame khác. Cả hai có thể giúp định danh series, nhưng cách chúng được mã hóa và xử lý bởi transformations khác nhau.

### 6.1. So sánh wide, long và multi-frame

| Đặc điểm | Wide | Long | Multi-frame |
|---|---|---|---|
| Cách biểu diễn | Time + nhiều field số | Time + field phân loại + field số | Nhiều frame, thường Time + Value trong mỗi frame |
| Số frame trong ví dụ | 1 | 1 | 2 |
| Số series logic trong ví dụ | 2 | 2 sau khi nhóm/chuyển đổi phù hợp | 2 |
| Timestamp | Một cột Time chung | Time có thể lặp giữa các nhóm | Timestamp độc lập giữa frames |
| Danh tính series | Tên/labels từng field số | Giá trị cột phân loại được dùng để phân nhóm | Tên/labels field số mỗi frame |
| Thích hợp | Các đường được căn trên trục Time chung | Dữ liệu SQL dạng event/row theo nhóm | Series có timestamp/lượng điểm khác nhau |
| Cần chú ý | null khi không có mẫu | Thứ tự Time, khóa nhóm, việc chuyển dạng | Ghép theo timestamp, nhãn trùng, thứ tự frames |

Trong thực tế, Grafana có thể **chuyển dữ liệu giữa các dạng** ở tầng datasource adapter hoặc transformation. Vì vậy phải kiểm tra dạng frame **tại thời điểm cụ thể**: trước hay sau phép biến đổi.

## 7. Trường hợp E — Nhiều frame nhưng không tạo nhiều đường thời gian

Giả sử một truy vấn trả về hai frame:

- **Frame Logs:** Time, Level, Message.
- **Frame Metadata:** Service, Owner, RunbookURL.

Đây vẫn là **hai frame**. Nhưng không có bảo đảm Time series panel sẽ vẽ hai đường: frame Logs có các field string, còn Metadata không có Time. Một panel **Table** có thể hiển thị các hàng và cột này hợp lý hơn.

Tương tự, một trace từ **Tempo** thường biểu diễn **nhiều spans** với quan hệ cha–con, thời gian bắt đầu/kết thúc, thuộc tính và trạng thái. Số span hoặc số frame chứa dữ liệu trace **không đồng nghĩa** số time series metric. Để trực quan hóa trace, dùng **trace view**; muốn vẽ numeric series phải có query/nguồn trả kết quả dạng metric phù hợp.

### Chọn visualization theo cấu trúc

| Kết quả | Visualization thường phù hợp | Lý do |
|---|---|---|
| Time + một hoặc nhiều field number | **Time series** | Có trục thời gian và giá trị số |
| Nhiều frames Time + Value | **Time series** | Vẽ các chuỗi độc lập nếu dữ liệu hợp lệ |
| Time, service, Value (long) | **Table** hoặc **Time series** sau chuẩn hóa | Cần diễn giải service là nhóm |
| Các hàng metric với service và giá trị gần nhất | **Table**, **Stat**, **Bar gauge** | So sánh giá trị ở một thời điểm |
| Log events với Message, Level, timestamp | **Logs**, **Table**, Explore | Xem nội dung sự kiện, không phải đường số |
| Trace với spans | **Trace view / Explore Tempo** | Xem quan hệ và thời lượng span |
| Một kết quả scalar hoặc nhiều mẫu được reduce | **Stat** | Hiển thị một/tập giá trị tổng hợp |

Không có quy tắc “nhiều frame thì bắt buộc dùng Table” hoặc “một frame thì chỉ được một đường”. Visualization phải đọc được **kiểu dữ liệu, trường Time và đơn vị**.

## 8. Quan sát cấu trúc thực tế trong Grafana

Cách chắc chắn nhất để biết frame thực tế là **xem dữ liệu panel đang nhận**, không đoán từ hình biểu đồ.

### 8.1. Inspect Data

1. Mở dashboard và tìm panel cần kiểm tra.
2. Mở menu của panel, tìm **Inspect → Data** hoặc thao tác tương đương theo phiên bản Grafana.
3. Quan sát dữ liệu dạng bảng, danh sách **frame / data set** nếu giao diện có bộ chọn; chọn từng frame để xem field và số hàng.
4. Nếu có tùy chọn hiển thị dữ liệu **trước transformations** hoặc **sau transformations**, thử cả hai để biết transformation đã đổi hình dạng ra sao.
5. Kiểm tra các field có **Time**, **number**, **string** và labels/field metadata nào. Nếu chế độ Data không hiện đủ metadata, mở phần **JSON** hoặc Query inspector tương ứng.

**Không nên kết luận frame count từ cách Table trình bày một bảng duy nhất.** Bảng Inspect đôi khi chỉ đang cho xem frame đang được chọn, hoặc hiển thị dữ liệu đã qua chuyển đổi.

### 8.2. Inspect JSON

Trong **Inspect → JSON** (hoặc chế độ xuất dữ liệu tùy phiên bản), tìm cấu trúc chứa frames và danh sách fields, tên/kiểu field, labels hoặc values. Cấu trúc JSON **thực tế** có thể dùng schema và encoding khác ví dụ đơn giản ở các mục trên; không kỳ vọng trường **frame** hoặc mảng chuỗi Time sẽ xuất hiện giống hệt ví dụ.

Khi kiểm tra, hỏi theo thứ tự:

1. Có bao nhiêu **frame** ở thời điểm đang xem?
2. Mỗi frame có những **field** nào và có cùng số phần tử không?
3. Field nào là **time**, field nào là **number** và field nào là nhãn/phân loại?
4. Có **field labels** như **service**, **job**, **instance** không?
5. Có cần **transformation** để mỗi group trở thành một series riêng không?
6. Những field nào bị visualization bỏ qua vì khác kiểu hoặc không có Time?

### 8.3. Query inspector và transform

Query inspector có thể giúp kiểm tra truy vấn/request, thông báo lỗi, dữ liệu nhận và thời gian thực thi. Phần Inspector có thể phân biệt **dữ liệu gốc** với dữ liệu **đã qua transformations** tùy phiên bản, plugin và kiểu query.

Một phép **Join by field** có thể biến **2 frame** thành **1 bảng kết hợp**, nhưng đó là **hình dạng sau transformation**. Muốn trả lời backend gửi gì, cần xem ở cấp dữ liệu trước transformation. Muốn giải thích panel cuối cùng vẽ ra sao, cần xem kết quả sau transformation.

### 8.4. Quy trình chẩn đoán có thể lặp lại

~~~mermaid
flowchart TD
    A["Panel hiển thị ngoài dự kiến"] --> B["Inspect Data / JSON"]
    B --> C{"Có Time field<br/>và number field?"}
    C -- "Không" --> D["Kiểm tra query Format<br/>và visualization"]
    C -- "Có" --> E["Đếm frame và numeric fields<br/>kiểm tra labels"]
    E --> F{"Có transformations?"}
    F -- "Có" --> G["So sánh dữ liệu<br/>trước / sau transform"]
    F -- "Không" --> H["Kiểm tra legend, override,<br/>time range, null"]
    G --> H
    D --> I["Sửa schema / format"]
    H --> I
    I --> J["Chạy lại query và kiểm tra"]
~~~

## 9. Ví dụ từ Prometheus, Loki và SQL

### 9.1. Prometheus: một hay nhiều series tùy grouping

Hai PromQL minh họa:

**A — Một series tổng hợp:**

~~~promql
sum(rate(http_requests_total{env="prod"}[5m]))
~~~

**B — Nhiều series theo service:**

~~~promql
sum by (service) (
  rate(http_requests_total{env="prod"}[5m])
)
~~~

Nếu có ba service với metric phù hợp, B có thể tạo **ba chuỗi có nhãn service**. Tuy nhiên, số **frame** trong Grafana còn tùy cách Prometheus data source chuyển query range/instant và format **Time series / Table**; đừng suy ba series thành ba frame nếu chưa Inspect.

Với Prometheus **range query**, ta thường mong kết quả theo thời gian; **instant query** cung cấp giá trị ở thời điểm đánh giá, có thể trình bày bằng Table hoặc Stat. Chế độ instant không tự tạo một đường có lịch sử chỉ vì metric gốc là time series.

### 9.2. Loki: log events khác LogQL metric series

Truy vấn logs:

~~~logql
{service="checkout"} | json | level="error"
~~~

Kết quả chủ yếu là **các sự kiện log** với timestamp và nội dung/fields tương ứng. Chúng không tương đương numeric metric series để dựng Time series.

Nếu muốn series **số dòng log ERROR/giây**, sử dụng LogQL **metric query**:

~~~logql
sum by (service) (
  rate({service=~"checkout|payment"} | json | level="error" [5m])
)
~~~

Kết quả có thể tạo các series theo **service** khi nguồn có dữ liệu. Cũng như Prometheus, cách plugin Grafana đóng gói thành frames phụ thuộc mode/format và transform. Một dòng log có thể tạo nhiều field string nhưng **không** tự sinh nhiều đường Time series.

### 9.3. SQL: cùng dữ liệu nhưng cách trả khác nhau

Giả sử cơ sở dữ liệu chứa bảng minh họa **request_rates** với ba cột: **ts**, **service**, **rps**.

**Kết quả dạng long (minh họa cú pháp SQL phổ biến):**

~~~sql
SELECT
  ts AS time,
  service,
  rps AS value
FROM request_rates
WHERE ts BETWEEN :from_time AND :to_time
ORDER BY ts, service;
~~~

Ký hiệu **:from_time** và **:to_time** chỉ là **placeholder**; cần thay bằng cách truyền time range mà SQL data source thực tế hỗ trợ. Bản thân dữ liệu có thể là **một bảng long** với service lặp lại giữa nhiều hàng.

**Kết quả dạng wide** có thể được SQL tạo bằng aggregation có điều kiện (cú pháp còn tùy database):

~~~sql
SELECT
  ts AS time,
  SUM(CASE WHEN service = 'checkout' THEN rps END) AS checkout,
  SUM(CASE WHEN service = 'payment' THEN rps END) AS payment
FROM request_rates
WHERE ts BETWEEN :from_time AND :to_time
GROUP BY ts
ORDER BY ts;
~~~

Kết quả wide có **hai cột số**. Cách pivot này chỉ hợp lý nếu dữ liệu được nhóm đúng theo timestamps và phép tổng hợp có ý nghĩa; nếu nhiều bản ghi trùng ts/service, phép **SUM** phải được chủ ý dùng.

Với PostgreSQL/MySQL/MSSQL hoặc SQL data source tương ứng, cấu hình **Format as Time series / Table** và các macros thời gian khác nhau có thể làm kết quả cuối khác nhau. Hai ví dụ SQL trên có mục đích **minh họa cấu trúc**, không phải script chạy nguyên xi trên mọi Grafana instance.

## 10. Transformations có thể đổi số frame và số series

Transformations chạy trên **kết quả truy vấn đã trả**, và thường được áp dụng theo **thứ tự** được cấu hình trong panel. Chúng có thể thêm/bớt fields, đổi schema, chuyển dạng wide/long hoặc ghép frames.

| Transformation / cơ chế | Tác động thường gặp | Cần kiểm tra |
|---|---|---|
| **Prepare time series** | Chuyển/chuẩn bị các dạng long, wide hoặc multi-frame time series khi phiên bản hỗ trợ | Field Time, field số, giá trị nhãn và timestamp |
| **Labels to fields** | Biến labels của series thành các field; có thể tạo bảng/wide data | Labels nào được chọn và các timestamp có khớp không |
| **Join by field** | Ghép các frames theo field chung, có thể làm ít frames hơn | Kiểu join, giá trị khóa, null, timestamp trùng chính xác |
| **Merge series/tables** | Kết hợp dữ liệu ở các frames có trường tương đồng | Điều kiện ghép và dữ liệu bị nhân/thiếu |
| **Partition by values** | Chia bảng theo giá trị field để xử lý thành các nhóm/frames | Field phân nhóm có cardinality phù hợp hay không |
| **Filter fields by name** | Ẩn hoặc bỏ field khỏi kết quả đưa đến panel | Không làm mất Time hoặc numeric field bắt buộc |
| **Organize fields** | Đổi thứ tự, tên hoặc ẩn field trong các tình huống được hỗ trợ | Không nhất thiết làm thay đổi số series logic |
| **Reduce** | Tóm tắt series bằng Last, Mean, Max… | Có thể mất chiều thời gian khi thành scalar/field tổng hợp |

Các tên/tùy chọn transformation có thể khác theo phiên bản Grafana và khả năng plugin. Bảng mô tả **ý nghĩa điển hình**, không khẳng định mỗi phép luôn thay đổi số frame hay luôn chạy trên mọi kiểu frame.

### 10.1. Ví dụ join không khớp timestamp

**Frame A:**

| Time | checkout |
|---|---:|
| 10:00:00 | 5 |
| 10:00:15 | 6 |

**Frame B:**

| Time | payment |
|---|---:|
| 10:00:05 | 3 |
| 10:00:20 | 4 |

Nếu chọn join theo **Time** với yêu cầu khóa trùng chính xác, **không có timestamp nào trùng**. Kết quả có thể rỗng hoặc chứa hàng thiếu giá trị tùy kiểu join. Điều đó không có nghĩa dữ liệu backend sai; chỉ chứng minh **khóa ghép không trùng**.

Nếu muốn đặt hai đường lên một biểu đồ, có thể **giữ hai frame độc lập** mà không join. Nếu thực sự cần bảng wide chung, phải xác định quy tắc căn thời gian và cách xử lý missing values; không tự nối theo vị trí hàng vì 10:00:15 và 10:00:20 không cùng thời điểm.

### 10.2. Ví dụ labels bị mất sau transformation

Giả sử có hai series đều tên field **Value** nhưng labels khác:

- **Value {service="checkout"}**
- **Value {service="payment"}**

Nếu transformation loại labels hoặc override ép cả hai thành cùng display name **Value**, người xem có thể nhìn thấy **hai đường cùng tên**. Số đường vẫn có thể là hai nhưng **định danh trên legend trở nên mơ hồ**.

Cách xử lý: giữ field labels, hoặc đặt display name phân biệt có chủ đích theo nhãn. Đừng dùng một tên tùy ý giống nhau cho các series khác nghĩa.

### 10.3. Tránh làm phép tính sai giữa các frame

Muốn tính tỷ lệ lỗi = errors / total requests, cần đảm bảo:

- Hai vế đo cùng **loại request**, cùng service, env và phạm vi.
- Hai giá trị ở cùng **cửa sổ thời gian** hoặc có quy tắc căn chỉnh hợp lệ.
- Mẫu số lớn hơn 0 và không bị thiếu series.
- Cách xử lý labels không vô tình chia error của checkout cho requests của payment.
- Các series sau transform có **đơn vị** và định nghĩa rõ.

Việc ghép được hai field số trong một frame **không chứng minh phép chia có ý nghĩa**.

## 11. Những bẫy mô hình dữ liệu thường gặp

| Nhầm lẫn | Vì sao sai | Cách nhận diện và khắc phục |
|---|---|---|
| “Một query chỉ trả một frame” | Adapter có thể trả nhiều frames từ một query | Inspect danh sách frames và format query |
| “Một frame chỉ tạo một đường” | Wide frame có thể chứa nhiều fields số | Đếm Time và từng field số/series |
| “Hai frame chắc chắn có hai đường” | Frame có thể chỉ chứa text hoặc nhiều numeric fields | Xem schema và visualization |
| “Hai query A/B là hai series” | Mỗi query có thể trả nhiều/không có series | Xem labels và số tập điểm thực |
| “Một field Time và một field Value chắc chắn có dữ liệu” | Có thể không có hàng hoặc all-null | Kiểm tra row count và values |
| “Một frame có 100 hàng thì có 100 series” | Hàng là mẫu/đối tượng, không mặc nhiên là series | Phân biệt hàng với nhóm field/label |
| “Hai series cùng tên là một” | Labels có thể khác hoặc display name bị ép trùng | Xem metadata labels và field name |
| “Join theo Time tự đồng bộ hai nguồn” | Timestamp có thể lệch, dữ liệu thiếu | Kiểm tra khóa join và mốc thời gian |
| “Null giống zero” | Null có thể là thiếu quan sát, zero là giá trị | Kiểm tra tùy chọn gap/null và ý nghĩa dữ liệu |
| “Table luôn chỉ có một frame” | Table có thể trình bày một frame được chọn hoặc nhiều data frames | Inspect frame selector/JSON |
| “Mixed tự ghép các nguồn” | Mixed chỉ chọn backend cho từng query | Xem kết quả frames và transformations |
| “Logs/traces có Time thì là time series” | Còn cần giá trị số và schema phù hợp | Chọn Logs/Trace view hoặc tính metric đúng nghĩa |

### Trường hợp đặc biệt: nhiều field số không cùng đơn vị

Một wide frame có thể chứa **CPU (%)** và **latency (ms)**. Về mặt cấu trúc, panel có thể vẽ **hai đường**. Nhưng việc chia chung trục Y dễ làm sai trực giác. Nên dùng **field override**, trục Y thích hợp hoặc hai panel riêng. Cấu trúc frame cho biết cách dữ liệu được tổ chức, **không tự đảm bảo cách so sánh hợp lý**.

## 12. Bài thực hành với Grafana

Bài thực hành có thể dùng bất kỳ Grafana instance nào đã cấu hình **Prometheus** chứa metric **up**. Không cần chỉnh scrape config hoặc thêm plugin.

### 12.1. Thí nghiệm 1 — Xem một series tổng hợp

1. Mở Grafana **Explore**, chọn data source Prometheus.
2. Chọn **Time series / Range** (nếu phiên bản có lựa chọn Range/Instant) và thời gian **Last 1 hour**.
3. Chạy:

~~~promql
sum(up)
~~~

4. Xem kết quả biểu đồ: thông thường chỉ có **một series** nếu có target và dữ liệu trong khoảng.
5. Dùng **Inspect** ở panel/dashboard thực hành hoặc phần xem dữ liệu/JSON tương ứng trong Explore để quan sát các fields và frames được tạo. Không suy số frame từ một đường.
6. Ghi lại **series count**, **frame count** quan sát thực tế và schema.

**Lưu ý:** **up** là metric trạng thái scrape do Prometheus tạo; **sum(up)** là số target scrape thành công tại mỗi thời điểm, không đại diện trạng thái sức khỏe toàn bộ dịch vụ. Nếu No data, cần kiểm tra nguồn và target trước khi kết luận.

### 12.2. Thí nghiệm 2 — Nhiều series theo nhãn

Chạy:

~~~promql
sum by (job) (up)
~~~

Nếu nguồn có **nhiều job** với metric up, có thể thấy **nhiều đường** theo job. Nếu chỉ có một job, chỉ thấy một series; đó là kết quả hợp lệ, không phải bài thực hành sai.

Thực hiện:

1. So sánh **số đường** với truy vấn **sum(up)**.
2. Mở Inspect Data/JSON và đếm **frame, field, labels** thật.
3. Ghi rõ dạng đóng gói mà instance này trả: một hay nhiều frames, wide hay multi-frame (nếu quan sát được).
4. Thử đổi visualization giữa **Time series** và **Table** hoặc đổi query format (nếu được hỗ trợ); kiểm tra các field/hàng thay đổi thế nào.
5. Nếu dữ liệu bị transformations xử lý, tắt thử transformations trong bản thực hành riêng rồi quan sát raw data.

**Câu hỏi:** Số series có tăng thì số frame **bắt buộc** tăng không? — **Không**; phụ thuộc schema và cách Grafana chuyển/biến đổi kết quả.

### 12.3. Thí nghiệm 3 — Minh họa wide và multi-frame bằng bảng trên giấy

Không cần backend trả đúng schema, tự dùng hai bộ dữ liệu ở mục 4 và 5:

- Vẽ lại wide frame **Time | checkout | payment** có ba hàng.
- Vẽ lại hai frames **Time | Value** với hai bộ timestamp lệch nhau 30 giây.
- Cho biết số frame, field và series logic ở mỗi cách.
- Nếu muốn ghép hai frames theo Time, hãy chỉ ra vì sao phải xử lý timestamp và null.

**Điểm học được:** Cùng số series được biểu diễn bằng những tổ chức frame khác nhau; điều này ảnh hưởng transformations nhưng không nhất thiết ảnh hưởng số đường trên panel.

### 12.4. Thí nghiệm 4 — Quan sát tác động của transformation

Nếu được phép tạo một dashboard nháp với nhiều query time series:

1. Tạo panel Time series với hai query Prometheus A và B trả số liệu theo thời gian.
2. Dùng Inspect ghi nhận frames/fields trước transformation.
3. Thử một transformation phù hợp như **Join by field** khi hai truy vấn có cùng field Time.
4. Xem schema và hàng bị thiếu sau transformation; kiểm tra liệu các đường còn đủ và đúng.
5. Bỏ transformation nếu nó làm dữ liệu khó hiểu hoặc không phục vụ câu hỏi.
6. Nếu muốn giữ cấu hình, bấm **Apply** rồi **Save dashboard**, sau đó mở lại để xác minh.

**Không cần cố tạo “hai frame”** nếu data source đã trả dữ liệu dạng wide. Khi đó hãy tập trung vào quan sát khác biệt giữa sơ đồ logic và cấu trúc thực tế đang nhận.

## 13. Câu hỏi tự kiểm tra

**Câu 1.** Một frame có các field **Time**, **requests**, **errors**, mỗi field gồm 60 giá trị. Time series panel có thể tạo bao nhiêu đường số?

**Câu 2.** Một query PromQL có **sum by (service)** trả ba giá trị service. Có thể khẳng định plugin đã trả đúng ba frame không?

**Câu 3.** Có hai frame: A chứa Time và Value của checkout; B chứa Time và Value của payment. Timestamp của B lệch 10 giây. Panel có thể vẽ hai đường; vậy join theo Time chính xác có chắc thành bảng đủ giá trị không?

**Câu 4.** Một frame có các cột Time, service, Value. Trường service được lặp cho từng hàng. Đây là wide hay long? Có phải một frame đương nhiên chỉ có một series không?

**Câu 5.** Một query Loki trả 200 dòng ERROR kèm timestamps. Có thể nói có 200 metric series không?

**Câu 6.** Một bảng sau transformation chỉ còn một frame, trong khi Inspector trước transformation cho thấy ba frame. Dữ liệu nguồn có thay đổi không?

### Đáp án gợi ý

1. **Hai** series số: requests và errors. Time là trục X, không phải đường thứ ba.
2. **Không**. Có thể có ba series logic nhưng được đóng gói thành dạng frames khác nhau.
3. **Không**. Join dựa trên timestamp trùng tuyệt đối có thể tạo null hoặc không ghép được hàng; giữ frames độc lập có thể vẽ tốt.
4. **Long**; cần nhóm/chuyển dạng theo service để có series phù hợp. Một frame có thể biểu diễn nhiều nhóm series.
5. **Không**. Đó là 200 **log events**; muốn vẽ metric series phải dùng LogQL metric query/aggregation thích hợp.
6. **Không nhất thiết**. Transformation có thể biến đổi cấu trúc **sau khi truy vấn**, khiến số frame đầu ra khác số frame do data source trả.

## 14. Checklist trước khi thiết kế dashboard

- [ ] Tôi phân biệt được **query**, **frame**, **field**, **row**, **label**, **series**.
- [ ] Tôi không dùng số query hoặc số frame làm công thức đếm series.
- [ ] Tôi kiểm tra Time, Number và các field string bằng **Inspect Data/JSON**.
- [ ] Tôi nhận diện được **wide**, **long** và **multi-frame** trong dữ liệu thời gian.
- [ ] Tôi hiểu **một frame có thể có nhiều numeric series** và **nhiều frame có thể không tạo đường nào**.
- [ ] Tôi đối chiếu kiểu dữ liệu với visualization trước khi thêm transformations.
- [ ] Tôi phân biệt labels metadata và cột string phân loại trong bảng long.
- [ ] Tôi kiểm tra timestamp/khóa ghép và xử lý **null khác 0** khi join.
- [ ] Tôi xác nhận transformations có thể làm đổi số frames, field và hàng.
- [ ] Tôi giữ đúng đơn vị, tên series và labels để tránh hiểu sai biểu đồ.
- [ ] Tôi kiểm tra schema thực tế khi dùng Prometheus, Loki, Tempo hoặc nguồn tương thích.
- [ ] Tôi đã lưu và mở lại panel/dashboard thực hành nếu có thay đổi cấu hình.

## 15. Ghi nhớ

**Frame** là container chứa các **field cùng độ dài**; **series** là tập điểm/giá trị được nhận diện và trực quan hóa độc lập; **query** là yêu cầu gửi đến data source. **Một frame có thể chứa nhiều series**, **nhiều frame có thể chứa một hoặc nhiều series**, và **nhiều frame chứa bảng/logs không đồng nghĩa nhiều đường metric**.

Với Grafana, hãy xác định **kiểu field**, **schema wide/long/multi-frame**, **labels**, **timestamps** và **transformations** trước khi kết luận về số chuỗi hoặc nối dữ liệu. Cách kiểm chứng đáng tin cậy là **Inspect dữ liệu ở đúng giai đoạn xử lý**, rồi chọn panel và phép biến đổi phù hợp với câu hỏi vận hành thực tế.
