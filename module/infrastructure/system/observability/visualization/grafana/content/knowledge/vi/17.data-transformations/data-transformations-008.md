# Chuyển chuỗi thành hàng hoặc tổ chức lại bảng dữ liệu

## 1. Vì sao phải đổi hình dạng dữ liệu trước khi vẽ bảng?

Trong dashboard Grafana của dịch vụ `checkout`, người trực muốn xem:

- **Lịch sử từng mẫu:** hai services `checkout` và `payment` có requests/s ở từng thời điểm ra sao?
- **Bảng tóm tắt:** với mỗi service, giá trị **gần nhất**, **cao nhất** và **trung bình** trong 15 phút là bao nhiêu?
- **Bảng sự kiện:** với logs Loki, mỗi dòng hiển thị timestamp, service, severity, message và trace ID.
- **Bảng dùng để điều tra:** dịch vụ có tỷ lệ lỗi cao thì từ đúng hàng có thể mở logs hoặc Tempo traces cùng bối cảnh.

Một truy vấn có thể đã trả dữ liệu chính xác nhưng **hình dạng không phù hợp với Table panel**. Ví dụ, Prometheus trả nhiều time series ở những frames riêng, trong khi bảng cần các hàng cùng cột `Time`, `Metric` và `Value`. Lúc khác người xem không cần mọi điểm thời gian mà muốn **mỗi series chỉ có một dòng tóm tắt**.

Grafana cung cấp **transformations** để giải bài toán này ở lớp xử lý dữ liệu của panel: chuyển chuỗi thành hàng, lấy các phép tính đại diện, đổi tên/sắp xếp/ẩn cột, chuyển labels thành fields hoặc trích fields từ JSON. Tuy nhiên, các transformation khác tên nhưng trông tương tự **không thể dùng thay nhau vô điều kiện**.

Bài thuộc chương **Biến đổi dữ liệu** trong module **`OBSERVABILITY_VISUALIZATION_GRAFANA`**. Module hướng tới thiết kế dashboards để truy vấn và trực quan hóa **metrics, logs, traces** từ **Prometheus, Loki, Tempo** hoặc nguồn tương thích; sử dụng **Explore, panels, variables, transformations, liên kết tín hiệu, phân quyền và provisioning** để phân tích sự cố hệ thống.

Trọng tâm bài là **“Chuyển chuỗi thành hàng hoặc tổ chức lại bảng dữ liệu”**, đặc biệt:

1. **Series to rows transformation**: kết hợp các chuỗi thời gian thành bảng dài `Time | Metric | Value`.
2. **Reduce transformation → Series to rows mode**: rút gọn mỗi field/series thành một hàng mang các cột phép tính như `Last` và `Max`.
3. **Organize fields by name**: đổi tên, sắp thứ tự, ẩn/hiện fields để bảng dễ đọc.
4. Những phép chuyển đổi liên quan: **Prepare time series, Labels to fields, Rows to fields, Extract fields, Convert field type, Join by field, Merge, Sort by, Limit**.

> **Nguyên tắc:** Trước khi kéo transformation vào panel, hãy xác định **mỗi hàng đại diện cho điều gì**, **mỗi cột có đơn vị/kiểu gì** và **người dùng cần đọc lịch sử hay một phép tóm tắt**.

## 2. Mục tiêu học tập và điều kiện cần có

Sau bài học, bạn có thể:

- Đọc cấu trúc **Grafana data frame** gồm fields, values, labels và timestamps.
- Phân biệt bảng **long**, **wide**, và bảng **một hàng/series** sau reduction.
- Dùng Series to rows để xem các quan sát từ nhiều series trong một Table panel.
- Dùng Reduce → Series to rows để làm bảng tóm tắt theo service/instance.
- Tổ chức lại các cột bằng Organize fields by name, hiểu giới hạn **một query/frame phù hợp**.
- Xác định thứ tự transformations và kiểm tra dữ liệu sau mỗi bước.
- Duy trì labels, timestamp và raw values phục vụ data links đến Explore/Loki/Tempo.
- Nhận biết rủi ro về thiếu dữ liệu, đơn vị, cardinality, hiệu năng, quyền và provisioning.

**Điều kiện thực hành:** Grafana có quyền tạo/sửa dashboard, Prometheus (hoặc nguồn metrics tương thích) có time series theo service/instance và, cho bài lab logs, Loki có dữ liệu log thích hợp. Tempo là tùy chọn cho kiểm tra liên kết trace. Những metric và nhãn trong ví dụ là **giả định**, không tự tồn tại trong mọi hệ thống.

## 3. Data frame: định nghĩa hàng và cột trước khi transform

Grafana nhận kết quả query dưới dạng một hoặc nhiều **data frames**. Một frame gồm nhiều **fields**; mỗi field có tên, kiểu dữ liệu, danh sách values và có thể có labels/configuration. Trong time series thường có trường **Time** và một hoặc nhiều trường số.

### 3.1. Hai series trong hai frames

Giả sử query A và B cùng đo **requests/s** nhưng cho hai dịch vụ khác nhau:

**Frame A — checkout**

| Time | Checkout RPS |
| --- | ---: |
| 14:00 | 120 |
| 14:01 | 135 |
| 14:02 | 150 |

**Frame B — payment**

| Time | Payment RPS |
| --- | ---: |
| 14:00 | 80 |
| 14:01 | 90 |
| 14:02 | 100 |

Nếu Table nhận hai frames, tùy khả năng của visualization chúng có thể được xem như hai tables hoặc hai bộ dữ liệu riêng, chưa chắc thành một bảng dài gồm sáu dòng. Một transformation như **Series to rows** có thể kết hợp chúng.

### 3.2. Ba cách đặt dữ liệu cạnh nhau

**Wide format — một hàng cho một timestamp, nhiều cột giá trị:**

| Time | Checkout RPS | Payment RPS |
| --- | ---: | ---: |
| 14:00 | 120 | 80 |
| 14:01 | 135 | 90 |
| 14:02 | 150 | 100 |

**Long format — một hàng cho một observation của một series:**

| Time | Metric | Value |
| --- | --- | ---: |
| 14:00 | checkout | 120 |
| 14:00 | payment | 80 |
| 14:01 | checkout | 135 |
| 14:01 | payment | 90 |
| 14:02 | checkout | 150 |
| 14:02 | payment | 100 |

**Bảng tóm tắt — một hàng cho mỗi series:**

| Field/Metric | Last | Max | Mean |
| --- | ---: | ---: | ---: |
| checkout | 150 | 150 | 135 |
| payment | 100 | 100 | 90 |

Ba bảng trả lời **những câu hỏi khác nhau**. Bảng long giữ thời điểm từng điểm; bảng tóm tắt loại bỏ chi tiết thời gian để đưa ra đại diện cho mỗi series.

### 3.3. Chọn câu hỏi trước khi chọn transformation

| Câu hỏi vận hành | Hình dạng nên cân nhắc |
| --- | --- |
| “Mẫu nào của checkout cao bất thường lúc 14:01?” | Long table có Time/Metric/Value hoặc Time series |
| “Dịch vụ nào có đỉnh lớn nhất trong 15 phút?” | Bảng một hàng/series với `Max` |
| “Ở 14:02, checkout và payment khác nhau bao nhiêu?” | Wide table đã căn thời gian hoặc bảng có join đúng Time |
| “Đổi vị trí cột và tên ngắn gọn hơn” | Organize fields |
| “Muốn mỗi service là một field để vẽ biểu đồ” | Rows to fields hoặc Prepare time series phù hợp |
| “Muốn message JSON thành các cột” | Extract fields/LogQL parser trước Organize |

## 4. Nhìn tổng quan chuỗi xử lý transformations

```mermaid
flowchart LR
  Q["Queries A/B<br/>Prometheus / Loki / data source"] --> F["Data frames gốc"]
  F --> T1["Series to rows<br/>hoặc Reduce / Labels to fields"]
  T1 --> T2["Filter / Convert / Sort / Organize"]
  T2 --> P["Table visualization"]
  P --> D["Data link<br/>Explore, Loki, Tempo"]
```

Trong panel editor, Grafana xử lý transformations **theo thứ tự từ trên xuống dưới**: output của bước trước làm input cho bước sau. Đổi thứ tự có thể đổi kết quả hoặc khiến transformation kế tiếp không tìm thấy field.

Ví dụ:

- **Series to rows → Organize fields**: từ nhiều series thành bảng có thể đổi tên các cột `Time`, `Metric`, `Value`.
- **Organize fields → Series to rows**: có thể không phù hợp nếu đầu vào gồm nhiều frames hoặc các field cần thiết chưa được kết hợp.
- **Reduce → Series to rows (mode) → Sort by Max**: tóm tắt trước rồi xếp hạng.
- **Limit trước Sort**: chỉ sắp xếp tập con đã bị cắt, **không** đảm bảo được top-N toàn tập.
- **Sort trước Limit**: thường hợp lý hơn khi muốn lấy top-N **trong tập dữ liệu panel nhận được**.

Tài liệu chính thức có chức năng xem **input/output từng transformation** qua công cụ debug của editor. Hãy dùng khi bảng trống hoặc số liệu khác kỳ vọng.

## 5. Series to rows transformation: biến các chuỗi thành hàng Time–Metric–Value

**Series to rows** là transformation độc lập, dùng để **kết hợp kết quả từ nhiều truy vấn hoặc nhiều time series** thành một bảng dài. Output phổ biến gồm ba cột:

| Time | Metric | Value |
| --- | --- | --- |

Cột `Metric` giúp xác định giá trị đến từ series/query nào. Tên hiển thị thường có thể điều chỉnh qua **legend/alias** hoặc cấu hình liên quan của truy vấn đầu vào.

### 5.1. Minh họa từ dữ liệu mục 3

Với hai frames checkout và payment, bảng sau Series to rows có thể là:

| Time | Metric | Value |
| --- | --- | ---: |
| 14:00 | checkout | 120 |
| 14:01 | checkout | 135 |
| 14:02 | checkout | 150 |
| 14:00 | payment | 80 |
| 14:01 | payment | 90 |
| 14:02 | payment | 100 |

**Thứ tự hàng không nhất thiết đúng như ví dụ.** Cần thêm **Sort by Time** nếu muốn bảng sắp theo timestamp, hoặc Sort by Metric/Value theo mục tiêu.

Phép đổi hình dạng **không làm 120+80 thành 200** và cũng không tính trung bình. Nó bảo toàn các mẫu dưới dạng rows phù hợp hơn để xem trong Table.

### 5.2. Thực hiện trong panel editor

1. Tạo một Table panel, chọn data source và queries tạo các series cần đối chiếu.
2. Chạy queries trong một time range có dữ liệu; kiểm tra mỗi frame/series trước khi biến đổi.
3. Vào **Transformations → Add transformation**.
4. Tìm và chọn **Series to rows**.
5. Mở Table view để xem có các cột **Time, Metric, Value** hay không.
6. Xác minh số hàng và tên series, nhất là khi nhiều queries trùng legend.
7. Thêm **Sort by** nếu cần thứ tự thời gian/giá trị.
8. Thêm **Organize fields by name** nếu kết quả đã là một frame phù hợp.
9. Đặt Unit cho `Value` theo **đại lượng thống nhất**, rồi Save.

Tên tab/vị trí thao tác có thể thay đổi giữa các phiên bản Grafana, nhưng điều quan trọng là **dữ liệu đầu vào, transformation được chọn và hình dạng output**.

### 5.3. Tên `Metric` và labels có bị mất không?

Nếu đầu vào có labels như `service`, `namespace`, `instance`, series name/legend có thể mã hóa một phần trong tên `Metric`. Tuy nhiên, **đừng mặc định tất cả labels trở thành các cột riêng** sau Series to rows.

Ví dụ `Metric="checkout / pod-3"` là một chuỗi để người xem đọc. Nếu cần lọc hoặc link riêng theo `service` và `instance`, hãy đảm bảo các labels còn khả dụng qua query/transformations và cân nhắc **Labels to fields** thay vì dựa vào việc parse display name.

### 5.4. Trường hợp không nên dùng Series to rows

- Muốn **một dòng duy nhất cho mỗi service** với Last/Max: dùng **Reduce → Series to rows mode**.
- Muốn **một cột cho mỗi service ở cùng timestamp**: cần wide format/Prepare time series hoặc join phù hợp.
- Muốn **gộp hai bảng theo khóa Time + service**: cần Join/Merge với khóa đúng.
- Muốn **giữ log message và trace ID**: không áp chuỗi metrics vào Table rồi mong chúng thành sự kiện log.
- Muốn **đếm request trong khoảng**: không cộng các mẫu requests/s đã lấy theo thời gian rồi gọi là request count.

## 6. Reduce → Series to rows: một hàng cho mỗi field, nhiều cột phép tính

Grafana còn có **Reduce transformation** với một **mode tên “Series to rows”**. Đây là nguồn gây nhầm lẫn phổ biến.

| Tên hiển thị | Nằm ở đâu | Kết quả cốt lõi |
| --- | --- | --- |
| **Series to rows transformation** | Transformation riêng | Mỗi sample thành một dòng trong bảng `Time, Metric, Value` |
| **Reduce → Series to rows mode** | Bên trong transformation Reduce | Mỗi field/series thành **một dòng**, với các cột tính như First, Last, Mean, Min, Max |
| **Reduce → Reduce fields mode** | Bên trong transformation Reduce | Giữ cấu trúc fields nhưng rút mỗi field xuống một giá trị |

Hai cách trên có thể trông như cùng chuyển series thành hàng, nhưng **số hàng và ý nghĩa Time khác hẳn**.

### 6.1. Ví dụ tính Last/Max/Mean

Từ hai series:

```text
checkout: 120, 135, 150
payment:   80,  90, 100
```

Chọn **Reduce**, mode **Series to rows**, calculations **Last, Max, Mean**; bảng ví dụ:

| Field | Last | Max | Mean |
| --- | ---: | ---: | ---: |
| checkout | 150 | 150 | 135 |
| payment | 100 | 100 | 90 |

Nếu chọn **First** và **Last**, output tương ứng có cột First/Last. Tên field chính xác phụ thuộc data frame/legend.

Điểm quan trọng: **thông tin thời điểm của từng mẫu đã được rút gọn**. Một hàng `checkout, Max=150` không tự nói đỉnh diễn ra lúc 14:02, trừ khi bạn giữ bằng chứng khác. Muốn điều tra thời gian đỉnh, mở Time series/Explore.

### 6.2. Chọn phép giảm theo câu hỏi

| Calculation | Câu hỏi | Cảnh báo |
| --- | --- | --- |
| **Last** | Điểm cuối series là gì? | Có thể null |
| **Last not null** | Điểm không null gần cuối là gì? | Có thể là mẫu cũ, không chắc còn “hiện tại” |
| **Mean** | Trung bình số học các mẫu nhận được? | Không tự là trung bình có trọng số theo thời gian |
| **Min** | Điểm nhỏ nhất đã quan sát? | Không cho biết kéo dài bao lâu |
| **Max** | Điểm lớn nhất đã quan sát? | Có thể bỏ lỡ spike do step/độ phân giải |
| **Sum / Total** | Tổng các mẫu trong field? | Không phải số request khi field là requests/s |
| **Count** | Số giá trị/mẫu được tính theo phép giảm? | Không phải số request nghiệp vụ |

Tuyệt đối không dùng **Sum của các mẫu RPS** như tổng số HTTP requests trong cả khoảng. Với Prometheus counter, muốn số lần tăng trong khoảng nên dùng truy vấn có ngữ nghĩa counter như `increase()`.

### 6.3. Rủi ro với nhiều services và null

Giả sử payment không có dữ liệu sau 14:01:

| Time | payment |
| --- | ---: |
| 14:00 | 80 |
| 14:01 | 90 |
| 14:02 | null |

`Last` và `Last not null` có thể cho kết quả khác. Việc Last not null lấy 90 **không chứng minh** payment ở 14:02 đang là 90 RPS. Phải kiểm tra timestamp/telemetry freshness và biểu diễn thiếu dữ liệu nếu cần.

### 6.4. Tính một số toàn hệ thống khác tính theo series

Reduce → Series to rows tính **một kết quả cho mỗi field**. Nó không tự biến checkout RPS và payment RPS thành một series tổng. Muốn tổng cùng timestamp trước khi tìm Max toàn hệ thống, dùng query nguồn phù hợp, ví dụ:

```promql
sum(
  rate(
    http_requests_total{
      environment="prod",
      service=~"checkout|payment"
    }[5m]
  )
)
```

Sau đó Reduce → Max trên series tổng mới mô tả **đỉnh tổng RPS trong các mẫu query trả**. Cộng hai Max riêng có thể cho số khác khi hai service đạt đỉnh ở thời điểm khác nhau.

## 7. Organize fields by name: sắp xếp, ẩn và đổi tên cột

Sau khi đã có bảng đúng hình dạng, nhiều khi chỉ cần **tổ chức lại các cột**, không cần thêm phép toán hay group.

**Organize fields by name** được dùng để:

- **Reorder:** kéo sắp thứ tự fields.
- **Rename:** đổi display name cho từng field.
- **Hide/show:** ẩn field không cần trong visualization.
- Ở giao diện có hỗ trợ, **sắp thứ tự fields tự động** theo tên hoặc labels, với chế độ ASC/DESC.

**Giới hạn quan trọng trong tài liệu Grafana:** transformation này áp dụng cho **panel có một query/kết quả phù hợp**. Nếu panel có nhiều queries/frames, thường cần một bước **Join by field, Merge series/tables hoặc Series to rows** trước khi tổ chức bảng, tùy dạng dữ liệu và mục tiêu.

### 7.1. Ví dụ bảng sự kiện Loki đã có cột

Đầu vào:

| ts | svc | status_code | duration_ms | trace_id | msg |
| --- | --- | ---: | ---: | --- | --- |
| 14:05:42 | checkout | 504 | 1520 | 4bf92f… | payment timeout |
| 14:05:50 | checkout | 200 | 80 | 90f12c… | request completed |

Organize fields có thể tạo thứ tự/trình bày:

| Time | Service | HTTP | Latency (ms) | Trace | Message |
| --- | --- | ---: | ---: | --- | --- |
| 14:05:42 | checkout | 504 | 1520 | 4bf92f… | payment timeout |
| 14:05:50 | checkout | 200 | 80 | 90f12c… | request completed |

**Không có aggregate** nào được tạo. Chỉ tên và thứ tự của fields thay đổi. Nếu `ts` đang là string, việc đổi tên nó thành `Time` **không tự chuyển kiểu thành time**.

### 7.2. Organize fields không phải Filter rows

Ẩn cột `trace_id` trong Organize fields không tương đương xóa dữ liệu nhạy cảm ở backend. Dữ liệu có thể vẫn được truy vấn/truyền tới client, tùy pipeline. Nếu người xem không được phép biết trace ID hoặc payload, phải hạn chế ở nguồn/quyền, không chỉ dùng nút ẩn.

Tương tự, Organize fields không phải:

- **Filter data by values:** loại rows theo điều kiện.
- **Sort by:** sắp xếp rows theo field.
- **Reduce:** tính số đại diện.
- **Convert field type:** đổi string thành numeric/time.
- **Join/Merge:** kết hợp nhiều bảng theo khóa.

### 7.3. Field overrides có vai trò khác

**Field overrides** chỉnh **cách hiển thị**: unit, decimals, màu, thresholds, cell type, data link và display name. **Organize fields** chỉnh **cấu trúc cột**: thứ tự, ẩn hiện, tên.

Ví dụ `duration_ms`:

- Organize fields: đổi tên thành “Latency”.
- Field override: đặt **Unit = milliseconds**, threshold > 1000 ms, cell type Colored background.
- Convert field type (nếu cần): chuyển chuỗi `"1520"` thành số để threshold tính đúng.

Ba bước có nhiệm vụ khác nhau và có thể kết hợp.

## 8. Prepare time series: chuyển wide ↔ long khi visualization yêu cầu

Có trường hợp data source trả bảng **long**, nhưng Time series panel cần dữ liệu **wide** hoặc **multi-frame**, hoặc ngược lại.

**Prepare time series** cung cấp các lựa chọn để chuyển đổi định dạng time series, gồm **Wide time series** và **Long time series** khi được phiên bản hỗ trợ; có thể còn lựa chọn Multi-frame time series.

### 8.1. Long input

| Time | Service | Value |
| --- | --- | ---: |
| 14:00 | checkout | 120 |
| 14:00 | payment | 80 |
| 14:01 | checkout | 135 |
| 14:01 | payment | 90 |

### 8.2. Wide output theo service

| Time | checkout | payment |
| --- | ---: | ---: |
| 14:00 | 120 | 80 |
| 14:01 | 135 | 90 |

Wide format cần một trường thời gian chung và các giá trị được tổ chức thành những numeric fields. Khi timestamps các series không khớp, phải hiểu **cách dữ liệu được căn/ghép** và các giá trị trống.

### 8.3. Prepare time series khác Series to rows

| Nhu cầu | Transformation nên xem |
| --- | --- |
| Nhiều time series thành bảng Time/Metric/Value | **Series to rows** |
| Long time series thành wide dùng cho biểu đồ | **Prepare time series → Wide** |
| Wide time series thành long | **Prepare time series → Long** |
| Một hàng/series với Last/Max | **Reduce → Series to rows mode** |
| Long table thành mỗi đối tượng một numeric field | **Rows to fields** hoặc Prepare time series tùy dữ liệu |
| Chỉ đổi thứ tự/nhãn cột | **Organize fields** |

Không nên chạy hàng loạt transformations đổi wide–long–wide mà không có lý do. Mỗi bước có thể tăng độ phức tạp, đổi thứ tự, tạo null hoặc làm mất metadata mà link/visualization cần.

## 9. Labels to fields: biến labels thành cột có tên rõ

Prometheus trả labels `service`, `instance`, `cluster` đi cùng time series. Khi người dùng muốn bảng có các cột riêng, **Labels to fields** thường phù hợp hơn cố tách một chuỗi display name.

### 9.1. Ví dụ đầu vào

```text
Series A: Value=120, labels service=checkout, cluster=prod-eu
Series B: Value=80,  labels service=payment,  cluster=prod-eu
```

Trong một chế độ bảng theo cột, output có thể là:

| Time | service | cluster | Value |
| --- | --- | --- | ---: |
| 14:00 | checkout | prod-eu | 120 |
| 14:00 | payment | prod-eu | 80 |

Labels trở thành fields rõ để:

- Lọc service hoặc cluster trong Table.
- Đặt tên/dùng value mappings.
- Tạo data links lấy `service` từ cùng hàng.
- Dùng Group by/Sort theo keys.

### 9.2. Columns và Rows mode

Tài liệu Grafana mô tả Labels to fields có các chế độ hiển thị labels thành **columns** hoặc **rows**. Hãy xem data frame sau transform vì số hàng/cột và tên fields phụ thuộc chế độ chọn.

**Bẫy:** Nếu query trước đó đã `sum(...)` và **loại mất label service**, Labels to fields không thể khôi phục service. Cần giữ nhãn ngay trong PromQL, ví dụ `sum by(service)(...)` khi đúng câu hỏi.

### 9.3. Nhãn có cardinality cao

Đưa `request_id` hay `trace_id` thành label Prometheus để dễ chuyển thành cột thường là thiết kế metrics không tốt vì cardinality cao. Trace ID thích hợp trong logs/traces để tương quan; không cần biến mỗi request thành time series riêng cho dashboard.

## 10. Rows to fields: chiều chuyển đổi ngược

**Rows to fields** chuyển các **hàng** thành **fields riêng**, hữu ích khi muốn mỗi service trở thành một field có thể cấu hình màu/threshold độc lập.

Ví dụ input:

| service | last_rps |
| --- | ---: |
| checkout | 150 |
| payment | 100 |

Output khái niệm:

| checkout | payment |
| ---: | ---: |
| 150 | 100 |

Khi dùng Rows to fields, Grafana có thể chọn trường làm **field name** và trường làm **field value**, đồng thời dùng các trường bổ sung làm labels hoặc nguồn field config theo tính năng hiện có.

**Đừng nhầm:**

- Series to rows: nhiều series → các **hàng**.
- Rows to fields: các **hàng** → các **fields**.
- Transpose: hoán đổi trục bảng hàng/cột, thường không bảo toàn hết semantic kiểu dữ liệu/labels theo cách tương tự.

Chọn đúng hướng sẽ tiết kiệm thời gian hơn việc liên tục sửa bảng sau khi chuyển đổi sai.

## 11. Các transformation khác giúp tổ chức Table

### 11.1. Convert field type: string thành number/time

Giả sử Loki JSON tạo field `duration_ms` với giá trị chuỗi `"1520"`. Nếu muốn sort theo độ trễ và tô màu threshold, cần bảo đảm **Numeric** chứ không phải String.

Chọn **Convert field type → Numeric** cho field thích hợp, rồi kiểm tra các giá trị lỗi/null. Với timestamps, nếu source trả Unix epoch seconds trong khi transformation chờ **milliseconds**, cần chuyển đúng thang trước khi parse thành Time.

Ví dụ:

| Giá trị nguồn | Định nghĩa | Gợi ý |
| --- | --- | --- |
| `1700000000` | epoch **seconds** | Chuyển sang ms nếu formatter/parser cần ms |
| `1700000000000` | epoch **milliseconds** | Có thể dùng trực tiếp khi hỗ trợ |
| `"2026-12-08T07:05:42Z"` | ISO timestamp UTC | Parse Time, giữ rõ timezone |
| `"1520"` | Numeric text | Convert sang number trước threshold |

Không tự coi mọi chuỗi `"2026-12-08 14:00"` là UTC: thiếu timezone có thể được diễn giải theo browser/default timezone của Grafana và source.

### 11.2. Extract fields: JSON/message thành các cột

Nếu nguồn trả field `log` là chuỗi JSON:

```json
{
  "service": "checkout",
  "level": "error",
  "status_code": 504,
  "duration_ms": 1520,
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736"
}
```

**Extract fields → Format JSON** có thể tạo fields `service`, `level`, `status_code`, `duration_ms` và `trace_id`, miễn là input hợp lệ và phiên bản hỗ trợ.

Khi chọn **Replace all fields**, có thể cần bật **Keep time** (nếu editor cho phép) để không làm mất timestamp. Nếu xóa Time, dữ liệu mất ngữ cảnh điều tra. Ngoài ra, LogQL có `| json` để parse ở query nguồn; cân nhắc parse ở nơi phù hợp thay vì lặp phép xử lý không cần thiết.

### 11.3. Filter fields by name

Dùng khi chỉ muốn giữ các fields có tên phù hợp, ví dụ `Time`, `service`, `Value`. Một regex matcher có thể hữu ích khi field names thay đổi, nhưng regex quá rộng có thể vô tình bỏ field cần cho data link.

### 11.4. Sort by

Dùng để sort **các hàng** theo một field sau khi đã được tạo thành bảng thích hợp. Ví dụ:

- Sort Time descending để thấy mẫu gần nhất ở đầu.
- Sort Max descending trong bảng Reduce để thấy series có đỉnh cao nhất.
- Sort Service ascending để các hàng theo alphabet.

**Sort trên value đã được map/format có thể khác sort trên numeric raw** tùy panel. Muốn xếp hạng độ trễ, hãy bảo đảm field numeric và sort đúng số, không phải string `"100"` so với `"90"`.

### 11.5. Limit

Limit transformation giảm **số hàng của kết quả mà panel nhận**, không tự làm nguồn truy vấn nhẹ hơn. Với yêu cầu top-5 trong tập dữ liệu đã trả, thông thường cần:

1. Sort theo giá trị mong muốn.
2. Sau đó Limit 5.

Nếu Limit trước, bạn có thể chọn ngẫu nhiên năm hàng đầu theo thứ tự trả về, **không phải top-5**.

### 11.6. Merge series/tables và Join by field

Khi có hai tables cần cùng một dòng:

- **Merge** có thể kết hợp dữ liệu theo các shared fields phù hợp.
- **Join by field** ghép theo một key đã chọn, có các biến thể inner/outer tùy nguồn và phiên bản.
- **Series to rows** không thực hiện join kiểu “A.Value cạnh B.Value ở cùng Time/service”; nó **xếp observations thành các hàng**.

**Cẩn thận cardinality khi join.** Nếu A có hai rows `service=checkout` ở hai timestamps nhưng B chỉ có một row service=checkout và thiếu Time, join theo `service` có thể nhân hàng hoặc ghép dữ liệu sai ngữ cảnh.

### 11.7. Group by / Group to nested tables

Group by phù hợp khi bảng cần tóm tắt theo một khóa `service` hoặc `environment`, chọn các phép tính cho từng group. Khác với việc sort hay Organize.

Ví dụ logs có nhiều events và duration; Group by service + Max(duration) có thể tạo **đỉnh của các events trong dữ liệu đã trả**, không tự là p95 latency cho toàn bộ requests. Cần phân biệt tập events đã lọc với metrics đầy đủ.

### 11.8. Time series to table: trường Trend/Sparkline

Transformation **Time series to table** được Grafana dùng để tạo bảng với **Trend field** phù hợp cell type **Sparkline**, cùng một calculation để hiển thị/sort trong bảng. Đây **không phải** Series to rows truyền thống.

Chọn khi muốn **mỗi service một hàng có mini-chart và giá trị tóm tắt**; không chọn khi mục tiêu là Time/Metric/Value cho mọi điểm.

## 12. Thứ tự transformations: ba kịch bản có số cụ thể

### 12.1. Kịch bản A — bảng các điểm của hai series

```mermaid
flowchart LR
  A["Query A: checkout RPS"] --> C["Series to rows"]
  B["Query B: payment RPS"] --> C
  C --> D["Sort by Time desc"]
  D --> E["Organize fields"]
  E --> F["Table: Time / Service / RPS"]
```

**Kết quả:** sáu hàng nếu mỗi series có ba điểm, không phải hai hàng. Nếu tên Metric chứa legend không mong muốn, sửa legend/query trước hoặc đổi tên cột sau.

### 12.2. Kịch bản B — bảng một hàng/series với đỉnh

```mermaid
flowchart LR
  A["Prometheus: RPS theo service"] --> R["Reduce<br/>Mode Series to rows<br/>Last, Max, Mean"]
  R --> S["Sort by Max desc"]
  S --> L["Limit 5"]
  L --> O["Organize fields"]
  O --> T["Table: Service / Last / Max / Mean"]
```

**Kết quả:** tối đa năm rows theo field/series nằm trong tập dữ liệu đã được query. Nếu query nguồn đã trả ít hơn năm series, Table có ít hơn năm hàng. Đây là top-5 **theo Max của mẫu được trả**, không tự là top-5 request count của toàn hệ thống.

### 12.3. Kịch bản C — log JSON thành bảng điều tra

```mermaid
flowchart LR
  A["Loki logs / JSON field"] --> B["Extract fields / LogQL json"]
  B --> C["Convert field type<br/>Status + latency numeric"]
  C --> D["Filter / Organize fields"]
  D --> E["Field overrides<br/>Unit + mappings + data links"]
  E --> F["Table: Time / Service / HTTP / Latency / Trace"]
```

**Kết quả:** mỗi row đại diện cho một **log record** nếu nguồn và pipeline giữ cấu trúc đó. Không thể dùng từ bảng log để tự tạo trace chưa được ghi trong Tempo.

### 12.4. Vì sao Reduce quá sớm phá bảng sự kiện?

Nếu bạn Reduce message/time series trước khi giữ Time và labels, những giá trị chi tiết có thể bị loại bỏ. Sau đó Organize fields không có khả năng phục hồi timestamp hoặc các điểm đã bị reduction.

Hãy luôn bảo toàn **raw data ở nơi có thể điều tra lại**, và sử dụng transformation theo mục tiêu panel. Khi cần cả tóm tắt và lịch sử, dùng hai panels hoặc data links đến Explore.

## 13. Chọn đúng query Prometheus trước khi transform

Giả sử nguồn Prometheus có counter `http_requests_total` với labels `service`, `environment`, `status`, `instance`. Đây là **metric giả định**, cần thay theo hệ thống thực.

### 13.1. RPS theo service

```promql
sum by (service) (
  rate(
    http_requests_total{
      environment="prod",
      service=~"checkout|payment"
    }[5m]
  )
)
```

Prometheus trả **requests/s** theo service tại mỗi thời điểm đánh giá. Với Range query, mỗi series gồm nhiều điểm. Series to rows có thể liệt kê từng điểm; Reduce → Series to rows có thể tạo một dòng/series theo Last/Max.

### 13.2. Khi cần tổng requests trong khoảng

Không dùng Sum của mẫu requests/s qua thời gian. Dùng counter semantics, ví dụ:

```promql
sum by (service) (
  increase(
    http_requests_total{
      environment="prod",
      service=~"checkout|payment"
    }[30m]
  )
)
```

Với một **Instant query** tại thời điểm đánh giá, kết quả biểu diễn ước lượng số lần tăng counter trong cửa sổ 30 phút theo Prometheus. `increase()` có thể trả số thập phân do extrapolation. Nếu chạy cùng query như Range query và Sum các cửa sổ `[30m]` chồng lấn, bạn có thể đếm lặp.

### 13.3. Error ratio: giữ tử/mẫu cùng phạm vi

```promql
100 *
sum by (service) (
  rate(
    http_requests_total{
      environment="prod",
      status=~"5.."
    }[5m]
  )
)
/
sum by (service) (
  rate(
    http_requests_total{
      environment="prod"
    }[5m]
  )
)
```

Unit là **Percent (0–100)**. Nếu một service không có series 5xx hoặc mẫu số không có traffic, kết quả có thể vắng, null hoặc không xác định; **không tự map No data thành 0% khỏe**.

Khi chuyển thành bảng một hàng/service với `Max`, bạn đang xem **đỉnh của các tỷ lệ lỗi năm phút trong các điểm query trả**, không phải tỷ lệ lỗi toàn bộ khoảng thời gian.

## 14. Thực hành 1 — Series to rows trên hai time series

**Mục tiêu:** xác minh output `Time | Metric | Value` của transformation riêng, không nhầm với bảng tổng hợp.

### Bước 1 — Chuẩn bị data source và query

Với Prometheus, tạo hai queries minh họa:

**A — checkout requests/s**

```promql
sum(
  rate(
    http_requests_total{
      service="checkout",
      environment="prod"
    }[5m]
  )
)
```

**B — payment requests/s**

```promql
sum(
  rate(
    http_requests_total{
      service="payment",
      environment="prod"
    }[5m]
  )
)
```

Đặt legend/alias dễ phân biệt `checkout` và `payment` theo khả năng của query editor. Dùng **Range query**, chọn khoảng tuyệt đối có dữ liệu và ghi query step.

### Bước 2 — Kiểm tra dữ liệu gốc

Trước khi transform, dùng Table view/Panel inspect xem:

- Có hai queries A/B không?
- Mỗi query có timestamp và field số không?
- Unit cả hai đều là requests/s?
- Có trùng tên series/legend không?
- Có dòng NaN/null hoặc thiếu dữ liệu không?

### Bước 3 — Thêm Series to rows transformation

Thêm **Series to rows** trong tab Transformations. Kiểm tra output có ba fields `Time`, `Metric`, `Value`. Nếu query A có \(N_A\) điểm và B có \(N_B\) điểm, bảng có thể có khoảng \(N_A + N_B\) dòng khi không có lọc/bỏ điểm; không thể tuyên bố chính xác nếu nguồn có missing data hoặc transformation xử lý giá trị theo cách khác.

### Bước 4 — Tổ chức bảng

- Thêm **Sort by Time descending**.
- Thêm **Organize fields by name** khi output là một frame phù hợp; đổi `Metric` thành **Service**, `Value` thành **RPS**, giữ Time.
- Đặt unit requests/s cho field số bằng field options/overrides.
- Nếu muốn hiện mỗi service rõ hơn, dùng field/display name nhưng không cắt mất ngữ nghĩa labels.

### Bước 5 — Kiểm chứng trên hai mẫu

Chọn một hàng checkout và một hàng payment, đối chiếu giá trị với query A/B ở cùng mốc trong Explore. Nếu timestamp khác query step hoặc nguồn, kiểm tra query interval và time range.

### Bước 6 — Save/reload

Lưu dashboard, tải lại, xác minh transformation order, tên cột, unit và số hàng còn đúng. Nếu dashboard do provisioning quản lý, cần cập nhật nguồn cấu hình bền vững.

**Tiêu chí đạt:** giải thích được vì sao ba điểm của checkout và ba điểm của payment tạo bảng có sáu quan sát, chứ không phải chỉ hai hàng.

## 15. Thực hành 2 — Reduce thành bảng xếp hạng services

**Mục tiêu:** tạo **một hàng cho mỗi service** với Last/Max/Mean, sắp xếp theo Max và hiển thị một tập nhỏ dễ đọc.

### Bước 1 — Tạo query có nhiều series

Dùng PromQL ở mục 13.1, giữ `sum by(service)` và chọn khoảng 30 phút. Kiểm tra trong Explore có nhiều services.

### Bước 2 — Chọn đúng transformation

Trong editor, chọn **Reduce**, không chọn transformation Series to rows độc lập. Trong Reduce:

- Mode: **Series to rows**.
- Calculations: **Last not null, Max, Mean** nếu UI hỗ trợ đồng thời.
- Kiểm tra output: `Field | Last not null | Max | Mean` hoặc tên tương ứng của phiên bản.

### Bước 3 — Xếp hạng đúng

Chọn **Sort by Max descending**, sau đó **Limit = 5**. Trong tập series panel đã nhận, bảng có tối đa năm hàng theo đỉnh RPS.

**Quan trọng:** đây là xếp hạng theo Max của các series đã được query, không phải lựa chọn có chi phí backend thấp nhất nếu nguồn trả hàng nghìn services. Nếu cần top-5 được xử lý ở Prometheus, cân nhắc `topk()` theo định nghĩa chỉ số, nhưng hãy hiểu `topk()` trong Range query và việc một series có thể vào/ra nhóm theo thời gian.

### Bước 4 — Organize fields và trình bày

Sắp thứ tự cột `Service | Last | Max | Mean`. Đặt units requests/s cho ba cột số. Có thể thêm threshold ở Max để nhấn mạnh giá trị cao **chỉ khi có tiêu chí vận hành hợp lý**; traffic cao không tự đồng nghĩa lỗi.

### Bước 5 — Kiểm tra tính cũ của Last

Nếu một service không có mẫu mới nhất, `Last not null` có thể giữ một giá trị cũ. Trên bảng tóm tắt không còn Time của từng điểm; cần có cách kiểm tra độ tươi (query phù hợp hoặc mở Explore), không gọi tất cả giá trị Last not null là “hiện tại”.

### Bước 6 — Đối chiếu với cách làm sai

Tạo một bản sao lab dùng transformation Series to rows **độc lập**. Bản này sẽ liệt kê các **điểm theo Time** thay vì tạo các cột Last/Max/Mean. Ghi khác biệt vào báo cáo.

**Tiêu chí đạt:** người học chứng minh được hai thành phần cùng chứa chữ “Series to rows” nhưng có **output khác hẳn**.

## 16. Thực hành 3 — Organize fields cho bảng log Loki

**Mục tiêu:** từ logs có JSON, tạo bảng dễ đọc gồm **Time, Service, HTTP, Latency, Trace, Message**, và giữ khả năng mở bằng chứng gốc.

### Bước 1 — Kiểm tra LogQL và dữ liệu

Ví dụ:

```logql
{service="checkout", environment="prod"} |= "timeout"
```

Nếu logs là JSON, thử:

```logql
{service="checkout", environment="prod"}
  | json
  | level="error"
```

Không giả định mọi log đều có `trace_id`, `status_code` hoặc `duration_ms`. Kiểm tra trong Explore, đặc biệt field nào là **stream label**, field nào là **parsed content**.

### Bước 2 — Đưa fields thành cột

Tùy nguồn/plugin và output, có thể dùng LogQL parser rồi transformations, hoặc **Extract fields → JSON** từ field message/log thích hợp. Nếu dùng Extract fields với Replace all fields, giữ **Time** bằng tùy chọn có sẵn để không mất mốc sự kiện.

### Bước 3 — Convert field types

Kiểm tra `status_code` và `duration_ms`:

- Nếu là numeric strings, Convert field type → Numeric.
- Nếu `time` là string cần parse, Convert → Time bằng format/timezone hợp lệ.
- Nếu dữ liệu chưa có field, không tự tạo số bằng 0 chỉ để có cột.

### Bước 4 — Organize fields

Khi kết quả đã là một frame phù hợp, dùng **Organize fields by name** để:

1. Kéo Time và Service sang trái.
2. Đổi `status_code` thành **HTTP**, `duration_ms` thành **Latency**.
3. Đổi `trace_id` thành **Trace**.
4. Đặt Message ở bên phải với chiều rộng/wrap phù hợp.
5. Ẩn cột kỹ thuật không cần hiển thị nhưng không coi thao tác ẩn là kiểm soát quyền.

### Bước 5 — Field overrides và data links

- Latency → unit milliseconds.
- HTTP → value mappings hoặc threshold có ý nghĩa.
- Trace → data link đến Tempo **dùng raw trace ID đầy đủ**.
- Message → cách xem nội dung dài qua Table/Logs/Explore.

Một trace link mở được nhưng sang sai tenant hoặc mất time range là **lỗi điều tra**, dù bảng trông đúng.

### Bước 6 — Kiểm tra hai hàng

Chọn hai log events khác nhau, đối chiếu `time`, `service`, `status_code` và `trace_id` với Explore. Nhấn link Trace nếu Tempo có trace và quyền cho phép. Nếu không có trace, ghi N/A; không tự tuyên bố tương quan thành công.

### Bước 7 — Save và thử lại

Save/reload, kiểm tra order, types, fields và links còn đúng. Với provisioning, cập nhật dashboard source theo quy trình được giao.

**Tiêu chí đạt:** bảng giữ được timestamp và raw values, không ghép các events khác nhau thành cùng một hàng, và người trực có thể từ một log chuyển sang bằng chứng liên quan.

## 17. Thực hành 4 — Wide vs long và phép ghép khác nhau

**Mục tiêu:** so sánh ba cách dựng bảng từ dữ liệu có hai series.

### Bước 1 — Dataset nhỏ minh họa

| Time | checkout | payment |
| --- | ---: | ---: |
| 14:00 | 120 | 80 |
| 14:01 | 135 | 90 |
| 14:02 | 150 | 100 |

### Bước 2 — Ba phép thử

**A. Series to rows:** tạo bảng long với các cột Time/Metric/Value, sáu hàng theo mô hình dữ liệu đầy đủ.

**B. Prepare time series:** thử Wide/Long, đối chiếu có còn một Time chung cho hai services hay không.

**C. Reduce → Series to rows:** tạo một hàng/service với Last/Max/Mean, tổng cộng hai hàng.

### Bước 3 — So kết quả

| Câu hỏi | A | B | C |
| --- | --- | --- | --- |
| Có giữ từng timestamp? | Có | Có, nếu chuẩn bị time series phù hợp | Không, vì đã reduce |
| Có cột Metric/Value? | Thường có | Phụ thuộc long/wide mode | Không theo dạng ba cột đó |
| Có một hàng mỗi service? | Không, trừ khi mỗi series có một điểm | Không mặc định | Có |
| Có Last/Max/Mean tự tính? | Không | Không | Có |
| Thích hợp cho Table? | Bảng sự kiện/quan sát | Phụ thuộc mục tiêu | Bảng tóm tắt |
| Dùng xem xu hướng? | Table hoặc Time series tùy format | Có thể rất phù hợp | Mất chi tiết thời gian |

### Bước 4 — Xác minh null và timestamp lệch

Sửa dữ liệu lab để payment thiếu mẫu lúc 14:01 hoặc có điểm lúc 14:01:30. Quan sát:

- Long format giữ thời điểm thực của từng observation.
- Wide format yêu cầu cách căn/cộng tập timestamps và có thể xuất hiện ô trống.
- Reduce tính trên những mẫu mà frame đưa đến; không tự nội suy một mức mới với timestamp đã mất.

**Tiêu chí đạt:** người học phân biệt được **chuyển hình dạng** với **bổ sung điểm đo hoặc nội suy dữ liệu**.

## 18. Grafana transforms, Prometheus query và SQL: xử lý ở đâu?

Có hai cách tổng quát để biến dữ liệu thành bảng:

- **Tại nguồn:** PromQL, LogQL metric query hoặc SQL có `GROUP BY`/`ORDER BY`/`LIMIT` đúng semantics.
- **Tại panel:** Grafana transformations sau khi data source trả về data frames.

### 18.1. Khi nào ưu tiên nguồn?

Nếu mục tiêu là truy vấn top-5 từ hàng trăm nghìn series hoặc logs hàng triệu dòng, giảm dữ liệu tại nguồn thường giúp hạn chế mạng/tải client tốt hơn. Một **Limit transformation** sau query không ngăn nguồn đã gửi một tập lớn tới Grafana.

Nếu mục tiêu chỉ là đổi tên cột/đặt lại thứ tự, transformations ở panel phù hợp vì không cần sửa query nguồn.

### 18.2. Đừng nhầm chi phí tính toán với semantic

Ví dụ tính max của các **giá trị rate[5m] được lấy mẫu** ở Grafana khác với một query trực tiếp về tổng counter tăng trong 30 phút. Chuyển phép tính giữa nguồn và panel chỉ hợp lệ khi đảm bảo **mẫu số, cửa sổ thời gian, độ phân giải, labels và missing data** giữ cùng ý nghĩa.

### 18.3. Lưu ý data links và dimension bị gộp

Nếu query nguồn dùng `sum(...)` làm mất `service`, panel không thể link chính xác tới dashboard từng service. Nếu Reduce làm mất Time, link từ một hàng tổng hợp không thể biết **mốc xảy ra Max** trừ khi bạn có dữ liệu khác ghi lại mốc đó.

Khi muốn drilldown, hãy quyết định trước **keys phải giữ** qua các bước transformation.

## 19. Kiểm chứng sau mỗi phép biến đổi

Đừng đánh giá transformation chỉ bằng hình ảnh. Nên kiểm tra **data frames** bằng Table view, Panel inspect và công cụ debug ở từng bước.

### 19.1. Quy trình gỡ lỗi có thể tái hiện

1. **Trước transform:** mở Explore với cùng data source/time range/query để xác minh dữ liệu nguồn.
2. **Đếm frames:** query trả một frame hay nhiều frames? Có labels/fields gì?
3. **Thêm một transform:** xem input/output của riêng bước đó.
4. **Kiểm tra schema:** tên cột, types, số rows, timestamp, unit còn đúng không?
5. **Kiểm tra keys:** `service`/`instance`/`environment` có giữ để lọc/link không?
6. **Thử hai samples khác nhau:** tránh chỉ xác minh một hàng may mắn.
7. **Thử null/No data:** không map thành 0 khỏe nếu không có định nghĩa.
8. **Đổi time range:** xem series count và sort/limit có ổn định theo mục tiêu không?
9. **Kiểm tra field overrides:** unit/thresh/data links có áp đúng field sau rename không?
10. **Save/reload:** transform pipeline và panel JSON còn đúng không?

### 19.2. Ref ID và transform sau một bước Merge/Join

Grafana ghi nhận một số transformations kết hợp dữ liệu có thể sinh **refId** dựa trên query đầu vào (ví dụ các queries A/B). Nếu thay query hoặc một query trả No data, output refId có thể đổi, khiến transformation **Filter data by query refId** phía sau không còn chọn đúng frame.

Ở các phiên bản hỗ trợ, có thể đặt **static refId/transformation name** cho các transformation cụ thể (bao gồm Series to rows, Join by field, Join by labels, Merge và một số mode Reduce). Nhưng phải tránh trùng với refId của query hoặc transform trước và kiểm tra khả năng áp dụng thật.

**Không dùng static refId để sửa schema sai**; đây chỉ là cách ổn định định danh output cho các bước phụ thuộc.

### 19.3. Chuỗi transformation có điều kiện

Một số editor cho phép transformation có filter theo query/fields hoặc tùy chọn áp dụng khác nhau theo data source. Khi xuất hiện một lỗi khó giải thích, hãy:

- Vô hiệu hóa tạm từng transformation trong môi trường lab nếu tính năng hỗ trợ.
- So output ngay sau bước nghi vấn.
- Kiểm tra thứ tự sau thao tác drag-and-drop.
- Chỉ thêm lại bước thật sự cần.
- Ghi lại cấu hình chính xác trong dashboard JSON nếu được quản lý bằng Git/provisioning.

## 20. Trường hợp dữ liệu không đồng nhất: cạm bẫy hay gặp

| Triệu chứng | Nguyên nhân thường gặp | Cách xử lý |
| --- | --- | --- |
| Table có hai bảng riêng thay vì một bảng | Nhiều frames chưa kết hợp | Xem Series to rows, Merge hoặc Join theo mục tiêu |
| Sau Series to rows có nhiều dòng hơn mong đợi | Mỗi **sample** thành một row | Nếu chỉ cần một hàng/series, chọn Reduce mode |
| Reduce xong không thấy Time | Reduction đã bỏ chiều thời gian | Giữ panel lịch sử hoặc link Explore |
| Organize fields không dùng được với hai queries | Output chưa là một frame phù hợp | Kết hợp frames trước hoặc dùng một query |
| Mỗi row thiếu tên service | Legend/labels không được giữ, query `sum` bỏ nhãn | Giữ `sum by(service)` hoặc Labels to fields |
| Metric và Value hiển thị nhưng unit sai | Trộn RPS, seconds, percent vào một field Value | Tách bảng hoặc giữ fields có unit riêng |
| Sort Max sắp sai | Field đang là string | Convert field type → Numeric, sort lại |
| Limit 5 không phải top-5 | Limit áp trước Sort hoặc nguồn chỉ trả subset | Sort rồi Limit; kiểm tra top-N tại nguồn |
| Bảng rows dài có null khó đọc | Timestamps không trùng hoặc missing data | Xem frame, time alignment; không ép null=0 |
| Merge/Join tăng số rows bất thường | Khóa không duy nhất/thiếu environment/time | Xác định composite key hoặc query đúng granularity |
| Labels to fields không ra cột service | Service đã bị aggregate loại hoặc chỉ có trong tên hiển thị | Sửa PromQL grouping/nguồn |
| Extract JSON không tạo cột | Field không chứa JSON hợp lệ hoặc parser không phù hợp | Inspect raw log, chọn đúng source field |
| Chuyển time sai nhiều giờ | Thiếu timezone hoặc nhầm epoch seconds/ms | Kiểm tra UTC/timezone và đơn vị epoch |
| Rows to fields không như mong đợi | Chọn nhầm field làm name/value | Xem field mapping và output |
| Query đổi mà field override mất hiệu lực | Tên field sau transforms đổi | Điều chỉnh matcher theo field/result thực |
| Data link sang Tempo sai trace | Link dùng tên rút gọn hoặc dữ liệu khác row | Dùng raw ID đầy đủ từ cùng hàng |
| Bảng hiển thị thông tin nhạy cảm dù cột đã ẩn | Ẩn ở UI không chặn source/client | Cưỡng chế quyền và lọc dữ liệu ở backend |
| Panel chậm sau transformation | Query trả quá nhiều series/points | Giảm dữ liệu ở nguồn, chọn step/time phù hợp |
| Bảng No data nhưng service vẫn có logs | Khác nguồn, filter, retention hoặc quyền | Kiểm tra từng Prometheus/Loki/Tempo riêng |
| Sau redeploy mất thứ tự cột | Dashboard provisioning ghi đè UI | Cập nhật nguồn JSON và kiểm thử |

## 21. An toàn, phân quyền và độ tin cậy khi dùng Table

### 21.1. Transformations không phải chính sách quyền

Organize fields có nút **Hide field** nhưng dữ liệu bị ẩn có thể vẫn nằm trong frames. Đừng dùng tính năng này để giấu credentials, secret, PII hoặc thông tin tenant không được phép xem.

Cần áp dụng kiểm soát ở data source/backend và cấu hình quyền Grafana; không dựa vào dashboard variables hoặc transform như bộ lọc authorization.

### 21.2. Dữ liệu có nhiều đơn vị

Series to rows tạo một cột `Value` cho nhiều series. Nếu một series là requests/s, một series là latency seconds, một series là tỷ lệ lỗi %, **không thể gắn một Unit đúng cho mọi hàng** bằng một cấu hình field chung.

Giải pháp tốt hơn là:

- Tách thành bảng theo từng đại lượng.
- Hoặc giữ cấu trúc với fields khác nhau, units riêng và labels rõ.
- Hoặc thêm cột “Unit”/“Metric type” khi dữ liệu nguồn cho phép nhưng vẫn kiểm tra cách render và sort.

Không biến một cột gồm `120` requests/s, `0.8` seconds và `0.025` fraction thành “120, 0.8, 0.025” rồi tô ngưỡng chung.

### 21.3. Giá trị thiếu và lỗi query

- **0**: phép đo có giá trị bằng 0.
- **null**: thiếu giá trị tại một hàng/field.
- **No data**: query không trả dữ liệu phù hợp.
- **Query error/403/timeout**: nguồn không trả kết quả hợp lệ.
- **Last not null đã cũ**: có số nhưng không chứng minh trạng thái hiện tại.

Nếu Table dùng Last not null, hãy ghi rõ khoảng thời gian và điều kiện độ tươi để tránh hiểu sai.

### 21.4. Tempo traces không tự xuất hiện khi transform metrics

Một Table metrics có `service` và `Max RPS` không thể tự có `trace_id`. Muốn mở Tempo trace, cần kết hợp với log event/trace search có ID đúng. Không join metrics tổng hợp với trace events bằng service đơn lẻ rồi nói từng row là một request.

## 22. Bảo trì: lưu transformation pipeline trong dashboard

Khi dashboard có nhiều transformations, người bảo trì phải hiểu **chuỗi phụ thuộc** từ query đến fields hiển thị.

### 22.1. Tài liệu cần ghi trong panel description/runbook

| Mục | Nội dung nên ghi |
| --- | --- |
| Data source | Loại và UID Prometheus/Loki/khác |
| Query | PromQL/LogQL và assumptions về labels/metric |
| Range/step | Khoảng dashboard, resolution |
| Transformations | Thứ tự, cấu hình và mục tiêu mỗi bước |
| Rows | Một hàng là sample, series hay log event? |
| Fields | Tên, loại, unit, labels giữ lại |
| Missing data | Xử lý null, No data, errors |
| Data links | Tên field/label nguồn, destination và time range |
| Ownership | Team chủ quản metric, dashboard và provisioning |

### 22.2. Provisioning và version

Dashboard có thể được lưu và triển khai bằng provisioning. Những thay đổi Organize/Reduce/Series to rows thực hiện trên UI có thể bị **ghi đè** bởi nguồn cấu hình khi redeploy. Vì vậy:

1. Chỉnh và kiểm thử trong môi trường được phép.
2. Lưu/export cấu hình theo quy trình quản lý dashboard của nhóm.
3. Review queries và transformations (đặc biệt thứ tự).
4. Cập nhật file cấu hình được version-control.
5. Kiểm tra staging và quyền Viewer.
6. Triển khai, reload và đối chiếu dữ liệu với baseline.
7. Có phương án rollback khi Grafana/plugin nâng cấp làm thay schema.

Tên và khả năng của transformations có thể thay đổi giữa Grafana versions. Không import JSON rồi mặc định sẽ chạy giống nhau nếu version nguồn và đích khác.

## 23. Checklist trước khi công bố bảng đã transform

1. **Mục tiêu:** cần mỗi sample, mỗi series, hay mỗi log event là một row?
2. **Input:** có bao nhiêu queries/frames và fields?
3. **Series to rows:** đang dùng transformation độc lập hay Reduce mode?
4. **Time:** timestamp còn đúng, đủ timezone, không bị Reduce mất khi cần?
5. **Metric/labels:** có giữ service/instance/environment đủ để điều tra?
6. **Unit:** RPS, seconds, percent, bytes có bị trộn vào cùng Value field?
7. **Calculations:** Last/Mean/Max/Sum đúng ngữ nghĩa và time range?
8. **Organize:** có được áp khi đã có một frame phù hợp?
9. **Convert:** numeric/time strings đã đổi kiểu chính xác?
10. **Sort/Limit:** có sort đúng numeric field trước Limit khi cần top-N?
11. **Join/Merge:** khóa có duy nhất và cùng granularity?
12. **Missing:** 0, null, No data, query errors được phân biệt?
13. **Performance:** transform xử lý lượng dữ liệu chấp nhận được?
14. **Data links:** đúng service, trace ID thô và thời gian trong cùng hàng?
15. **Security:** không dùng Hide field như phân quyền?
16. **Readback:** đã mở Table view/Inspect và kiểm tra input/output từng bước?
17. **Maintenance:** Save/reload, provisioning và owner đúng?
18. **Version:** đã kiểm tra tên/tính năng trong bản Grafana đang chạy?

## 24. Tự kiểm tra kiến thức

**Câu 1.** Hai time series, mỗi series ba mẫu. Dùng **Series to rows transformation** sẽ có dạng output nào?

*Trả lời:* Bảng dài `Time | Metric | Value` với khoảng sáu observations trong mô hình đầy đủ, không phải mặc định hai rows.

**Câu 2.** Muốn mỗi service một hàng với các cột Last, Max và Mean, chọn transformation nào?

*Trả lời:* **Reduce transformation**, mode **Series to rows**, chọn các calculations Last, Max, Mean.

**Câu 3.** Muốn giữ một cột service riêng thay vì chỉ tên series trong Metric, nên cân nhắc gì?

*Trả lời:* Giữ label `service` trong query và dùng **Labels to fields** hoặc format input khác có fields riêng, sau đó tổ chức bằng Organize.

**Câu 4.** Vì sao Organize fields không tự hoạt động tốt trên hai queries chưa hợp nhất?

*Trả lời:* Theo chức năng được mô tả, Organize fields by name dành cho một query/khung kết quả phù hợp; nhiều queries có thể cần Join/Merge/Series to rows trước.

**Câu 5.** Sort sau Limit 5 có luôn cho top-5 Max RPS toàn dataset không?

*Trả lời:* Không. Limit trước có thể cắt sai đối tượng; nên sort rồi limit trên dữ liệu đã nhận, hoặc áp top-N phù hợp tại nguồn.

**Câu 6.** Khi lấy Mean của ba điểm RPS, có thể gọi kết quả là tổng số requests không?

*Trả lời:* Không. Mean là trung bình requests/s của các mẫu; muốn tổng requests trong khoảng cần counter semantics như `increase()` với cửa sổ rõ.

**Câu 7.** Một field `"1520"` string cần tô đỏ từ 1.000 ms. Bước nào cần xác minh?

*Trả lời:* Convert field type sang Numeric khi cần, unit milliseconds và threshold tương ứng. Đổi tên cột không chuyển kiểu.

**Câu 8.** Series to rows và Rows to fields có cùng hướng biến đổi không?

*Trả lời:* Không. Series to rows xếp mẫu chuỗi thành các hàng, còn Rows to fields chuyển các hàng thành fields khi nguồn phù hợp.

**Câu 9.** Một dashboard dùng Organize để ẩn trace ID và cho viewer mở bảng. Điều đó bảo đảm viewer không có trace ID trong response không?

*Trả lời:* Không. Ẩn cột trong UI không phải rào cản quyền; cần lọc/phân quyền tại nguồn.

**Câu 10.** Vì sao cần giữ Time và service khi chuyển logs JSON thành Table?

*Trả lời:* Để người trực có thể xác định đúng sự kiện, đối chiếu Explore, lọc theo service và mở trace liên quan. Nếu mất Time hoặc ghép sai hàng, điều tra có thể lệch ngữ cảnh.

## 25. Tài liệu tham khảo và điểm cần kiểm chứng theo phiên bản

Những transformation được mô tả ở đây có trong tài liệu Grafana, nhưng tên tùy chọn, bố cục editor và cách xử lý nhiều frames có thể thay đổi theo phiên bản. Khi triển khai hãy đối chiếu:

- [Grafana — Transform data](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/query-transform-data/transform-data/): Series to rows; Reduce và mode Series to rows; Organize fields by name; Prepare time series; Labels to fields; Rows to fields; Time series to table; Extract fields; Convert field type; thứ tự transformations và debug.
- [Grafana — Calculation types](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/query-transform-data/calculation-types/): ý nghĩa Last, Mean, Max, Sum/Total, Count và các phép giảm được phiên bản hỗ trợ.
- [Grafana — Prometheus data source](https://grafana.com/docs/grafana/latest/datasources/prometheus/): Range/Instant query, labels và PromQL.
- [Grafana — Loki data source](https://grafana.com/docs/grafana/latest/datasources/loki/): LogQL, log labels và khả năng trích thông tin từ logs.
- [Grafana — Tempo data source](https://grafana.com/docs/grafana/latest/datasources/tempo/): truy vấn traces và đường điều tra từ log có trace ID.

Tài liệu chính thức giúp xác minh **tên chức năng**, nhưng không thể thay thế bước kiểm tra **schema, labels, time range, unit và quyền** của dữ liệu thực trong môi trường học.

## 26. Tổng kết

**Chuyển chuỗi thành hàng** và **tổ chức lại bảng** là hai công việc khác nhau: **Series to rows transformation** biến nhiều time series thành những observations `Time | Metric | Value`; **Reduce → Series to rows** biến mỗi field/series thành một hàng tóm tắt với các cột Last/Max/Mean; **Organize fields by name** chỉnh thứ tự, tên và khả năng hiện/ẩn cột khi đã có một kết quả thích hợp.

Để tạo Table panel đáng tin cậy, cần nhận diện dữ liệu đang ở dạng **long, wide hay reduced**, chọn transformations đúng thứ tự, kiểm chứng phép toán bằng Explore/Inspect và giữ các nhãn, thời gian, đơn vị cùng raw values cần cho drilldown. **Labels to fields, Prepare time series, Rows to fields, Extract fields, Convert field type và Join/Merge** giúp xử lý những đầu vào khác nhau, nhưng không tự sửa semantics hoặc dữ liệu đã thiếu.

Một dashboard Grafana hữu ích phải cho người trực chuyển từ **bảng tóm tắt metrics** sang **lịch sử biểu đồ, logs Loki và traces Tempo** mà không bị mất ngữ cảnh. Việc biến đổi dữ liệu thành công không chỉ là “bảng nhìn gọn” mà là **mỗi hàng có nghĩa rõ, từng phép tính kiểm chứng được và cấu hình bền vững sau khi lưu/provisioning**.
