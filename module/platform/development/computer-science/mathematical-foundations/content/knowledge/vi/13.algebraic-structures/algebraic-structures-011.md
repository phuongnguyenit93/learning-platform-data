# Tính kết hợp, phần tử đơn vị và khả năng gom nhóm phép tính

Khi gộp một dãy dữ liệu, ta có thể tính từ trái sang phải, chia dãy thành nhiều khối, hoặc ghép kết quả theo một cây cân bằng. Những cách thực hiện này chỉ tương đương khi phép toán có những tính chất phù hợp.

Tính kết hợp cho phép đổi cách đặt ngoặc. Phần tử đơn vị cho một kết quả nhất quán đối với đoạn rỗng. Hai tính chất cùng nhau tạo nền tảng cho các phép rút gọn, tổng hợp theo khối và cấu trúc cây lưu kết quả đoạn. Bài học đi từ tiên đề đến các mô hình gộp có thể dùng trong thuật toán, đặc biệt khi thứ tự dữ liệu phải được giữ nguyên.

## 1. Bài toán gộp một dãy

Cho tập không rỗng \(M\) và phép toán hai ngôi:

\[
\star:M\times M\to M.
\]

Tính đóng bảo đảm kết quả trung gian vẫn là một phần tử của \(M\), nên có thể tiếp tục gộp.

Với ba phần tử \(a,b,c\), có hai cách đặt ngoặc:

\[
(a\star b)\star c,
\qquad
a\star(b\star c).
\]

Với bốn phần tử, số cách tăng lên. Chẳng hạn:

\[
((a\star b)\star c)\star d,
\]

\[
(a\star b)\star(c\star d),
\]

\[
a\star(b\star(c\star d)).
\]

Các biểu thức giữ nguyên thứ tự \(a,b,c,d\), nhưng tính các cặp trung gian khác nhau. Cần một luật bảo đảm tất cả cho cùng kết quả.

## 2. Tính kết hợp cho phép đổi ngoặc

Phép toán \(\star\) là **kết hợp** nếu:

\[
\boxed{\forall a,b,c\in M,\quad(a\star b)\star c=a\star(b\star c)}.
\]

Ví dụ:

- Cộng và nhân số nguyên.
- Nối chuỗi hữu hạn.
- Hợp và giao tập hợp.
- Lấy minimum hoặc maximum trong một thứ tự toàn phần.
- Hợp thành các hàm có cùng miền và miền đích thích hợp.

Phép trừ số nguyên không kết hợp:

\[
(10-4)-2=4,
\]

\[
10-(4-2)=8.
\]

Vì vậy một chương trình chia các số thành khối rồi trừ kết quả khối không tự tương đương với trừ từ trái sang phải.

### 2.1. Từ ba phần tử đến mọi dãy hữu hạn

Tính kết hợp của ba phần tử đủ để chứng minh mọi cách đặt ngoặc cho cùng một dãy hữu hạn không rỗng cho cùng kết quả.

Có thể chứng minh bằng quy nạp theo độ dài dãy. Một biểu thức có ngoặc ngoài cùng chia dãy thành hai đoạn liên tiếp. Theo giả thiết quy nạp, mỗi đoạn có thể được gộp theo một cách chuẩn. Dùng luật kết hợp nhiều lần để chuyển ranh giới nhóm, ta đưa toàn bộ biểu thức về cùng một dạng gộp chuẩn từ trái sang phải.

Do đó có thể viết:

\[
a_1\star a_2\star\cdots\star a_n
\]

mà không nêu dấu ngoặc, khi phép toán đã được biết là kết hợp.

### 2.2. Tính chất cần đúng với mọi bộ ba

Một vài bộ ba cho kết quả khớp chưa chứng minh kết hợp trên một miền vô hạn. Ngược lại, một bộ ba cho hai kết quả khác nhau đủ bác bỏ tính kết hợp.

Với một tập hữu hạn \(n\) phần tử được cho bằng bảng phép toán, có thể kiểm tra toàn bộ \(n^3\) bộ ba. Đối với một công thức trên miền vô hạn, cần một lập luận tổng quát.

## 3. Kết hợp và giao hoán có vai trò khác nhau

Giao hoán yêu cầu:

\[
a\star b=b\star a.
\]

Nó cho phép đổi thứ tự hai toán hạng. Kết hợp chỉ cho phép đổi ngoặc khi thứ tự được giữ.

Phép nối chuỗi là ví dụ quan trọng:

```text
("ab" nối "c") nối "de" = "abcde"
"ab" nối ("c" nối "de") = "abcde"
```

Nhưng:

```text
"ab" nối "c" = "abc"
"c" nối "ab" = "cab"
```

Vì vậy, một thuật toán gộp chuỗi có thể chia nhóm tùy ý rồi ghép theo đúng thứ tự đoạn. Nó không được đảo thứ tự các đoạn chỉ vì phép nối kết hợp.

| Thao tác thay đổi cách thực hiện | Tính chất cần dùng |
|---|---|
| Đổi ngoặc, giữ thứ tự | Kết hợp |
| Đổi thứ tự phần tử | Giao hoán, kết hợp khi làm việc với cả dãy |
| Thêm một khối rỗng | Phần tử đơn vị |
| Loại một lần gộp trùng cùng giá trị | Lũy đẳng, nếu mô hình thực sự cho phép |

Các tính chất này độc lập về vai trò. Cần kiểm tra đúng tính chất mà thuật toán đang sử dụng.

## 4. Phần tử đơn vị xử lý dữ liệu rỗng

Một phần tử \(e\in M\) là **đơn vị hai phía** nếu:

\[
\boxed{e\star a=a\star e=a\quad\text{với mọi }a\in M}.
\]

Ví dụ:

| Phép toán | Miền | Đơn vị |
|---|---|---|
| Cộng | \(\mathbb Z\) | 0 |
| Nhân | \(\mathbb Z\) | 1 |
| Nối chuỗi | Mọi chuỗi hữu hạn trên một bảng chữ cái | Chuỗi rỗng |
| Hợp | \(\mathcal P(X)\) | \(\varnothing\) |
| Giao | \(\mathcal P(X)\) | \(X\) |

Đặt kết quả gộp của dãy rỗng bằng \(e\) làm cho việc thêm hoặc bỏ một đoạn rỗng không thay đổi kết quả.

Cần cả hai phía: một đoạn rỗng có thể nằm trước hoặc sau đoạn có dữ liệu. Nếu chỉ có \(a\star e=a\), việc ghép một đoạn rỗng ở bên trái chưa được bảo đảm.

### 4.1. Đơn vị là duy nhất

Nếu \(e,f\) đều là đơn vị hai phía:

\[
e=e\star f=f.
\]

Vì vậy, kết quả tự nhiên của dãy rỗng không phải một giá trị tùy ý khi đã cố định phép toán và miền.

### 4.2. Không được chọn một giá trị thay thế sai

Maximum trên \(\mathbb Z\) không có đơn vị, vì không có số nguyên nhỏ nhất. Chọn 0 làm “maximum của đoạn rỗng” sẽ làm sai dãy chỉ có số âm:

\[
\max(0,-7)=0\ne-7.
\]

Có thể chọn một trong các mô hình rõ ràng:

- Yêu cầu đoạn không rỗng.
- Mở rộng miền bằng \(-\infty\), với \(\max(-\infty,a)=a\).
- Dùng kiểu tùy chọn, trong đó `None` là đơn vị và gộp `Some(a)`, `Some(b)` bằng maximum.

Giá trị dùng cho đoạn rỗng phải là đơn vị trong miền đã chọn, không chỉ là một giá trị tiện để khởi tạo biến.

## 5. Nửa nhóm, monoid và hàm gộp

Một tập không rỗng với phép toán hai ngôi kết hợp là một **nửa nhóm**. Nếu còn có đơn vị hai phía, nó là một **monoid**.

Monoid không yêu cầu:

- Giao hoán.
- Mọi phần tử có nghịch đảo.
- Lũy đẳng.

Chẳng hạn, nối chuỗi là monoid dù không giao hoán và chuỗi khác rỗng không có nghịch đảo theo phép nối.

Gọi \(R\) là hàm gộp một dãy hữu hạn bằng một monoid. Khi \(u,v\) là hai dãy và \(u\Vert v\) là phép nối dãy:

\[
\boxed{R(u\Vert v)=R(u)\star R(v)},
\]

\[
\boxed{R(\text{dãy rỗng})=e}.
\]

Công thức thứ nhất chính là quy tắc “tóm tắt từng khối rồi gộp các bản tóm tắt”. Nó đúng nhờ kết hợp; công thức thứ hai xử lý các khối không có phần tử.

Trong ngôn ngữ đại số, đây là một ánh xạ bảo toàn phép toán từ monoid các dãy sang monoid kết quả. Trong thuật toán, nó là hợp đồng cần chứng minh cho một bản tóm tắt có thể gộp.

## 6. Gộp tuần tự và gộp theo cây

### 6.1. Gộp tuần tự từ trái

```text
result = e
for a in values from left to right:
    result = result star a
return result
```

Bất biến: sau khi xử lý \(k\) phần tử, `result` là kết quả gộp tiền tố độ dài \(k\). Với tiền tố rỗng, bất biến đúng vì `result = e`.

### 6.2. Chia để trị

Chia dãy thành hai đoạn liên tiếp, gộp mỗi đoạn rồi kết hợp theo thứ tự trái trước, phải sau:

```text
function reduceRange(values, left, right):
    if left == right:
        return e
    if right - left == 1:
        return values[left]

    middle = floor((left + right) / 2)
    first = reduceRange(values, left, middle)
    second = reduceRange(values, middle, right)
    return first star second
```

Tính đúng đắn theo quy nạp trên độ dài đoạn:

- Đoạn rỗng trả đơn vị; đoạn một phần tử trả chính phần tử đó.
- Hai lời gọi con trả đúng kết quả hai đoạn.
- Quy tắc gộp khối \(R(u\Vert v)=R(u)\star R(v)\) cho kết quả đúng của cả đoạn.

### 6.3. Công việc và độ sâu

Với \(n>0\), một cây nhị phân gộp các phần tử có \(n-1\) nút gộp. Tổng công việc là \(O(n)\) phép toán \(\star\). Nếu chia cân bằng, độ sâu là \(O(\log n)\).

Nếu hai nhánh có thể tính đồng thời và mỗi phép gộp có chi phí hằng số, độ sâu này mô tả lượng phụ thuộc tuần tự của phép tính. Thời gian chạy thực còn phụ thuộc số bộ xử lý, chi phí điều phối và chi phí của chính phép gộp.

Một phép nối chuỗi tạo chuỗi mới có chi phí phụ thuộc độ dài dữ liệu; không nên coi mọi phép \(\star\) là thời gian hằng số chỉ vì nó là một phép toán đại số.

## 7. Ví dụ Java giữ đúng thứ tự

```java
import java.util.function.BinaryOperator;

static <T> T reduceOrdered(
        T[] values,
        int left,
        int right,
        T identity,
        BinaryOperator<T> combine) {
    if (left < 0 || right < left || right > values.length) {
        throw new IllegalArgumentException("invalid half-open range");
    }
    if (left == right) {
        return identity;
    }
    if (right - left == 1) {
        return values[left];
    }

    int middle = left + (right - left) / 2;
    T first = reduceOrdered(values, left, middle, identity, combine);
    T second = reduceOrdered(values, middle, right, identity, combine);
    return combine.apply(first, second);
}
```

Phương thức được đặt trong một lớp Java. Nó thể hiện cây gộp, chưa tự tạo các tác vụ chạy song song.

Hợp đồng đại số là `combine` phải kết hợp và `identity` phải là đơn vị hai phía. Kiểu `BinaryOperator<T>` chỉ biểu diễn một hàm nhận hai giá trị và trả một giá trị cùng kiểu; trình biên dịch không chứng minh các luật này.

Mô hình cũng giả sử phép gộp có hành vi xác định và không sửa dữ liệu dùng chung theo cách phá vỡ các đẳng thức. Các giá trị bất biến như chuỗi hoặc số nguyên lớn thường giúp diễn tả hợp đồng này trực tiếp hơn.

Để nối chuỗi, dùng chuỗi rỗng làm đơn vị và nối `first` trước `second`. Nếu đảo hai đối số ở nút gộp, tính kết hợp không bảo đảm kết quả giữ nguyên.

## 8. Phản ví dụ: trung bình của các trung bình

Phép toán trên \(\mathbb Q\):

\[
a\star b=\frac{a+b}{2}
\]

giao hoán nhưng không kết hợp. Với \(0,10,20\):

\[
(0\star10)\star20=5\star20=12.5,
\]

\[
0\star(10\star20)=0\star15=7.5.
\]

Trung bình đúng của ba số là 10. Vì vậy, lặp phép lấy trung bình hai số không phải cách gộp tùy ý để tính trung bình của một dãy.

Vấn đề cũng xuất hiện khi chia khối có kích thước khác nhau. Hai khối \([0]\) và \([10,20]\) có trung bình 0 và 15; lấy trung bình hai kết quả cho 7.5, vì đã bỏ mất số phần tử trong từng khối.

### Sửa mô hình bằng bản tóm tắt giàu thông tin hơn

Lưu cặp:

\[
(s,c)=(\text{tổng},\text{số lượng}).
\]

Định nghĩa phép gộp trên \(\mathbb Q\times\mathbb N_0\):

\[
\boxed{(s_1,c_1)\star(s_2,c_2)=(s_1+s_2,c_1+c_2)}.
\]

Phép toán kết hợp, giao hoán và có đơn vị \((0,0)\). Mỗi giá trị \(x\) được nâng thành \((x,1)\).

Sau khi gộp xong, nếu \(c>0\), tính trung bình \(s/c\). Với dãy rỗng, cặp tóm tắt vẫn được xác định là \((0,0)\), nhưng bước lấy trung bình không có giá trị vì số lượng bằng 0.

Đây là một nguyên tắc thiết kế quan trọng: đại lượng cuối cùng có thể không gộp trực tiếp được; một bản tóm tắt chứa đủ thông tin có thể có phép gộp kết hợp.

## 9. Một bản tóm tắt có thứ tự: kiểm tra chuỗi ngoặc

Xét chuỗi chỉ gồm dấu `(` và `)`. Gán mỗi `(` giá trị \(+1\), mỗi `)` giá trị \(-1\).

Một chuỗi ngoặc hợp lệ khi:

1. Tổng cả chuỗi bằng 0.
2. Tổng của mọi tiền tố không âm.

Với một đoạn chuỗi, lưu:

\[
(s,m),
\]

trong đó \(s\) là tổng cả đoạn, \(m\) là tổng tiền tố nhỏ nhất, **tính cả tiền tố rỗng có tổng 0**.

Đoạn rỗng có tóm tắt \((0,0)\). Một ký tự `(` có tóm tắt \((1,0)\); ký tự `)` có tóm tắt \((-1,-1)\).

### 9.1. Công thức gộp

Nếu đoạn trái có \((s_1,m_1)\), đoạn phải có \((s_2,m_2)\), tóm tắt của chuỗi nối là:

\[
\boxed{(s_1,m_1)\star(s_2,m_2)
=(s_1+s_2,\min(m_1,s_1+m_2))}.
\]

Tổng mới là tổng hai đoạn. Một tiền tố của chuỗi nối hoặc nằm hoàn toàn trong đoạn trái, hoặc gồm cả đoạn trái và một tiền tố đoạn phải; vì vậy giá trị nhỏ nhất là minimum của hai loại đó.

Miền ở đây gồm các cặp tóm tắt thực sự sinh từ chuỗi ngoặc, không phải mọi cặp số nguyên tùy ý. Mọi cặp hợp lệ thỏa \(m\le0\) và \(m\le s\), nên \((0,0)\) đúng là đơn vị hai phía trên miền này.

### 9.2. Chứng minh kết hợp

Khi gộp ba đoạn, tổng mới luôn là \(s_1+s_2+s_3\). Giá trị tiền tố nhỏ nhất trong cả hai cách đặt ngoặc đều bằng:

\[
\min(m_1,s_1+m_2,s_1+s_2+m_3).
\]

Do đó phép gộp kết hợp.

Nhưng nó không giao hoán. Chuỗi `()` có tóm tắt \((0,0)\), còn chuỗi `)(` có tóm tắt \((0,-1)\). Đổi thứ tự các đoạn có thể biến một chuỗi hợp lệ thành không hợp lệ.

Sau khi gộp toàn bộ, chuỗi hợp lệ khi và chỉ khi \(s=0\) và \(m=0\). Ví dụ này cho thấy dữ liệu cần xét thứ tự vẫn có thể được tóm tắt và gộp theo cây, miễn giữ thứ tự trái–phải.

## 10. Phép toán kết hợp trong cây lưu kết quả đoạn

Một cây đoạn chia dãy thành các khoảng liên tiếp. Mỗi nút lưu kết quả gộp của khoảng nó đại diện:

\[
\text{value(parent)}
=\text{value(left child)}\star\text{value(right child)}.
\]

Với phép gộp monoid:

- Một nút có thể được tính từ hai nút con nhờ kết hợp.
- Phần giao rỗng trong truy vấn trả đơn vị.
- Khi một phần tử thay đổi, chỉ cần cập nhật các nút tổ tiên.
- Truy vấn một đoạn gộp các khoảng con theo đúng thứ tự dữ liệu.

Trong cây cân bằng, cập nhật một điểm và truy vấn đoạn dùng \(O(\log n)\) phép gộp, với cách tổ chức chuẩn của cây đoạn.

Nếu phép toán không giao hoán, thứ tự gộp là một phần của tính đúng đắn. Khi một thuật toán truy vấn thu thập các mảnh từ cả hai phía, mảnh thuộc phía phải cần được đặt đúng vị trí trước hoặc sau tích lũy tương ứng, thay vì luôn thêm tùy ý vào cuối một biến chung.

Bản tóm tắt tổng–số lượng hoặc tổng–tiền tố nhỏ nhất đều có thể là giá trị lưu trong nút; không bắt buộc nút chỉ lưu một con số đơn lẻ.

## 11. Kết hợp chưa cho phép dùng các đoạn chồng lấn tùy ý

Giả sử muốn gộp đoạn ba phần tử \([a,b,c]\), nhưng chọn hai đoạn \([a,b]\) và \([b,c]\). Gộp kết quả hai đoạn sẽ đưa \(b\) vào hai lần.

Với phép cộng:

\[
(a+b)+(b+c)=a+2b+c,
\]

khác tổng cần tìm nói chung. Cộng vừa kết hợp vừa giao hoán, nhưng điều đó không xóa được phần tử bị đếm lặp.

Một số phương pháp truy vấn dùng các đoạn chồng lấn còn dựa vào tính lũy đẳng:

\[
x\star x=x.
\]

Minimum và maximum có tính chất này; tổng số học không có. Khi phân tích một cấu trúc dữ liệu, cần kiểm tra mọi luật mà cách phân rã đoạn sử dụng, thay vì chỉ thấy có kết hợp rồi cho rằng mọi kiểu gộp đều hợp lệ.

## 12. Khi phép gộp không phải hàm thuần trên giá trị

Mô hình đại số xem \(a\star b\) là một giá trị được xác định bởi \(a,b\). Khi triển khai, các yếu tố sau có thể thay đổi ngữ nghĩa:

- Phép gộp sửa một đối tượng đầu vào đang được dùng ở nơi khác.
- Các đoạn cùng tham chiếu một bộ đệm thay đổi được.
- Hàm dùng trạng thái bên ngoài hoặc phụ thuộc thứ tự gọi.
- Các nhánh thực thi đồng thời ghi vào cùng dữ liệu.

Ví dụ, lấy cùng một danh sách rỗng có thể sửa được làm giá trị khởi tạo cho nhiều nhánh, rồi nối bằng cách sửa danh sách đó, không còn tự tương đương với việc mỗi nhánh tạo ra một giá trị dãy độc lập.

Muốn dùng chứng minh đại số, cần bảo đảm hợp đồng giá trị được thực hiện, hoặc mở rộng mô hình để bao gồm trạng thái liên quan. Kết hợp của phép nối chuỗi toán học không tự giải quyết các tương tác do chia sẻ bộ nhớ.

## 13. Số học máy và tính kết hợp

Cộng số nguyên toán học kết hợp. Cộng dấu phẩy động có thể không kết hợp chính xác do làm tròn:

```java
double a = 1e16;
double b = -1e16;
double c = 1.0;

System.out.println((a + b) + c); // 1.0
System.out.println(a + (b + c)); // 0.0
```

Một cách gộp cân bằng và một cách gộp tuần tự có thể cho kết quả khác nhau từng bit. Nếu thuật toán cần tính tái lập hoặc một mức sai số cụ thể, yêu cầu đó phải được xét cùng cách biểu diễn và thứ tự phép toán.

Với số nguyên kiểu cố định, cần biết phép tràn được xử lý thế nào. Một phép toán báo lỗi khi vượt miền không là phép toán toàn phần trên miền đó. Phép cộng cuộn theo một số bit cố định có thể được mô hình hóa bằng cộng modulo, nhưng kết quả không còn là tổng số nguyên không giới hạn.

Ví dụ một tích trung gian bị tràn trước khi lấy dư cũng có thể phá vỡ mô hình modulo mong muốn. Kiểu dữ liệu và phép toán thực thi cần khớp với các đẳng thức đang được dùng trong chứng minh.

## 14. Thiết kế một bản tóm tắt có thể gộp

Khi đại lượng cần tính chưa có phép gộp rõ ràng, có thể dùng quy trình:

1. Xác định thông tin nào của một đoạn đủ để kết hợp với đoạn khác.
2. Định nghĩa miền các bản tóm tắt và cách tóm tắt một phần tử.
3. Suy ra công thức tóm tắt đoạn nối từ hai bản tóm tắt.
4. Tìm bản tóm tắt của đoạn rỗng và kiểm tra nó là đơn vị hai phía.
5. Chứng minh kết hợp bằng công thức hoặc bằng ý nghĩa của việc nối ba đoạn.
6. Tách bước gộp khỏi bước xuất kết quả cuối nếu cần, như tổng–số lượng rồi mới chia.

Khi chứng minh bằng ý nghĩa, cũng cần bảo đảm bản tóm tắt đủ thông tin: cùng một bản tóm tắt phải dẫn đến cùng kết quả gộp với mọi đoạn khác. Nếu còn thiếu thông tin như số lượng trong bài trung bình, công thức gộp không thể khôi phục nó từ một giá trị trung bình đơn lẻ.

### Ví dụ ngắn về tổng và độ dài

Để tính tổng một dãy, chỉ cần lưu tổng. Để tính trung bình, cần lưu thêm độ dài. Để kiểm tra chuỗi ngoặc, tổng không đủ, vì cả `()` và `)(` đều có tổng 0; cần thêm tổng tiền tố nhỏ nhất.

Mỗi trường hợp bắt đầu từ yêu cầu kết quả và suy ngược lại thông tin cần giữ trong phép gộp.

## 15. Những nhầm lẫn cần tránh

| Nhầm lẫn | Lập luận đúng |
|---|---|
| Có thể đổi ngoặc nên có thể đổi thứ tự | Đổi thứ tự cần giao hoán; nối chuỗi là phản ví dụ. |
| Giá trị khởi tạo tùy ý miễn cùng kiểu | Giá trị của đoạn rỗng phải là đơn vị nếu muốn các luật gộp monoid. |
| Trung bình hai số giao hoán nên gộp khối được | Còn cần kết hợp và đủ thông tin về kích thước khối. |
| Phép toán có kiểu hai đối số nên đã kết hợp | Kiểu hàm không chứng minh luật đại số. |
| Gộp các đoạn chồng lấn chỉ cần kết hợp | Phải xử lý việc đếm lặp, thường cần thêm lũy đẳng cho phương pháp thích hợp. |
| Một phép gộp luôn tốn \(O(1)\) | Chi phí phụ thuộc kích thước bản tóm tắt và cách biểu diễn. |
| Tổng số thực kết hợp nên mọi phép cộng `double` kết hợp | Làm tròn có thể khiến hai cách nhóm cho kết quả khác nhau. |
| Chứng minh trên giá trị bất biến áp dụng ngay cho đối tượng sửa dùng chung | Cần xét ngữ nghĩa thay đổi trạng thái và chia sẻ dữ liệu. |

## 16. Bài tập tự luyện có hướng dẫn

### Bài 1: Đổi ngoặc hay đổi thứ tự?

Với phép nối chuỗi, trong các thay đổi sau, thay đổi nào được tính kết hợp bảo đảm?

```text
("a" nối "bc") nối "d"  ->  "a" nối ("bc" nối "d")
"a" nối "bc"             ->  "bc" nối "a"
```

**Hướng dẫn:** Chỉ thay đổi thứ nhất. Nó giữ thứ tự các mảnh và chỉ đổi ngoặc. Thay đổi thứ hai cần giao hoán, nhưng phép nối không có tính chất đó nói chung.

### Bài 2: Đơn vị cho tích và maximum

Vì sao 0 không thể là đơn vị cho phép nhân số nguyên? Vì sao maximum trên số nguyên không thể dùng 0 làm đơn vị?

**Hướng dẫn:** \(a\cdot0=0\) không luôn bằng \(a\); đơn vị đúng của nhân là 1. Với maximum, \(\max(0,-3)=0\ne-3\); trên \(\mathbb Z\), không có đơn vị vì không có phần tử nhỏ nhất.

### Bài 3: Tóm tắt trung bình

Hai đoạn có bản tóm tắt \((12,3)\) và \((20,5)\). Tính bản tóm tắt của đoạn nối và trung bình cuối.

**Hướng dẫn:** Gộp thành \((32,8)\), trung bình bằng 4. Không cần biết thứ tự từng giá trị bên trong hai đoạn để tính kết quả này.

### Bài 4: Chuỗi ngoặc

Tìm tóm tắt \((s,m)\) của `(()` và `))(`, rồi gộp hai đoạn theo thứ tự đó.

**Hướng dẫn:** `(()` có tổng 1 và tiền tố nhỏ nhất 0, nên \((1,0)\). `))(` có tổng \(-1\) và tiền tố nhỏ nhất \(-2\), nên \((-1,-2)\). Gộp được:

\[
(0,\min(0,1-2))=(0,-1).
\]

Chuỗi nối có tổng 0 nhưng không hợp lệ vì có tiền tố âm.

### Bài 5: Kết hợp không xóa phần tử lặp

Với dãy \([2,5,7]\), gộp tổng của \([2,5]\) và \([5,7]\) cho kết quả gì? Vì sao không phải tổng toàn dãy?

**Hướng dẫn:** Kết quả là \(7+12=19\), trong khi tổng thật là 14. Phần tử 5 bị tính hai lần; kết hợp và giao hoán không loại lần lặp đó.

### Bài 6: Chứng minh một bản tóm tắt đơn giản

Trên các cặp \((s,c)\in\mathbb Z\times\mathbb N_0\), định nghĩa gộp bằng cộng từng thành phần. Chứng minh phép gộp kết hợp và có đơn vị \((0,0)\).

**Hướng dẫn:** Hai cách nhóm ba cặp đều cho \((s_1+s_2+s_3,c_1+c_2+c_3)\), nhờ kết hợp của cộng. Cộng \((0,0)\) ở bên nào cũng giữ nguyên hai thành phần.

### Bài 7: Chi phí gộp theo cây

Một dãy có 16 phần tử và phép gộp tốn thời gian hằng số. Cây nhị phân cân bằng cần bao nhiêu phép gộp và có bao nhiêu tầng gộp?

**Hướng dẫn:** Cần 15 phép gộp và 4 tầng gộp. Tổng công việc vẫn tuyến tính, trong khi độ sâu phụ thuộc là logarithm.

### Bài 8: Phản ví dụ cho trung bình trực tiếp

Tính hai cách nhóm của \(2\star4\star10\), với \(a\star b=(a+b)/2\).

**Hướng dẫn:** \((2\star4)\star10=6.5\), còn \(2\star(4\star10)=4.5\). Phép toán không kết hợp nên không bảo đảm kết quả độc lập cách chia khối.

Khả năng gom nhóm phép tính đến từ một hợp đồng đại số cụ thể. Kết hợp giữ kết quả khi đổi cây thực hiện, đơn vị làm các đoạn rỗng hòa nhập vào cùng quy tắc, và một bản tóm tắt đủ thông tin giúp biến yêu cầu phức tạp thành phép gộp có thể chứng minh được.