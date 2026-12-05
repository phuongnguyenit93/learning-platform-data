# Phản ví dụ bằng phép gán giá trị chân lý

Trong logic mệnh đề, một kết luận tổng quát phải được kiểm tra trên mọi cách gán giá trị đúng hoặc sai cho các mệnh đề thành phần. Để bác bỏ một khẳng định như “công thức này luôn đúng” hoặc “lập luận này hợp lệ”, ta không cần liệt kê mọi trường hợp nếu đã tìm được một trường hợp trái với khẳng định. Trường hợp đó được gọi là **phản ví dụ**.

Một phản ví dụ trong logic mệnh đề thường là một **phép gán giá trị chân lý** làm cho công thức cần kiểm tra nhận giá trị sai, hoặc làm cho tất cả tiền đề của một lập luận đều đúng trong khi kết luận sai. Chỉ một phép gán như vậy đã đủ chứng minh công thức không phải hằng đúng hoặc lập luận không hợp lệ.

Bài học thuộc module **COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS**, nơi người học xây nền tảng toán học cho khoa học máy tính qua logic, tập hợp, quan hệ, hàm, chứng minh, quy nạp và toán rời rạc. Sau bài học, người học có thể:

- Giải thích phép gán giá trị chân lý và cách đánh giá công thức theo phép gán.
- Dùng một phép gán để bác bỏ khẳng định rằng công thức là hằng đúng.
- Tìm phản ví dụ cho một lập luận bằng cách làm tiền đề đúng và kết luận sai.
- Phân biệt phản ví dụ với ví dụ minh họa thông thường.
- Trình bày quy trình tìm kiếm và kiểm tra phản ví dụ trong bài toán logic và đặc tả phần mềm.

## 1. Phép gán giá trị chân lý

Trong logic mệnh đề, các chữ \(p,q,r,\ldots\) đại diện cho những mệnh đề đơn. **Phép gán giá trị chân lý** (truth assignment, hay valuation) là cách gán cho mỗi mệnh đề đơn một trong hai giá trị:

\[
T=\text{đúng},\qquad F=\text{sai}.
\]

Ví dụ, với hai mệnh đề đơn \(p\) và \(q\), một phép gán có thể là:

\[
v(p)=T,\qquad v(q)=F.
\]

Ký hiệu \(v\) biểu thị phép gán đang xét. Khi đã biết giá trị của các mệnh đề đơn, ta tính giá trị của công thức phức hợp bằng quy tắc của các phép nối logic.

Một phép gán phải nhất quán: trong cùng một phép gán, \(p\) không thể vừa đúng vừa sai. Nếu một công thức chứa \(p\) ở nhiều vị trí, mọi lần xuất hiện của \(p\) đều dùng cùng giá trị \(v(p)\).

### 1.1. Đánh giá công thức theo phép gán

Các phép nối logic thường dùng có quy tắc giá trị chân lý như sau:

| \(p\) | \(q\) | \(\neg p\) | \(p\land q\) | \(p\lor q\) | \(p\to q\) | \(p\leftrightarrow q\) |
|---|---|---|---|---|---|---|
| T | T | F | T | T | T | T |
| T | F | F | F | T | F | F |
| F | T | T | F | T | T | F |
| F | F | T | F | F | T | T |

Trong đó:

- \(\neg p\) là phủ định của \(p\).
- \(p\land q\) đúng khi cả \(p\) và \(q\) đều đúng.
- \(p\lor q\) đúng khi ít nhất một trong hai mệnh đề đúng.
- \(p\to q\) sai duy nhất khi \(p\) đúng và \(q\) sai.
- \(p\leftrightarrow q\) đúng khi \(p\) và \(q\) có cùng giá trị chân lý.

Ví dụ, với phép gán \(v(p)=F\), \(v(q)=T\):

\[
\begin{aligned}
v(p\to q)&=T,\\
v(p\lor q)&=T,\\
v(p\land q)&=F,\\
v(\neg p)&=T.
\end{aligned}
\]

Ta đánh giá từng công thức theo cùng một phép gán. Không được tự ý thay đổi giá trị của \(p\) hoặc \(q\) giữa các bước.

### 1.2. Phép gán và bảng chân trị

Nếu một công thức có \(n\) mệnh đề đơn khác nhau, số phép gán giá trị chân lý có thể có là:

\[
2^n.
\]

Ví dụ:

- Một mệnh đề đơn có \(2\) phép gán.
- Hai mệnh đề đơn có \(2^2=4\) phép gán.
- Ba mệnh đề đơn có \(2^3=8\) phép gán.
- Bốn mệnh đề đơn có \(2^4=16\) phép gán.

Bảng chân trị liệt kê toàn bộ phép gán. Tuy nhiên, khi chỉ cần bác bỏ một khẳng định phổ quát, ta có thể dừng ngay khi tìm được một phép gán thỏa điều kiện phản ví dụ.

## 2. Phản ví dụ cho khẳng định công thức luôn đúng

Một công thức là **hằng đúng** (tautology) nếu nó nhận giá trị đúng với mọi phép gán cho các mệnh đề đơn xuất hiện trong công thức.

Do đó, để bác bỏ khẳng định “công thức \(A\) là hằng đúng”, chỉ cần tìm một phép gán \(v\) sao cho:

\[
v(A)=F.
\]

Phép gán này là phản ví dụ cho tính hằng đúng của \(A\).

### 2.1. Ví dụ: phủ định một khẳng định hằng đúng

Xét công thức:

\[
p\to q.
\]

Giả sử có người khẳng định công thức này luôn đúng. Ta thử phép gán:

\[
v(p)=T,\qquad v(q)=F.
\]

Theo bảng chân trị của phép kéo theo:

\[
v(p\to q)=F.
\]

Vậy \(p\to q\) không phải hằng đúng. Một hàng trong bảng chân trị đã đủ bác bỏ khẳng định “luôn đúng”.

Lưu ý rằng công thức \(p\to q\) vẫn đúng trong ba phép gán còn lại. Điều đó không cứu được khẳng định hằng đúng, bởi khẳng định này yêu cầu công thức phải đúng ở **tất cả** phép gán.

### 2.2. Ví dụ: công thức có thể đúng trong một số trường hợp nhưng không hằng đúng

Xét:

\[
p\lor q.
\]

Nếu \(v(p)=T\), \(v(q)=F\), công thức đúng. Đây chỉ là một trường hợp công thức đúng, chưa chứng minh công thức hằng đúng.

Ta tìm phép gán khác:

\[
v(p)=F,\qquad v(q)=F.
\]

Khi đó:

\[
v(p\lor q)=F.
\]

Vì vậy, \(p\lor q\) không phải hằng đúng. Phép gán thứ hai là phản ví dụ cho khẳng định công thức luôn đúng.

Ví dụ này cho thấy một trường hợp công thức đúng chỉ là ví dụ minh họa; nó không đủ chứng minh một mệnh đề tổng quát về mọi phép gán.

## 3. Phản ví dụ cho một lập luận không hợp lệ

Một lập luận có dạng:

\[
P_1,\ P_2,\ \ldots,\ P_n\ \therefore C
\]

trong đó \(P_1,\ldots,P_n\) là các tiền đề và \(C\) là kết luận.

Lập luận **hợp lệ** nếu không tồn tại phép gán nào làm cho tất cả tiền đề đều đúng và kết luận sai. Nói cách khác, mọi phép gán làm tất cả tiền đề đúng đều phải làm kết luận đúng.

Vì vậy, phản ví dụ cho một lập luận là phép gán \(v\) thỏa mãn đồng thời:

\[
v(P_1)=T,\quad \ldots,\quad v(P_n)=T
\]

và:

\[
v(C)=F.
\]

Chỉ cần tìm được một phép gán như vậy là đủ kết luận lập luận không hợp lệ.

### 3.1. Ví dụ: lỗi khẳng định hệ quả

Xét lập luận:

\[
p\to q,\quad q\quad \therefore p.
\]

Có thể diễn đạt bằng lời:

- Nếu thông tin đăng nhập hợp lệ thì hệ thống cho phép tiếp tục.
- Hệ thống cho phép tiếp tục.
- Vậy thông tin đăng nhập hợp lệ.

Kết luận không nhất thiết đúng: hệ thống có thể cho phép tiếp tục vì một nguyên nhân khác. Ta tìm phép gán:

\[
v(p)=F,\qquad v(q)=T.
\]

Đánh giá từng thành phần:

| Công thức | Giá trị | Lý do |
|---|---|---|
| \(p\to q\) | T | Tiền đề kéo theo đúng khi \(p\) sai |
| \(q\) | T | Theo phép gán |
| \(p\) | F | Theo phép gán |

Hai tiền đề đều đúng, nhưng kết luận sai. Do đó, phép gán \(p=F,q=T\) là phản ví dụ và lập luận không hợp lệ.

Đây là lỗi suy luận thường được gọi là **khẳng định hệ quả** (affirming the consequent). Từ việc \(p\to q\) và \(q\) đúng, không thể suy ra \(p\) đúng.

### 3.2. Bảng chân trị để tìm phản ví dụ

Với lập luận trên, bảng chân trị cho thấy tất cả trường hợp:

| \(p\) | \(q\) | \(p\to q\) | Tiền đề \(q\) | Kết luận \(p\) |
|---|---|---|---|---|
| T | T | T | T | T |
| T | F | F | F | T |
| F | T | T | T | F |
| F | F | T | F | F |

Hàng thứ ba là hàng duy nhất làm cả hai tiền đề đúng và kết luận sai. Chỉ hàng này đã đủ chứng minh lập luận không hợp lệ.

Không cần yêu cầu mọi hàng đều làm kết luận sai. Điều kiện của phản ví dụ là **tất cả tiền đề đúng cùng lúc và kết luận sai trong cùng một hàng**.

## 4. Khi không thể tìm được phản ví dụ

Nếu đã kiểm tra toàn bộ phép gán mà không có phép gán nào làm tiền đề đúng và kết luận sai, lập luận là hợp lệ theo ngữ nghĩa logic mệnh đề cổ điển.

Xét lập luận:

\[
p\lor q,\quad \neg p\quad \therefore q.
\]

Ta kiểm tra trực tiếp:

1. Tiền đề \(\neg p\) đúng nên \(p=F\).
2. Tiền đề \(p\lor q\) phải đúng.
3. Vì \(p=F\), để \(p\lor q\) đúng thì \(q=T\).
4. Kết luận \(q\) do đó phải đúng.

Không có phép gán nào làm cả hai tiền đề đúng mà kết luận sai. Vì vậy, lập luận hợp lệ.

Có thể xác nhận bằng bảng chân trị:

| \(p\) | \(q\) | \(p\lor q\) | \(\neg p\) | Kết luận \(q\) |
|---|---|---|---|---|
| T | T | T | F | T |
| T | F | T | F | F |
| F | T | T | T | T |
| F | F | F | T | F |

Không có hàng nào có cả hai tiền đề bằng T và kết luận bằng F.

Điểm cần phân biệt:

- Tìm được một phản ví dụ là đủ chứng minh lập luận không hợp lệ.
- Không tìm thấy phản ví dụ trong một vài phép gán đã thử chưa đủ chứng minh lập luận hợp lệ.
- Muốn kết luận hợp lệ bằng phương pháp bảng chân trị, cần kiểm tra hết các phép gán hoặc đưa ra lập luận tương đương chứng minh không thể có phản ví dụ.

## 5. Cách tìm phản ví dụ có hệ thống

Thay vì thử giá trị ngẫu nhiên, hãy chuyển yêu cầu phản ví dụ thành các điều kiện cần thỏa mãn.

### 5.1. Với khẳng định công thức là hằng đúng

Nếu cần bác bỏ “\(A\) là hằng đúng”:

1. Liệt kê các mệnh đề đơn xuất hiện trong \(A\).
2. Tìm phép gán làm \(A\) sai.
3. Tính lại giá trị của các công thức con theo phép gán đó.
4. Nếu \(A=F\), ghi phép gán cùng kết quả để làm phản ví dụ.

Với công thức \(p\to q\), muốn công thức sai thì bắt buộc:

\[
p=T,\qquad q=F.
\]

Ta có ngay phản ví dụ mà không cần thử cả bốn hàng.

### 5.2. Với lập luận cần kiểm tra tính hợp lệ

Nếu lập luận có các tiền đề \(P_1,\ldots,P_n\) và kết luận \(C\), hãy tìm phép gán thỏa mãn:

\[
P_1\land P_2\land\cdots\land P_n\land\neg C.
\]

Biểu thức trên đúng chính xác khi tất cả tiền đề đều đúng và kết luận sai. Vì vậy:

- Nếu tìm được phép gán làm biểu thức đúng, đó là phản ví dụ cho lập luận.
- Nếu không có phép gán nào làm biểu thức đúng, lập luận hợp lệ.

Ví dụ, với lập luận \(p\to q,\ q\therefore p\), điều kiện cần tìm là:

\[
(p\to q)\land q\land\neg p.
\]

Ta chọn \(q=T\) và \(p=F\), khi đó cả ba thành phần đều đúng. Phép gán này xác nhận lập luận không hợp lệ.

### 5.3. Thu hẹp lựa chọn bằng cách ép giá trị

Có thể tận dụng cấu trúc của công thức để suy ra giá trị bắt buộc:

- Muốn \(\neg p\) sai thì \(p\) phải đúng.
- Muốn \(p\land q\) sai thì ít nhất một trong hai mệnh đề phải sai.
- Muốn \(p\lor q\) sai thì cả \(p\) và \(q\) đều sai.
- Muốn \(p\to q\) sai thì \(p\) đúng và \(q\) sai.
- Muốn \(p\leftrightarrow q\) sai thì hai mệnh đề có giá trị khác nhau.

Bắt đầu từ điều kiện kết luận phải sai, sau đó xét điều kiện để các tiền đề đúng. Cách làm này thường giảm đáng kể số trường hợp phải thử.

## 6. Phản ví dụ cho khẳng định hai công thức tương đương

Hai công thức \(A\) và \(B\) tương đương logic nếu chúng có cùng giá trị chân lý trong mọi phép gán:

\[
A\equiv B.
\]

Để bác bỏ khẳng định tương đương, chỉ cần tìm một phép gán sao cho:

\[
v(A)\ne v(B).
\]

Ví dụ, có người cho rằng:

\[
p\to q\equiv q\to p.
\]

Chọn phép gán:

\[
v(p)=F,\qquad v(q)=T.
\]

Khi đó:

\[
v(p\to q)=T,\qquad v(q\to p)=F.
\]

Hai công thức nhận giá trị khác nhau nên không tương đương logic. Đây cũng là cách dùng phản ví dụ để bác bỏ một khẳng định về hai biểu thức logic.

## 7. Liên hệ với khoa học máy tính

Phép gán giá trị chân lý có thể được dùng để kiểm tra điều kiện phần mềm, tìm lỗi trong đặc tả và phát hiện trường hợp mà một quy tắc không bảo đảm kết quả mong muốn.

### 7.1. Kiểm tra quy tắc truy cập

Giả sử một hệ thống có hai điều kiện:

- \(p\): “Người dùng có vai trò quản trị.”
- \(q\): “Người dùng được phép truy cập chức năng quản trị.”

Một đặc tả nêu quy tắc \(p\to q\): nếu người dùng là quản trị viên thì họ được phép truy cập.

Nếu người kiểm tra muốn bác bỏ khẳng định “chỉ cần được phép truy cập thì chắc chắn là quản trị viên”, phép gán:

\[
p=F,\qquad q=T
\]

là phản ví dụ. Nó mô tả trường hợp người dùng không có vai trò quản trị nhưng vẫn được phép truy cập, có thể do một vai trò khác hoặc một quyền được cấp riêng.

Phản ví dụ giúp xác định chính xác giả định nào không đủ để suy ra kết luận. Nó không tự khẳng định hệ thống đang có lỗi; cần đối chiếu với chính sách quyền thực tế.

### 7.2. Kiểm tra điều kiện bảo vệ dữ liệu

Giả sử chương trình chỉ được phép ghi dữ liệu khi người dùng đã xác thực và yêu cầu có quyền:

- \(a\): “Người dùng đã xác thực.”
- \(b\): “Yêu cầu có quyền ghi.”
- \(w\): “Thao tác ghi được thực hiện.”

Một yêu cầu an toàn có thể được mô hình hóa:

\[
w\to(a\land b).
\]

Để bác bỏ khẳng định rằng thao tác ghi luôn tuân thủ điều kiện, cần tìm một trạng thái trong đó \(w\) đúng nhưng \(a\land b\) sai. Chẳng hạn:

\[
w=T,\qquad a=T,\qquad b=F.
\]

Khi đó thao tác ghi diễn ra dù yêu cầu không có quyền ghi. Phép gán này là một phản ví dụ cho thuộc tính an toàn đang xét.

Khi dùng mô hình logic cho hệ thống thật, phải định nghĩa chính xác các trạng thái và thời điểm quan sát. Một phép gán chỉ có ý nghĩa khi các mệnh đề đơn phản ánh được điều kiện thực tế.

### 7.3. Kiểm tra điều kiện trong chương trình

Ví dụ, một hàm yêu cầu chỉ chấp nhận người dùng đã xác thực và có quyền ghi:

~~~java
boolean canWrite = authenticated && hasWritePermission;
if (canWrite) {
    saveData();
}
~~~

Ta có thể lập phép gán:

| authenticated | hasWritePermission | canWrite |
|---|---|---|
| true | true | true |
| true | false | false |
| false | true | false |
| false | false | false |

Nếu yêu cầu là “thao tác ghi chỉ xảy ra khi cả hai điều kiện đều đúng”, thì bất kỳ đường thực thi nào gọi saveData() khi canWrite sai sẽ là phản ví dụ cho thuộc tính đó.

Bảng giá trị chỉ mô tả logic của biểu thức điều kiện. Để chứng minh toàn bộ chương trình an toàn, còn phải xem các đường gọi khác, trạng thái dùng chung, luồng đồng thời và các điều kiện có thể thay đổi giữa lúc kiểm tra và lúc ghi.

### 7.4. Kiểm thử theo hướng tìm phản ví dụ

Trong kiểm thử dựa trên thuộc tính (property-based testing), người kiểm thử phát biểu một thuộc tính cần đúng rồi tạo nhiều đầu vào để tìm trường hợp vi phạm. Một đầu vào làm thuộc tính thất bại đóng vai trò phản ví dụ ở mức thực nghiệm.

Ví dụ, thuộc tính của hàm sắp xếp có thể là:

- Kết quả có cùng số phần tử với đầu vào.
- Kết quả chứa đúng các phần tử của đầu vào.
- Kết quả được sắp xếp không giảm.

Một mảng cụ thể khiến một trong các thuộc tính thất bại là phản ví dụ cho tuyên bố hàm luôn thỏa mãn thuộc tính đó trên miền đầu vào đã xét. Kiểm thử có thể tìm thấy phản ví dụ, nhưng không tìm thấy lỗi sau một số lần chạy không tự động chứng minh thuộc tính đúng với mọi đầu vào.

## 8. Những lỗi thường gặp khi dùng phản ví dụ

**Chỉ làm kết luận sai mà quên tiền đề.** Với lập luận, phép gán có kết luận sai nhưng một tiền đề cũng sai không phải phản ví dụ. Phải làm tất cả tiền đề đúng đồng thời.

**Thay đổi giá trị giữa các công thức.** Một phản ví dụ là một phép gán duy nhất. Không được dùng \(p=T\) khi đánh giá tiền đề rồi đổi thành \(p=F\) khi đánh giá kết luận.

**Cho rằng một trường hợp đúng chứng minh công thức luôn đúng.** Một công thức có thể đúng ở nhiều phép gán nhưng vẫn không phải hằng đúng nếu có một phép gán làm nó sai.

**Dừng quá sớm khi chưa tìm thấy phản ví dụ.** Không tìm được trong vài trường hợp thử chưa chứng minh lập luận hợp lệ. Cần xét hết các phép gán hoặc chứng minh điều kiện phản ví dụ là bất khả thi.

**Nhầm phản ví dụ logic với một tình huống đời thực đầy đủ.** Phép gán là mô hình trừu tượng. Khi áp dụng vào hệ thống, phải kiểm tra các giá trị đó có thể xảy ra theo đặc tả và môi trường thực tế hay không.

**Không nêu rõ công thức hoặc kết luận cần bác bỏ.** Một phép gán chỉ là phản ví dụ khi chỉ rõ nó bác bỏ khẳng định nào: tính hằng đúng, tính tương đương hay tính hợp lệ của một lập luận.

## 9. Bài tập tự kiểm tra

Với mỗi bài, hãy tìm phép gán phù hợp hoặc giải thích vì sao không tồn tại phản ví dụ.

**Bài 1 — Bác bỏ tính hằng đúng.** Có người cho rằng \(p\lor q\) luôn đúng. Hãy tìm một phép gán làm công thức sai.

**Bài 2 — Bác bỏ tính hằng đúng.** Xét công thức \(p\to(q\to p)\). Hãy xác định có phản ví dụ hay không.

**Bài 3 — Kiểm tra lập luận.** Xét lập luận:

\[
p\to q,\quad p\quad\therefore q.
\]

Có phép gán nào làm cả hai tiền đề đúng nhưng kết luận sai không?

**Bài 4 — Tìm phản ví dụ.** Xét lập luận:

\[
p\lor q,\quad q\quad\therefore p.
\]

Hãy tìm một phép gán làm hai tiền đề đúng và kết luận sai.

**Bài 5 — So sánh tương đương.** Có người cho rằng \(p\to q\) tương đương với \(q\to p\). Hãy tìm phép gán làm hai công thức khác giá trị.

**Bài 6 — Ứng dụng.** Một hệ thống có hai mệnh đề \(a\): “người dùng đã xác thực”, \(b\): “người dùng có quyền ghi”. Thuộc tính an toàn là \(w\to(a\land b)\), trong đó \(w\) biểu thị “hệ thống thực hiện ghi”. Hãy tìm một phép gán vi phạm thuộc tính.

**Đáp án gợi ý:**

1. Chọn \(p=F,q=F\). Khi đó \(p\lor q=F\), nên công thức không hằng đúng.
2. Không có phản ví dụ. Nếu \(p=T\), mệnh đề \(q\to p\) đúng và \(p\to(q\to p)\) đúng. Nếu \(p=F\), toàn bộ phép kéo theo bên ngoài cũng đúng. Công thức là hằng đúng.
3. Không có phản ví dụ. Hai tiền đề \(p\to q\) và \(p\) cùng đúng buộc \(q\) phải đúng. Đây là quy tắc suy luận khẳng định tiền đề (modus ponens).
4. Chọn \(p=F,q=T\). Khi đó \(p\lor q=T\), \(q=T\), nhưng kết luận \(p=F\). Lập luận không hợp lệ.
5. Chọn \(p=F,q=T\). Khi đó \(p\to q=T\), còn \(q\to p=F\). Hai công thức không tương đương.
6. Chọn \(w=T,a=T,b=F\). Khi đó \(a\land b=F\) và \(w\to(a\land b)=F\), nên thuộc tính bị vi phạm.

## 10. Kết luận học tập

Phản ví dụ bằng phép gán giá trị chân lý là cách ngắn gọn và chặt chẽ để bác bỏ những khẳng định phổ quát trong logic mệnh đề. Một công thức không phải hằng đúng nếu có ít nhất một phép gán làm nó sai. Một lập luận không hợp lệ nếu có ít nhất một phép gán làm mọi tiền đề đúng và kết luận sai.

Khi tìm phản ví dụ, hãy giữ một phép gán nhất quán cho toàn bộ công thức, xác định chính xác điều kiện cần thỏa mãn và kiểm tra từng thành phần. Trong khoa học máy tính, cách làm này hỗ trợ phân tích đặc tả, điều kiện truy cập, thuộc tính an toàn và kết quả kiểm thử. Nó giúp chỉ ra trường hợp cụ thể làm một khẳng định thất bại, từ đó làm rõ giới hạn của lập luận hoặc mô hình đang dùng.
