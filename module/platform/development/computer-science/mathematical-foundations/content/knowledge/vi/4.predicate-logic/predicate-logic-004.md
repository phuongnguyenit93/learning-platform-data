# Lượng từ lồng nhau và ảnh hưởng của thứ tự

Một yêu cầu như “mỗi tác vụ được giao cho một máy có thể xử lý nó” có thể đúng dù không máy nào xử lý được mọi tác vụ. Nếu đổi thành “có một máy xử lý được mọi tác vụ”, yêu cầu đã mạnh hơn rất nhiều. Logic vị từ biểu diễn chính xác sự khác biệt này bằng thứ tự của lượng từ.

Bài học thuộc chương **Logic vị từ**, trong phần nền tảng toán học cho khoa học máy tính. Mục tiêu là đọc và viết công thức có nhiều lượng từ, xác định dữ liệu mà một lựa chọn được phép phụ thuộc vào, đồng thời dùng công thức để kiểm tra đặc tả và lập luận về tính đúng đắn.

## 1. Miền, vị từ và phạm vi lượng từ

Giả sử:

- \(X\) là tập các tác vụ.
- \(Y\) là tập các máy xử lý.
- \(P(x,y)\) nghĩa là “máy \(y\) có thể xử lý tác vụ \(x\)”.

Ký hiệu \(\forall x\in X\) đọc là “với mọi \(x\) thuộc \(X\)”; ký hiệu \(\exists y\in Y\) đọc là “tồn tại ít nhất một \(y\) thuộc \(Y\)”.

Hai công thức sau có cùng vị từ nhưng khác thứ tự lượng từ:

\[
A:\quad \forall x\in X\;\exists y\in Y\;P(x,y),
\]

\[
B:\quad \exists y\in Y\;\forall x\in X\;P(x,y).
\]

Trong \(A\), phạm vi của \(\forall x\) bao gồm toàn bộ công thức \(\exists y\,P(x,y)\). Khi đang xét một \(x\) cụ thể, ta mới cần tìm \(y\) phù hợp với nó.

Trong \(B\), phải tìm một \(y\) sao cho toàn bộ công thức \(\forall x\,P(x,y)\) đúng. Máy đã chọn phải phục vụ mọi tác vụ trong miền.

Viết dấu ngoặc giúp nhìn rõ cấu trúc:

\[
\forall x\in X\;\bigl(\exists y\in Y\;P(x,y)\bigr),
\]

\[
\exists y\in Y\;\bigl(\forall x\in X\;P(x,y)\bigr).
\]

Tên biến không quyết định ý nghĩa; **loại lượng từ, thứ tự, miền và vị từ** mới quyết định ý nghĩa. Việc đổi đồng bộ tên biến \(x,y\) thành \(u,v\) không làm thay đổi mệnh đề.

## 2. Hai cách đọc cốt lõi: chọn riêng và chọn chung

### 2.1. “Với mỗi phần tử, có một lựa chọn phù hợp”

\[
\forall x\in X\;\exists y\in Y\;P(x,y)
\]

được đọc theo trình tự:

1. Lấy một tác vụ \(x\) bất kỳ.
2. Tìm một máy \(y\) có thể xử lý \(x\).
3. Lập luận phải thành công với mọi tác vụ \(x\).

Máy \(y\) **được phép phụ thuộc vào tác vụ \(x\)**. Có thể hai tác vụ dùng cùng một máy, cũng có thể dùng hai máy khác nhau. Công thức không bắt buộc máy phải khác nhau, cũng không khẳng định có đúng một máy cho mỗi tác vụ.

Ví dụ:

- Tác vụ kết xuất đồ họa dùng máy GPU.
- Tác vụ lưu trữ dùng máy có dung lượng đĩa lớn.
- Tác vụ tính toán số học dùng máy CPU.

Nếu từng tác vụ đều có máy phù hợp thì công thức đúng, dù không có máy nào làm được cả ba việc.

### 2.2. “Có một lựa chọn dùng được cho mọi phần tử”

\[
\exists y\in Y\;\forall x\in X\;P(x,y)
\]

được đọc theo trình tự:

1. Chọn một máy \(y\).
2. Giữ nguyên máy đó.
3. Chứng minh máy ấy xử lý được mọi tác vụ \(x\).

Ở đây cần một **nhân chứng chung**: một giá trị làm cho mệnh đề tồn tại đúng và vẫn dùng được khi \(x\) thay đổi. Công thức không nói rằng máy đó là duy nhất; có thể có nhiều máy đáp ứng điều kiện, nhưng chỉ cần ít nhất một máy.

> Khi đọc lượng từ tồn tại, hãy hỏi: giá trị này được chọn sau khi đã biết những biến nào, và phải giữ nguyên khi những biến nào thay đổi?

Trình tự này mô tả sự phụ thuộc logic. Nó không nhất thiết là lịch chạy thật của một chương trình hoặc thứ tự diễn ra ngoài đời.

## 3. Ví dụ hữu hạn: nhìn thứ tự lượng từ qua bảng

Xét ba sinh viên \(S=\{\text{An},\text{Bình},\text{Chi}\}\) và ba ca thực hành \(T=\{\text{Sáng},\text{Chiều},\text{Tối}\}\). Vị từ \(R(s,t)\) nghĩa là “sinh viên \(s\) tham gia được ca \(t\)”.

| Sinh viên | Sáng | Chiều | Tối |
|---|---|---|---|
| An | Đúng | Sai | Sai |
| Bình | Sai | Đúng | Sai |
| Chi | Sai | Sai | Đúng |

Từ bảng này:

| Công thức | Cách đọc | Kết quả |
|---|---|---|
| \(\forall s\in S\;\exists t\in T\;R(s,t)\) | Mỗi sinh viên có ít nhất một ca phù hợp | Đúng |
| \(\exists t\in T\;\forall s\in S\;R(s,t)\) | Có một ca phù hợp với mọi sinh viên | Sai |
| \(\forall t\in T\;\exists s\in S\;R(s,t)\) | Mỗi ca có ít nhất một sinh viên tham gia được | Đúng |
| \(\exists s\in S\;\forall t\in T\;R(s,t)\) | Có một sinh viên tham gia được mọi ca | Sai |

Hai công thức đầu là cặp cần đặc biệt phân biệt. Chúng cùng nói về việc chọn ca cho sinh viên, nhưng một công thức cho phép chọn riêng theo từng người, còn công thức kia yêu cầu một ca chung.

Hai công thức cuối đặt câu hỏi từ phía các ca. Việc thay biến được lượng hóa ngoài cùng cũng có thể thay đổi đối tượng mà ta phải bao quát.

Có thể kiểm tra bốn kiểu công thức bằng thao tác trên bảng:

- \(\forall s\exists t\,R(s,t)\): mỗi hàng có ít nhất một ô Đúng.
- \(\exists t\forall s\,R(s,t)\): có ít nhất một cột toàn Đúng.
- \(\forall t\exists s\,R(s,t)\): mỗi cột có ít nhất một ô Đúng.
- \(\exists s\forall t\,R(s,t)\): có ít nhất một hàng toàn Đúng.

Một hàng có ô Đúng không có nghĩa là tồn tại một cột toàn Đúng. Đây là cách trực quan để thấy vì sao không được tùy ý đổi \(\forall\) và \(\exists\).

## 4. Khi nào có thể đổi thứ tự?

### 4.1. Hai lượng từ cùng loại có thể đổi chỗ

Với cùng miền và cùng vị từ:

\[
\forall x\in X\;\forall y\in Y\;P(x,y)
\iff
\forall y\in Y\;\forall x\in X\;P(x,y).
\]

Cả hai công thức đều yêu cầu \(P(x,y)\) đúng với mọi cặp \((x,y)\in X\times Y\). Kiểm tra theo từng hàng hay từng cột không làm thay đổi yêu cầu “mọi ô đều Đúng”.

Tương tự:

\[
\exists x\in X\;\exists y\in Y\;P(x,y)
\iff
\exists y\in Y\;\exists x\in X\;P(x,y).
\]

Cả hai công thức đều yêu cầu có ít nhất một cặp \((x,y)\) làm vị từ đúng: chỉ cần có một ô Đúng ở đâu đó trong bảng.

Các quy tắc này áp dụng khi chỉ hoán đổi các lượng từ tương ứng và giữ nguyên nội dung vị từ, ràng buộc miền và liên kết biến. Đổi \(P(x,y)\) thành \(P(y,x)\) là một thao tác khác. Ví dụ, \(x<y\) và \(y<x\) có thể có giá trị chân lý khác nhau với cùng một cặp số.

### 4.2. Hai lượng từ khác loại không thể đổi chỗ nói chung

Ta có chiều suy ra:

\[
\exists y\in Y\;\forall x\in X\;P(x,y)
\;\Longrightarrow\;
\forall x\in X\;\exists y\in Y\;P(x,y).
\]

**Lý do:** nếu đã có một máy xử lý được mọi tác vụ, thì với mỗi tác vụ ta dùng chính máy ấy làm nhân chứng tồn tại.

Chiều ngược lại không đúng nói chung. Bảng sinh viên ở trên là một phản ví dụ: mỗi người có ca phù hợp nhưng không có ca chung.

| Yêu cầu | Mức độ đòi hỏi |
|---|---|
| \(\forall x\exists y\,P(x,y)\) | Đáp ứng riêng cho từng \(x\) |
| \(\exists y\forall x\,P(x,y)\) | Có một \(y\) đáp ứng đồng thời mọi \(x\) |

Hai công thức vẫn có thể cùng đúng trong một tình huống cụ thể. Chẳng hạn, nếu thêm một ca mà mọi sinh viên đều tham gia được thì cả hai công thức đều đúng. “Không tương đương nói chung” nghĩa là không thể thay thế hai công thức cho nhau trong mọi mô hình; nó không có nghĩa là chúng luôn có giá trị chân lý trái ngược.

## 5. Ví dụ số học: miền có thể làm thay đổi kết luận

Lấy miền là các số tự nhiên \(\mathbb N=\{0,1,2,\ldots\}\), xét \(P(n,m)\equiv m>n\).

### 5.1. Với mọi số, có một số lớn hơn

\[
\forall n\in\mathbb N\;\exists m\in\mathbb N\;(m>n)
\]

là mệnh đề đúng. Với \(n\) bất kỳ, chọn \(m=n+1\). Giá trị nhân chứng phụ thuộc vào \(n\), và cách chọn này đáp ứng mọi \(n\).

### 5.2. Có một số lớn hơn mọi số

\[
\exists m\in\mathbb N\;\forall n\in\mathbb N\;(m>n)
\]

là mệnh đề sai. Với bất kỳ ứng viên \(m\) nào, lấy \(n=m\) thì điều kiện trở thành \(m>m\), vốn sai.

Đây là một phản ví dụ gọn cho việc đổi \(\forall n\exists m\) thành \(\exists m\forall n\).

### 5.3. Phải kiểm tra cả miền lẫn vị từ

Nếu thay miền của cả \(n\) và \(m\) bằng \(D=\{0,1,2\}\), công thức

\[
\forall n\in D\;\exists m\in D\;(m>n)
\]

lại sai: khi \(n=2\), không có \(m\in D\) lớn hơn \(2\).

Nếu thay điều kiện bằng \(m\ge n\) trên chính miền hữu hạn này, cả

\[
\forall n\in D\;\exists m\in D\;(m\ge n)
\]

và

\[
\exists m\in D\;\forall n\in D\;(m\ge n)
\]

đều đúng. Công thức đầu có thể chọn \(m=n\); công thức sau có thể chọn nhân chứng chung \(m=2\).

Do đó, không được suy giá trị chân lý chỉ từ mẫu lượng từ. Mẫu lượng từ quy định loại yêu cầu; miền và vị từ quyết định yêu cầu ấy có được đáp ứng hay không.

## 6. Ba lượng từ trở lên: theo dõi sự phụ thuộc

Xét công thức:

\[
\forall x\in X\;\exists y\in Y\;\forall z\in Z\;Q(x,y,z).
\]

Cách đọc:

1. Với mỗi \(x\), ta được chọn một \(y\) phù hợp.
2. Sau khi chọn \(y\), phải giữ nguyên \(y\) khi kiểm tra mọi \(z\).
3. Khi chuyển sang một \(x\) khác, có thể chọn một \(y\) khác.

Vì vậy, \(y\) có thể phụ thuộc vào \(x\), nhưng không được chọn lại theo \(z\).

So sánh:

\[
\forall x\in X\;\forall z\in Z\;\exists y\in Y\;Q(x,y,z).
\]

Lúc này \(y\) được chọn sau khi đã biết cả \(x\) lẫn \(z\). Mỗi cặp \((x,z)\) có thể dùng một giá trị \(y\) riêng.

| Tiền tố lượng từ | Những giá trị mà nhân chứng \(y\) có thể phụ thuộc vào |
|---|---|
| \(\exists y\forall x\forall z\) | Không có \(x,z\): cần một lựa chọn chung |
| \(\forall x\exists y\forall z\) | \(x\) |
| \(\forall x\forall z\exists y\) | \(x\) và \(z\) |

Bảng này xét một vị từ không có biến tự do hoặc tham số bên ngoài. Nếu bài toán có tham số đã cố định trong ngữ cảnh, lựa chọn vẫn có thể phụ thuộc vào tham số đó.

### Ví dụ: chọn bộ chuyển đổi cho định dạng và cấu hình

Gọi:

- \(X\): tập định dạng đầu vào.
- \(Y\): tập bộ chuyển đổi hiện có.
- \(Z\): tập cấu hình đầu ra cần hỗ trợ.
- \(Q(x,y,z)\): bộ chuyển đổi \(y\) chuyển được định dạng \(x\) sang cấu hình \(z\).

Công thức

\[
\forall x\;\exists y\;\forall z\;Q(x,y,z)
\]

yêu cầu mỗi định dạng đầu vào có một bộ chuyển đổi phục vụ được mọi cấu hình đầu ra.

Công thức

\[
\forall x\;\forall z\;\exists y\;Q(x,y,z)
\]

chỉ yêu cầu mỗi cặp định dạng và cấu hình có bộ chuyển đổi phù hợp. Một định dạng có thể dùng nhiều bộ chuyển đổi cho các cấu hình khác nhau.

Công thức thứ nhất suy ra công thức thứ hai. Chiều ngược lại không đúng nói chung: có thể một bộ chuyển đổi chỉ tạo PDF, một bộ khác chỉ tạo HTML, và không bộ nào hỗ trợ cả hai.

## 7. Phủ định một chuỗi lượng từ

Hai quy tắc nền tảng là:

\[
\neg(\forall x\;A(x))\iff\exists x\;\neg A(x),
\]

\[
\neg(\exists x\;A(x))\iff\forall x\;\neg A(x).
\]

Khi đẩy phủ định vào trong qua một lượng từ, đổi \(\forall\) thành \(\exists\), hoặc đổi \(\exists\) thành \(\forall\). **Không đảo thứ tự của các biến.**

Ví dụ:

\[
\begin{aligned}
\neg\bigl(\forall x\;\exists y\;P(x,y)\bigr)
&\iff \exists x\;\neg\bigl(\exists y\;P(x,y)\bigr)\\
&\iff \exists x\;\forall y\;\neg P(x,y).
\end{aligned}
\]

“Mỗi tác vụ có máy phù hợp” bị phủ định thành “có một tác vụ mà mọi máy đều không phù hợp”. Chỉ cần tìm đúng một tác vụ như vậy là đủ bác bỏ yêu cầu ban đầu.

Tương tự:

\[
\neg\bigl(\exists y\;\forall x\;P(x,y)\bigr)
\iff
\forall y\;\exists x\;\neg P(x,y).
\]

“Có một máy phục vụ mọi tác vụ” bị phủ định thành “với mỗi máy, có một tác vụ máy đó không phục vụ được”. Tác vụ gây thất bại có thể khác nhau tùy máy.

Với ba lượng từ:

\[
\neg\bigl(\forall x\;\exists y\;\forall z\;Q(x,y,z)\bigr)
\iff
\exists x\;\forall y\;\exists z\;\neg Q(x,y,z).
\]

Cách đọc: có một \(x\) mà dù chọn \(y\) nào cũng tìm được một \(z\) làm điều kiện thất bại. Giá trị \(z\) được phép phụ thuộc vào cả \(x\) và \(y\).

## 8. Từ công thức sang cách chứng minh hoặc bác bỏ

Thứ tự lượng từ cho biết cấu trúc của lập luận cần thực hiện.

| Dạng công thức | Để chứng minh | Để bác bỏ |
|---|---|---|
| \(\forall x\exists y\,P(x,y)\) | Lấy \(x\) bất kỳ và đưa ra \(y\) phù hợp | Tìm một \(x\) khiến mọi \(y\) đều thất bại |
| \(\exists y\forall x\,P(x,y)\) | Đưa ra một \(y\), rồi chứng minh cho mọi \(x\) | Với mỗi \(y\) ứng viên, tìm một \(x\) làm thất bại |
| \(\forall x\forall y\,P(x,y)\) | Xét một cặp \((x,y)\) bất kỳ | Tìm một cặp làm \(P\) sai |
| \(\exists x\exists y\,P(x,y)\) | Đưa ra một cặp làm \(P\) đúng | Chứng minh mọi cặp đều làm \(P\) sai |

### Một lỗi chứng minh điển hình

Muốn chứng minh

\[
\exists m\in\mathbb N\;\forall n\in\mathbb N\;(m>n),
\]

nhưng lại viết: “Với \(n\) bất kỳ, chọn \(m=n+1\), vậy điều phải chứng minh đúng.”

Lập luận này cho phép \(m\) thay đổi theo \(n\), nên chỉ chứng minh được

\[
\forall n\in\mathbb N\;\exists m\in\mathbb N\;(m>n).
\]

Để kiểm tra một chứng minh tồn tại, hãy xem nhân chứng được định nghĩa từ những biến nào. Nếu một nhân chứng được yêu cầu đứng ngoài \(\forall n\) nhưng lại dùng \(n\) để chọn giá trị, cấu trúc chứng minh chưa đáp ứng công thức mục tiêu.

## 9. Kiểm tra bằng chương trình trên miền hữu hạn

Với danh sách hữu hạn `tasks`, `machines` và hàm Boolean `can_run(task, machine)`, hai công thức có thể viết bằng Python như sau:

```python
# Với mỗi tác vụ, có ít nhất một máy xử lý được.
each_task_has_a_machine = all(
    any(can_run(task, machine) for machine in machines)
    for task in tasks
)

# Có ít nhất một máy xử lý được mọi tác vụ.
one_machine_handles_all = any(
    all(can_run(task, machine) for task in tasks)
    for machine in machines
)
```

Trong biểu thức đầu, mỗi lượt của vòng ngoài cho phép `any(...)` tìm máy mới. Trong biểu thức sau, vòng ngoài cố định một máy, rồi `all(...)` kiểm tra máy đó với mọi tác vụ.

Nếu `tasks` và `machines` đều là các danh sách hữu hạn không rỗng, đoạn mã sau minh họa chính xác sự khác nhau:

```python
tasks = ["render", "archive"]
machines = ["gpu", "storage"]

capabilities = {
    "gpu": {"render"},
    "storage": {"archive"},
}

def can_run(task, machine):
    return task in capabilities[machine]

print(all(any(can_run(t, m) for m in machines) for t in tasks))
# True

print(any(all(can_run(t, m) for t in tasks) for m in machines))
# False
```

Đây là cách kiểm tra trực tiếp trên miền hữu hạn. Thử một tập hữu hạn các số không đủ chứng minh một mệnh đề có lượng từ trên toàn bộ \(\mathbb N\). Với miền vô hạn, cần lập luận tổng quát hoặc một chứng minh phù hợp.

Ngoài ra, logic ở đây giả sử vị từ có giá trị chân lý xác định. Hàm dùng để mô phỏng nên trả về Boolean nhất quán cho cùng đầu vào; hiệu ứng phụ, lỗi thực thi hoặc dữ liệu biến đổi có thể khiến đoạn mã không còn thể hiện đúng vị từ dự kiến.

### Miền rỗng và kết quả kiểm tra

Quy ước chuẩn là:

- \(\forall x\in\varnothing\;A(x)\) đúng vì không có phần tử nào vi phạm.
- \(\exists x\in\varnothing\;A(x)\) sai vì không có nhân chứng.

Python cũng có `all([]) == True` và `any([]) == False`.

Ví dụ, nếu không có tác vụ và cũng không có máy, công thức \(\forall x\in X\exists y\in Y\,P(x,y)\) đúng, còn \(\exists y\in Y\forall x\in X\,P(x,y)\) sai. Đặc tả phần mềm cần nêu rõ miền có được rỗng hay không, thay vì ngầm hiểu rằng luôn có dữ liệu.

## 10. Viết yêu cầu tự nhiên thành công thức

Một quy trình thực hành:

1. Xác định rõ từng miền, chẳng hạn tác vụ và máy.
2. Định nghĩa vị từ, gồm cả ý nghĩa và thứ tự tham số.
3. Xác định yêu cầu bao quát mọi đối tượng nào.
4. Xác định lựa chọn nào có thể thay đổi theo từng đối tượng, lựa chọn nào phải dùng chung.
5. Viết lượng từ theo sự phụ thuộc đó.
6. Đọc ngược công thức thành tiếng Việt và thử một bảng nhỏ để phát hiện nhầm lẫn.

Ví dụ, gọi \(D\) là tập tài liệu, \(R\) là tập người duyệt, và \(Review(r,d)\) nghĩa là “người \(r\) có thể duyệt tài liệu \(d\)”.

| Yêu cầu | Công thức |
|---|---|
| Mỗi tài liệu có ít nhất một người có thể duyệt | \(\forall d\in D\exists r\in R\,Review(r,d)\) |
| Có một người có thể duyệt mọi tài liệu | \(\exists r\in R\forall d\in D\,Review(r,d)\) |
| Mọi người đều có thể duyệt mọi tài liệu | \(\forall r\in R\forall d\in D\,Review(r,d)\) |
| Có ít nhất một người có thể duyệt ít nhất một tài liệu | \(\exists r\in R\exists d\in D\,Review(r,d)\) |

Cụm “mỗi tài liệu có một người duyệt” chưa tự khẳng định duyệt **duy nhất**, cũng chưa buộc các tài liệu có những người duyệt khác nhau. Muốn có tính duy nhất, không trùng người hoặc giới hạn tải công việc, phải bổ sung điều kiện vào mô hình.

## 11. Những nhầm lẫn thường gặp

### Đọc “một” thành “một và chỉ một”

\(\exists y\) chỉ khẳng định ít nhất một giá trị. Công thức \(\forall x\exists y\,P(x,y)\) vẫn đúng nếu mỗi \(x\) có nhiều giá trị \(y\) phù hợp.

### Cho rằng nhân chứng bắt buộc phải thay đổi

Trong \(\forall x\exists y\,P(x,y)\), \(y\) được phép phụ thuộc vào \(x\), nhưng không bắt buộc thay đổi. Nếu có một nhân chứng chung, ta có thể dùng nó cho mọi \(x\).

### Đổi vị trí lượng từ rồi giữ nguyên bản dịch

“Có một ca cho mọi người” và “mọi người có một ca” không biểu diễn cùng yêu cầu. Khi di chuyển một lượng từ qua lượng từ khác loại, phải đọc lại sự phụ thuộc.

### Phủ định bằng cách chỉ thêm dấu phủ định trước vị từ

Phủ định của \(\forall x\exists y\,P(x,y)\) là \(\exists x\forall y\,\neg P(x,y)\), không phải \(\forall x\exists y\,\neg P(x,y)\). Công thức sau nói mỗi \(x\) có một \(y\) thất bại, điều có thể xảy ra ngay cả khi mỗi \(x\) cũng có một \(y\) thành công.

### Lẫn thứ tự lượng từ với thứ tự tham số

\(\forall x\exists y\,P(x,y)\) khác với \(\forall x\exists y\,P(y,x)\) nếu quan hệ không đối xứng. Khi đổi tên biến hoặc sắp lại công thức, phải giữ đúng đối tượng ở từng vị trí của vị từ.

## 12. Bài tập tự kiểm tra

### Bài 1: Dịch một yêu cầu cấp quyền

Gọi \(U\) là tập người dùng, \(F\) là tập tệp và \(Read(u,f)\) nghĩa là người dùng \(u\) đọc được tệp \(f\).

Viết công thức cho:

1. Mỗi người dùng đọc được ít nhất một tệp.
2. Có một tệp mà mọi người dùng đều đọc được.
3. Có một người dùng đọc được mọi tệp.

**Lời giải:**

\[
\begin{aligned}
1.&\quad \forall u\in U\;\exists f\in F\;Read(u,f),\\
2.&\quad \exists f\in F\;\forall u\in U\;Read(u,f),\\
3.&\quad \exists u\in U\;\forall f\in F\;Read(u,f).
\end{aligned}
\]

Công thức 2 yêu cầu một tệp chung; công thức 3 yêu cầu một người dùng có khả năng đọc toàn bộ tập tệp.

### Bài 2: Tìm phản ví dụ hữu hạn

Cho \(X=Y=\{0,1\}\) và \(P(x,y)\equiv x=y\). Xác định giá trị chân lý của:

\[
\forall x\in X\;\exists y\in Y\;P(x,y)
\quad\text{và}\quad
\exists y\in Y\;\forall x\in X\;P(x,y).
\]

**Lời giải:** công thức đầu đúng vì có thể chọn \(y=x\). Công thức sau sai: chọn \(y=0\) thì thất bại ở \(x=1\); chọn \(y=1\) thì thất bại ở \(x=0\).

### Bài 3: Phủ định đúng phạm vi

Phủ định công thức:

\[
\forall d\in D\;\exists r\in R\;Review(r,d).
\]

**Lời giải:**

\[
\exists d\in D\;\forall r\in R\;\neg Review(r,d).
\]

Có một tài liệu mà không người nào trong tập người duyệt có thể duyệt.

### Bài 4: Phát hiện nhân chứng phụ thuộc sai

Một lời giải muốn chứng minh \(\exists c\in\mathbb N\forall n\in\mathbb N\;(c\ge n)\), nhưng với mỗi \(n\) lại chọn \(c=n\). Lời giải đã chứng minh công thức nào?

**Lời giải:** nó chứng minh \(\forall n\in\mathbb N\exists c\in\mathbb N\;(c\ge n)\). Để chứng minh mục tiêu ban đầu cần một giá trị \(c\) cố định cho mọi \(n\); giá trị như vậy không tồn tại trong \(\mathbb N\), vì có thể chọn \(n=c+1\).

### Bài 5: Đọc ba lượng từ

So sánh hai yêu cầu:

\[
A:\quad \forall x\exists y\forall z\;Q(x,y,z),
\]

\[
B:\quad \forall x\forall z\exists y\;Q(x,y,z).
\]

**Lời giải:** trong \(A\), với mỗi \(x\), một \(y\) phải dùng được cho mọi \(z\). Trong \(B\), mỗi cặp \((x,z)\) có thể chọn một \(y\) riêng. Vì vậy \(A\Rightarrow B\), nhưng chiều ngược lại không đúng nói chung.

Chẳng hạn, lấy các miền của \(x,y,z\) đều là \(\{0,1\}\), đặt \(Q(x,y,z)\equiv y=z\). Công thức \(B\) đúng bằng cách chọn \(y=z\); công thức \(A\) sai vì không giá trị \(y\) nào đồng thời bằng cả \(0\) và \(1\).

### Bài 6: Đổi chỗ có hợp lệ không?

Với một vị từ tùy ý và các miền đã xác định, đánh giá các phép biến đổi:

1. \(\forall x\forall y\,P(x,y)\iff\forall y\forall x\,P(x,y)\).
2. \(\exists x\exists y\,P(x,y)\iff\exists y\exists x\,P(x,y)\).
3. \(\forall x\exists y\,P(x,y)\iff\exists y\forall x\,P(x,y)\).

**Lời giải:** phép 1 và 2 hợp lệ. Phép 3 không hợp lệ nói chung; bài 2 đã cung cấp phản ví dụ trên miền hai phần tử.

## 13. Điểm cần nhớ khi dùng trong khoa học máy tính

Lượng từ lồng nhau mô tả sự phụ thuộc giữa yêu cầu và lựa chọn. Sự khác biệt giữa “mỗi đầu vào có một phương án phù hợp” và “có một phương án phù hợp với mọi đầu vào” ảnh hưởng trực tiếp đến đặc tả hệ thống và nghĩa vụ chứng minh.

Khi gặp một công thức, hãy xác định miền, đọc từ ngoài vào trong, đánh dấu nhân chứng được phép phụ thuộc vào biến nào, rồi kiểm tra phủ định của nó. Hai lượng từ cùng loại có thể hoán đổi; hai lượng từ khác loại cần được xét cẩn thận. Một nhân chứng chung luôn đáp ứng yêu cầu chọn riêng, nhưng việc chọn riêng thành công cho từng đối tượng chưa bảo đảm có nhân chứng chung.