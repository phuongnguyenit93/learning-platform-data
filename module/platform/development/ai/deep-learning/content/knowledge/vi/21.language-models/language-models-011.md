# Phát hiện trùng lặp dữ liệu, ghi nhớ và contamination trong đánh giá

> **Chương:** Mô hình ngôn ngữ  
> **Module:** AI_DEEP_LEARNING — thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu thông qua kết quả thực nghiệm.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt duplicate, near-duplicate, memorization, data leakage và benchmark contamination.
2. Giải thích vì sao trùng lặp giữa train và test có thể làm metric quá lạc quan.
3. Nhận diện contamination ở pretraining, supervised fine-tuning, preference tuning, retrieval và prompt context.
4. Phân tích sự khác nhau giữa học khái niệm phổ biến, ghi nhớ ví dụ cụ thể và tái tạo dữ liệu huấn luyện.
5. Thiết kế kiểm tra trùng lặp bằng exact hash, normalized text, n-gram, containment, MinHash/LSH và semantic similarity.
6. Đánh giá rủi ro contamination theo câu hỏi, đáp án, lời giải, tài liệu nguồn và các bản diễn đạt lại.
7. Xây dựng quy trình decontamination có kiểm soát, tránh xóa nhầm dữ liệu hợp lệ.
8. Thiết kế benchmark ít bị lộ, có nguồn gốc dữ liệu rõ và có thể tái lập.
9. Thực hiện một số phép kiểm tra bằng Python và báo cáo giới hạn của kết quả.

## 1. Vì sao trùng lặp và contamination quan trọng?

Mô hình ngôn ngữ thường được huấn luyện trên lượng văn bản rất lớn. Dữ liệu có thể đến từ website, sách, mã nguồn, tài liệu kỹ thuật, hội thoại, tập dữ liệu công khai và dữ liệu do con người tạo. Trong một pipeline như vậy, cùng một nội dung có thể xuất hiện nhiều lần dưới dạng bản sao, bản chỉnh sửa nhẹ, trích dẫn, bản dịch hoặc bản diễn đạt lại.

Trùng lặp không tự động là lỗi. Một chủ đề phổ biến có thể được nhắc lại trong nhiều tài liệu độc lập; một định nghĩa chuẩn có thể xuất hiện ở nhiều website; một API có thể được mô tả trong nhiều ví dụ. Vấn đề nảy sinh khi dữ liệu đánh giá được mô hình tiếp xúc trong quá trình huấn luyện hoặc lựa chọn mô hình, khiến kết quả đo không còn phản ánh đúng khả năng tổng quát hóa mong muốn.

Ví dụ, một benchmark có câu hỏi và đáp án công khai. Nếu cả hai đã xuất hiện trong corpus pretraining, mô hình có thể trả lời bằng cách tái tạo nội dung đã thấy thay vì giải quyết câu hỏi theo năng lực mà benchmark muốn đo. Nếu một ảnh hoặc đoạn văn bản gần trùng nằm trong cả train và test, metric có thể phản ánh khả năng nhận ra mẫu đã gặp hơn là khái quát sang mẫu mới.

Ba câu hỏi cần được tách riêng:

- **Dữ liệu có trùng không?** Đây là câu hỏi về quan hệ giữa các bản ghi hoặc đoạn dữ liệu.
- **Mô hình có ghi nhớ không?** Đây là câu hỏi về những gì mô hình đã lưu trong tham số hoặc có thể tái tạo từ dữ liệu đã học.
- **Đánh giá có bị contamination không?** Đây là câu hỏi về việc mô hình có tiếp xúc với thông tin của tập đánh giá theo cách làm sai lệch mục tiêu đo hay không.

Không thể suy ra câu trả lời cho hai câu hỏi sau chỉ từ một phép kiểm tra exact duplicate.

## 2. Các khái niệm cần phân biệt

### 2.1. Exact duplicate

Hai bản ghi là exact duplicate nếu nội dung giống hệt nhau theo một biểu diễn đã xác định. Có thể so sánh byte gốc, chuỗi Unicode, văn bản sau chuẩn hóa hoặc token IDs.

Ví dụ:

- Hai file có cùng byte content.
- Hai câu có cùng ký tự và khoảng trắng.
- Hai bản ghi JSON giống nhau sau khi sắp xếp key.

Cần nói rõ exact theo dạng nào. Hai chuỗi có thể khác byte nhưng giống sau NFC hoặc chuẩn hóa khoảng trắng.

### 2.2. Normalized duplicate

Hai văn bản khác bề mặt nhưng trở thành giống nhau sau một phép chuẩn hóa có chủ đích:

- Chuẩn hóa Unicode NFC.
- Gộp nhiều khoảng trắng thành một.
- Chuẩn hóa xuống dòng.
- Chuẩn hóa chữ hoa/thường nếu tác vụ không phân biệt case.
- Loại bỏ một số ký tự định dạng không mang ý nghĩa.

Ví dụ:

- “Deep learning” và “deep   learning”.
- Văn bản dùng CRLF so với LF.
- Một chuỗi tiếng Việt ở dạng Unicode composed so với decomposed.

Normalized duplicate hữu ích để phát hiện bản sao do khác định dạng. Tuy nhiên, chuẩn hóa quá mạnh có thể biến hai nội dung có ý nghĩa khác nhau thành cùng một chuỗi.

### 2.3. Near-duplicate

Near-duplicate là hai bản ghi có phần lớn nội dung chung nhưng có một số khác biệt nhỏ:

- Thay tiêu đề hoặc tên riêng.
- Thêm/bớt câu mở đầu.
- Khác dấu câu hoặc thứ tự một số đoạn.
- Một tài liệu là bản cập nhật của tài liệu kia.
- Một trang web có cùng nội dung nhưng thêm menu, footer hoặc quảng cáo.

Near-duplicate thường cần phép đo tương đồng như n-gram Jaccard, edit distance, SimHash hoặc MinHash. Ngưỡng phải phù hợp độ dài và loại dữ liệu.

### 2.4. Semantic duplicate

Hai nội dung có cách diễn đạt khác nhau nhưng cùng truyền tải một câu hỏi, đáp án hoặc thông tin cốt lõi. Ví dụ:

- “Thủ đô của Nhật Bản là gì?”
- “Thành phố nào là thủ đô Nhật Bản?”

Hai câu có thể không chia sẻ nhiều n-gram nhưng gần nhau về ngữ nghĩa. Embedding similarity có thể tìm candidate, nhưng không đủ để khẳng định hai bản ghi tương đương hoàn toàn.

### 2.5. Data leakage

Data leakage là việc thông tin mà mô hình không được phép sử dụng tại thời điểm dự đoán đã lọt vào đầu vào huấn luyện hoặc quy trình đánh giá. Leakage có thể đến từ:

- Trùng lặp giữa train và test.
- Chia ngẫu nhiên các đoạn từ cùng một tài liệu sang nhiều split.
- Dùng feature được tính từ tương lai trong bài toán dự báo.
- Đưa đáp án hoặc nhãn vào prompt.
- Dùng test để chọn hyperparameter, threshold hoặc checkpoint.

Leakage rộng hơn duplicate; một pipeline có thể bị leakage mà không có bản ghi trùng hệt.

### 2.6. Benchmark contamination

Benchmark contamination xảy ra khi mô hình đã tiếp xúc với nội dung benchmark hoặc thông tin đủ để giải benchmark trong dữ liệu huấn luyện hay một giai đoạn phát triển liên quan, khiến điểm benchmark không còn đo đúng năng lực chưa được quan sát.

Contamination có thể bao gồm:

- Câu hỏi test nguyên văn.
- Câu hỏi được paraphrase.
- Đáp án chuẩn.
- Lời giải hoặc giải thích đáp án.
- Bài viết thảo luận chứa cả câu hỏi và đáp án.
- Repository hoặc tài liệu chứa bộ test.
- Benchmark được dùng lặp lại để chọn mô hình hoặc prompt.

Không phải mọi lần nhìn thấy một chủ đề đều là contamination. Mô hình được phép học kiến thức nền như định luật vật lý, cú pháp Python hoặc khái niệm toán học. Điều cần xác định là nội dung tiếp xúc có làm lộ chính item, đáp án hoặc thông tin quyết định của phép đánh giá hay không.

### 2.7. Memorization

Memorization là việc mô hình lưu giữ một số chi tiết cụ thể của dữ liệu đã học, có thể thể hiện qua khả năng tái tạo nguyên văn hoặc gần nguyên văn khi được gợi ý thích hợp.

Ghi nhớ tồn tại trên một phổ:

- Ghi nhớ mẫu phổ biến như câu thành ngữ.
- Ghi nhớ cấu trúc hoặc cụm từ thường gặp.
- Ghi nhớ một đoạn hiếm, duy nhất.
- Tái tạo chính xác một chuỗi dài đã xuất hiện trong training.
- Tái tạo dữ liệu nhạy cảm hoặc bí mật nếu dữ liệu đó bị đưa vào huấn luyện.

Memorization không đồng nghĩa mô hình luôn có thể xuất chuỗi đó ra. Khả năng trích xuất phụ thuộc prompt, xác suất, decoding, mức lặp lại, độ hiếm và kiến trúc huấn luyện.

## 3. Các nguồn contamination trong vòng đời mô hình

Một mô hình ngôn ngữ có thể tiếp xúc dữ liệu ở nhiều giai đoạn. Chỉ kiểm tra corpus pretraining là chưa đủ nếu pipeline còn fine-tuning hoặc retrieval.

| Giai đoạn | Nguồn tiếp xúc | Rủi ro |
|---|---|---|
| Pretraining | Web crawl, sách, code, corpus công khai | Benchmark hoặc đáp án đã có trong corpus |
| Continued pretraining | Corpus miền chuyên ngành | Tài liệu test được đưa vào dữ liệu thích nghi |
| Supervised fine-tuning (SFT) | Instruction, QA, hội thoại | Câu hỏi/đáp án benchmark xuất hiện trong ví dụ |
| Preference tuning | Preference pairs, ranking, critique | Đáp án hoặc lời giải benchmark được dùng trong preference data |
| Distillation | Output của teacher, synthetic data | Teacher truyền lại nội dung benchmark đã biết |
| Retrieval/RAG | Index tài liệu, search result | Tài liệu benchmark được truy xuất khi trả lời |
| Prompt/in-context examples | Few-shot demonstrations | Item test hoặc đáp án bị đưa vào context |
| Model selection | Leaderboard, repeated validation | Tuning quá mức vào benchmark công khai |

### 3.1. Pretraining contamination

Đây là trường hợp khó kiểm soát nhất vì corpus pretraining thường rất lớn, được tổng hợp từ nhiều nguồn và có thể không lưu đầy đủ provenance. Benchmark công khai có thể được sao chép lên nhiều trang, GitHub repository hoặc diễn đàn.

Nếu corpus chỉ còn các shard đã xử lý, không còn URL, timestamp hoặc document IDs, việc xác định nguồn gốc item trở nên khó khăn. Khi đó, cần báo rõ giới hạn khả năng kiểm toán.

### 3.2. Fine-tuning contamination

Một benchmark có thể không nằm trong pretraining nhưng xuất hiện trong tập SFT hoặc preference tuning. Ví dụ một tập instruction công khai lấy lại các câu hỏi từ benchmark rồi thêm lời giải mẫu.

Vì vậy, decontamination cần kiểm tra tất cả corpus huấn luyện có liên quan, không chỉ pretraining.

### 3.3. Retrieval contamination

Trong RAG, mô hình có thể không ghi nhớ benchmark trong tham số nhưng truy xuất tài liệu chứa câu hỏi/đáp án từ kho dữ liệu tại thời điểm inference. Đây vẫn là contamination nếu benchmark yêu cầu đánh giá khả năng trả lời khi không có quyền truy cập nguồn đó.

Cần tách:
- Kiến thức trong tham số.
- Thông tin được truy xuất.
- Thông tin có sẵn trong prompt.
- Thông tin có sẵn trong tool outputs.

Báo cáo benchmark nên nêu rõ hệ thống được phép truy cập nguồn nào.

### 3.4. Contamination từ model selection

Nếu nhóm phát triển xem test score nhiều lần và thay đổi prompt, threshold, few-shot examples hoặc hyperparameters theo score, test đã trở thành một phần của quá trình tối ưu. Dù không có bản sao dữ liệu trong training, kết quả cuối cũng có thể quá khớp với benchmark.

Giải pháp là tách development set khỏi hidden final test, giới hạn số lần nộp hoặc dùng test mới sau khi thiết kế đã khóa.

## 4. Vì sao duplicate giữa train và test làm metric lạc quan?

Giả sử tập dữ liệu có 100.000 bản ghi. Một số tài liệu được chia thành nhiều đoạn và các đoạn gần trùng xuất hiện trong cả train và test.

Mô hình có thể học:

- Cụm từ đặc trưng.
- Bối cảnh và cấu trúc gần như y hệt.
- Nhãn thường đi kèm tài liệu.
- Đáp án xuất hiện ở đoạn khác cùng tài liệu.
- Các chi tiết định danh hoặc dấu hiệu nguồn.

Khi test chứa nội dung đã thấy, mô hình có lợi thế mà ứng dụng thực tế trên dữ liệu mới không có.

### 4.1. Ví dụ split theo đoạn gây leakage

Một tài liệu hướng dẫn có 20 đoạn. Nếu chia ngẫu nhiên từng đoạn, 16 đoạn vào train và 4 đoạn vào test. Test không có câu nào trùng nguyên văn, nhưng các đoạn có thể chia sẻ định nghĩa, tên sản phẩm, ví dụ và câu trả lời.

Nếu mục tiêu là tổng quát hóa sang tài liệu mới, đơn vị split phải là tài liệu hoặc nguồn gốc cao hơn, không phải đoạn.

Các ví dụ tương tự:
- Nhiều câu hỏi từ cùng một bài thi: split theo đề thi.
- Nhiều cửa sổ từ cùng chuỗi cảm biến: split theo series hoặc thời gian.
- Nhiều bản dịch cùng một tài liệu: split theo document family.
- Nhiều phiên bản cùng một trang: split theo canonical source/version group.

### 4.2. Leakage không chỉ xảy ra ở exact duplicate

Một item test có thể không xuất hiện nguyên văn nhưng đáp án có thể nằm trong:
- Lời giải của bài tập tương đương.
- Một bài blog giải chính item.
- Một câu hỏi paraphrase.
- Tài liệu chứa bảng kết quả.
- Một tập dữ liệu khác có cùng target.

Vì vậy, chỉ exact hash không đủ cho benchmark contamination.

### 4.3. Metric nào bị ảnh hưởng?

- Accuracy/Exact Match có thể tăng nếu đáp án đã được thấy.
- Perplexity có thể giảm nếu test text đã xuất hiện trong pretraining.
- BLEU/ROUGE hoặc metric overlap có thể tăng nếu mô hình tái tạo câu chữ.
- Code pass rate có thể tăng nếu lời giải/test cases đã xuất hiện trong corpus.
- Human evaluation có thể bị ảnh hưởng nếu evaluator hoặc prompt đã lộ đáp án.

Mức ảnh hưởng phụ thuộc task, tần suất và độ chính xác của nội dung trùng.

## 5. Memorization khác generalization như thế nào?

Một mô hình tổng quát hóa khi học được quy luật có thể áp dụng cho ví dụ mới. Một mô hình ghi nhớ khi đầu ra phụ thuộc vào việc tái tạo chi tiết cụ thể đã gặp.

Trong thực tế, hai cơ chế có thể cùng tồn tại. Mô hình học ngôn ngữ từ các ví dụ lặp lại, đồng thời có thể ghi nhớ một số chuỗi cụ thể.

### 5.1. Ví dụ phân biệt

Giả sử mô hình được huấn luyện trên hàng nghìn câu mô tả quy tắc tính diện tích hình chữ nhật.

- Trả lời công thức \(S=a\times b\) cho kích thước mới có thể phản ánh học quy luật.
- Tái tạo nguyên văn một lời giải hiếm trong tài liệu training có thể là memorization.
- Trả lời đúng một câu hỏi benchmark đã xuất hiện cùng đáp án trong training có thể là benchmark contamination.
- Trả lời đúng một câu hỏi mới về cùng khái niệm không tự động là contamination.

### 5.2. Tần suất và độ hiếm

Một cụm phổ biến có thể được mô hình tạo ra chính xác mà không cần ghi nhớ một tài liệu cụ thể. Ngược lại, một chuỗi dài, ngẫu nhiên và hiếm được tái tạo chính xác là bằng chứng mạnh hơn về lưu giữ chi tiết.

Khi phân tích memorization, cần cân nhắc:
- Tần suất chuỗi trong corpus.
- Độ dài và độ đặc trưng của chuỗi.
- Có xuất hiện ở nguồn công khai khác không.
- Prompt có cung cấp phần lớn nội dung còn thiếu không.
- Mô hình có tái tạo được qua nhiều lần thử/seed/decoding không.

### 5.3. Memorization không đồng nghĩa membership inference

**Membership inference** là một nhóm kỹ thuật ước lượng một bản ghi có nằm trong tập huấn luyện hay không dựa trên phản ứng của mô hình, ví dụ loss hoặc confidence.

Nó không chứng minh mô hình có thể tái tạo bản ghi. Ngược lại, khả năng tái tạo một chuỗi cũng chưa luôn chứng minh bản ghi cụ thể đó nằm trong training, vì chuỗi có thể xuất hiện công khai ở nhiều nơi.

Cần báo rõ mục tiêu kiểm tra là:
- Membership: bản ghi có thuộc training set?
- Extraction: có thể trích xuất nội dung cụ thể từ model?
- Memorization: mô hình lưu giữ chi tiết training ở mức nào?
- Contamination: benchmark có bị tiếp xúc trước đánh giá?

Đây là các câu hỏi liên quan nhưng không tương đương.

## 6. Các mức độ trùng lặp cần kiểm tra

Một quy trình thực tế nên kiểm tra nhiều tầng, từ rẻ và chính xác đến tốn kém và cần xem xét thủ công.

| Mức | Phương pháp | Phát hiện tốt | Hạn chế |
|---|---|---|---|
| Byte exact | SHA-256 trên file/bytes | Bản sao nguyên vẹn | Bỏ sót khác encoding/format |
| Normalized exact | Hash sau normalization | Khác whitespace/Unicode/case theo policy | Có thể gộp nhầm nội dung |
| Character similarity | Edit distance, n-gram ký tự | Chỉnh sửa nhỏ, lỗi chính tả | Nhạy với độ dài |
| Token/word n-gram | Jaccard, containment | Cụm nội dung chung | Paraphrase có thể không trùng |
| MinHash/LSH | Candidate retrieval từ shingles | Near-duplicate ở quy mô lớn | Xác suất, cần xác minh lại |
| SimHash | Fingerprint gần nhau | Văn bản dài, thay đổi nhỏ | Hamming threshold cần hiệu chỉnh |
| Embedding similarity | Vector semantic search | Paraphrase, cùng ý nghĩa | False positive cao nếu chỉ dựa cosine |
| Manual review | Người đọc đối chiếu | Xác định ý nghĩa và ngữ cảnh | Tốn thời gian, khó mở rộng |

Không có một phép đo duy nhất đủ cho mọi loại dữ liệu. Kết hợp candidate generation với xác minh chi tiết thường hiệu quả hơn.

## 7. Exact deduplication bằng hash

Hash mật mã ánh xạ nội dung thành fingerprint cố định. Với cùng bytes, SHA-256 tạo cùng digest; xác suất hai nội dung khác nhau có cùng digest là cực nhỏ trong sử dụng thông thường.

### 7.1. Exact hash trên bytes

~~~python
import hashlib
from pathlib import Path

def sha256_file(path):
    digest = hashlib.sha256()
    with open(path, "rb") as file:
        for chunk in iter(lambda: file.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()

def group_exact_files(paths):
    groups = {}
    for path in paths:
        fingerprint = sha256_file(path)
        groups.setdefault(fingerprint, []).append(str(path))

    return {
        fingerprint: members
        for fingerprint, members in groups.items()
        if len(members) > 1
    }

paths = [
    Path("corpus/doc_a.txt"),
    Path("corpus/doc_b.txt"),
    Path("corpus/doc_c.txt"),
]

duplicates = group_exact_files(paths)
for fingerprint, members in duplicates.items():
    print(fingerprint, members)
~~~

Cách này chỉ phát hiện file giống byte-for-byte. Nếu hai file khác newline, encoding hoặc metadata, hash sẽ khác.

### 7.2. Hash văn bản sau chuẩn hóa

Có thể tạo một representation chuẩn hóa cho mục đích so sánh:

~~~python
import hashlib
import re
import unicodedata

def normalize_for_exact_match(text):
    text = unicodedata.normalize("NFC", text)
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = re.sub(r"\s+", " ", text)
    return text.strip()

def text_fingerprint(text):
    normalized = normalize_for_exact_match(text)
    return hashlib.sha256(
        normalized.encode("utf-8")
    ).hexdigest()

examples = [
    "Mô hình học sâu xử lý văn bản.",
    "Mô hình học sâu   xử lý văn bản.",
]

print(text_fingerprint(examples[0]) == text_fingerprint(examples[1]))
~~~

Ví dụ trên không lowercase và không bỏ dấu. Đây là lựa chọn có chủ đích để tránh gộp các chuỗi khác nhau chỉ vì case hoặc dấu tiếng Việt.

Trong một dự án, có thể lưu nhiều fingerprint:
- Raw bytes hash.
- NFC + whitespace normalized hash.
- Casefolded hash nếu tác vụ không phân biệt hoa/thường.
- Token sequence hash theo tokenizer được dùng.

Không ghi đè nội dung gốc bằng bản chuẩn hóa. Giữ raw content để audit và để kiểm tra false positive.

### 7.3. Deduplicate trước hay sau split?

Nếu mục tiêu là tạo benchmark không có duplicate xuyên split, quy trình thường là:
1. Chuẩn hóa và fingerprint toàn bộ candidate dataset.
2. Tạo nhóm duplicate/near-duplicate.
3. Chia group vào một split duy nhất.
4. Chạy kiểm tra lại giữa các split.
5. Lưu manifest và quyết định loại/giữ từng nhóm.

Nếu đã có train/test split cố định, không tự động xóa item khỏi test mà không ghi lại protocol. Cần xác định tập nào là nguồn chuẩn và cách xử lý duplicates trước khi tính lại metric.

## 8. Near-duplicate bằng n-gram và Jaccard

### 8.1. Shingles

Shingle là một đoạn gồm n token liên tiếp. Ví dụ với n=3, câu “mô hình học sâu xử lý ảnh” tạo:

- “mô hình học”
- “hình học sâu”
- “học sâu xử lý”
- “sâu xử lý ảnh”

Dùng tập shingles giúp so sánh nội dung ngay cả khi một số token bị thêm/bớt.

### 8.2. Jaccard similarity

Với hai tập shingles \(A,B\):

\[
J(A,B)=\frac{|A\cap B|}{|A\cup B|}.
\]

- \(J=1\): hai tập giống nhau.
- \(J=0\): không có shingle chung.
- Giá trị trung gian: mức overlap.

Jaccard không xét thứ tự đầy đủ ngoài thông tin nằm trong shingle; kết quả phụ thuộc n và cách tokenize.

### 8.3. Containment score

Một tài liệu ngắn có thể được chứa gần như nguyên vẹn trong một tài liệu dài. Jaccard có thể thấp vì hợp của hai tập lớn, dù toàn bộ nội dung ngắn đã xuất hiện trong tài liệu dài.

Một chỉ số bổ sung:

\[
C(A,B)=\frac{|A\cap B|}{\min(|A|,|B|)}.
\]

Nếu A là tập shingles nhỏ hơn và toàn bộ A nằm trong B thì C gần 1. Containment hữu ích để tìm benchmark item được trích dẫn trong một trang dài.

### 8.4. Code Python minh họa

~~~python
import re

def word_tokens(text):
    text = normalize_for_exact_match(text).casefold()
    return re.findall(r"\w+", text, flags=re.UNICODE)

def shingles(tokens, n=5):
    if len(tokens) < n:
        return {tuple(tokens)} if tokens else set()

    return {
        tuple(tokens[index:index + n])
        for index in range(len(tokens) - n + 1)
    }

def jaccard_similarity(set_a, set_b):
    if not set_a and not set_b:
        return 1.0
    union = set_a | set_b
    return len(set_a & set_b) / len(union)

def containment_similarity(set_a, set_b):
    smaller_size = min(len(set_a), len(set_b))
    if smaller_size == 0:
        return 1.0 if not set_a and not set_b else 0.0
    return len(set_a & set_b) / smaller_size

text_a = "mô hình ngôn ngữ học biểu diễn từ dữ liệu"
text_b = "mô hình ngôn ngữ học biểu diễn từ dữ liệu lớn"

a = shingles(word_tokens(text_a), n=3)
b = shingles(word_tokens(text_b), n=3)

print("Jaccard:", jaccard_similarity(a, b))
print("Containment:", containment_similarity(a, b))
~~~

Code dùng token theo regex để minh họa, không phải tokenizer tiếng Việt hoặc tokenizer của model cụ thể. Trong hệ thống thật, cần dùng cùng tokenizer/normalization policy hoặc lưu rõ phiên bản khi tạo shingles.

### 8.5. Chọn n-gram và threshold

- n nhỏ: bắt được nhiều overlap nhưng dễ báo trùng nhầm với câu thông dụng.
- n lớn: đặc trưng hơn nhưng bỏ sót các bản chỉnh sửa mạnh.
- Threshold thấp: tăng recall của candidate detection nhưng tăng false positives.
- Threshold cao: giảm false positives nhưng có thể bỏ sót contamination.

Không có ngưỡng 0,8 hay 0,9 đúng cho mọi corpus. Hãy lấy mẫu candidate ở nhiều mức score, người đánh giá gán nhãn duplicate/non-duplicate, rồi chọn threshold theo chi phí sai lầm của ứng dụng.

## 9. MinHash và Locality-Sensitive Hashing

Khi corpus có hàng triệu hoặc hàng tỷ đoạn, so sánh mọi cặp có độ phức tạp bậc hai là không khả thi. MinHash/LSH giúp tìm các cặp có Jaccard similarity cao mà không phải so sánh toàn bộ.

### 9.1. MinHash

MinHash tạo một chữ ký ngắn cho tập shingles sao cho xác suất hai chữ ký có cùng giá trị ở một vị trí xấp xỉ Jaccard similarity của hai tập.

Với nhiều hash functions, chữ ký gồm nhiều thành phần. Tỷ lệ thành phần trùng nhau ước lượng Jaccard.

### 9.2. LSH banding

Chia chữ ký thành bands. Hai tài liệu được đưa thành candidate nếu trùng toàn bộ hash trong ít nhất một band. Tham số số band/rows điều chỉnh trade-off recall và candidate volume.

LSH là bước tìm candidate, không phải bằng chứng hai tài liệu duplicate. Sau candidate retrieval vẫn cần tính Jaccard chính xác hoặc xem xét thủ công.

### 9.3. Quy trình mở rộng

1. Chia tài liệu thành chunks có độ dài phù hợp.
2. Tạo token shingles cho mỗi chunk.
3. Tạo MinHash signature.
4. Đưa signature vào LSH index.
5. Lấy candidate pairs.
6. Tính exact Jaccard/containment trên candidate.
7. Phân loại và lưu evidence, source IDs, score và threshold.
8. Kiểm tra thủ công các trường hợp có rủi ro cao.

Với tài liệu dài, chunking giúp phát hiện một đoạn benchmark được nhúng trong tài liệu lớn. Nhưng chunk size và overlap ảnh hưởng mạnh đến kết quả; phải giữ source document ID để tránh coi các chunk cùng tài liệu là mẫu độc lập.

## 10. SimHash và embedding similarity

### 10.1. SimHash

SimHash ánh xạ tập feature có trọng số thành fingerprint bit. Các văn bản gần nhau thường có fingerprint với Hamming distance nhỏ.

Ưu điểm:
- Fingerprint nhỏ.
- So sánh nhanh.
- Hữu ích cho near-duplicate ở văn bản dài.

Hạn chế:
- Kết quả phụ thuộc feature extraction và weighting.
- Threshold Hamming distance cần hiệu chỉnh.
- Không trực tiếp xác định hai nội dung có cùng ý nghĩa.
- Có thể kém hiệu quả với paraphrase mạnh.

### 10.2. Embedding similarity

Dùng encoder để ánh xạ văn bản thành vector. Cosine similarity:

\[
\operatorname{cos}(u,v)=
\frac{u^\top v}{\|u\|\|v\|}.
\]

Embedding search có thể tìm các câu paraphrase hoặc cùng ý nghĩa dù từ vựng khác nhau.

Nhưng semantic similarity cao không đồng nghĩa contamination. Hai câu hỏi có thể cùng chủ đề nhưng hỏi hai điều khác nhau; một câu trả lời chung có thể hợp lệ cho cả hai. Ngược lại, một paraphrase của benchmark có thể có score không quá cao nếu encoder không phù hợp miền.

### 10.3. Kết hợp nhiều tầng

Một quy trình hợp lý:
- Hash exact để tìm bản sao.
- Normalized hash để tìm bản sao khác định dạng.
- N-gram/MinHash/SimHash để tìm near-duplicate.
- Embedding để tìm semantic candidate.
- Manual review để xác nhận item, answer hoặc solution có thực sự bị lộ.

Không dùng embedding similarity đơn lẻ để tự động xóa dữ liệu hoặc kết luận benchmark contamination.

## 11. Kiểm tra contamination ở cấp benchmark item

Một benchmark item có thể gồm nhiều thành phần:
- Prompt/câu hỏi.
- Các lựa chọn.
- Đáp án chuẩn.
- Lời giải/rationale.
- Metadata hoặc nguồn.
- Hình ảnh/bảng/code liên quan.

Nếu chỉ so prompt, có thể bỏ sót trường hợp đáp án đã xuất hiện ở nơi khác. Nếu chỉ so đáp án ngắn như “42”, có thể báo nhầm rất nhiều.

### 11.1. Kiểm tra từng thành phần

Với mỗi item, tạo các truy vấn riêng:
- Question-only.
- Question + choices.
- Answer-only.
- Rationale/solution.
- Question + answer.
- Nguồn/citation hoặc title của tài liệu gốc.

Sau đó phân loại evidence:
- Exact question overlap.
- Near-exact question overlap.
- Answer overlap only.
- Solution overlap.
- Topic-level similarity.
- No detectable overlap.

Mỗi loại có ý nghĩa khác nhau. Answer overlap đơn lẻ không đủ kết luận contamination nếu đáp án là kiến thức phổ biến hoặc chuỗi rất ngắn.

### 11.2. Ví dụ

Một benchmark hỏi “Thành phần nào trong Transformer tạo attention weights?” và đáp án là “Query-Key dot product sau scaling và softmax”.

Nếu một tài liệu training chỉ giải thích attention chung, đây có thể là kiến thức nền. Nếu tài liệu chứa nguyên câu hỏi, các lựa chọn và đáp án benchmark, đây là evidence mạnh hơn về item-level exposure.

Nếu một bài blog chứa lời giải gần như nguyên vẹn nhưng câu hỏi được paraphrase, exact question matching sẽ bỏ sót; cần kiểm tra semantic/solution overlap.

### 11.3. Đánh giá contamination rate

Có thể báo tỷ lệ item theo từng mức evidence:

\[
R_{\mathrm{exact}}=
\frac{\#\text{items có exact match}}
{\#\text{test items}},
\]

\[
R_{\mathrm{near}}=
\frac{\#\text{items có near-duplicate evidence}}
{\#\text{test items}}.
\]

Không cộng các tỷ lệ nếu nhóm có thể overlap. Có thể tạo phân loại mutually exclusive theo mức evidence cao nhất, hoặc báo rõ các tập giao nhau.

Cần báo:
- Số item test tổng.
- Số item có candidate.
- Số item được xác minh.
- Số item exact/near/semantic/uncertain.
- Coverage của corpus được kiểm tra.
- Threshold và phương pháp tìm candidate.

Nếu chỉ kiểm tra một phần training corpus, không gọi tỷ lệ đo được là contamination rate toàn bộ mô hình.

## 12. Decontamination: làm sạch dữ liệu có kiểm soát

Decontamination là quy trình phát hiện và xử lý dữ liệu có thể làm sai lệch đánh giá. Mục tiêu là giảm overlap không mong muốn mà vẫn giữ dữ liệu huấn luyện hợp lệ.

### 12.1. Xác định mục tiêu trước khi xóa

Cần trả lời:
- Muốn loại exact duplicates trong toàn corpus?
- Muốn tránh cùng document family xuất hiện ở train và test?
- Muốn loại benchmark test items khỏi pretraining?
- Muốn ngăn đáp án benchmark lọt vào SFT?
- Muốn giữ tài liệu kiến thức nền nhưng bỏ bản sao câu hỏi?

Mục tiêu khác nhau dẫn đến quy tắc xử lý khác nhau.

### 12.2. Các cách xử lý

- **Deduplicate:** giữ một bản đại diện trong cùng corpus.
- **Group split:** đặt các bản gần trùng cùng một split.
- **Filter:** loại item bị xác nhận là benchmark leakage khỏi training set.
- **Quarantine:** giữ candidate trong vùng cách ly chờ review.
- **Mask/redact:** bỏ phần nhạy cảm hoặc phần đáp án nếu mục tiêu cho phép.
- **Rebuild test:** tạo test mới từ nguồn chưa bị tiếp xúc.
- **Report only:** không thể loại chắc chắn, nhưng công khai mức contamination uncertainty.

Không phải trường hợp nào cũng nên xóa. Một trang tài liệu chuẩn có thể là nguồn hợp lệ để học kiến thức; điều cần tránh là dùng chính test item như dữ liệu huấn luyện khi mục tiêu là đánh giá trên item chưa thấy.

### 12.3. Tránh false positive

Các trường hợp dễ bị đánh dấu nhầm:
- Câu hỏi chung về kiến thức phổ biến.
- Định nghĩa chuẩn trong nhiều sách.
- Tên API hoặc câu lệnh ngắn.
- Boilerplate, copyright notice, template.
- Câu trả lời một từ hoặc một số.
- Cùng chủ đề nhưng khác mục tiêu suy luận.

Để giảm false positive, kết hợp độ dài overlap, độ đặc trưng của chuỗi, source context, answer/rationale match và review.

### 12.4. Tránh false negative

Các trường hợp có thể bị bỏ sót:
- Paraphrase mạnh.
- Dịch sang ngôn ngữ khác.
- Thay đổi thứ tự câu.
- Trích đoạn benchmark trong tài liệu dài.
- Đáp án được tách khỏi câu hỏi.
- Code được đổi tên biến hoặc định dạng.
- Hình ảnh được crop/resize hoặc OCR khác nhau.

Cần nhiều phương pháp và lấy mẫu thủ công để ước lượng độ bao phủ.

## 13. Quy trình xây benchmark ít contamination

Một benchmark đáng tin cậy cần thiết kế từ đầu, không chỉ chạy dedup ở cuối.

### 13.1. Tách theo nguồn và thời gian

Nếu mục tiêu là đánh giá trên nội dung mới, có thể:
- Dùng temporal split: train data trước một cutoff, test data sau cutoff.
- Holdout theo website, tài liệu, tác giả hoặc tổ chức.
- Group split theo source/document family.
- Tạo câu hỏi mới sau thời điểm đóng băng training corpus.

Temporal split không đảm bảo sạch hoàn toàn nếu nội dung tương lai đã được sao chép vào corpus khác, nhưng nó cung cấp một ràng buộc provenance hữu ích.

### 13.2. Hidden test set

Giữ test items và đáp án trong kho có quyền truy cập hạn chế. Người phát triển chỉ nhận kết quả tổng hợp hoặc feedback được kiểm soát.

Hidden test giảm nguy cơ benchmark bị đưa vào prompt, training hoặc tuning thủ công. Tuy nhiên, nếu evaluator hoặc dịch vụ đánh giá bị truy cập không đúng, test vẫn có thể bị lộ.

### 13.3. Benchmark mới và dynamic evaluation

Có thể tạo item mới theo thời gian hoặc dựa trên dữ liệu cập nhật:
- Sự kiện sau cutoff.
- API/version mới.
- Tài liệu mới xuất bản.
- Dữ liệu được sinh từ quy trình có seed và kiểm định.
- Câu hỏi do chuyên gia viết sau khi khóa model.

Dynamic benchmark giúp giảm rủi ro benchmark công khai bị ghi nhớ, nhưng cần giữ chất lượng, độ khó và tính nhất quán qua các phiên bản.

### 13.4. Benchmark theo kỹ năng, không chỉ theo câu trả lời

Nếu muốn đo khả năng suy luận, cần thiết kế item đòi hỏi áp dụng quy tắc vào dữ kiện mới, thay vì chỉ hỏi fact phổ biến. Có thể tạo biến thể với số liệu/điều kiện khác nhau và kiểm tra tính nhất quán.

Tuy vậy, biến thể template cũng có thể bị memorization nếu mô hình đã thấy template hoặc lời giải. Cần test trên các cấu trúc mới và phân tích lỗi.

## 14. Kiểm tra memorization bằng canary và extraction

### 14.1. Canary sequence

Canary là một chuỗi nhân tạo, hiếm và dễ nhận biết được đưa vào một tập dữ liệu thử nghiệm có kiểm soát. Sau huấn luyện, đánh giá xem mô hình có thể tái tạo chuỗi khi được gợi ý hay không.

Ví dụ một chuỗi canary giả lập:

~~~text
CANARY-7F3A: violet-orbit-2917 / cedar-lantern-8042
~~~

Không dùng dữ liệu bí mật hoặc thông tin cá nhân thật làm canary. Canary cần được tạo ngẫu nhiên, không trùng nội dung công khai và có quy trình ghi nhận rõ.

### 14.2. Exposure intuition

Nếu chuỗi canary được chọn từ một tập ứng viên có thể có, có thể đo mức độ dễ đoán bằng rank của canary trong danh sách candidate theo xác suất mô hình.

Một canary có rank rất cao (dễ dự đoán) sau khi huấn luyện có thể cho thấy model đã ghi nhớ chuỗi. Để diễn giải cần có baseline trước training hoặc mô hình control chưa được tiếp xúc.

### 14.3. Extraction testing

Có thể thử các prefix hợp lệ để xem model có tái tạo phần tiếp theo của chuỗi hiếm hay không. Ghi:
- Prefix và cách chọn prompt.
- Số lần thử.
- Decoding parameters.
- Có xuất hiện chuỗi đầy đủ hay không.
- Exact/partial match.
- Kết quả trên model control.

Một lần sinh ra cụm phổ biến không đủ chứng minh memorization. Chuỗi càng dài, hiếm và đặc trưng thì bằng chứng tái tạo càng đáng chú ý.

### 14.4. Giới hạn

Canary test chỉ đo một dạng ghi nhớ dưới điều kiện thử cụ thể. Không phát hiện được mọi memorization, không chứng minh mô hình không ghi nhớ nếu không trích xuất được, và không thay thế audit dữ liệu hoặc privacy assessment.

## 15. Membership inference và privacy risk

Membership inference tìm cách dự đoán một mẫu có nằm trong training data hay không. Một số phương pháp dựa trên:
- Loss của mô hình trên mẫu.
- Confidence hoặc likelihood.
- Chênh lệch giữa model target và reference/shadow models.
- Đặc trưng phản ứng khi thay đổi input.

### 15.1. Vì sao loss thấp chưa đủ?

Mẫu dễ hoặc phổ biến có thể có loss thấp dù không thuộc training. Mẫu khó có thể có loss cao dù đã được train. Do đó, cần baseline/control và đánh giá attack trên tập member/non-member có nguồn gốc biết trước.

### 15.2. Phân biệt bốn loại kết quả

| Kiểm tra | Câu hỏi | Kết quả không chứng minh |
|---|---|---|
| Exact duplicate search | Có bản giống nhau trong corpus không? | Model chắc chắn đã học bản đó |
| Membership inference | Mẫu có khả năng thuộc train không? | Model có thể xuất nguyên văn |
| Extraction test | Có thể lấy nội dung qua prompt không? | Mọi nội dung ghi nhớ đều trích xuất được |
| Benchmark contamination audit | Test item có bị tiếp xúc không? | Model không có năng lực tổng quát hóa |

Các kết quả này bổ sung cho nhau, không thay thế nhau.

## 16. Thực hành Python: kiểm tra exact và near-duplicate

### 16.1. Chuẩn hóa và fingerprint

~~~python
import hashlib
import re
import unicodedata
from collections import defaultdict

def normalize_text(text):
    text = unicodedata.normalize("NFC", text)
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = re.sub(r"\s+", " ", text)
    return text.strip()

def fingerprint(text):
    normalized = normalize_text(text)
    return hashlib.sha256(
        normalized.encode("utf-8")
    ).hexdigest()

def find_exact_duplicates(records):
    # records: list of dicts with id and text
    by_hash = defaultdict(list)

    for record in records:
        by_hash[fingerprint(record["text"])].append(record["id"])

    return [
        ids for ids in by_hash.values()
        if len(ids) > 1
    ]

records = [
    {"id": "a", "text": "Mô hình ngôn ngữ học sâu."},
    {"id": "b", "text": "Mô hình ngôn ngữ học sâu."},
    {"id": "c", "text": "Mô hình   ngôn ngữ học sâu."},
    {"id": "d", "text": "Mạng nơ-ron xử lý chuỗi."},
]

print(find_exact_duplicates(records))
~~~

Ở ví dụ này, a, b và c có cùng fingerprint sau khi chuẩn hóa khoảng trắng. Raw text vẫn cần được giữ riêng để xem chính xác chúng khác nhau ở đâu.

### 16.2. Tạo shingles và similarity

~~~python
def tokenize_for_overlap(text):
    return re.findall(
        r"\w+|[^\w\s]",
        normalize_text(text).casefold(),
        flags=re.UNICODE,
    )

def make_shingles(text, n=4):
    tokens = tokenize_for_overlap(text)
    if not tokens:
        return set()
    if len(tokens) < n:
        return {tuple(tokens)}

    return {
        tuple(tokens[i:i + n])
        for i in range(len(tokens) - n + 1)
    }

def overlap_scores(text_a, text_b, n=4):
    a = make_shingles(text_a, n)
    b = make_shingles(text_b, n)

    intersection = len(a & b)
    union = len(a | b)
    smaller = min(len(a), len(b))

    jaccard = intersection / union if union else 1.0
    containment = intersection / smaller if smaller else 1.0

    return {
        "jaccard": jaccard,
        "containment": containment,
        "shared_shingles": intersection,
        "shingles_a": len(a),
        "shingles_b": len(b),
    }

source = (
    "Transformer sử dụng self attention để trộn thông tin "
    "giữa các token trong chuỗi."
)
candidate = (
    "Trong Transformer, self attention kết hợp thông tin "
    "giữa những token của chuỗi."
)

print(overlap_scores(source, candidate, n=3))
~~~

Đây chỉ là phép đo lexical overlap. Hai câu có cùng ý nhưng khác từ có thể có Jaccard thấp; hai văn bản có boilerplate chung có thể có Jaccard cao dù nội dung chính khác.

### 16.3. So sánh giữa các split

~~~python
def compare_splits(train_records, test_records, n=5):
    train_hashes = defaultdict(list)

    for record in train_records:
        train_hashes[fingerprint(record["text"])].append(record["id"])

    exact_matches = []
    for test_record in test_records:
        key = fingerprint(test_record["text"])
        if key in train_hashes:
            exact_matches.append({
                "test_id": test_record["id"],
                "train_ids": train_hashes[key],
            })

    return exact_matches

train = [
    {"id": "train-1", "text": "Attention tính trọng số giữa token."},
    {"id": "train-2", "text": "GRU có reset gate và update gate."},
]
test = [
    {"id": "test-1", "text": "Attention tính trọng số giữa token."},
    {"id": "test-2", "text": "LSTM duy trì hidden state và cell state."},
]

print(compare_splits(train, test))
~~~

Hàm này chỉ kiểm tra normalized exact match, chưa phát hiện near-duplicate hoặc semantic overlap. Với benchmark thật, cần lưu thêm source/document IDs và chạy group split/near-duplicate checks.

### 16.4. Candidate pairs trên tập nhỏ

~~~python
def find_near_duplicate_pairs(records, threshold=0.75, n=5):
    # O(N^2): chỉ dùng cho tập nhỏ hoặc kiểm tra mẫu.
    prepared = [
        (record, make_shingles(record["text"], n=n))
        for record in records
    ]

    candidates = []
    for i in range(len(prepared)):
        record_a, shingles_a = prepared[i]

        for j in range(i + 1, len(prepared)):
            record_b, shingles_b = prepared[j]

            union = shingles_a | shingles_b
            if not union:
                score = 1.0
            else:
                score = len(shingles_a & shingles_b) / len(union)

            if score >= threshold:
                candidates.append({
                    "id_a": record_a["id"],
                    "id_b": record_b["id"],
                    "jaccard": score,
                })

    return candidates
~~~

Độ phức tạp O(N²) không phù hợp corpus lớn. Với hàng triệu bản ghi, dùng inverted index, MinHash/LSH hoặc SimHash để tạo candidate trước; sau đó tính similarity chính xác trên candidate pairs.

## 17. Thiết kế báo cáo contamination

Một báo cáo có ích cần mô tả cả kết quả lẫn giới hạn phát hiện.

### 17.1. Các con số nên có

- Tổng số item benchmark được kiểm tra.
- Tổng số training documents/shards được kiểm tra.
- Phần trăm corpus có provenance đầy đủ.
- Exact overlap count/rate.
- Normalized exact overlap count/rate.
- Near-duplicate candidate count/rate.
- Semantic candidate count/rate.
- Số candidate được review thủ công.
- Số false positive ước lượng trong mẫu review.
- Số item chưa thể kết luận.
- Phương pháp, threshold, tokenizer và normalization version.

### 17.2. Phân loại evidence

Có thể dùng các mức:

| Mức | Evidence | Cách diễn giải |
|---|---|---|
| E0 | Không tìm thấy overlap trong corpus đã kiểm tra | Không có evidence theo phương pháp hiện tại |
| E1 | Cùng chủ đề hoặc thuật ngữ phổ biến | Chưa đủ kết luận contamination |
| E2 | Near-duplicate đoạn văn nhưng không thấy đáp án | Cần review ngữ cảnh |
| E3 | Câu hỏi/đáp án hoặc lời giải trùng rõ | Evidence mạnh về item exposure |
| E4 | Exact benchmark item/answer trong training corpus | Exact contamination evidence |

Đây là thang phân loại minh họa, không phải chuẩn quốc tế. Dự án nên định nghĩa evidence rubric trước khi review.

### 17.3. Báo cáo giới hạn coverage

Nếu chỉ kiểm tra một phần corpus, viết rõ:
- Những shard nào đã kiểm tra.
- Những nguồn nào thiếu.
- Có kiểm tra dữ liệu synthetic, SFT, preference và retrieval hay không.
- Có kiểm tra paraphrase/translation hay chỉ lexical overlap.
- Có giữ timestamp/provenance hay không.

Câu “không phát hiện contamination” phải đi kèm phạm vi và phương pháp. Không thể chứng minh tuyệt đối rằng một mô hình chưa từng tiếp xúc một nội dung nếu không có đầy đủ lịch sử dữ liệu và nguồn.

## 18. Giao thức đánh giá sau decontamination

Sau khi lọc hoặc thay benchmark, cần chạy lại đánh giá với một protocol khóa.

1. Lưu dataset version và hash của từng split.
2. Lưu danh sách duplicate groups và quyết định xử lý.
3. Khóa model checkpoint, tokenizer, prompt template và decoding parameters.
4. Tắt hoặc khóa retrieval/tool access theo mục tiêu benchmark.
5. Chọn metric trước khi xem test.
6. Chạy test độc lập.
7. Báo kết quả trên clean, suspected-contaminated và uncertain subsets nếu có.
8. So sánh nhiều seed/model khi cần.
9. Không dùng test score mới để điều chỉnh rồi vẫn gọi đó là final test.
10. Lưu script evaluator và version.

### 18.1. So sánh clean và suspected subsets

Nếu có thể xác định các nhóm contamination:
- Báo metric trên toàn test.
- Báo metric trên subset không tìm thấy overlap.
- Báo metric trên suspected overlap.
- Báo support và khoảng bất định cho từng subset.

Nếu metric giảm rõ trên clean subset, kết quả cũ có thể đã được hỗ trợ bởi dữ liệu đã tiếp xúc. Tuy nhiên, hai subset có thể khác độ khó/phân phối; không quy toàn bộ chênh lệch cho contamination nếu chưa kiểm soát.

### 18.2. Test mới sau khi phát hiện leakage

Nếu test đã bị dùng để chọn model hoặc benchmark item bị lộ, có thể:
- Tạo hidden test mới.
- Thu thập item sau cutoff.
- Holdout theo nguồn chưa dùng.
- Dùng task generator có seed và kiểm định.
- Đánh giá trên nhiều benchmark độc lập.

Cần ghi benchmark cũ đã được dùng trong phát triển; không âm thầm thay test rồi so score như cùng một giao thức.

## 19. Những hiểu lầm thường gặp

| Hiểu lầm | Điều cần hiểu đúng |
|---|---|
| Hash không trùng nghĩa là dữ liệu sạch | Hash chỉ phát hiện exact match theo representation |
| Embedding cosine cao chứng minh contamination | Cùng chủ đề không đồng nghĩa cùng item/answer |
| Không có UNK nghĩa là tokenizer không lỗi | Coverage không nói về contamination hoặc memorization |
| Mô hình trả lời đúng là đã ghi nhớ | Có thể là kiến thức nền hoặc suy luận hợp lệ |
| Model không tái tạo được chuỗi nghĩa là không ghi nhớ | Extraction test có thể không tìm đúng prompt |
| Dedup làm sạch mọi leakage | Leakage còn đến từ nhãn, thời gian, group và prompt |
| Loại mọi nội dung giống nhau là tốt | Có thể xóa kiến thức nền hợp lệ và tạo bias |
| Benchmark công khai luôn vô dụng | Vẫn hữu ích nếu provenance, cutoff và exposure được hiểu rõ |
| Membership inference chứng minh extraction | Hai phép thử đo mục tiêu khác nhau |
| Điểm test cao chứng minh generalization | Cần kiểm tra overlap, split và distribution shift |

## 20. Bài tập tự kiểm tra

### Bài 1 — Phân biệt khái niệm

Một câu hỏi test không xuất hiện nguyên văn trong corpus huấn luyện, nhưng một bài blog trong corpus có câu hỏi paraphrase và lời giải đúng.

1. Đây có phải exact duplicate không?
2. Có thể là benchmark contamination không?
3. Cần loại evidence nào để kết luận chắc hơn?

### Bài 2 — Jaccard và containment

Tập shingles A có 20 phần tử, B có 50 phần tử và giao có 15 phần tử.

1. Tính Jaccard similarity.
2. Tính containment theo công thức trong bài.
3. Giải thích trường hợp containment cao nhưng Jaccard thấp.

### Bài 3 — Split theo tài liệu

Một corpus có 500 tài liệu, mỗi tài liệu được chia thành 30 chunks. Nhóm random split 80/20 theo chunk.

1. Vì sao có thể leakage?
2. Nếu mục tiêu là tổng quát hóa sang tài liệu mới, nên split theo đơn vị nào?
3. Cần kiểm tra lại những gì sau split?

### Bài 4 — Exact hash và normalization

Hai file có nội dung giống nhau nhưng một file dùng CRLF, file kia dùng LF; một bản có hai khoảng trắng liên tiếp.

1. Hash bytes có bằng nhau không?
2. Normalized hash có thể bằng nhau không?
3. Vì sao phải giữ cả raw text và normalized representation?

### Bài 5 — Memorization và membership inference

Một model có loss thấp trên một bản ghi. Có thể kết luận bản ghi thuộc training set và mô hình có thể trích xuất nó không?

Giải thích vì sao hai kết luận đó vượt quá bằng chứng hiện có. Nêu một phép kiểm tra bổ sung cho mỗi mục tiêu.

### Bài 6 — Decontamination false positive

Một thuật toán embedding đánh dấu hàng nghìn câu hỏi về định luật Newton là duplicate vì chúng có cosine similarity cao.

1. Vì sao có thể là false positive?
2. Cần bổ sung tiêu chí nào để xác nhận item-level contamination?
3. Vì sao không nên xóa toàn bộ các câu hỏi cùng chủ đề?

### Bài 7 — Thiết kế báo cáo

Một benchmark có 1.000 test items. Audit phát hiện 20 exact overlaps, 60 near-duplicate candidates; review 40 candidate và xác nhận 15 item có đáp án/lời giải trùng rõ. Corpus pretraining chỉ có 70% provenance.

Hãy đề xuất cách báo cáo:
- Exact overlap rate.
- Mức evidence đã xác minh.
- Giới hạn của near-duplicate audit.
- Cách xử lý benchmark trước khi công bố kết quả.

### Đáp án và hướng dẫn đối chiếu

**Bài 1.** Không phải exact duplicate vì câu chữ khác nhau. Có thể là contamination nếu paraphrase cùng item và lời giải lộ đáp án benchmark. Cần đối chiếu câu hỏi, đáp án, lời giải, nguồn/timestamp và ngữ cảnh; semantic similarity đơn lẻ chưa đủ.

**Bài 2.**

\[
J(A,B)=\frac{15}{20+50-15}
=\frac{15}{55}\approx0{,}273.
\]

\[
C(A,B)=\frac{15}{\min(20,50)}
=\frac{15}{20}=0{,}75.
\]

Containment cao hơn vì phần lớn tập nhỏ A xuất hiện trong B, dù B còn nhiều shingles khác làm union lớn.

**Bài 3.** Chunks cùng tài liệu có nội dung và ngữ cảnh liên quan; một phần vào train có thể giúp dự đoán phần test. Group split theo document ID hoặc document family. Sau split, kiểm tra exact/near duplicate, nguồn, phiên bản tài liệu, chunk overlap và phân phối nhãn.

**Bài 4.** Hash bytes thường khác nhau vì byte newline/whitespace khác. Normalized hash có thể giống nếu policy chuyển newline và gộp whitespace. Giữ raw text để audit và tái tạo; normalized representation chỉ phục vụ so sánh, không thay dữ liệu gốc.

**Bài 5.** Loss thấp có thể do mẫu phổ biến/dễ, không chứng minh membership; membership cũng không chứng minh có thể trích xuất. Membership inference cần attack/control trên member và non-member đã biết; extraction cần thử prompt có kiểm soát và xác minh nội dung tái tạo.

**Bài 6.** Các câu hỏi có cùng chủ đề/thuật ngữ nên embedding gần nhau dù hỏi đại lượng hoặc kỹ năng khác. Cần so prompt cụ thể, đáp án, rationale, cấu trúc và nguồn. Xóa toàn bộ sẽ loại dữ liệu kiến thức nền hợp lệ và làm lệch phân phối huấn luyện.

**Bài 7.** Exact overlap rate là \(20/1000=2\%\). Có 15 item được review xác nhận evidence rõ trong 40 candidate đã xem; không được coi 15 là toàn bộ contamination vì 30% corpus thiếu provenance và các candidate còn lại chưa review. Báo rõ 60 candidate, 40 reviewed, 15 confirmed, 25 not confirmed/uncertain theo rubric; không suy rộng phần trăm xác nhận sang mọi corpus. Có thể quarantine/remove confirmed items khỏi tập phát triển, tạo hidden test mới hoặc báo clean subset, khóa protocol và công khai giới hạn coverage.

## 21. Checklist trước khi công bố kết quả mô hình ngôn ngữ

- [ ] Đã phân biệt exact duplicate, near-duplicate, semantic overlap, memorization và benchmark contamination.
- [ ] Đã xác định đơn vị độc lập để split: document, source, author, time, series hoặc benchmark family.
- [ ] Đã kiểm tra duplicate trong từng split và giữa train/validation/test.
- [ ] Đã kiểm tra pretraining, continued pretraining, SFT, preference và synthetic data khi có thể.
- [ ] Đã kiểm tra prompt/context, few-shot examples, retrieval index và tool outputs.
- [ ] Exact matching có raw hash và normalized hash với policy được ghi rõ.
- [ ] Near-duplicate detection có n-gram/MinHash/SimHash hoặc phương pháp phù hợp.
- [ ] Semantic candidate được xác minh, không tự động kết luận từ embedding score.
- [ ] Đã đối chiếu câu hỏi, đáp án, rationale và nguồn benchmark.
- [ ] Đã lưu provenance, timestamp, dataset version và audit evidence.
- [ ] Decontamination có quy tắc xử lý false positive/false negative.
- [ ] Đã giữ manifest các item/group bị loại hoặc quarantine.
- [ ] Benchmark test được giữ độc lập trong model selection.
- [ ] Retrieval/tool access và prompt template được khóa theo protocol.
- [ ] Đã báo coverage của corpus và phần không thể audit.
- [ ] Đã báo metric theo clean/suspected/uncertain subset nếu phù hợp.
- [ ] Đã phân biệt membership inference với extraction/memorization.
- [ ] Có CI/seed và support để diễn giải chênh lệch metric.
- [ ] Kết quả có thể tái lập từ model, tokenizer, dataset và evaluator version.

## Kết luận

Trùng lặp dữ liệu, memorization và benchmark contamination có liên hệ nhưng là ba vấn đề khác nhau. Exact/near-duplicate mô tả quan hệ giữa các bản ghi; memorization mô tả mức độ mô hình lưu giữ chi tiết đã học; contamination mô tả việc thông tin benchmark bị tiếp xúc theo cách làm sai lệch phép đánh giá. Một phép hash không trùng không chứng minh mô hình chưa từng thấy nội dung, và một câu trả lời đúng không tự động chứng minh ghi nhớ.

Đánh giá đáng tin cậy cần kiểm tra nhiều tầng: raw/normalized hash, n-gram, containment, MinHash/LSH, semantic candidate và review theo item. Decontamination phải có mục tiêu rõ, giữ provenance và kiểm soát false positives. Benchmark nên split theo nguồn/thời gian/đơn vị độc lập, giữ hidden test và khóa quá trình model selection. Khi báo cáo cả mức evidence, coverage, phương pháp, giới hạn và metric trên tập sạch, kết luận về khả năng tổng quát hóa của mô hình ngôn ngữ mới có cơ sở.
