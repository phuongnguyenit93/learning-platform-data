# Diễn đạt tồn tại duy nhất và các ràng buộc số lượng

Trong logic vị từ, câu “có một đối tượng thỏa điều kiện” khác với câu “có đúng một đối tượng thỏa điều kiện”. Câu thứ nhất chỉ yêu cầu ít nhất một đối tượng; câu thứ hai còn yêu cầu mọi đối tượng thỏa điều kiện đều phải là cùng một đối tượng. Khi mô tả dữ liệu và quy tắc của phần mềm, ta cũng thường cần diễn đạt các giới hạn như ít nhất hai bản ghi, nhiều nhất ba người duyệt hoặc chính xác một tài khoản quản trị.

Trong module **COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS**, logic vị từ giúp mô hình hóa các đối tượng, thuộc tính và quan hệ trong một miền xác định. Bài học thuộc chương **Logic vị từ**, tập trung vào lượng từ tồn tại duy nhất và cách biểu diễn ràng buộc số lượng bằng lượng từ, điều kiện phân biệt và lực lượng của tập hợp.

Sau bài học, bạn có thể:

- Phân biệt tồn tại, tồn tại duy nhất, ít nhất k và nhiều nhất k.
- Viết công thức cho “đúng một”, “không quá một” và “ít nhất một”.
- Diễn đạt điều kiện có chính xác k đối tượng thỏa mãn một vị từ.
- Xác định đúng miền lượng từ và phạm vi của từng lượng từ khi mô hình hóa câu tiếng Việt.
- Áp dụng các công thức số lượng vào ràng buộc dữ liệu, phân quyền và kiểm tra tính nhất quán.

## 1. Miền xét, vị từ và lượng từ tồn tại

Một **miền xét** (domain of discourse) là tập hợp các đối tượng mà biến trong công thức được phép nhận. Một **vị từ** `P(x)` là mệnh đề phụ thuộc vào đối tượng x; sau khi thay x bằng một phần tử thuộc miền xét, ta nhận được một mệnh đề có giá trị đúng hoặc sai.

Ví dụ, nếu miền xét là tập người dùng U, ta có thể định nghĩa:

- `Active(x)`: người dùng x đang hoạt động.
- `Admin(x)`: người dùng x có vai trò quản trị.
- `Owns(x,d)`: người dùng x sở hữu tài liệu d.

Lượng từ tồn tại `∃x P(x)` khẳng định có ít nhất một phần tử trong miền xét làm P(x) đúng. Lượng từ phổ quát `∀x P(x)` khẳng định mọi phần tử trong miền xét đều làm P(x) đúng.

Nếu muốn nói rõ miền, ta viết:

\[
\exists x\in U\;P(x)
\qquad\text{hoặc}\qquad
\forall x\in U\;P(x).
\]

Ký hiệu `∃x∈U` là cách viết gọn của `∃x (x∈U ∧ ...)`; ký hiệu `∀x∈U` là cách viết gọn của `∀x (x∈U ⇒ ...)`.

Ví dụ, `∃x∈U Admin(x)` có nghĩa là có ít nhất một người dùng là quản trị viên. Công thức này không giới hạn số quản trị viên: có thể có một, hai hoặc nhiều người dùng thỏa mãn.

### Vì sao phải nêu miền xét?

Xét vị từ `P(x): x^2=1`. Nếu miền là số nguyên `ℤ`, cả `x=1` và `x=-1` đều thỏa mãn. Nếu miền là số tự nhiên có chứa 0, ký hiệu `ℕ₀`, chỉ có `x=1` thỏa mãn. Cùng một biểu thức nhưng số nghiệm phụ thuộc vào miền xét.

Khi diễn đạt ràng buộc số lượng, luôn xác định rõ đối tượng đang đếm: người dùng, đơn hàng, sinh viên, tài liệu hay một kiểu phần tử khác. Nếu miền không được nêu, kết luận về số lượng có thể bị hiểu sai.

## 2. Tồn tại ít nhất một và tồn tại duy nhất

### Tồn tại ít nhất một

Mệnh đề `∃x P(x)` nói rằng có một hoặc nhiều đối tượng thỏa mãn P. Nó không nói rằng đối tượng đó là duy nhất.

Ví dụ:

\[
\exists x\in U\;Admin(x)
\]

nghĩa là hệ thống có ít nhất một người dùng quản trị. Nếu có ba người dùng quản trị thì mệnh đề vẫn đúng.

### Tồn tại duy nhất

Ký hiệu `∃!x P(x)` (đọc là “tồn tại duy nhất x sao cho P(x)”) khẳng định đồng thời hai điều:

1. Có ít nhất một đối tượng x thỏa mãn P(x).
2. Không có hai đối tượng khác nhau cùng thỏa mãn P; nói cách khác, mọi đối tượng thỏa P đều bằng đối tượng đã chọn.

Định nghĩa hình thức thường dùng là:

\[
\boxed{\exists!x\;P(x)\;\equiv\;\exists x\big(P(x)\land\forall y(P(y)\Rightarrow y=x)\big)}
\]

Ta cũng có thể tách thành hai phần:

\[
\underbrace{\exists x\;P(x)}_{\text{có ít nhất một}}
\quad\land\quad
\underbrace{\forall x\forall y\big((P(x)\land P(y))\Rightarrow x=y\big)}_{\text{không có hai đối tượng khác nhau cùng thỏa P}}.
\]

Hai cách viết tương đương trong logic vị từ có quan hệ bằng. Điều kiện `x=y` trong công thức thứ hai đảm bảo hai đối tượng thỏa P phải là cùng một đối tượng.

### Ví dụ: một tài khoản chính

Giả sử U là tập người dùng và `Primary(x)` nghĩa là x được đánh dấu là tài khoản chính. Yêu cầu “có đúng một tài khoản chính” được viết:

\[
\exists!x\in U\;Primary(x).
\]

Nó tương đương với hai điều kiện:

\[
\exists x\in U\;Primary(x)
\]

và

\[
\forall x,y\in U\;\big((Primary(x)\land Primary(y))\Rightarrow x=y\big).
\]

Điều kiện thứ nhất ngăn hệ thống không có tài khoản chính; điều kiện thứ hai ngăn hệ thống có hai tài khoản chính khác nhau. Chỉ kiểm tra điều kiện thứ hai sẽ cho phép trường hợp không có tài khoản chính, vì khi đó không tồn tại cặp tài khoản nào vi phạm tính duy nhất.

## 3. Phân biệt “ít nhất một”, “nhiều nhất một” và “đúng một”

Ba cách nói này thường bị nhầm lẫn:

| Cách diễn đạt | Công thức | Số đối tượng thỏa mãn |
|---|---|---:|
| Ít nhất một | `∃x P(x)` | 1 hoặc nhiều hơn |
| Nhiều nhất một | `∀x∀y((P(x) ∧ P(y)) ⇒ x=y)` | 0 hoặc 1 |
| Đúng một | `∃!x P(x)` | Chính xác 1 |

**Nhiều nhất một** (at most one) chỉ giới hạn số lượng tối đa. Công thức vẫn đúng nếu không có đối tượng nào thỏa P. Vì vậy, để diễn đạt đúng một, phải kết hợp tồn tại với tính duy nhất.

Ví dụ với `Admin(x)`:

- “Có ít nhất một quản trị viên” không cấm có nhiều quản trị viên.
- “Có nhiều nhất một quản trị viên” cho phép không có quản trị viên hoặc có một quản trị viên.
- “Có đúng một quản trị viên” yêu cầu có một quản trị viên và không có quản trị viên thứ hai khác người đó.

Trong câu tiếng Việt, cụm “chỉ có một” đôi khi được dùng với nghĩa “đúng một”, đôi khi nhấn mạnh “không quá một”. Khi chuyển thành công thức, cần dựa vào ý định của quy tắc: hệ thống có bắt buộc phải có đối tượng hay không?

## 4. Diễn đạt ít nhất k đối tượng

Với một số nguyên cố định `k ≥ 1`, câu “có ít nhất k đối tượng thỏa P” nghĩa là tồn tại k đối tượng thỏa P và từng cặp trong số đó phải khác nhau.

\[
\exists x_1\ldots\exists x_k\;\Big(
\bigwedge_{i=1}^{k}P(x_i)
\;\land\;
\bigwedge_{1\le i<j\le k}x_i\ne x_j
\Big).
\]

Hai phần trong công thức có vai trò riêng:

- `P(x_i)` yêu cầu từng đối tượng được chọn đều thỏa điều kiện.
- `x_i ≠ x_j` yêu cầu các đối tượng được chọn là phân biệt, tránh đếm cùng một đối tượng nhiều lần.

Ví dụ, “có ít nhất ba người dùng đang hoạt động” được viết:

\[
\exists x\exists y\exists z\;\big(
Active(x)\land Active(y)\land Active(z)
\land x\ne y\land x\ne z\land y\ne z
\big).
\]

Nếu bỏ các điều kiện khác nhau, một người dùng duy nhất có thể được gán cho cả x, y và z, khiến công thức không còn diễn đạt được yêu cầu có ba người dùng khác nhau.

Với `k=0`, mệnh đề “có ít nhất 0 đối tượng” luôn đúng. Công thức trên thường được trình bày cho `k≥1` để tránh phải viết một chuỗi lượng từ rỗng.

## 5. Diễn đạt nhiều nhất k đối tượng

Với `k ≥ 0`, “có nhiều nhất k đối tượng thỏa P” nghĩa là không thể chọn ra `k+1` đối tượng thỏa P mà tất cả đều khác nhau.

Với `k ≥ 0`, công thức tổng quát là:

\[
\forall x_0\ldots\forall x_k\;\Big(
\bigwedge_{i=0}^{k}P(x_i)
\;\Rightarrow\;
\bigvee_{0\le i<j\le k}x_i=x_j
\Big).
\]

Nếu có `k+1` đối tượng đều thỏa P, ít nhất hai trong số chúng phải bằng nhau. Vì vậy không thể có `k+1` đối tượng phân biệt cùng thỏa P.

Với `k=1`, ta nhận được công thức “nhiều nhất một”:

\[
\forall x\forall y\;\big((P(x)\land P(y))\Rightarrow x=y\big).
\]

Với `k=0`, công thức trở thành `∀x ¬P(x)`, nghĩa là không có đối tượng nào thỏa P.

Ví dụ, “có nhiều nhất hai người duyệt một yêu cầu” có thể diễn đạt bằng cách yêu cầu: với mọi bộ ba người `x,y,z` đều là người duyệt yêu cầu đó, ít nhất hai người trong ba phải là cùng một người. Công thức loại trừ trường hợp có ba người duyệt phân biệt.

## 6. Diễn đạt chính xác k đối tượng

“Có chính xác k đối tượng thỏa P” kết hợp hai yêu cầu:

- Có ít nhất k đối tượng thỏa P.
- Có nhiều nhất k đối tượng thỏa P.

Do đó, với `k ≥ 1`, ta có thể viết:

\[
\boxed{\exists x_1\ldots\exists x_k\;\Big(
\bigwedge_{i=1}^{k}P(x_i)
\land\bigwedge_{1\le i<j\le k}x_i\ne x_j
\land\forall y\big(P(y)\Rightarrow\bigvee_{i=1}^{k}y=x_i\big)
\Big)}
\]

Các biến `x_1,...,x_k` là k đối tượng phân biệt đã tìm được. Mệnh đề cuối khẳng định mọi đối tượng thỏa P đều phải bằng một trong k đối tượng đó; vì vậy không thể có đối tượng thứ `k+1` khác.

Một cách viết ngắn gọn khi tập đối tượng thỏa P có lực lượng hữu hạn là:

\[
\left|\{x\in D\mid P(x)\}\right|=k,
\]

trong đó D là miền xét. Ký hiệu `|S|` chỉ số phần tử của tập S. Công thức lượng từ ở trên diễn đạt chính xác điều kiện này mà không cần dùng trực tiếp ký hiệu lực lượng.

Với `k=0`, chính xác 0 đối tượng nghĩa là không có đối tượng nào thỏa P:

\[
\forall x\;\neg P(x).
\]

### Bảng tổng hợp các ràng buộc số lượng

| Yêu cầu | Điều kiện tương ứng |
|---|---|
| Ít nhất k | Có k đối tượng thỏa P và đôi một phân biệt |
| Nhiều nhất k | Không tồn tại k+1 đối tượng thỏa P đôi một phân biệt |
| Chính xác k | Ít nhất k và nhiều nhất k |
| Không có đối tượng | `∀x ¬P(x)` |
| Đúng một đối tượng | `∃x P(x)` và mọi đối tượng thỏa P đều bằng x |

## 7. Phạm vi lượng từ và thứ tự lượng từ

Khi có nhiều loại đối tượng, thứ tự và phạm vi của lượng từ quyết định ý nghĩa câu. Hãy đọc từ trái sang phải và xác định biến nào được chọn trước, biến nào có thể phụ thuộc vào biến đã chọn.

Giả sử S là tập sinh viên, A là tập cố vấn và `Advises(a,s)` nghĩa là cố vấn a hướng dẫn sinh viên s.

Yêu cầu “mỗi sinh viên có đúng một cố vấn” là:

\[
\forall s\in S\;\exists!a\in A\;Advises(a,s).
\]

Với từng sinh viên s, có một cố vấn a và cố vấn đó là duy nhất đối với sinh viên ấy. Hai sinh viên khác nhau có thể có cùng một cố vấn.

Yêu cầu “có một cố vấn duy nhất hướng dẫn tất cả sinh viên” lại là:

\[
\exists!a\in A\;\forall s\in S\;Advises(a,s).
\]

Đây là điều kiện mạnh hơn và có ý nghĩa khác: cùng một cố vấn phải hướng dẫn mọi sinh viên, đồng thời không có cố vấn nào khác cũng hướng dẫn tất cả sinh viên.

Không được tự ý đổi `∀` và `∃!`. Ví dụ:

- `∀s∈S ∃!a∈A Advises(a,s)`: mỗi sinh viên có đúng một cố vấn.
- `∃!a∈A ∀s∈S Advises(a,s)`: có đúng một cố vấn chung cho tất cả sinh viên.

### Ràng buộc số lượng theo từng đối tượng

Nếu mỗi đơn hàng phải có đúng hai sản phẩm khác nhau, với `Order(o)` và `Product(p)`, quan hệ `Contains(o,p)` có thể được dùng để viết:

\[
\forall o\;\Big(Order(o)\Rightarrow
\exists p_1\exists p_2\big(
Product(p_1)\land Product(p_2)
\land Contains(o,p_1)\land Contains(o,p_2)
\land p_1\ne p_2
\land\forall p((Product(p)\land Contains(o,p))\Rightarrow(p=p_1\lor p=p_2))
\big)\Big).
\]

Với mỗi đơn hàng, công thức chọn hai sản phẩm khác nhau và khẳng định mọi sản phẩm thuộc đơn hàng đều nằm trong hai sản phẩm đó. Như vậy mỗi đơn hàng có chính xác hai sản phẩm phân biệt theo quan hệ `Contains`.

## 8. Ứng dụng trong mô hình hóa dữ liệu và phần mềm

Ràng buộc số lượng thường xuất hiện trong đặc tả hệ thống, thiết kế cơ sở dữ liệu, kiểm tra cấu hình và phân quyền. Chuyển yêu cầu thành logic giúp phát hiện các trường hợp bị bỏ sót.

### Ví dụ 1: mã định danh duy nhất

Giả sử `User(u)` biểu diễn u là người dùng và `HasEmail(u,e)` biểu diễn người dùng u có email e. Quy tắc “mỗi email thuộc về nhiều nhất một người dùng” có thể viết:

\[
\forall u_1\forall u_2\forall e\;\Big(
\big(User(u_1)\land User(u_2)\land HasEmail(u_1,e)\land HasEmail(u_2,e)\big)
\Rightarrow u_1=u_2\Big).
\]

Quy tắc này không tự đảm bảo mọi người dùng đều có email. Nếu yêu cầu là mỗi người dùng có đúng một email, cần thêm điều kiện tồn tại và duy nhất theo từng người dùng:

\[
\forall u\;\Big(User(u)\Rightarrow\exists!e\;HasEmail(u,e)\Big).
\]

Hai ràng buộc nói về hai phía khác nhau: email không được dùng chung giữa hai người dùng, và mỗi người dùng phải có đúng một email. Khi thiết kế dữ liệu, cần xác định rõ yêu cầu nào thực sự thuộc đặc tả.

### Ví dụ 2: số lượng người phê duyệt

Một yêu cầu thanh toán cần chính xác hai người phê duyệt khác nhau. Gọi `Approves(u,r)` nghĩa là người dùng u phê duyệt yêu cầu r. Ta diễn đạt:

\[
\forall r\;\Big(Payment(r)\Rightarrow
\exists u_1\exists u_2\big(
Approves(u_1,r)\land Approves(u_2,r)\land u_1\ne u_2
\land\forall u(Approves(u,r)\Rightarrow(u=u_1\lor u=u_2))
\big)\Big).
\]

Với mỗi yêu cầu thanh toán, công thức tìm hai người phê duyệt phân biệt và loại trừ mọi người phê duyệt thứ ba.

### Ví dụ 3: kiểm tra số lượng thành viên trong nhóm

Giả sử `Member(u,g)` nghĩa là người dùng u là thành viên nhóm g. Điều kiện “mỗi nhóm có ít nhất ba thành viên” là:

\[
\forall g\;\Big(Group(g)\Rightarrow
\exists u_1\exists u_2\exists u_3\big(
Member(u_1,g)\land Member(u_2,g)\land Member(u_3,g)
\land u_1\ne u_2\land u_1\ne u_3\land u_2\ne u_3
\big)\Big).
\]

Nếu yêu cầu đổi thành “mỗi nhóm có từ ba đến năm thành viên”, ta kết hợp điều kiện ít nhất ba với điều kiện nhiều nhất năm cho từng nhóm.

### Từ logic đến ràng buộc cơ sở dữ liệu

Trong một hệ quản trị cơ sở dữ liệu, các ràng buộc như `UNIQUE`, `PRIMARY KEY`, `NOT NULL`, khóa ngoại hoặc kiểm tra số lượng bằng truy vấn có thể thực thi một phần đặc tả. Tuy nhiên, ý nghĩa chính xác phụ thuộc vào hệ quản trị, cách xử lý giá trị `NULL`, phạm vi giao dịch và cách đếm bản ghi. Khi ánh xạ công thức logic sang lược đồ dữ liệu, cần kiểm tra các quy tắc thực thi cụ thể để bảo đảm chúng tương đương với yêu cầu toán học.

Ví dụ, khóa chính thường bảo đảm giá trị định danh duy nhất và không rỗng cho mỗi hàng. Một ràng buộc duy nhất trên cột email có thể biểu diễn tính không trùng lặp của email, nhưng cách xử lý nhiều giá trị `NULL` có thể khác nhau giữa các hệ quản trị. Không nên mặc định rằng một ràng buộc triển khai đã bao phủ toàn bộ yêu cầu “mỗi người dùng có đúng một email”.

## 9. Các lỗi thường gặp khi diễn đạt số lượng

- **Quên điều kiện tồn tại khi viết “đúng một”:** công thức chỉ nói không có hai đối tượng khác nhau cùng thỏa P vẫn đúng khi không có đối tượng nào. Cần thêm `∃x P(x)`.
- **Quên điều kiện phân biệt khi viết “ít nhất k”:** nếu không có `x_i ≠ x_j`, cùng một đối tượng có thể được chọn lặp lại.
- **Nhầm nhiều nhất k với chính xác k:** nhiều nhất k cho phép số lượng nhỏ hơn k, kể cả 0.
- **Đếm sai miền:** một công thức có thể đúng trên tập người dùng nhưng sai trên tập tất cả đối tượng nếu miền không được giới hạn.
- **Đặt sai phạm vi lượng từ:** “mỗi sinh viên có một cố vấn” khác với “có một cố vấn chung cho mọi sinh viên”.
- **Bỏ qua giá trị rỗng hoặc miền rỗng:** phải xem công thức còn đúng không khi không có phần tử thỏa điều kiện hoặc khi miền xét không có phần tử.
- **Dùng từ “duy nhất” không rõ đối tượng:** cần nói rõ duy nhất theo mã định danh, theo quan hệ, theo người dùng hay theo toàn bộ hệ thống.

Một cách kiểm tra hữu ích là thử ba tình huống: không có đối tượng nào thỏa P, có đúng một đối tượng thỏa P, và có hai đối tượng phân biệt thỏa P. Ba tình huống này giúp phân biệt rõ tồn tại, duy nhất và tồn tại duy nhất.

## 10. Quy trình chuyển câu tiếng Việt thành công thức

Khi gặp một yêu cầu có từ chỉ số lượng, hãy thực hiện theo thứ tự:

1. **Xác định miền:** đối tượng nào đang được đếm? Ghi rõ `x∈D`.
2. **Định nghĩa vị từ:** điều kiện nào khiến một đối tượng được tính? Viết thành `P(x)`.
3. **Xác định ngưỡng:** yêu cầu là ít nhất k, nhiều nhất k hay chính xác k?
4. **Chọn lượng từ:** dùng tồn tại, phổ quát hoặc một tổ hợp của chúng.
5. **Bảo đảm phân biệt:** khi chọn nhiều đối tượng, thêm điều kiện đôi một khác nhau.
6. **Kiểm tra phạm vi:** lượng từ có áp dụng cho từng đối tượng bên ngoài hay cho toàn bộ miền?
7. **Thử trường hợp biên:** 0, 1, k-1, k và k+1 đối tượng thỏa P.

## 11. Bài tập tự kiểm tra

**Bài 1 – Phân biệt tồn tại và duy nhất.** Cho `Admin(x)` là “x là quản trị viên”. Viết công thức cho các yêu cầu: có ít nhất một quản trị viên; có nhiều nhất một quản trị viên; có đúng một quản trị viên. Giải thích vì sao điều kiện nhiều nhất một vẫn đúng khi không có quản trị viên.

**Bài 2 – Tồn tại duy nhất trên các miền khác nhau.** Xét `P(x): x^2=1`. Phân loại mệnh đề `∃!x P(x)` khi miền là `ℤ` và khi miền là `ℕ₀`. Giải thích vai trò của miền xét.

**Bài 3 – Ít nhất k.** Viết công thức “có ít nhất ba tài liệu được xuất bản”, dùng vị từ `Published(d)`. Vì sao phải thêm ba điều kiện bất đẳng thức đôi một?

**Bài 4 – Nhiều nhất k.** Viết công thức “một dự án có nhiều nhất hai người quản lý”, dùng `Manages(u,p)`. Hãy giải thích công thức loại trừ trường hợp ba người quản lý phân biệt.

**Bài 5 – Chính xác k.** Viết công thức “mỗi lớp có chính xác 30 sinh viên”, dùng `Class(c)`, `Student(s)` và `Enrolled(s,c)`. Chỉ rõ phần đảm bảo có ít nhất 30 và phần đảm bảo không có sinh viên thứ 31.

**Bài 6 – Thứ tự lượng từ.** Phân biệt `∀s∈S ∃!a∈A Advises(a,s)` với `∃!a∈A ∀s∈S Advises(a,s)`. Cho một tình huống mà công thức thứ nhất đúng nhưng công thức thứ hai sai.

**Bài tập tổng hợp:** Một hệ thống có tập yêu cầu R và tập nhân viên E. Mỗi yêu cầu khẩn cấp phải có ít nhất hai nhân viên khác nhau phụ trách, nhiều nhất ba nhân viên phụ trách và chính xác một người chịu trách nhiệm chính. Hãy định nghĩa các vị từ cần thiết và viết công thức logic cho cả ba ràng buộc. Kiểm tra các trường hợp một, hai, ba và bốn nhân viên phụ trách để giải thích trường hợp nào được chấp nhận.

Khi hoàn thành, bạn cần đọc được từ “một” theo đúng nghĩa của yêu cầu: có ít nhất một, có nhiều nhất một hay có chính xác một. Với các giới hạn lớn hơn, hãy luôn thể hiện rõ số đối tượng phân biệt và phạm vi của lượng từ. Đây là cách chuyển một câu đặc tả tự nhiên thành ràng buộc logic có thể phân tích và kiểm chứng.
