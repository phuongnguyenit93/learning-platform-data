# Diễn đạt tồn tại duy nhất và các ràng buộc số lượng

Trong logic vị từ, nói “có một đối tượng” chưa có nghĩa là chỉ có một đối tượng. Một hệ thống có thể có tài khoản quản trị, nhưng yêu cầu nghiệp vụ lại là **có đúng một tài khoản quản trị đang hoạt động**. Tương tự, “mỗi người có hai địa chỉ” có thể được hiểu thành ít nhất hai địa chỉ, nhiều nhất hai địa chỉ hoặc đúng hai địa chỉ. Ba cách hiểu này cho ba ràng buộc khác nhau.

Bài học trình bày cách diễn đạt những yêu cầu đó bằng lượng từ, phép nối logic và quan hệ bằng nhau. Đây là công cụ để viết đặc tả, mô hình hóa dữ liệu và lập luận về tính đúng đắn của chương trình trong nền tảng toán học cho khoa học máy tính.

## 1. Miền, vị từ và thứ đang được đếm

Giả sử miền đối tượng là $D$ và $P(x)$ có nghĩa “$x$ thỏa điều kiện cần xét”. Ta muốn ràng buộc số lượng phần tử của tập:

$$
S = \{x\in D\mid P(x)\}.
$$

Ví dụ:

- $D$ là tập tài khoản; $P(x)$ nghĩa là “$x$ là quản trị viên đang hoạt động”.
- $D$ là tập máy chủ; $P(x)$ nghĩa là “$x$ được chọn làm máy chủ chính”.
- $D$ là tập sinh viên; $P(x)$ nghĩa là “$x$ đăng ký học phần CS101”.

Trước khi viết công thức, phải xác định rõ:

1. **Đơn vị được đếm:** tài khoản, người dùng, bản ghi hay giá trị mã định danh?
2. **Điều kiện được đếm:** quản trị viên nói chung hay quản trị viên đang hoạt động?
3. **Phạm vi:** toàn hệ thống, từng nhóm hay từng người dùng?
4. **Tiêu chuẩn đồng nhất:** khi nào hai phần tử được coi là cùng một đối tượng?

Trong bài, $x=y$ diễn đạt hai biến cùng chỉ một đối tượng; $x\ne y$ viết tắt cho $\neg(x=y)$. Hai đối tượng có cùng tên hiển thị chưa chắc là cùng một đối tượng. Vì vậy, đếm tên khác nhau và đếm tài khoản khác nhau là hai yêu cầu riêng.

Ký hiệu $\exists x\in D$ và $\forall x\in D$ được dùng để nhắc rõ miền. Khi miền đã cố định, ta viết gọn $\exists x$ và $\forall x$.

## 2. Tồn tại và duy nhất là hai yêu cầu độc lập

Công thức:

$$
\exists x\,P(x)
$$

chỉ khẳng định **có ít nhất một** đối tượng thỏa $P$. Nó vẫn đúng nếu có hai, ba hoặc rất nhiều đối tượng thỏa điều kiện.

Để diễn đạt **có nhiều nhất một** đối tượng thỏa $P$, ta viết:

$$
\forall x\forall y\,
\bigl((P(x)\land P(y))\rightarrow x=y\bigr).
$$

Công thức nói: lấy bất kỳ hai đối tượng nào cùng thỏa $P$, chúng phải là cùng một đối tượng. Đây là điều kiện duy nhất, nhưng nó **không bảo đảm có đối tượng nào tồn tại**.

Nếu không có đối tượng nào thỏa $P$, tiền đề $P(x)\land P(y)$ luôn sai. Mọi kéo theo trong công thức đều đúng, nên toàn bộ điều kiện “nhiều nhất một” vẫn đúng.

| Số đối tượng thỏa $P$ | Có ít nhất một | Có nhiều nhất một | Có đúng một |
|---:|:---:|:---:|:---:|
| 0 | Sai | Đúng | Sai |
| 1 | Đúng | Đúng | Đúng |
| 2 | Đúng | Sai | Sai |
| 3 trở lên | Đúng | Sai | Sai |

Bảng này cho thấy muốn có đúng một, ta phải ghép **tồn tại** và **duy nhất**.

## 3. Diễn đạt tồn tại duy nhất

### 3.1. Ký hiệu và công thức khai triển

Ký hiệu:

$$
\exists!x\,P(x)
$$

được đọc là “tồn tại duy nhất một $x$ sao cho $P(x)$”, hay ngắn hơn là “có đúng một $x$ thỏa $P$”.

Đây có thể được xem là ký hiệu viết tắt của công thức dùng lượng từ thông thường:

$$
\exists x\left(
P(x)\land
\forall y\,(P(y)\rightarrow y=x)
\right).
$$

Cách đọc theo từng phần:

- $\exists x$: chọn được một nhân chứng.
- $P(x)$: nhân chứng đó thật sự thỏa yêu cầu.
- $\forall y(P(y)\rightarrow y=x)$: mọi đối tượng khác thỏa yêu cầu đều phải trùng với nhân chứng đã chọn.

Phần cuối không nói rằng miền chỉ có một đối tượng. Miền vẫn có thể có nhiều phần tử; chỉ các phần tử thỏa $P$ mới bị ràng buộc phải trùng nhau.

Một dạng tương đương khác là:

$$
\left(\exists x\,P(x)\right)
\land
\forall u\forall v\left(
(P(u)\land P(v))\rightarrow u=v
\right).
$$

Dạng này tách rõ hai nghĩa vụ: tìm được ít nhất một đối tượng và chứng minh không thể có hai đối tượng phân biệt cùng thỏa yêu cầu.

### 3.2. Ví dụ: đúng một máy chủ chính

Cho $Primary(s)$ nghĩa là “máy chủ $s$ đang giữ vai trò chính”. Yêu cầu “hệ thống có đúng một máy chủ chính” được viết:

$$
\exists s\left(
Primary(s)\land
\forall t\,(Primary(t)\rightarrow t=s)
\right).
$$

Xét ba trạng thái:

| Các máy chủ chính | Công thức đúng? | Lý do |
|---|:---:|---|
| Không có | Không | Không tìm được nhân chứng $s$ |
| Chỉ máy A | Có | A tồn tại và mọi máy chủ chính đều là A |
| Máy A và máy B, với $A\ne B$ | Không | Điều kiện duy nhất bị vi phạm |

Công thức mô tả trạng thái đang xét. Nếu yêu cầu phải đúng ở mọi thời điểm, ta còn cần mô hình hóa thời gian, chẳng hạn đưa thời điểm vào vị từ; không thể tự suy ra tính “luôn luôn” chỉ từ một lượng từ trên máy chủ.

### 3.3. Cách chứng minh một phát biểu tồn tại duy nhất

Để chứng minh $\exists!x\,P(x)$, thường làm hai bước:

1. **Tồn tại:** chỉ ra một đối tượng $a$ và chứng minh $P(a)$.
2. **Duy nhất:** lấy một đối tượng $b$ bất kỳ thỏa $P(b)$ rồi chứng minh $b=a$.

Ví dụ, trên miền số nguyên, xét $P(x)$ là $x+3=8$:

- $x=5$ thỏa điều kiện vì $5+3=8$.
- Nếu $b+3=8$ thì trừ 3 ở hai vế được $b=5$.

Vậy:

$$
\exists!x\in\mathbb Z\;(x+3=8).
$$

Chỉ tìm được nghiệm 5 chưa đủ để kết luận duy nhất; bước thứ hai mới loại trừ khả năng có nghiệm khác.

## 4. Có ít nhất k đối tượng

### 4.1. Ít nhất hai và ít nhất ba

“Có ít nhất hai đối tượng thỏa $P$” được viết:

$$
\exists x\exists y\,
\bigl(P(x)\land P(y)\land x\ne y\bigr).
$$

Điều kiện $x\ne y$ là thiết yếu. Hai biến khác tên vẫn có thể cùng nhận một giá trị.

Nếu viết:

$$
\exists x\exists y\,(P(x)\land P(y)),
$$

thì một đối tượng duy nhất thỏa $P$ đã đủ: cho cả $x$ và $y$ cùng chỉ đối tượng đó. Công thức này chỉ tương đương với “có ít nhất một đối tượng thỏa $P$”.

“Có ít nhất ba đối tượng thỏa $P$” là:

$$
\exists x\exists y\exists z\left(
P(x)\land P(y)\land P(z)
\land x\ne y\land x\ne z\land y\ne z
\right).
$$

Ba đối tượng phải **đôi một phân biệt**. Chỉ có $x\ne y$ và $y\ne z$ chưa đủ, vì vẫn có thể xảy ra $x=z$.

### 4.2. Mẫu tổng quát

Với một số nguyên $k\ge 1$ cố định, đặt:

$$
Distinct(x_1,\ldots,x_k)
\equiv
\bigwedge_{1\le i<j\le k}x_i\ne x_j.
$$

Khi $k=1$, không có cặp nào cần kiểm tra; điều kiện phân biệt được hiểu là đúng.

“Có ít nhất $k$ đối tượng thỏa $P$” có mẫu:

$$
\exists x_1\cdots\exists x_k\left(
\bigwedge_{i=1}^{k}P(x_i)
\land Distinct(x_1,\ldots,x_k)
\right).
$$

Đây là mẫu để tạo một công thức hữu hạn cho từng giá trị $k$ cố định. Ký hiệu $\bigwedge$ chỉ viết gọn một chuỗi phép hội; nó không tự biến số lượng biến lượng từ thành một số lượng thay đổi lúc chạy chương trình.

Ví dụ, “có ít nhất hai máy chủ sẵn sàng” chỉ cần hai nhân chứng sẵn sàng và khác nhau. Công thức không cấm máy thứ ba, thứ tư cũng sẵn sàng.

## 5. Có nhiều nhất k đối tượng

### 5.1. Tư tưởng: không thể chọn k + 1 đối tượng phân biệt

“Có nhiều nhất hai đối tượng thỏa $P$” có nghĩa là không tồn tại ba đối tượng đôi một phân biệt cùng thỏa $P$:

$$
\neg\exists x\exists y\exists z\left(
P(x)\land P(y)\land P(z)
\land x\ne y\land x\ne z\land y\ne z
\right).
$$

Một dạng tương đương là:

$$
\forall x\forall y\forall z\left(
(P(x)\land P(y)\land P(z))
\rightarrow
(x=y\lor x=z\lor y=z)
\right).
$$

Cách đọc: bất cứ khi nào lấy ba đối tượng thỏa $P$, ít nhất một cặp phải trùng nhau. Vì thế không thể có ba đối tượng phân biệt cùng thỏa điều kiện.

Lưu ý vế kết luận dùng phép **hoặc**. Nếu buộc tất cả các đối tượng bằng nhau, ta đang áp đặt nhiều nhất một, mạnh hơn yêu cầu nhiều nhất hai.

### 5.2. Mẫu tổng quát

Với $k\ge 0$ cố định:

$$
\text{Nhiều nhất }k
\quad\equiv\quad
\neg\bigl(\text{Ít nhất }k+1\bigr).
$$

Với $k\ge 1$, có thể khai triển thành:

$$
\forall x_1\cdots\forall x_{k+1}\left(
\left(\bigwedge_{i=1}^{k+1}P(x_i)\right)
\rightarrow
\bigvee_{1\le i<j\le k+1}x_i=x_j
\right).
$$

Công thức chấp nhận mọi số lượng từ 0 đến $k$. Nó không yêu cầu phải có đủ $k$ đối tượng.

Ví dụ, “mỗi yêu cầu được phép thử lại nhiều nhất ba lần” chấp nhận cả trường hợp không thử lại lần nào. Nếu cần đúng ba lần thì phải bổ sung điều kiện ít nhất ba.

## 6. Có đúng k đối tượng

### 6.1. Ghép cận dưới và cận trên

“Có đúng $k$ đối tượng thỏa $P$” nghĩa là:

$$
\bigl(\text{Có ít nhất }k\bigr)
\land
\bigl(\text{Có nhiều nhất }k\bigr).
$$

Với $k\ge 1$, một mẫu trực tiếp là:

$$
\exists x_1\cdots\exists x_k\left(
\bigwedge_{i=1}^{k}P(x_i)
\land Distinct(x_1,\ldots,x_k)
\land
\forall y\left(P(y)\rightarrow\bigvee_{i=1}^{k}y=x_i\right)
\right).
$$

Mẫu gồm ba thành phần:

1. Có $k$ nhân chứng thật sự thỏa $P$.
2. Các nhân chứng đôi một phân biệt.
3. Mọi đối tượng thỏa $P$ đều nằm trong danh sách nhân chứng đó.

Thành phần thứ ba là điều kiện **bao phủ hết**: không còn đối tượng thỏa $P$ nào ở ngoài danh sách.

### 6.2. Ví dụ: đúng hai người phê duyệt

Cho $Approver(x)$ nghĩa là “$x$ là người phê duyệt của hồ sơ đang xét”. Khi đó:

$$
\exists a\exists b\left(
Approver(a)\land Approver(b)\land a\ne b
\land
\forall c\left(Approver(c)\rightarrow(c=a\lor c=b)\right)
\right).
$$

- Nếu bỏ $a\ne b$, một người có thể đóng cả hai vai trò nhân chứng.
- Nếu bỏ điều kiện bao phủ, hồ sơ có ba người phê duyệt vẫn thỏa công thức còn lại.
- Nếu bỏ $Approver(a)\land Approver(b)$, danh sách bao phủ không bảo đảm cả hai người đều là người phê duyệt.

Có thể gộp điều kiện các nhân chứng thỏa $P$ và điều kiện bao phủ thành một tương đương:

$$
\exists a\exists b\left(
a\ne b\land
\forall c\left(Approver(c)\leftrightarrow(c=a\lor c=b)\right)
\right).
$$

Ở dạng này, hai chiều của $\leftrightarrow$ đều có vai trò: người phê duyệt phải nằm trong danh sách, và người nằm trong danh sách phải là người phê duyệt.

### 6.3. Trường hợp số lượng bằng không

“Không có đối tượng nào thỏa $P$”, “có đúng 0” và “có nhiều nhất 0” đều được viết:

$$
\neg\exists x\,P(x)
\quad\equiv\quad
\forall x\,\neg P(x).
$$

“Có ít nhất 0 đối tượng” luôn đúng, vì không đòi hỏi nhân chứng nào.

Nếu một tập con dùng làm miền xét là rỗng, chẳng hạn tập thành viên của một nhóm mới tạo, thì “mọi thành viên đều có thuộc tính $P$” có thể đúng trong khi “nhóm có một thành viên thỏa $P$” sai. Cần phân biệt lượng từ phổ quát với yêu cầu tồn tại ngay cả ở trường hợp biên này.

## 7. Ràng buộc số lượng theo từng đối tượng

Trong phần mềm, ràng buộc thường không đếm toàn hệ thống mà đếm riêng theo một tham số.

Giả sử:

- $U$ là tập người dùng.
- $A$ là tập tài khoản.
- $Owns(u,a)$ nghĩa là người dùng $u$ sở hữu tài khoản $a$.
- $Primary(a)$ nghĩa là $a$ được đánh dấu là tài khoản chính.
- $Active(a)$ nghĩa là $a$ đang hoạt động.

Đặt:

$$
Q(u,a)\equiv Owns(u,a)\land Primary(a)\land Active(a).
$$

### 7.1. Mỗi người dùng có đúng một tài khoản chính đang hoạt động

Yêu cầu được viết:

$$
\forall u\in U\;\exists!a\in A\;Q(u,a).
$$

Khai triển:

$$
\forall u\in U\;\exists a\in A\left(
Q(u,a)\land
\forall b\in A\,(Q(u,b)\rightarrow b=a)
\right).
$$

Nhân chứng $a$ được chọn bên trong phạm vi của $u$, nên có thể phụ thuộc vào người dùng đang xét. Người dùng An có tài khoản chính A1, người dùng Bình có tài khoản chính B1 vẫn hoàn toàn phù hợp.

Công thức chỉ đếm các tài khoản thỏa toàn bộ $Q(u,a)$. Nó cho phép một người có tài khoản phụ, tài khoản không hoạt động hoặc các tài khoản khác không thỏa đủ điều kiện đó.

Công thức cũng chưa cấm hai người dùng cùng sở hữu một tài khoản. Nếu nghiệp vụ yêu cầu mỗi tài khoản thuộc nhiều nhất một người dùng, phải viết thêm:

$$
\forall a\in A\;\forall u\in U\;\forall v\in U\left(
(Owns(u,a)\land Owns(v,a))\rightarrow u=v
\right).
$$

Đây là một ràng buộc khác, theo chiều ngược lại của quan hệ.

### 7.2. Thêm điều kiện cho nhóm đối tượng cần áp dụng

Nếu chỉ người dùng đã xác minh mới bắt buộc có đúng một tài khoản chính đang hoạt động, ta viết:

$$
\forall u\in U\left(
Verified(u)\rightarrow\exists!a\in A\;Q(u,a)
\right).
$$

Với người chưa xác minh, kéo theo trên không đặt ra giới hạn số lượng tài khoản chính đang hoạt động. Nếu họ phải có nhiều nhất một, cần nêu riêng điều kiện đó.

Không nên viết:

$$
\forall u\in U\left(
Verified(u)\land\exists!a\in A\;Q(u,a)
\right)
$$

để diễn đạt cùng yêu cầu. Công thức này còn bắt buộc **mọi người dùng đều đã xác minh**.

### 7.3. Thứ tự lượng từ làm thay đổi phạm vi đếm

Hai công thức sau khác nhau:

$$
\forall u\in U\;\exists!a\in A\;Q(u,a)
$$

và:

$$
\exists!a\in A\;\forall u\in U\;Q(u,a).
$$

Công thức thứ nhất nói mỗi người dùng có đúng một tài khoản phù hợp riêng với họ. Công thức thứ hai nói có đúng một tài khoản phù hợp với **tất cả** người dùng.

Ví dụ, An chỉ có A1 phù hợp, Bình chỉ có B1 phù hợp, với $A1\ne B1$: công thức thứ nhất đúng, công thức thứ hai sai.

Chiều ngược lại cũng không được bảo đảm. Giả sử A1 phù hợp với cả An lẫn Bình, còn A2 chỉ phù hợp với An. Khi đó chỉ A1 phù hợp với tất cả người dùng, nhưng An có hai tài khoản phù hợp. Công thức thứ hai đúng trong khi công thức thứ nhất sai.

## 8. Khóa dữ liệu và quan hệ hàm

### 8.1. Mã định danh không trùng là điều kiện nhiều nhất một

Cho $HasId(r,v)$ nghĩa là bản ghi $r$ mang giá trị mã $v$. Yêu cầu “mỗi giá trị mã định danh được gán cho nhiều nhất một bản ghi” là:

$$
\forall v\;\forall r\forall s\left(
(HasId(r,v)\land HasId(s,v))\rightarrow r=s
\right).
$$

Công thức này không bắt mọi mã có thể có đều phải được sử dụng. Mã chưa được gán cho bản ghi nào vẫn thỏa điều kiện duy nhất.

Nếu còn yêu cầu mỗi bản ghi có đúng một mã, viết thêm:

$$
\forall r\;\exists!v\;HasId(r,v).
$$

Hai công thức kiểm soát hai hướng khác nhau:

| Ràng buộc | Đối tượng cố định | Đối tượng được đếm |
|---|---|---|
| Mỗi bản ghi có đúng một mã | Bản ghi $r$ | Giá trị mã $v$ |
| Mỗi mã thuộc nhiều nhất một bản ghi | Giá trị mã $v$ | Bản ghi $r$ |

Không nên dùng một câu “mã là duy nhất” để thay thế cả hai yêu cầu mà không làm rõ nghĩa.

### 8.2. Khi nào một quan hệ biểu diễn một hàm?

Cho quan hệ $R\subseteq X\times Y$. Để $R$ biểu diễn một hàm toàn phần từ $X$ đến $Y$, cần:

$$
\forall x\in X\;\exists!y\in Y\;R(x,y).
$$

Với mỗi đầu vào, phải có đầu ra và đầu ra đó phải duy nhất.

Nếu chỉ có:

$$
\forall x\in X\;\forall y\in Y\;\forall z\in Y\left(
(R(x,y)\land R(x,z))\rightarrow y=z
\right),
$$

thì mỗi đầu vào có nhiều nhất một đầu ra, nhưng có thể có đầu vào chưa có đầu ra. Điều kiện này phù hợp với một hàm bộ phận.

Nếu chỉ có $\forall x\exists y\,R(x,y)$, mỗi đầu vào có ít nhất một đầu ra nhưng có thể có nhiều đầu ra; chưa đủ để biểu diễn hàm.

## 9. Phủ định ràng buộc số lượng

Biết cách phủ định giúp mô tả chính xác một trạng thái vi phạm và tìm phản ví dụ.

| Yêu cầu | Điều kiện vi phạm |
|---|---|
| Có ít nhất $k$, với $k\ge 1$ | Có nhiều nhất $k-1$ |
| Có nhiều nhất $k$, với $k\ge 0$ | Có ít nhất $k+1$ |
| Có đúng $k$, với $k\ge 1$ | Có nhiều nhất $k-1$ hoặc có ít nhất $k+1$ |
| Có đúng 0 | Có ít nhất 1 |
| Có đúng 1 | Không có đối tượng nào hoặc có ít nhất 2 |

Đặc biệt:

$$
\neg\exists!x\,P(x)
\equiv
\left(\forall x\,\neg P(x)\right)
\lor
\exists x\exists y\left(P(x)\land P(y)\land x\ne y\right).
$$

Vì vậy, phủ định của “có đúng một” không phải là “có đúng hai”. Ba, bốn hoặc nhiều hơn cũng vi phạm, và không có đối tượng nào cũng vi phạm.

Với yêu cầu:

$$
\forall u\in U\;\exists!a\in A\;Q(u,a),
$$

một phản ví dụ là **một người dùng cụ thể** không có tài khoản phù hợp hoặc có ít nhất hai tài khoản phù hợp phân biệt. Không cần mọi người dùng cùng vi phạm thì toàn bộ yêu cầu mới sai.

## 10. Chuyển sang kiểm tra trên một miền hữu hạn

Nếu $D$ hữu hạn, ta có thể đếm các phần tử thỏa $P$. Giả mã sau kiểm tra “có đúng $k$”:

```text
function hasExactlyK(D, P, k):
    require k is an integer and k >= 0
    require D lists each domain object exactly once

    count = 0

    for x in D:
        if P(x):
            count = count + 1
            if count > k:
                return false

    return count == k
```

Điều kiện vượt $k$ cho phép dừng sớm vì các phần tử còn lại không thể làm giảm số lượng đã đếm. Nếu chưa vượt $k$, cần duyệt hết để biết có đủ $k$ đối tượng và không có đối tượng phù hợp nào còn sót.

Với $n$ phần tử miền, thuật toán dùng thời gian $O(n)$ nếu mỗi lần tính $P(x)$ có chi phí hằng số, và dùng thêm $O(1)$ bộ nhớ cho bộ đếm. Để diễn giải trực tiếp như công thức logic, phép đánh giá $P$ phải kết thúc và miền cùng các thuộc tính đang xét cần ổn định trong lượt kiểm tra.

Ví dụ, danh sách `[A1, A1]` có hai vị trí nhưng chỉ có một đối tượng tài khoản A1. Nếu miền toán học là tập tài khoản, việc đếm cả hai vị trí sẽ sai. Ngược lại, nếu miền là các bản ghi giao dịch, hai giao dịch có cùng số tiền vẫn là hai đối tượng cần đếm riêng.

Đối với miền vô hạn, công thức logic vẫn có nghĩa nhưng không thể mặc nhiên kiểm tra bằng cách duyệt mọi phần tử. Khi đó thường cần chứng minh, khai thác cấu trúc của miền hoặc dùng các giả thiết bổ sung.

## 11. Các lỗi thường gặp và cách sửa

| Cách viết hoặc suy luận | Vấn đề | Cách sửa |
|---|---|---|
| Dùng $\exists xP(x)$ cho “đúng một” | Chưa có điều kiện duy nhất | Thêm $\forall y(P(y)\rightarrow y=x)$ trong phạm vi của nhân chứng |
| Chỉ chứng minh hai nghiệm bất kỳ bằng nhau | Chưa chứng minh có nghiệm | Bổ sung một nhân chứng thỏa điều kiện |
| Dùng hai biến tồn tại để đếm hai đối tượng | Hai biến có thể nhận cùng giá trị | Thêm điều kiện khác nhau |
| Chỉ viết $x\ne y$ và $y\ne z$ cho ba đối tượng | Vẫn cho phép $x=z$ | Liệt kê mọi cặp hoặc dùng ký hiệu đôi một phân biệt |
| Liệt kê $k$ nhân chứng cho “đúng $k$” | Vẫn có thể có đối tượng thứ $k+1$ | Thêm điều kiện bao phủ mọi đối tượng thỏa vị từ |
| Dùng điều kiện duy nhất cho toàn miền | Ép cả đối tượng không thỏa $P$ phải trùng nhau | Chỉ áp dụng khi cả hai đối tượng đều thỏa $P$ |
| Đổi $\forall x\exists!y$ thành $\exists!y\forall x$ | Đổi từ số lượng theo từng $x$ sang đối tượng chung | Giữ đúng phạm vi và thứ tự lượng từ |
| Đếm giá trị thuộc tính thay vì đếm đối tượng | Đổi đơn vị được đếm | Xác định miền và tiêu chuẩn bằng nhau trước |

Một ví dụ về lỗi ép toàn miền là:

$$
\exists x\left(P(x)\land\forall y\;(y=x)\right).
$$

Công thức này nói có một đối tượng thỏa $P$ và **mọi đối tượng trong miền** đều bằng nó. Nó chỉ đúng khi miền có đúng một phần tử và phần tử ấy thỏa $P$. Điều cần viết cho tồn tại duy nhất là kéo theo có điều kiện $P(y)$ ở tiền đề.

## 12. Bài tập tự kiểm tra

### Bài 1: Một bộ điều phối

Cho $Coordinator(x)$ nghĩa là “$x$ đang làm bộ điều phối”. Viết công thức nói có đúng một bộ điều phối.

**Gợi ý đáp án:**

$$
\exists c\left(
Coordinator(c)\land
\forall d\,(Coordinator(d)\rightarrow d=c)
\right).
$$

### Bài 2: Tối đa hai phiên đang hoạt động cho mỗi người dùng

Cho $SessionOf(s,u)$ nghĩa là phiên $s$ thuộc người dùng $u$, và $Active(s)$ nghĩa là phiên đang hoạt động. Đặt:

$$
T(u,s)\equiv SessionOf(s,u)\land Active(s).
$$

**Gợi ý đáp án**, với $u$ chạy trên tập người dùng và các biến phiên chạy trên tập phiên:

$$
\forall u\forall s_1\forall s_2\forall s_3\left(
(T(u,s_1)\land T(u,s_2)\land T(u,s_3))
\rightarrow
(s_1=s_2\lor s_1=s_3\lor s_2=s_3)
\right).
$$

Người dùng có 0, 1 hoặc 2 phiên hoạt động đều thỏa yêu cầu.

### Bài 3: Đúng hai bản sao sẵn sàng cho mỗi tài liệu

Cho $ReadyCopy(d,c)$ nghĩa là $c$ là bản sao sẵn sàng của tài liệu $d$.

**Gợi ý đáp án**, với $d$ chạy trên tài liệu và các biến còn lại chạy trên bản sao:

$$
\forall d\exists c_1\exists c_2\left(
ReadyCopy(d,c_1)\land ReadyCopy(d,c_2)\land c_1\ne c_2
\land
\forall c\left(ReadyCopy(d,c)\rightarrow(c=c_1\lor c=c_2)\right)
\right).
$$

### Bài 4: Tìm phản ví dụ

Một người viết:

$$
\exists a\exists b\left(P(a)\land P(b)\land a\ne b\right)
$$

và khẳng định công thức có nghĩa “có đúng hai đối tượng thỏa $P$”. Hãy xây dựng một mô hình bác bỏ cách hiểu đó.

**Gợi ý đáp án:** lấy miền $D=\{1,2,3\}$ và cho cả ba phần tử đều thỏa $P$. Chọn $a=1$, $b=2$ thì công thức đúng, dù có ba đối tượng thỏa $P$. Công thức chỉ nói “ít nhất hai”.

### Bài 5: Phủ định tính duy nhất

Hãy diễn đạt bằng lời và công thức tình huống vi phạm yêu cầu “mỗi nhóm có đúng một trưởng nhóm”.

**Gợi ý đáp án:** tồn tại một nhóm không có trưởng nhóm hoặc có ít nhất hai trưởng nhóm phân biệt. Nếu $Leads(p,g)$ nghĩa là người $p$ là trưởng nhóm của nhóm $g$, với các lượng từ được hiểu theo đúng miền, thì:

$$
\exists g\left[
\left(\forall p\,\neg Leads(p,g)\right)
\lor
\exists p\exists q\left(Leads(p,g)\land Leads(q,g)\land p\ne q\right)
\right].
$$

## 13. Quy trình viết một ràng buộc số lượng

Khi gặp một yêu cầu mới, có thể thực hiện theo thứ tự:

1. Chọn miền và xác định đối tượng được đếm.
2. Viết vị từ mô tả chính xác điều kiện chọn đối tượng.
3. Xác định số lượng là ít nhất, nhiều nhất hay đúng một giá trị.
4. Nếu ràng buộc áp dụng theo từng người, từng nhóm hoặc từng đầu vào, đặt lượng từ cho tham số đó ở bên ngoài.
5. Khi cần nhiều nhân chứng, buộc chúng đôi một phân biệt.
6. Khi cần đúng số lượng, vừa bảo đảm đủ nhân chứng vừa loại trừ mọi đối tượng bổ sung.
7. Thử các trường hợp 0, thiếu một, vừa đủ và thừa một đối tượng để phát hiện cách hiểu sai.

Tồn tại duy nhất là trường hợp “đúng một”. Từ trường hợp này, cùng hai thành phần tồn tại và giới hạn số lượng, ta có thể xây dựng các ràng buộc chính xác cho dữ liệu, quan hệ hàm và trạng thái của hệ thống.