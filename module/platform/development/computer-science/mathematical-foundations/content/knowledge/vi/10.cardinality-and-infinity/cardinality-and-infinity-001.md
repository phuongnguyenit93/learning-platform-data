# Lực lượng của tập hữu hạn và phép đếm phần tử

Một danh sách có năm bản ghi chưa chắc chứa năm người dùng khác nhau. Một tập gồm ba tập con cũng không có số phần tử bằng tổng số phần tử bên trong các tập con đó. Muốn đếm đúng, trước hết phải xác định đối tượng nào được xem là một phần tử và khi nào hai đối tượng được coi là bằng nhau.

Bài học thuộc chương **Lực lượng và vô hạn**, trong nền tảng toán học cho khoa học máy tính. Mục tiêu là định nghĩa lực lượng hữu hạn bằng sự tương ứng một–một, đếm không lặp và không bỏ sót, rồi áp dụng các quy tắc cộng, nhân, phần bù và hợp có giao nhau. Những kỹ năng này giúp đánh giá kích thước dữ liệu và không gian trường hợp của thuật toán.

## 1. Lực lượng hữu hạn là số phần tử

Ký hiệu \(|A|\) là lực lượng của tập \(A\). Với tập hữu hạn, đó là số phần tử phân biệt của tập.

Ví dụ:

\[
A=\{a,b,c\}
\quad\Longrightarrow\quad
|A|=3.
\]

Để định nghĩa chính xác, đặt:

\[
I_n=\{0,1,\ldots,n-1\}
\qquad(n\in\mathbb N),
\]

với quy ước \(I_0=\varnothing\).

Tập \(A\) có lực lượng \(n\) nếu tồn tại một song ánh:

\[
e:I_n\to A.
\]

Song ánh bảo đảm:

- Mỗi chỉ số gọi tên đúng một phần tử.
- Không có hai chỉ số gọi tên cùng một phần tử.
- Không phần tử nào của \(A\) bị bỏ sót.

Một kết quả cơ bản của phép đếm hữu hạn bảo đảm không thể có song ánh giữa \(I_m\) và \(I_n\) khi \(m\ne n\). Vì vậy, số \(n\) xác định lực lượng của \(A\) là duy nhất.

### 1.1. Đếm là xây một cách đánh số đầy đủ

Nếu liệt kê:

\[
A=\{a_0,a_1,\ldots,a_{n-1}\},
\]

và các phần tử liệt kê phân biệt, ánh xạ \(i\mapsto a_i\) chính là cách đánh số chứng minh \(|A|=n\).

Việc đổi thứ tự đánh số không đổi lực lượng. Cùng một tập có thể được liệt kê theo nhiều thứ tự.

## 2. Tập rỗng và tập một phần tử

Tập rỗng không có phần tử:

\[
|\varnothing|=0.
\]

Tập một phần tử có lực lượng \(1\):

\[
|\{a\}|=1.
\]

Đặc biệt:

\[
|\{\varnothing\}|=1,
\]

vì tập bên ngoài có một phần tử là tập rỗng.

Không được nhầm:

\[
\varnothing
\qquad\text{và}\qquad
\{\varnothing\}.
\]

Tương tự, tập gồm nhiều tập con được đếm theo các phần tử ở cấp ngoài. Với:

\[
B=\{\varnothing,\{1\},\{1,2\}\},
\]

ta có \(|B|=3\), không phải \(0+1+2\) vì đó là tổng kích thước các phần tử bên trong. Trong ví dụ này hai phép tính tình cờ cùng bằng \(3\), nhưng chúng đếm những đối tượng khác nhau.

Chẳng hạn, với \(C=\{\{1,2\},\{3,4\}\}\), ta có \(|C|=2\), còn tổng kích thước hai tập bên trong bằng \(4\).

## 3. Phần tử phân biệt và dữ liệu lặp

Trong tập hợp, viết lặp không tạo phần tử mới:

\[
\{1,1,2,2,3\}=\{1,2,3\}.
\]

Do đó lực lượng bằng \(3\).

Một danh sách:

```text
[1, 1, 2, 2, 3]
```

có độ dài \(5\), nhưng tập các giá trị xuất hiện trong nó có lực lượng \(3\).

| Câu hỏi | Đối tượng được đếm |
|---|---|
| Có bao nhiêu vị trí trong danh sách? | Mỗi vị trí, kể cả vị trí chứa giá trị lặp |
| Có bao nhiêu giá trị phân biệt? | Các phần tử của tập giá trị |
| Có bao nhiêu lần một giá trị xuất hiện? | Tần suất của giá trị ấy |

Trong một tập có phần tử là tập, còn phải nhận ra hai tập con bằng nhau dù viết khác thứ tự:

\[
D=\{\{1,2\},\{2,1\}\}=\{\{1,2\}\}.
\]

Vậy \(|D|=1\).

Đếm đúng phụ thuộc vào tiêu chuẩn bằng nhau của phần tử, không chỉ số lượng mục được viết trên giấy hoặc số hàng dữ liệu đang nhìn thấy.

## 4. Đếm theo điều kiện và các biên chỉ số

Cho tập chữ số:

\[
U=\{0,1,2,\ldots,9\}.
\]

Tập chữ số chẵn là:

\[
E=\{0,2,4,6,8\},
\]

nên \(|E|=5\). Số \(0\) cần được tính vì nó thuộc miền và thỏa điều kiện chẵn.

Với hai số nguyên \(p\le q\), tập:

\[
\{p,p+1,\ldots,q\}
\]

có:

\[
q-p+1
\]

phần tử. Dấu \(+1\) phản ánh việc tính cả hai đầu mút.

Ví dụ, từ \(-2\) đến \(2\) có năm số nguyên:

\[
-2,-1,0,1,2.
\]

Với \(n\ge0\):

\[
|\{i\in\mathbb Z\mid0\le i<n\}|=n,
\]

nhưng:

\[
|\{i\in\mathbb Z\mid0\le i\le n\}|=n+1.
\]

Đây là nguồn thường gặp của lỗi lệch một đơn vị trong chỉ số mảng và vòng lặp.

Nếu các đầu mút nguyên \(p,q\) không được giả sử theo thứ tự, số phần tử của đoạn nửa mở là:

\[
|\{i\in\mathbb Z\mid p\le i<q\}|=\max(0,q-p).
\]

## 5. Quy tắc cộng cho các tập rời nhau

Nếu \(A,B\) hữu hạn và:

\[
A\cap B=\varnothing,
\]

thì:

\[
\boxed{|A\cup B|=|A|+|B|.}
\]

Mỗi phần tử của hợp thuộc đúng một phía, nên không bị đếm hai lần.

Tổng quát, nếu \(A_1,\ldots,A_k\) hữu hạn và rời nhau từng đôi:

\[
\left|\bigcup_{i=1}^{k}A_i\right|
=\sum_{i=1}^{k}|A_i|.
\]

### Ví dụ phân loại trạng thái

Nếu \(S\) được phân hoạch thành các nhóm trạng thái không giao nhau và bao phủ toàn bộ dữ liệu, tổng số phần tử của các nhóm bằng \(|S|\).

Điều kiện bao phủ tránh bỏ sót, còn rời nhau từng đôi tránh đếm lặp. Không được chỉ kiểm tra một trong hai điều kiện rồi sử dụng tổng như thể đã có một phân hoạch.

### 5.1. Ghép hai danh sách khác với hợp hai tập giá trị

Ghép một danh sách dài \(m\) với một danh sách dài \(n\) tạo \(m+n\) vị trí, kể cả khi các giá trị trùng nhau. Hợp hai tập giá trị có thể ít hơn tổng vì phần tử chung chỉ được tính một lần.

Câu hỏi cần đếm vị trí hay đếm giá trị phân biệt quyết định quy tắc phù hợp.

## 6. Hợp hai tập có thể giao nhau

Với hai tập hữu hạn bất kỳ:

\[
\boxed{|A\cup B|=|A|+|B|-|A\cap B|.}
\]

Khi cộng \(|A|+|B|\), mỗi phần tử giao được tính hai lần. Trừ \(|A\cap B|\) để giữ lại đúng một lần.

Có thể phân rã hợp thành ba phần rời nhau:

\[
A\setminus B,
\qquad A\cap B,
\qquad B\setminus A.
\]

Đếm ba phần này cho cùng công thức.

### Ví dụ quyền đọc và quyền ghi

Một hệ thống có \(50\) người dùng. Gọi:

- \(A\): người có quyền đọc, \(|A|=28\).
- \(B\): người có quyền ghi, \(|B|=19\).
- Có \(7\) người có cả hai quyền.

Số người có ít nhất một quyền:

\[
|A\cup B|=28+19-7=40.
\]

Bốn vùng dữ liệu có kích thước:

| Nhóm | Số người |
|---|---|
| Chỉ có quyền đọc | \(28-7=21\) |
| Có cả đọc và ghi | \(7\) |
| Chỉ có quyền ghi | \(19-7=12\) |
| Không có quyền nào trong hai quyền | \(50-40=10\) |

Tổng \(21+7+12+10=50\) đối chiếu với toàn bộ tập người dùng.

Chỉ biết \(|A|\) và \(|B|\) thường chưa đủ biết \(|A\cup B|\). Còn cần thông tin về mức độ giao nhau.

## 7. Đếm hiệu và phần bù

Với \(A,B\) hữu hạn:

\[
\boxed{|A\setminus B|=|A|-|A\cap B|.}
\]

Chỉ những phần tử của \(B\) đồng thời nằm trong \(A\) mới bị loại khỏi \(A\).

Nếu \(B\subseteq A\), công thức rút thành:

\[
|A\setminus B|=|A|-|B|.
\]

Không được dùng dạng rút gọn khi chưa biết bao hàm.

Ví dụ:

\[
A=\{1,2,3\},\qquad B=\{3,4,5\}.
\]

Ta có \(|A\setminus B|=2\), không phải \(|A|-|B|=0\).

Với tập vũ trụ hữu hạn \(U\) và \(A\subseteq U\):

\[
\boxed{|U\setminus A|=|U|-|A|.}
\]

Tập \(A\) và phần bù rời nhau, có hợp bằng \(U\), nên có thể đếm bằng cách trừ khỏi tổng.

## 8. Quy tắc nhân cho tích Descartes

Nếu \(A,B\) hữu hạn:

\[
\boxed{|A\times B|=|A||B|.}
\]

Với mỗi lựa chọn thứ nhất từ \(A\), có \(|B|\) lựa chọn thứ hai. Hai cặp bằng nhau khi và chỉ khi cả hai tọa độ tương ứng bằng nhau, nên không có sự trùng cặp ngoài những lựa chọn giống hệt nhau.

Ví dụ, nếu có \(3\) vai trò và \(4\) trạng thái, không gian đầy đủ của các cặp vai trò–trạng thái có \(12\) phần tử.

Với nhiều tập hữu hạn:

\[
|A_1\times\cdots\times A_k|
=|A_1|\cdots|A_k|.
\]

### 8.1. Kiểm tra các ràng buộc trước khi nhân

Tích Descartes chứa mọi cách ghép độc lập. Nếu một số kết hợp bị cấm, tập cấu hình hợp lệ là một tập con của tích. Muốn đếm nó, cần xử lý điều kiện bổ sung; không thể dùng ngay toàn bộ tích số lượng.

### 8.2. Trường hợp rỗng

Nếu một trong hai tập rỗng, tích rỗng và công thức cho kết quả \(0\). Không có bộ hoàn chỉnh khi một vị trí không có lựa chọn nào.

## 9. Chuỗi độ dài cố định và các lựa chọn theo vị trí

Cho bảng chữ cái hữu hạn \(\Sigma\) có \(k\ge1\) ký tự. Một chuỗi độ dài \(n\) là một bộ gồm \(n\) vị trí, mỗi vị trí có \(k\) lựa chọn.

Số chuỗi là:

\[
\boxed{|\Sigma^n|=k^n.}
\]

Ví dụ, với ba ký tự và độ dài \(4\), có:

\[
3^4=81
\]

chuỗi.

Công thức cho phép lặp ký tự và giữ thứ tự. Nếu không cho phép lặp hoặc thêm ràng buộc giữa các vị trí, cần một phép đếm khác.

Với \(n=0\), có đúng một chuỗi rỗng:

\[
|\Sigma^0|=1=k^0.
\]

Không có vị trí không có nghĩa là không có đối tượng: có một cách tạo chuỗi với không vị trí nào, chính là chuỗi rỗng. Điều này khác với tập rỗng không chứa chuỗi nào.

## 10. Số tập con của một tập hữu hạn

Nếu \(|A|=n\), thì tập lũy thừa \(\mathcal P(A)\) có:

\[
\boxed{|\mathcal P(A)|=2^n.}
\]

Mỗi phần tử của \(A\) có hai trạng thái khi chọn một tập con: được đưa vào hoặc không được đưa vào. Có \(n\) quyết định độc lập.

Ví dụ, với \(A=\{r,w,d\}\), các tập con là:

\[
\varnothing,
\{r\},\{w\},\{d\},
\{r,w\},\{r,d\},\{w,d\},
\{r,w,d\}.
\]

Có \(8=2^3\) tập con.

Có thể biểu diễn mỗi tập con bằng bộ bit theo một thứ tự cố định của \(A\). Bit \(1\) nghĩa là có chọn phần tử, bit \(0\) nghĩa là không chọn. Đây là một song ánh giữa tập các tập con và tập bộ bit độ dài \(n\).

Với \(A=\varnothing\), tập lũy thừa có đúng một phần tử là \(\varnothing\):

\[
\mathcal P(\varnothing)=\{\varnothing\},
\qquad
|\mathcal P(\varnothing)|=1=2^0.
\]

## 11. So sánh lực lượng bằng ánh xạ

Với các tập hữu hạn \(A,B\):

| Có một ánh xạ từ A đến B với tính chất | Hệ quả số lượng |
|---|---|
| Đơn ánh | \(|A|\le|B|\) |
| Toàn ánh | \(|A|\ge|B|\) |
| Song ánh | \(|A|=|B|\) |

Một đơn ánh gán các phần tử \(A\) vào những vị trí khác nhau trong \(B\), nên không thể có nhiều phần tử đầu hơn phần tử đích. Một toàn ánh cần đủ đầu vào để nhận mọi phần tử đích.

Với các tập hữu hạn có cùng lực lượng và một hàm \(f:A\to B\), đơn ánh tương đương toàn ánh. Nếu không có đụng nhau, mọi chỗ đích phải được dùng; nếu dùng hết chỗ đích, không thể có đụng nhau mà vẫn đủ số lượng.

Nhưng biết \(|A|=|B|\) không có nghĩa **mọi** hàm từ \(A\) đến \(B\) đều song ánh. Với hai miền đều có ít nhất hai phần tử, một hàm hằng không đáp ứng điều đó.

### 11.1. Cùng lực lượng không phải bằng nhau

\[
\{a,b\}\ne\{1,2\}
\]

trong ngữ cảnh các ký hiệu chỉ những đối tượng khác nhau, dù hai tập đều có lực lượng \(2\).

Lực lượng chỉ ghi nhận số phần tử. Đẳng thức tập hợp yêu cầu cùng các phần tử cụ thể.

## 12. Bao hàm và lực lượng hữu hạn

Nếu \(A\subseteq B\), với \(B\) hữu hạn, thì:

\[
|A|\le|B|.
\]

Nếu \(A\subsetneq B\), thì có ít nhất một phần tử của \(B\) nằm ngoài \(A\), nên:

\[
|A|<|B|.
\]

Vì vậy, với các tập hữu hạn:

\[
A\subseteq B\land|A|=|B|
\Longrightarrow A=B.
\]

Không được đảo thành “ít phần tử hơn thì là tập con”. Chẳng hạn:

\[
A=\{7\},\qquad B=\{1,2\},
\]

có \(|A|<|B|\) nhưng \(A\nsubseteq B\).

Các kết luận dựa vào việc tập con thực sự có ít phần tử hơn đang được nêu cho tập **hữu hạn**. Khi sang tập vô hạn, trực giác này cần được kiểm tra lại bằng định nghĩa lực lượng qua ánh xạ.

## 13. Hữu hạn không đồng nghĩa nhỏ hoặc bị chặn

Một tập có \(2^{20}=1048576\) phần tử vẫn hữu hạn. Việc quá lớn để dễ liệt kê trong thực hành không làm nó thành vô hạn.

Ngược lại, tập số thực trong \((0,1)\) bị chặn nhưng không hữu hạn. Chẳng hạn, nó chứa các số phân biệt:

\[
\frac12,\frac13,\frac14,\ldots.
\]

Vì có thể tạo bao nhiêu số khác nhau tùy ý theo cách này, không thể gán cho toàn bộ tập một số phần tử hữu hạn.

Tương tự, với một bảng chữ cái không rỗng:

- Tập chuỗi có độ dài cố định \(n\) là hữu hạn nếu bảng chữ cái hữu hạn.
- Tập tất cả chuỗi hữu hạn có độ dài không bị giới hạn là vô hạn, vì đã có các chuỗi một ký tự lặp lại với mọi độ dài khác nhau.

Một đối tượng dữ liệu riêng lẻ có độ dài hữu hạn không có nghĩa tập mọi đối tượng có thể xuất hiện cũng hữu hạn.

## 14. Đếm dữ liệu và kích thước không gian thuật toán

Có hai loại câu hỏi thường gặp:

### 14.1. Đếm các giá trị phân biệt đã có

```text
function count_distinct(values):
    seen = empty set
    for each value in values:
        add value to seen
    return size(seen)
```

Bất kỳ giá trị lặp nào cũng không tạo phần tử mới trong `seen`. Thuật toán này đếm tập giá trị, khác với độ dài của danh sách gốc.

### 14.2. Đếm tất cả cấu hình có thể có

Nếu có \(n\) tính năng độc lập, mỗi tính năng bật hoặc tắt, không gian cấu hình có \(2^n\) phần tử. Một thuật toán liệt kê mọi cấu hình phải tạo đúng số đối tượng ấy trước khi xét thêm chi phí xử lý từng cấu hình.

Nếu các tính năng có ràng buộc, \(2^n\) là kích thước không gian đầy đủ, chưa phải số cấu hình hợp lệ.

Lực lượng vì vậy giúp phân biệt số dữ liệu đã quan sát và số trường hợp có thể cần xét. Nó cũng cung cấp điểm xuất phát để phân tích tăng trưởng khi kích thước đầu vào tăng.

## 15. Quy trình đếm không lặp, không sót

1. Xác định chính xác tập cần đếm và loại phần tử của nó.
2. Nêu tiêu chuẩn bằng nhau: giá trị, vị trí, bộ có thứ tự hay tập con.
3. Kiểm tra các trường hợp rỗng và biên chỉ số.
4. Nếu chia nhóm, chứng minh các nhóm bao phủ và rời nhau từng đôi.
5. Nếu dùng quy tắc nhân, kiểm tra mọi cách ghép đều được phép.
6. Nếu cộng các tập có giao nhau, điều chỉnh phần bị đếm lặp.
7. Nếu dùng một cách mã hóa, kiểm tra nó là song ánh với tập mã đã biết số lượng.

Một phép đếm đáng tin cậy thường kèm lý do tại sao mỗi phần tử được tạo hoặc tính đúng một lần. Chỉ đưa ra một con số mà không chỉ rõ tập đối tượng có thể che mất việc đếm nhầm loại dữ liệu.

## 16. Bài tập có lời giải

### Bài 1: Đếm tập có phần tử lặp

Tính lực lượng của \(A=\{1,1,2,3,3\}\).

**Lời giải:** \(A=\{1,2,3\}\), nên \(|A|=3\). Một danh sách có cùng cách viết các giá trị sẽ có năm vị trí, nhưng đó là câu hỏi khác.

### Bài 2: Tập chứa các tập

Cho \(B=\{\{1,2\},\{2,1\},\varnothing\}\). Tính \(|B|\).

**Lời giải:** hai tập \(\{1,2\}\), \(\{2,1\}\) bằng nhau, nên \(B=\{\{1,2\},\varnothing\}\), có lực lượng \(2\).

### Bài 3: Biên chỉ số

Có bao nhiêu số nguyên \(i\) thỏa \(3\le i<8\)?

**Lời giải:** \(8-3=5\), gồm \(3,4,5,6,7\). Không tính \(8\) vì cận trên nghiêm ngặt.

### Bài 4: Hợp có giao

Hai tập hữu hạn có \(|A|=12\), \(|B|=9\), \(|A\cap B|=4\). Tính \(|A\cup B|\).

**Lời giải:** \(12+9-4=17\).

### Bài 5: Hiệu hai tập

Với các số lượng ở bài 4, tính \(|A\setminus B|\). Vì sao không lấy \(12-9\)?

**Lời giải:** \(|A\setminus B|=12-4=8\). Chỉ những phần tử của \(B\) nằm trong \(A\) mới bị loại; chưa có giả thiết \(B\subseteq A\).

### Bài 6: Tích cấu hình

Có \(2\) môi trường, \(3\) vùng và \(4\) mức dịch vụ. Nếu mọi bộ kết hợp đều hợp lệ, có bao nhiêu cấu hình?

**Lời giải:** \(2\cdot3\cdot4=24\). Nếu có các bộ bị cấm, phải đếm tập con hợp lệ riêng.

### Bài 7: Tập lũy thừa

Một tập có \(4\) phần tử có bao nhiêu tập con? Tập rỗng có bao nhiêu tập con?

**Lời giải:** lần lượt là \(2^4=16\) và \(2^0=1\). Tập con duy nhất của tập rỗng là chính tập rỗng.

### Bài 8: Cùng lực lượng và bao hàm

Cho \(A,B\) hữu hạn, \(A\subseteq B\), \(|A|=|B|\). Có suy ra \(A=B\) không? Nếu chỉ biết cùng lực lượng thì sao?

**Lời giải:** có khi có thêm bao hàm. Nếu chỉ cùng lực lượng, hai tập có thể chứa các phần tử khác nhau nên chưa suy ra đẳng thức.

## 17. Điều cần giữ khi đếm phần tử

Lực lượng hữu hạn là số phần tử phân biệt, có thể định nghĩa bằng một song ánh với một đoạn chỉ số hữu hạn. Đếm đúng nghĩa là không bỏ sót và không tính cùng một phần tử nhiều lần.

Hãy chọn quy tắc theo cấu trúc tập cần đếm: cộng cho các phần rời nhau, trừ phần giao khi hợp có chồng lấn, nhân cho các lựa chọn độc lập và dùng song ánh khi đổi cách biểu diễn. Các điều kiện này vừa giải thích công thức vừa giúp mô hình hóa chính xác kích thước dữ liệu và không gian trường hợp của thuật toán.