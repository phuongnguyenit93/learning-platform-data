# Áp dụng bao hàm loại trừ trong đếm theo ước

Một số nguyên có thể chia hết đồng thời cho nhiều số trong danh sách. Nếu cộng riêng số bội của từng số, những phần giao nhau bị đếm nhiều lần. Bao hàm loại trừ sửa sự đếm trùng bằng cách cộng các tập đơn, trừ giao từng cặp, cộng giao từng bộ ba và tiếp tục luân phiên dấu.

Trong các bài đếm theo điều kiện chia hết, giao của nhiều điều kiện được biểu diễn bằng bội chung nhỏ nhất, hay lcm. Điều đó biến việc đếm trên một đoạn rất dài thành việc duyệt các tập con của một danh sách ngắn.

Bài học xây công thức, giải thích vì sao phải dùng lcm thay vì tích, rồi cài đặt C++17 đếm các số trong đoạn chia hết cho ít nhất một số đã cho. Ràng buộc được chọn để kiểm soát cả lcm lẫn tổng trung gian của bao hàm loại trừ. Phần cuối liên hệ với đếm các số nguyên tố cùng nhau và phân biệt yêu cầu “ít nhất một” với “đúng một”.

## 1. Chuyển điều kiện chia hết thành các tập

Cho đoạn số nguyên dương [L,R], với 1<=L<=R. Có k số nguyên dương d1,d2,...,dk. Đặt:

\[
A_i=\{x\in\mathbb Z:L\le x\le R,\ d_i\mid x\}.
\]

Mục tiêu “chia hết cho ít nhất một d_i” là kích thước hợp:

\[
\left|\bigcup_{i=1}^{k}A_i\right|.
\]

Điều kiện là quan hệ chia hết: d_i là một ước của x, hay x là một bội của d_i. Nó không yêu cầu d_i nguyên tố và cũng không yêu cầu các d_i nguyên tố cùng nhau.

Ví dụ với [1,12] và các số 2,3:

```text
A2 = {2,4,6,8,10,12}
A3 = {3,6,9,12}
```

Cộng 6+4 cho 10, nhưng 6 và 12 bị tính hai lần. Hợp thật có 8 phần tử:

```text
2,3,4,6,8,9,10,12
```

### Miền số dương là một phần của hợp đồng

Trong bài này, mọi số cần đếm và mọi d_i đều dương. D_i=0 không phải một mẫu số hợp lệ cho phép x%d_i; không đưa nó vào công thức số bội.

Số 0 chia hết cho mọi d_i khác 0 nhưng không nằm trong đoạn của bài. Nếu đề nhận đoạn có số âm hoặc có 0, cần sửa công thức đếm bội và quy tắc chia sàn tương ứng, không dùng nguyên cách đếm trên [1,N] mà bỏ qua miền dữ liệu.

### “Ít nhất một” không phải “mỗi điều kiện một lần”

Một x thỏa ba điều kiện vẫn phải đóng góp đúng một đơn vị vào kích thước hợp. Danh sách d_i là cách mô tả điều kiện, không phải quyền cộng thêm một lần cho mỗi điều kiện mà x thỏa.

Nếu đề hỏi tổng số cặp (x,i) có d_i|x, việc cộng riêng số bội của từng d_i lại đúng. Phải xác định đang đếm số x hay số cặp trước khi dùng bao hàm loại trừ.

## 2. Đếm các bội trong một đoạn bằng phép chia nguyên

Với N>=0,d>0, các bội dương của d không vượt N là:

\[
d,2d,\ldots,\left\lfloor\frac Nd\right\rfloor d.
\]

Số lượng bằng floor(N/d). Vì N,d không âm và d dương, phép chia nguyên C++ N/d cho đúng giá trị sàn này.

Do đó số bội của d trong đoạn đóng [L,R] là:

\[
B(d;L,R)=
\left\lfloor\frac Rd\right\rfloor-
\left\lfloor\frac{L-1}d\right\rfloor.
\]

Phần L-1 loại đúng những bội đứng trước đoạn. Không thay nó bằng L, vì như vậy sẽ bỏ một bội nằm đúng ở đầu đoạn.

Ví dụ [10,20],d=5 có các bội 10,15,20:

\[
20/5-9/5=4-1=3.
\]

Nếu d>R, số bội bằng 0. Không cần duyệt từ L tới R hoặc tìm từng bội khi chỉ hỏi số lượng.

### Đoạn một phần tử và cận bằng nhau

Với L=R=x, công thức trả 1 đúng khi d chia x, còn lại trả 0. Đây là một cách kiểm tra đơn giản cho hai cận của phép đếm.

Độ dài đoạn là R-L+1. Khi đã đếm covered số thỏa ít nhất một điều kiện, số không thỏa điều kiện nào bằng:

\[
R-L+1-covered.
\]

Phép lấy phần bù này không cần một lượt bao hàm loại trừ khác.

## 3. Giao các điều kiện được quyết định bởi lcm

Một x chia hết cho cả a và b khi và chỉ khi x chia hết cho lcm(a,b). Vì vậy:

\[
|A_i\cap A_j|=B(\operatorname{lcm}(d_i,d_j);L,R).
\]

Tương tự, với một tập con chỉ số S không rỗng:

\[
\left|\bigcap_{i\in S}A_i\right|
=B\left(\operatorname{lcm}_{i\in S}d_i;L,R\right).
\]

### Tích chỉ đúng khi có đủ giả thiết

Nếu a,b nguyên tố cùng nhau thì lcm(a,b)=a*b. Nếu có ước chung, tích có thể lớn hơn lcm và đếm thiếu giao.

Ví dụ trong [1,30], các điều kiện 4 và 6 có:

```text
Bội của 4: 4,8,12,16,20,24,28       => 7 số.
Bội của 6: 6,12,18,24,30           => 5 số.
Giao: 12,24                       => 2 số.
```

Lcm(4,6)=12 nên giao có floor(30/12)=2. Nếu dùng tích 24, chỉ nhận một số và làm kết quả hợp thành 7+5-1=11 thay vì đúng 10.

Các d_i là số nguyên tố phân biệt thì lcm của một tập con bằng tích của chúng. Đây là một trường hợp riêng hữu ích trong bài đếm nguyên tố cùng nhau; không phải giả thiết mặc định cho mọi danh sách số chia.

### Ghép lcm theo từng số

Với các số dương:

\[
\operatorname{lcm}(a,b)=\frac{a}{\gcd(a,b)}b.
\]

Có thể bắt đầu currentLCM=1 rồi ghép từng d_i. Lcm không giảm khi thêm một điều kiện; lcm mới luôn là bội của lcm cũ.

Điều này cho phép dừng một nhánh tập con khi lcm đã vượt R: mọi giao có thêm điều kiện đều không chứa số dương nào trong [L,R].

## 4. Công thức bao hàm loại trừ

Đặt c(S) là số bội trong đoạn của lcm các d_i với i thuộc S. Khi đó:

\[
\left|\bigcup_{i=1}^{k}A_i\right|
=\sum_{\varnothing\ne S\subseteq\{1,\ldots,k\}}
(-1)^{|S|+1}c(S).
\]

Tập con có số phần tử lẻ mang dấu cộng, chẵn mang dấu trừ:

```text
Cộng các tập đơn.
Trừ các giao của 2 tập.
Cộng các giao của 3 tập.
Trừ các giao của 4 tập.
...
```

Không dùng dấu theo giá trị d_i, theo hạng của bit cao nhất hoặc theo số nguyên biểu diễn bitmask. Dấu chỉ phụ thuộc số điều kiện trong tập con.

### Vì sao một x được đếm đúng một lần?

Giả sử x thuộc đúng t tập trong danh sách, với t>=1. Nó được xuất hiện trong C(t,j) giao của j tập, nên tổng đóng góp là:

\[
\binom t1-\binom t2+\binom t3-\cdots+(-1)^{t+1}\binom tt.
\]

Từ khai triển (1-1)^t=0:

\[
\sum_{j=0}^{t}(-1)^j\binom tj=0,
\]

suy ra tổng đóng góp trên bằng 1. Nếu x không thuộc tập nào, nó không nằm trong bất kỳ giao không rỗng nào nên đóng góp 0.

Cộng theo từng x trong miền cho đúng kích thước hợp. Lập luận này vẫn đúng khi các tập bằng nhau hoặc một tập chứa tập khác; những trường hợp đó chỉ làm biểu thức dài hơn cần thiết.

## 5. Ví dụ ba điều kiện: chia hết cho 2,3 hoặc 5

Đếm trong [1,30]:

| Tập con số chia | Lcm | Số bội | Dấu |
|---|---:|---:|---|
| {2} | 2 | 15 | + |
| {3} | 3 | 10 | + |
| {5} | 5 | 6 | + |
| {2,3} | 6 | 5 | - |
| {2,5} | 10 | 3 | - |
| {3,5} | 15 | 2 | - |
| {2,3,5} | 30 | 1 | + |

Kết quả:

\[
15+10+6-5-3-2+1=22.
\]

Số 30 xuất hiện ba lần ở các tập đơn, bị trừ ba lần ở các giao cặp rồi được cộng lại một lần: 3-3+1=1.

Nếu dừng sau bước trừ từng cặp, số 30 có tổng đóng góp bằng 0 và bị mất. Với ba điều kiện trở lên, không chỉ sửa đếm trùng bằng cách trừ các cặp mà bỏ các giao bậc cao.

Số không chia hết cho cả 2,3,5 theo nghĩa không chia hết cho **bất kỳ số nào trong ba số** là 30-22=8. Các số đó là:

```text
1,7,11,13,17,19,23,29
```

Cụm “không chia hết cho tất cả” có thể được hiểu khác là phủ định của giao. Khi đọc đề, nên viết thành điều kiện logic rõ ràng để phân biệt phần bù của hợp với phần bù của giao.

## 6. Rút gọn danh sách trước khi duyệt tập con

Số tập con tăng theo 2^k, nên bỏ các điều kiện không cần thiết có lợi rõ rệt. Những phép rút gọn sau dành cho mục tiêu đếm **ít nhất một** điều kiện.

### Bỏ số lớn hơn R

Với d>R, không có số dương trong [L,R] chia hết cho d. Tập tương ứng rỗng và không ảnh hưởng hợp.

Đừng dùng cùng kết luận nếu miền có chứa 0: số 0 chia hết cho mọi d khác 0. Bài hiện tại có L>=1 nên được phép bỏ.

### Bỏ bản sao

Hai giá trị d bằng nhau mô tả cùng một tập bội. Giữ một bản sao đủ cho kích thước hợp. Bao hàm loại trừ vẫn đúng nếu giữ chúng, nhưng số tập con lớn hơn mà không thêm thông tin.

### Bỏ bội của một số đã giữ

Nếu b là bội của a, mọi bội của b cũng là bội của a. Tập bội của b nằm trong tập bội của a, nên bỏ b không đổi hợp.

Ví dụ danh sách 2,4,6,8 chỉ cần giữ 2. Danh sách 6,10,15 không bỏ được số nào theo quan hệ này; từng điều kiện vẫn có những phần tử riêng.

Có thể sort các d tăng dần, bỏ trùng, rồi chỉ giữ d nếu không có a đã giữ nào thỏa d%a=0. Chi phí O(k²) đủ nhỏ cho k<=20 của bài chính.

Nếu d=1 xuất hiện, mọi số trong đoạn đều thỏa. Sau rút gọn, chỉ cần số 1; có thể trả trực tiếp toàn bộ độ dài đoạn.

### Không rút gọn như vậy cho mọi câu hỏi

Nếu hỏi “x chia hết đúng một số trong danh sách theo từng vị trí”, hai điều kiện giống nhau vẫn là hai nhãn riêng. Bỏ trùng sẽ đổi ý nghĩa số lượng điều kiện mà x thỏa.

Tương tự, bỏ điều kiện bội có thể làm một số trước đây thỏa hai điều kiện trở thành chỉ thỏa một. Chỉ dùng rút gọn khi nó bảo toàn đúng đối tượng cần đếm, không vì các số nhìn có vẻ dư thừa theo một bài khác.
## 7. Duyệt tập con và giữ lcm tích lũy

Có 2^k-1 tập con không rỗng. Một cách dễ hình dung là dùng bitmask, mỗi bit cho biết có lấy điều kiện tương ứng hay không.

Nếu với mỗi mask lại quét k bit để tính lcm từ đầu, có tới O(k*2^k) lượt ghép. Một cách khác là sinh tập con bằng đệ quy theo thứ tự chỉ số tăng dần, giữ lcm của phần đã chọn và dấu của lần thêm kế tiếp.

Tại một lời gọi, có:

- first: chỉ được chọn các chỉ số từ first trở đi.
- currentLCM: lcm của những điều kiện đã chọn, bằng 1 nếu chưa chọn gì.
- sign: dấu đóng góp khi thêm một điều kiện nữa, ban đầu là +1.

Với mỗi i>=first, ghép d_i vào currentLCM, cộng hoặc trừ số bội tương ứng rồi gọi tiếp với first=i+1 và dấu đổi ngược.

Mỗi tập con có đúng một dãy chỉ số tăng dần nên được sinh đúng một lần. Không sinh cả {i,j} và {j,i} như hai đối tượng riêng.

### Lcm bằng nhau không làm hai số hạng trở thành một

Các tập con khác nhau có thể cho cùng lcm nhưng có dấu hoặc hệ số đóng góp khác nhau. Với d={6,10,15}, lcm của mọi cặp và của bộ ba đều bằng 30.

Các giao cặp mang tổng hệ số -3, còn giao bộ ba mang hệ số +1. Không được lưu một tập các lcm khác nhau rồi đếm mỗi lcm đúng một lần mà bỏ dấu hoặc số lượng tập con tạo ra nó.

Có thể gom theo lcm nếu cộng đúng các hệ số có dấu vào mỗi khóa, nhưng đó là một cách tổng hợp bổ sung. Mã chính giữ từng tập con nên không cần cơ chế gom này.

Tương tự, không dừng nhánh chỉ vì thêm một điều kiện không đổi currentLCM. Dù giao không đổi, số hạng bao hàm loại trừ ở bậc mới vẫn có vai trò sửa hệ số đếm.

## 8. Chặn lcm trước khi nhân

Giả sử currentLCM=a<=R và đang thêm b=d_i>0. Đặt:

\[
g=\gcd(a,b),\qquad reduced=a/g.
\]

Lcm mới bằng reduced*b. Không tạo tích rồi mới kiểm tra nó có lớn hơn R không. Thay bằng:

\[
reduced>\left\lfloor\frac Rb\right\rfloor
\quad\Longleftrightarrow\quad
reduced\cdot b>R.
\]

Nếu điều kiện đúng, giao hiện tại không có phần tử trong đoạn dương [L,R] và mọi giao bổ sung điều kiện cũng rỗng. Bỏ cả nhánh mà không cần tính lcm đầy đủ.

Nếu điều kiện sai, tích reduced*b không vượt R, nên vừa kiểu nếu R đã vừa kiểu. Khi đó mới thực hiện phép nhân.

### Ví dụ cần chia gcd trước khi kiểm tra

Với a=4,b=8,R=20, tích thô a*b=32 vượt R, nhưng lcm=8 vẫn có bội trong đoạn. Nếu cắt nhánh theo tích thô thì bỏ sai giao.

Công thức đúng lấy reduced=4/gcd(4,8)=1; kiểm tra 1>20/8 là sai, nên giữ lcm=8.

Với a=6,b=8,R=20, reduced=3 và 3>20/8=2 là đúng. Lcm=24 vượt R, nên nhánh có thể bị bỏ mà không cần nhân.

### Giao không có bội trong đoạn dù lcm không vượt R

Có thể lcm<=R nhưng trong [L,R] không có bội nào của nó, chẳng hạn lcm=6 và đoạn [7,11]. Công thức R/lcm-(L-1)/lcm trả 0.

Mọi điều kiện thêm vào chỉ làm tập giao nhỏ hơn, nên nếu số bội hiện tại bằng 0, cũng có thể bỏ nhánh con. Mã hoàn chỉnh dùng thêm bước cắt này.

Không cắt nhánh vì số bội chỉ là 1: phần tử đó vẫn có thể nằm trong những giao bậc cao cần đổi dấu để đếm đúng.

## 9. Tổng có dấu cũng có thể vượt kiểu

Mỗi số hạng c(S) không vượt R-L+1. Đáp án cuối cũng không vượt độ dài đoạn. Tuy nhiên, tổng trung gian của nhiều số hạng chưa triệt tiêu nhau không được bảo đảm nằm trong cùng cận nhỏ đó.

Một tổng có các số hạng dương và âm có thể đi qua giá trị lớn trước khi trở về đáp án cuối. Không suy an toàn của biến tích lũy chỉ từ an toàn của từng số hạng hoặc của kết quả cuối.

### Cận dùng trong chương trình minh họa

Bài hoàn chỉnh chọn k<=20 và R<=10^12. Sau rút gọn, số điều kiện t<=k, nên có nhiều nhất 2^20-1 số hạng. Mỗi số hạng có độ lớn không vượt 10^12.

Bất kỳ tổng từng phần nào đều có trị tuyệt đối không vượt tổng trị tuyệt đối của tất cả số hạng:

\[
|partial|\le(2^{20}-1)\cdot10^{12}
=1048575000000000000.
\]

Giá trị này nhỏ hơn giới hạn long long 64 bit có dấu. Vì vậy cả biến answer và các phép cộng, trừ trung gian đều có cận an toàn trong miền đã chọn.

Biến answer nên có dấu. Không dùng một kiểu unsigned chỉ vì đáp án cuối không âm: trong quá trình cộng, trừ, phải giữ đúng giá trị đại số theo cách duyệt đã chọn.

### Nếu R tăng tới 10^18

Cận tổng trị tuyệt đối có thể vượt long long dù việc chặn từng lcm và từng số bội vẫn đúng. Khi mở rộng miền, cần một kiểu tích lũy rộng hơn được môi trường hỗ trợ hoặc một cách tổ chức phép tính khác có chứng minh riêng.

Không chỉ đổi ràng buộc R rồi giữ nguyên kết luận “đáp án không vượt R nên long long đủ cho mọi thứ”. Bài này cố ý tách kiểm tra lcm và kiểm tra tổng để thể hiện hai nguồn tràn khác nhau.

## 10. Bài toán hoàn chỉnh

Cho đoạn số nguyên dương [L,R] và k số nguyên dương d_i. Hãy in:

1. Số lượng số x trong đoạn chia hết cho ít nhất một d_i.
2. Số lượng số x trong đoạn không chia hết cho bất kỳ d_i nào.

Các d_i có thể trùng nhau hoặc có quan hệ chia hết. Mỗi số x chỉ được đếm một lần trong mỗi nhóm phù hợp.

Ràng buộc:

\[
1\le k\le20,
\qquad 1\le L\le R\le10^{12},
\]

\[
1\le d_i\le10^{12}.
\]

Ngân sách bộ nhớ minh họa là 64 MiB. Đoạn có thể rất dài nên không thể duyệt từng x.

### Dữ liệu vào và ra

Dòng đầu chứa k L R. Dòng thứ hai chứa k số d_i.

In một dòng gồm hai số: số thỏa ít nhất một điều kiện và số không thỏa điều kiện nào.

Ví dụ vào:

```text
3 1 30
2 3 5
```

Ví dụ ra:

```text
22 8
```

Ví dụ có điều kiện dư thừa:

```text
5 1 30
4 6 12 4 100
```

Kết quả:

```text
10 20
```

Hai số 4 trùng nhau; 12 là bội của 4 và cũng là bội của 6; 100 lớn hơn R. Chỉ cần đếm hợp bội của 4 và 6: 7+5-2=10.

Ví dụ có số chia bằng 1:

```text
2 10 15
1 7
```

Kết quả:

```text
6 0
```

Tất cả sáu số trong đoạn đều chia hết cho 1. Không cần quan tâm điều kiện 7 để quyết định hợp.

## 11. Cài đặt C++17 đầy đủ

```cpp
#include <algorithm>
#include <iostream>
#include <numeric>
#include <vector>
using namespace std;

vector<long long> reduceDivisors(vector<long long> values, long long right) {
    sort(values.begin(), values.end());
    values.erase(unique(values.begin(), values.end()), values.end());

    vector<long long> kept;
    for (long long value : values) {
        if (value > right) {
            break;
        }
        bool redundant = false;
        for (long long previous : kept) {
            if (value % previous == 0) {
                redundant = true;
                break;
            }
        }
        if (!redundant) {
            kept.push_back(value);
        }
    }
    return kept;
}

long long countCovered(long long left, long long right,
                        const vector<long long>& divisors) {
    if (divisors.empty()) {
        return 0;
    }
    if (divisors.front() == 1) {
        return right - left + 1;
    }

    long long answer = 0;
    int size = static_cast<int>(divisors.size());

    auto dfs = [&](auto&& self, int first, long long currentLCM,
                   int sign) -> void {
        for (int i = first; i < size; ++i) {
            long long divisor = divisors[i];
            long long reduced = currentLCM / gcd(currentLCM, divisor);

            if (reduced > right / divisor) {
                continue;  // Lcm moi vuot right; bo ca nhanh nay.
            }
            long long mergedLCM = reduced * divisor;
            long long multiples = right / mergedLCM
                                  - (left - 1) / mergedLCM;
            if (multiples == 0) {
                continue;  // Moi giao con cung khong co phan tu.
            }

            if (sign == 1) {
                answer += multiples;
            } else {
                answer -= multiples;
            }
            self(self, i + 1, mergedLCM, -sign);
        }
    };

    dfs(dfs, 0, 1, 1);
    return answer;
}

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int k;
    long long left, right;
    if (!(cin >> k >> left >> right)) {
        return 0;
    }
    vector<long long> values(k);
    for (long long& value : values) {
        cin >> value;
    }

    vector<long long> divisors = reduceDivisors(values, right);
    long long covered = countCovered(left, right, divisors);
    long long uncovered = right - left + 1 - covered;
    cout << covered << ' ' << uncovered << '\n';
    return 0;
}
```

### Các hợp đồng được giữ trong mã

Dữ liệu bảo đảm left>=1 và mọi divisor>0. Vì vậy left-1 không âm và các phép chia không có mẫu bằng 0.

CurrentLCM bắt đầu bằng 1 và luôn nhận một lcm mới không vượt right. Mỗi lần tính tích đã có kiểm tra reduced<=right/divisor; mergedLCM vừa kiểu và dương.

Sign khởi tạo +1 cho tập đơn. Mỗi lần thêm một điều kiện đổi dấu, nên một tập con có độ lớn lẻ mang cộng, chẵn mang trừ.

Các chỉ số được chọn tăng nghiêm ngặt qua first=i+1. Một tập con không được tạo lại theo thứ tự chọn khác, và độ sâu đệ quy không vượt số điều kiện sau rút gọn.

### Vì sao dùng continue khi một lcm vượt cận?

Continue bỏ tập con đang tạo và mọi nhánh mở rộng riêng của nó; vòng for vẫn thử những cách chọn chỉ số khác. Không dùng return để bỏ toàn bộ những ứng viên còn lại chỉ vì một d_i không ghép được với currentLCM.

Ngay cả khi các d_i đã tăng dần, quan hệ gcd khác nhau có thể làm lcm với một giá trị sau nhỏ hơn lcm với một giá trị trước. Ví dụ currentLCM=30: ghép 14 cho lcm210, ghép 15 lại cho lcm30. Thứ tự số chia tăng không làm các lcm tương ứng tăng theo cùng thứ tự.

Bước cắt cả cây con hợp lệ dựa vào việc **thêm điều kiện sau khi đã chọn một tập con** chỉ thu nhỏ giao. Nó không nói rằng chuyển sang một tập con khác trong vòng for cũng có giao nhỏ hơn.

### Rút gọn không làm thay đổi tập số thỏa

Điều kiện d>R có tập rỗng, bản sao có cùng tập và bội của một số đã giữ có tập con nằm trong hợp đã giữ. Bỏ chúng bảo toàn hợp trên [L,R].

Danh sách còn lại có thể rỗng; hàm trả 0 để nhóm không thỏa là toàn đoạn. Nếu còn 1, toàn đoạn thuộc hợp. Hai nhánh này không cần sinh một tập con nào nhưng giữ đúng ý nghĩa bài toán.

## 12. Chứng minh lời giải và tổng chi phí

Sau rút gọn, hợp các tập bội không đổi. DFS sinh đúng một lần từng tập con chưa bị cắt, với lcm và dấu đúng theo số điều kiện đã chọn.

Nhánh có lcm>R không chứa số dương nào trong đoạn, còn nhánh có số bội bằng 0 có giao rỗng trên chính đoạn đang xét. Thêm điều kiện không thể tạo lại phần tử trong một giao rỗng, nên mọi số hạng bị bỏ cùng cây con đều bằng 0.

Các số hạng còn lại được cộng đúng công thức bao hàm loại trừ. Vì mỗi x thỏa điều kiện có đóng góp cuối bằng 1, countCovered trả đúng kích thước hợp. Lấy phần bù trong đoạn cho số không thỏa đúng.

Gọi t là số điều kiện sau rút gọn. Sort và kiểm tra dư thừa tốn O(k log k+k²). Có nhiều nhất 2^t-1 tập con không rỗng được xem xét; mỗi lần ghép dùng gcd trên các số không vượt R, có O(1+log R) bước chia.

Cận tổng quát:

\[
O\bigl(k^2+2^t(1+\log R)\bigr).
\]

Trong mô hình phép toán số nguyên cố định và xem gcd là một hàm có số bước nhỏ theo cận đã chốt, người giải thường mô tả phần tập con là O(2^t). Khi trình bày đầy đủ, cần biết chi phí gcd nằm trong mỗi lần ghép.

Bộ nhớ phụ O(k) cho danh sách và ngăn xếp đệ quy; mã không giữ mảng lcm của mọi mask. Các bước cắt có thể giảm nhiều công việc thực tế nhưng không thay cận xấu nhất theo 2^t.

Với t gần hàng chục lớn, thời gian hàm mũ trở thành vấn đề dù R nhỏ. Đừng chọn bao hàm loại trừ trực tiếp chỉ từ việc mỗi giao đếm O(1); số lượng giao cũng là một ràng buộc quyết định.
## 13. Ứng dụng: đếm các số nguyên tố cùng nhau với N

Với N>=1, một số x nguyên tố cùng nhau với N khi gcd(x,N)=1. Nếu N có các ước nguyên tố phân biệt p1,p2,...,ps, thì:

\[
\gcd(x,N)=1
\iff p_i\nmid x\text{ với mọi }i.
\]

Chỉ cần xét các **cơ số nguyên tố phân biệt**, không lặp mỗi nguyên tố theo số mũ trong phân tích N. Một x chia hết p đã làm gcd lớn hơn 1, bất kể N chứa p hay p^5.

Vì vậy có thể:

1. Phân tích N để lấy các nguyên tố phân biệt.
2. Đếm số x trong [L,R] chia hết ít nhất một nguyên tố đó bằng bao hàm loại trừ.
3. Lấy độ dài đoạn trừ kết quả để nhận số x nguyên tố cùng nhau với N.

Do các p_i đôi một nguyên tố cùng nhau, lcm của một tập con bằng tích các nguyên tố trong tập ấy. Đây là nơi được phép dùng tích thay lcm nhờ một giả thiết đã được xác nhận.

### Ví dụ N=12 và miền [1,20]

Phân tích 12=2²·3, chỉ giữ các nguyên tố 2 và 3. Các x không nguyên tố cùng nhau với 12 là những số chia hết 2 hoặc 3:

\[
\lfloor20/2\rfloor+\lfloor20/3\rfloor-
\lfloor20/6\rfloor=10+6-3=13.
\]

Có 20-13=7 số nguyên tố cùng nhau với 12:

```text
1,5,7,11,13,17,19
```

Không đưa danh sách 2,2,3 vào như ba loại nguyên tố khác nhau rồi thiết kế một phép nhân tập con theo giả thiết “các số nguyên tố phân biệt”. Tốt nhất gom số mũ khi phân tích và chỉ lấy mỗi cơ số một lần.

### Liên hệ với hàm Euler phi

Hàm phi(N) đếm các số x trong [1,N] nguyên tố cùng nhau với N. Với N>=2 và các nguyên tố phân biệt p_i chia N:

\[
\varphi(N)=N\prod_{p_i\mid N}\left(1-\frac1{p_i}\right).
\]

Bao hàm loại trừ cho công thức này vì mỗi tích tập con của các p_i chia hết N, nên số bội là N chia chính xác cho tích đó. Khai triển tích cho đúng các số hạng cộng,trừ tương ứng.

Ví dụ phi(12)=12*(1-1/2)*(1-1/3)=4, tương ứng 1,5,7,11. Khi cài bằng số nguyên, có thể bắt đầu result=N rồi với mỗi p phân biệt cập nhật:

```cpp
result -= result / p;
```

Phép chia ở đây là chia nguyên chính xác theo cấu trúc công thức, không cần chuyển sang số thực. Mỗi p chưa xử lý vẫn là một thừa số của phần tích N chưa bị loại, nên phép cập nhật giữ kết quả nguyên đúng.

Phi(1)=1 vì gcd(1,1)=1. Danh sách thừa số của 1 rỗng và giá trị khởi tạo result=1 giữ đúng quy ước đó.

### Không thay một miền bất kỳ bằng công thức phi

Phi(N) trả kết quả trên [1,N], không tự trả số lượng trên [1,R] với R tùy ý. Ví dụ phi(12)=4 nhưng số lượng trên [1,20] là 7.

Trên miền [1,R], các số hạng là floor(R/product), không phải R/product như một phép chia chính xác hoặc số thực. Có thể dùng bao hàm loại trừ trực tiếp hoặc tận dụng chu kỳ theo N với công thức có chứng minh, nhưng không chỉ thay N bằng R trong biểu thức phi.

Nếu N=1, mọi x dương nguyên tố cùng nhau với N, nên đáp án trên [L,R] bằng R-L+1. Nếu cho phép N=0, quan hệ gcd(x,0)=x tạo bài toán riêng: với x dương chỉ x=1 thỏa gcd=1. Bài ứng dụng này nhận N>=1 và không phân tích thừa số của 0.

## 14. “Đúng một” điều kiện cần công thức khác

Bao hàm loại trừ cơ bản cho hệ số đóng góp bằng 1 khi một x thuộc ít nhất một tập. Nó không phân biệt x thuộc một, hai hay nhiều điều kiện.

Nếu hỏi số x thỏa đúng một nhãn điều kiện, công thức là:

\[
E_1=
\sum_{\varnothing\ne S\subseteq\{1,\ldots,k\}}
(-1)^{|S|-1}|S|\,c(S).
\]

So với hợp, mỗi số hạng có thêm hệ số |S|. Với một x thuộc t tập, tổng đóng góp là:

\[
\sum_{j=1}^{t}(-1)^{j-1}j\binom tj.
\]

Dùng j*C(t,j)=t*C(t-1,j-1), tổng này bằng 1 khi t=1 và bằng 0 khi t>=2. Vì thế chỉ những x thuộc đúng một tập được giữ lại.

### Ví dụ hai điều kiện

Trên [1,12], số bội của 2 là 6, số bội của 3 là 4 và giao có 2 phần tử. Số thỏa ít nhất một là 6+4-2=8.

Số thỏa đúng một là:

\[
6+4-2\cdot2=6.
\]

Hai số 6 và 12 thuộc cả hai tập nên bị loại hoàn toàn. Mỗi số đó được cộng 2 lần ở các tập đơn rồi bị trừ 2 lần ở giao.

### Không dùng lại mọi tối ưu của bài đếm hợp

Với các điều kiện 2 và 4 trên [1,8], hợp chỉ cần điều kiện 2 và có bốn số 2,4,6,8. Nhưng đúng một trong hai điều kiện chỉ có 2 và 6.

Nếu bỏ điều kiện 4 như một điều kiện dư thừa của hợp, cả 4 và 8 sẽ bị hiểu thành chỉ thỏa một điều kiện. Kết quả bị đổi.

Nếu danh sách là 2 và 2 theo hai nhãn riêng, mỗi số chẵn thỏa cả hai nhãn, nên không số nào thỏa đúng một. Bỏ trùng cũng làm thay đổi bài toán này.

Ngoài ra, hệ số |S| làm tăng cận tổng trị tuyệt đối. Phải đánh giá lại biến tích lũy; không tái sử dụng nguyên chứng minh an toàn kiểu số của công thức hợp khi đã nhân thêm hệ số.

Công thức đúng một được nêu để phân biệt các đối tượng đếm. Chương trình hoàn chỉnh của bài chỉ giải hợp và phần bù, chưa triển khai một API đếm mọi số lượng điều kiện.

## 15. Khi nên và không nên dùng bao hàm loại trừ trực tiếp

| Đặc điểm dữ liệu | Hướng cân nhắc |
|---|---|
| R rất lớn, số điều kiện t nhỏ | Đếm giao bằng lcm và duyệt tập con có thể phù hợp |
| Có nhiều bản sao hoặc bội dư thừa, chỉ hỏi hợp | Rút gọn trước có thể giảm mạnh t |
| t lớn nhưng R nhỏ | Có thể đánh dấu các bội trong miền hoặc dùng cách đếm khác theo R |
| Điều kiện là các nguyên tố chia một N | Lấy nguyên tố phân biệt, dùng tích tập con hoặc công thức phi theo đúng miền |
| Có rất nhiều truy vấn đoạn với cùng danh sách | Tính theo hàm đếm trên [1,X] và xem chi phí nhân số truy vấn; cân nhắc tiền xử lý phù hợp |
| Cần đếm theo rất nhiều ước của một miền nhỏ | Có thể cần kỹ thuật tổng theo bội, theo ước hoặc một phép biến đổi khác, không duyệt mọi tập con nhãn |

R lớn không phải vấn đề chính nếu mỗi giao được đếm bằng vài phép chia. Số điều kiện sau rút gọn mới làm số tập con tăng theo hàm mũ.

Ngược lại, với R nhỏ, một mảng đánh dấu có thể đơn giản hơn. Không cần dùng bao hàm loại trừ chỉ vì đề có từ “chia hết”; chọn theo cả độ dài miền, số điều kiện và yêu cầu đầu ra.

### Nhiều truy vấn trên cùng danh sách

Có thể định nghĩa F(X) là số số dương không vượt X thỏa ít nhất một điều kiện. Khi đó đáp án [L,R] là F(R)-F(L-1).

Nhưng nếu mỗi lần tính F vẫn duyệt 2^t tập con, Q truy vấn tạo chi phí theo Q*2^t, chưa kể gcd hoặc các dữ liệu đã được tiền xử lý. Việc viết thành hai lời gọi F không tự làm một truy vấn O(1).

Nếu muốn lưu trước các lcm và hệ số để dùng lại, cần tính bộ nhớ theo số khóa hoặc số tập con, giữ đúng hệ số cho các tập con có cùng lcm và kiểm tra tổng trung gian trên mọi X được hỏi.

Chương trình chính chỉ có một đoạn nên giữ lcm dọc ngăn xếp để tránh một mảng cỡ 2^t. Một lựa chọn bộ nhớ tốt cho một truy vấn chưa chắc là lựa chọn nhanh nhất khi có rất nhiều truy vấn dùng chung dữ liệu.

### Quan hệ với những kỹ thuật theo ước khác

Bao hàm loại trừ trên các nguyên tố phân biệt cũng là nền cho một số công thức có hàm Möbius. Tuy nhiên, muốn chuyển sang một bảng tổng theo ước cần xác định biến đang chạy qua các ước của số nào, hệ số là gì và số lượng ước hoặc bội phải xử lý.

Không thay một vòng tập con bằng một cái tên thuật toán rồi giữ nguyên kết luận về thời gian. Mỗi cách nén hệ số hoặc đổi miền tổng phải có công thức và cận riêng.

## 16. Những lỗi thường gặp

| Lỗi | Hậu quả hoặc cách sửa |
|---|---|
| Cộng riêng số bội của từng d_i | Đếm nhiều lần những x thỏa nhiều điều kiện |
| Chỉ trừ giao các cặp dù có nhiều hơn hai tập | Bỏ các giao bậc cao cần cộng lại hoặc trừ tiếp |
| Dùng tích thay lcm cho các số chia tùy ý | Có thể bỏ các bội chung nhỏ hơn tích |
| Gán dấu theo mask chẵn hay lẻ về giá trị số | Dấu phụ thuộc số bit được chọn, không phụ thuộc giá trị mask |
| Ghép lcm bằng a*b/g | Tích thô có thể tràn trước khi chia |
| Cắt nhánh theo a*b>R | Có thể cắt sai khi lcm=(a/g)*b vẫn không vượt R |
| Tính lcm rồi mới kiểm tra vượt R | Tràn có thể đã xảy ra; dùng reduced>R/b trước |
| Thấy một ứng viên không ghép được rồi return toàn lời gọi | Có thể bỏ những lựa chọn khác còn hợp lệ; dùng continue cho ứng viên đó |
| Bỏ nhánh vì lcm mới bằng lcm cũ | Số hạng mới vẫn có dấu và hệ số cần cho bao hàm loại trừ |
| Gom các lcm bằng nhau nhưng không cộng hệ số có dấu | Đổi công thức vì nhiều tập con có thể cùng lcm |
| Bỏ trùng hoặc bỏ bội trong bài hỏi đúng một nhãn | Làm đổi số điều kiện mà một x thỏa |
| Dùng R/d-L/d trên đoạn đóng [L,R] | Bỏ một bội ở đúng L; cần R/d-(L-1)/d |
| Đưa d=0 vào gcd rồi đếm bội | Có thể chia cho 0 và ngoài hợp đồng tập bội |
| Dùng unsigned cho tổng có dấu vì đáp án cuối không âm | Không bảo toàn tổng đại số nếu trung gian âm hoặc bị quay vòng |
| Suy tổng trung gian vừa kiểu từ đáp án<=R | Các số hạng chưa triệt tiêu có thể tạo tổng lớn hơn nhiều |

### Phân biệt cắt nhánh với bỏ điều kiện toàn cục

Một lcm tích lũy vượt R chỉ cho biết tập con hiện tại và mọi phần mở rộng của nó có giao rỗng. Nó không có nghĩa một d_i trong tập đó không bao giờ có bội trong miền khi đứng riêng hoặc khi ghép với tập khác.

Ví dụ [1,20] có nhiều bội của cả 6 lẫn 8, nhưng không có bội chung vì lcm=24. Bỏ toàn bộ điều kiện 8 sau khi thấy giao với 6 rỗng sẽ làm thiếu các số 8 và 16.

### Tập giao không phải một số bội được chọn

CurrentLCM mô tả mọi số thỏa đồng thời những điều kiện đã chọn, không phải một x cụ thể. Nếu currentLCM nằm ngoài đoạn nhưng vẫn không vượt R theo cách so sai, phải dùng công thức số bội để biết có phần tử thật trong [L,R] hay không.

Chẳng hạn currentLCM=6 nằm trước đoạn [7,11], và bội tiếp theo 12 ở ngoài đoạn. Không kết luận có một số chỉ vì currentLCM<=R; bước đếm bằng hai phép chia mới cho giá trị 0 đúng.

## 17. Tự tạo ca kiểm thử và đối chiếu

Các gợi ý sau dành cho quá trình luyện tập. Chúng chưa phải thông báo mã đã được biên dịch, đã chạy hay đã nhận Accepted.

### Các ca nhỏ có thể tính bằng tay

| Đoạn | Danh sách số chia | Số thỏa ít nhất một | Số không thỏa | Điều được kiểm tra |
|---|---|---:|---:|---|
| [1,12] | 2,3 | 8 | 4 | Trừ giao hai tập |
| [1,30] | 2,3,5 | 22 | 8 | Cộng lại giao bộ ba |
| [1,30] | 4,6 | 10 | 20 | Dùng lcm thay tích |
| [1,10] | 2,2,4 | 5 | 5 | Bản sao và điều kiện bội |
| [10,20] | 5 | 3 | 8 | Giữ bội đúng ở L |
| [7,11] | 6 | 0 | 5 | Lcm<=R nhưng không có bội trong đoạn |
| [1,5] | 7,11 | 0 | 5 | Danh sách rút gọn rỗng |
| [10,15] | 1,7 | 6 | 0 | Số chia bằng 1 |
| [12,12] | 4,6 | 1 | 0 | Đoạn một phần tử thỏa nhiều điều kiện |
| [13,13] | 4,6 | 0 | 1 | Đoạn một phần tử không thỏa |
| [1,100] | 6,10,15 | 26 | 74 | Nhiều tập con có cùng lcm |

Ở ca cuối, các tập đơn có tổng16+10+6=32. Mỗi giao cặp có lcm30 và ba bội, nên trừ9; giao bộ ba cũng có ba bội, cộng lại3. Kết quả32-9+3=26.

Nên thêm một ca với d_i=R và đoạn chứa R để kiểm tra dấu bằng khi lcm đúng cận. Một d_i=R+1 phải không đóng góp trên miền dương không vượt R.

### Lời giải tham chiếu bằng duyệt trực tiếp

Với đoạn nhỏ, duyệt từng x từ L tới R và kiểm tra có ít nhất một d_i chia hết x hay không. Nếu có, tăng covered một lần rồi có thể dừng kiểm tra các điều kiện cho x đó.

Cách này có chi phí O((R-L+1)*k), không phù hợp cho đoạn dài tới 10^12 nhưng độc lập với bao hàm loại trừ và lcm. Giữ các điều kiện gốc, gồm cả bản sao và bội dư thừa, để kiểm tra bước rút gọn không làm đổi hợp.

Nếu cần thử công thức đúng một, đếm số **nhãn** điều kiện được thỏa cho mỗi x và chỉ nhận khi bằng1. Không dùng lại bước dừng ngay sau điều kiện đầu tiên của bài đếm hợp.

Với ứng dụng nguyên tố cùng nhau, đối chiếu trực tiếp bằng gcd(x,N)==1 trên đoạn nhỏ. Cách này không phụ thuộc vào phân tích thừa số và việc chỉ giữ các nguyên tố phân biệt.

### Kiểm tra lcm bị chặn

Trên các số nhỏ, tính lcm chính xác bằng một cách có trung gian vừa kiểu rồi đối chiếu:

- Nếu lcm<=R, nhánh phải được giữ và nhận đúng lcm.
- Nếu lcm>R, nhánh phải bị bỏ trước khi cần dùng một tích lớn.
- Với a=4,b=8,R=20, phải giữ lcm8 dù tích thô32 vượt cận.
- Với a=6,b=8,R=20, phải bỏ lcm24.

Thử lcm đúng bằng R và lớn hơn R một chút. Các đầu mút này giúp kiểm tra hướng dấu trong reduced>R/b.

Một bộ kiểm tra cũng phải tránh tạo a*b thô khi muốn xác nhận hàm đang chống tràn. Trên test lớn, dùng cách tính độc lập có kiểu đủ rộng hoặc một công thức kiểm tra an toàn.

### Kiểm tra quá trình sinh tập con

Với k nhỏ và không cắt nhánh, số tập con không rỗng phải là 2^k-1. Mỗi tập con có đúng một dãy chỉ số tăng dần; ghi các chỉ số trên ca nhỏ giúp phát hiện việc lặp thứ tự hoặc bỏ một phần tử.

Dấu phải cộng ở kích thước1,trừ ở2,cộng ở3. Không so dấu với số nguyên mask có chẵn hay lẻ, vì mask=3 có hai bit1 và mask=4 chỉ có một bit1.

Nếu hai tập con cho cùng lcm, vẫn ghi đủ hai số hạng với dấu riêng. Ví dụ6,10,15 cần ba số hạng giao cặp và một số hạng bộ ba dù chúng đều có lcm30.

### Các biến đổi giữ hoặc thay đổi kết quả theo hướng đã biết

- Hoán đổi thứ tự danh sách số chia không đổi đáp án.
- Thêm một bản sao không đổi kích thước hợp.
- Thêm b là bội của một số a đã có không đổi hợp trên miền dương.
- Thêm một điều kiện tùy ý không thể làm covered giảm, và không thể làm uncovered tăng.
- Với cùng danh sách, kết quả trên [L,R] bằng tổng kết quả trên [L,M] và [M+1,R] nếu L<=M<R.
- Mở rộng đoạn thêm một phần tử làm covered tăng0 hoặc1 theo việc phần tử mới có thỏa điều kiện hay không.

Các tính chất bỏ bản sao và bỏ bội không dành cho bài đúng một nhãn. Phân biệt phần được bảo toàn giúp tránh tạo một bộ kiểm thử dựa trên quan hệ không đúng với đối tượng đếm.

### Bất biến kết quả cuối

Cần có:

\[
0\le covered\le R-L+1,
\qquad covered+uncovered=R-L+1.
\]

Nếu danh sách sau rút gọn rỗng, covered=0. Nếu còn điều kiện1,covered bằng toàn đoạn. Nếu chỉ còn một d,số đếm phải đúng hai phép chia trong công thức B(d;L,R).

Các bất biến này là điều kiện cần,chưa đủ chứng minh đáp án. Một giá trị sai vẫn có thể nằm trong cận và cho tổng phần bù đúng, nên cần so với lời giải trực tiếp trên miền nhỏ.

### Kiểm tra quy mô và đọc phản hồi

Nhiều điều kiện dư thừa kiểm tra việc rút gọn; nhiều điều kiện không có quan hệ chia hết và có lcm tập con còn nhỏ kiểm tra số nhánh thực sự phải duyệt. Một ca mà hầu hết lcm vượt R có thể chạy rất nhanh nhưng chưa đại diện trường hợp hàm mũ xấu nhất.

Dùng các số lớn gần cận để kiểm tra tính lcm qua phép chia trước nhân. Dùng đoạn dài và nhiều số hạng để kiểm tra kiểu answer theo cận tổng trị tuyệt đối,không chỉ cận đáp án cuối.

Nếu bị Wrong Answer,đối chiếu lần lượt công thức số bội,lcm của từng tập con,dấu và bước rút gọn. Nếu sai khi có ước chung,kiểm tra có dùng tích thay lcm hay không. Nếu sai trên đoạn không bắt đầu ở1,kiểm tra L-1 và công thức phần bù.

Nếu bị lỗi thực thi,kiểm tra d_i=0 ngoài hợp đồng,tràn trước khi chặn lcm hoặc độ sâu đệ quy nếu đã tăng k quá nhiều. Nếu bị Time Limit Exceeded,tính lại 2^t sau rút gọn và số truy vấn; tối ưu vài phép chia không sửa được một t quá lớn.

Nếu kết quả sai chỉ ở số lớn,xem cả phép nhân lcm và tổng có dấu. Sửa một trong hai nguồn tràn chưa bảo đảm nguồn còn lại đã an toàn.

## 18. Câu hỏi tự kiểm tra

1. **Vì sao cộng riêng số bội gây đếm trùng?** Một x có thể chia hết đồng thời nhiều số trong danh sách.
2. **Giao của các điều kiện chia hết được biểu diễn bằng gì?** Các bội của lcm những số chia được chọn.
3. **Khi nào được thay lcm bằng tích?** Khi các số trong tập con đôi một nguyên tố cùng nhau,như các nguyên tố phân biệt.
4. **Dấu của một tập con phụ thuộc gì?** Số điều kiện được chọn:lẻ cộng,chẵn trừ trong công thức hợp.
5. **Số bội của d trên đoạn đóng [L,R] là gì?** Floor(R/d)-floor((L-1)/d),với miền dương của bài.
6. **Vì sao được bỏ bội của một số đã có khi đếm hợp?** Tập bội của số lớn hơn đó đã nằm trong tập bội của số được giữ.
7. **Bỏ trùng có luôn đúng khi hỏi đúng một nhãn không?** Không.Việc có nhiều nhãn giống nhau có thể làm một x thỏa nhiều điều kiện.
8. **Chặn lcm trước nhân bằng điều kiện nào?** Với reduced=a/gcd(a,b),kiểm tra reduced>R/b để biết lcm>R.
9. **Vì sao được cắt mọi phần mở rộng của một giao rỗng?** Thêm điều kiện chỉ thu nhỏ tập giao,không tạo phần tử mới.
10. **Có bỏ cả vòng for khi một ứng viên cho lcm lớn không?** Không nói chung.Các ứng viên khác có gcd khác và vẫn có thể tạo lcm nhỏ.
11. **Hai tập con cùng lcm có thể chỉ giữ một số hạng không?** Không nếu chưa cộng đúng các hệ số có dấu của chúng.
12. **Đáp án không vượt R có bảo đảm mọi tổng trung gian vừa kiểu không?** Không.Phải chặn cả tổng trị tuyệt đối hoặc dùng cách biểu diễn phù hợp.
13. **Đếm gcd(x,N)=1 dùng những số chia nào?** Các cơ số nguyên tố phân biệt của N,rồi lấy phần bù của hợp các bội.
14. **Tại sao k nhỏ vẫn là yêu cầu quan trọng dù đoạn đếm rất dài?** Số giao cần xét tăng theo2^k,trong khi độ dài đoạn chỉ đi vào các phép chia đếm bội.

Khi đếm theo ước bằng bao hàm loại trừ,hãy xác định đúng tập hợp,giao bằng lcm và dấu của từng bậc. Cùng với rút gọn bảo toàn mục tiêu,cắt nhánh có chứng minh và cận cho mọi trung gian,những yếu tố đó giúp lời giải phù hợp giới hạn thời gian,bộ nhớ của đề.