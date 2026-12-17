# Nhóm các đoạn có cùng thương nguyên trong tổng lớn

Một tổng như sum từ i=1 tới N của floor(N/i) có N số hạng. Khi N tới 10^12, duyệt từng i không phù hợp dù mỗi lần chỉ thực hiện một phép chia. Điểm có thể khai thác là nhiều chỉ số liên tiếp cho cùng một thương nguyên.

Nếu thương tại vị trí l là q=floor(N/l)>0, tất cả các chỉ số từ l tới r=floor(N/q) có cùng thương q. Cả đoạn được xử lý bằng một công thức, rồi chuyển thẳng sang r+1. Số đoạn khác nhau chỉ là O(√N), nhỏ hơn nhiều số chỉ số của tổng.

Bài học chứng minh biên đoạn, cận số đoạn và cách áp dụng cho tổng có trọng số. Chương trình C++17 cuối bài nhận một đoạn chỉ số [A,B], trả tổng floor(N/i) chính xác và tổng i*floor(N/i) theo modulo cố định, với các cận trung gian được giải thích riêng.

## 1. Chốt ý nghĩa phép chia và miền chỉ số

Trong bài này:

- N là số nguyên không âm.
- Chỉ số i là số nguyên dương.
- Kí hiệu floor(N/i) là thương làm tròn xuống.

Vì tử không âm và mẫu dương, phép chia nguyên C++ `N / i` cho đúng giá trị sàn. Không có khác biệt do làm tròn số âm trong miền này.

Nếu i>N, thương bằng 0. Nếu 1<=i<=N và N>0, thương ít nhất là 1. Với N=0, mọi thương đều bằng 0.

Đối tượng được nhóm là những **chỉ số mẫu số liên tiếp**, không phải các giá trị của N và không phải những ước của N. Ví dụ N=10,i=4 và i=5 đều cho thương 2 dù 4 không chia hết 10.

### Bảng thương của N=10

| I | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 | 11 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Floor(10/i) | 10 | 5 | 3 | 2 | 2 | 1 | 1 | 1 | 1 | 1 | 0 |

Các đoạn thương dương là:

```text
[1,1]   => q=10
[2,2]   => q=5
[3,3]   => q=3
[4,5]   => q=2
[6,10]  => q=1
```

Những khoảng ở đây là đoạn **đóng**, có cả hai đầu. Độ dài [l,r] là r-l+1. Nếu thích lưu đoạn nửa mở, phải đổi đồng bộ công thức độ dài và vị trí chuyển tiếp.

### Thương giảm nhưng không nhận mọi giá trị

Khi i tăng, floor(N/i) không tăng. Tuy vậy nó có thể nhảy từ 10 xuống 5, rồi xuống 3; không nhất thiết giảm đúng một đơn vị.

Không tạo một vòng cho q=N,N-1,...,1 rồi tưởng đã tránh được N bước. Cách nhóm phải nhảy theo các đoạn có thật, không duyệt những giá trị thương không xuất hiện.

## 2. Từ một thương q suy ra toàn bộ đoạn chỉ số

Với q>0, điều kiện:

\[
\left\lfloor\frac Ni\right\rfloor=q
\]

tương đương:

\[
q\le\frac Ni<q+1.
\]

Do i>0, đổi thành:

\[
\frac N{q+1}<i\le\frac Nq.
\]

Những i nguyên thỏa điều kiện nằm trong đoạn:

\[
\left[\left\lfloor\frac N{q+1}\right\rfloor+1,
       \left\lfloor\frac Nq\right\rfloor\right].
\]

Một số q không xuất hiện sẽ tạo đoạn rỗng. Trong thuật toán, ta luôn lấy q từ một vị trí l thực sự, nên đoạn ứng với q chắc chắn chứa l.

### Biên phải từ vị trí đang xét

Giả sử l>=1 và q=N/l>0. Biên phải xa nhất của cùng thương là:

\[
r=N/q.
\]

Không cần tính biên trái đầy đủ nếu đã duyệt tới l. Mọi chỉ số trước l đã được xử lý; phần còn lại của lớp thương là [l,r].

Nếu chỉ tính tổng trên [A,B], chặn biên phải:

\[
r=\min(B,N/q).
\]

Đoạn đầu có thể bắt đầu ở giữa một lớp thương. Điều đó không làm công thức sai: chỉ cần lấy phần giao với miền truy vấn, không quay lại biên trái gốc của lớp.

### Chứng minh trực tiếp mọi i trong [l,r] có thương q

Vì i>=l, ta có floor(N/i)<=floor(N/l)=q. Vì i<=floor(N/q), nên q*i<=N và floor(N/i)>=q.

Hai cận cho floor(N/i)=q. Nếu chưa bị chặn bởi B, ở i=r+1 ta có i>N/q nên q*i>N và thương phải nhỏ hơn q.

Như vậy r vừa bao phủ toàn bộ phần có cùng thương bên phải l, vừa không đi sang lớp thương tiếp theo. Thuật toán không bỏ chỉ số hoặc gộp hai giá trị khác nhau.

## 3. Vòng lặp nhóm đoạn

Với N>0 và tổng trên [1,N], khung cơ bản là:

```cpp
for (long long left = 1; left <= N; ) {
    long long quotient = N / left;
    long long right = N / quotient;

    // Xu ly ca doan dong [left,right], thuong la quotient.

    left = right + 1;
}
```

Quotient luôn dương vì left<=N. Do đó bước N/quotient không chia cho 0. Right>=left, nên chỉ số tiến ít nhất một đơn vị và vòng lặp kết thúc.

Không tăng left thêm 1 như một vòng for thông thường sau khi đã xử lý cả đoạn. Bước đúng là right+1, vị trí đầu tiên chưa được xử lý.

### Giới hạn đầu trên lớn hơn N

Với tổng trên [A,B] có B>N và các số hạng bằng 0 khi thương bằng 0, chỉ cần xử lý tới:

\[
U=\min(B,N).
\]

Nếu A>U, kết quả bằng 0 và không chạy vòng. Cách này tự xử lý N=0 mà không lấy N/q khi q=0.

```cpp
long long upper = min(B, N);
for (long long left = A; left <= upper; ) {
    long long quotient = N / left;
    long long right = min(upper, N / quotient);
    // Xu ly doan.
    left = right + 1;
}
```

Điều kiện bỏ đuôi đúng vì các số hạng cụ thể đang xét chứa q hoặc q nhân một trọng số. Với một hàm khác như g(q) và g(0) khác 0, phần đuôi thương 0 có thể đóng góp và cần được tính riêng.

### Giá trị r+1 cũng cần vừa kiểu

Nếu N hoặc B có thể bằng giá trị dương lớn nhất của kiểu, right+1 ở đoạn cuối có thể vượt kiểu dù mọi chỉ số được xử lý đều hợp lệ. Có thể dừng trước khi tăng khi right==upper, hoặc chọn kiểu và cận phù hợp.

Bài hoàn chỉnh giới hạn mọi cận tới 10^12, nên right+1 cách xa giới hạn long long 64 bit. Hợp đồng đó phải được giữ khi dùng nguyên mã.

## 4. Vì sao chỉ có O(√N) đoạn?

Với N>=1, đặt s=floor(√N). Chia miền i thành hai phần:

1. Các i<=s: có không quá s vị trí, nên có không quá s đoạn bắt đầu ở miền này.
2. Các i>s: khi đó floor(N/i)<=s, nên chỉ có thể nhận các thương dương 1,2,...,s.

Mỗi thương xuất hiện trên một đoạn liên tiếp vì hàm không tăng. Phần thứ hai vì thế có không quá s lớp thương. Tổng có không quá 2s đoạn thương dương.

Cận này không cần N là chính phương và không cần tính s trong mã. Nó chỉ dùng cho phân tích số vòng lặp; thuật toán lấy biên bằng các phép chia nguyên chính xác.

### Không phải mỗi đoạn đều dài gần √N

Ở đầu miền, nhiều đoạn chỉ có một chỉ số. Ở cuối miền, đoạn thương1 có thể chứa gần nửa các chỉ số.

Cận O(√N) đến từ số thương nhỏ và số chỉ số nhỏ, không đến từ việc mọi bước nhảy đều lớn. Một lập luận “mỗi vòng tăng khoảng căn” không đúng với các đoạn đầu.

### Trên một đoạn con [A,B]

Cắt bớt miền không làm tăng số đoạn thương dương vượt số của toàn [1,N]. Vì vậy cận O(√N) vẫn đúng. Nếu [A,B] ngắn hoặc A lớn, số đoạn có thể ít hơn nhiều.

Dù vậy, không công bố một cận nhanh hơn chỉ từ việc vài test có bước nhảy dài. Với nhiều truy vấn độc lập, vẫn phải cộng số đoạn của từng truy vấn theo các cận được đề cho.

## 5. Tính tổng floor(N/i) theo từng đoạn

Trên [l,r], thương không đổi bằng q nên:

\[
\sum_{i=l}^{r}\left\lfloor\frac Ni\right\rfloor
=q(r-l+1).
\]

Mỗi đoạn được cộng bằng một phép nhân, không chạy thêm vòng qua từng i trong đoạn.

Với N=10:

```text
[1,1]:   10 * 1 = 10
[2,2]:    5 * 1 = 5
[3,3]:    3 * 1 = 3
[4,5]:    2 * 2 = 4
[6,10]:   1 * 5 = 5
```

Tổng bằng 27. Duyệt trực tiếp dãy10,5,3,2,2,1,1,1,1,1 cũng cho27,nhưng dùng mười số hạng thay vì năm đoạn.

### Trường hợp chỉ lấy một đoạn chỉ số

Với N=10,A=3,B=12, miền thương dương chỉ tới10. Các đoạn được xử lý là:

```text
[3,3] => q=3, đóng góp3
[4,5] => q=2, đóng góp4
[6,10] => q=1, đóng góp5
```

Tổng bằng12; các chỉ số11,12 có thương0 không góp thêm. Đoạn đầu bắt đầu ở A,đoạn cuối bị chặn ở min(B,N).

Một cách khác là định nghĩa F_N(X)=sum từ1 tới X của floor(N/i),rồi trả F_N(B)-F_N(A-1). Với một truy vấn,chạy trực tiếp trên [A,B] có thể tránh tính lại các đoạn trước A. Cả hai cách đều cần giữ cùng ý nghĩa hai cận.
## 6. Tổng có trọng số cần một cách lấy tổng trọng số nhanh

Xét dạng tổng:

\[
T=\sum_{i=A}^{B}w(i)\,g\!\left(\left\lfloor\frac Ni\right\rfloor\right).
\]

Trên một đoạn [l,r] có cùng thương q, phần phụ thuộc thương không đổi:

\[
\sum_{i=l}^{r}w(i)g(q)
=g(q)\sum_{i=l}^{r}w(i).
\]

Nhóm thương chỉ giúp giảm số đoạn. Muốn mỗi đoạn xử lý nhanh, còn cần tính được tổng w(i) trên [l,r] mà không duyệt lại mọi chỉ số bên trong.

Nếu có tổng tiền tố W(x)=sum từ i=1 tới x của w(i), thì:

\[
\sum_{i=l}^{r}w(i)=W(r)-W(l-1).
\]

Mỗi đoạn mất chi phí đánh giá g(q) và W ở các đầu mút. Nếu hai thao tác này O(1), tổng thời gian là O(√N). Nếu W phải tính bằng một vòng lặp dài, chưa thể giữ cận đó.

### Trọng số bằng 1

Với w(i)=1, tổng trọng số là r-l+1. Khi g(q)=q, trở lại tổng floor(N/i) đã xét.

Nếu g(q)=q², một đoạn góp q²(r-l+1). Số đoạn không đổi, nhưng q² có cận khác và có thể vượt kiểu. Cùng cách nhóm không có nghĩa mọi biểu thức kết quả đều có cùng cận số.

### Trọng số bằng i

Với w(i)=i, tổng chỉ số trong đoạn là cấp số cộng:

\[
\sum_{i=l}^{r}i=\frac{(l+r)(r-l+1)}2.
\]

Do đó:

\[
\sum_{i=l}^{r}i\left\lfloor\frac Ni\right\rfloor
=q\frac{(l+r)(r-l+1)}2.
\]

Cả hai đầu mút và số lượng phần tử được tính trực tiếp. Không cần một mảng tổng tiền tố có kích thước N chỉ để lấy tổng các số nguyên liên tiếp.

Với N=10, các đóng góp có trọng số là:

```text
[1,1]:   10 * 1                  = 10
[2,2]:    5 * 2                  = 10
[3,3]:    3 * 3                  = 9
[4,5]:    2 * (4+5)              = 18
[6,10]:   1 * (6+7+8+9+10)       = 40
```

Tổng bằng87. Trên miền [3,12], bỏ hai đoạn đầu và phần thương0, kết quả là9+18+40=67.

### Trọng số là một mảng được cho

Nếu i chỉ chạy trong một miền nhỏ có mảng w[i], có thể xây tổng tiền tố của mảng để lấy W(r)-W(l-1) trong O(1). Nhưng việc đọc mảng và xây prefix vẫn mất O(B) hoặc theo kích thước dữ liệu thật được cho.

Không công bố toàn bài O(√N) nếu đầu vào đã gồm hàng triệu phần tử cần đọc. Cận nhóm chỉ mô tả số đoạn của phần phụ thuộc thương; chi phí chuẩn bị trọng số phải được cộng riêng.

Với trọng số được mô tả bằng công thức trên một miền rất lớn, cần một công thức hoặc cấu trúc tính tổng phù hợp. Không tạo mảng tới10^12 để minh họa một tổng vốn có thể lấy bằng cấp số cộng.

## 7. Các cận trung gian trong tổng thường và tổng có trọng số

### Tổng thường có thể lớn hơn N

Đặt:

\[
S(N)=\sum_{i=1}^{N}\left\lfloor\frac Ni\right\rfloor.
\]

Với N=10, S=27>N. Không dùng N làm cận cho toàn bộ biến tích lũy chỉ vì từng thương không vượt N.

Một cận hữu ích khi N<=10^12 là chia các chỉ số thành các khối theo lũy thừa2:

```text
[1,1], [2,3], [4,7], [8,15], ...
```

Trong khối bắt đầu tại 2^j, có không quá 2^j chỉ số và mỗi thương không vượt floor(N/2^j). Tổng của khối vì thế không vượt N.

Do 10^12<2^40, có không quá40 khối không rỗng. Suy ra:

\[
0\le S(N)\le40N\le4\cdot10^{13}.
\]

Đây là cận bảo thủ nhưng đủ chứng minh long long 64 bit có dấu chứa được tổng theo bài minh họa. Tổng trên một đoạn con có các số hạng không âm nên không lớn hơn tổng toàn miền.

### Tích đóng góp của một đoạn thường cũng vừa

Với q=N/l và r<=N/q, ta có q*r<=N. Vì r-l+1<=r:

\[
q(r-l+1)\le qr\le N.
\]

Vậy phép nhân đóng góp từng đoạn không vượt10^12, và tổng dồn không vượt cận4*10^13. Cần xét cả hai cận: phép nhân của từng đoạn và phép cộng qua nhiều đoạn.

Dùng long long ngay cho l,r,q và tích. Nếu các biến là int, việc gán kết quả vào long long sau phép nhân không bảo đảm phép nhân đã được đánh giá theo kiểu rộng.

### Tổng có trọng số có thể vượt 64 bit

Mỗi i*floor(N/i) không vượt N, nên toàn bộ tổng trên [1,N] không vượt N². Với N=10^12, cận đó là10^24, lớn hơn miền long long 64 bit.

Đây không chỉ là một cận quá rộng: với i>floor(N/2), thương bằng1. Riêng tổng các i ở nửa cuối đã tăng theo bậc N². Vì vậy không thể hứa lưu chính xác tổng có trọng số bằng long long trong miền này.

Bài hoàn chỉnh yêu cầu tổng có trọng số theo modulo P=1000000007. Các phép tính modulo được tổ chức để không tạo tổng cấp số cộng hoặc tích có trọng số đầy đủ trước khi lấy dư.

## 8. Tính tổng cấp số cộng theo modulo mà không tràn

Muốn tính:

\[
C(l,r)=\frac{(l+r)(r-l+1)}2\pmod P.
\]

Với l,r<=10^12, riêng l+r và r-l+1 đều vừa long long, nhưng tích của chúng có thể cỡ10^24. Không viết `(l+r)*(r-l+1)/2 % P` bằng long long.

Tích tử luôn chẵn:

- Nếu số phần tử r-l+1 chẵn, chia thừa số đó cho2.
- Nếu số phần tử lẻ, l và r cùng tính chẵn lẻ nên l+r chẵn; chia l+r cho2.

Sau một phép chia nguyên chính xác, giảm **từng thừa số** theo P rồi mới nhân:

```cpp
constexpr long long MOD = 1000000007LL;

long long intervalSumModulo(long long left, long long right) {
    long long endpointSum = left + right;
    long long count = right - left + 1;
    if (endpointSum % 2 == 0) {
        endpointSum /= 2;
    } else {
        count /= 2;
    }
    return (endpointSum % MOD) * (count % MOD) % MOD;
}
```

Hai số dư nhỏ hơn MOD, nên tích nhỏ hơn khoảng10^18, vừa long long 64 bit. Bước cộng hai đầu mút cũng vừa theo cận10^12 đã chốt.

Đóng góp có trọng số của một đoạn được lấy bằng:

```cpp
long long contribution =
    (quotient % MOD) * intervalSumModulo(left, right) % MOD;
```

Cả hai thừa số đã nhỏ hơn MOD, nên phép nhân thứ hai cũng an toàn. Không nhân nguyên quotient tới10^12 với một phần dư gần10^9 rồi mới `%` vì tích đó có thể vượt kiểu.

### Không chia nguyên sau khi đã giảm tử

Từ một số nguyên chẵn X, nói chung `(X%P)/2` không bằng `(X/2)%P`. Phép lấy dư có thể làm mất một bội lẻ của P trước khi chia2.

Ví dụ tổng1+2=3 có tử cấp số cộng6. Theo modulo5, (6%5)/2=1/2=0 theo chia nguyên, khác3. Chia một thừa số chẵn **trước** khi giảm modulo giữ phép chia chính xác mà không cần tử đầy đủ.

Với P nguyên tố lẻ, có thể dùng nghịch đảo của2 để tính cấp số cộng theo modulo. Nhưng đó là một phép chia modulo với giả thiết riêng; cách chia thừa số chẵn trước dùng ở đây dựa trên tính chẵn của số nguyên và không cần P nguyên tố.

Nếu đổi modulo lớn tới gần giới hạn64 bit, hai phần dư nhân nhau vẫn có thể vượt long long. Khi đó phải thay phép nhân modulo bằng cách phù hợp và tính lại cận các tổng trung gian.

## 9. Bài toán hoàn chỉnh

Cho ba số nguyên N,A,B. Hãy tính:

\[
S=\sum_{i=A}^{B}\left\lfloor\frac Ni\right\rfloor
\]

chính xác, và:

\[
T=\sum_{i=A}^{B}i\left\lfloor\frac Ni\right\rfloor
       \pmod {1000000007}.
\]

Ràng buộc:

\[
0\le N\le10^{12},
\qquad 1\le A\le B\le10^{12}.
\]

Ngân sách bộ nhớ minh họa là64 MiB. Độ dài đoạn chỉ số có thể rất lớn, nên không duyệt mỗi i và không tạo một mảng tới B.

### Dữ liệu vào và ra

Dữ liệu vào có một dòng N A B. In hai dòng: dòng đầu là S, dòng thứ hai là đại diện của T trong [0,1000000007).

Ví dụ vào:

```text
10 1 10
```

Ví dụ ra:

```text
27
87
```

Ví dụ vào khác:

```text
10 3 12
```

Ví dụ ra:

```text
12
67
```

Nếu N=0 hoặc A>N, cả hai kết quả bằng0. Các chỉ số sau N vẫn thuộc miền truy vấn nhưng có thương0 và không đóng góp vào hai tổng đang xét.

## 10. Cài đặt C++17 đầy đủ

```cpp
#include <algorithm>
#include <iostream>
using namespace std;

constexpr long long MOD = 1000000007LL;

// Hop dong: 1 <= left <= right <= 10^12.
long long intervalSumModulo(long long left, long long right) {
    long long endpointSum = left + right;
    long long count = right - left + 1;
    if (endpointSum % 2 == 0) {
        endpointSum /= 2;
    } else {
        count /= 2;
    }
    return (endpointSum % MOD) * (count % MOD) % MOD;
}

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    long long N, A, B;
    if (!(cin >> N >> A >> B)) {
        return 0;
    }

    long long ordinarySum = 0;
    long long weightedSumModulo = 0;
    long long upper = min(B, N);

    for (long long left = A; left <= upper; ) {
        long long quotient = N / left;
        long long right = min(upper, N / quotient);
        long long count = right - left + 1;

        ordinarySum += quotient * count;
        long long blockSum = intervalSumModulo(left, right);
        long long contribution = (quotient % MOD) * blockSum % MOD;
        weightedSumModulo += contribution;
        if (weightedSumModulo >= MOD) {
            weightedSumModulo -= MOD;
        }

        left = right + 1;
    }

    cout << ordinarySum << '\n';
    cout << weightedSumModulo << '\n';
    return 0;
}
```

### Không có phép chia cho thương0

Vòng lặp chỉ chạy khi left<=upper<=N và left>=A>=1. Khi chạy, N>=left>=1 nên quotient=N/left>=1; biểu thức N/quotient hợp lệ.

Nếu N=0 hoặc A>min(B,N), điều kiện vòng sai ngay từ đầu. Không cần một nhánh tính N/0 hoặc một giá trị r giả cho phần đuôi.

### Mỗi ô của miền thương dương được dùng đúng một lần

Ở một vòng, right là chỉ số cuối của cùng thương còn nằm trong miền cần tính. Đoạn [left,right] không rỗng. Chuyển sang right+1 không bỏ phần tử nào và không dùng lại đoạn cũ.

Khi vòng kết thúc, mọi i trong [A,min(B,N)] đã được xử lý. Phần còn lại tới B có thương0 nên tổng không thay đổi. Hai tổng vì vậy bao phủ đúng miền [A,B] của đề.

### Giữ chuẩn cho biến modulo

Trước mỗi lần cộng, weightedSumModulo nằm trong [0,MOD), contribution cũng vậy. Tổng nhỏ hơn2*MOD, nên trừ MOD nhiều nhất một lần đủ để chuẩn hóa.

Điều đó chỉ an toàn vì MOD cố định gần10^9 nên tổng và hai tích phần dư đều vừa long long. Không dùng cùng một lần cộng trực tiếp khi đổi MOD tới gần giới hạn kiểu mà không kiểm tra lại.

## 11. Chứng minh lời giải và tổng chi phí

Công thức q=N/left,right=min(upper,N/q) cho đúng một đoạn có thương q. Trong đoạn ấy, đóng góp tổng thường là q*(right-left+1), còn đóng góp có trọng số là q nhân tổng cấp số cộng các chỉ số.

Hàm intervalSumModulo thực hiện phép chia2 chính xác trước khi giảm các thừa số, nên trả đúng tổng chỉ số theo modulo. Các phép nhân và cộng tiếp theo giữ đúng lớp modulo của tổng có trọng số.

Các đoạn liên tiếp, không giao nhau và bao phủ toàn bộ phần có thương dương của miền. Cộng các đóng góp đúng của từng đoạn cho đúng S và T; phần đuôi thương0 không đóng góp.

Với N>=1, có O(√N) đoạn và mỗi đoạn dùng O(1) phép toán kiểu số cố định. Tổng thời gian O(√N), bộ nhớ phụ O(1). Nếu diễn đạt cả N=0 bằng một công thức, có thể viết O(1+√N).

Theo cận N<=10^12, số đoạn không quá khoảng2*10^6. Cận đó chỉ ước lượng khối lượng phép chia, không phải một kết quả đo thời gian hoặc một lời xác nhận đã qua hệ thống chấm.

OrdinarySum không vượt4*10^13 theo chứng minh chia nhóm lũy thừa2. Các tích thường từng đoạn không vượt N; các tích modulo nhỏ hơn khoảng10^18. Các tổng đầu mút và right+1 đều trong cận kiểu. Vì vậy long long 64 bit có dấu đủ cho mọi phép toán được thực hiện trong chương trình.
## 12. Liên hệ với tổng số ước và tổng các ước

### Tổng số ước của các số từ 1 tới N

Gọi tau(k) là số ước dương của k. Mỗi cặp số nguyên dương (d,j) thỏa d*j<=N tương ứng một lần d được tính là ước của k=d*j.

Nếu cố định d, có floor(N/d) cách chọn j. Nếu cố định k, có tau(k) cách chọn d. Đếm cùng tập cặp theo hai hướng cho:

\[
\sum_{d=1}^{N}\left\lfloor\frac Nd\right\rfloor
=\sum_{k=1}^{N}\tau(k).
\]

Nhờ đó tổng số ước trên toàn miền không cần tính riêng tau của từng k hoặc phân tích từng số. Có thể đổi về tổng thương rồi nhóm các đoạn.

Với N=10, dãy số ước tau(1),...,tau(10) là:

```text
1,2,2,3,2,4,2,4,3,4
```

Tổng bằng27, trùng với S(10). Đây là hai cách đếm cùng một đại lượng, không phải sự trùng hợp của một ví dụ.

Nếu đề hỏi riêng tau(k) cho từng k thì chỉ một tổng S(N) không trả được toàn bộ danh sách. Kỹ thuật giải bài tổng hợp không tự cung cấp từng phần tử thành phần.

### Tổng các ước của các số từ 1 tới N

Gọi sigma(k) là tổng các ước dương của k. Mỗi ước d được đóng góp vào sigma(k) với mọi k là bội của d không vượt N. Có floor(N/d) bội như vậy, nên:

\[
\sum_{k=1}^{N}\sigma(k)
=\sum_{d=1}^{N}d\left\lfloor\frac Nd\right\rfloor.
\]

Đây chính là tổng có trọng số i ở bài hoàn chỉnh khi A=1,B=N. Với N=10, tổng sigma(k) bằng87.

Có thể giải tổng rất lớn bằng nhóm thương và lấy tổng các d trong mỗi đoạn theo cấp số cộng. Nếu yêu cầu chính xác ở cận N lớn, phải có kiểu kết quả đủ rộng; yêu cầu modulo của chương trình chỉ trả lớp dư, không khôi phục số nguyên tổng đầy đủ.

### Đoạn của số được xét khác đoạn của ước

Nếu đề hỏi sum sigma(k) với k từ A tới B, hai phép đổi cận sau không giống nhau:

\[
\sum_{k=A}^{B}\sigma(k)
=\sum_{d=1}^{B}d
 \left(\left\lfloor\frac Bd\right\rfloor
       -\left\lfloor\frac{A-1}d\right\rfloor\right),
\]

còn:

\[
\sum_{d=A}^{B}d\left\lfloor\frac Nd\right\rfloor
\]

chỉ giới hạn những **ước d** được tính, với N cố định. Nó không phải tổng sigma trên các số k trong [A,B] nói chung.

Một cách thuận tiện cho miền k là định nghĩa G(X)=sum sigma(k) từ1 tới X, rồi trả G(B)-G(A-1). Nếu tính modulo, chuẩn hóa hiệu để giữ đại diện không âm. Cần đọc đúng biến nào bị giới hạn trước khi chọn một trong hai dạng tổng.

## 13. Một cách kiểm tra khác cho tổng toàn miền: đối xứng cặp tích

S(N) còn đếm các cặp dương (a,b) có a*b<=N. Đặt s=floor(√N). Mọi cặp hợp lệ có ít nhất một tọa độ không vượt s; nếu cả hai đều lớn hơn s thì tích ít nhất (s+1)²>N.

Có sum từ a=1 tới s của floor(N/a) cặp với a<=s. Do đối xứng, số cặp với b<=s cũng bằng tổng đó. Những cặp có cả a,b<=s bị tính hai lần và có đúng s² cặp, vì a*b<=s²<=N.

Vì vậy:

\[
S(N)=2\sum_{i=1}^{s}\left\lfloor\frac Ni\right\rfloor-s^2.
\]

Công thức này cho một cách O(√N) khác khi cần toàn bộ [1,N]. Nó không yêu cầu tìm tất cả các lớp thương, nhưng cũng không trực tiếp thay thế khung nhóm tổng có trọng số hoặc một miền chỉ số tùy ý.

### Cài đặt đối chiếu trong cùng miền N<=10^12

```cpp
long long fullSumBySymmetry(long long N) {
    // Hop dong: 0 <= N <= 10^12.
    long long shortSum = 0;
    long long root = 0;
    for (long long i = 1; i <= N / i; ++i) {
        shortSum += N / i;
        root = i;
    }
    return 2 * shortSum - root * root;
}
```

Với N=0, vòng không chạy,root=0 và kết quả0. Với N>0,root sau cùng bằng floor(√N); không dùng sqrt số thực để xác định biên.

Root<=10^6 nên root*root<=10^12,vừa long long. ShortSum không lớn hơn S(N) và có cận theo miền đã chứng minh; 2*shortSum cũng vừa kiểu. Cách đối chiếu này có phân tích số riêng,không dựa vào việc thử thực tế chưa thấy tràn.

Với N=10,root=3,shortSum=10+5+3=18,suy ra2*18-9=27.

Không áp dụng công thức này cho tổng chỉ số [A,B] bằng cách tùy tiện đổi cận i từ A tới B. Đối xứng đã được chứng minh cho toàn bộ tập cặp a*b<=N,với phần giao vuông [1,s]² cụ thể.

## 14. Nhóm đồng thời nhiều thương nguyên

Xét:

\[
H=\sum_{i=1}^{U}
 \left\lfloor\frac Ni\right\rfloor
 \left\lfloor\frac Mi\right\rfloor.
\]

Với N,M không âm,nếu i>min(N,M) thì ít nhất một thương bằng0 và tích bằng0. Có thể chỉ xử lý tới upper=min(U,N,M),với U>=1.

Ở vị trí l<=upper,đặt:

\[
q_N=N/l,\qquad q_M=M/l.
\]

Cả hai đều dương. Biên phải của một đoạn mà **đồng thời cả hai thương không đổi** là:

\[
r=\min\bigl(upper,N/q_N,M/q_M\bigr).
\]

Giới hạn nào xảy ra trước sẽ kết thúc đoạn chung. Trên [l,r],đóng góp là q_N*q_M*(r-l+1),hoặc tích với tổng trọng số nếu có thêm w(i).

### Ví dụ N=10,M=7

Trên miền1 tới7,các đoạn chung là:

| Đoạn | Floor(10/i) | Floor(7/i) |
|---|---:|---:|
| [1,1] | 10 | 7 |
| [2,2] | 5 | 3 |
| [3,3] | 3 | 2 |
| [4,5] | 2 | 1 |
| [6,7] | 1 | 1 |

Tổng tích bằng70+15+6+4+2=97. Riêng thương của M giữ bằng1 trên [4,7],nhưng thương của N đổi ở6,nên không được gộp cả [4,7] thành một đoạn chung.

Nếu chỉ dùng r=N/q_N mà không chặn theo M/q_M,có thể dùng một q_M đã lỗi thời trên phần cuối đoạn và đếm sai.

### Cận số đoạn chung

Mọi điểm chuyển của đoạn chung đến từ một điểm chuyển của ít nhất một dãy thương riêng. Tập các biên chung là phần hợp của hai tập biên,nên số đoạn có cận O(√N+√M),không phải tích O(√N*√M).

Mỗi đoạn cần xử lý cả hai thương và lấy min các biên,nhưng đó vẫn là O(1) thao tác với số lượng tử số cố định. Nếu số lượng tử số cũng là một biến lớn,còn phải tính chi phí xử lý số lượng đó ở mỗi đoạn.

### Tích q_N*q_M cần cận mới

Dù mỗi thương riêng vừa long long,tích có thể lớn tới N*M ngay ở i=1. Với N,M tới10^12,tích đó vượt long long.

Nếu tính theo MOD=1000000007,hãy giảm từng thương rồi nhân,giảm tích trung gian trước khi nhân tiếp số lượng phần tử đã giảm. Không viết một biểu thức ba thừa số rồi chỉ `%` ở cuối.

Một khung duyệt giống nhau không bảo đảm cận số của mọi hàm đóng góp giống bài tổng thường. Mỗi tổng mới phải được kiểm tra cả phép nhân và tổng dồn của chính nó.

## 15. Những điều kiện cần để áp dụng hiệu quả

### Phần thay đổi chậm phải đúng là một hàm của thương

Có thể nhóm khi trên [l,r] phần cần dùng chỉ phụ thuộc q hoặc được tổng hợp nhanh qua trọng số. Nếu số hạng còn chứa một thuộc tính biến đổi tùy ý theo i,mà không có cách lấy tổng nhanh,kỹ thuật nhóm chưa giải quyết hết công việc.

Ví dụ tổng w[i]*floor(N/i) cần biết tổng w[i] trên đoạn. Nếu w[i] được tính bằng một bài toán đắt khác cho từng i,không được gọi toàn bộ phép xử lý đoạn là O(1) chỉ vì q đã không đổi.

### Tử số cố định trong một lượt nhóm

Công thức r=N/q được suy ra với cùng một N cho mọi i trong lượt. Nếu tử thay đổi theo i,như floor((N+i)/i),cần biến đổi hoặc suy ra biên riêng.

Một biểu thức có thể biến đổi được,với floor((N+i)/i)=floor(N/i)+1 khi i>0. Nhưng kết luận đến từ đẳng thức đó,không phải quyền thay mọi tử số bằng một N cố định tùy ý.

### Miền chỉ số phải phù hợp phép chia

Với i=0,biểu thức N/i không hợp lệ. Với i âm hoặc N âm,thứ tự thương và quy tắc làm tròn cần được phân tích lại; các bất đẳng thức dùng trong bài không còn giữ nguyên dưới việc đổi dấu tùy ý.

Chương trình chính nhận N>=0,A>=1. Nếu đề khác có số âm,đừng lấy phép `/` làm tròn về0 của C++ rồi áp trực tiếp mọi công thức sàn trên miền dương.

### Phần thương0 không luôn được bỏ

Trong bài chính,g(q)=q nên g(0)=0. Với tổng như sum g(floor(N/i)) và g(0)=1,những chỉ số i>N vẫn góp1 mỗi vị trí.

Trên đoạn hữu hạn [A,B],phần đuôi đó có thể gộp thành đúng một đoạn riêng và tính bằng công thức trọng số phù hợp. Không tiếp tục dùng r=N/q vì q=0.

Nếu miền tổng vô hạn,phải xét tổng có hội tụ hay còn được định nghĩa không. Việc các thương bằng0 từ một chỗ trở đi chỉ làm số hạng bằng0 khi chính hàm đóng góp có giá trị0 tại thương0.

### Nhiều truy vấn vẫn phải cộng số đoạn

Với Q giá trị N_j,cận trực tiếp là O(sum √N_j),cộng công việc đọc và các phần xử lý khác. Một triệu truy vấn tới10^12 vẫn không phù hợp nếu mỗi truy vấn có thể có khoảng hai triệu đoạn.

Nếu các truy vấn dùng chung một N nhưng nhiều cặp A,B,có thể cân nhắc giữ các đoạn thương cùng các tổng tích lũy để xử lý phần giao với miền truy vấn. Thiết kế đó dùng thêm bộ nhớ và cần xử lý đúng các đoạn bị cắt ở hai đầu.

Không có một tiền xử lý theo mọi N tự xuất hiện từ khung O(√N). Mối quan hệ giữa các truy vấn là thông tin cần khai thác riêng theo ràng buộc đề.

## 16. Những lỗi thường gặp

| Lỗi | Hậu quả hoặc cách sửa |
|---|---|
| Dùng r=N/l thay vì r=N/q | Nhầm giá trị thương với vị trí cuối của lớp thương |
| Lấy q từ một N rồi dùng biên của N khác | Không còn nhóm đúng các chỉ số có cùng thương |
| Không chặn r bởi B hoặc upper | Cộng cả các số hạng ngoài miền truy vấn |
| Dùng r-l cho đoạn đóng [l,r] | Thiếu một phần tử;độ dài phải là r-l+1 |
| Sau xử lý đoạn chỉ tăng l thêm1 | Dùng lại các chỉ số đã cộng và mất lợi ích nhảy đoạn |
| Cập nhật l=r thay vì r+1 | Đếm trùng điểm cuối và có thể không kết thúc ở đoạn một phần tử |
| Cho l>N rồi vẫn tính N/(N/l) | Thương bằng0 gây chia cho0 |
| N=0 nhưng vẫn cố tạo đoạn thương dương | Không có miền thương dương;trả0 hoặc xử lý g(0) theo hợp đồng |
| Dùng mỗi khối thương q như một số hạng | Quên nhân số lượng chỉ số hoặc tổng trọng số của đoạn |
| Tính tổng trọng số bằng vòng lặp từng i | Có thể quay về thời gian tuyến tính theo miền gốc |
| Tạo (l+r)*(r-l+1) trước rồi mới lấy modulo | Tích có thể vượt kiểu dù tổng modulo cuối nhỏ |
| Lấy dư tử cấp số cộng rồi chia nguyên cho2 | Có thể mất thông tin chia chính xác |
| Coi mọi trung gian đều không vượt N | Tổng thường có thể lớn hơn N,tổng có trọng số còn tăng theo N² |
| Nhân q thô với một số dư gần10^9 | Có thể vượt long long nếu q tới10^12;giảm q trước |
| Nhóm hai thương nhưng chỉ dùng một biên | Thương còn lại có thể đổi trước khi hết đoạn |
| Dùng O(√N) để kết luận mọi Q truy vấn đều đủ nhanh | Cần cộng theo toàn bộ số truy vấn và công việc từng đoạn |

### Biên phải phải là một chỉ số không nhỏ hơn l

Với q=N/l>0,r=N/q luôn thỏa r>=l. Nếu tự sửa công thức mà thu được r<l,trước hết kiểm tra q và N có cùng miền hay không,có bị giảm modulo trước khi lấy biên hay không.

Biên phụ thuộc thương nguyên **thật**,không phụ thuộc q modulo MOD. Phải tính q,r theo N gốc,trước khi giảm q chỉ để tính đóng góp modulo.

Ví dụ q lớn hơn MOD có thể có phần dư0. Dùng phần dư đó trong r=N/q sẽ chia cho0 hoặc tạo một đoạn không liên quan. Việc đáp án lấy modulo không cho phép làm mất thông tin điều khiển vòng lặp.

### Không dừng vì thương vừa giảm một lần

Mỗi lần kết thúc một đoạn,thương ở vị trí kế tiếp phải nhỏ hơn. Đó là cách xác định tiến trình,bản thân việc giảm chưa có nghĩa hết tổng.

Vòng chỉ dừng khi đã vượt upper hoặc một tiêu chí kết thúc khác được chứng minh. Chẳng hạn thương1 còn có thể kéo dài tới N;phải cộng cả đoạn đó trước khi dừng.

### Hàm số chia khác dạng cần suy ra lại biên

Những biểu thức như floor(N/(i+c)),floor(N/i²) hoặc ceil(N/i) có thể có cách nhóm,nhưng không dùng nguyên r=N/q theo biến i mà bỏ qua mẫu số đã đổi.

Có thể đổi biến hoặc biến đổi đại số trong một số trường hợp. Hãy bắt đầu từ bất đẳng thức xác định cùng một giá trị,giải ra miền chỉ số rồi kiểm tra cận dương,tràn và tính liên tiếp trước khi viết vòng nhảy.
## 17. Tự tạo ca kiểm thử và đối chiếu

Các gợi ý dưới đây phục vụ quá trình luyện tập. Chúng chưa phải thông báo mã đã được biên dịch,đã chạy hoặc đã nhận Accepted từ hệ thống chấm.

### Các tổng nhỏ có thể tính bằng tay

Trong bảng,S là tổng thường,T là tổng có trọng số trước modulo. Mọi T ở đây còn nhỏ hơn MOD,nên cũng là kết quả theo modulo của bài.

| N | A | B | S | T | Điều được kiểm tra |
|---:|---:|---:|---:|---:|---|
| 0 | 1 | 10 | 0 | 0 | Không có thương dương |
| 1 | 1 | 1 | 1 | 1 | Một chỉ số có thương1 |
| 1 | 2 | 5 | 0 | 0 | Toàn miền nằm sau N |
| 6 | 1 | 6 | 14 | 33 | Nhiều độ dài đoạn |
| 9 | 1 | 9 | 23 | 69 | N là chính phương |
| 10 | 1 | 10 | 27 | 87 | Ví dụ toàn miền |
| 10 | 3 | 12 | 12 | 67 | Cắt đầu và bỏ đuôi thương0 |
| 10 | 4 | 4 | 2 | 8 | Một điểm nằm trong lớp thương2 |
| 10 | 4 | 5 | 4 | 18 | Cả một đoạn có hai chỉ số |
| 10 | 5 | 6 | 3 | 16 | Đi qua một chỗ đổi thương |
| 10 | 7 | 11 | 4 | 34 | Bắt đầu giữa lớp thương1 |
| 10 | 11 | 12 | 0 | 0 | Không chia cho thương0 |
| 12 | 1 | 12 | 35 | 127 | N có nhiều ước |

Nên thêm những N ở hai phía một chính phương:k²-1,k²,k²+1 với k nhỏ. Chúng kiểm tra cách các biên đổi khi đi qua miền gần căn bậc hai.

Chọn A hoặc B nằm đúng một biên thương,ngay trước biên và ngay sau biên. Một thuật toán đúng trên toàn [1,N] vẫn có thể sai khi phải cắt một lớp ở hai đầu truy vấn.

### Lời giải tham chiếu duyệt từng chỉ số

Với N,A,B nhỏ,đặt S=T=0 rồi duyệt i từ A tới B:

```text
q = N / i
S += q
T += i*q
```

Các giá trị được chọn đủ nhỏ để tổng và tích tham chiếu vừa kiểu. Sau đó lấy T modulo MOD nếu đang đối chiếu cùng định dạng đầu ra.

Lời giải tham chiếu không nhảy đoạn và không dùng r=N/q,nên độc lập với phần đang cần kiểm tra. Có thể thử mọi N trong một miền nhỏ và nhiều cặp A,B hợp lệ,kể cả B>N.

Không chỉ đối chiếu S mà bỏ T: một lỗi ở tổng cấp số cộng hoặc thứ tự lấy modulo có thể không ảnh hưởng tổng thường. Ngược lại,một lỗi cắt biên có thể làm cả hai sai cùng một hướng.

### Kiểm tra các đoạn được sinh

Trên dữ liệu nhỏ,ghi các bộ (l,r,q) mà vòng lặp tạo ra. Với mỗi bộ,cần có:

1. A<=l<=r<=min(B,N).
2. Q=N/l và q>0.
3. Mọi i trong [l,r] thỏa N/i=q.
4. Nếu r<min(B,N),thì N/(r+1)<q.
5. Đoạn kế tiếp bắt đầu đúng r+1.

Nếu A<=min(B,N),tổng các độ dài đoạn phải bằng min(B,N)-A+1. Nếu A lớn hơn giới hạn đó,danh sách đoạn phải rỗng.

Các q của những đoạn liên tiếp giảm nghiêm ngặt. Nếu hai đoạn kề có cùng q,việc chia đoạn chưa đi tới biên tối đa hoặc có một cận bị áp sai. Nếu đoạn chồng nhau hay có khe trống,kiểm tra bước l=r+1 trước khi xét công thức đóng góp.

Điều kiện ở mục4 chỉ kiểm tra khi r chưa bị cắt tại upper. Nếu r=upper,ngoài miền truy vấn thương có thể vẫn giữ nguyên thêm nhiều chỉ số,nhưng không cần xử lý chúng.

### Đối chiếu bằng hai cách đếm khác

Với tổng trên toàn [1,N],dùng công thức đối xứng cặp tích để so với tổng theo nhóm. Hai cách đều O(√N) nhưng tổ chức công việc khác nhau.

Trên N nhỏ,có thể còn tính tau(k) và sigma(k) bằng cách thử các ước của từng k rồi cộng lại:

\[
S(N)=\sum_{k=1}^{N}\tau(k),
\qquad T(N)=\sum_{k=1}^{N}\sigma(k).
\]

Đối chiếu này giúp xác nhận cả ý nghĩa tổng lẫn công thức trọng số. Nó không áp dụng nguyên cho một đoạn [A,B] của mẫu số nếu chưa đổi đúng miền k như đã giải thích.

Nếu kiểm tra tổng rất lớn có trọng số,chọn một công cụ số nguyên đủ rộng để tạo kết quả chuẩn. Không tính T đầy đủ bằng long long rồi `%` để làm tham chiếu cho một chương trình đã chủ động tránh chính phép tràn đó.

### Kiểm tra tổng cấp số cộng modulo riêng

Trên l,r nhỏ,so intervalSumModulo với tổng trực tiếp của các chỉ số. Thử số phần tử chẵn và lẻ,đoạn một phần tử,l+r chẵn và l+r lẻ.

Với đoạn một phần tử [x,x],kết quả phải bằng x%MOD. Với đoạn hai phần tử [x,x+1],tổng bằng2x+1,trong một miền kiểm tra mà phép tính này vừa kiểu.

Tổng của [l,r] phải bằng tổng hai phần [l,m] và [m+1,r] theo modulo,khi l<=m<r. Điều đó kiểm tra khả năng ghép các đoạn nhưng vẫn nên đi cùng kết quả trực tiếp trên miền nhỏ.

Có thể dùng một modulo nhỏ,lẻ hoặc chẵn,trong một bản kiểm tra riêng của hàm cấp số cộng để phát hiện việc chia nguyên sau lấy dư. Cách chia thừa số chẵn trước không yêu cầu modulo nguyên tố. Khi thay modulo,cần chọn miền sao cho phép nhân hai phần dư trong bản kiểm tra vẫn vừa kiểu.

### Các quan hệ giữa nhiều truy vấn

Với cùng N và A<=C<B:

\[
S_N(A,B)=S_N(A,C)+S_N(C+1,B),
\]

và tổng có trọng số giữ cùng quan hệ,chuẩn hóa theo modulo nếu cần. Đây là phép kiểm tra chia nhỏ miền nhưng không đổi các thương.

Nếu A=B=i,đáp án phải là N/i và i*(N/i) theo modulo. Khi i>N,cả hai bằng0.

Giữ N cố định và tăng B thêm1,tổng thường tăng đúng floor(N/(B+1)),tổng có trọng số tăng (B+1)*floor(N/(B+1)) theo modulo. Nếu B>=N,hai tổng không tăng nữa đối với g(q)=q.

Với tổng toàn miền,S(N)-S(N-1)=tau(N) cho N>=1; một cặp tích mới xuất hiện đúng khi tích bằng N. Tương tự,T(N)-T(N-1)=sigma(N). Với T theo modulo,đối chiếu hiệu đã chuẩn hóa,không so thứ tự lớn–nhỏ của các đại diện phần dư.

Khi tăng N,mỗi thương riêng không giảm nên tổng thường trên một đoạn cố định không giảm. Tổng **nguyên** có trọng số cũng không giảm,vì mọi trọng số i dương. Nhưng kết quả lấy modulo có thể giảm về mặt giá trị số khi đi qua MOD;không dùng tính đơn điệu của phần dư làm tiêu chí đúng.

### Kiểm tra cận kiểu và tổng khối lượng công việc

Thử N=A=B=10^12:chỉ có một thương1,tổng thường là1,tổng có trọng số là10^12 modulo MOD. Ca này kiểm tra chỉ số lớn nhưng không tạo nhiều đoạn.

Thử N=10^12,A=1,B=N để tạo nhiều đoạn hơn và đi tới cận tổng. Mọi q dùng để tính r vẫn phải là thương gốc;chỉ các thừa số trong đóng góp modulo mới được giảm.

Một ca có A rất lớn có thể chạy ít vòng,dù N cũng rất lớn. Không lấy một thời gian quan sát từ ca đó để suy ra hiệu năng trên toàn miền [1,N].

Nếu mở rộng cận tới giới hạn kiểu,kiểm tra thêm right+1,l+r,độ dài đoạn và tổng thường. Không chỉ nhìn vào hai phép chia trong cách tính biên rồi coi mọi phần mã xung quanh đã an toàn.

### Đọc phản hồi từ hệ thống chấm

Nếu bị Wrong Answer trên tổng thường,giữ một N nhỏ và in các đoạn để đối chiếu q,r,độ dài và phần phủ của miền. Nếu chỉ tổng có trọng số sai,kiểm tra công thức cấp số cộng,phép chia2 và nơi giảm từng thừa số trước khi nhân.

Nếu sai khi A>1,kiểm tra việc bắt đầu đúng A và chặn biên cuối. Nếu sai hoặc lỗi khi B>N hay N=0,kiểm tra không chạy N/q với q=0.

Nếu bị lỗi thực thi hoặc lặp không kết thúc,kiểm tra i=0,l=r thay vì r+1,kiểu có dấu của biến vòng và các phép tăng ở cận. Nếu sai chỉ ở số lớn,kiểm tra biểu thức trước `%` và kiểu của từng phép nhân.

Nếu bị Time Limit Exceeded,xem có tăng từng i,tính tổng trọng số bằng vòng lặp hoặc duyệt q qua mọi giá trị không xuất hiện hay không. Với nhiều truy vấn,cộng đúng số đoạn từng truy vấn trước khi kết luận kỹ thuật O(√N) đã đủ.

## 18. Câu hỏi tự kiểm tra

1. **Ở vị trí l,thương q được lấy bằng gì?** Q=N/l với N không âm,l dương.
2. **Với q>0,biên phải xa nhất của cùng thương là gì?** R=N/q,trước khi chặn bởi miền cần tính.
3. **Nếu miền chỉ tới B thì dùng biên nào?** Min(B,N/q),hoặc min(upper,N/q) nếu đã bỏ phần thương0.
4. **Vì sao mọi i trong [l,r] có cùng thương?** I>=l cho thương không lớn hơn q,còn i<=N/q cho thương không nhỏ hơn q.
5. **Sau khi xử lý một đoạn,đi tới đâu?** R+1,vị trí chưa được dùng đầu tiên.
6. **Có được tính N/q khi q=0 không?** Không.Phần thương0 phải được bỏ khi đóng góp bằng0 hoặc xử lý riêng theo hợp đồng.
7. **Vì sao số đoạn là O(√N)?** Có ít chỉ số không vượt căn,còn phía sau chỉ có ít thương dương không vượt căn.
8. **Một đoạn [l,r] góp gì vào tổng thường?** Q*(r-l+1).
9. **Với trọng số i,đại lượng cần thêm là gì?** Tổng chỉ số (l+r)*(r-l+1)/2,tính bằng cách không làm tràn trung gian.
10. **Có thể lấy dư tử cấp số cộng rồi chia nguyên cho2 không?** Không nói chung.Phải chia chính xác trước hoặc dùng một phép chia modulo hợp lệ với điều kiện riêng.
11. **Vì sao tổng có trọng số không dùng cùng cận kiểu với tổng thường?** Nó có thể tăng theo N²,trong khi tổng thường có cận nhỏ hơn nhiều trong miền đã chọn.
12. **Khi nhóm hai thương cùng lúc,biên phải là gì?** Min của cận miền và cả hai biên N/q_N,M/q_M.
13. **Có cần tính căn số thực trong vòng nhóm không?** Không.Căn chỉ phục vụ chứng minh số vòng;các biên được lấy bằng chia nguyên.
14. **Trọng số tùy ý có giữ thời gian O(√N) tự động không?** Không.Cần lấy tổng trọng số từng đoạn nhanh và cộng cả chi phí tiền xử lý trọng số.
15. **Tại sao không giảm q modulo trước khi tính r?** R cần thương thật;phần dư của q không còn mô tả lớp chỉ số và có thể bằng0.
16. **Nhiều truy vấn có cận tổng nào theo cách trực tiếp?** Tổng O(1+√N_j) trên từng truy vấn,cộng các phần công việc khác của bài.

Khi tối ưu một tổng có thương nguyên,hãy tìm miền chỉ số cùng giá trị,chứng minh biên và công thức đóng góp của cả đoạn. Cùng với cận cho số đoạn,trọng số và các phép toán trung gian,những yếu tố đó quyết định cách nhóm có thật sự giảm được toàn bộ công việc dưới ràng buộc đề hay không.