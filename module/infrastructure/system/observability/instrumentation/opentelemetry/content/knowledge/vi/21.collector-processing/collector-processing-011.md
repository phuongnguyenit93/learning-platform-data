# Chuyển temporality hoặc tổng hợp số đo theo khả năng thành phần

OpenTelemetry Collector có thể chuyển đổi aggregation temporality của một số metric hoặc tổng hợp các data point theo attributes, tùy processor được đóng gói trong distribution đang chạy. Hai công việc này có liên quan đến cách dữ liệu metrics được biểu diễn, nhưng giải quyết hai vấn đề khác nhau:

- **Temporality** xác định một data point là giá trị tích lũy từ đầu chuỗi (cumulative) hay lượng phát sinh trong một khoảng (delta).
- **Aggregation** kết hợp nhiều phép đo hoặc data point theo một phép toán và tập chiều được giữ lại, chẳng hạn cộng số request sau khi bỏ dimension route.

Không phải mọi Collector processor đều hỗ trợ mọi kiểu metric hoặc mọi phép chuyển đổi. Cần kiểm tra component, phiên bản, signal và metric type được hỗ trợ trước khi đưa cấu hình vào production. Collector xử lý dữ liệu đã nhận từ SDK; nó không thể khôi phục những phép đo chi tiết mà SDK đã gộp hoặc loại bỏ trước khi export.

## 1. Temporality và aggregation là hai khái niệm khác nhau

Aggregation temporality mô tả khoảng thời gian mà một data point đại diện. Aggregation operation mô tả cách kết hợp nhiều giá trị.

| Khái niệm | Câu hỏi trả lời | Ví dụ |
| --- | --- | --- |
| Cumulative temporality | Tổng được tích lũy từ thời điểm nào? | Counter có giá trị 250 kể từ khi chuỗi bắt đầu |
| Delta temporality | Có bao nhiêu giá trị phát sinh trong interval này? | 25 request trong phút vừa qua |
| Sum aggregation | Kết hợp các giá trị bằng phép cộng | Tổng request từ nhiều route |
| Mean aggregation | Tính giá trị trung bình theo các data point phù hợp | Trung bình một nhóm phép đo |
| Label aggregation | Bỏ một dimension và gộp các chuỗi khác nhau ở dimension đó | Gộp số request theo route thành tổng chung |

Ví dụ, một Counter có thể được xuất ở cumulative temporality rồi chuyển thành delta. Sau đó, một processor khác có thể tổng hợp các delta theo service hoặc route. Việc chuyển temporality không tự động loại bỏ labels; việc gộp labels cũng không tự động đổi cumulative thành delta.

## 2. Cumulative và delta trong OTLP

Với Sum và Histogram, OTLP có trường aggregation temporality để mô tả dữ liệu. Sum còn có thuộc tính `isMonotonic` để cho biết tổng có được phép giảm hay không.

Ví dụ một Counter đếm số request hoàn tất:

| Khoảng thời gian | Cumulative | Delta |
| --- | ---: | ---: |
| 10:00–10:01 | 100 | 100 |
| 10:01–10:02 | 135 | 35 |
| 10:02–10:03 | 160 | 25 |

Cumulative giữ tổng kể từ thời điểm bắt đầu chuỗi. Delta chỉ giữ lượng phát sinh trong interval hiện tại.

Cả hai có thể biểu diễn cùng một hoạt động, nhưng backend phải biết temporality để tính tổng và rate đúng. Nếu đọc delta như cumulative, dashboard có thể hiểu sai xu hướng. Nếu cộng lặp các điểm cumulative như thể mỗi điểm là một interval mới, số liệu sẽ bị đếm nhiều lần.

## 3. Metric type nào có temporality?

Không phải tất cả metric đều có aggregation temporality.

| Metric data type | Có temporality? | Lưu ý |
| --- | --- | --- |
| Sum | Có | Cần đọc cả temporality và monotonicity |
| Histogram | Có | Count, sum và buckets thuộc aggregation range |
| ExponentialHistogram | Có | Cần processor hỗ trợ đúng data type |
| Gauge | Không | Đại diện giá trị tại thời điểm đo |
| Summary | Có mô hình riêng | Không mặc định chuyển đổi như Sum/Histogram |

Temporality conversion thường nhắm đến các metric data type có aggregation range như Sum và Histogram. Gauge là phép quan sát trạng thái tại một thời điểm; không thể đổi nó sang delta bằng cách lấy hiệu một cách tùy tiện mà vẫn giữ nguyên semantics.

Trước khi chọn processor, xác định metric type mà SDK đang phát và data type mà processor phiên bản hiện tại hỗ trợ. Một component có thể hỗ trợ Sum và Histogram nhưng chưa hỗ trợ mọi dạng ExponentialHistogram hoặc các trường hợp đặc biệt.

## 4. Khi nào cần chuyển cumulative sang delta?

Cumulative-to-delta hữu ích khi downstream mong đợi các interval độc lập hoặc khi muốn chuẩn hóa dữ liệu đầu vào về delta trước khi xử lý tiếp.

Các trường hợp có thể gặp:

- Backend hoặc hệ thống tiếp nhận yêu cầu delta temporality.
- Pipeline muốn tính lượng phát sinh trong từng khoảng.
- Một bước xử lý tiếp theo được thiết kế để nhận delta.
- Cần giảm sự phụ thuộc của downstream vào việc tính chênh lệch giữa các điểm cumulative.

Với cumulative Counter, processor cần giữ giá trị trước đó để tính phần tăng kể từ lần nhận trước. Đây là phép chuyển đổi có trạng thái (stateful), không chỉ đổi một trường metadata.

Không chuyển đổi chỉ vì delta “nhỏ hơn” hoặc dễ đọc hơn. Trước tiên, xác nhận backend và các processor tiếp theo yêu cầu temporality nào.

## 5. Khi nào cần chuyển delta sang cumulative?

Delta-to-cumulative hữu ích khi nguồn phát delta nhưng downstream cần chuỗi tổng tích lũy.

Ví dụ:

- Một receiver hoặc SDK phát delta theo interval.
- Backend dashboard chỉ xử lý cumulative cho metric đó.
- Pipeline cần chuẩn hóa nhiều nguồn về cùng cách biểu diễn.
- Một bước xử lý tiếp theo cần giá trị tích lũy.

Để tạo cumulative, processor phải cộng dồn các delta theo từng metric stream. Vì vậy, nó cần giữ state giữa các lần nhận dữ liệu.

Nếu một interval bị mất trước khi tới processor, tổng cumulative được tạo ra sẽ thiếu phần đó. Processor không thể suy ra delta đã mất nếu không có nguồn dữ liệu khác.

## 6. Processor chuyển temporality trong Collector

Trong OpenTelemetry Collector Contrib có các processor chuyên biệt cho chuyển đổi temporality, thường gặp:

- `cumulativetodelta`: chuyển một số metric cumulative sang delta.
- `deltatocumulative`: tích lũy các metric delta thành cumulative.

Các component này không có trong mọi Collector distribution. Một binary tùy biến hoặc bản core có thể không đóng gói chúng. Cần xác nhận component tồn tại trong binary đang chạy và kiểm tra metric type, trạng thái, giới hạn cùng cấu hình được hỗ trợ trong phiên bản cụ thể.

Cấu hình tối giản minh họa:

~~~yaml
processors:
  cumulativetodelta:
  batch:

service:
  pipelines:
    metrics:
      receivers: [otlp]
      processors: [cumulativetodelta, batch]
      exporters: [otlp/backend]
~~~

Pipeline trên minh họa vị trí của processor trong metrics pipeline. Receiver, exporter và endpoint phải được khai báo trong cấu hình hoàn chỉnh. Không sao chép cấu hình này vào một distribution chưa có component `cumulativetodelta`.

Để đổi chiều, dùng component delta-to-cumulative nếu distribution và phiên bản hỗ trợ:

~~~yaml
processors:
  deltatocumulative:
  batch:

service:
  pipelines:
    metrics:
      receivers: [otlp]
      processors: [deltatocumulative, batch]
      exporters: [otlp/backend]
~~~

Đây là ví dụ khung. Một số phiên bản có tùy chọn bổ sung liên quan đến state retention hoặc stale series; hãy dùng đúng schema của phiên bản đã ghim thay vì tự thêm field không được hỗ trợ.

## 7. Chuyển đổi temporality cần state theo metric stream

Để tính delta từ cumulative, processor phải so sánh điểm hiện tại với baseline trước đó. Để tính cumulative từ delta, processor phải cộng dồn các interval.

State thường cần phân biệt từng metric stream dựa trên các thuộc tính nhận diện như:

- Resource attributes.
- Instrumentation scope.
- Metric name và metadata liên quan.
- Attribute set của data point.
- Metric type và đặc tính aggregation.

Nếu hai service có cùng metric name nhưng Resource hoặc attributes khác nhau, không được cộng chung chúng như một stream duy nhất trừ khi có chủ đích tổng hợp rõ ràng.

Việc giữ state có nghĩa processor cần bộ nhớ. Số lượng series càng lớn, state cần quản lý càng nhiều. Thay đổi attributes hoặc Resource có thể tạo stream mới và làm tăng state footprint.

## 8. Reset, restart và dữ liệu đến sai thứ tự

Cumulative Counter có thể bắt đầu chuỗi mới sau khi JVM hoặc nguồn phát restart. Processor chuyển cumulative sang delta cần phân biệt điểm tiếp tục với điểm thuộc chuỗi mới.

Các tín hiệu quan trọng:

- Start timestamp thay đổi.
- Giá trị cumulative giảm trong khi metric được khai báo monotonic.
- Resource hoặc instance identity thay đổi.
- Điểm dữ liệu đến trễ hoặc không theo thứ tự.

Nếu processor coi điểm sau reset là phần tiếp tục của chuỗi cũ, phép trừ có thể tạo delta âm hoặc giá trị sai. Nếu điểm dữ liệu bị lặp, delta có thể bị tính trùng. Nếu điểm đến sai thứ tự, baseline có thể bị cập nhật sai.

Cần kiểm tra cách processor cụ thể xử lý reset, out-of-order points và missing intervals. Không giả định tất cả component có cùng chính sách khi gặp dữ liệu bất thường.

## 9. Dữ liệu delta bị mất không thể tự phục hồi

Giả sử một Counter delta phát ra các interval:

| Interval | Delta thực tế |
| --- | ---: |
| 1 | 10 |
| 2 | 12 |
| 3 | 8 |

Nếu interval 2 bị mất trước khi đến delta-to-cumulative processor, processor chỉ nhìn thấy 10 rồi 8. Tổng tích lũy của nó sẽ thiếu 12 đơn vị so với thực tế.

Stateful processor không phải message store bền vững và không thể khôi phục phép đo đã mất. Cần quan sát queue, retry, dropped data và exporter failures ở các tầng trước đó.

## 10. Aggregation theo labels với metricstransform

Để gộp các metric data point khác nhau ở một dimension, Collector Contrib có `metricstransform` processor với operation `aggregate_labels` cho các trường hợp được hỗ trợ.

Ví dụ: một Counter đếm request theo `http.route`. Nếu dashboard chỉ cần tổng request theo service, có thể gộp các chuỗi khác nhau ở route bằng phép sum:

~~~yaml
processors:
  metricstransform/aggregate_routes:
    transforms:
      - include: app.http.requests
        action: update
        operations:
          - action: aggregate_labels
            label: http.route
            aggregation_type: sum
~~~

Operation này minh họa ý tưởng bỏ dimension `http.route` và cộng các data point tương ứng còn lại. Tên metric, loại metric và aggregation type phải nằm trong phạm vi component hỗ trợ. Cấu hình thực tế cần khớp chính xác metric name và attribute key đang được phát.

Không gộp một dimension nếu dashboard hoặc cảnh báo cần phân biệt dimension đó. Sau khi aggregate, không thể truy vấn lại từng route từ metric đã mất label.

## 11. Aggregation thay đổi cardinality và ý nghĩa dữ liệu

Gộp labels thường làm giảm số chuỗi thời gian. Đây có thể là lợi ích khi cardinality quá cao, nhưng cũng làm mất khả năng phân tích chi tiết.

Ví dụ:

| Trước aggregation | Sau aggregation |
| --- | --- |
| route=/orders, status=200 | status=200 |
| route=/payments, status=200 | status=200 |
| route=/inventory, status=500 | status=500 |

Sau khi bỏ route và tổng hợp theo phép sum, hệ thống vẫn có thể phân biệt status nếu dimension đó được giữ lại, nhưng không còn biết route nào tạo ra giá trị.

Cần xác định trước:
- Dimension nào được giữ lại.
- Dimension nào bị loại.
- Phép tổng hợp có ý nghĩa với metric type không.
- Các data point có cùng đơn vị và semantics không.
- Dashboard và alert có cần dimension đã loại bỏ không.

Không gộp các metric khác đơn vị hoặc khác ngữ nghĩa chỉ vì chúng có tên gần giống nhau.

## 12. Tổng hợp theo labels không giống đổi tên metric

Metric transform có thể thực hiện nhiều loại thao tác, ví dụ đổi tên metric, đổi label hoặc aggregate labels. Những thao tác này có mục đích khác nhau:

| Thao tác | Thay đổi |
| --- | --- |
| Rename metric | Đổi tên metric stream |
| Add/update/delete label | Thay đổi dimensions |
| Aggregate labels | Bỏ một dimension và kết hợp data point theo aggregation |
| Temporality conversion | Đổi cách biểu diễn aggregation range |

Đổi tên metric không làm giảm cardinality nếu tập data point vẫn giữ nguyên. Xóa label không nhất thiết tương đương aggregation; nếu có nhiều data point trở thành cùng một identity, cần dùng thao tác tổng hợp đúng cách để xử lý chúng.

Kiểm tra tài liệu component và kết quả thực tế trước khi kết hợp nhiều thao tác trong một transform.

## 13. Kết hợp temporality conversion và label aggregation

Khi cần cả hai, thứ tự phụ thuộc vào semantics và yêu cầu của từng component.

Một pipeline minh họa:

~~~yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317

processors:
  cumulativetodelta:
  metricstransform/aggregate_routes:
    transforms:
      - include: app.http.requests
        action: update
        operations:
          - action: aggregate_labels
            label: http.route
            aggregation_type: sum
  batch:

exporters:
  debug:
    verbosity: basic

service:
  pipelines:
    metrics:
      receivers: [otlp]
      processors:
        [cumulativetodelta, metricstransform/aggregate_routes, batch]
      exporters: [debug]
~~~

Ví dụ minh họa một cách sắp xếp: chuyển Counter cumulative sang delta rồi gộp route trong các interval. Trước khi dùng, xác nhận `metricstransform` hỗ trợ metric type và temporality sau bước chuyển đổi, đồng thời kiểm tra thứ tự có giữ đúng semantics mà backend mong đợi.

Nếu backend cần cumulative, không nên chuyển sang delta chỉ để aggregate rồi quên chuyển đổi lại. Mỗi bước cần có mục đích và hợp đồng dữ liệu rõ ràng.

## 14. Temporality preference ở Java SDK và Java Agent

Một số lựa chọn temporality có thể được cấu hình ngay tại exporter/SDK trước khi telemetry đến Collector. Với OpenTelemetry Java OTLP exporter, biến môi trường thường dùng là:

~~~bash
OTEL_EXPORTER_OTLP_METRICS_TEMPORALITY_PREFERENCE=cumulative
~~~

Hoặc:

~~~bash
OTEL_EXPORTER_OTLP_METRICS_TEMPORALITY_PREFERENCE=delta
~~~

Một số phiên bản còn hỗ trợ lựa chọn như `lowmemory`. Giá trị được hỗ trợ phụ thuộc phiên bản Java SDK/exporter hoặc Java Agent; hãy kiểm tra tài liệu tương ứng.

Đây là lựa chọn ở phía exporter trong JVM. Nó khác với việc dùng Collector processor chuyển temporality sau khi nhận OTLP. Nếu SDK đã export delta, Collector không thể biết lại các phép đo thô trước khi SDK aggregate.

## 15. Không chuyển temporality chỉ bằng cách sửa metadata

Đổi trường aggregation temporality mà không chuyển đổi giá trị sẽ làm sai dữ liệu.

Ví dụ, ba cumulative points 100, 135, 160 không thể chỉ đổi nhãn thành delta rồi gửi đi. Các delta tương ứng phải được tính thành 100, 35, 25 theo đúng start time, reset và interval.

Ngược lại, các delta 100, 35, 25 không thể đổi metadata thành cumulative mà không cộng dồn thành 100, 135, 160.

Processor chuyển đổi phải thực hiện aggregation thực sự và quản lý state cần thiết. Không dùng attributes processor hoặc transform đơn giản để giả lập chuyển temporality bằng cách đổi metadata.

## 16. Giới hạn và chi phí vận hành

Temporality conversion và aggregation có thể làm tăng state, CPU và độ phức tạp của pipeline.

Các yếu tố cần theo dõi:

- Số lượng metric streams đang được theo dõi.
- Số data points mỗi interval.
- Bộ nhớ state của processor.
- Throughput và CPU khi aggregate.
- Số series sau khi bỏ labels.
- Dropped points, out-of-order points và reset.
- Queue và exporter errors ở downstream.
- Thời gian từ khi nhận dữ liệu đến khi export.

Với stateful conversion, cần cân nhắc việc scale Collector theo nhiều replica. Nếu các điểm dữ liệu của cùng một metric stream bị gửi đến nhiều instance độc lập, mỗi instance có thể chỉ giữ một phần state và tạo kết quả sai hoặc không đầy đủ. Cần routing ổn định để cùng stream đến cùng processor instance khi component yêu cầu state cục bộ.

## 17. Kiểm thử trước khi rollout

Nên tạo bộ dữ liệu kiểm thử có các trường hợp:

1. Cumulative monotonic Sum tăng đều.
2. Cumulative Counter reset sau restart.
3. Delta Sum có interval bằng 0.
4. Delta interval đến thiếu hoặc trùng.
5. Điểm dữ liệu đến sai thứ tự.
6. Nhiều Resource/instance cùng phát metric name.
7. Nhiều data points khác nhau chỉ ở label sắp aggregate.
8. Metric type không được processor hỗ trợ.
9. Cardinality trước và sau aggregation.
10. Backend tính rate/total từ output.

So sánh dữ liệu trước và sau processor bằng debug exporter trong staging. Kiểm tra cả metric name, type, unit, temporality, start/end timestamps, attributes và Resource. Không chỉ so sánh một con số tổng cuối cùng.

## 18. Lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Rate âm sau conversion | Reset hoặc out-of-order point không được xử lý đúng | Kiểm tra start time, identity và reset handling |
| Tổng cumulative bị thiếu | Delta interval đã mất trước processor | Kiểm tra queue, retry và dropped data |
| Cumulative bị cộng lặp | Đọc cumulative như delta | Chuyển đúng temporality hoặc sửa downstream |
| Delta bị lấy hiệu giữa hai interval | Nhầm delta với cumulative | Dùng từng delta chia cho thời lượng interval |
| Processor không nhận metric | Component không có trong distribution hoặc pipeline | Kiểm tra binary và service.pipelines |
| Aggregation không chạy | Sai metric include hoặc label key | Kiểm tra tên metric và attribute thực tế |
| Số liệu sau aggregate không đúng | Phép toán không phù hợp metric type/semantics | Chọn aggregation type và data type được hỗ trợ |
| Cardinality không giảm | Label chưa bị aggregate hoặc còn dimension khác | Kiểm tra attributes còn lại sau transform |
| Nhiều Collector tạo kết quả khác nhau | State của cùng stream bị chia giữa các instance | Route cùng metric stream đến cùng instance |
| Dashboard đổi ý nghĩa sau rollout | Dimension hoặc temporality đã thay đổi | Cập nhật query/alert và version hóa schema |

## 19. Checklist lựa chọn component

- [ ] Xác định metric type: Sum, Histogram, ExponentialHistogram hay Gauge.
- [ ] Kiểm tra temporality hiện tại của exporter.
- [ ] Xác định downstream cần cumulative hay delta.
- [ ] Dùng processor chuyển temporality có hỗ trợ trong distribution/version.
- [ ] Không chỉ sửa metadata để giả lập chuyển đổi.
- [ ] Kiểm tra state, reset, missing interval và out-of-order behavior.
- [ ] Giữ các điểm dữ liệu của cùng stream trên cùng processor instance nếu cần state cục bộ.
- [ ] Dùng metricstransform hoặc component phù hợp để aggregate labels.
- [ ] Chọn aggregation type đúng với metric type và semantics.
- [ ] Xác định rõ dimensions được giữ và bị loại.
- [ ] Đánh giá cardinality, CPU, memory và output throughput.
- [ ] Kiểm thử dữ liệu trước/sau bằng staging và debug exporter.
- [ ] Cập nhật dashboard, alert và truy vấn theo semantics mới.
- [ ] Theo dõi dropped data, queue và exporter errors sau rollout.

Chuyển temporality thay đổi cách biểu diễn các phép đo theo thời gian; aggregation kết hợp data point theo phép toán và dimensions được chọn. Cả hai đều có thể làm thay đổi cách backend tính rate, tổng và cardinality. Khi chọn đúng component, giữ state theo metric stream, xử lý reset/missing data và kiểm thử output theo metric type, Collector có thể chuẩn hóa metrics cho downstream mà vẫn bảo toàn ý nghĩa của dữ liệu.
