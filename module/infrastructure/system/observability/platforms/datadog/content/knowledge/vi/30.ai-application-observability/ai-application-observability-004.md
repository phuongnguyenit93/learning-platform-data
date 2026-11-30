# Theo dõi latency, lỗi, token và chi phí theo model

Một ứng dụng AI dùng nhiều model có thể trông chậm hơn sau deploy dù từng loại tác vụ được xử lý nhanh hơn. Chi phí cũng có thể tăng vì số request, context dài, cache thay đổi hoặc agent gọi lại nhiều lần, chứ không chỉ vì giá của một model. Muốn điều tra đúng, cần chọn cùng phạm vi và biết chính xác mỗi chỉ số đang đếm gì.

Bài học thuộc chương **Quan sát ứng dụng AI**, hướng dẫn dùng Datadog Agent Observability để theo dõi latency, lỗi, token và estimated cost theo model/provider. Nội dung tập trung vào cohort, loại metric, đơn vị, phép tổng hợp và cách đi từ dashboard tới trace, logs, APM khi cần giải thích. Các model A/B, ứng dụng, ngưỡng và số liệu trong bài là ví dụ tự dựng, không phải benchmark hay giá thị trường. Không có model call, query tới tài khoản thật hoặc thay đổi monitor được thực hiện ở đây.

## 1. Một request người dùng có thể tạo nhiều model calls

```mermaid
flowchart LR
    U[Yêu cầu người dùng] --> W[Workflow hoặc agent]
    W --> L1[LLM call: chọn hành động]
    L1 --> R[Retrieval hoặc tool]
    R --> L2[LLM call: tạo câu trả lời]
    L2 -. retry hoặc fallback .-> L3[LLM call bổ sung]
    L2 --> O[Kết quả ứng dụng]
    L3 --> O
```

Đếm model calls trả lời câu hỏi về lần gọi provider. Đếm request ứng dụng trả lời câu hỏi về công việc mà người dùng gửi vào. Một tỷ lệ lỗi hoặc chi phí “mỗi request” không có ý nghĩa rõ nếu chưa chọn mẫu số.

Ví dụ một lượt gọi model A thất bại rồi fallback model B thành công. Có thể ghi nhận một lỗi ở A, một call thành công ở B và một request ứng dụng thành công. Không xóa chi phí hoặc độ trễ của call A chỉ vì câu trả lời cuối đến từ B.

Trong trace, giữ các lần gọi và quan hệ thực thi riêng. Không đồng nhất tất cả bước workflow, tool và model thành một kind rồi gọi tổng span count là số lần inference.

## 2. Định nghĩa cohort trước khi group by model

Cohort tối thiểu cần biết ứng dụng, môi trường, cửa sổ thời gian và loại thao tác. Với latency/lỗi LLM, chọn LLM spans; với trải nghiệm người dùng, dùng thêm dữ liệu root request hoặc workflow phù hợp.

Một bản mô tả tự dựng:

```text
ml_app: lab-model-monitor
env: lab
service: docs-assistant-api
Phạm vi: LLM invocations, giữ cả call thất bại và retry khi có dữ liệu
Phân nhóm chính: model_provider + model_name
So sánh thêm: Version ứng dụng, loại tác vụ, context và streaming khi có dữ liệu
Khoảng thời gian: Cùng cửa sổ và điều kiện traffic đã xác định
```

Giữ provider cùng model name để tránh trộn tên/alias giống nhau từ các đường phục vụ khác nhau. Nếu ứng dụng dùng alias hoặc deployment name, ghi mapping và version thực được biết; không suy định danh chính xác chỉ từ một tên marketing.

Metrics có tập tags được hỗ trợ riêng; mọi tag trên raw span không tự xuất hiện trên mọi metric. Xem [Agent Observability Metrics](https://docs.datadoghq.com/llm_observability/investigate/metrics/). Chỉ group/filter bằng dimension thực sự có dữ liệu ở loại metric đang dùng.

Các trường phục vụ pricing match cũng có thể khác tên model được ứng dụng báo. Khi estimated cost khác kỳ vọng, xem cả nguồn định danh ban đầu và model/provider được khớp giá theo dữ liệu sản phẩm cung cấp, thay vì sửa tên tất cả spans cho giống nhau.

## 3. Kiểm tra dữ liệu trước khi giải thích biểu đồ

Trước khi kết luận model nào chậm hoặc đắt, kiểm tra một vài trace lab đã biết:

- Mỗi model call có đúng một span phù hợp, không bị auto/manual instrumentation ghi trùng.
- Provider/model name được ghi đúng, không trộn production và lab.
- Error, duration và usage thuộc đúng lần gọi, gồm cả retry.
- Streaming call có usage/timing cuối khi integration hỗ trợ và call thực sự hoàn tất.
- Các trường thiếu được giữ là thiếu, không tự điền bằng 0.
- Dữ liệu input/output được thu trong phạm vi cho phép.

Tài liệu SDK mô tả automatic/manual instrumentation và khả năng khác nhau theo ngôn ngữ/phiên bản; xem [Agent Observability SDK Reference](https://docs.datadoghq.com/llm_observability/instrument/sdk/).

Nếu hai lần instrumentation tạo hai LLM spans cho một provider request, tổng calls và tokens có thể tăng trên dashboard mà ứng dụng không hề gọi model thêm. Nếu usage không được trả về sau một stream hủy, chi phí quan sát có thể thiếu chứ không phải rẻ hơn.

Đây là bước xác minh phép đo, không phải lý do bỏ các call fail khỏi báo cáo. Giữ dữ liệu có ý nghĩa với contract và ghi rõ phần không quan sát được.

## 4. Chọn metric theo câu hỏi thống kê

Datadog có metrics vận hành, token và cost với type/đơn vị khác nhau. Những tên chính cần phân biệt:

| Metric | Type | Cách dùng chính |
| --- | --- | --- |
| `ml_obs.span` | Count | Đếm spans trong phạm vi kind đã chọn |
| `ml_obs.span.error` | Count | Đếm spans có lỗi |
| `ml_obs.span.duration` | Distribution | Latency của thao tác, đơn vị giây |
| `ml_obs.span.time_to_first_token` | Distribution | Streaming latency khi có dữ liệu tương ứng |
| `ml_obs.span.llm.total.tokens` | Distribution | Thống kê tổng tokens mỗi LLM span |
| `ml_obs.span.llm.total.cost` | Distribution | Thống kê estimated total cost mỗi span áp dụng |
| `ml_obs.span.llm.tokens` | Count | Cộng token contributions theo loại |
| `ml_obs.span.llm.cost` | Count | Cộng cost contributions theo loại |

Đối chiếu type, tags và phạm vi span trong [Agent Observability Metrics](https://docs.datadoghq.com/llm_observability/investigate/metrics/) và [Cost](https://docs.datadoghq.com/llm_observability/investigate/cost/). Cost có thể gồm các span áp dụng ngoài LLM; không coi mọi tổng cost là chỉ inference nếu scope chưa được chọn.

Distribution phù hợp với câu hỏi “mỗi call tốn trung bình bao nhiêu, p95 bao nhiêu”. Count breakdown phù hợp với câu hỏi “toàn cohort dùng bao nhiêu input/output/cache tokens hoặc cost contributions”.

Không cộng thêm total vào các thành phần đã nằm trong total. Cũng không lấy trung bình các series Count breakdown rồi gọi nó là trung bình chi phí mỗi provider call.

## 5. Latency toàn workflow khác latency model

Định nghĩa ranh giới của từng phép đo:

```text
Request latency: Từ ranh giới nhận tới hoàn tất theo ứng dụng
LLM span duration: Ranh giới lần gọi model được integration đo
TTFT: Tới output đầu của streaming call khi được cung cấp
Tool/retrieval latency: Thao tác hỗ trợ quanh lời gọi model
```

Nếu người dùng chờ 5 giây trong khi model span là 2 giây, phần còn lại có thể gồm queue, auth, retrieval, tool, retry, xử lý output hoặc truyền tới client. Không mặc định đó đều là network latency.

TTFT của model span không tự bằng thời gian người dùng thấy chữ đầu tiên. Trước model có thể đã chờ, còn phía client có thể buffer. Các integration cũng có yêu cầu dữ liệu hợp lệ riêng cho streaming metrics.

So streaming và non-streaming cần cùng mục tiêu đo. Model trả chunk đầu sớm chưa chắc hoàn tất câu trả lời sớm; một call mất nhiều thời gian đầu nhưng tạo output nhanh có thể có tradeoff khác.

Trong waterfall, không cộng toàn bộ span cha/con hoặc các nhánh chạy song song. Tìm đường quyết định thời gian hoàn thành và bước nào tăng so với baseline của cohort.

## 6. Percentile theo model phải đi cùng số mẫu

Một query minh họa cho p95 duration của LLM spans, dùng khi metric có percentile aggregation phù hợp:

```text
p95:ml_obs.span.duration{ml_app:lab-model-monitor,env:lab,span_kind:llm} by {model_provider,model_name}
```

Đây là mẫu để người học kiểm tra trong metric query editor của lab, chưa được chạy trên tài khoản. Đơn vị duration của metric là giây; cấu hình display có thể đổi cách hiển thị sang ms. Ngưỡng monitor cần cùng đơn vị với giá trị thực được đánh giá.

Đặt call volume bên cạnh p50/p95. Một model có vài call không đủ để diễn giải đuôi phân phối như model nhận hàng nghìn call. Nếu chỉ nhìn averages, các request chậm mà người dùng gặp có thể bị che.

Không tính p95 toàn ứng dụng bằng trung bình các p95 theo model, host hoặc cửa sổ con. Muốn percentile chung cần dữ liệu/phép tổng hợp phân phối phù hợp với nhóm chung.

Nếu giảm latency bằng cách đặt timeout ngắn hơn, các call chậm có thể chuyển thành lỗi hoặc mẫu bị thiếu. Xem đồng thời error rate và coverage; không báo cải thiện latency chỉ vì các call chậm nhất không còn kết thúc thành công.

## 7. Error rate cần tử số và mẫu số cùng phạm vi

Đặt A là số LLM spans lỗi và B là tổng LLM spans, cùng ứng dụng, env, thời gian và group labels. Ví dụ hai query Count:

```text
A = sum:ml_obs.span.error{ml_app:lab-model-monitor,env:lab,span_kind:llm} by {model_provider,model_name}.as_count()
B = sum:ml_obs.span{ml_app:lab-model-monitor,env:lab,span_kind:llm} by {model_provider,model_name}.as_count()
```

Tỷ lệ theo cửa sổ quan sát là `100 × tổng A / tổng B` khi B có đủ dữ liệu và lớn hơn 0. Đây là tỷ lệ lỗi calls, không phải tỷ lệ người dùng nhận kết quả thất bại.

Cách `.as_count()` ảnh hưởng thứ tự tổng hợp trong monitor; Datadog có hướng dẫn riêng tại [as_count() in Monitor Evaluations](https://docs.datadoghq.com/monitors/guide/as-count-in-monitor-evaluations/). Kiểm tra evaluation graph theo cấu hình thật thay vì chỉ nhìn hình dạng timeseries của một query.

Ví dụ lab: model A có 3 lỗi trên 100 calls, tỷ lệ là 3%. Nếu ba calls đó được fallback thành công, request success có thể khác. Nếu một request retry A ba lần, ba lỗi calls không đại diện ba người dùng riêng.

Khi không có traffic hoặc không có telemetry, không biến phép chia thiếu dữ liệu thành 0% lỗi. Định nghĩa trạng thái no-data và số mẫu tối thiểu phù hợp với hành trình.

## 8. Phân loại lỗi để biết hành động tiếp theo

Tỷ lệ lỗi theo model cho biết nhóm nào thay đổi, nhưng chưa giải thích tại sao. Dùng trace và trường lỗi thực để phân biệt:

| Nhóm triệu chứng | Điều cần kiểm tra |
| --- | --- |
| Auth/quyền | Credential, scope, tenant và endpoint phục vụ |
| Rate limit/quota | Số calls, mức đồng thời, retry và hạn mức áp dụng |
| Timeout | Ranh giới timeout, thời gian chờ và trạng thái bên provider nếu có |
| Kết nối hoặc stream gián đoạn | Đường mạng, buffering, cancellation và worker/runtime |
| Request không hợp lệ | Schema, context hoặc tham số theo contract model |
| Tool/retrieval lỗi | Phần ngoài model và cách agent xử lý kết quả |
| Output không đạt chất lượng | Tiêu chí đánh giá, dữ liệu nguồn và ngữ nghĩa kết quả |

Nhóm lỗi này là cách tổ chức điều tra, không phải khẳng định mọi integration phát cùng tên field hoặc error code. Đọc dữ liệu thực của SDK và provider đang dùng.

Một refusal theo chính sách không luôn là exception kỹ thuật. Một JSON trả đúng schema cũng có thể chứa kết luận sai. Giữ technical error rate riêng với evaluation failure rate hoặc tỷ lệ từ chối theo contract ứng dụng.

Không giải quyết mọi lỗi bằng cách nới timeout, tăng retries hoặc đổi model. Xác định nơi fail và tác động lên người dùng trước, vì retry có thể tăng cả latency lẫn spend.

## 9. Token totals và breakdown không phải các khoản độc lập để cộng tùy ý

Khi schema cung cấp các thành phần tương ứng, có quan hệ giữa input, output, cache và reasoning. Datadog giải thích chúng trong [Cost: Token Counts](https://docs.datadoghq.com/llm_observability/investigate/cost/).

Một ví dụ số liệu tự dựng theo schema input/output:

```text
Input tokens:                   1.200
  Non-cached input:               700
  Cache-read input:               500
Output tokens:                    300
  Reasoning output nếu báo đủ:    100
  Các output khác:                200
Total tokens:                    1.500
```

Trong ví dụ này, reasoning 100 nằm trong output 300, cache-read 500 nằm trong input 1.200. Không cộng chúng thêm một lần vào total để thành 2.100.

Không cộng các tên alias legacy như prompt/completion với input/output nếu chúng cùng biểu diễn một phần usage. Khi SDK/provider thay schema, đối chiếu mapping thực trước khi nối chuỗi biểu đồ cũ và mới.

Token breakdown có thể thiếu hoặc chỉ biết tổng. Nếu biết 1.200 input nhưng không biết cache category, đó là usage chưa phân loại, không phải chắc chắn cache bằng 0.

Embedding tokens có metric/phạm vi riêng. Không gộp mọi số tokens của embedding với generation rồi gọi đó là average input của LLM call mà không ghi rõ phạm vi.

## 10. Cộng token usage theo model và cache category

Ví dụ query Count breakdown cho input tokens:

```text
sum:ml_obs.span.llm.tokens{ml_app:lab-model-monitor,env:lab,io_type:input} by {model_provider,model_name,input_type}.as_count()
```

Các category và tag phải có trong dữ liệu thực. Đây là query mẫu cho lab; không chứng minh app của người học đã emit metric đó.

Với Count breakdown, dùng tổng contributions để xem usage theo loại. Cách dùng tổng `.as_count()` cho nhóm metric này được Datadog mô tả tại [Cost and Token Breakdowns](https://docs.datadoghq.com/llm_observability/investigate/cost/).

Nếu muốn tổng 24 giờ, cấu hình phép tổng hợp thời gian tương ứng. Một điểm trên timeseries có thể chỉ là count của một rollup bucket; đừng đọc nó như tổng của cả khoảng đang hiển thị.

Đặt cạnh nhau tổng tokens và số LLM calls. Tổng tăng có thể do volume tăng, tokens/call tăng hoặc cả hai. Chỉ giảm tổng bằng cách phục vụ ít request hơn chưa phải tối ưu mỗi yêu cầu.

Ví dụ lab:

```text
Ngày A: 100 calls × 1.000 tokens/call trung bình = 100.000 tokens
Ngày B: 200 calls ×   800 tokens/call trung bình = 160.000 tokens
```

Tổng usage tăng 60%, còn tokens/call giảm 20%. Cần báo cả hai để owner hiểu thay đổi của traffic và hiệu quả từng call.

## 11. Đơn vị cost: nanodollars và USD

Estimated cost metrics của Agent Observability dùng **nanodollars**. Với manual cost annotation theo API/SDK được hỗ trợ, tài liệu yêu cầu giá trị bằng dollar units rồi lưu dưới dạng nanodollars. Xem [Agent Observability Cost](https://docs.datadoghq.com/llm_observability/investigate/cost/).

```text
1 nanodollar = 10^-9 USD
1 USD = 1.000.000.000 nanodollars

Ví dụ số liệu giả:
250.000.000 nanodollars / 1.000.000.000 = 0,25 USD
```

Kiểm tra metric raw và display unit. Nếu widget đã chuyển đơn vị tiền tệ phù hợp, không chia thêm lần nữa. Khi đặt ngưỡng monitor, dùng đơn vị của biểu thức thực được đánh giá, không chỉ ký hiệu nhìn thấy trên một bảng khác.

Không đưa giá trị nanodollars vào một field manual annotation đang yêu cầu dollars. Một nhầm lẫn đơn vị có thể phóng đại hoặc thu nhỏ số liệu hàng tỷ lần mà model không hề thay đổi.

Bài học không cung cấp giá model hiện hành. Các phép đổi đơn vị chỉ giải thích dữ liệu giả và cách đọc phép đo, không phải báo giá hoặc ước lượng hóa đơn tài khoản cụ thể.

## 12. Tổng spend khác trung bình cost mỗi call

Ví dụ query tổng cost contributions của LLM spans theo model và chiều input/output:

```text
sum:ml_obs.span.llm.cost{ml_app:lab-model-monitor,env:lab,span_kind:llm} by {model_provider,model_name,io_type}.as_count()
```

Count metric này dùng để cộng các khoản đóng góp; Distribution total dùng cho thống kê một quan sát tổng trên span áp dụng. Hai đường biểu diễn không phải hai hóa đơn để cộng vào nhau. Xem [Choose Between Total and Breakdown Metrics](https://docs.datadoghq.com/llm_observability/investigate/cost/).

Ba câu hỏi khác nhau:

| Câu hỏi | Cần chọn |
| --- | --- |
| Mỗi model tạo bao nhiêu estimated spend trong cửa sổ? | Tổng cost của calls thuộc model đó |
| Mỗi call có cost trung bình hoặc p95 ra sao? | Per-span statistics của cohort đúng |
| Một nhiệm vụ hoàn thành tốn bao nhiêu? | Cost cả đường xử lý chia số nhiệm vụ hoàn thành |

Nếu cost chỉ có cho một phần calls, lấy tổng cost đã biết chia toàn bộ calls có thể tạo average thấp giả. Theo dõi coverage và định nghĩa rõ trung bình của nhóm có estimate đầy đủ hay một phép báo cáo khác.

Khi đọc total-cost Distribution, kiểm tra kinds được metric bao phủ và filters thực sự hỗ trợ. Không dùng một tag không có trên Distribution để loại embedding/tool rồi tưởng đã chọn đúng LLM cohort. Count cost metric hỗ trợ phạm vi riêng theo bảng tags hiện hành.

Nếu tăng traffic model A hai lần mà cost/call giữ nguyên, tổng spend sẽ tăng ngay cả khi không có hồi quy prompt. Ngược lại, tổng spend ổn định có thể che việc call ít hơn nhưng mỗi call đắt hơn.

## 13. Cache, reasoning và modality cần được diễn giải đúng

Cache có thể làm quan hệ giữa tokens và tiền không còn tỷ lệ đơn giản. Hai model hoặc hai thời điểm có cùng tổng input tokens nhưng tỷ lệ cache-read/cache-write khác nhau có thể có estimated cost khác.

Dùng breakdown thực khi provider/integration cung cấp. Nếu chỉ biết total input, đừng tự điền một cache-hit ratio mong muốn. Khi dữ liệu chỉ có `unknown` ở category, giữ nó trong báo cáo về độ đầy đủ thay vì loại bỏ khỏi tổng mà không giải thích.

Reasoning/output, text/audio/image hoặc các tool charges cũng có thể có cách phân loại và giá khác theo schema. Không áp một đơn giá output duy nhất cho mọi thành phần nếu mô hình cost của dữ liệu không định nghĩa như vậy.

Khi dùng giá hợp đồng, model tự host hoặc provider chưa được bảng giá tự động bao phủ, owner cần xác định cách cung cấp/đối soát giá trị theo khả năng được hỗ trợ. Giá ước tính theo public pricing không tự trở thành giá thanh toán sau mọi khoản giảm trừ.

Nếu cung cấp cost thủ công một phần, tổng và các component do hệ thống ước tính có thể không khớp. Kiểm tra nguồn `auto`/`user` và cách tính đã cấu hình, không sửa token để ép chúng bằng một tổng mong muốn.

Cũng không coi cost của model tự host là toàn bộ chi phí hạ tầng: GPU, lưu trữ, network và mức sử dụng capacity có phép đo khác. Báo rõ phần cost đang được biểu diễn.

## 14. Chi phí bằng 0 khác estimate không khả dụng

Một call có giá hợp lệ bằng 0 khác với call không có usage hoặc không khớp được giá. Bỏ các điểm không có estimate khỏi bảng top models có thể làm nhóm model ít dữ liệu trông rẻ hơn một cách sai lệch.

Nếu dùng AI Gateway, Datadog có metric pricing coverage `ml_obs.span.llm.pricing.count` với các trạng thái như `complete`, `partial`, `inconsistent`, `unavailable`. Khả năng này có phạm vi AI Gateway; không mặc định mọi đường SDK đều tạo metric đó. Xem [Agent Observability Metrics](https://docs.datadoghq.com/llm_observability/investigate/metrics/).

Với đường thu thập khác, lập phép kiểm tra độ đầy đủ phù hợp từ dữ liệu đang có: model/provider có được nhận diện, usage có hiện diện và estimate có nguồn rõ không. Không bịa một metric coverage chuẩn cho những gì app chưa emit.

Ví dụ, một model mới có 1.000 calls nhưng chỉ 200 calls có cost estimate. Bảng spend từ 200 mẫu không đủ để kết luận nó tiết kiệm hơn model khác có 100% coverage, nếu chưa phân tích phần thiếu.

Các stream bị hủy, lỗi trước khi nhận usage cuối hoặc custom model alias có thể tạo dữ liệu thiếu. Khoanh nguyên nhân bằng trace/instrumentation trước khi đổi model chỉ vì một biểu đồ tiền thấp.

## 15. Chi phí mỗi nhiệm vụ hoàn thành phải tính cả retry và fallback

Model call cost trả lời về từng invocation; sản phẩm còn cần hiểu cost của việc phục vụ người dùng. Một công thức logic tự dựng:

```text
Estimated cost mỗi nhiệm vụ hoàn thành
  = estimated cost của các calls thuộc tập nhiệm vụ được chọn,
    gồm attempts thất bại và fallback liên quan
    / số nhiệm vụ hoàn thành trong chính tập đó
```

Cần định nghĩa nhiệm vụ và thành công bằng dữ liệu ứng dụng/evaluation phù hợp. Không dùng tổng LLM spans làm mẫu số nếu mỗi nhiệm vụ có số calls khác nhau.

Ví dụ model A có call rẻ hơn nhưng thường cần nhiều vòng đọc tool output. Model B có cost/call cao hơn nhưng hoàn thành với ít calls hơn. Chỉ nhìn bảng average cost/call không đủ chọn cấu hình hiệu quả cho hành trình.

Giữ chi phí từ nhiệm vụ thất bại trong một báo cáo riêng hoặc trong mẫu số được định nghĩa rõ theo mục tiêu. Không bỏ toàn bộ failure khỏi numerator rồi gọi đó là chi phí thực để vận hành sản phẩm.

Số nhiệm vụ hoàn thành còn cần chất lượng tối thiểu. Một output bất kỳ không nên được tính là success chỉ để làm cost/success đẹp hơn. Đối chiếu rubric và số tương tác thực sự được đánh giá.

## 16. So sánh model công bằng khi traffic mix thay đổi

Bảng sau dùng số liệu giả để minh họa, không đại diện model có thật:

| Nhóm tác vụ | Model A: số calls | A: latency trung bình | Model B: số calls | B: latency trung bình |
| --- | ---: | ---: | ---: | ---: |
| Ngắn | 90 | 1,0 giây | 20 | 0,8 giây |
| Dài | 10 | 4,0 giây | 80 | 3,2 giây |

Trong từng nhóm, B nhanh hơn 20%. Nhưng trung bình gộp theo traffic quan sát:

```text
A = (90 × 1,0 + 10 × 4,0) / 100 = 1,30 giây
B = (20 × 0,8 + 80 × 3,2) / 100 = 2,72 giây
```

Chỉ đọc số gộp sẽ dễ kết luận B chậm hơn, trong khi B đang phục vụ nhiều tác vụ dài hơn. Cần so trong cohort tương đương hoặc chuẩn hóa trọng số theo mục tiêu đánh giá.

Với cost cũng vậy: context length, output length, cache ratio, task complexity và chất lượng yêu cầu có thể khác. Không chọn model chỉ theo một leaderboard gộp tất cả workload.

Khi so phiên bản, ghi cửa sổ rollout, tỷ lệ traffic và tiêu chí phân luồng. Nếu model A chỉ nhận câu dễ còn B nhận fallback khó, đó không phải phép thử trực tiếp cùng nhiệm vụ.

Các số trung bình trong ví dụ không cho phép suy ra p95. Để so đuôi latency vẫn cần phân phối và số mẫu của đúng cohort.

## 17. Tình huống: tokens và cost tăng sau đổi prompt

Giả sử một release lab giữ model/provider và số calls/request gần như cũ, nhưng input tokens/call tăng rõ. Trace mẫu cho thấy context đưa vào model chứa nhiều đoạn tài liệu hơn và lặp lại lịch sử trước mỗi lần gọi.

Điều tra theo các bước:

1. Xác nhận cohort và định danh model vẫn tương đương giữa hai cửa sổ.
2. So volume, số calls/request, input/output tokens/call và cache categories.
3. Mở các trace đại diện để xem prompt/context metadata được phép thu.
4. Đối chiếu version prompt, retrieval và ứng dụng.
5. Kiểm tra estimated cost coverage và nguồn giá có thay đổi không.

Không quy toàn bộ tăng spend cho giá model khi volume và context chưa được tách. Cũng không cắt số tài liệu retrieval ngay chỉ vì tokens tăng: cần kiểm tra tài liệu nào giúp chất lượng và đoạn nào dư thừa.

Một thử nghiệm có thể giới hạn context hoặc thay cách chọn tài liệu trong lab, giữ bộ câu hỏi và tiêu chí chất lượng cố định. Đo lại tokens, latency, cost và mức đạt câu trả lời có nguồn.

Nếu output ngắn đi nhưng trả lời thiếu yêu cầu, giảm cost chưa đủ là cải tiến. Nếu cache tốt hơn, tổng tokens không giảm tương ứng với tiền cũng có thể là kết quả phù hợp cần giải thích.

## 18. Sampling và retention không thay cho kiểm tra coverage

SDK Agent Observability có trace sampling; tài liệu hiện hành mô tả trace không được chọn bị bỏ sau ingestion, nên operational metrics vẫn dựa trên traffic đã instrument theo cơ chế đó. Sampling này khác APM sampling. Xem [SDK Reference: Trace Sampling](https://docs.datadoghq.com/llm_observability/instrument/sdk/).

Điều này không chứng minh mọi request của ứng dụng đều đã instrument hoặc được gửi thành công. Thiếu integration, usage không báo, pipeline lỗi hay dữ liệu bị lọc vẫn tạo khoảng trống cần xác định.

Cũng không suy rằng giảm trace retention/sample rate sẽ giảm cùng tỷ lệ model spend hoặc ingestion billing. Model đã được gọi theo luồng ứng dụng; chính sách giữ telemetry là một lớp khác.

Aggregate metrics và raw spans có vòng đời lưu trữ khác nhau. Biểu đồ dài hạn có thể còn dữ liệu trong khi raw traces để đọc chi tiết đã hết hạn; xem [Agent Observability Data Governance](https://docs.datadoghq.com/llm_observability/data_governance/).

Khi dashboard thay đổi sau nâng SDK, kiểm tra schema, tags, timing và cách tính usage trước khi kết luận ứng dụng hồi quy. Ghi version instrumentation như một yếu tố của phép đo, không chỉ version prompt/model.

## 19. Thiết kế dashboard và monitor theo hành động

Một dashboard theo model nên đặt cạnh nhau các nhóm sau:

| Nhóm | Nội dung cần đọc cùng nhau |
| --- | --- |
| Volume | LLM calls và request/nhiệm vụ theo định nghĩa ứng dụng |
| Latency | p50/p95 phù hợp, TTFT khi có dữ liệu, số mẫu |
| Errors | Tỷ lệ calls lỗi, loại triệu chứng và retry/fallback |
| Tokens | Tổng, phân phối mỗi call, input/output và cache/unknown |
| Estimated cost | Tổng theo model, cost/call, nguồn và coverage |
| Kết quả | Nhiệm vụ đạt mục tiêu và nhóm được đánh giá |

Dùng cùng time window, env và ml_app cho các biểu đồ cần so. Ghi đơn vị trên widget và mô tả sample/coverage để người trực ca không phải đoán.

Monitor có thể phát hiện p95 vượt ngân sách, error rate tăng, tokens/call tăng hoặc spend trong cửa sổ vượt mức đã thống nhất. Cần chọn threshold từ contract và baseline, cùng điều kiện volume/no-data phù hợp.

Datadog cho phép monitor theo cửa sổ và phép tổng hợp tương ứng; xem [Configure Monitors](https://docs.datadoghq.com/monitors/configuration/). Tổng cost trong cửa sổ, cost rate và forecast là các câu hỏi khác nhau, không dùng chung một con số threshold mà bỏ qua đơn vị thời gian.

Thông báo cần nêu model/provider, cohort, khoảng thời gian, điều kiện không đạt và owner. Từ alert, mở trace đại diện và đối chiếu APM/logs khi có dữ liệu; không tự đổi model hoặc tăng quyền tool chỉ từ một cảnh báo.

Nếu cần minimum calls cùng error rate để giảm nhiễu, thiết kế điều kiện bằng khả năng monitor/query hiện có và kiểm chứng evaluation. Không viết một ngưỡng tỷ lệ đẹp trên mẫu số gần 0 rồi coi đó là cảnh báo tin cậy.

## 20. Cost của ứng dụng và cost quan sát là hai báo cáo riêng

Model spend có thể được ước tính từ provider usage/rates, còn chi phí vận hành đầy đủ có thể gồm tool, retrieval, hạ tầng và các khoản ngoài bảng estimate đang xem. Cost quan sát trên Datadog có chính sách riêng về dữ liệu và sản phẩm.

Tài liệu Agent Observability hiện hành nêu đơn vị tính sản phẩm theo LLM spans ingested; xem [Agent Observability Overview](https://docs.datadoghq.com/llm_observability/). Một workflow nhiều model calls có thể sinh nhiều LLM spans, không phải một lượt user luôn tương đương một đơn vị model call.

Giữ owner và mục tiêu cho độ phủ telemetry. Chỉ lưu input/output khi cần và được phép; quản lý quyền, redaction và retention theo dữ liệu. Không đưa API key, raw prompt nhạy cảm hoặc user ID duy nhất vào tags để tiện phân nhóm chi phí.

Tên model và nhãn cohort nên ổn định. Một tag chứa toàn câu hỏi hoặc resource ID của từng request làm báo cáo khó dùng và có thể mở rộng dữ liệu không cần thiết.

Đối với dữ liệu tự host hoặc giá nội bộ, nêu rõ estimated cost bao gồm gì. Không trộn một model có full provider estimate với một model chỉ có GPU cost allocation một phần rồi xếp hạng như hai tổng chi phí tương đương.

## 21. Thực hành lab với model giả hoặc lưu lượng nhỏ

Các bước dưới đây để học viên tự làm trên lab có quyền sử dụng, không phải kết quả đã thực thi. Nếu dùng dữ liệu mô phỏng, gắn nhãn rõ và không gọi số liệu giả là benchmark của model thật.

1. **Định nghĩa cohort.** Chọn ml_app/env, LLM spans, provider/model names và một loại nhiệm vụ. Ghi mục tiêu latency/lỗi/usage/cost cùng mẫu số.
2. **Kiểm tra trace đầu vào.** Dùng vài request lab đã biết để xác nhận đúng số calls, duration, error, model tags và usage thực. Nếu mock, giữ phần mock riêng với dữ liệu thật.
3. **Tạo nhóm query vận hành.** Áp dụng mẫu p95 và count errors/calls trong phạm vi tags được hỗ trợ. Đối chiếu đơn vị, số mẫu và cách monitor tổng hợp cửa sổ.
4. **Tạo query tokens/cost.** Phân biệt Count breakdown với total Distribution, group theo model/provider, kiểm tra unknown và chuyển nanodollars đúng một lần.
5. **So một mẫu tính tay.** Dùng bộ số giả có input/cache/output/reasoning như bài để phát hiện double-count. Không sửa dữ liệu thật để khớp một tổng mong muốn.
6. **Tạo thay đổi có kiểm soát.** Ví dụ context dài hơn hoặc có thêm một retry mô phỏng, rồi dự đoán volume, latency và cost trước khi xem kết quả. Chỉ dùng cơ chế lab được chuẩn bị, không gây lỗi provider thật.
7. **Kiểm tra traffic mix.** Tính ví dụ model A/B theo nhóm ngắn/dài; giải thích vì sao số gộp có thể gây kết luận sai. Giữ quality criteria khi so cấu hình ứng dụng.
8. **Bàn giao.** Ghi các query, đơn vị, coverage, trace mẫu và phần đã kiểm chứng. Thu hồi cấu hình/lịch thử không giữ lại theo thỏa thuận.

Nếu chưa có pricing/usage cho một model lab, báo phần cost chưa xác minh thay vì nhập 0. Nếu không có đủ samples cho p95, ghi giới hạn và dùng quan sát phù hợp với quy mô hiện có.

Tiêu chí đạt là giải thích được vì sao một model/cohort có chỉ số thay đổi, phép tổng hợp nào tạo con số đó và điều gì chưa thể kết luận. Một bảng top models riêng lẻ chưa chứng minh lựa chọn tối ưu cho sản phẩm.

## 22. Mẫu bàn giao theo dõi theo model

```text
Phạm vi:
  ml_app, env, service, time window:
  Span kind và nhiệm vụ/cohort:
  Model/provider, alias hoặc pricing match đã biết:
  Version ứng dụng/prompt/retrieval/instrumentation:

Phép đo:
  Calls, request và định nghĩa success:
  Latency distribution/TTFT, đơn vị và số mẫu:
  Error numerator/denominator cùng retry/fallback:
  Token total/breakdown và phần unknown:
  Cost total/per-call, nguồn estimate và đơn vị:

Truy vấn:
  Metric type, filters, group labels:
  Time aggregation/rollup và display conversion:
  Điều kiện no-data, coverage và volume:

Bằng chứng:
  Trace/request đại diện cùng APM/logs nếu có:
  Thay đổi đã quan sát và các giả thuyết:
  Traffic mix hoặc dữ liệu thiếu cần giữ riêng:
  Quality criteria và nhóm đã được đánh giá:

Vận hành:
  Owner, ngân sách/threshold đã thống nhất:
  Sampling/retention và dữ liệu được phép thu:
  Phần đã chạy thật, mock và phần mới thiết kế:
  Thử nghiệm tiếp theo và cách thu hồi:
```

Giữ latency, lỗi, token và cost trong cùng bối cảnh model/provider và nhiệm vụ. Chọn đúng metric type, đơn vị, mẫu số và coverage giúp phân biệt volume tăng với hiệu quả giảm, lỗi model với kết quả người dùng và estimated spend với chi phí đầy đủ. Từ đó, đội vận hành có thể điều tra thay đổi bằng trace và thử nghiệm có kiểm soát thay vì chọn model chỉ theo một số gộp.
