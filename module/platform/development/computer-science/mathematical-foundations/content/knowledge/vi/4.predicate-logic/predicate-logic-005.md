# Phủ định phát biểu có lượng từ

Trong logic vị từ, một phát biểu không chỉ nói đối tượng có tính chất gì mà còn nói tính chất đó đúng với **bao nhiêu đối tượng trong một miền**. Vì vậy, phủ định một phát biểu có lượng từ đòi hỏi thay đổi cả lượng từ lẫn điều kiện bên trong.

Ví dụ, phủ định của “Mọi đầu vào hợp lệ đều được xử lý thành công” là “Có ít nhất một đầu vào hợp lệ không được xử lý thành công”. Chỉ một trường hợp thất bại đã đủ bác bỏ lời khẳng định ban đầu; không cần mọi đầu vào đều thất bại.

Bài học này thuộc chương **Logic vị từ** trong nền tảng toán học cho khoa học máy tính. Việc đưa phủ định về dạng rõ ràng giúp diễn đạt yêu cầu phần mềm, tìm phản ví dụ, thiết kế kiểm thử và đọc lập luận về tính đúng đắn của thuật toán.

## 1. Miền xét, vị từ và hai lượng từ

Cho miền đối tượng \(D\) và vị từ \(P(x)\), nghĩa là một điều kiện có giá trị đúng hoặc sai khi thay \(x\) bằng một phần tử của \(D\).

- \(\forall x\in D,\ P(x)\): với mọi phần tử \(x\) của \(D\), điều kiện \(P(x)\) đúng.
- \(\exists x\in D,\ P(x)\): tồn tại ít nhất một phần tử \(x\) của \(D\) làm \(P(x)\) đúng.
- \(\neg A\): phát biểu \(A\) không đúng.

Lượng từ tồn tại \(\exists\) chỉ đòi hỏi **ít nhất một**, không mặc nhiên đòi hỏi duy nhất một đối tượng.

Ví dụ, xét miền \(D=\{2,4,7\}\) và \(P(x)\) là “\(x\) là số chẵn”:

\[
\forall x\in D,\ P(x)
\]

là sai vì \(7\) không chẵn. Ngược lại,

\[
\exists x\in D,\ P(x)
\]

là đúng vì có thể chọn \(x=2\) hoặc \(x=4\).

**Miền xét phải được giữ nguyên khi phủ định.** Phủ định của một khẳng định về mọi số nguyên không được tự ý chuyển thành khẳng định về mọi số thực, và phủ định của một yêu cầu về các tài khoản đang hoạt động không được tự ý mở rộng sang mọi tài khoản.

## 2. Hai quy tắc phủ định cơ bản

### 2.1. Phủ định của “mọi” là “tồn tại một trường hợp không”

\[
\boxed{\neg(\forall x\in D,\ P(x))
\ \equiv\ \exists x\in D,\ \neg P(x)}
\]

Phát biểu bên trái nói rằng \(P\) không đúng cho toàn bộ miền. Điều đó có nghĩa là có ít nhất một phần tử làm \(P\) sai.

Ví dụ:

> Mọi tệp trong thư mục đều đã được sao lưu.

Phủ định:

> Có ít nhất một tệp trong thư mục chưa được sao lưu.

Câu “Mọi tệp trong thư mục đều chưa được sao lưu” mạnh hơn mức cần thiết và không phải phủ định của câu ban đầu. Một thư mục có chín tệp đã sao lưu và một tệp chưa sao lưu đã đủ khiến câu ban đầu sai.

### 2.2. Phủ định của “tồn tại” là “mọi trường hợp đều không”

\[
\boxed{\neg(\exists x\in D,\ P(x))
\ \equiv\ \forall x\in D,\ \neg P(x)}
\]

Nếu không có phần tử nào thỏa \(P\), thì mọi phần tử của miền đều không thỏa \(P\).

Ví dụ:

> Có một bản ghi trong bảng mang mã khách hàng `C17`.

Phủ định:

> Mọi bản ghi trong bảng đều không mang mã khách hàng `C17`.

Có thể diễn đạt tự nhiên hơn: “Không có bản ghi nào trong bảng mang mã khách hàng `C17`”.

### 2.3. Bảng ghi nhớ

| Phát biểu ban đầu | Phủ định tương đương |
|---|---|
| Mọi \(x\) đều có tính chất \(P\) | Có ít nhất một \(x\) không có tính chất \(P\) |
| Có ít nhất một \(x\) có tính chất \(P\) | Mọi \(x\) đều không có tính chất \(P\) |
| Không có \(x\) nào có tính chất \(P\) | Có ít nhất một \(x\) có tính chất \(P\) |
| Không phải mọi \(x\) đều có tính chất \(P\) | Mọi \(x\) đều có tính chất \(P\) |

Hai hàng cuối là phủ định của những câu vốn đã chứa ý phủ định. Chúng sử dụng thêm quy tắc phủ định kép \(\neg\neg A\equiv A\).

Đây là các tương đương trong **logic cổ điển**. Khi làm bài trong phạm vi này, ta có thể chuyển qua lại giữa hai vế.

## 3. Vì sao các quy tắc hợp lý?

Nếu miền hữu hạn \(D=\{a,b,c\}\), câu “mọi phần tử thỏa \(P\)” tương đương với một phép hội:

\[
\forall x\in D,\ P(x)
\ \equiv\ P(a)\land P(b)\land P(c).
\]

Dùng định luật De Morgan:

\[
\begin{aligned}
\neg(P(a)\land P(b)\land P(c))
&\equiv \neg P(a)\lor\neg P(b)\lor\neg P(c)\\
&\equiv \exists x\in D,\ \neg P(x).
\end{aligned}
\]

Tương tự, “có ít nhất một phần tử thỏa \(P\)” tương đương với một phép tuyển:

\[
\begin{aligned}
\neg(\exists x\in D,\ P(x))
&\equiv \neg(P(a)\lor P(b)\lor P(c))\\
&\equiv \neg P(a)\land\neg P(b)\land\neg P(c)\\
&\equiv \forall x\in D,\ \neg P(x).
\end{aligned}
\]

Cách khai triển này giúp hiểu trực giác đối với miền hữu hạn. Hai quy tắc phủ định lượng từ vẫn áp dụng cho miền vô hạn theo ngữ nghĩa của lượng từ; không cần và cũng không thể liệt kê toàn bộ một miền vô hạn để sử dụng chúng.

## 4. Phủ định điều kiện bên trong

Đổi lượng từ chỉ là một phần công việc. Dấu phủ định còn phải tác động đúng đến vị từ trong phạm vi của nó.

### 4.1. Điều kiện so sánh

Với các giá trị trong một tập có thứ tự toàn phần thông thường như số nguyên hoặc số thực:

| Điều kiện | Phủ định |
|---|---|
| \(a=b\) | \(a\ne b\) |
| \(a\ne b\) | \(a=b\) |
| \(a<b\) | \(a\ge b\) |
| \(a\le b\) | \(a>b\) |
| \(a>b\) | \(a\le b\) |
| \(a\ge b\) | \(a<b\) |

Ví dụ, trên miền số nguyên:

\[
\neg(\forall n\in\mathbb Z,\ n^2>n)
\equiv
\exists n\in\mathbb Z,\ n^2\le n.
\]

Chọn \(n=0\) là một phản ví dụ cho câu ban đầu. Không cần tìm mọi số nguyên làm bất đẳng thức sai để bác bỏ một khẳng định phổ quát.

Khi dịch sang chương trình, cần kiểm tra kiểu dữ liệu và quy tắc so sánh của ngôn ngữ. Chẳng hạn, các phép so sánh với giá trị dấu phẩy động `NaN` không tuân theo trực giác của thứ tự trên số thực: `!(x > 0.0)` và `x <= 0.0` khác nhau khi `x` là `NaN`. Với số nguyên trong các ví dụ Java của bài này, vấn đề đó không phát sinh.

### 4.2. Điều kiện ghép bằng “và”, “hoặc”

Dùng các quy tắc:

\[
\neg(A\land B)\equiv\neg A\lor\neg B,
\qquad
\neg(A\lor B)\equiv\neg A\land\neg B.
\]

Ví dụ:

\[
\begin{aligned}
&\neg\bigl(\forall x\in D,\ P(x)\land Q(x)\bigr)\\
&\quad\equiv \exists x\in D,\ \neg(P(x)\land Q(x))\\
&\quad\equiv \exists x\in D,\ \neg P(x)\lor\neg Q(x).
\end{aligned}
\]

“Mọi mật khẩu đều đủ dài và có ký tự số” bị phủ định bởi việc có ít nhất một mật khẩu thiếu một trong hai điều kiện. Không cần mật khẩu đó đồng thời thiếu cả hai.

Ví dụ khác:

\[
\neg\bigl(\exists x\in D,\ P(x)\lor Q(x)\bigr)
\equiv
\forall x\in D,\ \neg P(x)\land\neg Q(x).
\]

“Không có phần tử nào thỏa \(P\) hoặc \(Q\)” đòi hỏi mọi phần tử đều không thỏa cả \(P\) lẫn \(Q\).

### 4.3. Điều kiện dạng kéo theo

Phủ định của một phép kéo theo là:

\[
\neg(A\rightarrow B)\equiv A\land\neg B.
\]

Một quy tắc “Nếu \(A\) thì \(B\)” bị vi phạm khi \(A\) thực sự xảy ra nhưng \(B\) không xảy ra.

Giả sử miền là tất cả yêu cầu gửi đến hệ thống:

- \(Valid(r)\): yêu cầu \(r\) hợp lệ.
- \(Accepted(r)\): yêu cầu \(r\) được chấp nhận.

Yêu cầu nghiệp vụ:

\[
\forall r,\ Valid(r)\rightarrow Accepted(r).
\]

Phủ định:

\[
\begin{aligned}
&\neg\bigl(\forall r,\ Valid(r)\rightarrow Accepted(r)\bigr)\\
&\quad\equiv \exists r,\ \neg(Valid(r)\rightarrow Accepted(r))\\
&\quad\equiv \exists r,\ Valid(r)\land\neg Accepted(r).
\end{aligned}
\]

Nói bằng lời: “Có ít nhất một yêu cầu hợp lệ bị từ chối”. Một yêu cầu không hợp lệ bị từ chối không phải phản ví dụ cho quy tắc này.

## 5. Lượng từ có điều kiện và miền bị giới hạn

Câu “Mọi sinh viên đã đăng ký đều có tài khoản” có thể được viết theo hai cách.

Nếu \(R\) là tập sinh viên đã đăng ký:

\[
\forall s\in R,\ HasAccount(s).
\]

Nếu miền rộng hơn là tất cả sinh viên và \(Registered(s)\) biểu thị việc đã đăng ký:

\[
\forall s,\ Registered(s)\rightarrow HasAccount(s).
\]

Cả hai cách đều có phủ định:

> Có một sinh viên đã đăng ký nhưng chưa có tài khoản.

Công thức tương ứng là:

\[
\exists s\in R,\ \neg HasAccount(s)
\]

hoặc:

\[
\exists s,\ Registered(s)\land\neg HasAccount(s).
\]

Các quy ước mở rộng miền cần nhớ là:

\[
\forall x\in S,\ P(x)
\quad\text{viết thành}\quad
\forall x,\ x\in S\rightarrow P(x),
\]

\[
\exists x\in S,\ P(x)
\quad\text{viết thành}\quad
\exists x,\ x\in S\land P(x).
\]

Ở vế phải, lượng từ chạy trên một miền rộng hơn có chứa \(S\). Điều kiện thuộc \(S\) đóng vai trò giới hạn đối tượng thực sự được xét.

Không dùng phép hội thay cho kéo theo trong công thức phổ quát trên miền rộng hơn. Câu \(\forall x,\ x\in S\land P(x)\) còn khẳng định rằng mọi đối tượng của toàn bộ miền đều thuộc \(S\), thường khác hẳn ý định ban đầu.

Ngược lại, không dùng kéo theo thay cho phép hội khi viết lượng từ tồn tại bị giới hạn. Công thức \(\exists x,\ x\in S\rightarrow P(x)\) có thể đúng chỉ vì tìm được một đối tượng nằm ngoài \(S\), bởi tiền đề khi đó sai.

## 6. Phủ định nhiều lượng từ lồng nhau

Khi có nhiều lượng từ, đưa dấu phủ định từ ngoài vào trong từng lớp:

1. Gặp \(\forall\), đổi thành \(\exists\).
2. Gặp \(\exists\), đổi thành \(\forall\).
3. Giữ nguyên thứ tự biến và miền của từng biến.
4. Khi đến điều kiện cuối, phủ định điều kiện đó bằng các quy tắc logic thích hợp.

**Đổi loại lượng từ không có nghĩa là đổi thứ tự lượng từ.**

### 6.1. “Mỗi người có một lựa chọn”

Cho \(S\) là tập sinh viên, \(C\) là tập khóa học và \(Enrolled(s,c)\) nghĩa là sinh viên \(s\) đã ghi danh khóa \(c\).

Phát biểu:

\[
\forall s\in S,\ \exists c\in C,\ Enrolled(s,c).
\]

Nghĩa là “Mỗi sinh viên đều đã ghi danh ít nhất một khóa học”. Khóa học có thể khác nhau tùy sinh viên.

Phủ định từng bước:

\[
\begin{aligned}
&\neg\bigl(\forall s\in S,\ \exists c\in C,\ Enrolled(s,c)\bigr)\\
&\quad\equiv \exists s\in S,\ \neg\bigl(\exists c\in C,\ Enrolled(s,c)\bigr)\\
&\quad\equiv \exists s\in S,\ \forall c\in C,\ \neg Enrolled(s,c).
\end{aligned}
\]

Kết quả: “Có ít nhất một sinh viên chưa ghi danh bất kỳ khóa học nào”.

Công thức \(\forall c\in C,\ \exists s\in S,\ \neg Enrolled(s,c)\) lại nói “Mỗi khóa học đều có một sinh viên chưa ghi danh”. Đây không phải phủ định cần tìm: từng khóa có thể thiếu một số sinh viên trong khi tất cả sinh viên vẫn có khóa để học.

### 6.2. “Có một lựa chọn dùng cho tất cả”

Phát biểu:

\[
\exists c\in C,\ \forall s\in S,\ Enrolled(s,c).
\]

Nghĩa là “Có ít nhất một khóa học mà mọi sinh viên đều đã ghi danh”.

Phủ định:

\[
\forall c\in C,\ \exists s\in S,\ \neg Enrolled(s,c).
\]

Nghĩa là “Với mỗi khóa học, có ít nhất một sinh viên chưa ghi danh khóa đó”. Sinh viên được chọn có thể khác nhau tùy khóa học.

Để thấy rõ sự khác biệt, xét hai sinh viên An, Bình và hai khóa A, B. An chỉ học A, Bình chỉ học B. Khi đó, mỗi sinh viên có khóa học là đúng, còn có một khóa mà mọi sinh viên cùng học là sai.

### 6.3. Ví dụ trên miền số

Phát biểu:

\[
\forall n\in\mathbb N,\ \exists m\in\mathbb N,\ m>n.
\]

Ở đây có thể quy ước \(\mathbb N=\{0,1,2,\ldots\}\). Câu này nói rằng với mỗi số tự nhiên đều tìm được một số tự nhiên lớn hơn.

Phủ định:

\[
\exists n\in\mathbb N,\ \forall m\in\mathbb N,\ m\le n.
\]

Đó là khẳng định “Có một số tự nhiên lớn hơn hoặc bằng mọi số tự nhiên”, tức tồn tại một số tự nhiên lớn nhất. Phát biểu ban đầu đúng vì với mỗi \(n\) có thể chọn \(m=n+1\); phủ định của nó sai.

### 6.4. Ba lớp lượng từ

Với \(R(x,y,z)\) là một vị từ bất kỳ:

\[
\begin{aligned}
&\neg\bigl(\forall x\in A,\ \exists y\in B,\ \forall z\in C,\ R(x,y,z)\bigr)\\
&\quad\equiv \exists x\in A,\ \forall y\in B,\ \exists z\in C,\ \neg R(x,y,z).
\end{aligned}
\]

Biến \(z\) ở kết quả có thể được chọn theo cả \(x\) và \(y\). Không được hiểu câu này thành việc phải tìm một \(z\) duy nhất dùng được cho mọi \(y\).

## 7. Phạm vi phủ định và các biến tự do

Dấu ngoặc cho biết dấu phủ định tác động đến phần nào của công thức. So sánh:

\[
\neg(\forall x\in D,\ P(x))
\qquad\text{và}\qquad
\forall x\in D,\ \neg P(x).
\]

Công thức thứ nhất nói “Không phải mọi phần tử đều thỏa \(P\)”; công thức thứ hai nói “Mọi phần tử đều không thỏa \(P\)”. Hai công thức khác nhau.

Ví dụ, với \(D=\{1,2\}\) và \(P(x)\) là “\(x\) chẵn”, công thức thứ nhất đúng vì \(1\) không chẵn; công thức thứ hai sai vì \(2\) chẵn.

Nếu công thức có biến tự do, phép biến đổi vẫn giữ biến đó tự do. Chẳng hạn:

\[
\neg(\forall x\in D,\ R(x,y))
\equiv
\exists x\in D,\ \neg R(x,y).
\]

Lượng từ chỉ ràng buộc \(x\), chưa ràng buộc \(y\). Không được tự thêm \(\forall y\) hoặc \(\exists y\); giá trị của \(y\) vẫn do ngữ cảnh hoặc một phép gán xác định.

Một cách đọc an toàn là đọc đầy đủ dấu ngoặc trước, xác định phạm vi từng lượng từ, rồi mới chuyển dấu phủ định qua các lớp.

## 8. Từ phủ định đến phản ví dụ và kiểm thử

### 8.1. Khẳng định phổ quát và phản ví dụ

Để bác bỏ:

\[
\forall x\in D,\ P(x),
\]

chỉ cần đưa ra một phần tử \(a\in D\) sao cho \(P(a)\) sai. Đối tượng \(a\) là **phản ví dụ** và đồng thời là nhân chứng cho công thức phủ định:

\[
\exists x\in D,\ \neg P(x).
\]

Ví dụ, một người tuyên bố rằng mọi mảng số nguyên không rỗng đều có phần tử dương. Mảng `[-3, 0]` là phản ví dụ: mảng không rỗng nhưng không có phần tử dương.

Lưu ý, để phủ định toàn bộ tuyên bố trên cần hai tầng ý nghĩa:

\[
\exists A\in\mathcal A,\ \forall i\in I_A,\ A[i]\le 0,
\]

trong đó \(\mathcal A\) là tập các mảng số nguyên hữu hạn không rỗng và \(I_A=\{0,\ldots,|A|-1\}\). Lượng từ ngoài chọn một mảng phản ví dụ; lượng từ trong mô tả rằng mọi phần tử của mảng đó đều không dương.

### 8.2. Đặc tả đúng đắn của thuật toán

Một dạng đặc tả quen thuộc là:

\[
\forall x\in D,\ Pre(x)\rightarrow Post(x),
\]

với \(Pre\) là điều kiện đầu vào hợp lệ, còn \(Post\) là điều kiện đầu ra cần thỏa trong mô hình đang xét.

Phủ định:

\[
\exists x\in D,\ Pre(x)\land\neg Post(x).
\]

Công thức này chỉ ra mục tiêu tìm lỗi: tìm một đầu vào nằm trong phạm vi đặc tả nhưng kết quả không đáp ứng yêu cầu. Nếu dùng đặc tả này cho chương trình thực tế, phải nêu rõ cách mô hình hóa đầu ra và sự kết thúc; tính đúng của kết quả và việc chương trình có kết thúc là những nghĩa vụ cần được diễn đạt đầy đủ.

Một ca kiểm thử thất bại đúng phạm vi có thể bác bỏ khẳng định phổ quát. Ngược lại, một số ca kiểm thử thành công chưa đủ chứng minh khẳng định đúng trên miền còn những trường hợp chưa kiểm tra. Nếu đã kiểm tra toàn bộ một miền hữu hạn một cách đầy đủ, ta mới có thể dùng kết quả đó để kết luận cho chính miền ấy.

### 8.3. Liên hệ với vòng lặp Java

Cho một mảng `int[] values` khác `null`. Hai hàm sau minh họa cặp phủ định “mọi phần tử không âm” và “tồn tại phần tử âm”:

```java
static boolean allNonNegative(int[] values) {
    for (int value : values) {
        if (value < 0) {
            return false;
        }
    }
    return true;
}

static boolean hasNegative(int[] values) {
    for (int value : values) {
        if (value < 0) {
            return true;
        }
    }
    return false;
}
```

Về logic, trên cùng một mảng không bị thay đổi trong quá trình xét:

```java
!allNonNegative(values) == hasNegative(values)
```

Công thức tương ứng, với \(I=\{0,\ldots,\text{values.length}-1\}\), là:

\[
\neg(\forall i\in I,\ values[i]\ge 0)
\equiv
\exists i\in I,\ values[i]<0.
\]

Hàm thứ nhất có thể dừng ngay khi tìm thấy một phản ví dụ. Hàm thứ hai cũng có thể dừng ngay khi tìm thấy nhân chứng tồn tại. Nếu không tìm thấy, cần duyệt hết mảng để xác nhận kết quả.

Các quy tắc trên nói về giá trị chân lý của vị từ. Khi dịch sang code có lời gọi hàm hoặc biểu thức gây tác dụng phụ, còn phải xét thứ tự đánh giá và trạng thái chương trình; không nên áp dụng phép biến đổi hình thức mà bỏ qua hành vi thực thi.

## 9. Trường hợp miền rỗng

Cho \(D=\varnothing\):

\[
\forall x\in D,\ P(x)\quad\text{đúng},
\qquad
\exists x\in D,\ P(x)\quad\text{sai}.
\]

Khẳng định phổ quát đúng vì không có phần tử nào trong miền làm nó sai. Đây thường được gọi là **đúng hiển nhiên trên miền rỗng** hay *vacuous truth*. Khẳng định tồn tại sai vì không thể chọn một nhân chứng từ tập rỗng.

Do đó, hai quy tắc phủ định vẫn nhất quán:

- Phủ định của mệnh đề phổ quát trên miền rỗng là sai, đúng bằng giá trị của mệnh đề tồn tại tương ứng.
- Phủ định của mệnh đề tồn tại trên miền rỗng là đúng, đúng bằng giá trị của mệnh đề phổ quát tương ứng.

Trong ví dụ Java, `allNonNegative(new int[0])` trả về `true`, còn `hasNegative(new int[0])` trả về `false`.

Nếu yêu cầu nghiệp vụ là “Danh sách phải có ít nhất một phần tử và mọi phần tử đều hợp lệ”, cần diễn đạt thêm tính không rỗng:

\[
D\ne\varnothing\ \land\ \forall x\in D,\ Valid(x).
\]

Phủ định của toàn bộ yêu cầu là:

\[
D=\varnothing\ \lor\ \exists x\in D,\ \neg Valid(x).
\]

Một danh sách có thể vi phạm vì rỗng hoặc vì có phần tử không hợp lệ. Chỉ kiểm tra điều kiện “mọi phần tử hợp lệ” sẽ bỏ sót yêu cầu không rỗng.

Trong logic vị từ nhập môn, miền nền của một cấu trúc thường được giả sử không rỗng. Một tập con dùng để giới hạn lượng từ, như tập đơn hàng đang chờ xử lý, vẫn có thể rỗng; các kết luận ở đây áp dụng cho tập được giới hạn đó.

## 10. Phân biệt phủ định logic với cách diễn đạt gần giống

### 10.1. “Không phải tất cả” khác “không có ai”

- “Không phải tất cả người dùng đều bật xác thực hai bước” nghĩa là có ít nhất một người chưa bật.
- “Không có người dùng nào bật xác thực hai bước” nghĩa là mọi người dùng đều chưa bật.

Với một miền không rỗng, câu thứ hai kéo theo câu thứ nhất nhưng chiều ngược lại không đúng. Nếu miền rỗng thì câu “không có người dùng nào bật” đúng, còn “không phải tất cả người dùng đều bật” sai.

### 10.2. “Có người không” khác “không có người”

\[
\exists x,\ \neg P(x)
\qquad\text{khác với}\qquad
\neg\exists x,\ P(x).
\]

“Có một bài kiểm thử không thành công” vẫn cho phép nhiều bài kiểm thử khác thành công. “Không có bài kiểm thử nào thành công” không cho phép trường hợp thành công nào.

### 10.3. Tính duy nhất cần nhiều hơn việc đổi một lượng từ

Câu “Có đúng một đối tượng thỏa \(P\)” thường được ký hiệu \(\exists!x\in D,\ P(x)\). Phủ định của nó là:

> Không có đối tượng nào thỏa \(P\), hoặc có ít nhất hai đối tượng khác nhau thỏa \(P\).

Có thể viết:

\[
\bigl(\forall x\in D,\ \neg P(x)\bigr)
\lor
\bigl(\exists a,b\in D,\ a\ne b\land P(a)\land P(b)\bigr).
\]

Vì thế, phủ định của “Có đúng một tài khoản quản trị” không chỉ là “Không có tài khoản quản trị”. Trường hợp có hai tài khoản quản trị cũng làm phát biểu ban đầu sai.

## 11. Quy trình thực hành

Khi gặp một câu có lượng từ cần phủ định, có thể làm theo trình tự:

1. **Chốt miền xét.** Ghi rõ đối tượng nào được xét và các điều kiện giới hạn.
2. **Ký hiệu hóa câu gốc.** Dùng dấu ngoặc để thấy phạm vi của lượng từ và các phép nối.
3. **Đặt dấu phủ định bên ngoài toàn bộ câu.** Chưa thay đổi vội từng từ trong câu tự nhiên.
4. **Đưa phủ định vào trong.** Đổi từng \(\forall\) thành \(\exists\), từng \(\exists\) thành \(\forall\), giữ nguyên thứ tự.
5. **Phủ định điều kiện cuối.** Dùng De Morgan, quy tắc kéo theo, phủ định kép và quy tắc so sánh.
6. **Đọc lại bằng ngôn ngữ tự nhiên.** Kiểm tra nhân chứng hoặc phản ví dụ cần tìm có thực sự làm câu ban đầu sai không.

Ví dụ tổng hợp, cho \(U\) là tập người dùng và \(R\) là tập tài nguyên:

> Mỗi người dùng đang hoạt động đều có ít nhất một tài nguyên vừa được cấp quyền truy cập vừa còn khả dụng.

Ký hiệu:

\[
\forall u\in U,\ Active(u)\rightarrow
\exists r\in R,\ \bigl(Allowed(u,r)\land Available(r)\bigr).
\]

Phủ định:

\[
\exists u\in U,\ Active(u)\land
\forall r\in R,\ \bigl(\neg Allowed(u,r)\lor\neg Available(r)\bigr).
\]

Đọc lại:

> Có một người dùng đang hoạt động mà với mọi tài nguyên, hoặc người đó không được cấp quyền truy cập, hoặc tài nguyên không còn khả dụng.

Nói gọn hơn: “Có một người dùng đang hoạt động không có tài nguyên nào đồng thời được phép truy cập và còn khả dụng”. Câu phủ định không đòi hỏi mọi tài nguyên đều bị từ chối quyền truy cập; một số tài nguyên có thể được cấp quyền nhưng không còn khả dụng.

## 12. Bài tập tự kiểm tra

### Bài 1: Một lượng từ

Phủ định phát biểu:

\[
\forall n\in\mathbb Z,\ n^2\ge 0.
\]

**Lời giải:**

\[
\exists n\in\mathbb Z,\ n^2<0.
\]

Đây là phủ định đúng về mặt hình thức, dù chính phát biểu phủ định là sai. Nhiệm vụ viết phủ định khác với nhiệm vụ tìm một ví dụ làm phủ định đúng.

### Bài 2: Điều kiện hợp lệ

Phủ định câu: “Mọi đơn hàng đã thanh toán đều đã được xác nhận”. Miền xét là tất cả đơn hàng.

**Lời giải:** Nếu \(Paid(o)\) và \(Confirmed(o)\) là hai vị từ tương ứng thì:

\[
\neg\bigl(\forall o,\ Paid(o)\rightarrow Confirmed(o)\bigr)
\equiv
\exists o,\ Paid(o)\land\neg Confirmed(o).
\]

Có ít nhất một đơn hàng đã thanh toán nhưng chưa được xác nhận.

### Bài 3: Hai lượng từ khác loại

Phủ định phát biểu, với \(A\) là một tập con của \(\mathbb R\):

\[
\exists M\in\mathbb R,\ \forall x\in A,\ x\le M.
\]

**Lời giải:**

\[
\forall M\in\mathbb R,\ \exists x\in A,\ x>M.
\]

Câu gốc nói \(A\) có một chặn trên thực. Phủ định nói rằng bất kể chọn số thực \(M\) nào, vẫn có phần tử của \(A\) lớn hơn \(M\). Không được đổi kết quả thành “Có một phần tử của \(A\) lớn hơn mọi số thực”.

### Bài 4: Ba lượng từ và điều kiện ghép

Phủ định:

\[
\forall x\in A,\ \exists y\in B,\ \forall z\in C,
\ P(x,y)\rightarrow Q(y,z).
\]

**Lời giải:**

\[
\exists x\in A,\ \forall y\in B,\ \exists z\in C,
\ P(x,y)\land\neg Q(y,z).
\]

Thứ tự \(x,y,z\) được giữ nguyên; phép kéo theo cuối cùng trở thành một phép hội mô tả điều kiện bị vi phạm.

### Bài 5: Danh sách rỗng

Một hàm trả về `true` nếu mọi phần tử của danh sách đều có giá trị lớn hơn 10. Danh sách rỗng có làm khẳng định đó sai không?

**Lời giải:** Không. Khẳng định phổ quát trên danh sách rỗng là đúng. Phủ định cần một phần tử có giá trị nhỏ hơn hoặc bằng 10, nhưng danh sách rỗng không cung cấp phần tử như vậy. Nếu cần từ chối danh sách rỗng, phải thêm yêu cầu danh sách không rỗng.

## 13. Các điểm cần nhớ khi sử dụng

- Phủ định của “mọi” là “tồn tại ít nhất một trường hợp không”; phủ định của “tồn tại” là “mọi trường hợp đều không”.
- Giữ nguyên miền, thứ tự biến và phạm vi ràng buộc; chỉ đổi loại lượng từ khi đưa dấu phủ định đi qua nó.
- Phủ định của “nếu \(A\) thì \(B\)” là “\(A\) và không \(B\)”. Điều kiện lọc đối tượng phải được giữ đúng khi tìm phản ví dụ.
- Với một phát biểu phổ quát, một phản ví dụ đúng miền là đủ để bác bỏ. Không tìm thấy phản ví dụ trong một phần miền chưa chứng minh phát biểu đúng trên toàn miền.
- Miền rỗng làm khẳng định phổ quát đúng và khẳng định tồn tại sai; yêu cầu có dữ liệu cần được phát biểu riêng.