# Phân phối biên và phân phối có điều kiện

Một yêu cầu có thể được mô tả đồng thời bằng số lần thử lại và kết quả xử lý cuối cùng. Nếu chỉ muốn biết số lần thử lại nói chung, ta dùng **phân phối biên**. Nếu đã biết yêu cầu thất bại và muốn xem số lần thử lại trong nhóm đó, ta dùng **phân phối có điều kiện**.

Hai phép toán bắt đầu từ cùng một phân phối chung nhưng làm những việc khác nhau:

- Lấy biên: gộp qua những giá trị của biến không còn quan tâm.
- Điều kiện hóa: giữ lại một phạm vi kết quả rồi chuẩn hóa xác suất trong phạm vi đó.

Bài học xây dựng hai khái niệm trên cho biến rời rạc, mở rộng sang trường hợp có mật độ, và chỉ ra vì sao biết các phân phối biên thường chưa đủ để biết quan hệ giữa các biến.

## 1. Điểm xuất phát: phân phối chung

Giả sử \(X,Y\) là hai biến ngẫu nhiên được xác định trên cùng một không gian xác suất. Một kết quả cơ bản \(\omega\) tạo ra cặp giá trị

\[
(X(\omega),Y(\omega)).
\]

Với hai biến rời rạc, **hàm khối xác suất chung** là

\[
\boxed{p_{X,Y}(x,y)=P(X=x,Y=y).}
\]

Dấu phẩy trong biến cố có nghĩa đồng thời:

\[
\{X=x,Y=y\}=\{X=x\}\cap\{Y=y\}.
\]

Các giá trị phải thỏa:

\[
p_{X,Y}(x,y)\ge0,
\]

\[
\sum_x\sum_y p_{X,Y}(x,y)=1.
\]

Phân phối chung mô tả xác suất của các tổ hợp giá trị. Nó chứa thông tin về cả từng biến riêng lẻ lẫn sự phụ thuộc giữa chúng.

### 1.1. Miền giá trị khả dĩ có thể không phải toàn bộ tích Descartes

Không phải mọi cặp trong \(S_X\times S_Y\) đều phải có xác suất dương. Nếu một tổ hợp không thể xảy ra theo mô hình, xác suất của nó bằng \(0\).

Ví dụ, nếu \(X\) là số lần thử lại và \(Y\) là tổng số lần thực hiện với quy tắc \(Y=X+1\), chỉ các cặp nằm trên quan hệ đó có thể xảy ra.

Khi lập bảng, phải điền đúng những tổ hợp bị cấm thay vì tự giả định mọi cặp đều đồng khả năng.

## 2. Ví dụ xuyên suốt: số lần thử lại và kết quả cuối cùng

Một mô hình cho hai biến:

- \(X\in\{0,1,2\}\): số lần thử lại của một yêu cầu.
- \(Y\in\{0,1\}\): kết quả cuối cùng; \(0\) là thất bại, \(1\) là thành công.

Bảng phân phối chung:

| \(X\) | \(Y=0\): thất bại | \(Y=1\): thành công | Tổng hàng |
|---:|---:|---:|---:|
| 0 | 0,05 | 0,55 | 0,60 |
| 1 | 0,06 | 0,24 | 0,30 |
| 2 | 0,04 | 0,06 | 0,10 |
| Tổng cột | 0,15 | 0,85 | 1,00 |

Ví dụ:

\[
p_{X,Y}(1,0)=0{,}06
\]

nghĩa là xác suất một yêu cầu vừa thử lại đúng một lần vừa kết thúc thất bại bằng \(0{,}06\).

Các số trong sáu ô chính đều không âm và tổng bằng \(1\), nên bảng xác định một phân phối chung hợp lệ cho mô hình hữu hạn này.

Chưa thể đọc \(0{,}06\) là “tỷ lệ thất bại trong nhóm thử lại một lần”, vì nó được tính trên toàn bộ yêu cầu, không chỉ trên hàng \(X=1\).

## 3. Phân phối biên: cộng qua biến còn lại

**Hàm khối xác suất biên** của \(X\) là

\[
p_X(x)=P(X=x).
\]

Vì các biến cố \(\{Y=y\}\) rời nhau và phủ mọi giá trị của \(Y\):

\[
\boxed{p_X(x)=\sum_y p_{X,Y}(x,y).}
\]

Tương tự:

\[
\boxed{p_Y(y)=\sum_x p_{X,Y}(x,y).}
\]

Tên gọi “biên” có thể hình dung từ bảng: tổng hàng và tổng cột thường được viết ở các mép bảng.

### 3.1. Lấy phân phối biên của \(X\)

Từ ví dụ:

\[
p_X(0)=0{,}05+0{,}55=0{,}60,
\]

\[
p_X(1)=0{,}06+0{,}24=0{,}30,
\]

\[
p_X(2)=0{,}04+0{,}06=0{,}10.
\]

Phân phối biên của \(X\) trả lời câu hỏi “một yêu cầu có bao nhiêu lần thử lại?”, không yêu cầu biết kết quả cuối cùng.

Kiểm tra chuẩn hóa:

\[
0{,}60+0{,}30+0{,}10=1.
\]

### 3.2. Lấy phân phối biên của \(Y\)

\[
p_Y(0)=0{,}05+0{,}06+0{,}04=0{,}15,
\]

\[
p_Y(1)=0{,}55+0{,}24+0{,}06=0{,}85.
\]

Tỷ lệ thất bại tổng thể là \(15\%\), còn tỷ lệ thành công tổng thể là \(85\%\) theo mô hình.

Lấy biên không có nghĩa giả sử độc lập. Dù \(X,Y\) phụ thuộc như thế nào, các công thức cộng trên vẫn đúng.

## 4. Phân phối có điều kiện: giữ lại một nhóm và chuẩn hóa

Nếu \(p_Y(y)>0\), **phân phối của \(X\) khi biết \(Y=y\)** là

\[
\boxed{
p_{X\mid Y}(x\mid y)
=P(X=x\mid Y=y)
=\frac{p_{X,Y}(x,y)}{p_Y(y)}.
}
\]

Ta giữ cột \(Y=y\), rồi chia mỗi ô trong cột cho tổng cột đó.

Nếu \(p_X(x)>0\), tương tự:

\[
\boxed{
p_{Y\mid X}(y\mid x)
=\frac{p_{X,Y}(x,y)}{p_X(x)}.
}
\]

Đó là giữ một hàng rồi chia cho tổng hàng.

### 4.1. Số lần thử lại trong nhóm thất bại

Vì \(p_Y(0)=0{,}15>0\):

\[
P(X=0\mid Y=0)=\frac{0{,}05}{0{,}15}=\frac13,
\]

\[
P(X=1\mid Y=0)=\frac{0{,}06}{0{,}15}=0{,}4,
\]

\[
P(X=2\mid Y=0)=\frac{0{,}04}{0{,}15}=\frac4{15}.
\]

Phân phối có điều kiện mới:

| Giá trị \(x\) | \(P(X=x\mid Y=0)\) |
|---:|---:|
| 0 | \(1/3\) |
| 1 | \(2/5\) |
| 2 | \(4/15\) |

Tổng bằng

\[
\frac5{15}+\frac6{15}+\frac4{15}=1.
\]

Các xác suất này được tính trong nhóm yêu cầu thất bại. Chúng khác phân phối biên \(0{,}60,0{,}30,0{,}10\) của tất cả yêu cầu.

### 4.2. Vì sao phải chia cho xác suất điều kiện?

Các ô trong cột thất bại chỉ có tổng \(0{,}15\). Nếu muốn chúng tạo thành một phân phối trong nhóm đó, cần đổi quy mô để tổng thành \(1\).

Chia cho \(0{,}15\) giữ nguyên tỷ lệ giữa các ô nhưng diễn đạt chúng theo phạm vi mới. Điều kiện hóa không tạo thêm xác suất toàn cục; nó đổi đối tượng mà ta đang lấy tỷ lệ.

## 5. Đổi chiều điều kiện làm thay đổi câu hỏi

Trong cùng ví dụ:

\[
P(X=1\mid Y=0)=\frac{0{,}06}{0{,}15}=0{,}4,
\]

nhưng:

\[
P(Y=0\mid X=1)=\frac{0{,}06}{0{,}30}=0{,}2.
\]

Tử số cùng là xác suất giao \(0{,}06\), nhưng mẫu số khác nhau:

- Câu thứ nhất chọn một yêu cầu thất bại, hỏi nó có thử lại một lần hay không.
- Câu thứ hai chọn một yêu cầu thử lại một lần, hỏi nó có thất bại hay không.

Vì vậy:

\[
p_{X\mid Y}(x\mid y)
\ne p_{Y\mid X}(y\mid x)
\]

nói chung.

Quy tắc Bayes cho mối liên hệ khi các mẫu số cần dùng đều dương:

\[
\boxed{
p_{X\mid Y}(x\mid y)
=\frac{p_{Y\mid X}(y\mid x)p_X(x)}{p_Y(y)}.
}
\]

Không được đổi chiều điều kiện chỉ vì trong câu tiếng Việt hai đại lượng xuất hiện gần nhau.

## 6. Lấy biên và điều kiện hóa là hai thao tác khác nhau

| Câu hỏi | Phép toán | Phạm vi xác suất |
|---|---|---|
| \(P(X=x)\) | Cộng qua mọi giá trị \(Y\) | Toàn bộ mô hình |
| \(P(X=x,Y=y)\) | Đọc ô của phân phối chung | Toàn bộ mô hình |
| \(P(X=x\mid Y=y)\) | Chia ô chung cho biên \(p_Y(y)\) | Nhóm đã biết \(Y=y\) |

Điều này tương ứng với hai kiểu xử lý dữ liệu:

- Bỏ qua cột kết quả cuối cùng rồi thống kê số lần thử lại: lấy biên.
- Lọc chỉ yêu cầu thất bại rồi thống kê số lần thử lại: điều kiện hóa.

Lọc dữ liệu làm thay đổi phân phối nếu biến dùng để lọc có liên hệ với biến đang thống kê. Không nên dùng phân phối biên của toàn bộ dữ liệu thay cho phân phối trong nhóm đã lọc.

## 7. Điều kiện không nhất thiết là một giá trị đơn lẻ

Có thể điều kiện hóa theo một biến cố như \(X\ge1\), thay vì chỉ \(X=x\).

Trong ví dụ:

\[
P(X\ge1)=0{,}30+0{,}10=0{,}40.
\]

Xác suất vừa có thử lại, vừa thất bại:

\[
P(X\ge1,Y=0)=0{,}06+0{,}04=0{,}10.
\]

Do đó:

\[
P(Y=0\mid X\ge1)=\frac{0{,}10}{0{,}40}=0{,}25.
\]

Đổi chiều:

\[
P(X\ge1\mid Y=0)=\frac{0{,}10}{0{,}15}=\frac23.
\]

Trước tiên cộng các ô tạo thành biến cố điều kiện hoặc giao cần hỏi, sau đó mới chuẩn hóa. Không lấy trung bình cộng tùy ý các tỷ lệ theo từng hàng nếu các hàng có trọng số khác nhau.

## 8. Từ biên và điều kiện có thể khôi phục phân phối chung

Từ định nghĩa xác suất có điều kiện:

\[
\boxed{
p_{X,Y}(x,y)=p_{X\mid Y}(x\mid y)p_Y(y),
}
\]

với \(p_Y(y)>0\). Tương tự:

\[
\boxed{
p_{X,Y}(x,y)=p_{Y\mid X}(y\mid x)p_X(x).
}
\]

Vì thế nếu biết:

1. Phân phối biên của biến dùng làm điều kiện.
2. Phân phối có điều kiện của biến còn lại tại mỗi giá trị có xác suất dương.

thì có thể xây dựng toàn bộ phân phối chung.

Cộng công thức tích qua \(x\) cho công thức xác suất toàn phần:

\[
\boxed{
p_Y(y)=\sum_xp_{Y\mid X}(y\mid x)p_X(x),
}
\]

trong đó chỉ dùng những \(x\) có \(p_X(x)>0\) khi xác suất có điều kiện được định nghĩa bằng tỷ số.

### Kiểm tra bằng ví dụ

Tỷ lệ thất bại theo số lần thử lại:

\[
P(Y=0\mid X=0)=\frac{0{,}05}{0{,}60}=\frac1{12},
\]

\[
P(Y=0\mid X=1)=0{,}2,
\qquad
P(Y=0\mid X=2)=0{,}4.
\]

Kết hợp với trọng số hàng:

\[
P(Y=0)
=\frac1{12}\times0{,}60
+0{,}2\times0{,}30
+0{,}4\times0{,}10
=0{,}15.
\]

Kết quả đúng bằng tổng cột thất bại.

## 9. Hai phân phối biên không xác định duy nhất phân phối chung

Cho \(X,Y\in\{0,1\}\), với mỗi biến nhận 0 và 1 cùng xác suất \(1/2\). Có thể có các bảng chung khác nhau:

| Cặp \((x,y)\) | Mô hình độc lập | Mô hình \(Y=X\) | Mô hình \(Y=1-X\) |
|---|---:|---:|---:|
| \((0,0)\) | 1/4 | 1/2 | 0 |
| \((0,1)\) | 1/4 | 0 | 1/2 |
| \((1,0)\) | 1/4 | 0 | 1/2 |
| \((1,1)\) | 1/4 | 1/2 | 0 |

Trong cả ba mô hình, tổng mỗi hàng và tổng mỗi cột đều bằng \(1/2\). Nhưng:

- Ở mô hình thứ nhất, \(P(X=Y)=1/2\).
- Ở mô hình thứ hai, \(P(X=Y)=1\).
- Ở mô hình thứ ba, \(P(X=Y)=0\).

Lấy biên làm mất thông tin về cách các giá trị đi cùng nhau. Muốn trả lời câu hỏi đồng thời hoặc có điều kiện, thường phải biết thêm phân phối chung hoặc quan hệ phụ thuộc.

## 10. Độc lập và phân phối có điều kiện

Hai biến rời rạc \(X,Y\) độc lập khi:

\[
\boxed{p_{X,Y}(x,y)=p_X(x)p_Y(y)\qquad\forall x,y.}
\]

Nếu \(p_Y(y)>0\), khi đó:

\[
p_{X\mid Y}(x\mid y)
=\frac{p_X(x)p_Y(y)}{p_Y(y)}
=p_X(x).
\]

Nói cách khác, biết \(Y\) không làm thay đổi phân phối của \(X\).

Ngược lại, nếu mọi phân phối có điều kiện của \(X\) tại các \(y\) có xác suất dương đều bằng phân phối biên của \(X\), ta suy ra độc lập.

### Trong ví dụ yêu cầu

Ta có:

\[
p_{X,Y}(2,0)=0{,}04,
\]

nhưng:

\[
p_X(2)p_Y(0)=0{,}10\times0{,}15=0{,}015.
\]

Hai giá trị khác nhau, nên \(X,Y\) không độc lập. Chỉ cần tìm một cặp vi phạm là đủ để bác bỏ độc lập.

Để khẳng định độc lập, phải xác nhận đẳng thức trên toàn bộ các cặp giá trị, hoặc có một lập luận từ cấu trúc mô hình bảo đảm nó. Việc một vài ô tình cờ bằng tích chưa đủ.

Sự phụ thuộc này cũng không tự chứng minh việc thử lại gây thất bại. Những yêu cầu khó có thể vừa dễ thất bại vừa cần thử lại nhiều. Quan hệ thống kê và kết luận nhân quả là hai loại khẳng định khác nhau.

## 11. Nếu biến điều kiện có xác suất bằng không

Với biến rời rạc, nếu \(p_Y(y)=0\), công thức

\[
p_{X\mid Y}(x\mid y)
=\frac{p_{X,Y}(x,y)}{p_Y(y)}
\]

không được định nghĩa bằng tỷ số. Không được chia cho 0 hoặc đặt cả cột điều kiện bằng 0 rồi gọi đó là phân phối: một phân phối phải có tổng bằng \(1\).

Vì xác suất cột bằng không, mọi ô trong cột đều bằng không. Những giá trị có điều kiện tại cột đó không thể được suy ra bằng cách chuẩn hóa bảng chung theo định nghĩa cơ sở này.

Trong phép cộng xác suất toàn phần, có thể bỏ các giá trị điều kiện có xác suất bằng không. Các phần đó không đóng góp vào xác suất chung.

Một nhóm không có bản ghi quan sát cũng không cung cấp được tỷ lệ thực nghiệm trong nhóm. Tuy nhiên, điều này chưa chứng minh nhóm đó có xác suất lý thuyết bằng không; cần phân biệt dữ liệu thiếu với thuộc tính của mô hình.

## 12. Trường hợp hai biến có mật độ chung

Nếu \((X,Y)\) có **mật độ chung** \(f_{X,Y}(x,y)\), thì:

\[
f_{X,Y}(x,y)\ge0,
\]

\[
\int_{-\infty}^{\infty}\int_{-\infty}^{\infty}
f_{X,Y}(x,y)\,dy\,dx=1.
\]

Xác suất cặp giá trị nằm trong một miền được tính bằng tích phân mật độ trên miền đó.

Phân phối biên được lấy bằng cách tích phân qua biến còn lại:

\[
\boxed{
f_X(x)=\int_{-\infty}^{\infty}f_{X,Y}(x,y)\,dy,
}
\]

\[
\boxed{
f_Y(y)=\int_{-\infty}^{\infty}f_{X,Y}(x,y)\,dx.
}
\]

Đây là phiên bản liên tục của phép cộng hàng và cộng cột.

Nếu \(f_Y(y)>0\), công thức mật độ có điều kiện thích hợp là:

\[
\boxed{
f_{X\mid Y}(x\mid y)=\frac{f_{X,Y}(x,y)}{f_Y(y)}.
}
\]

Với các giá trị điều kiện thích hợp, mật độ này phải thỏa:

\[
\int_{-\infty}^{\infty}f_{X\mid Y}(x\mid y)\,dx=1.
\]

### 12.1. Đây là tỷ số mật độ, không phải tỷ số xác suất tại điểm

Với biến có mật độ, \(P(Y=y)=0\) cho mọi \(y\). Vì vậy không được giải thích công thức liên tục bằng phép chia trực tiếp

\[
\frac{P(X=x,Y=y)}{P(Y=y)}.
\]

Cả tử và mẫu của biểu thức này đều bằng không trong trường hợp có mật độ chung.

Mật độ có điều kiện được xây dựng từ các mật độ và có thể hiểu thông qua việc thu hẹp phạm vi quan sát của \(Y\) quanh \(y\), dưới các điều kiện chính quy phù hợp. Trong lý thuyết tổng quát, nó chỉ cần được xác định nhất quán tại các giá trị \(y\) ngoại trừ một tập có xác suất bằng không.

Trong các ví dụ mật độ đơn giản, công thức tỷ số mật độ là công cụ tính trực tiếp; cần giữ rõ sự khác biệt giữa mật độ và xác suất.

## 13. Ví dụ liên tục: mật độ trên miền tam giác

Giả sử:

\[
f_{X,Y}(x,y)=
\begin{cases}
2,&0<x<y<1,\\
0,&\text{ngoài miền đó}.
\end{cases}
\]

Miền có diện tích \(1/2\), nên mật độ hằng bằng 2 cho tổng tích phân bằng \(1\).

### 13.1. Lấy biên của \(X\)

Với \(0<x<1\), điều kiện miền buộc \(x<y<1\). Do đó:

\[
f_X(x)=\int_x^1 2\,dy=2(1-x).
\]

Ngoài \((0,1)\), mật độ biên bằng \(0\).

### 13.2. Lấy biên của \(Y\)

Với \(0<y<1\), điều kiện miền buộc \(0<x<y\). Do đó:

\[
f_Y(y)=\int_0^y2\,dx=2y.
\]

Ngoài \((0,1)\), mật độ biên bằng \(0\).

Cả hai mật độ đều có tích phân bằng \(1\):

\[
\int_0^1 2(1-x)\,dx=1,
\qquad
\int_0^1 2y\,dy=1.
\]

### 13.3. Lấy mật độ \(X\) khi biết \(Y=y\)

Với \(0<y<1\):

\[
f_{X\mid Y}(x\mid y)
=\frac{2}{2y}
=\frac1y
\qquad\text{khi }0<x<y,
\]

và bằng \(0\) ngoài khoảng đó. Đây là mật độ đều trên khoảng \((0,y)\).

Nếu biết \(Y=0{,}8\), phân phối có điều kiện của \(X\) đều trên \((0,0{,}8)\), nên:

\[
P(X<0{,}4\mid Y=0{,}8)
=\int_0^{0{,}4}\frac1{0{,}8}\,dx
=0{,}5.
\]

Ký hiệu điều kiện tại \(Y=0{,}8\) ở đây được hiểu theo mật độ có điều kiện đã xây dựng, không theo phép chia xác suất của một biến cố điểm.

### 13.4. Miền tích phân phụ thuộc biến đang giữ lại

Sai lầm thường gặp là luôn tích phân từ 0 tới 1 mà quên miền tam giác. Nếu giữ \(x\), biến \(y\) chỉ chạy từ \(x\) tới 1. Nếu giữ \(y\), biến \(x\) chỉ chạy từ 0 tới \(y\).

Việc xác định đúng miền có vai trò giống việc cộng đúng những ô hợp lệ trong một bảng phân phối rời rạc.

## 14. Độc lập trong trường hợp có mật độ

Với cặp biến có mật độ chung, độc lập tương ứng với việc mật độ chung phân tích được thành tích:

\[
f_{X,Y}(x,y)=f_X(x)f_Y(y)
\]

ngoại trừ có thể trên một tập không ảnh hưởng tới tích phân xác suất.

Khi độc lập, mật độ có điều kiện bằng mật độ biên tại các giá trị điều kiện thích hợp:

\[
f_{X\mid Y}(x\mid y)=f_X(x).
\]

Trong ví dụ tam giác, điều kiện \(Y=y\) giới hạn \(X\) vào \((0,y)\), khác phân phối biên trên \((0,1)\). Hai biến không độc lập.

Một lưu ý quan trọng: hai biến riêng lẻ đều có mật độ không bảo đảm cặp \((X,Y)\) có mật độ chung trên mặt phẳng. Ví dụ, nếu \(X\) đều trên \([0,1]\) và \(Y=X\), mỗi biến đều có mật độ một chiều, nhưng mọi cặp nằm trên đường chéo. Không thể tự áp dụng công thức mật độ chung hai chiều mà chưa kiểm tra giả thiết tồn tại của nó.

## 15. Một quy trình tính toán nhất quán

### Bước 1: xác định loại phân phối

Dữ kiện là bảng khối xác suất hay hàm mật độ? Với biến rời rạc, dùng tổng. Với cặp có mật độ chung, dùng tích phân. Không đọc một giá trị mật độ thành xác suất tại điểm.

### Bước 2: kiểm tra phân phối chung

Mọi giá trị phải không âm và tổng hoặc tích phân toàn miền bằng \(1\). Ghi rõ những cặp ngoài miền có xác suất hoặc mật độ bằng \(0\).

### Bước 3: lấy đúng biên cần dùng

Muốn lấy biên của \(X\), cộng hoặc tích phân qua \(Y\). Muốn lấy biên của \(Y\), làm ngược lại. Biến còn lại trong kết quả là biến được giữ, không phải biến bị cộng đi.

### Bước 4: đọc chiều điều kiện

Trong \(p_{X\mid Y}(x\mid y)\), biến bên phải dấu điều kiện là điều đã biết. Mẫu số phải là biên của biến điều kiện.

### Bước 5: chuẩn hóa và kiểm tra

Với mỗi giá trị điều kiện hợp lệ, phân phối có điều kiện phải có tổng hoặc tích phân bằng \(1\). Nếu không, có thể đã chia nhầm mẫu số hoặc bỏ sót miền.

### Bước 6: phát biểu phạm vi kết luận

Phân phối biên mô tả toàn bộ mô hình. Phân phối có điều kiện mô tả nhóm đã xác định. Quan hệ phụ thuộc không tự tạo ra kết luận nhân quả.

## 16. Những lỗi thường gặp

| Lỗi | Cách sửa |
|---|---|
| Cộng qua \(X\) nhưng gọi kết quả là biên của \(X\) | Biên của một biến giữ lại biến đó; cộng qua biến còn lại |
| Đọc một ô chung là xác suất có điều kiện | Chia cho tổng hàng hoặc cột của điều kiện |
| Đổi \(P(X=x\mid Y=y)\) thành \(P(Y=y\mid X=x)\) | Xác định đúng mẫu số và dùng Bayes khi cần đổi chiều |
| Dùng hai biên để tự dựng phân phối chung bằng tích | Chỉ hợp lệ khi có độc lập |
| Gán xác suất có điều kiện bằng 0 khi mẫu số bằng 0 | Tỷ số chưa được định nghĩa; không tự tạo một phân phối có tổng 0 |
| Chia xác suất điểm cho xác suất điểm trong trường hợp liên tục | Dùng mật độ có điều kiện khi giả thiết phù hợp |
| Quên miền giá trị trong tích phân biên | Vẽ hoặc mô tả các cặp hợp lệ trước khi đặt cận |
| Cho rằng mỗi biến có mật độ thì cặp luôn có mật độ chung | Kiểm tra cấu trúc quan hệ, đặc biệt khi một biến được xác định từ biến kia |
| Suy ra nguyên nhân chỉ từ phân phối có điều kiện khác nhau | Phân biệt phụ thuộc thống kê với tác động nhân quả |

## 17. Bài tập tự kiểm tra

### Bài 1: cộng hàng và cột

Cho bảng chung của \(X,Y\in\{0,1\}\):

| | \(Y=0\) | \(Y=1\) |
|---|---:|---:|
| \(X=0\) | 0,1 | 0,2 |
| \(X=1\) | 0,3 | 0,4 |

Tìm hai phân phối biên.

**Gợi ý lời giải:** \(p_X(0)=0{,}3\), \(p_X(1)=0{,}7\); \(p_Y(0)=0{,}4\), \(p_Y(1)=0{,}6\).

### Bài 2: đọc đúng chiều điều kiện

Dùng bảng Bài 1, tính \(P(X=1\mid Y=0)\) và \(P(Y=0\mid X=1)\).

**Gợi ý lời giải:** Hai giá trị là \(0{,}3/0{,}4=3/4\) và \(0{,}3/0{,}7=3/7\).

### Bài 3: kiểm tra độc lập

Hai biến trong Bài 1 có độc lập không?

**Gợi ý lời giải:** Không. Chẳng hạn, \(p_{X,Y}(0,0)=0{,}1\), trong khi \(p_X(0)p_Y(0)=0{,}3\times0{,}4=0{,}12\).

### Bài 4: khôi phục ô chung

Biết \(P(Y=1)=0{,}4\) và \(P(X=2\mid Y=1)=0{,}25\). Tính \(P(X=2,Y=1)\). Có đủ dữ kiện để biết \(P(X=2)\) không?

**Gợi ý lời giải:** Ô chung bằng \(0{,}25\times0{,}4=0{,}1\). Chưa đủ dữ kiện để tính biên của \(X\), vì chưa biết đóng góp từ những giá trị khác của \(Y\).

### Bài 5: mật độ có điều kiện trên tam giác

Với mật độ chung bằng 2 trên \(0<x<y<1\), tìm \(P(X<y/2\mid Y=y)\) cho \(0<y<1\).

**Gợi ý lời giải:** Mật độ có điều kiện của \(X\) là \(1/y\) trên \((0,y)\). Tích phân trên \((0,y/2)\) bằng \(1/2\).

### Bài 6: thiếu giả thiết mật độ chung

Cho \(X\) đều trên \([0,1]\), \(Y=X\). Có thể coi \(f_{X,Y}(x,y)=f_X(x)f_Y(y)\) không?

**Gợi ý lời giải:** Không. Hai biến phụ thuộc hoàn toàn, và mọi cặp nằm trên đường chéo. Tích hai mật độ sẽ mô tả một mô hình độc lập khác, trải trên cả hình vuông.

## 18. Những điều cần nắm vững

Phân phối biên được lấy từ phân phối chung bằng cách cộng hoặc tích phân qua biến không giữ lại. Phân phối có điều kiện giữ một phạm vi đã biết rồi chuẩn hóa theo xác suất hoặc mật độ của điều kiện.

Biên không giữ toàn bộ thông tin phụ thuộc, còn đổi chiều điều kiện thường làm thay đổi kết quả. Một lời giải đúng cần đọc rõ loại phân phối, miền giá trị và mẫu số dùng để chuẩn hóa trước khi tính toán.
