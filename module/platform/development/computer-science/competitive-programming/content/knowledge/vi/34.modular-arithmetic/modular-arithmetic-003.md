# Chuẩn hóa phép cộng, trừ, nhân trong số học modulo

Nhiều bài lập trình yêu cầu kết quả theo modulo M vì số cách, tích hoặc tổng có thể rất lớn. Các công thức đồng dư cho phép giảm giá trị trong quá trình tính, nhưng một biểu thức đúng về toán học vẫn có thể sai trong C++ do số dư âm hoặc tràn trung gian trước khi lấy `%`.

Cách làm nhất quán là chốt M>0, lưu mọi phần dư ở miền [0,M), rồi dùng các phép cộng,trừ,nhân có hợp đồng kiểu số rõ ràng. Việc kết quả cuối nhỏ hơn M không tự bảo đảm a+b hoặc a*b đã được tính an toàn.

Bài học xây các hàm cho đầu vào nguyên có dấu, bao gồm M=1, sau đó đưa lời giải C++17 hỗ trợ modulo tới giới hạn số nguyên có dấu 64 bit mà không cần một kiểu nhân 128 bit.

## 1. Phân biệt đồng dư và đại diện số dư

Hai số nguyên a,b đồng dư modulo M>0 khi M chia hết a-b:

\[
a\equiv b\pmod M.
\]

Chẳng hạn -8,6,13 cùng thuộc một lớp modulo7 vì các hiệu giữa chúng đều chia hết cho 7.

Để lưu một lớp trong chương trình, thường chọn đúng một đại diện:

\[
\operatorname{norm}(a,M)\in[0,M).
\]

Với M=7:

| A | Đại diện chuẩn |
|---:|---:|
| 13 | 6 |
| 6 | 6 |
| -1 | 6 |
| -8 | 6 |
| 0 | 0 |
| -14 | 0 |

Số âm không cần biến thành số dương bằng trị tuyệt đối. Norm(-8,7)=6 nhưng abs(-8)%7=1; lấy độ lớn đã đổi lớp đồng dư.

### Vì sao `%` chưa luôn cho đại diện chuẩn?

Trong C++, với mẫu số dương, phần dư của một số âm có thể âm. Ví dụ `-8 % 7` bằng -1, không phải 6.

Phần dư vẫn biểu diễn cùng lớp modulo7, nhưng nếu một mảng,bảng băm hoặc phép so kết quả yêu cầu biểu diễn nhất quán, -1 và 6 phải được đưa về cùng một giá trị chuẩn.

Dùng một quy ước suốt lời giải. Không để một số trạng thái có dư âm, một số trạng thái có dư không âm rồi so trực tiếp như chúng đã là những lớp khác nhau.

## 2. Chuẩn hóa một số nguyên có dấu

Với a vừa long long và 1<=M<=giá trị dương lớn nhất của kiểu, dùng:

```cpp
long long normalize(long long a, long long mod) {
    // Hop dong: mod > 0.
    long long remainder = a % mod;
    if (remainder < 0) {
        remainder += mod;
    }
    return remainder;
}
```

Vì -M<remainder<M, nếu remainder âm thì cộng một M đưa nó vào [0,M). Tổng này không vượt M-1 nên vừa kiểu theo hợp đồng.

Nếu remainder không âm, nó đã đúng miền và không cần cộng thêm. Với M=1, mọi số đều chuẩn hóa thành 0.

### Tránh công thức cộng M vô điều kiện ở cận lớn

Công thức quen thuộc:

```cpp
(a % mod + mod) % mod
```

đúng về toán học khi các trung gian được biểu diễn đầy đủ. Nhưng nếu a%mod đã gần mod và mod gần giới hạn kiểu, phần cộng mod có thể tràn dù kết quả cuối chỉ ở [0,mod).

Hàm normalize chỉ cộng khi phần dư âm, nên không tạo trung gian lớn đó. Nó cũng không cần abs(a), vì vậy không gặp thao tác lấy độ lớn không biểu diễn được của giá trị âm nhỏ nhất.

Với modulo dương, phép lấy dư của giá trị âm nhỏ nhất vẫn nằm trong hợp đồng kiểu số. Trường hợp chia giá trị âm nhỏ nhất cho -1 không xuất hiện, vì mod không âm và không bằng 0.

### Modulo 0 và modulo âm

M=0 không có phép chia lấy dư hợp lệ trong chương trình này. Dữ liệu phải bảo đảm M>0 hoặc được xử lý lỗi trước khi gọi hàm.

Một modulo âm có thể được diễn đạt theo một quy ước khác về toán học, nhưng nằm ngoài hợp đồng bài học. Không lấy abs(mod) một cách mù quáng khi mod có thể là giá trị âm nhỏ nhất của kiểu.

## 3. Các phép toán có thể dùng đại diện chuẩn

Nếu A=norm(a,M),B=norm(b,M), thì:

\[
a+b\equiv A+B\pmod M,
\]

\[
a-b\equiv A-B\pmod M,
\]

\[
ab\equiv AB\pmod M.
\]

Lý do: a=A+uM,b=B+vM. Khi cộng,trừ hoặc nhân, mọi phần chứa một thừa số M đều là bội của M nên không ảnh hưởng lớp kết quả.

Vì vậy có thể chuẩn hóa đầu vào trước rồi làm các phép tính trên A,B. Tuy nhiên A,B vẫn có thể gần M-1, nên A+B hoặc A*B chưa chắc vừa kiểu.

### Không tính biểu thức có thể tràn rồi mới chuẩn hóa

Những cách gọi sau không tự an toàn:

```cpp
normalize(a + b, mod);
normalize(a - b, mod);
normalize(a * b, mod);
```

Nếu a+b,a-b hoặc a*b đã tràn ở phép toán đối số, normalize không thể khôi phục giá trị toán học bị mất. Cần chuẩn hóa từng số trước và dùng phép tính trung gian an toàn theo cận.

Đây là khác biệt giữa phép biến đổi đồng dư trên số nguyên không giới hạn và việc đánh giá biểu thức trên một kiểu máy hữu hạn.

## 4. Phép cộng modulo với đầu vào đã chuẩn hóa

Giả sử 0<=A,B<M. Khi tổng A+B được bảo đảm vừa kiểu, có thể cộng rồi trừ M nếu cần:

```cpp
long long sum = A + B;
if (sum >= mod) {
    sum -= mod;
}
```

Chỉ cần trừ một lần vì A+B<=2M-2. Nhưng phiên bản này có tiền điều kiện về tổng trung gian, không chỉ tiền điều kiện A,B đã chuẩn.

### Cộng an toàn khi M gần giới hạn kiểu

Dùng so sánh với M-B trước khi cộng:

```cpp
long long addNormalized(long long a, long long b, long long mod) {
    // Hop dong: 0 <= a,b < mod, mod > 0.
    if (a >= mod - b) {
        return a - (mod - b);
    }
    return a + b;
}
```

Nếu a>=M-b thì tổng toán học ít nhất M, và:

\[
(a+b)\bmod M=a-(M-b).
\]

Hiệu ở nhánh này nằm trong [0,M). Nếu a<M-b thì a+b<M, nên phép cộng trực tiếp vừa kiểu và không cần lấy dư.

M-B luôn nằm trong [1,M] vì B<M. Do đó mọi phép trừ và so sánh trong hàm đều ở miền hợp lệ, kể cả B=0 hoặc M=1.

### Ví dụ gần đầu mút

Với M=2^63-1 và A=B=M-1, tổng toán học là 2M-2, vượt long long 64 bit có dấu. Kết quả chuẩn phải là M-2.

Hàm không tạo 2M-2; nó tính A-(M-B)=(M-1)-1=M-2. Đây là một phép đổi biểu thức để tránh trung gian lớn, không phải dựa vào hành vi tràn.

## 5. Phép trừ modulo với đầu vào đã chuẩn hóa

Với 0<=A,B<M:

- Nếu A>=B, hiệu A-B đã nằm trong [0,M).
- Nếu A<B, hiệu chuẩn là M-(B-A).

```cpp
long long subtractNormalized(long long a, long long b, long long mod) {
    // Hop dong: 0 <= a,b < mod, mod > 0.
    if (a >= b) {
        return a - b;
    }
    return mod - (b - a);
}
```

Nhánh thứ hai dùng B-A trong [1,M-1], nên kết quả nằm trong [1,M-1]. Không có số âm và cũng không tạo tổng A+M có thể vượt kiểu.

### Vì sao không luôn viết (A-B+M)%M?

Với modulo nhỏ, công thức đó thường vừa kiểu và đúng. Nhưng nếu A-B đã dương gần M-1, cộng thêm M vô điều kiện có thể tràn khi M lớn.

Hàm điều kiện ở trên chỉ thực hiện các hiệu an toàn trong [0,M]. Nó thể hiện trực tiếp hai trường hợp mà không cần một phép modulo bổ sung.

Nếu A,B chưa chuẩn hóa và có thể ở hai đầu signed 64 bit, ngay A-B cũng có thể tràn. Vì vậy hợp đồng đầu vào chuẩn hóa là bắt buộc, không phải chỉ là một cách đặt tên hàm.

## 6. Phép nhân: phải xét tích trước khi `%`

Với 0<=A,B<M, tích có thể tới (M-1)^2. Kết quả sau modulo nhỏ không làm tích trung gian nhỏ.

Ví dụ với M=10^9+7, tích tối đa của hai số đã chuẩn hóa là (10^9+6)^2, vừa long long 64 bit có dấu. Khi A,B được lưu bằng long long, có thể dùng:

```cpp
long long product = (A * B) % mod;
```

Nhưng nếu A,B là int, phép nhân int có thể tràn trước khi gán sang long long. Cần ép kiểu trước phép nhân, chẳng hạn:

```cpp
long long product = (1LL * A * B) % mod;
```

Việc thêm 1LL chỉ chọn kiểu rộng hơn cho phép tính; nó không bảo đảm an toàn nếu ngay kiểu long long cũng không chứa nổi tích theo cận mới.

### Khi modulo lớn hơn

Nếu M cỡ 10^12, tích có thể cỡ 10^24, không vừa long long 64 bit. Nếu M gần 2^63-1, tích có thể cỡ 2^126.

Không dùng `A * B % mod` trên long long trong các miền ấy. Cần một kiểu trung gian rộng hơn được môi trường hỗ trợ hoặc một thuật toán nhân modulo không tạo tích đầy đủ.

### Số unsigned không tự sửa phép nhân modulo

Unsigned có hành vi quay vòng theo lũy thừa của 2 tương ứng độ rộng kiểu. Nhưng giảm theo 2^64 rồi giảm tiếp theo M không nói chung bằng giảm trực tiếp theo M.

Chẳng hạn M=2^63-1,A=B=2^63-2. Vì A≡-1 modulo M, tích đúng modulo M là 1. Tích unsigned 64 bit bị quay vòng cho 4; lấy 4 modulo M vẫn là 4, khác đáp án đúng.

Do đó chuyển sang unsigned chỉ để có hành vi quay vòng xác định không thay thế cho một thuật toán nhân modulo theo M bất kỳ.
## 7. Nhân modulo bằng cộng và nhân đôi

Khi không có kiểu đủ rộng cho A*B, dùng biểu diễn nhị phân của B. Nếu B lẻ, lấy thêm một A vào kết quả. Sau đó chia B cho 2 và nhân đôi A modulo M.

```cpp
long long multiplyNormalized(long long a, long long b, long long mod) {
    // Hop dong: 0 <= a,b < mod, mod > 0.
    long long result = 0;
    while (b > 0) {
        if (b & 1LL) {
            result = addNormalized(result, a, mod);
        }
        b /= 2;
        a = addNormalized(a, a, mod);
    }
    return result;
}
```

Hàm chỉ dùng addNormalized đã chứng minh an toàn. Không viết a=(a*2)%M bằng long long nếu 2a có thể tràn; bước nhân đôi cũng phải dùng phép cộng an toàn.

### Bất biến của vòng lặp

Gọi A0,B0 là hai đối số ban đầu. Ở mỗi đầu vòng, duy trì quan hệ toán học:

\[
result+a\cdot b\equiv A_0B_0\pmod M.
\]

Các tích trong chứng minh là biểu thức toán học, không phải những phép nhân được thực hiện trong mã.

Viết b=2q+r với r bằng 0 hoặc 1. Bước lặp thay:

\[
result'\equiv result+r\cdot a,
\qquad a'\equiv2a,
\qquad b'=q.
\]

Khi đó result'+a'*b' đồng dư result+a*b, nên bất biến giữ. Mọi giá trị result,a vẫn được chuẩn hóa nhờ addNormalized.

Khi b=0, bất biến cho result≡A0*B0 modulo M. Vì result đã thuộc [0,M), nó chính là đại diện chuẩn cần trả.

### Ví dụ 6*5 modulo7

| Trạng thái | Result | A hiện tại | B hiện tại |
|---|---:|---:|---:|
| Ban đầu | 0 | 6 | 5 |
| Sau bước 1 | 6 | 5 | 2 |
| Sau bước 2 | 6 | 3 | 1 |
| Sau bước 3 | 2 | 6 | 0 |

Ở bước đầu B lẻ nên cộng 6. A nhân đôi modulo7 thành 5. Bước hai B chẵn nên không cộng; A tiếp tục nhân đôi thành 3. Bước ba cộng 3 vào 6 theo modulo7, thu được 2.

Đây cũng là kết quả của -8*5 modulo7 sau khi chuẩn hóa -8 thành 6.

### Thời gian

Mỗi bước chia b cho 2, nên mất O(1+log(b+1)) thời gian và O(1) bộ nhớ. Với b không âm nhỏ hơn 2^63, có nhiều nhất 63 vòng lặp.

Nếu modulo nhỏ và tích đã vừa long long, nhân trực tiếp thường dùng ít phép toán hơn. Chọn phương pháp nhân theo cận trung gian, không bắt mọi bài nhỏ đều dùng cách nhân đôi chỉ vì nó tổng quát hơn.

## 8. Dùng kiểu trung gian rộng hơn khi môi trường cho phép

Một số môi trường C++ hỗ trợ __int128 như một phần mở rộng của trình biên dịch. Với các đối số chuẩn hóa và 0<M<=2^63-1, tích của hai số nhỏ hơn M vừa kiểu 128 bit có dấu.

```cpp
long long multiplyWithWideType(long long a, long long b, long long mod) {
    // Can trinh bien dich ho tro __int128.
    // Hop dong: 0 <= a,b < mod, 0 < mod <= 2^63-1.
    return static_cast<long long>(
        (static_cast<__int128>(a) * b) % mod
    );
}
```

Phải ép kiểu **trước** phép nhân. Viết `__int128 value = a * b;` vẫn có thể nhân bằng kiểu của a,b rồi mới chuyển kết quả đã sai.

__int128 không phải kiểu được tiêu chuẩn ISO C++17 bảo đảm ở mọi môi trường. Nếu hệ thống chấm không hỗ trợ, không thể giải quyết bằng cách chỉ đổi tùy chọn tối ưu. Chương trình hoàn chỉnh phía sau dùng cộng–nhân đôi để không phụ thuộc kiểu mở rộng này.

Dù chọn kiểu rộng hay nhân đôi, hợp đồng của hàm vẫn là đầu vào đã chuẩn hóa. Nếu nhận a,b có dấu bất kỳ, chuẩn hóa chúng trước khi gọi.

## 9. Bài toán hoàn chỉnh

Có Q truy vấn, mỗi truy vấn gồm các số nguyên a,b và modulo M. Hãy in năm giá trị chuẩn trong [0,M):

1. A≡a modulo M.
2. B≡b modulo M.
3. S≡a+b modulo M.
4. D≡a-b modulo M.
5. P≡a*b modulo M.

Ràng buộc:

\[
1\le Q\le200000,
\]

\[
-2^{63}\le a,b\le2^{63}-1,
\qquad 1\le M\le2^{63}-1.
\]

Dùng kiểu long long hỗ trợ miền số nguyên có dấu 64 bit theo các cận này. Không yêu cầu biểu diễn tổng a+b hoặc tích a*b đầy đủ; chỉ yêu cầu các đại diện modulo.

### Dữ liệu vào và ra

Dòng đầu chứa Q. Q dòng tiếp theo chứa a b M.

Với mỗi truy vấn, in một dòng A B S D P, cách nhau bởi dấu cách. Mỗi dòng dùng chính modulo của truy vấn đó; không dùng nhầm modulo từ dòng khác.

Ví dụ vào:

```text
5
-8 5 7
8 -5 7
0 0 1
6 6 7
-9223372036854775808 -1 9223372036854775807
```

Ví dụ ra:

```text
6 5 4 1 2
1 2 3 6 2
0 0 0 0 0
6 6 5 0 1
9223372036854775806 9223372036854775806 9223372036854775805 0 1
```

Ở dòng cuối, cả a và b đều đồng dư -1 theo M, nên A=B=M-1, tổng chuẩn là M-2 và tích chuẩn là 1. Mã không tạo tổng 2M-2 hay tích (M-1)^2 trên long long.

## 10. Cài đặt C++17 đầy đủ

```cpp
#include <iostream>
using namespace std;

long long normalize(long long value, long long mod) {
    long long remainder = value % mod;
    if (remainder < 0) {
        remainder += mod;
    }
    return remainder;
}

long long addNormalized(long long a, long long b, long long mod) {
    if (a >= mod - b) {
        return a - (mod - b);
    }
    return a + b;
}

long long subtractNormalized(long long a, long long b, long long mod) {
    if (a >= b) {
        return a - b;
    }
    return mod - (b - a);
}

long long multiplyNormalized(long long a, long long b, long long mod) {
    long long result = 0;
    while (b > 0) {
        if (b & 1LL) {
            result = addNormalized(result, a, mod);
        }
        b /= 2;
        a = addNormalized(a, a, mod);
    }
    return result;
}

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int queryCount;
    if (!(cin >> queryCount)) {
        return 0;
    }
    for (int i = 0; i < queryCount; ++i) {
        long long a, b, mod;
        cin >> a >> b >> mod;

        long long A = normalize(a, mod);
        long long B = normalize(b, mod);
        long long sum = addNormalized(A, B, mod);
        long long difference = subtractNormalized(A, B, mod);
        long long product = multiplyNormalized(A, B, mod);

        cout << A << ' ' << B << ' ' << sum << ' '
             << difference << ' ' << product << '\n';
    }
    return 0;
}
```

### Tiền điều kiện được giữ ở đâu?

Đề bảo đảm mod>0 nên normalize không chia cho 0. Hai kết quả A,B nằm trong [0,mod), đúng hợp đồng của ba hàm phía sau.

AddNormalized và subtractNormalized trả giá trị cùng miền. MultiplyNormalized khởi tạo result=0 và chỉ cập nhật bằng addNormalized, nên mọi lần gọi bên trong cũng có đầu vào chuẩn hóa.

Các hàm không lấy abs, không tính a-b trên hai số thô có dấu và không tính tích đầy đủ. Vì vậy đầu vào âm nhỏ nhất của miền đề không tạo một thao tác đổi dấu vượt kiểu.

### Tính đúng của chương trình

Normalize giữ đúng lớp đồng dư và chọn đại diện trong [0,M). Tính tương thích của đồng dư cho phép thay a,b bằng A,B trước các phép cộng,trừ,nhân.

Hai hàm cộng,trừ thực hiện đúng hai trường hợp vượt hoặc không vượt một M mà không tạo trung gian lớn. Bất biến nhân đôi cho multiplyNormalized trả đúng AB modulo M.

Vì vậy năm số in ra đều đúng lớp cần tìm và đều ở miền chuẩn. Trường hợp M=1 cũng đúng vì A=B=0 và mọi phép tiếp theo trả 0.

### Tổng chi phí

Mỗi phép chuẩn hóa,cộng,trừ dùng O(1) phép toán kiểu số cố định. Một phép nhân đi nhiều nhất 63 vòng trong miền bài.

Nếu viết theo modulo lớn nhất Mmax của đầu vào, tổng thời gian O(Q*(1+log(Mmax+1))), bộ nhớ phụ O(1) vì xử lý từng truy vấn. Lượng nhập xuất là O(Q) số cố định độ rộng.

Không gọi nhân đôi là O(1) trong mô hình tổng quát mà bỏ qua độ rộng số. Có thể nói số bước bị chặn bởi một hằng số nhỏ trên miền 64 bit đã chốt, đồng thời giữ biểu thức logarithm để giải thích cách thuật toán mở rộng theo cận.

## 11. Chọn phiên bản phép toán theo ràng buộc

| Miền trung gian | Cách tính phù hợp | Điều cần chứng minh |
|---|---|---|
| Tổng và hiệu đã chắc chắn vừa kiểu | Cộng,trừ rồi chuẩn hóa | Không tràn trước normalize |
| A,B đã chuẩn hóa, M có thể gần giới hạn kiểu | AddNormalized,subtractNormalized | Các nhánh tránh tạo A+B hoặc A+M lớn |
| (M-1)^2 vừa long long | Nhân trực tiếp bằng long long rồi `%` | Kiểu của phép nhân đã là long long và tích có cận phù hợp |
| Tích không vừa long long, có kiểu rộng được hỗ trợ | Ép kiểu rộng trước nhân | Tích vừa kiểu rộng và môi trường chấp nhận kiểu đó |
| Tích không vừa kiểu sẵn dùng trong mã | Cộng–nhân đôi | Mỗi phép cộng và nhân đôi cũng an toàn |

Không kết luận chỉ từ giá trị M ở kết quả cuối. Hãy viết cận cho trung gian lớn nhất và đối chiếu với kiểu của **biểu thức** đang được đánh giá.

Với bài modulo 10^9+7 và dữ liệu đã chuẩn hóa, một bộ hàm dùng long long đơn giản thường đủ. Với modulo tới 2^63-1, cần cách cộng và nhân phù hợp như chương trình minh họa.
## 12. Dùng các phép toán trong lời giải lớn hơn

### Tổng nhiều phần tử

Giữ current=0. Với mỗi số x, chuẩn hóa x rồi cập nhật:

```cpp
current = addNormalized(current, normalize(x, mod), mod);
```

Không cộng nhiều số lớn vào một biến trước rồi cuối vòng mới `%` nếu tổng trung gian có thể vượt kiểu. Giảm sau từng bước chỉ hiệu quả khi chính bước cộng cũng an toàn theo modulo đã chọn.

Nếu có một công thức tổng ba hoặc bốn trạng thái, có thể ghép nhiều addNormalized. Tính kết hợp của cộng modulo bảo đảm các cách nhóm cho cùng đại diện chuẩn.

### Tích nhiều phần tử

Giá trị khởi tạo cho tích là 1 modulo M:

```cpp
long long current = 1 % mod;
for (long long x : values) {
    current = multiplyNormalized(current, normalize(x, mod), mod);
}
```

Với M=1, current phải là 0. Khởi tạo bằng 1 rồi truyền vào một hàm yêu cầu đầu vào nhỏ hơn M sẽ vi phạm hợp đồng khi M=1, kể cả nếu một số ca vẫn tình cờ trả đúng.

Tương tự, bình phương modulo của một giá trị A đã chuẩn hóa dùng multiplyNormalized(A,A,M) nếu tích trực tiếp không vừa kiểu. Không thay bằng A*A chỉ vì hai toán hạng giống nhau.

### Tổng tiền tố và tổng một đoạn

Cho dãy a[0],...,a[n-1], xây:

\[
prefix[0]=0,
\]

\[
prefix[i+1]=\operatorname{addMod}(prefix[i],a[i]).
\]

Ở đây addMod được hiểu là chuẩn hóa đầu vào khi cần rồi cộng theo M. Tổng đoạn nửa mở [l,r) modulo M là:

\[
\operatorname{subMod}(prefix[r],prefix[l]).
\]

Ví dụ a=[5,-8,10],M=7. Dãy chuẩn hóa là [5,6,3], tổng tiền tố chuẩn là [0,5,4,0]. Đoạn [1,3) có tổng thật -8+10=2; lấy subtractNormalized(0,5,7) cũng cho 2.

Không trả prefix[r]-prefix[l] trực tiếp nếu cần kết quả chuẩn, vì hiệu có thể âm. Ngược lại, sau khi chỉ giữ phần dư, không dùng các prefix đó để khôi phục tổng nguyên đầy đủ khi đề yêu cầu một đại lượng chưa lấy modulo.

### Tổng có trọng số hoặc chuyển trạng thái

Với biểu thức sum+=weight*value modulo M:

1. Chuẩn hóa weight và value.
2. Nhân bằng phương pháp phù hợp cận M.
3. Cộng vào sum bằng phép cộng an toàn.

Dòng `(sum + weight * value) % mod` có hai trung gian cần xét, không chỉ một. Tích có thể tràn trước, hoặc tích đã hợp lệ nhưng tổng với sum vẫn vượt kiểu ở modulo rất lớn.

Trong bài đếm bằng quy hoạch động, mỗi trạng thái giữ phần dư chuẩn. Điều đó cho phép gộp bằng các quy tắc modulo, nhưng không có nghĩa phần dư là số cách thật. Không dùng nó để so số cách lớn hơn, kiểm tra một ngưỡng đếm hoặc suy ra thứ tự khi thông tin đã bị lấy dư.

### Đổi dấu một lớp dư

Với A đã chuẩn hóa, đại diện của -A là 0 khi A=0, còn lại là M-A. Cũng có thể dùng subtractNormalized(0,A,M).

Không viết normalize(-a,M) trên a thô nếu a có thể là giá trị âm nhỏ nhất; thao tác đổi dấu xảy ra trước normalize và có thể vượt kiểu. Chuẩn hóa a rồi đổi dấu trong miền [0,M) tránh vấn đề đó.

## 13. Các quy tắc không được suy ra từ cộng,trừ,nhân

### Đồng dư không giữ thứ tự lớn–nhỏ

Với M=7, 6<8 nhưng phần dư chuẩn là 6 và 1, có thứ tự ngược lại. Vì thế so các phần dư không phải cách so các số nguyên ban đầu.

Tương tự, cùng một phần dư không chứng minh hai số gốc bằng nhau. -1,6,13 có cùng lớp modulo7 nhưng là những số nguyên khác nhau.

Các phép toán cộng,trừ,nhân tương thích với đồng dư; phép so thứ tự không có tính chất đó.

### Chia cần một hợp đồng khác

Từ phép chia nguyên a/b không tự suy ra có thể lấy riêng phần dư a,b rồi chia chúng. Với a=12,b=4,M=6, thương nguyên là 3, nhưng phần dư của a bằng 0; chia 0 cho 4 không cho lớp của thương ban đầu.

Trong số học modulo, chia cho b thường được định nghĩa bằng nhân nghịch đảo của b. Nghịch đảo modulo M>=2 tồn tại khi gcd(b,M)=1. Nếu không thỏa, không thể coi phép `/` của C++ là một phép chia modulo thay thế.

Bài này xây ba phép cộng,trừ,nhân. Những công thức có chia,khử hệ số hoặc số mũ âm phải được phân tích riêng theo điều kiện nghịch đảo hoặc phép chia nguyên chính xác.

### Modulo là một phần của dữ liệu

Hai giá trị cùng viết bằng số 3 nhưng được lưu theo modulo5 và modulo7 không thuộc cùng ngữ cảnh tính toán. Các hàm của bài nhận mod tường minh; người gọi phải dùng cùng mod cho mọi toán hạng đã chuẩn hóa.

Nếu một chương trình đổi modulo giữa các truy vấn, không tái sử dụng một mảng prefix hoặc lũy thừa đã xây theo modulo cũ như thể nó chỉ phụ thuộc chuỗi đầu vào.

Một kiểu modint có thể đóng gói các bất biến này, nhưng bản thân tên kiểu không chứng minh phép nhân bên trong đủ rộng. Cần đọc hợp đồng modulo và cách tính của kiểu đang dùng.

## 14. Những lỗi thường gặp khi chuẩn hóa và tính modulo

| Lỗi | Hậu quả hoặc cách sửa |
|---|---|
| Dùng abs(a)%M để xử lý số âm | Đổi sang lớp của độ lớn, không phải lớp của a |
| Chấp nhận số dư âm ở một số vị trí | Cùng một lớp có nhiều biểu diễn, phép so hoặc khóa đếm có thể sai |
| Cộng M vô điều kiện trong `(a%M+M)%M` ở cận lớn | Tổng trung gian có thể tràn dù đại diện cuối nhỏ |
| Tính a+b hoặc a*b rồi mới đưa vào normalize | Tràn đã xảy ra trước lời gọi; chuẩn hóa không sửa được |
| Cho rằng hai toán hạng nhỏ hơn M thì tích luôn vừa kiểu | Tích có thể tới (M-1)^2 |
| Hai toán hạng int, chỉ biến nhận kết quả là long long | Phép nhân int có thể tràn trước khi gán; ép kiểu trước phép nhân |
| Ép sang __int128 sau khi nhân bằng long long | Quá muộn để bảo toàn tích toán học |
| Nhân đôi bằng a*2 trong thuật toán nhân modulo lớn | Bước nhỏ bên trong cũng có thể tràn; dùng addNormalized |
| Đổi sang unsigned rồi tin wrap vẫn đúng modulo M | Wrap theo 2^w không nói chung tương thích với M |
| Dùng `(A-B+M)%M` mà không xét cận tổng | Phần +M có thể vượt kiểu khi hiệu đã dương |
| Truyền số thô âm vào hàm có hậu tố Normalized | Vi phạm điều kiện đầu vào làm mất chứng minh đúng và an toàn |
| Khởi tạo tích bằng 1 khi M=1 | Giá trị chưa nằm trong [0,M); dùng 1%M |
| Gọi `%` với M=0 | Không có phép lấy dư hợp lệ; dữ liệu hoặc kiểm tra đầu vào phải loại trước |
| Dùng `/` như một phép chia modulo | Cần nghịch đảo và điều kiện riêng |
| So phần dư để suy ra thứ tự số gốc | Lấy modulo không giữ thứ tự lớn–nhỏ |

### Không sửa một lỗi âm bằng một phép cộng tùy ý

Nếu dữ liệu ban đầu có thể là số âm rất lớn, chỉ cộng một M vào a trước `%` chưa chắc làm a không âm. Ví dụ a=-100,M=7 thì a+M vẫn âm.

Hàm normalize lấy dư trước, lúc đó giá trị đã nằm trong (-M,M) và chỉ cần cộng một M nếu âm. Một lần cộng ở đây có cơ sở về cận, khác việc cộng vào đầu vào chưa được thu nhỏ.

### Mỗi tối ưu cần giữ bất biến

Có thể thay `%` bằng một lần trừ trong phép cộng khi đã biết tổng nhỏ hơn 2M. Không áp dụng cùng một lần trừ cho tổng của hàng trăm trạng thái mà chưa giảm giữa các bước.

Có thể bỏ chuẩn hóa lặp lại bên trong một vùng mà mọi giá trị đã được giữ chuẩn. Nhưng khi nhận dữ liệu thô hoặc đổi modulo, phải lập lại điều kiện trước khi dùng các hàm rút gọn.

Một thay đổi vài kí tự để tăng tốc vẫn cần giữ miền giá trị và cận trung gian; số dòng mã ngắn hơn không phải chứng minh phép tính còn đúng.

## 15. Tự tạo ca kiểm thử và đối chiếu

Các gợi ý sau phục vụ người học kiểm tra cài đặt. Chúng chưa phải thông báo mã đã được biên dịch, đã chạy hoặc đã nhận Accepted.

### Các ca nhỏ tính được bằng tay

| A thô | B thô | M | Norm(A),Norm(B) | Tổng | Hiệu A-B | Tích |
|---:|---:|---:|---|---:|---:|---:|
| -8 | 5 | 7 | 6,5 | 4 | 1 | 2 |
| 8 | -5 | 7 | 1,2 | 3 | 6 | 2 |
| -14 | 21 | 7 | 0,0 | 0 | 0 | 0 |
| 6 | 6 | 7 | 6,6 | 5 | 0 | 1 |
| 0 | 0 | 1 | 0,0 | 0 | 0 | 0 |
| -1 | 1 | 2 | 1,1 | 0 | 0 | 1 |

Nên có các giá trị thô bằng -M,0,M và những giá trị cách chúng một đơn vị. Chúng kiểm tra việc phần dư đúng bằng 0, phần dư âm và hai phía ranh giới miền chuẩn.

Với M>=2, thử các đầu vào chuẩn 0,1,M-1. Đặc biệt A=B=M-1 phải cho tổng M-2,hiệu 0,tích 1. Với M=1, mọi trường hợp phải trả 0.

### Kiểm tra số lớn và đầu mút kiểu

Dùng M=2^63-1 và A=B=M-1 để kiểm tra phép cộng và phép nhân không tạo trung gian lớn. Trường hợp này có đáp án toán học đơn giản dù tích rất lớn.

Dùng a=-2^63,b=-1,M=2^63-1 như ví dụ chính để kiểm tra normalize không cần đổi dấu a. Nếu viết các giá trị đầu mút trong một chương trình sinh test C++, có thể lấy từ numeric_limits<long long>::min() và max() để tránh vấn đề một literal dương quá lớn trước dấu trừ.

Kiểm tra thêm B=0 để vòng nhân kết thúc ngay, B=1 cho kết quả A, và B gần đầu mút để thuật toán đi đủ nhiều bước chia đôi.

Các ca chỉ có modulo 10^9+7 có thể không phát hiện lỗi cộng ở M gần giới hạn 64 bit. Ngược lại, ca cực lớn chưa thay cho các ca nhỏ giải tay được để tìm lỗi dấu và điều kiện rẽ nhánh.

### Nguồn tham chiếu độc lập

Với các số nhỏ, có thể tính tổng,hiệu,tích đầy đủ trong một kiểu đủ rộng rồi chuẩn hóa kết quả để đối chiếu. Chọn miền nhỏ sao cho ngay công thức tham chiếu cũng không tràn.

Để đối chiếu các số 64 bit lớn, có thể dùng một cách tính số nguyên đủ rộng hoặc số nguyên tùy ý mà môi trường kiểm tra hỗ trợ. Nếu dùng __int128 làm tham chiếu cho đầu vào signed 64 bit, vẫn ép kiểu trước phép cộng,trừ,nhân và chuẩn hóa phần dư âm.

Không dùng cùng addNormalized hoặc multiplyNormalized cần kiểm tra để tạo đáp án tham chiếu rồi coi việc hai bên bằng nhau là độc lập. Những quan hệ đại số bổ sung hữu ích, nhưng vẫn cần một số ca có kết quả được suy ra bằng cách khác.

### Các bất biến để kiểm tra từng hàm

Với mod>0, mọi giá trị trả về phải nằm trong [0,mod). Ngoài ra:

\[
\operatorname{norm}(\operatorname{norm}(a,M),M)
=\operatorname{norm}(a,M).
\]

Với A,B đã chuẩn hóa:

\[
\operatorname{subMod}(\operatorname{addMod}(A,B),B)=A,
\]

\[
\operatorname{addMod}(A,\operatorname{subMod}(B,A))=B.
\]

Cộng và nhân phải giao hoán. Phép nhân phải phân phối qua phép cộng:

\[
A(B+C)\equiv AB+AC\pmod M.
\]

Khi kiểm tra quan hệ cuối, dùng các hàm an toàn cho mọi phép trung gian ở cả hai vế, không tạo B+C hoặc A*(B+C) thô rồi làm tràn trong mã kiểm tra.

Với A chuẩn hóa, multiplyNormalized(A,M-1,M) phải cho đại diện của -A. Với M=1, mọi giá trị liên quan đều bằng 0 nên các đẳng thức vẫn đúng theo miền một lớp.

### Tạo thêm đầu vào cùng lớp

Nếu a+t*M còn biểu diễn được, norm(a+t*M,M) phải bằng norm(a,M). Áp dụng tương tự cho b thì kết quả cộng,trừ,nhân chuẩn cũng giữ nguyên.

Điều kiện “còn biểu diễn được” là thiết yếu. Một chương trình tạo test tràn ở t*M hoặc a+t*M không còn đang kiểm tra tính bất biến trên số nguyên đúng.

Không dùng phép biến đổi đổi thứ tự modulo hoặc chia cả hai số tùy ý mà chưa có định lý. Những quan hệ không đúng có thể khiến bộ kiểm tra bác bỏ một cài đặt đúng.

### Đọc phản hồi từ hệ thống chấm

Nếu bị Wrong Answer chỉ khi có số âm, đối chiếu hàm normalize và nơi đưa dữ liệu thô vào các hàm Normalized. Nếu sai ở M=1, kiểm tra hằng 1 khởi tạo và việc giữ miền [0,M).

Nếu sai chỉ ở số lớn, kiểm tra kiểu của từng biểu thức trước `%`, không chỉ kiểu biến nhận. Nếu thuật toán nhân đôi vẫn sai ở đầu mút, xem bước nhân đôi có dùng a*2 hoặc bước cộng có tạo a+b vượt kiểu không.

Nếu bị Time Limit Exceeded ở một bài modulo nhỏ, xem có đang dùng nhân đôi cho rất nhiều phép nhân dù tích đã vừa long long. Với modulo lớn, chọn kiểu rộng nếu môi trường cho phép và cận đã được chứng minh có thể giảm hệ số, nhưng không thay đổi mức bảo đảm bằng cách dựa vào tràn unsigned.

Nếu bị lỗi thực thi, kiểm tra M=0, phép chia kiểu số và những chỗ tính biểu thức thô trước khi gọi hàm an toàn. Một lỗi tràn signed không phải một cách lấy modulo khác có thể tin cậy.

## 16. Câu hỏi tự kiểm tra

1. **Miền chuẩn của phần dư khi M>0 là gì?** Từ 0 tới M-1.
2. **Vì sao abs(a)%M không chuẩn hóa số âm đúng?** Nó lấy lớp của độ lớn, có thể khác lớp của a.
3. **Tại sao chỉ cộng M khi phần dư âm?** Một lần cộng đủ đưa phần dư vào miền chuẩn và tránh tạo tổng lớn ở phần dư đã dương.
4. **Hai số đã chuẩn hóa có bảo đảm tổng và tích vừa long long không?** Không. Tổng có thể gần 2M,tích gần M^2.
5. **Phép cộng an toàn dùng điều kiện nào?** So a với M-b trước khi quyết định tạo tổng hay hiệu a-(M-b).
6. **Khi a<b, hiệu chuẩn tính ra sao?** M-(b-a), với hai đối số đã chuẩn hóa.
7. **Ép kiểu sau phép nhân có sửa tràn không?** Không. Cần kiểu đủ rộng ngay khi đánh giá phép nhân.
8. **Unsigned quay vòng có đúng cho mọi modulo M không?** Không. Nó quay vòng theo 2^w, một modulo khác.
9. **Nhân đôi giữ bất biến gì?** Result+a*b đồng dư tích ban đầu; mỗi bước tách bit lẻ rồi chia b cho 2.
10. **Vì sao nhân đôi cũng phải dùng phép cộng an toàn?** Giá trị a+a có thể vượt kiểu dù a<M.
11. **Với M=1, giá trị khởi tạo tích là gì?** 1%M=0 để giữ đúng miền chuẩn.
12. **Có thể suy thứ tự số nguyên từ thứ tự phần dư không?** Không. Lấy modulo không giữ quan hệ lớn–nhỏ.
13. **Phép chia modulo có nằm trong các quy tắc cộng,trừ,nhân này không?** Không. Cần phân tích nghịch đảo hoặc phép chia chính xác với điều kiện riêng.
14. **Cách chọn nhân trực tiếp,kiểu rộng hay nhân đôi dựa vào đâu?** Cận tích trung gian, kiểu hỗ trợ của môi trường và số phép toán toàn bài.

Khi viết lời giải modulo, hãy xác định M,miền lưu phần dư và kiểu của từng trung gian trước khi rút gọn biểu thức. Chuẩn hóa nhất quán cùng các phép toán có hợp đồng rõ ràng giúp giữ công thức đồng dư đúng trên kiểu máy hữu hạn dưới ràng buộc của đề.