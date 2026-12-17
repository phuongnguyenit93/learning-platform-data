# Khai thác tính chất XOR trong ghép cặp và tiền tố

XOR có một tính chất đặc biệt hữu ích: **một giá trị XOR với chính nó bằng 0**. Nhờ đó, những thành phần xuất hiện hai lần có thể bị triệt tiêu, còn phần cần tìm được giữ lại.

Trong lập trình thi đấu, tính chất này xuất hiện ở hai nhóm bài:

- Ghép các lần xuất hiện bằng nhau hoặc tìm phần tử còn lẻ sau khi các cặp triệt tiêu.
- Dùng tiền tố XOR để loại phần chung của hai tiền tố, từ đó tính hoặc đếm đoạn con.

Điểm quan trọng là nhận ra thứ gì đang được ghép cặp: giá trị trong dữ liệu, hai lần xuất hiện của cùng giá trị hay hai chỉ số tiền tố. Dùng đúng công thức nhưng áp dụng cho nhầm đối tượng vẫn cho lời giải sai.

Bài học xây dựng các tính chất cần dùng, phân tích giả thiết của từng cách triệt tiêu và triển khai đầy đủ bài đếm đoạn con có XOR bằng một giá trị cho trước.

## 1. XOR hoạt động độc lập trên từng bit

Trong C++, toán tử XOR theo bit là `^`:

| Bit thứ nhất | Bit thứ hai | XOR |
|---:|---:|---:|
| 0 | 0 | 0 |
| 0 | 1 | 1 |
| 1 | 0 | 1 |
| 1 | 1 | 0 |

Ví dụ:

```text
5 = 101₂
3 = 011₂
--------- XOR
6 = 110₂
```

`5 ^ 3 = 6`, khác với `5 | 3 = 7` và `5 + 3 = 8`.

Toán tử `^` không phải phép lũy thừa. Muốn biểu diễn một lũy thừa của `2` bằng dịch bit, cần chọn đúng kiểu và số lần dịch; không viết `2 ^ k` với ý nghĩa `2` mũ `k`.

Bài dùng kiểu không dấu 64 bit:

```cpp
#include <cstdint>
using Mask = std::uint64_t;
```

Các phép XOR luôn ở trong miền 64 bit, không cần phép cộng hay trừ các giá trị để thực hiện triệt tiêu.

## 2. Bốn tính chất tạo nên các công thức

Với các mặt nạ cùng độ rộng:

### Phần tử trung hòa

\[
x\oplus0=x.
\]

XOR với một từ toàn bit 0 giữ nguyên giá trị.

### Tự triệt tiêu

\[
x\oplus x=0.
\]

Mỗi bit được XOR với chính nó, nên mọi vị trí trở thành 0.

### Giao hoán

\[
x\oplus y=y\oplus x.
\]

### Kết hợp

\[
(x\oplus y)\oplus z=x\oplus(y\oplus z).
\]

Giao hoán và kết hợp cho phép đổi thứ tự, đặt lại ngoặc để gom các giá trị bằng nhau thành cặp.

Chẳng hạn:

\[
7\oplus3\oplus7\oplus9\oplus3
=(7\oplus7)\oplus(3\oplus3)\oplus9
=9.
\]

Một giá trị xuất hiện số lần chẵn triệt tiêu hết; xuất hiện số lần lẻ thì còn lại một bản sao trong tổng XOR.

Nói cách khác, XOR giữ thông tin về tính chẵn lẻ của số lần xuất hiện ở mức bit. Nó không lưu đầy đủ tần suất hoặc thứ tự ban đầu.

## 3. Tìm một phần tử không có cặp

### Bài toán và giả thiết

Mọi giá trị trong mảng xuất hiện đúng hai lần, trừ một giá trị xuất hiện đúng một lần. Hãy tìm giá trị đó.

XOR toàn bộ mảng:

```cpp
Mask findSingle(const std::vector<Mask>& values) {
    Mask result = 0;
    for (Mask x : values) {
        result ^= x;
    }
    return result;
}
```

Hàm cần header `<vector>` ngoài định nghĩa `Mask`.

Mỗi cặp bằng nhau triệt tiêu, chỉ còn phần tử xuất hiện một lần. Thời gian là `O(n)`, bộ nhớ phụ là `O(1)` ngoài dữ liệu đầu vào.

Lập luận cũng áp dụng khi có đúng một giá trị xuất hiện số lần lẻ, còn mọi giá trị khác xuất hiện số lần chẵn. Nhưng nếu đề yêu cầu “xuất hiện đúng một lần”, bạn vẫn cần dựa vào giả thiết của đề; XOR không tự kiểm tra được số lần xuất hiện thật sự.

### Kết quả 0 vẫn có thể là đáp án hợp lệ

Với `[5,5,0]`, phần tử không có cặp là `0`, tổng XOR cũng bằng `0`.

Không được kết luận `result==0` nghĩa là không có phần tử lẻ. Ngược lại, một tổng XOR bằng `0` cũng không chứng minh mọi giá trị đã thành cặp:

\[
1\oplus2\oplus3=0,
\]

trong khi cả ba giá trị đều xuất hiện một lần.

Nếu có nhiều giá trị lẻ, tổng XOR có thể không trùng bất kỳ phần tử nào. Ví dụ `[1,2,4]` cho kết quả `7`.

Vì thế, lời giải ngắn này đúng nhờ cấu trúc số lần xuất hiện đã được bảo đảm, không phải vì XOR là một phép tìm phần tử duy nhất trong mọi mảng.

## 4. Tìm hai phần tử không có cặp

Giả sử mọi giá trị xuất hiện đúng hai lần, trừ hai giá trị **khác nhau** `a,b` mỗi giá trị xuất hiện một lần.

XOR toàn bộ mảng được:

\[
d=a\oplus b.
\]

Vì `a≠b`, có ít nhất một vị trí bit mà chúng khác nhau, nên `d≠0`.

Chọn một bit 1 của `d`, chẳng hạn bit 1 thấp nhất:

```cpp
Mask bit = d & (Mask{0} - d);
```

Chia các giá trị thành hai nhóm theo việc có bật `bit` hay không.

- Hai bản sao của một giá trị có cùng bit tại vị trí đó, nên vào cùng nhóm và triệt tiêu trong nhóm.
- `a` và `b` có bit khác nhau tại vị trí đã chọn, nên nằm ở hai nhóm khác nhau.

XOR riêng từng nhóm sẽ thu được hai giá trị cần tìm.

```cpp
std::pair<Mask, Mask> findTwoSingles(const std::vector<Mask>& values) {
    Mask difference = 0;
    for (Mask x : values) {
        difference ^= x;
    }

    // Gia thiet: co dung hai gia tri le khac nhau.
    // Vi vay difference khac 0.
    Mask bit = difference & (Mask{0} - difference);

    Mask first = 0;
    Mask second = 0;
    for (Mask x : values) {
        if ((x & bit) != 0) {
            first ^= x;
        } else {
            second ^= x;
        }
    }
    return {first, second};
}
```

Hàm cần `<utility>` và `<vector>`. Nếu đề yêu cầu kết quả tăng dần, sắp thứ tự hai giá trị trước khi in; thuật toán tự nó không bảo đảm thứ tự đầu ra.

### Ví dụ

Với `[1,2,1,3,2,5]`:

\[
d=3\oplus5=6=110_2.
\]

Bit 1 thấp nhất có giá trị `2`. Hai giá trị `3=011₂` và `5=101₂` khác nhau tại bit này.

Các cặp `1,1` và `2,2` vẫn vào cùng nhóm theo từng cặp rồi triệt tiêu. Hai nhóm để lại `3` và `5`.

Một trong hai đáp án có thể bằng `0`, ví dụ `[0,4,7,4]` cho `0` và `7`. Chính tổng `a⊕b` phải khác `0`, không phải từng đáp án đều phải khác `0`.

## 5. Ghép hai giá trị sao cho XOR bằng K

Từ:

\[
x\oplus y=K,
\]

XOR hai vế với `x`:

\[
y=x\oplus K.
\]

Với một giá trị `x` và mục tiêu `K`, giá trị đối tác được xác định duy nhất là `x^K`.

Đây là cơ sở của cách đếm cặp chỉ số `i<j` có `a_i^a_j=K`:

```text
frequency ban đầu rỗng
answer = 0
với mỗi x theo thứ tự mảng:
    answer += frequency[x XOR K]
    tăng frequency[x]
```

`frequency` chỉ chứa các phần tử đã đi qua. Do đó, mỗi cặp được đếm khi gặp phần tử thứ hai, không tự ghép một vị trí với chính nó và không đếm cặp theo cả hai chiều.

Phải lưu **tần suất**, không chỉ sự có mặt. Với `[1,1,1]`, `K=0`, có ba cặp chỉ số. Một tập hợp chỉ ghi “đã có giá trị 1” không phân biệt được đã có một hay hai đối tác trước đó.

### Nếu phải ghép toàn bộ phần tử thành các cặp

Đây là câu hỏi khác với đếm mọi cặp có thể tạo.

- Nếu `K=0`, hai giá trị trong mỗi cặp phải bằng nhau. Mỗi giá trị cần có tần suất chẵn.
- Nếu `K≠0`, `x` và `x^K` là hai giá trị khác nhau. Cần số lần xuất hiện của chúng bằng nhau để ghép hết.

Điều kiện thứ hai là đủ vì phép lấy đối tác có tính chất:

\[
(x\oplus K)\oplus K=x.
\]

Các giá trị được chia thành những nhóm đối tác hai phần tử độc lập. Ghép từng bản sao của một phía với một bản sao phía còn lại.

Không chỉ kiểm tra tổng XOR của toàn mảng để kết luận có cách ghép theo mục tiêu. Tổng XOR đã làm mất thông tin tần suất cần thiết cho việc dùng mỗi vị trí đúng một lần.

## 6. Tiền tố XOR và việc loại phần chung

Cho mảng đánh số từ `1`. Đặt:

\[
P_0=0,
\qquad
P_i=a_1\oplus a_2\oplus\cdots\oplus a_i.
\]

XOR của đoạn đóng `[l,r]` là:

\[
a_l\oplus\cdots\oplus a_r=P_r\oplus P_{l-1}.
\]

Vì sao? Hai tiền tố cùng chứa `a_1,...,a_{l-1}`. Khi XOR hai tiền tố, mỗi giá trị của phần chung xuất hiện hai lần và triệt tiêu; chỉ còn các phần tử từ `l` đến `r`.

Không cần hai tiền tố có các giá trị số học gần nhau. XOR loại phần chung bằng triệt tiêu theo bit, không dùng phép trừ như tổng tiền tố.

### Cài đặt cơ bản

```cpp
std::vector<Mask> prefix(n + 1, 0);
for (int i = 1; i <= n; ++i) {
    prefix[i] = prefix[i - 1] ^ a[i];
}

Mask rangeXor = prefix[right] ^ prefix[left - 1];
```

Đoạn mã giả định `a` được đánh số từ `1` và truy vấn hợp lệ `1≤left≤right≤n`.

Tiền xử lý tốn `O(n)`, mỗi truy vấn XOR đoạn tốn `O(1)`, bộ nhớ tiền tố là `O(n)`.

### Một số đối chiếu nhanh

- Đoạn bắt đầu từ `1`: dùng `P_r^P_0`, tức `P_r`.
- Đoạn một phần tử: `P_i^P_{i-1}=a_i`.
- Đoạn có XOR bằng `0`: hai tiền tố ở hai đầu có cùng giá trị.

Với quy ước vị trí mảng từ `0` và đoạn nửa mở `[l,r)`, công thức tương ứng là `prefix[r]^prefix[l]`. Chọn một quy ước rồi dùng thống nhất.

## 7. Chuyển bài đoạn con thành bài ghép cặp tiền tố

Muốn đoạn `[l,r]` có XOR bằng `K`:

\[
P_r\oplus P_{l-1}=K.
\]

Suy ra:

\[
P_{l-1}=P_r\oplus K.
\]

Khi đang xử lý điểm cuối `r`, ta cần đếm các tiền tố **trước `r`** có giá trị `P_r^K`.

Như vậy:

- Đối tượng hiện tại là tiền tố `P_r`.
- Đối tác cần tìm là một tiền tố cũ.
- Mỗi chỉ số tiền tố cũ xác định một vị trí bắt đầu đoạn khác nhau.

Không phải đếm các phần tử mảng bằng `P_r^K`. Tần suất phải lưu giá trị **tiền tố**, vì phương trình xuất phát từ hai tiền tố.

Với `[1,1,1]` và `K=0`:

- Có `3` cặp phần tử bằng nhau nếu hỏi cặp chỉ số trong mảng.
- Chỉ có `2` đoạn con XOR bằng `0`: hai đoạn độ dài `2`.

Hai bài cùng dùng một kiểu bảng tần suất nhưng không có cùng đối tượng được đếm.

## 8. Bài toán mẫu: đếm đoạn con có XOR bằng K

Cho mảng gồm `n` số nguyên không âm và một số `K`. Đếm số đoạn con **liên tiếp, không rỗng** có XOR bằng `K`.

Giới hạn:

- `0 ≤ n ≤ 200000`.
- `a_i` và `K` là các giá trị không dấu 64 bit, từ `0` tới `2^64-1`.
- Mỗi đoạn được phân biệt bởi cặp chỉ số đầu và cuối.
- Mảng rỗng có `0` đoạn con không rỗng.

### Đầu vào

Dòng đầu chứa `n K`, tiếp theo là `n` phần tử mảng dưới dạng thập phân không âm.

### Đầu ra

In số đoạn con thỏa mãn.

### Ví dụ

```text
Input
5 6
4 2 2 6 4

Output
4
```

Bốn đoạn theo chỉ số từ `1` là:

- `[1,2]`: `4^2=6`.
- `[2,4]`: `2^2^6=6`.
- `[4,4]`: chỉ có số `6`.
- `[1,5]`: `4^2^2^6^4=6`.

## 9. Khởi tạo và thứ tự cập nhật tần suất

Duy trì:

- `current`: XOR của tiền tố hiện tại.
- `frequency[v]`: số tiền tố đã đi qua có giá trị `v`.
- `answer`: số đoạn hợp lệ đã được tính.

Khởi tạo:

```text
current = 0
frequency[0] = 1
answer = 0
```

`frequency[0]=1` biểu diễn tiền tố `P_0`, đứng trước phần tử đầu tiên. Nó cần thiết để đếm những đoạn bắt đầu từ vị trí `1`.

Đây không phải việc thêm một đoạn con rỗng vào đáp án. Chưa có điểm cuối nào được xử lý, nên `answer` vẫn bằng `0`.

Với mỗi phần tử `x`:

```text
current ^= x
answer += frequency[current XOR K]
tăng frequency[current]
```

### Vì sao tra trước, thêm sau?

Khi đếm các đoạn kết thúc tại `r`, bảng chỉ được chứa `P_0,...,P_{r-1}`.

Nếu thêm `P_r` trước khi tra, với `K=0`, chính tiền tố hiện tại có thể ghép với nó. Cặp chỉ số bằng nhau này tương ứng đoạn rỗng, không hợp lệ.

Ví dụ mảng `[0]`, `K=0` có đúng một đoạn. Nếu tăng tần suất tiền tố `0` từ `1` lên `2` trước khi tra, sẽ cộng `2` và đếm dư một đoạn rỗng.

Quy tắc đồng nhất là: **đếm các đối tác trước đó, rồi mới đăng ký đối tượng hiện tại cho các bước sau**.

### Vì sao khác khởi tạo của bài đếm cặp phần tử?

Bài cặp giá trị trong mảng bắt đầu với bảng rỗng vì chưa có phần tử nào. Bài đoạn con bắt đầu với một tiền tố `P_0=0` có thật trong mô hình.

Không sao chép dòng `frequency[0]=1` sang mọi bài đếm cặp XOR nếu bài đó không có đối tượng ban đầu tương ứng.

## 10. Lần theo ví dụ bằng bảng

Các tiền tố của `[4,2,2,6,4]` là:

\[
P_0=0,\ P_1=4,\ P_2=6,\ P_3=4,\ P_4=2,\ P_5=6.
\]

Ban đầu bảng có một tiền tố giá trị `0`.

| r | a[r] | P[r] | Đối tác cần tìm `P[r]^6` | Số tiền tố cũ phù hợp | answer sau khi cộng |
|---:|---:|---:|---:|---:|---:|
| 1 | 4 | 4 | 2 | 0 | 0 |
| 2 | 2 | 6 | 0 | 1 | 1 |
| 3 | 2 | 4 | 2 | 0 | 1 |
| 4 | 6 | 2 | 4 | 2 | 3 |
| 5 | 4 | 6 | 0 | 1 | 4 |

Tại `r=4`, có hai tiền tố cũ bằng `4`: `P_1` và `P_3`. Chúng tạo hai đoạn khác nhau là `[2,4]` và `[4,4]`.

Nếu chỉ lưu một cờ “đã thấy giá trị 4”, ta sẽ mất một đoạn. Đây là lý do bảng tần suất là phần thiết yếu, không thể thay bằng một tập hợp giá trị phân biệt.

## 11. Chương trình C++17 với cận thời gian xác định

Chương trình dùng `std::map` để có thao tác tìm và tăng tần suất theo cận `O(log n)` trong trường hợp xấu nhất.

```cpp
#include <cstdint>
#include <iostream>
#include <map>
using namespace std;

using Mask = uint64_t;

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n;
    Mask target;
    cin >> n >> target;

    map<Mask, long long> frequency;
    frequency[0] = 1;

    Mask current = 0;
    long long answer = 0;

    for (int i = 0; i < n; ++i) {
        Mask x;
        cin >> x;
        current ^= x;

        Mask wanted = current ^ target;
        auto it = frequency.find(wanted);
        if (it != frequency.end()) {
            answer += it->second;
        }

        ++frequency[current];
    }

    cout << answer << '\n';
    return 0;
}
```

Các giá trị XOR dùng `uint64_t`, vì đề cho cả miền không dấu 64 bit. Tần suất và đáp án dùng `long long`; chúng là số lượng, không phải mặt nạ.

Không cần lưu toàn bộ mảng hoặc toàn bộ dãy tiền tố. Chỉ cần tiền tố hiện tại và tần suất các tiền tố đã gặp.

### Giới hạn đáp án

Số đoạn con không rỗng tối đa là:

\[
\frac{n(n+1)}2.
\]

Với `n=200000`, giá trị này là `20000100000`, vượt kiểu `int` có dấu 32 bit nhưng nằm trong `long long`.

Mảng toàn số `0` và `K=0` đạt đúng cận này. Độ rộng của mỗi giá trị XOR không quyết định kiểu cần dùng cho số lượng đoạn.

### Độ phức tạp

Có tối đa `n+1` giá trị tiền tố phân biệt. Mỗi phần tử gây một lần tìm đối tác và một lần cập nhật bảng:

- Thời gian: `O(n log(n+1))`, cộng chi phí hằng số khởi tạo.
- Bộ nhớ: `O(n)`.

Đây là cận của chương trình dùng `map`, không phải một khẳng định thời gian đo được trên máy chấm cụ thể.

## 12. Nếu muốn dùng bảng băm

Có thể thay `map` bằng:

```cpp
#include <unordered_map>

std::unordered_map<Mask, long long> frequency;
frequency.max_load_factor(0.7f);
frequency.reserve(2 * static_cast<std::size_t>(n) + 1);
frequency[0] = 1;
```

Phần tra `find` và tăng tần suất giữ cùng ý nghĩa. Với chi phí bảng băm trung bình hằng số, tổng thời gian trung bình là `O(n)`.

Tuy nhiên:

- Chi phí xấu nhất của một thao tác bảng băm có thể tuyến tính theo kích thước bảng.
- Tổng thời gian xấu nhất không được bảo đảm là `O(n)` chỉ vì đã dùng `unordered_map`.
- `reserve` giúp giảm việc đổi kích thước bảng; nó không chứng minh mọi thao tác băm đều hằng số trong mọi trường hợp.

Dùng `find` cho giá trị cần tra còn tránh tạo thêm khóa không tồn tại. Dòng `frequency[wanted]` cũng trả `0` cho khóa mới theo cách khởi tạo giá trị của bảng, nhưng nó đồng thời làm thay đổi bảng.

Nếu miền XOR thật sự nhỏ và bị chặn trước, một mảng tần suất có thể phù hợp. Ví dụ các giá trị và mục tiêu đều chỉ dùng `B` bit thì các tiền tố cũng chỉ dùng `B` bit. Phải kiểm tra `2^B` có vừa bộ nhớ và mọi chỉ số tra có nằm trong miền đó không; không tạo một mảng theo toàn miền 64 bit.

## 13. Chứng minh thuật toán đếm đoạn con

### Bất biến trước khi xử lý a[r]

Bảng chứa đúng tần suất của các tiền tố:

\[
P_0,P_1,\ldots,P_{r-1}.
\]

Ban đầu, trước `r=1`, bảng chỉ chứa `P_0=0`, nên bất biến đúng.

### Tính đúng số đoạn kết thúc tại r

Sau khi cập nhật `current=P_r`, một đoạn không rỗng `[l,r]` thỏa yêu cầu khi và chỉ khi:

\[
P_{l-1}=P_r\oplus K.
\]

Mỗi chỉ số tiền tố cũ phù hợp tạo đúng một `l`, và mọi `l` hợp lệ đều tương ứng với một chỉ số tiền tố cũ trong bảng.

Vì bảng chứa đúng các tiền tố có chỉ số nhỏ hơn `r`, số đối tác tra được chính xác là số đoạn không rỗng kết thúc tại `r`.

### Duy trì bất biến

Sau khi cộng vào đáp án, thêm một lần xuất hiện của `P_r`. Bảng trở thành tần suất của `P_0,...,P_r`, đúng cho vòng kế tiếp.

### Không đếm trùng

Mỗi đoạn có một điểm cuối duy nhất. Nó chỉ được tính khi thuật toán xử lý điểm cuối đó. Vì thế tổng trên mọi `r` là đúng số đoạn cần tìm.

Trường hợp `n=0` không có vòng lặp nào, nên đáp án giữ bằng `0`, dù bảng vẫn có tiền tố ban đầu.

## 14. Trường hợp riêng K = 0

Điều kiện trở thành:

\[
P_r=P_{l-1}.
\]

Nếu một giá trị tiền tố xuất hiện `f` lần trong toàn bộ dãy `P_0,...,P_n`, chọn bất kỳ hai chỉ số khác nhau của nó, theo thứ tự tăng, sẽ tạo một đoạn XOR bằng `0`.

Số đoạn từ nhóm đó là:

\[
\binom f2=\frac{f(f-1)}2.
\]

Cộng trên mọi giá trị tiền tố cho một cách đối chiếu khác của đáp án khi `K=0`.

Ví dụ với `[0,0,0]`, bốn tiền tố `P_0,P_1,P_2,P_3` đều bằng `0`. Số đoạn là:

\[
\binom42=6.
\]

Trong khi đó, bài đếm cặp phần tử của ba số `0` chỉ có `\binom32=3` cặp. Tiền tố ban đầu làm hai bài khác nhau về đối tượng và số lượng.

Với `[1,1,1]`, dãy tiền tố là `0,1,0,1`. Có hai nhóm tần suất `2`, nên đáp án là `1+1=2`.

## 15. Những suy luận dễ sai khi dùng XOR

### Tổng XOR bằng 0 không chứng minh dữ liệu gồm các cặp bằng nhau

`1^2^3=0` là phản ví dụ. Triệt tiêu theo cặp là một cách tạo XOR bằng 0, không phải cách duy nhất.

### Không dùng XOR như phép cộng

Công thức đối tác của `x^y=K` là `x^K`, không phải `K-x`. Công thức XOR đoạn là `P[r]^P[l-1]`, không phải trừ hai tiền tố XOR.

### XOR không bảo toàn thứ tự số học

`0<1`, nhưng XOR cả hai với `1` cho `1>0`. Không dùng quan hệ tăng giảm của số học để tự suy ra một cách hai con trỏ cho điều kiện XOR.

### XOR bằng 0 không đồng nghĩa đoạn rỗng

Đoạn `[2,2]` có hai phần tử và XOR bằng `0`. Mảng toàn số `0` có rất nhiều đoạn không rỗng XOR bằng `0`.

Cần kiểm soát rỗng bằng chỉ số tiền tố trước–sau, không bằng giá trị XOR.

### Không sắp xếp mảng trước bài đoạn con

XOR toàn mảng không đổi khi hoán vị, nhưng các đoạn liên tiếp phụ thuộc thứ tự. Sắp xếp có thể thay đổi những tập phần tử nào nằm trong một đoạn.

Tính giao hoán dùng được bên trong XOR của một đoạn đã xác định; nó không cho phép thay đổi cấu trúc liên tiếp của toàn bài tùy ý.

### Không thay tần suất bằng một tập hợp

Nhiều tiền tố bằng nhau ở các vị trí khác nhau tạo những đoạn khác nhau. Phải giữ số lần xuất hiện.

### Không quên kiểu của dữ liệu và của đáp án

Mặt nạ có thể cần miền không dấu để chứa bit cao nhất; số đoạn có thể vượt 32 bit dù mỗi phần tử rất nhỏ. Hai nhu cầu này cần xét riêng.

### XOR không tự kiểm tra giả thiết số lần xuất hiện

Hàm tìm một hoặc hai phần tử lẻ dựa vào giả thiết của đề. Nếu không có giả thiết, cần một cách lưu và kiểm tra tần suất để trả lời về số lần xuất hiện thật sự.

## 16. Ca kiểm tra để tự đối chiếu

### Tìm phần tử lẻ

| Dữ liệu | Giả thiết | Đáp án |
|---|---|---|
| `[7,3,7,9,3]` | Một giá trị xuất hiện một lần, còn lại hai lần | 9 |
| `[5,5,0]` | Cùng dạng trên | 0 |
| `[1,2,1,3,2,5]` | Hai giá trị khác nhau xuất hiện một lần | 3 và 5 |
| `[0,4,7,4]` | Cùng dạng hai giá trị | 0 và 7 |

Dữ liệu `[1,2,3]` không thỏa hai dạng đầu vào trên. Nó hữu ích để bác bỏ suy luận “XOR bằng 0 thì mọi giá trị có cặp”, không dùng để đánh giá sai một hàm vốn đã được bảo đảm giả thiết.

### Đếm đoạn con

Mỗi hàng là một trường hợp độc lập.

| Mảng | K | Số đoạn | Mục đích |
|---|---:|---:|---|
| `[]` | 0 | 0 | Không tính đoạn rỗng |
| `[6]` | 6 | 1 | Đoạn bắt đầu từ phần tử đầu tiên |
| `[5]` | 0 | 0 | Không tự ghép tiền tố hiện tại |
| `[0]` | 0 | 1 | Kiểm tra tra trước, thêm sau |
| `[0,0,0]` | 0 | 6 | Nhiều tiền tố trùng nhau |
| `[1,1,1]` | 0 | 2 | Phân biệt cặp phần tử với cặp tiền tố |
| `[1,2,3]` | 0 | 1 | XOR bằng 0 không chỉ do cặp bằng nhau |
| `[2,2,2]` | 2 | 4 | Các đoạn độ dài lẻ |
| `[0,0]` | 1 | 0 | Không có đoạn phù hợp |
| `[4,2,2,6,4]` | 6 | 4 | Ví dụ đầy đủ |
| `[1099511627776,0,1099511627776]` | 0 | 2 | Giá trị có bit vượt vị trí 31 |

Ở hàng cuối, `1099511627776=2^40`. Hai đoạn XOR bằng 0 là đoạn một phần tử `0` ở giữa và toàn mảng.

### Bộ đối chiếu bậc hai cho dữ liệu nhỏ

```cpp
long long bruteForce(const std::vector<Mask>& a, Mask target) {
    long long answer = 0;
    int n = static_cast<int>(a.size());

    for (int left = 0; left < n; ++left) {
        Mask value = 0;
        for (int right = left; right < n; ++right) {
            value ^= a[right];
            if (value == target) {
                ++answer;
            }
        }
    }
    return answer;
}
```

Giữ XOR tăng dần khi mở rộng `right` làm tổng chi phí là `O(n²)`, không cần tính lại XOR của mỗi đoạn từ đầu.

Khi tự luyện, có thể liệt kê hoặc sinh nhiều mảng nhỏ trên tập giá trị `{0,1,2,3}`, rồi so sánh với chương trình tần suất. Các giá trị nhỏ tạo nhiều tiền tố trùng, giúp phát hiện lỗi khởi tạo và cập nhật.

Các bảng và hàm đối chiếu mô tả cách kiểm tra bằng lập luận và tự chạy khi thực hành. Bài không khẳng định đã chạy mã, đo thời gian hoặc nhận một kết quả AC từ hệ thống chấm.

## 17. Tính chất giúp kiểm tra thêm

### Khôi phục phần tử từ hai tiền tố liên tiếp

Với mọi `i≥1`:

\[
P_i\oplus P_{i-1}=a_i.
\]

Nếu tính chất này sai trong bản kiểm tra, cách xây tiền tố hoặc quy ước chỉ số đang có vấn đề.

### Mảng toàn 0 có đáp án biết trước

- Nếu `K=0`, mọi đoạn không rỗng đều hợp lệ: `n(n+1)/2`.
- Nếu `K≠0`, không có đoạn hợp lệ.

Hai trường hợp kiểm tra cùng cấu trúc tiền tố trùng nhưng khác yêu cầu đối tác.

### Đảo ngược mảng giữ số đoạn cho từng K

Mỗi đoạn của mảng gốc tương ứng với một đoạn đảo thứ tự trong mảng đảo ngược. XOR các phần tử của đoạn không đổi nhờ tính giao hoán và kết hợp.

Do đó số đoạn XOR bằng cùng `K` phải giữ nguyên khi đảo ngược toàn mảng. Đây là một phép biến đổi đặc biệt có ánh xạ giữa các đoạn; không suy ra mọi hoán vị đều giữ số đoạn.

### Tổng XOR không mô tả đủ các đoạn

Hai mảng có cùng tổng XOR vẫn có thể có số đoạn hợp lệ khác nhau. Tổng toàn mảng chỉ là một giá trị, còn bài đếm phụ thuộc các tiền tố và tần suất của chúng.

Ví dụ `[0]` và `[0,0]` đều có XOR toàn mảng bằng `0`, nhưng số đoạn XOR bằng `0` lần lượt là `1` và `3`.

## 18. Câu hỏi tự kiểm tra

### Câu 1: Vì sao mọi cặp giá trị bằng nhau bị triệt tiêu dù không nằm cạnh nhau?

**Gợi ý giải:** XOR có tính giao hoán và kết hợp, nên có thể nhóm hai lần xuất hiện bằng nhau rồi dùng `x^x=0` mà không thay đổi kết quả.

### Câu 2: Nếu XOR toàn mảng bằng 0, có chắc không có phần tử lẻ không?

**Gợi ý giải:** Không. `[1,2,3]` có XOR bằng 0 nhưng cả ba giá trị đều xuất hiện một lần. Trong bài một phần tử lẻ, đáp án còn có thể chính là `0`, như `[5,5,0]`.

### Câu 3: Trong bài hai phần tử lẻ, tại sao dùng một bit 1 của a^b để chia nhóm?

**Gợi ý giải:** Bit 1 đó chứng minh `a` và `b` khác nhau tại vị trí ấy, nên chúng vào hai nhóm khác nhau. Các cặp bằng nhau vẫn vào cùng nhóm và triệt tiêu.

### Câu 4: Vì sao tiền tố XOR bắt đầu bằng P[0] = 0?

**Gợi ý giải:** Đó là XOR của tiền tố chưa có phần tử. Nó giúp công thức đoạn áp dụng cho cả đoạn bắt đầu từ vị trí 1 và cung cấp đối tác ban đầu khi đếm đoạn con.

### Câu 5: Với P[r]^P[l-1] = K, đối tác cần tìm của P[r] là gì?

**Gợi ý giải:** Là `P[r]^K`, vì XOR thêm `P[r]` vào hai vế sẽ triệt tiêu nó ở phía trái. Không phải `K-P[r]`.

### Câu 6: Tại sao chỉ lưu các tiền tố trước r khi đếm đoạn kết thúc tại r?

**Gợi ý giải:** Cần chỉ số `l-1<r` để đoạn không rỗng. Thêm tiền tố hiện tại trước khi tra có thể tự ghép nó với chính nó khi `K=0` và đếm dư đoạn rỗng.

### Câu 7: Có thể dùng set thay map tần suất không?

**Gợi ý giải:** Không nếu cần đếm mọi đoạn. Các tiền tố cùng giá trị nhưng khác vị trí tạo nhiều điểm bắt đầu khác nhau. `set` chỉ giữ sự tồn tại nên làm mất số đối tác.

### Câu 8: Tại sao lời giải dùng unordered_map không tự có cận xấu nhất O(n)?

**Gợi ý giải:** Thao tác bảng băm có chi phí trung bình hằng số theo giả thiết phù hợp, nhưng có thể tuyến tính trong trường hợp xấu. Cần nêu đúng loại cận; `reserve` không loại bỏ mọi trường hợp va chạm xấu.