# Xử lý độ dài văn bản, cắt đoạn và tổng hợp thông tin nhiều đoạn

Mô hình ngôn ngữ thường có giới hạn về số token mà nó có thể xử lý trong một lần gọi. Một tài liệu dài hơn giới hạn đó cần được rút gọn, chia thành nhiều đoạn hoặc xử lý bằng kiến trúc hỗ trợ ngữ cảnh dài. Quyết định này ảnh hưởng trực tiếp đến thông tin mô hình nhìn thấy, chất lượng dự đoán, chi phí tính toán và khả năng truy vết kết quả.

**Truncation** loại bỏ một phần văn bản để vừa giới hạn. **Chunking** chia tài liệu thành nhiều đoạn có thể xử lý riêng. **Aggregation** kết hợp các biểu diễn hoặc kết quả của nhiều đoạn thành một dự đoán ở cấp tài liệu hoặc một đầu ra thống nhất. Ba thao tác có thể được dùng riêng hoặc kết hợp, tùy nhiệm vụ.

Bài học thuộc chương **Biểu diễn văn bản** trong module **AI_DEEP_LEARNING**. Nội dung phục vụ thiết kế, huấn luyện và đánh giá mạng nơ-ron cho văn bản cùng các loại dữ liệu khác; đồng thời giúp so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu qua kết quả thực nghiệm.

> **Nguyên tắc:** Giới hạn độ dài phải được tính theo tokenizer và cấu hình model, không theo số ký tự hoặc số từ. Chia đoạn tốt phải giữ được ngữ cảnh cần thiết; tổng hợp tốt phải đưa ra quyết định ở đúng cấp độ của nhãn và nhiệm vụ.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt giới hạn token, context window, số token nội dung và số token đặc biệt.
2. Ước lượng ngân sách token cho input, prompt, output và metadata.
3. Chọn truncation strategy phù hợp khi chỉ một phần văn bản được giữ lại.
4. Thiết kế fixed-size chunking, sliding window, overlap và semantic chunking.
5. Chọn chunk size và stride dựa trên độ dài ngữ cảnh, chi phí và nhiệm vụ.
6. Bảo toàn thứ tự, offset, nguồn và metadata khi chia tài liệu.
7. Tổng hợp chunk embeddings, logits, nhãn và các trích đoạn bằng pooling hoặc hierarchical models.
8. Phân biệt nhãn ở cấp chunk với nhãn ở cấp tài liệu.
9. Thiết kế pipeline cho classification, token labeling, question answering và summarization trên văn bản dài.
10. Viết ví dụ Python/PyTorch với tokenizer và xử lý nhiều chunk.
11. Đánh giá chất lượng, độ phủ thông tin, latency và chi phí của pipeline nhiều đoạn.
12. Tránh leakage khi chia tập dữ liệu gồm các chunk từ cùng một tài liệu.

## 2. Vì sao văn bản dài là một bài toán riêng?

Một tài liệu dài có thể chứa thông tin quan trọng phân bố ở nhiều nơi:

- Tiêu đề hoặc phần mở đầu xác định chủ đề;
- Một điều kiện quan trọng nằm giữa tài liệu;
- Kết luận hoặc ngoại lệ nằm ở cuối;
- Một câu chỉ có nghĩa khi đọc cùng đoạn trước đó;
- Một bảng, chú thích hoặc định nghĩa bổ sung thông tin cho đoạn văn;
- Các phần lặp lại hoặc không liên quan chiếm nhiều token.

Nếu cắt tùy tiện, mô hình có thể chỉ thấy phần đầu và bỏ lỡ điều kiện quyết định. Nếu chia quá nhỏ, mỗi chunk mất ngữ cảnh. Nếu overlap quá lớn, hệ thống xử lý lặp lại nhiều nội dung và có thể đếm trùng bằng chứng. Nếu tổng hợp đơn giản bằng trung bình, tín hiệu hiếm nhưng quan trọng có thể bị pha loãng.

Do đó, xử lý văn bản dài gồm ba câu hỏi:

1. **Giữ phần nào?** Truncation, chunk boundary và overlap quyết định nội dung được đưa vào.
2. **Mô hình hóa từng phần ra sao?** Encoder, embedding, classifier hoặc generator xử lý chunk.
3. **Kết hợp các phần thế nào?** Pooling, attention, hierarchical encoder, retrieval/ranking hoặc map-reduce tạo kết quả toàn tài liệu.

## 3. Đơn vị độ dài: ký tự, từ và token

### 3.1. Vì sao không đếm ký tự?

Tokenizer có thể chia một từ thành nhiều token hoặc gộp một chuỗi ký tự thành một token. Số token phụ thuộc:

- Ngôn ngữ và hệ chữ;
- Dấu câu, khoảng trắng và ký hiệu;
- Từ hiếm, tên riêng và mã định danh;
- Tokenizer và vocabulary của model;
- Các token đặc biệt như BOS, EOS, SEP và task markers.

Tiếng Việt có dấu, từ ghép, dấu câu và cách viết tên riêng đa dạng; số ký tự hoặc số từ không thể thay thế phép đếm token của tokenizer đang dùng.

### 3.2. Context window

Context window là số token tối đa mà một cấu hình model có thể xử lý trong một lần forward/generation. Với một tác vụ sinh văn bản, ngân sách context cần bao gồm các thành phần:

\[
L_{\mathrm{input}}+L_{\mathrm{prompt}}+L_{\mathrm{special}}+
L_{\mathrm{reserved\ output}}
\le L_{\mathrm{context}}.
\]

Tùy API/model, output token có thể dùng chung context budget với input hoặc được giới hạn riêng nhưng vẫn chịu giới hạn tổng. Phải đọc đúng model config và serving API.

### 3.3. Ví dụ ngân sách

Giả sử context window là 8.192 token. Một request cần:

- System/task instructions: 500 token;
- Metadata và câu hỏi: 300 token;
- Nội dung tài liệu: biến đổi;
- Output dự kiến: dành trước 1.000 token;
- Special tokens và format overhead: 100 token.

Ngân sách tối đa cho nội dung tài liệu:

\[
8192-500-300-1000-100=6292.
\]

Nếu nội dung dài hơn, phải giảm phần tài liệu, chia thành nhiều chunk hoặc dùng model/context khác. Đây chỉ là ví dụ số học; overhead thực phải đo bằng tokenizer/API.

### 3.4. Đếm token đúng cách

Với Hugging Face tokenizer:

~~~python
from transformers import AutoTokenizer

tokenizer = AutoTokenizer.from_pretrained("bert-base-multilingual-cased")

text = "Mô hình cần xử lý văn bản dài bằng nhiều đoạn."
encoded = tokenizer(
    text,
    add_special_tokens=True,
    truncation=False,
)

print("Token count:", len(encoded["input_ids"]))
print(tokenizer.convert_ids_to_tokens(encoded["input_ids"]))
~~~

Đếm có hoặc không có special tokens phải nhất quán với cách model nhận input. Với chat model, cần dùng chat template chính thức để tính token của role markers và cấu trúc hội thoại.

## 4. Phân biệt truncation, chunking và long-context modeling

| Cách xử lý | Ý tưởng | Ưu điểm | Rủi ro/chi phí |
|---|---|---|---|
| Truncation | Bỏ phần vượt giới hạn | Đơn giản, ít compute | Mất thông tin |
| Chunking độc lập | Chia tài liệu và xử lý từng đoạn | Bao phủ toàn tài liệu, dễ batch | Mất ngữ cảnh giữa chunk, cần aggregation |
| Sliding window | Các chunk chồng lấn | Giữ ngữ cảnh quanh ranh giới | Tính lặp và chi phí tăng |
| Hierarchical model | Encode chunk rồi encode chuỗi chunk | Mô hình hóa quan hệ toàn tài liệu | Thêm tầng và huấn luyện phức tạp |
| Long-context architecture | Xử lý chuỗi dài trong một model | Có thể giữ liên hệ xa trực tiếp | Memory/compute và giới hạn vẫn tồn tại |
| Retrieval-based | Chọn đoạn liên quan truy vấn | Giảm input không liên quan | Có thể bỏ sót bằng chứng không được retrieve |

Không có cách nào tốt nhất cho mọi tác vụ. Phân loại tài liệu, tìm câu trả lời có bằng chứng, trích xuất thực thể và tóm tắt dài cần tiêu chí chia đoạn và tổng hợp khác nhau.

## 5. Truncation: khi nào và cắt như thế nào?

Truncation hữu ích khi:

- Nhiệm vụ chủ yếu phụ thuộc một vùng văn bản;
- Input dài hơn giới hạn một chút;
- Cần baseline đơn giản;
- Có thể xác định phần không cần thiết bằng quy tắc rõ ràng.

### 5.1. Cắt đầu (keep beginning)

Giữ phần đầu thường phù hợp khi nội dung quan trọng nằm ở tiêu đề, abstract, phần mô tả hoặc các trường đầu vào. Tuy nhiên, các kết luận, điều khoản và ngoại lệ cuối tài liệu có thể bị bỏ qua.

### 5.2. Cắt cuối (keep end)

Giữ phần cuối có ích khi phần cuối chứa kết luận, trạng thái mới nhất hoặc câu trả lời. Nhưng có thể mất định nghĩa, chủ thể và bối cảnh ở phần đầu.

### 5.3. Cắt hai đầu (head-tail)

Giữ một phần đầu và một phần cuối. Cách này hữu ích khi tài liệu có cấu trúc mở đầu/kết luận rõ, nhưng có thể bỏ mất bằng chứng quan trọng ở giữa.

### 5.4. Truncation theo cặp văn bản

Với input gồm câu hỏi và tài liệu, không nên để tokenizer tự cắt phần quan trọng theo mặc định mà không kiểm tra. Có thể:

- Giữ toàn bộ câu hỏi;
- Cắt phần tài liệu theo ngân sách còn lại;
- Chia tài liệu thành nhiều chunk rồi chạy từng chunk với câu hỏi;
- Dùng retrieval để chọn đoạn liên quan.

Trong Hugging Face, truncation strategy cho cặp sequence có thể là longest_first, only_first hoặc only_second. Chọn đúng sequence cần giữ; nếu câu hỏi ngắn và tài liệu dài, thường không muốn cắt câu hỏi.

### 5.5. Truncation có thể tạo bias

Nếu luôn giữ đầu tài liệu, mô hình có thể học rằng thông tin ở đầu quan trọng hơn. Nếu nhãn thường được nêu ở phần kết luận, giữ đầu sẽ làm dataset khó hơn một cách có hệ thống. Phân tích vị trí bằng chứng trong dữ liệu trước khi chọn chính sách cắt.

## 6. Fixed-size chunking

Fixed-size chunking chia token sequence thành các đoạn có tối đa K token.

Với token IDs:

\[
X=(x_1,\ldots,x_T),
\]

chunk thứ \(i\) có thể là:

\[
C_i=X[iK:(i+1)K].
\]

Nếu không overlap, các đoạn liền nhau không lặp token.

### 6.1. Ưu điểm

- Dễ cài đặt và dự đoán số chunk;
- Dễ batch các đoạn cùng độ dài;
- Phù hợp làm baseline;
- Không phụ thuộc parser cấu trúc tài liệu.

### 6.2. Hạn chế

- Có thể cắt giữa câu, bảng, danh sách hoặc đoạn code;
- Một định nghĩa có thể nằm ở chunk trước, ví dụ nằm ở chunk sau;
- Boundary không trùng với ranh giới ngữ nghĩa;
- Chunk cuối thường ngắn, gây padding nếu batch riêng.

### 6.3. Chọn K

K phải nhỏ hơn giới hạn model sau khi trừ special tokens và prompt overhead. Chunk lớn giữ nhiều ngữ cảnh nhưng tăng memory và có thể khiến nội dung không liên quan chiếm chỗ. Chunk nhỏ tăng số lượng đoạn, overhead và độ khó tổng hợp.

Không chọn K chỉ theo mức tối đa model chấp nhận. Nên thử một số kích thước và đánh giá chất lượng downstream, latency, memory và chi phí.

## 7. Sliding window và overlap

Sliding window dùng chunk có độ dài K và stride S, với \(S<K\). Overlap là:

\[
O=K-S.
\]

Ví dụ K=512, S=384 thì overlap là 128 token.

### 7.1. Vì sao overlap hữu ích?

Nếu một câu hoặc đoạn bằng chứng nằm sát ranh giới chunk, chunk trước có thể chứa nửa đầu và chunk sau chứa nửa cuối. Overlap làm tăng khả năng ít nhất một chunk chứa đủ ngữ cảnh cục bộ.

Overlap cũng giúp token labeling và span extraction có thêm ngữ cảnh hai bên.

### 7.2. Chi phí do overlap

Với tài liệu dài T, số chunk xấp xỉ:

\[
N=
\begin{cases}
1,&T\le K,\\
1+\left\lceil\frac{T-K}{S}\right\rceil,&T>K.
\end{cases}
\]

Số token được xử lý có thể gần \(NK\), lớn hơn T. Khi S giảm, overlap tăng, số chunk và compute tăng.

### 7.3. Ví dụ

Tài liệu 1.600 token, K=512, S=384:

- Chunk 1: token 0–511;
- Chunk 2: token 384–895;
- Chunk 3: token 768–1279;
- Chunk 4: token 1152–1599.

Các chunk liên tiếp overlap 128 token. Tổng số token xử lý là 512+512+512+448=1.984, nhiều hơn 1.600 token gốc.

### 7.4. Chọn overlap

Overlap nên dựa trên:

- Độ dài câu/đoạn và cấu trúc bằng chứng;
- Nhiệm vụ cần context hai phía hay không;
- Mức độ phụ thuộc giữa các câu;
- Chi phí inference;
- Cách loại trùng khi aggregation.

Overlap quá nhỏ có thể cắt ngữ cảnh; quá lớn tạo tính lặp và làm kết quả bị thiên lệch về vùng xuất hiện trong nhiều chunk.

## 8. Semantic chunking và chia theo cấu trúc

Thay vì cắt đúng K token, semantic chunking cố gắng đặt boundary tại ranh giới có ý nghĩa:

- Tiêu đề và heading;
- Đoạn văn;
- Câu;
- Mục danh sách;
- Bảng hoặc hàng bảng;
- Điều khoản;
- Function/class trong code;
- Speaker turn trong transcript.

### 8.1. Chia theo heading và paragraph

Một chiến lược phổ biến:

1. Parse heading/section;
2. Giữ các paragraph liền nhau;
3. Thêm paragraph vào chunk đến khi gần token budget;
4. Nếu một paragraph quá dài, chia theo câu hoặc token;
5. Gắn heading cha vào metadata hoặc context prefix của chunk.

Cách này bảo toàn cấu trúc tài liệu tốt hơn cắt token thuần túy.

### 8.2. Chia theo câu

Có thể gom câu đến khi đạt ngân sách K. Cần xử lý dấu chấm trong viết tắt, số thập phân, URL và danh sách. Sentence splitter có thể sai với tiếng Việt hoặc dữ liệu chuyên ngành; nên kiểm tra mẫu thực tế.

### 8.3. Chunking theo ngữ nghĩa

Một phương pháp nâng cao tạo embedding cho câu/đoạn, sau đó đặt boundary khi độ tương đồng giữa các đoạn liên tiếp giảm mạnh. Phương pháp này có thể gom nội dung cùng chủ đề, nhưng phụ thuộc embedding model, threshold và chi phí tính embedding.

### 8.4. Giữ cấu trúc cha-con

Một chunk nên lưu:

- Document ID;
- Section/heading path;
- Chunk index;
- Token start/end;
- Character start/end nếu có;
- Source/page/table identifiers;
- Nội dung gốc;
- Overlap/coverage metadata.

Metadata giúp khôi phục vị trí bằng chứng, gộp kết quả và trích dẫn nguồn.

## 9. Chunk size, stride và token budget

Không có K và S phổ quát. Một thiết kế thực nghiệm có thể thử:

| Cấu hình | Chunk size K | Stride S | Overlap O | Đặc điểm |
|---|---:|---:|---:|---|
| Ngắn | 256 | 192 | 64 | Nhiều đoạn, ngữ cảnh hẹp |
| Trung bình | 512 | 384 | 128 | Cân bằng trong nhiều tác vụ |
| Dài | 1.024 | 896 | 128 | Ít chunk, ngữ cảnh rộng |
| Không overlap | 512 | 512 | 0 | Ít compute, rủi ro boundary |

Các giá trị là điểm bắt đầu để thử, không phải khuyến nghị cố định. Model có context limit thấp hơn thì phải giảm K; nếu prompt hoặc task markers chiếm nhiều token, content budget cũng phải giảm.

### 9.1. Ước lượng số chunk

Với T=10.000, K=512, S=384:

\[
N=1+\left\lceil\frac{10000-512}{384}\right\rceil
=1+\lceil24{,}7083\rceil=26.
\]

Số chunk thực tế cần kiểm tra ở chunk cuối và quy tắc padding; không được suy ra chỉ từ công thức rồi bỏ qua boundary.

### 9.2. Chọn K bằng validation

Có thể so sánh các cấu hình K/S trên cùng train/validation split. Theo dõi:

- Task metric;
- Số chunk/tài liệu;
- Tokens processed;
- Latency p50/p95;
- Peak memory;
- Tỷ lệ tài liệu vượt giới hạn;
- Tỷ lệ bằng chứng bị chia qua boundary;
- Tỷ lệ output trùng lặp.

Không chọn K theo test metric. Nếu đã thử nhiều cấu hình, phải ghi ngân sách tuning.

## 10. Giữ offset và ánh xạ về tài liệu gốc

Khi mô hình trả về token span, câu trả lời hoặc thực thể, cần biết nó xuất hiện ở đâu trong tài liệu gốc.

### 10.1. Character offset

Một số fast tokenizer trả **offset_mapping** cho mỗi token: cặp vị trí ký tự bắt đầu/kết thúc trong input string. Offset này hữu ích để:

- Highlight bằng chứng;
- Ghép span qua chunk;
- Truy ngược câu trả lời;
- Tạo trích dẫn;
- Loại duplicate span trong vùng overlap.

Special tokens thường có offset đặc biệt (ví dụ (0,0)); không coi chúng là span nội dung.

### 10.2. Token offset và Unicode

Với tiếng Việt có dấu, emoji hoặc ký tự Unicode nhiều code point, cần dùng đúng đơn vị offset mà tokenizer trả về (thường là character offsets theo chuỗi Python trong fast tokenizer). Không tự tính offset bằng số byte UTF-8 nếu API trả character index.

### 10.3. Offset sau normalization

Nếu văn bản được lower-case, chuẩn hóa Unicode, bỏ HTML hoặc sửa whitespace trước khi tokenize, offset có thể trỏ vào chuỗi đã chuẩn hóa thay vì nguồn gốc. Nếu cần highlight trên bản gốc, lưu mapping giữa normalized text và original text hoặc tránh transform làm thay đổi độ dài.

## 11. Tổng hợp nhiều chunk: bài toán ở cấp tài liệu

Sau khi encode từng chunk \(C_i\), ta có biểu diễn:

\[
h_i=f_\theta(C_i).
\]

Cần tạo một biểu diễn toàn tài liệu:

\[
h_{\mathrm{doc}}=g(h_1,\ldots,h_N).
\]

Hàm g có thể là pooling cố định, attention pooling, một sequence encoder hoặc một model tổng hợp bằng ngôn ngữ.

### 11.1. Mean pooling

\[
h_{\mathrm{doc}}=\frac1N\sum_{i=1}^{N}h_i.
\]

Ưu điểm đơn giản, ít tham số và ổn định. Nhược điểm là mỗi chunk có trọng số như nhau dù độ dài, chất lượng và mức liên quan khác nhau.

Có thể dùng weighted mean:

\[
h_{\mathrm{doc}}=
\frac{\sum_i w_i h_i}{\sum_i w_i},
\]

trong đó \(w_i\) có thể là số token hợp lệ, số token mới không trùng overlap hoặc trọng số relevance. Cần tránh đếm lặp token overlap nhiều lần.

### 11.2. Max pooling

\[
h_{\mathrm{doc},j}=\max_i h_{i,j}.
\]

Max pooling giữ feature mạnh xuất hiện ở bất kỳ chunk nào. Tuy nhiên, nó có thể khuếch đại nhiễu hoặc một activation bất thường. Mean và max có inductive bias khác nhau; có thể nối hai vector rồi dùng classifier.

### 11.3. Attention pooling

Học score cho từng chunk:

\[
e_i=v^\top\tanh(Wh_i+b),
\qquad
\alpha_i=\operatorname{softmax}(e_i),
\]

\[
h_{\mathrm{doc}}=\sum_i\alpha_i h_i.
\]

Attention pooling cho phép mô hình học chunk nào quan trọng với dự đoán. Có thể thêm features như vị trí, section type, chunk length hoặc query relevance.

### 11.4. Hierarchical encoder

Một encoder xử lý token trong từng chunk, sau đó một encoder thứ hai xử lý chuỗi chunk:

\[
h_i=\operatorname{ChunkEncoder}(C_i),
\]

\[
h_{\mathrm{doc}}=\operatorname{DocumentEncoder}(h_1,\ldots,h_N).
\]

Document encoder có thể là GRU, Transformer hoặc attention pooling. Cách này mô hình hóa quan hệ giữa chunk, thứ tự và ngữ cảnh cấp tài liệu.

### 11.5. So sánh

| Aggregation | Ưu điểm | Hạn chế |
|---|---|---|
| Mean | Đơn giản, rẻ | Pha loãng tín hiệu hiếm |
| Weighted mean | Tính đến độ dài/độ liên quan | Trọng số heuristic có thể sai |
| Max | Giữ feature nổi bật | Nhạy với nhiễu |
| Attention pooling | Học mức quan trọng | Cần dữ liệu và kiểm soát overfit |
| Hierarchical encoder | Học quan hệ giữa chunk | Tốn thêm compute/parameters |
| Generative map-reduce | Tạo nội dung tổng hợp dễ đọc | Có thể bỏ sót hoặc bịa nếu không kiểm chứng |

## 12. Tổng hợp logits, xác suất và nhãn chunk

Không chỉ embedding mới có thể tổng hợp. Một classifier có thể dự đoán logits \(z_i\) cho từng chunk rồi kết hợp:

- Mean logits;
- Weighted mean logits;
- Max score theo class;
- Noisy-OR trên xác suất;
- Learned document-level aggregator.

### 12.1. Mean logits

\[
z_{\mathrm{doc}}=\frac1N\sum_i z_i.
\]

Sau đó áp softmax/sigmoid tùy nhiệm vụ. Mean logits tương đương một cách tổng hợp score, không phải lúc nào cũng tương đương mean probabilities.

### 12.2. Mean probabilities

\[
p_{\mathrm{doc}}=\frac1N\sum_i p_i.
\]

Đây là trung bình các phân phối chunk. Nếu chunk length khác nhau, có thể dùng trọng số. Cần calibrate xác suất sau aggregation vì các chunk không độc lập và có overlap.

### 12.3. Max probability

\[
p_{\mathrm{doc},c}=\max_i p_{i,c}.
\]

Phù hợp một số nhiệm vụ “chỉ cần một chunk chứa bằng chứng dương”, nhưng dễ tạo false positive nếu tài liệu có nhiều chunk.

### 12.4. Noisy-OR

Với xác suất chunk \(p_i\) và giả định độc lập có điều kiện:

\[
p_{\mathrm{doc}}=1-\prod_i(1-p_i).
\]

Công thức mô hình hóa xác suất có ít nhất một chunk dương. Nhưng chunk overlap và nội dung liên quan làm các sự kiện tương quan mạnh; tăng số chunk có thể đẩy xác suất lên cao dù mỗi chunk chỉ có score vừa phải. Chỉ dùng khi giả định phù hợp và đã calibration.

### 12.5. Nhãn cấp chunk không phải nhãn cấp tài liệu

Một tài liệu được gán nhãn “có gian lận” không có nghĩa mọi chunk đều chứa gian lận. Sao chép nhãn tài liệu cho tất cả chunk tạo label noise. Cần annotation chunk-level, multiple-instance learning hoặc objective document-level để xử lý trường hợp chỉ một phần tài liệu mang bằng chứng.

## 13. Multiple-instance learning cho tài liệu dài

Trong multiple-instance learning (MIL), một tài liệu là một bag gồm nhiều chunk instances. Nhãn chỉ có ở cấp bag/document.

Ví dụ: tài liệu được gán nhãn “có điều khoản rủi ro” nếu ít nhất một chunk chứa điều khoản đó, nhưng không biết chunk nào.

Một mô hình có thể:

1. Encode từng chunk;
2. Tính score từng chunk;
3. Aggregate scores/embeddings thành bag prediction;
4. Tối ưu loss theo nhãn tài liệu.

MIL attention học trọng số chunk. Max pooling/noisy-OR là các aggregation khác. Cần thiết kế theo semantics nhãn: “có ít nhất một bằng chứng”, “mức độ chung của tài liệu” hay “tất cả phần đều cần phù hợp”.

## 14. Classification trên tài liệu dài

Có nhiều chiến lược:

### 14.1. Chunk-level classifier + document aggregation

Mỗi chunk được phân loại rồi kết hợp logits/probabilities. Dễ triển khai, nhưng nhãn chunk có thể không chính xác nếu chỉ có nhãn tài liệu.

### 14.2. Chunk encoder + document head

Encode từng chunk thành vector, rồi dùng attention/Transformer/GRU trên chuỗi vector để dự đoán nhãn tài liệu. Cách này học được vị trí và quan hệ giữa các đoạn.

### 14.3. Long-context classifier

Dùng model hỗ trợ chuỗi dài để encode toàn bộ hoặc phần lớn tài liệu trong một forward. Cách này có thể giữ tương tác trực tiếp giữa đoạn xa, nhưng compute và memory phụ thuộc kiến trúc.

### 14.4. So sánh công bằng

Giữ cùng split, pretrained source, tokenizer, label mapping và ngân sách tuning. Báo chất lượng theo độ dài tài liệu; model chỉ xử lý chunk đầu có thể suy giảm rõ trên tài liệu dài.

## 15. Question answering trên nhiều chunk

Với câu hỏi Q và tài liệu gồm chunks \(C_1,\ldots,C_N\), pipeline thường là:

1. Chia tài liệu và giữ chunk metadata/offset;
2. Xếp hạng chunk theo độ liên quan đến Q;
3. Chọn top-k chunk theo token budget;
4. Đưa câu hỏi và các chunk vào QA model;
5. Trích câu trả lời cùng bằng chứng/nguồn;
6. Gộp và loại câu trả lời trùng.

### 15.1. Extractive QA

Model dự đoán start/end token span trong một chunk. Nếu câu trả lời nằm qua boundary, có thể không tìm được span hoàn chỉnh. Overlap tăng khả năng một chunk chứa đủ span.

Khi gộp kết quả:

- Chuyển token span về character offset;
- Chuyển offset chunk về offset tài liệu;
- Loại duplicate span do overlap;
- So sánh confidence theo cùng quy ước;
- Giữ chunk/source/page để truy vết.

### 15.2. Generative QA

Model sinh câu trả lời dựa trên một hoặc nhiều chunk. Cần:

- Chọn chunk có bằng chứng;
- Đưa metadata nguồn vào prompt;
- Yêu cầu trích dẫn hoặc chỉ rõ nguồn nếu nhiệm vụ cần;
- Phân biệt bằng chứng trực tiếp với suy luận;
- Từ chối hoặc nêu thiếu dữ liệu khi không có bằng chứng.

Không nên ghép toàn bộ chunk thành prompt vượt context window. Có thể retrieve top-k hoặc dùng map-reduce để rút gọn trước khi trả lời.

### 15.3. Reranking

Embedding retrieval có thể lấy candidate chunks, sau đó cross-encoder/reranker chấm điểm query-chunk. Reranker thường chính xác hơn nhưng tốn compute hơn. Top-k phải được chọn theo recall@k, context budget và latency.

## 16. Summarization: map, reduce và refine

### 16.1. Map-reduce summarization

**Map:** tóm tắt từng chunk độc lập.

\[
s_i=\operatorname{Summarize}(C_i).
\]

**Reduce:** tổng hợp các summary:

\[
S=\operatorname{Summarize}(s_1,\ldots,s_N).
\]

Ưu điểm dễ song song hóa và mở rộng tài liệu dài. Nhược điểm là thông tin bị nén nhiều lần; các chi tiết nhỏ có thể biến mất ở map stage rồi không thể phục hồi ở reduce stage.

### 16.2. Refine/iterative summarization

Bắt đầu với summary hiện tại S, đọc chunk tiếp theo và cập nhật:

\[
S_i=\operatorname{Refine}(S_{i-1},C_i).
\]

Cách này giữ một summary tích lũy, nhưng thứ tự chunk có thể ảnh hưởng kết quả. Nếu summary ban đầu bỏ sót một chủ đề, các bước sau có thể không sửa được.

### 16.3. Summary có cấu trúc

Thay vì tóm tắt tự do từng chunk, có thể yêu cầu trích các trường:

- Chủ đề/section;
- Mệnh đề chính;
- Số liệu và đơn vị;
- Ngày tháng;
- Chủ thể;
- Điều kiện/ngoại lệ;
- Bằng chứng trích dẫn;
- Mức độ chắc chắn.

Sau đó reduce các trường có schema, xử lý xung đột và giữ nguồn. Cách này hữu ích với báo cáo, hợp đồng, hồ sơ và tài liệu kỹ thuật.

### 16.4. Kiểm soát hallucination

Map-reduce có nguy cơ thêm thông tin không có trong nguồn hoặc làm mất điều kiện quan trọng. Có thể giảm rủi ro bằng cách:

- Yêu cầu mỗi kết luận gắn với chunk/source ID;
- Giữ nguyên số liệu, đơn vị và ngày tháng;
- So sánh summary với các đoạn nguồn;
- Kiểm tra contradiction giữa các chunk;
- Đánh giá factual consistency và coverage, không chỉ độ trôi chảy.

## 17. Token-level tasks và span extraction qua boundary

Với NER, POS tagging hoặc token classification, mỗi chunk tạo nhãn theo token. Khi dùng sliding window, một token có thể xuất hiện trong nhiều chunk.

Các cách gộp:

- Chỉ lấy prediction từ chunk mà token nằm xa boundary nhất;
- Trung bình logits của các lần dự đoán token đó;
- Chọn prediction từ chunk có nhiều context hợp lệ hơn;
- Dùng center-weighted voting.

Dùng logits/probabilities để tổng hợp trước khi argmax thường giữ nhiều thông tin hơn majority vote trên nhãn cứng. Phải ánh xạ token ID/offset về vị trí tài liệu và tránh gán hai nhãn cho cùng token.

Với span extraction, span không được vượt quá vùng hợp lệ của chunk. Nếu span dài hơn chunk hoặc cắt qua boundary, cần overlap lớn hơn, boundary-aware chunking hoặc mô hình hóa nhiều chunk cùng lúc.

## 18. Hierarchical Transformer và long-context architecture

### 18.1. Hierarchical Transformer

Một thiết kế hai tầng:

1. Local encoder xử lý token trong từng chunk;
2. Global encoder xử lý vector chunk;
3. Task head dự đoán ở cấp tài liệu hoặc chuỗi.

Global encoder có thể dùng positional encoding cho chunk index và metadata section. Nếu thứ tự chunk quan trọng, không nên chỉ dùng mean pooling không vị trí.

### 18.2. Sparse/local attention

Transformer attention đầy đủ có chi phí bộ nhớ và phép tính theo độ dài chuỗi thường tăng bậc hai:

\[
O(T^2)
\]

cho ma trận attention theo chiều dài T (bỏ qua các chiều batch/head/hidden).

Một số kiến trúc dùng local window, sparse patterns, global tokens hoặc block attention để giảm số cặp tương tác. Các họ Longformer/BigBird là ví dụ về attention thưa với cấu trúc khác nhau.

### 18.3. Long context không loại bỏ mọi vấn đề

Ngay cả khi model nhận được hàng chục nghìn token:

- Attention có thể không sử dụng tốt bằng chứng ở giữa;
- Position extrapolation có thể suy giảm;
- Latency/memory tăng;
- Context bị lấp bởi nội dung không liên quan;
- Retrieval hoặc chunking vẫn có thể hữu ích.

Long-context modeling và chunking không loại trừ nhau. Một pipeline có thể dùng long-context model cho mỗi nhóm chunk rồi hierarchical aggregation trên tài liệu.

## 19. Python/Hugging Face: tạo sliding chunks và giữ metadata

Ví dụ dùng fast tokenizer để chia một văn bản thành các cửa sổ token có overlap. Tham số **return_overflowing_tokens** tạo nhiều đoạn và **stride** là số token overlap theo API tokenizer.

~~~python
from transformers import AutoTokenizer

tokenizer = AutoTokenizer.from_pretrained(
    "bert-base-multilingual-cased",
    use_fast=True,
)

document_id = "doc-001"
text = (
    "Đây là một tài liệu dài. "
    "Nội dung tiếp tục qua nhiều đoạn với các ý liên quan."
)

max_length = 128
overlap = 32

encoded = tokenizer(
    text,
    max_length=max_length,
    truncation=True,
    stride=overlap,
    return_overflowing_tokens=True,
    return_offsets_mapping=True,
    return_attention_mask=True,
)

chunks = []
for chunk_index, input_ids in enumerate(encoded["input_ids"]):
    chunks.append({
        "document_id": document_id,
        "chunk_index": chunk_index,
        "input_ids": input_ids,
        "attention_mask": encoded["attention_mask"][chunk_index],
        "offset_mapping": encoded["offset_mapping"][chunk_index],
    })

print("Number of chunks:", len(chunks))
print("First chunk tokens:", len(chunks[0]["input_ids"]))
~~~

Tham số stride và cách tính special tokens cần kiểm tra theo tokenizer/model version. Nếu dùng tokenizer pair inputs, cần xác định sequence nào được chunk và giữ nguyên câu hỏi. Offset mapping trong ví dụ gắn với chuỗi đầu vào được tokenize; special tokens thường có offset (0,0). Với batch nhiều documents, dùng **overflow_to_sample_mapping** để biết chunk thuộc document nào.

## 20. Python: semantic chunking đơn giản theo paragraph

Ví dụ dưới đây gom paragraph đến khi gần token budget. Một paragraph vượt giới hạn được chia tiếp theo token. Đây là baseline giữ cấu trúc, chưa xử lý mọi loại bảng, code block hoặc heading lồng nhau.

~~~python
def count_tokens(text, tokenizer):
    return len(tokenizer(
        text,
        add_special_tokens=False,
        truncation=False,
    )["input_ids"])


def split_long_paragraph(paragraph, tokenizer, max_tokens):
    token_ids = tokenizer(
        paragraph,
        add_special_tokens=False,
    )["input_ids"]

    pieces = []
    for start in range(0, len(token_ids), max_tokens):
        piece_ids = token_ids[start:start + max_tokens]
        pieces.append(tokenizer.decode(
            piece_ids,
            skip_special_tokens=True,
            clean_up_tokenization_spaces=False,
        ))
    return pieces


def chunk_by_paragraph(text, tokenizer, max_tokens=400):
    paragraphs = [
        part.strip()
        for part in text.split("\n\n")
        if part.strip()
    ]

    chunks = []
    current = []

    for paragraph in paragraphs:
        paragraph_tokens = count_tokens(paragraph, tokenizer)

        if paragraph_tokens > max_tokens:
            if current:
                chunks.append("\n\n".join(current))
                current = []
            chunks.extend(
                split_long_paragraph(paragraph, tokenizer, max_tokens)
            )
            continue

        candidate = "\n\n".join(current + [paragraph])
        if current and count_tokens(candidate, tokenizer) > max_tokens:
            chunks.append("\n\n".join(current))
            current = [paragraph]
        else:
            current.append(paragraph)

    if current:
        chunks.append("\n\n".join(current))

    return chunks
~~~

Trong hệ thống production, nên giữ heading cha, document ID, offsets và metadata nguồn cho từng chunk. Nếu tách paragraph dài bằng decode token IDs, whitespace hoặc normalization có thể thay đổi; với yêu cầu offset chính xác, nên chia trên character spans và lưu mapping.

## 21. PyTorch: tổng hợp chunk embeddings thành document embedding

Ví dụ giả định encoder trả một vector cho mỗi chunk. Ta dùng mean pooling có mask để bỏ chunk padding trong batch.

~~~python
import torch
import torch.nn as nn

class MeanChunkAggregator(nn.Module):
    def forward(self, chunk_embeddings, chunk_mask):
        # chunk_embeddings: (B, N, D)
        # chunk_mask: (B, N), 1 cho chunk hợp lệ, 0 cho padding
        mask = chunk_mask.to(chunk_embeddings.dtype).unsqueeze(-1)
        summed = (chunk_embeddings * mask).sum(dim=1)
        counts = mask.sum(dim=1).clamp_min(1.0)
        return summed / counts

B, N, D = 3, 5, 128
chunk_embeddings = torch.randn(B, N, D)
chunk_mask = torch.tensor([
    [1, 1, 1, 1, 1],
    [1, 1, 1, 0, 0],
    [1, 1, 0, 0, 0],
], dtype=torch.float32)

aggregator = MeanChunkAggregator()
document_embeddings = aggregator(chunk_embeddings, chunk_mask)
print(document_embeddings.shape)  # (3, 128)
~~~

Mean pooling giả định các chunk hợp lệ có trọng số bằng nhau. Nếu chunk cuối rất ngắn hoặc overlap làm nội dung lặp, cân nhắc weighted pooling dựa trên số token mới/unique hoặc dùng attention aggregator.

## 22. PyTorch: attention pooling trên chunk

~~~python
import torch
import torch.nn as nn

class AttentionChunkAggregator(nn.Module):
    def __init__(self, hidden_size):
        super().__init__()
        self.score = nn.Sequential(
            nn.Linear(hidden_size, hidden_size),
            nn.Tanh(),
            nn.Linear(hidden_size, 1, bias=False),
        )

    def forward(self, chunk_embeddings, chunk_mask):
        # chunk_embeddings: (B, N, D)
        # chunk_mask: True cho chunk hợp lệ
        scores = self.score(chunk_embeddings).squeeze(-1)
        scores = scores.masked_fill(~chunk_mask.bool(), float("-inf"))

        weights = torch.softmax(scores, dim=1)
        document_embedding = torch.sum(
            chunk_embeddings * weights.unsqueeze(-1),
            dim=1,
        )
        return document_embedding, weights

B, N, D = 2, 4, 64
embeddings = torch.randn(B, N, D)
mask = torch.tensor([[1, 1, 1, 1], [1, 1, 0, 0]], dtype=torch.bool)

aggregator = AttentionChunkAggregator(D)
doc_embedding, chunk_weights = aggregator(embeddings, mask)
print(doc_embedding.shape, chunk_weights.shape)
~~~

Mỗi tài liệu cần ít nhất một chunk hợp lệ; nếu toàn bộ chunk bị mask, softmax trên toàn giá trị âm vô cùng sẽ tạo NaN. Trong batch thực tế, loại tài liệu rỗng hoặc xử lý nhánh rỗng riêng. Attention weights là trọng số của aggregator, không tự động là lời giải thích đáng tin cậy cho quyết định model.

## 23. TensorFlow/Keras: pooling nhiều chunk

Một cách đơn giản là dùng mask-aware pooling trong Keras. Có thể sử dụng GlobalAveragePooling1D với mask được truyền từ layer hỗ trợ masking hoặc viết layer tùy chỉnh để bảo đảm quy tắc rõ ràng.

~~~python
import tensorflow as tf

class MaskedMeanChunks(tf.keras.layers.Layer):
    def call(self, inputs):
        chunk_embeddings, chunk_mask = inputs
        mask = tf.cast(chunk_mask, chunk_embeddings.dtype)
        mask = mask[..., tf.newaxis]

        total = tf.reduce_sum(chunk_embeddings * mask, axis=1)
        count = tf.reduce_sum(mask, axis=1)
        count = tf.maximum(count, 1.0)
        return total / count

batch_size = 2
num_chunks = 4
hidden_size = 64

embeddings = tf.random.normal(
    (batch_size, num_chunks, hidden_size)
)
mask = tf.constant([
    [1, 1, 1, 1],
    [1, 1, 0, 0],
], dtype=tf.float32)

document_vectors = MaskedMeanChunks()([embeddings, mask])
print(document_vectors.shape)  # (2, 64)
~~~

Ví dụ chỉ minh họa aggregation; encoder chunk có thể là BERT/Transformer. Nếu cần attention pooling, có thể xây một Dense score trên từng chunk rồi dùng mask trước softmax tương tự ví dụ PyTorch.

## 24. Xử lý overlap và loại trùng khi tổng hợp

Overlap giúp giữ ngữ cảnh nhưng khiến một số token/câu xuất hiện nhiều lần. Nếu không xử lý, hệ thống có thể:

- Đếm cùng một bằng chứng nhiều lần;
- Tăng trọng số vùng gần boundary;
- Sinh summary lặp ý;
- Tạo nhiều span trùng;
- Đẩy xác suất document-level lên quá cao.

Các cách xử lý:

1. Lưu token/character offsets và tính unique coverage.
2. Khi mean pool, dùng trọng số theo số token mới thay vì toàn chunk length.
3. Khi token labeling, chọn dự đoán từ cửa sổ có token gần tâm chunk nhất.
4. Khi extractive QA, gộp các span cùng offset và giữ score tốt nhất hoặc aggregate theo quy tắc đã định.
5. Khi summarization, deduplicate claims bằng source span hoặc semantic similarity rồi kiểm chứng nguồn.
6. Khi classification, hiệu chỉnh aggregator để overlap không làm xác suất tăng chỉ vì số chunk.

Không loại trùng chỉ dựa trên text giống nhau nếu tài liệu có hai lần lặp có ý nghĩa (ví dụ hai điều khoản giống nhau ở hai vị trí khác nhau). Giữ nguồn và vị trí để phân biệt.

## 25. Đánh giá pipeline văn bản dài

Không chỉ đo accuracy hoặc F1. Một pipeline nhiều chunk có thêm các yếu tố cần đánh giá.

### 25.1. Chất lượng tác vụ

Tùy nhiệm vụ:

- Classification: accuracy, macro/micro-F1, AUROC/PR-AUC;
- Retrieval: Recall@k, MRR, nDCG;
- Extractive QA: exact match, token F1;
- Generative QA: correctness, evidence support, citation accuracy;
- Summarization: ROUGE/chrF và đánh giá factual consistency/coverage;
- Token labeling: entity-level F1, span F1.

Metric tự động không phản ánh đầy đủ tính đúng đắn của câu trả lời dài; có thể cần đánh giá thủ công theo rubric.

### 25.2. Coverage và boundary recall

Đo xem bằng chứng quan trọng có xuất hiện đầy đủ trong ít nhất một chunk hay không. Có thể tạo annotation span evidence và tính:

\[
\operatorname{EvidenceCoverage}
=
\frac{\text{số evidence span được chứa trọn trong ít nhất một chunk}}
{\text{tổng evidence span}}.
\]

Với span quá dài hơn chunk size, coverage có thể bằng 0 dù các token đều xuất hiện rải rác; cần định nghĩa rõ “chứa trọn” hay “độ phủ token”.

### 25.3. Chi phí và latency

Ghi:

- Số chunk trung bình/p95 trên mỗi tài liệu;
- Tổng token được xử lý sau overlap;
- Latency end-to-end;
- Peak memory;
- Throughput documents/sec;
- Chi phí inference theo token/request;
- Tỷ lệ lỗi do context overflow hoặc tài liệu rỗng.

### 25.4. Đánh giá theo độ dài

Chia validation/test thành nhóm độ dài (ví dụ ngắn, trung bình, dài) và báo metric riêng. Nếu chỉ báo metric tổng, nhóm tài liệu ngắn đông hơn có thể che suy giảm trên tài liệu dài.

## 26. Chia train/validation/test và tránh leakage

Khi chia chunk, phải chia theo **document trước**, rồi mới chunk trong từng split. Nếu chia chunk ngẫu nhiên, các đoạn của cùng một tài liệu có thể xuất hiện ở train và test. Mô hình có thể ghi nhớ nội dung hoặc template và làm metric test cao giả tạo.

Các rủi ro khác:

- Nhiều phiên bản của cùng tài liệu nằm ở hai split;
- Các trang cùng một hợp đồng/báo cáo bị tách;
- Chunk overlap qua ranh giới split;
- Summary hoặc embedding được tạo bằng dữ liệu test nhưng dùng trong train;
- Normalization/tokenizer fitting dùng toàn bộ corpus khi không được phép.

Nếu mục tiêu tổng quát hóa sang tài liệu mới, group split theo document/source/customer/patient hoặc thời gian. Nếu mục tiêu dự báo phiên bản mới, temporal split có thể phù hợp hơn.

## 27. Các lỗi thường gặp

1. **Đếm ký tự thay vì token:** dễ vượt context window.
2. **Quên special tokens và prompt overhead:** input thực lớn hơn ước lượng.
3. **Luôn cắt đầu/cuối:** bỏ sót bằng chứng nằm ở phần còn lại.
4. **Chunk quá lớn:** ít chunk nhưng có thể vượt giới hạn hoặc làm loãng nội dung.
5. **Chunk quá nhỏ:** mất ngữ cảnh và tăng overhead.
6. **Không overlap:** câu/bằng chứng ở boundary có thể bị chia đôi.
7. **Overlap quá lớn:** tăng chi phí và đếm trùng bằng chứng.
8. **Cắt giữa bảng hoặc danh sách:** làm mất cấu trúc hàng/cột.
9. **Không lưu document ID/chunk index/offset:** không truy vết được kết quả.
10. **Gán nhãn tài liệu cho mọi chunk:** tạo label noise.
11. **Mean pooling không mask chunk PAD:** embedding tài liệu bị nhiễu.
12. **Không xử lý chunk cuối ngắn:** weighting không nhất quán.
13. **Lấy max score mà không calibration:** một chunk nhiễu có thể quyết định cả tài liệu.
14. **Noisy-OR trên các chunk overlap:** giả định độc lập bị vi phạm.
15. **Gộp span mà bỏ offset:** câu trả lời có thể trùng hoặc sai nguồn.
16. **Map-reduce nhiều lần:** thông tin bị nén mất qua từng tầng.
17. **Chỉ đo metric tổng:** che lỗi trên tài liệu dài.
18. **Chia chunk trước khi chia dataset:** leakage giữa train/test.
19. **Không giữ heading cha:** chunk thiếu ngữ cảnh chủ đề.
20. **Dùng long-context model nhưng không kiểm tra attention behavior:** context dài không bảo đảm model dùng đúng evidence.

## 28. Bài tập thực hành

### Bài 1 — Tính token budget

Model có context window 8.192 token. Prompt chiếm 420 token, câu hỏi/metadata chiếm 280 token, output reserve là 1.024 token và special-token overhead là 64 token.

1. Ngân sách tối đa còn lại cho nội dung tài liệu là bao nhiêu?
2. Nếu tokenizer đếm tài liệu là 7.000 token, cần làm gì?
3. Vì sao không thể dùng số ký tự để kết luận tài liệu vừa context?

### Bài 2 — Số chunk và overlap

Tài liệu có T=2.000 token, chunk size K=512, stride S=384.

1. Tính số chunk theo công thức.
2. Overlap giữa hai chunk liên tiếp là bao nhiêu?
3. Tính tổng số token xử lý nếu chunk cuối chỉ chứa phần còn lại cần thiết.
4. Vì sao tổng token xử lý lớn hơn T?

### Bài 3 — Chọn chunking strategy

Chọn chiến lược phù hợp và giải thích:

1. Một hợp đồng có heading, điều khoản và bảng.
2. Một transcript hội thoại dài có speaker turns.
3. Một tài liệu thuần văn bản không có cấu trúc, cần baseline nhanh.
4. Một tác vụ extractive QA có câu trả lời thường nằm sát boundary.

### Bài 4 — Aggregation

Một tài liệu có 3 chunk với xác suất chứa bằng chứng lần lượt là 0,2; 0,5; 0,4.

1. Tính mean probability.
2. Tính max probability.
3. Tính noisy-OR theo giả định độc lập.
4. Vì sao noisy-OR có thể đánh giá quá cao khi chunk overlap?

### Bài 5 — Nhãn ở cấp tài liệu

Một báo cáo có nhãn “có rủi ro pháp lý” vì chỉ một điều khoản trong 40 chunk chứa rủi ro.

1. Vì sao gán nhãn dương cho cả 40 chunk có thể tạo label noise?
2. Nêu hai cách huấn luyện khi chỉ có nhãn tài liệu.
3. Khi nào cần annotation chunk-level?

### Bài 6 — Question answering

Một câu hỏi yêu cầu tìm ngày hiệu lực trong một tài liệu 80 trang. Đề xuất pipeline từ chunking, retrieval/reranking, answer extraction/generation đến citation. Nêu cách xử lý khi hai chunk cho ngày khác nhau.

### Bài 7 — Đánh giá

Một pipeline chunking tăng macro-F1 từ 0,84 lên 0,87 nhưng số token xử lý tăng gấp đôi và p95 latency tăng 70%.

1. Có thể kết luận pipeline mới tốt hơn ngay không?
2. Cần báo thêm chỉ số nào?
3. Thiết kế phép so sánh theo equal quality và equal compute.

### Bài 8 — Chia dữ liệu

Có 5.000 tài liệu, mỗi tài liệu tạo 20–100 chunk có overlap. Vì sao không chia ngẫu nhiên tất cả chunk thành train/test? Hãy đề xuất split và giải thích cách tránh leakage từ bản sao hoặc phiên bản tài liệu.

<details>
<summary>Đáp án tự đối chiếu</summary>

**Bài 1.** Ngân sách tài liệu \(=8192-420-280-1024-64=6404\) token. Tài liệu 7.000 token vượt ngân sách 596 token; có thể truncation theo chính sách đã chọn, chunking, retrieval hoặc model context lớn hơn. Ký tự không ánh xạ cố định sang token vì tokenizer chia từ/chuỗi theo vocabulary và ngôn ngữ.

**Bài 2.** Số chunk:
\[
N=1+\left\lceil\frac{2000-512}{384}\right\rceil
=1+\lceil3{,}875\rceil=5.
\]
Overlap \(O=512-384=128\). Các start là 0, 384, 768, 1152, 1536; chunk cuối chỉ còn 464 token đến hết tài liệu. Tổng token xử lý \(=4\cdot512+464=2.512\). Overlap khiến một phần token được đưa vào nhiều chunk.

**Bài 3.**
1. Chia theo heading/điều khoản, giữ bảng nguyên cấu trúc và metadata.
2. Chia theo speaker turn hoặc nhóm turn, có thể thêm overlap ngữ cảnh.
3. Fixed-size token chunks làm baseline.
4. Sliding window có overlap để tăng khả năng span được chứa trọn.

**Bài 4.** Mean \(=(0,2+0,5+0,4)/3\approx0,3667\). Max \(=0,5\). Noisy-OR:
\[
1-(1-0,2)(1-0,5)(1-0,4)
=1-(0,8\cdot0,5\cdot0,6)=0,76.
\]
Nếu chunk overlap, các dự đoán tương quan; cùng bằng chứng được tính nhiều lần và noisy-OR có thể tăng xác suất quá mức.

**Bài 5.** Chỉ một điều khoản chứa bằng chứng, các chunk còn lại không mang nhãn dương thực sự; gán dương cho tất cả tạo supervision sai. Có thể dùng multiple-instance learning (bag là tài liệu, instances là chunk) hoặc document-level aggregation với loss ở cấp tài liệu. Annotation chunk-level hữu ích khi cần localization/evidence, huấn luyện token/span extractor hoặc đánh giá chunk retrieval.

**Bài 6.** Parse/chunk theo heading và paragraph, lưu document/page/offset; embed hoặc BM25 retrieve top-k theo câu hỏi; rerank; đưa các chunk có bằng chứng vào extractive QA hoặc generative QA; trích câu trả lời cùng source offsets; kiểm tra tính nhất quán. Nếu có hai ngày khác nhau, trả cả hai kèm ngữ cảnh/nguồn hoặc xác định loại ngày (ký, hiệu lực, sửa đổi) theo câu hỏi; không tự chọn một ngày khi nguồn chưa đủ rõ.

**Bài 7.** Chưa thể kết luận tốt hơn vì chất lượng tăng nhưng chi phí tăng đáng kể. Cần báo latency p50/p95, tokens/document, memory, throughput, chi phí và metric theo độ dài. Equal quality: so thời gian/compute cần để đạt macro-F1 0,84 hoặc 0,87. Equal compute: so macro-F1 với cùng ngân sách token/latency/GPU time.

**Bài 8.** Chunk cùng tài liệu có nội dung gần trùng và overlap, nên train có thể chứa gần như cùng văn bản với test. Chia theo document ID trước khi chunk; gom phiên bản/bản sao cùng nguồn vào một group; dùng group split theo source/customer/time tùy mục tiêu; sau đó chunk riêng trong từng split.

</details>

## 29. Checklist triển khai xử lý văn bản dài

**Trước khi chia đoạn**

- [ ] Đã xác định context window và output reserve của model/API.
- [ ] Token count dùng đúng tokenizer và chat template.
- [ ] Đã xác định thông tin nào quan trọng và vị trí bằng chứng có thể xuất hiện.
- [ ] Chọn truncation, fixed-size, sliding, semantic hoặc long-context phù hợp.

**Khi tạo chunk**

- [ ] Chunk size nằm trong content budget sau special tokens/prompt.
- [ ] Stride/overlap được ghi rõ.
- [ ] Heading, paragraph, bảng và cấu trúc nguồn được giữ phù hợp.
- [ ] Có document ID, chunk index, offsets và source metadata.
- [ ] Chunk cuối, tài liệu rỗng và đoạn vượt giới hạn được xử lý.
- [ ] Overlap không làm đếm trùng khi tổng hợp.

**Khi tổng hợp**

- [ ] Aggregator phù hợp với nhãn và nhiệm vụ.
- [ ] Chunk padding được mask.
- [ ] Nhãn document không bị gán bừa cho mọi chunk.
- [ ] Span/answer được ánh xạ về nguồn gốc.
- [ ] Map-reduce kiểm tra coverage, contradiction và factual support.
- [ ] Xác suất document-level được calibration nếu dùng để ra quyết định.

**Khi đánh giá**

- [ ] Split theo document/source trước khi chunk.
- [ ] Báo metric theo độ dài tài liệu.
- [ ] Đo evidence coverage và boundary failures khi phù hợp.
- [ ] Đo tokens processed, latency, memory và throughput.
- [ ] So sánh theo equal compute và equal quality.
- [ ] Giữ test độc lập khi chọn chunk size, overlap và aggregation.

Xử lý văn bản dài không chỉ là cắt input cho vừa model. Truncation quyết định thông tin bị loại; chunking quyết định ngữ cảnh cục bộ và độ phủ; aggregation quyết định cách bằng chứng từ nhiều đoạn ảnh hưởng đến kết quả toàn tài liệu. Một pipeline tốt phải giữ được cấu trúc và nguồn, tổng hợp đúng cấp độ nhãn, rồi được đánh giá đồng thời về chất lượng, độ phủ và chi phí trong **AI_DEEP_LEARNING**.

