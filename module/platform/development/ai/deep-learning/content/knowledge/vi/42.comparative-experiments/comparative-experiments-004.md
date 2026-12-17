# So sánh SSM chọn lọc, Transformer và kiến trúc lai theo độ dài chuỗi, chất lượng, thời gian và bộ nhớ

Khi xử lý chuỗi dài, lựa chọn kiến trúc ảnh hưởng trực tiếp đến chất lượng biểu diễn, chi phí tính toán và khả năng triển khai. Transformer dùng self-attention để tạo tương tác trực tiếp giữa các vị trí trong chuỗi; State Space Model (SSM) mô hình hóa quá trình truyền trạng thái theo thời gian; SSM chọn lọc điều chỉnh cách thông tin đi vào và được giữ lại dựa trên nội dung đầu vào; kiến trúc lai kết hợp các cơ chế này để cân bằng khả năng truy cập thông tin toàn cục với chi phí theo chiều dài chuỗi.

Không có kiến trúc nào luôn thắng trên mọi tác vụ. Transformer có lợi thế khi quan hệ giữa các vị trí bất kỳ cần được truy cập trực tiếp, nhưng self-attention toàn cục có chi phí tăng nhanh theo độ dài chuỗi. SSM chọn lọc có thể xử lý chuỗi dài với chi phí gần tuyến tính theo số tokens trong các triển khai phù hợp, đồng thời duy trì trạng thái gọn khi suy luận tuần tự. Kiến trúc lai có thể đưa attention vào một số tầng hoặc cửa sổ để tăng khả năng tương tác toàn cục. Kết quả thực tế còn phụ thuộc kernel, batch size, hidden dimension, phần cứng, dữ liệu và cách huấn luyện.

Bài học này xây dựng cách so sánh có kiểm soát giữa ba nhóm kiến trúc theo **độ dài chuỗi, chất lượng, thời gian và bộ nhớ**. Người học sẽ nắm cơ chế tính toán, phân tích độ phức tạp, chọn benchmark phù hợp, đo training/inference, đọc quality–efficiency trade-off và xác định khi nào một kiến trúc phù hợp với tác vụ.

Bài học thuộc chương **So sánh thực nghiệm** của module **AI_DEEP_LEARNING**. Module tập trung thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu thông qua kết quả thực nghiệm. Các nguyên tắc trong bài có thể áp dụng cho text tokens, audio frames, image patches và time-series steps sau khi xác định rõ cách tạo đơn vị chuỗi.

Sau bài học, người học có thể:

1. Giải thích sự khác nhau giữa self-attention, SSM và selective SSM.
2. Mô tả selective state update và vai trò của input-dependent parameters.
3. Phân tích chi phí thời gian/bộ nhớ theo chiều dài chuỗi.
4. Phân biệt độ phức tạp lý thuyết với tốc độ thực tế trên GPU/CPU.
5. So sánh Transformer, SSM chọn lọc và các kiểu kiến trúc lai.
6. Thiết kế thí nghiệm công bằng theo parameter, compute hoặc latency budget.
7. Đo chất lượng, throughput, latency và peak memory theo nhiều sequence lengths.
8. Phân tích chất lượng trên tác vụ local, global, retrieval và long-context.
9. Chọn kiến trúc theo yêu cầu sản phẩm thay vì một metric đơn lẻ.

## 1. Xác định đơn vị chuỗi và phạm vi so sánh

Trước khi so kiến trúc, cần định nghĩa một timestep/token là gì:
- Văn bản: subword token, byte hoặc character.
- Âm thanh: waveform samples, spectrogram frames hoặc codec tokens.
- Ảnh/video: patch tokens, frame tokens hoặc vùng không gian.
- Chuỗi thời gian: một timestamp, một window hoặc một vector nhiều biến.
- Đồ thị: chuỗi node/edge đã sắp xếp, hoặc các bước trong quá trình message passing.

Cùng một mẫu dữ liệu có thể tạo ra sequence length rất khác nhau tùy tokenizer, patch size, sampling rate hoặc windowing. So sánh kiến trúc phải giữ cách biểu diễn đầu vào nhất quán, hoặc công bố rõ khi tokenization/patchification khác nhau.

Trong bài, \(L\) biểu thị số vị trí trong chuỗi sau preprocessing. \(B\) là batch size, \(D\) là hidden dimension, \(N\) là số layers, \(H\) là số attention heads và \(d_h\) là dimension mỗi head. Các công thức complexity giữ các chiều khác cố định khi xét scaling theo \(L\).

## 2. Ba nhóm kiến trúc cần so sánh

| Nhóm | Cơ chế chính | Đặc trưng |
|---|---|---|
| Transformer | Self-attention và feed-forward blocks | Tương tác trực tiếp giữa các vị trí |
| Selective SSM | Trạng thái tuần tự với tham số chọn lọc theo input | Chi phí gần tuyến tính theo chiều dài trong triển khai phù hợp |
| Hybrid | Kết hợp SSM, attention hoặc local/global mixing | Cân bằng hiệu quả chuỗi dài và truy cập thông tin toàn cục |

Tên nhóm mô tả họ cơ chế, không phải một implementation duy nhất. Hai models cùng thuộc SSM có thể khác state dimension, scan kernel, gating, normalization và training recipe. Tương tự, Transformer có thể dùng full attention, local attention, grouped-query attention hoặc efficient attention kernels.

## 3. State Space Model cơ bản

Một State Space Model mô tả cách trạng thái ẩn thay đổi theo thời gian và tạo output từ trạng thái đó. Dạng liên tục tuyến tính thường được viết:
\[
\dot h(t)=Ah(t)+Bx(t),\qquad y(t)=Ch(t)+Dx(t),
\]
trong đó:
- \(x(t)\) là input.
- \(h(t)\) là hidden state.
- \(y(t)\) là output.
- \(A,B,C,D\) là các ma trận hệ thống.

Với chuỗi rời rạc, dạng đơn giản:
\[
h_t=\bar A h_{t-1}+\bar B x_t,\qquad
y_t=\bar C h_t+\bar D x_t.
\]

Trạng thái \(h_t\) tổng hợp thông tin từ các bước trước. Khi đọc token mới, model cập nhật state rồi tạo output. Nếu state có kích thước cố định theo \(L\), suy luận autoregressive có thể xử lý từng bước mà không cần lưu toàn bộ lịch sử tokens như KV cache đầy đủ của Transformer.

SSM hiện đại thường có cấu trúc tham số hóa, discretization và thuật toán scan chuyên biệt để huấn luyện hiệu quả. Công thức trên là mô hình khái niệm, không mô tả toàn bộ chi tiết của một implementation cụ thể.

## 4. Selective SSM: trạng thái phụ thuộc nội dung input

Trong SSM tuyến tính cố định, cùng một quy tắc chuyển trạng thái được dùng ở mọi timestep. Selective SSM cho phép một số tham số của phép cập nhật phụ thuộc input hiện tại. Một cách biểu diễn khái niệm:
\[
h_t=\bar A(\Delta_t)h_{t-1}
+\bar B(x_t,\Delta_t)x_t,
\]
\[
y_t=C(x_t)h_t+D x_t.
\]

Các tham số chọn lọc có thể được tạo từ \(x_t\), chẳng hạn thông qua projections/gates. \(\Delta_t\) điều khiển bước thời gian hiệu dụng hoặc mức cập nhật; \(B_t,C_t\) có thể thay đổi cách ghi thông tin vào state và đọc thông tin ra. Cơ chế này giúp model điều chỉnh thông tin nào nên giữ, bỏ qua hoặc sử dụng tùy nội dung.

Selective SSM không có nghĩa model “nhớ hoàn hảo” mọi thông tin trong chuỗi. State có dung lượng hữu hạn và việc nén lịch sử vào state có thể làm mất chi tiết. Chất lượng trên tác vụ cần truy xuất chính xác một token cũ phải được đo riêng.

## 5. Selective scan và khả năng song song hóa

Một cập nhật tuần tự \(h_t=f(h_{t-1},x_t)\) có vẻ cần tính lần lượt từng timestep. Tuy nhiên, nhiều SSM có thể viết phép biến đổi theo dạng kết hợp (associative composition), cho phép parallel scan để tính trạng thái của nhiều vị trí hiệu quả hơn.

Ý tưởng:
1. Biểu diễn mỗi timestep bằng một phép biến đổi trạng thái.
2. Kết hợp các phép biến đổi theo thứ tự chuỗi.
3. Dùng scan song song để tính prefix transformations.
4. Tạo output từ các states đã tính.

Parallel scan giúp huấn luyện trên GPU đạt mức song song tốt hơn so với vòng lặp Python từng timestep. Hiệu quả phụ thuộc kernel fused, memory layout, sequence length và hardware. Một implementation scan kém tối ưu có thể chậm hơn attention kernels đã được tối ưu cao.

## 6. Transformer self-attention

Trong self-attention, mỗi vị trí tạo query, key và value:
\[
Q=XW_Q,\quad K=XW_K,\quad V=XW_V.
\]
Scaled dot-product attention:
\[
\operatorname{Attention}(Q,K,V)=
\operatorname{softmax}\left(\frac{QK^\top}{\sqrt{d_h}}+M\right)V,
\]
trong đó \(M\) là attention mask cho causal/padding hoặc các ràng buộc khác.

Mỗi query có thể gán trọng số cho keys ở các vị trí được phép, từ đó tổng hợp values. Với full attention, vị trí hiện tại có thể tương tác trực tiếp với nhiều vị trí trước đó. Điều này hữu ích cho retrieval, alignment và các quan hệ phụ thuộc không dễ nén vào một state cố định.

Self-attention toàn cục tạo ma trận scores theo cặp vị trí. Số cặp tăng theo \(L^2\), là nguyên nhân chính khiến full attention đắt khi sequence rất dài.

## 7. Transformer block và chi phí feed-forward

Một Transformer block điển hình có:
- Multi-head self-attention.
- Residual connection và normalization.
- Feed-forward network (MLP).
- Residual connection và normalization tiếp theo.

Với hidden dimension \(D\), MLP expansion ratio \(r\), chi phí projection/MLP thường tăng gần tuyến tính theo \(L\) khi \(D,r\) cố định, xấp xỉ \(O(LD^2)\). Attention score/value mixing của full attention có thành phần \(O(L^2D)\).

Vì vậy, không nên nói toàn bộ Transformer chỉ có complexity \(O(L^2)\) mà bỏ qua hidden dimension và MLP. Khi \(L\) ngắn, các phép chiếu \(D^2\), kernel launch và memory movement có thể chiếm phần đáng kể.

## 8. Kiến trúc lai SSM–attention

Hybrid architecture kết hợp SSM và attention theo nhiều cách:
- SSM ở phần lớn layers, attention ở một số layers.
- Attention toàn cục xen kẽ các SSM blocks.
- SSM xử lý local/streaming features, attention xử lý global context.
- Local attention kết hợp SSM để giới hạn số cặp tokens.
- Một số nhánh xử lý state/recurrent, nhánh khác tạo cross-token interactions.

Một hybrid model có thể đạt trade-off tốt khi SSM xử lý phần lớn chiều dài chuỗi còn attention được dành cho những tương tác cần truy cập trực tiếp. Tuy nhiên, nếu đặt quá nhiều global attention layers thì memory/compute vẫn có thể tăng gần bậc hai theo \(L\). Nếu attention quá ít, model có thể yếu ở tác vụ cần exact retrieval hoặc global alignment.

## 9. So sánh độ phức tạp theo chiều dài chuỗi

Giữ \(B,D,N\) cố định, các xu hướng chính:

| Thành phần | Transformer full attention | Selective SSM | Hybrid |
|---|---|---|---|
| Attention pair interactions | \(O(L^2D)\) | Không có full pair matrix | Phụ thuộc số/vùng attention |
| State/sequence processing | Hidden activations theo \(L\) | Scan/recurrence gần \(O(L)\) | Gần tuyến tính cộng chi phí attention |
| Naive attention score storage | \(O(BHL^2)\) | Không cần ma trận pair scores toàn cục | Theo phần attention được dùng |
| Inference cache | KV cache tăng theo \(L\) | Recurrent state cố định theo \(L\) trong streaming | Kết hợp state và cache attention |

Đây là xu hướng theo chiều dài chuỗi với dimensions khác cố định. Chi phí chính xác phụ thuộc architecture, kernels, state dimension, số heads/layers, precision và runtime.

Để thấy các hệ số phụ thuộc dimensions, có thể dùng xấp xỉ một layer:

| Cấu hình | Chi phí tính toán gần đúng |
|---|---|
| Transformer full attention | O(LD² + L²D) |
| Selective SSM với state dimension S | O(LD² + LDS) |
| Hybrid có N_a attention layers và N_s SSM layers | O(N_aL²D + N_sLDS + NLD²) |

Hai dòng đầu là xấp xỉ cho một layer; dòng hybrid là tổng gần đúng của stack có N_a attention layers và N_s SSM layers, với N = N_a + N_s.

Các công thức bỏ qua hệ số, gating/projection phụ và chi tiết kernel; chúng chỉ dùng để phân tích scaling. Với local attention có window w, attention term có thể gần O(LwD). Khi D, S và w cố định, thành phần phụ thuộc L của SSM/local attention gần tuyến tính; global attention vẫn có thành phần L².

## 10. Vì sao linear complexity không bảo đảm nhanh hơn?

Một thuật toán \(O(L)\) không tự động nhanh hơn thuật toán \(O(L^2)\) trên mọi sequence lengths. Hệ số ẩn, kernel launch overhead, memory coalescing, occupancy, tensor cores và mức độ tối ưu của implementation đều quan trọng.

Ở chuỗi ngắn hoặc trung bình, Transformer attention kernel có thể rất nhanh nhờ parallelism và optimized matrix multiplication. SSM scan có thể có overhead đáng kể hoặc kernel chưa đạt utilization tốt. Khi \(L\) tăng đủ lớn, xu hướng scaling tuyến tính có thể trở thành lợi thế rõ hơn.

Do đó, phải đo latency/throughput ở nhiều \(L\), không suy ra winner từ Big-O một mình.

## 11. Memory footprint khi huấn luyện

Trong training, memory bao gồm:
- Model parameters.
- Parameter gradients.
- Optimizer states.
- Activations cần cho backward.
- Temporary kernel workspaces.
- Allocator/runtime overhead.

Transformer full attention có thể cần lưu attention intermediates; implementation naive có score/probability tensors theo cặp vị trí, tăng theo \(L^2\). FlashAttention/efficient attention không materialize toàn bộ ma trận attention cùng lúc và có thể làm bộ nhớ trung gian của attention tăng gần tuyến tính theo L khi các dimensions khác cố định. Tuy vậy, phép tính attention toàn cục vẫn có thành phần arithmetic bậc hai; memory tổng còn phụ thuộc activations, workspace và runtime.

SSM chọn lọc thường có activation/state intermediates tăng gần tuyến tính theo \(L\) với dimensions cố định. Tuy nhiên, scan kernels, expansion channels và backward buffers vẫn có thể chiếm nhiều memory. Phải đo peak memory của implementation thực tế.

## 12. Memory footprint khi suy luận

Khác biệt nổi bật ở autoregressive generation:
- Transformer thường lưu K/V cho các tokens trước đó. KV cache tăng theo batch, context length, layers, KV heads và dtype.
- SSM có thể cập nhật một recurrent state có kích thước cố định theo số timestep, nên state memory không tăng tuyến tính theo lịch sử tokens trong streaming inference.
- Hybrid giữ cả recurrent states và KV cache cho các layers attention.

State cố định không có nghĩa tổng memory của SSM không tăng theo batch hoặc model size. Batch lớn vẫn nhân số states; model lớn vẫn có nhiều layers/channels. Nếu runtime giữ thêm input buffers hoặc output history, các thành phần đó cũng phải tính.

## 13. Causal, bidirectional và streaming constraints

Transformer encoder có thể dùng bidirectional attention khi toàn bộ sequence có sẵn; decoder dùng causal mask để chỉ truy cập quá khứ. SSM có thể chạy causal theo recurrence, và một số SSM có biến thể bidirectional hoặc encoder-style tùy task.

Streaming deployment cần xét:
- Có phải trả output trước khi nhận hết chuỗi không?
- State có được giữ giữa chunks không?
- Latency theo chunk là bao nhiêu?
- Có cần look-ahead/future context không?
- Reset state khi đổi session như thế nào?

Không so streaming SSM với batch bidirectional Transformer nếu nhiệm vụ/điều kiện context khác nhau mà không nêu rõ. Cùng task và cùng thông tin được phép sử dụng là điều kiện quan trọng để so sánh công bằng.
## 14. Chất lượng phụ thuộc loại quan hệ trong chuỗi

Không nên dùng một benchmark duy nhất để kết luận kiến trúc nào “hiểu chuỗi tốt hơn”. Tác vụ có thể nhấn mạnh:
- Quan hệ cục bộ giữa các bước liền kề.
- Phụ thuộc dài hạn và thông tin tích lũy.
- Truy xuất chính xác một chi tiết xuất hiện xa trong quá khứ.
- Alignment giữa các vị trí hoặc giữa các modality.
- Tổng hợp toàn chuỗi để phân loại/regression.
- Dự báo nhiều bước trong tương lai.
- Streaming với state phải được duy trì qua chunks.

SSM chọn lọc có thể hiệu quả khi thông tin lịch sử có thể được nén thành state hữu ích. Transformer có lợi thế khi output cần truy cập trực tiếp nhiều vị trí trước đó. Hybrid có thể cân bằng hai nhu cầu, nhưng cần đo trên đúng task distribution.

## 15. Tác vụ local và long-range

**Local tasks** thường dựa nhiều vào vùng lân cận: nhận diện phoneme/feature ngắn hạn, pattern cục bộ trong sensor signals hoặc cấu trúc local trong text.

**Long-range tasks** cần kết hợp thông tin xa nhau: document-level reasoning, long-horizon forecasting, chuỗi sinh học dài hoặc truy xuất một marker ở đầu chuỗi để trả lời ở cuối.

Tuy nhiên, sequence length dài không đồng nghĩa task có long-range dependency. Một chuỗi rất dài có thể chỉ cần local statistics; ngược lại, chuỗi ngắn có thể yêu cầu một quan hệ xa và chính xác. Benchmark phải kiểm soát cả length lẫn loại phụ thuộc.

## 16. Exact retrieval và associative recall

Một bài test hữu ích là đặt key/value hoặc một fact ở vị trí trước đó rồi yêu cầu model truy xuất ở vị trí sau:
- Exact retrieval kiểm tra model có tìm đúng nội dung cũ không.
- Associative recall kiểm tra model có học ánh xạ key–value và truy xuất đúng value không.
- Position variation kiểm tra khả năng truy xuất khi thông tin xuất hiện ở đầu, giữa hoặc cuối context.
- Distractor insertion kiểm tra khả năng bỏ qua thông tin gây nhiễu.

Transformer có đường truy cập trực tiếp qua attention, nhưng vẫn có thể thất bại do context length, positional encoding, training distribution hoặc attention dilution. SSM có thể học cách giữ tín hiệu quan trọng trong state, nhưng state compression có thể làm mất chi tiết khi số facts tăng. Không suy luận kết quả từ cơ chế; cần đo accuracy theo số facts, khoảng cách và distractors.

## 17. Long-context quality không chỉ là perplexity

Perplexity/language modeling loss hữu ích để đánh giá khả năng dự đoán token trung bình, nhưng không bảo đảm model truy xuất chính xác thông tin ở vị trí xa. Một model có perplexity tốt vẫn có thể thất bại ở needle-in-a-haystack hoặc exact retrieval.

Nên kết hợp:
- Validation loss/perplexity trên sequence lengths khác nhau.
- Retrieval/recall accuracy theo vị trí và khoảng cách.
- Long-range dependency tasks.
- Task-specific downstream metrics.
- Robustness với distractors, noise và distribution shift.

Với time-series forecasting, đánh giá theo forecast horizon; với audio, đo WER/CER hoặc event metrics theo duration; với video, đo temporal localization/recognition theo số frames.

## 18. Chất lượng theo độ dài chuỗi

Tạo các buckets độ dài, ví dụ:
- Short: \(L\le 512\).
- Medium: \(512<L\le 2{,}048\).
- Long: \(2{,}048<L\le 8{,}192\).
- Very long: \(L>8{,}192\).

Đây chỉ là ví dụ ngưỡng; cần điều chỉnh theo tokenizer, modality và memory budget. Báo metric từng bucket thay vì chỉ aggregate. Nếu một kiến trúc chỉ cải thiện ở chuỗi rất dài nhưng giảm chất lượng đáng kể ở chuỗi ngắn, production mix sẽ quyết định trade-off đó có đáng hay không.

## 19. Length extrapolation và generalization

Một thí nghiệm quan trọng là train ở một range lengths rồi test ở lengths lớn hơn. Ví dụ:
- Train tối đa 2K tokens.
- Validation trong range 1K–2K.
- Test thêm 4K, 8K hoặc dài hơn.

Cần đảm bảo positional encoding, state initialization, chunking và implementation cho phép sequence length test. Không nên xem lỗi OOM là quality failure; báo riêng feasibility/runtime failure và quality trên các samples chạy thành công.

Length extrapolation phải được so sánh với cùng training token budget và data distribution. Nếu một model được train trên nhiều long sequences hơn model kia, đó là khác biệt training exposure chứ không chỉ kiến trúc.

## 20. Tác vụ text, audio, time-series, image và graph

| Modality/task | Đơn vị chuỗi | Quality metrics gợi ý | Điều cần kiểm soát |
|---|---|---|---|
| Text modeling | Tokens | Perplexity, exact match, task accuracy | Tokenizer, context, prompt format |
| Speech recognition | Audio frames/chunks | WER, CER | Sampling rate, duration, decoding |
| Audio event detection | Frames/windows | F1, event mAP, latency | Windowing, overlap, event duration |
| Time-series forecasting | Time steps | MAE, RMSE, sMAPE theo horizon | Sampling interval, missing values |
| Video understanding | Frame/patch tokens | Accuracy, temporal mAP | Frame sampling, resolution |
| Graph sequence | Nodes/edges/events | Task-specific F1/MAE | Ordering, neighborhood sampling |

Các kiến trúc SSM/Transformer thường được áp dụng qua encoder, decoder hoặc token mixer. Cần ghi rõ phần nào trong pipeline được thay đổi; nếu preprocessing hoặc decoder khác nhau, không thể quy toàn bộ kết quả cho backbone.

## 21. Thiết kế benchmark theo nhiều ngân sách

Không có một cách “fair comparison” duy nhất. Ba protocol bổ sung cho nhau:

1. **Parameter-matched:** số parameters gần nhau để so năng lực biểu diễn ở quy mô tương đương.
2. **Compute-matched:** tổng training FLOPs hoặc training budget gần nhau để so hiệu quả sử dụng compute.
3. **Deployment-matched:** cùng latency, memory hoặc hardware budget để so chất lượng trong điều kiện vận hành.

Model có complexity khác nhau có thể cần parameter count khác để đạt latency tương đương. Vì vậy, nên báo cả parameter-matched và deployment-matched nếu mục tiêu là chọn kiến trúc cho production.

## 22. Parameter-matched experiment

Trong protocol này, đặt parameter counts gần nhau, chẳng hạn sai khác không quá một ngưỡng đã định trước. Giữ cùng:
- Dataset và split.
- Tokenizer/patchifier/windowing.
- Training examples/tokens.
- Optimizer và learning-rate schedule (hoặc giải thích lý do khác).
- Batch/effective batch.
- Training precision và hardware.

Parameter-matched không có nghĩa compute-matched. Transformer full attention có thể dùng nhiều FLOPs hơn SSM khi \(L\) dài dù số parameters tương đương. Do đó phải báo actual training time/FLOPs nếu có.

## 23. Compute-matched experiment

Compute-matched so sánh chất lượng dưới cùng ngân sách tính toán. Có thể dùng:
- Training FLOPs ước lượng.
- Accelerator-hours trên cùng hardware.
- Wall-clock budget cùng số accelerator.
- Tokens processed với chi phí compute được đo.

Accelerator-hours chỉ công bằng khi hardware/software giống nhau và utilization tương đương. Nếu kernels một kiến trúc kém tối ưu, compute utilization thấp có thể làm kết quả phản ánh implementation quality. Nên báo cả measured wall-clock và ước lượng FLOPs.

Một cách báo hữu ích là quality theo training compute curve thay vì một điểm cuối: model nào đạt chất lượng mục tiêu với ít compute hơn?

## 24. Deployment-matched experiment

Đây là protocol gần quyết định production:
- Cùng hardware/runtime.
- Cùng SLA latency (ví dụ p95).
- Cùng memory budget.
- Cùng concurrency và request mix.
- Cùng quality evaluation.
- Tối ưu batch/serving config cho từng kiến trúc trong cùng constraints.

Nếu một model cần batch lớn mới đạt throughput nhưng SLA không cho phép queueing lâu, phải tính cả batching delay. Nếu một model có peak memory thấp hơn nhưng quality thấp hơn, cần xem quality floor trước khi chọn.

## 25. Kiểm soát training recipe và data exposure

Khác biệt training recipe có thể lớn hơn khác biệt kiến trúc. Ghi rõ:
- Số epochs/steps và tổng tokens/frames.
- Sequence length distribution trong training.
- Optimizer, learning rate, warmup, weight decay, gradient clipping.
- Batch size và gradient accumulation.
- Dropout/regularization.
- Initialization và normalization.
- Data augmentation, packing, truncation.
- Checkpoint selection rule và early stopping.

Không chọn best checkpoint theo test set. Dùng validation để chọn checkpoint/hyperparameters; test set chỉ dùng cho báo cáo cuối.

## 26. Seed, variance và confidence intervals

Một lần chạy có thể bị ảnh hưởng bởi initialization, data order và stochastic training. Với các khác biệt nhỏ, chạy nhiều seeds là cần thiết. Báo:
- Mean và standard deviation của task metric.
- Confidence interval nếu phù hợp.
- Số seeds và cách tạo seed.
- Paired evaluation khi models được kiểm tra trên cùng examples.

Khi so sánh per-example outputs, paired bootstrap có thể ước lượng uncertainty của metric difference. Nếu dữ liệu có clusters theo speaker/user/session/device, bootstrap theo cluster để tránh giả định rows độc lập.

Không tuyên bố kiến trúc A tốt hơn B chỉ từ chênh lệch rất nhỏ trong một run nếu variance giữa seeds lớn hơn chênh lệch đó.


## 27. Thiết kế sequence-length scaling experiment

Chọn một tập lengths tăng dần theo cấp số nhân hoặc theo workload thực, ví dụ:
\[
L\in\{256,512,1024,2048,4096,8192,16384\}.
\]

Ở mỗi length:
1. Tạo inputs cùng phân phối và cùng semantics.
2. Đo forward/training step hoặc inference theo chế độ đã định.
3. Ghi peak memory và latency.
4. Ghi throughput theo samples/s hoặc tokens/s.
5. Đo quality trên cùng subset/task tương ứng.
6. Lặp lại đủ số lần và ghi lỗi OOM/timeout.

Không padding mọi mẫu lên length lớn nhất nếu production dùng dynamic shapes, trừ khi padding là một phần của serving pipeline thực. Nếu dùng padding/packing, báo tỷ lệ tokens hữu ích trên tổng tokens đã xử lý.

## 28. Đo latency bằng PyTorch trên GPU

CUDA execution bất đồng bộ. Dùng CUDA events để đo thời gian trên stream sau khi warm-up:

~~~python
import torch

@torch.inference_mode()
def measure_cuda_latency(model, inputs, warmup=20, iterations=100):
    model.eval()

    for _ in range(warmup):
        _ = model(inputs)

    torch.cuda.synchronize()
    start = torch.cuda.Event(enable_timing=True)
    end = torch.cuda.Event(enable_timing=True)

    times_ms = []
    for _ in range(iterations):
        start.record()
        _ = model(inputs)
        end.record()
        end.synchronize()
        times_ms.append(start.elapsed_time(end))

    values = torch.tensor(times_ms)
    return {
        "p50_ms": torch.quantile(values, 0.50).item(),
        "p95_ms": torch.quantile(values, 0.95).item(),
        "mean_ms": values.mean().item(),
    }
~~~

Đây là microbenchmark cho một batch cố định, không đại diện đầy đủ cho serving có queueing/concurrency. Với throughput, đo một khoảng dài gồm nhiều batches và synchronize ở đầu/cuối thay vì đồng bộ sau từng request. Dùng load generator riêng để đo end-to-end p95/p99.

## 29. Đo peak memory và throughput

Một phép đo peak memory cần reset peak statistics sau khi model và inputs đã được load, sau đó chạy workload đại diện:

~~~python
import torch
import time

@torch.inference_mode()
def measure_memory_throughput(model, inputs, warmup=10, steps=50):
    model.eval()

    for _ in range(warmup):
        _ = model(inputs)

    torch.cuda.synchronize()
    baseline = torch.cuda.memory_allocated()
    torch.cuda.reset_peak_memory_stats()

    start = time.perf_counter()
    for _ in range(steps):
        _ = model(inputs)
    torch.cuda.synchronize()
    elapsed = time.perf_counter() - start

    return {
        "baseline_allocated_gib": baseline / (1024 ** 3),
        "peak_allocated_gib": (
            torch.cuda.max_memory_allocated() / (1024 ** 3)
        ),
        "peak_reserved_gib": (
            torch.cuda.max_memory_reserved() / (1024 ** 3)
        ),
        "tokens_per_second": (
            inputs.shape[0] * inputs.shape[1] * steps / elapsed
        ),
    }
~~~

Code giả định inputs có shape \([B,L,\ldots]\), mỗi sample đóng góp \(L\) tokens và model xử lý toàn bộ tokens. Với padding, masked tokens hoặc modality khác, thay numerator bằng số đơn vị hữu ích thực tế. Đây là peak của inference workload trong process hiện tại; training cần đo cả forward, backward và optimizer step.

`max_memory_allocated` đo tensor memory được allocator cấp phát; `max_memory_reserved` bao gồm các blocks caching allocator giữ lại. Ghi baseline và peak để diễn giải memory delta. Nếu đo training, reset gradients/optimizer state theo protocol nhất quán và không trộn memory initialization vào từng model.

## 30. Đo training throughput và convergence

Training efficiency không chỉ là step time. Ghi:
- Seconds per training step.
- Tokens/frames/nodes processed per second.
- Tổng accelerator-hours để đạt quality mục tiêu.
- Peak memory.
- Training loss và validation quality theo steps/tokens.
- Số steps đến convergence hoặc early stopping.

Một kiến trúc có step time nhanh hơn nhưng cần nhiều steps hơn để đạt cùng quality có thể tốn tổng compute lớn hơn. Vì vậy, so sánh nên dùng quality-versus-compute curve và time-to-target-quality, không chỉ một step đơn lẻ.

## 31. Worked example: ba kiến trúc trên nhiều lengths

Giả sử cùng một task sequence classification, cùng hardware và một protocol parameter-matched. Số liệu dưới đây hoàn toàn giả định để minh họa cách đọc bảng:

| Architecture | Length | Validation F1 | Inference p50 | Peak memory |
|---|---:|---:|---:|---:|
| Transformer | 1K | 91.8 | 8 ms | 2.1 GiB |
| Selective SSM | 1K | 91.2 | 9 ms | 1.5 GiB |
| Hybrid | 1K | 91.7 | 9 ms | 1.7 GiB |
| Transformer | 4K | 92.0 | 24 ms | 3.8 GiB |
| Selective SSM | 4K | 91.8 | 15 ms | 2.0 GiB |
| Hybrid | 4K | 92.1 | 17 ms | 2.5 GiB |
| Transformer | 16K | 91.6 | 112 ms | 10.8 GiB |
| Selective SSM | 16K | 91.5 | 38 ms | 3.1 GiB |
| Hybrid | 16K | 92.0 | 51 ms | 4.6 GiB |

Diễn giải:
- Ở 1K, khác biệt latency/memory nhỏ; Transformer có p50 thấp nhất trong ví dụ.
- Ở 4K và 16K, SSM có memory/latency thấp hơn Transformer.
- Hybrid có F1 cao nhất ở 4K/16K, với chi phí giữa hai nhóm.
- Transformer F1 ở 16K giảm nhẹ so với 4K; cần kiểm tra nguyên nhân như context dilution, positional behavior hoặc data distribution, không quy ngay cho complexity.
- Nếu memory budget là 5 GiB và p50 limit là 60 ms ở 16K, SSM và Hybrid khả thi; Transformer không khả thi theo hai giới hạn này.
- Nếu F1 floor là 91.8, SSM không đạt ở 16K trong ví dụ; Hybrid đạt và có thể là lựa chọn hợp lệ.

Bảng này không phải kết luận phổ quát. Một benchmark khác, kernel khác hoặc task retrieval có thể đảo thứ tự quality và speed.

## 32. Đọc quality–efficiency curves

Thay vì chỉ so một điểm, vẽ:
- F1/accuracy/perplexity theo sequence length.
- p50/p95 latency theo sequence length.
- Peak memory theo sequence length.
- Throughput theo sequence length.
- Quality theo training compute.
- Quality theo peak memory hoặc cost.

Các đường cong cho biết nơi kiến trúc bắt đầu mất khả năng mở rộng. Đường latency có thể gần tuyến tính ở một khoảng rồi tăng mạnh khi batch không còn vừa memory; đường memory có thể có discontinuities do kernel workspace hoặc allocator behavior.

Không fit một đường complexity từ vài điểm rồi ngoại suy quá xa. Cần đo ở vùng lengths thực sự quan trọng cho ứng dụng.

## 33. Ablation cho kiến trúc lai

Nếu hybrid có kết quả tốt, cần biết phần nào tạo ra lợi ích. Ablations có thể gồm:
- Thay đổi tỷ lệ SSM layers và attention layers.
- Thay đổi vị trí attention blocks (đầu, giữa, cuối).
- Full attention so với local/window attention.
- Thay đổi window size.
- Thay đổi state dimension.
- Bỏ một nhánh hoặc một loại mixing.
- Thay đổi số global attention layers trong khi giữ parameter/compute budget gần nhau.

Mỗi ablation chỉ nên thay đổi một nhóm yếu tố chính và cần ghi lại parameter count, FLOPs/compute, latency, memory cùng quality. Nếu tăng số attention layers đồng thời tăng parameters và training compute, không thể tách riêng nguyên nhân cải thiện.

## 34. Profiling và xác định bottleneck

Khi latency thực tế khác dự đoán, profiler giúp xác định:
- Attention kernels hay selective scan chiếm thời gian.
- MLP/projection layers có chiếm phần lớn FLOPs không.
- Kernel launch overhead có lớn với chuỗi ngắn không.
- Memory bandwidth hoặc cache misses có giới hạn throughput không.
- Padding, data loading hoặc preprocessing có lãng phí không.
- Có graph breaks, fallback kernels hoặc synchronization thừa không.

So sánh tổng thời gian model và breakdown theo operators. Đừng tối ưu một kernel nhỏ nếu nó chỉ chiếm tỷ lệ rất thấp trong end-to-end latency.

## 35. Điều kiện triển khai và streaming

Kiến trúc phù hợp còn phụ thuộc cách hệ thống nhận dữ liệu:
- **Batch offline:** toàn bộ chuỗi có sẵn, throughput thường quan trọng.
- **Interactive:** cần latency thấp cho từng request.
- **Streaming:** input đến theo chunks, state phải được duy trì.
- **Long-context generation:** cache/state memory tăng theo số sessions.
- **Edge:** RAM/VRAM, năng lượng và cold start bị giới hạn.

SSM có thể phù hợp streaming khi recurrent state được duy trì giữa chunks. Transformer cũng có thể streaming bằng causal attention và KV cache, nhưng cache growth và memory management cần được tính. Hybrid phải có policy rõ về state/cache cho từng thành phần.

## 36. Các lỗi thường gặp khi so sánh

| Lỗi | Hệ quả | Cách khắc phục |
|---|---|---|
| Chỉ so Big-O | Bỏ qua constants và kernel quality | Benchmark trên hardware mục tiêu |
| Dùng một sequence length | Không thấy scaling behavior | Đo nhiều length buckets |
| Chỉ đo perplexity | Bỏ qua exact retrieval/long-range task | Thêm task-specific tests |
| Không kiểm soát tokenizer/patching | Số tokens khác nhau | Cố định preprocessing hoặc công bố khác biệt |
| Chỉ parameter-match | Compute có thể khác lớn | Báo compute/time và deployment-matched results |
| So training steps thay wall-clock | Bỏ qua step time khác nhau | Báo tokens/s và time-to-target |
| Dùng batch khác nhau | Latency/throughput không cùng điều kiện | Cố định workload hoặc báo từng operating point |
| Bỏ qua KV cache/state memory | Đánh giá thiếu serving footprint | Đo cache/state theo context và batch |
| Dùng FlashAttention để tuyên bố quadratic cost biến mất | Nhầm memory efficiency với arithmetic complexity | Phân biệt memory IO và FLOPs |
| Chỉ báo mean latency | Che giấu tail | Báo p50/p95/p99 |
| Không chạy nhiều seeds | Kết luận bị ảnh hưởng randomness | Báo variance/confidence intervals |
| Gộp lỗi OOM vào quality score | Không phân biệt feasibility và accuracy | Báo OOM/timeout riêng |

## 37. Bài tập thực hành

### Bài A — Complexity theo sequence length

Giả sử \(D\) cố định, so Transformer full attention có attention cost tỷ lệ \(L^2D\) với selective SSM có cost tỷ lệ \(LD^2\).

1. Khi tăng \(L\) từ 2K lên 8K, attention term tăng bao nhiêu lần?
2. SSM sequence term tăng bao nhiêu lần?
3. Vì sao không thể từ đó kết luận SSM luôn nhanh hơn?

### Bài B — KV cache

Một Transformer decoder có 32 layers, batch 2, 16 KV heads, head dimension 64, context 4096 và BF16.

1. Tính KV cache theo bytes.
2. Đổi sang GiB.
3. Nếu chuyển sang 4 KV heads và giữ các yếu tố khác, cache đổi thế nào?

### Bài C — Chọn kiến trúc theo workload

Một hệ thống có hai tác vụ:
- Tác vụ 1: streaming audio chunks, phải giữ state và trả kết quả nhanh.
- Tác vụ 2: document QA, cần truy xuất chính xác đoạn văn ở bất kỳ vị trí nào trong context dài.

1. Nêu kiến trúc nào đáng benchmark trước cho từng task.
2. Vì sao không nên chọn một kiến trúc duy nhất chỉ dựa trên memory?
3. Với hybrid, cần ablation gì?

### Bài D — Parameter-matched và compute-matched

Transformer và SSM có số parameters gần bằng nhau. Ở sequence length dài, Transformer training mất gấp đôi thời gian.

1. Đây còn là parameter-matched experiment không?
2. Có thể kết luận chất lượng tốt hơn của model nào chỉ từ cùng parameter count không?
3. Cần bổ sung protocol nào?

### Bài E — Đọc bảng kết quả

Ở length 16K, giả sử:
- Transformer F1 = 91.6, p50 = 112 ms, peak = 10.8 GiB.
- Selective SSM F1 = 91.5, p50 = 38 ms, peak = 3.1 GiB.
- Hybrid F1 = 92.0, p50 = 51 ms, peak = 4.6 GiB.

Ứng dụng yêu cầu F1 ít nhất 91.8, p50 không quá 60 ms và memory không quá 5 GiB.

1. Candidate nào khả thi?
2. Vì sao SSM dù nhanh nhất vẫn không được chọn?
3. Nếu F1 floor giảm xuống 91.4, các candidate khả thi thay đổi thế nào?

### Bài F — Benchmark latency

Một benchmark CUDA dùng timer CPU nhưng không synchronize trước khi đọc thời gian.

1. Vấn đề gì có thể xảy ra?
2. Nêu cách đo microbenchmark latency đúng hơn.
3. Vì sao load test vẫn cần thiết?

### Bài G — Quality theo length

Model A đạt F1 cao hơn ở 1K nhưng giảm mạnh ở 16K; Model B hơi thấp hơn ở 1K nhưng ổn định ở 16K.

1. Vì sao average F1 có thể che giấu khác biệt quan trọng?
2. Cần báo những length-specific metrics nào?
3. Làm thế nào đánh giá nếu production có phân phối lengths không đồng đều?

### Bài H — Thiết kế một thí nghiệm đầy đủ

Bạn cần so sánh Transformer, selective SSM và hybrid cho time-series forecasting.

1. Nêu preprocessing và data controls cần giữ.
2. Đề xuất quality metrics theo forecast horizon.
3. Nêu latency, throughput, memory và training-efficiency metrics.
4. Chọn ít nhất hai protocol fairness và giải thích.

## 38. Tự đối chiếu

**Bài A:** Sequence length tăng từ 2K lên 8K là tăng 4 lần. Attention term tỷ lệ \(L^2\) tăng \(4^2=16\) lần; SSM sequence term tỷ lệ \(L\) tăng 4 lần khi các dimensions khác giữ nguyên. Không thể kết luận SSM luôn nhanh hơn vì hệ số tính toán, state dimension, projection/MLP costs, kernel quality, hardware utilization và sequence length crossover đều ảnh hưởng latency thực.

**Bài B:** KV cache:
\[
M=2\times2\times4096\times32\times16\times64\times2
=1{,}073{,}741{,}824\text{ bytes}=1\text{ GiB}.
\]
Giảm KV heads từ 16 xuống 4 làm cache còn một phần tư, tức 256 MiB, nếu các yếu tố khác giữ nguyên.

**Bài C:** Với streaming audio, nên benchmark SSM chọn lọc trước vì recurrent state phù hợp xử lý chunks liên tục; hybrid là ứng viên khi cần thêm global context. Với document QA exact retrieval, nên benchmark Transformer full attention và hybrid trước, đồng thời đưa SSM vào để đo khả năng giữ/truy xuất facts dài hạn. Không chọn chỉ theo memory vì retrieval accuracy, latency, context length và task constraints đều quan trọng. Với hybrid, ablate số/vị trí attention layers, local window, state dimension và tỷ lệ SSM/attention.

**Bài D:** Đây vẫn là parameter-matched experiment vì số parameters gần bằng nhau. Không thể kết luận chất lượng model nào tốt hơn chỉ từ parameter count vì training compute/time và convergence có thể khác. Bổ sung compute-matched hoặc deployment-matched protocol, đồng thời báo quality theo training FLOPs/accelerator-hours và time-to-target-quality.

**Bài E:** Chỉ Hybrid khả thi với F1 ít nhất 91.8, p50 không quá 60 ms và memory không quá 5 GiB. SSM nhanh nhất nhưng F1 91.5 không đạt quality floor. Nếu F1 floor giảm xuống 91.4, SSM và Hybrid đều khả thi; Transformer vẫn vi phạm p50 và memory.

**Bài F:** GPU kernel chạy bất đồng bộ nên timer CPU có thể chỉ đo thời gian enqueue, thấp hơn latency thực. Dùng CUDA events trên stream hoặc synchronize trước/sau vùng đo. Load test vẫn cần để đo queueing, batching delay, concurrency, throughput và tail latency của end-to-end service.

**Bài G:** Average F1 có thể bị chi phối bởi buckets phổ biến và che giấu suy giảm ở chuỗi dài. Báo F1 theo từng length bucket, sample count, latency, memory, throughput và OOM/timeout. Nếu production có phân phối lengths không đều, tính thêm metric weighted theo traffic mix thực, đồng thời giữ bảng per-bucket để không che giấu nhóm ít gặp.

**Bài H:** Giữ cùng sampling interval, windowing, feature order, missing-value policy, normalization (fit trên train only), chronological split, forecast horizons và target definitions; tránh leakage giữa các cửa sổ train/validation/test. Dùng MAE/RMSE/sMAPE hoặc MASE theo từng horizon và aggregate phù hợp. Đo p50/p95 latency theo window length, series/timesteps per second, peak training/inference memory, training step time, tokens/steps per second và time-to-target-quality. Có thể dùng parameter-matched để so ở quy mô model tương đương và deployment-matched để so trong cùng SLA/memory budget; compute-matched bổ sung góc nhìn hiệu quả huấn luyện.


## 39. Ghi nhớ

- Transformer dùng self-attention để tạo tương tác trực tiếp giữa các vị trí; full attention có arithmetic term tăng theo \(L^2\).
- SSM cập nhật hidden state theo chuỗi; selective SSM làm một số tham số cập nhật phụ thuộc input.
- Parallel scan giúp thực hiện các phép cập nhật trạng thái hiệu quả trên phần cứng song song.
- Selective SSM thường có sequence cost gần tuyến tính theo \(L\) khi dimensions cố định, nhưng không bảo đảm latency thấp hơn ở mọi length/hardware.
- FlashAttention giảm memory materialization và data movement cho attention; full attention vẫn có arithmetic complexity bậc hai theo \(L\).
- Transformer KV cache thường tăng theo context length; SSM recurrent state có thể cố định theo chiều dài lịch sử trong streaming; hybrid cần tính cả hai.
- Hybrid có thể cân bằng global interactions và sequence efficiency, nhưng tỷ lệ/vị trí attention phải được ablate.
- Chất lượng phải đo theo loại task: local, long-range, exact retrieval, forecasting horizon, speech metrics và downstream performance.
- Benchmark cần parameter-matched, compute-matched và deployment-matched views; không protocol nào thay thế hoàn toàn hai protocol còn lại.
- Đo nhiều sequence lengths, quality, latency p50/p95/p99, throughput, training time và peak memory trên runtime/hardware mục tiêu.
- Dùng nhiều seeds và confidence intervals khi khác biệt nhỏ; ghi riêng OOM/timeout.
- Chọn kiến trúc theo quality floor, SLA, memory budget, streaming constraints và cost của workload thực.

So sánh kiến trúc chuỗi là bài toán đo lường đa mục tiêu. Transformer, selective SSM và hybrid có những cơ chế và scaling behavior khác nhau; lựa chọn tốt cần được chứng minh bằng benchmark cùng dữ liệu, ngân sách và điều kiện triển khai, đồng thời kiểm tra chất lượng ở đúng độ dài chuỗi mà hệ thống sẽ gặp.

