# Chèn vào mảng đã sắp xếp và chi phí dịch chuyển

Một mảng đã sắp xếp cho phép tìm kiếm hiệu quả vì các phần tử có thứ tự. Tuy nhiên, khi chèn một phần tử mới vào giữa mảng, chương trình phải tạo chỗ trống mà vẫn giữ thứ tự. Với mảng lưu liên tiếp trong bộ nhớ, các phần tử phía sau vị trí chèn thường phải dịch sang phải.

Vì vậy, chi phí chèn gồm hai phần khác nhau:

1. **Tìm vị trí chèn:** xác định chỉ số mà phần tử mới phải đứng.
2. **Dịch chuyển phần tử:** dời các phần tử hiện có để tạo ô trống tại vị trí đó.

Tìm vị trí có thể dùng tìm kiếm nhị phân với \(O(\log n)\) phép so sánh, nhưng việc dịch chuyển vẫn có thể cần \(O(n)\) thao tác. Bài học này phân tích chính xác số phần tử phải dịch, chi phí trong từng trường hợp, nhiều lần chèn và cách chọn cấu trúc dữ liệu khi thao tác chèn xuất hiện thường xuyên.

## 1. Bài toán chèn mà vẫn giữ thứ tự

Giả sử mảng:

\[
A=[a_0,a_1,\ldots,a_{n-1}]
\]

đã được sắp xếp tăng dần:

\[
a_0\le a_1\le\cdots\le a_{n-1}.
\]

Ta cần chèn khóa \(x\) vào mảng để mảng sau khi chèn vẫn không giảm. Giả sử mảng có đủ sức chứa cho thêm ít nhất một phần tử; trường hợp phải mở rộng dung lượng sẽ được phân tích riêng.

Gọi \(p\) là vị trí chèn, với:

\[
0\le p\le n.
\]

Sau khi chèn:

- Các phần tử ở chỉ số nhỏ hơn \(p\) giữ nguyên vị trí.
- Phần tử mới \(x\) nằm tại chỉ số \(p\).
- Các phần tử cũ từ \(a_p\) đến \(a_{n-1}\) dịch sang phải một ô.

Ví dụ:

~~~text
Trước:  [2, 5, 8, 12, 17, _]
Chèn x = 10 tại p = 3

Dịch:   [2, 5, 8, 12, 12, 17]
Ghi x:  [2, 5, 8, 10, 12, 17]
~~~

Nếu \(p=n\), phần tử mới được nối vào cuối và không có phần tử cũ nào phải dịch. Nếu \(p=0\), toàn bộ \(n\) phần tử cũ phải dịch.

## 2. Công thức chính xác cho số lần dịch chuyển

Các phần tử phải dịch là:

\[
a_p,a_{p+1},\ldots,a_{n-1}.
\]

Số phần tử trong đoạn này bằng:

\[
n-p.
\]

Do đó:

\[
\boxed{M(n,p)=n-p}
\]

là số lần dịch chuyển phần tử khi chèn tại vị trí \(p\).

Một số trường hợp biên:

| Vị trí chèn | Số phần tử phải dịch | Ý nghĩa |
|---|---:|---|
| \(p=0\) | \(n\) | Chèn đầu mảng, dịch toàn bộ |
| \(p=1\) | \(n-1\) | Dịch từ phần tử thứ hai |
| \(p=\lfloor n/2\rfloor\) | \(n-\lfloor n/2\rfloor\) | Chèn gần giữa, dịch khoảng một nửa |
| \(p=n-1\) | 1 | Chèn trước phần tử cuối |
| \(p=n\) | 0 | Chèn cuối, không dịch phần tử cũ |

Nếu mỗi lần dịch một phần tử tốn thời gian hằng số, chi phí dịch chuyển là:

\[
T_{\mathrm{shift}}(n,p)=\Theta(n-p)
\]

khi có phần tử cần dịch; trường hợp \(p=n\) có chi phí dịch bằng 0.

Trong phân tích tiệm cận theo kích thước \(n\), số lần dịch là đại lượng quan trọng vì nó không phụ thuộc vào cách tìm vị trí. Dù tìm được \(p\) trong thời gian logarit, các phần tử phía sau vẫn phải được dời để giữ biểu diễn mảng liên tiếp.

## 3. Tìm vị trí chèn bằng tìm kiếm tuyến tính

Cách đơn giản nhất là duyệt từ đầu mảng cho đến phần tử đầu tiên không nhỏ hơn \(x\):

~~~python
def find_position_linear(a, x):
    p = 0
    while p < len(a) and a[p] < x:
        p += 1
    return p
~~~

Vòng lặp dừng tại vị trí đầu tiên \(p\) thỏa \(a_p\ge x\), hoặc tại \(p=n\) nếu mọi phần tử đều nhỏ hơn \(x\).

Với cách tìm này, số phép so sánh phụ thuộc vào vị trí chèn. Nếu \(p<n\), thuật toán kiểm tra các phần tử trước vị trí và phần tử tại vị trí đó; số phép so sánh là khoảng \(p+1\). Nếu \(p=n\), nó kiểm tra cả \(n\) phần tử.

Vì vậy:

\[
T_{\mathrm{search,linear}}(n)=O(n).
\]

Nếu sau đó phải dịch \(n-p\) phần tử, tổng chi phí có dạng:

\[
T(n,p)=O(p+1)+O(n-p)=O(n).
\]

Với cài đặt duyệt từ đầu như trên, tổng số phép so sánh và dịch chuyển có bậc tuyến tính cho mọi vị trí chèn trong trường hợp mảng không rỗng. Tìm tuyến tính có thể phù hợp với mảng nhỏ hoặc khi việc duyệt tuần tự tận dụng tốt bộ nhớ đệm.

## 4. Tìm vị trí bằng tìm kiếm nhị phân

Vì mảng đã có thứ tự, ta có thể dùng tìm kiếm nhị phân để tìm vị trí đầu tiên có giá trị lớn hơn hoặc bằng \(x\), còn gọi là **lower bound**.

~~~python
def lower_bound(a, x):
    lo, hi = 0, len(a)

    while lo < hi:
        mid = (lo + hi) // 2

        if a[mid] < x:
            lo = mid + 1
        else:
            hi = mid

    return lo
~~~

Thuật toán duy trì đoạn tìm kiếm nửa mở \([lo,hi)\). Mỗi lượt, nó loại bỏ ít nhất một nửa đoạn hiện tại. Khi hai biên lo và hi bằng nhau, vị trí đó là chỉ số nhỏ nhất \(p\) sao cho:

\[
p=n\quad\text{hoặc}\quad a_p\ge x.
\]

Số phép so sánh là:

\[
T_{\mathrm{search,binary}}(n)=O(\log(n+1)).
\]

Tìm kiếm nhị phân giảm chi phí tìm vị trí từ tuyến tính xuống logarit. Nhưng nếu chèn vào giữa mảng, các phần tử phía sau vẫn phải dịch:

\[
T_{\mathrm{insert}}(n,p)
=
O(\log(n+1))+O(n-p).
\]

Trong trường hợp xấu nhất \(p=0\):

\[
T_{\mathrm{insert,worst}}(n)=O(n).
\]

Tìm vị trí nhanh không làm cho việc chèn giữa mảng liên tiếp trở thành thao tác logarit.

## 5. Chứng minh vị trí tìm được là đúng

Với **lower bound**, ta muốn tìm chỉ số nhỏ nhất \(p\) thỏa:

\[
p=n\quad\text{hoặc}\quad a_p\ge x.
\]

Có thể mô tả bất biến vòng lặp:

- Mọi chỉ số nhỏ hơn lo đều có giá trị nhỏ hơn \(x\).
- Mọi chỉ số từ hi trở đi đều có giá trị lớn hơn hoặc bằng \(x\).
- Vị trí cần tìm luôn nằm trong đoạn \([lo,hi]\).

Ban đầu lo = 0, hi = n, nên bất biến đúng một cách hiển nhiên. Nếu giá trị tại mid nhỏ hơn \(x\), do mảng đã sắp xếp, mọi phần tử từ đầu đến mid đều nhỏ hơn \(x\); ta đặt lo = mid + 1. Nếu giá trị tại mid lớn hơn hoặc bằng \(x\), vị trí đầu tiên thỏa điều kiện không thể nằm sau mid; ta đặt hi = mid.

Mỗi bước làm đoạn tìm kiếm ngắn đi. Khi lo = hi, hai điều kiện của bất biến cho biết mọi phần tử trước vị trí đó nhỏ hơn \(x\), còn phần tử tại đó nếu tồn tại thì không nhỏ hơn \(x\). Vì vậy, thuật toán trả về đúng **lower bound**.

## 6. Chèn thực tế: tìm kiếm và dịch chuyển

Sau khi tìm vị trí, ta có thể dùng thao tác chèn của mảng động:

~~~python
def insert_sorted(a, x):
    p = lower_bound(a, x)
    a.insert(p, x)
    return p
~~~

Thao tác list.insert của Python giữ thứ tự bằng cách dịch các phần tử từ vị trí chèn trở về sau. Với \(n\) phần tử hiện có, số phần tử bị dịch là \(n-p\).

Chi phí:

\[
T(n,p)=O(\log n+n-p).
\]

Do \(n-p\le n\), trường hợp xấu nhất là:

\[
\boxed{T_{\mathrm{insert,worst}}(n)=O(n).}
\]

Nếu chèn ở đầu, có \(n\) phần tử cần dịch. Nếu chèn ở cuối, phần dịch chuyển bằng 0 và phần tìm kiếm nhị phân vẫn là \(O(\log n)\). Nếu đã biết trước phần tử mới lớn hơn hoặc bằng phần tử cuối, có thể kiểm tra một lần rồi nối vào cuối, tránh cả tìm kiếm nhị phân.

Mã trên minh họa cách tách hai công việc; chi phí cấp phát dung lượng nội bộ của Python list được xử lý như một phần của mảng động và có thể làm một lần chèn riêng lẻ tốn thêm \(O(n)\).

## 7. Lower bound và upper bound khi có khóa trùng

Nếu mảng cho phép khóa trùng, cần xác định phần tử mới sẽ đứng trước hay sau các khóa bằng nó.

**Lower bound** trả về vị trí đầu tiên \(p\) sao cho \(a_p\ge x\). Chèn tại đây đặt \(x\) trước các khóa bằng nó.

**Upper bound** trả về vị trí đầu tiên \(p\) sao cho \(a_p>x\). Chèn tại đây đặt \(x\) sau các khóa bằng nó.

Mã tìm upper bound:

~~~python
def upper_bound(a, x):
    lo, hi = 0, len(a)

    while lo < hi:
        mid = (lo + hi) // 2

        if a[mid] <= x:
            lo = mid + 1
        else:
            hi = mid

    return lo
~~~

Cả hai cách đều dùng \(O(\log n)\) phép so sánh. Số phần tử phải dịch vẫn là:

\[
M(n,p)=n-p,
\]

nhưng \(p\) có thể khác nhau khi có các khóa bằng \(x\).

Nếu cần giữ thứ tự xuất hiện ban đầu của các phần tử có cùng khóa (tính ổn định), chèn sau nhóm khóa bằng nhau bằng **upper bound** là lựa chọn phù hợp. Nếu chỉ cần duy trì thứ tự không giảm mà không yêu cầu ổn định, có thể dùng một trong hai quy ước.

## 8. Chi phí tốt nhất, xấu nhất và trung bình

Chi phí chèn phụ thuộc vị trí \(p\), vì vậy chỉ ghi một con số mà không nêu trường hợp có thể gây hiểu nhầm.

| Trường hợp | Vị trí \(p\) | Dịch chuyển | Tổng với binary search |
|---|---:|---:|---:|
| Chèn đầu | 0 | \(n\) | \(\Theta(n)\) |
| Chèn gần giữa | khoảng \(n/2\) | khoảng \(n/2\) | \(\Theta(n)\) |
| Chèn cuối | \(n\) | 0 | \(O(\log n)\) |
| Vị trí bất kỳ | \(0\le p\le n\) | \(n-p\) | \(O(\log n+n-p)\) |

### Kỳ vọng nếu vị trí chèn phân bố đều

Giả sử vị trí chèn \(p\) phân bố đều trên \(n+1\) vị trí từ 0 đến \(n\). Số phần tử phải dịch kỳ vọng là:

\[
\begin{aligned}
\mathbb{E}[M]
&=\frac1{n+1}\sum_{p=0}^{n}(n-p)\\
&=\frac1{n+1}(n+(n-1)+\cdots+0)\\
&=\frac{n}{2}.
\end{aligned}
\]

Do đó:

\[
\mathbb{E}[M]=\Theta(n).
\]

Với tìm kiếm nhị phân, phần tìm vị trí chỉ cần \(O(\log n)\), nhưng số dịch chuyển kỳ vọng vẫn tuyến tính. Tổng chi phí kỳ vọng là \(\Theta(n)\).

Giả định phân bố đều vị trí là một mô hình cụ thể, chẳng hạn khóa mới có thứ hạng gần như đồng đều trong miền khóa. Với phân phối dữ liệu khác, kỳ vọng phải được tính theo phân phối vị trí thực tế:

\[
\mathbb{E}[M]
=\sum_{p=0}^{n}\Pr[P=p](n-p).
\]

Nếu phần lớn khóa mới lớn hơn mọi khóa hiện có, vị trí thường gần \(n\) và chi phí dịch chuyển nhỏ. Nếu khóa mới thường nhỏ hơn các khóa hiện có, vị trí gần đầu và chi phí lớn.

## 9. Nhiều lần chèn có thể tạo tổng chi phí bậc hai

Một thao tác chèn có thể cần \(O(n)\) dịch chuyển. Nếu chèn nhiều phần tử, cần cộng số dịch chuyển qua từng lần, vì kích thước mảng tăng dần.

Giả sử bắt đầu từ mảng rỗng và chèn \(n\) khóa phân biệt.

### Chèn theo thứ tự tăng dần

Mỗi khóa mới lớn hơn tất cả khóa đã có, nên được nối vào cuối. Không có phần tử cũ phải dịch:

\[
M_{\mathrm{total}}=0.
\]

Nếu dùng tìm kiếm nhị phân để tìm vị trí, tổng số phép so sánh qua \(n\) lần chèn là \(O(n\log n)\). Nếu kiểm tra phần tử cuối và nối trực tiếp, tổng thời gian chèn có thể là \(O(n)\) về thao tác mảng động theo chi phí khấu hao.

### Chèn theo thứ tự giảm dần

Mỗi khóa mới nhỏ hơn tất cả khóa đã có, nên phải chèn vào đầu. Lần đầu dịch 0 phần tử; lần tiếp theo dịch 1; rồi 2; và tiếp tục.

\[
\begin{aligned}
M_{\mathrm{total}}
&=0+1+2+\cdots+(n-1)\\
&=\frac{n(n-1)}2\\
&=\Theta(n^2).
\end{aligned}
\]

Tìm kiếm nhị phân chỉ làm phần tìm vị trí nhanh hơn; nó không giảm tổng số phần tử phải dịch.

### Thứ tự chèn ngẫu nhiên

Nếu thứ tự chèn là một hoán vị ngẫu nhiên đồng xác suất của \(n\) khóa phân biệt, ở lần chèn thứ \(t+1\), vị trí tương đối của khóa mới trong \(t+1\) khóa có thể xem là đồng đều. Số phần tử cũ đứng sau vị trí chèn có kỳ vọng \(t/2\).

Tổng số dịch chuyển kỳ vọng:

\[
\begin{aligned}
\mathbb{E}[M_{\mathrm{total}}]
&=\sum_{t=0}^{n-1}\frac t2\\
&=\frac{n(n-1)}4\\
&=\Theta(n^2).
\end{aligned}
\]

Do đó, ngay cả khi thứ tự chèn ngẫu nhiên, việc duy trì mảng luôn được sắp xếp bằng cách chèn từng phần tử vẫn có tổng chi phí dịch chuyển kỳ vọng bậc hai.

## 10. Mảng động và chi phí mở rộng dung lượng

Mảng động thường cấp phát dung lượng lớn hơn số phần tử đang dùng. Khi còn chỗ, chèn cuối chỉ cần ghi phần tử vào ô trống. Khi hết chỗ, cấu trúc phải cấp phát vùng nhớ lớn hơn và sao chép các phần tử cũ.

Với chiến lược tăng dung lượng theo hệ số cố định, chẳng hạn nhân đôi:

- Một lần mở rộng có thể tốn \(\Theta(n)\) do sao chép.
- Qua một chuỗi \(n\) lần nối cuối, tổng số phần tử được sao chép do mở rộng có thể là \(O(n)\).
- Vì vậy, chi phí mở rộng được phân bổ theo khấu hao (amortized), và thao tác nối cuối có chi phí \(O(1)\) khấu hao.

Nhưng bảo đảm khấu hao của nối cuối không loại bỏ chi phí dịch chuyển khi chèn giữa mảng. Nếu chèn tại \(p\), vẫn cần dời \(n-p\) phần tử để tạo chỗ trống. Nếu lần chèn đó đồng thời kích hoạt mở rộng, việc sao chép và sắp xếp lại vùng lưu trữ cũng có thể tốn \(\Theta(n)\).

Có thể tách chi phí một lần chèn thành:

\[
T_{\mathrm{insert}}
=
T_{\mathrm{search}}
+
T_{\mathrm{shift}}
+
T_{\mathrm{resize}}.
\]

Trong đó \(T_{\mathrm{resize}}\) có thể là 0 khi còn dung lượng, hoặc \(\Theta(n)\) ở lần mở rộng. Với chèn tùy ý, \(T_{\mathrm{shift}}\) vẫn là thành phần có thể đạt \(\Theta(n)\).

## 11. Vì sao tìm kiếm nhị phân không làm chèn thành O(log n)?

Tìm kiếm nhị phân giảm số phép so sánh để tìm vị trí từ \(O(n)\) xuống \(O(\log n)\). Nhưng mảng liên tiếp có bất biến biểu diễn: các phần tử phải nằm ở những ô liền nhau theo thứ tự chỉ số.

Nếu chèn vào giữa, ô tại \(p\) đang được dùng. Muốn đặt \(x\) vào đó, ta phải chuyển \(a_{n-1}\) sang ô kế tiếp, rồi \(a_{n-2}\), tiếp tục cho đến \(a_p\). Có đúng \(n-p\) phần tử cần chuyển.

Đây là giới hạn do cách lưu trữ, không phải do thuật toán tìm vị trí. Có thể tìm \(p\) rất nhanh nhưng không thể bỏ qua việc tạo ô trống nếu vẫn muốn giữ mảng liên tiếp và không ghi đè dữ liệu.

Do đó, với mảng đã sắp xếp:

\[
T_{\mathrm{insert,worst}}(n)
=
\Theta(n)
\]

ngay cả khi dùng tìm kiếm nhị phân để xác định vị trí.

## 12. Khi nào nên dùng cấu trúc khác?

Nếu ứng dụng cần chèn và xóa thường xuyên ở nhiều vị trí, mảng đã sắp xếp có thể không phù hợp. Một số lựa chọn:

| Cấu trúc | Tìm vị trí / tìm khóa | Chèn khi đã biết vị trí | Đặc điểm |
|---|---:|---:|---|
| Mảng đã sắp xếp | \(O(\log n)\) | \(O(n)\) do dịch | Truy cập theo chỉ số nhanh, dữ liệu liên tiếp |
| Danh sách liên kết | \(O(n)\) để tìm vị trí | \(O(1)\) nếu đã có nút/vị trí | Không cần dịch phần tử, truy cập theo chỉ số chậm |
| BST tự cân bằng | \(O(\log n)\) | \(O(\log n)\) để tìm và cập nhật | Giữ thứ tự, không cần dịch một đoạn mảng |
| Skip list | \(O(\log n)\) kỳ vọng | \(O(\log n)\) kỳ vọng | Cấu trúc nhiều mức, hiệu năng kỳ vọng |
| B-tree | \(O(\log n)\) theo số mức | Tùy cấu trúc, có chia nút | Phù hợp lưu trữ ngoài và truy cập theo khối |

Danh sách liên kết chỉ có thao tác chèn \(O(1)\) khi đã có tham chiếu đến vị trí cần chèn. Nếu phải tìm vị trí theo giá trị trong danh sách chưa có chỉ mục, việc tìm vẫn tốn \(O(n)\).

BST tự cân bằng hoặc skip list phù hợp khi cần duy trì thứ tự và cập nhật thường xuyên. Mảng đã sắp xếp vẫn hữu ích khi tìm kiếm và truy cập theo chỉ số chiếm ưu thế, còn số lần chèn ít hoặc thường chèn ở cuối.

## 13. Quy trình phân tích thao tác chèn vào mảng đã sắp xếp

Khi phân tích một thao tác chèn, hãy làm theo trình tự:

1. **Xác định quy ước thứ tự:** tăng dần hay giảm dần; có cho phép khóa trùng không?
2. **Xác định vị trí chèn \(p\):** dùng lower bound, upper bound hay quy tắc khác?
3. **Đếm số phần tử phía sau:** với mảng tăng dần, số dịch chuyển là \(n-p\).
4. **Phân tích tìm vị trí:** tìm tuyến tính \(O(n)\), tìm nhị phân \(O(\log n)\), hoặc tận dụng thông tin sẵn có.
5. **Cộng chi phí dịch chuyển:** không bỏ qua thao tác ghi/dời phần tử.
6. **Kiểm tra dung lượng:** nếu mảng động đầy, tính thêm chi phí mở rộng và sao chép.
7. **Xét phân phối vị trí:** khi cần trung bình, dùng \(\sum_p\Pr[P=p](n-p)\).
8. **Nếu có nhiều lần chèn:** cộng số dịch chuyển theo kích thước mảng tại từng thời điểm.
9. **Đánh giá yêu cầu sử dụng:** nếu chèn giữa diễn ra thường xuyên, cân nhắc cấu trúc khác.

Công thức tổng quát cho một lần chèn bằng tìm kiếm nhị phân là:

\[
\boxed{
T(n,p)=O(\log(n+1)+n-p)
}
\]

với giả định mỗi lần dịch một phần tử tốn thời gian hằng số và chưa tính một lần mở rộng dung lượng riêng lẻ.

## 14. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu chính xác |
|---|---|
| Mảng đã sắp xếp thì chèn luôn là \(O(\log n)\). | \(O(\log n)\) chỉ là chi phí tìm vị trí bằng binary search; dịch chuyển có thể là \(O(n)\). |
| Chèn ở đâu cũng phải dịch toàn bộ mảng. | Chỉ các phần tử từ vị trí chèn đến cuối mảng phải dịch; số lượng là \(n-p\). |
| Chèn cuối và chèn đầu có cùng chi phí dịch. | Chèn cuối dịch 0 phần tử; chèn đầu dịch \(n\) phần tử. |
| Tìm tuyến tính luôn chậm hơn tìm nhị phân cho toàn thao tác. | Tìm tuyến tính có thể dừng sớm và có truy cập tuần tự; tổng chi phí còn phụ thuộc vị trí và dịch chuyển. |
| Mảng động làm chèn giữa có chi phí khấu hao \(O(1)\). | Khấu hao \(O(1)\) áp dụng cho nối cuối với chiến lược tăng dung lượng; chèn giữa vẫn phải dịch phần tử. |
| Mỗi lần chèn \(O(n)\) nghĩa là \(n\) lần chèn chỉ \(O(n)\). | Tổng chi phí nhiều lần chèn phải cộng theo kích thước từng thời điểm; có thể là \(\Theta(n^2)\). |
| Danh sách liên kết luôn chèn theo giá trị trong \(O(1)\). | Chỉ chèn \(O(1)\) khi đã biết vị trí; tìm vị trí vẫn có thể tốn \(O(n)\). |
| Có thể bỏ qua chi phí dịch chuyển vì chỉ là phép gán. | Mỗi phần tử phải được chuyển sang ô khác; tổng số lần ghi có thể tuyến tính theo \(n\). |

Khi chèn vào mảng đã sắp xếp, hãy tách rõ chi phí tìm vị trí và chi phí tạo chỗ trống. Tìm kiếm nhị phân chỉ cần \(O(\log n)\) phép so sánh, nhưng chèn tại vị trí \(p\) vẫn dịch \(n-p\) phần tử. Chèn cuối có thể rất rẻ, còn chèn đầu hoặc chèn nhiều khóa theo thứ tự giảm dần có tổng chi phí bậc hai. Nếu cập nhật ở giữa diễn ra thường xuyên, cần cân nhắc cấu trúc dữ liệu hỗ trợ chèn mà không phải dịch cả đoạn liên tiếp.
