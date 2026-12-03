# Chọn phần tử bằng median-of-medians và truy hồi chia không đều

Bài toán chọn (selection) yêu cầu tìm phần tử đứng ở một thứ hạng xác định trong dãy, chẳng hạn phần tử nhỏ thứ \(k\), mà không nhất thiết phải sắp xếp toàn bộ dãy. Một cách đơn giản là sắp xếp rồi lấy phần tử ở vị trí cần tìm, nhưng cách đó thường tốn \(O(n\log n)\). Quickselect có thể đạt thời gian tuyến tính kỳ vọng bằng cách chọn pivot ngẫu nhiên, song trong trường hợp xấu nhất nó vẫn có thể tốn \(O(n^2)\).

Thuật toán **median-of-medians** chọn pivot bằng một quy trình xác định, bảo đảm pivot không quá lệch về hai đầu. Nhờ đó, sau mỗi lần phân hoạch, bài toán đệ quy còn lại có kích thước không vượt quá khoảng \(7n/10\), trong khi một lời gọi đệ quy khác chỉ xử lý khoảng \(n/5\) phần tử trung vị nhóm. Truy hồi có dạng chia không đều:

\[
T(n)\le T(\lceil n/5\rceil)+T(7n/10+O(1))+O(n).
\]

Hai bài toán con không có cùng kích thước, nhưng tổng kích thước đệ quy chỉ khoảng \(9n/10\). Phần công việc tuyến tính ở mỗi mức vì thế tạo thành một tổng hình học và thuật toán có thời gian worst-case \(O(n)\).

Trong module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**, bài học này kết nối lựa chọn pivot, phân hoạch và giải truy hồi để chứng minh một thuật toán chọn phần tử có bảo đảm tuyến tính trong trường hợp xấu nhất.

Sau bài học, người học có thể:

- Phát biểu bài toán chọn phần tử theo thứ hạng và phân biệt nó với sắp xếp toàn bộ.
- Mô tả thuật toán median-of-medians với các nhóm kích thước 5.
- Giải thích cách chọn pivot từ trung vị của các nhóm.
- Chứng minh pivot loại được ít nhất khoảng \(3n/10-O(1)\) phần tử ở mỗi phía.
- Thiết lập truy hồi chia không đều cho thời gian chạy.
- Chứng minh truy hồi có nghiệm \(O(n)\) bằng phép thế hoặc tổng kích thước các mức.
- Xử lý phần tử trùng bằng phân hoạch ba vùng.
- So sánh bảo đảm worst-case của median-of-medians với Quickselect dùng pivot ngẫu nhiên.

## 1. Bài toán chọn phần tử

Cho dãy \(A\) gồm \(n\) phần tử có thể so sánh được. Bài toán chọn phần tử nhỏ thứ \(k\) là tìm giá trị có thứ hạng \(k\) nếu dãy được sắp xếp tăng dần.

Trong bài này, dùng thứ hạng bắt đầu từ 1:

- \(k=1\): phần tử nhỏ nhất.
- \(k=n\): phần tử lớn nhất.
- \(k=\lceil n/2\rceil\): một trung vị theo quy ước thứ hạng đã chọn.

Nếu các phần tử phân biệt, phần tử nhỏ thứ \(k\) là phần tử có đúng \(k-1\) phần tử nhỏ hơn nó. Nếu có giá trị trùng, cần quy định thứ hạng theo từng lần xuất hiện; thuật toán vẫn có thể trả về giá trị ở vị trí \(k\) trong dãy đã sắp xếp.

Một cách giải trực tiếp là sắp xếp toàn bộ:

\[
T_{\text{sort}}(n)=O(n\log n).
\]

Nhưng bài toán chọn chỉ cần xác định một phần tử có thứ hạng cụ thể. Sau khi tìm được pivot và phân hoạch, ta chỉ tiếp tục xử lý vùng chứa thứ hạng cần tìm. Không cần sắp xếp các vùng còn lại.

### Phân biệt chọn và sắp xếp

- **Sắp xếp:** xác định thứ tự của tất cả phần tử.
- **Chọn:** chỉ xác định phần tử ở một thứ hạng.
- **Phân hoạch:** sắp xếp tương đối quanh pivot, đưa phần tử nhỏ hơn sang một phía và lớn hơn sang phía còn lại; thứ tự bên trong mỗi vùng chưa được sắp xếp.

Ví dụ, với dãy:

\[
A=[9,1,7,3,8,2,6,4,5],
\]

phần tử nhỏ thứ 5 là 5. Thuật toán chọn có thể tìm ra 5 mà không cần sắp xếp toàn bộ dãy thành \([1,2,3,4,5,6,7,8,9]\).

## 2. Ý tưởng của median-of-medians

Một thuật toán chọn pivot tốt cần bảo đảm sau khi phân hoạch, phần tử cần tìm nằm trong một vùng đủ nhỏ. Nếu pivot luôn gần cực trị, vùng còn lại có thể chỉ giảm một phần tử và thuật toán sẽ suy biến thành \(O(n^2)\).

Median-of-medians tạo pivot theo các bước:

1. Chia \(n\) phần tử thành các nhóm có tối đa 5 phần tử.
2. Sắp xếp từng nhóm nhỏ và lấy trung vị của mỗi nhóm.
3. Đệ quy chọn trung vị của tập hợp các trung vị nhóm. Giá trị này gọi là pivot median-of-medians.
4. Phân hoạch dãy ban đầu quanh pivot.
5. So sánh thứ hạng \(k\) với kích thước các vùng để quyết định dừng hoặc chỉ đệ quy vào một vùng.

Các nhóm có kích thước 5 được chọn vì chúng tạo ra một bảo đảm cân bằng đủ mạnh: mỗi nhóm đầy đủ có ít nhất 3 phần tử không lớn hơn trung vị của nhóm và ít nhất 3 phần tử không nhỏ hơn trung vị đó. Khi lấy trung vị của các trung vị, ta thu được nhiều nhóm nằm ở mỗi phía của pivot.

Sắp xếp một nhóm tối đa 5 phần tử có chi phí hằng số. Có khoảng \(n/5\) nhóm, nên tổng chi phí chia nhóm và lấy trung vị là \(O(n)\). Lời gọi đệ quy trên tập trung vị xử lý khoảng \(n/5\) phần tử.

## 3. Tạo các nhóm và chọn trung vị nhóm

Đặt:

\[
g=\lceil n/5\rceil
\]

là số nhóm. Mỗi nhóm có 5 phần tử, ngoại trừ nhóm cuối có thể ít hơn 5.

Với mỗi nhóm đầy đủ:

- Sắp xếp tối đa 5 phần tử.
- Lấy phần tử ở vị trí giữa làm trung vị.
- Ghi trung vị vào mảng \(M\).

Với nhóm cuối không đầy đủ, vẫn có thể sắp xếp và chọn một phần tử giữa theo quy ước cố định. Nhóm cuối được xử lý bình thường trong thuật toán, nhưng khi chứng minh cận số phần tử ở mỗi phía, ta có thể bỏ qua nó để tránh phải dựa vào kích thước nhóm không đủ 5.

Ví dụ chia thành các nhóm:

\[
[9,1,7,3,8]\quad
[2,6,4,5,12]\quad
[11,10,15,13,14].
\]

Sau khi sắp xếp từng nhóm:

\[
[1,3,7,8,9]\quad
[2,4,5,6,12]\quad
[10,11,13,14,15].
\]

Các trung vị nhóm là:

\[
M=[7,5,13].
\]

Median-of-medians là trung vị của \(M\), ở đây bằng 7. Với tập trung vị lớn hơn, ta không sắp xếp toàn bộ \(M\); ta gọi đệ quy chính thuật toán chọn để lấy trung vị của nó.

Việc chọn trung vị của \(M\) cũng là một bài toán selection. Đó là lý do truy hồi có một nhánh xử lý khoảng \(n/5\) trung vị nhóm.

## 4. Phân hoạch quanh pivot

Sau khi tìm được pivot \(x\), phân hoạch dãy thành ba vùng:

- \(L\): các phần tử nhỏ hơn \(x\).
- \(E\): các phần tử bằng \(x\).
- \(G\): các phần tử lớn hơn \(x\).

Ký hiệu kích thước tương ứng là \(\ell=|L|\), \(e=|E|\), \(r=|G|\), và:

\[
\ell+e+r=n.
\]

Dùng phân hoạch ba vùng giúp xử lý an toàn khi có nhiều phần tử trùng nhau. Sau phân hoạch:

- Nếu \(k\le\ell\), phần tử cần tìm nằm trong \(L\), tiếp tục chọn thứ hạng \(k\) ở \(L\).
- Nếu \(\ell<k\le\ell+e\), phần tử cần tìm bằng pivot \(x\), thuật toán kết thúc.
- Nếu \(k>\ell+e\), phần tử cần tìm nằm trong \(G\), với thứ hạng mới \(k-\ell-e\).

Mã giả phân hoạch ba vùng kiểu Dutch National Flag:

    function partition_three_way(A, pivot):
        low = 0
        i = 0
        high = length(A) - 1

        while i <= high:
            if A[i] < pivot:
                swap(A[low], A[i])
                low = low + 1
                i = i + 1
            else if A[i] > pivot:
                swap(A[i], A[high])
                high = high - 1
            else:
                i = i + 1

        return (low, high)

Khi vòng lặp kết thúc:

- Các vị trí từ 0 đến **low - 1** chứa phần tử nhỏ hơn pivot.
- Các vị trí từ **low** đến **high** chứa phần tử bằng pivot.
- Các vị trí từ **high + 1** đến cuối chứa phần tử lớn hơn pivot.

Mỗi vòng lặp xử lý ít nhất một phần tử chưa phân loại, nên phân hoạch tốn \(O(n)\). Phép đổi chỗ với vùng phải không tăng **i** ngay, vì phần tử vừa chuyển từ cuối sang có thể chưa được phân loại.

Nếu mọi phần tử phân biệt, vùng bằng pivot chỉ có một phần tử. Phân hoạch ba vùng vẫn đúng và còn tránh nhiều lời gọi đệ quy không cần thiết khi dữ liệu có khóa trùng.

## 5. Thuật toán chọn đầy đủ

Dưới đây là mã giả dùng thứ hạng \(k\) bắt đầu từ 1. Hàm **select** trả về giá trị nhỏ thứ \(k\) của mảng.

    function select(A, k):
        n = length(A)

        if k < 1 or k > n:
            return INVALID_RANK

        if n <= 5:
            sort(A)
            return A[k - 1]

        groups = split A into groups of at most 5
        medians = []

        for each group in groups:
            sort(group)
            medians.append(median_of(group))

        pivot_rank = ceil(length(medians) / 2)
        pivot = select(medians, pivot_rank)

        (low, high) = partition_three_way(A, pivot)

        left_size = low
        equal_size = high - low + 1

        if k <= left_size:
            return select(A[0 .. low - 1], k)

        if k <= left_size + equal_size:
            return pivot

        return select(
            A[high + 1 .. n - 1],
            k - left_size - equal_size
        )

Mã giả mô tả các lát cắt như những mảng con để dễ đọc. Một cài đặt hiệu quả có thể dùng chỉ số **lo**, **hi** trên cùng một mảng, tránh sao chép dữ liệu. Nếu tạo mảng con mới, chi phí sao chép cũng phải được tính; tổng lượng dữ liệu sao chép trong mỗi lời gọi vẫn cần được giữ ở mức tuyến tính để không làm thay đổi truy hồi.

Trường hợp cơ sở \(n\le5\) có thể sắp xếp trực tiếp vì số phần tử bị chặn bởi hằng số. Hàm **median_of** chọn phần tử giữa của nhóm đã sắp xếp; với nhóm chẵn, chọn nhất quán phần tử giữa dưới hoặc giữa trên.

## 6. Vì sao pivot loại được khoảng 3n/10 phần tử mỗi phía?

Đây là phần cốt lõi của chứng minh worst-case. Ta cần chứng minh pivot không thể quá nhỏ hoặc quá lớn.

Gọi \(g=\lceil n/5\rceil\) là số trung vị nhóm. Pivot \(x\) được chọn là trung vị của \(g\) trung vị nhóm. Do đó có ít nhất \(\lfloor g/2\rfloor\) trung vị nhóm không lớn hơn \(x\), và ít nhất \(\lfloor g/2\rfloor\) trung vị nhóm không nhỏ hơn \(x\).

Xét các nhóm đầy đủ có trung vị không lớn hơn \(x\). Trong mỗi nhóm như vậy, vì nhóm có 5 phần tử và trung vị là phần tử thứ ba sau khi sắp xếp, có ít nhất 3 phần tử không lớn hơn trung vị nhóm. Những phần tử này cũng không lớn hơn \(x\).

Tương tự, trong mỗi nhóm đầy đủ có trung vị không nhỏ hơn \(x\), có ít nhất 3 phần tử không nhỏ hơn \(x\).

Khi đếm, loại trừ tối đa hai nhóm:

- Nhóm cuối có thể không đầy đủ.
- Nhóm chứa chính pivot có thể được bỏ qua để tránh đếm phần tử theo cách không cần thiết.

Vì vậy, mỗi phía có ít nhất:

\[
3(\lfloor g/2\rfloor-2)
\ge\frac{3n}{10}-O(1)
\]

phần tử. Nói cách khác:

\[
|\{a\in A:a\le x\}|
\ge \frac{3n}{10}-O(1)
\]

và:

\[
|\{a\in A:a\ge x\}|
\ge \frac{3n}{10}-O(1).
\]

Suy ra số phần tử nhỏ hơn pivot và số phần tử lớn hơn pivot đều bị chặn trên bởi:

\[
\frac{7n}{10}+O(1).
\]

Do đó, sau phân hoạch ba vùng, nếu thuật toán phải đệ quy tiếp thì vùng được chọn có kích thước không vượt quá:

\[
\boxed{7n/10+O(1)}.
\]

Điểm quan trọng là pivot không nhất thiết là trung vị chính xác của toàn bộ \(A\). Nó chỉ cần bảo đảm đủ nhiều phần tử nằm ở mỗi phía để vùng đệ quy còn lại giảm theo một tỷ lệ cố định.

## 7. Thiết lập truy hồi chia không đều

Một lời gọi **select(A, k)** với \(n\) phần tử thực hiện các công việc:

1. Chia nhóm và sắp xếp các nhóm tối đa 5 phần tử: \(O(n)\).
2. Tạo mảng \(M\) gồm khoảng \(n/5\) trung vị nhóm.
3. Gọi đệ quy để chọn trung vị của \(M\): \(T(\lceil n/5\rceil)\).
4. Phân hoạch quanh pivot: \(O(n)\).
5. Gọi đệ quy vào nhiều nhất một phía có kích thước \(7n/10+O(1)\): \(T(7n/10+O(1))\).

Vì các công việc không đệ quy đều tuyến tính, ta có:

\[
\boxed{
T(n)\le
T(\lceil n/5\rceil)
+
T(7n/10+c)
+
dn
}
\]

với \(c,d\) là các hằng số dương và \(n\) đủ lớn.

Đây là truy hồi chia không đều. Nhánh thứ nhất xử lý tập trung vị, có kích thước xấp xỉ \(n/5\). Nhánh thứ hai xử lý một phía của phân hoạch, có kích thước không quá \(7n/10+O(1)\).

Tổng kích thước hai bài toán con bị chặn bởi:

\[
\frac n5+\frac{7n}{10}+O(1)
=\frac{9n}{10}+O(1).
\]

Với \(n\) đủ lớn, tổng này nhỏ hơn \(n\) theo một tỷ lệ cố định. Đây là lý do thuật toán vẫn tuyến tính dù không chia đầu vào thành hai nửa bằng nhau.

## 8. Giải truy hồi bằng phép thế

Ta muốn chứng minh:

\[
T(n)=O(n).
\]

Giả sử theo giả thuyết quy nạp rằng với mọi kích thước nhỏ hơn \(n\), ta có:

\[
T(m)\le am
\]

với một hằng số \(a>0\) sẽ chọn sau.

Từ truy hồi:

\[
T(n)\le
T(\lceil n/5\rceil)
+
T(7n/10+c)
+
dn.
\]

Áp dụng giả thuyết quy nạp cho hai bài toán con:

\[
T(n)\le
a\lceil n/5\rceil
+a(7n/10+c)
+dn.
\]

Dùng \(\lceil n/5\rceil\le n/5+1\):

\[
T(n)\le
a\left(\frac n5+1+\frac{7n}{10}+c\right)+dn.
\]

Rút gọn:

\[
T(n)\le
\frac{9a}{10}n+dn+a(c+1).
\]

Chọn \(a\) đủ lớn sao cho \(d\le a/20\), chẳng hạn \(a\ge20d\). Khi đó hệ số của \(n\) ở vế phải không vượt quá:

\[
\frac{9a}{10}+\frac a{20}
=\frac{19a}{20}<a.
\]

Phần hằng số \(a(c+1)\) được hấp thụ khi \(n\) lớn hơn một ngưỡng cố định. Chọn các trường hợp cơ sở đủ lớn và tăng \(a\) nếu cần để bao phủ các kích thước nhỏ. Ta thu được:

\[
T(n)\le an.
\]

Vì vậy:

\[
\boxed{T(n)=O(n).}
\]

Lập luận dùng tổng hệ số kích thước hai nhánh nhỏ hơn 1. Nếu tổng hệ số bằng hoặc lớn hơn 1, phép thế tuyến tính này không tự động khép kín.

## 9. Giải thích bằng cây truy hồi

Có thể hiểu cùng kết quả qua tổng công việc ở từng mức. Ở gốc, công việc không đệ quy là \(O(n)\). Tổng kích thước các bài toán con không vượt quá khoảng \(0.9n+O(1)\). Ở mức tiếp theo, tổng kích thước tiếp tục giảm theo tỷ lệ tương tự.

Bỏ qua các hằng số cộng được hấp thụ ở kích thước nhỏ, tổng kích thước đầu vào tại mức \(j\) bị chặn theo dạng:

\[
n(0.9)^j.
\]

Công việc tại mức đó tỷ lệ với tổng kích thước các bài toán, nên tổng công việc trên toàn cây bị chặn bởi:

\[
O(n)+O(0.9n)+O(0.9^2n)+\cdots.
\]

Đây là cấp số nhân có công bội \(0.9<1\), vì thế tổng là:

\[
O(n)\left(1+0.9+0.9^2+\cdots\right)=O(n).
\]

Cây truy hồi có thể có hai nhánh ở một nút, nhưng không phải cả hai nhánh đều giữ nguyên kích thước. Tổng kích thước ở mỗi tầng giảm, nên tổng công việc không tăng thành \(O(n\log n)\).

## 10. Vì sao định lý Master cơ bản không áp dụng trực tiếp?

Định lý Master dạng cơ bản thường xét truy hồi:

\[
T(n)=aT(n/b)+f(n),
\]

trong đó có \(a\) bài toán con cùng kích thước \(n/b\).

Truy hồi của median-of-medians là:

\[
T(n)=T(n/5)+T(7n/10+O(1))+O(n).
\]

Hai bài toán con có kích thước khác nhau: một bài toán khoảng \(n/5\), bài toán còn lại khoảng \(7n/10\). Không thể chọn một cặp hằng số \(a,b\) để đưa trực tiếp cả hai nhánh về dạng \(aT(n/b)\).

Cách phù hợp là dùng phép thế, cây truy hồi hoặc một định lý tổng quát cho truy hồi nhiều kích thước. Trong bài này, phép thế cho thấy ngay điều kiện quan trọng:

\[
\frac15+\frac7{10}=\frac9{10}<1.
\]

Tổng tỷ lệ kích thước các bài toán con nhỏ hơn 1, nên chi phí tuyến tính ở mỗi lời gọi được trả bằng một tổng hình học.

## 11. Xử lý phần tử trùng và quy ước thứ hạng

Nếu dữ liệu có nhiều phần tử bằng nhau, phân hoạch hai vùng có thể khiến nhiều giá trị bằng pivot bị gom vào cùng một phía. Điều này làm kích thước lời gọi đệ quy không giảm đủ hoặc khiến cách cập nhật thứ hạng dễ sai.

Phân hoạch ba vùng xử lý rõ ràng:

\[
A=L\cup E\cup G
\]

với mọi phần tử trong \(L\) nhỏ hơn pivot, trong \(E\) bằng pivot, trong \(G\) lớn hơn pivot.

Khi dùng thứ hạng bắt đầu từ 1:

- Nếu \(k\le |L|\), tìm trong \(L\) với cùng \(k\).
- Nếu \(|L|<k\le|L|+|E|\), trả về pivot.
- Nếu \(k>|L|+|E|\), tìm trong \(G\) với thứ hạng \(k-|L|-|E|\).

Ví dụ, dãy:

\[
[4,2,4,1,4,3,2]
\]

có thứ tự tăng dần:

\[
[1,2,2,3,4,4,4].
\]

Nếu pivot là 4 thì vùng bằng pivot có 3 phần tử. Các thứ hạng 5, 6 và 7 đều trả về 4 ngay sau phân hoạch; không cần đệ quy tiếp vào nhóm bằng pivot.

Nếu ứng dụng yêu cầu trả về một bản ghi cụ thể trong số các khóa bằng nhau, cần định nghĩa tie-breaker, chẳng hạn ghép khóa với ID duy nhất. Khi đó comparator tạo ra thứ tự toàn phần và thuật toán chọn một bản ghi duy nhất theo thứ tự đó.

## 12. Ví dụ minh họa truy hồi

Giả sử có \(n=1000\) phần tử:

- Chia thành khoảng 200 nhóm, mỗi nhóm 5 phần tử.
- Chọn trung vị của 200 trung vị nhóm bằng một lời gọi selection kích thước khoảng 200.
- Dùng pivot này phân hoạch toàn bộ 1000 phần tử.
- Có ít nhất xấp xỉ 300 phần tử không lớn hơn pivot và ít nhất xấp xỉ 300 phần tử không nhỏ hơn pivot. Vì vậy, mỗi vùng nghiêm ngặt \(L\) hoặc \(G\) có không quá khoảng 700 phần tử, bỏ qua hằng số làm tròn.

Vì vậy một mức xử lý có dạng:

\[
T(1000)\le T(200)+T(700+O(1))+O(1000).
\]

Ở lần tiếp theo, tổng kích thước đệ quy khoảng 900 thay vì 1000. Những lời gọi sau tiếp tục giảm tổng kích thước. Ví dụ chỉ minh họa các hệ số; số phần tử chính xác phụ thuộc cách xử lý nhóm cuối, cách chọn trung vị khi số lượng chẵn và hằng số trong cận.

Điều cần quan sát không phải là mỗi nhánh giảm một nửa. Nhánh lớn có thể giữ khoảng 70% dữ liệu, nhưng nhánh nhỏ chỉ giữ khoảng 20% và cả hai cùng xuất hiện. Tổng tỷ lệ khoảng 90% đủ để chứng minh tuyến tính.

## 13. So sánh median-of-medians với Quickselect ngẫu nhiên

Quickselect chọn một pivot, phân hoạch, rồi chỉ đệ quy vào phía chứa thứ hạng cần tìm. Nếu pivot được chọn ngẫu nhiên, kỳ vọng kích thước vùng còn lại thường đủ nhỏ và thời gian kỳ vọng là \(O(n)\). Tuy nhiên, nếu liên tiếp chọn pivot rất lệch, thời gian worst-case có thể là:

\[
T(n)=T(n-1)+O(n)=O(n^2).
\]

Median-of-medians tốn thêm công việc để tạo pivot, nhưng có bảo đảm xác định rằng vùng đệ quy còn lại không vượt quá \(7n/10+O(1)\). Vì vậy thời gian worst-case là \(O(n)\).

| Tiêu chí | Quickselect ngẫu nhiên | Median-of-medians |
|---|---|---|
| Cách chọn pivot | Ngẫu nhiên hoặc ngẫu nhiên hóa | Trung vị của các trung vị nhóm |
| Bảo đảm thời gian kỳ vọng | \(O(n)\) | \(O(n)\) |
| Bảo đảm worst-case | \(O(n^2)\) | \(O(n)\) |
| Chi phí chọn pivot | Thường \(O(1)\) trước phân hoạch | Có thêm lời gọi chọn trên khoảng \(n/5\) trung vị |
| Hệ số thực tế | Thường nhỏ, dễ cài đặt | Có thể lớn hơn do nhiều bước nhóm và chọn pivot |
| Phù hợp | Nhiều ứng dụng thực tế cần tốc độ trung bình tốt | Cần bảo đảm tuyến tính worst-case |

Không nên kết luận median-of-medians luôn chạy nhanh hơn Quickselect trong thực tế. Ưu điểm cốt lõi của nó là bảo đảm worst-case. Một triển khai có thể dùng Quickselect ngẫu nhiên trong điều kiện thông thường và chuyển sang pivot xác định khi cần giới hạn số bước, nhưng chiến lược lai đó phải được phân tích riêng.

## 14. Cận dưới và tính tối ưu tiệm cận

Trong mô hình so sánh tổng quát, thuật toán chọn phần tử phải thu thập đủ thông tin về các khóa để xác định phần tử ở thứ hạng yêu cầu. Với đầu vào tùy ý, có cận dưới tuyến tính \(\Omega(n)\) cho bài toán chọn.

Median-of-medians đạt cận trên \(O(n)\) trong trường hợp xấu nhất. Kết hợp hai cận:

\[
T(n)=\Theta(n).
\]

Do đó, thuật toán tối ưu về bậc tiệm cận trong mô hình này. Điều đó không có nghĩa mọi cài đặt đều tối ưu về hằng số thời gian hoặc bộ nhớ; nó có nghĩa không thể cải thiện bậc tăng trưởng worst-case dưới tuyến tính cho bài toán tổng quát bằng mô hình so sánh thông thường.

## 15. Các lỗi thường gặp

**Nhầm median-of-medians với trung vị chính xác của toàn bộ dãy.** Pivot là trung vị của các trung vị nhóm. Nó không nhất thiết là trung vị thật của \(A\), nhưng có bảo đảm đủ mạnh về số phần tử ở mỗi phía.

**Chọn nhóm kích thước 5 nhưng quên giải thích vì sao.** Nhóm 5 cho ít nhất 3 phần tử ở mỗi phía của trung vị nhóm, tạo cận khoảng \(3n/10\) ở mỗi phía. Kích thước nhóm khác cần chứng minh lại tỷ lệ.

**Chỉ phân tích nhánh lớn.** Truy hồi có cả nhánh chọn trung vị nhóm \(T(n/5)\) và nhánh phân hoạch \(T(7n/10+O(1))\). Bỏ nhánh đầu sẽ thiếu công việc tạo pivot.

**Dùng Master theorem như thể hai nhánh bằng nhau.** Hai kích thước khác nhau; hãy dùng phép thế hoặc tổng kích thước các mức.

**Khẳng định pivot chia dãy thành hai nửa bằng nhau.** Pivot chỉ bảo đảm hai phía có ít nhất khoảng \(3n/10-O(1)\) phần tử. Một phía còn lại có thể lớn gần \(7n/10\).

**Không xử lý phần tử trùng.** Phân hoạch ba vùng và cập nhật thứ hạng theo kích thước vùng bằng pivot giúp thuật toán kết thúc đúng khi có nhiều khóa giống nhau.

**Nhầm thời gian worst-case với kỳ vọng.** Quickselect ngẫu nhiên có thời gian tuyến tính kỳ vọng nhưng có thể bậc hai worst-case; median-of-medians bảo đảm tuyến tính worst-case.

**Tính sai thứ hạng sau khi bỏ vùng trái.** Khi chuyển sang vùng lớn hơn pivot, phải trừ cả số phần tử nhỏ hơn và số phần tử bằng pivot: \(k'=k-|L|-|E|\).

**Bỏ qua chi phí tạo mảng con.** Nếu sao chép các vùng sau phân hoạch, chi phí sao chép phải được tính vào \(O(n)\) của mỗi lời gọi. Cài đặt bằng chỉ số trên cùng mảng thường tránh cấp phát lặp.

## 16. Quy trình phân tích thuật toán chọn

Khi phân tích một thuật toán selection xác định, hãy thực hiện:

1. **Xác định quy ước thứ hạng.** Dùng chỉ số bắt đầu từ 0 hay thứ hạng bắt đầu từ 1; nêu rõ cách xử lý khóa trùng.
2. **Viết các bước tạo pivot.** Kích thước nhóm, cách chọn trung vị nhóm và cách chọn trung vị của tập trung vị.
3. **Chứng minh số phần tử ở mỗi phía.** Đếm nhóm đầy đủ có trung vị ở mỗi phía và số phần tử được bảo đảm trong từng nhóm.
4. **Thiết lập cận vùng đệ quy.** Suy ra kích thước nhánh lớn nhất là \(7n/10+O(1)\).
5. **Tính chi phí không đệ quy.** Chia nhóm, sắp xếp nhóm nhỏ và partition đều có tổng \(O(n)\).
6. **Viết đầy đủ truy hồi.** Giữ cả nhánh \(T(n/5)\) và nhánh \(T(7n/10+O(1))\).
7. **Giải truy hồi.** Dùng phép thế tuyến tính hoặc tổng kích thước các mức; chỉ ra \(1/5+7/10<1\).
8. **Kiểm tra trường hợp cơ sở.** Khi \(n\) nhỏ, sắp xếp trực tiếp với chi phí hằng số.
9. **Kiểm tra cài đặt.** Không bỏ sót phần tử trong partition, cập nhật đúng thứ hạng và xử lý vùng bằng pivot.
10. **Nêu đúng loại bảo đảm.** Median-of-medians có cận worst-case tuyến tính; không gọi đó là thời gian kỳ vọng.

## 17. Tự kiểm tra cách hiểu

**Tình huống 1.** Median-of-medians có chọn đúng trung vị của toàn bộ \(A\) không? Không. Nó chọn trung vị của các trung vị nhóm; pivot này chỉ cần bảo đảm đủ nhiều phần tử ở mỗi phía.

**Tình huống 2.** Vì sao nhóm có 5 phần tử hữu ích? Trung vị của nhóm có ít nhất 3 phần tử không lớn hơn nó và ít nhất 3 phần tử không nhỏ hơn nó. Điều này giúp đếm được khoảng \(3n/10\) phần tử ở mỗi phía của pivot.

**Tình huống 3.** Truy hồi có hai nhánh kích thước nào? Một nhánh chọn trung vị trong khoảng \(n/5\) trung vị nhóm; nhánh còn lại có kích thước tối đa \(7n/10+O(1)\).

**Tình huống 4.** Vì sao tổng kích thước hai nhánh nhỏ hơn \(n\)? Vì \(n/5+7n/10=9n/10<n\), bỏ qua các hằng số làm tròn ở kích thước đủ lớn.

**Tình huống 5.** Vì sao truy hồi chia không đều vẫn có thể tuyến tính? Tổng kích thước các bài toán con giảm theo một tỷ lệ nhỏ hơn 1; công việc tuyến tính ở mỗi mức tạo thành tổng hình học \(O(n)\).

**Tình huống 6.** Nếu có nhiều phần tử bằng pivot, thuật toán chọn vùng nào? Phân hoạch ba vùng tạo \(L,E,G\). Nếu \(k\) thuộc đoạn thứ hạng của \(E\), trả về pivot ngay.

**Tình huống 7.** Quickselect ngẫu nhiên và median-of-medians khác nhau ở bảo đảm nào? Quickselect có thời gian kỳ vọng \(O(n)\) nhưng worst-case \(O(n^2)\); median-of-medians có worst-case \(O(n)\).

**Tình huống 8.** Vì sao không thể áp dụng trực tiếp Master theorem cơ bản? Vì hai lời gọi đệ quy có kích thước khác nhau, không có dạng \(aT(n/b)\) với cùng kích thước con.

## Kết luận

Median-of-medians giải bài toán chọn phần tử bằng cách chia dữ liệu thành nhóm 5, lấy trung vị nhóm và chọn trung vị của các trung vị làm pivot. Cấu trúc nhóm bảo đảm có ít nhất khoảng \(3n/10-O(1)\) phần tử ở mỗi phía, nên vùng cần đệ quy còn tối đa \(7n/10+O(1)\). Cùng với lời gọi chọn trên khoảng \(n/5\) trung vị nhóm, ta thu được truy hồi chia không đều \(T(n)\le T(n/5)+T(7n/10+O(1))+O(n)\). Tổng tỷ lệ kích thước hai nhánh nhỏ hơn 1, vì vậy phép thế hoặc cây truy hồi cho cận \(O(n)\). Kết hợp cận dưới tuyến tính, thuật toán có thời gian worst-case \(\Theta(n)\), bảo đảm mạnh hơn Quickselect ngẫu nhiên khi cần giới hạn trường hợp xấu nhất.
