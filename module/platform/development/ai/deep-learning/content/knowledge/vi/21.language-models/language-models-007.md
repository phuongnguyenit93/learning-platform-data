# Greedy decoding, beam search, temperature, top-k và top-p sampling

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích cách mô hình ngôn ngữ tự hồi quy dự đoán token tiếp theo và vì sao decoding là một phần của hệ thống sinh văn bản.
2. Phân biệt greedy decoding, beam search và sampling theo cách chọn token, độ đa dạng, chi phí và trường hợp sử dụng.
3. Tính xác suất sau temperature scaling và giải thích tác động của nhiệt độ lên phân phối token.
4. Thực hiện top-k sampling và top-p (nucleus) sampling, hiểu cách lọc logits trước khi lấy mẫu.
5. Mô tả cách xử lý EOS, maximum output length, finished sequences và length penalty.
6. Dùng PyTorch triển khai greedy decoding, beam search ở mức minh họa và sampling với temperature/top-k/top-p.
7. Thiết kế đánh giá so sánh decoding công bằng bằng chất lượng, độ đa dạng, latency, token usage và khả năng tái lập.

Bài thuộc chương **Mô hình ngôn ngữ** của module **AI_DEEP_LEARNING**. Module tập trung thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu thông qua kết quả thực nghiệm. Với mô hình ngôn ngữ tự hồi quy, decoding quyết định cách biến phân phối xác suất trên token tiếp theo thành một chuỗi hoàn chỉnh. Cùng một checkpoint có thể tạo đầu ra rất khác nhau khi thay greedy, beam search, temperature, top-k hoặc top-p.

> **Ý chính:** Mô hình cung cấp phân phối xác suất có điều kiện; decoding là chính sách chọn hoặc lấy mẫu token từ phân phối đó. Greedy ưu tiên token có xác suất cao nhất tại mỗi bước, beam search duy trì nhiều giả thuyết, còn sampling tạo tính ngẫu nhiên có kiểm soát. Không có chiến lược nào tốt nhất cho mọi tác vụ.

## 1. Từ next-token prediction đến sinh chuỗi

Cho chuỗi token đã có:

\[
x_1,x_2,\ldots,x_{t-1}.
\]

Mô hình ngôn ngữ tự hồi quy dự đoán phân phối token tiếp theo:

\[
\boxed{
P(x_t\mid x_1,\ldots,x_{t-1}).
}
\]

Một chuỗi hoàn chỉnh được phân rã theo quy tắc chuỗi xác suất:

\[
P(x_{1:T})=\prod_{t=1}^{T}P(x_t\mid x_{<t}).
\]

Để sinh văn bản, hệ thống lặp các bước:

1. Đưa prompt và các token đã sinh vào mô hình.
2. Lấy logits của vị trí cuối.
3. Áp dụng các bộ lọc hoặc biến đổi phân phối theo decoding policy.
4. Chọn token tiếp theo bằng argmax hoặc sampling.
5. Nối token mới vào chuỗi và lặp cho đến EOS hoặc giới hạn độ dài.

Decoding không cập nhật trọng số mô hình. Nó là quy tắc suy luận dùng logits do checkpoint tạo ra.

### 1.1. Logits và softmax

Giả sử vocabulary có \(V\) token. Tại bước \(t\), mô hình trả logits:

\[
z_t=(z_{t,1},z_{t,2},\ldots,z_{t,V}).
\]

Softmax chuyển logits thành xác suất:

\[
\boxed{
p_i=\frac{\exp(z_i)}{\sum_{j=1}^{V}\exp(z_j)}.
}
\]

Token có logit cao thường có xác suất lớn hơn, nhưng chênh lệch logits và temperature ảnh hưởng độ tập trung của phân phối.

### 1.2. Ví dụ phân phối token

Giả sử tại một bước mô hình cho:

| Token ứng viên | Logit minh họa | Xác suất sau softmax |
|---|---:|---:|
| "hôm" | 3,0 | 0,55 |
| "ngày" | 2,0 | 0,20 |
| "bây" | 1,0 | 0,10 |
| "một" | 0,5 | 0,06 |
| token khác | — | 0,09 |

Greedy luôn chọn "hôm". Sampling có thể chọn "ngày", "bây" hoặc token khác theo xác suất. Temperature/top-k/top-p thay đổi phân phối trước khi sampling.

Các con số trên chỉ là ví dụ để minh họa, không phải kết quả benchmark của một mô hình cụ thể.

## 2. Greedy decoding

Greedy decoding chọn token có xác suất cao nhất tại mỗi bước:

\[
\boxed{
\hat{x}_t=\arg\max_{v\in\mathcal V}
P(v\mid\hat{x}_{<t},\text{prompt}).
}
\]

Token được chọn nối vào chuỗi và trở thành một phần ngữ cảnh cho bước tiếp theo.

### 2.1. Ví dụ

Giả sử các bước có lựa chọn cao nhất:

| Bước | Token có xác suất cao nhất | Token được chọn |
|---:|---|---|
| 1 | "Mô" | Mô |
| 2 | "hình" | hình |
| 3 | "đang" | đang |
| 4 | "học" | học |
| 5 | EOS | EOS |

Chuỗi sinh ra là "Mô hình đang học" rồi dừng.

### 2.2. Ưu điểm và hạn chế

**Ưu điểm**

- Đơn giản, dễ triển khai.
- Không cần lấy mẫu ngẫu nhiên.
- Thường có latency thấp hơn beam search có beam width lớn.
- Cùng prompt và checkpoint thường tạo kết quả xác định nếu không có thành phần ngẫu nhiên khác.

**Hạn chế**

- Chỉ tối ưu lựa chọn tại bước hiện tại.
- Không bảo đảm chuỗi có xác suất tổng lớn nhất.
- Một token chọn sớm có thể khiến các bước sau đi vào nhánh kém tốt.
- Đầu ra thường ít đa dạng; có thể lặp hoặc rơi vào cách diễn đạt phổ biến.

### 2.3. Greedy không phải maximum likelihood toàn chuỗi

Greedy chọn:

\[
\hat{x}_t=\arg\max_v P(v\mid\hat{x}_{<t},X)
\]

ở từng bước. Nhưng chuỗi tối ưu theo xác suất toàn cục là:

\[
\hat{X}=\arg\max_X\sum_t
\log P(x_t\mid x_{<t},\text{prompt}).
\]

Hai bài toán không tương đương vì một lựa chọn tốt nhất ở bước hiện tại có thể dẫn tới các token tiếp theo có xác suất thấp. Beam search giữ nhiều nhánh để giảm phần nào hạn chế này.

## 3. Beam search

Beam search duy trì tối đa \(K\) giả thuyết (hypotheses) tại mỗi bước thay vì chỉ giữ một chuỗi. Mỗi giả thuyết có:

- Chuỗi token đã sinh.
- Tổng log-probability tích lũy.
- Trạng thái finished nếu đã sinh EOS.

Ở bước tiếp theo, mở rộng mỗi giả thuyết với các token ứng viên, tính score mới rồi giữ lại \(K\) giả thuyết có score tốt nhất.

### 3.1. Cumulative log-probability

Với chuỗi giả thuyết \(Y=(y_1,\ldots,y_t)\):

\[
\boxed{
S(Y)=\sum_{i=1}^{t}
\log P(y_i\mid y_{<i},X).
}
\]

Dùng log xác suất tránh tích nhiều số nhỏ gây underflow. Vì xác suất không vượt quá 1, log-probability không dương; chuỗi dài thường tích lũy nhiều số âm hơn.

### 3.2. Beam width

- \(K=1\) gần với greedy decoding (nếu dùng cùng quy tắc score và EOS).
- \(K>1\) giữ nhiều nhánh.
- K lớn tăng khả năng giữ một nhánh tốt nhưng tăng compute, memory và latency.

Beam search là tìm kiếm xấp xỉ. Ngay cả beam width lớn cũng không bảo đảm tìm được chuỗi tối ưu toàn cục vì số chuỗi có thể tăng theo cấp số mũ và các nhánh bị loại không thể quay lại.

### 3.3. Ví dụ beam width 2

Giả sử bước đầu có:

| Token | Log-probability |
|---|---:|
| A | -0,2 |
| B | -0,3 |
| C | -1,1 |

Với beam width 2, giữ A và B. Ở bước sau:

| Prefix | Token tiếp theo | Log-probability mới | Tổng score |
|---|---|---:|---:|
| A | X | -1,0 | -1,2 |
| A | Y | -0,4 | -0,6 |
| B | X | -0,1 | -0,4 |
| B | Z | -0,8 | -1,1 |

Giữ hai nhánh có score cao nhất là B-X (-0,4) và A-Y (-0,6). Dù A có score tốt hơn ở bước đầu, nhánh B-X vượt lên sau khi mở rộng.

### 3.4. Length bias và length penalty

Vì log-probability là số không dương, chuỗi dài thường bị cộng thêm nhiều số âm. Beam search có thể ưu tiên chuỗi ngắn, đôi khi dừng EOS quá sớm.

Một dạng length normalization thường gặp:

\[
\boxed{
S_{\mathrm{norm}}(Y)=
\frac{S(Y)}
{\left(\frac{5+|Y|}{6}\right)^\alpha}.
}
\]

Trong đó:

- \(|Y|\): số token được tính theo quy ước decoding.
- \(\alpha\): hệ số length penalty.
- \(\alpha=0\): không chuẩn hóa theo độ dài.

Khi score log-probability âm, chia cho một hệ số lớn hơn 1 làm score bớt âm, có thể giúp giảm thiên lệch chuỗi ngắn. Nhưng alpha quá lớn có thể ưu tiên chuỗi dài. Cần ghi rõ có tính EOS/BOS hay không và dùng cùng quy ước giữa các lần so sánh.

### 3.5. Xử lý giả thuyết đã kết thúc

Khi một giả thuyết sinh EOS:

- Đánh dấu hypothesis là finished.
- Không tiếp tục nối token nội dung sau EOS.
- Giữ hypothesis trong tập ứng viên hoặc chuyển sang tập finished tùy thuật toán.
- Dừng khi đủ điều kiện early stopping hoặc đạt max length.

Không được xem PAD là EOS nếu tokenizer định nghĩa hai token khác nhau. Trong batch, các mẫu có thể kết thúc ở thời điểm khác nhau.

## 4. Temperature scaling

Temperature điều chỉnh độ sắc của phân phối softmax trước khi lấy mẫu:

\[
\boxed{
p_i(T)=
\frac{\exp(z_i/T)}
{\sum_j\exp(z_j/T)}.
}
\]

Trong đó \(T>0\) là temperature.

- \(T=1\): giữ nguyên softmax gốc.
- \(0<T<1\): phân phối sắc hơn, token có logit cao được tăng xác suất tương đối.
- \(T>1\): phân phối phẳng hơn, tăng cơ hội cho token ít phổ biến.
- \(T\rightarrow0^+\): phân phối tiến gần lựa chọn argmax (nếu logit lớn nhất duy nhất).

Temperature không thay đổi thứ tự logits khi \(T>0\), nhưng thay đổi độ chênh xác suất giữa các token.

### 4.1. Ví dụ

Cho logits \([2,1,0]\):

- \(T=1\): softmax xấp xỉ \([0,665;\ 0,245;\ 0,090]\).
- \(T=2\): softmax xấp xỉ \([0,506;\ 0,307;\ 0,186]\).
- \(T=0,5\): softmax xấp xỉ \([0,867;\ 0,117;\ 0,016]\).

Khi \(T=0,5\), lựa chọn đầu tiên áp đảo hơn. Khi \(T=2\), phân phối phân tán hơn.

### 4.2. Temperature không tự tạo nội dung tốt

Temperature cao có thể tăng tính đa dạng nhưng cũng tăng khả năng chọn token ít phù hợp, dẫn tới sai sự kiện, ngữ pháp kém hoặc lạc đề. Temperature thấp tạo đầu ra ổn định hơn nhưng có thể đơn điệu.

Không nên kết luận temperature cao luôn sáng tạo hơn theo nghĩa hữu ích; phải đo chất lượng, tính nhất quán và đa dạng trên tập prompt đại diện.

## 5. Top-k sampling

Top-k sampling chỉ giữ \(k\) token có xác suất cao nhất sau khi xét logits, đặt logits của các token còn lại thành âm vô cực, sau đó softmax lại và lấy mẫu:

1. Sắp xếp logits theo thứ tự giảm dần.
2. Giữ \(k\) token đầu.
3. Đặt logits ngoài top-k thành \(-\infty\).
4. Tính softmax trên tập còn lại.
5. Lấy mẫu một token từ phân phối đã chuẩn hóa.

### 5.1. Ví dụ

Phân phối gốc:

| Token | Xác suất |
|---|---:|
| A | 0,40 |
| B | 0,25 |
| C | 0,15 |
| D | 0,10 |
| E | 0,06 |
| Khác | 0,04 |

Với \(k=3\), chỉ A, B, C được giữ. Sau khi chuẩn hóa lại:

\[
P(A)=0,40/0,80=0,50,
\]

\[
P(B)=0,25/0,80=0,3125,\quad
P(C)=0,15/0,80=0,1875.
\]

Các token còn lại có xác suất 0.

### 5.2. Chọn k

- k nhỏ: tập ứng viên hẹp, đầu ra ít bất ngờ hơn nhưng có thể lặp hoặc thiếu đa dạng.
- k lớn: giữ nhiều lựa chọn, gần với sampling từ toàn vocabulary hơn.
- k=1: top-k sampling trở thành chọn token có xác suất cao nhất, tương tự greedy.

Top-k dùng số lượng token cố định, bất kể phân phối đang tập trung hay phẳng. Vì vậy, ở bước phân phối rất sắc có thể giữ một số token gần như không có xác suất; ở bước phân phối phẳng có thể loại bỏ nhiều lựa chọn có ý nghĩa.

## 6. Top-p (nucleus) sampling

Top-p sampling giữ tập nhỏ nhất các token có tổng xác suất tích lũy đạt hoặc vượt ngưỡng \(p\):

\[
\boxed{
\mathcal V_p=\min\left\{
\mathcal S:
\sum_{i\in\mathcal S}P(i)\ge p
\right\},
}
\]

trong đó các token được sắp theo xác suất giảm dần và \(\mathcal S\) là prefix của danh sách đã sắp xếp.

Quy trình:

1. Tính phân phối xác suất.
2. Sắp token theo xác suất giảm dần.
3. Tính cumulative probability.
4. Giữ các token cho đến khi tổng tích lũy đạt hoặc vượt p; phải giữ cả token làm tổng vượt ngưỡng.
5. Loại các token còn lại, chuẩn hóa lại và lấy mẫu.

### 6.1. Ví dụ

Với phân phối:

| Token | Xác suất | Tích lũy |
|---|---:|---:|
| A | 0,40 | 0,40 |
| B | 0,25 | 0,65 |
| C | 0,15 | 0,80 |
| D | 0,10 | 0,90 |
| E | 0,06 | 0,96 |
| Khác | 0,04 | 1,00 |

Nếu \(p=0,80\), giữ A, B, C. Nếu \(p=0,90\), giữ A, B, C, D. Token làm cumulative probability chạm/vượt p phải được giữ.

### 6.2. Top-p thích nghi theo độ phân tán

Khi phân phối rất tập trung, có thể chỉ cần vài token để đạt p. Khi phân phối phẳng, cần nhiều token hơn. Vì vậy top-p thay đổi số lượng ứng viên theo độ bất định của mô hình, trong khi top-k luôn giữ số lượng cố định.

### 6.3. Chọn p

- p thấp: tập ứng viên hẹp hơn, đầu ra thường ít đa dạng.
- p cao: giữ nhiều lựa chọn hơn, tăng tính đa dạng nhưng có thể tăng token kém phù hợp.
- p gần 1: gần với sampling trên toàn phân phối.

Ngưỡng phù hợp phụ thuộc mô hình, tokenizer, prompt và mục tiêu. Cần tune trên validation prompts và khóa cấu hình trước khi đánh giá test.

## 7. Kết hợp temperature, top-k và top-p

Các bộ điều khiển này tác động ở những bước khác nhau:

- Temperature thay đổi độ sắc của phân phối.
- Top-k giới hạn số ứng viên tối đa.
- Top-p giới hạn tập ứng viên theo tổng xác suất tích lũy.

Một pipeline phổ biến:

1. Chia logits cho temperature.
2. Áp dụng top-k và/hoặc top-p filter.
3. Softmax để tạo phân phối đã lọc.
4. Lấy mẫu token.

Vì temperature dương không đổi thứ tự logits, top-k giữ cùng thứ hạng nếu lọc trước hoặc sau chia nhiệt độ. Top-p phụ thuộc giá trị xác suất, nên thay temperature trước top-p có thể làm tập nucleus thay đổi.

Khi bật đồng thời top-k và top-p, top-k giới hạn số ứng viên tối đa; top-p tiếp tục lọc trong tập đó nếu được áp dụng sau. Thứ tự xử lý cần được ghi rõ trong cấu hình.

### 7.1. Bảng so sánh

| Chiến lược | Quy tắc | Tính xác định | Ảnh hưởng chính |
|---|---|---|---|
| Greedy | Chọn argmax | Thường xác định | Ưu tiên token tốt nhất cục bộ |
| Beam search | Giữ K chuỗi score cao | Thường xác định nếu tie-break cố định | Tìm kiếm nhiều nhánh, tăng compute |
| Temperature sampling | Lấy mẫu từ softmax(z/T) | Ngẫu nhiên | Điều chỉnh độ phân tán |
| Top-k | Lấy mẫu trong k token cao nhất | Ngẫu nhiên | Giới hạn số ứng viên |
| Top-p | Lấy mẫu trong nucleus đạt cumulative p | Ngẫu nhiên | Số ứng viên thay đổi theo phân phối |

### 7.2. Không gian sử dụng gợi ý

| Mục tiêu | Cách bắt đầu thử nghiệm |
|---|---|
| Trả lời ngắn, ổn định, ít biến thiên | Greedy hoặc temperature thấp |
| Sinh chuỗi có score cao trong tác vụ có cấu trúc | Beam search, tune length penalty |
| Sinh nội dung đa dạng | Temperature sampling kết hợp top-p hoặc top-k |
| Tạo nhiều phương án khác nhau | Sampling với seed khác nhau, đánh giá chất lượng và diversity |
| Tác vụ cần chính xác cao | Đánh giá kỹ factuality; không dựa riêng vào việc giảm temperature |

Đây là điểm bắt đầu để thử nghiệm, không phải quy tắc đảm bảo kết quả cho mọi mô hình.

## 8. EOS, maximum length và repetition

### 8.1. EOS

EOS báo hiệu mô hình đã kết thúc chuỗi. Decoder cần dừng khi:

- Token vừa chọn là EOS.
- Đã đạt max_new_tokens hoặc giới hạn độ dài.
- Một điều kiện dừng khác của ứng dụng được kích hoạt.

Trong batch, mỗi mẫu có thể kết thúc ở thời điểm khác nhau. Mẫu đã hoàn thành không nên tiếp tục sinh token nội dung, dù các mẫu khác vẫn đang chạy.

### 8.2. Max length

Giới hạn số token mới giúp:

- Tránh vòng lặp không dừng.
- Kiểm soát latency và chi phí.
- Bảo vệ giới hạn context window.

Phân biệt độ dài prompt với số token mới sinh. Nếu model context length là \(C\), prompt dài \(P\), số token mới không thể vượt \(C-P\) trong cấu hình không có cơ chế mở rộng context.

### 8.3. Repetition và các logit processors

Một số hệ thống áp dụng thêm:

- Repetition penalty.
- No-repeat n-gram constraint.
- Token suppression hoặc bad-word lists.
- Forced BOS/EOS hoặc stop sequences.

Đây là các logit processors/constraints bổ sung, không phải định nghĩa của greedy, beam, top-k hay top-p. Chúng có thể cải thiện một lỗi cụ thể nhưng cũng có thể làm câu thiếu tự nhiên hoặc ngăn token hợp lệ. Khi benchmark cần ghi tất cả processors đang bật.

## 9. PyTorch: greedy decoding

Ví dụ sau giả định model nhận input_ids và trả logits có shape \([B,T,V]\). Để đơn giản, chỉ lấy logits của vị trí cuối cùng.

~~~python
import torch


@torch.no_grad()
def greedy_decode(
    model,
    input_ids,
    eos_id,
    pad_id,
    max_new_tokens,
):
    model.eval()
    generated = input_ids
    batch_size = input_ids.size(0)
    finished = torch.zeros(
        batch_size, dtype=torch.bool, device=input_ids.device
    )

    for _ in range(max_new_tokens):
        logits = model(generated).logits[:, -1, :]  # [B, V]
        next_token = logits.argmax(dim=-1)          # [B]

        # Mẫu đã kết thúc không sinh thêm token nội dung.
        next_token = torch.where(
            finished,
            torch.full_like(next_token, pad_id),
            next_token,
        )
        generated = torch.cat(
            [generated, next_token.unsqueeze(1)], dim=1
        )
        finished = finished | next_token.eq(eos_id)

        if bool(finished.all()):
            break

    return generated
~~~

Đây là pseudocode gần với API của nhiều causal language models. Một số model cần attention_mask, position_ids hoặc cache. Trong production, nên dùng KV cache để tránh tính lại toàn bộ prefix ở mỗi bước.

## 10. PyTorch: temperature, top-k và top-p sampling

### 10.1. Hàm lọc logits

~~~python
import torch


def filter_top_k(logits, top_k):
    if top_k <= 0:
        return logits
    top_k = min(top_k, logits.size(-1))
    top_values, top_indices = torch.topk(logits, top_k, dim=-1)
    filtered = torch.full_like(logits, float("-inf"))
    return filtered.scatter(dim=-1, index=top_indices, src=top_values)


def filter_top_p(logits, top_p, min_tokens_to_keep=1):
    if not (0.0 < top_p <= 1.0):
        raise ValueError("top_p phải nằm trong (0, 1]")

    sorted_logits, sorted_indices = torch.sort(
        logits, descending=True, dim=-1
    )
    sorted_probs = torch.softmax(sorted_logits, dim=-1)
    cumulative_probs = sorted_probs.cumsum(dim=-1)

    # Loại token sau khi cumulative probability đã đạt ngưỡng.
    sorted_remove = cumulative_probs >= top_p
    # Dịch mask sang phải để giữ token đầu tiên làm cumulative đạt/vượt ngưỡng.
    sorted_remove[..., 1:] = sorted_remove[..., :-1].clone()
    sorted_remove[..., 0] = False

    if min_tokens_to_keep > 1:
        sorted_remove[..., :min_tokens_to_keep] = False

    remove = torch.zeros_like(sorted_remove).scatter(
        dim=-1, index=sorted_indices, src=sorted_remove
    )
    return logits.masked_fill(remove, float("-inf"))


def sample_next_token(
    logits,
    temperature=1.0,
    top_k=0,
    top_p=1.0,
):
    if temperature <= 0:
        raise ValueError("temperature phải lớn hơn 0")

    scores = logits / temperature
    scores = filter_top_k(scores, top_k)
    scores = filter_top_p(scores, top_p)

    probs = torch.softmax(scores, dim=-1)
    return torch.multinomial(probs, num_samples=1).squeeze(-1)
~~~

Trong hàm top-p, phép dịch mask bảo đảm token đầu tiên khiến cumulative probability vượt ngưỡng vẫn được giữ. Nếu top-k và top-p cùng bật, top-k được áp dụng trước trong ví dụ này. Đây là một quy ước triển khai; khi dùng thư viện khác cần kiểm tra đúng thứ tự filter và minimum tokens.

### 10.2. Sinh token lặp

~~~python
@torch.no_grad()
def sample_decode(
    model,
    input_ids,
    eos_id,
    pad_id,
    max_new_tokens,
    temperature=1.0,
    top_k=0,
    top_p=1.0,
):
    model.eval()
    generated = input_ids
    batch_size = input_ids.size(0)
    finished = torch.zeros(
        batch_size, dtype=torch.bool, device=input_ids.device
    )

    for _ in range(max_new_tokens):
        logits = model(generated).logits[:, -1, :]
        next_token = sample_next_token(
            logits,
            temperature=temperature,
            top_k=top_k,
            top_p=top_p,
        )
        next_token = torch.where(
            finished,
            torch.full_like(next_token, pad_id),
            next_token,
        )
        generated = torch.cat(
            [generated, next_token.unsqueeze(1)], dim=1
        )
        finished = finished | next_token.eq(eos_id)
        if bool(finished.all()):
            break

    return generated
~~~

Trong batch sampling, ví dụ trên lấy mẫu riêng cho từng hàng của phân phối logits. Với mẫu đã finished, token EOS được thêm để giữ tensor batch hình chữ nhật; khi decode văn bản, cần cắt tại EOS đầu tiên. Để tái lập, cố định random seed và ghi rõ sampling configuration.

## 11. PyTorch: beam search minh họa

Beam search thực tế cần quản lý cache, finished hypotheses, batch và length penalty. Ví dụ dưới đây trình bày logic cho **một prompt** và model có API trả logits từ toàn bộ input_ids:

~~~python
import math
import torch


@torch.no_grad()
def beam_search_one(
    model,
    input_ids,
    eos_id,
    beam_width=4,
    max_new_tokens=64,
    length_penalty_alpha=0.0,
):
    model.eval()
    beams = [(input_ids[0].tolist(), 0.0, False)]

    def normalized_score(log_prob, generated_length):
        penalty = ((5.0 + generated_length) / 6.0) ** length_penalty_alpha
        return log_prob / penalty

    for _ in range(max_new_tokens):
        candidates = []
        all_finished = True

        for tokens, score, finished in beams:
            if finished:
                candidates.append((tokens, score, True))
                continue

            all_finished = False
            current = torch.tensor(
                [tokens], dtype=torch.long, device=input_ids.device
            )
            logits = model(current).logits[:, -1, :]
            log_probs = torch.log_softmax(logits, dim=-1)
            candidate_count = min(beam_width, log_probs.size(-1))
            values, indices = torch.topk(
                log_probs, candidate_count, dim=-1
            )

            for value, token_id in zip(
                values[0].tolist(), indices[0].tolist()
            ):
                new_tokens = tokens + [token_id]
                candidates.append((
                    new_tokens,
                    score + value,
                    token_id == eos_id,
                ))

        if all_finished:
            break

        candidates.sort(
            key=lambda item: normalized_score(
                item[1], max(1, len(item[0]) - input_ids.size(1))
            ),
            reverse=True,
        )
        beams = candidates[:beam_width]

        if all(item[2] for item in beams):
            break

    best = max(
        beams,
        key=lambda item: normalized_score(
            item[1], max(1, len(item[0]) - input_ids.size(1))
        ),
    )
    return torch.tensor(
        [best[0]], dtype=torch.long, device=input_ids.device
    )
~~~

Đây là minh họa thuật toán, không phải implementation tối ưu hoặc tương thích trực tiếp với mọi model API. Nó chưa dùng KV cache, chưa tách finished pool riêng và tính length penalty trên số token mới theo một quy ước đơn giản. Trong ứng dụng thực tế cần xử lý đúng EOS, prompt length, early stopping, duplicate hypotheses, cache reorder và batching.

## 12. Chọn decoding theo tác vụ

### 12.1. Tác vụ có đầu ra tương đối xác định

Với phân loại dạng sinh nhãn, trích xuất theo schema hoặc chuyển đổi có cấu trúc, ưu tiên độ ổn định và kiểm soát đầu ra. Có thể bắt đầu với greedy hoặc constrained decoding, sau đó kiểm tra lỗi định dạng và factuality.

Beam search hữu ích khi chuỗi có cấu trúc và tổng log-probability là một tiêu chí tìm kiếm phù hợp. Tuy nhiên, beam search cũng có thể tạo câu chung chung hoặc length bias nếu objective không khớp metric.

### 12.2. Tác vụ sáng tạo hoặc hội thoại

Sampling thường phù hợp khi cần nhiều cách diễn đạt. Temperature và top-p/top-k điều khiển mức đa dạng. Nên đánh giá nhiều seed và nhiều prompt để tránh kết luận dựa trên một lần sinh.

### 12.3. Tác vụ cần factuality

Giảm temperature có thể làm đầu ra ổn định hơn nhưng không bảo đảm sự kiện đúng. Cần thêm retrieval/grounding, kiểm tra nguồn, constrained output hoặc quy trình xác minh theo domain. Đánh giá factuality độc lập với fluency và diversity.

## 13. Đánh giá chất lượng decoding

Một chiến lược decoding có thể ảnh hưởng nhiều chiều:

| Khía cạnh | Cách đo hoặc kiểm tra |
|---|---|
| Chất lượng nội dung | Metric theo tác vụ, đánh giá người, độ đúng sự kiện |
| Độ trôi chảy | Human rating hoặc metric phù hợp ngôn ngữ |
| Độ đa dạng | Distinct-n, self-BLEU hoặc semantic diversity trên nhiều mẫu |
| Tính nhất quán | Tỷ lệ mâu thuẫn/lặp, adherence với prompt và constraints |
| Độ dài | Số token mới, tỷ lệ EOS sớm, tỷ lệ chạm max length |
| Tốc độ | Latency median/p95, tokens/second, time-to-first-token |
| Chi phí | Số token sinh, compute, memory/KV cache |
| Tái lập | Seed, checkpoint, tokenizer, decoding parameters |

Không có một metric duy nhất mô tả đầy đủ chất lượng sinh. Distinct-n cao có thể do sinh nội dung đa dạng nhưng vô nghĩa; BLEU/ROUGE cao không đảm bảo factuality; human evaluation cần rubric và người chấm phù hợp.

### 13.1. Perplexity và decoding

Perplexity đánh giá khả năng mô hình dự đoán token trong dữ liệu tham chiếu:

\[
\operatorname{PPL}=
\exp\left(
-\frac{1}{N}\sum_{t=1}^{N}
\log P(x_t\mid x_{<t})
\right).
\]

PPL thường được tính từ logits gốc của mô hình trên token đúng, không phải từ chuỗi đã được sinh bởi top-k/top-p. Vì vậy PPL là metric mô hình ngôn ngữ, không trực tiếp đo chiến lược decoding nào tạo đầu ra hữu ích hơn.

## 14. Thiết kế thí nghiệm so sánh decoding

Để so sánh greedy, beam và sampling:

1. Dùng cùng checkpoint, tokenizer, prompt set và preprocessing.
2. Khóa max_new_tokens, EOS/stopping rules và các logit processors chung.
3. Với beam, ghi beam width, length penalty và early stopping.
4. Với sampling, ghi temperature, top-k, top-p, seed và số lần sinh mỗi prompt.
5. Đo chất lượng bằng metric theo tác vụ và đánh giá người khi cần.
6. Đo latency, throughput, số token đầu ra và peak memory trên cùng phần cứng.
7. Báo trung bình và độ phân tán qua prompt/seed, không chỉ chọn mẫu tốt nhất.

### 14.1. Ví dụ bảng thí nghiệm

| Run | Strategy | Parameters | Chất lượng | Diversity | Latency | Tokens/output |
|---|---|---|---:|---:|---:|---:|
| A | Greedy | argmax | đo thực tế | đo thực tế | đo thực tế | đo thực tế |
| B | Beam | width, alpha | đo thực tế | đo thực tế | đo thực tế | đo thực tế |
| C | Sampling | T, top-k, top-p | đo thực tế | đo thực tế | đo thực tế | đo thực tế |

Không điền số giả định vào báo cáo kết quả. Cần lưu prompt IDs, checkpoint hash, tokenizer version, decoding config và seed để có thể tái lập.

### 14.2. Ablation

Có thể thay từng yếu tố:

- Greedy so với beam width 2/4/8.
- Beam length penalty alpha.
- Temperature 0,7/1,0/1,3.
- Top-k 20/50/100.
- Top-p 0,8/0,9/0,95.
- Temperature cố định so với top-p cố định.

Đây chỉ là các mức minh họa để lập kế hoạch; dải phù hợp phụ thuộc model và tác vụ. Không thay nhiều thông số cùng lúc nếu mục tiêu là xác định yếu tố nào gây thay đổi.

## 15. Lỗi thường gặp khi triển khai

| Lỗi | Hậu quả | Cách kiểm tra |
|---|---|---|
| Lấy argmax trước khi áp dụng temperature/top-k/top-p | Sampling bị biến thành lựa chọn xác định. | Filter logits trước softmax và multinomial. |
| Dùng temperature bằng 0 trong phép chia | Chia cho 0 hoặc NaN. | Dùng greedy cho argmax hoặc temperature dương. |
| Top-p loại token làm cumulative vừa vượt ngưỡng | Nucleus nhỏ hơn dự kiến. | Dịch mask để giữ token vượt ngưỡng. |
| Không chuẩn hóa lại sau lọc | Tổng xác suất không bằng 1 hoặc sampling lỗi. | Softmax lại filtered logits. |
| Nhầm top-k với top-p | Số ứng viên không phản ứng đúng độ phẳng phân phối. | Kiểm tra số token giữ lại ở các bước khác nhau. |
| Không dừng ở EOS | Chuỗi có token thừa sau kết thúc. | Theo dõi vị trí EOS và cắt output đúng. |
| Dùng PAD thay EOS | Dừng sai hoặc sinh PAD như nội dung. | Kiểm tra special token IDs. |
| Beam search không xử lý length bias | Ưu tiên chuỗi ngắn hoặc dài bất thường. | Ghi và ablate length penalty. |
| So sánh beam với sampling bằng số lần sinh khác nhau | Chi phí và diversity không công bằng. | Khóa workload và báo số mẫu. |
| Chỉ báo một mẫu sinh đẹp | Kết quả bị selection bias. | Báo nhiều prompt/seed và metric tổng hợp. |
| Đo latency không warm-up/sync | Số đo nhiễu hoặc chỉ phản ánh CPU launch. | Warm-up, đồng bộ và đo end-to-end. |

## 16. Bài tập tự kiểm tra

### Bài 1 — Greedy và xác suất toàn chuỗi

Ở bước đầu, token A có xác suất 0,6 và B có xác suất 0,4. Nếu chọn A, xác suất token tiếp theo X là 0,2; nếu chọn B, xác suất token Y là 0,9.

1. Greedy chọn nhánh nào ở bước đầu?
2. Xác suất hai chuỗi A-X và B-Y là bao nhiêu?
3. Ví dụ này cho thấy hạn chế gì của greedy?

### Bài 2 — Beam width

Một beam search có beam width 3.

1. Tối đa có bao nhiêu giả thuyết được giữ sau mỗi bước?
2. Beam width tăng từ 3 lên 6 có thể ảnh hưởng compute và memory thế nào?
3. Vì sao beam width 6 không bảo đảm tìm được chuỗi tối ưu toàn cục?

### Bài 3 — Temperature

Cho logits \([2,1,0]\).

1. Temperature thấp hơn 1 ảnh hưởng phân phối ra sao?
2. Temperature lớn hơn 1 ảnh hưởng thế nào?
3. Thứ tự token theo xác suất có đổi khi temperature dương không?

### Bài 4 — Top-k

Phân phối có xác suất A=0,5; B=0,2; C=0,15; D=0,1; E=0,05.

1. Với k=2, token nào được giữ?
2. Tính phân phối sau khi chuẩn hóa lại.
3. k=1 tương đương chiến lược nào?

### Bài 5 — Top-p

Phân phối có A=0,4; B=0,25; C=0,15; D=0,1; E=0,06; khác=0,04.

1. Với p=0,8, tập nucleus gồm những token nào?
2. Với p=0,9, tập nucleus gồm những token nào?
3. Vì sao top-p có số token giữ lại thay đổi theo timestep?

### Bài 6 — EOS và maximum length

Một batch có ba mẫu. Mẫu thứ nhất sinh EOS ở token mới thứ 2, mẫu thứ hai ở token thứ 5, mẫu thứ ba không sinh EOS trước max_new_tokens=8.

1. Số token mới tối đa được sinh cho mỗi mẫu?
2. Mẫu nào cần dừng do EOS, mẫu nào dừng do giới hạn?
3. Khi ghép kết quả thành tensor batch, cần xử lý các mẫu kết thúc sớm thế nào?

### Bài 7 — Chọn decoding theo tác vụ

Chọn chiến lược bắt đầu cho:

1. Sinh nhãn có cấu trúc từ một danh sách cố định.
2. Tạo nhiều ý tưởng quảng cáo khác nhau.
3. Dịch câu với yêu cầu đầu ra ổn định.
4. Sinh câu trả lời hội thoại có nhiều cách diễn đạt.

Giải thích lựa chọn và nêu ít nhất một metric cần đo cho mỗi tác vụ.

### Bài 8 — Thiết kế benchmark

Bạn cần so sánh greedy, beam width 4 và top-p sampling cho một mô hình ngôn ngữ.

1. Những yếu tố nào cần giữ cố định?
2. Những thông số decoding nào cần ghi?
3. Đề xuất ít nhất năm metric chất lượng/hiệu năng.
4. Vì sao không thể dùng PPL để kết luận top-p tạo văn bản tốt hơn greedy?

<details>
<summary>Gợi ý tự đối chiếu</summary>

**Bài 1.** Greedy chọn A vì 0,6 lớn hơn 0,4. Xác suất A-X là \(0,6\times0,2=0,12\); B-Y là \(0,4\times0,9=0,36\). Nhánh có xác suất token đầu cao nhất không nhất thiết tạo chuỗi có xác suất tổng cao nhất.

**Bài 2.** Tối đa 3 giả thuyết. Beam 6 thường tăng số lần mở rộng, bộ nhớ và latency. Beam vẫn là tìm kiếm bị cắt tỉa; nhánh tốt toàn cục có thể đã bị loại ở bước trước.

**Bài 3.** Temperature thấp làm phân phối sắc hơn, xác suất tập trung vào logit lớn; temperature cao làm phân phối phẳng hơn. Với T dương, phép chia logits cho T giữ nguyên thứ tự logits và thứ tự xác suất sau softmax.

**Bài 4.** Giữ A và B. Chuẩn hóa lại: A \(=0,5/0,7\approx0,7143\); B \(=0,2/0,7\approx0,2857\). k=1 tương đương chọn argmax/greedy.

**Bài 5.** p=0,8 giữ A, B, C vì cumulative đạt đúng 0,8. p=0,9 giữ A, B, C, D. Phân phối thay đổi theo timestep nên số token cần để đạt cùng ngưỡng xác suất cũng thay đổi.

**Bài 6.** Mẫu 1 dừng sau 2 token mới do EOS; mẫu 2 dừng sau 5 do EOS; mẫu 3 sinh tối đa 8 token rồi dừng do max length. Khi ghép batch có thể padding phần sau EOS bằng PAD và giữ độ dài thật/finished mask; khi decode phải cắt tại EOS.

**Bài 7.** Nhãn cố định: greedy hoặc constrained decoding, đo exact match/valid schema. Ý tưởng quảng cáo: sampling, đo diversity và human preference. Dịch ổn định: beam hoặc greedy, đo BLEU/chrF và adequacy/human evaluation. Hội thoại: sampling có kiểm soát, đo relevance, factuality, diversity và safety theo rubric.

**Bài 8.** Giữ checkpoint, tokenizer, prompt/test set, preprocessing, max length, stop rules, phần cứng và logit processors chung. Ghi beam width/alpha hoặc temperature/top-p/seed. Đo task metric, factuality, diversity, length, latency p95, tokens/s, time-to-first-token và memory. PPL đo xác suất token tham chiếu từ mô hình, không đánh giá trực tiếp chuỗi sinh ra hay policy chọn token.

</details>

## 17. Checklist trước khi chọn decoding policy

- [ ] Đã xác định mục tiêu: ổn định, tìm chuỗi score cao, đa dạng hay tuân thủ cấu trúc.
- [ ] Đã ghi rõ checkpoint, tokenizer và vocabulary version.
- [ ] Greedy/beam/sampling được chọn theo mục tiêu tác vụ.
- [ ] Temperature lớn hơn 0 nếu dùng sampling.
- [ ] Top-k và top-p được áp dụng trên logits trước softmax và sampling.
- [ ] Top-p giữ token làm cumulative probability chạm/vượt ngưỡng.
- [ ] EOS, PAD, stop sequence và max_new_tokens được xử lý đúng.
- [ ] Beam search ghi beam width, score, length penalty và early stopping.
- [ ] Sampling ghi temperature, top-k, top-p, seed và số lần sinh.
- [ ] Đã đánh giá chất lượng, diversity, độ dài và latency trên prompt đại diện.
- [ ] Đã phân biệt PPL của mô hình với metric chất lượng chuỗi sinh.
- [ ] Benchmark giữ cùng checkpoint, dữ liệu, phần cứng và điều kiện đo.

**Kết luận:** Greedy, beam search và sampling là các chính sách khác nhau để biến next-token distribution thành chuỗi. Temperature điều chỉnh độ sắc của phân phối; top-k giới hạn số ứng viên; top-p giữ tập token nhỏ nhất đạt ngưỡng xác suất tích lũy. Chất lượng cuối cùng phụ thuộc cả mô hình, prompt, EOS/length rules và decoding configuration. Hãy lựa chọn bằng thí nghiệm có kiểm soát, đo đồng thời chất lượng, đa dạng, latency và chi phí thay vì dựa vào một mẫu đầu ra.
