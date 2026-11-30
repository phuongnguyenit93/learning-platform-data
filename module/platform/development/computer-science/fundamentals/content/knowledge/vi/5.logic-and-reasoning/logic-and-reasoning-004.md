# Phủ định mệnh đề và các quy tắc De Morgan

> **Chương:** Logic và suy luận  
> **Trọng tâm:** Hiểu cách phủ định một phát biểu logic, chứng minh và vận dụng hai quy tắc De Morgan; chuyển đổi điều kiện trong thuật toán, chương trình, tập hợp và các mô hình có lượng từ.

Giả sử hệ thống thư viện chỉ cho phép mượn sách khi **người dùng đã đăng nhập và tài khoản còn hiệu lực**. Một lập trình viên cần xác định điều kiện để **từ chối** thao tác mượn. Có phải người dùng vừa *chưa đăng nhập* **và** *tài khoản không còn hiệu lực* thì mới bị từ chối?

Không. Chỉ cần **một** trong hai điều kiện bắt buộc không thỏa là thao tác đã phải bị từ chối. Ta cần phân biệt:

- Điều kiện cho phép: “Đã đăng nhập **và** tài khoản còn hiệu lực”.
- Phủ định đúng: “**Chưa đăng nhập hoặc** tài khoản **không** còn hiệu lực”.

Phép biến đổi từ **không (A và B)** thành **(không A) hoặc (không B)** là một trong hai **quy tắc De Morgan**. Chúng xuất hiện thường xuyên trong rẽ nhánh chương trình, kiểm thử, truy vấn dữ liệu, thiết kế mạch logic và suy luận về hành vi của hệ thống.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Xác định mệnh đề, giá trị đúng/sai và ý nghĩa của phép phủ định.
2. Viết đúng hai quy tắc De Morgan bằng lời, ký hiệu logic và bảng chân trị.
3. Phủ định các điều kiện lồng nhau, các so sánh và các phát biểu có lượng từ “mọi”, “tồn tại”.
4. Phân biệt phép phủ định của mệnh đề kéo theo với phủ định thông thường của từng vế.
5. Áp dụng quy tắc vào điều kiện trong Python, phân quyền, truy vấn cơ sở dữ liệu và thiết kế kiểm thử.
6. Nhận diện giới hạn khi lập trình với giá trị không phải Boolean, `NULL` hoặc số dấu phẩy động đặc biệt.

## 2. Mệnh đề và giá trị chân trị

Trong **logic mệnh đề**, một **mệnh đề** là một phát biểu có giá trị chân trị được xác định: **đúng** (ký hiệu \(T\)) hoặc **sai** (ký hiệu \(F\)). Chẳng hạn:

| Phát biểu | Có phải mệnh đề? | Giải thích |
| --- | --- | --- |
| “2 là số chẵn.” | Có | Đúng. |
| “7 nhỏ hơn 3.” | Có | Sai. |
| “Mã sách `000127` đang tồn tại trong danh mục.” | Có, khi danh mục và thời điểm được xác định | Đúng hoặc sai theo dữ liệu tại thời điểm xét. |
| “Hãy mở cửa!” | Không theo nghĩa mệnh đề thông thường | Đây là câu mệnh lệnh, không khẳng định sự thật đúng/sai. |
| “\(x > 5\)” với \(x\) chưa xác định | Là **mệnh đề chứa biến**, chưa có một giá trị chân trị cố định | Cần gán \(x\) hoặc bổ sung lượng từ. |

Phát biểu \(P\) có thể viết:

\[
P = \text{“Người dùng đã đăng nhập”}.
\]

Phát biểu \(Q\) có thể viết:

\[
Q = \text{“Tài khoản còn hiệu lực”}.
\]

Ta sẽ dùng các ký hiệu:

| Ký hiệu | Tên | Ý nghĩa |
| --- | --- | --- |
| \(\neg P\) | Phủ định (*NOT*) | “Không phải \(P\)”. |
| \(P\land Q\) | Hội (*AND*) | Cả \(P\) và \(Q\) đều đúng. |
| \(P\lor Q\) | Tuyển bao hàm (*OR*) | Ít nhất một trong \(P,Q\) đúng; cả hai cùng đúng vẫn thỏa. |
| \(P\Rightarrow Q\) | Kéo theo (*implication*) | “Nếu \(P\) thì \(Q\)” theo nghĩa logic hình thức. |
| \(P\Leftrightarrow Q\) | Tương đương (*biconditional*) | \(P,Q\) có cùng giá trị chân trị. |

**Lưu ý về OR:** Trong logic mệnh đề thông dụng, \(\lor\) là **hoặc bao hàm**. Nếu yêu cầu “đúng một trong hai”, đó là **hoặc loại trừ** (*XOR*), một phép khác. Không nên tự hiểu từ “hoặc” trong ngôn ngữ tự nhiên là XOR nếu không có ràng buộc rõ ràng.

### 2.1. Bảng chân trị của NOT, AND và OR

| \(P\) | \(Q\) | \(\neg P\) | \(P\land Q\) | \(P\lor Q\) |
| :---: | :---: | :---: | :---: | :---: |
| T | T | F | T | T |
| T | F | F | F | T |
| F | T | T | F | T |
| F | F | T | F | F |

Một bảng chân trị liệt kê các tổ hợp đầu vào Boolean và cho biết kết quả của biểu thức ở từng tổ hợp. Khi có \(n\) biến mệnh đề độc lập, bảng đầy đủ có \(2^n\) hàng.

## 3. Phủ định một mệnh đề là gì?

Phủ định \(P\), ký hiệu \(\neg P\), là phát biểu đúng khi \(P\) sai và sai khi \(P\) đúng.

| \(P\) | \(\neg P\) |
| :---: | :---: |
| T | F |
| F | T |

Ví dụ:

- \(P\): “Số sách còn khả dụng lớn hơn 0”.
- \(\neg P\): “Số sách còn khả dụng **không lớn hơn 0**”.
- Nếu số sách là một số nguyên thông thường, \(\neg P\) tương đương “số sách nhỏ hơn hoặc bằng 0”.

Phủ định cần áp dụng cho **toàn bộ ý nghĩa** của phát biểu. Không thể chỉ chèn chữ “không” vào vị trí tùy ý rồi giả định kết quả đúng.

### 3.1. Phủ định kép

Phủ định của phủ định đưa ta trở lại mệnh đề ban đầu:

\[
\neg(\neg P)\equiv P.
\]

Ví dụ, “không đúng rằng người dùng **chưa** đăng nhập” tương đương “người dùng **đã** đăng nhập”, trong mô hình chỉ có hai giá trị đúng/sai và mệnh đề được định nghĩa rõ.

Ký hiệu \(\equiv\) ở đây chỉ **tương đương logic**: hai biểu thức cho cùng giá trị chân trị với mọi cách gán các biến. Đây không phải phép gán biến trong chương trình.

### 3.2. Phủ định khác với đổi dấu tùy tiện

Xét mệnh đề “mọi bản ghi đều hợp lệ”. Phủ định đúng là “**tồn tại ít nhất một bản ghi không hợp lệ**”, không phải “mọi bản ghi đều không hợp lệ”.

Tương tự, phủ định “người dùng có quyền A hoặc quyền B” là “người dùng không có quyền A **và** không có quyền B”. Việc đổi **hoặc** thành **và** là bắt buộc khi đẩy phủ định vào trong hai vế, như phần tiếp theo.

## 4. Hai quy tắc De Morgan

Với hai mệnh đề \(P,Q\), ta có:

\[
\boxed{\neg(P\land Q)\equiv(\neg P)\lor(\neg Q)}
\]

\[
\boxed{\neg(P\lor Q)\equiv(\neg P)\land(\neg Q)}
\]

Đọc bằng lời:

1. **Không phải cả P và Q** tương đương **không P hoặc không Q**.
2. **Không phải P hoặc Q** tương đương **không P và không Q**.

Ghi nhớ nguyên tắc thao tác: **khi đẩy NOT qua dấu ngoặc, đổi AND thành OR, đổi OR thành AND, đồng thời phủ định từng vế bên trong.**

### 4.1. Hiểu quy tắc thứ nhất bằng trực giác

Điều kiện `P AND Q` chỉ đúng khi **cả hai** cùng đúng. Vì vậy, điều kiện **không thỏa** nếu **ít nhất một** vế sai:

\[
\neg(P\land Q)\equiv\neg P\lor\neg Q.
\]

Ví dụ:

> “Không đúng rằng người mượn đã đăng nhập **và** còn quyền mượn”.

Nghĩa là:

> “Người mượn **chưa đăng nhập** **hoặc** **không còn quyền mượn**”.

Hai điều kiện phủ định có thể cùng đúng. OR ở đây không yêu cầu chỉ một điều kiện sai.

### 4.2. Hiểu quy tắc thứ hai bằng trực giác

Điều kiện `P OR Q` đúng khi **ít nhất một** vế đúng. Muốn nó **sai**, phải làm cho **cả hai** vế sai:

\[
\neg(P\lor Q)\equiv\neg P\land\neg Q.
\]

Ví dụ:

> “Không đúng rằng người dùng là chủ tài liệu **hoặc** quản trị viên”.

Nghĩa là:

> “Người dùng **không phải** chủ tài liệu **và** **không phải** quản trị viên”.

### 4.3. Chứng minh bằng bảng chân trị

Để xác nhận hai biểu thức tương đương, chỉ cần so sánh cột kết quả ở mọi tổ hợp của \(P,Q\):

| \(P\) | \(Q\) | \(\neg(P\land Q)\) | \(\neg P\lor\neg Q\) | \(\neg(P\lor Q)\) | \(\neg P\land\neg Q\) |
| :---: | :---: | :---: | :---: | :---: | :---: |
| T | T | F | F | F | F |
| T | F | T | T | F | F |
| F | T | T | T | F | F |
| F | F | T | T | T | T |

Cột 3 trùng hoàn toàn với cột 4, cột 5 trùng hoàn toàn với cột 6. Do đó, cả hai quy tắc De Morgan đều đúng đối với **mọi** cách gán Boolean cho \(P,Q\).

Một ví dụ đơn lẻ chỉ minh họa, còn bảng chân trị đầy đủ là cách **kiểm chứng vét cạn** cho biểu thức hai biến này.

## 5. Cách phủ định một điều kiện phức hợp

Ta thực hiện theo quy trình:

1. Xác định **toàn bộ biểu thức cần phủ định**.
2. Đặt ngoặc rõ ràng để xác định cấu trúc `AND` và `OR`.
3. Áp dụng De Morgan từ ngoài vào trong; đổi phép nối và phủ định các thành phần.
4. Rút gọn phủ định kép nếu có.
5. Kiểm tra lại bằng bảng chân trị, ví dụ phản chứng hoặc thử các trường hợp biên.

### 5.1. Ví dụ hai điều kiện

Biểu thức ban đầu:

\[
P\land Q.
\]

Phủ định cả biểu thức:

\[
\neg(P\land Q).
\]

Theo De Morgan:

\[
\neg P\lor\neg Q.
\]

Phủ định **không** phải là \(\neg P\land\neg Q\), vì kết quả ấy chỉ đúng khi **cả hai** vế sai, trong khi phủ định của `P AND Q` phải đúng ngay khi **một** vế sai.

### 5.2. Ví dụ ba điều kiện

Giả sử muốn cho phép nhập kho khi:

```text
co_quyen AND (ma_sach_hop_le OR duoc_phep_tao_ma)
```

Đặt \(A=\) có quyền, \(B=\) mã hợp lệ, \(C=\) được phép tạo mã. Điều kiện bị từ chối là:

\[
\begin{aligned}
&\neg\bigl(A\land(B\lor C)\bigr)\\
&\equiv\neg A\lor\neg(B\lor C)\\
&\equiv\neg A\lor(\neg B\land\neg C).
\end{aligned}
\]

Đọc là: **không có quyền**, hoặc **vừa có mã không hợp lệ vừa không được phép tạo mã**.

Đây là lỗi phổ biến khi lập trình: biến đổi thành

```text
(NOT A OR NOT B) AND NOT C
```

Biểu thức sai này làm thay đổi cách nhóm điều kiện. Khi phủ định cấu trúc lồng nhau, cần giữ ngoặc theo từng bước.

### 5.3. Ví dụ hai nhóm điều kiện

Ta muốn phủ định:

\[
(A\land B)\lor(C\land\neg D).
\]

Thao tác:

\[
\begin{aligned}
&\neg\bigl((A\land B)\lor(C\land\neg D)\bigr)\\
&\equiv\neg(A\land B)\land\neg(C\land\neg D)\\
&\equiv(\neg A\lor\neg B)\land(\neg C\lor\neg\neg D)\\
&\equiv(\neg A\lor\neg B)\land(\neg C\lor D).
\end{aligned}
\]

Ở bước cuối, \(\neg\neg D\equiv D\) nhờ quy tắc phủ định kép. Ta không thể đổi tùy ý dấu ngoặc; kết quả phải giữ đúng thứ tự nhóm của điều kiện.

### 5.4. Mở rộng cho nhiều vế

Với \(n\) mệnh đề:

\[
\neg(P_1\land P_2\land\cdots\land P_n)
\equiv \neg P_1\lor\neg P_2\lor\cdots\lor\neg P_n,
\]

\[
\neg(P_1\lor P_2\lor\cdots\lor P_n)
\equiv \neg P_1\land\neg P_2\land\cdots\land\neg P_n.
\]

Quy tắc áp dụng nhờ lặp lại công thức hai vế; các phép \(\land\) và \(\lor\) có tính kết hợp. Điều kiện “không phải mọi bước đều thành công” vì thế đồng nghĩa “ít nhất một bước thất bại”, nếu mỗi bước có trạng thái đúng/sai đã xác định.

## 6. Phủ định phép so sánh và chú ý ranh giới

Trong miền số được sắp thứ tự thông thường, có thể phủ định các so sánh:

| Điều kiện | Phủ định |
| --- | --- |
| \(x=5\) | \(x\ne5\) |
| \(x\ne5\) | \(x=5\) |
| \(x>5\) | \(x\le5\) |
| \(x\ge5\) | \(x<5\) |
| \(x<5\) | \(x\ge5\) |
| \(x\le5\) | \(x>5\) |

Điều này cho phép rút gọn điều kiện có nhiều so sánh.

### 6.1. Phủ định khoảng giá trị

Một sản phẩm được giảm giá khi \(100\le x\le500\), trong đó \(x\) là giá trị đơn hàng:

\[
\text{Trong khoảng}=(x\ge100)\land(x\le500).
\]

Phủ định:

\[
\begin{aligned}
\neg\bigl((x\ge100)\land(x\le500)\bigr)
&\equiv (x<100)\lor(x>500).
\end{aligned}
\]

Phía ngoài khoảng gồm **nhỏ hơn 100 hoặc lớn hơn 500**. Hai điểm biên 100 và 500 **không** thuộc phía ngoài nếu khoảng ban đầu gồm cả hai biên.

Ngược lại:

\[
\neg((x<100)\lor(x>500))
\equiv(x\ge100)\land(x\le500).
\]

### 6.2. Ví dụ lỗi biên

Điều kiện ban đầu:

```python
hop_le = (0 <= so_luong <= 100)
```

Phủ định đúng, với `so_luong` là số nguyên:

```python
khong_hop_le = (so_luong < 0) or (so_luong > 100)
```

Biểu thức

```python
khong_hop_le = (so_luong <= 0) or (so_luong >= 100)
```

**sai** nếu 0 và 100 được phép: nó sẽ từ chối cả hai đầu mút. Khi biến đổi điều kiện, cần kiểm tra các giá trị **ngay tại biên**, không chỉ giá trị ở trong hoặc ngoài khoảng.

### 6.3. Giới hạn: số không thông thường, NaN và giá trị thiếu

Trong Python, giá trị dấu phẩy động đặc biệt `nan` (*Not a Number*) không tuân theo cách so sánh tổng thứ tự thông thường:

```python
x = float("nan")
print(not (x > 0))  # True
print(x <= 0)        # False
```

Với `NaN`, biểu thức `not (x > 0)` **không tương đương** với `x <= 0`. Điều này **không phủ nhận De Morgan**: De Morgan vẫn đúng với các biểu thức Boolean `P` và `Q`. Điều bị sai là bước phụ **đổi phép so sánh** mà ta đã ngầm giả định các giá trị có trật tự đầy đủ.

Nếu dữ liệu có thể là `NaN`, `None` hoặc giá trị thiếu, hãy xác định rõ cách xử lý trước khi thay thế các phép phủ định bằng toán tử so sánh “đối ngẫu”. Các ví dụ đại số trên giả định số bình thường với quan hệ thứ tự tương ứng.

## 7. Phủ định mệnh đề kéo theo

Ngoài AND/OR, còn có mệnh đề dạng “nếu \(P\) thì \(Q\)”:

\[
P\Rightarrow Q.
\]

Trong logic mệnh đề:

\[
P\Rightarrow Q \equiv \neg P\lor Q.
\]

Để phủ định:

\[
\begin{aligned}
\neg(P\Rightarrow Q)
&\equiv\neg(\neg P\lor Q)\\
&\equiv\neg\neg P\land\neg Q\\
&\equiv P\land\neg Q.
\end{aligned}
\]

Vậy **phủ định của “nếu P thì Q” là “P đúng và Q sai”**.

Ví dụ:

> Quy tắc: “Nếu yêu cầu mượn được chấp nhận, thì hệ thống tạo một phiếu mượn”.

Để chứng minh quy tắc **bị vi phạm**, cần chỉ ra:

> “Có yêu cầu được chấp nhận **nhưng** hệ thống **không** tạo phiếu mượn”.

Sự kiện “yêu cầu không được chấp nhận” tự nó **không** bác bỏ quy tắc trên. Bởi mệnh đề kéo theo \(P\Rightarrow Q\) chỉ sai khi \(P\) đúng và \(Q\) sai.

### 7.1. Bảng chân trị cho phủ định phép kéo theo

| \(P\) | \(Q\) | \(P\Rightarrow Q\) | \(\neg(P\Rightarrow Q)\) | \(P\land\neg Q\) |
| :---: | :---: | :---: | :---: | :---: |
| T | T | T | F | F |
| T | F | F | T | T |
| F | T | T | F | F |
| F | F | T | F | F |

Chỉ một hàng là phản ví dụ của mệnh đề kéo theo. Khi thiết kế kiểm thử và đặc tả, việc tìm **trường hợp tiền đề đúng nhưng kết luận sai** là cách tự nhiên để kiểm tra một quy tắc dạng “nếu… thì…”.

## 8. Phủ định các phát biểu “mọi” và “tồn tại”

Trong thực tế, yêu cầu kỹ thuật thường nhắc tới **toàn bộ** phần tử hoặc **ít nhất một** phần tử:

- “**Mọi** yêu cầu hợp lệ đều phải được kiểm tra quyền”.
- “**Tồn tại** một mã sách trùng trong danh mục”.
- “**Không có** phiếu nào có số bản mượn âm”.

Các từ “mọi” và “tồn tại” được hình thức hóa bằng **lượng từ**:

| Ký hiệu | Tên | Diễn giải |
| --- | --- | --- |
| \(\forall x\in D: P(x)\) | Lượng từ phổ quát | Với mọi \(x\) thuộc miền \(D\), \(P(x)\) đúng. |
| \(\exists x\in D: P(x)\) | Lượng từ tồn tại | Có ít nhất một \(x\) thuộc \(D\) mà \(P(x)\) đúng. |

### 8.1. Hai quy tắc phủ định lượng từ

\[
\boxed{\neg(\forall x\in D:\ P(x))
\equiv\exists x\in D:\ \neg P(x)}
\]

\[
\boxed{\neg(\exists x\in D:\ P(x))
\equiv\forall x\in D:\ \neg P(x)}
\]

Đọc:

1. **Không phải mọi \(x\) đều thỏa \(P\)** ⇔ **Có ít nhất một \(x\) không thỏa \(P\)**.
2. **Không tồn tại \(x\) thỏa \(P\)** ⇔ **Mọi \(x\) đều không thỏa \(P\)**.

Ví dụ:

| Phát biểu | Phủ định đúng |
| --- | --- |
| “Mọi phiếu mượn đều có người chịu trách nhiệm”. | “Tồn tại ít nhất một phiếu mượn không có người chịu trách nhiệm”. |
| “Có ít nhất một người dùng đang đăng nhập”. | “Không có người dùng nào đang đăng nhập”. |
| “Mọi yêu cầu đều được phản hồi dưới 1 giây”. | “Có ít nhất một yêu cầu có thời gian phản hồi **không dưới 1 giây**”. |
| “Tồn tại bản ghi có mã sách trùng”. | “Mọi cặp bản ghi khác nhau đều có mã sách khác nhau”. |

Ở dòng cuối, để phát biểu thật chính xác cần xác định miền là các **cặp bản ghi khác nhau**; tránh nhầm điều kiện về một bản ghi riêng lẻ với tính duy nhất của toàn bộ tập.

### 8.2. Tại sao “không phải tất cả” không phải “tất cả đều không”?

Giả sử ba đơn mượn lần lượt có trạng thái `Đã duyệt, Chờ duyệt, Đã duyệt`.

- “Mọi đơn đều đã duyệt” là **sai**.
- “Không phải mọi đơn đều đã duyệt” là **đúng**, vì có đơn đang chờ.
- “Mọi đơn đều chưa duyệt” là **sai**, vì vẫn có hai đơn đã duyệt.

Đây là lỗi ngôn ngữ rất thường gặp: khi phủ định lượng từ phổ quát, phải chuyển sang **tồn tại một phản ví dụ**, không tự biến toàn bộ miền thành phủ định.

### 8.3. Miền rỗng

Nếu miền \(D\) rỗng:

- \(\forall x\in D:P(x)\) được xem là **đúng** trong logic cổ điển, vì không có phản ví dụ.
- \(\exists x\in D:P(x)\) là **sai**, vì không có phần tử nào làm chứng.

Do đó các quy tắc phủ định lượng từ vẫn nhất quán ngay cả với miền rỗng. Trong kiểm thử, điều này nhắc ta cần kiểm tra **danh sách rỗng**: một phép `all(...)` có thể trả `True` với danh sách rỗng mà vẫn đúng theo định nghĩa toán học, dù nghiệp vụ có thể yêu cầu danh sách phải có ít nhất một phần tử.

### 8.4. Nhiều lượng từ lồng nhau

Giả sử “mỗi người dùng đều có **ít nhất một** cuốn sách yêu thích”:

\[
\forall u\in U:\ \exists b\in B:\ Favorite(u,b).
\]

Phủ định:

\[
\begin{aligned}
&\neg\bigl(\forall u\in U:\exists b\in B:Favorite(u,b)\bigr)\\
&\equiv\exists u\in U:\neg\bigl(\exists b\in B:Favorite(u,b)\bigr)\\
&\equiv\exists u\in U:\forall b\in B:\neg Favorite(u,b).
\end{aligned}
\]

Nghĩa là **tồn tại một người dùng không yêu thích bất kỳ cuốn sách nào** trong miền \(B\). Thứ tự lượng từ rất quan trọng: “mỗi người có ít nhất một cuốn yêu thích” **không** đồng nghĩa “có một cuốn được tất cả mọi người yêu thích”.

## 9. Mở rộng De Morgan sang tập hợp và điều kiện lọc

Logic mệnh đề có liên hệ trực tiếp với phép toán tập hợp.

Giả sử \(D\) là toàn bộ sách trong danh mục:

- \(A\): tập sách thuộc chuyên mục khoa học máy tính.
- \(B\): tập sách đang có bản khả dụng.

Khi đó:

- \(A\cap B\): sách **thuộc chuyên mục khoa học máy tính và còn khả dụng**.
- \(A\cup B\): sách **thuộc chuyên mục khoa học máy tính hoặc còn khả dụng**.
- \(D\setminus A\): sách **không** thuộc chuyên mục khoa học máy tính trong miền \(D\).

Hai quy tắc De Morgan cho tập hợp:

\[
D\setminus(A\cap B)
=(D\setminus A)\cup(D\setminus B),
\]

\[
D\setminus(A\cup B)
=(D\setminus A)\cap(D\setminus B).
\]

Quy tắc thứ nhất cho biết: sách **không đồng thời thuộc chuyên mục và còn khả dụng** là sách **không thuộc chuyên mục hoặc không còn khả dụng**. Quy tắc thứ hai cho biết: sách **không thuộc chuyên mục cũng không còn khả dụng** là sách nằm **ngoài cả hai tập**.

### 9.1. Hình dung bằng tập điều kiện

Một bộ lọc “loại bỏ sách thuộc cả \(A\) lẫn \(B\)” giữ lại mọi phần tử **ngoài giao** \(A\cap B\). Điều kiện của các phần tử được giữ lại là:

```text
(không thuộc A) OR (không thuộc B)
```

Không phải:

```text
(không thuộc A) AND (không thuộc B)
```

Điều kiện sai thứ hai chỉ giữ lại các sách không thuộc **cả hai tập**, làm mất các phần tử vốn chỉ thuộc một tập. Đây là khác biệt quan trọng khi thiết kế truy vấn và các bộ lọc giao diện.

## 10. Áp dụng De Morgan trong mã nguồn

### 10.1. Rút gọn điều kiện từ chối

Giả sử một API chỉ chấp nhận thao tác nếu người dùng **đã xác thực** và (**là chủ sở hữu** hoặc **là quản trị viên**):

```python
def duoc_phep(xac_thuc: bool, chu_so_huu: bool, quan_tri: bool) -> bool:
    return xac_thuc and (chu_so_huu or quan_tri)


def bi_tu_choi(xac_thuc: bool, chu_so_huu: bool, quan_tri: bool) -> bool:
    return (not xac_thuc) or ((not chu_so_huu) and (not quan_tri))
```

Ta có:

\[
\begin{aligned}
&\neg(A\land(B\lor C))\\
&\equiv\neg A\lor\neg(B\lor C)\\
&\equiv\neg A\lor(\neg B\land\neg C).
\end{aligned}
\]

Điều kiện từ chối trở nên dễ đọc dưới dạng:

> “Từ chối nếu **chưa xác thực**, hoặc **vừa không là chủ sở hữu vừa không là quản trị viên**.”

Trong hệ thống thật, các biến phải được tính từ nguồn thông tin có thẩm quyền. Đổi cách viết Boolean không tự giải quyết việc xác thực, phân quyền hay giả mạo danh tính.

### 10.2. Kiểm chứng hai biểu thức bằng mọi tổ hợp Boolean

Để tự kiểm tra phép biến đổi có đúng, ta có thể duyệt \(2^3=8\) tổ hợp của ba điều kiện:

```python
from itertools import product


for a, b, c in product((False, True), repeat=3):
    goc = not (a and (b or c))
    de_morgan = (not a) or ((not b) and (not c))
    assert goc == de_morgan
```

Đây là phép kiểm chứng vét cạn với **ba biến Boolean**, không có nghĩa có thể vét cạn mọi đầu vào và mọi trạng thái của cả ứng dụng thực. Việc khớp giữa hai biểu thức chứng minh **tương đương logic** trong miền xét, không chứng minh quy tắc nghiệp vụ ban đầu đã được lựa chọn đúng.

### 10.3. Giữ ngoặc rõ ràng

Trong Python, với các toán tử logic `not`, `and`, `or`, thứ tự ưu tiên thường là:

1. `not`,
2. `and`,
3. `or`.

Vì thế:

```python
not a and b       # (not a) and b
not (a and b)     # (not a) or (not b)
```

Hai biểu thức **không tương đương**. Chẳng hạn \(a=True\), \(b=False\) cho:

| Biểu thức | Kết quả |
| --- | --- |
| `(not a) and b` | `False` |
| `not (a and b)` | `True` |

Trong điều kiện lồng nhau, thêm ngoặc thường làm ý định rõ ràng hơn so với dựa vào thứ tự ưu tiên.

### 10.4. Giá trị không phải Boolean trong Python

Trong Python, `not` luôn trả về giá trị Boolean, nhưng `and` và `or` có thể **trả về chính toán hạng** thay vì `True` hoặc `False`:

```python
print("" or "du_phong")  # "du_phong"
print("" and "du_phong") # ""
print(not "")            # True
```

Các phép toán dựa trên quy tắc **truthiness**. Vì vậy, nếu viết:

```python
ket_qua = a or b
```

đừng mặc định `ket_qua` luôn có kiểu `bool`. Để trao đổi về De Morgan như các phép biến đổi logic đúng/sai, nên bảo đảm các mệnh đề đại diện cho giá trị Boolean hoặc hiểu rõ cách ngôn ngữ chuyển đổi giá trị sang Boolean.

**Đánh giá ngắn mạch (*short-circuit evaluation*):** với `and` và `or`, Python có thể không đánh giá vế thứ hai nếu đã xác định được kết quả. Hai cách viết De Morgan cơ bản **giữ nguyên thứ tự các vế** sẽ kiểm tra cùng các vế trong điều kiện Boolean thông thường. Tuy nhiên, các phép tái cấu trúc logic **khác** như đổi thứ tự, phân phối hoặc nhân bản biểu thức có thể thay đổi số lần hoặc thứ tự thực hiện tác dụng phụ (ghi tệp, gửi yêu cầu, tăng biến đếm), dù biểu thức vẫn tương đương về chân trị khi xét các mệnh đề thuần. Khi tái cấu trúc, giữ điều kiện thuần (không tác dụng phụ) sẽ dễ kiểm chứng hơn.

## 11. Cơ sở dữ liệu: logic Boolean và giá trị NULL

SQL thường sử dụng **logic ba giá trị** trong các biểu thức có `NULL`:

- `TRUE`,
- `FALSE`,
- `UNKNOWN` — khi kết quả không xác định từ dữ liệu, chẳng hạn so sánh một giá trị không biết.

Ví dụ, biểu thức `age >= 18` có thể là `UNKNOWN` nếu `age IS NULL`. Toán tử `NOT UNKNOWN` vẫn là `UNKNOWN`, không biến thành `TRUE`.

### 11.1. Cẩn thận khi lọc dữ liệu thiếu

Giả sử bảng người dùng có cột `active` có thể nhận `TRUE`, `FALSE` hoặc `NULL`.

```sql
SELECT user_id
FROM users
WHERE NOT (active = TRUE);
```

Truy vấn trên trả các hàng mà điều kiện ở `WHERE` là `TRUE`. Với `active = NULL`, phép so sánh `active = TRUE` là `UNKNOWN`; phủ định vẫn `UNKNOWN` nên hàng bị loại khỏi kết quả.

Nếu nghiệp vụ định nghĩa “không hoạt động” phải bao gồm cả giá trị chưa được xác định, người thiết kế cần **viết rõ quy ước**:

```sql
SELECT user_id
FROM users
WHERE active = FALSE OR active IS NULL;
```

Hai truy vấn có thể cho kết quả khác nhau vì yêu cầu nghiệp vụ về dữ liệu thiếu khác nhau. Đừng tự suy diễn `NULL` thành `FALSE`.

### 11.2. De Morgan có còn đúng trong SQL không?

Với các toán tử logic chuẩn `AND`, `OR` và `NOT` của SQL, các đẳng thức De Morgan **vẫn được bảo toàn trong logic ba giá trị thông dụng của SQL**:

```sql
-- Hai điều kiện logic tương đương trong SQL:
NOT (a AND b)
(NOT a) OR (NOT b)
```

Nhưng kết quả có thể là `UNKNOWN`; `WHERE` chỉ giữ các hàng có điều kiện là `TRUE`. Điều gây lỗi thường là **giả định về NULL** hoặc thay `NOT` bằng toán tử so sánh đối ngẫu mà chưa xét kiểu dữ liệu, không phải bản thân De Morgan.

Ví dụ, với giá trị `NULL`:

```sql
-- Hai biểu thức cùng cho UNKNOWN khi x là NULL:
NOT (x > 5)
x <= 5
```

Trong SQL, cả hai trường hợp trên đều là `UNKNOWN` khi `x IS NULL`, nên hai biểu thức *có cùng kết quả UNKNOWN ở trường hợp này*. Tuy nhiên, điểm quan trọng khi muốn chọn các hàng bị thiếu là **cả hai đều không chọn hàng NULL**. Nếu yêu cầu “giá trị không lớn hơn 5 hoặc chưa biết”, phải thêm điều kiện rõ ràng:

```sql
WHERE x <= 5 OR x IS NULL
```

Không được tự coi `NOT (x > 5)` sẽ bao gồm tất cả hàng chưa có giá trị. Với kiểu số thông thường trong SQL, `NOT (x > 5)` và `x <= 5` là tương đương về mặt logic, **kể cả khi cùng cho UNKNOWN ở NULL**; khác biệt nằm ở cách nghiệp vụ muốn đối xử với UNKNOWN.

### 11.3. `NOT IN` và giá trị NULL

Một nguồn lỗi thường gặp:

```sql
SELECT book_id
FROM books
WHERE book_id NOT IN (
    SELECT book_id FROM reserved_books
);
```

Nếu kết quả truy vấn con chứa `NULL`, phép thử `NOT IN` có thể tạo `UNKNOWN` cho những giá trị không khớp một cách tường minh, khiến kết quả bị loại ngoài dự kiến. Với nhu cầu kiểm tra “không tồn tại bản ghi liên quan”, nhiều trường hợp nên cân nhắc `NOT EXISTS` với điều kiện tương quan rõ ràng:

```sql
SELECT b.book_id
FROM books AS b
WHERE NOT EXISTS (
    SELECT 1
    FROM reserved_books AS r
    WHERE r.book_id = b.book_id
);
```

Đây là ví dụ về việc dịch **phủ định của tồn tại** sang truy vấn: “không tồn tại bản ghi đặt trước có cùng mã sách”. Các quy tắc khóa, giá trị thiếu và ý nghĩa nghiệp vụ vẫn cần được đặc tả riêng.

## 12. Ứng dụng trong kiểm thử và đặc tả

### 12.1. Sinh điều kiện lỗi từ điều kiện thành công

Giả sử một đơn hàng hợp lệ khi:

\[
Valid = HasStock \land Paid \land HasAddress.
\]

Điều kiện **không hợp lệ**:

\[
\neg Valid = \neg HasStock \lor\neg Paid\lor\neg HasAddress.
\]

Từ đó có thể tổ chức kiểm thử tối thiểu cho từng nguyên nhân:

| Trường hợp | Có hàng | Đã thanh toán | Có địa chỉ | Hợp lệ? |
| --- | :---: | :---: | :---: | :---: |
| Tất cả thỏa | T | T | T | Có |
| Hết hàng | F | T | T | Không |
| Chưa thanh toán | T | F | T | Không |
| Thiếu địa chỉ | T | T | F | Không |
| Hai điều kiện cùng không thỏa | F | F | T | Không |

Bốn hàng đầu giúp kiểm tra trường hợp thuận lợi và từng nguyên nhân thất bại; hàng cuối minh họa nhiều lỗi cùng lúc. Nếu hệ thống phải phản hồi **một mã lỗi ưu tiên**, tiêu chí chấp nhận còn cần quy định **thứ tự chọn lỗi**. Logic chỉ quyết định hợp lệ hay không; nó không tự quy định thông báo nào phải hiện trước.

### 12.2. Tạo phản ví dụ cho một yêu cầu dạng “mọi”

Yêu cầu:

> “Mọi yêu cầu mượn thành công đều ghi đúng một phiếu và giảm đúng một bản sách khả dụng.”

Phủ định:

> “Tồn tại ít nhất một yêu cầu mượn thành công mà **không ghi đúng một phiếu hoặc không giảm đúng một bản**.”

Ta có thể tìm phản ví dụ qua các tình huống:

- Hệ thống trả thành công nhưng chưa lưu phiếu.
- Hệ thống lưu hai phiếu cho cùng một thao tác.
- Hệ thống giảm hai bản vì xử lý yêu cầu lặp.
- Hệ thống tạo phiếu nhưng không giảm số bản.

Trong kiểm thử, **tìm được một phản ví dụ hợp lệ** đủ để bác bỏ mệnh đề “mọi yêu cầu đều đúng”. Ngược lại, kiểm tra một số yêu cầu và thấy đúng chưa chứng minh được tất cả các yêu cầu có thể xảy ra đều đúng.

### 12.3. Bất biến hệ thống

Bất biến thường có dạng:

\[
\forall s\in ReachableStates:\ P(s).
\]

Phủ định:

\[
\exists s\in ReachableStates:\ \neg P(s).
\]

Ví dụ, để bác bỏ bất biến “số bản khả dụng luôn không âm”, chỉ cần tìm một **trạng thái đạt tới được** có số bản âm. Tính **đạt tới được** rất quan trọng: việc tự tạo một tổ hợp dữ liệu vô nghĩa không đủ chứng minh hệ thống có thể tạo ra tổ hợp ấy qua những thao tác hợp lệ.

Kiểm thử theo mô hình có thể tìm các dãy sự kiện dẫn tới phản ví dụ; chứng minh hình thức có thể cố gắng bảo đảm không có trạng thái đạt tới nào vi phạm điều kiện, trong phạm vi các giả định đã được mô hình hóa.

## 13. Liên hệ với mạch số, hệ điều hành và mạng máy tính

### 13.1. Mạch logic

Các cổng `AND`, `OR`, `NOT` dùng trong thiết kế mạch số hiện thực những phép toán Boolean. Hai cổng phổ biến:

- **NAND:** đầu ra \(\neg(P\land Q)\).
- **NOR:** đầu ra \(\neg(P\lor Q)\).

De Morgan cho phép biểu diễn:

\[
NAND(P,Q)=\neg P\lor\neg Q,
\]

\[
NOR(P,Q)=\neg P\land\neg Q.
\]

Ví dụ, một mạch NAND có thể được diễn giải như một cổng OR nhận **hai đầu vào đã đảo**, xét theo chức năng Boolean. Việc chọn cách ghép cổng thực tế còn phụ thuộc loại linh kiện, thời gian lan truyền, điện năng và các giới hạn thiết kế.

### 13.2. Hệ điều hành

Một tác vụ được phép chạy nếu:

\[
Ready\land HasResources.
\]

Điều kiện **chưa thể chạy** là:

\[
\neg Ready\lor\neg HasResources.
\]

Điều này giúp diễn đạt chính xác các nhánh xử lý chờ. Tuy nhiên, bộ lập lịch thực còn xét quyền ưu tiên, trạng thái tiến trình, chính sách CPU và nhiều điều kiện khác. Biểu thức chỉ là **một mô hình tối giản**, không mô tả toàn bộ thuật toán lập lịch của hệ điều hành.

### 13.3. Mạng và dịch vụ

Một yêu cầu có thể được chấp nhận khi:

\[
Authenticated\land(Owner\lor Admin).
\]

Từ chối khi:

\[
\neg Authenticated\lor(\neg Owner\land\neg Admin).
\]

Biểu thức giúp xây **kiểm thử phân quyền**, nhưng không tự ngăn lỗi mạng, thiếu xác thực hoặc kiểm tra quyền dựa trên dữ liệu cũ. Dịch vụ phải thực thi điều kiện ở thành phần có thẩm quyền và xử lý trạng thái không xác định một cách an toàn.

Trong hệ thống phân tán, “dịch vụ không báo khỏe **hoặc** không phản hồi kịp” có thể là cơ sở kích hoạt cảnh báo. Nhưng “không nhận phản hồi” không nhất thiết chứng minh dịch vụ đã ngừng hoạt động: có thể là mạng gián đoạn. Logic của điều kiện phải gắn với **định nghĩa tín hiệu quan sát**.

## 14. Những sai lầm thường gặp

| Sai lầm | Vì sao sai | Cách sửa |
| --- | --- | --- |
| \(\neg(P\land Q)\equiv\neg P\land\neg Q\) | Phủ định AND chỉ cần **một** vế sai. | Dùng \(\neg P\lor\neg Q\). |
| \(\neg(P\lor Q)\equiv\neg P\lor\neg Q\) | Phủ định OR yêu cầu **cả hai** vế sai. | Dùng \(\neg P\land\neg Q\). |
| “Không phải tất cả đều đúng” → “Tất cả đều sai”. | Đổi sai lượng từ phổ quát. | “Tồn tại ít nhất một phần tử sai”. |
| Phủ định “Nếu P thì Q” bằng “Nếu P thì không Q”. | Biểu thức mới có thể đúng khi \(P\) sai; không phải phủ định. | Dùng \(P\land\neg Q\). |
| `not a and b` thay cho `not (a and b)`. | Ngoặc quyết định phạm vi của NOT. | `(not a) or (not b)`. |
| Đổi `not (x >= 0)` thành `x < 0` mà không xét giá trị đặc biệt. | Với NaN hoặc kiểu dữ liệu khác, luật so sánh thông thường có thể không áp dụng. | Xác định miền dữ liệu và cách xử lý giá trị đặc biệt. |
| Xem `NULL` như `FALSE` trong SQL. | `NULL` tạo giá trị UNKNOWN với nhiều phép so sánh. | Viết rõ quy tắc dữ liệu thiếu, dùng `IS NULL` khi phù hợp. |
| Đổi điều kiện mà bỏ qua tác dụng phụ hoặc thứ tự kiểm tra. | Biểu thức logic tương đương nhưng số lần thực hiện tác vụ có thể khác. | Giữ điều kiện thuần, kiểm tra ngắn mạch và hiệu ứng. |

## 15. Bài tập tự luyện và gợi ý đáp án

### Bài 1 — Phủ định các điều kiện đơn giản

Với \(P=\) “đã xác thực”, \(Q=\) “đã xác nhận email”, hãy phủ định:

1. \(P\land Q\).
2. \(P\lor Q\).
3. \(\neg P\land Q\).

**Đáp án:**

\[
\begin{aligned}
\neg(P\land Q)&\equiv\neg P\lor\neg Q,\\
\neg(P\lor Q)&\equiv\neg P\land\neg Q,\\
\neg(\neg P\land Q)&\equiv P\lor\neg Q.
\end{aligned}
\]

Ở câu 3, bước cuối dùng cả De Morgan lẫn phủ định kép.

### Bài 2 — Phủ định điều kiện lồng nhau

Cho hệ thống chỉ phát hành phiếu khi:

```text
nguoi_dung_hop_le AND
(con_sach OR duoc_dat_truoc) AND
khong_bi_khoa
```

Hãy viết điều kiện **không đủ điều kiện phát hành phiếu**, giữ ngoặc rõ ràng.

**Gợi ý đáp án:** Gọi \(A=\) người dùng hợp lệ, \(B=\) còn sách, \(C=\) được đặt trước, \(D=\) không bị khóa:

\[
\begin{aligned}
\neg(A\land(B\lor C)\land D)
&\equiv\neg A\lor\neg(B\lor C)\lor\neg D\\
&\equiv\neg A\lor(\neg B\land\neg C)\lor\neg D.
\end{aligned}
\]

Người dùng không đủ điều kiện nếu **không hợp lệ**, hoặc **không còn sách và không được đặt trước**, hoặc **bị khóa**.

### Bài 3 — Phủ định khoảng

Viết phủ định của:

\[
(x\ge 18)\land(x<65).
\]

**Đáp án:** \(x<18\lor x\ge65\), với \(x\) thuộc miền số có thứ tự thông thường. Đặc biệt chú ý ranh giới 18 và 65: 18 thuộc khoảng hợp lệ, còn 65 nằm ngoài.

### Bài 4 — Phủ định mệnh đề có lượng từ

Phủ định câu:

> “Mọi bài kiểm thử đều có ít nhất một lần chạy thành công.”

**Đáp án:** “**Tồn tại ít nhất một bài kiểm thử không có lần chạy nào thành công**”.

Viết hình thức:

\[
\begin{aligned}
&\neg\left(\forall t\in Tests:\ \exists r\in Runs(t): Success(r)\right)\\
&\equiv\exists t\in Tests:\ \forall r\in Runs(t):\neg Success(r).
\end{aligned}
\]

Kết quả vẫn đúng nếu một bài kiểm thử chưa từng được chạy: miền `Runs(t)` rỗng làm lượng từ phổ quát ở vế sau đúng. Về mặt nghiệp vụ, cần phân biệt **“chưa chạy”** với **“đã chạy và thất bại”** nếu báo cáo yêu cầu.

### Bài 5 — Tìm lỗi trong mã

Một lập trình viên viết:

```python
if (not da_dang_nhap) and (not tai_khoan_hieu_luc):
    tu_choi_muon()
```

Yêu cầu của hệ thống là “chỉ được mượn khi **đã đăng nhập và tài khoản còn hiệu lực**”. Đoạn mã có đúng không?

**Đáp án:** Không. Đoạn mã chỉ từ chối khi **cả hai** điều kiện đều sai. Nó bỏ lọt người đã đăng nhập nhưng tài khoản hết hiệu lực, và người chưa đăng nhập nhưng tài khoản được đánh dấu còn hiệu lực. Điều kiện đúng:

```python
if (not da_dang_nhap) or (not tai_khoan_hieu_luc):
    tu_choi_muon()
```

Nếu hệ thống có các trạng thái chưa biết hoặc lỗi kiểm tra quyền, cần thêm chính sách xử lý an toàn cho những trạng thái ấy; điều kiện Boolean chỉ giải quyết trường hợp hai giá trị đã xác định.

### Bài 6 — Kiểm chứng bằng bảng chân trị

Hãy lập bảng chân trị cho:

\[
\neg(P\land(Q\lor R))
\]

và

\[
\neg P\lor(\neg Q\land\neg R).
\]

Có \(2^3=8\) tổ hợp cần kiểm tra. Nếu tất cả cặp giá trị trùng nhau, hai biểu thức tương đương. Bạn có thể dùng Python để liệt kê các tổ hợp như ở mục 10.2, sau đó tự giải thích mỗi hàng bằng ngôn ngữ tự nhiên.

### Bài 7 — SQL với dữ liệu không xác định

Giả sử cột `active` có thể nhận `TRUE`, `FALSE`, `NULL`. Hãy giải thích sự khác nhau của:

```sql
WHERE NOT (active = TRUE)
```

và

```sql
WHERE active = FALSE OR active IS NULL
```

**Đáp án:** Truy vấn thứ nhất chỉ giữ các bản ghi mà biểu thức `NOT (active = TRUE)` là `TRUE`. Với `NULL`, kết quả biểu thức là `UNKNOWN` nên bản ghi bị loại. Truy vấn thứ hai giữ cả `FALSE` và `NULL` theo cách nghiệp vụ đã viết rõ. Đây là khác biệt về **chính sách xử lý giá trị thiếu**, không phải do De Morgan thất bại.

## 16. Bảng kiểm khi phủ định điều kiện

Trước khi thay đổi một điều kiện logic trong mã, truy vấn hoặc đặc tả, hãy tự hỏi:

1. Mệnh đề gốc và **phạm vi dấu NOT** đã được xác định bằng ngoặc chưa?
2. Khi đẩy NOT qua ngoặc, đã **đổi AND ↔ OR** và phủ định từng vế chưa?
3. Đã rút gọn đúng các phủ định kép chưa?
4. Nếu có “mọi” và “tồn tại”, đã **đổi lượng từ** cùng với phủ định mệnh đề bên trong chưa?
5. Nếu có “nếu… thì…”, đã tìm đúng phản ví dụ \(P\land\neg Q\) chưa?
6. Với so sánh, đã thử **các giá trị biên** và xác định **miền dữ liệu** chưa?
7. Có `NULL`, `NaN`, giá trị không phải Boolean hoặc tác dụng phụ trong phép đánh giá không?
8. Có thể lập bảng chân trị hoặc viết kiểm thử để đối chiếu biểu thức cũ và mới không?
9. Hai biểu thức có cùng **ý nghĩa nghiệp vụ** và chính sách xử lý lỗi hay chỉ tương đương trong mô hình Boolean lý tưởng?

## 17. Tổng kết

**Phủ định đúng** là một kỹ năng cốt lõi của tư duy logic. Hai quy tắc De Morgan cần nhớ:

\[
\boxed{\neg(P\land Q)\equiv\neg P\lor\neg Q}
\qquad
\boxed{\neg(P\lor Q)\equiv\neg P\land\neg Q}
\]

Từ chúng, ta suy ra các cách phủ định điều kiện lồng nhau, các phát biểu “mọi/tồn tại”, điều kiện của tập hợp, các quy tắc kiểm tra quyền và những bất biến hệ thống. Phủ định của “nếu \(P\) thì \(Q\)” là **\(P\) đúng và \(Q\) sai**, còn phủ định của “mọi trường hợp đều đúng” được chứng minh bằng **một phản ví dụ hợp lệ**.

Khi đưa logic vào chương trình thực, hãy bảo đảm mô hình phù hợp với dữ liệu: Boolean có thể khác truthiness của ngôn ngữ, giá trị thiếu có thể là UNKNOWN, và tác dụng phụ có thể khiến phép viết lại thay đổi cách chương trình chạy. **Điều kiện logic đúng, phạm vi dữ liệu rõ ràng và kiểm thử được các trường hợp biên** là nền tảng để phát triển thuật toán, truy vấn và hệ thống đáng tin cậy.
