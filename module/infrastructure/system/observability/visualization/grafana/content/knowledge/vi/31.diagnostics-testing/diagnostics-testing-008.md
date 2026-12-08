# Đối chiếu dữ liệu trước và sau định dạng khi xuất CSV

> **Chương:** Chẩn đoán và kiểm thử  
> **Module:** OBSERVABILITY_VISUALIZATION_GRAFANA  
> **Phạm vi:** Thiết kế dashboard Grafana để truy vấn và trực quan hóa metrics, logs và traces từ Prometheus, Loki, Tempo hoặc nguồn tương thích. Người học sử dụng Explore, panels, variables, transformations, liên kết tín hiệu, phân quyền và provisioning để phân tích sự cố. Bài học tập trung vào cách kiểm tra dữ liệu CSV ở các giai đoạn trước và sau transformations/formatting, bảo toàn ý nghĩa khi chuyển từ dashboard sang công cụ phân tích khác.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt dữ liệu trả về từ datasource, data frame của Grafana, dữ liệu sau transformations và giá trị đã định dạng để hiển thị.
2. Giải thích vì sao CSV tải xuống có thể khác bảng/biểu đồ đang thấy trên panel mà không nhất thiết có lỗi truy vấn.
3. Xác định lựa chọn export nào lấy dữ liệu raw, formatted hoặc đã áp dụng transformations theo UI và phiên bản đang chạy.
4. Phân tích tác động của unit, decimal precision, field overrides, value mappings và null handling.
5. Phân biệt giá trị số gốc với chuỗi hiển thị như 0.034 và 3.4%.
6. Kiểm tra timestamp, timezone, epoch, khoảng thời gian và ranh giới from/to.
7. Đối chiếu labels, series names, field names và thứ tự cột khi xuất dữ liệu.
8. Nhận biết khác biệt giữa wide format, long format, nhiều data frames và kết quả đã join/reduce.
9. Kiểm tra CSV quoting, delimiter, newline, encoding và khả năng mở bằng spreadsheet.
10. Phát hiện mất precision, rounding, null/zero/NaN, duplicate rows và truncation.
11. Bảo vệ dữ liệu nhạy cảm, tránh lộ tokens/PII và xử lý nguy cơ CSV formula injection.
12. Xây dựng quy trình kiểm thử trước/sau định dạng bằng số dòng, tổng, min/max, null count, timestamp và đối chiếu query.
13. Sử dụng Query Inspector, panel Inspect/Data, Explore và CSV reader để xác minh dữ liệu.
14. Hoàn thành lab xuất CSV từ một panel Grafana, so sánh các chế độ export và lập biên bản sai khác.

**Câu hỏi trọng tâm:** “File CSV chứa đúng dữ liệu mà người vận hành định chia sẻ hay chỉ chứa một cách biểu diễn khác của dữ liệu đang nhìn thấy trên panel?”

## 2. CSV là đầu ra dữ liệu, không phải bản sao của dashboard

Dashboard Grafana có thể gồm:

- Query tới Prometheus, Loki hoặc Tempo;
- Một hay nhiều targets;
- Data frames;
- Transformations;
- Field configurations và units;
- Visualization options;
- Legends, thresholds, mappings, links và annotations.

CSV chủ yếu biểu diễn các trường và giá trị theo hàng/cột. Nó không bảo toàn toàn bộ giao diện, màu sắc, tooltip, threshold, panel layout hay tương tác.

Một file CSV có thể chứa:

- Dữ liệu query gốc;
- Dữ liệu sau một số transformations;
- Dữ liệu được định dạng theo cấu hình field;
- Một phần hoặc nhiều frames tùy thao tác export.

Cách xuất cụ thể phụ thuộc phiên bản Grafana, panel, datasource plugin và các tùy chọn trong Inspect/Data hoặc download menu.

### 2.1. Bốn giai đoạn cần phân biệt

~~~mermaid
flowchart TD
    A["Datasource query"] --> B["Raw response / data frames"]
    B --> C["Panel transformations"]
    C --> D["Field config and display formatting"]
    D --> E["Visualization shown in panel"]
    B --> F["CSV export path"]
    C --> F
    D --> F
    F --> G["CSV opened by spreadsheet or script"]
~~~

Sơ đồ thể hiện các giai đoạn khái niệm. Đường export thực tế có thể lấy ở các giai đoạn khác nhau tùy tùy chọn.

### 2.2. Không có một định nghĩa universal cho nút Download CSV

Một số giao diện có lựa chọn như formatted data hoặc apply panel transformations; tên gọi và vị trí có thể thay đổi. Cần kiểm tra đúng Grafana version đang dùng.

Đừng suy từ tên nút Download CSV rằng file chắc chắn là raw response hoặc chắc chắn giống panel display.

## 3. Mô hình dữ liệu từ query đến panel

### 3.1. Datasource response

Prometheus có thể trả về một hoặc nhiều time series. Loki có thể trả log streams hoặc metric-like results. Tempo có thể trả trace search results hoặc dữ liệu liên quan traces.

Mỗi datasource có schema, labels/attributes và kiểu dữ liệu riêng.

### 3.2. Data frames

Grafana thường biểu diễn kết quả panel dưới dạng data frames gồm fields, values và metadata. Một frame có thể có:

- Time;
- Numeric field;
- String field;
- Labels/field metadata;
- Field type;
- Ref ID hoặc thông tin datasource.

Một panel có thể nhận nhiều frames từ một query hoặc nhiều queries.

### 3.3. Transformations

Transformations có thể:

- Join frames;
- Merge series;
- Reduce time series thành một giá trị;
- Organize fields;
- Rename fields;
- Filter fields/rows;
- Group by;
- Add calculated fields;
- Convert field types.

Các bước này có thể thay đổi số hàng, số cột, tên trường, kiểu dữ liệu và giá trị hiển thị.

### 3.4. Field configuration và display formatting

Field configuration có thể quy định:

- Unit;
- Decimals;
- Min/max;
- Thresholds;
- Value mappings;
- Display name;
- Color;
- Overrides.

Một số thuộc tính chỉ tác động trình bày; một số transformations thay đổi data frame thực sự. Cần phân biệt hai nhóm khi đối chiếu CSV.

### 3.5. Visualization

Time series, Stat, Gauge, Table, Bar chart và State timeline có cách trình bày khác nhau. Một con số trên Stat có thể là Reduce result, còn CSV có thể chứa toàn bộ series đầu vào nếu export ở giai đoạn trước Reduce.

## 4. Raw, transformed và formatted data

| Thuật ngữ | Ý nghĩa | Câu hỏi kiểm thử |
|---|---|---|
| Raw query result | Dữ liệu gần với response từ datasource | Query đã trả field/series nào? |
| Data frame | Cấu trúc field/value Grafana xử lý | Có bao nhiêu frames và columns? |
| Transformed data | Kết quả sau các transformation đã áp dụng | Join/filter/reduce đã thay đổi gì? |
| Formatted/display data | Giá trị theo field formatting hoặc cách trình bày | Unit/decimals/mapping có ảnh hưởng export không? |
| CSV artifact | Tệp thực tế được tạo | Tệp có phản ánh đúng chế độ export đã chọn? |

### 4.1. Raw không nhất thiết là backend wire format

Một nút export raw có thể tải data frame trước transformation, chứ không nhất thiết là bytes gốc mà Prometheus/Loki/Tempo trả trên mạng. Muốn kiểm tra wire-level request/response, dùng Query Inspector hoặc công cụ phù hợp.

### 4.2. Formatted không nhất thiết là một loại số khác

Ví dụ giá trị ratio 0.034 có thể hiển thị 3.4%. Giá trị gốc vẫn là 0.034; panel áp unit Percent (0-1) và hiển thị theo phần trăm.

CSV formatted có thể chứa giá trị đã được biểu diễn theo unit/precision hoặc chuỗi hiển thị, tùy cách export. Phải mở file để kiểm tra.

### 4.3. Transformed khác formatted

- Join hai data frames làm thay đổi cấu trúc và nội dung dữ liệu.
- Unit percent chủ yếu thay cách hiển thị.
- Reduce có thể thay cả chuỗi thời gian bằng một giá trị.
- Decimals có thể làm tròn giá trị hiển thị.

Không gom tất cả vào nhãn “format”.

## 5. Ví dụ ratio: 0.034 và 3.4%

Một query trả về:

~~~text
service,ratio
checkout,0.034
payment,0.0125
~~~

Panel được cấu hình unit Percent (0-1), decimals=1 có thể hiển thị:

~~~text
service,Error ratio
checkout,3.4%
payment,1.3%
~~~

### 5.1. Hai biểu diễn có thể cùng ý nghĩa

| Service | Raw ratio | Hiển thị |
|---|---:|---:|
| checkout | 0.034 | 3.4% |
| payment | 0.0125 | 1.3% |

3.4% là 0.034 nhân 100. Việc hiển thị 1 chữ số thập phân cũng làm 1.25% thành 1.3% theo quy tắc làm tròn của formatter.

### 5.2. Khi nào sai?

Nếu người nhận CSV tưởng giá trị 0.034 là 0.034%, họ sẽ đọc sai 100 lần. Nếu một hệ thống downstream parse 3.4% như text thay vì numeric ratio, phép tính tiếp có thể lỗi.

### 5.3. Cách xuất cho phân tích

Nếu CSV dùng để tính toán, ưu tiên numeric value có unit rõ trong header/metadata hoặc tài liệu kèm theo. Nếu dùng cho báo cáo người đọc, formatted percent dễ đọc hơn nhưng cần nêu đó là phần trăm và có thể đã làm tròn.

## 6. Unit và scale

Các đơn vị thường gặp:

| Đại lượng | Giá trị nội bộ minh họa | Cách hiển thị có thể gặp |
|---|---:|---|
| Ratio | 0.25 | 25% |
| Seconds | 1.25 | 1.25 s |
| Milliseconds | 1250 ms hoặc 1.25 s sau scale | 1.25 s |
| Bytes | 1,048,576 | 1 MiB |
| Bytes decimal | 1,000,000 | 1 MB |
| Requests/second | 42.5 | 42.5 req/s |
| Celsius | 37.2 | 37.2 °C |

### 6.1. Không chỉ nhìn con số

1 MB và 1 MiB không cùng số bytes. Seconds và milliseconds khác 1.000 lần. Ratio và percent khác 100 lần về cách biểu diễn.

### 6.2. Kiểm tra unit trong CSV

Ghi lại:

- Unit cấu hình ở field;
- Giá trị raw;
- Giá trị CSV;
- Header;
- Có suffix trong cell không;
- Có scale hay chỉ thêm nhãn;
- Có làm tròn không.

### 6.3. Không tin tên cột một mình

Cột latency_ms có thể chứa giây nếu query đã chia 1000 nhưng header chưa đổi. Đối chiếu query expression, field config và giá trị thực.

## 7. Decimal precision và rounding

### 7.1. Giá trị gốc và số chữ số hiển thị

Một số floating point có thể là 0.03456789. Panel đặt decimals=2 có thể hiển thị 0.03 hoặc 3.46% tùy unit.

CSV raw có thể giữ nhiều chữ số hơn; formatted CSV có thể giữ precision hiển thị hoặc biểu diễn khác.

### 7.2. Rounding tích lũy

Nếu làm tròn từng hàng trước khi cộng, tổng có thể khác cộng raw rồi mới làm tròn.

Ví dụ:

| Raw | Hiển thị 2 decimals |
|---:|---:|
| 0.004 | 0.00 |
| 0.004 | 0.00 |
| 0.004 | 0.00 |
| **Tổng raw** | **0.012** |
| **Tổng các ô đã làm tròn** | **0.00** |

Không dùng formatted values để tái tính tổng nếu cần độ chính xác.

### 7.3. Floating point

Số thập phân có thể không biểu diễn chính xác bằng binary floating point. Khi so sánh, dùng tolerance phù hợp thay vì đòi chuỗi thập phân giống tuyệt đối.

### 7.4. Kiểm thử precision

Ghi:

- Raw numeric;
- Formatted value;
- Decimal setting;
- Rounding rule nếu biết;
- Tolerance chấp nhận;
- Kết quả downstream sau parse.

## 8. Value mappings và thresholds

### 8.1. Value mapping

Một giá trị 0 có thể được hiển thị là Healthy; 1 hiển thị Critical; -1 hiển thị Unknown. CSV raw có thể vẫn chứa 0, 1, -1, còn formatted export có thể biểu diễn text tùy đường export.

### 8.2. Thresholds

Threshold tô đỏ giá trị vượt ngưỡng. CSV thường không tự mang màu threshold theo dạng dữ liệu có cấu trúc. Nếu export chỉ chứa numeric fields, người đọc sẽ không thấy màu hoặc rule.

### 8.3. Không coi màu là giá trị

Màu đỏ có thể do threshold hoặc value mapping. Khi đưa CSV sang hệ thống khác, phải cung cấp threshold/mapping rules nếu người nhận cần diễn giải trạng thái.

### 8.4. Kiểm tra trước/sau

| Raw value | Mapping | Threshold | Ý nghĩa |
|---:|---|---|---|
| 0 | Healthy | Dưới ngưỡng | Bình thường |
| 1 | Critical | Trên ngưỡng | Có lỗi |
| null | No data | Không đánh giá | Thiếu dữ liệu |

Không map null thành Healthy.

## 9. Null, zero, NaN và infinity

Các trạng thái sau phải được giữ riêng:

| Giá trị | Ý nghĩa có thể có | Không được tự hiểu là |
|---|---|---|
| 0 | Đo được bằng 0 | No data |
| null/empty | Không có giá trị cho field/row | Zero |
| NaN | Kết quả không phải số/không xác định | 0 |
| +Inf/-Inf | Vô cực do phép tính hoặc mẫu số | Một số hữu hạn |
| Missing row | Không có record ở thời điểm đó | Healthy |
| Stale sample | Có dữ liệu nhưng đã cũ | Current value |

### 9.1. Tỷ lệ chia cho 0

Error ratio có thể tạo NaN/Inf nếu denominator bằng 0 tùy expression. Cần quyết định cách xử lý trong query và ghi rõ semantics; không tự chuyển thành 0 nếu 0 có nghĩa không có lỗi trên tổng request dương.

### 9.2. CSV representation

CSV không có kiểu null chuẩn thống nhất. Một ô rỗng có thể được parse thành empty string, null hoặc missing tùy importer. Chuỗi NaN/Inf cũng có thể được đọc thành text hoặc numeric special value.

### 9.3. Validation

Đếm riêng:

- Rows có numeric zero;
- Empty cells;
- Nulls;
- NaN/Inf;
- Missing timestamps;
- Missing series.

Không chỉ đếm tổng non-empty cells.

## 10. Timestamp và timezone

### 10.1. Time field có thể được biểu diễn nhiều dạng

- Unix epoch seconds;
- Unix epoch milliseconds;
- RFC3339/ISO 8601;
- Chuỗi local time;
- Timestamp hiển thị theo timezone của dashboard/browser.

Không đoán unit timestamp chỉ từ độ dài file; xác minh field type và export option.

### 10.2. UTC và giờ địa phương

Ví dụ cùng một thời điểm:

~~~text
UTC:                 2026-12-08T02:00:00Z
Asia/Ho_Chi_Minh:    2026-12-08T09:00:00+07:00
~~~

Nếu spreadsheet bỏ timezone suffix, thời điểm có thể bị diễn giải lại theo timezone máy người mở.

### 10.3. Ranh giới from/to

Một query range có thể có điểm đầu/cuối theo step và query API semantics. Khi đối chiếu CSV, ghi:

- From;
- To;
- Timezone;
- Step;
- Có bao gồm boundary hay không;
- Số timestamps;
- Khoảng cách timestamp đầu/cuối.

### 10.4. DST và timezone khác nhau

Một số timezone có daylight saving time. Khi so sánh CSV theo ngày lịch, có thể có ngày 23 hoặc 25 giờ. Không giả định mọi ngày luôn 24 giờ nếu timezone có DST.

### 10.5. Không để Excel tự suy đoán

Với timestamps quan trọng, nhập CSV qua import wizard và chỉ định format/timezone rõ ràng; giữ bản raw có timezone để đối chiếu.

## 11. Labels, legends và field names

### 11.1. Legend không luôn là schema field

Prometheus series có labels như service, region, status. Grafana legend format có thể hiển thị tên gọn; CSV có thể xuất label columns riêng, tên series hoặc frame fields khác nhau theo export mode.

### 11.2. Labels quan trọng phải được giữ

Nếu query group by service, region, CSV cần giữ hai dimensions để người nhận biết mỗi row thuộc scope nào.

### 11.3. Display name có thể thay field name

Field display name hoặc override có thể đổi tên hiển thị. Raw export có thể giữ tên gốc, formatted export có thể sử dụng display name tùy đường export.

### 11.4. Kiểm tra label loss

Trước khi phát hành, so danh sách labels/query grouping với cột CSV. Nếu bỏ region khỏi bảng trong khi số liệu còn cộng chung, người đọc có thể tưởng các regions giống nhau.

### 11.5. Labels có thể chứa dữ liệu nhạy cảm

Hostnames, user identifiers, tenant names và internal URLs có thể lộ trong CSV ngay cả khi panel chỉ hiển thị legend rút gọn. Kiểm tra cả raw columns.

## 12. Wide format và long format

### 12.1. Wide format

~~~csv
Time,checkout,payment
2026-12-08T09:00:00Z,42,18
2026-12-08T09:01:00Z,45,21
~~~

Mỗi series là một cột; dễ so sánh trong spreadsheet nhưng schema có thể thay đổi khi thêm service.

### 12.2. Long format

~~~csv
Time,service,value
2026-12-08T09:00:00Z,checkout,42
2026-12-08T09:00:00Z,payment,18
2026-12-08T09:01:00Z,checkout,45
2026-12-08T09:01:00Z,payment,21
~~~

Mỗi series/time point là một row; dễ ingest vào hệ thống phân tích dạng record.

### 12.3. Grafana không bảo đảm mọi panel export cùng một shape

Data frames, multiple queries, transformations và export options có thể ảnh hưởng định dạng. Cần xem CSV thực tế.

### 12.4. Không tự pivot khi không hiểu keys

Pivot từ long sang wide cần xác định key duy nhất, ví dụ Time + service. Nếu có thêm region hoặc status, thiếu key có thể gộp sai rows.

## 13. Multi-frame và nhiều queries

Một panel có thể có:

- Query A trả time series;
- Query B trả một scalar hoặc series khác;
- Query C từ datasource khác;
- Transformations join các frames.

### 13.1. Export có thể tạo nhiều file/sections

Tùy Grafana version và panel data inspector, nhiều frames có thể được tải riêng, nối hoặc biểu diễn trong CSV theo một cách cụ thể. Không giả định tất cả thành một bảng hoàn chỉnh.

### 13.2. RefId

Giữ mapping A/B/C trong quá trình kiểm thử. Nếu CSV có nhiều frame, ghi frame nào đến từ query nào.

### 13.3. Join before export

Nếu người nhận cần một bảng đã join, phải xác nhận export option có áp dụng panel transformations. Nếu raw export, họ có thể nhận các frames riêng và phải tự join.

### 13.4. Tránh join theo row order

Join theo field keys như service/time/region. Nếu join theo vị trí hàng, dữ liệu thiếu hoặc thứ tự khác nhau có thể ghép nhầm.

## 14. Transformations ảnh hưởng CSV thế nào?

| Transformation | Tác động dữ liệu có thể thấy | Kiểm thử |
|---|---|---|
| Filter fields by name | Bỏ cột | So field inventory |
| Organize fields | Đổi tên/thứ tự/ẩn cột | So headers |
| Reduce | Giảm chuỗi thành giá trị | So rows và calculation |
| Join by field | Ghép frames theo key | So duplicate/missing keys |
| Merge | Kết hợp frames | So labels/timestamps |
| Group by | Tổng hợp rows | So aggregation |
| Add field from calculation | Thêm cột | Recompute độc lập |
| Filter data by values | Bỏ rows | So filter predicate |
| Labels to fields | Chuyển labels thành columns | So cardinality |
| Sort by | Đổi thứ tự | So sort key |

### 14.1. Raw export và transformed export

Nếu tùy chọn export cho phép bật/tắt Apply panel transformations:

- Tắt: có thể lấy frames trước các transformations;
- Bật: có thể lấy kết quả sau transformations.

Đây là cách hiểu khái niệm; kiểm tra đúng UI/version và panel type để biết tùy chọn thực sự áp dụng ở giai đoạn nào.

### 14.2. Field formatting có thể ở giai đoạn khác

Ngay cả khi transformations được áp dụng, unit/decimals/value mappings vẫn có thể được xử lý riêng. Không suy rằng “Apply transformations” đồng nghĩa “Formatted data”.

### 14.3. Reduce và Last not null

Panel Stat có thể hiển thị Last not null của một series. Raw CSV có thể chứa toàn bộ chuỗi; transformed CSV có thể chứa một giá trị; formatted CSV có thể thêm unit. Đây là ba artifact khác nhau.

## 15. Ví dụ: raw series và bảng đã Reduce

Raw response:

~~~csv
Time,Value
2026-12-08T09:00:00Z,10
2026-12-08T09:01:00Z,14
2026-12-08T09:02:00Z,12
~~~

Panel dùng Reduce → Last:

~~~csv
Metric,Value
Checkout RPS,12
~~~

Panel unit requests/sec có thể hiển thị:

~~~text
12 req/s
~~~

### 15.1. Các file trả lời câu hỏi khác nhau

- Raw: diễn biến qua thời gian;
- Reduced: giá trị đại diện theo phép Reduce;
- Formatted: cách đọc theo unit/precision.

Không thể coi raw CSV sai chỉ vì nó có ba rows thay vì một row giống Stat.

## 16. Query Inspector và nguồn đối chiếu

### 16.1. Query Inspector

Dùng Query Inspector để xem:

- Request được gửi;
- Datasource;
- Query targets/refIds;
- Time range/interval;
- Response;
- Timing;
- Error;
- Data frame/result nếu UI cung cấp.

Tên tab/khả năng hiển thị tùy phiên bản.

### 16.2. Inspect panel Data

Panel menu thường có đường Inspect/Data hoặc tương đương. Đây là nơi kiểm tra dữ liệu panel và các lựa chọn tải xuống khi phiên bản hỗ trợ.

### 16.3. Explore

Dùng Explore để chạy cùng query hoặc query tương đương với cùng time range và variables. Đối chiếu kết quả với panel để phát hiện tác động transformations.

### 16.4. Backend query API

Khi cần kiểm tra sâu, dùng endpoint/documentation của datasource/backend theo đúng phiên bản và quyền. Không dùng API undocumented hoặc token Admin để trích xuất dữ liệu vượt quyền.

### 16.5. Bốn artifacts nên lưu

- Query/target definition;
- Query Inspector request/response;
- Raw CSV;
- Transformed/formatted CSV.

Lưu metadata time range, timezone, variable values, Grafana version, datasource UID và export options để tái hiện.

## 17. Đối soát dữ liệu trước và sau định dạng

Một file CSV không được nghiệm thu chỉ vì mở được. Cần các invariant có thể kiểm chứng.

### 17.1. Đếm rows và columns

So sánh:

- Số rows raw;
- Số rows transformed;
- Số columns trước/sau;
- Số frames;
- Số timestamps;
- Số unique series/labels.

Nếu transformation Reduce làm số rows giảm, cần giải thích; nếu không có transformation mà rows giảm bất ngờ, điều tra truncation/export.

### 17.2. Tổng và aggregation

Nếu không có filter/aggregation, tổng giá trị raw và formatted numeric nên khớp trong tolerance tương ứng. Nếu có Group by, tổng sau group cần khớp phép tính độc lập.

### 17.3. Min/max

So sánh min/max trước và sau. Rounding có thể làm các giá trị gần nhau thành bằng nhau; filter/Top N có thể làm extrema biến mất.

### 17.4. Null counts

Đếm null/empty riêng với zero. Nếu formatted export biến null thành chuỗi "N/A", ghi rõ mapping.

### 17.5. Timestamp boundaries

So first/last timestamps, timezone, step và số samples. Mất điểm đầu/cuối có thể do range boundary, missing data hoặc export truncation.

### 17.6. Numeric tolerance

Ví dụ với error ratio, có thể cho tolerance tuyệt đối 0.0001 hoặc theo yêu cầu nghiệp vụ. Không đặt một tolerance chung cho tất cả metrics.

### 17.7. Kiểm tra từng row key

Nếu key là Time + service + region, so số keys và duplicate keys trước/sau. Một join sai có thể tạo duplicate hoặc ghép nhầm mà tổng toàn bảng vẫn giống nhau.

## 18. Ví dụ đối soát ratio

Raw:

~~~csv
service,errors,requests,ratio
checkout,34,1000,0.034
payment,25,2000,0.0125
~~~

Formatted:

~~~csv
service,Error ratio
checkout,3.4%
payment,1.3%
~~~

### 18.1. Tính lại độc lập

- checkout: 34 / 1000 = 0.034 = 3.4%;
- payment: 25 / 2000 = 0.0125 = 1.25%, hiển thị 1.3% nếu làm tròn một chữ số thập phân.

### 18.2. Kiểm tra không so string

Không so "1.3%" với "0.0125" như hai chuỗi. Parse về numeric ratio hoặc percent cùng đơn vị, rồi áp tolerance.

### 18.3. Phát hiện sai scale

Nếu CSV formatted ghi 0.013% thay vì 1.3%, khả năng scale sai 100 lần. Kiểm tra unit formatter và cách downstream import.

## 19. CSV delimiter, quoting và encoding

### 19.1. Comma trong text field

Một log message có comma cần được quote:

~~~csv
Time,Message
2026-12-08T09:00:00Z,"timeout, retrying request"
~~~

### 19.2. Quote trong nội dung

CSV thường escape dấu quote bằng cách nhân đôi:

~~~csv
Message
"He said ""retry"""
~~~

### 19.3. Newline trong field

Một log message có newline có thể nằm trong một quoted field trải qua nhiều dòng vật lý. Không đếm số dòng bằng cách đếm newline thô trong file.

### 19.4. Delimiter theo locale

Một số spreadsheet theo locale có thể mặc định semicolon thay vì comma. File vẫn có thể là CSV hợp lệ nhưng mở thành một cột nếu importer chọn sai delimiter.

### 19.5. UTF-8 và tiếng Việt

Kiểm tra UTF-8 encoding, font và import method. Một số spreadsheet có thể cần BOM hoặc import wizard để nhận encoding đúng; không tự sửa encoding trước khi giữ bản gốc.

### 19.6. Decimal separator

Locale có thể dùng dấu phẩy thập phân. Nếu delimiter cũng là comma, cần quoting/import settings đúng. Không thay dấu chấm thành dấu phẩy bằng find/replace trên toàn file.

## 20. Excel và giới hạn công cụ downstream

CSV là văn bản; Excel hoặc spreadsheet khác áp các giới hạn riêng.

### 20.1. Giới hạn rows/columns

Spreadsheet có thể giới hạn số hàng/cột hoặc số chữ số có độ chính xác được giữ. File CSV lớn hơn giới hạn của ứng dụng vẫn có thể tồn tại hợp lệ nhưng không thể hiển thị toàn bộ trong một worksheet.

### 20.2. Leading zeros

Giá trị "00123" có thể bị Excel diễn giải thành số 123. Nếu đây là service code hoặc identifier, import cột dưới dạng Text.

### 20.3. Long integers

Một ID dài có thể bị chuyển sang scientific notation hoặc mất precision. Giữ ID dưới dạng text.

### 20.4. Date auto-conversion

Một label như 01-02 có thể bị parse thành ngày. Xác định schema cột khi import.

### 20.5. Không dùng Excel preview làm nguồn chân lý

Đối chiếu CSV raw bằng parser hoặc công cụ có schema kiểm soát, rồi mới mở spreadsheet cho người dùng.

## 21. CSV formula injection và dữ liệu không tin cậy

CSV có thể chứa log messages, usernames, labels hoặc text lấy từ hệ thống bên ngoài. Một số spreadsheet có thể diễn giải cell bắt đầu bằng các ký tự như =, +, - hoặc @ thành công thức.

### 21.1. Rủi ro

Một giá trị text không tin cậy có thể được spreadsheet thực thi như công thức khi người nhận mở file. Điều này có thể dẫn đến đọc dữ liệu ngoài ý hoặc hành vi nguy hiểm trong môi trường người nhận.

### 21.2. Phòng ngừa

- Phân loại CSV là dữ liệu hay spreadsheet input;
- Kiểm tra cell text không tin cậy;
- Dùng quy trình sanitize/escape được tổ chức phê duyệt khi tạo file cho spreadsheet;
- Giữ raw evidence riêng, access-controlled;
- Không tự thêm prefix làm thay đổi dữ liệu mà không ghi nhận;
- Hướng dẫn người nhận import cột dạng text khi phù hợp;
- Không mở file không rõ nguồn với quyền spreadsheet nhạy cảm.

### 21.3. Không sửa dữ liệu chứng cứ âm thầm

Nếu cần neutralize công thức, giữ bản raw restricted và tạo bản sanitized riêng có mô tả. Ghi lại cách xử lý để người dùng không nhầm artifact đã biến đổi với nguồn gốc.

## 22. Bảo mật và quyền truy cập khi xuất CSV

### 22.1. CSV có thể chứa nhiều dữ liệu hơn panel

Panel chỉ hiển thị 5 columns nhưng raw frame có thể có labels/fields khác. Raw export đôi khi chứa thông tin không xuất hiện trên visualization.

### 22.2. Kiểm tra PII và secrets

Rà soát:

- User IDs/email;
- IP addresses;
- Hostnames;
- Tenant identifiers;
- Internal URLs;
- Trace IDs;
- Session/correlation IDs;
- Log payloads;
- Tokens/passwords/API keys.

Trace IDs không nhất thiết là bí mật xác thực, nhưng có thể mở đường tới dữ liệu trace nội bộ và cần phân loại.

### 22.3. RBAC

Dashboard Viewer access và quyền tải dữ liệu phải được kiểm tra theo deployment. Không giả định ẩn panel hoặc biến UI là kiểm soát dữ liệu. Datasource/backend permissions và tenant isolation mới là lớp bảo vệ dữ liệu.

### 22.4. File rời khỏi Grafana

Khi CSV được gửi email hoặc tải xuống máy cá nhân, RBAC Grafana không tự bảo vệ bản sao đó. Cần retention, encryption, recipient approval và cleanup theo policy.

### 22.5. Không ghi credentials vào CSV

Không export request headers, bearer tokens, datasource passwords hoặc URLs có secrets. Khi lưu Query Inspector evidence, redact authorization headers.

## 23. Nhiều datasources và kết quả hỗn hợp

Một panel có thể kết hợp Prometheus metrics với Loki logs hoặc các nguồn khác qua transformations.

### 23.1. Field types không đồng nhất

- Time;
- Number;
- String;
- Labels;
- Log body;
- Trace attributes.

CSV không lưu đầy đủ type metadata. Người nhận cần schema/data dictionary.

### 23.2. Timestamp alignment

Metrics sample mỗi 15 giây và logs xuất hiện theo event timestamps không nhất thiết có cùng rows. Join phải dùng time window/key hợp lý, không chỉ ghép theo index.

### 23.3. Missing matches

Một service có metric nhưng không có logs trong khoảng thời gian không đồng nghĩa query hỏng. Join mode có thể bỏ row hoặc để null; cần ghi semantics.

### 23.4. Không gộp units khác nhau

Latency milliseconds và request count không thể cộng cùng cột. Nếu export một frame rộng, mỗi field phải có unit rõ.

## 24. Kiểm thử transformations cụ thể

| Transformation | Kiểm tra trước/sau |
|---|---|
| Reduce | Phép Reduce, field và rows còn lại |
| Join by field | Join keys, cardinality, unmatched rows |
| Merge | Frame alignment và duplicate timestamps |
| Group by | Group keys và aggregation function |
| Organize fields | Headers, order, hidden columns |
| Filter data | Predicate và rows bị loại |
| Labels to fields | Labels thành cột, unique keys |
| Add field from calculation | Công thức và unit |
| Sort by | Sort key, không thay giá trị |
| Limit | Có truncation hay Top N chủ ý |

### 24.1. Reduce Last vs Last not null

Hai lựa chọn có thể cho kết quả khác nếu điểm cuối là null. Kiểm tra semantics và freshness.

### 24.2. Join by field

Ví dụ join theo service + region + Time bucket. Nếu chỉ join service trong khi có nhiều regions, có thể nhân row hoặc ghép nhầm.

### 24.3. Group by

Nếu Group by status và sum errors, phải xác minh các rows đã được aggregate theo đúng scope. Đối chiếu với query tổng độc lập.

## 25. Quy trình export có thể tái hiện

1. Ghi dashboard UID và revision.
2. Ghi Grafana version, datasource/plugin versions.
3. Chọn absolute time range và timezone.
4. Ghi toàn bộ variable selections.
5. Xác nhận query status và freshness.
6. Mở Query Inspector, lưu request/response evidence đã redact.
7. Mở panel Inspect/Data.
8. Ghi tùy chọn export: raw/formatted, apply transformations, Excel mode nếu có.
9. Xuất CSV gốc và lưu nguyên bản.
10. Nếu cần, xuất thêm transformed/formatted CSV.
11. Đọc file bằng parser có schema rõ.
12. Đối chiếu row count, columns, units, timestamps, nulls và totals.
13. Kiểm tra privacy/formula injection.
14. Ghi sai khác và kết luận PASS/FAIL.
15. Lưu artifact và metadata theo policy.

### 25.1. Đặt tên file

~~~text
checkout-error-ratio_prod_2026-12-08T0900Z-1000Z_raw.csv
checkout-error-ratio_prod_2026-12-08T0900Z-1000Z_transformed.csv
checkout-error-ratio_prod_2026-12-08T0900Z-1000Z_formatted.csv
~~~

Tên file thể hiện scope/time/representation. Chỉ dùng suffix raw/transformed/formatted nếu đã xác minh chính xác export path.

### 25.2. Export không thay thế dashboard link

CSV không giữ tương tác. Khi người nhận cần điều tra, cung cấp dashboard URL có quyền phù hợp và cùng time range.

## 26. Ma trận kiểm thử đối chiếu

| ID | Hạng mục | PASS khi |
|---|---|---|
| C-01 | Query identity | RefId/datasource/query đúng |
| C-02 | Time range | From/to/timezone/step ghi rõ |
| C-03 | Variables | Values và interpolation đúng |
| C-04 | Raw frames | Số frames/fields được ghi |
| C-05 | Transformations | Bật/tắt export option đúng |
| C-06 | Formatted mode | Đã xác minh hành vi UI/version |
| C-07 | Units | Không sai scale |
| C-08 | Decimals | Rounding/tolerance được ghi |
| C-09 | Value mappings | Không nhầm text với raw number |
| C-10 | Null/zero | Được phân biệt |
| C-11 | NaN/Inf | Không bị đổi âm thầm |
| C-12 | Timestamp | Unit/timezone đúng |
| C-13 | Boundaries | First/last sample hợp lý |
| C-14 | Labels | Không mất scope keys |
| C-15 | Wide/long | Shape đúng với consumer |
| C-16 | Multi-frame | Mọi frames được xử lý rõ |
| C-17 | Row count | Không truncation ngoài ý |
| C-18 | Column count | Không mất field quan trọng |
| C-19 | Totals | Reconcile theo tolerance |
| C-20 | Min/max | Sai khác có giải thích |
| C-21 | Duplicate keys | Không có duplicates ngoài ý |
| C-22 | CSV syntax | Quoting/delimiter hợp lệ |
| C-23 | Encoding | Tiếng Việt/Unicode đúng |
| C-24 | Spreadsheet import | IDs/timestamps không bị auto-convert sai |
| C-25 | Formula injection | Text không tin cậy được xử lý |
| C-26 | Privacy | Không lộ secrets/PII ngoài scope |
| C-27 | RBAC | User được phép export đúng phạm vi |
| C-28 | Reproducibility | Có metadata và source revision |
| C-29 | Downstream parse | Schema/units được hiểu đúng |
| C-30 | Rollback/evidence | Giữ bản gốc và audit trail |

PASS/FAIL/BLOCKED/NOT APPLICABLE phải kèm evidence. File mở được chưa đủ chứng minh dữ liệu đúng.

## 27. Case study: CSV ratio khác panel

### 27.1. Hiện tượng

Panel Stat hiển thị 3.4%, nhưng CSV tải xuống có 0.034. Người dùng báo cáo CSV bị sai.

### 27.2. Điều tra

- Query trả raw ratio 0.034;
- Field unit là Percent (0-1);
- Panel hiển thị 3.4%;
- CSV export mode lấy numeric frame trước display formatting.

### 27.3. Kết luận

Hai giá trị có thể tương đương về mặt toán học. CSV raw phù hợp phân tích số; panel formatted phù hợp đọc nhanh.

### 27.4. Khắc phục

- Ghi rõ unit ratio;
- Nếu cần, xuất bản formatted riêng;
- Không đổi raw 0.034 thành 3.4 mà không đổi unit/header;
- Đối soát bằng cách chuyển về cùng scale.

## 28. Case study: CSV thiếu rows sau khi Reduce/Filter

### 28.1. Hiện tượng

Panel Table hiển thị 100 services, nhưng CSV raw chỉ có 100 rows còn transformed export chỉ có 10 rows.

### 28.2. Nguyên nhân giả định

Panel transformation Filter data by values giữ Top 10; export option apply transformations đang bật. Một người khác export raw nên nhận đủ 100 rows.

### 28.3. Điều tra

- So Query Inspector response;
- So Data frames trước transformations;
- Kiểm tra transformation order;
- Kiểm tra export option;
- So row keys và filter predicate.

### 28.4. Kết luận

Hai file trả lời hai câu hỏi khác nhau. Raw chứa dữ liệu nguồn; transformed chứa bảng Top 10 theo logic panel. Cần đặt tên và mô tả đúng, tránh gửi nhầm như dữ liệu đầy đủ.

## 29. Case study: Excel làm sai timestamp và ID

### 29.1. Hiện tượng

CSV có timestamp UTC và identifier bắt đầu bằng 0. Khi mở trực tiếp trong spreadsheet, thời gian đổi giờ và identifier mất số 0 đầu.

### 29.2. Nguyên nhân

Spreadsheet tự nhận diện date/time theo locale và chuyển identifier thành numeric.

### 29.3. Khắc phục

- Giữ raw CSV nguyên bản;
- Import qua wizard;
- Chọn UTF-8/delimiter;
- Đặt identifier columns là Text;
- Đặt timestamp format/timezone rõ;
- Kiểm tra first/last timestamps sau import;
- Lưu bản đã nhập dưới tên khác.

## 30. Lab: xuất và đối chiếu raw/transformed/formatted CSV

### 30.1. Điều kiện

- Grafana lab có panel Table hoặc Time series;
- Prometheus/TestData datasource có data;
- Có một transformation và field unit/decimals;
- Có quyền Inspect/Data và download theo role;
- Không dùng dữ liệu production nhạy cảm;
- Có spreadsheet hoặc CSV parser để đối chiếu.

Nếu UI/version không có một lựa chọn export, ghi NOT APPLICABLE thay vì tự giả lập rằng feature có.

### 30.2. Bước A — Tạo dữ liệu ratio

Ví dụ PromQL nếu metric có thật:

~~~promql
sum by (service) (
  rate(http_requests_total{
    environment="lab",
    status_code=~"5.."
  }[5m])
)
/
sum by (service) (
  rate(http_requests_total{environment="lab"}[5m])
)
~~~

Nếu metric schema khác, thay selectors và ghi rõ.

### 30.3. Bước B — Tạo panel

- Visualization: Table hoặc Stat;
- Field unit: Percent (0-1) nếu ratio raw trong [0,1];
- Decimals: 1;
- Display name: Error ratio;
- Threshold minh họa;
- Giữ query refId rõ.

### 30.4. Bước C — Thêm transformation

Thêm Organize fields hoặc Filter data by values để thay đổi columns/rows. Ghi số rows/fields trước và sau.

### 30.5. Bước D — Ghi baseline raw

Dùng Query Inspector/Inspect Data để ghi:

- Query;
- Raw frames;
- Field names/types;
- Raw numeric values;
- Row count;
- Null count;
- Time range/timezone.

### 30.6. Bước E — Export các chế độ có sẵn

Trong Inspect/Data hoặc panel menu của Grafana version thực tế, ghi những tùy chọn có thật:

- Raw/before transformations nếu có;
- Apply panel transformations nếu có;
- Formatted data nếu có;
- Download for Excel nếu có.

Không giả định mọi tùy chọn có mặt trên mọi phiên bản hoặc panel.

### 30.7. Bước F — Đọc file bằng parser

Kiểm tra:

- UTF-8;
- Delimiter;
- Header;
- Rows/columns;
- Quotes/newlines;
- Decimal;
- Timestamp;
- Nulls;
- Units;
- Leading zeros.

### 30.8. Bước G — Reconcile

Tính lại ratio từ errors/requests nếu có. So 0.034 với 3.4% theo scale; kiểm tra rounding. Đối chiếu transformed rows với filter/group logic.

### 30.9. Bước H — Thử spreadsheet

Import thay vì double-click nếu cần schema control. Đặt ID là Text, timestamp timezone rõ. Kiểm tra không có formula cells ngoài ý.

### 30.10. Bước I — Bảo mật

Rà soát columns/labels/log fields có PII, internal hostnames, tenant IDs hoặc secrets. Test bằng role được phép export.

### 30.11. Bước J — Báo cáo

| Hạng mục | Raw | Transformed | Formatted |
|---|---|---|---|
| Rows | | | |
| Columns | | | |
| Frames | | | |
| Units | | | |
| Decimals | | | |
| Nulls | | | |
| Timestamp/timezone | | | |
| Transformations | | | |
| Numeric totals | | | |
| Data privacy | | | |
| Export option | | | |

Kết luận file nào phù hợp phân tích, file nào phù hợp báo cáo, và những sai khác nào đã được giải thích.

## 31. Bài tập tự đánh giá

### Bài A — Ratio

Raw ratio 0.034, panel hiển thị 3.4%. Hai giá trị có mâu thuẫn không? Cần ghi unit gì?

### Bài B — Rounding

Ba giá trị 0.004 được hiển thị 2 decimals thành 0.00. Vì sao cộng các ô formatted có thể khác tổng raw?

### Bài C — Null

Một panel hiển thị No data, CSV có ô rỗng. Có thể thay bằng zero không? Nêu tác động.

### Bài D — Timezone

CSV timestamp là 02:00Z, spreadsheet hiển thị 09:00 local. Có thể là cùng thời điểm không? Cần giữ metadata gì?

### Bài E — Transformations

Raw có 100 rows, transformed có 10. Hãy nêu ít nhất ba kiểm tra trước khi kết luận export bị truncation.

### Bài F — Wide/long

Khi nào wide phù hợp spreadsheet, khi nào long phù hợp ingest/pivot? Nêu key cho phép pivot đúng.

### Bài G — Field display name

Legend hiển thị Checkout RPS, CSV header là Value. Vì sao có thể xảy ra? Cần kiểm tra đâu?

### Bài H — Unit

CSV chứa 1,048,576 bytes nhưng panel ghi 1 MiB. Hai giá trị có tương đương không?

### Bài I — Excel identifier

Identifier 001234 bị chuyển thành 1234. Làm sao import đúng và giữ bản chứng cứ?

### Bài J — Formula injection

Một log message bắt đầu bằng dấu =. Rủi ro khi mở CSV trong spreadsheet là gì? Đề xuất cách xử lý.

### Bài K — Multiple frames

Panel có Query A và Query B, export cho hai frames riêng. Vì sao không thể cộng hai files theo row index?

### Bài L — Percentile

CSV sau Reduce có một giá trị p95, raw có histogram buckets. File nào dùng để tính lại quantile? Cần query nào?

### Bài M — Privacy

Raw export có thêm hostname và tenant ID không thấy trên panel. Cần thay đổi gì trong quy trình chia sẻ?

### Bài N — Reconciliation

Thiết kế checklist gồm row count, unique keys, sum, min/max, nulls và timestamp boundaries.

### Bài O — Reproducibility

Liệt kê metadata tối thiểu để một người khác xuất lại cùng CSV từ Grafana.

## 32. Checklist trước khi gửi CSV

- [ ] Đã xác định người nhận cần raw, transformed hay formatted data.
- [ ] Đã ghi Grafana version và datasource plugin.
- [ ] Đã ghi dashboard UID, panel và query refIds.
- [ ] Đã ghi time range, timezone và variables.
- [ ] Đã lưu Query Inspector evidence đã redact.
- [ ] Đã ghi export options chính xác.
- [ ] Đã phân biệt data frames với backend wire response.
- [ ] Đã kiểm tra transformations có được áp dụng không.
- [ ] Đã kiểm tra field units và scale.
- [ ] Đã kiểm tra decimals và rounding.
- [ ] Đã kiểm tra value mappings và thresholds.
- [ ] Đã phân biệt zero, null, NaN, Inf và stale.
- [ ] Đã kiểm tra timestamp unit/timezone/boundaries.
- [ ] Đã kiểm tra labels, legends và display names.
- [ ] Đã kiểm tra wide/long format.
- [ ] Đã kiểm tra multi-frame behavior.
- [ ] Đã đối chiếu row/column counts.
- [ ] Đã đối chiếu totals/min/max/unique keys.
- [ ] Đã kiểm tra CSV quoting/delimiter/newlines.
- [ ] Đã kiểm tra UTF-8 và decimal locale.
- [ ] Đã kiểm tra Excel auto-conversion/precision limits.
- [ ] Đã kiểm tra formula injection.
- [ ] Đã rà soát PII, secrets, hostnames và tenant data.
- [ ] Đã test role/RBAC và datasource scope.
- [ ] Đã giữ bản raw và bản sanitized riêng nếu cần.
- [ ] Đã ghi data dictionary/units cho người nhận.
- [ ] Đã kiểm tra downstream parser.
- [ ] Đã ghi sai khác trước/sau định dạng.
- [ ] Có dashboard URL/runbook nếu cần điều tra tiếp.
- [ ] Có retention/cleanup theo policy.

## 33. Ghi nhớ

**CSV không tự động là bản sao của những gì người dùng nhìn thấy trên Grafana panel.** Dữ liệu có thể đi qua datasource response, data frames, transformations, field formatting và export path. Một file raw có thể giữ ratio 0.034 trong khi panel hiển thị 3.4%; một file transformed có thể chỉ còn Top 10 rows; formatted values có thể được làm tròn hoặc biểu diễn thành text. Những khác biệt này chỉ đúng khi chúng được hiểu, ghi nhận và kiểm tra.

Khi xuất, hãy chốt query, time range, timezone, variables và export options. Đối chiếu unit/scale, precision, null/zero, labels, timestamps, row keys, totals và frames; kiểm tra CSV syntax, locale, Excel conversions, privacy và formula injection. Giữ bản gốc, ghi rõ mọi transformation và tạo bản sanitized riêng khi cần.

Quy trình tốt là **xác định mục đích → lưu bằng chứng query → xuất từng representation → parse có schema → đối soát → rà soát bảo mật → phát hành**. CSV chỉ sẵn sàng để sử dụng khi người nhận biết chính xác dữ liệu đại diện cho điều gì, đơn vị nào, khoảng thời gian nào và những biến đổi nào đã được áp dụng.
