# Sắp xếp chèn và số nghịch thế của đầu vào

Sắp xếp chèn xây dựng một tiền tố đã sắp xếp bằng cách lấy từng phần tử tiếp theo, dịch các phần tử lớn hơn sang phải và chèn phần tử đó vào vị trí thích hợp. Số nghịch thế của đầu vào đo số cặp phần tử đang đứng sai thứ tự. Với phiên bản chuẩn của insertion sort, mỗi nghịch thế tạo đúng một lần dịch chuyển.

## 1. Thuật toán sắp xếp chèn

~~~text
insertionSort(A):
    for i = 1 to n - 1:
        key = A[i]
        j = i - 1
        while j >= 0 and A[j] > key:
            A[j + 1] = A[j]
            j = j - 1
        A[j + 1] = key
~~~

Trước mỗi lượt với chỉ số i, tiền tố A[0..i-1] đã được sắp xếp. Khi chèn phần tử khóa, thuật toán dịch các phần tử lớn hơn nó sang phải rồi đặt khóa vào khoảng trống. Sau lượt cuối, toàn bộ mảng được sắp xếp.

Điều kiện dịch chuyển dùng phép so sánh nghiêm ngặt. Hai phần tử bằng nhau không vượt qua nhau, vì vậy insertion sort ổn định.

## 2. Định nghĩa số nghịch thế

Với dãy A[0..n-1], cặp chỉ số (i,j) là nghịch thế nếu:

\[
i<j \quad\text{và}\quad A[i]>A[j].
\]

Số nghịch thế:

\[
I(A)=|\{(i,j):0\leq i<j<n,\ A[i]>A[j]\}|.
\]

Ví dụ A = [2,4,1,3] có ba nghịch thế: (2,1), (4,1) và (4,3). Dãy đã sắp xếp không giảm có I=0. Dãy giảm nghiêm ngặt gồm n khóa phân biệt có số nghịch thế tối đa:

\[
I_{\max}=\binom n2=\frac{n(n-1)}2.
\]

## 3. Mỗi nghịch thế tạo đúng một lần dịch

Xét lượt chèn phần tử ban đầu ở vị trí i. Mọi phần tử ban đầu A[j] với j<i và A[j]>A[i] phải được dịch sang phải để nhường chỗ. Các phần tử không lớn hơn A[i] không bị dịch qua nó.

Gọi s_i là số phần tử được dịch ở lượt i. Khi đó:

\[
s_i=|\{j:0\leq j<i,\ A[j]>A[i]\}|.
\]

Mỗi nghịch thế có duy nhất một vị trí phải i, nên được đếm đúng một lần trong s_i. Cộng qua mọi lượt chèn:

\[
\sum_{i=1}^{n-1}s_i=I.
\]

Vì vậy, tổng số lần dịch phần tử của insertion sort chuẩn chính xác bằng số nghịch thế ban đầu.

## 4. Thời gian theo n và I

Có n-1 lượt chèn, mỗi lượt có một lượng công việc cố định O(1). Ngoài ra, thân while thực hiện đúng I lần dịch, mỗi lần có chi phí O(1) trong mô hình phép toán đơn vị.

Do đó:

\[
\boxed{T(n,I)=\Theta(n+I)}.
\]

Số lần ghi do dịch chuyển là I; cộng thêm n-1 lần ghi phần tử khóa vào vị trí cuối cùng. Số phép so sánh khóa-phần tử có cận trên I+n-1 vì mỗi lần dịch cần một so sánh thành công và mỗi lượt có nhiều nhất một so sánh dừng.

## 5. Các trường hợp đầu vào

**Tốt nhất:** Dãy đã sắp xếp không giảm, I=0. Không có phần tử nào phải dịch và thời gian là Θ(n).

**Xấu nhất:** Dãy gồm các khóa phân biệt theo thứ tự giảm dần, I=n(n-1)/2. Thời gian là Θ(n²).

**Trung bình trên hoán vị đều:** Với mỗi cặp i<j, xác suất A[i]>A[j] bằng 1/2. Dùng biến chỉ báo và tính tuyến tính của kỳ vọng:

\[
\mathbb E[I]=\binom n2\frac12=\frac{n(n-1)}4.
\]

Vì vậy thời gian kỳ vọng trên phân phối hoán vị đều của n khóa phân biệt là Θ(n²). Kết luận average-case này phụ thuộc vào phân phối đầu vào đã nêu.

## 6. Ví dụ

Với A=[1,2,4,3,5], chỉ có một nghịch thế là 4 đứng trước 3. Khi chèn 3, insertion sort dịch 4 sang phải đúng một lần. Các lượt còn lại không dịch phần tử nào. Tổng số lần dịch là I=1 và thời gian là Θ(n+1).

Với A=[2,3,4,5,1], phần tử 1 ở cuối nhỏ hơn cả bốn phần tử đứng trước. Lượt chèn cuối dịch bốn phần tử, tương ứng với bốn nghịch thế. Tổng số lần dịch vẫn bằng I.

## 7. Tính thích nghi và các biến thể

Insertion sort thích nghi với đầu vào: khi I nhỏ hơn nhiều so với n², thời gian Θ(n+I) nhỏ hơn cận xấu nhất Θ(n²). Vì thế thuật toán thường phù hợp với dãy nhỏ hoặc gần như đã sắp xếp.

Binary insertion sort dùng tìm kiếm nhị phân để tìm vị trí chèn, giảm số phép so sánh tìm vị trí xuống O(n log n). Tuy nhiên, trên mảng, các phần tử lớn hơn vẫn phải dịch sang phải. Tổng số lần dịch vẫn là I, nên thời gian có cận O(n log n+I) và vẫn có thể là Θ(n²).

## 8. Đếm số nghịch thế

Có thể đếm trực tiếp bằng hai vòng lặp, xét mọi cặp i<j. Cách này tốn O(n²) thời gian và O(1) bộ nhớ phụ.

Một cách nhanh hơn dùng merge sort. Khi trộn hai nửa đã sắp xếp, nếu phần tử bên phải nhỏ hơn phần tử hiện tại bên trái, nó tạo nghịch thế với tất cả phần tử còn lại trong nửa trái chưa được lấy. Nếu con trỏ trái đang ở vị trí i trong nửa trái có m phần tử, cộng m-i vào bộ đếm. Cách này đếm tất cả nghịch thế trong O(n log n) thời gian và O(n) bộ nhớ phụ.

## 9. Bộ nhớ và đặc tính

| Đại lượng | Kết quả |
|---|---|
| Thời gian | Θ(n+I) |
| Thời gian tốt nhất | Θ(n) |
| Thời gian xấu nhất | Θ(n²) |
| Thời gian trung bình trên hoán vị đều | Θ(n²) |
| Bộ nhớ phụ | O(1) |
| Ổn định | Có, nếu chỉ dịch khi phần tử trước lớn hơn khóa |
| Tại chỗ | Có |

Các kết quả giả định phép so sánh và di chuyển một phần tử có chi phí hằng số. Nếu khóa lớn hoặc phép so sánh tốn thời gian theo độ dài khóa, cần bổ sung chi phí đó vào mô hình.

## 10. Quy trình phân tích và lỗi thường gặp

Khi phân tích, hãy định nghĩa nghịch thế bằng i<j và A[i]>A[j], đếm số nghịch thế I, chứng minh mỗi nghịch thế được xử lý đúng một lần khi chèn phần tử bên phải của cặp, rồi cộng I lần dịch với n-1 lượt chèn.

Tránh các lỗi sau:

- Tính cặp bằng nhau là nghịch thế.
- Nhầm số nghịch thế với số phép so sánh.
- Cho rằng mỗi lượt chèn chỉ dịch tối đa một phần tử.
- Kết luận mọi đầu vào đều cần Θ(n²) thời gian.
- Nêu average-case mà không xác định phân phối đầu vào.
- Cho rằng tìm vị trí bằng tìm kiếm nhị phân loại bỏ chi phí dịch chuyển.

## 11. Câu hỏi tự kiểm tra

1. Điều kiện cần và đủ để một cặp chỉ số là nghịch thế là gì?
2. Số nghịch thế tối đa của dãy n phần tử phân biệt là bao nhiêu?
3. Vì sao tổng số lần dịch trong insertion sort bằng I?
4. Từ I suy ra thời gian Θ(n+I) như thế nào?
5. Vì sao dãy đảo ngược tạo ra thời gian Θ(n²)?
6. Với hoán vị đều của n khóa phân biệt, vì sao kỳ vọng số nghịch thế là n(n-1)/4?
7. Vì sao insertion sort ổn định khi chỉ dịch phần tử lớn hơn khóa?
8. Binary insertion sort giảm số phép so sánh nhưng không loại bỏ loại chi phí nào?

Số nghịch thế liên kết cấu trúc đầu vào với lượng công việc của insertion sort. Vì mỗi nghịch thế tạo đúng một lần dịch chuyển, thời gian có thể mô tả bằng Θ(n+I), qua đó giải thích lợi thế trên dữ liệu gần sắp xếp và chi phí bậc hai trên đầu vào đảo ngược.

