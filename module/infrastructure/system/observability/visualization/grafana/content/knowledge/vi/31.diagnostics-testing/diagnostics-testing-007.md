# Dùng panel inspector để xem dữ liệu, yêu cầu, thống kê và lỗi

## Mục tiêu bài học

Một dashboard Grafana cho `checkout-api` đột nhiên hiển thị error ratio bằng 0%, trong khi on-call nhận cảnh báo 5xx tăng. Panel không hiện lỗi rõ ràng. Người xem có thể nghĩ Prometheus không có lỗi, query sai, dashboard dùng nhầm environment hoặc phép transformation đã loại mất series. Nếu chỉ nhìn biểu đồ, các khả năng này rất khó phân biệt.

**Panel inspector** giúp mở lớp thông tin phía sau panel: dữ liệu mà panel đang dùng, cấu trúc data frame, các thống kê truy vấn, request gửi tới datasource và lỗi trả về. Nhờ đó, người vận hành có thể đi từ “panel trông bất thường” đến một giả thuyết có thể kiểm chứng.

Bài thuộc chương **Chẩn đoán và kiểm thử** của module `OBSERVABILITY_VISUALIZATION_GRAFANA`. Module tập trung thiết kế dashboard để truy vấn và trực quan hóa metrics, logs và traces từ Prometheus, Loki, Tempo hoặc nguồn tương thích; sử dụng Explore, panels, variables, transformations, liên kết tín hiệu, phân quyền và provisioning để phân tích sự cố hệ thống.

Sau bài học, bạn có thể:

1. Mở panel inspector trên dashboard và xác định đúng panel, query/refId và datasource.
2. Phân biệt Panel inspector, Query inspector, Query editor, Explore và Dashboard JSON.
3. Đọc data frames, fields, labels, timestamps, values, null và dữ liệu sau transformations.
4. Dùng Stats để xem các chỉ số thực thi và kích thước kết quả mà Grafana/plugin cung cấp.
5. Dùng Query/Request view để kiểm tra query đã được interpolate, time range, interval, max data points và request parameters.
6. Đọc JSON representation để chẩn đoán shape và metadata của dữ liệu.
7. Phân biệt query error, empty result, zero, stale, partial data và lỗi render.
8. Đối chiếu kết quả Prometheus, Loki, Tempo và SQL với panel đang hiển thị.
9. Xác định transformations hoặc field options có làm thay đổi cách đọc dữ liệu không.
10. Thu thập bằng chứng chẩn đoán có thể tái hiện mà không làm lộ credentials hoặc dữ liệu nhạy cảm.

> **Nguyên tắc:** Panel inspector cho biết panel đang nhận và xử lý dữ liệu thế nào. Nó không tự chứng minh metric đúng về nghiệp vụ, datasource khỏe toàn diện hay ứng dụng không có lỗi. Hãy kết hợp inspector với query semantics, telemetry pipeline và quyền truy cập thực tế.

---

## 1. Panel inspector giải quyết câu hỏi nào?

### 1.1. Nhìn panel chỉ là nhìn lớp trình bày

Một Time series panel có thể vẽ một đường màu xanh. Đường đó được tạo từ nhiều bước:

1. Dashboard variables được thay vào query.
2. Grafana gửi request tới datasource.
3. Datasource thực thi query và trả response.
4. Plugin chuyển response thành data frames.
5. Grafana áp dụng transformations nếu có.
6. Field configuration áp dụng unit, mapping, thresholds, overrides.
7. Visualization render đường, tooltip và legend.

Một lỗi ở bất kỳ bước nào có thể khiến kết quả nhìn sai. Ví dụ:
- Query đúng nhưng variable chọn nhầm `staging`.
- Response có ba series nhưng transformation chỉ giữ một.
- Dữ liệu có null nhưng No value mapping hiển thị như zero.
- Field trả milliseconds nhưng unit được đặt thành seconds.
- Query trả dữ liệu cũ nhưng panel vẫn có một giá trị cuối.
- Query thành công nhưng viewer không được phép mở data link sang Loki.

Panel inspector giúp kiểm tra một phần lớn các lớp này.

### 1.2. Khi nào nên mở inspector?

Mở inspector khi:
- Panel trống hoặc hiển thị No data.
- Một Stat khác với giá trị trong Explore.
- Series hoặc labels biến mất.
- Bảng có số hàng bất thường.
- Threshold/Unit có vẻ không đúng.
- Query chậm hoặc timeout.
- Panel sau transformation cho kết quả khác dự kiến.
- Người dùng khác thấy kết quả khác.
- Cần chứng minh thay đổi dashboard làm query/request khác đi.

### 1.3. Những gì inspector không làm

Panel inspector không:
- Sửa instrumentation hoặc tự tạo metric.
- Xác nhận SLI/SLO có định nghĩa đúng.
- Cấp thêm quyền datasource.
- Khôi phục logs/traces đã hết retention.
- Chứng minh không có sự cố chỉ vì query không có kết quả.
- Thay thế kiểm thử end-to-end của dashboard.
- Thay thế backend metrics/logs của Prometheus/Loki/Tempo.

Nó là công cụ quan sát **một panel trong một ngữ cảnh cụ thể**: datasource, time range, variables, viewer, Grafana version và trạng thái dữ liệu tại lúc kiểm tra.

---

## 2. Phân biệt Panel inspector, Query inspector và các công cụ liên quan

Tên menu và cách bố trí có thể thay đổi giữa các Grafana versions. Thông thường, người dùng mở menu panel (dấu ba chấm) rồi chọn **Inspect** hoặc một hành động inspector tương ứng. Bên trong có thể thấy các tab như Data, Stats, JSON và Query; một số phiên bản gọi hoặc tổ chức chúng hơi khác.

### 2.1. Panel inspector

Panel inspector là giao diện kiểm tra panel cụ thể. Nó giúp xem:
- Data frame hoặc bảng kết quả.
- Thống kê liên quan tới dữ liệu/query.
- JSON representation của kết quả.
- Query/request đã được gửi hoặc thông tin truy vấn.

Một số phiên bản gom Query inspector thành tab trong panel inspector; một số workflow mở query inspector riêng. Hãy đọc nhãn trong phiên bản đang chạy.

### 2.2. Query inspector

Query inspector tập trung vào request/response của truy vấn:
- Query model được gửi tới datasource.
- Request parameters sau khi Grafana xử lý.
- Response hoặc lỗi trả về.
- Timing/stats mà datasource plugin cung cấp.
- Một số metadata hữu ích cho debug.

Nó trả lời câu hỏi: **“Grafana đã hỏi datasource điều gì, và datasource trả lại gì?”**

### 2.3. Query editor

Query editor là nơi viết/chỉnh query:
- PromQL cho Prometheus.
- LogQL cho Loki.
- TraceQL hoặc truy vấn tương ứng cho Tempo.
- SQL cho datasource cơ sở dữ liệu.

Query editor hỗ trợ thử nghiệm query, nhưng việc nhìn thấy biểu thức trong editor chưa chứng minh request runtime được gửi đúng. Variables, macros, interval và time range có thể được interpolate khi chạy.

### 2.4. Explore

Explore là không gian điều tra độc lập:
- Chạy truy vấn mới.
- Thay time range/filters.
- So sánh các queries.
- Mở logs và traces.
- Khám phá dữ liệu không có sẵn trong dashboard.

Explore giúp điều tra sâu hơn; Panel inspector giúp hiểu vì sao **panel cụ thể** hiển thị như hiện tại.

### 2.5. Dashboard JSON

Dashboard JSON mô tả cấu hình dashboard/panel: UID, panel IDs, datasource references, targets, transformations, field options, links và layout. Nó không phải JSON response data mà panel inspector hiển thị.

| Công cụ | Câu hỏi chính | Dùng khi |
| --- | --- | --- |
| Panel inspector | Panel đang nhận/render dữ liệu thế nào? | Panel bất thường |
| Query inspector | Request/response runtime là gì? | Query sai, chậm hoặc lỗi |
| Query editor | Biểu thức truy vấn cần viết/thử ra sao? | Sửa PromQL/LogQL/TraceQL/SQL |
| Explore | Có thể điều tra thêm ở datasource không? | Drill-down, so sánh tín hiệu |
| Dashboard JSON | Cấu hình panel được khai báo thế nào? | Review/provisioning/Dashboard as code |

---

## 3. Mở inspector theo một quy trình có thể tái hiện

### 3.1. Cố định ngữ cảnh trước

Trước khi mở inspector, ghi:
- Dashboard title và UID.
- Panel title và panel ID nếu có.
- Grafana version và datasource plugin version khi cần.
- Người xem/role (Viewer, Editor hoặc role tùy chỉnh).
- Environment/service/cluster variables.
- Time range và timezone.
- Thời điểm kiểm tra.
- Panel đang ở trạng thái Loading, No data, Error hay có số liệu.

Nếu người khác không biết ngữ cảnh này, họ khó tái hiện request.

### 3.2. Mở panel inspector

Quy trình thông dụng:

1. Mở dashboard và chọn đúng panel.
2. Mở menu panel (thường là dấu ba chấm).
3. Chọn **Inspect**.
4. Chọn tab Data, Stats, JSON hoặc Query phù hợp.
5. Giữ nguyên time range và variables ban đầu.
6. Ghi lại điều quan sát được trước khi thay query.
7. Nếu cần so sánh, mở Query editor/Explore trong cùng điều kiện.
8. Đóng inspector và xác nhận dashboard không bị thay đổi ngoài ý muốn.

Tên hành động có thể khác theo phiên bản, quyền hoặc loại panel. Nếu không thấy Inspect, kiểm tra role và tài liệu phiên bản triển khai; đừng mặc định người dùng thiếu quyền query.

### 3.3. Xác nhận đúng panel và đúng query

Một panel có thể chứa nhiều queries (A, B, C...), expressions hoặc mixed datasources. Trước khi đọc kết quả:
- Xác định refId nào đang được xem.
- Ghi datasource của từng query.
- Kiểm tra query có bị disable/ẩn không.
- Xác định query nào tạo frame đang được visualization sử dụng.
- Nếu panel có nhiều targets, không quy mọi lỗi cho query A.

Ví dụ panel error ratio có:
- Query A: 5xx rate.
- Query B: total request rate.
- Expression C: A/B.

Nếu Stat sai, cần kiểm tra cả A, B và C. Chỉ mở kết quả A không đủ.

### 3.4. Kiểm tra bằng viewer identity

Một Editor có thể xem Query inspector hoặc dữ liệu mà Viewer không có quyền. Khi điều tra lỗi người dùng báo:
- Test bằng tài khoản/role tương đương.
- Không yêu cầu chia sẻ password/token.
- Ghi rõ lỗi chỉ xảy ra với viewer hay mọi role.
- Kiểm tra datasource/tenant authorization riêng.

### 3.5. Lưu bằng chứng an toàn

Có thể ghi lại:
- Screenshot đã che dữ liệu nhạy cảm.
- Query đã loại credentials và identifiers không cần thiết.
- Thống kê timing/rows/frames.
- Error message đã rà soát.
- Dashboard UID/panel ID và time range.

Không đính kèm raw logs, request headers, tokens, cookies hoặc customer identifiers vào ticket/chat nếu chưa được phép.

---

## 4. Tab Data: đọc data frames, fields và values

### 4.1. Data tab cho biết điều gì?

Tab Data thường hiển thị kết quả dữ liệu mà panel nhận được dưới dạng bảng/data frames. Nó giúp xác định:
- Bao nhiêu frames/series được trả về.
- Tên fields và kiểu dữ liệu.
- Timestamps và values.
- Labels/metadata gắn với series.
- Null hoặc missing values.
- Dữ liệu trước/sau transformations nếu phiên bản hỗ trợ chuyển đổi chế độ xem.

Đây là một trong những nơi quan trọng nhất để chẩn đoán panel “vẽ sai”.

### 4.2. Data frame là gì?

Grafana dùng mô hình **data frame** để chuẩn hóa kết quả từ nhiều loại datasource. Một frame có schema gồm fields; mỗi field có thể có:
- Name.
- Type (time, number, string, boolean...).
- Values.
- Labels/config metadata.
- Unit hoặc display information tùy nguồn/field config.

Ví dụ kết quả đã chuẩn hóa từ Prometheus có thể biểu diễn:

| Time | Value | status_class |
| --- | ---: | --- |
| 10:00:00 | 120 | 2xx |
| 10:00:15 | 125 | 2xx |
| 10:00:00 | 3 | 5xx |
| 10:00:15 | 8 | 5xx |

Cách Grafana tổ chức series/labels trong frames có thể khác giữa plugin/version. Ví dụ này chỉ diễn giải khái niệm, không khẳng định mọi Prometheus response đều có đúng ba cột như bảng.

### 4.3. Đọc số frames và số fields

Nếu dự kiến có ba status classes nhưng inspector chỉ có hai frames:
- Selector có bỏ mất một status?
- Metric chưa tạo series khi giá trị bằng zero?
- Query aggregate mất label?
- Một series không có samples trong time range?
- Datasource trả partial result?

Nếu có 200 frames trong khi dự kiến 5:
- Query selector quá rộng?
- Label cardinality tăng?
- Variable `All` được chọn?
- Query không aggregate đúng?
- Một transformation tạo nhiều frames?

Không chỉ nhìn tổng số frames; phải xem labels của từng frame.

### 4.4. Phân biệt labels và fields

Với Prometheus, một series thường có labels như:
- `service_name="checkout-api"`
- `environment="production"`
- `status_class="5xx"`
- `instance="10.0.0.12:8080"`

Các labels có thể xuất hiện như metadata hoặc được chuyển thành fields qua transformations. Nếu Table thiếu cột service, có thể label vẫn tồn tại nhưng chưa được chuyển thành field.

Trước khi sửa query, kiểm tra data frame/labels để biết thông tin đã mất ở backend hay chỉ chưa được trình bày.

### 4.5. Null, zero và missing series

Ba trạng thái này có ý nghĩa khác nhau:

| Trạng thái | Ý nghĩa | Cách chẩn đoán |
| --- | --- | --- |
| Giá trị `0` | Có sample với giá trị bằng zero | Kiểm tra timestamp và query |
| `null`/empty field | Không có value ở vị trí đó hoặc phép transform tạo null | Kiểm tra frame, alignment và source |
| Không có series | Không có frame/series tương ứng trong kết quả | Kiểm tra selector, instrumentation, scrape và time range |

Một panel hiển thị `0` không chứng minh query trả zero; có thể No value mapping/transform đã thay empty thành zero. Hãy xem dữ liệu thực trong inspector.

### 4.6. Kiểm tra timestamps và freshness

Với một Stat panel:
- Last value có timestamp mới không?
- Sample cuối cách thời điểm hiện tại bao lâu?
- Có khoảng trống trong chuỗi không?
- Time range có đúng timezone không?
- Query có trả points ngoài khoảng mong muốn không?

Một giá trị `0.2%` từ 20 phút trước có thể không phản ánh tình trạng hiện tại. Cần đối chiếu sample timestamp với scrape/ingestion cadence và yêu cầu freshness.

### 4.7. Dữ liệu trước và sau transformations

Một số giao diện/phiên bản cho phép xem raw data hoặc bật/tắt **Apply transformations** trong inspector. Khi có tùy chọn đó:
- Raw result giúp biết datasource trả gì.
- Transformed result cho biết panel xử lý frame thế nào trước khi render.
- So sánh hai chế độ để tìm bước làm mất field/rows hoặc đổi giá trị.

Không mặc định mọi Grafana version đều có cùng checkbox/nhãn. Nếu không có, dùng Inspect Data/Query và kiểm tra transformations trong panel editor.

### 4.8. Download CSV: hữu ích nhưng cần thận trọng

Export CSV có thể giúp:
- So sánh values bằng spreadsheet/script.
- Chia sẻ một mẫu dữ liệu đã làm sạch.
- Kiểm tra sort/order và null values.

Nhưng file có thể chứa nhiều dòng/labels hơn những gì người dùng nhìn thấy trên panel. Trước khi tải hoặc gửi:
- Kiểm tra quyền dữ liệu.
- Loại bỏ identifiers/secrets.
- Xác định export raw hay transformed.
- Giới hạn khoảng thời gian/số dòng.
- Lưu ở kho được phê duyệt.

---

## 5. Tab Stats: đọc kích thước và thời gian xử lý

### 5.1. Stats có thể cho biết gì?

Tùy Grafana version và datasource plugin, Stats có thể hiển thị một số thông tin như:
- Thời gian thực thi query.
- Số data frames.
- Số rows/fields/points.
- Kích thước response hoặc dữ liệu.
- Thời gian xử lý/transfer nếu plugin cung cấp.
- Số queries/refIds hoặc thống kê riêng theo datasource.

Không phải mọi trường đều xuất hiện cho mọi datasource. Hãy phân biệt **số liệu Grafana/plugin báo** với **tổng chi phí backend**.

### 5.2. Thời gian query không đồng nghĩa thời gian dashboard

Ví dụ:
- Prometheus trả response trong 250 ms.
- Grafana transformations mất thêm 300 ms.
- Browser render một Table 50.000 rows mất 1.2 giây.
- Dashboard có 10 panels chạy song song, chờ panel chậm nhất mới ổn định.

Nếu chỉ nhìn query time, có thể bỏ qua bottleneck ở transformations, network và rendering.

### 5.3. Số rows/points/frames

Các số này giúp nhận biết:
- Một query trả nhiều dữ liệu bất thường.
- Cardinality tăng.
- Table đang nhận quá nhiều records.
- Một query range trả độ phân giải cao hơn dự kiến.
- Join/merge tạo nhiều rows.
- Consumer có nhiều series hơn source dự kiến.

Một con số lớn không tự động là lỗi; cần so với mục tiêu dashboard và baseline.

### 5.4. Response size và payload

Nếu có kích thước response:
- So trước/sau thay đổi query.
- So single-service với All services.
- So range 15 phút với 24 giờ.
- Kiểm tra data frames chứa metadata/labels dư thừa.
- Xem liệu source query đã aggregate đúng hay chưa.

Không đồng nhất response size trong inspector với bytes backend đã scan. Ví dụ Loki có thể quét nhiều chunks nhưng chỉ trả ít log lines sau filtering.

### 5.5. Dùng Stats để xác định hướng tối ưu

| Dấu hiệu | Giả thuyết | Bước tiếp theo |
| --- | --- | --- |
| Query duration cao, points ít | Backend query tốn chi phí hoặc queue | Kiểm tra query, datasource/backend metrics |
| Query duration thấp, rows rất nhiều | Response lớn, frontend nặng | Giảm cardinality/rows, phân trang hoặc drill-down |
| Nhiều frames bất thường | Selector/labels rộng | Kiểm tra variables và aggregation |
| Data size tăng mạnh sau PR | Query/transform scope rộng hơn | So diff và data frame |
| Query nhanh nhưng panel chậm | Transform/render bottleneck | Đo browser và giảm UI work |
| Một query chậm hơn hẳn | Datasource/tenant/selector riêng | So request và backend logs |

### 5.6. Baseline phải cùng điều kiện

Để so Stats trước/sau:
- Cùng dashboard version hoặc ghi rõ version khác.
- Cùng Grafana/plugin/backend version.
- Cùng datasource/tenant.
- Cùng time range và timezone.
- Cùng variables.
- Cùng max data points/interval/refresh.
- Cùng viewer role.
- Phân biệt cold cache và warm cache.
- Lặp lại nhiều lần.

Nếu thay time range cùng lúc thay query, không thể biết thay đổi nào làm timing tăng.

---

## 6. Tab JSON: đọc cấu trúc kết quả

### 6.1. JSON trong inspector là gì?

Tab JSON trong panel inspector thường cung cấp JSON representation của data/result mà panel đang sử dụng. Cấu trúc cụ thể tùy version/plugin và trạng thái transformations.

Nó khác:
- **Dashboard JSON:** cấu hình dashboard.
- **Query request JSON:** request model gửi datasource.
- **Datasource raw response:** response gốc theo giao thức/plugin.
- **Panel result JSON:** dữ liệu đã chuẩn hóa mà inspector đang hiển thị.

Đọc nhãn tab và nội dung thực tế trước khi kết luận JSON đang biểu diễn lớp nào.

### 6.2. Các thành phần nên tìm

Khi xem JSON representation của data frame, tìm:
- Frame name.
- Fields.
- Field types.
- Values.
- Labels.
- Metadata.
- RefId nếu có.
- Config/unit/display information khi được biểu diễn.

Ví dụ giản lược:

~~~json
{
  "name": "http_requests",
  "refId": "A",
  "fields": [
    {
      "name": "Time",
      "type": "time",
      "values": ["2026-12-08T10:00:00Z", "2026-12-08T10:00:15Z"]
    },
    {
      "name": "Value",
      "type": "number",
      "values": [120, 125],
      "labels": {
        "status_class": "2xx",
        "service_name": "checkout-api"
      }
    }
  ]
}
~~~

Đây là JSON minh họa cho cách nghĩ về frame, không phải cam kết exact serialization của Grafana hiện tại. Cấu trúc field values/labels có thể khác.

### 6.3. Dùng JSON để tìm field bị mất

Ví dụ Table panel không còn cột `service_name`:
1. Mở JSON ở source/raw view nếu có.
2. Tìm labels/metadata có chứa `service_name`.
3. Xem JSON sau transformations nếu có thể.
4. Nếu field còn ở raw nhưng mất ở transformed result, xem transformation.
5. Nếu raw result không có label, kiểm tra PromQL aggregation hoặc datasource response.

### 6.4. JSON lớn và dữ liệu nhạy cảm

Một JSON frame có thể chứa hàng nghìn values, labels hoặc log messages. Không copy toàn bộ vào issue chỉ để chứng minh một lỗi. Hãy:
- Trích đoạn nhỏ nhất đủ tái hiện.
- Redact secrets/PII.
- Ghi time range/UID/refId.
- Giữ bản gốc ở kho bảo mật nếu policy yêu cầu.
- Không paste raw datasource credentials hoặc auth headers.

---

## 7. Tab Query: request, interpolation và response

### 7.1. Vì sao query trong editor khác request runtime?

Query editor có thể hiển thị:

~~~promql
sum(rate(http_requests_total{service_name=~"$service"}[$__rate_interval]))
~~~

Nhưng request runtime còn phụ thuộc:
- Variable `$service` được thay bằng giá trị nào.
- `$__rate_interval` được tính ra bao nhiêu.
- Time range `from` và `to`.
- Step/interval.
- Max data points.
- Query type (instant/range).
- Datasource UID.
- RefId.
- Format/legend options.
- Plugin-specific request parameters.

Do đó, query text trong editor chưa đủ để tái hiện lỗi.

### 7.2. Kiểm tra datasource và refId

Trong query/request view:
- Xác định datasource name/type/UID.
- Kiểm tra query A/B/C có phải query bạn đang điều tra.
- Xác nhận mixed datasource nếu panel dùng nhiều nguồn.
- Xác định expression/refId nào phụ thuộc query khác.
- Xem target có bị disable/hide không.

Ví dụ panel có Prometheus A và Loki B; lỗi của Loki không có nghĩa Prometheus A cũng thất bại.

### 7.3. Kiểm tra time range và timezone

Một request range query có thể chứa start/end và interval. Hãy xác nhận:
- `from`/`to` đúng mốc sự cố.
- Absolute hay relative range.
- Timezone đang được hiển thị và cách quy đổi.
- Query step không quá thưa hoặc quá dày.
- Time range không vượt retention.
- Có khác biệt giữa browser time và datasource evaluation time không.

Nếu một link `Last 1 hour` được mở sau 30 phút, request runtime sẽ có cửa sổ khác.

### 7.4. Kiểm tra interval và max data points

Grafana có thể chọn query interval dựa trên time range, panel width, max data points, min interval và datasource behavior. Một thay đổi kích thước panel hoặc viewport có thể ảnh hưởng resolution.

Nếu panel không thấy spike:
- Xem request step.
- Xem source samples có đủ dày không.
- Kiểm tra downsampling/aggregation.
- Thử một range ngắn hơn trong staging/Explore.
- Không tự tăng points vô hạn nếu backend query đã nặng.

### 7.5. Variables và All

Nếu panel trả quá nhiều series:
- Kiểm tra `$service`, `$environment`, `$cluster`.
- Xem giá trị đã interpolate trong request.
- Kiểm tra `All` có thành regex rộng hoặc selector bỏ filter không.
- Kiểm tra multi-value format và escape.
- Xác nhận viewer được phép xem phạm vi đã chọn.

Variable là bộ lọc truy vấn/giao diện, không phải data-level authorization.

### 7.6. Response và query error

Query inspector có thể cho biết response hoặc error message do datasource/plugin trả về. Hãy phân loại:
- Query syntax error.
- Datasource timeout/unavailable.
- Permission denied/tenant mismatch.
- Invalid variable/interpolation.
- Empty result thành công.
- Partial response/warning.
- Transformation error sau khi query đã thành công.

Đừng gộp tất cả thành “Grafana lỗi”; cần xác định lỗi ở lớp nào.

### 7.7. Query request có thể chứa thông tin nhạy cảm

Trước khi chia sẻ query JSON:
- Xóa auth headers/cookies/tokens.
- Kiểm tra SQL literals, customer IDs, tenant names.
- Rà soát URLs và trace IDs.
- Không gửi request body chứa dữ liệu nhạy cảm qua kênh không được duyệt.
- Dùng test data hoặc sanitized query nếu có thể.
## 8. Phân loại trạng thái và lỗi trước khi sửa query

### 8.1. Sáu trạng thái dễ bị nhầm

| Trạng thái | Điều quan sát được | Điều cần xác minh |
| --- | --- | --- |
| **Có dữ liệu** | Có frames/values | Timestamp, unit, scope và freshness |
| **Zero hợp lệ** | Có sample số bằng zero | Raw frame có zero tại timestamp đó không |
| **No data/empty** | Query thành công nhưng không có series/rows | Selector, time range, ingestion và coverage |
| **Stale** | Có value nhưng sample cuối quá cũ | Last sample timestamp, scrape/ingest delay |
| **Partial** | Một phần queries/targets/series có kết quả | Warning, missing instances, backend response |
| **Query error** | Datasource/plugin trả lỗi | Request, permission, syntax, timeout, backend |

Không có một cách render duy nhất cho mọi panel. Empty result có thể được panel hiển thị No data, N/A hoặc một thông điệp tùy cấu hình.

### 8.2. Zero không đồng nghĩa No data

Ví dụ:
- `http_requests_total` rate trả `0` ở một thời điểm có traffic pipeline hoạt động: có thể là zero hợp lệ.
- Query không trả series do target không scrape được: không có bằng chứng zero.
- Query trả null do join thiếu field: không phải zero.
- Stat có No value mapping thành `0`: có thể che empty result.

Trong inspector, kiểm tra raw data frames và timestamps trước khi nhìn màu threshold.

### 8.3. Stale data

Một panel có thể tiếp tục hiển thị giá trị cuối:
- Scrape target đã down.
- Remote write chậm.
- Logs/traces ingestion bị trễ.
- Query range có sample cũ trong khoảng thời gian.
- Transform dùng Last non-null.

Hãy so thời điểm sample cuối với thời điểm kiểm tra. `Last updated` của dashboard hoặc thời điểm refresh không nhất thiết là timestamp của sample.

### 8.4. Partial data

Một panel mixed datasource hoặc multi-query có thể có:
- Query A thành công.
- Query B timeout.
- Query C trả partial result.
- Một số instances không có samples.

Nếu Stat dùng expression A/B, kết quả có thể rỗng hoặc sai dù một query thành công. Kiểm tra từng refId, không chỉ message tổng của panel.

### 8.5. Query error khác transformation error

- **Query error:** request tới datasource không thành công hoặc datasource trả lỗi.
- **Transformation error:** query có thể đã trả dữ liệu nhưng thao tác Join/Reduce/Organize fields không xử lý được shape.
- **Render/config error:** frame có dữ liệu nhưng visualization/field option/plugin không hiển thị đúng.

Tách đúng lớp giúp tránh sửa query khi nguyên nhân nằm ở transformation hoặc visualization.

### 8.6. Loading và timeout

Loading kéo dài có thể do:
- Query queue/backend execution.
- Datasource/network timeout.
- Query trả response lớn.
- Transformation nặng.
- Panel plugin render chậm.
- Dashboard có nhiều panels/refresh dồn dập.

Inspector có thể cho dấu hiệu, nhưng cần đối chiếu logs/metrics của Grafana và datasource để biết chính xác.

---

## 9. Chẩn đoán Prometheus bằng panel inspector

### 9.1. Kiểm tra PromQL đã được chạy

Ví dụ query editor:

~~~promql
sum by (status_class) (
  rate(http_requests_total{
    service_name=~"$service",
    environment=~"$environment"
  }[$__rate_interval])
)
~~~

Trong request/query view, xác minh:
- Giá trị `$service` thực tế.
- Giá trị `$environment`.
- `$__rate_interval` sau interpolation.
- Time range và step.
- Datasource UID/type.
- RefId.
- Range query hay instant query.

Nếu query runtime chọn `staging` trong khi dashboard title ghi production, lỗi nằm ở context/variable, không nhất thiết ở PromQL.

### 9.2. Kiểm tra số series và labels

Trong Data/JSON:
- Có bao nhiêu series?
- Labels nào còn sau `sum by`?
- Có `service_name`, `environment`, `status_class` như dự kiến không?
- `instance` có còn không, có gây cardinality không?
- Có series bị loại vì label selector không?

Ví dụ:

~~~promql
sum by (status_class) (
  rate(http_requests_total{service_name="checkout-api"}[5m])
)
~~~

Query này chủ ý giữ `status_class`, đồng thời aggregate bỏ các labels khác. Nếu panel cần breakdown theo instance, không thể lấy lại `instance` sau aggregation.

### 9.3. Query trả empty vector

Các bước:
1. Kiểm tra time range và timezone.
2. Kiểm tra variables đã interpolate.
3. Mở Explore với cùng datasource, query và khoảng thời gian.
4. Kiểm tra metric name và labels thực tế.
5. Kiểm tra target `up` hoặc scrape health nếu có quyền.
6. Kiểm tra metric có được tạo trước lần đầu có event không.
7. Kiểm tra retention và remote-write delay.
8. Xác nhận query không aggregate hoặc filter mất toàn bộ series.

Không tự thêm `or vector(0)` trước khi xác định empty result có nghĩa gì. Fallback zero có thể phù hợp một số metric, nhưng có thể tạo false healthy nếu telemetry mất.

### 9.4. Query trả quá nhiều series

Nếu Data/Stats cho thấy frames/points tăng:
- Kiểm tra variable `All`.
- Xem label selector có bỏ service/environment không.
- Xem query có group by high-cardinality labels không.
- Xem time range và step.
- Giảm labels hoặc aggregate theo dimensions cần thiết.
- Dùng drill-down dashboard để xem instance-level khi cần.

Không xóa labels quan trọng nếu chúng cần để phân tích nguyên nhân.

### 9.5. Histogram và quantile

Nếu dashboard hiển thị p95:
- Xác định metric histogram và bucket labels.
- Kiểm tra `le` buckets có mặt trong raw result nếu dùng classic histogram.
- Kiểm tra query `histogram_quantile` được áp dụng trên rate bucket phù hợp.
- Xác nhận unit là seconds hay milliseconds.
- Không lấy average của p95 theo instance để kết luận p95 toàn service.

Ví dụ minh họa classic histogram:

~~~promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_request_duration_seconds_bucket{
      service_name="checkout-api"
    }[5m])
  )
)
~~~

Inspector giúp kiểm tra frame/result và request parameters, nhưng tính đúng của quantile vẫn cần reviewer hiểu metric schema.

### 9.6. So sánh panel với Explore

Để so sánh công bằng:
- Dùng cùng datasource UID.
- Copy query đã interpolate nếu có thể.
- Giữ cùng absolute time range.
- Giữ step/interval tương đương.
- Giữ variables và filters.
- So raw result trước transformations.
- Sau đó so panel result sau transformations.

Nếu Explore đúng mà panel sai, tập trung vào interpolation, transformations, field options và panel-specific overrides.

---

## 10. Chẩn đoán Loki Logs và LogQL

### 10.1. Query runtime khác query text

Ví dụ:

~~~logql
{service_name="checkout-api", environment="production"} |= "timeout"
~~~

Kiểm tra:
- Datasource Loki đúng tenant.
- Labels có đúng tên/value.
- Time range và timezone.
- Query type là logs hay metric query.
- Limit/max lines và sort direction.
- Filter pipeline có đúng chuỗi cần tìm không.
- Request có bị cắt do limit không.

### 10.2. Không có log line không nhất thiết là lỗi

Một Logs panel rỗng có thể do:
- Không có log phù hợp filter.
- Service/environment sai.
- Ingestion chậm.
- Retention hết.
- Tenant không đúng.
- User không có quyền.
- Query error hoặc timeout.

Inspector/Query inspector cần được đọc cùng error message và request context.

### 10.3. Kiểm tra raw log fields

Trong Data/JSON:
- Timestamp có đúng không?
- Log line có message không?
- Labels/structured metadata có còn không?
- Trace ID có được parse/extract không?
- JSON parsing có tạo fields đúng không?
- Dòng log có bị truncate bởi limit hoặc UI không?

Nếu Table panel sau transformation không có `trace_id`, kiểm tra raw frame trước. Nếu raw log không chứa trace ID thì cần kiểm tra instrumentation/log pipeline.

### 10.4. Log query và metric query không giống nhau

Logs query trả log entries; metric query như `count_over_time` trả series số. Một panel metric có thể đếm errors nhưng không chứa message, stack trace hay Trace ID để dựng lại raw log.

Ví dụ:

~~~logql
sum by (level) (
  count_over_time(
    {service_name="checkout-api"} |= "error" [5m]
  )
)
~~~

Nếu inspector chỉ có numeric values theo thời gian, đó có thể là kết quả đúng của metric query, không phải lỗi mất log lines.

### 10.5. Kiểm tra giới hạn và chi phí query

Nếu panel chậm:
- Xem query range và limit.
- Kiểm tra selector có đủ label filters.
- Kiểm tra parser/regex filters.
- Xem query có quét lượng log lớn không.
- Xem số streams và số entries trả về.
- So sánh thời gian backend và kích thước response.

Inspector có thể hiển thị số rows/response size nhưng không nhất thiết cho biết toàn bộ bytes/chunks Loki đã scan. Cần đối chiếu Loki query frontend/backend metrics nếu cần.

### 10.6. Bảo vệ dữ liệu log khi xuất

Log entries có thể chứa:
- Email/customer ID.
- URL query parameters.
- Request/response payload.
- Authorization headers.
- Session IDs.
- Stack traces chứa đường dẫn nội bộ.

Không tải CSV/JSON rồi gửi nguyên trạng khi chưa rà soát. Inspector không tự redaction.

---

## 11. Chẩn đoán Tempo traces

### 11.1. Xác định query type và phạm vi

Tempo datasource có thể phục vụ TraceQL search, trace lookup theo Trace ID và các workflow liên kết. Kiểm tra:
- Datasource UID/tenant.
- Trace ID được truyền đúng.
- Time range/search filters.
- Service/resource attributes.
- Limit và loại query.
- Quyền viewer.
- Sampling/retention/ingestion delay.

### 11.2. Trace không tìm thấy không chứng minh request không xảy ra

Nguyên nhân có thể:
- Trace không được sample.
- SDK/collector không export.
- Propagation làm mất context.
- Tempo chưa nhận dữ liệu.
- Trace đã hết retention.
- Search filter sai attribute.
- Trace ID sai định dạng.
- Viewer thiếu quyền/tenant.

Cần đối chiếu metrics và logs; không kết luận “request chưa chạy” chỉ vì TraceQL không trả kết quả.

### 11.3. Kiểm tra span data

Khi inspector hiển thị kết quả dạng frames/metadata, xem:
- Trace ID.
- Span ID/parent span.
- Service/resource name.
- Operation name.
- Start time/duration.
- Span status.
- Events/attributes nếu query trả về.
- Link sang logs/metrics nếu được cấu hình.

Một trace search result có thể không chứa toàn bộ span tree. Khi cần, mở trace detail view theo Trace ID và kiểm tra quyền.

### 11.4. Kiểm tra data links

Nếu từ Loki log nhấp sang Tempo:
- Trace ID có đúng không?
- Link có truyền datasource UID đúng không?
- Environment/tenant có được giữ?
- Time context có phù hợp không?
- Người xem có quyền Tempo không?

Link hỏng có thể là lỗi mapping hoặc permission, không phải Trace ID sai.

### 11.5. Sampling và thống kê

Không dùng số trace search results để thay thế request count nếu tracing sampling đang bật. Inspector giúp xác nhận kết quả query và giới hạn trả về; sampling policy cần được đọc ở pipeline/SDK/collector/backend.

---

## 12. Chẩn đoán SQL và datasource tương thích

### 12.1. Query thành công nhưng panel vẫn sai

Với SQL datasource, kiểm tra:
- Query request/parameters sau interpolation.
- Column names và data types.
- Timestamp timezone.
- Time column có được alias đúng theo yêu cầu plugin không.
- Numeric fields có null/string ngoài dự kiến không.
- Sort order và row limit.
- Transformations sau query.

Ví dụ query minh họa:

~~~sql
SELECT
  event_time AS time,
  service_name,
  COUNT(*) AS error_count
FROM application_events
WHERE event_time >= $__timeFrom()
  AND event_time <= $__timeTo()
  AND service_name = 'checkout-api'
GROUP BY event_time, service_name
ORDER BY time;
~~~

Macro/time syntax phụ thuộc datasource plugin và SQL dialect. Hãy kiểm tra query runtime thay vì sao chép ví dụ mà không điều chỉnh.

### 12.2. Kiểu dữ liệu và timezone

Một cột `event_time` trả string thay vì timestamp có thể khiến panel không nhận diện đúng trục thời gian. Một cột count trả decimal/string có thể làm Reduce/threshold xử lý không như mong đợi.

Kiểm tra raw frames và kiểu field trước khi thay visualization.

### 12.3. Row limits và pagination

Một bảng hiển thị 100 rows có thể do query limit, datasource cap hoặc panel/export settings. Đừng kết luận chỉ có 100 events trong database. Kiểm tra:
- SQL `LIMIT`.
- Datasource/plugin maximum rows.
- Pagination.
- Time range.
- Inspector row count.
- Query plan/backend logs nếu có quyền.

### 12.4. Không paste dữ liệu production nhạy cảm vào công cụ công khai

Query request/response có thể chứa literals, customer identifiers hoặc row values. Khi tạo issue:
- Dùng schema/table giả lập.
- Redact data.
- Chỉ giữ query structure đủ tái hiện.
- Dùng staging dataset khi có thể.

---

## 13. Kiểm tra transformations bằng cách so raw và transformed data

### 13.1. Vì sao cần bước này?

Panel có thể query đúng nhưng transformation làm kết quả thay đổi. Ví dụ:
- Filter data by values loại mất 5xx.
- Reduce chọn Mean thay vì Last.
- Join by field nhân đôi rows.
- Organize fields bỏ cột cần thiết.
- Replace null with zero tạo false healthy.
- Convert field type làm string thành number hoặc ngược lại.

### 13.2. Quy trình kiểm tra

1. Mở inspector Data.
2. Xem raw result nếu có tùy chọn.
3. Ghi số frames/rows/fields.
4. Bật chế độ Apply transformations nếu phiên bản có hỗ trợ hoặc xem pipeline trong editor.
5. Xem transformed result.
6. Xác định transformation đầu tiên làm thay đổi shape/value.
7. So từng bước trong editor bằng cách disable/enable tạm thời trên bản test.
8. Xác minh kết quả sau sửa với cùng time range.
9. Khôi phục các thiết lập không liên quan.

### 13.3. Filter transformations

Nếu một Table thiếu service:
- Raw frame có field/label service không?
- Filter fields by name có bỏ cột không?
- Filter data by values có loại rows không?
- Variable có làm query trả ít dữ liệu hơn không?
- Filter đang áp dụng trước hay sau Join?

Đừng thêm field giả để che vấn đề nếu query đã bỏ mất dimension.

### 13.4. Reduce transformations

Một Stat có thể hiển thị 0.3 trong khi Time series tại điểm cuối là 0.8:
- Reduce method có là Mean thay vì Last?
- Có đang dùng Last non-null?
- Có nhiều series và calculation chọn một series không?
- Time range có khác?
- Data frame có null?
- Unit/decimal formatting có đổi cách đọc?

Inspector data giúp thấy các values; panel options cho biết phép reduce.

### 13.5. Join và calculation

Nếu join hai query A/B:
- Khóa join có duy nhất?
- Timestamps có align?
- Có row bị nhân đôi?
- Missing series tạo null hay row bị loại?
- Calculation xử lý denominator zero thế nào?
- Đơn vị A/B có tương thích?

Đối chiếu một vài timestamp với query trực tiếp trước khi tin Stat cuối cùng.

### 13.6. Transformations không phải security boundary

Ẩn cột hoặc filter row trong panel không đảm bảo dữ liệu đã bị loại khỏi datasource response. Nếu viewer không được phép xem raw values, cần giới hạn ở backend/datasource/tenant trước khi dữ liệu tới browser.

---

## 14. Từ inspector tới sửa lỗi: quy trình điều tra có thứ tự

### 14.1. Quy trình 8 bước

1. **Ghi triệu chứng:** panel title, UID, ID, viewer, time range, variables.
2. **Mở Data:** xác nhận frame/fields/values có hay không.
3. **Mở Query:** xác nhận datasource, refId, request và interpolation.
4. **Mở Stats:** xem query timing, rows/frames/points và payload nếu có.
5. **Mở JSON:** xem metadata/field types khi shape bất thường.
6. **Phân loại:** query, datasource, permission, transformation, visualization hay freshness.
7. **Đối chiếu:** Explore/backend metrics/logs hoặc panel khác trong cùng điều kiện.
8. **Sửa và retest:** chỉ thay đúng lớp nguyên nhân, rồi kiểm tra viewer và các states liên quan.

### 14.2. Ma trận triệu chứng → hướng điều tra

| Triệu chứng | Data | Query | Stats | Hướng ưu tiên |
| --- | --- | --- | --- | --- |
| Panel No data | Empty frame? | Query thành công? | Rows/frames 0? | Selector/time/ingestion |
| Stat bằng 0 đáng ngờ | Raw value zero hay null? | Fallback/selector? | Có points? | Mapping/No data semantics |
| Panel chậm | Frames/rows nhiều? | Request range rộng? | Duration/payload? | Backend vs frontend |
| Thiếu series | Labels/frames thiếu? | Group by/selector? | Frame count giảm? | Query/schema/telemetry |
| Table thiếu cột | Raw field có không? | Labels trả về? | Fields count? | Transformation/field config |
| Query timeout | Response có không? | Datasource/refId? | Timing? | Backend/queue/timeout |
| Explore khác panel | Raw frames khác? | Interpolation/time/step? | Response sizes? | Context/transform |
| Chỉ Viewer lỗi | Có frame? | Access denied? | Query execution? | RBAC/datasource/tenant |

### 14.3. Đừng thay nhiều thứ cùng lúc

Nếu đồng thời:
- Đổi query.
- Đổi variable default.
- Đổi time range.
- Đổi transformation.
- Đổi unit.

thì khi panel hết lỗi, không biết thay đổi nào sửa đúng nguyên nhân. Trên staging, thay từng nhóm có mục tiêu và giữ bằng chứng trước/sau.

### 14.4. Khi nào cần escalation?

Escalate cho datasource/platform owner khi:
- Query trực tiếp cũng timeout.
- Nhiều dashboards cùng datasource bị lỗi.
- Datasource permission/tenant mapping không rõ.
- Prometheus scrape/remote-write có vấn đề.
- Loki ingestion/query frontend có dấu hiệu lỗi.
- Tempo search/retention/collector gặp sự cố.
- Inspector không có đủ backend metrics để kết luận.

Khi báo, gửi query đã redacted, time range, datasource type/UID đã được phép chia sẻ, error code và request correlation ID nếu có.


---

## 15. Dùng inspector để đánh giá hiệu năng panel

### 15.1. Tách thời gian ở từng lớp

Một panel mất 4 giây để hiện có thể gồm:
- 2.5 giây backend query.
- 300 ms Grafana/plugin xử lý response.
- 700 ms transformations.
- 500 ms browser render.

Các con số chỉ minh họa. Panel inspector/Query inspector có thể cung cấp một số thời gian nhưng không nhất thiết đo toàn bộ chuỗi. Cần ghép với browser performance và datasource metrics khi cần.

### 15.2. Đọc query timing

Nếu timing cao:
- So query trực tiếp ở Explore.
- Xác nhận datasource/tenant.
- Kiểm tra time range, step, interval và max data points.
- Kiểm tra selector/aggregation/cardinality.
- Xem backend query queue/load.
- Phân biệt cold cache và warm cache.

Không tăng timeout trước khi biết vì sao query chậm. Tăng timeout có thể chỉ khiến người dùng chờ lâu hơn và che query kém hiệu quả.

### 15.3. Đọc số lượng data frames/rows/points

Dấu hiệu:
- Frames tăng bất ngờ: query selector rộng hoặc labels mới.
- Rows tăng: query trả nhiều events hoặc Join tạo nhân bản.
- Points tăng: time range dài hoặc step quá nhỏ.
- Fields tăng: transformation chuyển labels thành cột hoặc query thêm metadata.

So với baseline và mục tiêu visualization. Một Table cần 50 rows có thể chậm nếu nhận 100.000 rows dù query backend chạy nhanh.

### 15.4. Payload và browser render

Khi response lớn:
- Giảm dimensions không cần thiết.
- Dùng aggregation tại datasource/backend.
- Dùng query riêng cho drill-down chi tiết.
- Giới hạn rows/points có chủ đích.
- Chia panel theo câu hỏi vận hành.
- Tránh transformation Join trên frames rất lớn khi có thể xử lý ở backend.

Không giảm resolution tới mức bỏ lỡ spike hoặc làm sai p95/SLI.

### 15.5. So sánh trước/sau một cách công bằng

| Điều kiện | Cần giữ cố định |
| --- | --- |
| Dashboard | Cùng UID/version hoặc ghi rõ khác biệt |
| Panel | Cùng panel ID/query purpose |
| Datasource | Cùng UID/type/tenant |
| Time | Cùng absolute range và timezone |
| Variables | Cùng service/environment/cluster |
| Query options | Cùng step/max data points/min interval |
| Cache | Ghi cold/warm, TTL nếu biết |
| Viewer | Cùng role/permissions |
| Client | Cùng browser, viewport và zoom |
| Backend | Ghi version/load khác biệt nếu có |

Lặp lại nhiều lần, ghi median/p95 nếu công cụ đo hỗ trợ. Một lần refresh đơn lẻ không đủ để kết luận.

### 15.6. Khi Stats không đủ

Panel inspector không phải profiler toàn hệ thống. Nếu query nhanh trong inspector nhưng dashboard vẫn chậm, kiểm tra:
- Grafana server logs/metrics.
- Datasource backend metrics.
- Browser devtools performance/network.
- Số panels và refresh schedule.
- Plugin render performance.
- Transformations và payload size.
- Network latency giữa Grafana và datasource.

---

## 16. Data links, annotations và liên kết tín hiệu trong chẩn đoán

### 16.1. Inspector giúp kiểm tra dữ liệu trước khi mở link

Khi một series có link sang dashboard khác, Loki hoặc Tempo, trước tiên xác nhận frame có:
- Service/environment đúng.
- Trace ID hoặc span ID.
- Timestamp.
- Datasource context.
- Labels mà link cần dùng.

Nếu field không tồn tại trong frame, link có thể không được tạo đúng.

### 16.2. Kiểm tra URL interpolation

Với data link:
- Kiểm tra template variables.
- Xác nhận value được encode đúng.
- Kiểm tra time range được truyền theo cách phù hợp.
- Kiểm tra datasource UID/tenant đích.
- Không đưa token/password vào URL.
- Kiểm tra người nhận có quyền destination.

Không chỉ xem link có màu/hover; hãy mở link trên staging với context test.

### 16.3. Annotations và mốc thời gian

Một annotation deploy có thể giúp giải thích spike. Khi inspector cho thấy timestamp bất thường:
- Kiểm tra timezone.
- Xem annotation query/source.
- Đối chiếu event timestamp với metric sample.
- Kiểm tra dashboard range có bao phủ event không.
- Xác định annotation là dữ liệu backend hay text được nhập thủ công.

### 16.4. Cross-signal không tự đảm bảo correlation

Metric, log và trace có thể dùng tên service/attributes khác nhau. Nếu link mở sai:
- So label `service_name` với resource attribute `service.name`.
- Kiểm tra trace ID trong log.
- Kiểm tra datasource UID.
- Kiểm tra tenant/environment.
- Xác minh propagation và instrumentation.

Inspector chỉ xác nhận panel frame có field/value nào; pipeline correlation cần kiểm tra ở các nguồn telemetry.

---

## 17. Quyền truy cập và an toàn dữ liệu khi dùng inspector

### 17.1. Inspector không vượt qua quyền datasource

Người dùng mở được dashboard nhưng query có thể bị datasource authorization từ chối. Tùy Grafana edition/role và cấu hình:
- Viewer có thể xem panel nhưng không có quyền Explore.
- Một số data sources yêu cầu quyền/tenant riêng.
- Mixed queries có thể thành công một phần.
- Link tới Tempo/Loki có thể bị Access denied.

Hãy ghi role khi chẩn đoán; không dùng token cá nhân của admin để “xác nhận” mọi viewer đều có thể truy cập.

### 17.2. Query JSON có thể tiết lộ cấu trúc nội bộ

Request có thể chứa:
- Internal datasource URLs.
- Tenant identifiers.
- Database/schema names.
- Labels/service topology.
- SQL query text.
- Trace IDs hoặc customer IDs.
- Các headers/parameters tùy plugin.

Trước khi gửi inspector output ra ngoài team, redaction theo policy.

### 17.3. Raw data và export có thể nhạy cảm hơn visualization

Một Table chỉ hiển thị 5 cột, nhưng Data/JSON/CSV có thể có thêm fields hoặc nhiều rows. Không mặc định nội dung trong inspector đã được UI redaction.

Nguyên tắc:
- Chỉ mở dữ liệu cần cho nhiệm vụ.
- Không paste raw frames vào public issue.
- Dùng sample đã sanitize.
- Hạn chế time range/rows.
- Lưu bằng chứng trong hệ thống được phân quyền.

### 17.4. Không coi transformations là cơ chế bảo mật

Filter/Organize fields có thể ẩn cột trong panel, nhưng không bảo đảm field chưa được trả tới browser. Nếu viewer không được phép xem field, hãy giới hạn tại datasource/backend/tenant hoặc pipeline dữ liệu.

### 17.5. Không ghi credentials vào bằng chứng

Không chụp/copy:
- Authorization headers.
- Session cookies.
- API tokens.
- Datasource passwords.
- Secrets trong query parameters.

Nếu một lỗi yêu cầu xem auth behavior, ghi status/error và identity test, không lưu giá trị bí mật.

---

## 18. Viết báo cáo chẩn đoán có thể tái hiện

### 18.1. Mẫu báo cáo

~~~text
Issue ID: OBS-EXAMPLE-01
Dashboard: Checkout SLI Overview
Dashboard UID: checkout-overview
Panel: 5xx error ratio
Panel ID: 12
Grafana version: [version]
Datasource: Prometheus / UID: prometheus-main
Viewer role: Viewer
Environment: production
Service: checkout-api
Time range: 2026-12-08T10:00:00Z to 2026-12-08T10:30:00Z

Expected:
  Error ratio phản ánh 5xx / tổng requests trong cùng scope.

Observed:
  Panel hiển thị 0%, nhưng alert báo 5xx tăng.

Inspector evidence:
  Query A: có series 5xx.
  Query B: có tổng request rate.
  Expression C: frame rỗng sau calculation.
  Raw values: đã đối chiếu và redacted.

Likely layer:
  Expression/transformation, chưa kết luận instrumentation lỗi.

Next checks:
  Kiểm tra alignment, denominator, null handling và viewer behavior.

Impact:
  Có nguy cơ dashboard tạo false healthy.

Owner:
  [team/service owner]
~~~

Đây là mẫu hư cấu, không phải bằng chứng về một hệ thống cụ thể. Chỉ ghi những trường thực sự quan sát được.

### 18.2. Expected và observed phải tách biệt

- **Expected:** kết quả đúng theo SLI/metric definition.
- **Observed:** panel/inspector thực tế cho thấy gì.
- **Hypothesis:** nguyên nhân có thể, chưa được xác nhận.
- **Evidence:** frame/query/error/timing cụ thể.
- **Next step:** phép thử tiếp theo để phân biệt các giả thuyết.

Không ghi giả thuyết như kết luận khi chưa kiểm tra backend.

### 18.3. Bằng chứng tối thiểu

Một issue thường cần:
- Dashboard UID/panel ID.
- Grafana/datasource version khi liên quan.
- Time range/timezone/variables.
- Viewer role.
- Query/refId và datasource.
- Data frame summary hoặc error message.
- Stats/timing nếu vấn đề hiệu năng.
- Screenshot đã redacted.
- Kết quả đối chiếu Explore/backend.
- Owner và mức ảnh hưởng.

### 18.4. Giữ khả năng tái hiện

- Dùng absolute time range khi kiểm tra incident cũ.
- Ghi values của variables.
- Ghi refresh/interval.
- Ghi dashboard version/commit nếu provisioned.
- Không thay query trong lúc thu thập bằng chứng.
- Nếu phải sửa khẩn cấp, lưu bản trước và ghi rõ thời điểm.

---

## 19. Kiểm tra inspector trong Dashboard as Code và CI/CD

### 19.1. Inspector là công cụ runtime

JSON trong Git có thể cho biết query và transformations đã khai báo, nhưng inspector xác nhận dashboard thực tế đang chạy như thế nào:
- Query đã được interpolate.
- Datasource UID có tồn tại.
- Response có frames.
- Transformations cho ra shape dự kiến.
- Viewer có quyền.
- Panel/plugin render có hoạt động.

Do đó, code review và runtime inspection bổ sung cho nhau.

### 19.2. Quy trình staging

1. Deploy dashboard JSON lên staging.
2. Mở dashboard bằng Viewer identity.
3. Chọn test service/environment/time range.
4. Mở inspector cho các panels critical.
5. Xác nhận query/refIds/datasources.
6. So raw và transformed frames.
7. Kiểm tra stats và payload baseline.
8. Test No data/Error/partial states.
9. Kiểm tra data links sang Loki/Tempo.
10. Lưu evidence đã redacted vào release record.

### 19.3. Regression sau thay đổi

Nếu PR thay:
- PromQL/LogQL/TraceQL.
- Variables.
- Datasource UID.
- Panel IDs.
- Transformations.
- Field options/unit/thresholds.

thì xác định panels phụ thuộc và chạy inspector smoke tests tương ứng. Không nhất thiết chụp mọi panel cho mỗi thay đổi title, nhưng query/SLI changes cần kiểm tra semantics.

### 19.4. Kiểm tra drift

Nếu Git nói query A nhưng inspector cho request khác:
- Có variable interpolation khác?
- Dashboard runtime chưa được deploy?
- Provisioning ghi đè?
- Datasource plugin chuyển đổi request?
- Người dùng đang mở dashboard UID/folder khác?
- Panel query đã bị sửa trực tiếp trên UI?

So sánh dashboard JSON/actual state với query request runtime; chúng là hai lớp khác nhau.

### 19.5. Không lưu toàn bộ inspector output mặc định vào CI

Output có thể lớn và nhạy cảm. Chỉ giữ:
- Summary rows/frames/timing.
- Error code/message đã redacted.
- Assertion kết quả.
- Screenshot/JSON sample test đã sanitize.
- Dashboard UID, panel ID, commit và environment.

---

## 20. Lỗi thường gặp khi dùng panel inspector

| Sai lầm | Vì sao sai | Cách làm đúng |
| --- | --- | --- |
| Thấy No data là kết luận datasource hỏng | Query có thể thành công nhưng empty | Kiểm tra request/response và time/variables |
| Thấy Stat zero là kết luận không có lỗi | Zero có thể do mapping/fallback | Xem raw frame và timestamps |
| So panel với Explore bằng time range khác | Kết quả không cùng điều kiện | Dùng absolute range và cùng datasource |
| Chỉ xem query editor | Chưa biết interpolation runtime | Xem Query/request view |
| Chỉ nhìn Stats time | Không đo transformations/render toàn dashboard | Kết hợp browser/backend metrics |
| Thấy field thiếu là sửa PromQL ngay | Transformation có thể đã bỏ field | So raw và transformed frames |
| Coi JSON inspector là Dashboard JSON | Hai lớp JSON khác nhau | Xác định tab đang biểu diễn gì |
| Copy nguyên request JSON vào ticket | Có thể lộ secrets/PII | Redact và trích phần tối thiểu |
| Dùng Admin để test Viewer | Quyền khác nhau | Test identity/role tương đương |
| Dùng trace count thay request count | Sampling làm sai population | Dùng metrics hoặc recording rules |
| Thêm fallback zero cho mọi empty | Tạo false healthy | Phân biệt zero/No data/Unknown |
| Thay nhiều settings cùng lúc | Không tìm được nguyên nhân | Thay từng lớp, giữ baseline |
| Chỉ kiểm tra một refId | Panel có thể dùng nhiều queries/expressions | Kiểm tra tất cả dependencies |
| Tin rằng panel refresh đồng nghĩa sample mới | Cache/ingestion/stale có thể tồn tại | Xem sample timestamp/freshness |


---

## 21. Case study 1 — Stat hiển thị 0% nhưng alert báo 5xx tăng

### Bối cảnh

Dashboard `checkout-api` có panel 5xx error ratio. Panel hiển thị `0%` và nền xanh; alert hệ thống lại báo tỷ lệ 5xx tăng.

### Dấu hiệu từ inspector

- Data tab của query A có series 5xx.
- Query B có tổng request rate.
- Expression C sau phép chia trả frame rỗng.
- Panel đang có No value mapping thành zero.
- Query request có cùng time range nhưng một variable khác với dashboard title.

### Điều tra

1. Xác định refId A/B/C.
2. So request parameters và variables đã interpolate.
3. Kiểm tra denominator và timestamp alignment.
4. Xem raw frame trước expression.
5. Kiểm tra No value mapping.
6. So với PromQL trực tiếp ở Explore.

### Nguyên nhân

Panel render fallback zero khi expression không tạo giá trị; zero không phải sample được xác nhận.

### Khắc phục

Sửa scope/time alignment, hiển thị Unknown/No data khi thiếu bằng chứng, và retest với zero hợp lệ, denominator bằng zero và query error.

**Bài học:** Inspector giúp tách dữ liệu thực khỏi cách panel trình bày; không chấp nhận màu xanh nếu raw result không xác nhận healthy.

---

## 22. Case study 2 — Time series thiếu một series 5xx

### Bối cảnh

Dashboard dự kiến có 2xx, 4xx và 5xx. Sau một lần cập nhật instrumentation, panel chỉ còn 2xx và 4xx.

### Dấu hiệu

- Data tab có hai frames.
- JSON không có label `status_class=5xx`.
- Query request đúng service và environment.
- Explore với cùng query cũng không trả 5xx.

### Điều tra

- Kiểm tra metric/labels tại Prometheus.
- Xác định exporter có tạo series 5xx khi không có request lỗi hay không.
- Kiểm tra scrape coverage và target health.
- So với logs có lỗi trong cùng time range.
- Kiểm tra query selector có lọc sai status label.

### Nguyên nhân khả dĩ

Series không được khởi tạo khi chưa có event hoặc instrumentation đổi label. Không thể kết luận từ inspector đơn lẻ; cần xác minh raw metrics.

### Khắc phục

Điều chỉnh instrumentation/recording rule hoặc query theo schema thực; nếu không có sample, hiển thị trạng thái thiếu dữ liệu rõ ràng.

**Bài học:** Không có series khác với một series có value bằng zero.

---

## 23. Case study 3 — Panel chậm dù query timing thấp

### Bối cảnh

Panel Table hiển thị danh sách instances. Inspector cho thấy query thực thi nhanh, nhưng người dùng đợi vài giây mới tương tác được.

### Dấu hiệu

- Query timing thấp.
- Data tab có hàng chục nghìn rows.
- JSON response có nhiều labels.
- Panel dùng Join, Organize fields và Sort.
- Browser CPU tăng khi mở panel.

### Điều tra

1. Ghi row/frame count.
2. Tắt từng transformation trên staging để tìm bước đắt.
3. So response size và browser render time.
4. Kiểm tra có cần tất cả instances trong dashboard overview không.
5. Thử aggregation ở Prometheus hoặc drill-down riêng.

### Khắc phục

Giới hạn scope và dimensions ở query, giảm rows/points, chuyển chi tiết sang dashboard drill-down, và chỉ giữ transformations cần thiết.

**Bài học:** Query nhanh không đồng nghĩa panel nhanh; browser cũng là một phần của đường xử lý.

---

## 24. Case study 4 — Explore đúng nhưng panel sai

### Bối cảnh

Kỹ sư chạy PromQL ở Explore thấy p95 latency tăng. Dashboard panel cùng metric lại hiển thị thấp.

### Dấu hiệu

- Query editor có cùng phần biểu thức chính.
- Request view cho thấy `$environment` được thay thành staging.
- Dashboard title ghi production.
- Panel transformation Reduce đang chọn Mean thay vì Last.
- Time range trong Explore khác panel.

### Điều tra

So datasource UID, interpolated variables, absolute time range, step và transformations.

### Khắc phục

Đặt default variable/time context phù hợp, sửa Reduce method theo yêu cầu nghiệp vụ và so sánh lại cùng điều kiện.

**Bài học:** Query text giống nhau chưa bảo đảm request runtime và kết quả panel giống nhau.

---

## 25. Case study 5 — Logs panel rỗng sau khi đổi tenant

### Bối cảnh

Một viewer mở dashboard production. Metrics panel vẫn hoạt động, Loki Logs panel trả Access denied hoặc No data.

### Dấu hiệu

- Prometheus query A thành công.
- Loki query B có lỗi tenant/permission.
- Dashboard mixed datasource.
- Viewer có quyền folder nhưng chưa có quyền Loki tenant.

### Điều tra

Kiểm tra refId B, datasource UID, tenant routing, identity và permission; dùng test viewer được cấp quyền đúng quy trình.

### Khắc phục

Cấp đúng quyền datasource/tenant nếu người đó cần logs; nếu không, giữ dashboard overview và cung cấp đường escalation. Không dùng token admin trong link.

**Bài học:** Dashboard mở được không có nghĩa mọi datasource trong panel đều truy cập được.

---

## 26. Case study 6 — Tempo không tìm thấy trace dù log có Trace ID

### Bối cảnh

Loki log chứa Trace ID nhưng link sang Tempo không tìm được trace.

### Dấu hiệu

- Raw log frame có Trace ID.
- Data link truyền một giá trị nhưng có thể sai encoding.
- Tempo datasource UID khác với datasource mong đợi.
- Trace có thể đã bị sampling hoặc hết retention.

### Điều tra

1. Đối chiếu Trace ID từ raw log, không lấy từ chuỗi đã truncate.
2. Kiểm tra data link interpolation/encoding.
3. Kiểm tra datasource UID và tenant.
4. Xác nhận trace retention/sampling.
5. Kiểm tra quyền viewer và time context.

### Khắc phục

Sửa mapping/link nếu sai; nếu trace không tồn tại do sampling/retention, ghi rõ giới hạn và dùng metrics/logs làm nguồn đối chiếu.

**Bài học:** Có Trace ID trong log không bảo đảm backend còn lưu trace tương ứng.

---

## 27. Case study 7 — Table thiếu cột sau transformation

### Bối cảnh

Table panel từng có `service_name`, `instance`, `error_count`. Sau khi thêm transformation, cột `service_name` biến mất.

### Dấu hiệu

- Raw Data frame vẫn có label service.
- Transformed frame không còn field service.
- Transformation Organize fields hoặc Filter fields by name được thêm trong PR.

### Điều tra

Xem thứ tự transformations và tắt từng bước trên bản staging để xác định bước đầu tiên loại field.

### Khắc phục

Giữ field trong transformation, kiểm tra thứ tự Join/Organize fields và thêm regression test cho schema của Table.

**Bài học:** Nếu raw frame còn field thì không cần sửa query trước khi kiểm tra transformation.

---

## 28. Case study 8 — Panel hiển thị giá trị cũ sau refresh

### Bối cảnh

On-call bấm refresh nhưng Stat vẫn hiển thị error ratio từ trước khi service phục hồi.

### Dấu hiệu

- Query request được gửi lại.
- Data frame có timestamp cũ.
- Datasource/backend có thể trả cache.
- Ingestion pipeline có độ trễ.
- Panel dùng Last non-null.

### Điều tra

So sample timestamp, query time range, cache behavior nếu có, backend ingestion lag và transform reduce method.

### Khắc phục

Hiển thị freshness, điều chỉnh cache/refresh theo yêu cầu, xử lý ingestion nếu chậm và tránh trình bày Last non-null như dữ liệu realtime khi sample đã stale.

**Bài học:** Refresh dashboard là hành động yêu cầu dữ liệu; không phải bằng chứng rằng dữ liệu nguồn vừa được cập nhật.

---

## 29. Thực hành A — Điều tra một panel No data

**Mục tiêu:** Dùng Data, Query và Stats để phân biệt empty result với query error.

### Chuẩn bị

- Grafana staging.
- Prometheus datasource test.
- Dashboard có một Time series panel.
- Quyền Inspect và Explore.

### Các bước

1. Ghi dashboard UID, panel ID, Grafana version và viewer role.
2. Cố định absolute time range.
3. Mở panel inspector và tab Data.
4. Ghi số frames, fields, rows và timestamps.
5. Mở Query/request view.
6. Xác nhận datasource UID, refId, interpolated variables, from/to và step.
7. Mở Stats nếu có và ghi timing/response metrics.
8. Chạy cùng query trong Explore với cùng context.
9. Phân loại: query thành công nhưng empty, hay request error?
10. Kiểm tra scrape health/metric labels nếu có quyền.
11. Tạo một query test có sample và một query selector không khớp trên staging.
12. So cách panel biểu diễn hai kết quả.
13. Ghi expected/observed/evidence/next step.

### Phiếu kết quả

| Trường | Kết quả |
| --- | --- |
| Dashboard UID / Panel ID | |
| Datasource / RefId | |
| Viewer role | |
| Time range / timezone | |
| Variables sau interpolation | |
| Data frames / rows / points | |
| Query status | |
| Stats/timing | |
| Explore comparison | |
| Kết luận có bằng chứng | |

**Tiêu chí đạt:** Không kết luận datasource lỗi chỉ vì panel rỗng; phân biệt được empty response và query error.

---

## 30. Thực hành B — Tìm transformation làm mất field

**Mục tiêu:** Xác định đúng bước khiến Table panel thiếu cột.

### Chuẩn bị

Một panel Table có ít nhất hai queries hoặc một query với labels/fields; có Filter, Join, Reduce hoặc Organize fields trên staging.

### Các bước

1. Ghi schema raw: field names, types, labels và số rows.
2. Mở inspector Data/JSON.
3. Xem transformed result nếu UI hỗ trợ.
4. Ghi thứ tự transformations trong editor.
5. Disable một transformation trên bản test.
6. Xem field/rows có trở lại không.
7. Lặp lại cho đến khi tìm được bước đầu tiên làm mất field.
8. Kiểm tra Join keys nếu số rows tăng/giảm bất thường.
9. Kiểm tra null/zero handling.
10. Sửa transformation.
11. So kết quả với query raw/Explore.
12. Retest các values/labels quan trọng và ghi evidence.

**Tiêu chí đạt:** Xác định được transformation cụ thể và chứng minh field tồn tại ở raw result nhưng bị loại ở bước nào.

---

## 31. Thực hành C — Chẩn đoán query chậm và response lớn

**Mục tiêu:** Tách backend query cost khỏi response/render cost.

### Các bước

1. Chọn panel staging có query Prometheus hoặc Loki.
2. Cố định service/environment và absolute time range.
3. Mở Query inspector, ghi timing/request parameters.
4. Mở Data/Stats, ghi frames/rows/points/response size nếu có.
5. Quan sát browser performance/network khi được phép.
6. Thử giảm time range trên bản test.
7. Thử aggregate bớt labels hoặc giảm row/point count có chủ đích.
8. Giữ nguyên SLI semantics và so giá trị trước/sau.
9. Đo lại nhiều lần.
10. Đối chiếu datasource backend metrics nếu inspector không có bytes scanned/execution cost.
11. Ghi bottleneck chính: backend, network, transformation hay rendering.
12. Đề xuất thay đổi và giới hạn của kết quả.

**Tiêu chí đạt:** Báo cáo phân biệt query duration với end-to-end panel time; không dùng một chỉ số duy nhất để kết luận.

---

## 32. Thực hành D — Kiểm tra panel mixed datasource và quyền Viewer

**Mục tiêu:** Xác minh panel có Prometheus, Loki và Tempo không che lỗi một phần hoặc vượt quyền.

### Các bước

1. Chọn dashboard staging có Prometheus metrics, Loki logs và Tempo link.
2. Ghi datasource UID/refId từng query.
3. Mở inspector và kiểm tra query status từng nguồn.
4. Dùng Viewer identity tương đương người nhận.
5. Kiểm tra metrics panel có chạy đúng không.
6. Kiểm tra logs query/tenant và error message.
7. Mở trace link với Trace ID test.
8. Ghi rõ No data, Access denied, timeout và sampling là các tình trạng khác nhau.
9. Kiểm tra request/JSON evidence đã redacted.
10. Không thay quyền bằng credentials admin.
11. Nếu cần, yêu cầu datasource owner xác minh permission qua quy trình.
12. Retest sau khi quyền hoặc mapping được cập nhật.

**Tiêu chí đạt:** Xác định chính xác query nào thành công/thất bại và lý do ở từng datasource; viewer chỉ truy cập phạm vi được phép.

---

## 33. Bài tập tổng hợp — Dashboard báo lỗi khác với hệ thống

### Đề bài

Dashboard `payments-overview` có:
- Stat error ratio hiển thị 0%.
- Time series 5xx thiếu một series.
- Table mất cột `service_name`.
- Loki Logs panel trống.
- Link Tempo không mở được trace.
- Người dùng báo dashboard tải chậm sau khi đổi variable sang All.

Có hai nhóm người xem: Editor và Viewer. Dashboard vừa được cập nhật qua provisioning.

**Yêu cầu:**

1. Lập thứ tự mở inspector và tab cần xem.
2. Xác định query/refId và datasource cho từng panel.
3. Phân biệt zero, No data, stale và query error.
4. So raw/transformed data để tìm nguyên nhân mất cột.
5. Kiểm tra PromQL labels và instrumentation của series 5xx.
6. Kiểm tra Loki tenant/permission/selector.
7. Kiểm tra Trace ID, datasource UID, sampling và retention.
8. Đọc Stats để phân biệt backend query time và browser render cost.
9. Xác định tác động của variable All lên cardinality/response size.
10. Kiểm tra Viewer permissions và không dùng Admin token.
11. Viết issue report theo mẫu mục 18.
12. Đề xuất regression tests sau provisioning.
13. Xác định bằng chứng cần giữ và dữ liệu phải redaction.

### Gợi ý hướng giải

| Triệu chứng | Inspector evidence cần có | Hướng điều tra |
| --- | --- | --- |
| Stat 0% | Raw frames, refIds, No value mapping | Expression/denominator/zero vs empty |
| Thiếu 5xx | Frame labels, query request | Instrumentation, selector, scrape |
| Table mất service | Raw vs transformed fields | Filter/Organize fields/Join |
| Logs trống | Loki request/error/tenant | Permission, selector, ingestion |
| Trace link lỗi | Trace ID/frame/data link URL | UID, encoding, tenant, retention |
| Dashboard chậm | Stats/points/rows/payload | Variable All, cardinality, browser |
| Viewer khác Editor | Query errors/role/datasource | RBAC và tenant access |

**Tiêu chí chấm:** Học viên dùng inspector để thu bằng chứng trước khi sửa; không gom mọi triệu chứng vào một nguyên nhân; không biến No data thành Healthy và không mở rộng quyền để né lỗi.


---

## 34. Câu hỏi tự kiểm tra

### Câu 1 — Vai trò
Panel inspector giúp trả lời câu hỏi gì khi một panel hiển thị bất thường?

### Câu 2 — Phân biệt công cụ
Panel inspector khác Query editor ở điểm nào?

### Câu 3 — Query inspector
Query inspector giúp kiểm tra những lớp thông tin nào?

### Câu 4 — Dashboard JSON
JSON của dashboard có giống JSON data frame trong inspector không?

### Câu 5 — RefId
Vì sao panel có nhiều queries cần kiểm tra từng refId?

### Câu 6 — Data frame
Một data frame thường gồm những thành phần nào?

### Câu 7 — Labels
Nếu Table thiếu cột service, cần kiểm tra gì trước khi sửa PromQL?

### Câu 8 — Zero và No data
Làm sao phân biệt sample zero với empty result?

### Câu 9 — Stale
Vì sao Stat vẫn có giá trị nhưng có thể không phản ánh tình trạng hiện tại?

### Câu 10 — Transformations
Làm sao tìm transformation đã loại một field?

### Câu 11 — Stats
Vì sao query duration không bằng thời gian dashboard usable?

### Câu 12 — Response size
Response size có luôn bằng lượng dữ liệu backend đã scan không?

### Câu 13 — Query runtime
Vì sao query text trong editor có thể khác request thực tế?

### Câu 14 — Variables
Cần kiểm tra gì khi variable chọn All làm panel trả quá nhiều series?

### Câu 15 — Time range
Vì sao phải giữ cùng absolute time range khi so panel với Explore?

### Câu 16 — Prometheus
Nếu query trả empty vector, nên kiểm tra những gì?

### Câu 17 — Histogram
Vì sao không nên lấy trung bình p95 của từng instance để kết luận p95 toàn service?

### Câu 18 — Loki
LogQL count query có chứa raw log message để dựng Logs panel không?

### Câu 19 — Tempo
Không tìm thấy trace có chứng minh request chưa xảy ra không?

### Câu 20 — SQL
Nếu time column được trả dưới dạng string, panel có thể gặp vấn đề gì?

### Câu 21 — Partial
Panel có nhiều queries nhưng một query timeout thì cần làm gì?

### Câu 22 — Permission
Dashboard mở được có bảo đảm mọi datasource query thành công không?

### Câu 23 — Security
Vì sao không nên copy nguyên Query inspector request vào ticket công khai?

### Câu 24 — Viewer
Tại sao cần test bằng Viewer identity thay vì chỉ dùng Editor/Admin?

### Câu 25 — Data links
Nếu link sang Tempo lỗi, cần kiểm tra những gì ở raw frame và link?

### Câu 26 — Performance
Khi query nhanh nhưng Table render chậm, nên kiểm tra gì?

### Câu 27 — Evidence
Một issue chẩn đoán có thể tái hiện cần ghi những context nào?

### Câu 28 — CI/CD
Inspector bổ sung điều gì cho dashboard JSON review?

### Câu 29 — Refresh
Vì sao refresh dashboard không bảo đảm sample mới đã được ingest?

### Câu 30 — Kết luận
Một panel chỉ nên được coi là đã chẩn đoán đúng khi nào?

---

## 35. Đáp án tham khảo

1. Xem dữ liệu/frame, query request, stats, JSON và lỗi mà panel đang nhận/xử lý để xác định lớp nguyên nhân.
2. Inspector kiểm tra panel runtime; Query editor là nơi viết/thử biểu thức truy vấn.
3. Query model/request parameters, datasource/refId, response/error và timing/stats mà plugin cung cấp.
4. Không. Dashboard JSON là cấu hình; inspector JSON thường biểu diễn data/result frame hoặc một lớp response.
5. Vì mỗi refId có thể dùng datasource/query khác nhau; expression cuối phụ thuộc các query đầu vào.
6. Fields, types, values, labels/metadata và dữ liệu thời gian tương ứng.
7. Kiểm tra raw data frame/labels và transformations xem field còn ở nguồn hay bị loại trong panel.
8. Raw frame có sample value bằng zero hay không; empty result không có series/rows tương ứng.
9. Last non-null hoặc sample cũ vẫn được hiển thị; phải xem timestamp và freshness.
10. So raw và transformed frames, disable từng transformation trên staging để tìm bước đầu tiên làm mất field.
11. Còn network, transformations, plugin và browser rendering; dashboard có thể chờ panel chậm nhất.
12. Không. Loki có thể scan nhiều chunks nhưng chỉ trả một tập log entries nhỏ.
13. Variables, macros, time range, step, max data points, datasource và plugin parameters được xử lý lúc runtime.
14. Interpolated selector/regex, cardinality, rows/points, time range, datasource và quyền viewer.
15. Relative range dịch theo thời gian; khác time range sẽ tạo kết quả khác.
16. Variables, metric/labels, time range, scrape health, instrumentation, retention và remote-write delay.
17. Percentiles không có tính chất cộng/trung bình đơn giản; cần tính quantile từ histogram/buckets phù hợp trên population đúng.
18. Không. Count query trả series số, không chứa raw log body/metadata của từng entry.
19. Không. Sampling, export, propagation, retention, tenant và search filters có thể làm trace không xuất hiện.
20. Grafana/datasource có thể không nhận diện đúng time field hoặc xử lý sai trục thời gian.
21. Kiểm tra từng refId và response; phân biệt query success, timeout, partial result và expression phụ thuộc.
22. Không. Datasource/tenant permissions có thể khác folder/dashboard access.
23. Request có thể chứa URLs nội bộ, tenant, identifiers, SQL literals, headers hoặc secrets.
24. Vì effective permissions khác nhau; Viewer mới đại diện cho người nhận thực tế.
25. Trace ID, field có bị truncate, interpolation/encoding, datasource UID, tenant, time context, sampling và permission.
26. Rows/fields/transformations, payload, browser CPU/RAM, table rendering và plugin.
27. Dashboard UID/panel ID, Grafana/datasource version, role, time range/timezone, variables, query/refId, stats và evidence redacted.
28. JSON mô tả desired configuration; inspector xác nhận runtime request, data frames, transformations, datasource và errors thực tế.
29. Ingestion delay, cache, datasource response cũ và sample timestamp có thể khác thời điểm refresh.
30. Khi có bằng chứng ở đúng lớp, đã đối chiếu query/data semantics, phân biệt missing/error/stale, kiểm tra quyền và retest với điều kiện tái hiện.

---

## 36. Checklist sử dụng panel inspector khi chẩn đoán

### A. Ngữ cảnh

- [ ] Ghi dashboard title/UID và panel title/ID.
- [ ] Ghi Grafana/datasource plugin version khi cần.
- [ ] Ghi viewer role/identity.
- [ ] Ghi service/environment/cluster variables.
- [ ] Ghi absolute time range/timezone nếu điều tra incident cũ.
- [ ] Ghi trạng thái panel trước khi thay đổi.

### B. Data

- [ ] Đã kiểm tra số frames/series.
- [ ] Đã kiểm tra field names/types và labels.
- [ ] Đã kiểm tra timestamps/sample freshness.
- [ ] Đã phân biệt zero, null và không có series.
- [ ] Đã xem raw result và transformed result nếu có hỗ trợ.
- [ ] Đã kiểm tra số rows/points và missing fields.
- [ ] Đã kiểm tra dữ liệu sau transformation có đúng semantics.

### C. Query/request

- [ ] Đã xác định refId cho từng query.
- [ ] Đã xác định datasource UID/type/tenant.
- [ ] Đã kiểm tra variables/macros sau interpolation.
- [ ] Đã kiểm tra from/to, timezone, step/interval.
- [ ] Đã kiểm tra max data points và query type.
- [ ] Đã đọc response/error riêng từng query.
- [ ] Đã so với Explore bằng cùng context khi cần.

### D. Stats và hiệu năng

- [ ] Đã ghi query timing nếu có.
- [ ] Đã ghi rows/frames/points/response size nếu có.
- [ ] Đã phân biệt backend query time với frontend/render time.
- [ ] Đã so baseline cùng điều kiện.
- [ ] Đã xem cardinality, payload và transformations.
- [ ] Đã kiểm tra backend metrics/logs nếu inspector không đủ.

### E. Nguồn dữ liệu

- [ ] Prometheus: metric, labels, scrape health, histogram/rate semantics.
- [ ] Loki: tenant, selector, limit, log line và metric query.
- [ ] Tempo: Trace ID, resource attributes, sampling/retention.
- [ ] SQL: column types, timestamp/timezone, row limit và query parameters.
- [ ] Mixed datasource: kiểm tra từng query/refId độc lập.

### F. An toàn và bằng chứng

- [ ] Không paste tokens/cookies/credentials vào ticket.
- [ ] Redact PII/tenant identifiers và raw payload.
- [ ] Export CSV/JSON chỉ khi cần và đã kiểm tra dữ liệu.
- [ ] Có expected/observed/hypothesis/evidence/next step.
- [ ] Có owner và mức ảnh hưởng.
- [ ] Retest bằng Viewer identity phù hợp.
- [ ] Không thay nhiều lớp cùng lúc.
- [ ] Ghi kết quả sau khi sửa và giữ rollback path.

---

## 37. Tổng kết và tài liệu tham khảo

### 37.1. Cách nghĩ khi mở inspector

Khi một panel bất thường, đi theo thứ tự:

**Ngữ cảnh → Data → Query → Stats → JSON → đối chiếu nguồn → phân loại → sửa → retest.**

- **Data** cho biết frames/fields/values thực tế.
- **Query** cho biết request runtime và datasource/refId.
- **Stats** giúp nhận biết timing và kích thước dữ liệu mà plugin báo.
- **JSON** giúp xem schema/metadata của kết quả.
- **Explore/backend metrics** giúp kiểm tra sâu hơn ở datasource/pipeline.
- **Viewer test** xác nhận người nhận thực sự có quyền và nhìn thấy dữ liệu.

### 37.2. Những nguyên tắc cần nhớ

1. Panel hiển thị là lớp cuối; hãy kiểm tra data frames và request trước khi sửa visualization.
2. Query text không phải request runtime; variables, macros, interval và time range có thể thay đổi.
3. Zero, No data, stale, partial và error là các trạng thái khác nhau.
4. Raw data đúng nhưng transformed data sai thường chỉ ra lỗi trong pipeline transformations.
5. Query nhanh không đồng nghĩa dashboard nhanh; payload và browser rendering cũng quan trọng.
6. Dashboard mở được không bảo đảm Loki/Tempo hoặc datasource khác có quyền.
7. Inspector output có thể chứa dữ liệu nhạy cảm; redaction trước khi chia sẻ.
8. Dùng absolute time range và context đầy đủ để tái hiện incident.
9. Kết luận phải dựa trên bằng chứng, không dựa vào màu panel hoặc một con số Stats.
10. Sau sửa cần retest bằng đúng role, datasource, variables và states liên quan.

### 37.3. Tài liệu tham khảo

Các trang chính thức sau là điểm bắt đầu để đối chiếu giao diện và khả năng của phiên bản đang chạy:

- [Grafana — Inspect a panel](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/panel-inspector/)
- [Grafana — Query and transform data](https://grafana.com/docs/grafana/latest/panels-visualizations/query-transform-data/)
- [Grafana — Transform data](https://grafana.com/docs/grafana/latest/panels-visualizations/query-transform-data/transform-data/)
- [Grafana — Explore](https://grafana.com/docs/grafana/latest/explore/)
- [Grafana — Prometheus data source](https://grafana.com/docs/grafana/latest/datasources/prometheus/)
- [Grafana Loki — Query logs](https://grafana.com/docs/loki/latest/query/)
- [Grafana Loki — LogQL metric queries](https://grafana.com/docs/loki/latest/query/metric_queries/)
- [Grafana Tempo — TraceQL](https://grafana.com/docs/tempo/latest/traceql/)
- [Grafana — Data links](https://grafana.com/docs/grafana/latest/panels-visualizations/configure-data-links/)
- [Grafana — Dashboard variables](https://grafana.com/docs/grafana/latest/dashboards/variables/)
- [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/)
- [Prometheus — Querying functions](https://prometheus.io/docs/prometheus/latest/querying/functions/)
- [OpenTelemetry — Context propagation](https://opentelemetry.io/docs/concepts/context-propagation/)
- [OpenTelemetry — Sampling](https://opentelemetry.io/docs/concepts/sampling/)

Tên tab, vị trí menu, các trường Stats và tùy chọn xem raw/transformed data có thể thay đổi theo Grafana version, datasource plugin và panel type. Khi tài liệu trên UI khác với bài học, hãy đối chiếu tài liệu của version triển khai và ghi lại khác biệt khi tạo runbook.

### 37.4. Thông điệp kết thúc

Panel inspector có giá trị nhất khi được dùng để **đặt câu hỏi đúng cho dữ liệu**: panel đang nhận gì, request đã gửi đi đâu, backend trả gì, transformations đã thay đổi gì và người xem có đủ quyền không.

Một quy trình chẩn đoán đáng tin không bắt đầu bằng việc đổi màu hoặc sửa query ngay. Nó bắt đầu bằng cách cố định ngữ cảnh, thu thập raw evidence, phân biệt các trạng thái, kiểm tra từng lớp và retest sau khi sửa.

Khi làm được điều đó, panel inspector trở thành công cụ giúp nhóm vận hành giải thích được vì sao dashboard hiển thị như vậy và đưa ra quyết định dựa trên telemetry có thể kiểm chứng.


