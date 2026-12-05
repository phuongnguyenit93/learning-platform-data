# Phân biệt đúng bộ phận với đúng toàn phần

Một chương trình có thể luôn tạo ra kết quả đúng mỗi khi nó kết thúc, nhưng vẫn chạy mãi với một số đầu vào. Khi đánh giá tính đúng đắn, ta cần phân biệt hai câu hỏi: nếu chương trình kết thúc thì kết quả có thỏa đặc tả không, và chương trình có chắc chắn kết thúc với mọi đầu vào hợp lệ không?

Hai câu hỏi này tương ứng với **tính đúng bộ phận** (partial correctness) và **tính đúng toàn phần** (total correctness). Tính đúng bộ phận tập trung vào quan hệ giữa trạng thái đầu vào và trạng thái đầu ra của những lần thực thi kết thúc. Tính đúng toàn phần yêu cầu thêm rằng chương trình phải kết thúc. Vì vậy, tính đúng toàn phần bao gồm cả tính đúng bộ phận lẫn tính kết thúc.

Trong module COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS, sự phân biệt này kết nối logic, chứng minh, quy nạp và bất biến với việc xác minh thuật toán. Bất biến vòng lặp giúp chứng minh kết quả được bảo toàn qua mỗi lần lặp; một đại lượng giảm (variant) giúp chứng minh vòng lặp không thể chạy vô hạn.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phát biểu chính xác ý nghĩa của tính đúng bộ phận và tính đúng toàn phần.
- Giải thích vì sao một chương trình không kết thúc vẫn có thể đúng bộ phận theo nghĩa logic.
- Đọc và diễn giải bộ ba Hoare với tiền điều kiện và hậu điều kiện.
- Thiết lập bất biến vòng lặp để chứng minh tính đúng bộ phận.
- Chứng minh bất biến được khởi tạo, được bảo toàn và đủ mạnh để suy ra hậu điều kiện khi vòng lặp kết thúc.
- Dùng một đại lượng nguyên không âm giảm nghiêm ngặt để chứng minh tính kết thúc.
- Kết hợp chứng minh bất biến và chứng minh kết thúc để đạt tính đúng toàn phần.
- Nhận diện các giả định về miền đầu vào, số học và hành vi chương trình ảnh hưởng đến kết luận chứng minh.

## 1. Hai khía cạnh của tính đúng đắn

Giả sử một chương trình C nhận đầu vào thỏa điều kiện P và cần tạo ra kết quả thỏa điều kiện Q. P được gọi là **tiền điều kiện** (precondition), còn Q là **hậu điều kiện** (postcondition).

Ví dụ, với hàm tính căn bậc hai nguyên bằng thuật toán tìm kiếm, tiền điều kiện có thể yêu cầu đầu vào là số nguyên không âm; hậu điều kiện có thể mô tả kết quả là số nguyên lớn nhất r sao cho \(r^2\leq n\).

Khi xác minh chương trình, cần xét hai thuộc tính riêng:

- **Đúng bộ phận:** nếu chương trình bắt đầu trong trạng thái thỏa P và kết thúc, trạng thái cuối phải thỏa Q.
- **Kết thúc:** với mọi trạng thái đầu vào thỏa P, chương trình phải kết thúc sau hữu hạn bước.

Khi cả hai thuộc tính đều đúng, chương trình **đúng toàn phần** đối với P và Q.

### 1.1. Tính đúng bộ phận không đồng nghĩa với chỉ đúng trên một phần đầu vào

Tên gọi “đúng bộ phận” dễ gây hiểu nhầm. Nó không có nghĩa là chương trình chỉ phải đúng với một vài đầu vào được chọn. Trong một đặc tả đã cho, tính đúng bộ phận vẫn áp dụng cho mọi trạng thái ban đầu thỏa tiền điều kiện P. Điểm khác biệt là nó chỉ ràng buộc kết quả của những lần thực thi kết thúc.

Nếu một lần thực thi không bao giờ kết thúc, nó không tạo ra trạng thái cuối để vi phạm hậu điều kiện Q. Vì vậy, chương trình có thể đúng bộ phận dù có đầu vào khiến nó chạy vô hạn.

### 1.2. Tính đúng toàn phần

Tính đúng toàn phần yêu cầu hai điều cùng lúc:

1. Mọi lần thực thi bắt đầu từ trạng thái thỏa P đều kết thúc.
2. Mỗi trạng thái cuối thu được đều thỏa Q.

Với chương trình xác định, có thể hiểu đây là: chương trình luôn kết thúc và kết quả luôn đúng với mọi đầu vào hợp lệ. Với chương trình không xác định, yêu cầu kết thúc phải áp dụng cho mọi nhánh thực thi được phép.

Ta có quan hệ:

\[
\text{Đúng toàn phần}
=
\text{Đúng bộ phận}
\land
\text{Kết thúc}
\]

Do đó, chứng minh được kết quả đúng sau khi kết thúc vẫn chưa đủ để kết luận chương trình đúng toàn phần.

## 2. Bộ ba Hoare: cách phát biểu một yêu cầu đúng đắn

Logic Hoare biểu diễn một yêu cầu chương trình bằng bộ ba:

\[
\{P\}\ C\ \{Q\}
\]

Trong đó:

- P là tiền điều kiện về trạng thái trước khi chạy C.
- C là câu lệnh hoặc chương trình cần xác minh.
- Q là hậu điều kiện cần đúng sau khi C kết thúc.

Đối với **đúng bộ phận**, bộ ba Hoare được hiểu như sau:

> Với mọi trạng thái đầu thỏa P, nếu C kết thúc thì trạng thái cuối thỏa Q.

Đối với **đúng toàn phần**, bộ ba còn khẳng định rằng C chắc chắn kết thúc với mọi trạng thái đầu thỏa P, và trạng thái cuối thỏa Q.

Một số tài liệu dùng ký hiệu hoặc quy ước khác nhau để phân biệt bộ ba đúng bộ phận và đúng toàn phần. Dù ký hiệu thay đổi, cần đọc rõ ngữ nghĩa: bộ ba có yêu cầu kết thúc hay chỉ yêu cầu hậu điều kiện khi kết thúc.

### 2.1. Ví dụ đơn giản

Xét chương trình:

~~~text
x := x + 1
~~~

Ta có thể phát biểu:

\[
\{x=4\}\ x:=x+1\ \{x=5\}
\]

Chương trình thực hiện một phép gán rồi kết thúc. Từ tiền điều kiện x = 4, sau phép gán ta có x = 5. Vì chương trình không có vòng lặp hay lời gọi không kết thúc, cả tính đúng bộ phận và tính kết thúc đều được chứng minh; do đó chương trình đúng toàn phần đối với đặc tả này.

Nếu đổi hậu điều kiện thành x = 6, bộ ba không đúng vì chương trình kết thúc với x = 5. Một chương trình kết thúc chưa chắc đã đúng; tính kết thúc và tính đúng bộ phận là hai nghĩa vụ khác nhau.

### 2.2. Chương trình không kết thúc

Xét chương trình:

~~~text
while true:
    skip
~~~

Vòng lặp không thay đổi trạng thái và điều kiện luôn đúng, nên không kết thúc. Theo cách hiểu đúng bộ phận, mệnh đề “nếu chương trình kết thúc thì Q đúng” không bị vi phạm vì không có lần thực thi nào kết thúc.

Vì thế, về mặt logic, bộ ba đúng bộ phận:

\[
\{true\}\ \texttt{while true: skip}\ \{false\}
\]

được thỏa mãn theo nghĩa đúng bộ phận: không có trạng thái cuối nào phản ví dụ. Nhưng bộ ba không đúng toàn phần vì chương trình không kết thúc.

Ví dụ này thể hiện lý do không thể dùng riêng chứng minh hậu điều kiện để kết luận chương trình hoàn chỉnh. Cần có thêm một lập luận độc lập về kết thúc.

## 3. Bất biến vòng lặp và chứng minh đúng bộ phận

Với vòng lặp, ta thường không thể tính trực tiếp trạng thái cuối nếu chưa biết vòng lặp chạy bao nhiêu lần. Thay vào đó, ta tìm một thuộc tính luôn đúng tại đầu mỗi lần kiểm tra điều kiện. Thuộc tính đó gọi là **bất biến vòng lặp** (loop invariant).

Bất biến I được dùng để chứng minh rằng vòng lặp duy trì một mối quan hệ có ích giữa các biến. Để chứng minh đúng bộ phận cho vòng lặp:

~~~text
while B:
    C
~~~

ta thường chứng minh ba nghĩa vụ:

1. **Khởi tạo:** tiền điều kiện P bảo đảm I đúng trước lần lặp đầu tiên.
2. **Bảo toàn:** nếu I đúng và điều kiện B đúng, sau khi thực hiện thân vòng lặp C, I vẫn đúng.
3. **Đạt hậu điều kiện:** khi I đúng và B sai, hậu điều kiện Q được suy ra.

Có thể viết các nghĩa vụ ở dạng logic:

\[
P\rightarrow I
\]

\[
\{I\land B\}\ C\ \{I\}
\]

\[
I\land\neg B\rightarrow Q
\]

Ba nghĩa vụ này chứng minh rằng nếu vòng lặp kết thúc thì trạng thái cuối thỏa Q. Chúng chưa chứng minh vòng lặp sẽ kết thúc.

### 3.1. Vì sao cần cả ba nghĩa vụ?

**Nếu thiếu khởi tạo:** I có thể sai ngay từ đầu, nên không có cơ sở để dùng bất biến trong các lần lặp tiếp theo.

**Nếu thiếu bảo toàn:** I có thể đúng trước vòng lặp nhưng bị phá vỡ sau một lần thực hiện thân vòng lặp. Khi đó, không thể suy luận I đúng tại thời điểm thoát vòng lặp.

**Nếu thiếu điều kiện suy ra hậu điều kiện:** I có thể luôn đúng nhưng không chứa đủ thông tin để chứng minh kết quả cần thiết.

Một bất biến tốt vừa dễ chứng minh ở bước khởi tạo, vừa được bảo toàn, vừa đủ mạnh để kết hợp với điều kiện thoát và suy ra Q.

### 3.2. Liên hệ với quy nạp toán học

Chứng minh bất biến có cấu trúc tương tự quy nạp:

- Khởi tạo tương ứng với cơ sở quy nạp: I đúng trước lần lặp đầu.
- Bảo toàn tương ứng với bước quy nạp: nếu I đúng ở một vòng thì vẫn đúng ở vòng kế tiếp.
- Từ đó, I đúng ở mọi lần kiểm tra điều kiện có thể đạt tới.

Điểm khác biệt là đối tượng được theo dõi là trạng thái chương trình, gồm các biến và quan hệ giữa chúng, thay vì chỉ là một mệnh đề về số tự nhiên n. Đây là lý do bất biến vòng lặp là một ứng dụng quan trọng của tư duy quy nạp trong khoa học máy tính.

## 4. Chứng minh đúng bộ phận bằng một ví dụ tính tổng

Xét chương trình tính tổng các số nguyên từ 1 đến n, với n không âm:

~~~text
sumTo(n):
    i := 0
    s := 0
    while i < n:
        i := i + 1
        s := s + i
    return s
~~~

Ta muốn chứng minh chương trình thỏa đặc tả:

\[
P:\ n\in\mathbb Z\land n\geq0
\]

\[
Q:\ s=\frac{n(n+1)}{2}
\]

Ta chọn bất biến:

\[
I:\quad 0\leq i\leq n
\quad\land\quad
s=\frac{i(i+1)}{2}
\]

Ý nghĩa của I: sau mỗi số lần lặp, biến i cho biết số cuối cùng đã cộng vào tổng; s là tổng từ 1 đến i.

### 4.1. Khởi tạo bất biến

Trước khi vào vòng lặp, chương trình gán:

\[
i=0,\qquad s=0
\]

Từ tiền điều kiện \(n\geq0\), ta có:

\[
0\leq i=0\leq n
\]

và:

\[
s=0=\frac{0(0+1)}{2}
\]

Vì vậy, bất biến I đúng trước lần kiểm tra điều kiện đầu tiên.

### 4.2. Bảo toàn bất biến

Giả sử I đúng tại đầu một lần lặp và điều kiện vòng lặp \(i<n\) đúng.

Thân vòng lặp thực hiện:

~~~text
i := i + 1
s := s + i
~~~

Gọi giá trị cũ của i là i và giá trị mới là \(i'=i+1\). Theo bất biến cũ:

\[
s=\frac{i(i+1)}{2}
\]

Sau phép tăng i, chương trình cộng giá trị mới \(i+1\) vào s:

\[
s'=s+(i+1)
\]

Thay biểu thức s:

\[
\begin{aligned}
s'
&=\frac{i(i+1)}{2}+(i+1)\\
&=\frac{i(i+1)+2(i+1)}{2}\\
&=\frac{(i+1)(i+2)}{2}\\
&=\frac{i'(i'+1)}{2}
\end{aligned}
\]

Vì \(i<n\) và i, n là số nguyên, nên \(i+1\leq n\). Đồng thời từ bất biến cũ \(i\geq0\), suy ra \(i'=i+1\geq1\). Do đó:

\[
0\leq i'\leq n
\]

Ta đã chứng minh cả hai thành phần của bất biến vẫn đúng sau thân vòng lặp. Vì vậy, I được bảo toàn.

### 4.3. Suy ra hậu điều kiện khi vòng lặp kết thúc

Vòng lặp kết thúc khi điều kiện \(i<n\) sai, tức là:

\[
i\geq n
\]

Tại thời điểm đó, bất biến vẫn đúng và cho biết \(i\leq n\). Kết hợp hai bất đẳng thức:

\[
i=n
\]

Thay i = n vào thành phần thứ hai của bất biến:

\[
s=\frac{i(i+1)}{2}
=\frac{n(n+1)}{2}
\]

Đây chính là hậu điều kiện Q. Vì bất biến được khởi tạo, được bảo toàn và khi thoát vòng lặp suy ra Q, chương trình **đúng bộ phận** đối với tiền điều kiện n là số nguyên không âm và hậu điều kiện \(s=\frac{n(n+1)}{2}\).

Lập luận này có dạng quy nạp: trạng thái ban đầu thỏa I; mỗi lần lặp giữ I; do đó mọi trạng thái đạt được ở đầu vòng lặp đều thỏa I. Khi có một trạng thái thoát, I kết hợp với điều kiện thoát cho kết quả cần chứng minh.

## 5. Chứng minh kết thúc bằng đại lượng giảm

Chứng minh bất biến không tự bảo đảm vòng lặp dừng. Để chứng minh kết thúc, ta thường chọn một **đại lượng biến thiên** (variant, ranking function): một giá trị được tính từ trạng thái chương trình và giảm nghiêm ngặt sau mỗi lần lặp.

Một variant hữu ích thường thỏa ba điều kiện:

1. Được xác định tại đầu mỗi lần lặp.
2. Thuộc một tập có thứ tự tốt, chẳng hạn các số nguyên không âm.
3. Giảm nghiêm ngặt sau mỗi lần lặp được thực hiện.

Không tồn tại một dãy vô hạn các số nguyên không âm giảm nghiêm ngặt mãi mãi. Vì vậy, nếu mỗi lần lặp đều làm variant giảm và variant luôn không âm, vòng lặp phải kết thúc.

### 5.1. Variant cho vòng lặp tính tổng

Với chương trình tính tổng ở trên, chọn:

\[
V=n-i
\]

Tại đầu vòng lặp, bất biến cho biết \(i\leq n\), nên:

\[
V=n-i\geq0
\]

Nếu điều kiện vòng lặp \(i<n\) đúng thì:

\[
V=n-i>0
\]

Sau một lần lặp, i tăng thành \(i'=i+1\). Giá trị variant mới là:

\[
V'=n-i'=n-(i+1)=V-1
\]

Do đó, mỗi lần lặp làm V giảm đúng 1 và V luôn là số nguyên không âm. V không thể giảm vô hạn. Khi V bằng 0, ta có i = n và điều kiện vòng lặp sai. Vì vậy, vòng lặp kết thúc sau đúng n lần lặp.

Thân vòng lặp chỉ gồm hai phép gán, mỗi phép hoàn thành trong một số bước hữu hạn theo mô hình chương trình đang xét. Kết hợp điều này với variant giảm nghiêm ngặt, ta chứng minh được vòng lặp kết thúc.

### 5.2. Từ đúng bộ phận đến đúng toàn phần

Ta đã có hai kết quả:

- Bất biến chứng minh rằng nếu vòng lặp kết thúc thì \(s=\frac{n(n+1)}{2}\).
- Variant \(V=n-i\) chứng minh vòng lặp kết thúc với mọi đầu vào n thỏa \(n\geq0\).

Do đó, chương trình vừa kết thúc vừa tạo ra kết quả đúng. Chương trình **đúng toàn phần** đối với đặc tả đã nêu.

Ví dụ này cho thấy hai loại chứng minh bổ sung cho nhau. Bất biến trả lời “kết quả có đúng không?”, còn variant trả lời “chương trình có dừng không?”.

## 6. Chọn bất biến và variant phù hợp

Bất biến và variant có mục tiêu khác nhau, dù đôi khi được xây dựng từ cùng các biến chương trình.

| Công cụ | Mục tiêu | Câu hỏi cần trả lời |
|---|---|---|
| Bất biến vòng lặp | Đúng bộ phận | Thuộc tính nào luôn đúng và giúp suy ra hậu điều kiện? |
| Variant | Kết thúc | Đại lượng nào giảm nghiêm ngặt và không thể giảm mãi? |

### 6.1. Bất biến phải đủ mạnh

Một bất biến chỉ nói “i là số nguyên” có thể đúng ở mọi vòng lặp nhưng thường không đủ để suy ra tổng cần tính. Một bất biến tốt phải chứa thông tin gắn trạng thái hiện tại với kết quả mong muốn.

Với ví dụ tính tổng, quan hệ:

\[
s=\frac{i(i+1)}{2}
\]

là phần cốt lõi vì nó liên hệ biến tích lũy s với số lượng phần tử đã xử lý i. Điều kiện \(0\leq i\leq n\) giúp chứng minh giới hạn của vòng lặp và suy ra i = n khi thoát.

Nếu bất biến quá yếu, ta có thể chứng minh được nó nhưng không suy ra Q. Nếu bất biến quá mạnh, nó có thể không đúng lúc khởi tạo hoặc không được bảo toàn. Cần điều chỉnh đến mức vừa đủ cho cả ba nghĩa vụ.

### 6.2. Variant phải giảm theo thứ tự tốt

Một đại lượng chỉ “thường có vẻ nhỏ đi” là chưa đủ. Ta cần chứng minh giảm nghiêm ngặt ở mọi lần lặp và không thể giảm vô hạn trong miền giá trị đã chọn.

Các ví dụ thường dùng:

- Số lần lặp còn lại.
- Khoảng cách giữa chỉ số hiện tại và giới hạn.
- Kích thước phần dữ liệu chưa xử lý.
- Số phần tử chưa được loại bỏ khỏi một tập hữu hạn.
- Một bộ số nguyên không âm được sắp theo thứ tự từ điển, nếu một số đo đơn cần thiết không đủ.

Nếu variant là số thực dương, điều kiện “giảm nghiêm ngặt” riêng lẻ chưa bảo đảm kết thúc. Ví dụ, dãy \(1,\frac12,\frac14,\ldots\) giảm mãi mà không chạm 0. Dùng số nguyên không âm hoặc một tập có thứ tự tốt giúp loại bỏ kiểu giảm vô hạn này.

### 6.3. Variant không thay thế bất biến

Một vòng lặp có thể giảm variant và kết thúc nhưng vẫn trả kết quả sai. Ngược lại, một vòng lặp có bất biến mạnh có thể giữ đúng quan hệ dữ liệu nhưng không bao giờ kết thúc. Hai nghĩa vụ cần được chứng minh riêng.

## 7. Ví dụ đối chiếu: đúng bộ phận nhưng không đúng toàn phần

Xét chương trình:

~~~text
searchForever(target):
    i := 0
    while true:
        if i == target:
            return i
        i := i + 1
~~~

Nếu target là số nguyên không âm, chương trình sẽ tăng i từ 0 cho đến khi i bằng target và sau đó trả về target. Nhưng nếu target là số nguyên âm, điều kiện \(i=target\) không bao giờ đúng vì i bắt đầu từ 0 và chỉ tăng.

Ta có thể phát biểu đặc tả:

- Tiền điều kiện P: target là số nguyên không âm.
- Hậu điều kiện Q: kết quả bằng target.

Với tiền điều kiện này, có thể chứng minh chương trình đúng bộ phận: nếu chương trình kết thúc, nó chỉ kết thúc tại nhánh \(i=target\), nên kết quả trả về bằng target. Để chứng minh kết thúc, trước hết nhận thấy bất biến \(0\leq i\leq target\) đúng lúc khởi tạo vì i = 0 và target không âm. Nếu chương trình chưa trả về, ta có \(i\ne target\); kết hợp với \(i\leq target\) và tính nguyên của i, target, suy ra \(i<target\). Sau phép tăng i, bất biến vẫn đúng.

Để chứng minh đúng toàn phần, chọn variant:

\[
V=target-i
\]

Ở đầu mỗi lần lặp, bất biến cho biết \(0\leq i\leq target\), nên V là số nguyên không âm. Nếu \(i=target\), chương trình trả về ngay. Nếu chương trình tiếp tục, ta có \(i<target\), nên V dương; phép tăng i làm V giảm 1. V không thể giảm mãi, vì vậy chương trình phải đi đến nhánh trả về khi i = target.

Nếu bỏ điều kiện target không âm khỏi tiền điều kiện, lập luận kết thúc không còn đúng. Với target âm, chương trình chạy vô hạn. Điều này nhấn mạnh rằng tính đúng toàn phần luôn được xét tương đối với miền đầu vào hợp lệ được nêu trong P.

## 8. Những giả định cần nêu khi chứng minh

Một chứng minh chương trình luôn dựa trên mô hình tính toán và miền đầu vào. Nếu các giả định không được nêu, kết luận có thể không áp dụng cho chương trình thực tế.

### 8.1. Miền đầu vào

Tiền điều kiện phải mô tả chính xác các đầu vào được phép. Ví dụ tính tổng yêu cầu \(n\geq0\) và n là số nguyên. Nếu n có thể âm, vòng lặp while i < n không chạy và hậu điều kiện tổng từ 1 đến n cần được định nghĩa lại.

### 8.2. Số học không tràn

Các phép biến đổi trong ví dụ tính tổng giả định số học trên số nguyên toán học hoặc một kiểu số đủ rộng để không tràn. Trong ngôn ngữ lập trình dùng số nguyên độ rộng cố định, phép cộng có thể tràn và làm sai bất biến. Khi xác minh chương trình thực tế, cần chứng minh giá trị luôn nằm trong miền biểu diễn được hoặc xác định rõ ngữ nghĩa tràn số.

### 8.3. Thân vòng lặp kết thúc

Variant chỉ giúp chứng minh vòng lặp kết thúc nếu mỗi lần thực hiện thân vòng lặp cũng hoàn thành trong thời gian hữu hạn. Nếu thân vòng lặp gọi một hàm có thể chạy vô hạn, việc variant bên ngoài giảm không tự chứng minh toàn bộ chương trình kết thúc.

Với chương trình có nhiều vòng lặp lồng nhau hoặc lời gọi đệ quy, có thể cần chứng minh kết thúc cho từng phần hoặc xây dựng một variant kết hợp phù hợp.

### 8.4. Môi trường thực thi

Chứng minh thường giả định chương trình chạy theo ngữ nghĩa đã mô tả: câu lệnh được thực hiện đúng thứ tự, phép gán và phép so sánh có hành vi xác định, không có lỗi phần cứng hay tác động ngoài mô hình. Với hệ thống đồng thời, phân tán hoặc phụ thuộc I/O, cần mô hình hóa thêm lịch thực thi, lỗi, timeout và các trạng thái môi trường có thể ảnh hưởng đến kết quả.

## 9. Các nhầm lẫn thường gặp

**Cho rằng đúng bộ phận nghĩa là đúng với một phần đầu vào.** Đúng bộ phận vẫn áp dụng cho mọi đầu vào thỏa tiền điều kiện; nó chỉ bỏ qua yêu cầu kết thúc.

**Cho rằng có hậu điều kiện là đủ.** Hậu điều kiện chỉ ràng buộc trạng thái cuối của những lần thực thi kết thúc. Muốn kết luận đúng toàn phần, cần chứng minh chương trình luôn kết thúc.

**Cho rằng vòng lặp có bất biến thì chắc chắn kết thúc.** Bất biến mô tả thuộc tính được giữ qua các vòng lặp. Nó không tự chứng minh số vòng lặp hữu hạn.

**Dùng một đại lượng giảm nhưng không bị chặn dưới.** Một số nguyên có thể giảm mãi nếu cho phép âm vô hạn. Variant cần thuộc một tập không có chuỗi giảm nghiêm ngặt vô hạn, thường là số nguyên không âm.

**Chỉ chứng minh variant giảm ở một số lần lặp.** Phải chứng minh điều đó ở mọi lần lặp được thực hiện, dưới các giả thiết của vòng lặp.

**Không kiểm tra điều kiện thoát.** Dù bất biến luôn đúng, nếu kết hợp I với điều kiện vòng lặp sai mà không suy ra Q thì chứng minh đúng bộ phận chưa hoàn tất.

**Chọn bất biến không liên quan đến kết quả.** Một thuộc tính đúng nhưng không đủ mạnh sẽ không giúp suy ra hậu điều kiện. Bất biến cần nắm được quan hệ giữa dữ liệu đã xử lý và kết quả tích lũy.

**Bỏ qua tiền điều kiện.** Một thuật toán có thể đúng toàn phần với đầu vào không âm nhưng không kết thúc với đầu vào âm. Phải ghi rõ miền mà chứng minh áp dụng.

**Bỏ qua tràn số hoặc hành vi của môi trường.** Một chứng minh trên số nguyên toán học không tự bảo đảm chương trình dùng kiểu số hữu hạn cũng có cùng hành vi.

## 10. Quy trình chứng minh đúng toàn phần cho vòng lặp

Khi cần xác minh một vòng lặp, có thể tiến hành theo trình tự:

1. **Viết đặc tả.** Xác định tiền điều kiện P và hậu điều kiện Q.
2. **Chọn bất biến I.** Tìm quan hệ giữa các biến và phần kết quả đã xử lý.
3. **Chứng minh khởi tạo.** Từ P và các phép gán trước vòng lặp, suy ra I đúng.
4. **Chứng minh bảo toàn.** Giả sử I và điều kiện lặp B đúng, chứng minh thân vòng lặp đưa trạng thái sang một trạng thái vẫn thỏa I.
5. **Chứng minh hậu điều kiện.** Từ I và \(\neg B\), suy ra Q.
6. **Chọn variant V.** Xác định đại lượng giảm theo mỗi lần lặp.
7. **Chứng minh miền giá trị.** V thuộc một tập có thứ tự tốt, ví dụ số nguyên không âm, tại mọi đầu vòng lặp.
8. **Chứng minh giảm nghiêm ngặt.** Nếu B đúng và thân vòng lặp kết thúc, variant mới nhỏ hơn variant cũ.
9. **Xác minh thân vòng lặp kết thúc.** Bảo đảm mỗi vòng có thể hoàn thành và không bị chặn bởi một lời gọi hoặc thao tác không kết thúc.
10. **Kết hợp kết quả.** Các nghĩa vụ về I chứng minh đúng bộ phận; các nghĩa vụ về V chứng minh kết thúc; kết hợp chúng cho đúng toàn phần.

Sơ đồ tổng quát:

~~~mermaid
flowchart TD
    A["Tiền điều kiện P"] --> B["Chứng minh khởi tạo bất biến I"]
    B --> C["Chứng minh I được bảo toàn"]
    C --> D["Khi thoát: I và điều kiện sai suy ra Q"]
    D --> E["Đã chứng minh đúng bộ phận"]
    E --> F["Chọn variant V"]
    F --> G["V luôn thuộc miền có thứ tự tốt"]
    G --> H["Mỗi vòng lặp làm V giảm nghiêm ngặt"]
    H --> I["Thân vòng lặp luôn kết thúc"]
    I --> J["Đã chứng minh kết thúc"]
    J --> K["Đúng toàn phần"]
~~~

## 11. Bài tập tự kiểm tra

### Bài 1: Phân biệt hai khái niệm

Một chương trình luôn kết thúc và mỗi lần kết thúc đều trả về kết quả thỏa hậu điều kiện. Chương trình có tính chất nào?

**Đáp án:** Chương trình đúng bộ phận và kết thúc, nên đúng toàn phần đối với tiền điều kiện đã nêu.

### Bài 2: Vòng lặp vô hạn

Xét chương trình while true: skip. Vì sao bộ ba Hoare với hậu điều kiện false vẫn có thể đúng bộ phận nhưng không đúng toàn phần?

**Đáp án:** Đúng bộ phận chỉ yêu cầu mọi lần thực thi kết thúc phải thỏa hậu điều kiện. Chương trình không có lần thực thi kết thúc, nên không có trạng thái cuối vi phạm false. Tuy nhiên, nó không thỏa yêu cầu kết thúc của đúng toàn phần.

### Bài 3: Tìm bất biến

Với chương trình tính tổng từ 1 đến n ở bài học, hãy giải thích ý nghĩa của:

\[
0\leq i\leq n
\quad\land\quad
s=\frac{i(i+1)}{2}
\]

**Đáp án:** i là số cuối cùng đã được cộng vào tổng; s bằng tổng các số từ 1 đến i. Giới hạn của i cho biết chương trình chưa vượt quá n và giúp suy ra i = n khi vòng lặp thoát.

### Bài 4: Tìm variant

Trong vòng lặp kiểm tra i < n rồi tăng i thêm 1, với n là số nguyên không âm và i bắt đầu từ 0, hãy chọn một variant.

**Đáp án:** Chọn \(V=n-i\). Khi điều kiện đúng, V là số nguyên dương; sau mỗi lần lặp V giảm 1; V không âm tại đầu vòng lặp. Vì vậy vòng lặp kết thúc.

### Bài 5: Phát hiện giả thiết thiếu

Với chương trình tăng i từ 0 cho đến khi i bằng target, tại sao không thể chứng minh kết thúc nếu target là số nguyên tùy ý?

**Đáp án:** Nếu target âm, i bắt đầu từ 0 và chỉ tăng nên không thể bằng target. Điều kiện lặp luôn tiếp tục. Cần tiền điều kiện \(target\geq0\) để lập luận variant \(target-i\) có giá trị không âm và giảm đến 0.

## Kết luận

Tính đúng bộ phận bảo đảm hậu điều kiện đúng nếu chương trình kết thúc; tính đúng toàn phần còn yêu cầu chương trình kết thúc với mọi đầu vào thỏa tiền điều kiện. Bất biến vòng lặp cung cấp lập luận quy nạp để chứng minh quan hệ dữ liệu được giữ và hậu điều kiện được suy ra khi thoát. Variant cung cấp lập luận về kết thúc bằng cách giảm nghiêm ngặt trong một miền không cho phép giảm vô hạn. Khi kết hợp hai công cụ và nêu rõ giả định về đầu vào, số học cùng môi trường thực thi, ta có cơ sở chứng minh một vòng lặp vừa cho kết quả đúng vừa hoàn thành.
