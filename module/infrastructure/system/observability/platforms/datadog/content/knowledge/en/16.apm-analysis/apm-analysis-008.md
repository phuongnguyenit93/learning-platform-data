# Tìm trace theo quan hệ giữa nhiều spans

Trong điều tra APM, nhiều câu hỏi không nằm trên một span duy nhất:

> Endpoint checkout nào có một lời gọi payment lỗi ở phía downstream?

Span checkout chứa endpoint và ngữ cảnh request. Span payment chứa kết quả của lời gọi phụ thuộc. Muốn tìm đúng nhóm trace, cần kết hợp điều kiện của các span và quan hệ giữa chúng.

Bài này hướng dẫn dùng **Trace Queries** trong Datadog để diễn đạt sự cùng xuất hiện, quan hệ upstream/downstream, parent trực tiếp và điều kiện vắng mặt. Các tên service, cây trace và kết quả bên dưới đều là dữ liệu minh họa để kiểm tra logic, không phải dữ liệu đã truy vấn trên tài khoản thật.

## 1. Phân biệt hai cấp truy vấn

| Cấp | Đơn vị xét điều kiện | Ví dụ |
|---|---|---|
| Span query | Một span | Span thuộc service payment và có error |
| Trace query | Nhiều span trong cấu trúc của một trace | Checkout là upstream của payment lỗi |
| Trace-level filter | Thuộc tính của trace đã chọn | End-to-end duration vượt một ngưỡng |

Trong span query, các điều kiện kết hợp được áp dụng trên span được xét. Với Trace Queries, bạn định nghĩa các span query mang nhãn rồi kết hợp chúng bằng quan hệ. [Tài liệu Span Query Syntax](https://docs.datadoghq.com/tracing/trace_explorer/query_syntax/), [Tài liệu Trace Queries](https://docs.datadoghq.com/tracing/trace_explorer/trace_queries/)

### Một lỗi thường gặp

```text
service:checkout-api service:payment status:error
```

Chuỗi trên không có nghĩa “một checkout span và một payment error span trong cùng trace”. Nó đặt các điều kiện dịch vụ vào cùng span query.

Nếu một span không đồng thời có hai giá trị service như yêu cầu, query không trả kết quả dù trace thực sự đi qua cả hai service.

Cần tách:

```text
a: env:lab service:checkout-api
b: env:lab service:payment status:error
```

Rồi diễn đạt mối quan hệ trong phần trace query.

## 2. Xác định câu hỏi trước khi chọn toán tử

Các câu sau khác nhau:

1. Trace có checkout và payment lỗi.
2. Checkout là upstream của payment lỗi.
3. Một checkout span là parent trực tiếp của payment lỗi.
4. Trace có checkout nhưng không có payment lỗi.
5. Trace có checkout và có một payment span không lỗi.

Không chọn toán tử chỉ vì nó trả ít dòng hơn. Chọn theo quan hệ cần kiểm tra.

Một bản mô tả ban đầu:

```text
Phạm vi: môi trường lab, khoảng thời gian sự cố
Span a: entry span của POST /checkout
Span b: operation của payment được ghi error
Quan hệ: a nằm upstream của b trong cùng cây trace
Mục tiêu: chọn trace để đọc và kiểm tra tác động
```

Câu mô tả này chưa khẳng định lỗi payment gây lỗi checkout. Nó chỉ xác định tập có quan hệ cần điều tra.

## 3. Tạo các span query rõ nghĩa

Ví dụ trong trình soạn thảo:

```text
a:
env:lab service:checkout-api resource_name:"POST /checkout"

b:
env:lab service:payment status:error

c:
env:lab service:inventory

d:
env:lab service:payment -status:error
```

Nhãn a, b, c, d đại diện cho tập span khớp từng query. Chúng không phải service name và không phải Span ID.

Các thuộc tính dành riêng như service, env, resource_name và status không cần tiền tố @. Thuộc tính ứng dụng thông thường dùng cú pháp tương ứng, ví dụ @merchant.tier. [Tài liệu Query Syntax](https://docs.datadoghq.com/tracing/trace_explorer/query_syntax/)

### Kiểm tra query thành phần trước

Trước khi kết hợp:

- a có thật sự chọn entry span cần tìm không?
- resource_name có đúng tên trong dữ liệu không?
- b đang chọn server operation, client operation hay cả hai?
- status:error có ý nghĩa gì trong integration đang dùng?
- Các phía có cùng môi trường cần kiểm tra không?
- Trường phiên bản hoặc tag có trên span nào?

Một query thành phần không khớp sẽ làm quan hệ có vẻ không tồn tại.

### Không dựa vào tên service giả định

Database span có thể mang tên service theo quy ước SDK và service override. Một dependency cũng có thể chỉ được quan sát từ client, chưa có server span riêng.

Đọc span thật trước, rồi chọn thuộc tính mô tả đúng operation. Không dùng tên service trong sơ đồ kiến trúc thay cho tên đang được gửi vào APM mà chưa đối chiếu.

## 4. Các toán tử quan hệ cơ bản

Trong phần **Traces matching**, dùng nhãn span query:

| Biểu thức | Câu hỏi |
|---|---|
| a && b | Có span khớp a và span khớp b trong trace? |
| a || b | Có ít nhất một trong hai tập? |
| a -> b | Có span a upstream của span b? |
| a => b | Có span a là parent trực tiếp của span b? |
| a && NOT(b) | Có a và không có span khớp b trong trace? |

Đây là các toán tử của Trace Queries, khác cách đặt Boolean bên trong một span query. [Tài liệu Trace Queries](https://docs.datadoghq.com/tracing/trace_explorer/trace_queries/#trace-query-operators)

### Cùng xuất hiện chưa có nghĩa upstream

```text
gateway
├── checkout-api
└── payment: error
```

Checkout và payment cùng trong trace, nhưng nằm ở hai nhánh con của gateway. Checkout không vì thế trở thành ancestor của payment.

### Upstream chưa yêu cầu parent trực tiếp

```text
checkout entry
└── checkout client call
    └── payment server: error
```

Entry checkout nằm phía trên payment trong cây nhưng có span trung gian.

### Parent trực tiếp là quan hệ giữa span

Ngay cả khi sơ đồ kiến trúc gọi là “checkout gọi trực tiếp payment”, SDK có thể tạo một client span nằm giữa entry span và server span.

Nếu a chỉ chọn entry span, a => b có thể không khớp. Điều đó chưa chứng minh hai service không giao tiếp. Đọc parent ID và cấu trúc instrumentation trước khi kết luận.

## 5. Tập trace mẫu để tính kết quả

Giả định mọi span dưới đây thuộc env lab và nằm trong nguồn dữ liệu đủ điều kiện truy vấn. Trong mỗi cây, ký hiệu a, b, c, d tương ứng query ở phần 3.

### T1 — payment nằm sâu hơn một cạnh

```text
a: checkout-api POST /checkout
└── checkout-api client_call authorize
    └── b: payment error
```

Span client_call không khớp a vì resource khác POST /checkout.

### T2 — payment là child trực tiếp

```text
a: checkout-api POST /checkout
└── b: payment error
```

Đây là cấu trúc giả định của một cách instrumentation, không bắt buộc mọi hệ thống có đúng hai span.

### T3 — cùng trace nhưng khác nhánh

```text
gateway root
├── a: checkout-api POST /checkout
└── b: payment error
```

### T4 — có payment không lỗi

```text
a: checkout-api POST /checkout
└── d: payment không error
```

### T5 — nhiều attempt và một nhánh inventory

```text
a: checkout-api POST /checkout
├── b1: payment error
├── b2: payment error
├── d: payment không error
└── c: inventory
```

b1 và b2 đều thuộc tập b. Hai span error không tự chứng minh retry; trong câu chuyện bài tập, chúng được giả định là hai attempt trước lần thành công.

### Kết quả mong muốn theo cấu trúc mẫu

| Trace | a && b | a -> b | a => b | a && NOT(b) | a && d |
|---|---|---|---|---|---|
| T1 | Có | Có | Không | Không | Không |
| T2 | Có | Có | Có | Không | Không |
| T3 | Có | Không | Không | Không | Không |
| T4 | Không | Không | Không | Có | Có |
| T5 | Có | Có | Có | Không | Có |

Bảng cho phép kiểm tra bạn đang viết đúng câu hỏi trước khi dùng dữ liệu lớn.

T3 là đối chứng cho khác biệt giữa cùng xuất hiện và quan hệ cây. T1 là đối chứng cho khác biệt giữa upstream và parent trực tiếp.

## 6. Phân biệt phủ định trên span và phủ định trên trace

Query d:

```text
env:lab service:payment -status:error
```

tìm payment span không khớp error. Trong T5, có một span như vậy nên a && d khớp.

Biểu thức:

```text
a && NOT(b)
```

đòi trace không có span khớp b. T5 có hai payment error nên bị loại.

Hai câu hỏi:

```text
Có ít nhất một payment không lỗi?
```

và:

```text
Không có payment lỗi trong trace?
```

không tương đương.

### Có span thành công chưa có nghĩa không có lỗi

Một workflow có thể retry thành công sau lỗi. Nếu chỉ chọn span cuối không error, bạn có thể bỏ qua chi phí và sự cố ở các attempt trước.

Ngược lại, có error span chưa chứng minh kết quả nghiệp vụ cuối cùng thất bại. Sau khi query chọn trace, vẫn cần đọc root outcome, log và các operation liên quan.

### NOT là kết luận trong dữ liệu quan sát

NOT(b) nghĩa là không có span khớp b trong tập trace được hệ thống xét. Nó không bảo đảm operation payment chưa từng xảy ra ngoài hệ thống quan sát.

Nếu instrumentation thiếu, propagation đứt hoặc dữ liệu không được giữ, query phủ định có thể phản ánh giới hạn dữ liệu hơn là đường thực thi thật.

Đây là lý do các query “không gọi service X” cần được kiểm chứng thận trọng hơn một query tìm thấy span cụ thể.

## 7. Kết hợp nhiều điều kiện có phạm vi rõ

Ví dụ:

```text
(a -> b) && c
```

Ý định đọc:

- Có quan hệ a upstream của b.
- Cùng trace có span khớp c.

Nó không tự yêu cầu c nằm dưới a hoặc nằm trong cùng một nhánh cụ thể với b.

Nếu câu hỏi cần quan hệ với inventory, phải thêm hoặc xây dựng quan hệ phù hợp, rồi kiểm tra cây mẫu. Không dùng sự cùng xuất hiện thay cho một cạnh nhân quả.

### Đặt ngoặc để câu hỏi dễ đọc

Ví dụ:

```text
a && (b || c)
```

khác ý định với:

```text
(a && b) || c
```

Biểu thức thứ hai có thể chấp nhận trace chỉ có c theo nhánh OR. Khi bàn giao, ngoặc giúp người đọc hiểu chủ đích và tránh dựa vào trí nhớ về precedence.

Nếu giao diện báo cú pháp không hỗ trợ một cấu trúc bạn muốn dùng, quay về các quan hệ nhỏ được tài liệu hỗ trợ và xác minh từng bước. Không tự bịa một toán tử “cùng nhánh” hoặc “trước theo thời gian”.

### Một nhãn có thể khớp nhiều span

a không phải biến trỏ duy nhất vào một Span ID. Trong một trace có nhiều span cùng đáp ứng a, cần kiểm tra những span nào thực sự thỏa quan hệ.

Nếu cần ràng buộc chặt một operation, thu hẹp query bằng resource, operation name hoặc thuộc tính có ý nghĩa. Không giả định mọi lần xuất hiện cùng service là cùng một operation.

Với logic phức tạp nhiều nhãn, mở một vài trace đối chứng để kiểm tra cấu trúc thay vì chỉ nhìn số kết quả giảm.

## 8. Thêm điều kiện cấp trace đúng chỗ

Phần Where hỗ trợ điều kiện như:

```text
trace_duration:>5s
span_count(b):>1
total_span_count:>100
```

Các điều kiện tương ứng end-to-end duration, số span khớp query b và tổng số span. [Tài liệu Trace Queries](https://docs.datadoghq.com/tracing/trace_explorer/trace_queries/#trace-level-filters)

Một query bài tập:

```text
a:
env:lab service:checkout-api resource_name:"POST /checkout"

b:
env:lab service:payment status:error

Traces matching:
a -> b

Where:
span_count(b):>1
```

Trong tập mẫu, T5 có hai span khớp b; T1 và T2 mỗi trace chỉ có một.

Không đọc span_count(b) là số trace. Không đọc nó là số lần mọi request gọi payment, vì b chỉ chọn payment error theo định nghĩa hiện tại.

### Span duration khác trace duration

Nếu đặt duration trong span query a, điều kiện đó xét span a.

Nếu dùng trace_duration trong Where, câu hỏi là khoảng end-to-end của trace. Hai đại lượng có thể khác khi công việc bất đồng bộ kéo dài sau operation đầu vào.

Datadog trình bày Trace Queries như một cách truy vấn end-to-end duration, đặc biệt với luồng bất đồng bộ. [Ví dụ Trace Queries của Datadog](https://www.datadoghq.com/blog/trace-queries/)

Ví dụ giả định:

```text
HTTP entry: 0–200 ms
Background work trong cùng trace: 1000–6000 ms
```

Entry duration là 200 ms, trong khi phạm vi trace có thể kéo dài tới 6 giây. Không dùng một giá trị thay cho giá trị kia khi đặt câu hỏi.

## 9. Tìm nhiều call mà chưa vội kết luận N+1

Định nghĩa thêm query e cho nhóm database operation đã xác nhận trong dữ liệu:

```text
e:
env:lab service:orders-db
```

Tên orders-db chỉ là ví dụ. Trong hệ thống thật, chọn các trường khớp đúng database span cần đếm.

Ý định:

```text
Traces matching:
a -> e

Where:
span_count(e):>10
```

Query chọn ứng viên có nhiều span database theo phạm vi đã định. Nó chưa chứng minh:

- Mọi call là cùng một query.
- Chúng chạy tuần tự.
- Số call tăng theo số item đầu vào.
- Các call không cần thiết.
- Đây là nguyên nhân chính của latency.

Sau khi tìm, dùng span list, tree và waterfall để kiểm tra resource, số lượng và chồng lấn. Trace View cung cấp các cách nhìn để đọc span cùng metadata. [Tài liệu Trace View](https://docs.datadoghq.com/tracing/trace_explorer/trace_view/)

Một kết luận có giới hạn:

> Đã tìm nhóm trace có hơn 10 span database khớp e ở downstream của checkout. Cần kiểm tra các query lặp và quan hệ với kích thước đầu vào.

Không gọi mọi trace nhiều span là N+1 chỉ từ ngưỡng đếm.

## 10. Chọn dữ liệu tổng hợp từ đúng span query

Một trace đã được chọn có nhiều nơi chứa thuộc tính.

Ví dụ:

```text
a: checkout entry có merchant.tier=enterprise
b: payment error có error.type=GatewayTimeout
```

Muốn phân nhóm theo merchant.tier, phải chọn nguồn span phù hợp với a trong phần analytics. Nếu chọn b mà b không có thuộc tính đó, kết quả nhóm có thể thiếu hoặc không trả lời câu hỏi.

Trình analytics của Trace Queries yêu cầu chọn span query dùng làm nguồn tổng hợp. [Tài liệu Trace Queries](https://docs.datadoghq.com/tracing/trace_explorer/trace_queries/#analytics)

### Số span khác số trace

Trong tập mẫu:

```text
a && b khớp: T1, T2, T3, T5
Số trace: 4

Số b span trong những trace đó:
T1: 1
T2: 1
T3: 1
T5: 2
Tổng: 5
```

Nếu biểu đồ đếm span từ b, 5 không phải 4.

Nếu mỗi trace mẫu có đúng một a, Count từ a tình cờ bằng số trace của tập đó. Trong dữ liệu thật, cần xác nhận giả định này trước khi gọi Count của span là số request.

Tên biểu đồ nên nêu đơn vị:

- “Số payment error spans trong các trace khớp”.
- “Số checkout entry spans trong nhóm ứng viên”.
- “End-to-end duration của trace theo phép tính đã chọn”.

Đừng gọi mọi số đếm là “lượng request bị ảnh hưởng” khi chưa xác định đơn vị quan sát.

## 11. Hiểu nguồn dữ liệu và tính đại diện

Trace Queries chạy trên dữ liệu trace được index bởi intelligent retention và các trace-level retention filter phù hợp. Việc một span có thể tìm được ở một chế độ tìm kiếm khác chưa đủ chứng minh toàn trace được xét giống nhau trong Trace Queries. [Tài liệu Trace Queries](https://docs.datadoghq.com/tracing/trace_explorer/trace_queries/#how-trace-queries-source-data)

Retention filter có thể giữ các span hoặc trace theo cấu hình. Nếu mục tiêu là điều tra quan hệ xuyên nhiều span, kiểm tra kiểu giữ dữ liệu cần thiết thay vì chỉ tăng số span lỗi được lưu. [Tài liệu Trace Retention](https://docs.datadoghq.com/tracing/trace_pipeline/trace_retention/)

### Không suy rộng phần trăm mẫu thành tỷ lệ toàn traffic

Giả sử danh sách đang hiển thị bốn trace và cả bốn có payment error. Điều đó có thể do query đã yêu cầu payment error ngay từ đầu.

Không kết luận tỷ lệ lỗi payment của toàn service là 100%.

Tương tự, nếu dataset giữ ưu tiên trace lỗi hoặc đa dạng về latency, các Count nhìn thấy cần được diễn giải trong nguồn dữ liệu đó.

Một báo cáo nên nêu:

```text
Trên tập trace đủ điều kiện và khoảng thời gian đã chọn,
query tìm thấy các mẫu có quan hệ này.
```

Muốn tính SLI toàn lưu lượng, cần dữ liệu và mẫu số phù hợp với mục tiêu đó.

### Query rỗng chưa chứng minh quan hệ không tồn tại

Các nguyên nhân có thể là:

- Sai span query.
- Sai hướng mũi tên.
- Đòi parent trực tiếp trong khi có span trung gian.
- Sai time range hoặc environment.
- Context bị tách sang trace khác.
- Instrumentation không tạo operation cần tìm.
- Chính sách ingest hoặc retention không có dữ liệu phù hợp.

Loại trừ từng giả thuyết có thể kiểm tra trước khi khẳng định “checkout không gọi payment”.

## 12. Quy trình điều tra có đối chứng

Một lộ trình thực hành:

1. Viết câu hỏi bằng ngôn ngữ tự nhiên.
2. Chọn thời gian và môi trường.
3. Xác nhận a trả đúng loại span.
4. Xác nhận b trả đúng loại span.
5. Bắt đầu bằng a && b để kiểm tra sự cùng có mặt.
6. Dùng a -> b để kiểm tra hướng cấu trúc.
7. Dùng a => b chỉ khi cần parent trực tiếp.
8. Mở trace khớp và một trace không khớp đã biết.
9. Thêm Where khi cần lọc số lượng hoặc duration.
10. Chọn nguồn span analytics đúng thuộc tính.
11. Ghi nguồn dữ liệu và giới hạn kết luận.

Không đổi cùng lúc tên service, resource, quan hệ, thời gian và điều kiện đếm khi query rỗng. Mỗi thay đổi nên trả lời một giả thuyết cụ thể.

### Đối chứng từ tập mẫu

| Mục đích | Trace đối chứng |
|---|---|
| Phân biệt cùng trace với upstream | T3 |
| Phân biệt upstream với direct parent | T1 |
| Kiểm tra direct parent | T2 |
| Kiểm tra NOT(b) | T4 |
| Phân biệt không lỗi với không có lỗi | T5 |
| Kiểm tra span_count(b)>1 | T5 |

Tập đối chứng làm rõ semantics hơn việc chỉ thấy số kết quả “có vẻ hợp lý”.

## 13. Từ quan hệ quan sát tới giả thuyết nguyên nhân

Query:

```text
a -> b
```

có thể chọn trace với payment error downstream của checkout. Nó chưa chứng minh payment là nguyên nhân duy nhất làm checkout thất bại.

Cần đọc:

```text
Kết quả của checkout
Payment error có được xử lý không
Có retry hoặc fallback không
Thời điểm và duration các operation
Log của error
Các dependency khác
Version hoặc thay đổi liên quan
```

Ví dụ T5 có payment error rồi một payment span không error. Có thể checkout cuối cùng thành công sau retry. Query vẫn hữu ích vì tìm được phần lỗi và chi phí chờ, nhưng tên báo cáo phải phản ánh điều đã quan sát.

### Quan hệ cây không phải so sánh thời gian bất kỳ

a -> b biểu thị upstream trong cấu trúc trace, không phải chỉ “a bắt đầu trước b”.

Hai sibling có thể bắt đầu theo thứ tự rõ ràng mà không thỏa ancestor-descendant. Ngược lại, một child async có thể bắt đầu muộn sau khi parent đã kết thúc theo mô hình instrumentation.

Nếu câu hỏi là “operation nào xảy ra trước trong timeline?”, dùng mốc thời gian và trace view. Đừng dùng mũi tên quan hệ như một toán tử thời gian không được định nghĩa.

### Span links cần đường đọc riêng

Workflow có thể chủ động dùng span links giữa các trace. Đừng mặc nhiên coi toán tử parent-child trong một trace sẽ duyệt mọi link qua trace khác.

Xác nhận mô hình propagation và cách giao diện hỗ trợ quan hệ đang có trước khi dùng kết quả rỗng để nói một worker không liên quan.

## 14. Hồ sơ query có thể bàn giao

Lưu đủ:

```text
Câu hỏi:
Checkout nào có payment error downstream?

Phạm vi:
env lab, khoảng thời gian tuyệt đối

Span query a:
env:lab service:checkout-api resource_name:"POST /checkout"

Span query b:
env:lab service:payment status:error

Traces matching:
a -> b

Where:
Ghi điều kiện thực tế nếu có

Analytics:
Đơn vị và span query nguồn

Kiểm chứng:
Trace ID ví dụ, cây span, parent/span liên quan

Giới hạn:
Nguồn retention, instrumentation, propagation và quyền đọc

Kết luận:
Quan hệ quan sát được và phần còn cần xác minh
```

Một link hoặc ảnh chụp cần đi cùng lời mô tả câu hỏi. Khi người khác mở sau đó, relative time range và dữ liệu retained có thể đã thay đổi.

Đặt tên query theo điều kiện, chẳng hạn “Checkout upstream của payment error trong lab”. Tránh tên khẳng định nguyên nhân như “Payment gây mọi lỗi checkout” khi query chưa chứng minh điều đó.

## 15. Bài tập và câu hỏi tự kiểm tra

### A — cùng có mặt

Trace gateway có a và b là hai child. a && b khớp nhưng a -> b không khớp. Có mâu thuẫn không?

Không. Hai biểu thức hỏi hai quan hệ khác nhau.

### B — span trung gian

Entry checkout gọi client span rồi mới tới payment server. Vì sao a => b có thể bỏ sót nếu a chỉ chọn entry?

Vì parent trực tiếp của b là client span, không phải entry span đã được a chọn.

### C — retry thành công

T5 có hai payment error và một payment không error. Query a && d có khớp không? a && NOT(b) có khớp không?

Biểu thức đầu có; biểu thức sau không. Có một lần không lỗi không loại bỏ sự có mặt của các lần lỗi.

### D — số lượng

Bốn trace khớp nhưng có năm b span. Count từ b là gì?

Là số span khớp b trong tập được tổng hợp, không mặc nhiên là số trace.

### E — thời gian

Entry span 200 ms nhưng một background operation trong cùng trace kết thúc ở mốc 6 giây. Dùng duration của entry thay trace_duration có trả lời cùng câu hỏi không?

Không. Một bên xét span đầu vào, bên kia xét khoảng end-to-end của trace theo dữ liệu quan sát.

### F — thuộc tính nhóm

merchant.tier chỉ có ở a. Muốn phân nhóm khách hàng của trace có payment error, nên chọn nguồn span nào?

Chọn a cho phép tổng hợp dựa trên thuộc tính đó; vẫn kiểm tra đơn vị Count và giả định số entry span trên trace.

### Tự kiểm tra

1. Span query và trace query khác nhau ở cấp điều kiện nào?
2. Vì sao hai service đặt trong một span query không diễn đạt hai span?
3. a && b khác a -> b thế nào?
4. Parent trực tiếp khác upstream qua nhiều tầng ở đâu?
5. Vì sao quan hệ giữa service có thể khác quan hệ giữa hai span cụ thể?
6. -status:error khác NOT(b) ở phạm vi nào?
7. span_count(b) đếm gì?
8. trace_duration khác duration của root ra sao?
9. Khi tổng hợp, vì sao cần chọn đúng span query nguồn?
10. Query không trả trace cần kiểm tra nguồn dữ liệu và propagation thế nào?

Bạn đã nắm được chủ đề khi có thể viết điều kiện riêng cho từng loại span, chọn quan hệ đúng với câu hỏi và kiểm chứng một trace cụ thể trước khi diễn giải toàn bộ tập kết quả.