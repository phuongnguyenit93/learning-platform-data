# Thiết kế batch inference, online inference và streaming inference

> **Chương:** Triển khai suy luận  
> **Module:** AI_DEEP_LEARNING — thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu thông qua kết quả thực nghiệm.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt batch inference, online inference và streaming inference theo cách nhận dữ liệu, thời gian phản hồi, trạng thái và mục tiêu vận hành.
2. Chọn kiểu triển khai dựa trên workload, SLO, throughput, latency, chi phí và yêu cầu dữ liệu mới.
3. Thiết kế pipeline batch có batching, sharding, checkpoint tiến độ, retry và ghi kết quả idempotent.
4. Thiết kế online serving có request lifecycle, queue, timeout, admission control và autoscaling.
5. Giải thích dynamic batching/micro-batching và cách cân bằng batch size với queueing latency.
6. Thiết kế streaming inference theo chunk với state, ordering, buffering, watermark và end-of-stream handling.
7. Phân biệt streaming input với streaming output/token streaming.
8. Quản lý state của RNN, Transformer KV cache và các session đồng thời.
9. Đo latency p50/p95/p99, throughput, time-to-first-token, real-time factor và queue delay.
10. Xây dựng test và benchmark cho batch, online và streaming workloads trên ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị.

## 1. Ba cách tổ chức inference

Sau khi huấn luyện, mô hình cần nhận dữ liệu mới và tạo dự đoán trong một hệ thống vận hành. Cùng một checkpoint có thể được phục vụ theo nhiều cách, tùy dữ liệu đến như thế nào và người dùng cần kết quả khi nào.

Ba kiểu triển khai phổ biến:

- **Batch inference:** xử lý một tập dữ liệu hữu hạn theo lô. Kết quả thường được ghi vào storage hoặc hệ thống downstream sau khi job hoàn thành.
- **Online inference:** nhận từng request độc lập hoặc nhóm request ngắn, xử lý và trả response trong một thời hạn xác định.
- **Streaming inference:** nhận một luồng dữ liệu liên tục hoặc một phiên kéo dài, xử lý các chunk theo thứ tự và có thể phát kết quả từng phần trong khi luồng vẫn đang diễn ra.

### 1.1. Bảng so sánh

| Tiêu chí | Batch inference | Online inference | Streaming inference |
|---|---|---|---|
| Đầu vào | Tập dữ liệu hữu hạn | Request đến rời rạc | Luồng/chunk liên tục |
| Phản hồi | Sau khi xử lý batch/job | Trong một deadline | Từng phần theo thời gian |
| Mục tiêu chính | Throughput và chi phí mỗi mẫu | Latency và độ sẵn sàng | Latency theo chunk và continuity |
| Batching | Batch lớn, tĩnh hoặc theo shard | Có thể dynamic batching | Có thể gom chunk từ nhiều stream |
| Trạng thái | Thường độc lập theo record | Thường stateless theo request | Thường có state theo stream/session |
| Xử lý lỗi | Retry shard/record | Timeout, retry, fallback | Reconnect, offset, state recovery |
| Ví dụ | Chấm điểm toàn bộ hồ sơ ban đêm | Phân loại ảnh khi người dùng upload | Nhận dạng tiếng nói trực tiếp |
| Metric nổi bật | Samples/second, job duration | p95/p99 latency, request throughput | Chunk latency, lag, RTF, dropped chunks |

Ba kiểu triển khai không phải ba kiến trúc model khác nhau. Chúng là các cách tổ chức dữ liệu, scheduling và serving. Một hệ thống có thể kết hợp cả ba, ví dụ batch xử lý dữ liệu lịch sử, online xử lý request mới và streaming xử lý telemetry thời gian thực.

### 1.2. Batch size không đồng nghĩa batch inference

Batch size là số mẫu được đưa vào một lần gọi model. Nó xuất hiện trong cả ba kiểu triển khai:
- Batch job thường dùng batch lớn để tăng throughput.
- Online service có thể gom nhiều request đang chờ thành một micro-batch.
- Streaming service có thể gom chunk từ nhiều phiên nhưng vẫn phải giữ state riêng cho từng phiên.

Do đó, batch inference nói về workload/job hữu hạn; batching nói về cách nhóm input cho một lần thực thi model.

## 2. Bắt đầu từ workload contract

Trước khi chọn kiến trúc, hãy mô tả workload bằng các điều kiện có thể đo được.

Một workload contract nên ghi:
- Input schema, dtype, shape và đơn vị.
- Kích thước input thường gặp và giới hạn lớn nhất.
- Tần suất dữ liệu đến và phân phối burst.
- Số request/stream đồng thời.
- Output schema và semantics.
- Latency/deadline hoặc thời điểm cần hoàn thành.
- Tỷ lệ lỗi được chấp nhận.
- Yêu cầu thứ tự, tính nhất quán và khả năng retry.
- Data retention, privacy và access policy.
- Hardware/runtime và ngân sách chi phí.

### 2.1. Ví dụ workload contract

| Ứng dụng | Input | Yêu cầu phản hồi | Ràng buộc |
|---|---|---|---|
| Chấm điểm ảnh trong kho | Hàng triệu ảnh đã lưu | Hoàn thành trong cửa sổ ban đêm | Throughput, chi phí |
| Phân loại ảnh upload | Một ảnh/request | Response trong vài trăm ms theo SLO | p95 latency, burst |
| ASR cuộc gọi | Audio chunks liên tục | Transcript từng phần | Chunk delay, ordering |
| Dự báo cảm biến | Telemetry theo thời gian | Cập nhật mỗi chu kỳ | Freshness, missing data |
| GNN fraud scoring | Graph snapshot hoặc event | Score trước quyết định | Graph freshness, consistency |

Các con số SLO cụ thể phải đến từ yêu cầu sản phẩm và hậu quả của việc chậm. Không có một ngưỡng latency phù hợp cho mọi ứng dụng.

### 2.2. Freshness và deadline

Freshness mô tả độ mới của dữ liệu tại thời điểm kết quả được dùng. Batch job có thể chấp nhận dữ liệu trễ vài giờ; online decision có thể cần dữ liệu mới nhất; streaming thường cần xử lý trong thời gian ngắn sau khi event phát sinh.

Deadline là thời điểm muộn nhất mà output còn hữu ích. Một kết quả chính xác nhưng đến sau deadline có thể tương đương thất bại về mặt sản phẩm.

## 3. Pipeline inference chung

Dù dùng batch, online hay streaming, một inference pipeline thường có các bước:

1. Nhận dữ liệu và xác thực schema.
2. Decode/deserialize.
3. Tiền xử lý và chuẩn hóa.
4. Chọn model version và cấu hình.
5. Đưa input lên CPU/GPU/accelerator.
6. Chạy forward inference.
7. Hậu xử lý, threshold hoặc decode.
8. Kiểm tra output contract.
9. Ghi kết quả hoặc gửi response.
10. Ghi metrics, traces và logs phù hợp.

~~~mermaid
flowchart LR
    A["Input source"] --> B["Validate / Decode"]
    B --> C["Preprocess"]
    C --> D["Batch / Schedule"]
    D --> E["Model inference"]
    E --> F["Postprocess"]
    F --> G["Validate output"]
    G --> H["Store / Respond / Emit"]
    D -.-> I["Queue and admission control"]
    I -.-> D
    E --> J["Metrics / Traces"]
    H --> J
~~~

### 3.1. Model artifact và runtime contract

Artifact triển khai cần đi cùng:
- Model architecture và checkpoint.
- Input/output schema.
- Preprocessing version.
- Label mapping/tokenizer.
- Normalization statistics.
- Quantization/calibration metadata nếu có.
- Runtime dependencies.
- Model version và compatibility constraints.

Một checkpoint load thành công không bảo đảm pipeline inference đúng. Sai thứ tự channels, tokenizer version hoặc đơn vị feature có thể tạo output hợp lệ về mặt kiểu dữ liệu nhưng sai về ngữ nghĩa.

### 3.2. Inference mode

Trong PyTorch, model.eval() chuyển các module như Dropout/BatchNorm sang behavior evaluation. torch.inference_mode() hoặc torch.no_grad() tránh xây autograd graph và giảm overhead/memory trong inference.

Hai thao tác có mục đích khác nhau: eval mode điều chỉnh behavior của module; inference mode tắt autograd tracking. Thường cần cả hai khi serving mô hình đã train.

## 4. Batch inference: xử lý dữ liệu hữu hạn

Batch inference phù hợp khi có một tập record đã sẵn sàng và kết quả không cần trả ngay cho từng người dùng.

Ví dụ:
- Tính embedding cho toàn bộ catalog.
- Chấm điểm rủi ro cho dữ liệu ngày hôm trước.
- Chạy nhận diện đối tượng trên kho video.
- Tạo forecast cho hàng nghìn chuỗi.
- Tính node embeddings cho graph snapshot.

### 4.1. Kiến trúc batch job

Một job thường có:
- Input manifest: danh sách file/record cần xử lý.
- Partition/shards: chia dữ liệu thành các phần độc lập.
- Worker pool: đọc và xử lý từng shard.
- Batching: gom record có shape tương thích.
- Model workers: chạy inference trên accelerator.
- Output sink: ghi kết quả theo key ổn định.
- Job tracker: trạng thái, checkpoint và retry.

~~~mermaid
flowchart TB
    A["Input manifest / snapshot"] --> B["Partition thành shards"]
    B --> C1["Worker 1"]
    B --> C2["Worker 2"]
    B --> C3["Worker N"]
    C1 --> D["Preprocess + batch"]
    C2 --> D
    C3 --> D
    D --> E["Model inference"]
    E --> F["Postprocess"]
    F --> G["Idempotent output sink"]
    G --> H["Job status / metrics"]
~~~

### 4.2. Partition dữ liệu

Có thể chia theo:
- Số lượng record.
- Kích thước file.
- Ngày/partition nguồn.
- Customer/tenant khi được phép.
- Graph partition hoặc video segment.

Chia đều record count chưa chắc tạo workload đều. Một số ảnh lớn, audio dài hoặc graph có nhiều edge có thể tốn nhiều compute hơn. Nên partition theo ước lượng cost hoặc bucket theo kích thước khi workload skew lớn.

### 4.3. Batch size và memory

Batch lớn thường tăng accelerator utilization và throughput, nhưng:
- Tăng input/output memory.
- Có thể OOM.
- Tăng thời gian chờ đủ batch.
- Một record quá lớn có thể làm hỏng cả batch nếu không cô lập lỗi.

Tìm batch size bằng benchmark theo shape đại diện và worst-case. Có thể bucket input theo resolution, sequence length hoặc graph size để giảm padding waste.

### 4.4. Checkpoint tiến độ

Một batch job dài nên lưu tiến độ theo shard hoặc record range:
- Job ID.
- Input snapshot/version.
- Shard ID.
- Last committed offset hoặc record key.
- Model version.
- Output partition.
- Trạng thái completed/failed.

Checkpoint chỉ nên đánh dấu hoàn thành sau khi output đã được ghi bền vững. Nếu ghi checkpoint trước output, restart có thể bỏ sót kết quả.

### 4.5. Idempotency và retry

Worker có thể chạy lại do process crash hoặc network interruption. Output sink nên dùng key ổn định, ví dụ (job_id, record_id, model_version), để ghi lặp không tạo bản ghi trùng hoặc kết quả không nhất quán.

Retry phù hợp với lỗi tạm thời. Input corrupt hoặc schema sai thường là lỗi vĩnh viễn cần quarantine/dead-letter thay vì retry vô hạn.

### 4.6. Batch job có thể song song hóa

Có thể tăng worker count hoặc số GPU, nhưng cần cân bằng:
- Storage read throughput.
- CPU preprocessing.
- GPU throughput.
- Output write throughput.
- Network bandwidth.
- Chi phí và quota.

Tăng worker không giúp nếu bottleneck nằm ở storage hoặc output sink.

## 5. Online inference: phục vụ request

Online inference nhận request và trả response trong cùng một interaction. Mỗi request thường có deadline, và hệ thống phải xử lý burst, timeout, lỗi dependency và tải đồng thời.

Ví dụ:
- Phân loại ảnh ngay khi upload.
- Tạo embedding khi người dùng tìm kiếm.
- Phân tích câu văn trong ứng dụng.
- Scoring giao dịch trước khi quyết định.
- Dự báo từ dữ liệu vừa cập nhật.

### 5.1. Request lifecycle

Một request thường đi qua:
1. Gateway xác thực và kiểm tra quota.
2. Validate schema và payload size.
3. Queue hoặc scheduler nhận request.
4. Batcher có thể gom request tương thích.
5. Model worker thực hiện inference.
6. Postprocess và kiểm tra output.
7. Trả response cùng trace/request ID.

Latency tổng:

\[
T_{\mathrm{e2e}}=
T_{\mathrm{network}}+
T_{\mathrm{queue}}+
T_{\mathrm{pre}}+
T_{\mathrm{transfer}}+
T_{\mathrm{model}}+
T_{\mathrm{post}}.
\]

Nếu chỉ đo T_model, ta bỏ qua queueing và preprocessing vốn có thể chiếm phần lớn latency.

### 5.2. Stateless request serving

Một online endpoint có thể xử lý mỗi request độc lập:
- Input mang đủ thông tin.
- Model worker không giữ trạng thái nghiệp vụ giữa requests.
- Kết quả có thể được tính trên bất kỳ replica tương thích nào.

Stateless serving dễ load balance và scale ngang. Nếu request cần lịch sử hội thoại, state chuỗi thời gian hoặc session context, phần state phải được gửi kèm hoặc lưu ở state store có định danh rõ.

### 5.3. Synchronous và asynchronous API

- **Synchronous request/response:** client chờ response. Phù hợp khi tác vụ hoàn thành trong deadline.
- **Asynchronous job API:** server trả job ID, client truy vấn hoặc nhận callback khi hoàn thành. Phù hợp tác vụ dài.
- **Streaming response:** server phát nhiều phần output qua một kết nối, ví dụ token generation hoặc partial transcript.

Không nên giữ HTTP request mở trong thời gian dài nếu workload phù hợp hơn với job API hoặc streaming protocol.

### 5.4. Replicas và load balancing

Một model service có thể chạy nhiều replicas:
- Mỗi replica load model và phục vụ một phần request.
- Load balancer phân phối theo health, capacity hoặc affinity.
- Autoscaler điều chỉnh replica count theo queue, concurrency hoặc utilization.

Cần warm up model trước khi đưa replica vào traffic để tránh request đầu tiên chịu compilation/autotuning/cold-start latency.

## 6. Dynamic batching và micro-batching trong online serving

Online request đến không đồng bộ. Dynamic batching gom các request tương thích đang chờ thành một batch để chạy chung một lần forward.

### 6.1. Cách hoạt động

1. Request đến được đưa vào bounded queue.
2. Scheduler chọn các request cùng model version và input compatibility.
3. Scheduler chờ đến khi batch đủ lớn hoặc hết max wait time.
4. Batcher tạo tensor batch/padding.
5. Model worker chạy inference.
6. Output được tách về đúng request ID.
7. Mỗi client nhận response riêng.

### 6.2. Ba tham số quan trọng

- **Max batch size:** số request tối đa trong một batch.
- **Max queue delay:** thời gian tối đa chờ gom batch.
- **Max queue size:** số request tối đa được phép chờ.

Tăng max batch size có thể tăng throughput nhưng tăng thời gian chờ và memory. Tăng max queue delay giúp batch đầy hơn nhưng có thể vi phạm latency SLO.

### 6.3. Dynamic batching không phải luôn có lợi

Không nên gom chung request khi:
- Model version khác nhau.
- Input shape không tương thích và padding quá tốn.
- Tenant có SLA khác nhau.
- Request còn rất ít thời gian trước deadline.
- Một request dài làm chậm cả batch.
- Batch lớn làm OOM hoặc tăng tail latency.

Có thể dùng shape buckets, deadline-aware batching hoặc tách traffic theo workload class.

### 6.4. Padding và ragged inputs

Với text/audio sequences có độ dài khác nhau, batcher có thể padding đến chiều dài lớn nhất. Nếu một sequence dài vượt xa phần còn lại, compute/memory lãng phí.

Giải pháp:
- Length bucketing.
- Dynamic padding.
- Packed/ragged representation nếu model hỗ trợ.
- Tách long-context requests.
- Giới hạn input length theo contract.

### 6.5. Dynamic batching và latency budget

Nếu request có deadline D, thời gian còn lại sau queueing phải đủ cho preprocess, inference và postprocess. Scheduler nên loại request đã hết hạn hoặc chuyển fallback thay vì xử lý xong rồi trả kết quả vô dụng.

## 7. Queueing, concurrency và admission control

Queue là vùng đệm giữa tốc độ request đến và tốc độ model xử lý.

### 7.1. Queue không thay thế capacity

Nếu arrival rate lâu dài cao hơn service rate, queue sẽ tăng không giới hạn nếu không có admission control. Điều đó dẫn đến:
- Queueing latency tăng.
- Memory tăng.
- Timeout hàng loạt.
- Retry storm.
- Service collapse.

Dùng bounded queue và chính sách reject/degrade rõ ràng.

### 7.2. Little’s Law

Trong trạng thái ổn định, một quan hệ hữu ích là:

\[
L=\lambda W,
\]

trong đó:
- L: số request trung bình trong hệ thống.
- \(\lambda\): throughput/arrival rate trung bình.
- W: thời gian trung bình một request ở trong hệ thống.

Nếu arrival rate là 100 requests/s và thời gian trung bình trong hệ thống là 0,2 s, số request trung bình đang ở trong hệ thống xấp xỉ 20. Đây là quan hệ trung bình, không dự báo trực tiếp p99 hoặc hành vi khi tải mất ổn định.

### 7.3. Admission control

Khi hệ thống gần quá tải:
- Reject sớm bằng status phù hợp.
- Giới hạn concurrency.
- Áp quota theo tenant.
- Giảm batch wait.
- Chuyển model nhẹ/fallback nếu đã được xác nhận.
- Ưu tiên request có deadline gần hoặc mức ưu tiên cao theo policy.

Không nên nhận mọi request rồi để queue tăng vô hạn.

### 7.4. Timeout và deadline propagation

Timeout cần được truyền xuyên các lớp:
- Gateway.
- Queue.
- Preprocessor.
- Model worker.
- Downstream dependency.

Một request đã hết deadline nên được hủy hoặc đánh dấu để không chiếm GPU vô ích nếu backend hỗ trợ cancellation an toàn. Timeout ở client nhưng computation vẫn chạy có thể gây tải thừa.

### 7.5. Retry và idempotency

Retry chỉ phù hợp khi lỗi có thể tạm thời và thao tác có thể thực hiện lặp an toàn. Dùng:
- Request ID/idempotency key.
- Exponential backoff có jitter.
- Retry budget.
- Giới hạn số lần retry.
- Phân biệt lỗi client, lỗi server và timeout.

Retry mọi lỗi có thể tạo retry storm.

## 8. Streaming inference: xử lý dữ liệu theo luồng

Streaming inference nhận dữ liệu liên tục, thường được chia thành chunks hoặc events. Model tạo output từng phần và có thể cần giữ state qua nhiều chunks.

Ví dụ:
- Speech recognition từ microphone.
- Phân tích âm thanh cuộc gọi.
- Phát hiện bất thường từ telemetry.
- Video analytics theo frame.
- Forecast cập nhật theo từng observation.
- Streaming token generation từ language model.

### 8.1. Input chunk và output increment

Với stream gồm chunks:

\[
x_1,x_2,\ldots,x_t,\ldots
\]

model có thể cập nhật state:

\[
(h_t,y_t)=F(x_t,h_{t-1}).
\]

Ở đây h_t là state sau chunk t, còn y_t là output mới hoặc partial output. Không phải mọi model đều có dạng recurrent rõ ràng; state có thể là KV cache, convolution cache, rolling window hoặc aggregation state.

### 8.2. Chunk size

Chunk nhỏ:
- Giảm thời gian chờ trước khi có output.
- Tăng số lần gọi model.
- Tăng overhead scheduling/communication.
- Có thể làm context mỗi lần quá ngắn.

Chunk lớn:
- Có thêm context.
- Có thể tăng hiệu quả compute.
- Tăng latency trước output.
- Tăng activation memory.
- Có thể vượt deadline realtime.

Chọn chunk size theo latency target, model receptive field/context và hardware throughput.

### 8.3. Overlap và context window

Một số mô hình cần overlap giữa chunks để giảm lỗi ở boundary. Ví dụ audio chunk sau có thể mang một phần context của chunk trước. Khi ghép output, phải tránh đếm trùng vùng overlap.

Với sliding-window time series, giữ window dài cố định và cập nhật khi có observation mới. Cần định nghĩa timestamp của prediction và thời điểm dữ liệu được phép sử dụng.

### 8.4. State per stream

Mỗi stream/session cần state riêng:
- Stream ID.
- Model version.
- Sequence/offset.
- Recurrent hidden state hoặc KV cache.
- Buffer chưa đủ chunk.
- Timestamp/watermark.
- Trạng thái open/closed.
- Checkpoint/recovery metadata nếu cần.

Không dùng chung state giữa hai người dùng hoặc hai stream. Khi reconnect, cần khôi phục đúng state hoặc bắt đầu session mới theo protocol.

## 9. Streaming input và streaming output

Hai khái niệm này thường xuất hiện cùng nhau nhưng không giống nhau.

### 9.1. Streaming input

Client gửi dữ liệu liên tục theo chunks:
- Audio frames từ microphone.
- Video frames.
- Sensor events.
- Token/records từ event stream.

Model xử lý từng phần và cập nhật state.

### 9.2. Streaming output

Server gửi kết quả từng phần trước khi toàn bộ output hoàn tất:
- Token-by-token generation.
- Partial transcript.
- Incremental detections.
- Progress events.

Một request có input hoàn chỉnh vẫn có thể dùng streaming output. Ví dụ LLM nhận prompt một lần nhưng phát token liên tục. Ngược lại, hệ thống có thể nhận streaming input nhưng chỉ trả output khi đủ cửa sổ.

### 9.3. Time to first output

Với LLM:
- Time to first token (TTFT): thời gian từ request đến token đầu tiên.
- Inter-token latency hoặc time per output token: khoảng thời gian giữa các token tiếp theo.
- End-to-end generation time: thời gian đến token cuối.

Với ASR streaming:
- Time to first partial transcript.
- Partial update interval.
- Finalization delay sau end-of-speech.

Không gộp tất cả thành một latency duy nhất nếu trải nghiệm phụ thuộc tốc độ phát output.

## 10. Ordering, event time và late data

Streaming events có thể đến trễ hoặc sai thứ tự do network, retry và nhiều producers.

### 10.1. Event time và processing time

- **Event time:** thời điểm sự kiện thực sự xảy ra.
- **Processing time:** thời điểm hệ thống xử lý sự kiện.

Hai thời điểm có thể khác nhau. Với time series và fraud detection, dùng processing time thay event time có thể tạo feature sai hoặc thứ tự sai.

### 10.2. Sequence number và offset

Mỗi stream nên có sequence number hoặc offset để:
- Phát hiện duplicate.
- Phát hiện missing chunks.
- Khôi phục sau reconnect.
- Đảm bảo output gắn đúng input range.

### 10.3. Watermark

Watermark là một mốc tiến độ event time mà hệ thống dùng để quyết định phần lớn events trước mốc đó đã đến. Event đến sau watermark có thể được xử lý theo late-data policy.

Watermark không có nghĩa mọi event cũ chắc chắn đã đến. Nó là một giả định vận hành cần chọn theo độ trễ và khả năng sửa kết quả.

### 10.4. Late-data policy

Có thể:
- Drop events quá trễ.
- Update kết quả đã phát.
- Phát correction event.
- Giữ buffer chờ lâu hơn.
- Chạy backfill riêng.

Chọn policy theo semantics. Một dashboard có thể chấp nhận correction; quyết định realtime không thể luôn chờ vô hạn.

## 11. Backpressure và buffering

Backpressure truyền tín hiệu ngược khi consumer xử lý chậm hơn producer.

Nếu không có backpressure:
- Buffer tăng không giới hạn.
- Latency tăng.
- Memory cạn.
- Stream có thể mất dữ liệu khi process restart.

### 11.1. Các chiến lược

- Bounded buffer và pause producer nếu protocol hỗ trợ.
- Drop policy cho dữ liệu có thể bỏ qua.
- Sampling/downsampling.
- Coalesce events cùng key.
- Tăng consumer capacity.
- Giảm model cost hoặc chuyển model nhẹ.
- Từ chối session mới khi capacity hết.

### 11.2. Không phải stream nào cũng được drop

Với telemetry, có thể gộp hoặc downsample một số measurements. Với giao dịch hoặc event audit, drop có thể không chấp nhận được. Với video, có thể bỏ frame cũ nếu mục tiêu là trạng thái mới nhất; với ASR, bỏ chunk có thể làm mất từ.

Backpressure policy phải phản ánh ý nghĩa dữ liệu và hậu quả mất event.

### 11.3. Buffer budget

Tính memory buffer theo:
- Số stream đồng thời.
- Số chunk mỗi stream.
- Kích thước chunk.
- Dtype/representation.
- Overlap.
- State/cache per stream.

Không chỉ giới hạn queue length theo số message nếu message size biến thiên mạnh.

## 12. Stateful model serving

Một số model cần state qua request/chunk:
- RNN/LSTM hidden state.
- Transformer KV cache.
- Streaming convolution caches.
- Running statistics/rolling windows.
- Graph temporal memory.
- Online feature aggregation.

### 12.1. Session affinity

Nếu state nằm trong memory của một replica, request tiếp theo của stream cần quay lại replica đó hoặc state phải được chuyển/lưu ở shared state store.

Session affinity giúp giảm state transfer nhưng có thể gây load imbalance nếu một replica giữ nhiều stream dài.

### 12.2. State persistence

Có thể lưu state định kỳ để phục hồi sau crash:
- State payload.
- Model version.
- Stream offset.
- Timestamp.
- Schema version.
- Checksum/serialization metadata.

Khi model version thay đổi, state cũ có thể không tương thích. Cần policy reset, migration hoặc drain session.

### 12.3. State eviction

Session đã kết thúc hoặc idle lâu cần được giải phóng. Dùng:
- Explicit close/end-of-stream.
- Idle timeout.
- Maximum session duration.
- Memory budget.
- LRU/TTL policy nếu semantics cho phép.

Evict state quá sớm có thể làm hỏng stream đang hoạt động; giữ mãi có thể gây memory leak.

### 12.4. Transformer KV cache

Trong autoregressive generation, KV cache lưu key/value của các token trước. Cache giúp tránh tính lại toàn bộ prefix nhưng tiêu thụ memory theo số layer, batch/concurrency, context length và số KV heads.

Khi serving nhiều session, cần:
- Giới hạn context length.
- Quản lý cache theo session.
- Evict session hoàn tất.
- Theo dõi memory theo token đang hoạt động.
- Xử lý cancellation và disconnect.

## 13. Serving cho các modality

### 13.1. Ảnh và video

- Batch inference: xử lý tập ảnh/video đã lưu, có thể phân đoạn video thành frames hoặc clips.
- Online inference: phân loại/detection ảnh khi upload hoặc request.
- Streaming inference: xử lý frame liên tục, giữ tracking state hoặc temporal context.

Các yếu tố quan trọng:
- Resolution và aspect ratio.
- Decode CPU/GPU.
- Frame sampling rate.
- Frame dropping policy.
- Temporal window.
- Tracking state.
- End-to-end latency.

Nếu mục tiêu là cảnh mới nhất, có thể ưu tiên frame gần nhất thay vì xếp queue mọi frame cũ. Nếu yêu cầu forensic/audit, cần giữ đầy đủ frame và xử lý lossless theo protocol.

### 13.2. Âm thanh và tiếng nói

- Batch: transcribe kho recordings.
- Online: nhận file audio hoàn chỉnh và trả transcript.
- Streaming: nhận microphone chunks và phát partial transcript.

Cần thống nhất:
- Sample rate.
- Channel count.
- PCM/codec.
- Chunk duration.
- Overlap/context.
- Voice activity detection.
- End-of-speech.
- Final transcript normalization.

Real-time factor (RTF) thường được định nghĩa:

\[
RTF=\frac{\text{processing time}}{\text{audio duration}}.
\]

RTF nhỏ hơn 1 cho thấy xử lý nhanh hơn thời lượng audio theo cách đo đó, nhưng chưa bảo đảm latency từng chunk hoặc TTFT đạt yêu cầu.

### 13.3. Văn bản và language models

- Batch: embedding/indexing hoặc scoring corpus.
- Online: completion, classification, retrieval/reranking.
- Streaming: token-by-token generation hoặc nhận text events liên tục.

Cần quản lý:
- Tokenization và context length.
- Prefill/decode.
- KV cache.
- Max output tokens.
- Cancellation.
- Stop sequences.
- Tool/response boundaries.
- TTFT và inter-token latency.

### 13.4. Chuỗi thời gian

- Batch: backtest hoặc forecast cho nhiều series.
- Online: dự báo khi request chứa cửa sổ mới nhất.
- Streaming: cập nhật state/window mỗi khi observation đến.

Cần xác định event time, sampling frequency, missing-value policy, window/horizon và tránh future leakage. Khi event đến trễ, phải có late-data policy.

### 13.5. Đồ thị

- Batch: tính embeddings/scores trên graph snapshot.
- Online: query một node/edge hoặc neighborhood.
- Streaming: cập nhật graph khi node/edge events đến.

Các vấn đề:
- Graph snapshot/version.
- Neighbor sampling.
- Cache embeddings.
- Temporal edges.
- Duplicate/out-of-order events.
- Graph partition và feature freshness.

Online GNN có thể bị bottleneck ở graph storage/neighbor retrieval thay vì model forward.

## 14. Model versioning và rollout

Một inference service cần biết request được xử lý bằng model version nào.

### 14.1. Versioned artifact

Gắn version cho:
- Model weights.
- Preprocessing.
- Tokenizer/label map.
- Calibration/thresholds.
- Runtime config.
- Feature schema.

Không thay weights trong một replica đang xử lý request mà không có cơ chế đồng bộ.

### 14.2. Warm-up và readiness

Trước khi nhận traffic:
- Load artifact.
- Allocate memory.
- Warm-up các shape phổ biến.
- Kiểm tra health.
- Xác nhận input/output contract.
- Đưa replica vào load balancer khi readiness pass.

### 14.3. Canary và shadow

- **Shadow:** gửi bản sao traffic sang model mới nhưng không dùng output để ra quyết định.
- **Canary:** chuyển một tỷ lệ traffic thật sang version mới.
- **Blue/green:** duy trì hai deployment và chuyển traffic theo bước.

So sánh quality proxy, latency, error rate và drift. Với streaming sessions, cần quyết định session hiện tại giữ model cũ đến hết hay chuyển version tại boundary an toàn.

### 14.4. Rollback

Giữ artifact và config version trước đó. Rollback cần khôi phục cả preprocessing, thresholds và feature contract, không chỉ thay checkpoint.

## 15. Observability cho inference

Một hệ thống cần quan sát cả chất lượng mô hình và sức khỏe serving.

### 15.1. Metrics

| Nhóm | Metric |
|---|---|
| Traffic | Requests/s, active streams, batch jobs |
| Latency | p50/p95/p99, queue delay, model time, end-to-end |
| Throughput | Samples/s, tokens/s, audio seconds/s, frames/s |
| Reliability | Error rate, timeout, retry, dropped chunks |
| Capacity | GPU utilization, memory, CPU, queue depth |
| Streaming | Stream lag, chunk delay, RTF, reconnects |
| Quality | Task metrics, confidence, abstention, drift |
| Cost | GPU-seconds, cost/request, cost/sample |

### 15.2. Percentiles

Mean latency có thể che tail latency. Báo p50, p95 và p99 theo endpoint, model version, input size và workload class.

### 15.3. Tracing

Trace một request qua gateway, queue, preprocess, model worker và downstream. Với stream, gắn trace/session ID cùng sequence range để tìm chunk bị chậm hoặc mất.

### 15.4. Logging và privacy

Chỉ log payload khi policy cho phép. Thường có thể log:
- Request/session ID.
- Model version.
- Shape/length.
- Timing.
- Error code.
- Aggregate quality signals.

Tránh lưu raw audio, ảnh, văn bản nhạy cảm hoặc token content nếu không cần thiết. Áp retention và access control theo yêu cầu dữ liệu.

## 16. Reliability và xử lý lỗi

### 16.1. Batch failures

- Record lỗi: quarantine và tiếp tục nếu policy cho phép.
- Shard lỗi: retry shard từ checkpoint an toàn.
- Output write lỗi: retry idempotent.
- Model worker chết: reschedule shard.
- Job hết thời gian: lưu trạng thái partial và báo rõ.

### 16.2. Online failures

- Invalid request: trả lỗi client có cấu trúc.
- Queue đầy: reject sớm hoặc trả retry hint.
- Model timeout: hủy nếu có thể và trả deadline error.
- Dependency lỗi: circuit breaker/fallback.
- GPU OOM: cô lập request, giảm batch hoặc chuyển replica phù hợp; không retry vô hạn cùng cấu hình.

### 16.3. Streaming failures

- Disconnect: giữ session trong khoảng grace period hoặc đóng state.
- Missing chunk: yêu cầu resend nếu protocol hỗ trợ hoặc đánh dấu gap.
- Duplicate chunk: phát hiện bằng sequence number.
- State loss: restore checkpoint hoặc yêu cầu restart stream.
- Slow consumer: backpressure hoặc policy drop/coalesce.
- Model restart: drain session hoặc resume theo version-compatible state.

### 16.4. Graceful degradation

Một fallback chỉ hữu ích khi đã kiểm thử. Ví dụ:
- Model nhỏ hơn.
- Lower-resolution path.
- Cached result có timestamp.
- Heuristic safe mode.
- Chuyển human review.
- Tạm ngừng chức năng không thiết yếu.

Không trả cached output như kết quả mới mà không đánh dấu freshness.

## 17. Capacity planning và autoscaling

### 17.1. Đo service rate

Đo service rate theo workload thực:
- Samples/s cho batch.
- Requests/s theo input class cho online.
- Streams/GPU và chunks/s cho streaming.
- Tokens/s cho LLM decoding.

Một GPU có thể xử lý throughput cao ở batch lớn nhưng latency kém ở batch 1. Capacity phải gắn với SLO, không chỉ peak throughput.

### 17.2. Headroom

Không lập kế hoạch chạy liên tục sát 100% utilization. Burst, long-tail input và model warm-up cần headroom. Ngưỡng cụ thể nên dựa trên load test và SLA.

### 17.3. Autoscaling signals

Có thể scale theo:
- Queue depth và queue age.
- Concurrent requests/streams.
- GPU utilization và memory.
- p95 latency.
- Token/chunk throughput.
- Error rate.

Chỉ scale theo CPU có thể bỏ qua GPU saturation. Chỉ scale theo GPU utilization cũng có thể tạo replicas không cần thiết nếu bottleneck ở storage hoặc network.

### 17.4. Cold start

GPU model loading có thể mất nhiều thời gian. Autoscaling phản ứng sau khi traffic tăng có thể quá muộn. Cần:
- Minimum warm replicas.
- Predictive scaling nếu pattern ổn định.
- Preloaded model pools.
- Warm-up/readiness.
- Queue/admission control trong lúc scale.

## 18. Thiết kế benchmark cho ba kiểu inference

### 18.1. Batch benchmark

Đo:
- Tổng records và bytes.
- Job wall-clock duration.
- Samples/second.
- GPU utilization.
- Input/output throughput.
- Retry/failed record count.
- Cost per million samples.
- Output completeness.

Chạy với nhiều shard sizes và batch sizes. Báo cả thời gian preprocess và ghi output.

### 18.2. Online benchmark

Đo:
- Latency p50/p95/p99.
- Throughput ở concurrency khác nhau.
- Queue delay.
- Error/timeout rate.
- Batch size distribution.
- GPU memory/utilization.
- Quality và response correctness.

Dùng load pattern steady-state và burst. Không chỉ benchmark một client tuần tự.

### 18.3. Streaming benchmark

Đo:
- Time to first partial output.
- Chunk processing latency.
- End-to-end lag.
- RTF.
- Inter-token latency nếu generation.
- Active streams.
- Dropped/late/duplicate chunks.
- Reconnect/recovery time.
- State memory per stream.

Chạy stream dài, stream ngắn, burst reconnect và slow consumer scenarios.

### 18.4. Công bằng khi so sánh

So sánh cùng:
- Model version và precision.
- Input distribution/shape.
- Hardware.
- Preprocessing.
- Quality criteria.
- Concurrency/batch conditions được công bố.

Không so latency batch 1 của một model với throughput batch 64 của model khác như thể đó là cùng một metric.

## 19. Ví dụ PyTorch: batch inference offline

Đoạn code minh họa inference trên dataset hữu hạn. DataLoader tạo batch, eval() đặt model ở chế độ đánh giá và inference_mode() tắt autograd.

~~~python
import torch
from torch.utils.data import DataLoader

def run_batch_inference(model, dataset, device, batch_size=128):
    loader = DataLoader(
        dataset,
        batch_size=batch_size,
        shuffle=False,
        num_workers=4,
        pin_memory=(device.type == "cuda"),
        drop_last=False,
    )

    model.eval()
    outputs = []

    with torch.inference_mode():
        for batch in loader:
            inputs = batch[0] if isinstance(batch, (tuple, list)) else batch
            inputs = inputs.to(device, non_blocking=(device.type == "cuda"))

            predictions = model(inputs)
            outputs.append(predictions.cpu())

    return torch.cat(outputs, dim=0)
~~~

Ví dụ giả định dataset trả về input ở phần tử đầu nếu batch là tuple/list. Trong production, nên ghi output theo record ID thay vì chỉ nối tensor, để có thể resume và bảo đảm mapping với input.

### 19.1. Batch job có checkpoint

Pseudocode:
~~~python
for shard in manifest:
    if checkpoint.is_committed(shard.id):
        continue

    records = read_shard(shard)
    predictions = infer_in_batches(records)
    write_outputs_idempotently(shard.id, predictions)
    checkpoint.commit(shard.id)
~~~

Điều kiện quan trọng là commit chỉ xảy ra sau khi output write thành công và có thể xác minh. Với storage phân tán, cần transaction hoặc manifest protocol phù hợp.

## 20. Ví dụ: dynamic batching cho online requests

Đây là pseudocode thể hiện scheduling logic; phần queue, cancellation và tensor collation cần triển khai theo framework serving cụ thể.

~~~python
async def handle_request(request):
    validate_schema(request)
    deadline = request.deadline

    future = await bounded_batch_queue.enqueue(
        model_version=request.model_version,
        shape_bucket=classify_shape(request.input),
        payload=request.input,
        request_id=request.request_id,
        deadline=deadline,
    )

    remaining = deadline - monotonic_time()
    if remaining <= 0:
        raise RequestDeadlineExceeded()

    return await wait_for(future, timeout=remaining)


async def batch_worker():
    while service_is_running():
        first = await queue.get()

        batch = [first]
        wait_until = monotonic_time() + MAX_BATCH_WAIT

        while len(batch) < MAX_BATCH_SIZE:
            remaining = wait_until - monotonic_time()
            if remaining <= 0:
                break

            item = await queue.try_get(timeout=remaining)
            if item is None:
                break

            if compatible(item, first) and not item.is_expired():
                batch.append(item)
            else:
                await queue.requeue_or_reject(item)

        active = [item for item in batch if not item.is_expired()]
        if not active:
            continue

        outputs = model_infer(collate([item.payload for item in active]))

        for item, output in zip(active, split_outputs(outputs)):
            item.future.set_result(output)
~~~

Pseudocode cần bổ sung trong hệ thống thực:
- Công bằng giữa tenants và priority classes.
- Queue bounds theo bytes lẫn item count.
- Cancellation và expired requests.
- Xử lý exception để mọi future được hoàn tất.
- Requeue không tạo vòng lặp starvation.
- Model version và shape compatibility.
- GPU worker lifecycle và shutdown drain.

Không nên tự viết dynamic batcher production mà thiếu test về cancellation, queue overflow và partial batch failure.

## 21. Ví dụ: streaming inference theo chunk

Một model streaming thường có API nhận chunk cùng state trước đó và trả output cùng state mới. Ví dụ khái niệm:

~~~python
async def process_stream(stream_id, incoming_chunks, model):
    state = model.initial_state()
    sequence_number = 0

    async for chunk in incoming_chunks:
        validate_chunk(chunk, expected_sequence=sequence_number)

        features = preprocess_chunk(chunk)

        with inference_context():
            partial_output, state = model.step(features, state)

        await emit_partial_result(
            stream_id=stream_id,
            sequence_number=sequence_number,
            result=partial_output,
        )

        sequence_number += 1

    final_output = model.flush(state)
    await emit_final_result(stream_id, final_output)
~~~

model.step, initial_state và flush là interface minh họa, không phải API chung của PyTorch. Với Transformer, state có thể là KV cache; với time series, state có thể là rolling window; với ASR, state có thể chứa encoder/decoder context và partial hypothesis.

### 21.1. Điều cần bảo đảm

- State được cô lập theo stream ID.
- Chunk order được xác minh.
- Duplicate/missing chunks có policy.
- End-of-stream flush được gọi đúng một lần.
- Disconnect/cancel giải phóng hoặc checkpoint state.
- Output gắn sequence range và model version.
- Slow consumer không làm buffer tăng vô hạn.

## 22. Chọn batch, online hay streaming?

Có thể dùng các câu hỏi:

1. Có cần kết quả ngay trong interaction không?
   - Không: batch inference thường phù hợp.
   - Có: tiếp tục xét online/streaming.

2. Input là một request hoàn chỉnh hay dữ liệu đến liên tục?
   - Một request hoàn chỉnh: online request/response.
   - Luồng kéo dài/chunk: streaming inference.

3. Có cần output trước khi toàn bộ input kết thúc?
   - Có: streaming output/partial results.
   - Không: có thể buffer đến khi đủ cửa sổ rồi xử lý.

4. Model có state qua chunks/requests không?
   - Có: thiết kế state store, affinity, checkpoint và eviction.
   - Không: stateless serving đơn giản hơn.

5. Workload có thể gom nhiều requests tương thích không?
   - Có: thử dynamic batching và đo queue delay.
   - Không: ưu tiên latency và kernel efficiency cho batch nhỏ.

### 22.1. Decision matrix

| Điều kiện | Lựa chọn ban đầu |
|---|---|
| Dữ liệu đã có, số lượng lớn, deadline rộng | Batch inference |
| Request độc lập, cần response nhanh | Online inference |
| Dữ liệu liên tục, cần output tăng dần | Streaming inference |
| Online traffic có burst và model hỗ trợ batch | Online + dynamic batching |
| Nhiều stream ngắn, cùng model | Streaming + cross-stream batching |
| Tác vụ online dài, không cần giữ connection | Async job API |
| Session có state dài hạn | Stateful streaming/session service |

## 23. Bài tập tự kiểm tra

### Bài 1 — Chọn kiểu inference

Một hệ thống có ba yêu cầu:
- Chấm điểm 5 triệu ảnh mỗi đêm.
- Phân loại ảnh ngay khi người dùng upload.
- Phân tích video camera và phát cảnh báo khi có sự kiện.

Hãy chọn batch, online hoặc streaming cho từng yêu cầu. Giải thích metric vận hành quan trọng nhất.

### Bài 2 — Dynamic batching

Một online service nhận request không đều. Batch lớn tăng throughput nhưng queue delay tăng.

1. Ba tham số nào cần cấu hình?
2. Vì sao max batch size lớn không luôn tốt?
3. Đề xuất cách xử lý request có deadline ngắn.

### Bài 3 — Latency budget

Một request có các thành phần:
- Network: 15 ms.
- Queue: 25 ms.
- Preprocess: 10 ms.
- Model: 40 ms.
- Postprocess: 5 ms.

1. Tính end-to-end latency theo mô hình cộng đơn giản.
2. Nếu SLO là 80 ms, hệ thống đang vượt bao nhiêu?
3. Nêu hai thành phần có thể tối ưu và cách đo tác động.

### Bài 4 — Batch checkpoint

Một batch job ghi output thành công nhưng process crash trước khi cập nhật checkpoint.

1. Điều gì có thể xảy ra khi retry?
2. Thiết kế idempotency key nào phù hợp?
3. Vì sao checkpoint phải commit sau output write?

### Bài 5 — Streaming state

Một ASR service nhận audio chunks từ nhiều microphone đồng thời.

1. Những state nào cần giữ riêng theo stream?
2. Làm sao phát hiện duplicate hoặc missing chunks?
3. Điều gì xảy ra nếu dùng chung hidden state giữa hai stream?

### Bài 6 — Backpressure

Một producer gửi 100 chunks/s nhưng consumer chỉ xử lý được 70 chunks/s trong thời gian dài.

1. Queue sẽ thay đổi thế nào nếu không giới hạn?
2. Nêu ba chính sách backpressure.
3. Chính sách nào phù hợp với audit events và vì sao?

### Bài 7 — Streaming input và output

Một LLM nhận prompt hoàn chỉnh một lần rồi phát token dần. Một ASR nhận audio chunks liên tục nhưng chỉ trả transcript cuối.

1. Trường hợp nào streaming input?
2. Trường hợp nào streaming output?
3. Nêu metric riêng cần đo cho mỗi trường hợp.

### Bài 8 — Thiết kế benchmark

Bạn cần đánh giá cùng một model trên batch, online và streaming.

Hãy lập protocol gồm:
- Cùng model/version và quality criteria.
- Batch job duration/throughput.
- Online concurrency, p50/p95/p99 và queue delay.
- Streaming TTFT/chunk delay/RTF/lag.
- Memory và GPU utilization.
- Burst, long-running stream và failure recovery.
- Input size distributions.
- Warm-up, repetitions và hardware/software versions.

### Đáp án và hướng dẫn đối chiếu

**Bài 1.** Chấm điểm 5 triệu ảnh là batch job, ưu tiên samples/s, job duration và output completeness. Upload ảnh là online request/response, ưu tiên p95/p99 latency và error rate. Camera video là streaming inference, ưu tiên frame/chunk latency, lag, dropped frames và continuity của temporal state.

**Bài 2.** Cấu hình max batch size, max queue delay và max queue size. Batch quá lớn tăng wait, memory và tail latency; có thể OOM hoặc tạo head-of-line blocking. Request deadline ngắn cần deadline-aware scheduling, bypass batch wait hoặc xử lý batch nhỏ.

**Bài 3.** Tổng là \(15+25+10+40+5=95\) ms. Vượt SLO 80 ms là 15 ms. Có thể giảm queue delay bằng micro-batching/replica capacity hoặc giảm model time bằng kernel/precision optimization; phải đo từng span và giữ quality criteria.

**Bài 4.** Retry có thể ghi duplicate output. Dùng key ổn định như (job_id, shard_id, record_id, model_version) hoặc upsert theo record key. Commit checkpoint sau output write để restart không bỏ qua output chưa bền vững; sink cần idempotent hoặc transaction phù hợp.

**Bài 5.** State gồm stream ID, sequence number, hidden/encoder state, partial transcript, buffer, timestamp và model version. Dùng sequence number/offset và checksum hoặc event ID để phát hiện duplicate/gap. Dùng chung state sẽ trộn thông tin giữa người nói/phiên, làm output sai và có thể vi phạm isolation.

**Bài 6.** Queue tăng trung bình 30 chunks/s và có thể tăng vô hạn. Chính sách gồm pause/backpressure producer, bounded queue với reject, drop/coalesce hoặc downsample nếu semantics cho phép, và scale consumer. Audit events thường không được drop; cần durable queue, backpressure hoặc ghi bền vững để xử lý sau.

**Bài 7.** LLM nhận prompt hoàn chỉnh: không phải streaming input, nhưng streaming output. ASR nhận audio chunks: streaming input, nhưng output chỉ cuối nên không streaming output. LLM đo TTFT và inter-token latency; ASR đo chunk ingest lag, finalization latency và end-to-end transcription latency.

**Bài 8.** Giữ cùng model artifact, input distribution và quality thresholds. Batch đo job duration, samples/s và failed records. Online đo latency percentiles, throughput, queue delay, concurrency và timeout. Streaming đo TTFT/partial delay, chunk lag, RTF, active streams, dropped chunks và reconnect. Bổ sung peak memory, GPU utilization, burst tests, long soak tests, restart/recovery, warm-up và versioned hardware/software.

## 24. Checklist trước khi triển khai inference

- [ ] Đã mô tả workload contract: input, output, rate, size, deadline và concurrency.
- [ ] Đã chọn batch, online, streaming hoặc kiến trúc kết hợp theo semantics.
- [ ] Đã phân biệt batch inference với dynamic batching.
- [ ] Input/output schema, units và preprocessing version được khóa.
- [ ] Model artifact, tokenizer/label map và runtime dependencies được version hóa.
- [ ] Batch job có manifest, partition, checkpoint và output idempotent.
- [ ] Batch size được benchmark theo typical và worst-case shapes.
- [ ] Online service có timeout, deadline propagation và bounded queue.
- [ ] Dynamic batcher có max batch size, max wait và max queue size.
- [ ] Scheduler xử lý request hết hạn, fairness và model-version compatibility.
- [ ] Có admission control, quota và overload policy.
- [ ] Retry có idempotency key, backoff và retry budget.
- [ ] Streaming có stream ID, sequence/offset và state isolation.
- [ ] Có policy cho duplicate, missing, late và out-of-order chunks.
- [ ] Chunk size/overlap/context được kiểm tra trên workload thực.
- [ ] Backpressure và slow-consumer behavior đã được test.
- [ ] State/KV cache có persistence, eviction và version compatibility policy.
- [ ] Có end-of-stream flush, cancellation và reconnect handling.
- [ ] Model replicas được warm-up và readiness-check trước khi nhận traffic.
- [ ] Có canary/shadow/rollback cho model version mới.
- [ ] Metrics gồm latency percentiles, throughput, queue, errors, memory và quality.
- [ ] Có load, burst, soak và failure-recovery tests.
- [ ] Logging tuân thủ privacy, retention và access policy.
- [ ] Đã benchmark end-to-end, không chỉ model forward.
- [ ] Có fallback/degradation path được xác nhận.

## Kết luận

Batch inference xử lý một tập dữ liệu hữu hạn và thường tối ưu throughput, chi phí mỗi mẫu cùng khả năng resume job. Online inference xử lý request trong deadline, nên queueing latency, concurrency, timeout và admission control quyết định trải nghiệm. Streaming inference xử lý dữ liệu theo chunks hoặc events, thường cần state theo session, ordering, buffering, backpressure và phát output tăng dần. Dynamic batching có thể được dùng bên trong online hoặc streaming serving; nó không làm workload trở thành batch job offline.

Thiết kế đúng bắt đầu từ workload contract: dữ liệu đến theo cách nào, kết quả cần khi nào, state có kéo dài qua nhiều lần gọi không và hệ thống được phép chờ hoặc bỏ dữ liệu đến mức nào. Batch job cần checkpoint và output idempotent; online service cần bounded queues, deadline-aware scheduling và overload policy; streaming service cần sequence tracking, state isolation, late-data policy và recovery. Cùng một model có thể phục vụ cả ba kiểu, nhưng scheduler và failure semantics phải phù hợp từng kiểu.

Cuối cùng, benchmark phải phản ánh end-to-end workload. Batch cần job duration và samples/second; online cần latency p50/p95/p99, queue delay và request throughput; streaming cần chunk lag, TTFT, RTF, dropped chunks và state memory. Đo trên input shapes, concurrency và burst conditions đại diện, đồng thời xác nhận quality và reliability. Một inference deployment tốt đáp ứng được cả chất lượng dự đoán lẫn thời gian, capacity và semantics mà ứng dụng yêu cầu.
