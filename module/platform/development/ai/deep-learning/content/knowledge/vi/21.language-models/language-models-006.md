# Fine-tuning encoder-decoder cho dịch, tóm tắt và biến đổi văn bản

Trong module **AI_DEEP_LEARNING**, mô hình học sâu xử lý ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị bằng cách học biểu diễn phù hợp với từng tác vụ. Với các bài toán sinh văn bản có điều kiện, đầu vào là một chuỗi nguồn và đầu ra là một chuỗi đích. Ví dụ, mô hình nhận câu tiếng Anh để tạo câu tiếng Việt, nhận một bài báo để viết bản tóm tắt, hoặc nhận một đoạn văn để viết lại theo phong cách/quy tắc mới.

Kiến trúc **encoder-decoder** phù hợp với dạng bài toán này vì encoder đọc và mã hóa chuỗi nguồn, còn decoder sinh chuỗi đích từng token, có điều kiện trên biểu diễn nguồn và các token đích đã sinh trước đó. **Fine-tuning** bắt đầu từ mô hình đã được pretrain, sau đó tiếp tục tối ưu trên các cặp dữ liệu của tác vụ đích. Các mô hình như T5, mT5, BART và mBART cung cấp những nền tảng phổ biến cho dịch, tóm tắt và text-to-text transformation.

Bài học thuộc chương **Mô hình ngôn ngữ** trình bày cấu trúc encoder-decoder, mục tiêu conditional generation, teacher forcing, chuẩn bị dữ liệu cho từng tác vụ, cách fine-tune toàn bộ tham số hoặc dùng LoRA, chiến lược giải mã, đánh giá chất lượng và kiểm soát lỗi. Ví dụ PyTorch/Hugging Face minh họa cách mã hóa cặp source-target, tính loss và sinh văn bản. Mục tiêu là xây dựng pipeline có thể tái lập và đánh giá đúng yêu cầu ngữ nghĩa của tác vụ.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích vì sao encoder-decoder phù hợp với các tác vụ biến đổi một chuỗi thành chuỗi khác.
2. Mô tả vai trò của encoder self-attention, decoder causal self-attention và cross-attention.
3. Viết xác suất conditional generation và hàm loss token-level.
4. Giải thích teacher forcing, shifted labels, padding mask và ignored label positions.
5. Phân biệt pretraining, fine-tuning toàn bộ mô hình, freezing và parameter-efficient fine-tuning.
6. Chuẩn bị dữ liệu source-target cho dịch, tóm tắt và text transformation.
7. Chọn tokenizer, max source/target length và chiến lược xử lý chuỗi dài.
8. Thiết lập optimizer, learning rate, warmup, batch size, gradient accumulation và checkpoint selection.
9. Sử dụng task prefix/instruction để phân biệt nhiều tác vụ text-to-text.
10. Chọn decoding strategy phù hợp: greedy, beam search hoặc sampling.
11. Đánh giá dịch bằng BLEU, chrF, COMET; tóm tắt bằng ROUGE/BERTScore và kiểm tra factuality.
12. Phân tích lỗi về nội dung, độ trôi nghĩa, bỏ sót thông tin, hallucination và format.
13. Fine-tune một mô hình encoder-decoder bằng PyTorch/Hugging Face.
14. Thiết kế benchmark công bằng cho các tác vụ dịch, tóm tắt và biến đổi văn bản.

## 2. Bài toán sequence-to-sequence có điều kiện

Cho chuỗi nguồn:

\[
x=(x_1,x_2,\ldots,x_m)
\]

và chuỗi đích:

\[
y=(y_1,y_2,\ldots,y_n).
\]

Mô hình cần học phân phối:

\[
P(y\mid x).
\]

Theo quy tắc phân rã tự hồi quy:

\[
P(y\mid x)=
\prod_{t=1}^{n}
P(y_t\mid y_{<t},x).
\]

Trong đó `y_{<t}` là các token đích đứng trước vị trí t. Mô hình sinh token kế tiếp dựa trên nội dung nguồn và phần đầu ra đã có.

Các ví dụ cùng có dạng này:

| Tác vụ | Source | Target |
|---|---|---|
| Dịch | Câu tiếng Anh | Câu tương đương tiếng Việt |
| Tóm tắt | Bài báo hoặc đoạn dài | Bản tóm tắt ngắn |
| Viết lại | Đoạn văn thông thường | Đoạn văn theo phong cách yêu cầu |
| Chuẩn hóa | Văn bản có lỗi định dạng | Văn bản đã chuẩn hóa |
| Trích xuất có cấu trúc | Văn bản tự do | Chuỗi theo schema/format đích |
| Chuyển đổi hướng dẫn | Nội dung dài | Danh sách bước hoặc dạng FAQ |

### 2.1. Encoder-decoder khác gì classifier?

Classifier thường ánh xạ đầu vào thành một nhãn hoặc vector logits trên một tập lớp cố định. Encoder-decoder tạo một chuỗi đầu ra có độ dài thay đổi. Vocabulary của decoder có thể gồm hàng chục nghìn token; mô hình dự đoán phân phối token tại từng bước.

Vì đầu ra là chuỗi, chất lượng cần đánh giá nhiều khía cạnh: nội dung có đúng không, có giữ thông tin quan trọng không, có tự nhiên không, có tuân thủ format không và có dừng đúng lúc không.

### 2.2. Conditional generation không có nghĩa sao chép nguồn

Trong dịch, từ ngữ và thứ tự có thể thay đổi để giữ nghĩa tự nhiên ở ngôn ngữ đích. Trong tóm tắt, đầu ra ngắn hơn và phải chọn thông tin quan trọng. Trong rewrite, cách diễn đạt thay đổi nhưng các dữ kiện được bảo toàn theo yêu cầu.

Vì vậy, fine-tuning cần dạy mô hình phép biến đổi mong muốn, không chỉ học cách chép lại source.

## 3. Cấu trúc encoder-decoder

```mermaid
flowchart TD
    A["Source tokens x"] --> B["Encoder embeddings + positions"]
    B --> C["Encoder self-attention blocks"]
    C --> D["Encoded source representations"]
    D --> G["Decoder cross-attention"]
    E["Previous target tokens"] --> F["Decoder embeddings + positions"]
    F --> H["Causal decoder self-attention"]
    H --> G
    G --> I["Feed-forward / decoder blocks"]
    I --> J["Vocabulary projection"]
    J --> K["Next-token distribution"]
```

### 3.1. Encoder

Encoder nhận toàn bộ chuỗi nguồn đã token hóa. Trong Transformer encoder, self-attention cho phép mỗi vị trí tổng hợp thông tin từ các vị trí nguồn khác, thường không dùng causal mask vì encoder được phép nhìn toàn bộ source.

Encoder tạo ma trận biểu diễn:

\[
H=\operatorname{Encoder}(x)
\in\mathbb R^{m\times d}.
\]

H chứa ngữ cảnh cho từng vị trí nguồn. Nó không nhất thiết nén cả câu thành một vector duy nhất; decoder có thể truy cập các vị trí H thông qua cross-attention.

### 3.2. Decoder

Decoder nhận các token đích trước đó. Causal self-attention bảo đảm vị trí t không nhìn thấy token đích tương lai. Nhờ đó, trong huấn luyện và suy luận, mô hình tuân theo quy tắc sinh trái sang phải.

Decoder còn có **cross-attention**: query đến từ biểu diễn decoder, key/value đến từ H của encoder. Thành phần này cho phép decoder tập trung vào các phần khác nhau của source khi sinh từng token.

### 3.3. Vocabulary projection

Hidden state tại mỗi vị trí decoder được chiếu lên vocabulary:

\[
z_t=W_oh_t+b_o,
\qquad
P(y_t\mid y_{<t},x)=\operatorname{softmax}(z_t).
\]

Mỗi bước tạo logits cho các token có thể tiếp theo. Trong nhiều kiến trúc T5, embedding input và output projection có thể dùng chung trọng số theo thiết kế; các mô hình khác có quy tắc riêng.

### 3.4. Vì sao cross-attention quan trọng?

Một câu nguồn có thể chứa nhiều thực thể, con số và mệnh đề. Khi sinh từng đoạn đích, decoder cần tham chiếu các phần source liên quan. Cross-attention cung cấp đường truy cập đến biểu diễn nguồn ở mọi bước giải mã.

Nếu source bị cắt cụt hoặc encoder không biểu diễn đủ nội dung, decoder không thể khôi phục dữ kiện đã bị mất chỉ bằng cách tăng beam size.

## 4. Các mô hình encoder-decoder pretrained

Một số họ mô hình thường gặp:

| Mô hình | Đặc điểm pretraining | Tình huống thường dùng |
|---|---|---|
| T5 | Text-to-text; tiền huấn luyện bằng mục tiêu span corruption | Dịch, tóm tắt, QA dạng text-to-text và biến đổi văn bản |
| mT5 | Phiên bản đa ngôn ngữ của T5, huấn luyện trên nhiều ngôn ngữ | Tác vụ text-to-text đa ngôn ngữ |
| BART | Denoising sequence-to-sequence; tái tạo văn bản bị làm nhiễu | Tóm tắt, sinh và biến đổi văn bản |
| mBART | Denoising đa ngôn ngữ với mục tiêu sequence-to-sequence | Dịch và tác vụ sinh đa ngôn ngữ |

Việc chọn checkpoint cần xét:

- Ngôn ngữ nguồn và đích có nằm trong phạm vi pretraining không?
- Tokenizer có xử lý tốt chữ có dấu, từ ghép, ký tự đặc biệt và code-switching không?
- Context length và giới hạn decoder có đáp ứng dữ liệu không?
- Model size có phù hợp GPU/latency budget không?
- License và điều kiện sử dụng có phù hợp ứng dụng không?
- Có checkpoint đã fine-tune cho tác vụ gần giống không?

### 4.1. T5 và task prefix

T5 dùng cách tiếp cận text-to-text: tác vụ được mô tả bằng chuỗi đầu vào có prefix. Ví dụ:

- `translate English to Vietnamese: Hello.`
- `summarize: The article describes ...`
- `rewrite formally: Please send this today.`

Prefix giúp mô hình nhận biết loại biến đổi. Chuỗi prefix cụ thể phụ thuộc checkpoint và dữ liệu huấn luyện; không phải mọi encoder-decoder đều được huấn luyện với cùng cú pháp prefix.

### 4.2. BART và mBART

BART/mBART có objective pretraining denoising: mô hình nhận văn bản bị làm nhiễu và học tái tạo chuỗi gốc. Chúng có thể fine-tune cho tóm tắt và dịch, nhưng cách chuẩn bị input, language codes, tokenizer và generation config phải theo checkpoint.

Không áp dụng task prefix T5 một cách máy móc cho BART nếu checkpoint không được huấn luyện theo quy ước đó.

## 5. Pretraining, fine-tuning và adaptation

**Pretraining** học biểu diễn/ngôn ngữ từ lượng dữ liệu lớn với objective tổng quát. **Fine-tuning** tiếp tục cập nhật mô hình trên tập dữ liệu gắn với tác vụ cụ thể.

Quy trình tổng quát:

1. Chọn pretrained encoder-decoder phù hợp.
2. Chuẩn hóa và token hóa source-target pairs.
3. Khởi tạo model weights và cấu hình task.
4. Huấn luyện bằng conditional generation loss.
5. Đánh giá trên validation và chọn checkpoint.
6. Kiểm thử trên test độc lập.
7. Đóng gói tokenizer, model, generation config và metadata.

### 5.1. Fine-tune toàn bộ mô hình

Full fine-tuning cập nhật cả encoder, decoder và các projection liên quan. Ưu điểm là mô hình có thể thích nghi sâu với domain và task. Nhược điểm là tốn GPU memory, optimizer states và thời gian; dữ liệu nhỏ có thể gây overfit hoặc làm suy giảm một số năng lực đã học.

### 5.2. Freeze một phần tham số

Có thể đóng băng encoder hoặc một số tầng và chỉ huấn luyện decoder/head. Cách này giảm số tham số cập nhật nhưng hạn chế khả năng thích nghi ở phần bị freeze.

Ví dụ, nếu source representations đã phù hợp domain và task chủ yếu cần thay đổi cách sinh, freeze encoder có thể là baseline cần thử. Nếu domain source khác xa pretraining, encoder cũng có thể cần thích nghi.

### 5.3. Parameter-efficient fine-tuning

LoRA thêm các cập nhật hạng thấp vào một số ma trận tuyến tính:

\[
W'=W+\Delta W,
\qquad
\Delta W=BA,
\]

với rank r nhỏ hơn nhiều so với kích thước đầy đủ của W. Thay vì cập nhật toàn bộ W, ta huấn luyện A và B; W gốc có thể được giữ cố định.

LoRA có thể giảm bộ nhớ optimizer và kích thước adapter, thuận tiện khi có nhiều domain/task. Hiệu quả phụ thuộc target modules, rank, alpha, dropout và dữ liệu. Cần đánh giá chất lượng tương đương full fine-tuning trong ngân sách thực tế.

## 6. Chuẩn bị dữ liệu source-target

Dữ liệu là yếu tố quyết định chất lượng fine-tuning. Mỗi ví dụ cần cặp source-target đúng, cùng task definition và cùng quy ước tokenizer.

Một record tối thiểu:

```json
{
  "source": "The system stores the training checkpoint.",
  "target": "Hệ thống lưu checkpoint huấn luyện."
}
```

Trong pipeline đa tác vụ có thể bổ sung trường task:

```json
{
  "task": "translate_en_vi",
  "source": "The system stores the training checkpoint.",
  "target": "Hệ thống lưu checkpoint huấn luyện."
}
```

### 6.1. Chất lượng cặp dịch

Kiểm tra:

- Source và target có cùng nội dung/ngữ nghĩa không?
- Hai phía có bị lệch câu hoặc thiếu đoạn không?
- Có giữ nguyên tên riêng, số liệu, đơn vị và thuật ngữ theo glossary không?
- Target có phải bản dịch của source hay bị lấy nhầm hàng?
- Có cặp trùng lặp hoặc bản dịch máy chất lượng thấp không?
- Ngôn ngữ và chiều dịch có được gắn nhãn rõ không?

Một tập dữ liệu lớn nhưng alignment sai có thể khiến mô hình học cách dịch sai hoặc bỏ qua chi tiết.

### 6.2. Chất lượng dữ liệu tóm tắt

Một record tóm tắt thường gồm document source và summary target. Cần kiểm tra:

- Summary có dựa trên source không?
- Có chứa dữ kiện không xuất hiện trong source?
- Có bỏ sót thông tin trọng yếu theo mục tiêu tác vụ?
- Độ dài có phù hợp yêu cầu không?
- Summary là extractive hay abstractive theo định nghĩa dataset?
- Có cùng một tài liệu xuất hiện ở nhiều split dưới dạng bản rút gọn hoặc paraphrase không?

Nếu target summary có lỗi factual, fine-tuning có thể khuyến khích mô hình tạo thông tin không chính xác.

### 6.3. Dữ liệu text transformation

Với rewrite, normalization, style transfer hoặc format conversion, cần định nghĩa rõ:

- Thuộc tính nào phải thay đổi?
- Nội dung nào phải được bảo toàn?
- Có được thêm giải thích hay chỉ trả kết quả?
- Các thực thể, con số, tên sản phẩm, ID và mã kỹ thuật nào phải giữ nguyên?
- Output format là văn xuôi, bullet list, JSON hay schema khác?

Ví dụ, tác vụ “viết lại trang trọng” phải thay phong cách nhưng không được đổi deadline, giá tiền hoặc người chịu trách nhiệm.

### 6.4. Chia train/validation/test

Chia theo đơn vị độc lập phù hợp:

- Dịch: tránh cùng câu hoặc cùng tài liệu song song xuất hiện ở nhiều split.
- Tóm tắt: chia theo tài liệu gốc, không để các bản cắt/crop của cùng bài nằm ở train và test.
- Rewrite: các phiên bản của cùng một nguồn phải ở cùng split.
- Dữ liệu thời gian: có thể cần split theo thời gian để mô phỏng triển khai tương lai.

Deduplication nên xét cả trùng chính xác và near-duplicate. Không dùng target test để xây vocabulary task-specific, chọn checkpoint hoặc tuning hyperparameters nếu mục tiêu là đánh giá tổng quát hóa.

## 7. Tokenization và xử lý chuỗi dài

Tokenizer chuyển văn bản thành token IDs. Encoder-decoder thường dùng subword tokenizer, vì vậy một từ có thể được tách thành nhiều token. Số token không bằng số từ hoặc số ký tự.

### 7.1. Max source length và max target length

Cần đặt hai giới hạn riêng:

- `max_source_length`: giới hạn token đầu vào.
- `max_target_length`: giới hạn token đích.

Source quá dài có thể bị cắt mất dữ kiện quan trọng. Target quá dài có thể bị cắt giữa câu hoặc mất EOS. Hãy xem phân bố độ dài theo token trên train/validation/test trước khi chọn giới hạn.

### 7.2. Xử lý tài liệu dài

Với bài báo hoặc tài liệu dài hơn context limit:

- Chia theo đoạn/câu/section rồi tóm tắt từng phần.
- Dùng hierarchical summarization: tóm tắt đoạn, sau đó tóm tắt các summary.
- Dùng retrieval/chunk selection để chọn phần liên quan.
- Chọn encoder-decoder có context window phù hợp nếu phần cứng cho phép.

Chunking có thể làm mất quan hệ xuyên đoạn hoặc lặp thông tin. Nếu ghép các summary, cần kiểm tra tính nhất quán, thời gian và entity references.

### 7.3. Truncation và padding

Batch cần tensor có cùng chiều dài. Padding thêm token đệm; attention mask chỉ ra token thực và token padding. Với labels, padding positions thường được thay bằng -100 để loss function bỏ qua chúng.

Không được mask source tokens thực hoặc target EOS một cách nhầm lẫn. Cần kiểm tra một batch đã decode ngược để chắc chắn dữ liệu vào/ra đúng.

## 8. Conditional generation loss và teacher forcing

Với target `y_1,\ldots,y_n`, negative log-likelihood:

\[
\mathcal L=
-\sum_{t=1}^{n}
\log P_\theta(y_t\mid y_{<t},x).
\]

Nếu batch có padding, chỉ cộng loss trên các vị trí target hợp lệ. Loss trung bình có thể chia theo số token không padding hoặc theo số sequence tùy implementation.

### 8.1. Teacher forcing

Trong huấn luyện, decoder nhận các token target đúng ở những vị trí trước để dự đoán token kế tiếp. Ví dụ target là:

`["Hệ", "thống", "đã", "sẵn_sàng", "</s>"]`

Decoder input được dịch phải, bắt đầu bằng decoder-start token:

`["<decoder_start>", "Hệ", "thống", "đã", "sẵn_sàng"]`

Labels tương ứng:

`["Hệ", "thống", "đã", "sẵn_sàng", "</s>"]`

Cơ chế này gọi là teacher forcing. Mô hình học dự đoán token kế tiếp với prefix đúng.

### 8.2. Shifted labels và decoder inputs

Nhiều thư viện tự tạo decoder input IDs từ labels khi nhận labels trong forward. Một số pipeline tự shift labels. Cần biết model API đang làm gì để không dịch hai lần hoặc làm lệch target.

Với T5, decoder start token thường gắn với pad token theo cấu hình model. Các kiến trúc khác có quy ước riêng. Không hard-code decoder start token nếu model config đã cung cấp.

### 8.3. Exposure bias

Khi huấn luyện, decoder thường nhìn prefix đúng; khi suy luận, nó nhìn các token do chính mô hình sinh. Một lỗi ở bước đầu có thể ảnh hưởng các bước sau. Khác biệt này thường được gọi là exposure bias.

Có thể giảm tác động bằng dữ liệu đa dạng, huấn luyện phù hợp, decoding tốt và đánh giá lỗi chuỗi. Không nên cho rằng loss teacher-forced thấp đồng nghĩa output generation luôn tốt.

### 8.4. Label smoothing

Label smoothing phân phối một phần xác suất mục tiêu sang các token khác thay vì đặt toàn bộ khối lượng vào token đúng. Nó có thể giúp regularization trong một số tác vụ, nhưng cần kiểm tra tác động đến calibration, exact-match và generation quality. Không bật mặc định mà không đo.

## 9. Thiết lập fine-tuning

### 9.1. Learning rate

Fine-tuning thường dùng learning rate nhỏ hơn pretraining vì mô hình đã có biểu diễn hữu ích. Learning rate quá lớn có thể phá hỏng kiến thức pretrained; quá nhỏ khiến mô hình thích nghi chậm.

Có thể thử một dải learning rate trên validation, ví dụ theo bậc 10, và giữ tuning budget tương đương giữa các baseline. Với LoRA, learning rate phù hợp có thể khác full fine-tuning.

### 9.2. Optimizer và weight decay

AdamW là lựa chọn phổ biến cho Transformer. Weight decay giúp regularization nhưng không nhất thiết áp dụng giống nhau cho mọi tham số; bias và normalization parameters thường được xử lý riêng trong optimizer groups.

### 9.3. Warmup và scheduler

Warmup tăng learning rate dần trong các bước đầu, giúp giảm cập nhật quá mạnh khi optimizer states chưa ổn định. Sau warmup, có thể dùng linear decay, cosine schedule hoặc scheduler khác.

Cần báo warmup ratio/steps, tổng số update steps và scheduler trong thí nghiệm.

### 9.4. Batch size và gradient accumulation

Nếu GPU memory hạn chế, có thể dùng micro-batch nhỏ và gradient accumulation. Effective batch size xấp xỉ:

\[
B_{\mathrm{effective}}
=B_{\mathrm{device}}\times
N_{\mathrm{devices}}\times
N_{\mathrm{accumulation}}.
\]

Công thức giả định mọi micro-batch có kích thước như nhau. Khi batch cuối nhỏ hoặc dùng dynamic batching, cần tính theo số mẫu/token thực.

### 9.5. Mixed precision và gradient clipping

FP16/BF16 có thể giảm memory và tăng throughput trên phần cứng hỗ trợ. FP16 thường cần loss scaling; BF16 có dải exponent rộng hơn nhưng phụ thuộc GPU/framework.

Gradient clipping giới hạn norm gradient để giảm các cập nhật quá lớn. Hãy ghi max_grad_norm và kiểm tra gradient norm trước/sau clipping khi training không ổn định.

### 9.6. Checkpoint selection và early stopping

Chọn checkpoint theo metric validation phù hợp với task, không chỉ theo train loss. Với dịch, có thể theo dõi SacreBLEU/chrF hoặc COMET; với tóm tắt, theo dõi ROUGE và factuality; với rewrite, theo dõi semantic preservation và constraint compliance.

Early stopping nên dựa trên metric đã xác định trước, patience và quy tắc tie-break. Không chọn checkpoint bằng test score.

## 10. Fine-tuning đa tác vụ với task prefixes

Một encoder-decoder có thể học nhiều tác vụ nếu input nêu rõ yêu cầu và dữ liệu đủ đại diện.

Ví dụ:

| Prefix | Source | Target |
|---|---|---|
| `translate English to Vietnamese:` | `The server is ready.` | `Máy chủ đã sẵn sàng.` |
| `summarize:` | `A long article ...` | `A short summary ...` |
| `rewrite formally:` | `Send me the file today.` | `Please send the file by the end of today.` |
| `normalize punctuation:` | `hello , world !` | `Hello, world!` |

### 10.1. Lợi ích

- Một backbone có thể chia sẻ biểu diễn qua nhiều tác vụ.
- Prefix làm rõ ý định và định tuyến sang kiểu output phù hợp.
- Có thể tiết kiệm chi phí triển khai so với nhiều model riêng.

### 10.2. Rủi ro task interference

Nếu một tác vụ có nhiều dữ liệu hơn, nó có thể chi phối gradient. Các tác vụ có format hoặc mục tiêu mâu thuẫn có thể làm giảm chất lượng lẫn nhau.

Biện pháp:

- Cân bằng số mẫu hoặc số token theo task.
- Theo dõi metric riêng từng tác vụ.
- Dùng task sampling weights.
- Đưa task prefix nhất quán vào cả train và inference.
- Thử model/adapters riêng nếu task interference đáng kể.

### 10.3. Không để prefix rò nhãn

Nếu prefix chứa đáp án hoặc thông tin chỉ có trong target, mô hình có thể học shortcut. Prefix phải mô tả tác vụ, không chứa target content. Khi đánh giá, giữ cùng quy tắc prefix đã dùng trong huấn luyện.

## 11. Fine-tuning cho dịch máy

Dịch máy chuyển source ở ngôn ngữ A thành target ở ngôn ngữ B, bảo toàn ý nghĩa và thông tin quan trọng trong cách diễn đạt tự nhiên.

### 11.1. Đặc điểm dữ liệu dịch

Cặp song ngữ cần alignment tốt. Ngoài câu thông thường, dữ liệu thực tế có thể chứa:

- Tên riêng, địa danh và tên sản phẩm.
- Ngày giờ, số tiền, đơn vị và mã định danh.
- Thuật ngữ chuyên ngành.
- Câu dài có mệnh đề phụ.
- Viết tắt, code-switching và lỗi chính tả.

Nếu tác vụ cần giữ nguyên thuật ngữ hoặc tên sản phẩm, có thể xây glossary/constraint rules hoặc thêm ví dụ huấn luyện có kiểm soát.

### 11.2. Hướng dịch và language tags

Trong mô hình đa ngôn ngữ, cần xác định rõ ngôn ngữ nguồn/đích. Có thể dùng task prefix hoặc language tokens theo checkpoint. Không được đảo source/target trong một phần dữ liệu mà không gắn nhãn chiều dịch.

### 11.3. Lỗi dịch thường gặp

- Bỏ sót phủ định hoặc điều kiện.
- Đổi số, ngày, đơn vị hoặc tên riêng.
- Dịch sai thuật ngữ do domain mismatch.
- Dịch quá sát cấu trúc nguồn làm câu đích thiếu tự nhiên.
- Tự thêm thông tin không có trong source.
- Không giữ register, mức lịch sự hoặc sắc thái.

Kiểm tra song song nội dung và độ tự nhiên; BLEU đơn lẻ không phát hiện đầy đủ các lỗi quan trọng này.

## 12. Fine-tuning cho tóm tắt

Tóm tắt tạo văn bản ngắn hơn, giữ các thông tin cốt lõi của source theo mục đích người đọc.

### 12.1. Extractive và abstractive

- **Extractive summarization:** chọn câu/đoạn có sẵn từ source.
- **Abstractive summarization:** diễn đạt lại, kết hợp hoặc cô đọng thông tin bằng câu mới.

Encoder-decoder text generation thường được fine-tune cho abstractive summarization, nhưng có thể học phong cách gần extractive nếu dữ liệu target chủ yếu trích nguyên văn.

### 12.2. Xác định độ dài và trọng tâm

Một summary tốt cần phù hợp mục đích:

- Executive summary: kết luận, tác động và khuyến nghị.
- News summary: sự kiện, chủ thể, thời điểm và kết quả.
- Scientific abstract: mục tiêu, phương pháp, kết quả và giới hạn.
- Meeting summary: quyết định, người phụ trách và deadline.

Nếu không định nghĩa mục tiêu, các annotator có thể viết summary rất khác nhau cho cùng source, làm target noise tăng.

### 12.3. Factuality

Abstractive model có thể sinh một câu nghe hợp lý nhưng không được source hỗ trợ. Cần kiểm tra từng claim, đặc biệt:

- Con số, ngày tháng, tên người/tổ chức.
- Quan hệ nhân quả.
- Mức độ chắc chắn và điều kiện.
- Kết luận hoặc khuyến nghị.
- Những gì source không đề cập.

Có thể bổ sung entailment/QA-based checks, nhưng kiểm tra tự động cũng có false positives/negatives. Với nội dung rủi ro cao, cần review của con người.

## 13. Fine-tuning cho text transformation

Text transformation gồm nhiều tác vụ có yêu cầu bảo toàn khác nhau. Ví dụ:

| Tác vụ | Thay đổi được phép | Cần bảo toàn |
|---|---|---|
| Formal rewrite | Giọng điệu, cấu trúc câu | Ý nghĩa, dữ kiện, cam kết |
| Simplification | Độ phức tạp từ vựng/câu | Nội dung cốt lõi và điều kiện |
| Grammar correction | Lỗi chính tả/ngữ pháp | Ý định và facts |
| Normalization | Viết hoa, dấu câu, format | Token/ID/giá trị cần giữ |
| Bullet conversion | Cấu trúc trình bày | Tất cả thông tin bắt buộc |
| JSON conversion | Cách biểu diễn có cấu trúc | Schema, kiểu dữ liệu, giá trị |

### 13.1. Ràng buộc preservation

Với một số tác vụ, cần bảo toàn chính xác chuỗi con như:

- Mã đơn hàng, số serial, URL.
- Tên biến, tên hàm, code snippets.
- Giá tiền, phần trăm, đơn vị.
- Ngày giờ, địa chỉ hoặc định danh.
- Tên pháp nhân hoặc tên sản phẩm.

Có thể kiểm tra bằng post-processing hoặc validator theo schema. Nếu nội dung source có nhiều định dạng tự do, cần định nghĩa quy tắc normalization trước khi so khớp.

### 13.2. Structured output

Nếu target là JSON/XML hoặc một schema cụ thể, dữ liệu huấn luyện phải nhất quán về cú pháp và kiểu. Ngoài text generation loss, cần parse validation và constraint checks trên output.

Đối với JSON, cần kiểm tra:
- Parse thành công.
- Đúng key bắt buộc.
- Đúng kiểu dữ liệu.
- Không có key thừa nếu schema cấm.
- Giá trị trích xuất có khớp source không.

Không chỉ đánh giá bằng string similarity vì hai JSON tương đương có thể khác thứ tự key/whitespace.

## 14. Decoding: biến xác suất thành chuỗi

Trong huấn luyện, mô hình tối ưu phân phối token. Khi suy luận, cần chọn một chuỗi cụ thể.

### 14.1. Greedy decoding

Mỗi bước chọn token có xác suất cao nhất:

\[
y_t=\arg\max_w P(w\mid y_{<t},x).
\]

Greedy đơn giản và nhanh, nhưng lựa chọn tốt nhất tại từng bước không nhất thiết tạo chuỗi tốt nhất toàn cục.

### 14.2. Beam search

Beam search giữ K giả thuyết có tổng log probability tốt nhất ở mỗi bước. Nó thường hữu ích cho dịch vì cần tìm chuỗi có xác suất tổng thể cao mà không duyệt toàn bộ không gian.

Beam size lớn làm tăng chi phí và không bảo đảm chất lượng luôn tăng. Cần tuning beam size và length penalty trên validation.

### 14.3. Length penalty

Nếu chỉ cộng log probabilities, chuỗi dài thường tích lũy nhiều số hạng âm hơn chuỗi ngắn. Length penalty điều chỉnh cách xếp hạng giả thuyết để giảm thiên lệch về độ dài. Công thức cụ thể khác nhau theo decoder implementation.

Nếu penalty quá lớn, mô hình có thể tạo output dài dòng; quá nhỏ có thể sinh output ngắn bất thường.

### 14.4. Sampling

Temperature, top-k và top-p sampling chọn token theo phân phối đã điều chỉnh. Sampling hữu ích khi cần nhiều cách diễn đạt hoặc đầu ra đa dạng, nhưng có thể làm tăng biến thiên và nguy cơ sai facts.

Dịch chính xác hoặc chuyển đổi theo schema thường ưu tiên decoding ổn định; rewrite sáng tạo có thể cho phép sampling nếu được kiểm tra.

### 14.5. Các tham số generation cần ghi lại

- `num_beams`.
- `max_new_tokens` hoặc max target length.
- `min_new_tokens` nếu dùng.
- `length_penalty`.
- `no_repeat_ngram_size`.
- `do_sample`, `temperature`, `top_k`, `top_p`.
- EOS/pad token IDs và stopping criteria.

Cấu hình generation là một phần của hệ thống được đánh giá. Không thay đổi generation parameters giữa các baseline mà không ghi rõ.

## 15. Đánh giá dịch máy

### 15.1. BLEU

BLEU đo mức overlap n-gram giữa hypothesis và reference, có brevity penalty để phạt bản dịch quá ngắn. BLEU thường được báo ở dạng corpus-level và cần cố định tokenizer/normalization/evaluator.

BLEU có hạn chế: paraphrase đúng nghĩa có thể bị điểm thấp nếu khác reference; từ sai nhỏ có thể bị phạt không tương xứng; điểm thay đổi theo tokenization và benchmark. Nên dùng implementation chuẩn như SacreBLEU và ghi signature/cấu hình.

### 15.2. chrF

chrF so sánh n-gram ký tự, hữu ích với ngôn ngữ giàu biến thể hình thái hoặc khi khác biệt tokenization ảnh hưởng BLEU. Nó đo overlap bề mặt, không đảm bảo ngữ nghĩa đúng.

### 15.3. COMET

COMET là họ metric học được dùng thông tin source, hypothesis và có thể reference để ước lượng chất lượng dịch gần với đánh giá con người hơn trong nhiều benchmark. Điểm COMET phụ thuộc checkpoint/version và ngôn ngữ; cần ghi rõ model metric.

### 15.4. Human evaluation

Với ứng dụng quan trọng, lấy mẫu bản dịch và đánh giá bởi người có năng lực ngôn ngữ/domain. Rubric có thể gồm adequacy, fluency, terminology, preservation of numbers/names và severity of errors.

Nên đánh giá mù khi so sánh model, thống nhất rubric và báo mức đồng thuận/biến thiên giữa người đánh giá.

## 16. Đánh giá tóm tắt

### 16.1. ROUGE

ROUGE đo overlap giữa summary được sinh và reference:

- ROUGE-1: unigram overlap.
- ROUGE-2: bigram overlap.
- ROUGE-L: longest common subsequence.

ROUGE hữu ích để so sánh độ tương đồng với reference, nhưng không trực tiếp xác minh mọi claim có được source hỗ trợ hay không.

### 16.2. BERTScore

BERTScore dùng contextual token embeddings để so khớp token theo ngữ nghĩa mềm hơn n-gram exact overlap. Kết quả phụ thuộc encoder và language coverage. BERTScore vẫn có thể đánh giá nhầm khi số liệu hoặc quan hệ logic bị thay đổi.

### 16.3. Coverage, redundancy và factuality

Có thể bổ sung các tiêu chí:

- Coverage: summary giữ các ý trọng yếu đến mức nào?
- Redundancy: có lặp ý không cần thiết không?
- Factual consistency: từng claim có được source hỗ trợ không?
- Conciseness: độ dài có phù hợp yêu cầu không?
- Readability: cấu trúc và ngôn ngữ có rõ không?

Các tiêu chí này có thể cần rubric/human review hoặc metric bổ trợ. Không nên gộp tất cả thành một con số duy nhất nếu các lỗi có mức độ nghiêm trọng khác nhau.

## 17. Đánh giá text transformation

Metric cần theo yêu cầu preservation và transformation:

| Tác vụ | Đánh giá tự động | Kiểm tra bổ sung |
|---|---|---|
| Grammar correction | Exact match/character edit, error correction metrics | Có làm đổi nghĩa không? |
| Formal rewrite | Semantic similarity, style classifier | Giữ facts, mức lịch sự và tone |
| Simplification | Readability, compression ratio | Có bỏ điều kiện/ý quan trọng không? |
| Normalization | Exact match sau chuẩn hóa | Có giữ ID, số, URL không? |
| JSON conversion | Parse rate, schema validity | Giá trị có đúng source không? |
| Bullet conversion | Coverage/semantic similarity | Có mất hoặc lặp ý không? |

Với output có cấu trúc, validator xác định thường đáng tin hơn một metric similarity chung. Với rewrite, cần kết hợp semantic preservation, style compliance và đánh giá con người.

## 18. Thực hành Hugging Face: chuẩn bị dữ liệu

Ví dụ dưới đây dùng một checkpoint encoder-decoder đa ngôn ngữ như mT5. Tên checkpoint chỉ là ví dụ; cần thay bằng model phù hợp ngôn ngữ, license và tài nguyên.

```python
from transformers import AutoTokenizer, AutoModelForSeq2SeqLM

checkpoint = "google/mt5-small"

tokenizer = AutoTokenizer.from_pretrained(checkpoint)
model = AutoModelForSeq2SeqLM.from_pretrained(checkpoint)

task_prefix = "translate English to Vietnamese: "

train_rows = [
    {
        "source": "The server is ready.",
        "target": "Máy chủ đã sẵn sàng.",
    },
    {
        "source": "Save the model checkpoint.",
        "target": "Lưu checkpoint của mô hình.",
    },
]

def preprocess(example):
    source_text = task_prefix + example["source"]
    encoded = tokenizer(
        source_text,
        max_length=256,
        truncation=True,
    )
    target = tokenizer(
        text_target=example["target"],
        max_length=128,
        truncation=True,
    )
    encoded["labels"] = target["input_ids"]
    return encoded

tokenized_rows = [preprocess(row) for row in train_rows]
```

### 18.1. Tách task prefix khỏi nội dung

Prefix được nối vào source trước tokenization. Nếu huấn luyện nhiều task, hãy chọn prefix theo trường task của từng record. Prefix phải nhất quán ở train và inference.

Ví dụ corpus dịch có thể dùng language direction rõ ràng. Corpus tóm tắt dùng prefix tóm tắt. Corpus rewrite dùng instruction mô tả phong cách và ràng buộc preservation.

### 18.2. Kiểm tra một ví dụ sau tokenization

```python
row = tokenized_rows[0]

print(tokenizer.decode(row["input_ids"]))
print(tokenizer.decode(row["labels"]))
```

Đọc ngược token IDs giúp phát hiện lỗi tokenizer, prefix, cắt cụt và target alignment trước khi huấn luyện.

## 19. Thực hành PyTorch: fine-tuning một batch

Data collator padding động theo batch và đặt label padding thành -100 để loss bỏ qua các vị trí này.

```python
import torch
from torch.utils.data import DataLoader
from transformers import DataCollatorForSeq2Seq

collator = DataCollatorForSeq2Seq(
    tokenizer=tokenizer,
    model=model,
    label_pad_token_id=-100,
)

train_loader = DataLoader(
    tokenized_rows,
    batch_size=2,
    shuffle=True,
    collate_fn=collator,
)

device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
model.to(device)
model.train()

optimizer = torch.optim.AdamW(
    model.parameters(),
    lr=2e-5,
    weight_decay=0.01,
)

for batch in train_loader:
    batch = {
        key: value.to(device)
        for key, value in batch.items()
    }

    outputs = model(**batch)
    loss = outputs.loss

    optimizer.zero_grad(set_to_none=True)
    loss.backward()
    torch.nn.utils.clip_grad_norm_(
        model.parameters(),
        max_norm=1.0,
    )
    optimizer.step()

    print("loss:", float(loss.detach()))
```

Đây là vòng lặp minh họa một batch nhỏ, chưa phải recipe production. Huấn luyện thực tế cần nhiều epoch/steps, scheduler, warmup, validation, checkpointing, gradient accumulation và theo dõi metric task. Với dữ liệu lớn, dùng Dataset/streaming thay vì giữ toàn bộ corpus trong list Python.

### 19.1. Tại sao labels được truyền vào model?

Khi nhận labels, nhiều encoder-decoder model tự tạo decoder inputs đã shift và tính cross-entropy loss. Padding label -100 được bỏ qua trong loss. Cần đọc tài liệu của model class đang dùng để xác nhận hành vi, đặc biệt khi tự tạo decoder_input_ids.

### 19.2. Thêm scheduler và gradient accumulation

Trong pipeline đầy đủ, có thể dùng learning-rate scheduler với warmup và chỉ gọi optimizer.step sau một số micro-batches. Khi dùng accumulation, loss thường được chia cho số bước tích lũy để gradient scale phù hợp.

Nếu dùng AMP, cần autocast và GradScaler phù hợp dtype/device; không trộn precision thủ công khi chưa kiểm tra stability.

## 20. Suy luận và generation

Sau fine-tuning, chuyển model sang eval và dùng generate:

```python
model.eval()

source = "translate English to Vietnamese: The server is ready."
inputs = tokenizer(
    source,
    return_tensors="pt",
    truncation=True,
    max_length=256,
).to(device)

with torch.inference_mode():
    generated = model.generate(
        **inputs,
        num_beams=4,
        max_new_tokens=128,
        length_penalty=1.0,
        early_stopping=True,
    )

prediction = tokenizer.decode(
    generated[0],
    skip_special_tokens=True,
)
print(prediction)
```

Beam size 4 và max_new_tokens 128 chỉ là cấu hình minh họa. Cần tune trên validation. Với tóm tắt, max_new_tokens phải đủ cho summary nhưng không quá lớn; với JSON, cần validate output parse được; với rewrite, cần kiểm tra preservation.

### 20.1. Batch inference

Khi xử lý batch, tokenizer padding source về chiều dài chung và model dùng attention mask. Nếu source length chênh lệch lớn, bucketing theo độ dài có thể giảm padding và tăng throughput.

### 20.2. Stop tokens

Model cần dừng khi sinh EOS hoặc gặp stopping criteria. Nếu EOS config sai, output có thể bị cắt hoặc sinh quá dài. Kiểm tra pad_token_id, eos_token_id, decoder_start_token_id theo checkpoint.

## 21. Kiểm soát rủi ro và bảo toàn thông tin

### 21.1. Hallucination

Mô hình có thể tạo dữ kiện không có trong source, nhất là khi source thiếu thông tin hoặc target training chứa hallucination. Với tóm tắt, dịch và rewrite, yêu cầu khác nhau:

- Dịch phải bảo toàn nội dung source, không thêm ý.
- Tóm tắt được phép lược bỏ chi tiết nhưng claim còn lại phải được hỗ trợ.
- Rewrite được phép thay câu chữ nhưng không đổi dữ kiện.
- Structured extraction không được tự điền trường thiếu nếu quy tắc yêu cầu null/unknown.

### 21.2. Numeric and entity consistency

Có thể xây kiểm tra hậu xử lý cho ngày, số, đơn vị, ID, tên riêng hoặc glossary. Validator phải hiểu tác vụ: một số có thể được đổi định dạng locale nhưng giá trị không được đổi; tên riêng có thể được phiên âm theo quy tắc đã thống nhất.

### 21.3. Privacy và dữ liệu nhạy cảm

Nếu fine-tuning trên dữ liệu nội bộ, kiểm tra quyền sử dụng, thông tin cá nhân, retention và quy trình xóa dữ liệu. Tránh đưa secrets, credentials hoặc dữ liệu không được phép vào corpus. Model có thể ghi nhớ ví dụ huấn luyện, nhất là dữ liệu lặp lại hoặc hiếm.

### 21.4. Human review và escalation

Với nội dung pháp lý, y tế, tài chính, an toàn hoặc quyết định quan trọng, cần xác định khi nào output phải được con người kiểm tra. Có thể dùng confidence proxy, rule checks hoặc sampling review, nhưng score model không phải bằng chứng tuyệt đối về độ đúng.

## 22. Thiết kế benchmark fine-tuning

Một thí nghiệm có thể trả lời: model nào tạo bản dịch/tóm tắt/biến đổi tốt hơn trong cùng điều kiện?

### 22.1. Protocol

1. Xác định task definition và output constraints.
2. Chốt dataset version, split và deduplication.
3. Chọn pretrained checkpoint và tokenizer.
4. Chốt max source/target length, truncation và task prefix.
5. Đặt tuning budget, optimizer, batch/effective batch và số update steps.
6. Chọn checkpoint trên validation bằng metric phù hợp.
7. Chốt generation config trên validation.
8. Chạy test độc lập một lần sau khi lựa chọn.
9. Đánh giá lỗi theo lớp/độ dài/domain và review mẫu bằng con người.
10. Báo latency, memory, model size và license.

### 22.2. Bảng kết quả

| Model | Task | Params/trainable | Data split | Metric chính | Secondary metrics | Latency | Peak memory |
|---|---|---:|---|---|---|---:|---:|
| Pretrained baseline | Ghi rõ | Ghi rõ | Ghi rõ | Đo | Đo | Đo | Đo |
| Full fine-tuning | Ghi rõ | Ghi rõ | Ghi rõ | Đo | Đo | Đo | Đo |
| LoRA/adapters | Ghi rõ | Ghi rõ | Ghi rõ | Đo | Đo | Đo | Đo |

Không điền số liệu giả định vào benchmark thật. Nếu chỉ chạy một seed, nêu rõ giới hạn. Khi chạy nhiều seed, báo mean ± SD hoặc confidence interval theo protocol.

### 22.3. Phân tích theo nhóm

- Source ngắn/vừa/dài.
- Target ngắn/dài.
- Tên riêng, con số và thuật ngữ.
- Câu phủ định, điều kiện và quan hệ nhân quả.
- Ngôn ngữ hiếm hoặc code-switching.
- Tài liệu có bảng, bullet list hoặc nhiều section.
- Tác vụ có ràng buộc output schema.

Metric trung bình có thể che giấu lỗi nghiêm trọng trên một nhóm nhỏ nhưng quan trọng.

## 23. Lỗi thường gặp và cách chẩn đoán

| Hiện tượng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Loss không giảm | Source-target lệch, labels sai hoặc learning rate không phù hợp | Decode một batch, kiểm tra shifted labels và gradient |
| Output chỉ lặp lại source | Task prefix/target format không rõ hoặc dữ liệu copy-heavy | Kiểm tra task examples và target diversity |
| Output quá ngắn | Target truncation, EOS/length penalty hoặc training target ngắn | Xem target token lengths và generation config |
| Output không dừng | EOS config sai hoặc model chưa học stopping | Kiểm tra EOS IDs và decode special tokens |
| Dịch sai số/tên riêng | Alignment kém hoặc thiếu ví dụ thuật ngữ | Audit parallel data, glossary và preservation checks |
| Summary hallucinate | Target references có lỗi, source dài hoặc thiếu grounding | Claim-level review và factuality evaluation |
| JSON không parse | Training examples format không nhất quán | Parse rate, schema validation, constrained decoding nếu có |
| Validation tốt, test kém | Leakage, domain shift hoặc tuning quá mức | Dedup, group split, external validation |
| Fine-tune làm quên năng lực khác | Full fine-tuning trên corpus hẹp | Đánh giá general capability, thử LoRA/mixed data |
| GPU hết bộ nhớ | Source/target dài, batch lớn hoặc optimizer states | Giảm batch, accumulation, mixed precision, checkpointing |
| BLEU tăng nhưng dịch kém tự nhiên | Metric overlap không phản ánh fluency/meaning đầy đủ | Human evaluation, chrF/COMET và error analysis |
| Metric tóm tắt tốt nhưng facts sai | ROUGE/BERTScore không kiểm chứng claim | Factual consistency checks và human review |
| Kết quả tái lập kém | Seed, data order, tokenizer/model version khác | Lưu config, versions, seeds và data fingerprints |

## 24. Bài tập tự luyện và đáp án đối chiếu

### Bài 1 — Xác suất conditional generation

Viết phân rã autoregressive của `P(y\mid x)` cho chuỗi đích có ba token. Giải thích điều kiện tại bước thứ ba.

<details>
<summary>Đáp án bài 1</summary>

`P(y\mid x)=P(y_1\mid x)P(y_2\mid y_1,x)P(y_3\mid y_1,y_2,x)`. Ở bước ba, mô hình dùng toàn bộ source x và hai token đích trước đó để dự đoán token thứ ba.

</details>

### Bài 2 — Vai trò các attention

Encoder self-attention, decoder causal self-attention và decoder cross-attention khác nhau ở đâu?

<details>
<summary>Đáp án bài 2</summary>

Encoder self-attention tổng hợp ngữ cảnh source, thường nhìn toàn bộ source. Decoder causal self-attention chỉ nhìn các target tokens trước/current để không rò tương lai. Cross-attention dùng decoder states làm query và encoder outputs làm key/value để truy cập source.

</details>

### Bài 3 — Teacher forcing

Target là `["Tôi","đồng","ý","</s>"]`. Viết decoder input theo nguyên tắc shift-right, giả sử decoder-start token là `<s>`.

<details>
<summary>Đáp án bài 3</summary>

Decoder input: `["<s>","Tôi","đồng","ý"]`. Labels: `["Tôi","đồng","ý","</s>"]`. Token tại mỗi vị trí được dự đoán từ prefix đúng trước đó.

</details>

### Bài 4 — Padding labels

Vì sao label padding thường được thay bằng -100 khi tính cross-entropy trong Hugging Face/PyTorch?

<details>
<summary>Đáp án bài 4</summary>

CrossEntropyLoss thường dùng ignore_index=-100 để bỏ qua các vị trí padding khỏi loss. Nhờ vậy, mô hình không bị yêu cầu dự đoán pad tokens như nội dung target. Cần giữ EOS là target hợp lệ nếu nó được dùng để dạy mô hình dừng.

</details>

### Bài 5 — Chọn metric dịch

Một mô hình dịch có BLEU tăng nhưng người đánh giá thấy nhiều câu mất tên riêng và số liệu. Vì sao BLEU chưa đủ? Nêu hai kiểm tra bổ sung.

<details>
<summary>Đáp án bài 5</summary>

BLEU đo n-gram overlap và không kiểm chứng đầy đủ facts/terminology. Có thể audit numeric/entity preservation, dùng chrF/COMET bổ trợ và human evaluation với rubric adequacy/terminology. Cần kiểm tra lỗi theo nhóm thay vì chỉ nhìn corpus score.

</details>

### Bài 6 — Tóm tắt và factuality

Một summary ngắn, ROUGE cao nhưng thêm một con số không có trong source. Metric nào cần bổ sung hoặc quy trình nào cần dùng?

<details>
<summary>Đáp án bài 6</summary>

Cần kiểm tra factual consistency/claim support, có thể dùng entailment hoặc QA-based checks và human review. ROUGE đo overlap với reference, không chứng minh mọi claim được source hỗ trợ.

</details>

### Bài 7 — Fine-tuning hay LoRA

GPU memory không đủ để full fine-tune encoder-decoder lớn. Nêu cơ chế LoRA và một trade-off cần đánh giá.

<details>
<summary>Đáp án bài 7</summary>

LoRA giữ trọng số gốc và học các ma trận cập nhật hạng thấp `BA` cho một số projection. Nó giảm số tham số trainable và optimizer memory, nhưng chất lượng phụ thuộc rank/target modules và có thể thấp hơn full fine-tuning nếu adapter capacity không đủ.

</details>

### Bài 8 — Chuỗi dài

Một bài báo dài hơn max source length. Vì sao cắt cụt đầu vào có thể làm summary sai? Nêu hai phương án xử lý.

<details>
<summary>Đáp án bài 8</summary>

Thông tin quan trọng có thể nằm ở phần bị cắt, khiến model thiếu căn cứ và tạo summary thiên lệch. Có thể dùng chunked/hierarchical summarization hoặc model/context window dài hơn; cũng có thể retrieval chọn đoạn liên quan. Cần kiểm tra mất quan hệ xuyên đoạn và lặp thông tin.

</details>

### Bài 9 — Multi-task prefix

Một model fine-tune trên dịch và tóm tắt. Nếu bỏ task prefix ở inference, lỗi nào có thể xảy ra?

<details>
<summary>Đáp án bài 9</summary>

Mô hình không biết rõ loại biến đổi cần thực hiện, có thể trộn hành vi dịch/tóm tắt hoặc tạo output sai format. Prefix/task instruction phải nhất quán với quy ước huấn luyện và có mặt ở inference.

</details>

### Bài 10 — Thiết kế benchmark

Đề xuất protocol so sánh full fine-tuning và LoRA cho dịch Anh–Việt. Nêu ít nhất bốn yếu tố cần kiểm soát và ba kết quả cần báo.

<details>
<summary>Gợi ý đáp án bài 10</summary>

Kiểm soát checkpoint/tokenizer, corpus và split, source/target lengths, task prefix, effective batch, số token/update steps, generation config, phần cứng và tuning budget. Báo SacreBLEU/chrF hoặc COMET, human adequacy/terminology review, latency, peak memory và số trainable parameters. Chọn checkpoint trên validation, đánh giá test độc lập và lặp seed nếu có thể.

</details>

## 25. Checklist trước khi triển khai fine-tuning

- [ ] Đã định nghĩa chính xác source, target và yêu cầu bảo toàn nội dung.
- [ ] Đã chọn encoder-decoder pretrained phù hợp ngôn ngữ, domain và license.
- [ ] Đã thống nhất tokenizer, normalization và task prefix.
- [ ] Đã kiểm tra alignment, duplicates và chất lượng source-target pairs.
- [ ] Đã split theo tài liệu/nguồn độc lập để tránh leakage.
- [ ] Đã thống kê source/target lengths và chọn truncation/chunking có chủ đích.
- [ ] Đã kiểm tra decoder shift, EOS, padding masks và label ignore index.
- [ ] Đã chọn full fine-tuning, freezing hay LoRA theo memory/quality budget.
- [ ] Đã thiết lập learning rate, warmup, scheduler, effective batch và clipping.
- [ ] Đã chọn checkpoint bằng validation metric phù hợp với tác vụ.
- [ ] Đã chốt generation config trên validation.
- [ ] Đã đánh giá BLEU/chrF/COMET hoặc ROUGE/BERTScore theo đúng task.
- [ ] Đã kiểm tra factuality, entity/numeric preservation và format constraints.
- [ ] Đã đo latency, throughput, memory và lưu tokenizer/model/config cùng phiên bản.
- [ ] Đã kiểm thử trên dữ liệu thực và xác định điểm cần human review.

## 26. Ghi nhớ cốt lõi

Encoder-decoder học phân phối chuỗi đích có điều kiện trên chuỗi nguồn. Encoder tạo biểu diễn source; decoder dùng causal self-attention và cross-attention để sinh token tiếp theo. Fine-tuning cập nhật pretrained model trên các cặp source-target bằng conditional generation loss, thường sử dụng teacher forcing và bỏ qua label padding.

Dịch, tóm tắt và text transformation có chung kiến trúc nhưng yêu cầu dữ liệu, preservation rules, decoding và metric khác nhau. Dịch cần giữ nghĩa, thuật ngữ và thực thể; tóm tắt cần cô đọng nhưng factual; rewrite cần thay đổi cách diễn đạt mà không làm đổi dữ kiện. BLEU/chrF/COMET, ROUGE/BERTScore và các validator chỉ đo từng khía cạnh, vì vậy cần kết hợp error analysis và human review khi phù hợp.

Với **AI_DEEP_LEARNING**, hãy chọn T5/mT5, BART/mBART hoặc encoder-decoder phù hợp dựa trên ngôn ngữ, domain, dữ liệu và tài nguyên. Fine-tuning tốt không chỉ làm loss giảm: nó phải tạo đầu ra đúng mục đích, bảo toàn thông tin cần thiết, tuân thủ format và hoạt động trong giới hạn latency/memory đã đặt ra.
