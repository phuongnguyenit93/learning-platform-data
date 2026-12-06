# Ứng dụng vào điều kiện, mặt nạ bit và mạch số

Đại số Boolean không chỉ là cách viết các mệnh đề đúng và sai. Trong chương trình, nó giúp kết hợp điều kiện để quyết định một nhánh có được thực hiện hay không. Ở mức biểu diễn dữ liệu, các phép toán Boolean trên từng bit cho phép lưu nhiều cờ trong một số nguyên và cập nhật chúng bằng mặt nạ bit. Trong phần cứng, cùng các phép toán đó được hiện thực bằng cổng logic để tạo thành mạch số.

Ba ứng dụng này dùng chung nền tảng \(0/1\), nhưng làm việc ở các mức khác nhau: điều kiện chương trình thao tác với giá trị logic; mặt nạ bit thao tác với từng vị trí nhị phân của một từ máy; mạch số biến các tín hiệu nhị phân thành đầu ra hoặc trạng thái kế tiếp. Phân biệt đúng các mức này giúp tránh lỗi điều kiện, lỗi thao tác bit và lỗi thiết kế mạch.

## 1. Ôn lại các phép toán Boolean

Một biến Boolean chỉ nhận một trong hai giá trị:

\[
\mathbb B=\{0,1\},
\]

trong đó 0 biểu thị sai và 1 biểu thị đúng.

Ba phép toán cơ bản là:

- **NOT**: đảo giá trị, ký hiệu \(\neg A\).
- **AND**: đúng khi cả hai đầu vào đúng, ký hiệu \(A\land B\).
- **OR**: đúng khi ít nhất một đầu vào đúng, ký hiệu \(A\lor B\).

| \(A\) | \(B\) | \(\neg A\) | \(A\land B\) | \(A\lor B\) | \(A\oplus B\) |
|---:|---:|---:|---:|---:|---:|
| 0 | 0 | 1 | 0 | 0 | 0 |
| 0 | 1 | 1 | 0 | 1 | 1 |
| 1 | 0 | 0 | 0 | 1 | 1 |
| 1 | 1 | 0 | 1 | 1 | 0 |

XOR bằng 1 khi hai đầu vào khác nhau. Đây là phép toán quan trọng trong mặt nạ bit và mạch cộng.

Một số luật đại số hữu ích:

\[
\neg(\neg A)=A
\]

\[
A\land1=A,\qquad A\lor0=A
\]

\[
A\land0=0,\qquad A\lor1=1
\]

\[
\neg(A\land B)=\neg A\lor\neg B
\]

\[
\neg(A\lor B)=\neg A\land\neg B.
\]

Hai đẳng thức cuối là luật De Morgan, thường được dùng để biến đổi và đơn giản hóa điều kiện.

## 2. Kết hợp điều kiện trong chương trình

Một điều kiện chương trình có thể được xem là một hàm Boolean: nhận trạng thái hoặc dữ liệu đầu vào rồi trả lời đúng/sai. Các phép AND, OR và NOT giúp ghép những điều kiện nhỏ thành một quy tắc quyết định lớn hơn.

Ví dụ, một thao tác chỉ được phép nếu người dùng đã đăng nhập và có quyền:

\[
Allowed=Authenticated\land HasPermission.
\]

| Đã đăng nhập | Có quyền | Được phép |
|---:|---:|---:|
| 0 | 0 | 0 |
| 0 | 1 | 0 |
| 1 | 0 | 0 |
| 1 | 1 | 1 |

Trong mã giả:

~~~text
if authenticated AND hasPermission:
    performAction()
~~~

Điều kiện ghép phải phản ánh đúng quy tắc nghiệp vụ. Nếu chỉ kiểm tra một trong hai điều kiện bằng OR, chương trình sẽ cho phép cả người chưa đăng nhập nhưng có cờ quyền, hoặc người đã đăng nhập nhưng không có quyền.

### 2.1. AND: mọi điều kiện đều phải đúng

AND phù hợp khi tất cả yêu cầu đều bắt buộc:

\[
CanSubmit=HasForm\land IsValid\land IsBeforeDeadline.
\]

Chỉ khi biểu mẫu tồn tại, dữ liệu hợp lệ và còn hạn thì thao tác gửi mới được cho phép.

### 2.2. OR: chỉ cần một điều kiện đúng

OR phù hợp khi có nhiều cách độc lập để thỏa một yêu cầu:

\[
CanRecover=HasEmail\lor HasRecoveryPhone.
\]

Người dùng có thể khôi phục tài khoản nếu có email hoặc số điện thoại khôi phục.

### 2.3. NOT: phủ định một điều kiện

NOT đảo trạng thái của một điều kiện:

\[
IsUnavailable=\neg IsAvailable.
\]

Trong chương trình, phủ định một biểu thức phức tạp cần chú ý luật De Morgan. Ví dụ:

\[
\neg(A\land B)\equiv(\neg A)\lor(\neg B).
\]

“Không phải cả A và B đều đúng” có nghĩa là ít nhất một trong hai điều kiện sai; nó không có nghĩa cả hai đều sai.

### 2.4. XOR: đúng chính xác một trong hai

XOR phù hợp khi hai lựa chọn phải khác nhau:

\[
ExactlyOne=A\oplus B.
\]

Ví dụ, một biểu mẫu yêu cầu chọn đúng một trong hai phương thức nhận thông báo. Nếu cả hai cùng được chọn hoặc không chọn phương thức nào, điều kiện XOR trả về sai.

## 3. Điều kiện ngắn mạch và thứ tự đánh giá

Trong nhiều ngôn ngữ lập trình, toán tử AND và OR logic có thể dùng cơ chế **đánh giá ngắn mạch**:

- Với AND, nếu vế trái sai thì toàn biểu thức chắc chắn sai; vế phải không cần đánh giá.
- Với OR, nếu vế trái đúng thì toàn biểu thức chắc chắn đúng; vế phải không cần đánh giá.

Ví dụ trong Java:

~~~java
if (user != null && user.isActive()) {
    process(user);
}
~~~

Nếu user bằng null, vế trái sai nên user.isActive() không được gọi. Nhờ đó tránh truy cập phương thức trên tham chiếu null.

Ngược lại, toán tử AND bitwise và OR bitwise trên các giá trị số nguyên là phép toán trên từng bit. Trong Java, toán tử & và | cũng có thể áp dụng cho Boolean nhưng luôn đánh giá cả hai vế, không ngắn mạch. Vì vậy, hãy chọn toán tử theo đúng ý nghĩa:

| Mục đích | AND | OR | NOT |
|---|---|---|---|
| Điều kiện Boolean có ngắn mạch trong Java | && | \|\| | ! |
| Thao tác trên từng bit số nguyên | & | \| | ~ |

Không nên thay && bằng & trong điều kiện có vế phải phụ thuộc vào việc vế trái đã kiểm tra an toàn hay chưa.

## 4. Mặt nạ bit là gì?

Một số nguyên có thể được xem như một dãy bit. **Mặt nạ bit** (bitmask) là một mẫu bit dùng để chọn, kiểm tra hoặc thay đổi một số vị trí trong dãy đó.

Ví dụ, xét một từ 8 bit:

\[
x=00101101_2.
\]

Các vị trí bit được đánh số từ phải sang trái, bắt đầu ở 0:

| Vị trí | 7 | 6 | 5 | 4 | 3 | 2 | 1 | 0 |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Giá trị bit | 0 | 0 | 1 | 0 | 1 | 1 | 0 | 1 |

Bit ở vị trí \(i\) có trọng số \(2^i\). Vì vậy:

\[
00101101_2=2^5+2^3+2^2+2^0=45.
\]

Mặt nạ chỉ chọn bit 2 có dạng:

\[
00000100_2.
\]

Mặt nạ có thể được tạo bằng cách dịch bit 1 sang trái \(i\) vị trí:

\[
mask=1\ll i=2^i.
\]

## 5. Các phép toán bitwise cơ bản

Các phép toán bitwise thực hiện độc lập trên từng cặp bit ở cùng vị trí.

### 5.1. AND bitwise

| Bit A | Bit B | A AND B |
|---:|---:|---:|
| 0 | 0 | 0 |
| 0 | 1 | 0 |
| 1 | 0 | 0 |
| 1 | 1 | 1 |

AND với mặt nạ giữ lại các bit được chọn và xóa các bit còn lại:

\[
x\ \&\ mask.
\]

Ví dụ:

~~~text
    00101101
AND 00001100
  = 00001100
~~~

Kết quả chỉ giữ lại các bit 2 và 3 của giá trị ban đầu.

### 5.2. OR bitwise

OR trả về 1 tại vị trí nếu ít nhất một trong hai bit bằng 1. OR với mặt nạ dùng để bật các bit được chọn:

\[
x\ |\ mask.
\]

Ví dụ:

~~~text
    00100001
 OR 00001100
  = 00101101
~~~

### 5.3. XOR bitwise

XOR trả về 1 khi hai bit khác nhau. XOR với mặt nạ sẽ đảo các bit có mặt nạ bằng 1:

\[
x\oplus mask.
\]

Ví dụ:

~~~text
    00101101
XOR 00001100
  = 00100001
~~~

Áp dụng XOR cùng một mặt nạ hai lần sẽ khôi phục giá trị ban đầu:

\[
(x\oplus mask)\oplus mask=x.
\]

### 5.4. NOT bitwise

NOT bitwise đảo tất cả bit trong kiểu dữ liệu:

\[
\sim x.
\]

Khác với NOT Boolean chỉ đảo một giá trị logic, NOT bitwise đảo toàn bộ bit của số nguyên. Với kiểu số có dấu theo biểu diễn bù hai, kết quả còn phụ thuộc độ rộng kiểu và cách diễn giải số có dấu.

## 6. Bật, tắt, đảo và kiểm tra một bit

Giả sử \(x\) là một giá trị bit và \(i\) là vị trí cần thao tác. Tạo mặt nạ:

\[
mask=1\ll i.
\]

Sau đó dùng bốn mẫu sau:

| Thao tác | Biểu thức | Ý nghĩa |
|---|---|---|
| Bật bit \(i\) | \(x\ |\ mask\) | Đặt bit \(i\) thành 1 |
| Tắt bit \(i\) | \(x\ \&\ \sim mask\) | Đặt bit \(i\) thành 0 |
| Đảo bit \(i\) | \(x\oplus mask\) | Đổi 0 thành 1 hoặc 1 thành 0 |
| Kiểm tra bit \(i\) | \((x\ \&\ mask)\ne0\) | Xác định bit \(i\) có đang bằng 1 |

Ví dụ với \(x=00101101_2\), thao tác trên bit 2:

- Bật bit 2: \(00101101\ |\ 00000100=00101101\), vì bit đó đã bằng 1.
- Tắt bit 2: \(00101101\ \&\ 11111011=00101001\).
- Đảo bit 2: \(00101101\oplus00000100=00101001\).
- Kiểm tra bit 2: \(x\ \&\ 00000100=00000100\ne0\), nên bit đang bật.

## 7. Ví dụ cài đặt mặt nạ bit

Ví dụ Java dưới đây lưu các quyền đọc, ghi và thực thi trong ba bit thấp:

~~~java
final int READ    = 1 << 0; // 0001
final int WRITE   = 1 << 1; // 0010
final int EXECUTE = 1 << 2; // 0100

int permissions = 0;

// Bật quyền đọc và ghi
permissions |= READ | WRITE;

// Kiểm tra có quyền đọc hay không
boolean canRead = (permissions & READ) != 0;

// Tắt quyền ghi
permissions &= ~WRITE;

// Đảo trạng thái quyền thực thi
permissions ^= EXECUTE;
~~~

Các quyền được lưu trong cùng một số nguyên. Nếu READ và WRITE cùng bật, giá trị nhị phân là 0011.

### 7.1. Kiểm tra một nhóm bit

Muốn kiểm tra tất cả bit trong mặt nạ đều đang bật, so sánh kết quả AND với chính mặt nạ:

\[
(permissions\ \&\ required)=required.
\]

Ví dụ:

~~~java
int required = READ | WRITE;
boolean hasAll = (permissions & required) == required;
~~~

Muốn kiểm tra có ít nhất một bit trong nhóm được bật:

\[
(permissions\ \&\ options)\ne0.
\]

Hai phép kiểm tra có ý nghĩa khác nhau. So sánh khác 0 chỉ yêu cầu có một bit chung; so sánh bằng mặt nạ yêu cầu mọi bit được chọn đều có mặt.

### 7.2. Mặt nạ nhiều bit

Mặt nạ không nhất thiết chỉ có một bit 1. Ví dụ:

\[
mask=00001111_2
\]

chọn bốn bit thấp. AND với mặt nạ này lấy giá trị của bốn bit thấp; OR với mặt nạ này bật cả bốn bit thấp; AND với phần bù của mặt nạ sẽ xóa cả bốn bit đó.

## 8. Dịch bit và thao tác nhóm bit

Dịch trái \(x\ll k\) di chuyển các bit sang trái \(k\) vị trí, tương ứng nhân với \(2^k\) trong điều kiện không bị mất bit và không xét tràn theo kiểu dữ liệu:

\[
x\ll k\approx x\cdot2^k.
\]

Dịch phải số học thường giữ bit dấu; dịch phải logic điền 0 ở bên trái. Cú pháp cụ thể tùy ngôn ngữ. Trong Java:

- x << k: dịch trái.
- x >> k: dịch phải có giữ dấu.
- x >>> k: dịch phải điền 0.

Ví dụ:

~~~text
00101100 << 2 = 10110000
00101100 >> 2 = 00001011
~~~

Các phép dịch hữu ích khi tách trường bit, đóng gói nhiều giá trị nhỏ vào một từ và giải mã định dạng nhị phân.

Khi dùng kiểu số có độ rộng cố định, cần kiểm tra:

- Chỉ số bit có nằm trong phạm vi hợp lệ không.
- Bit bị đẩy ra ngoài có bị mất không.
- Kiểu số có dấu hay không.
- Ngôn ngữ xử lý số âm và phép dịch như thế nào.

## 9. Biểu diễn tập hợp bằng bitmask

Giả sử tập nền có \(m\) phần tử:

\[
U=\{u_0,u_1,\ldots,u_{m-1}\}.
\]

Ta có thể biểu diễn một tập con \(S\subseteq U\) bằng số nguyên có \(m\) bit. Bit \(i\) bằng 1 nếu \(u_i\in S\), và bằng 0 nếu không.

Ví dụ, với:

\[
U=\{A,B,C,D\},
\]

bitmask \(1010_2\) biểu diễn tập \(\{B,D\}\) nếu bit thấp nhất ứng với \(A\).

Các phép toán tập hợp trở thành phép toán bit:

| Phép tập hợp | Phép bit |
|---|---|
| Hợp \(S\cup T\) | OR |
| Giao \(S\cap T\) | AND |
| Hiệu \(S\setminus T\) | AND với NOT của mặt nạ \(T\) |
| Hiệu đối xứng \(S\triangle T\) | XOR |
| Bù \(U\setminus S\) | NOT trong đúng \(m\) bit |

Ví dụ:

~~~text
S = 1010
T = 1100

S OR T  = 1110   // hợp
S AND T = 1000   // giao
S XOR T = 0110   // hiệu đối xứng
~~~

Khi lấy bù trong tập nền có \(m\) phần tử, phải giới hạn kết quả còn đúng \(m\) bit. NOT trên một kiểu số nguyên thường đảo cả độ rộng kiểu, không chỉ \(m\) bit đang dùng.

Bitmask đặc biệt hữu ích khi tập nền nhỏ, chẳng hạn tập quyền, tập thuộc tính, trạng thái đã thăm hoặc các tập con trong quy hoạch động.

## 10. Đại số Boolean trong mạch số

Trong mạch số, mỗi tín hiệu logic được mô hình hóa bằng 0 hoặc 1. Cổng logic thực hiện một phép toán Boolean; kết nối các cổng tạo thành mạch.

### 10.1. Các cổng cơ bản

- **NOT gate:** có một đầu vào, đảo tín hiệu.
- **AND gate:** đầu ra 1 khi tất cả đầu vào bằng 1.
- **OR gate:** đầu ra 1 khi ít nhất một đầu vào bằng 1.
- **XOR gate:** đầu ra 1 khi hai đầu vào khác nhau.
- **NAND/NOR:** lần lượt là phủ định của AND/OR.

| Cổng | Biểu thức đầu ra |
|---|---|
| NOT | \(Y=\neg A\) |
| AND | \(Y=A\land B\) |
| OR | \(Y=A\lor B\) |
| XOR | \(Y=A\oplus B\) |
| NAND | \(Y=\neg(A\land B)\) |
| NOR | \(Y=\neg(A\lor B)\) |

NAND và NOR là cổng phổ dụng: chỉ dùng một loại cổng trong mỗi thiết kế cũng có thể xây dựng mọi hàm Boolean hữu hạn.

### 10.2. Mạch tổ hợp

**Mạch tổ hợp** là mạch mà đầu ra chỉ phụ thuộc vào đầu vào hiện tại, không phụ thuộc lịch sử đầu vào trước đó.

Ví dụ bộ chọn hai ngõ vào (2-to-1 multiplexer) có hai dữ liệu \(D_0,D_1\), một tín hiệu chọn \(S\) và đầu ra:

\[
Y=(\neg S\land D_0)\lor(S\land D_1).
\]

| \(S\) | \(D_0\) | \(D_1\) | \(Y\) |
|---:|---:|---:|---:|
| 0 | 0 | 0 | 0 |
| 0 | 0 | 1 | 0 |
| 0 | 1 | 0 | 1 |
| 0 | 1 | 1 | 1 |
| 1 | 0 | 0 | 0 |
| 1 | 0 | 1 | 1 |
| 1 | 1 | 0 | 0 |
| 1 | 1 | 1 | 1 |

Khi \(S=0\), \(Y=D_0\); khi \(S=1\), \(Y=D_1\). Biểu thức Boolean và bảng giá trị mô tả cùng một hành vi.

### 10.3. Bộ cộng bán phần

Bộ cộng bán phần (half adder) cộng hai bit \(A,B\), tạo bit tổng \(S\) và bit nhớ \(C\):

\[
S=A\oplus B,\qquad C=A\land B.
\]

| \(A\) | \(B\) | Tổng \(S\) | Nhớ \(C\) |
|---:|---:|---:|---:|
| 0 | 0 | 0 | 0 |
| 0 | 1 | 1 | 0 |
| 1 | 0 | 1 | 0 |
| 1 | 1 | 0 | 1 |

XOR tạo bit tổng vì tổng của hai bit bằng 1 khi chúng khác nhau. AND tạo bit nhớ vì chỉ có trường hợp \(1+1\) sinh nhớ 1.

### 10.4. Mạch tuần tự

Khác với mạch tổ hợp, **mạch tuần tự** có trạng thái lưu trữ. Đầu ra hoặc trạng thái kế tiếp phụ thuộc vào trạng thái hiện tại và đầu vào:

\[
State_{next}=F(State_{current},Input).
\]

Các phần tử nhớ như latch và flip-flop lưu bit qua các chu kỳ đồng hồ. Đại số Boolean mô tả hàm đầu ra và hàm chuyển trạng thái, còn mô hình thời gian giúp xác định khi nào trạng thái được cập nhật.

## 11. Từ điều kiện đến mạch và ngược lại

Một yêu cầu logic có thể được chuyển thành biểu thức Boolean, bảng giá trị rồi thành mạch cổng. Quy trình điển hình:

1. Xác định tín hiệu đầu vào và ý nghĩa 0/1 của từng tín hiệu.
2. Viết quy tắc đầu ra bằng ngôn ngữ tự nhiên.
3. Chuyển quy tắc thành biểu thức Boolean.
4. Lập bảng giá trị để kiểm tra mọi tổ hợp đầu vào.
5. Rút gọn biểu thức bằng luật Boolean nếu cần giảm số cổng.
6. Chuyển biểu thức thành sơ đồ cổng logic.
7. Kiểm tra lại mạch bằng bảng giá trị hoặc mô phỏng.

Ví dụ, một cảnh báo bật khi cửa mở \(D=1\) và hệ thống đang được kích hoạt \(A=1\), trừ khi chế độ bảo trì \(M=1\):

\[
Alarm=D\land A\land\neg M.
\]

Bảng giá trị có 8 dòng vì có ba biến. Cảnh báo chỉ bật ở dòng \(D=1,A=1,M=0\). Mạch tương ứng gồm cổng NOT cho \(M\), sau đó AND ba tín hiệu \(D,A,\neg M\) (hoặc ghép các cổng AND hai đầu vào).

## 12. Các luật Boolean để đơn giản hóa điều kiện và mạch

Một biểu thức Boolean có thể có nhiều dạng nhưng cùng bảng giá trị. Các luật sau thường được dùng để rút gọn:

**Lũy đẳng**

\[
A\land A=A,\qquad A\lor A=A.
\]

**Bù**

\[
A\land\neg A=0,\qquad A\lor\neg A=1.
\]

**Phân phối**

\[
A\land(B\lor C)=(A\land B)\lor(A\land C),
\]

\[
A\lor(B\land C)=(A\lor B)\land(A\lor C).
\]

**Hấp thụ**

\[
A\lor(A\land B)=A,
\]

\[
A\land(A\lor B)=A.
\]

**De Morgan**

\[
\neg(A\land B)=\neg A\lor\neg B,
\]

\[
\neg(A\lor B)=\neg A\land\neg B.
\]

Ví dụ:

\[
(A\land B)\lor(A\land\neg B)
=A\land(B\lor\neg B)
=A.
\]

Biểu thức ban đầu cần hai cổng AND và một cổng OR, trong khi biểu thức rút gọn chỉ cần nối trực tiếp tín hiệu \(A\). Trong phần mềm, biểu thức ngắn hơn cũng có thể dễ đọc hơn, nhưng không nên tối giản đến mức làm mất ý nghĩa nghiệp vụ.

## 13. Lưu ý khi triển khai bitmask

Bitmask nhỏ gọn và nhanh, nhưng cần tuân thủ một số quy ước:

1. **Đánh số bit nhất quán:** ghi rõ bit 0 là bit thấp nhất hay dùng một quy ước khác.
2. **Giới hạn độ rộng:** nếu chỉ dùng \(m\) bit, cần che các bit ngoài phạm vi khi lấy bù.
3. **Kiểm tra chỉ số:** không dịch theo một vị trí ngoài độ rộng kiểu hoặc ngoài tập bit được quy định.
4. **Chú ý số có dấu:** dịch phải số học và logic có hành vi khác nhau.
5. **Dùng ngoặc:** biểu thức \((flags\ \&\ mask)\ne0\) tránh nhầm thứ tự ưu tiên.
6. **Không trộn Boolean với số nguyên tùy tiện:** kiểu Boolean và kiểu bit có quy tắc khác nhau.
7. **Định nghĩa quyền rõ ràng:** tên hằng cho từng bit giúp tránh các số ma thuật khó đọc.

Riêng trong Java, số bit dùng để dịch được lấy từ 5 bit thấp của toán hạng dịch với kiểu int và 6 bit thấp với kiểu long. Vì vậy, dịch int đi 32 vị trí thực tế giống dịch 0 vị trí; chương trình phải tự kiểm tra chỉ số nếu yêu cầu vị trí nằm trong khoảng 0 đến 31. Bit cao nhất của int là bit dấu nên mặt nạ tại vị trí 31 có giá trị âm khi diễn giải như số có dấu, dù phép AND/OR/XOR trên bit vẫn hoạt động. Với mặt nạ 64 bit, nên tạo bằng 1L dịch trái và kiểm tra vị trí trong khoảng 0 đến 63.

Ví dụ kiểm tra bit trong Java nên viết:

~~~java
boolean enabled = (flags & ENABLED_MASK) != 0;
~~~

Không nên bỏ ngoặc và dựa vào thứ tự ưu tiên của toán tử nếu biểu thức có nhiều phép so sánh hoặc phép bit.

## 14. Những lỗi thường gặp

| Lỗi | Vì sao sai | Cách khắc phục |
|---|---|---|
| Dùng OR khi tất cả điều kiện đều bắt buộc | Chỉ một điều kiện đúng đã làm cả biểu thức đúng | Dùng AND |
| Nhầm XOR với OR | XOR trả về 0 khi cả hai đầu vào cùng bằng 1 | Kiểm tra trường hợp cả hai đều đúng |
| Nhầm phép AND bitwise với AND logic | Một phép thao tác bit, một phép logic có thể ngắn mạch | Chọn toán tử theo kiểu dữ liệu và ý nghĩa |
| Bật bit bằng XOR | Nếu bit đã bật, XOR sẽ tắt nó | Dùng OR để bảo đảm bit được bật |
| Tắt bit bằng OR với NOT mask | Cách này có thể bật nhiều bit ngoài ý muốn | Dùng AND với phần bù mặt nạ |
| Kiểm tra nhóm bit chỉ bằng kết quả khác 0 | Chỉ bảo đảm có ít nhất một bit được bật | So sánh với toàn bộ mặt nạ nếu cần tất cả bit |
| Dùng NOT số nguyên như NOT Boolean | NOT bitwise đảo toàn bộ bit của kiểu số | Dùng phép phủ định logic cho Boolean, NOT bitwise cho số nguyên |
| Quên giới hạn bit khi lấy bù tập hợp | NOT đảo cả độ rộng kiểu máy | AND với mặt nạ gồm đúng \(m\) bit |
| Không xét dấu khi dịch bit | Dịch phải số học có thể điền bit dấu | Chọn dịch logic hoặc kiểu không dấu phù hợp |
| Coi mạch tuần tự như mạch tổ hợp | Đầu ra có thể phụ thuộc trạng thái đã lưu | Mô hình hóa trạng thái hiện tại và trạng thái kế tiếp |

## 15. Bài tập tự kiểm tra

**Câu 1.** Viết điều kiện Boolean để một thao tác chỉ được thực hiện khi người dùng đã đăng nhập, có quyền và tài khoản chưa bị khóa.

**Câu 2.** Phân biệt OR và XOR bằng trường hợp cả hai đầu vào đều bằng 1.

**Câu 3.** Với \(x=00101101_2\), hãy bật bit 1, tắt bit 3 và đảo bit 5. Viết kết quả sau mỗi thao tác, thực hiện độc lập trên giá trị ban đầu.

**Câu 4.** Viết biểu thức kiểm tra tất cả các bit trong mặt nạ REQUIRED đều đang bật trong FLAGS.

**Câu 5.** Một tập nền có bốn phần tử \(U=\{A,B,C,D\}\). Nếu bit 0 ứng với A, bit 1 ứng với B, bit 2 ứng với C, bit 3 ứng với D, bitmask \(1010_2\) biểu diễn tập con nào?

**Câu 6.** Viết biểu thức Boolean của bộ chọn 2-to-1 có đầu vào \(D_0,D_1\), tín hiệu chọn \(S\).

**Câu 7.** Viết hai đầu ra tổng và nhớ của bộ cộng bán phần.

**Câu 8.** Vì sao điều kiện user khác null và user.isActive() với toán tử AND ngắn mạch an toàn hơn việc dùng AND không ngắn mạch trong Java?

### Gợi ý đáp án

1. \(Allowed=Authenticated\land HasPermission\land\neg IsLocked\).
2. OR cho 1 khi \(A=B=1\); XOR cho 0 vì hai đầu vào giống nhau.
3. Bật bit 1: \(00101111_2\). Tắt bit 3: \(00100101_2\). Đảo bit 5: \(00001101_2\).
4. \((FLAGS\ \&\ REQUIRED)=REQUIRED\).
5. \(\{B,D\}\).
6. \(Y=(\neg S\land D_0)\lor(S\land D_1)\).
7. \(Sum=A\oplus B\), \(Carry=A\land B\).
8. Nếu user là null, vế trái sai nên phép AND ngắn mạch không đánh giá user.isActive(); nhờ đó tránh truy cập tham chiếu null.

## Kết luận

Đại số Boolean được dùng ở ba mức gắn kết: kết hợp điều kiện để điều khiển chương trình, thao tác các bit bằng mặt nạ và xây dựng mạch số từ cổng logic. AND, OR, NOT và XOR có ý nghĩa thống nhất trong mô hình \(0/1\), nhưng cách dùng trong điều kiện, số nguyên và phần cứng cần được phân biệt. Khi thiết kế, hãy lập biểu thức và bảng giá trị để xác nhận quy tắc; khi dùng bitmask, xác định rõ vị trí và độ rộng bit; khi thiết kế mạch, phân biệt mạch tổ hợp với mạch tuần tự. Những bước này giúp mô hình hóa và kiểm tra hành vi logic một cách có hệ thống.
