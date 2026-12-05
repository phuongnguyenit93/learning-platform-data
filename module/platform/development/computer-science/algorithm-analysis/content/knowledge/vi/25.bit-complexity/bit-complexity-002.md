# Cộng, so sánh và dịch bit trên số nguyên nhiều từ máy

Trong mô-đun COMPUTER_SCIENCE_ALGORITHM_ANALYSIS, ta phân tích tính đúng đắn, thời gian và bộ nhớ của thuật toán bằng ký pháp tiệm cận, vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất. Nội dung còn bao gồm cận dưới, độ khó, thuật toán song song, chi phí I/O và đo thực nghiệm để đánh giá giải pháp theo quy mô đầu vào.

Bài học này thuộc chương **Độ phức tạp bit**. Khi làm việc với số nguyên có kích thước lớn hơn một từ máy, các phép cộng, so sánh và dịch bit không còn nhất thiết có chi phí hằng số. Một số nguyên lớn được biểu diễn bằng nhiều từ (limb), và thuật toán phải xử lý nhiều phần của biểu diễn đó.

Ta sẽ phân biệt hai cách đo:

- **Mô hình bit:** đếm thao tác trên từng bit của biểu diễn.
- **Mô hình word-RAM:** giả sử một từ máy rộng w bit và các phép toán trên một từ có chi phí O(1); một số nguyên lớn gồm nhiều từ nên chi phí phụ thuộc số từ.

Đặt B là số bit có ý nghĩa của số nguyên, w là số bit trong một từ máy, và:

\[
L=\left\lceil\frac{B}{w}\right\rceil
\]

là số limb cần để lưu số đó trong biểu diễn dày (dense representation). Với số nguyên nhiều từ, cộng và so sánh thường cần O(L) thao tác từ máy trong trường hợp xấu nhất. Dịch trái có thể cần nhiều hơn L từ nếu kết quả được mở rộng để chứa các bit mới.

Điểm quan trọng là phải nêu rõ kích thước bit của toán hạng, độ rộng từ máy, cách biểu diễn và quy tắc tràn số. Viết một phép toán số nguyên lớn là O(1) chỉ vì CPU có lệnh cộng một từ là không chính xác.

## 1. Biểu diễn số nguyên bằng nhiều từ máy

Một từ máy chứa w bit và có thể biểu diễn một số nguyên không dấu trong khoảng:

\[
0\leq x\leq 2^w-1
\]

Đặt cơ số:

\[
\beta=2^w
\]

Một số nguyên không âm X được biểu diễn thành các limb:

\[
X=x_0+x_1\beta+x_2\beta^2+\cdots+x_{L-1}\beta^{L-1}
\]

với:

\[
0\leq x_i<\beta
\]

Ta thường lưu theo thứ tự little-endian: limb x₀ chứa w bit thấp nhất, limb x₁ chứa w bit kế tiếp, v.v.

### 1.1. Ví dụ biểu diễn

Giả sử w = 4, khi đó mỗi limb chứa một chữ số thập lục phân và \(\beta=16\).

Số X = 0x2A7F được lưu thành:

| Chỉ số limb | Giá trị | Vai trò |
|---:|---:|---|
| 0 | 0xF | 4 bit thấp |
| 1 | 0x7 | 4 bit tiếp |
| 2 | 0xA | 4 bit tiếp |
| 3 | 0x2 | 4 bit cao |

Biểu diễn little-endian là:

~~~text
limbs = [0xF, 0x7, 0xA, 0x2]
~~~

Số bit có ý nghĩa là B = 14, nhưng cần L = 4 limb vì mỗi limb có 4 bit.

### 1.2. Chuẩn hóa biểu diễn

Với số nguyên không dấu có độ dài thay đổi, biểu diễn chuẩn thường không giữ các limb 0 ở đầu cao. Ví dụ, số 0x002A được chuẩn hóa thành 0x2A.

Số limb thực tế là:

\[
L=\left\lceil\frac{B}{w}\right\rceil
\]

với B là độ dài bit sau chuẩn hóa. Trường hợp số 0 thường có biểu diễn đặc biệt, chẳng hạn một limb 0 hoặc mảng limb rỗng; quy ước phải thống nhất trong cài đặt.

Chuẩn hóa giúp so sánh độ dài và tránh cấp phát dư thừa. Nếu biểu diễn cho phép các số 0 đầu, thuật toán so sánh phải bỏ qua chúng hoặc dùng độ dài chuẩn hóa trước khi so sánh.

### 1.3. Hai mức chi phí

Nếu một phép toán xử lý từng bit, số thao tác có thể tỷ lệ với B. Nếu xử lý từng limb w bit bằng phép toán từ máy, số thao tác thường tỷ lệ với L.

Vì:

\[
L=\left\lceil\frac{B}{w}\right\rceil
\]

nên khi w được xem là hằng số, O(L) và O(B) chỉ khác nhau một hệ số hằng. Nhưng khi w là tham số của mô hình hoặc tăng theo kích thước bài toán, cần giữ cả B và w trong biểu thức.

### 1.4. Số nguyên dấu

Số nguyên dấu có thể dùng biểu diễn dấu-và-độ-lớn, bù hai hoặc một dạng nội bộ riêng. Quy tắc cộng và so sánh phải tuân theo biểu diễn đó.

Trong bài học, các thuật toán limb cơ bản trước hết dùng số nguyên không dấu. Với số có dấu, cần xử lý dấu, mở rộng dấu và tràn số theo quy ước của kiểu dữ liệu. Không được lấy mã giả không dấu áp dụng nguyên trạng cho số âm nếu chưa điều chỉnh.

## 2. Cộng hai số nguyên nhiều từ máy

Giả sử hai số nguyên không dấu A và B có tối đa L limb. Ta cộng từ limb thấp nhất lên limb cao nhất, mang phần nhớ (carry) sang vị trí kế tiếp.

Ở mỗi vị trí i:

\[
s_i=a_i+b_i+c_i
\]

trong đó \(c_i\in\{0,1\}\) là carry đi vào. Kết quả limb:

\[
r_i=s_i\bmod\beta
\]

và carry đi ra:

\[
c_{i+1}=\left\lfloor\frac{s_i}{\beta}\right\rfloor
\]

Vì mỗi toán hạng limb nhỏ hơn \(\beta\), tổng \(s_i\) nhỏ hơn \(2\beta\), nên carry đi ra chỉ có thể là 0 hoặc 1.

### 2.1. Mã giả cộng theo limb

~~~text
ADD-MULTIWORD(A, B):
    L = max(length(A), length(B))
    carry = 0
    R = new array of L limbs

    for i = 0 to L - 1:
        ai = A[i] if i < length(A) else 0
        bi = B[i] if i < length(B) else 0

        s = ai + bi + carry
        R[i] = s mod beta
        carry = floor(s / beta)

    if carry != 0:
        append carry to R

    return normalize(R)
~~~

Trong word-RAM, phép cộng hai limb và kiểm tra carry được giả định có chi phí O(1). Giá trị trung gian s có thể cần w+1 bit; cài đặt thường dùng kiểu trung gian đủ rộng hoặc cờ carry do lệnh cộng của CPU cung cấp. Vòng lặp chạy L lần, do đó:

\[
T_{\mathrm{add}}(L)=O(L)
=O\left(\left\lceil\frac Bw\right\rceil\right)
\]

Nếu đo theo bit và phải xử lý B bit, độ phức tạp là O(B).

### 2.2. Ví dụ carry lan qua nhiều limb

Dùng cơ số \(\beta=16\), tức w = 4 bit. Xét:

\[
\texttt{0xFFF}+\texttt{0x001}=\texttt{0x1000}
\]

Biểu diễn little-endian:

~~~text
A = [0xF, 0xF, 0xF]
B = [0x1, 0x0, 0x0]
~~~

Từng bước:

| Limb i | A[i] | B[i] | Carry vào | Tổng | Kết quả limb | Carry ra |
|---:|---:|---:|---:|---:|---:|---:|
| 0 | F | 1 | 0 | 16 | 0 | 1 |
| 1 | F | 0 | 1 | 16 | 0 | 1 |
| 2 | F | 0 | 1 | 16 | 0 | 1 |
| 3 | 0 | 0 | 1 | 1 | 1 | 0 |

Kết quả little-endian:

~~~text
R = [0x0, 0x0, 0x0, 0x1]
~~~

Carry lan qua nhiều limb. Đây là lý do phép cộng số nguyên lớn có trường hợp phải xử lý toàn bộ biểu diễn, kể cả khi mỗi phép cộng limb riêng lẻ là hằng số.

### 2.3. Cận dưới trong biểu diễn dày

Nếu kết quả được vật chất hóa thành một mảng limb mới, thuật toán phải ghi các limb của kết quả. Với L limb đầu ra, riêng việc ghi kết quả đã cần Ω(L) thao tác từ máy trong mô hình mỗi lần ghi một limb có chi phí hằng số.

Do đó, với biểu diễn dày và đầu ra tường minh, cộng hai số L limb có chi phí worst-case:

\[
\boxed{T_{\mathrm{add}}(L)=\Theta(L)}
\]

Một cài đặt tại chỗ có thể tránh cấp phát mảng mới, nhưng carry vẫn có thể lan qua mọi limb. Các biểu diễn thưa, copy-on-write hoặc lưu biểu thức trì hoãn có thể có chi phí khác; cận trên đang xét giả định số nguyên được lưu và trả về dưới dạng limb dày.

### 2.4. Cộng số có độ dài khác nhau

Nếu A có L_A limb và B có L_B limb, thuật toán xử lý:

\[
L=\max(L_A,L_B)
\]

Các limb thiếu được xem là 0. Kết quả có thể cần L+1 limb nếu carry cuối cùng bằng 1.

Vì vậy, độ phức tạp là O(max(L_A,L_B)) thao tác từ máy và bộ nhớ đầu ra tối đa O(max(L_A,L_B)+1) limb.

## 3. So sánh hai số nguyên nhiều từ máy

So sánh số nguyên không dấu A và B có thể bắt đầu bằng độ dài biểu diễn chuẩn hóa.

Nếu A có nhiều limb hơn B, thì A lớn hơn B. Nếu số limb bằng nhau, ta so sánh từ limb cao nhất xuống thấp nhất. Limb khác nhau đầu tiên quyết định kết quả.

### 3.1. Mã giả so sánh

~~~text
COMPARE-MULTIWORD(A, B):
    normalize A and B

    if length(A) < length(B):
        return LESS
    if length(A) > length(B):
        return GREATER

    for i = length(A) - 1 downto 0:
        if A[i] < B[i]:
            return LESS
        if A[i] > B[i]:
            return GREATER

    return EQUAL
~~~

Nếu hai số có cùng L limb, vòng lặp thực hiện tối đa L lần so sánh limb:

\[
T_{\mathrm{compare}}(L)=O(L)
\]

Trong trường hợp xấu nhất, hai số bằng nhau hoặc chỉ khác ở limb thấp nhất, thuật toán phải kiểm tra toàn bộ L limb. Với biểu diễn dày không có metadata bổ sung, cận worst-case là:

\[
\boxed{T_{\mathrm{compare}}(L)=\Theta(L)}
\]

### 3.2. Ví dụ so sánh từ limb cao

Với w = 8, xét:

~~~text
A = 0x12F = [0x2F, 0x01]
B = 0x12E = [0x2E, 0x01]
~~~

Limb cao nhất đều bằng 0x01, nên chưa thể kết luận. So sánh limb thấp:

\[
\texttt{0x2F}>\texttt{0x2E}
\]

suy ra A > B.

Nếu limb cao nhất đã khác nhau, thuật toán có thể kết thúc ngay sau một lần so sánh limb. Vì vậy, trường hợp tốt nhất có thể là O(1), nhưng worst-case vẫn O(L).

### 3.3. Vì sao phải so từ limb cao?

Trong biểu diễn positional, limb ở vị trí cao có trọng số \(\beta^i\), lớn hơn tổng mọi đóng góp có thể của các limb thấp hơn. Khi đã tìm thấy limb cao nhất khác nhau, các limb thấp không thể đảo ngược thứ tự.

So từ limb thấp lên cao sẽ không đúng nếu dừng ở khác biệt đầu tiên. Ví dụ, 0x10 và 0x0F có limb thấp lần lượt là 0 và F, nhưng 0x10 vẫn lớn hơn vì limb cao khác nhau.

### 3.4. So sánh số có dấu

Với số có dấu, trước tiên phải xét dấu theo biểu diễn. Nếu một số âm và số kia không âm, kết quả được xác định ngay. Nếu cùng dấu, so sánh phần giá trị theo quy tắc của biểu diễn đã chọn.

Với bù hai có độ rộng cố định bằng nhau, phép so sánh có dấu phải diễn giải bit dấu đúng. Nếu hai số có độ rộng khác nhau, cần mở rộng dấu về cùng độ rộng trước khi dùng phép so sánh tương ứng. Một số thư viện dùng biểu diễn dấu-và-độ-lớn, khi đó so sánh số âm cần đảo chiều so sánh độ lớn.

## 4. Dịch bit trên số nguyên nhiều từ máy

Dịch bit di chuyển các bit sang trái hoặc phải. Với số nguyên nhiều limb, số bit dịch có thể gồm hai phần:

\[
k=qw+r,\qquad 0\leq r<w
\]

Trong đó:
- q là số limb dịch trọn vẹn.
- r là số bit dịch bên trong một limb.

Tách q và r giúp xử lý dịch nhiều từ mà không phải thực hiện k lần dịch một bit.

### 4.1. Dịch trái

Với số nguyên không dấu A, dịch trái k bit tương đương nhân với \(2^k\):

\[
A\ll k=A\cdot2^k
\]

Nếu kết quả có độ dài thay đổi, các bit mới có thể làm tăng số limb. Với biểu diễn little-endian, q limb thấp được thêm bằng 0. Phần dịch r bit được kết hợp giữa các limb liền kề.

Mã giả khái quát cho dịch trái tạo kết quả mới:

~~~text
SHIFT-LEFT(A, k):
    q = k div w
    r = k mod w
    R = zero-filled output array

    for i = 0 to length(A) - 1:
        R[i + q] |= (A[i] << r) mod beta

        if r != 0:
            R[i + q + 1] |= A[i] >> (w - r)

    return normalize(R)
~~~

Mã giả giả định các phép OR và dịch trung gian được thực hiện trên vùng từ đủ rộng để không làm mất các bit cần chuyển sang limb kế tiếp. Trong cài đặt thực tế, cần cấp phát đủ độ dài và xử lý trường hợp r = 0 riêng để tránh dịch đúng w bit theo ngữ nghĩa không mong muốn của ngôn ngữ.

Nếu A có L limb và kết quả dày cần L_out limb, thời gian và bộ nhớ là O(L_out). Với số dương có B bit và dịch trái k bit, độ dài kết quả tối đa xấp xỉ B+k bit:

\[
L_{\mathrm{out}}
\leq
\left\lceil\frac{B+k}{w}\right\rceil
\]

Do đó, dịch trái trên số nguyên độ dài thay đổi có thể tốn O(ceil((B+k)/w)) thao tác từ máy, không chỉ O(L) khi k rất lớn.

### 4.2. Ví dụ dịch trái qua ranh giới limb

Giả sử w = 8 và A = 0x03AB. Lưu little-endian:

~~~text
A = [0xAB, 0x03]
~~~

Dịch trái 4 bit:

\[
\texttt{0x03AB}\ll4=\texttt{0x3AB0}
\]

Kết quả:

~~~text
R = [0xB0, 0x3A]
~~~

Bốn bit cao của limb thấp được chuyển sang phần thấp của limb cao. Không thể chỉ dịch riêng từng limb rồi bỏ các bit tràn; phải ghép phần bit đi qua ranh giới.

### 4.3. Dịch phải logic

Dịch phải logic k bit trên số không dấu tương đương chia cho \(2^k\) và lấy phần nguyên:

\[
A\gg k=\left\lfloor\frac{A}{2^k}\right\rfloor
\]

Với biểu diễn little-endian, q limb thấp bị bỏ. Nếu r khác 0, phần bit thấp của limb cao được ghép vào phần bit cao của limb thấp hơn.

Mã giả:

~~~text
SHIFT-RIGHT-LOGICAL(A, k):
    q = k div w
    r = k mod w
    if q >= length(A):
        return 0

    R = new array of length(A) - q

    for i = 0 to length(R) - 1:
        R[i] = A[i + q] >> r

        if r != 0 and i + q + 1 < length(A):
            R[i] |= A[i + q + 1] << (w - r)

        R[i] = R[i] mod beta

    return normalize(R)
~~~

Nếu k lớn hơn hoặc bằng độ dài bit của A, kết quả số không là 0. Với biểu diễn dày, khi kết quả còn L_out limb, chi phí O(L_out) thao tác từ máy; với k nhỏ hơn w, L_out thường bằng L nên chi phí O(L).

### 4.4. Dịch phải số học

Với số có dấu bù hai, dịch phải số học giữ bit dấu ở các vị trí mới được mở ra. Đối với số âm, thao tác này thường tương ứng với phép chia có làm tròn theo quy tắc của ngôn ngữ hoặc kiến trúc; quy tắc làm tròn có thể khác giữa các môi trường.

Không được thay dịch phải số học bằng dịch phải logic trên số âm. Dịch phải logic chèn bit 0, còn dịch phải số học chèn bản sao bit dấu. Cả hai đều cần xử lý ranh giới limb và quy ước mở rộng dấu.

## 5. Độ phức tạp theo mô hình bit và word-RAM

Gọi B là số bit của toán hạng lớn nhất, w là độ rộng từ máy và L = ceil(B/w).

| Phép toán | Mô hình bit | Word-RAM, từ w bit |
|---|---:|---:|
| Cộng hai số B bit | O(B) | O(L) |
| So sánh hai số B bit | O(B) worst-case | O(L) worst-case |
| Dịch phải, kết quả còn B' bit | O(B') để tạo kết quả dày | O(ceil(B'/w)) |
| Dịch trái k bit, kết quả B' bit | O(B') để tạo kết quả dày | O(ceil(B'/w)) |
| Lưu một số B bit | O(B) bit | O(L) từ |

Trong bảng, chi phí dịch tính theo độ dài đầu ra được vật chất hóa. Nếu chỉ tạo một view hoặc lưu offset mà không sao chép limb, chi phí có thể thấp hơn lúc tạo view nhưng sẽ chuyển sang các thao tác đọc sau đó.

### 5.1. Ví dụ số lượng limb

Giả sử B = 4096 bit và w = 64 bit. Khi đó:

\[
L=\left\lceil\frac{4096}{64}\right\rceil=64
\]

Một phép cộng hai số 4096 bit cần xử lý tối đa 64 cặp limb và carry cuối. Một phép so sánh worst-case cũng có thể kiểm tra 64 limb.

Nếu coi toàn bộ số 4096 bit là một giá trị có phép cộng hằng số, ta sẽ đánh giá thấp chi phí theo mô hình word-RAM.

### 5.2. Khi w là hằng số và khi w tăng

Nếu w = 32 hoặc 64 được cố định, thì L = Θ(B). Vì vậy O(L) tương đương O(B) về bậc tiệm cận, nhưng mô hình word-RAM cho biết rõ số thao tác trên từ máy.

Trong mô hình word-RAM lý thuyết, w đôi khi được chọn phụ thuộc n, chẳng hạn đủ lớn để chứa địa chỉ một ô nhớ. Khi đó phải giữ biểu thức O(ceil(B/w)) thay vì rút gọn thành O(B).

### 5.3. Số nguyên nhiều từ trong chương trình

Các ngôn ngữ thường có kiểu số nguyên máy cố định, nhưng thư viện số nguyên tùy ý (arbitrary-precision integers) lưu số bằng nhiều limb. Một phép cộng trong mã nguồn có thể trông như một toán tử duy nhất:

~~~text
z = x + y
~~~

Nhưng nếu x và y dài hàng nghìn bit, thư viện phải chạy vòng lặp qua các limb, truyền carry và tạo biểu diễn kết quả. Độ phức tạp phụ thuộc độ dài bit, không phải số dòng mã nguồn.

### 5.4. Chi phí cấp phát và sao chép

Phân tích O(L) thường tính cả việc ghi L limb kết quả nhưng có thể bỏ qua hằng số cấp phát. Trong benchmark, cấp phát mảng mới, tái sử dụng buffer và copy-on-write có thể làm thời gian thực tế khác đáng kể dù cùng bậc tiệm cận.

Nếu phép toán tại chỗ sửa toán hạng, có thể tiết kiệm cấp phát nhưng cần bảo đảm thứ tự xử lý không ghi đè dữ liệu chưa đọc, đặc biệt với dịch trái và dịch phải.
## 6. Độ rộng cố định, số nguyên tùy ý và tràn số

Cùng một biểu thức cộng hoặc dịch có thể có ngữ nghĩa khác nhau tùy kiểu số nguyên.

### 6.1. Số nguyên độ rộng cố định

Với kiểu số nguyên không dấu W bit, kết quả cộng thường được giữ W bit thấp:

\[
R=(A+B)\bmod 2^W
\]

Carry vượt bit cao nhất bị loại bỏ hoặc được báo qua cờ trạng thái, tùy kiến trúc và ngôn ngữ.

Ví dụ với W = 8:

\[
255+1\equiv0\pmod{256}
\]

Đây là phép cộng modulo, không phải phép cộng số nguyên tùy ý cho ra 256.

### 6.2. Số nguyên độ dài thay đổi

Với thư viện arbitrary-precision, kết quả được mở rộng khi cần:

\[
255+1=256
\]

Nếu biểu diễn dùng limb 8 bit, 255 cần một limb còn 256 cần hai limb. Phép cộng phải cấp phát hoặc mở rộng vùng kết quả để chứa carry cuối.

Vì vậy, khi phân tích phép cộng, phải nêu rõ:
- Kiểu độ rộng cố định hay độ dài thay đổi.
- Có giữ carry cuối hay bỏ carry.
- Có tạo kết quả mới hay sửa tại chỗ.
- Có tính chi phí cấp phát và chuẩn hóa hay không.

### 6.3. Số có dấu và bù hai

Trong biểu diễn bù hai W bit, số âm được mã hóa theo modulo \(2^W\). Cộng hai số có dấu vẫn dùng mạch cộng bit như số không dấu; cách diễn giải kết quả và phát hiện tràn dấu là phần riêng.

Tràn dấu xảy ra khi kết quả toán học nằm ngoài miền biểu diễn có dấu. Ví dụ với W = 8, miền bù hai là từ −128 đến 127; phép cộng 100 + 60 cho kết quả bit 160, được diễn giải thành −96 nếu chỉ giữ 8 bit. Đây là tràn số có dấu.

Không nên nhầm carry không dấu với overflow có dấu. Hai cờ này trả lời hai câu hỏi khác nhau.

### 6.4. Dịch bit có độ rộng cố định

Với kiểu W bit, dịch trái thường giữ W bit thấp hoặc theo quy tắc cụ thể của ngôn ngữ. Những bit vượt quá độ rộng có thể bị loại. Dịch phải logic chèn 0; dịch phải số học chèn bit dấu.

Một số ngôn ngữ quy định hành vi đặc biệt hoặc không xác định khi số bit dịch lớn hơn hay bằng độ rộng kiểu. Vì vậy, mã thực tế phải kiểm tra shift count và tuân thủ đặc tả ngôn ngữ.

## 7. Bất biến đúng đắn cho các phép toán limb

Độ phức tạp chỉ có ý nghĩa khi phép toán trả về kết quả đúng. Có thể chứng minh mã giả bằng bất biến vòng lặp.

### 7.1. Bất biến của phép cộng

Sau khi xử lý các limb từ 0 đến i−1, đặt:

\[
A_{<i}=\sum_{j=0}^{i-1}a_j\beta^j,\qquad
B_{<i}=\sum_{j=0}^{i-1}b_j\beta^j
\]

và:

\[
R_{<i}=\sum_{j=0}^{i-1}r_j\beta^j
\]

Bất biến là:

\[
A_{<i}+B_{<i}=R_{<i}+c_i\beta^i
\]

Trong đó c_i là carry đi vào limb i. Ban đầu i = 0, cả hai vế bằng 0. Ở bước i, phép chia:

\[
a_i+b_i+c_i=r_i+\beta c_{i+1}
\]

bảo toàn đẳng thức khi mở rộng sang limb tiếp theo. Khi xử lý hết L limb, nếu còn carry thì thêm carry làm limb cao mới. Do đó kết quả biểu diễn đúng tổng A+B.

### 7.2. Bất biến của phép so sánh

Khi quét từ limb cao xuống thấp, trước khi xét limb i, mọi limb có chỉ số lớn hơn i đã bằng nhau. Nếu limb i khác nhau, trọng số \(\beta^i\) của khác biệt đó lớn hơn tổng giá trị có thể tạo bởi tất cả limb thấp hơn:

\[
\sum_{j=0}^{i-1}(\beta-1)\beta^j
=\beta^i-1
\]

Vì vậy dấu so sánh tại limb i quyết định thứ tự toàn bộ hai số. Nếu tất cả limb bằng nhau, hai số bằng nhau.

### 7.3. Bất biến của phép dịch

Với dịch trái k = qw+r bit, mỗi bit đầu vào ở vị trí p phải xuất hiện ở vị trí p+k trong kết quả, nếu phép toán là số nguyên độ dài thay đổi. Việc tách q và r đảm bảo:
- q dịch chuyển vị trí limb.
- r dịch chuyển vị trí trong limb.
- Phần bit vượt ranh giới được chuyển sang limb kế tiếp.

Khi kiểm tra mã, cần bảo đảm không bỏ các bit vượt limb, không ghi ngoài vùng cấp phát và không làm mất bit khi kết hợp các phần dịch.

### 7.4. Cấp phát và thứ tự duyệt khi dịch tại chỗ

Với dịch trái, dữ liệu được chuyển về phía limb cao hơn. Nếu sửa tại chỗ, nên duyệt từ limb cao về thấp để không ghi đè limb thấp chưa đọc. Với dịch phải, nên duyệt từ limb thấp lên cao vì dữ liệu dịch về phía thấp hơn.

Khi tạo kết quả mới, dịch trái cần cấp phát đủ chỗ cho q limb 0 ở đầu thấp, các limb dịch và phần carry cao nhất. Một cận cấp phát an toàn là length(A) + q + 1 limb trước khi chuẩn hóa. Các phép dịch trung gian phải dùng kiểu đủ rộng để giữ phần bit vượt khỏi limb hiện tại.

## 8. Cận dưới và bộ nhớ cho phép toán nhiều limb

Trong biểu diễn dày, chi phí của phép toán thường gắn với số limb phải đọc hoặc ghi.

### 8.1. Cộng

Nếu cần tạo kết quả gồm L limb tường minh, phải ghi Ω(L) limb. Do đó cộng có cận dưới Ω(L) trong mô hình đầu ra dày. Thuật toán cộng từng limb đạt O(L), nên có độ phức tạp Θ(L).

### 8.2. So sánh

Trong trường hợp hai số bằng nhau, thuật toán không thể kết luận bằng nhau trước khi kiểm tra toàn bộ biểu diễn, nếu không có metadata đáng tin cậy như hash đã lưu hoặc cấu trúc chia sẻ có thể chứng minh đẳng thức. Với biểu diễn limb thông thường, worst-case cần Ω(L) lần kiểm tra và thuật toán quét limb đạt O(L).

Nếu hai số khác nhau ở limb cao nhất, phép so sánh có thể kết thúc sớm. Đây là khác biệt giữa best-case và worst-case.

### 8.3. Dịch

Dịch phải tạo một kết quả dày có L_out limb cần ghi O(L_out) từ máy. Dịch trái có thể mở rộng kết quả:

\[
L_{\mathrm{out}}
=O\left(\left\lceil\frac{B+k}{w}\right\rceil\right)
\]

với số dương B bit dịch trái k bit. Nếu biểu diễn hỗ trợ offset hoặc vùng 0 ảo, chi phí tạo view có thể nhỏ hơn, nhưng thao tác đọc kết quả và chuyển sang biểu diễn dày có thể phải trả chi phí sau đó.

### 8.4. Bộ nhớ phụ

Nếu kết quả được tạo trong mảng mới:
- Cộng cần O(L+1) limb.
- So sánh chỉ cần O(1) biến phụ, không tính bộ nhớ lưu toán hạng.
- Dịch phải cần O(L_out) limb nếu tạo bản sao.
- Dịch trái cần O(L_out) limb, có thể lớn hơn L do tăng độ dài.

Nếu sửa tại chỗ, bộ nhớ phụ có thể O(1), nhưng vẫn cần lưu carry hoặc các bit trung gian. Với dịch tại chỗ, thứ tự duyệt phải tránh ghi đè limb còn cần đọc:
- Dịch trái thường duyệt từ limb cao về thấp.
- Dịch phải thường duyệt từ limb thấp lên cao.

### 8.5. Tổng hợp chi phí

| Phép toán | Thời gian word-RAM | Bộ nhớ phụ khi tạo kết quả mới |
|---|---:|---:|
| Cộng L limb | Θ(L) worst-case | O(L) |
| So sánh L limb | O(L) worst-case | O(1) |
| Dịch phải còn L_out limb | O(L_out) | O(L_out) |
| Dịch trái tạo L_out limb | O(L_out) | O(L_out) |

Các kết quả giả định mỗi thao tác trên một limb có chi phí O(1), biểu diễn dày và không có cấu trúc nén đặc biệt.
## 9. Ứng dụng trong thuật toán và thư viện số nguyên lớn

Phép toán nhiều limb xuất hiện trong nhiều thành phần của hệ thống phần mềm.

### 9.1. Bộ đếm và bộ tích lũy lớn

Một bộ đếm có thể vượt miền của kiểu số nguyên máy nếu chạy đủ lâu hoặc tổng hợp dữ liệu từ nhiều nguồn. Thư viện số nguyên tùy ý mở rộng số limb khi cần.

Nếu bộ đếm có B bit, mỗi lần tăng 1 thường xử lý carry từ limb thấp. Trong trường hợp bình thường, carry có thể dừng sớm; trong trường hợp giá trị có nhiều limb thấp đều là toàn bit 1, carry lan qua nhiều limb. Phân tích trung bình của chuỗi thao tác tăng liên tiếp có thể dùng phân tích khấu hao, nhưng worst-case của một lần tăng vẫn có thể là O(L).

### 9.2. Số nguyên lớn trong tính toán chính xác

Các thuật toán tính phân số chính xác, đa thức, tổ hợp hoặc số Fibonacci lớn thường thao tác trên số có độ dài bit tăng theo kích thước đầu vào.

Nếu số bit tăng theo n, chi phí cộng O(B) bit hoặc O(ceil(B/w)) từ máy phải được đưa vào phân tích tổng thể. Một truy hồi đếm số phép cộng nhưng coi mỗi phép cộng là O(1) có thể đánh giá thấp thời gian thực.

### 9.3. Mã hóa và xử lý dữ liệu nhị phân

Dịch bit thường dùng để:
- Tách trường bit trong định dạng dữ liệu.
- Ghép các byte hoặc word thành số lớn.
- Di chuyển cửa sổ bit trong bộ giải mã.
- Tạo mặt nạ và kiểm tra cờ.
- Thực hiện phép nhân hoặc chia theo lũy thừa của 2.

Khi xử lý một buffer dài, cần phân biệt dịch trên một từ máy với dịch trên toàn bộ số nhiều limb. Một lệnh dịch CPU chỉ dịch một từ; thao tác trên số lớn cần phối hợp nhiều từ.

### 9.4. Kiểm tra độ dài đầu vào

Nếu đầu vào chứa một số nguyên có B bit, chỉ riêng việc đọc hoặc ghi toàn bộ biểu diễn đã cần Ω(B) bit được xử lý, hoặc Ω(ceil(B/w)) thao tác từ nếu đọc theo word. Đây là một cận dưới tự nhiên cho các thuật toán phải tiêu thụ toàn bộ số.

## 10. Thiết kế benchmark cho số nguyên nhiều từ

Benchmark một phép toán số nguyên lớn cần kiểm soát độ dài bit, hình dạng bit và cách cấp phát.

### 10.1. Các họ dữ liệu cho phép cộng

- Không có carry lan dài: nhiều limb thấp không tạo carry.
- Carry lan toàn bộ: toán hạng thứ nhất có nhiều limb thấp toàn bit 1, cộng thêm 1.
- Độ dài không bằng nhau: một số có L limb, số kia ngắn hơn nhiều.
- Kết quả tăng thêm một limb: tổng vượt giới hạn biểu diễn hiện tại.
- Toán hạng có nhiều limb 0 đầu nếu thư viện cho phép biểu diễn chưa chuẩn hóa.

Những trường hợp này giúp phân biệt số limb được quét, carry propagation và chi phí chuẩn hóa.

### 10.2. Các họ dữ liệu cho so sánh

- Khác nhau ngay ở limb cao nhất.
- Chỉ khác ở limb thấp nhất.
- Hai số bằng nhau.
- Độ dài khác nhau.
- Cùng giá trị nhưng biểu diễn có số 0 đầu nếu chưa chuẩn hóa.

Trường hợp bằng nhau và khác biệt ở limb thấp buộc thuật toán quét gần như toàn bộ biểu diễn.

### 10.3. Các họ dữ liệu cho dịch bit

Thử các shift count:
- 0 bit.
- 1 bit.
- w−1 bit.
- w bit.
- w+1 bit.
- Gần bằng độ dài B.
- Lớn hơn hoặc bằng B.

Đo riêng dịch trái có mở rộng độ dài và dịch phải làm ngắn kết quả. Nếu dùng kiểu cố định W bit, ghi rõ các bit tràn bị bỏ hay được báo.

### 10.4. Chỉ số cần ghi

- B: độ dài bit của toán hạng.
- w: độ rộng từ máy.
- L: số limb.
- L_out: số limb đầu ra.
- Số lần cấp phát và số byte được cấp phát.
- Thời gian thực hiện và phân vị qua nhiều lần chạy.
- Có tái sử dụng buffer hay tạo kết quả mới.
- Có chuẩn hóa sau phép toán hay không.

Đo nhiều kích thước B giúp kiểm tra thời gian tăng tuyến tính theo L đối với các phép toán cơ bản. Cần tránh benchmark chỉ với số nguyên nhỏ vừa một từ, vì chúng không thể hiện chi phí nhiều limb.

## 11. Những lỗi thường gặp

**Coi phép cộng số nguyên tùy ý là O(1).** Phép cộng trên một từ có thể O(1), nhưng số B bit cần xử lý khoảng ceil(B/w) limb.

**Nhầm số bit B với số limb L.** L phụ thuộc cả B và độ rộng từ w.

**Bỏ qua carry propagation.** Một phép cộng có thể truyền carry qua mọi limb; không chỉ cộng độc lập từng từ.

**So sánh từ limb thấp lên cao rồi dừng sớm.** Limb cao có trọng số lớn hơn; phải so sánh từ cao xuống thấp.

**Quên carry cuối.** Tổng có thể cần thêm một limb so với toán hạng dài nhất.

**Bỏ qua độ dài đầu ra khi dịch trái.** Dịch trái k bit có thể làm số bit tăng gần B+k và cần thêm limb.

**Dịch từng limb độc lập.** Phần bit vượt qua ranh giới limb phải được ghép vào limb kế tiếp hoặc trước đó.

**Nhầm dịch phải logic và số học.** Dịch phải số học phải giữ bit dấu; dịch phải logic chèn 0.

**Không xác định ngữ nghĩa tràn số.** Số nguyên cố định W bit thường tính modulo \(2^W\); số nguyên tùy ý mở rộng biểu diễn.

**Bỏ qua số 0 đầu và chuẩn hóa.** Biểu diễn chưa chuẩn hóa có thể làm sai phép so sánh độ dài hoặc gây công việc dư thừa.

**Tuyên bố cận Θ(L) mà không nêu biểu diễn.** Cận phụ thuộc đầu ra dày, việc cấp phát hoặc metadata có sẵn; biểu diễn thưa hoặc view có thể thay đổi chi phí.

**Benchmark chỉ với số nhỏ.** Nếu mọi toán hạng vừa một từ, benchmark không đo được chi phí nhiều limb.

**Bỏ qua chi phí cấp phát.** Hai phép toán cùng O(L) vẫn có thể khác thời gian thực do tạo mảng mới, tái sử dụng buffer hoặc copy-on-write.

## 12. Quy trình phân tích một phép toán số nguyên lớn

Khi phân tích cộng, so sánh hoặc dịch bit:

1. **Xác định B:** số bit có ý nghĩa của toán hạng.
2. **Xác định w:** độ rộng từ máy trong mô hình word-RAM.
3. **Tính L:** số limb cần thiết sau chuẩn hóa.
4. **Nêu biểu diễn:** little-endian hay big-endian, unsigned hay signed, fixed-width hay arbitrary-precision.
5. **Xác định ngữ nghĩa:** modulo, giữ carry, tràn có dấu, dịch logic hay dịch số học.
6. **Đếm vòng lặp limb:** mỗi vòng xử lý bao nhiêu từ và có dừng sớm không?
7. **Phân tích carry hoặc bit chuyển:** có thể lan qua bao nhiêu limb?
8. **Tính độ dài đầu ra:** đặc biệt với cộng có carry và dịch trái.
9. **Tách thời gian và bộ nhớ:** kết quả mới, tại chỗ hay view.
10. **Nêu worst-case và best-case:** so sánh có thể dừng sớm; cộng có carry lan dài.
11. **Chọn mô hình đo:** bit complexity hay word-RAM.
12. **Kiểm tra bằng ví dụ biên:** số 0, số có nhiều limb, carry cuối, shift count lớn và số âm.

### 12.1. Mẫu báo cáo độ phức tạp

Một mô tả rõ ràng có thể viết:

- Toán hạng lớn nhất có B bit.
- Từ máy có w bit, do đó L = ceil(B/w) limb.
- Phép cộng duyệt mỗi limb một lần, truyền carry, có thể thêm một limb kết quả: O(L) thời gian và O(L) bộ nhớ nếu tạo kết quả mới.
- Phép so sánh quét từ limb cao xuống thấp: O(L) worst-case và O(1) bộ nhớ phụ.
- Dịch trái k bit tạo kết quả L_out limb: O(L_out) thời gian và bộ nhớ.
- Các cận giả định biểu diễn dày và thao tác trên một limb có chi phí O(1).

## 13. Bài tập tự kiểm tra

**Bài 1.** Một số nguyên có B = 4096 bit được lưu bằng limb 64 bit. Cần bao nhiêu limb?

**Bài 2.** Với cơ số beta, viết công thức kết quả limb và carry khi cộng hai limb cùng carry vào.

**Bài 3.** Vì sao cộng 0xFFF với 0x001 trong cơ số 16 tạo carry qua nhiều limb?

**Bài 4.** Nêu độ phức tạp word-RAM của phép cộng hai số L limb.

**Bài 5.** Vì sao so sánh hai số nhiều limb phải bắt đầu từ limb cao nhất?

**Bài 6.** Trường hợp nào khiến phép so sánh cần quét tất cả L limb?

**Bài 7.** Tách shift count k thành q và r như thế nào?

**Bài 8.** Một số B bit được dịch trái k bit và lưu dưới dạng dày. Số limb đầu ra có bậc bao nhiêu?

**Bài 9.** Phân biệt dịch phải logic và dịch phải số học.

**Bài 10.** Với số nguyên không dấu W bit cố định, phép cộng giữ W bit thấp có ngữ nghĩa gì?

**Bài 11.** Vì sao cận dưới Ω(L) cho phép cộng giả định đầu ra dày?

**Bài 12.** Kể ba trường hợp dữ liệu cần có trong benchmark so sánh số nguyên lớn.

### Gợi ý đáp án

1. \(L=\lceil4096/64\rceil=64\) limb.
2. \(s_i=a_i+b_i+c_i\), \(r_i=s_i\bmod\beta\), \(c_{i+1}=\lfloor s_i/\beta\rfloor\).
3. Limb thấp F+1 tạo kết quả 0 và carry 1; carry tiếp tục qua cả ba limb F, mỗi limb tạo kết quả 0 và chuyển carry sang limb cao mới.
4. O(L) thao tác từ máy; nếu đầu ra dày, worst-case là Θ(L).
5. Khác biệt ở limb cao có trọng số lớn hơn tổng mọi limb thấp; nó quyết định thứ tự.
6. Hai số bằng nhau hoặc chỉ khác ở limb thấp nhất.
7. \(q=\lfloor k/w\rfloor\), \(r=k\bmod w\), với \(0\leq r<w\).
8. \(L_{\mathrm{out}}=O(\lceil(B+k)/w\rceil)\), có thể thêm một limb do cách chuẩn hóa và biểu diễn.
9. Dịch phải logic chèn 0; dịch phải số học chèn bản sao bit dấu.
10. Phép cộng modulo \(2^W\), trừ khi kiểu dữ liệu hoặc API báo tràn theo cách khác.
11. Kết quả gồm L limb phải được ghi tường minh; mỗi lần ghi một limb có chi phí hằng số.
12. Ví dụ: khác ở limb cao; chỉ khác ở limb thấp; hai số bằng nhau; thêm các trường hợp độ dài khác nhau và carry lan dài.

## Kết luận

Số nguyên nhiều từ máy được biểu diễn bằng L = ceil(B/w) limb, trong đó B là độ dài bit và w là độ rộng từ máy. Cộng cần truyền carry qua các limb; so sánh phải quét từ limb cao xuống thấp; dịch bit phải ghép phần bit đi qua ranh giới từ. Trong word-RAM, cộng và so sánh có thời gian O(L) worst-case; với biểu diễn dày và đầu ra tường minh, cận này thường là Θ(L). Dịch phải phụ thuộc số limb đầu ra, còn dịch trái có thể làm độ dài tăng theo B+k.

Để phân tích chính xác, cần nêu rõ mô hình bit hay word-RAM, độ rộng từ, biểu diễn có dấu hay không dấu, độ rộng cố định hay tùy ý, quy tắc tràn và cách tạo đầu ra. Một toán tử có vẻ đơn giản trong mã nguồn có thể xử lý hàng trăm hoặc hàng nghìn limb; đo theo kích thước bit giúp mô tả đúng chi phí thời gian và bộ nhớ của thuật toán.
