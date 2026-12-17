# Sử dụng Chinese Remainder Theorem với các mô đun phù hợp

Chinese Remainder Theorem, viết tắt CRT, kết hợp nhiều điều kiện số dư thành một điều kiện duy nhất. Nó xuất hiện trong bài toán chu kỳ có pha lệch, tìm số theo các phép chia dư và ghép thông tin từ nhiều mô đun.

Điều cần kiểm tra đầu tiên là quan hệ giữa các mô đun. Với các mô đun đôi một nguyên tố cùng nhau, mọi bộ số dư đều có nghiệm và nghiệm duy nhất theo tích các mô đun. Nếu các mô đun có ước chung, hệ có thể mâu thuẫn; khi có nghiệm, chu kỳ chung là lcm chứ không nhất thiết là tích.

Bài học bắt đầu từ CRT cổ điển, suy ra quy trình ghép hai đồng dư tổng quát bằng Euclid mở rộng, rồi xây chương trình C++17 ghép nhiều điều kiện trong miền kiểu số được kiểm soát.

## 1. Hệ đồng dư và dạng nghiệm cần trả

Xét hệ:

\[
x\equiv a_i\pmod {m_i},
\qquad i=1,2,\ldots,k,
\]

với mọi m_i>0. Mỗi điều kiện nói rằng m_i chia hết x-a_i.

Có thể chuẩn hóa số dư về [0,m_i). Ví dụ x≡-1 modulo6 và x≡5 modulo6 là cùng một điều kiện. Phải xử lý số dư âm theo quy ước chuẩn, không thay a_i bằng trị tuyệt đối.

Nếu hệ có nghiệm, muốn biểu diễn toàn bộ nghiệm bằng:

\[
x\equiv R\pmod M,
\qquad 0\le R<M.
\]

Mọi nghiệm nguyên khi đó là R+tM với t nguyên. R là nghiệm không âm nhỏ nhất, còn M là chu kỳ chung nhỏ nhất dương.

### Nghiệm không âm khác nghiệm dương

Nếu R>0, R cũng là nghiệm dương nhỏ nhất. Nếu R=0, nghiệm dương nhỏ nhất là M, không phải 0.

Đề cần “số nhỏ nhất”, “số không âm nhỏ nhất” hay “số dương nhỏ nhất” có thể yêu cầu các đầu ra khác nhau. Bài hoàn chỉnh dưới đây trả cặp R,M chuẩn để người học thấy rõ cả một lớp nghiệm.

### Modulo 1 và modulo 0

Modulo1 luôn có số dư chuẩn 0; điều kiện đó không hạn chế x. Nó là một điều kiện hợp lệ và sẽ được xử lý như một trường hợp suy biến.

Modulo0 không nằm trong hợp đồng. Không đưa m_i=0 vào `%`,gcd rồi dùng công thức CRT như mô đun dương. Nếu một đề dùng một kí hiệu riêng cho phương trình x=a, phải thiết kế xử lý phương trình đó riêng.

## 2. CRT khi các mô đun đôi một nguyên tố cùng nhau

Giả sử:

\[
\gcd(m_i,m_j)=1\quad\text{với mọi }i\ne j.
\]

Khi đó hệ có nghiệm với mọi a_i và nghiệm duy nhất modulo:

\[
M=m_1m_2\cdots m_k.
\]

“Đôi một” là yêu cầu cho từng cặp. Chỉ biết gcd của tất cả mô đun bằng 1 chưa đủ để suy ra điều kiện này.

Ví dụ các mô đun 6,10,15 có gcd chung bằng 1 nhưng từng cặp vẫn có ước chung lớn hơn 1. Không dùng CRT theo tích như thể chúng đôi một nguyên tố cùng nhau.

### Công thức dựng bằng nghịch đảo

Đặt M_i=M/m_i. Với m_i>1, do các mô đun đôi một nguyên tố cùng nhau:

\[
\gcd(M_i,m_i)=1.
\]

Vì vậy M_i có nghịch đảo u_i modulo m_i. Khi ấy:

\[
x\equiv\sum_{i=1}^{k}a_iM_iu_i\pmod M.
\]

Với một mô đun m_j, mọi hạng i khác j chứa thừa số m_j nên bằng 0 modulo m_j. Hạng j còn a_j vì M_j*u_j≡1 modulo m_j. Do đó tổng thỏa mọi điều kiện.

Các điều kiện modulo1 có thể bỏ trước khi dùng công thức nghịch đảo. Nếu tất cả mô đun bằng 1, hệ biểu diễn mọi số nguyên: R=0,M=1.

### Vì sao nghiệm duy nhất modulo tích?

Nếu x,y đều là nghiệm, x-y chia hết mọi m_i. Vì các mô đun đôi một nguyên tố cùng nhau, tích M cũng chia hết x-y.

Vậy mọi nghiệm cùng một lớp modulo M. Ngược lại, thêm một bội của M vào một nghiệm vẫn giữ mọi số dư.

### Ví dụ cổ điển

\[
x\equiv2\pmod3,
\qquad x\equiv3\pmod5,
\qquad x\equiv2\pmod7.
\]

Ba mô đun đôi một nguyên tố cùng nhau, M=105. Một nghiệm là 23 vì:

```text
23 % 3 = 2
23 % 5 = 3
23 % 7 = 2
```

Tất cả nghiệm là 23+105t. Trong [0,105) chỉ có nghiệm 23.

Công thức tổng ở trên là cách chứng minh và dựng về toán học. Khi cài, các tích a_i*M_i*u_i có thể vượt kiểu dù M còn vừa; không nhân thô rồi mới `%` nếu chưa kiểm tra cận.

## 3. Mô đun không nguyên tố cùng nhau: có thể mâu thuẫn

Xét hai điều kiện:

\[
x\equiv a\pmod m,
\qquad x\equiv b\pmod n,
\]

với m,n>0. Đặt g=gcd(m,n).

Nếu x thỏa cả hai, x=a+mt=b+nu với t,u nguyên, nên:

\[
b-a=mt-nu.
\]

G chia hết cả m,n nên phải chia hết b-a. Vì vậy điều kiện cần là:

\[
a\equiv b\pmod g.
\]

Điều kiện này cũng đủ, như phép ghép ở phần tiếp theo sẽ xây một nghiệm cụ thể.

### Hai ví dụ đối lập

Hệ:

\[
x\equiv2\pmod6,
\qquad x\equiv6\pmod8
\]

có g=2 và 6-2=4 chia hết 2. Nghiệm chuẩn là x≡14 modulo24.

Hệ:

\[
x\equiv1\pmod4,
\qquad x\equiv2\pmod6
\]

có g=2 nhưng 2-1=1 không chia hết 2, nên vô nghiệm. Điều kiện đầu buộc x lẻ còn điều kiện sau buộc x chẵn.

Không có một phép lấy modulo cuối cùng nào sửa được mâu thuẫn này. Phải phát hiện trước khi cố tìm nghịch đảo hoặc dựng nghiệm.

### Chu kỳ khi có ước chung

Nếu x,y là hai nghiệm, x-y chia hết cả m,n, nên chia hết lcm(m,n). Ngược lại, cộng một bội của lcm vào một nghiệm giữ cả hai điều kiện.

Vì vậy khi có nghiệm, lớp nghiệm duy nhất là modulo:

\[
L=\operatorname{lcm}(m,n)=m\frac ng.
\]

Với mô đun 6 và 8, chu kỳ là 24, không phải 48. Dùng tích sẽ không biểu diễn lớp nghiệm với chu kỳ nhỏ nhất và có thể bỏ những nghiệm hợp lệ khi dùng nó như một bước nhảy bắt buộc.

## 4. Suy ra công thức ghép hai đồng dư

Giả sử đã chuẩn hóa 0<=a<m và 0<=b<n. Viết mọi nghiệm của điều kiện đầu dưới dạng:

\[
x=a+mt.
\]

Thế vào điều kiện thứ hai:

\[
mt\equiv b-a\pmod n.
\]

Đặt g=gcd(m,n). Nếu g không chia hết b-a, trả vô nghiệm. Nếu có, chia cả hệ số,vế phải và modulo cho g:

\[
\frac mg\,t\equiv\frac{b-a}{g}\pmod {n/g}.
\]

Hai số m/g và n/g nguyên tố cùng nhau. Khi n/g>1, tìm nghịch đảo v của m/g modulo n/g bằng Euclid mở rộng rồi lấy:

\[
t\equiv\frac{b-a}{g}\,v\pmod {n/g}.
\]

Chọn đại diện t trong [0,n/g), đặt:

\[
R=a+mt,
\qquad L=m\frac ng.
\]

Vì a<m và t<n/g:

\[
0\le R\le(m-1)+m(n/g-1)=L-1.
\]

Do đó R đã chuẩn trong [0,L), không cần tạo một nghiệm lớn rồi giảm lại nếu từng giá trị trước đó đã giữ đúng miền.

### Trường hợp n/g=1

Khi n/g=1, m là bội của n. Sau khi điều kiện tương thích đã được kiểm tra, đồng dư mới không thêm ràng buộc: mọi nghiệm cũ tự thỏa nó.

Chọn t=0, giữ nguyên a và m. Không gọi một hàm nghịch đảo yêu cầu modulo>=2 với đối số modulo1.

Ví dụ đã có x≡2 modulo6, thêm x≡2 modulo3 thì không đổi lớp nghiệm. Nếu thêm x≡0 modulo3, kiểm tra tương thích thất bại vì 0-2 không chia hết 3.

### Theo dõi hệ 2 modulo6 và 6 modulo8

Ta có m=6,n=8,g=2. Phương trình cho t là:

\[
3t\equiv2\pmod4.
\]

Nghịch đảo của 3 modulo4 là 3, nên t≡6≡2 modulo4. Lấy t=2:

\[
R=2+6\cdot2=14,
\qquad L=6\cdot4=24.
\]

Kiểm tra 14%6=2 và 14%8=6. Nghiệm trước đó hoặc sau đó cách 24: ..., -10,14,38,62,...

## 5. Ghép nhiều điều kiện theo từng bước

Duy trì một cặp R,M đại diện **đúng toàn bộ nghiệm** của các điều kiện đã xử lý. Khởi tạo:

\[
R=0,\qquad M=1.
\]

Điều kiện x≡0 modulo1 là mọi số nguyên, nên đây là trạng thái trung hòa trước khi đọc ràng buộc đầu.

Với mỗi a_i,m_i, ghép:

\[
x\equiv R\pmod M,
\qquad x\equiv a_i\pmod {m_i}
\]

bằng quy trình hai đồng dư. Nếu vô nghiệm ở một bước, toàn bộ hệ cũng vô nghiệm. Nếu thành công, cập nhật R,M và tiếp tục.

### Bất biến ghép

Trước mỗi bước, lớp R modulo M chứa đúng các nghiệm của phần đã đọc. Phép ghép hai đồng dư tạo đúng giao của lớp đó với điều kiện mới, hoặc xác định giao rỗng.

Vì vậy sau mọi bước thành công, bất biến vẫn đúng. Cuối cùng cặp chuẩn mô tả toàn hệ, không chỉ một nghiệm tình cờ thỏa các điều kiện đã kiểm tra riêng lẻ.

M sau mỗi bước là lcm của các mô đun đã đọc, không phải tích trong trường hợp có ước chung. Thứ tự nhập có thể ảnh hưởng các trung gian của cách cài, nhưng một hệ nhất quán có cùng cặp chuẩn R,M cuối theo ý nghĩa toán học.

### Ví dụ ghép ba mô đun nguyên tố cùng nhau

```text
ban đầu:           R=0, M=1
thêm 2 modulo3:    R=2, M=3
thêm 3 modulo5:    R=8, M=15
thêm 2 modulo7:    R=23, M=105
```

Cùng một quy trình tổng quát cũng xử lý các mô đun không nguyên tố cùng nhau. Không cần tách thành hai bộ mã nếu đã kiểm tra gcd và điều kiện tương thích đúng.
## 6. Cần kiểm soát những trung gian nào?

Khi ghép cặp R,M với số dư r theo mô đun m, các phép toán đáng chú ý gồm:

- Hiệu r-R.
- Lcm mới M*(m/g), với g=gcd(M,m).
- Tích của (r-R)/g và một nghịch đảo.
- Nghiệm mới R+M*t.

Chia trước khi nhân giúp tránh một phần tích thừa, nhưng không bảo đảm lcm thật sự vừa kiểu. Tương tự, lấy `%` ở cuối không sửa được một tích đã tràn trước đó.

### Ràng buộc dùng cho chương trình minh họa

Chọn:

\[
1\le m_i\le10^9,
\qquad |a_i|\le10^{18},
\]

và dữ liệu bảo đảm:

\[
\operatorname{lcm}(m_1,\ldots,m_k)\le10^{18}.
\]

Khi ấy mọi M trung gian là lcm của một phần hệ nên cũng không vượt 10^18.

Sau chuẩn hóa, r nằm trong [0,m),R trong [0,M), nên r-R vừa long long. Modulo rút gọn h=m/g không vượt 10^9.

Để tìm nghịch đảo, không cần đưa nguyên M/g lớn vào hàm hệ số. Chuẩn hóa:

\[
c=(M/g)\bmod h.
\]

Vì gcd(M/g,h)=1, c cũng có nghịch đảo modulo h nếu h>1. Euclid mở rộng chỉ nhận hai đối số nhỏ hơn hoặc bằng 10^9.

### Giảm trước tích dùng để tính t

Đặt:

\[
u=\operatorname{norm}((r-R)/g,h),
\]

và v là nghịch đảo đã chuẩn hóa trong [0,h). Khi đó:

\[
t=(uv)\bmod h.
\]

Vì u,v<h<=10^9, tích nhỏ hơn 10^18, vừa long long. Không nhân thô (r-R)/g, có thể cỡ 10^18, với v rồi mới lấy dư.

Sau khi t thuộc [0,h), có:

\[
R+Mt<Mh=\text{lcm mới}\le10^{18}.
\]

Nên M*t và tổng R+M*t cũng vừa kiểu. Cận an toàn của bước dựng nghiệm đến từ việc giữ đại diện chuẩn và giới hạn lcm, không chỉ từ việc dùng long long.

## 7. Bài toán hoàn chỉnh

Cho k điều kiện:

\[
x\equiv a_i\pmod {m_i}.
\]

Các mô đun dương có thể có ước chung. Hãy xác định hệ có nghiệm hay không.

Nếu có nghiệm, in cặp chuẩn R,M sao cho mọi nghiệm nguyên chính xác là R+tM với t nguyên và 0<=R<M. Nếu không có nghiệm, in `NO SOLUTION`.

Ràng buộc:

\[
1\le k\le200000,
\qquad -10^{18}\le a_i\le10^{18},
\]

\[
1\le m_i\le10^9,
\qquad \operatorname{lcm}(m_1,\ldots,m_k)\le10^{18}.
\]

Giới hạn lcm áp dụng cho các mô đun đầu vào, kể cả khi các số dư làm hệ vô nghiệm. Chương trình không cần phát hiện một trường hợp ngoài cận kiểu như thể nó là vô nghiệm toán học.

### Dữ liệu vào và ra

Dòng đầu chứa k. Mỗi dòng sau chứa a_i m_i.

Nếu có nghiệm, in `R M`. Ngược lại in đúng dòng `NO SOLUTION`.

Ví dụ vào:

```text
3
2 3
3 5
2 7
```

Ví dụ ra:

```text
23 105
```

Ví dụ với mô đun có ước chung:

```text
2
2 6
6 8
```

Kết quả:

```text
14 24
```

Ví dụ vô nghiệm:

```text
2
1 4
2 6
```

Kết quả:

```text
NO SOLUTION
```

Với dữ liệu `-1 6` và `3 4`, nghiệm chuẩn là `11 12`. Chuẩn hóa -1 thành 5 theo modulo6 trước khi ghép không làm đổi hệ.

## 8. Cài đặt C++17 đầy đủ

```cpp
#include <iostream>
#include <numeric>
using namespace std;

long long normalize(long long value, long long mod) {
    long long remainder = value % mod;
    if (remainder < 0) {
        remainder += mod;
    }
    return remainder;
}

struct BezoutResult {
    long long gcd;
    long long x;
    long long y;
};

// Trong chuong trinh nay, hai doi so khong am va <= 10^9.
BezoutResult extendedGcd(long long a, long long b) {
    if (b == 0) {
        return {a, 1, 0};
    }
    BezoutResult next = extendedGcd(b, a % b);
    return {next.gcd, next.y, next.x - (a / b) * next.y};
}

// Lop nghiem cu: x = remainder (mod period), 0 <= remainder < period.
// Dieu kien moi: x = newRemainder (mod newMod).
// Hop dong: 1 <= newMod <= 10^9; lcm moi <= 10^18.
// Tra false chi khi hai dieu kien mau thuan.
bool mergeCongruence(long long& remainder, long long& period,
                      long long newRemainder, long long newMod) {
    newRemainder = normalize(newRemainder, newMod);
    long long g = gcd(period, newMod);
    long long difference = newRemainder - remainder;

    if (difference % g != 0) {
        return false;
    }

    long long reducedMod = newMod / g;
    if (reducedMod == 1) {
        return true;  // Dieu kien moi da duoc lop nghiem cu bao ham.
    }

    long long coefficient = (period / g) % reducedMod;
    BezoutResult bezout = extendedGcd(coefficient, reducedMod);
    // gcd(coefficient,reducedMod)=1 theo cach rut gon.
    long long inverse = normalize(bezout.x, reducedMod);
    long long rightHand = normalize(difference / g, reducedMod);
    long long t = (rightHand * inverse) % reducedMod;

    long long mergedPeriod = period * reducedMod;
    long long mergedRemainder = remainder + period * t;
    // 0 <= mergedRemainder < mergedPeriod <= 10^18.
    remainder = mergedRemainder;
    period = mergedPeriod;
    return true;
}

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int conditionCount;
    if (!(cin >> conditionCount)) {
        return 0;
    }

    long long remainder = 0;
    long long period = 1;
    bool possible = true;

    for (int i = 0; i < conditionCount; ++i) {
        long long residue, mod;
        cin >> residue >> mod;
        if (possible) {
            possible = mergeCongruence(remainder, period, residue, mod);
        }
    }

    if (!possible) {
        cout << "NO SOLUTION\n";
    } else {
        cout << remainder << ' ' << period << '\n';
    }
    return 0;
}
```

### Vì sao không cần kiểm tra bezout.gcd khác 1?

Sau khi chia M và m cho g=gcd(M,m), chúng nguyên tố cùng nhau. Lấy phần dư của M/g theo reducedMod không đổi gcd với reducedMod.

Vì reducedMod>1 ở nhánh đó, coefficient không thể bằng 0 và hai đối số đưa vào extendedGcd có gcd=1. Do vậy hệ số x được dùng đúng là một nghịch đảo sau chuẩn hóa.

Nếu sửa hàm để nhận một hệ số tùy ý mà không có bước chia gcd, điều kiện này không còn tự đúng. Khi ấy phải kiểm tra sự tồn tại nghịch đảo thay vì giữ nguyên nhận xét của mã hiện tại.

### Hiệu âm vẫn kiểm tra chia hết đúng

Difference có thể âm, ví dụ R=5 và số dư mới bằng 3. Điều kiện `difference % g == 0` vẫn kiểm tra đúng tính chia hết; chỉ quan tâm phần dư bằng 0.

Sau khi đã biết chia hết, difference/g là một số nguyên chính xác kể cả khi âm. Hàm normalize đưa nó về lớp chuẩn trước tích với inverse.

Không thay difference bằng abs(difference), vì đổi dấu vế phải sẽ giải một phương trình khác. Cũng không chia lấy nguyên difference/g khi chưa kiểm tra tính chia hết rồi cố lấy modulo để sửa.

### Không cần một bước `% mergedPeriod` cuối

Mã giữ 0<=remainder<period trước mỗi lần ghép và 0<=t<reducedMod. Vì vậy mergedRemainder đã nằm trong [0,mergedPeriod).

Giữ bất biến này giúp tránh tổng lớn không cần thiết. Một phiên bản dùng t mang dấu hoặc chưa chuẩn hóa có thể vẫn đúng về đồng dư, nhưng phải chuẩn hóa và phân tích lại trung gian theo cách cài đó.

### Vô nghiệm không phải vượt kiểu

Theo cận bài, mọi mergedPeriod đều vừa long long. Return false chỉ có nghĩa difference không chia hết g, tức mâu thuẫn toán học.

Nếu bỏ giới hạn lcm, cần thêm trạng thái khác như `TOO_LARGE` hoặc dùng cách biểu diễn rộng hơn. Không trả `NO SOLUTION` chỉ vì một nghiệm hoặc chu kỳ không vừa kiểu đang dùng.

## 9. Chứng minh lời giải

### Phép ghép thành công trả đúng giao hai lớp

Mọi nghiệm của lớp cũ có dạng R+Mt. Thay vào điều kiện mới đưa tới M*t≡r-R modulo m.

Nếu g không chia hết r-R, phương trình không có nghiệm vì vế trái và mọi bội m đều chia hết g. Mã trả false đúng.

Nếu chia hết, phép chia cả hệ số,vế phải và modulo cho g là tương đương. Hai số sau rút gọn nguyên tố cùng nhau, nên nhân nghịch đảo cho đúng một lớp t modulo h=m/g.

Chọn một đại diện t0 cho nghiệm cụ thể R'=R+Mt0. Mọi t khác có dạng t0+h*u, tạo x=R'+M*h*u. Vì vậy toàn bộ giao đúng là lớp R' modulo M*h.

Nhánh h=1 là trường hợp phương trình rút gọn không hạn chế t; giữ lớp cũ là đúng sau khi đã kiểm tra tương thích.

### Suy ra đúng cho nhiều điều kiện

Khởi tạo 0 modulo1 biểu diễn mọi số nguyên. Mỗi lần ghép đúng lấy giao của toàn bộ nghiệm cũ với điều kiện mới, nên bất biến về tập nghiệm giữ qua mọi bước.

Nếu có bước giao rỗng, thêm ràng buộc không thể tạo lại nghiệm. Nếu mọi bước thành công, cặp cuối biểu diễn đúng toàn bộ hệ. Các đại diện được chuẩn hóa và chu kỳ là lcm, nên đầu ra R,M đúng yêu cầu.

### Cận kiểu số của từng bước

Theo giới hạn đầu vào:

1. R< M<=10^18, r<m<=10^9, nên difference vừa long long.
2. G luôn dương vì cả hai mô đun dương; không có chia cho 0.
3. Coefficient,reducedMod không vượt 10^9, nên Euclid mở rộng dùng miền hệ số đã kiểm soát.
4. RightHand,inverse nhỏ hơn reducedMod<=10^9, nên tích dùng để tính t nhỏ hơn 10^18.
5. M*reducedMod là một lcm trung gian không vượt 10^18; R+M*t nhỏ hơn nó.

Vì vậy mã không dựa vào hành vi tràn và không cần kiểu mở rộng 128 bit trong miền bài đã chọn.

## 10. Thời gian và bộ nhớ

Mỗi lần ghép tính một gcd giữa M và m_i. Sau nhiều nhất một phép chia đầu, chuỗi Euclid làm việc với số không vượt m_i, nên có O(1+log m_i) bước.

Nghịch đảo được tìm trên modulo rút gọn không vượt m_i, cũng O(1+log m_i). Các phép nhân còn lại dùng kiểu cố định và đã có cận an toàn.

Với B=max m_i<=10^9, tổng thời gian O(k*(1+log(B+1))). Mã chỉ giữ một cặp nghiệm tích lũy và điều kiện đang đọc; bộ nhớ phụ là ngăn xếp Euclid mở rộng O(log(B+1)).

Không cần thử x lần lượt từ 0 tới chu kỳ chung, và không cần kiểm tra mọi cặp điều kiện O(k^2). Ghép tuần tự vừa xác định tương thích với phần đã đọc vừa dựng lớp nghiệm mới.
## 11. Hiểu đúng điều kiện các mô đun phù hợp

### Không bắt buộc mô đun là số nguyên tố

CRT cổ điển cần các mô đun đôi một nguyên tố cùng nhau, không cần từng mô đun tự là số nguyên tố. Các mô đun 4 và 9 thỏa điều kiện dù đều hợp số.

Ngược lại, hai điều kiện cùng modulo một số nguyên tố có thể mâu thuẫn nếu số dư khác nhau. Việc từng mô đun là số nguyên tố không thay cho việc kiểm tra quan hệ giữa các mô đun và số dư.

Ví dụ x≡2 modulo5 và x≡7 modulo5 là cùng điều kiện sau chuẩn hóa. Nhưng x≡2 modulo5 và x≡3 modulo5 vô nghiệm.

### Mô đun lồng nhau

Nếu một mô đun là bội của mô đun kia, điều kiện theo mô đun lớn hơn có thể bao hàm điều kiện nhỏ hơn.

Ví dụ:

\[
x\equiv123\pmod {1000},
\qquad x\equiv23\pmod {100}
\]

có nghiệm x≡123 modulo1000. Điều kiện modulo100 chỉ kiểm tra hai chữ số cuối đã phù hợp, không làm chu kỳ thành 100000.

Nếu điều kiện thứ hai đổi thành x≡24 modulo100, hệ vô nghiệm. Không chọn một trong hai điều kiện rồi bỏ điều kiện còn lại chỉ vì mô đun của nó nhỏ hơn.

Cùng ý tưởng này xuất hiện với các lũy thừa của một số nguyên tố: điều kiện modulo p^k lớn hơn phải đồng ý với điều kiện modulo p^j nhỏ hơn tại những thông tin dùng chung.

### Gcd chung bằng 1 chưa phải đôi một nguyên tố cùng nhau

Với các mô đun 6,10,15, hệ mọi số dư bằng 0 có lớp nghiệm x≡0 modulo30. Tích ba mô đun là 900, lớn hơn nhiều chu kỳ đúng.

Một hàm CRT tổng quát sẽ ghép được hệ đó. Công thức nghịch đảo theo tích của CRT cổ điển lại không thỏa giả thiết, vì M_i có thể có ước chung với m_i.

Khi đọc một lời giải hoặc một hàm thư viện, phải kiểm tra nó nhận các mô đun đôi một nguyên tố cùng nhau hay có hỗ trợ mô đun không nguyên tố cùng nhau. Cùng tên CRT chưa bảo đảm cùng hợp đồng.

## 12. Từ lớp nghiệm sang bài toán có khoảng giá trị

Sau CRT, có:

\[
x=R+tM,\qquad t\in\mathbb Z.
\]

Nếu đề thêm giới hạn L<=x<=U, cần chọn t sao cho:

\[
\left\lceil\frac{L-R}{M}\right\rceil
\le t\le
\left\lfloor\frac{U-R}{M}\right\rfloor.
\]

Nếu khoảng t rỗng thì không có nghiệm trong đoạn, dù hệ đồng dư trên số nguyên vẫn có nghiệm. Nếu không rỗng, lấy t nhỏ nhất để có nghiệm nhỏ nhất trong đoạn hoặc đếm số t nguyên để đếm nghiệm.

### Ví dụ R=14,M=24

Trong [0,100], các nghiệm là:

```text
14, 38, 62, 86
```

Có bốn giá trị. Trong [15,37] không có nghiệm, vì 14 ở trước đoạn còn 38 đã vượt cuối.

Trong một khoảng có số âm, vẫn có thể nhận những nghiệm âm như -10=14-24. Không giới hạn t>=0 nếu đề đang hỏi toàn bộ số nguyên trong một khoảng bất kỳ.

### Cẩn thận với chia có dấu trong mã

Các công thức floor và ceil ở trên là công thức toán học. Phép chia số nguyên C++ làm tròn về 0, nên không luôn bằng floor khi tử âm và không tự là ceil khi tử dương.

Nếu cài bước giới hạn khoảng, cần một hàm chia sàn/chia trần đúng cho dấu của tử hoặc một phép biến đổi có chứng minh. Đồng thời L-R,U-R,t*M và số lượng nghiệm có thể có cận riêng; phải kiểm tra kiểu trước khi tạo các trung gian đó.

Bài hoàn chỉnh chỉ trả R,M nên không thực hiện các bước khoảng này. Không coi việc CRT đúng là mọi công thức chọn nghiệm trong khoảng đã tự đúng theo cú pháp chia của C++.

### Tái dựng một số có giới hạn

Nếu biết trước một số nằm trong [0,B) và M>=B, có nhiều nhất một đại diện của lớp nghiệm trong miền đó. Nó là R nếu R<B; nếu R>=B thì không có số nào trong miền thỏa dữ kiện.

Tổng quát, nếu M>U-L thì một lớp modulo M có nhiều nhất một giá trị trong đoạn đóng [L,U]. Chỉ có thông tin số dư chưa đủ khôi phục duy nhất một số nguyên không bị chặn; còn vô hạn các giá trị R+tM.

## 13. Mô hình chu kỳ phải giữ cả pha và miền thời gian

Một quá trình lặp sau p đơn vị và diễn ra tại pha r tạo điều kiện t≡r modulo p. Khi nhiều quá trình phải cùng xảy ra, CRT ghép các pha.

Ví dụ t≡1 modulo4 và t≡3 modulo6 cho nghiệm chuẩn t=9,chu kỳ12. Lcm là chu kỳ các lần gặp, không phải luôn là lần gặp đầu không âm.

Nếu mỗi quá trình chỉ bắt đầu hoạt động từ một thời điểm cụ thể, hệ đồng dư chưa biểu diễn điều kiện bắt đầu đó. Chẳng hạn những lần 10+4k với k>=0 có cùng lớp modulo4 với các số 2,6,nhưng 2 và 6 ở trước thời điểm hoạt động.

Cần ghép lớp đồng dư rồi áp thêm cận thời gian, chẳng hạn t không nhỏ hơn các thời điểm bắt đầu. Không chuẩn hóa pha rồi vô tình bỏ mất một ràng buộc về miền t.

Các đại lượng phải cùng đơn vị trước khi lập mô đun. Một chu kỳ theo phút và một chu kỳ theo giây cần đổi về cùng đơn vị; CRT xử lý số nguyên đã được mô hình hóa, không tự giải quyết khác biệt đơn vị.

## 14. Nếu chu kỳ chung vượt kiểu số

Lcm có thể tăng rất nhanh khi ghép nhiều mô đun nguyên tố cùng nhau. Ngay các mô đun riêng đều vừa int không có nghĩa tích hoặc lcm của hàng chục mô đun còn vừa long long.

Nếu bỏ giới hạn lcm<=10^18 của bài hoàn chỉnh, có thể kiểm tra trước phép nhân:

```text
g = gcd(M,m)
h = m/g
nếu M > LIMIT/h:
    chu kỳ mới vượt LIMIT
```

H luôn dương nên phép LIMIT/h hợp lệ với LIMIT không âm. Kiểm tra này báo vượt miền biểu diễn, không báo hệ vô nghiệm.

Một chương trình tổng quát có thể cần phân biệt ba trạng thái: ghép được, mâu thuẫn, hoặc vượt khả năng biểu diễn hiện tại. Nếu đề vẫn đòi nghiệm trong trường hợp cuối, phải dùng số nguyên lớn hoặc một phương pháp tái dựng khác phù hợp dạng đầu ra.

### Không giảm chu kỳ theo một modulo đầu ra rồi tiếp tục ghép

Giả sử đề chỉ hỏi nghiệm cuối theo P. Không thể tùy tiện thay M bằng M%P trong quá trình ghép, vì các bước tiếp theo cần giá trị M thật để tính gcd,tính nghịch đảo và biểu diễn tập nghiệm.

Chu kỳ đã bị giảm không còn mô tả cùng lớp số nguyên. Việc kết quả cuối được yêu cầu modulo P không cho quyền bỏ thông tin trung gian mà công thức ghép cần dùng.

Tương tự, công thức CRT cổ điển có những tích lớn trước phép modulo. Cần cách nhân hoặc biểu diễn phù hợp thay vì chỉ thêm `%P` ở những vị trí tùy ý.

### Thay ràng buộc phải xét lại mọi tích

Nếu mỗi m_i tăng từ 10^9 lên gần 2^63-1, tích rightHand*inverse trong mã có thể không vừa long long dù chúng đã chuẩn hóa. Khi ấy cần nhân modulo an toàn hoặc kiểu rộng phù hợp.

Nếu a_i mở rộng hoặc mã giữ đại diện chưa chuẩn, hiệu và tổng cũng cần đánh giá lại. Chứng minh của chương trình gắn với hợp đồng từng biến, không chỉ tên kiểu của kết quả cuối.

## 15. Các lỗi thường gặp

| Lỗi | Hậu quả hoặc cách sửa |
|---|---|
| Cho rằng gcd của toàn bộ mô đun bằng 1 là đủ cho CRT cổ điển | Cần đôi một nguyên tố cùng nhau; dùng ghép tổng quát nếu không có giả thiết đó |
| Cho rằng mọi mô đun đều nguyên tố là đủ | Các mô đun có thể trùng; vẫn phải xét quan hệ và số dư |
| Dùng tích làm chu kỳ khi có ước chung | Chu kỳ nhỏ nhất đúng là lcm |
| Tìm nghịch đảo của M modulo m khi gcd(M,m)>1 | Nghịch đảo không tồn tại; kiểm tra tương thích rồi chia gcd |
| Chia hệ số và vế phải cho gcd nhưng giữ nguyên modulo | Tạo phương trình khác; modulo cũng phải chia cho gcd |
| Chia difference/g trước khi kiểm tra chia hết | Bỏ phần thông tin mâu thuẫn bằng phép chia lấy nguyên |
| Lấy abs(difference) để tránh số âm | Đổi dấu vế phải, có thể dựng nghiệm sai |
| Không chuẩn hóa số dư nhập âm | Khó giữ bất biến và cận cho nghiệm mới |
| Gọi hàm nghịch đảo yêu cầu modulo>=2 với reducedMod=1 | Trường hợp này cần xử lý riêng, điều kiện mới là dư thừa sau kiểm tra |
| Nhân difference/g với inverse trước khi giảm vế phải | Có thể tràn dù tích của hai đại diện chuẩn sẽ vừa |
| Tính lcm bằng M*m/g | Tích M*m có thể tràn trước phép chia |
| Báo NO SOLUTION khi lcm vượt kiểu | Nhầm giới hạn biểu diễn với mâu thuẫn toán học |
| Trả 0 khi đề hỏi nghiệm dương nhỏ nhất và R=0 | Nghiệm dương nhỏ nhất khi đó là M |
| Chỉ kiểm tra đầu ra với một vài điều kiện | Nghiệm phải thỏa toàn bộ hệ và chu kỳ phải đúng |
| Giữ M theo một modulo khác để giảm số lớn | Mất thông tin cho các lần ghép sau |

### Kiểm tra một nghiệm chưa đủ để xác nhận lớp nghiệm

Nếu hệ 2 modulo6,6 modulo8 được trả R=14,M=48,giá trị R vẫn thỏa cả hai điều kiện. Nhưng lớp 14 modulo48 bỏ những nghiệm như 38, nên không đúng yêu cầu biểu diễn toàn bộ nghiệm bằng chu kỳ nhỏ nhất.

Vì vậy kiểm tra cặp đầu ra phải gồm cả R thỏa số dư,M là lcm và R nằm trong [0,M). Không chỉ thử một giá trị rồi kết luận bộ ghép đúng.

### Thứ tự ghép không sửa một mâu thuẫn

Nếu một hệ vô nghiệm, đổi thứ tự đọc không tạo lại nghiệm. Thứ tự khác có thể làm phát hiện mâu thuẫn sớm hoặc muộn hơn, nhưng kết luận toán học không đổi.

Nếu chương trình cho hai kết luận khác nhau khi hoán đổi cùng bộ điều kiện, cần tìm lỗi chuẩn hóa,ghép hoặc kiểu số. Không chọn thứ tự nào cho ra một kết quả có vẻ hợp lý rồi bỏ qua thứ tự còn lại.

## 16. Tự tạo ca kiểm thử và đối chiếu

Các gợi ý sau dành cho quá trình luyện tập. Chúng chưa phải thông báo mã đã được biên dịch,đã chạy hoặc đã nhận Accepted.

### Các hệ nhỏ có thể tính bằng tay

Trong bảng, mỗi cặp được viết (số dư,mô đun).

| Các điều kiện | Kết quả chuẩn | Điều được kiểm tra |
|---|---|---|
| (2,3),(3,5),(2,7) | 23 modulo105 | CRT cổ điển |
| (2,6),(6,8) | 14 modulo24 | Có ước chung nhưng tương thích |
| (1,4),(2,6) | Vô nghiệm | Mâu thuẫn theo gcd |
| (-1,6),(3,4) | 11 modulo12 | Số dư âm và hiệu âm |
| (5,6),(2,3) | 5 modulo6 | Điều kiện mới dư thừa |
| (2,6),(0,3) | Vô nghiệm | Mô đun lồng nhau nhưng khác thông tin |
| (123,1000),(23,100) | 123 modulo1000 | Giữ mô đun lớn khi cùng tương thích |
| (0,4),(0,6) | 0 modulo12 | Nghiệm không âm nhỏ nhất bằng 0 |
| (17,1),(-5,1) | 0 modulo1 | Chỉ có mô đun1 |
| (2,5),(7,5) | 2 modulo5 | Điều kiện trùng sau chuẩn hóa |
| (2,5),(3,5) | Vô nghiệm | Cùng mô đun nhưng khác số dư |
| (0,6),(0,10),(0,15) | 0 modulo30 | Gcd chung1 nhưng không đôi một cùng nhau |

Thử cả hệ một điều kiện. Kết quả phải là số dư chuẩn của nó cùng chính mô đun đó. Không cần trường hợp đặc biệt về thuật toán ngoài trạng thái đầu 0 modulo1.

### Lời giải tham chiếu bằng vét cạn

Với ít điều kiện và các mô đun rất nhỏ, tính chu kỳ chung bằng một cách đủ an toàn rồi thử mọi x trong [0,M). Kiểm tra tất cả các đồng dư bằng số dư đã chuẩn hóa.

- Nếu không có x nào thỏa, hệ vô nghiệm.
- Nếu có, phải có đúng một x trong khoảng chuẩn theo chu kỳ lcm; đó là R tham chiếu.

Có thể tìm lcm nhỏ bằng duyệt các bội chung hoặc một cách độc lập phù hợp miền nhỏ. Không chọn nhiều mô đun khiến phạm vi vét cạn quá lớn rồi coi chậm là lỗi của chương trình CRT.

Đối chiếu sau từng tiền tố hệ giúp xác định chính xác lần ghép đầu tiên bị sai. Chỉ so đầu ra cuối có thể khó phân biệt lỗi tương thích với lỗi dựng nghiệm.

### Xác nhận một cặp R,M được trả

Cần kiểm tra:

1. M>0 và 0<=R<M.
2. Với mọi i, norm(R,m_i)=norm(a_i,m_i).
3. M bằng lcm của toàn bộ các mô đun, được kiểm tra bằng kiểu số hoặc cách tính an toàn.
4. Trên các ca nhỏ, toàn bộ nghiệm trong một vài chu kỳ đúng là R+tM.

Nếu hệ được báo vô nghiệm, dùng vét cạn độc lập trên ca nhỏ. Không chỉ kiểm tra rằng chương trình đã gặp một inverse không tồn tại, vì một hệ có ước chung vẫn có thể có nghiệm sau khi chia gcd.

### Các biến đổi giữ kết quả

- Hoán đổi thứ tự các điều kiện giữ cặp chuẩn cuối hoặc kết luận vô nghiệm.
- Thêm một bản sao của một điều kiện không đổi tập nghiệm.
- Thay a_i bằng a_i+t*m_i, nếu phép tạo giá trị không tràn và còn trong miền, không đổi điều kiện.
- Thêm điều kiện modulo1 không đổi kết quả.
- Với một hệ có nghiệm R modulo M, thêm điều kiện r=R mod m với m|M sẽ không đổi cặp chuẩn.
- Đổi mọi số dư thành số đối của chúng giữ chu kỳ; nếu hệ cũ có R=0 thì nghiệm chuẩn mới vẫn0, còn lại là M-R.

Ở phép biến đổi thêm điều kiện, viết rõ quan hệ m|M để tránh nhầm chiều chia hết. Không tự thêm một mô đun lớn hơn rồi đòi chu kỳ giữ nguyên.

Khi sinh a_i+t*m_i, kiểm tra phép nhân và tổng của chính chương trình sinh test. Một đầu vào bị tràn trong quá trình tạo không còn là một hệ tương đương được chứng minh.

### Kiểm tra cận kiểu số

Thử hai mô đun 10^9 và 999999999,đều có số dư -1. Chúng nguyên tố cùng nhau; M=10^9*999999999 vừa cận10^18 và nghiệm chuẩn là M-1.

Ca này buộc t có thể lớn và phép dựng nghiệm đi gần chu kỳ chung. Nó cũng giúp kiểm tra việc giảm vế phải trước tích với inverse.

Thử nhiều điều kiện có mô đun lặp lại hoặc cùng là ước của một chu kỳ nhỏ. Số điều kiện lớn không đồng nghĩa phải tăng M; mã vẫn phải xử lý nhanh các điều kiện dư thừa và phát hiện một điều kiện mâu thuẫn ở cuối.

Khi sinh các test lớn, giữ đúng giả thiết lcm toàn bộ mô đun không vượt10^18. Nếu cố tình vượt, đó là kiểm tra một API tổng quát khác và cần một kết quả về vượt miền hoặc số nguyên lớn, không phải đầu vào hợp lệ của chương trình minh họa.

### Đọc phản hồi từ hệ thống chấm

Nếu bị Wrong Answer với mô đun có ước chung, kiểm tra công thức chia gcd và chu kỳ lcm trước. Nếu sai với số dư âm, kiểm tra normalize, dấu difference và phép chuẩn hóa sau chia chính xác.

Nếu sai chỉ ở số lớn, đối chiếu từng tích: lcm mới,rightHand*inverse và M*t. Xem có vô tình đưa nguyên difference/g lớn vào phép nhân hoặc dùng kiểu int cho mô đun không.

Nếu bị lỗi thực thi, kiểm tra mô đun dương,reducedMod=1 và điều kiện trước khi chia. Nếu bị Time Limit Exceeded, xem có đang tìm nghiệm bằng tăng x lần lượt hoặc kiểm tra mọi cặp điều kiện thay vì ghép tuần tự.

Một kết quả nhỏ đúng trên vài ví dụ nguyên tố cùng nhau chưa kiểm tra được toàn bộ CRT tổng quát. Các ca dư thừa,mâu thuẫn,mô đun1 và mô đun lồng nhau là phần quan trọng của hợp đồng cần xác minh.

## 17. Câu hỏi tự kiểm tra

1. **CRT cổ điển cần điều kiện gì giữa các mô đun?** Chúng phải đôi một nguyên tố cùng nhau; không chỉ gcd chung bằng1.
2. **Các mô đun có bắt buộc đều là số nguyên tố không?** Không. Các hợp số nguyên tố cùng nhau vẫn phù hợp CRT cổ điển.
3. **Hai đồng dư theo m,n có nghiệm khi nào?** Khi gcd(m,n) chia hết hiệu hai số dư.
4. **Chu kỳ khi có nghiệm và mô đun có ước chung là gì?** Lcm(m,n),không phải luôn là m*n.
5. **Vì sao viết x=R+Mt?** Để biểu diễn mọi nghiệm của phần hệ cũ rồi tìm t thỏa điều kiện mới.
6. **Sau chia gcd,nghịch đảo lấy theo modulo nào?** Mô đun mới m/g,với hệ số M/g đã rút gọn.
7. **Nếu m/g=1 thì làm gì?** Sau kiểm tra tương thích,điều kiện mới không thêm hạn chế và có thể giữ lớp cũ.
8. **Khởi tạo ghép nhiều điều kiện bằng cặp nào?** R=0,M=1,biểu diễn mọi số nguyên.
9. **Vượt long long có nghĩa hệ vô nghiệm không?** Không. Đó là giới hạn biểu diễn khác mâu thuẫn toán học.
10. **R=0 có phải nghiệm dương nhỏ nhất không?** Không. Nghiệm dương nhỏ nhất lúc đó là M.
11. **Kiểm tra R thỏa mọi số dư đã đủ xác nhận M chưa?** Chưa. M còn phải là chu kỳ lcm đúng để biểu diễn toàn bộ nghiệm.
12. **Có thể lấy M modulo một P khác rồi tiếp tục ghép không?** Không nói chung,vì các bước sau cần chu kỳ thật để giữ tập nghiệm và tính gcd.

Khi áp dụng CRT,hãy xác định quan hệ giữa các mô đun,kiểm tra tương thích trước nghịch đảo và giữ đúng lớp nghiệm qua mỗi lần ghép. Cùng với cận cho lcm và các tích trung gian,những bất biến đó giúp lời giải đúng cả về toán học lẫn kiểu số dưới ràng buộc của đề.