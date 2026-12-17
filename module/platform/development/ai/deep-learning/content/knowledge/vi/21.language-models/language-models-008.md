# Phân biệt chất lượng xác suất với chất lượng nội dung được sinh

## 1. Hai câu hỏi đánh giá khác nhau

Một mô hình ngôn ngữ có thể dự đoán tốt token tiếp theo trên tập văn bản kiểm tra nhưng vẫn tạo ra câu trả lời thiếu ý, sai sự thật hoặc không đáp ứng yêu cầu của người dùng. Ngược lại, một câu trả lời có ích trong một tình huống cụ thể không chứng minh rằng mô hình có phân phối xác suất tốt trên toàn bộ ngôn ngữ.

Vì vậy, cần phân biệt hai khái niệm:

- **Chất lượng xác suất** (*probabilistic quality*): mô hình gán xác suất cho các chuỗi/token thực tế tốt đến đâu. Ta thường đo bằng negative log-likelihood (NLL), cross-entropy, perplexity và các kiểm tra calibration.
- **Chất lượng nội dung được sinh** (*generation/content quality*): nội dung mô hình tạo ra có đúng, liên quan, đầy đủ, mạch lạc, hữu ích và phù hợp yêu cầu hay không.

Trong chương **Mô hình ngôn ngữ** của module **AI_DEEP_LEARNING**, chủ đề này giúp đánh giá mô hình bằng thực nghiệm thay vì chỉ dựa vào một con số. Module tập trung thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; với language model, cần theo dõi cả khả năng mô hình hóa phân phối ngôn ngữ lẫn chất lượng đầu ra trong tác vụ thật.

> **Nguyên tắc:** NLL/perplexity trả lời mô hình dự đoán dữ liệu tham chiếu tốt đến đâu. Đánh giá nội dung trả lời mô hình tạo ra có đáp ứng mục tiêu sử dụng hay không. Hai nhóm đo có liên hệ, nhưng không thay thế cho nhau.

### 1.1. Ví dụ trực giác

Giả sử một hệ thống được hỏi: “Hãy tóm tắt báo cáo thành ba ý, nêu rõ rủi ro chính”.

- Mô hình A có perplexity thấp trên tập văn bản tổng quát, nhưng câu trả lời dài, bỏ sót rủi ro và thêm một chi tiết không có trong báo cáo.
- Mô hình B có perplexity cao hơn một chút, nhưng tạo đúng ba ý, nêu đủ rủi ro và không thêm thông tin ngoài nguồn.

Nếu mục tiêu là tóm tắt báo cáo, B có thể hữu ích hơn dù perplexity không thấp bằng A. Kết luận này cần được xác nhận trên một tập đánh giá đại diện, không dựa vào một ví dụ đơn lẻ.

### 1.2. Bản đồ đánh giá

| Câu hỏi | Nhóm chất lượng | Phép đo điển hình |
| --- | --- | --- |
| Mô hình dự đoán token tham chiếu tốt đến đâu? | Xác suất | NLL, cross-entropy, perplexity |
| Xác suất có phản ánh mức độ chắc chắn không? | Xác suất/calibration | Reliability diagram, Brier score, ECE |
| Nội dung có đúng và bám nguồn không? | Nội dung | Fact checking, groundedness, human review |
| Nội dung có làm đúng nhiệm vụ không? | Nội dung | Task success, exact match, execution pass rate |
| Nội dung có dễ đọc và hữu ích không? | Nội dung | Rubric đánh giá, pairwise preference |
| Mô hình có lặp lại hoặc chỉ sinh một kiểu câu không? | Nội dung | Distinct-n, self-BLEU, diversity review |

## 2. Chất lượng xác suất của language model

### 2.1. Phân rã xác suất tự hồi quy

Một autoregressive language model biểu diễn xác suất của chuỗi token \(x_1,\ldots,x_T\) theo quy tắc chuỗi:

\[
\boxed{
P_\theta(x_{1:T})
=\prod_{t=1}^{T}P_\theta(x_t\mid x_{<t}).
}
\]

Trong đó \(x_{<t}=(x_1,\ldots,x_{t-1})\) là ngữ cảnh trước token \(t\). Mô hình nhận prefix và dự đoán phân phối xác suất trên vocabulary cho token tiếp theo.

Khi huấn luyện bằng teacher forcing, tại mỗi bước mô hình được cung cấp prefix thật từ dữ liệu và học tăng xác suất token đích. Đây là cách đo năng lực dự đoán có điều kiện trên chuỗi tham chiếu; nó khác với quá trình tự sinh, nơi prefix về sau chứa cả token do mô hình đã tạo.

### 2.2. Negative log-likelihood

Với một chuỗi tham chiếu, negative log-likelihood:

\[
\boxed{
\operatorname{NLL}(x_{1:T})
=-\sum_{t=1}^{T}
\log P_\theta(x_t\mid x_{<t}).
}
\]

NLL càng thấp thì mô hình càng gán xác suất cao cho các token tham chiếu trong ngữ cảnh tương ứng. Trong thực hành, ta thường lấy trung bình theo số token mục tiêu hợp lệ:

\[
\boxed{
\operatorname{NLL}_{\mathrm{token}}
=-\frac{1}{M}
\sum_{t\in\mathcal I}
\log P_\theta(x_t\mid x_{<t}),
}
\]

với \(\mathcal I\) là tập vị trí được tính loss và \(M=|\mathcal I|\). Cần loại padding và các vị trí không phải mục tiêu khỏi phép tính.

Cross-entropy trên next-token prediction chính là NLL trung bình theo token, nếu dùng cùng định nghĩa mục tiêu và cách reduction.

### 2.3. Perplexity

Perplexity (PPL) là hàm mũ của NLL trung bình:

\[
\boxed{
\operatorname{PPL}
=\exp(\operatorname{NLL}_{\mathrm{token}}).
}
\]

Nếu dùng log cơ số 2:

\[
\operatorname{PPL}
=2^{H_2},
\]

trong đó \(H_2\) là cross-entropy tính bằng bit/token.

PPL thấp hơn thường cho thấy mô hình dự đoán token tham chiếu tốt hơn trên cùng tập đánh giá và cùng quy ước tokenization. Không diễn giải PPL như số lựa chọn thực tế mà mô hình luôn cân nhắc ở mọi vị trí; đó là trực giác gần đúng cho entropy trung bình.

### 2.4. Ví dụ tính NLL và perplexity

Giả sử ba token tham chiếu có xác suất có điều kiện lần lượt là \(0{,}5\), \(0{,}25\), \(0{,}5\). NLL trung bình:

\[
\begin{aligned}
\operatorname{NLL}
&=-\frac{1}{3}
(\ln0{,}5+\ln0{,}25+\ln0{,}5)\\
&=-\frac{1}{3}\ln(0{,}0625)\\
&\approx0{,}924.
\end{aligned}
\]

Perplexity:

\[
\operatorname{PPL}=e^{0{,}924}\approx\boxed{2{,}52}.
\]

Đây là phép tính minh họa. Khi tính trên tập dữ liệu, phải cộng NLL của tất cả token mục tiêu rồi chia tổng số token hợp lệ; không lấy trung bình PPL của từng batch nếu batch có số token khác nhau.

### 2.5. PPL thấp có ý nghĩa gì?

PPL thấp trên held-out set cho thấy mô hình dự đoán token tham chiếu tốt hơn theo phân phối đánh giá. Nó có thể phản ánh:

- Mô hình học được quy luật cú pháp và phân bố từ/ngữ cảnh của corpus.
- Mô hình thích nghi tốt hơn với miền văn bản kiểm tra.
- Mô hình tận dụng ngữ cảnh dài hoặc cấu trúc ngôn ngữ hiệu quả hơn.

Nhưng PPL không trực tiếp cho biết câu trả lời có chính xác về sự kiện, giải quyết đúng yêu cầu, có trích dẫn đúng nguồn hoặc có hữu ích với người dùng hay không.

## 3. Calibration: xác suất có đáng tin không?

### 3.1. Độ chính xác dự đoán và calibration

Một mô hình được calibration tốt khi các dự đoán có độ tin cậy tương ứng với tần suất đúng quan sát được trong những trường hợp tương tự. Ví dụ, trong một nhóm dự đoán mà mô hình thể hiện confidence khoảng 0,8, tỷ lệ dự đoán đúng trong nhóm đó nên xấp xỉ 80% theo định nghĩa sự kiện được đánh giá.

Trong language model, có thể khảo sát calibration của phân phối next-token. Cần xác định rõ sự kiện đang đánh giá, chẳng hạn token top-1 có đúng hay không, hoặc xác suất mô hình gán cho token tham chiếu.

### 3.2. Reliability diagram và Expected Calibration Error

Với dự đoán top-1, chia confidence thành \(K\) bins. Trong bin \(B_k\):

- \(\operatorname{conf}(B_k)\): confidence trung bình.
- \(\operatorname{acc}(B_k)\): tỷ lệ top-1 đúng.

Một dạng ECE:

\[
\boxed{
\operatorname{ECE}
=\sum_{k=1}^{K}
\frac{|B_k|}{n}
\left|\operatorname{acc}(B_k)
-\operatorname{conf}(B_k)\right|.
}
\]

ECE thấp hơn cho thấy sai lệch trung bình giữa confidence và accuracy nhỏ hơn theo cách chia bins đã chọn. Tuy nhiên, ECE phụ thuộc số bins, cách chia bins và định nghĩa confidence; nó không phải thước đo hoàn hảo cho calibration đa lớp.

### 3.3. Brier score

Với dự đoán phân phối trên \(C\) lớp và one-hot target \(y\), multiclass Brier score có thể định nghĩa:

\[
\boxed{
\operatorname{Brier}
=\frac{1}{n}
\sum_{i=1}^{n}\sum_{c=1}^{C}
(p_{ic}-y_{ic})^2.
}
\]

Giá trị thấp hơn tốt hơn theo quy ước này. Với language model, \(C\) là kích thước vocabulary nên việc tính/lưu toàn bộ phân phối có thể tốn kém; thường dùng sample hoặc phân tích theo tập token/nhóm sự kiện được xác định rõ.

### 3.4. NLL và calibration có liên hệ thế nào?

NLL là proper scoring rule: về kỳ vọng, nó khuyến khích mô hình báo đúng phân phối xác suất thực của dữ liệu. Vì thế, NLL phản ánh đồng thời khả năng đặt xác suất cho kết quả đúng và mức độ phạt khi mô hình quá tự tin vào kết quả sai.

Tuy nhiên, chỉ một con số NLL không cho thấy đầy đủ kiểu miscalibration. Có thể bổ sung reliability diagram, Brier score hoặc phân tích theo nhóm token, độ hiếm, miền và độ dài ngữ cảnh.

## 4. Chất lượng nội dung được sinh

### 4.1. Các chiều chất lượng

Một câu trả lời sinh ra có thể được đánh giá theo nhiều chiều độc lập tương đối:

| Chiều | Câu hỏi đánh giá |
| --- | --- |
| Tính đúng sự thật | Thông tin có chính xác và kiểm chứng được không? |
| Bám nguồn (*groundedness*) | Kết luận có được hỗ trợ bởi tài liệu/ngữ cảnh được cung cấp không? |
| Mức độ liên quan | Nội dung có trả lời đúng câu hỏi và đúng phạm vi không? |
| Đầy đủ | Có bao quát các phần quan trọng mà yêu cầu đòi hỏi không? |
| Mạch lạc | Các câu và lập luận có nhất quán, dễ theo dõi không? |
| Tuân thủ định dạng | Có đúng số ý, cấu trúc, ngôn ngữ và giới hạn được yêu cầu không? |
| Hữu ích | Người dùng có thể sử dụng câu trả lời để hoàn thành mục tiêu không? |
| An toàn/phù hợp | Nội dung có tránh gây hại và phù hợp bối cảnh không? |
| Đa dạng | Nhiều lần sinh có tạo ra cách diễn đạt/ý tưởng đủ đa dạng không? |

Không phải tác vụ nào cũng cần mọi chiều. Với dịch thuật, độ trung thành và tự nhiên là trọng tâm; với hỏi đáp có dẫn nguồn, độ đúng và groundedness rất quan trọng; với sáng tác, đa dạng và phù hợp phong cách có thể quan trọng hơn exact match.

### 4.2. Chất lượng nội dung không phải chỉ là độ trôi chảy

Một đoạn văn trôi chảy có thể chứa:

- Sự kiện sai hoặc số liệu bịa.
- Kết luận không được hỗ trợ bởi nguồn.
- Phần trả lời lạc đề.
- Thiếu một ràng buộc quan trọng.
- Lặp ý hoặc dài dòng.

Ngược lại, một câu trả lời ngắn và ít hoa mỹ vẫn có thể rất tốt nếu chính xác, đủ ý và thực hiện đúng yêu cầu. Do đó, fluency là một thành phần, không phải đại diện đầy đủ cho chất lượng.

### 4.3. Đánh giá theo mục tiêu sử dụng

| Tác vụ | Tiêu chí nội dung trọng tâm | Ví dụ metric/kiểm tra |
| --- | --- | --- |
| Hỏi đáp | Đúng đáp án, bám ngữ cảnh, không bịa | Exact Match, token F1, human factuality |
| Tóm tắt | Bao quát ý chính, không thêm chi tiết sai | ROUGE/BERTScore kết hợp factuality review |
| Dịch | Giữ nghĩa, thuật ngữ, độ tự nhiên | COMET, chrF, human adequacy/fluency |
| Sinh mã | Chạy đúng và đáp ứng đặc tả | Unit-test pass rate, execution accuracy |
| Sinh nội dung | Đúng chủ đề, phong cách, cấu trúc | Rubric, pairwise preference, constraint pass |
| RAG | Câu trả lời được hỗ trợ bởi tài liệu truy xuất | Citation correctness, groundedness, answer correctness |

Metric phải được chọn trước khi đánh giá. Không nên thay metric sau khi nhìn test results chỉ để một mô hình trông tốt hơn.

## 5. Vì sao xác suất tốt không bảo đảm nội dung tốt?

### 5.1. Mục tiêu dự đoán token khác mục tiêu tác vụ

Language model thường tối ưu xác suất token tiếp theo trên corpus. Người dùng có thể cần câu trả lời chính xác, có lập luận, tuân thủ định dạng hoặc dựa trên một nguồn cụ thể. Những mục tiêu này không trùng hoàn toàn với next-token likelihood.

Một mô hình có thể dự đoán tốt cách văn bản phổ biến tiếp tục, nhưng chưa chắc biết khi nào phải từ chối suy đoán, nêu bất định hoặc kiểm chứng dữ kiện hiếm.

### 5.2. Corpus tham chiếu không bao quát mọi câu trả lời tốt

Với một prompt mở, có thể có nhiều câu trả lời đúng. Dataset thường chỉ lưu một hoặc vài reference. Một đầu ra diễn đạt khác reference vẫn có thể tốt, trong khi một đầu ra giống reference về từ ngữ vẫn có thể sai nếu bối cảnh khác.

Đây là một lý do các metric overlap như BLEU/ROUGE không thể đại diện đầy đủ cho chất lượng sinh tự do.

### 5.3. Mô hình có thể tạo câu trôi chảy nhưng sai

Language model học phân bố văn bản. Một câu có cấu trúc tự nhiên và cách diễn đạt thường gặp vẫn có thể chứa tên riêng, mốc thời gian hoặc quan hệ nhân quả sai. Fluency và likelihood không phải phép xác minh sự thật.

Với hệ thống cần độ chính xác, cần kiểm tra bằng nguồn tin cậy, công cụ thực thi, cơ sở dữ liệu hoặc người đánh giá có chuyên môn tùy nhiệm vụ.

### 5.4. Teacher forcing và exposure bias

Khi tính NLL trên dữ liệu tham chiếu, mô hình thường nhận prefix thật ở mỗi bước. Khi tự sinh, token do mô hình chọn trở thành một phần của prefix tiếp theo. Nếu mô hình sinh lệch ở bước sớm, những bước sau phải tiếp tục từ ngữ cảnh do chính nó tạo ra.

Khác biệt giữa prefix thật và prefix tự sinh thường được gọi là exposure bias trong thiết lập teacher forcing. NLL tốt trên reference không tự động bảo đảm rollout dài ổn định.

### 5.5. Một xác suất token không đo được độ hữu ích của toàn câu

Xác suất chuỗi là tích xác suất có điều kiện của các token. Một câu dài thường có xác suất chuỗi nhỏ hơn câu ngắn chỉ vì có nhiều thừa số nhỏ hơn 1. Vì vậy, so sánh xác suất chuỗi thô giữa các câu có độ dài khác nhau dễ gây hiểu lầm. NLL trung bình theo token khắc phục một phần vấn đề khi đánh giá mô hình trên cùng protocol, nhưng vẫn không đo trực tiếp độ hữu ích.

## 6. Decoding ảnh hưởng chất lượng sinh như thế nào?

### 6.1. Mô hình và bộ giải mã

Language model tạo phân phối:

\[
P_\theta(x_t\mid x_{<t}).
\]

Decoder chọn token từ phân phối đó theo một quy tắc. Cùng một checkpoint có thể sinh ra các câu khác nhau khi thay greedy decoding, beam search, temperature hoặc sampling strategy.

Vì vậy, chất lượng nội dung quan sát được là kết quả của ít nhất:

- Checkpoint/model weights.
- Prompt và context.
- Decoding strategy và tham số.
- Random seed (nếu có sampling).
- Quy tắc dừng và giới hạn độ dài.

Khi đánh giá, phải ghi lại toàn bộ cấu hình này.

### 6.2. Greedy decoding

Ở mỗi bước, greedy chọn token có xác suất lớn nhất:

\[
x_t=\arg\max_v P_\theta(v\mid x_{<t}).
\]

Ưu điểm là đơn giản, tái lập dễ nếu các yếu tố khác cố định. Hạn chế là lựa chọn cục bộ có thể dẫn đến câu lặp, quá an toàn hoặc không tạo được phương án tốt nhất cho toàn chuỗi.

### 6.3. Temperature

Temperature \(T>0\) biến đổi logits \(z_i\) trước softmax:

\[
\boxed{
P_T(i)=
\frac{\exp(z_i/T)}
{\sum_j\exp(z_j/T)}.
}
\]

- \(T<1\): phân phối sắc hơn, token có xác suất cao được ưu tiên mạnh hơn.
- \(T=1\): giữ phân phối softmax ban đầu.
- \(T>1\): phân phối phẳng hơn, tăng cơ hội cho token ít xác suất hơn.

Temperature thay đổi phân phối lấy mẫu, không cập nhật trọng số mô hình. Nó có thể tăng đa dạng nhưng cũng làm tăng nguy cơ nội dung lệch hoặc sai. Temperature không phải phép hiệu chỉnh calibration tự động; muốn calibration cần đánh giá trên dữ liệu phù hợp.

### 6.4. Top-k sampling

Top-k chỉ giữ \(k\) token có xác suất cao nhất rồi chuẩn hóa lại phân phối trên tập đó. Các token ngoài top-k nhận xác suất 0 trong bước lấy mẫu.

Giá trị \(k\) nhỏ giới hạn lựa chọn và thường làm đầu ra ít đa dạng hơn; \(k\) lớn giữ nhiều phương án hơn. Top-k có thể loại bỏ token hợp lý nếu \(k\) đặt quá thấp.

### 6.5. Top-p (nucleus) sampling

Top-p sắp token theo xác suất giảm dần rồi giữ tập nhỏ nhất có tổng xác suất tích lũy đạt ít nhất \(p\). Kích thước tập được giữ thay đổi theo phân phối tại từng bước.

Top-p thích nghi với độ bất định: khi phân phối tập trung, tập nucleus có thể nhỏ; khi phân phối phẳng, tập có thể lớn hơn. Nó không bảo đảm nội dung đúng; nó chỉ thay đổi tập ứng viên được lấy mẫu.

### 6.6. Beam search

Beam search duy trì nhiều chuỗi ứng viên và mở rộng các chuỗi có điểm số tốt. Điểm thường dựa trên tổng log-probability, đôi khi có length penalty hoặc các điều chỉnh khác.

Beam search hữu ích trong một số tác vụ có đầu ra tương đối xác định như dịch hoặc sinh chuỗi có ràng buộc. Với sinh mở, tối đa hóa likelihood có thể tạo đầu ra chung chung, lặp hoặc thiếu đa dạng; beam width lớn hơn không bảo đảm chất lượng con người đánh giá cao hơn.

### 6.7. So sánh nhanh

| Decoder | Quy tắc | Tính tái lập | Trade-off thường gặp |
| --- | --- | --- | --- |
| Greedy | Chọn token xác suất cao nhất | Cao | Ít đa dạng, dễ lặp trong một số mô hình |
| Beam search | Giữ nhiều chuỗi điểm cao | Cao nếu cố định cấu hình | Có thể thiên về chuỗi chung chung/length bias |
| Temperature sampling | Lấy mẫu từ phân phối đã làm sắc/phẳng | Phụ thuộc seed | Điều chỉnh mức ngẫu nhiên |
| Top-k | Lấy mẫu trong k token đầu | Phụ thuộc seed | Giới hạn ứng viên cố định |
| Top-p | Lấy mẫu trong nucleus có tổng xác suất p | Phụ thuộc seed | Kích thước tập ứng viên biến thiên |

Không có decoder tối ưu cho mọi tác vụ. Chọn theo yêu cầu về độ chính xác, tính đa dạng, độ trễ, tính tái lập và ràng buộc đầu ra.

## 7. Metric tự động cho nội dung được sinh

### 7.1. Exact Match và token F1

Với tác vụ hỏi đáp có đáp án ngắn, Exact Match kiểm tra dự đoán có khớp reference sau bước chuẩn hóa quy định hay không. Token F1 đo precision/recall trên token được chia sẻ giữa prediction và reference.

Hai metric này dễ tính, nhưng có thể đánh giá thấp câu trả lời đúng được diễn đạt khác, hoặc đánh giá quá cao câu có nhiều token trùng mà sai ý quan trọng.

### 7.2. BLEU

BLEU đo mức overlap n-gram giữa bản sinh và một hoặc nhiều reference, thường dùng trong dịch máy. BLEU có brevity penalty để phạt bản dịch quá ngắn.

Hạn chế:

- Nhạy với cách tokenization và normalization.
- Có thể phạt cách diễn đạt đồng nghĩa.
- Không trực tiếp kiểm tra sự thật hoặc lập luận.
- Điểm phụ thuộc số lượng/chất lượng reference.

### 7.3. ROUGE

ROUGE thường được dùng trong tóm tắt, với các biến thể như ROUGE-N (n-gram overlap) và ROUGE-L (longest common subsequence). Nó đo mức độ nội dung reference được bao phủ theo một định nghĩa overlap.

ROUGE cao không bảo đảm tóm tắt đúng sự thật; tóm tắt có thể lặp lại nhiều từ reference nhưng gán sai quan hệ hoặc bỏ sót ngữ cảnh.

### 7.4. chrF và BERTScore

- **chrF:** đo overlap n-gram ở cấp ký tự, hữu ích trong ngôn ngữ có biến thể hình thái hoặc khác biệt tách từ.
- **BERTScore:** so khớp token embeddings theo ngữ cảnh để đánh giá tương đồng ngữ nghĩa gần hơn so với overlap bề mặt.

Các metric này vẫn phụ thuộc model embedding, tokenizer, reference và cách tổng hợp. BERTScore không phải bộ kiểm chứng sự thật; hai câu có ngữ nghĩa gần nhau vẫn có thể cùng sai.

### 7.5. Metric theo tác vụ

| Tác vụ | Metric/kiểm tra | Giới hạn cần nhớ |
| --- | --- | --- |
| Dịch | BLEU, chrF, COMET, đánh giá người | Cần reference và kiểm tra adequacy |
| Tóm tắt | ROUGE, BERTScore, factual consistency | Overlap không bảo đảm không hallucinate |
| Hỏi đáp | Exact Match, token F1, correctness review | Cần chấp nhận biến thể đáp án đúng |
| Sinh mã | Unit tests, integration tests, execution rate | Test coverage quyết định điều được đo |
| Retrieval-augmented generation | Citation precision/recall, groundedness | Citation có mặt chưa chắc hỗ trợ kết luận |
| Sinh hội thoại | Relevance, helpfulness, safety, preference | Cần rubric và người đánh giá nhất quán |

### 7.6. Đa dạng và lặp lại

Một mô hình có thể tạo ra nhiều câu trả lời giống nhau dù prompt thay đổi. Một số chỉ số:

- **Distinct-1/2/3:** tỷ lệ n-gram duy nhất trên tổng n-gram được sinh.
- **Self-BLEU:** so mỗi đầu ra với các đầu ra còn lại; điểm cao thường gợi ý đầu ra giống nhau hơn.
- **Repetition rate:** tỷ lệ cụm từ/ngữ đoạn lặp theo quy tắc đã định.

Đa dạng cao không tự động tốt: nội dung ngẫu nhiên, vô nghĩa cũng có thể đa dạng. Cần xem đa dạng cùng tính đúng, liên quan và hữu ích.

## 8. Đánh giá bởi con người

### 8.1. Khi nào cần human evaluation?

Nên có đánh giá con người khi:

- Có nhiều câu trả lời đúng nhưng cách diễn đạt khác nhau.
- Tác vụ yêu cầu hữu ích, mạch lạc, phù hợp văn phong.
- Metric tự động không phát hiện được lỗi lập luận hoặc sự kiện.
- Rủi ro của thông tin sai cao.
- Chất lượng phụ thuộc bối cảnh người dùng.

Human evaluation không miễn nhiễm thiên lệch. Người đánh giá có thể bị ảnh hưởng bởi độ dài, cách trình bày, tên mô hình hoặc thứ tự hiển thị.

### 8.2. Rubric chấm điểm

Có thể dùng thang 1–5 cho từng tiêu chí:

| Điểm | Mô tả chung |
| ---: | --- |
| 1 | Sai nghiêm trọng, không đáp ứng yêu cầu hoặc có nội dung gây hiểu lầm |
| 2 | Đáp ứng rất ít; có lỗi lớn hoặc thiếu phần cốt yếu |
| 3 | Đạt một phần; còn thiếu hoặc có lỗi đáng kể nhưng vẫn dùng được có điều kiện |
| 4 | Tốt; đúng và khá đầy đủ, chỉ có lỗi nhỏ |
| 5 | Rất tốt; đúng, đầy đủ, rõ ràng và phù hợp mục tiêu |

Rubric cụ thể phải định nghĩa tiêu chí riêng. Ví dụ, với RAG, groundedness cần được chấm dựa trên tài liệu nguồn; với sinh mã, correctness cần dựa trên test thực thi chứ không chỉ vẻ ngoài của code.

### 8.3. Pairwise comparison

Đưa hai câu trả lời A/B cho cùng prompt và yêu cầu người đánh giá chọn:

- A tốt hơn.
- B tốt hơn.
- Tương đương.
- Không đủ thông tin để kết luận.

Nên ẩn tên mô hình, xáo trộn thứ tự A/B và dùng cùng prompt/context. Pairwise preference thường dễ nhất quán hơn việc yêu cầu chấm một điểm tuyệt đối, nhưng vẫn cần tiêu chí và hướng dẫn rõ.

### 8.4. Nhiều người đánh giá và bất đồng

Với tác vụ quan trọng:

- Dùng ít nhất hai người đánh giá độc lập cho một phần hoặc toàn bộ mẫu.
- Đo mức đồng thuận phù hợp (ví dụ Cohen's kappa cho hai người chấm phân loại; Krippendorff's alpha trong thiết kế phù hợp).
- Có quy trình adjudication cho trường hợp bất đồng.
- Báo tỷ lệ bỏ phiếu, khoảng tin cậy hoặc phân bố điểm, không chỉ trung bình.
- Theo dõi thiên lệch theo ngôn ngữ, miền và nhóm người dùng.

Không ép người đánh giá chọn A/B nếu cả hai đều sai; cần có lựa chọn “cả hai không đạt” hoặc thang đánh giá tuyệt đối khi phù hợp.

### 8.5. Đánh giá mù và tránh thiên lệch

Một protocol tốt nên:

1. Ẩn tên mô hình và metadata không cần thiết.
2. Xáo trộn thứ tự câu trả lời.
3. Giữ prompt và nguồn tham chiếu giống nhau.
4. Cung cấp rubric trước khi chấm.
5. Lấy mẫu đại diện, bao gồm cả trường hợp dễ và khó.
6. Lưu lý do đánh giá cho lỗi nghiêm trọng.

## 9. Thiết kế thí nghiệm phân biệt hai loại chất lượng

### 9.1. Xác định giả thuyết

Ví dụ giả thuyết:

“Fine-tuning theo preference giúp tăng tỷ lệ câu trả lời được người đánh giá chọn, nhưng có thể làm perplexity trên corpus văn bản tổng quát tăng nhẹ.”

Giả thuyết này có hai outcome khác nhau:

- Xác suất: NLL/PPL trên held-out corpus.
- Nội dung: preference, factuality và task success trên bộ prompt mục tiêu.

Không nên gộp hai outcome thành một điểm duy nhất nếu chưa có lý do và trọng số được xác định trước.

### 9.2. Bộ dữ liệu đánh giá

Tách riêng:

- **Language modeling set:** văn bản held-out để tính NLL/PPL.
- **Generation prompt set:** prompt đại diện cho tác vụ sử dụng.
- **Reference/evidence set:** đáp án chuẩn hoặc tài liệu nguồn nếu tác vụ cần.
- **Human evaluation subset:** tập mẫu được chấm bởi người.

Tránh để prompt hoặc tài liệu đánh giá rò rỉ vào dữ liệu huấn luyện theo cách làm sai lệch kết quả. Với dữ liệu theo thời gian hoặc tài liệu, nên chia theo nguồn/thời điểm để hạn chế near-duplicate leakage.

### 9.3. Kiểm soát biến

Khi so sánh hai checkpoint:

- Cố định prompt, system instruction và context.
- Cố định tokenizer khi so NLL/PPL; nếu tokenizer khác, không so PPL thô trực tiếp.
- Ghi decoding parameters, seed và stop criteria.
- Dùng cùng số mẫu, candidate budget và giới hạn token.
- Cố định công cụ ngoài, retrieval corpus và phiên bản dữ liệu.
- Chọn metric và rubric trước khi chạy test.

Nếu muốn so riêng tác động decoding, dùng cùng checkpoint và thay một tham số tại một thời điểm (ví dụ temperature). Nếu muốn so checkpoint, có thể chạy nhiều decoder settings như một thí nghiệm phụ nhưng không chọn kết quả thuận lợi nhất sau khi xem test.

### 9.4. Báo cáo kết quả

Một bảng kết quả có thể gồm:

| Model | NLL ↓ | PPL ↓ | Calibration error ↓ | Task success ↑ | Factuality ↑ | Human preference ↑ | Latency |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Model A | Chưa đo | Chưa đo | Chưa đo | Chưa đo | Chưa đo | Chưa đo | Chưa đo |
| Model B | Chưa đo | Chưa đo | Chưa đo | Chưa đo | Chưa đo | Chưa đo | Chưa đo |

Đây là mẫu bảng, không phải kết quả thực nghiệm. Cần ghi rõ metric nào tính trên corpus token, metric nào tính trên output, thang điểm, số prompt, số người đánh giá và cách tính khoảng tin cậy.

### 9.5. Phân tích trade-off

Một mô hình có thể:

- PPL tốt hơn nhưng human preference thấp hơn.
- Factuality tốt hơn nhưng latency cao hơn.
- Output đa dạng hơn nhưng tăng lỗi sai sự thật.
- Task success cao hơn trên miền hẹp nhưng tổng quát hóa kém hơn.

Đây không nhất thiết là mâu thuẫn. Các metric đang đo các mục tiêu khác nhau. Hãy chọn mô hình theo yêu cầu hệ thống và ràng buộc vận hành, không chỉ theo một metric thuận tiện.

## 10. Thực hành tính perplexity bằng PyTorch và Transformers

### 10.1. Nguyên tắc shift logits và labels

Với causal LM, logits tại vị trí \(t\) dự đoán token ở vị trí \(t+1\). Vì vậy:

- \`shift_logits = logits[:, :-1, :]\`
- \`shift_labels = input_ids[:, 1:]\`

Phải bỏ các vị trí padding và chỉ tính những chuyển tiếp mà cả token trước lẫn token đích đều hợp lệ. Nếu dữ liệu có BOS token, token đầu tiên sau BOS được dự đoán; nếu không có BOS, token đầu chuỗi thường không được tính vì không có prefix trong tensor để dự đoán nó.

### 10.2. Hàm tính NLL/PPL trên batch đã padding

Ví dụ sau dùng **right padding** và tokenizer trả attention mask. Nó chỉ tính các chuyển tiếp mà cả vị trí trước và vị trí đích đều là token thật. Với causal LM có position IDs phụ thuộc vị trí tuyệt đối, right padding giúp các token thật trong từng chuỗi giữ vị trí nhất quán trong batch.

```python
import torch
import torch.nn.functional as F


@torch.inference_mode()
def causal_nll_and_ppl(model, batch):
    model.eval()
    input_ids = batch["input_ids"]
    attention_mask = batch.get(
        "attention_mask", torch.ones_like(input_ids)
    )

    outputs = model(
        input_ids=input_ids,
        attention_mask=attention_mask,
    )
    shift_logits = outputs.logits[:, :-1, :].contiguous()
    shift_labels = input_ids[:, 1:].contiguous()

    # Chỉ tính transition có cả token trước và token đích hợp lệ.
    valid = (
        attention_mask[:, :-1].bool()
        & attention_mask[:, 1:].bool()
    )
    if not valid.any():
        raise ValueError("Không có token transition hợp lệ để tính PPL")

    batch_size, target_length, vocab_size = shift_logits.shape
    token_nll = F.cross_entropy(
        shift_logits.reshape(-1, vocab_size),
        shift_labels.reshape(-1),
        reduction="none",
    ).view(batch_size, target_length)

    nll_sum = token_nll[valid].sum()
    scored_tokens = valid.sum()
    mean_nll = nll_sum / scored_tokens
    perplexity = torch.exp(mean_nll)
    return {
        "nll_sum": float(nll_sum),
        "nll_per_token": float(mean_nll),
        "perplexity": float(perplexity),
        "scored_tokens": int(scored_tokens),
    }
```

Ví dụ trên chủ động dùng right padding. Nếu dùng left padding, ngoài việc loại transition đầu tiên của phần văn bản thật, cần bảo đảm position IDs của token thật được đánh số đúng theo quy ước model; không nên chỉ đổi padding side mà giữ nguyên position IDs mặc định của mọi kiến trúc. Nếu muốn tính token đầu, cần thêm BOS hợp lệ theo đúng quy ước model. Với corpus dài hơn context window, cần chia cửa sổ có overlap và chỉ tính mỗi target token đúng một lần; tránh đếm lặp token ở vùng overlap.

### 10.3. Chạy trên checkpoint causal LM

```python
import torch
from transformers import AutoTokenizer, AutoModelForCausalLM


checkpoint = "gpt2"
device = torch.device("cuda" if torch.cuda.is_available() else "cpu")

tokenizer = AutoTokenizer.from_pretrained(checkpoint)
tokenizer.padding_side = "right"
if tokenizer.pad_token_id is None:
    tokenizer.pad_token = tokenizer.eos_token
model = AutoModelForCausalLM.from_pretrained(checkpoint).to(device)
model.config.pad_token_id = tokenizer.pad_token_id
model.eval()

texts = [
    "Language models estimate conditional probabilities of tokens.",
    "A generated answer should also be checked for correctness.",
]
batch = tokenizer(
    texts,
    padding=True,
    truncation=True,
    return_tensors="pt",
).to(device)

result = causal_nll_and_ppl(model, batch)
print(result)
```

Checkpoint chỉ là ví dụ minh họa. Khi đánh giá thật, cần dùng model/tokenizer đúng revision, corpus held-out, context length và preprocessing đã công bố. Không so PPL của hai tokenizer khác nhau như thể chúng có cùng đơn vị token.

### 10.4. Tính PPL cho toàn corpus

Không lấy trung bình PPL của từng batch. Hãy cộng tổng NLL và tổng số token được chấm:

\[
\boxed{
\operatorname{PPL}_{\mathrm{corpus}}
=\exp\left(
\frac{\sum_b \operatorname{NLLSum}_b}
{\sum_b M_b}
\right).
}
\]

Trong code ở mục 10.2, kết quả đã trả về \`nll_sum\` và \`scored_tokens\`. Cộng hai đại lượng này qua các batch rồi mới lấy trung bình và exp. Cách này bảo đảm batch dài và batch ngắn được cân theo số token mục tiêu.

## 11. Thực hành sinh nội dung với các decoder khác nhau

### 11.1. Sinh với greedy hoặc sampling

```python
import torch
from transformers import AutoTokenizer, AutoModelForCausalLM


checkpoint = "gpt2"
device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
tokenizer = AutoTokenizer.from_pretrained(checkpoint)
model = AutoModelForCausalLM.from_pretrained(checkpoint).to(device)
model.eval()

prompt = "A useful evaluation of a language model should measure"
inputs = tokenizer(prompt, return_tensors="pt").to(device)
pad_id = (
    tokenizer.pad_token_id
    if tokenizer.pad_token_id is not None
    else tokenizer.eos_token_id
)

torch.manual_seed(7)
with torch.inference_mode():
    generated = model.generate(
        **inputs,
        max_new_tokens=80,
        do_sample=True,
        temperature=0.8,
        top_k=50,
        top_p=0.9,
        repetition_penalty=1.05,
        pad_token_id=pad_id,
        eos_token_id=tokenizer.eos_token_id,
    )

new_tokens = generated[0, inputs["input_ids"].shape[1]:]
print(tokenizer.decode(new_tokens, skip_special_tokens=True))
```

Để chạy greedy, đặt \`do_sample=False\` và bỏ các tham số sampling. Để so sánh temperature/top-k/top-p, giữ prompt, checkpoint, giới hạn token và seed cố định; thay từng tham số có chủ đích.

### 11.2. Cùng model, nhiều cấu hình

Có thể sinh nhiều ứng viên cho mỗi prompt:

| Cấu hình | Temperature | Top-k | Top-p | Mục đích |
| --- | ---: | ---: | ---: | --- |
| A | 0,7 | 40 | 0,9 | Sampling tương đối tập trung |
| B | 1,0 | 50 | 0,95 | Sampling rộng hơn |
| C | 1,2 | 0/tắt | 0,98 | Khảo sát mức đa dạng cao |
| D | Không dùng | Không dùng | Không dùng | Greedy baseline |

Các giá trị là điểm bắt đầu minh họa, không phải cấu hình tốt nhất. Với từng cấu hình, đo task success, factuality, repetition, diversity, latency và token count. Không chọn cấu hình chỉ vì một output trông hấp dẫn.

## 12. Quy trình đánh giá nội dung có kiểm soát

### 12.1. Chuẩn bị prompt set

Tạo prompt set đại diện cho cách hệ thống sẽ được sử dụng:

- Câu hỏi dễ, trung bình và khó.
- Prompt rõ ràng và prompt có ràng buộc nhiều bước.
- Trường hợp thiếu thông tin hoặc không có đáp án trong nguồn.
- Các nhóm chủ đề, ngôn ngữ và độ dài khác nhau.
- Trường hợp cần từ chối suy đoán hoặc nêu rõ bất định.

Ghi ID, nguồn, nhóm tác vụ và tiêu chí thành công cho từng prompt. Tránh chọn toàn prompt dễ hoặc chỉ lấy ví dụ mà nhóm phát triển đã biết mô hình trả lời tốt.

### 12.2. Lưu đầy đủ cấu hình sinh

Với mỗi output, lưu:

- Model/checkpoint và revision.
- Prompt, system instruction và context/retrieved documents.
- Tokenizer revision.
- Temperature, top-k, top-p, beam width, repetition penalty.
- Max new tokens, stop sequence và seed.
- Output nguyên văn và thời gian sinh.

Nếu thiếu cấu hình, khó tái lập hoặc giải thích vì sao hai mô hình sinh khác nhau.

### 12.3. Chấm theo rubric

Ví dụ rubric cho câu trả lời có sử dụng tài liệu:

| Tiêu chí | Câu hỏi |
| --- | --- |
| Correctness | Kết luận có đúng theo tài liệu và kiến thức được phép dùng không? |
| Groundedness | Mỗi claim quan trọng có bằng chứng hỗ trợ không? |
| Coverage | Có trả lời đủ các phần được hỏi không? |
| Relevance | Có bám đúng yêu cầu, tránh lan man không? |
| Clarity | Cấu trúc và diễn đạt có dễ hiểu không? |
| Constraint following | Có tuân thủ độ dài, định dạng và ngôn ngữ không? |

Có thể chấm từng tiêu chí 1–5, nhưng phải có ví dụ anchor cho từng mức điểm. Với claim factual, nên lưu bằng chứng hoặc vị trí nguồn hỗ trợ.

### 12.4. Kiểm chứng sự thật

Đối với câu trả lời dựa trên nguồn:

1. Tách câu trả lời thành các claim có thể kiểm tra.
2. Xác định claim nào là trọng yếu.
3. Đối chiếu từng claim với nguồn được phép sử dụng.
4. Gắn nhãn supported, contradicted hoặc not verifiable.
5. Kiểm tra citation có thực sự hỗ trợ claim liền kề không.

Một câu trả lời có citation không đồng nghĩa grounded. Citation có thể không liên quan, không chứa thông tin được khẳng định hoặc trỏ nhầm đoạn.

### 12.5. Phân tích theo nhóm

Không chỉ báo cáo điểm trung bình. Tách kết quả theo:

- Loại tác vụ.
- Độ dài prompt và output.
- Ngôn ngữ/miền.
- Mức độ cần suy luận hoặc tính toán.
- Có/không có nguồn truy xuất.
- Nhóm câu hỏi thiếu dữ kiện.
- Cấu hình decoding.

Một mô hình có thể tốt trung bình nhưng thất bại nghiêm trọng ở một nhóm nhỏ quan trọng. Phân tích theo nhóm giúp tìm rủi ro bị che bởi điểm tổng.

## 13. Những lỗi thường gặp khi diễn giải kết quả

| Kết luận sai | Vì sao sai | Cách diễn giải tốt hơn |
| --- | --- | --- |
| PPL thấp nghĩa là câu trả lời tốt | PPL đo dự đoán token tham chiếu, không đo đầy đủ tác vụ | Báo PPL và task metrics riêng |
| PPL cao nghĩa là mô hình vô dụng | Mô hình có thể phục vụ tốt tác vụ cụ thể dù corpus metric kém hơn | Đánh giá trên prompt và outcome mục tiêu |
| Output giống reference nhất luôn tốt nhất | Có thể có nhiều đáp án đúng và nhiều cách diễn đạt | Kết hợp semantic/task/human evaluation |
| BLEU/ROUGE cao chứng minh factuality | Overlap không kiểm chứng sự thật | Kiểm tra claim và evidence |
| Temperature cao làm mô hình thông minh hơn | Nó chỉ làm phân phối lấy mẫu phẳng hơn | Đo diversity cùng correctness |
| Beam rộng hơn luôn tốt hơn | Search theo likelihood có thể tạo chuỗi chung chung | So task utility và lỗi lặp |
| Confidence cao nghĩa là đúng | Model có thể overconfident | Đánh giá calibration và factuality |
| Một vài ví dụ tốt chứng minh mô hình tốt | Ví dụ chọn lọc gây thiên lệch | Đánh giá trên tập đại diện |
| Điểm human eval trung bình là đủ | Có thể che bất đồng và nhóm lỗi hiếm | Báo phân bố, agreement và lỗi nghiêm trọng |

### 13.1. PPL giữa tokenizer khác nhau

PPL được tính theo token của tokenizer. Hai tokenizer có thể chia cùng văn bản thành số token và đơn vị khác nhau. Vì thế, PPL thô giữa các mô hình dùng tokenizer khác nhau thường không so sánh trực tiếp được. Có thể cân nhắc bits-per-byte/character hoặc đánh giá trên cùng representation/evaluator nếu mục tiêu cho phép, đồng thời ghi rõ phương pháp.

### 13.2. PPL trên miền không đại diện

Mô hình có thể có PPL tốt trên corpus tin tức nhưng kém trên văn bản pháp lý, hội thoại hoặc tài liệu kỹ thuật. Chọn corpus kiểm tra phải phù hợp miền sử dụng và tách khỏi dữ liệu huấn luyện.

### 13.3. Chọn kết quả tốt nhất trong nhiều lần sinh

Nếu sinh nhiều ứng viên rồi chỉ báo cáo ứng viên tốt nhất do người phát triển chọn, kết quả sẽ lạc quan hơn chất lượng thực tế của một lần gọi hệ thống. Cần báo rõ số candidate, quy tắc reranking, chi phí và đánh giá cả output cuối cùng mà hệ thống thực sự trả về.

## 14. Ví dụ phân tích kết quả

### 14.1. Tình huống giả định

Một nhóm so sánh hai mô hình trên cùng prompt set. Kết quả minh họa:

| Chỉ số | Model A | Model B |
| --- | ---: | ---: |
| NLL/token trên corpus held-out | 1,85 | 1,93 |
| Perplexity | 6,36 | 6,89 |
| Task success trên prompt set | 78% | 86% |
| Claim được xác minh là đúng | 82% | 91% |
| Human preference | 44% | 56% |

Giả sử protocol, số mẫu và cách chấm giống nhau, A có NLL/PPL tốt hơn trên corpus; B lại đạt kết quả nội dung tốt hơn trên prompt set mục tiêu. Không thể kết luận B có language modeling tốt hơn trên corpus đó, cũng không thể kết luận A hữu ích hơn cho tác vụ.

### 14.2. Cách diễn giải hợp lý

1. Xác suất tham chiếu: A dự đoán corpus held-out tốt hơn theo NLL/PPL.
2. Task success: B thực hiện yêu cầu trong prompt set tốt hơn.
3. Factuality: B có tỷ lệ claim được xác minh cao hơn trong bộ mẫu này.
4. Preference: người đánh giá thích B hơn theo protocol đã dùng.
5. Quyết định: nếu hệ thống phục vụ prompt set đó, B là ứng viên đáng cân nhắc; vẫn cần xem latency, chi phí, nhóm lỗi và độ tin cậy của khoảng ước lượng.

Các số liệu trên chỉ là ví dụ giả định để luyện diễn giải, không phải kết quả của một checkpoint thực tế.

### 14.3. Kiểm tra trade-off decoding

Nếu Model B đạt preference cao hơn nhờ temperature/top-p, cần kiểm tra:

- Có tăng hallucination hoặc lỗi factuality không?
- Có tăng độ dài và latency không?
- Kết quả có ổn định qua nhiều seed không?
- Có tạo thêm nội dung lặp hoặc lan man không?
- Cấu hình có phù hợp yêu cầu tái lập của sản phẩm không?

Nếu B dùng reranker hoặc nhiều lần sampling còn A chỉ sinh một lần, phải ghi rõ candidate budget và chi phí trước khi kết luận.

## 15. Bài tập tự kiểm tra

### Bài 1 — Tính perplexity

Một mô hình có NLL trung bình bằng \(\ln 4\) nat/token trên tập held-out. Perplexity bằng bao nhiêu? Diễn giải đúng ý nghĩa của kết quả.

### Bài 2 — So sánh NLL

Model A có NLL/token 1,2 và Model B có NLL/token 1,5 trên cùng corpus, cùng tokenizer và protocol. Mô hình nào dự đoán token tham chiếu tốt hơn? Điều đó có đủ để chọn mô hình cho chatbot không?

### Bài 3 — Calibration

Trong một bin có 100 dự đoán top-1, confidence trung bình 0,9 nhưng accuracy chỉ 0,7. Mô hình đang có xu hướng gì ở bin này? Đóng góp của bin vào ECE là bao nhiêu nếu nó chiếm 20% tổng số dự đoán?

### Bài 4 — Temperature

Một nhóm tăng temperature từ 0,7 lên 1,2. Phân phối lấy mẫu thay đổi thế nào? Nêu một lợi ích và một rủi ro khi dùng temperature cao hơn.

### Bài 5 — Metric overlap

Một bản tóm tắt có ROUGE cao nhưng chứa một con số sai so với tài liệu nguồn. Vì sao ROUGE không phát hiện đầy đủ lỗi này? Cần bổ sung phép đánh giá nào?

### Bài 6 — Teacher forcing

Vì sao NLL tính trên prefix tham chiếu không bảo đảm mô hình sinh ổn định trong rollout dài? Giải thích exposure bias.

### Bài 7 — Human evaluation

Hai mô hình A/B được chấm bởi người. Nêu ít nhất bốn cách thiết kế để giảm thiên lệch và tăng độ tin cậy của kết quả.

### Bài 8 — Thiết kế thí nghiệm hai trục

Bạn cần so sánh hai checkpoint cho tác vụ hỏi đáp dựa trên tài liệu. Hãy đề xuất bộ đo riêng cho chất lượng xác suất và chất lượng nội dung, các biến cần cố định và cách kiểm chứng factuality.

### Đáp án và hướng tự đối chiếu

**Bài 1.**

\[
\operatorname{PPL}=e^{\ln4}=\boxed{4}.
\]

Đây là perplexity theo token trên tập held-out với tokenizer/protocol đã dùng. Không diễn giải là mô hình luôn có đúng bốn lựa chọn ngang nhau tại mỗi bước.

**Bài 2.** A có NLL thấp hơn nên dự đoán token tham chiếu tốt hơn trên corpus/protocol đó. Chưa đủ để chọn cho chatbot; cần đánh giá relevance, factuality, task success, human preference, latency và các yêu cầu vận hành.

**Bài 3.** Mô hình overconfident trong bin này vì confidence trung bình 90% cao hơn accuracy 70%. Đóng góp vào ECE:

\[
\frac{100}{500}|0{,}7-0{,}9|
=0{,}2\times0{,}2=\boxed{0{,}04},
\]

với giả định tổng số dự đoán là 500.

**Bài 4.** Temperature cao làm phân phối phẳng hơn, tăng cơ hội cho token ít xác suất hơn. Lợi ích là có thể tăng đa dạng; rủi ro là tăng nội dung lệch, thiếu nhất quán hoặc sai sự thật.

**Bài 5.** ROUGE đo overlap n-gram/chuỗi với reference, không xác minh con số có đúng theo nguồn hay không. Cần claim-level factuality/groundedness review bằng cách đối chiếu từng con số và kết luận với tài liệu gốc.

**Bài 6.** Khi teacher forcing, mô hình luôn nhận prefix thật. Khi tự sinh, token mô hình dự đoán được đưa lại làm prefix; lỗi sớm có thể làm ngữ cảnh về sau khác phân phối huấn luyện. Đây là exposure bias, khiến rollout dài có thể suy giảm dù NLL teacher-forced tốt.

**Bài 7.** Có thể ẩn tên mô hình; xáo trộn thứ tự A/B; dùng cùng prompt và nguồn; cung cấp rubric trước; dùng nhiều người chấm độc lập; có lựa chọn “cả hai không đạt”; ghi lý do và adjudicate bất đồng; báo inter-rater agreement.

**Bài 8.**

- Chất lượng xác suất: NLL/PPL trên corpus held-out cùng tokenizer, context length và preprocessing; bổ sung calibration/reliability nếu cần.
- Chất lượng nội dung: answer correctness, groundedness, citation correctness, coverage, relevance, format compliance, task success và human preference.
- Cố định prompt, system instruction, tài liệu truy xuất, tokenizer khi so PPL, decoding, seed, stop rule, candidate budget và evaluator.
- Tách claim trong câu trả lời, đối chiếu từng claim với nguồn; đánh dấu supported/contradicted/not verifiable.
- Chọn cấu hình bằng validation, khóa protocol và đánh giá test độc lập.

## 16. Checklist trước khi công bố chất lượng language model

### Chất lượng xác suất

- [ ] NLL/PPL được tính trên held-out data tách biệt với train.
- [ ] Logits và labels được shift đúng cho causal LM.
- [ ] Padding và special tokens được xử lý nhất quán.
- [ ] Tổng NLL và số token được cộng qua batch trước khi tính PPL corpus.
- [ ] Ghi tokenizer, vocabulary, context length và đơn vị token.
- [ ] Không so PPL thô giữa tokenizer khác nhau khi chưa chuẩn hóa cách so sánh.
- [ ] Calibration được đánh giá theo sự kiện và binning đã mô tả nếu cần.

### Chất lượng nội dung

- [ ] Prompt set đại diện cho tác vụ thực tế.
- [ ] Có tiêu chí correctness, relevance, coverage và format compliance.
- [ ] Factuality/groundedness được kiểm tra bằng evidence khi phù hợp.
- [ ] Metric tự động được dùng đúng phạm vi và có nêu giới hạn.
- [ ] Human evaluation có rubric, blind order và nhiều người đánh giá khi cần.
- [ ] Đa dạng được xem cùng correctness, không tối ưu riêng lẻ.

### Protocol và báo cáo

- [ ] Ghi checkpoint, prompt, context, tokenizer, decoding và seed.
- [ ] Giữ candidate budget, stop rule và giới hạn độ dài tương đương.
- [ ] Phân tích theo nhóm tác vụ và nhóm lỗi.
- [ ] Báo số mẫu, phân bố điểm, bất đồng và độ không chắc chắn.
- [ ] Không chọn threshold/decoder bằng test set.
- [ ] Theo dõi latency, throughput, memory và chi phí vận hành.
- [ ] Trình bày riêng kết quả xác suất và kết quả nội dung.

**Ghi nhớ:** NLL và perplexity đo mức độ mô hình dự đoán token tham chiếu; calibration xem xác suất có đáng tin; còn chất lượng nội dung cần kiểm tra tính đúng, mức độ liên quan, đầy đủ, groundedness và khả năng hoàn thành tác vụ. Decoding có thể thay đổi mạnh đầu ra mà không thay trọng số checkpoint. Một đánh giá language model đáng tin cậy phải dùng held-out corpus cho xác suất, prompt set đại diện cho nội dung, rubric/human review phù hợp và protocol có kiểm soát để giải thích rõ các trade-off.
