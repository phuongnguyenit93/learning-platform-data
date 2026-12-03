# Quicksort với phân hoạch cân bằng, lệch và nhiều khóa trùng

Quicksort sắp xếp một dãy bằng cách chọn một phần tử làm chốt (pivot), phân hoạch các phần tử còn lại thành những nhóm theo quan hệ với pivot, rồi đệ quy sắp xếp các nhóm con. Chi phí của thuật toán phụ thuộc mạnh vào kích thước các nhóm sau phân hoạch. Nếu các nhóm tương đối cân bằng, độ sâu đệ quy tăng theo logarithm và thời gian thường là \(O(n\log n)\). Nếu mỗi lần chỉ loại bỏ được một phần tử, độ sâu có thể tăng tuyến tính và thời gian đạt \(O(n^2)\).

Các khóa trùng làm thay đổi cách phân tích. Một phân hoạch hai phía không xử lý tốt giá trị bằng pivot có thể liên tục đưa gần như toàn bộ phần tử sang một phía. Phân hoạch ba phía gom tất cả phần tử bằng pivot thành một nhóm hoàn chỉnh, nhờ đó tránh đệ quy lặp lại trên những khóa đã bằng nhau.

Sau bài học, người học có thể:

- Lập hệ thức truy hồi cho Quicksort khi phân hoạch cân bằng hoặc lệch.
- Giải thích vì sao phân hoạch rất lệch có thể làm thời gian tăng lên bậc hai.
- Phân biệt phân hoạch cân bằng theo tỷ lệ với phân hoạch lệch đến mức chỉ loại bỏ hằng số phần tử.
- Phân tích ảnh hưởng của nhiều khóa trùng đối với các cách phân hoạch khác nhau.
- Giải thích lợi ích của phân hoạch ba phía và lựa chọn pivot ngẫu nhiên.
- So sánh thời gian chạy và độ sâu ngăn xếp đệ quy của các trường hợp.

## 1. Cơ chế của Quicksort

Với đoạn mảng từ chỉ số \(l\) đến \(r\), Quicksort thường thực hiện ba bước:

1. Chọn một phần tử trong đoạn làm pivot.
2. Phân hoạch đoạn sao cho các phần tử ở một phía có khóa nhỏ hơn pivot, phía còn lại có khóa lớn hơn pivot; một số biến thể tạo thêm vùng bằng pivot.
3. Gọi đệ quy để sắp xếp các vùng chưa được sắp xếp.

Sau khi phân hoạch, pivot hoặc vùng bằng pivot đã ở vị trí tương đối đúng. Thuật toán không cần gộp hai mảng con như Merge Sort; các phần tử thường được hoán đổi ngay trong mảng.

Giả sử phân hoạch một đoạn có \(n\) phần tử cần thời gian tuyến tính:

\[
P(n)=\Theta(n).
\]

Chi phí này đến từ việc quét đoạn, so sánh từng phần tử với pivot và thực hiện một số phép hoán đổi. Vì vậy, hệ thức truy hồi của Quicksort có dạng tổng quát:

\[
T(n)=T(k)+T(n-k-1)+\Theta(n),
\]

trong đó \(k\) là số phần tử nằm ở một phía của pivot, còn \(n-k-1\) là số phần tử ở phía kia. Với phân hoạch ba phía, phần tử bằng pivot được gom thành một nhóm có thể chứa nhiều phần tử và không cần đệ quy tiếp.

Điểm cần phân tích không chỉ là chi phí một lần phân hoạch, mà còn là cách kích thước bài toán giảm sau mỗi lần phân hoạch.

## 2. Phân hoạch cân bằng

Phân hoạch cân bằng là trường hợp hai nhóm con có kích thước xấp xỉ nhau. Với \(n\) phần tử phân biệt, nếu pivot chia thành hai nhóm gần \(n/2\), hệ thức truy hồi có thể viết:

\[
T(n)=T(\lfloor(n-1)/2\rfloor)
+T(\lceil(n-1)/2\rceil)+cn,
\]

với \(c>0\) là hằng số biểu diễn chi phí phân hoạch. Bỏ qua sai khác làm tròn, ta có dạng:

\[
T(n)=2T(n/2)+\Theta(n).
\]

Theo định lý Master, với \(a=2\), \(b=2\), \(f(n)=\Theta(n)\) và \(n^{\log_b a}=n\), suy ra:

\[
T(n)=\Theta(n\log n).
\]

### Nhìn qua cây đệ quy

Ở mức gốc, phân hoạch xử lý \(n\) phần tử. Mức tiếp theo có hai bài toán con, mỗi bài toán khoảng \(n/2\) phần tử; tổng số phần tử cần phân hoạch ở mức đó vẫn xấp xỉ \(n\). Tương tự, ở mỗi mức, tổng kích thước các đoạn đang được xử lý xấp xỉ \(n\).

    Mức 0:                 n
                          / \
    Mức 1:              n/2 n/2
                        / \ / \
    Mức 2:            n/4 ... n/4
                       ...
    Mức cuối:        các đoạn kích thước 1

Mỗi lần đi xuống một mức, kích thước đoạn giảm khoảng một nửa. Số mức trước khi đoạn chỉ còn một phần tử là \(\Theta(\log n)\). Vì tổng chi phí phân hoạch ở mỗi mức là \(\Theta(n)\), tổng chi phí là:

\[
T(n)=\Theta(n)\times\Theta(\log n)
=\Theta(n\log n).
\]

Đây là lý do Quicksort có thể sắp xếp nhanh khi pivot thường tạo ra các nhóm con có kích thước tương đối cân bằng.

## 3. Phân hoạch lệch vừa phải vẫn có thể là logarithm

Không phải cứ hai nhóm con không bằng nhau thì Quicksort lập tức có thời gian bậc hai. Giả sử mỗi lần phân hoạch chia bài toán theo một tỷ lệ cố định \(\alpha\) và \(1-\alpha\), trong đó \(0<\alpha<1\). Hệ thức truy hồi là:

\[
T(n)=T(\alpha n)+T((1-\alpha)n)+cn.
\]

Nếu \(\alpha\) là hằng số cố định, không tiến sát 0 hoặc 1 khi \(n\) tăng, chiều cao cây đệ quy vẫn là \(\Theta(\log n)\). Tổng kích thước các đoạn ở mỗi mức vẫn là \(n\), nên:

\[
T(n)=\Theta(n\log n).
\]

Ví dụ, phân hoạch 90% và 10% có vẻ lệch, nhưng nếu tỷ lệ này được duy trì ở các mức thì kích thước bài toán lớn nhất giảm theo hệ số 0,9 sau mỗi mức. Số mức vẫn tỷ lệ với \(\log n\), chỉ có hằng số lớn hơn so với chia đôi.

Điều này giúp phân biệt:

- **Lệch theo tỷ lệ cố định:** hai nhóm có kích thước \(\alpha n\) và \((1-\alpha)n\), với \(\alpha\) nằm trong khoảng cố định giữa 0 và 1. Thời gian vẫn là \(\Theta(n\log n)\).
- **Lệch cực đoan:** một nhóm có kích thước \(n-1\), nhóm kia rỗng hoặc chỉ có kích thước hằng số. Bài toán chỉ giảm một lượng hằng số sau mỗi lần phân hoạch và có thể mất \(\Theta(n^2)\).

Vì vậy, cần xem kích thước nhóm nhỏ nhất thay đổi thế nào theo \(n\), thay vì chỉ nhìn hai nhóm có bằng nhau hay không.

## 4. Phân hoạch cực lệch và trường hợp xấu nhất

Giả sử pivot luôn là phần tử nhỏ nhất hoặc lớn nhất. Sau phân hoạch, một nhóm có \(n-1\) phần tử và nhóm kia rỗng. Hệ thức truy hồi trở thành:

\[
T(n)=T(n-1)+cn.
\]

Khai triển:

\[
\begin{aligned}
T(n)
&=cn+c(n-1)+c(n-2)+\cdots+c\\
&=c\sum_{i=1}^{n}i\\
&=\Theta(n^2).
\end{aligned}
\]

Một lần phân hoạch vẫn chỉ tốn tuyến tính. Vấn đề là có gần \(n\) lần phân hoạch, và tổng kích thước các đoạn lần lượt là \(n,n-1,\ldots,1\).

### Ví dụ với pivot đầu tiên

Xét dãy đã tăng dần:

    [1, 2, 3, 4, 5, 6, 7, 8]

Nếu thuật toán luôn chọn phần tử đầu tiên làm pivot và cách phân hoạch đặt pivot nhỏ nhất ở đầu, lần đầu tạo ra nhóm rỗng và nhóm còn lại gồm 7 phần tử. Lần tiếp theo tiếp tục tạo nhóm rỗng và nhóm 6 phần tử, rồi 5 phần tử, v.v.

    [1 | 2, 3, 4, 5, 6, 7, 8]
        [2 | 3, 4, 5, 6, 7, 8]
            [3 | 4, 5, 6, 7, 8]
                ...

Tổng số phép so sánh có dạng:

\[
(n-1)+(n-2)+\cdots+1
=\frac{n(n-1)}{2}
=\Theta(n^2).
\]

Đầu vào giảm dần cũng có thể gây phân hoạch xấu nếu chiến lược chọn pivot và quy tắc phân hoạch tạo ra phần tử cực trị ở mỗi bước.

## 5. Pivot và nguồn tạo ra phân hoạch

Kích thước hai nhóm phụ thuộc vào vị trí thứ tự của pivot trong đoạn hiện tại. Nếu các khóa phân biệt và pivot có hạng \(k+1\) trong đoạn gồm \(n\) phần tử, hai nhóm có kích thước \(k\) và \(n-k-1\).

Một số chiến lược chọn pivot phổ biến:

| Chiến lược | Cách chọn | Đặc điểm |
|---|---|---|
| Phần tử đầu hoặc cuối | Dùng một đầu mút của đoạn | Đơn giản; dễ gặp trường hợp xấu trên dữ liệu đã có thứ tự bất lợi |
| Phần tử giữa theo chỉ số | Chọn vị trí giữa đoạn | Tránh một số trường hợp có thứ tự, nhưng không đảm bảo pivot ở giữa theo giá trị |
| Trung vị của ba mẫu | Chọn trung vị theo giá trị của phần tử đầu, giữa và cuối | Thường cải thiện chất lượng pivot; vẫn có thể gặp trường hợp xấu |
| Pivot ngẫu nhiên | Chọn đều một vị trí trong đoạn | Loại bỏ sự phụ thuộc vào một vị trí cố định; cho thời gian kỳ vọng \(O(n\log n)\) với đầu vào cố định gồm các khóa phân biệt |

Chọn phần tử ở giữa theo chỉ số không đồng nghĩa chọn trung vị theo giá trị. Ví dụ, phần tử ở giữa mảng có thể là nhỏ nhất nếu dữ liệu được sắp xếp theo một hoán vị đặc biệt.

### Kỳ vọng của Quicksort ngẫu nhiên

Giả sử các khóa phân biệt và pivot được chọn ngẫu nhiên đều trong mỗi đoạn. Xét hai khóa có hạng \(i<j\) trong thứ tự đã sắp xếp. Chúng được so sánh khi và chỉ khi một trong hai là pivot đầu tiên được chọn trong tập các khóa có hạng từ \(i\) đến \(j\). Tập này có \(j-i+1\) khóa, do đó:

\[
\Pr[\text{hai khóa }i,j\text{ được so sánh}]
=\frac{2}{j-i+1}.
\]

Theo tính tuyến tính của kỳ vọng, số phép so sánh kỳ vọng là:

\[
\begin{aligned}
\mathbb{E}[C_n]
&=\sum_{1\le i<j\le n}\frac{2}{j-i+1}\\
&=2(n+1)H_n-4n\\
&=\Theta(n\log n),
\end{aligned}
\]

trong đó \(H_n=1+\frac12+\cdots+\frac1n=\Theta(\log n)\) là số điều hòa thứ \(n\).

Kết quả này là thời gian kỳ vọng theo lựa chọn pivot khi đầu vào đã cố định. Nó không khẳng định mọi lần chạy đều cân bằng; vẫn có thể xảy ra chuỗi pivot rất xấu với thời gian \(\Theta(n^2)\). Một đầu vào cố định không thể ép một pivot ngẫu nhiên luôn chọn đúng phần tử cực trị, dù xác suất của chuỗi lựa chọn bất lợi không bằng 0.

## 6. Nhiều khóa trùng làm thay đổi phân hoạch

Khi có nhiều giá trị bằng nhau, quy tắc phân hoạch quyết định các giá trị bằng pivot được phân bố ra sao. Nếu thuật toán chỉ chia thành hai phía mà không gom riêng vùng bằng pivot, các phần tử trùng có thể tiếp tục xuất hiện trong những bài toán con và gây ra nhiều lần so sánh không cần thiết.

### Phân hoạch hai phía có thể xử lý kém khóa trùng

Một biến thể Lomuto thường dùng điều kiện phần tử nhỏ hơn hoặc bằng pivot để đưa phần tử sang phía trái. Nếu mọi phần tử đều bằng nhau, tất cả phần tử được đưa về cùng một phía và pivot cuối cùng nằm ở một đầu đoạn.

Ví dụ:

    [7, 7, 7, 7, 7, 7]

Sau phân hoạch, một nhóm có thể chứa 5 phần tử bằng 7 và nhóm còn lại rỗng. Nếu tiếp tục dùng cùng cách phân hoạch, kích thước bài toán giảm một phần tử mỗi lần:

\[
T(n)=T(n-1)+\Theta(n)=\Theta(n^2).
\]

Đổi điều kiện từ nhỏ hơn hoặc bằng sang nhỏ hơn nghiêm ngặt không tự giải quyết được vấn đề; với một số cách cài đặt Lomuto, toàn bộ phần tử bằng pivot vẫn có thể dồn về một phía. Điều quan trọng là phải hiểu quy tắc phân hoạch cụ thể.

Một số biến thể Hoare với hai con trỏ và điều kiện so sánh nghiêm ngặt có thể chia các khóa bằng nhau ra hai phía khá cân bằng. Vì thế, không thể kết luận mọi phân hoạch hai phía đều có hành vi xấu với khóa trùng. Cần xét chính xác thuật toán phân hoạch đang dùng, cách xử lý dấu bằng và cách xác định đoạn đệ quy.

## 7. Phân hoạch ba phía

Phân hoạch ba phía chia đoạn thành ba vùng:

- Các phần tử nhỏ hơn pivot.
- Các phần tử bằng pivot.
- Các phần tử lớn hơn pivot.

Chỉ hai vùng nhỏ hơn và lớn hơn cần được sắp xếp đệ quy. Vùng bằng pivot đã hoàn tất.

### Thuật toán cờ Hà Lan

Có thể thực hiện phân hoạch ba phía bằng ba chỉ số lt, i và gt. Trong suốt vòng lặp, duy trì bất biến:

- Từ lo đến lt - 1: các phần tử nhỏ hơn pivot.
- Từ lt đến i - 1: các phần tử bằng pivot.
- Từ i đến gt: các phần tử chưa được phân loại.
- Từ gt + 1 đến hi: các phần tử lớn hơn pivot.

Giả mã:

    pivot = a[lo]
    lt = lo
    i = lo
    gt = hi

    while i <= gt:
        if a[i] < pivot:
            swap(a[lt], a[i])
            lt += 1
            i += 1
        elif a[i] > pivot:
            swap(a[i], a[gt])
            gt -= 1
        else:
            i += 1

Sau vòng lặp, các vùng đã được phân loại. Thuật toán chỉ gọi đệ quy trên:

    quicksort3(a, lo, lt - 1)
    quicksort3(a, gt + 1, hi)

Mỗi phần tử được xét một số lần hằng số, nên một lần phân hoạch ba phía vẫn tốn \(\Theta(n)\). Khác biệt là toàn bộ nhóm bằng pivot được loại khỏi các lời gọi đệ quy.

### Trường hợp mọi khóa bằng nhau

Nếu mọi phần tử đều bằng pivot, nhánh cuối cùng của vòng lặp chỉ tăng i. Sau một lượt quét, ta có:

- Vùng nhỏ hơn rỗng.
- Vùng bằng pivot chứa cả \(n\) phần tử.
- Vùng lớn hơn rỗng.

Không còn lời gọi đệ quy nào. Thời gian là:

\[
T(n)=\Theta(n).
\]

Đây là cải thiện từ \(\Theta(n^2)\) của cách phân hoạch hai phía bất lợi xuống \(\Theta(n)\).

## 8. Phân tích Quicksort ba phía khi có nhiều giá trị lặp

Giả sử dãy có \(d\) giá trị phân biệt, giá trị thứ \(j\) xuất hiện \(n_j\) lần và:

\[
\sum_{j=1}^{d}n_j=n.
\]

Với Quicksort ngẫu nhiên ba phía, mỗi lần phân hoạch quét đoạn hiện tại và loại toàn bộ phần tử bằng pivot. Số phần tử còn lại để sắp xếp phụ thuộc vào số lượng và tần suất các giá trị phân biệt.

Một cận kỳ vọng thường dùng cho số phép so sánh là:

\[
O\left(n+\sum_{j=1}^{d}n_j\log\frac{n}{n_j}\right).
\]

Đặt \(p_j=n_j/n\), biểu thức có thể viết:

\[
O\left(n+n\sum_{j=1}^{d}p_j\log\frac{1}{p_j}\right).
\]

Tổng \(\sum_j p_j\log(1/p_j)\) là entropy của phân phối khóa, đo mức độ đa dạng và phân tán tần suất các giá trị.

- Nếu mọi khóa đều giống nhau, \(d=1\), entropy bằng 0 và chi phí là \(O(n)\).
- Nếu có \(d\) giá trị xuất hiện với tần suất gần bằng nhau, entropy là \(\Theta(\log d)\), nên cận là \(O(n\log d)\).
- Nếu mọi khóa đều phân biệt, \(d=n\), ta thu lại cận \(O(n\log n)\).

Kết quả này cho thấy số lượng giá trị phân biệt và phân phối tần suất có thể quan trọng hơn tổng số phần tử khi chọn cách xử lý khóa trùng.

## 9. So sánh các kiểu phân hoạch

| Tình huống | Phân hoạch hai phía bất lợi | Phân hoạch ba phía |
|---|---|---|
| Các khóa phân biệt, pivot chia cân bằng | \(O(n\log n)\) | \(O(n\log n)\) |
| Các khóa phân biệt, pivot cực trị liên tục | \(O(n^2)\) | \(O(n^2)\) nếu vùng bằng pivot chỉ có pivot |
| Tất cả khóa bằng nhau | Có thể \(O(n^2)\), tùy quy tắc phân hoạch | \(O(n)\) |
| Nhiều khóa trùng | Có thể lặp lại công việc trên các khóa bằng nhau | Gom vùng bằng pivot và loại khỏi đệ quy |
| Bộ nhớ ngăn xếp | Phụ thuộc độ sâu đệ quy | Phụ thuộc độ sâu hai vùng còn lại |

Phân hoạch ba phía giải quyết tốt nhóm bằng pivot nhưng không tự đảm bảo mọi phân hoạch cân bằng. Nếu các giá trị phân biệt vẫn được chia rất lệch, cây đệ quy trên những giá trị đó vẫn có thể sâu.

## 10. Thời gian chạy và bộ nhớ ngăn xếp

Quicksort thường phân hoạch ngay trong mảng nên bộ nhớ phụ ngoài mảng có thể là \(O(1)\) cho mỗi lời gọi, chưa tính ngăn xếp đệ quy. Tổng bộ nhớ phụ vì thế phụ thuộc độ sâu đệ quy:

- Nếu phân hoạch cân bằng, độ sâu là \(O(\log n)\).
- Nếu phân hoạch liên tục tạo một nhóm \(n-1\) phần tử, độ sâu là \(O(n)\).
- Với phân hoạch ba phía và tất cả khóa bằng nhau, chỉ có một lượt quét, không phát sinh chuỗi đệ quy dài.

Một cách triển khai có thể luôn gọi đệ quy trên nhóm nhỏ hơn và xử lý nhóm lớn hơn bằng vòng lặp. Khi đó độ sâu ngăn xếp được giới hạn ở \(O(\log n)\), vì mỗi lời gọi đệ quy tiếp theo chỉ nhận một đoạn không lớn hơn một nửa đoạn hiện tại. Cách này kiểm soát bộ nhớ ngăn xếp, nhưng không làm giảm số phép so sánh của trường hợp phân hoạch cực lệch: thời gian vẫn có thể là \(\Theta(n^2)\).

Do đó, cần báo cáo riêng độ phức tạp thời gian và độ sâu ngăn xếp. Tối ưu bộ nhớ đệ quy không đồng nghĩa đã loại bỏ trường hợp xấu về thời gian.

## 11. Ví dụ thực tế với dữ liệu có nhiều khóa trùng

Giả sử cần sắp xếp điểm số của 10.000 bài làm. Dữ liệu chỉ có các giá trị nguyên từ 0 đến 10, và nhiều bài có cùng điểm. Khi đó số giá trị phân biệt d nhỏ hơn rất nhiều so với n.

Nếu dùng một biến thể Quicksort hai phía đưa mọi giá trị bằng pivot sang cùng một phía, các nhóm bằng nhau có thể tiếp tục bị quét qua nhiều lần. Nếu tất cả điểm đều bằng 7, thuật toán có thể rơi vào trường hợp \(\Theta(n^2)\).

Với phân hoạch ba phía, một lần quét gom tất cả điểm nhỏ hơn 7, bằng 7 và lớn hơn 7. Nhóm bằng 7 được hoàn tất ngay. Hai nhóm còn lại mới được sắp xếp tiếp. Khi số giá trị phân biệt nhỏ, số tầng phân hoạch hữu ích có thể giảm mạnh.

Trong thực tế, nếu miền giá trị nhỏ và đã biết, counting sort có thể còn phù hợp hơn Quicksort: đếm tần suất từng giá trị rồi xuất lại dãy, với thời gian \(O(n+k)\), trong đó \(k\) là số giá trị có thể có. Việc chọn thuật toán nên dựa trên miền dữ liệu, số giá trị phân biệt, yêu cầu bộ nhớ và tính tổng quát của giải pháp.

## 12. Quy trình phân tích một biến thể Quicksort

Khi được giao mã Quicksort hoặc một mô tả phân hoạch, hãy phân tích theo thứ tự:

1. **Xác định pivot.** Pivot cố định, lấy theo vị trí, chọn theo mẫu hay chọn ngẫu nhiên?
2. **Đọc chính xác quy tắc phân hoạch.** Phần tử bằng pivot đi về đâu? Có vùng bằng pivot riêng hay không?
3. **Đếm chi phí một lần phân hoạch.** Thường là \(\Theta(m)\) với đoạn hiện tại có m phần tử.
4. **Xác định kích thước các bài toán con.** Viết thành k, n-k-1, hoặc ba vùng nhỏ hơn/bằng/lớn hơn.
5. **Lập hệ thức truy hồi.** Dùng kích thước thực tế của các vùng, không tự giả định chia đôi.
6. **Giải truy hồi.** So sánh phân hoạch cân bằng, tỷ lệ cố định và cực lệch.
7. **Xét khóa trùng.** Xác định nhóm bằng pivot có bị đệ quy lại hay được loại khỏi các lời gọi.
8. **Tách thời gian và bộ nhớ.** Tính tổng chi phí phân hoạch và độ sâu ngăn xếp.
9. **Nêu loại bảo đảm.** Phân biệt worst-case, average-case theo phân phối đầu vào và expected-time theo lựa chọn pivot.

## 13. Những lỗi phân tích thường gặp

**Cho rằng mọi phân hoạch không đều đều có thời gian bậc hai.** Chia 90/10 với tỷ lệ cố định vẫn cho \(O(n\log n)\). Trường hợp bậc hai xuất hiện khi kích thước bài toán lớn nhất chỉ giảm một lượng quá nhỏ, chẳng hạn n xuống n-1.

**Chỉ tính chi phí của lần phân hoạch đầu tiên.** Mỗi lời gọi đệ quy còn phải phân hoạch các đoạn con. Cần cộng chi phí trên toàn bộ cây đệ quy.

**Giả định pivot giữa theo vị trí là trung vị theo giá trị.** Vị trí mảng không cho biết hạng của giá trị. Muốn kết luận phân hoạch cân bằng phải có thông tin về giá trị pivot.

**Cho rằng chọn pivot ngẫu nhiên loại bỏ hoàn toàn trường hợp xấu nhất.** Randomization tạo bảo đảm kỳ vọng tốt cho đầu vào cố định, nhưng một chuỗi lựa chọn bất lợi vẫn có thể xảy ra.

**Bỏ qua khóa trùng khi dùng phân hoạch hai phía.** Quy tắc xử lý dấu bằng có thể khiến nhóm lớn gần như giữ nguyên qua nhiều lời gọi.

**Nghĩ rằng phân hoạch ba phía luôn cân bằng.** Nó gom nhóm bằng pivot, nhưng hai nhóm nhỏ hơn và lớn hơn vẫn có thể rất lệch.

**Đồng nhất bộ nhớ ngăn xếp với thời gian chạy.** Giới hạn độ sâu đệ quy bằng cách xử lý nhóm lớn qua vòng lặp có thể giảm bộ nhớ, nhưng không làm mất tổng chi phí bậc hai.

## 14. Bài tập tự kiểm tra

### Bài 1. Phân hoạch cân bằng

Một lần gọi Quicksort trên \(n\) phần tử tạo hai nhóm có kích thước xấp xỉ \(n/2\). Chi phí phân hoạch là \(cn\). Hãy lập truy hồi và xác định bậc thời gian.

**Gợi ý:** Dùng \(T(n)=2T(n/2)+cn\) và định lý Master.

### Bài 2. Phân hoạch 90/10

Giả sử ở mỗi mức, hai nhóm có kích thước \(0{,}9n\) và \(0{,}1n\). Vì sao kết quả vẫn là \(\Theta(n\log n)\) nếu tỷ lệ này duy trì ổn định?

**Gợi ý:** Xem số mức cần thiết để nhóm lớn nhất giảm về kích thước 1 và tổng kích thước các đoạn ở mỗi mức.

### Bài 3. Phân hoạch cực lệch

Pivot luôn là phần tử nhỏ nhất. Hãy lập truy hồi và tính tổng chi phí phân hoạch nếu mỗi lần xử lý một đoạn có m phần tử tốn cm.

**Gợi ý:** Các kích thước lần lượt là n,n-1,...,1.

### Bài 4. Khóa trùng

Một mảng có 5.000 phần tử đều bằng 4. So sánh số lượt phân hoạch của Lomuto với điều kiện nhỏ hơn hoặc bằng pivot và của phân hoạch ba phía.

**Gợi ý:** Với Lomuto, kiểm tra xem pivot sau mỗi lượt có loại được toàn bộ nhóm bằng nhau không. Với ba phía, nhóm bằng pivot có được đệ quy tiếp không?

### Bài 5. Chọn thuật toán

Một dãy có hàng triệu phần tử nhưng chỉ có 8 giá trị nguyên khác nhau. Hãy giải thích vì sao Quicksort ba phía xử lý tốt hơn Quicksort hai phía bất lợi, và khi nào counting sort có thể là lựa chọn thích hợp hơn.

**Gợi ý:** Xét số giá trị phân biệt, chi phí gom nhóm bằng pivot và kích thước miền giá trị.

## 15. Kết luận

Chi phí Quicksort được quyết định bởi tổng chi phí phân hoạch trên cây đệ quy. Khi các nhóm con cân bằng hoặc giữ tỷ lệ cố định khác 0 và 1, số mức là logarithm và tổng thời gian là \(\Theta(n\log n)\). Khi một nhóm chỉ giảm một lượng hằng số sau mỗi lần phân hoạch, truy hồi trở thành \(T(n)=T(n-1)+\Theta(n)\), dẫn đến \(\Theta(n^2)\).

Với nhiều khóa trùng, quy tắc xử lý phần tử bằng pivot có ảnh hưởng lớn. Phân hoạch ba phía gom nhóm bằng nhau và không đệ quy trên nhóm đó, nhờ vậy trường hợp mọi khóa bằng nhau chỉ cần \(\Theta(n)\). Khi phân tích hoặc lựa chọn Quicksort, hãy xét đồng thời tỷ lệ phân hoạch, cách chọn pivot, số giá trị phân biệt, chi phí mỗi lượt và độ sâu ngăn xếp.
