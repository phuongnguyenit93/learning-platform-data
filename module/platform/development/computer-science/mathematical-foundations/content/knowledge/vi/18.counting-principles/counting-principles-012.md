# Đếm hai cách và chứng minh bằng song ánh

## 1. Chứng minh đẳng thức bằng cách hiểu đối tượng được đếm

Một đẳng thức tổ hợp không nhất thiết phải được chứng minh bằng biến đổi giai thừa. Ta có thể giải thích vì sao hai vế cùng mô tả một số lượng.

Hai phương pháp nền tảng là:

- **Đếm hai cách:** chọn một tập hữu hạn rồi tính số phần tử của chính tập đó bằng hai cách khác nhau.
- **Chứng minh bằng song ánh:** xây dựng một phép tương ứng một-một giữa hai tập hữu hạn để chứng minh chúng có cùng số phần tử.

Trong module nền tảng toán học cho khoa học máy tính, hai phương pháp này kết nối nguyên lý đếm với tập hợp, quan hệ, hàm và lập luận về tính đúng đắn. Chúng cũng giúp phân tích thuật toán: thay vì chỉ nhìn vào một tổng, ta tìm xem tổng ấy đang đếm những lần thực hiện hay những cặp dữ liệu nào.

Ví dụ, đẳng thức

\[
\binom nk=\binom n{n-k}
\]

có thể được giải thích bằng việc lấy phần bù: chọn \(k\) phần tử để giữ lại tương đương với chọn \(n-k\) phần tử để bỏ đi. Lời giải không chỉ xác nhận hai số bằng nhau mà còn đưa ra cách chuyển đổi giữa các lựa chọn.

## 2. Cơ sở logic của phép đếm hai cách

Cho một tập hữu hạn \(\Omega\). Nếu lập luận thứ nhất cho

\[
|\Omega|=F
\]

và lập luận thứ hai cho

\[
|\Omega|=G,
\]

thì \(F=G\).

Điểm quyết định là **hai lập luận phải đếm cùng một tập phương án**, với cùng các điều kiện. Không đủ để nói hai cách đếm “có vẻ tương tự”.

### Quy trình xây dựng chứng minh

1. Định nghĩa rõ một phần tử của \(\Omega\) là gì.
2. Nêu các điều kiện để một phương án được tính là hợp lệ.
3. Đếm \(\Omega\) theo cách thứ nhất, giải thích từng thừa số hoặc số hạng.
4. Đếm lại \(\Omega\) theo cách thứ hai.
5. Kiểm tra mỗi phương án được tính đúng một lần trong mỗi cách.

Nếu cách đếm tách \(\Omega\) thành nhiều trường hợp, các trường hợp phải bao phủ toàn bộ \(\Omega\) và không giao nhau. Nếu một phương án xuất hiện nhiều lần, phải kiểm soát chính xác hệ số đếm lặp.

## 3. Ví dụ mở đầu: chọn một nhóm có trưởng nhóm

Cho tập \(U\) gồm \(n\) người phân biệt, với \(1\le k\le n\). Hãy đếm các cặp

\[
\Omega=\{(S,x):S\subseteq U,\ |S|=k,\ x\in S\}.
\]

Ở đây \(S\) là một nhóm \(k\) người và \(x\) là trưởng nhóm.

### Cách 1: chọn nhóm trước

Có \(\binom nk\) cách chọn \(S\). Với mỗi nhóm, có \(k\) cách chọn trưởng nhóm. Vì vậy:

\[
|\Omega|=k\binom nk.
\]

### Cách 2: chọn trưởng nhóm trước

Có \(n\) cách chọn \(x\). Sau đó chọn \(k-1\) người còn lại trong \(n-1\) người chưa được chọn:

\[
|\Omega|=n\binom{n-1}{k-1}.
\]

Suy ra:

\[
\boxed{k\binom nk=n\binom{n-1}{k-1}.}
\]

Đẳng thức đúng vì mỗi cặp “nhóm, trưởng nhóm” xuất hiện một lần trong cả hai cách. Số hạng \(k\) không phải một yếu tố được nhân vào tùy ý; nó đếm thông tin trưởng nhóm mà một phần tử của \(\Omega\) phải chứa.

**Kiểm tra nhỏ.** Với \(n=5,k=3\):

\[
3\binom53=30=5\binom42.
\]

## 4. Đếm quan hệ theo hai phía

Nhiều bài toán đếm hai cách có dạng chung là đếm một quan hệ

\[
R\subseteq A\times B.
\]

Mỗi phần tử \((a,b)\in R\) là một cặp có quan hệ với nhau. Đặt:

\[
r(a)=|\{b\in B:(a,b)\in R\}|,
\]

\[
c(b)=|\{a\in A:(a,b)\in R\}|.
\]

Đếm theo phần tử thuộc \(A\) hoặc theo phần tử thuộc \(B\) đều cho số cặp trong \(R\):

\[
\boxed{\sum_{a\in A}r(a)=|R|=\sum_{b\in B}c(b).}
\]

### Ví dụ: tổng theo hàng bằng tổng theo cột

Có các sinh viên \(A\), các môn học \(B\), và \((a,b)\in R\) khi sinh viên \(a\) đăng ký môn \(b\).

- Cộng số môn từng sinh viên đăng ký sẽ đếm toàn bộ lượt đăng ký.
- Cộng số sinh viên của từng môn cũng đếm toàn bộ lượt đăng ký.

Vì vậy hai tổng phải bằng nhau. Một sinh viên đăng ký ba môn đóng góp ba cặp khác nhau; đây không phải đếm lặp sai mà chính là đối tượng cần đếm.

Biểu diễn bằng ma trận \(M\), với \(M_{ab}=1\) nếu có đăng ký và bằng 0 nếu không, ta được:

\[
\sum_{a\in A}\sum_{b\in B}M_{ab}
=
\sum_{b\in B}\sum_{a\in A}M_{ab}.
\]

Cách nhìn quan hệ giúp tìm ra đối tượng để đếm: khi đề xuất hiện “tổng số lần tham gia”, “số kết nối” hoặc “số phần tử thuộc một nhóm”, hãy thử đếm các cặp liên thuộc.

## 5. Bổ đề bắt tay: đếm đầu mút của cạnh

Xét một đồ thị vô hướng đơn hữu hạn \(G=(V,E)\). Bậc \(\deg(v)\) là số cạnh kề đỉnh \(v\). Ta muốn chứng minh:

\[
\boxed{\sum_{v\in V}\deg(v)=2|E|.}
\]

Đối tượng được đếm là tập cặp

\[
\Omega=\{(v,e):v\text{ là một đầu mút của cạnh }e\}.
\]

- Đếm theo đỉnh: đỉnh \(v\) tạo \(\deg(v)\) cặp, nên tổng là \(\sum_v\deg(v)\).
- Đếm theo cạnh: mỗi cạnh có đúng hai đầu mút, nên tạo hai cặp, cho tổng \(2|E|\).

Một hệ quả là số đỉnh có bậc lẻ luôn chẵn. Thật vậy, tổng các bậc là số chẵn; các bậc chẵn không ảnh hưởng tính chẵn lẻ, nên tổng các bậc lẻ phải chẵn. Tổng của một số lượng lẻ các số lẻ sẽ lẻ, vì vậy phải có số lượng chẵn các đỉnh bậc lẻ.

Điều quan trọng là ta đếm **cặp đỉnh–cạnh liên thuộc**, không phải chỉ đếm đỉnh hoặc chỉ đếm cạnh. Với đồ thị có khuyên cần quy ước mỗi khuyên đóng góp 2 vào bậc; ở đây giả thiết đồ thị đơn giúp tránh điều chỉnh đó.

## 6. Đẳng thức Vandermonde: chia lựa chọn theo nguồn

Cho hai tập rời nhau \(A,B\), với \(|A|=p\), \(|B|=q\). Đếm các tập con có \(r\) phần tử của \(A\cup B\), với \(0\le r\le p+q\).

### Đếm trực tiếp

Tập hợp chung có \(p+q\) phần tử, nên số lựa chọn là

\[
\binom{p+q}{r}.
\]

### Đếm theo số phần tử lấy từ \(A\)

Nếu lấy \(j\) phần tử từ \(A\), phải lấy \(r-j\) phần tử từ \(B\). Số cách cho trường hợp đó là

\[
\binom pj\binom q{r-j}.
\]

Các trường hợp theo \(j\) không giao nhau và bao phủ mọi lựa chọn. Suy ra:

\[
\boxed{
\binom{p+q}{r}
=
\sum_{j=\max(0,r-q)}^{\min(p,r)}
\binom pj\binom q{r-j}.
}
\]

Có thể viết tổng từ \(j=0\) đến \(r\) nếu quy ước \(\binom ab=0\) khi \(b<0\) hoặc \(b>a\).

### Ví dụ

Chọn một nhóm bốn người từ năm lập trình viên và ba người kiểm thử. Số nhóm là

\[
\begin{aligned}
\binom84
&=\binom51\binom33+
\binom52\binom32+
\binom53\binom31+
\binom54\binom30\\
&=5+30+30+5=70.
\end{aligned}
\]

Chỉ số \(j\) ở đây là số lập trình viên trong nhóm. Không cần nhóm nào cũng có cả hai chuyên môn; nếu đề có điều kiện đó thì phải bỏ các trường hợp không hợp lệ.

Lấy \(p=q=r=n\) và dùng \(\binom n{n-j}=\binom nj\), ta có hệ quả:

\[
\boxed{\sum_{j=0}^{n}\binom nj^2=\binom{2n}{n}.}
\]

Đẳng thức này đếm việc chọn \(n\) phần tử từ hai tập rời nhau cùng có \(n\) phần tử.

## 7. Song ánh là gì và phải chứng minh điều gì?

Cho hai tập hữu hạn \(A,B\). Một hàm \(f:A\to B\) là **song ánh** khi:

- Đơn ánh: \(f(a_1)=f(a_2)\) kéo theo \(a_1=a_2\).
- Toàn ánh: mọi \(b\in B\) đều bằng \(f(a)\) với ít nhất một \(a\in A\).

Khi có song ánh:

\[
\boxed{|A|=|B|.}
\]

Trong thực hành, cách chứng minh rõ ràng thường là xây dựng hàm ngược \(g:B\to A\), rồi kiểm tra

\[
g(f(a))=a\quad\text{với mọi }a\in A,
\]

\[
f(g(b))=b\quad\text{với mọi }b\in B.
\]

Hai đẳng thức xác nhận phép biến đổi bảo toàn toàn bộ thông tin và có thể đảo ngược trên cả hai tập.

### Khung trình bày một chứng minh song ánh

1. Định nghĩa tập nguồn và tập đích.
2. Mô tả cách biến một đối tượng nguồn thành một đối tượng đích.
3. Kiểm tra đối tượng tạo ra thỏa đúng điều kiện của tập đích.
4. Mô tả phép biến đổi ngược.
5. Kiểm tra hai phép biến đổi khôi phục nhau.
6. Kết luận hai tập có cùng số phần tử.

Một vài ví dụ chuyển đổi thành công chưa đủ để chứng minh song ánh cho mọi đối tượng.

## 8. Song ánh giữa tập con và chuỗi bit

Cho \(U=\{1,2,\ldots,n\}\). Gọi \(A\) là tập tất cả tập con của \(U\), và \(B=\{0,1\}^n\) là tập các chuỗi bit độ dài \(n\).

Với \(S\subseteq U\), định nghĩa

\[
f(S)=(b_1,b_2,\ldots,b_n),\qquad
b_i=
\begin{cases}
1,&i\in S,\\
0,&i\notin S.
\end{cases}
\]

Ví dụ, với \(n=5\):

\[
\{1,3,4\}\longleftrightarrow(1,0,1,1,0).
\]

Phép ngược lấy những vị trí mang bit 1:

\[
g(b_1,\ldots,b_n)=\{i:b_i=1\}.
\]

Rõ ràng mã hóa rồi giải mã trả lại đúng tập ban đầu; giải mã rồi mã hóa trả lại đúng chuỗi bit ban đầu. Vì thế đây là song ánh.

Mỗi vị trí bit có hai lựa chọn độc lập, nên:

\[
\boxed{|\mathcal P(U)|=2^n.}
\]

Nếu phân các tập con theo kích thước, ta cũng có:

\[
\boxed{\sum_{k=0}^{n}\binom nk=2^n.}
\]

Đây là ví dụ hai phương pháp phối hợp: song ánh xác định tổng số tập con, còn đếm theo kích thước tạo ra tổng các hệ số tổ hợp.

Trong chương trình, cách biểu diễn một tập con bằng mặt nạ bit chính là sử dụng phép song ánh này. Phép toán trên bit có ý nghĩa tập hợp vì từng vị trí bit gắn với một phần tử đã được xác định trước.

## 9. Song ánh lấy phần bù

Cho \(0\le k\le n\). Xét:

\[
A=\{S\subseteq U:|S|=k\},
\]

\[
B=\{T\subseteq U:|T|=n-k\}.
\]

Định nghĩa \(f(S)=U\setminus S\). Tập phần bù có \(n-k\) phần tử nên \(f\) đưa đối tượng của \(A\) sang đúng \(B\). Hơn nữa:

\[
U\setminus(U\setminus S)=S.
\]

Phép lấy phần bù chính là phép ngược của nó. Do đó:

\[
\boxed{\binom nk=\binom n{n-k}.}
\]

Lưu ý rằng “lấy phần bù” chỉ có nghĩa khi tập nền \(U\) được cố định. Không thể bỏ qua tập nền trong định nghĩa phép biến đổi.

## 10. Song ánh bằng cách bật hoặc tắt một phần tử

Với \(n\ge1\), hãy so sánh:

- \(A\): các tập con của \(U\) có số phần tử chẵn.
- \(B\): các tập con của \(U\) có số phần tử lẻ.

Cố định một phần tử \(u\in U\). Với mỗi tập con \(S\), định nghĩa:

\[
f(S)=
\begin{cases}
S\setminus\{u\},&u\in S,\\
S\cup\{u\},&u\notin S.
\end{cases}
\]

Ta chỉ thay đổi việc \(u\) có thuộc tập hay không. Kích thước thay đổi đúng 1 nên tính chẵn lẻ bị đảo. Áp dụng phép biến đổi hai lần sẽ trả lại \(S\), vì lần thứ hai hoàn tác lần thứ nhất.

Vì vậy, phép biến đổi tạo song ánh giữa \(A\) và \(B\). Tổng số tập con là \(2^n\), nên:

\[
\boxed{|A|=|B|=2^{n-1}\quad(n\ge1).}
\]

Tương đương:

\[
\sum_{\substack{0\le k\le n\\k\text{ chẵn}}}\binom nk
=
\sum_{\substack{0\le k\le n\\k\text{ lẻ}}}\binom nk.
\]

Giả thiết \(n\ge1\) là cần thiết để chọn \(u\). Khi \(n=0\), chỉ có tập rỗng, nên có một tập con chẵn và không có tập con lẻ.

## 11. Song ánh giữa đường đi và tập vị trí

Xét đường đi trên lưới từ \((0,0)\) đến \((p,q)\), chỉ dùng:

- \(R\): đi sang phải một đơn vị.
- \(U\): đi lên một đơn vị.

Mỗi đường đi gồm đúng \(p+q\) bước, trong đó có \(p\) bước \(R\) và \(q\) bước \(U\).

Ta gán cho đường đi tập các vị trí xuất hiện bước \(U\) trong dãy bước. Ví dụ:

\[
RURRUU\longleftrightarrow\{2,5,6\}.
\]

Tập này là một tập con \(q\) phần tử của \(\{1,\ldots,p+q\}\). Ngược lại, từ một tập vị trí như vậy, đặt bước \(U\) ở những vị trí đã chọn và bước \(R\) ở các vị trí còn lại. Hai quá trình khôi phục nhau.

Do đó số đường đi là:

\[
\boxed{\binom{p+q}{q}=\binom{p+q}{p}.}
\]

Ví dụ, từ \((0,0)\) đến \((3,2)\) có \(\binom52=10\) đường đi.

Kết quả giả thiết không có vật cản và không có điều kiện giới hạn vị trí trung gian. Nếu đề yêu cầu tránh một điểm hay không vượt qua một đường biên, tập đường đi hợp lệ đã thay đổi và cần thêm lập luận.

## 12. Khi phép biến đổi mất thông tin

Không phải mọi cách chuyển đổi giữa hai tập đều là song ánh.

### Ví dụ: từ dãy sang tập

Cho \(n\) phần tử phân biệt. Xét các dãy độ dài \(k\) không lặp phần tử và các tập con có \(k\) phần tử.

Phép biến đổi “bỏ thứ tự của dãy” là toàn ánh, nhưng không đơn ánh khi \(k\ge2\):

\[
(a,b,c)\longmapsto\{a,b,c\},
\]

\[
(c,a,b)\longmapsto\{a,b,c\}.
\]

Mỗi tập con có đúng \(k!\) dãy tạo ra nó. Vì mọi đối tượng đích có cùng số tiền ảnh, ta được:

\[
\frac{n!}{(n-k)!}=k!\binom nk.
\]

Suy ra công thức quen thuộc:

\[
\binom nk=\frac{n!}{k!(n-k)!}.
\]

Đây là một phép đếm với số tiền ảnh cố định, không phải song ánh trực tiếp.

### Không thể chia nếu số tiền ảnh thay đổi

Nếu các đối tượng đích có số tiền ảnh khác nhau, không được lấy số phần tử nguồn rồi chia cho một hệ số tùy ý. Chẳng hạn, bỏ nhãn đồ vật trong một phân phối chỉ giữ lại số lượng ở các hộp có thể làm mất thông tin theo những mức khác nhau: bộ tải cân bằng và bộ tải dồn hết vào một hộp có số phân phối cụ thể tương ứng khác nhau.

Trước khi tuyên bố một phép chuyển đổi là song ánh, hãy kiểm tra xem có bước nào như “sắp xếp lại”, “bỏ nhãn”, “chỉ giữ số lượng” hoặc “gộp các trường hợp” làm mất thông tin hay không.

## 13. Ứng dụng vào phân tích một vòng lặp

Xét đoạn mã giả với \(n\ge0\):

```text
for j = 1 to n:
    for i = 1 to j - 1:
        process(i, j)
```

Đối tượng cần đếm là số lần gọi `process`, tương ứng chính xác với các cặp số nguyên

\[
\Omega=\{(i,j):1\le i<j\le n\}.
\]

Đếm theo vòng lặp ngoài, khi \(j\) cố định thì vòng trong chạy \(j-1\) lần:

\[
|\Omega|=\sum_{j=1}^{n}(j-1)=0+1+\cdots+(n-1).
\]

Mặt khác, mỗi cặp \((i,j)\) với \(i<j\) tương ứng duy nhất với tập con hai phần tử \(\{i,j\}\). Phép ngược sắp phần tử nhỏ hơn vào vị trí thứ nhất. Do đó:

\[
|\Omega|=\binom n2=\frac{n(n-1)}2.
\]

Ta có chứng minh tổ hợp cho tổng số học và đồng thời biết chính xác số lần gọi hàm. Nếu mỗi lần `process` có chi phí hằng số và \(n\) tăng, phần công việc này có độ phức tạp \(\Theta(n^2)\).

Đếm số cặp thường dễ hơn cộng từng độ dài vòng lặp. Tuy nhiên, kết luận về thời gian chạy vẫn cần giả thiết về chi phí của công việc bên trong; nếu `process` không có chi phí hằng số, phải tính thêm phần đó.

## 14. Những lỗi lập luận thường gặp

| Lỗi | Vì sao chưa hợp lệ | Cách sửa |
|---|---|---|
| Viết hai công thức rồi nói chúng đếm cùng một thứ | Chưa xác định “một thứ” là đối tượng nào | Định nghĩa tập \(\Omega\) bằng lời hoặc ký hiệu |
| Chia thành các trường hợp có giao nhau | Một phương án có thể bị tính nhiều lần | Dùng một đặc trưng duy nhất để phân loại hoặc xử lý đếm lặp |
| Chỉ đưa ví dụ cho một ánh xạ | Ví dụ không bao phủ mọi đầu vào | Nêu quy tắc tổng quát và chứng minh tính hợp lệ |
| Chứng minh toàn ánh rồi kết luận song ánh | Có thể nhiều nguồn cùng một đích | Chứng minh thêm đơn ánh hoặc xây dựng hàm ngược |
| Phép biến đổi tạo đối tượng sai điều kiện | Chưa có hàm vào tập đích đã khai báo | Kiểm tra kích thước, thứ tự, nhãn và các ràng buộc |
| Chia cho hệ số đếm lặp chưa được chứng minh | Số tiền ảnh có thể thay đổi theo đối tượng | Đếm số tiền ảnh của từng đối tượng đích |
| Bỏ qua trường hợp biên | Có thể không tồn tại phần tử để chọn hoặc đánh dấu | Nêu miền của tham số và xét riêng tập rỗng khi cần |

Một chứng minh tổ hợp tốt phải giải thích được ý nghĩa của từng hệ số, từng chỉ số tổng và từng điều kiện giới hạn của tổng.

## 15. Bài tập có hướng dẫn

### Bài 1 — Pascal bằng đếm hai cách

Chứng minh với \(n\ge1\), \(1\le k\le n\):

\[
\binom nk=\binom{n-1}{k}+\binom{n-1}{k-1}.
\]

**Lời giải.** Cố định một phần tử \(u\) của tập \(n\) phần tử. Đếm các tập con có \(k\) phần tử theo hai trường hợp: không chứa \(u\) hoặc có chứa \(u\). Trường hợp thứ nhất chọn cả \(k\) phần tử từ \(n-1\) phần tử còn lại. Trường hợp thứ hai chọn thêm \(k-1\) phần tử ngoài \(u\). Hai trường hợp không giao nhau và bao phủ toàn bộ lựa chọn. Dùng quy ước \(\binom{n-1}{n}=0\) khi \(k=n\).

### Bài 2 — Một tập con có một phần tử được đánh dấu

Với \(n\ge1\), chứng minh:

\[
\sum_{k=0}^{n}k\binom nk=n2^{n-1}.
\]

**Lời giải.** Đếm các cặp \((S,x)\) với \(S\subseteq U\), \(x\in S\). Theo kích thước \(k\) của \(S\), có \(k\binom nk\) cặp. Nếu chọn \(x\) trước, có \(n\) lựa chọn; mỗi phần tử khác được tùy ý có hoặc không có trong \(S\), tạo \(2^{n-1}\) lựa chọn. Hai cách đếm cho đẳng thức cần chứng minh. Tập rỗng đóng góp 0 vào vế trái.

### Bài 3 — Hai tập con lồng nhau

Cho \(U\) có \(n\) phần tử. Có bao nhiêu cặp có thứ tự \((A,B)\) thỏa \(A\subseteq B\subseteq U\)? Hãy chứng minh:

\[
\sum_{k=0}^{n}\binom nk2^k=3^n.
\]

**Lời giải.** Chọn \(B\) có \(k\) phần tử bằng \(\binom nk\) cách, rồi chọn \(A\subseteq B\) bằng \(2^k\) cách. Đây là vế trái. Mặt khác, mỗi phần tử của \(U\) ở đúng một trong ba trạng thái: thuộc \(A\), thuộc \(B\setminus A\), hoặc không thuộc \(B\). Mã hóa các trạng thái bằng ba ký hiệu tạo song ánh với chuỗi độ dài \(n\) trên bảng chữ cái ba ký hiệu, nên có \(3^n\) cặp.

### Bài 4 — Một phép chuyển đổi chưa phải song ánh

Có người khẳng định: “Mỗi chuỗi bit độ dài \(n\) ánh xạ đến số lượng bit 1, nên có \(n+1\) chuỗi bit.” Sai ở đâu?

**Lời giải.** Phép ánh xạ đến số lượng bit 1 chỉ toàn ánh lên \(\{0,1,\ldots,n\}\), thường không đơn ánh. Với \(n=3\), các chuỗi `001`, `010`, `100` cùng ánh xạ đến 1. Số tiền ảnh của giá trị \(k\) là \(\binom nk\), thay đổi theo \(k\). Có \(n+1\) giá trị số lượng nhưng có \(2^n\) chuỗi bit.

### Bài 5 — Tổng bậc hai phía của đồ thị hai phía

Một đồ thị hai phía có tập đỉnh trái \(L\), tập đỉnh phải \(R\), và mọi cạnh nối một đỉnh trái với một đỉnh phải. Chứng minh:

\[
\sum_{u\in L}\deg(u)=|E|=\sum_{v\in R}\deg(v).
\]

**Lời giải.** Mỗi cạnh có đúng một đầu mút trong \(L\), nên được tính đúng một lần trong tổng bậc phía trái. Tương tự, cạnh được tính đúng một lần trong tổng bậc phía phải. Tổng bậc của cả hai phía mới bằng \(2|E|\).

Khi gặp một đẳng thức đếm, hãy tìm đối tượng đứng sau nó. Nếu hai vế mô tả hai góc nhìn của cùng một tập, dùng đếm hai cách. Nếu hai vế mô tả hai loại đối tượng khác nhau, thử xây dựng một phép chuyển đổi có thể đảo ngược. Cả hai đều biến công thức thành một lập luận có thể kiểm tra từng bước.