# Sắp xếp trộn: truy hồi thời gian và bộ nhớ phụ

Sắp xếp trộn (Merge Sort) chia dãy thành hai nửa, sắp xếp từng nửa rồi trộn hai dãy con đã có thứ tự thành một dãy hoàn chỉnh. Với cách cài đặt chuẩn trên mảng, bước trộn phải xử lý tuyến tính theo tổng số phần tử của hai nửa. Vì vậy, truy hồi thời gian có dạng \(T(n)=2T(n/2)+\Theta(n)\), dẫn đến thời gian \(\Theta(n\log n)\).

Phân tích bộ nhớ cần tách ngăn xếp đệ quy khỏi vùng đệm dùng khi trộn. Độ sâu đệ quy là \(O(\log n)\), nhưng một vùng đệm phụ dùng chung có thể chứa đến \(n\) phần tử. Do đó, bộ nhớ phụ của Merge Sort trên mảng thường là \(\Theta(n)\), trong đó phần đệm chi phối ngăn xếp. Cách cấp phát và thời điểm các vùng nhớ còn sống quyết định đỉnh bộ nhớ thực tế.

Bài học thuộc chương **Tìm kiếm và sắp xếp** của học phần phân tích tính đúng đắn, thời gian và bộ nhớ của thuật toán. Học phần sử dụng ký pháp tiệm cận, phân tích vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất, đồng thời xét cận dưới, độ khó, thuật toán song song, chi phí I/O và đo thực nghiệm. Sau bài học, người học có thể:

- Mô tả quá trình chia, đệ quy và trộn của Merge Sort.
- Lập truy hồi thời gian cho kích thước lũy thừa của 2 và kích thước bất kỳ.
- Giải truy hồi bằng cây đệ quy và định lý Master.
- Giải thích vì sao bước trộn tốn thời gian tuyến tính.
- Phân tích ngăn xếp đệ quy, vùng đệm trộn và đỉnh bộ nhớ phụ.
- Phân biệt bộ nhớ phụ của các cách cài đặt trên mảng và danh sách liên kết.
- Đánh giá ảnh hưởng của cấp phát, sao chép dữ liệu, thứ tự thực hiện và I/O.

## 1. Ý tưởng của Merge Sort

Merge Sort sử dụng chiến lược chia để trị:

1. **Chia:** tách dãy thành hai đoạn có kích thước gần bằng nhau.
2. **Trị:** gọi đệ quy để sắp xếp từng đoạn.
3. **Kết hợp:** trộn hai đoạn đã sắp xếp thành một đoạn có thứ tự.

Nếu đoạn có không quá một phần tử, đoạn đó đã được sắp xếp và là trường hợp cơ sở.

Ví dụ, với dãy:

\[
[8,3,6,2,7,1,5,4]
\]

ta chia thành hai nửa, tiếp tục chia đến các đoạn một phần tử, rồi trộn từ dưới lên:

~~~text
                 [8, 3, 6, 2, 7, 1, 5, 4]
                    /                 \
             [8, 3, 6, 2]          [7, 1, 5, 4]
               /      \              /      \
           [8, 3]   [6, 2]        [7, 1]   [5, 4]
            / \      / \           / \      / \
          [8] [3]  [6] [2]       [7] [1]  [5] [4]
            \ /      \ /           \ /      \ /
           [3, 8]   [2, 6]        [1, 7]   [4, 5]
               \      /              \      /
             [2, 3, 6, 8]          [1, 4, 5, 7]
                    \                 /
                 [1, 2, 3, 4, 5, 6, 7, 8]
~~~

Mỗi lần trộn nhận hai dãy con đã sắp xếp. Thuật toán so sánh phần tử đầu chưa dùng của mỗi dãy, đưa phần tử nhỏ hơn vào kết quả, rồi tiến con trỏ tương ứng. Khi một dãy hết phần tử, các phần tử còn lại của dãy kia được chép tiếp.

## 2. Mã giả và tính đúng đắn

Ta dùng đoạn nửa mở \([lo,hi)\), bao gồm chỉ số lo nhưng không bao gồm hi. Độ dài đoạn là \(hi-lo\). Cách biểu diễn này giúp tính kích thước hai nửa rõ ràng và tránh sai lệch ở chỉ số cuối.

~~~text
MergeSort(A, temp, lo, hi):
    if hi - lo <= 1:
        return

    mid = lo + floor((hi - lo) / 2)

    MergeSort(A, temp, lo, mid)
    MergeSort(A, temp, mid, hi)
    Merge(A, temp, lo, mid, hi)
~~~

Thủ tục trộn:

~~~text
Merge(A, temp, lo, mid, hi):
    i = lo
    j = mid
    k = lo

    while i < mid and j < hi:
        if A[i] <= A[j]:
            temp[k] = A[i]
            i = i + 1
        else:
            temp[k] = A[j]
            j = j + 1
        k = k + 1

    while i < mid:
        temp[k] = A[i]
        i = i + 1
        k = k + 1

    while j < hi:
        temp[k] = A[j]
        j = j + 1
        k = k + 1

    for p = lo to hi - 1:
        A[p] = temp[p]
~~~

Trong cách gọi này, temp là vùng đệm đủ chỗ cho toàn bộ mảng và được dùng lại ở các mức đệ quy.

### 2.1. Vì sao phép trộn đúng?

Giả sử hai đoạn đầu vào:

- \(A[lo\ldots mid)\) đã được sắp xếp.
- \(A[mid\ldots hi)\) đã được sắp xếp.

Trong vòng lặp chính, bất biến là:

- Đoạn temp[lo..k) đã chứa đúng \(k-lo\) phần tử nhỏ nhất trong hai đoạn đầu vào.
- Các phần tử trong đoạn kết quả đã được sắp xếp.
- i và j trỏ đến phần tử chưa lấy nhỏ nhất của từng đoạn còn lại.

Mỗi bước chọn phần tử nhỏ hơn trong hai phần tử đầu chưa dùng, nên phần tử đưa vào kết quả là phần tử nhỏ nhất còn lại của hợp hai đoạn. Khi một đoạn hết, phần còn lại của đoạn kia đã có thứ tự và có thể chép nguyên vẹn. Vì thế đoạn kết quả chứa đúng mọi phần tử đầu vào và được sắp xếp.

### 2.2. Chứng minh đúng đắn bằng quy nạp

- **Cơ sở:** đoạn có 0 hoặc 1 phần tử luôn được sắp xếp.
- **Bước quy nạp:** giả sử Merge Sort sắp xếp đúng mọi đoạn ngắn hơn đoạn hiện tại. Hai lời gọi đệ quy sắp xếp đúng hai nửa. Theo tính đúng đắn của phép trộn, kết quả kết hợp là một hoán vị đã sắp xếp của toàn bộ phần tử trong đoạn ban đầu.

Do đó, Merge Sort sắp xếp đúng toàn bộ mảng. Chứng minh này cũng xác nhận mỗi lời gọi đệ quy làm việc trên đoạn nhỏ hơn, nên đệ quy đạt đến trường hợp cơ sở.

## 3. Chi phí của một lần trộn

Giả sử hai đoạn đã sắp xếp có độ dài \(a\) và \(b\). Tổng số phần tử là \(s=a+b\).

Trong quá trình trộn:

- Mỗi phần tử được đưa vào vùng đệm đúng một lần.
- Mỗi phần tử được chép lại vào mảng đúng một lần trong mã giả trên.
- Mỗi vòng lặp tăng ít nhất một trong hai chỉ số i hoặc j.
- Khi một đoạn hết, phần còn lại của đoạn kia được chép tuyến tính.

Số phép so sánh giữa hai phần tử không vượt quá \(a+b-1\) khi cả hai đoạn đều không rỗng. Nhưng ngay cả khi một đoạn hết sớm và số phép so sánh ít hơn, thuật toán vẫn phải chép các phần tử còn lại để tạo kết quả đầy đủ.

Vì vậy, với cách cài đặt trộn chuẩn:

\[
T_{\text{merge}}(a,b)=\Theta(a+b)
\]

Đặc biệt, khi trộn hai nửa của đoạn kích thước \(n\), chi phí là \(\Theta(n)\).

Nếu chỉ tính số phép so sánh, cận tốt nhất của một lần trộn có thể thấp hơn \(a+b\) khi các giá trị hai đoạn tách biệt rõ. Nhưng mã giả vẫn ghi toàn bộ phần tử vào vùng đệm và chép lại, nên tổng thời gian của bước trộn vẫn tuyến tính theo kích thước đoạn.

## 4. Lập hệ thức truy hồi thời gian

Với \(n\) là lũy thừa của 2 và \(n>1\), Merge Sort tạo hai bài toán con kích thước \(n/2\), sau đó trộn trong thời gian tuyến tính. Gọi \(T(n)\) là thời gian chạy:

\[
T(n)=2T(n/2)+cn
\]

với \(c>0\) là hằng số biểu diễn chi phí trộn trên mỗi phần tử. Trường hợp cơ sở:

\[
T(1)=d
\]

với \(d>0\) là chi phí xử lý đoạn một phần tử.

Đây là điểm quan trọng: số hạng cn đến từ bước trộn. Nếu bỏ qua chi phí này và viết \(T(n)=2T(n/2)+O(1)\), ta đã mô tả sai thuật toán.

### 4.1. Kích thước bất kỳ

Nếu \(n\) không phải lũy thừa của 2, hai đoạn có kích thước:

\[
\left\lfloor\frac n2\right\rfloor
\quad\text{và}\quad
\left\lceil\frac n2\right\rceil
\]

Khi đó:

\[
T(n)=
T\left(\left\lfloor\frac n2\right\rfloor\right)
+T\left(\left\lceil\frac n2\right\rceil\right)
+cn
\]

với \(T(0)\) hoặc \(T(1)\) là trường hợp cơ sở tùy cách định nghĩa đoạn rỗng. Việc làm tròn không làm thay đổi bậc tiệm cận: độ sâu cây vẫn \(O(\log n)\), và tổng công việc trộn ở mỗi mức vẫn \(O(n)\).

## 5. Giải truy hồi bằng cây đệ quy

Với \(n=2^k\), ta có:

\[
T(n)=2T(n/2)+cn
\]

Ở mức gốc, một bài toán kích thước \(n\) có chi phí trộn \(cn\).

Ở mức kế tiếp có hai bài toán kích thước \(n/2\). Mỗi bài toán tốn \(c(n/2)\) cho trộn, nên tổng chi phí của mức là:

\[
2\cdot c\frac n2=cn
\]

Ở mức thứ hai có bốn bài toán kích thước \(n/4\), tổng chi phí:

\[
4\cdot c\frac n4=cn
\]

Tương tự, ở mỗi mức chưa phải lá, tổng kích thước các đoạn là \(n\), nên tổng chi phí trộn ở mức đó là \(\Theta(n)\).

Số lần chia đôi để đạt đoạn kích thước 1 là:

\[
\log_2 n
\]

Do đó, tổng chi phí tại các mức trộn là:

\[
\Theta(n)\cdot\log_2 n
=\Theta(n\log n)
\]

Ở mức lá có \(n\) đoạn kích thước 1. Tổng chi phí cơ sở là \(\Theta(n)\), thấp hơn bậc \(n\log n\). Vì vậy:

\[
\boxed{T(n)=\Theta(n\log n)}
\]

### 5.1. Tính nghiệm chính xác trong mô hình đơn giản

Nếu dùng truy hồi:

\[
T(n)=2T(n/2)+cn,\qquad T(1)=d
\]

và \(n=2^k\), khai triển theo các mức cho:

\[
T(n)=cn\log_2 n+dn
\]

Số hạng \(cn\log_2n\) là tổng chi phí trộn; \(dn\) là tổng chi phí tại \(n\) lá. Bỏ các hằng số và xét bậc tăng:

\[
T(n)=\Theta(n\log n)
\]

## 6. Giải bằng định lý Master

Định lý Master xét truy hồi:

\[
T(n)=aT(n/b)+f(n)
\]

Với Merge Sort:

\[
a=2,\qquad b=2,\qquad f(n)=\Theta(n)
\]

Ta tính:

\[
n^{\log_b a}=n^{\log_2 2}=n
\]

Do \(f(n)=\Theta(n^{\log_b a})\), đây là trường hợp cân bằng của định lý Master. Kết quả:

\[
T(n)=\Theta(n\log n)
\]

Định lý Master cho kết quả nhanh, nhưng cây đệ quy giúp hiểu nguồn gốc của từng thành phần: mỗi mức trộn tốn tuyến tính, số mức là logarit.

## 7. Thời gian tốt nhất, trung bình và xấu nhất

Với Merge Sort chuẩn luôn chia hai nửa và thực hiện trộn đầy đủ, kích thước các bài toán con không phụ thuộc thứ tự ban đầu của dữ liệu. Mỗi mức xử lý tổng cộng \(n\) phần tử và có \(\Theta(\log n)\) mức.

Do đó:

| Trường hợp | Thời gian |
|---|---|
| Tốt nhất | \(\Theta(n\log n)\) |
| Trung bình | \(\Theta(n\log n)\) |
| Xấu nhất | \(\Theta(n\log n)\) |

Kết luận này áp dụng cho cách cài đặt chuẩn không bỏ qua bước trộn khi hai đoạn đã có thứ tự nối tiếp. Một biến thể có kiểm tra biên trước khi trộn có thể tránh một số lần trộn trong dữ liệu đã gần hoặc hoàn toàn có thứ tự; khi đó cần phân tích lại trường hợp tốt nhất theo mã giả cụ thể.

## 8. Bộ nhớ phụ gồm những thành phần nào?

Khi phân tích không gian, cần tách:

1. **Đầu vào:** mảng ban đầu gồm \(n\) phần tử. Nhiều phân tích không tính phần này vào bộ nhớ phụ.
2. **Vùng đệm trộn:** mảng tạm để ghi kết quả khi kết hợp hai nửa.
3. **Ngăn xếp đệ quy:** các khung lời gọi đang chờ lời gọi con.
4. **Biến cục bộ:** các chỉ số như lo, mid, hi, i, j, k.

Với cách cài đặt dùng một vùng đệm temp kích thước \(n\):

\[
M_{\text{buffer}}(n)=\Theta(n)
\]

Mỗi khung đệ quy giữ một số hằng biến và thông tin điều khiển, nên chi phí một khung là \(O(1)\). Độ sâu đệ quy là \(O(\log n)\), do đó:

\[
M_{\text{stack}}(n)=O(\log n)
\]

Tổng bộ nhớ phụ:

\[
M_{\text{aux}}(n)
=M_{\text{buffer}}(n)+M_{\text{stack}}(n)
=\Theta(n)+O(\log n)
=\boxed{\Theta(n)}
\]

Vùng đệm chi phối tổng bộ nhớ phụ.

## 9. Vì sao ngăn xếp chỉ là logarit?

Mỗi lời gọi chia đoạn hiện tại thành hai đoạn có kích thước gần một nửa. Độ sâu đệ quy h(n) thỏa:

\[
h(n)=h(\lceil n/2\rceil)+1
\]

với \(h(1)=0\). Sau \(k\) lần chia, kích thước đoạn không vượt quá khoảng \(n/2^k\). Để đạt kích thước 1, cần:

\[
\frac{n}{2^k}\leq1
\quad\Longrightarrow\quad
k\geq\log_2n
\]

Vì vậy:

\[
h(n)=\Theta(\log n)
\]

Mỗi khung lời gọi chỉ giữ một số biến và chỉ số hằng định, nên ngăn xếp là \(O(\log n)\).

Hai lời gọi con được thực hiện tuần tự trong mã giả. Khi lời gọi trái đang chạy, khung cha vẫn sống; sau khi nhánh trái trả về, nhánh phải mới được gọi. Không có toàn bộ \(n\) lời gọi cùng hoạt động ở một thời điểm.

## 10. Vùng đệm trộn và vòng đời bộ nhớ

Một cài đặt hiệu quả cấp phát vùng đệm một lần ở đầu thuật toán:

~~~text
MergeSortMain(A):
    temp = new array of length length(A)
    MergeSort(A, temp, 0, length(A))
~~~

Mọi lời gọi đệ quy dùng lại cùng vùng đệm cho đoạn của mình. Các lời gọi không ghi vào cùng vùng đệm một cách đồng thời trong cách thực hiện tuần tự; lời gọi cha chỉ trộn sau khi hai lời gọi con đã hoàn tất.

Cách này có các đặc điểm:

- Cấp phát một vùng đệm kích thước \(n\): \(O(n)\) bộ nhớ.
- Không phải cấp phát mảng tạm mới ở mỗi lần trộn.
- Mỗi phần tử được ghi và đọc trong vùng đệm ở các mức khác nhau.
- Vùng đệm tồn tại trong suốt lần chạy và được tái sử dụng.

Nếu cấp phát vùng đệm mới cho mỗi lần trộn, số lần cấp phát tăng theo số nút trong cây đệ quy, nhưng các vùng đệm không nhất thiết cùng tồn tại. Trong cách gọi chuẩn, một lời gọi chỉ thực hiện bước trộn sau khi các lời gọi con đã trả về. Nếu vùng đệm của lời gọi con được giải phóng khi kết thúc, đỉnh bộ nhớ vẫn có thể là \(O(n)\), vì vùng đệm lớn nhất được dùng ở lời gọi gốc.

Ngược lại, nếu chương trình giữ lại toàn bộ các mảng trung gian của mọi nút trong cây đệ quy, tổng dung lượng các mảng được giữ qua nhiều mức có thể lên đến \(\Theta(n\log n)\). Đó là một cách quản lý kết quả khác với Merge Sort chuẩn dùng một bộ đệm có thể tái sử dụng.

## 11. Có phải phải cộng bộ nhớ của mọi lời gọi?

Không. Bộ nhớ đỉnh là tổng dung lượng các vùng nhớ còn sống đồng thời tại một thời điểm, không phải tổng mọi vùng nhớ từng được cấp phát trong cả lần chạy.

Với lời gọi đệ quy tuần tự:

- Khung cha còn sống khi lời gọi con chạy.
- Khung của lời gọi con được giải phóng khi nó trả về.
- Lời gọi con thứ hai chỉ bắt đầu sau khi lời gọi con thứ nhất hoàn tất.
- Vùng đệm dùng chung vẫn tồn tại, nhưng không được nhân lên theo số nút của cây đệ quy.

Nếu mỗi lời gọi tạo một vùng tạm kích thước tỷ lệ với đoạn hiện tại và giữ nó trong lúc gọi con, các vùng đang sống trên một đường đệ quy có kích thước gần:

\[
n+\frac n2+\frac n4+\cdots<2n
\]

Tổng hình học này vẫn là \(O(n)\). Tuy nhiên, cách cấp phát và giữ tham chiếu có thể làm tăng hằng số bộ nhớ và số lần cấp phát. Phân tích chính xác phải dựa trên vòng đời của từng vùng.

## 12. Bộ nhớ khi dùng hai mảng con riêng

Một cách cài đặt khác tạo các mảng con mới cho hai nửa rồi trả về mảng đã trộn:

~~~text
MergeSortCopy(A):
    if length(A) <= 1:
        return A

    left = copy first half of A
    right = copy second half of A
    sortedLeft = MergeSortCopy(left)
    sortedRight = MergeSortCopy(right)
    return MergeIntoNewArray(sortedLeft, sortedRight)
~~~

Cách viết này dễ diễn đạt nhưng tạo nhiều đối tượng và sao chép dữ liệu. Khi tính đỉnh bộ nhớ, cần theo dõi:

- Mảng con cha có còn được giữ hay không.
- Kết quả nhánh trái có phải giữ trong khi tính nhánh phải không.
- Kết quả nhánh phải có còn tồn tại khi tạo mảng kết hợp không.
- Các mảng cũ có được giải phóng hoặc không còn tham chiếu sau khi kết hợp không.

Nếu các mảng trung gian không còn được tham chiếu sau khi kết hợp, tổng dung lượng còn sống trên một đường thực hiện thường vẫn có thể bị chặn bởi một cấp số nhân \(n+n/2+n/4+\cdots=O(n)\), cộng mảng kết quả ở giai đoạn kết hợp. Nhưng số lần cấp phát và sao chép vẫn lớn hơn cài đặt dùng một vùng đệm.

Nếu lưu mọi kết quả trung gian trong một bảng hoặc danh sách để tái sử dụng, bộ nhớ có thể tăng theo tổng kích thước ở mọi mức, tức \(\Theta(n\log n)\). Vì thế, phải phân biệt bộ nhớ đang sống với tổng dung lượng các kết quả được giữ lại có chủ ý.

## 13. Merge Sort từ dưới lên

Merge Sort cũng có thể được cài đặt lặp, không dùng đệ quy. Bắt đầu với các đoạn đã sắp xếp độ dài 1, sau đó trộn từng cặp đoạn để tạo các đoạn độ dài 2, 4, 8, ...

~~~text
BottomUpMergeSort(A):
    n = length(A)
    temp = new array of length n
    source = A
    destination = temp
    width = 1

    while width < n:
        start = 0
        while start < n:
            mid = min(start + width, n)
            end = min(start + 2 * width, n)
            MergeInto(source, destination, start, mid, end)
            start = start + 2 * width

        swap(source, destination)
        width = 2 * width

    if source is not A:
        copy source[0..n) to A
~~~

Ở mỗi vòng ngoài, tổng độ dài các đoạn được trộn không vượt quá \(n\). Số vòng ngoài là \(O(\log n)\), nên thời gian:

\[
T(n)=\Theta(n\log n)
\]

Cách lặp không cần ngăn xếp đệ quy, nên trạng thái điều khiển chỉ dùng \(O(1)\) bộ nhớ. Thủ tục MergeInto đọc từ mảng nguồn và ghi sang mảng đích; sau mỗi lượt, hai vai trò được đổi. Nếu kết thúc ở mảng phụ, kết quả được chép về mảng ban đầu. Vùng đệm vẫn cần \(O(n)\) bộ nhớ:

\[
M_{\text{aux}}(n)=\Theta(n)
\]

Khi cài đặt thực tế, cần bảo đảm mỗi lượt ghi đúng các đoạn vào vùng đích và đổi vai trò mảng nguồn/đích hoặc chép lại đúng cách. Mã giả trên nhấn mạnh cấu trúc các lượt trộn; việc quản lý hai vùng đệm cần nhất quán để tránh đọc dữ liệu đã bị ghi đè.

## 14. Merge Sort trên danh sách liên kết

Merge Sort có thể áp dụng cho danh sách liên kết bằng cách tìm điểm giữa, tách danh sách và trộn bằng cách thay đổi liên kết nút.

Khi trộn hai danh sách đã sắp xếp, ta nối nút nhỏ hơn tiếp theo vào danh sách kết quả. Nếu không tạo bản sao nút và chỉ thay đổi con trỏ, bước trộn có thể dùng \(O(1)\) bộ nhớ phụ ngoài các biến con trỏ.

Với phiên bản đệ quy:

- Thời gian vẫn \(\Theta(n\log n)\).
- Ngăn xếp đệ quy là \(O(\log n)\) nếu danh sách được chia cân bằng.
- Bộ nhớ phụ cho trộn có thể là \(O(1)\) nếu chỉ tái nối nút.

Với phiên bản lặp bottom-up, có thể loại bỏ cả ngăn xếp đệ quy và chỉ dùng số biến điều khiển hằng định, nếu thao tác chia và trộn danh sách được tổ chức phù hợp.

Do đó, câu “Merge Sort luôn cần \(O(n)\) bộ nhớ phụ” không đúng cho mọi biểu diễn. Kết luận \(O(n)\) áp dụng cho cách cài đặt chuẩn trên mảng cần vùng đệm; danh sách liên kết có thể trộn bằng tái nối nút.

## 15. Ổn định và ảnh hưởng đến chi phí

Merge Sort chuẩn có thể là thuật toán ổn định (stable): các phần tử có khóa bằng nhau giữ nguyên thứ tự tương đối như trong đầu vào. Trong mã giả, điều kiện chọn phần tử bên trái khi hai khóa bằng nhau giữ thứ tự tương đối:

~~~text
if left.key <= right.key:
    take left
else:
    take right
~~~

Vì nửa trái chứa các phần tử đứng trước trong dãy ban đầu, quy tắc này giữ thứ tự tương đối. Tính ổn định không làm thay đổi bậc thời gian hay bộ nhớ của cách cài đặt chuẩn. Tuy nhiên, nó có thể ảnh hưởng đến yêu cầu của ứng dụng, nhất là khi sắp xếp bản ghi theo nhiều khóa hoặc khi kết quả của lần sắp xếp trước cần được bảo toàn.

Nếu đổi quy tắc để lấy phần tử bên phải trước khi bằng nhau, thuật toán có thể mất tính ổn định dù vẫn có thời gian \(\Theta(n\log n)\).

## 16. Cận dưới cho sắp xếp dựa trên so sánh

Trong mô hình sắp xếp chỉ dùng phép so sánh giữa các khóa, có \(n!\) thứ tự đầu vào khác nhau cần phân biệt. Một thuật toán đúng phải có đủ kết quả lá trong cây quyết định để xác định thứ tự của mọi hoán vị.

Một cây quyết định nhị phân có chiều cao \(h\) có nhiều nhất \(2^h\) lá. Vì cần ít nhất \(n!\) lá:

\[
2^h\geq n!
\]

suy ra:

\[
h\geq\log_2(n!)=\Omega(n\log n)
\]

Do đó, mọi thuật toán sắp xếp dựa trên so sánh đều có cận dưới xấu nhất \(\Omega(n\log n)\). Merge Sort đạt \(\Theta(n\log n)\), nên tối ưu về bậc tiệm cận trong mô hình này.

Cận dưới không áp dụng trực tiếp cho các thuật toán sắp xếp không dựa hoàn toàn vào so sánh, chẳng hạn counting sort hoặc radix sort, vốn khai thác miền khóa và biểu diễn dữ liệu cụ thể.

## 17. Chi phí I/O và sắp xếp ngoài bộ nhớ

Nếu toàn bộ mảng không vừa RAM, chi phí đọc/ghi khối có thể chi phối thời gian. Merge Sort phù hợp với sắp xếp ngoài bộ nhớ vì các lượt trộn có thể đọc tuần tự nhiều dãy đã sắp xếp.

Một cách làm điển hình:

1. Đọc một khối dữ liệu vừa RAM.
2. Sắp xếp khối đó trong bộ nhớ và ghi thành một run đã sắp xếp.
3. Trộn nhiều run bằng cách giữ một bộ đệm đọc cho mỗi run và một bộ đệm ghi.
4. Lặp lại cho đến khi còn một run duy nhất.

Nếu mỗi khối I/O chứa \(B\) phần tử và bộ nhớ có thể chứa \(M\) phần tử, số lượt trộn và số lần đọc/ghi khối phụ thuộc số run ban đầu và số run có thể trộn đồng thời. Trong mô hình I/O, mục tiêu là giảm số lần chuyển khối giữa bộ nhớ ngoài và RAM, không chỉ giảm phép so sánh CPU.

Một lượt quét tuần tự \(n\) phần tử cần \(\Theta(n/B)\) lần I/O theo khối. Sắp xếp ngoài bộ nhớ thường có nhiều lượt đọc/ghi tuần tự, nên số lượt trộn là đại lượng quan trọng. Cách phân tích này bổ sung cho truy hồi thời gian CPU và bộ nhớ phụ trong RAM.

## 18. Song song hóa Merge Sort

Hai lời gọi đệ quy sắp xếp hai nửa độc lập và có thể chạy song song. Nếu có đủ bộ xử lý, thời gian hoàn thành hai nhánh có thể gần thời gian của nhánh lớn hơn thay vì tổng thời gian hai nhánh. Tuy nhiên, bước trộn vẫn cần phối hợp và có thể trở thành phần tuần tự hoặc cần thuật toán trộn song song.

Khi chạy hai nhánh đồng thời, bộ nhớ đỉnh có thể tăng vì:

- Hai nhánh cùng có ngăn xếp lời gọi đang hoạt động.
- Hai nhánh có thể cùng dùng vùng đệm cho các đoạn con khác nhau.
- Bộ lập lịch cần lưu trạng thái tác vụ và hàng đợi công việc.
- Bước trộn có thể tạo thêm bộ đệm hoặc phân vùng.

Nếu các nhánh dùng chung một vùng đệm, phải bảo đảm các vùng chỉ số ghi không chồng lấn khi chạy đồng thời. Không thể dùng nguyên phân tích bộ nhớ của phiên bản tuần tự mà không xem xét tính đồng thời và quyền sở hữu vùng nhớ.

## 19. Tóm tắt truy hồi và bộ nhớ

Với Merge Sort chuẩn trên mảng:

| Thành phần | Cách phân tích | Cận |
|---|---|---|
| Hai lời gọi con | \(2T(n/2)\) | Hai bài toán kích thước \(n/2\) |
| Trộn | \(\Theta(n)\) | Mỗi phần tử được xử lý tuyến tính |
| Số mức | \(\log_2 n\) | Chia đôi đến kích thước 1 |
| Tổng thời gian | \(T(n)=2T(n/2)+\Theta(n)\) | \(\Theta(n\log n)\) |
| Ngăn xếp đệ quy | Một đường lời gọi sâu nhất | \(O(\log n)\) |
| Vùng đệm | Một mảng tạm dùng chung | \(O(n)\) |
| Tổng bộ nhớ phụ | \(O(n)+O(\log n)\) | \(\Theta(n)\) |

Với Merge Sort trên danh sách liên kết dùng tái nối nút, vùng đệm phần tử có thể không cần thiết; bộ nhớ phụ chủ yếu là ngăn xếp \(O(\log n)\) trong phiên bản đệ quy.

## 20. Những lỗi thường gặp

- **Bỏ chi phí trộn khỏi truy hồi.** Mỗi mức phải xử lý tổng cộng \(n\) phần tử, nên có số hạng \(\Theta(n)\).
- **Cho rằng số lời gọi là số bộ nhớ đồng thời.** Hai nhánh được gọi tuần tự trong phiên bản chuẩn; không phải toàn bộ cây lời gọi cùng nằm trên stack.
- **Chỉ tính ngăn xếp mà quên vùng đệm.** Stack \(O(\log n)\) không phản ánh mảng tạm \(O(n)\).
- **Cộng bộ nhớ từng cấp phát thay cho bộ nhớ đang sống.** Phải xét vòng đời và thời điểm giải phóng vùng đệm.
- **Cho rằng mọi biến thể Merge Sort đều cần \(O(n)\) phụ.** Trên danh sách liên kết, trộn bằng tái nối nút có thể dùng \(O(1)\) bộ nhớ trộn.
- **Khẳng định mọi lần trộn đều có cùng số phép so sánh.** Số so sánh thay đổi theo dữ liệu, dù mã giả chuẩn vẫn có chi phí tổng thể tuyến tính mỗi mức.
- **Bỏ qua phép làm tròn khi \(n\) lẻ.** Hai bài toán con có kích thước sàn và trần; kết quả tiệm cận vẫn giữ nguyên.
- **Nhầm bộ nhớ đầu vào với bộ nhớ phụ.** Mảng gốc thường không được tính vào không gian phụ.
- **Không tính chi phí cấp phát và sao chép.** Nhiều mảng con có thể làm hệ số bộ nhớ và thời gian thực tế tăng.
- **Áp dụng phân tích tuần tự cho phiên bản song song.** Nhiều nhánh hoạt động đồng thời có thể làm tăng đỉnh bộ nhớ.

## 21. Bài tập tự luyện

**Bài 1.** Với \(n=16\), Merge Sort chuẩn có bao nhiêu mức trộn trước khi đến các đoạn một phần tử? Tổng chi phí trộn ở mỗi mức có bậc nào?

**Gợi ý đáp án:** Có \(\log_2 16=4\) mức trộn: các đoạn kích thước 16, 8, 4 và 2. Ở mỗi mức, tổng độ dài các đoạn được trộn là 16, nên chi phí mỗi mức là \(\Theta(16)\). Tổng thời gian là \(\Theta(16\log_2 16)\).

**Bài 2.** Giải truy hồi:

\[
T(n)=2T(n/2)+cn,\qquad T(1)=d
\]

với \(n\) là lũy thừa của 2.

**Gợi ý đáp án:** Cây đệ quy có \(\log_2 n\) mức trộn, mỗi mức tốn \(cn\), và \(n\) lá có tổng chi phí \(dn\). Do đó:

\[
T(n)=cn\log_2n+dn=\Theta(n\log n)
\]

**Bài 3.** Một cài đặt dùng một mảng tạm kích thước \(n\) và đệ quy chia đôi. Nếu mỗi khung lời gọi chỉ giữ \(O(1)\) biến, bộ nhớ phụ là bao nhiêu?

**Gợi ý đáp án:** Ngăn xếp có độ sâu \(O(\log n)\), vùng đệm là \(O(n)\). Tổng \(O(n+\log n)=\Theta(n)\).

**Bài 4.** Vì sao một lần trộn có thể thực hiện nhiều thao tác trong một bước, nhưng tổng chi phí của một lượt trộn vẫn là tuyến tính?

**Gợi ý đáp án:** Mỗi phần tử chỉ được đọc và ghi một số lần hằng định; các chỉ số tiến đơn điệu và không quay lại phần tử đã xử lý. Tổng số thao tác trên toàn bộ hai đoạn do đó bị chặn bởi hằng số nhân với \(a+b\), nên là \(\Theta(a+b)\).

## Kết luận

Merge Sort chia bài toán thành hai nửa và trộn hai kết quả trong thời gian tuyến tính. Truy hồi \(T(n)=2T(n/2)+\Theta(n)\) có nghiệm \(\Theta(n\log n)\), và cây đệ quy cho thấy mỗi mức đóng góp tổng công việc tuyến tính. Trên mảng, ngăn xếp đệ quy cần \(O(\log n)\) nhưng vùng đệm trộn cần \(O(n)\), nên tổng bộ nhớ phụ là \(\Theta(n)\). Cần phân tích theo đúng cách cài đặt: vùng đệm dùng chung, mảng con được cấp phát, tái nối nút trong danh sách liên kết và thực hiện song song có vòng đời bộ nhớ khác nhau. Khi dữ liệu vượt RAM, các lượt trộn tuần tự còn phải được đánh giá theo số lần I/O khối.
