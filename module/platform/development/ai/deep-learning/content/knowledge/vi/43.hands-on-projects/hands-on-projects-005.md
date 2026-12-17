# Phân loại văn bản và so sánh embedding tĩnh với contextual embedding

## 1. Mục tiêu dự án

Trong dự án này, người học xây dựng một hệ thống phân loại văn bản nhiều lớp và thực nghiệm hai cách biểu diễn từ/câu phổ biến:

- **Static embedding:** mỗi token có một vector cố định, không phụ thuộc câu hoặc ngữ cảnh đang chứa token đó. Ví dụ: GloVe, Word2Vec và FastText.
- **Contextual embedding:** biểu diễn token thay đổi theo các token xung quanh. Ví dụ: BERT, DistilBERT và các Transformer encoder.

Mục tiêu không chỉ là tìm mô hình có accuracy cao hơn. Người học cần xác định contextual representation cải thiện loại lỗi nào, static embedding có lợi thế về chi phí nào, và việc fine-tune encoder ảnh hưởng ra sao đến chất lượng, thời gian huấn luyện và suy luận.

Một từ như “bank” trong hai câu nói về bờ sông và ngân hàng có thể có cùng vector trong embedding tĩnh, nhưng contextual encoder có thể tạo hai biểu diễn khác nhau nhờ ngữ cảnh. Tuy nhiên, contextual model thường có nhiều tham số và chi phí inference cao hơn. Kết quả thực tế còn phụ thuộc dữ liệu, domain, độ dài văn bản, chất lượng pretrained model và cách thiết kế thí nghiệm.

Trong chương **Dự án thực hành** của module **AI_DEEP_LEARNING**, bài học này xây dựng project phân loại văn bản và so sánh embedding tĩnh với contextual embedding. Module nghiên cứu thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; đồng thời so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu thông qua kết quả thực nghiệm.

> **Câu hỏi nghiên cứu:** Với cùng dữ liệu và protocol đánh giá, static embedding và contextual embedding khác nhau thế nào về chất lượng phân loại, khả năng xử lý từ hiếm/ngữ cảnh, chi phí huấn luyện, latency và kích thước mô hình?

### 1.1. Kết quả cần bàn giao

Sau khi hoàn thành, người học cần có:

1. Dataset snapshot và mô tả nhãn/splits.
2. Baseline đơn giản để kiểm tra pipeline.
3. Static embedding classifier.
4. Contextual embedding classifier.
5. Bảng kết quả frozen và fine-tuned.
6. Phân tích lỗi, OOV/sequence length và ví dụ theo ngữ cảnh.
7. Đo chi phí huấn luyện, inference latency và model size.
8. Báo cáo kết luận có giới hạn và hướng cải thiện.

## 2. Bài toán và dữ liệu

### 2.1. Bài toán mặc định: AG News

Đường chạy minh họa dùng AG News, một tập dữ liệu phân loại tin tức tiếng Anh thành bốn nhóm: World, Sports, Business và Sci/Tech. Mỗi mẫu có trường văn bản và nhãn lớp. Dữ liệu phù hợp để minh họa pipeline text classification và so sánh biểu diễn; nó không đại diện cho mọi domain hoặc mọi ngôn ngữ.

Có thể tải dataset bằng thư viện Hugging Face Datasets:

```python
from datasets import load_dataset

dataset = load_dataset("ag_news")
print(dataset)
print(dataset["train"][0])
```

Kiểm tra tên split, số lượng mẫu, kiểu dữ liệu, label names và license/terms của nguồn dữ liệu trước khi sử dụng. Không coi đoạn code tải dataset là bằng chứng đã chạy thành công trong môi trường hiện tại.

### 2.2. Chọn dataset theo mục tiêu

Nếu project dùng dữ liệu khác, dataset cần có:

- Text input và nhãn phân loại được định nghĩa rõ.
- Đủ mẫu cho train/validation/test.
- Nguồn gốc và điều kiện sử dụng phù hợp.
- Label distribution có thể kiểm tra.
- Không có leakage do cùng document, user, source hoặc near-duplicate xuất hiện ở nhiều split.
- Domain đủ gần với intended use.

Với dữ liệu nội bộ, cần kiểm tra quyền truy cập, privacy, consent, retention và quy tắc không đưa dữ liệu nhạy cảm vào log hoặc notebook chia sẻ.

### 2.3. Tách train, validation và test

Nếu dataset có official test split, giữ nguyên test split và chỉ dùng một phần training data để tạo validation. Không tune hyperparameters hoặc chọn checkpoint dựa trên test metrics.

```python
from datasets import DatasetDict

train_valid = dataset["train"].train_test_split(
    test_size=0.1,
    seed=42,
    stratify_by_column="label",
)

splits = DatasetDict({
    "train": train_valid["train"],
    "validation": train_valid["test"],
    "test": dataset["test"],
})

for split_name, split in splits.items():
    print(split_name, len(split))
```

Đây là random stratified split trong training portion. Nếu mục tiêu triển khai dự đoán tài liệu tương lai, hoặc dữ liệu có nhiều tài liệu từ cùng publisher/user, cần thêm temporal/group split để kiểm tra generalization đúng với deployment. Với dữ liệu có duplicate hoặc syndicated articles, hãy deduplicate/group trước khi chia.

### 2.4. Khám phá dữ liệu

Trước huấn luyện, kiểm tra:

- Số mẫu và tỷ lệ từng lớp trong mỗi split.
- Độ dài văn bản theo token/word: median, p90, p95 và max.
- Văn bản rỗng, ký tự lỗi, ngôn ngữ ngoài dự kiến và duplicate.
- Tỷ lệ từ hiếm/OOV đối với static vocabulary.
- Các ví dụ dễ nhầm giữa lớp, ví dụ Business và Sci/Tech.
- Mức độ trùng lặp giữa train/validation/test.

Không xóa dữ liệu khó chỉ để tăng metric. Nếu loại bỏ mẫu lỗi, ghi tiêu chí và số lượng đã loại.

## 3. Câu hỏi nghiên cứu và giả thuyết

### 3.1. Câu hỏi chính

1. Contextual embedding có tăng macro-F1 so với static embedding trên cùng test set không?
2. Lợi ích có tập trung ở văn bản dài, từ đa nghĩa, từ hiếm hoặc các cặp lớp dễ nhầm không?
3. Frozen contextual encoder có tốt hơn static embedding đã pretrained không?
4. Fine-tuning contextual encoder cải thiện bao nhiêu so với frozen contextual representation?
5. Cho phép cập nhật static embedding trong quá trình supervised training có thu hẹp khoảng cách không?
6. Mức cải thiện có xứng đáng với latency, memory và model size tăng thêm không?

### 3.2. Giả thuyết có thể kiểm chứng

- H1: Contextual representation có lợi khi ý nghĩa token phụ thuộc mạnh vào ngữ cảnh.
- H2: Fine-tuning contextual encoder có thể tăng task performance khi training data đủ và learning rate phù hợp.
- H3: Static embedding có thể là lựa chọn hiệu quả khi tài nguyên hạn chế, domain gần với corpus pretrained và câu tương đối ngắn.
- H4: OOV rate và domain mismatch có thể làm static embedding suy giảm.
- H5: Contextual model có chi phí inference cao hơn, nhưng batch size, sequence length, quantization và hardware có thể thay đổi trade-off.

Các giả thuyết không phải kết quả đã biết. Chỉ kết luận sau khi có số liệu, uncertainty và error analysis.

## 4. Static và contextual embedding

### 4.1. Static embedding

Static embedding ánh xạ token vào vector:

\[
E: V\rightarrow\mathbb{R}^{d},
\]

trong đó V là vocabulary và d là embedding dimension. Cùng một token có cùng vector ở mọi vị trí/ngữ cảnh.

**Ưu điểm:**

- Nhẹ, dễ cache và có thể dùng CPU hiệu quả.
- Có thể khởi tạo embedding layer từ pretrained vectors.
- Không cần chạy Transformer encoder cho mỗi request.
- Dễ kết hợp với CNN, RNN, pooling hoặc classifier đơn giản.

**Giới hạn:**

- Không biểu diễn trực tiếp nghĩa phụ thuộc ngữ cảnh của token đa nghĩa.
- Từ ngoài vocabulary có thể thành UNK hoặc vector khởi tạo yếu.
- Embedding pretrained có thể lệch domain/language.
- Mean pooling có thể làm mất thứ tự và quan hệ cú pháp.

FastText dùng thông tin subword/character n-grams khi tạo vector từ, giúp xử lý một phần từ chưa thấy; tuy vậy, vector vẫn là static theo token/string và không trở thành contextual representation.

### 4.2. Contextual embedding

Contextual encoder tạo biểu diễn token dựa trên cả chuỗi:

\[
h_1,\ldots,h_T
=\mathrm{Encoder}_\theta(x_1,\ldots,x_T).
\]

Biểu diễn của cùng một token có thể khác giữa hai câu. Với classification, có thể dùng hidden state của special token đầu chuỗi, mean pooling trên token hợp lệ, hoặc một classification head được huấn luyện cùng encoder.

**Ưu điểm:**

- Nắm bắt quan hệ giữa token và ngữ cảnh.
- Tận dụng kiến thức ngôn ngữ từ pretraining quy mô lớn.
- Có thể fine-tune để thích nghi với task/domain.
- Thường xử lý tốt hơn các quan hệ ngữ nghĩa và cú pháp phức tạp.

**Giới hạn:**

- Chi phí compute/memory và latency thường cao hơn.
- Có giới hạn độ dài context và cần truncation/windowing.
- Fine-tuning có thể overfit trên dataset nhỏ.
- Tokenizer/model language mismatch có thể làm giảm chất lượng.
- Model lớn hơn làm tăng chi phí triển khai và bảo trì.

### 4.3. Frozen representation và fine-tuning

Để hiểu lợi ích đến từ representation hay task adaptation, tách bốn cấu hình:

| Mã | Biểu diễn | Backbone/embedding | Classifier head |
| --- | --- | --- | --- |
| S-Frozen | Static pretrained | Đóng băng vectors | Huấn luyện |
| S-Trainable | Static pretrained | Cho phép cập nhật | Huấn luyện |
| C-Frozen | Contextual pretrained | Đóng băng encoder | Huấn luyện |
| C-Finetuned | Contextual pretrained | Fine-tune encoder | Huấn luyện |

So sánh S-Frozen với C-Frozen gần với câu hỏi về chất lượng representation đã pretrained. So sánh S-Trainable với C-Finetuned phản ánh khả năng thích nghi end-to-end nhưng vẫn có khác biệt về kiến trúc và số tham số. Không diễn giải một phép so sánh duy nhất như bằng chứng rằng embedding type là nguyên nhân duy nhất.

### 4.4. Hai protocol so sánh

**Protocol A — Representation-focused:** đóng băng pretrained representation, dùng classifier head có cấu trúc tương đương, cùng train/validation/test và cùng label protocol. Để đối chiếu với static mean pooling, dùng masked mean pooling cho contextual token states; báo thêm CLS pooling như ablation. Cách này không làm hai representation hoàn toàn đồng nhất, nhưng giúp tránh để lựa chọn pooling bị ẩn trong kết luận.

**Protocol B — Best practical system:** cho phép mỗi phương pháp dùng training recipe hợp lý, ví dụ static vectors trainable và contextual encoder fine-tuned. Báo learning rate, epochs, compute budget và số lần tune. Đây là so sánh hệ thống thực tế, không phải kiểm soát thuần túy cho embedding.

## 5. Thiết kế thí nghiệm công bằng

### 5.1. Những yếu tố phải giữ cố định

- Cùng dataset snapshot và label mapping.
- Cùng train/validation/test examples.
- Cùng metric definitions và evaluation code.
- Cùng max input length khi có thể.
- Cùng rule xử lý empty text, truncation và invalid examples.
- Cùng early-stopping criterion hoặc protocol chọn checkpoint.
- Cùng test set chỉ được đánh giá sau khi model selection kết thúc.

### 5.2. Những yếu tố có thể khác nhưng phải báo

Learning rate, optimizer groups, batch size, precision và epochs có thể khác vì static embedding và Transformer có dynamics khác nhau. Ghi rõ cấu hình và training time. Nếu giới hạn compute budget, báo cả số epochs/steps lẫn wall-clock time; không giả định cùng số epochs đồng nghĩa cùng chi phí.

### 5.3. Kiểm soát random seed

Đặt seed cho Python, NumPy, PyTorch và data loader. Chạy nhiều seeds nếu tài nguyên cho phép; báo mean/std hoặc confidence interval. GPU kernels có thể không deterministic hoàn toàn; ghi rõ environment và deterministic settings nếu cần tái lập chặt chẽ.

### 5.4. Baseline tối thiểu

Nên có:

1. Majority-class baseline.
2. TF-IDF + Logistic Regression hoặc Linear SVM.
3. Static embedding + classifier.
4. Contextual embedding + classifier.

TF-IDF baseline giúp kiểm tra liệu neural embeddings có tạo lợi ích so với bag-of-words hay không. Majority baseline giúp phát hiện metric/pipeline bất thường. Nếu dataset mất cân bằng, accuracy đơn lẻ không đủ.

Ví dụ dựng baseline từ cùng train/validation split:

```python
from sklearn.dummy import DummyClassifier
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline

majority = DummyClassifier(strategy="most_frequent")
majority.fit(splits["train"]["text"], splits["train"]["label"])

tfidf_model = make_pipeline(
    TfidfVectorizer(
        ngram_range=(1, 2),
        min_df=2,
        max_features=200_000,
        sublinear_tf=True,
    ),
    LogisticRegression(max_iter=1000),
)
tfidf_model.fit(splits["train"]["text"], splits["train"]["label"])

majority_valid = majority.predict(splits["validation"]["text"])
tfidf_valid = tfidf_model.predict(splits["validation"]["text"])
```

Chọn hyperparameters TF-IDF/Logistic Regression bằng validation và lưu chúng như một experiment config. Không dùng test split để chọn n-grams, vocabulary hoặc regularization.

## 6. Pipeline preprocessing

### 6.1. Text normalization

Chọn normalization phù hợp với pretrained model:

- Giữ punctuation nếu nó có ý nghĩa.
- Không xóa stopwords một cách máy móc.
- Không stemming/lemmatization nếu pretrained tokenizer cần surface forms.
- Chuẩn hóa whitespace và xử lý invalid characters có kiểm soát.
- Dùng cùng raw text policy cho static/contextual tracks nếu mục tiêu là so representation.

Static branch có thể lowercase và tokenize theo whitespace/regex; contextual branch phải dùng tokenizer đi kèm checkpoint. Không dùng tokenizer của BERT cho GloVe nếu không định nghĩa rõ mapping.

### 6.2. Sequence length

Đặt max length theo phân phối độ dài và giới hạn model. Báo tỷ lệ văn bản bị truncation và số tokens bị cắt trung bình. Lưu ý 128 từ theo tokenizer static không tương đương 128 subword tokens của Transformer; cần báo thêm tỷ lệ văn bản gốc được giữ lại hoặc chọn giới hạn sao cho coverage văn bản tương đương. Với văn bản dài, có thể dùng sliding windows/chunk aggregation nhưng cần áp dụng cùng protocol cho mọi phương pháp hoặc báo là một thí nghiệm riêng.

### 6.3. Vocabulary cho static embedding

Chỉ xây vocabulary từ training split để tránh leakage. Reserved tokens nên gồm PAD và UNK. Chọn min frequency theo validation; ghi vocabulary size, OOV rate trên validation/test và embedding dimension.

### 6.4. Static pretrained vectors

Ví dụ sử dụng GloVe 100 chiều cho tiếng Anh. Tệp vector cần được tải từ nguồn đáng tin cậy, kiểm tra license và đặt tại đường dẫn local. Chỉ nạp vectors cho vocabulary cần thiết để giảm RAM. Từ không có vector được khởi tạo theo seed và cần báo OOV rate.

### 6.5. Contextual tokenizer

Dùng tokenizer cùng revision với pretrained encoder. Ghi model identifier/revision, tokenizer revision, special tokens, max length, padding/truncation side và attention mask semantics. Không tự ý đổi tokenizer mà giữ nguyên weights.

## 7. Cấu trúc project

Một cấu trúc gợi ý:

```text
text-classification-embeddings/
├── configs/
│   ├── static_frozen.yaml
│   ├── static_trainable.yaml
│   ├── contextual_frozen.yaml
│   └── contextual_finetuned.yaml
├── data/
│   └── README.md
├── artifacts/
│   ├── vocab.json
│   ├── label_map.json
│   └── results/
├── src/
│   ├── data.py
│   ├── static_model.py
│   ├── contextual_model.py
│   ├── train.py
│   ├── evaluate.py
│   └── predict.py
├── reports/
│   ├── metrics.csv
│   └── error_analysis.md
└── README.md
```

Không commit private datasets, credentials hoặc pretrained weights nếu license/size không cho phép. README cần hướng dẫn tải artifact hợp lệ, tạo environment và chạy experiment.

## 8. Cài đặt và chuẩn bị môi trường

Các thư viện minh họa:

```bash
python -m venv .venv
python -m pip install torch transformers datasets scikit-learn numpy pandas
```

Khóa phiên bản dependencies trong environment lock file sau khi xác nhận tương thích. AG News và model checkpoint có thể cần tải từ nguồn ngoài; trong môi trường offline, chuẩn bị cache/artifacts trước. Không chạy lệnh cài đặt hoặc tải dữ liệu trên máy triển khai mà chưa kiểm tra policy.

### 8.1. Chọn thiết bị

```python
import random
import numpy as np
import torch


def set_seed(seed=42):
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)
    if torch.cuda.is_available():
        torch.cuda.manual_seed_all(seed)


device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
set_seed(42)
print(device)
```

Đặt seed trước khi khởi tạo model, vocabulary và data loaders. Nếu cần so sánh nhiều seeds, ghi seed vào từng experiment record.

## 9. Xây static embedding classifier

### 9.1. Tokenization và vocabulary

```python
import re
from collections import Counter

PAD_TOKEN = "<pad>"
UNK_TOKEN = "<unk>"
PAD_ID = 0
UNK_ID = 1


def tokenize_static(text):
    return re.findall(
        r"[A-Za-z0-9]+(?:'[A-Za-z0-9]+)?|[^\w\s]",
        text.lower(),
    )


def build_vocab(texts, min_freq=2):
    counts = Counter()
    for text in texts:
        counts.update(tokenize_static(text))

    vocab = {PAD_TOKEN: PAD_ID, UNK_TOKEN: UNK_ID}
    for token, count in counts.most_common():
        if count >= min_freq and token not in vocab:
            vocab[token] = len(vocab)
    return vocab


def encode_static(text, vocab, max_length=128):
    tokens = tokenize_static(text)[:max_length]
    ids = [vocab.get(token, UNK_ID) for token in tokens]
    return ids if ids else [UNK_ID]
```

Tokenizer này chỉ là lựa chọn minh họa cho tiếng Anh. Với ngôn ngữ khác, cần tokenizer phù hợp script, dấu, compound words và pretrained vectors tương ứng. Vocabulary chỉ được fit trên train texts.

### 9.2. Nạp pretrained vectors

Ví dụ đọc tệp GloVe dạng text và chỉ giữ vectors thuộc vocabulary:

```python
import numpy as np


def load_glove_subset(path, vocab, embedding_dim, seed=42):
    rng = np.random.default_rng(seed)
    scale = 1.0 / np.sqrt(max(embedding_dim, 1))
    matrix = rng.uniform(
        -scale, scale, size=(len(vocab), embedding_dim)
    ).astype(np.float32)
    matrix[PAD_ID] = 0.0
    found = set()

    with open(path, "r", encoding="utf-8") as file:
        for line in file:
            values = line.rstrip().split()
            if len(values) != embedding_dim + 1:
                continue
            token = values[0]
            index = vocab.get(token)
            if index is None:
                continue
            matrix[index] = np.asarray(values[1:], dtype=np.float32)
            found.add(token)

    return matrix, found
```

Ghi OOV rate theo vocabulary tokens và theo token occurrences; hai cách đo có thể khác nhau. UNK row vẫn có vector khởi tạo. Với frozen embedding, row UNK cũng bị đóng băng; có thể làm thêm ablation cho phép cập nhật riêng UNK row.

Khởi tạo vocabulary và ma trận embedding từ training split:

```python
vocab = build_vocab(splits["train"]["text"], min_freq=2)
embedding_matrix, found_vectors = load_glove_subset(
    "path/to/glove.6B.100d.txt",
    vocab,
    embedding_dim=100,
)

known_tokens = set(vocab) - {PAD_TOKEN, UNK_TOKEN}
coverage = (
    len(known_tokens & found_vectors) / max(len(known_tokens), 1)
)
print("static vocabulary vector coverage:", coverage)
```

Thay đường dẫn bằng file vector đã tải hợp lệ. Coverage ở đây tính theo số token types; nên tính thêm OOV theo token occurrences trên từng split để biết những từ thiếu vector có xuất hiện thường xuyên hay không.

### 9.3. Static model với mean pooling

```python
import torch
from torch import nn


class StaticTextClassifier(nn.Module):
    def __init__(
        self,
        embedding_matrix,
        num_classes,
        freeze_embeddings=True,
        dropout=0.2,
    ):
        super().__init__()
        weights = torch.tensor(embedding_matrix)
        self.embedding = nn.Embedding.from_pretrained(
            weights,
            freeze=freeze_embeddings,
            padding_idx=PAD_ID,
        )
        self.dropout = nn.Dropout(dropout)
        self.classifier = nn.Linear(weights.shape[1], num_classes)

    def forward(self, input_ids, attention_mask=None):
        embedded = self.embedding(input_ids)
        if attention_mask is None:
            attention_mask = input_ids.ne(PAD_ID)
        mask = attention_mask.unsqueeze(-1).to(embedded.dtype)
        summed = (embedded * mask).sum(dim=1)
        counts = mask.sum(dim=1).clamp_min(1.0)
        pooled = summed / counts
        return self.classifier(self.dropout(pooled))
```

Mean pooling bỏ qua thứ tự token. Đây là baseline rõ ràng, dễ diễn giải; có thể bổ sung CNN/RNN hoặc attention pooling như ablation riêng. Khi so với contextual model, giữ head đơn giản và báo pooling strategy.

### 9.4. Static dataset và collate

```python
import torch
from torch.utils.data import Dataset
from torch.nn.utils.rnn import pad_sequence


class StaticTextDataset(Dataset):
    def __init__(self, split, vocab, max_length=128):
        self.texts = split["text"]
        self.labels = split["label"]
        self.encoded = [
            encode_static(text, vocab, max_length)
            for text in self.texts
        ]

    def __len__(self):
        return len(self.labels)

    def __getitem__(self, index):
        return (
            torch.tensor(self.encoded[index], dtype=torch.long),
            int(self.labels[index]),
        )


def collate_static(batch):
    sequences, labels = zip(*batch)
    input_ids = pad_sequence(
        sequences, batch_first=True, padding_value=PAD_ID
    )
    return {
        "input_ids": input_ids,
        "attention_mask": input_ids.ne(PAD_ID),
        "labels": torch.tensor(labels, dtype=torch.long),
    }
```

## 10. Xây contextual embedding classifier

### 10.1. Chọn pretrained encoder

Đường chạy minh họa dùng DistilBERT uncased cho văn bản tiếng Anh. DistilBERT là Transformer encoder nhỏ hơn BERT-base; đây là một lựa chọn thực nghiệm, không phải mặc định tốt nhất cho mọi dataset.

Ghi model identifier và revision cụ thể, tokenizer revision, số tham số, max length và nguồn pretrained weights. Nếu dataset là tiếng Việt, dùng tokenizer/encoder được huấn luyện phù hợp tiếng Việt, ví dụ PhoBERT hoặc model multilingual đã đánh giá cho ngôn ngữ đó; không đưa tiếng Việt vào uncased English model rồi giả định phép so sánh hợp lệ.

### 10.2. Tokenize

```python
from transformers import AutoTokenizer

MODEL_NAME = "distilbert-base-uncased"
MAX_LENGTH = 128

tokenizer = AutoTokenizer.from_pretrained(MODEL_NAME)


def collate_contextual(batch):
    texts, labels = zip(*batch)
    encoded = tokenizer(
        list(texts),
        padding=True,
        truncation=True,
        max_length=MAX_LENGTH,
        return_tensors="pt",
    )
    encoded["labels"] = torch.tensor(labels, dtype=torch.long)
    return encoded
```

Tokenizer tạo input_ids và attention_mask; mask giúp encoder bỏ qua padding tokens. Báo tỷ lệ truncation và độ dài sequence sau tokenization. Padding động theo batch giúp tránh tính toán trên padding thừa.

### 10.3. Dataset cho contextual branch

```python
class ContextualTextDataset(Dataset):
    def __init__(self, split):
        self.texts = split["text"]
        self.labels = split["label"]

    def __len__(self):
        return len(self.labels)

    def __getitem__(self, index):
        return self.texts[index], int(self.labels[index])
```

### 10.4. Frozen và fine-tuned encoder

```python
from transformers import AutoModel
from torch import nn


class ContextualTextClassifier(nn.Module):
    def __init__(
        self,
        model_name,
        num_classes,
        freeze_encoder=False,
        pooling="cls",
        dropout=0.2,
    ):
        super().__init__()
        self.encoder = AutoModel.from_pretrained(model_name)
        self.freeze_encoder = freeze_encoder
        if pooling not in {"cls", "mean"}:
            raise ValueError("pooling must be 'cls' or 'mean'")
        self.pooling = pooling

        if freeze_encoder:
            for parameter in self.encoder.parameters():
                parameter.requires_grad = False

        hidden_size = self.encoder.config.hidden_size
        self.dropout = nn.Dropout(dropout)
        self.classifier = nn.Linear(hidden_size, num_classes)

    def forward(self, input_ids, attention_mask):
        if self.freeze_encoder:
            self.encoder.eval()
            with torch.no_grad():
                outputs = self.encoder(
                    input_ids=input_ids,
                    attention_mask=attention_mask,
                )
        else:
            outputs = self.encoder(
                input_ids=input_ids,
                attention_mask=attention_mask,
            )

        token_states = outputs.last_hidden_state
        if self.pooling == "cls":
            pooled = token_states[:, 0]
        else:
            mask = attention_mask.unsqueeze(-1).to(token_states.dtype)
            pooled = (token_states * mask).sum(dim=1)
            pooled = pooled / mask.sum(dim=1).clamp_min(1.0)
        return self.classifier(self.dropout(pooled))
```

Mặc định dùng hidden state của token đầu chuỗi làm sentence representation. Với Protocol A, khởi tạo C-Frozen bằng pooling="mean" để đối chiếu với static mean pooling; có thể dùng pooling="cls" như ablation. Masked mean ở đây bỏ padding nhưng vẫn tính special tokens; ghi rõ quy ước này trong report.

## 11. Huấn luyện và chọn checkpoint

### 11.1. DataLoader

```python
from torch.utils.data import DataLoader

BATCH_SIZE = 32

static_train = StaticTextDataset(splits["train"], vocab)
static_valid = StaticTextDataset(splits["validation"], vocab)

static_train_loader = DataLoader(
    static_train,
    batch_size=BATCH_SIZE,
    shuffle=True,
    collate_fn=collate_static,
)
static_valid_loader = DataLoader(
    static_valid,
    batch_size=BATCH_SIZE,
    shuffle=False,
    collate_fn=collate_static,
)

context_train = ContextualTextDataset(splits["train"])
context_valid = ContextualTextDataset(splits["validation"])

context_train_loader = DataLoader(
    context_train,
    batch_size=BATCH_SIZE,
    shuffle=True,
    collate_fn=collate_contextual,
)
context_valid_loader = DataLoader(
    context_valid,
    batch_size=BATCH_SIZE,
    shuffle=False,
    collate_fn=collate_contextual,
)
```

Với contextual model, batch size cần giảm nếu GPU memory không đủ; dùng gradient accumulation nếu cần giữ effective batch size. Khi thay batch/accumulation, ghi rõ cấu hình và số optimizer updates.

### 11.2. Optimizer groups

Static classifier có thể dùng AdamW với learning rate khoảng 1e-3 như điểm khởi đầu. Với contextual fine-tuning, thường dùng learning rate nhỏ hơn cho encoder, ví dụ 2e-5, và learning rate riêng lớn hơn cho classification head.

```python
from torch.optim import AdamW


def build_contextual_optimizer(model, encoder_lr=2e-5, head_lr=1e-4):
    encoder_params = [
        parameter for parameter in model.encoder.parameters()
        if parameter.requires_grad
    ]
    head_params = [
        parameter for parameter in model.classifier.parameters()
        if parameter.requires_grad
    ]
    return AdamW(
        [
            {"params": encoder_params, "lr": encoder_lr},
            {"params": head_params, "lr": head_lr},
        ],
        weight_decay=0.01,
    )
```

Các giá trị trên là điểm bắt đầu để tune trên validation, không phải cấu hình tối ưu phổ quát. Với frozen encoder, chỉ optimizer head parameters.

### 11.3. Training loop

```python
import torch
from torch import nn


def run_epoch(model, loader, device, optimizer=None):
    training = optimizer is not None
    model.train(training)
    criterion = nn.CrossEntropyLoss()
    total_loss = 0.0
    total_examples = 0
    all_predictions = []
    all_labels = []

    for batch in loader:
        labels = batch["labels"].to(device)
        input_ids = batch["input_ids"].to(device)
        attention_mask = batch["attention_mask"].to(device)

        if training:
            optimizer.zero_grad(set_to_none=True)
            logits = model(input_ids, attention_mask)
            loss = criterion(logits, labels)
            loss.backward()
            torch.nn.utils.clip_grad_norm_(
                model.parameters(), max_norm=1.0
            )
            optimizer.step()
        else:
            with torch.inference_mode():
                logits = model(input_ids, attention_mask)
                loss = criterion(logits, labels)

        predictions = logits.argmax(dim=1)
        batch_size = labels.size(0)
        total_loss += loss.item() * batch_size
        total_examples += batch_size
        all_predictions.extend(predictions.detach().cpu().tolist())
        all_labels.extend(labels.detach().cpu().tolist())

    return {
        "loss": total_loss / max(total_examples, 1),
        "predictions": all_predictions,
        "labels": all_labels,
    }
```

Training loop giả định cả hai model nhận input_ids và attention_mask. Static model dùng mask để bỏ padding; contextual model truyền mask vào encoder. Trong production training script, cần thêm gradient clipping, scheduler, mixed precision và logging nếu phù hợp.

### 11.4. Early stopping

Chọn checkpoint theo validation macro-F1 hoặc metric chính đã xác định trước. Dùng patience, lưu best checkpoint và không xem test metrics trong quá trình tune. Khi dataset cân bằng, accuracy vẫn hữu ích nhưng nên báo macro-F1 và per-class recall.

### 11.5. Gradient clipping và scheduler

Với fine-tuning Transformer, gradient clipping có thể ổn định training:

```python
torch.nn.utils.clip_grad_norm_(model.parameters(), max_norm=1.0)
```

Đoạn lệnh phải được gọi sau loss.backward() và trước optimizer.step(). Có thể dùng linear warmup/decay scheduler; ghi warmup steps, total steps và scheduler config để thí nghiệm có thể tái lập.

## 12. Đánh giá mô hình

### 12.1. Metrics chính

- **Accuracy:** tỷ lệ dự đoán đúng trên tổng số mẫu.
- **Macro-F1:** trung bình F1 theo lớp, mỗi lớp có trọng số ngang nhau.
- **Per-class precision/recall/F1:** cho biết lớp nào tạo false positives hoặc false negatives.
- **Confusion matrix:** cho biết cặp lớp bị nhầm lẫn.
- **Calibration:** đánh giá xác suất dự đoán nếu downstream dùng confidence để ra quyết định.

Chọn macro-F1 làm primary metric khi các lớp quan trọng ngang nhau hoặc phân phối mất cân bằng. Nếu chi phí lỗi giữa lớp khác nhau, nêu metric/utility phù hợp với mục tiêu ứng dụng.

### 12.2. Evaluation code

```python
from sklearn.metrics import (
    accuracy_score,
    classification_report,
    confusion_matrix,
    f1_score,
)


def classification_metrics(y_true, y_pred, label_names):
    label_ids = list(range(len(label_names)))
    return {
        "accuracy": accuracy_score(y_true, y_pred),
        "macro_f1": f1_score(
            y_true, y_pred, labels=label_ids,
            average="macro", zero_division=0,
        ),
        "report": classification_report(
            y_true,
            y_pred,
            labels=label_ids,
            target_names=label_names,
            output_dict=True,
            zero_division=0,
        ),
        "confusion_matrix": confusion_matrix(
            y_true, y_pred, labels=label_ids
        ).tolist(),
    }
```

Gọi hàm trên cho validation để chọn checkpoint và chỉ gọi trên test sau khi quyết định model/config đã khóa. Đảm bảo label_names đúng thứ tự class IDs.

### 12.3. Nối pipeline train, validation và test

Đoạn dưới đây minh họa một vòng chạy hoàn chỉnh cho một cấu hình. Gọi lại với S-Frozen, S-Trainable, C-Frozen và C-Finetuned; mỗi cấu hình phải có model mới, optimizer mới và checkpoint riêng.

```python
from torch.optim import AdamW


label_names = splits["train"].features["label"].names
num_classes = len(label_names)

# Evaluate classical baselines on test only after their settings are locked.
majority_test_predictions = majority.predict(splits["test"]["text"])
tfidf_test_predictions = tfidf_model.predict(splits["test"]["text"])
majority_test_metrics = classification_metrics(
    splits["test"]["label"], majority_test_predictions, label_names
)
tfidf_test_metrics = classification_metrics(
    splits["test"]["label"], tfidf_test_predictions, label_names
)

static_test = StaticTextDataset(splits["test"], vocab)
static_test_loader = DataLoader(
    static_test,
    batch_size=BATCH_SIZE,
    shuffle=False,
    collate_fn=collate_static,
)
context_test = ContextualTextDataset(splits["test"])
context_test_loader = DataLoader(
    context_test,
    batch_size=BATCH_SIZE,
    shuffle=False,
    collate_fn=collate_contextual,
)


def train_with_validation(
    model,
    train_loader,
    valid_loader,
    optimizer,
    device,
    label_names,
    checkpoint_path,
    epochs=5,
    patience=2,
):
    best_f1 = -1.0
    best_epoch = 0
    stale_epochs = 0
    history = []
    model.to(device)

    for epoch in range(1, epochs + 1):
        train_result = run_epoch(
            model, train_loader, device, optimizer
        )
        valid_result = run_epoch(
            model, valid_loader, device, optimizer=None
        )
        valid_metrics = classification_metrics(
            valid_result["labels"],
            valid_result["predictions"],
            label_names,
        )
        history.append({
            "epoch": epoch,
            "train_loss": train_result["loss"],
            "valid_loss": valid_result["loss"],
            "valid_macro_f1": valid_metrics["macro_f1"],
        })

        if valid_metrics["macro_f1"] > best_f1:
            best_f1 = valid_metrics["macro_f1"]
            best_epoch = epoch
            stale_epochs = 0
            torch.save(model.state_dict(), checkpoint_path)
        else:
            stale_epochs += 1
            if stale_epochs >= patience:
                break

    state = torch.load(
        checkpoint_path,
        map_location=device,
        weights_only=True,
    )
    model.load_state_dict(state, strict=True)
    return model, history, best_epoch


# Ví dụ: static pretrained vectors đóng băng.
static_model = StaticTextClassifier(
    embedding_matrix,
    num_classes=num_classes,
    freeze_embeddings=True,
).to(device)
static_optimizer = AdamW(
    filter(lambda p: p.requires_grad, static_model.parameters()),
    lr=1e-3,
    weight_decay=0.01,
)

static_model, static_history, static_best_epoch = train_with_validation(
    static_model,
    static_train_loader,
    static_valid_loader,
    static_optimizer,
    device,
    label_names,
    checkpoint_path="static_frozen_best.pt",
)

# Chỉ sau khi cấu hình đã được khóa mới đánh giá test.
static_test_result = run_epoch(
    static_model, static_test_loader, device
)
static_test_metrics = classification_metrics(
    static_test_result["labels"],
    static_test_result["predictions"],
    label_names,
)

# Ví dụ: contextual encoder được fine-tune end-to-end.
context_model = ContextualTextClassifier(
    MODEL_NAME,
    num_classes=num_classes,
    freeze_encoder=False,
).to(device)
context_optimizer = build_contextual_optimizer(context_model)

context_model, context_history, context_best_epoch = train_with_validation(
    context_model,
    context_train_loader,
    context_valid_loader,
    context_optimizer,
    device,
    label_names,
    checkpoint_path="contextual_finetuned_best.pt",
)
context_test_result = run_epoch(
    context_model, context_test_loader, device
)
context_test_metrics = classification_metrics(
    context_test_result["labels"],
    context_test_result["predictions"],
    label_names,
)
```

Hai cấu hình còn lại khởi tạo như sau rồi gọi cùng train_with_validation với loaders tương ứng và checkpoint path riêng:

```python
static_trainable_model = StaticTextClassifier(
    embedding_matrix,
    num_classes=num_classes,
    freeze_embeddings=False,
).to(device)
static_trainable_optimizer = AdamW(
    static_trainable_model.parameters(),
    lr=1e-3,
    weight_decay=0.01,
)

context_frozen_model = ContextualTextClassifier(
    MODEL_NAME,
    num_classes=num_classes,
    freeze_encoder=True,
    pooling="mean",
).to(device)
context_frozen_optimizer = AdamW(
    context_frozen_model.classifier.parameters(),
    lr=1e-3,
    weight_decay=0.01,
)

static_trainable_model, static_trainable_history, _ = train_with_validation(
    static_trainable_model,
    static_train_loader,
    static_valid_loader,
    static_trainable_optimizer,
    device,
    label_names,
    checkpoint_path="static_trainable_best.pt",
)
context_frozen_model, context_frozen_history, _ = train_with_validation(
    context_frozen_model,
    context_train_loader,
    context_valid_loader,
    context_frozen_optimizer,
    device,
    label_names,
    checkpoint_path="contextual_frozen_best.pt",
)

static_trainable_test = run_epoch(
    static_trainable_model, static_test_loader, device
)
context_frozen_test = run_epoch(
    context_frozen_model, context_test_loader, device
)
static_trainable_test_metrics = classification_metrics(
    static_trainable_test["labels"],
    static_trainable_test["predictions"],
    label_names,
)
context_frozen_test_metrics = classification_metrics(
    context_frozen_test["labels"],
    context_frozen_test["predictions"],
    label_names,
)
```

Như vậy có thể chạy đủ S-Frozen, S-Trainable, C-Frozen và C-Finetuned. Dùng checkpoint path riêng cho mỗi run; không tiếp tục fine-tune từ checkpoint đã chọn trên test.

### 12.4. Đánh giá theo độ dài

Chia test examples thành length buckets, ví dụ 1–32, 33–64, 65–128 và trên 128 tokens. Báo support, macro-F1 và truncation rate cho từng bucket. Không kết luận contextual model tốt hơn trên văn bản dài nếu bucket dài có quá ít mẫu.

### 12.5. Đánh giá OOV và từ hiếm

Với static embedding, báo:

\[
\mathrm{OOVRate}
=\frac{\text{token occurrences mapped to UNK}}
{\text{all token occurrences}}.
\]

Có thể so sánh performance trên examples có OOV rate thấp/cao. Với FastText, phân biệt token không có trong vocabulary nhưng vẫn có thể được tạo vector từ subwords với token không thể biểu diễn. Với contextual tokenizer, báo tỷ lệ unknown token nếu tokenizer có UNK, subword count và sequence truncation; contextual tokenizer không tự động giải quyết mọi domain shift.

### 12.6. Chi phí và latency

Ghi riêng:

- Training wall-clock time và optimizer steps.
- Peak CPU/GPU memory.
- Model parameter count và checkpoint size.
- Inference latency p50/p95 trên cùng hardware, batch size và sequence length.
- Throughput (samples/second).
- Cold-start/model loading time nếu deployment quan tâm.

Benchmark inference sau warmup, đồng bộ CUDA khi đo GPU và không trộn thời gian tokenize với model forward nếu muốn tách bottleneck. Đồng thời báo end-to-end latency có tokenize/preprocessing để phản ánh serving thực tế.

## 13. Ma trận thực nghiệm

### 13.1. Bốn cấu hình chính

| Experiment | Embedding/encoder | Trainable? | Head | Câu hỏi |
| --- | --- | --- | --- | --- |
| S-Frozen | GloVe/FastText | Không | Linear | Chất lượng static pretrained |
| S-Trainable | GloVe/FastText | Có | Linear | Task adaptation của static vectors |
| C-Frozen | DistilBERT/BERT | Encoder không | Linear | Chất lượng contextual pretrained |
| C-Finetuned | DistilBERT/BERT | Encoder có | Linear | Lợi ích fine-tuning |

### 13.2. Ablations khuyến nghị

- Embedding dimension static: 100/200/300 nếu vector nguồn hỗ trợ.
- Static pooling: mean vs max hoặc attention pooling.
- Contextual pooling: CLS vs masked mean pooling.
- Max sequence length: 64/128/256 tùy phân phối.
- Frozen vs fine-tuned contextual encoder.
- Frozen vs trainable static embedding.
- Classifier head: linear vs MLP.
- Pretrained checkpoint/domain/language match.

Không chạy mọi tổ hợp nếu compute không đủ. Ưu tiên ablations trả lời trực tiếp câu hỏi nghiên cứu và thay đổi một yếu tố mỗi lần.

### 13.3. Bảng ghi kết quả

Điền số liệu thật sau khi chạy:

| Model | Accuracy | Macro-F1 | Training time | p95 latency | Model size |
| --- | ---: | ---: | ---: | ---: | ---: |
| Majority | [điền] | [điền] | [điền] | [điền] | [điền] |
| TF-IDF + Logistic Regression | [điền] | [điền] | [điền] | [điền] | [điền] |
| S-Frozen | [điền] | [điền] | [điền] | [điền] | [điền] |
| S-Trainable | [điền] | [điền] | [điền] | [điền] | [điền] |
| C-Frozen | [điền] | [điền] | [điền] | [điền] | [điền] |
| C-Finetuned | [điền] | [điền] | [điền] | [điền] | [điền] |

Đây là bảng trống để điền kết quả; không phải kết quả benchmark. Khi báo latency, ghi hardware, batch size, max length, precision và số warmup/repeated runs.

## 14. Phân tích lỗi

### 14.1. Confusion matrix

Kiểm tra những cặp lớp thường nhầm. Với AG News, ví dụ một bài viết về công ty công nghệ có thể được gán Business hoặc Sci/Tech tùy trọng tâm nội dung. Không kết luận nhãn sai chỉ vì model bất đồng; cần xem guideline và nội dung mẫu.

### 14.2. Error buckets

Phân nhóm lỗi theo:

- Văn bản ngắn, dài và bị truncation.
- Từ hiếm/OOV và tên riêng.
- Từ đa nghĩa cần ngữ cảnh.
- Phủ định, so sánh, số liệu và entity names.
- Domain/source hoặc thời điểm xuất bản.
- Nhãn mơ hồ hoặc thiếu context.

### 14.3. So sánh cùng một lỗi giữa hai mô hình

Lập bảng gồm text, true label, static prediction, contextual prediction, confidence, token/OOV statistics và error category. Ẩn hoặc redact dữ liệu nhạy cảm nếu có. Xem cả:

- Cả hai đúng.
- Chỉ static đúng.
- Chỉ contextual đúng.
- Cả hai sai.

Nhóm “chỉ contextual đúng” có thể cung cấp ví dụ về lợi ích ngữ cảnh; nhóm “chỉ static đúng” giúp phát hiện domain vocabulary hoặc pretrained contextual mismatch.

### 14.4. Ví dụ ngữ cảnh

Hai câu:

- “The company opened a new bank in the city.”
- “They sat on the bank of the river.”

Static embedding gán vector cố định cho token bank; contextual encoder có cơ hội biểu diễn token theo các từ xung quanh. Đây là minh họa cơ chế, không phải bảo đảm contextual model sẽ phân loại mọi câu đúng.

## 15. Mở rộng sang tiếng Việt

Nếu mục tiêu là tiếng Việt, không dịch máy AG News rồi dùng kết quả như benchmark tiếng Việt. Hãy chọn dataset tiếng Việt có nguồn gốc và license phù hợp, label schema rõ ràng, splits chống leakage và domain phù hợp.

Các lựa chọn representation có thể gồm:

- Static: FastText vectors tiếng Việt hoặc embeddings được huấn luyện trên corpus phù hợp.
- Contextual: PhoBERT hoặc multilingual Transformer được đánh giá cho tiếng Việt.

Tiền xử lý tiếng Việt cần xem xét word segmentation, dấu, Unicode normalization, tokenization và compound words. PhoBERT thường kỳ vọng input đã được word-segment theo pipeline tương thích; không dùng tokenizer whitespace tùy ý rồi coi là đúng. Ghi tokenizer/version và áp dụng cùng protocol qua các runs.

Nếu so sánh tiếng Việt, không dùng GloVe English và DistilBERT English như hai đối thủ trực tiếp trên raw Vietnamese text. Ngôn ngữ pretraining mismatch sẽ làm kết luận không có ý nghĩa.

## 16. Báo cáo và diễn giải kết quả

### 16.1. Cấu trúc báo cáo

1. Problem statement và intended use.
2. Dataset provenance, label distribution và splits.
3. Static/contextual representation và pretrained checkpoint.
4. Frozen/fine-tuned protocols và hyperparameters.
5. Baselines và evaluation metrics.
6. Aggregate, per-class và slice results.
7. OOV, sequence length và error analysis.
8. Training/inference cost và hardware.
9. Limitations, threats to validity và reproducibility.
10. Kết luận và đề xuất triển khai.

### 16.2. Cách diễn giải

Nếu C-Frozen vượt S-Frozen, có bằng chứng contextual pretrained representation hữu ích trên task và dataset đã đánh giá. Nếu C-Finetuned tiếp tục tăng, task adaptation có thêm lợi ích. Nếu S-Trainable gần bằng C-Frozen, static vectors có thể là lựa chọn cạnh tranh về chi phí trong bối cảnh đó.

Nếu contextual model chỉ tăng accuracy rất nhỏ nhưng latency/model size tăng mạnh, quyết định phụ thuộc service budget và cost of errors. Nếu static model thua trên OOV/high-context examples, cần xem vocabulary coverage và domain adaptation. Không suy rộng kết quả sang ngôn ngữ, domain hoặc population chưa đánh giá.

### 16.3. Threats to validity

Ghi các yếu tố có thể làm kết luận sai lệch:

- Dataset nhỏ hoặc không đại diện production.
- Pretrained corpora khác nhau về kích thước/domain/language.
- Tokenizer và pooling khác nhau.
- Hyperparameter tuning budget không cân bằng.
- Test set đã bị xem nhiều lần.
- Random split không phản ánh temporal/group generalization.
- Hardware hoặc batch configuration khác khi đo latency.
- Seed variance và label noise chưa được định lượng.

## 17. Bài tập tự kiểm tra

Các tình huống và số liệu dưới đây là giả định để luyện phân tích, không phải kết quả chạy thực nghiệm.

### Bài 1 — OOV

Static model có OOV rate theo token occurrences là 14% trên test. Nêu hai nguyên nhân có thể và ba cách kiểm tra/cải thiện.

### Bài 2 — Frozen vs fine-tuned

C-Frozen đạt macro-F1 0,86; C-Finetuned đạt 0,89 trên validation nhưng chỉ 0,84 trên test. Nêu các giả thuyết cần điều tra trước khi kết luận fine-tuning tốt hơn.

### Bài 3 — Ngữ cảnh

Tạo hai câu chứa cùng một từ đa nghĩa nhưng thuộc hai lớp khác nhau. Giải thích vì sao static embedding có thể gặp khó và contextual embedding có thể tận dụng ngữ cảnh nào.

### Bài 4 — Fair comparison

S-Frozen được tune 20 cấu hình, C-Finetuned chỉ được tune 2 cấu hình. Vì sao so sánh chưa công bằng? Đề xuất protocol phù hợp.

### Bài 5 — Sequence truncation

Contextual model có max length 128; 18% test documents dài hơn và bị cắt. Cần báo cáo gì và thiết kế ablation nào?

### Bài 6 — Latency trade-off

Contextual model tăng macro-F1 1,2 điểm phần trăm nhưng p95 latency gấp 4 lần static model. Nêu các phép đo và quyết định sản phẩm cần có trước khi chọn model.

### Bài 7 — Frozen representation

S-Trainable tăng đáng kể so với S-Frozen. Điều đó chứng minh static embedding tốt hơn contextual embedding không? Giải thích.

### Bài 8 — Domain/language mismatch

Một nhóm dùng English GloVe và DistilBERT để phân loại văn bản tiếng Việt. Vì sao kết quả không trả lời đúng câu hỏi so sánh embedding? Đề xuất thay thế.

### Đáp án và hướng tự đối chiếu

**Bài 1.** Nguyên nhân có thể là domain vocabulary mới, tên riêng, spelling variants hoặc pretrained vector thiếu coverage. Kiểm tra OOV theo class/source/length; xem top OOV tokens; dùng FastText subword, mở rộng vectors từ corpus hợp lệ hoặc trainable UNK/domain embeddings.

**Bài 2.** Có thể overfit validation, seed variance, checkpoint selection, distribution shift, leakage/split mismatch hoặc validation tuning quá nhiều. Kiểm tra learning curves, per-class metrics, seeds và test protocol; chỉ dùng test một lần cho model selection đã khóa.

**Bài 3.** Ví dụ “river bank” và “bank loan”. Static vector của bank giống nhau trong cả hai câu; contextual encoder có thể dùng river/loan và các token lân cận để tạo biểu diễn khác. Đây là cơ chế kỳ vọng, cần kiểm tra bằng examples/metrics thực tế.

**Bài 4.** Search budget không cân bằng khiến model được tune nhiều có lợi thế. Định trước search space/budget, validation protocol và số seeds; báo cả compute/tuning cost.

**Bài 5.** Báo truncation rate, token counts, performance theo length bucket và vị trí thông tin bị cắt nếu phân tích được. So sánh max length 128/256 hoặc sliding-window aggregation, giữ test untouched và tính thêm latency/memory.

**Bài 6.** Đo latency p50/p95/p99, throughput, memory, cold start, hardware, batch size và end-to-end preprocessing. Xem service SLO, traffic, cost of errors và khả năng batch/quantize/distill; chọn theo Pareto trade-off thay vì macro-F1 đơn lẻ.

**Bài 7.** Không. S-Trainable và S-Frozen khác training regime; cải thiện chỉ chứng minh task adaptation giúp static vectors trong protocol này. Cần so với C-Frozen/C-Finetuned trên cùng splits, tuning budget và metrics.

**Bài 8.** Pretrained language mismatch làm cả hai representations không phù hợp input; kết quả phản ánh mismatch nhiều hơn embedding type. Dùng Vietnamese FastText và PhoBERT hoặc multilingual encoder phù hợp, tokenizer đúng, cùng dataset/splits và báo preprocessing.

## 18. Checklist hoàn thành dự án

### Dữ liệu

- [ ] Dataset source, license/terms và intended task được ghi.
- [ ] Label mapping và class distribution được kiểm tra.
- [ ] Train/validation/test tách đúng; test không dùng để tune.
- [ ] Duplicate, leakage, group/time structure được xem xét.
- [ ] Text length, OOV và truncation được đo.

### Mô hình và protocol

- [ ] Có majority và TF-IDF baseline.
- [ ] Có static pretrained embedding classifier.
- [ ] Có contextual pretrained classifier.
- [ ] Frozen và trainable/fine-tuned được tách thành experiments.
- [ ] Tokenizer, pooling, max length và pretrained revisions được ghi.
- [ ] Hyperparameters, seeds, epochs và tuning budget được lưu.

### Đánh giá

- [ ] Accuracy, macro-F1 và per-class metrics được báo.
- [ ] Confusion matrix và error buckets được phân tích.
- [ ] OOV/length/truncation slices có support.
- [ ] Latency, throughput, memory và model size được đo trên cùng điều kiện.
- [ ] Nhiều seeds/uncertainty được báo khi có thể.

### Báo cáo

- [ ] Bảng kết quả dùng số liệu thực, không dùng placeholder.
- [ ] Kết luận trả lời câu hỏi nghiên cứu và nêu trade-offs.
- [ ] Threats to validity và limitations được ghi.
- [ ] Code, config, data/model versions và môi trường có thể tái lập.
- [ ] Không suy rộng kết quả ngoài ngôn ngữ/domain/population đã đánh giá.

**Ghi nhớ:** Static embedding cung cấp vector token cố định, nhẹ và dễ triển khai; contextual embedding tạo biểu diễn phụ thuộc ngữ cảnh, thường giàu thông tin hơn nhưng tốn tài nguyên hơn. Muốn so sánh đúng, hãy tách frozen representation khỏi fine-tuning, dùng cùng dữ liệu và evaluation protocol, kiểm soát tokenizer/pooling/sequence length, đo OOV và error slices, đồng thời báo chất lượng cùng latency, memory và model size. Kết luận tốt phải giải thích cả lợi ích lẫn chi phí và chỉ áp dụng trong phạm vi đã đánh giá.
