# Xây dựng suffix array bằng phương pháp phù hợp ràng buộc

Suffix array lưu các vị trí bắt đầu của những hậu tố theo thứ tự từ điển. Nó biến một tập chuỗi có nhiều phần trùng nhau thành một mảng chỉ số, từ đó làm nền cho tìm mẫu, phân tích tiền tố chung và nhiều bài toán đoạn con.

Để xây suffix array, có thể sắp các hậu tố bằng so kí tự trực tiếp, sắp các cặp hạng theo phương pháp doubling, hoặc dùng counting sort để giảm chi phí mỗi vòng. Chọn đúng phương pháp cần dựa vào độ dài chuỗi, bảng kí tự, giới hạn thời gian, bộ nhớ và mức độ phức tạp cài đặt chấp nhận được.

Bài học giải thích các mức chi phí, rồi xây lời giải C++17 O(n log n) bằng cách thêm một phần tử kết thúc nhỏ nhất và sắp các vòng dịch. Toàn bộ suffix array được trả về theo chỉ số từ 0 của chuỗi gốc; phần tử kết thúc không nằm trong đầu ra.

## 1. Suffix array lưu gì?

Cho chuỗi s độ dài n, đánh chỉ số từ 0 tới n-1. Hậu tố bắt đầu tại i là:

\[
s[i,n).
\]

Suffix array SA là một hoán vị của 0,1,...,n-1 thỏa:

\[
s[SA[0],n)<s[SA[1],n)<\cdots<s[SA[n-1],n)
\]

theo thứ tự từ điển.

Mỗi hậu tố có độ dài khác nhau nên các hậu tố tại những vị trí khác nhau là những chuỗi khác nhau. Không có hai chỉ số đầu ra cùng đại diện một hậu tố giống hệt nhau.

### Thứ tự từ điển và hậu tố ngắn hơn

So hai chuỗi từ trái sang phải. Kí tự khác nhau đầu tiên quyết định chuỗi nào nhỏ hơn. Nếu đã khớp hết chuỗi ngắn hơn, chuỗi ngắn hơn đứng trước.

Vì thế `a` đứng trước `ana`, còn `ana` đứng trước `anana`. Không sắp theo độ dài nói chung: `z` vẫn đứng sau `aaaa` vì kí tự đầu quyết định trước.

### Ví dụ `banana`

| Vị trí bắt đầu | Hậu tố |
|---:|---|
| 0 | banana |
| 1 | anana |
| 2 | nana |
| 3 | ana |
| 4 | na |
| 5 | a |

Sắp theo thứ tự từ điển:

| Hạng trong SA | SA[hạng] | Hậu tố |
|---:|---:|---|
| 0 | 5 | a |
| 1 | 3 | ana |
| 2 | 1 | anana |
| 3 | 0 | banana |
| 4 | 4 | na |
| 5 | 2 | nana |

Kết quả là:

```text
5 3 1 0 4 2
```

SA[k] là **vị trí bắt đầu hậu tố đứng hạng k**, không phải hạng của hậu tố bắt đầu tại k.

Mảng nghịch đảo rank thỏa:

\[
rank[SA[k]]=k.
\]

Với `banana`, rank=[3,2,5,1,4,0]. Cần phân biệt hai chiều ánh xạ này khi dùng SA trong các bài tiếp theo.

## 2. Chi phí của cách sắp hậu tố trực tiếp

Có thể tạo mảng chỉ số 0 tới n-1 và gọi sort, với bộ so sánh đi từng kí tự của hai hậu tố. Nếu phần đầu giống nhau dài, một lần so có thể mất O(n).

Sort dựa trên so sánh dùng O(n log n) phép so trong cận chuẩn. Kết hợp với chi phí tối đa O(n) của một phép so cho cận:

\[
O(n^2\log n).
\]

Đây là một cận trên xấu nhất để đánh giá cách làm, không phải khẳng định mọi dữ liệu đều thực hiện đúng lượng công việc đó. Chuỗi ngẫu nhiên có thể thường gặp kí tự khác sớm, nhưng chuỗi nhiều lặp không cho phép dựa vào giả định ấy.

### Không tạo tất cả hậu tố thành các string riêng ở giới hạn lớn

Tổng độ dài của mọi hậu tố là:

\[
n+(n-1)+\cdots+1=\frac{n(n+1)}2.
\]

Tạo một bản sao string cho mỗi hậu tố cần O(n^2) kí tự lưu, trước cả khi sắp xếp. Với n lớn, riêng bộ nhớ đã không phù hợp.

Lưu chỉ số giúp giảm vùng lưu xuống O(n), nhưng không tự làm phép so trực tiếp nhanh hơn. Đây là hai chi phí khác nhau cần tách khi phân tích.

Cũng không gọi s.substr(i) và s.substr(j) trong mỗi phép so mà bỏ qua chi phí cấp phát và sao chép chuỗi. Một comparator ngắn về số dòng vẫn có thể làm rất nhiều công việc.

### Khi cách trực tiếp vẫn hữu ích

Với chuỗi nhỏ, nó đơn giản để tự kiểm tra và có thể làm lời giải tham chiếu độc lập. Khi giới hạn chỉ rất nhỏ, không cần áp dụng một cấu trúc phức tạp hơn nếu cận thời gian và bộ nhớ đã phù hợp.

Nếu dự định dùng ở giới hạn lớn, cần phân tích trường hợp nhiều kí tự giống nhau, không chỉ quan sát một vài ca ngẫu nhiên chạy nhanh.

## 3. Doubling: thay so chuỗi dài bằng so cặp hạng

Ý tưởng doubling là biết thứ tự các đoạn đầu dài k, rồi suy ra thứ tự các đoạn đầu dài 2k bằng hai khối dài k.

Nếu x và y có cùng độ dài k, gán cho chúng cùng hạng khi nội dung bằng nhau; hạng tăng theo thứ tự từ điển. Hai đoạn dài 2k được so bằng cặp:

\[
(rank_k[\text{nửa đầu}],\ rank_k[\text{nửa sau}]).
\]

So cặp số nguyên mất O(1), không phải đọc lại 2k kí tự. Sau khi sắp các cặp, nén chúng thành những hạng mới, rồi tăng gấp đôi k.

### Phiên bản trực tiếp trên hậu tố

Một cách cài dùng hạng của đoạn đầu hậu tố. Tại vòng có độ dài k, khóa của vị trí i là:

\[
\bigl(rank_k[i],\ rank_k[i+k]\bigr),
\]

với hạng nửa sau bằng -1 nếu i+k>=n. Giá trị -1 nhỏ hơn mọi hạng hợp lệ để thể hiện hậu tố kết thúc sớm đứng trước khi phần đầu bằng nhau.

Dùng sort so cặp cho n chỉ số mất O(n log n) mỗi vòng. Có O(log n) vòng, nên tổng thời gian:

\[
O(n\log^2 n),
\]

bộ nhớ O(n) nếu chỉ giữ các mảng chỉ số và hạng cần thiết.

Đây đã là một bước cải thiện rõ so với so kí tự trực tiếp: mỗi phép so ở từng vòng chỉ đọc một cặp số, không đọc đoạn chuỗi dài.

### Vì sao vẫn cần xem ràng buộc?

O(n log^2 n) và O(n log n) đều có thể được gọi là “doubling”, nhưng khác nhau ở cách sắp các cặp. Nếu n lớn hoặc thời gian chặt, log n bổ sung cùng hệ số của comparator có thể đáng kể.

Không ghi O(n log n) cho một phiên bản gọi comparison sort ở mọi vòng chỉ vì độ dài đã nhân đôi. Phải nhân số vòng với chi phí thực sự của mỗi vòng.

Bài này sẽ dùng một biến thể vòng dịch để sắp cặp bằng counting sort trong O(n) mỗi vòng.

## 4. Thêm một phần tử kết thúc nhỏ nhất

Tạo dãy t bằng s rồi thêm một phần tử sentinel ở cuối. Sentinel phải:

- Chỉ xuất hiện đúng một lần.
- Nhỏ hơn mọi phần tử biểu diễn kí tự thật.

Gọi N=n+1 là độ dài dãy mới. Để không phụ thuộc việc chọn một kí tự đặc biệt có vắng trong dữ liệu hay không, mã hóa byte của s thành số nguyên từ 1 tới 256 và dùng sentinel=0.

Trong hình minh họa có thể viết sentinel là `$`, nhưng đây chỉ là kí hiệu cho phần tử nhỏ nhất riêng biệt, không phải giả thiết mọi đầu vào đều cấm kí tự `$`.

### Vòng dịch là gì?

Vòng dịch bắt đầu tại i của t là dãy dài N:

\[
t[i],t[i+1],\ldots,t[N-1],t[0],\ldots,t[i-1].
\]

Chỉ số được tính theo modulo N. Nó khác hậu tố t[i,N) vì có phần quay về đầu sau khi tới cuối.

Với dãy minh họa `banana$`, vòng dịch bắt đầu tại 4 là `na$bana`, còn hậu tố tại 4 chỉ là `na$`.

### Vì sao sắp vòng dịch lại cho đúng thứ tự hậu tố của s?

So hai vòng dịch bắt đầu tại i,j<n. Trước khi gặp sentinel, chúng so đúng các kí tự của hai hậu tố nguồn s[i,n),s[j,n).

- Nếu có kí tự khác trước khi một hậu tố kết thúc, cả hai phép so có cùng kết luận.
- Nếu một hậu tố là tiền tố của hậu tố kia, vòng tương ứng gặp sentinel trước. Sentinel nhỏ nhất nên vòng của hậu tố ngắn hơn đứng trước.

Hai vị trí khác nhau gặp sentinel ở các bước khác nhau, nên thứ tự đã được quyết định trước khi cần so phần quay lại sau sentinel của cả hai. Phần quay vòng không làm đổi kết luận về hậu tố.

Vòng bắt đầu tại vị trí n có sentinel ngay đầu nên luôn đứng đầu. Bỏ vị trí n khỏi thứ tự vòng dịch sẽ thu được suffix array của chuỗi gốc.

### Không bỏ sentinel ở giữa thuật toán

Phần tử kết thúc giúp biến bài sắp hậu tố thành bài sắp các dãy vòng cùng độ dài. Giữ đủ N phần tử trong mọi mảng, mọi phép modulo và mọi vòng doubling; chỉ loại sentinel khi tạo kết quả cuối.

Nếu dùng công thức modulo của vòng dịch nhưng không thêm phần tử kết thúc phù hợp, kết quả thường là thứ tự vòng dịch của s, khác thứ tự hậu tố của s.

## 5. Hạng các khối vòng dài k

Trong biến thể này, classes[i] là hạng của khối dài k bắt đầu tại i trên dãy vòng t. Ban đầu k=1, hạng phụ thuộc đúng một phần tử.

Duy trì:

- order: các vị trí bắt đầu được sắp theo khối dài k.
- classes: hạng đã nén của khối ở mỗi vị trí.
- classCount: số hạng khác nhau, đánh số từ 0 tới classCount-1.

Hai vị trí có cùng classes khi và chỉ khi hai khối dài k bằng nhau. Hạng nhỏ hơn tương ứng khối nhỏ hơn theo từ điển.

Với khối dài 2k bắt đầu tại i, khóa là:

\[
\left(classes[i],\ classes[(i+k)\bmod N]\right).
\]

Mỗi thành phần đã phản ánh thứ tự của một nửa. So cặp theo thứ tự từ điển cho đúng thứ tự của cả khối dài 2k.

### Khởi tạo k=1 bằng counting sort

Mã kí tự nằm trong [0,256]. Có thể:

1. Đếm số lần của từng mã.
2. Cộng dồn để xác định khoảng vị trí của từng mã trong order.
3. Điền các chỉ số vào order theo mã.
4. Quét order để gán classes: mã bằng nhau chung lớp, mã khác nhau mở lớp mới.

Thời gian O(N+257), bộ nhớ O(N+257). Nếu dữ liệu gốc là các số nguyên rất lớn, cần nén hoặc sắp chúng trước; không tạo một mảng đếm theo giá trị lớn nhất mà bỏ qua miền dữ liệu.

## 6. Sắp cặp hạng bằng dịch vị trí và counting sort

Giả sử order đã đúng cho độ dài k. Tạo:

\[
shifted[j]=(order[j]-k)\bmod N.
\]

Mã thực hiện phép trừ rồi cộng N nếu âm. Vì 0<k<N trong các vòng đang chạy, một lần cộng N là đủ để đưa về [0,N).

### Vì sao shifted đã được sắp theo nửa sau?

Với i=shifted[j]:

\[
(i+k)\bmod N=order[j].
\]

Mà order[j] đang tăng theo classes[order[j]]. Vì thế shifted đi theo thứ tự không giảm của hạng nửa sau trong khóa cặp.

Đây là phần tận dụng thứ tự cũ. Không cần sắp độc lập cả hai thành phần từ đầu ở mỗi vòng.

### Counting sort ổn định theo nửa đầu

Tiếp theo sắp shifted theo classes[i] bằng counting sort **ổn định**. Tính ổn định giữ nguyên thứ tự nửa sau giữa các vị trí có cùng hạng nửa đầu.

Sau đó thứ tự mới đúng theo cặp:

\[
(classes[i],classes[(i+k)\bmod N]).
\]

Một cách điền ổn định dùng mảng số đếm cộng dồn và quét shifted từ phải sang trái:

```cpp
for (int i = N - 1; i >= 0; --i) {
    int position = shifted[i];
    order[--count[classes[position]]] = position;
}
```

Ở đây count trước khi điền chứa số phần tử có hạng không vượt từng giá trị. Không thay vòng ngược này bằng một cách ghi đè tùy ý làm đảo thứ tự các phần tử cùng lớp.

### Gán hạng mới bằng so hai cặp cũ

Quét order mới. Vị trí đầu nhận hạng 0. Với hai vị trí kề nhau current,previous, so cả hai thành phần của cặp dùng **classes cũ**. Nếu khác ở một thành phần, tăng số lớp; nếu bằng nhau, giữ cùng lớp.

Ghi kết quả vào newClasses. Chỉ sau khi quét xong mới đổi classes và newClasses.

Không cập nhật trực tiếp classes của một số vị trí rồi dùng các giá trị đã đổi để so với vị trí khác trong cùng vòng. Khi đó khóa không còn dựa trên cùng một độ dài k.

Mỗi vòng tạo shifted, counting sort và gán lớp đều mất O(N), vì số lớp không vượt N.
## 7. Khi nào dừng doubling?

Sau mỗi vòng, độ dài khối đã được sắp tăng từ k lên 2k. Có hai cách biết thứ tự vòng dịch đã được quyết định đầy đủ:

- Độ dài khối đã xét ít nhất N.
- Có N lớp khác nhau, tức mọi vị trí đã thuộc một lớp riêng.

Nếu khối dài ít nhất N, nó chứa toàn bộ một vòng dịch, nên không thiếu kí tự quyết định thứ tự. Do sentinel chỉ có một lần, hai vòng dịch khác nhau không thể bằng nhau: vị trí sentinel trong chúng khác nhau.

Nếu đã có N lớp từ một độ dài nhỏ hơn N, mọi cặp vị trí đã khác nhau ngay trong phần đầu được xét. Đọc thêm các kí tự phía sau không thể đảo kết luận từ điển ở kí tự khác nhau đầu tiên, nên có thể dừng sớm.

### Không dừng chỉ vì số lớp không tăng trong một vòng

Hai khối có thể còn bằng nhau ở độ dài đang xét nhưng khác nhau ở xa hơn. Một vòng không tách thêm lớp không nói rằng các lớp đã hoàn tất.

Dùng điều kiện đủ rõ ràng là classCount==N hoặc đã xét đủ một vòng. Không thay bằng “thứ tự mảng không đổi” hay “số lớp vừa rồi không đổi” mà chưa có chứng minh cho một tiêu chí khác.

### Tránh tăng độ dài không cần thiết sau vòng cuối

Nếu vừa xử lý khối 2k với 2k>=N, đã đủ để kết thúc. Có thể kiểm tra bằng:

```cpp
if (k >= N - k) {
    break;
}
k *= 2;
```

Trong bài có n<=10^6 nên các tổng chỉ số nhỏ hơn 2N và phép nhân đôi cần dùng đều vừa int. Điều kiện trên còn diễn đạt trực tiếp việc đã bao phủ N kí tự, tránh nhân tiếp sau khi không còn cần.

Không dùng phép dịch `1 << h` với h không được chặn trong một đoạn mã muốn tái sử dụng cho kích thước khác. Kiểu số, cận chỉ số và điều kiện dừng vẫn cần được chốt theo dữ liệu thực tế.

## 8. Theo dõi một vài vòng trên `banana`

Dùng `$` để minh họa sentinel nhỏ nhất, dãy có N=7 phần tử. Ban đầu xét từng kí tự, có thể chọn thứ tự ổn định:

```text
order = [6, 1, 3, 5, 0, 2, 4]
```

Các vị trí 1,3,5 đều bắt đầu bằng a; vị trí 2,4 bắt đầu bằng n. Trong một nhóm bằng nhau, thứ tự nội bộ ở vòng này chưa quan trọng với ý nghĩa hạng, nhưng counting sort vẫn phải giữ ổn định đúng cách ở các vòng sắp cặp.

Hạng theo từng vị trí sau khởi tạo:

```text
vị trí:   0 1 2 3 4 5 6
kí tự:    b a n a n a $
classes:  2 1 3 1 3 1 0
```

Sau khi xét 2 kí tự, các nhóm từ nhỏ tới lớn là:

```text
$a : vị trí 6
a$ : vị trí 5
an : vị trí 1,3
ba : vị trí 0
na : vị trí 2,4
```

Tại đây `anana$...` và `ana$...` chưa tách chỉ bằng hai kí tự đầu `an`. Tương tự, hai vị trí bắt đầu bằng `na` vẫn cùng lớp.

Sau khi xét 4 kí tự, các phần đầu theo thứ tự là:

```text
$b a n ... : vị trí 6
 a $ b a   : vị trí 5
 a n a $   : vị trí 3
 a n a n   : vị trí 1
 b a n a   : vị trí 0
 n a $ b   : vị trí 4
 n a n a   : vị trí 2
```

Khoảng trắng chỉ giúp đọc kí tự, không thuộc dữ liệu. Mọi vị trí đã khác lớp, nên thứ tự đầy đủ là:

```text
6 5 3 1 0 4 2
```

Bỏ vị trí 6 của sentinel thu được:

```text
5 3 1 0 4 2
```

Không cần chạy thêm một vòng chỉ vì N không phải lũy thừa của 2. Tính khác nhau của mọi lớp đã đủ quyết định thứ tự.

## 9. Bài toán hoàn chỉnh

Cho một chuỗi s không rỗng chỉ chứa các chữ thường a-z. Hãy in suffix array của s theo chỉ số từ 0.

Ràng buộc:

\[
1\le n=|s|\le10^6.
\]

Ngân sách bộ nhớ minh họa là 128 MiB. Cần chọn cách xây có thể xử lý dữ liệu nhiều kí tự lặp, không chỉ những chuỗi dễ gặp kí tự khác sớm.

### Dữ liệu vào và ra

Dòng đầu chứa s, không có khoảng trắng. In một dòng gồm n số SA[0],SA[1],...,SA[n-1], cách nhau bởi dấu cách.

Ví dụ vào:

```text
banana
```

Ví dụ ra:

```text
5 3 1 0 4 2
```

Ví dụ vào khác:

```text
aaaa
```

Ví dụ ra:

```text
3 2 1 0
```

Với chuỗi toàn a, hậu tố ngắn nhất đứng trước rồi tới các hậu tố dài hơn. Đây cũng là dữ liệu quan trọng để kiểm tra các cách so trực tiếp, vì nhiều cặp hậu tố có phần đầu giống nhau rất dài.

## 10. Cài đặt C++17 đầy đủ

Hàm dưới đây mã hóa byte thành 1 tới 256 rồi thêm sentinel 0. Đầu vào bài chỉ có a-z nên thứ tự byte đúng với thứ tự chữ cái cần dùng. Hàm còn xử lý chuỗi rỗng bằng cách trả mảng rỗng, dù bài chính không cho trường hợp đó.

```cpp
#include <algorithm>
#include <iostream>
#include <numeric>
#include <string>
#include <utility>
#include <vector>
using namespace std;

vector<int> buildSuffixArray(const string& s) {
    int n = static_cast<int>(s.size());
    if (n == 0) {
        return {};
    }

    int N = n + 1;
    constexpr int ALPHABET = 257;
    vector<int> symbols(N, 0);
    for (int i = 0; i < n; ++i) {
        symbols[i] = static_cast<unsigned char>(s[i]) + 1;
    }
    symbols[n] = 0;  // Sentinel rieng, nho hon moi byte that.

    vector<int> order(N);
    vector<int> classes(N);
    vector<int> shifted(N);
    vector<int> newClasses(N);
    vector<int> count(max(N, ALPHABET), 0);

    // Sap xep khoi dai 1.
    for (int value : symbols) {
        ++count[value];
    }
    for (int value = 1; value < ALPHABET; ++value) {
        count[value] += count[value - 1];
    }
    for (int i = N - 1; i >= 0; --i) {
        order[--count[symbols[i]]] = i;
    }

    int classCount = 1;
    classes[order[0]] = 0;
    for (int i = 1; i < N; ++i) {
        if (symbols[order[i]] != symbols[order[i - 1]]) {
            ++classCount;
        }
        classes[order[i]] = classCount - 1;
    }

    // Dang biet thu tu khoi dai length, xay cho 2 * length.
    int length = 1;
    while (length < N && classCount < N) {
        for (int i = 0; i < N; ++i) {
            shifted[i] = order[i] - length;
            if (shifted[i] < 0) {
                shifted[i] += N;
            }
        }

        fill(count.begin(), count.begin() + classCount, 0);
        for (int position : shifted) {
            ++count[classes[position]];
        }
        for (int rank = 1; rank < classCount; ++rank) {
            count[rank] += count[rank - 1];
        }
        for (int i = N - 1; i >= 0; --i) {
            int position = shifted[i];
            order[--count[classes[position]]] = position;
        }

        int newClassCount = 1;
        newClasses[order[0]] = 0;
        for (int i = 1; i < N; ++i) {
            int current = order[i];
            int previous = order[i - 1];

            int currentSecond = current + length;
            if (currentSecond >= N) {
                currentSecond -= N;
            }
            int previousSecond = previous + length;
            if (previousSecond >= N) {
                previousSecond -= N;
            }

            pair<int, int> currentKey = {
                classes[current], classes[currentSecond]
            };
            pair<int, int> previousKey = {
                classes[previous], classes[previousSecond]
            };
            if (currentKey != previousKey) {
                ++newClassCount;
            }
            newClasses[current] = newClassCount - 1;
        }
        classes.swap(newClasses);
        classCount = newClassCount;

        if (length >= N - length) {
            break;  // Da xet it nhat N ki tu cua moi vong.
        }
        length *= 2;
    }

    vector<int> suffixArray;
    suffixArray.reserve(n);
    for (int position : order) {
        if (position != n) {
            suffixArray.push_back(position);
        }
    }
    return suffixArray;
}

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    string s;
    if (!(cin >> s)) {
        return 0;
    }
    vector<int> suffixArray = buildSuffixArray(s);

    for (int i = 0; i < static_cast<int>(suffixArray.size()); ++i) {
        if (i > 0) {
            cout << ' ';
        }
        cout << suffixArray[i];
    }
    cout << '\n';
    return 0;
}
```

### Mã hóa byte và kiểu char

Một giá trị char có thể được diễn giải là số có dấu tùy môi trường. Chuyển sang unsigned char trước khi cộng 1 giúp nhận đúng miền 0 tới 255 của byte, rồi dời thành 1 tới 256.

Sentinel 0 vì thế khác mọi byte thật, kể cả khi s chứa byte có giá trị 0 trong một cách nhận dữ liệu khác. Tuy nhiên, hàm main dùng cin >> s nên hợp đồng đầu vào hiện tại vẫn là một chuỗi không chứa khoảng trắng theo định dạng bài.

Với văn bản UTF-8, thứ tự của các hậu tố byte và chỉ số byte không tự chuyển thành thứ tự theo ngôn ngữ hay chỉ số kí tự hiển thị. Nếu đề yêu cầu một đơn vị khác, phải giải mã và xây dãy phần tử theo đúng đơn vị ấy trước.

### Vì sao chỉ trừ hoặc cộng N một lần là đủ?

Trong vòng lặp, 0<length<N và mọi position nằm trong [0,N). Vì vậy position-length nằm trong (-N,N), còn position+length nằm trong [0,2N).

Một lần cộng N khi âm hoặc một lần trừ N khi vượt cận đưa chỉ số về đúng modulo N. Lập luận này phụ thuộc việc không chạy các vòng có length>=N.

### Mảng count được dùng lại đúng miền hạng

Ở khởi tạo, count phục vụ các mã 0 tới 256. Sau đó, nó phục vụ các hạng 0 tới classCount-1, với classCount<=N.

Mỗi vòng phải xóa đủ các ô sẽ dùng trước khi đếm. Mã chỉ xóa đoạn đầu classCount ô vì mọi khóa hợp lệ đều nằm trong đó. Các ô ở phía sau không tham gia lượt counting sort hiện tại.

Việc classes.swap(newClasses) chỉ đổi hai vùng lưu. Trong vòng tiếp theo, toàn bộ newClasses sẽ được ghi lại theo thứ tự mới trước khi dùng, nên các giá trị cũ còn trong đó không có ý nghĩa.

## 11. Chứng minh lời giải

### Bổ đề 1: khởi tạo sắp đúng khối dài 1

Counting sort theo symbols đặt các vị trí theo giá trị kí tự. Những vị trí có cùng kí tự nhận cùng hạng, kí tự nhỏ hơn nhận hạng nhỏ hơn. Do đó bất biến order và classes đúng cho k=1.

### Bổ đề 2: một vòng xây đúng thứ tự khối dài 2k

Giả sử đã có thứ tự và hạng đúng cho khối dài k. Mỗi khối dài 2k gồm hai khối dài k, nên thứ tự của nó tương ứng thứ tự từ điển của cặp hạng.

Phép dịch vị trí từ order tạo shifted đã được sắp theo hạng nửa sau. Counting sort ổn định theo hạng nửa đầu giữ thứ tự nửa sau trong nhóm cùng nửa đầu. Vì thế order mới được sắp đúng theo toàn bộ cặp.

So các cặp kề nhau bằng classes cũ tạo đúng các lớp bằng nhau mới. Do đó bất biến giữ cho độ dài 2k.

### Bổ đề 3: điều kiện dừng cho thứ tự vòng dịch đầy đủ

Nếu đã xét ít nhất N kí tự, mỗi khối chứa đủ một vòng dịch, nên thứ tự khối cũng là thứ tự vòng dịch. Nếu tất cả vị trí đã khác hạng từ trước, phần đầu đã đủ phân biệt mọi vòng và đọc thêm không đảo thứ tự.

Suy ra order cuối là thứ tự đúng của các vòng dịch dãy có sentinel.

### Kết luận cho suffix array

Sentinel riêng và nhỏ nhất làm thứ tự các vòng dịch bắt đầu trong s trùng thứ tự các hậu tố của s. Vòng bắt đầu ở sentinel đứng đầu nhưng không phải hậu tố không rỗng của s, nên bị loại khỏi kết quả.

Các vị trí còn lại là một hoán vị của 0 tới n-1 theo thứ tự hậu tố tăng dần. Vì vậy mảng được trả về chính là suffix array theo yêu cầu.

## 12. Tổng thời gian và bộ nhớ

Đặt N=n+1. Khởi tạo mất O(N+257). Các độ dài k tăng 1,2,4,... và dừng sau O(log N) vòng. Mỗi vòng gồm một số lượt tuyến tính trên N vị trí và các lớp không vượt N, nên mất O(N).

Tổng thời gian:

\[
O(N\log N)=O(n\log(n+1)),
\]

và có thể dừng sớm nếu mọi lớp đã riêng biệt. Tính chất dừng sớm không cần được dùng để bảo vệ cận xấu nhất.

Các mảng symbols,order,classes,shifted,newClasses,count cùng kích thước O(N), cộng kết quả O(n). Tổng bộ nhớ O(n), không có bảng giữ mọi tầng doubling.

Với int 4 byte và n xấp xỉ 10^6, sáu mảng O(N) ở trong hàm chiếm khoảng 24 MB; kết quả khi đang được tạo chiếm thêm khoảng 4 MB. Cộng chuỗi nguồn và vùng phụ trợ, cần dự trù trên mức 28 MB của riêng các vùng số nguyên đó. Ước lượng byte phải dựa trên kiểu và cách cấp phát thực tế của môi trường chấm.

Mã không lưu các hậu tố string, không dựng substring trong comparator và không giữ bảng hạng của mọi vòng. Nếu sửa để giữ toàn bộ rank theo từng tầng cho một loại truy vấn khác, bộ nhớ sẽ đổi thành O(n log n) cho phần bảng ấy và cần được tính lại.
## 13. Chọn phương pháp theo ràng buộc thực tế

| Phương pháp | Cận thời gian thường dùng để đánh giá | Bộ nhớ chính | Điều cần cân nhắc |
|---|---|---|---|
| Tạo mọi hậu tố thành string rồi sắp | Có chi phí sao chép O(n^2) và so sánh dài | O(n^2) kí tự | Chỉ phù hợp dữ liệu rất nhỏ hoặc minh họa |
| Sắp chỉ số, so từng kí tự hậu tố | O(n^2 log n) xấu nhất | O(n) | Đơn giản cho lời giải tham chiếu; chậm khi có tiền tố chung dài |
| Doubling, comparison sort các cặp hạng | O(n log^2 n) | O(n) | Dễ triển khai; cần tính đủ một lần sort mỗi vòng |
| Doubling, radix/counting sort các hạng | O(n log n) | O(n) | Phù hợp khi cần cận tốt hơn và hạng đã nén |
| Các thuật toán dựng tuyến tính như SA-IS trên miền số nguyên thích hợp | Có thể đạt O(n+sigma) theo mô hình bảng chữ và cách cài | O(n+sigma) | Phức tạp hơn; phải hiểu điều kiện và mã được dùng |

Không có một ngưỡng n duy nhất mà mọi môi trường đều phải chuyển phương pháp. Hai bài cùng n có thể khác giới hạn thời gian, phần việc sau khi dựng SA, bảng chữ và ngôn ngữ cài đặt.

Một quy trình chọn hợp lý là:

1. Tính chi phí xấu nhất, đặc biệt với chuỗi nhiều kí tự lặp.
2. Cộng phần việc sau khi dựng, chẳng hạn tính LCP hoặc trả lời truy vấn.
3. Ước lượng số mảng và số byte đang tồn tại đồng thời.
4. Chọn phương pháp đơn giản nhất vẫn đáp ứng toàn bộ cận của bài.

Với bài minh họa n<=10^6, so từng kí tự hậu tố không phải lựa chọn có cận thời gian phù hợp. Doubling dùng counting sort giữ O(n log n) và bộ nhớ tuyến tính với bảng chữ nhỏ. Tuy nhiên, đạt một cận tốt không phải là lời hứa chương trình sẽ vượt mọi giới hạn thời gian; hệ số và môi trường chấm vẫn cần được đo khi luyện tập.

Một thuật toán tuyến tính phức tạp hơn có thể cần thiết ở giới hạn đặc biệt lớn hoặc thời gian rất chặt. Không thay bằng một mã chưa hiểu chỉ vì thấy ký hiệu O(n): tính đúng, cách mã hóa bảng chữ, bộ nhớ phụ và điều kiện đầu vào của hàm đều phải được kiểm tra.

### Hạng là mã thứ tự đã nén

Counting sort hiệu quả vì classes luôn nằm trong [0,classCount), với classCount<=N. Nó không đếm trực tiếp một giá trị khóa rất lớn như mã Unicode tối đa hay một số nguyên 64 bit chưa nén.

Nếu đầu vào là dãy số nguyên tùy ý, có thể sắp và nén các giá trị khác nhau thành hạng tăng dần, rồi dành 0 cho sentinel riêng. Chi phí sắp ban đầu có thể là O(n log n), vẫn nằm trong cận tổng O(n log n) của doubling, nhưng cần được nói rõ.

Khi bảng chữ đã là một miền nhỏ biết trước, counting sort ban đầu tránh phép sắp so sánh đó. Dù vậy, số ô đếm phải bao phủ cả sentinel lẫn mọi mã kí tự hợp lệ.

### Không cần nhân đôi kích thước mảng chỉ vì độ dài so tăng gấp đôi

Doubling thay đổi độ dài khối được biểu diễn bằng hạng, không tạo bản sao của từng khối dài 2k. Mỗi vòng vẫn chỉ giữ N vị trí và một hạng tại mỗi vị trí.

Tạo chuỗi con cho từng khối hoặc giữ toàn bộ nội dung của hai nửa sẽ bỏ lợi thế nén bằng hạng. Thông tin cần so trong một vòng chỉ là hai số nguyên đã biểu diễn đúng thứ tự của hai nửa.

## 14. Sau khi có suffix array, cần thêm gì?

### Tạo mảng hạng nghịch đảo

Từ SA có thể tạo rank trong O(n):

```cpp
vector<int> rank(n);
for (int order = 0; order < n; ++order) {
    rank[suffixArray[order]] = order;
}
```

Đây là hạng cuối của các hậu tố **không có sentinel**. Mảng classes trong lúc dựng còn gồm cả vị trí sentinel và có thể đang dùng thứ tự vòng; không trả thẳng nó như SA.

Với cách sentinel nhỏ nhất, khi đã có hạng đầy đủ thì hạng các vị trí gốc lệch một đơn vị so với hạng bỏ sentinel. Tuy nhiên, tạo nghịch đảo từ SA đã trả về là cách trực tiếp để giữ đúng hợp đồng chỉ số, không cần phụ thuộc chi tiết nội bộ của hàm xây.

### Tìm số lần một mẫu xuất hiện

Các hậu tố có cùng một mẫu p làm tiền tố nằm liên tiếp trong SA. Có thể dùng hai lần tìm kiếm nhị phân để tìm biên trái và biên phải của nhóm ấy.

Khi so với một hậu tố, chỉ cần đọc tới khi:

- Gặp kí tự khác.
- Hết mẫu: mẫu là tiền tố của hậu tố, thuộc nhóm cần tìm.
- Hết hậu tố trước khi hết mẫu: hậu tố đứng trước mẫu.

Nếu so trực tiếp từng kí tự, mỗi bước tìm kiếm có thể tốn O(|p|), nên cận đơn giản cho một truy vấn là O(|p| log n), không phải O(log n). Suffix array sắp sẵn các hậu tố nhưng không tự biến mọi phép so mẫu dài thành O(1).

Sau khi có hai biên, số lần bằng độ dài đoạn chỉ số trong SA. Nếu cần vị trí bắt đầu, lấy các SA trong đoạn đó. Chúng đang theo thứ tự từ điển của hậu tố, chưa chắc tăng theo vị trí văn bản; nếu đề yêu cầu vị trí tăng dần, cần thêm bước sắp hoặc một cách xuất phù hợp.

### Tiền tố chung và LCP

SA cho thứ tự hậu tố, chưa lưu độ dài tiền tố chung của chúng. Mảng LCP thường ghi độ dài khớp của các hậu tố kề nhau và có thể được xây thêm bằng một thuật toán phù hợp, chẳng hạn Kasai trong O(n).

Những bài đếm đoạn con, tìm đoạn lặp hay truy vấn khớp hai hậu tố thường cần thêm LCP, RMQ hoặc dữ liệu khác. Cần tính phần tiền xử lý và bộ nhớ bổ sung đó vào toàn bộ lời giải.

Không dùng khoảng cách rank của hai hậu tố làm độ dài tiền tố chung. Hai hạng gần nhau chỉ mô tả vị trí trong thứ tự từ điển, không trực tiếp cho số kí tự bằng nhau.

### Chuỗi thay đổi sau khi dựng

Mảng SA được xây cho một chuỗi cố định. Thêm kí tự ở cuối có thể làm đổi thứ tự tương đối của những hậu tố cũ.

Ví dụ `aa` có thứ tự các vị trí [1,0]. Sau khi nối b thành `aab`, thứ tự là [0,1,2], nên hai vị trí cũ 0 và 1 đã đổi thứ tự. Lý do là các hậu tố trước đây kết thúc sớm nay được đọc tiếp bằng kí tự mới.

Không cập nhật một suffix array bằng cách chỉ tìm chỗ chèn hậu tố mới rồi giữ nguyên mọi thứ còn lại mà chưa có một phương pháp và chứng minh phù hợp. Bài hiện tại xử lý chuỗi tĩnh, một lần dựng.

## 15. Các lỗi dễ mắc trong doubling

| Lỗi | Hậu quả hoặc cách sửa |
|---|---|
| Nhầm SA[i] với rank[i] | Một bên từ hạng sang vị trí, bên kia từ vị trí sang hạng; dựng mảng nghịch đảo rõ ràng |
| Thêm một kí tự sentinel có thể xuất hiện thật | Mất tính riêng biệt, không còn chứng minh thứ tự hậu tố bằng vòng dịch |
| Sentinel không nhỏ nhất | Hậu tố ngắn hơn khi là tiền tố có thể bị sắp sai |
| Sắp vòng dịch không sentinel rồi gọi đó là suffix array | Thứ tự quay vòng khác thứ tự kết thúc hậu tố |
| Bỏ sentinel trước khi hoàn thành các vòng | Mất mô hình N vị trí và công thức modulo đang dùng |
| Quên loại vị trí sentinel ở đầu ra | Trả n+1 phần tử, có một chỉ số ngoài chuỗi gốc |
| Doubling dùng sort cặp nhưng ghi O(n log n) | Thiếu log n từ comparison sort của mỗi vòng |
| Counting sort không ổn định | Thứ tự nửa sau bị mất trong nhóm có cùng nửa đầu |
| Gán hạng mới chỉ bằng thành phần đầu | Không tách những khối có nửa đầu giống nhưng nửa sau khác |
| Cập nhật classes tại chỗ trong lúc còn so cặp cũ | Trộn các hạng đại diện hai độ dài khác nhau |
| Không xóa count trước vòng mới | Số lượng từ lượt trước làm sai vị trí điền |
| Lấy modulo theo n ở mảng đang chứa n+1 phần tử | Quay vòng sai miền và có thể không còn biểu diễn dãy sentinel |
| Dừng vì order tình cờ không đổi sau một vòng | Một số lớp có thể chưa tách; cần điều kiện dừng đủ |
| Chỉ kiểm tra dữ liệu kí tự khác nhau | Có thể bỏ sót lỗi khi các khối bằng nhau kéo dài qua nhiều vòng |

### Comparator phải có quan hệ thứ tự đúng

Ở phiên bản dùng sort trực tiếp hoặc sort cặp, comparator cần trả true khi phần tử thứ nhất nhỏ hơn nghiêm ngặt. Không trả true cho hai khóa bằng nhau, chẳng hạn dùng <= thay cho <.

Hai cặp hạng bằng nhau phải được gán cùng lớp. Việc thêm chỉ số gốc làm thành phần phụ có thể tạo một thứ tự tổng cho sort, nhưng không được dùng chỉ số đó để tuyên bố hai nội dung bằng nhau đã khác lớp.

Hạng biểu diễn nội dung khối, không biểu diễn vị trí gốc. Nếu mọi vị trí được ép nhận hạng khác nhau ngay từ đầu, các vòng sau không còn dùng được ý nghĩa “cùng hạng khi và chỉ khi khối bằng nhau”.

### Phân biệt hai phiên bản doubling

Bản trực tiếp trên hậu tố thường dùng nửa sau ngoài chuỗi có hạng -1 và không quay vòng. Bản vòng dịch trong bài dùng sentinel và chỉ số modulo N.

Cả hai có thể đúng khi được cài nhất quán. Không lấy công thức hạng -1 của bản hậu tố ghép với phép dịch vị trí modulo của bản vòng rồi mặc nhiên coi chứng minh của một bên vẫn áp dụng.

Trước khi sửa một mã doubling, hãy xác định hạng tại mỗi vòng đang mô tả hậu tố bị cắt theo chiều dài hay khối vòng. Đây là câu hỏi về bất biến dữ liệu, không chỉ về một phép tính chỉ số.

## 16. Tự tạo ca kiểm thử và đối chiếu

Các gợi ý sau dành cho người học kiểm tra cài đặt. Chúng chưa phải thông báo mã đã được biên dịch, đã chạy hoặc đã nhận Accepted.

### Những ca nhỏ tính được bằng tay

| S | Suffix array đúng từ 0 | Điều được kiểm tra |
|---|---|---|
| `a` | 0 | Kích thước nhỏ nhất |
| `aaaa` | 3,2,1,0 | Hậu tố ngắn đứng trước, nhiều khối bằng nhau |
| `abcd` | 0,1,2,3 | Phân biệt ngay từ kí tự đầu |
| `dcba` | 3,2,1,0 | Thứ tự kí tự giảm |
| `abab` | 2,0,3,1 | Tiền tố chung và chu kỳ |
| `ababa` | 4,2,0,3,1 | Độ dài lẻ và nhiều hậu tố là tiền tố của nhau |
| `banana` | 5,3,1,0,4,2 | Nhiều nhóm trùng ở các vòng đầu |
| `baaa` | 3,2,1,0 | Nhóm kí tự lặp đứng sau kí tự khác |

Nên thử các độ dài ở gần lũy thừa của 2: 2^k-1,2^k,2^k+1. Nhớ rằng dãy nội bộ có N=n+1, nên cận vòng lặp theo N khác cận theo n của chuỗi gốc.

Nếu kiểm tra hàm tổng quát riêng, chuỗi rỗng phải trả mảng rỗng theo hợp đồng hàm. Main của bài vẫn chỉ nhận chuỗi không rỗng, nên không suy rằng một dòng trống được cin >> s đọc như một chuỗi rỗng.

### Lời giải tham chiếu bằng sắp trực tiếp

Với n nhỏ, tạo vector các chỉ số 0 tới n-1. So hai hậu tố bằng cách đi từ hai vị trí, kiểm tra từng kí tự cho tới lúc khác nhau hoặc một bên kết thúc; hậu tố kết thúc trước đứng trước nếu phần đã đọc bằng nhau.

Sort các chỉ số bằng comparator đó để lấy SA tham chiếu. Có thể dùng substr trong một chương trình kiểm tra rất nhỏ nếu chấp nhận chi phí sao chép, nhưng phải hiểu nó không phải phiên bản dành cho giới hạn lớn.

Đối chiếu toàn bộ mảng với doubling, không chỉ kí tự đầu của từng hậu tố. Hai hậu tố có kí tự đầu bằng nhau có thể còn khác nhau rất xa về phía sau.

Sinh chuỗi nhỏ trên bảng chữ ít kí tự giúp tạo nhiều tiền tố chung và nhiều lớp chưa tách. Một bảng chữ chỉ có một hoặc hai kí tự thường phát hiện các lỗi ổn định và gán hạng rõ hơn dữ liệu luôn khác nhau ngay đầu.

### Kiểm tra tính hoán vị và thứ tự

Một mảng trả về hợp lệ phải có:

1. Đúng n phần tử.
2. Mọi giá trị nằm trong [0,n).
3. Mỗi vị trí xuất hiện đúng một lần.
4. Mỗi cặp hậu tố kề nhau theo SA ở đúng thứ tự từ điển nghiêm ngặt.

Trên chuỗi nhỏ, kiểm tra điều 4 bằng so kí tự trực tiếp, không bằng chính mảng classes của chương trình cần kiểm tra. Nếu dùng lại hạng đang sai làm bộ kiểm tra, hai phần có thể đồng ý với nhau nhưng vẫn sai thứ tự thật.

Nếu tạo rank, kiểm tra rank[SA[k]]=k cho mọi k. Tính chất nghịch đảo xác nhận hai mảng tương thích, nhưng riêng nó không chứng minh SA được sắp đúng theo nội dung.

Trong bản có sentinel, thứ tự vòng cuối phải bắt đầu bằng vị trí n và chỉ còn n vị trí gốc sau khi loại. Không in kí hiệu sentinel như một phần tử thật của chuỗi trong đáp án.

### Đối chiếu bất biến từng vòng trên dữ liệu nhỏ

Nếu kết quả sai, có thể kiểm tra các khối vòng dài k bằng cách đọc trực tiếp dãy symbols theo modulo N:

- Order phải không giảm theo nội dung khối dài k.
- Hai vị trí cùng lớp khi và chỉ khi khối dài k của chúng bằng nhau.
- Số lớp phải nằm trong [1,N] và không giảm sau một vòng tăng độ dài.
- Khi tạo newClasses, cặp hạng cũ của hai vị trí cùng lớp mới phải bằng nhau.
- Shifted phải là hoán vị các vị trí và không giảm theo hạng nửa sau.

Khi khối dài hơn N trong một vòng cuối, có thể tiếp tục đọc theo modulo để kiểm tra đúng mô hình khối vòng. Đây chỉ là thao tác tham chiếu trên chuỗi nhỏ, không phải cách xây khối thật ở phiên bản lớn.

Tách các lần đọc kiểm tra này khỏi mã cần chạy theo giới hạn. Việc tạo mọi khối dài k để debug có thể làm thời gian và bộ nhớ lớn hơn nhiều so với thuật toán dùng hạng.

### Những biến đổi và quan hệ hữu ích

Một ánh xạ kí tự **giữ nguyên thứ tự** và một-một sẽ giữ suffix array, vì mọi kết luận ở kí tự khác nhau đầu tiên không đổi. Đổi tên kí tự một-một nhưng đảo thứ tự chữ có thể làm SA thay đổi, dù quan hệ bằng nhau giữa kí tự vẫn được giữ.

Với chuỗi toàn cùng một kí tự, kết quả luôn là n-1,n-2,...,0. Với chuỗi mọi kí tự khác nhau, thứ tự hậu tố chỉ phụ thuộc kí tự đầu, nên SA bằng thứ tự sắp các vị trí theo kí tự tại đó.

Không giả sử nối thêm kí tự giữ thứ tự tương đối các hậu tố cũ; ví dụ `aa` và `aab` đã cho thấy điều ngược lại. Một phép kiểm tra dựa vào tính chất không đúng có thể khiến người học sửa một thuật toán vốn đang đúng.

### Đọc phản hồi từ hệ thống chấm

Nếu bị Wrong Answer, giữ lại một chuỗi nhỏ và in riêng order,classes, độ dài ở mỗi vòng trong quá trình tự debug. Kiểm tra khởi tạo, sau đó bước dịch, counting sort và gán hạng mới, thay vì thay đồng thời nhiều công thức.

Nếu bị Time Limit Exceeded, tìm xem mã có so kí tự trong comparator, tạo substring hoặc gọi comparison sort mỗi vòng nhưng được ước lượng như counting sort hay không. Cũng tính cả việc xuất n số và các phần xử lý sau SA.

Nếu bị Memory Limit Exceeded, kiểm tra có giữ tất cả hậu tố, tất cả tầng hạng hoặc các bản sao mảng không cần thiết. Nếu bị lỗi thực thi, kiểm tra cận count, mã kí tự âm, độ dài N sau thêm sentinel, phép modulo và việc tăng length.

Đo thời gian trên chuỗi toàn một kí tự, chuỗi xen kẽ và nhiều chuỗi có bảng chữ nhỏ, không chỉ chuỗi ngẫu nhiên bảng chữ lớn. Dữ liệu có nhiều lặp thường buộc thuật toán tiếp tục qua nhiều vòng trước khi mọi lớp khác nhau.

## 17. Câu hỏi tự kiểm tra

1. **SA[k] là gì?** Vị trí bắt đầu của hậu tố đứng hạng k theo thứ tự từ điển.
2. **Vì sao lưu chỉ số vẫn chưa làm cách sort trực tiếp nhanh?** Nó giảm vùng lưu, còn mỗi phép so hậu tố vẫn có thể đọc nhiều kí tự.
3. **Doubling dùng comparison sort mỗi vòng có cận nào?** O(n log^2 n), vì có O(log n) vòng và O(n log n) cho mỗi lần sort.
4. **Cặp hạng của khối vòng dài 2k gồm gì?** Hạng khối dài k tại i và hạng khối dài k tại (i+k) modulo N.
5. **Vì sao dịch order đi -k giúp sắp?** Nó tạo thứ tự đã tăng theo thành phần nửa sau của cặp.
6. **Vì sao counting sort phải ổn định?** Để khi sắp theo nửa đầu, thứ tự đúng của nửa sau trong nhóm bằng nhau được giữ lại.
7. **Sentinel cần điều kiện nào?** Riêng biệt, chỉ xuất hiện một lần và nhỏ hơn mọi phần tử dữ liệu thật.
8. **Có được bỏ sentinel trước vòng doubling cuối không?** Không. Các mảng và chỉ số modulo còn đang làm việc trên dãy N=n+1 phần tử.
9. **Khi nào có thể dừng sớm?** Khi mỗi vị trí đã có hạng riêng; mọi vòng dịch đã khác nhau trong phần đầu được xét.
10. **Vì sao không đổi classes tại chỗ khi gán lớp mới?** Mọi cặp trong một vòng phải dùng cùng hạng cũ cho khối dài k.
11. **Có SA thì so mẫu trong tìm kiếm nhị phân luôn O(1) chưa?** Chưa. Cách so trực tiếp vẫn có thể đọc O(|p|) kí tự cho mỗi bước.
12. **Một cận O(n) bộ nhớ đã đủ đánh giá giới hạn byte chưa?** Chưa. Cần tính số mảng, kích thước kiểu và các vùng dữ liệu cùng tồn tại.

Khi trình bày cách dựng suffix array, hãy nêu rõ dữ liệu được sắp ở từng vòng là hậu tố hay khối vòng, ý nghĩa hạng và chi phí của thao tác sắp. Từ bất biến đó, có thể đánh giá đúng tính đúng, số vòng, bộ nhớ và mức phù hợp với ràng buộc của đề.