# Điều chỉnh APM ingestion và retention có đo chất lượng

Giảm lượng traces chỉ có giá trị khi đội vẫn tìm được bằng chứng cần thiết để vận hành. Một cấu hình làm volume giảm mạnh nhưng khiến lỗi thanh toán hiếm không còn truy ra được là thay đổi cần xem lại.

Vì vậy, tối ưu APM cần đo hai nhóm kết quả cùng lúc:

- **Usage:** dữ liệu được ingest và spans được index thay đổi thế nào.
- **Chất lượng quan sát:** còn phát hiện, tìm lại và giải thích được những tình huống quan trọng hay không.

Bài học dùng hệ thống giả gồm gateway, checkout, payment và database. Các tên, số liệu, tỷ lệ và mục tiêu là dữ liệu học tập; không phải cấu hình khuyến nghị áp dụng đồng loạt cho production.

## 1. Hai giai đoạn cần điều chỉnh riêng

Datadog tách ingestion khỏi retention. Ingestion controls quyết định dữ liệu được gửi tới Datadog; retention filters hoạt động sau ingestion để quyết định phần được index. [Trace Pipeline](https://docs.datadoghq.com/tracing/trace_pipeline/).

```text
Request thật
→ instrumentation tạo spans
→ quyết định ingestion và vận chuyển
→ Datadog nhận spans
→ retention/indexing
→ tìm kiếm và điều tra trên dataset phù hợp
```

| Giai đoạn | Câu hỏi | Một giới hạn quan trọng |
| --- | --- | --- |
| Ingestion | Dữ liệu nào đến Datadog? | Retention không lấy lại dữ liệu chưa đến |
| Retention | Phần nào được index để tìm lại? | Không tự làm ingestion giảm |
| Query | Đang tìm trong dataset nào? | Kết quả có phạm vi và lựa chọn mẫu |
| Điều tra | Bằng chứng có đủ trả lời câu hỏi? | Có trace không đồng nghĩa trace đầy đủ |

Đổi retention rate từ một mức cao xuống thấp không phải cách giảm cùng tỷ lệ bytes đã ingest.

Tăng retention lên 100% cho một nhóm cũng không bảo đảm giữ mọi request thật nếu nhóm đó đã bị sampling trước ingestion.

## 2. Dùng đúng đơn vị chi phí

APM usage có các metric riêng cho ingested bytes, spans, traces và indexed spans. Tài liệu xác định ingestion được đo theo volume; indexed usage theo spans. [APM Usage Metrics](https://docs.datadoghq.com/tracing/trace_pipeline/metrics/).

Bảng theo dõi:

| Quantity | Dùng để hiểu |
| --- | --- |
| Ingested bytes/GB | Volume được gửi và nhận |
| Ingested spans | Số spans đến, giúp phân tích cấu trúc |
| Ingested traces | Chỉ số theo định nghĩa và cơ chế của nguồn |
| Indexed spans | Lượng được index theo các filters liên quan |
| APM resource usage | Hosts/tasks/serverless hoặc model của tài khoản |
| Billable usage | Đối chiếu kỳ, plan và các allowances |

Không gọi mọi quantity là “số traces”. Một request có thể tạo nhiều spans; cùng số spans có thể mang lượng bytes khác nhau.

Giảm ingestion/indexing không tự làm host-based quantity giảm. Cũng không lấy giảm một estimated meter làm mức giảm tổng phí chắc chắn.

Trong báo cáo, ghi:

```text
Organization/site:
Billing model:
Dimension:
Quantity và unit:
Window:
Nguồn estimated/billable:
Mốc dữ liệu hoàn chỉnh:
```

Không cần thay plan hoặc mua thêm quota để bắt đầu đo chất lượng của một proposal.

## 3. Bắt đầu bằng nhu cầu điều tra cụ thể

Với checkout, các câu hỏi cần giữ có thể là:

```text
Một payment thất bại đi qua những service nào?
Độ trễ nằm ở checkout, payment hay database?
Phiên bản mới có lỗi khác phiên bản cũ không?
Một lần xử lý hiếm có tìm lại được khi khách hàng báo muộn không?
Trace có liên hệ với log hoặc RUM session phù hợp không?
```

Từ đó chọn các kịch bản:

| Kịch bản | Bằng chứng cần |
| --- | --- |
| Lưu lượng thành công phổ biến | Mẫu đại diện và số liệu tổng hợp |
| Timeout payment | Trace đủ các chặng cần để định vị |
| Refund hiếm | Có ví dụ trong khoảng điều tra |
| Canary có lỗi | Phân biệt version/environment |
| Luồng queue/worker | Context propagation qua bất đồng bộ |
| Báo lỗi sau thời gian Live | Có dữ liệu trong đường indexed phù hợp |

Không chỉ đặt mục tiêu “giữ lỗi”. Cần định nghĩa lỗi nào, ở chặng nào và người trực cần thấy gì để hành động.

Nếu không có câu hỏi sử dụng, một tỷ lệ giữ lại như 10% chưa có cơ sở để gọi là đủ.

## 4. Lập baseline trước khi sửa

Baseline có cả volume, cấu hình và workload.

```text
Khoảng thời gian:
Traffic và các nhóm endpoints:
Service/env/version:
Ingested volume:
Indexed spans:
Sampling mechanisms hiện hành:
Retention filters và thứ tự:
Tình trạng SDK/Agent/collector:
Các kịch bản chất lượng:
Owner và nguồn xác nhận:
```

Không chọn một giờ thấp tải rồi so với giờ cao điểm sau thay đổi. Nếu không có hai cửa sổ tương đồng, ghi sự khác nhau và dùng thêm các chỉ số chuẩn hóa để diễn giải.

Ví dụ:

| Trước | Sau | Cần hiểu |
| --- | --- | --- |
| 1 triệu requests | 600 nghìn requests | Volume giảm có thể do traffic |
| Một version | Canary và version cũ | Thành phần workload thay đổi |
| Ít downstream calls | Nhiều retries | Số spans/request có thể tăng |
| Agent khỏe | Queue/drop bất thường | Chất lượng vận chuyển thay đổi |

Giữ timestamp của deploy và thay cấu hình. Những mốc này giúp phân biệt tác động sampling với thay đổi ứng dụng.

Baseline thiếu dữ liệu về lỗi hiếm không đủ để kết luận lỗi hiếm sẽ tiếp tục được quan sát sau khi giảm mẫu.

## 5. Tìm service quyết định sampling

Usage metric có chiều `sampling_service`, chỉ service đưa ra quyết định sampling, khác service phát ra từng span. Một trace bắt đầu ở gateway có thể đưa bytes của nhiều downstream services vào cùng quyết định. [Sampling Service](https://docs.datadoghq.com/tracing/trace_pipeline/metrics/#what-is-the-sampling-service).

```text
gateway
└── checkout
    ├── payment
    └── database
```

Nếu gateway quyết định giữ trace và context được truyền đúng, dữ liệu downstream có thể theo quyết định đó.

Vì vậy:

| Câu hỏi | Chiều cần xem |
| --- | --- |
| Service nào phát ra nhiều dữ liệu? | service |
| Điểm nào quyết định giữ nhiều đường đi? | sampling_service |
| Cơ chế nào giữ? | ingestion_reason |
| Môi trường nào đóng góp? | env |

Không sửa sampling của database chỉ vì database phát nhiều spans nếu quyết định ở gateway mới là yếu tố chi phối trace đó.

Cũng không nhân các tỷ lệ cấu hình của mọi service trong sơ đồ để tuyên bố tỷ lệ cuối cùng. Cần biết cơ chế hiệu lực và propagation thực tế.

## 6. Kiểm tra nhiều cơ chế ingestion

Ingestion có thể đến từ sampling của Datadog SDK/Agent, OpenTelemetry hoặc sản phẩm khác. Ingestion Control cung cấp thông tin nguồn và cấu hình theo service. [Ingestion Controls](https://docs.datadoghq.com/tracing/trace_pipeline/ingestion_controls/).

Những lớp cần kiểm kê:

| Lớp | Câu hỏi |
| --- | --- |
| SDK local | Có rules, manual decisions hoặc rate limit không? |
| Remote configuration | Có cấu hình ghi đè hoặc target đang áp dụng không? |
| Agent | Sampling, tài nguyên và vận chuyển có phù hợp không? |
| OTel SDK/collector | Sampling đặt trước hay sau bước tạo metrics? |
| RUM/Synthetics/security | Có đường giữ trace liên quan không? |
| Retention | Bộ filters nào index dữ liệu đã đến? |

Không xem một file environment variables là toàn bộ cấu hình hiệu lực.

Với Remote Configuration, đối chiếu SDK, Agent, quyền và khả năng hỗ trợ của site. Nếu một phần instances chưa nhận cấu hình, kết quả chưa phải thử nghiệm đồng nhất.

Một proposal cần nêu đúng lớp thay đổi:

```text
Đổi local SDK rule
hoặc
Đổi remote sampling rule
hoặc
Đổi retention filter

Không ghi chung: giảm APM xuống 10%.
```

## 7. Head-based sampling và lỗi hiếm

Datadog mô tả head-based sampling là quyết định ở đầu trace, được truyền qua request context để các service theo cùng quyết định. [Ingestion Mechanisms](https://docs.datadoghq.com/tracing/trace_pipeline/ingestion_mechanisms/#head-based-sampling).

Vì quyết định ở đầu, không nên mặc định nó biết trước kết quả cuối cùng của request.

Một route hiếm có thể chỉ xuất hiện vài lần trong cửa sổ điều tra. Nếu giảm đều mọi route, khả năng không có ví dụ của route đó có thể cao.

Mô hình toán học minh họa, giả định mỗi request được giữ độc lập với xác suất cố định `p`:

```text
P(không có mẫu nào trong n request) = (1 - p)^n
```

Với ba requests hiếm và `p = 0,1`:

```text
P(không có mẫu) = 0,9^3 = 0,729
P(có ít nhất một mẫu) = 0,271
```

Đây là mô hình giải thích rủi ro lấy mẫu, không phải công thức mô phỏng mọi sampler Datadog. Rules, giới hạn, adaptive sampling và cơ chế khác làm xác suất thực tế phức tạp hơn.

Nó cho thấy “10% toàn hệ thống” không tự là đủ cho route chỉ có ba lần trong khoảng quan sát.

## 8. Đừng giả định sampler khác sẽ cứu mọi trace lỗi

Datadog có các cơ chế bổ sung cho error/rare traces, nhưng hành vi phụ thuộc rules, versions và cấu hình. Các trường hợp local trace hoặc single-span sampling cũng không bảo đảm có toàn bộ distributed trace. [Error, Rare and Single-Span Mechanisms](https://docs.datadoghq.com/tracing/trace_pipeline/ingestion_mechanisms/).

Vì vậy, không dùng câu:

```text
Cứ giảm head sampling; mọi errors vẫn tự được giữ.
```

Thay bằng kiểm chứng:

```text
Những lỗi nào thật sự đến?
Đến qua ingestion_reason nào?
Có đủ các chặng cần thiết không?
Có còn tìm lại sau cửa sổ Live không?
Rate limits có tác động lúc burst không?
```

Nếu yêu cầu là điều tra một payment timeout xuyên nhiều service, một error span đơn lẻ có thể chưa đủ.

Khi dùng một cơ chế giữ thêm spans, xem đó là lựa chọn có mục tiêu. Đừng báo “complete trace coverage” nếu chỉ kiểm tra số error spans tăng.

## 9. Sampling rate không phải budget cap tuyệt đối

Một tỷ lệ giữ cho route còn chịu ảnh hưởng:

- Lưu lượng route.
- Số spans và bytes của mỗi request.
- Tài nguyên hoặc rate limit.
- Các cơ chế giữ bổ sung.
- Quyết định từ upstream.
- Cấu hình được áp dụng trên từng instance.

Ví dụ giả định:

```text
Trace nhỏ:
5 spans với ít attributes.

Trace lớn:
80 spans, retries và nhiều attributes.
```

Cùng tỷ lệ trace được giữ có thể tạo volume khác nhau rất lớn.

Không hứa “giảm từ 50% xuống 25% chắc chắn giảm một nửa GB” nếu workload và các cơ chế khác chưa được giữ ổn định.

Đo cả bytes lẫn số spans để hiểu biến động. Nếu bytes/span tăng vì thêm payload lớn, sampling không phải câu hỏi duy nhất; xem nội dung instrumentation và dữ liệu được phép thu thập.

Giữ mục tiêu cost và mục tiêu chất lượng riêng để không che một vấn đề instrumentation bằng cách giảm mẫu quá mức.

## 10. Ví dụ proposal theo resource

Resource-based sampling cho phép điều chỉnh theo service/resource khi môi trường hỗ trợ, gồm các điều kiện SDK, Agent, Remote Configuration và quyền. [Resource-Based Sampling](https://docs.datadoghq.com/tracing/guide/resource_based_sampling/).

Một policy thiết kế, chưa phải cấu hình runtime:

| Nhóm | Đề xuất minh họa | Mục tiêu kiểm chứng |
| --- | --- | --- |
| Route thành công có tải lớn | Giảm mẫu có kiểm soát | Còn mẫu đại diện |
| Refund hiếm | Giữ ưu tiên cao hơn | Không mất đường đi quan trọng |
| Canary | Giữ đủ theo version | Có bằng chứng phân biệt deploy |
| Health endpoint | Đánh giá giá trị thực tế | Không làm mất phát hiện cần thiết |

Nếu dùng Java Datadog SDK phù hợp, một rule mẫu độc lập cho route học tập có thể được biểu diễn:

```json
[
  {
    "service": "checkout",
    "resource": "POST /refund",
    "sample_rate": 1.0
  }
]
```

Đây là minh họa một rule, không phải khuyến nghị thay toàn bộ rules hiện có. Java dùng cấu hình sampling rules theo schema của SDK; resource/service phải khớp giá trị thật. [SDK Sampling Rules](https://docs.datadoghq.com/tracing/trace_pipeline/ingestion_mechanisms/#in-sdks-user-defined-rules).

Trước khi áp dụng:

1. Xác nhận route là giá trị resource đã chuẩn hóa.
2. Xem rules khác và nguồn cấu hình hiệu lực.
3. Kiểm tra constraints/rate limits.
4. Đọc tác động tới upstream/downstream.
5. Chuẩn bị các requests giả và tiêu chí chất lượng.
6. Thử trong phạm vi đã chọn.

`sample_rate: 1.0` trong một proposal không phải bằng chứng tất cả requests thật đã đến Datadog.

## 11. Adaptive sampling vẫn cần đo chất lượng

Datadog adaptive sampling điều chỉnh sampling rates theo target ingestion và có yêu cầu về Agent, SDK, Remote Configuration cùng khả năng hỗ trợ. [Adaptive Sampling](https://docs.datadoghq.com/tracing/trace_pipeline/adaptive_sampling/).

Có thể cân nhắc khi cần quản lý nhiều services mà vẫn duy trì mức quan sát phù hợp. Tuy nhiên, target là một phần của cấu hình, không thay thế kiểm chứng kịch bản.

Phiếu cần ghi:

```text
Strategy và target:
Services/env được onboard:
Phần instances tương thích:
Dữ liệu ngoài phạm vi target:
Baseline:
Coverage của các kịch bản:
Giới hạn và owner:
```

Không coi target của một nhóm services là cap cho mọi APM data trong organization. Các services chưa onboard hoặc nguồn ingestion khác cần được theo dõi riêng.

Khi thêm service vào target cố định, xem lại phân bổ và kết quả ở services cũ. Không để phần traffic quan trọng bị giảm khả năng điều tra mà chỉ biết tổng gần mục tiêu.

Chọn công cụ tự động không có nghĩa bỏ bảng chất lượng.

## 12. Retention giữ dữ liệu đã ingest, không giữ mọi request thật

Retention filters chọn spans đã đến Datadog. Datadog có Intelligent Retention, default filters và custom filters; các tập này phục vụ các cách giữ dữ liệu khác nhau. [Trace Retention](https://docs.datadoghq.com/tracing/trace_pipeline/trace_retention/).

Một retention rate 100% cho một nhóm nghĩa là lựa chọn theo dataset/filter ở giai đoạn này; nó không tạo lại phần đã bị loại trước ingestion.

Ví dụ logic:

```text
100 requests thật
→ 20 trace được ingest theo một cơ chế giả định
→ retention giữ toàn bộ nhóm đã đến
```

Không thể từ đó kết luận đã lưu đủ 100 requests.

Đối với người nhận điều tra muộn, cần xác định dữ liệu có trong dataset indexed thích hợp và thời hạn tương ứng. Không chỉ kiểm tra Live ngay sau khi sinh request.

Không dùng retention để hứa giữ một request chưa đến backend.

## 13. Span-level và trace-level phục vụ nhu cầu khác nhau

API retention filter có `rate` cho spans và `trace_rate` cho traces chứa spans phù hợp. [Create Retention Filter](https://docs.datadoghq.com/api/latest/apm-retention-filters/create-a-retention-filter/).

| Nhu cầu | Điều cần xem |
| --- | --- |
| Tìm span payment lỗi | Query cùng span retention phù hợp |
| Tìm toàn đường đi chứa payment lỗi | Trace-level indexing và trace đầy đủ đã ingest |
| Query quan hệ nhiều spans | Dataset hỗ trợ Trace Queries |
| Đếm một nhóm lỗi | Population và sampling của dataset |

Trace Queries dùng các traces được index qua Intelligent Retention hoặc trace-level retention filters. [Trace Queries Data Sources](https://docs.datadoghq.com/tracing/trace_explorer/trace_queries/#how-trace-queries-source-data).

Giữ một span có giá trị không có nghĩa mọi spans của distributed trace đều đã được index hoặc đã đến hệ thống.

Trace-level retention có thể tăng lượng indexed spans vì giữ cả spans khác trong traces được chọn. Đo tác động bằng volume thực tế, không chỉ số spans match query.

Nếu trace đã thiếu chặng do instrumentation hoặc propagation, tăng trace_rate không tự bổ sung chặng chưa được gửi.


## 14. Thứ tự retention filters là một phần của cấu hình

Tài liệu retention nêu span đã match filter sớm được xử lý giữ/bỏ tại đó; filter custom thấp hơn không bắt lại span đã được xử lý. Không cộng các retention rates của các filters như những cơ hội độc lập. [Retention Filter Order](https://docs.datadoghq.com/tracing/trace_pipeline/trace_retention/#retention-filters).

Ví dụ logic:

```text
Filter A:
Một phạm vi checkout rất rộng, retention thấp.

Filter B:
Lỗi payment cần ưu tiên, đặt thấp hơn.
```

Nếu B trùng phần đã được A xử lý, câu “B giữ 100% nên chắc chắn cứu toàn bộ errors” có thể sai.

Trước thay đổi, ghi:

| Field | Nội dung |
| --- | --- |
| ID/name | Đúng filter |
| Query | Dataset match |
| Enabled | Trạng thái hiện tại |
| Span rate | Tỷ lệ ở giai đoạn span |
| Trace rate | Nếu cấu hình |
| Order | Vị trí thực thi |
| Owner | Nhu cầu và người duy trì |

Datadog có API riêng để đổi execution order; vì vậy thứ tự cần được xem và đọc lại như các fields khác. [Re-order Retention Filters](https://docs.datadoghq.com/api/latest/apm-retention-filters/re-order-retention-filters/).

Không chỉ chụp tên filters. Một lần hoàn tác thiếu order có thể chưa phục hồi hành vi ban đầu.

## 15. Thiết kế retention theo giá trị điều tra

Một bảng nhu cầu:

| Nhóm dữ liệu | Lý do giữ | Cần kiểm chứng |
| --- | --- | --- |
| Lỗi nghiệp vụ quan trọng | Điều tra khi người dùng báo muộn | Có trace/span phù hợp sau Live |
| High latency | Phân tích dependency hoặc retries | Có đủ các chặng |
| Route hiếm | Khả năng tìm ví dụ | Không bị che bởi nhóm phổ biến |
| Canary | Phân biệt phiên bản | Đúng version/env |
| Thành công phổ biến | So sánh với lỗi | Có nhóm đối chứng |
| Dữ liệu tổng hợp | Theo dõi sức khỏe | Dataset có phù hợp thống kê không |

Đừng giữ chỉ errors rồi dùng dataset đó làm tỷ lệ lỗi toàn traffic. Nếu mọi requests lỗi được giữ ưu tiên còn success chỉ giữ một phần, tỷ lệ trong indexed spans có selection bias.

Một proposal JSON cho filter học tập:

```json
{
  "data": {
    "type": "apm_retention_filter",
    "attributes": {
      "name": "learning-checkout-errors",
      "enabled": false,
      "filter": {
        "query": "env:learning service:checkout status:error"
      },
      "filter_type": "spans-sampling-processor",
      "rate": 1.0,
      "trace_rate": 1.0
    }
  }
}
```

Đây là definition minh họa đang disabled, không phải policy sẵn sàng cho production. API create định nghĩa rate, trace_rate, query, enabled và quyền ghi tương ứng. [Retention Filter Schema](https://docs.datadoghq.com/api/latest/apm-retention-filters/create-a-retention-filter/).

Nếu bật filter, phải xem scope, thứ tự, lượng match và lượng spans của toàn traces có thể được index. Không lấy một payload có `rate: 1.0` làm cam kết end-to-end coverage.

Đối với route hiếm không có error span được đánh dấu đúng, chỉ một query `status:error` có thể không phục vụ nhu cầu. Đầu tiên xác minh attributes thực tế.

## 16. Intelligent Retention không thay thế mọi filter theo nghiệp vụ

Intelligent Retention giữ mẫu theo cơ chế diversity/flat sampling; phần spans giữ bởi Intelligent Retention không được tính vào indexed span usage theo tài liệu hiện hành. [Intelligent Retention](https://docs.datadoghq.com/tracing/trace_pipeline/trace_retention/#datadog-intelligent-retention-filter).

Điều này giúp có ví dụ để điều tra, nhưng không nên suy rằng mọi nhóm nghiệp vụ hiếm đều có đủ mẫu trong mọi cửa sổ.

Cần kiểm tra nhu cầu cụ thể:

```text
Một loại timeout đặc biệt:
Có mẫu không?

Một version chỉ tồn tại ngắn:
Có ví dụ đủ so sánh không?

Một nhóm nghiệp vụ không có tag rõ:
Có tìm được không?

Một trace cần nhiều chặng:
Có dataset phù hợp không?
```

Không xóa tất cả custom filters chỉ vì nhìn thấy vài traces nhờ Intelligent Retention.

Ngược lại, không tạo filter giữ toàn bộ dữ liệu nếu nhu cầu chỉ cần một số nhóm được chọn. Bắt đầu từ những câu hỏi chưa được đáp ứng và lượng match thực tế.

Giữ filter có owner và lý do để lần review sau hiểu tại sao nó tồn tại.

## 17. Đặt một bộ đo chất lượng trước khi thử

Một bảng scorecard có thể gồm:

| Chỉ số | Định nghĩa minh họa | Dữ liệu cần |
| --- | --- | --- |
| Coverage kịch bản | Kịch bản cần thiết có bằng chứng dùng được / kịch bản đã thử | Danh sách thử đã biết |
| Error example coverage | Nhóm lỗi có ví dụ / nhóm lỗi đã tạo hoặc biết xảy ra | Nguồn kiểm chứng độc lập |
| Path completeness | Trace kiểm tra có đủ chặng yêu cầu / trace kiểm tra | Expected topology |
| Delayed search success | Ca tìm lại thành công / ca cần tìm sau Live | IDs/time và dataset |
| Correlation success | Ca chuyển từ log/RUM sang trace hữu ích / ca đã thử | Links/context đã biết |
| Investigation task time | Thời gian hoàn thành cùng tác vụ | Kịch bản và người thử |
| Sample sufficiency | Số ví dụ dùng được theo các nhóm | Service/resource/version |

Đây là bộ đo do đội thiết kế cho nhu cầu của mình, không phải dashboard chất lượng có sẵn áp cho mọi tổ chức.

Đặt mẫu số rõ. Nếu chỉ đếm “errors tìm thấy” mà không biết errors đã xảy ra, không thể biết mất bao nhiêu.

Các ngưỡng chấp nhận cần do đội chọn. Ví dụ “mọi kịch bản hoàn tiền học tập phải có trace đủ payment và database” là một mục tiêu cho bài thử, không phải bảo đảm hệ thống sampling luôn giữ mọi lỗi ngoài thực tế.

Không gộp mọi chỉ số thành một điểm trung bình làm che mất một kịch bản quan trọng đã thất bại.

## 18. Dùng bộ kịch bản giả có nguồn kiểm chứng

Một bộ thử nhỏ:

```text
T1 — Thành công:
gateway → checkout → payment → database.

T2 — Payment timeout:
Độ trễ được tạo có kiểm soát trong môi trường học tập.

T3 — Refund hiếm:
Ít requests, có định danh thử nghiệm không nhạy cảm.

T4 — Canary:
Cùng route nhưng hai versions.

T5 — Queue:
Producer → queue → worker, có context cần kiểm tra.
```

Với mỗi ca, ghi thời điểm, route, expected path và kết quả thật từ nguồn kiểm chứng được phép.

Không dùng lỗi production mới để làm mẫu thử nếu đã có thể tạo dữ liệu học tập an toàn phù hợp công việc. Bài này không yêu cầu gây sự cố ở hệ thống thật.

Một phiếu kiểm tra:

```text
Case ID:
Request/trace ID nếu được ghi nhận:
Expected services/spans:
Expected result:
Timestamp/window:
Found in Live:
Found in indexed dataset:
Path completeness:
Correlation:
Investigation outcome:
```

Một request không có trace có thể do sampling, instrumentation, propagation hoặc vận chuyển. Ghi dữ liệu để phân biệt thay vì gán mọi trường hợp cho một tỷ lệ sampling.

Với luồng bất đồng bộ, không đánh giá trace đầy đủ bằng việc nó có ít nhất một worker span. Cần đối chiếu quan hệ và context mong đợi.

## 19. Tính completeness theo topology cần thiết

Không phải trace nhiều spans nhất là trace chất lượng nhất. Cần đủ chặng và attributes cho câu hỏi.

Ví dụ:

| Chặng cần | Vì sao |
| --- | --- |
| Gateway/root | Biết đầu vào và request scope |
| Checkout | Biết xử lý ứng dụng |
| Payment call | Xác định dependency |
| Database operation | Đối chiếu độ trễ hoặc lỗi DB |
| Queue/worker nếu có | Nối phần xử lý bất đồng bộ |

Định nghĩa:

```text
Một trace dùng được cho T2:
Có checkout và payment call,
thời gian/quan hệ hợp lý,
có kết quả lỗi đủ diễn giải,
không cần mọi internal method span.
```

Kiểm tra:

- Trace/parent IDs có nhất quán không?
- Service/env/version có đúng không?
- Có khoảng trống ở ranh giới cần điều tra không?
- Span errors có mô tả đúng sự kiện kiểm chứng không?
- Các durations có thể được diễn giải không?
- Có dữ liệu nhạy cảm không cần thiết không?

Không bổ sung raw payload chỉ để làm trace “đầy đủ hơn”. Completeness là đủ bằng chứng cần thiết, không phải càng nhiều nội dung càng tốt.

Đừng lấy số span trung bình làm chỉ số duy nhất: một trace mất payment có thể vẫn có nhiều spans nội bộ khác.

## 20. Kiểm tra sau cửa sổ Live

Trace Explorer phân biệt Live trên dữ liệu ingest gần đây với dữ liệu indexed để tìm lại. Tài liệu hiện mô tả Live là cửa sổ trượt 15 phút. [Trace Explorer Datasets](https://docs.datadoghq.com/tracing/trace_explorer/).

Do đó, thử tìm ngay sau khi tạo request chủ yếu chứng minh đường ingestion/search hiện tại. Nó chưa chứng minh retention phục vụ một báo lỗi muộn.

Thiết kế hai phép kiểm tra:

| Thời điểm | Điều cần chứng minh |
| --- | --- |
| Trong Live | Dữ liệu đã đến và có thể dùng ở cửa sổ đó |
| Sau khi ca thử ra khỏi Live | Có dữ liệu trong đường indexed cần cho nhiệm vụ |

Ghi cùng trace ID hoặc tiêu chí phù hợp, đúng time range và dataset. Không đổi sang tìm một request mới trong Live rồi báo ca cũ đã được giữ.

Nếu không có dữ liệu sau Live, kiểm tra:

1. Span đã đến chưa?
2. Query retention có match attributes thật không?
3. Filter có enabled không?
4. Order/rate hiệu lực là gì?
5. Đang tìm span hay trace-level structure?
6. Dataset và quyền đọc có đúng không?

Không suy “không tìm được nên request không từng xảy ra”. Nguồn kiểm chứng của ca thử giúp phân biệt mất mẫu với không có sự kiện.

## 21. Metrics, span-based metrics và indexed analytics khác nhau

Datadog Trace Metrics được thiết kế từ traffic ứng dụng theo cơ chế instrumentation; tài liệu nêu ingestion sampling của Datadog không làm thay đổi population tính các metrics đó. Với OTel SDK sampling, metrics có thể được tính từ dữ liệu đã sample; vị trí connector/processor cần được xem riêng. [Trace Metrics and Sampling](https://docs.datadoghq.com/tracing/metrics/metrics_namespace/).

Phân biệt:

| Nguồn | Câu hỏi cần đặt |
| --- | --- |
| APM Trace Metrics | Population thực tế của pipeline này là gì? |
| Custom metrics từ ingested spans | Ingestion thay đổi thì đầu vào thay đổi thế nào? |
| Indexed span analytics | Retention ưu tiên những nhóm nào? |
| Request metrics độc lập | Có phù hợp làm mẫu số/đối chứng không? |

Custom metrics tạo từ spans sử dụng dữ liệu đã ingest, không phụ thuộc việc span đó có được retention index; spans bị loại trước ingestion không tạo metric theo đường này. [Generate Metrics from Spans](https://docs.datadoghq.com/tracing/trace_pipeline/generate_metrics/).

Vì vậy, không khẳng định mọi metric APM đều không đổi khi sampling thay đổi. Cần biết đang nhìn trace metric có sẵn hay custom metric được tạo từ tập spans.

Nếu dùng span-based custom count làm SLO, kiểm tra thiết kế trước khi giảm ingestion. Đừng tiếp tục coi count đó là toàn traffic chỉ vì tên metric vẫn giữ nguyên.

## 22. Kiểm tra monitors theo dataset của chúng

APM metric monitors và Trace Analytics monitors dùng những loại dữ liệu khác nhau; Trace Analytics dựa trên indexed spans. [APM Monitors](https://docs.datadoghq.com/monitors/types/apm/).

Tài liệu retention nêu spans thuộc Intelligent Retention không được đưa vào đánh giá Trace Analytics monitors. [Retention and Analytics Monitors](https://docs.datadoghq.com/tracing/trace_pipeline/trace_retention/#in-trace-analytics-monitors).

Vì vậy, giảm custom retention có thể làm một monitor dựa trên indexed data thay đổi coverage dù vẫn tìm thấy traces từ dataset khác trong Explorer.

Phiếu monitor:

```text
Monitor:
Nguồn metrics hay indexed spans:
Scope/groups:
Population:
Phụ thuộc filter:
Kịch bản kiểm chứng:
Trạng thái trước/sau:
Owner:
```

Không kết luận “alert vẫn xanh nên chất lượng không đổi”. Xanh có thể là không có sự cố, nhưng cũng có thể thiếu dataset hoặc điều kiện không được thử.

Trong môi trường học tập, kiểm chứng bằng các ca giả và dữ liệu được phép. Nếu chưa kiểm tra alert path, ghi phần đó chưa xác minh.

## 23. RUM, Synthetics và OTel cần được tính trong phạm vi

Một thay đổi browser sampling hoặc liên kết RUM/APM có thể ảnh hưởng trace ingestion. Tài liệu RUM without Limits mô tả tương tác giữa session sampling và trace sampling. [RUM/APM Sampling Interaction](https://docs.datadoghq.com/real_user_monitoring/rum_without_limits/).

Với các sản phẩm liên quan:

| Nguồn | Cần xem |
| --- | --- |
| RUM | Trace correlation và sampling của ứng dụng client |
| Synthetics | Ca kiểm tra và dữ liệu cần giữ để phân tích |
| Security | Cơ chế thu thập/giữ dữ liệu liên quan |
| OTel | SDK sampling, collector processors và đường xuất |
| Datadog SDK | Local/remote rules, manual decisions và rate limits |

Không coi phần trace data đến từ một sản phẩm khác là “nhiễu” để giảm tùy ý nếu nó phục vụ kịch bản quan trọng.

OTel có cách đặt sampling ở SDK hoặc collector; lựa chọn ảnh hưởng dữ liệu nào tới backend. [OpenTelemetry Ingestion Sampling](https://docs.datadoghq.com/opentelemetry/ingestion_sampling/).

Nếu sampling ở SDK đã loại trace, một tail processor downstream không thể xem trace chưa được gửi tới nó. Chọn vị trí theo yêu cầu và tài nguyên, không chỉ theo tên cơ chế.

Bài thử cần ghi rõ pipeline nào được đo. Không dùng kết quả của một service Datadog SDK để bảo đảm các services OTel có cùng hành vi.

## 24. Thử thay đổi theo từng bước có thể giải thích

Một trình tự:

```text
Baseline
→ proposal
→ kiểm chứng cấu hình hiệu lực
→ thay một lớp trong phạm vi nhỏ
→ kiểm tra volume và scorecard
→ quyết định giữ/mở rộng/hoàn tác
→ theo dõi dài hơn
```

Nếu đổi cả ingestion lẫn retention đồng thời, việc phân biệt mất dữ liệu ở lớp nào khó hơn. Chỉ làm vậy khi thiết kế thử có thể tách tác động và công việc cần thiết.

Chọn phạm vi có ý nghĩa:

- Một environment học tập.
- Một service/resource đã có owner.
- Một nhóm instances có thể xác nhận cấu hình.
- Các đường downstream cần đo.

Đừng chia hai nửa của cùng một distributed trace thành các cấu hình tùy ý rồi coi hai nhóm độc lập. Quyết định upstream và context có thể liên hệ các nhóm.

Ghi mốc bắt đầu/kết thúc cùng ca thử. Một thay đổi chưa áp đều không nên được báo như policy mới đã hiệu lực toàn bộ.

## 25. So sánh trước–sau không chỉ bằng tỷ lệ volume

Một bảng học tập:

| Mặt | Trước | Sau | Cách kết luận |
| --- | --- | --- | --- |
| Traffic | Có giá trị và nguồn | Có giá trị và nguồn | Có tương đồng không? |
| Ingested bytes | Cửa sổ/đơn vị | Cùng cách đọc | Mức đổi quan sát được |
| Indexed spans | Cửa sổ/đơn vị | Cùng cách đọc | Tác động retention |
| Error cases | Số đã tạo/biết | Số tìm được | Coverage theo mẫu số |
| Complete paths | Theo expected topology | Cùng bộ tiêu chí | Đủ điều tra không? |
| Delayed search | Ca cũ tìm được | Ca mới tìm được | Retention phục vụ nhu cầu |
| Task time | Tác vụ giống nhau | Tác vụ giống nhau | Có chậm hơn rõ không? |

Nếu traffic khác, có thể dùng chỉ số giải thích như bytes trên một request từ nguồn độc lập phù hợp. Nhưng đó không phải công thức billing và cần giữ population nhất quán.

Không lấy indexed errors chia indexed total rồi coi là error rate của mọi requests khi retention ưu tiên errors.

Một kết luận tốt nêu cả dữ liệu và giới hạn:

```text
Volume giảm trong cửa sổ thử.
Các ca lỗi hiếm đã có bằng chứng dùng được.
Chưa thử burst cao điểm và báo lỗi muộn ngoài khoảng đã chọn.
Chưa kết luận mức giảm phí cả kỳ.
```

## 26. Đặt điều kiện giữ hoặc hoàn tác trước khi triển khai

Ví dụ tiêu chí do đội học tập tự chọn:

```text
Giữ proposal khi:
Các kịch bản trọng yếu có bằng chứng dùng được.
Không mất chặng cần cho điều tra.
Delayed search đạt mục tiêu ca thử.
Volume thay đổi theo hướng dự kiến.

Dừng/mở rộng kiểm tra khi:
Không biết configuration hiệu lực.
Mất một route hiếm quan trọng.
Có gaps không giải thích được.
Monitor dùng dataset bị ảnh hưởng chưa được kiểm chứng.
```

Không chọn ngưỡng sau khi xem kết quả chỉ để proposal được gọi là thành công.

Hoàn tác cần khôi phục đúng lớp:

| Đã đổi | Cần khôi phục |
| --- | --- |
| SDK local rules | Giá trị và vòng triển khai phù hợp |
| Remote rules | Cấu hình remote cùng phạm vi |
| Retention | Query/rates/enabled/order |
| Collector | Processor/order/configuration liên quan |

Sau hoàn tác, đọc lại cấu hình hiệu lực và thử requests mới. Dữ liệu đã bỏ ở thời gian trước không được giả định sẽ tự xuất hiện lại.

Nếu thay đổi cần một vòng deploy, kế hoạch hoàn tác phải tính thời gian deploy đó.

## 27. Tình huống: giảm thành công phổ biến, giữ khả năng điều tra timeout

Đội checkout thấy ingestion tăng vì route có tải lớn. Payment timeout vẫn hiếm nhưng cần trace xuyên gateway, checkout và payment.

### Baseline

Đội thu thập:

```text
Volume theo env/service/sampling_service/ingestion_reason.
Các rules hiệu lực.
Retention queries/rates/order.
Traffic theo route và version.
Bộ ca timeout/refund/canary/queue.
```

Không giảm sampling của mọi service theo cùng tỷ lệ. Trước hết tìm điểm quyết định ở upstream và các nguồn trace khác.

### Proposal

Đội chọn thử giảm mẫu nhóm success phổ biến, giữ khả năng quan sát route hiếm theo cơ chế phù hợp, đồng thời xem riêng retention cho các lỗi cần tìm lại.

Proposal còn nêu:

- Những query/monitors cần giữ.
- Expected paths của các ca.
- Cửa sổ tìm sau Live.
- Cách đo volume cùng đơn vị.
- Điều kiện rollback.

### Phát hiện cần xử lý

Trong lần thử đầu, Live có error span của payment nhưng thiếu checkout/gateway ở dataset cần dùng. Đội chưa gọi đó là thành công chỉ vì indexed error count đủ lớn.

Họ kiểm tra context, cơ chế ingest, loại retention và trace-level indexing. Nếu trace thiếu ngay từ ingestion, sửa retention không thể tự tạo phần thiếu.

### Kết quả bàn giao

Đội báo ca nào có trace dùng được, ca nào chưa đạt và volume trước/sau. Khi tất cả tiêu chí đã chọn đạt, họ mới mở rộng phạm vi theo công việc.

Kết quả không cần tuyên bố giữ mọi lỗi thật. Nó cần phản ánh chính xác mức đã kiểm chứng và các giới hạn còn lại.

## 28. Bài thực hành đo chất lượng của một proposal

### Chuẩn bị

Dùng một môi trường được phép, tên service/env rõ và dữ liệu giả. Chọn một pipeline Datadog SDK hoặc OTel cụ thể.

Ghi cấu hình ingestion/retention hiện tại, rates, order và versions liên quan. Không gửi credentials hoặc customer payload vào bài thử.

### Chọn ca chất lượng

Ít nhất gồm:

```text
Một ca success phổ biến.
Một ca lỗi hoặc timeout.
Một route ít traffic.
Một trace cần nhiều service.
Một ca cần tìm sau Live.
```

Với mỗi ca, ghi expected path và nguồn kiểm chứng độc lập.

### Thử một thay đổi

Chọn một lớp cần điều chỉnh và lập proposal. Nếu chưa được phép ghi cấu hình, hoàn thành thiết kế và ghi rõ chưa áp dụng.

Nếu có quyền thực hiện, áp dụng trong phạm vi đã chọn, đọc lại cấu hình hiệu lực và ghi timestamp.

### Đo kết quả

Đối chiếu:

- Ingested bytes và indexed spans đúng cửa sổ.
- Coverage ca thử.
- Trace completeness theo nhu cầu.
- Khả năng tìm sau Live.
- Các monitor/consumer quan trọng.
- Phần chưa kiểm chứng.

Không dùng số trace tìm được làm mẫu số của toàn traffic nếu sampling đã chọn dataset.

### Bàn giao

```text
Phạm vi/pipeline:
Owner:
Mục tiêu usage:
Kịch bản chất lượng:
Baseline:
Cấu hình đề xuất:
Cấu hình hiệu lực:
Kết quả volume:
Kết quả scorecard:
Giới hạn:
Quyết định:
Cách hoàn tác:
Thời điểm xem lại:
```

Bài thực hành đạt mục tiêu khi có quyết định dựa trên cả usage và khả năng điều tra, với bằng chứng và giới hạn được ghi rõ.
