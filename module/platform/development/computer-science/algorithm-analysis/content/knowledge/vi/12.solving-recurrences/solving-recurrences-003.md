# Cây đệ quy: chi phí tại nút, tại mức và toàn cây

Khi một thuật toán gọi lại chính nó trên các bài toán con, thời gian chạy thường được mô tả bằng một hệ thức truy hồi. Cây đệ quy biến hệ thức đó thành một hình ảnh dễ đếm: mỗi nút đại diện cho một lời gọi, các nút con đại diện cho những lời gọi được sinh ra, còn chi phí tại nút là phần công việc thực hiện ngoài các lời gọi đệ quy.

Để giải một truy hồi bằng cây đệ quy, ta cần trả lời ba câu hỏi: có bao nhiêu nút ở mỗi mức, mỗi nút xử lý một bài toán có kích thước bao nhiêu, và mỗi nút tự thực hiện bao nhiêu công việc. Cộng chi phí của tất cả nút sẽ cho tổng thời gian chạy.

Trong module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**, phương pháp này giúp phân tích các thuật toán chia để trị như Merge Sort, đồng thời giải thích vì sao có truy hồi tăng tuyến tính, \(n\log n\) hoặc theo lũy thừa. Cây đệ quy cũng cho thấy phần công việc nào chi phối tổng chi phí: mức gốc, các mức giữa hay các lá.

## 1. Cây đệ quy biểu diễn điều gì?

Xét một thuật toán có hệ thức truy hồi:

\[
T(n)=2T(n/2)+cn
\]

với \(T(1)=d\), trong đó \(c,d\) là các hằng số dương.

Hệ thức nói rằng để xử lý đầu vào kích thước \(n\), thuật toán:

- Thực hiện công việc ngoài đệ quy có chi phí \(cn\).
- Gọi đệ quy hai lần, mỗi lần xử lý bài toán kích thước \(n/2\).

Ta biểu diễn lời gọi ban đầu bằng nút gốc. Hai lời gọi kích thước \(n/2\) là hai nút con. Mỗi nút con tiếp tục sinh hai nút kích thước \(n/4\), cho đến khi kích thước đạt điều kiện dừng.

~~~text
                         n
                    /         \
                  n/2         n/2
                 /  \         /  \
               n/4  n/4     n/4  n/4
               ...  ...      ...  ...
~~~

Mỗi nút mang hai thông tin:

1. **Kích thước bài toán con** mà lời gọi đó xử lý.
2. **Chi phí tại nút** để thực hiện công việc riêng của lời gọi, không tính thời gian của các lời gọi con.

Tổng thời gian là tổng chi phí tại mọi nút, bao gồm cả các lá:

\[
T(n)=\sum_{v\in\text{các nút của cây}} \text{cost}(v)
\]

Cây đệ quy là một cách tổ chức phép cộng này. Nó không thay đổi thuật toán hay hệ thức truy hồi; nó giúp ta nhìn rõ cấu trúc của tổng.

## 2. Phân biệt chi phí tại nút, chi phí tại mức và tổng chi phí

Ba đại lượng cần được tách riêng:

- **Chi phí tại nút:** phần việc riêng của một lời gọi, chẳng hạn chia mảng, kết hợp kết quả hoặc kiểm tra điều kiện.
- **Chi phí tại mức:** tổng chi phí của tất cả nút nằm ở cùng độ sâu trong cây.
- **Tổng chi phí toàn cây:** tổng chi phí tại tất cả các mức, kể cả mức lá.

Nếu mức \(i\) có \(N_i\) nút và mỗi nút có chi phí \(C_i\) như nhau, thì:

\[
W_i=N_iC_i
\]

Tổng thời gian là:

\[
T(n)=\sum_{i=0}^{h}W_i
\]

trong đó \(h\) là độ sâu của mức lá. Nếu chi phí các nút trong cùng một mức khác nhau, ta cộng chi phí riêng của từng nút thay vì nhân một giá trị đại diện.

### Một ví dụ nhỏ

Giả sử cây có:

- Mức 0: 1 nút, chi phí 8.
- Mức 1: 2 nút, mỗi nút chi phí 4.
- Mức 2: 4 nút, mỗi nút chi phí 2.
- Mức 3: 8 lá, mỗi lá chi phí 1.

Chi phí từng mức là:

| Mức | Số nút | Chi phí mỗi nút | Chi phí mức |
|---:|---:|---:|---:|
| 0 | 1 | 8 | 8 |
| 1 | 2 | 4 | 8 |
| 2 | 4 | 2 | 8 |
| 3 | 8 | 1 | 8 |

Tổng chi phí là \(8+8+8+8=32\). Nếu chỉ nhìn chi phí tại một nút, ta sẽ bỏ qua số lượng nút tăng theo từng mức.

## 3. Cách dựng cây cho truy hồi chia đều

Một dạng truy hồi thường gặp là:

\[
T(n)=aT(n/b)+f(n)
\]

với \(a\geq 1\), \(b>1\), và điều kiện dừng tại kích thước không vượt quá một hằng số.

Ý nghĩa:

- Mỗi nút sinh ra \(a\) lời gọi con.
- Mỗi lời gọi con có kích thước xấp xỉ \(n/b\).
- \(f(n)\) là chi phí riêng tại nút kích thước \(n\), không bao gồm các lời gọi con.

Nếu bỏ qua sai khác do làm tròn, ta có thể xác định các đại lượng theo mức.

### Số nút ở mức \(i\)

Mức gốc có một nút. Mỗi nút sinh \(a\) nút con, nên:

\[
N_i=a^i
\]

### Kích thước bài toán tại mức \(i\)

Mỗi lần xuống một mức, kích thước giảm theo hệ số \(b\):

\[
n_i=\frac{n}{b^i}
\]

### Chi phí tại một nút ở mức \(i\)

Chi phí riêng của một nút ở mức đó là:

\[
C_i=f\left(\frac{n}{b^i}\right)
\]

### Tổng chi phí của mức \(i\)

Nhân số nút với chi phí mỗi nút:

\[
W_i=a^i f\left(\frac{n}{b^i}\right)
\]

Đây là công thức trọng tâm của cây đệ quy: **chi phí mức bằng số nút ở mức nhân với chi phí tại mỗi nút**.

## 4. Chiều cao và số lá

Cây dừng khi kích thước bài toán con giảm đến một ngưỡng hằng số \(n_0\). Ở mức \(h\), kích thước xấp xỉ:

\[
\frac{n}{b^h}\leq n_0
\]

Suy ra:

\[
h=\Theta(\log_b n)
\]

Nếu \(n=b^h\) và điều kiện dừng là kích thước 1, ta có chính xác \(h=\log_b n\) mức phân rã trước lá.

Với cây đầy đủ có \(a\) con ở mỗi nút trong, số lá là:

\[
N_{\mathrm{leaf}}=a^h
\]

Do \(h\approx\log_b n\):

\[
a^h=a^{\log_b n}=n^{\log_b a}
\]

Nếu mỗi lá có chi phí hằng số, tổng chi phí tại các lá là:

\[
W_{\mathrm{leaf}}=\Theta(n^{\log_b a})
\]

Số lá có thể chi phối tổng thời gian, nhưng không phải lúc nào cũng vậy. Cần so sánh chi phí ở các mức bên trong với chi phí lá.

## 5. Tổng quát hóa tổng chi phí toàn cây

Với truy hồi \(T(n)=aT(n/b)+f(n)\), nếu chiều cao là \(h\), ta có thể viết:

\[
T(n)=\sum_{i=0}^{h-1}a^i f(n/b^i)+\Theta(a^h)
\]

Số hạng cuối là tổng chi phí lá khi mỗi lá có chi phí hằng số. Nếu điều kiện cơ sở có chi phí khác hằng số hoặc kích thước lá thay đổi, cần thay số hạng này bằng tổng chi phí lá thực tế.

Công thức cho thấy ba phần:

1. Mức gốc có một nút và chi phí \(f(n)\).
2. Các mức giữa có số nút tăng theo \(a^i\), trong khi kích thước mỗi bài toán con giảm theo \(b^i\).
3. Mức lá có khoảng \(n^{\log_b a}\) nút.

Không nên chỉ tính chi phí của nút gốc hoặc chỉ đếm số lá. Tổng thời gian phụ thuộc vào tất cả các mức.

## 6. Ví dụ 1: \(T(n)=2T(n/2)+\Theta(n)\)

Đây là dạng truy hồi của Merge Sort. Ở mỗi lời gọi:

- Thuật toán chia đầu vào thành hai nửa.
- Giải quyết hai bài toán con.
- Trộn hai kết quả đã sắp xếp trong thời gian tuyến tính theo kích thước bài toán hiện tại.

Ta có \(a=2\), \(b=2\), \(f(n)=\Theta(n)\).

Ở mức \(i\):

- Số nút: \(2^i\).
- Kích thước mỗi bài toán: \(n/2^i\).
- Chi phí mỗi nút: \(\Theta(n/2^i)\).

Vì vậy, chi phí mức là:

\[
W_i=2^i\cdot\Theta(n/2^i)=\Theta(n)
\]

Mỗi mức có tổng chi phí tuyến tính theo \(n\), dù số nút tăng và chi phí mỗi nút giảm.

Chiều cao cây:

\[
h=\log_2 n
\]

Có \(\Theta(\log n)\) mức phân rã, mỗi mức tốn \(\Theta(n)\). Các lá có tổng chi phí \(\Theta(n)\), nên:

\[
T(n)=\Theta(n\log n)
\]

### Bảng chi phí theo mức

| Mức \(i\) | Số nút | Kích thước mỗi nút | Chi phí mỗi nút | Tổng chi phí mức |
|---:|---:|---:|---:|---:|
| 0 | 1 | \(n\) | \(\Theta(n)\) | \(\Theta(n)\) |
| 1 | 2 | \(n/2\) | \(\Theta(n/2)\) | \(\Theta(n)\) |
| 2 | 4 | \(n/4\) | \(\Theta(n/4)\) | \(\Theta(n)\) |
| \(i\) | \(2^i\) | \(n/2^i\) | \(\Theta(n/2^i)\) | \(\Theta(n)\) |
| \(\log_2 n\) | \(n\) | 1 | \(\Theta(1)\) | \(\Theta(n)\) |

### Mã giả thể hiện cấu trúc

~~~python
def merge_sort(values):
    if len(values) <= 1:
        return values

    middle = len(values) // 2
    left = merge_sort(values[:middle])
    right = merge_sort(values[middle:])

    return merge(left, right)
~~~

Phép chia và trộn tại mỗi nút có chi phí tuyến tính theo kích thước mảng của nút đó. Cây có nhiều mức, và tổng công việc ở mỗi mức có cùng bậc \(\Theta(n)\).

Đoạn mã dùng phép cắt danh sách để minh họa cấu trúc đệ quy; trong Python, thao tác cắt tạo danh sách mới và có chi phí tỷ lệ với số phần tử được sao chép. Chi phí này vẫn nằm trong phần công việc tuyến tính tại mỗi nút. Hàm **merge** được xem là thao tác phụ trợ trộn hai danh sách trong thời gian tuyến tính theo tổng độ dài.

## 7. Ví dụ 2: \(T(n)=2T(n/2)+\Theta(1)\)

Lần này mỗi nút chỉ thực hiện một lượng công việc hằng số ngoài hai lời gọi con.

Ở mức \(i\):

- Có \(2^i\) nút.
- Mỗi nút tốn \(\Theta(1)\).
- Tổng chi phí mức là \(\Theta(2^i)\).

Chi phí mức tăng dần:

\[
1,2,4,8,\ldots,2^h
\]

Với \(h=\log_2 n\), số nút lá là \(2^h=n\). Tổng chi phí là cấp số nhân:

\[
T(n)=\Theta(1+2+4+\cdots+n)
\]

\[
T(n)=\Theta(n)
\]

Ở truy hồi này, các mức gần lá tốn nhiều chi phí hơn mức gốc. Số lá và tổng chi phí các mức cuối chi phối kết quả.

## 8. Ví dụ 3: \(T(n)=T(n/2)+\Theta(1)\)

Mỗi nút chỉ sinh một lời gọi con, nên cây thực chất là một đường đi.

Ở mọi mức:

- Có đúng một nút.
- Chi phí tại nút là \(\Theta(1)\).
- Kích thước bài toán giảm một nửa.

Chiều cao là \(\Theta(\log n)\), vì vậy:

\[
T(n)=\underbrace{\Theta(1)+\Theta(1)+\cdots+\Theta(1)}_{\Theta(\log n)\text{ mức}}
\]

Suy ra:

\[
T(n)=\Theta(\log n)
\]

Ví dụ điển hình là tìm kiếm nhị phân: mỗi bước loại bỏ một nửa vùng tìm kiếm và chỉ thực hiện một số phép so sánh hằng số.

## 9. Ví dụ 4: \(T(n)=3T(n/2)+\Theta(n)\)

Mỗi nút sinh ba bài toán con, mỗi bài toán có kích thước một nửa. Ở mức \(i\):

- Số nút: \(3^i\).
- Kích thước mỗi nút: \(n/2^i\).
- Chi phí mỗi nút: \(\Theta(n/2^i)\).

Tổng chi phí mức:

\[
W_i=3^i\cdot\Theta(n/2^i)
=\Theta\left(n(3/2)^i\right)
\]

Tỉ số giữa chi phí mức kế tiếp và mức hiện tại là \(3/2\), lớn hơn 1. Do đó chi phí tăng dần theo độ sâu và các mức gần lá chi phối.

Chiều cao là \(\log_2 n\). Ở mức cuối, số nút có bậc:

\[
3^{\log_2 n}=n^{\log_2 3}
\]

Tổng chi phí các mức là một cấp số nhân tăng, cùng bậc với số hạng cuối. Vì vậy:

\[
T(n)=\Theta(n^{\log_2 3})
\]

Ví dụ này cho thấy nếu mỗi nút sinh nhiều bài toán con hơn mức giảm kích thước có thể bù lại, tổng công việc sẽ tập trung ở gần lá.

## 10. Ví dụ 5: \(T(n)=2T(n/2)+\Theta(n^2)\)

Ở mức \(i\):

- Số nút: \(2^i\).
- Kích thước mỗi bài toán: \(n/2^i\).
- Chi phí mỗi nút: \(\Theta((n/2^i)^2)\).

Chi phí toàn mức:

\[
W_i=2^i\cdot\Theta(n^2/4^i)
=\Theta(n^2/2^i)
\]

Các mức có chi phí:

\[
\Theta(n^2),\quad
\Theta(n^2/2),\quad
\Theta(n^2/4),\quad\ldots
\]

Đây là cấp số nhân giảm. Mức gốc có chi phí lớn nhất; tổng tất cả mức bị chặn bởi một hằng số nhân với \(n^2\):

\[
T(n)=\Theta(n^2)
\]

Trong trường hợp này, các lá có tổng chi phí \(\Theta(n)\), nhỏ hơn chi phí ở mức gốc.

## 11. Nhận diện mức chi phối qua tỉ số chi phí

Với truy hồi:

\[
T(n)=aT(n/b)+\Theta(n^d)
\]

chi phí mức \(i\) có dạng:

\[
W_i=\Theta\left(a^i(n/b^i)^d\right)
=\Theta\left(n^d(a/b^d)^i\right)
\]

Do đó, tỉ số giữa chi phí hai mức liên tiếp xấp xỉ:

\[
r=\frac{a}{b^d}
\]

Có ba trường hợp:

| Điều kiện | Hành vi chi phí mức | Kết quả tổng |
|---|---|---|
| \(a/b^d<1\) | Giảm theo độ sâu, mức gốc chi phối | \(\Theta(n^d)\) |
| \(a/b^d=1\) | Mỗi mức có cùng bậc chi phí | \(\Theta(n^d\log n)\) |
| \(a/b^d>1\) | Tăng theo độ sâu, mức lá chi phối | \(\Theta(n^{\log_b a})\) |

Bảng này áp dụng cho dạng chia đều với \(a,b,d\) cố định, chi phí lá hằng số và chi phí ngoài đệ quy có bậc \(\Theta(n^d)\). Đây là trực giác của định lý Master trong trường hợp đa thức đơn giản; các truy hồi có hàm \(f(n)\) phức tạp hơn cần kiểm tra điều kiện của định lý hoặc cộng tổng cây trực tiếp.

## 12. Truy hồi có hai nhánh kích thước khác nhau

Không phải mọi thuật toán đều chia đầu vào thành các phần bằng nhau. Ví dụ:

\[
T(n)=T(n/3)+T(2n/3)+\Theta(n)
\]

Mỗi nút sinh hai nút con có kích thước lần lượt khoảng \(n/3\) và \(2n/3\). Cây không cân bằng hoàn toàn, nhưng tổng kích thước bài toán con ở một mức trước khi dừng vẫn được kiểm soát bởi kích thước ở mức trước.

Vì chi phí tại một nút tỷ lệ với kích thước bài toán của nút đó, tổng chi phí của một mức không vượt quá \(O(n)\). Chiều cao lớn nhất là \(\Theta(\log n)\), vì nhánh dài nhất giảm kích thước theo hệ số \(2/3\) ở mỗi bước. Do đó tổng chi phí có cận trên \(O(n\log n)\).

Để có cận dưới, xét các mức trước khi ngay cả nhánh ngắn nhất có thể chạm ngưỡng dừng. Trong khoảng \(\Theta(\log n)\) mức đầu, tổng kích thước các bài toán đang hoạt động vẫn là \(\Theta(n)\), vì mỗi phép chia bảo toàn tổng kích thước hai phần con. Mỗi mức như vậy tốn \(\Theta(n)\). Suy ra:

\[
T(n)=\Theta(n\log n)
\]

Ví dụ này minh họa rằng cây không cần cân bằng hoàn hảo để có thể phân tích theo tổng chi phí mỗi mức. Tuy nhiên, với các nhánh không đều, cần kiểm tra chiều cao và tổng kích thước bài toán đang hoạt động thay vì áp dụng máy móc công thức \(a^i\).

## 13. Cây đệ quy và bộ nhớ ngăn xếp là hai cách đếm khác nhau

Cây đệ quy thường được dùng để cộng **thời gian của mọi lời gọi**. Nhưng không gian ngăn xếp của lời gọi đệ quy phụ thuộc vào số khung lời gọi còn hoạt động đồng thời.

Nếu các lời gọi con chạy tuần tự, khi một lời gọi con hoàn tất, khung của nó được tháo khỏi ngăn xếp trước khi lời gọi con tiếp theo hoàn tất. Vì vậy, số khung đồng thời thường tỷ lệ với độ sâu lớn nhất của một đường đi trong cây, không phải tổng số nút.

Ví dụ với Merge Sort:

- Cây có \(\Theta(n)\) lá và tổng số nút là \(\Theta(n)\).
- Độ sâu cây là \(\Theta(\log n)\).
- Ngăn xếp lời gọi khi xử lý tuần tự cần \(\Theta(\log n)\) khung.
- Mảng tạm dùng để trộn có thể cần \(\Theta(n)\) bộ nhớ phụ.

Vì vậy, không được kết luận bộ nhớ ngăn xếp là \(\Theta(n)\) chỉ vì cây có \(\Theta(n)\) nút. Cần phân biệt thời gian toàn cây, độ sâu đệ quy và bộ nhớ dữ liệu tạm.

Trong thuật toán song song, nhiều nhánh có thể hoạt động đồng thời. Khi đó, lượng bộ nhớ đang sống có thể lớn hơn trường hợp chạy tuần tự vì các khung gọi và dữ liệu tạm ở nhiều nhánh cùng tồn tại.

## 14. Cây đệ quy khi có bài toán con trùng lặp

Cây lời gọi có thể chứa nhiều nút biểu diễn cùng một bài toán con. Fibonacci đệ quy là ví dụ quen thuộc:

\[
F(n)=F(n-1)+F(n-2)
\]

Nếu triển khai trực tiếp mà không ghi nhớ kết quả, nhiều lời gọi sẽ tính lại cùng một giá trị. Cây lời gọi khi đó phản ánh đúng số lần thực thi, bao gồm cả công việc lặp lại.

Nếu dùng memoization hoặc quy hoạch động, mỗi trạng thái chỉ cần tính một lần. Cấu trúc tính toán khi đó gần với một đồ thị phụ thuộc (DAG) hơn là cây lời gọi đầy đủ. Tổng chi phí được tính theo số trạng thái khác nhau và số cạnh phụ thuộc, không còn theo số nút của cây đệ quy nguyên thủy.

Đây là lý do cần xác định rõ cây đang mô tả:

- Cây lời gọi của chương trình đệ quy thực thi trực tiếp.
- Cây phân rã các bài toán con theo một hệ thức truy hồi.
- Hay đồ thị trạng thái sau khi đã loại bỏ việc tính lặp bằng ghi nhớ.

Ba cấu trúc này có thể cho số lượng nút và chi phí rất khác nhau.

## 15. Quy trình giải truy hồi bằng cây đệ quy

Khi gặp một truy hồi, hãy thực hiện lần lượt:

1. **Xác định chi phí tại nút:** tách phần công việc riêng \(f(n)\) khỏi thời gian của các lời gọi con.
2. **Dựng vài mức đầu:** viết kích thước bài toán con và số nút để nhận ra quy luật.
3. **Tìm số nút ở mức \(i\):** xác định cây phân nhánh đều hay không đều.
4. **Tìm kích thước tại mức \(i\):** xác định mỗi bài toán con giảm nhanh như thế nào.
5. **Tính chi phí tại mức:** cộng chi phí của tất cả nút ở cùng độ sâu.
6. **Tìm chiều cao:** giải điều kiện kích thước bài toán đạt ngưỡng dừng.
7. **Đếm chi phí lá:** xác định số lá và chi phí tại mỗi lá.
8. **Cộng các mức:** nhận diện tổng hằng, tuyến tính, cấp số nhân hoặc dạng khác.
9. **Kiểm tra cận:** bảo đảm kết quả phù hợp với điều kiện cơ sở, cách làm tròn và giả định của truy hồi.

Một lời giải rõ ràng nên thể hiện đủ số nút, chi phí mỗi nút, chi phí mức, chiều cao và tổng cuối cùng. Chỉ ghi kết quả mà không chỉ ra cách cộng các mức sẽ khó kiểm tra và dễ bỏ sót chi phí lá.

## 16. Những nhầm lẫn thường gặp

- **Đồng nhất chi phí tại nút với chi phí tại mức:** một nút có thể rẻ nhưng một mức có rất nhiều nút.
- **Quên nhân với số nút:** chi phí mức phải cộng tất cả nút ở mức đó.
- **Coi mọi mức đều có cùng chi phí:** điều này chỉ đúng trong một số truy hồi như Merge Sort; các truy hồi khác có thể tăng hoặc giảm theo mức.
- **Bỏ qua chi phí lá:** số lượng lá có thể chi phối tổng thời gian.
- **Nhầm chiều cao cây với tổng số nút:** cây có thể rất rộng nhưng chỉ sâu logarit.
- **Kết luận bộ nhớ ngăn xếp từ tổng số nút:** với lời gọi tuần tự, stack thường phụ thuộc độ sâu lớn nhất.
- **Dùng công thức cây cân bằng cho cây không đều:** cần phân tích kích thước và số nút ở từng mức.
- **Bỏ qua bài toán con trùng lặp:** memoization có thể biến cây lời gọi thành đồ thị trạng thái nhỏ hơn.
- **Cộng số mức không chính xác:** nếu mỗi mức có chi phí \(\Theta(n)\) và có \(\Theta(\log n)\) mức, tổng là \(\Theta(n\log n)\), không phải \(\Theta(n)\).
- **Quên điều kiện cơ sở:** kích thước lá và chi phí tại lá là một phần của tổng thời gian.

## 17. Tự kiểm tra

**Câu 1.** Với \(T(n)=2T(n/2)+\Theta(n)\), số nút ở mức \(i\) là bao nhiêu?

Đáp án: \(2^i\) nút.

**Câu 2.** Với cùng truy hồi, kích thước mỗi bài toán tại mức \(i\) là bao nhiêu?

Đáp án: xấp xỉ \(n/2^i\).

**Câu 3.** Vì sao tổng chi phí ở mỗi mức của Merge Sort là \(\Theta(n)\)?

Đáp án: có \(2^i\) nút, mỗi nút tốn \(\Theta(n/2^i)\), nên tích là \(\Theta(n)\).

**Câu 4.** Cây của \(T(n)=T(n/2)+\Theta(1)\) có bao nhiêu nút ở mỗi mức và chiều cao bao nhiêu?

Đáp án: một nút ở mỗi mức và chiều cao \(\Theta(\log n)\), nên tổng thời gian \(\Theta(\log n)\).

**Câu 5.** Với \(T(n)=2T(n/2)+\Theta(1)\), mức nào chi phối tổng chi phí?

Đáp án: các mức gần lá, vì chi phí mức tăng theo cấp số nhân \(2^i\).

**Câu 6.** Cây lời gọi Merge Sort có \(\Theta(n)\) nút. Vì sao ngăn xếp lời gọi tuần tự chỉ cần \(\Theta(\log n)\) khung?

Đáp án: các lời gọi con được xử lý tuần tự; số khung cùng hoạt động chỉ theo độ sâu lớn nhất, không phải tổng số nút.

**Câu 7.** Vì sao memoization làm thay đổi cấu trúc cây lời gọi Fibonacci?

Đáp án: kết quả của mỗi trạng thái được lưu và tái sử dụng, nên mỗi trạng thái chỉ tính một lần. Cấu trúc tính toán trở thành đồ thị phụ thuộc của các trạng thái khác nhau thay vì cây lời gọi có nhiều nhánh lặp.

## 18. Kết nối cây đệ quy với mục tiêu phân tích thuật toán

Cây đệ quy biến một hệ thức truy hồi thành phép cộng có cấu trúc. Chi phí tại nút cho biết một lời gọi tự làm bao nhiêu việc; số nút và kích thước bài toán tại mỗi mức quyết định chi phí mức; chiều cao và chi phí lá hoàn thiện tổng toàn cây.

Khi phân tích, hãy luôn tách ba đại lượng này trước khi cộng. Nếu chi phí mức không đổi, số mức thường quyết định kết quả. Nếu chi phí mức tăng hoặc giảm theo cấp số nhân, các mức gần lá hoặc mức gốc có thể chi phối. Nếu cây không đều hoặc có bài toán con trùng lặp, hãy mô tả đúng cấu trúc thay vì áp dụng công thức cây cân bằng. Nhờ vậy, lời giải truy hồi có thể được kiểm tra và liên hệ trực tiếp với công việc mà thuật toán thực hiện.

