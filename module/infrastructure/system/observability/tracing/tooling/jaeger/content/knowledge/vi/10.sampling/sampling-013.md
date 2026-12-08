# Kiểm chứng chính sách bằng dữ liệu thử nghiệm thay vì chỉ nhìn số trace

Một chính sách sampling có thể làm số trace trong Jaeger giảm đúng như dự kiến nhưng vẫn giữ nhầm loại trace, bỏ mất trace lỗi hoặc làm đứt quan hệ giữa các span. Ngược lại, số trace tăng không nhất thiết có nghĩa sampling hoạt động tốt hơn: có thể một service gửi span trùng, một pipeline retry dữ liệu hoặc một processor không áp dụng policy như mong đợi. Vì vậy, không thể đánh giá sampling chỉ bằng cách nhìn tổng số trace xuất hiện trong Jaeger.

Với Jaeger v2, ứng dụng thường tạo span qua OpenTelemetry SDK, gửi OTLP đến Collector pipeline rồi dữ liệu được xử lý và xuất đến storage. Muốn kiểm chứng chính sách, cần chuẩn bị tập trace thử nghiệm có đặc điểm biết trước, xác định kết quả mong đợi cho từng trường hợp, chạy qua đúng pipeline dự kiến và đối chiếu dữ liệu ở đầu vào, đầu ra cùng Jaeger UI/Query. Cách này cho biết policy có giữ đúng trace cần thiết, loại đúng dữ liệu không cần thiết và bảo toàn tính toàn vẹn của trace hay không.

## 1. Vì sao số lượng trace chưa đủ để đánh giá sampling?

Tổng số trace chỉ phản ánh một phần kết quả. Nó không trả lời được:

- Trace lỗi có được giữ lại hay bị sampling bỏ mất?
- Trace chậm có được chọn theo ngưỡng latency mong muốn không?
- Các span của cùng một trace có đến đủ và giữ đúng quan hệ cha con không?
- Service nào chiếm phần lớn ngân sách sampling?
- Trace bị loại do policy hay bị mất do lỗi exporter, queue, receiver hoặc storage?
- Sampling có làm thiên lệch dữ liệu theo service, route, phiên bản hoặc loại request không?

Ví dụ, hai lần chạy đều lưu 1.000 trace. Lần thứ nhất giữ đủ trace lỗi và trace chậm theo policy; lần thứ hai vô tình bỏ phần lớn trace lỗi nhưng giữ nhiều health check. Tổng số giống nhau nhưng chất lượng mẫu hoàn toàn khác nhau.

Do đó, kiểm chứng phải so sánh **trace đầu vào với trace được giữ**, dựa trên nhãn và đặc điểm đã biết của dữ liệu thử nghiệm. Số lượng là một chỉ số cần theo dõi, nhưng không thay thế việc kiểm tra nội dung và kết quả của từng nhóm trace.

## 2. Xác định policy và tiêu chí đạt trước khi thử

Trước khi chạy kiểm thử, viết rõ policy đang muốn xác minh. Một policy thường kết hợp nhiều quy tắc, chẳng hạn:

- Lấy mẫu 10% trace bình thường ở head sampler.
- Giữ trace có span status `ERROR` ở tail sampler.
- Giữ trace có tổng thời lượng vượt 1 giây.
- Loại một số operation nhiễu đã xác định, ví dụ health check.
- Giữ trace của một nhóm service quan trọng trong ngân sách riêng.
- Giới hạn tổng số trace hoặc span được xuất mỗi giây.

Mỗi quy tắc cần có tiêu chí kiểm chứng cụ thể. Ví dụ:

| Quy tắc | Dữ liệu cần thử | Kết quả mong đợi |
|---|---|---|
| Head sampling theo tỷ lệ | Nhiều trace bình thường với trace ID ổn định | Tỷ lệ được giữ nằm trong khoảng thống kê đã định |
| Giữ trace lỗi | Trace có ít nhất một span status `ERROR` | Trace được giữ nếu đã đến tail sampler đầy đủ |
| Giữ trace chậm | Trace có thời lượng lớn hơn ngưỡng | Trace được giữ; trace dưới ngưỡng theo policy bình thường |
| Loại health check | Trace có operation/route health check | Chỉ nhóm được chỉ định bị loại |
| Parent-based sampling | Một trace đi qua nhiều service | Các service kế thừa cùng sampling decision |
| Giới hạn lưu lượng | Tập dữ liệu có tốc độ đầu vào biết trước | Lưu lượng đầu ra nằm trong ngân sách mà vẫn đáp ứng ưu tiên |

Tiêu chí đạt nên nêu cả điều kiện đúng và điều kiện không được xảy ra. Ví dụ: “giữ mọi trace lỗi trong fixture đã gửi đủ span” và “không loại nhầm trace bình thường chỉ vì thiếu một attribute tùy chọn”. Điều này giúp phát hiện cả false negative lẫn false positive.

## 3. Tạo bộ dữ liệu thử nghiệm có nhãn kỳ vọng

Một fixture tốt mô tả mỗi trace bằng một mã kiểm thử, nhóm đặc điểm, số span dự kiến và quyết định sampling mong muốn. Không nên dùng dữ liệu production chứa thông tin cá nhân hoặc bí mật làm fixture.

Ví dụ manifest kiểm thử mang tính minh họa:

```yaml
test_cases:
  - case_id: normal-fast-001
    service: checkout-api
    status: OK
    duration_ms: 120
    route: /orders/{id}
    expected: probabilistic

  - case_id: error-payment-001
    service: checkout-api
    status: ERROR
    duration_ms: 240
    route: /orders/{id}
    expected: keep

  - case_id: slow-inventory-001
    service: checkout-api
    status: OK
    duration_ms: 1800
    route: /orders/{id}
    expected: keep

  - case_id: health-check-001
    service: checkout-api
    status: OK
    duration_ms: 8
    route: /health
    expected: drop
```

Đây là định dạng fixture do nhóm kiểm thử tự định nghĩa, không phải schema cấu hình Jaeger v2 hoặc OpenTelemetry Collector. Trường `expected: probabilistic` nghĩa là kết quả phụ thuộc xác suất sampling; không được đòi hỏi một trace đơn lẻ luôn xuất hiện hoặc luôn biến mất nếu policy là xác suất.

Với mỗi fixture, nên lưu các thông tin:

- Mã test case để tìm trace trong kết quả.
- Trace ID cố định hoặc có thể tái tạo, và danh sách span ID dự kiến.
- `service.name`, operation, span kind, status và thời lượng.
- Parent span ID và số span kỳ vọng trong từng service.
- Attributes mà policy sử dụng, như route, environment hoặc loại nghiệp vụ.
- Sampling decision kỳ vọng: keep, drop hoặc probabilistic.
- Điều kiện xác nhận trace đã được gửi đầy đủ đến Collector trước khi đánh giá tail sampling.

Trace ID cố định giúp chạy lại cùng fixture và so sánh kết quả. Tuy nhiên, nếu sampler dùng trace ID để quyết định xác suất, một trace ID cố định có thể luôn rơi vào cùng một phía của ngưỡng. Muốn đánh giá tỷ lệ thống kê, cần một tập trace ID đa dạng và đủ lớn.

## 4. Thiết kế dữ liệu bao phủ các tình huống quan trọng

Không nên chỉ tạo nhiều trace giống nhau. Bộ dữ liệu cần bao phủ những trường hợp có thể làm policy quyết định khác nhau:

| Nhóm fixture | Đặc điểm | Điều cần phát hiện |
|---|---|---|
| Bình thường | Không lỗi, thời lượng thấp | Tỷ lệ head/probabilistic có đúng không |
| Lỗi | Span server hoặc dependency có status `ERROR` | Policy có giữ trace lỗi không |
| Chậm | Tổng thời lượng hoặc span duration vượt ngưỡng | Ngưỡng latency có được áp dụng đúng không |
| Nhiều service | Trace đi qua gateway, API, database và downstream | Span có đầy đủ và giữ đúng parent-child không |
| Thiếu thuộc tính | Không có route, environment hoặc tag tùy chọn | Policy xử lý field thiếu có an toàn không |
| Giá trị biên | Thời lượng bằng, thấp hơn và cao hơn ngưỡng | Điều kiện so sánh có đúng dấu và đơn vị không |
| Nhiều span | Trace có fan-out hoặc nhiều child span | Tail sampler có nhận đủ trace không |
| Đến muộn | Span downstream đến sau span gốc | `decision_wait` có đủ cho dữ liệu thử không |
| Health check | Operation được cấu hình loại | Filter không loại nhầm request nghiệp vụ tương tự |
| Nhiều service name/version | Cùng policy nhưng resource khác nhau | Phân bổ ngân sách và grouping có đúng không |

Với policy latency, tạo ít nhất ba trường hợp: thấp hơn ngưỡng, đúng bằng ngưỡng và cao hơn ngưỡng. Với policy status, thử `OK`, `UNSET` và `ERROR` theo cách instrumentation thực tế phát ra. Với policy attribute, thử cả giá trị hợp lệ, giá trị không mong đợi và trường bị thiếu.

## 5. Kiểm chứng head sampling bằng tập trace có quy mô đủ lớn

Head sampling quyết định khi root span được tạo. Với sampler theo tỷ lệ, không nên đánh giá bằng một vài request. Một tỷ lệ 10% không có nghĩa cứ 10 trace thì chính xác một trace được giữ; kết quả của tập nhỏ có thể lệch đáng kể.

Quy trình kiểm thử:

1. Tạo một tập trace bình thường có trace ID đa dạng và số lượng đủ lớn.
2. Gửi tập đó qua đúng SDK/Java agent và sampler dự kiến dùng.
3. Đếm số trace được đánh dấu sampled và số trace thực sự đến Jaeger.
4. So sánh tỷ lệ quan sát với tỷ lệ cấu hình, có xét sai số thống kê.
5. Lặp lại với nhiều seed/trace ID hoặc nhiều đợt dữ liệu để tránh kết luận từ một mẫu ngẫu nhiên.
6. Kiểm tra downstream service có kế thừa parent decision hay tự sampling độc lập.

Với một tỷ lệ mục tiêu \(p\) và \(N\) trace độc lập, số trace được giữ có kỳ vọng \(Np\). Độ lệch chuẩn gần đúng của số trace được giữ là:

\[
\sigma = \sqrt{Np(1-p)}
\]

Ví dụ, nếu thử 10.000 trace với tỷ lệ 10%, số được giữ kỳ vọng là 1.000; độ lệch chuẩn xấp xỉ 30. Không nên đánh dấu policy thất bại chỉ vì kết quả là 980 hoặc 1.025. Cần đặt khoảng chấp nhận dựa trên kích thước mẫu và yêu cầu thực tế.

Quan trọng hơn, tỷ lệ tổng thể đúng không chứng minh policy không thiên lệch. Hãy chia kết quả theo service, route, status, phiên bản và nhóm nghiệp vụ để xem nhóm quan trọng có bị lấy mẫu thấp bất thường hay không.

## 6. Kiểm chứng tail sampling bằng kết quả xác định

Tail sampling thường phù hợp với kiểm thử theo fixture vì có thể tạo trace có đặc điểm rõ ràng như status `ERROR` hoặc latency vượt ngưỡng. Nếu policy được cấu hình deterministic, mỗi case có thể có kết quả mong đợi cụ thể.

Ví dụ tập kiểm thử:

| Case | Span lỗi | Tổng thời lượng | Policy | Kết quả kỳ vọng |
|---|---|---:|---|---|
| `normal-fast-001` | Không | 120 ms | Chỉ giữ lỗi/chậm | Drop |
| `error-payment-001` | Có | 240 ms | Giữ lỗi | Keep |
| `slow-inventory-001` | Không | 1.800 ms | Ngưỡng 1.000 ms | Keep |
| `slow-boundary-001` | Không | 1.000 ms | Ngưỡng 1.000 ms | Theo đúng semantics ngưỡng đã chọn |
| `health-check-001` | Không | 8 ms | Loại route health | Drop |

Để kết quả có ý nghĩa, phải bảo đảm Collector nhận đủ span của từng trace trước khi tail sampler ra quyết định. Nếu fixture gửi span theo nhiều batch, hãy kiểm tra routing theo trace ID và thời gian chờ. Một trace bị thiếu span do lỗi truyền nhận không thể dùng để kết luận policy tail sampling sai.

Với nhiều Collector replica, cần định tuyến span cùng trace đến cùng sampler. Nếu các span bị chia giữa replica, fixture lỗi có thể không chứa span `ERROR` tại sampler nhận phần còn lại; policy khi đó có thể drop trace dù rule giữ lỗi được cấu hình đúng.

## 7. Kiểm tra tính toàn vẹn của trace, không chỉ quyết định keep/drop

Sau khi trace được giữ, kiểm tra cấu trúc của nó:

- Trace ID của tất cả span thuộc cùng request phải giống nhau.
- Span ID phải duy nhất trong trace.
- Parent span ID phải tham chiếu đúng span cha khi quan hệ cha-con được sử dụng.
- Số span thực tế phải khớp fixture, trừ những span được policy cho phép loại rõ ràng.
- Span kind (`SERVER`, `CLIENT`, `INTERNAL`, `PRODUCER`, `CONSUMER`) phải phản ánh đúng vai trò.
- Resource attributes như `service.name`, `service.version` và environment phải nhất quán.
- Timestamp và duration phải nằm trong khoảng hợp lý; span đến muộn không bị bỏ trước khi tail sampler quyết định.

Một trace có mặt trong Jaeger nhưng chỉ còn root span vẫn có thể là kết quả sampling không đạt nếu fixture dự kiến nhiều service. Kiểm tra completeness giúp phát hiện context propagation lỗi, exporter drop, routing không nhất quán hoặc filter loại nhầm span.

## 8. Đối chiếu dữ liệu ở từng chặng của Jaeger v2

Một bài kiểm thử end-to-end nên ghi nhận số liệu tại nhiều điểm:

```mermaid
flowchart LR
    A[Test fixture và expected manifest] --> B[SDK sampler]
    B --> C[OTLP exporter]
    C --> D[Jaeger v2 receiver]
    D --> E[Processors và sampling]
    E --> F[Storage exporter]
    F --> G[(Trace storage)]
    G --> H[Jaeger Query/UI]
    A --> I[So sánh expected với actual]
    H --> I
```

Nên thu thập:

1. **Generated:** số trace/span mà fixture tạo ra.
2. **Sampled at source:** số trace SDK đánh dấu sampled hoặc chọn xuất.
3. **Exported:** số request/batch và span exporter đã gửi, cùng retry/failure.
4. **Received:** số span receiver Collector chấp nhận hoặc từ chối.
5. **Processed:** số span bị filter, sampling processor giữ hoặc loại.
6. **Exported to storage:** số span/batch storage exporter ghi thành công và lỗi.
7. **Queryable:** trace ID và span có thể tìm thấy trong Jaeger Query/UI.

Tên metric cụ thể phụ thuộc phiên bản Collector, component và cấu hình telemetry. Hãy dùng metric thực tế của bản dựng đang chạy thay vì giả định một tên metric giống nhau ở mọi distribution.

Nếu số generated và exported khác nhau, điều đó có thể do head sampling. Nếu receiver nhận đủ nhưng processor drop nhiều hơn dự kiến, kiểm tra filter/sampling policy. Nếu exporter báo thành công nhưng Query không thấy trace, kiểm tra storage, retention, query backend và time range. Phân tích theo từng chặng giúp phân biệt sampling có chủ đích với mất dữ liệu ngoài ý muốn.

## 9. Ví dụ kế hoạch kiểm thử theo từng lần chạy

Một lần chạy kiểm thử có thể dùng các bước sau:

| Bước | Thao tác | Bằng chứng cần lưu |
|---|---|---|
| 1 | Ghi phiên bản Jaeger v2, Collector, SDK/agent và policy | Version, config hash, thời điểm chạy |
| 2 | Tạo fixture có trace ID và expected decision | Manifest, số trace/span đầu vào |
| 3 | Gửi fixture qua OTLP đến endpoint thử nghiệm | Exporter result, request errors/retries |
| 4 | Thu thập metrics/log của receiver và processor | Accepted/refused/dropped, sampling decisions nếu có |
| 5 | Chờ tail sampler hoàn tất decision window | Thời gian chờ và trạng thái xử lý |
| 6 | Truy vấn Jaeger theo trace ID | Trace có/không, số span, quan hệ parent-child |
| 7 | So sánh expected với actual | Keep/drop đúng, completeness và sai lệch |
| 8 | Lặp lại với tải khác hoặc policy mới | Kết quả theo từng service/nhóm và xu hướng |

Không thay đổi nhiều tham số cùng lúc. Nếu thay tỷ lệ sampling, tail policy, batch size và routing đồng thời, khi kết quả thay đổi sẽ khó xác định nguyên nhân. Giữ lại cấu hình, phiên bản và manifest của từng lần chạy để có thể tái lập.

## 10. Tiêu chí đánh giá chất lượng mẫu

Ngoài tỷ lệ giữ trace, có thể đánh giá các chỉ số sau:

| Chỉ số | Cách hiểu | Ý nghĩa |
|---|---|---|
| Keep precision | Trong các trace được giữ, tỷ lệ thuộc nhóm policy muốn giữ | Đo mức giữ đúng mục tiêu |
| Keep recall | Trong các trace thuộc nhóm cần giữ, tỷ lệ thực sự được giữ | Phát hiện trace quan trọng bị bỏ |
| False drop rate | Tỷ lệ trace cần giữ nhưng bị loại | Đo nguy cơ mất dữ liệu phục vụ điều tra |
| False keep rate | Tỷ lệ trace không cần giữ nhưng vẫn được chọn | Đo hiệu quả tiết kiệm ngân sách |
| Trace completeness | Tỷ lệ trace được giữ có đủ span dự kiến | Đo chất lượng hành trình xuyên service |
| Service coverage | Mức bao phủ các service/route/phiên bản trong mẫu | Phát hiện nhóm bị thiếu dữ liệu |
| Output budget | Trace/s, span/s hoặc bytes/s sau sampling | Xác nhận chi phí nằm trong ngân sách |

Các chỉ số precision/recall cần nhãn kỳ vọng từ fixture. Trong production, nhãn “trace đáng giữ” có thể không biết trước; fixture kiểm thử cung cấp ground truth để đánh giá policy trước khi triển khai.

## 11. Lỗi thường gặp khi chỉ nhìn số trace

| Quan sát | Kết luận sai dễ mắc | Kiểm tra đúng |
|---|---|---|
| Tổng trace giảm đúng tỷ lệ | Sampling hoạt động hoàn hảo | Kiểm tra trace lỗi, chậm, service coverage và completeness |
| Tổng trace tăng | Sampling tốt hơn | Kiểm tra duplicate export, retry và policy có bị vô hiệu hóa không |
| Trace lỗi xuất hiện trong Jaeger | Tất cả trace lỗi đều được giữ | So sánh fixture lỗi đầu vào với trace lỗi đầu ra để tính recall |
| Trace không xuất hiện | Sampling đã drop | Kiểm tra exporter, receiver, processor, storage và query |
| Một trace được giữ | Các span của trace đều đầy đủ | So sánh span ID, parent ID và số span với manifest |
| Tỷ lệ tổng thể đạt target | Các service đều được lấy mẫu công bằng | Chia kết quả theo service, route, version và environment |
| Tail sampler drop trace | Policy sai | Xác minh sampler đã nhận đủ span và trace không bị chia replica |

## 12. Kiểm thử tải và kiểm thử hồi quy

Sau khi policy đạt với fixture nhỏ, cần kiểm tra hành vi ở tải gần với thực tế. Tăng lưu lượng theo từng mức và theo dõi cả sampling lẫn sức khỏe pipeline:

- Tăng dần trace/s để xác định điểm tỷ lệ sampling bắt đầu thay đổi hoặc queue bắt đầu tăng.
- Tăng số span trên mỗi trace để kiểm tra ngân sách span/s và bộ nhớ tail sampling.
- Tạo burst ngắn để kiểm tra batch, retry, memory limiter và queue.
- Làm chậm storage trong môi trường thử nghiệm để phân biệt sampling drop với exporter backlog.
- Thử restart Collector và kiểm tra queue/persistent queue nếu cấu hình có sử dụng.
- Lặp lại fixture sau mỗi lần đổi policy hoặc nâng cấp Jaeger/Collector/SDK.

Kiểm thử hồi quy nên so sánh kết quả theo case ID và policy version. Một thay đổi nhỏ về filter expression, attribute name hoặc latency threshold có thể làm kết quả khác dù tổng trace vẫn tương tự.

## 13. Thực hành tốt

- Viết tiêu chí keep/drop trước khi chạy và dùng `menuLevel2`/mục tiêu policy làm phạm vi kiểm thử rõ ràng.
- Dùng fixture tổng hợp có trace ID, span ID, attributes và expected decision; không dùng dữ liệu nhạy cảm production.
- Bao phủ trace bình thường, lỗi, chậm, health check, field thiếu, giá trị biên và trace nhiều service.
- Với head sampling xác suất, dùng tập trace ID đủ lớn và khoảng thống kê; không đánh giá từ vài request.
- Với tail sampling, bảo đảm Collector nhận đủ span, đúng decision window và định tuyến theo trace ID.
- Đối chiếu trace ID, span ID, parent, kind, attributes và span count để xác nhận completeness.
- Đo generated, sampled, exported, received, dropped, storage-written và queryable; phân biệt sampling với mất dữ liệu.
- Đánh giá precision, recall, false drop, completeness và coverage theo nhóm service/route.
- Lưu manifest, policy version, cấu hình và kết quả để tái lập kiểm thử.
- Thay đổi từng nhóm tham số có kiểm soát, chạy hồi quy trước khi triển khai rộng.

## 14. Tóm tắt

Kiểm chứng sampling cần dữ liệu thử nghiệm có nhãn kỳ vọng và tiêu chí keep/drop cụ thể. Tổng số trace chỉ cho biết quy mô đầu ra; nó không chứng minh trace lỗi được giữ, trace không cần thiết bị loại đúng hoặc các span của một request còn đầy đủ. Hãy xây dựng fixture bao phủ trace bình thường, lỗi, chậm, nhiều service, thiếu attribute và giá trị biên; sau đó so sánh expected với actual.

Với head sampling, dùng đủ trace ID để đánh giá tỷ lệ theo thống kê và kiểm tra parent-based propagation. Với tail sampling, xác nhận Collector nhận đủ span, chờ hết decision window và định tuyến cùng trace đến cùng sampler. Cuối cùng, đối chiếu số liệu từ SDK đến receiver, processor, storage exporter và Jaeger Query. Cách kiểm thử theo dữ liệu giúp xác nhận policy vừa đáp ứng ngân sách vừa giữ được trace có giá trị điều tra.
