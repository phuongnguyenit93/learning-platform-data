# Đánh giá word error rate, character error rate và lỗi theo nhóm người nói

> **Chương:** Mạng cho giọng nói  
> **Module:** AI_DEEP_LEARNING — thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu thông qua kết quả thực nghiệm.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích Word Error Rate (WER) và Character Error Rate (CER) dựa trên khoảng cách chỉnh sửa giữa bản chép lời tham chiếu và bản nhận dạng.
2. Phân biệt substitution, deletion và insertion; tính WER/CER từ một alignment cụ thể.
3. Hiểu vì sao WER có thể vượt 100%, vì sao CER không thay thế hoàn toàn WER và vì sao metric phụ thuộc normalization/tokenization.
4. Phân biệt cách aggregate theo toàn corpus, từng utterance và từng speaker.
5. Phân tích lỗi theo speaker, session, thiết bị, môi trường, tốc độ nói và điều kiện thu âm.
6. Thiết kế split và bootstrap theo đơn vị độc lập để tránh speaker/session leakage.
7. Xây dựng pipeline Python tính WER/CER, thống kê lỗi và báo cáo metric theo nhóm.
8. So sánh hai hệ thống ASR trên cùng utterances bằng paired analysis và khoảng tin cậy.
9. Diễn giải kết quả cùng support, annotation policy và giới hạn của benchmark.

## 1. Bối cảnh đánh giá hệ thống nhận dạng tiếng nói

Automatic Speech Recognition (ASR) chuyển tín hiệu tiếng nói thành chuỗi văn bản. Đầu ra của mô hình thường được gọi là hypothesis hoặc recognized transcript; văn bản do người gán nhãn xác nhận được gọi là reference transcript.

Ví dụ:

- Reference: “hệ thống nhận dạng tiếng nói”
- Hypothesis: “hệ thống nhận dạng giọng nói”

Hai câu có ý nghĩa gần nhau, nhưng không giống nhau ở cấp từ. Metric ASR phổ biến đánh giá độ khác biệt giữa chuỗi được nhận dạng và reference theo một quy tắc token hóa đã công bố.

Hai chỉ số thường dùng:

- **WER:** Word Error Rate, đo lỗi ở cấp từ/token từ.
- **CER:** Character Error Rate, đo lỗi ở cấp ký tự.

Cả hai dựa trên khoảng cách chỉnh sửa Levenshtein, gồm ba thao tác: thay thế, xóa và chèn. Chúng là metric so khớp chuỗi, không phải thước đo đầy đủ về mức độ hiểu đúng ngữ nghĩa, tính hữu ích của transcript hoặc chất lượng âm thanh.

### 1.1. Reference và hypothesis

Một cặp đánh giá tối thiểu gồm:

\[
(r,h)
\]

trong đó:

- \(r\): reference transcript.
- \(h\): hypothesis transcript.

Cả hai phải được xử lý qua cùng một chính sách normalization và tokenization trước khi tính metric. Nếu reference giữ dấu câu còn hypothesis bị loại dấu câu, WER có thể tăng dù từ được nhận dạng đúng. Nếu một bên viết số bằng chữ và bên kia viết bằng chữ số, metric có thể tính thành nhiều lỗi.

### 1.2. Metric cần gắn với mục tiêu sử dụng

Ví dụ:

- Tổng đài có thể quan tâm nội dung từ khóa, tên khách hàng và số điện thoại.
- Phụ đề cần ranh giới câu, dấu câu và thời gian hiển thị.
- Voice command cần nhận đúng intent hoặc slot quan trọng.
- Ghi biên bản cần tên riêng, con số và thuật ngữ chuyên ngành.
- Nghiên cứu âm vị có thể cần độ chính xác ở cấp ký tự/âm vị.

WER/CER hữu ích cho transcript, nhưng nên bổ sung metric theo tác vụ như keyword recall, slot accuracy, entity error hoặc semantic correctness khi mục tiêu sản phẩm đòi hỏi.

## 2. Khoảng cách chỉnh sửa: nền tảng của WER và CER

Khoảng cách chỉnh sửa là số thao tác tối thiểu để biến chuỗi tham chiếu thành chuỗi dự đoán. Ba thao tác cơ bản:

- **Substitution (S):** thay một đơn vị tham chiếu bằng đơn vị khác.
- **Deletion (D):** một đơn vị trong reference bị thiếu ở hypothesis.
- **Insertion (I):** hypothesis có thêm một đơn vị không có trong reference.

Gọi \(S,D,I\) lần lượt là số substitution, deletion và insertion trong một alignment tối ưu. Tổng số lỗi:

\[
E=S+D+I.
\]

Khoảng cách chỉnh sửa là:

\[
d(r,h)=\min_{\text{alignment}}(S+D+I).
\]

Có thể dùng quy hoạch động để tìm alignment có tổng thao tác nhỏ nhất.

### 2.1. Ma trận Levenshtein

Với reference có \(N\) đơn vị và hypothesis có \(M\) đơn vị, tạo ma trận \(D\) kích thước \((N+1)\times(M+1)\).

Khởi tạo:

\[
D_{0,j}=j,\qquad D_{i,0}=i.
\]

Cập nhật:

\[
D_{i,j}=\min
\begin{cases}
D_{i-1,j}+1 & \text{deletion}\\
D_{i,j-1}+1 & \text{insertion}\\
D_{i-1,j-1}+c & \text{substitution hoặc match}
\end{cases}
\]

với:

\[
c=
\begin{cases}
0,&r_i=h_j\\
1,&r_i\ne h_j.
\end{cases}
\]

Giá trị \(D_{N,M}\) là số thao tác tối thiểu. Để lấy riêng S/D/I, cần truy vết đường đi tối ưu trong ma trận.

### 2.2. Alignment không phải lúc nào cũng duy nhất

Một số chuỗi có nhiều alignment cùng đạt khoảng cách tối thiểu. Tổng S+D+I không đổi, nhưng cách phân chia giữa substitution, deletion và insertion có thể khác tùy tie-breaking.

Vì vậy:
- WER tổng thường ổn định nếu cùng tokenization và normalization.
- Bảng phân loại S/D/I có thể khác giữa evaluator.
- Khi so sánh breakdown lỗi, cần dùng cùng evaluator/version và quy tắc alignment.
- Với phân tích định tính, nên xem cả ví dụ transcript chứ không chỉ số đếm.

## 3. Word Error Rate (WER)

WER đo số lỗi ở cấp từ chia cho số từ trong reference:

\[
\boxed{
WER=\frac{S+D+I}{N_{\mathrm{ref}}}
}
\]

Trong đó \(N_{\mathrm{ref}}\) là số từ/token từ trong reference sau normalization và tokenization.

WER thường được báo dưới dạng tỷ lệ hoặc phần trăm:

\[
WER_{\%}=100\times WER.
\]

WER càng thấp càng tốt; WER bằng 0 nghĩa là hypothesis trùng reference theo đơn vị đánh giá đã chọn.

### 3.1. Ví dụ tính WER

Reference:

> the cat sat on the mat

Hypothesis:

> the cat is on the mat

Một alignment tối ưu:

| Reference | the | cat | sat | on | the | mat |
|---|---|---|---|---|---|---|
| Hypothesis | the | cat | is | on | the | mat |
| Loại | Match | Match | Substitution | Match | Match | Match |

Khi đó:

- \(S=1\): sat → is.
- \(D=0\).
- \(I=0\).
- \(N_{\mathrm{ref}}=6\).

\[
WER=\frac{1+0+0}{6}\approx0{,}167=16{,}7\%.
\]

### 3.2. Ví dụ có insertion và deletion

Reference:

> we need a new model

Hypothesis:

> we need new large model

Một alignment tối ưu có thể là:

| Reference | we | need | a | new | — | model |
|---|---|---|---|---|---|---|
| Hypothesis | we | need | — | new | large | model |
| Loại | Match | Match | Deletion | Match | Insertion | Match |

Khi đó \(D=1\), \(I=1\), \(S=0\), \(N_{\mathrm{ref}}=5\):

\[
WER=\frac{0+1+1}{5}=0{,}4=40\%.
\]

### 3.3. WER có thể lớn hơn 100%

WER không bị chặn trên bởi 1. Nếu reference ngắn nhưng hypothesis chứa nhiều insertion, tử số có thể lớn hơn số từ reference.

Ví dụ reference có 2 từ là “we go”, còn hypothesis là “please we are still go now today”. Giữ hai từ khớp “we” và “go”, năm từ còn lại là insertion:

\[
WER=\frac{5}{2}=2{,}5=250\%.
\]

Không nên clamp WER về 100%; làm vậy sẽ che mất mức độ hallucination/insertion của hệ thống. Nếu reference rỗng, WER ở cấp utterance không xác định vì mẫu số bằng 0; cần quy ước riêng cho utterance không có lời nói.

### 3.4. WER không đánh trọng số theo mức độ nghiêm trọng

Một lỗi thay tên thuốc, số tiền hoặc tên người có thể nghiêm trọng hơn một lỗi mạo từ, nhưng WER tính mỗi substitution là một lỗi như nhau. Vì vậy, ứng dụng có yêu cầu an toàn/nghiệp vụ nên bổ sung:
- Entity error rate.
- Keyword recall/precision.
- Numeric accuracy.
- Slot/intent accuracy.
- Human review trên nhóm lỗi quan trọng.

## 4. Character Error Rate (CER)

CER tính khoảng cách chỉnh sửa ở cấp ký tự:

\[
\boxed{
CER=\frac{S_c+D_c+I_c}{N_{\mathrm{char,ref}}}
}
\]

Trong đó:
- \(S_c,D_c,I_c\): số thay thế, xóa, chèn ở cấp ký tự.
- \(N_{\mathrm{char,ref}}\): số ký tự trong reference theo quy ước evaluator.

Ví dụ:

- Reference: **cat**
- Hypothesis: **cut**

Có một substitution (a → u), không có insertion/deletion:

\[
CER=\frac{1}{3}\approx33{,}3\%.
\]

### 4.1. CER hữu ích khi nào?

CER có thể hữu ích khi:
- Từ dài hoặc biến thể hình thái làm WER nhạy với một lỗi nhỏ.
- Ngôn ngữ không phân tách từ bằng khoảng trắng.
- Cần đánh giá OCR/ASR ở cấp ký tự.
- Muốn quan sát lỗi chính tả, dấu và biến thể ký tự.
- Từ hiếm bị chia khác nhau nhưng chuỗi ký tự vẫn gần nhau.

CER không tự động phản ánh ngữ nghĩa tốt hơn WER. Một thay đổi nhỏ ở ký tự có thể tạo thành từ khác nghĩa; ngược lại, một lỗi ký tự trong tên riêng có thể nghiêm trọng hơn nhiều so với lỗi chính tả thông thường.

### 4.2. CER tính trên code point hay grapheme cluster?

Trong Unicode, thứ người dùng nhìn thấy như một ký tự có thể được tạo từ nhiều code points, ví dụ ký tự cơ sở cộng dấu kết hợp. Có hai cách đếm phổ biến:
- **Code point:** phần tử trong chuỗi Unicode sau normalization.
- **Grapheme cluster:** nhóm code points hiển thị như một đơn vị ký tự theo quy tắc Unicode.

Nếu không chuẩn hóa Unicode, cùng một chữ có dấu ở dạng composed/decomposed có thể tạo lỗi giả. NFC thường giúp đưa các dạng canonical tương đương về dạng thống nhất.

Trong Python, list trên chuỗi tách theo code point, không phải grapheme cluster. Nếu benchmark yêu cầu grapheme-aware CER, dùng thư viện hỗ trợ Unicode grapheme segmentation và ghi rõ phiên bản/quy tắc.

### 4.3. CER có tính khoảng trắng không?

Điều này phụ thuộc evaluator. Có thể:
- Giữ khoảng trắng như một ký tự.
- Chuẩn hóa nhiều khoảng trắng thành một rồi giữ dấu cách.
- Loại toàn bộ khoảng trắng trước khi tính CER.

Với tiếng Việt, dấu cách phân tách âm tiết nên loại khoảng trắng có thể làm mất một loại lỗi quan trọng. Với benchmark ngôn ngữ khác, quy tắc có thể khác. Không so sánh CER giữa hai báo cáo nếu chưa kiểm tra chính sách whitespace.

## 5. WER và CER khác nhau thế nào?

| Tiêu chí | WER | CER |
|---|---|---|
| Đơn vị | Từ hoặc token từ | Ký tự/code point/grapheme |
| Mẫu số | Số từ reference | Số ký tự reference |
| Nhạy với khoảng trắng | Rất nhạy vì xác định token từ | Tùy quy tắc CER |
| Hữu ích | ASR ngôn ngữ có quy tắc từ rõ | Ngôn ngữ không cách từ bằng whitespace, lỗi chính tả/ký tự |
| Điểm yếu | Một lỗi nhỏ có thể thành một từ sai | Có thể đánh giá thấp lỗi từ có ý nghĩa lớn |
| So sánh đa ngôn ngữ | Cần tokenizer/word segmentation phù hợp | Cần Unicode và character policy thống nhất |

Không thể chuyển WER thành CER bằng một hệ số cố định. Một lỗi thay toàn bộ từ có thể là một substitution ở WER nhưng nhiều substitution ở CER. Ngược lại, một khoảng trắng sai có thể làm WER thay đổi đáng kể dù ký tự chỉ sai một vị trí.

### 5.1. Nên báo WER hay CER?

Nếu benchmark ASR chuẩn định nghĩa WER, hãy báo WER để so sánh với các hệ thống trước. Có thể bổ sung CER để phân tích. Nếu ngôn ngữ không có ranh giới từ rõ, CER hoặc metric theo đơn vị ngôn ngữ phù hợp có thể là metric chính.

Với tiếng Việt, WER dựa trên split khoảng trắng thực chất thường đếm đơn vị âm tiết cách nhau bằng dấu cách, không nhất thiết là từ vựng. Cần công bố có dùng word segmentation hay không.

## 6. Normalization trước khi tính metric

Normalization có thể làm thay đổi đáng kể WER/CER. Các lựa chọn cần được xác định trước khi đánh giá, không được thay đổi sau khi xem kết quả để làm metric đẹp hơn.

### 6.1. Các quyết định phổ biến

- Chuyển chữ hoa thành chữ thường hay giữ nguyên?
- Giữ hay bỏ dấu câu?
- Chuẩn hóa Unicode NFC/NFKC?
- Gộp khoảng trắng hay giữ nguyên?
- Số viết bằng chữ hay chữ số có được chuẩn hóa chung?
- Viết tắt có được mở rộng?
- Từ đệm, tiếng ngập ngừng và tiếng cười có được chép lại?
- Âm thanh không lời như [noise], [laughter] có được tính?
- Dấu câu ở cuối câu có được tính như token?
- Quy tắc xử lý từ viết tắt, tên riêng và mã định danh?

### 6.2. Case normalization

Nếu không phân biệt hoa/thường, có thể dùng casefold/lowercase cho cả reference và hypothesis. Nhưng trong một số tác vụ:
- “US” và “us” có thể khác nghĩa.
- Tên riêng và acronym quan trọng.
- Code và mã định danh phân biệt case.

Chính sách phải phù hợp mục tiêu sản phẩm và benchmark.

### 6.3. Punctuation normalization

Nếu loại dấu câu, cần áp dụng cùng quy tắc cho cả hai phía. Tuy nhiên, dấu câu có thể quan trọng với phụ đề hoặc transcript phục vụ đọc hiểu. WER truyền thống thường dùng normalization riêng của benchmark; không nên tự loại dấu câu rồi so với điểm công bố từ evaluator khác.

### 6.4. Number normalization

Ví dụ các dạng:
- “hai mươi lăm”
- “25”
- “hai mươi lăm phẩy năm”
- “25,5”

Có thể cùng biểu diễn một giá trị trong một số ngữ cảnh, nhưng normalization số cần ngôn ngữ, locale và đơn vị. Không dùng regex đơn giản để đổi mọi số nếu có thể làm thay đổi ngày tháng, mã sản phẩm hoặc số điện thoại.

### 6.5. Unicode normalization

Với văn bản tiếng Việt, NFC giúp thống nhất các dạng canonical composed/decomposed. NFKC có thể gộp thêm compatibility characters, nên chỉ dùng khi protocol cho phép.

Normalization cần giống nhau giữa:
- Reference transcript.
- Hypothesis transcript.
- Train/dev data nếu dùng để tạo vocabulary hoặc language model.
- Script benchmark chính thức.

### 6.6. Transcript convention

Trước khi gán nhãn, cần có hướng dẫn về:
- Chép lời đệm như “ờ”, “à”, “ừm”.
- Lặp từ và tự sửa câu.
- Nói ngắt quãng hoặc không hoàn chỉnh.
- Từ không nghe rõ.
- Tiếng cười, ho, tiếng động.
- Tên riêng và thuật ngữ.
- Code-switching.
- Số, đơn vị và dấu câu.

Hai annotator có thể tạo reference khác nhau nếu không có convention. Một phần WER đo khác biệt annotation chứ không chỉ lỗi mô hình.

## 7. Tokenization và đặc thù tiếng Việt

### 7.1. Whitespace tokenization

Một cách tính WER phổ biến là tách transcript theo khoảng trắng. Với tiếng Anh, cách này thường gần với từ trong văn bản thông thường. Với tiếng Việt, khoảng trắng thường phân tách âm tiết, trong khi một từ nhiều âm tiết có thể gồm nhiều âm tiết.

Ví dụ:
- “học sinh”
- “công nghệ thông tin”
- “trí tuệ nhân tạo”

Nếu split bằng whitespace, các cụm trên lần lượt tạo hai, ba và ba token. Đây là quy ước nhất quán, nhưng không tương đương word segmentation theo ngôn ngữ học.

### 7.2. Word segmentation

Nếu benchmark muốn WER theo từ vựng tiếng Việt, cần dùng một word segmenter đã xác định và version hóa. Cả reference và hypothesis phải được segment bằng cùng công cụ và cấu hình.

Không segment reference bằng một công cụ nhưng hypothesis bằng một công cụ khác. Nếu segmenter xử lý tên riêng hoặc từ mới khác nhau, WER có thể tăng do preprocessing.

### 7.3. Chọn metric cho tiếng Việt

Một báo cáo tiếng Việt nên nêu ít nhất:
- WER dùng whitespace tokenization hay word segmentation.
- CER có giữ khoảng trắng không.
- Unicode normalization.
- Case và punctuation policy.
- Quy tắc số, từ đệm và code-switching.

Có thể báo cả whitespace-based WER và CER để người đọc thấy độ nhạy theo đơn vị. Nếu dùng word segmentation, báo tên/version segmenter và kiểm tra ảnh hưởng của nó trên tập mẫu.

### 7.4. Ngôn ngữ không có ranh giới từ bằng khoảng trắng

Với tiếng Trung, Nhật hoặc một số script khác, whitespace tokenization không phù hợp để tính WER. Có thể dùng CER, character error rate theo chuẩn benchmark hoặc word segmentation bằng công cụ chuyên ngôn ngữ. Đơn vị đánh giá cần phản ánh đúng mục tiêu và benchmark.

## 8. Corpus-level WER và utterance-level WER

Một sai lầm phổ biến là tính WER từng câu rồi lấy trung bình đơn giản. Cách đó khác với WER gộp toàn corpus.

### 8.1. Corpus-level WER

Cộng lỗi trên tất cả utterances:

\[
WER_{\mathrm{corpus}}=
\frac{\sum_u(S_u+D_u+I_u)}
{\sum_u N_u}.
\]

Mỗi reference word có trọng số như nhau. Utterance dài có ảnh hưởng lớn hơn utterance ngắn vì có nhiều từ tham chiếu.

Đây là cách aggregate thường dùng trong báo cáo ASR benchmark.

### 8.2. Mean utterance WER

Tính WER riêng từng utterance rồi lấy trung bình:

\[
WER_{\mathrm{utt\ mean}}=
\frac{1}{U}\sum_{u=1}^{U}WER_u.
\]

Mỗi utterance có trọng số bằng nhau, bất kể dài hay ngắn. Một utterance 2 từ có thể ảnh hưởng ngang utterance 100 từ. Chỉ số này trả lời câu hỏi “mức lỗi trung bình trên một utterance”, khác với corpus WER.

Utterance có reference rỗng làm WER riêng không xác định. Cần nêu cách xử lý, chẳng hạn báo insertion trên negative utterances riêng hoặc loại khỏi mean utterance WER nhưng vẫn tính insertion trong thống kê corpus nếu protocol yêu cầu.

### 8.3. Ví dụ aggregate khác nhau

| Utterance | Reference words | Errors | WER |
|---|---:|---:|---:|
| A | 2 | 1 | 50% |
| B | 100 | 10 | 10% |

Corpus WER:

\[
\frac{1+10}{2+100}=\frac{11}{102}\approx10{,}8\%.
\]

Mean utterance WER:

\[
\frac{50\%+10\%}{2}=30\%.
\]

Cả hai đều đúng theo định nghĩa riêng, nhưng trả lời câu hỏi khác nhau. Không được gọi cả hai chỉ là “WER” mà không nêu cách aggregate.

### 8.4. Micro và macro

- **Micro/corpus:** cộng S/D/I và số từ trước khi chia.
- **Macro/utterance:** tính từng utterance rồi trung bình.
- **Macro/speaker:** tính WER từng speaker rồi trung bình speaker.
- **Pooled speaker:** gộp mọi từ của các speaker rồi tính một WER.

Khi so sánh mô hình, cần dùng cùng cách aggregate.

## 9. Phân tích lỗi theo nhóm người nói

Một WER tổng thể có thể che giấu chênh lệch giữa các nhóm người nói. Một hệ thống có thể nhận dạng tốt trong điều kiện thu âm sạch nhưng kém với một số speaker, accent, tốc độ nói hoặc thiết bị.

Phân tích theo speaker giúp trả lời:
- Có speaker nào có lỗi cao bất thường?
- Lỗi tập trung ở một session hoặc microphone?
- Hệ thống có suy giảm với giọng vùng miền hoặc code-switching?
- Một số speaker có ít dữ liệu nên metric không ổn định?
- Chênh lệch giữa nhóm có còn sau khi kiểm soát noise, duration và độ khó từ vựng?

### 9.1. Speaker-level WER

Với speaker \(s\), gộp lỗi và số từ reference của tất cả utterances thuộc speaker đó:

\[
WER_s=
\frac{\sum_{u\in s}(S_u+D_u+I_u)}
{\sum_{u\in s}N_u}.
\]

Báo kèm:
- Số utterances.
- Số reference words.
- Thời lượng audio.
- S/D/I.
- WER và CER.
- Session/device nếu có.

Không nên diễn giải WER của speaker chỉ có vài từ như một ước lượng ổn định.

### 9.2. Macro speaker WER

Trung bình WER của từng speaker:

\[
WER_{\mathrm{macro\ speaker}}=
\frac{1}{S}\sum_{s=1}^{S}WER_s.
\]

Mỗi speaker có trọng số bằng nhau. Chỉ số này hữu ích khi muốn đánh giá hiệu năng trung bình trên một speaker mới, nhưng có thể biến động lớn với speaker ít từ.

### 9.3. Pooled WER theo speaker

Gộp tất cả lỗi và từ tham chiếu của nhóm:

\[
WER_{\mathrm{pooled}}=
\frac{\sum_s(S_s+D_s+I_s)}
{\sum_sN_s}.
\]

Speaker nói nhiều hơn đóng góp nhiều hơn. Chỉ số này phù hợp với tổng khối lượng từ trong toàn tập, nhưng có thể che giấu speaker có hiệu năng kém.

Nên báo cả pooled WER và phân phối speaker-level WER (median, percentile, support), đặc biệt nếu mục tiêu là công bằng giữa người nói.

### 9.4. Phân nhóm theo điều kiện thu âm

Các nhóm hữu ích:
- Microphone hoặc thiết bị.
- Phòng thu, văn phòng, ngoài trời, xe.
- Khoảng cách tới microphone.
- SNR/noise condition.
- Reverb.
- Speaking rate.
- Thời lượng utterance.
- Accent/biến thể phát âm nếu có metadata đáng tin cậy.
- Code-switching hoặc ngôn ngữ.
- Nhóm thuật ngữ/tên riêng.

Các thuộc tính speaker/demographic chỉ nên dùng khi có cơ sở thu thập hợp lệ, mục đích rõ ràng và quy trình quản trị dữ liệu phù hợp. Không suy đoán thuộc tính nhạy cảm từ giọng nói để tự tạo nhóm.

### 9.5. Chênh lệch nhóm không tự chứng minh nguyên nhân

Nếu nhóm A có WER cao hơn nhóm B, chưa thể kết luận mô hình thiên lệch với A. Nhóm A có thể có:
- Nhiều từ hiếm hoặc tên riêng hơn.
- Audio chất lượng thấp hơn.
- Utterances dài hơn.
- Nhiều người nói chồng lấn.
- Annotation khó hơn.
- Ít dữ liệu đánh giá hơn.

Cần kiểm tra support, phân phối độ dài, noise, nội dung và confidence interval; nếu có thể, so sánh trên các strata tương đương.

## 10. Phân loại lỗi S/D/I và chẩn đoán

Số WER chỉ cho biết tổng số thao tác chỉnh sửa. Breakdown S/D/I giúp chẩn đoán loại lỗi.

### 10.1. Substitution

Mô hình nhận dạng một từ thành từ khác:
- “sáu” thành “tám”.
- “bệnh viện” thành “bến viện”.
- Tên riêng thành từ phổ biến gần âm.

Nguyên nhân có thể:
- Âm học mơ hồ.
- Language model ưu tiên từ phổ biến.
- Noise hoặc accent.
- Thiếu từ trong vocabulary/language model.
- Ngữ cảnh không đủ.

### 10.2. Deletion

Một từ trong reference bị bỏ:
- Từ ngắn hoặc âm tiết không nhấn.
- Từ đệm.
- Tiếng nói nhỏ hoặc bị che bởi noise.
- Mô hình bỏ một từ khi segmentation/chunking.
- VAD cắt mất đầu/cuối utterance.

Deletion cao có thể gợi ý vấn đề với voice activity detection, chunk boundary hoặc acoustic sensitivity.

### 10.3. Insertion

Hypothesis có thêm từ không có trong reference:
- Hallucinated words trong đoạn im lặng.
- Lặp từ.
- Language model tự hoàn thiện câu.
- Chunk overlap bị decode lặp.
- Audio noise bị nhận thành tiếng nói.

Insertion đặc biệt quan trọng khi hệ thống phải xử lý khoảng lặng hoặc audio không có lời nói.

### 10.4. Alignment và ví dụ

Reference:

> hôm nay trời mưa

Hypothesis:

> hôm nay mưa trời mưa

Một alignment tối ưu có thể gồm một insertion “mưa” và các match còn lại. Khi xem lỗi, cần kiểm tra timestamp/audio segment để xác định lỗi do decoder, chunk overlap hay thực sự nghe nhầm.

### 10.5. Error rate theo nhóm

Có thể báo S/N, D/N và I/N riêng:

\[
SubRate=\frac{S}{N},\quad
DelRate=\frac{D}{N},\quad
InsRate=\frac{I}{N}.
\]

Tổng của ba tỷ lệ là WER. Các tỷ lệ này giúp thấy hệ thống đang bỏ sót từ hay sinh thêm từ.

## 11. Speaker identity, diarization và ASR

Cần phân biệt nhận dạng nội dung lời nói với xác định ai đang nói.

- **ASR:** chuyển audio thành văn bản.
- **Speaker diarization:** xác định “ai nói khi nào” bằng các đoạn speaker turns.
- **Speaker-attributed ASR:** gắn transcript với speaker.
- **Speaker recognition/verification:** nhận dạng hoặc xác minh danh tính người nói.

WER thông thường giả định reference và hypothesis đã được căn theo cùng đơn vị utterance hoặc đoạn. Nếu diarization sai, câu đúng có thể bị gán nhầm speaker; WER theo speaker có thể tăng dù nội dung từ được nhận dạng đúng.

Khi đánh giá hệ thống kết hợp ASR và diarization:
- Báo WER nội dung riêng nếu có thể.
- Báo diarization error rate (DER) theo protocol tương ứng.
- Báo speaker-attributed WER nếu ứng dụng cần đúng cả nội dung và người nói.
- Nêu rõ quy tắc ánh xạ speaker IDs và xử lý overlap.

Không dùng speaker-level WER như một metric thay thế DER.

## 12. Thiết kế tập test và tránh speaker leakage

Nếu cùng speaker xuất hiện trong train và test, mô hình có thể tận dụng đặc trưng giọng, microphone hoặc môi trường đã gặp. Điều này không nhất thiết sai nếu triển khai dự kiến gặp lại người nói cũ, nhưng sẽ làm kết quả lạc quan nếu mục tiêu là generalization sang speaker mới.

### 12.1. Chọn split theo mục tiêu

| Mục tiêu triển khai | Đơn vị split phù hợp |
|---|---|
| Speaker mới | Speaker ID |
| Session ghi âm mới của speaker đã biết | Session ID hoặc thời gian |
| Thiết bị mới | Device ID |
| Địa điểm mới | Site/location |
| Audio tương lai | Temporal split |
| Đo khả năng tổng quát hóa tổng quát | Group split theo các nguồn liên quan |

Một speaker có nhiều utterances không nên bị chia ngẫu nhiên giữa train/test nếu mục tiêu là speaker-independent ASR.

### 12.2. Các loại leakage khác

- Cùng recording bị cắt thành nhiều chunk và chia qua các split.
- Bản transcript sửa đổi của cùng audio xuất hiện ở train và test.
- Cùng speaker/session có mặt ở nhiều split ngoài chủ đích.
- Augmented version của test audio xuất hiện trong training.
- Duplicate audio được lưu với tên file khác.
- Prompt/context chứa reference transcript.
- Language model hoặc vocabulary được xây từ test theo cách không được phép.

### 12.3. Manifest và provenance

Mỗi utterance nên có:
- Utterance ID.
- Speaker ID pseudonymous.
- Session/recording ID.
- Source/device metadata.
- Audio path hoặc content hash.
- Reference transcript version.
- Duration/sample rate.
- Split assignment.

Không lưu thông tin định danh trực tiếp nếu không cần thiết. Pseudonymous IDs vẫn cần được quản lý như dữ liệu có thể liên kết.

## 13. Chất lượng reference transcript

WER/CER đo khác biệt giữa hypothesis và reference. Nếu reference sai, không nhất quán hoặc không phản ánh convention, metric sẽ bị nhiễu.

### 13.1. Annotation guideline

Cần định nghĩa:
- Chép nguyên văn hay chỉnh sửa ngữ pháp?
- Có giữ filler words, repetition và false starts không?
- Từ không nghe rõ được đánh dấu thế nào?
- Tiếng cười, ho, tiếng động được ghi ra sao?
- Speaker overlap được chép thế nào?
- Tên riêng và thuật ngữ được chuẩn hóa ra sao?
- Số được ghi bằng chữ hay chữ số?
- Dấu câu có được đánh giá không?

### 13.2. Inter-annotator agreement

Một phần dữ liệu nên được nhiều annotator gán nhãn độc lập. So sánh transcript giữa annotators để ước lượng mức bất đồng. Có thể adjudicate các trường hợp bất đồng theo quy tắc đã công bố.

WER giữa hai annotators không phải phép đo hoàn hảo về chất lượng nhãn, nhưng giúp phát hiện vùng audio khó hoặc guideline chưa rõ.

### 13.3. Unintelligible speech

Không nghe rõ có thể được:
- Đánh dấu bằng token đặc biệt.
- Bỏ khỏi scoring theo protocol.
- Giữ như một token trong reference.

Quy tắc phải áp dụng nhất quán và nêu rõ evaluator xử lý token đó ra sao. Không tự loại đoạn khó chỉ sau khi thấy mô hình nhận dạng kém.

## 14. Khoảng tin cậy và so sánh hai hệ thống

Một WER trên test là ước lượng từ một tập mẫu hữu hạn. Cần xem độ bất định, đặc biệt khi số speaker hoặc số utterance nhỏ.

### 14.1. Bootstrap theo đơn vị độc lập

Nếu nhiều utterances thuộc cùng speaker, các mẫu có tương quan. Bootstrap từng utterance có thể đánh giá thấp độ bất định khi mục tiêu là speaker mới.

Chọn đơn vị resampling theo mục tiêu:
- Speaker mới: bootstrap theo speaker, giữ toàn bộ utterances của speaker được chọn.
- Session mới: bootstrap theo session.
- Recording độc lập: bootstrap theo recording.
- Utterance độc lập: bootstrap theo utterance nếu giả định độc lập hợp lý.

### 14.2. Paired bootstrap

Khi so hệ thống A và B trên cùng audio:
1. Lấy mẫu lại cùng các speaker/recordings cho cả hai hệ thống.
2. Tính WER A và WER B trên mỗi replicate.
3. Tính chênh lệch \(\Delta=WER_A-WER_B\).
4. Lặp nhiều lần.
5. Lấy khoảng phân vị của \(\Delta\).

Paired bootstrap giữ lại độ khó chung của audio giữa hai hệ thống, giúp so sánh hiệu quả hơn so với bootstrap độc lập.

### 14.3. Seed variability và test uncertainty

Hai nguồn biến thiên khác nhau:
- **Seed variability:** mô hình thay đổi khi khởi tạo/huấn luyện khác nhau.
- **Test sampling uncertainty:** tập test hữu hạn có thể không đại diện hoàn toàn cho population.

Có thể báo mean/SD qua nhiều seed và CI bootstrap theo speaker trên từng checkpoint hoặc theo protocol kết hợp. Không chọn seed tốt nhất trên test rồi gọi đó là kết quả đại diện.

### 14.4. Không chỉ báo một con số

Báo:
- WER/CER corpus.
- S/D/I.
- Số reference words/chars.
- Số utterances và speakers.
- Macro speaker WER.
- CI và cách bootstrap.
- Kết quả theo các nhóm đã định trước.
- Latency/throughput nếu là hệ thống triển khai.

## 15. Thực hành Python: tính edit distance và WER/CER

Ví dụ dưới đây triển khai dynamic programming để lấy số substitution, deletion và insertion. Code dùng Unicode NFC, casefold, gộp whitespace; mặc định giữ dấu câu. Quy ước CER trong ví dụ đếm code points và giữ một dấu cách chuẩn hóa giữa các từ.

~~~python
import unicodedata
from collections import defaultdict

def normalize_transcript(text, remove_punctuation=False):
    text = unicodedata.normalize("NFC", text).casefold()

    if remove_punctuation:
        text = "".join(
            " " if unicodedata.category(char).startswith("P") else char
            for char in text
        )

    return " ".join(text.split())


def edit_counts(reference_units, hypothesis_units):
    """
    Return substitution, deletion, insertion counts for one
    minimum-edit alignment.
    """
    n = len(reference_units)
    m = len(hypothesis_units)

    dp = [[0] * (m + 1) for _ in range(n + 1)]
    back = [[None] * (m + 1) for _ in range(n + 1)]

    for i in range(1, n + 1):
        dp[i][0] = i
        back[i][0] = "D"

    for j in range(1, m + 1):
        dp[0][j] = j
        back[0][j] = "I"

    for i in range(1, n + 1):
        for j in range(1, m + 1):
            if reference_units[i - 1] == hypothesis_units[j - 1]:
                substitution_cost = 0
                diagonal_op = "M"
            else:
                substitution_cost = 1
                diagonal_op = "S"

            candidates = [
                (dp[i - 1][j - 1] + substitution_cost, diagonal_op),
                (dp[i - 1][j] + 1, "D"),
                (dp[i][j - 1] + 1, "I"),
            ]
            dp[i][j], back[i][j] = min(
                candidates,
                key=lambda item: item[0],
            )

    substitutions = deletions = insertions = 0
    i, j = n, m

    while i > 0 or j > 0:
        operation = back[i][j]

        if operation == "M":
            i -= 1
            j -= 1
        elif operation == "S":
            substitutions += 1
            i -= 1
            j -= 1
        elif operation == "D":
            deletions += 1
            i -= 1
        elif operation == "I":
            insertions += 1
            j -= 1
        else:
            raise RuntimeError("Invalid edit alignment")

    return substitutions, deletions, insertions


def score_units(reference_units, hypothesis_units):
    substitutions, deletions, insertions = edit_counts(
        reference_units,
        hypothesis_units,
    )
    denominator = len(reference_units)
    errors = substitutions + deletions + insertions

    rate = errors / denominator if denominator > 0 else None

    return {
        "S": substitutions,
        "D": deletions,
        "I": insertions,
        "N": denominator,
        "errors": errors,
        "rate": rate,
    }


def score_utterance(reference, hypothesis):
    reference = normalize_transcript(reference)
    hypothesis = normalize_transcript(hypothesis)

    reference_words = reference.split()
    hypothesis_words = hypothesis.split()

    word_result = score_units(reference_words, hypothesis_words)
    char_result = score_units(list(reference), list(hypothesis))

    return {
        "wer": word_result,
        "cer": char_result,
        "normalized_reference": reference,
        "normalized_hypothesis": hypothesis,
    }


reference = "the cat sat on the mat"
hypothesis = "the cat is on the mat"

result = score_utterance(reference, hypothesis)
print("WER:", result["wer"])
print("CER:", result["cer"])
~~~

Nếu reference rỗng, rate được trả về None vì mẫu số bằng 0. Với corpus có cả utterance im lặng và utterance có lời nói, cần quy định riêng cách tính insertion trên negative utterances và cách tổng hợp.

### 15.1. Kiểm tra nhanh bằng ví dụ

~~~python
examples = [
    ("we need a new model", "we need new large model"),
    ("cat", "cut"),
    ("hello world", "hello world"),
    ("", "unexpected words"),
]

for reference, hypothesis in examples:
    result = score_utterance(reference, hypothesis)
    print({
        "reference": reference,
        "hypothesis": hypothesis,
        "wer": result["wer"]["rate"],
        "cer": result["cer"]["rate"],
        "word_counts": {
            key: result["wer"][key]
            for key in ("S", "D", "I", "N")
        },
    })
~~~

Với chuỗi rỗng, WER/CER ở cấp utterance không xác định. Không tự gán 0 vì hypothesis có thể chứa insertion; hãy báo riêng negative-audio insertion hoặc xử lý theo evaluator chuẩn.

### 15.2. Corpus-level aggregation

~~~python
def aggregate_counts(results, metric_name):
    total = {"S": 0, "D": 0, "I": 0, "N": 0}

    for result in results:
        counts = result[metric_name]
        for key in total:
            total[key] += counts[key]

    errors = total["S"] + total["D"] + total["I"]
    rate = errors / total["N"] if total["N"] > 0 else None

    return {
        **total,
        "errors": errors,
        "rate": rate,
    }


utterance_results = [
    score_utterance("the cat sat", "the cat is"),
    score_utterance("we need a new model", "we need new large model"),
]

print("corpus WER:", aggregate_counts(utterance_results, "wer"))
print("corpus CER:", aggregate_counts(utterance_results, "cer"))
~~~

Đây là micro aggregation: cộng counts trước rồi chia. Nó khác mean các rate từng utterance.

## 16. Thực hành Python: metric theo speaker và nhóm

Giả sử mỗi record có speaker_id, reference và hypothesis. Có thể gom utterances theo speaker rồi tính counts tổng.

~~~python
def score_records(records):
    total = {
        "word": {"S": 0, "D": 0, "I": 0, "N": 0},
        "char": {"S": 0, "D": 0, "I": 0, "N": 0},
    }

    for record in records:
        result = score_utterance(
            record["reference"],
            record["hypothesis"],
        )

        for metric_name, source_name in (
            ("word", "wer"),
            ("char", "cer"),
        ):
            for key in total[metric_name]:
                total[metric_name][key] += result[source_name][key]

    output = {}
    for metric_name, counts in total.items():
        errors = counts["S"] + counts["D"] + counts["I"]
        output[metric_name] = {
            **counts,
            "errors": errors,
            "rate": errors / counts["N"] if counts["N"] else None,
        }

    output["utterances"] = len(records)
    return output


def metrics_by_speaker(records):
    grouped = defaultdict(list)

    for record in records:
        grouped[record["speaker_id"]].append(record)

    per_speaker = {
        speaker_id: score_records(speaker_records)
        for speaker_id, speaker_records in grouped.items()
    }

    valid_wer = [
        metrics["word"]["rate"]
        for metrics in per_speaker.values()
        if metrics["word"]["rate"] is not None
    ]

    macro_wer = (
        sum(valid_wer) / len(valid_wer)
        if valid_wer else None
    )

    pooled = score_records(records)

    return {
        "per_speaker": per_speaker,
        "macro_speaker_wer": macro_wer,
        "pooled_wer": pooled["word"]["rate"],
        "speaker_count": len(per_speaker),
        "utterance_count": len(records),
    }


records = [
    {
        "speaker_id": "spk_001",
        "reference": "xin chào mọi người",
        "hypothesis": "xin chào mọi người",
    },
    {
        "speaker_id": "spk_001",
        "reference": "hôm nay trời đẹp",
        "hypothesis": "hôm nay trời mưa",
    },
    {
        "speaker_id": "spk_002",
        "reference": "tôi đang học máy",
        "hypothesis": "tôi học máy",
    },
]

speaker_report = metrics_by_speaker(records)
print("macro speaker WER:", speaker_report["macro_speaker_wer"])
print("pooled WER:", speaker_report["pooled_wer"])

for speaker_id, metrics in speaker_report["per_speaker"].items():
    print(
        speaker_id,
        metrics["word"],
        metrics["char"],
        "utterances=", metrics["utterances"],
    )
~~~

Macro speaker WER trong ví dụ cho mỗi speaker trọng số bằng nhau. Pooled WER cho mỗi reference token trọng số bằng nhau. Cần báo support để tránh diễn giải quá mức speaker có ít từ.

### 16.1. Phân nhóm theo device hoặc environment

Có thể dùng cùng cách gom nhóm nếu record có metadata như device_id hoặc environment. Ví dụ:

~~~python
def metrics_by_group(records, group_key):
    grouped = defaultdict(list)

    for record in records:
        group_value = record[group_key]
        grouped[group_value].append(record)

    return {
        group_value: score_records(group_records)
        for group_value, group_records in grouped.items()
    }


# Mỗi record cần có thêm device_id.
# device_report = metrics_by_group(records, "device_id")
~~~

Không tạo group từ nhãn suy đoán không đáng tin cậy. Lưu ý một speaker có thể xuất hiện ở nhiều thiết bị/session; phân tích từng chiều riêng và kiểm tra confounding giữa chúng.

## 17. Paired bootstrap theo speaker

Khi hai hệ thống nhận dạng cùng một tập audio, nên so sánh trên cùng speaker/recordings. Ví dụ sau bootstrap theo speaker và tính chênh lệch WER giữa hai hệ thống.

~~~python
import random

def corpus_wer_for_hypothesis(records, hypothesis_key):
    prepared = [
        {
            "speaker_id": record["speaker_id"],
            "reference": record["reference"],
            "hypothesis": record[hypothesis_key],
        }
        for record in records
    ]
    return score_records(prepared)["word"]["rate"]


def paired_speaker_bootstrap(
    records,
    hypothesis_a="hyp_a",
    hypothesis_b="hyp_b",
    iterations=2000,
    seed=7,
):
    by_speaker = defaultdict(list)
    for record in records:
        by_speaker[record["speaker_id"]].append(record)

    speakers = list(by_speaker)
    if len(speakers) < 2:
        raise ValueError("Need at least two independent speakers")

    rng = random.Random(seed)
    deltas = []

    for _ in range(iterations):
        sampled_speakers = [
            rng.choice(speakers)
            for _ in range(len(speakers))
        ]

        sample = []
        for speaker_id in sampled_speakers:
            sample.extend(by_speaker[speaker_id])

        wer_a = corpus_wer_for_hypothesis(sample, hypothesis_a)
        wer_b = corpus_wer_for_hypothesis(sample, hypothesis_b)

        if wer_a is not None and wer_b is not None:
            deltas.append(wer_a - wer_b)

    if not deltas:
        raise ValueError("No valid bootstrap replicates")

    deltas.sort()
    lower = deltas[int(0.025 * (len(deltas) - 1))]
    upper = deltas[int(0.975 * (len(deltas) - 1))]

    return {
        "mean_delta": sum(deltas) / len(deltas),
        "ci_95_percentile": (lower, upper),
        "replicates": len(deltas),
        "interpretation": "negative favors system A",
    }
~~~

Đầu vào mỗi record cần có cùng reference, speaker_id, hyp_a và hyp_b. Chênh lệch được định nghĩa WER_A − WER_B; giá trị âm nghĩa là A có WER thấp hơn. Đây là percentile bootstrap minh họa; benchmark lớn có thể cần nhiều replicate hơn và phương pháp CI khác. Nếu mục tiêu là session mới thay vì speaker mới, resample session thay cho speaker.

## 18. Dùng evaluator chuẩn và kiểm tra tương thích

Có thể dùng thư viện như jiwer để tính WER/CER, nhưng cần pin phiên bản và khai báo transformation pipeline. API/behavior có thể thay đổi theo version.

Ví dụ dạng sử dụng phổ biến:

~~~python
# pip install jiwer
import jiwer

reference = ["the cat sat on the mat"]
hypothesis = ["the cat is on the mat"]

wer_value = jiwer.wer(reference, hypothesis)
cer_value = jiwer.cer(reference, hypothesis)

print("WER:", wer_value)
print("CER:", cer_value)
~~~

Trước khi dùng trong benchmark chính thức:
- Kiểm tra version package.
- Kiểm tra input dạng string hay list of strings.
- Kiểm tra cách xử lý empty reference.
- Kiểm tra punctuation/case/whitespace transformations.
- So kết quả với một số ví dụ tính tay.
- Lưu command/config và evaluator version.

Không trộn kết quả tự viết với kết quả thư viện nếu chưa xác nhận normalization, tokenization và aggregation tương đương.

## 19. Báo cáo kết quả ASR

Một bảng kết quả nên cho thấy chất lượng tổng thể, lỗi theo loại và support.

### 19.1. Bảng tổng thể

Các số sau chỉ là **minh họa giả định**:

| Hệ thống | Reference words | S | D | I | WER |
|---|---:|---:|---:|---:|---:|
| Baseline A | 120.000 | 4.800 | 3.000 | 2.400 | 8,50% |
| Model B | 120.000 | 3.900 | 2.500 | 2.000 | 7,00% |

WER của A:

\[
\frac{4.800+3.000+2.400}{120.000}=8{,}5\%.
\]

WER của B:

\[
\frac{3.900+2.500+2.000}{120.000}=7{,}0\%.
\]

Model B giảm 1,5 điểm phần trăm tuyệt đối. Relative WER reduction:

\[
\frac{8{,}5-7{,}0}{8{,}5}\times100\%
\approx17{,}6\%.
\]

Cần phân biệt absolute percentage-point reduction và relative reduction.

### 19.2. Bảng theo speaker

Các số sau là **minh họa giả định**:

| Speaker group | Speakers | Utterances | Ref words | WER | CER |
|---|---:|---:|---:|---:|---:|
| Studio mic | 24 | 1.200 | 45.000 | 5,8% | 2,1% |
| Laptop mic | 18 | 900 | 32.000 | 9,4% | 3,6% |
| Outdoor | 12 | 500 | 16.000 | 15,2% | 6,7% |

Outdoor có WER cao hơn, nhưng cần kiểm tra số speaker, SNR, distance, duration và nội dung trước khi quy nguyên nhân cho accent hoặc nhóm người nói.

### 19.3. Bảng lỗi theo loại

| Nhóm | Substitution rate | Deletion rate | Insertion rate | Tổng WER |
|---|---:|---:|---:|---:|
| Studio mic | 2,7% | 1,8% | 1,3% | 5,8% |
| Laptop mic | 4,1% | 3,2% | 2,1% | 9,4% |
| Outdoor | 6,8% | 5,2% | 3,2% | 15,2% |

Tổng WER bằng tổng ba thành phần khi cùng mẫu số và cùng alignment protocol.

### 19.4. Nội dung tối thiểu của báo cáo

- Dataset version và split manifest.
- Số speakers, sessions, utterances, duration và reference words/chars.
- Sample rate, channel và preprocessing.
- Transcript convention và normalization.
- Tokenization/word segmentation.
- WER/CER evaluator và version.
- Corpus/macro aggregation.
- S/D/I.
- Per-speaker/group support.
- Confidence interval và cách bootstrap.
- Model checkpoint, decoding configuration và language model nếu có.
- Latency/throughput nếu mục tiêu triển khai.

## 20. Lỗi thường gặp khi diễn giải WER/CER

| Lỗi | Vì sao sai | Cách khắc phục |
|---|---|---|
| WER không bao giờ vượt 100% | Insertion có thể lớn hơn reference length | Không clamp WER |
| Lấy trung bình WER từng câu rồi gọi corpus WER | Utterance có trọng số bằng nhau | Cộng S/D/I/N trước khi chia |
| So WER với normalization khác nhau | Mẫu số và tokenization thay đổi | Khóa transcript policy |
| Xem CER là metric ngữ nghĩa | CER chỉ so chuỗi ký tự | Bổ sung task-specific metrics |
| WER tiếng Việt luôn là số từ | Whitespace tách âm tiết, không nhất thiết tách từ vựng | Ghi rõ segmentation |
| WER tổng thấp nghĩa mọi speaker đều tốt | Speaker đông từ có thể chi phối | Báo per-speaker và macro |
| Bootstrap từng utterance dù cùng speaker | Bỏ qua tương quan nội speaker | Bootstrap theo speaker/session |
| Speaker WER cao chứng minh bias | Có thể do noise, nội dung, support | Kiểm tra confounders và CI |
| Dùng WER thay DER | ASR và diarization đo nhiệm vụ khác | Báo riêng từng metric |
| Bỏ utterance silence không khai báo | Có thể che insertion/hallucination | Quy định negative-audio policy |
| Reference không có guideline | Annotation inconsistency tạo lỗi giả | Adjudicate và version guideline |
| Chọn normalization sau khi xem test | Tối ưu trực tiếp trên test | Khóa protocol trước đánh giá |

## 21. Bài tập tự kiểm tra

### Bài 1 — Tính WER cơ bản

Reference: “the model learns speech patterns”

Hypothesis: “the model learned speech pattern”

Hãy tìm một alignment tối ưu, tính S, D, I và WER.

### Bài 2 — WER có insertion

Reference có 4 từ. Hypothesis cần 1 substitution, 1 deletion và 5 insertion để alignment tối ưu.

1. Tính WER.
2. Vì sao kết quả có thể lớn hơn 100%?
3. Có nên giới hạn WER về 100% không?

### Bài 3 — CER

Reference là “mèo”, hypothesis là “méo”.

1. Nếu NFC và đếm code points, có bao nhiêu substitution?
2. Tính CER.
3. Vì sao cần Unicode normalization trước khi tính?

### Bài 4 — Corpus WER và mean utterance WER

Utterance A có 5 reference words và 2 lỗi. Utterance B có 95 reference words và 5 lỗi.

1. Tính WER từng utterance.
2. Tính mean utterance WER.
3. Tính corpus WER.
4. Giải thích vì sao khác nhau.

### Bài 5 — Macro và pooled speaker WER

Speaker A có 100 reference words và 20 lỗi. Speaker B có 900 reference words và 45 lỗi.

1. Tính WER từng speaker.
2. Tính macro speaker WER.
3. Tính pooled WER.
4. Chỉ số nào cho mỗi speaker trọng số bằng nhau?

### Bài 6 — Speaker leakage

Một dataset có 40 speaker, mỗi speaker có 100 utterances. Nhóm random split utterances 80/20.

1. Vì sao split này không đo tốt generalization sang speaker mới?
2. Đề xuất split phù hợp.
3. Nếu mục tiêu là speaker đã đăng ký nhưng session mới, split nên thay đổi ra sao?

### Bài 7 — Diễn giải chênh lệch nhóm

Nhóm outdoor có WER 18%, nhóm studio có WER 6%. Outdoor chỉ có 4 speaker và nhiều đoạn ngắn/noisy.

1. Có thể kết luận mô hình kém với một nhóm người nói không?
2. Cần báo những support và metadata nào?
3. Bootstrap theo đơn vị nào nếu mục tiêu là speaker mới?

### Bài 8 — So sánh hai hệ thống

Hai ASR được chạy trên cùng 500 utterances từ 20 speakers. Model A WER 9,2%, Model B WER 8,8%.

1. Vì sao chênh 0,4 điểm phần trăm chưa đủ để kết luận B tốt hơn?
2. Đề xuất paired bootstrap.
3. Chọn đơn vị resampling nào nếu mục tiêu là speaker mới?

### Đáp án và hướng dẫn đối chiếu

**Bài 1.** Một alignment hợp lý: “learns” → “learned” là một substitution; “patterns” → “pattern” là một substitution. Có \(S=2,D=0,I=0,N=5\), nên:

\[
WER=2/5=40\%.
\]

**Bài 2.**

\[
WER=(1+1+5)/4=7/4=175\%.
\]

Insertion có thể nhiều hơn số từ tham chiếu, nên WER không bị chặn ở 100%. Không clamp vì sẽ che số insertion thực tế.

**Bài 3.** Sau NFC, “mèo” và “méo” khác một ký tự ở vị trí nguyên âm. \(S_c=1,D_c=0,I_c=0,N_c=3\), nên CER \(=1/3\approx33{,}3\%\). NFC giúp các dạng composed/decomposed tương đương không bị tính thành lỗi giả.

**Bài 4.** A: \(2/5=40\%\). B: \(5/95\approx5{,}26\%\). Mean utterance WER \(\approx22{,}63\%\). Corpus WER \(=(2+5)/(5+95)=7\%\). Mean utterance cho mỗi câu trọng số bằng nhau; corpus WER cho mỗi reference word trọng số bằng nhau.

**Bài 5.** A: \(20/100=20\%\). B: \(45/900=5\%\). Macro \(=(20\%+5\%)/2=12{,}5\%\). Pooled \(=(20+45)/(100+900)=6{,}5\%\). Macro speaker WER cho mỗi speaker trọng số bằng nhau.

**Bài 6.** Mỗi speaker xuất hiện ở cả train/test nên model có thể đã thấy giọng, microphone hoặc điều kiện của người đó. Với speaker mới, split theo speaker ID. Nếu speaker đã đăng ký nhưng session mới, giữ speaker ở cả train/test theo mục tiêu, nhưng tách session/recording hoặc thời gian và kiểm tra không có audio chunk trùng.

**Bài 7.** Chưa đủ bằng chứng. Chỉ có 4 speaker và nhiều đoạn ngắn/noisy khiến ước lượng không ổn định và có confounding. Báo speakers, utterances, reference words, duration, SNR/device/environment, S/D/I và CI. Nếu mục tiêu speaker mới, bootstrap theo speaker; với chỉ 4 speaker, CI sẽ rất rộng và cần thêm dữ liệu.

**Bài 8.** Chênh lệch nhỏ có thể nằm trong sampling uncertainty hoặc biến thiên giữa speakers. Resample cùng 20 speakers cho cả hai hệ thống, giữ toàn bộ utterances của speaker trong mỗi replicate, tính WER_A − WER_B và CI. Nếu mục tiêu speaker mới, bootstrap theo speaker, không resample utterance độc lập.

## 22. Checklist trước khi công bố kết quả ASR

- [ ] Reference và hypothesis được căn theo đúng utterance/audio IDs.
- [ ] Transcript guideline và xử lý filler, repetition, silence, overlap được khóa.
- [ ] Unicode normalization, case, punctuation, number và whitespace policy được công bố.
- [ ] WER tokenization được mô tả; tiếng Việt nêu rõ whitespace hay word segmentation.
- [ ] CER nêu rõ code point/grapheme và có tính khoảng trắng hay không.
- [ ] S/D/I được tính từ cùng evaluator và alignment policy.
- [ ] Corpus-level WER được tính bằng tổng lỗi chia tổng reference words.
- [ ] Mean utterance hoặc macro speaker WER được gắn nhãn rõ, không gọi lẫn corpus WER.
- [ ] Empty-reference/negative-audio policy được xác định.
- [ ] Có số reference words/chars, utterances, speakers và thời lượng.
- [ ] Có per-speaker/group WER, CER và support.
- [ ] Các chênh lệch nhóm được kiểm tra cùng noise, device, duration và lexical difficulty.
- [ ] Train/test split phù hợp mục tiêu speaker/session/device generalization.
- [ ] Không có chunk/recording/augmentation leakage giữa các split.
- [ ] Paired comparison dùng cùng utterances và resampling unit phù hợp.
- [ ] CI/bootstrap và seed variability được báo cáo.
- [ ] WER không bị clamp ở 100%.
- [ ] WER/CER không bị diễn giải thành semantic quality hoặc diarization quality.
- [ ] Evaluator, tokenizer/segmenter, model checkpoint và decoding config được version hóa.
- [ ] Các metric nghiệp vụ như entity/number/keyword accuracy được bổ sung khi cần.

## Kết luận

WER và CER đo sai khác giữa transcript dự đoán và reference bằng khoảng cách chỉnh sửa. WER tính substitution, deletion và insertion ở cấp từ; CER tính các thao tác tương tự ở cấp ký tự. Cả hai phụ thuộc mạnh vào normalization, tokenization, Unicode và transcript convention. WER có thể vượt 100% khi insertion nhiều, còn CER cần nêu rõ cách đếm code point/grapheme và xử lý khoảng trắng.

Để hiểu chất lượng ASR trong thực tế, không chỉ báo một WER tổng thể. Cần phân tích S/D/I, corpus và macro aggregation, lỗi theo speaker/session/device/environment, support và khoảng tin cậy. Với mục tiêu speaker mới, split và bootstrap theo speaker giúp tránh đánh giá quá lạc quan do các utterances cùng người nói có tương quan. Khi reference được gán nhãn nhất quán, evaluator được khóa và kết quả được phân tích theo nhóm phù hợp, WER/CER trở thành bằng chứng hữu ích để cải thiện và triển khai hệ thống nhận dạng tiếng nói.
