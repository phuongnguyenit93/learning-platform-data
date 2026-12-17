# Tính hoán vị, chỉnh hợp, tổ hợp và các biến thể chọn lặp

Những bài đếm chọn người, xếp vị trí, tạo mã hoặc phân phối vật giống nhau có thể dùng các công thức gần nhau nhưng đếm những đối tượng khác nhau. Chỉ thay một yêu cầu “có thứ tự” thành “không thứ tự” hoặc “không lặp” thành “được lặp” đã làm đáp án thay đổi.

Trong lập trình thi đấu, cần xác định đối tượng trước khi tối ưu cách tính. Sau đó mới chọn giai thừa, nghịch đảo giai thừa, lũy thừa nhanh hoặc một phương pháp tổ hợp khác theo ràng buộc.

Bài học phân biệt hoán vị, chỉnh hợp, tổ hợp và chọn lặp; giải thích các trường hợp rỗng; rồi xây chương trình C++17 trả lời nhiều loại truy vấn theo modulo1000000007. Giả thiết chỉ số giai thừa nhỏ hơn modulo được nêu rõ để không dùng phép chia modulo ngoài miền hợp lệ.

## 1. Hai câu hỏi để xác định mô hình đếm

Giả sử có n đối tượng phân biệt hoặc n loại đối tượng. Muốn tạo một kết quả có k phần tử, cần trả lời:

1. **Thứ tự có làm hai kết quả khác nhau không?** Chọn A rồi B có khác chọn B rồi A không?
2. **Một đối tượng hoặc một loại có được xuất hiện nhiều lần không?** Sau khi dùng A, có thể dùng A lần nữa không?

Với n đối tượng phân biệt ban đầu, bốn mô hình cơ bản là:

| Thứ tự | Chọn lặp | Đối tượng được đếm | Số cách |
|---|---|---|---|
| Có phân biệt | Không | Dãy k đối tượng khác nhau | A(n,k)=n!/(n-k)! khi k<=n |
| Không phân biệt | Không | Tập con k phần tử | C(n,k)=n!/(k!(n-k)!) khi k<=n |
| Có phân biệt | Có, mỗi vị trí tự do | Dãy k kí hiệu trong n lựa chọn | n^k |
| Không phân biệt | Có, số lượng mỗi loại không bị chặn | Đa tập k phần tử từ n loại | C(n+k-1,k) với n>=1 |

Hoán vị của n đối tượng phân biệt là trường hợp chọn đủ tất cả và xếp thứ tự: P(n)=n!=A(n,n).

Các công thức ở bảng cần các giả thiết k,n không âm cùng những ngoại lệ được giải thích bên dưới. Nếu nguồn có nhiều bản sao giống nhau nhưng số lượng bị giới hạn, chưa thuộc mô hình “được lặp không giới hạn” ở hàng cuối.

### Ví dụ cùng n=3,k=2

Có các kí hiệu A,B,C:

```text
Có thứ tự, không lặp:
AB AC BA BC CA CB                         => 6

Không thứ tự, không lặp:
{A,B} {A,C} {B,C}                         => 3

Có thứ tự, được lặp:
AA AB AC BA BB BC CA CB CC                => 9

Không thứ tự, được lặp:
AA AB AC BB BC CC                         => 6
```

Dòng cuối dùng thứ tự chữ để viết mỗi đa tập một lần; AB và BA là cùng một kết quả. AA vẫn được nhận vì có thể lấy hai bản sao của cùng loại A.

Không suy công thức bằng cách nhìn một vài đáp án nhỏ rồi ghép các kí hiệu n,k. Hãy nêu rõ hai kết quả nào được coi là bằng nhau theo đề.

## 2. Giai thừa và hoán vị

Với n>=1:

\[
n!=1\cdot2\cdots n.
\]

Quy ước0!=1. Một cách hiểu tổ hợp là có đúng một cách xếp tập rỗng: không đặt đối tượng nào. Quy ước này cũng làm các công thức tại biên hoạt động nhất quán.

Muốn xếp n đối tượng phân biệt vào n vị trí phân biệt, vị trí đầu có n cách chọn, vị trí thứ hai còn n-1 cách, tiếp tục tới vị trí cuối còn1 cách. Theo quy tắc nhân:

\[
P(n)=n(n-1)\cdots1=n!.
\]

Ví dụ ba người A,B,C có sáu thứ tự:

```text
ABC ACB BAC BCA CAB CBA
```

Nếu chỉ chọn một nhóm ba người mà không phân vai hoặc xếp vị trí, cả sáu thứ tự đó mô tả cùng một nhóm. Không dùng3! cho một câu hỏi chỉ có một tập ba người đã được xác định.

### Vị trí phân biệt là một giả thiết

Xếp vào hàng có vị trí đầu,thứ hai,... khác bài xếp vòng tròn mà các phép quay có thể được coi là cùng kết quả. Với n người phân biệt trên vòng tròn không đánh số chỗ và chỉ đồng nhất phép quay, công thức liên quan đến(n-1)!, không phải n!.

Nếu chỗ ngồi vòng tròn được đánh số, các phép quay có thể tạo kết quả khác. Không chọn công thức chỉ từ hình dạng “bàn tròn”; phải đọc quy tắc đồng nhất kết quả của đề.

Bài hoàn chỉnh phía sau chỉ đếm các dãy và các nhóm theo bảng cơ bản, không triển khai biến thể vòng tròn.

## 3. Chỉnh hợp: chọn không lặp và có thứ tự

Chọn k vị trí phân biệt từ n đối tượng, mỗi đối tượng dùng nhiều nhất một lần. Khi0<=k<=n:

\[
A(n,k)=n(n-1)\cdots(n-k+1)
      =\frac{n!}{(n-k)!}.
\]

Có đúng k thừa số ở tích đầu. Với k=0, tích rỗng bằng1, tương ứng một dãy rỗng.

Nếu k>n, không đủ đối tượng khác nhau để điền mọi vị trí nên A(n,k)=0. Không tính giai thừa của n-k khi nó âm.

### Ví dụ phân ba giải khác nhau

Có5 thí sinh, trao vàng,bạc,đồng cho3 người khác nhau. Vai trò các giải làm thứ tự có ý nghĩa:

\[
A(5,3)=5\cdot4\cdot3=60.
\]

Một người không được nhận hai giải, nên không có5 lựa chọn độc lập ở cả ba vị trí. Công thức5³=125 sẽ nhận thêm những kết quả vi phạm không lặp.

### Quan hệ với hoán vị

A(n,n)=n! vì xếp đủ n đối tượng. A(n,1)=n vì chỉ chọn một đối tượng. A(n,0)=1 kể cả n=0.

Các quan hệ này là những ca kiểm tra ngắn cho hàm chỉnh hợp. Tuy nhiên một hàm thỏa vài biên chưa chắc đúng mọi cặp n,k; vẫn cần đối chiếu dữ liệu nhỏ độc lập.

## 4. Tổ hợp: chọn không lặp và không phân biệt thứ tự

C(n,k), cũng viết bằng kí hiệu nhị thức, đếm tập con có k phần tử từ n đối tượng phân biệt:

\[
\binom nk=C(n,k)=\frac{n!}{k!(n-k)!},
\qquad0\le k\le n.
\]

Mỗi nhóm k phần tử có đúng k! cách sắp thành dãy, vì tất cả phần tử trong nhóm khác nhau. Do đó:

\[
A(n,k)=C(n,k)k!.
\]

Chia số dãy cho k! bỏ đúng việc phân biệt thứ tự và cho công thức trên.

### Ví dụ chọn một nhóm

Chọn3 người từ5 người để lập nhóm không có chức vụ:

\[
C(5,3)=\frac{5\cdot4\cdot3}{3\cdot2\cdot1}=10.
\]

Nếu sau đó phân ba chức vụ khác nhau cho chính ba người trong nhóm, có thêm3! cách, tổng10*6=60. Đó là cùng bài chỉnh hợp đã xét.

Không tự nhân thêm k! nếu đề vẫn chỉ hỏi nhóm không phân vai. Ngược lại, bỏ k! khi các vai trò khác nhau sẽ gộp những kết quả đáng lẽ phải phân biệt.

### Các biên và tính đối xứng

Với n>=0:

\[
C(n,0)=C(n,n)=1,
\qquad C(n,k)=0\text{ khi }k>n.
\]

Đặc biệt C(0,0)=1. Tập rỗng có đúng một tập con0 phần tử.

Chọn k phần tử tương đương chỉ ra n-k phần tử không chọn, nên:

\[
C(n,k)=C(n,n-k).
\]

Chọn một đối tượng đặc biệt trong n đối tượng rồi chia hai trường hợp có hoặc không lấy nó cho hệ thức Pascal:

\[
C(n,k)=C(n-1,k)+C(n-1,k-1),
\qquad1\le k<n.
\]

Tính đối xứng và Pascal giúp đối chiếu hàm tính tổ hợp. Pascal còn cho một phương pháp chỉ dùng cộng, phù hợp một số ràng buộc nơi phép chia modulo không sử dụng được.

## 5. Chọn lặp có thứ tự: dãy từ một bảng kí hiệu

Có n loại hoặc kí hiệu, tạo một dãy k vị trí. Mỗi vị trí được chọn độc lập một trong n kí hiệu, không có giới hạn tần suất và không có ràng buộc giữa các vị trí.

Theo quy tắc nhân:

\[
R(n,k)=n^k.
\]

Ví dụ mã dài3 dùng5 kí hiệu, cho phép lặp và phân biệt vị trí, có5³=125 mã.

Nếu các kí hiệu là chữ số và đề cấm chữ số0 ở đầu, vị trí đầu không còn n lựa chọn như những vị trí khác. Nếu cấm hai kí hiệu kề nhau bằng nhau, các lựa chọn cũng không độc lập theo công thức n^k. Phải đưa điều kiện đó vào mô hình trước khi tính.

### Dãy rỗng và nguồn rỗng

Một dãy có0 vị trí có đúng một cách tạo, kể cả khi n=0. Trong hợp đồng đếm này, dùng:

\[
R(n,0)=1\text{ với mọi }n\ge0,
\]

bao gồm giá trị0⁰ được hiểu là1 để biểu diễn số dãy rỗng. Đây là quy ước của bài đếm, không phải phát biểu về mọi ngữ cảnh giới hạn hoặc giải tích có biểu thức0⁰.

Nếu n=0,k>0, không có kí hiệu để điền vị trí nên kết quả0. Nếu n>=1,k có thể lớn hơn n mà vẫn có dãy, vì được phép lặp.

### Không chia n^k cho k! để lấy chọn lặp không thứ tự

Khi có lặp, mỗi đa tập không có cùng số cách sắp. Với hai kí hiệu A,B và k=2:

```text
AA có1 cách sắp.
AB có2 cách sắp:AB,BA.
BB có1 cách sắp.
```

Có4 dãy nhưng3 đa tập. Chia4 cho2! không cho3 vì các nhóm kết quả không có cùng kích thước. Công thức C(n,k)=A(n,k)/k! dựa vào các phần tử được chọn khác nhau, không chuyển nguyên sang mô hình có lặp.

## 6. Chọn lặp không thứ tự: đa tập và phương pháp sao–vạch

Có n loại, chọn tổng cộng k phần tử, mỗi loại được lấy bao nhiêu cũng được. Chỉ số lượng mỗi loại quan trọng, thứ tự lấy không quan trọng.

Gọi x_i là số phần tử loại i. Bài toán tương đương tìm số nghiệm nguyên không âm:

\[
x_1+x_2+\cdots+x_n=k.
\]

Với n>=1, biểu diễn k đơn vị bằng k ngôi sao và dùng n-1 vạch để chia chúng thành n nhóm. Nhóm được rỗng vì một loại có thể được chọn0 lần.

Có k+n-1 vị trí, chọn k vị trí đặt sao hoặc n-1 vị trí đặt vạch:

\[
H(n,k)=C(n+k-1,k)=C(n+k-1,n-1).
\]

### Ví dụ ba loại,chọn bốn phần tử

Với(A,B,C), số lượng(2,0,2) được mã hóa:

```text
**||**
```

Hai vạch đứng cạnh nhau biểu thị nhóm B rỗng. Các cách đặt vạch đầu hoặc cuối tương ứng loại đầu hoặc cuối có số lượng0, đều được phép.

Tổng số đa tập là:

\[
H(3,4)=C(6,4)=15.
\]

Nếu đề yêu cầu mỗi loại xuất hiện ít nhất một lần, không còn cho phép mọi nhóm rỗng và công thức phải đổi. Phần biến thể sẽ xét riêng điều kiện đó.

### Xử lý n=0 trước khi dùng công thức

Với0 loại và k=0, có đúng một lựa chọn rỗng. Với0 loại và k>0, không có cách chọn.

Vì vậy:

\[
H(0,0)=1,\qquad H(0,k)=0\text{ với }k>0.
\]

Không đưa n=0,k=0 vào C(n+k-1,k),vì chỉ số trên sẽ bằng-1 và nằm ngoài công thức giai thừa thông thường của bài.

Với n>=1,k=0,công thức cho C(n-1,0)=1,đúng với lựa chọn rỗng. Khi cài có thể trả1 ngay ở nhánh k=0 trước mọi phép tính chỉ số n+k-1.
## 7. Số đếm lớn: tách công thức nguyên và cách tính modulo

Giai thừa tăng nhanh. Trên signed64 bit,20! còn vừa long long,nhưng21! đã vượt miền dương của kiểu. Một số tổ hợp có thể còn nhỏ dù n! trong công thức đã rất lớn;ví dụ C(100,1)=100 không cho phép tính100! bằng long long rồi chia.

Không thực hiện những tích vượt kiểu trước,sau đó mới lấy modulo. Nếu đề chỉ yêu cầu phần dư,phải giữ các phép tính modulo ngay trong cách dựng.

### Phép chia trong công thức không phải toán tử `/` trên phần dư

Giả sử muốn C(n,k) theo modulo M. Nói chung không được lấy n!%M rồi chia nguyên cho(k!%M) và((n-k)!%M).

Ví dụ C(5,2)=10, theo modulo7 là3. Các giai thừa có phần dư5!=1,2!=2,3!=6. Phép chia nguyên1/2/6 cho0,không phải3.

Muốn dùng dạng giai thừa theo modulo,cần nhân các nghịch đảo của mẫu. Nghịch đảo của a modulo M>=2 tồn tại khi và chỉ khi gcd(a,M)=1.

Trong chương trình minh họa,MOD=1000000007 là số nguyên tố và mọi chỉ số giai thừa nhỏ hơn MOD. Vì không có thừa số nào từ1 tới chỉ số đó chia hết MOD,giai thừa không bằng0 modulo MOD và có nghịch đảo.

Đây là hai điều kiện riêng:modulo nguyên tố và chỉ số giai thừa nhỏ hơn modulo. Không bỏ điều kiện thứ hai khi n hoặc n+k-1 có thể lớn.

## 8. Tiền xử lý factorial và inverse factorial

Đặt F[i]=i! modulo MOD và I[i]=(i!)^(-1) modulo MOD,với0<=i<=U<MOD. Xây:

\[
F[0]=1,\qquad F[i]=F[i-1]\,i\bmod MOD.
\]

Vì MOD nguyên tố và F[U] khác0,định lý Fermat nhỏ cho:

\[
I[U]=F[U]^{MOD-2}\bmod MOD.
\]

Sau đó đi i từ U xuống1:

\[
I[i-1]=I[i]\,i\bmod MOD.
\]

Vì i!=i*(i-1)!,nhân nghịch đảo i! với i cho nghịch đảo(i-1)!. Chỉ cần một lũy thừa nhanh,không cần tính riêng một nghịch đảo bằng lũy thừa cho mỗi i.

Sau tiền xử lý:

\[
A(n,k)=F[n]I[n-k]\bmod MOD,
\]

\[
C(n,k)=F[n]I[k]I[n-k]\bmod MOD,
\]

khi0<=k<=n<=U. Nếu k>n,trả0 trước khi truy cập n-k.

Hoán vị lấy F[n]. Chọn lặp không thứ tự dùng C(n+k-1,k) sau các nhánh n=0,k=0. Chọn lặp có thứ tự dùng lũy thừa nhanh n^k modulo MOD,không cần lấy giai thừa của n+k.

### Tính đúng độ dài bảng cần dùng

Chỉ nhìn max n trong đầu vào chưa đủ cho H(n,k). Với n=5,k=3,công thức cần giai thừa tới7. Với n=k=1000000,chỉ số trên là1999999.

Đọc các truy vấn rồi lấy U lớn nhất trong mọi chỉ số giai thừa thật sự cần dùng. Các nhánh chọn rỗng hoặc không có loại không cần tạo một chỉ số âm.

Trong bài hoàn chỉnh,n,k<=10^6 nên U không vượt1999999,nhỏ hơn nhiều MOD. Mảng kích thước U+1 giữ đủ ô F[U] và I[U].

### Kiểu số trong từng phép nhân

F[i],I[i] đều nhỏ hơn MOD. Tích hai phần dư nhỏ hơn(MOD-1)²,vừa long long64 bit có dấu. Sau mỗi tích lấy modulo trước khi nhân tiếp một phần dư thứ ba.

Không viết F[n]*I[k]*I[n-k]%MOD mà không giảm giữa hai phép nhân:ba thừa số gần10^9 có thể tạo tích cỡ10^27. Có thể dùng:

```cpp
long long value = F[n] * I[k] % MOD;
value = value * I[n - k] % MOD;
```

Nếu các mảng được lưu bằng int,phải đưa phép nhân sang long long trước khi đánh giá,chẳng hạn1LL*F[n]*I[k]. Kiểu biến nhận kết quả không tự sửa một phép nhân int đã tràn.

## 9. Bài toán hoàn chỉnh: năm loại truy vấn đếm

Có Q truy vấn thuộc các loại sau. Mỗi kết quả được in modulo1000000007.

| Loại | Định dạng | Số cách cần tính |
|---|---|---|
| P | `P n` | Xếp n đối tượng phân biệt thành một hàng:n! |
| A | `A n k` | Chọn k đối tượng khác nhau,có thứ tự |
| C | `C n k` | Chọn k đối tượng khác nhau,không thứ tự |
| R | `R n k` | Tạo dãy k vị trí từ n kí hiệu,được lặp |
| H | `H n k` | Chọn đa tập k phần tử từ n loại,được lặp không giới hạn |

Các quy ước rỗng:

- P(0)=1.
- A(n,0)=C(n,0)=R(n,0)=H(n,0)=1 với n>=0.
- A(n,k)=C(n,k)=0 khi k>n.
- R(0,k)=H(0,k)=0 khi k>0.

Ràng buộc:

\[
1\le Q\le200000,\qquad0\le n,k\le10^6.
\]

Truy vấn P chỉ có n,không đọc thêm k. Ngân sách bộ nhớ minh họa là128 MiB. Mọi loại truy vấn đều đúng một trong năm kí hiệu đã định nghĩa,không có đầu vào số âm.

### Dữ liệu vào và ra

Dòng đầu chứa Q. Q dòng tiếp theo chứa truy vấn theo định dạng tương ứng. In Q dòng,mỗi dòng là một đại diện trong[0,1000000007) cho số cách của truy vấn.

Ví dụ vào:

```text
12
P 0
P 5
A 5 3
C 5 3
R 5 3
H 5 3
A 3 5
C 3 5
R 0 0
R 0 3
H 0 0
H 0 3
```

Ví dụ ra:

```text
1
120
60
10
125
35
0
0
1
0
1
0
```

Năm truy vấn với n=5 cho thấy các đối tượng khác nhau:n! là120,dãy3 phần tử không lặp là60,nhóm3 không lặp là10,dãy có lặp là125 và đa tập3 phần tử từ5 loại là35.

## 10. Cài đặt C++17 đầy đủ

```cpp
#include <algorithm>
#include <iostream>
#include <vector>
using namespace std;

constexpr long long MOD = 1000000007LL;

long long powerModulo(long long base, long long exponent) {
    base %= MOD;
    long long result = 1;
    while (exponent > 0) {
        if (exponent & 1LL) {
            result = result * base % MOD;
        }
        base = base * base % MOD;
        exponent /= 2;
    }
    return result;
}

class Combinatorics {
private:
    vector<long long> factorial;
    vector<long long> inverseFactorial;

public:
    explicit Combinatorics(int limit)
        : factorial(limit + 1, 1), inverseFactorial(limit + 1, 1) {
        // Hop dong: 0 <= limit < MOD.
        for (int i = 1; i <= limit; ++i) {
            factorial[i] = factorial[i - 1] * i % MOD;
        }
        inverseFactorial[limit] = powerModulo(factorial[limit], MOD - 2);
        for (int i = limit; i >= 1; --i) {
            inverseFactorial[i - 1] = inverseFactorial[i] * i % MOD;
        }
    }

    long long permutations(int n) const {
        return factorial[n];
    }

    long long arrangements(int n, int k) const {
        if (k > n) {
            return 0;
        }
        return factorial[n] * inverseFactorial[n - k] % MOD;
    }

    long long combinations(int n, int k) const {
        if (k > n) {
            return 0;
        }
        long long value = factorial[n] * inverseFactorial[k] % MOD;
        return value * inverseFactorial[n - k] % MOD;
    }

    long long multisets(int typeCount, int chosenCount) const {
        if (chosenCount == 0) {
            return 1;
        }
        if (typeCount == 0) {
            return 0;
        }
        return combinations(typeCount + chosenCount - 1, chosenCount);
    }
};

struct Query {
    char type;
    int n;
    int k = 0;
};

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int queryCount;
    if (!(cin >> queryCount)) {
        return 0;
    }
    vector<Query> queries(queryCount);
    int factorialLimit = 0;

    for (Query& query : queries) {
        cin >> query.type >> query.n;
        if (query.type != 'P') {
            cin >> query.k;
        }

        if (query.type == 'P' || query.type == 'A' || query.type == 'C') {
            factorialLimit = max(factorialLimit, query.n);
        } else if (query.type == 'H' && query.n > 0 && query.k > 0) {
            factorialLimit = max(factorialLimit, query.n + query.k - 1);
        }
    }

    Combinatorics counter(factorialLimit);
    for (const Query& query : queries) {
        long long answer = 0;
        if (query.type == 'P') {
            answer = counter.permutations(query.n);
        } else if (query.type == 'A') {
            answer = counter.arrangements(query.n, query.k);
        } else if (query.type == 'C') {
            answer = counter.combinations(query.n, query.k);
        } else if (query.type == 'R') {
            answer = powerModulo(query.n, query.k);
        } else if (query.type == 'H') {
            answer = counter.multisets(query.n, query.k);
        }
        cout << answer << '\n';
    }
    return 0;
}
```

### Các hàm nhận số không âm và chỉ số đã lập bảng

Arrangements và combinations tách k>n trước khi dùng n-k. Vì đầu vào của bài không âm,không có truy cập với k âm. Nếu mở API nhận một k có thể âm,cần bổ sung nhánh đó trước khi dùng bảng.

Multisets xử lý chosenCount=0 trước,typeCount=0 sau. Cách sắp nhánh trả đúng H(0,0)=1 mà không tính typeCount+chosenCount-1=-1.

PowerModulo khởi tạo result=1,nên k=0 trả1,kể cả n=0. Đây đúng với quy ước đếm dãy rỗng. Modulo cố định lớn hơn1 nên giá trị1 đã nằm trong miền chuẩn.

FactorialLimit có thể bằng0,nếu chỉ có truy vấn R hoặc các nhánh H rỗng. Hai mảng vẫn có một ô ở chỉ số0,nghịch đảo của0!=1 được tính đúng và vòng đi xuống không chạy.

### Vì sao mọi chỉ số giai thừa đủ nhỏ hơn modulo?

Truy vấn P,A,C chỉ cần chỉ số tối đa n<=10^6. Truy vấn H cần n+k-1 khi cả hai dương,chỉ số đó không vượt1999999. R không dùng giai thừa.

Vì vậy factorialLimit<MOD và factorial[factorialLimit] khác0 modulo MOD. Nghịch đảo bằng lũy thừa MOD-2 có giả thiết đúng;không chỉ dựa vào việc MOD là một số nguyên tố phổ biến.

### Chứng minh tính đúng của chương trình

Các công thức đếm được suy ra từ quy tắc nhân,việc chia các thứ tự của một tập khác nhau và song ánh sao–vạch. Các nhánh biên nhận đúng một cấu hình rỗng hoặc0 khi không đủ lựa chọn.

Dãy factorial được dựng đúng bằng truy hồi giai thừa theo modulo. Nghịch đảo giai thừa cuối đúng theo Fermat,và bước đi xuống giữ quan hệ là nghịch đảo của giai thừa tại mỗi chỉ số.

Mỗi hàm A,C thay phép chia nguyên của công thức bằng nhân nghịch đảo tồn tại,nên trả đúng lớp dư của số đếm. H quy về C với đúng tham số,R được lũy thừa nhị phân và P lấy trực tiếp giai thừa. Vì vậy từng truy vấn được trả đúng theo mô hình đã định nghĩa.

### Thời gian và bộ nhớ

Gọi U là factorialLimit,Q_R là số truy vấn R. Tiền xử lý mất O(U+log MOD):hai lượt tuyến tính cùng một lần tính nghịch đảo bằng lũy thừa nhanh.

P,A,C,H trả O(1) mỗi truy vấn. R với số mũ k mất O(1+log(k+1)). Tổng có thể viết:

\[
O\left(U+\log MOD+Q+
\sum_{\text{truy vấn R}}\log(k+1)\right).
\]

Không ghi toàn bộ truy vấn O(1) chỉ vì các hàm tổ hợp có bảng sẵn;phần chọn lặp có thứ tự trong mã vẫn tính lũy thừa nhanh riêng.

Hai mảng giai thừa dùng O(U),mảng truy vấn dùng O(Q),tổng bộ nhớ O(U+Q). Nếu long long8 byte,vùng giai thừa ở cận khoảng2 triệu ô mỗi mảng dùng gần32 MB thập phân,ngoài truy vấn và vùng phụ trợ.

Mã không tính giai thừa theo số nguyên đầy đủ và không giữ các đối tượng được đếm. Nó chỉ tính phần dư,bởi đề đã yêu cầu chính dạng đầu ra đó.
## 11. Hoán vị khi một số phần tử giống nhau

Nếu đã có tổng cộng n phần tử, trong đó c1 phần tử loại1 giống nhau, c2 phần tử loại2 giống nhau,..., và:

\[
c_1+c_2+\cdots+c_t=n,
\]

số cách sắp thành hàng phân biệt theo dãy loại là:

\[
\frac{n!}{c_1!c_2!\cdots c_t!}.
\]

Có thể tạm gắn nhãn riêng cho mọi bản sao để có n! cách. Sau đó, đổi chỗ các nhãn trong cùng loại không thay nội dung dãy. Mỗi dãy loại có đúng tích c_i! cách gắn những nhãn đó, nên phép chia loại bỏ đúng phần đếm trùng.

### Ví dụ `BANANA`

Có6 kí tự, gồm3 chữ A,2 chữ N và1 chữ B. Số dãy kí tự khác nhau khi dùng hết chúng là:

\[
\frac{6!}{3!2!1!}=60.
\]

Không phải6!=720 vì các chữ A hoặc N giống nhau về nội dung. Cũng không phải3^6=729 vì số lượng từng loại đã cố định; một dãy toàn A không được phép.

Với `AAB`, chỉ có ba dãy AAB,ABA,BAA. Công thức3!/2!=3 trả đúng. Đây là ca ngắn để đối chiếu việc xử lý bản sao giống nhau.

### Khác chọn lặp có thứ tự

N^k đếm mọi dãy độ dài k khi có n loại, không cố định số lần mỗi loại xuất hiện. Công thức đa thức ở trên đếm dãy khi các tần suất c_i đã được cố định.

Nếu cộng số dãy n!/(c1!...ct!) trên mọi bộ tần suất không âm có tổng n, sẽ thu tất cả các dãy độ dài n từ t kí hiệu. Nhưng một truy vấn chỉ cho phép đúng một bộ tần suất không được thay bằng t^n.

Chọn lặp không thứ tự cũng khác: mỗi bộ tần suất chỉ là một kết quả, không được nhân thêm số cách xếp nó. Cùng một nguồn loại có thể dẫn tới ba bài khác nhau: đếm bộ tần suất, đếm dãy với tần suất tự do hoặc đếm dãy với tần suất cố định.

### Phân nhóm có nhãn và kích thước cho trước

Có n người phân biệt, chia vào t nhóm có tên riêng với kích thước c1,...,ct. Chọn người cho từng nhóm lần lượt cho:

\[
C(n,c_1)C(n-c_1,c_2)\cdots
=\frac{n!}{c_1!\cdots c_t!}.
\]

Công thức giống hoán vị các bản sao nhưng song ánh đếm khác. Ví dụ6 người chia vào ba đội có tên A,B,C, mỗi đội2 người, có6!/(2!2!2!)=90 cách.

Nếu các nhóm không có nhãn, phải xem những phép hoán đổi nhóm nào được coi là cùng kết quả. Không tự chia cho t! trong mọi bài, đặc biệt khi kích thước nhóm hoặc các điều kiện giữa nhóm khác nhau.

## 12. Các biến thể chọn lặp có điều kiện

### Mỗi loại phải được chọn ít nhất một lần

Với n>=1, yêu cầu x_i>=1 và tổng x_i=k. Đặt y_i=x_i-1>=0 thì:

\[
y_1+\cdots+y_n=k-n.
\]

Nếu k<n, không có nghiệm. Nếu k>=n, số nghiệm bằng:

\[
C(k-1,n-1).
\]

Ví dụ3 loại, chọn4 phần tử và loại nào cũng xuất hiện, chỉ có các bộ số lượng(2,1,1),(1,2,1),(1,1,2), tổng3 cách. Công thức cho C(3,2)=3.

Nếu cho phép thiếu một loại, H(3,4)=15. Hai đáp án khác nhau vì điều kiện mỗi loại xuất hiện đã thay đổi miền nghiệm, không phải do hai cách cài cùng một công thức.

### Mỗi loại có một mức tối thiểu riêng

Nếu x_i>=a_i với a_i không âm, đặt y_i=x_i-a_i. Phần còn cần phân phối là:

\[
k'=k-\sum_i a_i.
\]

Với n>=1, nếu k'<0 thì không có cách. Nếu k'>=0, số cách là C(k'+n-1,n-1), với giả thiết không có giới hạn trên bổ sung.

Phải tính tổng các mức tối thiểu theo kiểu đủ rộng. Nếu tổng đã vượt k, có thể kết luận không có nghiệm, nhưng vẫn đọc đủ đầu vào của truy vấn theo định dạng.

Nếu n=0, xử lý lại trường hợp tổng rỗng: chỉ có nghiệm khi tổng cần phân phối bằng0. Không đưa n-1=-1 vào hàm tổ hợp thông thường.

### Giới hạn trên: không còn là chọn lặp không giới hạn

Nếu mỗi loại i chỉ được lấy tối đa b_i, phải thêm điều kiện x_i<=b_i. Công thức H(n,k) không tự loại những bộ lấy quá nhiều một loại.

Ví dụ hai loại A,B, chọn2 phần tử nhưng chỉ có một bản sao A. Đa tập AA không hợp lệ; chỉ còn AB,BB nếu B có ít nhất hai bản sao. Dùng H(2,2)=3 sẽ đếm thừa AA.

Với cùng một giới hạn b cho mọi loại, n>=1, có thể dùng bao hàm loại trừ để đếm nghiệm0<=x_i<=b. Khi chọn j loại vi phạm x_i>=b+1, bớt trước b+1 đơn vị ở mỗi loại được chọn. Công thức là:

\[
\sum_{j=0}^{\min(n,\lfloor k/(b+1)\rfloor)}
(-1)^j C(n,j)
C\bigl(k-j(b+1)+n-1,n-1\bigr).
\]

Ví dụ n=3,k=4,b=2: bắt đầu15 nghiệm không âm, trừ3*C(3,2)=9 nghiệm có một loại nhận ít nhất3 đơn vị, không thể có hai loại cùng nhận ít nhất3. Còn6 nghiệm.

Những bộ đó là các hoán vị theo tọa độ của(2,2,0) và(2,1,1), mỗi dạng3 cách. Đây là cách đối chiếu nhỏ cho công thức có giới hạn.

Với các b_i khác nhau, một cách tổng quát là quy hoạch động theo số loại đã xét và tổng số phần tử đã chọn. Cận thời gian phụ thuộc cách gộp các lựa chọn hoặc tối ưu bằng tổng tiền tố. Chương trình năm truy vấn của bài chỉ giải mô hình không giới hạn, chưa cài những biến thể có giới hạn trên này.

## 13. Tránh nhầm bản sao vật lý với loại giống nhau

Giả sử có hai viên đỏ R1,R2 và hai viên xanh B1,B2. Nếu các viên mang nhãn riêng, chọn2 viên là C(4,2)=6 tập con vật lý.

Nếu chỉ ghi số lượng theo màu, có ba kết quả RR,RB,BB. Các kết quả đó có số bản sao vật lý khác nhau:RR có1 cách chọn,RB có4 cách,BB có1 cách.

Không thể lấy6 rồi chia đều cho một hằng số để nhận3 trong mọi bài; số cấu hình bị gộp không đồng đều. Đây cũng là lý do chọn lặp không thứ tự không được suy bằng cách chia n^k cho k!.

### Khi cần vừa số lượng loại vừa lựa chọn vật lý

Nếu loại i có c_i vật phân biệt và quyết định lấy x_i vật của loại đó, số lựa chọn vật lý cho bộ số lượng đó là:

\[
\prod_i C(c_i,x_i).
\]

Muốn đếm mọi nhóm có tổng k vật, cần cộng trên các bộ x_i hợp lệ có tổng k. Nếu mọi vật đều phân biệt và không có điều kiện khác, tổng đó bằng C(sum c_i,k).

Một công thức sao–vạch chỉ đếm các bộ số lượng. Nó không tự nhân các lựa chọn vật lý bên trong từng bộ; ngược lại, một bài chỉ phân biệt màu không được tính các nhãn vật lý không tồn tại trong yêu cầu.

### Vai trò có thể bị ràng buộc khác nhau

Nhân C(n,k) với k! đúng khi sau khi chọn mỗi nhóm, mọi cách phân k phần tử vào k vai trò khác nhau đều được phép.

Nếu vị trí đầu cấm một người, một số vai trò yêu cầu chuyên môn hoặc những người được chọn phải tránh đứng cạnh nhau, số thứ tự hợp lệ có thể khác nhau giữa các nhóm. Không tự nhân một k! chung trước khi kiểm tra các điều kiện đó.

Một cách giải thích công thức tốt phải nêu được đối tượng nào được chọn trước và với mỗi lựa chọn có đúng bao nhiêu bước hoàn thiện. Quy tắc nhân cần số cách bước sau được tính đúng, không chỉ cần chia lời giải thành hai câu.

## 14. Khi bảng giai thừa theo modulo không dùng được nguyên trạng

### Chỉ số giai thừa chạm modulo nguyên tố

Nếu n>=p với p nguyên tố, n! bằng0 modulo p. Nó không có nghịch đảo. Trong công thức C(n,k), các giai thừa ở mẫu cũng có thể chứa p, và việc rút gọn những thừa số đó không được thực hiện chỉ bằng các phần dư0.

Ví dụ C(6,1)=6≡1 modulo5, nhưng6! và5! đều bằng0 modulo5. Cách nhân inverse factorial của một lớp0 không định nghĩa được kết quả đúng này.

Tương tự, với chọn lặp, n và k riêng đều có thể nhỏ hơn p nhưng n+k-1 lại không nhỏ hơn p. Phải kiểm tra **mọi chỉ số giai thừa phát sinh**, không chỉ n của dạng tổ hợp không lặp.

Ở bài hoàn chỉnh, U<=1999999<p nên tránh được tình huống đó. Nếu đổi ràng buộc hoặc modulo, cần chọn một phương pháp khác theo miền, như đếm số mũ của p trong giai thừa hoặc một công thức tổ hợp phù hợp; không chỉ tăng kích thước vector rồi giữ phép nghịch đảo cũ.

### Modulo hợp số

Với M hợp số, một giai thừa khác0 modulo M vẫn có thể không có nghịch đảo. Điều kiện là gcd(giai thừa,M)=1, không chỉ khác0.

Chẳng hạn2! có phần dư2 modulo8, nhưng2 không khả nghịch. Vậy “mọi chỉ số nhỏ hơn M” chưa đủ cho bảng inverse factorial ở một modulo hợp số.

Pascal chỉ dùng cộng nên tính C(n,k) theo bất kỳ modulo dương nào mà không cần inverse. Nếu n nhỏ, có thể xây cả bảng O(n²) hoặc giữ một hàng với cận thích hợp. Với n lớn hoặc nhiều truy vấn khác, cần đánh giá một phương pháp theo ràng buộc cụ thể.

Không dùng công thức mũ M-2 cho inverse trong mọi modulo. Mã của bài dùng nó vì MOD nguyên tố đã cố định và đối số khác0, không vì phép chia modulo nói chung là một lũy thừa như vậy.

### Đầu ra chính xác thay vì modulo

Nếu đề yêu cầu số đếm nguyên đầy đủ, các phần dư không đủ khôi phục nó. Với n nhỏ có thể dùng kiểu số nguyên máy sau khi chứng minh cận; với n lớn có thể cần số nguyên tùy ý hoặc một biểu diễn được đề cho phép.

Tính C(n,k) chính xác bằng tích–chia tuần tự cần giữ tính chia hết và cận của các tích trung gian. Một kết quả nhỏ không bảo đảm mọi công thức có n! đều thực hiện được bằng cùng kiểu.

Chọn phương pháp số học sau khi đã biết đúng công thức tổ hợp. Công thức sai không được sửa bằng số nguyên lớn, và công thức đúng cũng chưa đủ khi phép tính trên kiểu máy bị tràn.

## 15. Những lỗi thường gặp

| Lỗi | Hậu quả hoặc cách sửa |
|---|---|
| Chọn C(n,k) cho các vai trò phân biệt | Gộp các thứ tự khác nhau; xem chỉnh hợp nếu mọi phân vai đều được phép |
| Chọn A(n,k) cho một nhóm không có vai trò | Đếm mỗi nhóm k! lần |
| Dùng n^k dù một người chỉ được lấy một lần | Nhận những dãy vi phạm điều kiện không lặp |
| Dùng C(n+k-1,k) khi có giới hạn số bản sao | Đếm thêm các bộ vượt số lượng cho phép |
| Chia n^k cho k! để đếm đa tập | Mỗi đa tập có số cách sắp khác nhau khi có phần tử trùng |
| Dùng n! cho các kí tự giống nhau | Đếm nhiều lần các thứ tự có cùng nội dung |
| Nhận k>n vào bảng n-k | Truy cập chỉ số âm thay vì trả0 cho chọn không lặp |
| Đặt kết quả chọn0 phần tử bằng0 | Bỏ cấu hình rỗng duy nhất |
| Tính n+k-1 ở n=k=0 rồi truy cập bảng | Chỉ số âm; xử lý chọn rỗng trước |
| Chỉ lập bảng tới max n | H(n,k) có thể cần giai thừa tới n+k-1 |
| Tính inverse cho mỗi factorial bằng powmod riêng | Tốn thêm hệ số log MOD có thể tránh bằng một lượt đi xuống |
| Chia nguyên các phần dư giai thừa | Không thực hiện đúng phép chia modulo |
| Có modulo nguyên tố nhưng bảng chạm chỉ số p | Factorial có thể bằng0 và không nghịch đảo được |
| Nhân ba phần dư rồi mới lấy modulo | Trung gian có thể vượt long long |
| So kết quả modulo để suy số cách nào lớn hơn | Lấy modulo không giữ thứ tự số nguyên |

Khi kết quả sai, tách hai tầng: đối tượng đếm có đúng không và cách tính công thức có đúng trên miền số không. Nếu ngay với n=3,k=2 đã dùng sai một trong bốn mô hình, tối ưu factorial sẽ không sửa được đáp án.

Ngược lại, nếu liệt kê nhỏ cho đúng công thức nhưng sai ở cận lớn, ưu tiên xem giới hạn bảng, inverse của0, kiểu phép nhân và những nhánh ngoại lệ trước khi đổi mô hình đếm.
## 16. Dùng các số đếm trong xác suất

Công thức xác suất bằng số kết quả thuận lợi chia tổng số kết quả chỉ dùng trực tiếp khi các kết quả ở không gian mẫu được chọn là đồng khả năng.

Ví dụ rút độc lập hai lần từ hai kí hiệu A,B, mỗi kí hiệu có xác suất1/2 ở mỗi lần. Bốn dãy AA,AB,BA,BB có xác suất bằng nhau là1/4.

Nếu chỉ ghi đa tập, có ba kết quả AA,AB,BB, nhưng chúng không đồng khả năng. Đa tập AB gộp hai dãy AB,BA nên có xác suất1/2, còn AA và BB mỗi loại1/4.

Vì vậy không lấy1/H(2,2)=1/3 làm xác suất của mỗi đa tập trong phép rút độc lập này. H(2,2) đếm đúng số đa tập nhưng không mô tả trọng số xác suất mà cơ chế rút tạo ra.

### Mẫu số phải theo đúng cơ chế chọn

Nếu chọn đều một tập con k người từ n người, không gian mẫu có C(n,k) phần tử đồng khả năng. Nếu trao k vai trò phân biệt bằng các lượt chọn không lặp đồng đều, không gian mẫu là các dãy có A(n,k) phần tử.

Có thể hai mô hình cho cùng một sự kiện khi đã gộp đối xứng đúng, nhưng phải giải thích vì sao số cấu hình được gộp bằng nhau. Không chỉ đổi mẫu số giữa C,A,n^k và H vì các kí hiệu trông có liên quan.

Nếu một đề yêu cầu xác suất dưới dạng modulo, còn phải có phép chia modulo hợp lệ cho biểu thức đã chọn. Một phân số xác suất đúng trên số hữu tỉ chưa bảo đảm mẫu số có nghịch đảo theo mọi modulo; cần kiểm tra giả thiết của đề hoặc cách rút gọn và biểu diễn phù hợp.

Bài hoàn chỉnh chỉ in các số đếm theo modulo, chưa thực hiện bước tính xác suất. Không diễn giải một số dư lớn hoặc nhỏ là một xác suất thực lớn hoặc nhỏ.

## 17. Tự tạo ca kiểm thử và đối chiếu

Các gợi ý dưới đây phục vụ quá trình luyện tập. Chúng chưa phải thông báo mã đã được biên dịch, đã chạy hay đã nhận Accepted.

### Các ca biên cho năm loại truy vấn

| Truy vấn | Đáp án nguyên | Điều được kiểm tra |
|---|---:|---|
| P(0) | 1 | Hoán vị rỗng |
| P(4) | 24 | Dùng đủ các đối tượng phân biệt |
| A(0,0) | 1 | Dãy rỗng không lặp |
| A(0,1) | 0 | Không đủ đối tượng |
| A(3,2) | 6 | Có thứ tự và không lặp |
| A(3,4) | 0 | K vượt n |
| C(0,0) | 1 | Tập con rỗng của tập rỗng |
| C(5,0) | 1 | Chọn0 phần tử |
| C(5,5) | 1 | Chọn tất cả |
| C(3,2) | 3 | Bỏ phân biệt thứ tự |
| C(3,4) | 0 | Không tạo chỉ số n-k âm |
| R(0,0) | 1 | Quy ước một dãy rỗng |
| R(0,2) | 0 | Không có kí hiệu cho vị trí dương |
| R(2,3) | 8 | K có thể lớn hơn n khi được lặp |
| H(0,0) | 1 | Không tạo chỉ số trên-1 |
| H(0,2) | 0 | Không có loại để chọn |
| H(1,5) | 1 | Mọi phần tử đều cùng một loại |
| H(3,2) | 6 | Đa tập khác tập con |
| H(3,4) | 15 | Cần bảng tới n+k-1=6 |

Mọi đáp án trong bảng nhỏ hơn MOD nên cũng là đáp án đầu ra của chương trình. Dùng cùng n=3,k=2 cho bốn mô hình để thấy rõ các giá trị6,3,9,6; hai đáp án cùng bằng6 ở một ví dụ không có nghĩa hai mô hình tương đương.

Thử một bộ truy vấn chỉ có R, một bộ chỉ có H(0,k) và H(n,0), để kiểm tra factorialLimit=0. Thử H với n,k cùng gần cận để kiểm tra độ dài bảng phát sinh lớn hơn max n.

### Liệt kê đối tượng làm lời giải tham chiếu

Với n,k nhỏ, có thể đếm trực tiếp theo định nghĩa:

- P: liệt kê các hoán vị của n nhãn khác nhau, tính cả một hoán vị rỗng khi n=0.
- A: sinh dãy độ dài k, đánh dấu nhãn đã dùng để không lặp.
- C: sinh các chỉ số tăng nghiêm ngặt i1<i2<...<ik trong miền n nhãn.
- R: sinh mọi dãy k vị trí, mỗi vị trí chọn một trong n kí hiệu.
- H: sinh các bộ số lượng không âm có n tọa độ và tổng k, hoặc các dãy nhãn không giảm.

Các cách liệt kê C,H dùng một quy tắc chuẩn hóa để mỗi nhóm không thứ tự xuất hiện đúng một lần. Nếu sinh mọi thứ tự rồi chỉ chia số lượng bằng một hằng số tùy ý, bộ tham chiếu có thể lặp lại chính lỗi mô hình cần phát hiện.

Khi k=0, thủ tục sinh phải ghi nhận một cấu hình hoàn tất ngay từ đầu. Nếu nó chỉ tăng đáp án sau khi chọn được phần tử đầu tiên, sẽ trả0 sai cho mọi lựa chọn rỗng.

Khi n=0,k>0, không có nhãn để chọn và không thể hoàn tất một dãy hoặc một đa tập dương. Hai trường hợp nguồn rỗng đó là ca kiểm tra quan trọng cho quy tắc kết thúc của cả bộ liệt kê.

Liệt kê tăng rất nhanh theo n,k. Chỉ dùng cho miền nhỏ và giữ các cận thời gian của chương trình chính độc lập với công cụ tham chiếu.

### Tam giác Pascal là một đối chiếu số học

Xây C(n,k) theo Pascal trên n nhỏ bằng phép cộng, với C(n,0)=C(n,n)=1 và các ô ngoài miền bằng0. Sau đó đối chiếu từng ô với hàm dùng factorial và inverse factorial.

Cách này không dùng phép chia hay nghịch đảo nên giúp phát hiện lỗi ở phần số học modulo. Nếu kiểm tra theo modulo, lấy modulo sau các phép cộng bằng kiểu đủ chứa tổng; với MOD cố định gần10^9, long long là dư sức cho hai phần dư cộng nhau.

Không chỉ kiểm tra các ô đối xứng. Một bảng sai đối xứng vẫn có thể qua quan hệ C(n,k)=C(n,n-k), nên cần các giá trị cụ thể hoặc một truy hồi độc lập.

Với chọn lặp, đối chiếu H(n,k) bằng cách liệt kê bộ số lượng, không chỉ gọi lại C(n+k-1,k) ở cả hai phía rồi coi chúng độc lập.

### Các đẳng thức kiểm tra chéo

Trong miền hợp lệ của các chỉ số:

\[
P(n)=A(n,n),\qquad A(n,k)=C(n,k)k!,
\]

\[
C(n,k)=C(n,n-k),
\]

\[
C(n,k)=C(n-1,k)+C(n-1,k-1),
\]

và:

\[
\sum_{k=0}^{n}C(n,k)=2^n.
\]

Đẳng thức cuối đếm mọi tập con: mỗi phần tử tự chọn có hoặc không nằm trong tập. So hai vế theo cùng modulo nếu các giá trị nguyên lớn hơn kiểu.

Với n>=2,k>=1, số đa tập còn có truy hồi:

\[
H(n,k)=H(n-1,k)+H(n,k-1).
\]

Tách trường hợp không dùng loại thứ n và có dùng ít nhất một bản sao loại đó; ở trường hợp thứ hai bỏ một bản sao để còn một đa tập k-1 phần tử từ n loại.

Các kiểm tra đẳng thức là bằng chứng bổ sung, chưa thay cho liệt kê độc lập. Hai hàm dùng chung một bảng sai có thể thỏa một số quan hệ với nhau mà vẫn sai đáp án thật.

### Kiểm tra hoán vị của bản sao giống nhau

Với `AAB`, liệt kê ba nội dung AAB,ABA,BAA. Với `AAA`, chỉ có một nội dung. Với ba kí hiệu khác nhau ABC, có sáu hoán vị.

Những ca này kiểm tra hai đầu của công thức n!/prod c_i!: tất cả giống nhau cho1, tất cả khác nhau cho n!. Ví dụ `BANANA` cho60 để kiểm tra nhiều nhóm số lượng khác nhau.

Nếu chương trình tính theo modulo bằng giai thừa, cùng điều kiện chỉ số nhỏ hơn modulo vẫn phải được giữ. Đổi sang đầu vào có nhiều bản sao không làm một giai thừa bằng0 tự có nghịch đảo.

### Phép biến đổi giữ kết quả

Đổi tên các nhãn đối tượng bằng một ánh xạ một-một không đổi số cách của năm mô hình. Với phân tích theo số lượng loại, hoán đổi tên các loại cũng không đổi tổng số đa tập hoặc số dãy có tần suất cố định.

Đổi thứ tự truy vấn chỉ được đổi thứ tự các dòng trả lời, vì các truy vấn không cập nhật dữ liệu chung. Hỏi lại cùng một truy vấn phải trả cùng kết quả.

Ở mức số nguyên đầy đủ, thêm một lựa chọn mới không làm số cách chọn dãy hoặc đa tập cùng k giảm. Nhưng sau lấy modulo, giá trị phần dư có thể giảm; không dùng thứ tự các số dư để kiểm tra tính đơn điệu của số cách thật.

Với A,C, tăng k không tạo một quy tắc đơn điệu chung cho mọi n. Chẳng hạn C(n,k) tăng rồi giảm theo k; không tự dùng tìm kiếm nhị phân trên điều kiện về số cách khi chưa có chứng minh đơn điệu thích hợp.

### Kiểm tra cận và tổng khối lượng công việc

Thử P(n),A(n,n),C(n,0),C(n,n) tại n gần10^6. Thử H với n=k=10^6 để buộc bảng tới1999999. Không cần biết một số dư lớn bằng tay nếu có nguồn tham chiếu phù hợp, nhưng vẫn phải giữ đúng kiểu và miền chỉ số trong cách tạo đáp án chuẩn.

Nhiều truy vấn R với số mũ lớn kiểm tra chi phí lũy thừa nhanh; nhiều truy vấn A,C,H kiểm tra lợi ích của việc dùng chung bảng. Xây lại factorial cho từng truy vấn sẽ phá cận đã công bố dù một truy vấn đơn vẫn trả đúng.

Theo dõi tiền xử lý và truy vấn riêng. Mảng bảng dùng một lần có thể lớn hơn cần thiết nếu đọc sai giới hạn; ngược lại, chỉ lấy max n có thể thiếu vùng cho H dù tiết kiệm bộ nhớ trên một ca chưa dùng chọn lặp.

### Đọc phản hồi từ hệ thống chấm

Nếu bị Wrong Answer ngay trên số nhỏ, quay lại đối tượng: nhóm hay dãy, có lặp hay không, đối tượng vật lý hay loại giống nhau. Liệt kê n=3,k=2 thường chỉ ra nhanh công thức đang đếm sai thứ gì.

Nếu chỉ sai ở0 hoặc k>n, kiểm tra nhánh cấu hình rỗng, nguồn rỗng và việc tránh chỉ số âm. Nếu chỉ H sai, kiểm tra n+k-1 và ý nghĩa giới hạn lặp. Nếu công thức đúng nhưng sai ở số lớn, kiểm tra inverse factorial, việc giảm giữa các phép nhân và giả thiết U<MOD.

Nếu bị lỗi thực thi, kiểm tra kích thước U+1, chỉ số n-k, trường hợp H(0,0) và cách đọc định dạng P chỉ có một đối số. Đọc thêm k cho P có thể làm lệch toàn bộ các truy vấn sau.

Nếu bị Time Limit Exceeded, xem có tính giai thừa hoặc inverse riêng cho từng truy vấn, hay liệt kê các cấu hình để chỉ lấy số lượng. Nếu bị Memory Limit Exceeded, tính cả hai bảng, mảng truy vấn và những bảng Pascal hoặc dữ liệu tham chiếu vô tình còn trong bản nộp.

Một bộ kiểm thử đủ nhiều ca vẫn không cho phép bỏ chứng minh mô hình và cận. Kết quả thực nghiệm cần được đọc cùng ràng buộc đầu vào, kiểu số và những thao tác thực sự được thực hiện.

## 18. Câu hỏi tự kiểm tra

1. **Hai câu hỏi đầu tiên để chọn công thức là gì?** Có phân biệt thứ tự không và có cho phép lặp không.
2. **Hoán vị n phần tử phân biệt có bao nhiêu cách?** N!, với0!=1 theo cấu hình rỗng.
3. **Chỉnh hợp khác tổ hợp ở đâu?** Chỉnh hợp phân biệt thứ tự của các phần tử được chọn, tổ hợp không phân biệt.
4. **Vì sao A(n,k)=C(n,k)k!?** Mỗi tập k phần tử khác nhau có đúng k! thứ tự.
5. **Với k>n, chọn không lặp cho kết quả gì?** Bằng0, không tính giai thừa của một số âm.
6. **Tạo dãy k vị trí được lặp từ n kí hiệu cho công thức nào?** N^k khi mọi vị trí tự do và có cùng n lựa chọn.
7. **Có thể lấy n^k/k! để đếm đa tập không?** Không; các đa tập có số cách sắp khác nhau khi có phần tử trùng.
8. **Chọn đa tập k phần tử từ n>=1 loại cho công thức nào?** C(n+k-1,k), với mỗi loại có số lượng không giới hạn.
9. **H(0,0) và H(0,k>0) bằng gì?** Lần lượt1 và0, xử lý riêng trước chỉ số n+k-1.
10. **Nếu mỗi loại phải xuất hiện ít nhất một lần thì sao?** Với n>=1,k>=n, số cách là C(k-1,n-1); nếu k<n thì0.
11. **Sắp các phần tử giống nhau theo tần suất c_i cố định dùng gì?** N! chia tích c_i!, với tổng c_i=n.
12. **Bảng inverse factorial theo Fermat cần điều kiện gì?** Modulo nguyên tố và mọi giai thừa cần nghịch đảo khác0; U<MOD là điều kiện bảo đảm trong chương trình này.
13. **Vì sao chỉ lập bảng tới max n có thể thiếu?** Chọn lặp H còn dùng chỉ số n+k-1.
14. **Nhân ba phần dư rồi mới `%` có luôn an toàn không?** Không; cần giảm sau từng tích hoặc dùng kiểu và cận trung gian phù hợp.
15. **Các đa tập của phép rút độc lập có luôn đồng khả năng không?** Không; một đa tập có thể gộp nhiều dãy thứ tự hơn đa tập khác.
16. **Nếu đề giới hạn số bản sao mỗi loại, công thức H còn đủ không?** Chưa; phải thêm điều kiện bằng bao hàm loại trừ, quy hoạch động hoặc một phương pháp thích hợp.

Khi giải bài tổ hợp, hãy xác định rõ một kết quả được coi là khác kết quả khác theo tiêu chí nào. Từ mô hình đó mới suy công thức, xử lý các cấu hình rỗng và chọn cách tính theo ràng buộc; những bước này giữ lời giải đúng cả về đối tượng đếm lẫn số học trên kiểu dữ liệu.