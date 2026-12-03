# Cận so sánh cho tìm kiếm trong một dãy đã sắp xếp

Một dãy đã sắp xếp cho phép tìm kiếm nhanh hơn nhiều so với việc kiểm tra lần lượt từng phần tử. Tìm kiếm nhị phân chỉ cần \(O(\log n)\) phép so sánh trong trường hợp xấu nhất. Nhưng liệu có thuật toán dựa trên so sánh nào nhanh hơn về bậc tiệm cận nếu dãy đã được sắp xếp sẵn?

Để trả lời, ta dùng mô hình cây quyết định so sánh. Mỗi phép so sánh giữa khóa cần tìm và một phần tử trong dãy tạo ra một số nhánh kết quả hữu hạn. Một thuật toán phải phân biệt đủ các trường hợp đầu ra khác nhau, nên cây quyết định cần đủ lá. Chiều cao cây vì thế có cận dưới logarithm theo số trường hợp phải phân biệt.

Kết hợp cận dưới này với cận trên của tìm kiếm nhị phân, ta chứng minh được tìm kiếm nhị phân là tối ưu về bậc tiệm cận trong mô hình so sánh: \(\Theta(\log n)\) phép so sánh ở trường hợp xấu nhất.

Sau bài học, người học có thể:

- Xác định mô hình so sánh áp dụng cho tìm kiếm trong dãy đã sắp xếp.
- Mô tả cây quyết định và số kết quả có thể xảy ra.
- Chứng minh cận dưới \(\Omega(\log n)\) bằng cách đếm số lá.
- Giải thích vì sao tìm kiếm nhị phân đạt cận trên \(O(\log n)\).
- Kết luận tính tối ưu tiệm cận của tìm kiếm nhị phân trong mô hình so sánh.
- Nhận biết các giả định mà cận dưới phụ thuộc và những cách tiếp cận nằm ngoài mô hình.

## 1. Bài toán tìm kiếm trong dãy đã sắp xếp

Cho dãy tăng nghiêm ngặt:

\[
A[0]<A[1]<\cdots<A[n-1].
\]

Với khóa truy vấn \(x\), thuật toán cần xác định:

- \(x\) có xuất hiện trong dãy hay không.
- Nếu có, vị trí của phần tử bằng \(x\).
- Nếu không, có thể chỉ trả về “không tìm thấy” hoặc trả về vị trí chèn để dãy vẫn có thứ tự.

Ta giả sử các khóa phân biệt để có đúng một vị trí cho mỗi khóa xuất hiện. Nếu dãy có phần tử trùng nhau, cần quy định trả về vị trí đầu tiên, cuối cùng hay bất kỳ vị trí bằng khóa; phần phân tích cơ bản vẫn có thể áp dụng sau khi xác định tập kết quả cần phân biệt.

Kích thước đầu vào là \(n\). Ta đếm số phép so sánh giữa \(x\) và một phần tử của dãy. Các phép toán chỉ số và cập nhật biên được xem là chi phí hằng số cho mỗi bước.

## 2. Mô hình so sánh

Trong mô hình so sánh, thuật toán học về vị trí của \(x\) bằng cách so sánh \(x\) với các phần tử trong dãy. Một phép so sánh có thể cho ba kết quả:

\[
x<A[i],\qquad x=A[i],\qquad x>A[i].
\]

Thuật toán được phép chọn phần tử tiếp theo để so sánh dựa trên các kết quả trước đó. Nó không được dùng trực tiếp biểu diễn bit của khóa, tra bảng theo giá trị số nguyên hoặc khai thác một miền khóa nhỏ bằng phép truy cập ngoài mô hình.

Mô hình này phù hợp để đánh giá thuật toán tìm kiếm tổng quát khi khóa chỉ hỗ trợ phép so sánh. Nó cũng giúp ta chứng minh giới hạn thông tin: mỗi phép so sánh chỉ có thể chia các trường hợp có thể thành tối đa ba nhóm.

Nếu khóa là số nguyên trong miền nhỏ và thuật toán được phép dùng trực tiếp giá trị làm chỉ số, hoặc đã có bảng băm tra cứu, giả định mô hình so sánh có thể không còn phù hợp. Cận dưới trong bài này phải luôn được đọc cùng với mô hình và các giả định của nó.

## 3. Cây quyết định so sánh

Một thuật toán tìm kiếm dựa trên so sánh có thể được biểu diễn bằng cây quyết định:

- Mỗi nút trong biểu diễn một phép so sánh \(x\) với một phần tử \(A[i]\).
- Ba cạnh đi ra tương ứng với kết quả nhỏ hơn, bằng hoặc lớn hơn.
- Mỗi lá biểu diễn kết luận mà thuật toán trả về.

Ví dụ, ở gốc thuật toán so sánh \(x\) với phần tử giữa. Nếu bằng, nó kết thúc. Nếu nhỏ hơn, nó chỉ tiếp tục tìm ở nửa trái. Nếu lớn hơn, nó chỉ tiếp tục tìm ở nửa phải.

                    so sánh x với A[mid]
                    /       |       \
                 nhỏ hơn   bằng    lớn hơn
                   /        |         \
             tìm nửa trái  trả mid  tìm nửa phải

Một đường từ gốc đến lá tương ứng với chuỗi kết quả so sánh trong một lần chạy. Độ dài đường đi là số phép so sánh đã thực hiện. Chiều cao của cây là số phép so sánh lớn nhất trên mọi đầu vào, tức chi phí xấu nhất.

## 4. Cần bao nhiêu kết quả phải phân biệt?

Với \(n\) phần tử phân biệt, có ít nhất \(n+1\) loại kết quả cho truy vấn tìm kiếm:

1. \(x=A[0]\), trả về vị trí 0.
2. \(x=A[1]\), trả về vị trí 1.
3. Tiếp tục đến \(x=A[n-1]\), trả về vị trí \(n-1\).
4. \(x\) không bằng bất kỳ phần tử nào, trả về không tìm thấy.

Mỗi vị trí tìm thấy là một kết quả khác nhau, và kết quả không tìm thấy cũng khác các vị trí đó. Một lá của cây quyết định không thể trả về hai kết quả khác nhau cho cùng một chuỗi kết quả so sánh. Vì vậy, cây cần ít nhất \(n+1\) lá.

Nếu giao diện yêu cầu trả về vị trí chèn khi không tìm thấy, có \(n+1\) khoảng trống giữa và ở hai đầu dãy. Các khoảng trống có thể cần được phân biệt riêng. Tùy quy ước kết quả, số lá cần có thể lớn hơn; chỉ cần cận \(n+1\) là đã đủ chứng minh bậc logarithm.

## 5. Cận dưới bằng cách đếm lá

Giả sử cây quyết định có chiều cao \(h\). Mỗi nút có tối đa ba nhánh, nên số lá tối đa của một cây ba nhánh có chiều cao \(h\) không vượt quá:

\[
1+3+3^2+\cdots+3^h
=\frac{3^{h+1}-1}{2}.
\]

Một cận đơn giản hơn là số lá không vượt quá \(3^h\) nếu mọi đường đi có không quá \(h\) phép so sánh và ta xét số chuỗi kết quả tối đa. Do cây cần ít nhất \(n+1\) lá:

\[
3^h\ge n+1.
\]

Lấy logarithm cơ số 3:

\[
h\ge \log_3(n+1).
\]

Do đó:

\[
\boxed{h=\Omega(\log n).}
\]

Đây là cận dưới cho số phép so sánh trong trường hợp xấu nhất của mọi thuật toán tìm kiếm dựa trên mô hình so sánh đã nêu. Hệ số cơ số 3 không ảnh hưởng đến bậc tiệm cận vì:

\[
\log_3 n=\frac{\log_2 n}{\log_2 3}
=\Theta(\log n).
\]

Có thể dùng công thức tổng số nút chính xác hơn để thu được một hằng số khác, nhưng kết luận \(\Omega(\log n)\) không thay đổi.

## 6. Cận dưới cho bài toán trả về vị trí chèn

Nếu thuật toán phải trả về vị trí chèn của \(x\), các trường hợp \(x\) nằm trong từng khoảng trống phải được phân biệt. Có \(n+1\) khoảng:

\[
(-\infty,A[0]),\ (A[0],A[1]),\ldots,
(A[n-2],A[n-1]),\ (A[n-1],+\infty).
\]

Trên các đầu vào không bằng bất kỳ phần tử nào, một phép so sánh \(x\) với \(A[i]\) chỉ có thể cho kết quả nhỏ hơn hoặc lớn hơn; nhánh bằng không xảy ra. Cây con xét riêng các truy vấn không tìm thấy vì thế là cây nhị phân.

Để trả về đúng một trong \(n+1\) vị trí chèn, cây nhị phân này cần ít nhất \(n+1\) lá. Nếu chiều cao của nó là \(h\), số lá không vượt \(2^h\), do đó:

\[
2^h\ge n+1
\quad\Longrightarrow\quad
h\ge\log_2(n+1).
\]

Đây là một cận với cơ số 2 cho biến thể cần xác định vị trí chèn. Nó vẫn cho kết luận \(\Omega(\log n)\), và minh họa cách thông tin đầu ra cụ thể có thể tạo ra cận mạnh hơn về hằng số.

## 7. Tìm kiếm nhị phân đạt cận trên

Tìm kiếm nhị phân chọn phần tử giữa đoạn ứng viên, so sánh với \(x\), rồi bỏ đi một nửa không thể chứa kết quả:

    binarySearch(A, x):
        low = 0
        high = n - 1

        while low <= high:
            mid = low + (high - low) // 2

            if x == A[mid]:
                return mid
            else if x < A[mid]:
                high = mid - 1
            else:
                low = mid + 1

        return NOT_FOUND

Nếu không tìm thấy ở bước hiện tại, đoạn ứng viên còn lại có kích thước không quá khoảng một nửa đoạn trước đó. Gọi \(C(n)\) là số phép so sánh xấu nhất:

\[
C(n)\le C(\lceil n/2\rceil)+1,
\]

với \(C(0)=0\) hoặc một hằng số tùy cách cài đặt.

Sau \(k\) bước, kích thước đoạn còn lại không vượt:

\[
\left\lceil\frac{n}{2^k}\right\rceil.
\]

Khi \(2^k>n\), đoạn không thể còn phần tử. Vì vậy, số bước tối đa là \(O(\log n)\):

\[
C(n)=O(\log n).
\]

## 8. Kết luận tối ưu tiệm cận

Ta đã có hai kết quả:

- Mọi thuật toán tìm kiếm dựa trên so sánh cần ít nhất \(\Omega(\log n)\) phép so sánh trong trường hợp xấu nhất.
- Tìm kiếm nhị phân dùng không quá \(O(\log n)\) phép so sánh trong trường hợp xấu nhất.

Kết hợp:

\[
\Omega(\log n)\le C_{\mathrm{optimal}}(n)
\le C_{\mathrm{binary}}(n)=O(\log n).
\]

Do đó:

\[
\boxed{C_{\mathrm{optimal}}(n)=\Theta(\log n).}
\]

Tìm kiếm nhị phân là tối ưu về bậc tiệm cận trong mô hình so sánh cho một truy vấn trên dãy đã sắp xếp. Điều này không khẳng định mọi biến thể nhị phân có số phép so sánh chính xác nhỏ nhất ở mọi kích thước; kết luận chỉ nói rằng không thuật toán nào trong mô hình có thể cải thiện bậc tiệm cận dưới logarithm ở trường hợp xấu nhất.

## 9. Vì sao tìm kiếm tuyến tính không đạt cận này?

Tìm kiếm tuyến tính kiểm tra lần lượt:

    for i = 0 .. n - 1:
        if A[i] == x:
            return i
    return NOT_FOUND

Trong trường hợp xấu nhất, khóa nằm ở cuối hoặc không xuất hiện, nên cần \(\Theta(n)\) phép kiểm tra. Thuật toán không tận dụng quan hệ thứ tự giữa các phần tử để loại bỏ cả một đoạn sau mỗi phép so sánh.

Tìm kiếm nhị phân dùng chính thông tin dãy đã sắp xếp: nếu \(x<A[mid]\), mọi phần tử từ \(mid\) trở đi đều không thể bằng \(x\). Một phép so sánh vì thế loại được gần một nửa ứng viên.

Sự khác biệt không nằm ở việc tuyến tính có so sánh ít chính xác hơn, mà ở lượng thông tin có thể suy ra từ thứ tự đã biết.

## 10. Cận dưới và tìm kiếm thành công hoặc thất bại

Có thể phát biểu bài toán theo các yêu cầu đầu ra khác nhau:

| Yêu cầu | Số trường hợp đầu ra tối thiểu | Cận so sánh xấu nhất |
|---|---:|---:|
| Chỉ xác định có tìm thấy hay không | \(n+1\) kết quả (mỗi vị trí tìm thấy và một kết quả không tìm thấy) | \(\Omega(\log n)\) bằng cây tối đa ba nhánh |
| Trả về chỉ số của khóa nếu có | Ít nhất \(n+1\) kết quả | \(\Omega(\log n)\) |
| Trả về vị trí chèn cho mọi khóa | \(n+1\) khoảng chèn cần phân biệt | \(\Omega(\log n)\), có thể dùng cây nhị phân trên truy vấn không bằng phần tử |
| Biết trước khóa chắc chắn có trong dãy | \(n\) vị trí | \(\Omega(\log n)\) |

Trong trường hợp khóa chắc chắn có trong dãy, vẫn phải phân biệt \(n\) vị trí. Cây quyết định có tối đa ba nhánh ở mỗi phép so sánh nên cần chiều cao ít nhất \(\log_3 n\), vẫn là \(\Omega(\log n)\).

Nếu chỉ quan tâm một tập con vị trí hoặc có thông tin phân phối đặc biệt, bài toán có thể thay đổi. Cận dưới luôn gắn với tập trường hợp mà thuật toán bắt buộc phải phân biệt.

## 11. Cận trung bình dưới phân phối truy vấn đều

Với biến thể trả về vị trí chèn, xét các truy vấn không trùng phần tử trong \(n+1\) khoảng và giả sử các khoảng có xác suất bằng nhau. Cây quyết định trên các truy vấn này là cây nhị phân vì mỗi phép so sánh chỉ có kết quả nhỏ hơn hoặc lớn hơn.

Một cây nhị phân có \(L\) lá phải có độ dài đường đi trung bình ít nhất cỡ \(\log_2 L\) khi các lá được chọn đều. Có thể thấy điều này từ bất đẳng thức mã tiền tố: độ sâu lá là độ dài mã nhị phân phân biệt các trường hợp; mã phân biệt \(L\) trường hợp cần trung bình ít nhất \(\log_2 L\) bit.

Với \(L=n+1\), số phép so sánh trung bình trên phân phối đều các khoảng cũng có cận dưới:

\[
\mathbb{E}[C]\ge\log_2(n+1).
\]

Đây là một phát biểu trung bình theo phân phối truy vấn cụ thể. Nó không thay thế cận xấu nhất và không có nghĩa mọi phân phối đều tạo cùng cận trung bình. Nếu một số khoảng có xác suất lớn hơn nhiều, thuật toán có thể tối ưu cho những truy vấn thường gặp và giảm số so sánh kỳ vọng theo phân phối đó.

## 12. Cận dưới áp dụng cho mô hình nào?

Cận \(\Omega(\log n)\) được chứng minh cho thuật toán dựa trên so sánh khóa truy vấn với các phần tử của dãy, trong đó thông tin về thứ tự thu được qua các kết quả so sánh.

Một số cách tiếp cận khác có thể thay đổi bài toán hoặc mô hình:

- **Miền khóa nhỏ:** nếu khóa là số nguyên trong \([0,U)\), có thể dùng bảng đánh dấu hoặc trực tiếp địa chỉ theo giá trị, với chi phí phụ thuộc \(U\).
- **Bảng băm đã xây dựng:** có thể hỗ trợ tra cứu kỳ vọng \(O(1)\), nhưng cần chi phí tiền xử lý, bộ nhớ và giả định về hàm băm.
- **Chỉ mục bổ sung:** nếu có dữ liệu phụ được xây dựng trước, truy vấn có thể dùng thông tin ngoài dãy để giảm số phép so sánh.
- **Mô hình word-RAM:** các phép toán trên từ máy và truy cập bộ nhớ có thể khai thác cấu trúc số nguyên, nên cận so sánh không nhất thiết áp dụng.

Các phương pháp này không bác bỏ cận dưới. Chúng sử dụng thêm giả định, tài nguyên hoặc phép toán mà mô hình so sánh ban đầu không cho phép. Khi phát biểu một lower bound, phải nêu rõ mô hình tính toán và chi phí nào đang được đếm.

## 13. Nhiều truy vấn và chi phí tiền xử lý

Nếu có \(q\) truy vấn trên cùng một dãy đã sắp xếp, chạy tìm kiếm nhị phân độc lập cho từng truy vấn tốn:

\[
O(q\log n).
\]

Nếu cần xây dựng thêm chỉ mục hoặc bảng băm, phải tính cả thời gian và bộ nhớ tiền xử lý. Ví dụ, tạo bảng băm từ \(n\) phần tử thường cần \(O(n)\) thời gian kỳ vọng và \(O(n)\) bộ nhớ; sau đó tra cứu có thể có thời gian kỳ vọng \(O(1)\) dưới các giả định phù hợp.

Khi \(q\) lớn, chi phí tiền xử lý có thể được phân bổ trên nhiều truy vấn. Nhưng đây là một mô hình bài toán khác với một truy vấn tìm kiếm bằng so sánh trên dãy đã sắp xếp. Cần so sánh tổng chi phí:

\[
T_{\mathrm{total}}
=T_{\mathrm{preprocess}}+qT_{\mathrm{query}}.
\]

Không nên áp dụng cận dưới của một truy vấn đơn lẻ cho toàn bộ hệ thống có chỉ mục phụ mà không xem xét phần tiền xử lý và mô hình truy cập.

## 14. Quy trình chứng minh một cận dưới tìm kiếm

Khi cần chứng minh thuật toán tìm kiếm không thể tốt hơn một mức nào đó, hãy thực hiện:

1. **Nêu mô hình tính toán.** Thuật toán được dùng những phép so sánh nào? Có được dùng trực tiếp giá trị khóa hay chỉ thứ tự?
2. **Liệt kê các trường hợp phải phân biệt.** Mỗi vị trí tìm thấy, trạng thái không tìm thấy hoặc khoảng chèn có phải là đầu ra khác nhau không?
3. **Chọn cấu trúc quyết định.** Biểu diễn mỗi phép so sánh thành một nút và mỗi kết luận thành một lá.
4. **Đếm số nhánh tối đa.** Một phép so sánh trichotomy có tối đa ba kết quả; trên các truy vấn không bằng phần tử, chỉ còn hai kết quả.
5. **Đếm số lá cần thiết.** Cây phải có ít nhất một lá cho mỗi kết quả mà thuật toán bắt buộc phân biệt.
6. **Liên hệ số lá với chiều cao.** Cây có nhánh tối đa \(b\) và chiều cao \(h\) có không quá \(b^h\) chuỗi kết quả.
7. **Giải bất đẳng thức.** Nếu cần ít nhất \(M\) lá thì \(b^h\ge M\), suy ra \(h\ge\log_b M\).
8. **So sánh với thuật toán cụ thể.** Tìm một thuật toán có cận trên cùng bậc để chứng minh tính tối ưu tiệm cận.
9. **Kiểm tra phạm vi kết luận.** Cận đang nói về worst-case, average-case, số phép so sánh hay tổng thời gian?

## 15. Những lỗi thường gặp

**Đếm số phần tử mà không đếm số kết quả cần phân biệt.** Cận cây quyết định đến từ số lá bắt buộc, không chỉ từ số phần tử được lưu.

**Dùng số nhánh sai.** Một phép so sánh trichotomy có tối đa ba kết quả. Khi chỉ xét khóa không bằng phần tử trong dãy, nhánh bằng không thể xảy ra và cây con tương ứng là nhị phân.

**Cho rằng mọi lá phải tương ứng với một khoảng chèn.** Nếu giao diện chỉ trả về “không tìm thấy”, các khoảng không chứa phần tử có thể cùng cho một kết quả. Chỉ yêu cầu trả về vị trí chèn mới buộc phân biệt từng khoảng.

**Kết luận cận chính xác từ một cận logarithm.** Cây ba nhánh cho \(\log_3 n\), còn tìm kiếm nhị phân thường được phân tích bằng \(\log_2 n\). Hai biểu thức có cùng bậc \(\Theta(\log n)\), nhưng không chứng minh số phép so sánh chính xác tối thiểu ở mọi kích thước.

**Bỏ qua giả định so sánh.** Truy cập trực tiếp theo khóa số nguyên, bảng băm hoặc chỉ mục phụ có thể nằm ngoài mô hình. Cận dưới phải nêu rõ phạm vi.

**Nhầm cận xấu nhất với cận trung bình.** Một cây có chiều cao lớn có thể có nhiều lá nông và một số lá sâu. Cận trung bình cần biết phân phối truy vấn hoặc dùng lập luận entropy phù hợp.

**Bỏ qua tiền xử lý của nhiều truy vấn.** Nếu có chỉ mục bổ sung, cần tính chi phí xây dựng và số truy vấn được phục vụ trước khi so sánh tổng chi phí.

## 16. Bài tập tự kiểm tra

### Bài 1. Đếm lá

Một thuật toán tìm kiếm so sánh khóa truy vấn với phần tử trong dãy và mỗi phép so sánh có tối đa ba kết quả. Nếu cần phân biệt ít nhất \(n+1\) kết quả, hãy suy ra cận dưới cho chiều cao cây quyết định.

**Gợi ý:** Cây cao \(h\) có không quá \(3^h\) chuỗi kết quả.

### Bài 2. Vị trí chèn

Một hàm phải trả về vị trí chèn của khóa không xuất hiện trong dãy gồm \(n\) phần tử. Có bao nhiêu khoảng chèn? Vì sao trên những đầu vào này, cây quyết định chỉ có hai nhánh khả dĩ ở mỗi phép so sánh?

**Gợi ý:** Xét các khoảng trước phần tử đầu, giữa hai phần tử liên tiếp và sau phần tử cuối.

### Bài 3. Tìm kiếm nhị phân

Giả sử mỗi bước tìm kiếm nhị phân giảm số phần tử ứng viên còn tối đa một nửa. Hãy tìm số bước đủ để đoạn ứng viên rỗng và suy ra cận trên.

**Gợi ý:** Giải bất đẳng thức \(n/2^k<1\).

### Bài 4. Tính tối ưu

Một thuật toán có cận dưới \(\Omega(\log n)\), còn tìm kiếm nhị phân có cận trên \(O(\log n)\). Hãy giải thích vì sao có thể kết luận bậc tối ưu là \(\Theta(\log n)\), nhưng không thể từ đó kết luận chính xác hằng số so sánh nhỏ nhất.

**Gợi ý:** Kết hợp hai cận tiệm cận và phân biệt bậc tăng trưởng với hằng số.

### Bài 5. Ngoài mô hình so sánh

Khóa là số nguyên trong miền \([0,999]\). Một chương trình tạo bảng Boolean đánh dấu khóa nào xuất hiện. Vì sao việc tra cứu sau đó không mâu thuẫn với cận \(\Omega(\log n)\) của tìm kiếm so sánh?

**Gợi ý:** Bảng đánh dấu dùng trực tiếp giá trị khóa để truy cập và cần tiền xử lý/bộ nhớ; nó không tuân theo mô hình chỉ học thông tin qua so sánh.

## 17. Kết luận

Trong mô hình so sánh, một thuật toán tìm kiếm phải phân biệt đủ các kết quả có thể có. Cây quyết định có tối đa ba nhánh cho mỗi phép so sánh, nên để có ít nhất \(n+1\) kết quả cần thiết, chiều cao phải là \(\Omega(\log n)\). Với yêu cầu trả về vị trí chèn, các truy vấn không bằng phần tử tạo thành \(n+1\) khoảng và cho một lập luận cây nhị phân tương ứng.

Tìm kiếm nhị phân giảm đoạn ứng viên đi khoảng một nửa sau mỗi phép so sánh, nên dùng \(O(\log n)\) phép so sánh. Kết hợp cận dưới và cận trên, ta có độ phức tạp tối ưu \(\Theta(\log n)\) trong trường hợp xấu nhất của mô hình so sánh. Kết luận này phụ thuộc vào mô hình: miền khóa nhỏ, bảng băm hoặc chỉ mục tiền xử lý có thể sử dụng tài nguyên khác để giải quyết một bài toán truy vấn mở rộng.
