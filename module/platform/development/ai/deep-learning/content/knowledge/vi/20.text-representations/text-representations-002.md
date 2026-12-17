# So sánh biểu diễn ký tự, từ, subword và byte

> **Học phần:** **AI_DEEP_LEARNING** — chương **Biểu diễn văn bản**. Trước khi mạng nơ-ron xử lý câu, văn bản phải được chia thành đơn vị và ánh xạ sang ID. Quyết định này ảnh hưởng đến kích thước vocabulary, độ dài chuỗi, khả năng xử lý từ chưa gặp, chi phí bộ nhớ và chất lượng dự đoán. Bài học so sánh bốn mức biểu diễn **ký tự, từ, subword và byte**, làm rõ cách chúng xử lý tiếng Việt và Unicode, rồi xây dựng tiêu chí chọn tokenizer phù hợp với dữ liệu, kiến trúc và mục tiêu triển khai.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt ký tự, từ, subword và byte như các đơn vị biểu diễn đầu vào.
2. Giải thích quy trình từ văn bản thô qua normalization, tokenization, vocabulary và token ID.
3. So sánh vocabulary size, OOV, sequence length, khả năng giữ hình thái từ và chi phí tính toán của bốn cách biểu diễn.
4. Phân biệt Unicode code point, grapheme cluster và UTF-8 byte.
5. Giải thích vì sao tách từ bằng khoảng trắng chưa đủ cho tiếng Việt.
6. Mô tả BPE, WordPiece và Unigram ở mức ý tưởng.
7. Nhận diện ưu nhược điểm của byte-level và byte-level BPE.
8. Chọn cách biểu diễn theo ngôn ngữ, miền dữ liệu, giới hạn context và mục tiêu triển khai.
9. Đánh giá tokenizer bằng coverage, OOV rate, fertility, sequence length, tốc độ và chất lượng downstream.
10. Xử lý padding, unknown token và căn chỉnh nhãn khi một từ được tách thành nhiều token.

## 2. Từ văn bản thô đến chuỗi token ID

Mạng nơ-ron không trực tiếp nhận một câu dưới dạng chuỗi ký tự. Một pipeline văn bản điển hình:

~~~text
Văn bản thô
    |
    v
Chuẩn hóa Unicode / quy tắc tiền xử lý
    |
    v
Tokenizer: chia thành đơn vị
    |
    v
Vocabulary: ánh xạ đơn vị sang ID
    |
    v
Embedding lookup
    |
    v
Mạng nơ-ron
    |
    v
Dự đoán
~~~

Ví dụ minh họa:

~~~text
Văn bản: "Mô hình học sâu"

Token hóa theo từ:
["Mô", "hình", "học", "sâu"]

Ánh xạ ID:
[125, 48, 903, 217]

Embedding:
[E[125], E[48], E[903], E[217]]
~~~

Các ID trên chỉ minh họa cách ánh xạ; ID thực tế phụ thuộc vocabulary và tokenizer được huấn luyện.

### 2.1. Token là gì?

**Token** là đơn vị mà tokenizer đưa vào mô hình. Token có thể là:
- một ký tự hoặc nhóm ký tự;
- một từ;
- một phần của từ;
- một byte hoặc nhóm byte;
- một ký hiệu đặc biệt như BOS, EOS, PAD hoặc UNK.

Token không nhất thiết trùng với đơn vị ngôn ngữ học. Một token subword có thể là tiền tố, hậu tố hoặc một mảnh thường xuất hiện; một token byte có thể chỉ là một phần mã hóa của ký tự Unicode.

### 2.2. Vocabulary và embedding matrix

Giả sử vocabulary có \(V\) token, embedding dimension là \(d\). Embedding matrix:

\[
E\in\mathbb R^{V\times d}.
\]

Token ID \(j\) được ánh xạ thành vector:

\[
e_j=E[j].
\]

Số tham số của embedding matrix là:

\[
P_{\mathrm{emb}}=Vd.
\]

Nếu \(V=30\,000\) và \(d=768\), embedding có \(23\,040\,000\) tham số, chưa tính các bảng embedding khác hoặc output head. Vocabulary lớn làm tăng tham số embedding và có thể làm tăng chi phí softmax ở mô hình dự đoán token.

Một số mô hình chia sẻ input embedding với output projection (weight tying), giúp giảm tham số. Dù vậy, vocabulary vẫn ảnh hưởng số lớp đầu ra và chi phí tính logits.

### 2.3. Độ dài chuỗi

Một văn bản gồm \(C\) ký tự có thể tạo ra:
- gần \(C\) token nếu dùng biểu diễn ký tự;
- ít token hơn nếu dùng từ hoặc subword;
- nhiều token hơn đáng kể nếu dùng byte thuần cho văn bản UTF-8 có nhiều ký tự đa byte.

Độ dài token ảnh hưởng:
- số bước tuần tự của RNN;
- số vị trí cần xử lý của Transformer;
- padding và batch utilization;
- bộ nhớ activation;
- giới hạn context window;
- latency và throughput.

Với self-attention chuẩn, thành phần attention theo độ dài thường tăng xấp xỉ \(O(T^2)\). Vì vậy tokenizer tạo chuỗi dài hơn có thể làm chi phí attention tăng nhanh, dù vocabulary nhỏ hơn. Các kiến trúc attention hiệu quả có thể thay đổi độ phức tạp thực tế, nhưng không xóa bỏ nhu cầu đo sequence length.

## 3. Biểu diễn ở mức ký tự (character-level)

### 3.1. Cách hoạt động

Character-level chia văn bản thành các đơn vị ký tự. Ví dụ:

~~~text
"cat" -> ["c", "a", "t"]
"mèo" -> ["m", "è", "o"]
~~~

Với tiếng Việt, dấu thanh và dấu nguyên âm là thành phần quan trọng của chữ viết. Tokenizer ký tự phải xác định rõ nó coi một ký tự là Unicode code point hay grapheme cluster; hai cách này có thể tạo kết quả khác nhau.

Character-level thường có vocabulary tương đối nhỏ so với word-level. Mô hình có thể biểu diễn một từ chưa gặp bằng chuỗi ký tự đã biết, thay vì phải ánh xạ cả từ sang UNK.

### 3.2. Ưu điểm

- **Vocabulary nhỏ:** số ký hiệu cơ bản thường ít hơn nhiều so với từ.
- **Giảm OOV ở cấp từ:** từ mới, tên riêng hoặc lỗi chính tả vẫn có thể được biểu diễn nếu các ký tự thành phần được hỗ trợ.
- **Giữ thông tin hình thái và chính tả:** tiền tố, hậu tố, biến thể viết và cấu trúc bên trong từ không bị gộp thành một ID duy nhất.
- **Hữu ích với dữ liệu nhiễu:** typo, biến thể tên, mã định danh và chuỗi có cấu trúc ký tự có thể được xử lý linh hoạt.
- **Không cần từ điển từ hoàn chỉnh:** phù hợp khi vocabulary từ thay đổi nhanh.

### 3.3. Hạn chế

- **Chuỗi dài:** một câu có thể cần nhiều bước hơn đáng kể so với word/subword.
- **Khó học ngữ nghĩa từ đầu:** mô hình phải tự kết hợp nhiều ký tự để hình thành biểu diễn từ và cụm từ.
- **Chi phí tính toán:** chuỗi dài làm tăng số bước RNN hoặc chi phí attention.
- **Ranh giới từ không hiển thị trực tiếp:** khoảng trắng vẫn có thể là một ký tự riêng, nhưng cấu trúc từ cần được học từ chuỗi.
- **Unicode phức tạp:** một grapheme nhìn thấy được có thể gồm nhiều code point; nếu coi mỗi code point là một token, mô hình có thể tách dấu kết hợp khỏi ký tự nền.

### 3.4. Code point không luôn là một ký tự người dùng nhìn thấy

Trong Python, lặp qua chuỗi bằng list hoặc vòng for thường lấy Unicode code point. Nhưng một ký tự hiển thị có thể gồm:
- một code point dựng sẵn;
- một code point nền cộng dấu kết hợp;
- nhiều code point kết hợp qua zero-width joiner, ví dụ một số emoji.

Ví dụ chữ có dấu có thể được mã hóa theo dạng NFC (ký tự dựng sẵn) hoặc NFD (ký tự nền cộng combining mark). Hai chuỗi có thể hiển thị giống nhau nhưng có biểu diễn code point khác nhau.

Do đó, trước khi token hóa ký tự cần quyết định:
1. Có chuẩn hóa Unicode không?
2. Dùng code point hay grapheme cluster?
3. Xử lý khoảng trắng, dấu câu, chữ hoa và dấu tiếng Việt như thế nào?

Không nên mặc định xóa dấu tiếng Việt để giảm vocabulary; dấu có thể phân biệt từ và ý nghĩa.

## 4. Biểu diễn ở mức từ (word-level)

### 4.1. Cách hoạt động

Word-level chia văn bản thành các từ theo quy tắc phân đoạn. Với tiếng Anh, một cách đơn giản là tách theo khoảng trắng và xử lý dấu câu. Với nhiều ngôn ngữ, cần bộ phân đoạn từ phù hợp hơn.

Ví dụ:

~~~text
"deep learning models"
-> ["deep", "learning", "models"]
~~~

Mỗi từ thường ánh xạ tới một token ID riêng. Nếu vocabulary chứa từ đó, mô hình nhận một embedding trực tiếp của từ.

### 4.2. Ưu điểm

- **Chuỗi ngắn:** một từ thường là một token, giảm số timestep.
- **Đơn vị gần với từ vựng:** mô hình có thể học biểu diễn trực tiếp cho từ phổ biến.
- **Ngữ nghĩa ở mức từ dễ học hơn:** một token có thể đại diện cho toàn bộ từ thay vì cần ghép nhiều ký tự.
- **Đơn giản khi diễn giải:** token thường gần với đơn vị con người đọc, nếu segmentation phù hợp ngôn ngữ.

### 4.3. Hạn chế

- **Vocabulary lớn:** từ hiếm, tên riêng và biến thể có thể làm tăng số lượng token.
- **Out-of-vocabulary (OOV):** từ chưa xuất hiện trong vocabulary phải ánh xạ sang UNK hoặc xử lý bằng fallback.
- **Biến thể hình thái:** “connect”, “connected”, “connecting” có thể là các token riêng dù chia sẻ gốc từ.
- **Lỗi chính tả và từ mới:** một thay đổi nhỏ có thể biến toàn từ thành OOV.
- **Khó mở rộng đa miền:** từ chuyên ngành mới có thể xuất hiện liên tục, khiến vocabulary phải cập nhật hoặc dựa vào UNK.

### 4.4. Tách từ bằng khoảng trắng chưa đủ cho tiếng Việt

Trong tiếng Việt, khoảng trắng thường phân tách **âm tiết/tiếng viết**, nhưng một từ ngữ nghĩa có thể gồm nhiều tiếng. Ví dụ:
- “học sinh” là một đơn vị từ vựng gồm hai tiếng;
- “sinh viên” cũng gồm hai tiếng;
- “xử lý”, “ngôn ngữ”, “tự nhiên” thường được xem là các đơn vị từ ghép trong ngữ cảnh thích hợp.

Nếu chỉ dùng whitespace tokenizer, câu:

~~~text
"Tôi đang học xử lý ngôn ngữ tự nhiên"
~~~

có thể bị chia thành:

~~~text
["Tôi", "đang", "học", "xử", "lý", "ngôn", "ngữ", "tự", "nhiên"]
~~~

Một bộ phân đoạn từ tiếng Việt có thể ghép một số tiếng thành đơn vị từ vựng, chẳng hạn:

~~~text
["Tôi", "đang", "học", "xử_lý", "ngôn_ngữ", "tự_nhiên"]
~~~

Đây là ví dụ minh họa; kết quả thực tế phụ thuộc từ điển, mô hình phân đoạn và ngữ cảnh. Vì vậy, “word-level” phải đi kèm định nghĩa segmentation. Không thể đánh giá tokenizer tiếng Việt chỉ bằng số từ tách theo khoảng trắng.

## 5. Biểu diễn subword

### 5.1. Ý tưởng

Subword chia từ thành các mảnh nhỏ hơn từ nhưng lớn hơn ký tự đơn. Một từ phổ biến có thể là một token; từ hiếm có thể được ghép từ nhiều mảnh đã thấy trong corpus.

Ví dụ minh họa về nguyên tắc:

~~~text
"unhappiness"
-> ["un", "happi", "ness"]
~~~

Đây không phải kết quả bắt buộc của một tokenizer cụ thể. Các mảnh phụ thuộc thuật toán, corpus huấn luyện tokenizer và vocabulary size.

Subword tạo thỏa hiệp:
- vocabulary nhỏ hơn word-level;
- sequence thường ngắn hơn character/byte-level;
- giảm OOV vì từ mới có thể phân rã thành mảnh đã biết;
- vẫn giữ được một phần cấu trúc hình thái và chính tả.

### 5.2. Byte Pair Encoding (BPE)

BPE cho tokenization thường bắt đầu từ các đơn vị nhỏ (ký tự hoặc byte tùy biến thể), sau đó lặp lại việc ghép cặp đơn vị liền kề xuất hiện thường xuyên thành một token mới.

Quy trình khái quát:

1. Khởi tạo vocabulary từ bảng ký hiệu ban đầu.
2. Đếm tần suất các cặp token liền kề trong corpus.
3. Chọn cặp có tần suất hoặc tiêu chí ưu tiên cao nhất.
4. Ghép cặp thành token mới và cập nhật corpus.
5. Lặp đến khi đạt vocabulary size hoặc số merge đặt trước.

BPE học một tập merge rules. Khi inference, tokenizer áp dụng các merge đã học theo thứ tự tương ứng. BPE thường tạo mảnh phổ biến dài hơn, trong khi từ hiếm vẫn có thể phân rã thành các mảnh nhỏ.

**Lưu ý:** BPE ở mức ký tự và byte-level BPE có bảng ký hiệu khởi đầu khác nhau. Byte-level BPE khởi đầu từ byte alphabet rồi học merge trên chuỗi byte; nó không đồng nghĩa với việc mỗi token cuối cùng luôn là đúng một byte.

### 5.3. WordPiece

WordPiece cũng tạo vocabulary subword nhưng tiêu chí chọn merge khác BPE. Một cách mô tả phổ biến là ưu tiên ghép cặp giúp tăng xác suất dữ liệu theo mô hình/nguyên tắc likelihood đã chọn, thay vì chỉ chọn cặp xuất hiện nhiều nhất.

WordPiece thường dùng ký hiệu phân biệt mảnh ở đầu từ và mảnh tiếp nối trong một số tokenizer. Quy ước hiển thị token phụ thuộc implementation.

### 5.4. Unigram language model

Unigram bắt đầu từ một tập candidate subword tương đối lớn, rồi loại dần các token sao cho ảnh hưởng lên likelihood của corpus là nhỏ theo tiêu chí của thuật toán. Tokenizer chọn cách phân đoạn có xác suất cao theo mô hình unigram.

Một số hệ thống giữ nhiều cách phân đoạn khả dĩ và có thể sampling segmentation trong huấn luyện. Điều này tạo regularization bằng cách không luôn cố định một cách tách từ duy nhất.

### 5.5. Ưu điểm của subword

- Hạn chế OOV ở cấp từ.
- Vocabulary có thể kiểm soát được.
- Từ phổ biến thường được biểu diễn bằng ít token.
- Từ hiếm, tên riêng và từ biến hình có thể phân rã thành các mảnh đã học.
- Cân bằng giữa sequence length và khả năng khái quát hóa.
- Phù hợp với nhiều mô hình ngôn ngữ hiện đại, đặc biệt khi huấn luyện trên corpus lớn và đa dạng.

### 5.6. Hạn chế của subword

- Token boundary không nhất thiết tương ứng morpheme hoặc đơn vị ngữ nghĩa.
- Một từ hiếm có thể bị chia thành nhiều mảnh rất nhỏ, làm tăng sequence length.
- Kết quả phụ thuộc corpus và vocabulary size; tokenizer học từ miền này có thể phân đoạn kém ở miền khác.
- Cần quản lý phiên bản tokenizer cùng model; đổi tokenizer có thể làm thay đổi mọi token ID.
- Căn chỉnh nhãn từ/token hoặc span văn bản phức tạp hơn khi một từ thành nhiều subword.

## 6. Biểu diễn ở mức byte (byte-level)

### 6.1. UTF-8 và byte

Máy tính lưu văn bản bằng mã hóa. UTF-8 biểu diễn một Unicode code point bằng từ 1 đến 4 byte. Ký tự ASCII thường dùng 1 byte; nhiều ký tự có dấu và ký tự ngoài ASCII dùng nhiều byte.

Byte-level tokenizer coi byte là đơn vị đầu vào hoặc xây dựng token vocabulary từ chuỗi byte. Với byte thuần, bảng ký hiệu cơ bản có 256 giá trị byte có thể có. Với byte-level BPE, các byte thường gặp được ghép thành token dài hơn.

### 6.2. Ưu điểm

- **Không OOV ở tầng byte:** mọi chuỗi byte trong UTF-8 đều có thể biểu diễn bằng các giá trị byte cơ bản.
- **Vocabulary cơ sở nhỏ:** byte thuần chỉ cần 256 giá trị byte (chưa tính special tokens).
- **Độc lập từ điển ngôn ngữ:** không cần từ điển từ hoặc bộ phân đoạn ngôn ngữ.
- **Bao phủ tên riêng và dữ liệu bất thường:** có thể biểu diễn chuỗi chưa từng thấy ở cấp từ/subword.
- **Phù hợp dữ liệu hỗn hợp:** văn bản đa ngôn ngữ, mã nguồn, ký hiệu và chuỗi định dạng đặc biệt.

### 6.3. Hạn chế

- **Sequence rất dài:** một code point UTF-8 có thể chiếm nhiều byte; một câu dài có thể tăng số timestep đáng kể.
- **Chi phí attention:** chuỗi dài làm tăng chi phí attention chuẩn theo độ dài bình phương.
- **Khó học đơn vị ngôn ngữ:** mô hình phải học cách kết hợp byte thành ký tự, từ và cấu trúc cao hơn.
- **Ranh giới byte không trùng ranh giới ký tự:** cắt một chuỗi byte giữa các byte của code point có thể tạo đoạn không giải mã được độc lập.
- **Đầu ra cần giải mã đúng:** khi sinh byte, chuỗi cuối phải tạo thành UTF-8 hợp lệ nếu đích là văn bản UTF-8.

Byte-level BPE giảm phần nào vấn đề độ dài bằng cách ghép các chuỗi byte phổ biến thành token lớn hơn, trong khi vẫn giữ khả năng fallback về byte cho chuỗi lạ nếu thiết kế tokenizer hỗ trợ.

### 6.4. Byte thuần khác byte-level BPE

| Cách biểu diễn | Vocabulary cơ sở | Đơn vị token cuối | OOV |
| --- | ---: | --- | --- |
| Byte thuần | 256 giá trị byte | Một byte | Không ở tầng byte |
| Byte-level BPE | Byte alphabet cộng merge | Một hoặc nhiều byte đã ghép | Có thể fallback về byte nếu tokenizer thiết kế như vậy |
| Character-level | Bộ ký tự/code point/grapheme | Ký tự theo quy ước | Có thể OOV nếu ký tự chưa nằm trong vocabulary |

Không nên gọi mọi tokenizer có xử lý UTF-8 là byte-level BPE. Cần xem tokenizer bắt đầu từ byte hay code point và cơ chế fallback được triển khai ra sao.

## 7. So sánh bốn cách biểu diễn

| Tiêu chí | Ký tự | Từ | Subword | Byte |
| --- | --- | --- | --- | --- |
| Đơn vị | Code point/grapheme theo quy ước | Từ sau segmentation | Mảnh từ | Byte hoặc nhóm byte |
| Vocabulary | Nhỏ | Thường lớn | Trung bình, kiểm soát được | 256 ở byte thuần; lớn hơn nếu merge |
| OOV từ mới | Thấp nếu ký tự đã có | Cao nếu từ không có | Thường thấp hơn word-level | Không ở tầng byte |
| Độ dài chuỗi | Dài | Ngắn | Trung bình | Rất dài nếu byte thuần |
| Giữ hình thái | Chi tiết ký tự | Từ nguyên khối | Một phần | Chi tiết mã hóa |
| Phụ thuộc segmentation | Ít phụ thuộc từ điển | Cao | Phụ thuộc tokenizer đã học | Ít phụ thuộc ngôn ngữ |
| Xử lý typo/tên lạ | Có thể ghép ký tự | Dễ thành OOV | Có thể phân rã | Có thể biểu diễn |
| Chi phí attention | Cao hơn word/subword thường | Thấp hơn nếu từ tách tốt | Thường cân bằng | Cao với byte thuần |
| Diễn giải token | Ký tự | Gần từ | Mảnh từ, không luôn có nghĩa độc lập | Khó diễn giải ngôn ngữ học |

Bảng là xu hướng tổng quát. Kết quả thực tế phụ thuộc ngôn ngữ, corpus, tokenizer, vocabulary size, độ dài văn bản và kiến trúc mô hình.

## 8. Ví dụ so sánh trên cùng một câu tiếng Việt

Xét câu:

~~~text
"Tôi đang học xử lý ngôn ngữ tự nhiên."
~~~

### 8.1. Word-level theo khoảng trắng

Một cách tách đơn giản:

~~~text
["Tôi", "đang", "học", "xử", "lý", "ngôn", "ngữ", "tự", "nhiên", "."]
~~~

Cách này ngắn gọn và dễ triển khai, nhưng “xử lý”, “ngôn ngữ”, “tự nhiên” bị tách thành nhiều tiếng dù trong ngữ cảnh có thể là đơn vị từ ghép.

### 8.2. Word-level có phân đoạn từ tiếng Việt

Một bộ phân đoạn từ có thể cho kết quả minh họa:

~~~text
["Tôi", "đang", "học", "xử_lý", "ngôn_ngữ", "tự_nhiên", "."]
~~~

Kết quả phụ thuộc bộ phân đoạn và ngữ cảnh. Một tokenizer đa ngôn ngữ có thể dùng quy ước khác để biểu diễn ranh giới từ ghép.

### 8.3. Character-level

Nếu xét code point và giữ cả khoảng trắng/dấu câu, câu được biểu diễn thành chuỗi các đơn vị ký tự. Các dấu thanh là một phần của chữ hiển thị; kết quả code point cụ thể phụ thuộc Unicode normalization NFC/NFD.

Character-level không cần biết trước từ “ngôn ngữ” là một từ ghép, nhưng phải học cách kết hợp các ký tự để nhận ra cấu trúc này.

### 8.4. Subword

Một tokenizer subword có thể giữ các mảnh phổ biến như token nguyên từ, hoặc chia từ hiếm thành nhiều mảnh. Không có một kết quả token cố định cho câu trên: BPE, WordPiece, Unigram và các vocabulary khác nhau có thể cho các phân đoạn khác nhau.

Cần lưu chính xác tokenizer artifact và phiên bản khi tái lập thí nghiệm.

### 8.5. Byte-level

Văn bản được mã hóa UTF-8 rồi biểu diễn thành các byte. Các ký tự ASCII và ký tự tiếng Việt có dấu có số byte khác nhau. Byte-level có thể biểu diễn mọi chuỗi UTF-8, nhưng tạo nhiều đơn vị hơn character/subword trong nhiều trường hợp.

Ví dụ này cho thấy không thể chỉ nhìn một câu rồi tuyên bố một cách tách luôn đúng. Cần đánh giá trên corpus và mục tiêu downstream.

## 9. Ảnh hưởng tới mô hình và chi phí tính toán

### 9.1. Vocabulary size và tham số

Embedding matrix có \(Vd\) tham số. Word-level với vocabulary lớn có thể cần nhiều tham số embedding; character/byte thuần có vocabulary nhỏ hơn nhưng sequence dài hơn.

Nếu output head dự đoán trên toàn vocabulary, chi phí logits còn phụ thuộc V. Subword thường chọn V ở mức cân bằng giữa số tham số và số token mỗi văn bản.

### 9.2. Sequence length và context window

Giả sử cùng một văn bản được biểu diễn bằng 20 token ở mức từ, 35 token ở mức subword, 120 code point hoặc 190 byte UTF-8. Các số này chỉ minh họa. Với context window 128 token, biểu diễn từ/subword có thể chứa toàn câu, còn character/byte có thể phải cắt hoặc chia chunk.

Khi cắt chuỗi, vị trí ngắt có thể rơi vào giữa từ, grapheme hoặc UTF-8 sequence; pipeline cần xử lý ranh giới phù hợp.

### 9.3. Chi phí Transformer

Với Transformer attention chuẩn, độ dài \(T\) ảnh hưởng số cặp vị trí được xem xét. Thành phần attention thường có độ phức tạp bậc hai theo T. Vì vậy, tăng token count từ 100 lên 200 có thể làm thành phần attention tăng gần bốn lần trong điều kiện các yếu tố khác giữ nguyên.

Đây là lý do byte thuần hoặc character-level có thể tốn compute dù vocabulary nhỏ. Một mô hình recurrent có chi phí theo số bước gần tuyến tính hơn nhưng phải xử lý recurrence tuần tự; độ dài vẫn làm tăng thời gian và memory BPTT.

### 9.4. Padding và batch efficiency

Trong batch, chuỗi ngắn thường được pad tới độ dài của chuỗi dài nhất. Nếu một batch có độ dài [20, 22, 180, 21], phần lớn vị trí của ba chuỗi ngắn có thể là padding.

Tokenizer tạo độ dài phân tán lớn có thể làm batch utilization kém. Có thể dùng:
- bucketing theo độ dài;
- dynamic padding theo batch;
- packed sequence với RNN;
- attention mask với Transformer;
- giới hạn/truncate sequence theo chính sách rõ ràng.

Padding phải được loại khỏi loss/attention/metric theo đúng kiến trúc.

## 10. Chọn tokenizer theo ngôn ngữ và miền dữ liệu

### 10.1. Ngôn ngữ có dấu cách phân tách từ

Trong tiếng Anh, khoảng trắng thường là một tín hiệu hữu ích cho ranh giới từ, dù vẫn cần xử lý dấu câu, contractions và compound. Word-level đơn giản có thể hoạt động tốt với vocabulary được kiểm soát, nhưng subword thường bền hơn với tên riêng, biến thể và từ hiếm.

### 10.2. Tiếng Việt

Tiếng Việt viết cách giữa các tiếng, không phải mọi khoảng trắng đều là ranh giới từ vựng. Nếu dùng word-level, cần:
- chọn bộ phân đoạn từ;
- giữ nguyên dấu tiếng Việt;
- xác định xử lý từ ghép và tên riêng;
- kiểm tra từ đa nghĩa theo ngữ cảnh;
- đánh giá coverage trên dữ liệu miền đích.

Subword có thể giảm phụ thuộc vào từ điển phân đoạn, nhưng chất lượng phụ thuộc corpus tiếng Việt trong tokenizer training. Tokenizer đa ngôn ngữ có thể phân đoạn tiếng Việt thành nhiều mảnh hơn so với tokenizer được huấn luyện đủ dữ liệu tiếng Việt; cần đo fertility thay vì suy đoán.

### 10.3. Ngôn ngữ không dùng khoảng trắng giữa các từ

Với tiếng Trung, Nhật và một số ngôn ngữ khác, segmentation ở mức từ có thể phức tạp hơn vì ranh giới từ không được đánh dấu bằng khoảng trắng theo cách tiếng Anh. Character hoặc subword thường là lựa chọn thực tế, nhưng vẫn phải xét chữ viết, morphology và mục tiêu downstream.

### 10.4. Ngôn ngữ giàu hình thái

Trong ngôn ngữ có nhiều biến tố, một gốc từ có thể xuất hiện dưới nhiều dạng. Word-level tạo nhiều entry riêng; character/subword có thể chia sẻ một phần hình thái giữa các dạng. Tuy nhiên, subword học theo tần suất không nhất thiết trùng morpheme đúng về mặt ngôn ngữ học.

### 10.5. Code, URL, emoji và văn bản hỗn hợp

Dữ liệu thực tế có thể trộn:
- ngôn ngữ tự nhiên;
- mã nguồn;
- URL/email;
- số, đơn vị và ký hiệu;
- emoji;
- tên sản phẩm và ID.

Tokenizer cần được đánh giá trên các nhóm này. Chuẩn hóa quá mạnh có thể phá cú pháp code, URL hoặc mã định danh. Một pipeline có thể giữ nguyên một số span đặc biệt hoặc dùng token đặc biệt cho URL, timestamp và markup.

## 11. Unicode normalization và tiền xử lý

### 11.1. NFC và NFD

Unicode cho phép một ký tự hiển thị được biểu diễn bằng nhiều chuỗi code point tương đương. NFC thường kết hợp các tổ hợp có thể thành code point dựng sẵn; NFD phân rã chúng thành ký tự nền và dấu kết hợp.

Nếu train dùng NFC nhưng inference không chuẩn hóa, cùng một văn bản nhìn giống nhau có thể tạo token ID khác nhau. Vì vậy normalization phải thống nhất ở train, validation, test và serving.

Ví dụ Python:

~~~python
import unicodedata

text = "Tiếng Việt"

text_nfc = unicodedata.normalize("NFC", text)
text_nfd = unicodedata.normalize("NFD", text)

print(text_nfc == text_nfd)  # Có thể False ở mức code point
print(text_nfc)              # Hiển thị nội dung
print(text_nfd)
~~~

Không nên dùng việc hai chuỗi có thể so sánh khác nhau làm kết luận chúng khác nghĩa. Cần phân biệt equality của code point với cách hiển thị và ngữ nghĩa.

### 11.2. Lowercase và bỏ dấu

Lowercase có thể hữu ích nếu nhiệm vụ không phân biệt hoa/thường, nhưng có thể làm mất tín hiệu trong tên riêng, mã hoặc chữ viết tắt. Bỏ dấu tiếng Việt có thể gộp các từ vốn khác nhau; chỉ thực hiện nếu sản phẩm có lý do rõ và đã đo ảnh hưởng.

### 11.3. Dấu câu, số và khoảng trắng

Quyết định có thể bao gồm:
- giữ hay tách dấu câu;
- chuẩn hóa nhiều khoảng trắng;
- giữ dấu thập phân, dấu phân cách hàng nghìn;
- xử lý số điện thoại, ngày tháng và mã sản phẩm;
- giữ newline trong văn bản có cấu trúc;
- giữ hoặc chuẩn hóa apostrophe, hyphen và ký tự đặc biệt.

Không có một pipeline tiền xử lý tối ưu cho mọi miền. Phải ghi lại các bước và áp dụng nhất quán.

## 12. Căn chỉnh nhãn khi tokenizer tách một từ thành nhiều token

Đây là vấn đề quan trọng trong sequence labeling như NER, POS tagging hoặc extraction.

Giả sử nhãn được gán theo từ:

~~~text
Từ:      ["Nguyễn", "Văn", "An"]
Nhãn:    ["B-PER", "I-PER", "I-PER"]
~~~

Subword tokenizer có thể tách một từ thành nhiều mảnh. Khi đó cần quy tắc căn chỉnh:
- gán nhãn chỉ cho subword đầu tiên, các subword còn lại dùng ignore index;
- hoặc lan truyền nhãn sang mọi subword theo quy tắc BIO phù hợp;
- hoặc dự đoán ở mức subword rồi gộp về span/từ gốc.

Với BIO tagging, nếu một từ được tách thành nhiều subword và nhãn gốc là B-PER, thường subword đầu nhận B-PER, các subword tiếp theo nhận I-PER; tuy nhiên phải thống nhất với decoder và evaluation script. Không được tính các subword padding hoặc special tokens như từ thật.

Tokenizer nên cung cấp offset mapping từ token về span ký tự gốc nếu downstream cần trích xuất vị trí. Với byte-level tokenizer, offset có thể cần quy đổi từ byte offset sang character offset để giao diện hiển thị đúng vị trí Unicode.

## 13. Thực hành Python: so sánh tokenization cơ bản

### 13.1. Chuẩn hóa và tách code point

~~~python
import unicodedata


def normalize_text(text):
    return unicodedata.normalize("NFC", text)


def codepoint_tokens(text):
    return list(normalize_text(text))


sample = "Tôi học AI."
print(codepoint_tokens(sample))
~~~

Hàm trên tạo token theo Unicode code point sau NFC, không phải grapheme cluster. Nếu cần grapheme cluster, dùng thư viện hỗ trợ Unicode grapheme segmentation theo chuẩn tương ứng.

### 13.2. Word tokenization đơn giản

~~~python
import re


def whitespace_tokens(text):
    return text.split()


def simple_punctuation_tokens(text):
    # Ví dụ đơn giản: tách chuỗi chữ/số và dấu câu riêng.
    return re.findall(r"\w+|[^\w\s]", text, flags=re.UNICODE)


print(whitespace_tokens("Tôi đang học xử lý ngôn ngữ tự nhiên."))
print(simple_punctuation_tokens("Hello, world!"))
~~~

Đây không phải Vietnamese word segmenter. Regex này tách theo nhóm ký tự chữ/số và dấu câu; nó không nhận diện các từ ghép tiếng Việt.

### 13.3. Byte tokenization

~~~python
def utf8_byte_tokens(text):
    return list(text.encode("utf-8"))


def decode_utf8_bytes(byte_ids):
    return bytes(byte_ids).decode("utf-8")


sample = "Việt Nam"
byte_ids = utf8_byte_tokens(sample)
reconstructed = decode_utf8_bytes(byte_ids)

assert reconstructed == sample
print(byte_ids)
~~~

Trong ví dụ, toàn bộ chuỗi byte được giải mã cùng nhau. Nếu chia byte thành các chunk tùy ý, một chunk có thể kết thúc giữa một code point UTF-8 và không giải mã độc lập được; hệ thống streaming cần buffer byte cho tới khi có sequence hợp lệ.

### 13.4. Vocabulary và unknown token ở mức từ

~~~python
from collections import Counter


PAD_ID = 0
UNK_ID = 1


def build_word_vocab(texts, min_frequency=1):
    counts = Counter()
    for text in texts:
        counts.update(whitespace_tokens(text))

    vocab = {"<PAD>": PAD_ID, "<UNK>": UNK_ID}

    for token, count in counts.most_common():
        if count >= min_frequency and token not in vocab:
            vocab[token] = len(vocab)

    return vocab


def encode_words(text, vocab):
    return [
        vocab.get(token, UNK_ID)
        for token in whitespace_tokens(text)
    ]


train_texts = [
    "mô hình học sâu",
    "mô hình xử lý ảnh",
]
vocab = build_word_vocab(train_texts)
ids = encode_words("mô hình học văn bản", vocab)
print(vocab)
print(ids)
~~~

Từ “văn” hoặc “bản” có thể thành UNK nếu không có trong vocabulary. Trong ứng dụng thật, cần kiểm tra UNK rate và cân nhắc subword/byte fallback. Vocabulary phải được lưu cùng model artifact.

### 13.5. Embedding lookup với PyTorch

~~~python
import torch
from torch import nn

vocab_size = 1000
embedding_dim = 64
embedding = nn.Embedding(
    num_embeddings=vocab_size,
    embedding_dim=embedding_dim,
    padding_idx=0,
)

token_ids = torch.tensor([
    [12, 35, 8, 0],
    [91, 7, 0, 0],
], dtype=torch.long)

vectors = embedding(token_ids)

print(token_ids.shape)  # [B, T] = [2, 4]
print(vectors.shape)    # [B, T, D] = [2, 4, 64]
~~~

Padding ID 0 có embedding được giữ theo quy ước padding của PyTorch. Khi đưa batch vào Transformer/RNN, vẫn cần attention mask hoặc lengths để padding không ảnh hưởng đến kết quả. Chỉ đặt padding_idx không tự động tạo mask cho toàn bộ kiến trúc.

## 14. Đánh giá tokenizer trước khi chọn

Không nên chỉ nhìn vocabulary size. Cần đánh giá tokenizer trên corpus đại diện và cùng preprocessing.

### 14.1. Vocabulary size

- Số token trong vocabulary.
- Số special tokens.
- Tỷ lệ token thực sự được dùng.
- Tỷ lệ token hiếm hoặc không xuất hiện trong tập đánh giá.

Vocabulary quá lớn có thể tăng embedding/output parameters; quá nhỏ có thể làm từ bị phân mảnh nhiều.

### 14.2. OOV và coverage

Với word-level, đo:
- tỷ lệ từ không có trong vocabulary;
- tỷ lệ văn bản chứa ít nhất một UNK;
- coverage theo domain, ngôn ngữ và nhóm từ hiếm.

Với character/subword/byte, OOV có thể thấp hoặc không có theo cơ chế fallback, nhưng điều đó không có nghĩa biểu diễn hiệu quả. Một từ được phân thành 20 mảnh vẫn được biểu diễn nhưng có thể tốn context và làm mô hình khó học.

### 14.3. Fertility và sequence length

**Fertility** có thể định nghĩa là số subword token trung bình trên mỗi từ gốc:

\[
\mathrm{Fertility}
=\frac{\text{tổng số subword tokens}}
{\text{tổng số từ gốc}}.
\]

Cần ghi rõ cách xác định “từ gốc” cho ngôn ngữ đang xét. Với tiếng Việt, nếu đếm theo whitespace syllable hay lexical word, fertility sẽ khác nhau.

Đo thêm:
- tokens/character;
- tokens/word;
- mean và p95 sequence length;
- tỷ lệ văn bản vượt context window;
- tỷ lệ bị truncate;
- padding ratio theo batch.

### 14.4. Chất lượng downstream

Cuối cùng, huấn luyện hoặc fine-tune mô hình trên cùng protocol để đo:
- accuracy/F1 cho classification;
- precision/recall/span F1 cho NER;
- perplexity hoặc negative log-likelihood cho language modeling;
- BLEU/COMET hoặc metric phù hợp cho dịch máy;
- latency, throughput, memory và năng lượng nếu triển khai.

Không thể kết luận tokenizer tốt hơn chỉ vì tạo ít token hơn. Một tokenizer ít token có thể gộp các đơn vị quan trọng; một tokenizer nhiều token có thể giữ hình thái tốt hơn nhưng làm tăng chi phí.

## 15. Chọn cách biểu diễn theo tình huống

| Tình huống | Cách biểu diễn nên cân nhắc | Lý do và điều cần kiểm tra |
| --- | --- | --- |
| Corpus nhỏ, miền từ vựng cố định | Word-level | Dễ triển khai, nhưng kiểm tra OOV và vocabulary growth |
| Văn bản nhiều từ mới/tên riêng | Subword hoặc byte fallback | Có thể phân rã từ chưa gặp |
| Tiếng Việt đa miền | Subword đa ngôn ngữ hoặc tokenizer Việt | Đo segmentation, fertility, coverage và chất lượng |
| Phân tích typo/chuỗi ký tự | Character hoặc byte | Giữ chi tiết chính tả và ký hiệu |
| Đầu vào đa ngôn ngữ, Unicode đa dạng | Subword/byte-level | Coverage rộng, nhưng đo sequence length |
| Mô hình context hạn chế | Word/subword hiệu quả | Giữ được nhiều nội dung trong context window |
| Nhận diện chuỗi code/ID | Byte/subword hoặc tokenizer chuyên biệt | Bảo toàn ký hiệu và pattern |
| Mô hình học hình thái ở mức ký tự | Character/subword | Chia sẻ cấu trúc giữa biến thể từ |

### 15.1. Khi nào word-level hợp lý?

Word-level có thể phù hợp nếu:
- miền dữ liệu ổn định;
- vocabulary được kiểm soát;
- từ hiếm/OOV ít;
- sequence length là ưu tiên;
- segmentation có chất lượng tốt.

Cần có chiến lược OOV và kiểm tra khi sản phẩm gặp tên riêng, thuật ngữ mới hoặc domain shift.

### 15.2. Khi nào subword là lựa chọn thực tế?

Subword thường là điểm khởi đầu tốt cho language model đa dạng vì cân bằng vocabulary và sequence length. Tuy nhiên, phải đánh giá:
- ngôn ngữ có đủ đại diện trong tokenizer training corpus không;
- từ ghép/biến hình có bị phân mảnh quá mức không;
- max context có chứa đủ văn bản không;
- tokenizer có xử lý Unicode và byte fallback đúng không.

### 15.3. Khi nào byte hoặc character đáng cân nhắc?

Character/byte hữu ích khi dữ liệu có nhiều chuỗi lạ, typo, mã định danh hoặc không muốn phụ thuộc từ điển. Đổi lại, sequence dài hơn; cần kiến trúc và ngân sách compute phù hợp. Byte-level BPE thường là một thỏa hiệp giữa coverage byte và token length.

## 16. Các lỗi thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Đồng nhất code point với ký tự hiển thị | Tách dấu kết hợp/emoji thành mảnh khó xử lý | Xác định grapheme/code point và Unicode normalization |
| Dùng whitespace split như Vietnamese word segmentation | Tách sai từ ghép nhiều tiếng | Dùng word segmenter hoặc subword phù hợp |
| Bỏ dấu tiếng Việt tùy tiện | Gộp các từ có nghĩa khác nhau | Giữ dấu, chỉ normalize theo quy tắc đã đánh giá |
| Vocabulary word-level quá lớn | Tăng embedding và OOV ở tail | Giới hạn vocab, subword hoặc byte fallback |
| Vocabulary subword quá nhỏ | Từ bị chia quá nhiều mảnh | Đo fertility và thử vocabulary size |
| Vocabulary quá lớn | Tăng embedding/softmax và token hiếm | Chọn size theo quality/compute tradeoff |
| Dùng tokenizer khác model lúc inference | Token ID sai, đầu ra hỏng | Version tokenizer cùng model artifact |
| Không thống nhất NFC/NFD | Cùng văn bản có token ID khác | Normalize giống nhau ở mọi stage |
| Cắt chuỗi byte tùy tiện | Chunk có thể không phải UTF-8 hợp lệ | Buffer byte và giải mã theo sequence hoàn chỉnh |
| Đổi tokenizer sau khi train | Embedding ID không còn khớp | Huấn luyện lại hoặc có quy trình chuyển đổi có kiểm chứng |
| Không căn chỉnh nhãn subword | NER/POS labels sai vị trí | Dùng offset mapping và quy tắc label alignment |
| Đánh giá chỉ bằng số token | Bỏ qua downstream quality | Đo task metrics và runtime |
| Fit vocabulary trên test mà không ghi protocol | Rò rỉ thống kê hoặc thay đổi thiết lập đánh giá | Fit trên train theo giao thức đã công bố |
| Không mask padding | Padding ảnh hưởng loss/attention | Dùng attention mask, lengths hoặc ignore_index |

## 17. Bài tập và tự đối chiếu

### 17.1. Đề bài

1. Giải thích khác biệt giữa token, vocabulary và token ID. Một token có luôn tương ứng một từ không?
2. Vocabulary có 40.000 token và embedding dimension 512. Tính số tham số của embedding matrix.
3. Một từ mới không có trong word vocabulary được xử lý thế nào? Nêu hai cách giảm vấn đề OOV.
4. Vì sao whitespace tokenization không luôn tương đương word segmentation trong tiếng Việt? Cho ví dụ.
5. Phân biệt Unicode code point và grapheme cluster. Vì sao character-level tokenizer cần quan tâm?
6. UTF-8 dùng bao nhiêu byte cho một code point? Nêu khoảng số byte và giải thích vì sao byte thuần tạo chuỗi dài.
7. Mô tả các bước merge của BPE ở mức khái quát.
8. Phân biệt byte-level BPE với byte thuần.
9. Fertility là gì? Nếu tokenizer A có fertility 1,2 và B có fertility 2,4 theo cùng quy ước, điều gì có thể suy ra và điều gì chưa thể kết luận?
10. Với Transformer attention chuẩn, sequence length tăng từ 100 lên 200. Thành phần attention theo cặp vị trí thay đổi xấp xỉ bao nhiêu lần?
11. Một từ được subword tokenizer tách thành ba mảnh trong bài toán NER. Nêu một quy tắc căn chỉnh nhãn hợp lệ.
12. Một tokenizer có OOV rate gần 0 nhưng p95 sequence length rất lớn. Vì sao chưa thể kết luận tokenizer đó tốt?

### 17.2. Tự đối chiếu

1. Token là đơn vị tokenizer tạo ra; vocabulary là tập token hợp lệ; token ID là số nguyên dùng để tra token trong vocabulary. Token có thể là ký tự, từ, subword, byte hoặc special token.
2. \(40\,000\times512=20\,480\,000\) tham số.
3. Word-level có thể ánh xạ sang UNK; giảm OOV bằng vocabulary lớn hơn, subword segmentation, character/byte fallback hoặc metadata encoder cho từ mới.
4. Khoảng trắng tiếng Việt thường phân tách tiếng viết, còn từ vựng có thể gồm nhiều tiếng. Ví dụ “học sinh” là một đơn vị từ vựng nhưng whitespace split tạo “học” và “sinh”.
5. Code point là đơn vị mã Unicode; grapheme cluster là đơn vị người dùng cảm nhận như một ký tự hiển thị, có thể gồm nhiều code point. Nếu không xác định rõ, dấu kết hợp/emoji có thể bị tách ngoài ý muốn.
6. Một code point UTF-8 dùng từ 1 đến 4 byte. Ký tự ngoài ASCII thường dùng nhiều byte, nên số byte token thường lớn hơn số ký tự code point.
7. Khởi tạo ký hiệu, đếm cặp liền kề, chọn cặp theo tiêu chí merge, ghép thành token mới, cập nhật corpus và lặp đến ngưỡng vocabulary/merge.
8. Byte thuần dùng từng byte làm token, vocabulary cơ sở 256 giá trị. Byte-level BPE bắt đầu từ byte rồi ghép các chuỗi byte phổ biến thành token lớn hơn.
9. Fertility là số subword trung bình trên mỗi từ theo một quy ước đếm. A phân đoạn gọn hơn B trên corpus đo; chưa thể kết luận A tốt hơn vì cần kiểm tra quality, OOV/coverage, fairness theo ngôn ngữ và chi phí runtime.
10. Số cặp vị trí tăng từ \(100^2\) lên \(200^2\), xấp xỉ 4 lần.
11. Có thể gán nhãn B-PER cho subword đầu và I-PER cho hai subword sau, nếu quy tắc BIO và evaluation script của hệ thống thống nhất cách căn chỉnh này.
12. OOV thấp chỉ nói mọi đầu vào có thể biểu diễn; chuỗi quá dài có thể tăng latency, memory, padding và truncate context. Cần đo downstream quality và runtime.

## 18. Checklist lựa chọn và triển khai tokenizer

- [ ] Đã xác định đơn vị token: code point, grapheme, từ, subword hay byte.
- [ ] Đã quy định Unicode normalization và áp dụng giống nhau ở train/inference.
- [ ] Đã chọn word segmentation phù hợp ngôn ngữ, đặc biệt với tiếng Việt.
- [ ] Đã xác định xử lý dấu, chữ hoa, dấu câu, số, URL, emoji và code.
- [ ] Đã ghi vocabulary size, special tokens, UNK và padding ID.
- [ ] Đã đo OOV/coverage hoặc byte fallback trên dữ liệu đại diện.
- [ ] Đã đo fertility, mean/p95 sequence length và tỷ lệ truncate.
- [ ] Đã kiểm tra chi phí embedding, softmax, attention và padding.
- [ ] Đã căn chỉnh nhãn và offset khi một từ thành nhiều subword.
- [ ] Đã lưu tokenizer artifact/version cùng model.
- [ ] Đã đánh giá downstream metrics trên cùng split và protocol.
- [ ] Đã benchmark latency, throughput và memory trong runtime mục tiêu.
- [ ] Đã kiểm tra dữ liệu đa ngôn ngữ, tên riêng, từ mới và domain shift.

**Kết luận:** Ký tự và byte tối đa hóa khả năng biểu diễn chuỗi lạ nhưng thường tạo chuỗi dài; word-level tạo chuỗi ngắn nhưng phụ thuộc vocabulary và segmentation; subword cân bằng khả năng bao phủ từ mới với độ dài chuỗi. Với tiếng Việt, cần phân biệt tiếng viết và từ vựng, đồng thời xử lý Unicode nhất quán. Lựa chọn tokenizer nên dựa trên **coverage, fertility, context length, chất lượng downstream và chi phí triển khai**, không chỉ vocabulary size hoặc số token trung bình.
