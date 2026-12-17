# Giải mã chuỗi, xử lý token trống và kết hợp mô hình ngôn ngữ

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích cách Connectionist Temporal Classification (CTC) ánh xạ chuỗi frame âm học có độ dài thay đổi thành chuỗi ký hiệu.
2. Phân biệt blank của CTC với silence, PAD và các token văn bản thông thường.
3. Thực hiện đúng quy tắc collapse: gộp các ký hiệu lặp liền nhau rồi loại blank.
4. Phân biệt greedy CTC decoding với prefix beam search và giải thích vì sao đường đi có xác suất cao nhất chưa chắc tạo ra chuỗi có xác suất cao nhất.
5. Mô tả cách prefix beam search theo dõi xác suất kết thúc bằng blank và non-blank.
6. Kết hợp acoustic score với n-gram/neural language model bằng shallow fusion, word insertion bonus và ràng buộc từ điển.
7. Xử lý đúng tokenizer, word boundary, độ dài frame và các trường hợp lặp ký hiệu.
8. Dùng PyTorch minh họa greedy decoding, prefix beam search, CTC loss và đánh giá bằng WER/CER.

Bài thuộc chương **Mạng cho giọng nói** của module **AI_DEEP_LEARNING**. Module tập trung thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu thông qua kết quả thực nghiệm. Trong nhận dạng tiếng nói, mô hình acoustic thường tạo phân phối trên ký hiệu ở từng frame. Bộ giải mã cần chuyển các dự đoán frame này thành chuỗi ký tự, subword hoặc phoneme có ý nghĩa; mô hình ngôn ngữ có thể bổ sung thông tin về cách các ký hiệu kết hợp thành từ và câu.

> **Ý chính:** CTC blank là ký hiệu căn chỉnh có nghĩa “không phát ra nhãn ở frame này”, không phải một từ trong transcript. Greedy decoding chọn đường đi tốt nhất theo từng frame rồi collapse; prefix beam search cộng xác suất của nhiều đường đi cùng tạo ra một prefix. Language model có thể giúp xếp hạng chuỗi, nhưng phải được kết hợp với đúng đơn vị token và tune trên validation.

## 1. Bài toán nhận dạng tiếng nói với CTC

Cho waveform hoặc đặc trưng âm học đầu vào \(X\). Encoder chuyển tín hiệu thành chuỗi biểu diễn:

\[
H=(h_1,h_2,\ldots,h_T),
\]

trong đó \(T\) là số frame sau subsampling. Một projection và softmax tạo phân phối trên tập ký hiệu:

\[
p_t(k)=P(\pi_t=k\mid X),\quad
k\in\mathcal{V}\cup\{\varnothing\}.
\]

\(\mathcal V\) là vocabulary đầu ra như ký tự, phoneme hoặc subword; \(\varnothing\) là ký hiệu blank dành riêng cho CTC.

CTC cho phép huấn luyện khi chỉ có transcript ở cấp chuỗi, không cần căn chỉnh chính xác mỗi ký hiệu với frame âm thanh. Mô hình tổng hợp xác suất của tất cả các alignment có thể tạo ra transcript mục tiêu.

### 1.1. Alignment path

Một alignment path là chuỗi ký hiệu theo frame:

\[
\pi=(\pi_1,\pi_2,\ldots,\pi_T),
\quad \pi_t\in\mathcal V\cup\{\varnothing\}.
\]

Path thường dài hơn transcript vì một ký hiệu có thể lặp qua nhiều frame và blank có thể xuất hiện giữa các ký hiệu. Ví dụ transcript “cat” có thể được tạo từ path:

\[
[c,c,\varnothing,a,a,t,\varnothing].
\]

Mô hình dự đoán xác suất path theo giả định độc lập có điều kiện giữa các frame đầu ra khi đã biết đầu vào:

\[
P(\pi\mid X)=\prod_{t=1}^{T}p_t(\pi_t).
\]

Encoder vẫn có thể dùng ngữ cảnh toàn chuỗi; giả định độc lập ở đây áp dụng cho phân phối nhãn frame sau encoder.

### 1.2. Hàm collapse của CTC

Gọi \(B(\pi)\) là phép biến đổi path thành chuỗi nhãn. Quy tắc gồm hai bước theo đúng thứ tự:

1. Gộp các ký hiệu giống nhau đứng liền nhau thành một ký hiệu.
2. Loại bỏ mọi blank.

Ví dụ:

| Alignment path | Sau khi gộp lặp liền nhau | Sau khi bỏ blank |
|---|---|---|
| [c, c, blank, a, a, t] | [c, blank, a, t] | [c, a, t] |
| [a, blank, a] | [a, blank, a] | [a, a] |
| [b, b, b, blank] | [b, blank] | [b] |
| [blank, h, h, i] | [blank, h, i] | [h, i] |

**Phải gộp lặp trước rồi mới bỏ blank.** Nếu bỏ blank trước, hai ký hiệu giống nhau nằm hai phía của blank có thể bị gộp sai. Ví dụ [a, blank, a] phải trở thành “aa”, không phải “a”.

## 2. Blank là gì và không phải là gì?

Blank là một nhãn đặc biệt trong alphabet của CTC. Khi mô hình dự đoán blank ở một frame, frame đó không đóng góp ký hiệu nào vào transcript sau collapse.

Blank:

- Có một ID riêng trong output vocabulary của acoustic model.
- Được dùng trong CTC loss và giải mã alignment.
- Không được đưa vào văn bản đầu ra.
- Không được xem như một từ hoặc ký tự dấu cách.

Blank **không đồng nghĩa với silence**. Trong vùng im lặng, mô hình có thể dự đoán blank thường xuyên, nhưng blank cũng có thể xuất hiện giữa các âm vị trong lúc người nói đang phát âm. Nếu tác vụ cần nhận dạng sự kiện im lặng, silence có thể được biểu diễn bằng nhãn riêng theo thiết kế dữ liệu; blank vẫn là ký hiệu căn chỉnh của CTC.

Blank cũng không phải PAD. PAD thường dùng để đệm tensor/batch; blank thuộc mô hình xác suất CTC. Khi triển khai, phải giữ riêng blank ID và pad ID nếu cả hai cùng tồn tại.

### 2.1. Blank giúp biểu diễn ký hiệu lặp

Xét transcript gồm hai ký hiệu giống nhau liên tiếp:

\[
Y=[l,l].
\]

Path [l,l] bị collapse thành [l], vì hai ký hiệu lặp liền nhau được gộp. Muốn tạo [l,l], alignment phải có ít nhất một blank ngăn cách:

\[
[l,\varnothing,l]\xrightarrow{B}[l,l].
\]

Đây là lý do CTC cần blank để biểu diễn các ký hiệu giống nhau liên tiếp.

### 2.2. Số frame tối thiểu

Với target dài \(U\), gọi \(R\) là số cặp ký hiệu giống nhau liền kề trong target. Số frame tối thiểu cần có cho một alignment hợp lệ là:

\[
\boxed{T_{\min}=U+R.}
\]

Ví dụ:

- Target [a, b, c]: \(U=3, R=0\), cần ít nhất 3 frame.
- Target [a, a]: \(U=2, R=1\), cần ít nhất 3 frame.
- Target [b, o, o, k]: \(U=4, R=1\), cần ít nhất 5 frame.

Trong thực tế encoder thường tạo nhiều frame hơn mức tối thiểu. Nếu output length ngắn hơn \(U+R\), target không thể được căn chỉnh theo CTC.

## 3. Xác suất chuỗi CTC

Một transcript \(Y\) có thể được tạo bởi nhiều alignment path khác nhau. Xác suất chuỗi là tổng xác suất của tất cả path collapse về \(Y\):

\[
\boxed{
P(Y\mid X)=
\sum_{\pi:B(\pi)=Y}P(\pi\mid X)
=\sum_{\pi:B(\pi)=Y}\prod_{t=1}^{T}p_t(\pi_t).
}
\]

CTC loss là negative log-likelihood:

\[
\boxed{\mathcal L_{\mathrm{CTC}}=-\log P(Y\mid X).}
\]

Việc cộng xác suất trên nhiều alignment giúp không cần cung cấp frame-level labels. Thuật toán forward-backward tính tổng này hiệu quả hơn việc liệt kê mọi path.

### 3.1. Vì sao path tốt nhất chưa chắc cho transcript tốt nhất?

Greedy chọn path có xác suất lớn nhất:

\[
\pi^*=\arg\max_\pi P(\pi\mid X)
\]

rồi trả về \(B(\pi^*)\). Nhưng transcript tốt nhất theo CTC là:

\[
Y^*=\arg\max_Y
\sum_{\pi:B(\pi)=Y}P(\pi\mid X).
\]

Một transcript có thể có nhiều path xác suất vừa phải, tổng của chúng lớn hơn path đơn lẻ tốt nhất thuộc transcript khác. Do đó greedy path decoding chỉ là xấp xỉ đơn giản, không tương đương tìm transcript có xác suất CTC lớn nhất.

## 4. Greedy CTC decoding

Greedy decoding thực hiện hai bước:

1. Tại mỗi frame, chọn nhãn có xác suất cao nhất.
2. Áp dụng CTC collapse: gộp ký hiệu lặp liền nhau, sau đó bỏ blank.

\[
\hat\pi_t=\arg\max_k p_t(k),\qquad
\hat Y=B(\hat\pi).
\]

Ví dụ:

\[
[\text{h},\text{h},\varnothing,\text{o},\text{o},\text{i}]
\rightarrow[\text{h},\varnothing,\text{o},\text{i}]
\rightarrow[\text{h},\text{o},\text{i}].
\]

### 4.1. Ưu điểm và hạn chế

**Ưu điểm**

- Rất nhanh và dễ triển khai.
- Không cần beam hoặc language model.
- Phù hợp baseline, kiểm tra output và debug alignment.

**Hạn chế**

- Chỉ giữ nhãn có xác suất cao nhất ở từng frame.
- Không cộng xác suất của các alignment khác nhau cùng tạo transcript.
- Không khai thác rõ ràng xác suất chuỗi theo ngữ cảnh ngôn ngữ.
- Có thể sai ở từ hiếm, tên riêng hoặc các chuỗi âm học gần nhau.

Greedy thường là baseline tốt để xác định chất lượng acoustic model trước khi thêm decoder phức tạp.

## 5. Prefix beam search cho CTC

Prefix beam search tìm kiếm trên **prefix transcript** thay vì giữ một alignment path riêng lẻ. Các path có cùng prefix được gộp xác suất, nhờ đó decoder gần với mục tiêu tối đa hóa xác suất chuỗi CTC hơn greedy.

Với mỗi prefix \(l\), lưu hai đại lượng:

- \(p_b(t,l)\): tổng xác suất các path kết thúc ở frame \(t\) bằng blank và collapse thành \(l\).
- \(p_{nb}(t,l)\): tổng xác suất các path kết thúc bằng non-blank và collapse thành \(l\).

Khởi tạo:

\[
p_b(0,\epsilon)=1,\qquad p_{nb}(0,\epsilon)=0,
\]

trong đó \(\epsilon\) là prefix rỗng.

### 5.1. Chuyển tiếp blank

Một path kết thúc bằng blank ở frame mới có thể đến từ prefix cũ kết thúc bằng blank hoặc non-blank:

\[
\boxed{
p_b(t,l)=
\left[p_b(t-1,l)+p_{nb}(t-1,l)\right]
p_t(\varnothing)
}
\]

Trong công thức này, dấu cộng bên trong ngoặc là cộng xác suất. Khi triển khai ở log space, dùng log-sum-exp rồi cộng log probability của blank.

### 5.2. Chuyển tiếp non-blank khác ký hiệu cuối

Nếu ký hiệu mới \(c\) khác ký hiệu cuối của prefix \(l\), có thể mở rộng prefix:

\[
p_{nb}(t,l+c)\mathrel{+}=
\left[p_b(t-1,l)+p_{nb}(t-1,l)\right]p_t(c).
\]

### 5.3. Trường hợp ký hiệu mới giống ký hiệu cuối

Nếu \(c\) giống ký hiệu cuối của \(l\), cần phân biệt hai trường hợp:

- Path trước kết thúc bằng non-blank: ký hiệu lặp chỉ kéo dài cùng một run, nên transcript vẫn là \(l\).
- Path trước kết thúc bằng blank: ký hiệu \(c\) tạo ra một ký hiệu mới, nên transcript được mở rộng thành \(l+c\).

Cụ thể:

\[
p_{nb}(t,l)\mathrel{+}=
p_{nb}(t-1,l)p_t(c),
\]

\[
p_{nb}(t,l+c)\mathrel{+}=
p_b(t-1,l)p_t(c).
\]

Đây là quy tắc quan trọng để không làm mất ký hiệu lặp trong transcript.

### 5.4. Pruning và beam width

Sau mỗi frame, prefix beam search xếp hạng prefix theo xác suất kết hợp:

\[
P_t(l)=p_b(t,l)+p_{nb}(t,l).
\]

Chỉ giữ lại \(K\) prefix tốt nhất, gọi là beam width. Beam width lớn giữ nhiều ứng viên hơn nhưng tăng thời gian và bộ nhớ. Beam search vẫn là tìm kiếm xấp xỉ vì các prefix bị loại không được xem xét lại.

## 6. Greedy và prefix beam search khác nhau thế nào?

| Tiêu chí | Greedy CTC | Prefix beam search |
|---|---|---|
| Đơn vị giữ lại | Một nhãn tốt nhất mỗi frame | Nhiều prefix transcript |
| Xử lý nhiều alignment | Chọn một path rồi collapse | Cộng xác suất path cùng prefix |
| Beam width | Không có | Có, thường là K |
| Language model | Không bắt buộc | Có thể tích hợp trong lúc mở rộng prefix |
| Chi phí | Thấp | Cao hơn, phụ thuộc K và vocabulary |
| Dùng phù hợp | Baseline, latency thấp, debug | Cần chất lượng chuỗi cao hơn, kết hợp LM |

Không phải cứ tăng beam width là WER luôn giảm. Nếu acoustic model chưa tốt, LM không khớp domain hoặc insertion bonus chưa tune, beam lớn có thể ưu tiên chuỗi sai nhưng có score kết hợp cao.

## 7. Kết hợp mô hình ngôn ngữ với CTC

Acoustic model ước lượng mức phù hợp của ký hiệu với tín hiệu âm thanh. Language model (LM) ước lượng mức hợp lý của chuỗi ký hiệu trong ngôn ngữ.

Một cách kết hợp phổ biến là **shallow fusion**:

\[
\boxed{
S(Y)=
\log P_{\mathrm{CTC}}(Y\mid X)
+\lambda\log P_{\mathrm{LM}}(Y)
+\beta\,|Y|.
}
\]

Trong đó:

- \(P_{\mathrm{CTC}}(Y\mid X)\): xác suất transcript theo acoustic model CTC.
- \(P_{\mathrm{LM}}(Y)\): xác suất chuỗi theo language model.
- \(\lambda\): trọng số LM.
- \(\beta\): insertion bonus/penalty theo độ dài; đơn vị đếm phải được xác định.

Nếu decoder dùng đơn vị từ, \(|Y|\) có thể là số từ; nếu dùng subword hoặc ký tự, đây có thể là số token/label. Một số hệ thống định nghĩa word insertion bonus riêng. Cần ghi rõ quy ước và dấu của \(\beta\).

### 7.1. Vì sao cần language model?

Acoustic model có thể nhầm các chuỗi âm gần nhau. LM bổ sung prior về chuỗi từ:

- Từ phổ biến trong ngôn ngữ có thể được ưu tiên khi acoustic evidence gần tương đương.
- Cấu trúc câu hợp lý được hỗ trợ.
- Tên riêng, thuật ngữ domain hoặc chuỗi hiếm có thể cần từ điển/LM chuyên biệt.

LM không thể khôi phục chắc chắn âm thanh không có trong tín hiệu. Nếu LM quá mạnh, nó có thể “sửa” transcript thành câu trôi chảy nhưng sai những gì người nói thực sự phát âm.

### 7.2. LM score trong prefix beam search

Khi prefix được mở rộng bằng một ký hiệu mới, decoder có thể cộng phần LM score tương ứng. Blank không phải token văn bản nên **không được đưa vào LM**. Một lần lặp ký hiệu liên tiếp bị CTC collapse thành cùng một ký hiệu cũng không phải một token mới trong prefix.

Trong triển khai hiệu quả, decoder lưu trạng thái LM theo từng prefix và chỉ cập nhật khi prefix thực sự được mở rộng. Nếu tính lại toàn bộ LM score từ đầu cho mỗi prefix, kết quả có thể đúng về ý tưởng nhưng chậm hơn nhiều.

## 8. Các cách kết hợp LM

### 8.1. Shallow fusion trong lúc giải mã

LM được gọi trong quá trình beam search. Score acoustic và LM được kết hợp khi mở rộng prefix:

\[
S(l+c)=S_{\mathrm{acoustic}}(l+c)
+\lambda\log P_{\mathrm{LM}}(c\mid l)
+\beta\,\Delta(l,c).
\]

Ưu điểm là LM ảnh hưởng trực tiếp tới các nhánh được giữ lại. Hạn chế là decoder phức tạp hơn và cần quản lý LM state theo beam.

### 8.2. N-best rescoring

Đầu tiên acoustic decoder tạo danh sách N-best transcript. Sau đó LM chấm điểm lại từng ứng viên:

\[
S(Y)=\log P_{\mathrm{CTC}}(Y\mid X)
+\lambda\log P_{\mathrm{LM}}(Y)+\beta|Y|.
\]

Ưu điểm là có thể dùng LM lớn hoặc đắt hơn mà không gọi ở mọi bước beam. Hạn chế là transcript đúng có thể đã bị loại khỏi N-best list ở bước acoustic decoding; rescoring không thể khôi phục ứng viên chưa được sinh.

### 8.3. Lexicon-constrained decoding

Lexicon ánh xạ từ thành chuỗi ký hiệu, phoneme hoặc subword hợp lệ. Decoder giới hạn đường đi theo từ điển và có thể kết hợp word-level LM.

Ưu điểm:

- Hữu ích trong domain có từ vựng xác định.
- Có thể cải thiện tên sản phẩm, thuật ngữ và từ hiếm đã biết.

Hạn chế:

- Từ ngoài lexicon khó được giải mã.
- Từ mới, tên riêng hoặc cách viết khác có thể bị loại.
- Cần quản lý phát âm, biến thể và dấu tiếng Việt chính xác.

### 8.4. N-gram và neural LM

| Loại LM | Đặc điểm | Điểm cần lưu ý |
|---|---|---|
| N-gram | Ước lượng xác suất từ một số từ trước đó | Nhẹ, dễ triển khai, phụ thuộc smoothing và corpus |
| Neural LM | Dùng RNN/Transformer để mô hình hóa ngữ cảnh dài hơn | Có thể mạnh hơn nhưng tốn compute và cần quản lý tokenization |
| Domain LM | Huấn luyện/tune trên dữ liệu chuyên ngành | Hữu ích với thuật ngữ, có nguy cơ thiên lệch nếu corpus hẹp |

LM và acoustic model phải dùng đơn vị đầu ra tương thích hoặc có mapping rõ ràng. Ví dụ, CTC dự đoán ký tự nhưng LM dự đoán từ thì decoder cần quy tắc ghép ký tự thành từ trước khi lấy LM score.

## 9. Tokenization, dấu cách và ký hiệu đặc biệt

CTC có thể dùng:

- Character-level labels: ký tự, dấu cách và dấu câu.
- Phoneme-level labels: đơn vị âm vị.
- Subword labels: BPE/WordPiece hoặc vocabulary subword khác.

Blank là một lớp bổ sung bên ngoài tập label văn bản. Nếu dấu cách được biểu diễn bằng ký hiệu riêng, nó là label thông thường, không phải blank.

### 9.1. Character-level

Với character-level CTC, decoder tạo chuỗi ký tự. Word-level LM cần biết cách nhận diện ranh giới từ, thường thông qua ký hiệu space. Không được xóa space trước khi LM chấm điểm nếu LM cần token từ.

### 9.2. Subword-level

Với BPE/subword, decoder trả chuỗi token subword. Cần dùng đúng quy tắc nối subword thành từ/câu của tokenizer. Một subword có thể mang ký hiệu đầu từ hoặc tiếp nối từ; LM phải dùng cùng vocabulary hoặc mapping được định nghĩa rõ.

### 9.3. Tiếng Việt

Khi nhận dạng tiếng Việt, cần xác định rõ:

- Đơn vị token là ký tự, âm tiết viết cách nhau bằng khoảng trắng, từ ghép hay subword.
- Chuẩn hóa Unicode và cách xử lý dấu.
- Quy tắc viết hoa, dấu câu và số.
- Cách tách từ khi tính WER.

Hai hệ thống có thể nhận dạng cùng nội dung nhưng cho WER khác nhau nếu normalization/tokenization khác. Vì vậy, tokenizer và evaluator phải được cố định khi so sánh.

## 10. PyTorch: greedy CTC decoding

PyTorch CTC thường trả log-probabilities theo shape \([T,B,C]\), với \(T\) là số frame, \(B\) là batch size và \(C\) gồm vocabulary cộng blank.

~~~python
import torch


def ctc_greedy_decode(log_probs, input_lengths, blank_id):
    # log_probs: [T, B, C], đã log_softmax theo chiều C
    if log_probs.ndim != 3:
        raise ValueError("log_probs phải có shape [T, B, C]")

    time_steps, batch_size, _ = log_probs.shape
    if len(input_lengths) != batch_size:
        raise ValueError("input_lengths phải có một giá trị cho mỗi mẫu")

    frame_ids = log_probs.argmax(dim=-1)  # [T, B]
    decoded = []

    for batch_index in range(batch_size):
        valid_length = int(input_lengths[batch_index])
        if not 0 <= valid_length <= time_steps:
            raise ValueError("input length nằm ngoài số frame")

        path = frame_ids[:valid_length, batch_index].tolist()
        output = []
        previous = None

        for token_id in path:
            if token_id != blank_id and token_id != previous:
                output.append(token_id)
            previous = token_id

        decoded.append(output)

    return decoded
~~~

Trong code thực tế, input_lengths phải là số frame hợp lệ **sau encoder/subsampling**, không phải số samples waveform hoặc số frame spectrogram ban đầu.

## 11. PyTorch: prefix beam search CTC

Đoạn code dưới đây minh họa prefix beam search cho một utterance. Input là log-probabilities shape \([T,C]\). Mỗi prefix giữ xác suất kết thúc bằng blank và non-blank. Callback LM nhận tuple token prefix và trả log-probability của prefix đó; callback không bao giờ nhận blank.

~~~python
import math


def log_add(a, b):
    if a == float("-inf"):
        return b
    if b == float("-inf"):
        return a
    maximum = max(a, b)
    return maximum + math.log(
        math.exp(a - maximum) + math.exp(b - maximum)
    )


def ctc_prefix_beam_search(
    log_probs,
    blank_id,
    beam_size=10,
    lm_score=None,
    lm_weight=0.0,
    insertion_bonus=0.0,
):
    # log_probs: [T, C], mỗi hàng là log-softmax trên vocabulary + blank.
    if log_probs.ndim != 2:
        raise ValueError("log_probs phải có shape [T, C]")
    if beam_size < 1:
        raise ValueError("beam_size phải >= 1")

    num_classes = log_probs.size(1)
    if not 0 <= blank_id < num_classes:
        raise ValueError("blank_id không hợp lệ")

    # prefix -> (log P kết thúc blank, log P kết thúc non-blank)
    beams = {(): (0.0, float("-inf"))}

    def add_state(table, prefix, blank_value=None, nonblank_value=None):
        old_blank, old_nonblank = table.get(
            prefix, (float("-inf"), float("-inf"))
        )
        if blank_value is not None:
            old_blank = log_add(old_blank, blank_value)
        if nonblank_value is not None:
            old_nonblank = log_add(old_nonblank, nonblank_value)
        table[prefix] = (old_blank, old_nonblank)

    def rank_score(prefix, state):
        acoustic = log_add(state[0], state[1])
        language = 0.0 if lm_score is None else lm_score(prefix)
        return acoustic + lm_weight * language + insertion_bonus * len(prefix)

    for frame in log_probs:
        frame_scores = frame.tolist()
        next_beams = {}

        for prefix, (p_blank, p_nonblank) in beams.items():
            total = log_add(p_blank, p_nonblank)

            # Một frame blank giữ nguyên prefix.
            add_state(
                next_beams,
                prefix,
                blank_value=total + frame_scores[blank_id],
            )

            for token_id in range(num_classes):
                if token_id == blank_id:
                    continue

                token_score = frame_scores[token_id]
                if prefix and token_id == prefix[-1]:
                    # Lặp non-blank liền nhau: vẫn cùng prefix sau collapse.
                    add_state(
                        next_beams,
                        prefix,
                        nonblank_value=p_nonblank + token_score,
                    )
                    # Nếu trước đó là blank, ký hiệu này tạo lần xuất hiện mới.
                    add_state(
                        next_beams,
                        prefix + (token_id,),
                        nonblank_value=p_blank + token_score,
                    )
                else:
                    add_state(
                        next_beams,
                        prefix + (token_id,),
                        nonblank_value=total + token_score,
                    )

        ranked = sorted(
            next_beams.items(),
            key=lambda item: rank_score(item[0], item[1]),
            reverse=True,
        )
        beams = dict(ranked[:beam_size])

    final_ranked = sorted(
        beams.items(),
        key=lambda item: rank_score(item[0], item[1]),
        reverse=True,
    )
    return final_ranked
~~~

Đây là bản minh họa để học recurrence, chưa tối ưu cho production. Nó duyệt toàn bộ vocabulary ở mỗi frame, gọi LM score lại cho prefix khi xếp hạng, chưa có LM-state cache, lexicon trie, token pruning hoặc batch decoding. Trong hệ thống lớn, các tối ưu này rất quan trọng.

### 11.1. Ví dụ dùng decoder

~~~python
import torch


# 3 nhãn: a=0, b=1, blank=2
frame_logits = torch.tensor([
    [3.0, 0.1, 0.0],
    [2.8, 0.2, 0.0],
    [0.0, 0.1, 3.0],
    [3.0, 0.1, 0.0],
])
frame_log_probs = torch.log_softmax(frame_logits, dim=-1)

nbest = ctc_prefix_beam_search(
    frame_log_probs,
    blank_id=2,
    beam_size=5,
)
best_prefix, best_state = nbest[0]
print("best token sequence:", best_prefix)
print("blank/nonblank log probabilities:", best_state)
~~~

Trong ví dụ này không dùng LM; callback LM không được truyền vào. Khi tích hợp LM thật, callback cần ánh xạ prefix CTC sang chuỗi token mà LM hiểu và trả log-probability tích lũy nhất quán.

## 12. Huấn luyện acoustic model bằng CTC loss

Trong PyTorch, nn.CTCLoss nhận log-probabilities, target labels, input lengths và target lengths. Tensor log-probabilities có shape \([T,B,C]\).

~~~python
import torch
import torch.nn as nn

blank_id = 0
ctc_loss = nn.CTCLoss(
    blank=blank_id,
    reduction="mean",
    zero_infinity=True,
)

# Ví dụ shape: T=50 frame, B=2 mẫu, C=30 nhãn gồm blank.
logits = torch.randn(50, 2, 30)
log_probs = logits.log_softmax(dim=-1)

# Target dạng nối phẳng, không chứa blank.
targets = torch.tensor([4, 5, 6, 7, 8], dtype=torch.long)
input_lengths = torch.tensor([50, 42], dtype=torch.long)
target_lengths = torch.tensor([3, 2], dtype=torch.long)

loss = ctc_loss(
    log_probs,
    targets,
    input_lengths,
    target_lengths,
)
~~~

zero_infinity=True đặt loss vô cực thành 0 trong một số trường hợp alignment không hợp lệ; điều này có thể giúp tránh gradient vô hạn nhưng không thay thế việc kiểm tra dữ liệu. Nếu target quá dài so với output length, cần xác minh subsampling, target lengths và các ký hiệu lặp liền nhau.

### 12.1. Kiểm tra điều kiện độ dài

Với mỗi target, cần bảo đảm:

\[
T_{\mathrm{encoder}}\ge U+R,
\]

trong đó \(U\) là target length và \(R\) là số cặp nhãn giống nhau liền kề. Input lengths truyền cho CTCLoss phải là số bước output hợp lệ sau encoder.

Target tensor không được chứa blank. Blank chỉ thuộc output class dimension và được khai báo qua tham số blank của CTCLoss.

## 13. Kết hợp LM và các hyperparameter

### 13.1. LM weight

Nếu \(\lambda\) quá thấp, LM ít ảnh hưởng. Nếu quá cao, decoder có thể ưu tiên câu phổ biến nhưng không khớp âm thanh. Cần tune \(\lambda\) trên validation set có cùng domain và cách chuẩn hóa transcript với triển khai.

### 13.2. Insertion bonus

Acoustic/LM scores có thể thiên lệch về chuỗi ngắn hoặc dài tùy cách chuẩn hóa và vocabulary. Insertion bonus \(\beta\) điều chỉnh khuynh hướng này:

- Bonus dương thường khuyến khích nhiều token/từ hơn.
- Bonus âm thường phạt chuỗi dài hơn.

Dấu và đơn vị phụ thuộc công thức score. Cần ghi rõ bonus theo ký tự, subword hay từ; không so sánh trực tiếp các giá trị beta có quy ước khác nhau.

### 13.3. Beam width

Beam width tăng có thể cải thiện search nhưng cũng tăng latency và memory. Khi đã thêm LM, beam width quá lớn có thể khiến các giả thuyết có LM score cao nhưng acoustic fit thấp tồn tại lâu hơn. Cần tune beam width cùng LM weight và insertion bonus, không chỉ tối ưu từng tham số riêng.

### 13.4. Lexicon và OOV

Lexicon có thể giúp phân tách ký tự thành từ và giới hạn từ hợp lệ, nhưng gây vấn đề OOV. Nếu domain có tên riêng hoặc từ mới, nên đánh giá khả năng xử lý ngoài từ điển và cân nhắc fallback subword/character.

## 14. Đánh giá giải mã tiếng nói

### 14.1. Word Error Rate

WER là metric phổ biến cho ASR:

\[
\boxed{
\mathrm{WER}=\frac{S+D+I}{N},
}
\]

trong đó:

- \(S\): số từ thay thế (substitution).
- \(D\): số từ bị xóa (deletion).
- \(I\): số từ chèn thêm (insertion).
- \(N\): số từ trong transcript tham chiếu.

WER thấp hơn thường tốt hơn. WER có thể lớn hơn 1 nếu số lỗi vượt số từ tham chiếu do insertion.

### 14.2. Character Error Rate

CER tương tự WER nhưng tính ở cấp ký tự:

\[
\mathrm{CER}=\frac{S_c+D_c+I_c}{N_c}.
\]

CER hữu ích khi đánh giá ngôn ngữ không có ranh giới từ rõ hoặc khi tokenizer từ có nhiều quy ước. Với tiếng Việt, cần cố định chuẩn Unicode, dấu câu, viết hoa và cách tách từ trước khi tính WER/CER.

### 14.3. Phân tích lỗi giải mã

Nên tách:

- Substitution do nhầm âm gần nhau.
- Deletion do mô hình bỏ mất âm tiết/từ.
- Insertion do blank hoặc ký hiệu được giải mã không đúng.
- Lỗi lặp ký hiệu, đặc biệt với ký hiệu giống nhau liền nhau.
- Lỗi dấu cách, dấu thanh, tên riêng và thuật ngữ.
- Lỗi theo độ dài utterance, speaker, noise condition và domain.

So sánh greedy, beam không LM, beam + n-gram và beam + neural LM trên cùng acoustic checkpoint để đo phần cải thiện đến từ decoder.

## 15. Thiết kế thí nghiệm so sánh decoder

Một protocol tối thiểu:

1. Giữ nguyên acoustic checkpoint, tokenizer/label mapping và test utterances.
2. Chạy greedy decoding làm baseline.
3. Chạy prefix beam search không LM với một số beam widths.
4. Thêm LM và tune \(\lambda\), \(\beta\), beam width trên validation.
5. Nếu dùng lexicon, ghi phiên bản lexicon và tỷ lệ OOV.
6. Đánh giá bằng WER/CER cùng normalization script.
7. Đo latency, real-time factor, memory và số token xử lý.
8. Chạy nhiều điều kiện noise/domain nếu triển khai có biến thiên môi trường.

### 15.1. Bảng báo cáo gợi ý

| Decoder | Beam width | LM | LM weight | Insertion bonus | WER | CER | Latency/utterance |
|---|---:|---|---:|---:|---:|---:|---:|
| Greedy | 1 | Không | 0 | 0 | Đo thực tế | Đo thực tế | Đo thực tế |
| Prefix beam | 5 | Không | 0 | 0 | Đo thực tế | Đo thực tế | Đo thực tế |
| Prefix beam + n-gram | 5 | Có | Tune | Tune | Đo thực tế | Đo thực tế | Đo thực tế |
| Prefix beam + neural LM | 5 | Có | Tune | Tune | Đo thực tế | Đo thực tế | Đo thực tế |

Không điền số minh họa thành kết quả. Ghi rõ phần cứng, batch size, audio duration, tokenizer, LM corpus, lexicon, beam pruning và normalization để kết quả có thể tái lập.

## 16. Lỗi thường gặp và cách khắc phục

| Lỗi | Hậu quả | Cách kiểm tra |
|---|---|---|
| Loại blank trước khi gộp lặp | [a, blank, a] bị collapse sai thành [a] | Gộp run trước, bỏ blank sau |
| Coi blank là silence | Diễn giải sai alignment | Nhớ blank chỉ là nhãn không phát ra token |
| Dùng PAD làm blank | CTCLoss/decoder không nhất quán | Khai báo blank ID riêng |
| Đưa blank vào transcript/LM | LM học token không thuộc văn bản | Bỏ blank trước khi map token |
| Không phân biệt lặp liền nhau và lặp qua blank | Mất ký hiệu lặp như “ll” | Kiểm tra path [l,blank,l] |
| Dùng argmax path rồi kết luận transcript tối ưu | Bỏ qua tổng xác suất của nhiều alignment | Thử prefix beam search |
| Prefix beam search chỉ lưu một score | Gộp blank/non-blank sai | Lưu riêng p_b và p_nb |
| LM weight quá lớn | Câu trôi chảy nhưng sai âm thanh | Tune trên validation, kiểm tra substitutions |
| Insertion bonus không phù hợp | Transcript quá dài hoặc quá ngắn | Tune và ghi rõ đơn vị bonus |
| Tokenizer LM không khớp CTC | LM score sai đơn vị | Xây mapping char/subword/word rõ ràng |
| Output length không đủ | Alignment CTC không hợp lệ | Kiểm tra \(T\ge U+R\) sau encoder |
| WER normalization khác nhau | So sánh không công bằng | Dùng cùng normalization/evaluator |

## 17. Bài tập tự kiểm tra

### Bài 1 — Collapse path

Áp dụng quy tắc CTC cho các path sau:

1. [a, a, blank, b, b, blank]
2. [a, blank, a, b, b]
3. [blank, c, c, blank, c]

Nêu rõ kết quả sau bước gộp lặp và sau bước bỏ blank.

### Bài 2 — Blank và ký hiệu lặp

Target là [l, l, a].

1. Số frame tối thiểu cần có là bao nhiêu?
2. Vì sao path [l, l, a] không tạo đúng target?
3. Viết một path ngắn nhất có thể tạo target.

### Bài 3 — Greedy và xác suất chuỗi

Giả sử path tốt nhất có xác suất 0,35 và collapse thành transcript A. Có ba path khác nhau cùng collapse thành transcript B, mỗi path có xác suất 0,15.

1. Transcript nào có xác suất path đơn lẻ lớn nhất?
2. Xác suất tổng của A và B theo các path đã cho là bao nhiêu?
3. Ví dụ cho thấy hạn chế nào của greedy?

### Bài 4 — Prefix beam search

Một prefix l có \(p_b=0,2\), \(p_{nb}=0,3\). Ở frame kế tiếp, xác suất blank là 0,5 và xác suất ký hiệu c là 0,4; c khác ký hiệu cuối của l.

1. Tính đóng góp mới vào \(p_b(l)\).
2. Tính đóng góp mới vào \(p_{nb}(l+c)\).
3. Vì sao phải cộng cả \(p_b\) và \(p_{nb}\) trước khi mở rộng bằng ký hiệu khác?

### Bài 5 — Language model fusion

Hai transcript có acoustic log-score và LM log-score:

- A: acoustic = -4,0; LM = -3,0.
- B: acoustic = -4,5; LM = -1,0.

Dùng score \(S=A_{\mathrm{acoustic}}+\lambda A_{\mathrm{LM}}\), chưa tính insertion bonus.

1. Với \(\lambda=0,2\), transcript nào có score cao hơn?
2. Với \(\lambda=1,0\), transcript nào có score cao hơn?
3. Điều này cho thấy vì sao cần tune LM weight?

### Bài 6 — Kiểm tra độ dài CTC

Target [b, o, o, k] được đưa vào acoustic encoder tạo 4 frame output.

1. \(U\) và \(R\) bằng bao nhiêu?
2. 4 frame có đủ để căn chỉnh target không?
3. Nêu hai nguyên nhân có thể làm output length quá ngắn.

### Bài 7 — Tokenization và blank

Một CTC model dùng character labels gồm chữ cái và dấu cách; blank có ID riêng.

1. Dấu cách có phải blank không?
2. Khi kết hợp word-level LM, decoder cần xử lý dấu cách thế nào?
3. Nếu LM dùng BPE thay vì character, cần thêm thành phần gì?

### Bài 8 — Thiết kế benchmark

Bạn cần so sánh greedy, prefix beam không LM và prefix beam có n-gram LM cho ASR tiếng Việt.

1. Những yếu tố nào phải giữ cố định?
2. Cần tune những tham số nào trên validation?
3. Báo cáo WER/CER và latency như thế nào?
4. Vì sao phải ghi normalization và word segmentation?

<details>
<summary>Gợi ý tự đối chiếu</summary>

**Bài 1.**

- [a,a,blank,b,b,blank] → sau gộp [a,blank,b,blank] → [a,b].
- [a,blank,a,b,b] → sau gộp [a,blank,a,b] → [a,a,b].
- [blank,c,c,blank,c] → sau gộp [blank,c,blank,c] → [c,c].

**Bài 2.** \(U=3\), có một cặp lặp liền nhau nên \(R=1\); tối thiểu 4 frame. Path [l,l,a] collapse thành [l,a]. Một path ngắn nhất là [l,blank,l,a].

**Bài 3.** A có path đơn lẻ lớn nhất 0,35. Tổng path của B là \(3\times0,15=0,45\), lớn hơn A. Greedy chọn path tốt nhất có thể không chọn transcript có xác suất tổng lớn nhất.

**Bài 4.** Đóng góp blank vào prefix l là \((0,2+0,3)\times0,5=0,25\). Đóng góp non-blank vào l+c là \((0,2+0,3)\times0,4=0,20\). Cả path kết thúc blank và non-blank đều có thể mở rộng bằng ký hiệu khác cuối prefix.

**Bài 5.** Với \(\lambda=0,2\): A = -4,6; B = -4,7, nên A cao hơn. Với \(\lambda=1\): A = -7; B = -5,5, nên B cao hơn. LM weight thay đổi cân bằng giữa acoustic evidence và prior ngôn ngữ.

**Bài 6.** \(U=4\), \(R=1\), cần ít nhất 5 frame. 4 frame không đủ. Có thể do subsampling quá mạnh, input quá ngắn, sai input_lengths hoặc target có nhiều nhãn lặp.

**Bài 7.** Dấu cách là label văn bản bình thường, blank là ký hiệu CTC riêng. Decoder phải giữ dấu cách để LM biết ranh giới từ; nếu LM dùng BPE, cần mapping/segmentation từ character prefix sang subword hoặc một decoder hỗ trợ đơn vị đó.

**Bài 8.** Giữ acoustic checkpoint, audio, sample rate, label mapping, transcript normalization, test split và phần cứng. Tune beam width, LM weight, insertion bonus và lexicon trên validation. Báo WER/CER cùng latency median/p95 hoặc real-time factor; cố định word segmentation/Unicode normalization để tránh khác biệt do evaluator.

</details>

## 18. Checklist trước khi triển khai CTC decoder

- [ ] Blank ID được khai báo riêng và không xuất hiện trong transcript target.
- [ ] PAD ID không bị nhầm với blank ID.
- [ ] Collapse gộp ký hiệu lặp liền nhau trước khi loại blank.
- [ ] Các ký hiệu lặp cách nhau bởi blank được giữ thành hai ký hiệu.
- [ ] Input lengths là độ dài output sau encoder/subsampling.
- [ ] Mọi target thỏa điều kiện \(T\ge U+R\).
- [ ] Greedy được đo làm baseline trước khi thêm beam/LM.
- [ ] Prefix beam search lưu riêng blank và non-blank probabilities.
- [ ] Blank không được đưa vào language model.
- [ ] LM tokenizer, lexicon và CTC label units tương thích.
- [ ] LM weight, insertion bonus, beam width được tune trên validation.
- [ ] WER/CER dùng cùng Unicode normalization, word segmentation và punctuation policy.
- [ ] Đo latency, real-time factor và memory trên workload triển khai.
- [ ] Phân tích lỗi lặp ký hiệu, dấu cách, tên riêng và từ ngoài lexicon.

**Kết luận:** CTC chuyển phân phối nhãn theo frame thành transcript bằng cách cộng xác suất của các alignment cùng collapse về một chuỗi. Blank cho phép căn chỉnh linh hoạt và biểu diễn các ký hiệu lặp liền nhau. Greedy decoding nhanh nhưng chỉ chọn một path; prefix beam search gộp xác suất theo prefix và có thể kết hợp LM để tận dụng ngữ cảnh từ/câu. Một decoder tốt phải xử lý đúng blank, ký hiệu lặp, độ dài sau subsampling, tokenizer và các hệ số LM, đồng thời được đánh giá bằng WER/CER và latency trên cùng protocol.
