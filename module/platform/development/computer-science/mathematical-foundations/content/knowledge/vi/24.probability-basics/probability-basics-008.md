# Công thức xác suất toàn phần

Một hệ thống có thể gửi yêu cầu tới nhiều máy chủ. Mỗi máy chủ nhận một tỷ lệ lưu lượng khác nhau và có một tỷ lệ lỗi riêng. Muốn tính tỷ lệ lỗi của toàn hệ thống, ta không thể chỉ cộng các tỷ lệ lỗi, cũng không thể lấy trung bình cộng nếu các máy chủ nhận lượng yêu cầu khác nhau.

**Công thức xác suất toàn phần** cho cách kết hợp đúng: chia không gian mẫu thành các trường hợp không chồng lấn, tính xác suất biến cố trong từng trường hợp, rồi cộng lại theo trọng số của các trường hợp đó.

Đây là một kỹ thuật mô hình hóa quan trọng trong khoa học máy tính. Nó biến câu hỏi tổng thể thành những câu hỏi cục bộ dễ mô tả hơn, đồng thời chỉ rõ điều kiện để việc chia trường hợp không đếm thừa hoặc bỏ sót kết quả.

## 1. Ôn lại các thành phần cần thiết

Gọi \(\Omega\) là không gian mẫu của một phép thử ngẫu nhiên, \(B\) là biến cố cần tính xác suất.

Ví dụ:

- Phép thử: chọn ngẫu nhiên một yêu cầu theo mô hình lưu lượng đã xác định.
- \(B\): yêu cầu bị lỗi.
- \(A_i\): yêu cầu được xử lý bởi máy chủ thứ \(i\).

Nếu \(P(A_i)>0\), xác suất có điều kiện được định nghĩa bởi

\[
P(B\mid A_i)=\frac{P(B\cap A_i)}{P(A_i)}.
\]

Suy ra quy tắc nhân:

\[
\boxed{P(B\cap A_i)=P(B\mid A_i)P(A_i).}
\]

Hai đại lượng cần phân biệt là:

- \(P(B\mid A_i)\): tỷ lệ xảy ra \(B\) trong phạm vi trường hợp \(A_i\).
- \(P(B\cap A_i)\): xác suất vừa rơi vào trường hợp \(A_i\), vừa xảy ra \(B\), tính trên toàn bộ không gian mẫu.

Công thức xác suất toàn phần cộng các xác suất loại thứ hai, chứ không cộng trực tiếp các xác suất có điều kiện loại thứ nhất.

## 2. Chia trường hợp bằng một phân hoạch

Một họ biến cố hữu hạn \(A_1,\ldots,A_n\) tạo thành một **phân hoạch** của \(\Omega\) nếu:

1. Các phần không rỗng.
2. Chúng rời nhau từng đôi:

\[
A_i\cap A_j=\varnothing\qquad\text{khi }i\ne j.
\]

3. Chúng phủ toàn bộ không gian mẫu:

\[
\bigcup_{i=1}^{n}A_i=\Omega.
\]

Như vậy mỗi kết quả thuộc **đúng một** trường hợp.

Để dùng các xác suất có điều kiện trong công thức theo dạng thông thường, ta còn giả sử

\[
P(A_i)>0\qquad\text{với mọi }i.
\]

Điều kiện xác suất dương là điều kiện bổ sung để các tỷ số có nghĩa; một tập không rỗng không phải lúc nào cũng có xác suất dương trong mọi mô hình.

### 2.1. Ví dụ phân hoạch phù hợp

Nếu mỗi yêu cầu được giao đúng một trong ba máy chủ, thì các biến cố “được giao máy 1”, “được giao máy 2”, “được giao máy 3” là một phân hoạch.

Các nhóm “có dùng thiết bị di động” và “có tài khoản trả phí” thường không phải phân hoạch: một người có thể vừa thuộc cả hai nhóm, còn người dùng máy tính với tài khoản miễn phí có thể không thuộc nhóm nào.

### 2.2. Vì sao cần cả rời nhau lẫn phủ hết?

- Nếu các trường hợp chồng lấn, một kết quả có thể bị tính nhiều lần.
- Nếu các trường hợp không phủ hết, một số kết quả bị bỏ sót.

Điều kiện

\[
\sum_iP(A_i)=1
\]

là một hệ quả cần thiết của phân hoạch, nhưng riêng nó chưa chứng minh các tập thật sự là một phân hoạch.

Ví dụ, với \(\Omega=\{1,2,3,4\}\) đồng khả năng, cho \(A_1=\{1,2\}\), \(A_2=\{2,3\}\). Hai xác suất đều bằng \(1/2\), tổng bằng \(1\), nhưng kết quả \(2\) bị chồng lấn và kết quả \(4\) bị bỏ sót.

## 3. Phát biểu công thức xác suất toàn phần

Nếu \(A_1,\ldots,A_n\) là một phân hoạch của \(\Omega\), với mọi \(P(A_i)>0\), thì với biến cố \(B\):

\[
\boxed{
P(B)=\sum_{i=1}^{n}P(B\mid A_i)P(A_i).
}
\]

Dạng khai triển:

\[
P(B)
=P(B\mid A_1)P(A_1)
+\cdots+
P(B\mid A_n)P(A_n).
\]

Diễn giải từng số hạng:

\[
\underbrace{P(A_i)}_{\text{xác suất chọn trường hợp }i}
\times
\underbrace{P(B\mid A_i)}_{\text{xác suất }B\text{ trong trường hợp }i}.
\]

Tích đó là đóng góp của trường hợp \(i\) vào xác suất tổng thể.

Không cần giả sử \(B\) độc lập với \(A_i\). Thực tế, công thức hữu ích chính vì xác suất của \(B\) có thể khác nhau giữa các trường hợp.

## 4. Chứng minh bằng các phần rời nhau

Vì các \(A_i\) phủ \(\Omega\):

\[
B=B\cap\Omega
=B\cap\left(\bigcup_{i=1}^{n}A_i\right).
\]

Dùng tính phân phối:

\[
B=\bigcup_{i=1}^{n}(B\cap A_i).
\]

Các biến cố \(B\cap A_i\) rời nhau từng đôi, vì

\[
(B\cap A_i)\cap(B\cap A_j)
=B\cap(A_i\cap A_j)
=\varnothing\qquad(i\ne j).
\]

Do tính cộng xác suất trên các biến cố rời nhau:

\[
P(B)=\sum_{i=1}^{n}P(B\cap A_i).
\]

Áp dụng quy tắc nhân cho từng phần:

\[
P(B\cap A_i)=P(B\mid A_i)P(A_i),
\]

ta được công thức xác suất toàn phần.

Chứng minh tách thành hai ý độc lập:

1. Phân hoạch bảo đảm phép cộng không đếm trùng và không bỏ sót.
2. Xác suất có điều kiện cho phép viết xác suất mỗi phần dưới dạng một tích.

Khi áp dụng sai công thức, thường một trong hai ý này đã bị bỏ qua.

## 5. Trường hợp hai nhánh: một biến cố và biến cố đối

Nếu \(0<P(A)<1\), hai biến cố \(A,A^c\) là một phân hoạch có xác suất dương. Do đó:

\[
\boxed{
P(B)=P(B\mid A)P(A)+P(B\mid A^c)P(A^c).
}
\]

Vì \(P(A^c)=1-P(A)\), cũng có thể viết:

\[
P(B)=P(B\mid A)P(A)+P(B\mid A^c)(1-P(A)).
\]

### Ví dụ bộ nhớ đệm

Giả sử một yêu cầu có xác suất trúng bộ nhớ đệm là \(0{,}9\). Nếu trúng bộ nhớ đệm, xác suất xử lý lỗi là \(0{,}01\); nếu không trúng, xác suất lỗi là \(0{,}2\).

Đặt:

- \(H\): trúng bộ nhớ đệm.
- \(E\): yêu cầu bị lỗi.

Ta có:

\[
P(E)=P(E\mid H)P(H)+P(E\mid H^c)P(H^c),
\]

\[
P(E)=0{,}01\times0{,}9+0{,}2\times0{,}1=0{,}029.
\]

Tỷ lệ lỗi toàn hệ thống là \(2{,}9\%\) trong mô hình này.

Hai đóng góp là:

- Lỗi ở nhánh trúng bộ nhớ đệm: \(0{,}009\).
- Lỗi ở nhánh không trúng bộ nhớ đệm: \(0{,}020\).

Nhánh thứ hai ít gặp hơn nhưng đóng góp nhiều lỗi hơn vì tỷ lệ lỗi có điều kiện lớn hơn.

## 6. Ví dụ đầy đủ: ba máy chủ nhận lưu lượng khác nhau

Giả sử mỗi yêu cầu được phân công đúng một máy chủ. Tỷ lệ phân công và tỷ lệ lỗi theo mô hình:

| Máy chủ | Biến cố | Tỷ lệ lưu lượng \(P(A_i)\) | Tỷ lệ lỗi \(P(E\mid A_i)\) |
|---|---|---:|---:|
| Máy 1 | \(A_1\) | 0,5 | 0,01 |
| Máy 2 | \(A_2\) | 0,3 | 0,04 |
| Máy 3 | \(A_3\) | 0,2 | 0,08 |

Các trọng số cộng bằng \(0{,}5+0{,}3+0{,}2=1\). Các biến cố máy chủ tạo thành phân hoạch theo giả thiết phân công.

Xác suất lỗi tổng thể:

\[
\begin{aligned}
P(E)
&=0{,}01\times0{,}5
+0{,}04\times0{,}3
+0{,}08\times0{,}2\\
&=0{,}005+0{,}012+0{,}016\\
&=0{,}033.
\end{aligned}
\]

Kết quả là \(3{,}3\%\).

### 6.1. Kiểm tra bằng tần số giả định

Nếu biểu diễn đúng các tỷ lệ trên bằng một bảng gồm 10.000 yêu cầu:

| Máy chủ | Số yêu cầu | Số lỗi tương ứng |
|---|---:|---:|
| Máy 1 | 5.000 | 50 |
| Máy 2 | 3.000 | 120 |
| Máy 3 | 2.000 | 160 |
| Tổng | 10.000 | 330 |

Tỷ lệ lỗi trong bảng là

\[
\frac{330}{10000}=0{,}033.
\]

Đây là một bảng minh họa các tỷ lệ của mô hình. Nếu thực sự gửi 10.000 yêu cầu ngẫu nhiên, số yêu cầu và số lỗi quan sát được không bắt buộc đúng chính xác các con số trong bảng.

### 6.2. Vì sao trung bình cộng không đúng?

Trung bình cộng ba tỷ lệ lỗi là

\[
\frac{0{,}01+0{,}04+0{,}08}{3}
\approx0{,}04333,
\]

khác \(0{,}033\).

Phép tính này gán trọng số \(1/3\) cho mỗi máy, trong khi một yêu cầu ngẫu nhiên không chọn đều ba máy. Nếu thật sự chọn đều một máy trước, rồi chọn một yêu cầu theo phân phối trong máy đó, ta đang mô tả một phép thử khác và có thể thu được tỷ lệ \(0{,}04333\).

Điểm quan trọng là xác suất cần tính phụ thuộc đối tượng lấy mẫu: chọn đều máy chủ khác với chọn yêu cầu theo lưu lượng toàn hệ thống.

## 7. Cách đọc công thức bằng cây xác suất

Mạng ba máy chủ có thể được biểu diễn thành cây hai tầng:

```mermaid
graph LR
    O[Chọn một yêu cầu] -->|0,5| A1[Máy 1]
    O -->|0,3| A2[Máy 2]
    O -->|0,2| A3[Máy 3]
    A1 -->|0,01| E1[Lỗi tại máy 1]
    A1 -->|0,99| S1[Không lỗi tại máy 1]
    A2 -->|0,04| E2[Lỗi tại máy 2]
    A2 -->|0,96| S2[Không lỗi tại máy 2]
    A3 -->|0,08| E3[Lỗi tại máy 3]
    A3 -->|0,92| S3[Không lỗi tại máy 3]
```

Hai quy tắc đọc cây:

1. **Nhân dọc một đường:** xác suất đến một lá bằng tích các xác suất có điều kiện dọc đường đó.
2. **Cộng các lá rời nhau:** xác suất lỗi bằng tổng xác suất của ba lá lỗi.

Chẳng hạn:

\[
P(A_3\cap E)=0{,}2\times0{,}08=0{,}016.
\]

Nhãn \(0{,}08\) ở nhánh từ máy 3 là \(P(E\mid A_3)\), không phải \(P(E)\). Còn \(0{,}016\) là xác suất vừa đi máy 3 vừa lỗi trên toàn bộ phép thử.

Tổng xác suất tất cả sáu lá phải bằng \(1\), vì chúng rời nhau và mô tả mọi khả năng của cây.

## 8. Công thức là một trung bình có trọng số

Đặt

\[
w_i=P(A_i),\qquad p_i=P(B\mid A_i).
\]

Khi đó:

\[
P(B)=\sum_{i=1}^{n}w_i p_i,
\]

với

\[
w_i\ge0,\qquad \sum_iw_i=1.
\]

Đây là một trung bình có trọng số. Do đó:

\[
\boxed{\min_i p_i\le P(B)\le\max_i p_i.}
\]

Trong ví dụ ba máy, tỷ lệ lỗi tổng thể phải nằm giữa \(1\%\) và \(8\%\). Kết quả \(3{,}3\%\) vượt qua kiểm tra này. Nếu tính ra \(13\%\), chắc chắn có sai sót trong dữ kiện hoặc phép tính.

Một số trường hợp đặc biệt:

- Nếu các trọng số bằng nhau, công thức trở thành trung bình cộng.
- Nếu mọi \(p_i=p\), xác suất tổng thể cũng bằng \(p\), bất kể các trọng số.
- Nếu một nhóm có trọng số nhỏ, tỷ lệ rất cao trong nhóm đó không tự động làm xác suất tổng thể cao tương ứng.

Cận trên và dưới là một phép kiểm tra nhanh, chưa đủ để chứng minh một đáp án cụ thể là đúng.

## 9. Tỷ lệ tổng thể thay đổi khi cơ cấu nhóm thay đổi

Giữ nguyên các tỷ lệ lỗi theo máy \(0{,}01\), \(0{,}04\), \(0{,}08\), nhưng thay tỷ lệ lưu lượng thành

\[
P(A_1)=0{,}2,\quad
P(A_2)=0{,}3,\quad
P(A_3)=0{,}5.
\]

Xác suất lỗi mới:

\[
P(E)=0{,}01\times0{,}2+0{,}04\times0{,}3+0{,}08\times0{,}5
=0{,}054.
\]

Tỷ lệ lỗi tổng thể tăng từ \(3{,}3\%\) lên \(5{,}4\%\), dù tỷ lệ lỗi của từng máy không đổi. Nguyên nhân trong mô hình là nhiều lưu lượng hơn đi vào nhóm có tỷ lệ lỗi cao.

Điều này giải thích vì sao khi so sánh hai giai đoạn hoặc hai hệ thống, cần xem cả:

- Xác suất biến cố trong từng nhóm.
- Tỷ lệ xuất hiện của từng nhóm.

Một chỉ số tổng thể có thể thay đổi vì chất lượng trong nhóm thay đổi, vì cơ cấu nhóm thay đổi, hoặc cả hai.

### 9.1. Đánh giá một thay đổi trong giả thiết trọng số cố định

Trở lại tỷ lệ lưu lượng \(0{,}5,0{,}3,0{,}2\). Nếu giảm tỷ lệ lỗi máy 3 từ \(0{,}08\) xuống \(0{,}03\), còn mọi đại lượng khác giữ nguyên, xác suất lỗi giảm:

\[
0{,}2\times(0{,}08-0{,}03)=0{,}01.
\]

Tỷ lệ tổng thể mới là \(0{,}033-0{,}01=0{,}023\).

Đây là phép tính theo kịch bản có giả thiết cố định. Tự nó không chứng minh tác động nhân quả của một thay đổi thực tế, vì trên hệ thống thật, tỷ lệ phân công hoặc các nhóm khác cũng có thể thay đổi.

## 10. Phân biệt công thức toàn phần với công thức Bayes

Công thức toàn phần tính một xác suất tổng thể từ các trường hợp:

\[
P(B)=\sum_iP(B\mid A_i)P(A_i).
\]

Ví dụ: biết lưu lượng theo máy và tỷ lệ lỗi từng máy, tính tỷ lệ lỗi chung.

Một câu hỏi khác là: đã biết yêu cầu bị lỗi, xác suất nó đến từ máy 3 là bao nhiêu? Đó là xác suất ngược chiều điều kiện:

\[
P(A_3\mid E).
\]

Nếu \(P(E)>0\), công thức Bayes cho:

\[
P(A_3\mid E)
=\frac{P(E\mid A_3)P(A_3)}{P(E)}.
\]

Trong ví dụ:

\[
P(A_3\mid E)=\frac{0{,}08\times0{,}2}{0{,}033}
=\frac{16}{33}
\approx0{,}4848.
\]

Tỷ lệ \(8\%\) là xác suất lỗi khi đã biết máy 3. Tỷ lệ khoảng \(48{,}48\%\) là xác suất thuộc máy 3 khi đã biết lỗi. Chúng trả lời hai câu hỏi khác nhau.

Vai trò của công thức toàn phần ở đây là tính mẫu số \(P(E)\), bằng cách tổng hợp mọi nguồn có thể tạo ra lỗi. Không được chỉ giữ đóng góp của riêng máy 3 khi chuẩn hóa câu hỏi ngược.

## 11. Khi đang xét trong một điều kiện khác

Giả sử chỉ quan tâm các yêu cầu trong giờ cao điểm, ký hiệu biến cố đó là \(C\), với \(P(C)>0\).

Nếu \(A_1,\ldots,A_n\) vẫn là phân hoạch theo máy chủ, có thể áp dụng công thức toàn phần **bên trong phạm vi \(C\)**:

\[
\boxed{
P(B\mid C)
=\sum_iP(B\mid A_i\cap C)P(A_i\mid C),
}
\]

trong đó chỉ cộng những chỉ số có \(P(A_i\cap C)>0\).

Hai điều phải điều chỉnh cùng lúc:

- Tỷ lệ phân công dùng \(P(A_i\mid C)\), không mặc nhiên dùng tỷ lệ toàn ngày \(P(A_i)\).
- Tỷ lệ lỗi dùng \(P(B\mid A_i\cap C)\), không mặc nhiên dùng tỷ lệ lỗi toàn ngày trong máy \(i\).

Công thức này có thể được chứng minh bằng cách phân chia \(B\cap C\) theo các \(A_i\), rồi chia cho \(P(C)\).

Việc lọc dữ liệu làm thay đổi phạm vi mẫu. Đây là lý do một bảng tổng hợp theo nhóm phải ghi rõ các tỷ lệ được đo trên toàn bộ dữ liệu hay trên dữ liệu đã lọc.

## 12. Trường hợp một nhánh có xác suất bằng không

Giả sử \(A_1,\ldots,A_n\) tạo thành phân hoạch nhưng có \(P(A_j)=0\). Khi ấy:

\[
P(B\cap A_j)=0,
\]

vì \(B\cap A_j\subseteq A_j\).

Công thức luôn có nghĩa ở dạng:

\[
P(B)=\sum_iP(B\cap A_i).
\]

Khi chuyển sang dạng xác suất có điều kiện, chỉ cần viết:

\[
\boxed{
P(B)=\sum_{i:P(A_i)>0}P(B\mid A_i)P(A_i).
}
\]

Không cần tính \(P(B\mid A_j)\) bằng một tỷ số có mẫu bằng không. Cách viết “xác suất không xác định nhân với 0” không phải một phép tính hợp lệ theo định nghĩa tỷ số đang dùng.

Trong dữ liệu quan sát, một nhóm không có bản ghi cũng không cung cấp được tỷ lệ thực nghiệm trong nhóm. Điều đó khác với việc đã biết xác suất lý thuyết của nhóm bằng không; cần phân biệt thiếu dữ liệu với một khẳng định của mô hình.

## 13. Mở rộng cho nhiều trường hợp

Công thức không bị giới hạn ở hai hoặc ba nhóm. Nếu \(A_1,A_2,\ldots\) là một phân hoạch đếm được, ta có:

\[
P(B)=\sum_{i=1}^{\infty}P(B\cap A_i).
\]

Khi mọi phần được dùng có xác suất dương:

\[
P(B)=\sum_{i=1}^{\infty}P(B\mid A_i)P(A_i).
\]

Các số hạng không âm và tổng không vượt \(1\). Tính cộng đếm được của xác suất cho phép mở rộng từ tổng hữu hạn sang tổng vô hạn đếm được.

Ví dụ, các nhóm có thể được xác định theo số lần thử lại bằng \(0,1,2,\ldots\), nếu mô hình bảo đảm mỗi kết quả thuộc đúng một trong các nhóm đó. Nếu mô hình còn cho phép trường hợp không bao giờ kết thúc, cần đưa trường hợp ấy vào phạm vi phân loại thay vì tự bỏ qua.

Không thay tổng đếm được bằng một “tổng trên mọi giá trị thực” một cách tùy ý. Khi chia theo đại lượng liên tục, cần công cụ tương ứng như tích phân và định nghĩa xác suất có điều kiện phù hợp; đó là phần mở rộng ngoài công thức hữu hạn đang tập trung trong bài.

## 14. Quy trình áp dụng có thể kiểm tra

### Bước 1: viết rõ biến cố đích

Đang cần \(P(B)\) hay \(P(A_i\mid B)\)? Một câu hỏi tổng thể và một câu hỏi ngược điều kiện có thể dùng cùng dữ kiện nhưng cần kết quả khác nhau.

### Bước 2: chọn biến để chia trường hợp

Có thể chia theo máy chủ, loại đầu vào, nhánh thuật toán, trạng thái bộ nhớ đệm hoặc nhóm người dùng. Chọn nhóm sao cho các xác suất có điều kiện được biết hoặc dễ tính.

### Bước 3: xác minh phân hoạch

Mỗi kết quả phải vào đúng một nhóm. Kiểm tra riêng rời nhau và phủ hết; không chỉ nhìn tổng trọng số.

### Bước 4: lập bảng trọng số và xác suất có điều kiện

Mỗi dòng cần có:

\[
A_i,\qquad P(A_i),\qquad P(B\mid A_i).
\]

Nếu dữ kiện là phần trăm, đổi về số trong \([0,1]\) nhất quán trước khi nhân. Ví dụ, \(5\%=0{,}05\), không phải \(5\).

### Bước 5: tính đóng góp và cộng

\[
q_i=P(A_i)P(B\mid A_i),
\qquad
P(B)=\sum_iq_i.
\]

Các \(q_i\) giúp nhìn thấy nhóm nào đóng góp nhiều nhất vào xác suất tổng thể.

### Bước 6: kiểm tra giới hạn và ý nghĩa

- Trọng số không âm và tổng bằng \(1\).
- Xác suất có điều kiện nằm trong \([0,1]\).
- Xác suất tổng thể nằm giữa nhỏ nhất và lớn nhất của các xác suất có điều kiện được dùng.
- Phép thử, nhóm và đơn vị lấy mẫu phải nhất quán.

Các kiểm tra số học không thay thế được điều kiện phân hoạch, nhưng có thể phát hiện nhanh lỗi chuyển phần trăm hoặc gán sai trọng số.

## 15. Những sai lầm thường gặp

| Sai lầm | Vì sao sai? | Cách sửa |
|---|---|---|
| Cộng trực tiếp \(P(B\mid A_i)\) | Các tỷ lệ được tính trong những phạm vi khác nhau | Nhân từng tỷ lệ với \(P(A_i)\) trước khi cộng |
| Lấy trung bình cộng cho mọi nhóm | Ngầm cho rằng các trọng số bằng nhau | Dùng tỷ lệ xuất hiện thực tế của nhóm trong mô hình |
| Nhầm \(P(B\mid A_i)\) với \(P(A_i\mid B)\) | Đổi chiều điều kiện làm thay đổi câu hỏi | Viết rõ biến cố nằm sau dấu điều kiện |
| Dùng hai nhóm chồng lấn | Đếm trùng các kết quả nằm trong giao | Tạo các nhóm rời nhau, chẳng hạn dùng giao và phần bù |
| Bỏ nhóm “khác” | Có thể chưa phủ hết không gian mẫu | Bổ sung các trường hợp còn thiếu |
| Tự cho rằng phải độc lập mới dùng được | Nhầm với quy tắc nhân các xác suất riêng | Giữ xác suất có điều kiện trong công thức |
| Gán tỷ lệ cho nhóm không có mẫu quan sát | Không có mẫu số để ước lượng trong nhóm | Phân biệt thiếu dữ liệu với nhánh xác suất bằng không |
| Dùng trọng số toàn bộ sau khi lọc một nhóm dữ liệu | Phạm vi lấy mẫu đã thay đổi | Tính lại trọng số trong điều kiện đang xét |

## 16. Bài tập tự kiểm tra

### Bài 1: hai loại đầu vào

Một chương trình nhận đầu vào loại 1 với xác suất \(0{,}7\), loại 2 với xác suất \(0{,}3\). Xác suất xử lý lỗi tương ứng là \(0{,}02\) và \(0{,}06\). Giả sử hai loại rời nhau và bao phủ mọi đầu vào. Tính xác suất lỗi.

**Gợi ý lời giải:** \(0{,}7\times0{,}02+0{,}3\times0{,}06=0{,}032\), tức \(3{,}2\%\).

### Bài 2: phát hiện trọng số sai

Ba nhóm có tỷ lệ lỗi \(1\%\), \(5\%\), \(9\%\). Có thể kết luận tỷ lệ lỗi chung là \(5\%\) không?

**Gợi ý lời giải:** Chưa đủ dữ kiện. \(5\%\) là trung bình cộng, đúng nếu các nhóm có trọng số bằng nhau, và cũng có thể đúng với một số trọng số khác. Cần biết cơ cấu nhóm để tính xác suất cụ thể. Tuy nhiên xác suất chung phải nằm trong đoạn từ \(1\%\) đến \(9\%\).

### Bài 3: hai nhóm không tạo phân hoạch

Trong tập \(\{1,2,3,4\}\) đồng khả năng, cho \(A_1=\{1,2\}\), \(A_2=\{2,3\}\), \(B=\{2\}\). Nếu cộng \(P(B\mid A_1)P(A_1)+P(B\mid A_2)P(A_2)\), thu được gì? Vì sao không bằng \(P(B)\)?

**Gợi ý lời giải:** Mỗi số hạng bằng \((1/2)(1/2)=1/4\), tổng bằng \(1/2\), trong khi \(P(B)=1/4\). Kết quả \(2\) bị đếm hai lần vì hai nhóm chồng lấn.

### Bài 4: dùng kết quả để tính biến cố đối

Một hệ thống có xác suất lỗi tổng thể \(0{,}032\) như Bài 1. Nếu “không lỗi” là đúng phần đối của “lỗi”, tính xác suất không lỗi. Có thể tính theo từng nhóm rồi cộng không?

**Gợi ý lời giải:** Xác suất không lỗi là \(1-0{,}032=0{,}968\). Tính theo nhóm cũng cho \(0{,}7\times0{,}98+0{,}3\times0{,}94=0{,}968\).

### Bài 5: thay đổi cơ cấu nhóm

Giữ nguyên hai tỷ lệ lỗi \(0{,}02\) và \(0{,}06\), nhưng đổi trọng số hai nhóm thành \(0{,}4\) và \(0{,}6\). Tỷ lệ lỗi chung thay đổi ra sao?

**Gợi ý lời giải:** Tỷ lệ mới là \(0{,}4\times0{,}02+0{,}6\times0{,}06=0{,}044\). Nó tăng từ \(3{,}2\%\) lên \(4{,}4\%\) vì nhóm có tỷ lệ lỗi cao nhận trọng số lớn hơn.

### Bài 6: viết công thức trước khi thay số

Một thuật toán chọn nhánh \(A_1,A_2,A_3\), mỗi lần chạy chọn đúng một nhánh. Gọi \(S\) là biến cố thành công. Hãy viết xác suất thành công theo các xác suất nhánh và tỷ lệ thành công trong nhánh.

**Gợi ý lời giải:** Với các nhánh có xác suất dương, \(P(S)=\sum_{i=1}^{3}P(S\mid A_i)P(A_i)\). Nếu một nhánh có xác suất bằng không, bỏ số hạng có điều kiện của nhánh đó và giữ cách biểu diễn bằng giao khi cần.

## 17. Những điều cần nắm vững

Công thức xác suất toàn phần dựa trên một phân hoạch: các trường hợp rời nhau và phủ hết không gian mẫu. Nó tính xác suất tổng thể bằng tổng của xác suất xảy ra trong từng trường hợp nhân với xác suất rơi vào trường hợp đó.

Cách dùng đúng luôn bắt đầu từ phép thử và cách chia nhóm. Khi nhóm có kích thước khác nhau, cần trọng số; khi lọc phạm vi, cần trọng số và xác suất có điều kiện trong phạm vi mới. Việc phân biệt xác suất có điều kiện, xác suất đồng thời và xác suất tổng thể giúp các phép tính có ý nghĩa và kiểm tra được.
