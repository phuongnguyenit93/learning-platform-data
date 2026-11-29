# Nguyên lý chuồng bồ câu nhìn từ quan hệ giữa hai lực lượng

Nếu 13 người được phân loại theo 12 tháng sinh, phải có ít nhất hai người cùng tháng sinh. Không cần biết từng người sinh tháng nào và không cần giả sử các tháng có xác suất như nhau.

Lý do là không thể gán 13 đối tượng vào 12 vị trí mà mọi vị trí đều nhận nhiều nhất một đối tượng. Đây là **nguyên lý chuồng bồ câu**.

Nhìn bằng ngôn ngữ hàm và lực lượng, nguyên lý nói rằng khi tập đầu vào lớn hơn tập đích, một phép gán không thể đơn ánh. Cách nhìn này giúp mở rộng từ những bài toán đếm đơn giản sang mã hóa, số dư, đồ thị và một số trường hợp vô hạn.

## 1. Mô hình bằng một hàm gán

Gọi:

- $A$: tập đối tượng cần phân loại, các “bồ câu”.
- $B$: tập nhóm hoặc vị trí nhận, các “chuồng”.
- $f:A\to B$: phép gán mỗi đối tượng vào đúng một nhóm.

Hai đối tượng phân biệt cùng nhóm nghĩa là:

$$
\exists x,y\in A:\quad
x\ne y\land f(x)=f(y).
$$

Đây chính là phủ định của việc $f$ đơn ánh.

Nếu lực lượng của $A$ lớn hơn lực lượng của $B$, không thể có một đơn ánh từ $A$ vào $B$. Vì vậy mọi phép gán $f$ đều phải có một cặp trùng đầu ra.

Câu chuyện bồ câu chỉ là cách gọi. Đối tượng có thể là người, bản ghi, chuỗi, đỉnh đồ thị hoặc những giá trị trung gian được tạo từ dữ liệu.

## 2. Phiên bản hữu hạn cơ bản

Giả sử:

$$
|A|=N,\qquad |B|=k,
$$

với $k\ge1$ và $N>k$.

Khi đó, với mọi hàm $f:A\to B$, có ít nhất hai phần tử phân biệt của $A$ có cùng ảnh.

### 2.1. Chứng minh bằng đơn ánh

Nếu không có cặp trùng ảnh, $f$ là đơn ánh. Nhưng đơn ánh giữa hai tập hữu hạn đòi:

$$
|A|\le|B|,
$$

trái với $N>k$.

Vậy phải có cặp trùng ảnh.

### 2.2. Chứng minh bằng số lượng trong từng nhóm

Với mỗi $b\in B$, đặt:

$$
A_b=\{x\in A\mid f(x)=b\}.
$$

Các tập $A_b$ rời nhau và hợp lại thành $A$, vì mỗi đối tượng được gán vào đúng một nhóm. Do đó:

$$
N=\sum_{b\in B}|A_b|.
$$

Nếu mọi nhóm có nhiều nhất một đối tượng, tổng không vượt $k$, trái với $N>k$.

Hai chứng minh diễn đạt cùng một trở ngại: số vị trí đích không đủ để giữ riêng tất cả đầu vào.

## 3. Các giả thiết phải khớp với cách đếm

### 3.1. Mỗi đối tượng phải có một nhóm được xác định

Nếu một đối tượng chưa được gán nhóm, chưa có hàm trên toàn bộ $A$. Nếu nó được tính nhiều lần qua các nhóm chồng lấn, tổng số lượt xuất hiện có thể không bằng số đối tượng.

Muốn áp dụng cách đếm trên, phải xác định một phép gán cho từng đối tượng. Các nhóm dưới dạng nghịch ảnh của hàm khi đó tự rời nhau.

### 3.2. Nhóm rỗng vẫn được phép

Không cần mọi nhóm có đối tượng. Một số nhóm rỗng càng không giúp tránh việc nhóm khác phải nhận nhiều đối tượng khi $N>k$.

### 3.3. N không vượt k không bảo đảm không có va chạm

Với 5 người và 12 tháng, vẫn có thể cả 5 người cùng tháng sinh.

Điều kiện $N>k$ bảo đảm va chạm trong mọi cách gán. Khi điều kiện đó không đúng, va chạm có thể có hoặc không.

### 3.4. Trường hợp không có nhóm

Nếu $A\ne\varnothing$ mà $B=\varnothing$, không tồn tại hàm toàn phần $A\to B$. Vì vậy phiên bản phân nhóm thông thường giả sử $k\ge1$.

Nếu không có đối tượng, mọi nhóm đều có 0 đối tượng; những kết luận số lượng phải được đọc theo trường hợp biên đó.

## 4. Phiên bản tổng quát: một nhóm có ít nhất trần N chia k đối tượng

Với $N\ge0$, $k\ge1$, khi gán $N$ đối tượng vào $k$ nhóm, có ít nhất một nhóm chứa:

$$
\left\lceil\frac Nk\right\rceil
$$

đối tượng hoặc nhiều hơn.

### 4.1. Lập luận từ trung bình

Nếu mọi nhóm đều có ít hơn $N/k$ đối tượng, tổng số đối tượng sẽ nhỏ hơn $N$. Vì vậy nhóm đông nhất phải có số lượng ít nhất $N/k$.

Số lượng là số nguyên, nên phải ít nhất:

$$
\left\lceil\frac Nk\right\rceil.
$$

Ví dụ, 20 sinh viên chia vào 6 nhóm thì có nhóm ít nhất:

$$
\left\lceil\frac{20}{6}\right\rceil=4
$$

người.

### 4.2. Cận này không thể tăng trong mọi trường hợp

Viết:

$$
N=qk+r,\qquad0\le r<k.
$$

Ta có thể phân:

- $r$ nhóm nhận $q+1$ đối tượng.
- $k-r$ nhóm nhận $q$ đối tượng.

Khi $r=0$, nhóm lớn nhất có $q$ đối tượng. Khi $r>0$, nhóm lớn nhất có $q+1$. Cả hai đúng bằng $\lceil N/k\rceil$.

Vì có cách phân đạt đúng cận, chỉ dựa vào $N,k$ không thể buộc một nhóm đông hơn nữa.

### 4.3. Cận ở phía ít nhất

Cũng có ít nhất một nhóm chứa không quá:

$$
\left\lfloor\frac Nk\right\rfloor
$$

đối tượng. Nếu mọi nhóm đều đông hơn mức trung bình, tổng sẽ lớn hơn $N$.

Đây là hai kết luận về sự tồn tại của một nhóm đông và một nhóm ít, không nói mọi nhóm đều gần bằng nhau.

## 5. Ngưỡng để bảo đảm có r đối tượng cùng nhóm

Muốn chắc chắn có một nhóm chứa ít nhất $r$ đối tượng, với $r\ge1$, một ngưỡng đủ và sắc là:

$$
N\ge k(r-1)+1.
$$

Nếu mỗi nhóm có nhiều nhất $r-1$ đối tượng, tổng tối đa chỉ là:

$$
k(r-1).
$$

Thêm một đối tượng buộc một nhóm vượt mức đó.

| Số nhóm $k$ | Muốn có ít nhất $r$ cùng nhóm | Số đối tượng tối thiểu bảo đảm |
|---:|---:|---:|
| 12 tháng | 2 người | 13 |
| 12 tháng | 3 người | 25 |
| 256 mã | 2 đối tượng | 257 |
| 4 nhóm | 3 đối tượng | 9 |

Tại đúng $k(r-1)$ đối tượng, vẫn có cách mỗi nhóm nhận $r-1$ đối tượng, nên chưa thể bảo đảm nhóm có $r$.

Nguyên lý đưa ra một bảo đảm với mọi cách gán, không cần giả thiết ngẫu nhiên hoặc phân bố đều.

## 6. Nhóm có sức chứa khác nhau

Giả sử mỗi nhóm $b\in B$ có sức chứa nguyên không âm $c_b$.

Nếu:

$$
|A|>\sum_{b\in B}c_b,
$$

thì mọi phép gán đều có ít nhất một nhóm nhận nhiều hơn sức chứa của nó.

Nếu ngược lại mọi nhóm đều thỏa $|A_b|\le c_b$, cộng các bất đẳng thức sẽ cho:

$$
|A|=\sum_b|A_b|\le\sum_b c_b,
$$

mâu thuẫn với giả thiết.

Ví dụ, ba vùng lưu trữ có thể nhận tối đa 2, 3 và 4 đối tượng theo mô hình. Tổng sức chứa là 9. Không thể gán 10 đối tượng mà mọi vùng đều giữ trong giới hạn.

Phiên bản này không yêu cầu các nhóm có cùng mức giới hạn. Nó vẫn dựa trên việc tổng các sức chứa không đủ cho số đối tượng.

## 7. Ứng dụng mã hóa và va chạm

Có đúng:

$$
2^b
$$

chuỗi bit độ dài $b$.

Nếu mỗi đối tượng phải được gán một mã như vậy, ta có hàm:

$$
code:A\to\{0,1\}^b.
$$

Nếu:

$$
|A|>2^b,
$$

thì hàm không thể đơn ánh. Phải có hai đối tượng phân biệt cùng mã.

### 7.1. Ví dụ 8 bit

Có 256 mã 8 bit. Với 257 đối tượng, va chạm là không tránh được.

Với 1.000 đối tượng, còn bảo đảm có một mã được dùng bởi ít nhất:

$$
\left\lceil\frac{1000}{256}\right\rceil=4
$$

đối tượng.

### 7.2. Kết luận tồn tại chưa chỉ ra cặp cụ thể

Nguyên lý cho biết phải có va chạm, nhưng bản thân phép đếm chưa xác định hai đối tượng nào trùng mã hoặc cần bao nhiêu công sức để tìm chúng.

Nếu các mã của một danh sách hữu hạn đã được cung cấp và có thể so sánh, một thuật toán lưu mã đã gặp có thể tạo nhân chứng khi phát hiện lần lặp. Đó là bước xây dựng thêm trên cơ sở bài toán cụ thể.

Có đủ số mã cũng chưa bảo đảm một phép gán cụ thể không va chạm. Muốn mã hóa đơn ánh, phải kiểm tra hoặc chứng minh chính quy tắc gán.

## 8. Ứng dụng số dư: một đoạn liên tiếp có tổng chia hết cho n

### 8.1. Phát biểu

Cho $n\ge1$ và $n$ số nguyên:

$$
a_1,a_2,\ldots,a_n.
$$

Luôn tồn tại một đoạn liên tiếp không rỗng có tổng chia hết cho $n$.

Ở đây, các “bồ câu” không phải trực tiếp các số $a_i$. Ta tạo các đối tượng trung gian phù hợp.

### 8.2. Dùng các tổng tiền tố

Đặt:

$$
S_0=0,
\qquad
S_j=\sum_{i=1}^{j}a_i\quad(1\le j\le n).
$$

Có $n+1$ tổng tiền tố:

$$
S_0,S_1,\ldots,S_n.
$$

Mỗi tổng có một trong $n$ số dư chuẩn:

$$
0,1,\ldots,n-1
$$

khi chia cho $n$.

Theo nguyên lý chuồng bồ câu, có hai chỉ số $i<j$ sao cho $S_i$ và $S_j$ cùng số dư. Do đó:

$$
n\mid(S_j-S_i).
$$

Nhưng:

$$
S_j-S_i=a_{i+1}+a_{i+2}+\cdots+a_j.
$$

Vì $i<j$, đoạn này không rỗng. Vậy ta có tổng đoạn liên tiếp cần tìm.

### 8.3. Ví dụ

Cho $n=5$ và dãy:

$$
3,1,4,2,6.
$$

Các tổng tiền tố là:

$$
0,3,4,8,10,16.
$$

Số dư khi chia 5:

$$
0,3,4,3,0,1.
$$

Hai tổng $S_1=3$ và $S_3=8$ cùng dư 3. Hiệu bằng 5, tương ứng đoạn:

$$
a_2+a_3=1+4=5.
$$

### 8.4. Từ chứng minh đến thuật toán

Lưu chỉ số đầu tiên đã gặp cho mỗi số dư:

```text
require n >= 1
first[0 .. n - 1] = UNSEEN
first[0] = 0
remainder = 0

for j from 1 to n:
    remainder = (remainder + a[j]) mod n

    if first[remainder] is not UNSEEN:
        return segment from first[remainder] + 1 to j

    first[remainder] = j
```

`mod` trong giả mã trả số dư thuộc $\{0,\ldots,n-1\}$, kể cả khi các số đầu vào âm. Phép tính được hiểu theo số nguyên của mô hình.

Chứng minh chuồng bồ câu bảo đảm thuật toán tìm được đoạn không muộn hơn lần xét tổng tiền tố thứ $n$.

Số lượt là $O(n)$ và cần $O(n)$ vị trí lưu chỉ số, nếu coi các phép số học và truy cập là chi phí hằng số theo mô hình đang dùng.

Bước đặt `first[0] = 0` biểu diễn tổng tiền tố rỗng. Nó cho phép tìm cả những đoạn bắt đầu ngay từ $a_1$.

## 9. Ứng dụng đồ thị: có hai đỉnh cùng bậc

Xét đồ thị vô hướng đơn, không có khuyên và không có cạnh lặp, với $n\ge2$ đỉnh.

Bậc một đỉnh là số đỉnh kề với nó, nên có thể nằm trong:

$$
\{0,1,\ldots,n-1\}.
$$

Nhìn qua có $n$ đỉnh và $n$ giá trị bậc, chưa đủ áp dụng phiên bản $N>k$.

Điểm then chốt là không thể đồng thời có:

- Một đỉnh bậc 0, không nối với ai.
- Một đỉnh bậc $n-1$, nối với mọi đỉnh khác.

Nếu có đỉnh bậc $n-1$, nó phải nối với đỉnh được cho là bậc 0, mâu thuẫn.

Vì vậy:

- Nếu có đỉnh bậc 0, mọi bậc nằm trong $\{0,\ldots,n-2\}$.
- Nếu không có đỉnh bậc 0, mọi bậc nằm trong $\{1,\ldots,n-1\}$.

Trong mỗi trường hợp chỉ có nhiều nhất $n-1$ giá trị bậc cho $n$ đỉnh. Theo nguyên lý chuồng bồ câu, ít nhất hai đỉnh có cùng bậc.

Ví dụ này cho thấy đôi khi cần thu hẹp đúng tập “chuồng” trước khi áp dụng phép đếm. Chỉ liệt kê tất cả giá trị có vẻ có thể rồi so số lượng có thể chưa đủ.

## 10. Khi tập đối tượng vô hạn

Cách nhìn bằng đơn ánh vẫn có ý nghĩa với tập vô hạn, nhưng không thể thay số hữu hạn bằng ký hiệu vô hạn rồi dùng nguyên xi phép tính cũ.

### 10.1. Vô hạn đối tượng vào hữu hạn nhóm

Nếu một tập vô hạn được gán vào một số hữu hạn nhóm, phải có ít nhất một nhóm chứa vô hạn đối tượng.

Nếu mọi nhóm đều hữu hạn, hợp hữu hạn các nhóm hữu hạn sẽ hữu hạn, trái với tập đối tượng ban đầu vô hạn.

Kết luận này mạnh hơn việc chỉ có một cặp trùng nhóm.

### 10.2. Vô hạn đối tượng vào vô hạn nhóm chưa bắt buộc va chạm

Với:

$$
f:\mathbb N\to\mathbb N,\qquad f(n)=n,
$$

mỗi nhóm nhận đúng một đối tượng. Cả hai phía vô hạn không tự gây va chạm.

Cần so sánh lực lượng chính xác, không chỉ biết hai tập đều vô hạn.

### 10.3. Thêm một đối tượng không tự tạo trở ngại hữu hạn tương tự

Cho các nhóm đánh chỉ số bởi $\mathbb N$ và các đối tượng là $\mathbb N\cup\{\star\}$, với $\star$ là một đối tượng mới.

Có thể gán:

$$
\star\mapsto0,
\qquad n\mapsto n+1.
$$

Đây là một song ánh. Mỗi nhóm vẫn nhận đúng một đối tượng dù tập đối tượng chứa thêm một phần tử ngoài bản sao $\mathbb N$.

Vì vậy, trực giác “nhiều hơn đúng một thì phải trùng” dựa trên số lượng hữu hạn không áp dụng khi chỉ dùng bao hàm của tập vô hạn.

### 10.4. Phiên bản lực lượng tổng quát

Nếu $A$ có lực lượng thật sự lớn hơn $B$, mọi hàm $A\to B$ đều không đơn ánh, nên có một cặp đầu vào phân biệt cùng ảnh.

Đó là nội dung bền vững của nguyên lý. Với vô hạn, phải có bằng chứng về quan hệ lực lượng; việc một tập là tập con thực sự của tập kia chưa đủ.

## 11. Chọn bồ câu và chuồng như thế nào?

Một quy trình hiệu quả là:

### Bước 1: Xác định điều muốn buộc xảy ra

Muốn hai đối tượng cùng mã, cùng số dư, cùng giá trị bậc hay cùng một tính chất phân loại nào?

### Bước 2: Tạo đối tượng trung gian nếu cần

Trong bài tổng đoạn liên tiếp, các số ban đầu chưa trực tiếp cho điều kiện mong muốn. Tổng tiền tố biến tổng đoạn thành hiệu hai đối tượng.

### Bước 3: Định nghĩa hàm phân loại

Ví dụ:

$$
S_j\mapsto S_j\bmod n,
$$

hoặc:

$$
v\mapsto degree(v).
$$

Mỗi đối tượng phải có một nhãn nhóm xác định.

### Bước 4: Đếm đúng số nhóm có thể dùng

Có thể cần dùng ràng buộc của bài toán để loại một số nhãn, như việc bậc 0 và $n-1$ không thể đồng thời có trong đồ thị đơn.

### Bước 5: Áp dụng phiên bản phù hợp

Dùng $N>k$ để buộc trùng, $\lceil N/k\rceil$ để buộc một mức số lượng, hoặc tổng sức chứa khi các nhóm có giới hạn khác nhau.

### Bước 6: Dịch kết luận về mục tiêu ban đầu

Hai tổng tiền tố cùng số dư phải được chuyển thành một đoạn không rỗng có tổng chia hết. Hai đối tượng chung nhóm không phải lúc nào cũng tự là kết luận cuối.

## 12. Những giới hạn của kết luận

### 12.1. Không chỉ ra nhóm hoặc cặp cụ thể

Nguyên lý bảo đảm tồn tại. Muốn tìm nhân chứng, cần thêm dữ liệu hoặc thuật toán thích hợp.

### 12.2. Không bảo đảm duy nhất

Có thể có nhiều nhóm đông, nhiều cặp trùng hoặc nhiều đoạn có tổng chia hết. Một nhân chứng không làm những nhân chứng khác biến mất.

### 12.3. Không phải một phát biểu xác suất

Nếu $N>k$, va chạm xảy ra với mọi phép gán. Nếu $N\le k$, nguyên lý cơ bản không quyết định xác suất có va chạm; câu hỏi xác suất cần thêm một mô hình lấy mẫu.

### 12.4. Cận chung có thể yếu hơn dữ liệu cụ thể

Từ 20 đối tượng vào 6 nhóm, ta bảo đảm có nhóm ít nhất 4. Dữ liệu thực tế có thể có nhóm 10 đối tượng. Cận $\lceil N/k\rceil$ là mức bảo đảm chỉ dùng hai số $N,k$, không phải dự đoán chính xác nhóm đông nhất.

## 13. Những lỗi thường gặp

| Lỗi | Vấn đề | Cách sửa |
|---|---|---|
| Dùng $N=k$ rồi kết luận bắt buộc trùng | Có thể ghép một một | Kiểm tra điều kiện nghiêm $N>k$ |
| Dùng $N\le k$ rồi kết luận chắc chắn không trùng | Nhiều đối tượng vẫn có thể vào cùng nhóm | Phân biệt không bị bắt buộc với không thể xảy ra |
| Làm tròn xuống cận nhóm đông nhất | Có thể cho mức quá thấp | Dùng $\lceil N/k\rceil$ |
| Đếm một đối tượng nhiều lần qua các nhóm chồng lấn | Không còn phép gán thành một hàm | Xác định một nhãn nhóm cho từng đối tượng |
| Đếm thừa số nhóm có thể có đồng thời | Bỏ qua ràng buộc của bài toán | Thu hẹp tập nhãn bằng các điều kiện hợp lệ |
| Bỏ tổng tiền tố 0 trong bài đoạn liên tiếp | Mất một đối tượng quan trọng và các đoạn bắt đầu từ đầu | Dùng đủ $S_0,\ldots,S_n$ |
| Đọc tồn tại thành duy nhất hoặc thành một cặp đã biết | Kết luận mạnh hơn nguyên lý | Nêu đúng mức tồn tại, rồi xây dựng thêm nếu cần |
| Áp dụng trực giác hữu hạn cho mọi tập vô hạn | Bao hàm thực sự không đồng nghĩa lực lượng lớn hơn | So sánh bằng đơn ánh và song ánh |

## 14. Bài tập tự kiểm tra

### Bài 1: Cùng tháng sinh

Cần ít nhất bao nhiêu người để bảo đảm có ba người cùng tháng sinh?

**Gợi ý đáp án:** 25 người. Với 24 người vẫn có thể mỗi tháng đúng 2 người; người thứ 25 buộc một tháng có ít nhất 3.

### Bài 2: Nhóm đông nhất

Có 37 công việc được gán vào 8 nhóm. Mức số lượng nhỏ nhất được bảo đảm cho một nhóm là bao nhiêu?

**Gợi ý đáp án:** $\lceil37/8\rceil=5$. Có cách phân mỗi nhóm 4 hoặc 5 công việc nên không thể chỉ từ hai số này buộc một nhóm có 6.

### Bài 3: Mã 4 bit

Có 18 đối tượng được gán mã dài đúng 4 bit. Có bắt buộc va chạm không?

**Gợi ý đáp án:** có. Chỉ có $2^4=16$ mã, ít hơn 18 đối tượng.

### Bài 4: Tổng tiền tố

Với 4 số nguyên, cần xét bao nhiêu tổng tiền tố để bảo đảm có hai tổng cùng số dư khi chia 4?

**Gợi ý đáp án:** 5 tổng $S_0,S_1,S_2,S_3,S_4$. Có 4 nhóm số dư, nên hai trong 5 tổng phải cùng nhóm.

### Bài 5: Vô hạn không tự gây va chạm

Cho $f:\mathbb N\to\mathbb N$, $f(n)=n+1$. Có hai đầu vào phân biệt cùng ảnh không? Việc bỏ sót 0 có mâu thuẫn nguyên lý không?

**Gợi ý đáp án:** không có cặp trùng vì hàm đơn ánh. Không mâu thuẫn: hai tập có cùng lực lượng vô hạn, và nguyên lý không nói mọi hàm giữa chúng phải có va chạm.

## 15. Cách trình bày một lời giải

Một bài giải bằng nguyên lý chuồng bồ câu nên nêu rõ:

1. Tập đối tượng đang được phân loại.
2. Tập nhãn nhóm và số lượng nhãn thực sự có thể dùng.
3. Hàm gán một đối tượng vào một nhóm.
4. Bất đẳng thức lực lượng hoặc sức chứa tạo trở ngại cho việc gán riêng.
5. Kết luận hai đối tượng cùng nhóm hoặc một nhóm đủ đông.
6. Cách chuyển kết luận đó thành điều cần chứng minh.

Nguyên lý chuồng bồ câu là một phát biểu về giới hạn của đơn ánh. Khi chọn đúng đối tượng và cách phân loại, một so sánh lực lượng đơn giản có thể buộc xuất hiện những cấu trúc mà ta chưa cần tìm ra trực tiếp.