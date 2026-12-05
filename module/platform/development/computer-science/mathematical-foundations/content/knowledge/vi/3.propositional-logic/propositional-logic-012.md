# Ứng dụng logic vào điều kiện và đặc tả chương trình

Một yêu cầu phần mềm thường được diễn đạt bằng ngôn ngữ tự nhiên: “chỉ cho phép người dùng đã đăng nhập và có quyền truy cập”, “từ chối nếu tài khoản bị khóa hoặc số dư không đủ”, hay “kết quả phải không âm”. Nếu chuyển trực tiếp những câu này thành mã mà chưa phân tích logic, ta dễ đảo chiều điều kiện, bỏ sót trường hợp biên hoặc tạo ra yêu cầu mâu thuẫn.

Logic mệnh đề cung cấp cách biểu diễn các điều kiện đúng hoặc sai và kết hợp chúng bằng những phép toán có quy tắc rõ ràng. Bài học này thuộc module **COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS**, xây dựng nền tảng toán học cho khoa học máy tính qua logic, tập hợp, quan hệ, hàm, chứng minh, quy nạp và toán rời rạc. Việc vận dụng logic vào điều kiện và đặc tả chương trình giúp diễn đạt yêu cầu chính xác, kiểm tra tính nhất quán, lập luận về hành vi chương trình và hỗ trợ chứng minh tính đúng đắn.

## 1. Từ yêu cầu chương trình đến mệnh đề logic

Trong logic mệnh đề, một **mệnh đề** là câu khẳng định có giá trị đúng hoặc sai. Ta thường đặt tên cho các mệnh đề đơn bằng các chữ \(P,Q,R\).

Trong chương trình, một phép so sánh như \(age\geq 18\) hoặc \(balance\geq amount\) có thể được xem là một mệnh đề nguyên tử sau khi trạng thái và các giá trị liên quan đã được xác định. Nếu muốn phát biểu tính chất cho mọi giá trị của một biến, chẳng hạn “mọi phần tử trong mảng đều không âm”, ta cần thêm vị từ và lượng từ của logic vị từ; không nên nhầm phát biểu đó với một mệnh đề đơn không có biến.

Ví dụ trong một hệ thống quản lý tài khoản:

- \(A\): người dùng đã xác thực.
- \(R\): người dùng có quyền thực hiện thao tác.
- \(E\): tài nguyên đang được bật.

Với một trạng thái cụ thể của hệ thống, mỗi mệnh đề trên có giá trị đúng hoặc sai. Yêu cầu “chỉ thực hiện thao tác khi người dùng đã xác thực, có quyền và tài nguyên đang bật” được biểu diễn:

\[
Allow = A \land R \land E.
\]

Biểu thức này đúng khi và chỉ khi cả ba điều kiện đều đúng. Nếu một điều kiện sai, thao tác không được cho phép.

Phân rã yêu cầu thành các mệnh đề nguyên tử có hai lợi ích. Thứ nhất, mỗi điều kiện có thể được đặt tên và kiểm tra độc lập. Thứ hai, ta có thể dùng bảng chân trị và các luật tương đương để xem biểu thức có diễn đạt đúng yêu cầu hay không.

## 2. Các phép toán logic thường dùng trong điều kiện

Các phép toán logic kết hợp hoặc biến đổi giá trị đúng/sai. Trong mã nguồn, chúng thường tương ứng với các toán tử Boolean.

| Phép toán | Ký hiệu logic | Ý nghĩa | Cú pháp thường gặp |
|---|---|---|---|
| Phủ định | \(\neg P\) | Không \(P\) | **!p**, **not p** |
| Hội | \(P \land Q\) | \(P\) và \(Q\) cùng đúng | **p && q**, **p and q** |
| Tuyển | \(P \lor Q\) | Ít nhất một trong \(P,Q\) đúng | **p || q**, **p or q** |
| Kéo theo | \(P \rightarrow Q\) | Nếu \(P\) đúng thì \(Q\) đúng | Thường biểu diễn bằng điều kiện hoặc kiểm tra hợp đồng |
| Tương đương | \(P \leftrightarrow Q\) | \(P,Q\) có cùng giá trị chân trị | So sánh Boolean, hoặc hai phép kéo theo |

### Bảng chân trị

Bảng sau liệt kê kết quả của các phép hội, tuyển, kéo theo và tương đương với mọi tổ hợp giá trị của \(P\) và \(Q\).

| \(P\) | \(Q\) | \(P\land Q\) | \(P\lor Q\) | \(P\rightarrow Q\) | \(P\leftrightarrow Q\) |
|---|---|---|---|---|---|
| Đúng | Đúng | Đúng | Đúng | Đúng | Đúng |
| Đúng | Sai | Sai | Đúng | Sai | Sai |
| Sai | Đúng | Sai | Đúng | Đúng | Sai |
| Sai | Sai | Sai | Sai | Đúng | Đúng |

Phủ định đảo giá trị chân trị: nếu \(P\) đúng thì \(\neg P\) sai, và ngược lại.

Một điểm dễ nhầm là phép tuyển \(\lor\) trong logic thông thường mang nghĩa **bao hàm**: \(P\lor Q\) đúng khi một hoặc cả hai mệnh đề đúng. Nếu yêu cầu là “chính xác một trong hai”, cần dùng tuyển loại trừ:

\[
P \oplus Q = (P\lor Q)\land\neg(P\land Q).
\]

Ví dụ, “người dùng chọn thanh toán bằng thẻ hoặc ví điện tử” có thể cho phép chọn cả hai nếu hệ thống hỗ trợ kết hợp; nếu giao diện yêu cầu chỉ chọn đúng một phương thức, điều kiện phải diễn đạt bằng tuyển loại trừ \(P\oplus Q\).

### Kéo theo và tương đương

Mệnh đề \(P\rightarrow Q\) chỉ sai trong trường hợp \(P\) đúng nhưng \(Q\) sai. Khi \(P\) sai, mệnh đề kéo theo vẫn đúng theo định nghĩa logic. Đây là điểm quan trọng khi dùng kéo theo để diễn đạt hợp đồng.

Ví dụ: “Nếu một giao dịch được chấp nhận thì số tiền phải dương”:

\[
Accepted \rightarrow AmountPositive.
\]

Phát biểu này không khẳng định rằng mọi giao dịch có số tiền dương đều được chấp nhận. Điều ngược lại là một mệnh đề khác:

\[
AmountPositive \rightarrow Accepted.
\]

Hai chiều kết hợp thành tương đương:

\[
Accepted \leftrightarrow AmountPositive.
\]

Chỉ dùng tương đương khi hai điều kiện thực sự cần bảo đảm lẫn nhau.

## 3. Chuyển câu tiếng Việt thành biểu thức logic

Khi đọc một yêu cầu, trước hết hãy xác định chính xác điều kiện nguyên tử và quan hệ giữa chúng. Một số cấu trúc ngôn ngữ thường gặp:

| Cách diễn đạt | Biểu thức | Cách đọc |
|---|---|---|
| \(P\) và \(Q\) | \(P\land Q\) | Cả hai cùng phải đúng |
| \(P\) hoặc \(Q\) | \(P\lor Q\) | Ít nhất một điều kiện đúng |
| Không \(P\) | \(\neg P\) | \(P\) sai |
| Nếu \(P\) thì \(Q\) | \(P\rightarrow Q\) | \(P\) là điều kiện đủ để yêu cầu \(Q\) |
| \(P\) chỉ khi \(Q\) | \(P\rightarrow Q\) | \(Q\) là điều kiện cần của \(P\) |
| \(P\) khi \(Q\) | \(Q\rightarrow P\) | \(Q\) xảy ra thì \(P\) phải đúng |
| \(P\) khi và chỉ khi \(Q\) | \(P\leftrightarrow Q\) | Hai điều kiện tương đương |
| Không \(P\) cũng không \(Q\) | \(\neg P\land\neg Q\) | Cả hai đều sai |

Hai cụm “\(P\) chỉ khi \(Q\)” và “\(P\) khi \(Q\)” rất dễ bị đảo. Hãy thử kiểm tra bằng câu hỏi: nếu \(P\) xảy ra thì \(Q\) có bắt buộc phải xảy ra không? Nếu có, biểu thức là \(P\rightarrow Q\).

Ví dụ:

- “Chỉ người dùng đã xác thực mới được tải báo cáo” đặt \(D\) là “người dùng tải báo cáo” và \(A\) là “người dùng đã xác thực”. Điều kiện cần là \(D\rightarrow A\).
- “Người dùng có thể tải báo cáo nếu đã xác thực và có quyền” có thể được mô tả bằng điều kiện cho phép \(A\land R\), nếu yêu cầu định nghĩa rằng hai điều kiện đó đủ để cấp quyền tải.
- “Tài khoản bị khóa hoặc mật khẩu sai thì từ chối đăng nhập” với \(L\) là tài khoản bị khóa và \(W\) là mật khẩu sai, điều kiện từ chối là \(L\lor W\).

Nếu câu yêu cầu có từ mơ hồ như “hoặc”, “được phép”, “có thể” hay “chỉ khi”, cần xác định ý nghĩa nghiệp vụ trước khi viết biểu thức. Ký hiệu toán học làm rõ một cách hiểu đã chọn; nó không tự quyết định thay người viết yêu cầu.

## 4. Biểu thức logic trong mã điều kiện

Trong nhiều ngôn ngữ lập trình, điều kiện của **if**, **while**, toán tử điều kiện và các phép kiểm tra hợp lệ đều được tính thành giá trị Boolean.

| Logic | Ví dụ mã | Ý nghĩa |
|---|---|---|
| \(P\land Q\) | **p && q** | Chỉ đúng khi cả **p** và **q** đúng |
| \(P\lor Q\) | **p || q** | Đúng khi ít nhất một điều kiện đúng |
| \(\neg P\) | **!p** | Đảo giá trị Boolean |
| \(P\rightarrow Q\) | **if (p) { assert(q); }** | Khi **p** đúng, kiểm tra hoặc bảo đảm **q** |
| \(P\leftrightarrow Q\) | **p == q** với hai toán hạng Boolean | Hai giá trị Boolean bằng nhau |

Ví dụ kiểm tra điều kiện rút tiền:

~~~java
boolean canWithdraw =
    accountIsActive
    && userIsAuthenticated
    && amount > 0
    && balance >= amount;

if (canWithdraw) {
    withdraw(amount);
}
~~~

Gọi:

- \(A\): tài khoản đang hoạt động.
- \(U\): người dùng đã xác thực.
- \(M\): số tiền rút dương.
- \(B\): số dư đủ để rút.

Điều kiện cho phép là:

\[
CanWithdraw = A\land U\land M\land B.
\]

Nếu bất kỳ mệnh đề nào sai, biểu thức hội sai và nhánh rút tiền không được thực hiện. Đặc tả này vẫn cần những quy tắc khác như cập nhật số dư nguyên tử và xử lý lỗi giao dịch; biểu thức Boolean chỉ mô tả điều kiện cho phép ở mức đã nêu.

### Thứ tự ưu tiên và dấu ngoặc

Các ngôn ngữ lập trình có quy tắc ưu tiên toán tử riêng. Trong nhiều ngôn ngữ, phủ định được tính trước hội, hội trước tuyển. Dù vậy, khi biểu thức có nhiều phép toán, nên dùng dấu ngoặc để thể hiện nhóm điều kiện theo ý nghĩa nghiệp vụ.

Hai biểu thức sau không tương đương:

\[
P\land(Q\lor R)
\]

và

\[
(P\land Q)\lor R.
\]

Chẳng hạn, “được truy cập nếu người dùng là quản trị viên, hoặc là chủ sở hữu và tài nguyên đang mở” có thể mang hai cách hiểu khác nhau tùy vị trí của từ “hoặc”. Viết ngoặc và đặt tên điều kiện sẽ giúp người đọc kiểm tra đúng nhóm.

### Đánh giá ngắn mạch

Một số ngôn ngữ dùng đánh giá ngắn mạch cho **&&** và **||**: toán hạng thứ hai chỉ được đánh giá khi cần thiết để xác định kết quả. Ví dụ:

~~~java
if (items != null && index >= 0 && index < items.length) {
    use(items[index]);
}
~~~

Điều kiện **items != null** đứng trước để bảo đảm có thể kiểm tra độ dài mảng ở bước sau. Với phép hội, nếu một vế sai thì toàn biểu thức đã sai; các vế còn lại không cần được đánh giá trong cơ chế ngắn mạch.

Tính tương đương logic chỉ xét giá trị đúng/sai. Nếu một biểu thức có lời gọi hàm gây tác dụng phụ, ném ngoại lệ hoặc phụ thuộc trạng thái, thay đổi thứ tự đánh giá có thể làm thay đổi hành vi chương trình dù biểu thức Boolean có vẻ tương đương. Vì vậy, nên giữ các điều kiện thuần kiểm tra và tách tác dụng phụ thành câu lệnh riêng.

## 5. Dùng luật logic để biến đổi và đơn giản hóa điều kiện

Các luật tương đương cho phép viết lại điều kiện dễ đọc hơn hoặc thể hiện trực tiếp lý do từ chối. Hai biểu thức tương đương khi chúng có cùng giá trị chân trị với mọi cách gán giá trị cho các mệnh đề thành phần.

Một số luật quan trọng:

| Luật | Tương đương |
|---|---|
| Phủ định kép | \(\neg(\neg P)\equiv P\) |
| Giao hoán | \(P\land Q\equiv Q\land P\); \(P\lor Q\equiv Q\lor P\) |
| Kết hợp | \((P\land Q)\land R\equiv P\land(Q\land R)\) |
| Phân phối | \(P\land(Q\lor R)\equiv(P\land Q)\lor(P\land R)\) |
| De Morgan | \(\neg(P\land Q)\equiv\neg P\lor\neg Q\) |
| De Morgan | \(\neg(P\lor Q)\equiv\neg P\land\neg Q\) |
| Kéo theo | \(P\rightarrow Q\equiv\neg P\lor Q\) |

Với ví dụ quyền truy cập, điều kiện cho phép là:

\[
Allow=A\land R\land E.
\]

Phủ định của điều kiện này là:

\[
\neg Allow=\neg A\lor\neg R\lor\neg E.
\]

Do đó, điều kiện từ chối là “chưa xác thực hoặc không có quyền hoặc tài nguyên chưa bật”. Cách viết này có thể dùng để tạo thông báo lỗi cụ thể, nhưng để biết nguyên nhân nào xảy ra, chương trình cần kiểm tra từng điều kiện riêng.

Ví dụ chuyển điều kiện:

~~~java
if (!(authenticated && authorized)) {
    deny();
}
~~~

có cùng giá trị Boolean với:

~~~java
if (!authenticated || !authorized) {
    deny();
}
~~~

Phép biến đổi dựa trên luật De Morgan. Nếu các toán hạng có tác dụng phụ, cần xem xét thứ tự và số lần đánh giá trước khi coi hai đoạn mã là thay thế an toàn.

## 6. Đặc tả chương trình bằng điều kiện

Một **đặc tả chương trình** mô tả chương trình phải thỏa mãn điều gì. Đặc tả tốt nêu rõ điều kiện đầu vào, kết quả mong muốn và những thuộc tính phải luôn được duy trì.

### Tiền điều kiện và hậu điều kiện

- **Tiền điều kiện** (precondition) là điều phải đúng trước khi thực hiện thao tác.
- **Hậu điều kiện** (postcondition) là điều phải đúng sau khi thao tác hoàn tất, với giả định tiền điều kiện được thỏa mãn.

Ký hiệu bộ ba Hoare:

\[
\{P\}\ C\ \{Q\}
\]

được đọc là: nếu tiền điều kiện \(P\) đúng trước khi chạy câu lệnh \(C\), và \(C\) kết thúc, thì hậu điều kiện \(Q\) đúng sau khi chạy. Đây là cách diễn đạt tính đúng đắn từng phần; để kết luận tính đúng đắn toàn phần còn phải chứng minh chương trình kết thúc.

Ví dụ phép chia trên số thực:

\[
\{d\neq 0\}\ q:=a/d\ \{q=a/d\}.
\]

Tiền điều kiện loại trường hợp mẫu số bằng không. Hậu điều kiện mô tả kết quả theo phép chia trên số thực. Nếu triển khai phép chia số nguyên, cần đặc tả riêng quy tắc làm tròn và kiểu dữ liệu.

### Ví dụ: truy cập phần tử mảng

Giả sử **items** là mảng không rỗng hoặc có thể rỗng, và **index** là số nguyên. Để truy cập **items[index]** an toàn, tiền điều kiện cần là:

\[
items\neq null
\land 0\leq index
\land index<length(items).
\]

Mã tương ứng:

~~~java
if (items != null && index >= 0 && index < items.length) {
    Object value = items[index];
    process(value);
}
~~~

Mỗi vế có vai trò riêng: kiểm tra tham chiếu khác **null**, kiểm tra chỉ số không âm và kiểm tra chỉ số nhỏ hơn độ dài. Nếu thiếu một trong các điều kiện này, có thể xảy ra lỗi truy cập.

### Ví dụ: chứng minh kết quả của nhánh điều kiện

Xét đoạn giả mã trên số nguyên toán học:

~~~text
if x >= 0:
    y := x
else:
    y := -x
~~~

Ta muốn hậu điều kiện \(y=|x|\). Xét hai trường hợp:

1. Nếu \(x\geq 0\), nhánh đầu gán \(y=x\), nên \(y=|x|\).
2. Nếu \(x<0\), nhánh sau gán \(y=-x\), nên \(y=|x|\).

Hai trường hợp bao phủ mọi số nguyên \(x\), vì \(x\geq 0\lor x<0\) luôn đúng. Do đó, đoạn lệnh thỏa mãn:

\[
\{true\}\ C\ \{y=|x|\}.
\]

Trong một ngôn ngữ có số nguyên độ rộng cố định, phép đổi dấu có thể tràn tại giá trị nhỏ nhất của kiểu số. Khi đặc tả cho mã thực thi, phải bổ sung giới hạn kiểu dữ liệu hoặc xử lý trường hợp tràn.

## 7. Bất biến và điều kiện của vòng lặp

Một **bất biến vòng lặp** là mệnh đề phải đúng trước lần lặp đầu tiên và tiếp tục đúng sau mỗi lần lặp. Nó giúp mô tả trạng thái trung gian và chứng minh vòng lặp duy trì tính chất cần thiết.

Xét giả mã tính tổng các số từ \(1\) đến \(n\), với \(n\geq 0\):

~~~text
sum := 0
i := 0
while i < n:
    i := i + 1
    sum := sum + i
~~~

Một bất biến phù hợp là:

\[
0\leq i\leq n
\quad\land\quad
sum=\sum_{k=1}^{i}k.
\]

Ta kiểm tra ba phần:

- **Khởi tạo:** ban đầu \(i=0\), \(sum=0\); tổng rỗng bằng \(0\), nên bất biến đúng.
- **Duy trì:** nếu bất biến đúng và điều kiện vòng lặp \(i<n\) đúng, sau khi tăng \(i\) thêm \(1\) và cộng giá trị mới vào **sum**, tổng vẫn bằng tổng từ \(1\) đến \(i\) mới.
- **Kết thúc:** khi vòng lặp dừng, điều kiện \(i<n\) sai, tức \(i\geq n\). Kết hợp với bất biến \(i\leq n\), suy ra \(i=n\), do đó **sum** là tổng từ \(1\) đến \(n\).

Bất biến là một mệnh đề về trạng thái chương trình. Các biểu thức so sánh và phép hội trong bất biến cho biết điều kiện nào phải cùng đúng ở mọi thời điểm được quy định.

## 8. Kiểm tra tính nhất quán của đặc tả

Một biểu thức điều kiện có thể là:

- **Đúng với mọi trường hợp** (hằng đúng), ví dụ \(P\lor\neg P\).
- **Sai với mọi trường hợp** (mâu thuẫn), ví dụ \(P\land\neg P\).
- **Đúng với ít nhất một cách gán** (thỏa được).

Khi kiểm tra yêu cầu, cần phát hiện cả đặc tả không thể thỏa mãn. Ví dụ:

\[
(age\geq 18)\land(age<18)
\]

không thể đúng với cùng một giá trị **age**. Nếu đây là điều kiện bắt buộc để hoàn thành một thao tác, không trạng thái nào có thể được chấp nhận.

Ngược lại, điều kiện:

\[
(age\geq 18)\lor(age<18)
\]

đúng với mọi số tuổi thực; nó không giới hạn tuổi. Hai biểu thức trông gần giống nhau nhưng có ý nghĩa hoàn toàn khác.

Với số lượng mệnh đề nguyên tử nhỏ, có thể lập bảng chân trị để kiểm tra mọi tổ hợp. Với biểu thức lớn hơn, có thể phân tích theo nhóm, dùng các luật tương đương hoặc công cụ kiểm tra logic. Dù dùng cách nào, phải bảo đảm các mệnh đề nguyên tử và miền giá trị của chúng được định nghĩa rõ.

## 9. Từ đặc tả đến kiểm thử

Logic cũng giúp thiết kế ca kiểm thử. Mỗi mệnh đề nguyên tử đại diện cho một điều kiện có thể đúng hoặc sai; bảng chân trị cho biết những tổ hợp nào làm biểu thức tổng thể đúng.

Với điều kiện rút tiền \(A\land U\land M\land B\), ca kiểm thử cần bao phủ:

- Tất cả điều kiện đều đúng: thao tác được phép.
- Lần lượt từng điều kiện sai trong khi các điều kiện còn lại đúng: thao tác bị từ chối.
- Các trường hợp biên của từng điều kiện, ví dụ **amount = 0**, **balance = amount**, tài khoản vừa bị khóa hoặc quyền vừa bị thu hồi.

Với \(k\) mệnh đề Boolean độc lập, bảng chân trị đầy đủ có \(2^k\) dòng. Khi \(k\) lớn, kiểm thử tất cả tổ hợp có thể tốn kém; ta có thể ưu tiên các trường hợp biên, từng điều kiện độc lập và những tổ hợp có rủi ro cao. Cần nhớ rằng kiểm thử không thay thế chứng minh, nhưng nó giúp phát hiện nhiều lỗi triển khai và hiểu sai đặc tả.

Một quy trình thực hành hữu ích:

1. Viết yêu cầu bằng câu ngắn, xác định chủ thể và hành động.
2. Đặt tên cho từng điều kiện nguyên tử và xác định khi nào điều kiện đó đúng.
3. Chuyển các từ “và”, “hoặc”, “không”, “nếu”, “chỉ khi” thành phép toán logic thích hợp.
4. Thêm dấu ngoặc để thể hiện nhóm điều kiện.
5. Kiểm tra bảng chân trị, trường hợp biên và khả năng mâu thuẫn.
6. Chuyển biểu thức thành điều kiện mã và đặc tả tiền điều kiện/hậu điều kiện.
7. Tạo ca kiểm thử cho trường hợp chấp nhận, từ chối và các giá trị biên.

## 10. Bài tập tự kiểm tra

**Bài 1.** Một tài liệu được tải xuống khi người dùng đã đăng nhập (\(A\)), có quyền đọc (\(R\)) và tài liệu được công khai (\(P\)). Hãy viết điều kiện cho phép tải.

**Bài 2.** Gọi \(L\) là “tài khoản bị khóa”, \(W\) là “mật khẩu sai”. Hãy viết điều kiện từ chối đăng nhập và biến đổi nó bằng luật De Morgan từ điều kiện cho phép đăng nhập.

**Bài 3.** Diễn đạt “một giao dịch được chấp nhận chỉ khi số tiền dương” bằng phép kéo theo. Giải thích vì sao không thể tự động đảo chiều mệnh đề.

**Bài 4.** Tìm xem điều kiện \((x>10)\land(x\leq 10)\) có thỏa được hay không.

**Bài 5.** Với đoạn lệnh **if x >= 0 then y := x else y := -x**, nêu tiền đề và hậu đề đủ để đặc tả việc tính giá trị tuyệt đối trên số nguyên toán học.

### Đáp án gợi ý

1. \(Allow=A\land R\land P\).
2. Điều kiện cho phép là \(\neg L\land\neg W\). Phủ định của nó là \(L\lor W\), nên từ chối khi tài khoản bị khóa hoặc mật khẩu sai.
3. Gọi \(T\) là giao dịch được chấp nhận và \(M\) là số tiền dương. Mệnh đề là \(T\rightarrow M\). Nó không khẳng định \(M\rightarrow T\); số tiền dương có thể chưa đủ vì còn những điều kiện khác.
4. Không thỏa được: không có giá trị \(x\) nào vừa lớn hơn \(10\) vừa nhỏ hơn hoặc bằng \(10\).
5. Có thể dùng \(\{true\}\ C\ \{y=|x|\}\), với giả định số nguyên toán học và phép đổi dấu không tràn.

## Kết luận

Logic mệnh đề biến những yêu cầu điều kiện thành biểu thức có thể phân tích và kiểm tra. Phép hội, tuyển, phủ định, kéo theo và tương đương giúp diễn đạt chính xác các quy tắc nghiệp vụ; bảng chân trị và luật tương đương hỗ trợ phát hiện lỗi, đơn giản hóa điều kiện và kiểm tra tính nhất quán. Khi kết hợp tiền điều kiện, hậu điều kiện và bất biến, ta có cơ sở toán học để mô tả hành vi chương trình và lập luận về tính đúng đắn của nó.
