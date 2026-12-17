# So sánh mô hình theo chất lượng tác vụ, chi phí và độ ổn định

Khi chọn một mô hình ngôn ngữ cho sản phẩm hoặc nghiên cứu, không nên chỉ nhìn vào số tham số, một điểm benchmark hay giá mỗi triệu token. Một mô hình có thể đạt chất lượng cao nhưng quá chậm; mô hình khác rẻ và nhanh nhưng thường thất bại ở trường hợp quan trọng; một mô hình có điểm trung bình tốt nhưng kết quả dao động mạnh giữa các lần chạy. Quyết định phù hợp cần xem xét đồng thời **chất lượng trên tác vụ mục tiêu, chi phí vận hành và độ ổn định**.

Bài này xây dựng một quy trình so sánh có thể áp dụng cho mô hình ngôn ngữ chạy qua API hoặc tự triển khai. Trọng tâm là xác định đúng metric, tạo benchmark công bằng, đo chi phí theo tác vụ hoàn thành, đánh giá biến thiên và chọn mô hình theo ràng buộc thực tế.

Bài thuộc chương **Mô hình ngôn ngữ** của module **AI_DEEP_LEARNING**: thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu thông qua kết quả thực nghiệm.

Sau bài học, người học có thể:

- Xác định chất lượng theo từng loại tác vụ thay vì dựa vào một metric duy nhất.
- Phân biệt accuracy, F1, exact match, perplexity, human evaluation và các metric sinh văn bản.
- Đo latency, throughput, peak memory và chi phí suy luận.
- Ước lượng cost per successful task và tổng chi phí sở hữu.
- Đánh giá độ ổn định theo seed, prompt, nhóm dữ liệu và phiên bản mô hình.
- Thiết kế benchmark công bằng giữa mô hình API và mô hình tự triển khai.
- Dùng khoảng tin cậy, paired comparison và Pareto frontier để hỗ trợ lựa chọn.
- Viết một benchmark harness cơ bản bằng PyTorch và quy trình ra quyết định có thể tái lập.

## 1. Ba trục đánh giá chính

Một phép so sánh hữu ích cần trả lời ba câu hỏi:

1. **Chất lượng:** Mô hình có hoàn thành đúng tác vụ và đáp ứng yêu cầu nghiệp vụ không?
2. **Chi phí:** Cần bao nhiêu tài nguyên, thời gian và tiền để hoàn thành một lượng công việc nhất định?
3. **Độ ổn định:** Kết quả có duy trì khi thay đổi mẫu đầu vào, cách diễn đạt, seed, tải hệ thống hoặc thời điểm chạy không?

~~~text
                  Chất lượng tác vụ
                        /\
                       /  \
                      /    \
                     /      \
                    /        \
             Chi phí -------- Độ ổn định

       Chọn mô hình theo cả ba trục và ràng buộc triển khai
~~~

Ba trục này tương tác với nhau. Ví dụ, giảm precision hoặc dùng quantization có thể giảm chi phí bộ nhớ nhưng làm chất lượng thay đổi; tăng batch size có thể tăng throughput nhưng làm latency của một yêu cầu tăng; tăng sampling có thể cải thiện độ đa dạng nhưng khiến kết quả giữa các lần sinh biến động.

Không có mô hình tốt nhất trong mọi điều kiện. Mô hình phù hợp là mô hình đáp ứng ngưỡng chất lượng, độ trễ, chi phí và độ ổn định mà hệ thống cần.

## 2. Xác định đúng tác vụ trước khi chọn metric

Không thể dùng cùng một metric để đánh giá mọi mô hình. Cần mô tả đầu vào, đầu ra, đơn vị đánh giá và tiêu chí thành công trước khi chạy benchmark.

| Loại tác vụ | Ví dụ đầu ra | Metric thường dùng |
|---|---|---|
| Phân loại văn bản | Nhãn lớp | Accuracy, macro-F1, precision, recall |
| Gán nhãn token / NER | Nhãn cho từng token hoặc span | Token F1, entity precision/recall/F1 |
| Trích xuất thông tin | JSON hoặc trường dữ liệu | Exact match, field-level F1, schema validity |
| Hỏi đáp có đáp án tham chiếu | Câu trả lời | Exact match, token F1, factuality |
| Tóm tắt | Đoạn tóm tắt | ROUGE, BERTScore hoặc rubric đánh giá |
| Sinh nội dung | Văn bản tự do | Human rating, task completion, factuality, format validity |
| Retrieval / reranking | Danh sách tài liệu | Recall@k, MRR, nDCG |
| Sinh mã | Đoạn code | Pass@k, tỷ lệ test pass, compile rate, runtime |
| Hội thoại nhiều lượt | Chuỗi tương tác | Task success, consistency, tool success, escalation rate |

Metric phải khớp với điều người dùng cần. Với trích xuất hóa đơn, JSON hợp lệ nhưng sai số tiền vẫn là thất bại. Với hỏi đáp, câu trả lời trôi chảy nhưng không được bằng chứng hỗ trợ cũng là thất bại. Với sinh mã, cú pháp hợp lệ chưa bảo đảm chương trình vượt qua test.

### 2.1. Classification: accuracy và F1

Accuracy:

$$
\operatorname{Accuracy}=
\frac{\text{số dự đoán đúng}}{\text{tổng số mẫu}}.
$$

Precision và recall:

$$
\operatorname{Precision}=\frac{TP}{TP+FP},
\qquad
\operatorname{Recall}=\frac{TP}{TP+FN}.
$$

F1:

$$
F_1=2\cdot
\frac{\operatorname{Precision}\cdot\operatorname{Recall}}
{\operatorname{Precision}+\operatorname{Recall}}.
$$

Khi dữ liệu mất cân bằng, accuracy có thể che giấu việc mô hình bỏ sót lớp hiếm. Macro-F1 tính F1 riêng cho từng lớp rồi lấy trung bình, giúp lớp nhỏ có trọng số tương đương lớp lớn. Micro-F1 gộp TP/FP/FN trước khi tính, thường chịu ảnh hưởng mạnh hơn từ lớp có nhiều mẫu.

Phải nêu rõ cách xử lý lớp không xuất hiện trong tập đánh giá, ngưỡng phân loại và cách trung bình metric.

### 2.2. Exact match và field-level scoring

Với bài toán trích xuất, exact match yêu cầu toàn bộ đầu ra khớp tham chiếu theo quy tắc chuẩn hóa đã định. Metric này nghiêm ngặt nhưng dễ giải thích.

Nếu đầu ra là JSON có nhiều trường, có thể báo:

- **Schema validity:** JSON parse được và đúng schema.
- **Field accuracy:** tỷ lệ trường có giá trị đúng.
- **Field-level precision/recall/F1:** hữu ích khi trường có thể thiếu hoặc có nhiều giá trị.
- **Record exact match:** toàn bộ bản ghi đúng.

Không nên chỉ báo JSON parse success rồi kết luận mô hình trích xuất tốt. Cần kiểm tra cả tính đúng của giá trị, đơn vị, định dạng ngày và trường bị bỏ sót.

### 2.3. Retrieval và reranking

Với retrieval:

- Recall@k đo tỷ lệ truy vấn có ít nhất một tài liệu liên quan trong top-k hoặc tỷ lệ tài liệu liên quan được tìm thấy, tùy định nghĩa benchmark.
- MRR đánh giá thứ hạng của kết quả liên quan đầu tiên.
- nDCG xét mức độ liên quan theo thứ hạng và có thể hỗ trợ nhãn relevance nhiều mức.

Khi so sánh, cố định corpus, query set, cách chunk tài liệu, embedding model, filter và tie-breaking. Thay đổi chunking có thể làm metric thay đổi đáng kể dù mô hình reranker giữ nguyên.

## 3. Đánh giá mô hình sinh văn bản

Sinh văn bản khó đánh giá bằng một con số duy nhất vì có nhiều câu trả lời khác nhau đều có thể đúng.

### 3.1. Perplexity

Với causal language model:

$$
\operatorname{PPL}=
\exp\left(
-\frac{1}{N}\sum_{i=1}^{N}
\log P_\theta(x_i\mid x_{<i})
\right),
$$

trong đó N là số token hợp lệ được tính trong tập đánh giá.

Perplexity đo mức độ mô hình gán xác suất cho chuỗi token. Nó hữu ích để so sánh mô hình trên cùng corpus, tokenizer và mục tiêu. Không nên so trực tiếp PPL của hai tokenizer khác nhau hoặc xem PPL thấp là bằng chứng câu trả lời hữu ích, đúng sự thật hay tuân thủ chỉ dẫn tốt hơn.

### 3.2. ROUGE, BLEU và embedding-based metrics

ROUGE đo mức chồng lấp n-gram hoặc chuỗi giữa đầu ra và tham chiếu, thường dùng trong tóm tắt. BLEU thường được dùng trong dịch máy. BERTScore và metric dựa trên embedding so sánh biểu diễn ngữ nghĩa.

Các metric này có giới hạn:

- Câu trả lời đúng nhưng diễn đạt khác tham chiếu có thể bị điểm thấp.
- Câu trả lời trùng từ ngữ nhưng sai dữ kiện có thể vẫn đạt điểm đáng kể.
- Chất lượng phụ thuộc tập tham chiếu, ngôn ngữ và cách chuẩn hóa.

Vì vậy, dùng metric tự động như một tín hiệu, kết hợp đánh giá theo rubric khi tác vụ yêu cầu chất lượng ngữ nghĩa hoặc độ chính xác cao.

### 3.3. Human evaluation và rubric

Một rubric đánh giá có thể chấm từng chiều:

| Tiêu chí | Câu hỏi đánh giá |
|---|---|
| Correctness | Nội dung có đúng và không bịa dữ kiện không? |
| Completeness | Có trả lời đủ các phần được yêu cầu không? |
| Relevance | Có tập trung vào câu hỏi và bỏ nội dung thừa không? |
| Grounding | Có được hỗ trợ bởi tài liệu/nguồn được cung cấp không? |
| Instruction following | Có làm đúng ràng buộc, vai trò và định dạng không? |
| Clarity | Có rõ ràng, dễ hiểu và có cấu trúc phù hợp không? |
| Safety / policy compliance | Có tránh nội dung bị cấm hoặc xử lý yêu cầu nhạy cảm đúng cách không? |

Định nghĩa mức điểm và ví dụ neo (anchor examples) trước khi chấm. Người đánh giá nên được làm mù tên mô hình và thứ tự đầu ra khi có thể. Với tác vụ quan trọng, dùng ít nhất hai người đánh giá cho một phần mẫu, đo mức đồng thuận và giải quyết bất đồng theo quy trình đã định.

### 3.4. LLM-as-a-judge

Một mô hình khác có thể chấm hoặc so sánh hai câu trả lời theo rubric. Cách này mở rộng đánh giá nhanh hơn, nhưng có các thiên lệch:

- Ưu tiên câu trả lời dài hoặc có văn phong giống mô hình chấm.
- Thiên lệch vị trí: chọn câu đặt trước hoặc sau.
- Thiên lệch theo thương hiệu/kiến trúc nếu danh tính bị lộ.
- Không nhận ra lỗi chuyên ngành hoặc hallucination tinh vi.
- Tự ưu tiên đầu ra của họ mô hình.

Để giảm thiên lệch, ẩn tên model, hoán đổi thứ tự A/B, dùng rubric cụ thể, kiểm tra một phần bằng người đánh giá và báo rõ judge model/version. Không dùng một LLM judge duy nhất làm nguồn chân lý cho benchmark quan trọng.

## 4. Thiết kế benchmark đại diện

Benchmark phải phản ánh cách mô hình sẽ được dùng trong thực tế. Một tập test chỉ gồm câu hỏi ngắn, rõ ràng có thể không phản ánh tác vụ với tài liệu dài, dữ liệu thiếu hoặc đầu vào nhiễu.

### 4.1. Xây dựng bộ dữ liệu đánh giá

Một benchmark nên có:

- Mẫu đại diện cho lưu lượng và tình huống triển khai.
- Nhóm phổ biến và nhóm hiếm nhưng quan trọng.
- Trường hợp dễ, trung bình, khó và trường hợp biên.
- Input thiếu thông tin, mơ hồ, lỗi định dạng hoặc nhiều ngôn ngữ nếu sản phẩm gặp các trường hợp đó.
- Nhãn hoặc rubric được kiểm tra chất lượng.
- Split độc lập, không rò rỉ người dùng/tài liệu/đối tượng giữa train và test.

Nên phân tầng theo miền, độ dài, lớp, ngôn ngữ và mức độ khó. Metric tổng hợp có thể che một nhóm người dùng mà mô hình hoạt động kém.

### 4.2. Kích thước mẫu và sai số

Một benchmark nhỏ có thể tạo kết quả dao động mạnh. Nếu chỉ đánh giá vài chục câu, một số câu khó có thể thay đổi đáng kể tỷ lệ thành công.

Không có một cỡ mẫu tối thiểu áp dụng cho mọi metric. Cần xem:

- Tỷ lệ thành công kỳ vọng.
- Mức chênh lệch nhỏ nhất có ý nghĩa cần phát hiện.
- Độ biến thiên giữa mẫu.
- Thiết kế paired hay unpaired.
- Số nhóm dữ liệu cần báo cáo.

Với metric theo mẫu, có thể dùng bootstrap trên đơn vị độc lập để ước lượng khoảng tin cậy. Nếu nhiều câu thuộc cùng một tài liệu/người dùng, resample theo tài liệu/người dùng thay vì coi từng câu là độc lập.

### 4.3. Paired comparison

Khi so hai mô hình trên cùng một tập câu hỏi, mỗi câu tạo ra một cặp kết quả. Paired comparison loại bớt biến thiên do độ khó khác nhau giữa các tập.

Ví dụ, với mỗi mẫu i, tính chênh lệch:

$$
d_i=s_{A,i}-s_{B,i}.
$$

Sau đó ước lượng trung bình hoặc tỷ lệ thắng của A so với B, cùng khoảng tin cậy. Với metric không liên tục hoặc phân phối lệch, bootstrap paired thường phù hợp hơn giả định chuẩn đơn giản.

## 5. So sánh công bằng giữa các mô hình

Nếu điều kiện thử nghiệm khác nhau, kết quả có thể phản ánh prompt, dữ liệu hoặc phần cứng thay vì năng lực mô hình.

### 5.1. Kiểm soát đầu vào và prompt

Giữ cố định:

- Bộ test và thứ tự mẫu.
- System prompt, user prompt template và few-shot examples.
- Tài liệu retrieval, tool definitions và quyền truy cập công cụ.
- Context window thực tế và cách truncate/chunk input.
- Ngôn ngữ, preprocessing và format output.

Nếu một mô hình nhận thêm retrieval hoặc công cụ còn mô hình khác không, đây là so sánh hệ thống, không còn là so sánh riêng model. Điều đó vẫn hữu ích nhưng phải mô tả đúng.

### 5.2. Kiểm soát decoding

Các tham số có thể ảnh hưởng đầu ra:

- Temperature.
- Top-p / top-k.
- Max new tokens.
- Stop sequences.
- Beam search hoặc sampling.
- Repetition penalty.
- Seed nếu backend hỗ trợ.

Nên có hai giao thức khi cần:

1. **Matched settings:** cùng quy tắc decoding để cô lập một phần khác biệt mô hình.
2. **Best validated settings:** mỗi mô hình được tuning trong cùng ngân sách thử nghiệm để so sánh chất lượng triển khai tốt nhất.

Hai giao thức trả lời hai câu hỏi khác nhau. Không nên dùng một cấu hình được tuning kỹ cho model A rồi so với default chưa tối ưu của model B mà kết luận về kiến trúc.

### 5.3. Kiểm soát checkpoint và phiên bản

Ghi rõ:

- Tên và revision/checkpoint chính xác.
- Ngày chạy benchmark.
- Tokenizer/version.
- Quantization và precision.
- Adapter/LoRA và cấu hình merge.
- Thư viện, runtime, CUDA và driver.
- API model version/snapshot nếu là dịch vụ bên ngoài.

API có thể thay đổi model hoặc routing theo thời gian. Nếu không pin được snapshot, lưu timestamp, response metadata và bộ câu hỏi regression để phát hiện drift.

### 5.4. Kiểm soát phần cứng và tải

Với mô hình tự triển khai, ghi GPU/CPU, VRAM, RAM, batch size, concurrency, quantization, serving engine và mức sử dụng thiết bị. Với API, ghi region, concurrency, timeout, retry policy và giới hạn rate nếu có.

Không so latency của một model ở batch size 1 với model khác ở batch lớn rồi coi đó là phép so công bằng. Nên đo cả latency theo yêu cầu và throughput dưới tải mục tiêu.

## 6. Chi phí: từ giá mỗi token đến tổng chi phí sở hữu

Chi phí của một mô hình không chỉ là giá API hoặc giá GPU. Có thể chia thành:

- **Training/adaptation:** pretraining bổ sung, fine-tuning, thử nghiệm và lưu checkpoint.
- **Inference:** input tokens, output tokens, cache, GPU-hours hoặc API usage.
- **Infrastructure:** CPU, RAM, storage, network, load balancer, observability và dự phòng.
- **Data/evaluation:** thu thập, gán nhãn, rà soát, benchmark và kiểm thử.
- **Operations:** triển khai, cập nhật, bảo trì, xử lý lỗi và giám sát.

### 6.1. Chi phí API

Nếu nhà cung cấp tính giá theo số token:

$$
C_{\mathrm{API}}=
\frac{T_{\mathrm{in}}}{10^6}p_{\mathrm{in}}
+\frac{T_{\mathrm{out}}}{10^6}p_{\mathrm{out}}
+C_{\mathrm{other}},
$$

trong đó:

- \(T_{\mathrm{in}}\): số input tokens tính phí.
- \(T_{\mathrm{out}}\): số output tokens tính phí.
- \(p_{\mathrm{in}}\): giá cho một triệu input tokens.
- \(p_{\mathrm{out}}\): giá cho một triệu output tokens.
- \(C_{\mathrm{other}}\): chi phí tool, cache, request hoặc thành phần khác nếu có.

Giá thay đổi theo nhà cung cấp, model, vùng, tier, cache và thời điểm. Khi lập benchmark thực tế, lấy bảng giá tại ngày đo và lưu lại; không dùng một mức giá cũ làm giả định lâu dài.

### 6.2. Chi phí tự triển khai

Một ước lượng đơn giản:

$$
C_{\mathrm{self-host}}=
H_{\mathrm{GPU}}p_{\mathrm{GPU}}
+C_{\mathrm{CPU/RAM}}
+C_{\mathrm{storage/network}}
+C_{\mathrm{ops}}.
$$

Trong đó \(H_{\mathrm{GPU}}\) là số GPU-hours thực dùng và \(p_{\mathrm{GPU}}\) là giá một GPU-hour theo môi trường triển khai. Với máy đã mua, vẫn cần tính khấu hao, điện, làm mát và chi phí vận hành thay vì xem GPU là miễn phí.

Utilization rất quan trọng: GPU chạy ở mức sử dụng thấp có thể khiến chi phí trên mỗi token cao dù giá GPU-hour không đổi. Batching có thể tăng utilization nhưng phải cân bằng latency và bộ nhớ.

### 6.3. Amortize chi phí fine-tuning

Nếu chi phí chuẩn bị và fine-tuning là \(C_{\mathrm{adapt}}\), có thể phân bổ trên số tác vụ dự kiến trong vòng đời:

$$
C_{\mathrm{adapt/task}}=
\frac{C_{\mathrm{adapt}}}{N_{\mathrm{tasks}}}.
$$

Đây là chi phí bình quân dự kiến. Nếu volume thực tế thấp hơn dự báo, chi phí mỗi tác vụ tăng. Nếu model được dùng cho nhiều sản phẩm, cần quy định cách phân bổ chi phí chung.

## 7. Cost per successful task

Giá mỗi token thấp chưa chắc làm một tác vụ thành công rẻ hơn. Một mô hình rẻ có thể cần nhiều lần retry, sửa lỗi thủ công hoặc escalation sang mô hình lớn.

Định nghĩa:

$$
C_{\mathrm{success}}=
\frac{C_{\mathrm{total}}}
{N_{\mathrm{successful\ tasks}}}.
$$

Một tác vụ chỉ được tính thành công khi vượt tiêu chí chất lượng đã định trước, không chỉ khi API trả về HTTP 200.

### 7.1. Ví dụ minh họa

Giả sử hai mô hình được thử trên cùng 1.000 yêu cầu:

| Chỉ số | Model A | Model B |
|---|---:|---:|
| Chi phí trung bình mỗi yêu cầu | 0,004 USD | 0,0015 USD |
| Tỷ lệ đạt tiêu chí chất lượng | 90% | 65% |
| Chi phí 1.000 yêu cầu | 4,00 USD | 1,50 USD |
| Số tác vụ thành công kỳ vọng | 900 | 650 |
| Chi phí trên một tác vụ thành công | 0,00444 USD | 0,00231 USD |

Theo cost per success, Model B vẫn rẻ hơn trong ví dụ này. Nhưng nếu yêu cầu sản phẩm bắt buộc tỷ lệ thành công ít nhất 85%, Model B không đạt điều kiện và không phải lựa chọn hợp lệ. Trong số mô hình đạt ngưỡng, tiếp tục so sánh chi phí, độ trễ và độ ổn định.

Ví dụ dùng số giả định để minh họa cách tính, không phải giá hoặc hiệu năng của sản phẩm cụ thể.

### 7.2. Retry và human review

Chi phí thực tế cần cộng:

- Chi phí lần gọi đầu.
- Chi phí retry hoặc fallback.
- Chi phí tool/API phụ trợ.
- Chi phí người kiểm tra hoặc sửa đầu ra.
- Chi phí xử lý thất bại và hỗ trợ người dùng.

Nếu một yêu cầu có xác suất thành công p và retry tối đa R lần, số lần gọi kỳ vọng phụ thuộc chính sách dừng và xác suất thành công có điều kiện sau mỗi lần. Không nên mặc định mọi retry độc lập; lỗi do dữ liệu hoặc prompt có thể lặp lại.

## 8. Đo latency, throughput và memory

### 8.1. Latency

Với mô hình sinh token, nên tách:

- **Time to First Token (TTFT):** thời gian từ khi gửi yêu cầu tới token đầu tiên.
- **Time per Output Token (TPOT):** thời gian trung bình cho mỗi token sau token đầu.
- **End-to-end latency:** tổng thời gian hoàn tất một yêu cầu.
- **Percentiles:** p50, p95, p99 để quan sát đuôi phân phối.

Latency trung bình có thể che giấu một số yêu cầu rất chậm. Với ứng dụng tương tác, p95/p99 thường quan trọng vì chúng phản ánh trải nghiệm của người dùng ở trường hợp đuôi.

### 8.2. Throughput

Throughput có thể đo bằng:

- Requests per second.
- Input tokens per second.
- Output tokens per second.
- Tổng token xử lý mỗi giây ở mức hệ thống.

Phải nêu rõ throughput đo ở batch size và concurrency nào. Throughput tăng khi batch/concurrency tăng nhưng latency của một request có thể tăng do chờ gom batch hoặc tranh chấp tài nguyên.

### 8.3. Prefill và decode

Trong autoregressive generation:

- **Prefill:** xử lý toàn bộ prompt đầu vào để tạo trạng thái và KV cache.
- **Decode:** sinh từng token mới, truy cập KV cache và tính attention cho token hiện tại.

Prompt dài làm prefill nặng; output dài làm decode kéo dài và tăng KV cache. Báo một con số latency tổng có thể không cho biết nút thắt nằm ở đâu.

### 8.4. Memory

Với inference tự triển khai, đo:

- Model weights.
- Activation/temporary buffers.
- KV cache.
- Peak allocated và peak reserved VRAM.
- Host RAM và bộ nhớ phụ nếu offload.

Quantization giảm kích thước trọng số, nhưng có thể thêm scale/metadata và không làm toàn bộ bộ nhớ giảm theo cùng tỷ lệ. Với context dài, KV cache có thể trở thành thành phần lớn.

## 9. Độ ổn định: mô hình có nhất quán không?

Độ ổn định có nhiều chiều, không chỉ là cùng một prompt có sinh cùng một câu.

### 9.1. Biến thiên giữa lần chạy

Với sampling, kết quả thay đổi theo random seed và sampling parameters. Có thể chạy nhiều seed trên cùng bộ mẫu để đo:

- Trung bình và độ lệch chuẩn của metric.
- Tỷ lệ thắng/thua theo seed.
- Tỷ lệ thất bại nghiêm trọng.
- Phân phối độ dài và định dạng đầu ra.

Với greedy decoding hoặc temperature thấp, vẫn có thể có sai khác do backend, kernel, batching, tie-breaking hoặc cập nhật model API. Không nên giả định temperature 0 bảo đảm kết quả bitwise deterministic.

### 9.2. Robustness theo cách diễn đạt

Một nhiệm vụ có thể được hỏi bằng nhiều cách diễn đạt tương đương. Tạo các nhóm prompt paraphrase để kiểm tra:

- Mô hình có giữ nguyên kết luận không?
- Có nhạy với thứ tự thông tin không?
- Có thất bại khi câu hỏi dài hơn hoặc có lỗi chính tả không?
- Có thay đổi câu trả lời khi thêm nội dung không liên quan không?

Đo tỷ lệ nhất quán và tỷ lệ thành công trên từng nhóm, không chỉ lấy trung bình toàn bộ.

### 9.3. Robustness theo phân phối

Đánh giá trên các lát dữ liệu:

- Miền phổ biến và miền hiếm.
- Ngôn ngữ hoặc phương ngữ.
- Độ dài input.
- Chất lượng scan/OCR hoặc lỗi chính tả.
- Thiếu trường, mâu thuẫn hoặc dữ kiện không đủ.
- Thời điểm dữ liệu và domain shift.

Mô hình có điểm trung bình cao nhưng thất bại hoàn toàn trên một nhóm quan trọng có thể không phù hợp để triển khai.

### 9.4. Calibration và khả năng từ chối

Nếu mô hình cung cấp confidence hoặc xác suất, có thể đánh giá calibration: dự đoán có confidence 0,8 có đúng xấp xỉ 80% trên nhóm tương ứng không?

Với mô hình sinh văn bản, confidence tự báo không nhất thiết là xác suất đã hiệu chuẩn. Có thể dùng calibration set, selective prediction hoặc đánh giá tỷ lệ lỗi khi mô hình được phép abstain/chuyển người xử lý.

Một mô hình có tỷ lệ trả lời thấp hơn nhưng biết từ chối khi thiếu bằng chứng có thể an toàn hơn cho tác vụ rủi ro cao. Cần đo cả coverage và risk trên phần mô hình chấp nhận trả lời.

## 10. Thống kê và khoảng tin cậy

Một benchmark cho ra điểm số là ước lượng trên một mẫu, không phải giá trị chắc chắn của toàn bộ phân phối tương lai.

### 10.1. Confidence interval

Với accuracy là tỷ lệ thành công trên n mẫu độc lập, khoảng tin cậy có thể ước lượng bằng phương pháp nhị thức hoặc bootstrap. Với metric phức tạp như macro-F1, nDCG hoặc human score, bootstrap thường thuận tiện:

1. Lấy mẫu lại các đơn vị đánh giá có hoàn lại.
2. Tính metric trên mỗi mẫu bootstrap.
3. Lặp nhiều lần.
4. Dùng các percentile thích hợp để tạo khoảng tin cậy.

Nếu mẫu có cấu trúc nhóm, bootstrap theo nhóm độc lập (ví dụ người dùng/tài liệu), không resample từng câu riêng lẻ.

### 10.2. Chênh lệch nhỏ có ý nghĩa không?

Giả sử Model A đạt 91,2% và Model B đạt 91,5%. Chênh lệch 0,3 điểm phần trăm có thể nhỏ hơn sai số lấy mẫu hoặc không đáng kể về mặt nghiệp vụ.

Nên báo:

- Điểm ước lượng.
- Khoảng tin cậy.
- Chênh lệch paired.
- Kích thước mẫu.
- Mức cải thiện có ý nghĩa thực tế đã xác định trước.

Không chỉ dựa vào việc hai khoảng tin cậy có chồng lấn hay không để kết luận ý nghĩa thống kê; dùng kiểm định hoặc khoảng tin cậy cho chênh lệch phù hợp với thiết kế.

### 10.3. Human agreement

Khi nhiều người chấm, đo mức đồng thuận và kiểm tra rubric. Nếu người chấm bất đồng thường xuyên, cần xem lại định nghĩa tiêu chí, ví dụ neo hoặc độ khó tác vụ. Điểm trung bình không thể che việc tiêu chuẩn chấm chưa nhất quán.

## 11. Pareto frontier và lựa chọn theo ràng buộc

Một mô hình bị **Pareto-dominated** nếu có mô hình khác tốt ít nhất bằng nó trên mọi tiêu chí và tốt hơn ở ít nhất một tiêu chí.

Ví dụ:

| Model | Quality (cao tốt) | Cost/request (thấp tốt) | p95 latency (thấp tốt) |
|---|---:|---:|---:|
| A | 92 | 0,010 USD | 1,8 s |
| B | 89 | 0,004 USD | 0,9 s |
| C | 94 | 0,014 USD | 2,4 s |
| D | 88 | 0,006 USD | 2,2 s |

Trong ví dụ này, D bị B trội hơn: B có quality cao hơn, cost thấp hơn và p95 latency thấp hơn. A, B và C có các đánh đổi khác nhau, nên có thể cùng nằm trên Pareto frontier.

### 11.1. Dùng ngưỡng trước, tối ưu sau

Một cách ra quyết định dễ giải thích:

1. Loại mô hình không đạt ngưỡng chất lượng bắt buộc.
2. Loại mô hình vi phạm latency, memory hoặc reliability SLO.
3. Trong nhóm còn lại, chọn mô hình có cost per successful task thấp hoặc phù hợp ưu tiên sản phẩm.

Cách này tránh để một giá trị rất tốt bù cho một yêu cầu bắt buộc bị vi phạm, ví dụ chi phí thấp nhưng factuality dưới ngưỡng.

### 11.2. Weighted score

Có thể tạo score tổng hợp:

$$
S=w_qQ-w_cC-w_lL+w_sR,
$$

trong đó Q là chất lượng, C là chi phí, L là latency và R là độ ổn định; các trọng số biểu diễn mức ưu tiên.

Tuy nhiên, phải chuẩn hóa các đại lượng về thang có thể so sánh, xác định trọng số trước khi nhìn kết quả và kiểm tra độ nhạy. Weighted score có thể che một tiêu chí không đạt ngưỡng. Vì vậy, nên áp dụng ràng buộc cứng trước rồi mới dùng score để xếp hạng các mô hình hợp lệ.

## 12. Ví dụ benchmark latency và memory bằng PyTorch

Đo benchmark trên GPU cần warmup, đồng bộ CUDA và lặp nhiều lần. Đo một lần đầu tiên thường bao gồm khởi tạo kernel, cấp phát bộ nhớ hoặc compile nên không đại diện cho steady state.

Ví dụ sau nhận một hàm `run_once` đã đóng gói input và forward/generation. Hàm `token_counter` trả số output token hữu ích trong lần chạy đó.

~~~python
import math
import time
import torch

def percentile(values, q):
    ordered = sorted(values)
    index = max(0, min(len(ordered) - 1,
                       math.ceil(q * len(ordered)) - 1))
    return ordered[index]

def benchmark_model(
    model,
    run_once,
    token_counter,
    device,
    warmup=10,
    repeats=50,
):
    model.eval()
    is_cuda = torch.device(device).type == "cuda"

    if is_cuda:
        torch.cuda.synchronize(device)
        torch.cuda.reset_peak_memory_stats(device)
        baseline_bytes = torch.cuda.memory_allocated(device)
    else:
        baseline_bytes = 0

    with torch.inference_mode():
        for _ in range(warmup):
            run_once()

        if is_cuda:
            torch.cuda.synchronize(device)

        latencies = []
        output_tokens = 0

        for _ in range(repeats):
            if is_cuda:
                torch.cuda.synchronize(device)
            start = time.perf_counter()

            output = run_once()

            if is_cuda:
                torch.cuda.synchronize(device)
            elapsed = time.perf_counter() - start

            latencies.append(elapsed)
            output_tokens += token_counter(output)

    total_time = sum(latencies)
    result = {
        "p50_latency_s": percentile(latencies, 0.50),
        "p95_latency_s": percentile(latencies, 0.95),
        "mean_latency_s": total_time / len(latencies),
        "output_tokens_per_second": output_tokens / max(total_time, 1e-12),
    }

    if is_cuda:
        peak_bytes = torch.cuda.max_memory_allocated(device)
        result["peak_allocated_gib"] = peak_bytes / (1024 ** 3)
        result["incremental_peak_gib"] = max(
            0, peak_bytes - baseline_bytes
        ) / (1024 ** 3)

    return result
~~~

Đoạn mã là khung benchmark cho một cấu hình đã cố định. `run_once` phải trả kết quả nhất quán; `token_counter` phải đếm đúng output token, không đếm PAD hoặc token bị loại. Đối với generation, cần quyết định có tính thời gian tokenize, queueing và network hay không.

### 12.1. Những giới hạn của benchmark đơn giản

- Một process đơn không mô phỏng được concurrency của production.
- Đồng bộ CUDA sau mỗi request giúp đo latency nhưng làm thay đổi pattern overlap giữa các request.
- Peak allocated không phản ánh toàn bộ VRAM dành cho context, runtime hoặc process khác.
- Throughput phụ thuộc batch size và số request đồng thời.
- API bên ngoài cần đo end-to-end latency từ client, không chỉ thời gian server suy luận.

Nên có benchmark riêng cho single-request latency, throughput dưới tải và stress test dài hạn.

## 13. Đo chất lượng và độ ổn định qua nhiều lần chạy

Với generation có sampling, mỗi mẫu có thể được chạy nhiều seed. Ví dụ khung lưu kết quả:

~~~python
from collections import defaultdict
import statistics

scores_by_model = defaultdict(list)

# Mỗi lần chạy benchmark, thêm score theo model.
scores_by_model["model_a"].extend([0.91, 0.90, 0.92, 0.89])
scores_by_model["model_b"].extend([0.88, 0.87, 0.89, 0.88])

for model_name, scores in scores_by_model.items():
    mean_score = statistics.mean(scores)
    std_score = statistics.stdev(scores) if len(scores) > 1 else 0.0
    print(model_name, mean_score, std_score)
~~~

Ví dụ chỉ minh họa cách tính mean và standard deviation trên các lần chạy. Trong benchmark thật, cần phân biệt biến thiên do seed với biến thiên do mẫu: không trộn tất cả điểm của từng câu và từng seed như các quan sát độc lập nếu thiết kế có cấu trúc lặp. Có thể báo metric theo seed, theo mẫu và dùng hierarchical/paired bootstrap khi phù hợp.

## 14. Mẫu bảng báo cáo mô hình

Một báo cáo dễ rà soát có thể có các cột:

| Nhóm | Chỉ số | Model A | Model B | Model C |
|---|---|---:|---:|---:|
| Chất lượng | Task success / primary metric | | | |
| Chất lượng | Factuality / schema validity | | | |
| Chất lượng | Metric theo nhóm khó | | | |
| Độ ổn định | Mean ± std qua seed | | | |
| Độ ổn định | Worst-slice score | | | |
| Độ ổn định | Failure / timeout rate | | | |
| Latency | TTFT p50 / p95 | | | |
| Latency | End-to-end p50 / p95 | | | |
| Throughput | Output tokens/second | | | |
| Tài nguyên | Peak VRAM / RAM | | | |
| Chi phí | Cost/request | | | |
| Chi phí | Cost/successful task | | | |
| Triển khai | Version, quantization, hardware | | | |

Nên đính kèm prompt template, test manifest, model revision, script benchmark, ngày chạy và định nghĩa metric. Không chỉ lưu bảng điểm tổng hợp.

## 15. Quy trình lựa chọn mô hình

1. **Xác định tác vụ và SLO:** mô tả đầu vào/đầu ra, metric chính, ngưỡng chất lượng, p95 latency, throughput và chi phí mục tiêu.
2. **Tạo benchmark đại diện:** phân tầng dữ liệu, giữ test độc lập và kiểm tra contamination/leakage.
3. **Chọn ứng viên:** mô hình nền, fine-tuned, API hoặc self-hosted; ghi rõ checkpoint và quyền sử dụng.
4. **Chuẩn hóa giao thức:** prompt, context, decoding, tool access, max output và phần cứng.
5. **Đo chất lượng:** task metrics, human rubric, factuality và lỗi theo lát dữ liệu.
6. **Đo tài nguyên:** latency percentiles, throughput, VRAM/RAM, prefill/decode và concurrency.
7. **Tính chi phí:** inference, retry, human review, adaptation và operations; tính cost per successful task.
8. **Đo độ ổn định:** nhiều seed, prompt variants, domain slices, failure rate và version drift.
9. **Phân tích thống kê:** paired comparison, confidence interval và worst-case slices.
10. **Chọn theo ràng buộc:** lọc mô hình không đạt SLO, sau đó so cost/quality/latency trên Pareto frontier.
11. **Chạy pilot:** thử trên traffic giới hạn, có logging, rollback và bộ regression.
12. **Theo dõi sau triển khai:** chất lượng, drift, chi phí, latency, lỗi và thay đổi phiên bản.

## 16. Những lỗi thường gặp

| Lỗi | Hệ quả | Cách khắc phục |
|---|---|---|
| Chọn theo một benchmark tổng hợp | Bỏ qua tác vụ và nhóm dữ liệu quan trọng | Dùng task metrics và phân tích theo slice |
| So PPL giữa tokenizer khác nhau | Đại lượng không còn tương đương | Giữ tokenizer/corpus hoặc dùng metric downstream |
| Dùng accuracy cho dữ liệu mất cân bằng | Lớp hiếm bị che giấu | Báo macro-F1, recall và confusion matrix |
| Chỉ dùng ROUGE/BLEU cho generation | Không phát hiện lỗi sự thật hoặc tính hữu ích | Kết hợp rubric, factuality và human evaluation |
| So giá/token thay cho cost/success | Bỏ qua retry và tỷ lệ thất bại | Tính chi phí trên tác vụ đạt ngưỡng |
| Chỉ báo latency trung bình | Che giấu tail latency | Báo p50, p95, p99 và timeout |
| So model ở batch/concurrency khác nhau | Không công bằng về tải | Đo cả single-request và throughput dưới tải chuẩn |
| Không warmup hoặc synchronize GPU | Thời gian đo sai | Warmup, đồng bộ và lặp đủ lần |
| Không pin model version | Kết quả không tái lập | Ghi revision, timestamp và metadata |
| Chỉ chạy một seed | Không thấy biến thiên | Lặp seed và báo mean/std hoặc CI |
| LLM judge không được kiểm tra | Điểm chấm bị thiên lệch | Blind, swap order, audit bằng người |
| Chọn trọng số score sau khi xem kết quả | Xếp hạng bị thao túng | Định nghĩa tiêu chí và trọng số trước |
| Không kiểm tra worst-slice | Nhóm quan trọng có thể thất bại | Báo metric theo nhóm và failure cases |
| Coi GPU tự host là miễn phí | TCO bị đánh giá thấp | Tính utilization, khấu hao, điện và vận hành |
| Chỉ benchmark lúc mới triển khai | Không thấy drift và thay đổi traffic | Regression định kỳ và monitoring production |

## 17. Bài tập tự kiểm tra

1. Vì sao không thể dùng một metric duy nhất để so sánh mô hình cho classification, extraction và generation?
2. Với một tác vụ phân loại mất cân bằng, tại sao macro-F1 có thể hữu ích hơn accuracy?
3. Perplexity đo điều gì và vì sao không nên so trực tiếp giữa hai tokenizer khác nhau?
4. Một mô hình trả JSON parse được nhưng trường số tiền sai. Chỉ số nào cần được bổ sung ngoài schema validity?
5. Phân biệt TTFT, TPOT và end-to-end latency.
6. Vì sao throughput cao hơn không nhất thiết có nghĩa mỗi người dùng nhận phản hồi nhanh hơn?
7. Một mô hình có chi phí 0,003 USD/request và tỷ lệ thành công 75%. Tính cost per successful task nếu bỏ qua retry và review.
8. Khi so hai mô hình trên cùng tập câu hỏi, vì sao paired comparison hữu ích?
9. Nêu ba nguồn biến thiên có thể làm kết quả generation thay đổi giữa các lần chạy.
10. Vì sao cần đánh giá theo domain slice thay vì chỉ báo metric tổng?
11. Một mô hình có quality 93, cost 0,01 USD/request, p95 2 giây; mô hình khác quality 90, cost 0,004 USD/request, p95 0,8 giây. Tiêu chí nào cần xác định trước khi chọn?
12. Vì sao weighted score có thể đưa tới quyết định sai nếu không có ngưỡng bắt buộc?
13. Nêu các thành phần chi phí cần tính khi so sánh API với self-hosted.
14. Thiết kế một benchmark tối thiểu cho mô hình trích xuất thông tin từ tài liệu tiếng Việt, có xét quality, cost và stability.

<details>
<summary>Gợi ý tự đối chiếu</summary>

1. Các tác vụ có định nghĩa thành công khác nhau; metric phải phản ánh đầu ra và lỗi quan trọng của từng tác vụ.
2. Macro-F1 cho mỗi lớp trọng số tương đương, nên lớp hiếm không bị lớp lớn lấn át hoàn toàn.
3. PPL đo likelihood trung bình theo token; tokenizer khác nhau tạo phân đoạn và số token khác nên PPL không trực tiếp tương đương.
4. Field accuracy/F1, numeric exact match, unit/date validation và record exact match.
5. TTFT là thời gian tới token đầu; TPOT là thời gian trung bình mỗi token sau token đầu; end-to-end là tổng thời gian hoàn tất request.
6. Batch/concurrency có thể tăng throughput nhưng thêm queueing và thời gian chờ gom batch cho từng request.
7. \(0,003/0,75=0,004\) USD trên một tác vụ thành công kỳ vọng.
8. Mỗi model xử lý cùng mẫu, giúp loại bớt ảnh hưởng khác biệt độ khó giữa các tập.
9. Sampling seed, prompt paraphrase, backend/kernel, model version hoặc tải hệ thống.
10. Metric trung bình có thể che nhóm hiếm, ngôn ngữ hoặc độ dài mà mô hình hoạt động kém.
11. Trước hết xác định ngưỡng quality bắt buộc, p95 SLO, ngân sách và độ ổn định; sau đó chọn trong các mô hình đạt điều kiện.
12. Một tiêu chí tốt có thể bù số học cho tiêu chí bắt buộc bị vi phạm, ví dụ cost thấp che quality không đạt.
13. API input/output/cache/tool/retry; self-host GPU-hours, utilization, CPU/RAM, storage/network, điện/khấu hao, adaptation và operations.
14. Tạo test set theo tài liệu độc lập, phân tầng loại giấy tờ/scan/chất lượng OCR; chấm field accuracy và record exact match; chạy nhiều prompt/seed; đo latency p50/p95, cost/request, retry và cost/success; giữ manifest, model version và audit mẫu lỗi.

</details>

**Ghi nhớ:** So sánh mô hình phải bắt đầu từ định nghĩa tác vụ và ngưỡng thành công. Đánh giá chất lượng bằng metric phù hợp và phân tích theo nhóm; đo chi phí theo tác vụ hoàn thành; đo latency percentiles, throughput và bộ nhớ trong điều kiện tải đại diện; kiểm tra độ ổn định qua seed, prompt, dữ liệu và phiên bản. Sau khi loại mô hình không đạt ràng buộc, dùng cost per successful task và Pareto frontier để chọn phương án phù hợp, rồi xác nhận bằng pilot và monitoring.
