# Lập luận có miền rỗng và các trường hợp biên

“Mọi phần tử trong danh sách đều hợp lệ” có đúng khi danh sách không có phần tử nào không? Trong logic chuẩn, câu trả lời là **đúng**. Nhưng “có một phần tử hợp lệ trong danh sách” lại **sai**. Hai kết quả này xuất phát từ nghĩa của lượng từ, và ảnh hưởng trực tiếp đến đặc tả, kiểm tra dữ liệu và chứng minh thuật toán.

Bài học thuộc chương **Logic vị từ**, trong nền tảng toán học cho khoa học máy tính. Mục tiêu là hiểu chân lý rỗng, kiểm tra các giả thiết về sự tồn tại, và xử lý những trường hợp biên như tập rỗng, tập một phần tử hoặc khoảng chỉ số không có phần tử. Qua đó, ta có thể mô hình hóa yêu cầu và lập luận về tính đúng đắn mà không bỏ sót đầu vào đặc biệt.

## 1. Miền nền không rỗng và tập đang xét có thể rỗng

Trong logic vị từ cổ điển thông thường, miền diễn giải nền được giả sử không rỗng. Điều đó không có nghĩa mọi tập con dùng trong bài toán đều có phần tử.

Ví dụ, miền nền có thể là tất cả người dùng của hệ thống, còn tập \(A\) gồm những người dùng đang hoạt động. Hệ thống có người dùng nhưng tại một thời điểm nào đó \(A\) vẫn có thể rỗng.

Lượng từ giới hạn trên một tập \(D\) có thể được hiểu bằng lượng từ trên miền nền:

\[
\forall x\in D\;P(x)
\quad\equiv\quad
\forall x\;(x\in D\to P(x)),
\]

\[
\exists x\in D\;P(x)
\quad\equiv\quad
\exists x\;(x\in D\land P(x)).
\]

Nếu \(D=\varnothing\), không đối tượng nào thỏa \(x\in D\). Vì vậy:

- Mệnh đề kéo theo \(x\in D\to P(x)\) đúng với mọi đối tượng: tiền đề của nó luôn sai.
- Mệnh đề hội \(x\in D\land P(x)\) không đúng với đối tượng nào.

Bài học xét các tập giới hạn có thể rỗng trong logic thông thường. Không cần thay đổi quy ước về miền nền để xử lý danh sách rỗng, tập kết quả rỗng hoặc tập người dùng đang hoạt động rỗng.

## 2. Vì sao lượng từ phổ dụng trên tập rỗng là đúng?

Một cách hiểu chính xác của:

\[
\forall x\in D\;P(x)
\]

là “không có phần tử nào trong \(D\) vi phạm \(P\)”. Viết bằng phủ định:

\[
\forall x\in D\;P(x)
\iff
\neg\exists x\in D\;\neg P(x).
\]

Nếu \(D=\varnothing\), không thể tìm ra phần tử vi phạm, vì không có phần tử nào. Do đó:

\[
\boxed{\forall x\in\varnothing\;P(x)\text{ là đúng}.}
\]

Đây gọi là **chân lý rỗng**: mệnh đề phổ dụng đúng vì không có trường hợp nào làm nó sai.

Ví dụ:

- Mọi tệp trong thư mục rỗng đều đã được kiểm tra.
- Mọi phần tử của danh sách rỗng đều lớn hơn \(0\).
- Mọi người dùng thuộc nhóm rỗng đều có quyền đọc.

Các câu này không khẳng định có tệp, có phần tử hay có người dùng. Chúng chỉ loại trừ sự tồn tại của một phần tử trong tập làm điều kiện thất bại.

### 2.1. Có thể hai phát biểu đối lập về tính chất đều đúng không?

Khi \(D=\varnothing\), cả hai mệnh đề sau đều đúng:

\[
\forall x\in D\;P(x),
\]

\[
\forall x\in D\;\neg P(x).
\]

Điều này không tạo mâu thuẫn. Chúng không phải phủ định của nhau. Phủ định của công thức đầu là:

\[
\exists x\in D\;\neg P(x),
\]

và công thức tồn tại ấy sai trên tập rỗng.

Ví dụ, “mọi phần tử trong danh sách rỗng là số chẵn” và “mọi phần tử trong danh sách rỗng không phải số chẵn” đều đúng. Không có một phần tử cụ thể nào bị khẳng định đồng thời là chẵn và không chẵn.

## 3. Vì sao lượng từ tồn tại trên tập rỗng là sai?

Mệnh đề:

\[
\exists x\in D\;P(x)
\]

đòi hỏi ít nhất một **nhân chứng**: một phần tử thực sự thuộc \(D\) và thỏa \(P\).

Nếu \(D=\varnothing\), không có ứng viên làm nhân chứng, nên:

\[
\boxed{\exists x\in\varnothing\;P(x)\text{ là sai}.}
\]

Ví dụ:

- Có tệp đã được kiểm tra trong thư mục rỗng: sai.
- Có số dương trong danh sách rỗng: sai.
- Có người dùng thuộc nhóm rỗng có quyền đọc: sai.

Tính chất \(P\) đơn giản hay phức tạp không thay đổi kết luận. Dù \(P(x)\) là \(x=x\), vốn đúng với mọi đối tượng, cũng không thể có một \(x\) thuộc tập rỗng.

| Miền giới hạn | Công thức | Giá trị |
|---|---|---|
| \(D=\varnothing\) | \(\forall x\in D\;P(x)\) | Đúng |
| \(D=\varnothing\) | \(\exists x\in D\;P(x)\) | Sai |
| \(D=\varnothing\) | \(\neg\forall x\in D\;P(x)\) | Sai |
| \(D=\varnothing\) | \(\neg\exists x\in D\;P(x)\) | Đúng |

## 4. Các phép phủ định vẫn giữ nguyên trên miền rỗng

Hai quy tắc phủ định lượng từ vẫn đúng khi tập giới hạn rỗng:

\[
\neg\forall x\in D\;P(x)
\iff
\exists x\in D\;\neg P(x),
\]

\[
\neg\exists x\in D\;P(x)
\iff
\forall x\in D\;\neg P(x).
\]

Với \(D=\varnothing\), công thức thứ nhất có hai vế đều sai; công thức thứ hai có hai vế đều đúng.

Vì vậy, chân lý rỗng không phải một ngoại lệ được thêm tùy tiện. Nó nhất quán với việc phủ định “mọi phần tử thỏa điều kiện” thành “có phần tử vi phạm”, và phủ định “có phần tử thỏa điều kiện” thành “mọi phần tử đều không thỏa điều kiện”.

### Ví dụ: báo cáo kiểm tra

Gọi \(T\) là tập phép kiểm tra đã chạy và \(Pass(t)\) nghĩa là phép kiểm tra \(t\) thành công.

\[
\forall t\in T\;Pass(t)
\]

nói rằng không phép kiểm tra đã chạy nào thất bại. Nếu chưa chạy phép kiểm tra nào, công thức vẫn đúng.

Muốn nói “đã chạy ít nhất một phép kiểm tra và tất cả đều thành công”, cần viết:

\[
T\ne\varnothing
\quad\land\quad
\forall t\in T\;Pass(t).
\]

Điều kiện tồn tại và điều kiện phổ dụng đáp ứng hai yêu cầu riêng trong đặc tả.

## 5. Suy luận nào cần giả thiết miền không rỗng?

### 5.1. Từ mọi đến tồn tại

Phép suy luận:

\[
\forall x\in D\;P(x)
\quad\Longrightarrow\quad
\exists x\in D\;P(x)
\]

không đúng nếu \(D\) được phép rỗng. Phản ví dụ \(D=\varnothing\) làm tiền đề đúng và kết luận sai.

Khi có thêm giả thiết \(D\ne\varnothing\), phép suy luận trở nên hợp lệ:

1. Vì \(D\ne\varnothing\), lấy một phần tử \(d\in D\).
2. Từ \(\forall x\in D\,P(x)\), suy ra \(P(d)\).
3. Dùng \(d\) làm nhân chứng cho \(\exists x\in D\,P(x)\).

Chỗ sử dụng tính không rỗng nằm ngay ở bước chọn \(d\). Nếu chưa chứng minh có phần tử, không được viết “lấy một phần tử bất kỳ của \(D\)” như thể điều đó luôn thực hiện được.

### 5.2. Không được tự đưa một tên vào tập rỗng

Từ \(\forall x\in D\,P(x)\), muốn suy ra \(P(a)\), cần biết \(a\in D\). Đây là điều kiện thuộc miền của quy tắc loại bỏ lượng từ phổ dụng.

Khi \(D=\varnothing\), không có \(a\) nào thỏa điều kiện đó. Chân lý rỗng không cho phép suy ra tùy ý \(P(a)\) về một đối tượng ngoài tập.

### 5.3. Tồn tại tự cung cấp tính không rỗng

Nếu đã có:

\[
\exists x\in D\;P(x),
\]

thì có thể kết luận \(D\ne\varnothing\). Nhân chứng của mệnh đề tồn tại đồng thời là một phần tử của \(D\).

Một tiêu chuẩn hữu ích là:

\[
D\ne\varnothing
\iff
\exists x\in D\;(x=x).
\]

Ở đây, \(x=x\) không thêm điều kiện riêng; công thức chỉ yêu cầu có một phần tử trong tập.

## 6. Lượng từ lồng nhau khi một miền rỗng

Cho hai tập \(X,Y\) và một vị từ hai ngôi \(R(x,y)\). Xét:

\[
A:\quad \forall x\in X\;\exists y\in Y\;R(x,y),
\]

\[
B:\quad \exists y\in Y\;\forall x\in X\;R(x,y).
\]

Công thức \(A\) yêu cầu mỗi \(x\) có một \(y\) phù hợp. Công thức \(B\) yêu cầu một \(y\) chung phù hợp với mọi \(x\).

| Trạng thái của \(X,Y\) | \(A\): \(\forall x\exists y\) | \(B\): \(\exists y\forall x\) | \(\forall x\in X\forall y\in Y\,R(x,y)\) | \(\exists x\in X\exists y\in Y\,R(x,y)\) |
|---|---|---|---|---|
| \(X=\varnothing,\ Y=\varnothing\) | Đúng | Sai | Đúng | Sai |
| \(X=\varnothing,\ Y\ne\varnothing\) | Đúng | Đúng | Đúng | Sai |
| \(X\ne\varnothing,\ Y=\varnothing\) | Sai | Sai | Đúng | Sai |
| \(X\ne\varnothing,\ Y\ne\varnothing\) | Tùy \(R\) | Tùy \(R\) | Tùy \(R\) | Tùy \(R\) |

### 6.1. Cả hai miền đều rỗng

Trong \(A\), lượng từ ngoài cùng là \(\forall x\in\varnothing\), nên công thức đúng ngay: không có \(x\) nào đòi một nhân chứng \(y\).

Trong \(B\), lượng từ ngoài cùng là \(\exists y\in\varnothing\), nên công thức sai ngay: không có \(y\) để chọn, dù điều kiện phổ dụng bên trong sẽ là chân lý rỗng nếu có một ứng viên.

### 6.2. Miền của tác vụ rỗng, miền của máy không rỗng

Nếu \(X\) là tập tác vụ và \(Y\) là tập máy, khi không có tác vụ nhưng có ít nhất một máy:

- “Mỗi tác vụ có máy phù hợp” đúng.
- “Có một máy phù hợp với mọi tác vụ” cũng đúng: chọn một máy bất kỳ, không có tác vụ nào gây thất bại.

Điều này không chứng minh máy có năng lực xử lý một loại tác vụ cụ thể ngoài tập \(X\).

### 6.3. Có tác vụ nhưng không có máy

Nếu \(X\ne\varnothing\) và \(Y=\varnothing\), công thức \(A\) sai vì một tác vụ bất kỳ không có máy đáp ứng. Công thức \(B\) cũng sai vì không có máy làm nhân chứng chung.

Dù vậy, \(\forall x\in X\forall y\in Y\,R(x,y)\) vẫn đúng: không có cặp tác vụ–máy nào để làm vị từ thất bại. Công thức này không khẳng định có máy.

### 6.4. Một chiều suy ra vẫn được giữ

Với mọi \(X,Y\), kể cả rỗng:

\[
\exists y\in Y\forall x\in X\,R(x,y)
\Longrightarrow
\forall x\in X\exists y\in Y\,R(x,y).
\]

Nếu có nhân chứng chung thì nó đáp ứng từng trường hợp riêng. Khi không có nhân chứng chung, tiền đề của phép kéo theo sai, nên không xuất hiện phản ví dụ cho chiều suy ra này.

Chiều ngược lại không đúng nói chung. Trường hợp \(X=Y=\varnothing\) đã là một phản ví dụ; ngay cả khi hai miền không rỗng, mỗi tác vụ có máy riêng vẫn chưa bảo đảm có một máy chung.

## 7. Kéo một điều kiện ra ngoài lượng từ cần chú ý điều gì?

Giả sử \(A\) là mệnh đề không chứa biến \(x\) tự do. Khi \(D\ne\varnothing\), ta có:

\[
\forall x\in D\;(P(x)\land A)
\iff
\bigl(\forall x\in D\;P(x)\bigr)\land A.
\]

Nếu \(D=\varnothing\), vế trái luôn đúng, nhưng vế phải có giá trị bằng \(A\). Chọn \(A\) sai sẽ làm phép tương đương thất bại.

Ví dụ, nếu không có tệp trong thư mục, phát biểu “mọi tệp trong thư mục đều hợp lệ và hệ thống đang trực tuyến” là chân lý rỗng khi được hiểu chính xác theo công thức bên trái. Nó không đủ để kết luận hệ thống đang trực tuyến.

Tương tự, phép biến đổi:

\[
\exists x\in D\;(P(x)\lor A)
\iff
\bigl(\exists x\in D\;P(x)\bigr)\lor A
\]

cũng cần tính không rỗng của \(D\). Khi \(D=\varnothing\) và \(A\) đúng, vế trái sai còn vế phải đúng.

Điểm thực hành là: một điều kiện không phụ thuộc vào biến chưa chắc được kéo ra ngoài mọi lượng từ trong mọi trường hợp. Phải giữ các giả thiết đi kèm quy tắc biến đổi, trong đó có điều kiện miền không rỗng khi cần.

## 8. Danh sách rỗng, kiểm tra “mọi” và kiểm tra “có”

Các phép kiểm tra trên tập hữu hạn có thể được mô tả bằng mã giả:

```text
function all_satisfy(items, predicate):
    for item in items:
        if predicate(item) is false:
            return false
    return true

function any_satisfy(items, predicate):
    for item in items:
        if predicate(item) is true:
            return true
    return false
```

Khi `items` rỗng, vòng lặp không thực hiện lần nào:

- `all_satisfy` trả `true`: không gặp phần tử vi phạm.
- `any_satisfy` trả `false`: không gặp nhân chứng thành công.

Đây là đúng nghĩa của hai lượng từ trên miền hữu hạn.

### 8.1. Nếu yêu cầu nghiệp vụ có điều kiện tồn tại

Giả sử muốn chấp nhận một lô dữ liệu chỉ khi lô có ít nhất một bản ghi và mọi bản ghi hợp lệ:

```text
accepted = (size(records) > 0) and all_satisfy(records, valid)
```

Công thức tương ứng:

\[
Records\ne\varnothing
\land
\forall r\in Records\;Valid(r).
\]

Nếu đặc tả cho phép lô rỗng, chỉ cần phần phổ dụng. Việc thêm điều kiện không rỗng phụ thuộc yêu cầu thực tế; đó không phải cách “sửa” quy ước logic.

### 8.2. Bất biến vòng lặp ở thời điểm chưa duyệt phần tử nào

Xét thuật toán kiểm tra mọi phần tử của mảng có dương hay không. Một bất biến tự nhiên là:

> Sau khi đã duyệt \(k\) phần tử, mọi phần tử trong đoạn đã duyệt đều dương, nếu thuật toán chưa trả về thất bại.

Ở thời điểm \(k=0\), đoạn đã duyệt rỗng. Bất biến đúng nhờ chân lý rỗng, tạo cơ sở khởi tạo cho lập luận vòng lặp. Sau mỗi bước thành công, một phần tử mới được kiểm tra và bất biến tiếp tục đúng.

Trường hợp rỗng vì vậy có vai trò tích cực trong chứng minh tính đúng đắn: nó giúp phát biểu bất biến thống nhất từ trước vòng lặp đến khi kết thúc.

## 9. Tập một phần tử và điều kiện cần hai đối tượng

Không chỉ tập rỗng mới là trường hợp biên. Tập một phần tử cũng khiến nhiều phát biểu phổ dụng đúng vì không có cặp đối tượng cần xét.

### 9.1. Dãy tăng nghiêm ngặt

Một dãy \(a_0,\ldots,a_{n-1}\) có thể được gọi là tăng nghiêm ngặt nếu:

\[
\forall i,j\in\{0,\ldots,n-1\}\;
(i<j\to a_i<a_j).
\]

- Nếu \(n=0\), không có chỉ số nào, nên điều kiện đúng.
- Nếu \(n=1\), có một chỉ số nhưng không có cặp \(i<j\), nên điều kiện cũng đúng.
- Nếu \(n\ge 2\), bắt đầu có những cặp chỉ số phải kiểm tra.

Không cần so sánh phần tử duy nhất với chính nó, vì điều kiện \(i<j\) loại trường hợp đó.

### 9.2. “Mọi phần tử phân biệt đều ...” không bảo đảm có hai phần tử

Phát biểu:

\[
\forall x,y\in D\;(x\ne y\to Compatible(x,y))
\]

đúng khi \(|D|=0\) hoặc \(|D|=1\), bất kể quan hệ giữa các phần tử phân biệt trong các tập lớn hơn.

Nếu bài toán yêu cầu thực sự có một cặp phân biệt tương thích, phải viết:

\[
\exists x,y\in D\;(x\ne y\land Compatible(x,y)).
\]

Công thức này sai khi \(|D|<2\), vì không có cặp phân biệt làm nhân chứng.

## 10. Các đại lượng tổng hợp và trường hợp không có phần tử

Chân lý rỗng giúp hiểu vì sao cần quy định rõ đầu ra của những phép tính trên tập rỗng.

### 10.1. Tổng và tích rỗng

Các quy ước toán học thông dụng là:

\[
\sum_{x\in\varnothing}f(x)=0,
\qquad
\prod_{x\in\varnothing}f(x)=1.
\]

Số \(0\) là phần tử trung hòa của phép cộng; số \(1\) là phần tử trung hòa của phép nhân. Các quy ước này giữ cách ghép các nhóm phần tử nhất quán.

Tương tự, phép hội của một họ mệnh đề rỗng nhận giá trị Đúng, còn phép tuyển của một họ mệnh đề rỗng nhận giá trị Sai. Đây là cách nhìn lượng từ trên tập hữu hạn dưới dạng kết hợp các giá trị chân lý.

### 10.2. Giá trị lớn nhất cần một nhân chứng thuộc tập

Với một tập số \(D\), nói \(m\) là phần tử lớn nhất của \(D\) nghĩa là:

\[
m\in D
\land
\forall x\in D\;(x\le m).
\]

Khi \(D=\varnothing\), phần phổ dụng đúng với mọi số \(m\), nhưng điều kiện \(m\in D\) luôn sai. Vì thế tập rỗng không có phần tử lớn nhất.

Nếu chỉ kiểm tra \(\forall x\in D\;(x\le m)\), ta đang kiểm tra \(m\) là một cận trên, chưa khẳng định \(m\) thuộc tập. Trên tập rỗng của các số thực, mọi số thực đều là cận trên nhưng không số nào là phần tử lớn nhất.

### 10.3. Trung bình cộng không được tự suy từ tổng rỗng

Dù tổng rỗng bằng \(0\), công thức trung bình cộng:

\[
\frac{\sum_{x\in D}x}{|D|}
\]

không xác định khi \(D=\varnothing\), vì mẫu số bằng \(0\). Một chương trình cần quy định riêng trường hợp này, chẳng hạn trả kết quả “không có giá trị” hoặc yêu cầu đầu vào không rỗng.

Không có một quy ước đầu ra duy nhất bắt buộc cho mọi phép xử lý dữ liệu; phải phân biệt quy ước toán học đang dùng với lựa chọn trong hợp đồng của hàm.

## 11. Hàm từ hoặc đến tập rỗng

Một hàm \(f:A\to B\) yêu cầu mỗi \(a\in A\) được gán đúng một giá trị \(b\in B\).

### 11.1. Miền xác định rỗng

Có đúng một hàm từ \(\varnothing\) đến \(B\), gọi là hàm rỗng. Nó không chứa cặp đầu vào–đầu ra nào.

Điều kiện “mỗi đầu vào được gán đúng một đầu ra” đúng vì không có đầu vào cần gán. Kết luận này vẫn đúng khi \(B=\varnothing\): hàm từ tập rỗng đến tập rỗng tồn tại.

### 11.2. Miền xác định không rỗng, tập đích rỗng

Nếu \(A\ne\varnothing\), không có hàm \(A\to\varnothing\). Chỉ cần lấy một \(a\in A\), ta đã phải gán cho nó một phần tử của tập đích, trong khi tập đích không có phần tử.

Đây là cùng cấu trúc logic với:

\[
\forall a\in A\;\exists b\in B\;R(a,b).
\]

Miền \(A\) rỗng làm yêu cầu không có trường hợp phải xử lý. Nhưng nếu có đầu vào mà không có đầu ra nào để chọn, yêu cầu không thể được đáp ứng.

## 12. Quy trình kiểm tra trường hợp biên trong lập luận

Khi gặp một công thức hoặc đặc tả có lượng từ:

1. **Viết rõ miền.** Đối tượng đang xét thuộc tập nào? Tập đó có được phép rỗng không?
2. **Tách tồn tại khỏi thuộc tính.** “Mọi phần tử đều hợp lệ” có cần kèm “có ít nhất một phần tử” không?
3. **Đọc lượng từ từ ngoài vào trong.** Với lượng từ lồng nhau, xem miền nào rỗng trước khi suy luận về nhân chứng.
4. **Kiểm tra bước chọn đối tượng.** Mọi câu “lấy \(a\in D\)” phải có cơ sở rằng \(D\) có phần tử nếu cần sử dụng đối tượng đó.
5. **Thử kích thước nhỏ.** Xét \(|D|=0\), \(|D|=1\), và nếu có quan hệ giữa hai đối tượng thì xét thêm \(|D|=2\).
6. **Kiểm tra biên chỉ số.** Khoảng \(0\le i<n\) có thể rỗng; điều kiện giữa hai chỉ số có thể không có cặp nào thỏa.
7. **Kiểm tra đầu ra đặc biệt.** Giá trị lớn nhất, phần tử tìm được và trung bình có thể cần tiền điều kiện không rỗng hoặc một dạng kết quả biểu thị không có dữ liệu.

Quy trình này giúp tìm các giả thiết bị dùng ngầm. Nó cũng chỉ ra nơi cần sửa đặc tả thay vì thay đổi tùy tiện giá trị chân lý của công thức.

## 13. Bài tập có lời giải

### Bài 1: Đúng hay sai trên tập rỗng?

Cho \(D=\varnothing\). Xác định giá trị chân lý của:

1. \(\forall x\in D\;(x>0)\).
2. \(\exists x\in D\;(x>0)\).
3. \(\forall x\in D\;(x\le 0)\).
4. \(\exists x\in D\;(x=x)\).

**Lời giải:** lần lượt là Đúng, Sai, Đúng, Sai. Công thức 1 và 3 cùng đúng không tạo mâu thuẫn, vì không có phần tử nào trong \(D\) được khẳng định có hai thuộc tính trái nhau.

### Bài 2: Tìm giả thiết còn thiếu

Một lập luận viết: “Mọi phần tử của \(D\) đều hợp lệ. Chọn \(d\in D\), suy ra tồn tại phần tử hợp lệ.” Giả thiết nào đang được dùng ngầm?

**Lời giải:** \(D\ne\varnothing\). Nếu \(D\) rỗng thì bước chọn \(d\) không thực hiện được, và kết luận tồn tại sai.

### Bài 3: Không tác vụ và không máy

Cho \(Tasks=Machines=\varnothing\). Đánh giá:

\[
\forall t\in Tasks\;\exists m\in Machines\;Runs(m,t),
\]

\[
\exists m\in Machines\;\forall t\in Tasks\;Runs(m,t).
\]

**Lời giải:** công thức đầu đúng vì lượng từ ngoài cùng chạy trên tập tác vụ rỗng. Công thức sau sai vì không có máy làm nhân chứng. Không được chỉ nhìn hai công thức có cùng vị từ rồi kết luận chúng tương đương.

### Bài 4: Sửa điều kiện chấp nhận lô

Một lô được chấp nhận nếu có ít nhất một bản ghi và mọi bản ghi thỏa \(Valid\). Viết công thức và cho biết tại sao chỉ dùng \(\forall r\in Records\,Valid(r)\) chưa đủ.

**Lời giải:**

\[
Records\ne\varnothing
\land
\forall r\in Records\;Valid(r).
\]

Phần phổ dụng đơn lẻ vẫn đúng khi lô rỗng, nên chưa thể hiện yêu cầu có bản ghi.

### Bài 5: Tập một phần tử

Cho \(D=\{a\}\). Công thức \(\forall x,y\in D(x\ne y\to R(x,y))\) có buộc \(R(a,a)\) đúng không?

**Lời giải:** không. Cặp duy nhất là \((a,a)\), nhưng điều kiện \(a\ne a\) sai, nên mệnh đề kéo theo đúng bất kể \(R(a,a)\). Công thức chỉ ràng buộc các cặp phân biệt, mà tập này không có cặp phân biệt nào.

### Bài 6: Phần tử lớn nhất và cận trên

Nếu \(D=\varnothing\), công thức \(\forall x\in D\;(x\le 7)\) có chứng minh \(7\) là phần tử lớn nhất của \(D\) không?

**Lời giải:** không. Công thức đúng nhưng chỉ thể hiện \(7\) là một cận trên. Để là phần tử lớn nhất còn cần \(7\in D\), điều không đúng khi \(D\) rỗng.

### Bài 7: Kiểm tra phép biến đổi

Cho \(A\) sai và \(D=\varnothing\). So sánh:

\[
\forall x\in D\;(P(x)\land A)
\]

và

\[
(\forall x\in D\;P(x))\land A.
\]

**Lời giải:** công thức đầu đúng do miền rỗng. Công thức sau bằng Đúng \(\land\) Sai, nên sai. Vì vậy không được dùng phép kéo \(A\) ra ngoài theo cách này nếu thiếu điều kiện \(D\ne\varnothing\).

### Bài 8: Hàm và miền rỗng

Có hàm nào trong ba dạng sau không?

1. \(f:\varnothing\to\{0,1\}\).
2. \(g:\{0\}\to\varnothing\).
3. \(h:\varnothing\to\varnothing\).

**Lời giải:** dạng 1 và 3 đều có đúng một hàm rỗng. Dạng 2 không có hàm nào vì đầu vào \(0\) cần một đầu ra thuộc tập rỗng, điều không thể đáp ứng.

## 14. Điều cần giữ trong đặc tả và chứng minh

Lượng từ phổ dụng không tự mang theo khẳng định tồn tại. Trên tập rỗng, “mọi phần tử thỏa điều kiện” đúng, còn “có phần tử thỏa điều kiện” sai. Với lượng từ lồng nhau, phải đọc từng lớp và theo dõi nơi cần nhân chứng.

Khi một lập luận cần chọn phần tử, tìm giá trị lớn nhất hoặc kết luận rằng đã có dữ liệu được xử lý, hãy xác định rõ cơ sở về tính không rỗng. Khi một bất biến, quan hệ hay thuộc tính của dãy đúng ở kích thước \(0\) hoặc \(1\), hãy kiểm tra xem đó có phải chân lý rỗng theo đúng định nghĩa. Cách làm này giữ cho mô hình toán học và hành vi ở các đầu vào biên khớp nhau.