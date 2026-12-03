# Hàm sàn, hàm trần và xử lý số phần tử không chia hết

Khi phân tích thuật toán, ta thường chia dữ liệu thành các nhóm, xử lý từng đoạn có kích thước cố định hoặc lặp qua một khoảng chỉ số. Kích thước đầu vào không phải lúc nào cũng chia hết cho kích thước nhóm. Khi đó, nhóm cuối có thể ngắn hơn các nhóm trước, hoặc ta phải làm tròn số nhóm lên để bảo đảm mọi phần tử đều được xử lý.

**Hàm sàn** và **hàm trần** mô tả chính xác những tình huống này. Hàm sàn làm tròn xuống số nguyên gần nhất; hàm trần làm tròn lên. Chúng xuất hiện trong số vòng lặp, số khối I/O, số lô công việc song song, cách chia mảng và kích thước bài toán con trong thuật toán đệ quy. Hiểu đúng hai hàm này giúp tránh lỗi lệch một đơn vị và viết cận độ phức tạp chính xác.

## 1. Định nghĩa hàm sàn và hàm trần

Với một số thực \(x\):

- **Hàm sàn** \(\lfloor x\rfloor\) là số nguyên lớn nhất không vượt quá \(x\).
- **Hàm trần** \(\lceil x\rceil\) là số nguyên nhỏ nhất không nhỏ hơn \(x\).

Ví dụ:

\[
\lfloor 4.2\rfloor=4,\qquad \lceil 4.2\rceil=5
\]

Nếu \(x\) đã là số nguyên thì hai giá trị bằng nhau:

\[
\lfloor 7\rfloor=\lceil 7\rceil=7
\]

Nếu \(x\) nằm giữa hai số nguyên liên tiếp \(m\) và \(m+1\), ta có:

\[
m < x < m+1
\quad\Rightarrow\quad
\lfloor x\rfloor=m,\quad \lceil x\rceil=m+1
\]

Hai hàm luôn thỏa mãn:

\[
\lfloor x\rfloor\leq x\leq\lceil x\rceil
\]

\[
x-1<\lfloor x\rfloor,\qquad \lceil x\rceil<x+1
\]

Sai khác do làm tròn nhỏ hơn một đơn vị:

\[
0\leq x-\lfloor x\rfloor<1,\qquad
0\leq \lceil x\rceil-x<1
\]

### 1.1. Quan hệ giữa hàm sàn và hàm trần

Hai hàm có thể được biểu diễn qua nhau:

\[
\lfloor x\rfloor=-\lceil -x\rceil,\qquad
\lceil x\rceil=-\lfloor -x\rfloor
\]

Ví dụ:

\[
\lfloor -2.3\rfloor=-3,\qquad
\lceil -2.3\rceil=-2
\]

Làm tròn xuống nghĩa là đi về phía âm vô cực, không phải luôn bỏ phần thập phân. Làm tròn lên nghĩa là đi về phía dương vô cực. Vì vậy, khi xử lý số âm cần phân biệt hàm sàn với phép chia nguyên làm tròn về 0 trong một số ngôn ngữ lập trình.

### 1.2. Tính đơn điệu

Nếu \(x\leq y\), thì:

\[
\lfloor x\rfloor\leq\lfloor y\rfloor,\qquad
\lceil x\rceil\leq\lceil y\rceil
\]

Tăng đầu vào không làm giảm kết quả của hàm sàn hoặc hàm trần. Tính chất này hữu ích khi thay một kích thước bằng cận trên hoặc cận dưới trong chứng minh.

## 2. Hàm sàn, hàm trần và phép chia nguyên

Giả sử \(n\) là số nguyên không âm và \(k\) là số nguyên dương. Khi chia \(n\) phần tử thành các nhóm có tối đa \(k\) phần tử, định lý chia có dư cho biết tồn tại duy nhất hai số nguyên \(q,r\) sao cho:

\[
n=qk+r,\qquad 0\leq r<k
\]

Trong đó:

\[
q=\left\lfloor\frac{n}{k}\right\rfloor,\qquad
r=n\bmod k
\]

\(q\) là số nhóm đầy đủ, còn \(r\) là số phần tử còn lại sau khi lấy đủ các nhóm đó. Nếu \(r=0\), tất cả các nhóm đều đầy đủ. Nếu \(r>0\), cần thêm một nhóm để chứa phần còn lại. Vì vậy, tổng số nhóm là:

\[
\left\lceil\frac{n}{k}\right\rceil=
\begin{cases}
q,&r=0\\
q+1,&r>0
\end{cases}
\]

Ví dụ, có 23 phần tử và mỗi nhóm chứa tối đa 5 phần tử:

\[
23=4\cdot5+3
\]

Ta có 4 nhóm đầy đủ và 3 phần tử còn lại, do đó cần 5 nhóm:

\[
\left\lfloor\frac{23}{5}\right\rfloor=4,\qquad
\left\lceil\frac{23}{5}\right\rceil=5
\]

Nếu có đúng 20 phần tử, hai kết quả đều bằng 4.

### 2.1. Công thức tính số nhóm khi \(n\) không chia hết cho \(k\)

Với \(n\geq0\) và \(k>0\), ta thường dùng:

\[
\left\lceil\frac{n}{k}\right\rceil
=
\left\lfloor\frac{n+k-1}{k}\right\rfloor
\]

Ví dụ:

\[
\left\lceil\frac{23}{5}\right\rceil
=
\left\lfloor\frac{23+5-1}{5}\right\rfloor=5
\]

Công thức này đúng trong số học nguyên không âm. Trong chương trình dùng số nguyên có độ rộng cố định, phép cộng \(n+k-1\) có thể tràn nếu giá trị gần giới hạn kiểu dữ liệu. Một cách tính thường an toàn hơn với \(n\geq0,k>0\) là lấy \(q=n/k\), \(r=n\bmod k\), rồi cộng 1 vào \(q\) khi \(r>0\). Cách này giả định phép chia nguyên trên số không âm làm tròn xuống.

Không được dùng \(k=0\), vì phép chia cho 0 không xác định.

### 2.2. Phân biệt số nhóm đầy đủ và tổng số nhóm

Khi \(n\) không chia hết cho \(k\), hai đại lượng sau khác nhau:

- Số nhóm đầy đủ: \(\lfloor n/k\rfloor\).
- Tổng số nhóm cần có để chứa mọi phần tử: \(\lceil n/k\rceil\).

Nếu bài toán yêu cầu đếm số nhóm đã hoàn tất, dùng hàm sàn. Nếu yêu cầu bảo đảm mọi phần tử đều nằm trong một nhóm, dùng hàm trần.

Chẳng hạn, 23 hồ sơ được xếp vào các thùng tối đa 5 hồ sơ. Có 4 thùng đầy và cần tổng cộng 5 thùng. Trả lời “4 thùng” sẽ bỏ quên thùng chứa 3 hồ sơ cuối.

## 3. Chia một dãy thành các đoạn

Xét mảng có \(n\) phần tử, đánh chỉ số từ 0 đến \(n-1\). Ta muốn chia mảng thành các đoạn liên tiếp, mỗi đoạn có tối đa \(k\) phần tử. Số đoạn cần dùng là:

\[
g=\left\lceil\frac{n}{k}\right\rceil
\]

Đoạn thứ \(t\), với \(0\leq t<g\), có thể được mô tả bằng:

\[
start_t=tk,\qquad end_t=\min((t+1)k,n)
\]

Ở đây, \(end_t\) là chỉ số kết thúc không bao gồm. Đoạn chứa các chỉ số trong khoảng \([start_t,end_t)\), và có kích thước \(end_t-start_t\). Mọi đoạn trước đoạn cuối có đúng \(k\) phần tử; đoạn cuối có thể ngắn hơn.

Ví dụ, mảng có \(n=13\) phần tử, chia nhóm \(k=5\):

| Nhóm | Khoảng chỉ số | Số phần tử |
|---:|---|---:|
| 0 | [0, 5) | 5 |
| 1 | [5, 10) | 5 |
| 2 | [10, 13) | 3 |

Số nhóm là \(\lceil13/5\rceil=3\). Tổng số phần tử được xử lý là \(5+5+3=13\), không bỏ sót và không xử lý trùng.

### 3.1. Dùng khoảng nửa mở để tránh lệch một đơn vị

Khoảng nửa mở \([a,b)\) bao gồm \(a\) nhưng không bao gồm \(b\). Số số nguyên trong khoảng này là:

\[
b-a
\]

Ví dụ, \([3,8)\) chứa các chỉ số 3, 4, 5, 6, 7, tổng cộng 5 phần tử.

Khoảng đóng \([a,b]\) bao gồm cả hai đầu mút, nên số số nguyên là:

\[
b-a+1
\]

Ví dụ, \([3,8]\) chứa 6 số nguyên. Khi chia đoạn, cần thống nhất dùng khoảng nửa mở hay khoảng đóng; trộn lẫn hai quy ước là nguyên nhân phổ biến của lỗi lệch một phần tử.

Nếu dùng chỉ số từ 1 đến \(n\), một đoạn gồm \(k\) phần tử bắt đầu ở \(s\) sẽ kết thúc ở \(s+k-1\) nếu dùng khoảng đóng. Với khoảng nửa mở, ta viết \([s,s+k)\).

## 4. Hàm sàn và hàm trần trong vòng lặp

Số lần lặp phụ thuộc vào điểm bắt đầu, điều kiện dừng và bước tăng của biến lặp. Khi bước tăng lớn hơn 1, số vòng lặp thường cần hàm trần.

### 4.1. Vòng lặp tăng từng đơn vị

Xét:

    for i = 0; i < n; i++:
        process(i)

Với \(n\geq0\), vòng lặp chạy \(n\) lần, ứng với các giá trị \(0,1,\ldots,n-1\). Nếu đổi điều kiện thành \(i\leq n\), vòng lặp chạy \(n+1\) lần, từ 0 đến \(n\). Sự khác nhau giữa hai điều kiện này là một đơn vị nhưng có thể làm sai chỉ số cuối hoặc số lần xử lý.

### 4.2. Vòng lặp tăng theo bước \(k\)

Xét:

    for i = 0; i < n; i += k:
        process(i)

với \(n\geq0\) và \(k>0\). Các giá trị của \(i\) là \(0,k,2k,\ldots\) cho đến khi \(i\geq n\). Số lần lặp là:

\[
\left\lceil\frac{n}{k}\right\rceil
\]

Ví dụ, \(n=23,k=5\), biến \(i\) nhận các giá trị 0, 5, 10, 15, 20. Có 5 lần lặp.

Nếu \(n=20,k=5\), biến nhận 0, 5, 10, 15, có 4 lần lặp. Không có lần lặp tại \(i=20\) vì điều kiện là \(i<n\).

Nếu \(n=0\), vòng lặp không chạy và \(\lceil0/k\rceil=0\).

### 4.3. Vòng lặp bắt đầu từ 1

Xét:

    for i = 1; i <= n; i += k:
        process(i)

Với \(n\geq1,k>0\), các giá trị là \(1,1+k,1+2k,\ldots\). Số lần lặp là:

\[
\left\lfloor\frac{n-1}{k}\right\rfloor+1
=\left\lceil\frac{n}{k}\right\rceil
\]

Ví dụ, \(n=12,k=5\), các giá trị là 1, 6, 11, nên có 3 lần lặp.

Công thức có thể thay đổi nếu điều kiện dừng hoặc điểm bắt đầu khác. Cách chắc chắn là viết ra dãy giá trị biến lặp, tìm số nguyên \(t\) lớn nhất thỏa điều kiện, rồi đếm các giá trị từ 0 đến \(t\) hoặc từ 1 đến \(t\).

### 4.4. Đếm vòng lặp lồng nhau

Xét:

    for i = 0; i < n; i++:
        for j = 0; j < m; j += k:
            process(i, j)

Vòng ngoài chạy \(n\) lần. Vòng trong chạy \(\lceil m/k\rceil\) lần ở mỗi lần chạy vòng ngoài. Tổng số lần gọi hàm xử lý là:

\[
n\left\lceil\frac{m}{k}\right\rceil
\]

Nếu mỗi lần xử lý có chi phí hằng số, thời gian là:

\[
O\left(n\left\lceil\frac{m}{k}\right\rceil\right)
\]

Nếu \(k\) là hằng số dương, biểu thức này thuộc \(O(nm)\). Nếu \(k\) cũng thay đổi theo đầu vào, không được bỏ \(k\) khỏi biểu thức trước khi xét quan hệ giữa \(m\) và \(k\).

## 5. Chia bài toán thành các phần gần bằng nhau

Trong thuật toán chia để trị, kích thước bài toán con thường là \(\lfloor n/2\rfloor\) hoặc \(\lceil n/2\rceil\). Khi \(n\) lẻ, không thể chia thành hai phần có cùng số phần tử nguyên.

Ví dụ, với \(n=11\):

\[
\left\lfloor\frac{11}{2}\right\rfloor=5,\qquad
\left\lceil\frac{11}{2}\right\rceil=6
\]

Hai phần có kích thước 5 và 6. Tổng vẫn là 11.

Một phép chia cân bằng được mô tả bằng:

\[
n_1=\left\lfloor\frac{n}{2}\right\rfloor,\qquad
n_2=\left\lceil\frac{n}{2}\right\rceil
\]

\[
n_1+n_2=n,\qquad |n_1-n_2|\leq1
\]

Đây là cách viết chính xác cho các thuật toán như mergesort khi số phần tử không chia hết cho 2.

### 5.1. Ví dụ trong mergesort

Mergesort chia mảng thành hai nửa, sắp xếp đệ quy từng nửa rồi trộn lại. Với mảng có \(n\) phần tử, kích thước hai nửa là \(\lfloor n/2\rfloor\) và \(\lceil n/2\rceil\).

Hệ thức truy hồi có thể viết:

\[
T(n)=T(\lfloor n/2\rfloor)+T(\lceil n/2\rceil)+\Theta(n)
\]

với trường hợp cơ sở \(T(1)=\Theta(1)\). Việc hai kích thước con chênh nhau tối đa một không làm thay đổi bậc tiệm cận của thuật toán:

\[
T(n)=\Theta(n\log n)
\]

Hàm sàn và hàm trần mô tả chính xác việc chia dữ liệu; phân tích tiệm cận sau đó cho phép đơn giản hóa kết quả.

### 5.2. Độ sâu của cây chia đôi

Nếu mỗi bước chia một bài toán thành các phần có kích thước gần một nửa, số lần chia đôi trên nhánh dài nhất cho đến khi mỗi phần có kích thước không quá 1 thường được chặn bởi:

\[
\lceil\log_2 n\rceil
\]

Với \(n=8\), cần 3 lần chia đôi để mỗi phần còn một phần tử. Với \(n=9\), cần 4 tầng trong nhánh dài nhất nếu liên tục lấy nửa lớn hơn. Hàm trần biểu diễn việc số tầng phải là số nguyên và đủ lớn để bao phủ cả nhánh dài nhất.

## 6. Ứng dụng trong xử lý theo lô, song song và I/O

Hàm trần thường xuất hiện khi cần xác định số lượt xử lý để bao phủ toàn bộ dữ liệu.

### 6.1. Xử lý theo lô

Một dịch vụ xử lý \(n\) bản ghi, mỗi lô nhận tối đa \(k\) bản ghi. Số lượt gửi là:

\[
B=\left\lceil\frac{n}{k}\right\rceil
\]

Nếu mỗi lô có chi phí khởi tạo \(c\) và mỗi bản ghi có chi phí xử lý \(d\), một mô hình đơn giản là:

\[
T(n)=c\left\lceil\frac{n}{k}\right\rceil+dn
\]

Chi phí khởi tạo lô và chi phí xử lý từng bản ghi là hai thành phần riêng. Khi \(k\) tăng, số lô có thể giảm, nhưng lô lớn hơn có thể đòi hỏi nhiều bộ nhớ hoặc làm tăng độ trễ chờ đủ dữ liệu.

### 6.2. Chia công việc cho bộ xử lý

Giả sử có \(n\) tác vụ độc lập và \(p\) bộ xử lý. Nếu mỗi bộ xử lý nhận tối đa một tác vụ trong mỗi lượt, số lượt cần thiết tối thiểu trong mô hình lý tưởng là:

\[
R=\left\lceil\frac{n}{p}\right\rceil
\]

Ví dụ, 17 tác vụ chia cho 4 bộ xử lý tạo ra 4 lượt đầy đủ và 1 tác vụ ở lượt cuối, tổng cộng 5 lượt.

Đây chỉ là mô hình chia đều đơn giản. Thời gian thực tế còn phụ thuộc thời lượng từng tác vụ, chi phí phân phối, đồng bộ và giao tiếp. Nếu các tác vụ có thời gian khác nhau, số lượt theo số lượng chưa chắc dự đoán chính xác thời gian hoàn thành.

### 6.3. Đọc dữ liệu theo khối I/O

Giả sử tệp có \(N\) byte và thiết bị đọc mỗi khối \(K\) byte. Số khối cần đọc để bao phủ toàn bộ tệp là:

\[
I=\left\lceil\frac{N}{K}\right\rceil
\]

Nếu \(N\) chia hết cho \(K\), mọi khối đều đầy. Nếu không, khối cuối chứa phần byte còn lại. Khi phân tích thuật toán ngoài bộ nhớ, số lần truy cập khối thường quan trọng hơn số phép toán CPU.

Ví dụ, tệp 10.500 byte với kích thước khối 4.096 byte cần:

\[
\left\lceil\frac{10500}{4096}\right\rceil=3
\]

khối đọc. Hai khối đầu chứa 8.192 byte; khối cuối chứa 2.308 byte dữ liệu.

## 7. Bất đẳng thức và cách bỏ hàm sàn, hàm trần trong ký pháp tiệm cận

Trong phân tích tiệm cận, đôi khi ta có thể bỏ hàm sàn hoặc hàm trần mà không thay đổi bậc tăng, nhưng cần hiểu điều kiện.

Với mọi \(x\):

\[
x-1<\lfloor x\rfloor\leq x,\qquad
x\leq\lceil x\rceil<x+1
\]

Do đó:

\[
\lfloor x\rfloor=x+O(1),\qquad
\lceil x\rceil=x+O(1)
\]

Khi \(x\) tăng lớn, sai khác tối đa một đơn vị thường không ảnh hưởng đến bậc tiệm cận. Chẳng hạn, với \(n\geq1\) và \(k>0\) cố định:

\[
\left\lceil\frac{n}{k}\right\rceil=\Theta(n)
\]

Tuy nhiên, nếu \(k\) cũng phụ thuộc vào \(n\), cần giữ quan hệ đó. Ví dụ:

- Nếu \(k=1\), số nhóm là \(n\).
- Nếu \(k=\Theta(n)\), số nhóm là \(\Theta(1)\).
- Nếu \(k=\Theta(\sqrt n)\), số nhóm là \(\Theta(\sqrt n)\).

Ta cũng có thể dùng bất đẳng thức để chặn số nhóm:

\[
\frac{n}{k}\leq\left\lceil\frac{n}{k}\right\rceil
<\frac{n}{k}+1
\]

Khi \(n/k\geq1\), suy ra:

\[
\frac{n}{k}\leq\left\lceil\frac{n}{k}\right\rceil
<2\frac{n}{k}
\]

Vì vậy, trong miền \(n\geq k>0\), số nhóm là \(\Theta(n/k)\).

## 8. Lỗi thường gặp khi làm tròn và đếm phần tử

**Dùng hàm sàn khi cần bao phủ toàn bộ dữ liệu.** Với 23 phần tử, nhóm tối đa 5 phần tử, dùng \(\lfloor23/5\rfloor=4\) sẽ bỏ quên nhóm cuối có 3 phần tử. Tổng số nhóm phải dùng hàm trần.

**Dùng hàm trần khi chỉ hỏi số nhóm đầy đủ.** Nếu cần đếm số nhóm có đủ \(k\) phần tử, kết quả là hàm sàn. Nhóm cuối chưa đầy cần được đếm riêng.

**Nhầm khoảng đóng với khoảng nửa mở.** Khoảng \([a,b]\) có \(b-a+1\) số nguyên; khoảng \([a,b)\) có \(b-a\) số nguyên.

**Bỏ qua trường hợp \(n=0\).** Không có phần tử thì số nhóm cần thiết là 0. Công thức \(\lceil n/k\rceil\) vẫn cho kết quả đúng khi \(k>0\).

**Cho phép \(k=0\).** Kích thước nhóm phải dương; chia cho 0 không xác định.

**Áp dụng công thức cho số âm mà không xét quy tắc chia.** Các ngôn ngữ lập trình có thể định nghĩa phép chia nguyên âm theo cách làm tròn về 0, trong khi hàm sàn làm tròn về âm vô cực. Cần dùng đúng quy tắc toán học hoặc ngôn ngữ đang phân tích.

**Để phép cộng làm tràn số.** Công thức \((n+k-1)/k\) có thể tràn trong kiểu số nguyên cố định. Có thể dùng thương và phần dư để tính số nhóm an toàn hơn.

**Bỏ hàm trần quá sớm.** Khi \(k\) thay đổi theo \(n\), việc thay \(\lceil n/k\rceil\) bằng \(\Theta(n)\) có thể làm sai kết quả.

## 9. Quy trình chọn hàm sàn hay hàm trần

Khi gặp bài toán chia dữ liệu hoặc đếm vòng lặp, hãy thực hiện các bước:

1. **Xác định đại lượng cần đếm.** Đó là số nhóm đầy đủ, tổng số nhóm, số lượt chạy hay số phần tử còn lại?
2. **Xác định kích thước mỗi nhóm.** Gọi \(k\) là số phần tử tối đa hoặc bước tăng, với \(k>0\).
3. **Viết phép chia có dư.** Dùng \(n=qk+r\), \(0\leq r<k\), để tách phần đầy đủ và phần còn lại.
4. **Chọn cách làm tròn.** Dùng \(\lfloor n/k\rfloor\) để đếm nhóm đầy đủ; dùng \(\lceil n/k\rceil\) để đếm số nhóm cần có nhằm bao phủ mọi phần tử.
5. **Kiểm tra trường hợp chia hết.** Khi \(r=0\), hàm sàn và hàm trần phải bằng nhau.
6. **Kiểm tra trường hợp còn dư.** Khi \(r>0\), tổng số nhóm phải nhiều hơn số nhóm đầy đủ đúng một nhóm.
7. **Kiểm tra kích thước biên.** Xét \(n=0\), \(n<k\), \(n=k\), \(n=k+1\) và các giá trị gần giới hạn kiểu dữ liệu.
8. **Đưa vào phân tích chi phí.** Giữ tham số \(k\) nếu nó thay đổi theo đầu vào; chỉ đơn giản hóa sau khi đã nêu điều kiện.

## 10. Bài tập tự luyện

1. Có 47 phần tử, mỗi nhóm chứa tối đa 8 phần tử. Hãy tính số nhóm đầy đủ, số phần tử còn lại và tổng số nhóm cần dùng.
2. Một vòng lặp bắt đầu từ \(i=0\), tiếp tục khi \(i<n\) và tăng \(i\) thêm 7 sau mỗi lần. Hãy xác định số lần lặp khi \(n=30\), rồi viết công thức tổng quát.
3. Một mảng có 19 phần tử được chia đôi theo cách một nửa có \(\lfloor n/2\rfloor\) phần tử và nửa kia có \(\lceil n/2\rceil\) phần tử. Hãy tính kích thước hai nửa và kiểm tra tổng.
4. Một tệp có \(N\) byte, thiết bị đọc khối \(K\) byte. Hãy giải thích vì sao số lần đọc là \(\lceil N/K\rceil\), kể cả khi khối cuối không đầy.
5. Một nhóm gồm \(n\) tác vụ được chia cho \(p\) bộ xử lý. Hãy nêu điều kiện để số lượt lý tưởng là \(\lceil n/p\rceil\), và giải thích vì sao kết quả này chưa đủ xác định thời gian thực tế.
6. Với \(n=0\), \(k=5\), số nhóm cần dùng là bao nhiêu? Vì sao công thức \(\lceil n/k\rceil\) vẫn hoạt động?
7. Một người dùng công thức \((n+k-1)/k\) để tính số nhóm. Hãy nêu điều kiện để công thức đúng và một rủi ro khi triển khai bằng số nguyên có độ rộng cố định.

Hàm sàn và hàm trần biến các phép chia thực thành số lượng nguyên có ý nghĩa trong thuật toán. Hàm sàn thường đếm phần đầy đủ; hàm trần thường đếm số nhóm hoặc số lượt cần thiết để bao phủ phần còn lại. Khi xác định đúng khoảng chỉ số, điều kiện vòng lặp và trường hợp biên, ta có thể mô tả chính xác cách chia dữ liệu và đưa các biểu thức đó vào phân tích thời gian, bộ nhớ và I/O.


