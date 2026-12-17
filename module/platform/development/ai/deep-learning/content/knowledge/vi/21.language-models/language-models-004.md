# Đánh giá bằng negative log-likelihood, perplexity và tác vụ ứng dụng

Trong **AI_DEEP_LEARNING**, chúng ta thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; đồng thời so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu qua thực nghiệm. Với mô hình ngôn ngữ (*language model — LM*), việc đánh giá cần trả lời hai câu hỏi: mô hình dự đoán tốt phân phối token tiếp theo đến mức nào, và năng lực đó có chuyển thành kết quả tốt trên tác vụ người dùng cần hay không?

**Negative log-likelihood (NLL)** đo mức độ mô hình gán xác suất cho chuỗi token thực tế. **Perplexity (PPL)** là hàm mũ của NLL trung bình trên mỗi token, thường dùng để tóm tắt chất lượng dự đoán token. Hai thước đo này hữu ích để theo dõi huấn luyện, chọn checkpoint và so sánh mô hình có cùng cách biểu diễn dữ liệu.

Tuy nhiên, NLL/PPL không thay thế đánh giá trên tác vụ ứng dụng. Một mô hình có perplexity thấp hơn chưa chắc trả lời câu hỏi chính xác hơn, tóm tắt tốt hơn, tuân thủ định dạng tốt hơn hoặc sử dụng công cụ hiệu quả hơn. Cần kết hợp **đánh giá nội tại** (*intrinsic evaluation*) bằng likelihood với **đánh giá ngoại tại** (*extrinsic evaluation*) trên tác vụ mục tiêu.

**Nguyên tắc:** So sánh NLL/PPL trên cùng tập dữ liệu, cùng tokenizer và cùng protocol; đánh giá tác vụ bằng metric phù hợp với đầu ra thực tế; khóa lựa chọn bằng validation trước khi dùng test để báo cáo cuối.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích NLL từ xác suất chuỗi và xác suất token tiếp theo.
2. Tính NLL trung bình theo token và perplexity bằng log tự nhiên.
3. Hiểu cách căn chỉnh logits và labels khi đánh giá causal language model.
4. Xử lý padding, attention mask, chuỗi dài và sliding-window evaluation.
5. Nhận biết điều kiện để so sánh PPL công bằng, đặc biệt khi tokenizer khác nhau.
6. Chọn metric downstream cho classification, QA, summarization, translation, retrieval và code.
7. Phân biệt zero-shot, few-shot và fine-tuned evaluation.
8. Kiểm soát data leakage, benchmark contamination, prompt và decoding settings.
9. Thiết kế báo cáo kết hợp NLL/PPL, chất lượng tác vụ, độ ổn định và chi phí.

## 1. Language model dự đoán điều gì?

Một language model tự hồi quy (*autoregressive language model*) mô hình hóa xác suất chuỗi bằng quy tắc phân rã:

\[
P(x_1,\ldots,x_T)
=\prod_{t=1}^{T}P(x_t\mid x_{<t}),
\]

trong đó \(x_t\) là token ở vị trí \(t\), còn \(x_{<t}\) là toàn bộ token đứng trước. Mỗi bước dùng ngữ cảnh trước đó để dự đoán phân phối trên vocabulary.

Với một chuỗi đã biết, mô hình cần gán xác suất cao cho token thực tế. Nếu token đúng nhận xác suất thấp, mô hình mắc lỗi lớn theo log-likelihood. Nếu token đúng nhận xác suất cao, lỗi nhỏ hơn.

Trong mô hình encoder–decoder hoặc mô hình điều kiện, mục tiêu có thể là:

\[
P(y_1,\ldots,y_T\mid x)
=\prod_{t=1}^{T}P(y_t\mid y_{<t},x),
\]

với \(x\) là input nguồn và \(y\) là chuỗi đích. Cách tính NLL tương tự, nhưng cần xác định rõ token nào là target được chấm điểm và token nào chỉ là ngữ cảnh.

## 2. Negative log-likelihood (NLL)

Với chuỗi token \(x_{1:T}\), log-likelihood là:

\[
\log P(x_{1:T})
=\sum_{t=1}^{T}\log P(x_t\mid x_{<t}).
\]

NLL của chuỗi là số đối của log-likelihood:

\[
\operatorname{NLL}(x_{1:T})
=-\sum_{t=1}^{T}\log P(x_t\mid x_{<t}).
\]

Vì xác suất nằm trong khoảng 0 đến 1, log xác suất không dương và NLL không âm. Mô hình càng gán xác suất cao cho chuỗi thực tế thì NLL càng thấp.

### 2.1. NLL theo token

Trong thực nghiệm, độ dài chuỗi có thể khác nhau. Nếu chỉ cộng NLL, chuỗi dài thường có tổng lỗi lớn hơn vì có nhiều token hơn. Do đó, khi so sánh trên một tập dữ liệu, thường báo **NLL trung bình trên mỗi token hợp lệ**:

\[
\operatorname{NLL}_{\text{token}}
=-\frac{1}{N}
\sum_{n=1}^{N}\log P(x_n\mid x_{<n}),
\]

trong đó \(N\) là tổng số target tokens được tính điểm, sau khi loại bỏ padding và các vị trí không thuộc mục tiêu đánh giá.

Đây là trung bình theo token trên toàn tập, không phải trung bình không trọng số của NLL trung bình từng chuỗi. Hai cách có thể cho kết quả khác nhau khi độ dài chuỗi không bằng nhau:

- **Corpus/token average:** cộng toàn bộ NLL rồi chia tổng số token.
- **Sequence average:** tính trung bình từng chuỗi trước rồi mới lấy trung bình giữa các chuỗi.

Với perplexity chuẩn của corpus, dùng tổng NLL chia tổng số token. Nếu báo thêm sequence average, phải ghi rõ vì đây là một thống kê khác.

### 2.2. NLL và cross-entropy

Với target token \(x_t\), cross-entropy giữa phân phối thực nghiệm one-hot và phân phối dự đoán của mô hình là:

\[
\ell_t=-\log P_\theta(x_t\mid x_{<t}).
\]

Do target là token quan sát được, NLL trung bình theo token tương đương cross-entropy trung bình trên các vị trí target hợp lệ.

Trong PyTorch, `CrossEntropyLoss` nhận logits chưa qua softmax và target class index. Hàm loss thực hiện log-softmax và negative log-likelihood bên trong. Không áp dụng softmax trước khi đưa logits vào `CrossEntropyLoss`.

### 2.3. Ví dụ tính NLL

Giả sử mô hình gán xác suất cho ba token đúng lần lượt là:

\[
P_1=0.5,\qquad P_2=0.25,\qquad P_3=0.8.
\]

NLL tổng:

\[
\begin{aligned}
\operatorname{NLL}
&=-(\ln 0.5+\ln 0.25+\ln 0.8)\\
&\approx 2.079.
\end{aligned}
\]

NLL trung bình mỗi token:

\[
\operatorname{NLL}_{\text{token}}
=\frac{2.079}{3}\approx0.693.
\]

Ví dụ cho thấy một token được gán xác suất thấp có thể đóng góp lỗi lớn. NLL phạt mạnh các dự đoán rất tự tin nhưng sai, vì \(-\ln p\) tăng nhanh khi \(p\) tiến gần 0.

## 3. Perplexity (PPL)

Perplexity được định nghĩa là hàm mũ của NLL trung bình theo token:

\[
\boxed{
\operatorname{PPL}
=\exp(\operatorname{NLL}_{\text{token}})
}
\]

Tương đương:

\[
\operatorname{PPL}
=\exp\left(
-\frac{1}{N}\sum_{n=1}^{N}\ln P(x_n\mid x_{<n})
\right).
\]

Với ví dụ ở trên:

\[
\operatorname{PPL}=\exp(0.693)\approx2.
\]

Có thể diễn giải trực giác rằng mô hình có perplexity 2 có mức bất định dự đoán trung bình tương đương một lựa chọn hiệu dụng khoảng 2 khả năng ngang nhau. Đây là trực giác, không phải số lượng lựa chọn thực tế của vocabulary ở mọi vị trí.

### 3.1. Perplexity thấp hơn thường tốt hơn

Khi hai mô hình được đánh giá trên cùng token sequence, cùng tokenizer, cùng ngữ cảnh và cùng protocol, PPL thấp hơn nghĩa là mô hình gán xác suất trung bình cao hơn cho token quan sát được.

Không có ngưỡng PPL tốt chung cho mọi ngôn ngữ, corpus, tokenizer và miền dữ liệu. PPL 20 trên một tập dữ liệu có thể là kết quả tốt, nhưng PPL 20 trên tập khác không nhất thiết có cùng ý nghĩa.

### 3.2. NLL và PPL mang cùng thứ hạng

Hàm mũ là hàm tăng đơn điệu, nên nếu hai mô hình được tính từ cùng cách lấy trung bình:

\[
\operatorname{NLL}_A<\operatorname{NLL}_B
\iff
\operatorname{PPL}_A<\operatorname{PPL}_B.
\]

NLL thuận tiện cho tối ưu và cộng gộp; PPL thường dễ truyền đạt hơn. Nên báo cả NLL và PPL cùng số token để người đọc có thể kiểm tra cách tính.

### 3.3. Đổi cơ số log

Nếu dùng log cơ số 2, đơn vị là bits/token. Perplexity chuẩn thường dùng log tự nhiên:

\[
\operatorname{PPL}=\exp(\operatorname{NLL}_{\ln}).
\]

Nếu NLL được tính bằng log cơ số 2, cần đổi về cơ số e trước khi lấy hàm mũ, hoặc dùng \(2^{\operatorname{NLL}_{\log_2}}\). Không trộn lẫn log base giữa các báo cáo.

## 4. Đánh giá causal language model đúng cách

Với causal LM, logits tại vị trí \(t\) dự đoán token kế tiếp \(x_{t+1}\). Khi input có batch size B, độ dài T và logits có vocabulary size V, cần căn chỉnh logits từ vị trí đầu đến áp chót với target từ vị trí thứ hai đến cuối.

Nói cách khác, logits ở bước \(t\) phải được so với token \(x_{t+1}\), không phải \(x_t\). Nếu so cùng vị trí, phép đánh giá bị lệch và không còn đo đúng bài toán next-token prediction.

### 4.1. Attention mask và padding

Batch thường được padding để các chuỗi có cùng độ dài. Các vị trí padding không phải target thực tế và phải được loại khỏi NLL:

- Dùng phần attention mask tương ứng với target sau khi dịch một vị trí để xác định token hợp lệ.
- Không tính padding trong mẫu số số token.
- Nếu tokenizer dùng cùng token ID cho padding và EOS, không được chỉ dựa vào token ID để xác định token hợp lệ; hãy dùng mask được tạo từ độ dài thực.
- Đảm bảo mỗi query chỉ nhìn thấy ngữ cảnh được phép.

### 4.2. Teacher forcing trong đánh giá likelihood

Khi tính NLL trên chuỗi tham chiếu, mô hình nhận prefix thật và đánh giá xác suất token thật kế tiếp. Đây là cách tính likelihood chuẩn theo phân rã tự hồi quy. Nó khác với sinh tự do, trong đó token được sinh trước đó có thể sai và làm thay đổi các bước sau.

Do đó:

- NLL/PPL đo khả năng gán xác suất cho chuỗi tham chiếu khi biết prefix thật.
- Generation evaluation đo chất lượng chuỗi mô hình thực sự sinh ra theo decoding strategy.
- Hai kết quả có liên quan nhưng không thay thế nhau.

### 4.3. Chế độ đánh giá

Trước khi tính NLL:

1. Gọi model.eval() để tắt dropout và hành vi train-specific.
2. Dùng torch.inference_mode() hoặc torch.no_grad() để tránh lưu graph.
3. Dùng cùng preprocessing/tokenizer với checkpoint.
4. Đảm bảo mask và label shift đúng.
5. Tích lũy tổng NLL và tổng số target tokens trên toàn bộ dataset.

Không lấy trung bình đơn giản các batch means nếu batch cuối có ít token hơn; phải cộng tổng loss và tổng số token.

## 5. Ví dụ PyTorch: tính NLL và perplexity theo corpus

Ví dụ sau giả định dataloader trả về dictionary gồm input IDs và attention mask, với padding được đánh dấu bằng 0 trong mask. Mô hình có API trả logits, như nhiều causal LM trong Transformers.

### 5.1. Hàm đánh giá

```python
import math
import torch
import torch.nn.functional as F

def evaluate_causal_lm(model, dataloader, device):
    model.eval()
    total_nll = 0.0
    total_tokens = 0

    with torch.inference_mode():
        for batch in dataloader:
            input_ids = batch["input_ids"].to(device)
            attention_mask = batch["attention_mask"].to(device)

            outputs = model(
                input_ids=input_ids,
                attention_mask=attention_mask,
            )
            logits = outputs.logits

            # Logits tại t dự đoán token thật tại t+1.
            shift_logits = logits[:, :-1, :].contiguous()
            shift_targets = input_ids[:, 1:].contiguous()
            valid_targets = (
                attention_mask[:, 1:].bool()
                & attention_mask[:, :-1].bool()
            )

            token_losses = F.cross_entropy(
                shift_logits.reshape(-1, shift_logits.size(-1)),
                shift_targets.reshape(-1),
                reduction="none",
            ).view_as(shift_targets)

            total_nll += token_losses.masked_select(
                valid_targets
            ).sum().item()
            total_tokens += valid_targets.sum().item()

    if total_tokens == 0:
        raise ValueError("Không có target token hợp lệ để đánh giá")

    mean_nll = total_nll / total_tokens
    perplexity = math.exp(mean_nll)
    return {
        "nll_sum": total_nll,
        "mean_nll_per_token": mean_nll,
        "perplexity": perplexity,
        "num_tokens": total_tokens,
    }
```

Các điểm cần lưu ý:

- Shift logits và shift targets phải có cùng số vị trí thời gian sau khi dịch.
- Valid targets loại padding ở cả vị trí target và vị trí tạo logits liền trước. Điều này cũng tránh chấm token hợp lệ đầu tiên của chuỗi left-padded bằng logits tại vị trí padding.
- Nếu chuỗi có BOS, hãy thống nhất BOS chỉ làm ngữ cảnh hay cũng là target được chấm; thông thường BOS được dùng làm ngữ cảnh và token nội dung đầu tiên mới là target đầu tiên.
- Reduction none cho phép loại các vị trí padding trước khi cộng loss.
- Chỉ chia một lần sau khi đã cộng NLL và số token của mọi batch.
- Nếu mô hình có API khác, điều chỉnh cách lấy logits nhưng giữ nguyên nguyên tắc căn chỉnh.

### 5.2. Một số lỗi code thường gặp

**Sai:** so logits tại vị trí 1 đến cuối với input IDs tại đúng những vị trí đó trong causal LM. Logits ở vị trí t dự đoán token t+1, nên phải dịch labels tương ứng.

**Sai:** tính CrossEntropyLoss trên toàn bộ tensor padded mà không mask. NLL bị ảnh hưởng bởi token padding và mẫu số không còn là số token thật.

**Sai:** lấy trung bình batch loss rồi lấy trung bình các batch. Khi số token hợp lệ giữa batch khác nhau, kết quả bị lệch trọng số.

**Sai:** gọi softmax trên logits rồi đưa xác suất vào CrossEntropyLoss. Hàm này cần logits thô và tự xử lý log-softmax.

## 6. Chuỗi dài hơn context window

Một mô hình có giới hạn độ dài context \(C\). Nếu chuỗi đánh giá dài hơn \(C\), không thể đưa toàn bộ chuỗi vào một lần forward. Có thể dùng sliding-window evaluation:

1. Chọn cửa sổ context có độ dài không vượt quá \(C\).
2. Trượt cửa sổ qua chuỗi để mỗi target token có đủ prefix khả dụng.
3. Chỉ tính loss trên các token mới ở phần cuối của cửa sổ hiện tại.
4. Không tính lặp lại target token đã được chấm điểm ở cửa sổ trước.

Nếu dùng cửa sổ chồng lấn, phần overlap đóng vai trò ngữ cảnh; nó không nên bị tính NLL lần thứ hai. Cần ghi rõ stride, context length, cách xử lý token đầu tiên và số token được chấm.

### 6.1. Context length ảnh hưởng kết quả

NLL/PPL có thể thay đổi khi context length thay đổi vì mô hình có thêm hoặc ít thông tin prefix. Khi so hai checkpoint:

- Dùng cùng context length nếu mục tiêu là so chất lượng trong cùng điều kiện.
- Nếu một mô hình có context window lớn hơn và dùng lợi thế đó, ghi rõ đây là một phần của cấu hình.
- Không so kết quả tính trên toàn context với kết quả chỉ dùng context ngắn mà không nêu khác biệt.

## 7. So sánh perplexity công bằng

PPL chỉ có ý nghĩa so sánh khi các điều kiện đo đủ tương đồng.

| Yếu tố | Cần kiểm soát hoặc công bố |
|---|---|
| Dataset | Cùng split, cùng phiên bản và cùng quy tắc lọc |
| Tokenizer | Cùng tokenizer/vocabulary khi so PPL trực tiếp |
| Token count | Báo tổng số target tokens được chấm |
| Context length | Cùng độ dài hoặc nêu rõ khác biệt |
| Special tokens | Cách thêm BOS/EOS và cách tính chúng |
| Padding | Loại padding khỏi NLL và mẫu số |
| Sliding window | Stride, overlap và quy tắc không đếm trùng |
| Precision | FP32/BF16/FP16 và cách tính loss |
| Checkpoint | Phiên bản, step/epoch và nguồn trọng số |
| Data exposure | Trùng lặp hoặc contamination với pretraining |

### 7.1. Không so PPL trực tiếp giữa tokenizer khác nhau

Perplexity được tính trên **token**. Tokenizer khác nhau chia cùng văn bản thành số lượng và đơn vị token khác nhau. Một tokenizer có thể tách một từ thành nhiều subword, trong khi tokenizer khác dùng một token; do đó mẫu số và không gian dự đoán khác nhau.

Vì vậy, PPL 15 của tokenizer A không tự động tốt hơn PPL 18 của tokenizer B. Khi tokenizer khác nhau, có thể:

- So downstream tasks trên cùng input/output và protocol.
- Dùng một thước đo chuẩn hóa theo byte/ký tự nếu thiết kế đánh giá hỗ trợ và mô tả chính xác cách quy đổi.
- Báo riêng tokenizer, số token và NLL; không xếp hạng PPL như thể chúng cùng đơn vị.

Bits-per-byte (BPB) có thể hữu ích cho mô hình byte-level hoặc các thiết lập có quy đổi xác suất về cùng đơn vị byte hợp lệ. Không được đơn giản chia PPL cho số byte hay dùng một công thức quy đổi tùy ý để làm cho các tokenizer bất kỳ trở nên so sánh trực tiếp.

### 7.2. Corpus khác domain

PPL phụ thuộc mạnh vào phân phối văn bản. Một model chuyên ngành có thể có PPL tốt trên tài liệu chuyên môn nhưng kém trên hội thoại. Cần báo kết quả theo domain và không dùng một corpus duy nhất để khẳng định mô hình tốt hơn trên mọi loại văn bản.

### 7.3. Data leakage và contamination

Nếu validation/test đã xuất hiện trong dữ liệu huấn luyện hoặc pretraining, likelihood có thể được cải thiện do mô hình đã nhìn thấy nội dung. Các trường hợp cần kiểm tra:

- Exact duplicates và near-duplicates.
- Bản sao trong các phiên bản dataset khác.
- Nội dung benchmark công khai có thể đã nằm trong corpus pretraining.
- Dữ liệu từ tương lai lọt vào train khi mục tiêu là đánh giá theo thời gian.
- Các đoạn chồng lấn giữa train/validation/test do chia ngẫu nhiên theo chunk.

Với chuỗi văn bản có nguồn gốc từ cùng tài liệu, website hoặc người viết, chia ngẫu nhiên từng đoạn có thể khiến nội dung gần trùng xuất hiện ở nhiều split. Cần chia theo tài liệu, nguồn hoặc thời gian theo mục tiêu tổng quát hóa.

## 8. Intrinsic và extrinsic evaluation

### 8.1. Intrinsic evaluation

Intrinsic evaluation đo thuộc tính của mô hình trực tiếp trên dữ liệu, thường không cần hoàn thành tác vụ ứng dụng:

- NLL và perplexity trên held-out corpus.
- Bits-per-character/byte trong thiết lập phù hợp.
- Calibration hoặc độ tin cậy của xác suất token.
- Độ ổn định likelihood theo domain, độ dài và nhóm dữ liệu.

Ưu điểm là dễ tự động hóa, có độ phân giải ở cấp token và hữu ích khi theo dõi training. Nhược điểm là metric có thể không phản ánh đầy đủ chất lượng ứng dụng.

### 8.2. Extrinsic evaluation

Extrinsic evaluation đo khả năng dùng mô hình để hoàn thành một nhiệm vụ:

- Phân loại văn bản hoặc nhận diện ý định.
- Trả lời câu hỏi, đọc hiểu và trích xuất thông tin.
- Tóm tắt, dịch máy và sinh nội dung.
- Truy xuất thông tin hoặc xếp hạng.
- Sinh code, gọi công cụ hoặc tạo đầu ra theo schema.

Metric phải khớp với mục tiêu: classification dùng accuracy/F1; retrieval dùng Recall@K/MRR; QA dùng exact match/F1 tùy định dạng; summarization/translation dùng metric phù hợp và có thể bổ sung đánh giá con người.

### 8.3. Vì sao PPL thấp chưa chắc downstream tốt?

Hai mô hình có thể phân bổ xác suất khác nhau nhưng đạt chất lượng sinh hoặc làm tác vụ khác nhau. PPL đánh giá xác suất token tham chiếu trung bình; tác vụ ứng dụng có thể phụ thuộc:

- Khả năng tuân thủ instruction và format.
- Khả năng truy xuất dữ kiện hiếm hoặc kiến thức domain.
- Suy luận nhiều bước và lập kế hoạch.
- Khả năng từ chối hoặc xử lý yêu cầu ngoài phạm vi.
- Decoding strategy và độ dài output.
- Khả năng dùng tool, API hoặc schema chính xác.

Vì thế, PPL nên được xem là một tín hiệu quan trọng về modeling quality, không phải bảng xếp hạng toàn diện cho mọi ứng dụng.

## 9. Chọn metric cho từng tác vụ

| Tác vụ | Metric thường dùng | Lưu ý |
|---|---|---|
| Text classification | Accuracy, macro/micro F1, precision, recall, AUROC | Chọn metric theo mất cân bằng và chi phí từng loại lỗi |
| Intent detection | Accuracy, macro-F1, confusion matrix | Kiểm tra nhóm intent hiếm và out-of-scope |
| Extractive QA | Exact Match (EM), token-level F1 | Chuẩn hóa câu trả lời theo protocol |
| Generative QA | EM/F1, factuality, citation correctness, human rating | Câu trả lời diễn đạt khác vẫn có thể đúng; cần rubric |
| Summarization | ROUGE, BERTScore, factual consistency và đánh giá người | Metric n-gram không phát hiện mọi lỗi bịa đặt |
| Machine translation | BLEU, chrF, COMET hoặc đánh giá người | Phiên bản metric, ngôn ngữ và tokenization phải rõ |
| Retrieval/ranking | Recall@K, MRR, nDCG, MAP | Candidate pool và relevance labels ảnh hưởng kết quả |
| Code generation | pass@k, unit-test pass rate, compile rate | Cần sandbox và bộ test đại diện; test có thể chưa bao phủ lỗi |
| Structured output | Exact schema validity, field accuracy, task success | JSON hợp lệ chưa chắc nội dung đúng |
| Tool use | Tool-call success, argument accuracy, end-task success | Đánh giá cả lựa chọn tool và kết quả cuối |

Không nên cộng mọi metric vào một điểm duy nhất nếu chưa có trọng số và mục tiêu nghiệp vụ rõ ràng. Báo riêng metric chính, metric phụ và các nhóm lỗi quan trọng.

## 10. Đánh giá generation: decoding và rubric

Một language model có thể sinh nhiều output khác nhau từ cùng prompt. Chất lượng sinh phụ thuộc cả mô hình và decoding:

- Greedy decoding chọn token có xác suất cao nhất ở mỗi bước.
- Beam search giữ nhiều giả thuyết theo score tích lũy.
- Temperature điều chỉnh độ sắc của phân phối.
- Top-k giới hạn số lựa chọn token.
- Top-p giữ tập token có cumulative probability đạt ngưỡng.

Khi so mô hình, cần cố định decoding protocol hoặc báo rõ nếu mục tiêu là so cả hệ thống model+decoder. Các tham số như temperature, top-p, max tokens, stop sequences và repetition penalty có thể làm thay đổi output.

### 10.1. Metric tự động và đánh giá con người

Metric tự động dễ chạy trên nhiều mẫu nhưng chỉ đo những khía cạnh mà metric được thiết kế. Ví dụ:

- ROUGE đo mức trùng lặp n-gram với reference, không bảo đảm tóm tắt không bịa.
- BLEU/chrF đo tương đồng bề mặt trong dịch máy, nhưng không bao quát mọi cách diễn đạt tương đương.
- BERTScore dựa trên embedding ngữ nghĩa, nhưng vẫn có thể bỏ qua sai lệch thực thể hoặc con số.
- Exact Match nghiêm ngặt và có thể chấm sai câu trả lời đúng nhưng diễn đạt khác.

Human evaluation nên có rubric rõ, ví dụ: factual correctness, completeness, relevance, clarity, instruction following và safety. Cần dùng nhiều người đánh giá khi có thể, làm mù model identity và đo mức đồng thuận.

### 10.2. Pairwise comparison

Trong pairwise evaluation, người đánh giá xem hai output cho cùng prompt rồi chọn A, B hoặc hòa theo rubric. Cách này có thể dễ hơn việc gán điểm tuyệt đối, nhưng cần:

- Xáo trộn thứ tự A/B để tránh positional bias.
- Dùng cùng prompt và điều kiện decoding.
- Ẩn danh mô hình nếu phù hợp.
- Báo số lượng mẫu, người đánh giá và cách xử lý tie.
- Không chọn prompt sau khi biết mô hình nào thắng.

## 11. Zero-shot, few-shot và fine-tuned evaluation

### 11.1. Zero-shot

Mô hình nhận instruction và input nhưng không có ví dụ minh họa trong prompt. Kết quả phản ánh khả năng làm tác vụ theo prompt đã định nghĩa. Cần cố định wording, system prompt, format và decoding.

### 11.2. Few-shot

Prompt chứa một số ví dụ input/output. Cần ghi:

- Số ví dụ và cách chọn.
- Thứ tự ví dụ.
- Ví dụ có lấy từ train/development hay không.
- Có thay đổi prompt giữa các model không.
- Context budget còn lại cho input và output.

Few-shot performance có thể nhạy với thứ tự và nội dung ví dụ. Nên chạy nhiều template/order nếu mục tiêu là đánh giá độ ổn định.

### 11.3. Fine-tuned evaluation

Khi fine-tune cho downstream task, giữ validation riêng để chọn epoch và siêu tham số. Test chỉ mở sau khi đã khóa:

- Dataset split và preprocessing.
- Checkpoint và decoding.
- Prompt/template.
- Metric và cách normalize.

Nếu dùng test để sửa prompt hoặc chọn checkpoint, test đã trở thành một phần của development data và kết quả cuối sẽ lạc quan hơn thực tế.

## 12. Calibration và độ tin cậy

NLL là một proper scoring rule: về kỳ vọng, nó khuyến khích mô hình gán xác suất phù hợp với phân phối thật. Tuy nhiên, NLL thấp không bảo đảm mọi nhóm dữ liệu đều được calibration tốt.

Calibration hỏi liệu các dự đoán với confidence tương tự có đúng với tần suất tương ứng hay không. Với classification, có thể dùng reliability diagram và Expected Calibration Error (ECE), đồng thời báo cách chia bins vì ECE phụ thuộc binning.

Với language model, có thể phân tích:

- NLL theo token frequency, token position và domain.
- Độ tự tin của token dự đoán đúng/sai.
- Calibration theo nhóm câu hỏi hoặc loại tác vụ.
- Coverage/accuracy khi dùng ngưỡng abstention nếu ứng dụng cho phép mô hình từ chối.

Không suy ra độ tin cậy của toàn câu chỉ từ confidence của một token. Xác suất chuỗi là tích xác suất token có điều kiện; log xác suất cộng qua các bước và phụ thuộc độ dài.

## 13. Phân tích theo nhóm và độ bền

Một điểm trung bình có thể che khuất nhóm mà mô hình hoạt động kém. Nên chia kết quả theo:

- Độ dài input và output.
- Ngôn ngữ, domain hoặc nguồn tài liệu.
- Loại tác vụ và mức độ khó.
- Tần suất từ/cụm từ và thực thể hiếm.
- Câu hỏi có số liệu, ngày tháng, tên riêng hoặc nhiều điều kiện.
- Prompt injection, input nhiễu hoặc yêu cầu ngoài phân phối (nếu thuộc phạm vi đánh giá).

Với mỗi nhóm, báo số mẫu và metric. Nhóm có rất ít mẫu cần được diễn giải thận trọng; có thể dùng bootstrap confidence intervals để mô tả độ bất định của metric.

### 13.1. Robustness

Có thể kiểm tra độ bền bằng:

- Thay đổi nhỏ cách viết nhưng giữ nguyên ý nghĩa.
- Lỗi chính tả, dấu câu hoặc định dạng.
- Thay đổi thứ tự thông tin không làm đổi đáp án.
- Input dài hơn hoặc ngữ cảnh gây nhiễu.
- Domain hoặc nguồn tài liệu khác nếu phù hợp dữ liệu văn bản.

Perturbation phải giữ đúng mục tiêu và không vô tình làm thay đổi nhãn. Nếu input biến đổi làm câu hỏi mơ hồ hơn, không thể quy mọi thay đổi output thành lỗi robustness của mô hình.

## 14. Ví dụ so sánh hai language model

Giả sử hai mô hình A và B được đánh giá trên cùng một tập validation gồm 100.000 target tokens, cùng tokenizer, cùng context length và không có padding trong số token được tính. Kết quả giả định:

| Chỉ số | Model A | Model B |
|---|---:|---:|
| Tổng NLL (nats) | 120.000 | 110.000 |
| NLL trung bình/token | 1,20 | 1,10 |
| Perplexity | \(e^{1.20}\approx3.32\) | \(e^{1.10}\approx3.00\) |
| QA Exact Match | 71% | 69% |
| QA F1 | 78% | 76% |
| p95 latency | 42 ms | 65 ms |

Trong ví dụ giả định, B có NLL/PPL tốt hơn, nhưng A có QA score cao hơn và latency thấp hơn. Không thể kết luận B là mô hình tốt hơn cho ứng dụng QA chỉ dựa vào PPL. Nếu mục tiêu chính là likelihood trên corpus, B có lợi thế; nếu mục tiêu là QA với latency giới hạn, A có thể phù hợp hơn.

### 14.1. Tính lại PPL

Với A:

\[
\operatorname{PPL}_A=e^{120000/100000}
=e^{1.2}\approx3.32.
\]

Với B:

\[
\operatorname{PPL}_B=e^{110000/100000}
=e^{1.1}\approx3.00.
\]

Chênh lệch PPL phản ánh likelihood trung bình trên token của tập validation. Nó không trực tiếp giải thích tại sao QA score khác nhau; cần phân tích theo nhóm câu hỏi, prompt, decoding và loại lỗi.

### 14.2. Quyết định theo mục tiêu

- Nếu nghiên cứu tập trung language modeling, báo NLL/PPL là kết quả chính.
- Nếu xây dựng hệ thống QA, ưu tiên EM/F1 hoặc rubric factuality theo yêu cầu sản phẩm, đồng thời theo dõi PPL như chỉ số phụ.
- Nếu triển khai cần latency thấp, thêm p50/p95, throughput và memory vào tiêu chí chọn.
- Nếu hai mô hình có điểm gần nhau, chạy nhiều seed hoặc bootstrap trên cùng sample để đánh giá độ bất định.

## 15. Quy trình đánh giá có thể tái lập

1. **Định nghĩa câu hỏi:** đo modeling quality, năng lực downstream hay hiệu quả hệ thống?
2. **Chốt dữ liệu:** phiên bản corpus, split, deduplication, group/time split và contamination checks.
3. **Chốt tokenizer:** vocabulary, special tokens, normalization và số token.
4. **Chốt likelihood protocol:** causal shift, mask, context length, sliding window và mẫu số token.
5. **Tính NLL/PPL:** cộng tổng NLL và số target tokens trên toàn corpus.
6. **Chọn downstream tasks:** xác định metric chính/phụ theo ứng dụng.
7. **Cố định prompt/decoding:** zero/few-shot, template, temperature, top-p, max output và stop rules.
8. **Chọn checkpoint bằng validation:** không điều chỉnh theo test.
9. **Đánh giá test độc lập:** chạy protocol đã khóa và lưu kết quả.
10. **Phân tích slices:** domain, độ dài, nhóm hiếm, lỗi nghiêm trọng và robustness.
11. **Đo vận hành:** latency, throughput, peak memory, chi phí inference.
12. **Báo cáo:** nêu metric, token count, tokenizer, context, version, seed, CI và giới hạn.

### 15.1. Mẫu bảng báo cáo

| Nhóm | Trường cần báo |
|---|---|
| Model | Tên kiến trúc, checkpoint, số tham số, phiên bản |
| Data | Dataset/version, split, số documents, số target tokens |
| Tokenizer | Tên/version, vocabulary, special tokens |
| Likelihood | Tổng NLL, NLL/token, PPL, context length |
| Task | Zero/few-shot/fine-tuned, prompt/template |
| Generation | Greedy/beam/sampling, temperature, top-p, max tokens |
| Metrics | Metric chính/phụ và cách normalize |
| Robustness | Slices, perturbations, contamination checks |
| Runtime | Hardware, precision, p50/p95 latency, throughput, memory |
| Uncertainty | Seeds, confidence intervals, human agreement |

## 16. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Quên shift logits/targets | Chấm sai vị trí token | Dùng logits ở vị trí trước và target ở vị trí kế tiếp |
| Tính loss trên padding | NLL/PPL sai | Mask target positions và mẫu số |
| Trung bình batch means | Batch ngắn/dài bị trọng số sai | Cộng NLL và token count toàn tập |
| So PPL giữa tokenizer khác nhau | So đơn vị token không tương đương | Dùng cùng tokenizer hoặc metric chuẩn hóa hợp lệ |
| Không ghi context length | So điều kiện ngữ cảnh khác nhau | Cố định hoặc báo rõ context |
| Đếm trùng token ở sliding window | PPL bị lệch | Chỉ tính token mới ở mỗi cửa sổ |
| So PPL giữa corpus khác domain | Kết luận tổng quát sai | Báo theo domain và cùng test set |
| Dùng test để chọn prompt/checkpoint | Test leakage | Chọn bằng validation rồi khóa protocol |
| Chỉ dùng PPL để xếp hạng ứng dụng | Bỏ qua task quality | Đánh giá downstream metrics |
| Chỉ dùng ROUGE/BLEU/EM | Bỏ qua factuality/semantic quality | Bổ sung rubric, human evaluation và error analysis |
| Thay decoding giữa model | Không biết khác biệt do model hay decoder | Cố định decoding hoặc báo là so hệ thống |
| Không kiểm tra contamination | Điểm số quá lạc quan | Dedup, group/time split và công bố pretraining exposure |
| Báo điểm mà không có số mẫu | Khó đánh giá độ bất định | Báo sample/token counts và confidence intervals |

## 17. Bài tập tự luyện

**Câu 1 — NLL.** Một mô hình gán xác suất cho ba token đúng lần lượt là 0,5; 0,25; 0,8. Tính NLL tổng và NLL trung bình theo token bằng log tự nhiên.

**Câu 2 — Perplexity.** Nếu NLL trung bình/token là 1,2 nats, tính PPL gần đúng. Nếu NLL giảm còn 1,0, PPL thay đổi theo chiều nào?

**Câu 3 — Shift.** Với input IDs có shape batch-by-time và logits batch-by-time-by-vocabulary của causal LM, cần so sánh hai lát cắt nào để đánh giá next-token NLL? Vì sao?

**Câu 4 — Padding.** Một chuỗi trong batch có attention mask với bốn vị trí hợp lệ và hai vị trí padding. Khi shift target, những vị trí nào được tính? Vì sao không chỉ dùng token ID padding nếu PAD và EOS dùng chung ID?

**Câu 5 — Gộp batch.** Batch A có tổng NLL 100 trên 100 token; batch B có tổng NLL 90 trên 50 token. Tính corpus mean NLL. Vì sao trung bình hai batch means không đúng với corpus token average?

**Câu 6 — Tokenizer.** Model A có PPL 12 với tokenizer A; model B có PPL 15 với tokenizer B. Có thể kết luận A tốt hơn không? Nêu cách so sánh phù hợp hơn.

**Câu 7 — Downstream.** Chọn metric chính cho (a) phân loại intent mất cân bằng; (b) extractive QA; (c) retrieval; (d) code generation.

**Câu 8 — Generation.** Vì sao NLL trên reference và chất lượng output sinh tự do có thể khác nhau? Nêu hai yếu tố ngoài trọng số mô hình ảnh hưởng generation.

**Câu 9 — Leakage.** Một corpus được chia ngẫu nhiên theo đoạn văn, nhưng nhiều đoạn từ cùng tài liệu nằm ở train và test. Vì sao điều này có thể làm kết quả lạc quan?

**Câu 10 — Quyết định.** Model B có PPL thấp hơn, nhưng model A có QA F1 cao hơn và p95 latency thấp hơn. Cần thêm thông tin gì trước khi chọn model cho một sản phẩm QA?

### Đáp án tự đối chiếu

1. NLL tổng \(=-(\ln0.5+\ln0.25+\ln0.8)\approx2.079\). Trung bình \(2.079/3\approx0.693\) nats/token.
2. \(e^{1.2}\approx3.32\). Khi NLL giảm còn 1,0, PPL giảm còn \(e^1\approx2.72\).
3. Dùng logits từ vị trí đầu đến áp chót và labels từ vị trí thứ hai đến cuối; logits ở vị trí \(t\) dự đoán token ở vị trí \(t+1\).
4. Chỉ target positions có attention mask bằng 1 sau khi shift; padding bị loại. Nếu PAD và EOS cùng ID, kiểm tra ID sẽ loại nhầm EOS thật; attention mask phân biệt vị trí hợp lệ với padding.
5. Tổng NLL \(=190\), tổng token \(=150\), corpus mean \(=190/150\approx1.267\) nats/token. Trung bình batch means \((1.0+1.8)/2=1.4\) cho mỗi batch trọng số như nhau, dù số token khác nhau.
6. Không. Tokenizer tạo đơn vị token và mẫu số khác nhau. So trên cùng tokenizer nếu có thể; nếu không, so downstream task trên cùng protocol hoặc dùng metric chuẩn hóa theo byte hợp lệ và báo rõ cách tính.
7. (a) Macro-F1/recall theo intent; (b) Exact Match và token F1; (c) Recall@K/MRR/nDCG; (d) pass@k hoặc unit-test pass rate trong môi trường kiểm thử an toàn.
8. NLL dùng prefix tham chiếu thật (teacher forcing), còn sinh tự do dùng token đã sinh và có thể tích lũy sai lệch. Decoding strategy, prompt, temperature/top-p, max tokens và stop rules đều có thể ảnh hưởng.
9. Các đoạn cùng tài liệu có tương quan về ngữ cảnh/chủ đề và câu chữ trùng lặp; mô hình có thể đã nhìn thấy nội dung gần giống trong train nên test không còn độc lập theo đơn vị tài liệu.
10. Cần biết mục tiêu nghiệp vụ, loại câu hỏi, factuality/citation, recall trên nhóm khó, prompt và decoding, số mẫu/CI, độ ổn định, chi phí, throughput, memory, yêu cầu latency và mức độ contamination của dữ liệu.

## Ghi nhớ

- NLL là tổng số đối log-probability của token tham chiếu; NLL trung bình/token bằng tổng NLL chia tổng target tokens hợp lệ.
- Perplexity chuẩn là \(\exp(\operatorname{NLL}_{\text{token}})\), dùng log tự nhiên và thường thấp hơn là tốt hơn khi điều kiện so sánh giống nhau.
- Với causal LM, logits tại \(t\) dự đoán token \(t+1\): shift logits và labels đúng một vị trí.
- Loại padding khỏi cả tổng loss và số token; cộng dồn loss/token toàn corpus trước khi chia.
- PPL phụ thuộc tokenizer, domain, context length, special tokens và protocol; không xếp hạng trực tiếp giữa tokenizer khác nhau.
- NLL/PPL đo likelihood trên reference; generation và downstream tasks cần metric riêng.
- Classification, QA, summarization, translation, retrieval, code và tool use cần metric phù hợp mục tiêu.
- Prompt, few-shot examples, decoding và test leakage phải được kiểm soát để so sánh công bằng.
- Báo cáo cần có token count, split, tokenizer, context, metric, runtime, seed và giới hạn.

Đánh giá language model cần kết hợp khả năng dự đoán token với khả năng hoàn thành tác vụ. NLL và perplexity cho biết mô hình gán xác suất cho văn bản tham chiếu ra sao; downstream evaluation cho biết năng lực đó có đáp ứng yêu cầu thực tế hay không. Một protocol rõ ràng, kiểm soát tokenizer/context/mask và giữ test độc lập giúp kết quả trong **AI_DEEP_LEARNING** có thể so sánh và tái lập.
