# Mô hình hóa quá trình rời rạc bằng phương trình sai phân

## 1. Từ diễn biến qua từng bước đến phương trình

Một hệ thống thường được quan sát tại các thời điểm tách biệt: sau mỗi vòng xử lý, cuối mỗi phút, cuối mỗi ngày hoặc sau mỗi đợt cập nhật. Nếu trạng thái hiện tại cùng các tác động trong bước đủ để xác định trạng thái tiếp theo, ta có thể mô tả quá trình bằng phương trình sai phân.

Ví dụ, một bể chứa được kiểm tra sau mỗi chu kỳ vận hành. Trong mỗi chu kỳ, bể mất \(20\%\) lượng nước đang có rồi nhận thêm \(20\) lít. Gọi \(x_n\) là lượng nước sau chu kỳ thứ \(n\), với \(x_0\) là lượng ban đầu. Khi đó:

\[
x_{n+1}=0.8x_n+20\quad(n\ge0).
\]

Phương trình cho phép trả lời nhiều câu hỏi: sau vài chu kỳ có bao nhiêu nước, lượng nước có tiến đến một mức ổn định không, và điều gì thay đổi nếu thay lượng bổ sung?

Trong khoa học máy tính, cùng cách lập mô hình được dùng cho lượng công việc tồn đọng, số đối tượng trong hệ thống, sự phân phối tác vụ hoặc trạng thái của một quy trình cập nhật. Mục tiêu không chỉ là tìm công thức, mà còn chuyển đúng các giả thiết của quá trình thành ký hiệu toán học.

## 2. Trạng thái, thời gian và sai phân

### 2.1. Đánh chỉ số thời gian

Ký hiệu \(n=0,1,2,\ldots\) đánh số các bước. Nếu mỗi bước có độ dài thời gian \(h>0\), thời điểm tương ứng là:

\[
t_n=nh.
\]

Cần phân biệt **số thứ tự bước** \(n\) với **thời gian thực** \(t_n\). “Tăng thêm \(5\) đơn vị mỗi bước” chỉ tương đương “tăng thêm \(5\) đơn vị mỗi giờ” khi một bước đúng bằng một giờ.

### 2.2. Trạng thái phải chứa đủ thông tin

Trạng thái \(x_n\) là thông tin của hệ thống tại thời điểm đã chọn. Nó có thể là một số, một bộ nhiều số hoặc một cấu trúc phức tạp hơn.

Ví dụ:

- Một hàng đợi đơn giản có thể được mô tả bằng số tác vụ đang chờ.
- Một hệ thống hai nơi lưu trữ cần hai số lượng tương ứng.
- Một quy tắc có độ trễ có thể cần cả trạng thái hiện tại và trạng thái bước trước.

Nếu hai hệ thống có cùng \(x_n\) nhưng vì thiếu thông tin mà có thể phát triển khác nhau dưới cùng tác động, trạng thái đã chọn chưa đủ để có một quy tắc cập nhật xác định.

### 2.3. Sai phân bậc nhất

**Sai phân tiến bậc nhất** được định nghĩa bởi:

\[
\boxed{\Delta x_n=x_{n+1}-x_n.}
\]

Nó biểu diễn lượng thay đổi trong một bước. Ví dụ:

\[
\Delta x_n=5
\quad\Longleftrightarrow\quad
x_{n+1}=x_n+5.
\]

Nếu bước thời gian là \(h\), tỉ số:

\[
\frac{\Delta x_n}{h}
=\frac{x_{n+1}-x_n}{h}
\]

là tốc độ thay đổi trung bình trên khoảng từ \(t_n\) đến \(t_{n+1}\). Sai phân có cùng đơn vị với trạng thái; tốc độ thay đổi còn chia thêm đơn vị thời gian.

### 2.4. Phương trình sai phân và quan hệ truy hồi

Một phương trình sai phân liên hệ các giá trị ở những bước khác nhau, thường thông qua độ chênh lệch hoặc quy tắc cập nhật. Chẳng hạn:

\[
\Delta x_n=-0.2x_n+20
\]

tương đương với:

\[
x_{n+1}=0.8x_n+20.
\]

Đây cũng là một quan hệ truy hồi. Hai cách gọi nhấn mạnh hai góc nhìn: quan hệ truy hồi nhấn mạnh cách xác định số hạng từ các số hạng khác, còn phương trình sai phân thường được dùng để mô tả sự tiến triển của một hệ thống qua thời gian rời rạc.

## 3. Nguyên tắc cân bằng: lượng mới bằng lượng cũ cộng vào trừ ra

Một khuôn mẫu cơ bản là:

\[
\boxed{
x_{n+1}=x_n+\text{lượng vào trong bước }n
-\text{lượng ra trong bước }n.
}
\]

Để dùng đúng khuôn mẫu này, phải nói rõ:

1. Trạng thái được đo trước hay sau các sự kiện trong bước.
2. Lượng vào và lượng ra là số thực tế hay chỉ là nhu cầu, công suất dự kiến.
3. Các tác động được tính từ trạng thái đầu bước hay trạng thái đã được cập nhật.
4. Có ràng buộc như không âm hoặc dung lượng tối đa hay không.

Ví dụ, nếu mỗi bước thêm \(u_n\) đối tượng và loại bỏ **thực tế** \(d_n\) đối tượng, thì:

\[
x_{n+1}=x_n+u_n-d_n.
\]

Để số lượng không âm, phải có \(0\le d_n\le x_n+u_n\) nếu đối tượng mới được thêm trước khi loại bỏ. Nếu \(d_n\) chỉ là nhu cầu có thể vượt số đối tượng sẵn có, phương trình cần điều chỉnh để biểu diễn lượng được loại bỏ thực sự.

Không nên tạo một phương trình tuyến tính cho ra trạng thái âm rồi mặc định kết quả đó vẫn là số lượng hợp lệ của hệ thống.

## 4. Mô hình tuyến tính bậc nhất và nghiệm của nó

### 4.1. Dạng affine với hệ số hằng

Một mô hình thường gặp là:

\[
\boxed{x_{n+1}=rx_n+b,\qquad x_0\text{ đã cho}.}
\]

Ở đây, \(r\) là hệ số giữ lại hoặc khuếch đại trong một bước, còn \(b\) là lượng bổ sung cố định sau tác động đó.

- \(0<r<1\): chỉ giữ lại một phần trạng thái trước.
- \(r=1\): giữ nguyên trạng thái rồi cộng \(b\).
- \(r>1\): phần phụ thuộc trạng thái được khuếch đại.
- \(r<0\): có thể mô hình hóa phản hồi đổi dấu trong các đại lượng cho phép âm, nhưng thường không phù hợp trực tiếp với số lượng đối tượng hoặc thể tích.

Tính chất toán học và ý nghĩa vật lý cần được xét riêng. Một công thức có nghiệm thực không có nghĩa mọi lựa chọn tham số đều phù hợp với đại lượng đang mô tả.

### 4.2. Công thức nghiệm

Với \(r\ne1\), mở rộng truy hồi cho:

\[
x_n=r^nx_0+b(1+r+\cdots+r^{n-1}).
\]

Sử dụng tổng hình học:

\[
\boxed{x_n=r^nx_0+b\frac{1-r^n}{1-r}.}
\]

Nếu \(r=1\), ta có:

\[
\boxed{x_n=x_0+nb.}
\]

Tại \(n=0\), tổng bổ sung được hiểu là tổng rỗng bằng \(0\). Công thức đầu cũng áp dụng với \(r=0\) khi \(n\ge1\); trường hợp ban đầu được giữ riêng theo \(x_0\).

### 4.3. Ví dụ bể chứa

Với \(x_{n+1}=0.8x_n+20\), \(x_0=40\):

\[
x_n=0.8^n\cdot40+20\frac{1-0.8^n}{1-0.8}
=100-60\cdot0.8^n.
\]

Các bước đầu:

| \(n\) | Lượng nước \(x_n\), đơn vị lít |
|---:|---:|
| 0 | 40 |
| 1 | 52 |
| 2 | 61,6 |
| 3 | 69,28 |

Do \(0.8^n\to0\), lượng nước tiến tới \(100\) lít. Thời gian là rời rạc nhưng trạng thái ở đây có thể là số thực; “rời rạc” không bắt buộc mọi biến trạng thái phải nhận giá trị nguyên.

## 5. Điểm cân bằng và tính ổn định

### 5.1. Điểm cân bằng

Một giá trị \(x^*\) là **điểm cân bằng** của quy tắc \(x_{n+1}=F(x_n)\) nếu:

\[
\boxed{x^*=F(x^*).}
\]

Nếu khởi đầu đúng tại \(x^*\), hệ thống sẽ giữ nguyên trạng thái đó ở mọi bước.

Với \(F(x)=rx+b\) và \(r\ne1\):

\[
x^*=rx^*+b
\quad\Longrightarrow\quad
\boxed{x^*=\frac{b}{1-r}.}
\]

Trong ví dụ bể chứa, \(x^*=100\): mất \(20\%\) của \(100\) lít, tức \(20\) lít, rồi thêm lại đúng \(20\) lít.

Một nghiệm cân bằng ngoài miền trạng thái hợp lệ không phải trạng thái vận hành chấp nhận được. Ví dụ, nếu trạng thái phải không âm, một điểm cân bằng âm chỉ là nghiệm đại số của phương trình.

### 5.2. Phân tích sai lệch khỏi cân bằng

Đặt:

\[
e_n=x_n-x^*.
\]

Vì \(x^*=rx^*+b\), ta có:

\[
e_{n+1}=r(x_n-x^*)=re_n,
\]

nên:

\[
\boxed{e_n=r^ne_0.}
\]

Từ đó:

| Điều kiện | Diễn biến của sai lệch khi \(e_0\ne0\) |
|---|---|
| \(|r|<1\) | Độ lớn sai lệch tiến về \(0\) |
| \(0<r<1\) | Tiến về cân bằng từ cùng một phía |
| \(-1<r<0\) | Đổi phía qua từng bước, biên độ giảm |
| \(r=-1\) | Dao động hai phía với biên độ giữ nguyên |
| \(|r|>1\) | Độ lớn sai lệch tăng không bị chặn |

Với \(r=0\), hệ thống đến \(x^*=b\) ngay sau một bước. Khi \(|r|<1\), cân bằng của mô hình affine là cân bằng hút: mọi trạng thái ban đầu thực đều tiến về nó. Khi dùng trong một ứng dụng có miền trạng thái hạn chế, còn phải kiểm tra các bước trung gian vẫn nằm trong miền đó.

### 5.3. Trường hợp r bằng 1

Nếu \(r=1\), phương trình cân bằng trở thành \(x^*=x^*+b\).

- Nếu \(b\ne0\), không có điểm cân bằng; trạng thái tăng hoặc giảm tuyến tính theo số bước.
- Nếu \(b=0\), mọi trạng thái đều là điểm cân bằng; một sai lệch ban đầu sẽ giữ nguyên, không tự giảm về \(0\).

Do đó, “có điểm cân bằng” khác với “các trạng thái lân cận sẽ tiến về điểm cân bằng đó”.

## 6. Ràng buộc không âm và thứ tự sự kiện: mô hình hàng đợi

### 6.1. Chọn rõ thời điểm đo

Gọi:

- \(q_n\): số tác vụ còn lại ở đầu bước \(n\).
- \(a_n\): số tác vụ đến trong bước \(n\).
- \(s_n\): công suất phục vụ tối đa trong bước \(n\).

Giả sử tác vụ mới đến **trước** khi phục vụ và đều được phép phục vụ ngay trong bước. Số tác vụ thực sự xử lý là:

\[
d_n=\min(s_n,q_n+a_n).
\]

Phương trình cân bằng cho:

\[
q_{n+1}=q_n+a_n-d_n,
\]

hay tương đương:

\[
\boxed{q_{n+1}=\max(0,q_n+a_n-s_n).}
\]

Phép \(\max\) bảo đảm hàng đợi không âm. Đây là phương trình sai phân phi tuyến theo nghĩa toàn cục, dù trong mỗi miền mà dấu của biểu thức bên trong đã biết, quy tắc có dạng đơn giản.

### 6.2. Ví dụ

Với \(q_0=3\), mỗi bước có \(a_n=4\), \(s_n=5\):

\[
q_1=2,\quad q_2=1,\quad q_3=0,\quad q_4=0,\ldots
\]

Công suất lớn hơn số đến nên phần tồn đọng ban đầu được giảm dần. Khi hàng đợi đã rỗng, có \(4\) tác vụ được xử lý mỗi bước và \(1\) đơn vị công suất không dùng đến; không có chuyện xử lý \(5\) tác vụ rồi tạo ra hàng đợi âm.

Mã giả thể hiện trực tiếp quy tắc:

```text
q = số tác vụ ban đầu
cho mỗi bước n:
    available = q + arrivals[n]
    completed = min(capacity[n], available)
    q = available - completed
```

### 6.3. Đổi thứ tự sự kiện thì đổi phương trình

Nếu hệ thống phục vụ các tác vụ cũ trước, rồi tác vụ mới chỉ đến sau khi phục vụ kết thúc, quy tắc sẽ là:

\[
\boxed{q_{n+1}=\max(0,q_n-s_n)+a_n.}
\]

Với cùng \(q_0=3\), \(a_0=4\), \(s_0=5\), công thức này cho \(q_1=4\), thay vì \(2\). Cả hai công thức đều có thể mô tả những hệ thống hợp lệ, nhưng chúng dựa trên lịch sự kiện khác nhau.

Thứ tự sự kiện là một giả thiết của mô hình, không phải chi tiết có thể bổ sung tùy ý sau khi đã giải phương trình.

### 6.4. Nhiều điểm cân bằng có thể xuất hiện

Với mô hình đến trước phục vụ và \(a_n=a\), \(s_n=s\) cố định:

- Nếu \(a<s\), hàng đợi cuối cùng về \(0\) từ mọi trạng thái ban đầu hữu hạn không âm.
- Nếu \(a=s\), ta có \(q_{n+1}=q_n\); mọi giá trị không âm là điểm cân bằng.
- Nếu \(a>s\), hàng đợi tăng thêm \(a-s\) mỗi bước, không có điểm cân bằng hữu hạn.

Những kết luận này áp dụng cho mô hình xác định với lượng đến và công suất cố định. Nếu chúng thay đổi hoặc là biến ngẫu nhiên, cần phát biểu và phân tích mô hình tương ứng thay vì áp dụng nguyên xi kết luận trên.

## 7. Khi một trạng thái không đủ: độ trễ và nhiều biến

### 7.1. Phản hồi có độ trễ

Giả sử lượng điều chỉnh ở bước tiếp theo dựa trên sai lệch được quan sát từ bước trước nữa:

\[
x_{n+1}=x_n+\alpha(K-x_{n-1}).
\]

Ở đây, \(K\) là mức mục tiêu, \(\alpha\) là hệ số phản hồi. Muốn tính tiếp, phải biết cả \(x_0\) và \(x_1\). Chỉ biết một giá trị đầu là chưa đủ.

Đặt \(e_n=x_n-K\), ta được:

\[
e_{n+1}=e_n-\alpha e_{n-1}.
\]

Đây là truy hồi bậc hai. Nó không có cùng quy luật sai lệch \(e_{n+1}=re_n\) như mô hình bậc nhất. Vì vậy, không thể phân tích ổn định chỉ bằng cách nhìn hệ số trước \(x_n\) rồi bỏ qua hạng có độ trễ.

Một cách đưa về mô hình trạng thái bậc nhất là dùng cặp \((x_n,x_{n-1})\) làm trạng thái. Mỗi bước cập nhật cả giá trị mới và giá trị được lưu để dùng ở bước sau.

### 7.2. Hai nhóm trao đổi đối tượng

Gọi \(A_n,B_n\) là số lượng trong hai nhóm. Mỗi bước, tỉ lệ \(p\) của nhóm A chuyển sang B, và tỉ lệ \(q\) của nhóm B chuyển sang A. Các lượng chuyển đều được tính từ trạng thái **đầu bước**. Với \(0\le p,q\le1\):

\[
A_{n+1}=(1-p)A_n+qB_n,
\]

\[
B_{n+1}=pA_n+(1-q)B_n.
\]

Cộng hai phương trình:

\[
A_{n+1}+B_{n+1}=A_n+B_n.
\]

Tổng số lượng được bảo toàn. Đây là một tính chất có thể kiểm tra ngay để phát hiện sai sót khi lập mô hình.

Nếu số lượng là số nguyên và tỉ lệ tạo ra số lẻ, phải nêu rõ đang mô hình hóa lượng liên tục, giá trị trung bình hay một quy tắc làm tròn cụ thể. Phép làm tròn có thể làm thay đổi tính bảo toàn nếu áp dụng không nhất quán.

### 7.3. Cân bằng trong mô hình trao đổi

Nếu tổng bằng \(M\) và \(p+q>0\), một trạng thái cân bằng phải thỏa:

\[
pA^*=qB^*,\qquad A^*+B^*=M.
\]

Suy ra:

\[
A^*=\frac{qM}{p+q},\qquad
B^*=\frac{pM}{p+q}.
\]

Đây là điều kiện cân bằng luồng đi và luồng về. Nó chưa tự chứng minh mọi trạng thái đều hội tụ về cân bằng: chẳng hạn, nếu \(p=q=1\), hai nhóm đổi toàn bộ số lượng cho nhau mỗi bước và có thể luân phiên mãi.

## 8. Ước lượng tham số từ dữ liệu

Giả sử ta đề xuất mô hình:

\[
x_{n+1}=rx_n+b,
\]

và có ba quan sát liên tiếp \(x_0,x_1,x_2\). Ta có:

\[
x_1=rx_0+b,
\qquad x_2=rx_1+b.
\]

Lấy hiệu:

\[
x_2-x_1=r(x_1-x_0).
\]

Nếu \(x_1\ne x_0\), suy ra:

\[
\boxed{r=\frac{x_2-x_1}{x_1-x_0},\qquad b=x_1-rx_0.}
\]

Với \(x_0=40\), \(x_1=52\), \(x_2=61.6\), ta tìm được \(r=0.8\), \(b=20\), đúng với mô hình bể chứa.

Nếu mọi quan sát đều bằng cùng một hằng số \(c\), ta chỉ biết \(c=rc+b\), tức \(b=(1-r)c\). Có nhiều cặp \((r,b)\) phù hợp; không thể xác định cả hai chỉ từ dữ liệu cân bằng đó.

Trong dữ liệu thực có sai số đo, các tham số suy ra từ ba điểm có thể thiếu ổn định, nhất là khi \(x_1-x_0\) rất nhỏ. Khớp được một vài quan sát cũng chưa chứng minh quy luật đúng cho mọi bước tiếp theo. Cần đối chiếu với cơ chế của hệ thống và kiểm tra dự báo trên những bước chưa dùng để xác định tham số.

## 9. Quá trình vốn rời rạc và phép rời rạc hóa

### 9.1. Hai nguồn gốc khác nhau của phương trình

Một phương trình sai phân có thể là mô hình trực tiếp của một quá trình vốn cập nhật theo đợt. Ví dụ, một hệ thống chỉ nhận tác vụ và xử lý theo từng vòng có thể được mô tả ngay bằng số tác vụ ở cuối mỗi vòng.

Nó cũng có thể là xấp xỉ của một quá trình biến thiên liên tục. Khi đó, kích thước bước thời gian ảnh hưởng đến sai số và thậm chí tính ổn định của mô hình số.

### 9.2. Ví dụ rời rạc hóa một tốc độ thay đổi

Giả sử mô hình liên tục có dạng:

\[
\frac{dx}{dt}=-kx+u,
\qquad k>0,
\]

trong đó \(k\) có đơn vị nghịch đảo thời gian và \(u\) có đơn vị lượng trạng thái trên thời gian. Dùng tốc độ tại đầu bước để xấp xỉ biến đổi trong khoảng dài \(h\) cho:

\[
x_{n+1}=x_n+h(-kx_n+u)
=(1-kh)x_n+uh.
\]

Đây là một mô hình sai phân với \(r=1-kh\), \(b=uh\). Cả \(kh\) và hệ số giữ lại \(r\) đều không có đơn vị.

Điểm cân bằng vẫn là \(u/k\), nhưng sai lệch chỉ giảm khi:

\[
|1-kh|<1
\quad\Longleftrightarrow\quad
0<kh<2.
\]

Nếu cần bảo đảm trạng thái không âm với mọi \(x_n\ge0\) và \(u\ge0\), điều kiện đủ tự nhiên mạnh hơn là \(0\le kh\le1\), vì khi đó hệ số \(1-kh\) không âm. Một bước thời gian quá lớn có thể tạo ra dao động hoặc giá trị âm không phù hợp với ý nghĩa ban đầu.

Giải chính xác phương trình sai phân này là giải chính xác **mô hình rời rạc đã chọn**. Nó không làm mất sai số do việc thay mô hình liên tục bằng quy tắc xấp xỉ theo bước.

## 10. Quy trình xây dựng và kiểm tra mô hình

1. **Xác định câu hỏi.** Cần dự báo giá trị, tìm cân bằng, kiểm tra khả năng quá tải hay so sánh các chính sách cập nhật?
2. **Chọn bước thời gian và thời điểm đo.** Mọi biến phải cùng dựa trên một quy ước trước hoặc sau sự kiện rõ ràng.
3. **Chọn trạng thái đủ thông tin.** Thêm biến hoặc giá trị trễ nếu một số hiện tại chưa đủ để xác định bước tiếp theo.
4. **Viết phương trình cân bằng.** Tách trạng thái cũ, các lượng vào, lượng ra và cách chúng phụ thuộc trạng thái.
5. **Kiểm tra đơn vị và miền giá trị.** Không cộng số lượng với tốc độ; không để phép tính tạo giá trị bất khả thi mà không có diễn giải.
6. **Ghi điều kiện đầu và tham số.** Nêu rõ dữ liệu nào cố định, dữ liệu nào thay đổi theo bước.
7. **Phân tích hoặc tính thử các bước đầu.** Kiểm tra công thức, điểm cân bằng, tính bảo toàn và điều kiện dừng nếu có.
8. **Đối chiếu với quá trình.** Mô hình có phản ánh thứ tự sự kiện, giới hạn tài nguyên và các quan sát chưa dùng để khớp tham số không?

Một mô hình có thể đơn giản có chủ đích, nhưng các giả thiết làm nó đơn giản phải được nói rõ. Khi điều kiện hệ thống thay đổi, cần xem lại phạm vi sử dụng của mô hình thay vì chỉ tiếp tục áp dụng công thức.

## 11. Bài tập tự kiểm tra có lời giải

### Bài 1: Lập phương trình từ mô tả

Một hệ thống giữ lại \(90\%\) số đơn vị hiện có rồi thêm \(5\) đơn vị sau mỗi bước. Gọi \(x_n\) là số lượng cuối bước \(n\). Viết phương trình và tìm điểm cân bằng.

**Lời giải:** \(x_{n+1}=0.9x_n+5\). Cân bằng thỏa \(x^*=0.9x^*+5\), nên \(x^*=50\). Vì \(|0.9|<1\), sai lệch khỏi cân bằng giảm về \(0\).

### Bài 2: Xét một phản hồi đổi dấu

Với \(x_{n+1}=-0.5x_n+6\), tìm cân bằng và mô tả sai lệch.

**Lời giải:** \(x^*=6/(1+0.5)=4\). Sai lệch là \(e_n=(-0.5)^ne_0\), đổi dấu mỗi bước và giảm về \(0\). Nếu biến đại diện cho lượng không âm, còn phải kiểm tra các trạng thái có phù hợp với miền vật lý hay không.

### Bài 3: Chặn không âm

Hàng đợi đầu bước có \(2\) tác vụ, nhận thêm \(1\) tác vụ trước khi phục vụ, công suất là \(5\). Trạng thái cuối bước là gì?

**Lời giải:** Có \(3\) tác vụ sẵn có, xử lý thực tế \(\min(5,3)=3\), nên hàng đợi còn \(0\). Công thức tuyến tính \(2+1-5=-2\) sai với ý nghĩa số tác vụ.

### Bài 4: Thứ tự sự kiện

Với dữ liệu bài 3, nếu tác vụ mới chỉ đến sau khi phục vụ kết thúc thì trạng thái cuối bước là gì?

**Lời giải:** Xử lý hết \(2\) tác vụ cũ rồi nhận \(1\) tác vụ mới, nên trạng thái là \(1\). Công thức là \(\max(0,2-5)+1=1\).

### Bài 5: Kiểm tra bảo toàn

Trong mô hình trao đổi hai nhóm, nếu \(A_0=80\), \(B_0=20\), \(p=0.1\), \(q=0.2\), tính bước đầu và tổng số lượng.

**Lời giải:** \(A_1=0.9\cdot80+0.2\cdot20=76\), \(B_1=0.1\cdot80+0.8\cdot20=24\). Tổng vẫn bằng \(100\).

### Bài 6: Phân biệt bước và thời gian

Nếu mô hình có \(\Delta x_n=12\), một bước dài \(3\) giờ, tốc độ thay đổi trung bình trong bước là bao nhiêu?

**Lời giải:** Tốc độ bằng \(12/3=4\) đơn vị mỗi giờ. Con số \(12\) là lượng tăng mỗi bước, không phải tốc độ mỗi giờ.

### Bài 7: Kiểm tra kích thước bước của mô hình số

Với \(x_{n+1}=(1-kh)x_n+uh\), cho \(k=1\) trên mỗi đơn vị thời gian và \(h=3\) đơn vị thời gian. Sai lệch khỏi cân bằng có giảm không?

**Lời giải:** Hệ số sai lệch là \(1-kh=-2\), có trị tuyệt đối lớn hơn \(1\). Trừ khi bắt đầu đúng tại cân bằng, độ lớn sai lệch tăng gấp đôi mỗi bước và đổi dấu. Bước thời gian này không tạo mô hình số ổn định cho quá trình suy giảm đang xét.

## 12. Các điểm cần nắm chắc

Phương trình sai phân mô tả cách một trạng thái thay đổi qua các bước rời rạc. Một mô hình đúng cần thống nhất bước thời gian, thời điểm đo, thứ tự sự kiện, điều kiện đầu và miền trạng thái. Nguyên tắc cân bằng là điểm xuất phát hữu ích, còn các giới hạn như không âm hoặc công suất phải được đưa vào quy tắc cập nhật khi chúng ảnh hưởng đến diễn biến.

Sau khi có mô hình, có thể tìm nghiệm, điểm cân bằng và cách sai lệch phát triển. Những kết luận đó là kết luận về mô hình dưới các giả thiết đã nêu; việc đối chiếu với cơ chế và dữ liệu của quá trình giúp xác định chúng có trả lời đúng câu hỏi thực tế hay không.