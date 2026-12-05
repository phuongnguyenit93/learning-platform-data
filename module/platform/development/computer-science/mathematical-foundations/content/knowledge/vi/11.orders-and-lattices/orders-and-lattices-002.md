# Thứ tự chặt và thứ tự không chặt

Khi sắp xếp các đối tượng, ta thường cần phân biệt hai tình huống: một đối tượng đứng trước đối tượng khác, hoặc một đối tượng đứng trước hay bằng đối tượng kia. Hai cách so sánh này tương ứng với **thứ tự chặt** (*strict order*) và **thứ tự không chặt** (*non-strict order*).

Trên số nguyên, quan hệ \(<\) là thứ tự chặt, còn \(\leq\) là thứ tự không chặt. Trên tập hợp, quan hệ bao hàm thực sự \(\subsetneq\) là thứ tự chặt, còn bao hàm \(\subseteq\) là thứ tự không chặt. Hai dạng có thể chuyển đổi qua lại bằng cách thêm hoặc loại bỏ các cặp tự liên hệ \((a,a)\).

Trong khoa học máy tính, sự phân biệt này giúp mô hình hóa thứ tự phụ thuộc, xây dựng thứ tự ưu tiên, sắp xếp dữ liệu có khóa trùng nhau, biểu diễn quan hệ bằng sơ đồ Hasse và chứng minh tính đúng đắn của thuật toán trên các cấu trúc có thứ tự.

Bài học thuộc module **COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS**, xây nền tảng toán học cho khoa học máy tính qua logic, tập hợp, quan hệ, hàm, chứng minh, quy nạp và toán rời rạc. Sau bài học, người học có thể:

- Phân biệt thứ tự chặt và thứ tự không chặt qua các tiên đề và ví dụ.
- Nhận biết thứ tự bộ phận, thứ tự toàn phần, thứ tự chặt và thứ tự không chặt.
- Chuyển đổi giữa hai dạng thứ tự trên cùng một tập.
- Chứng minh các tính chất phản xạ, không phản xạ, phản đối xứng, bất đối xứng và bắc cầu.
- Đọc quan hệ thứ tự qua sơ đồ Hasse và quan hệ phủ.
- Liên hệ thứ tự chặt với thứ tự phụ thuộc, sắp xếp topo và so sánh dữ liệu.

## 1. Quan hệ thứ tự không chặt

Một **thứ tự bộ phận không chặt** trên tập \(A\) là quan hệ \(\preceq\) thỏa mãn ba tính chất:

1. **Phản xạ:** \(a\preceq a\) với mọi \(a\in A\).
2. **Phản đối xứng:** nếu \(a\preceq b\) và \(b\preceq a\), thì \(a=b\).
3. **Bắc cầu:** nếu \(a\preceq b\) và \(b\preceq c\), thì \(a\preceq c\).

Ký hiệu \(\preceq\) được dùng để nhấn mạnh đây là một quan hệ thứ tự trừu tượng; trên số thực, ta thường dùng \(\leq\).

### 1.1. Ý nghĩa của ba tính chất

- Phản xạ cho phép mỗi phần tử được so sánh với chính nó.
- Phản đối xứng ngăn hai phần tử khác nhau cùng đứng trước nhau theo cả hai chiều.
- Bắc cầu cho phép suy ra quan hệ gián tiếp từ hai quan hệ liên tiếp.

Ví dụ, quan hệ \(\leq\) trên \(\mathbb{Z}\) là thứ tự bộ phận không chặt:

- \(a\leq a\).
- Nếu \(a\leq b\) và \(b\leq a\), thì \(a=b\).
- Nếu \(a\leq b\) và \(b\leq c\), thì \(a\leq c\).

### 1.2. Thứ tự toàn phần và thứ tự bộ phận

Một thứ tự bộ phận là **thứ tự toàn phần** nếu mọi cặp phần tử đều so sánh được:

\[
\forall a,b\in A,\quad a\preceq b\lor b\preceq a.
\]

Nếu có ít nhất một cặp không so sánh được, thứ tự đó là thứ tự bộ phận nhưng không toàn phần.

Ví dụ:

- \((\mathbb{Z},\leq)\) là thứ tự toàn phần.
- \((\mathcal{P}(U),\subseteq)\) là thứ tự bộ phận. Với \(U=\{1,2\}\), hai tập \(\{1\}\) và \(\{2\}\) không bao hàm lẫn nhau, nên không so sánh được theo \(\subseteq\).

Tính toàn phần và tính chặt là hai khía cạnh khác nhau. “Toàn phần” nói về khả năng so sánh mọi cặp; “không chặt” nói về việc quan hệ có chứa các cặp tự liên hệ hay không.

## 2. Quan hệ thứ tự chặt

Một quan hệ \(\prec\) trên tập \(A\) là **thứ tự bộ phận chặt** nếu:

1. **Không phản xạ:** không có phần tử nào quan hệ với chính nó:
   \[
   \forall a\in A,\quad \neg(a\prec a).
   \]
2. **Bắc cầu:**
   \[
   a\prec b\land b\prec c\Rightarrow a\prec c.
   \]

Một quan hệ vừa không phản xạ vừa bắc cầu tự động có tính **bất đối xứng**:

\[
a\prec b\Rightarrow\neg(b\prec a).
\]

Thật vậy, nếu đồng thời \(a\prec b\) và \(b\prec a\), tính bắc cầu sẽ suy ra \(a\prec a\), trái với tính không phản xạ.

Vì vậy, có thể dùng tính bất đối xứng cùng tính bắc cầu để mô tả thứ tự chặt. Cách phát biểu phổ biến là không phản xạ và bắc cầu.

### 2.1. Ví dụ trên số nguyên

Quan hệ \(<\) trên \(\mathbb{Z}\) là thứ tự chặt:

- Không có số nguyên \(a\) nào thỏa \(a<a\).
- Nếu \(a<b\) và \(b<c\), thì \(a<c\).
- Nếu \(a<b\), không thể có \(b<a\).

Ví dụ:

\[
2<5,\qquad 5<9\Rightarrow 2<9.
\]

Quan hệ \(<\) không chứa cặp \((2,2)\), trong khi quan hệ \(\leq\) có cặp này.

### 2.2. Ví dụ trên tập hợp

Trên tập lũy thừa \(\mathcal{P}(U)\):

- \(\subseteq\) là thứ tự không chặt.
- \(\subsetneq\) là thứ tự chặt, nghĩa là tập thứ nhất là tập con thực sự của tập thứ hai.

Chẳng hạn:

\[
\{1\}\subsetneq\{1,2\}
\]

nhưng:

\[
\{1,2\}\not\subsetneq\{1,2\}.
\]

Quan hệ bao hàm thực sự có tính bắc cầu: nếu \(A\subsetneq B\) và \(B\subsetneq C\), thì \(A\subsetneq C\).

### 2.3. Bảng so sánh các tính chất

| Tính chất | Thứ tự không chặt \(\preceq\) | Thứ tự chặt \(\prec\) |
|---|---|---|
| Phản xạ | Có | Không phản xạ |
| Phản đối xứng | Có | Không áp dụng theo cùng dạng; có bất đối xứng |
| Bắc cầu | Có | Có |
| Bất đối xứng | Không nhất thiết | Có |
| Cặp \((a,a)\) | Luôn có | Không bao giờ có |
| Ví dụ trên số nguyên | \(\leq\) | \(<\) |

Lưu ý: thứ tự chặt không phải là quan hệ phản đối xứng theo nghĩa “hai chiều thì bằng nhau”; nó mạnh hơn ở chỗ không thể có quan hệ theo cả hai chiều, kể cả khi hai phần tử khác nhau.

## 3. Chuyển đổi giữa thứ tự chặt và không chặt

Trên cùng một tập \(A\), hai dạng thứ tự có thể chuyển đổi bằng đường chéo:

\[
\Delta_A=\{(a,a)\mid a\in A\}.
\]

Đây là quan hệ đồng nhất, chứa đúng các cặp tự liên hệ.

### 3.1. Từ thứ tự không chặt sang thứ tự chặt

Cho \(\preceq\) là thứ tự bộ phận không chặt. Định nghĩa quan hệ:

\[
\boxed{
a\prec b
\iff
a\preceq b\land a\ne b
}
\]

Tương đương, loại bỏ các cặp đường chéo:

\[
\boxed{
\prec\;=\;\preceq\;\setminus\Delta_A
}
\]

Quan hệ thu được là thứ tự chặt.

**Kiểm tra không phản xạ:** điều kiện \(a\ne a\) luôn sai, nên không có \(a\prec a\).

**Kiểm tra bắc cầu:** giả sử \(a\prec b\) và \(b\prec c\). Khi đó:

\[
a\preceq b,\quad b\preceq c
\]

nên \(a\preceq c\). Nếu \(a=c\), ta có \(a\preceq b\) và \(b\preceq a\). Do tính phản đối xứng của \(\preceq\), suy ra \(a=b\), mâu thuẫn với \(a\ne b\). Vì vậy \(a\ne c\), tức \(a\prec c\).

### 3.2. Từ thứ tự chặt sang thứ tự không chặt

Cho \(\prec\) là thứ tự bộ phận chặt. Định nghĩa:

\[
\boxed{
a\preceq b
\iff
(a\prec b)\lor(a=b)
}
\]

Tương đương:

\[
\boxed{
\preceq\;=\;\prec\;\cup\Delta_A
}
\]

Quan hệ thu được là thứ tự không chặt.

- **Phản xạ:** \(a=a\), nên \(a\preceq a\).
- **Phản đối xứng:** nếu \(a\preceq b\) và \(b\preceq a\), trường hợp \(a\ne b\) sẽ buộc có \(a\prec b\) và \(b\prec a\), trái với tính bất đối xứng của thứ tự chặt. Do đó \(a=b\).
- **Bắc cầu:** nếu \(a\preceq b\) và \(b\preceq c\), các trường hợp có phần tử bằng nhau cho kết quả trực tiếp; nếu cả hai quan hệ đều chặt, dùng tính bắc cầu của \(\prec\) để suy ra \(a\prec c\). Trong mọi trường hợp \(a\preceq c\).

### 3.3. Hai phép chuyển đổi là nghịch đảo

Bắt đầu từ thứ tự không chặt \(\preceq\), loại đường chéo để có \(\prec\), rồi thêm lại đường chéo:

\[
(\preceq\setminus\Delta_A)\cup\Delta_A=\preceq.
\]

Bắt đầu từ thứ tự chặt \(\prec\), thêm đường chéo rồi loại đường chéo:

\[
(\prec\cup\Delta_A)\setminus\Delta_A=\prec.
\]

Do đó, hai cách biểu diễn chứa cùng thông tin về thứ tự; khác biệt nằm ở việc có biểu diễn tường minh quan hệ của mỗi phần tử với chính nó hay không.

## 4. Thứ tự chặt toàn phần và thứ tự không chặt toàn phần

Nếu thứ tự không chặt \(\preceq\) là toàn phần, với mọi \(a,b\in A\), ít nhất một trong hai điều kiện \(a\preceq b\) hoặc \(b\preceq a\) đúng.

Thứ tự chặt tương ứng \(\prec\) là **thứ tự chặt toàn phần** nếu với mọi hai phần tử khác nhau \(a,b\):

\[
a\ne b\Rightarrow(a\prec b\lor b\prec a).
\]

Với hai phần tử bất kỳ, đúng một trong ba khả năng xảy ra:

\[
\boxed{
a\prec b,\quad a=b,\quad b\prec a
}
\]

Tính chất này thường được gọi là tính tam phân (*trichotomy*).

Trên số nguyên, \(<\) là thứ tự chặt toàn phần, còn \(\leq\) là thứ tự không chặt toàn phần.

### 4.1. Ví dụ thứ tự bộ phận chặt không toàn phần

Trên \(\mathcal{P}(\{1,2\})\), quan hệ \(\subsetneq\) là thứ tự chặt nhưng không toàn phần:

\[
\{1\}\not\subsetneq\{2\},
\qquad
\{2\}\not\subsetneq\{1\}.
\]

Hai tập đơn không so sánh được. Quan hệ \(\subsetneq\) vẫn bắc cầu và không phản xạ, nên vẫn là thứ tự bộ phận chặt.

### 4.2. Tại sao cần phân biệt hai loại?

Nếu dữ liệu có thứ tự toàn phần, ta có thể đặt mọi phần tử thành một dãy duy nhất từ nhỏ đến lớn, với quy tắc phá hòa phù hợp. Nếu dữ liệu chỉ có thứ tự bộ phận, có thể tồn tại nhiều phần tử không so sánh được và không có một thứ tự duy nhất được quy định bởi quan hệ ban đầu.

Ví dụ, hai công việc độc lập có thể không có quan hệ phụ thuộc trước-sau. Ta vẫn có thể chọn một thứ tự thực thi cụ thể, nhưng lựa chọn đó là một cách sắp xếp tuyến tính phù hợp với quan hệ bộ phận, chứ không phải quan hệ ban đầu đã bắt buộc thứ tự giữa hai công việc.

## 5. Ví dụ xây dựng hai dạng thứ tự

Cho tập:

\[
A=\{1,2,3\}.
\]

Xét quan hệ không chặt:

\[
R_{\leq}=
\{
(1,1),(2,2),(3,3),
(1,2),(1,3),(2,3)
\}.
\]

Quan hệ này tương ứng với \(\leq\) trên tập \(A\). Nó phản xạ, phản đối xứng và bắc cầu.

Loại các cặp đường chéo:

\[
\Delta_A=\{(1,1),(2,2),(3,3)\}.
\]

Ta thu được quan hệ chặt:

\[
R_{<}=
\{
(1,2),(1,3),(2,3)
\}.
\]

Ngược lại, nếu bắt đầu từ \(R_<\) và thêm \(\Delta_A\), ta khôi phục đúng \(R_{\leq}\).

### 5.1. Ví dụ thứ tự bộ phận trên tập con

Cho:

\[
U=\{a,b\}.
\]

Các phần tử của \(\mathcal{P}(U)\) là:

\[
\varnothing,\{a\},\{b\},\{a,b\}.
\]

Quan hệ không chặt \(\subseteq\) gồm:

- Các cặp tự liên hệ \((X,X)\) cho cả bốn tập.
- Các cặp \((\varnothing,\{a\})\), \((\varnothing,\{b\})\), \((\varnothing,\{a,b\})\).
- Các cặp \((\{a\},\{a,b\})\), \((\{b\},\{a,b\})\).

Loại bốn cặp tự liên hệ, ta được quan hệ chặt \(\subsetneq\). Hai tập \(\{a\}\) và \(\{b\}\) vẫn không so sánh được.

Ví dụ này cho thấy việc chuyển từ không chặt sang chặt chỉ loại bỏ quan hệ bằng nhau; nó không biến một thứ tự bộ phận thành thứ tự toàn phần.

## 6. Sơ đồ Hasse và quan hệ phủ

Sơ đồ Hasse là cách biểu diễn trực quan một tập có thứ tự bộ phận hữu hạn. Thay vì vẽ mọi cặp trong quan hệ không chặt hoặc mọi cặp trong quan hệ chặt, ta chỉ vẽ những quan hệ **phủ**.

Với thứ tự không chặt \(\preceq\), phần tử \(y\) **phủ** \(x\) nếu:

\[
x\prec y
\]

và không tồn tại \(z\) sao cho:

\[
x\prec z\prec y.
\]

Khi vẽ sơ đồ Hasse:

- Đặt phần tử nhỏ hơn ở dưới và phần tử lớn hơn ở trên.
- Nối hai phần tử nếu phần tử trên phủ phần tử dưới.
- Bỏ các vòng lặp phản xạ.
- Bỏ các cạnh suy ra được từ tính bắc cầu.

### 6.1. Ví dụ quan hệ chia hết

Xét tập:

\[
A=\{1,2,3,4,6,12\}
\]

với thứ tự không chặt là quan hệ chia hết:

\[
a\preceq b\iff a\mid b.
\]

Ví dụ \(1\mid2\), \(2\mid4\), \(3\mid12\), \(4\mid12\). Quan hệ này phản xạ, phản đối xứng và bắc cầu trên các số nguyên dương, nhưng không toàn phần: 2 và 3 không chia hết cho nhau.

Các cặp phủ là:

\[
\begin{aligned}
&1\prec 2,\quad 1\prec3,\\
&2\prec4,\quad 2\prec6,\\
&3\prec6,\\
&4\prec12,\quad 6\prec12.
\end{aligned}
\]

Có thể biểu diễn sơ đồ Hasse bằng các tầng:

~~~mermaid
graph BT
  1 --> 2
  1 --> 3
  2 --> 4
  2 --> 6
  3 --> 6
  4 --> 12
  6 --> 12
~~~

Sơ đồ chỉ vẽ quan hệ phủ. Chẳng hạn, \(1\mid4\) vẫn đúng, nhưng không cần cạnh trực tiếp từ 1 đến 4 vì đã có đường đi \(1\to2\to4\).

### 6.2. Quan hệ phủ liên hệ với thứ tự chặt

Mỗi cạnh trong sơ đồ Hasse biểu diễn một cặp thuộc thứ tự chặt, nhưng không phải mọi cặp của thứ tự chặt đều được vẽ thành cạnh. Những cặp còn lại được suy ra bằng tính bắc cầu.

Do đó, sơ đồ Hasse là cách biểu diễn gọn của thứ tự bộ phận; nó không thay đổi quan hệ thứ tự được mô tả.

## 7. Thứ tự từ điển trên bộ dữ liệu

Thứ tự từ điển (*lexicographic order*) mở rộng cách sắp xếp từ điển sang các bộ có nhiều thành phần. Ta so sánh thành phần đầu tiên khác nhau.

Giả sử các thành phần được lấy từ một tập có thứ tự toàn phần. Với hai bộ khác nhau:

\[
x=(x_1,\ldots,x_n),\qquad
y=(y_1,\ldots,y_n),
\]

gọi \(k\) là chỉ số nhỏ nhất sao cho \(x_k\ne y_k\). Ta định nghĩa:

\[
x\prec_{\mathrm{lex}}y
\iff x_k\prec y_k.
\]

Nếu hai bộ bằng nhau ở mọi vị trí, chúng bằng nhau. Thêm trường hợp bằng nhau sẽ tạo thứ tự từ điển không chặt.

### 7.1. Ví dụ

Xét các bộ:

\[
(2,4),\quad(2,7),\quad(3,1).
\]

Ta có:

\[
(2,4)\prec_{\mathrm{lex}}(2,7)
\]

vì thành phần đầu bằng nhau, còn \(4<7\) ở thành phần thứ hai.

Đồng thời:

\[
(2,7)\prec_{\mathrm{lex}}(3,1)
\]

vì \(2<3\) ở thành phần đầu tiên khác nhau. Giá trị thành phần thứ hai không cần xét nữa.

Thứ tự từ điển trên các bộ có độ dài cố định từ một tập có thứ tự toàn phần là thứ tự toàn phần. Nó thường được dùng để sắp xếp khóa ghép, cặp tọa độ, phiên bản và bản ghi có nhiều trường.

### 7.2. So sánh khóa ghép trong chương trình

Ví dụ, bản ghi người dùng có khóa \((\text{họ},\text{tên},\text{mã})\). Có thể sắp xếp theo họ trước, nếu trùng họ thì theo tên, nếu tiếp tục trùng thì theo mã.

Thứ tự từ điển làm quy tắc này rõ ràng và nhất quán. Nếu khóa cuối cùng cũng trùng, hai bản ghi có thể xem là bằng nhau theo khóa; thuật toán sắp xếp ổn định có thể giữ thứ tự ban đầu của chúng.

## 8. Thứ tự chặt trong quan hệ phụ thuộc và đồ thị

Trong mô hình phụ thuộc, ký hiệu \(a\prec b\) thường có nghĩa công việc \(a\) phải xảy ra trước công việc \(b\).

Một quan hệ phụ thuộc hợp lệ cần không có chu trình. Nếu có:

\[
a\prec b,\quad b\prec c,\quad c\prec a,
\]

tính bắc cầu sẽ dẫn đến \(a\prec a\), mâu thuẫn với tính không phản xạ. Vì vậy, thứ tự chặt bắc cầu không thể chứa chu trình.

Đồ thị có hướng biểu diễn các phụ thuộc trực tiếp thường là đồ thị có hướng không chu trình (DAG). Bao đóng bắc cầu của quan hệ cạnh cho biết các phụ thuộc gián tiếp.

### 8.1. Ví dụ lập lịch

Giả sử có ba công việc:

- \(A\): chuẩn bị dữ liệu.
- \(B\): huấn luyện mô hình.
- \(C\): đánh giá mô hình.

Các phụ thuộc:

\[
A\prec B,\qquad B\prec C.
\]

Theo tính bắc cầu:

\[
A\prec C.
\]

Nếu quan hệ ban đầu chỉ ghi các phụ thuộc trực tiếp, cặp \(A\prec C\) là quan hệ gián tiếp suy ra được. Thứ tự chặt mô tả ràng buộc trước-sau; nó không bắt buộc hai công việc độc lập phải có thứ tự với nhau.

### 8.2. Sắp xếp topo

Một **thứ tự topo** của DAG là một thứ tự toàn phần trên các đỉnh sao cho mọi cạnh \(u\to v\) đều được tôn trọng: \(u\) xuất hiện trước \(v\).

Có thể tồn tại nhiều thứ tự topo cho cùng một DAG. Ví dụ, nếu \(A\prec C\) và \(B\prec C\), nhưng không có quan hệ giữa \(A\) và \(B\), cả hai dãy:

\[
A,B,C
\qquad\text{và}\qquad
B,A,C
\]

đều hợp lệ.

Thứ tự topo là một cách mở rộng tuyến tính (*linear extension*) của thứ tự bộ phận. Nó thêm lựa chọn giữa các phần tử không so sánh được nhưng vẫn giữ mọi ràng buộc ban đầu.

Nếu đồ thị có chu trình, không tồn tại thứ tự topo. Điều này phản ánh mâu thuẫn trong các ràng buộc trước-sau.

## 9. Ứng dụng trong khoa học máy tính

### 9.1. Sắp xếp và bộ so sánh

Khi sắp xếp dữ liệu, bộ so sánh thường trả lời một trong ba tình huống: phần tử thứ nhất đứng trước, phần tử thứ hai đứng trước hoặc hai khóa bằng nhau.

Một thứ tự chặt toàn phần cung cấp quy tắc so sánh rõ ràng:

- Nếu \(a\prec b\), đặt \(a\) trước \(b\).
- Nếu \(b\prec a\), đặt \(b\) trước \(a\).
- Nếu không có quan hệ theo cả hai chiều trong thứ tự toàn phần, hai khóa bằng nhau.

Trong thực tế, bộ so sánh phải nhất quán và có tính bắc cầu. Nếu kết quả so sánh mâu thuẫn theo chu trình, thuật toán sắp xếp có thể cho kết quả khó dự đoán hoặc không đáp ứng hợp đồng của thư viện.

### 9.2. Xử lý giá trị bằng nhau

Thứ tự không chặt cho phép \(a\preceq b\) ngay cả khi \(a=b\). Điều này hữu ích khi mô tả các cận và điều kiện bao gồm trường hợp bằng nhau.

Ví dụ, tìm kiếm nhị phân tìm vị trí đầu tiên có khóa \(\geq t\) sử dụng điều kiện không chặt. Tìm phần tử đầu tiên có khóa \(>t\) sử dụng điều kiện chặt. Hai truy vấn khác nhau ở việc có bao gồm các phần tử bằng \(t\) hay không.

### 9.3. Lập lịch và quản lý phụ thuộc

Quan hệ trước-sau là thứ tự chặt bộ phận. Tính không phản xạ loại bỏ yêu cầu một công việc phải hoàn tất trước chính nó; tính bắc cầu cho phép suy ra phụ thuộc gián tiếp; tính không chu trình bảo đảm có thể lập một thứ tự thực hiện phù hợp.

### 9.4. Phiên bản và khóa ghép

Phiên bản phần mềm có thể được so sánh theo thứ tự từ điển nếu quy tắc so sánh từng thành phần được xác định. Khóa ghép trong cơ sở dữ liệu cũng có thể dùng cùng nguyên tắc.

Cần xác định rõ quy tắc so sánh từng trường, đặc biệt với chuỗi, số, chữ hoa/chữ thường và giá trị rỗng. Thứ tự từ điển chỉ có ý nghĩa khi thứ tự của từng thành phần đã được xác định.

### 9.5. Chứng minh thuật toán trên thứ tự

Nhiều thuật toán dựa vào một đại lượng giảm nghiêm ngặt để chứng minh quá trình không lặp vô hạn. Nếu mỗi bước làm giảm một phần tử theo một thứ tự tốt (*well-founded order*), thuật toán không thể tạo ra chuỗi giảm vô hạn.

Trên tập số nguyên không âm với thứ tự \(<\), không tồn tại dãy giảm nghiêm ngặt vô hạn:

\[
n_0>n_1>n_2>\cdots\geq0.
\]

Vì vậy, một vòng lặp luôn giảm một biến nguyên không âm phải dừng sau hữu hạn bước. Đây là nền tảng cho lập luận kết thúc của nhiều thuật toán.

## 10. Cách kiểm tra một quan hệ có phải thứ tự chặt hay không chặt

Khi được cho một quan hệ \(R\subseteq A\times A\), hãy kiểm tra theo trình tự:

1. **Kiểm tra phản xạ:** mọi \((a,a)\) có thuộc \(R\) không?
2. **Kiểm tra không phản xạ:** có cặp \((a,a)\) nào thuộc \(R\) không?
3. **Kiểm tra phản đối xứng:** nếu \((a,b)\) và \((b,a)\) cùng thuộc \(R\), có bắt buộc \(a=b\) không?
4. **Kiểm tra bất đối xứng:** nếu \((a,b)\in R\), có chắc \((b,a)\notin R\) không?
5. **Kiểm tra bắc cầu:** từ \((a,b)\) và \((b,c)\), có luôn suy ra \((a,c)\) không?
6. **Kiểm tra toàn phần:** với mọi cặp khác nhau, có ít nhất một chiều so sánh không?

Một quan hệ phản xạ, phản đối xứng và bắc cầu là thứ tự bộ phận không chặt. Một quan hệ không phản xạ và bắc cầu là thứ tự bộ phận chặt. Nếu cần thứ tự toàn phần, phải kiểm tra thêm tính so sánh được giữa mọi cặp phần tử khác nhau.

### 10.1. Ví dụ kiểm tra bằng tập cặp

Cho \(A=\{a,b,c\}\) và:

\[
R=\{(a,a),(b,b),(c,c),(a,b),(b,c),(a,c)\}.
\]

Quan hệ có đủ ba cặp tự liên hệ, không có cặp hai chiều giữa hai phần tử khác nhau và có tính bắc cầu. Vì vậy, đây là thứ tự không chặt. Nó còn là thứ tự toàn phần vì mọi cặp khác nhau đều so sánh được.

Loại các cặp tự liên hệ, ta được:

\[
S=\{(a,b),(b,c),(a,c)\}.
\]

Quan hệ \(S\) không phản xạ, bắc cầu và bất đối xứng, nên là thứ tự chặt toàn phần tương ứng.

### 10.2. Ví dụ một quan hệ không phải thứ tự

Trên \(A=\{a,b\}\), xét:

\[
R=\{(a,b),(b,a)\}.
\]

Quan hệ này không phản xạ vì thiếu \((a,a)\), \((b,b)\). Nó cũng không bất đối xứng vì có cả hai chiều \(aRb\) và \(bRa\). Quan hệ không bắc cầu: từ \(aRb\) và \(bRa\), tính bắc cầu đòi hỏi \(aRa\), nhưng cặp này không tồn tại. Do đó \(R\) không phải thứ tự chặt.

## 11. Những nhầm lẫn thường gặp

**Nhầm thứ tự chặt với thứ tự toàn phần.** Chặt nói về việc không có cặp tự liên hệ; toàn phần nói về việc mọi cặp phần tử khác nhau so sánh được.

**Cho rằng thứ tự chặt không có tính bắc cầu.** Thứ tự chặt vẫn phải bắc cầu. Nếu \(a\prec b\) và \(b\prec c\), bắt buộc có \(a\prec c\).

**Cho rằng thứ tự không chặt phải có tính đối xứng.** Phản đối xứng không có nghĩa là đối xứng. Nếu \(a\preceq b\) và \(b\preceq a\), ta kết luận \(a=b\), chứ không yêu cầu mọi quan hệ đều có cặp đảo.

**Nhầm bất đối xứng với phản đối xứng.** Bất đối xứng cấm cả hai chiều cùng xảy ra; phản đối xứng cho phép cả hai chiều khi hai phần tử bằng nhau.

**Quên thêm hoặc loại đường chéo khi chuyển đổi.** Từ thứ tự không chặt sang chặt phải loại mọi \((a,a)\); chiều ngược lại phải thêm toàn bộ các cặp này.

**Cho rằng thứ tự bộ phận luôn sắp xếp được thành một dãy duy nhất.** Một thứ tự topo có thể tồn tại nhưng không duy nhất; các phần tử không so sánh được có thể đổi chỗ.

**Nhầm cạnh của sơ đồ Hasse với mọi cặp của quan hệ.** Sơ đồ Hasse chỉ vẽ quan hệ phủ; các quan hệ khác được suy ra nhờ tính bắc cầu.

**Dùng phép so sánh không nhất quán trong thuật toán sắp xếp.** Bộ so sánh phải tuân theo quy tắc thứ tự đã chọn, đặc biệt là tính bắc cầu và tính bất đối xứng của quan hệ chặt.

## 12. Bài tập tự kiểm tra

**Bài 1 — Phân loại trên số nguyên.** Trên \(\mathbb{Z}\), hãy cho biết \(<\) và \(\leq\) là thứ tự chặt hay không chặt. Nêu các tính chất tương ứng.

**Bài 2 — Chuyển đổi quan hệ.** Cho \(A=\{1,2,3\}\) và:

\[
R_{\preceq}=
\{(1,1),(2,2),(3,3),(1,2),(1,3),(2,3)\}.
\]

Tìm thứ tự chặt tương ứng.

**Bài 3 — Chiều ngược.** Cho:

\[
R_{\prec}=\{(a,b),(b,c),(a,c)\}
\]

trên \(A=\{a,b,c\}\). Hãy xây dựng thứ tự không chặt tương ứng.

**Bài 4 — Tập con.** Trên \(\mathcal{P}(\{1,2\})\), giải thích vì sao \(\subseteq\) là thứ tự không chặt và \(\subsetneq\) là thứ tự chặt. Hai tập \(\{1\}\) và \(\{2\}\) có so sánh được không?

**Bài 5 — Kiểm tra quan hệ.** Trên \(A=\{a,b,c\}\), xét:

\[
R=\{(a,b),(b,c),(a,c)\}.
\]

Chứng minh \(R\) là thứ tự chặt. Quan hệ có toàn phần không?

**Bài 6 — Phản đối xứng và bất đối xứng.** Giải thích sự khác nhau giữa hai tính chất bằng quan hệ \(\leq\) và \(<\) trên số nguyên.

**Bài 7 — Quan hệ phủ.** Với tập \(\{1,2,3,6\}\) theo quan hệ chia hết, liệt kê các cặp phủ và mô tả sơ đồ Hasse.

**Bài 8 — Thứ tự từ điển.** So sánh các bộ \((2,5,1)\), \((2,5,3)\) và \((3,0,0)\) theo thứ tự từ điển.

**Bài 9 — Phụ thuộc công việc.** Cho các quan hệ \(A\prec C\), \(B\prec C\). Hai công việc \(A\) và \(B\) có bắt buộc phải có thứ tự với nhau không? Liệt kê hai thứ tự topo hợp lệ.

**Bài 10 — Chứng minh kết thúc.** Một vòng lặp tiếp tục khi \(n>0\), trong đó \(n\) là số nguyên không âm, và mỗi vòng cập nhật \(n:=n-1\). Giải thích vì sao vòng lặp phải dừng.

**Đáp án gợi ý:**

1. \(<\) là thứ tự chặt toàn phần: không phản xạ, bắc cầu và bất đối xứng. \(\leq\) là thứ tự không chặt toàn phần: phản xạ, phản đối xứng và bắc cầu.
2. Loại các cặp \((1,1),(2,2),(3,3)\), thu được \(\{(1,2),(1,3),(2,3)\}\).
3. Thêm \((a,a),(b,b),(c,c)\), thu được \(R_{\preceq}=R_{\prec}\cup\Delta_A\).
4. Bao hàm \(\subseteq\) phản xạ, phản đối xứng và bắc cầu; bao hàm thực sự không phản xạ và bắc cầu. Hai tập đơn không so sánh được.
5. Không có cặp tự liên hệ; quan hệ bắc cầu vì từ \((a,b)\), \((b,c)\) đã có \((a,c)\); quan hệ bất đối xứng. Mọi cặp khác nhau đều có một chiều so sánh, nên đây là thứ tự chặt toàn phần.
6. Với \(\leq\), hai chiều chỉ có thể cùng đúng khi hai số bằng nhau, nên phản đối xứng; với \(<\), hai chiều không thể cùng đúng, nên bất đối xứng.
7. Các cặp phủ là \((1,2),(1,3),(2,6),(3,6)\). Sơ đồ có 1 ở dưới, 2 và 3 ở giữa, 6 ở trên.
8. \((2,5,1)\prec_{\mathrm{lex}}(2,5,3)\prec_{\mathrm{lex}}(3,0,0)\).
9. Không. Không có quan hệ phụ thuộc giữa \(A\) và \(B\); cả \(A,B,C\) và \(B,A,C\) đều là thứ tự topo hợp lệ.
10. Giá trị \(n\) là số nguyên không âm và giảm nghiêm ngặt sau mỗi vòng. Không tồn tại dãy giảm nghiêm ngặt vô hạn trong \(\mathbb{N}\), nên vòng lặp phải dừng.

## 13. Kết luận học tập

Thứ tự không chặt là quan hệ phản xạ, phản đối xứng và bắc cầu. Thứ tự chặt là quan hệ không phản xạ và bắc cầu; từ hai tính chất này suy ra bất đối xứng. Hai dạng liên hệ trực tiếp qua đường chéo:

\[
a\prec b\iff a\preceq b\land a\ne b,
\]

\[
a\preceq b\iff a\prec b\lor a=b.
\]

Tính toàn phần là điều kiện bổ sung về khả năng so sánh mọi cặp phần tử khác nhau, không phải điều kiện phân biệt chặt và không chặt. Sơ đồ Hasse biểu diễn các quan hệ phủ của thứ tự bộ phận; thứ tự topo mở rộng một thứ tự bộ phận thành một thứ tự toàn phần phù hợp.

Trong khoa học máy tính, thứ tự chặt mô tả quan hệ trước-sau, phụ thuộc và thứ tự ưu tiên; thứ tự không chặt diễn đạt các điều kiện có bao gồm trường hợp bằng nhau. Khi xây dựng mô hình hoặc thuật toán, hãy xác định rõ tính phản xạ, phản đối xứng, bất đối xứng, bắc cầu và tính toàn phần cần thiết cho bài toán.
