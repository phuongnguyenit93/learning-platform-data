# Bài tập tổng hợp từ đặc tả bài toán đến lập luận hiệu năng hoàn chỉnh

*Chương: Thực hành tổng hợp*

Một phân tích thuật toán hoàn chỉnh bắt đầu trước dòng mã đầu tiên và kết thúc sau khi ta đã giải thích được vì sao thuật toán đúng, cần bao nhiêu thời gian và bộ nhớ, các kết luận dựa trên mô hình nào, và thực nghiệm có xác nhận hành vi dự kiến hay không. Chỉ ghi \(O(n)\) hoặc \(O(n^2)\) mà không nêu đặc tả, giả định và cách đếm thì chưa phải một lập luận hiệu năng đầy đủ.

Bài học này dùng một bài toán nhỏ làm tình huống xuyên suốt: cho một mảng số nguyên và một giá trị mục tiêu \(K\), hãy tìm hai vị trí khác nhau có tổng bằng \(K\). Từ yêu cầu tự nhiên, ta xây dựng hợp đồng đầu vào/đầu ra, xử lý trường hợp biên, thiết kế thuật toán vét cạn và thuật toán dùng bảng băm, chứng minh tính đúng đắn bằng bất biến vòng lặp, lập hàm chi phí, phân tích thời gian và bộ nhớ, rồi đối chiếu với phương án sắp xếp và thực nghiệm.

Quy trình này có thể áp dụng cho nhiều bài toán khác:

1. Viết đặc tả chính xác và xác định điều gì được xem là lời giải hợp lệ.
2. Chọn mô hình đầu vào và mô hình chi phí.
3. Đề xuất thuật toán, giải thích cấu trúc dữ liệu và các giả định.
4. Chứng minh tính đúng đắn và điều kiện dừng.
5. Lập hàm chi phí từ số thao tác trước khi rút gọn tiệm cận.
6. Phân tích thời gian, bộ nhớ, trường hợp tốt/xấu/trung bình và các giới hạn mô hình.
7. Đo thực nghiệm theo một quy trình có thể lặp lại.

Bài học thuộc module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**. Module nghiên cứu tính đúng đắn, thời gian và bộ nhớ của thuật toán bằng ký pháp tiệm cận, phân tích vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất; đồng thời kết hợp cận dưới, độ khó, thuật toán song song, chi phí I/O và đo thực nghiệm để đánh giá giải pháp theo quy mô đầu vào. Tình huống xuyên suốt giúp kết nối các công cụ đó thành một lập luận có thể kiểm tra.

## 1. Bài toán và yêu cầu tự nhiên

Cho một mảng số nguyên:

\[
A=[a_0,a_1,\ldots,a_{n-1}]
\]

và một số nguyên \(K\). Cần tìm hai phần tử ở hai vị trí khác nhau sao cho tổng của chúng bằng \(K\).

Ví dụ:

\[
A=[8,3,5,1,7],\qquad K=15.
\]

Một đáp án hợp lệ là hai chỉ số \(i=0,j=4\), vì:

\[
A[0]+A[4]=8+7=15.
\]

Việc thử ví dụ giúp phát hiện nhầm lẫn giữa giá trị phần tử và chỉ số, cũng như kiểm tra cách diễn đạt yêu cầu trước khi viết thuật toán.

## 2. Viết đặc tả đầu vào và đầu ra

**Đầu vào**

- Một mảng hữu hạn \(A\) gồm \(n\ge0\) số nguyên.
- Một số nguyên mục tiêu \(K\).
- Các phần tử có thể âm, bằng 0 hoặc dương.
- Mảng có thể chứa phần tử trùng lặp.

**Đầu ra**

- Trả về một cặp chỉ số \((i,j)\) nếu tồn tại \(0\le i<j<n\) sao cho \(A[i]+A[j]=K\).
- Trả về **NONE** nếu không tồn tại cặp như vậy.

**Ràng buộc ngữ nghĩa**

- Hai chỉ số phải khác nhau.
- Mỗi phần tử chỉ được dùng một lần trong cặp.
- Chỉ số đầu ra là chỉ số của mảng ban đầu.
- Không yêu cầu liệt kê tất cả cặp; chỉ cần một cặp bất kỳ.

Điểm cuối cùng rất quan trọng. Nếu đề bài yêu cầu liệt kê tất cả cặp, độ phức tạp phải tính cả số lượng đầu ra \(P\), có thể lên đến \(\Theta(n^2)\). Một thuật toán chỉ tìm một cặp không đáp ứng yêu cầu liệt kê tất cả.

## 3. Tiền điều kiện, hậu điều kiện và tính khả thi

Ta có thể phát biểu hợp đồng:

**Tiền điều kiện**

- \(A\) là một dãy số nguyên hữu hạn.
- \(K\) là số nguyên trong miền biểu diễn đã chọn.
- Thuật toán được phép đọc các phần tử của \(A\).

**Hậu điều kiện**

- Nếu kết quả là \((i,j)\), thì \(0\le i<j<n\) và \(A[i]+A[j]=K\).
- Nếu kết quả là **NONE**, thì với mọi \(0\le i<j<n\), \(A[i]+A[j]\ne K\).

Hậu điều kiện thứ hai mạnh hơn việc “không tìm thấy trong quá trình quét”. Nó yêu cầu chứng minh rằng không có cặp hợp lệ bị bỏ sót.

Nếu dùng số nguyên độ rộng cố định, cần bổ sung giả định rằng phép tính \(K-A[j]\) và phép cộng kiểm tra không tràn. Nếu không thể bảo đảm, phải dùng kiểu rộng hơn, số nguyên độ chính xác tùy ý hoặc phép toán có kiểm tra tràn.

## 4. Trường hợp biên cần xác định trước

| Đầu vào | Kết quả hoặc điều cần bảo đảm |
|---|---|
| \(n=0\) | NONE |
| \(n=1\) | NONE, vì không có hai chỉ số khác nhau |
| Hai phần tử bằng nhau và \(K=2x\) | Có thể dùng hai lần xuất hiện của giá trị \(x\) ở hai chỉ số khác nhau |
| Chỉ có một phần tử \(x\), \(K=2x\) | Không được dùng cùng một vị trí hai lần |
| Có số âm | Phép tìm phần bù vẫn phải hoạt động |
| Có nhiều giá trị trùng | Cần giữ đủ thông tin để biết một giá trị đã xuất hiện trước |
| Không có cặp | Phải trả NONE sau khi đã xét hết khả năng |
| Số gần giới hạn kiểu dữ liệu | Phải kiểm soát tràn khi tính phần bù hoặc tổng |

Đặc tả trường hợp biên giúp tránh việc thuật toán đúng với dữ liệu thông thường nhưng sai với dữ liệu trùng hoặc mảng quá ngắn.

## 5. Thuật toán vét cạn làm mốc

Cách trực tiếp nhất là xét mọi cặp chỉ số \(i<j\):

~~~text
find_pair_bruteforce(A, K):
    n = length(A)
    for i = 0 to n - 1:
        for j = i + 1 to n - 1:
            if A[i] + A[j] == K:
                return (i, j)
    return NONE
~~~

Thuật toán này hữu ích làm baseline vì đơn giản, dễ chứng minh và không cần cấu trúc dữ liệu phụ. Nó cũng là bộ kiểm tra tham chiếu cho các mảng nhỏ khi phát triển thuật toán nhanh hơn.

## 6. Chứng minh tính đúng đắn của vét cạn

Nếu thuật toán trả \((i,j)\), điều kiện trong câu lệnh if đã được kiểm tra đúng, và vòng lặp chỉ xét \(j>i\). Do đó:

\[
0\le i<j<n,\qquad A[i]+A[j]=K.
\]

Kết quả trả về là hợp lệ.

Nếu thuật toán trả NONE, hai vòng lặp đã xét mọi cặp \(i<j\). Không cặp nào thỏa tổng bằng \(K\), nên không tồn tại nghiệm. Vì vậy thuật toán vét cạn đúng theo cả hai nhánh đầu ra.

Vòng lặp ngoài tăng \(i\) từ 0 đến \(n-1\); vòng trong xét \(j=i+1,\ldots,n-1\). Mỗi vòng có giới hạn hữu hạn và biến điều khiển tăng đơn điệu, nên thuật toán kết thúc.

## 7. Lập hàm chi phí cho vét cạn

Số cặp được kiểm tra trong trường hợp xấu nhất:

\[
N_{\mathrm{pairs}}(n)
=\sum_{i=0}^{n-1}(n-i-1)
=\sum_{r=0}^{n-1}r
=\frac{n(n-1)}2.
\]

Giả sử:

- Khởi tạo và trả về có tổng chi phí \(c_0+c_1\).
- Mỗi lần kiểm tra cặp có chi phí \(c_2\).
- Chi phí điều khiển vòng lặp được gom vào các số hạng cùng bậc không vượt quá \(n^2\).

Ta có thể viết:

\[
T_{\mathrm{brute}}(n)
=c_0+c_1+c_2\frac{n(n-1)}2+c_3n+c_4n^2.
\]

Trong đó các hằng số biểu diễn chi phí khởi tạo, kiểm tra, cập nhật và kết thúc theo mô hình đã chọn. Vì số cặp kiểm tra chi phối:

\[
\boxed{T_{\mathrm{brute}}(n)=\Theta(n^2)}
\]

trong worst-case. Nếu cặp đầu tiên đã thỏa, thuật toán có thể trả sau \(O(1)\) phép kiểm tra; đó là best-case của phiên bản có dừng sớm.

## 8. Thiết kế thuật toán dùng bảng băm

Ta quét mảng từ trái sang phải. Khi đang ở vị trí \(j\), nếu giá trị \(A[j]\) cần một phần bù:

\[
need=K-A[j],
\]

thì một cặp tồn tại nếu phần bù đã xuất hiện ở một chỉ số nhỏ hơn \(j\).

Dùng bảng băm **seen** ánh xạ mỗi giá trị đã gặp đến một chỉ số xuất hiện trước đó. Ta chỉ cần lưu một chỉ số cho mỗi giá trị vì bài toán yêu cầu một cặp bất kỳ.

~~~text
find_pair_hash(A, K):
    seen = empty hash map

    for j = 0 to length(A) - 1:
        need = K - A[j]

        if seen contains need:
            return (seen[need], j)

        if seen does not contain A[j]:
            seen[A[j]] = j

    return NONE
~~~

Ta kiểm tra phần bù trước khi thêm phần tử hiện tại. Nhờ đó, thuật toán không dùng cùng một chỉ số hai lần. Nếu \(A[j]=K-A[j]\), chỉ một lần xuất hiện chưa đủ; lần xuất hiện thứ hai mới tìm thấy lần thứ nhất trong **seen**.

## 9. Ví dụ chạy từng bước

Xét:

\[
A=[4,6,2,9],\qquad K=10.
\]

Ban đầu **seen** rỗng.

| \(j\) | \(A[j]\) | \(need=K-A[j]\) | Nội dung seen trước khi kiểm tra | Hành động |
|---:|---:|---:|---|---|
| 0 | 4 | 6 | \(\{\}\) | Chưa có 6; lưu \(4\mapsto0\) |
| 1 | 6 | 4 | \(\{4\mapsto0\}\) | Có 4; trả \((0,1)\) |

Ta có:

\[
A[0]+A[1]=4+6=10.
\]

Thuật toán dừng sau hai phần tử, không cần đọc phần còn lại.

## 10. Bất biến vòng lặp

Để chứng minh thuật toán dùng bảng băm đúng, xét bất biến sau ở đầu mỗi lượt xử lý chỉ số \(j\):

> **seen** chứa, với mỗi giá trị đã xuất hiện trong đoạn \(A[0\ldots j-1]\), một chỉ số nhỏ hơn \(j\) tại đó giá trị ấy xuất hiện.

Ta chứng minh ba phần.

**Khởi tạo:** Trước lượt \(j=0\), đoạn đã xử lý rỗng và **seen** rỗng. Bất biến đúng.

**Duy trì:** Giả sử bất biến đúng ở đầu lượt \(j\).

- Nếu **need** có trong **seen**, tồn tại \(i<j\) sao cho \(A[i]=K-A[j]\). Do đó \(A[i]+A[j]=K\), và thuật toán trả một cặp hợp lệ.
- Nếu **need** không có, chưa có phần tử nào trong đoạn trước tạo cặp với \(A[j]\).
- Sau đó, nếu \(A[j]\) chưa có trong **seen**, ta lưu \(A[j]\mapsto j\). Nếu đã có, ta giữ chỉ số cũ. Vì vậy sau khi xử lý \(j\), bảng chứa một chỉ số xuất hiện trước cho mọi giá trị trong đoạn \(A[0\ldots j]\). Bất biến đúng ở đầu lượt \(j+1\).

**Kết thúc:** Nếu vòng lặp kết thúc mà không trả cặp, mỗi vị trí \(j\) đã được kiểm tra với tất cả giá trị xuất hiện trước đó. Nếu tồn tại cặp \(i<j\) có tổng \(K\), khi xử lý \(j\), bảng phải chứa \(A[i]=K-A[j]\) và thuật toán đã trả cặp. Mâu thuẫn. Do đó NONE chỉ được trả khi không tồn tại cặp.

## 11. Vì sao chỉ lưu một chỉ số cho mỗi giá trị?

Khi xử lý \(j\), ta chỉ cần biết có ít nhất một chỉ số \(i<j\) chứa phần bù. Nếu giá trị \(x\) xuất hiện ở nhiều vị trí trước đó, giữ chỉ số đầu tiên vẫn tạo ra một cặp hợp lệ.

Ví dụ:

\[
A=[5,5,5],\qquad K=10.
\]

Ở \(j=0\), bảng lưu \(5\mapsto0\). Ở \(j=1\), phần bù là 5 đã tồn tại nên trả \((0,1)\). Không cần lưu cả ba vị trí.

Nếu yêu cầu thay đổi thành “liệt kê tất cả cặp”, ta phải lưu danh sách chỉ số hoặc số lần xuất hiện và phân tích thêm chi phí xuất kết quả. Cấu trúc dữ liệu phải theo đúng đặc tả, không theo thói quen.

## 12. Chứng minh tính kết thúc

Vòng lặp dùng chỉ số \(j\) bắt đầu từ 0, tăng 1 sau mỗi lượt và dừng khi \(j=n\). Có đúng \(n\) lượt tối đa.

Mỗi thao tác tra cứu, chèn hoặc trả về được giả định kết thúc theo mô hình bảng băm đang dùng. Vì vòng lặp hữu hạn và không có lời gọi đệ quy vô hạn, thuật toán kết thúc.

## 13. Hàm chi phí tường minh cho thuật toán bảng băm

Gọi:

- \(c_0\): chi phí tạo bảng.
- \(c_1\): chi phí tính phần bù.
- \(c_2\): chi phí tra cứu phần bù.
- \(c_3\): chi phí kiểm tra khóa hiện tại.
- \(c_4\): chi phí chèn khi giá trị chưa xuất hiện.
- \(c_5\): chi phí kết thúc/trả kết quả.

Trong trường hợp vòng lặp chạy đủ \(n\) lượt, mỗi lượt thực hiện một phép tính phần bù, một tra cứu phần bù, và tối đa một tra cứu/chèn khóa hiện tại. Hàm chi phí theo số thao tác từ điển có dạng:

\[
T_{\mathrm{hash}}(n)
=c_0+
\sum_{j=0}^{n-1}
\left(c_1+c_2+c_3I_j+c_4J_j\right)
+c_5,
\]

trong đó \(I_j,J_j\in\{0,1\}\) biểu diễn việc kiểm tra khóa hiện tại và chèn khóa ở lượt \(j\). Ta có:

\[
 \sum_j I_j=n,\qquad
0\le\sum_j J_j\le n.
\]

Nếu mỗi thao tác bảng băm có chi phí kỳ vọng \(O(1)\) theo giả định băm, thì:

\[
\mathbb E[T_{\mathrm{hash}}(n)]=O(n).
\]

Trong trường hợp không tìm thấy cặp, thuật toán thực hiện đủ \(n\) lượt và chèn không quá \(n\) khóa. Với mô hình expected \(O(1)\) cho mỗi thao tác, thời gian kỳ vọng là \(\Theta(n)\).

## 14. Expected time không phải worst-case time

Tra cứu bảng băm thường được mô tả \(O(1)\) kỳ vọng khi:

- Hàm băm phân bố khóa đủ tốt theo mô hình giả định.
- Hệ số tải \(\alpha=\text{number of keys}/\text{table capacity}\) được giữ trong giới hạn.
- Cơ chế xử lý va chạm và mở rộng bảng hoạt động đúng.

Nếu nhiều khóa va chạm vào cùng một vị trí, một thao tác có thể tốn \(O(n)\). Khi mỗi phần tử thực hiện một số thao tác bảng băm, worst-case có thể đạt:

\[
T_{\mathrm{hash,worst}}(n)=O(n^2).
\]

Vì vậy, phát biểu chính xác là “\(O(n)\) kỳ vọng dưới giả định về hàm băm và hệ số tải”, không phải “luôn chạy \(O(n)\)”.

Nếu cần worst-case xác định, có thể dùng cây tìm kiếm cân bằng để đạt \(O(\log n)\) cho mỗi thao tác, dẫn đến \(O(n\log n)\), hoặc sắp xếp rồi dùng hai con trỏ.

## 15. Chi phí khấu hao khi bảng băm mở rộng

Một bảng băm động có thể tăng dung lượng khi số khóa vượt ngưỡng tải. Việc mở rộng thường tạo bảng lớn hơn và chuyển các khóa cũ sang vị trí mới. Một lần mở rộng riêng lẻ có thể tốn \(O(n)\).

Nhưng nếu dung lượng tăng theo cấp số nhân, chẳng hạn nhân đôi, chi phí chuyển dữ liệu qua \(n\) lần chèn được phân tích bằng tổng hình học:

\[
1+2+4+\cdots+2^k=O(n).
\]

Tổng chi phí mở rộng qua \(n\) lần chèn là \(O(n)\), nên chi phí khấu hao cho mỗi lần chèn là \(O(1)\).

Đây là phân tích khấu hao (amortized analysis): nó bảo đảm tổng chi phí của một chuỗi thao tác, không nói rằng mọi lần chèn riêng lẻ đều tốn hằng số. Một lần chèn gây resize vẫn có thể đắt.

Phân tích khấu hao của resize cũng không tự động loại bỏ worst-case do va chạm. Hai nguồn chi phí cần được xét riêng:

- Chi phí mở rộng và chuyển bảng.
- Chi phí tra cứu/chèn do phân bố khóa và va chạm.

## 16. Phân tích bộ nhớ

Bảng **seen** lưu tối đa một mục cho mỗi giá trị phân biệt đã gặp. Nếu có \(d\) giá trị phân biệt:

\[
0\le d\le n.
\]

Số mục lưu là \(O(d)\), nên bộ nhớ phụ:

\[
S_{\mathrm{aux}}(n)=O(n).
\]

Kết quả là một cặp chỉ số, cần \(O(1)\) bộ nhớ đầu ra. Nếu không tính mảng đầu vào, tổng bộ nhớ phụ vẫn \(O(n)\).

Nếu tính cả đầu vào, cần nói rõ dữ liệu có được cấp sẵn hay phải đọc/lưu lại. Với mảng đã nằm trong bộ nhớ, kích thước đầu vào là \(O(n)\); bảng băm là phần bộ nhớ bổ sung.

## 17. Mô hình word-RAM và độ phức tạp bit

Phân tích \(O(n)\) ở trên thường dùng mô hình word-RAM: số nguyên và chỉ số vừa trong một từ máy, phép trừ, so sánh và thao tác bảng băm trên từ có chi phí hằng số kỳ vọng.

Nếu số nguyên có \(b\) bit và \(b\) tăng theo đầu vào:

- Tính \(K-A[j]\) có thể cần \(O(b)\) bit operations.
- So sánh hai khóa có thể cần \(O(b)\).
- Tính hàm băm có thể cần đọc \(O(b)\) bit.
- Lưu \(n\) khóa cần \(O(nb)\) bit, chưa tính overhead của bảng.

Trong một mô hình đơn giản, nếu mỗi lượt đọc và băm khóa \(b\) bit tốn \(O(b)\), thuật toán có expected bit complexity cỡ:

\[
O(nb)
\]

ngoài chi phí quản lý cấu trúc dữ liệu. Nếu số bit của khóa thay đổi theo từng phần tử, nên dùng \(b_i\) và tổng \(\sum_i b_i\).

## 18. Tràn số và tính đúng đắn của phép tính phần bù

Thuật toán tính:

\[
need=K-A[j].
\]

Với số nguyên độ rộng cố định, phép trừ có thể tràn dù \(K\) và \(A[j]\) đều là giá trị hợp lệ. Nếu tràn, khóa được tra cứu không còn bằng phần bù toán học.

Các cách xử lý:

- Dùng kiểu số rộng hơn đủ chứa hiệu.
- Dùng số nguyên độ chính xác tùy ý.
- Dùng phép trừ có kiểm tra tràn và xử lý trường hợp vượt miền.
- Chuyển sang cách so sánh an toàn theo miền giá trị của bài toán.

Tính đúng đắn của chứng minh phụ thuộc vào việc phép toán trong chương trình thực hiện đúng phép toán được đặc tả. Không thể dùng chứng minh trên số nguyên toán học để bỏ qua overflow của kiểu máy.

## 19. Phương án xác định: sắp xếp và hai con trỏ

Một phương án khác:

1. Tạo các bản ghi \((A[i],i)\) để giữ chỉ số ban đầu.
2. Sắp xếp bản ghi theo giá trị.
3. Đặt con trỏ **left** ở đầu và **right** ở cuối.
4. Nếu tổng nhỏ hơn \(K\), tăng **left**.
5. Nếu tổng lớn hơn \(K\), giảm **right**.
6. Nếu tổng bằng \(K\), trả hai chỉ số gốc.

~~~text
find_pair_sort(A, K):
    items = [(A[i], i) for i = 0 to n - 1]
    sort items by value

    left = 0
    right = n - 1

    while left < right:
        s = items[left].value + items[right].value
        if s == K:
            return (min(items[left].index, items[right].index),
                    max(items[left].index, items[right].index))
        if s < K:
            left = left + 1
        else:
            right = right - 1

    return NONE
~~~

Vì **left** và **right** luôn là hai vị trí khác nhau trong danh sách bản ghi, hai chỉ số gốc cũng khác nhau. Việc sắp xếp theo giá trị không làm mất thông tin vị trí ban đầu.

## 20. Chứng minh ý tưởng hai con trỏ

Danh sách đã được sắp xếp không giảm.

Tại một bước, xét tổng của phần tử ở **left** và **right**:

- Nếu tổng nhỏ hơn \(K\), giữ **right** cố định mà tăng **left** không thể làm tổng nhỏ hơn hiện tại. Mọi cặp dùng **left** hiện tại với một phần tử ở vị trí không lớn hơn **right** đều có tổng không lớn hơn tổng đang xét, nên không thể đạt \(K\). Ta có thể loại **left**.
- Nếu tổng lớn hơn \(K\), giữ **left** cố định mà giảm **right** không thể làm tổng lớn hơn hiện tại. Mọi cặp dùng **right** hiện tại với phần tử ở vị trí không nhỏ hơn **left** đều có tổng ít nhất bằng tổng đang xét, nên không thể đạt \(K\). Ta có thể loại **right**.
- Nếu tổng bằng \(K\), hai giá trị tạo thành cặp hợp lệ và ta trả chỉ số gốc.

Mỗi bước loại bỏ ít nhất một đầu danh sách, nên vòng lặp kết thúc sau \(O(n)\) bước. Nếu không còn cặp con trỏ mà chưa tìm được tổng \(K\), không tồn tại cặp hợp lệ.

## 21. So sánh hai phương án

| Tiêu chí | Bảng băm | Sắp xếp + hai con trỏ |
|---|---|---|
| Thời gian điển hình/kỳ vọng | \(O(n)\) theo giả định băm | \(O(n\log n)\) |
| Worst-case | Có thể \(O(n^2)\) với va chạm xấu | \(O(n\log n)\) với sort có bảo đảm tương ứng |
| Bộ nhớ phụ | \(O(n)\) cho bảng | \(O(n)\) nếu tạo bản ghi để giữ chỉ số |
| Tính xác định | Phụ thuộc cấu trúc và hàm băm | Có thể xác định |
| Giữ thứ tự đầu vào | Không cần thay đổi mảng | Cần lưu chỉ số gốc |
| Điểm cần chú ý | Giả định băm, resize, va chạm | Chi phí sort, bản sao và xử lý giá trị trùng |

Không có một lựa chọn tốt nhất cho mọi hoàn cảnh. Nếu cần thời gian kỳ vọng tuyến tính và có thể chấp nhận giả định băm, bảng băm phù hợp. Nếu cần cận worst-case rõ ràng và muốn tránh phụ thuộc hash, sắp xếp rồi quét hai con trỏ là lựa chọn đáng cân nhắc.

## 22. Trường hợp yêu cầu liệt kê tất cả cặp

Nếu đặc tả đổi thành trả về mọi cặp \(i<j\) có tổng bằng \(K\), số lượng kết quả \(P\) có thể là:

\[
P=\Theta(n^2).
\]

Ví dụ, nếu mọi phần tử bằng \(x\) và \(K=2x\), mọi cặp chỉ số đều hợp lệ:

\[
P=\binom n2=\Theta(n^2).
\]

Không thuật toán nào có thể xuất tường minh \(P\) cặp trong thời gian nhỏ hơn \(\Omega(P)\). Vì vậy, một cận \(O(n)\) cho bài toán tìm một cặp không thể chuyển nguyên vẹn sang bài toán liệt kê tất cả cặp.

Đây là lý do phải cố định hợp đồng đầu ra trước khi phân tích.

## 23. Phân tích I/O khi dữ liệu quá lớn

Nếu mảng không nằm vừa trong RAM, chi phí đọc dữ liệu có thể chi phối.

Trong mô hình external-memory, gọi:

- \(N\): số phần tử.
- \(B\): số phần tử trong một block I/O.
- \(M\): dung lượng bộ nhớ chính tính theo số phần tử.

Đọc toàn bộ mảng tuần tự cần ít nhất \(\Omega(N/B)\) lần đọc block. Bảng băm lớn hơn RAM có thể tạo truy cập ngẫu nhiên và nhiều I/O; sắp xếp ngoài (external sorting) có thể có hành vi I/O tốt hơn nhờ truy cập theo block.

Do đó, kết luận \(O(n)\) trong mô hình RAM không đủ để dự đoán thời gian khi dữ liệu nằm trên đĩa. Cần nêu mô hình lưu trữ và đo số block transfer hoặc thời gian I/O.

## 24. Khả năng song song hóa

Thuật toán bảng băm một lượt có phụ thuộc thứ tự: trước khi xử lý \(A[j]\), ta cần biết những giá trị nào đã xuất hiện ở các vị trí nhỏ hơn. Có thể thiết kế phiên bản song song bằng cách chia dữ liệu, tạo bảng cục bộ rồi hợp nhất, nhưng phải xử lý các cặp có hai phần tử nằm ở hai phân vùng khác nhau.

Phương án sắp xếp có thể dùng thuật toán sort song song. Sau khi sắp xếp, bước hai con trỏ cơ bản vẫn tuần tự, nhưng có thể dùng kỹ thuật song song khác để tìm ngưỡng hoặc kiểm tra cặp. Cần phân tích riêng:

- Work: tổng công việc của tất cả bộ xử lý.
- Depth: đường đi phụ thuộc dài nhất.
- Communication: dữ liệu trao đổi giữa worker.
- Synchronization: chi phí đồng bộ.

Không thể chia số vòng lặp cho số lõi rồi gọi đó là thời gian song song; overhead, mất cân bằng và phụ thuộc dữ liệu đều ảnh hưởng kết quả.

## 25. Benchmark để kiểm tra mô hình

Thực nghiệm không thay thế chứng minh, nhưng giúp kiểm tra giả định và hằng số thực tế.

Một benchmark hữu ích nên có nhiều loại dữ liệu:

- Mảng ngẫu nhiên với nhiều phân phối giá trị.
- Mảng tăng dần, giảm dần và gần như đã sắp xếp.
- Mảng nhiều giá trị trùng.
- Mảng chỉ có một giá trị.
- Trường hợp chắc chắn có cặp ở đầu, ở cuối hoặc không có cặp.
- Giá trị âm, dương, 0 và gần giới hạn kiểu số.
- Kích thước \(n\) tăng theo cấp số nhân để quan sát xu hướng.

Đối với bảng băm, cần thêm thử nghiệm với các phân bố khóa dễ va chạm theo hàm băm được dùng, nhưng phải tuân theo mô hình bảo mật và triển khai thực tế.

Đo riêng:

- Thời gian tạo cấu trúc dữ liệu.
- Thời gian xử lý chính.
- Bộ nhớ đỉnh.
- Số lần tra cứu/chèn hoặc số phép so sánh.
- Số lần resize nếu có.
- Tỷ lệ trường hợp trả NONE và trả cặp.

## 26. Quy trình đo và báo cáo

1. Cố định phiên bản mã, compiler/runtime và cấu hình.
2. Tạo trước bộ dữ liệu và lưu seed nếu dữ liệu được sinh ngẫu nhiên.
3. Kiểm tra mọi kết quả bằng hậu điều kiện.
4. Chạy warm-up nếu đo steady-state; nếu đo cold-start, ghi riêng.
5. Lặp đủ số lần theo thiết kế.
6. Ngẫu nhiên hóa thứ tự chạy các thuật toán để giảm thiên lệch cache.
7. Báo median, mean, phân vị và độ phân tán phù hợp.
8. Báo timeout, lỗi và lần chạy bất thường.
9. So sánh thời gian với dự đoán tiệm cận trên nhiều kích thước.
10. Lưu dữ liệu thô, seed, lệnh chạy và môi trường để tái hiện.

Nếu bảng băm nhanh hơn rõ rệt trên dữ liệu thử, đó là bằng chứng thực nghiệm cho môi trường và bộ dữ liệu ấy. Nó không chứng minh worst-case của bảng băm là \(O(n)\).

## 27. Từ đặc tả đến lập luận hoàn chỉnh

Một báo cáo phân tích cho bài toán này có thể được viết theo cấu trúc:

**Đặc tả:** đầu vào là mảng \(n\) số nguyên và mục tiêu \(K\); đầu ra là một cặp chỉ số \(i<j\) có tổng \(K\), hoặc NONE.

**Giả định:** dùng mô hình word-RAM; phép toán trên số nguyên vừa một từ có chi phí \(O(1)\); bảng băm có expected \(O(1)\) lookup/insert với hệ số tải được kiểm soát; không có overflow.

**Thuật toán:** quét từ trái sang phải, tìm phần bù trong bảng các giá trị đã thấy, sau đó lưu chỉ số đầu tiên của giá trị hiện tại.

**Đúng đắn:** bất biến cho biết bảng chứa một chỉ số trước đó cho mỗi giá trị đã gặp. Nếu tìm thấy phần bù thì trả cặp hợp lệ; nếu quét hết thì không cặp nào bị bỏ sót.

**Kết thúc:** chỉ số tăng từ 0 đến \(n-1\), nên có tối đa \(n\) lượt.

**Thời gian:** tối đa \(n\) lượt, mỗi lượt có số thao tác bảng băm hằng số kỳ vọng; tổng expected time \(O(n)\). Worst-case do va chạm có thể \(O(n^2)\).

**Bộ nhớ:** bảng chứa không quá \(n\) giá trị phân biệt, nên \(O(n)\) từ máy, chưa tính đầu vào.

**Giới hạn mô hình:** nếu số nguyên dài \(b\) bit, chi phí phép trừ, băm và lưu khóa phụ thuộc \(b\); cần kiểm soát overflow.

**Đối chứng:** vét cạn có worst-case \(\Theta(n^2)\), còn sort + two pointers có worst-case \(O(n\log n)\) với sort phù hợp và bộ nhớ phụ \(O(n)\) nếu lưu bản ghi.

**Thực nghiệm:** kiểm tra các phân phối dữ liệu, nhiều kích thước, correctness, thời gian và bộ nhớ; báo rõ cấu hình và không suy ra guarantee worst-case từ benchmark.

## 28. Mẫu kiểm tra cho một bài toán bất kỳ

Trước khi kết luận một thuật toán có độ phức tạp \(f(n)\), hãy trả lời:

| Nhóm | Câu hỏi cần trả lời |
|---|---|
| Đặc tả | Đầu vào, đầu ra, ràng buộc và trường hợp biên là gì? |
| Tính đúng đắn | Điều kiện nào phải luôn đúng? Có invariant hoặc lập luận quy nạp nào? |
| Kết thúc | Đại lượng nào giảm hoặc biến điều khiển nào tiến đến giới hạn? |
| Mô hình | RAM, bit, I/O hay mô hình song song? |
| Kích thước | Có một tham số hay nhiều tham số như \(n,m,V,E,b\)? |
| Hàm chi phí | Mỗi thao tác xuất hiện bao nhiêu lần? Thân vòng lặp có chi phí cố định không? |
| Trường hợp | Best, worst, average hay expected? Phân phối hoặc ngẫu nhiên nằm ở đâu? |
| Thời gian | Hàm chi phí hoặc recurrence là gì trước khi rút gọn? |
| Bộ nhớ | Đầu vào, đầu ra và bộ nhớ phụ được tính thế nào? |
| Giả định | Hashing, randomization, word size, cache hoặc phân phối đầu vào có ảnh hưởng không? |
| Thực nghiệm | Dữ liệu, seed, repetitions, baseline và thống kê là gì? |
| Kết luận | Điều gì được chứng minh và điều gì chỉ được quan sát? |

## 29. Những lỗi thường gặp trong bài phân tích tổng hợp

| Lỗi | Vì sao chưa đủ | Cách khắc phục |
|---|---|---|
| Đề bài chỉ nói “tìm hai số” | Không rõ có cần chỉ số, có được dùng một phần tử hai lần hay cần tất cả cặp | Viết hợp đồng đầu vào/đầu ra |
| Không nêu xử lý phần tử trùng | Có thể bỏ sót cặp dùng hai lần xuất hiện của cùng giá trị | Quy định rõ chỉ số khác nhau và lưu lịch sử |
| Chứng minh chỉ chiều “trả về thì đúng” | Chưa chứng minh NONE là chính xác | Chứng minh không bỏ sót nghiệm |
| Dùng bảng băm nhưng ghi worst-case \(O(n)\) | Va chạm có thể làm thao tác tuyến tính | Ghi expected bound và giả định |
| Gọi resize là worst-case \(O(1)\) | Một lần resize có thể tốn \(O(n)\) | Dùng amortized analysis cho chuỗi chèn |
| Bỏ qua độ dài bit | Số nguyên lớn không có phép toán hằng số | Phân tích theo \(b\) |
| Không kiểm tra overflow | Chương trình máy có thể khác phép toán toán học | Dùng kiểu rộng hoặc phép toán có kiểm tra |
| Tính thời gian nhưng bỏ bộ nhớ | Không đánh giá đủ tài nguyên | Lập \(S(n)\) riêng |
| So sánh thuật toán trên dữ liệu khác nhau | Khác biệt có thể do instance | Dùng cùng instance hoặc thiết kế ghép cặp |
| Xem benchmark là chứng minh | Chỉ thử một tập hữu hạn | Tách thực nghiệm khỏi guarantee |
| Không tính chi phí đầu ra | Bài toán liệt kê có thể cần \(\Omega(P)\) | Xác định output size |
| Chỉ nêu Big-O mà không có hàm chi phí | Không thể kiểm tra số lần thực hiện | Viết tổng hoặc recurrence trước |

## 30. Bài tập tự kiểm tra

### Bài 1

Trong đặc tả bài toán tìm cặp, vì sao phải yêu cầu \(i<j\)?

**Đáp án:** Để bảo đảm hai vị trí khác nhau và mỗi phần tử chỉ được dùng một lần. Quy ước này cũng tránh đếm cặp hai lần theo thứ tự đảo ngược.

### Bài 2

Với \(A=[5]\) và \(K=10\), thuật toán bảng băm có được trả cặp \((0,0)\) không?

**Đáp án:** Không. Phần bù được tra trước khi lưu phần tử hiện tại; không có chỉ số trước đó nên trả NONE.

### Bài 3

Với \(A=[5,5]\) và \(K=10\), vì sao thuật toán tìm thấy cặp?

**Đáp án:** Ở vị trí 0, lưu \(5\mapsto0\). Ở vị trí 1, phần bù 5 đã có nên trả \((0,1)\).

### Bài 4

Vì sao expected \(O(n)\) của bảng băm không đồng nghĩa worst-case \(O(n)\)?

**Đáp án:** Nếu nhiều khóa va chạm, mỗi tra cứu/chèn có thể tốn \(O(n)\); tổng có thể \(O(n^2)\). Expected bound dựa trên giả định phân bố băm và hệ số tải.

### Bài 5

Một bảng băm nhân đôi dung lượng khi đầy. Vì sao tổng chi phí resize qua \(n\) lần chèn là \(O(n)\)?

**Đáp án:** Số phần tử được chuyển qua các lần mở rộng tạo tổng hình học \(1+2+4+\cdots+2^k=O(n)\). Vì vậy chi phí resize khấu hao mỗi lần chèn là \(O(1)\).

### Bài 6

Nếu cần liệt kê tất cả cặp và có \(P\) cặp hợp lệ, cận thời gian tối thiểu để xuất kết quả là bao nhiêu?

**Đáp án:** \(\Omega(P)\), vì phải ghi ít nhất \(P\) kết quả.

### Bài 7

Nêu ba phần không thể thiếu trong một lập luận hiệu năng hoàn chỉnh.

**Đáp án:** Một câu trả lời hợp lệ cần có mô hình chi phí và hàm chi phí, chứng minh đúng đắn/điều kiện kết thúc, cùng phân tích thời gian và bộ nhớ dưới các giả định rõ ràng. Thực nghiệm bổ sung bằng chứng về hành vi thực tế.

## 31. Kết luận

Lập luận hiệu năng hoàn chỉnh bắt đầu từ một đặc tả có thể kiểm tra: đầu vào gồm gì, đầu ra phải thỏa điều kiện nào, trường hợp biên được xử lý ra sao và mô hình số học có giả định gì. Từ đó, chọn thuật toán và cấu trúc dữ liệu, chứng minh tính đúng đắn bằng invariant hoặc lập luận tương đương, chứng minh kết thúc, rồi lập hàm chi phí từ số thao tác trước khi rút gọn bằng ký hiệu tiệm cận.

Trong bài toán tìm một cặp có tổng bằng \(K\), vét cạn có worst-case \(\Theta(n^2)\); bảng băm đạt expected \(O(n)\) dưới giả định băm phù hợp và dùng \(O(n)\) bộ nhớ phụ; sắp xếp rồi dùng hai con trỏ cho cận worst-case \(O(n\log n)\) với chi phí lưu bản ghi tương ứng. Những kết luận này chỉ chính xác khi nêu mô hình word-RAM, giả định về hash, độ dài bit và xử lý overflow. Cuối cùng, benchmark giúp kiểm tra hằng số và hành vi trên dữ liệu thực, nhưng không thay thế chứng minh. Tách rõ đặc tả, tính đúng đắn, hàm chi phí, giả định và số đo là cách biến một nhận xét độ phức tạp thành một lập luận kỹ thuật hoàn chỉnh.
