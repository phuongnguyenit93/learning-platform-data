# Gán nhãn chuỗi cho nhận dạng thực thể và các tác vụ token-level

**Gán nhãn chuỗi (sequence labeling)** là bài toán dự đoán một nhãn cho từng vị trí trong chuỗi đầu vào. Với Named Entity Recognition (NER), mô hình xác định các đoạn văn bản biểu diễn người, tổ chức, địa điểm, thời gian hoặc loại thực thể khác. Với các tác vụ token-level khác, nhãn có thể là từ loại, vai trò cú pháp, nhãn slot hoặc trạng thái của từng bước thời gian.

Khác với phân loại toàn câu, sequence labeling phải giữ đúng **ranh giới, thứ tự và sự căn chỉnh giữa input với output**. Mô hình có thể dự đoán đúng loại thực thể nhưng vẫn sai nếu bắt đầu hoặc kết thúc span ở vị trí không chính xác. Vì vậy, tokenizer, quy ước nhãn, cách xử lý subword, padding, giải mã và metric phải được thiết kế nhất quán.

Bài học thuộc chương **Biểu diễn văn bản** của mô-đun **AI_DEEP_LEARNING**. Mô-đun tập trung thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; đồng thời so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu thông qua kết quả thực nghiệm. Bài này dùng NER làm ví dụ chính, đồng thời mở rộng nguyên tắc sang POS tagging, chunking, slot filling và các bài toán gán nhãn theo từng token hoặc timestep.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt sequence labeling với sequence classification và sequence generation.
2. Xây dựng tập nhãn token-level và biểu diễn span thực thể bằng BIO/BIOES/BILOU.
3. Căn chỉnh nhãn ở cấp từ với subword tokens do tokenizer tạo ra.
4. Giải thích các kiến trúc token classification như BiLSTM, Transformer token head và CRF.
5. Huấn luyện mô hình với attention mask, padding mask và loss mask chính xác.
6. Giải mã chuỗi nhãn thành span có loại thực thể và xử lý các chuyển tiếp BIO không hợp lệ.
7. Đánh giá NER bằng entity-level precision, recall, F1 và phân tích lỗi ranh giới/loại.
8. Thiết kế split, annotation guideline và benchmark tránh leakage.

## 2. Sequence labeling là gì?

Cho chuỗi đầu vào gồm $T$ vị trí:

$$
X=(x_1,x_2,\ldots,x_T).
$$

Mô hình dự đoán chuỗi nhãn có cùng độ dài:

$$
\hat Y=(\hat y_1,\hat y_2,\ldots,\hat y_T),
\qquad \hat y_t\in\mathcal L,
$$

trong đó $\mathcal L$ là tập nhãn hữu hạn.

| Tác vụ | Input | Nhãn theo từng vị trí |
| --- | --- | --- |
| NER | Từ/token trong câu | B-PER, I-PER, B-ORG, B-LOC, O... |
| POS tagging | Từ trong câu | NOUN, VERB, ADJ, ADV... |
| Chunking | Từ trong câu | B-NP, I-NP, B-VP... |
| Slot filling | Token trong câu yêu cầu | B-DESTINATION, I-DESTINATION, B-DATE... |
| Phát hiện hoạt động | Timestep cảm biến | WALKING, RUNNING, IDLE... |

Sequence labeling thường được học bằng cách tạo biểu diễn contextual cho từng vị trí rồi dự đoán nhãn tương ứng. Biểu diễn tại vị trí $t$ có thể sử dụng ngữ cảnh bên trái, bên phải hoặc chỉ quá khứ, tùy kiến trúc và yêu cầu triển khai.

### Phân biệt với các bài toán gần nhau

- **Sequence classification:** một nhãn cho toàn chuỗi, ví dụ sentiment positive/negative.
- **Sequence labeling:** một nhãn cho mỗi token/timestep, ví dụ nhãn thực thể cho từng từ.
- **Span classification:** dự đoán nhãn cho một đoạn có start/end, không nhất thiết dự đoán độc lập từng token.
- **Sequence generation:** sinh chuỗi output, có thể khác độ dài input, ví dụ dịch máy.

NER truyền thống thường dùng sequence labeling với nhãn BIO. Một số hệ thống hiện đại dự đoán trực tiếp span hoặc dùng generative extraction; khi đó cách biểu diễn và đánh giá có thể khác.

## 3. NER và biểu diễn thực thể bằng BIO

NER xác định những đoạn văn bản nhắc đến thực thể và phân loại chúng theo schema. Một schema thường gặp:

- `PER`: người.
- `ORG`: tổ chức.
- `LOC`: địa điểm.
- `DATE` hoặc `TIME`: ngày/thời gian.
- `MISC`: loại khác tùy guideline.
- `O`: token không thuộc thực thể nào.

Các nhãn cụ thể phải theo định nghĩa của dataset. Không được tự suy diễn rằng mọi dataset đều dùng cùng taxonomy hoặc cùng quy tắc gán nhãn.

### BIO (IOB2)

BIO biểu diễn ranh giới span bằng ba dạng nhãn:

- **B-X:** token bắt đầu một thực thể loại X.
- **I-X:** token tiếp tục thực thể loại X.
- **O:** token nằm ngoài mọi thực thể.

Ví dụ câu:

> Nguyễn Văn An làm việc ở Hà Nội.

| Token | Nhãn | Ý nghĩa |
| --- | --- | --- |
| Nguyễn | B-PER | Bắt đầu thực thể người |
| Văn | I-PER | Tiếp tục thực thể người |
| An | I-PER | Kết thúc thực thể người |
| làm | O | Ngoài thực thể |
| việc | O | Ngoài thực thể |
| ở | O | Ngoài thực thể |
| Hà | B-LOC | Bắt đầu địa điểm |
| Nội | I-LOC | Tiếp tục địa điểm |

Span người là `[0, 3)` với loại `PER`; span địa điểm là `[6, 8)` với loại `LOC`. Ký hiệu `[start, end)` nghĩa là lấy vị trí start nhưng không lấy vị trí end.

BIO cho biết vị trí bắt đầu và phần tiếp nối. Ví dụ hai thực thể cùng loại đứng cạnh nhau vẫn cần một nhãn B mới để phân biệt:

```text
New     B-LOC
York    I-LOC
Boston  B-LOC
```

Nếu gán I-LOC cho Boston, hệ thống có thể hiểu Boston là phần tiếp theo của New York.

### IOB1 và IOB2

Tên gọi IOB có thể chỉ các quy ước khác nhau. Trong IOB2 (thường gọi BIO), mọi thực thể đều bắt đầu bằng B-X. Một số corpus cũ dùng IOB1 với quy tắc B khác. Khi đọc dataset hoặc dùng evaluator, cần xác nhận scheme thay vì chỉ dựa vào tên “BIO”.

### BIOES/BILOU

Một lựa chọn khác là đánh dấu rõ thực thể một token và token cuối:

| Nhãn | Ý nghĩa |
| --- | --- |
| B-X | Bắt đầu span nhiều token |
| I-X | Token ở giữa span |
| E-X hoặc L-X | Token cuối span |
| S-X hoặc U-X | Span chỉ có một token |
| O | Ngoài thực thể |

BIOES dùng E/S; BILOU thường dùng L/U. Hai quy ước tương tự về thông tin ranh giới nhưng tên nhãn không hoàn toàn giống nhau. Chọn một scheme, ghi rõ mapping và dùng cùng scheme trong train, decode và evaluation.

### Vì sao ranh giới quan trọng?

Giả sử gold span là “Đại học Bách Khoa” và dự đoán là “Bách Khoa”, cả hai đều có thể được gán loại ORG. Nhưng theo exact span matching, dự đoán sai vì thiếu phần đầu. Tương tự, span đúng vị trí nhưng loại LOC thay vì ORG cũng là một lỗi thực thể.

## 4. Tokenization và căn chỉnh nhãn

Trong pipeline hiện đại, input thường đi qua tokenizer trước khi vào Transformer. Tokenizer có thể chia một từ thành nhiều subword:

```text
Từ gốc:       playing
Subword:      play | ##ing

Từ gốc:       Washington
Subword:      Wash | ##ing | ton
```

Nhãn dataset có thể ở cấp từ, trong khi mô hình xuất logits ở cấp subword. Do đó phải xác định cách ánh xạ nhãn từ đơn vị annotation sang token IDs.

### Ba chiến lược căn chỉnh phổ biến

1. **Chỉ gán loss ở subword đầu tiên:** subword đầu nhận nhãn của từ; các subword tiếp theo dùng `-100` để loss bỏ qua.
2. **Gán nhãn cho mọi subword:** subword đầu nhận B-X, subword tiếp theo thường chuyển thành I-X; cần thống nhất cách mở rộng nhãn.
3. **Dự đoán subword rồi hợp nhất về từ/span:** dùng offset mapping hoặc word IDs để khôi phục đơn vị annotation.

Không có chiến lược nào tự động đúng cho mọi corpus. Nếu gold annotation ở cấp từ, first-subtoken thường dễ đánh giá và tránh nhân trọng số cho từ bị tokenizer chia thành nhiều mảnh.

### Special tokens và padding

Tokenizer có thể thêm [CLS], [SEP], BOS/EOS hoặc các special tokens khác. Chúng không tương ứng với từ gốc nên thường gán nhãn `-100`. Padding token cũng không có gold label và phải được bỏ qua trong loss.

Hai mask có mục đích khác nhau:

- `attention_mask`: cho biết vị trí input thật và padding để Transformer xử lý attention.
- `labels == -100` hoặc loss mask: cho biết vị trí nào không tham gia tính loss.

Special tokens thường có attention mask bằng 1 vì chúng là input token hợp lệ, nhưng label của chúng vẫn có thể là `-100`.

### Căn chỉnh bằng word IDs

Với fast tokenizer của Hugging Face, `word_ids()` cho biết mỗi subword thuộc về từ đầu vào nào:

```python
def align_word_labels(word_ids, word_labels, ignore_index=-100):
    aligned = []
    previous_word_id = None
    for word_id in word_ids:
        if word_id is None:
            aligned.append(ignore_index)
        elif word_id != previous_word_id:
            aligned.append(word_labels[word_id])
        else:
            aligned.append(ignore_index)
        previous_word_id = word_id
    return aligned
```

Hàm trên giả định `word_labels` có một nhãn cho mỗi từ đầu vào và dùng chiến lược first-subtoken. Khi batching, cần gọi `word_ids(batch_index=i)` cho từng mẫu; không dùng chung word IDs của mẫu đầu tiên cho cả batch.

### Vấn đề riêng của tiếng Việt

Trong tiếng Việt, khoảng trắng thường tách âm tiết, không phải lúc nào cũng tách từ theo nghĩa xử lý ngôn ngữ. Ví dụ `thành phố` có thể được xem là một đơn vị từ sau word segmentation, trong khi văn bản thô có hai âm tiết cách nhau bằng khoảng trắng. Tên riêng như `Hồ Chí Minh` gồm nhiều âm tiết và có thể được gán nhãn theo từ đã phân đoạn hoặc theo đơn vị khác tùy corpus.

Vì vậy, với NER tiếng Việt:

- Xác định annotation được gán theo âm tiết, từ đã word-segment hay character span.
- Giữ nguyên văn bản gốc và offset ký tự để ánh xạ lại kết quả.
- Dùng cùng word segmenter/version ở lúc tạo dataset và lúc đánh giá nếu corpus yêu cầu word-level.
- Không tự ghép/tách từ sau khi gán nhãn mà không cập nhật span và offset.
- Ghi rõ cách xử lý dấu câu, chữ hoa, dấu tiếng Việt, tên viết tắt và thực thể nhiều âm tiết.

Nếu corpus lưu span theo ký tự, có thể xem character offsets là định danh chuẩn của thực thể rồi ánh xạ sang token/subword theo offset mapping.

## 5. Kiến trúc cho sequence labeling

### BiLSTM token classifier

BiLSTM chạy một LSTM theo chiều trái sang phải và một LSTM theo chiều phải sang trái. Hai hidden states tại mỗi vị trí được ghép:

$$
h_t=[\overrightarrow h_t;\overleftarrow h_t].
$$

Một lớp tuyến tính tạo logits cho tập nhãn:

$$
z_t=W h_t+b,\qquad
p(y_t\mid X)=\operatorname{softmax}(z_t).
$$

BiLSTM tận dụng cả ngữ cảnh trái và phải, phù hợp NER offline khi toàn câu có sẵn. Nếu cần dự đoán online tại thời điểm $t$, nhánh backward sẽ nhìn tương lai nên không phù hợp với yêu cầu causal.

### Transformer token classification

Transformer encoder tạo contextual representation cho mỗi token. Với hidden state cuối $h_t$, classification head dự đoán:

$$
z_t=W h_t+b,\qquad z_t\in\mathbb R^{|\mathcal L|}.
$$

Mỗi token có một vector logits trên các nhãn. Encoder bidirectional có thể dùng ngữ cảnh hai phía; decoder causal chỉ dùng prefix. Với NER câu hoàn chỉnh, encoder bidirectional là lựa chọn phổ biến.

Pretrained language model có thể cung cấp biểu diễn ngữ cảnh giàu thông tin. Tuy nhiên, kết quả còn phụ thuộc tokenizer, domain pretraining, annotation quality, dữ liệu fine-tune và độ dài context.

### CRF trên đầu ra token

Softmax độc lập dự đoán từng token mà không mô hình hóa tường minh chuyển tiếp nhãn. Conditional Random Field (CRF) thêm điểm chuyển tiếp giữa các nhãn để đánh giá toàn bộ chuỗi.

Với emission score $e_t(y_t)$ và transition score $A_{y_{t-1},y_t}$:

$$
\operatorname{Score}(X,Y)
=\sum_{t=1}^{T}e_t(y_t)
+\sum_{t=2}^{T}A_{y_{t-1},y_t}
+a_{\mathrm{start},y_1}
+a_{y_T,\mathrm{end}}.
$$

Xác suất chuỗi nhãn:

$$
p(Y\mid X)=
\frac{\exp(\operatorname{Score}(X,Y))}
{\sum_{Y'}\exp(\operatorname{Score}(X,Y'))}.
$$

Loss âm log-likelihood:

$$
\mathcal L_{\mathrm{CRF}}
=-\operatorname{Score}(X,Y_{\mathrm{gold}})
+\log\sum_{Y'}\exp(\operatorname{Score}(X,Y')).
$$

Khi suy luận, thuật toán Viterbi tìm chuỗi có tổng score lớn nhất. Có thể đặt transition không hợp lệ (ví dụ I-PER theo sau O trong BIO2) thành score rất âm hoặc loại khỏi tập đường đi.

### Khi nào CRF hữu ích?

- Nhãn có quy luật chuyển tiếp rõ, như BIO/BILOU.
- Muốn giải mã chuỗi hợp lệ theo score toàn chuỗi thay vì argmax từng token.
- Dataset đủ để học transition scores và pipeline có evaluator tương ứng.

CRF không tự sửa annotation sai, không khắc phục leakage và không đảm bảo cải thiện F1. Với pretrained Transformer mạnh, softmax head đơn giản có thể đã tốt; nên xem CRF là một biến thể cần ablation.

## 6. Loss, masking và huấn luyện

Với token classifier softmax, cross-entropy ở từng vị trí:

$$
\ell_t=-\log p_\theta(y_t\mid X).
$$

Chỉ tính loss ở vị trí có nhãn hợp lệ:

$$
\mathcal L=
\frac{\sum_{b,t}m_{b,t}\ell_{b,t}}
{\sum_{b,t}m_{b,t}},
\qquad
m_{b,t}=\mathbf 1[y_{b,t}\ne -100].
$$

`-100` là giá trị `ignore_index` mặc định phổ biến của PyTorch cross entropy. Cần dùng nhất quán trong dataset, collator và model loss.

### Vì sao phải mask?

- Special tokens không có nhãn NER.
- Subword continuation có thể bị bỏ qua nếu dùng first-subtoken strategy.
- Padding không đại diện nội dung.
- Một số dataset có vùng không được annotate hoặc nhãn cần bỏ qua; phải phân biệt rõ với nhãn O.

Không gán O cho mọi vị trí bỏ qua chỉ để tensor có cùng độ dài. Làm vậy khiến mô hình bị phạt khi dự đoán thực thể ở các vị trí không có gold label.

### Class imbalance

Trong NER, nhãn O thường chiếm phần lớn token. Accuracy token-level cao có thể đạt được bằng cách dự đoán O quá nhiều, trong khi recall thực thể thấp.

Các cách xử lý có thể thử:

- Thu thập thêm ví dụ thực thể hiếm và đa dạng ngữ cảnh.
- Kiểm tra chất lượng annotation và phân bố theo entity type.
- Điều chỉnh sampling ở cấp câu/tài liệu để tăng cơ hội thấy thực thể hiếm.
- Thử class-weighted loss hoặc focal loss như một ablation.
- Theo dõi entity-level recall/F1 theo từng loại.

Class weights cần được tính từ train split và đánh giá tác động lên precision/recall. Tăng trọng số cho nhãn hiếm quá mạnh có thể làm tăng false positives hoặc phá vỡ ranh giới.

### Regularization và optimizer

Các yếu tố thường cần ghi:

- Optimizer, learning rate, weight decay và scheduler.
- Batch size, gradient accumulation, max sequence length.
- Dropout ở encoder/head và gradient clipping.
- Số epoch/optimizer steps, warmup và early stopping rule.
- Pretrained checkpoint, tokenizer và phiên bản model.
- Random seeds và checkpoint selection metric.

Chọn checkpoint trên validation bằng entity-level metric đã định trước; không chọn epoch dựa trên test.

## 7. Giải mã chuỗi nhãn thành thực thể

Sau forward pass, mỗi vị trí có thể nhận nhãn bằng argmax:

$$
\hat y_t=\arg\max_{y\in\mathcal L}z_t(y).
$$

Với BIO, cần chuyển dãy nhãn thành span. Một decoder đơn giản:

1. Gặp B-X: đóng span đang mở và bắt đầu span loại X.
2. Gặp I-X cùng loại với span đang mở: nối vào span.
3. Gặp I-X nhưng không có span loại X đang mở: xử lý theo quy tắc repair đã định (thường coi như B-X).
4. Gặp O: đóng span đang mở.
5. Hết chuỗi: đóng span cuối.

Quy tắc repair phải thống nhất giữa các lần chạy. Nếu dùng CRF với transition constraints, có thể giảm số chuỗi không hợp lệ trước bước hậu xử lý.

### Ví dụ decoder BIO

```python
def bio_to_spans(tags):
    spans = []
    active_type = None
    active_start = None

    def close(end):
        nonlocal active_type, active_start
        if active_type is not None:
            spans.append((active_start, end, active_type))
        active_type = None
        active_start = None

    for index, tag in enumerate(tags):
        if tag == "O" or tag is None:
            close(index)
            continue

        prefix, separator, entity_type = tag.partition("-")
        if not separator or prefix not in {"B", "I"}:
            close(index)
            continue

        if prefix == "B":
            close(index)
            active_type = entity_type
            active_start = index
        elif active_type != entity_type:
            close(index)
            active_type = entity_type
            active_start = index

    close(len(tags))
    return spans


tags = ["B-PER", "I-PER", "O", "B-LOC", "I-LOC"]
assert bio_to_spans(tags) == [(0, 2, "PER"), (3, 5, "LOC")]
```

Span trả về theo quy ước `[start, end)` trên dãy token đã truyền vào. Nếu cần offset ký tự trong văn bản gốc, phải ánh xạ token span qua offset mapping; không dùng chỉ số token làm chỉ số ký tự.

### Hậu xử lý subword

Nếu chỉ gán loss ở subword đầu, khi suy luận có thể chỉ lấy dự đoán tại subword đầu của mỗi word ID rồi khôi phục nhãn theo từ. Nếu dự đoán ở mọi subword, cần một bước hợp nhất khác. Không được đánh giá trực tiếp dãy subword với gold word-level mà chưa chuyển về cùng đơn vị.

## 8. Đánh giá NER và token-level tasks

### Entity-level exact match

Một thực thể dự đoán được tính đúng khi đồng thời khớp:

- Tài liệu/câu chứa thực thể.
- Vị trí bắt đầu.
- Vị trí kết thúc.
- Loại thực thể.

Dùng span tuple `(document_id, start, end, entity_type)` để đối chiếu. Với exact matching:

$$
P=\frac{TP}{TP+FP},\qquad
R=\frac{TP}{TP+FN},
$$

$$
F_1=\frac{2PR}{P+R}.
$$

Trong đó TP là số span dự đoán khớp gold, FP là span dự đoán không có trong gold, FN là span gold bị bỏ sót.

**Ví dụ:** gold là `(0, 3, PER)`, dự đoán `(0, 2, PER)`. Đây là FP cho span dự đoán và FN cho span gold theo exact matching, dù token overlap lớn.

### Token-level metric và entity-level metric

Token accuracy đo tỷ lệ vị trí có nhãn đúng. Nó hữu ích để chẩn đoán nhưng có thể gây hiểu nhầm khi O chiếm đa số. Entity-level F1 phản ánh việc tìm đúng span và loại thực thể; đây thường là metric chính cho NER.

Nên báo cáo:

- Micro precision/recall/F1 trên toàn bộ entity spans.
- F1 theo từng entity type.
- Macro-F1 theo entity type nếu các lớp có ý nghĩa ngang nhau.
- Token-level accuracy/F1 như chỉ số phụ.
- Strict exact-span metric; nếu có partial overlap metric, ghi rõ đó là metric bổ sung.

Không so sánh hai kết quả nếu một bên tính exact entity match còn bên kia tính token-level F1 mà không làm rõ.

### Micro và macro

- **Micro:** cộng TP/FP/FN qua các loại thực thể rồi tính P/R/F1; loại phổ biến có ảnh hưởng lớn hơn.
- **Macro:** tính metric từng loại rồi lấy trung bình; làm nổi bật hiệu năng ở loại hiếm.

Với dataset lệch lớp, báo cả micro và per-type metrics giúp thấy mô hình đang bỏ sót loại nào.

### Evaluator và quy ước span

Khi dùng evaluator như seqeval hoặc thư viện span metric, cần cố định:

- Scheme (IOB1, IOB2, BIOES, BILOU).
- Strict hay permissive span matching.
- Cách xử lý chuỗi nhãn sai định dạng.
- Cách xử lý entity type không có trong schema.
- Cách bỏ qua vùng không annotate.
- Quy ước offset `[start, end)` và đơn vị token/word/character.

Một thay đổi nhỏ trong evaluator có thể làm F1 khác đáng kể. Lưu phiên bản thư viện và cấu hình đánh giá cùng experiment config.

## 9. Nested entities và các giới hạn của BIO

BIO thông thường giả định mỗi token chỉ thuộc tối đa một span phẳng. Nó không biểu diễn tự nhiên:

- **Nested entities:** một thực thể nằm bên trong thực thể khác, ví dụ tên tổ chức chứa tên địa điểm.
- **Overlapping spans:** hai thực thể chồng lấn một phần.
- **Discontinuous entities:** một thực thể gồm nhiều đoạn không liên tục.

Nếu schema có nested/overlapping spans, cần cân nhắc:

- Span classification với cặp start/end.
- Boundary pointer hoặc biaffine span scorer.
- Layered BIO (nhiều lớp nhãn).
- Hypergraph hoặc cấu trúc dự đoán phù hợp.

Không ép annotation nested vào một chuỗi BIO phẳng nếu việc đó làm mất thông tin. Cần mô tả rõ giới hạn biểu diễn trong dataset và chọn evaluator theo schema.

## 10. Thiết kế dữ liệu và annotation

Chất lượng NER phụ thuộc mạnh vào định nghĩa nhãn và tính nhất quán của người gán nhãn.

### Annotation guideline

Một guideline tốt cần nêu:

- Định nghĩa từng entity type và ví dụ dương/âm.
- Quy tắc span: lấy danh xưng, hậu tố, dấu câu hoặc thành phần tên nào.
- Cách xử lý tên viết tắt, bí danh, tên nước ngoài và biến thể chính tả.
- Quy tắc với thực thể lồng nhau, mơ hồ hoặc thiếu ngữ cảnh.
- Cách gán nhãn thời gian, số tiền, mã định danh nếu thuộc schema.
- Cách đánh dấu vùng không chắc chắn/không annotate.

Nên có vòng adjudication cho trường hợp bất đồng, đo inter-annotator agreement phù hợp và cập nhật guideline trước khi tạo benchmark cuối.

### Chia train/validation/test

Không chia ngẫu nhiên câu nếu nhiều câu từ cùng một tài liệu, người viết, khách hàng hoặc nguồn có thể xuất hiện ở cả train và test. Tùy mục tiêu tổng quát hóa, có thể chia theo:

- Tài liệu hoặc nguồn xuất bản.
- Người dùng/người viết/khách hàng.
- Phiên hội thoại hoặc phiên ghi nhận.
- Thời gian nếu hệ thống triển khai trên dữ liệu tương lai.

Giữ cùng schema và label mapping giữa các split. Fit tokenizer bổ sung, vocabulary domain hoặc normalization chỉ trên train nếu bước đó học từ dữ liệu. Không dùng test để chỉnh taxonomy, threshold hoặc annotation policy.

### Leakage thường gặp

- Cùng tài liệu xuất hiện ở train và test qua các câu khác nhau.
- Các bản sao hoặc near-duplicate của cùng nội dung nằm ở hai split.
- Entity dictionary được tạo từ toàn bộ dữ liệu bao gồm test.
- Chuẩn hóa/case mapping dùng thống kê hoặc từ điển được xây từ test.
- Chọn checkpoint/threshold sau khi xem test.

Nếu mục tiêu là nhận diện thực thể mới hoặc domain mới, cần thiết kế split phản ánh điều đó (ví dụ temporal split hoặc source-held-out), thay vì chỉ random split.

## 11. Ví dụ fine-tune Transformer token classifier bằng PyTorch

Ví dụ dưới đây dùng fast tokenizer, word-level labels và chiến lược first-subtoken. Mỗi mẫu là một danh sách từ đã được annotation; `label_list` là danh sách nhãn theo thứ tự cố định của dataset.

### Chuẩn bị batch và căn chỉnh nhãn

```python
import torch
from transformers import AutoTokenizer, AutoModelForTokenClassification

checkpoint = "bert-base-multilingual-cased"
tokenizer = AutoTokenizer.from_pretrained(checkpoint, use_fast=True)

label_list = ["O", "B-PER", "I-PER", "B-ORG", "I-ORG", "B-LOC", "I-LOC"]
label2id = {label: index for index, label in enumerate(label_list)}
id2label = {index: label for label, index in label2id.items()}

batch_words = [
    ["Nguyễn", "Văn", "An", "làm", "việc", "ở", "Hà", "Nội"],
    ["Công", "ty", "ABC", "đặt", "tại", "Đà", "Nẵng"],
]
batch_word_labels = [
    ["B-PER", "I-PER", "I-PER", "O", "O", "O", "B-LOC", "I-LOC"],
    ["B-ORG", "I-ORG", "I-ORG", "O", "O", "B-LOC", "I-LOC"],
]

encoding = tokenizer(
    batch_words,
    is_split_into_words=True,
    padding=True,
    truncation=True,
    return_tensors="pt",
)

aligned_labels = []
for batch_index, word_labels in enumerate(batch_word_labels):
    word_ids = encoding.word_ids(batch_index=batch_index)
    aligned = []
    previous_word_id = None

    for word_id in word_ids:
        if word_id is None:
            aligned.append(-100)
        elif word_id != previous_word_id:
            aligned.append(label2id[word_labels[word_id]])
        else:
            aligned.append(-100)
        previous_word_id = word_id

    aligned_labels.append(aligned)

labels = torch.tensor(aligned_labels, dtype=torch.long)
assert labels.shape == encoding["input_ids"].shape
```

`is_split_into_words=True` có nghĩa mỗi phần tử trong danh sách đầu vào đã là một word unit. Nếu dữ liệu tiếng Việt đang ở cấp âm tiết hoặc character spans, phải chuyển về đúng đơn vị annotation trước khi dùng đoạn code này. Không truyền nguyên câu thành một danh sách ký tự hoặc tự split bằng khoảng trắng nếu corpus có word segmentation riêng.

### Khởi tạo model và train một bước

```python
model = AutoModelForTokenClassification.from_pretrained(
    checkpoint,
    num_labels=len(label_list),
    id2label=id2label,
    label2id=label2id,
)

optimizer = torch.optim.AdamW(model.parameters(), lr=3e-5)
model.train()
optimizer.zero_grad(set_to_none=True)
outputs = model(
    input_ids=encoding["input_ids"],
    attention_mask=encoding["attention_mask"],
    labels=labels,
)

loss = outputs.loss
loss.backward()
torch.nn.utils.clip_grad_norm_(model.parameters(), max_norm=1.0)
optimizer.step()
print("token classification loss:", float(loss.detach()))
```

Model token classification của Transformers thường dùng cross-entropy với ignore index `-100`; special tokens, continuation subwords và padding đã được loại khỏi loss. Trong training loop đầy đủ, cần optimizer step, zero gradients, scheduler và gradient clipping nếu dùng.

### Khôi phục dự đoán về cấp từ

```python
model.eval()
with torch.inference_mode():
    logits = model(
        input_ids=encoding["input_ids"],
        attention_mask=encoding["attention_mask"],
    ).logits

batch_predictions = []
for batch_index in range(len(batch_words)):
    word_ids = encoding.word_ids(batch_index=batch_index)
    predictions = []
    previous_word_id = None

    for token_index, word_id in enumerate(word_ids):
        if word_id is None or word_id == previous_word_id:
            previous_word_id = word_id
            continue

        label_id = int(logits[batch_index, token_index].argmax())
        predictions.append(id2label[label_id])
        previous_word_id = word_id

    batch_predictions.append(predictions)

assert len(batch_predictions[0]) == len(batch_words[0])
```

Ví dụ khôi phục lấy dự đoán tại subword đầu của mỗi word ID vì training chỉ tính loss ở vị trí đó. Nếu dùng chiến lược gán nhãn mọi subword, cần một bước hợp nhất khác. Khi `truncation=True`, một số từ cuối có thể bị cắt; phải loại hoặc xử lý các mẫu bị truncate theo quy tắc đã định và không giả định mọi word đều có prediction.

## 12. Case study: NER cho yêu cầu hỗ trợ khách hàng

Giả sử hệ thống cần trích xuất `PRODUCT`, `LOCATION` và `DATE` từ yêu cầu tiếng Việt:

> Tôi muốn đổi máy lọc nước tại Đà Nẵng vào ngày 20/12.

Một annotation theo word units có thể là:

| Token | Nhãn |
| --- | --- |
| Tôi | O |
| muốn | O |
| đổi | O |
| máy_lọc_nước | B-PRODUCT |
| tại | O |
| Đà | B-LOCATION |
| Nẵng | I-LOCATION |
| vào | O |
| ngày | B-DATE |
| 20/12 | I-DATE |

Các span dự kiến:

| Span | Type | Giá trị trích xuất |
| --- | --- | --- |
| `[3, 4)` | PRODUCT | máy_lọc_nước |
| `[5, 7)` | LOCATION | Đà Nẵng |
| `[8, 10)` | DATE | ngày 20/12 |

Đây là ví dụ minh họa schema. Trong sản phẩm thực tế, cần quyết định “ngày” có nằm trong span DATE hay chỉ “20/12”; tương tự, “máy lọc nước” có thể được word-segment thành một token hoặc nhiều token. Quy tắc đó phải được ghi trong annotation guideline.

### Quy trình thực nghiệm

1. Xây dựng schema và guideline cho PRODUCT/LOCATION/DATE.
2. Gán nhãn ở cấp span ký tự trên văn bản gốc; chuyển sang word/token labels bằng offset mapping.
3. Chia train/validation/test theo tài liệu hoặc khách hàng để tránh các mẫu yêu cầu lặp lại rơi vào nhiều split.
4. Fine-tune một multilingual Transformer token classifier với first-subtoken alignment.
5. Giải mã BIO, khôi phục span và đánh giá exact entity F1 theo từng loại.
6. Phân tích lỗi theo loại thực thể, độ dài span, cách viết tắt và từ ngoài miền.
7. So sánh với BiLSTM-CRF hoặc baseline từ điển/regex nếu phù hợp.

### Phân tích lỗi cần lưu

- Boundary error: đúng loại nhưng thiếu/thừa từ ở đầu/cuối.
- Type error: đúng span nhưng sai entity type.
- Missed entity: gold có span nhưng model dự đoán O.
- False positive: model tạo span không có trong gold.
- Segmentation/alignment error: tokenizer hoặc word segmenter khiến offset không khớp.
- Annotation ambiguity: guideline chưa xác định rõ span hoặc type.

Phân loại lỗi như vậy giúp biết cần cải thiện dữ liệu, tokenizer, model head hay decoding.

## 13. Các lỗi thường gặp

1. **Nhầm token với từ:** một từ có thể thành nhiều subword; tiếng Việt còn có khác biệt giữa âm tiết và từ đã word-segment.
2. **Gán nhãn O cho special tokens/padding:** khiến mô hình học nhãn không có ý nghĩa.
3. **Tính loss trên mọi subword khi gold chỉ ở cấp từ:** làm một từ bị chia nhiều mảnh có trọng số lớn hơn.
4. **Không chuyển nhãn khi mở rộng subword:** continuation token của một entity có thể cần I-X theo policy.
5. **Dùng attention_mask thay cho loss mask:** attention mask và label ignore index giải quyết hai việc khác nhau.
6. **Đánh giá ở subword trong khi gold ở word/span:** metric không cùng đơn vị.
7. **Chỉ báo cáo token accuracy:** nhãn O phổ biến có thể che giấu recall thực thể thấp.
8. **Dùng BIO không thống nhất:** IOB1/IOB2/BIOES khác quy tắc và evaluator.
9. **Giải mã I-X sau O mà không có repair/constraint:** tạo span không hợp lệ hoặc evaluator diễn giải khác nhau.
10. **Bỏ qua span boundary:** đúng type nhưng sai start/end vẫn là lỗi exact match.
11. **Ép nested entity vào BIO phẳng:** làm mất cấu trúc annotation.
12. **Chia câu ngẫu nhiên từ cùng tài liệu:** gây leakage qua ngữ cảnh hoặc câu gần trùng.
13. **Dùng từ điển tạo từ toàn bộ dữ liệu:** có thể đưa thông tin validation/test vào train.
14. **Cắt chuỗi mà không kiểm tra entity bị cắt:** span gold có thể biến thành span không đầy đủ.
15. **Chọn checkpoint theo test F1:** biến test thành validation và làm kết quả lạc quan.
16. **Không lưu label mapping/tokenizer version:** kết quả khó tái lập và có thể đảo nhãn khi inference.

## 14. Bài tập tự luyện

### Bài A — Gán nhãn BIO

Gán nhãn BIO cho câu:

> Công ty FPT mở văn phòng tại Thành phố Hồ Chí Minh.

Dùng các loại `ORG` và `LOC`. Giả sử word units đã được xác định như câu hiển thị; hãy nêu rõ span của từng thực thể.

### Bài B — Chuyển BIO thành span

Cho dãy nhãn:

```text
O, B-PER, I-PER, O, B-ORG, I-ORG, I-ORG, O
```

Liệt kê các span theo chỉ số `[start, end)` và entity type.

### Bài C — Căn chỉnh subword

Một tokenizer trả về:

```text
Tokens:    [CLS], New, ##York, works, [SEP], [PAD]
Word IDs:  None, 0,   0,     1,     None, None
Word tags: LOC, O
```

Với first-subtoken strategy và ignore index `-100`, hãy viết label IDs theo tên nhãn (chưa cần đổi sang số).

### Bài D — Entity-level metric

Gold có 10 thực thể. Mô hình dự đoán 12 span, trong đó 7 span khớp chính xác cả boundary và type. Tính precision, recall và F1 exact entity.

### Bài E — Class imbalance

Một mô hình đạt token accuracy 97% nhưng entity-level recall chỉ 54%. Nêu hai nguyên nhân có thể và ba hướng cải thiện cần kiểm chứng.

### Bài F — Nested entity

Một corpus cần nhận diện cả “University of California” là ORG và “California” là LOC bên trong span đó. Vì sao một chuỗi BIO phẳng khó biểu diễn đồng thời hai span? Nêu hai cách mô hình hóa khác.

### Bài G — Split và leakage

Một bộ dữ liệu gồm 100.000 câu được trích từ 500 tài liệu. Nhóm random split theo câu, khiến các câu từ cùng tài liệu có thể nằm ở train và test. Phân tích nguy cơ leakage và đề xuất cách chia phù hợp với mục tiêu tổng quát hóa sang tài liệu mới.

### Đáp án tự đối chiếu

**A.** Một cách gán nhãn nếu `Thành_phố` là một word unit:

| Token | Nhãn |
| --- | --- |
| Công | B-ORG |
| ty | I-ORG |
| FPT | I-ORG |
| mở | O |
| văn | O |
| phòng | O |
| tại | O |
| Thành_phố | B-LOC |
| Hồ | I-LOC |
| Chí | I-LOC |
| Minh | I-LOC |

Span ORG là `[0, 3)`, span LOC là `[7, 11)`. Nếu corpus dùng word segmentation khác, ranh giới token có thể khác nhưng span ký tự cần nhất quán.

**B.** `(1, 3, PER)` và `(4, 7, ORG)`.

**C.** `-100, LOC, -100, O, -100, -100`. [CLS], [SEP], [PAD] và continuation subword bị bỏ qua trong loss.

**D.** $TP=7$, $FP=12-7=5$, $FN=10-7=3$. Precision $=7/12\approx0,5833$; recall $=7/10=0,7$; F1 $=2(7)/(12+10)=14/22\approx0,6364$.

**E.** O chiếm đa số nên token accuracy cao dù mô hình bỏ sót entity; mô hình có thể dự đoán span quá ngắn/sai boundary hoặc thiên về nhãn phổ biến. Hướng cải thiện: xem per-type precision/recall và confusion; tăng dữ liệu/augmentation hợp lệ cho entity hiếm; điều chỉnh sampling hoặc thử weighted/focal loss; kiểm tra annotation và tokenizer alignment; thử CRF/constrained decoding. Cần ablation trên validation và báo exact entity F1.

**F.** BIO phẳng chỉ gán một nhãn cho mỗi token nên một token không thể đồng thời thuộc hai span khác loại. Có thể dùng span classification với start/end pairs, hoặc layered BIO/multi-layer tagging; boundary pointer/biaffine span scorer cũng là lựa chọn.

**G.** Câu từ cùng tài liệu có thể chia sẻ tên riêng, chủ đề, cách viết và ngữ cảnh; mô hình có thể ghi nhớ nguồn thay vì tổng quát hóa. Nên group split theo document ID, ví dụ giữ toàn bộ câu của một tài liệu ở một split; nếu mục tiêu là dữ liệu tương lai, cân nhắc temporal split và báo phân bố entity types theo split.

## 15. Checklist triển khai sequence labeling

- [ ] Xác định đơn vị annotation là character span, word, subword hay timestep.
- [ ] Viết schema và guideline rõ cho từng entity type.
- [ ] Chọn BIO/IOB2, BIOES hoặc BILOU và cố định evaluator tương ứng.
- [ ] Với tiếng Việt, ghi rõ âm tiết, word segmentation và offset mapping.
- [ ] Lưu label-to-ID mapping cùng tokenizer/model version.
- [ ] Căn chỉnh word labels với subwords bằng quy tắc đã định.
- [ ] Gán ignore index cho special tokens, continuation pieces (nếu cần) và padding.
- [ ] Giữ riêng attention mask và loss mask.
- [ ] Xử lý truncation để không đánh giá span bị cắt như span hoàn chỉnh.
- [ ] Chọn BiLSTM/Transformer/CRF theo yêu cầu ngữ cảnh và latency.
- [ ] Nếu dùng CRF, mask đúng độ dài và ràng buộc transition theo label scheme.
- [ ] Chọn checkpoint bằng validation entity-level F1.
- [ ] Đánh giá exact entity precision/recall/F1 và báo theo từng loại.
- [ ] Kiểm tra nested/overlapping entities có nằm ngoài khả năng BIO phẳng không.
- [ ] Chia split theo tài liệu/nguồn/nhóm độc lập để tránh leakage.
- [ ] Phân tích boundary, type, missed entity, false positive và alignment errors.
- [ ] Lưu cấu hình, seeds, manifest, tokenizer, checkpoint và evaluator version.

**Kết luận:** Sequence labeling gắn dự đoán với từng vị trí trong chuỗi, còn NER đòi hỏi khôi phục đúng span và entity type. Thành công phụ thuộc không chỉ vào encoder mà còn vào schema, tokenization, subword alignment, masking, decoding và entity-level evaluation. Trong **AI_DEEP_LEARNING**, cần xây dựng pipeline nhất quán từ văn bản gốc tới token labels và span output; sau đó đánh giá trên split độc lập với metric phù hợp để biết mô hình thực sự nhận diện được thực thể và các cấu trúc token-level hay chưa.
