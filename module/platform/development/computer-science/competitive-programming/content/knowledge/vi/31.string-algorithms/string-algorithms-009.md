# Kết hợp thuật toán chuỗi với tìm kiếm nhị phân và đếm

Một bài toán chuỗi có thể yêu cầu tìm độ dài lớn nhất thỏa một điều kiện về số lần xuất hiện. Nếu thử mọi độ dài và so từng đoạn bằng cách trực tiếp, tổng công việc thường quá lớn. Một cách xây dựng lời giải là tách ba phần:

1. Thuật toán chuỗi cung cấp thông tin khớp nhanh tại từng vị trí.
2. Một phép đếm kiểm tra tính khả thi của một độ dài đã chọn.
3. Tìm kiếm nhị phân tìm ranh giới giữa các độ dài khả thi và không khả thi.

Ba phần phải được chứng minh phù hợp với nhau. Tính được hash hoặc mảng Z nhanh không tự chứng minh phép đếm đúng. Kiểm tra được một độ dài cũng chưa đủ để dùng tìm kiếm nhị phân nếu điều kiện không đơn điệu.

Bài học dùng một bài toán cụ thể: tìm tiền tố dài nhất xuất hiện ít nhất K lần **không chồng lấn** trong chính chuỗi. Z function xác định các vị trí khớp, một lượt tham lam đếm tối đa số lần có thể chọn, rồi tìm kiếm nhị phân tối ưu độ dài. Trường hợp cho phép chồng lấn được phân tích riêng để thấy khi nào phép cộng dồn tốt hơn việc kiểm tra lại nhiều lần.

## 1. Chốt đối tượng đang được tìm và cách đếm

Cho chuỗi s không rỗng, độ dài n, đánh chỉ số từ 0. Với mỗi độ dài L, 1<=L<=n, mẫu đang xét là tiền tố:

\[
p_L=s[0,L).
\]

Một lần xuất hiện của mẫu ở vị trí t chiếm đoạn nửa mở [t,t+L), với:

\[
0\le t\le n-L,
\qquad s[t,t+L)=p_L.
\]

Vị trí t=0 luôn là một lần xuất hiện của mọi tiền tố không rỗng. Nếu đếm trong chính s, phải tính lần này; nếu đếm trong một văn bản khác, chỉ tính các vị trí của văn bản đó.

### Hai nghĩa khác nhau của “xuất hiện nhiều lần”

Nếu cho phép chồng lấn, chỉ cần đếm tất cả vị trí bắt đầu hợp lệ. Nếu không cho phép chồng lấn, cần chọn một tập vị trí sao cho các đoạn tương ứng đôi một không giao nhau.

Với các vị trí được chọn tăng dần t1,t2,...,tq, không chồng lấn tương đương:

\[
t_{j+1}\ge t_j+L.
\]

Dấu bằng được phép: [0,2) và [2,4) nằm sát nhau nhưng không dùng chung kí tự.

Ví dụ s=`aaaaa`, L=3:

- Các vị trí xuất hiện là 0,1,2, nên số lần nếu cho chồng lấn là 3.
- Mỗi đoạn dài 3; không thể chọn hai đoạn không giao nhau trong chuỗi dài 5. Số lần không chồng lấn tối đa chỉ là 1.

Không dùng cùng một phép đếm cho hai yêu cầu này. Chúng chia sẻ các vị trí khớp nhưng có điều kiện chọn khác nhau.

### Tiền tố khác đoạn con tùy ý

Bài đang tìm tiền tố s[0,L), không phải tìm một đoạn con bất kỳ dài L xuất hiện nhiều lần. Khi L đã biết, mẫu cũng được xác định duy nhất.

Nếu mẫu được phép bắt đầu ở bất cứ đâu, cần tìm trong nhiều nhóm nội dung khác nhau. Một mảng Z so với tiền tố cố định không tự giải quyết phần chọn mẫu ấy. Phải đọc đúng phạm vi trước khi chọn phép kiểm tra.

## 2. Dùng Z function để biết đoạn nào khớp

Với i>=1, định nghĩa:

\[
Z[i]=\operatorname{LCP}(s,s[i,n)),
\]

là số kí tự liên tiếp bắt đầu tại i bằng các kí tự đầu của s. Do đó, với L>=1:

\[
s[i,i+L)=s[0,L)\iff Z[i]\ge L,
\]

khi đoạn đủ dài. Bản thân cận Z[i]<=n-i cũng ngăn một đoạn vượt cuối chuỗi đạt ngưỡng L.

Bài dùng quy ước Z[0]=0 trong hàm xây dựng. Khi đếm, kiểm tra vị trí 0 riêng thay vì giả vờ Z[0] đã mang giá trị n.

Ví dụ s=`abababa`:

```text
vị trí i:  0 1 2 3 4 5 6
kí tự:     a b a b a b a
Z[i]:      0 0 5 0 3 0 1
```

Với L=3, tiền tố là `aba`, các vị trí khớp là 0,2,4. Với L=4, tiền tố là `abab`, các vị trí khớp là 0,2.

Sau khi Z đã có, kiểm tra một vị trí với một độ dài chỉ cần phép so số nguyên, không phải so lại L kí tự. Đây là phần thông tin được dùng lại giữa các lần kiểm tra của tìm kiếm nhị phân.

### Hàm Z C++17

Duy trì một đoạn nửa mở [left,right) đã biết bằng tiền tố. Nếu i ở bên trong đoạn, sao chép được phần khớp chắc chắn tới biên right; sau đó so thêm để mở rộng nếu cần.

```cpp
#include <algorithm>
#include <string>
#include <vector>
using namespace std;

vector<int> zFunction(const string& s) {
    int n = static_cast<int>(s.size());
    vector<int> z(n, 0);
    int left = 0;
    int right = 0;

    for (int i = 1; i < n; ++i) {
        if (i < right) {
            z[i] = min(right - i, z[i - left]);
        }
        while (i + z[i] < n && s[z[i]] == s[i + z[i]]) {
            ++z[i];
        }
        if (i + z[i] > right) {
            left = i;
            right = i + z[i];
        }
    }
    return z;
}
```

Hàm tính trong O(n) thời gian và O(n) bộ nhớ. Các lần so thành công ngoài phần sao chép làm biên phải tiến về phải; tổng mức tiến không vượt n. Mỗi i có tối đa một phép so kí tự thất bại dừng vòng while.

Tính Z một lần trước khi tìm kiếm. Nếu dựng lại hoặc so chuỗi lại ở mỗi phép kiểm tra, cần tính chi phí đó vào lời giải; không được ghi O(1) cho một phép kiểm tra độ dài chỉ vì có công thức Z trong phần mô tả.

## 3. Trường hợp cho phép chồng lấn: đếm theo ngưỡng

Gọi Coverlap(L) là số lần tiền tố dài L xuất hiện nếu được chồng lấn. Với Z[0]=0:

\[
C_{\mathrm{overlap}}(L)
=1+\#\{i:1\le i<n,\ Z[i]\ge L\}.
\]

Số 1 là lần ở vị trí 0. Mỗi vị trí khác có độ khớp Z[i] đóng góp cho mọi độ dài 1,2,...,Z[i].

### Một phép kiểm tra trực tiếp

Với L cố định, quét i từ 1 tới n-1 và đếm Z[i]>=L, rồi cộng lần ở gốc. Mỗi phép kiểm tra mất O(n).

Điều kiện Coverlap(L)>=K đơn điệu theo L: một lần khớp mẫu dài L cũng là một lần khớp tiền tố ngắn hơn tại cùng vị trí. Vì vậy có thể tìm kiếm nhị phân với tổng O(n log n) sau khi đã có Z.

Tuy nhiên, trong trường hợp này còn một cách dùng phép đếm tốt hơn.

### Histogram và cộng dồn cho mọi độ dài

Đặt histogram[v] là số chỉ số i>=1 có Z[i]=v. Khi ấy tổng histogram từ L tới n cho số vị trí khớp ít nhất L kí tự.

```cpp
vector<int> count(n + 1, 0);
for (int i = 1; i < n; ++i) {
    if (z[i] > 0) {
        ++count[z[i]];
    }
}
for (int length = n - 1; length >= 1; --length) {
    count[length] += count[length + 1];
}
for (int length = 1; length <= n; ++length) {
    ++count[length];  // Lan xuat hien tai 0.
}
```

Sau đó count[L]=Coverlap(L) cho mọi L>=1. Toàn bộ bước đếm chỉ mất O(n). Một truy vấn K có thể quét các độ dài để lấy độ dài lớn nhất với count[L]>=K, hoặc tìm kiếm nhị phân trên mảng count không tăng trong O(log n).

Nếu chỉ có một K, tổng tiền xử lý và quét O(n) đã tốt hơn việc làm lại phép kiểm tra O(n) cho mỗi mức tìm kiếm. Tìm kiếm nhị phân là một công cụ, không phải bước bắt buộc khi mọi câu trả lời đã được tổng hợp rẻ hơn.

### Vì sao không dùng trực tiếp histogram cho bài không chồng lấn?

Histogram chỉ biết có bao nhiêu vị trí đạt ngưỡng L. Nó không giữ điều kiện khoảng cách giữa các vị trí được chọn.

Với s=`abababa`, L=3, số lần chồng lấn là 3 ở 0,2,4. Nhưng chỉ chọn được 2 lần không chồng lấn, chẳng hạn các đoạn [0,3) và [4,7).

Dùng count[3]=3 làm số lần không chồng lấn sẽ sai. Để xử lý yêu cầu khoảng cách, cần một phép kiểm tra khác, sử dụng cả thứ tự vị trí lẫn độ dài L.

## 4. Đếm tối đa số lần không chồng lấn với L cố định

Gọi C(L) là số lần không chồng lấn tối đa có thể chọn cho tiền tố dài L.

Mọi lần xuất hiện đều là một đoạn có cùng độ dài L. Quét từ trái sang phải, luôn lấy lần xuất hiện sớm nhất không giao với các đoạn đã chọn:

1. Bắt đầu ở vị trí 0.
2. Nếu vị trí hiện tại khớp tiền tố dài L, chọn nó và nhảy L vị trí.
3. Nếu không khớp, tiến 1 vị trí.
4. Dừng khi không còn đủ L kí tự.

Sau khi chọn đoạn [i,i+L), vị trí bắt đầu tiếp theo nhỏ nhất được phép là i+L. Do đó nhảy L không bỏ một lựa chọn hợp lệ nào tương thích với đoạn vừa chọn.

### Giả mã

```text
count = 0
i = 0
while i + L <= n:
    if i == 0 hoặc Z[i] >= L:
        count tăng 1
        i tăng L
    else:
        i tăng 1
return count
```

Nếu chỉ cần biết có đạt K hay không, có thể dừng ngay khi count>=K. Nếu cần số tối đa hoặc danh sách đầy đủ, tiếp tục quét tới cuối.

### Vì sao tham lam chọn sớm nhất là tối ưu?

Xét tập các lần xuất hiện còn hợp lệ sau những đoạn đã chọn. Gọi a là vị trí bắt đầu sớm nhất trong tập ấy. Một phương án tối ưu có thể chọn đoạn đầu tiên tại b>=a.

Vì các đoạn đều dài L:

\[
a+L\le b+L.
\]

Thay đoạn đầu tiên ở b bằng đoạn ở a không làm thời điểm kết thúc muộn hơn. Những đoạn còn lại vốn bắt đầu không sớm hơn b+L vẫn không giao với đoạn mới kết thúc ở a+L.

Vậy tồn tại một phương án tối ưu bắt đầu bằng lựa chọn sớm nhất a. Bỏ phần đã xử lý và lặp lại lập luận cho các đoạn còn lại, ta thu được toàn bộ lựa chọn tham lam là tối ưu.

Đây là lập luận trao đổi cho các đoạn bằng độ dài. Không dùng nó mà không kiểm tra lại khi bài có các mẫu dài khác nhau, trọng số khác nhau hoặc một điều kiện chọn bổ sung.

### Lần ở vị trí 0 có làm mất phương án tốt hơn không?

Không. Vị trí 0 luôn khớp tiền tố và là vị trí sớm nhất. Theo lập luận trên, có thể chọn nó trong một phương án đạt số lần tối đa.

Ví dụ s=`abababa`, L=3:

```text
chọn 0:  [0,3)
bỏ 2 vì bắt đầu trước 3
chọn 4:      [4,7)
```

Kết quả C(3)=2. Với L=4, sau khi chọn [0,4), lần ở 2 bị giao và không có lần nào đủ dài phía sau, nên C(4)=1.

### Cận thời gian của một lượt kiểm tra

Biến i chỉ tăng và không vượt n trong những lần thực sự kiểm tra. Mỗi bước dùng O(1) nhờ Z. Dù có bước nhảy L và bước nhảy 1, tổng số vòng lặp không vượt O(n).

Một lượt tính C(L) mất O(n) thời gian và O(1) bộ nhớ ngoài mảng Z nếu chỉ đếm. Nếu lưu các vị trí, cần thêm O(C(L)) bộ nhớ cho đầu ra.
## 5. Chứng minh điều kiện tìm kiếm nhị phân là đơn điệu

Định nghĩa với L>=1:

\[
F(L)=[C(L)\ge K].
\]

Ta cần tìm L lớn nhất sao cho F(L) đúng. Muốn dùng tìm kiếm nhị phân, phải chứng minh nếu một độ dài khả thi thì mọi độ dài dương nhỏ hơn cũng khả thi.

Giả sử độ dài L có ít nhất K lần không chồng lấn ở các vị trí:

\[
t_1<t_2<\cdots<t_K,
\qquad t_{j+1}\ge t_j+L.
\]

Lấy bất kỳ L' với 1<=L'<=L. Tại mỗi tj, đoạn dài L đã bằng tiền tố dài L, nên phần L' kí tự đầu cũng bằng tiền tố dài L'. Các đoạn mới còn thỏa:

\[
t_{j+1}\ge t_j+L\ge t_j+L'.
\]

Vì vậy chính các vị trí đó chứng minh độ dài L' cũng có K lần không chồng lấn. Suy ra F có dạng:

```text
độ dài tăng:  1 2 ... đáp án | đáp án+1 ...
F(L):         đúng ... đúng | sai ... sai
```

Nếu không có tiền tố không rỗng nào đạt K, phần đúng ở các độ dài dương rỗng và đáp án quy ước là 0.

### C(L) không tăng nhưng không có nghĩa giảm đúng 1

Lập luận còn cho C(L')>=C(L) khi L'<=L. Tuy vậy, số lần có thể giảm mạnh hoặc giữ nguyên qua nhiều độ dài.

Không nội suy số đếm bằng một công thức tuyến tính giữa hai độ dài đã thử. Tìm kiếm nhị phân chỉ dùng thứ tự đúng-sai của điều kiện, không yêu cầu C giảm đều.

Các vị trí được tham lam chọn cũng có thể thay đổi khi L đổi. Chứng minh đơn điệu dùng sự tồn tại của một phương án cho L', không đòi hai lần chạy tham lam phải trả cùng danh sách vị trí.

### Những điều kiện gần giống nhưng không tự đơn điệu

| Điều kiện theo độ dài L | Nhận xét |
|---|---|
| Có ít nhất K lần không chồng lấn | Có dạng đúng rồi sai như đã chứng minh |
| Có đúng K lần theo số tối đa C(L) | Có thể sai khi đếm quá nhiều, rồi đúng, rồi sai khi đếm quá ít |
| Tiền tố dài L đồng thời là hậu tố | Các border có thể nằm rời rạc theo độ dài |
| Tiền tố dài L là palindrome | Không phải mọi tiền tố ngắn hơn của một palindrome đều là palindrome |

Ví dụ với s=`aaaaaa`, số lần không chồng lấn tối đa là floor(6/L). Với điều kiện C(L)=2, L=1 cho 6 nên sai, L=3 cho 2 nên đúng, L=4 cho 1 nên sai. Không tìm kiếm nhị phân theo mô hình “đúng rồi sai” trực tiếp trên điều kiện bằng đúng 2.

Nếu một bài yêu cầu chọn đúng K lần nhưng cho phép bỏ các lần dư, việc tồn tại một cách chọn đúng K lại tương đương C(L)>=K. Cần phân biệt “tổng số tối đa bằng K” và “có thể lấy ra K lần”.

## 6. Chọn cận và bất biến tìm kiếm

K đoạn không chồng lấn, mỗi đoạn dài L, dùng tổng cộng K*L kí tự khác nhau trong chuỗi dài n. Do đó điều kiện cần là:

\[
KL\le n,
\qquad L\le\left\lfloor\frac nK\right\rfloor.
\]

Đây chỉ là cận độ dài, chưa đủ kết luận có khớp nội dung. Một chuỗi có thể chứa đủ chỗ nhưng các đoạn sau không bằng tiền tố.

Đặt:

\[
U=\left\lfloor\frac nK\right\rfloor.
\]

Ta tìm trong các độ dài 1 tới U. Nếu K>n, U=0, không có đáp án dương.

### Hai cận bao quanh đáp án

Dùng hai biến:

- low=0 là cận dưới khả thi theo quy ước tìm kiếm.
- high=U+1 là cận trên chắc chắn không khả thi.

Giá trị 0 không được đưa vào hàm đếm các đoạn. Nó chỉ biểu thị “chưa tìm được tiền tố không rỗng”. Không suy từ cận này ra một quy tắc đếm mẫu rỗng.

Bất biến:

\[
\text{đáp án}\in[low,high),
\]

với low đã biết đạt yêu cầu nếu low>0 và high vượt ranh giới khả thi. Mỗi bước lấy:

```cpp
int middle = low + (high - low) / 2;
if (hasAtLeastK(z, middle, required)) {
    low = middle;
} else {
    high = middle;
}
```

Chỉ lặp khi high-low>1, nên middle luôn lớn hơn low và nhỏ hơn high. Trong trường hợp low=0, middle vẫn ít nhất 1; hàm kiểm tra không nhận độ dài 0 và mọi bước nhảy length đều dương.

Khi vòng lặp kết thúc, high=low+1, không còn độ dài nguyên nào ở giữa. Bất biến và tính đơn điệu bảo đảm low là đáp án.

### Không giữ chứng cứ từ một middle bất kỳ

Một lần kiểm tra đúng trong quá trình tìm kiếm có thể thuộc một độ dài chưa tối ưu. Những lần kiểm tra khác có thể dừng sớm sau K lần, chưa thu đủ số tối đa.

Sau khi tìm được low, chạy lại một lượt tham lam ở đúng low để lấy số tối đa và danh sách vị trí cần xuất. Lượt O(n) này nằm trong cận tổng thể và giúp tách hàm kiểm tra nhanh khỏi phần dựng đáp án.

## 7. Bài toán hoàn chỉnh

Cho chuỗi s không rỗng chỉ gồm các chữ thường a-z và số nguyên K>=1.

Với mỗi tiền tố không rỗng s[0,L), xét số lần xuất hiện không chồng lấn tối đa C(L) trong s. Hãy:

1. Tìm độ dài L lớn nhất sao cho C(L)>=K.
2. Với độ dài tìm được, in số tối đa C(L) và một danh sách vị trí đạt số đó.

Nếu không có độ dài dương phù hợp, in L=0, số lần bằng 0 và một dòng vị trí rỗng. Đây là quy ước đầu ra cho trường hợp không có tiền tố không rỗng phù hợp, không phải số lần xuất hiện của mẫu rỗng.

Ràng buộc:

\[
1\le n=|s|\le10^6,
\qquad 1\le K\le10^9.
\]

K có thể lớn hơn n. Vị trí đầu tiên của chuỗi được đánh số 0. Những lần nằm sát nhau được phép; những lần dùng chung dù chỉ một kí tự không được chọn cùng nhau.

### Dữ liệu vào

Dòng đầu chứa s. Dòng thứ hai chứa K.

### Dữ liệu ra

In ba dòng:

1. Độ dài L lớn nhất.
2. Số lần không chồng lấn tối đa tại độ dài L, hoặc 0 khi L=0.
3. Các vị trí bắt đầu tăng dần của một cách chọn đạt số lần đó, dòng rỗng khi L=0.

Có thể tồn tại nhiều danh sách tối ưu. Lời giải dưới đây luôn chọn vị trí hợp lệ sớm nhất ở từng bước.

### Ví dụ 1

Dữ liệu vào:

```text
abababa
2
```

Kết quả:

```text
3
2
0 4
```

Tiền tố `aba` xuất hiện ở 0,2,4. Chọn 0 và 4 được hai đoạn không chồng lấn. Tiền tố dài 4 cần hai đoạn dùng tổng cộng 8 kí tự, vượt n=7, nên độ dài lớn hơn 3 không thể đạt hai lần.

### Ví dụ 2: số lần tối đa có thể lớn hơn K

Dữ liệu vào:

```text
abababab
3
```

Kết quả:

```text
2
4
0 2 4 6
```

Tiền tố dài 2 là `ab`, có bốn lần không chồng lấn. Mục tiêu là ít nhất ba lần nên độ dài 2 hợp lệ. Mọi L>=3 đều cần ít nhất 9 kí tự cho ba đoạn, vượt độ dài 8.

Dòng thứ hai phải in 4 theo yêu cầu số tối đa, không dừng ở 3 chỉ vì điều kiện khả thi đã đủ.

### Ví dụ 3: không có đáp án không rỗng

Dữ liệu vào:

```text
abc
2
```

Kết quả:

```text
0
0

```

Tiền tố ngắn nhất là `a` chỉ xuất hiện một lần. Theo tính đơn điệu, không tiền tố dài hơn nào có thể đạt hai lần.

## 8. Cài đặt C++17 đầy đủ

```cpp
#include <algorithm>
#include <iostream>
#include <string>
#include <vector>
using namespace std;

vector<int> zFunction(const string& s) {
    int n = static_cast<int>(s.size());
    vector<int> z(n, 0);
    int left = 0;
    int right = 0;

    for (int i = 1; i < n; ++i) {
        if (i < right) {
            z[i] = min(right - i, z[i - left]);
        }
        while (i + z[i] < n && s[z[i]] == s[i + z[i]]) {
            ++z[i];
        }
        if (i + z[i] > right) {
            left = i;
            right = i + z[i];
        }
    }
    return z;
}

// Dieu kien: 1 <= length <= n, required >= 1.
bool hasAtLeastK(const vector<int>& z, int length, long long required) {
    int n = static_cast<int>(z.size());
    int count = 0;
    int start = 0;

    while (start <= n - length) {
        if (start == 0 || z[start] >= length) {
            ++count;
            if (count >= required) {
                return true;
            }
            start += length;
        } else {
            ++start;
        }
    }
    return false;
}

// Quet den cuoi de lay so toi da, khong dung som o K.
vector<int> collectPositions(const vector<int>& z, int length) {
    int n = static_cast<int>(z.size());
    vector<int> positions;
    int start = 0;

    while (start <= n - length) {
        if (start == 0 || z[start] >= length) {
            positions.push_back(start);
            start += length;
        } else {
            ++start;
        }
    }
    return positions;
}

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    string s;
    long long required;
    if (!(cin >> s >> required)) {
        return 0;
    }
    int n = static_cast<int>(s.size());
    vector<int> z = zFunction(s);

    int upper = static_cast<int>(n / required);
    int low = 0;
    int high = upper + 1;

    while (high - low > 1) {
        int middle = low + (high - low) / 2;
        if (hasAtLeastK(z, middle, required)) {
            low = middle;
        } else {
            high = middle;
        }
    }

    vector<int> positions;
    if (low > 0) {
        positions = collectPositions(z, low);
    }

    cout << low << '\n';
    cout << positions.size() << '\n';
    for (int i = 0; i < static_cast<int>(positions.size()); ++i) {
        if (i > 0) {
            cout << ' ';
        }
        cout << positions[i];
    }
    cout << '\n';
    return 0;
}
```

### Các hàm có hợp đồng rõ ràng

Hàm hasAtLeastK và collectPositions chỉ nhận length dương. Bản thân lời giải bảo đảm điều đó: middle luôn dương khi được gọi và bước dựng danh sách chỉ chạy khi low>0.

Điều kiện start<=n-length giữ vị trí hợp lệ cuối cùng. Khi chọn một đoạn, start+=length đi đến vị trí đầu tiên có thể bắt đầu một đoạn không giao. Khi không khớp, chỉ tăng 1 để không bỏ vị trí có thể khớp ngay sau đó.

Hàm hasAtLeastK có thể dừng ở required, vì tìm kiếm chỉ cần một giá trị đúng-sai. Hàm collectPositions không dừng sớm, vì đầu ra yêu cầu số lần tối đa và toàn bộ danh sách được chọn.

Kiểu int đủ cho chỉ số, độ dài và count vì mỗi đại lượng không vượt n<=10^6. required dùng long long; phép n/required không có nguy cơ nhân K với L vượt cận kiểu int. Giá trị upper không vượt n nên chuyển lại int là hợp lệ theo ràng buộc.

Mã dùng cin >> s, phù hợp chuỗi không có khoảng trắng. Với đầu vào a-z, std::string đánh chỉ số theo byte cũng chính là theo kí tự của bài. Nếu dữ liệu là văn bản UTF-8 tổng quát, cần chốt lại đơn vị phần tử trước khi diễn giải độ dài và vị trí.

## 9. Chứng minh toàn bộ lời giải

### Bổ đề 1: kiểm tra vị trí bằng Z là chính xác

Ở vị trí 0, tiền tố dài L bằng chính nó. Ở vị trí i>=1, Z[i]>=L khi và chỉ khi L kí tự liên tiếp từ i bằng tiền tố dài L theo định nghĩa Z. Vòng quét chỉ xét những i còn đủ L kí tự.

Vì vậy mỗi lần tham lam chọn là một lần xuất hiện thật, và mọi lần xuất hiện còn tương thích với các lựa chọn trước đều được xét theo thứ tự tăng dần.

### Bổ đề 2: lượt tham lam đạt số lần tối đa

Mọi lần xuất hiện đều dài L. Chọn lần sớm nhất có thể không kết thúc muộn hơn lần đầu tiên trong bất kỳ phương án tối ưu nào. Thay thế bằng lựa chọn sớm nhất không làm mất các đoạn còn lại.

Lặp phép trao đổi cho phần còn lại chứng minh lượt tham lam đạt C(L). Vì vậy hasAtLeastK trả true đúng khi C(L)>=K; dừng sớm sau K lần không đổi kết luận tồn tại ít nhất K lần.

### Bổ đề 3: điều kiện khả thi đơn điệu

Từ K đoạn không chồng lấn dài L, rút ngắn mỗi đoạn xuống cùng độ dài L'<=L tại nguyên vị trí bắt đầu vẫn được K lần khớp tiền tố và không tạo giao nhau. Do đó khả thi ở L kéo theo khả thi ở mọi L' dương nhỏ hơn.

### Kết luận cho tìm kiếm và đầu ra

Mọi đáp án dương không vượt upper=floor(n/K). Cận low=0 và high=upper+1 bao quanh ranh giới; mỗi bước giữ đúng nửa còn chứa độ dài khả thi lớn nhất nhờ bổ đề 2 và 3.

Khi hai cận kề nhau, low là độ dài tối ưu. Nếu low>0, lượt dựng lại áp dụng bổ đề 1 và 2 tại đúng độ dài đó nên trả một danh sách hợp lệ có số phần tử tối đa. Nếu low=0, không có tiền tố không rỗng đạt yêu cầu và mã in đúng quy ước đầu ra.

## 10. Thời gian và bộ nhớ

Tính Z mất O(n). Với U=floor(n/K), tìm kiếm thực hiện O(log(U+1)) lượt kiểm tra, mỗi lượt O(n). Dựng đáp án và xuất các vị trí tốn thêm O(n).

Có thể viết tổng thời gian:

\[
O\bigl(n+n\log(U+1)\bigr),
\]

và chặn đơn giản bởi O(n log(n+1)). Phần O(n) riêng giữ công thức có ý nghĩa cả khi U=0 và không chạy vòng tìm kiếm.

Mảng Z, chuỗi s và danh sách vị trí dùng O(n) bộ nhớ. Hàm kiểm tra chỉ dùng một vài biến ngoài mảng có sẵn; nó không tạo danh sách ở mỗi độ dài thử.

Dừng sớm khi đã đủ K có thể làm nhiều lượt kiểm tra nhanh hơn, nhưng cận O(n) mỗi lượt vẫn cần giữ cho dữ liệu buộc phải quét xa. Không dùng một tối ưu dừng sớm để thay thế chứng minh cận xấu nhất.

Nếu thay điều kiện Z[start]>=length bằng so trực tiếp length kí tự, một lượt có thể tăng tới O(n*length). Khi đó toàn bộ lời giải không còn mang cận trên vừa nêu. Chính việc tiền xử lý thông tin khớp là cầu nối giữa thuật toán chuỗi và phép tìm kiếm.
## 11. Thay đổi mô hình đếm: phần nào còn dùng được?

Khung chung là tiền xử lý thông tin chuỗi, xây hàm kiểm tra, chứng minh đơn điệu rồi tìm ranh giới. Mỗi bước cần được xem lại khi đề thay đổi.

### Tiền tố của mẫu P xuất hiện trong một văn bản T

Nếu mẫu nguồn P và văn bản T khác nhau, có thể tính Z của:

\[
S=P+\#+T,
\]

với # không xuất hiện trong P,T. Đặt m=|P| và n=|T|. Tại vị trí t trong T:

\[
A[t]=\min\bigl(Z_S[m+1+t],m\bigr)
\]

là số kí tự đầu của P khớp từ t.

Tiền tố dài L của P xuất hiện tại t khi A[t]>=L. Các phần sau có thể dùng lại ý tưởng đếm, nhưng cần đổi đúng miền vị trí:

- Nếu cho phép chồng lấn, đếm mọi t đạt ngưỡng hoặc cộng dồn histogram của A.
- Nếu không chồng lấn, quét t tăng dần và nhảy L khi chọn một lần xuất hiện.
- Không coi t=0 của T là tự động khớp; chỉ nhận nó nếu A[0]>=L.
- Không cộng riêng lần ở đầu P vào số lần trong T.
- Cận độ dài là L<=m và, khi cần K đoạn không giao trong T, L<=floor(n/K).

Tính đơn điệu vẫn giữ: rút ngắn các đoạn đang khớp một tiền tố dài của P tạo các lần khớp tiền tố ngắn hơn tại cùng vị trí. Lập luận tham lam vẫn giữ vì mọi đoạn trong một phép kiểm tra đều dài L.

Phần đặc biệt start==0 trong mã của bài chính thuộc về việc tìm tiền tố trong chính s. Không sao chép nguyên điều kiện đó vào biến thể P,T.

### Chỉ quan tâm các lần được chồng lấn

Khi dùng count[L] đã tiền xử lý bằng histogram, một truy vấn “độ dài lớn nhất xuất hiện ít nhất K lần” có phép kiểm tra O(1). Vì count không tăng theo L, tìm kiếm nhị phân mỗi truy vấn mất O(log n).

Nếu có rất nhiều K trong miền 1 tới n, có thể còn tổng hợp câu trả lời cho mọi K:

1. Với mỗi L, cập nhật best[count[L]]=max(best[count[L]],L).
2. Đi K từ n-1 xuống 1 và gán best[K]=max(best[K],best[K+1]).

Bước đầu ghi độ dài tốt nhất trong các tiền tố có số lần đúng bằng một giá trị. Bước sau truyền kết quả từ số lần lớn hơn xuống yêu cầu ít nhất nhỏ hơn. Cuối cùng best[K] là độ dài tốt nhất cho yêu cầu ít nhất K lần khi được chồng lấn.

Cách tổng hợp này mất O(n) sau khi count đã có. Với K>n, không tiền tố không rỗng nào có thể có đủ K vị trí bắt đầu trong chuỗi dài n, nên đáp án bằng 0.

Không áp dụng trực tiếp cùng công thức từ histogram Z sang trường hợp không chồng lấn, vì count[L] lúc ấy chưa phải C(L). Điều kiện khoảng cách giữa các lần xuất hiện là phần công việc chưa được giải quyết.

### Nhiều giá trị K trong bài không chồng lấn

Có thể dùng lại mảng Z, nhưng chạy tìm kiếm độc lập cho Q truy vấn có cận đơn giản O(Q*n*log(n+1)). Cận đó có thể quá lớn nếu cả Q và n lớn.

Lời giải một truy vấn không tự mở rộng thành lời giải hiệu quả cho mọi quy mô nhiều truy vấn. Cần xem thêm cấu trúc đề và ràng buộc trước khi chọn một cách tổng hợp khác. Việc lưu các kết quả C(L) đã tính có thể tránh tính lại cùng độ dài, nhưng riêng nhận xét đó chưa chứng minh một cận tốt cho toàn bộ tập truy vấn.

### Dùng rolling hash thay cho Z

Một phép so hash O(1) có thể là cách kiểm tra ứng viên khớp trong những mô hình khác. Tuy nhiên, nếu dùng hash bằng nhau như bằng nội dung, va chạm có thể tạo ra một đoạn khớp giả.

Trong bài tìm kiếm nhị phân, một lần kiểm tra sai có thể làm bỏ nhánh chứa đáp án thật. Chỉ so lại một danh sách cuối cùng rồi phát hiện sai chưa khôi phục các độ dài đã bị loại. Hơn nữa, điều kiện hash bằng nhau không tự có tính đơn điệu chính xác theo độ dài như điều kiện bằng nội dung.

Nếu cần đúng xác định, phải bảo đảm phép kiểm tra tại các quyết định tìm kiếm là chính xác hoặc có một cơ chế tính lại đúng đầy đủ. Bước so nội dung bổ sung cũng cần được tính vào thời gian. Với mẫu luôn là tiền tố của một chuỗi cố định như bài chính, Z đã cung cấp phép khớp chính xác nên không cần đưa thêm rủi ro va chạm.

## 12. Những lỗi dễ gặp khi ghép các thành phần

| Lỗi | Hậu quả và cách nhận ra |
|---|---|
| Đếm mọi Z[i]>=L cho yêu cầu không chồng lấn | Tính cả các đoạn giao nhau; cần chọn theo khoảng cách ít nhất L |
| Dùng Z[0]=0 mà quên lần ở gốc | Bỏ mất một lần xuất hiện luôn tồn tại trong chính s |
| Gán mọi vị trí 0 là khớp trong biến thể P,T | Tự thêm một lần mà văn bản có thể không chứa |
| Sau khi chọn đoạn, tăng start lên L+1 | Bỏ những lần nằm sát đoạn trước; vị trí start+L vẫn hợp lệ |
| Sau khi chọn đoạn, chỉ tăng start lên 1 rồi vẫn đếm mọi lần | Giữ các lần chồng lấn nếu không có điều kiện tương thích khác |
| Dùng start<n-L | Bỏ vị trí hợp lệ cuối cùng; cần start<=n-L |
| Dừng hàm dựng kết quả khi vừa đủ K | Không đáp ứng yêu cầu in số lần tối đa C(L) |
| Gọi hàm tham lam với length=0 | Bước nhảy có thể bằng 0 gây vòng lặp không kết thúc |
| Tìm nhị phân trên điều kiện C(L)=K | Điều kiện có thể sai-đúng-sai, không phù hợp bất biến đã chọn |
| Kết luận floor(n/K) luôn đạt được | Đây chỉ là cận sức chứa, còn phải kiểm tra nội dung |
| Lưu danh sách ở một middle rồi in ngay sau tìm kiếm | Có thể thuộc độ dài khác đáp án hoặc mới được đếm dừng sớm |
| Ghi O(log n) vì chỉ đếm số vòng nhị phân | Bỏ chi phí O(n) trong mỗi lần kiểm tra |
| Dùng phép so trực tiếp dài L nhưng vẫn ghi kiểm tra O(n) | Một vị trí có thể tốn O(L), làm tổng tăng |
| Nhân K*L trong int mà không xét cận | Có thể tràn với tham số lớn; cận n/K tránh phép nhân không cần thiết |

Ngoài ra, cần giữ nhất quán đoạn nửa mở trong hàm Z. Dùng right là cận không lấy nhưng cập nhật right=i+z[i]-1 sẽ làm sai các giá trị khớp trước cả khi bước đếm bắt đầu.

Khi sửa lỗi, nên tách ba đầu ra trung gian: mảng Z, C(L) ở một độ dài cố định và ranh giới tìm kiếm. Nếu Z đã đúng nhưng C(L) khác kết quả trực tiếp, lỗi nằm trong cách chọn hoặc đếm. Nếu từng C(L) đều đúng trên ca nhỏ mà đáp án vẫn sai, kiểm tra cận, điều kiện cập nhật và quy ước độ dài 0.

## 13. Tự tạo ca kiểm thử và lời giải tham chiếu

Các gợi ý dưới đây dành cho quá trình luyện tập. Chúng chưa phải kết quả chạy mã hay xác nhận từ hệ thống chấm.

### Những ca nhỏ có thể tính bằng tay

| S | K | Độ dài tốt nhất | Số tối đa ở độ dài đó | Một danh sách vị trí |
|---|---:|---:|---:|---|
| `a` | 1 | 1 | 1 | 0 |
| `a` | 2 | 0 | 0 | Rỗng |
| `aaaaa` | 2 | 2 | 2 | 0,2 |
| `aaaaaa` | 3 | 2 | 3 | 0,2,4 |
| `abababa` | 2 | 3 | 2 | 0,4 |
| `abababab` | 3 | 2 | 4 | 0,2,4,6 |
| `abcabcabc` | 2 | 3 | 3 | 0,3,6 |
| `abc` | 2 | 0 | 0 | Rỗng |

Nên có thêm các trường hợp sau:

- K=1: đáp án phải là cả chuỗi, số lần tối đa tại độ dài n bằng 1.
- K>n: đáp án 0, không cần tìm được một độ dài dương.
- Chuỗi có kí tự đầu chỉ xuất hiện một lần và K>=2: không có đáp án dương.
- Một lần khớp kết thúc đúng ở n: không bỏ cận cuối.
- Hai lần nằm sát nhau: phải cho phép khoảng cách đúng bằng L.
- Các lần khớp dày đặc nhưng giao nhau: kiểm tra khác biệt giữa đếm chồng lấn và không chồng lấn.
- Đáp án đúng bằng upper=floor(n/K): kiểm tra cận trên không loại nhầm giá trị lớn nhất cần xét.

### Đối chiếu độc lập từng lớp

Với chuỗi nhỏ, có thể kiểm tra Z bằng cách so trực tiếp tiền tố với từng hậu tố từ độ khớp 0. Hàm chậm O(n^2) phù hợp để đối chiếu từng phần tử, không dùng cho giới hạn lớn.

Để kiểm tra C(L) mà không chỉ viết lại cùng lựa chọn tham lam, dùng quy hoạch động trực tiếp cho từng L trên dữ liệu nhỏ:

- dp[pos] là số lần không chồng lấn tối đa lấy được trong phần chuỗi từ pos tới cuối.
- Luôn có thể bỏ vị trí pos, nên xét dp[pos+1].
- Nếu pos+L<=n và phép so kí tự thật cho thấy s[pos,pos+L)=s[0,L), có thể chọn đoạn này và xét 1+dp[pos+L].
- Lấy giá trị lớn hơn giữa hai lựa chọn; tính pos giảm dần, với dp[n]=0.

Giá trị dp[0] là một kết quả tham chiếu cho C(L). Khi phép khớp được tính trực tiếp, cách này không phụ thuộc vào mảng Z cũng như quyết định tham lam cần kiểm tra.

Sau đó thử mọi L từ 1 tới n, lấy độ dài lớn nhất có dp[0]>=K và so với đáp án tìm kiếm nhị phân. Với cách tổ chức đơn giản, phép đối chiếu có thể chậm tới O(n^3) khi tính lại so khớp cho mọi L và vị trí; đó là công cụ cho n nhỏ.

Việc đối chiếu mọi độ dài còn kiểm tra tính đơn điệu thực tế của các số đếm trên ca đang xét. Nếu bản tham lam cho C(L+1)>C(L), có một lỗi cần tìm vì kết quả tối ưu đã được chứng minh không tăng.

### Kiểm tra danh sách đầu ra

Với độ dài đáp án L>0 và danh sách t1,...,tq:

1. Mọi vị trí phải trong [0,n-L].
2. Danh sách phải tăng dần và tj+1>=tj+L.
3. So trực tiếp từng đoạn với tiền tố dài L để xác nhận nội dung.
4. Phải có q>=K.
5. Số q phải bằng C(L) của lời giải tham chiếu nếu đề yêu cầu số tối đa.
6. Nếu L<upper, độ dài L+1 phải không đạt K lần; điều này kiểm tra ranh giới tối ưu sau khi đã xác nhận phép đếm.

Không chỉ đối chiếu số lượng với một danh sách mẫu cố định. Một lời giải khác có thể trả danh sách khác nhưng vẫn tối ưu. Mã tham lam trong bài chọn các vị trí sớm nhất nên đầu ra của nó có quy tắc riêng, còn yêu cầu bài chỉ cần một danh sách đạt tối đa.

### Các quan hệ kiểm tra nhanh

Với mọi L trong [1,n]:

\[
1\le C(L)\le\left\lfloor\frac nL\right\rfloor,
\qquad C(L)\le C_{\mathrm{overlap}}(L).
\]

Vì tiền tố luôn xuất hiện ở gốc nên cận dưới là 1. Khi L=1, các đoạn chỉ có một kí tự; mọi vị trí chứa s[0] đều có thể chọn, nên C(1) bằng số lần kí tự đầu xuất hiện. Khi L=n, C(n)=1.

Nếu giữ nguyên s và tăng yêu cầu K, độ dài đáp án không thể tăng. Một phương án đạt số lần lớn hơn cũng đạt mọi yêu cầu ít hơn bằng cách giữ nguyên hoặc bỏ bớt các đoạn.

Các quan hệ này giúp phát hiện sai, nhưng không đủ để chứng minh đầu ra đúng. Vẫn cần đối chiếu phép khớp và số tối đa trên các ca nhỏ độc lập.

### Kiểm tra giới hạn lớn và đọc phản hồi

Chuỗi dài toàn a có thể tạo nhiều vị trí khớp và nhiều đoạn nằm sát nhau. Chuỗi xen kẽ kiểm tra các lần xuất hiện có chu kỳ; chuỗi với kí tự đầu hiếm buộc nhiều bước tăng 1 trong các lượt kiểm tra không đạt.

Đo cả thời gian tính Z, các lượt kiểm tra và xuất danh sách. Với L=1, danh sách có thể chứa tới n vị trí; chi phí đầu ra cũng thuộc lời giải.

Nếu bị Wrong Answer, tìm một ca nhỏ rồi kiểm tra lần lượt Z, số đếm ở độ dài cố định, và ranh giới tìm kiếm. Nếu bị Time Limit Exceeded, xem có tính lại Z, tạo substring hoặc so lại từng mẫu trong mỗi vòng hay không. Nếu bị lỗi thực thi, ưu tiên kiểm tra chỉ số cuối và việc gọi hàm với độ dài 0.

## 14. Câu hỏi tự kiểm tra

1. **Z[i]>=L cho biết điều gì?** Đoạn dài L bắt đầu tại i bằng tiền tố dài L, với i>=1; vị trí 0 được xử lý riêng theo quy ước Z[0]=0.
2. **Vì sao đếm mọi vị trí khớp có thể sai?** Nếu đề cấm chồng lấn, nhiều vị trí khớp có thể chiếm chung kí tự và không được chọn cùng nhau.
3. **Vì sao chọn lần sớm nhất là tối ưu trong một phép kiểm tra?** Các đoạn đều dài L nên lần sớm nhất cũng kết thúc sớm nhất; thay nó vào phương án tối ưu không làm mất các đoạn sau.
4. **Tính đơn điệu đến từ đâu?** Rút ngắn những đoạn đã chọn giữ nguyên khớp tiền tố và không tạo chồng lấn mới.
5. **Vì sao 0 được dùng làm cận nhưng không được đưa vào hàm đếm?** Nó biểu thị không có đáp án không rỗng; bước nhảy của hàm đếm yêu cầu độ dài dương.
6. **Vì sao high=floor(n/K)+1 chắc chắn không khả thi?** K đoạn dài bằng high sẽ cần nhiều hơn n kí tự khác nhau.
7. **Tại sao hàm kiểm tra dừng ở K nhưng hàm dựng kết quả không dừng?** Một hàm chỉ quyết định tính khả thi, còn đầu ra yêu cầu số tối đa và danh sách tương ứng.
8. **Khi nào histogram tốt hơn tìm kiếm nhị phân với quét lại?** Khi số lần được phép chồng lấn và có thể tổng hợp mọi ngưỡng Z trong O(n).
9. **Tìm kiếm nhị phân có làm tổng thời gian chỉ còn O(log n) không?** Không. Phải nhân số lượt với chi phí phép kiểm tra, rồi cộng tiền xử lý và dựng đáp án.
10. **Có thể dùng bài này để tìm đoạn con bất kỳ lặp nhiều lần ngay không?** Chưa. Z ở đây chỉ so với một tiền tố cố định; bài chọn đoạn tùy ý cần thêm thông tin hoặc thuật toán khác.

Khi giải một bài chuỗi có tối ưu độ dài, hãy viết rõ mẫu ở mỗi độ dài là gì, số đếm có cho phép chồng lấn không, hàm kiểm tra trả lời đúng câu hỏi nào và vì sao điều kiện đơn điệu. Khi các điểm đó đã được chứng minh, tìm kiếm nhị phân trở thành bước tìm ranh giới của một mô hình chính xác.