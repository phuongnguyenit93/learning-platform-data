# Tránh nhầm nội dung bị ẩn với dữ liệu không tồn tại

## Mục tiêu bài học

Một dashboard Grafana đang được dùng trong ca trực production. Người vận hành mở dashboard trên laptop và **không thấy panel logs** mà đồng nghiệp vừa chụp ở màn hình lớn. Họ kết luận: “Loki không còn log”. Nhưng thực tế, panel đó nằm trong **một hàng (row) đang thu gọn**. Ở một panel khác, đường biểu diễn HTTP 5xx đã biến mất sau khi người dùng bấm vào legend, dù Prometheus vẫn trả về đầy đủ chuỗi dữ liệu. Một Table chỉ còn ba cột vì một transformation đã loại cột `trace_id`, khiến người dùng nghĩ ứng dụng không còn phát trace IDs.

Ba hiện tượng **đều làm mất nội dung trên màn hình**, nhưng **không chứng minh dữ liệu nguồn không tồn tại**. Nếu nhầm lẫn, người trực ca có thể bỏ qua tín hiệu, điều tra sai hệ thống hoặc đưa ra kết luận “không có lỗi” trong lúc telemetry đang bị che khuất.

Bài thuộc chương **Bố cục linh hoạt** trong module `OBSERVABILITY_VISUALIZATION_GRAFANA`: thiết kế dashboard Grafana để truy vấn và trực quan hóa metrics, logs và traces từ Prometheus, Loki, Tempo hoặc nguồn tương thích. Người học dùng Explore, panels, variables, transformations, liên kết tín hiệu, phân quyền và provisioning để phân tích sự cố hệ thống.

Sau bài học, bạn có thể:

1. Phân biệt **nội dung không được hiển thị do bố cục**, **chuỗi hoặc field bị ẩn ở lớp visualization**, **query trả tập dữ liệu rỗng**, **dữ liệu bằng 0**, **null** và **lỗi truy vấn**.
2. Kiểm tra **collapsed rows**, repeating panels/rows, màn hình nhỏ, cuộn trang và các cơ chế bố cục khác tùy phiên bản.
3. Xác định tác động của **legend interaction**, **Field overrides**, **transformations**, biến dashboard và các query bị vô hiệu hóa.
4. Dùng **Inspect → Data, Query inspector và Explore** để kiểm tra từng lớp, không suy diễn chỉ từ hình vẽ.
5. Chẩn đoán tình huống điển hình với Prometheus, Loki, Tempo và SQL, kể cả data freshness, retention, sampling, permissions và time range.
6. Thiết kế dashboard cho người trực ca sao cho việc ẩn có chủ đích **dễ nhận ra, dễ mở lại** và không che dấu tình huống thiếu telemetry thật.
7. Tạo checklist kiểm thử ở kích thước màn hình, quyền truy cập và lựa chọn variables khác nhau.

> **Quy tắc quan trọng nhất:** **Không nhìn thấy ≠ Không có dữ liệu ≠ Giá trị bằng 0.** Trước khi viết “No errors”, “No logs” hay “Service healthy”, phải xác định nội dung đang bị che ở lớp nào và nguồn dữ liệu đã trả về điều gì.

---

## 1. Sáu trạng thái dễ bị gọi chung là “không có dữ liệu”

Để thiết kế và chẩn đoán tốt, cần tách ít nhất sáu trường hợp:

| Trạng thái | Ví dụ Grafana | Có thể kết luận điều gì? |
| --- | --- | --- |
| **A. Panel bị che bởi bố cục** | Panel nằm trong **row đang thu gọn** | Chưa quan sát nội dung panel; không suy ra query/data |
| **B. Dữ liệu có nhưng không được vẽ** | Chuỗi bị ẩn qua legend, field bị Filter fields by name loại đi | Có thể vẫn có dữ liệu ở tầng query; cần xác minh |
| **C. Query trả dữ liệu hợp lệ bằng 0** | `rate(errors_total[5m]) = 0` với series thực tồn tại | Có mẫu/ước lượng bằng 0 trong điều kiện truy vấn, không tự chứng minh toàn hệ thống khỏe |
| **D. Query trả kết quả rỗng** | PromQL selector không khớp series, Loki không có log khớp filter | Không có **kết quả khớp truy vấn này** trong phạm vi hiện tại; chưa chứng minh nguồn không lưu dữ liệu |
| **E. Có giá trị thiếu hoặc cũ** | Frame có null; Stat lấy Last (not null) từ mẫu 20 phút trước | Dữ liệu không đủ hoặc không mới; không được tự coi là 0 |
| **F. Query hoặc quyền truy cập bị lỗi** | HTTP 403, timeout, datasource unreachable, parser error | Không thể xác nhận tình trạng dữ liệu cho tới khi sửa lỗi |

Từ góc nhìn vận hành, A và B là **vấn đề khả kiến (visibility)**; C, D, E liên quan **nội dung/độ đầy đủ của dữ liệu**; F là **khả năng quan sát được nguồn**. Chúng có thể xảy ra **đồng thời**.

### 1.1. Một bảng kết luận an toàn

| Trên màn hình | Nhận định vội vàng | Nhận định có căn cứ hơn |
| --- | --- | --- |
| Không thấy panel logs | “Loki không có logs” | “Chưa xác nhận panel có đang hiện trong bố cục hay không” |
| Panel hiện `No data` | “Không có sự cố” | “Truy vấn hiện tại không cung cấp dữ liệu để vẽ; cần kiểm tra query/time range/source” |
| Stat hiện `0` | “Ứng dụng khỏe” | “Giá trị đo được hoặc được tính là 0 theo query; còn cần kiểm tra telemetry và ngữ cảnh” |
| Time series chỉ có một đường | “Service thứ hai không chạy” | “Cần kiểm tra legend, filters, overrides, field identities và raw response” |
| Table không có cột trace ID | “Tracing bị tắt” | “Cột có thể bị ẩn/xóa ở transformations hoặc query không chọn nó” |
| Tempo search không tìm được trace | “Request chưa từng xảy ra” | “Chưa tìm thấy trace trong phạm vi và điều kiện search, có thể do sampling/retention/ingestion” |

### 1.2. Không đánh đồng “query thành công” với “có dữ liệu”

Một HTTP response thành công từ data source không bảo đảm có records hoặc series. Query có thể chạy **thành công nhưng trả tập rỗng**; đây khác lỗi HTTP 403 hoặc timeout.

Ngược lại, một query trả samples không bảo đảm **visualization sẽ hiển thị tất cả**: transformations, field filtering, legend selection, trục và bố cục có thể làm một phần nội dung không hiện trên màn hình.

---

## 2. Mô hình các lớp có thể làm nội dung biến mất

```mermaid
flowchart TD
  A["Ứng dụng / telemetry<br/>metrics, logs, traces"] --> B["Collector / storage<br/>Prometheus, Loki, Tempo, SQL"]
  B --> C["Data source query<br/>filters, time range, permissions"]
  C --> D["Data frames / response"]
  D --> E["Transformations<br/>lọc, join, rename, reduce"]
  E --> F["Field configuration / visualization<br/>hide series, legend, override, axes"]
  F --> G["Panel / row / dashboard layout<br/>collapse, repeat, viewport"]
  G --> H["Nội dung người dùng nhìn thấy"]

  C -.-> X["Query inspector / Explore"]
  D -.-> X
  E -.-> Y["Inspect Data / so sánh trước-sau transform"]
```

Nội dung có thể bị mất khỏi màn hình ở bất kỳ lớp nào từ C đến G. **Vị trí biến mất quyết định cách khắc phục.**

Ví dụ một Table được cấu hình:

- Query SQL trả năm cột, trong đó có `trace_id`.
- **Organize fields** hoặc **Filter fields by name** chỉ giữ ba cột.
- Table chỉ hiện ba cột.
- Người dùng không được kết luận rằng database chỉ có ba cột.

Ngược lại, nếu SQL `SELECT` chưa từng lấy `trace_id`, thì vấn đề không phải Table giấu cột: cần sửa query/schema nếu được phép.

### Bảng phân biệt theo lớp

| Lớp | Dấu hiệu | Kiểm tra | Cách xử lý có thể phù hợp |
| --- | --- | --- | --- |
| Layout | Cả panel không nhìn thấy | Mở row, cuộn, xem dashboard edit/layout | Mở row; điều chỉnh layout |
| Repeat/variables | Không có panel lặp như kỳ vọng | Kiểm tra variable và repeat config | Chọn biến/đổi repeat theo đúng yêu cầu |
| Visualization | Panel có mặt nhưng thiếu một series/field | Legend, options, overrides | Bật lại series/field |
| Transformations | Query trả data nhưng output đã mất field | Inspect Data, chuỗi transformations | Sửa filter/join/reduce |
| Query | Response rỗng hoặc query quá hẹp | Query inspector, Explore, labels/time | Sửa query và selection |
| Source/ingestion | Query đúng nhưng chưa có dữ liệu lưu | Kiểm tra scrape/ingestion/retention | Điều tra pipeline và backend |
| Permission | Query bị từ chối | Error/403/tenant/data source | Sửa quyền theo chính sách, không lách bảo mật |

---

## 3. Bố cục linh hoạt: một panel có thể đang tồn tại nhưng bị che

### 3.1. Rows mở rộng và thu gọn

Grafana hỗ trợ tổ chức dashboard bằng **rows** trong nhiều kiểu dashboard. Row có thể ở trạng thái **mở rộng (expanded)** hoặc **thu gọn (collapsed)**.

Ví dụ dashboard:

```text
SERVICE OVERVIEW
┌──────────────────────────────────────────────────────┐
│ KPI: traffic   | KPI: 5xx ratio | KPI: p95 latency  │
└──────────────────────────────────────────────────────┘

▸ METRICS DETAIL                 ← row đang thu gọn
▸ LOGS & TRACES                  ← row đang thu gọn
▾ DEPLOY EVENTS                  ← row đang mở
  [Deployment timeline]
```

Khi row **LOGS & TRACES** bị thu gọn, các panels bên trong có thể không được nhìn thấy cho tới khi người dùng mở row. Điều này **không nói gì về Loki/Tempo đang chứa dữ liệu hay không**.

Các bước kiểm tra:

1. Quan sát danh sách rows và biểu tượng trạng thái **mở/thu gọn**.
2. Mở row liên quan trước khi kết luận panel vắng mặt.
3. Cuộn tới vị trí row sau khi mở; chiều dài dashboard có thể thay đổi.
4. Kiểm tra cùng một dashboard ở chế độ View/Edit nếu quyền cho phép.
5. Nếu nghi ngờ panel đã bị xóa thật, xem cấu hình dashboard hoặc phiên bản được quản lý/provision, không tự đồng nhất với “row collapsed”.

**Lưu ý:** Tên nút, trạng thái mặc định khi mở dashboard và khả năng row lưu trạng thái có thể khác theo phiên bản, cách chia sẻ link hoặc loại dashboard. Không ghi thành quy tắc rằng mọi người luôn thấy cùng trạng thái row.

### 3.2. Bố cục responsive và màn hình hẹp

Một dashboard bố trí tốt trên màn hình 27 inch chưa chắc dễ xem trên laptop hoặc cửa sổ trình duyệt nhỏ.

Có thể gặp:

- Panels **xuống dòng/đổi vị trí** theo cơ chế bố cục được dùng.
- Một panel nằm **xa phía dưới**, phải cuộn.
- Legend chiếm phần lớn diện tích, chart còn quá nhỏ để thấy đường.
- Title và labels dài bị **cắt/truncate**.
- Bảng có nhiều cột cần **cuộn ngang** hoặc có cột nằm ngoài vùng nhìn.
- Tooltip/interactive controls nằm ở vị trí khó thao tác.

**Không thấy panel ở phần màn hình đầu không đồng nghĩa panel không tồn tại.** Cần cuộn toàn trang, kiểm tra rows và kích thước panel.

Không nên khẳng định Grafana luôn tự động sắp xếp mọi panel giống nhau ở mọi màn hình. Khả năng responsive phụ thuộc **phiên bản, layout engine, cấu hình row/grid/tab và visualization**.

### 3.3. Bố cục có tabs hoặc cơ chế điều hướng khác

Một số phiên bản Grafana, plugin hoặc trải nghiệm dashboard có **tabbed layouts/điều hướng theo tab** hoặc các dạng bố cục mở rộng. Nếu dashboard đang dùng cơ chế này, nội dung ở tab **chưa chọn** có thể chưa được hiển thị.

Hãy phân biệt:

- **Panel chưa được render vì tab/section chưa mở**.
- **Panel được render nhưng không có dữ liệu**.
- **Panel không tồn tại trong dashboard**.

Chỉ hướng dẫn thao tác tabs khi giao diện/version thực sự có tính năng đó; không giả định mọi Grafana dashboard cổ điển đều có tabs.

### 3.4. Panel quá nhỏ không phải panel không có dữ liệu

Khi Time series panel bị giảm chiều cao:

- Đường và điểm có thể quá mảnh.
- Các ngưỡng và nhãn chồng lên nhau.
- Sparkline dường như phẳng do autoscale.
- Legend có thể lấn vùng vẽ.

Để kiểm tra: mở panel ở chế độ xem lớn hơn nếu được hỗ trợ, mở **Explore** hoặc dùng **Inspect → Data** để so raw values. Đừng thay query ngay chỉ vì biểu đồ nhỏ khó thấy.

---

## 4. Repeated panels và repeated rows: nội dung phụ thuộc lựa chọn biến

Grafana có cơ chế **lặp panel/row theo dashboard variable** trong những cấu hình được hỗ trợ. Ví dụ panel template hiển thị p95 latency theo một biến `service`; với hai giá trị, dashboard có thể tạo hai bản lặp.

### Ví dụ

Dashboard có:

```text
Variable service:
  [checkout-api] [payment-api]
```

Panel template:

```text
p95 latency — $service
```

Khi variable chọn hai services, dashboard có thể hiển thị các panels tương ứng, tùy cấu hình **Repeat by variable**. Nhưng nếu người dùng đổi lựa chọn, số panel hiển thị cũng có thể đổi.

### Những nguyên nhân khiến một panel lặp “biến mất”

1. Giá trị tương ứng **không còn được chọn** ở variable.
2. Query variable không còn trả service đó trong danh sách lựa chọn do filter hoặc thời điểm refresh.
3. Variable phụ thuộc `environment` vừa thay đổi, khiến service đang chọn không còn hợp lệ.
4. Panel template không được cấu hình Repeat đúng biến.
5. Row lặp đang **thu gọn**.
6. Kích thước và số bản lặp khiến panel nằm xa phía dưới.
7. Query trong một panel lặp trả rỗng; **panel vẫn có thể tồn tại nhưng không có dữ liệu**.

Bản lặp không phải bằng chứng về sự tồn tại của telemetry: **có panel nhưng query rỗng** và **không sinh panel do variable selection** là hai vấn đề khác nhau.

### Kế hoạch kiểm tra

| Câu hỏi | Vị trí kiểm tra |
| --- | --- |
| Variable có những giá trị nào? | Dashboard variable controls/settings |
| Giá trị service có được chọn? | Dropdown, multi-value/All |
| Repeat by variable đặt đúng? | Panel/row repeat settings |
| Row chứa bản lặp đã mở? | Dashboard layout |
| Query mỗi bản lặp thực sự lọc theo service nào? | Query inspector |
| Backend có series cho service đó? | Explore cùng datasource/time range |

### Không đặt tên panel gây hiểu lầm

Nếu dashboard đang xem `service=All` và các panels lặp theo từng service, title cần cho biết **service của bản lặp**, không luôn ghi “checkout-api” cố định. Khi dùng panel repeat, thử ít nhất một, nhiều và All selections để xác minh titles/links/variables có còn đúng.

---

## 5. Legend interaction: chuỗi có thể bị ẩn mà query vẫn chạy

Trong một Time series panel có nhiều đường:

- `checkout-api`.
- `payment-api`.
- `catalog-api`.

Tùy visualization/version, người dùng có thể **click legend** để ẩn/hiện hoặc cô lập một series. Khi đó:

- Biểu đồ có thể chỉ còn một hoặc hai đường.
- Query vẫn có thể trả ba series.
- Một người xem ảnh chụp không biết các series khác đã bị ẩn.

Đây là **thay đổi cách trình bày và tương tác**, không nhất thiết là bộ lọc tại backend.

### Nhận diện

1. Xem danh sách legend: mục nào bị mờ, bỏ chọn hoặc có dấu hiệu khác.
2. Thử bật lại các series nếu thao tác được UI hỗ trợ.
3. Mở **Inspect → Data** để xem series/fields đang được trình bày và đối chiếu raw query.
4. Nếu dữ liệu không có trong output sau transform, kiểm tra bước lọc; không đổ hết cho legend.
5. Khi chia sẻ screenshot incident, ghi rõ **series nào đang được ẩn hoặc cô lập**.

**Cẩn trọng:** Hành vi lưu/không lưu trạng thái legend qua refresh, chia sẻ link và phiên làm việc có thể khác theo phiên bản và visualization. Không coi một thao tác click legend là thay đổi dữ liệu gốc hoặc bảo đảm người khác sẽ thấy cùng trạng thái.

### Ví dụ điều tra sai

Người trực ca nhìn một đường p95 latency của checkout-api tăng lên 1,4 giây và nói: “Chỉ checkout chậm; payments không có dữ liệu.” Nhưng legend của payment-api đang bị ẩn.

Cách đọc đúng: **“Hiện tôi chỉ nhìn một số series. Chưa xác nhận các series khác có dữ liệu hay không.”**

---

## 6. Field overrides, cột ẩn và transformations

### 6.1. Field không hiển thị không có nghĩa không có trong response

Một Table có raw query:

| service | error_ratio | p95_latency_seconds | trace_id |
| --- | ---: | ---: | --- |
| checkout-api | 0.038 | 0.42 | `4bf92f3577b34da6a3ce929d0e0e4736` |

Người biên soạn dùng **Organize fields** hoặc **Filter fields by name** để chỉ hiển thị:

| service | error_ratio | p95_latency_seconds |
| --- | ---: | ---: |
| checkout-api | 0.038 | 0.42 |

Trên dashboard, người xem không thấy `trace_id`. Không thể kết luận ứng dụng chưa ghi trace IDs, vì **truy vấn vẫn có thể đã trả field đó**.

Tùy loại Table và phiên bản, có thể có thiết lập **ẩn trường/cột ở visualization** mà không thay đổi dữ liệu query gốc. Ngược lại, một transformation lọc fields có thể **loại field khỏi frame được đưa tới bước hiển thị kế tiếp**. Hai cơ chế khác nhau và có thể ảnh hưởng data links.

### 6.2. Các transformations cần chú ý

| Transformation | Điều có thể thay đổi | Nguy cơ khi debug |
| --- | --- | --- |
| **Filter fields by name** | Loại bớt fields theo tên/regex | Cột/series biến mất khỏi output |
| **Organize fields by name** | Đổi thứ tự, đổi tên hoặc ẩn fields theo khả năng phiên bản | Người xem tưởng source không trả field |
| **Filter data by values** | Bỏ rows/samples không thỏa điều kiện | Series còn nhưng không có điểm |
| **Reduce** | Gộp time series thành một giá trị đại diện | Mất đường thời gian, chỉ còn số |
| **Join by field / Merge** | Ghép frames, thay đổi rows/keys và field names | Rows hoặc values không khớp vì join keys/null |
| **Labels to fields / Series to rows** | Đổi cấu trúc dữ liệu | Identity hoặc field type thay đổi |
| **Convert field type** | Chuyển number ↔ string/time khi hợp lệ | Visualization không vẽ numeric field |
| **Rename by regex** | Thay tên field | Field overrides hoặc data links không còn match |

Việc transformation có sẵn và cách hoạt động cụ thể phụ thuộc Grafana version/plugin. Khi điều tra, phải xem **thứ tự các bước**: lọc trước khi join có thể cho kết quả khác lọc sau join.

### 6.3. Tách raw response khỏi transformed data

Một điểm quan trọng: **Inspect → Data có thể hiển thị data frames đã qua transformations** hoặc có lựa chọn định dạng/áp dụng transformations tùy phiên bản. Đừng tự gọi mọi bảng trong Inspect Data là raw data source.

Quy trình chắc chắn hơn:

1. **Query inspector:** Xem request/response của data source, query mode, error và thời gian.
2. **Inspect → Data:** Xem frames/fields sau các tùy chọn hiện có; nếu UI hỗ trợ bỏ/áp transformations thì so hai chế độ.
3. **Transformations editor:** Tạm tắt từng transformation có nghi vấn và quan sát preview.
4. **Explore:** Chạy query tương đương với cùng variables/time range để đối chiếu nguồn, nhưng phải kiểm tra query sau nội suy.
5. Nếu response chứa field nhưng output cuối không có, nguyên nhân ở **transformations/visualization**, không phải kết luận backend mất dữ liệu.

### 6.4. Query bị vô hiệu hóa khác với series bị ẩn ở legend

Trong Grafana query editor, có thể có thao tác **tắt/ẩn query** hoặc chế độ disable query tùy phiên bản/visualization.

Nếu query B bị vô hiệu hóa:

- Backend có thể **không được yêu cầu thực thi query B** trong panel đó.
- Việc series B không xuất hiện **không có nghĩa** backend không có series.
- Cần xem trạng thái các query A/B/C và request thực tế trong Query inspector.

Đừng nhầm thao tác này với click legend. **Legend hide** thường là tương tác hiển thị một series đã có trong kết quả; **disable query** có thể làm panel không lấy kết quả của query đó ngay từ đầu.

### 6.5. Ranh giới giữa “ẩn” và “xóa”

Nếu một field bị **ẩn trên UI** nhưng vẫn trong dữ liệu query, bạn có thể bật nó lại bằng cấu hình hiển thị. Nếu một transformation **loại field khỏi output**, các bước tiếp theo có thể không tham chiếu được field đó. Nếu query **không SELECT** field, nó chưa từng đi vào data frame. Nếu exporter **chưa gửi metric**, vấn đề ở instrumentation/ingestion.

Hãy đặt câu hỏi: **“Field còn tồn tại ở bước nào cuối cùng trong luồng?”**. Đây là cách rút ngắn điều tra.

---

## 7. Các loại “trống” bên trong panel

### 7.1. Panel `No data`

Một panel có thể hiện `No data` khi kết quả hiện tại không có data frames/series hữu dụng cho visualization. Nhưng thông báo đó **không chứng minh** dữ liệu không tồn tại tại nguồn trong mọi thời điểm và với mọi filter.

Những nguyên nhân thường gặp:

- Time range không có mẫu.
- Variable `service`, `environment` hoặc `region` không khớp labels.
- Query Range/Instant không phù hợp mục tiêu.
- Bước aggregation/filter/transform loại hết.
- Metrics mới chỉ xuất hiện sau khi có event.
- Dữ liệu đến muộn hoặc đã hết retention.
- Quyền/tenant hoặc data source khác với người đồng nghiệp.
- Data source trả về định dạng không tương thích với visualization.

### 7.2. Giá trị `0`

`0` có thể là giá trị hợp lệ. Ví dụ:

- Queue depth = 0: không có item chờ **theo mẫu nguồn vừa quan sát**.
- Error rate = 0: không ghi nhận lỗi trong cửa sổ tính, **nếu exporter và tập series đầy đủ**.
- `up=0`: Prometheus scrape target thất bại, không phải “không có request”.

Một số queries tự thay kết quả rỗng thành 0; khi đó **0 do fallback** khác 0 từ mẫu có thật. Nếu làm fallback, dashboard phải ghi rõ giả định để không biến mất telemetry thành “OK”.

### 7.3. `null` và NaN

Một Table có row `error_ratio=null` khi mẫu số bằng 0. Trạng thái này khác ratio bằng 0%.

Một phép tính có thể trả NaN/Inf khi dữ liệu/logic không hợp lệ. Các giá trị đặc biệt cần xử lý riêng qua query, Value mappings hoặc No value options tùy loại panel, **không được mặc định coi là 0**.

### 7.4. Dữ liệu cũ nhưng còn hiển thị

Stat dùng **Last (not null)** có thể giữ giá trị hợp lệ cuối cùng trong khoảng được trả, dù mẫu đó đã cũ. Người xem nhìn thấy số nên tưởng telemetry mới, trong khi scraper đã ngừng.

Cần xem **timestamp gần nhất** và có thể dùng một chỉ số freshness. Dữ liệu có giá trị cũ khác cả “No data” lẫn “đang có mẫu mới”.

### 7.5. Query thành công nhưng không có kết quả khớp

Một truy vấn Loki tìm `"timeout"` không trả dòng trong 5 phút **chỉ chứng minh không tìm được dòng khớp theo selector/filter/time range vừa dùng**; không chứng minh ứng dụng không phát log, không có lỗi nào, hoặc service không hoạt động.

Tương tự, query Prometheus cho một metric/label cụ thể trả empty vector chưa chứng minh service không chạy. Phải phân biệt lỗi filter, instrumentation, ingestion, retention và thiếu dữ liệu thật.

---

## 8. Quy trình chẩn đoán có hệ thống

Mỗi lần gặp câu “panel biến mất” hoặc “không có dữ liệu”, dùng cùng thứ tự kiểm tra từ rẻ nhất đến sâu nhất.

```mermaid
flowchart TD
  A["Không thấy thông tin kỳ vọng"] --> B{"Panel có hiện<br/>trong layout?"}
  B -- "Không" --> C["Kiểm tra row collapse, tab,<br/>cuộn, responsive, repeat variable"]
  C --> D{"Tìm thấy panel?"}
  D -- "Có" --> E["Xem panel / cấu hình"]
  D -- "Không" --> Z["Kiểm tra dashboard/version/permissions;<br/>chưa kết luận data source"]
  B -- "Có" --> E
  E --> F{"Có thiếu một field<br/>hay series?"}
  F -- "Có" --> G["Legend, field overrides,<br/>transformations, disable query"]
  F -- "Không, panel No data" --> H["Query inspector / Explore"]
  G --> H
  H --> I{"Query có lỗi?"}
  I -- "Có" --> J["Phân tích error, quyền, datasource,<br/>timeout, query syntax"]
  I -- "Không" --> K{"Response có mẫu/rows?"}
  K -- "Có" --> L["So data frame sau transform,<br/>field types, labels, axis"]
  K -- "Không" --> M["Kiểm tra from/to, variables, selectors,<br/>retention, scrape/ingestion, tenant"]
  L --> N["Xác nhận 0/null/stale/hidden<br/>và ghi kết luận có bằng chứng"]
  M --> N
```

### Bước 1 — Chốt ngữ cảnh có thể tái hiện

Trước khi chỉnh:

- Dashboard UID/link và phiên bản dashboard nếu có.
- Người dùng/quyền đang xem (không ghi mật khẩu/tokens).
- Time range **relative hay absolute**, timezone và refresh interval.
- Values của `environment`, `service`, `region` và các chained variables.
- Data source UID/tenant/org.
- Panel title, panel ID hoặc đường dẫn vị trí row.
- Kích thước màn hình, browser zoom và trạng thái row.

Nếu các điều kiện không giống nhau, hai người có thể nhìn thấy dashboard khác nhau mà cả hai ảnh chụp vẫn “đúng” với ngữ cảnh của họ.

### Bước 2 — Kiểm tra bố cục trước khi kiểm tra backend

- Cuộn dashboard và tìm rows đang thu gọn.
- Mở các phần liên quan.
- Xác nhận panel repeat có giá trị variable tương ứng.
- Thử xem panel tại kích thước lớn hơn.
- Kiểm tra có tab/section khác ở giao diện đang dùng không.
- Phân biệt **panel bị xóa/không được provision** với panel chỉ không nằm ở vùng nhìn hiện tại.

### Bước 3 — Kiểm tra các lựa chọn hiển thị trong panel

- Legend có đang ẩn/cô lập series?
- Query A/B/C có bị disable?
- Table có cột bị ẩn?
- Field overrides hoặc transformations có filter fields/rows?
- Display name/alias có khiến hai series trùng tên?
- Hard Min/Max có cắt phần ngoài miền trục?
- Trạng thái No value/Value mappings có làm null nhìn giống 0?

### Bước 4 — Kiểm tra dữ liệu trước/sau transformation

Xem Inspect Data, Query inspector và UI transform editor; ghi lại:

- Có bao nhiêu frames/rows/series?
- Field nào tồn tại, kiểu dữ liệu gì?
- Timestamp gần nhất?
- Series labels/service/region thực tế?
- Value 0, null hay không có series?
- Bước transformation nào khiến field/row biến mất?

### Bước 5 — Chạy query tương đương trong Explore

Dùng đúng nguồn, interval, time range và labels. Cẩn trọng: copy query vào Explore có thể thay mode Instant/Range, step hoặc macro, làm kết quả khác panel. Đối chiếu query đã nội suy ở Query inspector, không chỉ query template chứa variables.

### Bước 6 — Kết luận ở mức bằng chứng

Một kết luận tốt:

> “Panel logs có tồn tại trong row LOGS & TRACES, nhưng row đã thu gọn. Sau khi mở, query Loki trả 128 dòng trong cùng 15 phút. Không có bằng chứng Loki bị mất log từ hiện tượng ban đầu.”

Một kết luận chưa đủ bằng chứng:

> “Không thấy logs, vậy chắc chắn dịch vụ không ghi log.”

---

## 9. Ví dụ Prometheus: 0, missing và series bị ẩn

### 9.1. Query lỗi HTTP

Giả sử ứng dụng export counter `http_requests_total` với labels `service`, `environment`, `status`.

PromQL:

```promql
sum by (service) (
  rate(
    http_requests_total{
      environment="prod",
      service=~"checkout-api|payment-api",
      status=~"5.."
    }[5m]
  )
)
```

Kết quả mong muốn là một hoặc nhiều series biểu diễn **HTTP 5xx requests/second** theo service.

Tình huống:

- Checkout-api có series và giá trị `0.4` req/s.
- Payment-api có series và giá trị `0` req/s.
- Catalog-api không có trong selector nên **không có series được yêu cầu**.

Nếu người dùng chỉ thấy checkout-api:

1. Kiểm tra legend có đang ẩn payment-api không.
2. Kiểm tra Query inspector có trả payment-api series không.
3. Kiểm tra transformation có lọc payment-api không.
4. Nếu raw không có, xem labels/metric availability/time range.
5. Không kết luận “payment-api không tồn tại” chỉ vì panel chỉ vẽ checkout-api.

### 9.2. Dịch vụ chưa từng phát counter lỗi

Một số instrumentation tạo counter `errors_total` **chỉ sau lần lỗi đầu tiên**. Khi chưa từng có lỗi, query selector cho metric đó có thể trả empty vector, **không phải series bằng 0**.

Đây là vấn đề thiết kế instrumentation/dashboard:

- Nên biết exporter có initialize metric với 0 hay không.
- Không coi empty vector là bằng chứng chắc chắn rằng “không có lỗi”.
- Nếu cần chỉ số “0 lỗi”, hãy xác nhận telemetry và mẫu số/counter hiện diện.
- Phép fallback `or vector(0)` có thể làm panel hiện 0 khi không có series; đây là **quyết định xử lý thiếu dữ liệu**, có rủi ro che lỗi ingestion hoặc selector.

Ví dụ fallback minh họa:

```promql
sum(rate(http_requests_total{
  service="checkout-api",status=~"5.."
}[5m]))
or vector(0)
```

**Không sử dụng như mặc định an toàn cho mọi dashboard.** Biểu thức này có thể tạo 0 cả khi metric không tồn tại hoặc query không khớp; cần cơ chế riêng kiểm tra scrape/traffic/telemetry. Nó cũng có thể thay đổi labels của kết quả khi nhánh fallback được dùng, khiến legend/data links không còn định danh service.

### 9.3. `up` giúp gì, không giúp gì?

```promql
up{job="checkout-api"}
```

- `up=1`: lần scrape thành công theo Prometheus.
- `up=0`: lần scrape thất bại.
- Không có series `up`: target có thể không được discovery, bị loại bởi selector, ngoài lookback hoặc không có dữ liệu.

`up=1` **không chứng minh ứng dụng xử lý requests thành công**. Cũng không thể suy ra mọi target kỳ vọng vẫn tồn tại chỉ từ một query `up` có vài series.

### 9.4. Thử phát hiện thiếu series

```promql
absent(up{job="checkout-api"})
```

Biểu thức này có thể trả một vector với giá trị 1 khi **không có series nào khớp** selector được chỉ định, nhưng **không tự liệt kê mọi instance dự kiến**. Muốn biết một instance cụ thể biến mất, cần thông tin kỳ vọng/inventory hoặc selector đúng instance.

Một số query về hiện diện trong khoảng có thể dùng `present_over_time` nếu hệ Prometheus/phiên bản hỗ trợ và mục tiêu phù hợp, nhưng vẫn phải diễn giải theo cửa sổ và series labels. Không dùng công thức “missing=healthy” để loại bỏ cảnh báo mất telemetry.

### 9.5. Giới hạn trục có thể làm spike không thấy

Giả sử p95 latency thực tăng đến 1,5 giây, nhưng Time series panel dùng **Hard Max=1.0 seconds**. Điểm vượt ngưỡng có thể bị cắt; người nhìn biểu đồ tưởng p95 chưa quá 1 giây.

Vấn đề là **axis clipping**, không phải query đã xóa đỉnh. Kiểm tra raw data, Field overrides, hard/soft axis bounds và các transformations. Với dashboard điều tra sự cố, nên tránh cắt cực trị quan trọng mà không có dấu hiệu rõ ràng.

---

## 10. Ví dụ Loki: không nhìn thấy logs ở panel không chứng minh mất log

### 10.1. Query log đúng nguồn và phạm vi

Một query Loki:

```logql
{environment="prod",service="checkout-api"} |= "timeout"
```

Kết quả không có dòng trong 15 phút có ít nhất các khả năng:

- Không có log nào chứa chuỗi “timeout” trong selector/time range.
- Service ghi lỗi dưới dạng `connection deadline exceeded` hoặc trường khác.
- Label `service` khác tên thực trong Loki.
- Log đến muộn, bị drop, rate limited hoặc retention hết.
- Panel/query chọn tenant/data source khác.
- Filter quá hẹp hoặc time range lệch timezone/event timestamps.

**Không kết luận ứng dụng không có lỗi chỉ từ kết quả query “timeout” rỗng.**

### 10.2. LogQL metric query không phải raw log panel

Có thể chuyển logs thành một chuỗi số:

```logql
sum by (service) (
  count_over_time(
    {environment="prod",service="checkout-api"} |= "timeout" [5m]
  )
)
```

Đầu ra là **số dòng log khớp điều kiện trong cửa sổ 5 phút** ở từng thời điểm đánh giá. Không đồng nghĩa số requests lỗi.

Khi thấy một giá trị 0 hoặc series rỗng:

1. Mở Explore/Logs để xem raw lines.
2. Kiểm tra cùng time range và selector.
3. Phân biệt “không có dòng khớp” với “không có stream”.
4. Kiểm tra ingestion/log pipeline nếu nguồn đáng lẽ phải phát heartbeat/log thường xuyên.
5. Không đổi No data thành “0 timeout logs” khi chưa xác minh nguồn vẫn hoạt động.

### 10.3. Dữ liệu bị ẩn trong logs Table

Một Table có thể lấy các log JSON fields:

```json
{
  "service": "checkout-api",
  "level": "error",
  "message": "payment timeout",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736"
}
```

Sau khi transformation chỉ giữ `service`, `level`, `message`, cột `trace_id` không còn hiện. Nếu data link sang Tempo phụ thuộc `trace_id`, liên kết có thể bị hỏng hoặc thiếu thông tin. Hãy giữ field cần thiết cho liên kết hoặc tạo drill-down tới bản ghi đầy đủ, theo khả năng version/panel.

Giấu `trace_id` khỏi giao diện **không bảo đảm raw log an toàn với mọi người dùng**; cần quyền truy cập data source và chính sách xử lý dữ liệu nhạy cảm.

---

## 11. Ví dụ Tempo: không thấy trace khác với request không tồn tại

Tempo thường lưu dữ liệu **tracing** được thu thập theo cơ chế instrument/sampling/collector. Một request có thể có hoặc không có trace hoàn chỉnh trong backend tùy sampling và pipeline.

### 11.1. Những nguyên nhân thường gặp khi không tìm thấy trace

- Ứng dụng chưa instrument hoặc không propagate trace context.
- Sampling không chọn request đó.
- Collector/OTLP export gặp lỗi hoặc queue/drop.
- Trace mới chưa được ingest/index/searchable.
- Trace đã hết retention.
- Truy vấn sai time range, service name, tenant hoặc TraceQL expression.
- User không có quyền với datasource/tenant.
- Link trace ID bị cắt/encode sai hoặc lấy từ hàng log khác.

**Không tìm thấy trace trong Tempo không chứng minh request chưa xảy ra.** Nó chỉ cho biết nguồn tìm kiếm hiện không trả trace thỏa yêu cầu.

### 11.2. Phân biệt UI bị ẩn với trace missing

Nếu một dashboard có panel/row **Traces** đang thu gọn, mở row trước. Nếu dashboard có link sang Tempo:

1. Mở link và kiểm tra URL/trace ID được truyền chính xác.
2. Kiểm tra tenant/datasource và time range.
3. Nếu Tempo báo not found, điều tra sampling/ingestion/retention.
4. So với log có trace ID hoặc exemplar khi có.
5. Không coi lỗi link UI là bằng chứng exporter tracing hỏng.

### 11.3. Trace-to-metrics và metrics-to-traces

Một panel metrics có thể hiện exemplar hoặc data link tới traces nếu telemetry và Grafana đã cấu hình tương ứng. Việc exemplar **không xuất hiện trên chart** có thể do query/range, exemplar storage, sampling, UI option hoặc thiếu dữ liệu, không nên tự đồng nhất với “không có traces”.

Trong điều tra root cause, một trace chậm chỉ là bằng chứng cho **trace đó**; không chứng minh mọi requests chậm như nhau hoặc p95 toàn service. Dùng metrics để định lượng xu hướng, logs để hiểu sự kiện, traces để quan sát đường đi của requests có instrument.

---

## 12. Ví dụ SQL: COUNT = 0 khác GROUP BY không có hàng

Một nguồn SQL báo cáo có bảng `incident_events`:

| occurred_at | service | severity |
| --- | --- | --- |
| 10:00 | checkout-api | warning |
| 10:02 | checkout-api | info |
| 10:05 | payment-api | error |

Muốn đếm lỗi của checkout-api trong time range:

```sql
SELECT COUNT(*) AS error_events
FROM incident_events
WHERE $__timeFilter(occurred_at)
  AND service = 'checkout-api'
  AND severity = 'error';
```

Với nhiều SQL engines thông dụng (ví dụ PostgreSQL), `COUNT(*)` không có `GROUP BY` trả **một hàng với count 0** khi không có bản ghi khớp.

Còn query:

```sql
SELECT service, COUNT(*) AS error_events
FROM incident_events
WHERE $__timeFilter(occurred_at)
  AND severity = 'error'
GROUP BY service
ORDER BY error_events DESC;
```

Nếu không có bản ghi error, nó có thể trả **không hàng nào**. Hai kết quả khác nhau ở tầng SQL, trước khi Grafana chọn visualization.

### Bài học

- **Một hàng có số 0:** Query trả count 0 trên phạm vi truy vấn.
- **Không có hàng:** Query grouping không tạo nhóm nào.
- **Một row bị Filter data by values loại:** Query có thể đã trả row, nhưng transform xóa khỏi output.
- **Một cột bị Organize fields ẩn:** Query đã có cột nhưng visualization không hiện.

Nếu muốn hiển thị service kỳ vọng với count 0, cần có **bảng inventory/danh mục services**, ví dụ LEFT JOIN với tập services chuẩn, và có quyết định rõ cách coalesce null/zero. Không chỉ dùng một mapping UI để tạo các hàng không tồn tại.

### Cảnh báo về dữ liệu nguồn

Một `COUNT(*)=0` trong database không chứng minh log pipeline hoạt động hoặc mọi sự kiện đã được ingest. Nó chỉ phản ánh **những rows hiện có và điều kiện query**. Với dữ liệu batch/late arrival, cần kiểm tra thời điểm cập nhật và completeness của hệ thống báo cáo.

---

## 13. Variables có thể khiến nội dung biến mất mà không báo lỗi

Một dashboard có:

- `environment`: prod/staging.
- `service`: checkout-api/payment-api.
- `region`: ap-southeast-1/eu-west-1.
- `route`: các route templates tương ứng từng service.

Query:

```promql
sum by (route) (
  rate(http_requests_total{
    environment=~"${environment:regex}",
    service=~"${service:regex}",
    region=~"${region:regex}"
  }[$__rate_interval])
)
```

Nếu người dùng chọn một region không có metric tương ứng, query có thể trả rỗng. Nhưng điều đó chưa chứng minh không có traffic toàn service: **bộ lọc hiện tại có thể quá hẹp hoặc sai label**.

### 13.1. Chained variables

Khi `service` đổi, danh sách `route` có thể thay đổi. Nếu biến route giữ một giá trị cũ không hợp lệ, panels có thể đồng loạt `No data`.

Kiểm tra:

1. Variable Query trả những options nào?
2. Giá trị hiện tại có nằm trong options?
3. Variable có được refresh khi biến cha/time range đổi?
4. Multi-value/All có được format đúng trong selector?
5. Một title đang hiển thị text nhưng query dùng value có trùng nghĩa?
6. Query inspector cho biết expression sau nội suy thực sự là gì?

### 13.2. All không phải lúc nào cũng là “mọi dữ liệu”

`All` có thể là một **Custom all value** hoặc danh sách các lựa chọn. Nếu danh sách query variable chỉ chứa những services còn metric hiện diện, một service đã mất telemetry có thể **không còn xuất hiện trong danh sách All**.

Vì vậy, dùng variable được sinh từ telemetry hiện có **không đủ làm inventory đáng tin để tìm missing services**. Cần đối chiếu danh sách dịch vụ kỳ vọng từ deployment/service catalog khi mục tiêu là giám sát mất telemetry.

### 13.3. Repeating panels và filter cùng dùng một biến

Khi `service` vừa điều khiển repeat panels vừa được dùng trong PromQL selectors, cần kiểm tra:

- Mỗi bản lặp gắn service đúng.
- Query trong mỗi bản lặp thực sự nội suy service đó.
- Tiêu đề và data links giữ đúng service/region.
- Số bản lặp thay đổi vì selection, hay query data thay đổi?
- Một bản lặp `No data` có bị nhầm với bản lặp không tồn tại không?

Tách hai câu hỏi: **“Có panel cho service này không?”** và **“Panel đó có series không?”**.

---

## 14. Quyền truy cập và các lỗi liên quan

Một người dùng không thấy panel/trường mà người khác thấy có thể do:

- Xem hai dashboard UID hoặc phiên bản khác nhau.
- Dashboard/folder permission khác nhau.
- Data source/tenant access khác nhau.
- Dashboard được provision/triển khai chưa đồng bộ.
- Một plugin visualization không được cài hoặc không tải được.
- Browser/extension hoặc network policy chặn request.
- Row hoặc selection khác nhau.

Tuy vậy, **Grafana không mặc định ẩn từng panel theo quyền chỉ vì bạn muốn**. Khả năng permission granularity phụ thuộc edition/cấu hình/plugin; đừng tự suy luận rằng một panel không thấy chắc chắn do RBAC.

### 14.1. Query 403 không phải No data

Khi Query inspector trả **403 Forbidden**, vấn đề là **không được phép thực thi truy vấn hoặc đọc nguồn**, không phải “source không có rows”.

Cách xử lý:

- Kiểm tra tổ chức/tenant/datasource và quyền theo quy trình.
- Không tìm cách bỏ qua quyền bằng URL khác hoặc biến `environment`.
- Gửi thông tin lỗi và yêu cầu truy cập đến người sở hữu hệ thống.
- Không ghi nhận “0 errors” khi query bị từ chối.

### 14.2. Ẩn cột không bảo vệ dữ liệu

Field override hoặc transformation ẩn một cột trong Table **không thay thế bảo mật ở backend**. Người dùng có thể có đường truy cập data source khác, hoặc dữ liệu nhạy cảm có thể vẫn nằm trong response. Quyền đọc/query và chính sách xử lý dữ liệu phải được áp dụng ở tầng phù hợp.

### 14.3. Lỗi plugin/visualization

Một visualization plugin lỗi có thể khiến panel trống hoặc hiện error dù data source trả data. Hãy kiểm tra panel error/console theo công cụ được tổ chức cho phép, phiên bản plugin, và thử visualization chuẩn tương đương với cùng query nếu có. Không thay thế query đúng bằng dữ liệu giả chỉ để khắc phục lỗi render.

---

## 15. Thiết kế dashboard để người dùng nhận ra nội dung bị ẩn

Không chỉ cần chẩn đoán tốt; người biên soạn nên **giảm cơ hội nhầm lẫn ngay từ thiết kế**.

### 15.1. Đặt row headings có nghĩa

Tên tốt:

- `HTTP traffic & errors`.
- `Latency by route`.
- `Logs — Loki (expand to inspect)`.
- `Traces — Tempo / exemplar links`.
- `Deployment events`.

Tên yếu như `More`, `Other`, `Details 2` khiến người dùng không biết đang bỏ qua nội dung gì.

Một row thu gọn có thể được người xem hiểu là **nội dung có tồn tại nhưng đang không mở** nếu tên row và chỉ dẫn rõ.

### 15.2. Tách overview và investigation detail

Một bố cục thực dụng:

```text
OVERVIEW — always scannable
  [Traffic] [HTTP 5xx] [p95 latency] [Scrape status]

METRICS DETAILS — expand to investigate
  [Error ratio per route] [Latency p95 per region]

LOGS & TRACES — expand to investigate
  [Loki logs] [Trace links / examples]

DATA QUALITY — visible during incident
  [Last sample age] [Missing targets] [Collector errors]
```

Đặt **chỉ báo chất lượng dữ liệu** ở vị trí dễ nhìn, không giấu toàn bộ freshness/No Data trong một row ít người mở. Nếu dashboard KPI hiển thị số 0 nhưng telemetry hỏng, người trực ca cần thấy tín hiệu đó.

### 15.3. Ghi rõ dấu hiệu “hidden by design”

Khi cố ý dùng Filter fields hoặc Top N:

- Title: `Top 10 routes by 5xx/s`, không phải `All routes`.
- Description: “Chỉ hiển thị 10 routes đứng đầu trong phạm vi time range; xem Table để tìm routes còn lại.”
- Nếu panel dùng transformations để ẩn các cột metadata, cung cấp link đến **bảng chi tiết** khi cần điều tra.
- Nếu một row chứa dữ liệu quan trọng, nêu tên rõ và tránh luôn để collapsed trong workflow khẩn cấp nếu người dùng cần thấy ngay.

### 15.4. Không dùng “No data” làm trạng thái khỏe mạnh

Đặt `No value = Healthy` hoặc dùng fallback 0 hàng loạt có thể che mất dữ liệu nguồn. Thiết kế tốt tách:

1. **Metric nghiệp vụ:** 0 lỗi, p95 thấp...
2. **Telemetry health:** scrape OK, collector functioning, sample age.
3. **Số service/targets kỳ vọng:** inventory, completeness.

Nếu một trong các tầng trên không đáng tin, dashboard cần cho người dùng biết điều kiện đánh giá đã yếu đi.

### 15.5. Hỗ trợ drill-down

Khi một panel overview bị giới hạn bởi Top N hoặc layout:

- Có **Dashboard link / Panel link** sang trang chi tiết.
- Có **Data link** theo service/route/region của dữ liệu được click khi cần.
- Truyền đúng **time range** và dashboard variables.
- Xác minh links khi variable = All, multi-select và khi series labels thiếu.
- Đảm bảo việc mở Loki/Tempo không chỉ tới một màn hình trống vì thiếu time range hoặc trace ID.

---

## 16. Kiểm thử bố cục trước khi publish

Một dashboard có thể “đúng” trên máy tác giả nhưng gây nhầm lẫn trên thiết bị khác. Hãy kiểm thử có kế hoạch.

| Tình huống | Việc cần làm | Kỳ vọng |
| --- | --- | --- |
| Màn hình rộng | Mở dashboard với tất cả rows | Đọc được panels và legend |
| Laptop hẹp | Thu cửa sổ, cuộn dọc/ngang | Không tưởng một panel nằm ngoài viewport là đã mất |
| Row collapsed | Thu row LOGS & TRACES | Có dấu hiệu rõ rằng còn nội dung bên trong |
| Row expanded | Mở row, refresh | Panel hiện đúng, không lỗi do cấu hình |
| Một variable value | `service=checkout-api` | Repeat panel và query khớp |
| Multi-select/All | Chọn 2 services/All | Số bản lặp và legend đúng |
| Legend series hidden | Tạm ẩn payment-api | Dễ bật lại và không diễn giải thành missing |
| Field hidden | Ẩn cột trace_id | Raw data và data links được kiểm thử |
| No data | Chọn filter không có metric | Không tự hiện “Healthy” |
| Missing target | Mất một `up` series | Có đường kiểm tra inventory/target health |
| Backend error | Data source timeout/403 | Không kết luận 0 hay “không lỗi” |
| High cardinality | 100 routes | Top N/Table và bố cục vẫn dùng được |
| Stale sample | Last sample đã cũ | Freshness được phản ánh |
| Dark/light themes | Đổi theme nếu hỗ trợ | Chữ “No data”, legend và controls đọc được |
| Read-only role | Mở bằng quyền phù hợp | Links, panels và errors giải thích được |
| Provisioned revision | Import JSON vào staging | Rows, repeat settings và field configs còn đúng |

**Một lần thử trong panel editor không đủ**. Cần kiểm tra dashboard cuối trong cùng điều kiện người vận hành sẽ sử dụng.

---

## 17. Case study 1 — “Loki bị mất log” nhưng row đang thu gọn

### Bối cảnh

Lúc 14:10, người trực ca báo: “Trong dashboard Checkout Overview không có log lỗi. Có vẻ pipeline Loki hỏng.”

Dashboard có:

- Hàng KPI luôn hiển thị.
- Row `Metrics detail`.
- Row `Logs & traces`.
- Biến `environment=prod`, `service=checkout-api`.
- Time range Last 30 minutes.

### Trình tự xác minh

1. Ghi lại dashboard UID, variables, time range và tên người báo.
2. Tìm row `Logs & traces` trong layout.
3. Phát hiện biểu tượng row ở trạng thái **collapsed**.
4. Mở row và thấy panel Loki Logs.
5. Mở Query inspector: truy vấn đang filter theo prod và checkout-api.
6. Mở Explore với cùng nguồn/time range; thấy các dòng log tương ứng.
7. Kiểm tra panel log có đang giới hạn dòng/điều kiện tìm kiếm cụ thể không.
8. Kết luận: **panel bị che bởi layout**, chưa có bằng chứng Loki hỏng.

### Cải tiến dashboard

- Đổi tên row thành `Logs & traces — mở để điều tra`.
- Đặt một link từ KPI 5xx tới dashboard logs ở khu vực overview.
- Thêm chỉ báo collector health nếu đội cần theo dõi mất log thật.
- Ghi hướng dẫn trong description hoặc runbook ngắn.

**Điểm học:** Việc phát hiện một row collapsed nhanh hơn việc thay Loki query hoặc restart collector; đừng sửa hệ thống khi vấn đề là cách xem.

---

## 18. Case study 2 — Chuỗi payment-api bị ẩn trên legend

### Bối cảnh

Time series `HTTP 5xx by service` có ba đường checkout, payments, catalog. Người dùng vô tình tương tác legend để chỉ giữ checkout. Trong ca trực, họ nói: “Payments không có HTTP 5xx vì đường không hiện.”

### Thực hành chẩn đoán

1. Xác nhận panel có hiển thị và query không lỗi.
2. Kiểm tra legend: các series khác đang mờ/ẩn.
3. Bật lại theo cơ chế UI đang hỗ trợ.
4. Mở Inspect/Query inspector để xem raw series.
5. Chạy query trong Explore ở cùng time range.
6. Nếu có `payment-api` trong raw data, ghi nhận đây là **ẩn hiển thị**, không phải thiếu dữ liệu.
7. Nếu raw không có, điều tra labels, variable selection và telemetry.

### Gợi ý query

```promql
sum by (service) (
  rate(http_requests_total{
    environment="prod",
    service=~"checkout-api|payment-api|catalog-api",
    status=~"5.."
  }[5m])
)
```

Tên panel phải phản ánh rằng query đo **5xx requests/s**, không tự động là tỷ lệ lỗi `%`.

### Bài học

Một đường biểu diễn bị ẩn chỉ nói về **trạng thái hiển thị**. Không nên viết “0 lỗi” trong incident report dựa trên việc đường không được vẽ.

---

## 19. Case study 3 — Trace IDs “biến mất” do transformation

### Bối cảnh

Một Table từ Loki JSON logs từng có cột `trace_id`. Sau khi người khác “dọn giao diện”, bảng chỉ còn:

| time | service | message |
| --- | --- | --- |
| 14:12:03 | checkout-api | payment timeout |

On-call kết luận: “Ứng dụng đã ngừng propagate trace context”.

### Điều tra

1. Query inspector xác nhận Loki vẫn trả log JSON có `trace_id`.
2. Inspect Data/transform editor cho thấy **Organize fields** đang ẩn hoặc Filter fields by name đã loại field này khỏi output.
3. Thử điều chỉnh transformation theo chính sách dashboard.
4. Nếu cần giữ link sang Tempo, bảo đảm field `trace_id` vẫn dùng được ở thời điểm tạo data link.
5. Click link tới Tempo và kiểm tra trace có thể tìm được hay không.
6. Nếu trace không thấy, điều tra sampling/retention/tenant; **đó là câu chuyện khác** với việc cột bị ẩn.

### Bài học

Cấu hình bảng chỉ quyết định **mức thông tin được trình bày**. Việc một field không xuất hiện trên màn hình chưa chứng minh nó không có trong log hoặc ingestion pipeline.

---

## 20. Case study 4 — Repeated panels thiếu một service

### Bối cảnh

Dashboard lặp một panel `p95 latency` theo variable `service`. Ở staging, biến trả checkout-api và payment-api. Ở prod, người trực ca chỉ thấy checkout-api, kết luận payment-api không còn metric.

### Phân tích

Có thể là:

- Biến chỉ được chọn checkout-api.
- Query variable danh sách services chỉ trả những nơi có telemetry hiện diện; payment-api mất khỏi options.
- Chained variable `region` lọc payment-api.
- Repeated panel payment-api nằm trong row thu gọn hoặc sâu phía dưới.
- Panel template chưa cấu hình repeat đúng.
- Payment-api panel vẫn tồn tại nhưng query trả No data.

### Quy trình

1. Kiểm tra variable `service` trong prod, cả options và selected values.
2. Kiểm tra repeat config và layout/rows.
3. Tìm panel payment-api, nếu có, xem query riêng.
4. Nếu không có trong danh sách variable, kiểm tra service inventory; đừng dùng danh sách metrics hiện có làm bằng chứng service không tồn tại.
5. Xác nhận exporter, scrape và labels của payment-api bằng Explore/Prometheus.
6. Ghi kết luận rõ: **“Panel chưa được tạo từ selection”** khác **“Panel có nhưng query rỗng”**.

---

## 21. Case study 5 — Số 0 giả do fallback

### Bối cảnh

Một dashboard hiện `HTTP 5xx = 0 req/s` ngay cả khi Prometheus không còn nhận metrics của checkout-api. Query được cấu hình:

```promql
sum(rate(http_requests_total{
  service="checkout-api",status=~"5.."
}[5m])) or vector(0)
```

### Rủi ro

Khi không có series phù hợp, nhánh `vector(0)` làm dashboard hiện 0, trông như không có lỗi. Nhưng **không có telemetry không phải một phép đo tỷ lệ lỗi bằng 0**.

### Cách cải thiện

- Giữ metric KPI lỗi theo công thức có giải thích về trường hợp empty vector.
- Tạo panel riêng cho **scrape status/target availability**.
- So expected services/targets với series hiện diện nếu cần detect target missing.
- Nếu buộc fallback 0 do yêu cầu sản phẩm, phải ghi chú chính xác và có cảnh báo riêng về mất dữ liệu.
- Kiểm tra live case khi series mất để biết dashboard không che sự cố.

### Bài học

Một **giá trị 0 do fallback** là một quyết định trong query, không phải bằng chứng rằng nguồn đã quan sát 0 lỗi. Đây là ví dụ quan trọng về nội dung không tồn tại bị **trình bày giống dữ liệu hợp lệ**.

---

## 22. Những lỗi thường gặp và cách xử lý nhanh

| Triệu chứng | Nguyên nhân có thể | Hành động ưu tiên |
| --- | --- | --- |
| Đồng nghiệp thấy panel, mình không thấy | Row collapsed, viewport khác, URL/dashboard khác | Mở row, cuộn, so dashboard UID |
| Panel lặp không xuất hiện | Variable không chọn giá trị, repeat config, row collapsed | Xem variables và Repeat by variable |
| Chart còn một series | Legend ẩn các series khác | Kiểm tra legend và Query inspector |
| Table thiếu cột | Field overrides, Organize/Filter fields | So query response với output transformations |
| Chart có No data | Filter/time/query/transform hoặc source chưa có series | Query inspector + Explore |
| Stat hiện 0 dù scraper hỏng | Query fallback `or vector(0)` | Kiểm tra query và scrape health |
| Row mở nhưng panel quá nhỏ | Layout kích thước thấp, legend lấn chart | Mở rộng panel / inspect data |
| Series bị cắt đỉnh | Hard Max quá thấp | Xem raw values và axis bounds |
| Mất series sau khi chọn All | Regex/variables/cardinality/query mode | Xem query sau nội suy |
| Table trống sau transformation | Filter conditions loại hết rows | Tạm tắt transform để so |
| Query bị lỗi 403 | Permission/tenant/datasource | Xử lý quyền theo chính sách |
| Error “plugin unavailable” | Visualization plugin không hoạt động | Kiểm tra plugin/phiên bản |
| Tempo không thấy trace | Sampling/retention/time range/link | Kiểm tra trace ID, source, thời gian |
| Loki không có “timeout” | Selector/filter quá hẹp hoặc ingestion | Tìm raw logs theo service trước |
| SQL GROUP BY không trả rows | Không có nhóm khớp | Phân biệt với COUNT(*)=0 |
| Metric có mẫu cũ | Last not null/retention/lookback | Kiểm tra timestamp cuối và freshness |
| Sau import dashboard mất một section | JSON/layout/provisioning khác phiên bản | So dashboard revision, review rows/panels |
| Không thấy cả data lẫn error | Layout hay client/renderer lỗi | Kiểm tra panel presence, Query inspector và UI |

---

## 23. Bài tập thực hành có hướng dẫn

### Bài thực hành A — Tìm panel bị che

**Chuẩn bị:** Tạo dashboard có hai rows, trong đó row `Logs & traces` chứa panel LogQL cho checkout-api. Đặt row ở trạng thái collapsed nếu UI hỗ trợ.

**Nhiệm vụ:**

1. Chụp lại trạng thái chỉ thấy tên row, không thấy log panel.
2. Mở row.
3. Xác nhận panel có data source và LogQL đúng.
4. Chạy query tương tự trong Explore.
5. Viết nhận định phân biệt **bị che bởi row** và **query không có logs**.

**Kết quả mong đợi:** Người học không tuyên bố Loki rỗng chỉ vì panel nằm sau một row chưa mở.

### Bài thực hành B — Ẩn một series qua legend

**Chuẩn bị:** Time series có ít nhất hai series metric theo service:

```promql
sum by (service) (
  rate(http_requests_total{
    service=~"checkout-api|payment-api"
  }[5m])
)
```

**Nhiệm vụ:**

1. Ghi lại số series từ Inspect/Explore.
2. Dùng legend để tạm ẩn một đường nếu visualization hỗ trợ.
3. Ghi chú thay đổi trên màn hình.
4. Bật lại series và so raw response.
5. Kết luận liệu query có bị thay đổi không.

**Kết quả mong đợi:** Hiểu rõ lựa chọn hiển thị không bằng missing telemetry.

### Bài thực hành C — Lọc một cột rồi khôi phục

**Chuẩn bị:** Table có các fields `service`, `error_ratio`, `trace_id` từ query/log data.

**Nhiệm vụ:**

1. Xem Inspect Data và ghi schema.
2. Cấu hình transformation/field hide để tạm bỏ cột trace ID.
3. So output với query response.
4. Khôi phục field theo UI/version.
5. Kiểm tra data link sang Tempo còn đúng không.

**Kết quả mong đợi:** Biết cột đã biến mất ở lớp **transformation/visualization**, không phải upstream instrumentation.

### Bài thực hành D — 0, null, empty, error

Tạo một Table hoặc một nhóm panels có dữ liệu giả định:

| Test | Dạng input | Kết quả cần phân biệt |
| --- | --- | --- |
| `zero` | numeric 0 | Giá trị hợp lệ bằng 0 |
| `null` | row có field null | Thiếu giá trị |
| `empty` | query không trả row | Kết quả rỗng |
| `error` | lỗi datasource/query | Không thể đọc kết quả |
| `stale` | mẫu cuối cũ | Giá trị không còn mới |
| `hidden` | field bị ẩn có chủ đích | Có dữ liệu nhưng không được hiển thị |

Nhiệm vụ là đặt nhãn có ý nghĩa, không coi cả sáu là `0` hoặc “Healthy”.

### Bài thực hành E — Repeating panels và biến service

1. Tạo biến `service` từ danh sách được kiểm soát.
2. Tạo một panel `up` hoặc p95 theo service.
3. Bật repeat nếu UI hỗ trợ.
4. Thử một service, hai services và All.
5. Ghi số panels thực sự được hiển thị và số series trong mỗi panel.
6. Thử một lựa chọn service không có telemetry; so panel presence với No data.
7. Đưa một bản lặp vào row collapsed nếu layout hỗ trợ và quan sát khác biệt.

**Kết quả mong đợi:** Phân biệt **động học bố cục** với **trạng thái dữ liệu**.

---

## 24. Bài tập tự kiểm tra

### Câu 1 — Hàng thu gọn

Một dashboard có row `Logs & traces` đang collapsed. Người xem không thấy panel Loki và nói “hôm nay không có log”.

**Hỏi:** Điều gì đã được chứng minh? Bước đầu tiên nên làm gì?

### Câu 2 — Legend

Một Time series có query trả ba services. Người dùng chỉ nhìn thấy checkout-api vì đã tắt hai series còn lại trên legend.

**Hỏi:** Có đủ căn cứ nói payment-api không có dữ liệu không?

### Câu 3 — Giá trị bằng 0

Prometheus trả series `error_rate=0` và `up=1` cho một instance.

**Hỏi:** Có thể kết luận toàn bộ ứng dụng không có lỗi và đang khỏe mạnh tuyệt đối không?

### Câu 4 — Query rỗng

PromQL selector `service="checkout-api",region="eu-west-1"` trả empty vector. Người trực ca cho rằng checkout-api đã ngừng hoạt động.

**Hỏi:** Những khả năng nào cần kiểm tra?

### Câu 5 — Fallback

Query dùng `sum(rate(errors_total[5m])) or vector(0)`.

**Hỏi:** Vì sao số 0 trên dashboard có thể không an toàn?

### Câu 6 — Table thiếu field

Query JSON logs có `trace_id`, nhưng Table đã cấu hình Filter fields by name chỉ giữ `time` và `message`.

**Hỏi:** Tracing có nhất thiết bị tắt không? Tìm nguyên nhân ở lớp nào?

### Câu 7 — Repeated panel

Dashboard lặp panel theo biến `service`; hiện chỉ chọn checkout-api.

**Hỏi:** Việc không có panel payment-api chứng minh điều gì?

### Câu 8 — Null và No data

Một SQL query trả một row `error_ratio=null` do mẫu số bằng 0; một query GROUP BY khác không trả row.

**Hỏi:** Có nên hiển thị cả hai thành 0% lỗi không?

### Câu 9 — Query lỗi

Query inspector báo `403 Forbidden` nhưng panel hiện trống.

**Hỏi:** Có thể suy ra nguồn không lưu dữ liệu không? Cần làm gì?

### Câu 10 — Data freshness

Stat hiển thị `queue_depth=0` từ mẫu gần nhất lúc 10:00, nhưng hiện tại đã 10:30.

**Hỏi:** Có thể báo “hàng đợi rỗng ở thời điểm hiện tại” không?

### Câu 11 — Tempo

Một trace ID trong log không tìm được trong Tempo, nhưng log có request timestamp.

**Hỏi:** Những điều kiện nào có thể khiến trace không được tìm thấy mà request vẫn tồn tại?

### Câu 12 — Responsive layout

Hai người mở cùng dashboard, một người thấy panel `Deployment events` ngay trên cùng, người kia phải cuộn rất xa.

**Hỏi:** Tình huống này có nhất thiết là mất panel không?

### Câu 13 — Transformations

Query inspector trả 12 series, nhưng output panel chỉ còn 3 series sau bước Filter data by values.

**Hỏi:** Kết luận chính xác là gì? Cách xác minh?

### Câu 14 — Top N

Panel chỉ hiển thị Top 10 routes theo số lỗi, nhưng người xem kết luận “toàn service có đúng 10 routes”.

**Hỏi:** Cách sửa title/description và thiết kế drill-down?

### Câu 15 — Inventory

Dashboard variable `service` được tạo từ danh sách metric hiện có. Khi một service mất scrape, nó không còn trong lựa chọn All.

**Hỏi:** Vì sao đây là rủi ro cho dashboard monitoring?

### Câu 16 — Logs metric query

LogQL `count_over_time(... |= "timeout" [5m])` không trả series.

**Hỏi:** Có thể báo “không có HTTP errors” không? Vì sao?

### Câu 17 — Quyền truy cập

Người A mở panel được, người B gặp lỗi data source access.

**Hỏi:** Tại sao không thể giải quyết bằng việc thay biến dashboard hoặc ẩn panel?

### Câu 18 — Kết luận incident

Bạn phát hiện row collapsed, query Prometheus chạy bình thường, nhưng một series vẫn không thấy vì field override. Hãy viết một kết luận ngắn **không suy diễn nguồn mất dữ liệu**.

### Đáp án tham khảo

1. **Chỉ chứng minh chưa nhìn thấy panel.** Mở row rồi kiểm tra panel/query; chưa đủ chứng cứ Loki không có logs.
2. **Không.** Query có thể vẫn trả đủ ba series; kiểm tra legend, data frames và raw response.
3. **Không.** `up=1` chỉ cho biết scrape thành công; `error_rate=0` phản ánh query/cửa sổ hiện tại. Cần kiểm tra telemetry completeness và nhiều SLI khác.
4. Xem labels, region filter, biến dashboard, time range, datasource/tenant, instrumentation, scrape và retention; empty vector không tự chứng minh service tắt.
5. `vector(0)` có thể hiện 0 khi metric thiếu hoặc selector không khớp, làm mất telemetry trông như không có lỗi. Cần kiểm tra scrape/expected targets riêng.
6. **Không.** Field bị loại tại transformation/visualization; kiểm tra raw log và output sau filter. Việc có trace ID không tự chứng minh trace đã vào Tempo.
7. Chỉ chứng minh repeat selection hiện không yêu cầu panel payment-api; không chứng minh thiếu metric. Kiểm tra variable và repeat config.
8. **Không.** Null là không tính được từ row có mặt; GROUP BY không trả row là tập kết quả rỗng. 0% là giá trị có nghĩa riêng.
9. **Không.** 403 là lỗi quyền hoặc truy cập. Cần kiểm tra role, tenant, datasource theo chính sách, không gán giá trị 0.
10. **Không.** Mẫu đã 30 phút, có thể stale. Cần xem last-sample age và telemetry health.
11. Sampling, ingestion delay/drop, retention, tenant, time range, query/TraceQL, trace ID hoặc quyền có thể khiến không thấy trace. Không chứng minh request không xảy ra.
12. **Không.** Responsive/row/viewport có thể khiến panel nằm ở vị trí khác. Cuộn, mở rows và kiểm tra dashboard identity.
13. Dữ liệu có ở query nhưng bị transformation giảm còn 3 series. So Query inspector với Inspect Data và bật/tắt transformation để xác minh.
14. Ghi **“Top 10 routes theo 5xx/s”**, nêu filter/time range và thêm Table/Explore link để xem những routes còn lại.
15. Danh sách từ metric hiện diện không đại diện chắc chắn cho service inventory; service mất telemetry có thể **biến mất khỏi options**, khiến dashboard che sự cố cần phát hiện.
16. **Không.** Đếm dòng log timeout khác HTTP error requests, và query rỗng có thể do selectors/time/ingestion. Cần xem logs raw và request metrics.
17. Quyền nằm ở backend/data source/dashboard policy; biến và layout không cấp quyền hoặc bảo vệ dữ liệu. Cần giải quyết permission hợp lệ.
18. Ví dụ: **“Panel nằm trong row thu gọn và một series đang bị ẩn theo cấu hình hiển thị. Query inspector vẫn trả series cho thời gian đã chọn; chưa có bằng chứng Prometheus mất telemetry.”**

---

## 25. Checklist kiểm tra trước khi kết luận “không có dữ liệu”

- [ ] Đã kiểm tra **row đang thu gọn, tab/section, cuộn trang và kích thước viewport**.
- [ ] Đã xác nhận panel **tồn tại**, không bị đổi dashboard UID hoặc xóa trong revision.
- [ ] Với repeated panels/rows, đã kiểm tra **selected variables** và repeat config.
- [ ] Đã xem **legend** và các series có đang bị ẩn/cô lập không.
- [ ] Đã kiểm tra query A/B/C có bị disable không.
- [ ] Đã xem **Field overrides** và các columns/series có bị ẩn không.
- [ ] Đã kiểm tra **Transformations** trước/sau bước filter/join/reduce.
- [ ] Đã xác minh trục/scale không **cắt cực trị** ngoài miền Y.
- [ ] Đã ghi time range, timezone, refresh, service, region, environment và data source UID.
- [ ] Đã phân biệt **0, null, No data, stale data và query error**.
- [ ] Đã mở **Query inspector** và kiểm tra request/response thật.
- [ ] Đã kiểm tra **Inspect Data** và biết đang xem raw hay transformed data.
- [ ] Đã đối chiếu bằng **Explore** cùng query/time range.
- [ ] Không dùng fallback 0 hoặc No value “Healthy” để che missing telemetry.
- [ ] Đã xem labels, scrape health, ingestion, retention và source/tenant khi response rỗng.
- [ ] Với Tempo, đã cân nhắc sampling, trace ID, ingestion và retention.
- [ ] Với Loki, đã phân biệt stream/log lines với HTTP requests.
- [ ] Đã đối chiếu service inventory khi cần phát hiện targets biến mất.
- [ ] Đã kiểm tra quyền và lỗi datasource trước khi kết luận nguồn không lưu dữ liệu.
- [ ] Dashboard có tên rows rõ, liên kết drill-down và mô tả Top N/filtered views.
- [ ] Đã thử dashboard trên laptop, màn hình rộng và các selections single/multi/All.
- [ ] Kết luận incident có ghi **lớp đã kiểm tra** và bằng chứng, không chỉ mô tả hình vẽ.

---

## 26. Tổng kết và tài liệu đọc thêm

**Bố cục linh hoạt làm dashboard dễ sử dụng hơn nhưng có thể che nội dung có chủ đích.** Một row thu gọn, một panel được repeat theo biến, một field bị transformation lọc hoặc một series bị ẩn trên legend đều có thể khiến người dùng nghĩ dữ liệu đã biến mất. Tuy vậy, **có dữ liệu trong query không đồng nghĩa tất cả sẽ được vẽ**, và **query trả rỗng không đồng nghĩa hệ thống không có hoạt động hay lỗi**.

Để kết luận đáng tin cậy, hãy kiểm tra theo thứ tự:

**Bố cục → panel/series visibility → transformations → query/response → data source/ingestion → chất lượng dữ liệu và quyền truy cập.**

Trong hệ thống observability, “không thấy tín hiệu” thường chính là một thông tin cần điều tra: nó có thể do thiết kế giao diện, do query filter, do collector bị lỗi hoặc do dữ liệu thực sự không xuất hiện. **Chỉ kết luận sau khi phân biệt được các trường hợp đó.**

Tài liệu Grafana và hệ sinh thái để tra cứu trên phiên bản đang triển khai:

- [Grafana — Build dashboards](https://grafana.com/docs/grafana/latest/dashboards/build-dashboards/)
- [Grafana — Panels and visualizations](https://grafana.com/docs/grafana/latest/panels-visualizations/)
- [Grafana — Configure field overrides](https://grafana.com/docs/grafana/latest/panels-visualizations/configure-overrides/)
- [Grafana — Transform data](https://grafana.com/docs/grafana/latest/panels-visualizations/query-transform-data/transform-data/)
- [Grafana — Variables](https://grafana.com/docs/grafana/latest/dashboards/variables/)
- [Grafana — Time series visualization](https://grafana.com/docs/grafana/latest/panels-visualizations/visualizations/time-series/)
- [Grafana — Table visualization](https://grafana.com/docs/grafana/latest/panels-visualizations/visualizations/table/)
- [Grafana — Explore](https://grafana.com/docs/grafana/latest/explore/)
- [Grafana — Data links](https://grafana.com/docs/grafana/latest/panels-visualizations/configure-data-links/)
- [Prometheus — Querying operators](https://prometheus.io/docs/prometheus/latest/querying/operators/)
- [Prometheus — Querying functions](https://prometheus.io/docs/prometheus/latest/querying/functions/)
- [Grafana Loki — LogQL](https://grafana.com/docs/loki/latest/query/)
- [Grafana Tempo — TraceQL](https://grafana.com/docs/tempo/latest/traceql/)
