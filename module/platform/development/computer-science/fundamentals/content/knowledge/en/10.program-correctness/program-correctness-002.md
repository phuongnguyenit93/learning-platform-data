# Độ đúng bộ phận, tính kết thúc và độ đúng toàn phần

Một chương trình có thể trả về kết quả chính xác khi nó dừng, nhưng lại lặp vô hạn trên một số đầu vào. Một chương trình khác luôn dừng, nhưng đôi khi trả sai. Khi đánh giá thuật toán, **tính đúng của kết quả** và **khả năng hoàn tất phép tính** là hai yêu cầu độc lập cần được chứng minh.

Ví dụ, một hàm tính tổng từ 1 tới n có thể trả đúng \(\frac{n(n+1)}2\) với các đầu vào thử nghiệm. Điều đó chưa chứng minh rằng hàm không chạy mãi hoặc trả đúng với mọi n hợp lệ. Để giải quyết, khoa học máy tính tách ba khái niệm:

- **Độ đúng bộ phận (partial correctness):** Nếu chương trình bắt đầu ở trạng thái thỏa tiền điều kiện và **kết thúc bình thường**, trạng thái cuối thỏa hậu điều kiện.
- **Tính kết thúc (termination):** Với đầu vào thuộc miền đã quy định, chương trình **không chạy vô hạn**; nó đạt một dạng kết thúc được đặc tả.
- **Độ đúng toàn phần (total correctness):** Chương trình vừa **kết thúc** vừa **thỏa hậu điều kiện** trên toàn miền đầu vào được yêu cầu.

Bài học thuộc chương **Độ đúng chương trình**, nằm trong nền tảng khoa học máy tính: dùng logic, quy nạp, bất biến, hệ chuyển trạng thái và phân tích thuật toán để xây dựng phần mềm có hành vi dự đoán được. Các kỹ thuật được nối với chương trình trên hệ điều hành, thao tác trên cấu trúc dữ liệu, truy vấn dữ liệu và những hoạt động có thể thất bại hoặc không phản hồi.

## 1. Bắt đầu bằng đặc tả: chương trình phải làm gì?

Ta không thể nói một chương trình “đúng” nếu chưa chỉ rõ **đúng đối với yêu cầu nào**. Một đặc tả thường gồm:

- **Tiền điều kiện** \(P\): thuộc tính của trạng thái và đầu vào trước khi chạy.
- **Chương trình** \(C\): các câu lệnh hoặc quy tắc chuyển trạng thái.
- **Hậu điều kiện** \(Q\): thuộc tính cần đúng khi chương trình hoàn thành bình thường.
- **Quy ước kết thúc và lỗi:** trường hợp trả kết quả, trả trạng thái lỗi, ném ngoại lệ, timeout hoặc bị hủy.

Ví dụ, với thuật toán tìm ƯCLN, có thể chọn tiền điều kiện \(a,b\in\mathbb N_0\) và \(a+b>0\), hậu điều kiện là kết quả \(g\) thỏa \(g=\gcd(a,b)\). Nếu không nói rõ miền đầu vào, những trường hợp như số âm hoặc cặp \((0,0)\) có thể làm các bản hiện thực bất đồng về kết quả.

### 1.1. Bộ ba Hoare

Ký pháp nền tảng của logic chương trình là **bộ ba Hoare**:

\[
\{P\}\;C\;\{Q\}.
\]

Theo cách hiểu **độ đúng bộ phận** thông dụng, ký pháp này phát biểu:

> Với mọi trạng thái ban đầu thỏa \(P\), nếu thực thi \(C\) kết thúc bình thường thì trạng thái cuối thỏa \(Q\).

Ví dụ:

\[
\{x\geq0\}\quad y:=x+1\quad\{y>x\}.
\]

Trong mô hình số nguyên toán học, phép gán tăng x lên một đơn vị và lưu vào y nên hậu điều kiện đúng, miễn thao tác hoàn tất theo ngữ nghĩa đã xác định. Nếu triển khai bằng kiểu số nguyên cố định có thể tràn, chứng minh cần bổ sung giả định hoặc tiền điều kiện về giới hạn giá trị.

**Bộ ba Hoare cho độ đúng bộ phận không tự nói chương trình có dừng hay không.** Khi muốn diễn đạt độ đúng toàn phần, một số tài liệu dùng ký pháp \(\models_{\mathrm{tot}}\{P\}C\{Q\}\), hoặc viết “bộ ba Hoare cùng chứng minh tính dừng”. Ký pháp có thể khác nhau; nội dung hai nghĩa phải được phân biệt.

### 1.2. Đầu vào hợp lệ không có nghĩa mọi đầu vào

Một đặc tả có thể cố ý hạn chế miền đầu vào. Với hàm căn bậc hai số thực, tiền điều kiện \(x\geq0\) có thể hợp lý; với một hàm cần chia cho b, tiền điều kiện \(b\ne0\) là cần thiết.

Nếu đầu vào không thỏa \(P\), bộ ba \(\{P\}C\{Q\}\) **không đưa ra cam kết** về hành vi trên đầu vào ấy. Trong hệ thống thật, việc từ chối đầu vào, ném ngoại lệ hoặc trả mã lỗi cần được quy định bằng một đặc tả bổ sung, không được âm thầm xem là đã chứng minh đúng.

Cũng cần phân biệt **tiền điều kiện** với một lời hứa của bên gọi: nếu một API công khai có thể bị gọi với dữ liệu tùy ý, chương trình phải kiểm tra hoặc xử lý việc tiền điều kiện không được đáp ứng theo hợp đồng của API.

## 2. Ba khái niệm: phát biểu hình thức và so sánh

Cho \(S\) là tập trạng thái, \(P,Q\subseteq S\). Giả sử thực thi chương trình \(C\) theo ngữ nghĩa đã chọn tạo ra những vết trạng thái, có thể kết thúc bình thường, gặp lỗi hoặc chạy vô hạn.

### 2.1. Độ đúng bộ phận

**Độ đúng bộ phận** phát biểu:

\[
\forall s_0\in P,\quad
\text{nếu một thực thi của }C\text{ từ }s_0
\text{ kết thúc bình thường ở }s_f,
\text{ thì }s_f\in Q.
\]

Nếu ngữ nghĩa cho phép nhiều cách thực thi (ví dụ lịch trình các luồng), yêu cầu áp dụng cho **mọi thực thi kết thúc bình thường** được xét, không chỉ một đường đi thuận lợi.

Một chương trình **có thể lặp vô hạn trên mọi đầu vào** mà vẫn thỏa một bộ ba Hoare về độ đúng bộ phận, bởi vì không có lần kết thúc bình thường nào vi phạm hậu điều kiện. Đây là tính chất logic của mệnh đề kéo theo, **không phải** bằng chứng rằng chương trình hữu ích.

Ví dụ trong ngôn ngữ giả mã:

~~~text
WHILE true DO
    SKIP
END WHILE
~~~

Theo mô hình lý tưởng với lệnh SKIP luôn thực thi được và điều kiện luôn đúng, chương trình không kết thúc. Vì vậy bộ ba độ đúng bộ phận \(\{\mathrm{true}\}\ C\ \{\mathrm{false}\}\) vẫn có thể đúng theo **ngữ nghĩa chỉ xét kết thúc bình thường**: không tồn tại trạng thái cuối để phản bác hậu điều kiện. Nhưng chương trình rõ ràng **không đúng toàn phần** với tiền điều kiện true.

### 2.2. Tính kết thúc

**Tính kết thúc** của C trên tiền điều kiện P phát biểu:

\[
\forall s_0\in P,\quad
\text{mọi thực thi được xét của }C\text{ đều hữu hạn}.
\]

Với chương trình tất định, mỗi đầu vào dẫn tới tối đa một vết, nên chỉ cần chứng minh vết ấy hữu hạn. Với chương trình phi tất định hoặc đồng thời, từ một trạng thái có thể có nhiều vết: muốn bảo đảm kết thúc theo nghĩa mạnh, phải loại trừ **mọi vết vô hạn** được mô hình cho phép, hoặc phát biểu rõ giả định công bằng khi áp dụng.

**Hữu hạn không tự động đồng nghĩa thành công.** Một chương trình có thể ném ngoại lệ sau hai lệnh, bị hủy hoặc trả mã lỗi. Vì thế khi chứng minh độ đúng toàn phần, cần quy định chương trình phải **kết thúc bình thường với kết quả hợp lệ**, hay kết thúc theo một tập kết quả đã được đặc tả gồm cả lỗi.

### 2.3. Độ đúng toàn phần

Trong mô hình chương trình tuần tự, không xét lỗi bất thường ngoài đặc tả, ta có:

\[
\boxed{\text{Độ đúng toàn phần}
=\text{Độ đúng bộ phận}+\text{Tính kết thúc bình thường}.}
\]

Với mọi trạng thái ban đầu thỏa \(P\), chương trình phải kết thúc bình thường và trạng thái cuối thỏa \(Q\).

| Câu hỏi | Độ đúng bộ phận | Tính kết thúc | Độ đúng toàn phần |
| --- | --- | --- | --- |
| Khi kết thúc, kết quả có đúng không? | Có, theo hậu điều kiện | Chưa nói | Có |
| Trên mọi đầu vào hợp lệ có hoàn tất không? | Chưa bảo đảm | Có, theo loại kết thúc đã nêu | Có |
| Có thể đúng dù lặp vô hạn? | Có | Không | Không |
| Có thể đúng dù trả sai kết quả? | Không, nếu trả sai trên đầu vào hợp lệ | Có | Không |
| Cần chứng minh điều gì? | Bảo toàn tính chất và hậu điều kiện | Tiến triển tới kết thúc | Cả hai phần |

### 2.4. Bốn tình huống tương phản

1. **Luôn dừng, luôn đúng:** Với \(n\geq0\), trả \(n(n+1)/2\) trong mô hình số nguyên không giới hạn. Đây là ví dụ chương trình có thể đúng toàn phần nếu phép tính được hiện thực theo ngữ nghĩa thích hợp.
2. **Dừng nhưng sai:** Với \(n\geq0\), trả 0 cho mọi n khi yêu cầu tổng từ 1 đến n. Hàm dừng nhưng vi phạm hậu điều kiện khi \(n>0\).
3. **Đúng nếu dừng nhưng có thể không dừng:** Một vòng lặp tìm phần tử trong danh sách chỉ trả khi tìm thấy, không có nhánh kết thúc khi phần tử vắng mặt. Với tiền điều kiện không bảo đảm phần tử tồn tại, tính đúng bộ phận có thể đúng nhưng tính kết thúc sai.
4. **Không dừng và cũng có thể trả sai:** Một chương trình có đường đi lặp vô hạn cho một số đầu vào, còn trên đầu vào khác kết thúc với giá trị sai. Không thỏa cả hai yêu cầu.

Một chương trình **luôn dừng** chưa chắc có độ đúng bộ phận; một chương trình có độ đúng bộ phận chưa chắc dừng. Đây là hai trục kiểm chứng độc lập.

## 3. Vết thực thi và cách xem một chương trình như hệ chuyển trạng thái

Ta có thể mô tả một chương trình bằng **cấu hình** \(c=(pc,\sigma)\), với \(pc\) là vị trí điều khiển và \(\sigma\) là trạng thái các biến. Quan hệ:

\[
c\longrightarrow c'
\]

biểu thị một bước thực thi. Vết là dãy:

\[
c_0\to c_1\to\cdots\to c_k
\]

nếu kết thúc sau k bước, hoặc:

\[
c_0\to c_1\to c_2\to\cdots
\]

nếu kéo dài vô hạn.

Trong ví dụ vòng lặp:

~~~python
def count_to_three() -> int:
    x = 0
    while x < 3:
        x += 1
    return x
~~~

Trạng thái tại **đầu vòng lặp** lần lượt có x bằng \(0,1,2,3\). Ở x=3, điều kiện sai nên chương trình kết thúc với kết quả 3.

Nếu đổi phép cập nhật thành x -= 1, từ x=0 ta có dãy \(0,-1,-2,\ldots\). Điều kiện x<3 vẫn đúng, nên trong mô hình số nguyên toán học không giới hạn, chương trình không dừng. Mệnh đề “nếu trả về thì kết quả bằng 3” không bị phản bác vì lần thực thi đó không trả về; nhưng yêu cầu trả về 3 với mọi đầu vào đã bị vi phạm về **tính dừng**.

### 3.1. Phân biệt trạng thái kết thúc với trạng thái bị kẹt

Không phải trạng thái **không có bước tiếp theo** nào cũng là kết thúc thành công. Một chương trình có thể bị kẹt vì lệnh không được định nghĩa, vì truy cập sai bộ nhớ hoặc vì lỗi kiểu.

Khi mô hình hóa, nên tách:
- \(F\): các trạng thái kết thúc bình thường.
- \(E\): các trạng thái lỗi được mô hình hóa.
- Những vết vô hạn: thực thi không kết thúc.
- Trạng thái bị kẹt ngoài \(F\cup E\): mô hình hoặc chương trình có thể thiếu quy tắc.

Cần xác định hậu điều kiện áp dụng cho **F**, hay mô tả thêm các trường hợp thuộc E. Nếu chương trình “kết thúc” bằng ngoại lệ ngoài dự kiến, không được coi đó là chứng minh độ đúng toàn phần chỉ vì vết hữu hạn.

### 3.2. Với môi trường có nhiều lịch trình

Nếu hai luồng cùng tác động lên bộ nhớ chia sẻ, có thể tồn tại những vết khác nhau từ cùng đầu vào. Khi đó, một chứng minh đúng toàn phần theo nghĩa “mọi vết đều hoàn tất và thỏa Q” cần xét **mọi lịch trình cho phép**. Nếu chỉ nói “cuối cùng sẽ được lập lịch”, phải ghi rõ giả định **fairness (công bằng)**; nếu không, một luồng có thể bị bỏ đói vô hạn trong mô hình.

Đối với hệ thống phục vụ lâu dài như máy chủ mạng, toàn bộ chương trình thường **được thiết kế để không kết thúc**. Đòi hỏi độ đúng toàn phần của “cả máy chủ” theo nghĩa kết thúc sẽ không phù hợp. Khi ấy, ta có thể đặc tả độ đúng của **từng yêu cầu**, tính an toàn của các trạng thái và tính tiến triển/phản hồi dưới giả định môi trường rõ ràng.

## 4. Bộ công cụ chứng minh: tiên đề và quy tắc Hoare

Logic Hoare cho phép phân rã lập luận đúng đắn theo cấu trúc chương trình. Những quy tắc cơ bản dưới đây dùng cho ngôn ngữ mệnh lệnh lý tưởng hóa, nơi phép gán và các biểu thức không tạo lỗi ngoài mô hình.

### 4.1. Lệnh gán và phép thế

Quy tắc gán:

\[
\{Q[x\leftarrow E]\}\ x:=E\ \{Q\}.
\]

\(Q[x\leftarrow E]\) có nghĩa là thay **mọi lần xuất hiện tự do** của biến x trong Q bằng biểu thức E, với quy tắc thế tránh bắt biến nếu dùng lượng từ. Ta chứng minh điều cần đúng *trước* phép gán bằng cách đi ngược từ hậu điều kiện.

Ví dụ muốn chứng minh sau **x := x + 1** thì x>0. Thay x bằng x+1 trong x>0 cho tiền điều kiện x+1>0, tương đương x>-1 trên số nguyên. Vậy:

\[
\{x>-1\}\ x:=x+1\ \{x>0\}.
\]

Dấu x bên phải phép gán là giá trị **trước** bước thực thi; x ở hậu điều kiện là giá trị **sau** bước.

### 4.2. Lệnh rỗng, nối tiếp và rẽ nhánh

**Lệnh rỗng (skip):**

\[
\{P\}\ skip\ \{P\}.
\]

**Nối tiếp:** Nếu \(\{P\}C_1\{R\}\) và \(\{R\}C_2\{Q\}\), thì:

\[
\{P\}\ C_1;C_2\ \{Q\}.
\]

**Rẽ nhánh:** Với lệnh **if B then C1 else C2**, để có hậu điều kiện Q, ta cần:

\[
\{P\land B\}C_1\{Q\}
\quad\text{và}\quad
\{P\land\neg B\}C_2\{Q\}.
\]

Chứng minh chỉ một nhánh chưa đủ; cả nhánh then và else đều phải được bao phủ nếu tiền điều kiện cho phép chúng xảy ra.

### 4.3. Quy tắc hệ quả

Nếu \(P\Rightarrow P'\), đã biết \(\{P'\}C\{Q'\}\), và \(Q'\Rightarrow Q\), thì suy ra:

\[
\{P\}\ C\ \{Q\}.
\]

Ta có thể **làm mạnh tiền điều kiện** hoặc **làm yếu hậu điều kiện** của một bộ ba đúng. Không được tự đổi chiều của các phép kéo theo. Ví dụ biết chương trình đúng với x>0 không đủ để khẳng định nó đúng với mọi x≥0; nhưng nếu chứng minh đúng với mọi x≥0, có thể kết luận đúng trên miền hẹp hơn x>0.

### 4.4. Bất biến và quy tắc while

Một vòng lặp có dạng **while B do C**. Chọn mệnh đề \(I\), gọi là **bất biến vòng lặp**, sao cho:

\[
\{I\land B\}\ C\ \{I\}.
\]

Khi đó quy tắc suy ra độ đúng bộ phận:

\[
\{I\}\ \text{while }B\text{ do }C\ \{I\land\neg B\}.
\]

Để áp dụng cho đặc tả \(\{P\}\ \text{while }B\text{ do }C\ \{Q\}\), cần thêm \(P\Rightarrow I\) và \((I\land\neg B)\Rightarrow Q\).

Bất biến là điều đúng **ở điểm kiểm tra của vòng lặp** (thường là đầu mỗi lượt), không nhất thiết đúng ở mọi lệnh nằm trong thân vòng lặp. Chứng minh bất biến gồm ba phần:

1. **Khởi tạo:** \(P\Rightarrow I\).
2. **Bảo toàn:** Mỗi lượt lặp bắt đầu với \(I\land B\) và kết thúc với I.
3. **Khi thoát:** \(I\land\neg B\Rightarrow Q\).

Ba điều này chỉ bảo đảm **nếu vòng lặp thoát** thì Q đúng. Chúng chưa bảo đảm có lúc điều kiện B trở thành sai. Tính dừng cần một lập luận riêng.

## 5. Ví dụ đầy đủ: chứng minh chương trình tính tổng từ 1 đến n

Xét bài toán tính:

\[
S(n)=1+2+\cdots+n=\frac{n(n+1)}2,\qquad n\in\mathbb N_0.
\]

Mục tiêu: với mọi số nguyên \(n\geq0\), chương trình **kết thúc bình thường** và trả về đúng \(S(n)\).

~~~python
def sum_first_n(n: int) -> int:
    if n < 0:
        raise ValueError("n phải không âm")

    i = 0
    total = 0

    while i < n:
        i = i + 1
        total = total + i

    return total


assert sum_first_n(0) == 0
assert sum_first_n(1) == 1
assert sum_first_n(4) == 10
~~~

Hãy phân tích vòng lặp theo hai mục tiêu độc lập.

### 5.1. Độ đúng bộ phận: xây dựng bất biến

Ngay trước mỗi lần kiểm tra điều kiện **i < n**, ta chọn:

\[
I:\quad 0\leq i\leq n
\quad\land\quad
total=\sum_{k=1}^{i}k=\frac{i(i+1)}2.
\]

**Cơ sở:** Sau hai lệnh gán, \(i=0\), \(total=0\). Với \(n\geq0\), ta có \(0\leq i\leq n\) và tổng rỗng bằng 0. Bất biến đúng.

**Bảo toàn:** Giả sử I đúng và điều kiện i<n đúng. Vòng lặp gán:

\[
i'=i+1,\qquad total'=total+i'.
\]

Vì i<n, suy ra \(i'\leq n\), đồng thời \(i'\geq1\). Từ công thức của I:

\[
\begin{aligned}
total'
 &=\frac{i(i+1)}2+(i+1)\\
 &=\frac{(i+1)(i+2)}2\\
 &=\frac{i'(i'+1)}2.
\end{aligned}
\]

Do đó I đúng tại đầu lượt lặp tiếp theo.

**Khi thoát:** Điều kiện i<n sai, tức i≥n. Kết hợp với bất biến i≤n suy ra i=n. Từ công thức của total trong I:

\[
total=\frac{n(n+1)}2=S(n).
\]

Ta đã chứng minh: **nếu vòng lặp kết thúc bình thường, kết quả đúng**. Đó là độ đúng bộ phận.

### 5.2. Tính kết thúc: hàm biến thiên

Đặt tại đầu mỗi vòng:

\[
V=n-i.
\]

Theo bất biến, V là số nguyên không âm. Khi thân vòng chạy, điều kiện i<n cho \(V>0\). Sau một lượt:

\[
V'=n-(i+1)=V-1.
\]

V giảm nghiêm ngặt và không thể giảm vô hạn trong tập số nguyên không âm. Vì vậy có lúc điều kiện i<n sai và vòng lặp dừng.

**Kết luận độ đúng toàn phần:** Với \(n\geq0\) và phép cộng số nguyên có ngữ nghĩa toán học không tràn, chương trình kết thúc và trả \(n(n+1)/2\). Dạng khái niệm:

\[
\{n\in\mathbb N_0\}\quad
sum\_first\_n(n)\quad
\{\text{result}=n(n+1)/2\},
\]

kèm theo **chứng minh kết thúc** ở trên.

### 5.3. Phân tích độ phức tạp sau khi chứng minh

Với n≥0, vòng lặp thực hiện đúng n lượt. Mỗi lượt có một số phép gán và phép toán cố định, nên trong mô hình chi phí đơn vị:

- Thời gian \(T(n)=\Theta(n+1)\); thông thường nói \(O(n)\) cho n lớn và n≥1.
- Bộ nhớ phụ \(O(1)\) **ô số nguyên** (i, total).

Nếu xét độ dài bit của số nguyên tùy ý, total có thể cần \(\Theta(\log(n+1))\) bit với n đủ lớn, và chi phí cộng không còn hằng số theo mô hình bit. Nếu dùng kiểu số nguyên 32 hoặc 64 bit, tổng có thể bị tràn cho n lớn; khi ấy chứng minh theo số nguyên toán học chưa đủ cho bản chương trình trên kiểu máy cố định.

**Độ đúng và độ phức tạp trả lời hai câu hỏi khác nhau:** Bất biến và hàm giảm chứng minh *đúng và dừng*; việc đếm số lượt và chi phí mỗi lượt mới chứng minh *chạy bao lâu*.

## 6. Làm thế nào chứng minh một vòng lặp kết thúc?

Để chứng minh dừng, thường cần tìm một đại lượng cho biết chương trình còn bao xa mới đến điểm kết thúc. Đại lượng này gọi là **hàm biến thiên** (*loop variant*) hoặc **hàm xếp hạng** (*ranking function*).

### 6.1. Điều kiện của một hàm biến thiên số nguyên

Với vòng lặp **while B do C**, một hàm \(V(s)\) trên trạng thái cần thỏa:

1. **Bị chặn dưới:** Khi vòng lặp còn được phép tiếp tục, V nhận giá trị trong \(\mathbb N_0\) hoặc tập có thứ tự tốt khác.
2. **Giảm nghiêm ngặt:** Mỗi lần thực hiện trọn một lượt lặp, từ trạng thái thỏa bất biến và B sang lần kiểm tra kế tiếp, \(V(s')<V(s)\).
3. **Không bị phá bởi thân vòng:** Việc thực hiện các bước một lượt được định nghĩa và hoàn thành trong mô hình đã chọn; nếu thân vòng tự nó có thể chạy mãi thì cần chứng minh tính dừng của thân.

Không thể có dãy vô hạn các số nguyên không âm giảm nghiêm ngặt. Đó là nền tảng toán học của chứng minh kết thúc.

### 6.2. Chỉ giảm là chưa đủ nếu không bị chặn dưới

Xét:

~~~text
x <- 0
WHILE true DO
    x <- x - 1
END WHILE
~~~

Biểu thức \(V=x\) giảm sau mỗi lượt: 0, -1, -2, -3, ... Nhưng nó **không bị chặn dưới** trong các số nguyên, nên không thể suy ra kết thúc. Ngược lại, vòng lặp:

~~~text
x <- 0
WHILE x < 10 DO
    x <- x + 1
END WHILE
~~~

có \(V=10-x\), là số nguyên không âm trong khi còn lặp và giảm 1 mỗi lượt, nên kết thúc.

Việc một biến **tăng đều** không tự chứng minh dừng; phải có một **ranh giới hữu hạn** và phải biết điều kiện kết thúc tương thích với ranh giới đó.

### 6.3. Khi nhiều chỉ số lồng nhau: thứ tự từ điển

Có những thuật toán không có một bộ đếm đơn giản luôn giảm. Giả sử n,m là số nguyên không âm và chương trình duyệt một lưới n hàng, mỗi hàng m ô:

~~~python
def visit_grid(n: int, m: int) -> int:
    if n < 0 or m < 0:
        raise ValueError("kích thước không âm")

    i = 0
    j = 0
    visited = 0

    while i < n:
        if j < m:
            visited += 1
            j += 1
        else:
            i += 1
            j = 0

    return visited


assert visit_grid(2, 3) == 6
assert visit_grid(3, 0) == 0
~~~

Tại đầu vòng lặp luôn có \(0\leq i\leq n\) và \(0\leq j\leq m\). Khi i<n, chọn cặp:

\[
V(i,j)=(n-i,\ m-j)
\]

với thứ tự từ điển trên \(\mathbb N_0\times\mathbb N_0\).

- Nếu j<m, thành phần đầu không đổi còn thành phần thứ hai giảm 1.
- Nếu j=m, i tăng 1 và j đặt lại 0. Thành phần đầu giảm 1; dù thành phần thứ hai tăng trở lại m, **cả cặp vẫn giảm theo thứ tự từ điển**.

Thứ tự từ điển trên một tích hữu hạn các tập có thứ tự tốt vẫn có tính không chứa dãy giảm vô hạn. Do đó vòng lặp dừng. Một hàm số nguyên duy nhất cũng có thể dùng ở ví dụ này:

\[
R=(n-i)(m+1)+(m-j).
\]

Ở mỗi bước thân vòng, R giảm đúng 1 khi i<n. Cả hai cách đều cho bằng chứng dừng, nhưng phải bảo đảm mọi giá trị và phép cập nhật dùng trong chứng minh đúng với mã.

### 6.4. Hàm giảm không nhất thiết là một biến trong chương trình

Một thuật toán đệ quy có thể giảm theo kích thước dữ liệu, một thuật toán trên cây có thể giảm theo chiều cao còn lại, một thuật toán tìm kiếm có thể giảm theo số lượng ứng viên. Hàm giảm chỉ cần **tính được từ trạng thái**, không nhất thiết được khai báo hoặc cập nhật trực tiếp trong mã.

Ví dụ tìm kiếm nhị phân có thể chọn \(V=hi-lo\), số vị trí còn ứng viên. Mỗi bước thu hẹp khoảng; nếu không chứng minh được rằng V giảm trong **cả hai nhánh**, thuật toán có nguy cơ lặp vô hạn.

## 7. Ví dụ thứ hai: thuật toán Euclid và đệ quy

Thuật toán Euclid tìm ước chung lớn nhất bằng tính chất:

\[
\gcd(a,b)=\gcd(b,a\bmod b)\quad\text{khi }b>0.
\]

Xét miền \(a,b\in\mathbb N_0\), \(a+b>0\). Bản vòng lặp:

~~~python
def gcd_euclid(a: int, b: int) -> int:
    if a < 0 or b < 0 or (a == 0 and b == 0):
        raise ValueError("a,b phải không âm và không cùng 0")

    while b != 0:
        a, b = b, a % b

    return a


assert gcd_euclid(48, 18) == 6
assert gcd_euclid(0, 7) == 7
assert gcd_euclid(9, 0) == 9
~~~

### 7.1. Bất biến để chứng minh độ đúng bộ phận

Gọi \(a_0,b_0\) là đầu vào ban đầu. Chọn:

\[
I:\quad
a,b\in\mathbb N_0,\quad a+b>0,
\quad \gcd(a,b)=\gcd(a_0,b_0).
\]

**Khởi tạo:** Rõ ràng đúng tại cặp \((a_0,b_0)\).

**Bảo toàn:** Nếu b>0, cặp mới là \((b,r)\) với \(r=a\bmod b\), \(0\leq r<b\). Hai số a,b và b,r có cùng tập ước chung, nên cùng ƯCLN. Cặp mới có phần tử đầu b>0, vì vậy tổng vẫn dương.

**Khi thoát:** b=0 và a>0. Ta có:

\[
a=\gcd(a,0)=\gcd(a_0,b_0).
\]

Nếu dừng, kết quả trả về là đúng.

### 7.2. Hàm giảm để chứng minh tính kết thúc

Khi b>0, chọn \(V=b\). Sau bước chuyển, b' = a%b, thỏa:

\[
0\leq b'<b.
\]

V là số nguyên không âm và giảm nghiêm ngặt sau mỗi lượt. Vậy thuật toán dừng trên mọi đầu vào hợp lệ. Kết hợp với bất biến, thuật toán Euclid **đúng toàn phần** trên miền đã nêu.

### 7.3. Chuyển sang đệ quy

Cùng quy tắc có thể viết:

~~~python
def gcd_recursive(a: int, b: int) -> int:
    if a < 0 or b < 0 or (a == 0 and b == 0):
        raise ValueError("a,b phải không âm và không cùng 0")
    if b == 0:
        return a
    return gcd_recursive(b, a % b)


assert gcd_recursive(48, 18) == 6
~~~

Chứng minh đệ quy dùng **quy nạp mạnh** hoặc thứ tự tốt theo b: nếu b=0 thì trả a chính là ƯCLN; nếu b>0, gọi đệ quy với b'=a%b<b, nên giả thuyết quy nạp bảo đảm lời gọi con kết thúc với \(\gcd(b,a\bmod b)=\gcd(a,b)\).

**Lưu ý giới hạn triển khai:** Bản đệ quy dùng ngăn xếp gọi hàm; trên hệ thống có giới hạn độ sâu lời gọi, cần xét miền đầu vào và tài nguyên. Chứng minh kết thúc trong mô hình toán học không tự bảo đảm một bản triển khai sẽ không hết stack, hết RAM hoặc bị dừng do môi trường.

## 8. Tìm kiếm nhị phân: đúng kết quả nhưng cũng phải giảm khoảng

Bài toán: cho dãy A có n phần tử sắp xếp không giảm, tìm **chỉ số đầu tiên** i có \(A[i]\geq x\), hoặc n nếu không có. Một bản vòng lặp:

~~~python
def lower_bound(a: list[int], x: int) -> int:
    lo, hi = 0, len(a)

    while lo < hi:
        mid = lo + (hi - lo) // 2
        if a[mid] < x:
            lo = mid + 1
        else:
            hi = mid

    return lo


assert lower_bound([2, 4, 4, 7], 4) == 1
assert lower_bound([2, 4, 4, 7], 9) == 4
assert lower_bound([], 3) == 0
~~~

Tiền điều kiện gồm dãy đã sắp xếp không giảm và quan hệ so sánh nhất quán. Bất biến tại đầu mỗi lượt:

\[
0\leq lo\leq hi\leq n;
\quad
\forall j<lo,\ A[j]<x;
\quad
\forall j\geq hi,\ j<n\Rightarrow A[j]\geq x.
\]

Khi \(A[mid]<x\), mọi phần tử từ lo đến mid đều nhỏ hơn x do dãy có thứ tự, nên lo có thể trở thành mid+1. Khi \(A[mid]\geq x\), tất cả phần tử từ mid trở về cuối đều đạt ngưỡng, nên hi có thể trở thành mid. Bất biến được bảo toàn. Tại lo=hi, hậu điều kiện lower bound được thỏa.

**Hàm giảm:** \(V=hi-lo\). Khi lo<hi, mid nằm trong \([lo,hi)\). Nếu cập nhật lo=mid+1 thì lo tăng nghiêm ngặt; nếu hi=mid thì hi giảm nghiêm ngặt. Do đó V giảm trong cả hai nhánh và không âm: vòng lặp dừng.

### 8.1. Một thay đổi nhỏ làm mất tính kết thúc

Nếu đổi nhánh thứ nhất thành:

~~~python
# Lỗi: có thể không làm lo tiến lên.
if a[mid] < x:
    lo = mid
else:
    hi = mid
~~~

với A=[2], x=3, ta có lo=0, hi=1, mid=0, A[mid]<3. Sau bước cập nhật, lo vẫn 0 và hi vẫn 1. Trạng thái lặp lại vô hạn. Đây là lỗi **không giảm hàm biến thiên**, không phải lỗi hậu điều kiện phát sinh sau khi kết thúc.

Đây cũng là lý do “thuật toán được gọi là tìm kiếm nhị phân” không đủ để chứng minh dừng: phải kiểm tra **chính xác phép cập nhật biên trong bản mã đang xét**.

## 9. Những trường hợp chương trình dừng mà vẫn chưa đúng toàn phần

Trong ngôn ngữ lập trình thật, “dừng” có nhiều nghĩa. Một lệnh có thể trả kết quả bình thường, ném ngoại lệ, làm chương trình thoát vì lỗi, bị hệ điều hành chấm dứt hoặc mất kết nối với một dịch vụ khác. Khi chứng minh độ đúng toàn phần, phải quyết định **trường hợp nào được xem là kết thúc đáp ứng đặc tả**.

### 9.1. Kết thúc bình thường và ngoại lệ

Xét chương trình:

~~~python
def reciprocal(x: float) -> float:
    return 1.0 / x
~~~

Với x=0.0, Python ném **ZeroDivisionError**, không trả giá trị. Nếu tiền điều kiện là x≠0 và đầu vào là số thực hữu hạn thích hợp, ta có thể phân tích kết quả theo miền ấy. Nếu đặc tả nói “với mọi số thực x, hàm trả một số thực 1/x”, thì yêu cầu **không thỏa** vì tại x=0 kết quả 1/x không xác định.

Một API có thể chọn đặc tả tổng quát khác: với x≠0 thì trả kết quả, với x=0 thì trả mã lỗi có cấu trúc. Khi đó, **hậu điều kiện** phải mô tả hai nhánh. Đây là cách biến “kết thúc bằng lỗi được dự kiến” thành một kết quả hợp lệ theo hợp đồng API, chứ không mặc nhiên gọi mọi ngoại lệ là đúng.

Ví dụ khái niệm:

~~~text
INPUT: số thực hữu hạn x

IF x == 0:
    RETURN Error("DIVISION_BY_ZERO")
ELSE:
    RETURN Ok(1 / x)
~~~

Để chứng minh đúng toàn phần, ta cần bảo đảm cả hai nhánh đều dừng, loại kết quả đúng với giá trị x và phép chia có ngữ nghĩa đã chọn. Với số thực dấu phẩy động, kết quả **xấp xỉ** theo chuẩn số học máy, không phải phép chia số thực chính xác toán học; hậu điều kiện cần tính đến điều đó nếu đây là yêu cầu của ứng dụng.

### 9.2. Tràn số và khác biệt kiểu dữ liệu

Xét vòng lặp cộng từ 1 tới n. Chứng minh dùng đẳng thức:

\[
total+i'= \frac{i(i+1)}2+(i+1).
\]

Trong số nguyên toán học, phép cộng không tràn. Nhưng với bộ đếm kiểu số nguyên 32 bit có giới hạn, tổng có thể vượt miền biểu diễn. Nếu phép tràn làm đổi giá trị, bất biến toán học có thể sai; nếu ngôn ngữ quy định tràn số nguyên có dấu là hành vi không xác định trong một số ngữ cảnh, thậm chí không có một phép chuyển xác định để áp dụng suy luận.

Có thể xử lý bằng các cách:

- **Giới hạn tiền điều kiện:** Chỉ nhận n sao cho giá trị trung gian và kết quả nằm trong miền biểu diễn.
- **Dùng kiểu rộng hơn:** Nhưng vẫn phải kiểm tra giá trị lớn nhất hợp lệ.
- **Dùng số nguyên tùy ý:** Đổi mô hình chi phí bộ nhớ và phép toán.
- **Phát hiện tràn:** Trả lỗi có kiểm soát thay vì tiếp tục với kết quả sai.

Bằng chứng toán học không sai; nó chỉ áp dụng trong **một mô hình khác** với mô hình thực thi có tràn số. Điều cần sửa là ánh xạ giữa đặc tả và chương trình.

### 9.3. Chương trình đã dừng nhưng hậu điều kiện không đúng

Một vòng lặp có thể dừng nhờ biến đếm nhưng cập nhật sai tổng:

~~~python
def wrong_sum(n: int) -> int:
    total = 0
    i = 0
    while i < n:
        i += 1
        total += i - 1  # Sai: cộng từ 0 tới n-1.
    return total


assert wrong_sum(4) == 6  # Yêu cầu tính 1+2+3+4 là 10.
~~~

Với n≥0, vòng lặp vẫn kết thúc sau n lượt, nên có tính dừng. Nhưng với n>1, kết quả khác tổng cần tính. Trong mô hình không xét ngoại lệ, chương trình **không thỏa độ đúng bộ phận** đối với hậu điều kiện đã cho vì tồn tại một thực thi kết thúc bình thường nhưng trả sai.

Dừng có thể chứng minh bằng một hàm giảm giống chương trình đúng. **Hàm giảm không chứng minh kết quả đúng**; nó chỉ chứng minh tiến triển tới kết thúc.

## 10. Chương trình phi tất định, đồng thời và giả định công bằng

Với chương trình tuần tự tất định, mỗi trạng thái ban đầu thường dẫn tới một vết thực thi. Nhưng ở hệ thống có nhiều luồng, lịch trình, I/O và sự kiện bên ngoài, có thể có **nhiều vết** từ cùng một trạng thái.

### 10.1. Kết thúc trên một vết chưa đủ

Giả sử hệ có trạng thái START và hai lựa chọn:

~~~text
                  -> DONE
START -> CHOOSE --
                  -> CHOOSE
~~~

Nếu từ CHOOSE có thể quay về CHOOSE mãi mãi, hệ có vết kết thúc ở DONE và vết vô hạn lặp tại CHOOSE. Khi yêu cầu “mọi thực thi đều kết thúc”, hệ **không thỏa tính kết thúc**, dù tồn tại một vết thành công.

Trong kiểm thử, chỉ quan sát một vết đi tới DONE không chứng minh tính kết thúc theo mọi lịch trình. Phải xác định rõ lượng từ:

- **May terminate:** tồn tại một vết kết thúc.
- **Must terminate:** mọi vết được xét đều kết thúc.

Độ đúng toàn phần theo nghĩa mạnh thường cần **must terminate**, không chỉ may terminate.

### 10.2. Fairness không được tự giả định

Xét hai tác vụ A và B sẵn sàng chạy. Nếu bộ lập lịch luôn chọn A và bỏ qua B, B có thể không bao giờ hoàn tất dù mỗi bước của B đều hợp lệ và nếu được chạy đủ số bước thì nó sẽ kết thúc.

Một chứng minh “B cuối cùng hoàn tất” có thể cần giả định:

> Nếu một hành động của B liên tục được phép thực hiện, cuối cùng bộ lập lịch sẽ chọn hành động ấy.

Đây là một dạng **công bằng yếu (weak fairness)**; các định nghĩa công bằng mạnh hơn hoặc khác nhau phụ thuộc mô hình. Phải nêu rõ loại công bằng và chứng minh hệ thống thực thi đáp ứng nó, thay vì dùng từ “công bằng” như một cam kết không điều kiện.

Một hệ có thể luôn **đảm bảo an toàn** nhưng không đảm bảo **tiến triển**: không sai trạng thái nhưng tác vụ nào đó không bao giờ hoàn tất. Điều này nối độ đúng bộ phận/tính kết thúc với sự khác biệt giữa **safety** và **liveness** trong hệ phân tán.

### 10.3. Deadlock và livelock

**Deadlock** là tình huống một số thành phần chờ nhau theo cách ngăn chúng tiến triển. **Livelock** là tình huống hệ liên tục thực hiện bước chuyển nhưng không tiến tới mục tiêu. Cả hai đều có thể làm thất bại yêu cầu “giao dịch cuối cùng hoàn tất”.

Ví dụ hai luồng giữ hai khóa theo thứ tự đối nghịch:

~~~text
Luồng A: giữ khóa X, chờ khóa Y
Luồng B: giữ khóa Y, chờ khóa X
~~~

Nếu mô hình cho phép hai luồng cùng đạt trạng thái trên và không có hành động nào giải phóng khóa, hệ bị bế tắc. Một chứng minh độ đúng toàn phần của giao dịch dưới mọi lịch trình cần loại trừ hoặc có cách xử lý trạng thái ấy.

Tuy nhiên, **một hệ thống đang chờ công việc mới không nhất thiết bị deadlock**. Máy chủ ở trạng thái IDLE thường là trạng thái hợp lệ. Đặc tả phải chỉ ra nghĩa của “tiến triển” đối với loại chương trình đang xét.

### 10.4. Timeout và giao dịch đã thực hiện

Giả sử một ứng dụng gửi yêu cầu chuyển tiền và đợi phản hồi. Sau 5 giây, ứng dụng hết timeout và trả lỗi. Có thể kết luận giao dịch ngân hàng chưa xảy ra không? **Không.** Yêu cầu có thể đã được xử lý nhưng phản hồi bị mất.

Vì vậy, “hàm mạng đã dừng do timeout” không bảo đảm tính đúng của giao dịch theo hậu điều kiện “chỉ chuyển tiền khi nhận thành công”. Thiết kế thực tế cần mô tả trạng thái **kết quả chưa xác định**, mã giao dịch duy nhất, cơ chế đối soát và tính idempotent phù hợp.

Việc chứng minh đúng toàn phần cho tác vụ phân tán cần nêu giả định môi trường: mạng có thể mất gói vô hạn hay không, máy chủ có luôn phản hồi không, thao tác retry có thể thực hiện lại bao nhiêu lần, và điều gì được bảo đảm trong trường hợp lỗi.

## 11. Tiền điều kiện yếu nhất và cách suy luận ngược

Có khi ta biết trước **hậu điều kiện Q** và muốn suy ra **tiền điều kiện nào đủ để chương trình đạt Q**. Phương pháp này liên quan đến **weakest precondition (wp)** và **weakest liberal precondition (wlp)**.

### 11.1. Hai toán tử có ý nghĩa khác nhau

Với chương trình C và hậu điều kiện Q:

- **wlp(C,Q):** Tập trạng thái bắt đầu sao cho **mọi thực thi kết thúc bình thường** đều thỏa Q. Nó gắn với độ đúng bộ phận; các vết không kết thúc có thể không phản bác wlp.
- **wp(C,Q):** Tập trạng thái bắt đầu bảo đảm **kết thúc theo ngữ nghĩa được yêu cầu** và Q đúng. Nó gắn với độ đúng toàn phần.

Trong những mô hình thông dụng không có lỗi bất thường:

\[
wp(C,Q)\Rightarrow wlp(C,Q).
\]

Vì wp yêu cầu thêm tính dừng, nên tập trạng thái thỏa wp thường là **tập con** của tập trạng thái thỏa wlp.

Ví dụ với chương trình **while true do skip**:

- wlp(C,Q) có thể là true, vì không có thực thi kết thúc bình thường nào làm Q sai.
- wp(C,Q) là false, vì không có trạng thái đầu vào nào khiến vòng lặp ấy kết thúc.

Điều này làm rõ bằng công thức vì sao độ đúng bộ phận **không đồng nghĩa** độ đúng toàn phần.

### 11.2. Tính tiền điều kiện yếu nhất cho phép gán

Giả sử yêu cầu hậu điều kiện x≥10 sau lệnh:

~~~text
x <- 2 * x + 1
~~~

Ta thế biểu thức vế phải vào Q:

\[
2x+1\geq10
\iff
x\geq4{,}5.
\]

Nếu x là số nguyên, tiền điều kiện tương đương \(x\geq5\). Trong mô hình phép gán luôn kết thúc và không tràn số, đó là tiền điều kiện yếu nhất bảo đảm hậu điều kiện. Nếu x là số nguyên cố định có thể tràn, công thức cần bổ sung điều kiện miền giá trị theo kiểu máy.

### 11.3. Lệnh nối tiếp: đi từ phải sang trái

Cho chương trình:

~~~text
x <- x + 2
x <- 3 * x
~~~

Cần hậu điều kiện x≥15. Bắt đầu từ lệnh thứ hai:

\[
wp(x:=3x,\ x\geq15)\equiv x\geq5.
\]

Sau đó đi qua lệnh thứ nhất:

\[
wp(x:=x+2,\ x\geq5)\equiv x\geq3.
\]

Vậy dưới số học không tràn và phép gán luôn dừng, tiền điều kiện x≥3 bảo đảm kết quả cuối x≥15. Đây là ứng dụng trực tiếp của quy tắc gán và nối tiếp.

### 11.4. Với vòng lặp, khó khăn nằm ở bất biến và tính dừng

Đối với lệnh while tổng quát, wp không thể luôn tính bằng một vài phép thế đơn giản. Ta thường phải tìm **bất biến** để chứng minh hậu điều kiện và **hàm giảm** để chứng minh kết thúc. Việc tìm bất biến hoặc hàm giảm cho một chương trình tùy ý có thể khó và không có thuật toán tổng quát luôn giải được cho mọi chương trình.

Cách suy luận ngược giúp thiết kế tiền điều kiện và kiểm tra từng câu lệnh, nhưng nó không thay thế nhu cầu hiểu cấu trúc vòng lặp và ngữ nghĩa của ngôn ngữ.

## 12. Giới hạn lý thuyết: bài toán dừng

Câu hỏi “chương trình có kết thúc không?” tưởng đơn giản, nhưng trong mô hình tính toán tổng quát nó có một giới hạn cơ bản: **không tồn tại thuật toán tổng quát luôn quyết định đúng tính dừng của mọi chương trình với mọi đầu vào**.

Đây là nội dung của **bài toán dừng (halting problem)**. Ta có thể phác họa ý tưởng phản chứng: giả sử tồn tại bộ quyết định H(P,x) luôn cho biết chương trình P có dừng trên đầu vào x không. Dùng H để xây dựng chương trình D khi nhận mã của chính nó sẽ **chạy mãi nếu H dự đoán dừng**, và **dừng nếu H dự đoán không dừng**. Cho D chạy trên chính mã của D dẫn tới mâu thuẫn. Vì vậy H tổng quát như giả định không thể tồn tại.

Điều này **không có nghĩa** không thể chứng minh tính dừng trong thực tế. Nhiều vòng lặp, đệ quy và thuật toán có các hàm giảm đơn giản cho phép chứng minh chặt chẽ. Những công cụ kiểm chứng tự động cũng có thể giải quyết **lớp chương trình giới hạn** hoặc tìm được bằng chứng cho nhiều chương trình cụ thể, nhưng không thể vừa luôn kết thúc vừa quyết định đúng tất cả trường hợp tổng quát.

Cần phân biệt:

- **Không chứng minh được bằng công cụ đang dùng:** Có thể do thiếu bất biến hoặc giới hạn công cụ.
- **Chưa biết chương trình có dừng không:** Chưa đủ bằng chứng.
- **Chứng minh chương trình không dừng:** Có bằng chứng về vết vô hạn hoặc chu trình liên tục được cho phép.
- **Bài toán dừng không quyết định được tổng quát:** Giới hạn toán học trên mọi chương trình, không phải kết luận về một hàm cụ thể.

### 12.1. Một vòng lặp không dừng có thể được chứng minh là không dừng

Xét:

~~~text
x <- 0
WHILE x >= 0 DO
    x <- x + 1
END WHILE
~~~

Trong **mô hình số nguyên toán học không giới hạn**, x luôn không âm và tăng 1; điều kiện luôn đúng nên vòng lặp vô hạn. Trong một ngôn ngữ có kiểu số nguyên hữu hạn, hành vi khi tràn có thể khác hoặc không được định nghĩa; không được áp dụng chứng minh trên \(\mathbb Z\) một cách mù quáng.

Ta có thể chứng minh một chương trình cụ thể không dừng, dù không có thuật toán tổng quát luôn trả lời chính xác cho mọi chương trình.

## 13. Kiểm thử, kiểm chứng và phạm vi của kết luận

**Kiểm thử (testing)** chạy chương trình với một tập đầu vào hữu hạn. Nó rất hữu ích để phát hiện lỗi và xác nhận hành vi cụ thể, nhưng tự thân không chứng minh đúng toàn phần trên miền đầu vào vô hạn.

**Chứng minh (proof)** suy luận từ đặc tả, ngữ nghĩa và các tiên đề để khẳng định một thuộc tính với mọi đầu vào trong phạm vi giả định. Chứng minh có thể chặt chẽ hơn kiểm thử, nhưng nếu đặc tả sai hoặc mô hình bỏ sót lỗi phần cứng, dữ liệu thay đổi đồng thời, tràn số và hành vi của thư viện thì kết luận có thể không áp dụng cho bản triển khai thực tế.

### 13.1. Kiểm thử theo hợp đồng

Có thể viết một chương trình tham chiếu để kiểm tra kết quả của thuật toán tính tổng:

~~~python
def reference_sum(n: int) -> int:
    return n * (n + 1) // 2


for n in range(0, 1000):
    assert sum_first_n(n) == reference_sum(n)
~~~

Kiểm thử trên 1.000 đầu vào giúp tăng độ tin cậy, nhưng không phải bằng chứng cho mọi n. Một lỗi chỉ xuất hiện ở n rất lớn hoặc khi tràn số sẽ không bị phát hiện bởi bộ thử này.

Cũng cần kiểm tra đầu vào không thuộc miền, ví dụ n<0, theo hợp đồng đã chọn. Với sum_first_n ở mục 5, chính sách là ném ValueError chứ không trả tổng.

### 13.2. Assert không tự động là một chứng minh

Một lệnh **assert** kiểm tra điều kiện tại thời điểm chương trình chạy. Nó có thể phát hiện bất biến sai ở trường hợp được quan sát, nhưng không thể đảm bảo bất biến luôn đúng trên **mọi** trạng thái có thể đạt tới chỉ vì kiểm tra không thất bại trong vài lần chạy.

Có thể dùng assert để hỗ trợ phát triển, ví dụ:

~~~python
def sum_with_checks(n: int) -> int:
    if n < 0:
        raise ValueError("n không âm")
    i = 0
    total = 0

    while i < n:
        assert 0 <= i <= n
        assert total == i * (i + 1) // 2
        i += 1
        total += i

    assert total == n * (n + 1) // 2
    return total
~~~

Những kiểm tra này phản ánh các mệnh đề trong chứng minh nhưng chỉ có ý nghĩa khi được thực thi. Trong Python, assert có thể bị vô hiệu hóa ở một số chế độ tối ưu hóa, vì vậy không dùng assert làm kiểm tra bảo mật hoặc xác thực đầu vào bắt buộc của ứng dụng.

### 13.3. Ba mức bằng chứng thường kết hợp

| Cách làm | Đóng góp | Hạn chế |
| --- | --- | --- |
| Ví dụ tính tay và vết thực thi | Giúp hiểu thuật toán, tìm lỗi điều kiện biên | Chỉ xét số trường hợp ít |
| Kiểm thử tự động theo thuộc tính | Khám phá nhiều đầu vào, giảm lỗi hồi quy | Không bao phủ tất cả trạng thái một cách mặc định |
| Chứng minh bất biến + hàm giảm | Bằng chứng tổng quát theo mô hình và tiền điều kiện | Phụ thuộc sự đúng của mô hình, giả định và chứng minh |
| Kiểm chứng mô hình hữu hạn | Khám phá tất cả trạng thái trong mô hình hữu hạn đã xác định | Có thể bùng nổ trạng thái; mô hình có thể không đầy đủ |
| Static analysis / formal verification | Có thể kiểm tra ràng buộc và tìm phản ví dụ tự động | Có thể không kết luận được hoặc yêu cầu chú giải thêm |

Bằng chứng tốt nhất thường kết hợp **đặc tả rõ ràng, chứng minh ở mức thuật toán và kiểm thử trên hiện thực**, thay vì chọn một phương pháp duy nhất rồi coi nó là tuyệt đối.

## 14. Liên hệ với các hệ thống thực tế

Trong môn nền tảng thuật toán, tính dừng thường được xét ở vòng lặp và đệ quy. Nhưng khi chuyển sang phần mềm thật, kết quả còn phụ thuộc hệ điều hành, mạng, cơ sở dữ liệu và nhiều thành phần ngoài mã nguồn. Cần xác định đâu là **phần thuật toán kiểm soát được** và đâu là **giả định về môi trường**.

### 14.1. Đọc dữ liệu từ tệp: hết tệp hay đợi vô hạn?

Một chương trình đọc dữ liệu từ tệp hữu hạn có thể kết thúc khi gặp EOF nếu mỗi lần đọc tiến lên và không phát sinh lỗi không xử lý. Trong khi đó, chương trình đọc liên tục từ một socket có thể phải đợi đầu vào không giới hạn:

~~~text
OPEN CONNECTION
WHILE không có thông điệp kết thúc DO
    RECEIVE NEXT MESSAGE
    PROCESS MESSAGE
END WHILE
~~~

Không thể chứng minh vòng lặp này kết thúc nếu **không có cam kết** rằng thông điệp kết thúc sẽ tới. Thậm chí, một lệnh RECEIVE có thể bị chặn lâu dài nếu không có timeout và kênh không đóng.

Muốn lập một hợp đồng có tính kết thúc cho một lần xử lý, có thể xác định:

- Giới hạn kích thước thông điệp và số lần đọc.
- Timeout của thao tác chờ, cùng ý nghĩa của kết quả timeout.
- Cơ chế hủy hoặc đóng kết nối khi không đáp ứng điều kiện.
- Bảo đảm từ runtime hoặc API về việc thao tác chờ có thực sự trả về khi timeout hay không.

Tuy nhiên, timeout chỉ đảm bảo một **cơ chế kết thúc ở phía gọi** theo điều kiện được cung cấp; nó không tự chứng minh rằng bên kia chưa thực hiện tác vụ. Với giao thức phân tán, kết thúc của lời gọi và tính đúng của tác vụ cần được đặc tả riêng.

### 14.2. Giao dịch cơ sở dữ liệu: hoàn tất và giữ bất biến

Giả sử có một nghiệp vụ chuyển một lượng tiền dương \(d\) giữa hai tài khoản, với tiền điều kiện số dư nguồn ít nhất bằng d. Một bất biến nghiệp vụ có thể là:

\[
balance_A+balance_B = \text{hằng số}
\]

trong các trạng thái được quan sát sau khi giao dịch hoàn tất, nếu mô hình không xét phí hay nguồn tiền bên ngoài.

Nếu chương trình cập nhật A rồi thất bại trước khi cập nhật B, tổng có thể thay đổi và không bảo toàn bất biến. Cơ chế **giao dịch nguyên tử** được thiết kế để chỉ cho phép các thay đổi liên quan được xác nhận cùng nhau hoặc hoàn tác theo ngữ nghĩa DB.

Cần phân biệt:

- **Độ đúng bộ phận:** Nếu giao dịch được xác nhận thành công, số dư cuối phải phù hợp với tiền điều kiện và quy tắc chuyển tiền.
- **Tính kết thúc:** Một yêu cầu giao dịch có được bảo đảm trả kết quả trong điều kiện nào, khi khóa có thể bị chờ và cơ sở dữ liệu có thể mất kết nối?
- **Độ đúng toàn phần theo hợp đồng ứng dụng:** Với các giả định tài nguyên và môi trường đã nêu, mỗi yêu cầu cuối cùng trả một kết quả được phép như Success hoặc một Error xác định, và mọi thay đổi bền vững thỏa bất biến.

Một giao dịch trả lỗi có thể là kết quả **hợp lệ** nếu hợp đồng cho phép, nhưng không có nghĩa lệnh chuyển tiền đã “thành công”. Việc đặt tên trạng thái và hậu điều kiện phải rõ ràng để tránh nhầm lẫn.

### 14.3. Đa luồng: mỗi luồng dừng chưa chắc toàn hệ tiến triển

Trong hệ thống đồng thời, hai thao tác đơn lẻ đều hữu hạn nhưng có thể chờ nhau vô hạn qua khóa hoặc hàng đợi. Ví dụ A đợi tín hiệu của B, còn B đợi tín hiệu của A. Nếu cả hai đều đang đợi và không có tác nhân khác phát tín hiệu, không có bước tiến triển nào.

Chứng minh “mỗi phần thân vòng lặp chứa hữu hạn lệnh” không đủ để chứng minh hai luồng hoàn thành. Cần xác định lịch trình, phụ thuộc tài nguyên, thời gian chờ, điều kiện đánh thức và cơ chế hủy.

### 14.4. Tối ưu hóa có thể thay đổi bằng chứng

Một thuật toán có thể được tối ưu bằng cách thay cấu trúc dữ liệu, bỏ kiểm tra, dùng bộ nhớ đệm hoặc chạy song song. Nếu những thay đổi chỉ cải thiện thời gian nhưng giữ nguyên tiền điều kiện, hậu điều kiện và ngữ nghĩa quan sát được, chương trình vẫn đáp ứng đặc tả. Nhưng không được tự suy rằng mọi tối ưu đều bảo toàn đúng đắn.

Ví dụ, chuyển vòng lặp cộng số thực sang thực hiện song song có thể làm thay đổi **thứ tự cộng**. Phép cộng dấu phẩy động không có tính kết hợp tuyệt đối theo cách số thực toán học, nên kết quả bit có thể khác. Nếu hậu điều kiện đòi hỏi kết quả chính xác đến từng bit, các chiến lược cộng khác nhau có thể không tương đương. Một đặc tả dung sai sai số có thể phù hợp hơn, tùy bài toán.

## 15. Quy trình thực hành chứng minh đúng toàn phần

Khi gặp một bài toán mới, nên làm theo trình tự có thể kiểm tra:

1. **Phát biểu tập đầu vào.** Ghi rõ kiểu, miền giá trị, tính sắp xếp, dữ liệu có thể thay đổi đồng thời hay không.
2. **Phát biểu hậu điều kiện.** Nêu đầu ra đúng và các bất biến của bộ nhớ, dữ liệu hoặc đối tượng. Phân biệt kết quả thành công với kết quả lỗi theo chính sách.
3. **Chọn ngữ nghĩa thực thi.** Một bước gồm những gì? Số nguyên có tràn không? Phép đọc có thể chờ không? Có bao nhiêu lịch trình?
4. **Nhận dạng điểm lặp hoặc đệ quy.** Xác định nơi cần bất biến và nơi cần lập luận giảm.
5. **Tìm bất biến.** Nó phải đúng lúc bắt đầu, được mỗi lượt bảo toàn, và đủ mạnh để suy ra hậu điều kiện khi thoát.
6. **Chứng minh độ đúng bộ phận.** Viết tách ba bước khởi tạo, bảo toàn và kết luận, không chỉ chạy thử vài số.
7. **Tìm hàm giảm.** Chọn số lượng công việc còn lại, kích thước đầu vào, cặp thứ tự từ điển hoặc một độ đo trên tập có thứ tự tốt.
8. **Chứng minh tính dừng.** Chỉ rõ độ đo luôn ở miền bị chặn dưới và giảm nghiêm ngặt trên **mọi nhánh** có thể tiếp tục; kiểm tra thân vòng hoặc lời gọi con hoàn tất.
9. **Xử lý trạng thái lỗi và môi trường.** Nếu có ngoại lệ, timeout, tràn số hoặc hủy, mở rộng hậu điều kiện hoặc thu hẹp miền đầu vào theo hợp đồng.
10. **Kết hợp hai kết quả.** Kết luận đúng toàn phần **chỉ** khi cả phần đúng kết quả và phần dừng đều đã có bằng chứng dưới cùng tập giả định.
11. **Kiểm tra bản hiện thực.** Dùng ca biên, test tự động, phân tích kiểu số, dữ liệu lớn, lịch trình cạnh tranh và đọc lại cấu trúc điều kiện.
12. **Ghi giới hạn của kết luận.** Ví dụ “đúng trên số nguyên toán học”, “đúng cho n≤N để tránh tràn”, hoặc “đáp ứng trong thời hạn nếu dịch vụ ngoài phản hồi theo giả định”.

### 15.1. Mẫu báo cáo chứng minh ngắn

~~~text
Bài toán:
    Mô tả kết quả mong muốn.

Tiền điều kiện P:
    Các điều kiện về đầu vào, bộ nhớ và môi trường.

Hậu điều kiện Q:
    Khi kết thúc hợp lệ, các thuộc tính phải đúng.

Bất biến vòng lặp I:
    Mệnh đề được duy trì tại điểm kiểm tra của vòng lặp.

Chứng minh I:
    (1) P => I lúc bắt đầu.
    (2) I và điều kiện lặp => sau thân vòng vẫn I.
    (3) I và phủ định điều kiện lặp => Q.

Hàm biến thiên V:
    Một giá trị trên trạng thái thuộc tập có thứ tự tốt.

Chứng minh dừng:
    (1) V hợp lệ/bị chặn dưới trong khi vòng lặp chạy.
    (2) V giảm nghiêm ngặt sau mọi lần lặp.
    (3) Thân vòng và các thao tác liên quan hoàn thành.

Kết luận:
    Độ đúng bộ phận: ...
    Tính kết thúc: ...
    Độ đúng toàn phần: ... trên miền P và giả định đã nêu.

Rủi ro triển khai:
    Tràn số, ngoại lệ, bộ nhớ, đồng thời, I/O, timeout...
~~~

## 16. Những ngộ nhận thường gặp

| Khẳng định sai hoặc thiếu | Vấn đề | Cách suy luận đúng |
| --- | --- | --- |
| “Chạy thử nhiều lần đúng thì chương trình đúng toàn phần” | Không bao phủ mọi đầu vào/lịch trình | Kết hợp kiểm thử với chứng minh tổng quát |
| “Bộ ba Hoare luôn bảo đảm dừng” | Ký pháp bộ phận không bao hàm kết thúc | Thêm hàm giảm hoặc quy tắc tổng phần |
| “Nếu chương trình không dừng, hậu điều kiện bị vi phạm” | Theo độ đúng bộ phận, hậu điều kiện chỉ xét khi kết thúc bình thường | Tách nghĩa bộ phận và toàn phần |
| “Có bất biến nghĩa là vòng lặp dừng” | Bất biến có thể đúng mãi trong vòng lặp vô hạn | Cần chứng minh hàm giảm |
| “Biến giảm mỗi lượt là đủ” | Có thể giảm mãi qua số nguyên âm | Chỉ rõ miền có thứ tự tốt/bị chặn dưới |
| “Một nhánh làm độ đo giảm là đủ” | Nhánh khác có thể lặp mãi | Chứng minh trên mọi chuyển được phép |
| “Trả ngoại lệ tức đã hoàn thành đúng” | Ngoại lệ có thể nằm ngoài hậu điều kiện | Định nghĩa rõ kết quả hợp lệ và chính sách lỗi |
| “Luôn dừng nghĩa là luôn đúng” | Chương trình dừng có thể trả sai | Kiểm tra hậu điều kiện bằng bất biến |
| “Thấy một vết kết thúc nghĩa là mọi vết kết thúc” | Hệ phi tất định có thể có vết vô hạn | Phân biệt may/must terminate |
| “Có timeout thì giao dịch chắc chắn thất bại” | Kết quả phía máy chủ có thể chưa rõ | Thiết kế idempotency, đối soát và trạng thái chưa xác định |
| “Chứng minh theo số nguyên toán học áp dụng ngay cho int của máy” | Tràn số và định dạng số có thể đổi ngữ nghĩa | Bổ sung ràng buộc kiểu và miền giá trị |
| “Không có thuật toán giải bài toán dừng nên không chứng minh được vòng lặp nào” | Nhầm giới hạn tổng quát với trường hợp cụ thể | Dùng quy nạp, bất biến và hàm giảm cho bài toán có cấu trúc |

## 17. Bài tập luyện tập và hướng giải

### Bài tập 1 — Phân biệt ba thuộc tính

Xét ba hàm giả mã trên đầu vào \(n\in\mathbb N_0\), hậu điều kiện là “trả \(n+1\)”:

~~~text
A: RETURN n + 1

B: RETURN n + 2

C: WHILE true DO SKIP END WHILE
~~~

Hãy xác định với từng hàm: có độ đúng bộ phận không, có tính kết thúc không, có độ đúng toàn phần không?

**Hướng giải:**

- **A:** Đúng bộ phận, kết thúc và đúng toàn phần theo mô hình phép cộng không tràn.
- **B:** Có kết thúc nhưng sai hậu điều kiện, nên không đúng bộ phận và không đúng toàn phần.
- **C:** Không kết thúc. Theo ngữ nghĩa độ đúng bộ phận chỉ xét các lần kết thúc bình thường, C thỏa điều kiện một cách hiển nhiên vì không có trạng thái cuối; nhưng không đúng toàn phần.

Lưu ý không được suy rằng C “giải được bài toán”; nó không trả kết quả.

### Bài tập 2 — Bất biến cho phép nhân bằng cộng lặp

Muốn tính tích \(a\cdot b\) với a,b là số nguyên không âm:

~~~text
result <- 0
i <- 0
WHILE i < b DO
    result <- result + a
    i <- i + 1
END WHILE
RETURN result
~~~

Hãy tìm bất biến, hàm giảm và hậu điều kiện.

**Gợi ý:** Bất biến \(0\leq i\leq b\) và \(result=a\,i\). Khởi tạo đúng vì i=0, result=0. Mỗi lượt tăng i và cộng a vào result nên quan hệ giữ nguyên. Khi thoát i=b, trả \(a b\). Hàm giảm \(V=b-i\) không âm và giảm 1; chương trình đúng toàn phần theo số học nguyên không tràn.

### Bài tập 3 — Sai vì thiếu tính dừng

Một phiên bản tìm kiếm nhị phân gán **lo=mid** khi \(A[mid]<x\) và **hi=mid** ở nhánh còn lại. Hãy tìm dữ liệu khiến nó lặp mãi và giải thích bằng hàm biến thiên.

**Đáp án:** A=[2], x=3. Khởi đầu lo=0, hi=1, mid=0; vì 2<3 nên lo vẫn 0. \(V=hi-lo=1\) không giảm, trạng thái lặp mãi. Cần gán **lo=mid+1** ở nhánh này.

### Bài tập 4 — Chứng minh Euclid

Với đầu vào a=1071, b=462, liệt kê các cặp \((a,b)\) của thuật toán Euclid và giải thích hai bằng chứng độc lập.

**Đáp án:**

\[
(1071,462)\to(462,147)\to(147,21)\to(21,0).
\]

**Độ đúng bộ phận:** \(\gcd(a,b)\) được bảo toàn qua quy tắc \((a,b)\to(b,a\bmod b)\). **Tính kết thúc:** số b dương giảm xuống phần dư không âm nhỏ hơn b. Kết quả cuối là 21.

### Bài tập 5 — Không kết thúc dù một biến luôn giảm

Xét:

~~~text
x <- 0
WHILE true DO
    x <- x - 2
END WHILE
~~~

Tại sao x không phải hàm biến thiên chứng minh được tính dừng?

**Đáp án:** x giảm nghiêm ngặt nhưng có thể nhận các giá trị 0,-2,-4,... và không bị chặn dưới. Điều kiện vòng lặp luôn true; chương trình không dừng trong mô hình số nguyên không giới hạn.

### Bài tập 6 — Lập hợp đồng cho phép chia

Thiết kế hàm chia hai số nguyên a,b, trả **Ok(q)** nếu b khác 0 và phép chia theo chính sách số học đã chọn được xác định, trả **Error(DIV_ZERO)** nếu b=0. Nêu tiền điều kiện và hậu điều kiện để có thể chứng minh đúng toàn phần.

**Gợi ý:** Cần chọn chính xác phép chia là **chia lấy phần nguyên**, **chia số thực**, hay **chia hữu tỉ**. Với chia số nguyên, phải quy định cách làm tròn, độ chính xác, tràn số và lỗi trường hợp biên. Tiền điều kiện có thể giới hạn a,b vào miền biểu diễn an toàn; hậu điều kiện là một kiểu kết quả có hai trường hợp. Chứng minh cả hai nhánh đều hữu hạn và trả đúng dạng theo điều kiện.

### Bài tập 7 — Lập lịch phi tất định

Một tác vụ có thể hoàn tất trong 3 bước CPU nếu được chạy liên tục. Bộ lập lịch có thể không bao giờ chọn nó dù nó luôn ở trạng thái READY. Có thể kết luận tác vụ “luôn hoàn tất” từ việc chỉ có 3 bước CPU không?

**Đáp án:** Không. Phải có giả định tiến triển của bộ lập lịch, ví dụ một dạng fairness bảo đảm tác vụ đang liên tục sẵn sàng cuối cùng sẽ được chạy đủ lần; nếu không, có thể có vết vô hạn trong đó tác vụ bị bỏ đói.

### Bài tập 8 — Chứng minh một thuật toán duyệt mảng

Cho mảng không rỗng A gồm n số nguyên, chương trình:

~~~python
def minimum(a: list[int]) -> int:
    if not a:
        raise ValueError("Yêu cầu mảng không rỗng")
    best = a[0]
    i = 1

    while i < len(a):
        if a[i] < best:
            best = a[i]
        i += 1

    return best
~~~

Chỉ ra tiền điều kiện, hậu điều kiện, bất biến và hàm giảm.

**Đáp án gợi ý:**

- Tiền điều kiện: n≥1, các phần tử là số nguyên so sánh được, mảng không thay đổi trong quá trình duyệt.
- Hậu điều kiện: kết quả bằng \(\min\{A[0],\ldots,A[n-1]\}\).
- Bất biến: \(1\leq i\leq n\) và **best là giá trị nhỏ nhất của đoạn A[0:i]**.
- Khởi tạo: i=1, best=A[0] nên đúng.
- Bảo toàn: phần tử mới A[i] có thể nhỏ hơn best, khi đó cập nhật; sau đó i tăng 1, nên best là min của đoạn dài hơn.
- Thoát: i=n, best là min toàn mảng.
- Hàm giảm: \(V=n-i\geq0\), giảm 1 sau mỗi lượt; vòng lặp dừng.

Đây là một bằng chứng đúng toàn phần cho thuật toán duyệt tìm min theo mô hình số nguyên toán học và truy cập danh sách hợp lệ.

## 18. Tổng kết

Một chương trình có thể **đúng khi dừng nhưng không bao giờ dừng**; hoặc **luôn dừng nhưng trả kết quả sai**. Vì vậy:

\[
\boxed{\text{Độ đúng toàn phần}
=\text{Độ đúng bộ phận}+\text{Tính kết thúc hợp lệ}.}
\]

Bộ ba Hoare, bất biến và quy tắc chứng minh giúp xác lập rằng **khi chương trình hoàn tất thì kết quả thỏa đặc tả**. Hàm biến thiên trên một tập có thứ tự tốt giúp chứng minh vòng lặp hoặc đệ quy **không thể tiếp tục mãi**. Hai phần phải được chứng minh dưới cùng tiền điều kiện và mô hình thực thi.

Đối với chương trình thật, điều cần làm thêm là kiểm tra giới hạn kiểu số, lỗi ngoại lệ, tài nguyên, đa luồng, I/O và giả định môi trường. Một bằng chứng đúng trên số nguyên vô hạn không thay thế kiểm thử tràn số; một timeout của lời gọi mạng không tự quyết định trạng thái của giao dịch phía xa; một vết kết thúc thành công không chứng minh mọi lịch trình đều hoàn tất.

**Thói quen nên hình thành:** mỗi khi viết vòng lặp, đệ quy hoặc giao thức, hãy đặt hai câu hỏi riêng: **“Nếu hoàn thành, tại sao kết quả đúng?”** và **“Vì sao việc hoàn thành được bảo đảm?”** Trả lời có căn cứ cho cả hai là nền tảng để xây dựng thuật toán và hệ thống máy tính đáng tin cậy.