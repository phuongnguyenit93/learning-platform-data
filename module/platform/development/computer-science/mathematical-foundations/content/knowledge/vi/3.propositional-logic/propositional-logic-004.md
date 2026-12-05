# Phép tương đương và phát biểu hai chiều

Trong logic mệnh đề, nhiều phát biểu được liên kết bằng quan hệ “nếu và chỉ nếu”. Quan hệ này diễn đạt rằng hai mệnh đề luôn có cùng giá trị đúng sai: mệnh đề thứ nhất kéo theo mệnh đề thứ hai, đồng thời mệnh đề thứ hai cũng kéo theo mệnh đề thứ nhất. Đây là **phép tương đương** hay **phép kéo theo hai chiều**, thường được ký hiệu là \(P \leftrightarrow Q\).

Phép tương đương giúp mô tả chính xác định nghĩa, điều kiện cần và đủ, đặc tả hành vi chương trình và các phép biến đổi biểu thức Boolean. Khi học chủ đề này trong nền tảng toán học cho khoa học máy tính, mục tiêu không chỉ là đọc đúng ký hiệu mà còn biết chứng minh cả hai chiều, nhận diện giả định của miền xét và dùng các luật tương đương để phân tích điều kiện trong chương trình.

## 1. Ôn lại mệnh đề và phép kéo theo

**Mệnh đề** là một phát biểu có giá trị chân lý xác định: đúng hoặc sai. Ta thường dùng các chữ \(P\), \(Q\), \(R\) để đại diện cho mệnh đề.

Ví dụ:

- \(P\): “Số nguyên \(n\) là số chẵn”.
- \(Q\): “\(n\) chia hết cho 2”.
- \(R\): “Người dùng đã xác thực”.
- \(S\): “Người dùng có quyền truy cập tài nguyên”.

Phép kéo theo \(P \rightarrow Q\) được đọc là “nếu \(P\) thì \(Q\)”. Nó chỉ sai khi \(P\) đúng nhưng \(Q\) sai. Bảng chân trị:

| \(P\) | \(Q\) | \(P \rightarrow Q\) |
|---|---|---|
| Đúng | Đúng | Đúng |
| Đúng | Sai | Sai |
| Sai | Đúng | Đúng |
| Sai | Sai | Đúng |

Khi \(P\) sai, mệnh đề kéo theo vẫn đúng theo định nghĩa của logic mệnh đề. Điều này không có nghĩa là \(P\) đã xảy ra; nó chỉ nói rằng không có trường hợp \(P\) đúng mà \(Q\) sai.

Phép kéo theo có hướng. Nói \(P \rightarrow Q\) không tự động cho phép kết luận \(Q \rightarrow P\). Chẳng hạn, “nếu một số chia hết cho 4 thì số đó chẵn” là đúng, nhưng “nếu một số chẵn thì số đó chia hết cho 4” là sai: số 6 là phản ví dụ.

## 2. Phép tương đương hai chiều

### 2.1. Định nghĩa và bảng chân trị

Phép tương đương \(P \leftrightarrow Q\) được đọc là:

- “\(P\) khi và chỉ khi \(Q\)”;
- “\(P\) nếu và chỉ nếu \(Q\)”;
- “\(P\) đúng khi và chỉ khi \(Q\) đúng”.

Mệnh đề này đúng khi \(P\) và \(Q\) có cùng giá trị chân lý, và sai khi chúng khác nhau.

| \(P\) | \(Q\) | \(P \rightarrow Q\) | \(Q \rightarrow P\) | \(P \leftrightarrow Q\) |
|---|---|---|---|---|
| Đúng | Đúng | Đúng | Đúng | Đúng |
| Đúng | Sai | Sai | Đúng | Sai |
| Sai | Đúng | Đúng | Sai | Sai |
| Sai | Sai | Đúng | Đúng | Đúng |

Từ bảng chân trị, ta thấy tương đương đúng ở hai trường hợp: cả hai mệnh đề đều đúng hoặc cả hai đều sai. Vì thế, tương đương có thể được định nghĩa bằng hai phép kéo theo:

\[
P \leftrightarrow Q
\equiv
(P \rightarrow Q) \land (Q \rightarrow P).
\]

Ký hiệu \(\land\) là phép hội (“và”). Công thức nói rằng để có tương đương, cả chiều thuận và chiều đảo đều phải đúng.

Một cách viết khác là:

\[
P \leftrightarrow Q
\equiv
(P \land Q) \lor (\neg P \land \neg Q).
\]

Ở đây, \(\neg P\) là phủ định của \(P\), còn \(\lor\) là phép tuyển (“hoặc”). Công thức cho thấy hai mệnh đề tương đương khi cả hai cùng đúng hoặc cùng sai.

### 2.2. Phân biệt một phát biểu tương đương với hai công thức tương đương logic

Cần phân biệt hai cách dùng có liên quan:

1. \(P \leftrightarrow Q\) là một **mệnh đề ghép**. Giá trị đúng sai của nó được xét trong một cách gán giá trị cụ thể cho \(P\) và \(Q\).
2. \(P \equiv Q\) thường được dùng để chỉ **hai công thức tương đương logic**: chúng có cùng giá trị chân lý trong mọi cách gán giá trị cho các biến mệnh đề.

Ví dụ, với một cách gán cụ thể \(P=\text{Đúng}\), \(Q=\text{Đúng}\), thì \(P \leftrightarrow Q\) đúng. Điều đó chưa đủ để nói hai công thức \(P\) và \(Q\) tương đương logic; muốn kết luận \(P \equiv Q\), ta phải xét mọi cách gán.

Nói cách khác:

\[
P \equiv Q
\quad \text{khi và chỉ khi} \quad
P \leftrightarrow Q \text{ là hằng đúng.}
\]

Một **hằng đúng** (tautology) là công thức đúng với mọi cách gán giá trị chân lý. Một **mâu thuẫn** (contradiction) là công thức sai với mọi cách gán.

### 2.3. Ví dụ về tương đương logic

Xét hai công thức:

\[
P \rightarrow Q
\qquad\text{và}\qquad
\neg P \lor Q.
\]

Chúng tương đương logic vì cả hai chỉ sai trong cùng một trường hợp duy nhất: \(P\) đúng và \(Q\) sai. Do đó:

\[
P \rightarrow Q \equiv \neg P \lor Q.
\]

Ta có thể kiểm tra bằng bảng:

| \(P\) | \(Q\) | \(P \rightarrow Q\) | \(\neg P \lor Q\) |
|---|---|---|---|
| Đúng | Đúng | Đúng | Đúng |
| Đúng | Sai | Sai | Sai |
| Sai | Đúng | Đúng | Đúng |
| Sai | Sai | Đúng | Đúng |

Hai cột cuối giống hệt nhau, vì vậy hai công thức tương đương logic.

## 3. Điều kiện cần, điều kiện đủ và “khi và chỉ khi”

Phát biểu hai chiều gắn trực tiếp với hai khái niệm thường gặp trong toán học.

Nếu \(P \rightarrow Q\) đúng:

- \(P\) là **điều kiện đủ** để có \(Q\): chỉ cần \(P\) đúng thì \(Q\) phải đúng.
- \(Q\) là **điều kiện cần** của \(P\): nếu \(P\) đúng thì \(Q\) không thể sai.

Nếu \(P \leftrightarrow Q\) đúng, ta có cả hai chiều. Vì vậy:

- \(P\) là điều kiện cần và đủ của \(Q\).
- \(Q\) là điều kiện cần và đủ của \(P\).

Có thể ghi nhớ bằng cách đọc đúng chiều mũi tên:

| Quan hệ | Cách đọc về điều kiện |
|---|---|
| \(P \rightarrow Q\) | \(P\) đủ cho \(Q\); \(Q\) cần cho \(P\) |
| \(Q \rightarrow P\) | \(Q\) đủ cho \(P\); \(P\) cần cho \(Q\) |
| \(P \leftrightarrow Q\) | Mỗi mệnh đề vừa cần vừa đủ cho mệnh đề còn lại |

Ví dụ, với \(n\) là số nguyên:

“\(n\) là số chẵn khi và chỉ khi \(n\) chia hết cho 2.”

Đặt:

- \(P\): \(n\) là số chẵn.
- \(Q\): \(n\) chia hết cho 2.

Theo định nghĩa số chẵn, \(P\) đúng khi và chỉ khi tồn tại số nguyên \(k\) sao cho \(n=2k\). Điều này cũng chính là điều kiện chia hết cho 2. Hai chiều đều được bảo đảm nên có thể phát biểu \(P \leftrightarrow Q\).

### 3.1. Chú ý miền xét và giả định

Một phát biểu có thể đúng trong miền này nhưng sai trong miền khác. Ví dụ, với \(x\) là số nguyên:

\[
x > 0 \leftrightarrow x \geq 1
\]

là đúng, vì số nguyên dương nhỏ nhất là 1. Nhưng nếu \(x\) là số thực, phát biểu này không đúng: \(x=0.5\) làm \(x>0\) đúng nhưng \(x\geq1\) sai.

Vì vậy, khi viết hoặc chứng minh tương đương, phải nói rõ miền của biến và các giả định liên quan. Trong lập trình, kiểu dữ liệu, giá trị null, giới hạn đầu vào và quy tắc làm tròn đều có thể làm thay đổi tính đúng của một phát biểu.

### 3.2. Ví dụ trong đặc tả quyền truy cập

Giả sử quy tắc nghiệp vụ quy định người dùng được truy cập tài nguyên khi và chỉ khi họ đã xác thực và có quyền tương ứng. Đặt:

- \(A\): người dùng đã xác thực;
- \(B\): người dùng có quyền trên tài nguyên;
- \(C\): yêu cầu truy cập được chấp nhận.

Đặc tả là:

\[
C \leftrightarrow (A \land B).
\]

Chiều thuận \(C \rightarrow (A \land B)\) bảo đảm hệ thống không chấp nhận yêu cầu nếu thiếu xác thực hoặc thiếu quyền. Chiều đảo \((A \land B) \rightarrow C\) bảo đảm khi cả hai điều kiện được thỏa thì yêu cầu được chấp nhận, nếu không có điều kiện bổ sung nào khác trong đặc tả.

Nếu chỉ chứng minh chiều thuận, ta mới biết hệ thống không cấp quyền sai; ta chưa chứng minh rằng người dùng hợp lệ sẽ được cấp quyền. Nếu chỉ chứng minh chiều đảo, ta biết người đủ điều kiện được cấp quyền nhưng chưa loại trừ việc người không đủ điều kiện cũng được cấp quyền.

## 4. Cách chứng minh một phát biểu hai chiều

Để chứng minh \(P \leftrightarrow Q\), cách trực tiếp và rõ ràng nhất là chia bài chứng minh thành hai phần độc lập:

1. **Chiều thuận:** giả sử \(P\) đúng, suy ra \(Q\). Đây là chứng minh \(P \rightarrow Q\).
2. **Chiều đảo:** giả sử \(Q\) đúng, suy ra \(P\). Đây là chứng minh \(Q \rightarrow P\).

Có thể trình bày theo mẫu:

    Chứng minh P khi và chỉ khi Q.

    Chiều thuận (P suy ra Q):
      Giả sử P đúng.
      Từ giả thiết và các định nghĩa, suy ra ...
      Do đó Q đúng.

    Chiều đảo (Q suy ra P):
      Giả sử Q đúng.
      Từ giả thiết và các định nghĩa, suy ra ...
      Do đó P đúng.

    Hai chiều đều đúng, vậy P tương đương Q.

Khi một chiều khó chứng minh trực tiếp, có thể dùng phản đảo. Mệnh đề \(P \rightarrow Q\) tương đương với \(\neg Q \rightarrow \neg P\). Tuy nhiên, phản đảo không phải là đảo chiều: \(Q \rightarrow P\) không tương đương với \(P \rightarrow Q\) nói chung.

### 4.1. Ví dụ chứng minh: số nguyên \(n\) chẵn khi và chỉ khi \(n^2\) chẵn

Ta chứng minh:

\[
n \text{ chẵn} \leftrightarrow n^2 \text{ chẵn},
\qquad n \in \mathbb{Z}.
\]

**Chiều thuận:** giả sử \(n\) chẵn. Khi đó tồn tại \(k \in \mathbb{Z}\) sao cho \(n=2k\). Suy ra:

\[
n^2=(2k)^2=4k^2=2(2k^2).
\]

Vì \(2k^2\) là số nguyên nên \(n^2\) chẵn.

**Chiều đảo:** giả sử \(n^2\) chẵn. Ta chứng minh phản đảo của chiều này: nếu \(n\) lẻ thì \(n^2\) lẻ. Thật vậy, nếu \(n\) lẻ thì tồn tại \(k \in \mathbb{Z}\) sao cho \(n=2k+1\). Khi đó:

\[
\begin{aligned}
n^2
&=(2k+1)^2\\
&=4k^2+4k+1\\
&=2(2k^2+2k)+1.
\end{aligned}
\]

Biểu thức cuối có dạng \(2m+1\) với \(m\) nguyên nên là số lẻ. Do đó \(n\) lẻ kéo theo \(n^2\) lẻ. Theo phản đảo, nếu \(n^2\) chẵn thì \(n\) không lẻ. Vì mọi số nguyên đều chẵn hoặc lẻ, suy ra \(n\) chẵn.

Hai chiều đều đúng, nên phát biểu đã được chứng minh.

### 4.2. Tương đương trong ngôn ngữ tập hợp

Với hai tập hợp \(A\) và \(B\), ta có:

\[
x \in A \cap B
\leftrightarrow
(x \in A \land x \in B).
\]

Đây là cách diễn đạt định nghĩa giao của hai tập hợp. Tương tự, hai tập hợp bằng nhau khi và chỉ khi chúng có cùng các phần tử:

\[
A=B
\leftrightarrow
\forall x\;(x\in A \leftrightarrow x\in B).
\]

Để chứng minh \(A=B\), có thể chứng minh hai bao hàm \(A\subseteq B\) và \(B\subseteq A\). Đây chính là cấu trúc hai chiều ở mức tập hợp.

## 5. Các luật tương đương logic thường dùng

Luật tương đương cho phép thay một công thức bằng công thức khác có cùng giá trị chân lý trong mọi cách gán. Nhờ đó, ta có thể rút gọn điều kiện, chuẩn hóa biểu thức và chứng minh hai cách mô tả là như nhau.

| Luật | Dạng tương đương |
|---|---|
| Phủ định kép | \(\neg(\neg P) \equiv P\) |
| Giao hoán | \(P \land Q \equiv Q \land P\); \(P \lor Q \equiv Q \lor P\) |
| Kết hợp | \((P \land Q)\land R \equiv P\land(Q\land R)\); tương tự với \(\lor\) |
| Phân phối | \(P\land(Q\lor R)\equiv(P\land Q)\lor(P\land R)\) |
| De Morgan | \(\neg(P\land Q)\equiv\neg P\lor\neg Q\) |
| De Morgan | \(\neg(P\lor Q)\equiv\neg P\land\neg Q\) |
| Kéo theo | \(P\rightarrow Q\equiv\neg P\lor Q\) |
| Tương đương | \(P\leftrightarrow Q\equiv(P\rightarrow Q)\land(Q\rightarrow P)\) |
| Hấp thụ | \(P\land(P\lor Q)\equiv P\); \(P\lor(P\land Q)\equiv P\) |

Các luật khác như đồng nhất, thống trị, lũy đẳng và bù cũng thường được dùng:

\[
\begin{aligned}
P\land \text{Đúng} &\equiv P, &
P\lor \text{Sai} &\equiv P,\\
P\lor \text{Đúng} &\equiv \text{Đúng}, &
P\land \text{Sai} &\equiv \text{Sai},\\
P\land P &\equiv P, &
P\lor P &\equiv P,\\
P\land\neg P &\equiv \text{Sai}, &
P\lor\neg P &\equiv \text{Đúng}.
\end{aligned}
\]

### 5.1. Chứng minh bằng biến đổi tương đương

Xét biểu thức:

\[
(A\land B)\lor(A\land\neg B).
\]

Áp dụng luật phân phối:

\[
\begin{aligned}
(A\land B)\lor(A\land\neg B)
&\equiv A\land(B\lor\neg B)\\
&\equiv A\land\text{Đúng}\\
&\equiv A.
\end{aligned}
\]

Vậy:

\[
(A\land B)\lor(A\land\neg B)\equiv A.
\]

Ta đã chứng minh hai biểu thức tương đương bằng một chuỗi thay thế theo các luật đã biết. Mỗi bước phải giữ nguyên giá trị chân lý trong mọi cách gán.

### 5.2. Chứng minh bằng bảng chân trị

Với một số lượng biến mệnh đề nhỏ, bảng chân trị là cách kiểm tra trực tiếp. Muốn chứng minh \(F\equiv G\), lập bảng cho mọi cách gán của các biến xuất hiện trong hai công thức rồi so sánh hai cột kết quả.

Nếu có \(n\) biến mệnh đề độc lập, bảng đầy đủ có \(2^n\) dòng. Cách này dễ kiểm tra với vài biến nhưng tăng nhanh khi số biến lớn. Với biểu thức phức tạp, có thể kết hợp bảng chân trị, luật tương đương và các phương pháp chứng minh khác.

## 6. Ứng dụng trong khoa học máy tính

### 6.1. Đặc tả và kiểm tra điều kiện chương trình

Trong chương trình, biểu thức Boolean thường mô tả điều kiện trước, điều kiện sau hoặc trạng thái hợp lệ. Khi yêu cầu nghiệp vụ nói “trạng thái hợp lệ khi và chỉ khi tất cả điều kiện bắt buộc đều được thỏa”, đó là một đặc tả hai chiều.

Ví dụ, với các biến Boolean authenticated và has_permission, ta muốn:

    def can_access(authenticated, has_permission):
        return authenticated and has_permission

Đặc tả logic:

\[
\text{canAccess} \leftrightarrow
(\text{authenticated}\land\text{hasPermission}).
\]

Khi kiểm tra triển khai, cần xác nhận:

- Nếu hàm trả về True, cả hai điều kiện phải đúng.
- Nếu cả hai điều kiện đúng, hàm phải trả về True.

Hai yêu cầu tương ứng với hai chiều của phép tương đương. Chỉ kiểm tra trường hợp hàm từ chối truy cập chưa đủ để chứng minh hàm xử lý đúng mọi trường hợp hợp lệ.

### 6.2. Rút gọn điều kiện Boolean

Một điều kiện dài có thể chứa các nhánh dư thừa. Ví dụ:

    allowed = (is_admin and is_active) or (is_admin and not is_active)

Theo luật phân phối và luật bù:

\[
\begin{aligned}
&(\text{admin}\land\text{active})
\lor(\text{admin}\land\neg\text{active})\\
&\equiv \text{admin}\land
(\text{active}\lor\neg\text{active})\\
&\equiv \text{admin}.
\end{aligned}
\]

Do đó, trong mô hình Boolean thuần túy, biểu thức có thể rút gọn thành:

    allowed = is_admin

Tuy nhiên, khi refactor mã thực tế, cần xác nhận is_active thực sự không có tác dụng phụ và các giá trị đều là Boolean theo giả định. Trong một ngôn ngữ lập trình, toán tử logic có thể trả về toán hạng hoặc thực hiện đánh giá ngắn mạch; biểu thức chứa lời gọi hàm, ngoại lệ hoặc giá trị null cần được xem xét theo ngữ nghĩa của ngôn ngữ.

### 6.3. Mạch logic và thiết kế phần cứng

Phép tương đương có thể được xây dựng từ cổng AND, OR và NOT:

\[
P\leftrightarrow Q
=(P\land Q)\lor(\neg P\land\neg Q).
\]

Mạch này cho đầu ra 1 khi hai đầu vào giống nhau và 0 khi chúng khác nhau. Nó còn được gọi là cổng XNOR. Cổng XOR có hành vi ngược lại: đầu ra 1 khi hai đầu vào khác nhau.

Sự tương đương giữa các biểu thức Boolean cho phép thiết kế nhiều mạch khác nhau nhưng tạo cùng đầu ra với mọi tổ hợp đầu vào. Việc chọn cách triển khai còn phụ thuộc số cổng, độ trễ, công suất và ràng buộc phần cứng.

### 6.4. Kiểm thử các trường hợp

Với hai điều kiện Boolean, có bốn cách gán đầu vào. Có thể liệt kê cả bốn trường hợp để kiểm tra một hàm hoặc một quy tắc đơn giản. Với nhiều điều kiện hơn, số trường hợp tăng theo \(2^n\), vì vậy cần chọn chiến lược kiểm thử phù hợp, kết hợp kiểm thử theo bảng chân trị với phân tích điều kiện và kiểm thử dựa trên đặc tả.

Một điểm quan trọng là tương đương phải được xét trên **miền đầu vào đã xác định**. Nếu chương trình nhận thêm giá trị None, chuỗi rỗng hoặc số nguyên thay cho Boolean, bảng chân trị hai giá trị có thể chưa mô tả hết hành vi thực tế. Cần xác định rõ phép chuyển đổi và quy tắc xử lý những giá trị đó.

## 7. Những lỗi lập luận thường gặp

- **Chỉ chứng minh một chiều:** từ \(P\rightarrow Q\) không thể tự kết luận \(P\leftrightarrow Q\). Phải chứng minh thêm \(Q\rightarrow P\).
- **Đảo chiều kéo theo:** \(P\rightarrow Q\) không đồng nghĩa với \(Q\rightarrow P\). Ví dụ, số chia hết cho 4 là số chẵn, nhưng số chẵn không nhất thiết chia hết cho 4.
- **Nhầm điều kiện cần và đủ:** nếu \(P\rightarrow Q\), thì \(P\) đủ cho \(Q\), còn \(Q\) cần cho \(P\). Cần đọc theo đúng chiều.
- **Quên miền xét:** \(x>0\leftrightarrow x\geq1\) đúng với số nguyên nhưng sai với số thực.
- **Nhầm đúng trong một trường hợp với tương đương logic:** hai công thức cùng đúng trong một phép gán chưa chứng minh chúng có cùng giá trị trong mọi phép gán.
- **Dùng biến đổi không bảo toàn tương đương:** mỗi bước biến đổi phải dựa trên một luật hợp lệ; thay đổi một biểu thức theo trực giác có thể làm đổi điều kiện đúng sai.
- **Bỏ qua ngữ nghĩa của chương trình:** luật Boolean giả định giá trị đúng/sai thuần túy. Ngôn ngữ lập trình có thể có giá trị ba trạng thái, ép kiểu hoặc tác dụng phụ.

## 8. Tự kiểm tra

1. Khi nào \(P\leftrightarrow Q\) nhận giá trị đúng?
2. Viết \(P\leftrightarrow Q\) bằng hai phép kéo theo.
3. Nếu \(P\rightarrow Q\), mệnh đề nào là điều kiện đủ và mệnh đề nào là điều kiện cần?
4. Muốn chứng minh “\(n\) chia hết cho 3 khi và chỉ khi \(n^2\) chia hết cho 3”, cần chứng minh những chiều nào?
5. Vì sao phát biểu \(x>0\leftrightarrow x\geq1\) cần nêu rõ miền xét?
6. Biểu thức \((A\land B)\lor(A\land\neg B)\) tương đương với biểu thức nào?
7. Hai công thức cùng đúng với một cách gán biến có đủ để kết luận chúng tương đương logic không?

**Gợi ý trả lời:**

1. Đúng khi \(P\) và \(Q\) cùng đúng hoặc cùng sai.
2. \((P\rightarrow Q)\land(Q\rightarrow P)\).
3. \(P\) là điều kiện đủ cho \(Q\); \(Q\) là điều kiện cần cho \(P\).
4. Chứng minh chiều \(n\) chia hết cho 3 suy ra \(n^2\) chia hết cho 3, và chiều ngược lại.
5. Vì với số thực, chẳng hạn \(x=0.5\), vế \(x>0\) đúng còn \(x\geq1\) sai; với số nguyên, hai điều kiện tương đương.
6. Tương đương với \(A\).
7. Không. Cần kiểm tra mọi cách gán giá trị của các biến.

## 9. Kết nối với các chủ đề tiếp theo

Phép tương đương hoàn thiện cách diễn đạt quan hệ giữa các mệnh đề: kéo theo mô tả một chiều, còn “khi và chỉ khi” yêu cầu cả hai chiều. Kỹ năng này là nền tảng để phát biểu định nghĩa chính xác, chứng minh hai tập hợp bằng nhau, kiểm tra điều kiện chương trình và biến đổi biểu thức Boolean.

Khi học tiếp về vị từ, lượng từ và kỹ thuật chứng minh, cấu trúc hai chiều vẫn được sử dụng: chứng minh một định nghĩa, một tính chất hoặc một đặc tả thường đòi hỏi chứng minh cả điều kiện thuận và điều kiện đảo. Hãy luôn nêu miền xét, làm rõ giả định và kiểm tra cả hai chiều trước khi kết luận hai phát biểu tương đương.
