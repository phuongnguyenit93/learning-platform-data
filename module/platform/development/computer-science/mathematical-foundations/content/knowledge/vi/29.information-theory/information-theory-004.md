# Thông tin tương hỗ và mức độ phụ thuộc

Khi quan sát một biến ngẫu nhiên `Y`, ta có thể biết thêm điều gì về biến `X`? **Thông tin tương hỗ** (*mutual information*, MI) đo lượng thông tin trung bình mà hai biến chia sẻ: nó cho biết mức độ không chắc chắn về `X` giảm đi bao nhiêu khi biết `Y`, hoặc ngược lại. Nếu hai biến độc lập, biết biến này không giúp dự đoán biến kia và thông tin tương hỗ bằng 0. Nếu chúng phụ thuộc, thông tin tương hỗ dương trong trường hợp thông thường có entropy hữu hạn.

Thông tin tương hỗ là một thước đo phụ thuộc tổng quát, có thể nhận ra cả quan hệ phi tuyến mà hệ số tương quan Pearson không phát hiện được. Nó được dùng trong chọn đặc trưng, nén dữ liệu, truyền thông, phân tích mạng và đánh giá mức thông tin của một phép đo. Bài học thuộc chương **Lý thuyết thông tin** của module `COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS`, nơi entropy và các đại lượng xác suất giúp định lượng cấu trúc thông tin. Ta sẽ xây dựng MI từ entropy, liên hệ nó với phân kỳ KL, xét tính chất quan trọng và tính toán qua ví dụ.

## 1. Từ độ bất định đến thông tin tương hỗ

Entropy của biến ngẫu nhiên rời rạc `X` đo độ bất định trung bình của biến đó:

\[
\boxed{H(X)=-\sum_xp_X(x)\log_2p_X(x).}
\]

Quy ước `0 log₂ 0 = 0`. Nếu `X` có hai kết quả đồng xác suất, entropy bằng 1 bit; nếu `X` luôn nhận một giá trị, entropy bằng 0.

Khi biết thêm `Y`, độ bất định còn lại về `X` được đo bằng **entropy có điều kiện**:

\[
\boxed{H(X\mid Y)=\sum_y p_Y(y)H(X\mid Y=y).}
\]

Thông tin tương hỗ là phần entropy được giảm đi nhờ quan sát `Y`:

\[
\boxed{I(X;Y)=H(X)-H(X\mid Y).}
\]

Diễn giải:

- `H(X)`: độ bất định về `X` trước khi quan sát `Y`.
- `H(X|Y)`: độ bất định trung bình còn lại về `X` sau khi biết `Y`.
- `I(X;Y)`: lượng thông tin trung bình mà `Y` cung cấp về `X`.

Do vai trò của `X` và `Y` có thể đổi chỗ, ta cũng có:

\[
\boxed{I(X;Y)=H(Y)-H(Y\mid X).}
\]

Thông tin tương hỗ đo sự phụ thuộc thống kê đối xứng giữa hai biến, không xác định biến nào gây ra biến nào.

## 2. Công thức từ phân phối chung

Với hai biến rời rạc `X` và `Y`, gọi `p(x,y)=P(X=x,Y=y)` là phân phối chung, còn `p_X(x)` và `p_Y(y)` là các phân phối biên. Ta có:

\[
H(X)=-\sum_xp_X(x)\log_2p_X(x),
\]

và:

\[
H(X\mid Y)=-\sum_{x,y}p(x,y)
\log_2\frac{p(x,y)}{p_Y(y)}.
\]

Lấy hiệu hai đại lượng:

\[
\begin{aligned}
I(X;Y)
&=H(X)-H(X\mid Y)\\
&=\sum_{x,y}p(x,y)
\log_2\frac{p(x,y)}{p_X(x)p_Y(y)}.
\end{aligned}
\]

Vì vậy:

\[
\boxed{
I(X;Y)=\sum_{x,y}p(x,y)
\log_2\frac{p(x,y)}{p_X(x)p_Y(y)}.
}
\]

Chỉ cần xét các cặp `(x,y)` có `p(x,y)>0`; các số hạng có xác suất bằng 0 được quy ước đóng góp 0. Nếu mẫu số bằng 0 thì tử số tương ứng cũng bằng 0 đối với phân phối hợp lệ, nên cặp đó không đóng góp vào tổng.

Biểu thức so sánh phân phối chung `p(x,y)` với tích các phân phối biên `p_X(x)p_Y(y)`. Nếu hai biến độc lập, hai phân phối này bằng nhau tại mọi cặp kết quả có thể và MI bằng 0.

## 3. Quan hệ với phân kỳ Kullback–Leibler

Phân kỳ Kullback–Leibler (KL) giữa hai phân phối rời rạc `P` và `Q` là:

\[
D_{KL}(P\Vert Q)
=\sum_zP(z)\log_2\frac{P(z)}{Q(z)},
\]

với điều kiện `Q(z)>0` tại mọi điểm `P(z)>0`. Phân kỳ KL không đối xứng và không phải khoảng cách theo nghĩa metric.

Nếu lấy `P` là phân phối chung của `(X,Y)` và `Q` là tích các phân phối biên, ta được:

\[
\boxed{I(X;Y)=D_{KL}\big(P_{XY}\Vert P_XP_Y\big).}
\]

Do đó, thông tin tương hỗ đo mức khác biệt giữa:

- phân phối chung thực tế của hai biến;
- phân phối giả định nếu hai biến độc lập nhưng vẫn giữ nguyên các phân phối biên.

Nếu phân phối chung đúng bằng tích hai phân phối biên, MI bằng 0. Càng khác nhau theo phân kỳ KL, mức phụ thuộc thống kê càng lớn theo thước đo thông tin này.

## 4. Ví dụ độc lập: thông tin tương hỗ bằng 0

Giả sử `X` và `Y` là hai kết quả của hai phép thử độc lập, mỗi biến nhận 0 hoặc 1 với xác suất bằng nhau:

\[
P(X=0)=P(X=1)=\frac12,
\]

\[
P(Y=0)=P(Y=1)=\frac12.
\]

Vì độc lập, mỗi cặp kết quả có xác suất `1/4`:

| `X` | `Y` | `p(x,y)` | `p_X(x)p_Y(y)` |
|---:|---:|---:|---:|
| 0 | 0 | 0.25 | 0.25 |
| 0 | 1 | 0.25 | 0.25 |
| 1 | 0 | 0.25 | 0.25 |
| 1 | 1 | 0.25 | 0.25 |

Mỗi tỷ số trong log bằng 1, nên:

\[
I(X;Y)=\sum_{x,y}\frac14\log_2 1=0\text{ bit}.
\]

Biết `Y` không làm giảm độ bất định về `X`:

\[
H(X\mid Y)=H(X)=1\text{ bit}.
\]

## 5. Ví dụ phụ thuộc hoàn toàn

Giả sử `X` là bit công bằng và `Y=X`. Khi đó:

\[
P(X=0,Y=0)=\frac12,\qquad
P(X=1,Y=1)=\frac12,
\]

còn hai cặp `(0,1)` và `(1,0)` có xác suất 0.

Biết `Y` sẽ xác định chính xác `X`, do đó:

\[
H(X)=1,\qquad H(X\mid Y)=0.
\]

Suy ra:

\[
\boxed{I(X;Y)=1\text{ bit}.}
\]

Hai biến chia sẻ toàn bộ 1 bit thông tin của `X`. Đây là trường hợp phụ thuộc hoàn toàn trong mô hình bit công bằng.

## 6. Ví dụ tính tay: hai bit có tương quan nhiễu

Xét phân phối chung:

| `X` | `Y` | Xác suất |
|---:|---:|---:|
| 0 | 0 | 0.4 |
| 0 | 1 | 0.1 |
| 1 | 0 | 0.1 |
| 1 | 1 | 0.4 |

Phân phối biên của mỗi biến là:

\[
P(X=0)=P(X=1)=P(Y=0)=P(Y=1)=0.5.
\]

Nếu độc lập, xác suất mỗi cặp sẽ bằng `0.5×0.5=0.25`. Thay vào công thức MI:

\[
\begin{aligned}
I(X;Y)
={}&0.4\log_2\frac{0.4}{0.25}
+0.1\log_2\frac{0.1}{0.25}\\
&+0.1\log_2\frac{0.1}{0.25}
+0.4\log_2\frac{0.4}{0.25}\\
={}&0.8\log_2(1.6)+0.2\log_2(0.4)\\
\approx{}&\boxed{0.2781\text{ bit}.}
\end{aligned}
\]

Ta cũng có thể tính qua entropy có điều kiện. Khi biết `Y`, xác suất `X` trùng với `Y` là 0.8 và khác `Y` là 0.2. Vì vậy:

\[
H(X\mid Y)
=-0.8\log_2(0.8)-0.2\log_2(0.2)
\approx0.7219.
\]

Vì `H(X)=1` bit:

\[
I(X;Y)=1-0.7219\approx0.2781\text{ bit}.
\]

Kết quả hai cách tính trùng nhau.

## 7. Tính không âm và điều kiện độc lập

Phân kỳ KL luôn không âm:

\[
D_{KL}(P\Vert Q)\ge0,
\]

và bằng 0 khi hai phân phối bằng nhau (trên miền hỗ trợ thích hợp). Vì MI là phân kỳ KL giữa phân phối chung và tích phân phối biên:

\[
\boxed{I(X;Y)\ge0.}
\]

Hơn nữa:

\[
\boxed{I(X;Y)=0\iff X\text{ và }Y\text{ độc lập}.}
\]

Điều này đúng cho các biến ngẫu nhiên tổng quát khi MI được định nghĩa bằng KL giữa phân phối chung và tích phân phối biên; không đòi hỏi biến phải rời rạc. Với biến liên tục, cần dùng định nghĩa phân phối tổng quát thay vì chỉ công thức mật độ nếu không tồn tại mật độ.

Nếu MI hữu hạn và dương, hai biến phụ thuộc. Với biến rời rạc có entropy hữu hạn, MI luôn hữu hạn và điều kiện trên áp dụng trực tiếp.

## 8. Giới hạn trên của thông tin tương hỗ

Từ:

\[
I(X;Y)=H(X)-H(X\mid Y),
\]

và entropy có điều kiện không âm trong trường hợp rời rạc, ta có:

\[
I(X;Y)\le H(X).
\]

Do MI đối xứng, đồng thời:

\[
I(X;Y)\le H(Y).
\]

Vì thế:

\[
\boxed{0\le I(X;Y)\le\min(H(X),H(Y)).}
\]

Giới hạn trên cho biết một biến không thể cung cấp nhiều thông tin hơn tổng lượng bất định của biến kia. Với biến rời rạc hữu hạn, các entropy đều hữu hạn. Với biến liên tục, không dùng giới hạn này theo cách thay `H` bằng differential entropy vì differential entropy có thể âm; các quan hệ cần được diễn đạt bằng MI và điều kiện tồn tại phù hợp.

## 9. Thông tin tương hỗ có điều kiện

Khi đã biết một biến thứ ba `Z`, lượng thông tin mà `X` và `Y` còn chia sẻ được gọi là **thông tin tương hỗ có điều kiện**:

\[
\boxed{I(X;Y\mid Z)=H(X\mid Z)-H(X\mid Y,Z).}
\]

Với biến rời rạc:

\[
I(X;Y\mid Z)
=\sum_zp(z)I(X;Y\mid Z=z).
\]

Đại lượng này không âm. Nó đo mức phụ thuộc còn lại giữa `X` và `Y` sau khi cố định thông tin về `Z`.

Ví dụ, `X` và `Y` có thể cùng thay đổi vì cả hai đều chịu ảnh hưởng của `Z`. Khi đã biết `Z`, phần phụ thuộc giữa `X` và `Y` có thể giảm hoặc biến mất. Vì vậy, MI không điều kiện và MI có điều kiện trả lời hai câu hỏi khác nhau.

## 10. Quy tắc dây chuyền

Thông tin tương hỗ thỏa **quy tắc dây chuyền** (*chain rule*):

\[
\boxed{I(X;Y,Z)=I(X;Y)+I(X;Z\mid Y).}
\]

Trong đó `I(X;Y,Z)` là thông tin giữa `X` và cặp biến `(Y,Z)`. Ta có thể hiểu:

- `I(X;Y)`: thông tin thu được từ `Y`.
- `I(X;Z|Y)`: thông tin bổ sung thu được từ `Z` sau khi đã biết `Y`.

Quy tắc này cho thấy thông tin bổ sung phụ thuộc vào những gì đã biết. Nếu `Z` lặp lại hoàn toàn thông tin có trong `Y`, phần bổ sung có điều kiện có thể bằng 0.

Một dạng khác là:

\[
I(X;Y,Z)=I(X;Z)+I(X;Y\mid Z).
\]

Hai cách phân rã bằng nhau nhưng thứ tự thu nhận thông tin khác nhau.

## 11. Bất đẳng thức xử lý dữ liệu

Nếu `X→Y→Z` tạo thành một chuỗi Markov, nghĩa là khi đã biết `Y`, `Z` độc lập với `X`, thì **bất đẳng thức xử lý dữ liệu** (*Data Processing Inequality*, DPI) cho biết:

\[
\boxed{I(X;Z)\le I(X;Y).}
\]

Ý nghĩa: xử lý `Y` để tạo ra `Z` không thể làm tăng lượng thông tin về `X` trong điều kiện phép xử lý chỉ nhận `Y` và không có thêm nguồn thông tin bên ngoài.

Ví dụ, `X` là thông điệp gốc, `Y` là thông điệp sau khi truyền qua kênh nhiễu, `Z` là kết quả nén hoặc biến đổi chỉ dựa trên `Y`. Bước xử lý sau không thể khôi phục thông tin về `X` đã mất trong kênh trước đó.

DPI là một kết quả quan trọng khi đánh giá đặc trưng, phép biến đổi dữ liệu và chuỗi xử lý tín hiệu.

## 12. Thông tin tương hỗ trong trường hợp liên tục

Nếu `X` và `Y` có phân phối chung với mật độ `f_{XY}(x,y)` và các mật độ biên `f_X(x)`, `f_Y(y)`, thông tin tương hỗ được viết:

\[
\boxed{
I(X;Y)=\int_{\mathbb R^2}f_{XY}(x,y)
\log_2\frac{f_{XY}(x,y)}{f_X(x)f_Y(y)}\,dx\,dy.
}
\]

Tích phân chỉ lấy trên miền có mật độ chung dương; các điều kiện hỗ trợ và tính khả tích phải được hiểu theo định nghĩa phân kỳ KL. MI có thể hữu hạn hoặc vô hạn.

Nếu các differential entropy đều hữu hạn và các phép trừ có nghĩa, có thể viết:

\[
I(X;Y)=h(X)+h(Y)-h(X,Y),
\]

hoặc:

\[
I(X;Y)=h(X)-h(X\mid Y).
\]

Ở đây `h` là **entropy vi phân** (*differential entropy*). Khác với entropy rời rạc, entropy vi phân có thể âm và phụ thuộc vào đơn vị đo. Vì vậy, định nghĩa MI bằng KL là cách nền tảng và an toàn hơn; không nên áp dụng máy móc mọi trực giác về entropy rời rạc cho differential entropy.

## 13. Ví dụ Gaussian và hệ số tương quan

Nếu `(X,Y)` có phân phối chuẩn hai chiều với hệ số tương quan Pearson `ρ` và `|ρ|<1`, thông tin tương hỗ là:

\[
\boxed{I(X;Y)=-\frac12\log_2(1-\rho^2)\text{ bit}.}
\]

Trong trường hợp Gaussian hai chiều, hệ số tương quan xác định MI. Công thức cho thấy:

- `ρ=0` thì `I(X;Y)=0`; với phân phối chuẩn hai chiều, hai biến không tương quan cũng độc lập.
- Khi `|ρ|` tăng, MI tăng.
- Dấu dương hay âm của `ρ` không làm đổi MI vì công thức phụ thuộc vào `ρ²`.

Ví dụ, nếu `ρ=0.6`:

\[
I(X;Y)=-\frac12\log_2(1-0.36)
=-\frac12\log_2(0.64)
\approx0.322\text{ bit}.
\]

Khi `|ρ|` tiến tới 1, công thức tăng không giới hạn. Tại quan hệ tuyến tính xác định hoàn toàn giữa hai biến liên tục không suy biến, phân phối chung tập trung trên một đường trong mặt phẳng và MI có thể là vô hạn; không thay trực tiếp `ρ=±1` vào công thức mật độ thông thường.

## 14. MI và hệ số tương quan đo những điều gì?

Hệ số tương quan Pearson đo mức độ và chiều của **quan hệ tuyến tính** giữa hai biến có phương sai hữu hạn:

\[
\rho_{X,Y}=\frac{\operatorname{Cov}(X,Y)}{\sigma_X\sigma_Y}.
\]

Thông tin tương hỗ đo phụ thuộc tổng quát hơn, bao gồm cả quan hệ phi tuyến.

| Đặc điểm | Pearson `ρ` | Thông tin tương hỗ `I(X;Y)` |
|---|---|---|
| Mục tiêu | Quan hệ tuyến tính | Phụ thuộc thống kê tổng quát |
| Giá trị | Từ -1 đến 1 | Không âm |
| Có chiều dương/âm | Có | Không |
| Bằng 0 có nghĩa độc lập? | Không, trừ một số lớp phân phối như Gaussian hai chiều | Có, theo định nghĩa MI |
| Bất biến với phép đổi đơn vị affine khả nghịch? | Bất biến độ lớn; đổi dấu nếu một hệ số âm | Bất biến với phép biến đổi một-một khả nghịch riêng trên mỗi biến |

Ví dụ, cho `X` có phân phối đối xứng quanh 0 và `Y=X²`. Khi các moment liên quan tồn tại, hiệp phương sai có thể bằng 0 do tính đối xứng, nhưng `Y` vẫn được xác định từ `X`, nên hai biến phụ thuộc. MI nhận ra sự phụ thuộc này; trong trường hợp quan hệ xác định giữa các biến liên tục, MI có thể vô hạn.

Không nên diễn giải MI như quan hệ nhân quả. MI đối xứng và chỉ phản ánh phân phối chung; nó không cho biết `X` gây ra `Y`, `Y` gây ra `X` hay cả hai chịu ảnh hưởng từ biến khác.

## 15. MI và lượng thông tin có thể dự đoán

Nếu `I(X;Y)` lớn so với `H(X)`, quan sát `Y` làm giảm đáng kể độ bất định về `X`. Nếu MI nhỏ, `Y` chỉ cung cấp ít thông tin trung bình về `X`.

Tuy nhiên, MI là đại lượng trung bình theo toàn bộ phân phối. Một giá trị MI nhỏ không loại trừ khả năng tồn tại một số vùng hiếm mà `Y` cung cấp thông tin rất lớn về `X`. Khi các trường hợp hiếm quan trọng, cần xem phân phối có điều kiện hoặc các xác suất cụ thể, không chỉ một con số tổng hợp.

Với biến rời rạc hữu hạn, có thể chuẩn hóa MI theo nhiều cách, chẳng hạn chia cho `H(X)`, `H(Y)` hoặc một hàm của hai entropy. Không có một quy ước chuẩn duy nhất cho mọi mục tiêu; khi báo cáo normalized mutual information, cần nêu rõ công thức được dùng.

## 16. Tính bất biến với đổi nhãn và biến đổi một-một

Thông tin tương hỗ không phụ thuộc tên gọi của các giá trị. Nếu đổi nhãn các trạng thái của `X` hoặc `Y` bằng một ánh xạ một-một, các xác suất chỉ được sắp xếp lại, nên MI không đổi.

Với biến liên tục, phép biến đổi khả nghịch riêng trên mỗi biến cũng giữ MI không đổi. Ví dụ đổi đơn vị từ mét sang centimet là một ánh xạ affine khả nghịch; lượng thông tin chia sẻ giữa chiều dài và một biến khác không thay đổi chỉ vì ta đổi đơn vị.

Điều này làm MI phù hợp khi so sánh mức phụ thuộc giữa các cách mã hóa khác nhau. Tuy nhiên, nếu phép biến đổi làm mất thông tin hoặc gộp nhiều giá trị thành một, MI có thể giảm theo bất đẳng thức xử lý dữ liệu.

## 17. Ước lượng thông tin tương hỗ từ dữ liệu

Trong thực tế, ta thường không biết phân phối chung thật mà chỉ có một mẫu quan sát:

\[
(x_1,y_1),(x_2,y_2),\ldots,(x_n,y_n).
\]

Với biến rời rạc, một cách đơn giản là ước lượng xác suất bằng tần suất thực nghiệm:

\[
\hat p(x,y)=\frac{\#\{i:(x_i,y_i)=(x,y)\}}n.
\]

Từ đó tính các phân phối biên thực nghiệm và thay vào công thức MI. Đây là **ước lượng plug-in**.

Ước lượng plug-in có thể bị chệch trong mẫu hữu hạn, thường có xu hướng đánh giá MI dương ngay cả khi hai biến độc lập thật, đặc biệt khi số trạng thái lớn so với số quan sát. Các kỹ thuật hiệu chỉnh, kiểm định hoán vị hoặc mô hình ước lượng khác có thể cần thiết.

Với biến liên tục, không thể chỉ đếm chính xác từng cặp giá trị vì các quan sát thường khác nhau. Một số cách tiếp cận gồm:

- rời rạc hóa bằng cách chia miền thành các khoảng;
- ước lượng mật độ rồi tích phân;
- dùng bộ ước lượng láng giềng gần nhất như phương pháp k-NN;
- dùng mô hình tham số nếu giả thiết phân phối phù hợp.

Mỗi phương pháp có đánh đổi về sai lệch, phương sai, số mẫu và độ nhạy với tham số. Chia khoảng quá thô có thể bỏ sót quan hệ; chia quá mịn làm nhiều ô có tần suất thấp và ước lượng không ổn định.

## 18. Kiểm định phụ thuộc bằng hoán vị

Một cách đánh giá liệu MI quan sát được có lớn hơn mức có thể xuất hiện do ngẫu nhiên hay không là **kiểm định hoán vị**:

1. Tính MI từ các cặp quan sát ban đầu.
2. Giữ nguyên dãy `X`, xáo trộn thứ tự các giá trị `Y` để phá liên hệ cặp giữa hai biến.
3. Tính lại MI cho mẫu hoán vị.
4. Lặp lại nhiều lần để tạo phân phối tham chiếu dưới giả thuyết độc lập.
5. So sánh MI quan sát với phân phối tham chiếu để đánh giá mức bất thường.

Hoán vị cần bảo toàn cấu trúc thiết kế phù hợp. Nếu dữ liệu có chuỗi thời gian, nhóm, cặp ghép hoặc cấu trúc cụm, hoán vị tùy tiện có thể phá cả cấu trúc hợp lệ và làm kết luận sai. Cần chọn cách hoán vị theo giả thuyết và cơ chế lấy mẫu.

## 19. Cài đặt MI cho hai biến rời rạc bằng Python

Đoạn mã sau nhận các cặp quan sát và tính MI plug-in theo đơn vị bit:

```python
from collections import Counter
from math import log2

def mutual_information(x_values, y_values):
    if len(x_values) != len(y_values):
        raise ValueError("The two samples must have equal length")
    n = len(x_values)
    if n == 0:
        raise ValueError("Samples must be non-empty")

    joint_counts = Counter(zip(x_values, y_values))
    x_counts = Counter(x_values)
    y_counts = Counter(y_values)

    mi = 0.0
    for (x, y), count in joint_counts.items():
        p_xy = count / n
        p_x = x_counts[x] / n
        p_y = y_counts[y] / n
        mi += p_xy * log2(p_xy / (p_x * p_y))

    return mi

x = [0, 0, 0, 0, 1, 1, 1, 1, 0, 1]
y = [0, 0, 0, 1, 0, 1, 1, 1, 1, 0]
print(mutual_information(x, y))
```

Đây là ước lượng plug-in cho dữ liệu rời rạc, không phải giá trị MI của một phân phối tổng thể đã biết. Với mẫu nhỏ, kết quả có thể chệch và dao động đáng kể.

### Tính trực tiếp từ bảng phân phối chung

```python
from math import log2

def mutual_information_from_joint(joint):
    """joint maps (x, y) to probabilities; probabilities must sum to 1."""
    total = sum(joint.values())
    if abs(total - 1.0) > 1e-12:
        raise ValueError("Joint probabilities must sum to 1")

    px = {}
    py = {}
    for (x, y), p in joint.items():
        if p < 0:
            raise ValueError("Probabilities must be non-negative")
        px[x] = px.get(x, 0.0) + p
        py[y] = py.get(y, 0.0) + p

    mi = 0.0
    for (x, y), p in joint.items():
        if p > 0:
            mi += p * log2(p / (px[x] * py[y]))
    return mi

joint = {
    (0, 0): 0.4,
    (0, 1): 0.1,
    (1, 0): 0.1,
    (1, 1): 0.4,
}
print(mutual_information_from_joint(joint))  # about 0.2781 bits
```

Trong ví dụ, mỗi phân phối biên bằng `(0.5,0.5)` và MI xấp xỉ `0.2781` bit.

## 20. Những lỗi thường gặp

**Nhầm MI với tương quan Pearson.** Pearson chủ yếu đo quan hệ tuyến tính và có dấu; MI đo phụ thuộc thống kê tổng quát, không có dấu.

**Cho rằng MI bằng 0 chỉ có nghĩa là không có quan hệ tuyến tính.** MI bằng 0 tương ứng độc lập theo định nghĩa; một quan hệ phi tuyến vẫn có thể tạo MI dương.

**Cho rằng MI lớn chứng minh quan hệ nhân quả.** MI đối xứng và không xác định hướng tác động. Biến thứ ba có thể giải thích sự phụ thuộc quan sát được.

**Quên lấy phân phối biên từ phân phối chung.** Công thức cần cả `p(x,y)`, `p_X(x)` và `p_Y(y)`; không được thay tích phân phối biên bằng một xác suất tùy ý.

**Nhầm đơn vị bit và nat.** Dùng log cơ số 2 cho bit; dùng log tự nhiên cho nat. Giá trị số thay đổi theo cơ số log.

**Cho rằng MI luôn bị chặn bởi entropy vi phân.** Giới hạn `I≤min(H(X),H(Y))` áp dụng trực tiếp cho entropy rời rạc hữu hạn; differential entropy có thể âm nên không thể thay thế máy móc.

**Coi ước lượng plug-in là giá trị thật.** Tần suất thực nghiệm có sai số; với nhiều trạng thái và ít mẫu, MI ước lượng có thể bị chệch đáng kể.

**Dùng rời rạc hóa mà không kiểm tra độ nhạy.** Kết quả MI có thể thay đổi theo số khoảng và ranh giới khoảng. Cần kiểm tra nhiều thiết lập hoặc dùng bộ ước lượng phù hợp.

**Coi MI có điều kiện và MI không điều kiện là giống nhau.** Biết thêm biến `Z` có thể làm thay đổi mức phụ thuộc giữa `X` và `Y`.

## 21. Quy trình phân tích mức phụ thuộc bằng MI

1. **Xác định hai biến và đơn vị quan sát:** bảo đảm mỗi cặp `(xᵢ,yᵢ)` thuộc cùng một đơn vị hoặc cùng thời điểm theo thiết kế.
2. **Kiểm tra kiểu dữ liệu:** rời rạc, liên tục hay hỗn hợp; xử lý giá trị thiếu theo quy tắc rõ ràng.
3. **Xác định mục tiêu:** đo phụ thuộc tổng quát, kiểm tra thông tin bổ sung sau khi biết biến khác, hay chọn đặc trưng.
4. **Chọn bộ ước lượng:** tần suất cho biến rời rạc; phương pháp mật độ, k-NN hoặc mô hình phù hợp cho biến liên tục.
5. **Tính MI và ghi đơn vị:** bit nếu dùng log cơ số 2, nat nếu dùng log tự nhiên.
6. **Đánh giá độ bất định:** dùng bootstrap, hoán vị hoặc phương pháp suy luận phù hợp với cấu trúc dữ liệu.
7. **So sánh với mốc hoặc biến khác:** không diễn giải MI riêng lẻ như một tỷ lệ phần trăm nếu chưa định nghĩa phép chuẩn hóa.
8. **Kiểm tra biến gây nhiễu:** cân nhắc MI có điều kiện nếu một biến thứ ba có thể giải thích phụ thuộc.
9. **Không suy luận nhân quả chỉ từ MI:** cần thiết kế nghiên cứu hoặc mô hình nhân quả bổ sung.

## 22. Tự kiểm tra

1. Viết công thức `I(X;Y)` theo entropy có điều kiện.
2. Viết công thức MI theo phân phối chung và hai phân phối biên.
3. MI có thể âm không? Giải thích bằng quan hệ với phân kỳ KL.
4. Điều kiện nào tương đương với `I(X;Y)=0`?
5. Nếu `X=Y` là một bit công bằng, tính `I(X;Y)`.
6. Nếu `X` và `Y` độc lập, `H(X|Y)` có quan hệ gì với `H(X)`?
7. Viết giới hạn trên của MI cho hai biến rời rạc có entropy hữu hạn.
8. Thông tin tương hỗ có điều kiện `I(X;Y|Z)` đo điều gì?
9. Phát biểu quy tắc dây chuyền của MI.
10. Phát biểu bất đẳng thức xử lý dữ liệu cho chuỗi Markov `X→Y→Z`.
11. Với hai biến Gaussian chuẩn hóa có `ρ=0.6`, tính MI theo bit.
12. Vì sao MI có thể phát hiện một quan hệ phi tuyến mà Pearson bằng 0 không phát hiện?
13. Ước lượng plug-in từ dữ liệu mẫu có phải giá trị MI thật của tổng thể không?

**Gợi ý trả lời:**

1. `I(X;Y)=H(X)-H(X|Y)=H(Y)-H(Y|X)`.
2. `Σₓ,ᵧ p(x,y)log₂[p(x,y)/(p_X(x)p_Y(y))]`.
3. Không. MI là phân kỳ KL nên không âm.
4. `X` và `Y` độc lập, tức phân phối chung bằng tích các phân phối biên.
5. `H(X)=1`, `H(X|Y)=0`, nên MI bằng 1 bit.
6. `H(X|Y)=H(X)`.
7. `0≤I(X;Y)≤min(H(X),H(Y))`.
8. Lượng thông tin còn chia sẻ giữa X và Y sau khi đã biết Z.
9. `I(X;Y,Z)=I(X;Y)+I(X;Z|Y)`.
10. `I(X;Z)≤I(X;Y)`.
11. `-0.5 log₂(1-0.6²)≈0.322` bit.
12. MI đo phụ thuộc tổng quát; Pearson chỉ đo quan hệ tuyến tính. Ví dụ `Y=X²` với X đối xứng có thể có covariance bằng 0 nhưng vẫn phụ thuộc.
13. Không. Đó là ước lượng từ tần suất mẫu và có thể chệch, nhất là khi mẫu nhỏ hoặc số trạng thái lớn.

## Kết luận

Thông tin tương hỗ `I(X;Y)` đo lượng thông tin trung bình mà hai biến chia sẻ và bằng phần entropy giảm đi khi quan sát biến còn lại. Với biến rời rạc, nó có công thức tổng theo phân phối chung và cũng chính là phân kỳ KL giữa phân phối chung với tích các phân phối biên. MI luôn không âm và bằng 0 khi và chỉ khi hai biến độc lập; nó đối xứng, có quy tắc dây chuyền và thỏa bất đẳng thức xử lý dữ liệu. Với biến liên tục, định nghĩa KL vẫn là nền tảng, còn công thức entropy vi phân cần điều kiện tồn tại phù hợp. MI đo phụ thuộc tổng quát hơn tương quan tuyến tính nhưng không cho biết quan hệ nhân quả. Khi ước lượng từ dữ liệu, cần xem xét sai lệch mẫu, cách rời rạc hóa, biến gây nhiễu và độ bất định của kết quả.
