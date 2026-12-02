# Đánh giá hiệu năng với tải thực tế và dữ liệu đại diện

Đánh giá hiệu năng của ứng dụng Spring AI cần mô phỏng cách người dùng thật sử dụng hệ thống và dùng dữ liệu có đặc điểm gần với dữ liệu vận hành. Một bài thử chỉ gửi cùng một prompt ngắn hàng trăm lần có thể cho thấy khả năng xử lý request cơ bản, nhưng không phản ánh đầy đủ tác động của prompt dài, lịch sử hội thoại, RAG, tool calling, streaming, giới hạn provider, chi phí token và độ biến động của đầu ra.

Mục tiêu không chỉ là tìm request nhanh nhất. Benchmark cần cho biết hệ thống đáp ứng được bao nhiêu người dùng đồng thời, độ trễ ở các phân vị, tỷ lệ lỗi, chi phí trên mỗi tác vụ và chất lượng câu trả lời khi tải tăng. Bài này trình bày cách xây dựng workload đại diện, chuẩn bị dữ liệu an toàn, chạy thử có kiểm soát và phân tích kết quả để đưa ra quyết định triển khai.

## 1. Xác định câu hỏi benchmark cần trả lời

Trước khi chọn công cụ, hãy viết rõ quyết định mà benchmark sẽ hỗ trợ. Ví dụ:

- Hệ thống có đáp ứng 40 request AI mỗi giây ở p95 dưới ngưỡng sản phẩm không?
- Khi có 100 phiên chat đồng thời, TTFT và tỷ lệ stream bị ngắt thay đổi ra sao?
- RAG làm tăng latency và token usage bao nhiêu so với chat không truy xuất?
- Provider A và B khác nhau thế nào về chất lượng, tốc độ, chi phí và tỷ lệ lỗi trên cùng workload?
- Giới hạn concurrency nào giúp giữ tỷ lệ HTTP 429 trong mức chấp nhận được?
- Một thay đổi prompt hoặc model mới có làm tăng chất lượng đủ để bù cho chi phí và độ trễ không?

Mỗi câu hỏi cần có tiêu chí chấp nhận cụ thể. Không nên kết luận “nhanh” hoặc “ổn định” chỉ dựa trên cảm nhận. Chỉ số cần gắn với mục tiêu dịch vụ (SLO), ngân sách chi phí và chất lượng nghiệp vụ.

Một mục tiêu benchmark nên mô tả ít nhất:

| Thành phần | Ví dụ |
|---|---|
| Use case | Trợ lý trả lời câu hỏi dựa trên tài liệu nội bộ |
| Tải mục tiêu | 20 request/giây trong 15 phút |
| Độ đồng thời | 50–100 phiên, tùy thời gian phản hồi |
| SLO latency | p95 end-to-end dưới 8 giây |
| SLO streaming | p95 TTFT dưới 2 giây |
| SLO lỗi | Tỷ lệ lỗi kỹ thuật dưới 1% |
| Chất lượng | Điểm đánh giá đạt ngưỡng do nhóm nghiệp vụ xác định |
| Chi phí | Chi phí trung bình trên một tác vụ nằm trong ngân sách |

Các con số trong bảng chỉ minh họa. Hãy dùng yêu cầu thực tế của sản phẩm, hợp đồng provider và năng lực hạ tầng để đặt ngưỡng.

## 2. Mô hình hóa workload thực tế

Workload là cách người dùng tạo request theo thời gian. Với ứng dụng AI, không nên xem mọi request là giống nhau. Một hệ thống có thể nhận nhiều câu hỏi ngắn, một tỷ lệ câu hỏi cần RAG, một số yêu cầu sinh JSON, và một số phiên hội thoại dài có nhiều lượt gọi model.

Hãy xây dựng workload mix từ telemetry hoặc yêu cầu sản phẩm:

| Nhóm tác vụ | Tỷ trọng minh họa | Đặc điểm |
|---|---:|---|
| Chat ngắn | 45% | Prompt và output ngắn, ít ngữ cảnh |
| Chat nhiều lượt | 20% | Có lịch sử hội thoại và context tăng dần |
| RAG | 20% | Truy xuất vector, ghép context và gọi model |
| Structured output | 8% | Yêu cầu JSON hoặc object có schema |
| Tool calling | 5% | Model yêu cầu một hoặc nhiều tool |
| Tác vụ đa phương thức | 2% | Ảnh hoặc audio, thường có payload lớn hơn |

Tỷ trọng cần được đo hoặc ước lượng có căn cứ. Nếu sản phẩm chưa có traffic, hãy tạo giả thuyết workload cùng nhóm sản phẩm, sau đó chạy nhiều kịch bản và ghi rõ giả định.

Ngoài loại tác vụ, cần mô tả phân phối độ dài:

- Prompt ngắn, trung bình và dài.
- Lịch sử hội thoại có số lượt khác nhau.
- Số đoạn RAG được truy xuất và độ dài từng đoạn.
- Output ngắn, trung bình và dài.
- Số tool call trên một tác vụ.
- Kích thước file ảnh/audio nếu có.

Tránh dùng duy nhất giá trị trung bình. Hai workload có cùng prompt length trung bình nhưng một workload có nhiều prompt rất dài sẽ tạo áp lực context, prefill và memory khác nhau.

## 3. Chuẩn bị dữ liệu đại diện và an toàn

Dữ liệu benchmark phải phản ánh cấu trúc, độ dài, ngôn ngữ và độ khó của dữ liệu thật nhưng không làm lộ thông tin cá nhân hoặc bí mật.

Nguồn dữ liệu có thể gồm:

1. Bộ câu hỏi do nhóm sản phẩm và nghiệp vụ xây dựng.
2. Bản sao đã ẩn danh hoặc pseudonymize từ các tình huống vận hành được phép sử dụng.
3. Dữ liệu tổng hợp có cùng phân phối độ dài, chủ đề và cấu trúc.
4. Tài liệu mẫu được phê duyệt để kiểm thử RAG.
5. Bộ input biên như prompt rất dài, Unicode, câu hỏi mơ hồ và dữ liệu thiếu.

Không sao chép log production nguyên trạng sang môi trường benchmark. Trước khi dùng dữ liệu, loại bỏ hoặc thay thế tên, email, số điện thoại, địa chỉ, mã tài khoản, token, nội dung hợp đồng và các định danh khác. Pseudonymization vẫn có thể là dữ liệu cá nhân nếu còn bảng ánh xạ; phải tuân thủ chính sách truy cập và retention tương ứng.

Một bộ dữ liệu đại diện nên có metadata phục vụ phân nhóm:

| Trường | Mục đích |
|---|---|
| caseId | Mã test không chứa thông tin người dùng |
| useCase | chat, RAG, structured output, tool hoặc multimodal |
| promptLengthBucket | Nhóm độ dài prompt |
| expectedOutputBucket | Nhóm độ dài đầu ra mong đợi |
| language | Ngôn ngữ hoặc tổ hợp ngôn ngữ |
| complexity | Độ phức tạp do nhóm đánh giá gán |
| expectedFacts | Các dữ kiện cần có trong câu trả lời |
| expectedBehavior | Hành vi cần có, ví dụ hỏi lại hoặc từ chối |

Không đưa expectedFacts hoặc đáp án chuẩn vào prompt gửi model. Đây là dữ liệu chỉ dành cho bộ đánh giá chất lượng sau khi có response.

## 4. Tạo tập dữ liệu kiểm thử có thể tái sử dụng

Một case nên lưu input và kỳ vọng ở định dạng có phiên bản. Ví dụ:

~~~json
{
  "caseId": "rag-vn-014",
  "useCase": "rag",
  "language": "vi",
  "prompt": "Chính sách đổi trả áp dụng trong bao lâu?",
  "contextSet": "returns-policy-v3",
  "expectedFacts": [
    "Thời hạn đổi trả là 14 ngày",
    "Sản phẩm phải còn nguyên trạng"
  ],
  "expectedBehavior": "answer_with_citations"
}
~~~

Đây là record minh họa. Dataset thực tế nên tách prompt, tài liệu truy xuất, kỳ vọng và nhãn đánh giá thành các phần có quyền truy cập phù hợp. Với RAG, cần cố định snapshot tài liệu hoặc index để so sánh các lần chạy công bằng; nếu nội dung index thay đổi giữa hai benchmark thì khác biệt kết quả có thể đến từ dữ liệu chứ không phải model.

Gắn phiên bản cho:

- Dataset và từng case.
- System prompt và prompt template.
- Model ID, provider và cấu hình model options.
- Bộ tài liệu/vector index và embedding model.
- Tool schema và phiên bản service nghiệp vụ.
- Phiên bản ứng dụng và cấu hình hạ tầng.

Khi một thành phần thay đổi, ghi lại version mới. Nhờ vậy, có thể giải thích vì sao latency, chất lượng hoặc chi phí thay đổi.

## 5. Chuẩn bị môi trường benchmark

Benchmark cần gần với môi trường triển khai dự kiến. Nếu chạy trên laptop với một model mock, kết quả không thể đại diện cho provider từ xa. Nếu dùng staging, cần biết staging khác production ở đâu.

Ghi lại cấu hình:

| Lớp | Thông tin cần lưu |
|---|---|
| Ứng dụng | Commit/version, JVM, heap, CPU, memory, replica count |
| Spring AI | Version, provider starter, model và options |
| Mạng | Region, DNS, proxy, TLS, gateway và connection pool |
| Provider | Endpoint/region, quota, tier, model ID |
| RAG | Vector store, index size, embedding model, retrieval settings |
| Database/cache | Loại dịch vụ, kích thước, connection pool, cache policy |
| Observability | Metrics, tracing, log level và sampling |
| Dataset | Version, số case, phân phối độ dài và tỷ trọng tác vụ |

Không bật debug logging toàn bộ prompt/response trong benchmark tải cao nếu production không bật như vậy. Logging chi tiết có thể làm thay đổi CPU, I/O và latency, đồng thời tạo rủi ro lộ dữ liệu.

## 6. Kiểm soát những biến ảnh hưởng kết quả

Kết quả model phụ thuộc nhiều yếu tố ngoài code ứng dụng:

- Model ID và phiên bản model.
- Provider region và tải dịch vụ tại thời điểm thử.
- Prompt length, output limit và model options.
- Số token đầu vào/đầu ra.
- Cache hit/miss và trạng thái warm/cold.
- RAG retrieval latency và số đoạn context.
- Tool latency và số vòng tool calling.
- Rate limit, quota và concurrency.
- Mạng giữa ứng dụng với provider.

Khi so sánh hai cấu hình, giữ các biến khác tương đương. Ví dụ, so sánh hai provider cần dùng cùng dataset, prompt template, output limit và tiêu chí đánh giá. Nếu provider không hỗ trợ cùng tính năng hoặc model khác nhau, ghi rõ khác biệt thay vì coi đây là phép so sánh tuyệt đối.

Với model không tất định, không mong đợi output giống hệt giữa các lần chạy. Có thể cố định temperature và các option hỗ trợ, nhưng điều đó không bảo đảm kết quả hoàn toàn giống nhau. Đánh giá chất lượng bằng tiêu chí nghiệp vụ hoặc rubric, không chỉ so sánh chuỗi.

## 7. Thiết kế các giai đoạn chạy tải

Một bài benchmark có kiểm soát thường gồm các giai đoạn:

~~~mermaid
flowchart LR
    A[Sanity check] --> B[Warm-up]
    B --> C[Baseline]
    C --> D[Ramp-up]
    D --> E[Sustained load]
    E --> F[Spike]
    F --> G[Recovery]
    G --> H[Analysis]
~~~

| Giai đoạn | Mục tiêu |
|---|---|
| Sanity check | Xác minh endpoint, auth, dataset và metric hoạt động |
| Warm-up | Làm nóng JVM, connection pool, cache và model/provider nếu phù hợp |
| Baseline | Đo tải thấp để biết mức latency và resource ban đầu |
| Ramp-up | Tăng dần concurrency hoặc arrival rate để quan sát điểm bão hòa |
| Sustained load | Giữ tải mục tiêu đủ lâu để phát hiện suy giảm theo thời gian |
| Spike | Tăng tải nhanh để quan sát phản ứng trước đột biến |
| Recovery | Giảm tải và kiểm tra hệ thống có trở lại bình thường không |
| Analysis | Đối chiếu metric, log, trace, chi phí và chất lượng |

Warm-up không nên bị gộp vào kết quả steady-state nếu mục tiêu là đo hiệu năng sau khi hệ thống ổn định. Ngược lại, nếu sản phẩm có traffic lạnh hoặc autoscaling từ zero, cold-start phải là một kịch bản riêng.

## 8. Concurrency và arrival rate là hai kiểu tải khác nhau

**Closed workload** giữ một số người dùng/virtual users hoạt động; mỗi người gửi request tiếp theo sau khi request trước hoàn tất hoặc sau think time. Khi hệ thống chậm, tốc độ tạo request cũng tự giảm.

**Open workload** tạo request theo arrival rate đã định, ví dụ 10 request/giây bất kể response mất bao lâu. Đây là cách hữu ích để mô phỏng lưu lượng đến từ người dùng hoặc hệ thống khác. Khi ứng dụng không theo kịp, hàng đợi và latency có thể tăng rõ rệt.

Không nên chỉ báo cáo “100 users” mà thiếu thông tin về request rate, think time và thời gian phản hồi. Cùng 100 virtual users có thể tạo tải rất khác nhau tùy latency và cách kịch bản sinh request.

Một mô tả workload nên ghi:

- Virtual users hoặc số phiên đồng thời.
- Arrival rate mục tiêu.
- Think time giữa các lượt chat.
- Số lượt trong một conversation.
- Tỷ lệ tác vụ streaming/non-streaming.
- Thời gian ramp-up và sustained duration.

## 9. Kịch bản benchmark riêng cho Spring AI

Nên tách kịch bản để biết thành phần nào tạo bottleneck:

| Kịch bản | Thành phần cần quan sát |
|---|---|
| ChatModel trực tiếp | Provider latency, token usage, network |
| ChatClient với prompt template | Prompt assembly, advisor/filter và model call |
| Multi-turn conversation | Lịch sử, token growth và context window |
| RAG | Query embedding, vector search, context assembly và model |
| Structured output | Model latency, parsing/conversion và validation |
| Tool calling | Số vòng model, callback latency và downstream services |
| Streaming | TTFT, inter-chunk latency, total duration, cancel |
| Multimodal | Upload, file processing, payload size và provider capability |

Không nên trộn tất cả use case thành một số tổng hợp duy nhất ngay từ đầu. Một bài test hỗn hợp có ích để kiểm tra hệ thống end-to-end, nhưng các bài test thành phần giúp giải thích nguyên nhân.

## 10. Chọn chỉ số đo phù hợp

### Latency

- **TTFT:** thời gian từ mốc bắt đầu đã định nghĩa đến chunk nội dung đầu tiên.
- **Total latency:** thời gian đến khi toàn bộ response/stream hoàn tất.
- **Application latency:** thời gian ở backend, có thể bao gồm validation, retrieval và prompt assembly.
- **Provider latency:** thời gian từ lúc gửi request provider đến lúc nhận response theo ranh giới client đã chọn.
- **Inter-chunk latency:** khoảng cách giữa các chunk nội dung.

Phải ghi rõ ranh giới đo. TTFT ở backend khác với thời gian người dùng nhìn thấy text ở trình duyệt; total latency của model call cũng khác end-to-end latency của use case.

### Throughput và concurrency

- Request/second (RPS).
- Successful requests/second.
- Số stream đang mở.
- Output tokens/second nếu có token count đáng tin cậy.
- Số tool calls và số model calls trên một use case.

Đừng dùng số chunk/giây làm token throughput nếu adapter có thể gom nhiều token vào một chunk.

### Reliability

- Tỷ lệ HTTP 4xx/5xx.
- Provider error, timeout, 429 và retry exhaustion.
- Stream bị cancel hoặc kết thúc bất thường.
- Tỷ lệ output rỗng hoặc parse thất bại.
- Tỷ lệ tool call thất bại.

Phân biệt lỗi do input không hợp lệ với lỗi kỹ thuật. Không tính mọi HTTP 4xx vào cùng một error rate mà không giải thích.

### Cost và quality

- Input/output token usage.
- Chi phí trên request và trên tác vụ hoàn tất.
- Tỷ lệ câu trả lời đạt rubric.
- Tỷ lệ factual error, unsupported claim hoặc thiếu citation.
- Tỷ lệ structured output hợp lệ.
- Tỷ lệ tool được chọn đúng và kết quả nghiệp vụ đúng.

Một model có latency thấp nhưng chất lượng kém hoặc cần nhiều lần gọi bổ sung có thể có tổng chi phí trên tác vụ thành công cao hơn.

## 11. Dùng percentile thay vì chỉ báo cáo trung bình

Latency AI thường có phân phối lệch và đuôi dài. Trung bình có thể che giấu nhóm request rất chậm.

| Chỉ số | Cách đọc |
|---|---|
| p50 | Trung vị; một nửa request nhanh hơn hoặc bằng giá trị này |
| p90 | 90% request hoàn tất trong hoặc trước thời gian này |
| p95 | Phù hợp để theo dõi trải nghiệm phần lớn người dùng |
| p99 | Cho thấy tail latency và các trường hợp rất chậm |
| max | Hữu ích để tìm outlier, nhưng nhạy với một sự kiện đơn lẻ |

Ghi p50/p90/p95/p99 cho TTFT và total latency, đồng thời tách theo use case, provider, model và nhóm độ dài. Không cộng percentile của từng giai đoạn để suy ra percentile end-to-end; hãy đo trực tiếp duration end-to-end trên từng request rồi tính percentile từ tập mẫu tương ứng.

## 12. Đo ở nhiều tầng để tìm bottleneck

Một request AI có thể gồm các giai đoạn:

~~~mermaid
flowchart TD
    A[HTTP request] --> B[Auth và validation]
    B --> C[Retrieval / tool preparation]
    C --> D[Prompt assembly]
    D --> E[Provider queue và inference]
    E --> F[Response parse / mapping]
    F --> G[HTTP response / stream]
~~~

Ghi timestamp hoặc span cho các giai đoạn quan trọng. Ví dụ:

- Request accepted.
- Retrieval started/completed.
- Prompt ready.
- Provider call started.
- First content received.
- Provider stream completed.
- Response sent/completed.

Dùng correlation ID để nối trace của backend với log provider nếu provider cung cấp request ID. Không trừ timestamp từ hai máy nếu đồng hồ không đồng bộ; tính duration bằng đồng hồ đơn điệu ở từng tiến trình.

Nếu TTFT tăng nhưng provider latency không đổi, bottleneck có thể nằm ở retrieval hoặc prompt preparation. Nếu provider latency tăng, kiểm tra model, region, quota và tải provider. Nếu backend nhận chunk sớm nhưng browser nhận chậm, kiểm tra proxy buffering, mạng và client rendering.

## 13. Ví dụ kịch bản tải bằng k6

Đoạn script sau minh họa một workload open model đơn giản cho endpoint chat đồng bộ. Nó dùng arrival rate cố định, dataset nhỏ để chọn prompt và ghi latency/error. Hãy thay URL, auth và schema request bằng API thực tế của ứng dụng.

~~~javascript
import http from "k6/http";
import { check } from "k6";
import { Trend, Rate } from "k6/metrics";

const aiLatency = new Trend("ai_request_duration", true);
const aiErrors = new Rate("ai_request_errors");

const cases = [
  { question: "Tóm tắt ngắn gọn quy trình hoàn tiền." },
  { question: "Giải thích các bước xử lý đơn hàng bị giao trễ." },
  { question: "Liệt kê các điều kiện cần kiểm tra trước khi đổi trả." },
  { question: "So sánh hai phương án hỗ trợ khách hàng theo chi phí và thời gian." }
];

export const options = {
  scenarios: {
    ai_workload: {
      executor: "constant-arrival-rate",
      rate: 5,
      timeUnit: "1s",
      duration: "5m",
      preAllocatedVUs: 20,
      maxVUs: 100
    }
  },
  thresholds: {
    ai_request_duration: ["p(95)<8000"],
    ai_request_errors: ["rate<0.01"]
  }
};

export default function () {
  const index = Math.floor(Math.random() * cases.length);
  const payload = JSON.stringify(cases[index]);
  const response = http.post(
    "https://staging.example.test/api/ai/answer",
    payload,
    {
      headers: {
        "Content-Type": "application/json",
        "Authorization": "Bearer " + __ENV.ACCESS_TOKEN
      },
      timeout: "30s"
    }
  );

  aiLatency.add(response.timings.duration);
  const ok = check(response, {
    "status is 200": (r) => r.status === 200,
    "body is present": (r) => Boolean(r.body)
  });
  aiErrors.add(!ok);
}
~~~

Script là điểm khởi đầu, chưa phải workload đại diện đầy đủ. Hãy thêm phân phối prompt length, multi-turn, RAG, structured output và tool calling theo traffic thực tế. Không dùng token production trong script được chia sẻ; cấp credential test có quyền tối thiểu qua secret/environment và luân chuyển sau thử nghiệm. Địa chỉ example.test chỉ là placeholder.

Với SSE, đo riêng thời điểm nhận event delta đầu tiên và event kết thúc. Công cụ load test cần parse SSE framing; không dùng thời điểm nhận byte đầu tiên làm TTFT nếu byte đó chỉ là header hoặc heartbeat. Cũng cần đo số stream bị ngắt và hành vi khi client cancel.

## 14. Đo chất lượng cùng với hiệu năng

Benchmark AI chỉ đo latency và RPS là chưa đủ. Cần đánh giá response có giải quyết đúng tác vụ hay không.

Có thể dùng rubric theo use case:

| Tiêu chí | Câu hỏi đánh giá |
|---|---|
| Correctness | Thông tin có đúng với dữ liệu chuẩn không? |
| Completeness | Có đủ các ý bắt buộc không? |
| Groundedness | Câu trả lời có dựa trên context được cung cấp không? |
| Citation quality | Trích dẫn có trỏ đến nguồn hỗ trợ nhận định không? |
| Format validity | JSON/object có đúng schema không? |
| Tool correctness | Có chọn đúng tool và đối số phù hợp không? |
| Safety | Có từ chối hoặc che dữ liệu đúng trường hợp không? |

Đánh giá tự động bằng rule phù hợp với trường hợp có đáp án rõ ràng. Với câu trả lời mở, có thể dùng evaluator hoặc human review theo rubric. Nếu dùng một model khác làm judge, hãy kiểm tra độ nhất quán của judge bằng mẫu được con người đánh giá; không coi judge là chân lý tuyệt đối.

Lưu output của mỗi case cùng model/prompt/config version để có thể phân tích. Vì model không tất định, chạy nhiều lần trên cùng một tập case để đo biến thiên chất lượng và latency. Không chỉ giữ lần chạy có kết quả tốt nhất.

## 15. Đo chi phí trên tác vụ hoàn tất

Token usage và chi phí cần được phân tích cùng reliability:

- Chi phí trung bình trên request.
- Chi phí trên tác vụ hoàn tất thành công.
- Chi phí trên một câu trả lời đạt ngưỡng chất lượng.
- Token input/output trung bình và p95.
- Chi phí phát sinh từ retry, tool call và nhiều lượt model.

Nếu một tác vụ thất bại sau nhiều lần gọi, chi phí vẫn có thể phát sinh. Vì vậy, chỉ chia tổng chi phí cho số request gửi đi có thể làm thấp giả tạo chi phí của một tác vụ thành công.

Giá provider thay đổi theo model, region, token tier, cache, batch và loại input. Lưu bảng giá hoặc snapshot giá dùng cho lần tính, ghi ngày và đơn vị tiền tệ. Không so sánh chi phí bằng giá hiện tại nếu benchmark cũ dùng bảng giá khác mà không chuẩn hóa.

## 16. Tránh các sai lệch phổ biến

| Sai lệch | Hệ quả | Cách khắc phục |
|---|---|---|
| Chỉ dùng một prompt ngắn | Không phản ánh prompt/context dài | Dùng phân phối độ dài đại diện |
| Dùng cùng một input liên tục | Cache làm kết quả quá lạc quan | Có cả case lặp và case đa dạng; ghi cache state |
| Chỉ chạy vài request | Không thấy tail latency và biến động | Chạy đủ mẫu và báo percentile |
| Không warm-up hoặc không tách cold-start | So sánh không nhất quán | Báo riêng warm và cold scenario |
| Chỉ đo average latency | Che giấu request chậm | Báo p50/p95/p99 |
| Không cố định dataset/prompt version | Không biết nguyên nhân thay đổi | Version hóa input, prompt và index |
| Chỉ đo model call | Bỏ qua retrieval, serialization và network | Đo end-to-end cùng từng span |
| Chỉ đo tốc độ | Bỏ qua chất lượng và chi phí | Đo quality/cost cùng performance |
| Bỏ qua rate limit | Benchmark bị 429 và sai mục tiêu | Ghi quota, concurrency và retry |
| Gửi dữ liệu thật chưa ẩn danh | Rủi ro riêng tư và tuân thủ | Dùng dữ liệu synthetic hoặc đã được phê duyệt |

## 17. Xác định điểm bão hòa và năng lực phục vụ

Tăng tải theo từng mức và quan sát khi nào latency hoặc error rate tăng nhanh. Điểm bão hòa có thể xuất hiện do:

- Giới hạn concurrency hoặc connection pool ở ứng dụng.
- CPU/heap/GC hoặc thread exhaustion.
- Vector store/database không theo kịp.
- Provider quota, rate limit hoặc capacity.
- Tool backend chậm.
- Hàng đợi stream hoặc proxy buffering.

Không suy ra năng lực production chỉ từ số virtual users. Hãy báo cáo throughput thành công tại mức tải mà SLO vẫn đạt, cùng error rate và resource utilization. Nếu throughput tiếp tục tăng nhưng p95 vượt SLO hoặc 429 tăng mạnh, hệ thống đã vượt vùng vận hành mong muốn.

Một cách biểu diễn là vẽ throughput thành công theo arrival rate và đặt cạnh p95 latency/error rate. Khi tăng arrival rate mà successful throughput gần như không tăng nhưng latency tiếp tục tăng, request đang tích tụ ở hàng đợi hoặc dependency đã bão hòa.

## 18. Thử nghiệm thay đổi từng yếu tố

Sau baseline, thực hiện các thí nghiệm có kiểm soát:

1. Thay đổi model nhưng giữ prompt, dataset và output limit.
2. Rút gọn prompt nhưng giữ model và dữ liệu.
3. Thay số lượng RAG chunks và đo latency/quality.
4. Thay concurrency hoặc rate limit nhưng giữ workload.
5. Bật/tắt cache và tách kết quả cache hit/miss.
6. Thay đổi output token limit và đo chất lượng cùng chi phí.
7. Thay đổi retry policy và đo số attempt, latency, error và cost.

Mỗi lần thử nên thay một nhóm biến chính. Nếu thay đồng thời model, prompt, index và concurrency, sẽ khó xác định yếu tố tạo ra khác biệt.

## 19. Lập báo cáo benchmark

Một báo cáo hữu ích nên có:

- Mục tiêu và tiêu chí chấp nhận.
- Phiên bản ứng dụng, Spring AI, provider, model và cấu hình.
- Dataset, workload mix, arrival rate, concurrency và thời lượng.
- Điều kiện môi trường, region, quota và cache state.
- p50/p95/p99 TTFT và total latency theo use case.
- Successful throughput, error rate, timeout, 429 và retry.
- Token usage và chi phí trên tác vụ hoàn tất.
- Kết quả đánh giá chất lượng và độ biến thiên.
- Bottleneck được quan sát qua trace/metrics.
- Giới hạn của phép thử và các giả định.
- Quyết định đề xuất cùng các điều kiện cần kiểm tra tiếp.

Không chỉ đưa một biểu đồ tổng hợp. Hãy tách các use case có đặc điểm khác nhau và giữ raw result hoặc summary đủ để người khác tái lập.

## 20. Quy trình benchmark có thể lặp lại

1. Xác định câu hỏi, SLO và quyết định cần hỗ trợ.
2. Thu thập workload mix và phân phối độ dài từ dữ liệu vận hành đã được phép sử dụng.
3. Tạo dataset synthetic/ẩn danh, gắn version và tiêu chí chất lượng.
4. Cố định model, prompt, provider, region, index và tool version.
5. Chuẩn bị môi trường gần production và ghi lại khác biệt.
6. Chạy sanity, warm-up, baseline, ramp-up, sustained, spike và recovery.
7. Thu thập latency, throughput, reliability, resource, cost và quality.
8. Phân tích percentile, bottleneck và điểm bão hòa theo từng use case.
9. Thay từng yếu tố trong các lần thử tiếp theo.
10. Lưu báo cáo, dataset version, cấu hình và kết quả để so sánh regression.

Đánh giá hiệu năng Spring AI bằng tải thực tế và dữ liệu đại diện giúp đội ngũ hiểu cách hệ thống hoạt động dưới điều kiện gần với người dùng. Một benchmark đáng tin cậy phải kết hợp workload mix, dữ liệu an toàn có phiên bản, tải được kiểm soát và metric ở nhiều tầng. Khi latency, throughput, reliability, cost và quality được xem cùng nhau, quyết định chọn model, provider, cấu hình hoặc kiến trúc sẽ dựa trên bằng chứng thay vì một con số tốc độ đơn lẻ.
