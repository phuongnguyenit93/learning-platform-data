# Tính vô hạn và sự khác biệt giữa vô hạn với hữu hạn rất lớn

Một không gian có \(2^{100}\) cấu hình có thể quá lớn để liệt kê trong một nhiệm vụ thực tế, nhưng vẫn là hữu hạn. Ngược lại, tập số tự nhiên có quy tắc mô tả rất ngắn nhưng không có số phần tử hữu hạn. Kích thước khó hình dung và tính vô hạn là hai vấn đề khác nhau.

Bài học thuộc chương **Lực lượng và vô hạn**, trong nền tảng toán học cho khoa học máy tính. Mục tiêu là phân biệt hữu hạn, không bị chặn và vô hạn; nhận ra những thay đổi trong lập luận khi chuyển từ tập hữu hạn sang tập vô hạn; và liên hệ với không gian dữ liệu, thuật toán duyệt và chứng minh kết thúc.

## 1. Định nghĩa hữu hạn và vô hạn

Đặt:

\[
I_n=\{0,1,\ldots,n-1\}
\qquad(n\in\mathbb N),
\]

với \(I_0=\varnothing\).

Một tập \(A\) là **hữu hạn** nếu có một số tự nhiên \(n\) và một song ánh:

\[
I_n\to A.
\]

Khi đó \(|A|=n\). Phép đánh số không lặp và không bỏ sót chứng minh tập có đúng \(n\) phần tử.

Một tập là **vô hạn** nếu không hữu hạn, tức không có số tự nhiên \(n\) nào làm số phần tử của nó.

Định nghĩa không dùng các tiêu chí như:

- Có thể viết hết các phần tử trong thời gian đang có hay không.
- Con số đếm có dễ hình dung hay không.
- Công thức mô tả tập có dài hay ngắn.

Đó là những yếu tố khác với tính hữu hạn theo toán học.

## 2. Số hữu hạn có thể lớn đến mức nào?

Các số:

\[
10^{100},
\qquad
2^{1000},
\qquad
10^{10^{100}}
\]

đều hữu hạn. Mỗi biểu thức chỉ dùng hữu hạn phép toán trên các số nguyên hữu hạn.

Số \(10^{10^{100}}\) có biểu diễn thập phân là chữ số \(1\) rồi đến \(10^{100}\) chữ số \(0\). Số chữ số rất lớn, nhưng vẫn là một số hữu hạn:

\[
10^{100}+1.
\]

Không cần viết hết các chữ số để biết số ấy hữu hạn.

### 2.1. Không có số tự nhiên hữu hạn lớn nhất

Với bất kỳ số tự nhiên \(N\), số \(N+1\) cũng là số tự nhiên và lớn hơn \(N\).

Điều này không làm từng số \(N\) trở thành vô hạn. Nó nói rằng **tập các số tự nhiên không có một cận trên hữu hạn trong các số tự nhiên**.

Cần phân biệt:

- Mỗi phần tử \(N\) là một số hữu hạn.
- Toàn bộ tập \(\mathbb N\) là một tập vô hạn.

## 3. Vì sao tập số tự nhiên vô hạn?

Giả sử \(\mathbb N\) hữu hạn. Vì không rỗng, nó sẽ có một phần tử lớn nhất \(M\).

Nhưng \(M+1\in\mathbb N\) và \(M+1>M\), mâu thuẫn với việc \(M\) lớn nhất.

Vậy:

\[
\boxed{\mathbb N\text{ là tập vô hạn}.}
\]

Một cách tổng quát để chứng minh vô hạn là tạo được các phần tử:

\[
x_0,x_1,x_2,\ldots
\]

phân biệt với nhau. Ánh xạ \(n\mapsto x_n\) là một đơn ánh từ \(\mathbb N\) vào tập đang xét, nên tập đó không thể hữu hạn.

Ví dụ, các số chẵn không âm \(0,2,4,6,\ldots\) phân biệt, vì \(2m=2n\) kéo theo \(m=n\).

### 3.1. Chứng minh cho mọi kích thước khác với thử nhiều kích thước

Nếu với mọi số tự nhiên \(n\), ta chứng minh được tập có ít nhất \(n\) phần tử phân biệt, tập không thể có một lực lượng hữu hạn cố định.

Nhưng chỉ tìm được rất nhiều phần tử, dù rất nhiều đến đâu, chưa đủ. Một tập hữu hạn lớn hơn số đã tìm vẫn có thể chứa chúng.

## 4. Một họ không bị chặn gồm toàn các tập hữu hạn

Với mỗi \(n\in\mathbb N\), đặt:

\[
A_n=\{0,1,\ldots,n\}.
\]

Mỗi \(A_n\) hữu hạn:

\[
|A_n|=n+1.
\]

Kích thước của họ không có cận trên hữu hạn, nhưng không có chỉ số tự nhiên cụ thể nào làm \(A_n\) vô hạn.

Trong khi đó:

\[
\bigcup_{n\in\mathbb N}A_n=\mathbb N
\]

là tập vô hạn.

Đây là sự khác biệt giữa:

- Một giai đoạn \(n\) cụ thể.
- Toàn bộ các giai đoạn khi cho phép \(n\) chạy qua mọi số tự nhiên.

Không có một giai đoạn cuối cùng tên là “\(n=\infty\)” trong dãy chỉ số tự nhiên này. Hợp trên tất cả các giai đoạn là một đối tượng được định nghĩa riêng.

## 5. Có cận số học không có nghĩa có hữu hạn phần tử

Tập số nguyên:

\[
\{k\in\mathbb Z\mid0\le k\le N\}
\]

có \(N+1\) phần tử khi \(N\in\mathbb N\).

Nhưng tập số thực:

\[
[0,1]=\{x\in\mathbb R\mid0\le x\le1\}
\]

vô hạn. Nó chứa các số phân biệt:

\[
1,\frac12,\frac13,\frac14,\ldots.
\]

Các giá trị đều nằm trong một khoảng bị chặn. Tính bị chặn nói về vị trí hoặc độ lớn giá trị, không nói có bao nhiêu giá trị.

### 5.1. Tập vô hạn vẫn có thể có phần tử lớn nhất

Tập:

\[
S=\left\{\frac1n\mid n\in\mathbb Z_{>0}\right\}
\]

vô hạn và có phần tử lớn nhất là \(1\).

Vì vậy, “không có phần tử lớn nhất” không phải định nghĩa chung của vô hạn. Với một tập số không rỗng, thiếu phần tử lớn nhất có thể là một cách chứng minh nó không hữu hạn; nhưng nhiều tập vô hạn vẫn có phần tử lớn nhất.

Tập rỗng cũng không có phần tử lớn nhất mà vẫn hữu hạn. Khi sử dụng tiêu chuẩn về cực trị, phải giữ các giả thiết liên quan.

## 6. Mô tả ngắn không quyết định lực lượng

Hai mô tả:

\[
F=\{0,1,\ldots,10^{100}\},
\]

\[
E=\{2n\mid n\in\mathbb N\}
\]

đều ngắn. Nhưng:

\[
|F|=10^{100}+1
\]

hữu hạn, còn \(E\) vô hạn.

Một quy tắc có thể mô tả vô hạn phần tử mà không liệt kê chúng. Ký hiệu \(\mathbb N\) chỉ cần rất ít ký tự nhưng gọi tên cả một tập vô hạn.

Ngược lại, một dữ liệu cần biểu diễn rất dài vẫn có thể hữu hạn. Độ dài mô tả và lực lượng tập được mô tả là hai đại lượng khác nhau.

## 7. Các phép xây dựng hữu hạn giữ tính hữu hạn

Nếu \(A,B\) hữu hạn, thì:

\[
|A\cup B|\le|A|+|B|,
\]

\[
|A\times B|=|A||B|,
\]

\[
|\mathcal P(A)|=2^{|A|}.
\]

Tất cả kết quả đều là số tự nhiên hữu hạn. Một không gian gồm mọi tập con của một tập hữu hạn vẫn hữu hạn, dù có thể lớn hơn rất nhiều so với tập ban đầu.

Tương tự, hợp của một số hữu hạn tập hữu hạn là hữu hạn. Nhưng hợp của **vô hạn** tập hữu hạn có thể vô hạn, như họ \(A_n\) ở mục 4.

Số lượng bước xây dựng hoặc số lượng thừa số là một phần của điều kiện. Không được bỏ từ “hữu hạn” trong các quy tắc ấy rồi giữ nguyên kết luận.

## 8. Trực giác tập con thay đổi ở vô hạn

Với tập hữu hạn, một tập con thực sự có ít phần tử hơn:

\[
A\subsetneq B\Longrightarrow|A|<|B|.
\]

Nhưng xét:

\[
E=\{0,2,4,6,\ldots\}\subsetneq\mathbb N.
\]

Hàm:

\[
f:\mathbb N\to E,
\qquad f(n)=2n
\]

là song ánh:

- Đơn ánh vì \(2m=2n\Rightarrow m=n\).
- Toàn ánh vì mỗi phần tử của \(E\) có dạng \(2n\).

Vậy:

\[
|E|=|\mathbb N|.
\]

Điều này không nói \(E=\mathbb N\). Hai tập có phần tử khác nhau, nhưng có một tương ứng một–một.

Sự khác biệt này không xuất hiện chỉ vì một tập hữu hạn quá lớn. Với mọi lực lượng hữu hạn, dù lớn đến đâu, tập con thực sự vẫn có lực lượng nhỏ hơn.

## 9. Không phải mọi vô hạn có cùng lực lượng

Tập vô hạn đếm được có song ánh với \(\mathbb N\), lực lượng ký hiệu \(\aleph_0\). Ví dụ, tập số nguyên có thể liệt kê:

\[
0,1,-1,2,-2,\ldots,
\]

nên có cùng lực lượng với \(\mathbb N\).

Nhưng định lý Cantor cho:

\[
|\mathbb N|<|\mathcal P(\mathbb N)|.
\]

Ý tưởng chứng minh: với bất kỳ danh sách các tập con \(S_0,S_1,\ldots\), tạo:

\[
D=\{n\in\mathbb N\mid n\notin S_n\}.
\]

Tập \(D\) khác \(S_n\) tại phần tử \(n\), nên không có trong danh sách. Không danh sách đánh chỉ số tự nhiên nào bao phủ mọi tập con của \(\mathbb N\).

Vì vậy, “đều vô hạn” chưa xác định quan hệ lực lượng. Cần dùng đơn ánh, song ánh hoặc những lập luận phù hợp, thay vì coi vô hạn là một số lớn chung cho mọi tập.

## 10. Vô hạn không là một số tự nhiên ở cuối dãy

Ký hiệu \(\infty\) được dùng trong nhiều ngữ cảnh, chẳng hạn nói một đại lượng tăng không bị chặn. Nó không là một số tự nhiên lớn nhất.

Viết:

\[
n\to\infty
\]

không có nghĩa \(n\) cuối cùng nhận một giá trị tự nhiên tên là \(\infty\). Nó nói rằng ta xét những giá trị \(n\) vượt mọi ngưỡng hữu hạn đã cho.

Khi nói lực lượng đếm được, ta dùng \(\aleph_0\) và các quy tắc lực lượng tập hợp. Khi nói giới hạn hoặc số thực mở rộng, ký hiệu và quy tắc có ngữ cảnh riêng.

Không được tự áp dụng các phép rút gọn hữu hạn như:

\[
\infty-\infty=0
\quad\text{hoặc}\quad
\infty/\infty=1.
\]

Những biểu thức này không có ý nghĩa số học thông thường nếu chưa nêu rõ khuôn khổ và điều kiện. Trong bài, ta so sánh lực lượng bằng ánh xạ thay vì coi ký hiệu vô hạn là một giá trị số thực rất lớn.

## 11. Không gian dữ liệu có kích thước cố định vẫn hữu hạn

Một cấu trúc có đúng \(b\) bit có tối đa:

\[
2^b
\]

cấu hình bit. Với mọi \(b\) tự nhiên cố định, đó là số hữu hạn.

Ví dụ, tất cả chuỗi bit có độ dài \(64\) tạo tập có \(2^{64}\) phần tử. Số ấy lớn nhưng không vô hạn.

Nếu cho phép độ dài từ \(0\) đến một giới hạn \(L\), số chuỗi bit là:

\[
\sum_{n=0}^{L}2^n,
\]

vẫn hữu hạn vì có hữu hạn số hạng hữu hạn.

### 11.1. Độ dài hữu hạn nhưng không có một cận chung

Tập mọi chuỗi bit hữu hạn:

\[
\{0,1\}^*=\bigcup_{n\ge0}\{0,1\}^n
\]

vô hạn: có các chuỗi \(\varepsilon,0,00,000,\ldots\) với độ dài khác nhau.

Mỗi chuỗi riêng lẻ hữu hạn, nhưng tập tất cả những chuỗi như vậy không có lực lượng hữu hạn.

Một kiểu dữ liệu cho phép độ dài tùy ý trong mô hình toán học khác với một cấu trúc bị giới hạn độ dài bởi một hằng số cố định.

## 12. Quá trình vô hạn có thể chỉ dùng hữu hạn trạng thái

Xét mã giả:

```text
state = false
while true:
    state = not state
```

Biến `state` chỉ có hai giá trị. Không gian trạng thái của phần dữ liệu này hữu hạn, nhưng quá trình thực hiện có thể tiếp tục vô hạn bằng cách lặp lại các trạng thái.

Ngược lại, với một số tự nhiên cố định \(N\):

```text
for i from 0 to N - 1:
    perform_one_terminating_step(i)
```

có hữu hạn \(N\) lượt, dù \(N\) rất lớn, nếu phép đếm và mỗi bước được hiểu đúng trong mô hình đã nêu.

Do đó cần phân biệt:

- Số trạng thái có thể có.
- Số lần một trạng thái được thăm.
- Số bước của một lần chạy.

Tập trạng thái hữu hạn không tự bảo đảm chương trình kết thúc. Muốn chứng minh kết thúc thường cần một đại lượng giảm hoặc một lập luận tiến triển khác.

## 13. Mỗi đầu vào kết thúc không có nghĩa có một cận thời gian chung

Một chương trình đếm từ \(0\) đến \(n-1\) kết thúc với mỗi đầu vào tự nhiên \(n\). Tuy vậy, khi cho \(n\) lớn tùy ý, số bước cũng có thể lớn tùy ý.

Hai phát biểu có cấu trúc khác nhau:

\[
\forall x\in D\;\exists t\in\mathbb N,
\quad\text{chương trình kết thúc trên }x\text{ trong }t\text{ bước},
\]

và:

\[
\exists T\in\mathbb N\;\forall x\in D,
\quad\text{chương trình kết thúc trên }x\text{ trong }T\text{ bước}.
\]

Phát biểu thứ nhất cho phép \(t\) phụ thuộc đầu vào. Phát biểu thứ hai đòi một cận chung cho toàn miền.

Với vòng đếm có số lượt bằng \(n\), phát biểu thứ nhất đúng nhưng thứ hai sai trên miền \(\mathbb N\): với mọi cận cố định, có thể chọn một \(n\) lớn hơn cận ấy.

Miền đầu vào vô hạn vì vậy không buộc từng lần chạy vô hạn. Chứng minh kết thúc toàn bộ miền có thể dựa vào quy nạp hoặc biến thể phụ thuộc đầu vào.

## 14. Duyệt hữu hạn rất lớn khác duyệt một tập vô hạn

Với một tập hữu hạn đã xác định, một thuật toán vét cạn có thể, về nguyên tắc, duyệt toàn bộ các phần tử rồi dừng, nếu mỗi bước hữu hạn và việc liệt kê đúng.

Với \(\mathbb N\), quá trình:

```text
n = 0
while true:
    inspect(n)
    n = n + 1
```

không có một bước “đã duyệt hết mọi số tự nhiên”. Sau bất kỳ thời điểm hữu hạn nào, vẫn còn những số chưa được xét.

### 14.1. Tìm thấy nhân chứng và kết luận không có nhân chứng

Nếu đang tìm một \(n\) thỏa \(P(n)\), việc duyệt có thể kết thúc khi gặp một nhân chứng ở chỉ số hữu hạn, giả sử mỗi lần kiểm tra \(P(n)\) kết thúc.

Nếu không có nhân chứng, chỉ việc thử lần lượt mọi số không tạo ra một thời điểm hữu hạn xác nhận “đã thử hết”. Muốn kết luận không tồn tại, có thể cần một chứng minh toán học hoặc một phương pháp quyết định khác.

Điều này không nói mọi bài toán có miền vô hạn đều không giải được. Ví dụ, tính chẵn lẻ của một số nguyên cụ thể có thể được quyết định từ đầu vào, không cần duyệt mọi số nguyên.

## 15. Hữu hạn về lý thuyết và khả thi trong thực hành

Một tập cấu hình có \(2^n\) phần tử hữu hạn với mọi \(n\) cố định. Nhưng khi \(n\) tăng, số cấu hình tăng nhanh. Việc biết hữu hạn chưa đủ bảo đảm có thể liệt kê toàn bộ trong giới hạn tài nguyên của một nhiệm vụ.

Có ba câu hỏi riêng:

| Câu hỏi | Loại thông tin cần có |
|---|---|
| Tập có hữu hạn không? | Có cận hữu hạn hoặc phép đánh số hữu hạn |
| Thuật toán có kết thúc không? | Chứng minh giảm, tiến triển hoặc bao phủ hữu hạn |
| Thuật toán có phù hợp tài nguyên không? | Phân tích thời gian, bộ nhớ và quy mô đầu vào |

Một thuật toán kết thúc với thời gian rất lớn vẫn khác một thuật toán không kết thúc. Ngược lại, một chứng minh ngắn có thể xử lý một mệnh đề trên vô hạn đầu vào mà không thử từng đầu vào.

Tính hữu hạn và độ phức tạp cần được phân tích phối hợp, nhưng không thay thế nhau.

## 16. Những nhầm lẫn thường gặp

### 16.1. “Không thể liệt kê trong nhiệm vụ này” bị đổi thành “vô hạn”

Giới hạn tài nguyên không xác định lực lượng của tập. Một tập có \(10^{100}\) phần tử vẫn hữu hạn.

### 16.2. “Mỗi đối tượng hữu hạn” bị đổi thành “cả họ hữu hạn”

Mọi chuỗi trong \(\{0,1\}^*\) hữu hạn, nhưng có vô hạn chuỗi như vậy khi không có cận độ dài chung.

### 16.3. “Giá trị nằm trong khoảng bị chặn” bị đổi thành “có ít giá trị”

Khoảng số thực \([0,1]\) bị chặn mà vẫn vô hạn. Phải xét loại miền, không chỉ các cận số học.

### 16.4. Dùng số lượng trạng thái hữu hạn để suy kết thúc

Một quá trình có thể lặp lại trạng thái mãi. Cần thêm một cơ sở bảo đảm không có vòng chạy vô hạn.

### 16.5. Cho rằng mọi vô hạn có cùng độ lớn

Song ánh với \(\mathbb N\) xác định lực lượng đếm được; tập lũy thừa của \(\mathbb N\) có lực lượng lớn hơn theo Cantor.

### 16.6. Suy tính chất hữu hạn từ nhiều ví dụ đã kiểm tra

Tìm được một số lượng rất lớn phần tử chưa chứng minh tập vô hạn. Để chứng minh vô hạn, cần một lập luận cho mọi ngưỡng hữu hạn hoặc một ánh xạ tạo vô hạn phần tử phân biệt.

## 17. Cách xác định một đối tượng là hữu hạn hay vô hạn

Nếu muốn chứng minh hữu hạn:

1. Xác định chính xác các phần tử và điều kiện thuộc tập.
2. Tìm một cận hữu hạn hoặc một mã hóa vào tập hữu hạn.
3. Có thể dùng tập con của tập hữu hạn, hợp hữu hạn, tích hữu hạn hoặc tập lũy thừa hữu hạn.
4. Kiểm tra các tham số như số bit, độ dài hoặc số thành phần thực sự đã được cố định chưa.

Nếu muốn chứng minh vô hạn:

1. Tạo một họ phần tử phân biệt đánh chỉ số bởi \(\mathbb N\); hoặc
2. Chứng minh không một số tự nhiên nào có thể là lực lượng của tập; hoặc
3. Với tập số không rỗng phù hợp, chứng minh giả sử hữu hạn dẫn đến một phần tử nằm ngoài danh sách đã cho.

Không cần biết chính xác số phần tử để chứng minh hữu hạn. Chẳng hạn, tập cấu hình hợp lệ là tập con của \(\{0,1\}^{64}\) nên hữu hạn, dù chưa biết có bao nhiêu cấu hình vượt qua các ràng buộc.

## 18. Bài tập có lời giải

### Bài 1: Một số cực lớn

Số \(10^{10^{100}}\) có hữu hạn chữ số thập phân không?

**Lời giải:** có. Nó có \(10^{100}+1\) chữ số: một chữ số \(1\) và \(10^{100}\) chữ số \(0\). Độ dài rất lớn nhưng vẫn hữu hạn.

### Bài 2: Mỗi tập hữu hạn, hợp có thể vô hạn

Với \(A_n=\{0,1,\ldots,n\}\), mỗi \(A_n\) hữu hạn. Hợp trên mọi \(n\in\mathbb N\) là gì?

**Lời giải:** là \(\mathbb N\), vì mỗi số tự nhiên nằm trong một tiền tố đủ dài. Hợp này vô hạn dù từng thành phần hữu hạn.

### Bài 3: Bị chặn nhưng vô hạn

Tìm một tập vô hạn có mọi phần tử nằm trong \([0,1]\).

**Lời giải:** \(S=\{1/n\mid n\ge1\}\). Các giá trị phân biệt, đều nằm trong \((0,1]\), và tập có phần tử lớn nhất \(1\).

### Bài 4: Tập con thực sự

Vì sao các số chẵn không âm là tập con thực sự của \(\mathbb N\) nhưng có cùng lực lượng với \(\mathbb N\)?

**Lời giải:** chúng bỏ các số lẻ nên là tập con thực sự. Hàm \(n\mapsto2n\) là song ánh từ \(\mathbb N\) đến tập số chẵn không âm, chứng minh cùng lực lượng.

### Bài 5: Bộ nhớ cố định

Tập mọi chuỗi bit độ dài đúng \(b\) có vô hạn không nếu \(b\) rất lớn nhưng cố định?

**Lời giải:** không. Nó có đúng \(2^b\) phần tử, một số hữu hạn với mọi \(b\in\mathbb N\).

### Bài 6: Hữu hạn trạng thái, vô hạn bước

Một chương trình chỉ đổi một biến Boolean giữa Đúng và Sai có thể chạy vô hạn không?

**Lời giải:** có, nếu vòng lặp tiếp tục mãi. Chỉ có hai trạng thái dữ liệu không ngăn việc lặp lại chúng vô hạn lần.

### Bài 7: Mỗi lần chạy kết thúc

Một chương trình thực hiện đúng \(n\) lượt với đầu vào \(n\in\mathbb N\). Có cận số lượt hữu hạn chung cho mọi đầu vào không?

**Lời giải:** không. Mỗi lần chạy riêng có hữu hạn lượt, nhưng với mọi cận \(T\), đầu vào \(n>T\) cần nhiều hơn \(T\) lượt. Đây là khác biệt giữa \(\forall n\exists t\) và \(\exists T\forall n\).

### Bài 8: Đã thử rất nhiều ứng viên

Đã thử một triệu số tự nhiên và chưa tìm được số thỏa \(P\). Có đủ kết luận không tồn tại số tự nhiên thỏa \(P\) không?

**Lời giải:** không, nếu chỉ dựa vào việc thử đó. Còn các số chưa xét. Cần một chứng minh tổng quát, một cận tìm kiếm được chứng minh đầy đủ hoặc một phương pháp quyết định thích hợp.

## 19. Điều cần giữ khi dùng khái niệm vô hạn

Hữu hạn nghĩa là có một số tự nhiên làm số phần tử, dù số đó lớn đến đâu. Vô hạn nghĩa là không có số đếm hữu hạn như vậy. Một họ có kích thước không bị chặn có thể gồm toàn các đối tượng hữu hạn, và một tập bị chặn về giá trị vẫn có thể vô hạn.

Trong khoa học máy tính, hãy tách số trạng thái, độ dài dữ liệu, số bước thực thi và lực lượng miền đầu vào. Sự phân biệt này giúp lập luận đúng về kết thúc và khả năng duyệt, đồng thời tránh coi “quá lớn để xử lý” là đồng nghĩa với “vô hạn”.