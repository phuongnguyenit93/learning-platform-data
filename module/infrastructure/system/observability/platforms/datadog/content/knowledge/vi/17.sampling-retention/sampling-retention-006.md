# Custom retention filter và intelligent retention

Trong chương **Sampling và retention** của module Datadog, bài này giải quyết một quyết định vận hành cụ thể: sau khi nhận được traces, nên giữ dữ liệu nào để điều tra trong những ngày tiếp theo?

Một đội thanh toán có thể cần tìm lại mọi giao dịch thử nghiệm thuộc một đợt phát hành, trong khi đội nền tảng cần những trace tiêu biểu để nhìn thấy nhiều loại lỗi và đường đi chậm. Hai nhu cầu này dẫn đến hai cách dùng khác nhau: **custom retention filter** diễn đạt yêu cầu riêng bằng điều kiện rõ ràng; **intelligent retention** cung cấp tập mẫu tự động cho việc khám phá và điều tra. Chính sách tốt bắt đầu từ câu hỏi cần trả lời, sau đó mới chọn điều kiện và tỷ lệ.

Sau bài học, bạn có thể thiết kế filter có phạm vi hẹp, hiểu tác động của Span rate và Trace rate, kiểm tra nguồn dữ liệu được giữ, và giải thích vì sao một trace xuất hiện trong giao diện nhưng không đáp ứng mọi loại truy vấn.

## 1. Đặt retention đúng vị trí trong đường đi dữ liệu

Hãy theo dõi ba nhóm dữ liệu:

```text
Ứng dụng tạo spans
        |
        v
Instrumentation và các quyết định ingestion
        |
        v
Datadog nhận được spans
        |
        +--> Live Search: quan sát dữ liệu vừa ingest
        |
        +--> Retention: chọn dữ liệu để lập chỉ mục và tìm lại
                 |
                 +--> Custom filters
                 +--> Intelligent retention
```

Theo tài liệu Trace Explorer hiện tại, Live Search xem dữ liệu ingest trong cửa sổ cuộn 15 phút; dữ liệu được custom filter giữ có thời hạn 15 ngày; dữ liệu intelligent retention có thời hạn 30 ngày. Khi kiểm tra, hãy đọc chỉ báo nguồn dữ liệu đang chọn trong giao diện. [Nguồn: Trace Explorer](https://docs.datadoghq.com/tracing/trace_explorer/).

Ví dụ giả định:

- Ứng dụng tạo 10.000 trace trong một giờ.
- Sau các quyết định phía thu thập, chỉ 2.000 trace có dữ liệu tới Datadog.
- Nhóm vận hành muốn giữ mọi span của một chiến dịch thử nghiệm trong phần dữ liệu đã tới.

Mẫu số để đánh giá chính sách retention phải được xác định từ dữ liệu đã ingest và đủ điều kiện. Viết “giữ 100%” mà bỏ qua mẫu số có thể khiến người đọc hiểu nhầm rằng mọi request ứng dụng đều có trace để tìm lại.

Một filter được tạo lúc 14:00 cũng không phải công cụ khôi phục request chưa được thu thập lúc 09:00. Khi thiết kế bài thử, hãy phát sinh dữ liệu mới sau khi áp dụng cấu hình và ghi lại mốc thời gian.

## 2. Intelligent retention phục vụ câu hỏi nào?

Intelligent retention luôn hoạt động và giúp có những ví dụ điều tra mà không cần đội vận hành tự viết filter cho từng resource. Thành phần diversity sampling tìm sự đa dạng theo môi trường, service, operation, resource và các biểu hiện lỗi hoặc độ trễ. Nó ưu tiên khả năng nhìn thấy nhiều trường hợp đáng chú ý; tập này không phân bố đều như toàn bộ lưu lượng. [Nguồn: hướng dẫn về diversity sampling](https://docs.datadoghq.com/tracing/guide/leveraging_diversity_sampling/).

Giả sử hai endpoint có hành vi sau:

| Endpoint giả định | Lưu lượng trong 15 phút | Câu hỏi của người trực |
| --- | ---: | --- |
| `GET /catalog` | 80.000 request | Request chậm trông như thế nào? |
| `POST /settlement` | 12 request | Có trace ví dụ cho đường đi hiếm này không? |

Nếu chỉ đọc danh sách vài trace tiêu biểu, người trực có thể hiểu hình dạng thực thi, service liên quan và loại lỗi. Tuy nhiên, từ “có nhiều ví dụ lỗi trong danh sách” không suy ra “phần lớn request thực tế bị lỗi”.

Cũng không nên biến mục tiêu diversity thành một cam kết nghiệp vụ như “giữ mọi merchant”, “giữ mọi đơn hàng” hoặc “mỗi khách hàng chắc chắn có một trace”. Những chiều nghiệp vụ ấy cần yêu cầu rõ ràng, thuộc tính phù hợp và phép kiểm chứng riêng.

Một cách sử dụng thực tế là bắt đầu bằng intelligent retention khi chưa biết chính xác sự cố nằm ở đâu. Khi điều tra cho thấy cần tìm lại một nhóm giao dịch xác định, đội vận hành bổ sung custom filter cho nhóm đó.

## 3. Diversity và flat sampling bổ sung cho nhau

Intelligent retention bao gồm diversity sampling và flat sampling. Flat sampling dùng một mẫu 1% dựa trên `trace_id`, với quyết định nhất quán cho các spans cùng trace; diversity cung cấp những trường hợp đa dạng theo cấu trúc dịch vụ. Những cơ chế này lập chỉ mục trace đầy đủ cho Trace Queries. Các spans do hai cơ chế đó lập chỉ mục không tính vào usage indexed spans. [Nguồn: Trace Queries Source Data](https://docs.datadoghq.com/tracing/guide/trace_queries_dataset/).

Đối với một phân tích cần tỷ trọng gần với lưu lượng ingest, hãy phân biệt tập mẫu đều với tập được chọn vì tính đa dạng. Trong một cửa sổ ngắn, nhóm hiếm có thể không xuất hiện trong mẫu đều; sự vắng mặt đó chưa chứng minh endpoint không nhận request.

Để quan sát hai tập trong Trace Explorer, có thể bắt đầu bằng các truy vấn:

```text
env:lab service:checkout-api retained_by:diversity_sampling
```

```text
env:lab service:checkout-api retained_by:flat_sampled
```

Hai truy vấn phục vụ việc nhận diện dữ liệu. Không cộng số dòng của chúng rồi gọi kết quả là tổng giao dịch nghiệp vụ. Hãy xác định đơn vị đang đếm, thời gian, các điều kiện khác và cách tránh đếm trùng trước.

Ngoài mẫu dựa trên trace, tài liệu hiện tại còn mô tả nhánh flat sampling tương quan với RUM session; có thể phân biệt bằng `@retention_reason:trace` hoặc `@retention_reason:rum`. Vì vậy, nếu mục tiêu là phân tích mẫu đều theo trace, hãy ghi rõ lý do retention thay vì chỉ dựa vào tên flat sampling. [Nguồn: các lý do flat sampling](https://docs.datadoghq.com/tracing/trace_pipeline/trace_retention/#one-percent-flat-sampling).

## 4. Custom filter bắt đầu bằng một yêu cầu có thể kiểm chứng

Một yêu cầu hữu ích có thể viết như sau:

> Trong môi trường lab, giữ các server spans của checkout thuộc đợt thử nghiệm retention-006 để người học tìm lại bằng mã lần chạy.

Đây là một ví dụ thiết kế cho bài học; các tên service và thuộc tính dưới đây do bài lab quy ước:

| Thành phần | Giá trị dùng trong lab | Ý nghĩa |
| --- | --- | --- |
| Environment | `lab` | Giới hạn môi trường |
| Service | `checkout-api` | Service cần theo dõi |
| Thuộc tính riêng | `lab.retention_case=retention-006` | Phân biệt dữ liệu bài thử |
| Thuộc tính nhóm | `lab.group=keep` hoặc `control` | Tạo nhóm khớp và nhóm đối chứng |
| Mã lần chạy | `lab.run_id=run-a` | Tách các lần thực hành |

Ví dụ query mục tiêu:

```text
env:lab service:checkout-api @lab.retention_case:retention-006 @lab.group:keep
```

Trong cú pháp tìm kiếm spans, các trường dành riêng như `env`, `service` không cần tiền tố `@`; thuộc tính ứng dụng dùng tiền tố này. Các điều kiện đứng cạnh nhau mặc định kết hợp theo AND. [Nguồn: Query Syntax](https://docs.datadoghq.com/tracing/trace_explorer/query_syntax/).

Trước khi tạo filter, mở một span thực và kiểm tra thuộc tính có trên **đúng span** muốn chọn. Nếu nhãn chỉ nằm trên span của một worker phía sau, query giới hạn `service:checkout-api` sẽ không tự tìm nhãn đó qua quan hệ cha con.

Một đặc tả filter nên có thêm người chịu trách nhiệm, ngày xem lại, câu hỏi điều tra và nguồn dữ liệu dùng để xác nhận. Đặt tên như `lab-checkout-retention-006` giúp người khác hiểu phạm vi hơn tên `keep-important`.

## 5. Span rate, Trace rate và phạm vi lập chỉ mục

Custom filter có thể chọn các spans khớp query hoặc mở rộng lập chỉ mục tới toàn bộ traces liên quan. Span rate được xét trước; Trace rate áp dụng trong nhóm trace đã được Span rate chọn. Chỉ nhìn thấy một span khác trong ngữ cảnh trace không có nghĩa span đó đã được lập chỉ mục để tìm kiếm độc lập. [Nguồn: các loại retention filter](https://docs.datadoghq.com/tracing/trace_pipeline/trace_retention/#retention-filter-types).

Ba thiết kế lab sau trả lời ba nhu cầu khác nhau:

| Thiết kế | Span rate | Trace rate | Mục tiêu của người học |
| --- | ---: | ---: | --- |
| A | 100% | Không cấu hình | Tìm lại các spans khớp điều kiện |
| B | 100% | 100% | Tìm kiếm theo quan hệ nhiều spans trong trace đã chọn |
| C | 50% | 20% | Thử tác động của việc mở rộng chỉ một phần traces |

Không nên bắt đầu bằng thiết kế B chỉ vì tỷ lệ cao tạo cảm giác đầy đủ. Trước hết hãy viết truy vấn cần chạy. Nếu câu hỏi chỉ là “span checkout nào thuộc đợt phát hành?”, việc lập chỉ mục mọi span downstream có thể tạo thêm lượng dữ liệu mà bài toán chưa cần.

Ngược lại, câu hỏi “trace nào vừa có checkout của nhóm keep vừa gọi payment với thuộc tính xác định?” đòi hỏi xem xét tập dữ liệu dùng cho Trace Queries. Cần giữ đủ các spans liên quan để quan hệ đó có thể được đánh giá. [Nguồn: Trace Queries](https://docs.datadoghq.com/tracing/trace_explorer/trace_queries/).

“Trace đầy đủ” trong ngữ cảnh này vẫn phụ thuộc dữ liệu thực sự đã được instrument và ingest. Một bước xử lý không tạo span không thể được bổ sung chỉ bằng thay đổi tỷ lệ retention.

## 6. Tính lượng index bằng một ví dụ có giả định rõ ràng

Xét mô hình bài tập sau, bỏ qua mọi filter khác và các nguồn chồng lặp:

- Có 100 trace đã ingest.
- Mỗi trace có đúng 20 spans.
- Trong mỗi trace, có 2 spans khớp query.
- Span rate chọn khoảng 50 trace trong nhóm này.
- Trace rate chọn tiếp khoảng 20% của 50 trace ấy để lập chỉ mục đầy đủ.

Kết quả kỳ vọng trong mô hình:

```text
Số trace được Span rate chọn:
100 × 50% = 50

Số trace được mở rộng đầy đủ:
50 × 20% = 10

Spans khớp query được index:
50 × 2 = 100

Spans bổ sung từ các trace được mở rộng:
10 × (20 - 2) = 180

Tổng spans được index:
100 + 180 = 280
```

Nếu không mở rộng trace, mô hình chỉ có 100 spans khớp được lập chỉ mục. Nếu mở rộng toàn bộ 50 trace đã chọn, mô hình có 1.000 spans. Cùng một Span rate có thể dẫn đến lượng index rất khác tùy số spans mỗi trace và Trace rate.

Viết tổng quát cho mô hình đồng nhất này:

```text
N = số trace đủ điều kiện
p = tỷ lệ chọn ở bước Span rate
q = tỷ lệ mở rộng trace sau bước đó
k = số spans khớp query trong mỗi trace
m = tổng spans trong mỗi trace

Lượng index kỳ vọng = N × p × [k + q × (m - k)]
```

Đây là công cụ suy luận cho bài tập, không phải công thức dự báo hóa đơn cho mọi hệ thống. Trace thực có kích thước khác nhau, điều kiện khớp khác nhau, chồng lặp filter và biến động theo thời gian. Với tập thử nhỏ, số quan sát có thể lệch khỏi kỳ vọng.

Hãy đặc biệt tránh phép tính `50% + 20% = 70%`. Hai tỷ lệ nằm ở hai bước có điều kiện, không phải hai phần độc lập của toàn bộ lưu lượng. [Nguồn: ví dụ Span rate và Trace rate của Datadog](https://docs.datadoghq.com/tracing/trace_pipeline/trace_retention/#create-your-own-retention-filter).

## 7. Thứ tự filter là một phần của chính sách

Với danh sách filter, một span khớp filter ở phía trên sẽ được quyết định giữ hoặc bỏ tại đó; custom filter khớp ở phía dưới không xử lý lại span ấy. Cũng cần phân biệt các default filters, chẳng hạn Error Default, với intelligent retention. [Nguồn: thứ tự và default filters](https://docs.datadoghq.com/tracing/trace_pipeline/trace_retention/#retention-filters).

Xét chính sách dự kiến:

| Vị trí mong muốn | Query minh họa | Span rate | Ý định |
| --- | --- | ---: | --- |
| 1 | `env:lab service:checkout-api @lab.group:keep` | 100% | Giữ nhóm thử nghiệm |
| 2 | `env:lab service:checkout-api` | 10% | Giữ ít hơn cho phần lab còn lại |

Nếu filter rộng 10% đứng trước, nó có thể bắt luôn spans nhóm keep. Khi ấy, filter riêng 100% đặt sau không thực hiện được ý định ban đầu.

Một cách mô tả chính sách tốt là viết thành các lớp ưu tiên: ngoại lệ cụ thể trước, nhóm nền sau. Khi có nhiều ngoại lệ, cần kiểm tra các giao nhau, chẳng hạn một span vừa có nhãn thử nghiệm vừa có trạng thái lỗi.

Thử giảm rate xuống 0% cũng không nên được hiểu là lệnh xóa dữ liệu khỏi mọi cơ chế giữ lại. Khi kiểm chứng một custom filter, hãy quan sát nguồn giữ dữ liệu; việc một trace vẫn có thể tìm thấy chưa đủ để kết luận filter đó đang hoạt động.

Trong quy trình làm việc của đội, nên lưu bản mô tả thứ tự trước và sau thay đổi. Một ảnh chụp riêng của ô query không ghi lại được toàn bộ chính sách thực thi.

## 8. Đọc cấu hình qua một biểu diễn API

Bài học không yêu cầu gọi API. JSON dưới đây dùng để nhìn rõ các trường của một filter dự kiến, có thể đối chiếu với cấu hình trong giao diện:

```json
{
  "data": {
    "type": "apm_retention_filter",
    "attributes": {
      "name": "lab-checkout-retention-006",
      "enabled": true,
      "filter": {
        "query": "env:lab service:checkout-api @lab.retention_case:retention-006 @lab.group:keep"
      },
      "filter_type": "spans-sampling-processor",
      "rate": 1.0
    }
  }
}
```

API dùng `rate: 1.0` để biểu diễn 100%; `trace_rate` là trường tùy chọn. Nếu thử thiết kế mở rộng đầy đủ của bài lab, cấu hình dự kiến thêm `"trace_rate": 1.0` cùng `"rate": 1.0`. Endpoint tạo filter yêu cầu quyền `apm_retention_filter_write`. [Nguồn: Create a retention filter API](https://docs.datadoghq.com/api/latest/apm-retention-filters/create-a-retention-filter/).

Trước khi chuyển JSON thành một thay đổi thật, người vận hành cần xác định Datadog site, organization, filter hiện có và quyền thao tác. Tên filter trong ví dụ không tự bảo đảm rằng một filter cùng tên chưa tồn tại.

Đối với bài lab, có thể thao tác trên trang Retention Filters bằng giao diện: tạo query, đặt tỷ lệ, đặt tên, lưu, rồi mở lại để đọc cấu hình thực tế. Đọc lại query và thứ tự sau khi lưu giúp phát hiện những sai lệch mà một thông báo lưu thành công không thể giải thích.

## 9. Phân biệt tìm thấy span, xem trace và truy vấn quan hệ

Giả sử trace gồm:

```text
checkout-api /checkout       [có nhãn lab.group=keep]
  |
  +--> inventory /reserve
  |
  +--> payment /charge        [có nhãn payment.result=declined]
```

Người học thực hiện ba thao tác:

1. Tìm span checkout bằng nhãn `lab.group`.
2. Mở trace để xem thời gian của inventory và payment.
3. Tìm mọi trace có checkout nhóm keep và payment bị declined.

Kết quả của thao tác 2 không tự chứng minh đủ điều kiện dữ liệu cho thao tác 3. Một thao tác xem trace cụ thể sử dụng ngữ cảnh đã có; truy vấn quan hệ phải tìm và đối chiếu các spans trong tập dữ liệu hỗ trợ nó.

Trace View cung cấp flame graph, waterfall, danh sách spans và các thông tin của trace đang mở. Khi điều tra, hãy chọn đúng span để kiểm tra service, resource, thuộc tính và thời gian của bước xử lý. [Nguồn: Trace View](https://docs.datadoghq.com/tracing/trace_explorer/trace_view/).

Để phân biệt hai trường hợp trong bài thử, hãy lưu:

| Bằng chứng | Giá trị cần ghi |
| --- | --- |
| Trace ID | Trace cụ thể đã kiểm tra |
| Span ID của checkout | Span trực tiếp khớp filter |
| Span ID của payment | Span có thuộc tính downstream |
| Nguồn tìm kiếm | Live hay dữ liệu đã index |
| Loại truy vấn | Tìm spans hay Trace Queries |
| Cấu hình | Span rate và Trace rate tại thời điểm tạo dữ liệu |

Bảng này giúp tránh tranh luận dựa trên hai ảnh chụp đang xem những tập dữ liệu khác nhau.

## 10. Tập dữ liệu của dashboard và monitor cần được xác nhận riêng

Một Trace Analytics monitor chỉ đánh giá spans được custom retention giữ trực tiếp; intelligent retention không nằm trong đánh giá đó. Spans được lập chỉ mục gián tiếp do mở rộng trace cũng không được Trace Analytics monitor đánh giá. APM Metrics monitor là loại khác, dùng các metric APM. [Nguồn: APM Monitor](https://docs.datadoghq.com/monitors/types/apm/).

Ví dụ giả định: dashboard điều tra cho thấy 16 spans lỗi trong một cửa sổ thời gian, còn kết quả đánh giá monitor cùng ý định thấp hơn. Trước khi thay ngưỡng, hãy đặt các câu hỏi:

- Dashboard và monitor có cùng loại nguồn dữ liệu không?
- Các spans đó được giữ trực tiếp bởi filter nào?
- Điều kiện service, environment và thời gian có đồng nhất không?
- Có đang đếm spans trong một nơi và đếm đơn vị khác ở nơi còn lại không?
- Filter đã áp dụng cho toàn bộ cửa sổ so sánh hay mới được bật ở giữa?

Với một cảnh báo nghiệp vụ như “đã có giao dịch của nhóm keep lỗi”, hãy thiết kế nguồn dữ liệu đáp ứng nhu cầu cảnh báo, rồi kiểm tra monitor bằng dữ liệu lỗi chủ động trong lab. Việc tìm được một trace lỗi đẹp trong Explorer mới chỉ chứng minh khả năng điều tra trace ấy.

Không đặt ngưỡng production bằng cách lấy số đếm của một tập thử nhỏ nhân với nghịch đảo rate. Những giả định của phép ngoại suy cần được xác nhận trên tập dữ liệu và loại cảnh báo cụ thể.

## 11. Theo dõi lượng index cùng giá trị điều tra

Hai chỉ số nên đọc cùng nhau là:

| Metric | Câu hỏi chính |
| --- | --- |
| `datadog.estimated_usage.apm.ingested_bytes` | Bao nhiêu byte APM đã ingest? |
| `datadog.estimated_usage.apm.indexed_spans` | Bao nhiêu spans được tag-based retention lập chỉ mục? |

Tài liệu Usage Metrics xác định ingestion được đo theo lượng byte và index theo số spans; có thể phân tích theo `env`, `service`. Đây là các metric usage ước tính, không thay cho việc đọc điều khoản sử dụng của tổ chức. [Nguồn: APM Usage Metrics](https://docs.datadoghq.com/tracing/trace_pipeline/metrics/).

Ví dụ sau là một bảng đánh giá do đội vận hành tự thiết kế:

| Phương án thử | Index quan sát | Kết quả tìm lại | Quyết định |
| --- | ---: | --- | --- |
| A: chỉ spans checkout mục tiêu | Ghi sau thử | Tìm đủ case checkout cần kiểm tra | Giữ nếu đáp ứng yêu cầu |
| B: thêm full-trace indexing | Ghi sau thử | Truy vấn được quan hệ checkout–payment | Dùng nếu quan hệ này cần thiết |
| C: filter toàn bộ lab | Ghi sau thử | Có nhiều spans ngoài phạm vi câu hỏi | Thu hẹp điều kiện |

Không điền các con số giả thành bằng chứng đo thực tế. Phần “kết quả tìm lại” cần có trace ID hoặc truy vấn lưu được để người khác kiểm tra.

Việc intelligent retention không tính vào usage indexed spans không biến toàn bộ APM thành miễn phí. Khi đánh giá, hãy tách phần dữ liệu ingest, phần index tùy chỉnh và các sản phẩm liên quan; bài học này không suy ra giá tiền từ số trace.

## 12. Bài thực hành: kiểm chứng một custom filter có đối chứng

Thực hiện trong môi trường lab được phép thay đổi. Chuẩn bị một ứng dụng đã gửi traces thành công, có khả năng gắn các thuộc tính quy ước ở mục 4. Nếu chưa có dữ liệu ingest, hãy xử lý bước thu thập trước khi thử retention.

### Bước 1 — Chuẩn bị hai nhóm dữ liệu

Phát sinh hai nhóm request cùng đi qua checkout:

- Nhóm mục tiêu: `lab.group=keep`.
- Nhóm đối chứng: `lab.group=control`.

Cả hai cùng dùng `lab.retention_case=retention-006`; mỗi đợt có một `lab.run_id`. Giữ số request vừa đủ để quan sát, chẳng hạn 20 request mỗi nhóm cho lần kiểm tra query đầu tiên.

Trong Live Search, mở vài spans và xác nhận giá trị thực tế. Chú ý kiểu và cách biểu diễn thuộc tính; query của bài dựa trên chuỗi `keep`, không dựa trên một cờ tự động của Datadog.

### Bước 2 — Kiểm tra query trước khi tạo filter

Chạy riêng hai truy vấn:

```text
env:lab service:checkout-api @lab.retention_case:retention-006 @lab.group:keep
```

```text
env:lab service:checkout-api @lab.retention_case:retention-006 @lab.group:control
```

Kỳ vọng của bước này: mỗi query tìm đúng nhóm đã chuẩn bị trong nguồn Live. Nếu query nhóm keep rỗng, chưa có cơ sở để đánh giá retention.

### Bước 3 — Ghi lại cấu hình liên quan

Trên Retention Filters, ghi thứ tự các filter có thể khớp service lab, trạng thái bật, query và tỷ lệ. Xác định filter nào có thể xử lý spans mục tiêu trước filter sẽ tạo.

Tạo filter `lab-checkout-retention-006` với query nhóm keep, Span rate 100%, chưa bật mở rộng trace. Đọc lại cấu hình sau khi lưu. Chỉ thay đổi các filter thuộc phạm vi lab của bạn.

### Bước 4 — Phát sinh lần chạy mới

Dùng `lab.run_id=run-b` và gửi lại cả hai nhóm. Ghi thời gian bắt đầu, số request phía ứng dụng và vài trace ID quan sát được trong Live.

Sau khi dữ liệu có thời gian xử lý, chuyển sang tìm kiếm dữ liệu đã index và giới hạn khoảng thời gian của run-b. Khi cần chứng minh tìm lại sau cửa sổ Live, thực hiện phép tìm ngoài cửa sổ 15 phút với đúng mốc thời gian đã ghi.

### Bước 5 — Giải thích từng quan sát

| Quan sát | Cách diễn giải ban đầu |
| --- | --- |
| Nhóm keep tìm lại được | Kiểm tra thêm nguồn retention và filter thực sự áp dụng |
| Nhóm control cũng tìm lại được | Kiểm tra các cơ chế giữ khác và filter chồng lặp |
| Nhóm keep chỉ xuất hiện trong Live | Kiểm tra query, thứ tự, enable, thời điểm và nguồn tìm kiếm |
| Mở được span payment trong trace | Ghi nhận ngữ cảnh; kiểm tra riêng khả năng tìm span đó |
| Usage chưa thay đổi rõ | Xem cửa sổ, độ trễ cập nhật và lượng thử; chưa suy ra thành công hay thất bại |

Mục tiêu của đối chứng là giải thích đường đi dữ liệu. Nhóm control xuất hiện không làm bài thử thất bại nếu nó được giữ bởi cơ chế khác đúng như cấu hình.

### Bước 6 — Thử nhu cầu truy vấn nhiều spans

Chỉ khi cần, chuyển filter lab sang Span rate 100%, Trace rate 100%. Dùng run-c và phát sinh dữ liệu mới. Thử truy vấn quan hệ checkout–payment bằng Trace Queries trên tập dữ liệu tương ứng.

So sánh lượng index và khả năng trả lời câu hỏi với run-b. Nếu kết quả mới không phục vụ một nhu cầu rõ ràng, ghi nhận rằng phương án đơn giản hơn đã đủ cho bài toán ban đầu.

### Bước 7 — Kết thúc bài thử

Khôi phục hoặc tắt filter lab theo trạng thái đã thống nhất cho môi trường thực hành. Ghi thời điểm kết thúc, cấu hình cuối, truy vấn kiểm chứng và phần nào còn chưa kết luận được. Không dùng việc tắt filter như một phép xác minh rằng dữ liệu cũ đã bị xóa.

## 13. Điều tra khi không tìm thấy dữ liệu mong đợi

Hãy khoanh vùng theo bằng chứng gần nguồn phát sinh nhất:

| Vấn đề | Kiểm tra đầu tiên | Điều cần phân biệt |
| --- | --- | --- |
| Không tìm thấy request trong Live | Instrumentation, kết nối, phạm vi service và ingestion | Chưa tới Datadog hay query sai |
| Live có, tìm indexed không có | Thuộc tính thực, query, thứ tự, tỷ lệ, enable | Đã ingest hay đã được giữ |
| Nhóm ưu tiên bị thiếu | Filter rộng nằm trước và thời điểm đổi cấu hình | Ý định của filter hay chính sách đang thực thi |
| Tìm thấy qua nguồn khác | Nguồn retention và filter chồng lặp | Trace tồn tại hay custom filter đã giữ |
| Tìm được checkout nhưng query payment rỗng | Dữ liệu được index và loại truy vấn | Ngữ cảnh hiển thị hay span tìm kiếm độc lập |
| Monitor ít dữ liệu hơn Explorer | Nguồn monitor và spans được giữ trực tiếp | Khác tập dữ liệu hay lỗi đánh giá |
| Lượng index tăng mạnh | Full-trace indexing, độ rộng query, kích thước trace | Tăng số request hay tăng số spans trên mỗi trace |

Một thay đổi nên đi cùng giả thuyết cụ thể. Ví dụ: “Query không khớp vì thuộc tính được gắn ở payment span, trong khi filter yêu cầu checkout-api”. Kiểm chứng giả thuyết bằng một span thực rồi mới sửa query hoặc instrumentation.

Tránh sửa đồng thời query, rate, thứ tự và ingestion khi đang thử một lỗi đơn giản. Khi mọi yếu tố cùng thay đổi, một lần tìm kiếm thành công sẽ khó giải thích và khó tái hiện.

## 14. Tự đánh giá và ghi quyết định vận hành

Hãy trả lời các câu hỏi sau bằng dữ liệu của bài thực hành:

1. Nhóm keep được định nghĩa bằng những thuộc tính nào, nằm trên span nào?
2. “100%” trong filter của bạn có mẫu số cụ thể là gì?
3. Filter nào có thể xử lý dữ liệu mục tiêu trước filter lab?
4. Bạn cần tìm một span, xem một trace hay truy vấn quan hệ nhiều spans?
5. Vì sao một trace thuộc nhóm control vẫn có thể tìm lại được?
6. Monitor cần dùng nguồn nào để đáp ứng yêu cầu cảnh báo?
7. Full-trace indexing đã bổ sung giá trị điều tra gì so với lượng index tăng thêm?

Một bản ghi quyết định ngắn có thể dùng mẫu:

```text
Câu hỏi điều tra:
Phạm vi env/service:
Thuộc tính và span mục tiêu:
Query:
Span rate:
Trace rate:
Vị trí so với filter chồng lặp:
Mốc áp dụng:
Lần chạy kiểm chứng:
Trace ID minh họa:
Usage trước/sau và cửa sổ đo:
Người chịu trách nhiệm:
Ngày xem lại:
```

Một câu trả lời đạt yêu cầu phải nối được cấu hình với bằng chứng: dữ liệu nào tới Datadog, dữ liệu nào được giữ, truy vấn nào trả lời được và lượng index nào phát sinh. Khi chuỗi này rõ ràng, custom filter và intelligent retention trở thành những công cụ có mục đích trong quá trình vận hành dựa trên dữ liệu.