# Cơ số logarit là hằng số nhưng cơ số hàm mũ có thể quyết định khác biệt lớn

*Chương: Tốc độ tăng trưởng*

Trong phân tích thuật toán, ta thường gặp hai biểu thức \(O(\log n)\) và \(O(a^n)\). Cả hai đều có một “cơ số”, nhưng vai trò của cơ số rất khác nhau. Với logarit có cơ số cố định lớn hơn 1, đổi từ cơ số 2 sang cơ số 10 chỉ làm thay đổi một hệ số nhân hằng số, nên không đổi bậc tiệm cận. Với hàm mũ \(a^n\), thay cơ số 2 bằng 3 làm tỷ số hai giá trị tăng theo \((3/2)^n\); khác biệt có thể trở nên rất lớn khi \(n\) tăng.

Phân biệt này giúp đọc đúng các kết quả như tìm kiếm nhị phân \(O(\log n)\), duyệt mọi tập con \(O(2^n)\), hoặc thử mọi cách gán ba trạng thái \(O(3^n)\). Hai thuật toán cùng thuộc một nhóm tăng trưởng rộng vẫn có thể khác nhau đáng kể về số bước thực hiện.

Bài học này thuộc module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**. Module học cách phân tích tính đúng đắn, thời gian và bộ nhớ của thuật toán bằng ký pháp tiệm cận, vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất; kết hợp cận dưới, độ khó, thuật toán song song, chi phí I/O và đo thực nghiệm để đánh giá giải pháp theo quy mô đầu vào. Bài học tập trung vào ý nghĩa của cơ số trong logarit và hàm mũ, cũng như cách so sánh các tốc độ tăng trưởng đó.

## 1. Hai loại cơ số, hai vai trò khác nhau

Logarit và hàm mũ là hai phép toán liên hệ với nhau:

\[
y=\log_b x\quad\Longleftrightarrow\quad b^y=x
\]

Trong đó \(b>0\), \(b\ne1\), và \(x>0\). Khi phân tích tốc độ tăng trưởng, ta thường xét:

- **Logarit:** \(\log_b n\), với cơ số \(b>1\) được cố định.
- **Hàm mũ:** \(a^n\), với cơ số \(a>1\) được cố định và số mũ \(n\) tăng theo kích thước đầu vào.

Trong biểu thức logarit, đổi cơ số cố định chỉ nhân toàn bộ hàm với một hằng số. Trong biểu thức hàm mũ, đổi cơ số làm thay đổi hệ số nhân của \(n\) khi viết lại dưới cùng một cơ số, tức làm thay đổi tốc độ tăng theo hàm mũ.

Điều kiện “cơ số được cố định” rất quan trọng. Nếu cơ số cũng phụ thuộc vào \(n\), ta phải phân tích biểu thức mới như \(\log_{b(n)}n\) hoặc \(a(n)^n\), không thể áp dụng máy móc các kết luận dành cho cơ số hằng.

## 2. Vì sao đổi cơ số logarit không đổi bậc tiệm cận?

Với hai cơ số cố định \(b,c>1\), công thức đổi cơ số cho biết:

\[
\log_b n=\frac{\ln n}{\ln b},\qquad
\log_c n=\frac{\ln n}{\ln c}.
\]

Suy ra:

\[
\log_b n=\frac{\ln c}{\ln b}\log_c n.
\]

Vì \(b,c\) là hằng số, tỷ số \(\frac{\ln c}{\ln b}\) cũng là hằng số dương. Do đó:

\[
\boxed{\log_b n=\Theta(\log_c n)}
\]

với mọi cơ số cố định \(b,c>1\).

Ví dụ:

\[
\log_2 n=(\log_2 10)\log_{10}n.
\]

Hệ số \(\log_2 10\) không phụ thuộc \(n\), nên:

\[
O(\log_2 n)=O(\log_{10}n)=O(\ln n).
\]

Đây là lý do sách phân tích thuật toán thường viết \(O(\log n)\) mà không ghi cơ số. Cơ số thường được hiểu là một hằng số lớn hơn 1; nếu cần số mức chính xác trong một thuật toán cụ thể, ta có thể ghi rõ \(\log_2 n\).

### 2.1. Ý nghĩa trong tìm kiếm nhị phân

Tìm kiếm nhị phân liên tục chia đôi đoạn đang xét. Sau \(t\) lần chia, kích thước còn lại không vượt quá:

\[
\frac{n}{2^t}.
\]

Để đoạn còn tối đa một phần tử, cần \(2^t\ge n\), tức:

\[
t\ge\log_2 n.
\]

Vì vậy số bước là \(O(\log_2 n)\). Nếu viết bằng logarit cơ số 10, số bước không thay đổi; chỉ biểu thức toán học được nhân với một hằng số đổi cơ số. Thuật toán vẫn có độ phức tạp \(\Theta(\log n)\).

### 2.2. Cơ số logarit phải là hằng số

Kết luận trên giả sử \(b\) và \(c\) không đổi khi \(n\) tăng. Nếu cơ số là \(b(n)\), công thức:

\[
\log_{b(n)}n=\frac{\ln n}{\ln b(n)}
\]

cho thấy mẫu số cũng thay đổi theo \(n\). Khi đó kết quả có thể khác hẳn \(\Theta(\log n)\).

Ví dụ:

- \(\log_2 n=\Theta(\log n)\).
- \(\log_n n=1\), với \(n>1\).
- \(\log_{\sqrt n}n=2\), với \(n>1\).

Vì cơ số ở hai ví dụ sau phụ thuộc vào \(n\), ta không thể xem việc đổi cơ số là nhân với một hằng số cố định.

## 3. Cơ số của hàm mũ ảnh hưởng trực tiếp đến tốc độ tăng

Xét hai hàm:

\[
f(n)=a^n,\qquad g(n)=b^n,
\]

với \(a,b>1\) là các hằng số.

Tỷ số của chúng là:

\[
\frac{f(n)}{g(n)}
=\frac{a^n}{b^n}
=\left(\frac{a}{b}\right)^n.
\]

Có ba trường hợp:

1. Nếu \(a>b\), thì \((a/b)^n\to\infty\). Vì vậy \(a^n\) tăng nhanh hơn \(b^n\), và \(b^n=o(a^n)\).
2. Nếu \(a<b\), thì \((a/b)^n\to0\). Khi đó \(a^n=o(b^n)\).
3. Nếu \(a=b\), hai hàm bằng nhau.

Do đó, với hai cơ số cố định lớn hơn 1:

\[
a>b\quad\Longrightarrow\quad b^n=o(a^n).
\]

Khác với logarit, hai hàm mũ có cơ số khác nhau thường không cùng bậc \(\Theta\). Cơ số lớn hơn tạo ra chênh lệch tăng theo hàm mũ của \(n\).

## 4. Ví dụ: 2^n và 3^n

Xét:

\[
f(n)=2^n,\qquad g(n)=3^n.
\]

Tỷ số:

\[
\frac{g(n)}{f(n)}=\left(\frac32\right)^n.
\]

Tỷ số này tăng không giới hạn khi \(n\) tăng. Vì thế \(3^n\) không chỉ lớn hơn \(2^n\) một hệ số cố định; khoảng cách giữa chúng ngày càng lớn.

| \(n\) | \(2^n\) | \(3^n\) |
|---:|---:|---:|
| 5 | 32 | 243 |
| 10 | 1.024 | 59.049 |
| 20 | 1.048.576 | 3.486.784.401 |

Các số trong bảng minh họa rằng chênh lệch đã tăng mạnh ngay ở kích thước vừa phải. Về tiệm cận:

\[
2^n=o(3^n),\qquad 2^n\notin\Theta(3^n).
\]

## 5. Cùng là hàm mũ nhưng không có nghĩa là tương đương

Trong phân tích độ phức tạp, đôi khi ta gom các thuật toán vào nhóm thời gian mũ. Ví dụ:

\[
2^n,\quad 3^n,\quad 10^n.
\]

Với mọi hằng số \(a>1\), ta có thể viết:

\[
a^n=2^{n\log_2 a}=2^{\Theta(n)}.
\]

Vì vậy, cả \(2^n\), \(3^n\) và \(10^n\) đều có dạng \(2^{\Theta(n)}\). Tuy nhiên, điều đó không có nghĩa chúng là \(\Theta\) của nhau:

\[
2^n=o(3^n),\qquad 3^n=o(10^n).
\]

Hai phát biểu trả lời hai câu hỏi khác nhau:

- \(a^n=2^{\Theta(n)}\) nói rằng hàm thuộc nhóm tăng trưởng mũ theo \(n\), với một hệ số dương trong số mũ.
- \(a^n\) và \(b^n\) có cùng bậc \(\Theta\) hay không là câu hỏi so sánh tỷ số của hai hàm. Với \(a\ne b\), tỷ số hoặc nghịch đảo của nó tăng không giới hạn, nên chúng không cùng bậc \(\Theta\).

Khi phân loại độ phức tạp ở mức rộng, ta có thể gọi cả hai là thời gian mũ. Khi chọn thuật toán thực tế hoặc tối ưu một thuật toán tổ hợp, cơ số vẫn rất quan trọng.

## 6. Hệ số nhân bên ngoài khác với cơ số trong số mũ

So sánh hai biểu thức:

\[
f(n)=100\cdot2^n,\qquad g(n)=3^n.
\]

Một biểu thức có hệ số 100, biểu thức còn lại có cơ số lớn hơn. Tỷ số:

\[
\frac{g(n)}{f(n)}
=\frac{1}{100}\left(\frac32\right)^n.
\]

Vì \((3/2)^n\) tăng không giới hạn, cuối cùng \(3^n\) sẽ lớn hơn \(100\cdot2^n\), và tỷ số tiếp tục tăng. Hệ số cố định 100 không thể bù mãi cho cơ số nhỏ hơn.

Nói chung, với \(C,D>0\) cố định và \(a>b>1\):

\[
\frac{C b^n}{D a^n}
=\frac{C}{D}\left(\frac ba\right)^n\longrightarrow0.
\]

Vì vậy:

\[
C b^n=o(D a^n).
\]

### 6.1. Nhưng hệ số vẫn có thể quan trọng với n hữu hạn

Ký pháp tiệm cận mô tả xu hướng khi \(n\) đủ lớn. Với kích thước nhỏ hoặc trung bình, hệ số và chi phí cố định có thể khiến thứ tự thời gian thực tế khác với xu hướng cuối cùng.

Ví dụ, một thuật toán có chi phí \(1000\cdot n\) có thể chậm hơn một thuật toán có chi phí \(n^2\) khi \(n\) còn nhỏ. Khi \(n\) tăng đủ lớn, \(n^2\) cuối cùng sẽ vượt \(1000n\). Tương tự, \(100\cdot2^n\) có thể lớn hơn \(3^n\) ở một số giá trị nhỏ, dù về lâu dài \(3^n\) tăng nhanh hơn.

Do đó, cần phân biệt:

- So sánh tiệm cận: hàm nào tăng nhanh hơn khi \(n\to\infty\).
- So sánh thực nghiệm: thuật toán nào chạy nhanh hơn trên kích thước và phần cứng cụ thể.

## 7. Cơ số gần 1 vẫn tạo tăng trưởng mũ

Một cơ số chỉ lớn hơn 1 một chút vẫn tạo hàm mũ:

\[
f(n)=1.01^n.
\]

Hàm này tăng chậm hơn \(2^n\), nhưng vẫn tăng nhanh hơn mọi đa thức cố định khi \(n\) đủ lớn. Tỷ số:

\[
\frac{2^n}{1.01^n}
=\left(\frac{2}{1.01}\right)^n
\]

tăng không giới hạn. Vì vậy \(1.01^n=o(2^n)\).

Điều này cũng cho thấy nhãn “thời gian mũ” khá rộng. Hai thuật toán đều có thể có thời gian mũ nhưng một thuật toán có thể thực tế hữu ích ở kích thước lớn hơn đáng kể nhờ cơ số nhỏ hơn.

### 7.1. Cơ số phải lớn hơn 1

Đối với hàm \(a^n\) khi \(n\) tăng:

- \(a>1\): hàm tăng theo hàm mũ.
- \(a=1\): hàm luôn bằng 1.
- \(0<a<1\): hàm giảm dần về 0.

Trong phân tích thời gian chạy, chi phí thường không âm và không giảm về 0 theo cách này; khi nói thuật toán có thời gian mũ, ta thường xét cơ số cố định \(a>1\).

## 8. So sánh hàm mũ bằng logarit

Khi biểu thức phức tạp, lấy logarit tự nhiên giúp chuyển phép nhân thành phép cộng và đưa số mũ xuống phía trước:

\[
\ln(a^n)=n\ln a.
\]

Để so sánh \(a^n\) và \(b^n\), ta so sánh:

\[
n\ln a\quad\text{và}\quad n\ln b.
\]

Vì \(n>0\), thứ tự được quyết định bởi \(\ln a\) và \(\ln b\), tức bởi \(a\) và \(b\).

Tổng quát hơn, để so sánh:

\[
a^{u(n)}\quad\text{và}\quad b^{v(n)},
\]

với \(a,b>1\), hãy so sánh:

\[
u(n)\ln a\quad\text{và}\quad v(n)\ln b.
\]

Ví dụ, so sánh \(2^n\) và \(4^{n/2}\):

\[
4^{n/2}=(2^2)^{n/2}=2^n.
\]

Hai hàm bằng nhau. Cơ số khác nhau chưa đủ để kết luận một hàm lớn hơn; phải tính cả số mũ.

Một ví dụ khác:

\[
2^{2n}=4^n.
\]

Ở đây hai cách viết cũng là cùng một hàm. Quy tắc so sánh phải xét toàn bộ biểu thức, không chỉ nhìn con số ở vị trí cơ số.

## 9. Hàm mũ và đa thức

Với mọi hằng số \(a>1\) và mọi số mũ cố định \(k>0\):

\[
n^k=o(a^n).
\]

Nghĩa là hàm mũ với cơ số cố định lớn hơn 1 cuối cùng tăng nhanh hơn mọi đa thức cố định.

Có thể thấy điều này bằng cách lấy logarit:

\[
\ln\left(\frac{n^k}{a^n}\right)
=k\ln n-n\ln a.
\]

Vì \(\ln a>0\) là hằng số và \(\ln n/n\to0\), thành phần \(n\ln a\) cuối cùng lớn hơn nhiều so với \(k\ln n\). Do đó:

\[
\frac{n^k}{a^n}\longrightarrow0.
\]

### 9.1. Hệ quả cho thuật toán

Một thuật toán \(O(n^5)\) cuối cùng tăng chậm hơn một thuật toán \(\Theta(1.01^n)\), dù ở kích thước nhỏ thuật toán mũ có thể có hệ số thấp. Với đầu vào đủ lớn, tăng trưởng mũ sẽ chi phối.

Điều này giải thích vì sao thuật toán vét cạn có thời gian \(2^n\) hoặc \(3^n\) thường chỉ phù hợp với kích thước nhỏ, trong khi thuật toán đa thức thường mở rộng tốt hơn về mặt tiệm cận.

### 9.2. Đa thức bậc cao và cơ số mũ nhỏ

Không nên suy ra rằng hàm mũ luôn nhanh hơn trong mọi kích thước thực tế. Ví dụ \(n^{100}\) có bậc đa thức cố định, còn \(1.001^n\) là hàm mũ. Hàm mũ cuối cùng sẽ vượt đa thức, nhưng điểm giao có thể rất lớn. Khi lựa chọn triển khai, cần xem miền đầu vào dự kiến và đo thực nghiệm, đồng thời không nhầm kết quả hữu hạn với kết luận tiệm cận.

## 10. Ví dụ trong thuật toán: duyệt mọi tập con

Một tập có \(n\) phần tử có \(2^n\) tập con, vì mỗi phần tử có hai lựa chọn độc lập: được chọn hoặc không được chọn.

Một cách liệt kê bằng mặt nạ bit:

~~~python
def duyet_tap_con(a):
    n = len(a)
    for mask in range(1 << n):
        tap_con = []
        for i in range(n):
            if mask & (1 << i):
                tap_con.append(a[i])
        xu_ly(tap_con)
~~~

Vòng ngoài chạy \(2^n\) lần. Mỗi lần có thể kiểm tra \(n\) bit, nên cách cài đặt trực tiếp này có thời gian \(O(n2^n)\), chưa kể chi phí xử lý tập con. Nếu chỉ tính số tập con được sinh, số lượng là \(2^n\).

Nếu bài toán có ba trạng thái cho mỗi phần tử, chẳng hạn gán vào nhóm A, nhóm B hoặc bỏ qua, số cấu hình là:

\[
3^n.
\]

Tỷ số số cấu hình:

\[
\frac{3^n}{2^n}=\left(\frac32\right)^n.
\]

Do đó việc tăng từ hai lựa chọn lên ba lựa chọn cho mỗi phần tử có thể làm không gian tìm kiếm lớn hơn theo hàm mũ. Đây là một khác biệt lớn dù số lựa chọn chỉ tăng thêm một ở từng phần tử.

## 11. Cơ số hàm mũ trong thuật toán vét cạn và quay lui

Một thuật toán quay lui thường xây dựng lời giải từng bước. Nếu ở mỗi bước có tối đa \(b\) lựa chọn và độ sâu là \(n\), cây tìm kiếm đầy đủ có thể có tối đa:

\[
1+b+b^2+\cdots+b^n
=\frac{b^{n+1}-1}{b-1}
\]

với \(b>1\). Tổng này là \(O(b^n)\).

Trong nhiều bài toán, nhánh bị cắt sớm nên số nút thực sự thăm có thể nhỏ hơn nhiều. Tuy nhiên, cận xấu nhất vẫn có thể phụ thuộc cơ số phân nhánh \(b\). Giảm số lựa chọn ở mỗi bước từ \(b=3\) xuống \(b=2\) có thể tạo ra tỷ lệ chênh lệch tăng theo \((3/2)^n\) trong mô hình cây đầy đủ.

### 11.1. Cắt nhánh có thể thay đổi số nút thực tế

Nếu thuật toán kiểm tra điều kiện và loại một nhánh trước khi đi sâu, cây tìm kiếm thực tế có thể nhỏ hơn cây đầy đủ. Khi phân tích:

- Cơ số phân nhánh cực đại cho một cận xấu nhất đơn giản.
- Số nhánh còn lại sau khi cắt phản ánh cấu trúc bài toán.
- Cận kỳ vọng có thể phù hợp nếu thứ tự lựa chọn hoặc dữ liệu có tính ngẫu nhiên.

Không nên lấy \(b^n\) làm số nút chính xác nếu các nhánh không đều hoặc bị cắt. Cần đếm cây thực tế hoặc thiết lập một cận thích hợp.

## 12. Hệ số trong số mũ cũng quan trọng

Hai biểu thức:

\[
2^n\quad\text{và}\quad2^{0.1n}
\]

đều là hàm mũ theo \(n\), vì:

\[
2^{0.1n}=(2^{0.1})^n.
\]

Nhưng cơ số hiệu dụng \(2^{0.1}\) nhỏ hơn 2. Tỷ số:

\[
\frac{2^n}{2^{0.1n}}=2^{0.9n}
\]

tăng theo hàm mũ. Vì vậy hệ số nhân của \(n\) trong số mũ cũng có ảnh hưởng lớn.

Trong các thuật toán giải bài toán tổ hợp, ta thường cố gắng giảm số mũ từ \(n\) xuống \(cn\) với \(0<c<1\), hoặc giảm cơ số hiệu dụng. Những cải thiện này có thể tạo khác biệt lớn hơn nhiều so với giảm một hệ số nhân bên ngoài.

### 12.1. So sánh dạng tổng quát

Với \(a,b>1\) và \(c,d>0\):

\[
a^{cn}\quad\text{và}\quad b^{dn}
\]

có thể được so sánh bằng:

\[
c\ln a\quad\text{và}\quad d\ln b.
\]

Nếu \(c\ln a<d\ln b\), thì:

\[
a^{cn}=o(b^{dn}).
\]

Đây là cách so sánh hữu ích khi hai thuật toán có cơ số và số mũ cùng khác nhau.

## 13. Khi cơ số của hàm mũ không cố định

Các kết luận về \(a^n\) ở trên giả sử \(a>1\) là hằng số. Nếu cơ số là hàm của \(n\), cần phân tích trực tiếp.

Ví dụ:

\[
\left(1+\frac1n\right)^n\longrightarrow e.
\]

Biểu thức này không tăng theo hàm mũ với một cơ số cố định lớn hơn 1; nó tiến đến một hằng số.

Trong khi đó:

\[
n^n=2^{n\log_2 n}
\]

tăng nhanh hơn \(a^n\) với mọi cơ số hằng \(a>1\), vì số mũ \(n\log_2 n\) lớn hơn một bội hằng của \(n\) khi \(n\) đủ lớn.

Một ví dụ khác là:

\[
2^{\log_2 n}=n.
\]

Ở đây số mũ tăng theo logarit của \(n\), nên kết quả chỉ là tuyến tính. Không thể nhìn thấy số 2 và kết luận đây là thời gian mũ theo \(n\); phải xét toàn bộ số mũ.

## 14. Bảng so sánh các dạng tăng trưởng

Với các hằng số \(k>0\), \(a>1\) và \(b>a\):

| Dạng hàm | Nhận xét về tốc độ tăng |
|---|---|
| \(\log_a n\) và \(\log_b n\) | Cùng bậc \(\Theta(\log n)\) |
| \(n^k\) | Đa thức bậc cố định |
| \(a^n\) | Hàm mũ với cơ số cố định |
| \(b^n\) | Tăng nhanh hơn \(a^n\), vì \(a^n=o(b^n)\) |
| \(n!\) | Tăng nhanh hơn \(a^n\) với mọi cơ số hằng \(a>1\) |
| \(n^n\) | Tăng nhanh hơn \(n!\) và \(a^n\) với mọi \(a\) cố định |

Một thứ tự tăng trưởng điển hình là:

\[
\log n\ll n^k\ll a^n\ll n!\ll n^n,
\]

với \(k>0\) cố định và \(a>1\) cố định. Ký hiệu \(\ll\) ở đây biểu thị hàm bên trái là \(o\) của hàm bên phải.

Thứ tự này không thay thế việc phân tích chi tiết nếu số mũ, cơ số hoặc các tham số khác cũng phụ thuộc vào \(n\).

## 15. Chọn thuật toán: cơ số ảnh hưởng đến tính khả thi

Khi hai thuật toán giải cùng một bài toán, ta không nên chỉ ghi cả hai là “thời gian mũ” rồi xem chúng tương đương.

Giả sử:

- Thuật toán A cần khoảng \(2^n\) bước.
- Thuật toán B cần khoảng \(3^n\) bước.

Tỷ số công việc của B so với A là \((3/2)^n\). Khi \(n\) tăng, B nhanh chóng cần nhiều bước hơn rất nhiều. Nếu có thể biến thuật toán B thành thuật toán A bằng cách giảm số lựa chọn mỗi bước, cải thiện đó có ý nghĩa lớn.

Tuy nhiên, thời gian chạy thực tế còn phụ thuộc:

- Hệ số cố định và chi phí của mỗi bước.
- Khả năng cắt nhánh.
- Bộ nhớ và chi phí truy cập dữ liệu.
- Cấu trúc đầu vào.
- Khả năng song song hóa.

Một thuật toán có cơ số nhỏ hơn nhưng mỗi bước rất đắt vẫn có thể chậm hơn trên kích thước nhỏ. Cận tiệm cận giải thích xu hướng, còn đo thực nghiệm giúp quyết định trong miền dữ liệu cụ thể.

## 16. Quy trình so sánh hai hàm tăng trưởng

Khi cần so sánh hai biểu thức có logarit hoặc hàm mũ, có thể làm theo các bước:

1. **Xác định cơ số có cố định không.** Nếu cơ số phụ thuộc \(n\), không dùng trực tiếp quy tắc đổi cơ số hằng.
2. **Viết đầy đủ số mũ.** Với \(a^{u(n)}\), cả \(a\) lẫn \(u(n)\) đều có thể ảnh hưởng đến tốc độ.
3. **Dùng công thức đổi cơ số cho logarit.** \(\log_b n=\ln n/\ln b\); nếu \(b\) cố định, hệ số đổi cơ số là hằng số.
4. **Lập tỷ số khi so sánh hai hàm.** Với \(a^n,b^n\), xét \((a/b)^n\).
5. **Lấy logarit khi biểu thức phức tạp.** So sánh \(u(n)\ln a\) với \(v(n)\ln b\) thay vì thao tác trực tiếp trên số rất lớn.
6. **Phân biệt cùng nhóm với cùng bậc.** \(2^n\) và \(3^n\) đều là hàm mũ, nhưng không phải \(\Theta\) của nhau.
7. **Tách tiệm cận khỏi kích thước thực tế.** Hệ số và ngưỡng giao nhau có thể quan trọng ở dữ liệu nhỏ.
8. **Nêu giả thiết của mô hình.** Nếu mỗi bước có chi phí không hằng số, cần nhân thêm chi phí đó vào biểu thức.

## 17. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| \(\log_2 n\) lớn hơn \(\log_{10}n\) nên có bậc tiệm cận khác | Hai hàm chỉ khác hệ số cố định, nên cùng \(\Theta(\log n)\) |
| \(2^n\) và \(3^n\) đều là hàm mũ nên cùng \(\Theta\) | Tỷ số \((3/2)^n\) tăng không giới hạn; chúng không cùng bậc \(\Theta\) |
| Hệ số 100 trước \(2^n\) luôn làm nó lớn hơn \(3^n\) | Hệ số cố định không thắng được cơ số mũ lớn hơn khi \(n\) đủ lớn |
| Cơ số càng gần 1 thì hàm không còn là hàm mũ | Mọi cơ số cố định lớn hơn 1 đều tạo tăng trưởng mũ |
| Thấy \(2^n\) ở một phần biểu thức là kết luận thời gian mũ theo \(n\) | Phải xét số mũ; \(2^{\log_2 n}=n\) |
| Cơ số của logarit luôn có thể bỏ qua | Chỉ bỏ qua khi cơ số là hằng số dương khác 1; trong phân tích tăng trưởng thường chọn cơ số lớn hơn 1 |
| \(a^n\) và \(a^{2n}\) chỉ khác hệ số | \(a^{2n}=(a^2)^n\), khác biệt cũng tăng theo hàm mũ |
| Cận tiệm cận quyết định thời gian thực tế ở mọi n | Hệ số, chi phí mỗi bước và ngưỡng giao nhau có thể chi phối kích thước hữu hạn |

## 18. Bài tập tự kiểm tra

### Bài 1

Giải thích vì sao \(\log_2 n\) và \(\log_{10}n\) có cùng bậc tiệm cận.

**Đáp án:** Theo công thức đổi cơ số, \(\log_2 n=(\ln 10/\ln 2)\log_{10}n\). Hệ số này là hằng số dương, nên hai hàm cùng \(\Theta(\log n)\).

### Bài 2

So sánh \(2^n\) và \(4^n\) bằng tỷ số.

**Đáp án:** \(4^n/2^n=2^n\to\infty\), nên \(2^n=o(4^n)\).

### Bài 3

Hai thuật toán có thời gian \(50\cdot2^n\) và \(3^n\). Thuật toán nào tăng nhanh hơn về tiệm cận?

**Đáp án:** \(3^n\), vì \(3^n/(50\cdot2^n)=(1/50)(3/2)^n\to\infty\). Hệ số 50 chỉ ảnh hưởng giai đoạn đầu.

### Bài 4

Vì sao \(2^n\) và \(3^n\) đều có thể viết dưới dạng \(2^{\Theta(n)}\), nhưng không phải \(\Theta\) của nhau?

**Đáp án:** \(a^n=2^{n\log_2 a}\), nên với \(a>1\) cố định, số mũ là một bội dương của \(n\). Tuy nhiên, tỷ số \(3^n/2^n=(3/2)^n\) không bị chặn, nên hai hàm không cùng bậc \(\Theta\).

### Bài 5

Biểu thức \(2^{\log_2 n}\) có tốc độ tăng trưởng nào?

**Đáp án:** Bằng \(n\), nên là \(\Theta(n)\), không phải hàm mũ theo \(n\).

### Bài 6

Với \(a>1\) cố định và \(k>0\) cố định, hàm nào tăng nhanh hơn: \(n^k\) hay \(a^n\)?

**Đáp án:** \(a^n\) tăng nhanh hơn; \(n^k=o(a^n)\).

## 19. Kết luận

Đối với logarit, đổi giữa các cơ số cố định lớn hơn 1 chỉ tạo ra một hệ số nhân hằng số, vì vậy các hàm \(\log_2 n\), \(\log_{10}n\) và \(\ln n\) cùng bậc \(\Theta(\log n)\). Đối với hàm mũ, cơ số là một phần quyết định tốc độ tăng: nếu \(a>b>1\), thì \(b^n=o(a^n)\), và tỷ số giữa chúng tăng theo \((a/b)^n\).

Khi so sánh thuật toán, hãy xét cả cơ số lẫn số mũ, phân biệt hệ số bên ngoài với hệ số trong số mũ, và không nhầm việc cùng thuộc nhóm hàm mũ với việc có cùng bậc \(\Theta\). Cuối cùng, dùng phân tích tiệm cận để hiểu xu hướng khi kích thước tăng, rồi kết hợp hệ số, cấu trúc dữ liệu và đo thực nghiệm để đánh giá khả năng chạy trong miền đầu vào thực tế.
