# Đánh giá hiệu quả của bitset và tiền xử lý trong DP

Một bảng DP có nhiều trạng thái đúng/sai có thể được nén thành các bit, rồi cập nhật nhiều trạng thái bằng các phép toán trên từ máy. Một công thức chuyển cũng có thể nhanh hơn nếu chuẩn bị trước tổng đoạn, quan hệ tương thích hoặc bảng chuyển được dùng lặp lại.

Tuy nhiên, ít bộ nhớ hơn chưa chắc làm chương trình đủ nhanh. Bitset vẫn phải xử lý nhiều từ máy khi số bit tăng; tiền xử lý có chi phí thời gian, bộ nhớ và chỉ có ích nếu nó thay được một phần việc đủ lớn. Muốn đánh giá, cần viết chi phí trước và sau tối ưu theo đúng miền trạng thái, số lần dùng và yêu cầu đầu ra.

Bài này dùng tổng tập con làm ví dụ chính cho bitset, sau đó phân tích các bước giảm miền tổng và những kiểu tiền xử lý phổ biến trong DP. Các chương trình minh họa dùng C++17. Các số lượng thao tác và kết quả nhỏ là giá trị đối chiếu từ mô hình, không phải báo cáo đo thời gian hoặc kết quả nộp lên hệ thống chấm.

## 1. Tách ba cách tối ưu khác nhau

| Cách thay đổi | Phần được giảm | Ví dụ |
|---|---|---|
| Nén cách biểu diễn | Bộ nhớ mỗi trạng thái, có thể thêm lợi ích truy cập | Lưu một cờ bằng một bit thay vì một byte |
| Xử lý song song theo bit | Số thao tác từ máy để cập nhật nhiều cờ | Dịch và OR một bitset cho DP tổng tập con |
| Tiền xử lý hoặc giảm miền | Công việc lặp trong chuyển hoặc số trạng thái phải xét | Tổng tiền tố; chia giá trị theo gcd; bảng chuyển automaton |

Ba cách có thể kết hợp nhưng không đồng nghĩa.

Nếu thay mảng char bằng một cấu trúc nén bit rồi vẫn cập nhật từng bit bằng hai vòng lặp cũ, có thể giảm bộ nhớ mà chưa giảm bậc số lần cập nhật logic. Ngược lại, dùng phép dịch cả bitset thay một vòng tổng cho phép tận dụng các phép toán từ máy trên nhiều trạng thái cùng lúc.

Tiền xử lý một bảng chi phí lớn có thể làm chuyển nhanh hơn nhưng tăng bộ nhớ mạnh. Một tối ưu cần được đánh giá trên **toàn bộ chương trình**, không chỉ dòng lệnh được rút gọn.

## 2. Bài toán nền: tổng tập con 0/1

Cho n số nguyên không âm `a[0], ..., a[n - 1]`. Mỗi vị trí được chọn tối đa một lần. Hỏi có tập con chỉ số nào có tổng đúng S không. Tập rỗng được phép, nên tổng 0 luôn đạt được.

Mô hình hai chiều:

```text
possible[i][s] = có thể chọn từ i phần tử đầu để tạo đúng tổng s hay không.
possible[0][0] = true
possible[0][s] = false với s > 0.
```

Với phần tử mới có giá trị x:

```text
possible[i + 1][s]
= possible[i][s]
  OR possible[i][s - x] nếu s >= x.
```

Hai lựa chọn là bỏ hoặc lấy vị trí hiện tại. Với không âm, các tổng lớn hơn S không thể quay về S nhờ những phần tử còn lại, nên có thể chỉ giữ các tổng từ 0 đến S.

### 2.1. Bản một chiều thông thường

```cpp
vector<char> possible(S + 1, false);
possible[0] = true;

for (int x : a) {
    if (x > S) continue;
    for (int s = S; s >= x; --s) {
        possible[s] = possible[s] || possible[s - x];
    }
}
```

Đoạn mã giả định các biến a, S đã có và mọi x không âm. Biến s có dấu để vòng lặp dừng đúng khi x bằng 0.

Với x dương, duyệt giảm bảo đảm nguồn `possible[s - x]` chưa dùng phần tử hiện tại. Duyệt tăng có thể dùng lại một vị trí nhiều lần, đổi bài 0/1 thành kiểu dùng không giới hạn.

Thời gian trường hợp xấu nhất là `O(n(S + 1))`, thường viết O(nS) khi S dương. Bộ nhớ bảng là O(S). Mỗi ô char thường dùng một byte trong các môi trường thi phổ biến; kích thước cụ thể còn phụ thuộc biểu diễn đã chọn.

## 3. Một bit cho mỗi tổng

Dùng bit B[s] để biểu diễn khả năng tạo tổng s:

```text
B[s] = 1 nếu tổng s đạt được, ngược lại bằng 0.
```

Khi thêm phần tử x, phép dịch trái tạo:

```text
(B << x)[s] = B[s - x] nếu s >= x,
              0 nếu s < x.
```

Vì vậy cả hàng DP được cập nhật bằng:

```cpp
B |= B << x;
```

- B cũ biểu diễn không chọn x.
- B cũ dịch trái x biểu diễn có chọn x một lần.
- OR gộp khả năng của hai nhóm.

Đây là cùng công thức hai chiều, nhưng các cờ được xử lý theo từng khối bit thay vì từng tổng riêng lẻ.

### 3.1. Ví dụ nhìn theo tập tổng

Ban đầu chỉ có tổng 0:

```text
Tập tổng đạt được: {0}
```

Xử lý các phần tử 3, 5, 3:

| Phần tử mới | Các tổng tạo từ hàng cũ khi chọn phần tử | Tổng đạt được sau OR |
|---:|---|---|
| 3 | `{3}` | `{0, 3}` |
| 5 | `{5, 8}` | `{0, 3, 5, 8}` |
| 3 | `{3, 6, 8, 11}` | `{0, 3, 5, 6, 8, 11}` |

Hai vị trí có giá trị 3 đều cần được xử lý. Nếu loại trùng chúng thành một số 3, tổng 6 sẽ bị mất.

### 3.2. Vì sao không dùng lại cùng một phần tử?

Trong biểu thức với `std::bitset`, `B << x` tạo một giá trị mới từ B trước khi OR cập nhật B. Những bit vừa bật trong phép OR không quay lại làm nguồn cho chính phép dịch ấy.

Mỗi lần xử lý x chỉ thêm x vào các tổng đã đạt trước đó. Đó là hàng cũ trong công thức DP, nên số lần dùng vị trí hiện tại vẫn tối đa một.

Nếu tự hiện thực dịch và OR trên mảng từ máy tại chỗ, phải giữ tính chất đọc hàng cũ tương đương. Cập nhật các từ theo chiều sai có thể làm một phần tử được dùng lặp, dù mã nhìn giống phép dịch và OR.

### 3.3. Phần tử 0 và khả thi

Khi x bằng 0:

```text
B OR (B << 0) = B OR B = B.
```

Điều đó đúng cho câu hỏi khả thi: chọn thêm một vị trí giá trị 0 không tạo tổng mới. Nhưng số tập chỉ số có thể tăng gấp đôi. Bitset khả thi cố ý bỏ thông tin số lượng, nên không dùng biểu thức OR này để đếm mọi tập con.

## 4. C++17 với std::bitset có độ rộng cố định

### 4.1. Quy định đầu vào

Đầu vào gồm n, S, sau đó n giá trị:

```text
0 <= n <= 2000
0 <= S <= 200000
0 <= a[i] <= 10^9.
```

In YES nếu có tập con tổng đúng S, ngược lại in NO. Chương trình chỉ cần quyết định, không đếm và không in bộ chỉ số.

### 4.2. Chương trình

```cpp
#include <bitset>
#include <iostream>
using namespace std;

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n, target;
    cin >> n >> target;

    constexpr int MAX_TARGET = 200000;
    bitset<MAX_TARGET + 1> reachable;
    reachable.set(0);

    for (int i = 0; i < n; ++i) {
        int value;
        cin >> value;
        if (value > target) continue;
        reachable |= reachable << static_cast<size_t>(value);
    }

    cout << (reachable.test(target) ? "YES" : "NO") << '\n';
}
```

Bảng được khởi tạo toàn 0 trước khi đặt bit 0. Tiền điều kiện của target bảo đảm `test(target)` nằm trong độ rộng cấp phát.

Mọi phần tử lớn hơn target có thể bỏ trong bài không âm: bất kỳ tập có chứa nó đều vượt target. Phép bỏ này không đúng nguyên trạng nếu được phép có số âm để bù lại.

### 4.3. Ví dụ và cơ sở

Đầu vào:

```text
3 6
3 5 3
```

Đầu ra cần có là YES, chọn hai vị trí có giá trị 3. Với cùng dãy và đích 7, đáp án NO.

Nếu n bằng 0 và S bằng 0, đáp án YES nhờ tập rỗng. Nếu n bằng 0 và S dương, đáp án NO. Nếu mọi phần tử bằng 0, chỉ tổng 0 có thể đạt.

### 4.4. Độ rộng cấp phát không bằng target chạy thực tế

`std::bitset<N>` có N là hằng số tại thời điểm biên dịch. Trong chương trình, N luôn là 200001 dù một đầu vào chỉ hỏi target bằng 100.

Các phép dịch và OR thường được hiện thực bằng cách xử lý nhiều từ máy của **độ rộng cấp phát**. Không tự kết luận chi phí mỗi phần tử giảm theo target nhỏ nếu mã vẫn dùng cùng một bitset rộng cố định.

Một thư viện có thể có các tối ưu hiện thực, nhưng không nên dựa vào khả năng trình biên dịch tự nhận ra toàn bộ những bit không cần thiết. Muốn cận tài nguyên phản ánh một miền chạy nhỏ hơn, có thể dùng cấu trúc bit động hoặc một cách tổ chức khác phù hợp.
## 5. Phân tích theo số từ máy, không chỉ số dòng mã

Gọi B là số bit thực sự được cấu trúc xử lý và w là số bit trong một từ máy dùng để đóng gói. Cần khoảng:

```text
Q = ceil(B / w)
```

từ để lưu trạng thái. Trong một hiện thực đóng gói thông thường, dịch và OR cả bitset có thời gian O(Q), không phải O(1) khi B tăng theo đầu vào.

Nếu xử lý m phần tử được giữ lại:

```text
DP từng tổng: khoảng O(mB) cập nhật cờ trong trường hợp xấu nhất.
DP theo từ máy: O(m * ceil(B / w)) thao tác khối.
Bộ nhớ các bit: O(ceil(B / w)) từ máy.
```

Các cận theo từ máy là mô hình của phép xử lý đóng gói, không phải một bảo đảm rằng thư viện chuẩn dùng một chỉ thị CPU hoặc cùng một bố trí bộ nhớ trên mọi máy. `std::bitset` không hứa một mức tăng tốc cố định, cũng không tự bảo đảm dùng SIMD.

### 5.1. Một phép ước lượng có thể kiểm tra

Với B bằng 200001 và từ 64 bit:

```text
Q = ceil(200001 / 64) = 3126.
```

Với 2000 phần tử:

```text
2000 * 200001 = 400002000 lượt cập nhật cờ theo miền đầy đủ.
2000 * 3126   =   6252000 lượt xử lý từ trong một lượt quét mỗi phần tử.
```

Một lượt xử lý từ có thể cần nhiều phép dịch, OR, đọc và ghi. Cách dùng `std::bitset` còn có thể tạo kết quả dịch trung gian và thêm một lượt OR. Vì vậy hai con số không phải số lệnh máy chính xác, và không chứng minh chương trình nhanh hơn đúng 64 lần.

Chúng vẫn giúp đánh giá vì sao tận dụng thao tác trên nhiều bit có thể thay đổi tính khả thi của một DP dày.

### 5.2. Bộ nhớ và giá trị tạm

200001 bit có lượng thông tin khoảng 25 nghìn byte. Một mảng 200001 ô một byte dùng khoảng 200 nghìn byte cho dữ liệu. Thực tế một bitset có thể làm tròn theo từ và có phần phụ thuộc hiện thực; dùng `sizeof` hoặc xem cấu trúc cụ thể khi cần biết lượng cấp phát chính xác.

Biểu thức `B << x` tạo một giá trị bitset mới về mặt ngữ nghĩa. Trình biên dịch có thể tối ưu một số bản sao, nhưng khi ước lượng bộ nhớ đỉnh cần xét dữ liệu tạm và các bảng cùng tồn tại. Không mặc định chỉ có đúng một bản B trong mọi cách biên dịch.

Nếu một lời giải giữ bảng bitset cho mọi tiền tố để truy vết, lượng bộ nhớ có thể trở thành O(nB) bit. Lợi ích nén mỗi ô vẫn có, nhưng không còn là bộ nhớ một hàng.

### 5.3. Không phải mọi trạng thái boolean đều có một phép dịch tương đương

Tổng tập con có các chuyển tịnh tiến đồng loạt: mỗi tổng s cũ tạo tổng s + x. Đây là lý do một phép dịch mô tả đúng cả hàng.

Nếu tập nguồn của mỗi trạng thái thay đổi tùy thuộc nhiều chỉ số, hoặc chuyển cần tính một giá trị min/max riêng, một phép dịch và OR chưa đủ. Trước khi đổi bảng boolean thành bitset, phải viết được quan hệ giữa các bit của hàng cũ và hàng mới.

`vector<bool>` có thể nén các cờ, nhưng việc cập nhật từng phần tử qua hai vòng lặp không tự mang lại cùng cơ chế dịch cả bảng như `std::bitset`.

## 6. Tiền xử lý để giảm miền tổng

Trước khi cập nhật bitset, có thể dùng những tính chất của bài tổng tập con không âm để giảm công việc.

### 6.1. Loại phần tử không thể tham gia

Với một đích S cố định và mọi giá trị không âm:

- Giá trị lớn hơn S không thể thuộc một tập đạt S.
- Giá trị 0 không thay đổi khả thi, nên có thể bỏ nếu chỉ hỏi YES/NO.
- Các giá trị dương bằng nhau ở những vị trí khác nhau vẫn phải được giữ đúng số lượng hoặc được gộp bằng một mô hình số lượng tương đương.

Với bài đếm, bỏ số 0 làm mất các lựa chọn tập chỉ số. Với số âm, bỏ giá trị lớn hơn S có thể mất lời giải được bù bằng số âm. Tiền xử lý cần bám đúng phạm vi bài toán, không chỉ dựa vào kích thước số.

### 6.2. Cận tổng

Sau khi bỏ các giá trị không thể dùng, gọi T là tổng các giá trị dương còn lại. Nếu T nhỏ hơn S thì trả NO ngay.

Nếu chỉ muốn tính mọi tổng đạt được tới một cận truy vấn U, miền có thể giới hạn bởi `min(U, T)`. Không cấp phát tới một giới hạn đề bài rất lớn nếu dữ liệu của bộ hiện tại chỉ có tổng nhỏ.

T vẫn cần một kiểu đủ rộng. Với 2000 phần tử, mỗi giá trị không quá `10^9`, tổng có thể tới `2 * 10^12`, vượt int 32 bit có dấu.

### 6.3. Chia theo ước chung lớn nhất

Gọi g là gcd của các giá trị dương còn lại. Mọi tổng của chúng đều là bội của g. Nếu S không chia hết cho g thì không có lời giải.

Nếu chia hết, thay:

```text
S' = S / g
a'[i] = a[i] / g.
```

Có một tương ứng giữ nguyên bộ chỉ số: một tập đạt S trước phép chia khi và chỉ khi chính tập ấy đạt S' sau phép chia. Vì vậy khả thi không đổi, còn độ rộng miền tổng có thể giảm khoảng g lần.

Ví dụ `[600, 1000, 600]`, S bằng 1200, g bằng 200. Bài trở thành `[3, 5, 3]`, S' bằng 6. Tổng 6 đạt bằng hai vị trí có giá trị 3.

Nếu không còn giá trị dương, g bằng 0 theo cách khởi tạo thường dùng. Không chia cho g. Khi đó chỉ tổng 0 đạt được. Có thể xử lý S bằng 0 trước, rồi với S dương kết luận NO.

### 6.4. Giảm miền trên giấy phải đi cùng cách cấp phát

Nếu vẫn dùng `bitset<200001>`, phép chia gcd giúp giảm giá trị dịch và có thể phát hiện sớm một số ca, nhưng cấu trúc vẫn rộng 200001 bit. Không được ghi bộ nhớ hoặc chi phí quét toàn bitset giảm theo S' nếu mã không thay độ rộng xử lý.

Dùng mảng từ máy có độ dài theo S' cho phép cận tài nguyên phản ánh miền đã giảm. Đây là lý do cần nối phân tích tiền xử lý với hiện thực, thay vì chỉ nói “đã chia gcd nên chạy nhanh hơn g lần”.

## 7. Dịch và OR trên mảng từ 64 bit

Một cấu trúc động đơn giản lưu:

```text
words[t] chứa các bit tổng từ 64*t đến 64*t + 63.
```

Với phần tử x, đặt:

```text
whole = x / 64
part  = x % 64.
```

Để tạo từ đích d của bảng dịch trái:

- Lấy phần chính từ từ nguồn `d - whole`, dịch trái part.
- Nếu part khác 0, lấy phần tràn từ từ nguồn ngay trước nó, dịch phải `64 - part`.
- Các từ nguồn có chỉ số âm đóng góp 0.

Duyệt d giảm dần khi OR tại chỗ. Nguồn ở từ nhỏ hơn chưa bị sửa; nếu whole bằng 0, phần chính đọc chính từ hiện tại trước phép ghi, phần tràn đọc từ thấp hơn chưa sửa.

### 7.1. Nhánh part bằng 0 là bắt buộc

Nếu part bằng 0, không cần phần tràn. Không thực hiện:

```cpp
words[source - 1] >> 64
```

Dịch đúng bằng độ rộng của số nguyên là không hợp lệ. Phải tách điều kiện `part != 0` trước khi tính phép dịch phải.

Phép dịch một `std::bitset<N>` có lượng dịch lớn lại có quy tắc riêng của lớp, có thể tạo toàn 0 khi dịch ít nhất N. Không chuyển quy tắc ấy sang toán tử dịch của một số nguyên máy. Cùng ký hiệu `<<` không bảo đảm cùng điều kiện miền trong hai kiểu dữ liệu khác nhau.

### 7.2. Giới hạn từ cuối

Từ cuối có thể chứa những bit ngoài tổng S. Có thể xóa chúng bằng mặt nạ giữ đúng `S % 64 + 1` bit thấp. Số bit cần giữ nằm trong `1..64`.

Nếu bằng 64, giữ nguyên từ cuối. Nếu nhỏ hơn 64, mặt nạ là `(uint64_t{1} << used) - 1`. Không dịch 64 để tạo mặt nạ toàn 1.

Dù các bit cao dư không thể quay xuống khi chỉ dịch trái, giới hạn chúng giúp biểu diễn giữ đúng bất biến và tránh ảnh hưởng các thao tác bổ sung về sau.

## 8. C++17: lọc dữ liệu, chia gcd và bitset động

Chương trình dùng cùng miền đầu vào với mục 4. Tiền xử lý chỉ phục vụ quyết định tổng tập con không âm. Mảng từ máy được cấp phát theo target sau phép chia gcd.

```cpp
#include <cstdint>
#include <iostream>
#include <numeric>
#include <vector>
using namespace std;

bool reachableSum(const vector<int> &values, int target) {
    int wordCount = target / 64 + 1;
    vector<uint64_t> words(wordCount, 0);
    words[0] = 1;

    for (int value : values) {
        if (value == 0 || value > target) continue;
        int whole = value / 64;
        int part = value % 64;

        for (int dest = wordCount - 1; dest >= whole; --dest) {
            int source = dest - whole;
            uint64_t moved = words[source] << part;
            if (part != 0 && source > 0) {
                moved |= words[source - 1] >> (64 - part);
            }
            words[dest] |= moved;
        }

        int used = target % 64 + 1;
        if (used < 64) {
            words.back() &= (uint64_t{1} << used) - 1;
        }
    }

    return ((words[target / 64] >> (target % 64)) & uint64_t{1}) != 0;
}

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n, target;
    cin >> n >> target;

    vector<int> values;
    long long total = 0;
    int common = 0;
    for (int i = 0; i < n; ++i) {
        int value;
        cin >> value;
        if (value > 0 && value <= target) {
            values.push_back(value);
            total += value;
            common = gcd(common, value);
        }
    }

    if (target == 0) {
        cout << "YES\n";
        return 0;
    }
    if (total < target || common == 0 || target % common != 0) {
        cout << "NO\n";
        return 0;
    }

    target /= common;
    for (int &value : values) value /= common;

    cout << (reachableSum(values, target) ? "YES" : "NO") << '\n';
}
```

Mọi lượng dịch trong hàm nằm trong `0..63`: part do lấy phần dư, nhánh phần tràn chỉ chạy khi part dương, còn kiểm tra kết quả dùng `target % 64`. Các chỉ số nguồn hợp lệ nhờ giới hạn dest và điều kiện source lớn hơn 0 cho từ trước.

Tính đúng của cập nhật theo từ đến từ việc nó hiện thực đúng hàng cũ dịch trái, sau đó OR với hàng cũ. Duyệt từ cao xuống thấp giữ nguồn chưa bị thay đổi. Các bước lọc và chia gcd giữ nguyên tồn tại tập con theo những chứng minh ở trên.

Nếu còn m giá trị sau lọc và đích sau chia là S', phần DP tốn `O(m * ceil((S' + 1)/64))` bước xử lý từ trong trường hợp xấu nhất. Bộ nhớ từ là `O(ceil((S' + 1)/64))`, cộng O(m) cho các giá trị đã giữ.

Tiền xử lý phải đọc n giá trị và tính gcd. Theo một cận thông dụng của thuật toán Euclid, có thể tính phần gcd trong `O(n log A)` với A là cận giá trị đầu vào. Các trường hợp bị loại trước DP có thể tiết kiệm toàn bộ phần xử lý bit.
## 9. Nhiều phần tử bằng nhau: giữ đúng số lượng

Không loại trùng các phần tử của bài tổng tập con 0/1. Tuy nhiên, nếu một giá trị dương x xuất hiện c lần, có thể gộp chúng thành một loại có số lượng hữu hạn, vì bài chỉ hỏi tồn tại tổng chứ không phân biệt số cách chọn vị trí.

Với đích S, không cần nhiều hơn `floor(S / x)` bản sao, nên thay c bằng min của hai số. Chỉ áp dụng sau khi xử lý riêng x bằng 0.

### 9.1. Chia số lượng thành các nhóm

Một cách xử lý loại có c bản sao là chia c thành các nhóm kích thước 1, 2, 4, ... và phần còn lại. Mỗi nhóm t được xem như một đồ vật 0/1 có giá trị t*x.

Ví dụ c bằng 13 có thể chia thành:

```text
1, 2, 4, 6.
```

Các tập con nhóm có thể tạo mọi số lượng từ 0 đến 13. Ba nhóm đầu tạo được 0 đến 7; nhóm 6 ghép vào tạo thêm 6 đến 13, không có khoảng trống.

Tổng kích thước nhóm bằng c, nên không tập con nhóm nào dùng quá c bản sao. Mỗi số lượng hợp lệ có ít nhất một cách biểu diễn bằng nhóm, đủ cho quyết định khả thi.

Có O(log(c + 1)) nhóm, nên nếu dữ liệu có rất nhiều giá trị lặp, số lần dịch bitset có thể giảm đáng kể so với xử lý từng bản sao. Cần cộng chi phí gom tần suất và tạo nhóm.

### 9.2. Biểu diễn nhóm không giữ số cách

Trong ví dụ nhóm `1, 2, 4, 6`, số lượng 6 có thể được biểu diễn bằng nhóm 6 hoặc bằng nhóm 2 và 4. Hai biểu diễn ấy chỉ là cùng một số lượng sử dụng.

Nếu chỉ hỏi có thể tạo tổng không, việc có nhiều biểu diễn vẫn cho cùng bit true. Nếu đếm số tập chỉ số, mỗi số lượng t còn có `C(c, t)` cách chọn trong các vị trí ban đầu, trong khi các nhóm không mang thông tin ấy.

Do đó cách chia nhóm này là một phép giảm bài toán khả thi, không tự bảo toàn số phương án. Không đổi OR sang phép cộng rồi dùng nguyên các nhóm để đếm tập con gốc.

### 9.3. Gom nhóm có luôn tốt hơn không?

Nếu gần như mọi giá trị chỉ xuất hiện một lần, gom nhóm có thể chỉ thêm chi phí bảng tần suất hoặc sắp xếp. Nếu miền giá trị lớn, không nên cấp phát một mảng tần suất tới giá trị tối đa chỉ để gom một số ít phần tử.

Có thể dùng sắp xếp, bảng ánh xạ hoặc bỏ qua bước này tùy giới hạn. Cần ước lượng số nhóm sau gom, không chỉ ghi “có tiền xử lý nên nhanh hơn”.

## 10. Tiền xử lý chi phí chuyển: đánh giá phần việc được thay

Một mô hình để so sánh:

```text
T = tổng số lần cần một loại thông tin trong các chuyển DP.
C = chi phí tính thông tin ấy trực tiếp mỗi lần.
P = chi phí tiền xử lý.
Q = chi phí một lần lấy thông tin sau tiền xử lý.

Trước: khoảng T*C.
Sau:  khoảng P + T*Q.
```

Lợi ích chỉ rõ khi P cộng T*Q nhỏ hơn đủ nhiều so với T*C và bộ nhớ thêm vẫn chấp nhận được. Cần cộng các phần việc DP khác không bị thay đổi.

### 10.1. Tổng tiền tố thay phép quét đoạn

Với dãy a và đoạn nửa mở `[l, r)`:

```text
prefix[0] = 0
prefix[i + 1] = prefix[i] + a[i]
sum(l, r) = prefix[r] - prefix[l].
```

Chuẩn bị O(n), mỗi tổng đoạn O(1), thay vì quét `r - l` phần tử mỗi lần.

Nếu một DP chia tiền tố thành g đoạn thử mọi điểm cắt:

```text
D[g][i] = min (D[g - 1][j] + cost(j, i)) trên j < i.
```

Và cost được tính từ tổng đoạn, có O(kn^2) lần xét nguồn khi tính đến k lớp. Nếu mỗi lần cost lại quét O(n), phần việc có thể tới O(kn^3). Tổng tiền tố có thể giảm phần này xuống O(kn^2), cộng O(n) chuẩn bị.

Nhưng trong một DP đoạn dạng:

```text
dp[l][r] = C(l, r) + min theo điểm chia.
```

Nếu C chỉ được tính một lần cho mỗi đoạn bằng quét O(n), phần tính C có O(n^3), trong khi phần thử mọi điểm chia cũng O(n^3). Đổi C sang O(1) giúp giảm công việc, nhưng tổng bậc thời gian vẫn O(n^3) nếu chưa thay phần thử điểm chia.

Phải đếm nơi và số lần C được tính trong mã thật. Không gán cùng một mức giảm bậc cho mọi bài dùng tổng tiền tố.

### 10.2. Bảng chi phí cho mọi đoạn

Có bài cost(l, r) không phải chỉ một tổng, nhưng có thể chuẩn bị toàn bộ trong O(n^2) bằng cách mở rộng r từ mỗi l hoặc dùng một công thức phụ thuộc đoạn ngắn hơn.

Khi đó truy vấn cost là O(1), nhưng bảng cần O(n^2) ô. Nếu DP vốn chỉ cần hai hàng O(n) bộ nhớ, bước tiền xử lý có thể trở thành phần bộ nhớ chính.

Nếu mỗi chi phí chỉ được dùng một lần và có thể tính tăng dần trong lúc DP, lưu toàn bảng chưa chắc có lợi. Ngược lại, khi cùng cost được dùng qua nhiều lớp g, bảng có thể chia sẻ công việc đáng kể.

Cần xác định thông tin chi phí phụ thuộc những tham số nào. Nếu nó còn phụ thuộc g hoặc một trạng thái khác, không thể chuẩn bị một bảng chỉ theo l, r rồi dùng như thể mọi lớp có cùng cost.

### 10.3. Không dùng tổng tiền tố cho phép toán không hỗ trợ trừ

Tổng có thể lấy bằng hiệu hai tiền tố. Min của một đoạn không thể nói chung lấy bằng cách “trừ hai min tiền tố”. Hai đoạn khác nhau có thể có cùng min tiền tố nhưng min đoạn cần hỏi khác nhau.

Nếu chuyển cần min/max trên đoạn, phải dùng cấu trúc hoặc tính chất phù hợp: chẳng hạn deque khi cửa sổ trượt đúng điều kiện, cây đoạn, bảng truy vấn tĩnh hoặc một cách khác. Tên “tiền xử lý” chưa xác định cách trả lời được mọi truy vấn.

## 11. Chuẩn bị quan hệ và bảng chuyển

### 11.1. Chuyển automaton được dùng qua nhiều lớp

Giả sử DP chuỗi có trạng thái automaton q và thử mỗi ký tự c tại mỗi vị trí. Thay vì thực hiện lại phép tìm hậu tố phù hợp cho từng cặp ở từng lớp, có thể chuẩn bị:

```text
go[q][c] = trạng thái sau khi thêm c.
```

Sau đó mỗi chuyển lấy go trong O(1). Với mẫu đơn dài m và bảng chữ cái A ký tự, có thể xây bảng chuyển KMP trong O(mA), rồi DP theo n vị trí có phần chuyển O(nmA).

Không lấy trực tiếp lập luận khấu hao của KMP khi quét **một chuỗi** để kết luận mọi phép lùi trong **tất cả các nhánh DP** đều có tổng tuyến tính. DP xét nhiều trạng thái và nhiều ký tự ở mỗi lớp, nên việc chia sẻ cùng một bảng chuyển giúp có cận rõ ràng.

Bộ nhớ O(mA) có thể hợp lý với bảng chữ cái nhỏ. Với bảng chữ cái rất lớn hoặc chuyển thưa, cấp phát dày mọi cặp có thể không phù hợp; khi đó phải chọn cấu trúc và phân tích tra cứu tương ứng.

### 11.2. Quan hệ tương thích giữa các trạng thái

Một DP theo hàng của lưới có thể dùng các mặt nạ hợp lệ cho mỗi hàng. Có thể chuẩn bị danh sách các mặt nạ hàng trước tương thích với từng mặt nạ hàng hiện tại, thay vì kiểm tra lại quan hệ ở mọi hàng.

Nếu có K trạng thái hàng, thử mọi cặp để chuẩn bị cần O(K^2) phép kiểm tra theo mô hình mỗi kiểm tra hằng số. Gọi E là số cặp hợp lệ. DP có H hàng, duyệt danh sách tương thích tốn khoảng O(HE), cộng chi phí chuẩn bị.

Nếu E gần K^2 và kiểm tra ban đầu chỉ là một phép AND, lưu danh sách có thể tiết kiệm ít thời gian nhưng tốn nhiều bộ nhớ. Nếu E rất nhỏ và H lớn, tránh lặp các cặp sai có thể có lợi rõ ràng.

Có thể lưu các tập tương thích bằng bitset để tính giao nhiều cờ khi mục tiêu là khả thi. Nhưng nếu chuyển cần cộng số cách hoặc tìm min của các giá trị khác nhau, một phép AND giữa hai bitset không tự thay toàn bộ phép tổng hợp số học ấy.

### 11.3. Chia sẻ tiền xử lý giữa nhiều truy vấn

Nếu nhiều câu hỏi dùng cùng dãy và chỉ thay tổng đích, tính một bảng tổng khả thi tới đích lớn nhất có thể trả mỗi truy vấn bằng một lần kiểm tra bit.

Chi phí chuẩn bị phải được tính một lần cho đúng dữ liệu chung. Nếu các truy vấn đồng thời đổi danh sách phần tử, bảng khả thi cũ không còn đại diện đúng bài toán mới.

Trong DP tổng tập con, OR làm mất thông tin phần tử nào tạo một bit. Khi xóa một phần tử, không thể chỉ xóa các tổng có dùng nó: một tổng có thể còn được tạo bởi một tập khác. Cập nhật động cần một thiết kế riêng, không phải thao tác ngược đơn giản của một lần OR.

## 12. Giới hạn về loại thông tin và miền dữ liệu

### 12.1. Khả thi, số cách và giá trị tối ưu khác nhau

Bitset với OR lưu một câu trả lời đúng/sai cho mỗi tổng. Nó không lưu số tập con, số đồ vật ít nhất hay lợi ích lớn nhất.

Ví dụ `[1, 1]`, tổng 1 có hai tập chỉ số tạo được. Một bit true chỉ cho biết có ít nhất một tập, không phân biệt một với hai.

Nếu thay OR bằng XOR trong công thức 0/1, ta có thể biểu diễn **tính chẵn lẻ** của số cách ở mỗi tổng theo mô-đun 2, vì hệ số được cộng theo XOR. Nhưng bit 0 khi ấy có thể nghĩa là có một số dương cách chẵn, không phải bất khả thi. Đó là một bài toán khác và cần cơ sở, chứng minh theo số cách chẵn lẻ.

Không diễn giải phép cộng hai số nguyên lớn đóng gói bit như cộng độc lập các số cách của mọi tổng: phép cộng số nguyên có nhớ giữa các vị trí bit, khác với các phép cộng trạng thái riêng biệt.

### 12.2. Số âm cần một miền biểu diễn khác

Nếu a có số âm, tổng đạt được có thể nằm từ tổng các số âm đến tổng các số dương. Có thể dùng một độ lệch để ánh xạ tổng sang vị trí bit trong một số trường hợp, nhưng độ rộng phụ thuộc tổng khoảng giá trị, không chỉ đích S.

Khi thêm số âm, chuyển tương ứng dịch phải theo trị tuyệt đối; cần giữ đúng hàng cũ và không cắt bỏ các tổng tạm chỉ vì chúng lớn hơn S. Một tổng đang lớn hơn đích có thể giảm về đích sau khi thêm số âm.

Nếu khoảng tổng quá rộng, bitset theo tổng không còn phù hợp dù n nhỏ. Có thể cần chia đôi tập đối tượng, trạng thái thưa hoặc một hướng khác theo ràng buộc.

### 12.3. Truy vết không tự có từ bitset cuối

Bitset cuối chỉ lưu những tổng đạt được, không lưu phần tử nào được dùng. Để dựng một tập chỉ số, có thể cân nhắc lưu các hàng tiền tố, lưu thông tin cho những tổng mới được bật hoặc dùng một phương án chia để dựng lại.

Mỗi cách có chi phí và điều kiện riêng. Lưu mọi hàng cần O(nS) bit; cách lưu dấu vết cần phân biệt tổng đạt từ trước và tổng mới để không tạo chu trình hoặc dùng lại vị trí.

Vì vậy, khi đề chỉ hỏi YES/NO, hai chương trình trong bài đủ mục tiêu. Nếu đề cần in một tập hoặc đếm mọi tập, không báo hoàn thành chỉ dựa vào một bitset khả thi cuối.
## 13. Chọn bitset, trạng thái thưa hay một hướng khác

| Tình huống | Hướng đáng cân nhắc | Điểm cần đánh giá |
|---|---|---|
| Nhiều tổng trong một miền vừa phải có thể đạt | Bitset dịch và OR | Số từ máy, số phần tử, miền tổng sau giảm |
| Miền tổng rất nhỏ | Mảng boolean thông thường hoặc bitset | Độ đơn giản và chi phí hằng số có thể quan trọng |
| Rất ít tổng đạt được so với miền số | Danh sách hoặc cấu trúc trạng thái thưa | Số trạng thái có thể tăng nhanh; chi phí hợp và loại lặp |
| n nhỏ, giá trị và tổng đích rất lớn | Chia đôi tập đối tượng rồi kết hợp | Chi phí phụ thuộc `2^(n/2)` thay vì S |
| Nhiều truy vấn chung một dãy | Tiền xử lý khả thi một lần | Đích lớn nhất, số truy vấn và tổng bộ nhớ |
| Mỗi truy vấn đổi tập phần tử | Cần mô hình khác hoặc xây lại | Bitset cuối không hỗ trợ xóa một phần tử bằng phép ngược đơn giản |
| Cần số cách hoặc giá trị tối ưu | DP giữ đúng loại giá trị hoặc một kỹ thuật chuyên biệt | Không thay phép cộng, min, max bằng OR tùy ý |

Không có một ngưỡng S đúng cho mọi môi trường. Hãy tính số từ, số lượt quét và các cấu trúc cùng tồn tại trước khi quyết định.

### 13.1. Miền số lớn và n nhỏ

Nếu n khoảng 40 mà các giá trị có cỡ `10^12`, một bảng theo tổng có thể quá lớn. Chia làm hai nửa cho mỗi nửa khoảng `2^20` tập, rồi tìm hai tổng bù nhau, là một hướng có chi phí theo số phần tử thay vì theo giá trị đích.

Hướng ấy cũng cần bộ nhớ và cách kết hợp các tổng hiệu quả, nhưng nó minh họa rằng bitset theo tổng không phải tối ưu mặc định cho mọi bài tổng tập con.

### 13.2. Trạng thái thưa không luôn thưa đến cuối

Nếu chỉ giữ các tổng đạt được trong một tập hợp, số trạng thái có thể nhỏ ở các lớp đầu nhưng tăng tới gần toàn miền S ở các lớp sau. Khi đó chi phí cấp phát, tra cứu hoặc hợp danh sách có thể lớn hơn quét các từ liên tiếp của bitset.

Có thể cân nhắc đổi cách biểu diễn khi dữ liệu thay đổi độ dày, nhưng việc chuyển đổi cũng có chi phí và làm mã phức tạp hơn. Một bản đóng gói dày đơn giản, đúng giới hạn, có thể là lựa chọn phù hợp hơn.

### 13.3. Miền nhỏ nhưng độ rộng cấp phát lớn

Một bitset cố định cho giới hạn tối đa rất lớn có thể làm mọi ca nhỏ trả chi phí quét miền ấy. Nếu đề có nhiều bộ dữ liệu với target thay đổi mạnh, cấu trúc động hoặc các mức độ rộng khác nhau có thể giúp chi phí sát dữ liệu hơn.

Dù vậy, đổi cách cấp phát chưa chắc cần thiết nếu tổng công việc đã nằm trong giới hạn và cách cố định đơn giản hơn. Hãy đánh giá bằng cận toàn bài, gồm tổng n, tổng miền tổng hoặc số bộ dữ liệu nếu đề có ràng buộc cộng dồn.

## 14. Đánh giá hiệu năng mà không nhầm số đo với chứng minh

Phân tích độ phức tạp cho biết cách công việc tăng theo giới hạn. Đo thời gian giúp so các hiện thực cụ thể trong một môi trường. Hai nguồn thông tin bổ sung nhau.

### 14.1. So cùng nhiệm vụ và cùng đầu vào

Các phiên bản cần trả lời cùng câu hỏi:

- Cùng tập rỗng được phép hay không.
- Cùng quy tắc 0/1 và phần tử trùng theo vị trí.
- Cùng tập tổng cần giữ và cùng loại đầu ra.
- Cùng mức tối ưu biên dịch và môi trường khi tự đo.

Không so bản một chiều lưu tới S với bản bitset vô tình cắt ngắn hơn S rồi kết luận bản sau nhanh hơn. Không so một chương trình chỉ YES/NO với một chương trình còn dựng toàn bộ lời giải mà không tách chi phí thêm ấy.

### 14.2. Đo toàn chương trình và tách các giai đoạn

Nếu muốn biết tiền xử lý có ích không, ghi riêng:

```text
Đọc và chuẩn hóa dữ liệu.
Tạo bảng hoặc cấp phát bitset.
Thực hiện chuyển DP.
Trả lời truy vấn hoặc dựng lời giải.
Tổng thời gian và bộ nhớ đỉnh.
```

Một bước chia gcd có thể giảm rất mạnh phần DP trên dữ liệu có gcd lớn, nhưng nhiều dữ liệu có gcd bằng 1. Một bước tính trước toàn bộ quan hệ có thể làm truy vấn nhanh nhưng tổng chương trình chậm hơn khi chỉ có ít truy vấn.

Nếu việc đọc dữ liệu đã chiếm phần lớn thời gian, giảm phần DP thêm một hệ số có thể không tạo cùng hệ số cho toàn chương trình. Không chỉ báo con số của đoạn chuyển mà bỏ một bước tiền xử lý đắt hơn đứng trước nó.

### 14.3. Dùng những họ dữ liệu có mục đích

| Họ dữ liệu | Điều được quan sát |
|---|---|
| Target nhỏ nhưng bitset cấp phát lớn | Chi phí độ rộng cố định so với động |
| Gcd bằng 1 | Trường hợp phép chia không giảm miền |
| Gcd lớn và target chia hết | Mức giảm miền có thể đạt |
| Target không chia hết gcd | Hiệu quả kết luận trước DP |
| Nhiều phần tử bằng nhau | Lợi ích gom số lượng và chia nhóm |
| Gần như mọi giá trị khác nhau | Chi phí gom nhóm khi ít giảm số lần cập nhật |
| Nhiều tổng đạt được | Phù hợp của biểu diễn dày |
| Ít tổng đạt được, miền rộng | So sánh với cách giữ trạng thái thưa |
| Nhiều truy vấn chung dữ liệu | Khả năng chia sẻ tiền xử lý |

Nên kiểm tra tính đúng trước khi dùng thời gian làm kết luận. Một bản nhanh vì bỏ mất những tập cần xét không phải một tối ưu hợp lệ.

Nếu tự đo, dùng nhiều lần hoặc nhiều bộ cùng loại và quan sát mức dao động, tránh suy từ một lần quá ngắn. Giữ đầu ra hoặc kiểm tra kết quả sao cho phép tính vẫn thực sự cần được thực hiện; đồng thời tránh in toàn bộ trạng thái trong đoạn thời gian muốn đo vì chi phí xuất có thể lấn át DP.

Bài này không đưa một số mili giây hoặc hệ số tăng tốc đo được. Các con số đã nêu là cận và số lượng công việc theo mô hình, cần được phân biệt với kết quả đo trên một máy và trình biên dịch cụ thể.

## 15. Chứng minh mỗi bước tiền xử lý bảo toàn bài toán

Một chuỗi tiền xử lý nên được xem như chuỗi các bài toán tương đương cho đúng đầu ra cần có.

### 15.1. Ghi điều kiện và phép ánh xạ

Ví dụ chia gcd:

```text
Điều kiện: g > 0, target chia hết g.
Ánh xạ: giữ nguyên bộ chỉ số, chia mọi giá trị và target cho g.
Tương đương: tổng cũ bằng target khi và chỉ khi tổng mới bằng target/g.
```

Ví dụ bỏ số 0:

```text
Đầu ra chỉ là khả thi.
Mọi tập đạt đích có thể bỏ các vị trí 0 mà tổng không đổi.
Mọi tập của phần còn lại cũng là một tập của dữ liệu gốc.
```

Phép ánh xạ thứ hai không giữ số lượng: nhiều tập gốc khác nhau có thể thành cùng một tập sau bỏ các số 0. Vì thế nó đúng cho tồn tại nhưng sai nếu coi số cách không đổi.

### 15.2. Thứ tự các bước có ảnh hưởng tới chi phí

Có thể lấy gcd của mọi giá trị dương hoặc chỉ của những giá trị còn có thể dùng với target. Cả hai có thể đưa ra điều kiện cần đúng khi xử lý phù hợp, nhưng lọc các giá trị không thể dùng trước có thể cho gcd lớn hơn và giảm miền mạnh hơn.

Sau khi một bước đổi đơn vị hoặc miền trạng thái, các bước tiếp theo phải dùng miền mới nhất quán. Nếu target được chia mà các giá trị dịch chưa chia, chương trình đang trộn hai đơn vị tổng khác nhau.

Tương tự, nếu gom tần suất rồi tạo nhóm, mỗi trọng lượng nhóm phải tính từ đúng đơn vị đang dùng và có kiểu đủ rộng cho tích số lượng với giá trị.

### 15.3. Khởi tạo và dữ liệu dùng lại

Với mỗi bộ dữ liệu mới, trạng thái tổng 0 phải được khởi tạo đúng và các bit còn lại phải về 0. Một bitset còn giữ tổng của bộ trước có thể tạo đáp án YES giả rất khó nhận ra trên dữ liệu thuận lợi.

Một bảng tiền xử lý chỉ dùng lại được nếu những dữ liệu quyết định nó chưa thay đổi. Tổng tiền tố thuộc một dãy cụ thể; bảng chuyển thuộc một tập mẫu và bảng chữ cái cụ thể; danh sách tương thích thuộc một mô hình ràng buộc cụ thể.

Khả năng dùng lại là một lợi ích khi dữ liệu chung thật sự cố định, không phải một lý do để bỏ qua việc làm mới bảng giữa các bài toán khác nhau.

## 16. Bộ kiểm thử cho bitset và giảm miền

Các kết quả dưới đây được suy ra từ định nghĩa, không phải báo cáo chương trình đã chạy qua các ca ấy.

### 16.1. Khả thi tổng tập con

| Dãy | Target | Kết quả | Điều được kiểm tra |
|---|---:|---|---|
| `[]` | 0 | YES | Tập rỗng |
| `[]` | 1 | NO | Không có tổng dương |
| `[0, 0]` | 0 | YES | Số 0 không tạo tổng mới |
| `[0, 0]` | 1 | NO | Không được chia cho gcd bằng 0 |
| `[3, 5, 3]` | 6 | YES | Giữ đủ các phần tử trùng |
| `[3, 5, 3]` | 7 | NO | Không suy khả thi chỉ từ cận tổng |
| `[2]` | 4 | NO | Mỗi vị trí dùng tối đa một lần |
| `[6, 10]` | 15 | NO | Tổng không chia hết gcd |
| `[4, 7]` | 9 | NO | Gcd bằng 1 và tổng đủ vẫn chưa bảo đảm khả thi |
| `[600, 1000, 600]` | 1200 | YES | Chia đồng thời giá trị và target |

Với `[2]`, đích 4, phần kiểm tra tổng có thể trả NO trước khi gọi hàm cập nhật. Muốn kiểm tra riêng thuật toán bitset, cần đối chiếu cả hàm bên trong trên dữ liệu nhỏ, không chỉ đầu ra sau mọi bước rút gọn.

### 16.2. Qua ranh giới từ 64 bit

Các trường hợp sau có gcd bằng 1 khi giữ các phần tử không vượt target, để phép chuẩn hóa không tự thu nhỏ hết miền cần thử.

| Dãy | Target | Kết quả | Biên được nhấn mạnh |
|---|---:|---|---|
| `[63, 1]` | 63 | YES | Bit cuối của từ đầu |
| `[63, 1]` | 64 | YES | Phần tràn sang từ thứ hai |
| `[64, 1]` | 64 | YES | Dịch đúng bội 64, part bằng 0 |
| `[64, 1]` | 65 | YES | Whole và part ở những lần cập nhật khác nhau |
| `[62, 1, 60]` | 64 | NO | Không dùng từ thấp đã cập nhật làm nguồn mới |
| `[64, 1, 126]` | 128 | NO | Không dùng lại phần tử 64 do quét từ thấp lên |
| `[64, 64, 1]` | 128 | YES | Hai bản sao khác vị trí được dùng hợp lệ |

Nếu tự xử lý các từ theo chiều tăng, ca `[62, 1, 60]` có thể làm lộ lỗi: khi thêm 1, bit 63 mới sinh từ 62 trong từ thấp bị dùng tiếp làm phần tràn để bật 64, dù tổng 64 không đạt được. Duyệt từ cao xuống giữ phần tràn đọc từ hàng cũ.

Ca `[64, 1, 126]`, target 128, có tổng các phần tử đủ lớn để không bị loại bởi cận tổng. Nó vẫn không có tập đạt 128, nên giúp phát hiện một bản cập nhật tại chỗ vô tình dùng phần tử 64 hai lần.

### 16.3. Đối chiếu toàn bảng khả thi

Với n nhỏ, liệt kê mọi tập con chỉ số, cộng các giá trị rồi đánh dấu những tổng nằm trong miền cần hỏi. So toàn bộ bit của bảng DP với bảng đánh dấu ấy.

Đối chiếu toàn bảng mạnh hơn chỉ hỏi một target: cùng một lỗi có thể bật sai vài tổng không trùng đích hiện tại. Với n rất nhỏ có thể thử mọi dãy trên một miền giá trị nhỏ, gồm cả 0 và các giá trị lặp.

Nếu có tiền xử lý chia gcd, bảng trước và sau dùng đơn vị khác nhau. Chỉ so các tổng tương ứng theo ánh xạ, không so trực tiếp bit s của bản cũ với bit s của bản đã chia.

### 16.4. Kiểm tra các tính chất

Với bài khả thi không âm:

- Hoán vị mảng không đổi tập tổng đạt được.
- Thêm một phần tử 0 không đổi khả thi.
- Thêm phần tử không thể làm một tổng từng đạt trở thành không đạt.
- Nhân mọi giá trị và target với cùng số nguyên dương không đổi câu trả lời, nếu kiểu số vẫn chứa được dữ liệu.
- Tổng 0 luôn đạt khi tập rỗng được phép.

Không dùng tính chất “thêm một bản sao giá trị cũ không đổi kết quả”: bản sao tạo thêm số lần được sử dụng và có thể tạo tổng mới. Với `[3]`, tổng 6 chưa đạt; thêm một số 3 thì tổng ấy đạt.

Với nhiều bước tiền xử lý, nên kiểm tra từng bước hoặc giữ một bản đầu vào gốc để bộ đối chiếu vét cạn trả lời trực tiếp. Hai phiên bản cùng bỏ nhầm phần tử trùng vẫn có thể khớp nhau, nên các ca giải tay là phần bổ sung cần thiết.
## 17. Những lỗi thường gặp và cách đọc kết quả chấm

| Hiện tượng | Nguyên nhân nên kiểm tra | Hướng xử lý |
|---|---|---|
| Chỉ sai khi có giá trị trùng | Loại trùng các vị trí của bài 0/1 | Giữ số lượng thật hoặc dùng biến đổi số lượng bảo toàn khả thi |
| Một phần tử được dùng nhiều lần | Vòng tổng tăng hoặc mảng từ cập nhật thấp lên cao | Giữ nguồn thuộc hàng cũ |
| Sai ở tổng 64 hoặc 128 | Ghép từ sai, lượng dịch 64 hoặc phần tràn đọc nguồn mới | Tách whole, part và kiểm tra biên từ |
| Mọi trường hợp có gcd lớn đều sai | Chia target nhưng chưa chia các giá trị, hoặc ngược lại | Giữ cùng đơn vị trên toàn bài toán mới |
| Dữ liệu toàn 0 gây lỗi | Chia cho gcd bằng 0 | Xử lý target 0 và trường hợp không có giá trị dương |
| Bảng khả thi đúng nhưng số cách sai | Dùng một bit để đại diện số lượng | Thiết kế DP đếm theo đúng phép cộng và miền số |
| Tiền xử lý làm đáp án sai khi có số âm | Bỏ giá trị lớn hơn target hoặc cắt tổng tạm vượt target | Thiết kế lại miền tổng theo toàn dải giá trị |
| Target nhỏ nhưng vẫn chạy gần như ca lớn | Bitset cố định theo giới hạn tối đa | Phân tích B cấp phát; cân nhắc cấu trúc động khi cần |
| Bộ nhớ tăng dù DP đã nén | Bảng chi phí hoặc bảng quan hệ tiền xử lý chiếm phần chính | Tính mọi cấu trúc cùng tồn tại |
| Cần truy vết nhưng chỉ có kết quả YES/NO | Bitset cuối không lưu lịch sử | Thiết kế dấu vết hoặc bảng dựng lại từ đầu |
| Đáp án bị lẫn giữa các bộ dữ liệu | Bitset, bảng chi phí hoặc tần suất chưa được làm mới | Khởi tạo lại theo dữ liệu hiện tại |

### 17.1. Wrong Answer

Tách ba lớp để tìm lỗi: bài toán sau tiền xử lý có tương đương không, chuyển bitset có hiện thực đúng công thức không, và kết quả được đọc ở đúng tổng trong đúng đơn vị không.

Nếu chỉ sai sau khi thêm gcd, thử bản bitset không giảm miền trên cùng dữ liệu nhỏ. Nếu chỉ sai bản đóng gói thủ công, so từng từ hoặc từng bit sau mỗi phần tử với DP boolean một chiều. Ghi phần tử đầu tiên làm hai bảng khác nhau để tìm lỗi nguồn cũ và nguồn mới.

Một bit đúng trên một target chưa xác nhận toàn bộ phép dịch. Các ca qua ranh giới từ và so toàn bảng giúp phát hiện sai sót bị che bởi những bước kết luận sớm.

### 17.2. Time Limit Exceeded

Tính B thực sự của cấu trúc và số lần cập nhật sau lọc. Có đang dùng bitset rất rộng cho nhiều dữ liệu nhỏ không? Có lặp xây bảng tiền xử lý cho mọi truy vấn dù dữ liệu chung không đổi không? Có giải mã mọi bit sau mỗi phép dịch dù chỉ cần kết quả cuối không?

Nếu số thao tác vẫn quá lớn theo cận, thay đổi thuật toán hoặc miền trạng thái. Nếu cận đã phù hợp nhưng thời gian thực tế sát giới hạn, mới xem cách cấp phát, giá trị tạm, truy cập bộ nhớ và việc dùng lại vùng dữ liệu trong một hiện thực đã đúng.

Không gán một lời giải vào O(n) chỉ vì vòng lặp ngoài chỉ có n lần và thân vòng dùng một dòng bitset. Kích thước toán hạng làm việc vẫn là một phần của chi phí.

### 17.3. Memory Limit Exceeded

Kiểm tra đang lưu một hàng, hai hàng hay toàn bộ tiền tố. Xem bảng tiền xử lý có dạng n^2, K^2 hoặc mA và có cần cấp phát dày không.

Khi dùng mảng từ, làm tròn số bit lên đủ từ và tính cả vùng tạm. Khi dùng thư viện, kiểm tra kích thước hiện thực thay vì coi lượng thông tin lý thuyết là đúng lượng bộ nhớ chương trình đã cấp phát.

Giảm bitset tới target có thể đủ cho khả thi không âm, nhưng không tùy ý thu nhỏ khi có số âm hoặc khi truy vấn đòi các tổng lớn hơn. Mỗi giới hạn miền là một khẳng định về bài toán cần được chứng minh.

### 17.4. Runtime Error hoặc biểu hiện không ổn định

Với thao tác từ máy, kiểm tra dịch âm, dịch bằng 64, chỉ số nguồn trước từ đầu và mặt nạ từ cuối. Với số lượng nhóm hoặc tổng tiền tố, kiểm tra kiểu của phép nhân, phép cộng trước khi gán vào biến rộng hơn.

Giá trị đầu vào lớn hơn target có thể được bỏ trong đúng mô hình không âm, nhưng trước đó vẫn phải được đọc vào kiểu đủ chứa nó. Không để việc đọc tràn biến làm hỏng cả các bước lọc tưởng như đơn giản.

## 18. Quy trình đánh giá một đề xuất tối ưu

1. **Viết ý nghĩa trạng thái.** Chốt khả thi, số cách, min hay max; có cần lời giải cụ thể không?
2. **Viết công thức cũ và cận chi phí.** Đếm số trạng thái, số chuyển, công việc mỗi chuyển và bộ nhớ thật.
3. **Chứng minh phép toán đóng gói.** Chỉ ra bit nào của hàng cũ tạo bit nào của hàng mới; xử lý đúng số lần dùng đối tượng.
4. **Chứng minh từng bước tiền xử lý.** Nêu giả thiết không âm, gcd khác 0, quan hệ tương đương và loại thông tin có thể mất.
5. **Tính tổng chi phí mới.** Cộng chuẩn bị, cấp phát, các từ máy được quét, truy vấn và truy vết; dùng độ rộng thực sự của mã.
6. **Đối chiếu trên miền nhỏ.** So với vét cạn hoặc DP trực tiếp, có các ca phần tử 0, trùng và ranh giới từ máy.
7. **Đánh giá dữ liệu biên và các họ dữ liệu khác nhau.** Xem tiền xử lý còn lợi khi gcd bằng 1, khi ít trùng hoặc khi số truy vấn nhỏ không.
8. **Chọn mức phức tạp cần thiết.** Một bản đơn giản đủ giới hạn có thể hữu ích hơn một cấu trúc thủ công khó kiểm tra mà chưa mang lại lợi ích cần dùng.

Quy trình này giúp phân biệt ba kết luận: công thức vẫn đúng, tài nguyên có cận phù hợp, và hiện thực cụ thể có hiệu năng chấp nhận được. Không lấy một kết luận thay cho cả ba.

## 19. Bài tập tự kiểm tra

### Câu 1

Giải thích `B |= B << x` theo hai lựa chọn của một phần tử 0/1. Vì sao phép dịch phải lấy từ B trước lần OR hiện tại?

### Câu 2

Với `[3, 5, 3]`, hãy ghi tập tổng đạt được sau từng phần tử. Có được loại một số 3 vì trùng giá trị không?

### Câu 3

Một chương trình dùng `bitset<1000001>` nhưng target sau chia gcd chỉ còn 1000. Có thể ghi chi phí mỗi lần dịch là O(1000/64) ngay không? Cần thay đổi hoặc kiểm tra điều gì?

### Câu 4

Với `[600, 1000, 600]`, target 1200, hãy tìm gcd và bài toán sau chia. Với `[4, 7]`, target 9, gcd bằng 1 có chứng minh tồn tại tập con không?

### Câu 5

Với một mảng từ 64 bit, tại sao khi part bằng 0 không được vẫn tính phần tràn bằng dịch phải `64 - part`? Tại sao cần duyệt từ đích cao xuống thấp?

### Câu 6

Một loại giá trị x có 13 bản sao được chia thành các nhóm 1, 2, 4, 6. Vì sao cách này bảo toàn khả thi về số lượng từ 0 đến 13 nhưng không tự bảo toàn số tập chỉ số?

### Câu 7

Một bước tiền xử lý tốn O(n^2) bộ nhớ để đưa chi phí đoạn về O(1). DP chính sau đó chỉ dùng O(n) bộ nhớ. Có thể báo toàn chương trình dùng O(n) bộ nhớ không? Vì sao?

### Câu 8

Một DP đoạn vốn thử O(n) điểm chia ở O(n^2) trạng thái, và C(l, r) được quét một lần cho mỗi trạng thái. Thay phần quét C bằng tổng tiền tố có tự đưa toàn lời giải từ O(n^3) xuống O(n^2) không?

### Câu 9

Bảng bitset OR cho biết tổng 1 đạt được với mảng `[1, 1]`. Nó có cho biết số cách là 2 không? Nếu dùng XOR và bit của tổng 1 bằng 0, có thể kết luận tổng 1 bất khả thi không?

## 20. Đáp án tự đối chiếu

### Câu 1

B cũ biểu diễn bỏ phần tử, B cũ dịch x biểu diễn lấy phần tử ấy vào mỗi tập đã có. OR gộp khả năng. Nếu đọc lại các bit vừa bật trong cùng lần xử lý, một vị trí có thể được dùng nhiều lần, trái với mô hình 0/1.

### Câu 2

```text
Ban đầu: {0}
Sau 3:   {0, 3}
Sau 5:   {0, 3, 5, 8}
Sau 3:   {0, 3, 5, 6, 8, 11}
```

Không được loại một số 3. Hai vị trí là hai cơ hội sử dụng riêng; bỏ một vị trí làm mất tổng 6 và 11.

### Câu 3

Không thể kết luận từ target mới nếu cấu trúc vẫn rộng 1000001 bit. Một hiện thực thông thường phải xử lý các từ theo độ rộng cấp phát. Dùng mảng từ động theo miền mới hoặc một hiện thực thực sự giới hạn vùng xử lý nếu muốn cận dựa vào 1001 bit; nếu giữ nguyên bitset, phân tích theo độ rộng đó.

### Câu 4

Gcd là 200, dãy mới `[3, 5, 3]`, target mới 6. Giữ hai vị trí 3 cho một lời giải. Với `[4, 7]`, target 9, gcd bằng 1 chỉ không loại được bài bằng điều kiện chia hết; các tổng là 0, 4, 7, 11, nên vẫn NO.

### Câu 5

Khi part bằng 0, `64 - part` bằng 64, vượt miền lượng dịch hợp lệ của một từ 64 bit. Không cần phần tràn trong trường hợp ấy, nên chỉ tính nó khi part khác 0.

Duyệt cao xuống thấp để các từ nguồn thấp hơn vẫn là hàng cũ; nếu đọc từ thấp đã cập nhật, có thể dùng cùng phần tử thêm lần nữa và bật tổng không hợp lệ.

### Câu 6

Các nhóm 1, 2, 4 tạo mọi số lượng 0 đến 7; thêm nhóm 6 tạo 6 đến 13, nên hợp bao phủ 0 đến 13. Tổng nhóm là 13, nên không vượt số lượng. Nhưng số lượng 6 có hai biểu diễn nhóm, và việc chọn 6 trong 13 vị trí gốc còn có nhiều bộ chỉ số khác nhau. Một biểu diễn khả thi không mang đúng số phương án gốc.

### Câu 7

Không. Bảng chi phí còn tồn tại và chiếm O(n^2), nên nó chi phối bộ nhớ dù phần DP đã nén. Phải tính mọi cấu trúc cùng tồn tại, không chỉ một mảng cuối cùng được cập nhật.

### Câu 8

Không. Tổng tiền tố làm phần C nhanh hơn, nhưng O(n^2) trạng thái vẫn thử O(n) điểm chia, nên phần chuyển còn O(n^3). Muốn xuống bậc hai cần giảm hoặc tổ chức lại chính các chuyển với điều kiện được chứng minh phù hợp.

### Câu 9

OR chỉ cho biết có ít nhất một cách, không lưu hai tập chỉ số `{0}` và `{1}` riêng. XOR có thể lưu số cách theo mô-đun 2; ở tổng 1 có hai cách nên phần dư bằng 0. Điều đó không có nghĩa tổng 1 không đạt được. Ý nghĩa bit phải được xác định theo phép kết hợp đang dùng.