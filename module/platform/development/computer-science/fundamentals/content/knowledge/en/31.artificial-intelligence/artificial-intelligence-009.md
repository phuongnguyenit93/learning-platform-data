# Tính xác suất, độ bất định và giới hạn của đầu ra do mô hình tạo

Một hệ thống trí tuệ nhân tạo có thể trả lời cùng một câu hỏi theo nhiều cách, đưa ra nhãn dự đoán với điểm số rất cao nhưng vẫn sai, hoặc tạo một lời giải thích trôi chảy mà thiếu căn cứ. Muốn sử dụng AI đúng cách, cần phân biệt **mô hình gán xác suất cho kết quả**, **mức độ bất định về điều chưa biết** và **độ tin cậy thực tế của thông tin được tạo ra**.

Trong nền tảng khoa học máy tính, đây là sự kết hợp giữa biểu diễn thông tin, xác suất, logic, thuật toán và kiểm thử phần mềm. Ta cần hiểu một số được tính như thế nào, nó có ý nghĩa gì, giới hạn đo lường nằm ở đâu và một chương trình nên xử lý ra sao khi mô hình không chắc chắn.

**Mục tiêu sau bài học:** giải thích xác suất dự đoán và xác suất có điều kiện; nhận biết các nguồn bất định; phân biệt xác suất token với xác suất câu trả lời đúng; hiểu hiệu chuẩn xác suất; phân tích ảnh hưởng của temperature, top-k và top-p; thiết kế cách đánh giá, kiểm chứng và xử lý đầu ra AI an toàn hơn.

## 1. Ba câu hỏi phải tách biệt

Giả sử một mô hình nhìn vào nhật ký của máy chủ và xuất thông báo:

> “Khả năng dịch vụ gặp sự cố trong 10 phút tới: 0,87.”

Số `0{,}87` chỉ hữu ích khi biết rõ nó biểu thị điều gì và được kiểm chứng thế nào:

1. **Xác suất của sự kiện nào?** “Sự cố” được định nghĩa là tỷ lệ lỗi vượt ngưỡng, dịch vụ ngừng đáp ứng hay một điều kiện khác?
2. **Mô hình ước lượng dựa trên thông tin nào?** Dữ liệu đầu vào có hợp lệ, đủ mới và tương tự dữ liệu dùng để huấn luyện không?
3. **Xác suất có đáng tin không?** Trên nhiều tình huống mà mô hình dự đoán khoảng 0,87, sự cố có thực sự xảy ra với tần suất gần 87% hay không?

Với mô hình tạo văn bản, sự khác biệt còn lớn hơn:

| Câu hỏi | Ví dụ | Không nên suy luận |
|---|---|---|
**Mô hình có ưu tiên đầu ra này không?** | Mô hình gán xác suất cao cho từ tiếp theo “Hà” trong một ngữ cảnh | Từ đó nhất định đúng về mặt sự thật |
**Mô hình có chắc về phân loại không?** | Xác suất lớp “lỗi” là 0,95 | Trong 100 lần dự đoán 0,95 thì chắc chắn đúng đúng 95 lần |
**Câu trả lời có cơ sở không?** | Trợ lý nêu tên một API và một tham số | API và tham số đó tồn tại trong phiên bản phần mềm hiện tại |
**Quyết định có đáng thực hiện không?** | Mô hình đề xuất khởi động lại máy chủ | Đề xuất an toàn và phù hợp với ngữ cảnh hệ thống |

Điểm mấu chốt: **xác suất là thuộc tính của mô hình cùng giả định và dữ liệu của nó; độ đúng của khẳng định thực tế cần được kiểm chứng bằng bằng chứng phù hợp**.

## 2. Nền tảng xác suất: Biểu diễn điều chưa chắc chắn

### 2.1. Biến cố, xác suất và phân phối

**Biến cố** (*event*) là điều có thể xảy ra hoặc không xảy ra, chẳng hạn “một yêu cầu API trả về mã lỗi 500”. Xác suất `P(A)` của biến cố `A` nằm trong khoảng từ 0 đến 1:

\[
0 \leq P(A) \leq 1.
\]

`P(A)=0` diễn tả điều được mô hình xác suất coi là không xảy ra; `P(A)=1` là điều chắc chắn trong mô hình đó. Một xác suất như `P(A)=0{,}8` không nói rằng một sự kiện đơn lẻ sẽ xảy ra “80%”; nó mô tả mức độ xảy ra trong các trường hợp tương ứng với giả định đang dùng.

Một **phân phối xác suất** gán xác suất cho nhiều kết quả có thể có. Với các lớp loại trừ lẫn nhau và bao phủ tất cả khả năng:

\[
P(y_1\mid x)+P(y_2\mid x)+\cdots+P(y_k\mid x)=1.
\]

Ví dụ, với một yêu cầu hỗ trợ kỹ thuật, bộ phân loại ước lượng:

| Nhãn | Xác suất dự đoán |
|---|---:|
| Lỗi kết nối | 0,55 |
| Lỗi xác thực | 0,30 |
| Lỗi cấu hình | 0,15 |

Các số cộng lại bằng 1, nhưng đây **chỉ là phân phối mô hình dự đoán cho ba lớp đã định nghĩa**. Nếu dữ liệu thực tế chứa lỗi mà tập nhãn bỏ sót, phép chuẩn hóa vẫn có thể ép mô hình chọn một trong ba lớp; nó không tự phát hiện rằng “không có lớp nào phù hợp”.

### 2.2. Xác suất có điều kiện

AI hiếm khi dự đoán khi không có ngữ cảnh. Ký hiệu `P(A\mid B)` nghĩa là xác suất của `A` khi đã biết điều kiện `B`:

\[
P(A\mid B)=\frac{P(A\cap B)}{P(B)}
\qquad \text{khi }P(B)>0.
\]

Ví dụ, `P(\text{sự cố}\mid\text{CPU cao, lỗi tăng})` có thể khác đáng kể `P(\text{sự cố})` trên toàn hệ thống. Dữ liệu bổ sung làm thay đổi điều kiện, vì vậy hai dự đoán tạo ra từ hai ngữ cảnh khác nhau không nhất thiết so sánh trực tiếp được.

**Định lý Bayes** giúp đảo điều kiện:

\[
P(A\mid B)=\frac{P(B\mid A)P(A)}{P(B)}.
\]

Khi `B` có thể xảy ra cả nếu `A` xảy ra và không xảy ra:

\[
P(A\mid B)=
\frac{P(B\mid A)P(A)}
{P(B\mid A)P(A)+P(B\mid \neg A)P(\neg A)}.
\]

#### Ví dụ: Cảnh báo có độ nhạy cao vẫn có thể sai nhiều

Giả sử trong các khoảng giám sát độc lập:

- Sự cố thật sự xảy ra ở 1% khoảng: `P(A)=0{,}01`.
- Khi có sự cố, bộ cảnh báo phát hiện 90%: `P(B\mid A)=0{,}90`.
- Khi không có sự cố, bộ cảnh báo vẫn báo nhầm 5%: `P(B\mid\neg A)=0{,}05`.

Khi cảnh báo xuất hiện:

\[
\begin{aligned}
P(A\mid B)
&=\frac{0{,}90\times0{,}01}
{0{,}90\times0{,}01+0{,}05\times0{,}99}\\
&=\frac{0{,}009}{0{,}0585}
\approx0{,}154.
\end{aligned}
\]

Vậy xác suất thật sự có sự cố **khi có cảnh báo** chỉ khoảng **15,4%** trong ví dụ này. Đây là tác động của **tỷ lệ nền** (*base rate*): khi biến cố hiếm, ngay cả bộ phát hiện khá nhạy cũng có thể tạo ra nhiều cảnh báo sai. Các số trên được đặt để minh họa, không đại diện cho hệ thống thật.

## 3. Mô hình tạo ra xác suất bằng cách nào?

### 3.1. Điểm số, logit và softmax

Nhiều bộ phân loại không sinh trực tiếp xác suất; chúng tính các **điểm số chưa chuẩn hóa** (*logits*) `z_1,\ldots,z_k`. Hàm **softmax** chuyển điểm số thành phân phối:

\[
p_i=\frac{e^{z_i}}{\sum_{j=1}^{k}e^{z_j}}.
\]

Ví dụ với ba logit `[2,1,0]`, kết quả gần đúng là `[0{,}665;\ 0{,}245;\ 0{,}090]`. Xác suất cao nhất là 0,665 vì điểm số thứ nhất lớn nhất **tương đối so với các điểm số còn lại**.

Một chương trình Python đơn giản:

```python
import math

def softmax(logits):
    # Trừ giá trị lớn nhất để tránh tràn số khi lấy exp.
    offset = max(logits)
    weights = [math.exp(value - offset) for value in logits]
    total = sum(weights)
    return [value / total for value in weights]

probs = softmax([2.0, 1.0, 0.0])
print([round(p, 3) for p in probs])  # [0.665, 0.245, 0.09]
print(round(sum(probs), 8))           # 1.0
```

Với bài toán nhị phân, một số mô hình dùng hàm **sigmoid**:

\[
\sigma(z)=\frac{1}{1+e^{-z}},
\]

để chuyển một logit thành xác suất dự đoán cho lớp dương. Tuy nhiên, **đầu ra nằm trong khoảng 0–1 không tự động có nghĩa là xác suất đã được hiệu chuẩn tốt**. Quá trình học, dữ liệu và cách kiểm tra quyết định số đó đáng tin đến mức nào.

### 3.2. Các số xác suất do mô hình dự đoán không phải chân lý

Giả sử một mô hình dự đoán xác suất gửi sai yêu cầu là 0,99. Nó vẫn có thể sai nếu:

- Mô hình học từ log có lỗi nhãn, hoặc những ví dụ không đại diện cho trường hợp đang xét.
- Dữ liệu khi chạy khác dữ liệu khi huấn luyện.
- Đặc trưng quan trọng bị thiếu hoặc quá cũ.
- Tập nhãn không có đáp án đúng.
- Mô hình quá khớp với dữ liệu hoặc bị lệch do cách chọn mẫu.

Khi thiết kế hệ thống, cần lưu riêng **nhãn dự đoán**, **điểm tin cậy**, **thời điểm dự đoán**, **phiên bản mô hình** và dữ liệu/đặc trưng đã dùng nếu phù hợp. Nhờ đó, ta có thể điều tra khi dự đoán không đúng.

## 4. Độ bất định đến từ đâu?

Trong học máy, **độ bất định** (*uncertainty*) mô tả phần thông tin chưa được xác định chắc chắn. Có hai khái niệm phổ biến:

| Loại | Bản chất | Ví dụ | Có thể giảm bằng cách nào? |
|---|---|---|---|
| **Aleatoric uncertainty** — bất định vốn có của quan sát | Kết quả chứa yếu tố ngẫu nhiên, nhiễu hoặc nhập nhằng ngay cả khi đã biết các đặc trưng hiện có | Hai yêu cầu gần giống nhau nhưng thời gian phản hồi khác do tải mạng | Đo/thu thập thêm biến liên quan nếu có; phần ngẫu nhiên thực sự có thể không loại bỏ hết |
| **Epistemic uncertainty** — bất định do thiếu hiểu biết | Mô hình chưa có đủ bằng chứng hoặc học chưa đủ để xác định quy luật | Chưa từng thấy loại thông báo lỗi mới từ phiên bản hệ điều hành vừa cập nhật | Bổ sung dữ liệu đại diện, cải thiện mô hình và kiểm chứng |

Sự phân biệt này có ích nhưng **không phải mọi chỉ số đầu ra đều tách được hai loại bất định**. Ví dụ, softmax đơn lẻ thường không cho biết chính xác phần nào là nhiễu dữ liệu và phần nào là do mô hình thiếu kinh nghiệm.

Ngoài ra, cần đặc biệt chú ý **thay đổi phân phối** (*distribution shift*) và **đầu vào ngoài phân phối huấn luyện** (*out-of-distribution — OOD*). Nếu mô hình được học từ yêu cầu API phiên bản cũ, một lỗi của phiên bản hoàn toàn mới có thể khiến xác suất dự đoán trở nên kém tin cậy. Một số mạng nơ-ron vẫn cho xác suất softmax rất cao trên đầu vào lạ; do đó **xác suất cao không chứng minh đầu vào quen thuộc**.

### 4.1. Độ bất định của dữ liệu khác với sự ngẫu nhiên khi sinh

Một mô hình ngôn ngữ có thể tạo hai câu trả lời khác nhau từ cùng một câu hỏi khi dùng chiến lược lấy mẫu ngẫu nhiên. Đó là **biến thiên của cơ chế sinh đầu ra**. Nó không trực tiếp nói rằng vấn đề thực tế có hai đáp án đúng hoặc dữ liệu tự nhiên có hai khả năng. Ngược lại, mô hình có thể luôn tạo cùng một câu sai khi dùng cơ chế sinh tất định.

Vì vậy, cần phân biệt:

1. **Bất định về thế giới thực:** sự kiện hoặc nhãn chưa xác định đầy đủ.
2. **Bất định của mô hình:** mô hình chưa đủ bằng chứng để suy ra kết quả.
3. **Ngẫu nhiên khi giải mã:** chương trình chọn ngẫu nhiên giữa các token/phương án đã được mô hình gán điểm.

## 5. Đo mức độ bất định và giới hạn của phép đo

### 5.1. Entropy của một phân phối

Với phân phối rời rạc `p_1,\ldots,p_k`, **entropy Shannon** là:

\[
H(p)=-\sum_{i=1}^{k}p_i\log_2 p_i,
\]

trong đó quy ước `0\log_2 0=0`. Đơn vị là **bit** khi dùng logarit cơ số 2.

- Với hai lớp `[0{,}5;\ 0{,}5]`, entropy bằng **1 bit**: mô hình phân vân giữa hai kết quả theo phân phối cân bằng.
- Với hai lớp `[1;\ 0]`, entropy bằng **0 bit**: phân phối tập trung toàn bộ vào một lớp.
- Với hai lớp `[0{,}9;\ 0{,}1]`, entropy khoảng **0,469 bit**.

Entropy giúp mô tả **mức phân tán của phân phối mô hình**, không phải thước đo trực tiếp xem nhãn hoặc lời giải có đúng hay không. Một mô hình sai nhưng quá tự tin vẫn có entropy thấp.

```python
import math

def entropy_bits(probabilities):
    return -sum(
        p * math.log2(p)
        for p in probabilities
        if p > 0.0
    )

print(round(entropy_bits([0.5, 0.5]), 3))  # 1.0
print(round(entropy_bits([0.9, 0.1]), 3))  # 0.469
```

Các chỉ số đơn giản khác gồm **xác suất lớn nhất** `\max_i p_i` và **khoảng cách giữa hai xác suất đứng đầu**. Khoảng cách nhỏ gợi ý mô hình khó phân biệt hai lớp trong phạm vi các lớp đã cho. Khi dùng những chỉ số này để phát hiện lỗi, cần đánh giá độ chính xác của chính phép phát hiện.

### 5.2. Nhiều mô hình hoặc nhiều lượt dự đoán

Một số phương pháp đánh giá bất định dùng:

- **Ensemble:** huấn luyện nhiều mô hình với dữ liệu/khởi tạo khác nhau rồi xem mức bất đồng dự đoán.
- **Lấy mẫu nhiều lượt:** xem các câu trả lời có thay đổi không dưới cơ chế lấy mẫu xác định.
- **Ước lượng khoảng dự đoán:** với hồi quy, báo một khoảng cho giá trị cần dự đoán, đi kèm giả định và mức bao phủ đã kiểm chứng.
- **Conformal prediction:** từ điểm không phù hợp trên tập hiệu chuẩn thích hợp, tạo tập nhãn/khoảng dự đoán với bảo đảm mức bao phủ trong các giả định như khả năng hoán đổi mẫu (*exchangeability*). Bảo đảm này không mặc nhiên áp dụng khi phân phối thay đổi hoặc cho từng trường hợp riêng lẻ.

Không nên coi **tỷ lệ các lần mô hình lặp lại một câu trả lời** là xác suất câu trả lời đó đúng. Nhiều lượt sinh có thể cùng lặp lại một lỗi do chúng dùng cùng tri thức, cùng giả định hoặc cùng dữ liệu sai.

## 6. Hiệu chuẩn xác suất: 0,8 có thực sự tương ứng 80%?

Một mô hình phân loại được gọi là **hiệu chuẩn tốt** (*well-calibrated*) khi trong nhiều trường hợp có xác suất dự đoán gần một mức nhất định, tần suất thực tế tương ứng cũng gần mức đó. Nếu mô hình gán xác suất 0,8 cho lớp dương trên nhiều ví dụ tương tự, thì khoảng 80% trong các ví dụ đó nên có nhãn dương.

Đây là đặc tính **thống kê trên tập ví dụ**, không bảo đảm cho một dự đoán riêng lẻ. Hiệu chuẩn tốt cũng không đồng nghĩa với độ chính xác phân loại tối đa: một mô hình có thể dự đoán thận trọng nhưng đúng tần suất, trong khi mô hình khác phân biệt lớp tốt hơn nhưng gán xác suất quá tự tin.

### 6.1. Biểu đồ độ tin cậy (*reliability diagram*)

Có thể nhóm các dự đoán trên tập validation/test độc lập thành nhiều khoảng xác suất, ví dụ 0,0–0,1; 0,1–0,2; ...; 0,9–1,0. Với mỗi nhóm, so sánh:

- Trung bình xác suất mô hình đưa ra cho lớp dương.
- Tỷ lệ mẫu thực sự có nhãn dương.

Nếu nhóm dự đoán trung bình 0,8 nhưng tỷ lệ dương thực tế chỉ 0,6, mô hình có dấu hiệu **quá tự tin** ở nhóm ấy. Nếu tỷ lệ thực tế là 0,9, mô hình có thể **quá thận trọng**.

Các khoảng ít ví dụ sẽ có tần suất dao động lớn, nên khi đọc biểu đồ cần xem cả số lượng mẫu và sự không chắc chắn do lấy mẫu.

### 6.2. Brier score và log loss

Với bài toán nhị phân, nhãn thực `y_i\in\{0,1\}` và xác suất dự đoán lớp dương `p_i`, **Brier score** là:

\[
\operatorname{Brier}=\frac{1}{n}\sum_{i=1}^{n}(p_i-y_i)^2.
\]

Giá trị thấp hơn là tốt hơn. Nó phạt cả việc dự đoán sai và gán xác suất không phù hợp. **Log loss** cho nhị phân là:

\[
\operatorname{LogLoss}
=-\frac{1}{n}\sum_{i=1}^{n}
\left[y_i\ln p_i+(1-y_i)\ln(1-p_i)\right].
\]

Khi tính log loss, cần xử lý số học để tránh `\ln 0`. Mô hình quá tự tin nhưng sai có thể bị phạt rất nặng.

Ví dụ tính Brier score trong Python:

```python
probabilities = [0.9, 0.8, 0.7, 0.1, 0.3, 0.6]
actual =        [1,   1,   0,   0,   0,   1]

brier = sum(
    (p - y) ** 2
    for p, y in zip(probabilities, actual)
) / len(actual)

print(round(brier, 4))  # 0.1333
```

Có thể cải thiện hiệu chuẩn bằng các kỹ thuật như **Platt scaling**, **isotonic regression** hoặc **temperature scaling**, tùy loại mô hình và lượng dữ liệu. Những phép này cần được học trên **tập hiệu chuẩn phù hợp**, tách khỏi dữ liệu đánh giá cuối cùng. Nếu liên tục điều chỉnh theo điểm test, test không còn độc lập.

Một mô hình hiệu chuẩn tốt trong mùa vận hành trước vẫn có thể mất hiệu chuẩn khi lượng truy cập, cấu trúc hệ thống hoặc hành vi người dùng thay đổi.

## 7. Mô hình sinh văn bản dự đoán token, không trực tiếp đo sự thật

### 7.1. Xác suất token tiếp theo

Nhiều mô hình ngôn ngữ tự hồi quy (*autoregressive language models*) tạo văn bản theo từng **token**. Token là đơn vị biểu diễn do bộ tách token (*tokenizer*) xác định: có thể là từ, mảnh từ, dấu câu hoặc chuỗi ký tự.

Nếu chuỗi đã có là `t_1,\ldots,t_{i-1}` và ngữ cảnh đầu vào là `c`, mô hình dự đoán phân phối:

\[
P(t_i\mid c,t_1,\ldots,t_{i-1}).
\]

Xác suất mô hình gán cho toàn bộ chuỗi token là tích các xác suất có điều kiện:

\[
P(t_1,\ldots,t_m\mid c)
=\prod_{i=1}^{m}P(t_i\mid c,t_1,\ldots,t_{i-1}).
\]

Đây là **quy tắc chuỗi** trong xác suất. Khi nhân nhiều số nhỏ hơn 1, kết quả thường rất nhỏ đối với chuỗi dài, kể cả chuỗi tự nhiên. Vì vậy **không thể lấy xác suất thô của cả chuỗi để diễn giải thành “phần trăm nội dung đúng”**. Độ dài câu và cách tách token ảnh hưởng mạnh đến điểm số.

Ví dụ, trước ngữ cảnh “Để sắp xếp dữ liệu, ta có thể dùng thuật toán ...”, mô hình có thể ưu tiên token tạo thành “quicksort” so với một thuật toán hiếm gặp. Việc token ấy có xác suất cao có thể phản ánh tính phổ biến trong dữ liệu học, chứ không chứng minh thuật toán là lựa chọn tốt nhất cho kích thước dữ liệu, giới hạn bộ nhớ hay độ ổn định của chương trình.

### 7.2. Xác suất đầu ra khác với xác suất khẳng định đúng

| Đại lượng | Mô tả | Giới hạn |
|---|---|---|
`P(\text{token tiếp theo}\mid\text{ngữ cảnh})` | Phân phối token được mô hình học | Không xác nhận sự kiện bên ngoài |
`P(\text{chuỗi token}\mid\text{ngữ cảnh})` | Mức mô hình ưu tiên chuỗi từ các bước sinh | Phụ thuộc độ dài, cách viết và tokenizer |
`P(\text{câu trả lời đúng}\mid\text{bằng chứng})` | Xác suất về tính đúng theo một định nghĩa và bằng chứng xác định | Không tự động có được từ xác suất token |
**Độ tin cậy đối với người dùng** | Kết hợp độ chính xác, nguồn kiểm chứng, phạm vi sử dụng và mức rủi ro | Cần đo và kiểm tra ngoài mô hình |

Một sự thật có thể được diễn đạt bằng hàng nghìn câu đồng nghĩa. Ngược lại, một câu sai có thể có xác suất token cao vì nó quen thuộc, hợp ngữ pháp hoặc thường xuất hiện trong ngữ cảnh tương tự. Không có phép biến đổi phổ quát nào từ “token có xác suất 0,95” thành “khẳng định thực tế đúng với xác suất 95%”.

### 7.3. Những giới hạn thường gặp của đầu ra do mô hình tạo

- **Thông tin sai nhưng nghe hợp lý:** mô hình tạo tên hàm, tham số, mã lỗi, trích dẫn hoặc số liệu không tồn tại; hiện tượng này thường được gọi là *hallucination*.
- **Kiến thức không cập nhật:** dữ liệu huấn luyện hoặc nguồn được truy xuất có thể cũ so với phiên bản thư viện, hệ điều hành hoặc quy định hiện hành.
- **Bỏ sót ngữ cảnh:** câu trả lời có thể đúng trong một trường hợp nhưng sai khi dữ kiện đầu vào thiếu ràng buộc quan trọng.
- **Sai suy luận, số học và thao tác nhiều bước:** ngôn ngữ mạch lạc không chứng minh toàn bộ lập luận hoặc mã nguồn đã được kiểm thử.
- **Phụ thuộc cách hỏi:** diễn đạt lại yêu cầu hoặc thay đổi thứ tự dữ kiện có thể dẫn đến kết quả khác.
- **Thiên lệch từ dữ liệu:** câu trả lời có thể kế thừa mẫu không đại diện hoặc thiên lệch trong dữ liệu học.
- **Tự mô tả quá tự tin:** câu “tôi chắc chắn 100%” do mô hình tạo ra chỉ là một chuỗi văn bản, không mặc nhiên là phép đo xác suất được hiệu chuẩn.

Một mô hình có thể hữu ích cho việc tóm tắt tài liệu hay gợi ý mã nguồn mà vẫn cần đối chiếu khi nêu tên API cụ thể, thông số thời gian thực hoặc đề xuất hành động có hậu quả lớn.

## 8. Temperature, top-k và top-p thay đổi đầu ra thế nào?

Sau khi mô hình tính logit cho các token, **thuật toán giải mã** (*decoding*) quyết định chọn token tiếp theo. Nhiều hệ thống dùng lấy mẫu xác suất thay vì luôn lấy token cao nhất.

### 8.1. Greedy decoding

Chọn token có xác suất lớn nhất ở mỗi bước. Cách này thường ít ngẫu nhiên hơn lấy mẫu, nhưng lựa chọn tối ưu tại từng bước không đảm bảo toàn bộ chuỗi là tối ưu, đúng hoặc đầy đủ. Các phương pháp giải mã khác như *beam search* duy trì nhiều chuỗi ứng viên; chúng cũng không tự giải quyết vấn đề đúng sai thực tế.

### 8.2. Temperature

Với logit `z_i` và nhiệt độ `T>0`, phân phối trước khi lấy mẫu thường tính:

\[
P_T(i)=\frac{e^{z_i/T}}{\sum_j e^{z_j/T}}.
\]

- `T<1` làm phân phối thường tập trung hơn vào token có điểm cao.
- `T=1` giữ nguyên tỷ lệ softmax ban đầu.
- `T>1` thường trải đều xác suất hơn và tạo nhiều lựa chọn đa dạng.
- Khi `T` tiến rất gần 0, hành vi gần với chọn token có logit lớn nhất; các thư viện có thể có cách xử lý riêng cho `T=0`.

**Giảm temperature không đồng nghĩa với tăng độ chính xác thực tế.** Nếu token ưu tiên nhất dẫn đến khẳng định sai, cách sinh ít ngẫu nhiên chỉ có thể khiến mô hình lặp lại lỗi ấy ổn định hơn.

### 8.3. Top-k và nucleus sampling (top-p)

**Top-k:** giữ lại tối đa `k` token có xác suất cao nhất, đặt xác suất các token còn lại về 0 rồi chuẩn hóa lại trước khi lấy mẫu.

**Top-p:** sắp token theo xác suất giảm dần, giữ tập nhỏ nhất mà **tổng xác suất đạt hoặc vượt** ngưỡng `p`, sau đó chuẩn hóa lại trong tập giữ lại.

Ví dụ phân phối token trước khi cắt:

| Token | A | B | C | D |
|---|---:|---:|---:|---:|
| Xác suất | 0,55 | 0,30 | 0,10 | 0,05 |

Với `k=2`, chỉ giữ A và B. Với `p=0{,}80`, cũng giữ A và B vì `0{,}55+0{,}30=0{,}85\geq0{,}80`; sau chuẩn hóa, xác suất lấy mẫu A khoảng 0,647 và B khoảng 0,353. Tùy công cụ, top-k và top-p có thể phối hợp với temperature và các quy tắc dừng khác.

```mermaid
flowchart TD
    A["Ngữ cảnh đầu vào + token đã tạo"] --> B["Mô hình tính logit token tiếp theo"]
    B --> C["Điều chỉnh temperature"]
    C --> D["Lọc ứng viên bằng top-k / top-p nếu cấu hình"]
    D --> E["Chọn token: tham lam hoặc lấy mẫu"]
    E --> F["Nối token vào chuỗi"]
    F --> G{"Đã kết thúc?"}
    G -->|"Chưa"| A
    G -->|"Rồi"| H["Câu trả lời cuối cùng"]
```

Một quy trình sinh đã giảm ngẫu nhiên thường dễ so sánh khi thử nghiệm, nhưng tính lặp lại còn phụ thuộc phiên bản mô hình, cấu hình máy chủ, tokenizer và cách thực thi số học. Với ứng dụng quan trọng, không nên dùng “cùng câu hỏi sinh cùng câu trả lời” làm tiêu chí duy nhất về chất lượng.

## 9. Đánh giá đầu ra mô hình: Xác suất chỉ là một phần

Muốn đánh giá độ tin cậy, phải xác định **đúng loại đầu ra và mục đích dùng**:

| Hệ thống | Chất lượng cần đánh giá | Phép kiểm tra phù hợp |
|---|---|---|
Phân loại lỗi hệ thống | Dự đoán đúng lớp và xác suất có phù hợp với tần suất thật | Accuracy/precision/recall/F1, Brier/log loss, reliability diagram |
| Dự báo số lượng yêu cầu API | Sai số, khoảng dự đoán và khả năng bao phủ tương lai | MAE/RMSE, độ bao phủ khoảng dự đoán |
| Trích xuất trường từ hóa đơn | Giá trị có đúng trong nguồn không | So sánh với dữ liệu gán nhãn, kiểm tra định dạng và vị trí nguồn |
| Trợ lý trả lời từ tài liệu | Khẳng định có được nguồn hỗ trợ không, có bỏ sót thông tin quan trọng không | Đối chiếu từng khẳng định với tài liệu, đánh giá trên bộ câu hỏi chuẩn |
| Trợ lý tạo mã nguồn | Mã có chạy và thỏa yêu cầu không | Kiểm thử, phân tích tĩnh, đánh giá hiệu năng, rà soát bảo mật khi cần |
| Trợ lý ra quyết định | Đề xuất có an toàn, đáp ứng điều kiện và giúp ích không | Kiểm tra ràng buộc, thử nghiệm theo tình huống, giám sát hậu quả |

### 9.1. Với văn bản, kiểm tra theo khẳng định

Thay vì chỉ hỏi “câu trả lời có vẻ tự tin không?”, tách thành các **khẳng định có thể kiểm chứng**, ví dụ:

> “Thư viện X phiên bản Y cung cấp hàm `async_retry` với tham số `max_delay`.”

Cần kiểm tra ít nhất hai điều: hàm `async_retry` có tồn tại trong phiên bản Y không, và tham số `max_delay` có đúng chữ ký hàm không. Nếu nguồn chỉ chứng minh điều thứ nhất, chưa đủ căn cứ kết luận điều thứ hai.

Một quy trình kiểm tra thực tế:

1. Xác định loại nhiệm vụ và mức độ thiệt hại nếu câu trả lời sai.
2. Tách những khẳng định quan trọng thành các mục có thể tra cứu hoặc kiểm thử.
3. Đối chiếu với tài liệu, cơ sở dữ liệu hay môi trường thực thi đáng tin cậy.
4. Đánh dấu rõ **đã xác minh**, **chưa xác minh** hoặc **mâu thuẫn với nguồn**.
5. Khi thiếu dữ liệu, trả lời có điều kiện, đề nghị kiểm tra thêm hoặc chuyển cho người phụ trách.

Nguồn được trích dẫn cũng cần kiểm tra: một đường dẫn có vẻ hợp lệ chưa chứng minh đoạn nội dung đi kèm hỗ trợ đúng cho khẳng định.

### 9.2. Đánh giá khả năng từ chối hoặc chuyển tiếp

Trong hệ thống có rủi ro, có thể đặt **ngưỡng từ chối dự đoán** (*abstention*) hoặc chuyển sang bước kiểm tra. Ví dụ một bộ phân loại chỉ tự động xử lý nếu xác suất lớp cao nhất vượt ngưỡng đã chọn bằng validation, còn các trường hợp khác gửi người kiểm tra.

Khi đo kết quả, cần theo dõi đồng thời:

- **Coverage:** tỷ lệ trường hợp được hệ thống tự xử lý.
- **Risk/error:** tỷ lệ sai trong phần được tự xử lý.
- **Chi phí chuyển tiếp:** thời gian và tài nguyên cho việc kiểm tra thủ công.

Tăng ngưỡng có thể giảm số ca tự xử lý; mức sai trong phần còn lại **không được bảo đảm tự giảm** nếu điểm tin cậy không phản ánh đúng nguy cơ. Do đó phải kiểm tra thực nghiệm đường quan hệ giữa coverage và risk.

## 10. Giảm giới hạn của mô hình bằng thiết kế hệ thống

Không thể loại bỏ mọi sai sót bằng cách viết prompt dài hơn hoặc hạ temperature. Cần đặt mô hình vào một luồng dữ liệu và kiểm tra mà phần mềm có thể quan sát, kiểm chứng và kiểm soát.

### 10.1. Truy xuất nguồn và kiểm tra cấu trúc

**Retrieval-augmented generation (RAG)** cung cấp đoạn tài liệu được truy xuất cho mô hình trước khi tạo câu trả lời. Cách này có thể giúp câu trả lời bám sát thông tin tổ chức hoặc phiên bản tài liệu được cung cấp, nhưng vẫn có rủi ro nếu truy xuất sai tài liệu, văn bản nguồn lỗi thời hoặc mô hình suy diễn vượt quá bằng chứng.

Một kiến trúc minh họa:

```mermaid
flowchart LR
    A["Yêu cầu người dùng"] --> B["Xác định nhiệm vụ và dữ liệu được phép dùng"]
    B --> C["Truy xuất thông tin có phiên bản"]
    C --> D["Mô hình tạo đề xuất"]
    D --> E["Kiểm tra cấu trúc, nguồn và quy tắc"]
    E --> F{"Đủ căn cứ và an toàn?"}
    F -->|"Có"| G["Trả kết quả có nguồn / hành động đã cho phép"]
    F -->|"Không"| H["Nêu giới hạn hoặc chuyển người kiểm tra"]
    G --> I["Ghi nhận và giám sát kết quả"]
    H --> I
```

Khi mô hình tạo JSON hoặc tham số gọi API, nên dùng bộ phân tích cú pháp, **schema validation**, các ràng buộc kiểu và quy tắc nghiệp vụ để phát hiện kết quả không hợp lệ. Với phép tính số học, có thể dùng chương trình tính độc lập thay cho việc coi chuỗi chữ số do mô hình sinh là kết quả chắc chắn đúng.

### 10.2. Kết nối với nền tảng khoa học máy tính

| Kiến thức nền tảng | Liên hệ với đánh giá đầu ra AI |
|---|---|
| **Biểu diễn thông tin** | Logit, vector xác suất, token, nhãn, chứng cứ và trạng thái kiểm chứng là các kiểu dữ liệu khác nhau; không dùng lẫn ý nghĩa |
| **Logic** | Phân biệt giả định, điều kiện, suy luận có chứng cứ và khẳng định chưa được chứng minh |
| **Thuật toán** | Softmax, lấy mẫu, tìm kiếm, tính entropy, hiệu chuẩn và kiểm chứng có từng bước rõ ràng |
| **Cấu trúc dữ liệu** | Mảng xác suất, bảng nhãn, tập tài liệu truy xuất và bộ nhớ đệm lưu trạng thái dự đoán |
| **Độ phức tạp** | Lấy mẫu nhiều lần, chạy ensemble, truy xuất và kiểm tra bổ sung đều tiêu tốn thêm tài nguyên |
| **Hệ điều hành và mạng** | Độ trễ API, giới hạn bộ nhớ, phiên bản mô hình, lỗi kết nối và tải hệ thống có thể làm thay đổi cách vận hành |
| **Cơ sở dữ liệu** | Cần nguồn dữ liệu đáng tin cậy, mốc thời gian, quyền truy cập và cơ chế lưu vết các kết quả đã kiểm chứng |

Ví dụ, kiểm tra xác suất trên `k` lớp tốn khoảng `O(k)` phép toán để tính tổng softmax; lấy mẫu nhiều lượt và đối chiếu với tài liệu làm tăng độ trễ tổng thể. Không thể chỉ tối ưu thời gian sinh token: còn phải cân đối độ tin cậy, chi phí và thời gian đáp ứng.

### 10.3. Đánh giá và giám sát sau triển khai

Một quy trình vận hành đáng tin nên:

1. **Định nghĩa đầu ra:** nhãn, giá trị, văn bản hoặc hành động; quy định kết quả nào cần xác minh.
2. **Tách tập thử độc lập:** không dùng điểm kiểm thử cuối cùng để lặp lại việc chọn cấu hình.
3. **Đo chất lượng phù hợp:** ngoài điểm đúng/sai, kiểm tra hiệu chuẩn, trường hợp hiếm, mức bất định và chi phí lỗi.
4. **Quản lý nguồn và phiên bản:** gắn mô hình, prompt, tokenizer, bộ dữ liệu truy xuất và tiêu chuẩn kiểm tra với phiên bản.
5. **Thiết kế xử lý khi thiếu chắc chắn:** từ chối suy đoán, yêu cầu bằng chứng hoặc chuyển kiểm tra khi cần.
6. **Giám sát thay đổi:** kiểm tra chất lượng khi có nhãn thực tế, phân phối dữ liệu mới, nguồn dữ liệu cũ hoặc lỗi từ công cụ bên ngoài.

Đặc biệt với hệ thống có thể gây tác động đáng kể tới người dùng hoặc hạ tầng, một kết quả trôi chảy cần được xem là **đề xuất có thể kiểm chứng**, không phải bằng chứng đủ để tự động thực hiện hành động.

## 11. Tình huống thực hành

### Tình huống A: Mô hình phân loại có điểm 0,97

Bộ phân loại nhật ký máy chủ gán 0,97 cho nhãn “lỗi ổ cứng”. Một kỹ sư phát hiện nhật ký được lấy từ đời thiết bị mới, chưa xuất hiện trong dữ liệu huấn luyện.

**Phân tích:** 0,97 là số mô hình gán trong phạm vi các lớp có sẵn. Đầu vào ngoài phân phối có thể khiến xác suất kém tin cậy. Cần đối chiếu bằng chẩn đoán thiết bị, theo dõi hiệu năng trên đời thiết bị mới và cân nhắc tuyến xử lý ngoài phạm vi dữ liệu đã biết.

### Tình huống B: Mô hình ngôn ngữ trả lời giống hệt mỗi lần

Một trợ lý luôn nêu cùng tên hàm khi giảm temperature gần 0, nhưng hàm đó không tồn tại trong phiên bản thư viện đang dùng.

**Phân tích:** việc lặp lại cho thấy kết quả sinh ít biến thiên, không chứng minh nội dung chính xác. Phải kiểm tra tài liệu API của đúng phiên bản hoặc thử thực thi trong môi trường phù hợp.

### Tình huống C: 100 dự đoán có xác suất gần 0,8

Trong 100 trường hợp được mô hình gán xác suất lớp dương gần 0,8, có 58 trường hợp thực sự dương.

**Phân tích:** tập mẫu này cho thấy dấu hiệu mô hình quá tự tin ở vùng dự đoán 0,8. Cần xem cỡ mẫu, phân bố và kết quả trên thêm dữ liệu trước khi kết luận ổn định; tiếp đó kiểm tra hiệu chuẩn và sự thay đổi phân phối.

### Tình huống D: Trợ lý trích dẫn một tài liệu nhưng suy luận quá mức

Tài liệu nói “hệ thống hỗ trợ HTTP/2”. Trợ lý trả lời “hệ thống bắt buộc sử dụng HTTP/2 và không hỗ trợ HTTP/1.1”.

**Phân tích:** trích dẫn chỉ hỗ trợ mệnh đề “có hỗ trợ HTTP/2”; nó không chứng minh mệnh đề loại trừ HTTP/1.1. Cần tách các khẳng định để kiểm tra từng phần thay vì coi một trích dẫn là bằng chứng chung cho mọi kết luận.

## 12. Câu hỏi tự kiểm tra

**1. Phân phối `[0{,}5;0{,}5]` hay `[0{,}95;0{,}05]` có entropy cao hơn?**

Phân phối thứ nhất. Nó chia đều xác suất giữa hai lớp, thể hiện bất định của **phân phối dự đoán** cao hơn; điều đó không tự nói mô hình thứ hai đúng hơn.

**2. Mô hình tạo ra “Tôi chắc 99%” có nghĩa là xác suất câu trả lời đúng bằng 0,99?**

Không. Đây có thể chỉ là văn bản được sinh. Muốn diễn giải như một độ tin cậy định lượng, cần định nghĩa mục tiêu, cơ chế ước lượng xác suất và kiểm chứng hiệu chuẩn.

**3. Tại sao một hệ thống cảnh báo phát hiện được 90% sự cố vẫn có thể có tỷ lệ báo sai cao?**

Vì sự cố có thể hiếm trong tổng số trường hợp. Cần xét đồng thời xác suất sự cố trước cảnh báo và tỷ lệ cảnh báo nhầm trên các trường hợp không có sự cố.

**4. Chọn temperature thấp có khắc phục việc mô hình bịa tên API không?**

Không. Nó chủ yếu điều chỉnh phân phối token được chọn. Muốn kiểm chứng tên API, cần tài liệu hoặc phép kiểm tra ngoài mô hình.

**5. Nếu mô hình đang phục vụ loại yêu cầu hoàn toàn mới, có nên tin softmax cao nhất như thường lệ không?**

Không nên dựa vào riêng con số đó. Cần xem đầu vào có ngoài phân phối huấn luyện, đánh giá lại trên dữ liệu mới và áp dụng quy trình kiểm chứng phù hợp.

## 13. Ghi nhớ

**Xác suất** mô tả các khả năng trong một mô hình và ngữ cảnh xác định. **Bất định** cho thấy thông tin, dữ liệu hoặc tri thức còn thiếu; nó có thể đến từ nhiễu, giới hạn mô hình và thay đổi môi trường. **Hiệu chuẩn** kiểm tra xem xác suất dự đoán có tương ứng với tần suất kết quả trên nhiều ví dụ hay không.

Với mô hình sinh, **xác suất token hoặc xác suất chuỗi không phải xác suất câu trả lời đúng**. Temperature, top-k và top-p điều khiển cách chọn token; chúng không thay thế việc kiểm tra sự thật, mã nguồn hoặc nguồn dữ liệu. Những hệ thống AI đáng tin kết hợp đánh giá trên dữ liệu độc lập, đối chiếu bằng chứng, kiểm tra bằng chương trình và cơ chế xử lý khi mô hình chưa đủ căn cứ.

Trước khi dựa vào một đầu ra AI, hãy hỏi: **“Xác suất này nói về điều gì? Bất định còn nằm ở đâu? Bằng chứng nào giúp kiểm chứng kết luận?”** Ba câu hỏi đó chuyển sự tự tin bề ngoài thành một quyết định có cơ sở kỹ thuật.
