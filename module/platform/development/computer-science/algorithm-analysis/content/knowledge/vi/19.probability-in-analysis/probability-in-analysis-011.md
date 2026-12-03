# Kỳ vọng của tổng khác với kỳ vọng của tích

Kỳ vọng (expectation) mô tả giá trị trung bình có trọng số xác suất của một biến ngẫu nhiên. Khi phân tích thuật toán ngẫu nhiên, ta thường cần tính kỳ vọng của tổng chi phí, số lần so sánh hoặc số sự kiện xảy ra. Một quy tắc rất mạnh là **kỳ vọng của tổng bằng tổng các kỳ vọng**, kể cả khi các biến ngẫu nhiên có phụ thuộc nhau.

Đối với phép nhân, quy tắc đó không còn đúng nói chung. Kỳ vọng của tích phụ thuộc vào quan hệ giữa các biến ngẫu nhiên. Ta chỉ có thể tách:

\[
\mathbb{E}[XY]=\mathbb{E}[X]\mathbb{E}[Y]
\]

khi có điều kiện thích hợp, chẳng hạn \(X\) và \(Y\) độc lập. Vì vậy, cần phân biệt rõ phép cộng và phép nhân trước khi biến đổi biểu thức kỳ vọng.

Bài học thuộc module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**, chương **Xác suất trong phân tích**. Nội dung tập trung vào tính tuyến tính của kỳ vọng, vai trò của sự phụ thuộc, hiệp phương sai và cách áp dụng vào phân tích số phép toán của thuật toán.

## 1. Biến ngẫu nhiên và kỳ vọng

Biến ngẫu nhiên \(X\) gán một giá trị số cho mỗi kết quả của một thí nghiệm ngẫu nhiên. Ví dụ:

- \(X\) là số lần tung đồng xu cho kết quả ngửa trong ba lần tung.
- \(X\) là vị trí của một phần tử cần tìm trong một hoán vị ngẫu nhiên.
- \(X\) là số phép so sánh mà một thuật toán thực hiện khi đầu vào được chọn ngẫu nhiên.
- \(X\) là số va chạm trong một bảng băm.

Với biến ngẫu nhiên rời rạc có các giá trị \(x\), kỳ vọng được định nghĩa:

\[
\mathbb{E}[X]=\sum_x x\,\Pr(X=x)
\]

Mỗi giá trị được nhân với xác suất xuất hiện của nó. Kỳ vọng không nhất thiết là một giá trị mà biến ngẫu nhiên có thể nhận được; nó là trung bình theo xác suất.

Ví dụ, với một con xúc xắc công bằng:

\[
\mathbb{E}[X]
=\frac{1+2+3+4+5+6}{6}
=\frac{7}{2}
\]

Kỳ vọng của kết quả là 3,5, dù xúc xắc không thể hiện ra mặt 3,5.

Với biến ngẫu nhiên liên tục, tổng được thay bằng tích phân theo mật độ xác suất:

\[
\mathbb{E}[X]=\int_{-\infty}^{\infty}x f_X(x)\,dx
\]

Trong bài này, các ví dụ chính dùng biến rời rạc để việc đếm và tính toán dễ theo dõi.

## 2. Kỳ vọng của tổng: tính tuyến tính

Với hai biến ngẫu nhiên \(X\) và \(Y\) có kỳ vọng hữu hạn:

\[
\boxed{\mathbb{E}[X+Y]=\mathbb{E}[X]+\mathbb{E}[Y]}
\]

Quy tắc tổng quát cho một số hữu hạn biến:

\[
\boxed{
\mathbb{E}\left[\sum_{i=1}^{n}X_i\right]
=
\sum_{i=1}^{n}\mathbb{E}[X_i]
}
\]

Tính chất này gọi là tính tuyến tính của kỳ vọng (linearity of expectation).

Điểm quan trọng: **không cần giả sử các biến độc lập**. Chúng có thể phụ thuộc hoàn toàn, phụ thuộc một phần hoặc độc lập; công thức vẫn đúng miễn các kỳ vọng liên quan tồn tại.

### Chứng minh với biến rời rạc

Gọi \(p(x,y)=\Pr(X=x,Y=y)\) là phân phối xác suất đồng thời. Khi đó:

\[
\begin{aligned}
\mathbb{E}[X+Y]
&=\sum_x\sum_y (x+y)p(x,y)\\
&=\sum_x\sum_y x\,p(x,y)
 +\sum_x\sum_y y\,p(x,y)\\
&=\mathbb{E}[X]+\mathbb{E}[Y]
\end{aligned}
\]

Ta không cần phân phối đồng thời phải phân tích được thành tích của hai phân phối biên. Vì vậy, chứng minh không dùng giả thiết độc lập.

### Ví dụ hai biến phụ thuộc hoàn toàn

Tung một đồng xu công bằng một lần. Đặt:

- \(X=1\) nếu kết quả là ngửa, ngược lại \(X=0\).
- \(Y=1\) nếu kết quả là ngửa, ngược lại \(Y=0\).

Hai biến thực chất là cùng một biến, nên phụ thuộc hoàn toàn. Ta có:

\[
\mathbb{E}[X]=\mathbb{E}[Y]=\frac12
\]

Vì \(X+Y\) bằng 2 khi ngửa và 0 khi sấp:

\[
\mathbb{E}[X+Y]=\frac12\cdot2+\frac12\cdot0=1
\]

Mặt khác:

\[
\mathbb{E}[X]+\mathbb{E}[Y]
=\frac12+\frac12=1
\]

Kết quả vẫn đúng dù \(X\) và \(Y\) không độc lập.

## 3. Dùng biến chỉ thị để tính kỳ vọng của số sự kiện

Biến chỉ thị (indicator variable) là biến ngẫu nhiên chỉ nhận 0 hoặc 1:

\[
I_A=
\begin{cases}
1 & \text{nếu sự kiện }A\text{ xảy ra}\\
0 & \text{nếu sự kiện }A\text{ không xảy ra}
\end{cases}
\]

Kỳ vọng của biến chỉ thị bằng xác suất sự kiện:

\[
\mathbb{E}[I_A]=\Pr(A)
\]

Giả sử cần đếm số sự kiện trong \(n\) sự kiện \(A_1,\ldots,A_n\). Đặt:

\[
X=\sum_{i=1}^{n} I_{A_i}
\]

Khi đó \(X\) là tổng số sự kiện xảy ra. Nhờ tính tuyến tính:

\[
\mathbb{E}[X]
=
\sum_{i=1}^{n}\mathbb{E}[I_{A_i}]
=
\sum_{i=1}^{n}\Pr(A_i)
\]

Công thức đúng mà không cần các sự kiện độc lập.

### Ví dụ: số lần xuất hiện của mặt ngửa

Tung đồng xu công bằng \(n\) lần. Gọi \(I_i\) là biến chỉ thị lần tung thứ \(i\) ra ngửa. Số mặt ngửa:

\[
H=\sum_{i=1}^{n}I_i
\]

Mỗi lần tung có xác suất ngửa \(1/2\), nên:

\[
\mathbb{E}[H]
=\sum_{i=1}^{n}\frac12
=\frac n2
\]

Nếu các lần tung độc lập, điều đó còn giúp tính phương sai dễ hơn. Nhưng để tính kỳ vọng số mặt ngửa, độc lập không cần thiết; chỉ cần xác suất ngửa của từng lần là \(1/2\).

## 4. Kỳ vọng của tích: phải xét phân phối đồng thời

Với hai biến rời rạc:

\[
\mathbb{E}[XY]
=
\sum_x\sum_y xy\,\Pr(X=x,Y=y)
\]

Khác với tổng, tích \(XY\) phụ thuộc vào việc hai giá trị xuất hiện cùng nhau như thế nào. Chỉ biết phân phối riêng của \(X\) và \(Y\) thường chưa đủ để tính \(\mathbb{E}[XY]\).

Nếu \(X\) và \(Y\) độc lập thì:

\[
\Pr(X=x,Y=y)=\Pr(X=x)\Pr(Y=y)
\]

Thay vào công thức:

\[
\begin{aligned}
\mathbb{E}[XY]
&=\sum_x\sum_y xy\,\Pr(X=x)\Pr(Y=y)\\
&=\left(\sum_x x\Pr(X=x)\right)
  \left(\sum_y y\Pr(Y=y)\right)\\
&=\mathbb{E}[X]\mathbb{E}[Y]
\end{aligned}
\]

Vì vậy, độc lập là điều kiện đủ để tách kỳ vọng của tích.

## 5. Ví dụ: cùng một lần tung xúc xắc

Tung một con xúc xắc công bằng. Đặt \(X\) là số chấm xuất hiện và \(Y=X\). Hai biến giống hệt nhau nên chắc chắn phụ thuộc.

Ta đã biết:

\[
\mathbb{E}[X]=\mathbb{E}[Y]=\frac72
\]

Nếu nhân hai kỳ vọng:

\[
\mathbb{E}[X]\mathbb{E}[Y]
=\left(\frac72\right)^2
=\frac{49}{4}
=12{,}25
\]

Nhưng \(XY=X^2\), nên:

\[
\begin{aligned}
\mathbb{E}[XY]
&=\mathbb{E}[X^2]\\
&=\frac{1^2+2^2+3^2+4^2+5^2+6^2}{6}\\
&=\frac{91}{6}\\
&\approx15{,}167
\end{aligned}
\]

Hai kết quả khác nhau:

\[
\mathbb{E}[XY]\neq
\mathbb{E}[X]\mathbb{E}[Y]
\]

Sai lầm sẽ xảy ra nếu ta tách kỳ vọng của tích mà không kiểm tra quan hệ giữa hai biến.

## 6. Ví dụ: hai sự kiện loại trừ nhau

Chọn ngẫu nhiên một kết quả trong ba khả năng đồng xác suất: A, B, C.

Đặt:

- \(X=1\) nếu A xảy ra, ngược lại bằng 0.
- \(Y=1\) nếu B xảy ra, ngược lại bằng 0.

Hai sự kiện A và B loại trừ nhau, nên không thể cùng xảy ra. Vì vậy:

\[
XY=0
\]

trong mọi kết quả và:

\[
\mathbb{E}[XY]=0
\]

Tuy nhiên:

\[
\mathbb{E}[X]=\Pr(A)=\frac13
\]

\[
\mathbb{E}[Y]=\Pr(B)=\frac13
\]

nên:

\[
\mathbb{E}[X]\mathbb{E}[Y]=\frac19
\]

Ta lại có:

\[
0\neq\frac19
\]

Với hai biến chỉ thị, công thức tích có ý nghĩa trực tiếp:

\[
\mathbb{E}[I_A I_B]=\Pr(A\cap B)
\]

Trong khi:

\[
\mathbb{E}[I_A]\mathbb{E}[I_B]
=\Pr(A)\Pr(B)
\]

Hai vế chỉ bằng nhau khi xác suất giao bằng tích xác suất biên, tức hai sự kiện độc lập.

## 7. Hiệp phương sai giải thích phần chênh lệch

Hiệp phương sai (covariance) đo mức độ hai biến cùng thay đổi:

\[
\operatorname{Cov}(X,Y)
=
\mathbb{E}\left[
(X-\mathbb{E}[X])(Y-\mathbb{E}[Y])
\right]
\]

Khai triển biểu thức:

\[
\boxed{
\mathbb{E}[XY]
=
\mathbb{E}[X]\mathbb{E}[Y]
+
\operatorname{Cov}(X,Y)
}
\]

Do đó, hiệu giữa kỳ vọng của tích và tích của các kỳ vọng chính là hiệp phương sai.

- Hiệp phương sai dương: các giá trị lớn của biến này có xu hướng đi cùng giá trị lớn của biến kia; kỳ vọng tích lớn hơn tích kỳ vọng.
- Hiệp phương sai âm: giá trị lớn của biến này có xu hướng đi cùng giá trị nhỏ của biến kia; kỳ vọng tích nhỏ hơn tích kỳ vọng.
- Hiệp phương sai bằng 0: hai biến không có tương quan tuyến tính theo nghĩa hiệp phương sai; khi đó hai biểu thức kỳ vọng tích bằng nhau.

Độc lập kéo theo hiệp phương sai bằng 0 nếu các kỳ vọng tồn tại. Chiều ngược lại không đúng nói chung: hai biến có thể phụ thuộc nhưng hiệp phương sai vẫn bằng 0.

### Phụ thuộc nhưng hiệp phương sai bằng 0

Chọn ngẫu nhiên đều \(X\) từ tập \(\{-1,0,1\}\), rồi đặt \(Y=X^2\). Biến \(Y\) được xác định hoàn toàn bởi \(X\), nên hai biến phụ thuộc.

Ta có:

\[
\mathbb{E}[X]=\frac{-1+0+1}{3}=0
\]

\[
\mathbb{E}[Y]=\frac{1+0+1}{3}=\frac23
\]

và:

\[
\mathbb{E}[XY]=\mathbb{E}[X^3]
=\frac{-1+0+1}{3}=0
\]

Do đó:

\[
\mathbb{E}[XY]
=\mathbb{E}[X]\mathbb{E}[Y]=0
\]

Hai biểu thức bằng nhau nhưng \(X\) và \(Y\) vẫn phụ thuộc. Vì vậy, điều kiện chính xác để tách kỳ vọng tích là hiệp phương sai bằng 0; độc lập là một điều kiện đủ phổ biến và mạnh hơn.

## 8. Kỳ vọng của tổng và tích trong phân tích thuật toán

Trong phân tích thuật toán ngẫu nhiên, tổng chi phí thường được viết thành tổng các biến ngẫu nhiên:

\[
T=\sum_{i=1}^{n}C_i
\]

Trong đó \(C_i\) có thể là chi phí của bước thứ \(i\), số phép so sánh ở một vòng hoặc biến chỉ thị cho việc một thao tác cụ thể xảy ra.

Tính tuyến tính cho:

\[
\mathbb{E}[T]
=
\sum_{i=1}^{n}\mathbb{E}[C_i]
\]

Ta không cần chứng minh các bước độc lập. Điều này đặc biệt hữu ích trong thuật toán thích nghi: quyết định ở bước sau có thể phụ thuộc vào kết quả bước trước, nhưng kỳ vọng tổng vẫn tách được.

### Ví dụ: số phép so sánh trong tìm kiếm tuyến tính

Giả sử một phần tử cần tìm nằm ở vị trí \(J\), trong đó \(J\) phân bố đều trên các vị trí từ 1 đến \(n\). Thuật toán tìm tuần tự từ đầu mảng và thực hiện \(J\) phép so sánh.

Đặt \(I_i=1\) nếu vị trí \(i\) được kiểm tra, ngược lại bằng 0. Khi đó:

\[
C=\sum_{i=1}^{n}I_i
\]

Vị trí \(i\) được kiểm tra khi \(J\geq i\). Do đó:

\[
\Pr(I_i=1)=\Pr(J\geq i)=\frac{n-i+1}{n}
\]

Áp dụng tính tuyến tính:

\[
\begin{aligned}
\mathbb{E}[C]
&=\sum_{i=1}^{n}\Pr(I_i=1)\\
&=\frac1n\sum_{i=1}^{n}(n-i+1)\\
&=\frac{1+2+\cdots+n}{n}\\
&=\frac{n+1}{2}
\end{aligned}
\]

Các biến chỉ thị \(I_i\) phụ thuộc nhau: nếu vị trí \(i\) không được kiểm tra thì các vị trí sau cũng không được kiểm tra. Dù vậy, phép tính kỳ vọng vẫn hợp lệ.

## 9. Kỳ vọng tích của biến chỉ thị: đếm cặp sự kiện

Khi muốn tính số cặp sự kiện cùng xảy ra, ta cần kỳ vọng của tích các biến chỉ thị.

Với hai sự kiện A và B:

\[
I_A I_B=
\begin{cases}
1 & \text{nếu cả A và B xảy ra}\\
0 & \text{trong các trường hợp còn lại}
\end{cases}
\]

Vì vậy:

\[
\mathbb{E}[I_A I_B]=\Pr(A\cap B)
\]

Nếu A và B độc lập, xác suất giao bằng tích xác suất. Nếu không độc lập, phải dùng xác suất giao thực tế.

### Ví dụ: số cặp va chạm trong bảng băm

Giả sử có \(n\) khóa được băm vào \(m\) ô. Với mỗi cặp khóa \(i,j\), đặt:

\[
I_{ij}=1
\]

nếu hai khóa đó rơi vào cùng một ô, và bằng 0 nếu không.

Tổng số cặp va chạm:

\[
X=\sum_{1\leq i<j\leq n}I_{ij}
\]

Kỳ vọng số cặp va chạm:

\[
\mathbb{E}[X]
=
\sum_{1\leq i<j\leq n}
\Pr(h_i=h_j)
\]

Nếu mỗi cặp khóa có xác suất va chạm \(1/m\), ta được:

\[
\mathbb{E}[X]
=
\binom n2\frac1m
=
\frac{n(n-1)}{2m}
\]

Để tính kỳ vọng số cặp va chạm, ta không cần các biến chỉ thị của mọi cặp phải độc lập. Nếu cần tính phương sai của \(X\), lúc đó xuất hiện các số hạng tích \(I_{ij}I_{kl}\); quan hệ giữa các sự kiện va chạm trở nên quan trọng.

## 10. Khi nào được tách kỳ vọng của tích?

Có thể sử dụng:

\[
\mathbb{E}[XY]=\mathbb{E}[X]\mathbb{E}[Y]
\]

khi đã chứng minh một điều kiện đủ như:

- \(X\) và \(Y\) độc lập.
- Hoặc hiệp phương sai của chúng bằng 0, nếu các kỳ vọng và tích cần thiết tồn tại.

Với nhiều biến:

\[
\mathbb{E}\left[\prod_{i=1}^{n}X_i\right]
=
\prod_{i=1}^{n}\mathbb{E}[X_i]
\]

nếu các biến độc lập đồng thời (mutually independent) và các kỳ vọng tích hợp lệ.

Chỉ độc lập từng cặp không đủ để bảo đảm công thức cho tích của ba biến trở lên. Khi làm việc với nhiều biến, cần phân biệt độc lập từng cặp và độc lập đồng thời.

### Một trường hợp có điều kiện

Nếu \(Y\) phụ thuộc vào \(X\), có thể dùng kỳ vọng có điều kiện:

\[
\mathbb{E}[XY]
=
\mathbb{E}\left[X\,\mathbb{E}[Y\mid X]\right]
\]

Công thức này không giả định \(X,Y\) độc lập. Nó tách bài toán bằng cách tính kỳ vọng của \(Y\) khi đã biết \(X\), sau đó lấy kỳ vọng theo \(X\).

Trong thuật toán ngẫu nhiên, cách làm này hữu ích khi số công việc ở bước sau phụ thuộc vào kích thước bài toán con hoặc kết quả ngẫu nhiên ở bước trước.

## 11. Phân biệt ba biểu thức thường bị nhầm

| Biểu thức | Quy tắc | Có cần độc lập? |
|---|---|---|
| \(\mathbb{E}[X+Y]\) | \(\mathbb{E}[X]+\mathbb{E}[Y]\) | Không |
| \(\mathbb{E}[aX+b]\) | \(a\mathbb{E}[X]+b\) | Không |
| \(\mathbb{E}[XY]\) | Nói chung không tách được | Có điều kiện bổ sung |
| \(\mathbb{E}[XY]\), khi \(X,Y\) độc lập | \(\mathbb{E}[X]\mathbb{E}[Y]\) | Có |
| \(\mathbb{E}[I_A I_B]\) | \(\Pr(A\cap B)\) | Không |
| \(\mathbb{E}[\sum_i X_i]\) | \(\sum_i\mathbb{E}[X_i]\) | Không |

Một cách ghi nhớ:

- Phép cộng cho phép đưa kỳ vọng vào từng số hạng.
- Phép nhân giữ lại thông tin về sự phụ thuộc giữa các biến.
- Biến chỉ thị chuyển kỳ vọng của tích thành xác suất giao của các sự kiện.

## 12. Một số lưu ý về điều kiện tồn tại

Các công thức trong bài được dùng khi kỳ vọng cần thiết tồn tại. Với biến ngẫu nhiên có giá trị không âm, kỳ vọng có thể là vô hạn; tính tuyến tính hữu hạn vẫn có thể áp dụng trong nghĩa mở rộng. Với biến có thể nhận cả giá trị dương và âm, cần tránh các biểu thức không xác định do cộng hoặc trừ hai đại lượng vô hạn.

Với tổng vô hạn:

\[
\mathbb{E}\left[\sum_{i=1}^{\infty}X_i\right]
=
\sum_{i=1}^{\infty}\mathbb{E}[X_i]
\]

không phải lúc nào cũng được áp dụng tùy ý. Một điều kiện đủ quan trọng là các \(X_i\) không âm; khi đó có thể dùng định lý hội tụ đơn điệu/Tonelli. Nếu các biến có dấu, thường cần điều kiện hội tụ tuyệt đối hoặc một điều kiện tích phân thích hợp.

Trong bài toán thuật toán với số bước hữu hạn, tính tuyến tính hữu hạn là trường hợp thường gặp nhất.

## 13. Quy trình giải bài toán kỳ vọng

Khi gặp biểu thức kỳ vọng trong phân tích thuật toán:

1. Xác định rõ mỗi biến ngẫu nhiên đại diện cho sự kiện hoặc chi phí nào.
2. Viết tổng chi phí dưới dạng tổng các biến thành phần nếu có thể.
3. Dùng tính tuyến tính để tách kỳ vọng của tổng; không cần giả sử độc lập.
4. Nếu gặp tích, xác định phân phối đồng thời hoặc quan hệ phụ thuộc giữa các biến.
5. Kiểm tra độc lập trước khi thay kỳ vọng của tích bằng tích các kỳ vọng.
6. Nếu phù hợp, dùng hiệp phương sai hoặc kỳ vọng có điều kiện để xử lý phần phụ thuộc.
7. Kiểm tra điều kiện tồn tại của kỳ vọng, đặc biệt với tổng vô hạn.
8. Diễn giải kết quả trong mô hình chi phí: kỳ vọng đo trung bình theo xác suất, không phải cận cho mọi đầu vào.

## 14. Những nhầm lẫn thường gặp

- **Cho rằng tổng chỉ tách được khi các biến độc lập:** tính tuyến tính của kỳ vọng không cần độc lập.
- **Tách kỳ vọng của tích mà không kiểm tra:** nói chung \(\mathbb{E}[XY]\) khác \(\mathbb{E}[X]\mathbb{E}[Y]\).
- **Cho rằng phụ thuộc luôn làm hai biểu thức khác nhau:** biến phụ thuộc vẫn có thể có hiệp phương sai bằng 0.
- **Cho rằng hiệp phương sai bằng 0 đồng nghĩa độc lập:** điều này không đúng nói chung.
- **Nhầm tích hai biến chỉ thị với tích hai xác suất:** kỳ vọng tích chỉ thị là xác suất giao.
- **Dùng độc lập từng cặp cho tích của nhiều biến:** công thức tích nhiều kỳ vọng cần độc lập đồng thời.
- **Nhầm kỳ vọng với giá trị có thể quan sát:** kỳ vọng có thể không phải giá trị mà biến ngẫu nhiên nhận được.
- **Bỏ qua điều kiện tồn tại:** các phép biến đổi kỳ vọng cần những điều kiện toán học phù hợp.
- **Dùng kỳ vọng để kết luận worst case:** kỳ vọng mô tả trung bình theo xác suất, không tự động giới hạn mọi trường hợp.

## 15. Tự kiểm tra

**Câu 1.** Công thức kỳ vọng của tổng hai biến là gì?

Đáp án:

\[
\mathbb{E}[X+Y]=\mathbb{E}[X]+\mathbb{E}[Y]
\]

**Câu 2.** Có cần \(X,Y\) độc lập để dùng tính tuyến tính của kỳ vọng không?

Đáp án: không.

**Câu 3.** Với biến chỉ thị \(I_A\), kỳ vọng bằng gì?

Đáp án:

\[
\mathbb{E}[I_A]=\Pr(A)
\]

**Câu 4.** \(\mathbb{E}[I_A I_B]\) biểu diễn đại lượng nào?

Đáp án: xác suất cả hai sự kiện cùng xảy ra, \(\Pr(A\cap B)\).

**Câu 5.** Khi nào có thể viết \(\mathbb{E}[XY]=\mathbb{E}[X]\mathbb{E}[Y]\)?

Đáp án: khi \(X,Y\) độc lập hoặc có hiệp phương sai bằng 0, với các điều kiện tồn tại cần thiết.

**Câu 6.** Độc lập có kéo theo hiệp phương sai bằng 0 không?

Đáp án: có, nếu các kỳ vọng và tích liên quan tồn tại.

**Câu 7.** Hiệp phương sai bằng 0 có kéo theo độc lập không?

Đáp án: không nói chung.

**Câu 8.** Vì sao có thể tính kỳ vọng tổng chi phí của các bước thuật toán phụ thuộc nhau bằng cách cộng kỳ vọng từng bước?

Đáp án: vì tính tuyến tính của kỳ vọng không yêu cầu các biến chi phí độc lập.

## 16. Kết nối với phân tích thuật toán

Trong phân tích thuật toán ngẫu nhiên, tổng số phép toán thường là tổng của nhiều biến ngẫu nhiên. Tính tuyến tính cho phép tính kỳ vọng từng phần rồi cộng lại, ngay cả khi các bước phụ thuộc vào nhau. Đây là công cụ nền tảng để phân tích số phép so sánh, số lần va chạm và tổng thời gian chạy kỳ vọng.

Khi biểu thức có phép nhân, phải xét quan hệ giữa các biến. Phân phối đồng thời, xác suất giao và hiệp phương sai giải thích vì sao kỳ vọng của tích không tự động bằng tích các kỳ vọng. Xác định đúng loại phép toán và điều kiện độc lập giúp tránh một sai lầm phổ biến trong chứng minh độ phức tạp kỳ vọng.
