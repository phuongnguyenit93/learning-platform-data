# Đo volume, chất lượng dữ liệu và hiệu quả sau thay đổi

Một thay đổi sampling hoặc retention chỉ có ý nghĩa khi giúp nhóm vận hành dùng dữ liệu hiệu quả hơn mà vẫn điều tra được những tình huống quan trọng. Biểu đồ lượng trace giảm chưa đủ chứng minh thay đổi thành công. Traffic có thể tự giảm, một service có thể ngừng gửi dữ liệu, hoặc filter mới có thể bỏ mất đúng span cần tìm khi sự cố xảy ra.

Bài học này hướng dẫn xây cách đo cho Datadog APM sau khi đổi ingestion sampling hoặc retention filter. Mục tiêu là nối được ba phần: lượng dữ liệu đã thu nhận và index, chất lượng bằng chứng còn lại, và tác động tới hoạt động điều tra cùng mức sử dụng. Các ngưỡng, con số và thuộc tính trong ví dụ là giả định của bài học, không phải mặc định sản phẩm hay tiêu chuẩn chung.

## 1. Định nghĩa thành công trước khi đổi cấu hình

Viết một giả thuyết có thể kiểm chứng thay vì chỉ đặt mục tiêu “giảm trace”. Ví dụ:

> Với traffic checkout production có cơ cấu endpoint tương đương, giảm bytes ingest trên mỗi request và số span indexed trên mỗi request, đồng thời vẫn tìm được các ca lỗi cuối cùng, độ trễ cao và luồng đối soát đã xác định.

Sau đó tách thành ba nhóm điều kiện:

| Nhóm đánh giá | Câu hỏi cần trả lời | Ví dụ bằng chứng |
| --- | --- | --- |
| Volume | Dữ liệu giảm ở tầng nào, giảm bao nhiêu sau chuẩn hóa? | Bytes ingest/request, span indexed/request |
| Chất lượng | Các ca cần điều tra còn có dữ liệu đúng và đủ không? | Kết quả truy vấn fixture, thuộc tính, liên kết trace |
| Hiệu quả | Với lượng sử dụng mới, nhóm có hoàn thành việc điều tra không? | Tỷ lệ điều tra thành công, thời gian tìm bằng chứng, xu hướng sử dụng |

Một điều kiện về chất lượng có thể quan trọng hơn mục tiêu giảm volume. Nếu nhóm yêu cầu phải điều tra được lỗi thanh toán hiếm gặp, lượng index giảm thêm không bù được việc mất toàn bộ bằng chứng cho nhóm lỗi này.

Ghi rõ ai chấp nhận kết quả: chủ service xác nhận câu hỏi điều tra, nhóm nền tảng xác nhận pipeline và mức sử dụng, người vận hành xác nhận khả năng tìm dữ liệu. Không để một biểu đồ tổng hợp thay cho cả ba góc nhìn.

## 2. Đo đúng tầng: ingestion và indexing là hai trục khác nhau

Dùng một sơ đồ đơn giản để đặt tên cho dữ liệu:

```text
Traffic ứng dụng
    ↓ instrumentation và truyền trace context
Span được tạo
    ↓ ingestion controls, giới hạn và vận chuyển
Dữ liệu đã ingest vào Datadog
    ↓ retention filters và cơ chế giữ dữ liệu
Span được index để tìm kiếm theo retention
    ↓ truy vấn, dashboard, mở trace, điều tra
Bằng chứng được người vận hành sử dụng
```

Đổi retention filter tác động tới việc giữ/index sau ingestion. Nó không tự giảm lượng dữ liệu đã được Agent gửi và Datadog ingest. Vì vậy, nếu mục tiêu là giảm bytes ingest, cần đo và thay đổi ở tầng ingestion phù hợp. [Tài liệu Trace Retention của Datadog](https://docs.datadoghq.com/tracing/trace_pipeline/trace_retention/).

Các metric sử dụng APM cần biết gồm:

| Metric | Vai trò khi đánh giá |
| --- | --- |
| `datadog.estimated_usage.apm.ingested_bytes` | Theo dõi lượng dữ liệu ingest theo bytes |
| `datadog.estimated_usage.apm.ingested_spans` | Theo dõi lượng span ingest |
| `datadog.estimated_usage.apm.ingested_traces` | Theo dõi chỉ số trace ingest theo phạm vi cơ chế được metric ghi nhận |
| `datadog.estimated_usage.apm.indexed_spans` | Theo dõi lượng span indexed thuộc phạm vi metric sử dụng |

Datadog phân biệt ingestion theo bytes với indexing theo span. Metric `ingested_traces` không nên được mặc định xem là bộ đếm mọi loại trace trong mọi cơ chế sampling; tài liệu hiện mô tả phạm vi head-based sampling. Kiểm tra định nghĩa và cách tổng hợp trước khi dùng. [Tài liệu APM Usage Metrics](https://docs.datadoghq.com/tracing/trace_pipeline/metrics/).

Không đổi đơn vị giữa chừng: 1 trace không tương đương 1 span, và 1 span không có kích thước bytes cố định. Một request tạo thêm nhiều span con hoặc thuộc tính lớn có thể tăng lượng ingest dù số request không đổi.

## 3. Chốt hợp đồng đo lường cho từng chỉ số

Mỗi chỉ số nên có một mô tả ngắn gồm phạm vi, đơn vị, nguồn và mẫu số. Ví dụ:

```text
Chỉ số: bytes ingest trên request checkout
Tử số: bytes ingest của phạm vi checkout đã thống nhất
Mẫu số: số request checkout từ nguồn traffic độc lập với tập retained spans
Khoảng thời gian: cùng cửa sổ 1 giờ, cùng múi giờ
Phân nhóm: env, endpoint chuẩn hóa, phiên bản ứng dụng khi cần
Loại trừ: synthetic và load test nếu chúng không thuộc mục tiêu đánh giá
Giới hạn: phạm vi gán bytes phải nhất quán giữa hai giai đoạn
```

Tử số và mẫu số phải nói về cùng đối tượng. Nếu tử số chứa bytes của cả chuỗi downstream nhưng mẫu số chỉ là request vào một endpoint, hãy ghi rõ đó là bytes toàn chuỗi trên mỗi request vào, thay vì gọi chung là bytes của service.

Khi attribution theo `sampling_service`, bytes được gán theo service đưa ra quyết định sampling; khi theo `service`, góc nhìn là service phát ra span. Hai cách nhóm phục vụ những câu hỏi khác nhau. Không cộng các báo cáo khác chiều rồi xem đó là tổng lưu lượng mới. [Giải thích chiều sampling_service](https://docs.datadoghq.com/tracing/trace_pipeline/metrics/).

Trước khi đặt công thức dashboard, kiểm tra metric là count, rate hay gauge, cùng cách rollup và cách tính tổng theo thời gian. Cộng các điểm biểu diễn “mỗi giây” mà không xét bước thời gian có thể tạo ra một tổng sai. Bài học dùng các tổng đã được tính đúng trong cùng cửa sổ, không áp đặt một cú pháp query cho mọi metric.

## 4. Xây baseline đủ đại diện

Baseline là dữ liệu trước thay đổi kèm bối cảnh, không chỉ là ảnh chụp một thời điểm. Chọn thời gian quan sát bao phủ những biến động liên quan:

- Giờ cao điểm và thấp điểm.
- Ngày thường và đợt chạy batch quan trọng.
- Endpoint phổ biến và luồng ít traffic.
- Tình huống lỗi, chậm và retry mà nhóm thường phải điều tra.

Nếu hệ thống có chu kỳ tuần rõ, so sánh hai giờ liền kề có thể thiếu đại diện. Nếu thay đổi cần xử lý nhanh, có thể bắt đầu với cửa sổ ngắn nhưng phải ghi giới hạn và lên lịch xác nhận trong chu kỳ dài hơn.

Ghi các yếu tố có thể làm số đo thay đổi dù sampling không đổi:

| Yếu tố | Tác động có thể có |
| --- | --- |
| Traffic giảm | Volume tuyệt đối giảm tự nhiên |
| Cơ cấu endpoint thay đổi | Số span/request và bytes/request thay đổi |
| Release thêm instrumentation | Nhiều span hoặc thuộc tính hơn trên cùng request |
| Đổi kiến trúc gọi service | Trace dài hơn hoặc có nhiều nhánh hơn |
| Sự cố dependency | Tăng retry, lỗi và độ dài trace |
| Tăng hoặc giảm số instance | Giới hạn áp dụng theo instance có thể thay đổi tổng hành vi |
| Synthetic/load test mới | Thêm traffic khác với người dùng thật |

Đánh dấu deployment và thay đổi cấu hình trên cùng trục thời gian. Nếu một release ứng dụng diễn ra cùng lúc với đổi sampling, không quy toàn bộ biến động cho sampling khi chưa tách được ảnh hưởng.

## 5. Chuẩn hóa volume theo traffic

Cho một cửa sổ có:

```text
R = số request từ nguồn traffic phù hợp
B = tổng bytes ingest
S = tổng span ingest
I = tổng span indexed trong phạm vi metric sử dụng
```

Có thể tính:

```text
Bytes ingest/request      = B / R
Span ingest/request       = S / R
Span indexed/request      = I / R
Bytes ingest/span         = B / S
Tỷ số indexed/ingested    = I / S
```

Chỉ tính khi mẫu số hợp lệ và các phạm vi tương thích. Nếu không có traffic hoặc dữ liệu chưa về đủ, hiển thị “không đủ dữ liệu” thay vì 0% thành công. Tỷ số `I/S` là chỉ số mô tả theo hai metric đã chọn, không tự là xác suất giữ một trace hay tỷ lệ mọi dữ liệu còn searchable.

Ví dụ hai cửa sổ có cơ cấu traffic tương đương:

| Chỉ số | Trước | Sau |
| --- | --- | --- |
| Request checkout | 1.000.000 | 800.000 |
| Bytes ingest | 120 GB | 60 GB |
| Span ingest | 60.000.000 | 30.000.000 |
| Span indexed | 6.000.000 | 2.400.000 |

Giả sử dùng GB thập phân, kết quả chuẩn hóa là:

```text
Bytes ingest/request:
  Trước: 120.000 bytes
  Sau:    75.000 bytes
  Giảm:   37,5%

Span ingest/request:
  Trước: 60
  Sau:   37,5
  Giảm:  37,5%

Span indexed/request:
  Trước: 6
  Sau:   3
  Giảm:  50%
```

Volume ingest tuyệt đối giảm 50%, nhưng mức giảm trên mỗi request chỉ là 37,5% vì traffic cũng giảm 20%. Nếu chỉ báo “giảm ingestion 50% nhờ cấu hình”, kết luận đã gộp cả ảnh hưởng traffic.

## 6. Phân tầng để tránh trung bình tổng che mất vấn đề

Chuẩn hóa toàn service vẫn có thể sai lệch nếu cơ cấu traffic thay đổi. Ví dụ endpoint đọc catalog tạo ít span, còn checkout gọi nhiều dependency. Khi catalog chiếm tỷ trọng lớn hơn, bytes/request toàn hệ thống có thể giảm dù không có nhóm endpoint nào tiết kiệm hơn.

Nên phân nhóm theo những chiều phục vụ quyết định:

| Chiều phân tích | Câu hỏi |
| --- | --- |
| Môi trường | Production có bị giảm nhầm theo chính sách cho test không? |
| Service hoặc sampling service | Dịch vụ nào phát dữ liệu, dịch vụ nào quyết định lượng downstream? |
| Endpoint chuẩn hóa | Luồng nào thay đổi volume trên mỗi request? |
| Trạng thái cuối cùng | Request thất bại còn đủ bằng chứng không? |
| Phiên bản ứng dụng | Release mới có thay cấu trúc trace hoặc thuộc tính không? |
| Cơ chế ingestion | Volume dịch chuyển sang error, rule hoặc cơ chế khác hay không? |

Không phải metric usage nào cũng có mọi chiều. Với chiều không có sẵn, dùng các nguồn bổ sung thích hợp và ghi rõ giới hạn, thay vì tự thêm tag vào một query rồi cho rằng metric chứa dữ liệu đó.

Khi cần một số tổng có thể so sánh, có thể cố định trọng số theo cơ cấu baseline:

```text
Normalized volume = Σ (tỷ trọng request của nhóm ở baseline
                       × volume/request của nhóm ở giai đoạn cần đánh giá)
```

Đây là phép chuẩn hóa phân tích do nhóm tự thiết kế. Nó không thay dữ liệu gốc; hãy giữ cả kết quả thực tế và kết quả theo trọng số cố định để giải thích chênh lệch.

## 7. Đo chất lượng bằng câu hỏi điều tra cụ thể

Chất lượng dữ liệu APM không chỉ là số span. Dùng các chiều sau để đặt bài kiểm tra:

| Chiều chất lượng | Cách kiểm tra thực tế |
| --- | --- |
| Tính có mặt | Tìm được request hoặc span thuộc tình huống mục tiêu |
| Tính đầy đủ | Có các service/span cần thiết để giải thích giả thuyết |
| Tính liên kết | Quan hệ trace và liên kết log/trace hoạt động như thiết kế |
| Tính đúng của thuộc tính | `env`, `service`, `version`, endpoint và nhãn nghiệp vụ có giá trị đúng |
| Tính searchable | Query vào span cần tìm có kết quả trong nguồn dữ liệu phù hợp |
| Độ kịp thời | Dữ liệu xuất hiện đủ sớm cho nhịp điều tra yêu cầu |
| Độ đại diện | Có cả lỗi, chậm, luồng hiếm và mẫu nền theo mục tiêu |

Định nghĩa “đầy đủ” theo câu hỏi. Với điều tra retry, có thể cần lần gọi đầu, retry và kết quả cuối. Với một lỗi validation ở entry span, không nhất thiết phải có toàn bộ hoạt động nền không liên quan.

Đừng dùng “số span trung bình/trace giảm” làm bằng chứng duy nhất rằng trace bị thiếu. Cấu trúc ứng dụng hoặc cơ cấu endpoint có thể đã đổi. Đối chiếu các đường gọi kỳ vọng trong cùng một loại request.

## 8. Dùng tập ca kiểm soát để kiểm tra coverage

Tạo một danh sách tình huống đã biết, có thời điểm và định danh thử nghiệm không chứa dữ liệu nhạy cảm. Ví dụ:

| Ca | Kết quả hệ thống đã biết | Bằng chứng APM cần có |
| --- | --- | --- |
| Thành công thông thường | Checkout hoàn thành | Entry span và dependency chính theo mức coverage đã chọn |
| Lỗi cuối cùng | Payment thất bại, checkout báo lỗi | Kết quả cuối và span nguyên nhân |
| Retry phục hồi | Lần gọi đầu lỗi, lần sau thành công | Phân biệt lỗi dependency với request thành công |
| Chậm do dependency | Payment bị trì hoãn có kiểm soát | Span dependency và thời gian chờ liên quan |
| Luồng ít traffic | Đối soát hoặc thao tác quản trị được phép | Thuộc tính nhận diện và đường gọi chính |
| Bất đồng bộ | Tác vụ đi qua queue theo thiết kế | Liên kết hoặc trace context đúng với kiến trúc thực tế |

Tính coverage theo ca:

```text
Coverage kiểm thử = số ca tìm được bằng chứng yêu cầu
                   / số ca đã phát sinh và đã xác nhận hợp lệ
```

Mẫu số phải đến từ sổ ghi chạy thử, công cụ phát tải hoặc nguồn xác nhận độc lập. Nếu mẫu số chỉ gồm các trace đã tìm thấy trong Datadog, những ca mất dữ liệu sẽ biến mất khỏi phép đo và coverage có thể luôn trông đẹp.

Kết quả này chứng minh coverage trên bộ ca đã chọn. Nó không chứng minh toàn bộ production có cùng coverage. Kết hợp ca kiểm soát với quan sát traffic thực tế và phản hồi của người trực sự cố.

## 9. Đánh giá khả năng tìm span và mở ngữ cảnh trace riêng biệt

Một người có thể mở trace từ root span rồi nhìn thấy dependency, trong khi query trực tiếp thuộc tính chỉ có trên dependency không trả về kết quả trong tập indexed đang chọn. Vì vậy, mỗi ca quan trọng nên có hai thao tác:

1. Tìm span bằng query mà người vận hành sẽ dùng khi chưa biết trace ID.
2. Mở trace từ kết quả và xác nhận ngữ cảnh đủ để điều tra.

Không dùng một deep link đã biết sẵn để thay cho kiểm tra bước 1. Trong thực tế, người trực thường chỉ biết service, thời gian, endpoint, mã lỗi hoặc thuộc tính phân loại, chứ chưa biết trace ID.

Kiểm tra đúng chế độ tìm kiếm. Live Search trên dữ liệu mới ingest và tìm dữ liệu indexed có thể trả về tập khác nhau. Một ca tìm thấy ngay khi phát sinh chưa chứng minh nó còn tìm được trong cửa sổ lịch sử mà quy trình hỗ trợ yêu cầu. [Tài liệu Trace Explorer](https://docs.datadoghq.com/tracing/trace_explorer/).

Với log correlation, kiểm tra cả hai chiều cần dùng: từ trace đến log và từ log đến trace. Việc log mang trace ID không bảo đảm trace tương ứng đã được ingest và giữ theo chính sách hiện tại.

## 10. Tách dữ liệu điều tra khỏi mẫu số sức khỏe hệ thống

Khi retention ưu tiên lỗi và chậm, tập indexed được chủ ý làm giàu những trường hợp bất thường. Tỷ lệ lỗi tính trực tiếp trên tập này có thể tăng sau thay đổi dù tỷ lệ lỗi thực tế không đổi.

Ví dụ traffic thật có 1.000 lỗi trong 100.000 request. Nếu giữ toàn bộ lỗi và chỉ 10% request thành công theo một mô hình đơn giản, tập giữ gồm khoảng:

```text
Lỗi:             1.000
Thành công:      9.900
Tỷ lệ lỗi mẫu:   1.000 / 10.900 ≈ 9,17%
Tỷ lệ lỗi thật:  1.000 / 100.000 = 1%
```

Không báo hệ thống xấu đi chỉ từ mức 9,17% này. Hãy kiểm tra nguồn metrics phục vụ sức khỏe toàn traffic và nguồn span phục vụ điều tra là hai tập nào.

Datadog phân biệt trace metrics với custom metrics sinh từ span ingest. Custom metrics từ spans phụ thuộc dữ liệu được ingest, dù span đó có được retention index hay không. Nếu thay ingestion sampling, cần đánh giá các metric này cùng dashboard và monitor phụ thuộc chúng. [Tài liệu Generate Custom Metrics from Spans and Traces](https://docs.datadoghq.com/tracing/trace_pipeline/generate_metrics/).

Đối với một nguồn trace metrics, kiểm tra cách instrumentation/collector tạo thống kê trong kiến trúc đang dùng trước khi xem nó là mẫu số độc lập. Một bộ đếm lấy từ chính retained spans không thể dùng để chứng minh retained spans chưa mất dữ liệu.

## 11. Hiểu giới hạn của mẫu nhỏ và sự kiện hiếm

Một kiểm tra không tìm thấy lỗi hiếm có thể là hậu quả dự kiến của chọn mẫu, không phải filter không hoạt động. Trong mô hình lý tưởng có `n` sự kiện độc lập, cùng xác suất giữ `p`, xác suất không giữ sự kiện nào là:

```text
P(không giữ được sự kiện nào) = (1 - p)^n
```

Ví dụ chỉ có 5 sự kiện hiếm, mỗi sự kiện được giữ độc lập với xác suất 10%:

```text
P(không có mẫu) = 0,9^5 ≈ 59,05%
```

Như vậy, không nhìn thấy mẫu nào vẫn là khả năng rất lớn. Nếu mục tiêu yêu cầu luôn có bằng chứng cho nhóm lỗi này, tỷ lệ nền 10% chưa đáp ứng yêu cầu chỉ vì tổng volume toàn service rất lớn.

Công thức trên không áp dụng máy móc cho mọi cơ chế Datadog. Span cùng trace có thể chia sẻ quyết định chọn mẫu; tỷ lệ có thể thay đổi theo thời gian, cơ chế hoặc giới hạn; tập dữ liệu có thể đã được ưu tiên theo lỗi và độ trễ. Trước khi dùng trọng số để suy rộng, phải biết xác suất chọn thực tế của đối tượng và những đường giữ dữ liệu chồng lấn.

Khi chưa có các điều kiện đó, báo số quan sát cùng giới hạn sẽ đáng tin hơn một con số ước lượng có vẻ chính xác nhưng dựa trên xác suất không tồn tại trong cấu hình thật.

## 12. Đo hiệu quả sử dụng thay vì chỉ mức giảm chi tiêu giả định

Một bộ chỉ số hiệu quả có thể gồm:

| Chỉ số | Ý nghĩa | Giới hạn |
| --- | --- | --- |
| Bytes ingest/request | Mức sử dụng ở tầng ingest đã chuẩn hóa | Phụ thuộc cơ cấu và kích thước span |
| Span indexed/request | Mức sử dụng indexing đã chuẩn hóa | Không trực tiếp là số trace hữu ích |
| Tỷ lệ ca điều tra đủ bằng chứng | Khả năng phục vụ câu hỏi đã xác định | Phụ thuộc độ đại diện của bộ ca |
| Thời gian tìm bằng chứng đầu tiên | Công sức truy vấn và nhận diện trace | Cần cùng quy trình và mức kinh nghiệm |
| Tỷ lệ phải tái hiện để bổ sung dữ liệu | Khoảng trống quan sát trong điều tra | Có thể bị ảnh hưởng bởi loại sự cố |
| Mức sử dụng theo service/luồng | Phát hiện nơi tăng volume ngoài dự kiến | Cần attribution và mẫu số nhất quán |

Không gọi mọi span được index là span hữu ích. Một span hữu ích phải giúp trả lời một câu hỏi vận hành cụ thể, chẳng hạn xác định retry ở dependency nào hay phiên bản nào xuất hiện lỗi.

Các metric `estimated_usage` phù hợp để theo dõi xu hướng và phát hiện mức tăng. Khi cần xác nhận chi phí thực tế, đối chiếu báo cáo sử dụng và điều khoản gói đang áp dụng. Không lấy phần trăm giảm span nhân thẳng với tổng hóa đơn, vì hóa đơn có thể gồm phần dùng kèm, cam kết, các chiều sản phẩm khác và cách tính riêng.

Có thể báo: “Mức sử dụng indexing trên mỗi request giảm 50% trong phạm vi đo, bộ ca bắt buộc đạt yêu cầu; tác động hóa đơn cần đối chiếu kỳ sử dụng.” Cách nói này gắn kết luận với đúng bằng chứng.

## 13. Thiết kế dashboard theo quyết định cần đưa ra

Một dashboard đánh giá thay đổi nên có bốn vùng dễ đọc:

### Volume và bối cảnh traffic

Hiển thị request, bytes ingest, span ingest, span indexed, cùng chỉ số trên mỗi request. Đặt annotation cho thời điểm thay đổi, deployment và cửa sổ chạy thử. Cho phép lọc tối thiểu theo môi trường và service.

### Phân rã nguyên nhân volume

Hiển thị service đóng góp nhiều volume, cơ chế ingestion và các nhóm cần theo dõi. Xem cả service phát span lẫn service quyết định sampling khi phù hợp với câu hỏi. Không chỉ nhìn tổng toàn tổ chức.

### Chất lượng và coverage

Hiển thị kết quả các ca bắt buộc, số ca thiếu thuộc tính, thiếu quan hệ trace hoặc không tìm được trong indexed dataset. Tách “không có lỗi xảy ra” khỏi “có lỗi xảy ra nhưng không có bằng chứng”.

### Hiệu quả điều tra và hành động

Hiển thị tình trạng đạt/chưa đạt các tiêu chí, chủ sở hữu theo dõi và mốc xem xét tiếp theo. Liên kết tới query điều tra đã lưu và bản ghi thay đổi trong quy trình hiện có.

Một ví dụ về tiêu chí đánh giá có thể là:

```text
Volume:
  bytes ingest/request giảm ít nhất 25% trong nhóm endpoint tương đương
  không có service quan trọng tăng vượt mức cần giải thích

Chất lượng:
  các ca bắt buộc đạt đầy đủ bằng chứng yêu cầu
  không mất thuộc tính phục vụ truy vấn điều tra chính

Vận hành:
  không tăng số ca không thể điều tra do thiếu dữ liệu
  có người chịu trách nhiệm xác nhận sau một chu kỳ traffic đầy đủ
```

Đây là tiêu chí minh họa. Nhóm phải chọn ngưỡng dựa trên rủi ro, ngân sách và yêu cầu điều tra của hệ thống mình.

## 14. Triển khai thay đổi theo từng bước đo được

### Trước thay đổi

Ghi cấu hình cũ, giả thuyết, đối tượng áp dụng, baseline và điều kiện khôi phục. Liệt kê các dashboard, monitor và metric sinh từ spans có thể chịu ảnh hưởng. Kiểm tra có đủ dữ liệu đo độc lập để đánh giá sau thay đổi.

### Khi áp dụng

Ưu tiên một phạm vi có thể giải thích, chẳng hạn một service hoặc một nhóm endpoint. Tránh đổi đồng thời ingestion sampling, instrumentation và toàn bộ retention nếu mục tiêu là xác định tác động riêng của từng yếu tố.

Ghi thời điểm cấu hình thực sự có hiệu lực, không chỉ thời điểm nhấn lưu. Với cấu hình từ xa hoặc triển khai dần, các instance có thể nhận thay đổi ở thời điểm khác nhau. Bản cấu hình mong muốn và hành vi quan sát cần được đối chiếu.

### Ngay sau thay đổi

Xác nhận dữ liệu mới còn đến, tag nhận diện đúng và không có dấu hiệu drop ngoài ý định. Ingestion Controls cung cấp góc nhìn về lượng ingest và các nguyên nhân sampling/drop; những giới hạn tài nguyên hoặc rate limiter có thể làm hành vi khác với tỷ lệ cấu hình danh nghĩa. [Tài liệu Ingestion Controls](https://docs.datadoghq.com/tracing/trace_pipeline/ingestion_controls/).

### Sau cửa sổ quan sát

So sánh các cửa sổ đã nhận đủ dữ liệu, loại phần chuyển tiếp nếu cần và ghi rõ cách loại. Kiểm tra quality trước khi tuyên bố volume giảm là thành công. Tiếp tục quan sát qua ít nhất những chu kỳ nghiệp vụ quan trọng đã được đặt trong kế hoạch.

### Khi cần khôi phục

Khôi phục hoặc điều chỉnh phạm vi nếu ca bắt buộc mất bằng chứng, phụ thuộc đo lường quan trọng hỏng hoặc volume lệch ngoài dự kiến không giải thích được. Khôi phục cấu hình giúp dữ liệu mới về sau; không mặc định khôi phục được span đã không ingest hay không giữ trong giai đoạn trước.

## 15. Ví dụ báo cáo có kết luận và giới hạn rõ ràng

Giả sử đổi chính sách cho checkout, sau khi đã so sánh cùng nhóm endpoint và cửa sổ tương đương, nhóm có:

| Kết quả | Quan sát |
| --- | --- |
| Bytes ingest/request | Giảm 37,5% |
| Span indexed/request | Giảm 50% |
| Ca bắt buộc | 12/12 ca đủ bằng chứng |
| Ca phụ trợ | 18/20 ca đủ bằng chứng |
| Hai ca thiếu | Span provider thiếu thuộc tính nhận diện ở nhánh retry |
| Thời gian tìm trace lỗi | Không tăng đáng kể trong bài diễn tập đã kiểm soát |

Báo cáo nên giải thích:

- Phạm vi đo là checkout production và các endpoint đã chọn, không phải toàn tổ chức.
- 12 ca bắt buộc đã đạt, nhưng 2 ca phụ trợ còn khoảng trống instrumentation.
- Kết quả thời gian điều tra mới đến từ diễn tập, cần kiểm chứng tiếp qua vận hành thực tế.
- Mức sử dụng đã giảm theo chỉ số chuẩn hóa; chi phí được xác nhận riêng theo báo cáo sử dụng.

Quyết định hợp lý có thể là tiếp tục cấu hình trong phạm vi hiện tại, sửa thuộc tính nhánh retry và kiểm tra lại trước khi mở rộng. Không cần gọi toàn bộ thay đổi thất bại chỉ vì còn ca phụ trợ chưa đạt, nhưng cũng không che phần chưa đạt trong một tỷ lệ trung bình chung.

## 16. Các sai lầm thường gặp khi kết luận

| Kết luận vội | Điều còn thiếu |
| --- | --- |
| Volume giảm nên sampling hiệu quả | Traffic, cơ cấu endpoint và quality chưa được đối chiếu |
| Trace Explorer ít kết quả nên ứng dụng ít lỗi hơn | Nguồn indexed đã thay đổi chính sách chọn mẫu |
| Giữ lỗi 100% ở retention nên mọi lỗi đều có dữ liệu | Lỗi phải được ingest trước, filter còn phải có quyền xử lý |
| Có flame graph nên mọi span trong đó đều searchable | Kiểm tra trực tiếp query trên span mục tiêu |
| Chỉ sửa retention nên không cần xem dashboard khác | Các truy vấn dựa retained data vẫn có thể thay đổi |
| Metric sinh từ spans không đổi định nghĩa nên an toàn | Ingestion sampling có thể đổi tập span đầu vào |
| Một giờ không có ca mất dữ liệu là đủ | Luồng hiếm và chu kỳ nghiệp vụ chưa được quan sát |
| Lấy lượng indexed chia lượng ingest là xác suất giữ trace | Đơn vị, phạm vi và cơ chế giữ có thể khác nhau |
| Giảm 40% span đồng nghĩa giảm 40% hóa đơn | Chưa đối chiếu chiều tính phí và điều khoản áp dụng |
| Rollback là lấy lại được lịch sử đã mất | Rollback chủ yếu tác động tới dữ liệu mới |

## 17. Bài thực hành

Chọn một service thử nghiệm có ít nhất hai endpoint với cấu trúc trace khác nhau. Thiết kế một thay đổi nhỏ ở ingestion hoặc retention, chỉ rõ tầng muốn tác động.

Thực hiện:

1. Viết giả thuyết, tiêu chí volume và các ca chất lượng bắt buộc.
2. Chọn nguồn request độc lập với retained spans để làm mẫu số.
3. Thu baseline gồm volume, cơ cấu traffic và bằng chứng các ca kiểm soát.
4. Ghi cấu hình cùng thời điểm hiệu lực, rồi áp dụng trong phạm vi thử.
5. Tạo lại các ca thành công, lỗi cuối cùng, retry và chậm.
6. Kiểm tra cả truy vấn tìm span lẫn ngữ cảnh khi mở trace.
7. So sánh volume tuyệt đối, volume/request và các nhóm endpoint riêng.
8. Giải thích phần thay đổi do traffic, cơ cấu request và chính sách dữ liệu.
9. Kiểm tra dashboard/monitor phụ thuộc và ghi những giới hạn của kết quả.
10. Đưa ra quyết định giữ, điều chỉnh hoặc khôi phục cấu hình, kèm bằng chứng.

Đầu ra của bài thực hành là một bản đánh giá đủ để người chưa tham gia thay đổi hiểu: đã giảm dữ liệu ở đâu, còn giữ được bằng chứng gì, những gì chưa được chứng minh và vì sao quyết định vận hành tiếp theo là hợp lý.