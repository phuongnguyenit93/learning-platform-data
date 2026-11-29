# Định lý Bayes và ảnh hưởng của xác suất nền

Một bộ lọc phát hiện phần lớn thư rác chưa chắc làm cho mọi thư bị đánh dấu đều có xác suất cao là thư rác. Nếu thư rác rất hiếm, số thư bình thường bị đánh dấu nhầm vẫn có thể lớn hơn số thư rác được phát hiện đúng.

**Định lý Bayes** giải thích hiện tượng này bằng cách kết hợp độ phù hợp của bằng chứng với **xác suất nền** của giả thuyết. Nó chuyển câu hỏi “nếu giả thuyết đúng, bằng chứng dễ xuất hiện đến đâu?” thành “sau khi thấy bằng chứng, giả thuyết đáng tin đến đâu?”.

Trong chương **Xác suất cơ sở**, bài học này xây dựng công thức từ xác suất có điều kiện, phân tích ảnh hưởng của tỷ lệ nền và chỉ ra điều kiện để cập nhật nhiều bằng chứng. Các ví dụ là mô hình giả định nhằm rèn lập luận toán học cho việc phân loại, chẩn đoán lỗi và đánh giá thông tin trong khoa học máy tính.

## 1. Hai hướng điều kiện là hai câu hỏi khác nhau

Gọi:

- \(H\): một thư là thư rác.
- \(E\): bộ lọc đánh dấu thư đó.

Khi đó:

\[
P(E\mid H)
\]

là xác suất bị đánh dấu **trong nhóm thư rác**. Còn:

\[
P(H\mid E)
\]

là xác suất thực sự là thư rác **trong nhóm bị đánh dấu**.

Hai nhóm tham chiếu khác nhau nên hai giá trị không thể được đồng nhất. Đặc biệt, không được diễn giải một tỷ lệ phát hiện đúng 90% thành khẳng định rằng 90% thư bị đánh dấu chắc chắn là thư rác.

Định lý Bayes cho biết cần thêm những thông tin nào để chuyển giữa hai hướng này.

## 2. Công thức Bayes và điều kiện xác định

Với các biến cố \(H,E\), giả sử:

\[
P(H)>0,\qquad P(E)>0.
\]

Từ quy tắc nhân:

\[
P(H\cap E)=P(H)P(E\mid H)
=P(E)P(H\mid E).
\]

Chia hai vế cho \(P(E)\) cho:

\[
\boxed{P(H\mid E)=\frac{P(E\mid H)P(H)}{P(E)}.}
\]

Các thành phần có ý nghĩa:

| Thành phần | Tên thường dùng | Ý nghĩa |
|---|---|---|
| \(P(H)\) | Xác suất tiên nghiệm | Mức tin vào \(H\) trước khi dùng bằng chứng \(E\) |
| \(P(E\mid H)\) | Khả năng của bằng chứng dưới giả thuyết | Nếu \(H\) đúng, \(E\) có xác suất xuất hiện bao nhiêu |
| \(P(E)\) | Xác suất bằng chứng | Tần suất xuất hiện \(E\) trên toàn bộ mô hình |
| \(P(H\mid E)\) | Xác suất hậu nghiệm | Mức tin vào \(H\) sau khi biết \(E\) |

Trong ngữ cảnh chọn ngẫu nhiên một đối tượng từ quần thể, \(P(H)\) thường chính là **xác suất nền**, hay tỷ lệ nền, của nhóm \(H\).

### 2.1. Vai trò của mẫu số

Tử số \(P(E\mid H)P(H)\) là xác suất đồng thời có \(H\) và \(E\). Mẫu số \(P(E)\) chuẩn hóa phần đó so với toàn bộ trường hợp quan sát được bằng chứng.

Không có mẫu số, ta chỉ tính khối xác suất của một nhánh trong mô hình, chưa có xác suất hậu nghiệm.

### 2.2. Các trường hợp xác suất bằng 0

Nếu \(P(E)=0\), công thức tỷ số không xác định. Quan sát một bằng chứng mà mô hình gán xác suất 0 có thể cho thấy mô hình bỏ sót khả năng, dữ liệu không khớp giả thiết hoặc thông tin đầu vào có lỗi.

Nếu \(P(H)=0\) nhưng \(P(E)>0\), thì:

\[
P(H\mid E)=0,
\]

vì \(P(H\cap E)=0\). Khi đó \(P(E\mid H)\) không được xác định bằng công thức tỷ số thông thường, nên không viết nó như một số đã biết rồi nhân tùy tiện với 0.

Một giả thuyết đã bị gán tiên nghiệm bằng 0 không thể được “hồi sinh” bằng điều kiện hóa thông thường trên một biến cố có xác suất dương. Vì vậy, dùng 0 để diễn đạt “rất ít khả năng” có thể làm mô hình quá cứng.

## 3. Tính xác suất bằng chứng bằng hai trường hợp

Nếu \(0<P(H)<1\), hai biến cố \(H\) và \(H^c\) chia toàn bộ không gian mẫu thành hai phần rời nhau. Theo công thức xác suất toàn bộ:

\[
P(E)=P(E\mid H)P(H)+P(E\mid H^c)P(H^c).
\]

Thay vào Bayes:

\[
\boxed{
P(H\mid E)=
\frac{P(E\mid H)P(H)}
{P(E\mid H)P(H)+P(E\mid H^c)(1-P(H))}
.}
\]

Ta cần cả xác suất bằng chứng xuất hiện khi \(H\) đúng **và** khi \(H\) sai. Bằng chứng có thể phổ biến trong cả hai nhóm; nếu vậy, quan sát nó không đủ để nghiêng mạnh về \(H\).

## 4. Ví dụ đầy đủ: bộ lọc và thư rác hiếm

Giả sử trong một luồng thư:

\[
P(H)=0{,}01,
\]

nghĩa là 1% thư là thư rác. Bộ lọc có:

\[
P(E\mid H)=0{,}90,
\qquad
P(E\mid H^c)=0{,}05.
\]

Nó đánh dấu 90% thư rác, đồng thời đánh dấu nhầm 5% thư không phải thư rác.

### 4.1. Tính bằng công thức

Xác suất bị đánh dấu là:

\[
\begin{aligned}
P(E)
&=0{,}90\cdot0{,}01+0{,}05\cdot0{,}99\\
&=0{,}009+0{,}0495\\
&=0{,}0585.
\end{aligned}
\]

Vậy:

\[
\begin{aligned}
P(H\mid E)
&=\frac{0{,}90\cdot0{,}01}{0{,}0585}\\
&=\frac{2}{13}\\
&\approx15{,}38\%.
\end{aligned}
\]

Dù tỷ lệ phát hiện thư rác là 90%, trong mô hình này chỉ khoảng 15,38% thư bị đánh dấu thực sự là thư rác.

### 4.2. Nhìn bằng tần số tự nhiên

Ta có thể biểu diễn các tỷ lệ giả định bằng bảng 10.000 thư:

| Loại thư | Bị đánh dấu | Không bị đánh dấu | Tổng |
|---|---:|---:|---:|
| Thư rác | 90 | 10 | 100 |
| Không phải thư rác | 495 | 9.405 | 9.900 |
| Tổng | 585 | 9.415 | 10.000 |

Bảng là một cách diễn đạt các tỷ lệ của mô hình, không phải khẳng định mọi mẫu ngẫu nhiên gồm 10.000 thư đều có đúng các số đếm này.

Trong 585 thư bị đánh dấu:

- 90 thư là thư rác.
- 495 thư là thư bình thường bị đánh dấu nhầm.

Vì thế hậu nghiệm bằng \(90/585=2/13\).

Nhóm không phải thư rác lớn gấp 99 lần nhóm thư rác. Một tỷ lệ báo nhầm chỉ 5% trên nhóm rất lớn vẫn tạo nhiều thư bị đánh dấu hơn tỷ lệ phát hiện 90% trên nhóm rất nhỏ.

### 4.3. Mỗi con số trả lời một câu hỏi riêng

| Câu hỏi | Giá trị trong ví dụ |
|---|---:|
| Một thư ngẫu nhiên là thư rác? | \(100/10000=1\%\) |
| Một thư rác bị đánh dấu? | \(90/100=90\%\) |
| Một thư bình thường bị đánh dấu? | \(495/9900=5\%\) |
| Một thư bị đánh dấu thực sự là thư rác? | \(90/585\approx15{,}38\%\) |
| Một thư ngẫu nhiên bị đánh dấu? | \(585/10000=5{,}85\%\) |

Viết đúng nhóm ở mẫu số là cách đơn giản để tránh đảo điều kiện.

## 5. Xác suất nền ảnh hưởng hậu nghiệm như thế nào?

Đặt:

\[
r=P(H),\quad
s=P(E\mid H),\quad
f=P(E\mid H^c).
\]

Khi mẫu số dương:

\[
\boxed{p(r)=P(H\mid E)=\frac{sr}{sr+f(1-r)}.}
\]

Giữ \(s=0{,}90\), \(f=0{,}05\), thay tỷ lệ nền \(r\):

| Tỷ lệ nền \(r\) | Hậu nghiệm sau khi bị đánh dấu |
|---:|---:|
| \(0{,}1\%\) | Khoảng \(1{,}77\%\) |
| \(1\%\) | Khoảng \(15{,}38\%\) |
| \(10\%\) | Khoảng \(66{,}67\%\) |
| \(20\%\) | Khoảng \(81{,}82\%\) |
| \(50\%\) | Khoảng \(94{,}74\%\) |

Cùng hai tỷ lệ có điều kiện của bộ lọc, hậu nghiệm thay đổi mạnh theo thành phần quần thể.

### 5.1. Hậu nghiệm có thể tăng nhiều nhưng vẫn còn thấp

Trong ví dụ nền 1%, bị đánh dấu làm xác suất tăng từ 1% lên khoảng 15,38%. Bằng chứng rõ ràng ủng hộ \(H\), nhưng \(H\) vẫn chưa là khả năng chiếm đa số trong nhóm bị đánh dấu.

“Tăng so với ban đầu” và “đã trở nên rất có khả năng” là hai nhận xét khác nhau.

### 5.2. Khi nào hậu nghiệm vượt 50%?

Giả sử \(s,f>0\). Ta có:

\[
\frac{sr}{sr+f(1-r)}>\frac12
\iff sr>f(1-r)
\iff r>\frac{f}{s+f}.
\]

Với \(s=0{,}90\), \(f=0{,}05\), ngưỡng tỷ lệ nền là:

\[
\frac{0{,}05}{0{,}95}=\frac1{19}\approx5{,}26\%.
\]

Đây là một mốc toán học cho việc hậu nghiệm vượt một nửa. Ngưỡng hành động thực tế có thể khác, tùy chi phí của báo nhầm, bỏ sót và yêu cầu của hệ thống.

### 5.3. Giả thiết cần giữ khi so sánh

Bảng trên giả sử \(s\) và \(f\) giữ nguyên khi tỷ lệ nền thay đổi. Trong dữ liệu thực, thay quần thể cũng có thể làm hai tỷ lệ đó đổi theo.

Vì vậy, không chỉ thay tỷ lệ nền của một tập thử nghiệm cân bằng rồi mặc nhiên tin rằng mọi đặc điểm khác của bộ lọc vẫn giống hệt khi triển khai. Cần nêu rõ những đại lượng đang được coi là ổn định trong mô hình.

## 6. Dạng odds và tỷ số khả dĩ

Một cách nhìn khác làm rõ tác động của bằng chứng là dùng **odds**. Với \(0<P(H)<1\):

\[
\operatorname{odds}(H)=\frac{P(H)}{P(H^c)}.
\]

Nếu \(P(H)=p\), odds bằng \(p/(1-p)\). Ngược lại, odds \(o\) tương ứng với xác suất:

\[
p=\frac{o}{1+o}.
\]

Odds không phải xác suất và có thể lớn hơn 1.

Khi các mẫu số liên quan dương, chia hai công thức Bayes cho \(H\) và \(H^c\):

\[
\boxed{
\frac{P(H\mid E)}{P(H^c\mid E)}
=
\frac{P(H)}{P(H^c)}
\cdot
\frac{P(E\mid H)}{P(E\mid H^c)}.
}
\]

Tỷ số:

\[
\operatorname{LR}(E)=\frac{P(E\mid H)}{P(E\mid H^c)}
\]

gọi là **tỷ số khả dĩ** của bằng chứng cho \(H\) so với \(H^c\).

- \(\operatorname{LR}>1\): bằng chứng nghiêng về \(H\).
- \(\operatorname{LR}=1\): bằng chứng không thay đổi odds.
- \(\operatorname{LR}<1\): bằng chứng nghiêng về \(H^c\).

### Áp dụng vào ví dụ

Odds tiên nghiệm là:

\[
\frac{0{,}01}{0{,}99}=\frac1{99}.
\]

Tỷ số khả dĩ của việc bị đánh dấu:

\[
\operatorname{LR}=\frac{0{,}90}{0{,}05}=18.
\]

Odds hậu nghiệm:

\[
\frac1{99}\cdot18=\frac2{11}.
\]

Đổi lại thành xác suất:

\[
\frac{2/11}{1+2/11}=\frac2{13}.
\]

Bằng chứng nhân odds lên 18 lần, nhưng odds ban đầu rất thấp. Đây là cách diễn đạt chính xác hơn việc nói xác suất được “nhân lên 18 lần”.

Nếu \(P(E\mid H^c)=0\), tỷ số khả dĩ dạng phân số không có mẫu dương. Có thể quay về công thức Bayes trực tiếp: khi \(P(E\mid H)P(H)>0\), bằng chứng chỉ có thể đến từ \(H\), nên hậu nghiệm bằng 1.

## 7. Bayes cho nhiều giả thuyết

Giả sử \(H_1,\ldots,H_k\) là các giả thuyết đôi một loại trừ, hợp lại thành toàn bộ mô hình và đều có xác suất tiên nghiệm dương. Với \(P(E)>0\):

\[
\boxed{
P(H_i\mid E)=
\frac{P(E\mid H_i)P(H_i)}
{\sum_{j=1}^{k}P(E\mid H_j)P(H_j)}.
}
\]

Các bước tính là:

1. Nhân mỗi tiên nghiệm với khả năng xuất hiện bằng chứng dưới giả thuyết đó.
2. Cộng các tích để được \(P(E)\).
3. Chia từng tích cho tổng để chuẩn hóa.

### 7.1. Ví dụ nguyên nhân sự cố

Giả sử mô hình một sự cố có đúng một trong ba nguyên nhân:

- \(H_N\): kết nối mạng.
- \(H_D\): cơ sở dữ liệu.
- \(H_C\): lỗi xử lý trong mã.

Các con số giả định:

| Giả thuyết | Tiên nghiệm | Xác suất xuất hiện timeout dưới giả thuyết | Tích chưa chuẩn hóa |
|---|---:|---:|---:|
| Mạng \(H_N\) | \(0{,}50\) | \(0{,}20\) | \(0{,}10\) |
| Cơ sở dữ liệu \(H_D\) | \(0{,}30\) | \(0{,}60\) | \(0{,}18\) |
| Mã \(H_C\) | \(0{,}20\) | \(0{,}10\) | \(0{,}02\) |

Với bằng chứng \(E=\{\text{có timeout}\}\):

\[
P(E)=0{,}10+0{,}18+0{,}02=0{,}30.
\]

Hậu nghiệm:

\[
P(H_N\mid E)=\frac13,
\quad
P(H_D\mid E)=0{,}60,
\quad
P(H_C\mid E)=\frac1{15}.
\]

Trước bằng chứng, mạng là giả thuyết có xác suất lớn nhất. Sau khi thấy timeout, cơ sở dữ liệu trở thành giả thuyết có xác suất lớn nhất.

### 7.2. Tính đầy đủ của danh sách giả thuyết

Mô hình trên giả định ba nguyên nhân loại trừ và đầy đủ. Nếu một sự cố có thể đồng thời do mạng và cơ sở dữ liệu, các sự kiện “có lỗi mạng” và “có lỗi cơ sở dữ liệu” có thể giao nhau. Không thể dùng chúng như các phần của một phân hoạch mà không điều chỉnh.

Có thể cần dùng những giả thuyết kết hợp như “chỉ mạng”, “chỉ cơ sở dữ liệu”, “cả hai”, hoặc thêm nhóm “nguyên nhân khác”. Bỏ sót giả thuyết làm tổng chuẩn hóa chỉ phản ánh thế giới thu hẹp mà mô hình đã giữ lại.

## 8. Cập nhật nhiều bằng chứng và tránh đếm lặp

Sau khi thấy \(E_1\), ta có thể dùng hậu nghiệm làm tiên nghiệm cho bước tiếp theo. Công thức đúng cho bằng chứng thứ hai là:

\[
P(H\mid E_1\cap E_2)
=
\frac{P(E_2\mid H\cap E_1)P(H\mid E_1)}
{P(E_2\mid E_1)},
\]

khi các xác suất có điều kiện và mẫu số được xác định.

Thông thường, khả năng của \(E_2\) có thể phụ thuộc thông tin \(E_1\). Không được tự động thay \(P(E_2\mid H\cap E_1)\) bằng \(P(E_2\mid H)\).

### 8.1. Khi nào nhân được các tỷ số khả dĩ?

Nếu \(E_1,E_2\) độc lập có điều kiện khi biết \(H\), và cũng độc lập có điều kiện khi biết \(H^c\), thì:

\[
P(E_1\cap E_2\mid H)=P(E_1\mid H)P(E_2\mid H),
\]

và có công thức tương tự dưới \(H^c\). Khi đó:

\[
\text{odds hậu nghiệm}
=\text{odds tiên nghiệm}\cdot\operatorname{LR}(E_1)\cdot\operatorname{LR}(E_2).
\]

Hai điều kiện độc lập theo giả thuyết cần được nêu rõ. Việc hai phép quan sát có tên khác nhau chưa bảo đảm chúng cung cấp thông tin độc lập.

### 8.2. Hai cảnh báo độc lập và một cảnh báo lặp lại

Vẫn dùng tiên nghiệm 1% và mỗi bộ lọc có tỷ số khả dĩ 18. Giả sử hai bộ lọc thật sự độc lập có điều kiện trong cả nhóm thư rác và nhóm không phải thư rác. Nếu cả hai đều đánh dấu:

\[
\text{odds hậu nghiệm}=\frac1{99}\cdot18^2=\frac{36}{11},
\]

nên:

\[
P(H\mid E_1\cap E_2)=\frac{36}{47}\approx76{,}60\%.
\]

Nhưng nếu “cảnh báo thứ hai” chỉ là hiển thị lại chính kết quả thứ nhất, thì \(E_2=E_1\) và:

\[
E_1\cap E_2=E_1.
\]

Hậu nghiệm vẫn là \(2/13\), khoảng 15,38%. Không có thông tin mới để nhân thêm tỷ số khả dĩ.

Hiện tượng đếm cùng bằng chứng nhiều lần có thể làm một mô hình suy luận trở nên quá tự tin.

## 9. Cài đặt phép cập nhật hữu hạn

Với một danh sách giả thuyết loại trừ và đầy đủ, phép tính cơ bản có thể viết:

```text
function bayesUpdate(prior, likelihood):
    // prior[i] >= 0, tổng prior bằng 1
    // likelihood[i] trong [0, 1]
    // likelihood phải được cung cấp cho các giả thuyết prior > 0

    for each i:
        if prior[i] == 0:
            weight[i] = 0
        else:
            weight[i] = prior[i] * likelihood[i]

    evidenceProbability = sum(weight)

    if evidenceProbability == 0:
        return UNDEFINED_UNDER_MODEL

    for each i:
        posterior[i] = weight[i] / evidenceProbability

    return posterior
```

Nhánh tiên nghiệm bằng 0 tránh yêu cầu tính một xác suất có điều kiện theo một giả thuyết xác suất 0 trong mô hình cơ bản.

Các tính chất cần kiểm tra về mặt toán học:

- Mọi trọng số và hậu nghiệm không âm.
- Tổng hậu nghiệm bằng 1, ngoài sai số biểu diễn số.
- Một giả thuyết có khả năng bằng chứng bằng 0 nhận hậu nghiệm bằng 0 nếu mẫu số dương.
- Nếu khả năng bằng chứng giống nhau ở mọi giả thuyết có tiên nghiệm dương, hậu nghiệm bằng tiên nghiệm.

Khi cập nhật rất nhiều bằng chứng, tích các số nhỏ có thể bị tràn xuống 0 trong số thực máy tính. Có thể dùng logarit của trọng số và chuẩn hóa sau khi trừ giá trị log lớn nhất. Đây là biện pháp tính số; nó không sửa được việc thiếu giả thuyết hoặc giả định sai tính độc lập.

## 10. Những lỗi lập luận cần tránh

### 10.1. Bỏ qua xác suất nền

Chỉ nhìn \(P(E\mid H)\) mà bỏ \(P(H)\) và \(P(E\mid H^c)\) sẽ không đủ để tính hậu nghiệm. Với giả thuyết hiếm, ngay cả một bằng chứng có ích cũng có thể chưa làm nó chiếm đa số.

### 10.2. Nhầm khả năng bằng chứng với xác suất giả thuyết

Trong danh sách giả thuyết, các giá trị \(P(E\mid H_i)\) không phải là một phân bố xác suất trên \(H_i\). Chúng không bắt buộc cộng lại bằng 1.

Phải nhân với tiên nghiệm rồi chuẩn hóa mới có các xác suất hậu nghiệm cộng lại bằng 1.

### 10.3. Chỉ dùng tỷ lệ báo đúng

Một bộ lọc đánh dấu mọi thư đều có \(P(E\mid H)=1\), nhưng đồng thời \(P(E\mid H^c)=1\). Khi đó bằng chứng “bị đánh dấu” không phân biệt được hai nhóm:

\[
P(H\mid E)=P(H).
\]

Tỷ lệ phát hiện đúng cao chưa đủ để đánh giá giá trị thông tin của kết quả dương tính.

### 10.4. Dùng xác suất nền sai quần thể

Tỷ lệ nền cần thuộc nhóm đối tượng đang được chọn hoặc điều kiện đang xét. Tỷ lệ trong toàn hệ thống có thể khác tỷ lệ trong một nhóm đã qua bước sàng lọc trước đó.

Nếu nhóm đã được chọn dựa vào cùng một dấu hiệu, cần mô hình hóa bước chọn để tránh vừa dùng một tiên nghiệm đã phản ánh bằng chứng, vừa cập nhật lại chính bằng chứng đó.

### 10.5. Xem hậu nghiệm là chân lý chắc chắn

Hậu nghiệm là kết quả của các tiên nghiệm, khả năng bằng chứng và giả thiết mô hình đã dùng. Các đại lượng đầu vào có thể được ước lượng chưa chính xác hoặc thay đổi theo thời gian.

Định lý Bayes bảo đảm tính nhất quán của phép tính xác suất khi đầu vào và mô hình được xác định. Nó không tự bảo đảm mô hình đã biểu diễn đủ thực tế.

### 10.6. Suy ra quan hệ nhân quả chỉ từ Bayes

Công thức cho phép suy luận từ một triệu chứng tới giả thuyết nguyên nhân, nhưng không tự chứng minh rằng thay đổi nguyên nhân đó sẽ tạo một tác động cụ thể. Quan hệ nhân quả cần thêm cấu trúc hoặc bằng chứng phù hợp.

## 11. Quy trình giải một bài Bayes

Một cách làm có thể kiểm tra được gồm:

1. Đặt tên rõ cho giả thuyết \(H\) và bằng chứng \(E\).
2. Viết câu hỏi cần tìm dưới dạng \(P(H\mid E)\).
3. Ghi riêng tiên nghiệm \(P(H)\), khả năng \(P(E\mid H)\) và \(P(E\mid H^c)\), hoặc bảng nhiều giả thuyết.
4. Tính xác suất bằng chứng bằng cách cộng các nhánh rời nhau.
5. Kiểm tra mẫu số dương rồi chuẩn hóa.
6. Đối chiếu với bảng số đếm hoặc odds nếu cần.
7. Diễn giải kết quả trong đúng nhóm đã quan sát bằng chứng.

Hai phép kiểm tra trực giác hữu ích:

- Nếu \(P(E\mid H)>P(E\mid H^c)\) và tiên nghiệm nằm giữa 0 và 1, bằng chứng phải làm hậu nghiệm tăng so với tiên nghiệm.
- Nếu hai khả năng bằng nhau và dương, hậu nghiệm phải giữ nguyên.

Các kiểm tra này không thay phép tính, nhưng giúp phát hiện việc đảo điều kiện hoặc chuẩn hóa sai.

## 12. Bài tập tự kiểm tra

### Bài 1: Tỷ lệ nền khác

Một nhóm có 20% thư rác. Bộ lọc đánh dấu 90% thư rác và 5% thư bình thường. Tính xác suất một thư bị đánh dấu là thư rác.

**Gợi ý đối chiếu:**

\[
\frac{0{,}9\cdot0{,}2}{0{,}9\cdot0{,}2+0{,}05\cdot0{,}8}
=\frac9{11}\approx81{,}82\%.
\]

### Bài 2: Bằng chứng không cung cấp thông tin

Cho \(P(H)=0{,}3\), \(P(E\mid H)=0{,}4\), \(P(E\mid H^c)=0{,}4\). Tính hậu nghiệm.

**Gợi ý đối chiếu:** \(P(E)=0{,}4\), nên hậu nghiệm bằng \(0{,}3\), giữ nguyên tiên nghiệm. Tỷ số khả dĩ bằng 1.

### Bài 3: Bằng chứng chỉ có dưới một giả thuyết

Cho \(P(H)=0{,}1\), \(P(E\mid H)=0{,}2\), \(P(E\mid H^c)=0\). Tính \(P(H\mid E)\).

**Gợi ý đối chiếu:** \(P(E)=0{,}02>0\), hậu nghiệm bằng 1. Kết luận phụ thuộc giả thiết xác suất bằng chứng dưới \(H^c\) thực sự bằng 0.

### Bài 4: Hai giả thuyết, ba con số

Có \(P(H)=1/4\), \(P(E\mid H)=2/3\), \(P(E\mid H^c)=1/3\). Tính hậu nghiệm bằng công thức trực tiếp hoặc odds.

**Gợi ý đối chiếu:** Tử số \(1/6\), mẫu số \(1/6+1/4=5/12\), nên hậu nghiệm bằng \(2/5\). Odds tiên nghiệm \(1/3\) nhân tỷ số khả dĩ 2 cho odds hậu nghiệm \(2/3\), cũng tương ứng xác suất \(2/5\).

### Bài 5: Bằng chứng bị lặp

Một hệ thống hiển thị cùng một cảnh báo ở hai màn hình. Có được coi là hai bằng chứng độc lập để cập nhật Bayes hai lần không?

**Gợi ý đối chiếu:** Không. Hai lần hiển thị có thể chỉ là cùng một biến cố. Cần mô hình hóa nguồn thông tin và sự phụ thuộc, thay vì đếm số nơi xuất hiện cảnh báo.

## 13. Những điều cần nắm vững

Bayes chuyển hướng điều kiện bằng cách nhân khả năng của bằng chứng với tiên nghiệm rồi chuẩn hóa theo xác suất toàn bộ của bằng chứng. Việc đảo \(P(E\mid H)\) thành \(P(H\mid E)\) cần các thành phần này; không thể đổi chỗ ký hiệu trực tiếp.

Xác suất nền quyết định lượng trường hợp đến từ mỗi nhóm. Một tỷ lệ báo nhầm nhỏ trên nhóm rất lớn vẫn có thể chi phối các trường hợp bị đánh dấu. Vì vậy, cùng một bằng chứng và cùng đặc tính bộ lọc có thể tạo hậu nghiệm rất khác giữa các quần thể.

Dạng odds mô tả bằng chứng như một hệ số nhân, còn bảng tần số cho thấy rõ các nhóm ở tử và mẫu. Khi có nhiều bằng chứng, cần tránh đếm lặp và chỉ nhân các khả năng theo giả thiết độc lập có điều kiện đã được nêu rõ. Kết quả cuối cùng luôn cần được diễn giải trong phạm vi mô hình và quần thể đã chọn.