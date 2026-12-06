# Sắp xếp nổi bọt với hoặc không có điều kiện dừng sớm

Sắp xếp nổi bọt (bubble sort) là thuật toán sắp xếp dựa trên việc so sánh các cặp phần tử kề nhau và đổi chỗ khi chúng sai thứ tự. Sau mỗi lượt quét từ trái sang phải, phần tử lớn nhất trong vùng chưa được sắp xếp sẽ nổi về cuối vùng đó. Lặp lại quá trình này giúp đưa toàn bộ dãy về thứ tự tăng dần.

Hai cách cài đặt thường gặp khác nhau ở điều kiện dừng. Phiên bản cơ bản luôn thực hiện đủ số lượt đã định, kể cả khi dãy đã có thứ tự. Phiên bản có dừng sớm ghi nhận trong mỗi lượt có xảy ra phép đổi chỗ hay không; nếu không có cặp kề nào cần đổi, thuật toán kết luận dãy đã được sắp xếp và kết thúc. Sự khác biệt này không làm thay đổi trường hợp xấu nhất, nhưng cải thiện đáng kể trường hợp đầu vào vốn đã có thứ tự.

Trong module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**, việc đánh giá thuật toán cần gắn số phép so sánh, số lần đổi chỗ, số lượt quét, bộ nhớ phụ và tính đúng đắn với kích thước đầu vào. Bài học này mô tả hai phiên bản bubble sort, chứng minh bất biến của từng lượt, đếm phép toán, phân tích tốt nhất/trung bình/xấu nhất, giải thích tính ổn định và tại chỗ, đồng thời chỉ ra khi nào điều kiện dừng sớm có ích.

## 1. Ý tưởng của sắp xếp nổi bọt

Xét dãy cần sắp xếp tăng dần:

\[
A[0],A[1],\ldots,A[n-1].
\]

Ta so sánh từng cặp kề nhau:

\[
(A[0],A[1]),(A[1],A[2]),\ldots,(A[n-2],A[n-1]).
\]

Nếu phần tử bên trái lớn hơn phần tử bên phải, ta đổi chỗ chúng. Khi quét từ trái sang phải, phần tử lớn hơn dần được đẩy về phía cuối dãy. Sau lượt quét đầu tiên, phần tử lớn nhất nằm ở vị trí cuối. Sau lượt thứ hai, hai phần tử lớn nhất nằm ở hai vị trí cuối theo đúng thứ tự, và cứ tiếp tục như vậy.

Ví dụ, với dãy:

\[
[5,1,4,2,8]
\]

lượt đầu có thể diễn ra như sau:

~~~text
[5, 1, 4, 2, 8]
 5 > 1  -> [1, 5, 4, 2, 8]
 5 > 4  -> [1, 4, 5, 2, 8]
 5 > 2  -> [1, 4, 2, 5, 8]
 5 < 8  -> [1, 4, 2, 5, 8]
~~~

Sau lượt đầu, phần tử lớn nhất là 8 đã ở cuối. Lượt tiếp theo chỉ cần xét phần còn lại trước vị trí cuối đó.

## 2. Phiên bản cơ bản không dừng sớm

Phiên bản cơ bản thực hiện \(n-1\) lượt. Ở lượt thứ \(i\), tính từ 0, phần tử lớn nhất trong vùng chưa sắp xếp được đưa đến vị trí \(n-1-i\). Vì vậy, lượt sau không cần so sánh lại phần đuôi đã đúng thứ tự.

~~~text
bubbleSort(A):
    n = length(A)
    for i = 0 to n - 2:
        for j = 0 to n - i - 2:
            if A[j] > A[j + 1]:
                swap(A[j], A[j + 1])
~~~

Vòng ngoài có \(n-1\) lượt. Số phép so sánh ở từng lượt lần lượt là:

\[
(n-1),(n-2),\ldots,2,1.
\]

Do đó tổng số phép so sánh là:

\[
C(n)=\sum_{k=1}^{n-1}k
=\frac{n(n-1)}{2}.
\]

Số phép so sánh này không phụ thuộc dãy ban đầu. Ngay cả khi dãy đã tăng dần, phiên bản không dừng sớm vẫn chạy hết các vòng lặp và thực hiện đúng số so sánh trên.

## 3. Phiên bản có điều kiện dừng sớm

Ta thêm biến Boolean, chẳng hạn **swapped**, để ghi nhận lượt hiện tại có đổi chỗ phần tử nào không:

~~~text
bubbleSortEarlyExit(A):
    n = length(A)

    for end = n - 1 down to 1:
        swapped = false

        for j = 0 to end - 1:
            if A[j] > A[j + 1]:
                swap(A[j], A[j + 1])
                swapped = true

        if swapped == false:
            break
~~~

Nếu một lượt quét không thực hiện phép đổi chỗ nào, mọi cặp kề nhau đều đã thỏa \(A[j]\le A[j+1]\). Khi đó toàn bộ dãy đã tăng dần và không cần lượt tiếp theo.

Nếu dãy ban đầu đã tăng dần, thuật toán thực hiện một lượt gồm \(n-1\) phép so sánh, không đổi chỗ, rồi dừng. Thời gian tốt nhất giảm từ \(\Theta(n^2)\) xuống \(\Theta(n)\).

Điều kiện dừng sớm không làm giảm số lượt cần thiết trong mọi trường hợp. Nếu dãy đảo ngược, thuật toán vẫn cần \(n-1\) lượt và có cùng bậc thời gian \(O(n^2)\) như phiên bản cơ bản.

## 4. Mô phỏng một ví dụ qua nhiều lượt

Xét dãy:

\[
[4,3,2,1].
\]

Với phiên bản có dừng sớm:

| Lượt | Dãy sau lượt | Số so sánh | Số đổi chỗ | Vùng chưa cố định |
|---:|---|---:|---:|---|
| 1 | [3, 2, 1, 4] | 3 | 3 | [0,2] |
| 2 | [2, 1, 3, 4] | 2 | 2 | [0,1] |
| 3 | [1, 2, 3, 4] | 1 | 1 | [0,0] |

Mỗi lượt đưa phần tử lớn nhất của vùng chưa cố định đến cuối vùng đó. Ở lượt cuối, vùng còn một phần tử nên không cần so sánh thêm; thuật toán đã thực hiện ba lượt và hoàn tất.

Với dãy đã tăng dần:

\[
[1,2,3,4],
\]

phiên bản có dừng sớm chỉ quét một lượt, thực hiện ba phép so sánh và không đổi chỗ. Phiên bản cơ bản vẫn thực hiện ba lượt với tổng \(3+2+1=6\) phép so sánh.

## 5. Bất biến của một lượt quét

Để chứng minh bubble sort đúng, ta xét một lượt quét từ trái sang phải trên vùng chưa sắp xếp.

Trong lượt quét, sau khi đã xử lý cặp kết thúc tại chỉ số \(j\), phần tử ở vị trí \(j+1\) là phần tử lớn nhất trong đoạn đã quét từ đầu vùng đến \(j+1\).

Lý do:

- Ban đầu, phần tử đầu vùng là phần tử lớn nhất của đoạn chỉ có một phần tử.
- Khi xét cặp \(A[j]\) và \(A[j+1]\), nếu \(A[j]>A[j+1]\), đổi chỗ để phần tử lớn hơn sang phải.
- Nếu \(A[j]\le A[j+1]\), phần tử ở bên phải vốn đã không nhỏ hơn phần tử bên trái.
- Vì vậy sau phép so sánh, phần tử lớn nhất của đoạn đã xét nằm ở vị trí \(j+1\).

Khi kết thúc lượt, phần tử lớn nhất của toàn vùng chưa sắp xếp nằm ở cuối vùng. Ta có thể loại vị trí đó khỏi các lượt sau.

## 6. Chứng minh tính đúng đắn bằng quy nạp theo số lượt

Ta chứng minh rằng sau \(i\) lượt hoàn tất, \(i\) phần tử lớn nhất của mảng nằm ở \(i\) vị trí cuối và đã được sắp xếp tăng dần.

**Cơ sở:** Trước lượt đầu, chưa có phần tử nào được cố định ở cuối; mệnh đề đúng một cách hiển nhiên.

**Bước quy nạp:** Giả sử sau \(i\) lượt, \(i\) phần tử lớn nhất đã nằm đúng ở cuối. Lượt tiếp theo chỉ xét vùng đứng trước phần đuôi này. Theo bất biến của lượt quét, phần tử lớn nhất trong vùng còn lại sẽ được đưa đến cuối vùng đó. Vị trí mới này đứng ngay trước phần đuôi đã cố định và phần tử tại đó không nhỏ hơn các phần tử còn lại. Do đó sau lượt mới, \(i+1\) phần tử lớn nhất đã nằm đúng ở cuối.

Sau tối đa \(n-1\) lượt, chỉ còn một phần tử chưa cố định. Phần tử đó phải là nhỏ nhất và nằm ở đầu dãy. Vì vậy toàn bộ dãy được sắp xếp tăng dần.

Điều kiện dừng sớm cũng bảo toàn tính đúng đắn. Nếu một lượt không có đổi chỗ, mọi cặp kề nhau đều theo thứ tự không giảm. Quan hệ này kéo dài qua toàn bộ dãy, nên dãy đã được sắp xếp và có thể kết thúc.

## 7. Vì sao điều kiện dừng sớm là an toàn?

Biến **swapped** được đặt lại thành **false** ở đầu mỗi lượt. Nó chỉ được chuyển thành **true** khi thuật toán phát hiện một cặp kề nhau sai thứ tự và thực hiện đổi chỗ.

Nếu cuối lượt **swapped** vẫn là **false**, không có cặp nào thỏa:

\[
A[j]>A[j+1].
\]

Do đó với mọi \(j\) từ 0 đến \(n-2\):

\[
A[j]\le A[j+1].
\]

Đây chính là định nghĩa dãy không giảm. Mọi phần tử đã đứng đúng thứ tự tương đối, nên các lượt tiếp theo không thể tạo thêm thay đổi cần thiết.

Điều kiện dừng phải được kiểm tra sau khi hoàn thành lượt quét. Nếu dừng giữa lượt chỉ vì chưa có đổi chỗ ở một đoạn đầu, các phần tử ở đoạn còn lại vẫn có thể chưa được kiểm tra.

## 8. Phân tích số phép so sánh của phiên bản cơ bản

Với \(n\ge1\), lượt thứ nhất so sánh \(n-1\) cặp, lượt thứ hai so sánh \(n-2\) cặp, và lượt cuối so sánh một cặp. Tổng:

\[
C_{\mathrm{basic}}(n)
=(n-1)+(n-2)+\cdots+1
=\frac{n(n-1)}{2}.
\]

Khai triển:

\[
C_{\mathrm{basic}}(n)
=\frac{n^2-n}{2}.
\]

Khi \(n\) tăng, thành phần bậc hai chi phối, nên:

\[
C_{\mathrm{basic}}(n)=\Theta(n^2).
\]

Kết quả này đúng với mọi thứ tự ban đầu của các phần tử, bởi phiên bản cơ bản không kiểm tra xem dãy đã hoàn tất sớm hay chưa.

Nếu cài đặt không thu hẹp vùng bên phải và luôn so sánh toàn bộ \(n-1\) cặp trong mỗi lượt, số phép so sánh là \((n-1)^2\). Cách đó vẫn là \(\Theta(n^2)\), nhưng thực hiện nhiều phép so sánh dư thừa hơn phiên bản đã thu hẹp vùng.

## 9. Phân tích phiên bản có dừng sớm

Gọi \(p\) là số lượt quét thực sự được thực hiện. Ở mỗi lượt, số phép so sánh giảm dần. Vì vậy:

\[
C_{\mathrm{early}}(n,p)
=\sum_{i=1}^{p}(n-i).
\]

Rút gọn:

\[
C_{\mathrm{early}}(n,p)
=pn-\frac{p(p+1)}{2}.
\]

Với dãy đã tăng dần, \(p=1\), nên:

\[
C_{\mathrm{early}}(n,1)=n-1=\Theta(n).
\]

Trong trường hợp xấu nhất, \(p=n-1\), nên:

\[
C_{\mathrm{early}}(n,n-1)
=\frac{n(n-1)}{2}=\Theta(n^2).
\]

Vì vậy:

| Trường hợp | Phiên bản cơ bản | Phiên bản dừng sớm |
|---|---:|---:|
| Tốt nhất | \(\Theta(n^2)\) | \(\Theta(n)\) |
| Trung bình | \(\Theta(n^2)\) | \(\Theta(n^2)\) |
| Xấu nhất | \(\Theta(n^2)\) | \(\Theta(n^2)\) |

Phiên bản dừng sớm cải thiện trường hợp tốt nhất nhưng không thay đổi bậc tiệm cận của trường hợp trung bình và xấu nhất.

## 10. Số lần đổi chỗ và số nghịch thế

Một nghịch thế (inversion) là một cặp chỉ số \(i<j\) nhưng:

\[
A[i]>A[j].
\]

Số nghịch thế của dãy là:

\[
I(A)=|\{(i,j):i<j,\ A[i]>A[j]\}|.
\]

Bubble sort chỉ đổi chỗ hai phần tử kề nhau khi phần tử bên trái lớn hơn phần tử bên phải. Mỗi lần đổi chỗ như vậy làm giảm số nghịch thế đúng một đơn vị:

- Cặp đang đổi chỗ là một nghịch thế và bị loại bỏ.
- Quan hệ với các phần tử khác không làm thay đổi tổng số nghịch thế khi chỉ hoán đổi hai phần tử kề nhau.

Khi dãy đã được sắp xếp, số nghịch thế bằng 0. Do đó tổng số lần đổi chỗ mà bubble sort thực hiện chính xác bằng số nghịch thế ban đầu:

\[
S(A)=I(A).
\]

Số nghịch thế lớn nhất của dãy \(n\) phần tử phân biệt là:

\[
I_{\max}=\binom{n}{2}=\frac{n(n-1)}{2},
\]

đạt được khi dãy đảo ngược hoàn toàn. Vì thế số lần đổi chỗ trong trường hợp xấu nhất là \(\Theta(n^2)\).

## 11. Số lần đổi chỗ trung bình trên hoán vị ngẫu nhiên

Giả sử các phần tử phân biệt và mọi hoán vị có xác suất như nhau. Với mỗi cặp vị trí \(i<j\), xác suất phần tử ở vị trí \(i\) lớn hơn phần tử ở vị trí \(j\) là \(1/2\).

Có \(\binom{n}{2}\) cặp vị trí. Theo tính tuyến tính của kỳ vọng:

\[
\mathbb{E}[I(A)]
=\binom{n}{2}\cdot\frac12
=\frac{n(n-1)}{4}.
\]

Vì số lần đổi chỗ bằng số nghịch thế, số lần đổi chỗ kỳ vọng cũng là:

\[
\mathbb{E}[S(A)]=\frac{n(n-1)}{4}
=\Theta(n^2).
\]

Điều này giải thích vì sao bubble sort thường phải thực hiện nhiều lần đổi chỗ trên dữ liệu ngẫu nhiên. Điều kiện dừng sớm không biến thời gian trung bình thành tuyến tính: các hoán vị ngẫu nhiên thường vẫn cần số lượt và số phép so sánh có bậc hai.

## 12. Số lượt quét không đồng nhất với số nghịch thế

Số lần đổi chỗ bằng số nghịch thế, nhưng số lượt quét không bằng số nghịch thế. Một lượt có thể sửa nhiều nghịch thế; ngược lại, một phần tử nhỏ nằm xa bên phải có thể chỉ dịch chuyển về bên trái một vị trí trong mỗi lượt.

Ví dụ:

\[
[2,3,4,5,1].
\]

Phần tử 1 cần đi từ cuối lên đầu. Vì mỗi lượt quét trái sang phải chỉ cho phần tử này dịch sang trái tối đa một vị trí, thuật toán cần nhiều lượt dù số nghịch thế chỉ là 4.

Do đó, không thể suy ra thời gian của bubble sort có dừng sớm chỉ từ số nghịch thế theo công thức \(O(n+I)\). Số phép đổi chỗ có thể là \(I\), nhưng số phép so sánh còn phụ thuộc số lượt quét và độ dài vùng phải duyệt trong từng lượt.

Điều kiện dừng sớm có lợi nhất khi dãy đã tăng dần hoặc thuật toán phát hiện sớm rằng không còn cặp kề sai thứ tự. Một dãy gần có thứ tự vẫn có thể cần nhiều lượt.

## 13. Phân tích tốt nhất, trung bình và xấu nhất

### 13.1. Trường hợp tốt nhất

Với phiên bản cơ bản, dãy đã tăng dần vẫn chạy đủ \(n-1\) lượt. Vì vậy:

\[
T_{\mathrm{basic,best}}(n)=\Theta(n^2).
\]

Với phiên bản dừng sớm, dãy đã tăng dần chỉ cần một lượt gồm \(n-1\) phép so sánh:

\[
T_{\mathrm{early,best}}(n)=\Theta(n).
\]

### 13.2. Trường hợp xấu nhất

Dãy đảo ngược cần nhiều lượt và nhiều lần đổi chỗ. Cả hai phiên bản đều có:

\[
T_{\mathrm{worst}}(n)=\Theta(n^2).
\]

### 13.3. Trường hợp trung bình

Với dữ liệu có thứ tự ngẫu nhiên, số nghịch thế kỳ vọng là \(\Theta(n^2)\), do đó số lần đổi chỗ kỳ vọng là \(\Theta(n^2)\). Số phép so sánh của bubble sort cũng có bậc \(\Theta(n^2)\) trong trường hợp trung bình. Điều kiện dừng sớm không thay đổi bậc này.

## 14. Bảng tổng hợp chi phí

Giả sử thuật toán sắp xếp tăng dần, vùng chưa sắp xếp giảm một phần tử sau mỗi lượt và phép so sánh/đổi chỗ có chi phí hằng số:

| Thuộc tính | Không dừng sớm | Có dừng sớm |
|---|---:|---:|
| Số lượt tối đa | \(n-1\) | \(n-1\) |
| Số so sánh tốt nhất | \(\frac{n(n-1)}{2}\) | \(n-1\) |
| Số so sánh xấu nhất | \(\frac{n(n-1)}{2}\) | \(\frac{n(n-1)}{2}\) |
| Thời gian tốt nhất | \(\Theta(n^2)\) | \(\Theta(n)\) |
| Thời gian trung bình | \(\Theta(n^2)\) | \(\Theta(n^2)\) |
| Thời gian xấu nhất | \(\Theta(n^2)\) | \(\Theta(n^2)\) |
| Bộ nhớ phụ | \(O(1)\) | \(O(1)\) |
| Tại chỗ | Có | Có |
| Ổn định nếu chỉ đổi khi \(>\) | Có | Có |

Biến **swapped** chỉ cần một lượng bộ nhớ hằng số, nên không làm thay đổi độ phức tạp không gian.

## 15. Tính ổn định của bubble sort

Một thuật toán sắp xếp ổn định giữ nguyên thứ tự tương đối của các phần tử có khóa bằng nhau.

Giả sử hai bản ghi có cùng khóa nhưng có nhãn khác nhau:

\[
[(3,a),(2,x),(3,b)].
\]

Khi sắp xếp theo khóa tăng dần, một thuật toán ổn định phải giữ bản ghi \((3,a)\) trước \((3,b)\).

Bubble sort ổn định nếu chỉ đổi chỗ khi khóa bên trái **lớn hơn** khóa bên phải:

~~~text
if key(A[j]) > key(A[j + 1]):
    swap(A[j], A[j + 1])
~~~

Hai phần tử có khóa bằng nhau không bị đổi chỗ trực tiếp. Vì thuật toán chỉ hoán đổi các phần tử kề nhau khi chúng sai thứ tự nghiêm ngặt, thứ tự tương đối của các phần tử bằng khóa được bảo toàn.

Nếu thay điều kiện bằng lớn hơn hoặc bằng, các phần tử bằng khóa có thể bị đổi chỗ và tính ổn định không còn được bảo đảm.

## 16. Tính chất sắp xếp tại chỗ

Bubble sort sắp xếp trực tiếp trên mảng đầu vào. Khi đổi chỗ hai phần tử, thuật toán chỉ cần một biến tạm:

~~~text
temp = A[j]
A[j] = A[j + 1]
A[j + 1] = temp
~~~

Không cần tạo thêm mảng có kích thước tỷ lệ với \(n\). Vì vậy bộ nhớ phụ là:

\[
S(n)=O(1).
\]

Nếu tính cả mảng đầu vào, dữ liệu vẫn chiếm \(O(n)\) ô; thuật ngữ “tại chỗ” nói về bộ nhớ phụ ngoài dữ liệu ban đầu.

## 17. Tối ưu dừng sớm có thể tiết kiệm điều gì?

Với dãy đã có thứ tự, phiên bản dừng sớm chỉ cần xác nhận không có cặp kề sai thứ tự. Nó thực hiện \(n-1\) phép so sánh và không đổi chỗ.

Với dãy chưa sắp xếp, mỗi lượt vẫn cần quét vùng chưa cố định. Nếu phát hiện có đổi chỗ, thuật toán tiếp tục lượt kế tiếp. Vì thế tối ưu này giúp:

- Kết thúc nhanh khi dãy đã tăng dần.
- Tránh các lượt còn lại khi một lượt đầy đủ không phát hiện thay đổi.
- Giữ nguyên cách cài đặt đơn giản và chi phí bộ nhớ \(O(1)\).

Tối ưu này không loại bỏ việc quét nhiều lần trên dãy ngược hoặc dữ liệu ngẫu nhiên. Nó cũng không đảm bảo thời gian tuyến tính chỉ vì số nghịch thế nhỏ, như ví dụ phần tử nhỏ nằm ở cuối dãy.

## 18. Biến thể dừng theo vị trí đổi chỗ cuối

Một biến thể có thể ghi lại chỉ số của lần đổi chỗ cuối cùng trong lượt. Sau lượt đó, mọi phần tử bên phải chỉ số này đã nằm đúng thứ tự và không cần xét lại ở lượt sau.

~~~text
bubbleSortLastSwap(A):
    n = length(A)
    end = n - 1

    while end > 0:
        last = 0

        for j = 0 to end - 1:
            if A[j] > A[j + 1]:
                swap(A[j], A[j + 1])
                last = j

        end = last
~~~

Nếu không có lần đổi chỗ nào, **last** vẫn bằng 0 và vòng ngoài kết thúc. Nếu lần đổi chỗ cuối xảy ra sớm, vùng phải xét trong lượt sau được thu hẹp mạnh hơn so với cách chỉ giảm **end** đúng một đơn vị.

Biến thể này vẫn có trường hợp xấu nhất \(O(n^2)\), bộ nhớ phụ \(O(1)\), và tính ổn định nếu điều kiện đổi chỗ là khóa bên trái lớn hơn khóa bên phải. Nó không làm thay đổi bản chất bubble sort; chỉ giảm các phép so sánh trên phần đuôi đã ổn định.

## 19. Chi phí thực tế ngoài số phép so sánh

Mô hình cơ bản coi một phép so sánh và một phép đổi chỗ có chi phí \(O(1)\). Trong chương trình thực tế, chi phí phụ thuộc kiểu phần tử:

- So sánh số nguyên thường rẻ.
- So sánh chuỗi có thể phải đọc nhiều ký tự trước khi tìm ra vị trí khác nhau.
- Đổi chỗ một bản ghi lớn có thể phải sao chép nhiều trường.
- Nếu phần tử là đối tượng có hàm so sánh hoặc di chuyển tốn kém, chi phí cục bộ không còn là hằng số nhỏ.

Có thể mô hình hóa:

\[
T(n)=C(n)\cdot c_{\mathrm{compare}}
+S(n)\cdot c_{\mathrm{swap}},
\]

trong đó \(C(n)\) là số phép so sánh, \(S(n)\) là số lần đổi chỗ. Với phần tử kích thước cố định và thao tác hằng số, ta thu được các bậc tiệm cận đã nêu. Nếu chi phí so sánh phụ thuộc độ dài khóa \(L\), chẳng hạn so sánh chuỗi, có thể cần thêm hệ số \(L\) hoặc phân tích theo tổng số ký tự thực sự được đọc.

## 20. So sánh bubble sort với yêu cầu quy mô đầu vào

Bubble sort có thời gian xấu nhất \(\Theta(n^2)\). Khi \(n\) tăng gấp đôi, số phép so sánh bậc hai tăng xấp xỉ gấp bốn. Ví dụ về số phép so sánh của phiên bản cơ bản:

| \(n\) | \(n(n-1)/2\) |
|---:|---:|
| 10 | 45 |
| 100 | 4.950 |
| 1.000 | 499.500 |
| 10.000 | 49.995.000 |

Bảng cho thấy chi phí tăng nhanh khi kích thước đầu vào lớn. Phiên bản dừng sớm có thể xử lý nhanh dãy đã có thứ tự, nhưng không cải thiện trường hợp xấu nhất.

Trong ứng dụng thực tế:

- Với dãy rất nhỏ, bubble sort có thể hữu ích để minh họa thao tác đổi chỗ kề nhau.
- Với dãy đã sắp xếp hoặc gần có thứ tự, điều kiện dừng sớm tránh các lượt vô ích khi không còn cặp sai thứ tự.
- Với dữ liệu lớn hoặc cần bảo đảm hiệu năng ổn định, các thuật toán như merge sort, heap sort hoặc quicksort với chiến lược phù hợp thường thích hợp hơn.
- Nếu thư viện ngôn ngữ cung cấp thuật toán sắp xếp đã tối ưu và có hợp đồng rõ ràng, thường nên ưu tiên thư viện đó.

Không nên chọn thuật toán chỉ dựa trên trường hợp tốt nhất. Cần xem phân bố dữ liệu, kích thước lớn nhất, yêu cầu ổn định, bộ nhớ và giới hạn thời gian.

## 21. Đếm số phép toán bằng một ví dụ

Với \(n=5\), phiên bản cơ bản có số so sánh:

\[
4+3+2+1=10.
\]

Nếu đầu vào đã tăng dần, số lần đổi chỗ là 0 nhưng số so sánh vẫn là 10.

Với phiên bản dừng sớm trên cùng đầu vào:

- Lượt 1: 4 phép so sánh.
- Không có đổi chỗ.
- Thuật toán dừng ngay.

Tổng là 4 phép so sánh và 0 lần đổi chỗ.

Với đầu vào đảo ngược:

\[
[5,4,3,2,1],
\]

cả hai phiên bản đều cần các lượt có 4, 3, 2 và 1 phép so sánh, tổng 10. Số lần đổi chỗ cũng là 10 vì số nghịch thế ban đầu đạt cực đại.

Ví dụ nhỏ này thể hiện rõ điều kiện dừng sớm thay đổi chi phí theo dữ liệu đầu vào, nhưng không làm giảm cận xấu nhất.

## 22. Các trường hợp biên cần xử lý

- **Mảng rỗng:** không có phần tử để sắp xếp; trả về ngay.
- **Mảng một phần tử:** đã có thứ tự; không cần so sánh.
- **Mọi phần tử bằng nhau:** với điều kiện đổi chỗ nghiêm ngặt \(>\), lượt đầu không đổi chỗ và phiên bản dừng sớm kết thúc sau \(n-1\) phép so sánh.
- **Dãy tăng dần:** phiên bản dừng sớm dừng sau lượt đầu; phiên bản cơ bản vẫn chạy đủ lượt.
- **Dãy giảm dần:** thường là trường hợp xấu nhất về số nghịch thế và số lần đổi chỗ.
- **Có khóa trùng:** dùng điều kiện \(>\) để bảo toàn tính ổn định.

Trong cài đặt, vòng lặp ngoài nên tự nhiên bỏ qua trường hợp \(n<2\), hoặc xử lý rõ ràng trước khi bắt đầu. Chỉ số cuối của vùng chưa sắp xếp phải giảm đúng một đơn vị sau mỗi lượt.

## 23. Những lỗi thường gặp

- **Quên đặt lại cờ swapped ở đầu mỗi lượt.** Nếu cờ giữ giá trị true từ lượt trước, thuật toán không thể dừng sớm đúng cách.
- **Đặt cờ thành true dù không đổi chỗ.** Điều kiện dừng không còn phản ánh việc dãy có thay đổi hay không.
- **Kiểm tra dừng trước khi quét hết lượt.** Một phần của dãy có thể chưa được kiểm tra.
- **Duyệt vượt vùng chưa sắp xếp.** Các phần tử cuối đã được cố định sau mỗi lượt và không cần so sánh lại.
- **Dùng điều kiện lớn hơn hoặc bằng.** Các phần tử bằng khóa có thể đổi chỗ, làm mất tính ổn định.
- **Khẳng định phiên bản dừng sớm có worst-case \(O(n)\).** Dãy đảo ngược vẫn cần \(\Theta(n^2)\) phép so sánh và đổi chỗ.
- **Đồng nhất số lần đổi chỗ với số phép so sánh.** Hai đại lượng khác nhau; số đổi chỗ bằng số nghịch thế, còn số so sánh phụ thuộc số lượt và độ dài vùng quét.
- **Suy ra \(O(n+I)\) chỉ từ số nghịch thế.** Số lượt vẫn có thể lớn ngay cả khi số nghịch thế không quá lớn.
- **Gọi bubble sort là có bộ nhớ \(O(n)\).** Thuật toán chỉ cần một số biến phụ hằng số; mảng đầu vào không được tính là bộ nhớ phụ.
- **Đánh giá chỉ bằng dãy đã sắp xếp.** Cần xét cả trường hợp trung bình, xấu nhất và workload thực tế.

## 24. Quy trình phân tích một cài đặt bubble sort

Khi đọc hoặc viết một phiên bản bubble sort, hãy kiểm tra:

1. Xác định dãy có \(n\) phần tử và thứ tự cần sắp xếp.
2. Xác định vòng ngoài thực hiện tối đa bao nhiêu lượt.
3. Xác định vùng chỉ số được so sánh ở từng lượt.
4. Cộng số phép so sánh của các lượt để tìm cận thời gian.
5. Kiểm tra có biến ghi nhận việc đổi chỗ hay không.
6. Nếu có dừng sớm, chứng minh một lượt không đổi chỗ đồng nghĩa dãy đã có thứ tự.
7. Đếm số lần đổi chỗ qua số nghịch thế nếu cần phân tích thao tác ghi.
8. Kiểm tra điều kiện so sánh để xác định tính ổn định.
9. Đếm biến phụ và vùng nhớ cấp phát để xác định độ phức tạp không gian.
10. Phân tích riêng tốt nhất, trung bình và xấu nhất; không suy ra tất cả từ một trường hợp.

## 25. Tự kiểm tra

**Câu 1.** Sau một lượt quét bubble sort từ trái sang phải, phần tử nào được bảo đảm nằm đúng vị trí cuối vùng chưa sắp xếp?

**Đáp án:** Phần tử lớn nhất trong vùng đó. Mỗi phép so sánh kề nhau đưa phần tử lớn hơn sang phải, nên phần tử lớn nhất cuối cùng đi đến cuối vùng.

**Câu 2.** Phiên bản không dừng sớm có thời gian tốt nhất là bao nhiêu?

**Đáp án:** \(\Theta(n^2)\), vì vẫn thực hiện đủ \(n-1\) lượt và tổng số so sánh là \(n(n-1)/2\), kể cả khi đầu vào đã có thứ tự.

**Câu 3.** Vì sao phiên bản có dừng sớm chạy trong \(\Theta(n)\) trên dãy đã tăng dần?

**Đáp án:** Nó thực hiện một lượt gồm \(n-1\) phép so sánh, không đổi chỗ, rồi dừng khi cờ swapped vẫn là false.

**Câu 4.** Số lần đổi chỗ của bubble sort liên hệ thế nào với số nghịch thế?

**Đáp án:** Mỗi lần đổi chỗ hai phần tử kề nhau đang sai thứ tự làm giảm số nghịch thế đúng một. Khi dãy đã sắp xếp, số nghịch thế bằng 0, nên tổng số lần đổi chỗ bằng số nghịch thế ban đầu.

**Câu 5.** Vì sao dùng điều kiện khóa bên trái lớn hơn khóa bên phải giúp bubble sort ổn định?

**Đáp án:** Các phần tử bằng khóa không bị đổi chỗ trực tiếp. Vì chỉ đổi chỗ các cặp sai thứ tự nghiêm ngặt, thứ tự tương đối của các phần tử bằng khóa được giữ nguyên.

**Câu 6.** Điều kiện dừng sớm có làm worst-case giảm xuống tuyến tính không?

**Đáp án:** Không. Dãy đảo ngược vẫn cần \(n-1\) lượt, \(\Theta(n^2)\) phép so sánh và tối đa \(n(n-1)/2\) lần đổi chỗ.

---

Sắp xếp nổi bọt đưa phần tử lớn nhất của vùng chưa sắp xếp về cuối sau mỗi lượt quét. Phiên bản cơ bản luôn thực hiện đủ các lượt nên có thời gian \(\Theta(n^2)\) ngay cả trên dãy đã có thứ tự. Phiên bản có cờ đổi chỗ dừng sau một lượt không thay đổi dữ liệu, nhờ đó đạt \(\Theta(n)\) ở trường hợp tốt nhất nhưng vẫn có worst-case \(\Theta(n^2)\). Thuật toán dùng \(O(1)\) bộ nhớ phụ và ổn định nếu chỉ đổi chỗ khi khóa bên trái lớn hơn khóa bên phải. Khi đánh giá, hãy tách số phép so sánh khỏi số lần đổi chỗ, dùng số nghịch thế để hiểu chi phí hoán đổi và xem xét phân bố đầu vào thay vì chỉ dựa vào trường hợp tốt nhất.
