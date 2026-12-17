# Tokenization, vocabulary, special token và xử lý từ ngoài từ điển

> **Chương:** Biểu diễn văn bản  
> **Module:** AI_DEEP_LEARNING — thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu thông qua kết quả thực nghiệm.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích vì sao mô hình học sâu cần chuyển văn bản thành chuỗi token ID trước khi tra embedding.
2. Phân biệt tokenization ở cấp từ, subword, ký tự và byte; hiểu ưu/nhược điểm của từng cách.
3. Mô tả quy trình xây vocabulary và nguyên lý cơ bản của BPE, WordPiece và Unigram.
4. Giải thích vai trò của vocabulary, token ID, embedding matrix và các special tokens.
5. Xử lý từ ngoài từ điển (OOV), từ hiếm, tên riêng, số, emoji và văn bản đa ngôn ngữ.
6. Áp dụng Unicode normalization, pre-tokenization, padding, truncation, attention mask và offset mapping đúng cách.
7. Dùng Python, Hugging Face Tokenizers/Transformers và PyTorch để token hóa, kiểm tra vocabulary và tạo embedding input.
8. Đánh giá tokenizer qua độ dài chuỗi, tỷ lệ OOV, khả năng giữ thông tin, chi phí embedding và độ phù hợp với dữ liệu triển khai.

## 1. Vì sao cần tokenization?

Mạng nơ-ron không trực tiếp xử lý chuỗi ký tự như con người đọc. Trước khi đưa văn bản vào embedding layer, pipeline thường chuyển văn bản thành các đơn vị rời rạc gọi là **token**, sau đó ánh xạ từng token thành một số nguyên gọi là **token ID**.

Ví dụ câu:

> Mô hình học sâu xử lý văn bản.

Một tokenizer ở cấp từ có thể tạo:

\[
[\text{Mô},\text{hình},\text{học},\text{sâu},\text{xử lý},\text{văn bản},\text{.}]
\]

Một tokenizer subword có thể chia các từ hiếm thành mảnh nhỏ hơn. Tokenizer byte-level biểu diễn văn bản thông qua byte, nên có thể bao phủ những ký tự Unicode chưa xuất hiện trong corpus huấn luyện.

Sau tokenization, chuỗi được ánh xạ:

\[
[t_1,t_2,\ldots,t_n]
\longrightarrow
[id_1,id_2,\ldots,id_n].
\]

Embedding layer tra từng ID trong ma trận:

\[
E\in\mathbb R^{V\times d},
\]

trong đó \(V\) là vocabulary size và \(d\) là embedding dimension. Kết quả là:

\[
X_{\mathrm{embed}}\in\mathbb R^{n\times d}.
\]

Tokenizer quyết định mô hình nhìn thấy văn bản ở đơn vị nào. Nếu cách chia token không phù hợp với ngôn ngữ hoặc miền dữ liệu, mô hình có thể phải xử lý chuỗi dài hơn, gặp nhiều token hiếm hoặc mất ranh giới có ý nghĩa.

### 1.1. Token không đồng nghĩa với từ

Một token có thể là:

- Một từ hoàn chỉnh.
- Một phần của từ (subword).
- Một ký tự.
- Một byte hoặc một nhóm byte.
- Một dấu câu.
- Một special token như **[CLS]**, **[SEP]** hoặc **[PAD]**.

Do đó, không nên mặc định một token tương ứng một từ. Trong nhiều mô hình ngôn ngữ hiện đại, một từ có thể tạo ra nhiều token; ngược lại, một token có thể chứa khoảng trắng hoặc dấu câu gắn với từ kế tiếp tùy quy ước tokenizer.

### 1.2. Tokenization là một phần của kiến trúc dữ liệu

Tokenization ảnh hưởng đến:

- Số bước mô hình phải xử lý cho cùng một văn bản.
- Kích thước embedding và output vocabulary.
- Khả năng biểu diễn từ mới và tên riêng.
- Ranh giới giữa từ, câu, code và số.
- Cách căn chỉnh nhãn token-level với văn bản gốc.
- Độ dài ngữ cảnh mà mô hình có thể tiếp nhận.
- Chi phí attention, bộ nhớ và tốc độ suy luận.

Vì vậy, tokenizer cần được xem là một thành phần của hệ thống học sâu, được version hóa cùng model và preprocessing.

## 2. Từ văn bản thô đến token ID

Một pipeline tokenization thường có các bước:

1. **Decode:** đọc dữ liệu theo encoding phù hợp, thường là UTF-8.
2. **Normalization:** chuẩn hóa Unicode, khoảng trắng, chữ hoa/thường hoặc một số dạng ký tự theo chính sách.
3. **Pre-tokenization:** tách văn bản thành các đoạn ban đầu như từ, dấu câu hoặc nhóm ký tự.
4. **Subword segmentation:** chia các đoạn thành token theo vocabulary và thuật toán đã học.
5. **Special token insertion:** thêm token đánh dấu đầu/cuối, phân tách câu hoặc tác vụ nếu kiến trúc yêu cầu.
6. **ID mapping:** ánh xạ token sang số nguyên theo vocabulary cố định.
7. **Truncation/padding:** điều chỉnh độ dài chuỗi theo batch hoặc context window.
8. **Mask/alignment:** tạo attention mask, special-token mask và offset mapping khi cần.

~~~mermaid
flowchart TD
    A["Raw text / UTF-8"] --> B["Unicode normalization"]
    B --> C["Pre-tokenization"]
    C --> D["Word / subword / byte segmentation"]
    D --> E["Token sequence"]
    E --> F["Add special tokens"]
    F --> G["Vocabulary lookup"]
    G --> H["Token IDs"]
    H --> I["Truncation / padding"]
    I --> J["Input IDs + masks"]
    J --> K["Embedding layer"]
~~~

Không phải tokenizer nào cũng triển khai các bước đúng theo thứ tự hoặc có đầy đủ tất cả bước. Một số tokenizer byte-level gộp pre-tokenization và byte encoding; SentencePiece có thể học trực tiếp trên chuỗi đã chuẩn hóa. Khi dùng pretrained model, phải dùng đúng tokenizer đi kèm checkpoint.

## 3. Pre-tokenization và chuẩn hóa Unicode

### 3.1. Decode và encoding

Văn bản đa ngôn ngữ thường được lưu bằng UTF-8. Một ký tự nhìn thấy trên màn hình có thể được mã hóa bằng nhiều byte. Không được coi từng byte UTF-8 là một ký tự Unicode.

Ví dụ, chữ tiếng Việt có dấu có thể gồm nhiều byte. Nếu đọc file bằng encoding sai, văn bản có thể thành chuỗi mojibake; tokenizer sau đó chỉ có thể mã hóa dữ liệu đã hỏng.

Hãy xác định encoding ở bước đọc file và kiểm tra một số chuỗi có dấu trước khi xây vocabulary.

### 3.2. Unicode normalization

Một ký tự có dấu có thể được biểu diễn theo dạng dựng sẵn (composed) hoặc dạng ký tự cơ sở cộng dấu kết hợp (decomposed). Hai chuỗi có thể trông giống nhau nhưng có mã Unicode khác nhau.

Hai dạng thường gặp:

- **NFC:** chuẩn hóa về dạng canonical composition khi có thể.
- **NFD:** phân rã thành ký tự cơ sở và dấu kết hợp.

Ngoài ra:
- **NFKC/NFKD** áp dụng cả compatibility normalization; có thể gộp một số ký tự tương thích về dạng chuẩn chung.
- NFKC có thể thay đổi cách biểu diễn ký tự full-width, ligature hoặc một số ký hiệu; không nên dùng tùy tiện nếu khác biệt đó có ý nghĩa nghiệp vụ.

Ví dụ Python:

~~~python
import unicodedata

text_a = "café"
text_b = "cafe\u0301"

print(text_a == text_b)  # Có thể False do chuỗi mã khác nhau.
print(
    unicodedata.normalize("NFC", text_a)
    == unicodedata.normalize("NFC", text_b)
)  # True

normalized = unicodedata.normalize("NFC", text_b)
print(normalized)
~~~

Với tiếng Việt, NFC thường là lựa chọn hợp lý để giảm khác biệt do cách mã hóa dấu. Tuy nhiên, phải áp dụng nhất quán cho train, validation, test và inference; không thay đổi normalization sau khi tokenizer đã được huấn luyện nếu chưa đánh giá lại.

### 3.3. Lowercase và case folding

Chuyển chữ thường giúp giảm số dạng từ khác nhau, nhưng có thể làm mất thông tin:

- Tên riêng và chữ đầu câu.
- Mã sản phẩm phân biệt hoa/thường.
- Acronym như CPU, GPU, API.
- Ký hiệu trong code.
- Một số ngôn ngữ có quy tắc chuyển chữ đặc biệt.

Với mô hình cased, giữ nguyên hoa/thường. Với mô hình uncased, dùng đúng quy trình của tokenizer gốc. Không tự lowercase dữ liệu đầu vào cho checkpoint được huấn luyện theo tokenizer cased.

### 3.4. Pre-tokenization

Pre-tokenizer chia văn bản thành các đoạn trước khi thuật toán subword xử lý. Một số chiến lược:

- Tách theo khoảng trắng.
- Tách dấu câu thành token riêng.
- Tách chữ và số.
- Giữ dấu câu gắn với từ.
- Byte-level pre-tokenization.
- Không tách theo từ, để mô hình subword học cả ranh giới khoảng trắng.

Pre-tokenization là quyết định quan trọng. Nếu nó tách sai một đơn vị, thuật toán subword phía sau có thể không có cơ hội ghép lại theo cách mong muốn.

### 3.5. Đặc thù tiếng Việt

Tiếng Việt dùng dấu cách để phân tách âm tiết, nhưng ranh giới âm tiết không luôn trùng với ranh giới từ vựng. Ví dụ, một từ nhiều âm tiết như “học sinh” gồm hai đơn vị cách nhau bằng dấu cách; tokenizer whitespace sẽ tạo hai token, nhưng điều đó không có nghĩa nó đã thực hiện word segmentation theo nghĩa ngôn ngữ học.

Cần phân biệt:

- **Whitespace tokenization:** tách theo khoảng trắng.
- **Word segmentation:** nhận diện đơn vị từ vựng, có thể gồm nhiều âm tiết.
- **Subword tokenization:** chia chuỗi thành đơn vị thống kê được học từ corpus.

Với tiếng Việt, tokenizer subword thường giảm phụ thuộc vào một bộ tách từ riêng, nhưng không đảm bảo mọi subword đều tương ứng đơn vị ngôn ngữ có nghĩa. Nếu tác vụ cần đặc trưng từ vựng, có thể thử tokenizer có word segmentation và so sánh bằng thực nghiệm.

### 3.6. Số, dấu câu, URL và code

Các chuỗi như:

- **2026-12-15**
- **3.14159**
- **user@example.com**
- **https://example.org/path?a=1**
- **torch.nn.Conv2d**
- **C++**, **v1.2.0**

có thể bị chia thành nhiều token. Đây không nhất thiết là lỗi: mô hình có thể học từ các thành phần. Nhưng nếu định danh hoặc số liệu cần được giữ nguyên, cần kiểm tra tokenizer có làm biến đổi hoặc bỏ dấu phân cách hay không.

Không nên chuẩn hóa mọi số thành cùng một token nếu tác vụ dự báo, trích xuất hoặc tính toán cần giữ giá trị số. Với code, giữ nguyên ký tự và khoảng trắng có thể rất quan trọng.

## 4. Tokenization ở cấp từ (word-level)

Word-level tokenizer xem mỗi từ là một đơn vị vocabulary. Một cách đơn giản là tách theo khoảng trắng:

~~~python
text = "Mô hình học sâu xử lý văn bản."
tokens = text.split()
print(tokens)
~~~

Đầu ra:

~~~text
['Mô', 'hình', 'học', 'sâu', 'xử', 'lý', 'văn', 'bản.']
~~~

Cách này đơn giản nhưng dấu chấm vẫn gắn với “bản.”. Có thể viết pre-tokenizer tách punctuation riêng, nhưng quy tắc cần phù hợp dữ liệu.

### 4.1. Xây vocabulary từ corpus

Một vocabulary word-level thường được tạo bằng cách đếm tần suất token trong tập huấn luyện:

\[
\operatorname{count}(w)=
\sum_{x\in\mathcal D_{\mathrm{train}}}
\operatorname{freq}(w,x).
\]

Giữ các token có tần suất đủ lớn hoặc lấy top-V token. Các từ hiếm có thể bị đưa vào một token chung **[UNK]**.

Ví dụ:

~~~python
from collections import Counter

corpus = [
    "mô hình học sâu",
    "mô hình xử lý ảnh",
    "học sâu xử lý văn bản",
]

counter = Counter(
    token
    for sentence in corpus
    for token in sentence.split()
)

special_tokens = ["[PAD]", "[UNK]", "[BOS]", "[EOS]"]
vocabulary = list(special_tokens)

for token, frequency in counter.most_common():
    if frequency >= 1 and token not in vocabulary:
        vocabulary.append(token)

token_to_id = {token: idx for idx, token in enumerate(vocabulary)}
id_to_token = {idx: token for token, idx in token_to_id.items()}

print(token_to_id)
~~~

Trong dự án thật, vocabulary chỉ được xây từ corpus được phép dùng cho bước phát triển/huấn luyện. Nếu mục tiêu đánh giá tổng quát hóa trên test, không dùng test để chọn token theo tần suất hoặc tối ưu vocabulary.

### 4.2. Encode và decode với UNK

~~~python
def encode_word_level(text, token_to_id):
    unk_id = token_to_id["[UNK]"]
    return [
        token_to_id.get(token, unk_id)
        for token in text.split()
    ]

def decode_word_level(ids, id_to_token):
    return " ".join(id_to_token[int(idx)] for idx in ids)

ids = encode_word_level("mô hình mới", token_to_id)
print(ids)
print(decode_word_level(ids, id_to_token))
~~~

Từ “mới” có thể không nằm trong vocabulary nên được ánh xạ thành **[UNK]**. Khi decode, mô hình chỉ khôi phục được UNK, không thể biết từ gốc là gì.

### 4.3. Ưu và nhược điểm word-level

**Ưu điểm:**
- Token dễ đọc và thường gần với đơn vị từ.
- Chuỗi token có thể ngắn.
- Dễ giải thích và xây baseline.
- Phù hợp một số bài toán có vocabulary ổn định.

**Nhược điểm:**
- Vocabulary tăng rất lớn khi corpus đa dạng.
- Từ hiếm và tên riêng dễ trở thành OOV.
- Biến thể chính tả tạo nhiều mục riêng.
- Ngôn ngữ biến hình hoặc ghép từ có thể sinh nhiều dạng.
- Khó xử lý code, URL, số và từ mới nếu không có fallback.

Word-level thường hữu ích làm baseline hoặc trong miền dữ liệu có từ vựng kiểm soát, nhưng ít linh hoạt cho hệ thống đa miền và đa ngôn ngữ.

## 5. Tokenization ở cấp ký tự và byte

### 5.1. Character-level

Character-level tokenizer chia văn bản thành ký tự Unicode. Ví dụ:

\[
\text{“mèo”}\rightarrow[\text{m},\text{è},\text{o}].
\]

Ưu điểm:
- Gần như không có OOV nếu vocabulary bao phủ ký tự Unicode cần thiết hoặc có fallback.
- Giữ khả năng tạo từ chưa từng thấy bằng cách ghép ký tự.
- Vocabulary thường nhỏ hơn word-level.

Nhược điểm:
- Chuỗi dài hơn đáng kể.
- Mô hình phải học cách kết hợp ký tự thành từ và cấu trúc cao hơn.
- Các phụ thuộc xa hơn trên chuỗi ký tự làm tăng chi phí attention.
- Xử lý dấu kết hợp Unicode cần chuẩn hóa nhất quán.

### 5.2. Byte-level

UTF-8 mã hóa ký tự thành một hoặc nhiều byte. Byte-level tokenizer có thể biểu diễn mọi văn bản Unicode hợp lệ bằng bảng byte hữu hạn, thường gồm 256 giá trị byte cơ bản.

Ưu điểm:
- Có thể biểu diễn văn bản mới mà không cần UNK cho ký tự ngoài bảng.
- Phù hợp văn bản đa ngôn ngữ, code, URL và chuỗi lạ.
- Không cần vocabulary chứa mọi ký tự Unicode có thể xuất hiện.

Nhược điểm:
- Một ký tự có thể thành nhiều byte token.
- Chuỗi có thể dài hơn so với subword.
- Mô hình phải học cấu trúc ở cấp byte.
- Offset và decode cần tuân thủ quy tắc byte/Unicode.

Byte-level BPE kết hợp byte alphabet với các phép merge để ghép những chuỗi byte thường gặp thành token dài hơn.

### 5.3. So sánh các đơn vị

| Cấp token | Đơn vị | Vocabulary | Rủi ro chính |
|---|---|---:|---|
| Word | Từ | Rất lớn | OOV cao với từ hiếm |
| Subword | Mảnh từ | Trung bình | Một từ có thể bị chia thành nhiều mảnh |
| Character | Ký tự | Nhỏ hơn word-level | Chuỗi dài |
| Byte | Byte/nhóm byte | Alphabet cơ bản nhỏ | Chuỗi rất dài nếu không merge |

Không có cấp token tối ưu cho mọi ngôn ngữ. Subword thường là một điểm cân bằng giữa độ dài chuỗi và khả năng xử lý từ mới.

## 6. Subword tokenization

Subword tokenizer chia từ hiếm thành các mảnh nhỏ hơn, trong khi giữ nguyên các từ phổ biến nếu chúng thường xuất hiện. Mục tiêu là giới hạn vocabulary mà vẫn biểu diễn được nhiều dạng từ.

Ví dụ minh họa, một từ mới có thể được chia thành:

\[
\text{“unhappiness”}
\rightarrow
[\text{“un”},\text{“happi”},\text{“ness”}].
\]

Các mảnh thực tế phụ thuộc tokenizer và vocabulary; không được giả định mọi tokenizer đều chia theo hình thái học hoặc tạo ra subword có nghĩa.

### 6.1. Vì sao subword giảm OOV?

Giả sử vocabulary không có từ “microservice”. Word-level có thể ánh xạ toàn từ thành **[UNK]**. Subword tokenizer có thể ghép các mảnh đã biết như “micro”, “service” hoặc các phần nhỏ hơn để biểu diễn từ đó.

Nhờ vậy, mô hình vẫn nhận được một chuỗi token có thông tin thay vì mất toàn bộ từ. Tuy nhiên, nếu chuỗi chứa ký tự không được tokenizer hỗ trợ, vẫn có thể xảy ra UNK trừ khi tokenizer dùng byte fallback hoặc cơ chế tương đương.

### 6.2. Trade-off của subword

- Vocabulary lớn hơn: nhiều từ phổ biến có thể giữ nguyên, chuỗi ngắn hơn nhưng embedding/output head lớn hơn.
- Vocabulary nhỏ hơn: embedding gọn hơn nhưng từ bị chia thành nhiều token, chuỗi dài hơn.
- Merge quá mạnh: tokenizer có thể học các chuỗi hiếm hoặc phụ thuộc miền, giảm khả năng tái sử dụng mảnh.
- Merge quá ít: mô hình phải học từ ở mức quá nhỏ và chi phí chuỗi tăng.

Chọn vocabulary size cần xét cả chất lượng, độ dài token, coverage và chi phí mô hình.

## 7. Byte Pair Encoding (BPE)

BPE là một phương pháp xây vocabulary subword bằng cách lặp lại việc ghép cặp đơn vị xuất hiện thường xuyên.

### 7.1. Ý tưởng thuật toán

Một quy trình BPE đơn giản:

1. Khởi tạo từ các ký tự hoặc byte cơ sở.
2. Biểu diễn corpus thành chuỗi các đơn vị cơ sở.
3. Đếm các cặp đơn vị liền kề.
4. Chọn cặp có tần suất cao nhất theo quy tắc tie-break.
5. Ghép cặp đó thành một token mới.
6. Cập nhật corpus và lặp đến khi đạt vocabulary size hoặc số merge mong muốn.

Ví dụ corpus:

- l o w
- l o w e r
- n e w e s t
- w i d e s t

Nếu cặp e-s xuất hiện nhiều, thuật toán có thể tạo token es. Các bước tiếp theo có thể ghép est, low hoặc đơn vị khác tùy tần suất.

Đây chỉ là minh họa. BPE thực tế có thể dùng word frequency, end-of-word markers, byte-level alphabet và cách xử lý khoảng trắng khác nhau.

### 7.2. BPE inference

Khi token hóa văn bản mới, tokenizer áp dụng danh sách merge đã học theo thứ tự ưu tiên. Nó không học lại merge từ câu đang suy luận.

Điều này giúp vocabulary và token IDs ổn định. Cùng một tokenizer version và cùng normalization phải tạo ra cùng chuỗi token cho cùng input.

### 7.3. Ưu và nhược điểm BPE

**Ưu điểm:**
- Cách xây vocabulary tương đối trực quan.
- Có thể biểu diễn từ mới bằng các mảnh đã biết.
- Điều chỉnh vocabulary size qua số merge.
- Byte-level BPE có thể bao phủ mọi chuỗi byte.

**Nhược điểm:**
- Greedy merge theo tần suất không nhất thiết tối ưu trực tiếp task objective.
- Kết quả phụ thuộc corpus và pre-tokenization.
- Tokenization của từ có thể không phản ánh hình thái học.
- Từ hiếm có thể tạo chuỗi subword dài.

### 7.4. BPE không chỉ đơn giản là tách theo tần suất từ

BPE đếm các cặp đơn vị liền kề trong quá trình merge, không chỉ giữ top các từ phổ biến. Một token mới có thể xuất hiện từ việc ghép các mảnh có tần suất cao dù bản thân chuỗi đó chưa từng được lưu như một từ độc lập trong vocabulary word-level.

## 8. WordPiece

WordPiece cũng tạo vocabulary subword, nhưng tiêu chí chọn/đánh giá các đơn vị ghép khác BPE. Một cách giải thích thường gặp là WordPiece ưu tiên đơn vị giúp tăng likelihood của dữ liệu theo mô hình/nguyên tắc huấn luyện, thay vì chỉ chọn cặp có count cao nhất.

### 8.1. Tokenization khi inference

WordPiece thường dùng chiến lược tìm mảnh dài nhất có trong vocabulary theo từng vị trí, với ký hiệu continuation như **##** trong một số tokenizer BERT.

Ví dụ minh họa:

\[
\text{“playing”}\rightarrow[\text{“play”},\text{“##ing”}].
\]

Nếu không thể phân rã toàn từ theo vocabulary, một số WordPiece tokenizer trả **[UNK]** cho toàn từ đó. Hành vi cụ thể phụ thuộc tokenizer implementation và cấu hình.

### 8.2. Vai trò continuation marker

Ký hiệu như **##** cho biết subword tiếp tục từ trước, không phải bắt đầu một từ mới. Nó giúp tokenizer phân biệt mảnh đầu từ và mảnh ở giữa/cuối từ.

Khi decode, continuation marker được xử lý theo quy tắc tokenizer; không nên tự ghép token bằng cách nối chuỗi thô nếu chưa hiểu decoder.

### 8.3. WordPiece và BPE

| Khía cạnh | BPE | WordPiece |
|---|---|---|
| Cách xây vocabulary | Ghép cặp theo tần suất/merge priority | Tiêu chí dựa trên cải thiện likelihood theo biến thể |
| Inference | Áp dụng merge ranks | Thường greedy longest-match |
| Continuation marker | Tùy implementation | Thường có marker như ## |
| OOV | Phụ thuộc alphabet/byte fallback | Có thể trả UNK cho toàn từ |
| Hệ sinh thái | Byte-level BPE phổ biến ở nhiều decoder-only LM | Dùng trong một số tokenizer kiểu BERT |

Không nên dùng bảng này để suy ra mọi implementation hiện đại đều giống hệt nhau; phải kiểm tra tokenizer cụ thể của checkpoint.

## 9. Unigram Language Model và SentencePiece

Unigram tokenizer bắt đầu từ một tập ứng viên subword lớn, sau đó loại bỏ dần những token ít hữu ích theo một tiêu chí xác suất/likelihood. Nó mô hình hóa xác suất phân đoạn và có thể chọn chuỗi token có xác suất cao nhất.

### 9.1. Ý tưởng Unigram

Giả sử văn bản có nhiều cách phân đoạn:

\[
x=(t_1,t_2,\ldots,t_m).
\]

Một mô hình Unigram gán xác suất cho token và tính xác suất phân đoạn theo tích các xác suất token (hoặc tổng log-probability). Thuật toán tìm phân đoạn có điểm phù hợp cao nhất theo mô hình đã học.

Trong huấn luyện, vocabulary ứng viên được cắt tỉa dần nếu việc loại token làm giảm likelihood ít. Điều này khác với BPE, vốn xây vocabulary bằng cách thêm merge từng bước.

### 9.2. SentencePiece

SentencePiece là một thư viện/tokenizer framework phổ biến hỗ trợ các mô hình như Unigram và BPE. Một đặc điểm hữu ích là nó có thể làm việc trực tiếp trên chuỗi thô đã chuẩn hóa mà không yêu cầu một pre-tokenizer theo từ cố định.

SentencePiece thường biểu diễn khoảng trắng bằng marker đặc biệt như ▁, giúp tái tạo ranh giới từ khi decode. Cách hiển thị token phụ thuộc model và cấu hình.

### 9.3. So sánh BPE, WordPiece và Unigram

| Thuật toán | Xây vocabulary | Inference phổ biến | Đặc điểm |
|---|---|---|---|
| BPE | Lặp merge cặp | Áp dụng merge ranks | Dễ hình dung, phổ biến trong byte-level BPE |
| WordPiece | Tối ưu tiêu chí likelihood/score theo biến thể | Greedy longest-match | Có thể có continuation marker |
| Unigram | Cắt tỉa vocabulary ứng viên | Tìm phân đoạn xác suất cao | Có thể biểu diễn nhiều phân đoạn ứng viên |

Các thuật toán có thể cho tokenization khác nhau dù cùng vocabulary size. Chất lượng phụ thuộc corpus, normalization, pre-tokenization, vocabulary size và mục tiêu tác vụ.

## 10. Vocabulary và token ID

### 10.1. Vocabulary là ánh xạ hai chiều

Vocabulary thường gồm:

\[
\mathcal V=\{t_0,t_1,\ldots,t_{V-1}\}.
\]

Mỗi token có một ID nguyên duy nhất:

\[
\operatorname{id}:\mathcal V\rightarrow\{0,\ldots,V-1\}.
\]

Ví dụ:

| Token | ID minh họa |
|---|---:|
| [PAD] | 0 |
| [UNK] | 1 |
| [BOS] | 2 |
| [EOS] | 3 |
| mô | 4 |
| hình | 5 |
| học | 6 |

ID chỉ là chỉ số tra cứu, không mang ý nghĩa thứ tự hoặc khoảng cách ngữ nghĩa. ID 20 không “gần nghĩa” với ID 21.

### 10.2. Token ID phải ổn định

Model embedding được học theo ID. Nếu thay vocabulary hoặc đổi thứ tự ID nhưng vẫn dùng embedding cũ, mỗi hàng embedding sẽ bị gán sang token khác và mô hình mất ý nghĩa đã học.

Vì vậy, cần version hóa:

- File vocabulary/merges hoặc tokenizer model.
- Normalization/pre-tokenizer configuration.
- Special tokens và IDs.
- Library version.
- Model checkpoint tương ứng.
- Revision/commit của pretrained tokenizer nếu tải từ hub.

Không tự xây lại vocabulary khi tiếp tục fine-tune pretrained model, trừ khi thực hiện một quy trình mở rộng vocabulary có chủ đích và điều chỉnh embedding tương ứng.

### 10.3. Kích thước embedding và vocabulary

Embedding matrix có \(V\times d\) tham số. Nếu vocabulary tăng từ 32.000 lên 64.000 với \(d=1.024\), số tham số embedding tăng thêm:

\[
(64.000-32.000)\times1.024
=32.768.000.
\]

Nếu language model dùng output projection riêng từ hidden size về vocabulary, output head cũng có thể có số tham số tỷ lệ với \(Vd\). Một số kiến trúc tie input embedding và output weights, nên không phải lúc nào cũng cộng hai ma trận độc lập.

### 10.4. Vocabulary size và độ dài chuỗi

Vocabulary lớn thường giúp một số từ/chuỗi phổ biến được biểu diễn bằng ít token hơn, nhưng tăng kích thước embedding và output logits. Vocabulary nhỏ làm embedding gọn hơn nhưng có thể tạo chuỗi dài hơn.

Với self-attention dense tiêu chuẩn, chi phí attention theo sequence length thường tăng xấp xỉ bậc hai theo \(n\) trong thành phần attention matrix. Vì vậy, tokenizer tạo chuỗi dài hơn có thể làm tăng đáng kể compute và memory dù vocabulary nhỏ.

## 11. Special tokens

Special tokens là các ID có vai trò cấu trúc hoặc điều khiển trong pipeline. Chúng thường được dành riêng trong vocabulary và không được xem như từ thông thường.

### 11.1. Các special tokens thường gặp

| Token | Vai trò phổ biến | Lưu ý |
|---|---|---|
| [PAD] | Đệm chuỗi ngắn cho batch | Cần attention mask để bỏ qua vị trí đệm |
| [UNK] | Đại diện token không thể biểu diễn | Không cần nếu tokenizer có fallback đầy đủ |
| [BOS] | Đánh dấu bắt đầu chuỗi | Không phải model nào cũng dùng |
| [EOS] | Đánh dấu kết thúc chuỗi | Có thể là token dừng sinh |
| [CLS] | Biểu diễn đầu vào cho classification trong một số model | Ý nghĩa phụ thuộc pretraining/task |
| [SEP] | Phân tách câu/segment | Cách dùng tùy kiến trúc |
| [MASK] | Vị trí bị che trong masked language modeling | Không phải token sinh tự do trong mọi model |
| [SPEAKER] | Đánh dấu người nói trong một số dữ liệu hội thoại | Có thể dùng ID/token riêng |
| [TURN] | Đánh dấu ranh giới lượt hội thoại trong một số format | Không phải chuẩn chung |

Các tên trong bảng là ví dụ phổ biến; model thực tế có thể dùng token dạng khác, ID khác hoặc không có token đó. Không tự thêm [CLS]/[SEP] vào tokenizer của một decoder-only model nếu kiến trúc không yêu cầu.

### 11.2. BOS và EOS

- BOS báo hiệu điểm bắt đầu nếu mô hình được huấn luyện với token đó.
- EOS báo hiệu kết thúc chuỗi hoặc lượt sinh.

Trong causal language modeling, target thường là chuỗi token dịch một bước so với input; mô hình học dự đoán token kế tiếp, bao gồm EOS nếu dữ liệu được định dạng như vậy.

### 11.3. PAD và attention mask

Padding giúp ghép các chuỗi có độ dài khác nhau thành tensor hình chữ nhật. Attention mask thường có:

- 1 ở vị trí token thật.
- 0 ở vị trí padding.

Ví dụ:

~~~text
input_ids:      [101, 205, 330, 102,   0,   0]
attention_mask: [  1,   1,   1,   1,   0,   0]
~~~

ID 0 chỉ là ví dụ. Không được giả định PAD luôn có ID 0; phải đọc pad_token_id từ tokenizer.

Một số tokenizer/model dùng chung EOS và PAD ID. Khi đó attention mask vẫn cần phân biệt token EOS thật với vị trí padding dựa trên vị trí/length; không suy luận mask chỉ bằng phép so sánh ID nếu hai vai trò dùng chung ID.

### 11.4. Special tokens không phải text string thông thường

Tokenizer thường nhận diện special token đã đăng ký như một đơn vị nguyên tử, ngay cả khi nội dung chuỗi giống cách viết đó. Nếu người dùng nhập văn bản chứa literal [PAD], cách xử lý phụ thuộc tokenizer và added-token configuration.

Với dữ liệu có thể chứa chuỗi giống special token, cần xác định liệu nó là ký hiệu cấu trúc hay văn bản literal để tránh biến đổi ngoài ý muốn.

### 11.5. Thêm special tokens vào tokenizer

Khi mở rộng tokenizer:

~~~python
from transformers import AutoTokenizer

tokenizer = AutoTokenizer.from_pretrained("your-model-checkpoint")

num_added = tokenizer.add_special_tokens({
    "additional_special_tokens": ["[DOMAIN_A]", "[DOMAIN_B]"]
})

print("added:", num_added)
print("vocabulary size:", len(tokenizer))
~~~

Nếu tokenizer được dùng với model đã có embedding, cần mở rộng embedding matrix tương ứng:

~~~python
# model là model tương thích với tokenizer vừa cập nhật.
model.resize_token_embeddings(len(tokenizer))
~~~

Các hàng embedding mới thường được khởi tạo mới theo quy tắc framework. Cần fine-tune để mô hình học ý nghĩa token mới. Nếu chỉ thêm token vào tokenizer mà không resize model, token ID mới có thể vượt giới hạn embedding index và gây lỗi.

## 12. Xử lý từ ngoài từ điển (OOV)

OOV (out-of-vocabulary) là token/chuỗi mà tokenizer word-level không tìm thấy trong vocabulary. Các chiến lược phổ biến:

### 12.1. Dùng UNK

Ánh xạ mọi từ ngoài vocabulary thành một token chung:

\[
w\notin\mathcal V\Rightarrow \operatorname{id}(w)=\operatorname{id}([UNK]).
\]

Ưu điểm là đơn giản và giữ sequence length ngắn. Nhược điểm là mất thông tin riêng của từ mới. Nhiều tên riêng khác nhau đều trở thành cùng một vector UNK.

### 12.2. Subword decomposition

Chia từ chưa thấy thành các mảnh đã có trong vocabulary. Ví dụ minh họa:

\[
\text{“deep-learning-tools”}
\rightarrow
[\text{“deep”},\text{“-”},\text{“learning”},\text{“-”},\text{“tools”}].
\]

Mô hình có thể kết hợp biểu diễn các mảnh để hiểu một phần cấu trúc của từ mới. Nhưng cách chia cụ thể phụ thuộc tokenizer; không đảm bảo các mảnh có nghĩa độc lập.

### 12.3. Character/byte fallback

Nếu tokenizer có byte fallback, một token không biểu diễn được có thể được phân rã thành các token byte. Cách này tăng coverage và tránh mất toàn bộ chuỗi thành UNK.

Trade-off là chuỗi token có thể dài hơn, đặc biệt với ký tự hiếm hoặc văn bản đa byte.

### 12.4. Hashing trick

Một số pipeline dùng hash để ánh xạ token bất kỳ vào một số bucket cố định:

\[
id(w)=h(w)\bmod B.
\]

Ưu điểm:
- Vocabulary cố định.
- Không cần lưu mọi từ.
- Có thể xử lý token mới mà không cần UNK.

Nhược điểm:
- Có collision: hai từ khác nhau có thể dùng cùng ID.
- Không có biểu diễn subword tự nhiên.
- Khó diễn giải token ID.
- Chất lượng phụ thuộc số bucket và hash.

Hashing trick thường phù hợp feature hashing hoặc một số hệ thống tài nguyên hạn chế; không thay thế mặc định cho tokenizer subword trong mọi language model.

### 12.5. Cách chọn chiến lược OOV

| Dữ liệu/tác vụ | Chiến lược nên cân nhắc |
|---|---|
| Vocabulary đóng, ít từ mới | Word-level + UNK có thể đủ |
| Văn bản tự nhiên đa miền | Subword BPE/WordPiece/Unigram |
| Code, URL, chuỗi định danh | Byte-level hoặc tokenizer giữ ký tự tốt |
| Đa ngôn ngữ, script hiếm | Subword đa ngôn ngữ có byte fallback |
| Tín hiệu ký tự quan trọng | Character/subword kết hợp |
| Feature hashing cho hệ thống nhẹ | Hash buckets, chấp nhận collision |

Không có chiến lược nào loại bỏ mọi vấn đề OOV. Hãy đo unknown rate, token fertility và chất lượng trên dữ liệu có từ hiếm/tên riêng.

## 13. Padding, truncation và attention mask

### 13.1. Padding

Khi batch có các chuỗi độ dài khác nhau, padding thêm PAD token để đưa về cùng length. Có thể padding đến:

- Độ dài lớn nhất trong batch.
- Một max length cố định.
- Bội số phù hợp phần cứng (ví dụ multiple of 8).

Dynamic padding theo batch thường giảm số vị trí đệm so với padding mọi mẫu đến max context length.

### 13.2. Truncation

Nếu chuỗi dài hơn giới hạn, truncation loại bớt token. Đây là quyết định có thể làm mất thông tin quan trọng.

Các chiến lược:
- Truncate từ cuối.
- Truncate từ đầu.
- Giữ phần đầu và cuối.
- Sliding window/chunking có overlap.
- Chia theo câu/đoạn hoặc cấu trúc tài liệu.
- Dùng model/context window dài hơn.

Không mặc định giữ 512 token đầu là hợp lý cho mọi tác vụ. Với phân loại văn bản, thông tin quan trọng có thể nằm ở cuối; với tài liệu dài, cần chunking hoặc hierarchical aggregation.

### 13.3. Attention mask

Attention mask ngăn mô hình sử dụng padding positions theo quy ước kiến trúc. Cần phân biệt:
- **Padding mask:** token nào là dữ liệu thật.
- **Causal mask:** token ở vị trí hiện tại không được nhìn token tương lai.
- **Special-token mask:** đánh dấu vị trí special tokens.
- **Loss mask:** vị trí nào đóng góp vào objective.

Các mask có mục đích khác nhau và không thể thay thế cho nhau.

### 13.4. Truncation và nhãn token-level

Trong NER hoặc sequence labeling, khi truncate input phải truncate nhãn tương ứng. Nếu một từ bị chia thành nhiều subword, cần quy tắc ánh xạ nhãn:
- Chỉ gán nhãn cho subword đầu tiên, các subword sau dùng ignore label.
- Gán nhãn tương ứng cho mọi subword.
- Dự đoán subword rồi ghép về từ khi đánh giá.

Không được cắt input và labels độc lập vì sẽ làm lệch vị trí.

## 14. Tokenization trong các tác vụ khác nhau

### 14.1. Text classification

Chuỗi token được thêm special tokens theo model, padding/truncate và đưa vào encoder. Có thể dùng pooled output hoặc hidden state của token đặc biệt nếu kiến trúc được huấn luyện theo cách đó.

Metric đánh giá theo nhãn tác vụ; tokenizer ảnh hưởng sequence length và cách biểu diễn từ hiếm.

### 14.2. Language modeling

Causal LM học dự đoán token kế tiếp. Nếu chuỗi token là:

\[
[x_1,x_2,\ldots,x_T],
\]

input thường là:

\[
[x_1,\ldots,x_{T-1}],
\]

và target là:

\[
[x_2,\ldots,x_T].
\]

Một số framework nhận input và labels cùng chuỗi rồi tự shift loss. Cần đọc API model để tránh shift hai lần.

EOS và cách nối document ảnh hưởng ranh giới mẫu. Nếu nối nhiều tài liệu, cần quy tắc separator/EOS để mô hình học đúng cấu trúc.

### 14.3. Named Entity Recognition (NER)

NER cần ánh xạ nhãn từ-level sang subword. Ví dụ từ “Nguyễn” có thể bị tách thành nhiều subword. Cần xác định:
- Gán B-PER cho subword đầu.
- Subword tiếp theo nhận I-PER hay ignore.
- Khi decode, gộp token thành từ và đánh giá span ở cấp entity.

Nếu đánh giá token-level trong khi sản phẩm cần entity-level, metric có thể không phản ánh đúng chất lượng.

### 14.4. Retrieval và search

Tokenizer ảnh hưởng độ dài query/document và biểu diễn từ hiếm. Với retrieval đa ngôn ngữ, cần kiểm tra tên riêng, mã sản phẩm và thuật ngữ chuyên ngành có bị chia quá nhỏ hay không.

Nếu tokenizer của query encoder và document encoder khác nhau, cần bảo đảm kiến trúc được huấn luyện cho sự khác biệt đó; không tự ý thay tokenizer một bên.

### 14.5. Code và dữ liệu có cấu trúc

Code cần giữ indentation, dấu ngoặc, toán tử, tên biến và ký tự đặc biệt. Tokenizer dành cho ngôn ngữ tự nhiên có thể chia code thành nhiều mảnh không thuận lợi. Với code model, dùng tokenizer được huấn luyện trên code hoặc đánh giá riêng token coverage và sequence length.

## 15. Thực hành Python: xây tokenizer từ điển đơn giản

Đoạn mã này minh họa word-level vocabulary với UNK/PAD. Nó không thay thế BPE/WordPiece/Unigram và chỉ dùng để hiểu ID mapping.

~~~python
import re
import unicodedata
from collections import Counter

def normalize_text(text):
    text = unicodedata.normalize("NFC", text)
    return text.strip()

def simple_pre_tokenize(text):
    text = normalize_text(text).lower()
    # Tách nhóm chữ/số và giữ dấu câu riêng.
    return re.findall(r"[\w]+|[^\w\s]", text, flags=re.UNICODE)

train_texts = [
    "Mô hình học sâu.",
    "Mô hình xử lý ảnh.",
    "Tokenization chuyển văn bản thành token.",
]

counter = Counter(
    token
    for text in train_texts
    for token in simple_pre_tokenize(text)
)

special_tokens = ["[PAD]", "[UNK]", "[BOS]", "[EOS]"]
vocab = special_tokens + [
    token for token, count in counter.most_common()
    if count >= 1 and token not in special_tokens
]

token_to_id = {token: idx for idx, token in enumerate(vocab)}
id_to_token = {idx: token for token, idx in token_to_id.items()}

def encode(text):
    tokens = simple_pre_tokenize(text)
    unk_id = token_to_id["[UNK]"]
    return [token_to_id.get(token, unk_id) for token in tokens]

def decode(ids):
    return " ".join(id_to_token[int(idx)] for idx in ids)

sample = "Mô hình mới!"
ids = encode(sample)

print("tokens:", simple_pre_tokenize(sample))
print("ids:", ids)
print("decoded:", decode(ids))
~~~

Đoạn code lowercase toàn bộ input; chỉ phù hợp nếu tác vụ chấp nhận mất thông tin hoa/thường. Nó dùng whitespace/punctuation regex đơn giản, không phải bộ tách từ tiếng Việt đầy đủ. Vocabulary được xây từ train_texts; trong dự án thật, phải lưu vocabulary và normalization config cùng model.

## 16. Thực hành Hugging Face: dùng tokenizer tương ứng với checkpoint

Khi dùng pretrained model, cách an toàn là tải đúng tokenizer đi kèm model checkpoint và giữ nguyên cấu hình:

~~~python
from transformers import AutoTokenizer

checkpoint = "your-model-checkpoint"
tokenizer = AutoTokenizer.from_pretrained(checkpoint)

text = "Tokenization chuyển văn bản thành token."

encoded = tokenizer(
    text,
    add_special_tokens=True,
    truncation=True,
    max_length=128,
    padding="max_length",
    return_attention_mask=True,
    return_tensors="pt",
)

print("input_ids:", encoded["input_ids"])
print("attention_mask:", encoded["attention_mask"])
print("tokens:", tokenizer.convert_ids_to_tokens(
    encoded["input_ids"][0]
))
print("decoded:", tokenizer.decode(
    encoded["input_ids"][0],
    skip_special_tokens=True,
))
~~~

Tên checkpoint ở đây là placeholder; thay bằng checkpoint thực tế. Nếu dùng fast tokenizer, có thể yêu cầu offset mapping:

~~~python
encoded = tokenizer(
    text,
    return_offsets_mapping=True,
    add_special_tokens=True,
)

print(encoded["offset_mapping"])
~~~

Offset mapping thường biểu diễn vị trí ký tự trong chuỗi gốc cho mỗi token; special tokens có thể có offset đặc biệt như (0,0). API và quy ước offset phụ thuộc tokenizer backend. Khi dùng tiếng Việt Unicode, xác minh offset đang tính theo character index của chuỗi hay byte offset theo thư viện cụ thể.

### 16.1. Batch tokenization và dynamic padding

~~~python
texts = [
    "Mô hình học sâu.",
    "Tokenizer chuyển văn bản thành các đơn vị nhỏ.",
    "Từ hiếm có thể được chia thành subword.",
]

batch = tokenizer(
    texts,
    padding=True,
    truncation=True,
    max_length=128,
    return_tensors="pt",
)

print(batch["input_ids"].shape)
print(batch["attention_mask"].shape)
~~~

padding=True thường pad đến chuỗi dài nhất trong batch. Nếu dùng padding="max_length", mọi mẫu được pad đến max_length. Dynamic padding giảm vị trí PAD khi độ dài chuỗi thay đổi.

### 16.2. Đo vocabulary và tỷ lệ UNK

~~~python
vocab_size = len(tokenizer)
unk_id = tokenizer.unk_token_id

print("vocab size:", vocab_size)
print("special tokens:", tokenizer.special_tokens_map)
print("UNK token/id:", tokenizer.unk_token, unk_id)

sample_ids = tokenizer(
    texts,
    add_special_tokens=False,
)["input_ids"]

total_tokens = sum(len(ids) for ids in sample_ids)
unk_count = (
    sum(token_id == unk_id for ids in sample_ids for token_id in ids)
    if unk_id is not None else 0
)

unk_rate = unk_count / max(total_tokens, 1)
print("UNK rate:", unk_rate)
~~~

UNK rate bằng 0 không đồng nghĩa tokenizer hoàn hảo. Byte-level tokenizer có thể không dùng UNK nhưng vẫn tạo chuỗi rất dài hoặc chia tên riêng thành nhiều byte/subword.

## 17. PyTorch: padding, embedding và loss mask

### 17.1. Tạo embedding input

Với input IDs shape \((B,T)\), embedding layer trả tensor \((B,T,d)\):

~~~python
import torch
from torch import nn

vocab_size = 16000
embedding_dim = 256
pad_id = 0

embedding = nn.Embedding(
    num_embeddings=vocab_size,
    embedding_dim=embedding_dim,
    padding_idx=pad_id,
)

input_ids = torch.tensor([
    [2, 10, 11, 3, 0, 0],
    [2, 20, 21, 22, 23, 3],
])

attention_mask = (input_ids != pad_id).long()
embeddings = embedding(input_ids)

assert embeddings.shape == (2, 6, embedding_dim)
print("mask:", attention_mask)
~~~

Ở ví dụ này giả định PAD ID là 0. Trong hệ thống thực tế, lấy giá trị từ tokenizer và truyền đúng vào padding_idx. padding_idx ngăn embedding của PAD được cập nhật qua gradient thông thường, nhưng attention mask vẫn cần được truyền vào Transformer để PAD không tham gia attention như token thật.

### 17.2. Padding và loss mask cho token classification

Nếu labels có một giá trị ignore, chẳng hạn -100, CrossEntropyLoss có thể bỏ qua vị trí đó:

~~~python
num_classes = 5
logits = torch.randn(2, 6, num_classes)
labels = torch.tensor([
    [-100, 1, 2, 3, -100, -100],
    [-100, 2, 2, 1, 4, -100],
])

loss_fn = nn.CrossEntropyLoss(ignore_index=-100)
loss = loss_fn(
    logits.reshape(-1, num_classes),
    labels.reshape(-1),
)
print(loss.item())
~~~

Loss mask và attention mask không nhất thiết giống nhau. Một special token có thể được attention nhưng không đóng góp vào objective; padding thường không được attention và cũng không đóng góp vào loss.

### 17.3. Causal language modeling

Với causal LM, model thường nhận input_ids và labels. Trong nhiều API Transformers, labels được shift nội bộ; vị trí padding trong labels cần được gán -100 để không tính loss. Ví dụ tạo labels:

~~~python
input_ids = batch["input_ids"]
attention_mask = batch["attention_mask"]

labels = input_ids.clone()
labels[attention_mask == 0] = -100
~~~

Sau đó truyền labels vào model causal LM tương thích. Cần đọc tài liệu model cụ thể để xác nhận shifting, padding side và cách xử lý EOS/PAD; không shift labels thủ công nếu model đã shift bên trong.

## 18. Đánh giá chất lượng tokenizer

Tokenizer không nên chỉ được đánh giá bằng vocabulary size hoặc số UNK. Cần đo nhiều khía cạnh.

### 18.1. Unknown rate

\[
\operatorname{UNKRate}
=\frac{\#\text{UNK tokens}}{\#\text{all tokens}}.
\]

Chỉ số này hữu ích cho tokenizer dùng UNK. Với byte fallback, UNK rate có thể gần 0 nhưng sequence length vẫn lớn.

### 18.2. Fertility và sequence length

Một số cách đo:

- Số token trung bình trên một từ/âm tiết.
- Số token trung bình trên một câu/tài liệu.
- P50, P90, P95 của sequence length.
- Tỷ lệ tài liệu vượt context window.
- Số token trên một byte hoặc ký tự.

Với tiếng Việt, phải định nghĩa “từ” là đơn vị word-segmented hay đơn vị whitespace-separated; nếu không, fertility giữa tokenizer có thể không so sánh được.

### 18.3. Coverage từ hiếm và thuật ngữ

Tạo tập kiểm tra riêng gồm:
- Tên riêng.
- Thuật ngữ chuyên ngành.
- Từ mới.
- Từ viết tắt.
- Số và đơn vị đo.
- URL, email, mã sản phẩm.
- Emoji và ký tự Unicode hiếm.
- Văn bản trộn nhiều ngôn ngữ.

Đo tokenization length, UNK, khả năng decode round-trip và chất lượng tác vụ downstream.

### 18.4. Round-trip

Nếu tokenizer/decoder được thiết kế để tái tạo văn bản, kiểm tra:

\[
\operatorname{decode}(\operatorname{encode}(x))\approx x.
\]

Dấu \(\approx\) nhấn mạnh rằng normalization, special token stripping hoặc whitespace handling có thể khiến văn bản decode khác nguyên bản. Cần phân biệt:
- **Lossless round-trip:** khôi phục chính xác chuỗi gốc.
- **Normalized round-trip:** khôi phục chuỗi sau normalization.
- **Semantic preservation:** giữ ý nghĩa dù bề mặt thay đổi.

Không phải mọi tokenizer đều được thiết kế để tái tạo byte-for-byte văn bản đầu vào.

### 18.5. Đánh giá downstream

Cuối cùng, so sánh tokenizer trong cùng một model/training protocol hoặc cùng pretrained backbone nếu mục tiêu cho phép. Đánh giá:
- Task metric.
- Số token xử lý trên cùng corpus.
- Training/inference throughput.
- Embedding/output head size.
- Context utilization.
- Hiệu năng theo ngôn ngữ, miền và nhóm từ hiếm.

Nếu thay tokenizer, thường phải huấn luyện hoặc thích nghi embedding; không thể chỉ thay tokenizer và kỳ vọng checkpoint cũ hoạt động như trước.

## 19. Lỗi thường gặp và cách chẩn đoán

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Nhiều UNK | Vocabulary word-level nhỏ, normalization lệch | Đếm UNK theo miền và xem token gốc |
| Chuỗi token dài bất thường | Vocabulary nhỏ, byte fallback, pre-tokenization sai | Xem tokenization các mẫu dài/hiếm |
| Decode mất dấu tiếng Việt | Encoding hoặc Unicode normalization sai | Kiểm tra UTF-8, NFC/NFD và round-trip |
| Tên riêng bị chia quá nhỏ | Tokenizer không học đủ miền | Đánh giá coverage tên riêng/thuật ngữ |
| Model báo index out of range | Token ID mới vượt embedding size | Đồng bộ len(tokenizer) và embedding matrix |
| PAD tham gia attention | Thiếu hoặc sai attention mask | Kiểm tra mask và pad_token_id |
| Loss tăng bất thường sau thêm token | Embedding mới chưa được học hoặc mapping sai | Kiểm tra resize, initialization và fine-tuning |
| NER lệch nhãn | Token/subword không căn với word labels | Kiểm tra offsets/word_ids và quy tắc subword |
| Cắt mất phần quan trọng | Truncation cố định không phù hợp | Phân tích vị trí bằng chứng, thử chunking |
| Token IDs thay đổi giữa train/inference | Khác tokenizer version/config | Pin tokenizer artifact và revision |
| Special token bị tách thành nhiều mảnh | Chưa đăng ký token hoặc cấu hình added tokens sai | Kiểm tra special_tokens_map và encoding |
| Vocabulary quá lớn | Giữ quá nhiều từ hiếm/merge mạnh | Đo trade-off embedding size và sequence length |

### 19.1. Tokenizer mismatch

Một model checkpoint và tokenizer được huấn luyện cùng nhau. Nếu dùng tokenizer khác, cùng một ID có thể biểu diễn token khác. Đây là lỗi nghiêm trọng dù tensor shape vẫn đúng.

Lưu tokenizer files cùng checkpoint và kiểm tra revision/hash trước inference.

### 19.2. Thêm token nhưng không huấn luyện embedding

Khi thêm special token, embedding mới được khởi tạo nhưng chưa có ý nghĩa học được. Nếu dùng ngay mà không fine-tune, mô hình có thể không hiểu token mới. Cần đưa token vào dữ liệu huấn luyện theo đúng vai trò và cập nhật embedding/head tương ứng.

### 19.3. Tokenization khác ở train và inference

Nếu train dùng NFC + lowercase nhưng inference chỉ dùng NFC, token IDs có thể thay đổi. Nếu train thêm special tokens còn inference không thêm, vị trí sequence cũng khác. Preprocessing và tokenizer config phải được đóng gói như một phần của model serving artifact.

## 20. Quy trình chọn tokenizer cho một dự án

1. **Xác định ngôn ngữ và miền:** văn bản tự nhiên, tiếng Việt, code, log, y tế, tài chính hay đa ngôn ngữ.
2. **Xác định tác vụ:** classification, retrieval, NER, generation, language modeling hay text-to-text.
3. **Kiểm tra chất lượng corpus:** encoding, Unicode, whitespace, duplicate, dữ liệu nhiễu.
4. **Chọn normalization:** NFC/NFKC, case-sensitive hay uncased, giữ số/ký hiệu ra sao.
5. **Chọn family:** word, subword BPE/WordPiece/Unigram, character hoặc byte-level.
6. **Chọn vocabulary size:** đo fertility, sequence length, embedding/output size.
7. **Định nghĩa special tokens:** PAD/UNK/BOS/EOS/SEP/MASK hoặc token theo format tác vụ.
8. **Xây/freeze tokenizer:** dùng train corpus hoặc tokenizer pretrained đúng checkpoint.
9. **Kiểm tra OOV/coverage:** tên riêng, thuật ngữ, số, URL, code, emoji, Unicode.
10. **Thiết kế padding/truncation:** phù hợp context window và task labels.
11. **Đánh giá downstream:** cùng split, model budget và protocol.
12. **Version hóa artifact:** tokenizer model, vocab, merges, config, special token IDs và library version.

### 20.1. Ma trận quyết định nhanh

| Điều kiện | Hướng thử nghiệm |
|---|---|
| Vocabulary ổn định, miền đóng | Word-level baseline |
| Văn bản tự nhiên có nhiều từ mới | Subword |
| Đa ngôn ngữ và tên riêng đa dạng | Subword đa ngôn ngữ + byte fallback |
| Code và định danh | Byte-level/code tokenizer |
| Cần giữ ký tự chính xác | Character/byte-aware |
| Model pretrained | Giữ đúng tokenizer đi kèm checkpoint |
| NER/token classification | Tokenizer có offset/word alignment rõ |
| Tài liệu dài | Tokenizer hiệu quả + chunking/context strategy |

## 21. Bài tập tự kiểm tra

### Bài 1 — Token không đồng nghĩa từ

Một câu tiếng Việt có 12 âm tiết cách nhau bằng khoảng trắng, nhưng một số cặp âm tiết tạo thành từ nhiều âm tiết.

1. Whitespace tokenizer tạo bao nhiêu đơn vị?
2. Vì sao không thể kết luận nó đã tạo đúng số từ vựng?
3. Subword tokenizer khác word segmentation ở điểm nào?

### Bài 2 — Tính kích thước embedding

Một tokenizer có vocabulary size \(V=32.000\), embedding dimension \(d=768\).

1. Embedding matrix có bao nhiêu tham số?
2. Nếu tăng vocabulary lên 48.000, số tham số tăng thêm bao nhiêu?
3. Vì sao tăng vocabulary có thể giảm sequence length nhưng tăng memory?

### Bài 3 — Xử lý OOV

Một hệ thống word-level gặp tên riêng mới “Nguyễn An Bình” và ánh xạ cả cụm thành UNK.

1. Thông tin nào bị mất?
2. Subword hoặc byte fallback giúp gì?
3. Nêu một trade-off của byte-level.

### Bài 4 — Special tokens và mask

Một batch có:

\[
input\_ids=[101,205,102,0,0]
\]

với PAD ID = 0.

1. Viết attention mask tương ứng.
2. Special token có nhất thiết phải bị mask khỏi attention không?
3. Vì sao loss mask có thể khác attention mask?

### Bài 5 — So sánh BPE và WordPiece

Mô tả khác biệt ở bước xây vocabulary và inference. Vì sao không nên nói hai thuật toán luôn tạo cùng segmentation?

### Bài 6 — Truncation

Một tài liệu dài 2.000 token, model context window là 512 token. Bằng chứng cần phân loại có thể nằm ở cuối tài liệu.

Đề xuất hai chiến lược thay vì chỉ giữ 512 token đầu. Nêu một metric/kiểm tra để xác nhận chiến lược không làm mất bằng chứng.

### Bài 7 — Thêm special token vào pretrained model

Tokenizer được thêm hai special tokens nhưng model embedding chưa được resize.

1. Lỗi nào có thể xảy ra?
2. Gọi API nào để đồng bộ embedding size trong Transformers?
3. Vì sao cần fine-tune sau khi thêm token?

### Đáp án và hướng dẫn đối chiếu

**Bài 1.** Whitespace tokenizer tạo 12 đơn vị theo khoảng trắng. Một từ tiếng Việt có thể gồm nhiều âm tiết, nên 12 đơn vị không đồng nghĩa 12 từ vựng. Word segmentation xác định đơn vị từ; subword segmentation chia chuỗi thành mảnh theo vocabulary/thuật toán học được.

**Bài 2.**

\[
32.000\times768=24.576.000
\]

tham số. Khi tăng lên 48.000:

\[
(48.000-32.000)\times768=12.288.000
\]

tham số tăng thêm. Vocabulary lớn có thể giữ nhiều từ phổ biến thành một token, giảm sequence length; đổi lại embedding và có thể cả output projection lớn hơn.

**Bài 3.** UNK làm mất khác biệt giữa các tên riêng và các thành phần trong tên. Subword/byte fallback có thể giữ các mảnh hoặc byte của tên để mô hình xử lý. Byte-level có coverage rộng nhưng có thể tạo nhiều token hơn cho một ký tự/chuỗi hiếm.

**Bài 4.** Attention mask là [1,1,1,0,0]. Special token như BOS/SEP/CLS có thể vẫn được attention; mask không đồng nghĩa “bỏ mọi special token”. Loss mask quyết định vị trí đóng góp vào objective; một special token có thể được attention nhưng không tính loss.

**Bài 5.** BPE lặp merge cặp đơn vị theo tần suất/merge priority; WordPiece xây vocabulary theo tiêu chí likelihood/score và inference thường greedy longest-match với continuation marker. Tiêu chí học và quy tắc áp dụng khác nhau nên segmentation không nhất thiết giống.

**Bài 6.** Có thể dùng sliding windows có overlap để bao phủ toàn tài liệu; hoặc chunk theo đoạn/câu rồi aggregate prediction theo chunk/document. Kiểm tra recall của bằng chứng ở cuối tài liệu, tỷ lệ tài liệu có evidence bị truncate và task metric trên tập tài liệu dài.

**Bài 7.** Token ID mới có thể vượt số hàng embedding và gây index out of range. Dùng model.resize_token_embeddings(len(tokenizer)). Fine-tuning giúp các embedding mới học vai trò trong ngữ cảnh và giúp model thích nghi với token mới.

## 22. Checklist trước khi đưa tokenizer vào pipeline

- [ ] Encoding đầu vào được xác định và kiểm tra bằng văn bản có dấu/Unicode.
- [ ] Normalization được chọn rõ (NFC/NFKC, case policy) và nhất quán.
- [ ] Pre-tokenization phù hợp ngôn ngữ và miền dữ liệu.
- [ ] Đã phân biệt whitespace splitting, word segmentation và subword tokenization.
- [ ] Đã chọn family tokenizer và vocabulary size theo trade-off thực nghiệm.
- [ ] Vocabulary/token IDs được version hóa cùng model.
- [ ] Special tokens có vai trò, ID và insertion policy rõ ràng.
- [ ] OOV/byte fallback được kiểm tra trên từ hiếm, tên riêng, code và Unicode.
- [ ] PAD ID, padding side, truncation và attention mask được đồng bộ.
- [ ] Token-level labels được căn chỉnh với subword/offset mapping.
- [ ] Thêm token mới đi kèm resize embedding và fine-tuning phù hợp.
- [ ] Đã đo UNK rate, fertility, sequence length và context overflow.
- [ ] Đã kiểm tra decode/round-trip theo đúng normalization policy.
- [ ] Tokenizer train/inference dùng cùng artifact và library version.
- [ ] Đã đánh giá downstream theo ngôn ngữ, miền và nhóm từ hiếm.
- [ ] Không dùng test để fit vocabulary hoặc chọn tokenizer.

## Kết luận

Tokenization chuyển văn bản thành token ID để embedding layer và các mạng học sâu có thể xử lý. Word-level dễ hiểu nhưng dễ gặp OOV; character/byte có coverage rộng nhưng thường tạo chuỗi dài; subword như BPE, WordPiece và Unigram cân bằng giữa vocabulary size và khả năng biểu diễn từ mới.

Vocabulary và token ID gắn trực tiếp với embedding đã học, nên tokenizer phải được version hóa cùng checkpoint. Special tokens điều khiển ranh giới chuỗi, padding và tác vụ; attention mask, causal mask và loss mask có vai trò khác nhau. Xử lý OOV cần xét từ hiếm, tên riêng, số, code và văn bản đa ngôn ngữ, đặc biệt với Unicode và tiếng Việt.

Một tokenizer tốt không chỉ có ít UNK hoặc vocabulary nhỏ. Cần đo độ dài chuỗi, coverage, khả năng giữ thông tin, chi phí embedding/attention và chất lượng downstream. Khi normalization, tokenization, special tokens, padding và label alignment nhất quán từ huấn luyện đến inference, biểu diễn văn bản mới ổn định và có thể tái lập.
