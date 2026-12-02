# Dùng traces để khoanh vùng lời gọi hoặc phụ thuộc chậm

Khi một endpoint chậm, biểu đồ latency cho biết mức suy giảm nhưng chưa chỉ ra request mất thời gian ở đâu. Một trace có thể cho thấy các lời gọi nối tiếp, phần chạy song song, retry hoặc khoảng chưa được instrument. Đọc đúng những quan hệ đó giúp khoanh vùng đoạn cần điều tra trước khi đổi cấu hình hay yêu cầu một đội dependency sửa hệ thống.

Bài học thuộc chương **Liên kết và điều tra**, hướng dẫn dùng Datadog APM traces để xác định lời gọi hoặc phụ thuộc liên quan tới độ trễ. Các service, spans, khoảng thời gian và số liệu dưới đây đều tự dựng cho lab. Bài không gửi request, tạo tải, sửa instrumentation, chạy SQL hoặc thay đổi production.

## 1. Bắt đầu từ endpoint và phạm vi bị chậm

Một câu hỏi đủ cụ thể:

```text
Endpoint tạo đơn của checkout-lab trong prod, region lab-a,
version release-lab-b có tăng latency trong 02:00–02:15Z ngày 2026-11-29.
Cần biết phần thời gian nào khác với request bình thường cùng loại.
```

Đây là scope giảng dạy, không phải incident thật.

Chọn service, environment, resource/endpoint, khoảng tuyệt đối và các chiều liên quan. Nếu chỉ tìm “trace chậm nhất toàn hệ thống”, dễ chọn một request ngoại lệ không giải thích vấn đề đang ảnh hưởng người dùng.

Datadog APM Service/Resource pages cung cấp đồ thị requests, errors, latency và các đường đi tới traces liên quan. Resource thường là một hành động của service, như endpoint hoặc query. [Tài liệu Resource Page](https://docs.datadoghq.com/tracing/services/resource_page/)

Cần giữ hai mức bằng chứng:

| Mức | Câu hỏi |
|---|---|
| Phân bố/metrics theo scope | Vấn đề phổ biến tới đâu và từ khi nào? |
| Trace cụ thể | Request được quan sát đã đi qua đâu và chờ ở đoạn nào? |

Một trace giúp hiểu cấu trúc, không tự là tỷ lệ của toàn bộ traffic. Một percentile tăng cũng không tự chỉ tên dependency gây nguyên nhân.

## 2. Span là một khoảng được instrument

Trace ghép các spans có quan hệ để mô tả quá trình thực thi. Span có định danh, thời điểm bắt đầu/kết thúc, thuộc tính và quan hệ với span khác; context propagation giúp nối công việc qua thành phần. [OpenTelemetry: Traces](https://opentelemetry.io/docs/concepts/signals/traces/)

Trong điều tra, cần đọc:

| Thuộc tính | Giúp trả lời |
|---|---|
| Service | Thành phần phát span |
| Operation/resource | Công việc được instrument |
| Duration và thời điểm | Khoảng được đo dài bao lâu, chồng với phần nào |
| Parent/child hoặc link | Công việc liên quan theo quan hệ nào |
| Status/error | Có lỗi được ghi theo cách instrumentation không |
| Host/container/version | Bối cảnh runtime có sẵn |
| Peer/dependency metadata | Lời gọi hướng tới đâu theo dữ liệu quan sát |

Các field thực tế thay đổi theo SDK, integration và loại span. Tên của span là mô tả, không bảo đảm ranh giới đo trùng hoàn toàn với điều người đọc tưởng tượng.

Ví dụ một span gọi database có thể đại diện đoạn client được instrument. Nó không tự chứng minh toàn bộ duration là thời gian database server thực thi query.

Một HTTP request chậm có thể không bị đánh dấu error. Lỗi timeout cũng có thể được phản ánh khác nhau ở client và server; đọc thông điệp, status và ranh giới đo trước khi diễn giải.

## 3. Chọn trace chậm và trace đối chiếu

Một cách tìm ban đầu trong môi trường có dữ liệu:

```text
service:checkout-lab env:prod
```

Sau đó dùng facet để chọn endpoint/resource, version, region có thật trong nguồn và khoảng thời gian. Có thể lọc duration theo ngưỡng phù hợp với mục tiêu rồi đọc lại query.

Datadog phân biệt reserved fields như `service`, `env`, `resource_name` với custom attributes thường dùng tiền tố `@`. Dùng autocomplete và event đã biết để kiểm tra cách lọc. [Tài liệu Trace Query Syntax](https://docs.datadoghq.com/tracing/trace_explorer/query_syntax/)

Chọn một tập mẫu:

- Request chậm nhưng thành công.
- Request lỗi hoặc timeout.
- Request bình thường của cùng endpoint/cấu hình.
- Mẫu ở version/region đối chiếu nếu có và đủ tương đồng.

Không chỉ lấy một request có duration lớn nhất. Nó có thể thuộc payload lớn, nhánh nghiệp vụ khác, background work hoặc dữ liệu bị thiếu.

Ghi trace ID, span đang xét và thời điểm. Trong một trace dài, span người dùng chọn không luôn trùng root của toàn trace hoặc entry span đo latency endpoint cần phân tích.

Khi so sánh, giữ loại request, environment, version, dữ liệu đầu vào và điều kiện tải tới mức có thể xác minh. Nếu khác, ghi rõ thay vì giả định cùng tên endpoint là hoàn toàn tương đương.

## 4. Đọc Trace View theo timeline và quan hệ

Datadog Trace View có Flame Graph, Span List, Waterfall và Map. Waterfall đặt từng span trên timeline; flame graph giúp xem cấu trúc cùng thời gian; có thể focus một span và descendants để đọc nhánh liên quan. [Tài liệu Trace View](https://docs.datadoghq.com/tracing/trace_explorer/trace_view/)

Trình tự đề xuất:

1. Xác nhận trace/span đúng với scope đang điều tra.
2. Đọc duration và phần phản hồi mà entry span đại diện.
3. Xem nhánh dài, lời gọi lặp, các khoảng trống và phần song song.
4. Chọn span để đọc operation/resource, dependency và metadata.
5. Đi sâu tới con để tìm đoạn giải thích phần thời gian khác thường.
6. So với trace bình thường trước khi kết luận.

Focus chỉ đổi phần hiển thị, không làm các spans ngoài nhánh biến mất khỏi dữ liệu gốc. Khi bàn giao, nói rõ đã focus vào đâu. [Tài liệu Focus on a span](https://docs.datadoghq.com/tracing/trace_explorer/trace_view/#focus-on-a-span)

Màu sắc giúp nhận diện nhóm, không tự là thang mức nghiêm trọng. Span không đỏ vẫn có thể chậm; span đỏ ngắn có thể chỉ là một retry được xử lý.

Các trường “execution time” hoặc phần trăm trong UI cần đọc theo định nghĩa. Đừng coi một cột thời gian là CPU time chỉ vì có chữ execution.

## 5. Không cộng duration cha và con như công việc nối tiếp

Ví dụ trace lab:

| Span | Khoảng so với entry start | Duration |
|---|---|---:|
| Checkout entry | 0–1.000 ms | 1.000 ms |
| Payment client call | 100–850 ms | 750 ms |
| Payment server | 150–800 ms | 650 ms |
| Database call trong payment | 300–700 ms | 400 ms |

Duration của các span chồng lặp. Cộng 1.000 + 750 + 650 + 400 = 2.800 ms không phải latency của request.

Sơ đồ khái niệm:

```text
Checkout entry:  [----------------------------------------] 1000 ms
Payment client:     [------------------------------]         750 ms
Payment server:       [--------------------------]            650 ms
DB call:                    [----------------]               400 ms
```

Thời gian của payment đã nằm trong khoảng checkout chờ; database lại nằm trong payment theo mô hình đã cho.

Cần hỏi phần nào giải thích latency entry, không phải span nào tạo tổng duration lớn nhất khi cộng mọi tầng. Đặc biệt, client/server spans của cùng lời gọi có thể mô tả hai mặt của một đoạn liên lạc.

Một thao tác dài có thể bao gồm thời gian chờ con, chờ I/O, lock, thread scheduling hoặc công việc chưa được instrument. Duration inclusive không tự là thời gian code riêng của span chạy trên CPU.

## 6. Song song và đường quyết định thời điểm phản hồi

Giả sử request lab làm:

```text
0–100 ms: chuẩn bị.
100–800 ms: gọi inventory, 700 ms.
100–600 ms: gọi pricing, 500 ms, song song với inventory.
800–1000 ms: tổng hợp kết quả và trả phản hồi.
```

Nếu request chờ cả hai nhánh và không có khoảng khác:

```text
Latency = 100 + max(700, 500) + 200 = 1000 ms.
```

Tổng duration hai lời gọi là 1.200 ms, nhưng đoạn chờ chung dài 700 ms.

Nếu inventory giảm từ 700 xuống 400 ms, đoạn chờ thành 500 ms và latency còn 800 ms. Cải thiện 300 ms của inventory chỉ giảm 200 ms latency trong mô hình, vì pricing trở thành ràng buộc.

Nếu request chỉ cần kết quả đầu tiên hoặc có công việc chạy sau response, phép tính khác. Cần hiểu ứng dụng chờ điều kiện gì; quan hệ parent/child một mình chưa mô tả mọi đồng bộ.

Dùng “đường quyết định phản hồi” như cách suy luận theo dependency và join của ứng dụng. Không mặc định một nhãn critical path có sẵn trong mọi APM Trace View hoặc mọi trace đều thể hiện đủ điều kiện đó.

Với nhiều nhánh gần nhau, cải thiện một nhánh có thể làm nhánh khác trở thành điểm cần xử lý tiếp. Không hứa giảm latency bằng toàn bộ duration span đang được chọn.

## 7. Phần thời gian chưa giải thích không tự là CPU

Trong trường hợp con nằm gọn trong cha và đã biết overlap, có thể phân tích phần cha không được các khoảng con bao phủ. Đây là một cách tính theo mô hình, không tự là số đo CPU.

Ví dụ lab:

```text
Parent: 1000 ms.
Child A: 100–500 ms.
Child B: 300–700 ms.

Union khoảng con: 100–700 ms = 600 ms.
Phần ngoài union: 1000 - 600 = 400 ms.
```

Không trừ tổng 400 + 400 để nói phần riêng chỉ 200 ms, vì hai con overlap 200 ms.

400 ms ngoài union có thể gồm code, chờ hoặc thiếu spans. Nếu instrumentation không bao phủ một thao tác chậm, phần này không thể tự cho biết thao tác đó là gì.

Resource span summary của Datadog mô tả execution theo các spans đang active, không chờ child; đó là cách phân bổ theo trace được quan sát. Không đổi trực tiếp thành CPU utilization hoặc thời gian máy xử lý. [Tài liệu Span summary](https://docs.datadoghq.com/tracing/services/resource_page/#span-summary)

Khi phần chưa giải thích lớn, bước tiếp theo có thể là profile, runtime/thread metrics, log hoặc thêm một span có mục tiêu. Chọn nguồn theo giả thuyết thay vì gọi mọi khoảng trống là “code chậm”.
## 8. Phân biệt góc nhìn client, server và dependency được suy ra

Một client span dài nói rằng phía gọi quan sát một khoảng dài theo ranh giới instrumentation. Nếu có server span tương ứng, nó bổ sung góc nhìn phía nhận. Hai số không nhất thiết bằng nhau.

Ví dụ tự dựng:

```text
Client call duration: 830 ms.
Server span duration: 720 ms.
Chênh lệch số duration: 110 ms.
```

Không gọi ngay 110 ms là network latency. Cần xem ranh giới span: thời gian kết nối, truyền, xử lý dữ liệu, chờ ở phía gọi/nhận hoặc khoảng không instrument có được tính ở đâu không.

Nếu dùng start/end từ các máy khác nhau để đặt lên timeline, clock skew và độ chính xác cũng cần được xem xét. Không sửa dịch mọi span theo một chênh lệch tự chọn chỉ để hình lồng nhau đẹp.

Datadog có inferred services để mô tả database, queue hoặc third-party dependency từ outbound calls của service đã instrument. Một node như vậy không có nghĩa dependency đã được cài SDK hoặc có đủ server-side spans. [Tài liệu Inferred services](https://docs.datadoghq.com/tracing/services/inferred_services/)

Khi chỉ có client span, cách viết trung thực là “lời gọi tới dependency mất 830 ms trong trace này”. Chưa đủ để nói server dependency dành 830 ms chạy code hoặc CPU của nó quá tải.

Cần thêm bằng chứng phù hợp từ phía dependency, network hoặc runtime. Nếu đó là hệ thống bên ngoài chưa có quyền quan sát, giữ giới hạn rõ khi bàn giao.

## 9. Một lời gọi chậm khác với nhiều lời gọi nhỏ

Ba dạng cần phân biệt:

| Dạng | Dấu hiệu trong mẫu | Câu hỏi tiếp theo |
|---|---|---|
| Một call kéo dài | Một span có duration cao hơn cohort bình thường | Nó chờ gì, phía nào có bằng chứng? |
| Nhiều call lặp | Cùng resource/operation xuất hiện nhiều lần | Số lần có tăng theo kích thước dữ liệu không? |
| Retry/fallback | Nhiều attempt có quan hệ với lỗi/timeout hoặc chính sách | Attempt nào, điều kiện nào và khoảng chờ nào? |

Ví dụ lab: 50 query nối tiếp, mỗi query 12 ms, có thể tạo 600 ms chờ ở đường request ngay cả khi không query nào đơn lẻ “rất chậm”.

Nếu trước đây chỉ có 5 query với cùng loại input, cần kiểm tra vì sao số call tăng. Có thể là một dạng N+1, thay đổi vòng lặp, mất batch/cache hoặc nhánh nghiệp vụ khác. Trace cho thấy mẫu lặp; kết luận thiết kế cần code và dữ liệu đầu vào hỗ trợ.

Với retry, ba call có thể là ba attempt của một thao tác, không phải ba đơn hàng hoặc ba người dùng. Giữ thứ tự, duration và backoff nếu có thể quan sát:

```text
Attempt 1: 200 ms, timeout.
Khoảng chờ được nguồn ghi nhận: 100 ms.
Attempt 2: 200 ms, timeout.
Khoảng chờ: 200 ms.
Attempt 3: 100 ms, success.

Tổng đoạn nối tiếp trong mô hình: 800 ms.
```

Không coi success cuối là lời gọi chỉ mất 100 ms nếu câu hỏi là người dùng đã chờ bao lâu. Cũng không khẳng định mọi khoảng giữa span là backoff khi chưa có bằng chứng.

Một error span ở attempt đầu có thể không làm entry span lỗi cuối cùng. Ngược lại, không error flag trên một span không chứng minh kết quả nghiệp vụ đúng.

Trước đề xuất tăng retry hoặc timeout, đánh giá tải thêm, deadline toàn request và side effect/idempotency theo quy trình ứng dụng. Bài học chỉ khoanh vùng, không tự đổi chính sách.

## 10. Database chậm: tìm đúng tầng chờ

Tên span database là điểm bắt đầu, không phải kết luận cuối. Những cơ chế có thể cần kiểm tra:

| Giả thuyết | Bằng chứng cần bổ sung |
|---|---|
| Chờ connection pool ở ứng dụng | Pool usage/wait, log hoặc span đo đoạn lấy connection |
| Query thực thi chậm | Dữ liệu database/query tương ứng trong cùng cửa sổ |
| Lock/blocking | Wait/lock evidence và transaction liên quan |
| Nhiều query lặp | Count, resource, thứ tự và logic gọi |
| Kết nối/truyền dữ liệu chậm | Phạm vi client span, telemetry mạng và phía nhận |
| Kết quả lớn hoặc xử lý sau query | Kích thước/kết quả và phần ứng dụng xử lý theo nguồn |
| Instrumentation thiếu | Ranh giới span và phần chưa được đo |

Không chạy lại query production hoặc EXPLAIN có tác động chỉ vì thấy nó trong trace. Trước hết dùng nguồn quan sát đã được phép xem; hành động chẩn đoán thực tế cần đúng quyền và quy trình.

Khi APM và Database Monitoring đã được cấu hình phù hợp, Datadog có khả năng liên kết hai nguồn để điều tra query và request tương ứng. Điều kiện hỗ trợ phụ thuộc database, SDK và propagation mode. [Tài liệu Correlate Database Monitoring and Traces](https://docs.datadoghq.com/database_monitoring/connect_dbm_and_apm/)

Ví dụ nhận định:

```text
Trong các trace được xem, khoảng client database call dài.
Chưa có span riêng cho pool acquisition ở mẫu này.
Cần đối chiếu pool metrics và DBM/query evidence cùng scope trước khi
quy toàn bộ thời gian cho thực thi query trên server.
```

Nếu DBM không có dữ liệu query tương ứng, ghi rõ. Không suy “database không lỗi” chỉ từ việc không tìm được một mẫu.

Khi chia sẻ, tránh sao chép giá trị bind, dữ liệu khách hàng hoặc nội dung nhạy cảm từ SQL/log vào ticket rộng quyền. Giữ resource/query identity đủ để người có trách nhiệm truy vết.

## 11. Bất đồng bộ và queue cần mô hình thời gian riêng

Một request HTTP có thể enqueue công việc rồi phản hồi, trong khi xử lý nền xảy ra sau đó. Latency entry không tự là thời gian nghiệp vụ hoàn tất.

Ví dụ lab:

```text
HTTP request: 0–100 ms, gửi message và phản hồi accepted.
Message bắt đầu xử lý ở mốc 3000 ms.
Consumer xử lý 3000–3500 ms.
```

Có ba câu hỏi khác nhau:

- Người gọi chờ phản hồi HTTP bao lâu?
- Message chờ bao lâu trước khi được consumer xử lý?
- Từ yêu cầu ban đầu tới kết quả nghiệp vụ hoàn tất là bao lâu?

Không cộng hoặc trừ timestamp khác nguồn để tính chính xác queue age nếu chưa hiểu clock và timestamp semantics.

Span links hỗ trợ nối các công việc liên quan không có quan hệ parent/child thông thường, gồm bất đồng bộ hoặc batch, trong cùng hoặc khác trace. Cần instrumentation và dữ liệu hỗ trợ. [Tài liệu Span Links](https://docs.datadoghq.com/tracing/trace_collection/span_links/)

Một link biểu đạt quan hệ đã được instrument, không thay cho điều kiện kiểm chứng tác động hoặc định nghĩa end-to-end của nghiệp vụ.

Nếu context bị mất khi qua queue, phần consumer có thể hiện thành trace khác. Datadog trace context propagation truyền định danh và ngữ cảnh tracing giữa các thành phần; kiểm tra extract/inject và tích hợp liên quan trước khi kết luận không có downstream work. [Tài liệu Trace Context Propagation](https://docs.datadoghq.com/tracing/trace_collection/trace_context_propagation/)

Không ghép trace chỉ vì chúng gần thời gian và có tên giống nhau. Dùng context/link/message identity phù hợp với quyền và chính sách dữ liệu.

## 12. So nhiều trace để biết mẫu nào lặp lại

Sau khi tìm được nhánh nghi ngờ trong một trace, kiểm tra một tập có phạm vi tương đồng. Giữ các nhóm chậm/thường, lỗi/thành công và version/configuration rõ.

Mẫu bảng lab:

| Nhóm | Entry latency | Call count | Duration call liên quan | Giới hạn |
|---|---:|---:|---:|---|
| Bình thường | 250 ms | 5 | Các query ngắn | Cùng endpoint, payload gần tương đương |
| Chậm loại 1 | 1.200 ms | 5 | Một client call rất dài | Cần server/pool evidence |
| Chậm loại 2 | 1.100 ms | 60 | Mỗi call nhỏ | Nghi mẫu gọi lặp |
| Chậm loại 3 | 1.500 ms | 8 | Không đủ giải thích entry | Cần xem chờ/local instrumentation |

Các số là giả định giảng dạy, không phải kết quả thống kê.

Nếu chỉ một nhóm có call count tăng theo payload, ưu tiên giả thuyết vòng lặp/batching. Nếu call count giống nhưng một call kéo dài, ưu tiên câu hỏi về đoạn đó và điều kiện runtime. Nếu phần chờ không được instrument, cần nguồn khác.

Resource Page có span summary và dependency view hỗ trợ xem mẫu trong tập traces; một số breakdown dùng dữ liệu sampled. Đọc nguồn và mẫu số trước khi suy ra mọi request. [Tài liệu Resource Page và Avg Time per Request](https://docs.datadoghq.com/tracing/services/resource_page/#avg-time-per-request)

Không trung bình p95 của các nhóm để gọi đó là p95 chung. Không dùng tổng span duration để thay latency entry.

Một mẫu có thể giúp xác định cơ chế dù chưa đủ để tính prevalence. Muốn nói “phần lớn request chậm do X”, cần một tập dữ liệu và phương pháp đếm tương ứng.

## 13. Dùng Trace Queries khi cần tìm quan hệ qua nhiều service

Query spans thông thường đặt điều kiện lên span được chọn; không nên yêu cầu một span vừa thuộc checkout vừa thuộc payment.

Datadog Trace Queries cho phép định nghĩa nhiều span queries và nối bằng quan hệ. `a && b` yêu cầu cùng xuất hiện; `a -> b` yêu cầu a upstream của b; `a => b` yêu cầu trực tiếp parent. [Tài liệu Trace Queries](https://docs.datadoghq.com/tracing/trace_explorer/trace_queries/)

Ví dụ lab trong editor tương ứng:

```text
Span query a:
service:checkout-lab env:prod

Span query b:
service:payment-lab env:prod status:error

Traces matching:
a -> b
```

Query hỏi về trace có span checkout upstream của một payment error span. Nó không tự chứng minh payment là nguyên nhân gốc hoặc mọi checkout đều gặp lỗi.

Chọn indirect khi giữa entry checkout và payment có client span/nhánh trung gian. Nếu dùng direct chỉ vì “hai service gọi nhau”, có thể bỏ lỡ traces có cấu trúc khác dự định.

Trace-level filter như `trace_duration:>2s` có thể bổ sung trong phần hỗ trợ tương ứng. Đọc đúng duration của view; một duration lấy từ root span không luôn là tổng thời gian mọi công việc bất đồng bộ. [Tài liệu trace-level filters và trace list](https://docs.datadoghq.com/tracing/trace_explorer/trace_queries/)

Khi query không trả kết quả, kiểm tra scope, context, dữ liệu được giữ và cấu trúc. Sự vắng mặt trong tập searchable không tự chứng minh đường gọi chưa từng xảy ra.

## 14. Nối tới logs, profiles và hạ tầng theo giả thuyết

Trace giúp biết nơi nhìn tiếp. Chọn nguồn bằng câu hỏi cần trả lời:

| Điều chưa rõ | Nguồn có thể hỗ trợ khi đã cấu hình |
|---|---|
| Retry, deadline, thông điệp lỗi hoặc config hiệu lực | Logs liên quan trace/span |
| Đoạn local tốn CPU hoặc chờ runtime | Profiles, thread/runtime telemetry |
| Query/wait trên database | DBM và nguồn database |
| Host/container có áp lực tài nguyên không | Infrastructure/runtime metrics cùng scope |
| Kết nối có vấn đề không | Network telemetry được hỗ trợ |
| Phiên bản mới có khác không | Deployment/version và source metadata |

Datadog log correlation dùng trace/span IDs cùng service/env/version được parse đúng. Logs và traces có sampling riêng, nên log chứa trace ID vẫn có thể trỏ tới trace không được giữ. [Tài liệu Correlate Logs and Traces](https://docs.datadoghq.com/tracing/other_telemetry/connect_logs_and_traces/)

Đừng đổi sang truy vấn toàn bộ log cùng phút rồi mặc định mọi lỗi tìm được thuộc request đó. Giữ ID, service, timezone và khoảng liên quan.

Khi APM và Continuous Profiler hỗ trợ trên runtime đã được bật, có thể đi từ span tới Profiles để xem hoạt động code/thread trong khoảng. Điều kiện ngôn ngữ/nền tảng cần được kiểm tra. [Tài liệu Investigate Slow Traces or Endpoints](https://docs.datadoghq.com/profiler/connect_traces_and_profiles/)

Không có profile gắn span không chứng minh ứng dụng không dùng CPU. Có thể do phạm vi thu thập hoặc chưa bật/tương thích.

CPU host cao cùng một trace chậm vẫn chỉ là manh mối. Xác minh đúng process/container, window, workload khác và cơ chế trước khi kết luận CPU là điểm gây chậm.
## 15. Giữ giới hạn của sampling, trace thiếu và instrumentation

Một trace nhìn đầy đủ về mặt hình ảnh chưa chắc bao phủ toàn bộ thao tác ứng dụng. Có thể thiếu span cho lock, pool, thư viện không hỗ trợ, đường async hoặc service chưa instrument.

Datadog tách ingestion và retention; có filter giữ spans cụ thể và filter giữ toàn trace phù hợp. Vì vậy phải hiểu tập đang searchable thay vì coi mọi trace được chọn là bản ghi toàn bộ traffic. [Tài liệu Trace Retention](https://docs.datadoghq.com/tracing/trace_pipeline/trace_retention/)

Các dấu hiệu cần kiểm tra:

| Dấu hiệu | Điều chưa được phép kết luận |
|---|---|
| Client span không có server child | Server chắc không nhận request |
| Parent có phần lớn thời gian không thấy child | Toàn bộ là CPU local |
| Một nhánh xuất hiện thành trace riêng | Không có quan hệ với request ban đầu |
| Không tìm thấy trace từ log ID | Log correlation chắc bị cấu hình sai |
| Chỉ có các trace rất chậm | Phần lớn traffic production đều chậm như vậy |
| Graph không vẽ một đoạn | Đoạn đó không tồn tại trong hệ thống |

Với trace rất lớn, Trace View có thể dùng preview và chỉ hiển thị một phần trước. Kiểm tra trạng thái view và dữ liệu chưa mở trước khi đếm hoặc gọi nhánh nào đó là thiếu instrumentation. [Tài liệu Trace preview](https://docs.datadoghq.com/tracing/trace_explorer/trace_view/#trace-preview)

APM trace metrics và các mẫu trace tìm được có thể có coverage khác nhau; một số cấu hình sampling trước nơi tính metrics cũng ảnh hưởng số tổng. Đọc đường thu thập của tổ chức. [Tài liệu Trace Metrics và sampling impact](https://docs.datadoghq.com/tracing/metrics/metrics_namespace/)

Không bật giữ mọi trace vô thời hạn chỉ để bù một câu hỏi chưa rõ. Xác định đoạn cần instrument/giữ, khoảng điều tra và dữ liệu nhạy cảm để cân bằng bằng chứng với chi phí.

Nếu đề xuất thêm span, ghi thao tác được đo, start/end, quan hệ context và attributes thật sự cần. Một span quá rộng đặt tên “database” không giúp tách pool wait với query execution nếu ranh giới vẫn bao cả hai.

## 16. Quy trình khoanh vùng và chuyển giao giả thuyết

Một quy trình có thể áp dụng cho từng endpoint:

### 16.1. Xác nhận vấn đề ở mức tổng quan

Chọn time range tuyệt đối, service/env/resource, version hoặc region phù hợp. Ghi latency/errors/traffic và phần coverage biết được.

Mục tiêu là xác nhận điều cần giải thích: đuôi latency tăng, mọi request chậm hay chỉ một nhóm. Không bắt đầu bằng việc đổ lỗi cho dependency có tên nổi bật trên map.

### 16.2. Chọn mẫu và đọc đường thực thi

Mở trace chậm, trace lỗi và trace bình thường cùng loại. Xác nhận entry span liên quan rồi xem waterfall, không chỉ sort toàn bộ spans theo duration.

Ghi thứ tự, overlap, join, retry và phần chưa được đo. Phân biệt call count tăng với duration mỗi call tăng.

### 16.3. Khoanh vùng đoạn giải thích chênh lệch

So với baseline:

```text
Quan sát:
Số lời gọi gần tương đương nhưng client call inventory kéo dài.

Điều được hỗ trợ:
Phần chờ inventory nằm trên đường quyết định phản hồi trong các mẫu đã xem.

Chưa xác định:
Phần nào phía client, network hoặc inventory server tạo ra thời gian đó.
```

Đây là kết luận khoanh vùng, chưa là root cause.

### 16.4. Chọn phép kiểm tra tiếp theo

Lập bảng giả thuyết:

| Giả thuyết | Bằng chứng cần kiểm tra |
|---|---|
| Server dependency chậm | Server spans/metrics cùng request và scope |
| Pool phía gọi nghẽn | Pool wait, thread/runtime evidence |
| Network/connectivity | Telemetry phù hợp với cặp endpoint và cửa sổ |
| Nhiều call do logic | Count, input và code path |
| Retry tạo chờ | Attempt, lỗi, backoff và deadline |
| Local work chưa instrument | Profiles hoặc span có mục tiêu |

Không chạy mọi công cụ cùng lúc. Chọn phép kiểm tra có khả năng phân biệt các giả thuyết quan trọng.

### 16.5. Giao việc với câu hỏi cụ thể

Một nội dung bàn giao tự dựng:

```text
Cần đội inventory hỗ trợ xác minh:
Trong TRACE-LAB-04, client call inventory dài 800 ms;
server span tương ứng 720 ms theo dữ liệu lab.

Các mẫu cùng scope cho thấy nhánh này thường kết thúc sau pricing,
nên nó liên quan thời điểm checkout phản hồi.
Chưa quy 80 ms chênh lệch cho network.

Nhờ kiểm tra server wait/query/runtime trong cửa sổ đã ghi,
đối chiếu các ID và version liên quan.
Owner checkout tiếp tục theo dõi tác động và mẫu đối chiếu.
```

Bàn giao một câu hỏi cùng bằng chứng giúp phối hợp tốt hơn câu “inventory gây lỗi”. Không chuyển trách nhiệm chỉ vì tên service xuất hiện trong trace.

## 17. Bài thực hành: checkout có nhánh inventory chậm

Bài tập làm trên dữ liệu tự dựng. Không cần gửi request hay chạy load test.

### 17.1. Trace chậm được cung cấp

Scope: checkout-lab, prod, region lab-a, một request tạo đơn trong cửa sổ đã chọn.

| Span/đoạn lab | Khoảng so với entry start | Duration |
|---|---|---:|
| Checkout entry | 0–1.600 ms | 1.600 ms |
| Validate | 0–100 ms | 100 ms |
| Inventory client | 100–900 ms | 800 ms |
| Inventory server | 140–860 ms | 720 ms |
| DB call trong inventory | 200–760 ms | 560 ms |
| Pricing client | 100–600 ms | 500 ms |
| Assemble | 900–1.100 ms | 200 ms |
| Persist | 1.100–1.500 ms | 400 ms |
| Serialize/response | 1.500–1.600 ms | 100 ms |

Mô hình giả định checkout chờ cả inventory và pricing trước assemble; các đoạn khác nối tiếp như bảng. Không coi mọi trace thực tế đều tuân mô hình này.

### 17.2. Tính thời gian entry đúng overlap

```text
100 + max(800, 500) + 200 + 400 + 100 = 1600 ms.
```

Inventory server và DB call đã nằm trong khoảng client tương ứng của mô hình; không cộng thêm 720 và 560 vào latency entry.

Trong đoạn song song, inventory kết thúc sau pricing 300 ms. Nếu giảm inventory client từ 800 xuống 300 ms mà mọi thứ khác giữ nguyên:

```text
100 + max(300, 500) + 200 + 400 + 100 = 1300 ms.
```

Client call giảm 500 ms nhưng entry chỉ giảm 300 ms, vì pricing trở thành nhánh quyết định join.

Người học cần giải thích vì sao đề xuất “giảm inventory 500 ms thì checkout giảm 500 ms” không đúng trong mô hình này.

### 17.3. Giải thích góc nhìn client và server

Chênh duration inventory client/server là 80 ms. Viết một câu quan sát và một giới hạn:

```text
Quan sát:
Lời gọi client mất 800 ms, server span tương ứng mất 720 ms.

Giới hạn:
Chưa có đủ ranh giới và dữ liệu để gọi 80 ms là network latency.
Cần xem instrumentation, thời gian ngoài server span và nguồn bổ sung.
```

DB call 560 ms cũng chưa tự là toàn bộ query execution trên database server. Nêu bằng chứng muốn có để phân biệt query wait, pool acquisition và thực thi.

### 17.4. Đối chiếu với trace bình thường

Giả sử baseline cùng loại trong lab có:

```text
Validate: 100 ms.
Inventory client: 180 ms.
Pricing client: 200 ms, song song inventory.
Assemble: 50 ms.
Persist: 100 ms.
Serialize: 50 ms.

Entry theo mô hình: 100 + max(180,200) + 50 + 100 + 50 = 500 ms.
```

Trace chậm không chỉ khác inventory: pricing, assemble và persist cũng dài hơn. Một kết luận khoanh vùng nên nêu các đoạn thay đổi và ưu tiên theo mục tiêu, không bỏ dữ kiện để giữ câu chuyện một nguyên nhân.

Có thể hỏi thay đổi tải/configuration nào giải thích đồng thời nhiều đoạn. Giả thuyết về nguyên nhân chung vẫn cần bằng chứng.

### 17.5. Đưa một trace có nhiều call vào tình huống

Trace lab khác có 50 database calls nối tiếp, mỗi call 12 ms; trước/sau là công việc đã đo riêng. Nó có thể chậm vì tổng call count dù không có một call 560 ms.

Người học cần chọn hướng kiểm tra khác: số phần tử đầu vào, batching/cache, code path và call count theo cohort. Không dùng hướng “tìm một query chậm nhất” cho mọi trace.

### 17.6. Thêm giới hạn về tập mẫu

Giả sử đã xem 10 trace được chọn vì chậm; 8 trace có nhánh inventory dài. Không gọi đó là “80% mọi request production bị inventory làm chậm”.

Kết luận phù hợp:

```text
Trong 10 mẫu chậm đã chọn, 8 mẫu có nhánh inventory dài theo tiêu chí lab.
Cần tập và cách chọn mẫu phù hợp để ước lượng mức phổ biến trong traffic.
Các mẫu này đủ làm manh mối ưu tiên kiểm tra cơ chế, chưa đủ cho tỷ lệ toàn hệ thống.
```

Nếu chỉ 2% request của một nguồn tổng quan phù hợp vượt ngưỡng chậm, giữ rõ số đó thuộc nguồn tổng quan chứ không từ 10 trace được chọn.

### 17.7. Sản phẩm bài thực hành

Soạn một hồ sơ có scope, trace/span IDs lab, timeline, cách tính overlap, đoạn cần ưu tiên và hai giả thuyết còn mở. Với mỗi giả thuyết, ghi bằng chứng tiếp theo và đầu mối phù hợp.

Không cần sửa code hoặc query database. Bài tập đánh giá khả năng khoanh vùng và giao câu hỏi điều tra đủ rõ.

## 18. Những lỗi đọc trace thường gặp

| Nhầm lẫn | Cách xử lý phù hợp |
|---|---|
| Span dài nhất luôn là root cause | Đọc ranh giới, con, chờ và cơ chế |
| Duration entry bằng tổng mọi span | Loại double-count cha/con và overlap |
| Giảm một nhánh song song bao nhiêu thì entry giảm bấy nhiêu | Xem join và nhánh cạnh tranh |
| Phần ngoài child là CPU time | Xem wait, runtime và instrumentation còn thiếu |
| Client duration trừ server duration là network | Xác minh ranh giới và nguồn đo |
| Node dependency là server đã instrument | Phân biệt inferred service và server-side evidence |
| Một trace chậm chứng minh mọi request chậm | Đối chiếu phân bố và tập mẫu |
| Nhiều span database là nhiều thao tác người dùng | Giữ call/attempt/request/giao dịch khác nhau |
| Retry cuối pass nghĩa không có vấn đề | Đọc tổng thời gian, tải và failure trước |
| Trace không đỏ nghĩa không chậm | Xem latency độc lập với error status |
| Không thấy child nghĩa không có thao tác | Kiểm tra instrumentation, context, retention và preview |
| Root duration luôn là thời gian nghiệp vụ end-to-end | Định nghĩa response, async và công việc sau đó |
| CPU host cao chứng minh code trong span tốn CPU | Xác minh process, scope và profile/runtime |
| Query một span phải thuộc hai service | Dùng quan hệ nhiều span khi cần |
| Dependency tên giống nhau nghĩa cùng môi trường | Kiểm tra env, endpoint/peer và identity |

Nếu một kết luận vượt quá dữ liệu, thu hẹp câu kết luận và ghi phép kiểm tra tiếp. Khoanh vùng đúng một ranh giới đã là tiến triển hữu ích.

## 19. Mẫu bàn giao và tiêu chí hoàn thành

Mẫu tự dựng:

```text
Câu hỏi / chức năng:
Service / env / region / resource / version:
Khoảng tuyệt đối, timezone:
Nguồn tổng quan và độ bao phủ:

Trace ID / entry span / selected span:
Duration đang được giải thích:
Nhánh nối tiếp / song song / điều kiện join:
Client / server / inferred dependency:
Call count / attempt / retry:
Phần overlap và phép tính:
Phần chưa instrument hoặc chưa quan sát:

Mẫu chậm / lỗi / bình thường đối chiếu:
Điều kiện khác giữa các mẫu:
Quan sát đã xác nhận:
Giả thuyết cần kiểm tra:
Bằng chứng ủng hộ / phản bác:
Nguồn tiếp theo: logs, profiles, DBM, runtime, network hoặc code:
Owner và câu hỏi cần hỗ trợ:
Giới hạn sampling / retention / context / clock:
Link bằng chứng và mốc xem lại:
```

Người học hoàn thành bài khi có thể đọc một trace theo đường thực thi, phân biệt duration inclusive với phần thời gian riêng, đồng thời xử lý đúng cha/con và song song. Với bài lab, cần tính đúng 1.600 ms, giải thích giới hạn client/server và chỉ ra vì sao một mẫu call dài khác một mẫu nhiều call ngắn.

Traces giúp đưa câu hỏi từ “service chậm” tới một đoạn request và một tập giả thuyết có thể kiểm tra. Giữ đúng scope, quan hệ thời gian và giới hạn bằng chứng để khoanh vùng lời gọi chậm mà vẫn để ngỏ những nguyên nhân cần xác minh.
