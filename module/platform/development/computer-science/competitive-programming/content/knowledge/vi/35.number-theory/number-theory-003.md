# Tiền xử lý ước nguyên tố nhỏ nhất cho nhiều truy vấn

Chia thử một số x cần tới O(√x) phép thử trong trường hợp xấu. Khi có rất nhiều truy vấn và mọi số đều không vượt một giới hạn vừa bộ nhớ, việc lặp lại những phép thử giống nhau gây tốn thời gian. Có thể làm một lần tiền xử lý để mỗi bước phân tích sau đó biết ngay cần chia cho số nguyên tố nào.

Bảng SPF, viết tắt của smallest prime factor, lưu ước nguyên tố nhỏ nhất cho từng số trong miền. Nó hỗ trợ kiểm tra nguyên tố trong O(1), lấy một thừa số trong O(1) và phân tích đầy đủ một số bằng O(log x) bước chia. Đổi lại, cần thời gian và bộ nhớ theo giá trị lớn nhất được lập bảng.

Bài học xây SPF bằng một biến thể sàng Eratosthenes, chứng minh vì sao không ghi đè các ô đã có, rồi cài đặt C++17 cho nhiều truy vấn phân tích thừa số. Một phiên bản sàng tuyến tính được giới thiệu sau để so sánh cách đánh đổi giữa thuật toán, bộ nhớ và độ phức tạp cài đặt.

## 1. Xác định miền tiền xử lý và ý nghĩa của SPF

Giả sử mọi truy vấn là số nguyên dương x với 1<=x<=U. Với x>=2, định nghĩa:

\[
SPF[x]=\min\{p:p\text{ là số nguyên tố và }p\mid x\}.
\]

Mọi x>=2 đều có một ước nguyên tố, nên định nghĩa này luôn tồn tại. Nếu x nguyên tố, ước nguyên tố nhỏ nhất chính là x:

\[
x\text{ nguyên tố}\iff x\ge2\text{ và }SPF[x]=x.
\]

Nếu x hợp số, SPF[x] nhỏ hơn x. Ví dụ SPF[12]=2, SPF[15]=3, SPF[49]=7, SPF[97]=97.

### Quy ước cho 0 và 1

Số 1 không có ước nguyên tố. Số 0 nằm ngoài miền truy vấn của bài này; không gán cho nó một kết quả phân tích nguyên tố như các số dương.

Trong mảng cài đặt, dùng:

```text
spf[0] = 0: ô không dùng cho truy vấn.
spf[1] = 1: giá trị riêng để nhận biết trường hợp 1.
```

Giá trị 1 ở spf[1] không nói rằng 1 là số nguyên tố. Mọi vòng phân tích phải dừng khi phần còn lại bằng 1, thay vì tiếp tục chia cho spf[1]=1 rồi không giảm được giá trị.

Khi đầu ra hỏi ước nguyên tố nhỏ nhất của 1, phải dùng quy ước do đề chỉ định. Bài hoàn chỉnh sẽ in 0 để biểu thị không có, dù ô nội bộ spf[1] mang giá trị 1.

### Bảng mẫu từ 1 tới 20

| X | SPF[x] | Phân tích |
|---:|---:|---|
| 1 | 1 theo quy ước | Tích rỗng |
| 2 | 2 | 2 |
| 3 | 3 | 3 |
| 4 | 2 | 2² |
| 5 | 5 | 5 |
| 6 | 2 | 2·3 |
| 7 | 7 | 7 |
| 8 | 2 | 2³ |
| 9 | 3 | 3² |
| 10 | 2 | 2·5 |
| 11 | 11 | 11 |
| 12 | 2 | 2²·3 |
| 13 | 13 | 13 |
| 14 | 2 | 2·7 |
| 15 | 3 | 3·5 |
| 16 | 2 | 2⁴ |
| 17 | 17 | 17 |
| 18 | 2 | 2·3² |
| 19 | 19 | 19 |
| 20 | 2 | 2²·5 |

SPF[x] chỉ là một thừa số của x. Muốn biết toàn bộ phân tích, tiếp tục tra trên x/SPF[x] cho tới khi còn 1.

## 2. Vì sao tiền xử lý có lợi với nhiều truy vấn?

Với Q số không vượt U, chia thử độc lập có cận O(Q√U). Nhiều truy vấn có thể lặp lại việc thử 2,3,5,... trước khi gặp một ước hoặc kết luận nguyên tố.

SPF trả giá của việc biết thừa số một lần cho cả miền. Sau đó mỗi lần chia x cho một ước nguyên tố làm giá trị giảm ít nhất một nửa. Số lần chia của một truy vấn vì thế không vượt floor(log2 x).

Khung chi phí của phương án sàng là:

\[
\text{tiền xử lý theo }U
\quad+\quad O\left(\sum_{j=1}^{Q}(1+\log x_j)\right).
\]

Phần 1 trong tổng bao gồm việc đọc, xử lý và xuất kết quả cho x=1. Không coi truy vấn số 1 là không cần làm bất kỳ công việc nào chỉ vì log1=0.

### Chọn U theo dữ liệu cần trả lời

Nếu đọc được toàn bộ các truy vấn trước, lấy U=max(x_j) thay vì luôn sàng tới giới hạn lớn nhất của đề. Mã hoàn chỉnh lưu các truy vấn, tìm giá trị lớn nhất rồi dựng bảng một lần.

Nếu cần trả lời ngay khi dữ liệu tới và đề đã cho một cận U vừa bộ nhớ, có thể tiền xử lý toàn miền đó trước. Một bảng chỉ dựng tới giá trị cũ không hỗ trợ truy cập một truy vấn lớn hơn chỉ bằng việc nới kích thước vector và để các ô mới bằng 0; phần mới chưa được sàng.

U là cận giá trị, không phải số lượng truy vấn. Một triệu truy vấn đều bằng 10 chỉ cần bảng tới 10; một truy vấn bằng 10^12 lại yêu cầu bảng có khoảng một nghìn tỷ ô nếu dùng SPF trực tiếp toàn miền.

## 3. Dựng SPF bằng sàng các bội

Khởi tạo mọi ô bằng 0, ngoại trừ spf[1]=1. Giá trị 0 ở x>=2 có nghĩa chưa có nguyên tố nhỏ hơn đánh dấu x, không có nghĩa x sẽ luôn được kết luận nguyên tố.

Duyệt p từ 2 tới U:

1. Nếu spf[p] khác 0, bỏ qua vì p đã có một ước nguyên tố nhỏ hơn.
2. Nếu spf[p]=0, p là nguyên tố. Gán spf[p]=p.
3. Duyệt các bội p²,p²+p,p²+2p,... không vượt U. Với mỗi bội chưa được gán, đặt SPF của nó bằng p.

Các p được xét tăng dần, nên lần đầu một hợp số được đánh dấu chính là từ nguyên tố nhỏ nhất chia nó.

### Vì sao bắt đầu từ p²?

Một bội p*t với 2<=t<p có một thừa số nguyên tố q của t nhỏ hơn p. Bội đó đã được xử lý khi xét q; nó không cần được p đánh dấu lần đầu.

Riêng p không phải hợp số, nên được gán spf[p]=p trực tiếp. Nếu p²>U, không có bội mới nào cần xử lý từ p trong miền, nhưng vẫn phải giữ giá trị của chính p.

Ví dụ ở p=5, các bội 10,15,20 đều đã có ước nhỏ hơn là 2 hoặc 3. Bội đầu có thể nhận SPF bằng 5 là 25.

### Vì sao không ghi đè ô đã có?

Số 30 được đánh dấu 2 khi xử lý p=2. Đến p=3 hoặc p=5, nó vẫn chia hết cho những p đó, nhưng ước nhỏ nhất phải giữ là 2.

Nếu ghi spf[multiple]=p ở mọi lượt, ô có thể trở thành một thừa số lớn hơn và không còn đúng định nghĩa SPF. Dù một số biến thể vẫn dùng một thừa số bất kỳ để phân tích, các phép kiểm tra và chứng minh trong bài này yêu cầu đúng thừa số nhỏ nhất.

Điều kiện `spf[multiple] == 0` là phần giữ ý nghĩa dữ liệu, không chỉ là một tối ưu bỏ thao tác ghi.

## 4. Hàm dựng bảng C++17

```cpp
#include <vector>
using namespace std;

vector<int> buildSPF(int limit) {
    // Hop dong: limit >= 1 va du bo nho cho limit + 1 o.
    vector<int> spf(limit + 1, 0);
    spf[1] = 1;

    for (int p = 2; p <= limit; ++p) {
        if (spf[p] != 0) {
            continue;
        }
        spf[p] = p;

        if (p > limit / p) {
            continue;
        }
        for (long long multiple = 1LL * p * p;
             multiple <= limit; multiple += p) {
            if (spf[static_cast<int>(multiple)] == 0) {
                spf[static_cast<int>(multiple)] = p;
            }
        }
    }
    return spf;
}
```

### Cận bình phương và kiểu trung gian

Điều kiện p>limit/p kiểm tra p²>limit mà không nhân p*p bằng int trước. Khi cần điểm bắt đầu, `1LL * p * p` đưa phép nhân sang long long ngay từ đầu.

Biến multiple cũng là long long để bước tăng sau bội hợp lệ cuối không tràn int. Theo bài hoàn chỉnh, limit<=2*10^6 nên các giá trị này cách xa cận long long; việc chuyển chỉ số về int chỉ xảy ra khi multiple<=limit.

Nếu viết `long long start = p * p`, hai toán hạng p kiểu int vẫn có thể được nhân bằng int rồi mới gán. Kiểu của biến nhận không tự thay kiểu của một phép toán đã được đánh giá.

### Không dừng vòng ngoài ở căn rồi quên các số nguyên tố lớn

Phần đánh dấu các bội chỉ cần nguyên tố p<=√U. Nhưng hàm còn phải gán spf[p]=p cho mọi nguyên tố tới U, kể cả những số lớn hơn căn.

Mã tiếp tục vòng ngoài tới limit và chỉ bỏ bước đánh dấu khi p²>limit. Một cách cài khác có thể sàng tới căn rồi quét các ô còn trống để gán chính chỉ số của chúng; cần làm đầy đủ bước đó trước truy vấn.

## 5. Chứng minh bảng lưu đúng ước nhỏ nhất

Giả sử đang xét p theo thứ tự tăng dần.

Nếu p hợp số, gọi q là ước nguyên tố nhỏ nhất của p. Khi đó q<p và q<=√p. P là một bội không nhỏ hơn q², nên đã được đánh dấu khi xử lý q. Vì vậy một p còn có spf[p]=0 không thể là hợp số; nó là nguyên tố và gán spf[p]=p là đúng.

Với một hợp số x<=U, gọi q=SPF[x] theo định nghĩa toán học. Ta có x>=q², nên vòng bội của q sẽ xét x. Không nguyên tố nhỏ hơn q chia x, nên x chưa được đánh dấu ở các lượt trước; nó nhận q tại lượt này.

Các lượt sau không ghi đè, vì ô đã khác 0. Do đó giá trị cuối cùng của mọi hợp số chính là ước nguyên tố nhỏ nhất. Cùng với bước gán các nguyên tố và quy ước riêng cho 1, toàn bảng đúng hợp đồng.
## 6. Phân tích một số sau khi đã có bảng

Với phần còn lại x>1, p=spf[x] là một số nguyên tố chia hết x. Lấy hết số mũ của p rồi lặp lại với phần còn lại:

```cpp
#include <cassert>
#include <utility>
#include <vector>
using namespace std;

vector<pair<int, int>> factorizeWithSPF(int value, const vector<int>& spf) {
    // Hop dong: spf da dung dung va bao phu value >= 1.
    assert(value >= 1 && static_cast<size_t>(value) < spf.size());
    vector<pair<int, int>> factors;

    while (value > 1) {
        int p = spf[value];
        int exponent = 0;
        while (value % p == 0) {
            value /= p;
            ++exponent;
        }
        factors.push_back({p, exponent});
    }
    return factors;
}
```

Ở đây value được truyền theo giá trị. Hàm được phép chia nhỏ nó mà không sửa giá trị truy vấn đang lưu ở bên ngoài. Bảng SPF được truyền bằng tham chiếu const để không sao chép cả bảng cho mỗi lần gọi.

Không truyền vector SPF theo giá trị một cách vô tình: việc sao chép O(U) ô trong mỗi truy vấn có thể lấn át hoàn toàn lợi ích của bước phân tích O(log x).

### Ví dụ phân tích 360

Bắt đầu value=360:

```text
spf[360] = 2
360 / 2 = 180
180 / 2 = 90
90 / 2 = 45
45 không chia hết 2 => lưu (2,3)

spf[45] = 3
45 / 3 = 15
15 / 3 = 5
5 không chia hết 3 => lưu (3,2)

spf[5] = 5
5 / 5 = 1 => lưu (5,1), kết thúc.
```

Kết quả là [(2,3),(3,2),(5,1)]. Số ước nguyên tố phân biệt là 3, còn tổng số lần lấy thừa số là 3+2+1=6.

Với số nguyên tố 97, spf[97]=97, nên chỉ cần một lần chia thành 1. Không còn phải thử 2,3,5,7,... trong truy vấn này; công việc nhận diện thừa số đã được trả ở tiền xử lý.

### Vì sao các cơ số trong kết quả tăng dần?

P là ước nguyên tố nhỏ nhất của phần còn lại. Sau khi chia hết mọi bản sao của p, phần còn lại không chứa p và cũng không có ước nguyên tố nhỏ hơn p.

Lấy một thương không tạo thêm thừa số nguyên tố mới. Vì vậy nếu còn value>1 thì SPF tiếp theo phải lớn hơn p. Các cặp được trả đã tăng dần, không cần sort lại.

Nếu chỉ chia value một lần rồi thêm (p,1), những lần tiếp theo có thể gặp lại cùng p. Cách đó vẫn có thể tạo một danh sách thừa số có lặp, nhưng chưa đúng định dạng gom số mũ của bài này.

### Tính đúng và số bước

Giữ N là giá trị truy vấn gốc. Mỗi lần chia p làm giảm value và chuyển đúng một thừa số p sang phần kết quả. Bất biến:

\[
N=\left(\prod_{(p,e)\text{ đã lấy}}p^e\right)\cdot value.
\]

Mỗi p lấy từ bảng đúng nên là nguyên tố và chia hết phần hiện tại. Khi value=1, toàn bộ số đã được phân tích; các số mũ dương được gom đầy đủ và thứ tự cơ số tăng.

Mỗi lần chia thành công giảm value ít nhất một nửa vì p>=2. Với N>=2, số lần chia không vượt floor(log2 N). Có thêm tối đa một phép kiểm tra dừng cho mỗi nhóm thừa số, nên thời gian O(log N), không phải O(√N).

Với N=1, trả danh sách rỗng trong O(1). Danh sách dùng O(k) bộ nhớ nếu có k cơ số phân biệt; các biến ngoài danh sách chỉ cần O(1).

## 7. Những truy vấn O(1) và những truy vấn cần đi hết phân tích

Khi 1<=x<=U và bảng đã dựng đúng:

| Yêu cầu | Cách dùng | Chi phí |
|---|---|---|
| Kiểm tra x nguyên tố | x>=2 và spf[x]==x | O(1) |
| Lấy ước nguyên tố nhỏ nhất | spf[x] nếu x>=2 | O(1) |
| Lấy một cặp ước | spf[x] và x/spf[x], với x>=2 | O(1) |
| Phân tích đầy đủ | Chia lặp theo SPF | O(log x) với x>=2 |
| Đếm cơ số phân biệt | Số cặp trong phân tích | O(log x) nếu chưa có phân tích |
| Đếm cả số lần lặp thừa số | Tổng các số mũ | O(log x) nếu chưa có dữ liệu phụ |

Với một x nguyên tố, cặp ước ở dòng thứ ba là (x,1), không phải hai ước thực sự nằm giữa 1 và x. Nếu bài cần một ước thực sự để chứng minh hợp số, phải kiểm tra x hợp số trước.

SPF không phải bảng số lượng ước. Giá trị spf[12]=2 không có nghĩa 12 chỉ có hai ước dương; 12 có sáu ước dương là 1,2,3,4,6,12.

Một thao tác dùng phân tích có thể được bổ sung bảng riêng để trả nhanh hơn. Nhưng chi phí xây và lưu bảng đó phải được tính thêm, không gọi mọi dữ liệu suy ra từ SPF là đã có sẵn O(1).

## 8. Chi phí của tiền xử lý và toàn bộ truy vấn

Ở sàng các bội, chỉ những p nguyên tố chạy vòng đánh dấu. Số bội được ghé ở một p không vượt U/p. Cận quen thuộc của tổng nghịch đảo các số nguyên tố cho tổng O(U log log U) khi U đủ lớn.

Cộng với khởi tạo mảng và quét các chỉ số, tiền xử lý vẫn có cận đó; với U=1 hoặc U=2, chỉ có lượng công việc hằng số nhỏ. Bộ nhớ là U+1 số nguyên, tức O(U).

### Một ô chỉ được gán lần đầu không có nghĩa sàng O(U)

Số 30 có thể được ghé ở vòng của 2,3,5. Chỉ lần đầu ghi một giá trị mới; các lần còn lại vẫn kiểm tra `spf[30] == 0` rồi bỏ qua.

Vì vậy đếm số lần gán thành công chưa đủ để đếm tổng số bước. Phiên bản sàng tuyến tính ở phần sau mới tổ chức mỗi hợp số được sinh đúng một lần theo một cặp thích hợp.

### Cộng cả truy vấn và lượng đầu ra

Với Q truy vấn x_j, tổng chi phí của phiên bản chính là:

\[
O\left(U\log\log U+
       \sum_{j=1}^{Q}(1+\log x_j)\right),
\]

với cách hiểu tiền xử lý hằng số ở miền U rất nhỏ. Có thể dùng cận đơn giản O(U log log U+Q log U) cho U>=2 và xử lý U=1 riêng trong diễn giải.

Mỗi truy vấn in số lượng cặp cùng các thừa số, nên còn công việc theo số cặp được xuất. Nó đã được bao phủ bởi cận phân tích trên; không có cách xuất nhiều cặp mà không dành thời gian cho chúng.

Nếu chương trình lưu toàn bộ truy vấn để lấy max, bộ nhớ là O(U+Q), ngoài danh sách phân tích của truy vấn đang xử lý. Nếu biết trước U và xử lý ngay từng số, có thể tránh mảng Q truy vấn nhưng không giảm vùng SPF theo U.

## 9. Bài toán hoàn chỉnh

Cho Q số nguyên dương x. Với mỗi số, hãy in ước nguyên tố nhỏ nhất và phân tích thừa số nguyên tố theo dạng các cặp (p,e) tăng dần theo p.

Ràng buộc:

\[
1\le Q\le200000,
\qquad 1\le x\le2000000.
\]

Ngân sách bộ nhớ minh họa là 64 MiB. Các truy vấn độc lập, có thể trùng nhau. Chương trình được phép đọc hết truy vấn trước khi in kết quả.

### Dữ liệu vào và ra

Dòng đầu chứa Q. Q dòng tiếp theo, mỗi dòng chứa một x.

Với mỗi truy vấn x>=2, in một dòng:

```text
s k p1 e1 p2 e2 ... pk ek
```

Trong đó s là ước nguyên tố nhỏ nhất, k là số cơ số nguyên tố phân biệt, và x=p1^e1*...*pk^ek.

Với x=1, in `0 0`: không có ước nguyên tố nhỏ nhất và danh sách phân tích rỗng. Số 0 đầu dòng là kí hiệu không tồn tại theo đề, không phải một thừa số của 1.

Ví dụ vào:

```text
6
1
2
12
49
360
97
```

Ví dụ ra:

```text
0 0
2 1 2 1
2 2 2 2 3 1
7 1 7 2
2 3 2 3 3 2 5 1
97 1 97 1
```

Dòng của 360 bắt đầu bằng `2 3`, nghĩa là ước nhỏ nhất 2 và ba cơ số phân biệt. Phần sau là các cặp (2,3),(3,2),(5,1).

## 10. Cài đặt C++17 đầy đủ

```cpp
#include <algorithm>
#include <cassert>
#include <iostream>
#include <utility>
#include <vector>
using namespace std;

vector<int> buildSPF(int limit) {
    vector<int> spf(limit + 1, 0);
    spf[1] = 1;

    for (int p = 2; p <= limit; ++p) {
        if (spf[p] != 0) {
            continue;
        }
        spf[p] = p;
        if (p > limit / p) {
            continue;
        }
        for (long long multiple = 1LL * p * p;
             multiple <= limit; multiple += p) {
            int index = static_cast<int>(multiple);
            if (spf[index] == 0) {
                spf[index] = p;
            }
        }
    }
    return spf;
}

vector<pair<int, int>> factorizeWithSPF(int value, const vector<int>& spf) {
    assert(value >= 1 && static_cast<size_t>(value) < spf.size());
    vector<pair<int, int>> factors;
    while (value > 1) {
        int p = spf[value];
        int exponent = 0;
        while (value % p == 0) {
            value /= p;
            ++exponent;
        }
        factors.push_back({p, exponent});
    }
    return factors;
}

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int queryCount;
    if (!(cin >> queryCount)) {
        return 0;
    }
    vector<int> queries(queryCount);
    int limit = 1;
    for (int& value : queries) {
        cin >> value;
        limit = max(limit, value);
    }

    vector<int> spf = buildSPF(limit);
    for (int value : queries) {
        vector<pair<int, int>> factors = factorizeWithSPF(value, spf);
        int smallest = value == 1 ? 0 : spf[value];
        cout << smallest << ' ' << factors.size();
        for (const auto& factor : factors) {
            cout << ' ' << factor.first << ' ' << factor.second;
        }
        cout << '\n';
    }
    return 0;
}
```

### Vì sao mọi lần truy cập đều nằm trong bảng?

Limit bắt đầu bằng 1 và được cập nhật bằng giá trị lớn nhất của các truy vấn dương. Vì vậy spf có các chỉ số 0 tới limit, chứa đủ cả spf[1] khi mọi truy vấn đều bằng 1.

Trong phân tích, value chỉ giảm qua phép chia cho p>=2. Nó không vượt giá trị truy vấn gốc, nên mọi value>1 cần tra đều nằm trong miền đã tiền xử lý.

Assert thể hiện hợp đồng hàm, không thay cho sàng đúng. Nếu dùng một bảng còn ô 0 ở x>=2, phép `% p` có thể chia cho 0 dù chỉ số nằm trong mảng. Đề và quy trình gọi giữ cả hai điều kiện: đúng miền và bảng hoàn chỉnh.

### Tính đúng của chương trình

Hàm dựng cho đúng SPF của mọi giá trị tới limit. Mỗi truy vấn được phân tích bằng những thừa số nguyên tố đã biết, lấy hết số mũ và dừng khi còn 1, nên danh sách đúng và tăng dần.

Ước nhỏ nhất được lấy từ bảng khi value>=2. Với value=1, chương trình đổi từ quy ước nội bộ sang kí hiệu đầu ra 0 và trả danh sách rỗng. Do đó mọi dòng đáp ứng đúng định dạng và ý nghĩa đề bài.

### Ước lượng vùng lưu dưới ràng buộc

Với int 4 byte, bảng tới 2000000 dùng 2000001 ô, khoảng 8 MB thập phân, tức khoảng 7.63 MiB. Mảng 200000 truy vấn dùng thêm khoảng 0.8 MB; danh sách cặp hiện tại nhỏ hơn nhiều so với hai vùng đó.

Một số không vượt 2000000 có không quá 20 lần chia lấy thừa số, vì 2^20<=2000000<2^21. Đó là cận theo số lần lặp, không phải số lượng cơ số phân biệt bắt buộc phải có.

Tính bộ nhớ theo kích thước kiểu thực tế của môi trường và cả những dữ liệu thêm vào sau này. Mã không giữ danh sách thừa số của mọi truy vấn đồng thời; nó tạo, in và bỏ danh sách từng truy vấn.
## 11. Một cách dựng khác: sàng tuyến tính

Sàng tuyến tính duy trì thêm danh sách các nguyên tố đã gặp. Với mỗi i từ 2 tới U:

1. Nếu spf[i]=0, i là nguyên tố; gán spf[i]=i và thêm i vào danh sách.
2. Với các nguyên tố p tăng dần, chỉ sinh hợp số i*p khi p<=spf[i] và i*p<=U.
3. Gán spf[i*p]=p.

Điều kiện p<=spf[i] quyết định việc mỗi hợp số chỉ được sinh một lần. Không bỏ nó rồi vẫn gọi thuật toán là sàng tuyến tính.

### Cài đặt thay thế cho hàm dựng bảng

```cpp
#include <vector>
using namespace std;

vector<int> buildSPFLinear(int limit) {
    // Hop dong: limit >= 1, kich thuoc mang vua mien chi so va bo nho.
    vector<int> spf(limit + 1, 0);
    vector<int> primes;
    spf[1] = 1;

    for (int i = 2; i <= limit; ++i) {
        if (spf[i] == 0) {
            spf[i] = i;
            primes.push_back(i);
        }
        for (int p : primes) {
            if (p > spf[i] || p > limit / i) {
                break;
            }
            spf[i * p] = p;
        }
    }
    return spf;
}
```

Mã có thể thay buildSPF trong bài hoàn chỉnh mà không thay hàm phân tích hay định dạng đầu ra. Hai cách dựng phải trả cùng bảng theo định nghĩa và cùng quy ước ở 0,1.

Điều kiện p<=limit/i được kiểm tra trước phép nhân. Vì i,p dương, nó bảo đảm i*p<=limit; tích dùng làm chỉ số vì thế vừa int theo cận của bài. Với giới hạn khác, còn phải bảo đảm limit+1 và mọi chỉ số vòng lặp được biểu diễn đúng.

### Vì sao gán p là ước nhỏ nhất?

Khi p<=spf[i], mọi ước nguyên tố của i đều không nhỏ hơn p. Do đó trong tích i*p, không có ước nguyên tố nào nhỏ hơn p và chính p chia hết tích. Vậy SPF[i*p]=p.

Lấy một hợp số x và gọi p là ước nguyên tố nhỏ nhất của nó. Viết i=x/p. Mọi ước nguyên tố của i đều không nhỏ hơn p, nên p<=spf[i]. Khi xử lý i, p đã có trong danh sách nguyên tố và cặp này sẽ sinh x.

Một lần sinh x theo quy tắc trên buộc p=SPF[x], nên p được xác định duy nhất, còn i=x/p cũng duy nhất. Vì vậy mỗi hợp số được gán đúng một lần, không cần kiểm tra ô đích còn 0 hay không.

### Vì sao thời gian là O(U)?

Mỗi lượt vòng trong thành công tương ứng một hợp số khác nhau, nên tổng số lượt thành công không vượt U. Mỗi i có thể có thêm một lượt gặp điều kiện dừng, tạo thêm O(U) công việc trên toàn vòng ngoài.

Khởi tạo bảng và xử lý các số nguyên tố cũng O(U). Tổng tiền xử lý là O(U), bộ nhớ O(U) cho SPF và danh sách nguyên tố.

Điều này khác sàng các bội, nơi một hợp số có thể được ghé nhiều lần nhưng chỉ được ghi lần đầu. Bản tuyến tính có một quy tắc sinh duy nhất, không chỉ là bỏ thao tác ghi đè.

### Chọn phiên bản nào?

Sàng các bội dễ liên hệ với Eratosthenes và có thể đáp ứng tốt các giới hạn vừa phải. Sàng tuyến tính có cận O(U) và thuận tiện khi cần thêm danh sách nguyên tố, nhưng thêm một danh sách cùng quy tắc giới hạn p phải giữ đúng.

Ký hiệu O(U) không tự khẳng định mọi bản tuyến tính đều chạy nhanh hơn mọi bản sàng bội trên từng môi trường. Hệ số, cách truy cập bộ nhớ và dữ liệu phụ cũng tham gia. Chọn một phiên bản đủ đáp ứng ràng buộc, hiểu rõ bất biến và kiểm tra đúng nó.

## 12. Dùng kết quả phân tích và tiền xử lý thêm theo yêu cầu

### Số ước dương

Nếu x=p1^e1*...*pk^ek thì mỗi ước dương chọn độc lập số mũ của pi trong [0,ei]. Vì vậy:

\[
\tau(x)=\prod_{i=1}^{k}(e_i+1).
\]

Với 360=2^3*3^2*5, số ước là 4*3*2=24. Với x=1, danh sách rỗng cho tích bằng 1, đúng với một ước dương duy nhất của 1.

Có thể tính tau trong lúc đọc các cặp phân tích. Nếu chỉ cần tau, không nhất thiết phải giữ vector các cặp sau khi đã nhân đóng góp của mỗi số mũ.

Giới hạn kiểu của kết quả và trung gian phụ thuộc miền x cùng công thức. Không dùng việc SPF vừa int để suy ra mọi biểu thức xây từ nó cũng vừa int trong một bài tổng quát.

### Chính phương và thừa số lớn nhất

X dương là chính phương khi và chỉ khi mọi số mũ trong phân tích đều chẵn. Số 1 có danh sách rỗng và thỏa điều kiện, phù hợp 1=1².

Với x>=2, cặp cuối có cơ số nguyên tố lớn nhất vì kết quả đã tăng dần. Với x=1, không có cơ số nào; cần xử lý theo quy ước đầu ra thay vì lấy phần tử cuối của danh sách rỗng.

Một bảng SPF chỉ cung cấp cơ số nhỏ nhất trực tiếp. Muốn có cơ số lớn nhất bằng cách đọc cặp cuối, vẫn phải đi qua phân tích hoặc có một bảng tiền xử lý riêng.

### Đếm thừa số cho mọi số trong miền

Nếu chỉ hỏi số lượng thừa số, có thể tổng hợp thêm hai bảng từ SPF:

- total[x]: số thừa số nguyên tố tính cả lặp, tức tổng các số mũ.
- distinct[x]: số cơ số nguyên tố phân biệt.

Đặt total[1]=distinct[1]=0. Với x>=2, lấy p=spf[x],y=x/p. Khi ấy:

\[
total[x]=total[y]+1,
\]

\[
distinct[x]=distinct[y]+[y\bmod p\ne0].
\]

Dấu ngoặc vuông bằng 1 khi điều kiện đúng, bằng 0 khi sai. Nếu y còn chia hết cho p, cơ số p đã có trong y; nếu không, p là một cơ số mới so với phần y.

Ví dụ x=12,p=2,y=6: y còn chia hết 2, nên distinct[12]=distinct[6]=2, còn total[12]=total[6]+1=3. Với x=15,p=3,y=5, thêm một cơ số mới nên distinct[15]=2.

Vì y<x, duyệt x tăng dần từ 2 tới U sẽ dùng dữ liệu đã có. Sau O(U) thời gian bổ sung, hai loại truy vấn này trả trong O(1), nhưng phải giữ thêm hai mảng và tính bộ nhớ theo cách lưu chúng.

Đây là ví dụ về việc biến truy vấn O(log x) thành O(1) bằng tiền xử lý đúng đại lượng cần hỏi. Nếu đề không hỏi những đại lượng đó, không cần giữ sẵn mọi bảng phụ.

### Nhiều truy vấn trùng nhau

Các truy vấn cùng x có cùng phân tích. Có thể cân nhắc lưu kết quả nếu một bài có rất nhiều truy vấn trùng và còn nhiều xử lý phụ đắt phía sau.

Tuy nhiên, riêng phân tích SPF đã có ít bước chia. Lưu vector thừa số cho mọi x được hỏi dùng thêm bộ nhớ và quản lý nhiều vùng cấp phát; nó không phải điều kiện cần của cận chương trình chính.

Nếu vẫn phải in đầy đủ kết quả cho từng lần hỏi, đầu ra trùng vẫn phải được xuất đủ. Bộ nhớ cache không xóa chi phí theo tổng kích thước đầu ra mà đề yêu cầu.

## 13. Khi nào SPF toàn miền không phù hợp?

| Dữ liệu của bài | Hướng cần cân nhắc |
|---|---|
| Rất ít số, miền lớn | Chia thử hoặc một phương pháp phân tích phù hợp cận giá trị |
| Rất nhiều số trong miền nhỏ, cần thừa số | SPF dùng chung tiền xử lý là một lựa chọn trực tiếp |
| Chỉ hỏi nguyên tố hay không | Một bảng đánh dấu nguyên tố có thể đủ, không nhất thiết giữ một int SPF cho mỗi số |
| Nhiều số lớn nhưng căn của cận còn nhỏ | Sàng danh sách nguyên tố tới căn rồi chia thử bằng danh sách đó |
| Chỉ hỏi trong một đoạn hẹp ở vị trí rất lớn | Cần xem mô hình sàng phân đoạn hoặc phương pháp theo đoạn, thay vì lập bảng từ 0 tới đầu mút lớn |

### Giá trị lớn nhất quyết định bộ nhớ

Nếu U=10^12 và mỗi ô SPF dùng 4 byte, riêng bảng cần khoảng 4*10^12 byte. Một truy vấn duy nhất cũng không làm vùng đó nhỏ lại.

Không cấp phát vector theo một giá trị cực lớn chỉ vì Q nhỏ. Khi miền rộng và thưa, cần tận dụng số lượng truy vấn hoặc cấu trúc khoảng thay vì đánh dấu mọi số không được hỏi.

Ngược lại, nếu mọi x<=2*10^6 nhưng Q lớn, chi phí vài triệu ô có thể được chia sẻ qua hàng trăm nghìn truy vấn. Đây là tình huống của bài hoàn chỉnh.

### SPF không giống bảng boolean nguyên tố

Một bảng chỉ đánh dấu nguyên tố biết x hợp số nhưng chưa biết chia x cho nguyên tố nào. Muốn phân tích, còn phải tìm một ước bằng cách khác hoặc lưu thêm SPF.

Một bit hay một byte tại mỗi x có thể đủ cho câu hỏi đúng–sai, nhưng SPF phải biểu diễn được cả một nguyên tố lớn gần U. Không lưu SPF bằng một kiểu chỉ chứa tới 65535 nếu U có thể lớn hơn và không có một biểu diễn đặc biệt đã thiết kế rõ ràng.

Mỗi bảng phục vụ một loại thao tác. Tên gọi chung là sàng không có nghĩa lượng thông tin và dung lượng mỗi ô đều giống nhau.

### Mở rộng bảng sau khi đã dùng

Nếu đã sàng tới U rồi nhận một giá trị lớn hơn, chỉ resize bảng không làm các ô mới đúng. Đặc biệt, chạy lại nguyên vòng sàng trên mảng cũ có thể bỏ qua các p đã được gán, trong khi các bội của chúng ở phần mới vẫn cần đánh dấu.

Có thể dựng lại bảng từ đầu tới một cận mới khi tổng chi phí cho phép, hoặc thiết kế một phương pháp mở rộng có quản lý các nguyên tố cũ và phần mới. Bài chính tránh vấn đề bằng việc đọc hết truy vấn trước và biết max ngay từ đầu.

Dùng đúng cận đã lập bảng là một tiền điều kiện của truy vấn, không phải một tối ưu có thể bỏ qua khi chỉ số vượt ít.

## 14. Những lỗi thường gặp

| Lỗi | Hậu quả hoặc cách sửa |
|---|---|
| Gán spf[1]=1 rồi kết luận spf[x]==x luôn là nguyên tố | Cần điều kiện x>=2; số 1 không nguyên tố |
| Phân tích khi value>=1 thay vì value>1 | Có thể chia cho 1 mãi và không kết thúc |
| Đưa 0 vào hàm phân tích số dương | Spf[0]=0 không phải một thừa số, có thể gây chia cho 0 |
| Dựng vector chỉ có U ô nhưng truy cập spf[U] | Thiếu ô chỉ số lớn nhất; cần U+1 ô |
| Chỉ sàng tới căn rồi không gán các nguyên tố còn lại | Một số truy vấn nhận SPF=0 dù nằm trong bảng |
| Ghi đè SPF ở mọi bội | Mất ý nghĩa ước nhỏ nhất |
| Bắt đầu từ p² nhưng không gán chính spf[p] | Các nguyên tố không nhận đúng giá trị |
| Tính p*p bằng int trước khi gán long long | Có thể tràn ngay ở phép nhân trung gian |
| Chỉ lấy một bản sao của p nhưng in như đã gom đủ số mũ | Kết quả có thể thiếu số mũ hoặc lặp cơ số |
| Truyền bảng SPF theo giá trị mỗi truy vấn | Sao chép O(U) ô không cần thiết |
| Truy vấn vượt limit | Truy cập ngoài mảng hoặc dùng vùng chưa được sàng |
| Ghi O(U) cho sàng bội vì mỗi ô chỉ được gán một lần | Bỏ các lượt ghé lại không gán; cận chuẩn là O(U log log U) |
| Bỏ điều kiện p<=spf[i] trong sàng tuyến tính | Không còn chứng minh mỗi hợp số được sinh đúng một lần |
| Coi số truy vấn Q là cận giá trị U | Có thể thiếu bảng hoặc cấp phát theo một đại lượng không liên quan |
| Lập bảng theo số dư x modulo M rồi phân tích x gốc | Thừa số của x nói chung không được giữ khi lấy modulo tùy ý |

### Điều kiện chỉ số và điều kiện dữ liệu khác nhau

Value nằm trong [1,U] chỉ bảo đảm có ô để đọc. Muốn lấy p=spf[value] rồi chia, bảng còn phải đã được dựng đúng và p phải là một số nguyên tố chia value.

Một kiểm tra assert về kích thước không xác nhận nội dung bảng. Ngược lại, một bảng đúng tới U không cho phép đọc U+1. Cần giữ đồng thời cả hai điều kiện.

### Giữ số gốc khi cần đầu ra hoặc kiểm tra

Hàm phân tích nhận value theo giá trị để chia nhỏ được phần còn lại. Khi tự viết trực tiếp trong main, đừng làm mất số gốc rồi dùng phần còn lại bằng 1 để phân loại truy vấn hoặc đối chiếu tích.

Có thể giữ original và remaining riêng, hoặc dùng kết quả trả về cùng biến truy vấn chưa bị sửa. Việc có hai biến không làm đổi cấp bộ nhớ và giúp bất biến của bài rõ ràng hơn.

## 15. Tự tạo ca kiểm thử và đối chiếu

Các gợi ý sau dành cho quá trình luyện tập. Chúng chưa phải thông báo mã đã được biên dịch, đã chạy hay đã nhận Accepted.

### Những miền nhỏ cần kiểm tra

- U=1, mọi truy vấn bằng 1: bảng vẫn có spf[1], phân tích rỗng và đầu ra `0 0`.
- U=2: spf[2]=2, không cần một vòng đánh dấu bội nào.
- U=4: bội đầu tiên 2² phải nhận SPF=2.
- U=49: số 49 phải nhận 7, kiểm tra bội đúng ở cận cuối.
- U=100: nguyên tố 97 lớn hơn √U vẫn phải có spf[97]=97.
- Nhiều truy vấn cùng một giá trị: kết quả giữ nguyên và bảng không bị sửa khi phân tích.

Dùng nhiều giới hạn khác nhau giúp kiểm tra khởi tạo và các nhánh không chạy. Đừng chỉ dựng một bảng rất lớn rồi thử vài giá trị nhỏ, vì như vậy có thể không phát hiện lỗi khi limit=1 hoặc limit<4.

### Các truy vấn phân tích tính được bằng tay

| X | Ước nhỏ nhất theo đầu ra | Các cặp (p,e) |
|---:|---:|---|
| 1 | 0 | Rỗng |
| 2 | 2 | (2,1) |
| 12 | 2 | (2,2),(3,1) |
| 49 | 7 | (7,2) |
| 97 | 97 | (97,1) |
| 360 | 2 | (2,3),(3,2),(5,1) |
| 1024 | 2 | (2,10) |
| 2000000 | 2 | (2,7),(5,6) |

Ca cuối kiểm tra giá trị lớn nhất được phép và tổng số mũ nhiều hơn một. Nó không có nghĩa mọi truy vấn cận trên đều cần 20 bước chia; đó chỉ là cận tổng quát từ lũy thừa của 2.

### Tham chiếu bảng bằng tìm ước trực tiếp

Với U nhỏ, kiểm tra riêng từng x>=2 bằng cách thử d từ 2 tới x, lấy d đầu tiên chia hết x. Ước d nhỏ nhất lớn hơn 1 luôn là nguyên tố; nếu nó hợp số thì một ước nhỏ hơn của d cũng chia x, trái với cách chọn.

Giá trị đó phải bằng SPF[x]. Cách tham chiếu này chậm nhưng không dùng lại quy trình đánh dấu các bội cần kiểm tra.

Ngoài ra, có thể kiểm tra tính nguyên tố của x bằng thử mọi d trong [2,x) trên miền nhỏ, rồi đối chiếu với mệnh đề spf[x]==x. Giữ nhánh x>=2 để không coi spf[1]=1 là một xác nhận nguyên tố.

Nếu cài cả sàng bội lẫn sàng tuyến tính, hai bảng phải bằng nhau trên cùng miền. Tuy vậy, sự đồng ý của hai cách vẫn nên được đối chiếu thêm với định nghĩa trực tiếp, nhất là phần quy ước 0,1.

### Tham chiếu phân tích và kiểm tra từng cặp

Trên số nhỏ, phân tích độc lập bằng chia thử, rồi so toàn bộ danh sách (p,e). Với kết quả từ SPF, kiểm tra:

1. Cơ số lớn hơn 1, tăng nghiêm ngặt và là nguyên tố.
2. Mọi số mũ đều dương.
3. Chia dần một bản sao của x theo từng cơ số đúng số mũ, kiểm tra chia hết ở mỗi lần.
4. Sau toàn bộ các cặp, phần còn lại phải bằng 1.
5. Nếu x>=2, cơ số của cặp đầu phải bằng spf[x].

Dùng chia dần giúp tránh việc một danh sách sai tạo tích quá lớn trong bộ kiểm tra. Nhưng vẫn phải xác nhận cơ số nguyên tố: danh sách (4,1),(9,1) có thể chia hết 36 mà chưa phải phân tích nguyên tố chuẩn.

X=1 phải có danh sách rỗng. Không thêm (1,1) để làm tích bằng 1; đó là một cơ số không nguyên tố và làm sai số lượng thừa số phân biệt.

### Các bất biến và quan hệ tạo thêm test

Với mỗi x>=2 trong bảng:

\[
2\le SPF[x]\le x,
\qquad x\bmod SPF[x]=0.
\]

SPF[x] phải nguyên tố và không có nguyên tố nhỏ hơn chia x. Điều kiện chia hết riêng lẻ chưa đủ: gán spf[12]=3 vẫn là một ước nguyên tố, nhưng không phải ước nhỏ nhất.

Nếu x=p*y với p nguyên tố và p<=SPF[y] khi y>=2, thì SPF[x]=p. Với y=1, SPF[p]=p được kiểm tra riêng vì spf[1] chỉ là một giá trị quy ước.

Nếu biết phân tích x và nhân thêm một nguyên tố p trong miền cho phép, số mũ của p tăng 1 hoặc xuất hiện một cặp mới. Tổng các số mũ tăng đúng 1, còn số cơ số phân biệt chỉ tăng khi p chưa có trong x.

Khi tạo tích để sinh ca mới, kiểm tra p<=U/x trước khi nhân. Đừng để chương trình tạo test tràn hoặc vượt miền rồi coi sai khác là lỗi của hàm truy vấn.

### Kiểm tra bộ nhớ, hiệu năng và phản hồi hệ thống chấm

Một bộ truy vấn toàn 1 kiểm tra nhánh không có thừa số. Nhiều số nguyên tố lớn trong miền cho thấy mỗi truy vấn chỉ cần một bước chia sau khi sàng. Nhiều lũy thừa của 2 tạo nhiều bước chia theo số mũ và kiểm tra việc gom một cơ số duy nhất.

Theo dõi tiền xử lý và truy vấn riêng khi luyện tập. Nếu truy vấn chậm bất thường, xem có truyền SPF theo giá trị, sàng lại cho mỗi x hoặc sort danh sách vốn đã tăng hay không. Nếu chỉ hỏi hai đại lượng đếm và có rất nhiều truy vấn, cân nhắc bảng tổng hợp đúng đại lượng thay vì dựng vector cặp không cần dùng.

Nếu bị Wrong Answer, ưu tiên các ca 1, nguyên tố lớn hơn căn của limit, bình phương nguyên tố và số có nhiều cơ số. Nếu bảng đúng mà danh sách sai, kiểm tra vòng lấy đủ số mũ và điều kiện value>1.

Nếu bị lỗi thực thi, kiểm tra truy vấn ngoài miền, ô SPF còn 0, limit=1 và phép p*p. Nếu bị Memory Limit Exceeded, tính bảng theo U chứ không theo Q, cùng mọi mảng phụ hoặc danh sách kết quả đã lưu.

Nếu bị Time Limit Exceeded, tính lại tổng chi phí từ U,Q và lượng đầu ra. Một U quá lớn cần đổi phương pháp; tối ưu nhập xuất không giải quyết được việc phải cấp phát và quét hàng tỷ ô.

## 16. Câu hỏi tự kiểm tra

1. **SPF[x] là gì với x>=2?** Ước nguyên tố nhỏ nhất chia hết x.
2. **Vì sao spf[1]=1 không làm 1 nguyên tố?** Đó là quy ước lưu trữ; kiểm tra nguyên tố phải có điều kiện x>=2.
3. **Vì sao bắt đầu đánh dấu từ p²?** Các bội nhỏ hơn p² đã có một ước nguyên tố nhỏ hơn p và đã được xử lý.
4. **Vì sao không ghi đè ô đã khác 0?** Nguyên tố đầu tiên đánh dấu là nhỏ nhất; các lượt sau chỉ cung cấp ước lớn hơn.
5. **Vì sao phải gán spf[p]=p?** Chính p nguyên tố không được đánh dấu như một hợp số, nhưng truy vấn vẫn cần SPF của nó.
6. **Tại sao vòng ngoài trong mã chính vẫn tới U?** Để nhận và gán các nguyên tố lớn hơn √U, dù chúng không cần đánh dấu bội mới.
7. **Một truy vấn phân tích có bao nhiêu lần chia?** Không vượt floor(log2 x) với x>=2, vì mỗi lần giảm ít nhất một nửa.
8. **Cách phân tích có cần sort các cơ số không?** Không. Sau khi lấy hết một ước nhỏ nhất, ước nhỏ nhất tiếp theo tăng nghiêm ngặt.
9. **Sàng bội có O(U) chỉ vì mỗi ô được ghi lần đầu một lần không?** Không. Có các lượt ghé lại; cận chuẩn là O(U log log U).
10. **Sàng tuyến tính bảo đảm sinh hợp số một lần bằng điều kiện nào?** Chỉ ghép i với các nguyên tố p<=spf[i] và tích còn trong miền.
11. **Q nhỏ có làm bảng SPF tới một U rất lớn tốn ít bộ nhớ không?** Không. Vùng bảng phụ thuộc U+1 ô.
12. **Một bảng nguyên tố đúng–sai có thay được SPF cho truy vấn phân tích ngay không?** Chưa. Nó không lưu sẵn một ước để chia cho mỗi hợp số.
13. **Resize bảng có tự hỗ trợ giá trị mới lớn hơn không?** Không. Các ô mở rộng còn cần được tiền xử lý đúng.
14. **Muốn trả số cơ số phân biệt O(1) thì cần gì?** Xây thêm bảng đếm theo SPF và tính cả chi phí, bộ nhớ của bảng đó.

Khi chọn SPF, hãy xác định miền giá trị thực sự cần lập bảng, ý nghĩa các ô đặc biệt và dữ liệu cần trả ở mỗi truy vấn. Bất biến ước nhỏ nhất cùng tổng chi phí tiền xử lý và phân tích giúp quyết định phương án này có phù hợp giới hạn thời gian, bộ nhớ của đề hay không.