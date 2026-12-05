# Nhóm giao hoán và vai trò của phép cộng

Trong toán học và khoa học máy tính, ta thường kết hợp các giá trị bằng một phép toán: cộng số lượng, ghép các phép biến đổi, hợp nhất vectơ hoặc cập nhật trạng thái. Để hiểu khi nào một phép toán có thể được kết hợp linh hoạt, ta nghiên cứu **nhóm** (group), một cấu trúc đại số mô tả phép toán có tính kết hợp, có phần tử đơn vị và mỗi phần tử đều có phần tử nghịch đảo.

Khi phép toán còn có tính giao hoán, nhóm được gọi là **nhóm giao hoán** hay **nhóm Abel**. Phép cộng là cách ký hiệu tự nhiên cho nhiều nhóm giao hoán: số nguyên, số dư modulo, vectơ và ma trận cùng loại. Cấu trúc này giải thích vì sao có thể đổi thứ tự hoặc cách nhóm các số hạng, vì sao có thể hoàn tác một đóng góp bằng phần tử đối, và cách mô hình hóa việc tổng hợp dữ liệu.

## 1. Phép toán hai ngôi

Cho tập hợp \(G\). Một **phép toán hai ngôi** trên \(G\) là một ánh xạ:

\[
\ast:G\times G\rightarrow G.
\]

Với mọi \(a,b\in G\), kết quả \(a\ast b\) phải thuộc \(G\). Điều kiện này được gọi là tính đóng (closure).

Ví dụ:

- Phép cộng trên \(\mathbb Z\) là phép toán hai ngôi vì tổng của hai số nguyên vẫn là số nguyên.
- Phép nhân trên \(\mathbb R\) là phép toán hai ngôi vì tích của hai số thực vẫn là số thực.
- Phép chia trên \(\mathbb Z\) không phải phép toán hai ngôi trên \(\mathbb Z\), vì \(1/2\notin\mathbb Z\), và phép chia cho 0 còn không xác định.

Một cấu trúc nhóm bắt đầu từ một tập hợp cùng một phép toán hai ngôi có tính đóng. Sau đó, phép toán phải thỏa thêm các tiên đề.

## 2. Định nghĩa nhóm

Một **nhóm** là cặp \((G,\ast)\), trong đó \(G\) là tập hợp khác rỗng và \(\ast\) là phép toán hai ngôi trên \(G\), thỏa mãn bốn điều kiện:

1. **Tính kết hợp:** với mọi \(a,b,c\in G\),
   \[
   (a\ast b)\ast c=a\ast(b\ast c).
   \]
2. **Phần tử đơn vị:** tồn tại \(e\in G\) sao cho với mọi \(a\in G\),
   \[
   e\ast a=a\ast e=a.
   \]
3. **Phần tử nghịch đảo:** với mỗi \(a\in G\), tồn tại \(a^{-1}\in G\) sao cho:
   \[
   a\ast a^{-1}=a^{-1}\ast a=e.
   \]
4. **Tính đóng:** với mọi \(a,b\in G\), \(a\ast b\in G\).

Tính đóng đã được đưa vào khi yêu cầu \(\ast:G\times G\rightarrow G\), nhưng vẫn cần kiểm tra khi chứng minh một cấu trúc cụ thể là nhóm.

Nhóm không yêu cầu phép toán phải giao hoán. Phép toán có thể cho kết quả khác nhau khi đổi thứ tự hai toán hạng.

## 3. Nhóm giao hoán (nhóm Abel)

Một nhóm \((G,\ast)\) được gọi là **nhóm giao hoán** nếu ngoài bốn tiên đề nhóm, phép toán còn thỏa:

\[
a\ast b=b\ast a\qquad\forall a,b\in G.
\]

Điều kiện này gọi là tính giao hoán.

Trong nhóm giao hoán, ta có thể đổi thứ tự các phần tử khi kết hợp chúng. Kết hợp với tính kết hợp, ta có thể đổi cả thứ tự lẫn cách đặt dấu ngoặc mà không thay đổi kết quả.

Ví dụ, với phép cộng số nguyên:

\[
(2+5)+7=2+(5+7)=14,
\]

và:

\[
2+5=5+2.
\]

Tính kết hợp cho phép thay đổi cách nhóm, còn tính giao hoán cho phép thay đổi thứ tự. Hai tính chất này khác nhau và cần được kiểm tra riêng.

## 4. Ký hiệu cộng trong nhóm giao hoán

Với nhóm giao hoán, người ta thường dùng ký hiệu cộng:

- Phép toán \(\ast\) được viết là \(+\).
- Phần tử đơn vị \(e\) được viết là \(0\).
- Phần tử nghịch đảo của \(a\) được viết là \(-a\).

Các tiên đề trở thành:

**Kết hợp**

\[
(a+b)+c=a+(b+c).
\]

**Đơn vị cộng**

\[
a+0=0+a=a.
\]

**Phần tử đối**

\[
a+(-a)=(-a)+a=0.
\]

**Giao hoán**

\[
a+b=b+a.
\]

Ký hiệu cộng không có nghĩa các phần tử nhất thiết phải là số. Một nhóm Abel có thể gồm vectơ, ma trận, lớp đồng dư hoặc các đối tượng trừu tượng khác. Ký hiệu này nhấn mạnh cấu trúc của phép toán.

## 5. Ví dụ cơ bản về nhóm giao hoán

### 5.1. Số nguyên với phép cộng

Cấu trúc \((\mathbb Z,+)\) là nhóm giao hoán:

- Tổng của hai số nguyên là số nguyên.
- Phép cộng có tính kết hợp.
- Phần tử đơn vị là \(0\).
- Nghịch đảo cộng của \(a\) là \(-a\).
- Phép cộng có tính giao hoán.

Ví dụ:

\[
8+(-8)=0,\qquad -3+3=0.
\]

Vì vậy \((\mathbb Z,+)\) là nhóm Abel.

Các cấu trúc \((\mathbb Q,+)\) và \((\mathbb R,+)\) cũng là nhóm Abel. Với mọi số hữu tỉ hoặc số thực \(a\), phần tử đối \(-a\) vẫn thuộc cùng tập.

### 5.2. Số nguyên chẵn với phép cộng

Tập các số nguyên chẵn:

\[
2\mathbb Z=\{\ldots,-4,-2,0,2,4,\ldots\}
\]

cùng phép cộng là nhóm Abel. Tổng hai số chẵn vẫn chẵn, phần tử đơn vị 0 là số chẵn, và phần tử đối của số chẵn vẫn chẵn.

Ví dụ \(6+(-10)=-4\in2\mathbb Z\).

### 5.3. Các lớp số dư với phép cộng modulo

Với số nguyên dương \(n\), xét tập các lớp đồng dư:

\[
\mathbb Z_n=\{[0],[1],\ldots,[n-1]\}.
\]

Định nghĩa phép cộng:

\[
[a]+[b]=[a+b].
\]

Phép toán này được định nghĩa tốt vì nếu thay đại diện bằng số đồng dư với nó, lớp của tổng không thay đổi.

Ta có:

- Tổng của hai lớp vẫn là một lớp trong \(\mathbb Z_n\).
- Phép cộng có tính kết hợp và giao hoán vì phép cộng số nguyên có hai tính chất đó.
- Phần tử đơn vị là \([0]\).
- Nghịch đảo của \([a]\) là \([-a]\), vì \([a]+[-a]=[0]\).

Do đó \((\mathbb Z_n,+)\) là nhóm Abel.

**Ví dụ modulo 5:**

\[
[3]+[4]=[7]=[2].
\]

Phần tử đối của \([3]\) là \([2]\), vì:

\[
[3]+[2]=[5]=[0].
\]

### 5.4. Vectơ với phép cộng

Các vectơ trong \(\mathbb R^n\) tạo thành nhóm Abel dưới phép cộng từng tọa độ:

\[
(x_1,\ldots,x_n)+(y_1,\ldots,y_n)
=(x_1+y_1,\ldots,x_n+y_n).
\]

Phần tử đơn vị là vectơ không:

\[
\mathbf 0=(0,\ldots,0),
\]

và phần tử đối của \(\mathbf x\) là:

\[
-\mathbf x=(-x_1,\ldots,-x_n).
\]

Ví dụ:

\[
(2,-1,4)+(3,5,-2)=(5,4,2).
\]

Phép cộng vectơ có tính kết hợp và giao hoán vì các phép cộng trên từng tọa độ có hai tính chất này.

### 5.5. Ma trận cùng kích thước với phép cộng

Tập tất cả ma trận \(m\times n\) trên một trường, với phép cộng từng phần tử tương ứng, là nhóm Abel. Ma trận không đóng vai trò đơn vị; ma trận đối thu được bằng cách đổi dấu mọi phần tử.

Điều kiện cùng kích thước rất quan trọng: hai ma trận chỉ cộng được theo phép toán này khi số hàng và số cột tương ứng bằng nhau.

## 6. Ví dụ không phải nhóm giao hoán

Để xác định một cấu trúc có phải nhóm hay không, chỉ cần tìm một tiên đề bị vi phạm là đủ bác bỏ.

### 6.1. Số tự nhiên với phép cộng

Nếu \(\mathbb N=\{0,1,2,\ldots\}\), phép cộng có tính đóng, kết hợp, giao hoán và có đơn vị 0. Tuy nhiên, phần tử đối của 3 là \(-3\), không thuộc \(\mathbb N\). Vì vậy \((\mathbb N,+)\) không phải nhóm.

Nó là một **monoid giao hoán**: có phép toán kết hợp và phần tử đơn vị, nhưng không yêu cầu mọi phần tử có nghịch đảo.

Nếu quy ước số tự nhiên bắt đầu từ 1, cấu trúc \((\{1,2,\ldots\},+)\) còn không có phần tử đơn vị trong tập.

### 6.2. Số nguyên với phép trừ

Phép trừ không có tính kết hợp:

\[
(8-3)-2=3,
\]

nhưng:

\[
8-(3-2)=7.
\]

Vì vậy \((\mathbb Z,-)\) không phải nhóm.

### 6.3. Số nguyên với phép nhân

Phép nhân trên \(\mathbb Z\) có tính đóng, kết hợp, giao hoán và có đơn vị 1. Nhưng phần tử 2 không có nghịch đảo nhân trong \(\mathbb Z\), vì không có số nguyên \(x\) nào thỏa \(2x=1\). Do đó \((\mathbb Z,\cdot)\) không phải nhóm.

### 6.4. Phép hợp thành hoán vị

Tập các hoán vị của một tập hữu hạn cùng phép hợp thành tạo thành một nhóm. Với ít nhất ba phần tử, nhóm này nói chung không giao hoán.

Chẳng hạn, trên \(\{1,2,3\}\), hoán vị đổi chỗ 1 và 2 không giao hoán với hoán vị đổi chỗ 2 và 3: thực hiện hai phép đổi chỗ theo hai thứ tự khác nhau có thể cho kết quả khác nhau.

Ví dụ này cho thấy một nhóm có thể có đầy đủ đơn vị và nghịch đảo mà vẫn không phải nhóm Abel.

## 7. Các tính chất suy ra từ tiên đề nhóm

Từ các tiên đề, ta có thể chứng minh một số tính chất hữu ích.

### 7.1. Phần tử đơn vị là duy nhất

Giả sử \(e\) và \(e'\) đều là phần tử đơn vị. Vì \(e\) là đơn vị:

\[
e\ast e'=e'.
\]

Vì \(e'\) là đơn vị:

\[
e\ast e'=e.
\]

Suy ra \(e=e'\). Do đó phần tử đơn vị là duy nhất.

### 7.2. Nghịch đảo của mỗi phần tử là duy nhất

Giả sử \(b\) và \(c\) đều là nghịch đảo của \(a\). Khi đó:

\[
b=b\ast e
=b\ast(a\ast c)
=(b\ast a)\ast c
=e\ast c=c.
\]

Ta đã dùng tính kết hợp và các điều kiện nghịch đảo để suy ra \(b=c\). Vì vậy mỗi phần tử có đúng một nghịch đảo.

### 7.3. Luật khử

Trong một nhóm, nếu:

\[
a\ast b=a\ast c,
\]

thì nhân hai vế bên trái với \(a^{-1}\):

\[
a^{-1}\ast(a\ast b)=a^{-1}\ast(a\ast c).
\]

Dùng tính kết hợp và đơn vị, suy ra \(b=c\). Đây là luật khử trái. Tương tự có luật khử phải.

Trong ký hiệu cộng:

\[
a+b=a+c\Rightarrow b=c.
\]

Luật khử là cơ sở để giải phương trình trong nhóm.

### 7.4. Phương trình có nghiệm duy nhất

Trong nhóm viết theo phép cộng, phương trình:

\[
a+x=b
\]

có nghiệm duy nhất:

\[
x=(-a)+b.
\]

Với nhóm Abel, ta cũng có thể viết \(x=b-a\). Trong nhóm không giao hoán, cần giữ đúng thứ tự: nghiệm của \(a\ast x=b\) là \(x=a^{-1}\ast b\), còn nghiệm của \(x\ast a=b\) là \(x=b\ast a^{-1}\).

## 8. Vai trò của phép cộng trong nhóm giao hoán

Phép cộng trong nhóm Abel mang lại bốn khả năng quan trọng.

### 8.1. Kết hợp nhiều đóng góp

Tính kết hợp cho phép chia một tổng lớn thành các nhóm nhỏ:

\[
(a_1+a_2)+(a_3+a_4)
=a_1+(a_2+(a_3+a_4)).
\]

Điều này hữu ích khi tổng hợp dữ liệu theo lô, theo phân vùng hoặc theo nhiều bước. Có thể tính tổng từng phần rồi cộng các kết quả để thu được tổng chung.

### 8.2. Không phụ thuộc thứ tự

Tính giao hoán cho phép đổi thứ tự các số hạng:

\[
a+b=b+a.
\]

Vì vậy, khi cộng các đóng góp độc lập, thứ tự xử lý không làm thay đổi kết quả toán học. Đây là tính chất hữu ích trong tổng hợp song song hoặc phân tán, miễn là cách biểu diễn và phép cộng thực tế bảo toàn đúng tính chất đó.

### 8.3. Có thể hoàn tác một đóng góp

Phần tử đối cho phép loại bỏ một đóng góp đã cộng:

\[
(a+b)+(-b)=a.
\]

Ví dụ, một bộ đếm cộng thêm 7 rồi cộng thêm \(-7\) sẽ trở về giá trị ban đầu nếu miền và phép toán cho phép các số âm.

Trong mô hình số lượng chỉ cho phép số không âm, không phải lúc nào cũng có thể hoàn tác bằng phép trừ mà vẫn nằm trong miền hợp lệ. Khi đó cấu trúc có thể chỉ là monoid, hoặc cần mở rộng miền trạng thái.

### 8.4. Phần tử không biểu thị “không đóng góp”

Phần tử đơn vị 0 cho phép biểu diễn một lô dữ liệu rỗng hoặc một nguồn không đóng góp:

\[
a+0=0+a=a.
\]

Điều này giúp thuật toán xử lý trường hợp không có dữ liệu mà không cần tạo một quy tắc cộng riêng.

## 9. Phép cộng lặp và bội nguyên

Trong nhóm Abel viết theo phép cộng, với \(a\in G\) và số nguyên \(k\), ta định nghĩa bội nguyên \(ka\):

- Nếu \(k>0\), \(ka\) là tổng của \(k\) bản sao của \(a\).
- Nếu \(k=0\), \(0a=0_G\), với \(0_G\) là phần tử đơn vị.
- Nếu \(k<0\), \(ka=(-k)(-a)\).

Ví dụ trong \(\mathbb Z_7\):

\[
3[2]=[2]+[2]+[2]=[6].
\]

Và:

\[
-[2]=[-2]=[5].
\]

Phép cộng lặp tạo liên hệ giữa nhóm và số học modulo, đồng thời là nền tảng cho các cấu trúc như nhóm cyclic.

## 10. Nhóm cyclic và ví dụ modulo

Một nhóm được gọi là **cyclic** nếu tồn tại phần tử \(g\) sao cho mọi phần tử trong nhóm đều là bội nguyên của \(g\) (theo ký hiệu cộng). Phần tử \(g\) được gọi là phần tử sinh.

Nhóm cộng \(\mathbb Z_n\) là cyclic, được sinh bởi \([1]\):

\[
[0],[1],[2],\ldots,[n-1]
\]

đều thu được bằng cách cộng \([1]\) với chính nó một số lần thích hợp.

Ví dụ trong \(\mathbb Z_5\):

\[
[0],\ [1],\ [1]+[1]=[2],\
[3],\ [4].
\]

Sau 5 lần cộng \([1]\), ta trở về \([0]\):

\[
5[1]=[5]=[0].
\]

Đây là mô hình toán học cho bộ đếm tuần hoàn có \(n\) trạng thái.

## 11. Nhóm Abel và các phép toán khác

Không phải mọi nhóm giao hoán đều được biểu diễn bằng phép cộng số thực.

- **XOR trên các chuỗi bit độ dài cố định:** phần tử đơn vị là chuỗi toàn 0; mỗi chuỗi là nghịch đảo của chính nó vì \(x\oplus x=0\). XOR có tính kết hợp và giao hoán, nên tạo thành nhóm Abel.
- **Các số thực khác 0 với phép nhân:** \((\mathbb R\setminus\{0\},\cdot)\) là nhóm Abel. Đơn vị là 1, nghịch đảo của \(a\) là \(1/a\).
- **Các số nguyên tố cùng nhau với mô-đun \(n\):** tập các lớp có đại diện nguyên tố cùng nhau với \(n\), dưới phép nhân modulo \(n\), tạo thành nhóm Abel. Mỗi phần tử có nghịch đảo nhân modulo \(n\).

Những ví dụ này cho thấy “nhóm giao hoán” mô tả cấu trúc tiên đề, còn phép cộng chỉ là một cách ký hiệu phổ biến.

## 12. Ứng dụng trong khoa học máy tính

### 12.1. Tổng hợp dữ liệu theo lô

Giả sử mỗi phân vùng dữ liệu tạo ra một tổng cục bộ. Nếu phép cộng có tính kết hợp và giao hoán, các phân vùng có thể được xử lý theo thứ tự bất kỳ rồi gộp kết quả. Phần tử đơn vị xử lý trường hợp phân vùng rỗng; phần tử đối có thể hỗ trợ hiệu chỉnh hoặc loại bỏ một đóng góp.

Đây là lý do các hệ thống xử lý dữ liệu thường yêu cầu phép gộp có tính kết hợp. Tính giao hoán giúp thứ tự hợp nhất linh hoạt hơn. Tuy nhiên, số dấu phẩy động có sai số làm tròn, nên phép cộng máy có thể không kết hợp chính xác như phép cộng trên \(\mathbb R\).

### 12.2. Bộ đếm tuần hoàn

Một bộ đếm có \(n\) trạng thái có thể dùng nhóm cộng \(\mathbb Z_n\). Mỗi lần tăng, trạng thái được cộng thêm \([1]\); khi vượt trạng thái cuối, nó quay về \([0]\).

Điều này xuất hiện trong chỉ số vòng đệm, lịch tuần hoàn, bộ đếm gói tin và số thứ tự modulo.

### 12.3. XOR và kiểm tra bit

XOR trên các chuỗi bit có thể dùng để kết hợp mặt nạ bit hoặc tính tổng chẵn lẻ. Vì \(x\oplus x=0\), áp dụng cùng một mặt nạ XOR hai lần sẽ khôi phục chuỗi ban đầu:

\[
(x\oplus k)\oplus k=x.
\]

Tính chất này giải thích một số phép biến đổi bit có thể tự đảo ngược. XOR không tự tạo ra một hệ mã hóa an toàn; an toàn mật mã cần các thành phần và phân tích riêng.

### 12.4. Hiệu chỉnh đóng góp

Trong một hệ thống ghi nhận tổng số sự kiện, nếu một sự kiện đã được cộng vào tổng nhưng sau đó bị xác định là không hợp lệ, có thể cộng phần tử đối để hiệu chỉnh. Cách làm này cần bảo đảm sự kiện được áp dụng và hoàn tác đúng một lần, đồng thời trạng thái trung gian luôn hợp lệ.

## 13. Quy trình kiểm tra một nhóm giao hoán

Khi được cho tập \(G\) và phép toán \(\ast\), hãy kiểm tra theo trình tự:

1. **Kiểm tra miền:** \(G\) có khác rỗng và phép toán có xác định cho mọi cặp phần tử không?
2. **Kiểm tra tính đóng:** kết quả của hai phần tử bất kỳ có còn thuộc \(G\) không?
3. **Kiểm tra kết hợp:** chứng minh \((a\ast b)\ast c=a\ast(b\ast c)\) cho mọi bộ ba.
4. **Tìm đơn vị:** xác định \(e\) sao cho \(e\ast a=a\ast e=a\).
5. **Tìm nghịch đảo:** với mỗi \(a\), tìm phần tử \(a^{-1}\) sao cho hai phép hợp thành theo hai phía đều cho \(e\).
6. **Kiểm tra giao hoán:** chứng minh \(a\ast b=b\ast a\) cho mọi cặp.

Nếu một bước thất bại, cấu trúc không phải nhóm hoặc không phải nhóm giao hoán. Với tập hữu hạn, có thể lập bảng Cayley để kiểm tra các kết quả phép toán, nhưng tính kết hợp vẫn phải được kiểm tra hoặc suy ra từ một cấu trúc đã biết.

## 14. Những lỗi thường gặp

| Lỗi | Vì sao sai | Cách khắc phục |
|---|---|---|
| Chỉ kiểm tra giao hoán và kết luận là nhóm | Còn cần kết hợp, đơn vị, nghịch đảo và tính đóng | Kiểm tra đủ bốn tiên đề nhóm rồi mới xét giao hoán |
| Nhầm tính kết hợp với tính giao hoán | Đổi cách nhóm khác với đổi thứ tự | Viết riêng hai đẳng thức |
| Cho rằng mọi phép toán cộng đều tạo nhóm | Tập có thể thiếu phần tử đối hoặc phần tử đơn vị | Kiểm tra miền và phần tử đối |
| Dùng số tự nhiên làm nhóm cộng | Số dương không có phần tử đối trong tập | Mở rộng sang số nguyên hoặc xác định cấu trúc monoid |
| Cho rằng phép trừ có tính kết hợp | \((a-b)-c\) nói chung khác \(a-(b-c)\) | Thử một bộ giá trị hoặc chứng minh đại số |
| Quên nghịch đảo phải thuộc \(G\) | Nghịch đảo ở ngoài tập không đáp ứng tiên đề | Kiểm tra đóng của cả phần tử đối |
| Coi mọi nhóm đều giao hoán | Phép hợp thành hoán vị có thể không giao hoán | Phân biệt nhóm tổng quát và nhóm Abel |
| Bỏ qua sai số số thực trong chương trình | Phép cộng dấu phẩy động có thể không kết hợp chính xác | Phân tích mô hình số học và sai số làm tròn |

## 15. Bài tập tự kiểm tra

**Câu 1.** Nêu bốn tiên đề của một nhóm và điều kiện bổ sung để nhóm là nhóm giao hoán.

**Câu 2.** Chứng minh \((\mathbb Z,+)\) là nhóm Abel.

**Câu 3.** Vì sao \((\mathbb N,+)\), với \(\mathbb N=\{0,1,2,\ldots\}\), không phải nhóm?

**Câu 4.** Xác định phần tử đơn vị và nghịch đảo cộng của \([4]\) trong \(\mathbb Z_9\).

**Câu 5.** Phép cộng ma trận cùng kích thước có tạo thành nhóm Abel không? Nêu phần tử đơn vị và phần tử đối.

**Câu 6.** Giải thích vì sao phép hợp thành hoán vị tạo thành nhóm nhưng nói chung không giao hoán.

**Câu 7.** Vì sao tính kết hợp và giao hoán hữu ích khi tổng hợp dữ liệu từ nhiều phân vùng?

### Gợi ý đáp án

1. Tính đóng, kết hợp, có đơn vị, mỗi phần tử có nghịch đảo; nhóm giao hoán còn cần \(a\ast b=b\ast a\).
2. Tổng số nguyên là số nguyên; phép cộng kết hợp và giao hoán; đơn vị là 0; nghịch đảo của \(a\) là \(-a\).
3. Số 3 không có nghịch đảo cộng trong \(\mathbb N\), vì \(-3\notin\mathbb N\).
4. Đơn vị là \([0]\); nghịch đảo của \([4]\) là \([5]\), vì \([4]+[5]=[9]=[0]\).
5. Có. Đơn vị là ma trận không cùng kích thước; phần tử đối thu được bằng cách đổi dấu từng phần tử.
6. Hoán vị có phép hợp thành kết hợp, có hoán vị đồng nhất và mỗi hoán vị có hoán vị ngược. Hai phép đổi chỗ khác nhau có thể cho kết quả khác khi đổi thứ tự hợp thành.
7. Tính kết hợp cho phép nhóm kết quả cục bộ; tính giao hoán cho phép đổi thứ tự xử lý; đơn vị xử lý phân vùng rỗng. Phần tử đối có thể hỗ trợ hiệu chỉnh đóng góp.

## Kết luận

Nhóm giao hoán là tập hợp khác rỗng cùng phép toán hai ngôi có tính đóng, kết hợp, có phần tử đơn vị, có nghịch đảo cho mọi phần tử và có thêm tính giao hoán. Khi dùng ký hiệu cộng, phần tử đơn vị được viết là 0 và nghịch đảo của \(a\) là \(-a\). Số nguyên, lớp số dư modulo, vectơ và ma trận cùng phép cộng là những ví dụ tiêu biểu. Cấu trúc nhóm Abel giải thích cách kết hợp, đổi thứ tự, thêm phần tử trung hòa và hoàn tác đóng góp; đây là nền tảng hữu ích khi mô hình hóa phép tổng hợp và trạng thái trong khoa học máy tính.
