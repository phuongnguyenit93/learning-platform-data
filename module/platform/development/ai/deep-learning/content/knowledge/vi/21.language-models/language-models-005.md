# Fine-tuning encoder cho phân loại và gán nhãn văn bản

> **Học phần:** **AI_DEEP_LEARNING** — chương **Mô hình ngôn ngữ**. Encoder pretrained như BERT hoặc RoBERTa đã học biểu diễn ngữ cảnh từ một corpus lớn. Fine-tuning điều chỉnh các tham số này trên dữ liệu có nhãn để giải quyết tác vụ cụ thể. Bài học tập trung vào hai nhóm tác vụ phổ biến: **phân loại văn bản** (một nhãn hoặc nhiều nhãn cho cả câu/tài liệu) và **gán nhãn token** (dự đoán nhãn cho từng vị trí, thường dùng cho NER hoặc POS tagging). Trọng tâm là chọn prediction head, chuẩn bị dữ liệu, căn chỉnh nhãn với subword, huấn luyện ổn định và đánh giá đúng đơn vị của tác vụ.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích vai trò của encoder pretrained và lý do fine-tuning thường cập nhật đồng thời encoder với task head.
2. Phân biệt sequence classification, multi-label classification và token classification.
3. Chuẩn bị dữ liệu, tokenizer, attention mask, padding và label mapping cho từng tác vụ.
4. Xây dựng classification head từ pooled representation hoặc hidden state của token đặc biệt.
5. Xây dựng token classification head từ hidden state tại từng vị trí.
6. Căn chỉnh nhãn từ gốc với subword token, đồng thời bỏ qua special tokens và padding trong loss.
7. Huấn luyện bằng AdamW, learning-rate warmup, gradient clipping và early stopping.
8. Chọn metric phù hợp với mất cân bằng lớp và gán nhãn thực thể.
9. Tránh data leakage, sai lệch do split, lỗi nhãn và các lỗi thường gặp khi fine-tune.
10. Thiết kế thí nghiệm tái lập và triển khai encoder đã fine-tune.

## 2. Encoder pretrained và fine-tuning

### 2.1. Encoder biểu diễn ngữ cảnh

Encoder Transformer nhận chuỗi token ID cùng attention mask và tạo hidden state theo từng vị trí:

\[
H=\operatorname{Encoder}_\theta(X,M),
\qquad H\in\mathbb R^{B\times T\times d}.
\]

Trong đó:

- \(B\): batch size;
- \(T\): sequence length sau padding;
- \(d\): hidden dimension;
- \(X\): token IDs;
- \(M\): attention mask;
- \(\theta\): tham số encoder.

Mỗi vector \(h_t\) biểu diễn token tại vị trí \(t\) trong ngữ cảnh của các token khác mà encoder được phép attention tới. Với encoder hai chiều kiểu BERT, biểu diễn một vị trí có thể sử dụng cả ngữ cảnh bên trái và bên phải trong cùng input.

Điều này phù hợp với phân loại toàn văn bản và gán nhãn offline khi toàn bộ câu đã có sẵn. Nếu yêu cầu dự đoán streaming tại thời điểm \(t\) mà không được dùng token tương lai, encoder hai chiều không tự đáp ứng ràng buộc causal; cần mô hình hoặc quy trình khác.

### 2.2. Pretraining và fine-tuning

**Pretraining** học biểu diễn từ dữ liệu lớn, thường không cần nhãn tác vụ thủ công. Ví dụ BERT được huấn luyện với các mục tiêu ngôn ngữ như masked language modeling. **Fine-tuning** tiếp tục cập nhật mô hình trên dữ liệu có nhãn của tác vụ đích.

Với fine-tuning toàn phần:

\[
\theta^*,\phi^*
=\arg\min_{\theta,\phi}
\mathcal L\big(g_\phi(\operatorname{Encoder}_\theta(X)),y\big),
\]

trong đó \(\theta\) là encoder pretrained, \(\phi\) là task head và \(\mathcal L\) là loss của tác vụ.

Gradient được truyền qua head vào encoder, giúp biểu diễn thích nghi với nhãn cụ thể. Đây là lý do fine-tuning có thể tốt hơn việc chỉ trích xuất embedding cố định rồi huấn luyện một classifier riêng, nhất là khi dữ liệu đích đủ phù hợp và learning rate được kiểm soát.

### 2.3. Các chiến lược cập nhật tham số

| Chiến lược | Cách làm | Khi cân nhắc |
| --- | --- | --- |
| Full fine-tuning | Cập nhật toàn bộ encoder và head | Dữ liệu đủ, tài nguyên cho phép, cần thích nghi sâu |
| Frozen encoder | Đóng băng encoder, chỉ train head | Dataset nhỏ, baseline nhanh, giới hạn compute |
| Partial unfreezing | Chỉ mở một số tầng cuối | Cân bằng chi phí và khả năng thích nghi |
| Layer-wise learning rates | Tầng gần input dùng LR nhỏ hơn, head dùng LR lớn hơn | Muốn bảo toàn kiến thức pretrained nhưng học head nhanh |
| Parameter-efficient tuning | Thêm adapter/LoRA hoặc tham số nhỏ | Model lớn, nhiều tác vụ hoặc giới hạn bộ nhớ |

Không có chiến lược tối ưu cho mọi dataset. Frozen encoder có thể underfit domain mới; full fine-tuning với learning rate lớn có thể làm mất kiến thức pretrained hoặc overfit khi dữ liệu ít.

## 3. Hai dạng tác vụ: phân loại văn bản và gán nhãn token

### 3.1. Sequence classification

Mỗi câu hoặc tài liệu có một nhãn:

\[
(X,y),\qquad y\in\{0,\ldots,C-1\}.
\]

Ví dụ:
- phân loại chủ đề tin tức;
- phân loại cảm xúc tích cực/tiêu cực/trung tính;
- xác định yêu cầu hỗ trợ thuộc nhóm nào;
- phân loại ý định của một câu hỏi.

Encoder tạo hidden states, sau đó một pooling operation tạo vector đại diện chuỗi \(z\). Task head ánh xạ \(z\) thành logits:

\[
z=\operatorname{Pool}(H,M),\qquad
s=Wz+b,\qquad s\in\mathbb R^C.
\]

Với phân loại single-label, dùng softmax ở bước diễn giải xác suất và CrossEntropyLoss trên logits thô.

### 3.2. Multi-label classification

Một tài liệu có thể mang nhiều nhãn đồng thời. Ví dụ ticket có thể thuộc cả “thanh toán” và “lỗi tài khoản”.

Target là vector nhị phân:

\[
y\in\{0,1\}^C.
\]

Head tạo \(C\) logits độc lập; mỗi lớp được diễn giải bằng sigmoid. Loss thường dùng Binary Cross Entropy with Logits:

\[
\mathcal L_{\mathrm{BCE}}
=-\sum_{c=1}^{C}
\left[y_c\log\sigma(s_c)
+(1-y_c)\log(1-\sigma(s_c))\right].
\]

Không dùng softmax nếu các nhãn có thể cùng đúng, vì softmax ép tổng xác suất bằng 1 và coi lớp là loại trừ lẫn nhau.

### 3.3. Token classification

Mỗi token nhận một nhãn:

\[
(X,(y_1,y_2,\ldots,y_T)).
\]

Ví dụ NER:

~~~text
Câu:      "Nguyễn An làm việc tại Hà Nội"
Token:    Nguyễn | An | làm | việc | tại | Hà | Nội
Nhãn:     B-PER  | I-PER| O  | O   | O  | B-LOC| I-LOC
~~~

Encoder tạo hidden state \(h_t\) cho mỗi token. Token head áp dụng cùng một phép chiếu tại từng vị trí:

\[
s_t=Wh_t+b,\qquad s_t\in\mathbb R^C.
\]

Loss chỉ tính trên những vị trí hợp lệ. Special tokens, padding và các subword được quy định bỏ qua phải mang nhãn ignore index, thường là -100 trong ví dụ PyTorch/Hugging Face.

### 3.4. So sánh đầu ra

| Đặc điểm | Sequence classification | Token classification |
| --- | --- | --- |
| Đơn vị dự đoán | Câu/tài liệu | Token hoặc subword |
| Hidden states dùng | Một vector pooled | Từng vector theo vị trí |
| Logits | [B, C] | [B, T, C] |
| Labels | [B] hoặc [B, C] | [B, T] |
| Loss | Cross entropy hoặc BCE | Cross entropy có ignore index |
| Metric | Accuracy, macro-F1, AUROC | Token F1 hoặc entity/span F1 |
| Vấn đề căn chỉnh | Nhãn gắn với văn bản | Nhãn từ gốc phải ánh xạ sang subword |

## 4. Chuẩn bị dữ liệu và chia tập

### 4.1. Xác định đơn vị dữ liệu

Trước khi tokenize, xác định mỗi hàng dữ liệu là gì:
- một câu;
- một đoạn;
- một tài liệu;
- một ticket hội thoại;
- một câu chứa nhiều thực thể;
- một chuỗi văn bản từ cùng người dùng hoặc nguồn.

Đơn vị split phải khớp mục tiêu tổng quát hóa. Nếu nhiều câu từ cùng một tài liệu hoặc cùng người dùng xuất hiện ở train và test, mô hình có thể ghi nhớ nguồn thay vì học đặc trưng có thể khái quát.

### 4.2. Train, validation và test

Một quy trình phổ biến:

1. Tạo split trước khi fit các bước học từ dữ liệu.
2. Dùng train để cập nhật tham số.
3. Dùng validation để chọn checkpoint, learning rate, threshold và hyperparameters.
4. Chỉ dùng test sau khi đã chốt cấu hình.

Với dữ liệu có thời gian, cân nhắc temporal split. Với dữ liệu có nhóm như bệnh nhân, khách hàng, thiết bị hoặc tài liệu nguồn, cân nhắc group split. Nếu các bản sao hoặc đoạn gần trùng nằm ở nhiều split, metric test có thể quá lạc quan.

### 4.3. Phân tầng nhãn

Với classification, stratified split giúp giữ tỷ lệ lớp gần tương tự giữa các tập nếu giả định dữ liệu độc lập phù hợp. Với multi-label, cần chiến lược iterative stratification hoặc kiểm tra phân bố từng nhãn; split ngẫu nhiên đơn giản có thể làm một nhãn hiếm biến mất khỏi validation/test.

Với token classification, kiểm tra số lượng thực thể và loại thực thể ở mỗi split, không chỉ số câu. Một nhãn hiếm có thể xuất hiện rất ít dù số lượng văn bản lớn.

### 4.4. Làm sạch và kiểm tra nhãn

Cần xác minh:
- label mapping nhất quán;
- nhãn không nằm ngoài danh sách cho phép;
- không nhầm class ID giữa các file;
- văn bản rỗng hoặc quá dài được xử lý có chủ đích;
- bản ghi trùng được phát hiện;
- nhãn BIO hợp lệ, ví dụ I-PER không xuất hiện vô cớ sau O nếu quy tắc dataset không cho phép;
- train/validation/test dùng cùng định nghĩa nhãn.

Nếu nhãn sai, fine-tuning có thể hội tụ tốt về mặt loss nhưng học quy tắc sai. Nên kiểm tra thủ công mẫu đại diện và các trường hợp biên.

## 5. Tokenizer, special tokens và attention mask

### 5.1. Tokenize theo đúng checkpoint

Tokenizer phải đi cùng encoder pretrained. Dùng tokenizer khác có thể tạo token IDs và special-token layout khác, khiến embedding lookup sai ý nghĩa.

Ví dụ pipeline:

~~~python
from transformers import AutoTokenizer

checkpoint = "bert-base-multilingual-cased"
tokenizer = AutoTokenizer.from_pretrained(checkpoint)

encoded = tokenizer(
    ["Tôi thích học máy.", "Mô hình ngôn ngữ."],
    truncation=True,
    max_length=128,
    padding=True,
    return_tensors="pt",
)

print(encoded["input_ids"].shape)
print(encoded["attention_mask"].shape)
~~~

Tên checkpoint chỉ là ví dụ. Khi triển khai thật, cần chọn checkpoint có hỗ trợ ngôn ngữ và miền dữ liệu phù hợp, đồng thời lưu chính xác model/tokenizer revision.

### 5.2. Special tokens

Encoder thường thêm các token như:
- CLS: vị trí đặc biệt thường dùng làm sequence representation;
- SEP: dấu phân cách/kết thúc sequence tùy kiến trúc;
- PAD: padding để tạo batch;
- UNK: token thay thế khi không biểu diễn được đơn vị đầu vào theo tokenizer.

Cách sử dụng và tên token phụ thuộc model. Không nên tự thêm special tokens sau khi pretrained nếu chưa resize embedding và xử lý huấn luyện tương ứng.

### 5.3. Attention mask

Attention mask thường có:
- 1 tại vị trí token thật;
- 0 tại vị trí padding.

Mask giúp encoder bỏ qua padding trong attention. Tuy nhiên, attention mask không tự loại padding khỏi loss của token classification; labels ở padding vẫn cần ignore index.

### 5.4. Truncation và sliding windows

Nếu văn bản dài hơn max sequence length:
- truncate phần cuối;
- truncate phần đầu;
- chia thành các cửa sổ chồng lắp;
- hoặc dùng encoder hỗ trợ context dài hơn.

Không có lựa chọn đúng cho mọi tác vụ. Với classification, nhãn có thể phụ thuộc đoạn ở cuối tài liệu; truncate phần cuối sẽ mất tín hiệu. Với NER, cắt giữa thực thể có thể làm nhãn không còn nhất quán.

Nếu dùng sliding windows cho NER, cần quy tắc hợp nhất dự đoán ở vùng overlap và tránh tính cùng một token nhiều lần trong metric. Với classification tài liệu, cần cách gộp logits hoặc embedding giữa các chunk được xác định trước.

## 6. Fine-tuning cho sequence classification

### 6.1. Chọn sequence representation

Các cách phổ biến:

**CLS pooling:** lấy hidden state tại vị trí CLS:

\[
z=H[:,0,:].
\]

Đây là cách thường dùng với BERT-like models được huấn luyện cho classification thông qua CLS. Tuy nhiên, hiệu quả phụ thuộc pretraining objective và checkpoint.

**Pooler output:** một số model cung cấp pooled output qua dense+tanh trên CLS. Không phải mọi encoder đều có pooler; không nên giả định thuộc tính này luôn tồn tại.

**Masked mean pooling:** trung bình hidden states của token thật:

\[
z_b=
\frac{\sum_{t=1}^{T}M_{bt}h_{bt}}
{\max(1,\sum_{t=1}^{T}M_{bt})}.
\]

Cần cân nhắc có loại special tokens khỏi phép trung bình hay không. Mask phải đúng; nếu không, padding làm lệch vector.

**Max pooling:** lấy giá trị lớn nhất theo từng chiều trên các token hợp lệ. Cách này có thể nhấn mạnh đặc trưng nổi bật nhưng dễ nhạy với outlier.

### 6.2. Classification head

Một head đơn giản:

\[
s=W_2\operatorname{Dropout}
(\operatorname{GELU}(W_1z+b_1))+b_2.
\]

Với dataset nhỏ, Linear head có thể đủ; MLP sâu hơn không tự động tốt hơn. Dropout có thể giảm overfitting nhưng cần tune theo dữ liệu.

### 6.3. Ví dụ model dùng AutoModel

~~~python
import torch
from torch import nn
from transformers import AutoModel


class EncoderClassifier(nn.Module):
    def __init__(
        self,
        checkpoint,
        num_labels,
        dropout=0.1,
        pooling="cls",
    ):
        super().__init__()
        self.encoder = AutoModel.from_pretrained(checkpoint)
        self.pooling = pooling
        hidden_size = self.encoder.config.hidden_size
        self.dropout = nn.Dropout(dropout)
        self.classifier = nn.Linear(hidden_size, num_labels)

    def forward(self, input_ids, attention_mask, token_type_ids=None):
        kwargs = {
            "input_ids": input_ids,
            "attention_mask": attention_mask,
        }
        if token_type_ids is not None:
            kwargs["token_type_ids"] = token_type_ids

        outputs = self.encoder(**kwargs)
        hidden = outputs.last_hidden_state

        if self.pooling == "cls":
            pooled = hidden[:, 0]
        elif self.pooling == "mean":
            mask = attention_mask.unsqueeze(-1).to(hidden.dtype)
            pooled = (hidden * mask).sum(dim=1)
            pooled = pooled / mask.sum(dim=1).clamp(min=1)
        else:
            raise ValueError("pooling must be 'cls' or 'mean'")

        logits = self.classifier(self.dropout(pooled))
        return logits
~~~

Ví dụ mean pooling ở đây tính cả special tokens có attention_mask=1. Nếu muốn loại CLS/SEP, cần tạo pooling mask riêng từ tokenizer output. Với một số kiến trúc, input không nhận token_type_ids; code chỉ truyền khi caller cung cấp.

### 6.4. Single-label và multi-label loss

Single-label classification:

~~~python
logits = model(input_ids, attention_mask)
loss = nn.CrossEntropyLoss()(logits, labels.long())
~~~

Labels có shape [B], mỗi phần tử là class index. Không áp dụng softmax trước CrossEntropyLoss vì hàm loss nhận logits thô.

Multi-label classification:

~~~python
logits = model(input_ids, attention_mask)
loss = nn.BCEWithLogitsLoss()(logits, labels.float())
~~~

Labels có shape [B, C] và giá trị 0/1. Khi inference, dùng sigmoid và threshold theo từng nhãn; threshold có thể được chọn trên validation.

## 7. Fine-tuning cho token classification

### 7.1. Token head

Với hidden states \(H\), token head áp dụng linear layer trên từng vị trí:

\[
S=HW^\top+b,\qquad
S\in\mathbb R^{B\times T\times C}.
\]

Code:

~~~python
class EncoderTokenClassifier(nn.Module):
    def __init__(self, checkpoint, num_labels, dropout=0.1):
        super().__init__()
        self.encoder = AutoModel.from_pretrained(checkpoint)
        hidden_size = self.encoder.config.hidden_size
        self.dropout = nn.Dropout(dropout)
        self.classifier = nn.Linear(hidden_size, num_labels)

    def forward(self, input_ids, attention_mask, token_type_ids=None):
        kwargs = {
            "input_ids": input_ids,
            "attention_mask": attention_mask,
        }
        if token_type_ids is not None:
            kwargs["token_type_ids"] = token_type_ids

        hidden = self.encoder(**kwargs).last_hidden_state
        return self.classifier(self.dropout(hidden))
~~~

Output shape là [B, T, C]. Token ở vị trí padding vẫn có logits, nhưng không được tính loss/metric.

### 7.2. Vì sao cần căn chỉnh nhãn subword?

Dataset NER thường gán nhãn theo từ, trong khi tokenizer có thể chia một từ thành nhiều subword. Ví dụ:

~~~text
Từ gốc:      "unbelievable"
Subword:     ["un", "##believ", "##able"]
Nhãn từ:     B-ADJ
~~~

Nếu không có quy tắc căn chỉnh, nhãn token có thể lệch vị trí. Có hai lựa chọn phổ biến:

1. **Chỉ gán nhãn cho subword đầu:** subword đầu nhận nhãn từ gốc; các subword tiếp theo nhận -100 để bỏ qua trong loss.
2. **Lan truyền nhãn:** gán nhãn cho mọi subword. Với BIO, subword đầu có thể nhận B-PER và các subword tiếp theo nhận I-PER cho cùng thực thể.

Cả hai cách đều có thể dùng, nhưng phải thống nhất với loss, decoder và metric. Chỉ gán nhãn đầu tiên giúp mỗi từ đóng góp một lần vào loss; lan truyền nhãn giúp mô hình học trên mọi mảnh nhưng từ bị chia nhiều mảnh có thể có trọng số lớn hơn nếu không điều chỉnh.

### 7.3. Căn chỉnh bằng word_ids

Một số fast tokenizer của Hugging Face cung cấp word_ids để ánh xạ mỗi subword về chỉ số từ gốc. Giá trị None thường ứng với special tokens. Hàm minh họa:

~~~python
def align_word_labels(
    word_ids, word_labels, label2id, label_all_subwords=False
):
    aligned = []
    previous_word_id = None

    for word_id in word_ids:
        if word_id is None:
            aligned.append(-100)
        elif word_id != previous_word_id:
            aligned.append(label2id[word_labels[word_id]])
        elif label_all_subwords:
            label = word_labels[word_id]
            # Với nhãn BIO, B-XXX ở mảnh tiếp theo thường chuyển thành I-XXX.
            if label.startswith("B-"):
                label = "I-" + label[2:]
            aligned.append(label2id[label])
        else:
            aligned.append(-100)

        previous_word_id = word_id

    return aligned
~~~

Trong đoạn code, label2id là mapping từ tên nhãn sang ID, được tạo từ train labels. Hàm minh họa dùng quy tắc BIO cho trường hợp lan truyền; nếu dùng scheme khác như BIOES/BILOU, phải định nghĩa chuyển nhãn tương ứng. Khi tokenizer tách một từ, word_ids giữ cùng word index cho các mảnh của từ đó.

### 7.4. Tạo encoding và labels cho một câu

Ví dụ giả định dataset lưu danh sách từ và nhãn theo từ:

~~~python
words = ["Nguyễn", "An", "làm", "việc", "tại", "Hà", "Nội"]
word_labels = [
    "B-PER", "I-PER", "O", "O", "O", "B-LOC", "I-LOC"
]
label2id = {label: index for index, label in enumerate(
    ["O", "B-PER", "I-PER", "B-LOC", "I-LOC"]
)}

encoding = tokenizer(
    words,
    is_split_into_words=True,
    truncation=True,
    max_length=128,
)

word_ids = encoding.word_ids()
aligned_labels = align_word_labels(
    word_ids,
    word_labels,
    label2id,
    label_all_subwords=False,
)
~~~

Với batch, cần gọi word_ids(batch_index=i) cho từng mẫu và align labels riêng. Truncation có thể cắt mất một phần từ/thực thể; cần kiểm tra xem nhãn bị cắt có được bỏ qua hợp lý không. Không nên âm thầm ghép phần còn lại thành một thực thể hoàn chỉnh.

### 7.5. Loss token classification

Với logits [B,T,C] và labels [B,T]:

~~~python
loss_fn = nn.CrossEntropyLoss(ignore_index=-100)

loss = loss_fn(
    logits.reshape(-1, logits.size(-1)),
    labels.reshape(-1),
)
~~~

Special tokens, padding và các subword bị bỏ qua có label -100. Attention mask và ignore_index phục vụ hai mục đích khác nhau: attention mask kiểm soát encoder attention; ignore_index kiểm soát vị trí tham gia loss.

## 8. Data collator và dynamic padding

Padding mọi mẫu tới một max length cố định có thể lãng phí compute. Dynamic padding pad tới độ dài dài nhất trong batch.

Với sequence classification:

~~~python
from transformers import DataCollatorWithPadding

classification_collator = DataCollatorWithPadding(
    tokenizer=tokenizer,
    padding=True,
    return_tensors="pt",
)
~~~

Với token classification, collator phải pad labels bằng -100, đồng thời pad input IDs theo PAD token và attention mask bằng 0. Có thể dùng DataCollatorForTokenClassification của Transformers:

~~~python
from transformers import DataCollatorForTokenClassification

token_collator = DataCollatorForTokenClassification(
    tokenizer=tokenizer,
    padding=True,
    label_pad_token_id=-100,
    return_tensors="pt",
)
~~~

Dynamic padding giảm số token pad trung bình, nhưng batch có một chuỗi rất dài vẫn làm mọi mẫu trong batch pad theo chuỗi đó. Length bucketing có thể cải thiện hiệu suất hơn nữa.

## 9. Huấn luyện bằng AdamW

### 9.1. AdamW và learning rate

AdamW tách weight decay khỏi bước cập nhật moment của Adam. Đây là optimizer thường dùng cho fine-tuning Transformer.

Một điểm khởi đầu thường gặp là learning rate nhỏ, ví dụ khoảng \(1\times10^{-5}\) đến \(5\times10^{-5}\) cho full fine-tuning encoder, nhưng đây không phải quy tắc cứng. Learning rate phụ thuộc checkpoint, batch size, số epoch, dữ liệu và task head.

Có thể dùng learning rate khác nhau:
- encoder: nhỏ;
- task head: lớn hơn;
- embedding hoặc tầng đầu: có thể nhỏ hơn tầng cuối nếu dùng layer-wise decay.

### 9.2. Warmup và scheduler

Trong giai đoạn warmup, learning rate tăng dần từ giá trị thấp đến learning rate đích, sau đó giảm theo linear/cosine schedule hoặc chính sách khác. Warmup có thể giúp ổn định cập nhật ban đầu khi task head còn mới.

Số warmup steps thường đặt theo tỷ lệ nhỏ của tổng training steps, nhưng phải tune theo quy mô dataset và số bước thực tế. Nếu dataset rất nhỏ, warmup quá dài có thể khiến phần lớn training diễn ra ở learning rate thấp.

### 9.3. Gradient clipping

Gradient clipping giới hạn norm gradient trước optimizer step:

~~~python
loss.backward()
torch.nn.utils.clip_grad_norm_(model.parameters(), max_norm=1.0)
optimizer.step()
~~~

Clipping giúp hạn chế cập nhật quá lớn, nhưng không thay thế kiểm tra dữ liệu, loss, learning rate và precision. Nếu loss đã NaN, cần tìm nguyên nhân gốc.

### 9.4. Freeze và unfreeze

Khi dữ liệu rất ít, có thể bắt đầu bằng frozen encoder để train head. Sau đó mở một số tầng cuối hoặc full model với learning rate nhỏ hơn. Cần đặt requires_grad và optimizer đúng cách; nếu unfreeze sau khi tạo optimizer, phải bảo đảm optimizer có các tham số mới được mở.

Ví dụ đóng băng encoder:

~~~python
for parameter in model.encoder.parameters():
    parameter.requires_grad = False
~~~

Mở lại toàn bộ:

~~~python
for parameter in model.encoder.parameters():
    parameter.requires_grad = True
~~~

Khi freeze, dropout của encoder vẫn phụ thuộc model.train(); nếu muốn feature extraction ổn định, cần hiểu các module train/eval mode. Không phải cứ freeze weights là toàn bộ hành vi encoder cố định nếu có dropout hoặc running statistics ở module khác.

## 10. Vòng huấn luyện tối thiểu cho sequence classification

Ví dụ này dùng DataLoader đã trả về input_ids, attention_mask và labels. Collator chịu trách nhiệm padding batch.

~~~python
import torch
from torch.utils.data import DataLoader
from torch.optim import AdamW


def train_one_epoch(model, loader, optimizer, device):
    model.train()
    total_loss = 0.0
    total_examples = 0

    for batch in loader:
        input_ids = batch["input_ids"].to(device)
        attention_mask = batch["attention_mask"].to(device)
        labels = batch["labels"].to(device)

        optimizer.zero_grad(set_to_none=True)
        logits = model(input_ids, attention_mask)
        loss = torch.nn.functional.cross_entropy(logits, labels)

        loss.backward()
        torch.nn.utils.clip_grad_norm_(
            model.parameters(), max_norm=1.0
        )
        optimizer.step()

        batch_size = labels.size(0)
        total_loss += loss.detach().item() * batch_size
        total_examples += batch_size

    return total_loss / max(1, total_examples)


device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
model = model.to(device)
optimizer = AdamW(model.parameters(), lr=2e-5)

# train_loader được tạo từ dataset và DataCollatorWithPadding.
# epoch_loss = train_one_epoch(model, train_loader, optimizer, device)
~~~

Hàm này là vòng lặp tối thiểu để minh họa. Trong pipeline thực tế, cần scheduler theo số optimizer steps, validation sau mỗi epoch, checkpoint theo metric chính, seed, logging và early stopping. Nếu dùng gradient accumulation, scheduler phải đếm optimizer steps chứ không phải số micro-batches.

## 11. Vòng huấn luyện cho token classification

Cấu trúc tương tự, nhưng labels có shape [B,T] và loss bỏ qua -100:

~~~python
def train_token_epoch(model, loader, optimizer, device):
    model.train()
    total_loss = 0.0
    total_batches = 0

    for batch in loader:
        input_ids = batch["input_ids"].to(device)
        attention_mask = batch["attention_mask"].to(device)
        labels = batch["labels"].to(device)

        optimizer.zero_grad(set_to_none=True)
        logits = model(input_ids, attention_mask)

        loss = torch.nn.functional.cross_entropy(
            logits.reshape(-1, logits.size(-1)),
            labels.reshape(-1),
            ignore_index=-100,
        )

        loss.backward()
        torch.nn.utils.clip_grad_norm_(
            model.parameters(), max_norm=1.0
        )
        optimizer.step()

        total_loss += loss.detach().item()
        total_batches += 1

    return total_loss / max(1, total_batches)
~~~

Nếu mỗi batch có số token hợp lệ rất khác nhau, trung bình loss theo batch có thể không bằng trung bình theo token. Cần xác định cách reduction mong muốn. CrossEntropyLoss mặc định mean trên các phần tử không bị ignore; khi tổng hợp qua nhiều batch, có thể cân theo số token hợp lệ để báo loss toàn epoch chính xác.

## 12. Đánh giá classification

### 12.1. Accuracy

\[
\mathrm{Accuracy}=
\frac{\text{số dự đoán đúng}}
{\text{tổng số mẫu}}.
\]

Accuracy dễ hiểu khi các lớp tương đối cân bằng và chi phí sai tương tự nhau. Nếu lớp chiếm 95%, mô hình đoán toàn lớp đa số vẫn đạt 95% accuracy nhưng có thể vô dụng với lớp hiếm.

### 12.2. Precision, recall và F1

Với một lớp dương:

\[
Precision=\frac{TP}{TP+FP},
\qquad
Recall=\frac{TP}{TP+FN},
\]

\[
F1=2\frac{Precision\cdot Recall}{Precision+Recall}.
\]

- Precision cao: trong các dự đoán dương, tỷ lệ đúng cao.
- Recall cao: trong các trường hợp dương thật, mô hình tìm được nhiều trường hợp.
- F1 cân bằng precision và recall theo trung bình điều hòa.

Với multi-class, cần nêu cách average:
- macro: trung bình F1 của các lớp, mỗi lớp trọng số bằng nhau;
- weighted: trọng số theo support;
- micro: cộng TP/FP/FN trước rồi tính metric.

Macro-F1 hữu ích khi quan tâm lớp hiếm; weighted-F1 phản ánh phân bố dữ liệu nhiều hơn.

### 12.3. Confusion matrix và calibration

Confusion matrix cho biết mô hình nhầm lớp nào với lớp nào. Đây là công cụ quan trọng khi một số nhầm lẫn có chi phí cao hơn.

Calibration đo mức độ phù hợp giữa confidence và tần suất đúng. Một mô hình có accuracy tốt nhưng confidence quá cao có thể gây rủi ro khi downstream dùng threshold. Có thể xem reliability diagram, Expected Calibration Error hoặc Brier score tùy tác vụ.

### 12.4. Multi-label threshold

Với multi-label, mỗi lớp có sigmoid score. Threshold 0,5 là mặc định đơn giản, không nhất thiết tối ưu. Có thể chọn threshold theo từng lớp trên validation để cân bằng precision/recall, nhưng phải giữ test độc lập. Báo cáo cả micro/macro-F1 và per-label metrics khi nhãn mất cân bằng.

## 13. Đánh giá token classification và NER

### 13.1. Token-level metric

Token accuracy đo tỷ lệ vị trí token được dự đoán đúng. Tuy nhiên, với NER, phần lớn token thường là O; mô hình đoán O nhiều có thể có token accuracy cao nhưng phát hiện thực thể kém.

### 13.2. Entity-level/span-level F1

NER thường đánh giá span thực thể:
- đúng loại thực thể;
- đúng vị trí bắt đầu và kết thúc;
- đúng nhãn thực thể.

Ví dụ dự đoán đúng B-PER nhưng bỏ sót I-PER có thể không được tính là thực thể hoàn chỉnh đúng. Vì vậy entity-level precision/recall/F1 thường có ý nghĩa hơn token accuracy.

Cần thống nhất:
- scheme BIO/BIOES/BILOU;
- cách xử lý span sai định dạng;
- có bỏ qua special tokens/subword continuation không;
- metric strict hay relaxed;
- gộp dự đoán subword thành từ/span như thế nào.

### 13.3. Không tính padding và special tokens

Các vị trí label -100 phải bị loại khỏi token-level loss. Khi tính metric, cần dùng mask tương ứng, khôi phục chuỗi từ gốc và tính trên các nhãn hợp lệ. Không được coi padding là nhãn O vì điều đó làm tăng số true negatives và khiến metric lạc quan.

## 14. Mất cân bằng lớp và chiến lược loss

### 14.1. Class weights

Với single-label classification, có thể dùng trọng số lớp trong CrossEntropyLoss:

~~~python
class_weights = torch.tensor(
    [1.0, 2.5, 4.0],
    dtype=torch.float32,
    device=device,
)
criterion = nn.CrossEntropyLoss(weight=class_weights)
~~~

Trọng số lớn hơn cho lớp hiếm tăng đóng góp loss của lớp đó. Tuy nhiên, weight quá cao có thể làm precision giảm hoặc training bất ổn; cần chọn bằng validation.

### 14.2. Weighted sampling

WeightedRandomSampler có thể tăng tần suất xuất hiện của lớp hiếm trong minibatch. Cần tránh đồng thời oversampling mạnh và class weighting quá cao nếu không có lý do, vì cả hai đều làm thay đổi phân phối gradient.

### 14.3. Focal loss

Focal loss giảm trọng số tương đối của mẫu dễ và tập trung hơn vào mẫu khó:

\[
FL(p_t)=-\alpha_t(1-p_t)^\gamma\log(p_t).
\]

Focal loss có thể hữu ích khi nhiều mẫu dễ lấn át mẫu khó, nhưng không phải giải pháp mặc định cho mọi mất cân bằng. Cần tune \(\alpha,\gamma\) và kiểm tra calibration.

### 14.4. Label smoothing

Label smoothing phân phối một phần xác suất mục tiêu sang các lớp khác, giảm việc mô hình quá tự tin. Nó có thể giúp generalization trong một số trường hợp, nhưng có thể không phù hợp khi nhãn được xác định rất chắc hoặc cần confidence calibration cụ thể.

## 15. Regularization và ổn định fine-tuning

Các biện pháp thường dùng:
- dropout ở task head;
- weight decay qua AdamW;
- early stopping theo validation;
- gradient clipping;
- learning rate nhỏ và warmup;
- data augmentation phù hợp văn bản;
- nhiều seed và kiểm tra độ biến thiên.

Augmentation văn bản có thể gồm synonym replacement, back translation hoặc perturbation nhẹ, nhưng phải bảo toàn nhãn. Với NER, thay từ không kiểm soát có thể phá span và BIO labels. Không dùng augmentation chỉ vì nó tăng số mẫu; cần kiểm tra ngữ nghĩa và nhãn sau biến đổi.

## 16. Những lỗi thường gặp khi fine-tuning encoder

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Dùng tokenizer không khớp checkpoint | Token IDs sai ngữ nghĩa | Tải tokenizer cùng checkpoint/revision |
| Softmax trước CrossEntropyLoss | Sai cách dùng loss logits | Truyền logits thô |
| Dùng softmax cho multi-label | Ép các nhãn loại trừ nhau | Dùng BCEWithLogitsLoss |
| Không attention-mask padding | Padding tham gia attention | Truyền attention_mask đúng |
| Không ignore padding labels | Loss token classification sai | Dùng label_pad_token_id=-100 |
| Nhãn từ không căn chỉnh subword | Token labels lệch vị trí | Dùng word_ids/offset mapping |
| Chỉ dùng token accuracy cho NER | Lớp O chi phối metric | Đánh giá entity/span F1 |
| Learning rate quá lớn | Catastrophic forgetting hoặc loss dao động | Tune LR nhỏ, warmup và theo dõi validation |
| Chọn checkpoint theo test | Rò rỉ vào đánh giá cuối | Chọn trên validation |
| Split ngẫu nhiên câu cùng tài liệu | Leakage giữa các split | Group/time split theo nguồn |
| Truncate mà không kiểm tra nhãn | Mất thực thể hoặc tín hiệu cuối câu | Đo tỷ lệ truncate và xử lý chunk |
| Nhầm label ID giữa train và inference | Dự đoán sai tên lớp | Lưu label2id/id2label cùng model |
| Freeze encoder nhưng quên train/eval mode | Dropout vẫn thay đổi đầu ra | Quản lý mode rõ ràng |
| Không kiểm tra lớp hiếm | Metric tổng che lỗi | Báo per-class metrics và support |
| Không lưu tokenizer revision | Khó tái lập inference | Version model và tokenizer cùng nhau |

## 17. Quy trình thực nghiệm đề xuất

1. **Xác định tác vụ:** sequence classification, multi-label hay token classification.
2. **Định nghĩa nhãn:** label schema, class mapping, BIO scheme và quy tắc xử lý nhãn thiếu.
3. **Chia dữ liệu:** group/time/stratified split theo mục tiêu tổng quát hóa.
4. **Chọn checkpoint:** ngôn ngữ, domain, context length và license/phạm vi sử dụng.
5. **Tokenize:** thống nhất normalization, truncation, special tokens và padding.
6. **Xây task head:** pooled sequence head hoặc per-token head.
7. **Tạo baseline:** frozen encoder, TF-IDF/linear hoặc checkpoint pretrained chưa fine-tune nếu phù hợp.
8. **Fine-tune:** AdamW, learning rate nhỏ, warmup/scheduler và gradient clipping.
9. **Chọn checkpoint:** theo metric validation chính và guardrails.
10. **Phân tích lỗi:** confusion matrix, per-class, span errors, false positives/negatives và mẫu bị truncate.
11. **Thử ablation:** pooling, max length, LR, freeze strategy, class weights và augmentation.
12. **Đánh giá test:** chạy sau khi cấu hình đã khóa.
13. **Lưu artifact:** encoder, task head, tokenizer, label mapping, config và preprocessing.
14. **Benchmark serving:** latency, throughput, memory, batch size và độ dài văn bản thực tế.

### 17.1. Baseline và ablation

Một bảng thí nghiệm nên có:
- encoder frozen + linear head;
- full fine-tuning;
- partial unfreezing;
- CLS pooling so với masked mean pooling;
- max length ngắn/dài;
- learning rate và warmup khác nhau;
- class weights hoặc sampling;
- augmentation phù hợp.

Thay đổi từng nhóm yếu tố để hiểu nguyên nhân. Nếu cùng lúc thay checkpoint, tokenizer, split và loss, khó biết yếu tố nào tạo ra cải thiện.

### 17.2. Reproducibility

Ghi lại:
- model checkpoint và revision;
- tokenizer files và revision;
- dataset version, split IDs và label mapping;
- random seeds;
- optimizer, scheduler, batch size, gradient accumulation;
- max length, truncation, padding;
- số epoch, best checkpoint và validation metric;
- framework/library versions và hardware.

Một model weight file riêng không đủ để tái tạo dự đoán nếu thiếu tokenizer, label mapping và preprocessing.

## 18. Triển khai và suy luận

### 18.1. Sequence classification inference

Ở inference:
1. Nạp tokenizer đúng revision.
2. Tokenize văn bản theo preprocessing đã khóa.
3. Tạo input IDs và attention mask.
4. Chạy model ở eval mode trong inference_mode.
5. Chuyển logits thành softmax hoặc sigmoid theo tác vụ.
6. Ánh xạ ID về tên nhãn.
7. Áp dụng threshold đã chọn trên validation nếu là multi-label.

~~~python
model.eval()

with torch.inference_mode():
    batch = tokenizer(
        ["Nội dung cần phân loại."],
        truncation=True,
        max_length=128,
        padding=True,
        return_tensors="pt",
    ).to(device)

    logits = model(
        batch["input_ids"],
        batch["attention_mask"],
    )
    probabilities = torch.softmax(logits, dim=-1)
    predicted_ids = probabilities.argmax(dim=-1)
~~~

Đây là ví dụ single-label. Với multi-label, thay softmax bằng sigmoid và threshold theo từng nhãn.

### 18.2. Token classification inference

Token classification cần ánh xạ nhãn token/subword về span gốc. Nếu tokenizer cung cấp offset mapping, có thể dùng offsets để:
- bỏ special tokens;
- gộp subword thành từ/span;
- khôi phục vị trí ký tự;
- hiển thị thực thể trong văn bản gốc.

Nếu dùng tokenizer fast, offset mapping thường có sẵn trong encoding. Cần xử lý trường hợp normalization làm thay đổi độ dài ký tự; offsets phải theo đúng văn bản mà tokenizer nhận.

### 18.3. Theo dõi drift

Sau triển khai, theo dõi:
- phân phối độ dài văn bản;
- tỷ lệ truncate;
- tỷ lệ UNK hoặc token bất thường;
- phân phối confidence;
- tỷ lệ dự đoán từng lớp;
- latency p50/p95 và lỗi;
- chất lượng khi có nhãn thật đến muộn.

Data drift hoặc label drift có thể làm chất lượng giảm dù model weights không thay đổi. Cần quy trình đánh giá lại và versioning.

## 19. Bài tập và tự đối chiếu

### 19.1. Đề bài

1. Phân biệt pretraining và fine-tuning. Tham số nào được cập nhật trong full fine-tuning?
2. Một batch có 16 câu, 4 lớp. Shape logits của sequence classifier là gì?
3. Một tài liệu có thể đồng thời thuộc nhãn “tài chính” và “pháp lý”. Dùng CrossEntropyLoss hay BCEWithLogitsLoss? Vì sao?
4. Token classifier có batch size 8, sequence length 128 và 9 nhãn. Shape logits và labels là gì?
5. Vì sao attention mask không thay thế ignore_index trong token classification?
6. Một từ được tách thành 3 subword. Nêu hai cách căn chỉnh nhãn và tradeoff.
7. Trong NER, tại sao token accuracy cao chưa chắc entity F1 cao?
8. Dataset có 95% mẫu lớp A. Mô hình luôn dự đoán A đạt accuracy bao nhiêu? Vì sao macro-F1 cần xem thêm?
9. Vì sao không được chọn checkpoint tốt nhất dựa trên test metric?
10. Khi nào frozen encoder là baseline hữu ích? Khi nào full fine-tuning có thể phù hợp hơn?
11. Văn bản dài hơn max_length bị truncate. Cần kiểm tra những rủi ro gì cho classification và NER?
12. Vì sao phải lưu tokenizer và label mapping cùng model weights?

### 19.2. Tự đối chiếu

1. Pretraining học biểu diễn từ corpus lớn theo mục tiêu tự giám sát; fine-tuning điều chỉnh model theo nhãn tác vụ. Full fine-tuning cập nhật cả encoder và task head.
2. Logits có shape [16, 4].
3. Dùng BCEWithLogitsLoss vì hai nhãn có thể cùng đúng; CrossEntropyLoss giả định một lớp duy nhất trong mỗi mẫu.
4. Logits [8, 128, 9], labels [8, 128].
5. Attention mask ngăn padding được dùng trong attention của encoder; ignore_index ngăn label padding đóng góp vào loss. Hai cơ chế tác động ở hai giai đoạn khác nhau.
6. Chỉ gán nhãn cho subword đầu và bỏ qua các mảnh sau bằng -100; hoặc lan truyền nhãn, chuyển B- sang I- cho các mảnh tiếp theo theo BIO. Cách thứ hai dùng mọi subword nhưng từ dài bị chia nhiều mảnh có thể đóng góp nhiều loss hơn.
7. Token O thường chiếm đa số; mô hình có thể đoán O tốt nhưng bỏ sót hoặc cắt sai span thực thể. Entity F1 kiểm tra đúng loại và ranh giới span.
8. Accuracy 95%. Nhưng recall các lớp ngoài A bằng 0 và macro-F1 rất thấp; cần per-class metrics và confusion matrix.
9. Test phải ước lượng khả năng tổng quát hóa cuối. Chọn checkpoint bằng test biến test thành một phần của tuning, gây optimistic bias.
10. Frozen encoder hữu ích khi dataset nhỏ, cần baseline nhanh hoặc compute hạn chế. Full fine-tuning phù hợp khi domain/task cần thích nghi và có dữ liệu/tài nguyên đủ, với LR được kiểm soát.
11. Classification có thể mất phần chứa tín hiệu quyết định; NER có thể cắt giữa thực thể hoặc bỏ nhãn. Đo tỷ lệ truncate, phân bố vị trí tín hiệu và cân nhắc chunking/overlap.
12. Tokenizer quyết định token IDs; label mapping quyết định ý nghĩa class ID. Thiếu hoặc lệch một trong hai có thể khiến cùng model weights tạo dự đoán sai khi inference.

## 20. Checklist fine-tuning encoder

- [ ] Đã xác định rõ sequence classification, multi-label hay token classification.
- [ ] Đã khóa label schema, label2id/id2label và quy tắc BIO nếu có.
- [ ] Đã split theo thời gian/nhóm phù hợp và kiểm tra duplicate/leakage.
- [ ] Đã chọn checkpoint và tokenizer đúng cặp, lưu revision.
- [ ] Đã xác định Unicode normalization, max length và truncation policy.
- [ ] Đã tạo attention mask và dynamic padding đúng.
- [ ] Sequence classification dùng pooling/head phù hợp với single-label hoặc multi-label.
- [ ] Token classification đã căn chỉnh word labels với subword và bỏ qua special/pad positions.
- [ ] Đã dùng đúng loss: CrossEntropy cho single-label/token labels, BCEWithLogits cho multi-label.
- [ ] Đã chọn optimizer, learning rate, warmup, scheduler và gradient clipping hợp lý.
- [ ] Đã theo dõi validation, per-class metrics và entity-level metrics khi cần.
- [ ] Đã phân tích confusion matrix, lỗi span, truncation và class imbalance.
- [ ] Đã chọn checkpoint trên validation và giữ test độc lập.
- [ ] Đã lưu model, tokenizer, label mapping, preprocessing và config cùng nhau.
- [ ] Đã benchmark latency, throughput, memory và kiểm tra drift sau triển khai.

**Kết luận:** Fine-tuning encoder tận dụng biểu diễn ngữ cảnh pretrained để giải quyết tác vụ có nhãn. Phân loại văn bản cần một biểu diễn cấp chuỗi và classification head; gán nhãn văn bản cần hidden state ở từng vị trí cùng quy tắc căn chỉnh subword chính xác. Chất lượng không chỉ phụ thuộc encoder mà còn phụ thuộc split, tokenizer, pooling, loss, learning rate và metric. Một quy trình tốt phải bảo đảm dữ liệu và nhãn đúng, chọn checkpoint bằng validation, đánh giá test độc lập và lưu đầy đủ artifact để inference tái lập.
