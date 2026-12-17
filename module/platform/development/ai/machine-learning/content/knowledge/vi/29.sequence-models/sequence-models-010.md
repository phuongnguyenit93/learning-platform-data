# Đánh giá mô hình chuỗi theo token, đoạn và toàn bộ chuỗi

## 1. Vì sao cần đánh giá ở nhiều mức?

Một hệ thống trích xuất thông tin nhận câu: “Nguyễn An làm việc tại Đà Nẵng từ năm 2022”. Mô hình gán nhãn từng token để nhận diện tên người, địa điểm và thời gian. Nếu mô hình nhận đúng gần hết token nhưng bỏ sót ranh giới của cụm “Đà Nẵng”, kết quả nghiệp vụ có thể sai dù token accuracy vẫn cao.

Một hệ thống dịch máy lại có mục tiêu khác: tạo ra một chuỗi đích hoàn chỉnh. Đánh giá từng token có thể cho biết tỷ lệ token đúng theo một cách căn chỉnh, nhưng chưa phản ánh đầy đủ chất lượng câu dịch, trật tự từ hoặc ý nghĩa toàn câu.

Vì vậy, **đánh giá mô hình chuỗi** cần xem xét nhiều đơn vị:

- **Token-level:** từng token hoặc từng vị trí trong chuỗi được dự đoán đúng đến đâu?
- **Segment/span-level:** mô hình xác định đúng các đoạn liên tục, ranh giới và loại nhãn đến đâu?
- **Sequence-level:** toàn bộ chuỗi, câu, tài liệu hoặc đầu ra sinh ra có đúng yêu cầu không?

Ba mức này bổ sung cho nhau. Token accuracy cao không bảo đảm span đúng; span F1 cao không bảo đảm toàn bộ chuỗi hoàn toàn chính xác; một câu sinh có thể đúng ý nhưng khác từng từ so với reference.

Trong module **AI_MACHINE_LEARNING**, người học chuyển bài toán thực tế thành bài toán tìm kiếm, suy luận hoặc học máy, chuẩn bị dữ liệu, xây dựng đặc trưng, huấn luyện và so sánh mô hình, phân tích sai số và khả năng khái quát hóa. Bài học này tập trung vào việc chọn đúng đơn vị đánh giá cho các mô hình xử lý chuỗi, thiết kế tập test không rò rỉ và diễn giải metric theo mục tiêu ứng dụng.

Sau bài học, người học có thể:

1. Phân biệt bài toán sequence labeling, sequence classification và sequence generation.
2. Tính và diễn giải token accuracy, precision, recall và F1.
3. Đánh giá đoạn/span theo ranh giới và loại nhãn.
4. Tính exact sequence match và hiểu vì sao metric này nghiêm ngặt.
5. Chọn BLEU, ROUGE, chrF hoặc perplexity đúng với bài toán sinh chuỗi.
6. Xử lý padding, ignored labels, subword alignment và chuỗi có độ dài khác nhau.
7. Chọn macro/micro averaging, xử lý mất cân bằng nhãn và báo cáo theo lớp.
8. Chia dữ liệu theo tài liệu, người dùng hoặc thời gian để tránh leakage.
9. Phân tích lỗi ở token, span và toàn chuỗi, đồng thời so sánh mô hình một cách đáng tin cậy.

## 2. Xác định loại bài toán chuỗi trước khi chọn metric

### 2.1. Sequence labeling

Mỗi vị trí trong chuỗi nhận một nhãn. Ví dụ:

- Named Entity Recognition (NER): gán nhãn B-PER, I-PER, B-LOC, O.
- Part-of-Speech tagging: gán nhãn danh từ, động từ, tính từ.
- Token classification: phân loại từng token trong văn bản.
- Phát hiện từ khóa hoặc gán nhãn từng khung thời gian trong tín hiệu.
- Segmentation: xác định ranh giới các đoạn trong chuỗi.

Đầu ra có cùng số vị trí với đầu vào sau khi xác định quy tắc tokenization/alignment. Token metrics và span metrics thường cùng cần thiết.

### 2.2. Sequence classification

Mỗi chuỗi nhận một nhãn hoặc một tập nhãn. Ví dụ:

- Phân loại toàn bộ email là spam/không spam.
- Phân loại một chuỗi cảm biến là bình thường/bất thường.
- Phân loại đánh giá sản phẩm thành tích cực, trung tính hoặc tiêu cực.
- Phân loại một phiên hoạt động thành một trong các loại hành vi.

Đơn vị dự đoán là cả chuỗi. Dùng accuracy, precision, recall, F1, ROC-AUC hoặc PR-AUC tùy loại nhãn và mức mất cân bằng. Không dùng token accuracy nếu mỗi mẫu chỉ có một nhãn chuỗi.

### 2.3. Sequence generation

Mô hình sinh một chuỗi đầu ra từ chuỗi đầu vào hoặc từ ngữ cảnh:

- Dịch máy.
- Tóm tắt văn bản.
- Sinh câu trả lời.
- Sinh mã hoặc cấu trúc dữ liệu.
- Dự báo nhiều bước của chuỗi thời gian.

Đầu ra có thể khác độ dài reference. Cần đánh giá chất lượng toàn chuỗi bằng metric phù hợp, kiểm tra định dạng/điều kiện nghiệp vụ và có thể kết hợp đánh giá con người. Exact match thường quá nghiêm ngặt với ngôn ngữ tự nhiên, nhưng lại hữu ích với đầu ra có cấu trúc hoặc câu trả lời cần khớp chính xác.

### 2.4. Bản đồ chọn đơn vị đánh giá

| Loại bài toán | Đơn vị dự đoán | Metric thường dùng |
| --- | --- | --- |
| NER, POS, token classification | Token và span | Token precision/recall/F1, entity/span F1 |
| Phân đoạn chuỗi | Đoạn và ranh giới | Boundary precision/recall/F1, segment IoU, Pk/WindowDiff theo ứng dụng |
| Sequence classification | Toàn chuỗi | Accuracy, macro/micro F1, confusion matrix |
| Dịch máy | Toàn chuỗi/corpus | BLEU, chrF, COMET hoặc đánh giá con người |
| Tóm tắt | Toàn chuỗi/corpus | ROUGE, BERTScore hoặc đánh giá con người |
| Language modeling | Token trong chuỗi và corpus | Cross-entropy, perplexity |
| Sinh JSON/mã có cấu trúc | Toàn đầu ra | Exact match, parse/schema validity, unit tests và semantic checks |

Không chọn metric chỉ vì thư viện có sẵn. Hãy xác định lỗi nào gây hậu quả lớn trong ứng dụng rồi chọn cách đo tương ứng.

## 3. Chuẩn hóa dữ liệu đánh giá

### 3.1. Chuỗi đầu vào, nhãn và dự đoán

Với N chuỗi, biểu diễn:

- y⁽ⁱ⁾: chuỗi nhãn thật của mẫu i.
- ŷ⁽ⁱ⁾: chuỗi nhãn dự đoán.
- Tᵢ: số token hợp lệ của chuỗi i.

Với sequence labeling, trước khi tính metric cần bảo đảm y và ŷ được căn chỉnh theo cùng đơn vị token. Nếu một bên ở cấp từ, bên kia ở cấp subword, kết quả so sánh sẽ sai.

### 3.2. Tokenization là một phần của định nghĩa metric

Cùng một câu có thể được tách thành:
- Từ theo khoảng trắng.
- Token theo bộ tokenizer của mô hình.
- Subword theo WordPiece/BPE/SentencePiece.
- Ký tự hoặc byte.

Token accuracy chỉ có ý nghĩa khi quy tắc tokenization được cố định và dùng giống nhau cho nhãn thật lẫn dự đoán. Khi đánh giá NER ở cấp từ, thường cần khôi phục dự đoán từ subword về word-level trước khi tính span.

### 3.3. Padding và attention mask

Batch thường có các chuỗi độ dài khác nhau. Để tạo tensor đồng kích thước, các chuỗi ngắn được thêm PAD.

PAD không phải token nội dung và không được tính là dự đoán đúng. Nếu tính PAD vào accuracy, mô hình có thể đạt điểm cao giả tạo khi batch có nhiều padding.

Cần dùng:
- Attention mask để mô hình biết vị trí nội dung.
- Label mask hoặc ignore_index để metric bỏ qua vị trí không hợp lệ.
- Độ dài thật để cắt phần padding khi chuyển tensor về chuỗi.

### 3.4. Ignored labels

Một số vị trí không có nhãn hoặc không dùng để đánh giá có thể được đánh dấu -100 hoặc một sentinel riêng. Khi tính metric, bỏ các vị trí đó khỏi cả y_true và y_pred.

Không được chỉ bỏ nhãn thật mà vẫn giữ dự đoán tương ứng, vì sẽ làm lệch vị trí. Cần áp dụng cùng một mask cho hai phía.

### 3.5. Căn chỉnh word-level với subword-level

Tokenizer hiện đại có thể tách một từ thành nhiều subword. Ví dụ một từ hiếm có thể thành ba mảnh. Nếu nhãn gốc ở cấp từ nhưng mô hình dự đoán ở cấp subword, cần chọn quy tắc căn chỉnh trước khi huấn luyện và đánh giá.

Hai cách thường gặp:

- **First-subword labeling:** gán nhãn từ cho subword đầu tiên, các subword tiếp theo nhận ignored label như -100. Khi đánh giá ở cấp từ, lấy dự đoán tại subword đầu tiên.
- **Propagate labels:** gán nhãn cho mọi subword. Với BIO, subword đầu giữ B-TYPE nếu từ bắt đầu entity; subword tiếp theo thường nhận I-TYPE để duy trì span hợp lệ.

Không trộn hai quy tắc trong cùng một phép đánh giá. Nếu dùng first-subword labeling nhưng tính metric trên tất cả subword, từ bị tách thành nhiều mảnh sẽ có trọng số lớn hơn từ không bị tách. Với NER, nên khôi phục dự đoán về word-level rồi đánh giá span theo quy tắc BIO đã công bố.

## 4. Token-level metrics

### 4.1. Token accuracy

Token accuracy là tỷ lệ vị trí có nhãn dự đoán trùng với nhãn thật:

**TokenAccuracy = số token dự đoán đúng / tổng số token hợp lệ**.

Với N chuỗi:

**TokenAccuracy = [Σᵢ Σₜ I(y⁽ⁱ⁾ₜ = ŷ⁽ⁱ⁾ₜ)] / [Σᵢ Tᵢ]**.

Ví dụ có 100 token hợp lệ và mô hình dự đoán đúng 92 token:

**TokenAccuracy = 92/100 = 0,92**.

Accuracy dễ hiểu nhưng có thể gây hiểu lầm khi một nhãn chiếm đa số.

### 4.2. Vì sao accuracy có thể cao nhưng mô hình kém?

Trong NER, nhãn O thường chiếm phần lớn token. Giả sử 95% token là O. Một mô hình luôn dự đoán O có accuracy 95%, nhưng không nhận diện được bất kỳ thực thể nào.

Vì vậy, cần xem thêm precision, recall và F1 theo từng nhãn hoặc theo span thực thể. Accuracy chỉ nên là một phần của báo cáo.

### 4.3. Precision, recall và F1 cho token

Với một nhãn dương hoặc một lớp cụ thể:

**Precision = TP/(TP+FP)**

**Recall = TP/(TP+FN)**

**F1 = 2 × Precision × Recall/(Precision+Recall)**.

Trong token classification đa lớp, có thể tính one-vs-rest cho từng nhãn rồi tổng hợp macro, micro hoặc weighted.

- TP: token được dự đoán là lớp đang xét và nhãn thật cũng là lớp đó.
- FP: token bị dự đoán vào lớp đó nhưng nhãn thật khác.
- FN: token thuộc lớp đó nhưng bị dự đoán thành lớp khác.

### 4.4. Micro, macro và weighted F1

**Micro F1** cộng TP, FP, FN của các lớp trước rồi tính F1. Với phân loại đơn nhãn đa lớp trên cùng tập token, micro F1 bằng accuracy.

**Macro F1** tính F1 riêng từng lớp rồi lấy trung bình không trọng số. Mỗi lớp có ảnh hưởng ngang nhau, kể cả lớp hiếm.

**Weighted F1** lấy trung bình F1 theo support của từng lớp. Lớp có nhiều token có trọng số lớn hơn.

Ví dụ:
- O có 9.000 token.
- B-PER có 500 token.
- I-PER có 500 token.

Weighted F1 có thể bị lớp O chi phối. Macro F1 làm lộ chất lượng trên lớp hiếm hơn, nhưng có thể dao động mạnh nếu lớp có rất ít mẫu. Nên báo thêm support từng lớp.

### 4.5. Confusion matrix theo token

Confusion matrix giúp biết nhãn nào thường bị nhầm với nhãn nào. Với BIO tagging, cần xem các nhầm lẫn như:
- B-PER bị dự đoán thành B-ORG.
- I-LOC bị dự đoán thành O.
- B-LOC bị dự đoán thành I-LOC.
- Nhãn thực thể bị lệch ranh giới.

Một mô hình có thể nhận diện đúng loại thực thể nhưng sai vị trí bắt đầu/kết thúc. Confusion matrix token giúp định vị lỗi nhãn, còn span metrics sẽ đo lỗi ranh giới trực tiếp.

## 5. Đánh giá span/segment

### 5.1. Span là gì?

Span là một đoạn liên tục trong chuỗi, thường được biểu diễn bằng:

**span = (start, end, type)**

Trong đó:
- start: vị trí bắt đầu, thường tính inclusive.
- end: vị trí kết thúc, thường tính exclusive.
- type: loại đoạn, ví dụ PER, LOC, ORG.

Ví dụ câu có token:

[Nguyễn, An, sống, tại, Đà, Nẵng]

Các span:
- (0, 2, PER) tương ứng “Nguyễn An”.
- (4, 6, LOC) tương ứng “Đà Nẵng”.

Đoạn được xem là đúng theo strict match khi start, end và type đều trùng với nhãn thật.

### 5.2. Exact span precision, recall và F1

Gọi G là tập span thật và P là tập span dự đoán:

- TP: span dự đoán trùng chính xác một span thật.
- FP: span dự đoán không khớp span thật nào.
- FN: span thật không được dự đoán đúng.

**SpanPrecision = TP/(TP+FP)**

**SpanRecall = TP/(TP+FN)**

**SpanF1 = 2 × SpanPrecision × SpanRecall/(SpanPrecision+SpanRecall)**.

Với strict entity-level evaluation, một span phải đúng cả ranh giới lẫn loại nhãn mới được tính TP.

### 5.3. Ví dụ token accuracy cao nhưng span F1 thấp hơn

Câu có 8 token. Nhãn thật:

[ B-PER, I-PER, O, O, B-LOC, I-LOC, O, O ]

Dự đoán:

[ B-PER, I-PER, O, B-ORG, B-LOC, I-LOC, O, O ]

Chỉ token thứ tư bị sai:
- Token accuracy = 7/8 = 87,5%.
- Span thật: PER ở [0,2), LOC ở [4,6).
- Span dự đoán: PER ở [0,2), ORG ở [3,4), LOC ở [4,6).

Theo strict match:
- TP=2.
- FP=1 (span ORG dư).
- FN=0.

Do đó:
- Span precision = 2/3 ≈ 0,667.
- Span recall = 2/2 = 1.
- Span F1 = 0,8.

Ví dụ cho thấy token accuracy và span F1 đo hai khía cạnh khác nhau. Một token sai có thể tạo ra cả một span giả.

### 5.4. Strict match và partial match

**Strict match:** start, end và type phải khớp hoàn toàn.

**Partial/overlap match:** span dự đoán được xem là khớp nếu giao với span thật đủ lớn hoặc có cùng phần nội dung theo một quy tắc đã định.

Một độ đo overlap:

**IoU = |P ∩ G| / |P ∪ G|**.

Có thể xem span là match nếu IoU ≥ τ, chẳng hạn τ=0,5. Khi dùng overlap, cần ghép span dự đoán với span thật theo quy tắc one-to-one; không để một span dự đoán nhận công cho nhiều span thật.

Strict match phù hợp với NER, trích xuất trường hoặc tác vụ cần ranh giới chính xác. Partial match hữu ích khi đánh giá phân đoạn có ranh giới không hoàn toàn rõ, nhưng phải công bố ngưỡng và quy tắc matching.

### 5.5. Đo ranh giới đoạn

Với bài toán segmentation, đôi khi loại đoạn không quan trọng bằng vị trí ranh giới. Có thể xem ranh giới thật và dự đoán như tập vị trí:

- Boundary precision: tỷ lệ ranh giới dự đoán khớp ranh giới thật.
- Boundary recall: tỷ lệ ranh giới thật được tìm thấy.
- Boundary F1: harmonic mean của hai metric.

Nếu cho phép sai số ±δ token, ranh giới dự đoán có thể khớp ranh giới thật gần nhất trong phạm vi δ. Phải ghép one-to-one để tránh đếm nhiều lần một ranh giới thật.

Với topic segmentation hoặc phân đoạn chuỗi dài, có thể dùng Pk và WindowDiff. Các metric này so sánh việc hai vị trí có thuộc cùng một segment hay không trong các cửa sổ; cần chọn kích thước cửa sổ phù hợp với độ dài segment tham chiếu.

### 5.6. Segment IoU cho phân đoạn theo thời gian

Với video, tín hiệu hoặc chuỗi thời gian, mỗi segment có thể là khoảng [start,end). IoU đo phần giao chia phần hợp giữa đoạn dự đoán và đoạn thật.

Có thể:
- Đánh giá từng lớp segment.
- Ghép dự đoán và ground truth theo IoU threshold.
- Tính precision/recall/F1 trên các segment đã ghép.
- Báo thêm sai số thời điểm bắt đầu/kết thúc.

Nếu chỉ đo IoU trung bình, một mô hình có thể bỏ sót nhiều segment ngắn nhưng vẫn có điểm tốt trên các segment dài. Nên phân tích theo độ dài và loại segment.

## 6. Sequence-level exact match

### 6.1. Định nghĩa

Một chuỗi được xem là đúng hoàn toàn nếu mọi vị trí hợp lệ đều đúng:

**ExactMatch(u) = I(y⁽ᵘ⁾ = ŷ⁽ᵘ⁾)**.

Sequence exact match là trung bình indicator trên tập chuỗi:

**SequenceExactMatch = số chuỗi khớp hoàn toàn / tổng số chuỗi hợp lệ**.

Đối với sequence labeling, một chuỗi chỉ được tính đúng nếu mọi token label khớp. Đối với sequence classification, dự đoán nhãn toàn chuỗi phải trùng. Với generation, exact match yêu cầu chuỗi đầu ra khớp reference sau bước normalization đã công bố.

### 6.2. Vì sao exact match nghiêm ngặt?

Nếu một câu có 30 token và mô hình dự đoán đúng 29 token, token accuracy của câu là 96,7% nhưng sequence exact match vẫn bằng 0.

Khi chuỗi dài, xác suất mọi vị trí cùng đúng thường giảm. Vì vậy exact match thường thấp hơn token accuracy và cần được diễn giải theo độ dài chuỗi.

### 6.3. Khi nào dùng?

Exact sequence match phù hợp khi:
- Đầu ra cần chính xác toàn bộ, ví dụ mã định danh hoặc chuỗi cú pháp.
- Mỗi token sai có thể làm cả kết quả không sử dụng được.
- Đánh giá sequence labeling theo tiêu chí toàn câu/tài liệu.
- Đầu ra JSON hoặc cấu trúc có thể canonicalize rồi so sánh chính xác.

Không nên dùng exact match làm metric duy nhất cho dịch máy hoặc tóm tắt tự do, vì nhiều cách diễn đạt khác nhau vẫn đúng nghĩa.

### 6.4. Sequence classification

Nếu mỗi chuỗi có một nhãn, dùng:
- Accuracy khi các lớp cân bằng và chi phí lỗi tương đương.
- Macro F1 khi lớp hiếm quan trọng.
- Weighted F1 khi muốn phản ánh phân phối mẫu.
- ROC-AUC hoặc PR-AUC cho mô hình có score và bài toán nhị phân/multilabel phù hợp.
- Exact match cho multilabel sequence classification khi cần toàn bộ tập nhãn chính xác.

## 7. Đánh giá sequence generation

### 7.1. Vì sao cần metric khác?

Trong sinh ngôn ngữ, một ý có thể được diễn đạt bằng nhiều câu hợp lệ. So khớp token tuyệt đối sẽ phạt những câu đúng ý nhưng khác cách dùng từ.

Do đó, các metric generation thường so sánh n-gram, chuỗi con, ký tự hoặc ngữ nghĩa giữa hypothesis và một hay nhiều reference.

### 7.2. BLEU

BLEU thường dùng trong dịch máy. Metric dựa trên modified n-gram precision và brevity penalty:

**BLEU = BP × exp(Σₙ wₙ log pₙ)**.

Trong đó:
- pₙ là modified precision của n-gram bậc n.
- wₙ là trọng số, thường bằng nhau cho các bậc được xét.
- BP là brevity penalty để phạt hypothesis ngắn hơn reference quá nhiều.

BLEU thường được báo theo thang 0–1 hoặc 0–100 tùy công cụ. Cần ghi rõ corpus-level hay sentence-level, tokenizer và cấu hình. BLEU không trực tiếp đo sự tương đương ngữ nghĩa; paraphrase có thể bị điểm thấp.

### 7.3. ROUGE

ROUGE thường được dùng trong tóm tắt. Một số biến thể:
- ROUGE-1: overlap unigram.
- ROUGE-2: overlap bigram.
- ROUGE-L: dựa trên Longest Common Subsequence (LCS).

ROUGE-L xét chuỗi con chung theo thứ tự nhưng không yêu cầu liên tiếp. ROUGE có thể đánh giá mức bao phủ nội dung reference, nhưng không bảo đảm câu sinh đúng sự thật hoặc không có thông tin thừa.

### 7.4. chrF

chrF tính độ chính xác và độ bao phủ n-gram ký tự, thường hữu ích với ngôn ngữ có hình thái phong phú hoặc khác biệt tokenization. Nó có thể ít phụ thuộc vào ranh giới từ so với metric n-gram từ.

### 7.5. Semantic metrics và đánh giá con người

Embedding-based metrics như BERTScore so sánh biểu diễn ngữ nghĩa của token/câu. Các metric này có thể nhận ra paraphrase tốt hơn overlap từ, nhưng phụ thuộc encoder, ngôn ngữ, domain và calibration.

Đánh giá con người vẫn cần thiết khi:
- Tính đúng đắn sự kiện quan trọng.
- Tóm tắt có thể bỏ sót thông tin trọng yếu.
- Câu trả lời có thể trôi chảy nhưng sai.
- Đầu ra có nhiều cách diễn đạt hợp lệ.

Có thể dùng rubric đánh giá factuality, relevance, completeness, fluency và safety theo mục tiêu ứng dụng. Cần hướng dẫn người đánh giá, kiểm tra độ đồng thuận và lấy mẫu đủ đại diện.

### 7.6. Exact match và normalization

Với đầu ra có cấu trúc, exact match có thể phù hợp sau normalization hợp lệ:
- Chuẩn hóa khoảng trắng.
- Chuẩn hóa thứ tự key trong JSON nếu thứ tự không mang ý nghĩa.
- Chuẩn hóa chữ hoa/thường nếu tác vụ không phân biệt.
- Chuẩn hóa định dạng ngày theo schema.

Không loại bỏ khác biệt có ý nghĩa. Ví dụ không được bỏ dấu phủ định hoặc xóa dấu câu nếu chúng làm thay đổi nội dung.

## 8. Cross-entropy và perplexity cho language model

### 8.1. Token cross-entropy

Với chuỗi token mục tiêu x₁,…,xT, mô hình ước lượng xác suất token tiếp theo:

**P(xₜ | x₁,…,xₜ₋₁)**.

Negative log-likelihood trung bình:

**L = −(1/T) Σₜ log P(xₜ | x₁,…,xₜ₋₁)**.

Khi dùng log tự nhiên, loss được tính theo nat/token. Nếu dùng log cơ số 2, đơn vị là bit/token.

### 8.2. Perplexity

Perplexity:

**PPL = exp(L)**

khi L dùng natural logarithm.

Perplexity càng thấp thường cho thấy mô hình gán xác suất cao hơn cho chuỗi test theo phân phối đánh giá. Nhưng chỉ so sánh perplexity khi:
- Cùng tokenizer/tokenization.
- Cùng cách tính token và mask.
- Cùng tập test.
- Cùng quy ước xử lý BOS/EOS và context.
- Cùng đơn vị và cách chuẩn hóa.

Perplexity không trực tiếp đo chất lượng câu trả lời, độ đúng sự kiện hoặc mức hữu ích với người dùng. Một mô hình có perplexity thấp hơn chưa chắc tạo đầu ra tốt hơn theo mục tiêu downstream.

### 8.3. Teacher forcing và generation

Khi đánh giá language model bằng teacher forcing, mỗi bước dự đoán được cung cấp các token trước đó từ chuỗi thật. Khi sinh tự hồi quy, mô hình phải dùng chính token đã sinh ở các bước trước.

Hai quy trình khác nhau. Perplexity teacher-forced đánh giá chất lượng xác suất trên reference; nó không hoàn toàn phản ánh lỗi tích lũy khi decoding.

### 8.4. Mask padding và token đặc biệt

Khi tính loss/perplexity:
- Không tính PAD.
- Quy định rõ có tính BOS/EOS hay không.
- Dùng attention mask và label mask nhất quán.
- Tổng số token hợp lệ phải là mẫu số.
- Không cộng loss trên token bị ignore.

Nếu tính cả PAD, perplexity có thể bị thấp giả tạo vì PAD dễ dự đoán hoặc xuất hiện nhiều trong batch.

## 9. Đánh giá theo loại tác vụ: chọn metric đúng

| Tác vụ | Metric chính | Metric bổ sung |
| --- | --- | --- |
| NER/sequence labeling | Strict span F1 | Token accuracy, per-class F1, sequence exact match |
| POS tagging | Token accuracy, macro F1 | Confusion matrix, per-tag support |
| Topic segmentation | Boundary F1, Pk, WindowDiff | Segment IoU, boundary offset |
| Sequence classification | Macro F1 hoặc accuracy | Per-class recall, PR-AUC, confusion matrix |
| Dịch máy | BLEU, chrF | COMET/human evaluation, length ratio |
| Tóm tắt | ROUGE, semantic metric | Factuality, completeness, human review |
| Language modeling | Cross-entropy, perplexity | Downstream task quality |
| Structured generation | Exact match/schema validity | Semantic checks, execution/unit tests |

Metric chính cần được đăng ký trước khi so sánh mô hình. Metric bổ sung giúp phát hiện trade-off và lỗi theo từng nhóm.

## 10. Macro, micro và weighted averaging

### 10.1. Macro averaging

Tính metric riêng cho từng lớp rồi lấy trung bình không trọng số:

**MacroF1 = (1/C) Σ꜀ F1꜀**.

Mỗi lớp có ảnh hưởng như nhau. Phù hợp khi lớp hiếm cũng quan trọng, nhưng điểm có thể dao động nếu một lớp có rất ít mẫu.

### 10.2. Micro averaging

Cộng TP, FP, FN của tất cả lớp rồi tính metric. Micro phản ánh tổng thể token/sample và thường bị lớp đông chi phối.

Trong phân loại đơn nhãn đa lớp, micro F1 bằng accuracy trên cùng tập phần tử hợp lệ.

### 10.3. Weighted averaging

Tính trung bình theo số lượng mẫu thật của từng lớp. Cách này phản ánh phân phối lớp nhưng có thể che giấu hiệu năng kém ở lớp hiếm.

### 10.4. Báo cáo theo lớp

Với sequence labeling, nên báo:
- Support token theo nhãn.
- Precision/recall/F1 theo nhãn.
- Strict span F1 theo loại entity.
- Số span thật và dự đoán.
- Lỗi B/I/O phổ biến.

Không chỉ báo một con số F1 tổng hợp nếu tác vụ có nhiều loại entity với tầm quan trọng khác nhau.

## 11. Độ dài chuỗi và cách tổng hợp

### 11.1. Token-weighted và sequence-weighted

Nếu cộng tất cả token của mọi chuỗi rồi tính accuracy, chuỗi dài đóng góp nhiều hơn chuỗi ngắn. Đây là token-weighted metric.

Nếu tính accuracy riêng từng chuỗi rồi lấy trung bình, mỗi chuỗi có trọng số ngang nhau. Đây là sequence-macro view.

Hai cách trả lời câu hỏi khác nhau:
- Token-weighted: tỷ lệ token đúng trên toàn bộ token.
- Sequence-weighted: trung bình tỷ lệ đúng của từng chuỗi.
- Exact sequence match: tỷ lệ chuỗi đúng hoàn toàn.

Nên ghi rõ cách tổng hợp khi độ dài chuỗi chênh lệch lớn.

### 11.2. Phân tích theo bucket độ dài

Chia chuỗi thành các nhóm độ dài, ví dụ:
- Ngắn: 1–20 token.
- Trung bình: 21–100 token.
- Dài: trên 100 token.

Các ngưỡng chỉ là ví dụ. So sánh token F1, span F1 và exact match theo bucket để xem mô hình có suy giảm trên chuỗi dài hay không.

### 11.3. Truncation và context window

Nếu mô hình chỉ nhận tối đa L token, chuỗi dài có thể bị cắt hoặc chia thành chunk. Cần đánh giá:
- Bao nhiêu chuỗi bị truncation?
- Span nằm qua ranh giới chunk có được khôi phục không?
- Có overlap giữa chunk không?
- Context bị mất ảnh hưởng metric nào?
- Kết quả cuối được ghép theo quy tắc nào?

Không đánh giá trên dữ liệu đã bị cắt theo cách khác với production.

## 12. Chia tập dữ liệu và tránh leakage

### 12.1. Chia theo tài liệu hoặc thực thể

Nếu nhiều câu được tách từ cùng một tài liệu, chia ngẫu nhiên theo câu có thể đưa các đoạn gần nhau vào cả train và test. Mô hình có thể ghi nhớ phong cách, tên riêng hoặc template.

Có thể chia theo:
- Document ID.
- User/account ID.
- Conversation/thread ID.
- Device/session ID.
- Source hoặc thời gian thu thập.

Đơn vị split phải phản ánh mức độc lập thực tế cần kiểm tra.

### 12.2. Chia theo thời gian

Với chuỗi thời gian, log hội thoại hoặc dữ liệu thay đổi theo thời gian:
- Train dùng giai đoạn trước.
- Validation dùng giai đoạn sau train.
- Test dùng giai đoạn tương lai hơn.

Không shuffle ngẫu nhiên nếu mục tiêu là dự đoán tương lai và có phụ thuộc thời gian.

### 12.3. Không để thông tin từ tương lai đi vào feature

Ví dụ:
- Dùng nhãn hậu kiểm được tạo sau sự kiện để tạo feature tại thời điểm dự đoán.
- Dùng toàn bộ văn bản tài liệu để tạo context khi mô hình chỉ được phép nhìn phần trước.
- Tạo vocabulary, normalization statistics hoặc feature selection từ cả test.
- Chia các chunk chồng lấn của cùng một chuỗi sang train và test.

Cần mô phỏng đúng thông tin mô hình có thể quan sát ở thời điểm inference.

### 12.4. Fit preprocessing trong train fold

Tokenizer đã pretrained có thể được cố định từ trước, nhưng mọi bước học từ tập dữ liệu cụ thể như scaler, imputer, vocabulary tùy chỉnh, feature selection hoặc threshold cần fit trong train fold tương ứng.

Khi fine-tune neural sequence model, không dùng test để chọn epoch, threshold, decoding parameters hoặc checkpoint.

## 13. Python: token metrics với padding và ignored labels

Ví dụ dưới đây dùng scikit-learn để tính token accuracy và F1. Nhãn -100 và PAD được loại bằng cùng một mask trước khi flatten.

~~~python
import numpy as np

from sklearn.metrics import (
    accuracy_score,
    classification_report,
    confusion_matrix,
    f1_score,
)

PAD_LABEL = "<PAD>"
IGNORE_LABEL = -100

y_true = [
    ["B-PER", "I-PER", "O", "B-LOC", "I-LOC"],
    ["O", "O", "B-ORG", "I-ORG", PAD_LABEL],
]

y_pred = [
    ["B-PER", "I-PER", "O", "B-LOC", "O"],
    ["O", "B-PER", "B-ORG", "I-ORG", PAD_LABEL],
]

true_flat = []
pred_flat = []

for true_seq, pred_seq in zip(y_true, y_pred):
    if len(true_seq) != len(pred_seq):
        raise ValueError("Token alignment mismatch")

    for true_label, pred_label in zip(true_seq, pred_seq):
        if true_label == PAD_LABEL or true_label == IGNORE_LABEL:
            continue

        true_flat.append(true_label)
        pred_flat.append(pred_label)

print("Token accuracy:", accuracy_score(true_flat, pred_flat))
print(
    "Macro F1:",
    f1_score(
        true_flat,
        pred_flat,
        average="macro",
        zero_division=0,
    ),
)
print(
    classification_report(
        true_flat,
        pred_flat,
        zero_division=0,
    )
)
print(confusion_matrix(
    true_flat,
    pred_flat,
    labels=["O", "B-PER", "I-PER", "B-LOC", "I-LOC", "B-ORG", "I-ORG"],
))
~~~

### 13.1. Lưu ý

- Ví dụ dùng PAD_LABEL riêng để minh họa; dữ liệu thực có thể dùng token ID và attention mask.
- Nếu nhãn thật là -100, vị trí đó bị bỏ qua.
- Không được bỏ một vị trí trong y_true mà giữ vị trí tương ứng trong y_pred.
- Tokenization và alignment phải được kiểm tra trước khi tính metric.
- Với NER, token F1 chỉ là một phần; cần strict entity/span F1.

## 14. Python: span-level evaluation cho BIO2

Thư viện seqeval hỗ trợ đánh giá sequence labeling theo entity/span, với nhãn BIO phổ biến. Ví dụ:

~~~python
from seqeval.metrics import (
    classification_report,
    f1_score,
    precision_score,
    recall_score,
)
from seqeval.scheme import IOB2

y_true = [
    ["B-PER", "I-PER", "O", "O", "B-LOC", "I-LOC"],
    ["O", "B-ORG", "I-ORG", "O"],
]

y_pred = [
    ["B-PER", "I-PER", "O", "B-ORG", "B-LOC", "I-LOC"],
    ["O", "B-ORG", "I-ORG", "O"],
]

strict_args = {
    "mode": "strict",
    "scheme": IOB2,
}

print("Entity precision:", precision_score(y_true, y_pred, **strict_args))
print("Entity recall:", recall_score(y_true, y_pred, **strict_args))
print("Entity F1:", f1_score(y_true, y_pred, **strict_args))
print(classification_report(y_true, y_pred, **strict_args))
~~~

### 14.1. Kiểm tra quy ước

- seqeval nhận danh sách chuỗi nhãn, mỗi chuỗi là một danh sách token.
- Không flatten các câu trước khi gọi metric span vì ranh giới câu xác định ranh giới sequence.
- Ví dụ đặt rõ chế độ strict với scheme IOB2 để yêu cầu entity khớp chính xác theo quy tắc BIO2.
- Kiểm tra phiên bản thư viện và scheme tương ứng nếu dữ liệu dùng BIOES/BILOU.
- Nếu task dùng BIOES/BILOU hoặc nhãn segmentation khác, phải dùng parser/metric tương thích.
- Báo rõ scheme và chế độ đánh giá trong báo cáo.

## 15. Python: exact sequence match

~~~python
import numpy as np

y_true = [
    ["B-PER", "I-PER", "O"],
    ["O", "B-LOC", "I-LOC"],
    ["B-ORG", "I-ORG", "O"],
]

y_pred = [
    ["B-PER", "I-PER", "O"],
    ["O", "B-LOC", "O"],
    ["B-ORG", "I-ORG", "O"],
]

if len(y_true) != len(y_pred):
    raise ValueError("Sequence count mismatch")

if any(len(a) != len(b) for a, b in zip(y_true, y_pred)):
    raise ValueError("Token alignment mismatch")

exact_per_sequence = [
    true_seq == pred_seq
    for true_seq, pred_seq in zip(y_true, y_pred)
]

sequence_exact_match = np.mean(exact_per_sequence)

print("Exact match per sequence:", exact_per_sequence)
print("Sequence exact match:", sequence_exact_match)
~~~

Trong ví dụ, chuỗi thứ nhất và thứ ba đúng hoàn toàn; chuỗi thứ hai có một token sai. Sequence exact match = 2/3, dù phần lớn token đều đúng.

Nếu chuỗi có PAD hoặc ignored positions, cần loại các vị trí đó bằng mask trước khi so sánh từng chuỗi.

## 16. Python: boundary F1 cho segmentation

Ví dụ dưới đây đánh giá ranh giới giữa các segment. Boundary được biểu diễn là vị trí bắt đầu của segment mới, không tính vị trí 0.

~~~python
def boundaries_from_segment_ids(segment_ids):
    return {
        index
        for index in range(1, len(segment_ids))
        if segment_ids[index] != segment_ids[index - 1]
    }


def boundary_f1(true_segments, predicted_segments, tolerance=0):
    true_boundaries = boundaries_from_segment_ids(true_segments)
    pred_boundaries = boundaries_from_segment_ids(predicted_segments)

    unmatched_true = set(true_boundaries)
    matched = 0

    # Ghép từng predicted boundary với true boundary gần nhất chưa dùng.
    for predicted in sorted(pred_boundaries):
        candidates = [
            boundary
            for boundary in unmatched_true
            if abs(boundary - predicted) <= tolerance
        ]

        if candidates:
            nearest = min(
                candidates,
                key=lambda boundary: abs(boundary - predicted),
            )
            unmatched_true.remove(nearest)
            matched += 1

    false_positive = len(pred_boundaries) - matched
    false_negative = len(unmatched_true)

    precision = (
        matched / (matched + false_positive)
        if matched + false_positive else 0.0
    )
    recall = (
        matched / (matched + false_negative)
        if matched + false_negative else 0.0
    )

    f1 = (
        2 * precision * recall / (precision + recall)
        if precision + recall else 0.0
    )

    return {
        "precision": precision,
        "recall": recall,
        "f1": f1,
        "true_boundaries": sorted(true_boundaries),
        "predicted_boundaries": sorted(pred_boundaries),
    }


true_segments = ["A", "A", "A", "B", "B", "C", "C"]
pred_segments = ["A", "A", "B", "B", "B", "C", "C"]

print(boundary_f1(
    true_segments,
    pred_segments,
    tolerance=1,
))
~~~

Hàm dùng matching one-to-one trong phạm vi tolerance. Với dữ liệu phức tạp có nhiều ranh giới gần nhau, nên dùng thuật toán matching tối ưu thay vì greedy matching và kiểm tra quy tắc theo đặc thù bài toán.

## 17. Python: metric cho sinh chuỗi

### 17.1. BLEU với SacreBLEU

SacreBLEU cung cấp quy ước tokenization và signature để kết quả dễ tái lập hơn:

~~~python
import sacrebleu

references = [
    "The model predicts the next token.",
    "A sequence contains ordered observations.",
]

hypotheses = [
    "The model predicts next token.",
    "A sequence contains ordered data.",
]

bleu = sacrebleu.corpus_bleu(
    hypotheses,
    [references],
)

print("BLEU:", bleu.score)
print("Signature:", bleu.get_signature())
~~~

Signature cần được lưu cùng kết quả. BLEU thay đổi theo tokenizer, casing, corpus và cách chuẩn bị reference. Không so sánh điểm BLEU nếu signature hoặc dữ liệu đánh giá khác nhau mà không giải thích.

### 17.2. ROUGE cho tóm tắt

Có thể dùng thư viện rouge-score:

~~~python
from rouge_score import rouge_scorer

references = [
    "The system learns a boundary around normal data."
]

hypotheses = [
    "The model learns a boundary for normal observations."
]

scorer = rouge_scorer.RougeScorer(
    ["rouge1", "rouge2", "rougeL"],
    use_stemmer=False,
)

scores = scorer.score(
    references[0],
    hypotheses[0],
)

for metric, score in scores.items():
    print(
        metric,
        "precision=", score.precision,
        "recall=", score.recall,
        "fmeasure=", score.fmeasure,
    )
~~~

Ví dụ dùng một reference và một hypothesis để minh họa. Đánh giá corpus cần tính trên toàn bộ mẫu theo quy ước aggregation của công cụ; với nhiều reference, cần truyền và xử lý đúng cấu trúc dữ liệu.

### 17.3. Không diễn giải overlap metric như factuality

BLEU/ROUGE có thể cao dù đầu ra sai một con số hoặc một thực thể quan trọng. Ngược lại, câu đúng nghĩa nhưng dùng từ khác reference có thể nhận điểm thấp.

Với tác vụ nhạy về dữ kiện, cần thêm kiểm tra factuality, constraint validation hoặc human review.

## 18. Độ tin cậy và so sánh mô hình

### 18.1. Bootstrap theo sequence/document

Các token trong cùng câu hoặc tài liệu có phụ thuộc lẫn nhau. Nếu lấy mẫu bootstrap từng token độc lập, khoảng tin cậy có thể quá hẹp.

Nên bootstrap theo đơn vị độc lập phù hợp:
- Sequence nếu các sequence độc lập.
- Document nếu nhiều sequence đến từ cùng document.
- User/session nếu nhiều sequence thuộc cùng người dùng.
- Time block nếu có phụ thuộc thời gian.

Mỗi lần bootstrap, tính lại metric trên toàn bộ mẫu được lấy để thu phân phối ước lượng.

### 18.2. Paired comparison

Khi so sánh mô hình A và B:
- Dùng cùng test sequences.
- Dùng cùng tokenizer, normalization và mask.
- Tính metric của từng mẫu hoặc từng nhóm.
- Bootstrap cùng các đơn vị cho A và B.
- Xem phân phối chênh lệch metric B−A.

Cách paired giúp loại bớt biến động do hai mô hình được đánh giá trên tập khác nhau.

### 18.3. Không chỉ báo điểm trung bình

Nên báo:
- Metric chính.
- Khoảng tin cậy hoặc độ lệch qua nhiều fold/seed.
- Số sequence, token và span.
- Phân phối độ dài.
- Kết quả theo lớp hoặc nhóm.
- Cấu hình decoding nếu là generation.

Một cải thiện rất nhỏ có thể nằm trong nhiễu lấy mẫu. Cần xem cả mức độ thực tiễn và độ bất định.

## 19. Phân tích lỗi ở ba mức

### 19.1. Token errors

Kiểm tra:
- Token hiếm hoặc từ ngoài vocabulary.
- Lỗi viết hoa, dấu câu, dấu tiếng Việt.
- Tên riêng, số và ngày tháng.
- Tokenization/subword alignment.
- Nhãn thường bị nhầm.
- Vị trí sát padding hoặc truncation.

### 19.2. Span errors

Phân loại lỗi:
- Sai start boundary.
- Sai end boundary.
- Sai entity type.
- Span bị chia thành nhiều đoạn.
- Hai span bị gộp làm một.
- Span đúng nội dung nhưng sai nhãn.
- Span giả được sinh thêm.

Có thể tạo bảng lỗi theo loại span và độ dài span. Những span dài hoặc lồng nhau thường có dạng lỗi khác span ngắn.

### 19.3. Sequence errors

Kiểm tra:
- Chuỗi dài có suy giảm không?
- Mô hình có bỏ sót EOS hoặc sinh lặp không?
- Lỗi đầu chuỗi có làm phần sau sai theo không?
- Mô hình có giữ đúng thứ tự sự kiện không?
- Đầu ra có vi phạm schema hoặc constraint không?
- Có trường hợp câu trôi chảy nhưng sai dữ kiện không?

### 19.4. Phân tích theo nhóm

Báo metric theo:
- Độ dài sequence.
- Nguồn dữ liệu/domain.
- Ngôn ngữ hoặc loại nội dung.
- Lớp hiếm/phổ biến.
- Chuỗi có nhiều thực thể.
- Mẫu có truncation.
- Thời gian thu thập.
- Nhóm user/device nếu phù hợp.

Metric tổng thể có thể che giấu một nhóm dữ liệu mà mô hình hoạt động rất kém.

## 20. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Chỉ báo token accuracy cho NER | Không đo ranh giới thực thể | Báo strict span F1 và per-type scores |
| Tính PAD như token thật | Điểm cao giả tạo | Dùng attention/label mask |
| Flatten chuỗi trước span evaluation | Mất ranh giới giữa sequence | Giữ list-of-sequences cho span metric |
| Tokenization hai phía không khớp | So sánh sai vị trí | Cố định tokenizer và alignment |
| Đánh giá subword như word-level | Một từ bị đếm nhiều lần | Khôi phục word-level hoặc quy tắc first-subword |
| Không xử lý ignored labels | Metric tính trên vị trí không hợp lệ | Dùng cùng mask cho y_true/y_pred |
| Chỉ dùng macro hoặc micro mà không ghi rõ | Kết quả khó diễn giải | Báo averaging và support |
| Dùng exact match cho paraphrase | Phạt đầu ra đúng ý nhưng khác từ | Dùng metric phù hợp và human evaluation |
| Dùng BLEU/ROUGE làm bằng chứng factuality | Bỏ sót nội dung sai | Kiểm tra sự kiện và constraint riêng |
| So perplexity giữa tokenizer khác nhau | So sánh không cùng đơn vị | Cùng tokenizer, test set và mask |
| Chia câu ngẫu nhiên từ cùng tài liệu | Leakage do văn bản tương tự | Group split theo document/user |
| Chọn checkpoint bằng test | Test bị dùng để tuning | Validation để chọn, test chỉ đánh giá cuối |
| Tính metric trên chuỗi đã padding | Sai mẫu số | Cắt theo độ dài thật |
| Bỏ qua sequence dài | Hiệu năng tổng thể bị che khuất | Báo metric theo length buckets |
| Chỉ báo một metric trung bình | Không biết lỗi đến từ đâu | Phân tích token, span và sequence |
| Không ghi decoding config | Kết quả generation khó tái lập | Lưu beam size, temperature, max length, stop rule |
| So sánh mô hình trên candidate/tokenization khác nhau | Chênh lệch không công bằng | Giữ evaluation protocol cố định |

## 21. Quy trình đánh giá mô hình chuỗi

1. **Xác định loại tác vụ:** sequence labeling, sequence classification, segmentation hay generation.
2. **Chọn đơn vị đánh giá:** token, span/segment, sequence hoặc corpus.
3. **Định nghĩa ground truth:** tokenization, label schema, relevance và normalization.
4. **Cố định alignment:** từ/subword, padding, ignored positions và EOS.
5. **Thiết kế split:** theo document, user, session hoặc thời gian.
6. **Chọn metric chính:** token F1, span F1, exact match, BLEU/ROUGE, perplexity hoặc task-specific metrics.
7. **Chọn metric bổ sung:** macro/micro, per-class, coverage, boundary quality và length buckets.
8. **Chạy inference đúng chế độ:** teacher forcing hay autoregressive decoding theo mục tiêu.
9. **Tính metric:** dùng mask và quy tắc aggregation đã công bố.
10. **Phân tích lỗi:** token, boundary, span type, sequence structure và nội dung.
11. **Ước lượng độ bất định:** bootstrap theo sequence/document và paired comparison.
12. **So sánh baseline:** cùng test, tokenizer, candidate và decoding config.
13. **Kiểm tra robustness:** nhóm hiếm, chuỗi dài, domain mới và thời gian mới.
14. **Lưu báo cáo:** dataset version, split, tokenizer, metric definition, code version và model checkpoint.
15. **Theo dõi production:** drift, độ dài, lỗi schema, tỷ lệ cảnh báo và phản hồi.

## 22. Bài tập tự luyện

### Bài 1 — Token accuracy và span F1

Nhãn thật của 8 token:

[B-PER, I-PER, O, O, B-LOC, I-LOC, O, O]

Dự đoán:

[B-PER, I-PER, O, B-ORG, B-LOC, I-LOC, O, O]

1. Tính token accuracy.
2. Liệt kê span thật và span dự đoán theo strict match.
3. Tính span precision, recall và F1.
4. Vì sao token accuracy không thể thay thế span F1?

### Bài 2 — Macro và micro

Một tập token có ba lớp:
- O: support 900, F1=0,98.
- B-PER: support 50, F1=0,70.
- B-LOC: support 50, F1=0,60.

1. Tính macro F1.
2. Tính weighted F1 theo support.
3. Vì sao hai giá trị khác nhau?
4. Metric nào làm rõ hơn chất lượng lớp hiếm?

### Bài 3 — Exact sequence match

Có 100 sequence test:
- 72 chuỗi đúng toàn bộ.
- Tổng cộng 1.000 token hợp lệ.
- 970 token được dự đoán đúng.

1. Tính sequence exact match.
2. Tính token accuracy.
3. Vì sao hai metric chênh lệch?
4. Với sequence dài hơn, exact match thường thay đổi thế nào?

### Bài 4 — Boundary F1

Ranh giới thật tại vị trí {3, 7, 10}. Ranh giới dự đoán tại {3, 8, 10}.

1. Tính precision, recall và F1 nếu tolerance=0.
2. Tính lại nếu tolerance=1 với matching one-to-one.
3. Vì sao cần công bố tolerance?

### Bài 5 — Chọn metric cho generation

Một nhóm xây dựng:
1. Dịch máy.
2. Tóm tắt.
3. Sinh JSON có schema.
4. Language model dự đoán token tiếp theo.

Chọn metric chính và nêu ít nhất một metric/kiểm tra bổ sung cho từng bài toán. Giải thích vì sao BLEU hoặc exact match không phù hợp cho mọi trường hợp.

### Bài 6 — Perplexity

Một language model có cross-entropy trung bình L=2 nat/token.

1. Tính perplexity.
2. Nếu một mô hình khác dùng tokenizer khác, có thể so sánh PPL trực tiếp không?
3. Vì sao PPL teacher-forced không phản ánh đầy đủ chất lượng autoregressive generation?

### Bài 7 — Phát hiện leakage

Một tập dữ liệu có 10.000 câu được trích từ 100 tài liệu. Nhóm nghiên cứu shuffle 10.000 câu rồi chia train/test ngẫu nhiên.

1. Rủi ro nào có thể xảy ra?
2. Nên chia theo đơn vị nào?
3. Nếu dữ liệu có timestamp và mục tiêu dự đoán tương lai, nên chia thế nào?
4. Vì sao bootstrap từng token có thể tạo khoảng tin cậy quá hẹp?

---

## 23. Đáp án tự đối chiếu

**Bài 1.**

- Chỉ token thứ tư sai nên token accuracy = 7/8 = **87,5%**.
- Span thật: (0,2,PER), (4,6,LOC).
- Span dự đoán: (0,2,PER), (3,4,ORG), (4,6,LOC).
- TP=2, FP=1, FN=0.
- Precision = 2/3 ≈ **0,667**; Recall = 2/2 = **1**; F1 = 2×(2/3)×1/((2/3)+1) = **0,8**.
- Token accuracy đo từng vị trí; span F1 yêu cầu đoạn đúng cả start, end và type. Một token sai có thể tạo span giả.

**Bài 2.**

- Macro F1 = (0,98+0,70+0,60)/3 = **0,76**.
- Weighted F1 = (900×0,98 + 50×0,70 + 50×0,60)/1000 = (882+35+30)/1000 = **0,947**.
- Weighted F1 cao vì lớp O chiếm 90% support và có F1 cao.
- Macro F1 làm rõ hơn chất lượng trung bình giữa các lớp, nhưng vẫn cần báo support và F1 từng lớp.

**Bài 3.**

- Sequence exact match = 72/100 = **72%**.
- Token accuracy = 970/1000 = **97%**.
- Một chuỗi chỉ cần một token sai là không được tính exact; do đó sequence metric nghiêm ngặt hơn.
- Khi độ dài tăng, cơ hội có ít nhất một lỗi thường tăng nên exact match có xu hướng giảm, dù token accuracy giữ nguyên.

**Bài 4.**

Với tolerance=0:
- Khớp tại 3 và 10: TP=2.
- FP=1 tại 8; FN=1 tại 7.
- Precision=2/3; Recall=2/3; F1=**2/3 ≈ 0,667**.

Với tolerance=1:
- Boundary 8 khớp boundary 7.
- Cả ba boundary được ghép one-to-one: TP=3, FP=0, FN=0.
- Precision=Recall=F1=**1**.

Tolerance phản ánh mức sai lệch ranh giới chấp nhận được. Nếu không công bố, metric không thể so sánh hoặc tái lập.

**Bài 5.**

1. Dịch máy: BLEU và chrF; bổ sung COMET hoặc đánh giá con người về adequacy/fluency.
2. Tóm tắt: ROUGE-1/2/L; bổ sung factuality và completeness review.
3. JSON: exact match sau canonicalization hợp lệ, schema validity và semantic/unit tests.
4. Language modeling: cross-entropy và perplexity trên cùng tokenizer/test; bổ sung đánh giá downstream generation.

BLEU/ROUGE đo overlap theo quy tắc cụ thể, không bảo đảm factuality. Exact match phạt paraphrase hoặc khác thứ tự key không mang ý nghĩa nếu không canonicalize.

**Bài 6.**

- PPL = exp(2) ≈ **7,389**.
- Không nên so trực tiếp PPL giữa tokenizer khác nhau vì đơn vị token và phân phối mục tiêu khác.
- Teacher forcing cung cấp prefix thật tại mỗi bước; autoregressive generation dùng token do mô hình tự sinh nên lỗi có thể tích lũy.

**Bài 7.**

- Câu từ cùng tài liệu có thể xuất hiện ở cả train và test, khiến mô hình ghi nhớ chủ đề, tên riêng hoặc template; metric có thể lạc quan.
- Chia theo **document ID**, giữ toàn bộ câu của một tài liệu trong cùng một split.
- Dùng temporal split: train ở giai đoạn trước, validation ở giai đoạn kế tiếp, test ở giai đoạn tương lai.
- Token trong cùng sequence/document phụ thuộc lẫn nhau. Bootstrap từng token giả định độc lập và tạo ra cỡ mẫu hiệu dụng quá lớn; nên bootstrap theo sequence hoặc document.

## 24. Ghi nhớ

- Đánh giá mô hình chuỗi cần tách **token-level, span/segment-level và sequence-level**.
- Token accuracy dễ hiểu nhưng có thể bị lớp phổ biến chi phối; xem thêm precision, recall, F1 và support theo lớp.
- Span F1 strict yêu cầu đúng cả ranh giới và loại nhãn; boundary metrics đo vị trí phân đoạn.
- Exact sequence match yêu cầu toàn bộ chuỗi đúng, rất nghiêm ngặt và nhạy với độ dài.
- Sequence generation cần metric phù hợp như BLEU, ROUGE, chrF, semantic metrics hoặc human evaluation; không dùng overlap metric như bằng chứng factuality.
- Cross-entropy/perplexity đánh giá xác suất token trên cùng quy ước tokenizer, mask và test; không thay thế đánh giá đầu ra sinh.
- Loại PAD và ignored labels; căn chỉnh word/subword và giữ ranh giới sequence khi tính span metrics.
- Macro, micro và weighted averaging trả lời các câu hỏi khác nhau; báo thêm kết quả từng lớp.
- Chia theo document/user/session/time để tránh leakage; bootstrap theo đơn vị độc lập thay vì từng token.
- So sánh mô hình trên cùng test protocol, tokenizer, candidate, decoding config và quy tắc metric.

Một mô hình chuỗi chỉ được đánh giá đúng khi metric khớp với đơn vị lỗi mà ứng dụng quan tâm: **token có đúng, đoạn có đúng ranh giới, và toàn bộ chuỗi có đáp ứng mục tiêu hay không**.
