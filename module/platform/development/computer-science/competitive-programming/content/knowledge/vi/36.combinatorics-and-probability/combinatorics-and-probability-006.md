# Sử dụng số Catalan, số Stirling và truy hồi khi phù hợp

## 1. Nhận diện cấu trúc đếm trước khi chọn một dãy số

Ba câu hỏi đều nói về “chia” hoặc “ghép” nhưng đếm những đối tượng khác nhau:

- Có bao nhiêu dãy ngoặc đúng gồm n cặp ngoặc?
- Có bao nhiêu cách chia n phần tử phân biệt thành k nhóm không rỗng, không gắn nhãn?
- Có bao nhiêu hoán vị của n phần tử có đúng k chu trình?

Câu thứ nhất dẫn tới số Catalan. Câu thứ hai dùng số Stirling loại hai. Câu thứ ba dùng số Stirling loại một không dấu.

Không chọn dãy chỉ từ vài giá trị đầu hoặc những từ như “nhóm”, “cây”, “ngoặc”. Trước hết cần xác định:

1. Các phần tử có phân biệt không?
2. Các nhóm có nhãn hoặc có thứ tự không?
3. Thứ tự bên trong nhóm có quan trọng không?
4. Nhóm rỗng có được phép không?
5. Có điều kiện thứ tự cục bộ như ngoặc không bao giờ thiếu ngoặc mở không?
6. Kích thước n đang đếm phần tử, cặp, cạnh hay nút?

Trong lập trình thi đấu, nhận diện đúng cấu trúc giúp chọn công thức và cận thời gian. Truy hồi còn cho một cách tính đúng theo modulo hợp số khi các công thức có phép chia không dùng trực tiếp được.

Bài này xây dựng các dãy từ phép phân hoạch tập nghiệm thành những trường hợp rời nhau, rồi so sánh cách tính bằng truy hồi, công thức và các bảng tiền xử lý.

## 2. Hợp đồng đếm và các đối tượng rỗng

Các đối số n,k trong phần toán học là số nguyên không âm, trừ những chỗ quy ước ngoài miền được nêu rõ.

Các số đếm là số nguyên chính xác trước khi lấy modulo. Một chương trình có thể chỉ giữ phần dư, nhưng truy hồi phải đúng cho các đối tượng gốc.

### 2.1. Ba giá trị cơ sở cùng bằng 1 nhưng ý nghĩa khác nhau

\[
C_0=1
\]

đếm một dãy ngoặc rỗng, hoặc một cây rỗng trong mô hình Catalan tương ứng.

\[
S(0,0)=1
\]

đếm đúng một phân hoạch của tập rỗng thành không nhóm: phân hoạch rỗng.

\[
c(0,0)=1
\]

đếm một hoán vị rỗng có không chu trình.

Không có lựa chọn vẫn có thể tạo **một đối tượng rỗng hợp lệ**, khác với không có nghiệm.

### 2.2. Các trạng thái bất khả thi

Với n>0:

\[
S(n,0)=c(n,0)=0.
\]

Không thể chia một tập không rỗng thành 0 nhóm không rỗng, hoặc tạo một hoán vị không rỗng có 0 chu trình.

Với k>n:

\[
S(n,k)=c(n,k)=0.
\]

Trong chương trình, k âm cũng trả 0 cho các truy vấn này. Cần xử lý trước khi dùng k làm chỉ số mảng.

### 2.3. Phần dư 0 không có nghĩa không có đối tượng

Modulo m có thể làm một số đếm dương thành 0.

Ví dụ:

\[
C_3=5\equiv0\pmod5.
\]

Vì vậy, không dùng một ô DP bằng 0 modulo m để kết luận trạng thái không thể xảy ra nếu bài còn cần kiểm tồn tại hoặc khôi phục một nghiệm.

Nếu bài hỏi cả tồn tại và số lượng modulo, có thể cần một cờ riêng hoặc một lập luận tính khả thi độc lập.

## 3. Số Catalan từ dãy ngoặc đúng

Một dãy ngoặc đúng gồm n dấu mở và n dấu đóng thỏa:

- Trong mọi tiền tố, số dấu mở không nhỏ hơn số dấu đóng.
- Trong toàn dãy, hai số lượng bằng nhau.

Ví dụ với n=3, năm dãy là:

~~~text
((()))
(()())
(())()
()(())
()()()
~~~

Gọi C_n là số dãy ngoặc đúng gồm n cặp.

Một dãy không rỗng có thể phân tích duy nhất thành:

~~~text
( A ) B
~~~

trong đó dấu đóng được chọn là dấu khớp với dấu mở đầu tiên, A và B đều là dãy ngoặc đúng.

Nếu A có i cặp, B có n-1-i cặp. Vì dấu mở đầu và dấu đóng khớp với nó đã dùng một cặp:

\[
i+(n-1-i)+1=n.
\]

Với i cố định:

- Chọn A có C_i cách.
- Chọn B có C_{n-1-i} cách.
- Hai lựa chọn độc lập.

Do đó:

\[
\boxed{
C_0=1,\qquad
C_n=\sum_{i=0}^{n-1}C_iC_{n-1-i}\quad(n\ge1)
}.
\]

### 3.1. Vì sao không đếm trùng?

Dấu đóng khớp với dấu mở đầu tiên được xác định duy nhất bởi dãy. Nó chia dãy thành đúng một cặp (A,B) và một giá trị i.

Hai i khác nhau cho vị trí dấu đóng khác nhau. Hai cặp A,B khác nhau cho dãy khác nhau.

Ngược lại, ghép bất kỳ hai dãy đúng A,B theo dạng (A)B đều tạo một dãy đúng. Truy hồi vì thế có cả tính đầy đủ và tính duy nhất.

Không chỉ cần “một cách tách có vẻ hợp lý”. Nếu một đối tượng có thể được tách theo nhiều cách, cùng một truy hồi có thể đếm trùng.

### 3.2. Các giá trị đầu

| n | 0 | 1 | 2 | 3 | 4 | 5 | 6 |
|---|---:|---:|---:|---:|---:|---:|---:|
| C_n | 1 | 1 | 2 | 5 | 14 | 42 | 132 |

Ví dụ:

\[
C_3=C_0C_2+C_1C_1+C_2C_0=2+1+2=5.
\]

C_n đếm n **cặp**, nên độ dài chuỗi ngoặc là 2n. Nếu đề cho độ dài L:

- L lẻ: không có dãy ngoặc đúng.
- L chẵn: chỉ số Catalan là L/2.

Không dùng C_L cho một dãy có L ký tự chỉ vì cùng tên biến n trong một ví dụ khác.

## 4. Những mô hình Catalan và điều kiện của chúng

### 4.1. Cây nhị phân có phân biệt trái và phải

Xét cây nhị phân có n nút thật:

- Mỗi nút có một vị trí con trái và một vị trí con phải.
- Mỗi vị trí có thể rỗng.
- Cấu trúc trái/phải được phân biệt.
- Các nút không mang một phép gán nhãn tự do cần đếm thêm.

Chọn gốc dùng một nút. Nếu cây trái có i nút thì cây phải có n-1-i nút, cho cùng truy hồi Catalan.

Với n=2, có hai cây: nút con ở bên trái hoặc bên phải. Nếu đề xem hai cây đó như nhau khi lật gương, không được dùng ngay C_2=2.

Nếu n nhãn phân biệt được gán tùy ý vào các nút của một hình dạng, có thêm n! phép gán. Nhưng nếu đó là cây tìm kiếm nhị phân trên một tập khóa có thứ tự cố định, một hình dạng xác định cách gán khóa theo thứ tự inorder, nên không nhân n! một lần nữa.

### 4.2. Cây nhị phân đầy đủ

Một cây nhị phân đầy đủ có mỗi nút trong đúng hai con, vẫn phân biệt trái/phải.

Nếu có n nút trong, nó có n+1 lá và 2n+1 nút tổng cộng. Số hình dạng là C_n.

Vì vậy:

- Cho n nút trong: dùng C_n.
- Cho L lá: dùng C_{L-1} khi L≥1.
- Cho T nút tổng cộng: cần T lẻ, dùng \(C_{(T-1)/2}\).

Định nghĩa cây và đại lượng kích thước quyết định chỉ số. Không đổi từ “nút trong” sang “tổng nút” mà giữ nguyên n.

### 4.3. Đặt ngoặc cho một phép kết hợp hai ngôi

Có k toán hạng theo thứ tự cố định, muốn đặt ngoặc đầy đủ để mọi phép toán ghép đúng hai khối.

Với k≥1, số cách là:

\[
\boxed{C_{k-1}}.
\]

Ví dụ bốn toán hạng a,b,c,d có năm cách:

~~~text
((ab)c)d
(a(bc))d
(ab)(cd)
a((bc)d)
a(b(cd))
~~~

Thứ tự a,b,c,d không bị hoán đổi. Nếu đề còn cho hoán vị toán hạng, đó là một lựa chọn bổ sung phải được chứng minh riêng.

Số cách bằng Catalan ngay cả khi phép toán thực tế có tính kết hợp và mọi cách đặt ngoặc cho cùng một giá trị. Đang đếm biểu thức có cấu trúc khác nhau, không đếm các giá trị tính ra khác nhau.

### 4.4. Đường đi không vượt đường chéo

Đi từ (0,0) tới (n,n) bằng các bước phải và lên, với mọi tiền tố số bước lên không vượt số bước phải.

Đổi bước phải thành dấu mở, bước lên thành dấu đóng. Điều kiện đường đi trở thành điều kiện ngoặc đúng, nên có C_n đường.

Nếu bỏ điều kiện không vượt đường chéo, số đường là:

\[
\binom{2n}{n},
\]

lớn hơn Catalan khi n≥1 trừ một vài biên.

Điều kiện tiền tố, không chỉ tổng số hai loại bước, tạo ra Catalan.

### 4.5. Ghép cặp không giao nhau

Cho 2n điểm theo thứ tự cố định trên một đường tròn. Ghép chúng thành n cặp bằng các dây không cắt nhau trong lòng đường tròn.

Chọn điểm đầu làm mốc. Cặp của nó chia những điểm còn lại thành hai miền có số điểm chẵn. Ghép độc lập hai miền tạo lại truy hồi Catalan.

Điểm được phân biệt bởi vị trí, còn các dây không có nhãn. Nếu cho phép dây giao nhau, số ghép cặp là:

\[
(2n-1)!!,
\]

không phải C_n.

### 4.6. Chia tam giác một đa giác lồi

Số cách chia một đa giác lồi có k≥3 đỉnh thành tam giác bằng các đường chéo không cắt nhau là:

\[
\boxed{C_{k-2}}.
\]

Chọn một cạnh gốc; tam giác chứa cạnh đó tách phần còn lại thành hai đa giác nhỏ, tạo truy hồi.

Nếu đa giác không lồi, một số đường chéo có thể nằm ngoài đa giác. Không áp công thức chỉ theo số đỉnh khi hình học của đề không đáp ứng giả thiết.

Các mô hình trên cùng dẫn tới Catalan vì có một phép tách duy nhất thành hai cấu trúc có thứ tự. Sự giống nhau đến từ phép tách, không phải chỉ từ việc vài đáp án đầu trùng 1,2,5.


## 5. Tính Catalan: truy hồi hay công thức đóng?

### 5.1. Quy hoạch động theo phép tách

Với modulus m dương:

~~~cpp
std::vector<long long> catalan(maximumN + 1, 0);
catalan[0] = 1 % mod;

for (int n = 1; n <= maximumN; ++n) {
    for (int left = 0; left < n; ++left) {
        long long term =
            catalan[left] * catalan[n - 1 - left] % mod;

        catalan[n] = (catalan[n] + term) % mod;
    }
}
~~~

Đoạn này cần cận modulus để phép nhân hai phần dư vừa long long, chẳng hạn m≤\(10^9\) như chương trình đầy đủ.

Số số hạng được cộng tới N là:

\[
1+2+\cdots+N=\frac{N(N+1)}2.
\]

Vì vậy:

\[
\boxed{O(N^2)\text{ thời gian},\quad O(N)\text{ bộ nhớ}}.
\]

Truy hồi chỉ có cộng và nhân nên dùng được với **mọi modulus dương**, không yêu cầu nguyên tố và không cần nghịch đảo.

Với m=1, giá trị cơ sở 1%mod bằng 0; mọi kết quả được trả là 0, đúng theo đại diện chuẩn modulo 1.

### 5.2. Công thức tổ hợp

Catalan còn có công thức:

\[
\boxed{
C_n=\frac1{n+1}\binom{2n}{n}
}
\]

trong số hữu tỉ, với kết quả cuối là số nguyên.

Một dạng không có phép chia ở bước cuối là:

\[
\boxed{
C_n=\binom{2n}{n}-\binom{2n}{n+1}
}.
\]

Với n=0, dùng \(\binom01=0\), công thức cho C0=1.

Hai biểu thức tương đương vì:

\[
\binom{2n}{n+1}
=
\binom{2n}{n}\frac n{n+1}.
\]

Đây là đẳng thức số nguyên/rational trước modulo. Khi đưa vào chương trình modulo, cách tính từng phần phải hợp lệ.

### 5.3. Lý do công thức hiệu: phản xạ đường đi sai

Có \(\binom{2n}{n}\) dãy gồm n bước phải và n bước lên.

Một dãy sai có một tiền tố đầu tiên mà số bước lên vượt số bước phải một đơn vị. Đổi chỗ hai loại bước trong tiền tố đó:

- Dãy mới có n+1 bước phải.
- Có n-1 bước lên.

Phép đổi có một nghịch đảo: trên dãy mới, lấy tiền tố đầu tiên mà bước phải vượt bước lên một đơn vị rồi phản xạ lại.

Số dãy sai vì vậy là:

\[
\binom{2n}{n+1}.
\]

Lấy tổng trừ sai được số đường không vượt đường chéo, tức Catalan.

Với n=0 không có dãy sai; xử lý bằng quy ước tổ hợp ngoài miền như trên.

### 5.4. Điều kiện dùng factorial và inverse factorial

Nếu p nguyên tố và muốn tính mọi C_n tới N bằng bảng factorial chuẩn, cần các tổ hợp tới **hàng 2N**.

Một điều kiện đủ đơn giản là:

\[
\boxed{2N<p}.
\]

Khi đó mọi factorial tới 2N khả nghịch modulo p và:

\[
C_n
\equiv
fact[2n]\,invFact[n]^2\,(n+1)^{-1}
\pmod p.
\]

Hoặc tính hiệu hai tổ hợp để không lấy thêm inverse của n+1.

Đừng chỉ kiểm N<p. Với p=7,N=4, N<p nhưng 2N=8≥p; bảng factorial tới 8 đã có các ô bằng 0 modulo 7.

Nếu 2N đạt p, Catalan vẫn có giá trị modulo p. Phương pháp bảng factorial tiêu chuẩn mới là phần không đáp ứng miền đó. Có thể cần cách tính tổ hợp khác hoặc quay về truy hồi theo giới hạn.

### 5.5. Hiệu hai tổ hợp không tự giải vấn đề factorial bằng 0

Công thức:

\[
C_n=\binom{2n}{n}-\binom{2n}{n+1}
\]

không chia trực tiếp trong bước cuối, nên đúng theo modulo m bất kỳ nếu hai tổ hợp đã được tính đúng.

Nhưng tính hai tổ hợp bằng factorial/inverse factorial chưa chắc hợp lệ với m hợp số hoặc 2n≥p. Chuyển từ công thức chia sang công thức hiệu chỉ loại một phép chia cuối, không sửa các phép chia nằm bên trong phương pháp tính tổ hợp.

Với N nhỏ, có thể tính các hàng tổ hợp bằng Pascal theo modulo bất kỳ. Với N lớn, chọn một phương pháp khác theo modulus và số truy vấn.

### 5.6. Truy hồi giữa hai số Catalan liên tiếp

Từ công thức đóng:

\[
\boxed{
(n+2)C_{n+1}=2(2n+1)C_n
}.
\]

Trên số nguyên chính xác, vế phải chia hết cho n+2. Nhưng sau khi chỉ giữ C_n modulo m, không được dùng phép chia nguyên của các phần dư.

Muốn nhân với \((n+2)^{-1}\) modulo m, cần:

\[
\gcd(n+2,m)=1.
\]

Ví dụ modulo 8, từ C0=1 cần tính C1 qua \(2C_1=2\). Số 2 không khả nghịch modulo 8; phương trình đồng dư này không xác định duy nhất C1.

Truy hồi tích chập ở mục 5.1 tránh điều kiện nghịch đảo đó. Nó chậm hơn về số phép toán nhưng có hợp đồng modulo rộng hơn.

## 6. Số Stirling loại hai: chia tập thành các khối không nhãn

Ký hiệu:

\[
S(n,k)
\quad\text{hoặc}\quad
\left\{\begin{matrix}n\\k\end{matrix}\right\}
\]

là số cách chia một tập n phần tử **phân biệt** thành đúng k khối:

- Không rỗng.
- Không có nhãn.
- Thứ tự trong khối không quan trọng.
- Thứ tự giữa các khối không quan trọng.

Với tập {1,2,3}:

\[
S(3,2)=3.
\]

Ba phân hoạch là:

~~~text
{1} | {2,3}
{2} | {1,3}
{3} | {1,2}
~~~

Các cách viết `{1,2} | {3}` và `{3} | {2,1}` là cùng một phân hoạch.

### 6.1. Truy hồi bằng vị trí của phần tử n

Xét phần tử có nhãn n.

**Trường hợp 1: n đứng một mình.**

Bỏ khối {n}, còn phân hoạch n-1 phần tử thành k-1 khối:

\[
S(n-1,k-1)
\]

cách.

**Trường hợp 2: n ở trong một khối có phần tử khác.**

Bỏ n khỏi khối của nó, còn đúng k khối không rỗng. Có:

\[
S(n-1,k)
\]

phân hoạch còn lại và k khối để đưa n vào.

Đóng góp:

\[
kS(n-1,k).
\]

Hai trường hợp rời nhau và bao phủ tất cả, nên:

\[
\boxed{
S(n,k)=S(n-1,k-1)+kS(n-1,k)
}.
\]

Cơ sở:

\[
S(0,0)=1,\qquad
S(n,0)=0\ (n>0),\qquad
S(0,k)=0\ (k>0).
\]

### 6.2. Khối không nhãn nhưng vẫn có k lựa chọn để thêm n

“Không nhãn” nghĩa là đổi thứ tự viết các khối không tạo một phân hoạch mới.

Trong một phân hoạch cụ thể, k khối vẫn là k tập con khác nhau. Đưa n vào khối chứa 1 khác đưa n vào một khối chứa 2, nếu chúng là hai khối khác.

Vì vậy hệ số k không gắn nhãn cho các khối. Nó đếm lựa chọn một khối hiện hữu để nhận phần tử mới.

Ngược lại, việc tạo một khối {n} mới không có thêm k vị trí chèn giữa các khối, vì thứ tự khối không được tính.

### 6.3. Một phần bảng

| n \ k | 0 | 1 | 2 | 3 | 4 | 5 |
|---|---:|---:|---:|---:|---:|---:|
| 0 | 1 | 0 | 0 | 0 | 0 | 0 |
| 1 | 0 | 1 | 0 | 0 | 0 | 0 |
| 2 | 0 | 1 | 1 | 0 | 0 | 0 |
| 3 | 0 | 1 | 3 | 1 | 0 | 0 |
| 4 | 0 | 1 | 7 | 6 | 1 | 0 |
| 5 | 0 | 1 | 15 | 25 | 10 | 1 |

Ví dụ:

\[
S(4,2)=S(3,1)+2S(3,2)=1+6=7.
\]

Với n≥1:

\[
S(n,1)=S(n,n)=1.
\]

Với n≥2:

\[
S(n,2)=2^{n-1}-1.
\]

Công thức cuối có thể chứng minh bằng cách chọn tập con chứa phần tử 1 làm một khối, còn khối kia là phần bù không rỗng. Nó cũng là một ca kiểm tốt cho truy hồi.

## 7. Nhóm có nhãn, hàm toàn ánh và số Bell

### 7.1. Chia vào đúng k hộp có nhãn, không hộp rỗng

Sau khi chia tập n phần tử thành k khối không nhãn, gán các khối cho k hộp có nhãn. Có k! phép gán.

Vì vậy:

\[
\boxed{\text{số cách}=k!\,S(n,k)}.
\]

Tương đương, đây là số hàm toàn ánh từ tập n phần tử tới tập k phần tử: mỗi nhãn hộp phải được sử dụng ít nhất một lần.

Với n=4,k=2:

\[
2!\,S(4,2)=2\cdot7=14.
\]

Đếm mọi cách gán vào hai hộp là \(2^4=16\). Loại hai trường hợp một hộp nhận cả bốn phần tử, còn 14, khớp công thức.

### 7.2. Cho phép hộp rỗng là một mục tiêu khác

Nếu k hộp có nhãn, mỗi phần tử chọn độc lập một hộp và cho phép hộp rỗng:

\[
\boxed{k^n}.
\]

Không dùng S(n,k), vì S chỉ xét các khối không rỗng và không nhãn.

Với n=0,k>0, có một hàm rỗng tới k hộp, nhưng không phải toàn ánh. Vì thế:

- Cho phép hộp rỗng: 1 cách.
- Bắt mọi hộp được dùng: 0 cách.

Với n=k=0, có một hàm rỗng, và nó toàn ánh theo định nghĩa không có phần tử đích nào bị thiếu. Công thức \(0!S(0,0)=1\) giữ đúng biên này.

### 7.3. Số Bell: không ấn định số khối

Đặt B_n là số phân hoạch một tập n phần tử thành số khối bất kỳ:

\[
\boxed{B_n=\sum_{k=0}^{n}S(n,k)}.
\]

Các giá trị đầu:

~~~text
B0=1, B1=1, B2=2, B3=5, B4=15, B5=52, B6=203
~~~

Catalan và Bell cùng bắt đầu bằng 1,1,2,5 nhưng khác ngay ở n=4:

\[
C_4=14,\qquad B_4=15.
\]

Khớp vài số đầu không chứng minh đã nhận diện đúng dãy.

Một truy hồi Bell khác được suy bằng cách chọn khối chứa phần tử 1:

\[
B_{n+1}=\sum_{i=0}^{n}\binom ni B_{n-i}.
\]

Chọn i phần tử trong n phần tử còn lại để cùng khối với phần tử 1, rồi phân hoạch phần còn lại. Truy hồi này cần các hệ số tổ hợp; nếu đã có bảng S, cộng theo hàng thường đơn giản hơn.

### 7.4. Bao hàm–loại trừ cho toàn ánh

Có thể đếm toàn ánh bằng cách loại các hộp không được dùng:

\[
\boxed{
k!S(n,k)
=
\sum_{j=0}^{k}
(-1)^{k-j}\binom kj j^n
}.
\]

Đẳng thức này đúng trong số nguyên, với quy ước lũy thừa bậc 0 của bài toán hàm rỗng.

Nếu muốn suy S(n,k) theo modulo bằng cách chia k!, cần k! khả nghịch. Khi modulus hợp số hoặc k đạt một nguyên tố chia modulus, phép chia đó có thể không dùng được.

Truy hồi Stirling chỉ có cộng và nhân với k, nên không cần nghịch đảo và vẫn dùng được theo mọi modulus dương trong cận số học phù hợp.

Với một vài truy vấn k nhỏ và n rất lớn, công thức bao hàm–loại trừ có thể hữu ích để tính toàn ánh bằng lũy thừa nhanh. Với nhiều n,k nhỏ, bảng truy hồi thường thuận tiện hơn. Cần tính cả chi phí hệ số tổ hợp và lũy thừa của mỗi số hạng.


## 8. Số Stirling loại một không dấu: hoán vị theo số chu trình

Ký hiệu:

\[
c(n,k)
\quad\text{hoặc}\quad
\left[\begin{matrix}n\\k\end{matrix}\right]
\]

là số hoán vị của n phần tử phân biệt có đúng k chu trình rời nhau.

Một chu trình không có điểm bắt đầu cố định:

~~~text
(1 2 3), (2 3 1), (3 1 2)
~~~

là cùng một chu trình, vì đều mô tả 1→2→3→1.

Nhưng:

~~~text
(1 3 2)
~~~

là một chu trình khác, vì chiều chuyển của các phần tử đã đổi.

Thứ tự viết các chu trình rời nhau không làm đổi hoán vị. Ví dụ (1 2)(3) và (3)(2 1) là cùng một hoán vị.

### 8.1. Truy hồi bằng cách chèn phần tử n

Xét phần tử mới n.

**Trường hợp 1: n tạo chu trình riêng.**

Bỏ chu trình (n), còn một hoán vị của n-1 phần tử có k-1 chu trình:

\[
c(n-1,k-1)
\]

cách.

**Trường hợp 2: n nằm trong một chu trình dài ít nhất hai.**

Bỏ n khỏi chu trình của nó và nối phần tử trước n tới phần tử sau n. Còn một hoán vị của n-1 phần tử có k chu trình.

Để phục hồi, chọn một trong n-1 phần tử hiện hữu rồi chèn n ngay sau nó trong chu trình. Có đúng n-1 lựa chọn, không phụ thuộc số chu trình.

Do đó:

\[
\boxed{
c(n,k)=c(n-1,k-1)+(n-1)c(n-1,k)
}.
\]

Cơ sở:

\[
c(0,0)=1,\qquad
c(n,0)=0\ (n>0),\qquad
c(0,k)=0\ (k>0).
\]

### 8.2. Vì sao hệ số là n-1, không phải k?

Chọn một chu trình chưa xác định được nơi chèn n. Chu trình có độ dài t có t vị trí chèn, tương ứng chèn sau từng phần tử của nó.

Cộng số vị trí chèn của mọi chu trình:

\[
t_1+\cdots+t_k=n-1.
\]

Vì vậy hệ số phải là n-1.

Ở Stirling loại hai, thêm phần tử vào một khối không có thứ tự bên trong nên chỉ cần chọn khối, có k lựa chọn. Hai hệ số khác nhau phản ánh hai cấu trúc khác nhau.

### 8.3. Một phần bảng

| n \ k | 0 | 1 | 2 | 3 | 4 | 5 |
|---|---:|---:|---:|---:|---:|---:|
| 0 | 1 | 0 | 0 | 0 | 0 | 0 |
| 1 | 0 | 1 | 0 | 0 | 0 | 0 |
| 2 | 0 | 1 | 1 | 0 | 0 | 0 |
| 3 | 0 | 2 | 3 | 1 | 0 | 0 |
| 4 | 0 | 6 | 11 | 6 | 1 | 0 |
| 5 | 0 | 24 | 50 | 35 | 10 | 1 |

Ví dụ:

\[
c(4,2)=c(3,1)+3c(3,2)=2+9=11.
\]

Với n≥1:

\[
c(n,1)=(n-1)!,
\]

vì có (n-1)! chu trình qua toàn bộ n phần tử khi cố định một phần tử làm điểm viết đầu.

Ngoài ra:

\[
c(n,n)=1,
\]

ứng với hoán vị đồng nhất có mọi phần tử là một chu trình riêng.

Tổng một hàng là:

\[
\boxed{
\sum_{k=0}^{n}c(n,k)=n!
}.
\]

Mọi hoán vị có đúng một số chu trình nên được tính vào đúng một ô.

### 8.4. Số Stirling loại một có dấu

Một quy ước khác là:

\[
s(n,k)=(-1)^{n-k}c(n,k).
\]

Khi đó:

\[
s(n,k)=s(n-1,k-1)-(n-1)s(n-1,k).
\]

Đề có thể dùng ký hiệu s, S hoặc “Stirling number” theo quy ước riêng. Phải đọc định nghĩa, không chỉ dựa vào chữ hoa/chữ thường.

Chương trình trong bài dùng **c không dấu** để đếm hoán vị. Nếu cần dạng có dấu modulo m, đổi dấu khi n-k lẻ và chuẩn hóa về [0,m-1].

## 9. Nhìn hai loại Stirling qua thứ tự trong khối

Cùng chia n phần tử thành k nhóm nhưng cấu trúc bên trong khác nhau:

| Đối tượng | Thứ tự giữa các nhóm | Cấu trúc bên trong | Số đếm |
|---|---|---|---|
| Phân hoạch tập | Không quan trọng | Không có thứ tự | S(n,k) |
| Phân hoạch rồi gán cho k hộp có nhãn | Có nhãn | Không có thứ tự | k!S(n,k) |
| Hoán vị với k chu trình | Thứ tự viết chu trình không quan trọng | Thứ tự vòng, quay vòng là như nhau | c(n,k) |

Ví dụ n=3,k=1:

- Một khối tập hợp {1,2,3}: S(3,1)=1.
- Một chu trình: (1 2 3) hoặc (1 3 2), nên c(3,1)=2.
- Nếu thay chu trình bằng một danh sách tuyến tính chứa ba phần tử, có 3!=6 thứ tự.

Danh sách tuyến tính không phải chu trình: đổi điểm bắt đầu trong một danh sách thường tạo đối tượng mới, còn quay vòng cách viết một chu trình thì không.

### 9.1. Tại sao c và S đôi khi có cùng ô?

\[
S(3,2)=c(3,2)=3.
\]

Nhưng:

\[
S(4,2)=7,\qquad c(4,2)=11.
\]

Sự bằng nhau ở một vài trường hợp không cho phép thay hai dãy cho nhau.

Truy hồi là một cách kiểm mô hình: khi thêm phần tử mới, có k lựa chọn khối hay n-1 lựa chọn chèn vào chu trình? Câu trả lời cần đến từ cấu trúc của đề.

### 9.2. Khi các khối có thêm ràng buộc

S(n,k) không tự áp dụng nếu đề yêu cầu:

- Mọi khối có cùng kích thước.
- Mỗi khối có ít nhất hai phần tử.
- Một số cặp phần tử phải ở cùng hoặc khác khối.
- Mọi khối phải liên tiếp trong một thứ tự đã cho.
- Các phần tử không phân biệt.

Ví dụ chia một dãy n phần tử thành k đoạn liên tiếp không rỗng chỉ cần chọn k-1 chỗ cắt trong n-1 khoảng:

\[
\binom{n-1}{k-1}.
\]

Đó không phải S(n,k), vì một khối của phân hoạch tập có thể chứa các vị trí không liên tiếp.

## 10. Những đẳng thức cho thấy vai trò của Stirling

### 10.1. Nhóm các hàm theo số nhãn thật sự được dùng

Cho x nhãn và n phần tử phân biệt. Có \(x^n\) cách gán một nhãn cho mỗi phần tử.

Nếu một cách gán dùng đúng k nhãn:

1. Các phần tử có cùng nhãn tạo một phân hoạch thành k khối không rỗng: S(n,k) cách.
2. Gán k nhãn khác nhau cho các khối: \(x(x-1)\cdots(x-k+1)\) cách.

Do đó:

\[
\boxed{
x^n
=
\sum_{k=0}^{n}
S(n,k)x^{\underline{k}}
},
\]

với:

\[
x^{\underline{k}}=x(x-1)\cdots(x-k+1),
\qquad x^{\underline0}=1.
\]

Với x nguyên không âm nhỏ hơn k, tích rơi có một thừa số 0, đúng với việc không đủ nhãn khác nhau.

Ví dụ n=3:

\[
x^3=x^{\underline3}+3x^{\underline2}+x.
\]

Đây là công thức đếm được phân nhóm theo **số nhãn đã dùng**, không phải tổng thêm một điều kiện toàn ánh vào mọi hàm.

### 10.2. Hệ số của tích tăng và tích giảm

Stirling loại một không dấu cho:

\[
\boxed{
x(x+1)\cdots(x+n-1)
=
\sum_{k=0}^{n}c(n,k)x^k
}.
\]

Nhân đa thức của n-1 với x+n-1:

- Phần nhân x lấy hệ số c(n-1,k-1).
- Phần nhân n-1 lấy (n-1)c(n-1,k).

Đó chính là truy hồi đã chứng minh bằng chu trình.

Với dạng có dấu:

\[
x(x-1)\cdots(x-n+1)
=
\sum_{k=0}^{n}s(n,k)x^k.
\]

Hai họ Stirling vì thế liên hệ các lũy thừa thông thường với tích rơi. Các đẳng thức đa thức dùng cộng/nhân, nên vẫn đúng sau khi lấy modulo.

Chúng hữu ích khi một bài cần đổi cách biểu diễn một biểu thức hoặc tính một tổng có trọng số. Không bắt buộc dựng mọi bảng nếu đề chỉ hỏi một giá trị nhỏ có công thức trực tiếp.

## 11. Cài Stirling bằng bảng hai chiều hoặc một hàng

Nếu cần mọi S(n,k),c(n,k) tới N:

- Thời gian O(N²) theo hai truy hồi.
- Bộ nhớ O(N²) cho mỗi bảng đầy đủ.

Nếu chỉ cần một hàng hoặc có thể xử lý các truy vấn offline theo n, dùng O(N) bộ nhớ.

### 11.1. Cập nhật một hàng theo k giảm

Giữ row[k] là hàng n-1 trước khi chuyển sang hàng n:

~~~cpp
for (int n = 1; n <= maximumN; ++n) {
    for (int k = n; k >= 1; --k) {
        row[k] = (
            row[k - 1] + 1LL * k * row[k]
        ) % mod;
    }

    row[0] = 0;
}
~~~

Đây là Stirling loại hai. Với loại một không dấu, thay hệ số k bằng n-1.

Duyệt k giảm để:

- row[k] ở vế phải vẫn là ô hàng cũ.
- row[k-1] ở vế phải chưa bị cập nhật sang hàng mới.

Duyệt k tăng sẽ dùng row[k-1] mới, không còn là truy hồi đã chứng minh.

### 11.2. Phải xóa ô k=0 sau mỗi hàng dương

Ban đầu row[0]=1 cho hàng 0. Với n>0, ô k=0 phải là 0.

Nếu quên bước đó, một “phân hoạch n phần tử thành 0 khối” giả sẽ tiếp tục góp vào cột k=1 ở các hàng sau.

Thử n=1,2 và k=0,1 để phát hiện lỗi trước khi nhìn các ô lớn.

### 11.3. Chỉ cần k tới K

Nếu mọi truy vấn có k≤K, có thể chỉ giữ K+1 ô và cập nhật:

\[
k=\min(n,K),\ldots,1.
\]

Vì mỗi ô mới chỉ phụ thuộc k và k-1 ở hàng cũ, không cần các cột lớn hơn K. Thời gian là O(NK), bộ nhớ O(K).

Nhưng nếu cần Bell(n), phải cộng đủ mọi k có thể có tới n. Cắt cột theo K<n rồi cộng hàng chỉ cho số phân hoạch có không quá K khối, không phải toàn bộ Bell.

### 11.4. Nhiều truy vấn các hàng khác nhau

Sắp truy vấn theo n:

1. Bắt đầu ở hàng 0.
2. Tăng hàng cho tới n của truy vấn kế tiếp.
3. Đọc ô cần thiết hoặc cộng hàng cho Bell.
4. Lưu đáp án theo ID đầu vào.
5. In theo thứ tự ban đầu.

Không cần giữ mọi hàng nếu truy vấn độc lập và cho phép offline.

Chương trình ở mục sau dùng cách này cho cả hai loại Stirling và Bell; Catalan vẫn cần giữ mọi giá trị trước đó để tính tích chập.


## 12. Chương trình C++17 hoàn chỉnh

### 12.1. Đề bài minh họa

Đọc modulus m và số truy vấn Q. Mỗi truy vấn thuộc một loại:

~~~text
CATALAN n
STIRLING1 n k
STIRLING2 n k
BELL n
~~~

Ý nghĩa:

- CATALAN: số dãy ngoặc đúng gồm n cặp.
- STIRLING1: số hoán vị n phần tử có k chu trình, dùng loại một **không dấu**.
- STIRLING2: số phân hoạch n phần tử phân biệt thành k khối không rỗng, không nhãn.
- BELL: số phân hoạch n phần tử thành số khối bất kỳ.

Giới hạn:

\[
1\le m\le10^9,\qquad0\le Q\le200\,000,
\]

\[
0\le n\le2000,\qquad -2000\le k\le4000.
\]

Mọi truy vấn đúng định dạng. Các truy vấn Stirling với k<0 hoặc k>n trả 0. Mỗi truy vấn in một phần dư chuẩn trong [0,m-1].

m có thể nguyên tố hoặc hợp số. Chương trình dùng truy hồi cộng/nhân, không dùng nghịch đảo modulo.

### 12.2. Thiết kế

- Giữ Catalan từ 0 tới n lớn nhất cần hỏi cho loại này.
- Sắp các ID truy vấn còn lại theo n.
- Giữ đúng một hàng cho c và một hàng cho S.
- Cập nhật hai hàng tới n cần thiết.
- Cộng các ô S của hàng mới để có Bell.
- Lưu đáp án theo ID, rồi in theo thứ tự đầu vào.

Cách offline hợp lệ vì mọi truy vấn độc lập và đề không yêu cầu tương tác.

### 12.3. Mã nguồn

~~~cpp
#include <algorithm>
#include <iostream>
#include <numeric>
#include <string>
#include <vector>

using namespace std;

struct Query {
    string operation;
    int n;
    int k = 0;
};

vector<int> buildCatalan(int maximumN, int mod) {
    vector<int> catalan(maximumN + 1, 0);
    catalan[0] = 1 % mod;

    for (int n = 1; n <= maximumN; ++n) {
        long long answer = 0;

        for (int left = 0; left < n; ++left) {
            long long term =
                1LL * catalan[left]
                * catalan[n - 1 - left] % mod;

            answer = (answer + term) % mod;
        }

        catalan[n] = static_cast<int>(answer);
    }

    return catalan;
}

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int mod, queryCount;

    if (!(cin >> mod >> queryCount)) {
        return 0;
    }

    vector<Query> queries(queryCount);
    vector<int> stirlingQueryIds;
    int maximumCatalanN = 0;
    int maximumStirlingN = 0;

    for (int id = 0; id < queryCount; ++id) {
        Query& query = queries[id];
        cin >> query.operation >> query.n;

        if (
            query.operation == "STIRLING1"
            || query.operation == "STIRLING2"
        ) {
            cin >> query.k;
        }

        if (query.operation == "CATALAN") {
            maximumCatalanN = max(
                maximumCatalanN,
                query.n
            );
        } else {
            maximumStirlingN = max(
                maximumStirlingN,
                query.n
            );
            stirlingQueryIds.push_back(id);
        }
    }

    vector<int> answers(queryCount, 0);
    vector<int> catalan =
        buildCatalan(maximumCatalanN, mod);

    for (int id = 0; id < queryCount; ++id) {
        if (queries[id].operation == "CATALAN") {
            answers[id] = catalan[queries[id].n];
        }
    }

    sort(
        stirlingQueryIds.begin(),
        stirlingQueryIds.end(),
        [&](int first, int second) {
            return queries[first].n < queries[second].n;
        }
    );

    vector<int> firstKind(maximumStirlingN + 1, 0);
    vector<int> secondKind(maximumStirlingN + 1, 0);

    firstKind[0] = 1 % mod;
    secondKind[0] = 1 % mod;

    int currentN = 0;
    int currentBell = 1 % mod;

    for (int id : stirlingQueryIds) {
        const Query& query = queries[id];

        while (currentN < query.n) {
            ++currentN;
            long long bell = 0;

            for (int k = currentN; k >= 1; --k) {
                firstKind[k] = static_cast<int>(
                    (
                        firstKind[k - 1]
                        + 1LL * (currentN - 1) * firstKind[k]
                    ) % mod
                );

                secondKind[k] = static_cast<int>(
                    (
                        secondKind[k - 1]
                        + 1LL * k * secondKind[k]
                    ) % mod
                );

                bell = (bell + secondKind[k]) % mod;
            }

            firstKind[0] = 0;
            secondKind[0] = 0;
            currentBell = static_cast<int>(bell);
        }

        if (query.operation == "BELL") {
            answers[id] = currentBell;
        } else if (query.k < 0 || query.k > query.n) {
            answers[id] = 0;
        } else if (query.operation == "STIRLING1") {
            answers[id] = firstKind[query.k];
        } else {
            answers[id] = secondKind[query.k];
        }
    }

    for (int answer : answers) {
        cout << answer << '\n';
    }

    return 0;
}
~~~

### 12.4. Ví dụ đầu vào

~~~text
1000 12
CATALAN 0
CATALAN 4
CATALAN 5
STIRLING2 4 2
STIRLING2 5 3
STIRLING1 4 2
STIRLING1 5 3
BELL 4
BELL 5
STIRLING2 0 0
STIRLING1 4 0
STIRLING2 3 4
~~~

Đầu ra:

~~~text
1
14
42
7
25
11
35
15
52
1
0
0
~~~

Các truy vấn được xử lý theo thứ tự n cho phần Stirling nhưng kết quả vẫn in đúng thứ tự ban đầu.

### 12.5. Ví dụ modulus hợp số

Đầu vào:

~~~text
8 5
CATALAN 3
CATALAN 4
STIRLING2 4 2
STIRLING1 4 2
BELL 4
~~~

Đầu ra:

~~~text
5
6
7
3
7
~~~

Chẳng hạn:

\[
C_4=14\equiv6\pmod8,
\]

\[
c(4,2)=11\equiv3\pmod8.
\]

Chương trình không thử chia cho 5 trong công thức C4 hoặc lấy inverse của 2! để khôi phục S(4,2) từ số toàn ánh. Các phép truy hồi dùng được trực tiếp theo modulus 8.

### 12.6. Những biên được giữ trong mã

- Q=0: không có dòng đầu ra.
- n=0: hai hàng Stirling vẫn ở giá trị cơ sở cho tới truy vấn hàng dương đầu tiên.
- k=0,n>0: cả hai loại Stirling bằng 0.
- k ngoài [0,n]: trả 0 trước khi dùng làm chỉ số.
- m=1: mọi giá trị, kể cả các số đếm nguyên bằng 1, được lưu thành 0.
- Nhiều truy vấn cùng n: không tính lại hàng đó.
- Truy vấn Catalan không buộc phần Stirling tính tới cùng n nếu nó không được hỏi.

Không dùng phần dư hàng 0 bằng 0 khi m=1 để suy “không có phân hoạch rỗng”. Kết quả nguyên là 1, chỉ biểu diễn modulo bằng 0.

## 13. Tính đúng và chi phí của chương trình

### 13.1. Từng trạng thái giữ đúng đối tượng đếm

Catalan[n] được tính từ các Catalan nhỏ hơn theo phép tách (A)B, nên quy nạp theo n cho giá trị đúng.

Khi bắt đầu xử lý hàng n của Stirling, hai vector chứa hàng n-1:

- Vòng k giảm giữ các ô cần đọc của hàng cũ.
- firstKind dùng hệ số n-1, đúng với vị trí chèn trong chu trình.
- secondKind dùng hệ số k, đúng với lựa chọn khối không nhãn.
- Ô 0 được đặt 0 sau hàng dương.
- Bell là tổng các ô secondKind của đúng hàng vừa tạo.

Sắp truy vấn theo n cho phép tiến hàng một chiều. answers[id] giữ kết quả của bản ghi gốc nên việc sắp thứ tự xử lý không đổi thứ tự đầu ra.

### 13.2. Số học trung gian

Mọi phần dư dưới m≤\(10^9\).

Trong Catalan, tích hai phần dư nhỏ hơn \(10^{18}\), vừa long long. Tích được tính với 1LL trước khi lấy modulo. answer và term đã dưới m khi cộng, nên tổng của chúng cũng vừa kiểu.

Trong Stirling, hệ số không vượt 2000. Tích hệ số với phần dư nhỏ hơn \(2\cdot10^{12}\), cùng một số hạng phần dư vẫn vừa long long.

Không nhân ba phần dư lớn cùng lúc và không có phép chia modulo.

Nếu tăng modulus hoặc N, phải kiểm lại các tích và cận thời gian. Lấy modulo sau phép tràn không khôi phục giá trị đúng.

### 13.3. Cận thời gian

Gọi:

- \(N_C\): n lớn nhất trong truy vấn Catalan, hoặc 0.
- \(N_S\): n lớn nhất trong các truy vấn Stirling/Bell, hoặc 0.

Chi phí:

\[
O((N_C+1)^2)
\]

cho bảng Catalan theo cách ghi có cả miền nhỏ;

\[
O((N_S+1)^2)
\]

cho hai hàng Stirling được tiến tới \(N_S\);

\[
O(Q\log(Q+1))
\]

cho sắp thứ tự truy vấn, cộng O(Q) đọc/trả đáp án.

Có thể viết tổng:

\[
\boxed{
O(N_C^2+N_S^2+Q\log(Q+1)+1)
}.
\]

Không có thừa số Q nhân N²: mỗi hàng được tính một lần cho cả lô, không dựng lại cho từng truy vấn.

### 13.4. Cận bộ nhớ

Catalan cần \(N_C+1\) ô. Hai hàng Stirling cần \(2(N_S+1)\) ô. Danh sách truy vấn, ID đã sắp và đáp án cần O(Q).

Tổng:

\[
\boxed{O(N_C+N_S+Q)}.
\]

Lưu một hàng giảm bộ nhớ, không giảm số phép cập nhật hàng cần thực hiện.

Một phiên bản lưu cả hai bảng Stirling đầy đủ sẽ có bộ nhớ O(N_S²). Nếu đề cần truy vấn online tới một cận đã biết, bảng đầy đủ có thể tiện hơn nhưng cần được tính theo số byte thật.

Nếu chỉ có STIRLING2 và k rất nhỏ, có thể bỏ hàng loại một và cắt tới k lớn nhất để giảm công việc. Mã minh họa chủ động hỗ trợ cả hai loại cùng Bell, nên tính toàn hàng.


## 14. Khi dữ kiện gần giống nhưng không còn là dãy chuẩn

### 14.1. Ngoặc có giới hạn độ sâu

Nếu đề giới hạn độ sâu ngoặc không vượt H, không phải mọi dãy Catalan đều hợp lệ.

Có thể dùng trạng thái:

\[
dp[pos][balance]
\]

đếm tiền tố dài pos, trong đó:

\[
balance=\text{số mở}-\text{số đóng}.
\]

Với mục tiêu 2n ký tự:

- Ban đầu dp[0][0]=1.
- Thêm mở nếu balance+1≤H.
- Thêm đóng nếu balance>0.
- Đáp án dp[2n][0].

Một đường đi dài 2n kết thúc tại 0 tự có n bước mở và n bước đóng. Có thể thêm điều kiện số dấu mở đã dùng không vượt n để loại sớm các trạng thái không thể hoàn thành.

Thời gian O(nH), bộ nhớ O(H) khi giữ hai hàng. Nếu H≥n, điều kiện độ sâu không loại thêm dãy nào và kết quả phải bằng C_n.

Nếu H=0, chỉ dãy rỗng hợp lệ; với n>0, đáp án bằng 0.

### 14.2. Một số vị trí ngoặc đã cố định

Nếu mỗi vị trí có thể bị ép là mở hoặc đóng, DP theo vị trí và balance vẫn mô tả đúng điều kiện.

Chỉ cho phép những chuyển phù hợp ký tự tại vị trí đang xét. Một công thức C_n đơn lẻ không giữ thông tin các vị trí cố định, nên không thể trả lời mọi dữ liệu chỉ từ tổng n.

Có thể dùng Catalan khi các đoạn tự do có một cấu trúc phân rã đặc biệt đã được chứng minh. Không nhân Catalan của từng đoạn tùy ý nếu balance truyền từ đoạn này sang đoạn sau còn liên hệ chúng.

### 14.3. Nhiều loại ngoặc

Giả sử có q loại ngoặc:

- Cặp mở/đóng phải cùng loại.
- Vẫn phải lồng nhau đúng.
- Mỗi cặp được chọn loại độc lập.
- Không có điều kiện khác giữa các loại.

Bỏ loại ngoặc, còn một dãy Catalan với n cặp. Mỗi cặp trong cấu trúc đó có q lựa chọn, nên:

\[
\boxed{C_nq^n}.
\]

Nếu đề chỉ yêu cầu tổng số mở/đóng của mỗi loại bằng nhau nhưng cho phép các cặp cắt nhau như `([)]`, đó không phải định nghĩa ngoặc lồng đúng đang dùng.

Nếu số cặp của từng loại bị ấn định hoặc có quy tắc tương tác giữa các loại, cần tính lại bước gán q^n; không giữ nó vô điều kiện.

### 14.4. Phân hoạch có kích thước khối bị giới hạn

Giả sử các khối phải có kích thước thuộc tập A. Gọi T(n,k) là số phân hoạch n phần tử phân biệt thành k khối như vậy.

Chọn khối chứa phần tử 1. Nếu khối đó có j phần tử:

- Chọn j-1 phần tử còn lại của khối trong n-1 phần tử: \(\binom{n-1}{j-1}\).
- Phân hoạch n-j phần tử còn lại thành k-1 khối.

Suy ra với n≥1,k≥1:

\[
\boxed{
T(n,k)
=
\sum_{\substack{j\in A\\1\le j\le n}}
\binom{n-1}{j-1}T(n-j,k-1)
}.
\]

Cơ sở T(0,0)=1 và các trạng thái bất khả thi bằng 0.

Không chia thêm cho k ở đây. Khối chứa phần tử 1 được xác định duy nhất, nên mỗi phân hoạch có đúng một cách đi vào một số hạng của tổng.

Nếu A là mọi kích thước dương, kết quả trở về S(n,k). Nếu A chỉ có một kích thước r, cần n=kr mới có nghiệm.

Cách này có thể đắt hơn truy hồi Stirling chuẩn; còn phải tính chi phí các j và các tổ hợp. Ràng buộc bổ sung làm đổi cả trạng thái lẫn cận thuật toán.

### 14.5. Phần tử giống nhau

Chia n vật giống nhau thành k nhóm không rỗng, không nhãn là bài phân hoạch số nguyên, không phải S(n,k).

Ví dụ n=3,k=2:

- Ba phần tử phân biệt: S(3,2)=3.
- Ba vật giống nhau: chỉ có dạng kích thước 1+2, nên có một cách.

Nếu các hộp có nhãn, kết quả lại là một bài phân phối số lượng khác. Xác định rõ đâu là nhãn trước khi chọn truy hồi.

## 15. Chọn truy hồi theo giới hạn

### 15.1. N nhỏ hoặc vừa, modulus tùy ý

Các truy hồi cộng/nhân là lựa chọn trực tiếp:

- Catalan O(N²), giữ một mảng.
- Stirling O(N²) cho mọi n,k tới N.
- Stirling O(NK) nếu chỉ cần k tới K.
- Bell lấy tổng hàng Stirling khi đã có bảng/hàng đó.

Ưu điểm là không cần nghịch đảo. Nhược điểm là số phép toán bậc hai nếu miền đủ lớn.

N=2000 trong chương trình minh họa làm các tổng tam giác có cỡ vài triệu số hạng cho mỗi họ dãy. Nếu N tăng tới một triệu, không thể giữ nguyên vòng lặp O(N²) rồi chỉ giảm bộ nhớ.

### 15.2. Catalan nhiều truy vấn, miền factorial hợp lệ

Nếu p nguyên tố, 2N<p và bảng tới 2N vừa bộ nhớ, có thể tiền xử lý factorial/inverse factorial:

- Tiền xử lý O(N+log p).
- Mỗi Catalan O(1).
- Bộ nhớ O(N).

Phần kiểm điều kiện 2N<p là bắt buộc với cách factorial chuẩn. Nếu phép chia n+1 không hợp lệ hoặc bảng chạm p, chuyển sang một cách tính khác đã được chứng minh cho miền đó.

### 15.3. n rất lớn nhưng k nhỏ ở Stirling loại hai

Với K cố định, vector:

\[
(S(n,0),S(n,1),\ldots,S(n,K))
\]

chuyển sang hàng kế bằng một ma trận kích thước K+1, vì:

\[
S(n+1,k)=S(n,k-1)+kS(n,k).
\]

Các hệ số chỉ phụ thuộc k, không phụ thuộc n. Vì vậy có thể dùng lũy thừa ma trận cho một n lớn, với trạng thái đầu hàng 0.

Theo nhân ma trận ba vòng thông thường, chi phí là:

\[
O((K+1)^3(1+\log(n+1))).
\]

Đây chỉ hợp lý khi K đủ nhỏ. Với K lớn, một bảng O(NK) hoặc công thức khác có thể phù hợp hơn.

Stirling loại một có hệ số n-1 thay đổi theo hàng. Không lấy nguyên một ma trận cố định của truy hồi loại hai rồi dùng cho loại một. Một phép chuyển có dạng tuyến tính chưa đủ để nói nó là **cùng một** phép chuyển được lặp.

### 15.4. Ít truy vấn toàn ánh với k nhỏ

Công thức bao hàm–loại trừ dùng k+1 số hạng và lũy thừa \(j^n\). Nếu tính mỗi lũy thừa bằng bình phương nhị phân, có chi phí O(k(1+log(n+1))) ngoài phần hệ số tổ hợp.

Nó có thể tránh việc tiến qua mọi hàng tới n.

Nếu đầu ra là S(n,k), bước chia k! theo modulo phải được kiểm. Nếu đầu ra chỉ là số toàn ánh, không có bước chia đó.

Không chọn một công thức chỉ từ cận O(k log n) rồi bỏ việc tính \(\binom kj\) hoặc điều kiện của mẫu số.

### 15.5. Số nguyên chính xác và lấy modulo

Các số này tăng nhanh. Chẳng hạn:

\[
C_{20}=6\,564\,120\,420
\]

đã vượt signed int 32 bit.

Nếu đề cần số nguyên chính xác, có thể cần số nguyên nhiều chữ số. Khi đó phép cộng/nhân không còn là chi phí hằng số theo một kiểu máy, và bộ nhớ mỗi ô tăng theo độ dài số.

Nếu đề chỉ yêu cầu modulo m, lấy modulo ngay trong truy hồi giúp giữ giá trị nhỏ. Nó không cho phép khôi phục lại số nguyên ban đầu hoặc dùng phần dư để quyết định số đếm lớn hơn một ngưỡng.

Nếu chỉ cần biết số cách có vượt K không, có thể cân nhắc chặn các tổng ở K+1 trong một truy hồi toàn số không âm, với phép cộng/nhân tránh tràn. Đó là một giao diện khác với đếm modulo.

## 16. Tự thiết kế một truy hồi khi chưa thấy dãy chuẩn

### 16.1. Chọn một phần được xác định duy nhất

Các lập luận trong bài chọn:

- Cặp ngoặc chứa dấu mở đầu tiên.
- Khối chứa phần tử n hoặc phần tử 1.
- Chu trình chứa phần tử mới n.

Một phần được xác định bằng nhãn hoặc vị trí cố định giúp tránh đếm cùng một đối tượng theo nhiều cách.

Nếu chọn “một khối bất kỳ” trong một phân hoạch có k khối, mỗi phân hoạch có thể được chọn k lần. Cần sửa lập luận hoặc có một phép chia chính xác với điều kiện phù hợp; thường chọn khối chứa phần tử 1 dễ kiểm hơn.

### 16.2. Giữ đủ dữ kiện trong trạng thái

Ngoặc chuẩn chỉ cần n cho phép tách Catalan. Ngoặc có độ sâu giới hạn cần thêm balance hoặc thông tin độ cao. Phân hoạch theo số khối cần cả n,k.

Hai trạng thái chỉ được gộp khi các khả năng hoàn thành và trọng số chuyển của chúng được mô tả bởi cùng thông tin đã giữ.

Nếu ràng buộc phụ thuộc một nhãn cụ thể hoặc lịch sử, trạng thái chỉ có số lượng có thể không đủ. Không ép một bài vào Catalan/Stirling khi phép phân rã còn thiếu dữ kiện.

### 16.3. Giải thích hệ số chuyển

Mỗi hệ số cần có một câu đếm:

- k: chọn một trong k khối.
- n-1: chọn phần tử mà sau nó sẽ chèn n trong chu trình.
- \(\binom{n-1}{j-1}\): chọn các thành viên khác của khối chứa phần tử 1.

Nếu không giải thích được tại sao nhân k thay vì k!, hoặc tại sao không chia 2, hãy quay lại mô hình trước khi cài.

### 16.4. Chứng minh cả hai chiều

Một truy hồi đúng cần:

1. Mọi đối tượng hợp lệ được đưa vào một trường hợp.
2. Các trường hợp không chồng nhau.
3. Mọi lựa chọn được truy hồi đếm tạo lại một đối tượng hợp lệ.
4. Không hai lựa chọn khác nhau tạo cùng đối tượng ngoài dự kiến.

Chỉ có một cách xây được đối tượng không chứng minh mọi đối tượng đã được tính. Chỉ có một công thức cho vài n nhỏ không chứng minh không đếm trùng.

Các dãy chuẩn là kết quả của những phép phân rã đã được chứng minh; chúng không thay thế việc kiểm các giả thiết ở một đề mới.


## 17. Những lỗi thường gặp

### 17.1. Nhận diện bằng vài giá trị đầu

Catalan và Bell cùng bắt đầu 1,1,2,5. Hai loại Stirling cũng có nhiều ô trùng nhau ở các hàng nhỏ.

Cần một phép phân rã hoặc song ánh, không chỉ một đoạn dãy khớp ví dụ.

Thử ít nhất một ca phân biệt như:

\[
C_4=14,\quad B_4=15,
\]

\[
S(4,2)=7,\quad c(4,2)=11.
\]

### 17.2. Nhầm đơn vị kích thước Catalan

- n cặp ngoặc: C_n.
- k toán hạng: C_{k-1}.
- k đỉnh đa giác lồi: C_{k-2}.
- n nút trong của cây nhị phân đầy đủ: C_n.

Ghi rõ đại lượng được dùng sau phép biến đổi. Một lỗi lệch chỉ số có thể giữ nhiều giá trị 1 ở đầu nên khó thấy nếu chỉ thử kích thước nhỏ nhất.

### 17.3. Bỏ điều kiện trái/phải hoặc không giao nhau

Cây nhị phân có phân biệt trái/phải khác cây coi lật gương là một. Ghép cặp không giao nhau khác ghép cặp tùy ý.

Không chia Catalan cho 2 để “bỏ đối xứng” một cách máy móc: có những đối tượng đối xứng với chính nó, nên số bản sao trong mỗi lớp không đồng đều.

### 17.4. Khối không nhãn nhưng vẫn nhân thêm k!

Nếu mục tiêu chính là phân hoạch không nhãn, S(n,k) đã là đáp án. Nhân k! tạo một bài gán khối cho nhãn.

Nếu mục tiêu là toàn ánh vào k hộp có nhãn, ngược lại phải nhân k!; chỉ trả S(n,k) sẽ thiếu các cách gán nhãn.

### 17.5. Dùng hệ số chuyển của loại Stirling còn lại

Loại hai:

\[
S(n,k)=S(n-1,k-1)+kS(n-1,k).
\]

Loại một không dấu:

\[
c(n,k)=c(n-1,k-1)+(n-1)c(n-1,k).
\]

k đếm khối; n-1 đếm vị trí chèn trong chu trình. Đổi hai hệ số làm đổi bài toán.

### 17.6. Coi một chu trình là một danh sách tuyến tính

Một chu trình trên j phần tử phân biệt có (j-1)! cách, không phải j! cách, vì quay vòng cách viết không đổi chu trình.

Với j=3, có hai chu trình, còn sáu danh sách. Đây là ca nhỏ để kiểm mô hình trước khi dùng c(n,k).

### 17.7. Cập nhật một hàng từ trái sang phải

row[k-1] mới không còn là giá trị hàng n-1.

Vòng k giảm là điều kiện để cài đúng truy hồi bằng một mảng. Nếu muốn duyệt k tăng, dùng hai hàng riêng và đọc hoàn toàn từ hàng cũ.

### 17.8. Quên hàng hoặc cột của đối tượng rỗng

Catalan[0],S(0,0),c(0,0) đều là 1 trước modulo.

Với n>0, S(n,0)=c(n,0)=0. Giữ row[0]=1 ở mọi hàng tạo các đối tượng giả.

Hàng 0 đúng và cột 0 đúng là hai điều kiện khác nhau cần kiểm riêng.

### 17.9. Chia các phần dư bằng số nguyên

\[
C_n=\binom{2n}{n}/(n+1)
\]

có phép chia chính xác trong số nguyên. Sau modulo, phép chia nguyên không giữ thương đó.

Nếu muốn nhân inverse(n+1), kiểm gcd(n+1,m)=1. Nếu dùng factorial cho tổ hợp, kiểm cả điều kiện nghịch đảo các factorial, không chỉ n+1.

### 17.10. Cho rằng công thức hiệu loại mọi phép chia

Hiệu hai tổ hợp cho Catalan dùng được theo mọi modulus khi hai tổ hợp được tính đúng.

Nó không làm một bảng factorial có mẫu không khả nghịch trở thành hợp lệ. Chọn đúng thuật toán tính tổ hợp bên trong công thức.

### 17.11. Một phần dư bằng 0 bị xem là trạng thái bất khả thi

C3=5 cho phần dư 0 modulo 5 nhưng có năm dãy ngoặc đúng.

Nếu cần sinh một nghiệm hoặc trả có/không, giữ thêm thông tin khả thi hoặc dùng một lập luận khác. Không dùng phần dư số lượng làm cờ tồn tại.

### 17.12. Giảm bộ nhớ nhưng vẫn công bố giảm thời gian

Một hàng Stirling giữ O(N) thay cho O(N²) bộ nhớ, nhưng vẫn cập nhật O(N²) ô khi cần mọi k ở mọi hàng tới N.

Giảm thời gian xuống O(NK) cần một lý do chỉ tính tới k≤K. Nếu cần Bell với mọi số khối, không được cắt các cột rồi vẫn gọi tổng là Bell.

## 18. Bộ ca kiểm thử tập trung

### 18.1. Catalan và chỉ số chuyển đổi

| Yêu cầu | Kết quả nguyên |
|---|---:|
| 0 cặp ngoặc | 1 |
| 1 cặp ngoặc | 1 |
| 2 cặp ngoặc | 2 |
| 3 cặp ngoặc | 5 |
| 4 cặp ngoặc | 14 |
| Đặt ngoặc đầy đủ cho 4 toán hạng | 5 |
| Chia tam giác một đa giác lồi 6 đỉnh | 14 |
| Cây nhị phân đầy đủ có 3 nút trong | 5 |

Thử độ dài chuỗi ngoặc lẻ nếu giao diện bài gốc cho độ dài ký tự. Đó là ca không có nghiệm, không phải chỉ số Catalan được làm tròn xuống.

### 18.2. Hai loại Stirling và Bell

| n | S(n,1) | S(n,2) | c(n,1) | c(n,2) | Bell(n) |
|---:|---:|---:|---:|---:|---:|
| 1 | 1 | 0 | 1 | 0 | 1 |
| 2 | 1 | 1 | 1 | 1 | 2 |
| 3 | 1 | 3 | 2 | 3 | 5 |
| 4 | 1 | 7 | 6 | 11 | 15 |
| 5 | 1 | 15 | 24 | 50 | 52 |

Bổ sung:

\[
S(0,0)=c(0,0)=1,
\]

\[
S(5,5)=c(5,5)=1,
\]

\[
S(5,0)=c(5,0)=0.
\]

Các k âm và k>n phải trả 0 mà không truy cập mảng ngoài miền.

### 18.3. Modulus 1, hợp số và số dư 0

Các ca nên có:

- m=1: mọi đầu ra là 0.
- m=8: C4=6, S(4,2)=7, c(4,2)=3, Bell(4)=7.
- m=5: C3=0, Bell(3)=0.
- Một modulus nguyên tố lớn hơn các giá trị nhỏ, để thấy nguyên giá trị đếm.

Nếu phiên bản truy hồi từ chối một modulus hợp số dù chỉ có cộng/nhân, có thể đã mang một điều kiện không cần thiết từ phiên bản factorial sang.

Ngược lại, một phiên bản dùng phép chia cần kiểm các điều kiện của riêng nó dù truy hồi không cần.

### 18.4. Thứ tự truy vấn offline

Một lô có các n:

~~~text
5, 0, 4, 5, 1, 0
~~~

phải vẫn được in theo thứ tự đó.

Thử xen kẽ CATALAN,STIRLING1,STIRLING2,BELL, nhiều truy vấn cùng n và một truy vấn lớn ở cuối lô. Điều này kiểm:

- Mỗi hàng chỉ được tiến một lần.
- Cùng n không làm cập nhật lặp.
- ID đầu vào không bị thay bằng vị trí đã sắp.
- Catalan và phần Stirling có miền tiền xử lý đúng.

Q=0 không được truy cập một phần tử truy vấn không tồn tại.

### 18.5. Các quan hệ kiểm hàng Stirling

Với n≥1:

\[
S(n,1)=S(n,n)=1,
\]

\[
c(n,n)=1,
\]

\[
c(n,1)=(n-1)!.
\]

Với n≥2:

\[
S(n,n-1)=c(n,n-1)=\binom n2.
\]

Chỉ có một khối hai phần tử ở phân hoạch gần toàn singleton; ở hoán vị, chỉ có một chu trình hai phần tử, còn lại là điểm cố định.

Tổng loại một:

\[
\sum_kc(n,k)=n!.
\]

Tổng loại hai:

\[
\sum_kS(n,k)=B_n.
\]

Tính các vế phải bằng số học phù hợp theo modulo. Không tạo n! nguyên trong một kiểu nhỏ làm oracle cho một hàng lớn.

### 18.6. Các hạn chế thay đổi bài toán

Thử hai bài gần nhau:

- Ngoặc n=3 không giới hạn độ sâu: 5.
- Ngoặc n=3, độ sâu không vượt 1: chỉ ()()(), nên 1.

Và:

- Phân hoạch 4 phần tử thành 2 khối không rỗng: 7.
- Mỗi khối phải có ít nhất hai phần tử: chỉ các cặp 2+2, nên 3.

Các ca này xác nhận rằng điều kiện phụ đã thật sự đi vào mô hình. Một chương trình luôn gọi dãy chuẩn có thể đúng các ví dụ không ràng buộc nhưng sai toàn bộ nhánh có giới hạn.

## 19. Đối chứng bằng liệt kê nhỏ

### 19.1. Ngoặc

Với n nhỏ, có thể duyệt các dãy dài 2n gồm mở/đóng:

1. Theo dõi balance.
2. Loại ngay nếu balance âm.
3. Cuối dãy nhận khi balance=0.

Nếu có ràng buộc độ sâu hoặc vị trí cố định, kiểm trực tiếp trong quá trình duyệt.

Số dãy thô là \(2^{2n}\), nên chỉ dùng n nhỏ. Cách sinh chỉ các tiền tố còn hợp lệ giảm công việc nhưng vẫn có thể sinh số kết quả tăng nhanh.

So số nhận với Catalan, không chỉ kiểm vài dãy được tạo ra có đúng. Kiểm tính hợp lệ của output chưa phát hiện việc bỏ sót.

### 19.2. Phân hoạch tập bằng nhãn khối chuẩn

Để tránh sinh cùng phân hoạch theo mọi hoán vị tên khối, có thể dùng dãy nhãn chuẩn:

- Phần tử đầu mang nhãn 0.
- Với phần tử kế tiếp, chọn một nhãn khối đã có hoặc tạo đúng một nhãn mới kế tiếp.
- Nếu nhãn lớn nhất đã dùng là t, nhãn tiếp theo thuộc [0,t+1].

Ví dụ phân hoạch {1,3}|{2} được mã hóa duy nhất bởi:

~~~text
0 1 0
~~~

Không còn các bản sao như 1 0 1 chỉ khác tên khối.

Đếm theo số khối để đối chiếu S(n,k), cộng lại để đối chiếu Bell. Với n=0, có đúng một dãy nhãn rỗng và k=0, xử lý riêng trước quy tắc “phần tử đầu là 0”.

### 19.3. Hoán vị theo chu trình

Với n nhỏ, liệt kê từng hoán vị p của [0,n):

1. Đặt mọi phần tử chưa thăm.
2. Với mỗi phần tử chưa thăm, bắt đầu một chu trình mới.
3. Đi theo p cho tới phần tử đã thăm.
4. Tăng số đếm của k chu trình.

Mỗi hoán vị là một ánh xạ xác định, nên không cần sinh các cách viết chu trình rồi khử quay vòng.

Có n! hoán vị, mỗi lần kiểm O(n), nên chỉ dùng n rất nhỏ. Không dùng phép liệt kê này cho n=2000 rồi đánh giá tốc độ của truy hồi.

### 19.4. So một hàng với hai hàng

Viết một bản DP hai chiều hoặc hai hàng trên miền nhỏ, đọc hoàn toàn từ hàng trước.

So với bản một hàng k giảm cho mọi n,k. Phép đối chiếu này nhắm vào lỗi cập nhật tại chỗ.

Nó không độc lập về công thức: cả hai vẫn có thể cùng dùng nhầm hệ số k hay n-1. Vì vậy cần giữ cả oracle liệt kê và định nghĩa đối tượng.

### 19.5. Đối chiếu Catalan với tổ hợp khi điều kiện thỏa

Trên miền nhỏ và p nguyên tố với 2N<p:

\[
C_n
\stackrel{?}{=}
\binom{2n}{n}-\binom{2n}{n+1}\pmod p.
\]

Có thể tính hai tổ hợp bằng Pascal để không dùng lại tích chập Catalan.

Khi kiểm modulus hợp số, Pascal vẫn là một cách tính hai tổ hợp hợp lệ. Không dùng một bảng inverse factorial không tồn tại làm đáp án tham chiếu rồi kết luận truy hồi Catalan sai.

## 20. Đọc phản hồi từ hệ thống chấm

### 20.1. Wrong Answer do mô hình

Nếu đáp án lệch một thừa số k!, kiểm khối có nhãn không.

Nếu loại một và loại hai chỉ khác ở một số hàng, kiểm đang đếm chu trình hay tập con.

Nếu Catalan lệch chỉ số, kiểm n là cặp ngoặc, số toán hạng, số nút trong hay tổng nút.

Nếu mọi điều kiện phụ cho cùng đáp án như bài chuẩn, kiểm trạng thái có giữ đủ giới hạn độ sâu, kích thước khối hoặc vị trí cố định không.

### 20.2. Wrong Answer do truy hồi và bộ nhớ một hàng

Nếu n=0 sai, kiểm giá trị rỗng trước modulo.

Nếu cột k=1 tăng sai, kiểm row[0] sau mỗi hàng dương.

Nếu những cột lớn bị dư, kiểm có duyệt k tăng dùng giá trị hàng mới không.

Nếu chỉ đầu ra lô sai thứ tự, kiểm ID truy vấn sau sắp xếp. Phần số học có thể đúng nhưng ánh xạ bản ghi sai.

### 20.3. Wrong Answer ở modulus nhỏ hoặc hợp số

Kiểm có dùng inverse không tồn tại trong công thức Catalan liên tiếp hoặc khi chia số toàn ánh cho k! không.

Truy hồi thuần cộng/nhân không cần modulus nguyên tố. Nhưng một bản thay bằng factorial phải kiểm cả miền 2N đối với Catalan.

Nếu phần dư 0 bị dùng để kết luận không có đối tượng, tách kiểm tồn tại khỏi số lượng modulo.

### 20.4. Runtime Error hoặc tràn số

Kiểm:

- k âm hoặc lớn hơn n trước truy cập.
- Mảng có N+1 phần tử.
- Vòng k giảm dừng ở 1 rồi xử lý ô 0 riêng.
- Phép nhân Catalan được nâng kiểu trước.
- Modulus dương trước phép %.
- Các chỉ số biến đổi như 2n,n-1,k-2 có được kiểm miền.

Một số đếm tăng nhanh có thể vượt kiểu dù n còn nhỏ. Nếu đề cần giá trị nguyên chính xác, đổi modulo hoặc ép về kiểu lớn hơn một chút không tự giải bài.

### 20.5. Time Limit Exceeded hoặc Memory Limit Exceeded

Kiểm có đang dựng lại bảng cho mỗi truy vấn không.

Nếu chỉ cần một hàng, cân nhắc một hàng hoặc xử lý offline. Nếu chỉ k nhỏ, cân nhắc cắt tới k cần thiết.

Nếu n quá lớn cho O(N²), cần chọn phương pháp khác theo cấu trúc: factorial hợp lệ cho Catalan, bao hàm–loại trừ cho toàn ánh, hoặc ma trận khi phép chuyển thật sự cố định và số trạng thái nhỏ.

Không giảm số cột của Stirling khi vẫn cần Bell đầy đủ mà không đổi công thức. Một tối ưu chỉ hợp lệ khi giữ đúng miền đối tượng được đếm.


## 21. Bài tập tự thực hành

### 21.1. Đề bài

**Bài 1 — Chọn chỉ số Catalan.**

Tìm số cách trong từng trường hợp, nêu chỉ số Catalan được dùng:

1. Dãy ngoặc đúng có 8 ký tự.
2. Đặt ngoặc đầy đủ cho 5 toán hạng theo thứ tự cố định.
3. Chia tam giác một đa giác lồi 6 đỉnh.
4. Cây nhị phân đầy đủ có tổng cộng 7 nút, phân biệt trái/phải.
5. Cây nhị phân đầy đủ có 7 lá.
6. Dãy ngoặc đúng có 7 ký tự.

**Bài 2 — Phân hoạch và nhãn.**

Có 5 phần tử phân biệt.

1. Dùng truy hồi tính S(5,3) từ hàng n=4.
2. Có bao nhiêu cách chia thành 3 nhóm không rỗng, không nhãn?
3. Có bao nhiêu cách đưa vào 3 hộp có nhãn và mọi hộp được dùng?
4. Nếu cho phép hộp rỗng, số cách là bao nhiêu?
5. Nếu không ấn định số khối, có bao nhiêu phân hoạch?
6. Phân hoạch của tập rỗng thành 0 khối có bao nhiêu cách?

**Bài 3 — Chu trình không phải khối tập hợp.**

Với 4 phần tử:

1. Tính c(4,2) bằng truy hồi.
2. Phân loại các hoán vị hai chu trình theo kích thước chu trình 1+3 và 2+2 để kiểm lại.
3. Tính S(4,2).
4. Nếu mọi khối của phân hoạch phải có ít nhất hai phần tử, còn bao nhiêu cách?
5. Vì sao c(4,2) không bằng S(4,2), dù cả hai đều nói tới hai nhóm không rỗng?

**Bài 4 — Modulo và phép chia.**

1. Tính C3 modulo 8 bằng truy hồi tích chập.
2. Công thức \(C_3=\binom63/4\) có dùng inverse của 4 modulo 8 được không?
3. Lấy \((20\bmod8)/4\) bằng phép chia nguyên có trả đúng C3 modulo 8 không?
4. Với p=7,N=4, có xây factorial/inverse factorial chuẩn tới 2N để tính Catalan không?
5. Với p=11,N=4, điều kiện đó có thỏa không?
6. Số cách dương có thể cho phần dư bằng 0 không? Nêu một ví dụ trong bài.

**Bài 5 — Một hàng Stirling.**

Hàng đúng của S(3,k), k=0..4, là:

~~~text
0 1 3 1 0
~~~

1. Cập nhật thành hàng n=4 bằng k giảm.
2. Nếu cập nhật k từ 1 tăng tới 4 trong cùng mảng, tính các giá trị sai nhận được.
3. Chỉ ra thời điểm một giá trị hàng mới bị dùng làm đầu vào.
4. Có thể giữ k tăng nếu dùng hai mảng cũ/mới riêng không?
5. Nếu chỉ giữ k≤2, tổng hàng n=4 có phải Bell(4) không?

**Bài 6 — Đếm với hạn chế.**

1. Có bao nhiêu dãy ngoặc đúng gồm 3 cặp nếu không giới hạn độ sâu?
2. Nếu độ sâu không vượt 1, còn bao nhiêu?
3. Với q=2 loại ngoặc và quy tắc lồng đúng, mỗi cặp chọn loại độc lập, có bao nhiêu dãy cho n=3?
4. Chia 4 phần tử phân biệt thành 2 khối, mỗi khối có ít nhất 2 phần tử: tính bằng cách chọn khối chứa phần tử 1.
5. Nếu bốn vật giống nhau thay vì phân biệt, số cách ở câu 4 có thay đổi không?

**Bài 7 — Chọn cách tính và nhận xét điều kiện.**

Đánh giá các phát biểu:

1. Hai dãy có vài giá trị đầu giống nhau thì có thể thay cho nhau trong mọi bài đếm.
2. Truy hồi Catalan tích chập cần modulus nguyên tố.
3. S(n,k) có thể tính bằng truy hồi dù k! không khả nghịch modulo m.
4. Giữ một hàng Stirling tự làm thời gian từ O(N²) thành O(N).
5. Truy hồi S(n+1,k) có thể biểu diễn bằng cùng một ma trận khi k bị chặn.
6. Truy hồi c(n+1,k) dùng cùng một hệ số theo n như S, nên dùng nguyên ma trận đó.
7. Muốn tính Bell đầy đủ từ hàng S, phải tính đủ các số khối có thể có.
8. Với n lớn, công thức Catalan bằng hiệu hai tổ hợp luôn tính được trong O(1) mà không cần tiền xử lý hoặc thuật toán tính tổ hợp.

### 21.2. Gợi ý

- Bài 1: phân biệt số cặp, số toán hạng, số đỉnh, số nút trong và số lá.
- Bài 2: hàng S(4,k) có 1,7,6,1 tại k=1,2,3,4.
- Bài 3: chọn phần tử singleton, rồi đếm chu trình trên ba phần tử còn lại.
- Bài 4: một phép chia nguyên sau modulo khác phép khử số nguyên trước modulo.
- Bài 5: row[k-1] phải còn là hàng n-1.
- Bài 6: độ sâu 1 không cho phép cặp ngoặc nằm bên trong một cặp khác.
- Bài 7: tách ý nghĩa dãy, giả thiết số học và chi phí cài đặt.

### 21.3. Lời giải đối chiếu

**Bài 1.**

| Trường hợp | Chỉ số | Số cách |
|---|---|---:|
| 8 ký tự ngoặc | C4 | 14 |
| 5 toán hạng | C4 | 14 |
| Đa giác lồi 6 đỉnh | C4 | 14 |
| Cây đầy đủ 7 nút tổng | C3 | 5 |
| Cây đầy đủ 7 lá | C6 | 132 |
| 7 ký tự ngoặc | Không có số cặp nguyên | 0 |

Trong cây đầy đủ, tổng 7 nút tương ứng 3 nút trong và 4 lá. Bảy lá tương ứng 6 nút trong, nên hai câu cây không dùng cùng chỉ số.

**Bài 2.**

\[
S(5,3)=S(4,2)+3S(4,3)=7+3\cdot6=25.
\]

Không nhãn có 25 phân hoạch.

Gán cho ba hộp có nhãn và không rỗng:

\[
3!\,S(5,3)=6\cdot25=150.
\]

Cho phép hộp rỗng:

\[
3^5=243.
\]

Không ấn định số khối:

\[
B_5=1+15+25+10+1=52.
\]

Tập rỗng có đúng một phân hoạch thành 0 khối. Không có một phần tử nào cần được đặt nên cấu trúc rỗng thỏa điều kiện.

**Bài 3.**

\[
c(4,2)=c(3,1)+3c(3,2)=2+9=11.
\]

Theo kích thước chu trình:

- Dạng 1+3: chọn một phần tử singleton có 4 cách; ba phần tử còn lại có (3-1)!=2 chu trình. Đóng góp 8.
- Dạng 2+2: chia bốn phần tử thành hai cặp có 3 cách; mỗi cặp chỉ tạo một chu trình hai phần tử. Đóng góp 3.

Tổng 8+3=11.

Phân hoạch tập có:

\[
S(4,2)=7.
\]

Nếu mỗi khối có ít nhất hai phần tử, chỉ còn dạng 2+2, có 3 cách.

c đếm thêm cấu trúc thứ tự vòng bên trong khối. Với ba phần tử trong một chu trình có hai thứ tự vòng khác nhau, trong khi một tập con ba phần tử chỉ có một nội dung.

**Bài 4.**

\[
C_0=1,\quad C_1=1,\quad C_2=2.
\]

\[
C_3=C_0C_2+C_1C_1+C_2C_0=2+1+2=5.
\]

Modulo 8 vẫn là 5.

4 không có nghịch đảo modulo 8. Phép chia phần dư:

\[
(20\bmod8)/4=4/4=1
\]

khác kết quả đúng 5.

Với p=7,N=4, cần bảng tới 2N=8 nhưng 8≥7, nên phương pháp factorial chuẩn không đáp ứng miền đó.

Với p=11,N=4, có 8<11, thỏa điều kiện số học của bảng.

Một số đếm dương có thể dư 0; ví dụ C3=5 modulo 5 bằng 0.

**Bài 5.**

Duyệt giảm cho hàng mới:

\[
S(4,k)=[0,1,7,6,1].
\]

Cụ thể:

\[
S(4,4)=1,\quad
S(4,3)=3+3\cdot1=6,
\]

\[
S(4,2)=1+2\cdot3=7,\quad
S(4,1)=1.
\]

Nếu duyệt tăng từ hàng cũ [0,1,3,1,0]:

- k=1 nhận 1.
- k=2 nhận \(1+2\cdot3=7\).
- k=3 dùng row[2] mới bằng 7, nhận \(7+3\cdot1=10\), sai.
- k=4 dùng row[3] mới bằng 10, nhận 10, sai.

Kết quả sai là:

~~~text
0 1 7 10 10
~~~

Hai mảng riêng cho phép duyệt tăng vì mọi vế phải vẫn lấy từ mảng cũ.

Chỉ giữ k≤2 cho tổng 1+7=8. Bell(4)=15 còn tính các phân hoạch có 3 hoặc 4 khối, nên tổng bị cắt không phải Bell đầy đủ.

**Bài 6.**

Không giới hạn có C3=5.

Độ sâu không vượt 1 chỉ cho:

~~~text
()()()
~~~

nên có một dãy.

Với hai loại ngoặc chọn độc lập trên ba cặp:

\[
C_3\cdot2^3=5\cdot8=40.
\]

Chia bốn phần tử thành hai khối có ít nhất hai phần tử, khối chứa phần tử 1 phải có đúng hai phần tử. Chọn người ghép cùng phần tử 1 trong ba phần tử còn lại:

\[
\binom31=3.
\]

Khối còn lại đã xác định. Không chia thêm 2 vì khối chứa phần tử 1 đã được chọn theo một quy tắc duy nhất.

Nếu bốn vật giống nhau, chỉ còn một phân bố kích thước 2+2. Số cách đổi từ 3 thành 1 vì nhãn của các phần tử đã bị bỏ.

**Bài 7.**

1. **Sai.** Catalan và Bell là phản ví dụ.
2. **Sai.** Cộng/nhân dùng được theo mọi modulus dương với số học an toàn.
3. **Đúng.** Truy hồi loại hai không dùng phép chia k!.
4. **Sai.** Nó giảm bộ nhớ; số ô cần cập nhật vẫn bậc hai nếu tính mọi cột.
5. **Đúng.** Các hệ số k và 1 không đổi theo n khi miền k đã cố định.
6. **Sai.** Loại một có hệ số phụ thuộc hàng n; không dùng nguyên phép chuyển cố định đó.
7. **Đúng.** Bỏ các cột hợp lệ sẽ bỏ các loại phân hoạch khỏi tổng.
8. **Sai.** Chi phí và tính hợp lệ của hai tổ hợp còn phụ thuộc miền, modulus và phương pháp đã tiền xử lý.

## 22. Quy trình áp dụng trong bài thi

1. Xác định rõ nhãn của phần tử, nhãn khối và thứ tự được phân biệt.
2. Chọn đúng đơn vị n: cặp, nút trong, toán hạng, phần tử hay đỉnh.
3. Tìm một phần được xác định duy nhất để phân rã đối tượng.
4. Giải thích từng số hạng và hệ số chuyển.
5. Đặt các giá trị cơ sở cho đối tượng rỗng và trạng thái bất khả thi.
6. Chọn truy hồi hoặc công thức theo N,K,số truy vấn và modulus.
7. Nếu công thức có phép chia, kiểm nghịch đảo và miền factorial bên trong.
8. Với DP một hàng, giữ đúng dữ liệu hàng cũ bằng chiều cập nhật phù hợp.
9. Tính cả số phép cập nhật, bộ nhớ và kiểu trung gian.
10. Đối chiếu bằng liệt kê nhỏ và những ca phân biệt các mô hình gần nhau.

Ba truy hồi cốt lõi là:

\[
\boxed{
C_n=\sum_{i=0}^{n-1}C_iC_{n-1-i}
}
\]

\[
\boxed{
S(n,k)=S(n-1,k-1)+kS(n-1,k)
}
\]

\[
\boxed{
c(n,k)=c(n-1,k-1)+(n-1)c(n-1,k)
}.
\]

Catalan xuất phát từ một phép tách thành hai cấu trúc có thứ tự. Stirling loại hai chọn khối nhận phần tử mới. Stirling loại một chọn vị trí chèn trong chu trình. Giữ được các ý nghĩa đó giúp dùng đúng dãy, hoặc sửa trạng thái và truy hồi khi điều kiện của đề thay đổi.
