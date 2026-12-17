# Kiểm tra nguyên tố và phân tích thừa số bằng chia thử

Chia thử là cách trực tiếp để kiểm tra một số có ước thực sự hay không và tách nó thành các thừa số nguyên tố. Nếu thử mọi số từ 2 tới n-1, thời gian tăng tuyến tính theo giá trị n. Tính chất cặp ước cho phép chỉ thử tới căn bậc hai, còn khi phân tích thừa số có thể giảm dần số đang xử lý để kết thúc sớm hơn.

Trong lập trình thi đấu, chia thử phù hợp khi số truy vấn và cận giá trị còn đủ nhỏ. Nó cũng là một lời giải tham chiếu dễ hiểu cho những thuật toán số học phức tạp hơn. Tuy nhiên, một số nguyên lớn vừa kiểu 64 bit không có nghĩa có thể kiểm tra nó nhanh bằng O(√n).

Bài học xây các hàm C++17 tránh phép bình phương có thể tràn, phân biệt số 0, số 1, số nguyên tố và hợp số, rồi giải bài phân tích nhiều số với ràng buộc cụ thể.

## 1. Số nguyên tố, hợp số và phân tích thừa số

Một số nguyên dương p>1 là số nguyên tố nếu nó chỉ có hai ước dương là 1 và p. Một số nguyên dương n>1 không nguyên tố là hợp số.

Ví dụ:

```text
Số nguyên tố: 2, 3, 5, 7, 11, 13, ...
Hợp số:      4, 6, 8, 9, 10, 12, ...
```

Số 2 là số nguyên tố chẵn duy nhất. Mọi số chẵn lớn hơn 2 có ước 2 nằm giữa 1 và chính nó, nên là hợp số.

### Số 0 và số 1

Theo định nghĩa này, 0 và 1 đều không phải số nguyên tố, cũng không phải hợp số.

- Số 1 chỉ có một ước dương, không có hai ước dương như định nghĩa nguyên tố.
- Số 0 chia hết cho mọi số nguyên dương; nó không thuộc miền số nguyên dương lớn hơn 1 đang được phân loại.

Một hàm kiểm tra nguyên tố nên trả false cho mọi n<2 trước khi bước vào vòng thử ước. Không dùng quy tắc “không tìm thấy ước thì nguyên tố” cho 0 hoặc 1 mà quên điều kiện đầu vào.

### Phân tích thừa số nguyên tố

Với n>=2, có thể viết duy nhất, nếu không xét thứ tự các thừa số:

\[
n=p_1^{e_1}p_2^{e_2}\cdots p_k^{e_k},
\]

trong đó p1<p2<...<pk là các số nguyên tố và mỗi ei>=1.

Ví dụ:

\[
360=2^3\cdot3^2\cdot5,
\qquad 49=7^2,
\qquad 97=97^1.
\]

Số 1 có phân tích rỗng, với quy ước tích rỗng bằng 1. Số 0 không có một phân tích hữu hạn duy nhất thành tích các số nguyên tố theo dạng này; không đưa 0 vào hàm yêu cầu n>=1.

### Đếm thừa số nào?

Với 360, có ba thừa số nguyên tố phân biệt là 2,3,5. Nếu tính cả số lần lặp, có 3+2+1=6 thừa số.

Hai câu hỏi này khác nhau. Dạng lưu các cặp (p,e) giữ được cả hai thông tin mà không cần tạo một danh sách dài gồm 2,2,2,3,3,5.

## 2. Vì sao chỉ cần thử tới căn bậc hai?

Nếu n là hợp số thì n=a*b với 1<a<=b<n. Từ a<=b suy ra a^2<=n, nên a<=√n.

Vậy mọi hợp số n>1 có một ước d trong [2,√n]. Hơn nữa, ước d ấy có một thừa số nguyên tố p<=d, nên n có một ước nguyên tố không vượt √n.

Lấy phản đảo: nếu n>=2 không chia hết cho bất kỳ số nào từ 2 tới floor(√n), thì n là nguyên tố.

### Phải lấy cả cận bằng căn

Số 49=7*7 chỉ có ước nguyên tố nhỏ nhất đúng bằng √49=7. Nếu vòng lặp dùng d*d<n thay vì d*d<=n, nó bỏ 7 và có thể nhận nhầm 49 là nguyên tố.

Các bình phương của số nguyên tố như 4,9,25,49,121 là những ca bắt buộc để kiểm tra dấu bằng ở điều kiện dừng.

### Vì sao không cần thử tới n/2?

Mọi ước thực sự d của n đúng là không vượt n/2, nhưng cận đó còn rất lớn. Tính chất cặp ước chỉ ra rằng nếu một ước nằm bên trên √n, thì ước đi cùng n/d nằm bên dưới hoặc bằng √n.

Chỉ cần tìm một trong hai ước để kết luận hợp số. Không phải liệt kê mọi ước khi mục tiêu chỉ là kiểm tra nguyên tố.

## 3. Điều kiện dừng tránh tràn và tránh phụ thuộc số thực

Một cách viết thường thấy là:

```cpp
for (long long d = 2; d * d <= n; ++d) {
    // ...
}
```

Nếu d*d có thể vượt giới hạn long long, phép nhân xảy ra trước khi so với n. Việc n vẫn vừa kiểu không làm bình phương của d tự an toàn.

Với n không âm và d>0, có thể dùng điều kiện tương đương:

\[
d^2\le n\iff d\le\left\lfloor\frac nd\right\rfloor.
\]

Trong C++:

```cpp
for (long long d = 2; d <= n / d; ++d) {
    // ...
}
```

Biến d luôn dương nên không có chia cho 0. Không tạo tích d*d trong điều kiện, và phép chia nguyên cho đúng so sánh cần dùng.

### Dùng sqrt cần làm rõ vai trò

Một căn bậc hai tính bằng số thực có thể được làm tròn. Nếu biến kết quả bị làm tròn xuống thiếu một đơn vị ở gần bình phương, vòng thử có thể bỏ mất ước ở cận.

Có thể xây một hàm căn nguyên rồi hiệu chỉnh bằng phép so an toàn, nhưng điều đó là thêm một phần cài đặt. Với chia thử cơ bản, d<=n/d diễn đạt trực tiếp điều kiện chính xác và không cần một phép căn số thực.

Không tính cận một lần bằng sqrt của số ban đầu rồi cho rằng đó là tối ưu khi phân tích thừa số. Khi phần còn lại giảm, có thể dùng ngay cận mới để dừng sớm hơn.

## 4. Kiểm tra nguyên tố bằng chia thử

Có thể loại số chẵn trước, rồi chỉ thử các ước lẻ từ 3:

```cpp
bool isPrimeTrial(long long n) {
    if (n < 2) {
        return false;
    }
    if (n % 2 == 0) {
        return n == 2;
    }

    for (long long d = 3; d <= n / d; d += 2) {
        if (n % d == 0) {
            return false;
        }
    }
    return true;
}
```

Hàm nhận long long nhưng không lấy abs(n). Số âm được loại bởi n<2, đúng với định nghĩa nguyên tố dương. Các phép chia sau đó chỉ nhận n>=3 và d>=3.

### Tính đúng

Nếu hàm trả false ở nhánh n<2, n không thuộc định nghĩa nguyên tố. Nếu n chẵn, chỉ 2 là nguyên tố; những số chẵn còn lại có ước 2 thực sự.

Với n lẻ>=3, mọi ước nguyên tố nếu có đều lẻ. Vòng lặp xét đủ các số lẻ không vượt √n, nên sẽ gặp một ước nếu n là hợp số. Khi tìm được d, d>=3 và d<=√n<n, nên d là một ước thực sự và kết luận hợp số đúng.

Nếu vòng lặp kết thúc mà không tìm thấy ước, n không có ước trong miền phải tồn tại của một hợp số. Vì thế n nguyên tố.

### Không cần thử xem d có nguyên tố không

Vòng lặp có thử cả 9,15,21,... nhưng điều đó không làm sai. Nếu n chia hết cho một d hợp số, nó cũng có ước nguyên tố nhỏ hơn và đã có thể bị phát hiện trước.

Chỉ thử các số nguyên tố có thể giảm số phép `%`, nhưng muốn biết danh sách đó thường cần tiền xử lý bằng sàng. Đó là một lựa chọn khác cần tính thêm thời gian và bộ nhớ, không phải một bước miễn phí trong hàm chia thử đơn lẻ.

### Thời gian

Một truy vấn mất O(√n) phép thử trong cận xấu nhất, O(1) bộ nhớ phụ. Bỏ số chẵn giảm số ứng viên khoảng một nửa nhưng không đổi cấp độ phức tạp.

Các số nguyên tố lớn hoặc tích của hai số nguyên tố gần nhau thường buộc thử tới gần căn bậc hai. Những hợp số có ước 2 hoặc 3 được nhận rất nhanh, nên chỉ đo trên dữ liệu như vậy có thể che chi phí xấu nhất.

## 5. Phân tích thừa số bằng cách chia hết một ước

Thay vì dừng ngay khi tìm được một ước, phân tích thừa số phải lấy **toàn bộ số mũ** của ước đó rồi tiếp tục với phần còn lại.

Giữ remaining là giá trị chưa phân tích. Khi d chia remaining:

1. Đặt exponent=0.
2. Chia remaining cho d lặp lại trong khi còn chia hết, mỗi lần tăng exponent.
3. Lưu cặp (d,exponent).
4. Tiếp tục thử các ứng viên lớn hơn.

Ví dụ n=360:

```text
Lấy 2: 360 -> 180 -> 90 -> 45, số mũ 3.
Lấy 3: 45 -> 15 -> 5, số mũ 2.
Phần còn lại 5 là nguyên tố, lưu (5,1).
```

Nếu chỉ chia một lần cho 2 rồi chuyển sang 3, phần còn lại vẫn chứa 2 và kết quả có thể không còn đúng hoặc không được gom đầy đủ số mũ.

### Vì sao d được lưu luôn là số nguyên tố?

Trước khi xét d, mọi thừa số nhỏ hơn d đã được chia hết khỏi remaining. Nếu d hợp số, nó có một thừa số nguyên tố p<d. Khi d còn chia remaining thì p cũng phải chia remaining, mâu thuẫn với việc p đã được loại hết trước đó.

Vì vậy dù vòng thử đi qua các số lẻ hợp số, chỉ những d nguyên tố mới có exponent dương và được thêm vào danh sách.

### Được thu nhỏ cận theo remaining

Sau khi đã chia hết một số thừa số, không cần tiếp tục thử tới căn của n gốc. Nếu d>√remaining, phần còn lại không thể là một hợp số có mọi thừa số chưa xét đều ít nhất d.

Nếu remaining>1 sau khi vòng thử kết thúc, remaining là một số nguyên tố và được lưu với số mũ 1. Nếu nó còn là p^2 hoặc một tích của hai số nguyên tố chưa loại, nó phải có một ước không vượt √remaining, trái với điều kiện dừng và việc đã thử các ước nhỏ hơn.

Nếu remaining=1, toàn bộ số đã được phân tích, không thêm một cặp (1,1). Số 1 không phải thừa số nguyên tố.
## 6. Hàm phân tích C++17

Hàm sau nhận n>=1, trả các cặp (số nguyên tố, số mũ) theo thứ tự tăng dần. Nó lấy hết thừa số 2 trước rồi chỉ thử số lẻ.

```cpp
#include <cassert>
#include <utility>
#include <vector>
using namespace std;

vector<pair<long long, int>> factorizeTrial(long long n) {
    assert(n >= 1);
    vector<pair<long long, int>> factors;

    int exponent = 0;
    while (n % 2 == 0) {
        n /= 2;
        ++exponent;
    }
    if (exponent > 0) {
        factors.push_back({2, exponent});
    }

    for (long long d = 3; d <= n / d; d += 2) {
        exponent = 0;
        while (n % d == 0) {
            n /= d;
            ++exponent;
        }
        if (exponent > 0) {
            factors.push_back({d, exponent});
        }
    }

    if (n > 1) {
        factors.push_back({n, 1});
    }
    return factors;
}
```

N trong hàm đóng vai trò remaining; đối số được truyền theo giá trị nên việc chia n không sửa biến của người gọi. Nếu muốn in hoặc kiểm tra số gốc, người gọi vẫn giữ nó bên ngoài.

Assert thể hiện tiền điều kiện của hàm. Đầu vào chương trình hoàn chỉnh được đề bảo đảm n>=1; không dùng assert như một cơ chế định nghĩa cách phân tích số 0 trong mọi chế độ biên dịch.

### Số 0 gây vấn đề gì nếu bị đưa nhầm vào?

Với n=0, điều kiện n%2==0 đúng và phép n/=2 vẫn cho 0, nên vòng chia hết không kết thúc. Đây là lý do phải chốt và giữ miền đầu vào, không chỉ nghĩ rằng phân tích 0 sẽ trả một danh sách rỗng.

Với n=1, vòng lấy 2 không chạy, vòng số lẻ không chạy và nhánh n>1 không chạy. Kết quả rỗng biểu diễn đúng tích rỗng bằng 1.

### Ví dụ bình phương có ước ở cận

Lấy n=49. Sau phần số chẵn, các ứng viên 3 và 5 không chia hết. Với d=7, điều kiện 7<=49/7 vẫn đúng, nên chia 49 hai lần cho 7, còn 1 và lưu (7,2).

Nếu vòng dùng điều kiện nghiêm ngặt 7<49/7, nó sẽ kết thúc trước bước này rồi lưu (49,1), coi nhầm 49 là một thừa số nguyên tố. Cả phân loại nguyên tố lẫn phân tích đều cần dấu bằng ở cận.

### Ví dụ số nguyên tố

Với n=97, không có ước 2,3,5,7. Sau đó d=9 và 9<=97/9 vẫn đúng, thử 9 không chia hết; d tăng 11 thì 11>97/11 nên dừng.

Phần còn lại 97>1 được lưu (97,1). Việc thử 9 dù nó không nguyên tố chỉ là một phép thử thừa, không làm thay đổi kết luận. Không cần tìm một ước thực sự rồi mới được thêm phần còn lại vào kết quả.

## 7. Bất biến và tính đúng của phân tích thừa số

Gọi N là số gốc. Trong quá trình xử lý, duy trì:

\[
N=\left(\prod_{(p,e)\text{ đã lưu}}p^e\right)\cdot remaining.
\]

Phần tích đã lưu chứa những thừa số được lấy ra hoàn toàn. Trước khi xét ứng viên d, remaining không còn thừa số nguyên tố nhỏ hơn d; riêng số 2 đã được xử lý trước vòng số lẻ.

### Một lần chia bảo toàn số gốc

Khi d chia remaining, giảm remaining đi một thừa số d và tăng số mũ của d lên một đơn vị. Tích phần đã lấy với phần còn lại vẫn bằng N.

Vòng while tiếp tục cho tới khi d không chia remaining, nên số mũ thu được là đầy đủ. Các thừa số đã loại không thể xuất hiện lại: chia một số cho các ước của nó không tạo thêm một thừa số nguyên tố mới.

### Các cặp được lưu có cơ số nguyên tố và thứ tự đúng

Nếu một ứng viên hợp số còn chia remaining, một thừa số nguyên tố nhỏ hơn của nó cũng phải còn chia remaining. Điều này trái với bất biến đã loại các thừa số nhỏ hơn.

Do đó mọi cặp có số mũ dương được ghi trong vòng đều có cơ số nguyên tố. Các ứng viên được xét tăng dần và mỗi thừa số được lấy hết, nên danh sách không trùng cơ số và đã tăng dần.

### Phần còn lại khi dừng

Vòng dừng khi ứng viên d tiếp theo có d>√remaining. Nếu remaining>1 mà hợp số, nó có một ước nguyên tố p<=√remaining<d.

Nhưng p nhỏ hơn d lẽ ra đã được loại hết. Mâu thuẫn cho thấy remaining là nguyên tố. Vì remaining là chính phần còn lại nguyên tố, số mũ cần thêm ở thời điểm này là 1.

Nếu có một lũy thừa p^e với e>=2 còn nguyên trong remaining, p<=√remaining và vòng chưa thể hợp lệ bỏ qua nó. Điều đó giải thích vì sao nhánh cuối không cần một vòng lấy số mũ riêng nữa.

Từ bất biến tích và các tính chất trên, kết quả cuối là đúng phân tích thừa số nguyên tố của N, kể cả khi N ban đầu là nguyên tố hoặc bằng 1.

## 8. Độ phức tạp và ảnh hưởng của phần còn lại

Với một số gốc N>=2:

- Số ứng viên được thử không vượt O(√N).
- Mỗi lần chia thành công giảm remaining ít nhất một nửa, nên tổng số lần chia thành công không vượt floor(log2 N).
- Các lần chia có thể làm cận √remaining giảm mạnh và kết thúc sớm.

Tổng thời gian có cận O(√N), bộ nhớ phụ ngoài danh sách kết quả là O(1). Nếu có k thừa số nguyên tố phân biệt, danh sách dùng O(k) bộ nhớ; k<=floor(log2 N) là một cận đơn giản đủ dùng.

Không ghi O(log N) cho toàn bộ phân tích chỉ vì số lần chia thành công là logarithm. Những lần thử `%` không tìm được ước vẫn có thể tới gần √N.

### Dữ liệu dễ và khó

Với N=2^t, vòng lấy 2 tách hết số trong O(t) bước. Với N là một số nguyên tố lớn, remaining không giảm trong vòng thử và phải đi tới gần căn bậc hai.

Một số như p*q với p,q là hai nguyên tố lớn gần nhau cũng có thể khó: ước nhỏ nhất p đã gần √N. Chỉ kiểm tra các hợp số có thừa số rất nhỏ sẽ làm người học đánh giá thấp chi phí xấu nhất.

### Nhiều truy vấn phải cộng chi phí

Với các số N1,...,NQ, cận tổng là:

\[
O\left(\sum_{i=1}^{Q}\sqrt{N_i}\right),
\]

hoặc O(Q√U) nếu mọi Ni<=U. Tối ưu bỏ số chẵn chỉ giảm hệ số, không đổi quan hệ này.

Trong bài hoàn chỉnh, Q<=20 và U=10^12, nên mỗi truy vấn nguyên tố có khoảng nửa triệu ứng viên lẻ; tổng trường hợp tương tự khoảng mười triệu phép thử. Đây là cách ước lượng công việc để đối chiếu giới hạn, không phải tuyên bố về thời gian đã đo hoặc kết quả trên hệ thống chấm.

Nếu Q tăng tới hàng trăm nghìn với cùng U, không thể dùng nguyên phân tích “một số chỉ cần tới một triệu” để kết luận toàn bộ lời giải vẫn phù hợp.

## 9. Bài toán hoàn chỉnh

Cho Q số nguyên dương N. Với mỗi số, hãy:

1. Phân loại thành `UNIT` nếu N=1, `PRIME` nếu N nguyên tố, hoặc `COMPOSITE` nếu N hợp số.
2. In phân tích thừa số nguyên tố theo dạng các cặp (p,e), tăng dần theo p.

Từ `UNIT` trong định dạng đầu ra chỉ để đánh dấu số 1; nó không phải một nhãn nguyên tố hay hợp số.

Ràng buộc:

\[
1\le Q\le20,
\qquad 1\le N\le10^{12}.
\]

Ngân sách bộ nhớ minh họa là 64 MiB. Các truy vấn độc lập; không cần lưu mọi N trước khi xử lý.

### Dữ liệu vào và ra

Dòng đầu chứa Q. Q dòng tiếp theo, mỗi dòng chứa một N.

Với mỗi N, in hai dòng:

- Dòng đầu là nhãn phân loại.
- Dòng thứ hai bắt đầu bằng k, số thừa số nguyên tố phân biệt, rồi in p1 e1 p2 e2 ... pk ek.

Với N=1, dòng thứ hai chỉ là `0`, biểu diễn danh sách rỗng. Số 0 không xuất hiện trong đầu vào bài này; không có yêu cầu tạo một phân tích cho 0.

Ví dụ vào:

```text
5
1
2
49
360
97
```

Ví dụ ra:

```text
UNIT
0
PRIME
1 2 1
COMPOSITE
1 7 2
COMPOSITE
3 2 3 3 2 5 1
PRIME
1 97 1
```

Dòng của 360 được đọc là ba cặp (2,3),(3,2),(5,1), không phải một danh sách sáu giá trị nguyên tố riêng.

## 10. Cài đặt C++17 đầy đủ

Nếu đã cần toàn bộ phân tích, có thể phân loại trực tiếp từ danh sách kết quả. N>=2 là nguyên tố khi và chỉ khi danh sách có đúng một cặp (N,1). Không cần gọi một lần kiểm tra nguyên tố riêng rồi lặp lại toàn bộ việc chia thử để phân tích.

```cpp
#include <cassert>
#include <iostream>
#include <utility>
#include <vector>
using namespace std;

vector<pair<long long, int>> factorizeTrial(long long n) {
    assert(n >= 1);
    vector<pair<long long, int>> factors;

    int exponent = 0;
    while (n % 2 == 0) {
        n /= 2;
        ++exponent;
    }
    if (exponent > 0) {
        factors.push_back({2, exponent});
    }

    for (long long d = 3; d <= n / d; d += 2) {
        exponent = 0;
        while (n % d == 0) {
            n /= d;
            ++exponent;
        }
        if (exponent > 0) {
            factors.push_back({d, exponent});
        }
    }

    if (n > 1) {
        factors.push_back({n, 1});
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
    for (int i = 0; i < queryCount; ++i) {
        long long n;
        cin >> n;
        vector<pair<long long, int>> factors = factorizeTrial(n);

        if (n == 1) {
            cout << "UNIT\n";
        } else if (factors.size() == 1 && factors[0].second == 1) {
            cout << "PRIME\n";
        } else {
            cout << "COMPOSITE\n";
        }

        cout << factors.size();
        for (const auto& factor : factors) {
            cout << ' ' << factor.first << ' ' << factor.second;
        }
        cout << '\n';
    }
    return 0;
}
```

### Vì sao phép phân loại không cần kiểm tra lại factor.first bằng n?

Hàm phân tích đã bảo đảm tích của danh sách bằng n và mọi cơ số nguyên tố. Nếu chỉ có một cơ số với số mũ 1, tích bằng chính cơ số đó, nên nó buộc bằng n.

Với một API trả dữ liệu không đáng tin hoặc một bản phân tích chưa được chứng minh, bỏ kiểm tra không tự sửa được tính đúng. Ở đây lập luận dựa vào hợp đồng cụ thể của factorizeTrial.

### Vì sao dùng long long cho cơ số và phần còn lại?

Một thừa số nguyên tố của N có thể là chính N tới 10^12, vượt int 32 bit. Dù các ứng viên cần thử chỉ tới khoảng 10^6 trong bài, phần dư nguyên tố được thêm cuối vẫn cần kiểu rộng.

Số mũ không vượt floor(log2 N), nên int đủ. Các phép chia và `%` dùng số nguyên, không có phép pow hoặc sqrt số thực trong mã.

Hàm không nhân các thừa số để xây lại N trong lúc giải. Nếu thêm một bước kiểm tra tích hoặc một công thức từ phân tích, phải chọn kiểu và cách tính phù hợp cho các trung gian mới đó.

### Tổng chi phí và tính đúng

Mỗi truy vấn được phân tích đúng theo bất biến đã chứng minh. Phân loại từ số cặp và số mũ đúng với tính nguyên tố, còn trường hợp N=1 được tách riêng trước.

Tổng thời gian O(Q√U) theo cận U=10^12, bộ nhớ phụ O(k) cho danh sách của truy vấn hiện tại. Chương trình không dùng một bảng đánh dấu độ dài U và không cần giữ tất cả kết quả trước khi xuất.
## 11. Chọn chia thử theo toàn bộ ràng buộc

| Cận của N | Căn bậc hai xấp xỉ | Ý nghĩa đối với một truy vấn khó |
|---|---:|---|
| 10^6 | 10^3 | Rất ít ứng viên nếu chỉ có một số hoặc ít số |
| 10^9 | 31623 | Hàng chục nghìn giá trị trước khi bỏ số chẵn |
| 10^12 | 10^6 | Khoảng nửa triệu ứng viên lẻ có thể phải thử |
| 10^18 | 10^9 | Khoảng nửa tỷ ứng viên lẻ trong trường hợp xấu |

Đây là ước lượng số ứng viên từ cận, không phải số giây benchmark. Phép chia lấy dư cũng có hệ số thực thi; phải cộng số truy vấn và các phần việc khác của lời giải.

### Nhiều truy vấn trong một miền nhỏ

Nếu phải trả lời tính nguyên tố cho hầu hết các số tới U, sàng nguyên tố có thể phù hợp hơn việc chia thử độc lập Q lần. Đổi lại, cần tiền xử lý và vùng đánh dấu theo U.

Nếu cần phân tích rất nhiều số đều không vượt một U vừa bộ nhớ, có thể tiền xử lý thừa số nguyên tố nhỏ nhất rồi chia theo bảng. Đây là mô hình khác với vài số lớn tới 10^12, nơi tạo bảng đánh dấu tới chính 10^12 không phù hợp.

Một lựa chọn trung gian là sàng các nguyên tố tới √U, rồi chỉ chia thử bằng các nguyên tố đó cho mỗi số. Phần thử giảm số ứng viên, nhưng phải cộng chi phí sàng và lưu danh sách. Điều kiện dừng vẫn nên theo phần remaining hiện tại.

Không tạo sàng tới từng N lớn chỉ để kiểm tra một số, và cũng không lặp chia thử trên hàng triệu giá trị nhỏ mà bỏ qua khả năng dùng chung tiền xử lý.

### Các số 64 bit rất lớn

Kiểu long long cho phép biểu diễn các số có căn bậc hai cỡ hàng tỷ. Một hàm chia thử tránh tràn vẫn có thể quá chậm ở miền đó.

Những bài kiểm tra nguyên tố hoặc phân tích số lớn tổng quát cần phương pháp khác theo ràng buộc, chẳng hạn một kiểm tra nguyên tố nhanh có giả thiết và bộ tham số đúng, cùng thuật toán phân tích phù hợp. Cần phân biệt tiếp: biết một số là hợp số chưa tự cho các thừa số của nó.

Không mô tả chia thử là “nhanh cho mọi long long” chỉ vì nó không cần bộ nhớ lớn. Tính an toàn kiểu và tính khả thi thời gian là hai điều kiện riêng.

### Tối ưu ứng viên không thay cận cơ bản

Sau khi loại 2 và 3, một số nguyên tố lớn hơn 3 phải có dạng 6k-1 hoặc 6k+1. Có thể chỉ thử các ứng viên ở hai dạng này để giảm thêm hệ số.

Nhưng nhiều hợp số cũng thuộc hai dạng ấy: 25=6*4+1, 35=6*6-1. Đó là điều kiện cần của số nguyên tố lớn hơn 3, không phải một chứng minh nguyên tố.

Nếu chỉ thay d+=2 bằng một kiểu nhảy phức tạp hơn, hãy kiểm tra vẫn bao phủ mọi ước nguyên tố cần thử. Một tối ưu bỏ sót đúng một lớp ứng viên sẽ tạo lỗi, dù cận lý thuyết nhìn nhỏ hơn.

## 12. Những kết quả lấy được từ dạng (p,e)

### Số ước dương

Với n>=1 và phân tích n=prod(p_i^e_i), mỗi ước dương chọn độc lập số mũ của p_i từ 0 tới e_i. Vì vậy:

\[
\tau(n)=\prod_{i=1}^{k}(e_i+1).
\]

Với 360=2^3*3^2*5, số ước là (3+1)(2+1)(1+1)=24. Với n=1, tích rỗng bằng 1, đúng vì 1 có đúng một ước dương là chính nó.

Số ước không phải tổng số mũ. Tổng số mũ của 360 bằng 6 nhưng số ước bằng 24.

### Kiểm tra chính phương

Một số nguyên dương là chính phương khi và chỉ khi mọi số mũ trong phân tích đều chẵn. Khi đó căn nguyên được tạo bằng cách chia mỗi số mũ cho 2.

Ví dụ 144=2^4*3^2 là chính phương, còn 72=2^3*3^2 không phải. Số 1 có danh sách rỗng và thỏa điều kiện mọi số mũ đều chẵn, phù hợp 1=1^2.

Số 0 cũng là chính phương theo nghĩa 0=0^2 nhưng không có phân tích thừa số như hợp đồng n>=1. Nếu bài kiểm tra chính phương nhận 0, xử lý riêng nó thay vì gọi hàm phân tích số dương.

### Thừa số nguyên tố lớn nhất

Với n>=2, cặp cuối trong danh sách tăng dần chứa thừa số nguyên tố lớn nhất. Với n=1, danh sách rỗng và không có thừa số nguyên tố lớn nhất.

Giá trị báo không tồn tại thuộc về định dạng đề. Không lấy phần tử cuối của một vector rỗng, cũng không tự coi 1 là một thừa số nguyên tố để tránh nhánh đặc biệt.

### Tổng các ước

Từ lựa chọn số mũ độc lập, có:

\[
\sigma(n)=\prod_i(1+p_i+p_i^2+\cdots+p_i^{e_i}).
\]

Có thể tính từng tổng bằng nhân và cộng số nguyên có kiểm soát. Công thức cấp số nhân (p^(e+1)-1)/(p-1) dùng phép chia nguyên chính xác, nhưng lũy thừa ở tử có thể lớn và cần cận kiểu riêng.

Không dùng pow số thực rồi ép kiểu để tạo lại các lũy thừa nguyên mà không phân tích sai số. Nếu kết quả yêu cầu modulo, phép chia cho p-1 còn cần được xử lý đúng theo mô hình số học của bài, không mặc nhiên là toán tử `/` trên hai phần dư.

Phân tích xong mới là bước cung cấp dữ liệu. Mỗi công thức tiếp theo cần tính thêm thời gian và cận trung gian của chính nó.

## 13. Số âm và đơn vị biểu diễn

Hàm isPrimeTrial trả false cho số âm, vì định nghĩa nguyên tố trong bài chỉ áp dụng cho số nguyên dương lớn hơn 1.

Nếu đề yêu cầu phân tích một số âm khác 0, có thể về mặt toán học viết:

\[
n=(-1)\cdot |n|,
\]

rồi phân tích |n| theo các số nguyên tố dương. Thừa số -1 ghi dấu, không được gọi là một số nguyên tố dương.

### Không lấy abs trên mọi long long một cách tùy ý

Giá trị âm nhỏ nhất của kiểu có dấu có độ lớn lớn hơn giá trị dương lớn nhất một đơn vị. Với signed 64 bit, độ lớn của -2^63 là 2^63, không vừa long long 64 bit dương.

Vì vậy đổi dấu hoặc dùng abs không tự an toàn cho mọi đầu vào kiểu này. Nếu đề có thể chạm đầu mút đó, cần chọn cách lấy độ lớn và kiểu biểu diễn phù hợp, rồi phân tích lại chi phí theo độ lớn thật.

Chương trình hoàn chỉnh chỉ nhận 1<=N<=10^12 nên không cần xử lý dấu và không có vấn đề ấy. Khi tái sử dụng mã, giữ hoặc đổi hợp đồng một cách có chủ đích.

### Không giảm N modulo một số khác trước khi phân tích

Tính nguyên tố và thừa số của N không được giữ bởi việc lấy N modulo M tùy ý. Chẳng hạn 14 là hợp số nhưng 14 modulo11 bằng 3, là nguyên tố.

Nếu đề cần một biểu thức từ thừa số rồi lấy modulo, phân tích số gốc trước. Phép giảm có thể được dùng ở các bước tính kết quả tiếp theo theo công thức thích hợp, không thay số cần phân tích bằng một phần dư nhỏ hơn.

## 14. Những lỗi thường gặp

| Lỗi | Hậu quả hoặc cách sửa |
|---|---|
| Không loại n<2 trong kiểm tra nguyên tố | Có thể nhận 0 hoặc 1 vì vòng thử không chạy |
| Coi mọi số chẵn đều hợp số | Bỏ trường hợp 2 là nguyên tố |
| Dùng d*d<n | Bỏ ước đúng ở căn của bình phương nguyên tố |
| Dùng d*d<=n mà không kiểm tra kiểu tích | Phép bình phương có thể tràn trước so sánh |
| Dùng int cho một phần dư nguyên tố tới 10^12 | Cơ số thêm cuối có thể vượt miền int |
| Phân tích 0 bằng vòng chia hết | 0 chia 2 vẫn bằng 0, vòng lặp có thể không kết thúc |
| Chỉ chia một lần cho mỗi d | Không lấy đủ số mũ và có thể để lại thừa số nhỏ |
| Tăng d trong lúc còn đang chia hết nó | Bỏ mất các lần lặp của cùng một thừa số |
| Luôn lưu phần còn lại kể cả khi bằng 1 | Thêm một cơ số không phải nguyên tố |
| Không lưu phần còn lại lớn hơn 1 | Bỏ thừa số nguyên tố cuối, đặc biệt khi đầu vào nguyên tố |
| Thử mọi số tới N-1 cho kiểm tra nguyên tố | Không tận dụng cặp ước, có thể quá chậm |
| Nhận dạng 6k±1 là điều kiện đủ của nguyên tố | Những số như 25,35 vẫn hợp số |
| Gọi kiểm tra nguyên tố rồi phân tích lại khi cần cả hai | Có thể làm lặp cùng một khối lượng chia thử không cần thiết |
| Nhìn vài hợp số có ước nhỏ để kết luận hiệu năng tốt | Chưa xét số nguyên tố và tích hai nguyên tố lớn gần nhau |
| Giảm N modulo M trước khi phân tích | Đổi chính số cần tìm thừa số |

### Khi phần remaining thay đổi

Điều kiện vòng d<=remaining/d có thể chuyển từ đúng sang sai ngay sau một lần lấy hết thừa số. Đây là hành vi mong muốn: số còn lại nhỏ hơn làm miền cần thử ngắn hơn.

Không cố khôi phục remaining thành số gốc để giữ vòng lặp chạy đủ một cận cũ. Nếu cần số gốc cho đầu ra hoặc kiểm tra, giữ một biến riêng, không làm mất tiến trình phân tích.

Nếu dùng một danh sách nguyên tố dựng trước, phải bảo đảm danh sách đủ dài cho căn của cận số gốc, hoặc có điều kiện khác chứng minh phần chưa thử. Danh sách bị cắt sớm không cho quyền coi mọi remaining>1 là nguyên tố.

### Kiểm tra đầu ra không chỉ nhìn tích

Một danh sách có tích bằng N chưa chắc là phân tích thừa số nguyên tố. Chẳng hạn (4,1),(9,1) có tích 36 nhưng cơ số 4 và 9 đều không nguyên tố.

Đầu ra chuẩn cần cả ba điều: mọi cơ số nguyên tố, số mũ dương và cơ số tăng dần không trùng, cùng tích bằng N. Khi đã bảo đảm các tính chất đó, tính duy nhất của phân tích giúp đối chiếu theo từng cặp.

## 15. Tự tạo ca kiểm thử và đối chiếu

Các gợi ý sau phục vụ quá trình luyện tập. Chúng chưa phải thông báo mã đã được biên dịch, đã chạy hoặc đã nhận Accepted từ hệ thống chấm.

### Kiểm tra nguyên tố trên các ca nhỏ

| N | Kết quả | Lý do cần có |
|---:|---|---|
| -5 | False | Số âm ngoài định nghĩa nguyên tố dương |
| 0 | False | Trường hợp biên |
| 1 | False | Không được nhận theo vòng rỗng |
| 2 | True | Ngoại lệ chẵn |
| 3 | True | Vòng số lẻ có thể chưa chạy |
| 4 | False | Bình phương nhỏ nhất của nguyên tố |
| 9 | False | Ước bằng căn |
| 25 | False | Dạng 6k+1 vẫn có thể hợp số |
| 49 | False | Dấu bằng ở cận vòng lặp |
| 97 | True | Thử hết ứng viên mà không tìm thấy ước |
| 121 | False | Bình phương của 11 |

Các giá trị âm,0,1 chỉ dành cho hợp đồng isPrimeTrial; không truyền chúng vào factorizeTrial vốn yêu cầu n>=1.

### Kiểm tra phân tích theo từng cặp

| N | Danh sách (p,e) đúng | Điểm được kiểm tra |
|---:|---|---|
| 1 | Rỗng | Tích rỗng |
| 2 | (2,1) | Chỉ có số chẵn nguyên tố |
| 8 | (2,3) | Lấy đủ số mũ của 2 |
| 45 | (3,2),(5,1) | Thừa số cuối còn lại |
| 49 | (7,2) | Ước đúng ở cận |
| 72 | (2,3),(3,2) | Nhiều lũy thừa |
| 360 | (2,3),(3,2),(5,1) | Nhiều cơ số và remaining giảm |
| 97 | (97,1) | Số gốc nguyên tố |
| 10^12 | (2,12),(5,12) | Giá trị lớn nhưng có thừa số nhỏ |

Số 10^12 là một ca cận đầu vào tốt cho kiểu dữ liệu nhưng không phải ca khó về thời gian chia thử. Cần thêm những số không có ước nhỏ để đánh giá số lượt thử gần cận.

### Lời giải tham chiếu trên miền nhỏ

Với N nhỏ, có thể kiểm tra nguyên tố bằng cách thử mọi d từ 2 tới N-1. Nó chậm hơn nhưng không dùng cùng điều kiện căn bậc hai cần kiểm tra.

Để tham chiếu phân tích, bắt đầu d=2 và thử tăng d từng đơn vị; chia hết mỗi d cho tới khi remaining=1. Nếu không biết d có nguyên tố, lập luận đã loại hết các thừa số nhỏ hơn vẫn bảo đảm chỉ lưu d nguyên tố. Không dùng cách này ở giới hạn lớn vì đầu vào nguyên tố có thể phải tăng d tới chính N.

Đối chiếu mọi giá trị trong một miền nhỏ bao gồm 1. Kiểm tra số 0 hoặc số âm chỉ trong các hàm có hợp đồng nhận chúng; không coi một lần assert dừng là một kết quả phân tích hợp lệ.

Nguồn tham chiếu cần độc lập ở phần đang được kiểm tra. Dùng cùng một vòng d<=N/d để tạo cả đáp án chuẩn và đáp án cần xác minh có thể che một lỗi chỉ số giống nhau.

### Kiểm tra tích và tính nguyên tố của cơ số

Với danh sách kết quả:

1. Mỗi số mũ phải dương.
2. Các cơ số phải tăng nghiêm ngặt và lớn hơn 1.
3. Kiểm tra mỗi cơ số là nguyên tố bằng cách độc lập phù hợp miền test.
4. Nhân lại các thừa số với số lần tương ứng và so với N.

Trong miền N<=10^12, nếu danh sách đúng thì mọi tích dương từng phần không vượt N, nên long long đủ. Nhưng một danh sách sai có thể tạo tích quá lớn trước khi bị phát hiện. Bộ kiểm tra nên kiểm tra bằng N/p trước mỗi lần nhân, hoặc chia dần một bản sao của N theo các cơ số đã xác nhận.

Nếu chia dần để xác nhận, phải kiểm tra chia hết ở từng lần và cuối cùng còn 1. Riêng việc chia hết chưa xác nhận cơ số nguyên tố, nên không bỏ bước kiểm tra tính nguyên tố của từng cơ số.

### Các quan hệ để tạo thêm test

- Nếu p là một số nguyên tố đã xác nhận và p^e trong miền, phân tích p^e phải là đúng một cặp (p,e).
- Nhân một số đã biết phân tích với một nguyên tố p tăng số mũ của p thêm 1, hoặc thêm cặp (p,1) nếu chưa có.
- Với hai số đã có phân tích, tích có các số mũ được cộng theo từng cơ số, nếu tích còn trong miền đầu vào.
- Nếu N nguyên tố, phân tích phải là (N,1); nếu N>=2 có danh sách đúng dạng đó, kiểm tra nguyên tố phải trả true.
- Khi mọi số mũ đều chẵn, giá trị N phải là chính phương; chỉ cần một số mũ lẻ thì không phải chính phương dương.

Khi sinh p^e hoặc một tích, dùng nhân nguyên có kiểm tra cận trước. Không tạo đầu vào bằng pow số thực rồi ép kiểu và mặc nhiên cho rằng đang kiểm tra đúng lũy thừa mong muốn.

### Kiểm tra chi phí và đọc phản hồi

Một dãy toàn số chẵn kiểm tra nhánh nhanh, nhưng chưa kiểm tra hiệu năng xấu nhất. Thử cả số nguyên tố lớn trong miền đã được xác nhận bằng một cách độc lập, các tích hai nguyên tố gần nhau và bình phương nguyên tố.

Đếm số phép thử hoặc quan sát thời gian trên nhiều dạng dữ liệu. Chọn phương pháp bằng Q và cận U; nếu Q√U quá lớn, tối ưu nhập xuất không sửa được số lượng phép chia chủ yếu.

Nếu bị Wrong Answer, kiểm tra 0,1,2, bình phương nguyên tố, số mũ lặp và nhánh remaining>1 trước. Nếu sai ở số lớn, kiểm tra int, phép d*d và mọi phép dựng lại tích.

Nếu bị lỗi thực thi hoặc không kết thúc, xem có đưa 0 vào vòng chia hết, chia cho biến d bằng 0 hoặc sửa nhầm biến điều khiển hay không. Nếu bị Time Limit Exceeded, xem có thử tới N, không thu nhỏ remaining hoặc làm lại kiểm tra nguyên tố trước một lần phân tích đầy đủ.

## 16. Câu hỏi tự kiểm tra

1. **Vì sao 1 không nguyên tố?** Nó không có đúng hai ước dương phân biệt.
2. **Số nguyên tố chẵn duy nhất là gì?** Số 2.
3. **Vì sao chỉ thử tới √N là đủ?** Mọi hợp số có một cặp ước với ít nhất một ước không vượt căn bậc hai.
4. **Vì sao phải dùng dấu bằng ở cận?** Bình phương của nguyên tố có ước nhỏ nhất đúng bằng căn.
5. **Điều kiện nào tránh tạo d*d trong mã?** Dùng d<=N/d với N không âm,d>0.
6. **Có cần xác nhận mỗi d là nguyên tố trước khi thử chia không?** Không. Nếu các thừa số nhỏ đã bị loại hết, chỉ d nguyên tố mới được lấy ra với số mũ dương.
7. **Vì sao phải chia lặp cho cùng d?** Để lấy đầy đủ số mũ và không để sót thừa số đã xét.
8. **Sau vòng thử,remaining>1 vì sao là nguyên tố?** Một ước nguyên tố của một remaining hợp số phải nằm trong miền đã được thử và loại.
9. **Phân tích của 1 trả gì?** Danh sách rỗng,tích rỗng bằng 1.
10. **Có đưa 0 vào hàm phân tích số dương không?** Không. Nó không có dạng phân tích yêu cầu và có thể làm vòng chia hết không kết thúc.
11. **Chỉ có O(log N) lần chia thành công có làm tổng thời gian O(log N) không?** Không. Những phép thử không chia hết vẫn có thể tới O(√N).
12. **Long long đủ lưu N có bảo đảm chia thử đủ nhanh không?** Không. Số ứng viên ở miền lớn có thể lên tới hàng trăm triệu hoặc hơn.
13. **Nếu cần cả phân loại và thừa số,có phải chia thử hai lần không?** Không. Phân loại được suy ra từ danh sách thừa số đúng.
14. **Tổng chi phí nhiều truy vấn cần xét đại lượng nào?** Tổng √Ni,hoặc cận Q√U,cùng các phần xử lý khác của bài.

Khi dùng chia thử,hãy giữ đúng định nghĩa ở 0,1,2, chứng minh cận thử và quản lý phần còn lại qua từng phép chia. Cùng với cận kiểu số và tổng số truy vấn,những yếu tố đó quyết định một lời giải đơn giản có đủ đúng và đủ nhanh dưới giới hạn đề hay không.