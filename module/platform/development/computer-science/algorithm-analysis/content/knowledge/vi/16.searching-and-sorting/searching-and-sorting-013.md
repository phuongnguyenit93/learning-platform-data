# Quickselect: chỉ theo nhánh chứa hạng cần tìm

*Chương: Tìm kiếm và sắp xếp*

Nhiều bài toán không cần sắp xếp toàn bộ dữ liệu. Ta có thể chỉ cần phần tử nhỏ thứ \(k\), phần tử lớn thứ \(k\), trung vị hoặc một phân vị. Sắp xếp toàn bộ mảng rồi lấy phần tử ở vị trí cần tìm giải quyết được bài toán, nhưng thường làm nhiều công việc hơn mức cần thiết.

**Quickselect** dùng phép phân hoạch tương tự Quicksort. Sau khi chọn một pivot và phân hoạch mảng, ta biết pivot đang đứng ở hạng nào nếu xét thứ tự tăng dần. Nếu pivot đúng hạng cần tìm, thuật toán kết thúc. Nếu chưa đúng, ta chỉ tiếp tục trên một phía có thể chứa hạng đó. Phía còn lại bị loại khỏi phần tìm kiếm.

Với pivot ngẫu nhiên, Quickselect có thời gian kỳ vọng \(O(n)\), trong khi trường hợp xấu nhất vẫn là \(O(n^2)\). Điểm tạo nên khác biệt với Quicksort là Quickselect chỉ đệ quy hoặc lặp trên **một nhánh chứa hạng cần tìm**, thay vì xử lý cả hai nhánh.

Bài học thuộc module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**. Module nghiên cứu tính đúng đắn, thời gian và bộ nhớ của thuật toán bằng ký pháp tiệm cận, phân tích vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất; đồng thời kết hợp cận dưới, độ khó, thuật toán song song, chi phí I/O và đo thực nghiệm để đánh giá giải pháp theo quy mô đầu vào. Quickselect là ví dụ điển hình cho việc dùng cấu trúc đầu vào và yêu cầu đầu ra để tránh sắp xếp những phần dữ liệu không cần thiết.

## 1. Bài toán chọn phần tử theo hạng

Cho mảng gồm \(n\) phần tử có thể so sánh được. Bài toán selection yêu cầu tìm phần tử đứng ở hạng \(k\) trong thứ tự tăng dần.

Ta cần phân biệt hai quy ước:

- **Hạng 1-based:** phần tử nhỏ thứ nhất có hạng \(1\), phần tử nhỏ thứ \(n\) có hạng \(n\).
- **Chỉ số 0-based:** phần tử nhỏ nhất nằm ở chỉ số \(0\), phần tử lớn nhất ở chỉ số \(n-1\) sau khi sắp xếp.

Trong bài này, công thức và mã Python dùng chỉ số \(k\) theo quy ước 0-based, tức:

\[
0\le k<n.
\]

Nếu đề bài yêu cầu phần tử nhỏ thứ \(r\) theo hạng 1-based, ta truyền \(k=r-1\).

Ví dụ:

\[
A=[9,2,7,4,5].
\]

Khi sắp xếp, ta được:

\[
[2,4,5,7,9].
\]

Phần tử nhỏ thứ ba là 5, tương ứng chỉ số 2 theo quy ước 0-based.

## 2. Vì sao không cần sắp xếp toàn bộ?

Một thuật toán sắp xếp so sánh tổng quát thường cần \(O(n\log n)\) thời gian trong trường hợp tốt hoặc trung bình điển hình, và các thuật toán sắp xếp so sánh có cận dưới \(\Omega(n\log n)\) cho việc xuất toàn bộ thứ tự.

Nhưng nếu chỉ cần một hạng, ta không cần biết thứ tự chính xác giữa mọi phần tử ở cùng một phía của đáp án. Ta chỉ cần xác định:

- Những phần tử chắc chắn nhỏ hơn phần tử cần tìm.
- Phần tử hoặc nhóm phần tử chứa hạng cần tìm.
- Những phần tử chắc chắn lớn hơn phần tử cần tìm.

Quickselect tạo ra thông tin phân hoạch này từng bước. Mỗi bước loại bỏ một phía khỏi phạm vi tìm kiếm và chỉ tiếp tục ở phía còn lại.

Ví dụ, nếu pivot sau phân hoạch có 40 phần tử nhỏ hơn nó, thì pivot đứng ở hạng 41 theo 1-based khi các khóa phân biệt. Nếu ta cần hạng 10, chỉ phía trái còn có thể chứa đáp án. Không cần sắp xếp 59 phần tử ở phía phải.

## 3. Phân hoạch quanh pivot

Chọn một phần tử làm **pivot**. Phân hoạch sắp xếp lại các phần tử sao cho:

- Các phần tử nhỏ hơn pivot nằm về phía trái.
- Pivot hoặc vùng bằng pivot nằm ở giữa.
- Các phần tử lớn hơn pivot nằm về phía phải.

Phân hoạch không cần sắp xếp các phần tử bên trong từng vùng. Nó chỉ cần bảo đảm quan hệ giữa các vùng.

Với các phần tử phân biệt, một phép phân hoạch hai phía có thể tạo:

~~~text
        nhỏ hơn pivot | pivot | lớn hơn pivot
        --------------+-------+---------------
          A[lo .. q-1]   A[q]    A[q+1 .. hi]
~~~

Khi đó, số phần tử bên trái là \(q-lo\). Nếu dùng chỉ số toàn cục 0-based, pivot ở chỉ số \(q\) chính là phần tử nhỏ thứ \(q+1\) trong mảng hiện tại và cũng có hạng tương ứng trong mảng ban đầu nếu các phần tử đã loại ở những bước trước được xét theo bất biến phân hoạch.

Với phần tử trùng nhau, cần xử lý vùng bằng pivot rõ ràng hơn. Phần tiếp theo trình bày cách phân hoạch ba vùng để tránh lặp vô ích trên các giá trị bằng nhau.

## 4. Quickselect chỉ giữ nhánh chứa hạng cần tìm

Sau khi phân hoạch quanh pivot, có ba khả năng:

1. Hạng cần tìm nằm trong vùng pivot: trả về giá trị pivot.
2. Hạng cần tìm nhỏ hơn vùng pivot: chỉ tiếp tục ở vùng trái.
3. Hạng cần tìm lớn hơn vùng pivot: chỉ tiếp tục ở vùng phải.

Đây là quyết định cốt lõi của Quickselect. Quicksort phải sắp xếp cả vùng trái và vùng phải; Quickselect chỉ xử lý vùng có thể chứa đáp án.

Nếu pivot có đúng \(L\) phần tử nhỏ hơn nó và không có phần tử bằng nó khác, pivot có hạng \(L+1\). Với hạng 1-based \(r\):

- Nếu \(r=L+1\), đã tìm thấy.
- Nếu \(r\le L\), tìm trong vùng trái.
- Nếu \(r>L+1\), tìm trong vùng phải với hạng mới \(r-(L+1)\).

Việc điều chỉnh hạng ở nhánh phải rất quan trọng. Các phần tử ở vùng trái và pivot đã được xác định nhỏ hơn đáp án, nên chúng không còn nằm trong bài toán con.

## 5. Phân hoạch ba vùng để xử lý phần tử trùng

Nếu dữ liệu có nhiều giá trị trùng nhau, phân hoạch hai phía đơn giản có thể tiếp tục xử lý một vùng lớn chứa các phần tử bằng pivot. Ta dùng phân hoạch ba vùng:

\[
A[lo\ldots lt-1]<p,
\]

\[
A[lt\ldots gt-1]=p,
\]

\[
A[gt\ldots hi-1]>p.
\]

Ở đây \(p\) là pivot, còn khoảng chỉ số được viết theo dạng nửa mở \([lo,hi)\).

Sau phân hoạch:

- Nếu \(k<lt\), hạng cần tìm nằm ở vùng nhỏ hơn pivot.
- Nếu \(lt\le k<gt\), phần tử ở hạng \(k\) bằng pivot; trả về pivot.
- Nếu \(k\ge gt\), hạng cần tìm nằm ở vùng lớn hơn pivot.

Đối với nhánh phải, có thể giữ nguyên chỉ số toàn cục \(k\) nếu tiếp tục dùng mảng gốc và khoảng \([lo,hi)\). Nếu chuyển sang một mảng con mới, phải trừ đi số phần tử ở vùng nhỏ hơn và vùng bằng pivot.

Phân hoạch ba vùng đặc biệt hữu ích khi có nhiều phần tử giống nhau, chẳng hạn dữ liệu có miền giá trị nhỏ hoặc có nhiều bản ghi cùng khóa.

## 6. Thuật toán phân hoạch ba vùng

Ta duy trì ba chỉ số:

- \(lt\): vị trí đầu tiên của vùng bằng pivot.
- \(i\): phần tử hiện tại cần phân loại.
- \(gt\): vị trí bắt đầu của vùng lớn hơn pivot.

Ban đầu:

\[
lt=i=lo,\qquad gt=hi.
\]

Trong khi \(i<gt\):

- Nếu \(A[i]<p\), đổi \(A[i]\) với \(A[lt]\), rồi tăng cả \(lt\) và \(i\).
- Nếu \(A[i]>p\), giảm \(gt\), đổi \(A[i]\) với \(A[gt]\), nhưng không tăng \(i\), vì phần tử vừa đổi vào vị trí \(i\) chưa được kiểm tra.
- Nếu \(A[i]=p\), chỉ tăng \(i\).

Mã giả:

~~~text
partition_three_way(A, lo, hi, pivot):
    lt = lo
    i = lo
    gt = hi

    while i < gt:
        if A[i] < pivot:
            swap(A[lt], A[i])
            lt = lt + 1
            i = i + 1
        else if A[i] > pivot:
            gt = gt - 1
            swap(A[i], A[gt])
        else:
            i = i + 1

    return (lt, gt)
~~~

### 6.1. Bất biến của phân hoạch

Trong suốt vòng lặp, ta duy trì:

- \(A[lo\ldots lt-1]\) chứa các phần tử nhỏ hơn pivot.
- \(A[lt\ldots i-1]\) chứa các phần tử bằng pivot.
- \(A[i\ldots gt-1]\) chưa được phân loại.
- \(A[gt\ldots hi-1]\) chứa các phần tử lớn hơn pivot.

Mỗi bước làm vùng chưa phân loại ngắn đi ít nhất một phần tử:

- Nhánh nhỏ hơn tăng \(i\).
- Nhánh bằng tăng \(i\).
- Nhánh lớn hơn giảm \(gt\).

Do đó vòng lặp kết thúc khi \(i=gt\). Khi kết thúc, vùng chưa phân loại rỗng và ba vùng có tính chất mong muốn.

Mỗi phần tử được xét một số lần hằng số, nên phân hoạch tốn:

\[
T_{\mathrm{partition}}(m)=\Theta(m),
\]

với \(m=hi-lo\) là kích thước đoạn đang xét.

## 7. Cài đặt Quickselect lặp với pivot ngẫu nhiên

Mã Python sau tìm phần tử nhỏ thứ \(k+1\), trong đó \(k\) là chỉ số 0-based. Hàm thay đổi thứ tự phần tử trong danh sách đầu vào.

~~~python
import random

def quickselect(a, k):
    if not 0 <= k < len(a):
        raise IndexError("k nằm ngoài phạm vi")

    lo, hi = 0, len(a)

    while True:
        pivot = a[random.randrange(lo, hi)]
        lt = lo
        i = lo
        gt = hi

        while i < gt:
            if a[i] < pivot:
                a[lt], a[i] = a[i], a[lt]
                lt += 1
                i += 1
            elif a[i] > pivot:
                gt -= 1
                a[i], a[gt] = a[gt], a[i]
            else:
                i += 1

        if k < lt:
            hi = lt
        elif k >= gt:
            lo = gt
        else:
            return pivot
~~~

Trong cài đặt này:

- Khoảng đang xét luôn là \([lo,hi)\).
- \(k\) là chỉ số trong mảng ban đầu, không thay đổi khi thu hẹp khoảng.
- Phân hoạch ba vùng xử lý cả khóa trùng.
- Mỗi vòng lặp chỉ giữ một vùng trái hoặc phải.
- Nếu \(k\) nằm trong vùng bằng pivot, giá trị cần tìm đã được xác định.

Vì dùng vòng lặp, cài đặt không tạo ngăn xếp đệ quy. Ngoài mảng đầu vào, nó chỉ cần một số biến chỉ số và pivot, nên bộ nhớ phụ trợ là \(O(1)\).

## 8. Ví dụ chạy Quickselect

Xét:

\[
A=[9,2,7,4,5,2,8],\qquad k=3.
\]

Ta cần phần tử nhỏ thứ tư theo thứ tự tăng dần. Mảng đã sắp xếp sẽ là:

\[
[2,2,4,5,7,8,9],
\]

nên đáp án là 5.

Giả sử pivot đầu tiên được chọn là 7. Sau phân hoạch ba vùng:

- Vùng nhỏ hơn 7 chứa \([2,4,5,2]\), có 4 phần tử.
- Vùng bằng 7 chứa \([7]\).
- Vùng lớn hơn 7 chứa \([9,8]\).

Vùng nhỏ hơn chiếm các chỉ số 0 đến 3. Vì \(k=3\), hạng cần tìm vẫn nằm trong vùng này. Ta loại bỏ vùng bằng và vùng lớn hơn khỏi phạm vi tìm kiếm.

Trong đoạn còn lại, giả sử pivot tiếp theo là 4. Phân hoạch cho vùng nhỏ hơn \([2,2]\), vùng bằng \([4]\), vùng lớn hơn \([5]\). Chỉ số \(k=3\) nằm trong vùng lớn hơn, nên đáp án thuộc vùng chứa 5. Đoạn đang xét lúc này chỉ còn một phần tử, và Quickselect trả về 5.

Các phần tử trong vùng nhỏ hơn hoặc lớn hơn chưa cần được sắp xếp hoàn chỉnh. Thuật toán chỉ tạo đủ thông tin để xác định vùng chứa hạng cần tìm.

## 9. Chứng minh tính đúng đắn của Quickselect

Ta xét cài đặt dùng phân hoạch ba vùng và chỉ số toàn cục \(k\).

**Bất biến trước mỗi vòng lặp ngoài:** phần tử có hạng \(k\) trong toàn bộ mảng nằm trong đoạn hiện tại \(A[lo\ldots hi-1]\). Mọi phần tử đã loại ở bên trái đều nhỏ hơn mọi phần tử trong đoạn còn lại; mọi phần tử đã loại ở bên phải đều lớn hơn mọi phần tử trong đoạn còn lại, theo các quan hệ phân hoạch được thiết lập ở những vòng trước.

### 9.1. Khởi tạo

Ban đầu \(lo=0\), \(hi=n\), nên đoạn hiện tại chứa toàn bộ mảng. Chắc chắn phần tử có chỉ số thứ tự \(k\) nằm trong đoạn đó. Bất biến đúng.

### 9.2. Duy trì

Phân hoạch đoạn hiện tại thành ba vùng:

\[
L=\{x:x<p\},\quad E=\{x:x=p\},\quad G=\{x:x>p\}.
\]

Gọi \(lt\) và \(gt\) là hai ranh giới vùng bằng.

- Nếu \(k<lt\), có ít nhất \(lt-lo\) phần tử nhỏ hơn pivot. Hạng \(k\) phải nằm trong vùng trái; loại hai vùng còn lại không thể loại đáp án.
- Nếu \(lt\le k<gt\), có đúng \(lt-lo\) phần tử nhỏ hơn pivot và vùng bằng chiếm các hạng từ \(lt\) đến \(gt-1\). Do đó phần tử ở hạng \(k\) bằng pivot.
- Nếu \(k\ge gt\), tất cả phần tử trong vùng trái và vùng bằng đều không lớn hơn pivot và có tổng cộng \(gt-lo\) phần tử. Hạng \(k\) phải nằm trong vùng phải.

Trong hai trường hợp chưa tìm thấy đáp án, thuật toán cập nhật \([lo,hi)\) thành đúng vùng chứa hạng \(k\). Bất biến được duy trì.

### 9.3. Kết thúc

Mỗi lần phân hoạch, nếu chưa trả về, đoạn đang xét giảm kích thước ít nhất một phần tử vì pivot xuất hiện trong đoạn và toàn bộ vùng bằng pivot bị loại. Kích thước là số nguyên không âm nên thuật toán cuối cùng dừng.

Khi \(k\) nằm trong vùng bằng pivot, giá trị trả về bằng phần tử ở hạng cần tìm. Do đó Quickselect đúng.

## 10. Truy hồi thời gian của Quickselect

Giả sử đoạn hiện tại có \(m\) phần tử. Một lần phân hoạch tốn \(\Theta(m)\). Sau phân hoạch, thuật toán chỉ tiếp tục trên một phía có kích thước \(m'\):

\[
T(m)=T(m')+\Theta(m).
\]

Khác với Quicksort:

\[
T_{\mathrm{quickselect}}(m)
\]

chỉ có một lời gọi con, còn Quicksort có hai lời gọi con cần được cộng lại.

Nếu pivot chia đoạn gần giữa, phía được giữ có kích thước không vượt khoảng \(m/2\), dẫn đến:

\[
T(m)=T(m/2)+\Theta(m)=\Theta(m).
\]

Nếu pivot luôn nằm ở một đầu và phía được giữ có \(m-1\) phần tử:

\[
T(m)=T(m-1)+\Theta(m)=\Theta(m^2).
\]

Vì vậy chất lượng pivot ảnh hưởng trực tiếp đến số phần tử còn lại sau mỗi lần phân hoạch.

## 11. Trường hợp tốt nhất

Trường hợp tốt nhất xảy ra khi pivot ở đúng hạng cần tìm ngay trong lần phân hoạch đầu tiên. Thuật toán chỉ cần quét đoạn hiện tại để phân hoạch rồi trả về:

\[
T_{\mathrm{best}}(n)=\Theta(n).
\]

Ngay cả trong trường hợp này, thuật toán vẫn phải xem xét các phần tử để xác định quan hệ với pivot. Vì thế thời gian không thể là \(O(1)\) đối với bài toán selection tổng quát trên đầu vào chưa có thông tin thứ tự.

Nếu pivot không đúng hạng nhưng chia mảng cân bằng, số phần tử còn lại giảm theo tỷ lệ cố định. Tổng chi phí cũng là tuyến tính:

\[
n+\frac n2+\frac n4+\cdots=O(n).
\]

## 12. Trường hợp xấu nhất

Giả sử các phần tử phân biệt và pivot mỗi lần là phần tử nhỏ nhất hoặc lớn nhất của đoạn hiện tại, trong khi hạng cần tìm nằm ở phía còn lại. Khi đó mỗi lần chỉ loại được một phần tử.

Truy hồi:

\[
T(n)=T(n-1)+cn
\]

với \(c>0\). Khai triển:

\[
\begin{aligned}
T(n)
&=cn+c(n-1)+c(n-2)+\cdots+c\\
&=c\sum_{i=1}^{n}i\\
&=\Theta(n^2).
\end{aligned}
\]

Vì vậy:

\[
\boxed{T_{\mathrm{worst}}(n)=\Theta(n^2).}
\]

Pivot chọn cố định ở đầu hoặc cuối mảng có thể gặp trường hợp này trên dữ liệu đã có thứ tự. Chọn pivot ngẫu nhiên làm giảm nguy cơ gặp chuỗi lựa chọn xấu, nhưng không loại bỏ cận xấu nhất trên mọi kết quả ngẫu nhiên.

## 13. Pivot ngẫu nhiên và thời gian kỳ vọng tuyến tính

Quickselect ngẫu nhiên chọn một chỉ số đều trong đoạn hiện tại rồi dùng phần tử tại đó làm pivot. Với mọi đầu vào cố định, thứ hạng của pivot được chọn là đều trên các vị trí của đoạn hiện tại.

Ta có thể chứng minh thời gian kỳ vọng tuyến tính bằng cách chia các lần phân hoạch thành các giai đoạn.

Gọi đoạn hiện tại có \(m\) phần tử. Một pivot được xem là **tốt** nếu hạng của nó nằm trong khoảng giữa, chẳng hạn từ khoảng \(m/4\) đến \(3m/4\). Khi đó, bất kể hạng cần tìm nằm bên nào, nhánh được giữ có không quá khoảng \(3m/4\) phần tử.

Với pivot được chọn đều, xác suất chọn một hạng ở nửa giữa này được chặn dưới bởi một hằng số dương, xấp xỉ \(1/2\) khi \(m\) đủ lớn. Các sai khác do làm tròn chỉ ảnh hưởng một số kích thước nhỏ và có thể xử lý như trường hợp cơ sở.

### 13.1. Chi phí để có một pivot tốt

Trước khi gặp pivot tốt, có thể có một số pivot xấu. Tuy nhiên, mỗi lần phân hoạch trên đoạn kích thước không quá \(m\) đều tốn không quá \(cm\) cho một hằng số \(c\).

Nếu xác suất thành công mỗi lần thử được chặn dưới bởi \(p_0>0\), số lần thử kỳ vọng trước khi gặp pivot tốt không vượt một hằng số:

\[
\mathbb E[\text{số lần thử}]\le\frac1{p_0}=O(1).
\]

Do đó chi phí kỳ vọng trong một giai đoạn, tính đến pivot tốt đầu tiên, là \(O(m)\).

### 13.2. Tổng qua các giai đoạn

Sau pivot tốt, kích thước bài toán còn lại không vượt khoảng \(3m/4\). Giai đoạn tiếp theo vì vậy có chi phí kỳ vọng \(O(3m/4)\), giai đoạn sau nữa là \(O((3/4)^2m)\), và tiếp tục như vậy.

Tổng kỳ vọng bị chặn bởi:

\[
\begin{aligned}
\mathbb E[T(n)]
&\le cn+c\frac{3n}{4}
+c\left(\frac34\right)^2n+\cdots\\
&=cn\sum_{j=0}^{\infty}\left(\frac34\right)^j\\
&=4cn\\
&=O(n).
\end{aligned}
\]

Mặt khác, bài toán selection tổng quát cần đọc/xét một số lượng phần tử tuyến tính trong mô hình so sánh, nên có cận dưới \(\Omega(n)\). Vì vậy:

\[
\boxed{\mathbb E[T(n)]=\Theta(n).}
\]

Kỳ vọng ở đây lấy theo các lựa chọn pivot ngẫu nhiên, với đầu vào cố định tùy ý. Đây là bảo đảm kỳ vọng, không phải bảo đảm rằng mọi lần chạy đều tuyến tính.

## 14. Phân biệt kỳ vọng và trường hợp xấu nhất

Với Quickselect ngẫu nhiên:

| Thước đo | Thời gian |
|---|---:|
| Tốt nhất | \(\Theta(n)\) |
| Kỳ vọng theo pivot ngẫu nhiên | \(\Theta(n)\) |
| Xấu nhất trên một chuỗi pivot | \(\Theta(n^2)\) |

Không nên viết đơn giản “Quickselect luôn chạy \(O(n)\)” nếu chưa nêu đây là cận kỳ vọng. Một chuỗi pivot liên tục cực đoan vẫn có thể làm thuật toán giảm kích thước rất chậm.

Nếu yêu cầu bảo đảm thời gian tuyến tính trong trường hợp xấu nhất, có thể dùng thuật toán chọn pivot xác định như median-of-medians, đổi lại cài đặt phức tạp và hằng số thời gian thường lớn hơn.

## 15. Median-of-medians: pivot có bảo đảm

Median-of-medians là cách chọn pivot xác định để bảo đảm mỗi lần phân hoạch loại bỏ được một tỷ lệ đủ lớn của đoạn hiện tại.

Ý tưởng cơ bản:

1. Chia \(n\) phần tử thành các nhóm nhỏ, thường mỗi nhóm 5 phần tử.
2. Sắp xếp từng nhóm và lấy trung vị của mỗi nhóm.
3. Đệ quy tìm trung vị của tập các trung vị; đó là pivot.
4. Phân hoạch toàn bộ đoạn quanh pivot.
5. Chỉ đệ quy trên phía chứa hạng cần tìm.

Việc sắp xếp từng nhóm 5 phần tử có chi phí hằng số mỗi nhóm, nên tổng chi phí của bước này là \(O(n)\).

### 15.1. Vì sao pivot đủ gần trung vị?

Gọi \(g\approx n/5\) là số nhóm. Pivot là trung vị của các trung vị nhóm. Có xấp xỉ một nửa số trung vị nhóm không nhỏ hơn pivot và một nửa không lớn hơn pivot.

Trong mỗi nhóm 5 phần tử có trung vị không nhỏ hơn pivot, ít nhất 3 phần tử của nhóm không nhỏ hơn pivot. Tương tự, trong mỗi nhóm có trung vị không lớn hơn pivot, ít nhất 3 phần tử không lớn hơn pivot.

Do đó, bỏ qua một số nhóm lẻ và nhóm không đủ 5 phần tử, có ít nhất khoảng \(3n/10-O(1)\) phần tử ở mỗi phía theo quan hệ không nhỏ hơn hoặc không lớn hơn pivot.

Sau khi phân hoạch ba vùng, phía có thể cần tiếp tục có kích thước không vượt:

\[
\frac{7n}{10}+O(1).
\]

### 15.2. Truy hồi thời gian

Để tìm pivot, ta đệ quy trên khoảng \(n/5\) trung vị. Sau phân hoạch tuyến tính, ta đệ quy thêm trên một phía có kích thước tối đa khoảng \(7n/10\):

\[
T(n)\le T(n/5)+T(7n/10+O(1))+cn.
\]

Hai kích thước đệ quy chính cộng lại:

\[
\frac n5+\frac{7n}{10}=\frac{9n}{10}<n.
\]

Vì tổng kích thước của hai bài toán con nhỏ hơn \(n\) theo một tỷ lệ cố định, thành phần tuyến tính \(cn\) đủ để chi phối tổng qua các mức. Có thể chứng minh bằng phép thế rằng:

\[
\boxed{T(n)=O(n).}
\]

Kết hợp với cận dưới \(\Omega(n)\), median-of-medians giải selection trong:

\[
\boxed{T(n)=\Theta(n)\text{ trong trường hợp xấu nhất}.}
\]

Các hằng số ẩn của phương pháp này thường lớn hơn Quickselect ngẫu nhiên, nên trong thực tế Quickselect ngẫu nhiên thường nhanh hơn trên dữ liệu thông thường.

## 16. So sánh các chiến lược chọn pivot

| Chiến lược | Ưu điểm | Hạn chế và bảo đảm |
|---|---|---|
| Phần tử đầu/cuối | Đơn giản, ít thao tác chọn pivot | Có thể suy biến thành \(\Theta(n^2)\) trên đầu vào có cấu trúc bất lợi |
| Phần tử giữa theo chỉ số | Dễ cài đặt | Không bảo đảm pivot gần trung vị theo giá trị |
| Median-of-three | Thường tránh một số trường hợp xấu đơn giản | Không bảo đảm tuyến tính worst-case |
| Ngẫu nhiên đều | Kỳ vọng \(\Theta(n)\), ít phụ thuộc thứ tự đầu vào | Worst-case vẫn \(\Theta(n^2)\) |
| Median-of-medians | Worst-case \(\Theta(n)\) | Cài đặt phức tạp, hằng số thường cao |

Median-of-three chọn trung vị trong ba phần tử được lấy mẫu, chẳng hạn đầu, giữa và cuối. Cách này là heuristic hữu ích nhưng không thay thế một chứng minh về cận xấu nhất.

## 17. Phân tích bộ nhớ

Quickselect phân hoạch tại chỗ trên mảng, nên bản thân bước phân hoạch chỉ cần một số biến tạm:

\[
S_{\mathrm{partition}}=O(1).
\]

Nếu dùng phiên bản lặp như mã ở trên, không có ngăn xếp đệ quy:

\[
S_{\mathrm{aux}}=O(1).
\]

Nếu cài đặt bằng đệ quy, mỗi lời gọi chỉ tiếp tục trên một nhánh. Độ sâu phụ thuộc chất lượng pivot:

- Với các lần chia tương đối cân bằng, độ sâu thường \(O(\log n)\).
- Trường hợp xấu nhất có thể là \(O(n)\).

Nếu hàm tạo bản sao của mảng để giữ nguyên dữ liệu đầu vào, cần thêm \(O(n)\) bộ nhớ. Cận \(O(1)\) chỉ nói về bộ nhớ phụ trợ của thuật toán phân hoạch tại chỗ, không tính bản sao do API tạo ra.

## 18. Quickselect và Quicksort khác nhau ở đâu?

Hai thuật toán dùng cùng ý tưởng phân hoạch, nhưng mục tiêu khác nhau:

| Đặc điểm | Quickselect | Quicksort |
|---|---|---|
| Mục tiêu | Tìm một hạng | Sắp xếp toàn bộ |
| Sau partition | Chọn một vùng để tiếp tục | Xử lý cả hai vùng |
| Số nhánh đệ quy | Một nhánh | Hai nhánh (trong cách cài đặt chuẩn) |
| Thời gian kỳ vọng | \(\Theta(n)\) với pivot ngẫu nhiên | \(\Theta(n\log n)\) với pivot phù hợp |
| Worst-case cổ điển | \(\Theta(n^2)\) | \(\Theta(n^2)\) |
| Kết quả | Một phần tử đúng hạng; hai phía chỉ được phân hoạch | Toàn bộ mảng có thứ tự |

Sau Quickselect, không được giả định vùng trái đã sắp xếp hoặc vùng phải đã sắp xếp. Ta chỉ biết mọi phần tử ở vùng trái không lớn hơn các phần tử trong vùng bằng và vùng phải, theo quan hệ partition.

## 19. Xử lý khóa trùng và hạng trong đa tập

Nếu mảng có giá trị trùng, hạng được tính trên **đa tập**: mỗi lần xuất hiện của một giá trị chiếm một vị trí trong thứ tự đã sắp xếp.

Ví dụ:

\[
A=[4,2,4,1,4,3].
\]

Thứ tự tăng dần là:

\[
[1,2,3,4,4,4].
\]

Các hạng 4, 5 và 6 đều có giá trị 4. Phân hoạch ba vùng gom toàn bộ giá trị bằng pivot vào một vùng, nên nếu \(k\) nằm trong vùng đó, Quickselect trả về ngay mà không cần chọn riêng một bản sao.

Nếu chỉ dùng phân hoạch hai phía không xử lý bằng pivot rõ ràng, dữ liệu có nhiều khóa trùng có thể làm thuật toán tiếp tục lặp trên vùng rất lớn. Phân hoạch ba vùng giúp loại toàn bộ khối bằng pivot trong một lượt.

## 20. Chọn phần tử lớn thứ k

Để tìm phần tử lớn thứ \(r\) theo hạng 1-based, có thể:

- Sắp xếp theo thứ tự giảm dần và lấy vị trí \(r-1\).
- Dùng Quickselect theo thứ tự tăng dần với chỉ số:

\[
k=n-r.
\]

Ví dụ, phần tử lớn thứ nhất là phần tử nhỏ thứ \(n\), có chỉ số \(n-1\) trong thứ tự tăng dần. Phần tử lớn thứ \(r\) tương ứng chỉ số \(n-r\).

Khi dữ liệu có phần tử trùng, quy tắc hạng vẫn tính từng lần xuất hiện. Nếu đề bài muốn giá trị phân biệt thứ \(r\), đó là bài toán khác và cần loại trùng hoặc định nghĩa thứ tự phân biệt rõ ràng.

## 21. Ứng dụng của Quickselect

Quickselect hữu ích khi chỉ cần một thống kê thứ tự:

- **Trung vị:** với \(n\) lẻ, chọn \(k=\lfloor n/2\rfloor\); với \(n\) chẵn, có thể chọn hai hạng giữa rồi kết hợp theo định nghĩa trung vị.
- **Phân vị:** chọn phần tử tại hạng tương ứng với tỷ lệ mong muốn.
- **Top-k:** tìm ngưỡng phần tử lớn thứ \(k\), sau đó lấy các phần tử thuộc phía phù hợp.
- **Ngưỡng cắt dữ liệu:** tìm giá trị phân vị để chia dữ liệu thành các nhóm.
- **Thống kê bền vững:** trung vị thường ít nhạy với ngoại lệ hơn trung bình cộng.

Nếu cần xuất toàn bộ top-k theo thứ tự, sau khi Quickselect xác định ranh giới ta vẫn cần sắp xếp \(k\) phần tử được chọn, với chi phí bổ sung thường là \(O(k\log k)\). Nếu chỉ cần tập top-k không có thứ tự, bước sắp xếp bổ sung có thể không cần thiết.

## 22. Cận dưới của bài toán selection

Trong mô hình so sánh, tìm phần tử nhỏ nhất cần ít nhất \(n-1\) phép so sánh trong trường hợp xấu nhất: mỗi phần tử ngoài phần tử nhỏ nhất phải bị chứng minh thua ít nhất một đối thủ.

Bài toán selection tổng quát cũng có cận dưới tuyến tính \(\Omega(n)\) trong mô hình so sánh. Trực giác là thuật toán phải thu thập đủ thông tin từ một phần tuyến tính của đầu vào để loại trừ khả năng một phần tử chưa xét làm thay đổi hạng cần tìm.

Vì Quickselect ngẫu nhiên có thời gian kỳ vọng \(O(n)\), nó đạt cận tối ưu về bậc tăng trưởng trong kỳ vọng:

\[
\mathbb E[T(n)]=\Theta(n).
\]

Median-of-medians cũng đạt cận tuyến tính trong trường hợp xấu nhất. Không thuật toán selection tổng quát nào có thể có thời gian \(o(n)\) trong mô hình so sánh cho mọi đầu vào.

## 23. Những lỗi thường gặp

| Lỗi | Vì sao sai | Cách sửa |
|---|---|---|
| Gọi Quickselect là một thuật toán sắp xếp | Hai phía sau partition chưa được sắp xếp | Nêu rõ thuật toán chỉ tìm một hạng |
| Đệ quy trên cả hai phía | Biến Quickselect thành công việc gần Quicksort | Chỉ giữ nhánh chứa hạng cần tìm |
| Quên điều chỉnh hạng khi tạo mảng con mới | Hạng trong mảng con khác hạng toàn cục | Trừ số phần tử đã loại ở bên trái |
| Nhầm chỉ số 0-based với hạng 1-based | Có thể trả về phần tử lệch một vị trí | Chuyển \(k=r-1\) hoặc \(k=n-r\) rõ ràng |
| Không xử lý vùng bằng pivot | Nhiều khóa trùng có thể làm phân hoạch kém hiệu quả | Dùng partition ba vùng |
| Tuyên bố Quickselect luôn \(O(n)\) | Đó là cận kỳ vọng với pivot ngẫu nhiên, không phải worst-case | Nêu riêng expected và worst-case |
| Nghĩ median-of-three bảo đảm worst-case tuyến tính | Đây chỉ là heuristic chọn pivot | Dùng median-of-medians nếu cần bảo đảm |
| Cho rằng pivot ngẫu nhiên làm mọi lần chạy tuyến tính | Vẫn có chuỗi lựa chọn pivot xấu | Phân biệt kỳ vọng với từng lần chạy |
| Bỏ qua chi phí sao chép đầu vào | Bản sao cần \(O(n)\) bộ nhớ | Nêu rõ API sửa tại chỗ hay tạo bản sao |

## 24. Bài tập tự kiểm tra

### Bài 1

Cho mảng \([8,3,6,1,5]\). Phần tử nhỏ thứ ba theo hạng 1-based là gì?

**Đáp án:** Thứ tự tăng dần là \([1,3,5,6,8]\), nên phần tử nhỏ thứ ba là 5.

### Bài 2

Một lần phân hoạch ba vùng trả về \(lt=4\), \(gt=7\). Với chỉ số đích \(k=5\), Quickselect làm gì?

**Đáp án:** Vì \(4\le5<7\), \(k\) nằm trong vùng bằng pivot. Trả về pivot ngay.

### Bài 3

Với cùng kết quả phân hoạch \(lt=4\), \(gt=7\), nếu \(k=2\), vùng nào được giữ?

**Đáp án:** Giữ vùng trái và đặt \(hi=lt=4\).

### Bài 4

Nếu \(k=8\) và \(gt=7\), vùng nào được giữ trong cài đặt dùng chỉ số toàn cục?

**Đáp án:** Giữ vùng phải và đặt \(lo=gt=7\); chỉ số \(k\) giữ nguyên.

### Bài 5

Nếu pivot luôn là phần tử nhỏ nhất và hạng cần tìm là phần tử lớn nhất, truy hồi thời gian có dạng nào?

**Đáp án:** \(T(n)=T(n-1)+\Theta(n)\), nên thời gian là \(\Theta(n^2)\).

### Bài 6

Vì sao Quickselect ngẫu nhiên có thời gian kỳ vọng \(O(n)\) dù worst-case là \(O(n^2)\)?

**Đáp án:** Với xác suất hằng số, pivot nằm ở vùng giữa và làm kích thước nhánh được giữ giảm theo một tỷ lệ cố định. Số lần thử để gặp pivot tốt có kỳ vọng hằng số; tổng chi phí qua các giai đoạn tạo thành cấp số nhân \(O(n)\).

### Bài 7

Median-of-medians chia thành nhóm 5 và chọn trung vị của các trung vị. Vì sao truy hồi có hai kích thước chính \(n/5\) và \(7n/10\)?

**Đáp án:** Cần đệ quy trên khoảng \(n/5\) trung vị nhóm để chọn pivot; pivot bảo đảm loại được khoảng \(3n/10-O(1)\) phần tử ở mỗi phía, nên nhánh selection còn lại có kích thước tối đa \(7n/10+O(1)\).

## 25. Kết luận

Quickselect giải bài toán tìm phần tử ở hạng \(k\) bằng cách phân hoạch quanh pivot rồi chỉ tiếp tục trên phía có thể chứa hạng cần tìm. Với phân hoạch ba vùng, thuật toán xử lý đúng cả trường hợp có nhiều khóa trùng và có thể kết thúc ngay khi hạng đích nằm trong vùng bằng pivot.

Mỗi lần phân hoạch tốn tuyến tính theo kích thước đoạn hiện tại. Pivot ngẫu nhiên cho thời gian kỳ vọng \(\Theta(n)\), nhưng chuỗi pivot xấu vẫn có thể dẫn đến \(\Theta(n^2)\). Nếu cần bảo đảm tuyến tính trong trường hợp xấu nhất, median-of-medians chọn pivot có chất lượng được chứng minh và đạt \(\Theta(n)\). Luôn phân biệt hạng với chỉ số, chỉ giữ một nhánh, xử lý vùng bằng pivot và nêu rõ loại bảo đảm thời gian đang sử dụng.
