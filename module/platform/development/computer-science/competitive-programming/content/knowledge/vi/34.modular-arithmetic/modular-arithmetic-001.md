# Tính gcd, lcm và sử dụng thuật toán Euclid mở rộng

Gcd và lcm xuất hiện trong bài toán chia đều, chu kỳ, rút gọn phân số và đồng bộ các bước lặp. Thuật toán Euclid tính gcd mà không cần phân tích thừa số. Euclid mở rộng còn tìm hệ số Bézout, từ đó hỗ trợ giải phương trình nguyên và tìm nghịch đảo modulo.

Trong lập trình thi đấu, phần toán học thường ngắn nhưng lỗi cài đặt dễ nằm ở trường hợp số 0, dấu của đầu vào, phép nhân khi tính lcm hoặc giả định rằng mọi số đều có nghịch đảo. Một lời giải cần chốt miền giá trị và kiểu số trước khi dùng các công thức.

Bài học xây các phép tính cho số nguyên không âm, giải thích cách mở rộng về mặt toán học cho số âm, rồi đưa chương trình C++17 hoàn chỉnh với cận dữ liệu bảo đảm long long đủ chứa kết quả và trung gian.

## 1. Ước chung lớn nhất và các quy ước ở số 0

Với a,b không đồng thời bằng 0, gcd(a,b) là số nguyên dương lớn nhất chia hết cả a và b. Kí hiệu d|a nghĩa là tồn tại số nguyên k sao cho a=d*k.

Ví dụ:

\[
\gcd(30,18)=6,
\qquad \gcd(35,64)=1.
\]

Hai số có gcd bằng 1 gọi là nguyên tố cùng nhau. Chúng không nhất thiết đều là số nguyên tố: 8 và 15 đều hợp số nhưng gcd(8,15)=1.

Các quy ước dùng trong bài:

\[
\gcd(a,0)=|a|,
\qquad \gcd(0,b)=|b|,
\qquad \gcd(0,0)=0.
\]

Trường hợp (0,0) là một quy ước thuật toán hữu ích. Không giải thích nó bằng “ước dương lớn nhất của cả hai”, vì mọi số dương đều chia hết 0 và không có số lớn nhất trong tập đó.

Gcd không âm và không phụ thuộc dấu:

\[
\gcd(a,b)=\gcd(|a|,|b|).
\]

Tuy nhiên, lấy trị tuyệt đối trong một kiểu số hữu hạn cần được kiểm tra; phần cài đặt chính sẽ giới hạn đầu vào không âm để không gặp vấn đề ở giá trị âm nhỏ nhất của kiểu.

### Phân tích thừa số không phải cách bắt buộc

Nếu đã biết phân tích thừa số, gcd dùng số mũ nhỏ nhất của mỗi thừa số chung. Nhưng việc tìm các thừa số của a,b có thể tốn hơn nhiều so với tính gcd trực tiếp.

Euclid chỉ dùng chia lấy dư. Nó phù hợp khi có nhiều cặp số lớn hoặc khi cần tiếp tục lấy hệ số Bézout mà không cần biết thừa số nguyên tố.

## 2. Bất biến của thuật toán Euclid

Với a>=0,b>0, chia a cho b:

\[
a=qb+r,
\qquad 0\le r<b.
\]

Một số d chia hết a và b khi và chỉ khi d chia hết b và r:

- Nếu d|a,d|b thì d|(a-qb)=r.
- Nếu d|b,d|r thì d|(qb+r)=a.

Hai cặp có cùng tập ước chung, nên:

\[
\gcd(a,b)=\gcd(b,a\bmod b).
\]

Lặp thay (a,b) bằng (b,a%b). Khi b=0, gcd là a theo quy ước. Không tính a%b ở bước b=0.

### Ví dụ 30 và 18

\[
30=1\cdot18+12,
\]

\[
18=1\cdot12+6,
\]

\[
12=2\cdot6+0.
\]

Số dư khác 0 cuối cùng là 6, nên gcd(30,18)=6. Không cần thử các ước 1,2,3,... hoặc phân tích 30 và 18 thành thừa số.

### Cài đặt lặp cho số không âm

```cpp
long long gcdNonnegative(long long a, long long b) {
    // Hop dong: a >= 0, b >= 0.
    while (b != 0) {
        long long remainder = a % b;
        a = b;
        b = remainder;
    }
    return a;
}
```

Hàm xử lý đúng a=0 hoặc b=0, kể cả (0,0). Nếu a<b, bước đầu có thể đổi chỗ qua số dư a; không bắt buộc sắp hai số trước.

### Vì sao số bước là logarithm?

Xét một bước với a>=b>0 và r=a%b. Nếu r<=b/2, đối số nhỏ đã giảm ít nhất một nửa. Nếu r>b/2, số dư ở bước sau là b%r=b-r<b/2.

Vì vậy sau nhiều nhất hai bước, một đại lượng đang giảm đạt mức nhỏ hơn một nửa. Số phép chia là O(log U), với U=max(a,b) dương; có thể viết O(1+log(U+1)) để bao gồm số 0.

Các cặp số Fibonacci liên tiếp là những ví dụ buộc nhiều bước vì thương thường bằng 1. Tuy vậy số bước vẫn logarithm, khác việc thử mọi ước tới a hoặc b.

Hàm lặp dùng O(1) bộ nhớ phụ. Một bản đệ quy theo cùng công thức dùng ngăn xếp theo số bước, tức O(log U) với đầu vào dương.

## 3. Bội chung nhỏ nhất và công thức chia trước khi nhân

Với a,b đều khác 0, lcm(a,b) là bội chung dương nhỏ nhất của |a| và |b|. Bài dùng quy ước:

\[
\operatorname{lcm}(a,0)=\operatorname{lcm}(0,b)=0,
\]

kể cả lcm(0,0)=0.

Với a,b>0, đặt g=gcd(a,b),a=g*u,b=g*v và gcd(u,v)=1. Một bội chung phải chứa đủ phần chung g và cả hai phần nguyên tố cùng nhau u,v, nên:

\[
\operatorname{lcm}(a,b)=g*u*v=\frac{a}{g}b.
\]

Tương đương:

\[
\gcd(a,b)\operatorname{lcm}(a,b)=ab.
\]

Với số nguyên có dấu, vế phải của quan hệ cuối được thay bằng |ab|. Không dùng phép nhân này trực tiếp để tính nếu kiểu số có thể tràn.

### Ví dụ

\[
\operatorname{lcm}(30,18)=\frac{30}{6}\cdot18=90.
\]

Ba chu kỳ dài 6 và 10 cùng quay về điểm đầu sau những bội chung của chúng; thời điểm dương đầu tiên là lcm(6,10)=30. Gcd giúp loại phần thừa bị đếm hai lần khi nhân cả hai chu kỳ.

### Xử lý số 0 trước phép chia

Mã cho đầu vào không âm có thể viết:

```cpp
long long lcmSmall(long long a, long long b) {
    // Hop dong them: ket qua (a/gcd(a,b))*b vua long long.
    if (a == 0 || b == 0) {
        return 0;
    }
    long long g = gcdNonnegative(a, b);
    return (a / g) * b;
}
```

Nếu tính (a/g)*b trước khi xét (0,0), g bằng 0 và phép chia không hợp lệ. Nhánh số 0 cũng diễn đạt đúng quy ước lcm của bài.

### Chia trước giảm nguy cơ, không loại hết nguy cơ tràn

Biểu thức a*b/g có thể tràn ở a*b dù kết quả sau chia vừa kiểu. Dùng (a/g)*b tránh phần nhân thừa g đó.

Nhưng lcm thật sự vẫn có thể lớn hơn giới hạn kiểu. Ví dụ hai số lớn và nguyên tố cùng nhau có lcm bằng tích của chúng. Không được coi việc đổi thứ tự phép tính là một kiểm tra tràn hoàn chỉnh.

Với một giới hạn không âm limit, kiểm tra trước bằng chia:

```cpp
bool lcmWithinLimit(long long a, long long b, long long limit,
                    long long& result) {
    // Hop dong: a,b,limit khong am va vua long long.
    if (a == 0 || b == 0) {
        result = 0;
        return true;
    }
    long long reduced = a / gcdNonnegative(a, b);
    if (reduced > limit / b) {
        return false;
    }
    result = reduced * b;
    return true;
}
```

Tham số result chỉ được dùng như kết quả mới khi hàm trả true. Nhánh đầu bảo đảm phép limit/b phía sau không chia cho 0. Vì reduced,b đều dương, điều kiện reduced<=limit/b tương đương tích không vượt limit mà chưa cần tạo tích.

Có thể đặt limit bằng giá trị lớn nhất mà kiểu kết quả cho phép. Nếu bài cần lcm lớn hơn cả kiểu đó, phải chọn cách biểu diễn khác; một hàm trả false chỉ báo vượt giới hạn đã chọn, không tạo ra giá trị lcm đầy đủ.

## 4. Hệ số Bézout: thêm thông tin vào gcd

Định lý Bézout cho a,b không đồng thời bằng 0 phát biểu tồn tại các số nguyên x,y sao cho:

\[
ax+by=\gcd(a,b).
\]

X hoặc y có thể âm dù a,b đều không âm. Với a=30,b=18:

\[
30(-1)+18(2)=6.
\]

Cặp (-1,2) là một chứng chỉ rằng 6 là một tổ hợp nguyên của 30 và 18. Nếu d chia hết cả 30 và 18, d cũng phải chia hết tổ hợp bằng 6 đó.

Hệ số không duy nhất. Vì 30*3=18*5, có thể thêm 3 vào x và bớt 5 ở y mà không đổi giá trị tổ hợp. Chương trình cần trả một cặp hợp lệ, không nhất thiết cặp có trị tuyệt đối nhỏ nhất hoặc giống một lời giải khác.

### Biến kết quả đệ quy thành hệ số của cặp ban đầu

Giả sử a=qb+r và đã tìm được x1,y1 thỏa:

\[
bx_1+ry_1=g.
\]

Thay r=a-qb:

\[
g=bx_1+(a-qb)y_1
 =ay_1+b(x_1-qy_1).
\]

Vậy hệ số cần trả cho a,b là:

\[
x=y_1,
\qquad y=x_1-\left\lfloor\frac ab\right\rfloor y_1.
\]

Công thức dùng thương a/b, không dùng số dư. Phần gcd vẫn được tính theo cùng chuỗi Euclid; các hệ số được dựng khi quay về từ đệ quy.

### Trường hợp cơ sở

Với b=0,a>0:

\[
a\cdot1+0\cdot0=a,
\]

nên trả g=a,x=1,y=0. Với a=0,b>0, công thức đệ quy sẽ cho một cặp như x=0,y=1.

Với (0,0), bài dùng g=0 và có thể chọn x=y=0 vì 0*x+0*y=0. Đây là trường hợp riêng theo quy ước; mọi cặp hệ số đều cho cùng giá trị 0.

### Cài đặt Euclid mở rộng cho đầu vào không âm

```cpp
struct BezoutResult {
    long long gcd;
    long long x;
    long long y;
};

BezoutResult extendedGcd(long long a, long long b) {
    // Hop dong cua vi du: 0 <= a,b <= 10^9.
    if (a == 0 && b == 0) {
        return {0, 0, 0};
    }
    if (b == 0) {
        return {a, 1, 0};
    }
    BezoutResult next = extendedGcd(b, a % b);
    return {next.gcd, next.y, next.x - (a / b) * next.y};
}
```

Miền 10^9 được ghi rõ để long long đủ cho hệ số và phép nhân trung gian trong ví dụ. Không sao chép nguyên kết luận kiểu số đó sang mọi đầu vào 64 bit mà chưa kiểm tra lại cận.
## 5. Theo dõi hệ số khi quay về từ đệ quy

Với (30,18), các lời gọi là:

```text
(30,18) -> (18,12) -> (12,6) -> (6,0)
```

Quay về theo thứ tự ngược:

| A | B | G | X | Y | Đẳng thức |
|---:|---:|---:|---:|---:|---|
| 6 | 0 | 6 | 1 | 0 | 6*1+0*0=6 |
| 12 | 6 | 6 | 0 | 1 | 12*0+6*1=6 |
| 18 | 12 | 6 | 1 | -1 | 18*1+12*(-1)=6 |
| 30 | 18 | 6 | -1 | 2 | 30*(-1)+18*2=6 |

Ở bước cuối, lời gọi con cho 18*1+12*(-1)=6. Vì 12=30-18:

\[
6=18-12=18-(30-18)=-30+2\cdot18.
\]

Công thức x=y1,y=x1-q*y1 chính là phép thế đó được thực hiện tự động ở mỗi mức. Không chỉ đổi chỗ x1,y1 rồi bỏ phần thương; hệ số của b phải bù lại q lần đóng góp từ a.

### Tính đúng của Euclid mở rộng

Trường hợp cơ sở b=0 trả đúng ax+by=a, với a>=0. Trường hợp (0,0) trả đẳng thức 0=0 theo quy ước.

Giả sử lời gọi con trả đúng gcd(b,a%b)=g và hệ số x1,y1. Bất biến Euclid cho g=gcd(a,b); phép thế ở trên cho a*y1+b*(x1-(a/b)*y1)=g.

Vậy kết quả trả về vừa có gcd đúng vừa có hệ số Bézout đúng. Quy nạp theo số lần chia chứng minh toàn bộ hàm.

Số lời gọi là cùng số bước Euclid, nên O(1+log(U+1)) với U=max(a,b). Các phép cộng,nhân trên kiểu số cố định được tính O(1) trong mô hình của bài; ngăn xếp đệ quy có độ sâu logarithm.

## 6. Giải phương trình nguyên ax+by=c

Giả sử a,b không đồng thời bằng 0 và g=gcd(a,b)>0. Phương trình:

\[
ax+by=c
\]

có nghiệm nguyên khi và chỉ khi:

\[
g\mid c.
\]

**Điều kiện cần:** g chia hết a,b nên cũng chia hết mọi tổ hợp ax+by.

**Điều kiện đủ:** nếu Euclid mở rộng cho a*u+b*v=g và c=g*t, nhân cả hai vế với t:

\[
a(ut)+b(vt)=c.
\]

Vì vậy có thể lấy một nghiệm:

\[
x_0=u\frac cg,
\qquad y_0=v\frac cg.
\]

### Họ mọi nghiệm

Từ một nghiệm (x0,y0), mọi nghiệm có dạng:

\[
x=x_0+\frac bg\,t,
\qquad y=y_0-\frac ag\,t,
\qquad t\in\mathbb Z.
\]

Thay vào ax+by cho hai phần thêm triệt tiêu. Chiều ngược lại dùng việc a/g,b/g nguyên tố cùng nhau để suy ra mọi hiệu giữa hai nghiệm phải có dạng đó.

Ví dụ 6x+9y=30 có g=3 và một chứng chỉ -6+9=3. Nhân 10 cho một nghiệm (-10,10). Họ nghiệm là:

\[
x=-10+3t,
\qquad y=10-2t.
\]

Với t=4, có x=2,y=2 và 6*2+9*2=30. Phương trình 6x+9y=20 không có nghiệm nguyên vì 3 không chia hết 20.

### Các điều kiện bổ sung không tự được giải

Euclid mở rộng cho nghiệm nguyên, chưa bảo đảm x,y không âm hoặc nằm trong một khoảng. Muốn thêm các ràng buộc ấy, cần chọn t thỏa những bất đẳng thức tương ứng.

Không nhận một cặp hệ số âm rồi kết luận phương trình không có nghiệm không âm; một giá trị t khác có thể đổi dấu các hệ số. Ngược lại, có nghiệm nguyên cũng chưa chắc có nghiệm không âm cho một c cụ thể.

Khi a=b=0, phải xét riêng:

- Nếu c=0, mọi cặp nguyên là nghiệm.
- Nếu c khác 0, không có nghiệm.

Không dùng phép c/g trong trường hợp này vì g=0.

Ngoài ra, hệ số u,v của gcd vừa long long không có nghĩa u*(c/g),v*(c/g) cũng vừa. Cần kiểm tra tích theo ràng buộc c trước khi tạo nghiệm số cụ thể.

## 7. Nghịch đảo modulo từ hệ số Bézout

Với modulo M>=2, số a có nghịch đảo modulo M khi tồn tại x sao cho:

\[
ax\equiv1\pmod M.
\]

Điều này tương đương có số nguyên y thỏa:

\[
ax+My=1.
\]

Theo Bézout, nghịch đảo tồn tại khi và chỉ khi:

\[
\gcd(a,M)=1.
\]

Nếu Euclid mở rộng trả ax+My=1, x là một nghịch đảo; chuẩn hóa nó về [0,M) để có biểu diễn không âm.

### Ví dụ không cần modulo nguyên tố

\[
35\cdot11+64\cdot(-6)=1,
\]

nên 11 là nghịch đảo của 35 modulo 64. Modulo 64 là hợp số nhưng điều đó không cản trở, vì gcd(35,64)=1.

Với a=3,M=10, có 3*(-3)+10*1=1. Hệ số -3 chuẩn hóa thành 7, và 3*7=21 có dư 1 modulo 10.

Ngược lại, 6 không có nghịch đảo modulo 10 vì gcd(6,10)=2. Không lấy một hệ số của đẳng thức 6x+10y=2 rồi coi nó là nghịch đảo cho mục tiêu bằng 1.

### Hàm lấy nghịch đảo trong miền của ví dụ

Hàm sau dùng BezoutResult và extendedGcd đã định nghĩa ở trên, cùng header <optional>. Modulo được giới hạn để hai đối số đưa vào Euclid mở rộng vẫn thuộc [0,10^9].

```cpp
#include <optional>
using namespace std;

optional<long long> modularInverse(long long a, long long modulus) {
    // Hop dong: 2 <= modulus <= 10^9; a vua long long.
    a %= modulus;
    if (a < 0) {
        a += modulus;
    }

    BezoutResult result = extendedGcd(a, modulus);
    if (result.gcd != 1) {
        return nullopt;
    }
    long long inverse = result.x % modulus;
    if (inverse < 0) {
        inverse += modulus;
    }
    return inverse;
}
```

Cách `%` rồi chỉ cộng M khi số dư âm tránh cộng thừa một M vào mọi trường hợp. Khi dùng modulo gần giới hạn kiểu trong các bài khác, biểu thức `(x%M+M)%M` cũng cần xét tổng trung gian; không coi mọi cách chuẩn hóa tương đương toán học đều an toàn như nhau trên kiểu hữu hạn.

ModularInverse không được gọi với M=0 hoặc M=1 theo hợp đồng trên. Trong miền M>=2, a=0 không có nghịch đảo vì gcd(0,M)=M.

### Chia trong modulo không phải chia nguyên

Muốn tính a/b modulo M bằng nghịch đảo, cần b có nghịch đảo:

\[
\frac ab\pmod M
\quad\text{được hiểu là}\quad a\,b^{-1}\pmod M.
\]

Ví dụ 3/2 modulo 5 là 3*3 mod5=4 vì nghịch đảo của 2 là 3. Nó không bằng kết quả chia nguyên 3/2=1 trong C++.

Công thức lũy thừa b^(M-2) thường dùng khi M nguyên tố và b không chia hết cho M. Nó không áp dụng nguyên trạng cho mọi modulo hợp số. Euclid mở rộng kiểm tra trực tiếp điều kiện nguyên tố cùng nhau và hoạt động với mọi M trong miền đã nêu khi gcd bằng 1.

## 8. Phương trình đồng dư ax≡b modulo M

Với M>=2, phương trình:

\[
ax\equiv b\pmod M
\]

tương đương phương trình nguyên ax+My=b. Gọi g=gcd(a,M). Có nghiệm khi và chỉ khi g chia hết b.

Nếu có nghiệm, chia **cả hệ số và modulo** cho g:

\[
\frac ag x\equiv\frac bg\pmod {M/g}.
\]

Khi M/g>=2, a/g có nghịch đảo theo modulo mới vì hai số nguyên tố cùng nhau. Tìm một nghiệm x0 modulo M/g, rồi các nghiệm phân biệt modulo M là:

\[
x_0+t\frac Mg,\qquad t=0,1,\ldots,g-1.
\]

Nếu M/g=1, đồng dư rút gọn không còn ràng buộc: mọi số nguyên x thỏa, tương ứng mọi lớp dư modulo M. Không gọi hàm nghịch đảo yêu cầu modulo ít nhất 2 trong trường hợp này.

### Ví dụ 6x≡8 modulo 14

Gcd(6,14)=2 và 2 chia hết 8, nên chia cả ba số cho 2:

\[
3x\equiv4\pmod7.
\]

Nghịch đảo của 3 modulo 7 là 5, nên x≡20≡6 modulo 7. Có hai nghiệm phân biệt modulo 14 là 6 và 13.

Kiểm tra: 6*6=36 có dư 8 modulo14; 6*13=78 cũng có dư 8. Nếu giữ modulo 14 sau khi chia hệ số, sẽ tạo một bài toán khác.

## 9. Bài toán hoàn chỉnh

Cho Q cặp số nguyên không âm a,b. Với mỗi cặp, hãy in:

1. G=gcd(a,b).
2. L=lcm(a,b), dùng quy ước L=0 khi một trong hai số bằng 0.
3. Một cặp số nguyên X,Y thỏa a*X+b*Y=G.

Với (0,0), dùng G=L=0 và chương trình minh họa chọn X=Y=0.

Ràng buộc:

\[
1\le Q\le200000,
\qquad 0\le a,b\le10^9.
\]

Các hệ số không duy nhất. Đầu ra được xem là hợp lệ khi gcd,lcm đúng và đẳng thức Bézout đúng; không yêu cầu tối ưu độ lớn hệ số.

### Dữ liệu vào và ra

Dòng đầu chứa Q. Mỗi dòng tiếp theo chứa a,b.

Với mỗi cặp, in một dòng G L X Y, cách nhau bởi dấu cách.

Ví dụ vào:

```text
4
30 18
0 7
0 0
35 64
```

Một kết quả hợp lệ:

```text
6 90 -1 2
7 0 0 1
0 0 0 0
1 2240 11 -6
```

Dòng cuối đúng vì 35*11-64*6=1 và lcm(35,64)=35*64=2240. Một chương trình khác có thể in hệ số khác mà vẫn đúng; khi tự đối chiếu, cần kiểm tra đẳng thức thay vì ép toàn bộ dòng giống mẫu.

## 10. Cài đặt C++17 đầy đủ

```cpp
#include <iostream>
using namespace std;

struct BezoutResult {
    long long gcd;
    long long x;
    long long y;
};

BezoutResult extendedGcd(long long a, long long b) {
    if (a == 0 && b == 0) {
        return {0, 0, 0};
    }
    if (b == 0) {
        return {a, 1, 0};
    }
    BezoutResult next = extendedGcd(b, a % b);
    long long x = next.y;
    long long y = next.x - (a / b) * next.y;
    return {next.gcd, x, y};
}

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int queryCount;
    if (!(cin >> queryCount)) {
        return 0;
    }
    for (int i = 0; i < queryCount; ++i) {
        long long a, b;
        cin >> a >> b;

        BezoutResult result = extendedGcd(a, b);
        long long lcm = 0;
        if (a != 0 && b != 0) {
            lcm = (a / result.gcd) * b;
        }

        cout << result.gcd << ' ' << lcm << ' '
             << result.x << ' ' << result.y << '\n';
    }
    return 0;
}
```

### Vì sao long long đủ trong bài này?

Vì a,b<=10^9, lcm không vượt a*b<=10^18. Chia trước khi nhân giữ trung gian trong cận đó, và trường hợp số 0 được tách trước khi chia.

Các hệ số sinh bởi Euclid mở rộng chuẩn trong miền này có độ lớn được chặn theo max(1,a,b). Một cận bảo thủ cho tích thương với một hệ số là 10^18, rồi phép cộng hoặc trừ còn nhỏ hơn nhiều giới hạn long long 64 bit có dấu. Vì thế công thức truy hồi an toàn theo cận đầu vào đã chọn.

Khi kiểm tra đẳng thức bằng số trong miền này, các tích a*X,b*Y cũng nằm trong cận kiểu rộng phù hợp. Với đầu vào tổng quát hơn, riêng phép kiểm tra một kết quả cũng phải tránh tràn, không chỉ hàm tạo kết quả.

Mã không dùng một kiểu 128 bit mở rộng của trình biên dịch. Nếu bài cho số gần giới hạn 64 bit, cần thiết kế kiểu trung gian, kiểm tra tràn hoặc số nguyên lớn theo môi trường cho phép; không chỉ thay giới hạn đề rồi giữ mọi lập luận cũ.

### Chi phí của chương trình

Với U=10^9 là cận số đầu vào, mỗi cặp mất O(1+log(U+1)) phép toán kiểu số cố định. Tính lcm từ gcd đã có là O(1) bổ sung.

Tổng thời gian O(Q*(1+log(U+1))), ngoài lượng nhập xuất cùng bậc số cặp. Chương trình xử lý từng cặp, không giữ toàn bộ đầu vào. Bộ nhớ phụ là ngăn xếp đệ quy O(log(U+1)) cho cặp đang xét.
## 11. Số âm, chuẩn hóa dấu và giới hạn biểu diễn

Về mặt toán học, có thể tìm hệ số cho số nguyên có dấu bằng cách giải:

\[
|a|X+|b|Y=g,
\]

rồi đổi dấu hệ số ứng với đối số âm:

\[
x=\begin{cases}-X,&a<0,\\X,&a\ge0,\end{cases}
\qquad
y=\begin{cases}-Y,&b<0,\\Y,&b\ge0.\end{cases}
\]

Khi đó ax+by=g và g không âm. Chẳng hạn gcd(-30,18)=6; từ hệ số (-1,2) của 30,18, lấy x=1,y=2 cho -30*1+18*2=6.

Không đưa số âm tùy ý vào mã đệ quy của bài rồi mặc nhiên giữ hợp đồng g>=0. Trong C++, chia số nguyên có dấu và phần dư theo quy tắc của ngôn ngữ; phần dư âm có thể làm trường hợp cơ sở trả một gcd mang dấu không mong muốn nếu không chuẩn hóa.

### Trị tuyệt đối của giá trị âm nhỏ nhất

Một kiểu có dấu có miền bất đối xứng: trị tuyệt đối của giá trị âm nhỏ nhất không biểu diễn được trong cùng kiểu đó. Với long long 64 bit, -2^63 có độ lớn 2^63, lớn hơn giá trị dương lớn nhất 2^63-1.

Vì vậy gọi abs, llabs hoặc đổi dấu bằng `-a` không tự giải quyết mọi đầu vào long long. Nếu đề có thể chạm đầu mút này, phải chọn cách lấy độ lớn và kiểu kết quả phù hợp, chẳng hạn kiểu rộng hơn được hỗ trợ, biểu diễn unsigned có kiểm soát hoặc số nguyên lớn.

Bài hoàn chỉnh tránh vấn đề này bằng hợp đồng a,b không âm và không vượt 10^9. Khi tái sử dụng mã, giữ hoặc thay hợp đồng một cách có chủ đích, không chỉ sửa kiểu khai báo rồi bỏ qua miền giá trị.

## 12. Dùng gcd,lcm trên nhiều số và các ứng dụng nhỏ

### Gcd của một dãy

Dùng tính kết hợp:

\[
\gcd(a,b,c)=\gcd(\gcd(a,b),c).
\]

Với dãy số không âm, có thể bắt đầu current=0 rồi gộp từng phần tử. Vì gcd(0,a)=a, cách khởi tạo đó hoạt động tự nhiên kể cả khi có số 0.

Nếu current đã bằng 1, gộp thêm số nguyên không âm không thể làm gcd giảm thấp hơn 1 hay tăng trở lại, nên có thể dừng tính gcd nếu không còn yêu cầu xử lý khác. Tuy nhiên vẫn phải đọc đủ dữ liệu cần đọc theo định dạng đầu vào.

Quy ước kết quả cho dãy rỗng thuộc về đề bài. Một giá trị khởi tạo tiện cho fold không tự thay cho định nghĩa mà đề yêu cầu.

### Lcm của một dãy

Có thể gộp lcm từng cặp, khởi tạo current=1 cho một dãy các số dương. Lcm tăng theo quan hệ chia hết khi gộp thêm số dương, nên cần kiểm tra giới hạn trước mỗi phép nhân.

Nếu dãy có số 0 và dùng quy ước lcm với 0 bằng 0, lcm cuối của toàn dãy bằng 0. Do đó việc dừng ngay vì một lcm trung gian vượt giới hạn có thể không phản ánh kết quả cuối nếu một số 0 còn xuất hiện phía sau.

Nếu cần kết quả cuối chính xác theo quy ước đó, có thể kiểm tra có số 0 trong toàn bộ dữ liệu trước, hoặc tiếp tục đọc và quản lý trạng thái vượt giới hạn cho tới khi biết đủ thông tin. Không bỏ qua trường hợp này khi dùng một hàm trả cờ overflow trong phép gộp.

### Rút gọn phân số

Với tử p,mẫu q khác 0, lấy g=gcd(|p|,|q|), rồi chia cả tử và mẫu cho g. Nếu muốn mẫu dương, đổi dấu cả hai khi cần.

Ví dụ -42/56 rút thành -3/4. Phân số 0/17 rút thành 0/1 theo quy tắc mẫu dương. Cặp 0/0 không phải một phân số hợp lệ; quy ước gcd(0,0)=0 không làm phép chia đó có nghĩa.

### Chu kỳ có điểm bắt đầu khác nhau

Lcm cho chu kỳ lặp chung khi hai quá trình bắt đầu cùng pha. Nếu một quá trình xảy ra tại t≡r1 modulo p1, quá trình kia tại t≡r2 modulo p2, thời điểm gặp đầu tiên còn phụ thuộc các pha.

Ví dụ t≡1 modulo4 và t≡3 modulo6 có lần gặp đầu ở t=9, rồi lặp sau mỗi lcm(4,6)=12. Giá trị 12 là chu kỳ chung, không phải thời điểm gặp đầu trong ví dụ.

Điều kiện tương thích liên quan gcd(p1,p2) chia hết hiệu r2-r1. Khi đề có pha lệch, không chỉ lấy lcm rồi coi đã giải xong bài đồng bộ.

## 13. Gcd,lcm và modulo: không tùy ý đổi thứ tự phép tính

### Gcd không được giữ bởi việc giảm cả hai số theo modulo bất kỳ

Euclid cho gcd(a,b)=gcd(b,a%b). Đây là phép biến đổi có đối số b đi kèm, không phải quyền thay cả hai số bằng phần dư theo một modulo M bất kỳ.

Ví dụ:

\[
\gcd(6,10)=2,
\]

nhưng giảm cả hai theo modulo5 cho 1 và 0, có gcd bằng 1. Nếu bài hỏi gcd của các số gốc, không lấy chúng modulo 10^9+7 trước chỉ vì kết quả cuối có thể cần dùng modulo.

Riêng quan hệ gcd(a,M)=gcd(a mod M,M) là đúng khi chuẩn hóa dấu phù hợp, vì chính M là đối số chia ở Euclid. Hàm nghịch đảo ở trên tận dụng quan hệ đó.

### Chia chính xác trước rồi mới giảm modulo khi tính lcm

Với a,b>0,g=gcd(a,b), biểu thức lcm=(a/g)*b có phép chia nguyên chính xác. Nếu chỉ cần lcm modulo M, có thể giảm các thừa số **sau phép chia chính xác a/g**, rồi nhân theo kiểu an toàn.

Không thay bằng “lấy a*b modulo M rồi chia nguyên cho g”. Phép modulo đã làm mất một bội của M và phép chia không giữ lại thông tin đó.

Ví dụ a=6,b=10,g=2,M=8:

\[
\operatorname{lcm}(6,10)\bmod8=30\bmod8=6.
\]

Nhưng (6*10 mod8)/2=4/2=2, sai. Cũng không có nghịch đảo của 2 modulo8 để biến phép chia đó thành một phép chia modulo hợp lệ.

Khi a/g,b còn vừa kiểu gốc, có thể tính phần dư của chúng trước phép nhân để giảm trung gian. Dù vậy tích của hai số dư vẫn cần một kiểu đủ rộng theo cận M.

### Khử một hệ số trong đồng dư

Từ c*x≡c*y modulo M, không luôn suy ra x≡y modulo M nếu gcd(c,M) khác 1. Hệ số c có thể không có nghịch đảo.

Chẳng hạn 2*1≡2*5 modulo8, nhưng 1 không đồng dư 5 modulo8. Muốn khử phải điều chỉnh modulo theo gcd hoặc dùng điều kiện nguyên tố cùng nhau phù hợp.

Đây là cùng nguyên nhân với việc chia cả hệ số và modulo trong phương trình ax≡b ở phần trước.

## 14. Dùng thư viện chuẩn với hợp đồng đúng

C++17 có std::gcd và std::lcm trong header <numeric>. Với dữ liệu và kết quả nằm trong miền kiểu số phù hợp, chúng thuận tiện khi không cần tự viết phần Euclid.

```cpp
#include <numeric>
using namespace std;

long long g = gcd(a, b);
```

Nhưng có ba điểm cần giữ:

- Gcd của thư viện không trả kèm hệ số Bézout; cần Euclid mở rộng cho đẳng thức ax+by=g.
- Lcm không phải một phép kiểm tra overflow tự động. Không gọi trên một miền mà kết quả không biểu diễn được rồi mong nhận một cờ lỗi.
- Các điều kiện biểu diễn trị tuyệt đối và kiểu chung vẫn quan trọng khi đầu vào có giá trị âm nhỏ nhất hoặc trộn kiểu có dấu với không dấu.

Việc thư viện xử lý gọn một công thức không thay cho phân tích miền số. Trong bài hoàn chỉnh, cận 10^9 làm long long đủ; trong một bài khác, phải đọc lại giới hạn trước khi giữ cùng mã.

## 15. Những lỗi thường gặp

| Lỗi | Hậu quả hoặc cách sửa |
|---|---|
| Tính a%b khi b=0 | Phép chia lấy dư không hợp lệ; kiểm tra điều kiện dừng trước |
| Giải thích gcd(0,0) bằng ước dương lớn nhất | Không có ước dương lớn nhất; 0 là quy ước thuật toán |
| Tính a*b/g trong kiểu dễ tràn | Tích có thể tràn trước khi chia; chia đúng cho g trước |
| Cho rằng (a/g)*b không bao giờ tràn | Lcm thật có thể vượt kiểu; kiểm tra bằng limit/b trước |
| Tính lcm(0,0) bằng công thức chia g | Chia cho 0; xử lý số 0 trước |
| Chỉ đổi chỗ x1,y1 trong Euclid mở rộng | Thiếu phần thương q*y1 của hệ số mới |
| Dùng a%b thay a/b trong công thức hệ số | Nhầm thương và số dư, đẳng thức Bézout không giữ |
| Ép hệ số x,y đều không âm | Bézout cho nghiệm nguyên; hệ số âm có thể cần thiết |
| So hệ số với đúng một cặp mẫu | Hệ số không duy nhất; kiểm tra đẳng thức và gcd |
| Dùng c/g khi g=0 | Trường hợp a=b=0 cần tách riêng |
| Nhận mọi g là có nghịch đảo | Chỉ gcd(a,M)=1 mới cho nghịch đảo của a modulo M |
| Dùng a^(M-2) với mọi modulo | Cần các điều kiện thích hợp, không phải công thức chung cho hợp số |
| Chuẩn hóa bằng abs trên mọi long long | Giá trị âm nhỏ nhất có độ lớn không nằm trong cùng kiểu có dấu |
| Chia đồng dư cho g nhưng giữ nguyên modulo | Có thể tạo bài toán khác; phải chia modulo khi dùng phép rút gọn đó |
| Lấy modulo hai số trước khi tính gcd gốc | Nói chung không bảo toàn gcd |
| Có nghiệm nguyên thì kết luận có nghiệm không âm | Cần xét thêm tham số t và các bất đẳng thức |

Một lỗi số học có thể chỉ xuất hiện ở cận trên nên dễ bị nhầm là lỗi thuật toán. Khi kiểm tra, cần tách đẳng thức toán học khỏi việc các trung gian có nằm trong kiểu số được chọn hay không.

## 16. Tự tạo ca kiểm thử và đối chiếu

Các gợi ý dưới đây dành cho quá trình luyện tập. Chúng chưa phải thông báo đã biên dịch, chạy mã hoặc nhận Accepted.

### Những cặp số nhỏ có thể tính bằng tay

| A | B | Gcd | Lcm | Một cặp X,Y hợp lệ |
|---:|---:|---:|---:|---|
| 0 | 0 | 0 | 0 | 0,0 |
| 0 | 7 | 7 | 0 | 0,1 |
| 7 | 0 | 7 | 0 | 1,0 |
| 1 | 1 | 1 | 1 | 0,1 |
| 12 | 18 | 6 | 36 | -1,1 |
| 30 | 18 | 6 | 90 | -1,2 |
| 35 | 64 | 1 | 2240 | 11,-6 |
| 8 | 24 | 8 | 24 | 1,0 |

Không yêu cầu hàm luôn trả chính xác cặp trong bảng. Với 30,18, cặp (2,-3) cũng đúng vì 60-54=6. Bảng chỉ cho một chứng chỉ dễ kiểm tra.

Nên thêm a=b, một số chia hết số còn lại, hai số nguyên tố cùng nhau và hai số có thừa số chung lớn. Hoán đổi a,b phải giữ gcd,lcm dù hệ số có thể đổi theo cách cài.

### Lời giải tham chiếu trên số nhỏ

Khi cả hai số dương và nhỏ, thử các d từ 1 tới min(a,b), giữ d lớn nhất chia hết cả hai để đối chiếu gcd. Với một số bằng 0, dùng quy ước đúng; không lấy cận min=0 rồi kết luận gcd phải bằng 0.

Để kiểm tra lcm trên số nhỏ dương, có thể thử các bội hoặc duyệt từ 1 tới a*b, lấy số đầu chia hết cả a,b. Xử lý số 0 riêng để không thực hiện phép chia cho 0.

Cách chậm này độc lập với công thức Euclid và phù hợp để đối chiếu một miền nhỏ. Không dùng nó cho giới hạn 10^9.

### Kiểm tra một chứng chỉ Bézout

Với kết quả G,X,Y:

1. G phải không âm.
2. Nếu G=0, theo miền không âm của bài phải có a=b=0.
3. Nếu G>0, kiểm tra a%G=0 và b%G=0.
4. Kiểm tra a*X+b*Y=G bằng kiểu trung gian đủ rộng.

Các điều kiện G là một ước chung dương và G là tổ hợp nguyên của a,b tạo một chứng chỉ gcd: mọi ước chung khác đều phải chia G. Vì vậy không chỉ nhìn vào một cặp hệ số giống mẫu.

Đối với lcm, khi một số bằng 0 phải nhận 0. Với a,b dương nhỏ, có thể kiểm tra L chia hết cả hai và G*L=a*b, với phép nhân không tràn. Dùng một phép nhân sai để kiểm tra một hàm đúng có thể tạo báo lỗi giả.

### Các quan hệ để sinh thêm ca đối chiếu

- Gcd(a,b)=gcd(b,a),lcm(a,b)=lcm(b,a).
- Với k dương và các số còn trong miền, gcd(k*a,k*b)=k*gcd(a,b),lcm(k*a,k*b)=k*lcm(a,b).
- Gcd(a,b)=gcd(a,b+t*a) với t nguyên khi các phép tính và miền dữ liệu được xử lý phù hợp.
- Nếu a,b dương và a chia hết b theo nghĩa b là bội của a, gcd bằng a và lcm bằng b.
- Nếu a,b nguyên tố cùng nhau, lcm bằng a*b, miễn phép nhân được kiểm tra bằng kiểu đủ rộng.

Khi dùng các biến đổi này, không vô tình tạo một số ngoài cận đầu vào hoặc tràn ngay trong chương trình sinh test.

### Ca cho nghịch đảo và phương trình nguyên

Nên kiểm tra nghịch đảo với:

```text
35 modulo 64: nghich dao 11
3 modulo 10: nghich dao 7
6 modulo 10: khong co
0 modulo 7: khong co
-3 modulo 10: nghich dao 3 sau chuan hoa
1 modulo 2: nghich dao 1
```

Kiểm tra a*inverse có phần dư chuẩn hóa bằng 1, không chỉ so inverse với một biến được suy từ cùng mã sai. Nếu a âm, phần dư trong C++ có thể âm; cần chuẩn hóa trước khi đối chiếu biểu diễn trong [0,M).

Với phương trình ax+by=c, thử g chia hết c và không chia hết c; thêm a=0 hoặc b=0; tách cả a=b=0,c=0 khỏi a=b=0,c khác 0. Nếu cần x,y không âm, kiểm tra riêng điều kiện chọn t chứ không chỉ điều kiện g|c.

### Kiểm tra cận và phản hồi hệ thống chấm

Trong miền của bài, thử a=b=10^9 và cặp 999999999,1000000000. Cặp sau có gcd=1 và lcm=999999999000000000, giúp phát hiện việc lưu tích bằng int.

Các cặp Fibonacci liên tiếp trong cận, chẳng hạn 701408733 và 433494437, tạo nhiều bước Euclid. Các cặp có một số 0 kiểm tra nhánh dừng và tránh chia cho 0.

Nếu bị Wrong Answer, đối chiếu trước G và đẳng thức a*X+b*Y=G, rồi kiểm tra phép lcm và quy ước ở 0. Nếu bị lỗi thực thi, xem các phép chia, chỉ số đệ quy và giá trị vượt kiểu. Nếu lcm sai chỉ ở số lớn, ưu tiên kiểm tra kiểu của phép nhân và thứ tự chia trước khi thay thuật toán gcd.

Nếu bài nhận số có dấu hoặc cận lớn hơn ví dụ, đọc lại hợp đồng của abs, kiểu trung gian và phép nhân hệ số. Cùng một công thức toán học có thể đúng nhưng cài đặt kiểu số không còn đủ theo ràng buộc mới.

## 17. Câu hỏi tự kiểm tra

1. **Vì sao gcd(a,b)=gcd(b,a%b)?** Hai cặp có cùng tập ước chung nhờ a=q*b+r.
2. **Gcd(0,0)=0 có phải do có ước dương lớn nhất bằng 0 không?** Không. Đó là quy ước; tập ước dương chung không có phần tử lớn nhất.
3. **Lcm được tính thế nào để giảm nguy cơ tràn?** Tách số 0, rồi dùng (a/gcd(a,b))*b và kiểm tra tích nếu miền có thể vượt kiểu.
4. **Vì sao chia trước chưa đủ để an toàn?** Lcm thật vẫn có thể lớn hơn giới hạn kết quả.
5. **Euclid mở rộng trả thêm điều gì?** Hệ số nguyên X,Y sao cho a*X+b*Y=gcd(a,b).
6. **Công thức đổi hệ số từ lời gọi con là gì?** X=Y1,Y=X1-(a/b)*Y1.
7. **Hệ số có phải duy nhất hoặc đều không âm không?** Không. Cần một cặp nguyên hợp lệ theo yêu cầu bài.
8. **Khi nào ax+by=c có nghiệm nguyên với a,b không đồng thời 0?** Khi gcd(a,b) chia hết c.
9. **Khi nào a có nghịch đảo modulo M>=2?** Khi gcd(a,M)=1.
10. **Modulo hợp số có thể có nghịch đảo không?** Có, nếu phần tử nguyên tố cùng nhau với modulo.
11. **Có thể lấy modulo hai số trước khi tính gcd gốc không?** Nói chung không; chỉ dùng những phép biến đổi đã được chứng minh như bước Euclid.
12. **Vì sao cần kiểm tra kiểu khi mở rộng cận?** Tích lcm, hệ số truy hồi, nghiệm nhân c/g và cả phép kiểm tra kết quả đều có trung gian riêng.

Khi dùng gcd,lcm và Euclid mở rộng, hãy nối đúng bất biến chia lấy dư với hợp đồng số 0, dấu và kiểu dữ liệu. Từ một chứng chỉ Bézout đúng, có thể suy ra điều kiện giải phương trình và nghịch đảo modulo, nhưng mọi phép chia và phép nhân tiếp theo vẫn phải phù hợp ràng buộc của đề.