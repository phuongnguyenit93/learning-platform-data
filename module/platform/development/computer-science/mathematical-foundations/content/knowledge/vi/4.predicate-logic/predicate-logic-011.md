# Ứng dụng vị từ vào hợp đồng, truy vấn và tính chất dữ liệu

Logic vị từ mở rộng logic mệnh đề bằng cách nói về đối tượng, thuộc tính của đối tượng và quan hệ giữa nhiều đối tượng. Nhờ biến, vị từ và lượng từ, ta có thể mô tả những yêu cầu như “mọi tài khoản có số dư không âm”, “tồn tại một đơn hàng chưa thanh toán” hoặc “mỗi đơn hàng phải tham chiếu đến một khách hàng đang tồn tại”.

Trong khoa học máy tính, những phát biểu như vậy xuất hiện trong hợp đồng của hàm, truy vấn cơ sở dữ liệu, ràng buộc toàn vẹn và kiểm tra chất lượng dữ liệu. Bài học này trình bày cách mô hình hóa chúng bằng logic vị từ, chuyển đổi giữa phát biểu tự nhiên và biểu thức hình thức, rồi liên hệ với SQL và đặc tả chương trình.

## 1. Vị từ mô tả đối tượng và thuộc tính

**Vị từ** là biểu thức có biến, biểu diễn một thuộc tính hoặc quan hệ. Khi thay các biến bằng đối tượng cụ thể, vị từ trở thành mệnh đề có giá trị đúng hoặc sai.

Ví dụ:

- \(Employee(x)\): \(x\) là một nhân viên.
- \(Active(x)\): tài khoản của \(x\) đang hoạt động.
- \(GreaterThan(x,y)\): \(x\) lớn hơn \(y\).
- \(Owns(x,a)\): người \(x\) sở hữu tài khoản \(a\).

Với vị từ \(Employee(x)\), nếu thay \(x\) bằng nhân viên có mã 102 thì ta nhận được một mệnh đề cụ thể. Nếu chưa chỉ định \(x\) hoặc chưa dùng lượng từ để ràng buộc \(x\), biểu thức vẫn còn biến tự do.

### Biến tự do và biến bị ràng buộc

Trong công thức:

\[
Employee(x)\land Salary(x)>0
\]

biến \(x\) là biến tự do. Công thức cho biết điều kiện cần kiểm tra đối với một đối tượng \(x\), nhưng chưa nói công thức đúng với mọi đối tượng hay chỉ một đối tượng nào đó.

Khi viết:

\[
\forall x,\ Employee(x)\Rightarrow Salary(x)>0
\]

biến \(x\) được lượng từ \(\forall\) ràng buộc. Công thức khẳng định mọi nhân viên đều có mức lương dương.

Khi viết:

\[
\exists x,\ Employee(x)\land Salary(x)>0
\]

ta khẳng định tồn tại ít nhất một nhân viên có mức lương dương.

Phạm vi của lượng từ rất quan trọng. Trong:

\[
\forall x\in A,\ P(x)\land Q(x)
\]

cả \(P(x)\) và \(Q(x)\) đều phải đúng với mọi phần tử của \(A\). Còn:

\[
(\forall x\in A,\ P(x))\land Q(y)
\]

chỉ ràng buộc \(x\); biến \(y\) vẫn tự do nếu chưa được lượng từ khác ràng buộc.

## 2. Mô hình hóa yêu cầu bằng lượng từ

Hai lượng từ cơ bản là:

- \(\forall x\in A,\ P(x)\): mọi phần tử thuộc tập \(A\) đều thỏa vị từ \(P\).
- \(\exists x\in A,\ P(x)\): có ít nhất một phần tử thuộc \(A\) thỏa vị từ \(P\).

Khi mô tả hệ thống, nên xác định rõ tập đối tượng mà lượng từ áp dụng. Ví dụ, câu “mọi đơn hàng đều có khách hàng” không có nghĩa là mọi đối tượng trong hệ thống đều phải là khách hàng. Miền lượng từ ở đây là tập các đơn hàng.

### Điều kiện cho mọi đối tượng

Giả sử \(Customer(c)\) biểu thị \(c\) là khách hàng và \(HasEmail(c)\) biểu thị khách hàng có địa chỉ email hợp lệ. Yêu cầu “mọi khách hàng đều có email hợp lệ” được viết:

\[
\forall c,\ Customer(c)\Rightarrow HasEmail(c)
\]

Phép kéo theo được dùng vì ta chỉ muốn áp dụng yêu cầu cho những đối tượng là khách hàng. Với đối tượng không phải khách hàng, tiền đề \(Customer(c)\) sai nên công thức không áp đặt thuộc tính email lên đối tượng đó.

### Điều kiện tồn tại

Yêu cầu “có ít nhất một khách hàng đang hoạt động” được viết:

\[
\exists c,\ Customer(c)\land Active(c)
\]

Ở đây dùng phép hội vì cùng một đối tượng \(c\) phải vừa là khách hàng vừa đang hoạt động.

### Kết hợp điều kiện và phủ định

Yêu cầu “không có đơn hàng nào chưa thanh toán” có thể viết:

\[
\neg\exists o,\ Order(o)\land Unpaid(o)
\]

Tương đương với:

\[
\forall o,\ Order(o)\Rightarrow\neg Unpaid(o)
\]

Hai cách viết thể hiện cùng một yêu cầu: không tồn tại đơn hàng thuộc tập đơn hàng mà trạng thái là chưa thanh toán.

## 3. Vị từ trong hợp đồng chương trình

Một **hợp đồng chương trình** mô tả điều kiện mà bên gọi phải bảo đảm và điều mà hàm cam kết sau khi thực hiện. Hợp đồng thường có:

- **Tiền điều kiện (precondition):** điều kiện phải đúng trước khi gọi hàm.
- **Hậu điều kiện (postcondition):** điều kiện phải đúng sau khi hàm kết thúc theo phạm vi cam kết.
- **Bất biến (invariant):** thuộc tính phải được duy trì trong một trạng thái hoặc suốt quá trình xử lý.

Các điều kiện này có thể được biểu diễn bằng vị từ trên tham số, trạng thái trước và trạng thái sau.

### Ví dụ: rút tiền từ tài khoản

Xét thao tác \(Withdraw(a,m)\), trong đó \(a\) là tài khoản và \(m\) là số tiền cần rút. Gọi \(Balance(a)\) là số dư hiện tại.

Tiền điều kiện có thể là:

\[
AccountExists(a)
\land m>0
\land m\le Balance(a)
\]

Nó yêu cầu tài khoản tồn tại, số tiền rút dương và không vượt quá số dư.

Nếu thao tác hoàn tất thành công, hậu điều kiện có thể là:

\[
Balance'(a)=Balance(a)-m
\land Balance'(a)\ge 0
\]

Ký hiệu \(Balance'\) biểu thị trạng thái sau thao tác; \(Balance\) biểu thị trạng thái trước thao tác. Hai biểu thức giúp phân biệt dữ liệu đầu vào với dữ liệu sau khi cập nhật.

Có thể mô tả hợp đồng bằng bộ ba Hoare:

\[
\{P\}\ C\ \{Q\}
\]

Trong đó \(P\) là tiền điều kiện, \(C\) là lệnh hoặc hàm được thực hiện, còn \(Q\) là hậu điều kiện. Cách hiểu cơ bản của tính đúng từng phần là: nếu \(P\) đúng trước khi chạy \(C\), và \(C\) kết thúc, thì \(Q\) đúng sau khi chạy.

Nếu cần chứng minh chương trình luôn kết thúc, phải bổ sung lập luận về tính kết thúc; chỉ bộ ba Hoare theo nghĩa đúng từng phần chưa bảo đảm điều đó.

### Bất biến của trạng thái

Giả sử một hệ thống quản lý ví điện tử yêu cầu số dư của mọi tài khoản luôn không âm. Có thể mô tả bất biến:

\[
\forall a,\ Account(a)\Rightarrow Balance(a)\ge 0
\]

Mỗi thao tác làm thay đổi số dư cần bảo toàn thuộc tính này. Với thao tác rút tiền, tiền điều kiện \(m\le Balance(a)\) và quy tắc cập nhật \(Balance'(a)=Balance(a)-m\) giúp suy ra số dư sau thao tác không âm.

Trong hệ thống có nhiều giao dịch đồng thời, cần bảo đảm kiểm tra tiền điều kiện và cập nhật số dư được thực hiện theo cơ chế nguyên tử hoặc đồng bộ phù hợp. Nếu hai giao dịch cùng đọc một số dư cũ rồi cùng cập nhật, lập luận dựa trên trạng thái riêng lẻ có thể không còn đúng với trạng thái thực tế.

### Hợp đồng với tập dữ liệu

Một hàm sắp xếp mảng \(A\) có thể được mô tả bằng:

**Tiền điều kiện:** \(A\) là một dãy hữu hạn các số có thể so sánh.

**Hậu điều kiện:** mảng kết quả \(B\) được sắp không giảm và chứa đúng các phần tử của \(A\), kể cả số lần xuất hiện:

\[
\forall i,\ 0\le i<|B|-1\Rightarrow B[i]\le B[i+1]
\]

Đồng thời:

\[
Multiset(B)=Multiset(A)
\]

Điều kiện thứ nhất chỉ kiểm tra thứ tự. Điều kiện thứ hai bảo đảm hàm không làm mất, thêm hoặc thay đổi số lần xuất hiện của phần tử. Một mảng toàn số 0 có thể đã được sắp thứ tự, nhưng vẫn không phải kết quả đúng nếu đầu vào có các giá trị khác 0.

## 4. Vị từ trong truy vấn cơ sở dữ liệu

Trong cơ sở dữ liệu quan hệ, mỗi bảng biểu diễn một quan hệ gồm các dòng. Một điều kiện truy vấn có thể được xem như vị từ áp dụng lên từng dòng hoặc lên các dòng liên quan.

Ví dụ, bảng Customer có các thuộc tính customer_id, name, active; bảng Orders có order_id, customer_id, status, total. Vị từ:

\[
Customer(c)\land Active(c)
\]

chọn những khách hàng đang hoạt động. Vị từ:

\[
Order(o)\land o.total>1000000
\]

chọn những đơn hàng có tổng tiền lớn hơn 1.000.000.

### Lọc dòng bằng WHERE

Truy vấn sau lấy các đơn hàng có tổng tiền lớn hơn 1.000.000:

~~~sql
SELECT order_id, customer_id, total
FROM Orders
WHERE total > 1000000;
~~~

Điều kiện trong WHERE được đánh giá trên từng dòng. Về mặt logic, truy vấn giữ lại các dòng mà vị từ điều kiện được đánh giá là TRUE.

### Kiểm tra sự tồn tại bằng EXISTS

Nếu cần tìm khách hàng có ít nhất một đơn hàng, có thể dùng:

~~~sql
SELECT c.customer_id, c.name
FROM Customer AS c
WHERE EXISTS (
    SELECT 1
    FROM Orders AS o
    WHERE o.customer_id = c.customer_id
);
~~~

EXISTS tương ứng với lượng từ tồn tại: truy vấn con phải trả về ít nhất một dòng thỏa điều kiện liên kết với khách hàng hiện tại.

### Kiểm tra không tồn tại bằng NOT EXISTS

Để tìm khách hàng không có đơn hàng nào chưa thanh toán:

~~~sql
SELECT c.customer_id, c.name
FROM Customer AS c
WHERE NOT EXISTS (
    SELECT 1
    FROM Orders AS o
    WHERE o.customer_id = c.customer_id
      AND (o.status <> 'PAID' OR o.status IS NULL)
);
~~~

Điều kiện bên trong truy vấn con xác định một đơn hàng chưa được xác nhận đã thanh toán, kể cả khi trạng thái chưa có giá trị. NOT EXISTS chọn khách hàng không có dòng đơn hàng nào thỏa điều kiện đó.

Đây là cách biểu diễn yêu cầu:

\[
\forall o,\ OrderOf(c,o)\Rightarrow Paid(o)
\]

thông qua việc phủ định sự tồn tại của một phản ví dụ:

\[
\neg\exists o,\ OrderOf(c,o)\land\neg Paid(o)
\]

Nếu yêu cầu còn đòi hỏi khách hàng phải có ít nhất một đơn hàng, cần thêm một điều kiện EXISTS riêng. Nếu không thêm, khách hàng chưa từng có đơn hàng vẫn thỏa mệnh đề “không có đơn hàng chưa thanh toán”. Đây là hệ quả của tính đúng rỗng (vacuous truth): mệnh đề với mọi trên một tập rỗng được xem là đúng.

## 5. Tính chất dữ liệu dưới dạng vị từ

Các quy tắc chất lượng dữ liệu thường có thể được diễn đạt bằng vị từ và lượng từ. Việc viết rõ chúng giúp xác định dữ liệu nào được chấp nhận và cách kiểm tra vi phạm.

### Miền giá trị và tính bắt buộc

Giả sử mỗi nhân viên phải có tuổi từ 18 đến 65. Điều kiện là:

\[
\forall e,\ Employee(e)\Rightarrow(18\le Age(e)\le 65)
\]

Nếu tuổi bắt buộc phải có, cần thêm điều kiện rằng thuộc tính Age đã được xác định. Trong cơ sở dữ liệu, kiểm tra miền giá trị và kiểm tra NULL là hai yêu cầu riêng.

### Tính duy nhất của khóa

Một mã khách hàng phải xác định duy nhất một khách hàng. Có thể viết:

\[
\forall c_1,c_2,\quad
(Customer(c_1)\land Customer(c_2)
\land Id(c_1)=Id(c_2))
\Rightarrow c_1=c_2
\]

Điều kiện này ngăn hai khách hàng khác nhau có cùng mã định danh.

### Toàn vẹn tham chiếu

Mỗi đơn hàng phải tham chiếu đến một khách hàng đang tồn tại:

\[
\forall o,\ Order(o)\Rightarrow
\exists c,\ Customer(c)\land CustomerId(o)=Id(c)
\]

Trong cơ sở dữ liệu quan hệ, khóa ngoại thường được dùng để thực thi loại ràng buộc này.

### Tính nhất quán giữa nhiều thuộc tính

Một hóa đơn có thể yêu cầu tổng tiền bằng tổng các dòng chi tiết:

\[
\forall i,\ Invoice(i)\Rightarrow
Total(i)=\sum_{l\in Lines(i)} Amount(l)
\]

Đây là một tính chất liên dòng: không thể kiểm tra chỉ bằng cách nhìn một ô dữ liệu độc lập. Hệ thống cần tính tổng các dòng liên quan và đối chiếu với tổng tiền lưu trên hóa đơn.

### Tính chất của dãy và tập dữ liệu

Một số yêu cầu phổ biến khác:

- Mọi phần tử của mảng đều không âm: \(\forall i,\ ValidIndex(i)\Rightarrow A[i]\ge 0\).
- Mảng đã sắp không giảm: \(\forall i,\ 0\le i<|A|-1\Rightarrow A[i]\le A[i+1]\).
- Không có hai bản ghi khác nhau dùng chung mã: \(\forall r_1,r_2,\ Key(r_1)=Key(r_2)\Rightarrow r_1=r_2\).
- Mọi tham chiếu đều trỏ đến đối tượng tồn tại: \(\forall r,\ Ref(r,x)\Rightarrow Exists(x)\).

Các phát biểu này là đặc tả có thể dùng trong kiểm thử, xác thực dữ liệu, kiểm tra bất biến và chứng minh tính đúng đắn của thuật toán.

## 6. Chuyển đổi giữa logic vị từ và SQL

Một số mẫu chuyển đổi thường gặp:

| Yêu cầu tự nhiên | Dạng logic | Cách thể hiện trong SQL |
|---|---|---|
| Có ít nhất một dòng thỏa điều kiện | \(\exists x,\ P(x)\) | EXISTS (subquery) |
| Không có dòng nào thỏa điều kiện | \(\neg\exists x,\ P(x)\) | NOT EXISTS (subquery) |
| Mọi dòng đều thỏa điều kiện | \(\forall x,\ P(x)\) | NOT EXISTS dòng phản ví dụ |
| Lọc từng dòng theo thuộc tính | \(P(x)\) | WHERE predicate |
| Giá trị bắt buộc phải có | Defined(x) | NOT NULL hoặc kiểm tra tương ứng |

### Biểu diễn “mọi” bằng cách tìm phản ví dụ

SQL thường thuận tiện khi diễn đạt lượng từ tồn tại. Muốn diễn đạt “mọi dòng đều thỏa \(P\)”, ta có thể tìm xem có dòng nào không thỏa \(P\) hay không. Nếu không tồn tại dòng phản ví dụ, yêu cầu với mọi được thỏa.

Ví dụ, mọi đơn hàng của khách hàng phải có tổng tiền dương:

\[
\forall o,\ OrderOf(c,o)\Rightarrow Total(o)>0
\]

Có thể truy vấn các khách hàng không có đơn hàng vi phạm:

~~~sql
SELECT c.customer_id
FROM Customer AS c
WHERE NOT EXISTS (
    SELECT 1
    FROM Orders AS o
    WHERE o.customer_id = c.customer_id
      AND (o.total <= 0 OR o.total IS NULL)
);
~~~

Điều kiện OR o.total IS NULL được thêm vì giá trị thiếu không chứng minh được tổng tiền dương. Nếu nghiệp vụ yêu cầu khách hàng phải có đơn hàng, hãy bổ sung EXISTS để loại các khách hàng không có đơn hàng.

### Lưu ý về NULL và logic ba giá trị trong SQL

Logic vị từ cổ điển chỉ dùng TRUE và FALSE. SQL còn có UNKNOWN khi một phép so sánh liên quan đến NULL mà không dùng toán tử kiểm tra NULL. Vì vậy:

- WHERE chỉ giữ các dòng có điều kiện là TRUE; FALSE và UNKNOWN đều không được chọn.
- Biểu thức total > 0 không xác nhận được một dòng có total là NULL.
- CHECK constraint trong SQL thường không từ chối một dòng chỉ vì biểu thức kiểm tra cho kết quả UNKNOWN. Nếu thuộc tính bắt buộc phải có giá trị, cần kết hợp NOT NULL với CHECK.
- Không nên xem NULL như số 0 hoặc chuỗi rỗng; hãy kiểm tra bằng IS NULL hoặc IS NOT NULL.

Ví dụ, ràng buộc tuổi hợp lệ cần cả hai điều kiện nếu tuổi bắt buộc:

~~~sql
age INTEGER NOT NULL CHECK (age >= 18 AND age <= 65)
~~~

Quy tắc cụ thể về NULL và UNIQUE có thể có khác biệt giữa các hệ quản trị cơ sở dữ liệu. Khi triển khai, cần đối chiếu hành vi của hệ quản trị đang dùng với yêu cầu nghiệp vụ.

## 7. Quy trình thiết kế và kiểm tra một vị từ

Khi chuyển một yêu cầu thành hợp đồng, truy vấn hoặc ràng buộc dữ liệu, hãy làm theo trình tự:

1. **Xác định đối tượng:** yêu cầu đang nói về tài khoản, khách hàng, đơn hàng, dòng dữ liệu hay trạng thái chương trình?
2. **Đặt miền xét:** ghi rõ tập đối tượng và kiểu giá trị của từng biến.
3. **Đặt tên vị từ:** mỗi thuộc tính hoặc quan hệ nên có một tên và ý nghĩa rõ ràng.
4. **Chọn lượng từ:** xác định yêu cầu áp dụng cho mọi đối tượng hay chỉ cần tồn tại một đối tượng.
5. **Kết hợp điều kiện:** dùng \(\land,\lor,\neg,\Rightarrow\) và dấu ngoặc đúng phạm vi.
6. **Xác định trạng thái:** với hợp đồng, phân biệt giá trị trước và sau thao tác; với dữ liệu, xác định thuộc tính nào có thể thiếu.
7. **Chuyển thành cơ chế kiểm tra:** dùng assertion, kiểm thử, WHERE, EXISTS, NOT EXISTS, CHECK, NOT NULL hoặc khóa ngoại tùy loại yêu cầu.
8. **Thử trường hợp biên:** kiểm tra tập rỗng, giá trị NULL, bản ghi trùng, tham chiếu không tồn tại và các trạng thái đồng thời nếu có.

Một vị từ tốt cần rõ miền, rõ biến, rõ phạm vi lượng từ và có thể kiểm tra được. Nếu thiếu một trong các yếu tố đó, cùng một câu tự nhiên có thể bị diễn giải thành nhiều điều kiện khác nhau.

## 8. Những lỗi thường gặp

- **Bỏ quên miền lượng từ:** viết “mọi \(x\)” mà không xác định \(x\) thuộc tập đối tượng nào.
- **Dùng sai phép kéo theo:** yêu cầu chỉ áp dụng cho nhân viên nhưng lại viết thành điều kiện cho mọi đối tượng.
- **Nhầm tồn tại với mọi:** có một bản ghi hợp lệ không chứng minh tất cả bản ghi đều hợp lệ.
- **Bỏ sót điều kiện tồn tại:** truy vấn “mọi đơn hàng đều đã thanh toán” có thể vẫn chọn khách hàng chưa có đơn hàng.
- **Bỏ qua biến tự do:** công thức chưa ràng buộc hết biến có thể chưa phải một mệnh đề hoàn chỉnh.
- **Không phân biệt trạng thái trước và sau:** hậu điều kiện phải tham chiếu đúng dữ liệu sau khi thao tác.
- **Coi NULL là FALSE hoặc 0:** SQL có giá trị UNKNOWN và cách đánh giá riêng.
- **Chỉ kiểm tra từng cột:** một số ràng buộc cần so sánh nhiều dòng hoặc nhiều bảng.
- **Quên tính đồng thời:** điều kiện đúng khi kiểm tra riêng có thể không còn đúng sau cập nhật cạnh tranh.

## 9. Tự kiểm tra

**Bài 1.** Viết bằng logic vị từ yêu cầu “mọi đơn hàng đều thuộc về một khách hàng tồn tại”.

Gọi \(Order(o)\) là \(o\) là đơn hàng, \(Customer(c)\) là \(c\) là khách hàng. Khi đó:

\[
\forall o,\ Order(o)\Rightarrow
\exists c,\ Customer(c)\land CustomerId(o)=Id(c)
\]

**Bài 2.** Viết yêu cầu “có ít nhất một nhân viên đang hoạt động”.

\[
\exists e,\ Employee(e)\land Active(e)
\]

**Bài 3.** Một truy vấn dùng NOT EXISTS để tìm khách hàng không có hóa đơn quá hạn. Khách hàng chưa từng có hóa đơn có xuất hiện trong kết quả không?

Có, nếu truy vấn không có điều kiện EXISTS bổ sung yêu cầu phải có ít nhất một hóa đơn. Không có hóa đơn quá hạn là đúng với khách hàng chưa có hóa đơn, theo tính đúng rỗng của lượng từ với mọi.

**Bài 4.** Vì sao ràng buộc tuổi cần NOT NULL nếu tuổi bắt buộc phải có?

Vì phép so sánh với NULL có thể cho kết quả UNKNOWN; một CHECK constraint có thể không từ chối trường hợp UNKNOWN. NOT NULL bảo đảm thuộc tính phải có giá trị, còn CHECK kiểm tra miền giá trị.

**Bài 5.** Nêu hậu điều kiện cho thao tác tăng số dư tài khoản \(a\) thêm \(m\), với điều kiện \(m>0\).

Một hậu điều kiện cơ bản là:

\[
Balance'(a)=Balance(a)+m
\]

Nếu hệ thống có giới hạn số dư tối đa \(M\), tiền điều kiện cần bổ sung \(Balance(a)+m\le M\), và hậu điều kiện có thể khẳng định \(Balance'(a)\le M\).

Logic vị từ giúp diễn đạt yêu cầu về từng đối tượng và toàn bộ tập dữ liệu bằng những công thức có thể phân tích. Khi dùng nhất quán vị từ, lượng từ và phạm vi biến, ta có thể thiết kế hợp đồng chương trình rõ ràng, viết truy vấn chính xác và kiểm tra tính toàn vẹn của dữ liệu một cách có hệ thống.
