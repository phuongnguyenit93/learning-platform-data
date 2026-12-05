# Số bài toán con, kích thước bài toán con và chi phí ngoài đệ quy

Khi một thuật toán gọi đệ quy, thời gian chạy của lời gọi hiện tại gồm hai phần: thời gian giải các bài toán con và công việc được thực hiện ngay tại lời gọi hiện tại. Muốn lập hệ thức truy hồi chính xác, ta phải xác định cả **số bài toán con**, **kích thước từng bài toán con** và **chi phí ngoài đệ quy**.

Ba yếu tố này giải thích vì sao các thuật toán cùng dùng đệ quy có thể có thời gian rất khác nhau. Một lời gọi chỉ tạo một bài toán con bằng một nửa đầu vào và làm lượng việc hằng số có thể chạy trong \(\Theta(\log n)\). Một lời gọi tạo hai bài toán con bằng một nửa đầu vào và cần trộn kết quả trong thời gian tuyến tính thường chạy trong \(\Theta(n\log n)\). Nếu hai lời gọi con gần như giữ nguyên kích thước và công việc ngoài đệ quy vẫn tuyến tính, thời gian có thể tăng đến \(\Theta(n^2)\) hoặc nhanh hơn.

Bài học thuộc môn **Computer Science Algorithm Analysis**, tập trung phân tích tính đúng đắn, thời gian và bộ nhớ của thuật toán theo quy mô đầu vào. Ta sẽ xây dựng mô hình truy hồi tổng quát, đọc cây đệ quy, phân tích chi phí ở từng mức và áp dụng vào tìm kiếm nhị phân, merge sort, quicksort, Fibonacci cùng các ví dụ chia để trị.

Sau bài học, bạn có thể:

- Xác định số lời gọi con và kích thước của từng bài toán con.
- Tách chi phí tại một lời gọi thành chi phí ngoài đệ quy và chi phí của các lời gọi con.
- Viết hệ thức truy hồi từ mã giả hoặc mô tả thuật toán.
- Dùng cây đệ quy để cộng chi phí theo mức.
- Phân biệt số nút, chiều cao cây và tổng chi phí của cây đệ quy.
- Áp dụng định lý Master cho dạng truy hồi phù hợp.
- Nhận ra khi kích thước bài toán con không bằng nhau hoặc phụ thuộc dữ liệu.
- Trình bày rõ giả thiết về cách thực thi tuần tự, chi phí sao chép và trường hợp phân tích.

## 1. Ba câu hỏi trước khi viết hệ thức truy hồi

Với một lời gọi xử lý đầu vào kích thước \(n\), hãy hỏi:

**Có bao nhiêu bài toán con được tạo ra?** Một lời gọi có thể tạo một, hai, nhiều hoặc số lượng phụ thuộc \(n\) bài toán con. Số lời gọi con quyết định độ rộng của cây đệ quy.

**Mỗi bài toán con có kích thước bao nhiêu?** Hai lời gọi con không nhất thiết nhận đầu vào bằng nhau. Chúng có thể có kích thước \(n/2\), \(n/3\) và \(2n/3\), hoặc \(n-1\) và \(1\). Kích thước quyết định độ sâu và chi phí của từng nhánh.

**Lời gọi hiện tại làm gì ngoài việc gọi đệ quy?** Nó có thể kiểm tra điều kiện cơ sở, chia dữ liệu, chọn chốt, phân hoạch, sao chép, trộn kết quả hoặc cập nhật cấu trúc dữ liệu. Tổng công việc này là chi phí ngoài đệ quy.

Ba câu hỏi phải được trả lời riêng. Chỉ biết số lời gọi con mà không biết kích thước của chúng thì chưa đủ để xác định thời gian. Chỉ biết độ sâu mà không tính chi phí ngoài đệ quy cũng chưa đủ.

### Ví dụ khái quát

~~~text
function solve(input):
    if base_case(input):
        return direct_answer(input)

    parts = split(input)
    answers = []

    for each part in parts:
        answers.append(solve(part))

    return combine(answers)
~~~

Trong ví dụ này:

- Số bài toán con là số phần tử trong parts.
- Kích thước mỗi bài toán con phụ thuộc vào cách split.
- Chi phí ngoài đệ quy gồm kiểm tra trường hợp cơ sở, chia dữ liệu, tạo danh sách, điều phối lời gọi và kết hợp kết quả.
- Chi phí của các lời gọi con được cộng vào thời gian tổng nếu chúng chạy tuần tự.

## 2. Mô hình truy hồi tổng quát

Gọi \(T(n)\) là thời gian chạy của thuật toán trên đầu vào kích thước \(n\). Nếu lời gọi hiện tại tạo \(q(n)\) bài toán con có kích thước \(n_1,n_2,\ldots,n_{q(n)}\), ta có mô hình:

\[
\boxed{
T(n)=
\sum_{j=1}^{q(n)}T(n_j)+g(n)
}
\]

với các điều kiện:

\[
n_j<n
\]

cho những bài toán con nhỏ hơn, và \(g(n)\) là chi phí ngoài đệ quy của lời gọi hiện tại.

Trường hợp cơ sở thường được mô tả:

\[
T(n)=\Theta(1),\qquad n\leq n_0,
\]

trong đó \(n_0\) là một ngưỡng cố định.

### Ý nghĩa của từng thành phần

| Thành phần | Ý nghĩa |
|---|---|
| \(T(n)\) | Tổng thời gian của một lời gọi với đầu vào kích thước \(n\) |
| \(q(n)\) | Số bài toán con được tạo ra |
| \(n_j\) | Kích thước bài toán con thứ \(j\) |
| \(T(n_j)\) | Thời gian giải bài toán con thứ \(j\) |
| \(g(n)\) | Chi phí tại lời gọi hiện tại, không tính thời gian bên trong các lời gọi con |
| \(n_0\) | Ngưỡng kích thước cho trường hợp cơ sở |

Nếu số bài toán con là hằng số \(a\), và mỗi bài toán con có kích thước xấp xỉ \(n/b\), mô hình rút gọn thành:

\[
\boxed{
T(n)=aT(n/b)+g(n)
}
\]

với \(a\geq1\) và \(b>1\) là các hằng số.

Nếu các kích thước có làm tròn, chẳng hạn \(\lfloor n/2\rfloor\) và \(\lceil n/2\rceil\), ta thường có thể dùng \(n/2\) trong phân tích tiệm cận khi sai khác làm tròn không ảnh hưởng bậc tăng trưởng. Tuy nhiên, khi chứng minh chính xác hoặc xử lý kích thước rất nhỏ, cần giữ các hàm floor và ceiling.

### Vì sao dùng dấu tổng?

Nếu các lời gọi con chạy lần lượt, thời gian của chúng được cộng lại:

\[
T(n_1)+T(n_2)+\cdots+T(n_q).
\]

Không được chỉ lấy thời gian của lời gọi con lớn nhất trong mô hình tuần tự. Phép lấy cực đại phù hợp với thời gian hoàn thành lý tưởng khi các nhánh chạy đồng thời và không tính đầy đủ các chi phí điều phối; đó là mô hình song song khác.

## 3. Xác định chi phí ngoài đệ quy

Chi phí ngoài đệ quy \(g(n)\) gồm mọi công việc của lời gọi hiện tại ngoại trừ thời gian thực thi bên trong các lời gọi con.

Một số thành phần thường gặp:

- Kiểm tra điều kiện cơ sở và xử lý trực tiếp trường hợp nhỏ.
- Tính chỉ số, chọn điểm chia hoặc chọn phần tử chốt.
- Duyệt dữ liệu để phân hoạch thành các phần.
- Sao chép đầu vào hoặc tạo mảng con.
- Trộn, hợp nhất hoặc kết hợp kết quả của các bài toán con.
- Cập nhật cấu trúc dữ liệu và quản lý trạng thái.
- Chi phí gọi hàm và điều phối có thể được tính là hằng số trong mô hình thông dụng.

### Ví dụ: chi phí chia và trộn

Trong merge sort, một lời gọi chia mảng thành hai nửa rồi sắp xếp từng nửa. Việc xác định điểm giữa chỉ tốn \(\Theta(1)\). Sau khi hai nửa đã được sắp xếp, thuật toán trộn chúng bằng cách duyệt các phần tử, nên chi phí trộn là \(\Theta(n)\).

Do đó, phần ngoài đệ quy của merge sort là:

\[
g(n)=\Theta(n),
\]

không phải \(\Theta(1)\).

### Ví dụ: chi phí phân hoạch

Trong quicksort, một lời gọi chọn chốt và phân hoạch các phần tử còn lại thành vùng nhỏ hơn và lớn hơn chốt. Nếu phân hoạch quét toàn bộ đoạn hiện tại, chi phí là:

\[
g(n)=\Theta(n).
\]

Kích thước hai bài toán con phụ thuộc vị trí chốt sau phân hoạch.

### Ví dụ: sao chép dữ liệu

Giả sử một hàm tạo hai mảng con bằng cách sao chép dữ liệu từ mảng ban đầu. Nếu tổng số phần tử được sao chép là \(n\), chi phí sao chép là \(\Theta(n)\). Khi đó phải đưa chi phí này vào \(g(n)\), ngay cả khi thuật toán còn gọi đệ quy trên hai mảng con.

Nếu thuật toán chỉ truyền tham chiếu và dùng chỉ số để xác định đoạn con, chi phí chia có thể thấp hơn. Cần đọc cách cài đặt cụ thể trước khi lập truy hồi.

### Tránh đếm hai lần

Nếu \(g(n)\) đã bao gồm việc sao chép \(n\) phần tử trước khi gọi đệ quy, không được cộng lại cùng chi phí sao chép vào từng \(T(n_j)\) trừ khi các lời gọi con thực sự sao chép dữ liệu của chúng. Mỗi thao tác chỉ được tính một lần trong cây đệ quy.

## 4. Số bài toán con và kích thước bài toán con là hai đại lượng độc lập

Hai thuật toán có thể tạo cùng số bài toán con nhưng có kích thước rất khác nhau.

| Cách chia | Số bài toán con | Kích thước |
|---|---:|---|
| Chia đều thành hai phần | 2 | \(n/2,n/2\) |
| Chia không đều | 2 | \(n/3,2n/3\) |
| Tách một phần tử và phần còn lại | 2 | \(1,n-1\) |
| Chia thành \(a\) phần bằng nhau | \(a\) | Mỗi phần khoảng \(n/a\) |
| Gọi đệ quy trên mọi tiền tố ngắn hơn | Có thể là \(n\) | \(1,2,\ldots,n-1\) |

Số bài toán con quyết định số nhánh tại một nút. Kích thước bài toán con quyết định nhánh nào còn sâu và mỗi nút tốn bao nhiêu công việc.

### Ví dụ: hai lời gọi nhưng độ sâu khác nhau

Xét hai dạng:

\[
T_1(n)=2T_1(n/2)+\Theta(1)
\]

và:

\[
T_2(n)=T_2(n-1)+T_2(1)+\Theta(1).
\]

Dạng đầu tạo hai bài toán con bằng một nửa kích thước, nên chiều cao cây là \(\Theta(\log n)\).

Dạng thứ hai chỉ có một nhánh lớn kích thước \(n-1\), còn bài toán con kích thước \(1\) là trường hợp cơ sở. Đường gọi sâu nhất có chiều dài \(\Theta(n)\).

Không thể kết luận độ sâu chỉ từ việc “mỗi lời gọi tạo hai lời gọi con”.

## 5. Cây đệ quy: đếm nút và cộng chi phí theo mức

Cây đệ quy là cách biểu diễn trực quan một hệ thức truy hồi:

- Gốc là lời gọi ban đầu.
- Mỗi nút là một lời gọi đệ quy.
- Các con của nút là các bài toán con.
- Chi phí tại nút là chi phí ngoài đệ quy \(g(n_v)\).
- Lá là các lời gọi đạt trường hợp cơ sở.

Tổng thời gian được tính bằng tổng chi phí tại tất cả nút, bao gồm chi phí xử lý trường hợp cơ sở:

\[
T(n)=
\sum_{v\text{ là nút trong cây}}g(n_v)
+
\sum_{v\text{ là lá}}T(n_v).
\]

Nếu chi phí lá là hằng số và số lá là \(L(n)\), phần chi phí lá là \(\Theta(L(n))\).

### Dạng chia đều với \(a\) bài toán con

Xét:

\[
T(n)=aT(n/b)+g(n).
\]

Ở mức \(0\):

- Có \(1\) nút.
- Kích thước bài toán là \(n\).
- Chi phí ngoài đệ quy là \(g(n)\).

Ở mức \(1\):

- Có \(a\) nút.
- Mỗi nút có kích thước \(n/b\).
- Tổng chi phí là \(a\,g(n/b)\).

Ở mức \(2\):

- Có \(a^2\) nút.
- Mỗi nút có kích thước \(n/b^2\).
- Tổng chi phí là \(a^2g(n/b^2)\).

Tại mức \(k\):

- Số nút là \(a^k\).
- Kích thước mỗi bài toán là \(n/b^k\).
- Tổng chi phí ngoài đệ quy ở mức đó là:

\[
W_k=a^k g(n/b^k).
\]

Đây là công thức cốt lõi để phân tích cây đệ quy.

### Chiều cao và số lá

Cây dừng khi:

\[
\frac{n}{b^h}\leq n_0.
\]

Giải bất đẳng thức:

\[
h\geq\log_b\frac{n}{n_0}.
\]

Vì \(n_0\) là hằng số, chiều cao là:

\[
h=\Theta(\log n).
\]

Số lá xấp xỉ:

\[
a^h
=
a^{\log_b n+O(1)}
=
\Theta(n^{\log_b a}).
\]

Số lá này chỉ mô tả số lời gọi cơ sở. Tổng thời gian còn phụ thuộc chi phí ở các nút bên trong.

## 6. Phân tích tổng chi phí theo từng mức

Với:

\[
T(n)=aT(n/b)+g(n),
\]

tổng chi phí có dạng:

\[
T(n)
=
\sum_{k=0}^{h-1}
a^k g(n/b^k)
+
\Theta(a^h).
\]

Số hạng cuối biểu diễn chi phí tại các lá khi mỗi lá có chi phí hằng số.

Để giải truy hồi, ta cần so sánh:

- Chi phí tại gốc.
- Tổng chi phí của các mức ở giữa.
- Tổng chi phí tại lá.

Một trong ba phần có thể chi phối tổng.

### Trường hợp chi phí mỗi mức không đổi

Nếu \(g(n)=\Theta(n)\) và \(a=b\), thì:

\[
W_k
=
a^k\Theta(n/b^k)
=
\Theta(n).
\]

Mỗi mức có tổng chi phí tuyến tính. Có \(\Theta(\log n)\) mức, nên:

\[
T(n)=\Theta(n\log n).
\]

Đây là cấu trúc của merge sort.

### Trường hợp chi phí mức giảm dần

Nếu \(g(n)=\Theta(1)\), thì:

\[
W_k=\Theta(a^k).
\]

Chi phí mức tăng theo số nút. Khi \(a>1\), các mức gần lá có thể chi phối tổng.

Ví dụ:

\[
T(n)=2T(n/2)+\Theta(1).
\]

Mỗi mức có \(2^k\) nút, mỗi nút tốn hằng số. Tổng số nút của cây đầy đủ là \(\Theta(n)\), do đó:

\[
T(n)=\Theta(n).
\]

Mặc dù chi phí ngoài đệ quy của mỗi lời gọi là hằng số, số lời gọi vẫn tạo ra tổng thời gian tuyến tính.

### Trường hợp chi phí mức tăng dần

Nếu chi phí ngoài đệ quy là \(\Theta(n^2)\) và mỗi mức có tổng kích thước bình phương tăng theo một tỷ lệ phù hợp, mức gốc có thể chi phối. Ví dụ:

\[
T(n)=2T(n/2)+\Theta(n^2).
\]

Chi phí mức \(k\):

\[
W_k
=
2^k\Theta((n/2^k)^2)
=
\Theta(n^2/2^k).
\]

Tổng:

\[
n^2+\frac{n^2}{2}+\frac{n^2}{4}+\cdots
=\Theta(n^2).
\]

Vì vậy:

\[
T(n)=\Theta(n^2).
\]

## 7. Định lý Master cho truy hồi chia đều

Định lý Master cung cấp kết quả nhanh cho dạng:

\[
T(n)=aT(n/b)+\Theta(n^d),
\]

với \(a\geq1\), \(b>1\), \(d\geq0\) là các hằng số và trường hợp cơ sở có chi phí \(\Theta(1)\).

Đặt:

\[
p=\log_b a.
\]

So sánh số mũ \(p\) với \(d\):

| Điều kiện | Thành phần chi phối | Kết quả |
|---|---|---|
| \(p>d\) | Các lời gọi con và lá | \(T(n)=\Theta(n^p)\) |
| \(p=d\) | Tổng chi phí cân bằng qua các mức | \(T(n)=\Theta(n^d\log n)\) |
| \(p<d\) | Chi phí ngoài đệ quy ở mức trên | \(T(n)=\Theta(n^d)\) |

Bảng này áp dụng cho dạng chi phí \(\Theta(n^d)\) với các giả thiết nêu trên. Không được áp dụng máy móc cho truy hồi có kích thước con không đều, số nhánh phụ thuộc \(n\), hoặc chi phí ngoài đệ quy có dạng không nằm trong trường hợp định lý đang xét.

### Ví dụ 1: Tìm kiếm nhị phân

\[
T(n)=T(n/2)+\Theta(1).
\]

Ta có \(a=1,b=2,d=0\), nên:

\[
p=\log_2 1=0=d.
\]

Theo trường hợp thứ hai:

\[
T(n)=\Theta(\log n).
\]

### Ví dụ 2: Merge sort

\[
T(n)=2T(n/2)+\Theta(n).
\]

Ta có \(a=2,b=2,d=1\), nên:

\[
p=\log_2 2=1=d.
\]

Do đó:

\[
T(n)=\Theta(n\log n).
\]

### Ví dụ 3: Tám bài toán con, mỗi bài bằng một nửa

\[
T(n)=8T(n/2)+\Theta(n^2).
\]

Ở đây \(a=8,b=2,d=2\), nên:

\[
p=\log_2 8=3>d.
\]

Chi phí các lời gọi con và lá chi phối:

\[
T(n)=\Theta(n^3).
\]

### Ví dụ 4: Chi phí ngoài đệ quy bậc hai

\[
T(n)=2T(n/2)+\Theta(n^2).
\]

Ta có \(p=1<2=d\), nên:

\[
T(n)=\Theta(n^2).
\]

## 8. Ví dụ đầy đủ: tìm kiếm nhị phân

Tìm kiếm nhị phân hoạt động trên mảng đã sắp xếp. Mỗi bước so sánh phần tử giữa với giá trị cần tìm và chỉ tiếp tục trong tối đa một nửa mảng.

~~~text
function binary_search(A, left, right, target):
    if left > right:
        return NOT_FOUND

    mid = floor((left + right) / 2)

    if A[mid] == target:
        return mid
    if target < A[mid]:
        return binary_search(A, left, mid - 1, target)
    return binary_search(A, mid + 1, right, target)
~~~

### Số bài toán con

Mỗi lời gọi tạo tối đa một lời gọi đệ quy tiếp theo. Không có hai nhánh cùng được gọi trong một lần thực thi, vì thuật toán chỉ chọn một nửa dựa trên kết quả so sánh.

Vì vậy:

\[
a=1.
\]

### Kích thước bài toán con

Đoạn tìm kiếm có độ dài tối đa bằng một nửa đoạn trước:

\[
n_1\leq\lceil n/2\rceil.
\]

### Chi phí ngoài đệ quy

Mỗi lời gọi chỉ tính chỉ số giữa và thực hiện một số phép so sánh, nên:

\[
g(n)=\Theta(1).
\]

Hệ thức truy hồi:

\[
T(n)=T(\lceil n/2\rceil)+\Theta(1),
\qquad T(1)=\Theta(1).
\]

Sau \(k\) lượt, kích thước không vượt quá \(n/2^k\). Để đạt trường hợp cơ sở, cần \(k=\Theta(\log n)\). Mỗi mức tốn hằng số, do đó:

\[
\boxed{T(n)=\Theta(\log n).}
\]

Ví dụ này cho thấy số bài toán con chỉ là một, nhưng số mức vẫn tăng theo logarit vì kích thước giảm theo tỷ lệ.

## 9. Ví dụ đầy đủ: merge sort

Merge sort chia mảng thành hai nửa, sắp xếp từng nửa rồi trộn hai kết quả.

~~~text
function merge_sort(A):
    if size(A) <= 1:
        return A

    split A into left and right
    sorted_left = merge_sort(left)
    sorted_right = merge_sort(right)

    return merge(sorted_left, sorted_right)
~~~

### Số bài toán con

Mỗi lời gọi không ở trường hợp cơ sở tạo hai lời gọi:

\[
a=2.
\]

### Kích thước bài toán con

Hai nửa có kích thước gần bằng nhau:

\[
n_1=\lfloor n/2\rfloor,\qquad
n_2=\lceil n/2\rceil.
\]

### Chi phí ngoài đệ quy

Việc chia đoạn có thể thực hiện trong thời gian hằng số nếu chỉ truyền chỉ số. Bước trộn phải xem xét tổng cộng \(n\) phần tử và tốn \(\Theta(n)\). Vì vậy:

\[
g(n)=\Theta(n).
\]

Hệ thức truy hồi:

\[
T(n)=
T(\lfloor n/2\rfloor)
+
T(\lceil n/2\rceil)
+
\Theta(n).
\]

Bỏ qua sai khác làm tròn trong phân tích bậc:

\[
T(n)=2T(n/2)+\Theta(n).
\]

Ở mỗi mức của cây, tổng kích thước các đoạn là \(n\), nên tổng chi phí trộn ở mức đó là \(\Theta(n)\). Cây có \(\Theta(\log n)\) mức. Vì vậy:

\[
\boxed{T(n)=\Theta(n\log n).}
\]

### Bộ nhớ không được suy ra chỉ từ truy hồi thời gian

Merge sort còn cần vùng nhớ để lưu kết quả trộn. Nếu dùng mảng phụ tổng cộng \(n\) phần tử, bộ nhớ phụ là \(\Theta(n)\). Độ sâu lời gọi là \(\Theta(\log n)\), nên ngăn xếp đệ quy thêm \(\Theta(\log n)\) nếu mỗi khung có kích thước hằng số.

Tổng bộ nhớ phụ thường là \(\Theta(n)\), bị chi phối bởi mảng trộn. Truy hồi thời gian không tự động cho biết truy hồi bộ nhớ.

## 10. Ví dụ đầy đủ: quicksort và kích thước phân hoạch

Quicksort chọn một chốt, phân hoạch phần tử thành các vùng nhỏ hơn và lớn hơn chốt, rồi gọi đệ quy trên các vùng.

Chi phí phân hoạch thường là:

\[
g(n)=\Theta(n).
\]

Điểm quyết định là kích thước hai bài toán con.

### Phân hoạch cân bằng

Nếu chốt chia mảng thành hai phần có kích thước gần \(n/2\), ta có:

\[
T(n)=2T(n/2)+\Theta(n).
\]

Suy ra:

\[
T(n)=\Theta(n\log n).
\]

### Phân hoạch lệch tối đa

Nếu chốt luôn là phần tử nhỏ nhất hoặc lớn nhất, một phần có kích thước \(0\), phần còn lại có kích thước \(n-1\):

\[
T(n)=T(n-1)+T(0)+\Theta(n).
\]

Vì \(T(0)=\Theta(1)\), có thể viết:

\[
T(n)=T(n-1)+\Theta(n).
\]

Khai triển:

\[
\begin{aligned}
T(n)
&=\Theta(n)+\Theta(n-1)+\cdots+\Theta(1)\\
&=\Theta(n^2).
\end{aligned}
\]

Số bài toán con ở mỗi lời gọi vẫn là tối đa hai, nhưng kích thước không cân bằng làm cây đệ quy có chiều cao tuyến tính. Đây là lý do quicksort có trường hợp xấu nhất bậc hai.

### Phân hoạch ngẫu nhiên

Nếu chốt được chọn ngẫu nhiên, kích thước phân hoạch là biến ngẫu nhiên. Phân tích thời gian kỳ vọng phải lấy kỳ vọng trên vị trí chốt và kích thước hai bài toán con:

\[
\mathbb{E}[T(n)]
=
\frac1n\sum_{k=0}^{n-1}
\left(
\mathbb{E}[T(k)]
+
\mathbb{E}[T(n-1-k)]
\right)
+\Theta(n).
\]

Kết quả kỳ vọng là \(\Theta(n\log n)\) với cách chọn chốt ngẫu nhiên đều và các khóa phân biệt. Đây là một truy hồi kỳ vọng, khác với truy hồi trường hợp xấu nhất.

## 11. Ví dụ: Fibonacci và số lời gọi con

Xét thuật toán đệ quy ngây thơ:

~~~text
function fib(n):
    if n <= 1:
        return n
    return fib(n - 1) + fib(n - 2)
~~~

Mỗi lời gọi không ở trường hợp cơ sở tạo hai bài toán con có kích thước \(n-1\) và \(n-2\). Chi phí ngoài đệ quy là \(\Theta(1)\), chủ yếu gồm kiểm tra điều kiện và cộng hai kết quả.

Số lời gọi \(C(n)\) thỏa:

\[
C(n)=C(n-1)+C(n-2)+\Theta(1).
\]

Số lời gọi tăng theo hàm mũ, cụ thể cùng bậc với số Fibonacci:

\[
C(n)=\Theta(\varphi^n),
\qquad
\varphi=\frac{1+\sqrt5}{2}.
\]

Ví dụ này cho thấy số bài toán con và kích thước của chúng cùng quyết định tổng số nút trong cây. Hai lời gọi con có kích thước chỉ giảm một hoặc hai đơn vị nên cây vẫn phát triển rất lớn.

Nếu dùng ghi nhớ (memoization), mỗi giá trị fib(k) chỉ được tính một lần. Khi đó, số trạng thái khác nhau là \(n+1\), mỗi trạng thái có tối đa hai cạnh phụ thuộc. Thời gian giảm còn \(\Theta(n)\), bộ nhớ lưu kết quả là \(\Theta(n)\), ngoài độ sâu ngăn xếp \(\Theta(n)\) của cách cài đặt đệ quy.

## 12. Bài toán con không bằng nhau

Không phải mọi thuật toán đều chia đầu vào thành các phần bằng nhau. Một truy hồi tổng quát hơn là:

\[
T(n)=T(\alpha n)+T((1-\alpha)n)+g(n)
\]

với \(0<\alpha<1\) cố định, hoặc có làm tròn số nguyên phù hợp.

Nếu \(g(n)=\Theta(n)\), hai bài toán con tạo thành một phân hoạch đầy đủ và kích thước giảm theo tỷ lệ cố định, tổng thời gian thường có bậc \(\Theta(n\log n)\). Tuy nhiên, cần kiểm tra điều kiện và cấu trúc cụ thể trước khi áp dụng kết luận.

Một ví dụ lệch rõ rệt hơn là:

\[
T(n)=T(n-1)+T(1)+\Theta(n).
\]

Nhánh lớn chỉ giảm một đơn vị, dẫn đến:

\[
T(n)=\Theta(n^2).
\]

### Kích thước có thể phụ thuộc dữ liệu

Trong quicksort, kích thước hai vùng sau phân hoạch phụ thuộc vị trí chốt. Với một đầu vào, kích thước có thể cân bằng; với đầu vào khác, có thể rất lệch.

Khi kích thước phụ thuộc dữ liệu, ta thường cần phân tích:

- Trường hợp tốt nhất.
- Trường hợp xấu nhất.
- Trung bình theo phân phối đầu vào.
- Kỳ vọng theo lựa chọn ngẫu nhiên của thuật toán.

Không nên thay kích thước con bằng \(n/2\) nếu thuật toán không bảo đảm chia đôi.

### Truy hồi với nhiều tham số

Nếu một thuật toán xử lý đồ thị, kích thước bài toán con có thể phụ thuộc số đỉnh \(V\) và số cạnh \(E\). Khi đó, truy hồi có thể cần dạng:

\[
T(V,E)
=
\sum_j T(V_j,E_j)+g(V,E).
\]

Giữ cả hai tham số cho đến khi có quan hệ cụ thể giữa \(V\) và \(E\). Không tự giả định đồ thị thưa hoặc dày nếu đề bài chưa quy định.

## 13. Khi có nhiều lời gọi con nhưng chỉ một nhánh được thực hiện

Một số thuật toán viết nhiều nhánh điều kiện nhưng mỗi lần chạy chỉ đi theo một nhánh.

Ví dụ:

~~~text
function search(A, target):
    if base_case(A):
        return answer

    if target < pivot(A):
        return search(left_part(A), target)
    else:
        return search(right_part(A), target)
~~~

Mặc dù mã có hai nhánh đệ quy tiềm năng, mỗi lần thực thi chỉ gọi một trong hai. Hệ thức thời gian cho một lần chạy là:

\[
T(n)=T(n_j)+g(n)
\]

với \(n_j\) là kích thước nhánh được chọn theo dữ liệu.

Không được viết \(2T(n/2)+g(n)\) chỉ vì mã có hai câu lệnh gọi đệ quy ở hai nhánh loại trừ lẫn nhau. Số lời gọi thực sự được thực hiện trong một lần chạy mới quyết định tổng thời gian.

Ngược lại, nếu mã gọi cả hai hàm con rồi mới kết hợp kết quả, cả hai chi phí đều phải được cộng trong mô hình tuần tự.

## 14. Cây đệ quy và ghi nhớ kết quả

Một cây đệ quy thông thường có thể chứa nhiều nút biểu diễn cùng một bài toán con. Điều này xảy ra khi các lời gọi con chồng lặp.

Fibonacci là ví dụ: fib(n-2) có thể được tính lại trong nhiều nhánh. Cây biểu diễn tất cả lần gọi, kể cả các phép tính lặp lại.

Với memoization, kết quả của một trạng thái được lưu lại. Khi trạng thái đó xuất hiện lần nữa, thuật toán dùng kết quả đã lưu thay vì giải lại. Cấu trúc tính toán lúc này gần với một đồ thị có hướng không chu trình (DAG) hơn là một cây đầy đủ.

Khi phân tích có memoization, cần đếm:

1. Số trạng thái khác nhau có thể xuất hiện.
2. Chi phí xử lý một trạng thái lần đầu.
3. Số lần tra cứu kết quả đã lưu.
4. Bộ nhớ dùng để lưu các trạng thái và kết quả.

Ví dụ Fibonacci có \(n+1\) trạng thái từ \(0\) đến \(n\). Mỗi trạng thái được tính một lần và có tối đa hai phụ thuộc, nên thời gian là \(\Theta(n)\) và bộ nhớ bảng là \(\Theta(n)\).

Không thể dùng số nút của cây đệ quy ngây thơ để phân tích phiên bản có memoization, vì hai phiên bản có cơ chế xử lý trạng thái lặp khác nhau.

## 15. Phân biệt thời gian tuần tự và thời gian song song

Các truy hồi dạng:

\[
T(n)=\sum_jT(n_j)+g(n)
\]

mặc định các lời gọi con chạy tuần tự hoặc đo tổng công việc. Nếu các bài toán con chạy song song đồng thời, thời gian hoàn thành không nhất thiết là tổng thời gian của chúng.

Trong mô hình song song lý tưởng, nếu tất cả lời gọi con có thể chạy cùng lúc và không có chi phí giao tiếp, thời gian đường găng có dạng:

\[
T_{\mathrm{parallel}}(n)
=
\max_j T_{\mathrm{parallel}}(n_j)
+
g_{\mathrm{parallel}}(n).
\]

Tổng công việc (work) vẫn gần với tổng thời gian của tất cả lời gọi con:

\[
W(n)=\sum_jW(n_j)+g_W(n).
\]

Thực tế còn có chi phí tạo tác vụ, đồng bộ, truyền dữ liệu và giới hạn số bộ xử lý. Vì vậy, không được dùng phép lấy cực đại để thay cho truy hồi tuần tự nếu thuật toán không thực sự chạy song song.

### Ví dụ: merge sort song song

Hai nửa có thể được sắp xếp đồng thời. Tổng công việc vẫn thỏa:

\[
W(n)=2W(n/2)+\Theta(n)=\Theta(n\log n).
\]

Nếu trộn được thực hiện tuần tự với chi phí \(\Theta(n)\), đường găng có dạng:

\[
S(n)=S(n/2)+\Theta(n)=\Theta(n).
\]

Thời gian thực tế trên \(p\) bộ xử lý bị giới hạn bởi cả tổng công việc và đường găng, đồng thời chịu chi phí điều phối. Đây là mô hình khác với thời gian tuần tự của merge sort.

## 16. Những lỗi thường gặp khi lập truy hồi

**Chỉ đếm số lời gọi con.** Hai bài toán con kích thước \(n/2,n/2\) khác rất nhiều với \(n-1,1\). Phải ghi cả số lượng lẫn kích thước.

**Bỏ qua chi phí ngoài đệ quy.** Merge sort không chỉ gọi hai bài toán con; nó còn phải trộn kết quả trong \(\Theta(n)\).

**Tính chi phí lời gọi con hai lần.** Nếu \(T(n_j)\) đã bao gồm mọi công việc bên trong lời gọi con, không cộng lại các thao tác đó vào \(g(n)\) của cha.

**Cộng các nhánh loại trừ lẫn nhau.** Nếu chỉ một nhánh được thực hiện, truy hồi của một lần chạy chỉ chứa lời gọi đó. Nếu tất cả lời gọi con đều được thực hiện tuần tự, mới cộng tất cả.

**Dùng phép lấy cực đại cho thuật toán tuần tự.** Thời gian tuần tự phải cộng thời gian của các lời gọi con. Phép lấy cực đại phù hợp với mô hình song song khi các nhánh chạy đồng thời.

**Giả định chia đều mà không có bảo đảm.** Quicksort có thể chia cân bằng hoặc lệch tối đa. Cần phân tích theo điều kiện phân hoạch thực tế.

**Nhầm chiều cao cây với số nút.** Chiều cao cho biết số lời gọi lồng nhau sâu nhất; tổng số nút cho biết số lời gọi được thực hiện. Hai đại lượng có thể có bậc khác nhau.

**Bỏ qua lời gọi lặp.** Cây đệ quy có thể tính cùng một trạng thái nhiều lần. Nếu có memoization, phải đếm trạng thái khác nhau thay vì giữ nguyên số nút của cây cũ.

**Áp dụng định lý Master ngoài phạm vi.** Định lý Master chuẩn giả định số nhánh và tỷ lệ giảm kích thước cố định cùng dạng chi phí ngoài đệ quy phù hợp. Truy hồi không đều hoặc phụ thuộc dữ liệu cần phương pháp khác.

## 17. Quy trình lập và giải hệ thức truy hồi

Khi phân tích một thuật toán đệ quy, hãy thực hiện theo thứ tự:

1. **Xác định kích thước đầu vào:** \(n\), hoặc nhiều tham số như \(V,E\).
2. **Tìm trường hợp cơ sở:** xác định ngưỡng và chi phí khi không còn gọi đệ quy.
3. **Đếm số lời gọi con thực sự được thực hiện:** phân biệt các nhánh đồng thời trong mã với các nhánh loại trừ lẫn nhau.
4. **Đo kích thước từng lời gọi con:** ghi \(n_1,\ldots,n_q\), không tự giả định bằng nhau.
5. **Tách chi phí ngoài đệ quy:** tính chia, phân hoạch, sao chép, trộn và thao tác quản lý.
6. **Viết truy hồi:** dùng tổng các lời gọi con cho thực thi tuần tự.
7. **Chọn phương pháp giải:** khai triển, cây đệ quy, định lý Master hoặc một kỹ thuật phù hợp khác.
8. **Kiểm tra kết quả:** so sánh với số mức, số nút và chi phí tại từng mức.
9. **Nêu trường hợp phân tích:** tốt nhất, xấu nhất, trung bình hoặc kỳ vọng.
10. **Tách thời gian và bộ nhớ:** lập mô hình riêng nếu kích thước khung hoặc dữ liệu tạm đáng kể.

### Mẫu trình bày

~~~text
Gọi T(n) là thời gian chạy trên đầu vào kích thước n.

Một lời gọi:
- Tạo q bài toán con.
- Kích thước các bài toán con là n1, n2, ..., nq.
- Chi phí ngoài đệ quy là g(n).

Do các lời gọi con chạy tuần tự:
    T(n) = T(n1) + ... + T(nq) + g(n)

Trường hợp cơ sở:
    T(n) = Theta(1), khi n <= n0.

Giải truy hồi và nêu rõ giả thiết để suy ra bậc tiệm cận.
~~~

## 18. Bài tập tự kiểm tra

### Bài 1 — Xác định ba thành phần

Một thuật toán chia đầu vào thành bốn phần bằng nhau, giải đệ quy từng phần rồi duyệt toàn bộ đầu vào một lần để kết hợp kết quả. Hãy xác định số bài toán con, kích thước mỗi bài toán con và chi phí ngoài đệ quy.

**Đáp án:** Có \(4\) bài toán con, mỗi phần có kích thước xấp xỉ \(n/4\), chi phí ngoài đệ quy là \(\Theta(n)\). Truy hồi: \(T(n)=4T(n/4)+\Theta(n)\).

### Bài 2 — Tìm kiếm nhị phân

Một lời gọi chỉ tiếp tục trên một nửa đầu vào và thực hiện số phép so sánh hằng số. Hãy lập truy hồi và giải.

**Đáp án:** \(T(n)=T(n/2)+\Theta(1)\), nên \(T(n)=\Theta(\log n)\).

### Bài 3 — Merge sort

Một lời gọi tạo hai bài toán con kích thước \(n/2\), sau đó trộn trong thời gian tuyến tính. Hãy lập truy hồi và giải.

**Đáp án:** \(T(n)=2T(n/2)+\Theta(n)\), nên \(T(n)=\Theta(n\log n)\).

### Bài 4 — Quicksort lệch

Giả sử mỗi lần phân hoạch tạo một bài toán con kích thước \(n-1\), một bài toán con rỗng và chi phí phân hoạch \(\Theta(n)\). Hãy giải truy hồi.

**Đáp án:**

\[
T(n)=T(n-1)+\Theta(n)=\Theta(n^2).
\]

### Bài 5 — Chi phí ngoài đệ quy chi phối

Giải:

\[
T(n)=2T(n/2)+\Theta(n^2).
\]

**Gợi ý:** Mỗi mức có chi phí \(\Theta(n^2/2^k)\). Tổng các mức là một cấp số nhân giảm, nên mức trên cùng chi phối.

**Đáp án:** \(T(n)=\Theta(n^2)\).

### Bài 6 — Số lời gọi và độ sâu

Fibonacci đệ quy gọi fib(n-1) và fib(n-2) theo thứ tự. Vì sao số lời gọi là hàm mũ nhưng độ sâu chỉ là tuyến tính?

**Đáp án:** Tổng số nút trong cây tăng theo số Fibonacci; đường đi sâu nhất giảm chỉ một đơn vị mỗi mức, nên có \(\Theta(n)\) mức.

### Bài 7 — Memoization

Fibonacci dùng bảng ghi nhớ để mỗi trạng thái fib(k) chỉ tính một lần. Hãy xác định số trạng thái, thời gian và bộ nhớ bảng.

**Đáp án:** Có \(n+1\) trạng thái; mỗi trạng thái làm công việc hằng số và có tối đa hai phụ thuộc, nên thời gian \(\Theta(n)\), bộ nhớ bảng \(\Theta(n)\).

### Bài 8 — Định lý Master

Giải ba truy hồi sau:

\[
\begin{aligned}
T_1(n)&=3T_1(n/2)+\Theta(n),\\
T_2(n)&=4T_2(n/2)+\Theta(n^2),\\
T_3(n)&=2T_3(n/2)+\Theta(n^2).
\end{aligned}
\]

**Đáp án:**

- \(T_1(n)=\Theta(n^{\log_2 3})\), vì \(\log_2 3>1\).
- \(T_2(n)=\Theta(n^2\log n)\), vì \(\log_2 4=2\).
- \(T_3(n)=\Theta(n^2)\), vì \(\log_2 2=1<2\).

### Bài 9 — Nhánh loại trừ lẫn nhau

Một hàm có hai câu lệnh return đệ quy trong hai nhánh if/else, nhưng mỗi lần chạy chỉ thực hiện một nhánh. Có được cộng cả hai thời gian lời gọi con trong truy hồi của một lần chạy không?

**Đáp án:** Không. Cần dùng kích thước của nhánh thực sự được chọn. Nếu muốn phân tích xấu nhất, lấy chi phí lớn nhất trong các nhánh có thể xảy ra theo đầu vào.

## 19. Tiêu chí hoàn thành bài học

Bạn đã nắm được cách lập hệ thức truy hồi từ số bài toán con, kích thước bài toán con và chi phí ngoài đệ quy khi có thể:

- Xác định chính xác số lời gọi con được thực hiện trong một lần chạy.
- Ghi kích thước từng bài toán con, kể cả khi chúng không bằng nhau.
- Phân biệt công việc tại lời gọi hiện tại với thời gian của các lời gọi con.
- Đưa chi phí phân hoạch, sao chép, trộn và kết hợp vào \(g(n)\).
- Viết truy hồi tổng quát \(T(n)=\sum_jT(n_j)+g(n)\).
- Dùng cây đệ quy để đếm số nút, số mức và tổng chi phí từng mức.
- Áp dụng định lý Master cho dạng chia đều với giả thiết phù hợp.
- Phân tích truy hồi lệch như \(T(n)=T(n-1)+\Theta(n)\).
- Phân biệt số lời gọi, độ sâu và số trạng thái khác nhau khi có memoization.
- Tách mô hình tuần tự khỏi mô hình song song.
- Nêu rõ trường hợp tốt nhất, xấu nhất, trung bình hoặc kỳ vọng đang được phân tích.

Một hệ thức truy hồi tốt phải phản ánh đúng cấu trúc thực thi của thuật toán. Số bài toán con cho biết mỗi lời gọi phân nhánh ra sao; kích thước bài toán con quyết định độ sâu và dạng cây; chi phí ngoài đệ quy cho biết mỗi nút đóng góp bao nhiêu công việc. Khi kết hợp cả ba yếu tố, ta có thể xây dựng mô hình thời gian có căn cứ và chọn phương pháp giải truy hồi phù hợp thay vì chỉ nhìn số lời gọi trong mã nguồn.
