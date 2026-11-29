# Xây dựng mô hình xác suất và kiểm tra giả thiết độc lập

Trong một hệ thống phần mềm, nhiều đại lượng không thể biết chắc trước khi quan sát: yêu cầu tiếp theo có trúng bộ nhớ đệm không, hai máy chủ có cùng lỗi không, mã định danh có va chạm không hoặc một tác vụ mất bao lâu. Mô hình xác suất giúp biểu diễn sự không chắc chắn đó bằng biến ngẫu nhiên, biến cố và phân phối.

Một giả thiết đặc biệt có ảnh hưởng lớn là **độc lập**. Nhờ độc lập, ta có thể nhân các xác suất, cộng phương sai thuận tiện hoặc xây dựng những thuật toán đơn giản. Nhưng hai thành phần được cài đặt riêng không nhất thiết độc lập về xác suất. Chúng có thể cùng chịu tải, cùng dùng một nguồn điện hoặc cùng phụ thuộc vào một dịch vụ khác.

Trong chương **Mô hình và thực hành**, mục tiêu là xây mô hình có giả thiết rõ ràng, suy ra hệ quả của giả thiết và dùng dữ liệu để kiểm tra mức độ phù hợp. Lập luận xác suất cần được nối với tập hợp, hàm, lượng từ và cách thu thập quan sát.

## 1. Xác định phép thử và đơn vị quan sát

Trước khi viết một xác suất, hãy xác định điều gì được coi là một lần thử.

Ví dụ, ta gửi một cặp phép kiểm tra đến hai bản sao của một dịch vụ và ghi nhận cả hai kết quả. Một lần thử là **một cặp kiểm tra trong cùng một khoảng môi trường**, không phải một dòng log bất kỳ.

Gọi:

- `F1`: bản sao thứ nhất trả lỗi.
- `F2`: bản sao thứ hai trả lỗi.
- `Z`: trạng thái môi trường trong lần thử, chẳng hạn bình thường hoặc quá tải.

Cần xác định thêm:

1. “Lỗi” là mã lỗi, hết thời gian chờ hay sai kết quả nghiệp vụ?
2. Hai phép kiểm tra có cùng hạn thời gian không?
3. Có quan sát đủ cả hai kết quả ở mọi lần thử không?
4. Các lần thử được chọn theo lịch cố định, ngẫu nhiên hay chỉ lúc có sự cố?
5. Các lần thử liên tiếp có thể dùng chung một giai đoạn quá tải không?

Định nghĩa khác nhau tạo ra biến cố khác nhau. Chỉ thu log khi có lỗi cũng tạo một tập quan sát khác so với ghi nhận mọi lần thử.

## 2. Từ không gian mẫu đến phân phối chung

Một mô hình xác suất có ba thành phần:

\[
(\Omega,\mathcal F,P),
\]

trong đó `Ω` là không gian kết quả, \(\mathcal F\) là tập các biến cố được xét và `P` gán xác suất cho chúng. Với một mô hình hữu hạn đơn giản, có thể lấy mọi tập con của `Ω` làm biến cố.

Nếu chỉ ghi nhận hai kết quả lỗi hoặc không lỗi, ta có thể dùng:

\[
\Omega=\{(0,0),(0,1),(1,0),(1,1)\},
\]

với `1` là lỗi và `0` là không lỗi. Biến ngẫu nhiên là một hàm trên không gian mẫu:

\[
X_1(\omega)=\text{tọa độ thứ nhất},
\qquad
X_2(\omega)=\text{tọa độ thứ hai}.
\]

Khi đó \(F_1=\{X_1=1\}\), \(F_2=\{X_2=1\}\).

Để mô hình đầy đủ, cần gán xác suất cho bốn kết quả, không chỉ liệt kê chúng:

| Kết quả | Xác suất |
| --- | --- |
| `(0, 0)` | \(p_{00}\) |
| `(0, 1)` | \(p_{01}\) |
| `(1, 0)` | \(p_{10}\) |
| `(1, 1)` | \(p_{11}\) |

Các điều kiện bắt buộc là:

\[
p_{ij}\ge0,
\qquad
p_{00}+p_{01}+p_{10}+p_{11}=1.
\]

Xác suất biên được suy ra từ phân phối chung:

\[
P(F_1)=p_{10}+p_{11},
\qquad
P(F_2)=p_{01}+p_{11}.
\]

Không được tự gán bốn kết quả cùng xác suất chỉ vì có bốn phần tử trong không gian mẫu. Tính đồng khả năng phải đến từ cơ chế sinh hoặc một giả thiết được nêu rõ.

## 3. Biết xác suất biên chưa đủ để biết sự phụ thuộc

Giả sử hai bản sao đều có xác suất lỗi `0.1`. Có nhiều phân phối chung thỏa thông tin này.

| Mô hình | \(P(F_1\cap F_2)\) | Diễn giải |
| --- | --- | --- |
| Lỗi độc lập | `0.01` | Lỗi của một bản sao không đổi xác suất lỗi của bản sao kia |
| Hai bản sao luôn lỗi cùng nhau | `0.1` | Có một biến cố chung quyết định cả hai |
| Hai bản sao không bao giờ cùng lỗi | `0` | Trong mô hình, hai lỗi loại trừ nhau |

Cả ba mô hình đều có cùng hai xác suất biên. Tuy nhiên, xác suất cả hai bản sao đều không phục vụ được có thể khác nhau mười lần hoặc bằng 0.

Nói tổng quát, với \(P(A)=a\), \(P(B)=b\), xác suất giao chỉ bị chặn bởi:

\[
\max(0,a+b-1)\le P(A\cap B)\le\min(a,b).
\]

Độc lập bổ sung một điều kiện đặc biệt: \(P(A\cap B)=ab\). Đây là một lựa chọn cấu trúc của mô hình, không tự suy ra từ các xác suất biên.

## 4. Định nghĩa độc lập và những cách diễn đạt tương đương

Hai biến cố `A`, `B` độc lập khi:

\[
\boxed{P(A\cap B)=P(A)P(B)}.
\]

Nếu \(P(B)>0\), điều kiện này tương đương:

\[
P(A\mid B)=P(A).
\]

Nghĩa là biết `B` đã xảy ra không làm thay đổi xác suất của `A` trong mô hình.

Nếu `A`, `B` độc lập thì `A` và \(B^c\), \(A^c\) và `B`, cũng như \(A^c\) và \(B^c\) đều độc lập. Ví dụ:

\[
P(A\cap B^c)
=P(A)-P(A\cap B)
=P(A)(1-P(B)).
\]

Đối với biến ngẫu nhiên rời rạc `X`, `Y`, độc lập nghĩa là:

\[
P(X=x,Y=y)=P(X=x)P(Y=y)
\]

cho mọi cặp giá trị. Tổng quát hơn, cần phân phối chung phân tích thành tích trên các tập giá trị phù hợp. Không đủ để kiểm tra một cặp giá trị thuận tiện nếu biến có nhiều hơn hai mức.

### Độc lập không phải xung khắc

Nếu `A`, `B` xung khắc thì \(A\cap B=\varnothing\), nên \(P(A\cap B)=0\). Nếu cả \(P(A)>0\) và \(P(B)>0\), tích \(P(A)P(B)>0\), vì vậy hai biến cố không độc lập.

Ví dụ, trong một lần tung xúc xắc đều, “ra 1” và “ra 2” xung khắc. Biết đã ra 1 làm xác suất ra 2 bằng 0, thay vì `1/6`.

### Không tương quan chưa đủ cho độc lập

Nếu các mômen cần thiết tồn tại, độc lập dẫn đến hiệp phương sai bằng 0. Chiều ngược lại không đúng nói chung.

Cho `X` nhận đều các giá trị `-1, 0, 1`, và \(Y=X^2\). Ta có:

\[
E[X]=0,\qquad E[XY]=E[X^3]=0,
\]

nên \(\operatorname{Cov}(X,Y)=0\). Tuy nhiên, biết `X` là biết hoàn toàn `Y`, nên chúng phụ thuộc.

Riêng với hai biến chỉ báo Bernoulli, hiệp phương sai bằng 0 tương đương với đẳng thức xác suất giao và do đó với độc lập. Không được mở rộng tính chất riêng này sang mọi loại biến ngẫu nhiên.

## 5. Độc lập từng đôi chưa đủ cho cả một họ biến

Cho `U`, `V` là hai bit đều và độc lập, đặt:

\[
W=U\oplus V,
\]

trong đó `⊕` là phép XOR. Bốn kết quả đồng khả năng là:

| `U` | `V` | `W` | Xác suất |
| --- | --- | --- | --- |
| 0 | 0 | 0 | `1/4` |
| 0 | 1 | 1 | `1/4` |
| 1 | 0 | 1 | `1/4` |
| 1 | 1 | 0 | `1/4` |

Mỗi cặp trong ba biến là độc lập. Nhưng cả ba không độc lập đồng thời:

\[
P(U=1,V=1,W=1)=0
\ne\frac12\cdot\frac12\cdot\frac12.
\]

Với một họ biến cố \(A_1,\ldots,A_k\), độc lập đồng thời yêu cầu:

\[
P\left(\bigcap_{i\in I}A_i\right)
=\prod_{i\in I}P(A_i)
\]

cho mọi tập chỉ số con không rỗng `I`. Chỉ kiểm tra các tập con có hai phần tử là kiểm tra độc lập từng đôi.

Điều này quan trọng khi tính xác suất nhiều thành phần cùng lỗi: không thể tự nhân `k` xác suất chỉ vì mọi cặp được thấy là không tương quan hoặc dường như độc lập.

## 6. Độc lập có điều kiện và nguyên nhân chung

Hai biến cố `A`, `B` độc lập có điều kiện theo biến rời rạc `Z` nếu, với mỗi `z` có \(P(Z=z)>0\):

\[
P(A\cap B\mid Z=z)
=P(A\mid Z=z)P(B\mid Z=z).
\]

Ký hiệu thường dùng là:

\[
A\perp B\mid Z.
\]

Điều này không kéo theo \(A\perp B\), và độc lập không điều kiện cũng không tự kéo theo độc lập sau khi điều kiện hóa.

### Ví dụ: hai bản sao cùng chịu tải môi trường

Xét mô hình:

| Trạng thái `Z` | \(P(Z)\) | Xác suất lỗi của mỗi bản sao khi biết `Z` |
| --- | --- | --- |
| Bình thường | `0.8` | `0.05` |
| Quá tải | `0.2` | `0.50` |

Giả sử hai bản sao độc lập **khi đã biết trạng thái `Z`**, và có cùng xác suất lỗi trong từng trạng thái. Bằng công thức xác suất toàn phần:

\[
P(F_1)=P(F_2)
=0.8\cdot0.05+0.2\cdot0.50=0.14.
\]

Xác suất cả hai lỗi là:

\[
\begin{aligned}
P(F_1\cap F_2)
&=\sum_zP(Z=z)P(F_1\cap F_2\mid Z=z)\\
&=0.8\cdot0.05^2+0.2\cdot0.50^2\\
&=0.052.
\end{aligned}
\]

Nếu bỏ qua môi trường và giả thiết độc lập trực tiếp, ta sẽ tính:

\[
0.14^2=0.0196,
\]

thấp hơn đáng kể so với `0.052` của mô hình có trạng thái chung.

Phân phối chung không điều kiện là:

| | Bản sao 2 lỗi | Bản sao 2 không lỗi | Tổng |
| --- | --- | --- | --- |
| Bản sao 1 lỗi | `0.052` | `0.088` | `0.140` |
| Bản sao 1 không lỗi | `0.088` | `0.772` | `0.860` |
| Tổng | `0.140` | `0.860` | `1.000` |

Một lần thấy bản sao 1 lỗi cũng làm thay đổi thông tin về môi trường. Vì vậy:

\[
P(F_2\mid F_1)=\frac{0.052}{0.14}\approx0.3714,
\]

không phải `0.14`.

### Vì sao trộn các môi trường tạo ra phụ thuộc?

Đặt \(q(Z)=P(F_i\mid Z)\). Theo các giả thiết trên:

\[
P(F_1\cap F_2)=E[q(Z)^2],
\qquad P(F_i)=E[q(Z)].
\]

Do đó:

\[
P(F_1\cap F_2)-P(F_1)P(F_2)
=\operatorname{Var}(q(Z))\ge0.
\]

Trong ví dụ, chênh lệch là `0.052 - 0.0196 = 0.0324`. Mô hình chỉ trở lại độc lập không điều kiện theo công thức này khi xác suất lỗi theo môi trường không dao động, trừ các khác biệt trên tập xác suất bằng 0.

Lập luận cho thấy vì sao hai triển khai tách biệt vẫn có thể lỗi cùng nhau: sự tách biệt mã nguồn chưa loại bỏ các biến môi trường chung.

## 7. Điều kiện hóa cũng có thể tạo phụ thuộc

Quay lại ví dụ `U`, `V` độc lập và \(W=U\oplus V\). Nếu chỉ giữ các quan sát có `W = 0`, hai bit phải bằng nhau:

\[
P(U=1,V=1\mid W=0)=\frac12,
\]

trong khi:

\[
P(U=1\mid W=0)P(V=1\mid W=0)
=\frac12\cdot\frac12=\frac14.
\]

Việc lọc theo một kết quả chung đã tạo phụ thuộc trong tập dữ liệu được giữ lại.

Một biểu hiện trong hệ thống là chỉ phân tích các yêu cầu “đã chậm” rồi tìm quan hệ giữa hai nguồn độ trễ. Điều kiện chọn mẫu có thể làm hai nguồn trông phụ thuộc dù trước khi lọc chúng độc lập theo mô hình. Cần phân biệt thay đổi phân phối do chọn mẫu với quan hệ ban đầu trong toàn bộ yêu cầu.

## 8. Xây mô hình sinh thay vì chỉ viết một tích xác suất

Một cách tổ chức mô hình hai bản sao là mô tả quá trình sinh:

1. Sinh trạng thái `Z` theo phân phối môi trường.
2. Khi đã biết `Z`, sinh kết quả bản sao 1 với xác suất lỗi `q1(Z)`.
3. Khi đã biết `Z`, sinh kết quả bản sao 2 với xác suất lỗi `q2(Z)`, độc lập với bước 2 theo giả thiết.

Phân phối chung tương ứng là:

\[
P(Z=z,X_1=x_1,X_2=x_2)
=P(Z=z)P(X_1=x_1\mid Z=z)P(X_2=x_2\mid Z=z).
\]

Cách viết này làm rõ giả thiết nào tạo ra phép nhân. Nếu không có độc lập có điều kiện, quy tắc nhân tổng quát phải là:

\[
P(Z,X_1,X_2)
=P(Z)P(X_1\mid Z)P(X_2\mid X_1,Z),
\]

với các xác suất có điều kiện được hiểu tại các trường hợp có mẫu số dương.

Trong mã giả:

```text
for each paired trial:
    z = sampleEnvironment()
    fail1 = sampleBernoulli(q1[z])
    fail2 = sampleBernoulli(q2[z])
    record(z, fail1, fail2)
```

Các lần lấy mẫu Bernoulli phải được thiết kế theo giả thiết của mô hình. Dùng cùng một số ngẫu nhiên `u` rồi đặt cả `fail1` và `fail2` bằng điều kiện `u < q` sẽ tạo ra phụ thuộc hoàn toàn trong trường hợp hai ngưỡng bằng nhau.

Cũng không nên đặt lại cùng một seed trước từng kết quả rồi gọi đó là hai phép thử độc lập. Seed cố định có ích để tái lập, nhưng cách sử dụng chuỗi giả ngẫu nhiên vẫn phải phù hợp với thiết kế thí nghiệm.

Mô phỏng đúng một mô hình độc lập chỉ kiểm tra chương trình mô phỏng và hệ quả của mô hình đó. Nó chưa kiểm tra được giả thiết độc lập của hệ thống thật nếu không dùng dữ liệu hoặc cơ chế từ hệ thống thật.

## 9. Kiểm tra độc lập bằng dữ liệu quan sát

Giả sử thu được `N = 1000` cặp kết quả như sau:

| | Bản sao 2 lỗi | Bản sao 2 không lỗi | Tổng |
| --- | --- | --- | --- |
| Bản sao 1 lỗi | 52 | 88 | 140 |
| Bản sao 1 không lỗi | 88 | 772 | 860 |
| Tổng | 140 | 860 | 1000 |

Bảng này là dữ liệu minh họa, không phải một kết quả đo thực tế được khẳng định. Các ước lượng là:

\[
\widehat P(F_1)=\widehat P(F_2)=0.14,
\qquad
\widehat P(F_1\cap F_2)=0.052.
\]

Sai khác thực nghiệm:

\[
\widehat\delta
=\widehat P(F_1\cap F_2)
-\widehat P(F_1)\widehat P(F_2)
=0.0324.
\]

Một tỷ số dễ diễn giải là:

\[
\frac{\widehat P(F_2\mid F_1)}{\widehat P(F_2)}
\approx\frac{0.3714}{0.14}\approx2.65.
\]

Tỷ số cho thấy mức độ phụ thuộc có ý nghĩa đối với bài toán. Tuy nhiên, bảng mẫu hữu hạn luôn có dao động: để suy luận về phân phối tạo dữ liệu, cần xét thiết kế lấy mẫu và độ bất định.

### 9.1. Giả thuyết thống kê

Một kiểm định có thể đặt:

\[
H_0:\;F_1\text{ và }F_2\text{ độc lập},
\qquad
H_1:\;F_1\text{ và }F_2\text{ phụ thuộc}.
\]

Khi kiểm tra một bảng nhiều mức, `H0` là phân phối chung bằng tích các phân phối biên cho mọi ô, không chỉ một ô tùy chọn.

Dưới giả thuyết độc lập, tần số kỳ vọng ở ô `(i, j)` được ước lượng bằng:

\[
E_{ij}=\frac{O_{i\cdot}O_{\cdot j}}{N},
\]

với `O` là số đếm quan sát. Bảng minh họa cho:

\[
E_{11}=19.6,
\quad E_{10}=E_{01}=120.4,
\quad E_{00}=739.6.
\]

Tần số cùng lỗi là 52, cao hơn đáng kể so với 19.6 được dự đoán bởi tích các biên mẫu.

### 9.2. Thống kê chi bình phương Pearson

Một thống kê thường dùng là:

\[
\chi^2=\sum_{i,j}\frac{(O_{ij}-E_{ij})^2}{E_{ij}}.
\]

Với bảng `2 × 2` và các điều kiện tiệm cận phù hợp, dưới `H0`, thống kê có phân phối xấp xỉ chi bình phương với một bậc tự do. Với bảng `r × c`, số bậc tự do thường là `(r - 1)(c - 1)` trong mô hình độc lập tiêu chuẩn không có ràng buộc đặc biệt ở các ô.

Quy trình sử dụng cần bao gồm:

1. Chọn mức ý nghĩa và phương pháp trước khi nhìn kết quả kiểm định.
2. Kiểm tra các cặp quan sát có thể được coi là độc lập giữa các lần thử hay không.
3. Kiểm tra các tần số kỳ vọng có đủ để xấp xỉ chi bình phương hợp lý hay không.
4. Tính thống kê và p-value theo phân phối tham chiếu.
5. Báo cáo cả độ lớn của sai khác và độ bất định, thay vì chỉ kết luận từ một ngưỡng p-value.

Với bảng thưa, có thể cần kiểm định chính xác như Fisher cho bảng `2 × 2`, hoặc phương pháp mô phỏng theo thiết kế lấy mẫu phù hợp. Không nên áp dụng máy móc một công thức tiệm cận khi phần lớn ô có rất ít dữ liệu.

### 9.3. Không bác bỏ chưa phải chứng minh độc lập

Có hai kết luận khác nhau:

- **Bác bỏ `H0`:** dữ liệu không phù hợp với mô hình độc lập ở mức kiểm định đã chọn, trong các giả thiết của quy trình.
- **Không bác bỏ `H0`:** bằng chứng hiện có chưa đủ để phát hiện phụ thuộc theo phép kiểm định đó.

Kết luận thứ hai không chứng minh độc lập. Dữ liệu có thể quá ít, biến cố quá hiếm hoặc dạng phụ thuộc nằm ngoài thứ mà phép kiểm tra đã xem xét.

p-value cũng không phải xác suất `H0` đúng. Nó đánh giá mức độ cực đoan của dữ liệu theo một mô hình giả định, không gán trực tiếp xác suất đúng cho giả thuyết.

Nếu mục tiêu thực hành là coi hai biến “đủ gần độc lập”, cần định nghĩa ngưỡng sai khác chấp nhận được, chẳng hạn mức tăng xác suất cùng lỗi không quá một giá trị cụ thể, rồi đánh giá khoảng bất định hoặc thiết kế kiểm định tương đương phù hợp. Một kết quả không có ý nghĩa thống kê chưa tự đáp ứng yêu cầu đó.

## 10. Kiểm tra đúng loại độc lập cần dùng

### Độc lập giữa hai thành phần trong cùng lần thử

Bảng liên hợp ở trên xét quan hệ giữa kết quả của hai bản sao trong một cặp. Nó trả lời câu hỏi về phụ thuộc đồng thời giữa hai thành phần.

### Độc lập giữa các lần thử theo thời gian

Đây là câu hỏi khác. Một giai đoạn quá tải kéo dài có thể tạo chuỗi nhiều cặp cùng lỗi liên tiếp. Khi đó, coi 1000 cặp là 1000 quan sát độc lập có thể đánh giá thấp độ bất định.

Có thể cần:

- Xem biểu đồ theo thời gian và tự tương quan ở các độ trễ phù hợp.
- Phân nhóm theo đợt sự cố, máy, phiên hoặc khách hàng.
- Dùng cách ước lượng độ bất định có xét cụm hoặc khối thời gian.
- Điều chỉnh cách lấy mẫu để phù hợp với câu hỏi và cơ chế dữ liệu.

Một chuỗi có tự tương quan bằng 0 ở một số độ trễ vẫn chưa được chứng minh độc lập hoàn toàn. Tương tự, hai cột dữ liệu không có tương quan tuyến tính chưa đủ để kết luận không phụ thuộc.

### Độc lập có điều kiện

Nếu mô hình dựa vào \(F_1\perp F_2\mid Z\), cần kiểm tra sự phụ thuộc trong các mức hoặc mô hình điều kiện theo `Z`, thay vì chỉ kiểm tra bảng gộp.

Ở ví dụ trạng thái chung, bảng gộp phụ thuộc là điều mô hình dự đoán, không phải bằng chứng chống lại giả thiết độc lập có điều kiện. Ngược lại, chia nhóm quá thô có thể vẫn để lại biến môi trường chung chưa được giải thích; chia quá nhỏ lại có thể làm mỗi nhóm thiếu dữ liệu.

## 11. Những nguồn sai lệch khi kiểm tra giả thiết

| Tình huống | Hệ quả có thể xảy ra | Cách xử lý phù hợp |
| --- | --- | --- |
| Chỉ ghi lại yêu cầu có lỗi | Mất mẫu số của tỷ lệ lỗi và đổi phân phối chọn mẫu | Ghi nhận cả thành công, lỗi và quy tắc lấy mẫu |
| Chỉ thử bản sao 2 sau khi bản sao 1 lỗi | Không quan sát đầy đủ bảng hai kết quả | Phân tích theo cơ chế thử lại hoặc thiết kế phép đo cặp riêng |
| Gộp nhiều mức tải | Tạo phụ thuộc do trạng thái chung | Mô hình hóa hoặc phân tầng theo biến liên quan |
| Nhiều dòng log từ cùng sự cố | Thổi phồng số quan sát độc lập | Xác định cụm và đơn vị phân tích |
| Tìm rất nhiều cặp rồi chỉ báo cặp có p-value nhỏ | Tăng khả năng phát hiện tình cờ | Xác định kế hoạch và xử lý nhiều phép kiểm định |
| Chọn khoảng thời gian sau khi thấy kết quả | Kết luận phụ thuộc vào chọn mẫu có lợi | Nêu rõ quy tắc chọn dữ liệu, dùng dữ liệu kiểm tra riêng |
| Không quan sát biến cố hiếm | Dễ nhầm xác suất nhỏ với xác suất bằng 0 | Báo cỡ mẫu và cận bất định phù hợp |

Đặc biệt, dữ liệu thử lại cần cẩn thận: nếu lần hai chỉ được thực hiện khi lần một lỗi, tỷ lệ lỗi ở lần hai là một xác suất có điều kiện theo cơ chế lựa chọn. Nó không trực tiếp bằng xác suất biên của bản sao thứ hai trong toàn bộ yêu cầu.

## 12. Một quy trình xây và kiểm tra mô hình

1. **Định nghĩa câu hỏi:** ví dụ xác suất hai bản sao cùng không phục vụ được trong một cặp kiểm tra.
2. **Chọn đơn vị quan sát:** một cặp, một yêu cầu, một phiên hay một khoảng thời gian.
3. **Định nghĩa biến và miền:** lỗi nhị phân, độ trễ không âm, trạng thái tải hữu hạn.
4. **Mô tả cơ chế sinh:** thứ tự lấy mẫu, biến chung, quan hệ điều kiện và các sự kiện không được quan sát.
5. **Viết phân phối chung hoặc phép phân tích nhân:** đánh dấu rõ phép phân tích nào là quy tắc xác suất, phép nào cần giả thiết độc lập.
6. **Kiểm tra tính hợp lệ:** xác suất không âm, tổng bằng 1, các biên và điều kiện biên phù hợp.
7. **Suy ra hệ quả kiểm tra được:** tần số cùng lỗi, phân phối số lỗi, quan hệ theo tải hoặc theo thời gian.
8. **Thu thập và phân tích dữ liệu:** tách ảnh hưởng chọn mẫu, phụ thuộc theo cụm và độ bất định.
9. **Điều chỉnh mô hình nếu cần:** thêm biến chung, thay phân phối hoặc bỏ phép phân tích độc lập không được dữ liệu hỗ trợ.
10. **Báo cáo phạm vi sử dụng:** mô hình áp dụng cho hệ thống, giai đoạn và chế độ tải nào; kết luận có loại bảo đảm gì.

Không cần bắt đầu bằng mô hình phức tạp nhất. Một mô hình đơn giản với giả thiết được ghi rõ, hệ quả được kiểm tra và giới hạn được hiểu thường có ích hơn một mô hình nhiều tham số nhưng không thể đối chiếu.

## 13. Bài tập tự kiểm tra

1. Cho \(P(A)=0.3\), \(P(B)=0.4\). Hãy xác định khoảng giá trị có thể của \(P(A\cap B)\), rồi xác định giá trị tương ứng với độc lập.
2. Chứng minh nếu `A`, `B` độc lập thì \(A^c\), \(B^c\) độc lập.
3. Trong mô hình hai trạng thái, tính xác suất ít nhất một bản sao không lỗi. So sánh với kết quả thu được nếu nhân hai xác suất lỗi biên.
4. Dùng định lý Bayes để tính xác suất môi trường quá tải khi đã biết bản sao thứ nhất lỗi. Giải thích tại sao thông tin này làm tăng xác suất lỗi của bản sao còn lại.
5. Chỉ biết ba biến cố độc lập từng đôi có đủ để nhân ba xác suất không? Dùng bảng XOR để lập phản ví dụ.
6. Nếu bảng dữ liệu chỉ chứa những yêu cầu đã được thử lại, bạn có thể ước lượng trực tiếp xác suất lỗi biên của lần đầu trong toàn bộ yêu cầu không? Cần thêm thông tin nào?
7. Một kiểm định không bác bỏ độc lập với 30 cặp quan sát. Điều gì còn thiếu để coi sai khác đủ nhỏ cho một yêu cầu về độ tin cậy nghiêm ngặt?

Giả thiết độc lập là một phát biểu về phân phối chung. Nó cần được biện minh bằng cơ chế sinh, đối chiếu với dữ liệu thích hợp và dùng trong đúng phạm vi. Khi viết một tích xác suất, hãy luôn xác định điều gì cho phép phép nhân đó và hậu quả sẽ ra sao nếu giả thiết không đúng.