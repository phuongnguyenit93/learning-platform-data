# Phân tích chi phí của phép ghép và biến đổi phía trình duyệt

## Mục tiêu học tập

Sau bài học, người học có thể:

- Mô tả luồng dữ liệu từ query Prometheus/Loki/Tempo qua Grafana data frames, transformations đến visualization trên trình duyệt.
- Phân biệt chi phí **thực thi truy vấn ở backend**, **truyền dữ liệu**, **biến đổi data frames** và **render giao diện**.
- Giải thích vì sao một panel chỉ hiển thị vài dòng vẫn có thể truy vấn và tải hàng trăm nghìn samples/series trước khi transformation lọc chúng.
- Ước lượng ảnh hưởng của số rows, fields, series, labels, bytes, query targets, repeated panels và dashboard refresh.
- Phân biệt Join by field, Merge, Concatenate fields, Reduce, Group by, Filter fields, Labels to fields và các phép biến đổi thường gặp.
- Phân tích rủi ro **row explosion** khi join bằng khóa không duy nhất hoặc dữ liệu có nhiều bản ghi cùng khóa.
- Chọn đúng nơi xử lý: PromQL/LogQL/TraceQL, recording rules, backend aggregation, Grafana transformations hay visualization.
- Tối ưu query scope, time range, step, max data points, variable refresh, repeated panels và số series trước khi tối ưu giao diện.
- Dùng Query Inspector, panel data inspection, query statistics và công cụ đo trình duyệt để tìm bottleneck có bằng chứng.
- Thiết kế benchmark trước/sau có cùng dữ liệu, time range, variables và điều kiện chạy; tránh kết luận dựa trên một lần tải.
- Xây dựng dashboard nhiều nguồn dữ liệu vừa nhẹ vừa giữ đúng semantics, labels, units và khả năng drilldown.

## 1. Vì sao một dashboard có thể chậm dù chỉ có vài panel?

Một dashboard Grafana có sáu panels nhưng mỗi panel chạy ba queries, một panel lặp theo 20 instances và một biến Query liệt kê hàng nghìn services. Sau khi query, Grafana còn join hai data frames lớn, chuyển labels thành fields, tính toán và render hàng nghìn points.

Người xem chỉ thấy vài biểu đồ. Nhưng trước khi nhìn thấy chúng, hệ thống có thể đã:

- Gửi nhiều query tới Prometheus, Loki hoặc Tempo.
- Đọc hàng nghìn time series và nhiều samples cho mỗi series.
- Truyền một lượng lớn dữ liệu qua network.
- Tạo data frames gồm nhiều rows/columns.
- Ghép các bảng, sắp xếp, lọc và tính toán trên data frames.
- Cấp phát objects, tính scales, tạo paths/markers, legends và tooltips.
- Lặp lại toàn bộ quá trình khi đổi biến, đổi time range hoặc auto-refresh.

**Số panel nhìn thấy không phải thước đo đủ để đánh giá chi phí.** Cần xem toàn bộ đường đi của dữ liệu.

## 2. Mô hình chi phí từ query tới pixel

~~~mermaid
flowchart TD
    A["Dashboard load / variable change / refresh"] --> B["Variable queries"]
    B --> C["Panel targets và datasource queries"]
    C --> D["Backend query execution"]
    D --> E["Response: series / samples / data frames"]
    E --> F["Network transfer và decoding"]
    F --> G["Grafana transformations"]
    G --> H["Field config / calculations"]
    H --> I["Visualization render"]
    I --> J["Legend / tooltip / interaction"]
    K["Time range, step, max data points"] --> C
    L["Cardinality và query scope"] --> D
    M["Rows × fields × joins"] --> G
    N["Panels × series × points"] --> I
~~~

Đây là mô hình khái niệm. Với Grafana tiêu chuẩn, panel transformations thường được áp dụng lên dữ liệu trả về trước khi visualization render, phổ biến là ở phía frontend. Tuy nhiên một số data source expressions, backend processing, query caching và plugin paths có thể thực thi ở nơi khác tùy phiên bản/cấu hình. Khi tối ưu, xác minh execution path thực tế thay vì giả định mọi phép tính đều chạy trong browser.

### 2.1. Bốn nhóm chi phí

| Nhóm | Công việc | Dấu hiệu |
| --- | --- | --- |
| Query/backend | Đọc series, scan logs/traces, aggregate | Query duration cao, timeout, backend CPU |
| Transfer/decode | Gửi response, parse payload, tạo data frames | Response bytes lớn, network/JSON decode |
| Transform | Join, group, reduce, filter, calculate | Browser CPU/memory tăng sau khi query xong |
| Render/interaction | Vẽ points, axes, legends, tooltips | UI lag, scroll chậm, tab memory cao |

Một dashboard có thể có nhiều bottlenecks cùng lúc. Giảm query duration không chắc cải thiện render nếu vẫn trả quá nhiều series; ẩn legend không chắc giảm transfer nếu payload vẫn lớn.

## 3. Mô hình ước lượng kích thước dữ liệu

Với một query time series, có thể ước lượng số điểm:

\[
N_{\text{points}} \approx N_{\text{series}} \times N_{\text{samples per series}}
\]

Nếu một query trả 800 series và mỗi series có 1.000 samples:

\[
800 \times 1.000 = 800.000 \text{ points}
\]

Nếu có 12 targets gần tương tự, tổng points có thể lên tới hàng triệu trước transformations.

Đối với bảng:

\[
N_{\text{cells}} = N_{\text{rows}} \times N_{\text{fields}}
\]

Ví dụ 50.000 rows × 18 fields = 900.000 cells. Các cell có strings dài, nested values hoặc labels lớn còn tốn nhiều bộ nhớ hơn một số nguyên đơn giản.

### 3.1. Ước lượng không phải số đo bộ nhớ

Số points/cells giúp nhận diện quy mô, nhưng không thể chuyển trực tiếp thành MB RAM chính xác. JSON payload, JavaScript object overhead, string storage, typed arrays, data frames và copies trung gian có chi phí khác nhau. Hãy dùng nó để so sánh tương đối và xác nhận bằng công cụ đo.

### 3.2. Một refresh có thể tạo nhiều bản sao tạm thời

Một transformation có thể tạo output frame mới trong khi input frame vẫn tồn tại. Nhiều bước liên tiếp có thể làm tăng peak memory, đặc biệt với wide tables và joins. Không mặc định rằng chỉ có một bản dữ liệu trong bộ nhớ.

## 4. Phân biệt series, samples, rows và fields

Những khái niệm này liên quan nhưng không thể thay thế nhau:

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| Time series | Một chuỗi samples có labels | CPU của một instance |
| Sample/point | Một giá trị tại timestamp | CPU = 0,72 tại 10:05 |
| Row | Một bản ghi trong data frame/table | Một instance hoặc một timestamp |
| Field/column | Một thuộc tính trong data frame | time, value, service, instance |
| Data frame | Cấu trúc bảng chứa fields và values | Kết quả một query sau chuyển đổi |
| Series cardinality | Số chuỗi phân biệt theo label sets | 5.000 series |

Một Prometheus response có 500 series × 600 samples không tương đương một Table 500 rows × 600 columns; hình dạng data frame sau query phụ thuộc query format và plugin.

### 4.1. Cardinality khác số samples

Cardinality chủ yếu nói số label sets/time series khác nhau. Một query có ít series nhưng range dài có thể trả nhiều samples; một query có range ngắn nhưng hàng trăm nghìn series vẫn nặng vì cardinality và metadata.

### 4.2. Fields có thể phình to dù rows ít

Một Join có thể biến hai frames hẹp thành một frame rộng với hàng chục fields. Field names, labels, string values và nulls cũng góp phần tăng chi phí.

## 5. Transformations chạy ở đâu và có chi phí gì?

Grafana transformations cho phép đổi hình dạng dữ liệu trả về từ queries trước khi panel vẽ. Trong luồng dashboard thông thường, transformations là một phần của pipeline phía Grafana frontend; do đó chúng có thể tiêu thụ CPU và memory trên máy người xem. Một số loại xử lý/expressions khác có thể chạy server-side hoặc trong data source/plugin; cần phân biệt cụ thể.

### 5.1. Transformation không tự làm query backend nhẹ hơn

Ví dụ:

~~~text
Prometheus trả 100.000 rows
        ↓
Filter data by values giữ lại 20 rows
        ↓
Table chỉ hiển thị 20 rows
~~~

Nếu filter xảy ra sau khi query response đã được nhận, backend vẫn có thể đã thực hiện và truyền 100.000 rows. Đây là giảm dữ liệu ở bước trình bày/biến đổi, không phải giảm dữ liệu đã đọc từ nguồn.

### 5.2. Đẩy công việc về nơi phù hợp

Nếu có thể biểu đạt đúng ở PromQL/LogQL/TraceQL hoặc backend query, lọc/aggregate trước khi truyền thường giúp giảm cả query output và browser work. Tuy nhiên không chuyển phép tính sang backend một cách mù quáng: cần giữ semantics, quyền và khả năng drilldown.

### 5.3. Server-side processing có thể hữu ích

Recording rules, materialized/rollup metrics, backend aggregation hoặc data source query có thể giảm dữ liệu phải tải. Chúng cần được vận hành, cập nhật và kiểm chứng như một phần của hệ thống observability.

## 6. Phân tích từng transformation

| Transformation | Mục đích | Rủi ro chi phí/độ đúng |
| --- | --- | --- |
| Join by field | Ghép frames theo khóa | Row explosion, sort/hash, output rộng |
| Merge | Hợp nhất frames/series phù hợp | Nhiều fields/series, khóa không tương thích |
| Concatenate fields | Ghép fields của các frames | Wide table, alignment/nulls |
| Reduce | Rút series về giá trị tổng hợp | Có thể bỏ mất spikes/trend |
| Group by | Nhóm theo fields và tính aggregation | Nhiều groups, grouping sai mẫu số |
| Filter data by values | Lọc rows theo điều kiện | Lọc sau query không giảm backend work |
| Filter fields by name | Giữ/bỏ columns | Có thể giảm pipeline sau bước filter, không nhất thiết giảm query transfer |
| Organize fields | Đổi tên/sắp xếp/ẩn fields | Thường là presentation; không phải security |
| Labels to fields | Chuyển labels thành columns | Tăng số fields và rows |
| Series to rows | Chuyển series thành hàng | Có thể tạo table rất dài |
| Add field from calculation | Tính field mới | Tạo thêm cột và CPU work |
| Partition by values | Tách frame/series theo giá trị | Số partitions có thể tăng mạnh |
| Prepare time series | Định dạng lại data frames cho chart | Cần alignment/time fields phù hợp |

Tên, option và hành vi cụ thể có thể thay đổi theo Grafana version. Dùng panel editor để kiểm tra đúng transformation đang được triển khai.

## 7. Join by field: khi hai bảng gặp nhau

Ví dụ query A trả:

| instance | cpu_cores |
| --- | ---: |
| api-1 | 1,2 |
| api-2 | 0,8 |

Query B trả:

| instance | memory_gib |
| --- | ---: |
| api-1 | 2,4 |
| api-2 | 1,9 |

Join by field theo `instance` tạo:

| instance | cpu_cores | memory_gib |
| --- | ---: | ---: |
| api-1 | 1,2 | 2,4 |
| api-2 | 0,8 | 1,9 |

Đây là một trường hợp one-to-one rõ ràng.

### 7.1. Join key phải duy nhất trong phạm vi mong đợi

Nếu query A có nhiều rows cho cùng instance (ví dụ mỗi timestamp một row), còn query B cũng có nhiều rows cho instance, một join chỉ theo instance có thể tạo nhiều kết hợp giữa các rows trùng key. Kết quả không chỉ lớn hơn mà còn có thể sai về ngữ nghĩa.

### 7.2. Join theo timestamp và instance

Khi hai time series có dữ liệu theo thời gian, khóa join thường cần gồm cả instance và timestamp (hoặc một cách căn chỉnh thời gian rõ ràng). Nếu một query có step 15s, query kia step 30s, timestamp không khớp có thể sinh nhiều nulls hoặc bỏ rows.

### 7.3. Inner join và outer join

- **Inner join:** chỉ giữ các khóa khớp ở cả hai phía.
- **Outer join:** có thể giữ cả các khóa chỉ xuất hiện ở một phía, với fields bên còn lại là null tùy loại join.

Chọn loại join theo câu hỏi. Nếu một service thiếu metric memory, inner join có thể làm mất hẳn service đó; outer join có thể giữ row nhưng phải xử lý null có ý nghĩa.

### 7.4. Không dùng join để che missing data

Một null trong output có thể nghĩa query không có sample, scrape gap, instance không tồn tại hoặc keys không khớp. Không thay mọi null bằng 0 nếu zero không phải giá trị đo thực.

## 8. Row explosion: chi phí khi khóa join bị trùng

Giả sử khóa `instance=api-1` có 40 rows ở frame A và 60 rows ở frame B. Nếu join xử lý tất cả các kết hợp giữa các rows cùng key, nhóm khóa đó có thể tạo:

\[
40 \times 60 = 2.400 \text{ row combinations}
\]

Nếu có 100 instances với multiplicity tương tự:

\[
100 \times 40 \times 60 = 240.000 \text{ combinations}
\]

Đây là minh họa cho phép ghép many-to-many; output cụ thể phụ thuộc loại join, key và cách Grafana transformation xử lý frames. Không phải mọi Join by field đều luôn tạo Cartesian product như ví dụ; nhưng **duplicate keys là dấu hiệu phải kiểm tra cardinality và semantics ngay**.

### 8.1. Công thức tổng quát để nhận diện rủi ro

Với mỗi khóa \(k\), gọi \(a_k\) là số rows ở frame A và \(b_k\) là số rows ở frame B. Số kết hợp tiềm năng trong many-to-many join là:

\[
N_{\text{joined}} \approx \sum_k a_k b_k
\]

Nếu key duy nhất ở cả hai phía, mỗi \(a_k\) và \(b_k\) không vượt quá 1, nên kết quả nhỏ. Nếu duplicate nhiều, số rows có thể tăng nhanh.

### 8.2. Cách phát hiện trước khi merge

- Kiểm tra uniqueness của key trong từng frame.
- Đếm rows theo key trước khi join.
- So số rows input/output trong panel Inspect/Data.
- Xác định rõ one-to-one, one-to-many hay many-to-many.
- Kiểm tra timestamps và label sets có cùng granularity.

### 8.3. Cách sửa

1. Chọn khóa đầy đủ hơn: `service + instance + time` thay vì chỉ `service`.
2. Aggregate mỗi frame về đúng grain trước khi join.
3. Loại bỏ dimensions không cần thiết ở query.
4. Dùng một query/backend view trả sẵn bảng đã join nếu đó là mô hình dữ liệu phù hợp.
5. Nếu mục tiêu chỉ là so sánh hai số Stat, Reduce mỗi series về một giá trị có chủ đích trước khi ghép.

Không aggregate trước join nếu điều đó làm mất khả năng điều tra instance/time cần thiết.

## 9. Join theo thời gian: alignment là một phần của chi phí

Hai queries có thể trả data frames với:

- Các timestamps khác nhau.
- Step khác nhau.
- Missing samples khác nhau.
- Time zones/precision khác nhau khi chuyển đổi.
- Một query là range series, query kia là instant value.

### 9.1. Ví dụ

| Timestamp | CPU |
| --- | ---: |
| 10:00:00 | 0,50 |
| 10:00:15 | 0,60 |
| 10:00:30 | 0,55 |

| Timestamp | Memory |
| --- | ---: |
| 10:00:00 | 2,1 |
| 10:00:30 | 2,3 |

Nếu join theo timestamp, dòng 10:00:15 có memory null. Đó không nhất thiết là memory bằng 0; query B đơn giản không có sample tại mốc đó.

### 9.2. Không ép timestamp khớp bằng cách làm mất thông tin

Có thể cần resample/downsample hoặc dùng chung query step. Nhưng nếu lấy last value gần nhất, average hoặc interpolation, ghi rõ phương pháp vì kết quả có thể khác phép đo gốc.

### 9.3. Dùng query backend khi phép căn chỉnh là logic dữ liệu

Nếu cần time alignment phức tạp và tái sử dụng, cân nhắc recording rules, query expression/backend hoặc một nguồn đã chuẩn hóa thay vì mỗi browser tự join nhiều frame lớn.

## 10. Merge, Concatenate và Join không giống nhau

Tên transformation có thể khiến người mới nghĩ tất cả đều “ghép bảng”, nhưng chúng có semantics khác nhau.

| Phép biến đổi | Mô tả khái niệm | Câu hỏi cần review |
| --- | --- | --- |
| Join by field | Ghép theo giá trị khóa | Key có duy nhất và cùng grain không? |
| Merge | Hợp nhất frames/series theo quy tắc tương thích | Fields/labels có thực sự cùng định danh? |
| Concatenate fields | Ghép các fields/columns từ frames | Rows có alignment hợp lệ không? |
| Append/concatenate rows (nếu plugin cung cấp) | Xếp rows từ nhiều nguồn nối tiếp | Schema có cùng fields/units không? |

Hành vi chi tiết phụ thuộc transformation/version. Reviewer phải xem preview data frame sau phép ghép, không chỉ tên option.

### 10.1. Merge không sửa sai label schema

Nếu frame A dùng `service`, frame B dùng `app` nhưng cùng giá trị, cần mapping rõ. Nếu tên giống nhau nhưng ý nghĩa khác (service name so với job name), merge có thể gộp nhầm.

### 10.2. Concatenate fields có thể tạo wide frames

Ghép 20 query results thành một Table 100 columns có thể nặng và khó đọc. Nếu chỉ cần ba số, giảm/aggregate trước khi ghép thay vì đưa toàn bộ raw fields.

## 11. Reduce: nhẹ hơn nhưng có thể mất câu chuyện

Reduce chuyển một series thành một hoặc vài giá trị tổng hợp (ví dụ Last, Mean, Min, Max) tùy cấu hình.

### 11.1. Khi phù hợp

- Stat panel hiển thị giá trị mới nhất.
- Bảng tổng quan CPU/Memory hiện tại.
- Một phép so sánh instance tại cùng thời điểm.

### 11.2. Khi nguy hiểm

- Mean làm mất spike.
- Last có thể là null khi scrape mới nhất thiếu.
- Max toàn time range không cho biết spike xảy ra lúc nào.
- Reduce p95 time series thành Mean không có nghĩa là p95 của toàn khoảng.

### 11.3. Giảm sớm có thể tiết kiệm browser

Nếu mục tiêu là một Stat, dùng instant query hoặc query trả aggregate cần thiết thay vì tải hàng nghìn points rồi Reduce ở frontend. Tuy nhiên cần giữ một Time series panel nếu người trực cần biết diễn biến.

## 12. Group by: cardinality của nhóm quyết định chi phí

Group by theo `service` có thể tạo 20 groups; theo `service + instance + route + status_code` có thể tạo hàng nghìn groups.

Ví dụ:

~~~promql
sum by (service) (
  rate(http_requests_total[5m])
)
~~~

thường trả ít series hơn:

~~~promql
sum by (service, instance, route, status_code) (
  rate(http_requests_total[5m])
)
~~~

Query thứ hai giữ nhiều dimensions. Chỉ dùng nếu panel thực sự cần phân tích theo instance/route/status. Đừng lấy nhiều labels rồi hy vọng Group by transformation phía trình duyệt sẽ giảm backend cost.

### 12.1. Grouping có thể thay đổi ý nghĩa

Nếu một request được ghi nhiều lần ở các route/instances khác nhau, tổng theo service có thể khác tổng theo user request. Reviewer cần hiểu ranh giới đo lường.

### 12.2. Group by sau query khác với aggregation trong PromQL

PromQL aggregation có thể giảm series trước khi truyền. Group by transformation xử lý data frame sau query. Nếu hai phép tính tương đương và đúng semantics, query-side aggregation thường tiết kiệm transfer và browser work.

## 13. Filter rows/fields: lọc muộn và lọc sớm

Một dashboard có thể dùng:

~~~text
Query: 100.000 rows
Transformation: Filter data by values, keep status=500
Result: 300 rows
~~~

Người xem chỉ thấy 300 rows, nhưng nếu filter là transformation phía Grafana sau query, backend vẫn có thể phải đọc/trả 100.000 rows.

### 13.1. Lọc ở backend trước

Với Prometheus, dùng label selectors:

~~~promql
sum by (service) (
  rate(http_requests_total{status_code=~"5.."}[5m])
)
~~~

Với Loki, ưu tiên stream selector và filter pipeline phù hợp:

~~~logql
{service_name="checkout", environment="production"} |= "ERROR"
~~~

Với Tempo, thu hẹp service/status/time range bằng TraceQL khi semantics hỗ trợ.

### 13.2. Lọc field không làm biến mất chi phí đã phát sinh

Filter fields/Organize fields có thể làm data frame sau đó hẹp hơn. Nhưng query vẫn có thể đã trả payload lớn. Nếu không cần một field, loại ngay trong query hoặc ở nguồn dữ liệu khi khả năng hỗ trợ; không query dữ liệu nhạy cảm rồi chỉ ẩn nó.

### 13.3. Thứ tự transformation

Một filter sớm trong pipeline transformations có thể giúp giảm chi phí cho các transformations phía sau, nhưng vẫn không giảm query/backend work đã xảy ra trước đó. Đặt các phép lọc nhẹ trước Join/Group/Partition khi điều kiện lọc có ý nghĩa và không làm thay đổi kết quả cần xem.

## 14. Add field from calculation: tính đúng và giới hạn

Tính field mới có thể hữu ích:

~~~text
error_rate = error_count / request_count * 100
~~~

Nhưng reviewer phải hỏi:

- Hai fields có cùng service/instance/time key không?
- Một field có thể null hoặc zero không?
- Phép chia có tạo NaN/Inf không?
- Units và denominator có đúng không?
- Có tính theo mỗi row hay theo toàn bộ frame?

### 14.1. Khi tính ở PromQL tốt hơn

Nếu error rate là SLI được dùng nhiều nơi, tính trong PromQL/recording rule giúp thống nhất semantics, giảm frame size và tránh mỗi dashboard tự tính khác nhau.

### 14.2. Khi transformation phù hợp

Một phép tính chỉ phục vụ bố cục của một panel, dựa trên fields đã được query nhỏ gọn và có key alignment rõ, có thể phù hợp với transformation.

## 15. Labels to fields và cardinality

Labels to fields chuyển labels thành columns/fields hoặc làm thay đổi dạng frame. Nếu query có labels:

~~~text
service, instance, pod, namespace, route, status_code, region, version
~~~

thì mỗi label có thể trở thành dimension hoặc field. Khi kết hợp với nhiều series, frame có thể rộng và khó hiểu.

### 15.1. Chỉ giữ labels cần cho panel

Nếu Table chỉ so service và instance, không cần chuyển 20 labels khác thành fields. Giảm labels ở query hoặc chọn field phù hợp.

### 15.2. Không tạo cardinality cao trong Prometheus để phục vụ Table

Labels như request ID, user ID, session ID hoặc raw URL có cardinality lớn. Đừng thêm chúng vào metrics chỉ để có thêm cột. Chi phí sẽ xuất hiện ở Prometheus ingestion/storage/query và dashboard.

### 15.3. Tách metric và log detail

Metrics phù hợp aggregate/time series; logs/traces phù hợp điều tra event/request cụ thể. Đừng ép Prometheus thành kho dữ liệu hàng triệu rows để thay thế Logs panel.

## 16. Partition by values và repeated outputs

Partition by values có thể chia một frame thành nhiều frames/series theo giá trị của field. Điều này hữu ích khi muốn phân nhóm, nhưng số partitions có thể tăng theo cardinality.

Ví dụ `service` có 120 giá trị, `status_code` có 8 giá trị, `region` có 10 giá trị. Nếu dữ liệu bao phủ nhiều tổ hợp, số nhóm có thể rất lớn.

### 16.1. Khi nên partition

- Số nhóm nhỏ và có ý nghĩa.
- Mỗi partition có cùng schema.
- Visualization cần một panel/series theo nhóm.

### 16.2. Khi không nên partition

- Field là user/request ID.
- Số giá trị thay đổi liên tục.
- Mỗi partition tạo nhiều series hoặc panel không đọc được.

### 16.3. Thay bằng Top-K

Nếu cần xem service có lỗi nhiều nhất, query backend hoặc Table top-k có thể hữu ích hơn việc partition mọi service.

~~~promql
topk(
  10,
  sum by (service) (
    rate(http_requests_total{status_code=~"5.."}[5m])
  )
)
~~~

Top-k giúp giới hạn kết quả hiển thị; nó vẫn cần selector environment/tenant phù hợp và phải kiểm tra metric semantics.

## 17. Time range, step và Max data points

Số samples được query phụ thuộc time range, step/min interval và cách Grafana tính resolution cho panel.

### 17.1. Time range rộng

Một panel 24 giờ có thể trả nhiều samples hơn panel 15 phút nếu step không tăng tương ứng. Với nhiều series, số points tăng nhanh.

### 17.2. Max data points

Grafana thường dùng chiều rộng panel và Max data points để tính query resolution cho một số data sources. Tăng Max data points có thể cải thiện độ chi tiết nhưng tăng số điểm, transfer và render cost. Giảm quá thấp có thể làm spike ngắn khó nhìn.

### 17.3. Min interval

Min interval giới hạn độ phân giải tối thiểu mà query dùng. Đặt quá nhỏ so với scrape interval có thể tạo nhiều điểm không mang thêm thông tin; đặt quá lớn có thể làm mất biến động ngắn.

### 17.4. Rate interval

`$__rate_interval` có thể chọn window dựa trên scrape interval và query step theo logic Grafana Prometheus data source. Khi thay time range hoặc panel width, query có thể thay đổi. Cần kiểm tra kết quả ở các ranges quan trọng.

### 17.5. Downsampling có chủ đích

Với dashboard overview, dùng step thô hơn/recording rules có thể phù hợp. Với incident drilldown, người dùng có thể zoom vào cửa sổ ngắn để thấy spikes. Tách overview và detail nếu một cấu hình không đáp ứng cả hai.

## 18. Số lượng queries, panels và repeated panels

Ước lượng số query executions:

\[
N_{\text{executions}} \approx
N_{\text{panels}} \times N_{\text{targets per panel}} \times N_{\text{repeat instances}}
\]

Đây là mô hình ước lượng thô; caching, panel dependencies, query sharing và dashboard behavior có thể thay đổi số thực.

Ví dụ 8 panels × 3 targets × 15 repeated instances = 360 target executions cho một lần cập nhật, trước khi tính variable queries.

### 18.1. Repeated panels

Repeat theo `instance` rất tiện khi có ba replicas. Khi autoscaling lên 60 replicas, cùng dashboard có thể tạo nhiều panels và queries.

### 18.2. Repeated rows

Repeat row có thể nhân nhiều queries trong toàn bộ row. Không chỉ đếm số row mà phải tính targets bên trong từng panel.

### 18.3. Variables cũng tạo queries

Một Query variable phụ thuộc có thể refresh khi dashboard load, đổi biến cha hoặc time range (tùy setting). Một dashboard có nhiều variables và dependencies có thể phát sinh metadata queries trước cả panel queries.

### 18.4. Auto-refresh

Nếu dashboard refresh mỗi 5 giây và có 100 query executions, tải liên tục có thể đáng kể. Đặt refresh theo nhu cầu vận hành, không theo thói quen. Logs/Traces query nặng có thể cần refresh chậm hơn metrics overview.

## 19. Prometheus: giảm chi phí trước khi dữ liệu tới browser

### 19.1. Selector hẹp

~~~promql
sum by (service, instance) (
  rate(
    http_requests_total{
      environment="production",
      service=~"checkout|payment",
      status_code=~"5.."
    }[5m]
  )
)
~~~

Chọn environment/service/status cần thiết thay vì query toàn fleet rồi Filter data by values.

### 19.2. Aggregate sớm

Nếu panel chỉ cần requests/s theo service, không cần giữ pod, route và status labels trong kết quả. Aggregate ở PromQL để giảm series trước khi truyền.

### 19.3. Recording rules

Một recording rule có thể tính metric tổng hợp thường dùng để tránh lặp lại một query nặng trong nhiều panels. Cần version/control rule, kiểm tra evaluation interval và tránh tạo thêm metric cardinality không cần thiết.

### 19.4. Top-K

`topk(10, ...)` có thể giảm số series được trả cho một bảng xếp hạng. Đảm bảo top-k được áp dụng sau phép tính đúng và có scope tenant/environment rõ.

### 19.5. Không aggregate mất khả năng drilldown

Một panel overview có thể dùng `sum by (service)`; panel detail cần `service, instance`. Giữ hai mức panel hoặc links để người trực tìm outlier.

## 20. Loki: scan ít hơn và parse muộn hơn

Log query có thể tốn chi phí đọc dữ liệu và parse. Tối ưu thường bắt đầu bằng selector đủ hẹp.

### 20.1. Stream selector trước

~~~logql
{cluster="prod-a", namespace="commerce", service_name="checkout"}
  |= "ERROR"
~~~

Selector dùng labels đã index để giới hạn streams; sau đó filter nội dung. Tránh chọn mọi streams rồi parse JSON hàng loạt nếu mục tiêu chỉ là một service.

### 20.2. Parse khi cần

~~~logql
{service_name="checkout"} | json | level="error"
~~~

JSON parsing và các pipeline stages có chi phí. Chỉ parse fields cần thiết; xác minh log format không đồng nhất giữa services.

### 20.3. Giới hạn time range và lượng kết quả

Dùng time range phục vụ câu hỏi; giới hạn số dòng hiển thị theo khả năng data source/Grafana. Giới hạn kết quả không nhất thiết làm backend scan ít hơn nếu query vẫn phải đọc toàn bộ khoảng dữ liệu.

### 20.4. Metric queries từ logs

`count_over_time`, `rate` và các metric queries có thể trả series tổng hợp thay vì raw log entries. Dùng khi panel cần xu hướng số lượng; drilldown sang Logs khi cần nội dung event.

## 21. Tempo: thu hẹp trace search

Trace search có thể nặng khi time range rộng và điều kiện ít chọn lọc. Cần xác định:

- Service/resource attributes.
- Status/error condition.
- Duration threshold nếu phù hợp.
- Time range.
- Tenant/backend.
- Kết quả/limit theo khả năng plugin/backend.

Ví dụ TraceQL:

~~~traceql
{ resource.service.name = "checkout" && status = error && duration > 500ms }
~~~

Query này minh họa thu hẹp theo service/error/duration. Attribute phải tồn tại và ngưỡng duration phải phù hợp mục tiêu. Không tìm tất cả traces chỉ để sau đó transformation lọc vài spans ở frontend.

### 21.1. Trace waterfall

Một trace có thể chứa nhiều spans; parent span bao gồm child spans. Không cộng parent và child durations để tạo tổng work. Chỉ hiển thị trace/selected spans phù hợp với câu hỏi, tránh chuyển toàn bộ span attributes thành Table rộng.

### 21.2. Sampling và coverage

Ít traces trả về có thể do sampling hoặc retention, không nhất thiết service không có request. Panel metrics và trace search phải được diễn giải theo coverage khác nhau.

## 22. Query Inspector và panel data inspection

Trước khi tối ưu, đo baseline.

### 22.1. Query Inspector

Từ menu panel, mở **Inspect → Query** hoặc Query Inspector theo phiên bản. Xem:

- Query được gửi thực tế sau variable interpolation.
- Data source và Ref IDs.
- Query request/response.
- Thời gian query nếu plugin cung cấp.
- Số rows/series/frames hoặc response metadata khi có.
- Lỗi, warnings và query options.

### 22.2. Inspect Data

Mở **Inspect → Data** để xem fields/rows sau query hoặc sau các bước liên quan tùy panel/version. Đối chiếu:

- Input/output row counts.
- Field names và types.
- Labels/keys.
- Nulls và duplicate keys.
- Kích thước dữ liệu nếu công cụ cung cấp.

### 22.3. Đừng suy chi phí từ một số duration duy nhất

Query duration có thể chỉ là thời gian backend/plugin xử lý, không bao gồm toàn bộ network, browser transformations và render. Đo riêng các giai đoạn nếu cần.

### 22.4. Dùng Explore để tách query khỏi dashboard

Chạy query trực tiếp trong Explore với cùng data source, selector và time range. Nếu query đã chậm ở Explore, bottleneck có thể nằm ở backend/query. Nếu Explore nhanh nhưng dashboard chậm, xem repeated targets, transformations, variables và rendering.

## 23. Đo chi phí trình duyệt

Để xác định transformation/render cost:

1. Mở dashboard trên cùng browser/máy thử.
2. Mở Developer Tools Performance/Memory nếu tổ chức cho phép.
3. Ghi thời gian từ dashboard load đến khi tương tác được.
4. Quan sát CPU activity sau khi query response hoàn tất.
5. Theo dõi tab memory trước/sau đổi variables hoặc refresh.
6. So dashboard có/không có transformation trong bản lab.
7. Thử trên một máy có cấu hình thấp tương tự người trực thường dùng.

### 23.1. Dấu hiệu browser-bound

- Backend query duration thấp nhưng panel vẫn render chậm.
- UI đứng trong khi Join/Group/Reduce chạy.
- Tab memory tăng mạnh sau mỗi lần đổi biến.
- Cuộn dashboard hoặc mở tooltip chậm khi có nhiều series/points.
- Bỏ một transformation trong bản lab làm UI cải thiện rõ.

### 23.2. Dấu hiệu backend-bound

- Query Inspector/Explore đã mất nhiều thời gian.
- Loki query scan range rộng.
- Prometheus trả nhiều series hoặc query timeout.
- Tempo search time range/selector quá rộng.
- Nhiều dashboard cùng tải gây áp lực backend.

### 23.3. Dấu hiệu transfer/decode-bound

- Backend query xong nhưng response lớn.
- Network transfer hoặc parsing JSON/data frames chiếm thời gian.
- Giảm fields/series ở query làm cải thiện rõ dù query duration tương tự.

## 24. Quy trình tối ưu transformations theo thứ tự

1. Xác định câu hỏi panel và data grain mong muốn.
2. Kiểm tra query output trước transformation.
3. Loại bỏ series/labels/fields không cần ngay tại query nếu có thể.
4. Kiểm tra row counts và uniqueness của join keys.
5. Đặt filter nhẹ trước các transformations nặng khi hợp lý.
6. Aggregate/reduce ở query hoặc backend nếu đúng semantics.
7. Join các frames đã được giới hạn và chuẩn hóa.
8. Chỉ tạo calculated fields cần thiết cho visualization.
9. Kiểm tra output rows/fields/nulls sau từng transformation.
10. Giữ panel Time series riêng nếu Reduce/Stat có thể che spike.
11. Đo lại browser CPU/memory và thời gian tương tác.

### 24.1. Không áp dụng thứ tự máy móc

Filter trước Join thường giảm dữ liệu cần xử lý, nhưng nếu filter dựa vào field chỉ được tạo bởi Join thì phải giữ thứ tự cần thiết. Tối ưu không được đổi tập kết quả cần thiết.

### 24.2. Giảm số transformations

Nhiều transformations liên tiếp có thể tạo nhiều intermediate frames. Nếu một PromQL query hoặc một recording rule có thể trả dữ liệu đúng dạng với ít payload hơn, cân nhắc thay chuỗi transformations bằng query rõ ràng.

## 25. Ví dụ thực hành: ghép CPU và memory theo instance

**Mục tiêu:** Table cho biết CPU cores và memory GiB của từng instance.

### 25.1. Cách dễ tạo lỗi

Query A trả 5-minute samples theo `instance` và `time` (600 rows mỗi instance). Query B cũng trả 600 rows mỗi instance. Join chỉ theo `instance` làm nhiều rows trùng khóa.

Với 10 instances:

\[
10 \times 600 \times 600 = 3.600.000
\]

Đây là số kết hợp tiềm năng trong many-to-many case. Output có thể lớn và mỗi CPU sample có thể bị ghép với nhiều memory samples khác timestamp, không còn ý nghĩa.

### 25.2. Cách sửa theo câu hỏi

Nếu Table chỉ cần trạng thái mới nhất:

- Dùng instant query hoặc Reduce Last cho mỗi metric.
- Giữ `instance` làm khóa duy nhất.
- Join hai frames sau khi mỗi instance có một row.

Nếu cần trend:

- Vẽ hai panels Time series riêng với cùng time range.
- Hoặc chuẩn hóa timestamp/step và join theo instance + timestamp khi thực sự cần Table wide.

### 25.3. Không thay missing memory bằng zero

Nếu một instance không có memory sample, hiển thị No data/null hoặc xử lý trạng thái missing có chủ đích. Zero GiB có thể bị hiểu là máy không dùng bộ nhớ, trong khi thực tế là metric chưa được thu thập.

## 26. Ví dụ thực hành: error rate từ logs và metrics

Một panel muốn so HTTP 5xx rate (Prometheus) và log ERROR entries (Loki).

Prometheus:

~~~promql
sum by (service) (
  rate(http_requests_total{status_code=~"5.."}[5m])
)
~~~

Loki:

~~~logql
sum by (service_name) (
  count_over_time({service_name=~".+"} |= "ERROR" [5m])
)
~~~

### 26.1. Không join chỉ theo service rồi gọi là cùng số lỗi

Một request có thể ghi nhiều ERROR logs; có log ERROR không phải HTTP 5xx; log ingestion có thể trễ hoặc duplicate. Hai metrics có units khác nhau (requests/s và log entries/5m).

### 26.2. Khi nào join có ý nghĩa?

Nếu mục tiêu là một Table tương quan theo service, có thể aggregate cả hai về một row/service với time window tương thích, đặt tên cột rõ và giữ hai đơn vị riêng. Đây là một bảng **đặt cạnh nhau**, không phải phép cộng hai nguồn.

### 26.3. Nếu cần trend

Giữ hai Time series panels hoặc hai series với labels/unit tách biệt. Không stack hoặc chuẩn hóa thành một tổng giả.

## 27. Variables và repeated panels cũng có chi phí

Một Query variable có thể chạy query để liệt kê services/instances; một variable phụ thuộc khác có thể chạy lại khi variable cha đổi. Dashboard có 8 variables không có nghĩa chỉ có 8 truy vấn mỗi lần mở; refresh behavior và dependencies quyết định.

### 27.1. Giới hạn danh sách

- Lọc environment/cluster/namespace ở variable query.
- Tránh query label values toàn fleet nếu chỉ cần một team.
- Không dùng high-cardinality labels làm dropdown.
- Chọn refresh policy phù hợp.

### 27.2. All và regex

`.*` có thể match mọi service trong scope của data source. Nếu query All trả hàng chục nghìn series, browser vẫn phải nhận/render kết quả đó. Không kỳ vọng transformation hoặc hidden panel sẽ làm All nhẹ đi.

### 27.3. Repeat

Nếu repeat panel theo 30 instances, mỗi panel có thể chạy nhiều targets. Cân nhắc một query group-by instance trong cùng Time series hoặc một Table top-k, tùy câu hỏi.

## 28. Caching, refresh và concurrency

### 28.1. Query caching

Cache ở Grafana, data source hoặc backend có thể giảm thời gian query lặp nếu cấu hình hỗ trợ. Nhưng cache không làm payload lớn biến mất khỏi browser và không sửa transformation tốn CPU.

### 28.2. Auto-refresh

Chọn refresh interval theo tốc độ dữ liệu thay đổi và nhu cầu người trực. Một dashboard history 24 giờ không nhất thiết cần refresh mỗi 5 giây.

### 28.3. Concurrent panels

Nhiều panel có thể query song song. Điều này giảm wall-clock khi backend đủ tài nguyên nhưng tăng concurrency/load. Một dashboard load đồng thời với nhiều dashboards khác có thể gây spike backend.

### 28.4. Chia dashboard theo mục đích

Overview nhẹ và refresh vừa phải; detail/logs/traces chỉ mở khi điều tra. Không đặt raw logs query nặng ở mọi lần dashboard overview load nếu không cần.

## 29. Chiến lược tối ưu theo triệu chứng

| Triệu chứng | Nơi kiểm tra đầu tiên | Hướng xử lý |
| --- | --- | --- |
| Query duration cao | Explore, Query Inspector, backend stats | Selector, range, aggregation, recording rules |
| Query nhanh, dashboard vẫn chậm | Transformations, frames, browser performance | Giảm rows/fields, bỏ join thừa, giảm series |
| Payload lớn | Response size, series/points/rows | Query-side filtering, max points, shorter range |
| Join output tăng đột biến | Duplicate keys, input/output rows | Khóa đúng grain, aggregate trước |
| Table rộng và lag | Field count, strings, transformations | Chỉ lấy columns cần, chuyển sang drilldown |
| Repeat panels quá nhiều | Repeat variable và target count | Top-k/table hoặc chọn instance |
| Variable dropdown chậm | Variable query/refresh | Scope hẹp, refresh ít hơn |
| Loki query tốn thời gian | Stream selector/time range/parser | Chọn streams hẹp, filter trước parse |
| Tempo search chậm | Service/time/status/duration | Thu hẹp trace search |
| UI lag khi hover | Series/points/markers/tooltips | Giảm điểm/series, tắt markers không cần |
| Memory tăng mỗi refresh | Intermediate frames/large results | Giảm data, giảm transformations, reload test |
| Không thấy spike | Step/Max data points/Reduce | Tăng resolution phù hợp, giữ Time series |

## 30. Benchmark trước và sau tối ưu

Không dùng cảm giác “nhanh hơn” làm bằng chứng duy nhất.

### 30.1. Cố định điều kiện

Ghi:

- Grafana version và plugin versions.
- Browser và máy thử.
- Dashboard UID/revision.
- Data source và backend.
- Time range tuyệt đối.
- Variables và lựa chọn All/single.
- Auto-refresh và max data points.
- Dataset/load tương tự.

### 30.2. Chỉ số đo

| Chỉ số | Ý nghĩa |
| --- | --- |
| Time to interactive | Thời gian tới khi dashboard có thể thao tác |
| Query duration | Thời gian thực thi từng target theo metadata |
| Response bytes | Lượng dữ liệu truyền về nếu đo được |
| Series/points | Quy mô time series |
| Rows/fields | Quy mô data frames trước/sau transformation |
| Transform time | Thời gian biến đổi nếu có thể đo riêng |
| Browser CPU | Mức CPU trong lúc load/transform/render |
| Browser memory | Peak/retained memory của tab |
| Error/timeout rate | Tính ổn định khi tải |

### 30.3. Thử lặp lại

Chạy vài lần trong điều kiện tương tự, tách cold load và warm/cache load nếu cần. Báo median và phạm vi quan sát thay vì chọn một lần tốt nhất. Không kết luận cải thiện backend nếu chỉ đo tổng thời gian trong browser.

### 30.4. Ví dụ bảng benchmark minh họa

| Chỉ số | Trước | Sau | Thay đổi |
| --- | ---: | ---: | ---: |
| Query targets | 36 | 18 | -50% |
| Returned points | 1.200.000 | 240.000 | -80% |
| Join output rows | 180.000 | 3.000 | -98,3% |
| Time to interactive | 8,0 s | 3,1 s | -61,3% |
| Browser peak memory | 620 MB | 260 MB | -58,1% |

Đây là **số giả định để minh họa cách báo cáo**, không phải benchmark của một Grafana instance thật.

## 31. Quy trình tối ưu dashboard từ đầu đến cuối

1. Xác định panel chậm và thời điểm tái hiện được.
2. Ghi time range, variables, data source và Grafana/browser versions.
3. Mở Query Inspector, xác định target nào chậm hoặc trả dữ liệu lớn.
4. Dùng Explore để tách backend query khỏi dashboard pipeline.
5. Kiểm tra series cardinality, points, rows, fields và response size.
6. Xem thứ tự transformations và số rows/fields sau từng bước.
7. Kiểm tra join key uniqueness, timestamps và multiplicity.
8. Đẩy filter/aggregation cần thiết về query/backend nếu semantics cho phép.
9. Giảm labels/fields, time range hoặc resolution theo mục tiêu.
10. Giảm variables/repeats/refresh không cần thiết.
11. Đo browser CPU/memory và time to interactive.
12. So kết quả số liệu trước/sau để bảo đảm không thay đổi ý nghĩa.
13. Benchmark lặp lại trên điều kiện tương đương.
14. Ghi rõ phần đã tối ưu và phần chưa đo được.

## 32. Bài thực hành có hướng dẫn

**Điều kiện:** Grafana lab có Prometheus data source và quyền chỉnh dashboard. Có thể dùng sample data để tạo hai query trả frames theo instance/time. Loki/Tempo là phần mở rộng. Không thay đổi dashboard production hoặc tạo tải lớn trên backend dùng chung.

### Phần A — Tạo baseline

1. Mở một dashboard có ít nhất hai panels và nhiều targets hoặc dùng dashboard lab.
2. Ghi Grafana/browser versions, data source và time range.
3. Dùng Query Inspector xem query, duration và response metadata.
4. Dùng Inspect Data ghi rows, fields, series/points nếu có.
5. Đo thời gian dashboard load và browser memory/CPU nếu có công cụ.

### Phần B — Quan sát Join

6. Tạo frame A và B có khóa instance duy nhất, join theo instance.
7. Kiểm tra số rows input/output.
8. Tạo dataset thử có duplicate instance keys và nhiều timestamps.
9. Join chỉ theo instance; quan sát row count/nulls.
10. Thử thêm timestamp vào key hoặc Reduce về một row/instance.
11. So semantics và chi phí giữa hai phương án.

### Phần C — So query-side và frontend filtering

12. Tạo query trả nhiều rows, dùng transformation lọc còn ít rows.
13. Ghi response/query output trước transformation và output sau transformation.
14. Sửa query để lọc ngay ở Prometheus/Loki.
15. So response size, query duration, transform time và browser responsiveness.
16. Xác nhận kết quả hiển thị tương đương về mặt nghiệp vụ.

### Phần D — Thử variables và repeat

17. Tạo service variable với hai services.
18. Bật Multi-value/All trong lab.
19. Lặp panel theo instance ở một số lượng nhỏ.
20. Tăng số instances giả lập có kiểm soát và ghi số queries/panels.
21. Điều chỉnh query scope, refresh interval hoặc thay repeat bằng một chart group-by.

### Phần E — Báo cáo benchmark

22. Chạy ít nhất vài lần trước và sau trong cùng điều kiện.
23. Tính median cho time to interactive nếu đủ số lần.
24. Ghi response/rows/fields và browser CPU/memory khi có.
25. Đối chiếu số liệu trước/sau để chắc chắn phép tính không đổi.
26. Viết khuyến nghị và nêu giới hạn đo.

### Bảng nghiệm thu

| Tiêu chí | Bằng chứng | Kết quả |
| --- | --- | --- |
| Baseline | Query, time range, variables và version | PASS / FAIL / NOT TESTED |
| Query cost | Inspector/Explore duration và response | PASS / FAIL / NOT TESTED |
| Frame size | Rows, fields, series/points | PASS / FAIL / NOT TESTED |
| Join uniqueness | Key cardinality và input/output rows | PASS / FAIL / NOT TESTED |
| Row explosion | Duplicate-key case được nhận diện | PASS / FAIL / NOT TESTED |
| Query-side filter | Output giảm trước transfer | PASS / FAIL / NOT TESTED |
| Transformation | Kết quả và chi phí sau transform | PASS / FAIL / NOT TESTED |
| Variables/repeat | Số query/panels ở All | PASS / FAIL / NOT TESTED |
| Browser | CPU/memory/interaction nếu đo được | PASS / FAIL / NOT TESTED |
| Semantics | Units, labels, nulls, aggregation không đổi sai | PASS / FAIL / NOT TESTED |
| Benchmark | So sánh cùng điều kiện, có nhiều lần chạy | PASS / FAIL / NOT TESTED |

## 33. Câu hỏi tự đánh giá

### Câu 1

Một Table hiển thị 20 rows sau Filter transformation, nhưng query ban đầu trả 100.000 rows. Backend có chắc chỉ xử lý 20 rows không?

**Gợi ý:** Không. Nếu filter xảy ra sau query, backend/transfer có thể đã xử lý toàn bộ 100.000 rows.

### Câu 2

Frame A có 40 rows và frame B có 60 rows cùng một instance key. Vì sao Join by field có thể tạo nhiều rows?

**Gợi ý:** Khóa không duy nhất; many-to-many join có thể ghép nhiều cặp rows. Cần xác định grain và key.

### Câu 3

Tại sao join CPU và memory time series chỉ theo instance có thể sai?

**Gợi ý:** Nhiều timestamps trên mỗi instance; cần căn chỉnh timestamp/step hoặc reduce trước.

### Câu 4

Vì sao Reduce Last có thể che một spike?

**Gợi ý:** Chỉ giữ giá trị cuối cùng, không còn diễn biến trước đó.

### Câu 5

Tại sao Group by transformation không giảm số series backend đã trả?

**Gợi ý:** Nếu transformation chạy sau query, dữ liệu đã được query/transfer trước khi grouping.

### Câu 6

All services và repeated panels có thể làm số query tăng thế nào?

**Gợi ý:** Targets mỗi panel được lặp theo số giá trị, cộng variable queries và refresh behavior.

### Câu 7

Query Inspector cho thấy backend query nhanh nhưng dashboard vẫn lag. Cần xem gì?

**Gợi ý:** Response size, transformations, data frame shape, browser CPU/memory và rendering.

### Câu 8

Vì sao Loki nên lọc stream selector trước khi parse JSON?

**Gợi ý:** Thu hẹp streams trước giúp giảm dữ liệu cần scan/parse; parser trên tập rộng có thể tốn chi phí.

### Câu 9

Cache query có loại bỏ chi phí Join ở browser không?

**Gợi ý:** Không. Cache có thể giảm backend work nhưng data vẫn có thể được transfer và transform.

### Câu 10

Một benchmark trước/sau dùng time ranges khác nhau có đủ tin cậy không?

**Gợi ý:** Không. Cần giữ conditions/dataset tương đương và chạy lặp lại.

## 34. Lỗi thường gặp và cách khắc phục

| Lỗi | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Chỉ nhìn số panel | Bỏ qua số targets/series/points | Đếm toàn bộ query executions |
| Lọc bằng transformation sau khi tải hết dữ liệu | Transfer/backend vẫn nặng | Filter ở query/backend |
| Join theo key không duy nhất | Row explosion và dữ liệu sai | Kiểm tra grain/key cardinality |
| Join time series chỉ theo instance | Ghép sai timestamps | Dùng instance + time hoặc reduce |
| Inner join khi metric thiếu | Mất cả service/instance | Chọn outer/No data semantics rõ |
| Điền null bằng zero tùy tiện | Hiểu missing là đo bằng 0 | Giữ null hoặc trạng thái missing |
| Merge frames khác semantics | Gộp nhầm dữ liệu | Chuẩn hóa labels/schema |
| Concatenate tạo bảng quá rộng | Browser memory và Table lag | Chỉ giữ fields cần |
| Reduce Mean thay Time series | Che spikes | Giữ trend panel |
| Group by sau query để giảm backend load | Không giảm backend/transfer | Aggregate trong PromQL/backend |
| Labels to fields với nhiều dimensions | Frame rộng/cardinality lớn | Giữ labels cần |
| Repeat panel theo hàng trăm instances | Nhiều targets và render cost | Top-k/table hoặc một chart group-by |
| Auto-refresh quá ngắn | Tải liên tục | Chọn refresh theo mục đích |
| Loki parse trước khi chọn stream | Scan/parse tốn kém | Selector hẹp trước |
| Tempo search time range rộng | Nhiều traces/spans | Filter service/status/duration |
| Tăng Max data points vô điều kiện | Nhiều samples/CPU | Đặt theo độ rộng và nhu cầu |
| Giảm step quá thấp so scrape interval | Nhiều điểm không có thêm thông tin | Cấu hình min interval phù hợp |
| Dùng cache như giải pháp duy nhất | Browser vẫn nặng | Giảm payload/transforms |
| So benchmark một lần | Kết quả nhiễu | Chạy lặp và dùng median |
| Tối ưu làm thay đổi SLI | Dashboard nhanh nhưng sai | So sánh số liệu/semantics trước-sau |

## 35. Checklist trước khi bàn giao dashboard

- [ ] Đã xác định query/backend, transfer, transformation và render bottleneck.
- [ ] Có baseline với cùng data source, time range và variables.
- [ ] Đã đếm targets, series, points, rows và fields.
- [ ] Query selectors và aggregation thu hẹp dữ liệu từ backend.
- [ ] Không tải hàng loạt rows rồi chỉ lọc ở browser nếu có thể lọc sớm.
- [ ] Join keys có uniqueness/grain được chứng minh.
- [ ] Join theo thời gian có alignment/step rõ.
- [ ] Đã kiểm tra many-to-many row explosion.
- [ ] Inner/outer join phù hợp missing data semantics.
- [ ] Merge/Concatenate không gộp fields khác đơn vị/ý nghĩa.
- [ ] Reduce không làm mất tín hiệu cần điều tra.
- [ ] Group by và Labels to fields không làm cardinality tăng ngoài ý muốn.
- [ ] Query-side aggregation được cân nhắc trước frontend aggregation.
- [ ] Prometheus rate/window/histogram semantics được giữ đúng.
- [ ] Loki selector/time range được giới hạn trước parsing.
- [ ] Tempo search được giới hạn theo service/status/time/duration khi cần.
- [ ] Variables/All/repeated panels không tạo query explosion.
- [ ] Refresh interval phù hợp với nhu cầu.
- [ ] Max data points/min interval được chọn có chủ đích.
- [ ] Browser CPU/memory và time to interactive được kiểm tra nếu dashboard nặng.
- [ ] Query Inspector/Inspect Data được dùng làm bằng chứng.
- [ ] Benchmark trước/sau giữ điều kiện tương đương và chạy lặp.
- [ ] Kết quả số liệu trước/sau vẫn đúng semantics và units.
- [ ] Các giới hạn đo hoặc phần NOT TESTED được ghi rõ.

## 36. Tài liệu tham khảo

- [Grafana: Transform data](https://grafana.com/docs/grafana/latest/panels-visualizations/query-transform-data/transform-data/) — khái niệm và cách dùng transformations.
- [Grafana: Join by field](https://grafana.com/docs/grafana/latest/panels-visualizations/query-transform-data/transform-data/#join-by-field) — ghép data frames theo field.
- [Grafana: Inspect a panel](https://grafana.com/docs/grafana/latest/panels-visualizations/inspect-panel/) — Query Inspector, data và thống kê panel.
- [Grafana: Query options](https://grafana.com/docs/grafana/latest/dashboards/build-dashboards/modify-dashboard-settings/) — cấu hình dashboard/time behavior; xem thêm query options trong panel editor theo datasource.
- [Grafana: Prometheus template variables](https://grafana.com/docs/grafana/latest/datasources/prometheus/template-variables/) — variables và rate interval.
- [Prometheus: Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/) — selectors, time series và range queries.
- [Prometheus: Query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/) — rate, increase, aggregation functions và histogram_quantile.
- [Grafana Loki: Log queries](https://grafana.com/docs/loki/latest/query/) — LogQL selectors và pipeline stages.
- [Grafana Tempo: TraceQL](https://grafana.com/docs/tempo/latest/traceql/) — truy vấn trace/span theo attributes.

Tên transformation, query options và nơi thực thi cụ thể có thể thay đổi theo Grafana version, data source plugin và loại expression. Các con số trong bài là ví dụ tính toán, không phải benchmark của một môi trường production. Luôn xác minh Query Inspector, data frame và browser performance trên phiên bản thực tế.

## 37. Ghi nhớ

**Chi phí của dashboard không dừng ở thời gian query.** Dữ liệu còn phải được truyền, decode, biến đổi thành data frames và render trên trình duyệt. Một transformation Filter có thể làm Table chỉ còn vài dòng nhưng không giảm dữ liệu backend đã trả; một Join có khóa trùng có thể làm số rows tăng theo tích số bản ghi của mỗi khóa.

Muốn tối ưu đúng, bắt đầu từ data grain và câu hỏi panel. Giảm series/fields ở PromQL, LogQL, TraceQL hoặc backend khi có thể; chọn join key duy nhất và đúng thời gian; aggregate trước khi ghép nếu không làm mất thông tin; giới hạn variables, repeated panels, time range và refresh. Dùng Query Inspector để đo query/response, Inspect Data để xem frames và công cụ trình duyệt để đo CPU/memory/render.

**Tối ưu không được đổi nghĩa dữ liệu.** No data không phải zero, null không phải zero, p95 không phải trung bình p95, log entries không phải failed requests và Reduce Last không thay thế một trend. Chỉ kết luận dashboard nhẹ hơn khi benchmark cùng điều kiện cho thấy cải thiện, đồng thời các units, labels, aggregation và khả năng điều tra vẫn đúng.
