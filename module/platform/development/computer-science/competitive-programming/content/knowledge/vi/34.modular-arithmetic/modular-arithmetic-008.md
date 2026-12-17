# Phân biệt phép chia số nguyên với phép chia trong modulo

Một công thức có dấu chia chưa cho biết chương trình phải dùng phép `/` hay nhân nghịch đảo. Trong lập trình thi đấu, cần xác định đang tìm thương nguyên có làm tròn, thương nguyên chính xác, hay nghiệm của một phép chia theo modulo. Ba cách hiểu này có điều kiện và kết quả khác nhau.

Ví dụ với 3 và 2, phép chia số nguyên C++ cho 1. Trong modulo5, nghịch đảo của 2 là 3 nên phép chia theo nghĩa nhân nghịch đảo cho 3*3≡4. Không có mâu thuẫn: hai phép tính trả lời hai câu hỏi khác nhau.

Bài học làm rõ từng hợp đồng, giải thích điều kiện nghịch đảo và cách xử lý mẫu số không nguyên tố cùng nhau với modulo. Chương trình C++17 cuối bài tính thương, phần dư nguyên và biểu diễn toàn bộ nghiệm của phương trình b*x≡a modulo M để người học đối chiếu trực tiếp.

## 1. Phép chia số nguyên trả lời câu hỏi nào?

Với a,b là số nguyên và b khác 0, phép chia Euclid trong toán học thường được biểu diễn:

\[
a=bq+r.
\]

Nếu b>0 và chọn 0<=r<b thì q=floor(a/b), tức làm tròn xuống. Đó là một quy ước cụ thể về thương và phần dư.

Trong C++, toán tử `/` trên số nguyên có dấu làm tròn thương về 0 khi kết quả biểu diễn được. Toán tử `%` cho phần dư đi kèm sao cho:

\[
a=(a/b)b+(a\%b).
\]

Phần dư khác 0 có cùng dấu với a. Với số âm, kết quả này có thể khác phép chia sàn.

| Biểu thức | Thương C++ | Phần dư C++ | Thương làm tròn xuống |
|---|---:|---:|---:|
| 7 chia 3 | 2 | 1 | 2 |
| -7 chia 3 | -2 | -1 | -3 |
| 7 chia -3 | -2 | 1 | -3 |
| -7 chia -3 | 2 | -1 | 2 |

Đừng gọi mọi kết quả của `/` là floor nếu đầu vào có thể âm. Với a,b không âm và b>0, làm tròn về 0 trùng làm tròn xuống nên sự khác biệt không xuất hiện.

### Chia cho 0 và đầu mút kiểu số

Không thực hiện a/b hoặc a%b khi b=0. Đây không phải trường hợp trả về một số dư đặc biệt.

Với kiểu có dấu, còn phải xét thương có biểu diễn được không. Chia giá trị âm nhỏ nhất của một kiểu cho -1 tạo độ lớn lớn hơn giá trị dương lớn nhất của cùng kiểu. Bài hoàn chỉnh dùng |a|,|b|<=10^18 để tránh đầu mút đó trong long long 64 bit.

Phép chia trong toán học đúng không bảo đảm cú pháp `/` an toàn trên mọi đầu vào của một kiểu máy. Cần kiểm tra cả mẫu số và miền kết quả.

## 2. Phép chia nguyên chính xác

Nếu b chia hết a thì a/b là một số nguyên đúng, không có phần lẻ bị bỏ. Khi đó mọi quy tắc làm tròn đều cho cùng thương.

Ví dụ 12/4=3 và -12/4=-3. Nếu muốn lấy thương nguyên đó modulo M, mục tiêu là:

\[
q\bmod M,\qquad q=a/b\in\mathbb Z.
\]

Khi a,b và thương đều vừa kiểu số, có thể chia chính xác trước, rồi chuẩn hóa q theo M. Không cần nghịch đảo của b để làm việc đó.

### Mẫu số có thể không có nghịch đảo nhưng thương nguyên vẫn tồn tại

Lấy a=12,b=4,M=6:

\[
12/4=3,\qquad 3\bmod6=3.
\]

Nhưng gcd(4,6)=2 nên 4 không có nghịch đảo modulo6. Việc không có nghịch đảo chỉ nói rằng phép chia trên các lớp dư không xác định duy nhất theo cách nhân nghịch đảo; nó không cấm một phép chia nguyên chính xác trên hai số gốc.

Nếu chương trình biết đầy đủ a=12 và b=4, thông tin đó nhiều hơn chỉ hai lớp a≡0,b≡4 modulo6. Cần giữ đúng lượng thông tin đang có.

### Khi không chia hết

Với a=13,b=4, toán tử `/` của C++ trả 3 nhưng đó là thương có bỏ phần dư, không phải số nguyên q thỏa 4q=13.

Không biến một công thức toán học yêu cầu chia chính xác thành phép chia nguyên có làm tròn mà không chứng minh tính chia hết. Nhiều công thức đếm có tử chia hết cho mẫu, nhưng tính chất đó phải đến từ bài toán, không đến từ toán tử `/`.

## 3. Lấy modulo làm mất thông tin về thương nguyên

Xét M=7,b=2. Hai số a=1 và a=8 có cùng phần dư 1 modulo7, mẫu số cũng cùng là 2. Nhưng:

```text
1 / 2 = 0 theo chia nguyên
8 / 2 = 4 theo chia nguyên
```

Hai kết quả modulo7 là 0 và 4. Vì vậy không thể chỉ từ a modulo M và b modulo M khôi phục thương nguyên có làm tròn của mọi a,b.

Ngay cả khi cả hai phép chia đều chính xác, một mẫu số không có nghịch đảo cũng có thể làm mất thông tin:

```text
M = 6, b = 4
a = 12: a mod6 = 0, a/b = 3
a = 24: a mod6 = 0, a/b = 6, thương mod6 = 0
```

Cùng các lớp dư đầu vào nhưng thương chính xác có phần dư khác nhau. Một công thức chỉ nhìn hai phần dư không thể tự phân biệt hai trường hợp.

### Chia phần dư bằng `/` không phải một phép biến đổi hợp lệ nói chung

Với a=12,b=4,M=6:

\[
(a/b)\bmod6=3,
\]

nhưng:

\[
(a\bmod6)/(b\bmod6)=0/4=0.
\]

Nếu b là bội của M thì b%M còn bằng 0; cách làm sai này có thể tạo phép chia cho 0 dù b gốc khác 0.

Đồng dư tương thích với cộng,trừ,nhân. Phép chia cần điều kiện riêng, không được thêm vào danh sách ấy chỉ vì trong biểu thức cũng có dấu `%`.

## 4. Nghịch đảo modulo định nghĩa phép chia duy nhất

Với M>=2, nghịch đảo của b là một lớp u thỏa:

\[
bu\equiv1\pmod M.
\]

Nếu tồn tại, đặt:

\[
a/b\pmod M:=a\,b^{-1}\pmod M.
\]

Kết quả x là nghiệm duy nhất modulo M của:

\[
bx\equiv a\pmod M.
\]

Đây là phép chia trong các lớp dư, không phải lệnh chia nguyên của C++ và cũng không phải chuyển sang số thực rồi làm tròn.

### Điều kiện tồn tại nghịch đảo

B có nghịch đảo modulo M khi và chỉ khi:

\[
\gcd(b,M)=1.
\]

Nếu tồn tại u thì bu-1 là bội của M. Mọi ước chung của b,M phải chia 1, nên gcd bằng 1.

Ngược lại, Euclid mở rộng khi gcd bằng 1 tìm được u,v sao cho:

\[
bu+Mv=1.
\]

Lấy hai vế modulo M cho bu≡1. Vậy u là một nghịch đảo, sau khi chuẩn hóa về [0,M).

Không bắt buộc M là số nguyên tố. Chỉ cần b nguyên tố cùng nhau với M.

### Ví dụ đối chiếu chia nguyên và chia modulo

Với a=3,b=2,M=5:

\[
2^{-1}\equiv3\pmod5,
\qquad x\equiv3\cdot3\equiv4\pmod5.
\]

Kiểm tra 2*4=8≡3 modulo5. Không có yêu cầu 2*4=3 như số nguyên.

Với a=13,b=4,M=7, nghịch đảo của 4 là 2, nên kết quả là 13*2≡5 modulo7. Thương nguyên 13/4=3, hai kết quả khác nhau vì một phép bỏ phần dư còn phép kia giải đồng dư 4x≡13.

Với b=35,M=64, có 35*11-64*6=1 nên nghịch đảo là 11 dù 64 hợp số. Một kiểm tra “M không nguyên tố nên không thể chia” là quá mạnh và không đúng với phép nhân nghịch đảo.

### Khi chia nguyên chính xác và nghịch đảo đều dùng được

Nếu a=bq đúng trên số nguyên và gcd(b,M)=1, thì bq≡a modulo M. Do nghiệm duy nhất, q modulo M chính bằng a*b^(-1) modulo M.

Hai cách cùng kết quả trong trường hợp này vì có thêm tính chia hết và tính khả nghịch. Không suy từ trường hợp đó rằng chúng luôn cùng nghĩa khi a không chia hết b.

## 5. Tính nghịch đảo bằng Euclid mở rộng

Chuẩn hóa B=b modulo M về [0,M). Euclid mở rộng trả:

\[
BX+MY=g,\qquad g=\gcd(B,M).
\]

Nếu g khác 1, không có nghịch đảo. Nếu g=1, lấy norm(X,M).

Các hàm dưới đây dùng miền 2<=M<=10^9 để phép nhân trung gian của truy hồi vừa long long theo cận đã nêu. B có thể bằng 0 sau chuẩn hóa dù b gốc khác 0.

```cpp
#include <optional>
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

BezoutResult extendedGcd(long long a, long long b) {
    // Hop dong: a,b khong am va <= 10^9.
    if (b == 0) {
        return {a, 1, 0};
    }
    BezoutResult next = extendedGcd(b, a % b);
    return {next.gcd, next.y, next.x - (a / b) * next.y};
}

optional<long long> inverseModulo(long long value, long long mod) {
    // Hop dong: 2 <= mod <= 10^9.
    long long B = normalize(value, mod);
    BezoutResult result = extendedGcd(B, mod);
    if (result.gcd != 1) {
        return nullopt;
    }
    return normalize(result.x, mod);
}
```

Normalize không lấy abs(value), nên không biến số âm thành lớp của độ lớn. Nó chỉ cộng M khi phần dư âm, giữ đại diện chuẩn mà không cộng một M thừa vào mọi trường hợp.

Hệ số của Euclid có thể âm và không duy nhất. Cần đẳng thức Bézout đúng, không cần trả một hệ số dương ngay từ lời gọi đệ quy. Phần chuẩn hóa cuối chọn một đại diện của lớp nghịch đảo.
## 6. Không có nghịch đảo chưa có nghĩa đồng dư vô nghiệm

Xét bài tìm toàn bộ x thỏa:

\[
bx\equiv a\pmod M,
\qquad M\ge2.
\]

Đây vẫn là một bài toán có ý nghĩa khi b không có nghịch đảo. Nhưng lúc đó không nên dùng kí hiệu a/b modulo M như một giá trị duy nhất mà chưa nói cách chọn nghiệm.

Đặt A=norm(a,M),B=norm(b,M) và g=gcd(B,M). Phương trình có nghiệm khi và chỉ khi g chia hết A.

### Điều kiện cần

Bx≡A modulo M có nghĩa tồn tại y nguyên sao cho Bx+My=A. Vì g chia hết cả B và M, nó phải chia hết A.

Nếu g không chia hết A, không có nghiệm. Ví dụ 2x≡5 modulo6 không có nghiệm vì vế trái luôn có lớp chẵn còn lớp 5 là lẻ.

### Điều kiện đủ và mô đun rút gọn

Nếu g|A, chia cả hai vế và mô đun cho g:

\[
\frac Bg x\equiv\frac Ag\pmod {M/g}.
\]

Hai số B/g và M/g nguyên tố cùng nhau. Nếu h=M/g>1, tìm một nghiệm x0 theo nghịch đảo trong mô đun h:

\[
x_0\equiv\frac Ag\left(\frac Bg\right)^{-1}\pmod h,
\qquad 0\le x_0<h.
\]

Mọi nghiệm nguyên của phương trình ban đầu là x=x0+t*h với t nguyên. Trong miền [0,M), có đúng g nghiệm phân biệt:

\[
x_0,\ x_0+h,\ldots,x_0+(g-1)h.
\]

Nếu g=1 thì h=M và chỉ có một nghiệm: đây chính là phép chia bằng nghịch đảo. Nếu g>1 và có nghiệm thì có nhiều lớp x modulo M, không có một phép chia đơn trị theo hợp đồng đó.

### Trường hợp h=1

Khi M/g=1, g=M nên B=0 vì 0<=B<M. Điều kiện g|A buộc A=0.

Khi đó phương trình là 0*x≡0 modulo M, mọi x đều thỏa. Chọn x0=0,h=1 và có g=M nghiệm trong [0,M): 0,1,...,M-1.

Nếu B=0 nhưng A khác 0, phương trình vô nghiệm. Một b gốc khác 0 vẫn có thể tạo B=0, chẳng hạn b=6,M=3; điều kiện không chia nguyên cho 0 ở dữ liệu gốc không đồng nghĩa mẫu số khả nghịch modulo M.

### Hai ví dụ cho cùng mẫu số không khả nghịch

Với M=6,b=4:

- 4x≡12≡0 modulo6 có các nghiệm x=0,3 trong [0,6).
- 4x≡5 modulo6 không có nghiệm.

Cả hai đều không có nghịch đảo của 4, nhưng một phương trình có hai nghiệm và một phương trình vô nghiệm. Một hàm tìm inverse trả rỗng chỉ kết luận “không có phép chia duy nhất bằng nghịch đảo”, chưa kết luận mọi vế phải đều vô nghiệm.

Thương nguyên chính xác của 12/4 là 3, thuộc một trong hai nghiệm. Thông tin 12=4*3 chọn được nghiệm đó, còn chỉ phương trình đồng dư không phân biệt nó với 0.

## 7. Vì sao khử hệ số có thể phải đổi mô đun?

Từ:

\[
bx\equiv by\pmod M
\]

ta chỉ biết M chia hết b(x-y). Đặt g=gcd(b,M),rút gọn cho:

\[
x\equiv y\pmod {M/g}.
\]

Không luôn suy ra x≡y modulo M, trừ khi g=1.

Ví dụ modulo8:

\[
2\cdot1\equiv2\cdot5\pmod8,
\]

nhưng 1 không đồng dư 5 modulo8. Sau khử 2, kết luận đúng là 1≡5 modulo4.

### Không chỉ chia số dư rồi giữ nguyên mô đun

Phương trình 6x≡8 modulo14 rút thành:

\[
3x\equiv4\pmod7,
\]

không phải 3x≡4 modulo14. Nghịch đảo của 3 modulo7 là 5, nên x≡6 modulo7; trong [0,14) có nghiệm 6 và 13.

Nếu giữ mô đun14, phương trình sau chia có nghiệm x≡6 modulo14 nhưng bỏ mất 13, dù 6*13≡8 modulo14. Phép chia sai đã làm tập nghiệm hẹp đi.

### Tích bằng 0 không buộc một thừa số bằng 0

Trong modulo hợp số, có thể có hai lớp khác 0 nhưng tích bằng 0. Chẳng hạn 2*3≡0 modulo6 dù cả 2 và 3 khác 0 modulo6.

Vì vậy không dùng trực tiếp những quy tắc khử của số thực hoặc trường vào mọi mô đun. Những lớp có gcd với M bằng 1 mới là các phần tử khả nghịch cho phép khử duy nhất.

Với mô đun nguyên tố p, mọi lớp khác 0 đều khả nghịch, nên các quy tắc khử quen thuộc áp dụng khi hệ số không chia hết cho p. Lớp 0 vẫn phải được tách riêng.

## 8. Khi nào dùng lũy thừa để tìm nghịch đảo?

Nếu p là số nguyên tố và B không chia hết cho p, định lý Fermat nhỏ cho:

\[
B^{p-1}\equiv1\pmod p.
\]

Suy ra:

\[
B^{-1}\equiv B^{p-2}\pmod p.
\]

Lũy thừa nhị phân tính được giá trị đó trong O(log p). Nhưng hai điều kiện “p nguyên tố” và “B không bằng 0 modulo p” là bắt buộc.

### Phản ví dụ khi dùng sai giả thiết

Lấy b=3,M=10. Nghịch đảo thật là 7 vì 3*7≡1 modulo10. Nhưng:

\[
3^{10-2}=3^8\equiv1\pmod {10},
\]

và 3*1 không đồng dư1. Công thức mũ M-2 không phải cách tìm inverse chung cho mô đun hợp số.

Lấy b=5,p=5. Bằng 0 modulo5 nên không có inverse, dù p nguyên tố. Không lấy powmod(0,p-2,p) rồi coi giá trị trả về là một nghịch đảo.

Với p=2, số mũ p-2 bằng0. Công thức đúng cho lớp B=1; gọi nó với B=0 mà không kiểm tra có thể trả1 do cách khởi tạo lũy thừa, nhưng đó không tạo một nghịch đảo của 0.

### Euclid mở rộng và Fermat giải những miền khác nhau

| Cách tìm inverse | Điều kiện | Chi phí theo phép toán số cố định |
|---|---|---|
| Euclid mở rộng | Gcd(b,M)=1, M>=2 | O(log M) bước chia, kèm hệ số |
| Fermat với lũy thừa nhị phân | M=p nguyên tố, b không chia hết p | O(log p) phép nhân modulo |

Trong cả hai, phép nhân trung gian cần vừa kiểu hoặc có một hàm nhân modulo an toàn. Công thức nghịch đảo đúng không loại bỏ nguy cơ tràn trong powmod hay trong a*inverse.

Euler cho một định lý lũy thừa tổng quát hơn khi gcd bằng1 và biết phi(M), nhưng việc tính phi cùng các điều kiện riêng là phần công việc bổ sung. Với mô đun tùy ý trong bài này, Euclid mở rộng cung cấp trực tiếp cả gcd và hệ số cần dùng.

## 9. Tử lớn chia chính xác nhưng mẫu không khả nghịch

Một bài đếm có thể biết tử N chia hết cho d nhưng không giữ được N đầy đủ vì nó quá lớn. Nếu gcd(d,M) khác1, không thể chỉ lấy N modulo M rồi nhân inverse không tồn tại.

Có một quan hệ hữu ích khi d>0 và d|N: nếu giữ được N modulo d*M, thì:

\[
(N/d)\bmod M
=\frac{\operatorname{norm}(N,dM)}d.
\]

Lấy N=dq. Viết q=tM+r với 0<=r<M,ta có N=t(dM)+dr. Đại diện chuẩn của N modulo dM là dr,chia chính xác cho d cho r.

Ví dụ N=12,d=4,M=6. Giữ N modulo24 là12,chia4 được3. Nếu chỉ giữ N modulo6 thì còn0 và không phân biệt được thương3 với thương0 của N=24.

### Điều kiện và chi phí vẫn cần xét

- Phải chứng minh d|N,không chỉ chia lấy nguyên vì công thức có dấu `/`.
- Modulo d*M có thể lớn hơn giới hạn kiểu; cần kiểm tra phép nhân và mọi phép toán theo modulo mới.
- Giá trị d phải phù hợp cách biểu diễn và phương pháp tính tử.
- Nếu biểu thức có nhiều mẫu số hoặc cần khử các thừa số nguyên tố, phải tổ chức một lời giải cụ thể; một công thức đơn lẻ chưa thay cho phân tích toàn bài.

Đây là một cách giữ thêm thông tin của tử để lấy thương chính xác. Nó không định nghĩa inverse của d modulo M và không biến phép chia có làm tròn tùy ý trên số có dấu thành phép chia lớp dư.

## 10. Hệ quả trong các công thức đếm

### Tích giai thừa và tổ hợp

Với p nguyên tố và n<p, các số 1,2,...,n đều không chia hết cho p. Khi tính tổ hợp bằng:

\[
\binom nk=n!\,(k!)^{-1}\,((n-k)!)^{-1}\pmod p,
\]

các mẫu giai thừa đều khả nghịch. Điều kiện n<p là một cách bảo đảm đủ cho công thức dùng trực tiếp các bảng factorial và inverse factorial này.

Nếu n>=p, giai thừa n! modulo p bằng0; các giai thừa ở mẫu cũng có thể bằng0 và không có inverse. Số tổ hợp nguyên thật vẫn tồn tại. Vấn đề là biểu diễn bằng những phần dư giai thừa đã mất thông tin khử các thừa số p.

Ví dụ C(5,1)=5≡0 modulo5 nhưng cách “0 chia cho 0” từ factorial không phải một phép chia hợp lệ. C(6,1)=6≡1 modulo5 còn cho thấy kết quả không luôn bằng0 chỉ vì n! có một thừa số5.

Cần phương pháp phù hợp với n và mô đun, như quản lý số mũ thừa số nguyên tố hoặc một định lý tổ hợp thích hợp. Không tự mở rộng công thức inverse factorial qua nơi mẫu không còn khả nghịch.

### Trung bình và xác suất modulo

Một bài hỏi giá trị biểu diễn modulo của tổng chia n thường ngầm dùng nhân inverse(n). Phải đọc xem n có nguyên tố cùng nhau với modulo hay được bảo đảm không chia hết một số nguyên tố đã cho không.

Kết quả đó là một lớp dư thỏa quan hệ đại số, không phải số thực trung bình được làm tròn. Nếu đề hỏi phần nguyên của một tỉ số thật hoặc so sánh xác suất lớn–nhỏ, không dùng thứ tự của các lớp dư để thay thế.

Nếu đề không bảo đảm mẫu khả nghịch, cần xem yêu cầu có được định nghĩa khác hay có thêm tính chia nguyên chính xác. Không tự chọn một nghiệm bất kỳ rồi gọi đó là xác suất modulo duy nhất.
## 11. Bài toán hoàn chỉnh: đối chiếu hai cách hiểu dấu chia

Cho Q bộ số a,b,M. Với mỗi bộ, hãy thực hiện hai yêu cầu độc lập:

1. Tính q=a/b và r=a%b theo phép chia số nguyên C++ làm tròn về0.
2. Tìm mọi lớp x trong [0,M) thỏa b*x≡a modulo M.

Nếu đồng dư vô nghiệm,in `NONE` sau q,r. Nếu có nghiệm,in ba số C X H, với:

- C là số nghiệm phân biệt trong [0,M).
- X là nghiệm không âm nhỏ nhất.
- H là khoảng cách giữa hai nghiệm liên tiếp; toàn bộ nghiệm trong [0,M) là X+t*H với 0<=t<C.

C=1 tương ứng một phép chia duy nhất bằng nghịch đảo. C>1 biểu thị có nhiều nghiệm,không gọi X là một nghịch đảo hay một thương modulo duy nhất.

Ràng buộc:

\[
1\le Q\le200000,
\qquad -10^{18}\le a,b\le10^{18},
\]

\[
b\ne0,
\qquad 2\le M\le10^9.
\]

Các cận của a,b loại trường hợp chia giá trị âm nhỏ nhất64 bit cho -1. Mẫu b gốc khác0 để phép chia nguyên hợp lệ,nhưng b vẫn có thể bằng0 sau khi chuẩn hóa modulo M.

### Dữ liệu vào và ra

Dòng đầu chứa Q. Q dòng tiếp theo chứa a b M.

Mỗi truy vấn in một dòng theo một trong hai định dạng:

```text
q r NONE
q r C X H
```

Ví dụ vào:

```text
8
3 2 5
12 4 6
5 2 6
-7 3 5
12 6 3
7 -2 5
0 5 5
13 4 7
```

Ví dụ ra:

```text
1 1 1 4 5
3 0 2 0 3
2 1 NONE
-2 -1 1 1 5
2 0 3 0 1
-3 1 1 4 5
0 0 5 0 1
3 1 1 5 7
```

Ở truy vấn12,4,6, thương nguyên là3 và đồng dư có hai nghiệm0,3. Ở truy vấn5,2,6, thương nguyên vẫn có giá trị2 nhưng đồng dư vô nghiệm.

Ở truy vấn12,6,3, cả hai vế của đồng dư đều là0 modulo3,nên mọi lớp0,1,2 đều thỏa. Không nhầm điều đó với một phép chia nguyên cho0: mẫu gốc là6,khác0.

## 12. Cài đặt C++17 đầy đủ

Euclid mở rộng trên B,M cho B*u+M*v=g. Nếu g chia A,chính u cũng là nghịch đảo của B/g theo modulo M/g,vì có thể chia đẳng thức Bézout cho g. Vì vậy chỉ cần một lời gọi Euclid mở rộng cho mỗi đồng dư.

```cpp
#include <iostream>
#include <optional>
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

// Hai doi so khong am va khong vuot 10^9 trong bai nay.
BezoutResult extendedGcd(long long a, long long b) {
    if (b == 0) {
        return {a, 1, 0};
    }
    BezoutResult next = extendedGcd(b, a % b);
    return {next.gcd, next.y, next.x - (a / b) * next.y};
}

struct ModularSolutions {
    long long count;
    long long first;
    long long step;
};

optional<ModularSolutions> solveCongruence(long long a, long long b,
                                           long long mod) {
    // Hop dong: 2 <= mod <= 10^9.
    long long A = normalize(a, mod);
    long long B = normalize(b, mod);
    BezoutResult bezout = extendedGcd(B, mod);
    long long g = bezout.gcd;

    if (A % g != 0) {
        return nullopt;
    }

    long long step = mod / g;
    if (step == 1) {
        // B = 0, A = 0: moi lop modulo mod deu la nghiem.
        return ModularSolutions{g, 0, 1};
    }

    long long inverseReduced = normalize(bezout.x, step);
    long long first = ((A / g) * inverseReduced) % step;
    return ModularSolutions{g, first, step};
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
        long long quotient = a / b;
        long long remainder = a % b;
        auto solutions = solveCongruence(a, b, mod);

        cout << quotient << ' ' << remainder << ' ';
        if (!solutions.has_value()) {
            cout << "NONE\n";
        } else {
            cout << solutions->count << ' '
                 << solutions->first << ' '
                 << solutions->step << '\n';
        }
    }
    return 0;
}
```

### Tính đúng của hai phần đầu ra

Phần q,r dùng trực tiếp `/` và `%` trên a,b gốc. Đề bảo đảm b khác0 và thương vừa kiểu long long. Do đó các giá trị đúng theo quy tắc làm tròn về0,không bị thay bằng thương của hai phần dư.

Phần đồng dư thay a,b bằng A,B chuẩn hóa vì phép cộng,trừ,nhân tương thích với đồng dư. G=gcd(B,M) là số dương; nếu g không chia A,điều kiện cần cho phương trình nguyên Bx+My=A không thỏa nên vô nghiệm.

Nếu chia hết,đẳng thức Bézout cho (B/g)*u+(M/g)*v=1. Khi step=M/g>1,u là một nghịch đảo của B/g theo modulo step,nên first được tính đúng trong [0,step).

Mọi nghiệm có dạng first+t*step. Trong [0,M),t nhận đúng g giá trị0 tới g-1; không trùng và không vượt miền. Nhánh step=1 bao phủ đúng tình huống mọi lớp đều là nghiệm.

Vì vậy chương trình đồng thời trả đúng thương nguyên và đúng toàn bộ nghiệm đồng dư,mà không khẳng định chúng luôn là cùng một đại lượng.

### Kiểu số và trung gian

A,B<M<=10^9,nên hai đối số Euclid mở rộng đều không vượt10^9. Với truy hồi chuẩn,các hệ số và tích thương với hệ số vừa long long theo cận này.

Trong bước tính first,cả A/g và inverseReduced đều nhỏ hơn step<=10^9. Tích nhỏ hơn10^18,nên long long đủ chứa trước phép `%`. Bằng cách chuẩn hóa a trước,mã không nhân nguyên a có thể cỡ10^18 với nghịch đảo.

Các đầu ra C,X,H không vượt M. Mã không liệt kê C nghiệm,nên trường hợp mọi lớp đều thỏa với M=10^9 vẫn chỉ cần xuất ba số biểu diễn.

Nếu đổi mô đun tới gần giới hạn64 bit,tích dùng để tính first và trung gian hệ số cần được xem lại. Một hàm nhân modulo an toàn hoặc kiểu trung gian rộng có thể cần thiết; cận của bài này không tự mở rộng theo tên kiểu long long.

### Thời gian và bộ nhớ

Mỗi truy vấn dùng hai phép chia nguyên,một số phép chuẩn hóa và một Euclid mở rộng trên modulo không vượt M. Cận thời gian là O(1+log M) phép toán kiểu số cố định.

Tổng thời gian O(Q*(1+log Mmax)),với Mmax là mô đun lớn nhất. Chương trình xử lý từng dòng,không lưu toàn bộ truy vấn; bộ nhớ phụ là ngăn xếp Euclid mở rộng O(log Mmax).

Nếu phải liệt kê mọi nghiệm,thời gian và đầu ra cần thêm O(C). Trả một biểu diễn gọn không có nghĩa có thể in C giá trị với thời gian độc lập C.

## 13. Chọn phép chia đúng cho công thức đang giải

| Mục tiêu | Cách thực hiện | Điều cần kiểm tra |
|---|---|---|
| Thương nguyên có bỏ phần dư | `/` trên số nguyên | B khác0,thương vừa kiểu,quy tắc làm tròn theo dấu |
| Chia nguyên chính xác rồi lấy dư | Chứng minh b|a,chia trước,chuẩn hóa sau | Tử và thương được biểu diễn đúng,không lấy modulo quá sớm |
| Chia duy nhất trong modulo | Nhân inverse(b) | Gcd(b,M)=1 và phép nhân không tràn |
| Tìm mọi x thỏa b*x≡a | Giải đồng dư bằng gcd | Có thể vô nghiệm hoặc có g nghiệm modulo M |
| Tử rất lớn nhưng biết chia hết d | Giữ đủ thông tin như modulo d*M hoặc khử chính xác theo cấu trúc | D*M và các phép tính phải phù hợp miền số |
| Chia số thực rồi làm tròn | Một mô hình số thực/độ chính xác riêng | Không thay bằng inverse modulo hoặc ép kiểu tùy ý |

Nếu một công thức có nhiều phép chia,kiểm tra từng mẫu. Có thể một phần là chia nguyên chính xác trong việc rút gọn,một phần là nhân inverse khi kết quả được yêu cầu modulo.

Ví dụ lcm(a,b)=(a/gcd(a,b))*b dùng chia nguyên chính xác. Không cần nghịch đảo của gcd theo modulo đầu ra; chia đúng trước khi giảm modulo khi các giá trị còn biểu diễn được.

Ngược lại,một công thức giá trị kỳ vọng được yêu cầu theo modulo thường dùng inverse của số kết quả đồng khả năng. Phải có điều kiện mẫu khả nghịch hoặc một định nghĩa khác của đề,không thay bằng thương có làm tròn.

## 14. Những lỗi thường gặp

| Lỗi | Hậu quả hoặc cách sửa |
|---|---|
| Dùng `(a%M)/(b%M)` cho mọi phép chia modulo | Không giải đúng bx≡a và có thể chia cho0 |
| Dùng inverse để thay một thương cần làm tròn xuống | Trả một lớp dư của đồng dư,khác thương nguyên |
| Cho rằng b khác0 trên số nguyên thì inverse tồn tại | Cần gcd(b,M)=1;b có thể bằng0 modulo M |
| Cho rằng không có inverse thì mọi đồng dư đều vô nghiệm | Có thể có g nghiệm nếu g=gcd(b,M) chia a |
| Chọn một nghiệm rồi gọi đó là thương duy nhất khi g>1 | Tập nghiệm có nhiều lớp modulo M;cần theo hợp đồng đề |
| Chia hệ số và vế phải cho g nhưng giữ modulo M | Có thể bỏ nghiệm;modulo đúng phải là M/g |
| Khử b từ bx≡by dù gcd(b,M)>1 | Chỉ suy ra x≡y theo modulo M/g |
| Dùng b^(M-2) với mọi M | Fermat yêu cầu mô đun nguyên tố và b không bằng0 theo mô đun đó |
| Dùng inverse factorial khi mẫu giai thừa đã bằng0 modulo p | Chia cho lớp không khả nghịch,cần phương pháp theo ràng buộc mới |
| Lấy modulo tử trước một phép chia nguyên không khả nghịch | Có thể mất thông tin về thương |
| So số thực rồi ép về int để giả lập chia modulo | Không có cơ sở đồng dư và có thể mất chính xác |
| Nhân a thô với inverse trong long long | Có thể tràn trước `%`;chuẩn hóa hoặc dùng nhân an toàn |
| Xem `/` số âm của C++ luôn là floor | C++ làm tròn về0;khi cần sàn/trần phải cài đúng dấu |
| Quên phân biệt mẫu b gốc với B=b mod M | Một phép chia nguyên hợp lệ vẫn có thể không có inverse hoặc có nhiều nghiệm |

### Dùng số thực không tránh điều kiện nghịch đảo

Một phân số như1/3 trên số thực không thể được chuyển thành lớp modulo bằng cách tính xấp xỉ0.333... rồi nhân hoặc làm tròn tùy ý. Lớp biểu diễn1/3 modulo5 là2 vì3*2≡1,chứ không được suy từ độ gần của một số thực.

Các bài dùng modulo thường tránh lưu những số cách khổng lồ,nhưng vẫn làm đại số trên lớp dư với các điều kiện riêng. Chúng không dùng modulo như một phương pháp làm tròn số thực.

### Lớp bằng0 chưa chắc là số nguyên0

A=0 modulo M chỉ nói M chia hết a. Nó không nói a gốc bằng0. Với b cũng vậy.

Chẳng hạn6/3 trên số nguyên là2. Theo modulo3,hai vế của đồng dư3x≡6 đều bằng0 và mọi x thỏa. Phần dư đã mất thông tin dùng để chọn riêng thương2.

Khi một lời giải cần khử những thừa số đã biến thành0 theo modulo,cần giữ thêm số mũ hoặc dữ liệu nguyên phù hợp. Không gọi inverse(0) rồi mong phép chia chính xác trên số gốc được khôi phục.
## 15. Tự tạo ca kiểm thử và đối chiếu

Các gợi ý dưới đây phục vụ quá trình luyện tập. Chúng chưa phải thông báo mã đã được biên dịch,đã chạy hoặc đã nhận Accepted từ hệ thống chấm.

### Kiểm tra từng nghĩa của phép chia

Với phần số nguyên,trước hết thử các dấu khác nhau của cùng độ lớn:

```text
7 / 3   => q=2,  r=1
-7 / 3  => q=-2, r=-1
7 / -3  => q=-2, r=1
-7 / -3 => q=2,  r=-1
```

Mỗi cặp phải thỏa a=b*q+r,với |r|<|b| và r khác0 có cùng dấu với a. Đẳng thức cần được kiểm tra bằng một kiểu chứa đủ các trung gian trong miền test.

Thử thêm a=0,b=1,b=-1,|a|<|b|,a chia hết b và a không chia hết b. Hai ca sau phân biệt thương nguyên chính xác với thương bỏ phần dư.

Khi đề thật cần chia sàn hoặc chia trần,số âm là phần bắt buộc của bộ kiểm thử. Một hàm floor_div đúng phải cho floor(-7/3)=-3;không dùng q=-2 của C++ rồi coi ca đó đã đúng.

### Những đồng dư nhỏ có thể liệt kê

Trong bảng,x luôn được liệt kê trong [0,M).

| A thô | B thô | M | Tập nghiệm của b*x≡a | Đặc điểm |
|---:|---:|---:|---|---|
| 3 | 2 | 5 | {4} | Một nghiệm dù3 không chia hết2 |
| 13 | 4 | 7 | {5} | Khác thương nguyên3 |
| 12 | 4 | 6 | {0,3} | Có thương nguyên chính xác nhưng hai nghiệm modulo |
| 5 | 2 | 6 | Rỗng | Gcd không chia vế phải |
| 6 | 4 | 10 | {4,9} | Rút modulo từ10 xuống5 |
| 0 | 4 | 6 | {0,3} | Vế phải0,chưa chắc chỉ có nghiệm0 |
| 3 | 6 | 3 | {0,1,2} | Bằng0 ở cả hai vế theo modulo |
| 1 | 6 | 3 | Rỗng | Mẫu bằng0 modulo nhưng vế phải khác0 |
| -7 | 3 | 5 | {1} | Chuẩn hóa số âm |
| 7 | -2 | 5 | {4} | Mẫu số âm nhưng khả nghịch |

Một kết quả gọn C X H phải tạo ra đúng tập trong bảng bằng X+t*H với0<=t<C. Không chỉ kiểm tra X là một nghiệm rồi bỏ qua số lượng và bước nhảy.

### Lời giải tham chiếu bằng vét cạn

Với M nhỏ,hãy duyệt mọi x từ0 tới M-1 và kiểm tra trực tiếp b*x≡a. Có thể chuẩn hóa a,b trước để tích B*x nằm trong miền nhỏ và so phần dư với A.

Danh sách thu được là nguồn tham chiếu độc lập cho ba tình huống:

- Danh sách rỗng: hàm phải trả không có nghiệm.
- Danh sách có một phần tử: g phải bằng1 và đó là nghiệm duy nhất.
- Danh sách có nhiều phần tử: kích thước phải bằng gcd(B,M),các nghiệm tạo đúng cấp số cộng theo bước M/g.

Có thể thử nhiều a,b âm và dương trên mọi modulo nhỏ trong một miền đã chọn. Nếu main yêu cầu b khác0 thì giữ điều kiện đó khi kiểm tra cả chương trình;hàm solveCongruence riêng vẫn có thể được kiểm tra với b=0 theo hợp đồng đồng dư của nó.

Dùng vét cạn trên mô đun nhỏ tránh việc bộ kiểm tra tự lặp lại cùng phép nghịch đảo và cùng lỗi chia gcd như hàm cần xác minh. Khi gặp sai khác,giữ lại bộ a,b,M cụ thể để theo dõi A,B,g,step và first.

### Xác nhận biểu diễn nghiệm

Với một kết quả có nghiệm,đặt A=norm(a,M),B=norm(b,M),g=gcd(B,M). Kiểm tra:

1. C=g,H=M/g,C*H=M.
2. 0<=X<H.
3. B*X≡A modulo M.
4. Trên dữ liệu nhỏ,mọi X+t*H với0<=t<C đều thỏa và không có nghiệm nào khác trong [0,M).

Trong miền bài,M<=10^9 nên B*X<10^18,vừa long long. Nhưng nhân b thô có thể cỡ10^18 với X cỡ10^9 có thể tràn. Bộ kiểm tra cũng phải dùng các đại diện chuẩn hoặc phép nhân an toàn,không tạo một lỗi ở phía xác nhận.

Nếu hàm trả vô nghiệm,kiểm tra g không chia A và đối chiếu vét cạn trên dữ liệu nhỏ. Nếu chỉ thiếu inverse mà g lại chia A,đó chưa phải lý do hợp lệ để báo vô nghiệm.

### Các quan hệ tạo thêm ca đối chiếu

- Thay a bằng a+t*M không đổi tập nghiệm modulo,nếu giá trị tạo ra còn trong miền và không tràn.
- Thay b bằng b+t*M cũng không đổi đồng dư;phép chia nguyên theo b gốc có thể thay đổi hoặc không còn hợp lệ nếu mẫu mới bằng0.
- Đổi dấu đồng thời a và b giữ cùng phương trình đồng dư và cùng thương nguyên;phần dư C++ có thể đổi dấu theo tử mới.
- Với gcd(b,M)=1,nếu a=b*q chính xác trên số nguyên thì nghiệm modulo phải bằng norm(q,M).
- Với gcd(b,M)>1 và a=b*q chính xác,q modulo M phải thuộc tập nghiệm,nhưng không nhất thiết là nghiệm nhỏ nhất X.
- Thay a,b bằng các phần dư chuẩn giữ phần đồng dư nhưng không có lý do giữ thương nguyên q,r.

Những quan hệ này cho thấy phải so đúng phần đầu ra nào được bảo toàn. Không kiểm tra toàn bộ dòng q r C X H giữ nguyên sau một phép biến đổi chỉ được chứng minh giữ lớp đồng dư.

Khi tạo a+t*M hoặc a=b*q,hãy kiểm tra cả phép nhân và tổng trong chương trình sinh test. Một biểu thức test bị tràn không còn biểu diễn quan hệ toán học được định dùng.

### Kiểm tra điều kiện của inverse

Với mỗi B trong [0,M),mô đun nhỏ,có thể liệt kê mọi u trong [0,M) để xem B*u có dư1 không. Kết quả phải có đúng một u khi gcd(B,M)=1 và không có u khi gcd lớn hơn1.

Dùng cả mô đun nguyên tố và hợp số. Ví dụ modulo10,các lớp1,3,7,9 khả nghịch,còn0,2,4,5,6,8 không khả nghịch. Việc M hợp số không có nghĩa không tồn tại inverse nào.

Kiểm tra riêng công thức Fermat trên những đầu vào thỏa giả thiết,nếu lời giải chọn dùng nó. Các ca B=0 và mô đun hợp số cần được dùng để chắc chương trình không gọi công thức ngoài miền đã chứng minh.

### Kiểm tra cận và đọc phản hồi hệ thống chấm

Dùng a,b gần10^18 nhưng modulo nhỏ để kiểm tra việc chuẩn hóa trước tích. Thử b là một bội khác0 của M,để kiểm tra b gốc hợp lệ cho chia nguyên nhưng B bằng0 trong phương trình modulo.

Thử M=2,M=10^9,các cặp B,M có gcd lớn và các cặp nguyên tố cùng nhau. Những cặp có số bước Euclid dài giúp kiểm tra truy hồi,nhưng độ sâu vẫn logarithm theo M.

Nếu bị Wrong Answer chỉ khi có số âm,kiểm tra dấu của phần dư C++ và bước normalize trước. Nếu sai ở trường hợp có ước chung,kiểm tra g|A,modulo rút gọn và số lượng nghiệm. Nếu sai chỉ ở số lớn,kiểm tra phép nhân a thô với inverse,kiểu của biểu thức và cận hệ số.

Nếu bị lỗi thực thi,kiểm tra b=0,modulo không hợp lệ hoặc phép chia ngoài miền kiểu. Nếu bị Time Limit Exceeded,xem có liệt kê tới M nghiệm khi đề chỉ cần dạng gọn hoặc tìm inverse bằng thử lần lượt mọi số thay vì Euclid mở rộng.

Một sửa đổi làm đúng các ví dụ nguyên tố chưa xác minh được mô đun hợp số. Những trường hợp không có inverse nhưng có nhiều nghiệm là phần trọng tâm cần thử của bài học này.

## 16. Câu hỏi tự kiểm tra

1. **3/2 trên số nguyên C++ là gì?** Là1,kèm phần dư1.
2. **3 chia2 modulo5 theo nghịch đảo là gì?** Là4,vì2*4≡3 modulo5.
3. **Vì sao hai đáp án đó không mâu thuẫn?** Một phép tìm thương có làm tròn,một phép giải đồng dư theo lớp dư.
4. **Phép `/` của C++ với số âm có luôn là floor không?** Không.Nó làm tròn về0 khi thương biểu diễn được.
5. **Có thể chia nguyên chính xác khi mẫu không có inverse không?** Có,nếu biết đầy đủ tử và mẫu,đã chứng minh chia hết và các giá trị vừa kiểu.
6. **Khi nào b có inverse modulo M>=2?** Khi gcd(b,M)=1.
7. **Mô đun hợp số có luôn cấm phép chia bằng inverse không?** Không.Các lớp nguyên tố cùng nhau với modulo vẫn khả nghịch.
8. **Nếu không có inverse,phương trình b*x≡a có thể có nghiệm không?** Có,nếu gcd(b,M) chia a;trong [0,M) có đúng g nghiệm.
9. **Sau chia phương trình cho g,modulo là gì?** Là M/g,không giữ nguyên M.
10. **Nếu B=0 modulo M và A=0 thì có bao nhiêu lớp nghiệm?** Có M lớp;mọi x trong [0,M) đều thỏa.
11. **Công thức b^(M-2) dùng khi nào?** Khi M nguyên tố và b không bằng0 modulo M.
12. **Nếu tử N chia hết d nhưng d không có inverse,giữ N modulo M đã đủ chưa?** Không nói chung.Có thể cần giữ thông tin như N modulo d*M hoặc khử chính xác theo cấu trúc bài.
13. **Biết một nghiệm X đã đủ mô tả toàn bộ đồng dư chưa?** Chưa khi có nhiều nghiệm;cần modulo rút gọn hoặc số lượng và bước nhảy.
14. **Vì sao phải chuẩn hóa trước khi nhân inverse trong bài hoàn chỉnh?** Để giữ đúng lớp và giảm hai thừa số về miền có tích vừa long long theo cận M.

Khi gặp dấu chia trong lời giải,hãy viết rõ đang cần thương nguyên,có chứng minh chia hết hay đang tìm nghiệm đồng dư. Điều kiện nghịch đảo và lượng thông tin giữ trước phép modulo quyết định phép biến đổi nào hợp lệ,còn cận trung gian quyết định mã có tính đúng trên kiểu số đã chọn hay không.