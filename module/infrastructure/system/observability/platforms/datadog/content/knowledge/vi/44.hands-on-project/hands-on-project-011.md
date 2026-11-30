# Giảm volume và cardinality rồi kiểm chứng khả năng điều tra

Một dashboard usage giảm mạnh chưa đủ chứng minh cấu hình quan sát đã tốt hơn. Có thể bạn chỉ ngừng index một nhóm log, vẫn gửi nguyên lượng dữ liệu; cũng có thể bạn đã xóa đúng tag cần để xác định phiên bản gây lỗi. Bài thực hành này đặt hai mục tiêu cạnh nhau: giảm dữ liệu không cần thiết và giữ được những câu hỏi điều tra đã cam kết.

Hệ thống minh họa là `checkout-api` trong môi trường `lab`, có metrics, structured logs và APM traces. Bạn sẽ lấy baseline, chuẩn hóa metric tags, giảm logs lặp, điều chỉnh indexing/sampling trong phạm vi nhỏ, rồi chạy lại cùng bộ tình huống lỗi.

Các tên metric, số lượng request, ngưỡng và kết quả tính toán trong bài là thiết kế lab. Ghi kết quả đo thực tế của tài khoản; không biến phần trăm minh họa thành cam kết tiết kiệm tiền hoặc khả năng giữ đủ dữ liệu của mọi hệ thống.

## 1. Xác định thành công bằng hai nhóm tiêu chí

Một lượt tối ưu chỉ đạt khi thỏa cả tiêu chí sử dụng dữ liệu lẫn tiêu chí điều tra.

| Nhóm | Câu hỏi nghiệm thu |
| --- | --- |
| Volume | Dữ liệu được tạo, gửi, ingest hoặc index giảm ở lớp nào? |
| Cardinality | Những tổ hợp tên metric/tag nào giảm; chiều nào vẫn truy vấn được? |
| Điều tra | Có xác định được service, version, request lỗi và đường gọi chậm không? |
| Khôi phục | Dữ liệu không còn trong index có thể tìm ở đâu, với thời gian và phạm vi nào? |
| Tính đúng | Dashboard, monitor và SLO liên quan có còn đúng đơn vị và mẫu số không? |
| Vận hành | Ai sở hữu cấu hình, khi nào hoàn nguyên, có phát hiện mất telemetry không? |

Đặt yêu cầu trước khi chỉnh cấu hình. Ví dụ: tìm được cả hai lỗi hiếm trong fixture lab, mở được trace chậm mục tiêu nếu nằm trong chính sách giữ đã chọn, đọc được lỗi theo phiên bản và phân biệt lỗi ứng dụng với đường thu thập bị gián đoạn.

Không yêu cầu giữ nguyên mọi chi tiết nếu mục tiêu đã đồng ý bỏ một phần dữ liệu. Thay vào đó, mô tả chính xác phần mất: chẳng hạn không còn truy vấn metric theo request ID, log debug lặp không được tạo và request thành công thông thường chỉ có mẫu trong index.

Nếu yêu cầu là điều tra bất kỳ request nào trong quá khứ với đủ mọi log và trace, sampling có thể không đáp ứng. Khi đó phải thay đổi thiết kế lưu dữ liệu hoặc điều chỉnh mục tiêu một cách rõ ràng; không dùng một dashboard tổng hợp để tuyên bố đã giữ khả năng truy vết từng request.

## 2. Vẽ các lớp dữ liệu trước khi chọn nút giảm

Một thay đổi cần được đặt vào đúng đường đi:

```mermaid
flowchart LR
    A[Ứng dụng tạo telemetry] --> B[Agent hoặc collector]
    B --> C[Datadog ingestion]
    C --> D[Dữ liệu được index và truy vấn]
    C --> E[Archive logs nếu đã cấu hình]
    C --> F[Metric tổng hợp nếu đã cấu hình]
    D --> G[Dashboard và điều tra]
    E --> H[Tìm lại hoặc rehydrate có giới hạn]
```

Đây là sơ đồ định hướng; mỗi loại tín hiệu có cơ chế riêng. Không giả định mọi metric/span đều có cùng một archive giống logs.

| Thay đổi | Kết quả cần kiểm tra | Điều không tự xảy ra |
| --- | --- | --- |
| Giảm log ngay trong ứng dụng | Ít event/byte được tạo và gửi | Không thể tìm lại log chưa từng được tạo |
| Lọc trước ingestion | Ít dữ liệu đến intake | Không tự xuất hiện trong cloud log archive ở phía sau |
| Log index exclusion | Ít log trong index | Không tự giảm số log đã ingest |
| Unindex metric tags | Ít chiều metric còn truy vấn được theo cấu hình | Không tự ngừng gửi các tags từ ứng dụng |
| APM ingestion sampling | Ít trace/span được gửi vào Datadog theo cơ chế áp dụng | Retention phía sau không cứu trace chưa ingest |
| APM retention filter | Chọn spans đã ingest để giữ cho truy vấn | Không phải cơ chế giảm ingestion |

Log exclusion filters làm dữ liệu rời index nhưng logs đã ingest vẫn có thể đi qua Live Tail, tạo log-based metrics hoặc archive nếu các đường đó được cấu hình. [Datadog Log Indexes](https://docs.datadoghq.com/logs/log_configuration/indexes/).

APM retention filters hoạt động sau ingestion; muốn thay đổi lượng trace gửi vào phải dùng ingestion controls phù hợp. [Datadog Trace Retention](https://docs.datadoghq.com/tracing/trace_pipeline/trace_retention/).

Viết mục tiêu bằng tên lớp cụ thể, ví dụ “giảm indexed logs của completion thành công” thay vì “giảm logs 90%”. Sau đó chọn chỉ số đo đúng lớp ấy.

## 3. Dựng fixture nhỏ, hữu hạn và lặp lại được

Dùng dữ liệu giả lập và một batch hữu hạn. Ví dụ mỗi lượt có 240 request:

| Loại traffic lab | Số request | Tình huống cần quan sát |
| --- | ---: | --- |
| Thành công thông thường | 200 | Đếm traffic và lấy mẫu ngữ cảnh |
| Health check | 20 | Phân biệt tín hiệu sống với log lặp |
| Thành công nhưng chậm | 10 | Tìm critical path |
| Validation thất bại | 8 | Phân biệt lỗi đầu vào và lỗi hệ thống |
| Lỗi hiếm có chủ đích | 2 | Giữ bằng chứng để xác định nguyên nhân |
| Tổng | 240 | Cùng tập input giữa các lượt |

Hai lỗi hiếm phải có định danh lab biết trước và điều kiện tái hiện hữu hạn. Không dùng dữ liệu khách hàng hoặc tạo lỗi liên tục để tăng xác suất thấy trong mẫu.

Trong bản baseline, giả sử mỗi request có một completion log; 220 request ngoài health tạo thêm năm debug log lặp; tám validation có thêm warning và hai lỗi hiếm có thêm error stack. Theo mô hình này:

```text
Completion:              240
Debug lặp:        220 × 5 = 1100
Warning bổ sung:            8
Error stack bổ sung:        2
Tổng log baseline:       1350
```

Đây là số event kỳ vọng từ thiết kế mã lab, chưa phải số đã ingest. Agent drop, retry, timestamp, parsing và đường thu thập có thể làm kết quả thực tế khác. Dùng số thật để báo cáo.

Giới hạn concurrency và thời gian batch. Chạy lượt baseline và lượt thay đổi với cùng số request, cùng input, cùng số instance và cấu hình tài nguyên tương đương. Ghi version ứng dụng/Agent/SDK, thời gian UTC và mọi lần restart.

Không đổi workload cùng lúc với logging. Nếu lượng request giảm một nửa, log volume giảm một nửa chưa chứng minh tác dụng của chính sách.

## 4. Đo baseline theo từng lớp và chuẩn hóa theo công việc

Lập một bảng trước thay đổi:

| Đại lượng | Cách dùng trong lab |
| --- | --- |
| Request đã xử lý | Mẫu số độc lập cho các phép so sánh |
| Logs tạo ra | Kiểm tra số event từ thiết kế ứng dụng |
| Logs ingested | Xác nhận dữ liệu đến Datadog |
| Logs indexed | Đo tác dụng của routing/exclusion |
| Log bytes | Ghi rõ đo trước/sau nén, ở nguồn hay intake |
| Metric series/tags | Cùng metric, khoảng thời gian và chiều được xét |
| APM ingested bytes/spans | Đo ingestion, tách khỏi indexing |
| APM indexed spans | Đo phần còn được giữ để truy vấn |
| Khả năng điều tra | Câu hỏi đạt/chưa đạt và bằng chứng |

Datadog có usage metrics riêng cho APM, gồm `datadog.estimated_usage.apm.ingested_bytes`, `datadog.estimated_usage.apm.ingested_spans` và `datadog.estimated_usage.apm.indexed_spans`. Chọn aggregation phù hợp metadata và khoảng thời gian khi đưa lên dashboard. [Datadog APM Usage Metrics](https://docs.datadoghq.com/tracing/trace_pipeline/metrics/).

Usage là một phép đo có phạm vi và độ trễ; không dùng một giá trị tức thời làm toàn bộ kết quả. Ghi timezone, cửa sổ, nguồn và thời điểm dữ liệu đã đủ để so sánh.

Một bộ chuẩn hóa đơn giản:

```text
log events / request đã xử lý
log bytes / request đã xử lý
APM ingested bytes / request đã xử lý
số tổ hợp metric tags trong cửa sổ đã chốt
câu hỏi điều tra đạt / tổng câu hỏi bắt buộc
```

Không chia hai đại lượng ở hai cửa sổ khác nhau. Nếu request bị retry, ghi cả số yêu cầu ban đầu và số lần xử lý; mỗi mẫu số trả lời một câu hỏi.

Giữ baseline như một ảnh chụp có ngữ cảnh, không chỉ chụp phần trăm. Với schema tag thay đổi, các series cũ có thể vẫn ảnh hưởng những cửa sổ đang xem. Đọc phạm vi thời gian và cơ chế tổng hợp trước khi cho rằng cấu hình chưa có tác dụng.

## 5. Viết trước hợp đồng điều tra

Trước khi loại dữ liệu, chọn các câu hỏi mà nhóm vẫn phải trả lời:

| Mã | Câu hỏi | Bằng chứng tối thiểu | Mức yêu cầu lab |
| --- | --- | --- | --- |
| Q1 | Có lỗi hiếm xảy ra không, ở version nào? | Hai error events và định danh service/version | Bắt buộc |
| Q2 | Lỗi hiếm thất bại ở đâu? | Error stack/context và đường liên kết request/trace theo thiết kế | Bắt buộc |
| Q3 | Vì sao một request mục tiêu chậm? | Trace đã chọn và critical path | Bắt buộc |
| Q4 | Lượng request/lỗi thay đổi thế nào? | Metric có mẫu số đầy đủ theo thiết kế | Bắt buộc |
| Q5 | Tìm được completion của một request thành công đã rời index không? | Archive và quy trình tìm lại đã kiểm chứng | Có điều kiện |
| Q6 | Có tách được service, env, route template và status class không? | Các metric tags còn query được | Bắt buộc |
| Q7 | Có phát hiện mất telemetry không? | Chỉ số thu thập/no data và mốc kiểm tra | Bắt buộc |

Q5 chỉ được đánh dấu đạt nếu archive đã cấu hình trước sự kiện, dữ liệu thực sự có ở đó và bạn đã kiểm tra cách lấy lại. Nếu môi trường không có archive, ghi “không thực hiện”, đồng thời chấp nhận rõ giới hạn điều tra request thành công bị bỏ khỏi index.

Đối với Q2/Q3, chốt một tập request phải được giữ ngay từ thiết kế lab. Chỉ thêm retention filter sau khi trace đã bị loại trước ingestion không tạo lại bằng chứng đã mất.

Một câu hỏi có thể được trả lời bằng nguồn khác sau tối ưu. Ví dụ metric giữ xu hướng, error log giữ nguyên nhân và trace giữ đường gọi. Ghi nguồn thay thế, độ trễ truy cập và phần chi tiết không còn.

Không lấy “dashboard vẫn xanh” làm câu trả lời cho Q1–Q7. Cần mở được những sự kiện mục tiêu và chỉ ra dữ liệu thực tế.

## 6. Tìm cardinality từ tổ hợp thực tế

Custom metric được xác định bởi tên metric và tổ hợp tag values, bao gồm host tag. Vì vậy, cần xem cả tags do ứng dụng gửi và tags được bổ sung từ hạ tầng. [Datadog Custom Metrics](https://docs.datadoghq.com/metrics/custom_metrics/).

Trong lab, metric đếm request có thể đang mang:

```text
metric: lab.checkout.requests
type: count

Tags trước:
env:lab
service:checkout-api
route:/orders/1042
status_class:2xx
request_id:lab-0001
customer_id:customer-17
```

Giả sử `request_id` duy nhất cho từng request. Trong một lượt có 240 request được emit như vậy, chiều này có thể làm số tổ hợp quan sát gần số request, dù các chiều khác có ít giá trị. Số thực tế còn phụ thuộc các tags khác, đường emit và cửa sổ tính.

Không nhân số giá trị riêng của mọi tag rồi xem đó là số series chắc chắn tồn tại. Tích đó là một mức tổ hợp lý thuyết khi các chiều có thể kết hợp đầy đủ. Trong dữ liệu thật, route, status và customer có thể tương quan, nhiều tổ hợp không xuất hiện.

Đề xuất tags sau:

```text
env:lab
service:checkout-api
route:/orders/{order_id}
status_class:2xx
```

Giữ request/customer identifiers trong log hoặc trace phù hợp khi câu hỏi điều tra cần đến chúng, thay vì biến mỗi request thành một chiều metric. Bỏ identifier khỏi metric không có nghĩa tự động phải xóa cùng thuộc tính khỏi mọi sự kiện.

Chuẩn hóa route phải giữ ý nghĩa cần phân biệt. Gộp `/orders/{id}` và `/payments/{id}` thành một route duy nhất có thể làm giảm series nhưng phá Q6. Chọn template từ router/hợp đồng endpoint, không dùng một regex quá rộng rồi coi mọi path giống nhau.

Ghi rõ những chiều bị bỏ không còn được dùng để filter/group metric. Nếu một dashboard hoặc monitor đang phụ thuộc `customer_id`, cần giải quyết nhu cầu đó trước khi loại tag; việc tag có cardinality cao không tự trả lời câu hỏi nó có giá trị hay không.

## 7. Chuẩn hóa metric ở nguồn và giữ nguyên ý nghĩa đếm

Thực hiện thay đổi đầu tiên ở instrumentation của metric lab: giữ tên metric và loại count, bỏ request/customer identifiers, dùng một mã route ổn định đại diện cho template của router.

Pseudocode mô tả schema, không phụ thuộc một SDK cụ thể:

```text
Khi một request hoàn tất:
  tăng lab.checkout.requests thêm 1

  metric tags:
    env = lab
    service = checkout-api
    route = orders_by_id
    status_class = 2xx

  ngữ cảnh sự kiện nếu cần:
    request_id = định danh request thực
    trace_id = context thực từ tracing SDK
    route_template = /orders/{order_id}
```

`orders_by_id` là cách mã hóa ổn định cho route template trong ví dụ. Dùng cùng một quy ước ở các producer; tránh một nơi gửi `orders_by_id`, nơi khác gửi URL đầy đủ.

Kiểm tra metric sau thay đổi:

1. Có datapoint mới từ đúng service/env.
2. Có thể group/filter theo route và status class cần giữ.
3. Tổng request của cùng batch vẫn phù hợp số đã xử lý sau khi áp dụng đúng cách đọc count/rate.
4. Không còn phát request/customer identifiers trên metric mới của lượt sau.
5. Dashboard và monitor liên quan dùng schema đã được chốt.

Không thay count bằng gauge chỉ để ít datapoint hơn. Loại metric quyết định ý nghĩa đo; một ảnh chụp gauge cuối cùng không thay cho số request xảy ra trong cửa sổ.

Kiểm tra cả tags được thêm ngoài ứng dụng: host, container, deployment hoặc global tags. Bỏ `request_id` trong một hàm emit chưa đủ nếu wrapper khác lại thêm nó vào mọi metric.

Trong cửa sổ có cả schema cũ và mới, tổng hợp có thể chứa cả hai tập series. Chốt mốc chuyển đổi và dùng cửa sổ thích hợp; không gửi đồng thời cùng sự kiện qua instrumentation cũ lẫn mới rồi vô tình đếm hai lần.

Nếu một nhu cầu điều tra theo customer vẫn là bắt buộc, giải quyết bằng một thiết kế riêng có ngân sách, chẳng hạn cohort hữu hạn hoặc tìm sự kiện theo định danh. Không tự chuyển mọi customer ID sang tên metric khác vì điều đó chỉ di chuyển vấn đề.

## 8. Tách tối ưu ở nguồn với Metrics without Limits

Nếu chưa thể sửa producer ngay, có thể đánh giá cấu hình tags còn query được cho một custom metric bằng Metrics without Limits. Cơ chế này tách ingested và indexed custom metrics; tag không được index không còn dùng để query/group theo cấu hình, dù dữ liệu tag vẫn được ingest. [Datadog Metrics without Limits](https://docs.datadoghq.com/metrics/metrics-without-limits/).

Đây là một lượt thử khác với mục 7. Đặt câu hỏi rõ:

| Phương án | Muốn giảm | Cần kiểm tra |
| --- | --- | --- |
| Sửa tags ở nguồn | Tổ hợp được producer gửi | Producer thực sự ngừng phát identifiers |
| Cấu hình tags queryable | Phần metric được index theo policy | Tags phục vụ Q6 còn query được |
| Cả hai theo từng bước | Giảm dữ liệu thừa ở nhiều lớp | Phân biệt tác động của mỗi bước |

Trong Metrics Catalog, xem metric mục tiêu, các tags và thông tin volume/usage hiện có. Dùng preview/estimator nếu khả dụng trước khi lưu cấu hình. Estimator có yêu cầu về độ tuổi dữ liệu; một metric lab mới có thể chưa đủ điều kiện. Khi đó ghi giới hạn thay vì bịa số ước lượng. [Datadog Metrics Catalog](https://docs.datadoghq.com/metrics/catalog/).

Chỉ xét một metric hoặc namespace lab đã xác định. Trước khi bỏ một tag, tìm các dashboard, monitor, Notebook và SLO do nhóm biết đang phụ thuộc nó. Một tag ít được query trong vài ngày không tự chứng minh nó không cần cho điều tra lỗi hiếm.

Sau thay đổi, chạy lại Q6 và mở các asset liên quan. Một query trả “no data” hoặc bỏ một group không được coi là thành công chỉ vì cardinality giảm.

Không chuyển thẳng số series giảm thành số tiền giảm. Datadog có mô hình custom metrics theo cardinality và mô hình Metric Name pricing cho hợp đồng tương ứng; cách quy đổi khác nhau. Kết quả lab trước hết là số đo kỹ thuật, còn ảnh hưởng hóa đơn phải đối chiếu mô hình áp dụng. [Datadog Custom Metrics Billing](https://docs.datadoghq.com/account_management/billing/custom_metrics/), [Datadog Metric Name Pricing](https://docs.datadoghq.com/account_management/billing/metric_name_pricing/).

## 9. Giảm log lặp nhưng giữ sự kiện kết thúc có ngữ cảnh

Đối với fixture 240 request, thay đổi ở nguồn đầu tiên là bỏ năm debug log lặp trên mỗi request ngoài health. Giữ completion log, warning của validation và error stack của lỗi hiếm.

Theo thiết kế lab, số event tạo ra giảm từ 1350 xuống:

```text
Completion:       240
Warning:            8
Error stack:        2
Tổng sau nguồn:   250
```

Đây là giảm 1100 event trong mô hình đã đặt ra. Số byte thực tế còn phụ thuộc kích thước mỗi event. Bỏ một payload lớn có thể giảm byte mạnh hơn bỏ nhiều dòng ngắn; đo cả hai nếu mục tiêu gồm băng thông hoặc ingestion bytes.

Completion log cần đủ để trả lời câu hỏi đã chốt. Ví dụ schema rút gọn:

```json
{
  "service": "checkout-api",
  "env": "lab",
  "version": "lab-b",
  "status": "info",
  "event_type": "request_complete",
  "traffic_class": "normal",
  "route_template": "/orders/{order_id}",
  "status_code": 200,
  "duration_ms": 31,
  "request_id": "lab-0001",
  "trace_id": "<context-thuc-tu-tracing-SDK>"
}
```

Đây là schema minh họa. Cấu hình parsing/remapping và log correlation phải phù hợp SDK của bạn; giá trị placeholder không tạo được một trace thật.

Giữ message ngắn, mã sự kiện ổn định, duration có đơn vị rõ và error code hữu hạn khi có. Không chỉ đổi mọi log thành chuỗi “request failed” rồi mất stack, route và version. Cũng không cần ghi toàn bộ payload để biết một request đã hoàn tất với status nào.

Chạy Q1–Q4 ngay sau thay đổi ở nguồn. Nếu Q2 cần một debug event đã bị bỏ, xem liệu có thể đưa ngữ cảnh tối thiểu vào error/completion event hoặc tạo sự kiện có điều kiện khi thất bại.

Thông tin đã không được tạo không thể được archive ở phía sau. Điều này khác hẳn việc event đã ingest nhưng không index. Ghi sự khác biệt vào hồ sơ để người điều tra sau này không tìm một loại log chưa từng tồn tại.

## 10. Giảm indexing và kiểm chứng đường archive

Sau khi xác nhận bản nguồn mới, đánh giá hai rule trong index lab:

| Tập log | Chính sách lab minh họa | Mục đích |
| --- | --- | --- |
| Completion health | Exclude 100% khỏi index | Giảm log lặp của health |
| Completion thành công thông thường | Exclude 90% khỏi index | Giữ một mẫu để khám phá |
| Completion chậm, validation, lỗi hiếm | Không khớp hai rule trên | Giữ bằng chứng mục tiêu |
| Warning/error stack | Không khớp hai rule trên | Giữ ngữ cảnh thất bại |

Chọn query hẹp, chẳng hạn kết hợp `env:lab`, service, `event_type` và `traffic_class` đã parse. Đừng dùng một rule chỉ dựa trên chuỗi “success” nếu message có thể xuất hiện trong error stack hoặc payload.

Logs vào index đầu tiên có filter khớp; exclusion filters cũng có thứ tự xử lý. Xác nhận index và rule thực sự nhận event, không chỉ xem một rule trong danh sách. [Datadog Log Indexes](https://docs.datadoghq.com/logs/log_configuration/indexes/).

Với fixture sau nguồn gồm 250 log, mô hình kỳ vọng indexed là khoảng 50: khoảng 20 completion thường được giữ, 10 completion chậm, 16 event validation và 4 event của hai lỗi hiếm. Số 20 là kỳ vọng sampling, không phải yêu cầu đúng từng lượt. Cách chọn mẫu hoặc grouping có thể làm số thật khác.

Mức exclude 90% có nghĩa mục tiêu giữ khoảng 10% của tập khớp, không phải giữ 90%. Ghi cách diễn đạt rõ để tránh cấu hình ngược.

Nếu muốn Q5 đạt, archive phải được thiết lập trước batch và có filter bao phủ completion mục tiêu. Cloud log archive nhận logs đã ingest theo cấu hình, gồm cả log không index; nhiều archive có routing theo thứ tự. [Datadog Log Archives](https://docs.datadoghq.com/logs/log_configuration/archives/).

Chọn một completion đã biết không có trong index, xác nhận dữ liệu archive và thử đường tìm lại được môi trường hỗ trợ. Với rehydration, dùng time range và query hẹp, kiểm tra quyền và giới hạn scan trước lượt thử. Không cần quét cả ngày để chứng minh một event lab có thể tìm lại. [Datadog Rehydrating from Archives](https://docs.datadoghq.com/logs/log_configuration/rehydrating/).

Live Tail là công cụ xem luồng hiện tại, không phải archive để tìm lại mọi event sau này. Nó cũng có thể được lấy mẫu khi luồng quá lớn; không dùng số dòng trên màn hình làm tổng log ingest chính xác. [Datadog Live Tail](https://docs.datadoghq.com/logs/explorer/live_tail/).

## 11. Giữ xu hướng sau khi giảm log index

Một biểu đồ đếm indexed logs có thể thay đổi vì chính sách sampling, dù số request thật không đổi. Trước khi giảm index, xác định dashboard/monitor nào đang dùng số đếm đó.

Trong lab, dùng metric count request đã thiết kế ở nguồn làm số đo xu hướng đầy đủ theo instrumentation. Giữ các chiều hữu hạn: service, env, route và status class. Với fixture, tổng số request và phân loại lỗi phải vẫn giải thích được.

Nếu chọn metric tạo từ logs, Datadog đánh giá filter trên ingest stream; log bị bỏ ở nguồn không còn đóng góp. Log-based metrics là custom metrics, nên các group-by mới cũng cần ngân sách cardinality. [Datadog Generate Metrics from Ingested Logs](https://docs.datadoghq.com/logs/log_configuration/logs_to_metrics/).

Hai lựa chọn cần được phân biệt:

| Nguồn xu hướng | Điều kiện cần đúng | Điểm cần thử |
| --- | --- | --- |
| Metric từ ứng dụng | Emit một lần ở đúng thời điểm xử lý | Không double count do instrumentation |
| Metric từ ingested logs | Completion được ingest, filter khớp schema | Không mất event vì source drop/filter sai |

Không tạo cả hai rồi cộng vào cùng “request total”. Có thể dùng một nguồn để kiểm tra chéo, nhưng phải ghi rõ chúng đo cùng hay khác tập sự kiện.

Nếu một log-based monitor hiện query indexed logs, đừng mặc định nó tự chuyển sang metric từ ingest. Cập nhật thiết kế có chủ đích và kiểm tra bằng fixture đã biết. Với SLO, xác nhận nguồn good/total, cách xử lý no data và các chiều scope còn giữ.

Không nhân số log còn index lên mười rồi coi đó là tổng chính xác cho mọi cohort. Sampling của tập log có thể không độc lập, có grouping và có nhiều rule. Một ước lượng cần nêu giả định và sai số; số đếm quan trọng nên có nguồn được thiết kế phù hợp.

## 12. Điều chỉnh APM ở đúng lớp và giữ request mục tiêu

Trước lượt APM, ghi ingestion mechanism đang áp dụng và service nào quyết định sampling. Quyết định ở root/upstream có thể ảnh hưởng spans downstream; giảm một service không quyết định sampling có thể không tạo tác động mong đợi. [Datadog APM Ingestion Controls](https://docs.datadoghq.com/tracing/trace_pipeline/ingestion_controls/).

Đặt chính sách lab theo mục tiêu, rồi triển khai bằng cơ chế mà SDK/Agent thực sự hỗ trợ:

| Nhóm request | Mục tiêu lab |
| --- | --- |
| Endpoint lab tạo hai lỗi hiếm | Giữ request mục tiêu qua ingestion và retention |
| Endpoint lab tạo request chậm | Giữ trace phục vụ Q3 |
| Request thành công thông thường | Có thể giảm ingestion trong lượt thử riêng |
| Health check nhiều và ít giá trị điều tra | Đánh giá giảm riêng theo nhu cầu |

Tên endpoint hoặc thuộc tính dùng để quyết định phải có sẵn ở giai đoạn tương ứng. Một head sampling decision được đưa ra trước khi biết request kết thúc có lỗi không; không giả định rule “giữ mọi lỗi” luôn có thể thực hiện chỉ bằng nhìn status ở thời điểm đầu.

Để lab dễ kiểm chứng, có thể dùng endpoint riêng cho lỗi hiếm/chậm, áp dụng chính sách giữ cho chúng và xác nhận từng request mục tiêu đã có trace. “Đặt 100%” là ý định cấu hình; vẫn kiểm tra rate limits, lỗi vận chuyển và dữ liệu thực tế.

Sau ingestion, kiểm tra retention filters cho cùng request mục tiêu. Giữ một span phù hợp trong filter không thay thế việc xác nhận trace còn đủ đường gọi để trả lời Q2/Q3. Xem thứ tự rule và policy đang có hiệu lực.

Không dùng một retention filter mới để bù cho việc đã giảm ingestion quá mức. Không đưa `request_id` vào metric mới chỉ để thay thế mọi trace bị mất; metric không chứa cấu trúc span và error stack.

Nếu dùng metrics tổng hợp của APM hoặc metric từ spans làm xu hướng, kiểm tra nguồn tính của từng metric. Một metric tạo từ spans đã ingest có thể đổi tập mẫu khi ingestion đổi; không mặc định mọi biểu đồ APM đều độc lập với sampling.

Chạy lại hai request lỗi hiếm và request chậm mục tiêu. Nếu không mở được bằng chứng cần thiết, lượt tối ưu APM chưa đạt dù ingested bytes đã giảm.

## 13. Chạy lại bài kiểm tra điều tra bằng bằng chứng thật

Dùng cùng fixture và sổ request mục tiêu cho hai cấu hình. Với mỗi câu hỏi Q1–Q7, ghi truy vấn, khoảng thời gian, kết quả và liên kết. Người thực hiện phải mở được dữ liệu, không chỉ dự đoán cấu hình sẽ giữ nó.

Một trình tự kiểm tra:

1. Chạy batch baseline, ghi số request đã xử lý và các request mục tiêu.
2. Đo usage, lưu schema/tag policy và kết quả Q1–Q7.
3. Chỉ thay đổi metric tags; chạy lại và kiểm tra Q4/Q6.
4. Chỉ thay đổi log generation; chạy lại Q1/Q2/Q4.
5. Áp dụng index policy lab; kiểm tra Q1/Q2/Q5 và monitor liên quan.
6. Thử thay đổi APM trong một lượt riêng; kiểm tra Q2/Q3.
7. Chạy batch tổng hợp trên cấu hình cuối và kiểm tra toàn bộ hợp đồng.

Ví dụ query bắt đầu cho error events của fixture:

```text
env:lab service:checkout-api status:error @traffic_class:rare_failure
```

Chỉ dùng query này nếu schema đã parse `traffic_class` đúng như thiết kế và error event mang thuộc tính đó. Nếu không, dùng filter thực sự khớp dữ liệu. Một query không trả kết quả có thể do sai field, sai index hoặc sai thời gian.

Mở từng error, xác nhận version, request context và stack. Theo trace context thực để mở trace, rồi kiểm tra span thất bại và dependency liên quan. Nếu có log correlation, kiểm tra nó dẫn đến đúng trace; một chuỗi ID xuất hiện trong message chưa tự chứng minh remapping đã đúng.

Với Q3, chọn một request chậm đã giữ, chỉ ra critical path và lý do phân loại chậm. Không thay bằng một biểu đồ p95 tổng hợp khi câu hỏi yêu cầu giải thích một request cụ thể.

Với Q5, ghi ba thời gian: lúc sự kiện xảy ra, lúc tìm lại bắt đầu và lúc bằng chứng sử dụng được. Archive có thể đáp ứng truy xuất lịch sử nhưng khác trải nghiệm truy vấn index trực tiếp. Giới hạn scan và quyền truy cập cũng là một phần của kết quả.

Với Q7, tạo một khoảng không có request mới được biết trước và so sánh với tình huống đường thu thập lỗi nếu môi trường lab hỗ trợ. Cần phân biệt “không có công việc” với “không nhìn thấy công việc”. Nếu chưa kiểm tra được tình huống mất thu thập, ghi thiếu bước đó.

Bảng kết quả cần có ít nhất:

| Câu hỏi | Baseline | Sau thay đổi | Nguồn bằng chứng | Thời gian tìm | Mất chi tiết nào |
| --- | --- | --- | --- | --- | --- |
| Q1 | Đạt/chưa đạt | Đạt/chưa đạt | Link hai lỗi hiếm | Ghi thực tế | Ghi rõ |
| Q2 | Đạt/chưa đạt | Đạt/chưa đạt | Error + request/trace | Ghi thực tế | Ghi rõ |
| Q3 | Đạt/chưa đạt | Đạt/chưa đạt | Trace chậm mục tiêu | Ghi thực tế | Ghi rõ |
| Q4–Q7 | Điền từng dòng | Điền từng dòng | Query/asset tương ứng | Ghi thực tế | Ghi rõ |

Một câu hỏi bắt buộc chưa đạt là lý do sửa chính sách hoặc hoàn nguyên lượt tối ưu liên quan. Không dùng mức giảm volume lớn để bù điểm cho việc mất nguyên nhân của lỗi hiếm.

## 14. Tính mức giảm và giới hạn của sampling

Với hai giá trị đo trên cùng phạm vi:

```text
Mức giảm (%) = (giá trị trước - giá trị sau) / giá trị trước × 100

Volume chuẩn hóa = volume đo được / số request đã xử lý

Cardinality giảm (%) = (C_trước - C_sau) / C_trước × 100
```

Chỉ dùng công thức khi mẫu số trước khác 0. Nếu batch có số request khác nhau, ưu tiên so sánh các đại lượng chuẩn hóa và giải thích phần còn lại.

Theo mô hình log của bài, giảm từ 1350 xuống 250 event được tạo là khoảng 81,5%. Nếu index còn khoảng 50 event sau policy, đó là một kết quả khác ở lớp indexing. Không báo “ingestion giảm khoảng 96%” chỉ bằng số indexed này.

Bảng báo cáo minh họa:

| Chỉ số | Trước | Sau | Ý nghĩa |
| --- | ---: | ---: | --- |
| Log events được tạo theo thiết kế | 1350 | 250 | Bỏ debug lặp ở nguồn |
| Indexed logs kỳ vọng từ policy mẫu | 1350 | Khoảng 50 | Tác động thêm của index exclusion |
| Ingested bytes thực tế | Điền số đo | Điền số đo | Không suy từ số event |
| Metric combinations | C0 | C1 | Cùng phạm vi, có xét tags bổ sung |
| APM ingested bytes | Điền số đo | Điền số đo | Tách khỏi indexed spans |
| Câu hỏi bắt buộc đạt | Điền kết quả | Điền kết quả | Phải giữ yêu cầu điều tra |

Sampling tạo ra giới hạn xác suất. Trong một mô hình đơn giản, nếu mỗi sự kiện được giữ độc lập với xác suất 10%, có hai sự kiện hiếm và không có cơ chế bảo vệ nào khác, xác suất không giữ được sự kiện nào là:

```text
P(không giữ sự kiện nào) = (1 - 0,10)^2 = 0,81
```

Đó là minh họa toán học dưới giả định độc lập, không phải mô tả chính xác mọi sampler Datadog. Group sampling, trace context, các rule bảo vệ và cơ chế retention có thể làm mô hình khác. Nó cho thấy vì sao lấy mẫu ngẫu nhiên thấp không tự đáp ứng yêu cầu phải tìm được cả hai lỗi hiếm.

Tương tự, không dùng phân vị tính từ một tập trace đã chọn lọc như phân vị đầy đủ của mọi request. Không lấy trung bình các p95 từ nhiều nhóm rồi gắn nhãn p95 toàn hệ thống. Giữ nguồn đo, phép tổng hợp và cohort rõ ràng.

Nếu volume giảm do Agent drop hoặc mất exporter, đánh dấu đó là lỗi thu thập, không phải hiệu quả tối ưu. Nếu cardinality giảm vì metric ngừng phát hoàn toàn, Q4/Q6 phải phát hiện được.

## 15. Chuẩn bị hoàn nguyên và phân biệt phần có thể khôi phục

Mỗi lượt thay đổi cần có cấu hình trước, cấu hình sau, người phụ trách và điều kiện quay lại. Chỉ áp dụng trên scope lab đã chọn trong bài thực hành.

Điều kiện hoàn nguyên có thể gồm:

- Thiếu một trong hai lỗi hiếm bắt buộc.
- Không mở được request/trace chậm mục tiêu.
- Metric đếm không khớp fixture sau khi xét cửa sổ và kiểu dữ liệu.
- Dashboard/monitor quan trọng không còn hoạt động theo scope đã chốt.
- Archive không chứa dữ liệu mà chính sách giả định sẽ còn.
- Mất telemetry không được phân biệt với traffic bằng 0.

Hoàn nguyên cấu hình thường chỉ tác động các sự kiện tiếp theo. Nó không tạo lại log chưa từng được tạo, không khôi phục dữ liệu bị drop trước intake và không lấy lại trace đã không được ingest.

| Loại thiếu dữ liệu | Có thể thử làm gì | Giới hạn |
| --- | --- | --- |
| Bị loại khỏi index nhưng có archive hợp lệ | Tìm archive/rehydrate trong phạm vi đã chốt | Cần quyền, dữ liệu còn tồn tại và ngân sách truy xuất |
| Trace đã ingest nhưng không còn truy vấn theo policy/cửa sổ | Kiểm tra khả năng tìm trong nguồn và thời gian còn hỗ trợ | Không mặc định có lưu đầy đủ mãi mãi |
| Log bị bỏ ở nguồn | Bật lại ghi log cho các lượt tương lai | Không tái tạo quá khứ từ cấu hình |
| Tag metric không còn query được | Kiểm tra lại policy và dữ liệu trong cửa sổ phù hợp | Không hứa phục hồi mọi chiều lịch sử |
| Collector/exporter drop | Sửa đường thu thập, chạy lại fixture | Không coi dữ liệu mất là đã tiết kiệm thành công |

Không dùng daily quota như hàng rào duy nhất nếu dữ liệu quan trọng và dữ liệu ồn cùng đi vào một index. Cần kiểm tra điều gì xảy ra khi quota đạt và bằng chứng quan trọng nằm ở đâu. Scope/routing theo giá trị điều tra giúp tránh để health/debug tiêu thụ toàn bộ dung lượng cần cho lỗi.

Lưu changelog của chính sách: mục tiêu, dữ liệu bị ảnh hưởng, các câu hỏi được giữ và kết quả thử. Người điều tra sau này cần biết một khoảng thiếu log là quyết định có chủ đích hay một sự cố thu thập.

## 16. Đưa kết quả vào dashboard usage và quản trị tags

Dashboard cuối không chỉ có đường usage đi xuống. Đặt ít nhất bốn nhóm cạnh nhau:

| Nhóm | Nội dung |
| --- | --- |
| Công việc của hệ thống | Request count, error rate, latency theo nguồn đã xác định |
| Lượng telemetry | Logs ingested/indexed, bytes, APM ingested/indexed |
| Schema metric | Series/cardinality và tags được query theo scope |
| Chất lượng điều tra | Lỗi mục tiêu có đủ bằng chứng, no data, lần kiểm tra gần nhất |

Gắn mốc đổi policy vào timeline. Nếu chỉ nhìn biểu đồ usage theo ngày mà không biết version nào thay đổi instrumentation, rất khó tách hiệu quả thật với biến động workload.

Chọn cảnh báo cho cả tăng bất thường lẫn giảm bất thường. Ví dụ volume tăng kèm một tag mới có thể là cardinality regression; volume rơi về 0 trong khi request vẫn tăng có thể là mất thu thập.

Một chính sách tags hữu ích cho namespace lab:

```text
Owner: nhóm vận hành checkout-api
Metric namespace: lab.checkout.*
Chiều bắt buộc: env, service, route, status_class
Identifier không emit vào metrics: request_id, customer_id
Chiều bổ sung: cần nêu câu hỏi sử dụng và số giá trị dự kiến
Nguồn giữ định danh điều tra: structured logs / traces theo policy
Kiểm tra lại: sau thay đổi instrumentation hoặc khi usage lệch baseline
```

Danh sách trên là quy ước học tập, không phải mọi metric trong tài khoản đều phải có cùng schema. Metric hạ tầng và metric nghiệp vụ có nhu cầu khác nhau; mỗi nhóm cần owner và ngân sách phù hợp.

Khi tạo metric mới từ logs hoặc spans, áp dụng lại chính sách cardinality. Nếu lấy request ID làm group-by trong metric mới, bạn có thể đưa vấn đề vừa loại khỏi instrumentation trở lại bằng một đường khác.

Giữ số liệu usage kỹ thuật tách với kết luận hóa đơn. Khi cần ước lượng chi phí, ghi rõ SKU/mô hình hợp đồng, lượng được bao gồm, cách tính theo thời gian và phạm vi đã xác nhận. Trong bài lab này, chỉ báo mức giảm ở các đại lượng thực sự đo được.

## 17. Viết báo cáo tối ưu có thể kiểm tra lại

Mẫu báo cáo:

```text
Mục tiêu:
Giảm log lặp và metric identifiers trong scope lab,
giữ các câu hỏi Q1-Q7 theo hợp đồng điều tra.

Ngữ cảnh:
Service/env/version; Agent/SDK; số instance.
Khoảng UTC; workload, số request và các request mục tiêu.

Baseline:
Volume ở từng lớp; cardinality và tags.
Kết quả từng câu hỏi điều tra; nguồn và cửa sổ đo.

Thay đổi:
Metric tags ở nguồn hoặc tags queryable.
Log generation; index rules/routing; archive.
APM ingestion và retention; thứ tự các lượt thử.

Kết quả:
Số đo trước/sau; phần trăm và chỉ số chuẩn hóa.
Q1-Q7 đạt/chưa đạt; link bằng chứng; thời gian truy xuất.

Giới hạn:
Chi tiết đã bỏ; sampling; dữ liệu chưa kiểm tra được.
Phân biệt số đo kỹ thuật với ảnh hưởng hóa đơn.

Hoàn nguyên và sở hữu:
Cấu hình trước; điều kiện quay lại; owner.
Chính sách cuối và ngày kiểm tra tiếp theo.
```

Ví dụ kết luận phù hợp với thiết kế lab:

> Sau khi bỏ debug lặp ở nguồn, số log tạo ra trong cùng fixture giảm theo số đo đã ghi. Index policy tiếp tục giảm completion thành công thông thường trong index. Hai lỗi hiếm và request chậm mục tiêu vẫn có bằng chứng đáp ứng Q1–Q3. Định danh request đã rời metric tags, nhưng còn trong những sự kiện được giữ theo policy. Chưa kết luận về mức giảm hóa đơn.

Nếu Q5 chưa thực hiện vì không có archive, phải ghi ngay trong kết quả. Không viết “vẫn tìm lại được mọi log” chỉ vì đã đọc một tài liệu về rehydration.

Nếu Q2 thất bại, kết luận cần nêu rõ lượt nào đã làm mất context và quyết định khôi phục/đổi chính sách. Giảm usage là một quan sát; đạt yêu cầu điều tra là một đánh giá riêng dựa trên fixture.

Đính kèm query và định danh thực tế theo scope được phép dùng. Người đọc cần hiểu thế nào là “đủ bằng chứng” mà không phải hỏi lại người đã làm lab.

## 18. Nghiệm thu cuối và kết thúc môi trường thử

Chạy một batch cuối với cấu hình được chọn. Kiểm tra dữ liệu mới, trạng thái collection và các câu hỏi bắt buộc. Nếu batch cuối khác điều kiện baseline, ghi rõ khác biệt thay vì gộp vào cùng phép so sánh.

Dừng tác nhân gây lỗi/chậm, không để fixture tiếp tục phát dữ liệu. Dọn các lịch thử và monitor tạm theo quy trình của môi trường. Ghi cấu hình instrumentation, indexing, archive và APM cuối cùng; giữ các bằng chứng và changelog cần thiết.

Tự kiểm tra:

1. Bạn đã giảm event tạo ra, bytes gửi vào hay chỉ dữ liệu trong index?
2. Các metric identifiers còn bị thêm lại bởi global tags/wrapper không?
3. Số series là tổ hợp đã xuất hiện hay tích lý thuyết các giá trị tag?
4. Count metric còn đếm đúng fixture sau thay đổi schema không?
5. Log debug bị bỏ có chứa context nào mà error event chưa giữ?
6. Query tìm lỗi hiếm có thực sự mở được cả hai lỗi, đúng version không?
7. Request chậm còn có trace đủ để giải thích critical path không?
8. Archive đã nhận sự kiện trước khi nó rời index và đã thử tìm lại chưa?
9. Dashboard/monitor/SLO có đang dùng một tập mẫu khác trước không?
10. Hoàn nguyên có khôi phục được dữ liệu quá khứ hay chỉ sửa các lượt tương lai?
11. Usage giảm có thể do workload giảm hoặc đường thu thập hỏng không?
12. Kết luận có giới hạn đúng ở số đo kỹ thuật và phạm vi điều tra đã kiểm chứng không?

Bài thực hành đạt khi chính sách cuối giảm dữ liệu thừa trên lớp đã chọn, các câu hỏi bắt buộc vẫn được trả lời bằng bằng chứng và những phần chi tiết bị bỏ đã được ghi rõ.

Tối ưu telemetry có giá trị khi mỗi phần dữ liệu được giữ phục vụ một câu hỏi cụ thể và những câu hỏi quan trọng vẫn trả lời được sau thay đổi.
