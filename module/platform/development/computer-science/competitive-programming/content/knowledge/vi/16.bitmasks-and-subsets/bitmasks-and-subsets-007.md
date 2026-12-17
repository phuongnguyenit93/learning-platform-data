# Sử dụng bitset để tăng tốc thao tác trên nhiều trạng thái

Trong lập trình thi đấu, một thuật toán đúng vẫn có thể vượt giới hạn thời gian nếu xử lý từng trạng thái Boolean bằng một vòng lặp riêng. Khi hàng chục nghìn trạng thái cùng cần dịch chuyển, hợp hoặc giao, bitset cho phép gói chúng vào các từ máy và xử lý nhiều bit trong cùng một phép toán.

Ví dụ điển hình là bài toán: với mỗi số được sử dụng nhiều nhất một lần, có chọn được một tập con có tổng bằng giá trị đích hay không? Công thức quy hoạch động vẫn giữ nguyên ý nghĩa, nhưng một lần dịch bit và một lần OR có thể thay cho vòng lặp qua các tổng.

Bài học này tập trung vào cách nhận ra kiểu chuyển trạng thái đó, viết lời giải C++17, phân tích giới hạn thời gian và bộ nhớ, rồi tự tạo ca kiểm thử để phân biệt lỗi mô hình với lỗi cài đặt.

## 1. Một bit biểu diễn một mệnh đề

Giả sử cần lưu khả năng đạt các tổng từ `0` đến `S`. Ta định nghĩa:

```text
reachable[s] = 1 nếu tồn tại một lựa chọn hợp lệ có tổng s
reachable[s] = 0 nếu chưa có lựa chọn như vậy
```

Với `S = 10`, tập các tổng `{0, 3, 5, 8}` được biểu diễn bằng các bit ở chỉ số `0`, `3`, `5`, `8` bằng `1`; những bit còn lại bằng `0`.

Điểm cần phân biệt:

| Cách dùng bit | Một đối tượng biểu diễn điều gì? |
|---|---|
| Bitmask biểu diễn một tập con | Bit `i` cho biết phần tử `i` có nằm trong một tập con cụ thể hay không |
| Bitset biểu diễn các trạng thái | Bit `s` cho biết một trạng thái, chẳng hạn tổng `s`, có khả thi hay không |

Trong bài toán tổng tập con, bitset có thể gói thông tin của rất nhiều tập con vào một dãy bit. Những tập con có cùng tổng cùng đóng góp vào một bit. Vì vậy, thông tin về số cách chọn và danh sách phần tử đã chọn không tự động được giữ lại.

Đây là sự đánh đổi quan trọng: biểu diễn Boolean thường rất gọn và phù hợp với phép toán song song theo bit, nhưng nó chỉ trả lời những câu hỏi tương ứng với ý nghĩa của từng bit.

## 2. Các thao tác cơ bản với `std::bitset`

C++ cung cấp `std::bitset<N>` trong thư viện `<bitset>`. Số bit `N` phải là một hằng số tại thời điểm biên dịch. Một đối tượng vừa khởi tạo mặc định có tất cả bit bằng `0`.

```cpp
#include <bitset>
#include <iostream>

int main() {
    std::bitset<8> states;
    states.set(0);
    states.set(3);

    std::cout << states << '\n';          // 00001001
    std::cout << states.test(3) << '\n';  // 1
    std::cout << states.count() << '\n';  // 2
}
```

Chỉ số `0` là bit thấp nhất, nằm ở bên phải khi in theo dạng chuỗi nhị phân thông thường. Dòng `00001001` có bit `0` và bit `3` bằng `1`; nó không có nghĩa là bit chỉ số `0` nằm ở đầu bên trái.

Một số thao tác thường dùng:

| Biểu thức | Ý nghĩa |
|---|---|
| `b.set(i)` | Đặt bit `i` bằng `1` |
| `b.reset(i)` | Đặt bit `i` bằng `0` |
| `b.flip(i)` | Đảo bit `i` |
| `b.set()` | Đặt mọi bit bằng `1` |
| `b.reset()` | Đặt mọi bit bằng `0` |
| `b.flip()` | Đảo mọi bit |
| `b.test(i)` | Đọc giá trị Boolean của bit `i` |
| `b.any()` | Có ít nhất một bit bằng `1` hay không |
| `b.none()` | Có phải mọi bit đều bằng `0` hay không |
| `b.all()` | Có phải mọi bit đều bằng `1` hay không |
| `b.count()` | Đếm số bit bằng `1` |

Các chỉ số được dùng phải nằm trong miền từ `0` đến `N - 1`. Khi thiết kế trạng thái từ `0` đến `S`, cần **`S + 1` bit**, vì tổng `0` cũng là một trạng thái.

### Hợp, giao, khác nhau và đảo bit

Các phép toán giữa hai bitset cùng kích thước được áp dụng tương ứng tại mỗi chỉ số:

```text
A       = 00101100
B       = 00011100
A & B   = 00001100
A | B   = 00111100
A ^ B   = 00110000
~A      = 11010011
```

Nếu coi các bit bằng `1` là phần tử của một tập hợp:

- `A & B` biểu diễn giao hai tập.
- `A | B` biểu diễn hợp hai tập.
- `A ^ B` biểu diễn các phần tử xuất hiện trong đúng một tập.
- `~A` đảo toàn bộ `N` bit của đối tượng.

Phép đảo cần được đọc theo miền đang lưu. Nếu đối tượng có nhiều bit hơn số trạng thái hợp lệ, các bit dư sau `~A` cũng có thể bằng `1`. Khi dùng `count()`, `all()` hoặc các phép kết hợp tiếp theo, phải xử lý miền dư theo đúng mô hình của bài toán.

### Dịch trái và dịch phải

Với bitset, dịch trái `k` vị trí đưa bit ở chỉ số `s` đến chỉ số `s + k`; dịch phải đưa nó đến chỉ số `s - k`. Các bit đi ra ngoài miền lưu bị loại bỏ và vị trí mới được điền bằng `0`. Toán tử `<<` và `>>` tạo kết quả mới; `<<=` và `>>=` sửa trực tiếp đối tượng bên trái. Đây là ngữ nghĩa của [các phép dịch `std::bitset`](https://en.cppreference.com/cpp/utility/bitset/operator_gtgtltlt).

```cpp
std::bitset<8> b;
b.set(0);
b.set(3);

auto shifted = b << 2;
// b       là 00001001, các bit 0 và 3 bằng 1.
// shifted là 00100100, các bit 2 và 5 bằng 1.
```

Vì vậy, nếu bit `s` có nghĩa là “đạt được tổng `s`”, thì `reachable << w` có nghĩa là “đạt được tổng cũ cộng thêm `w`”. Đây là liên hệ trực tiếp giữa thao tác bit và công thức quy hoạch động.

Không đồng nhất phép dịch bitset với phép dịch số nguyên dựng sẵn. Một biểu thức như `1ULL << k` vẫn chịu các ràng buộc của kiểu số nguyên; không thể dùng nó để tạo tùy ý một bit ở chỉ số hàng trăm nghìn. Bitset là một đối tượng chứa nhiều từ máy, có quy tắc dịch của riêng nó.

## 3. Vì sao thao tác trên nhiều bit có thể nhanh hơn?

Một mảng Boolean thông thường thường được cập nhật bằng vòng lặp qua từng trạng thái:

```cpp
for (int s = 0; s <= S; ++s) {
    result[s] = left[s] || right[s];
}
```

Trong các triển khai phổ biến, bitset gói các bit vào những khối có kích thước gần với từ máy. Nếu mỗi khối có `W` bit, một phép OR trên một khối xử lý đồng thời `W` trạng thái Boolean. Với `B` bit, thao tác trên toàn bộ bitset thường cần công việc theo khoảng `ceil(B / W)` khối thay vì `B` phần tử riêng biệt.

Có thể dùng mô hình này để ước lượng thuật toán, nhưng cần phân biệt mô hình chi phí với lời hứa về thời gian chạy:

- Chuẩn C++ không biến một phép OR hay một phép dịch trên bitset dài bất kỳ thành phép toán thời gian hằng số.
- Không có bảo đảm rằng thay vòng lặp bằng bitset luôn nhanh hơn chính xác `32` hoặc `64` lần.
- Hiệu quả thực tế phụ thuộc vào thư viện, bộ biên dịch, mức tối ưu, kiến trúc máy, độ dài bitset và số lần cấp phát hoặc tạo giá trị tạm.
- Nếu trạng thái rất thưa, việc chỉ lưu các trạng thái đang hoạt động có thể phù hợp hơn việc quét mọi khối.

Bitset thường hữu ích khi miền trạng thái đủ nhỏ để lưu trong bộ nhớ, nhưng đủ lớn để việc xử lý nhiều bit trong một lần đem lại lợi ích; đồng thời công thức chuyển có thể viết bằng một số ít phép toán hàng loạt.

## 4. Bài toán mẫu: tổng tập con với mỗi phần tử dùng tối đa một lần

### Đề bài

Cho `n` số nguyên không âm `a[0], a[1], ..., a[n - 1]` và một tổng đích `T`. Mỗi phần tử được chọn nhiều nhất một lần. Hãy xác định có tập con nào có tổng đúng bằng `T` hay không.

Tập con rỗng được phép chọn, có tổng bằng `0`.

Ràng buộc:

```text
0 ≤ n ≤ 2000
0 ≤ T ≤ 200000
0 ≤ a[i] ≤ 10^9
```

Đầu vào:

```text
n T
a[0] a[1] ... a[n - 1]
```

Khi `n = 0`, không có số nào cần đọc sau dòng đầu. In `YES` nếu tồn tại tập con phù hợp, ngược lại in `NO`.

Ví dụ:

```text
Input
3 8
3 5 6

Output
YES
```

Ta chọn hai phần tử `3` và `5` để được tổng `8`.

### Trạng thái quy hoạch động

Sau khi đã xét một số phần tử đầu tiên, đặt:

```text
reachable[s] = 1 khi có một tập con của các phần tử đã xét có tổng s.
```

Trước khi xét phần tử nào, chỉ có tập con rỗng:

```text
reachable[0] = 1
mọi bit còn lại bằng 0
```

Khi xét một phần tử có trọng số `w`, một tập con hợp lệ thuộc một trong hai nhóm:

1. Không chọn phần tử mới: giữ nguyên mọi tổng cũ.
2. Chọn phần tử mới: cộng `w` vào từng tổng cũ.

Nếu `old` là trạng thái trước khi xử lý phần tử đó, ta có:

```text
new = old OR (old dịch trái w bit)
```

Viết bằng C++:

```cpp
reachable |= reachable << w;
```

Cách cập nhật tổng tập con bằng dịch và OR này cũng được trình bày trong [USACO Guide: Bitsets](https://usaco.guide/plat/bitsets).

### Theo dõi từng bước

Với dãy `3, 5, 6`, các tổng có thể đạt được thay đổi như sau, nếu miền lưu đủ chứa các tổng đến `14`:

| Phần tử vừa xét | Các tổng có thể đạt được |
|---|---|
| Chưa có | `{0}` |
| `3` | `{0, 3}` |
| `5` | `{0, 3, 5, 8}` |
| `6` | `{0, 3, 5, 6, 8, 9, 11, 14}` |

Ở bước xét `5`:

```text
Các tổng cũ:                  {0, 3}
Các tổng cũ cộng thêm 5:       {5, 8}
Hợp hai nhóm:                 {0, 3, 5, 8}
```

Nếu chỉ lưu miền từ `0` đến đích `8`, các tổng `9`, `11`, `14` bị loại bỏ. Điều đó không làm mất lời giải, vì mọi phần tử đều không âm: một tổng đã vượt `8` không thể giảm về `8` bằng cách chọn thêm phần tử.

## 5. Vì sao một phần tử không bị dùng nhiều lần?

Điểm quyết định nằm ở vế phải:

```cpp
reachable << w
```

Đây là kết quả dịch từ trạng thái trước khi phép OR gán cập nhật `reachable`. Các bit vừa được tạo ra trong lần cập nhật đó không tiếp tục được dịch thêm ngay trong cùng một lần xét phần tử.

Ví dụ chỉ có một phần tử trọng số `3`:

```text
Trước khi xét:             {0}
Dịch trái 3:               {3}
Sau OR:                    {0, 3}
```

Tổng `6` vẫn chưa đạt được. Muốn có `6` cần một phần tử `3` khác hoặc một tổ hợp khác từ dữ liệu đầu vào.

So sánh với quy hoạch động Boolean dùng mảng:

```cpp
for (int s = T; s >= w; --s) {
    reachable[s] = reachable[s] || reachable[s - w];
}
```

Vòng lặp giảm dần giữ cho trạng thái nguồn `s - w` thuộc lớp cũ khi `w > 0`. Nếu duyệt tăng dần trong bài toán 0/1, trạng thái mới có thể tiếp tục được dùng, vô tình cho phép chọn cùng phần tử nhiều lần.

```cpp
// Sai cho yêu cầu mỗi phần tử được dùng tối đa một lần.
for (int s = w; s <= T; ++s) {
    reachable[s] = reachable[s] || reachable[s - w];
}
```

Với một phần tử `3` và `T = 6`, vòng tăng dần có thể bật `reachable[3]` rồi dùng nó để bật `reachable[6]`. Công thức bitset lấy toàn bộ tập nguồn trước khi hợp nên không mắc lỗi chuyển trạng thái đó.

Một lỗi khác là viết:

```cpp
reachable <<= w;
```

Câu lệnh này chỉ giữ các phương án chọn phần tử mới, làm mất các phương án bỏ qua nó. Với `reachable` ban đầu chỉ có tổng `0`, nó sẽ mất tổng `0` ngay sau phần tử dương đầu tiên.

## 6. Lời giải C++17 đầy đủ

Vì đích không vượt `200000`, ta cấp trước `200001` bit. Chương trình đọc các trọng số bằng `long long`, rồi bỏ qua trọng số lớn hơn đích. Điều này hợp lệ vì dữ liệu không âm.

```cpp
#include <bitset>
#include <iostream>

int main() {
    std::ios::sync_with_stdio(false);
    std::cin.tie(nullptr);

    int n, target;
    std::cin >> n >> target;

    constexpr int MAX_SUM = 200000;
    std::bitset<MAX_SUM + 1> reachable;
    reachable.set(0);

    for (int i = 0; i < n; ++i) {
        long long weight;
        std::cin >> weight;

        if (weight <= target) {
            reachable |= reachable << static_cast<std::size_t>(weight);
        }
    }

    std::cout << (reachable.test(target) ? "YES" : "NO") << '\n';
    return 0;
}
```

Các điều kiện đầu vào trong đề bài bảo đảm `target` nằm trong miền của bitset và `weight` không âm. Nếu dùng lại mẫu này cho đề khác, phải kiểm tra lại các điều kiện đó thay vì giữ nguyên hằng số hoặc ép kiểu một trọng số âm sang kiểu không dấu.

### Vì sao bỏ qua `weight > target`?

Một phần tử lớn hơn đích không thể nằm trong tập con có tổng bằng đích nếu các phần tử khác đều không âm. Bỏ qua nó tương đương chỉ giữ nhánh “không chọn”.

Chương trình vẫn đọc đủ mọi phần tử. Đọc đầu vào và quyết định có thực hiện chuyển trạng thái là hai công việc khác nhau.

### Vì sao dùng `MAX_SUM + 1` thay vì `MAX_SUM`?

Miền tổng hợp lệ gồm cả `0` lẫn `200000`. Có tất cả `200001` chỉ số. Nếu chỉ cấp `200000` bit, chỉ số cuối cùng là `199999` và tổng đích lớn nhất không có chỗ lưu.

### Số `0` và các giá trị trùng nhau

Nếu `weight = 0`:

```text
reachable OR (reachable dịch 0) = reachable
```

Tập các tổng khả thi không thay đổi. Tuy nhiên, số tập con có thể thay đổi vì chọn hoặc không chọn phần tử `0` là hai lựa chọn khác nhau. Đây là một lý do công thức Boolean không thể dùng trực tiếp để đếm số tập con.

Hai phần tử có cùng giá trị vẫn là hai phần tử đầu vào riêng biệt. Với dãy `3, 3`, sau khi xử lý phần tử thứ hai, tổng `6` được bật đúng vì có thể chọn cả hai phần tử.

## 7. Chứng minh tính đúng đắn

Ta chứng minh bất biến: sau khi xét `i` phần tử đầu tiên, bit `s` bằng `1` khi và chỉ khi tồn tại tập con của `i` phần tử đó có tổng `s`, với `s` thuộc miền tổng đang lưu.

**Cơ sở.** Khi `i = 0`, tập con duy nhất là tập con rỗng có tổng `0`. Thuật toán chỉ bật bit `0`, nên bất biến đúng.

**Bước chuyển.** Giả sử bất biến đúng trước khi xét phần tử mới có giá trị `w`.

- Nếu một bit `s` được giữ lại từ trạng thái cũ, tồn tại tập con của các phần tử trước có tổng `s`. Không chọn phần tử mới vẫn cho một tập con hợp lệ có tổng `s`.
- Nếu một bit `s` được bật nhờ `old << w`, bit `s - w` của trạng thái cũ bằng `1`. Theo giả thiết quy nạp, có tập con của các phần tử trước có tổng `s - w`. Thêm phần tử mới tạo tập con có tổng `s`, và phần tử mới chỉ xuất hiện một lần.

Chiều ngược lại, xét một tập con bất kỳ có tổng `s` sau khi thêm phần tử mới:

- Nếu không chứa phần tử mới, tổng `s` đã có trong trạng thái cũ và được phép OR giữ lại.
- Nếu chứa phần tử mới, bỏ phần tử đó ra sẽ còn tổng `s - w` đạt được từ các phần tử trước. Phép dịch bật bit `s`, rồi phép OR đưa nó vào kết quả.

Như vậy không có tổng hợp lệ nào bị bỏ sót và không có tổng không hợp lệ nào được thêm vào.

Khi loại bỏ các tổng vượt miền cần quan tâm, tính không âm bảo đảm chúng không thể trở thành tổng nhỏ hơn trong các bước sau. Khi bỏ qua một phần tử lớn hơn đích, cũng không có lời giải cho đích nào sử dụng phần tử ấy. Do đó, sau khi xử lý toàn bộ dữ liệu, bit `target` trả lời đúng câu hỏi của đề.

## 8. Phân tích thời gian và bộ nhớ

Gọi `B` là số bit thật sự được cấp trong một đối tượng và `W` là số bit mỗi khối mà triển khai dùng để xử lý hàng loạt. Với mô hình triển khai theo từ máy thường gặp:

```text
Mỗi cập nhật:       O(ceil(B / W)) thao tác khối
Tổng cập nhật:      O(n × ceil(B / W))
Lưu trạng thái:     O(B) bit
```

Ngoài đối tượng chính, biểu thức dịch có thể cần một kết quả tạm cùng cỡ. Việc có một biến `reachable` trong mã nguồn không làm bộ nhớ trở thành `O(1)` theo kích thước miền trạng thái.

Trong chương trình mẫu:

```text
B = MAX_SUM + 1 = 200001 bit
Dung lượng bit thuần làm tròn lên byte = 25001 byte
```

Đây là dung lượng thông tin bit tối thiểu tính từ số trạng thái. Kích thước thực tế của đối tượng còn phụ thuộc cách làm tròn theo khối và bố trí của thư viện; bộ nhớ của toàn chương trình còn có ngăn xếp, luồng nhập xuất, đối tượng tạm và các phần khác. Không suy ra mức sử dụng bộ nhớ đo được chỉ từ phép chia `B / 8`.

Một chi tiết dễ bị bỏ qua: `std::bitset<MAX_SUM + 1>` luôn có cùng kích thước, kể cả khi `target` chỉ bằng `100`. Các thao tác hàng loạt vẫn làm việc trên dung lượng đã cấp theo triển khai. Không nên ghi độ phức tạp của chính chương trình này như thể nó tự thu nhỏ về `target + 1` bit.

Nếu đề cho miền lớn nhưng kích thước cần dùng thay đổi nhiều theo đầu vào, có thể cân nhắc biểu diễn động bằng các khối số nguyên hoặc một thư viện bitset động phù hợp với môi trường chấm. Việc tự viết dịch trên nhiều khối cần xử lý cả phần dịch nguyên khối và phần bit tràn sang khối lân cận; đó là phần cài đặt riêng, không có sẵn chỉ bằng cách thay một hằng số.

## 9. Khi nào công thức dịch và OR áp dụng được?

Trước khi sử dụng, hãy diễn giải phép toán bằng trạng thái của bài toán:

```text
Bit ở chỉ số s đang khẳng định điều gì?
Vì sao chuyển trạng thái làm chỉ số tăng đúng w?
Vì sao gộp hai nguồn bằng OR?
Có cần giữ lại trạng thái cũ hay không?
```

Với tổng tập con, các câu trả lời lần lượt là: tổng `s` khả thi, chọn phần tử mới cộng `w`, chỉ cần tồn tại một cách chọn, và được phép bỏ qua phần tử mới.

Công thức này không tự giải các biến thể sau:

| Yêu cầu | Vì sao một bit Boolean chưa đủ? |
|---|---|
| Đếm số tập con cho mỗi tổng | OR gộp nhiều cách thành cùng một bit `1` |
| Tối đa hóa giá trị cho mỗi trọng lượng | Cần lưu một giá trị tốt nhất tại mỗi trạng thái |
| Tối thiểu hóa số phần tử cho mỗi tổng | Cần so sánh số lượng phần tử, không chỉ có hoặc không |
| In ra các chỉ số được chọn | Bit đích không ghi lịch sử dẫn đến nó |
| Chọn đúng `k` phần tử | Cần thêm thông tin về số phần tử đã chọn |

Một số biến thể vẫn có thể dùng nhiều bitset, chẳng hạn mỗi số lượng phần tử ứng với một bitset tổng. Tuy nhiên, phải xây dựng lại định nghĩa trạng thái, thứ tự cập nhật và phân tích bộ nhớ. Không suy ra tính đúng chỉ từ việc biểu thức có phép dịch.

### Nếu có số âm

Với trọng số âm, chọn thêm một phần tử có thể làm tổng giảm. Việc bỏ mọi tổng lớn hơn đích không còn an toàn: tổng `10` có thể kết hợp với `-3` để đạt đích `7`.

Có thể biểu diễn một khoảng tổng từ `L` đến `R` bằng cách dùng chỉ số `sum - L`, trong đó `0` được đặt tại chỉ số `-L`. Trọng số dương tương ứng dịch trái, trọng số âm tương ứng dịch phải theo độ lớn. Miền phải đủ chứa các tổng trung gian cần thiết; một lựa chọn an toàn về mặt mô hình là bao phủ từ tổng các số âm đến tổng các số dương nếu kích thước đó đáp ứng giới hạn.

Việc dịch theo hai hướng không tự giải quyết giới hạn bộ nhớ. Nếu độ rộng `R - L + 1` quá lớn, cần chọn hướng giải khác theo ràng buộc đề bài.

### Nếu cần truy vết

Chỉ lưu bitset cuối cùng không đủ biết một tổng được tạo bởi những phần tử nào. Có thể lưu thêm lịch sử, thông tin cha cho các tổng mới xuất hiện, hoặc lưu các mốc rồi tính lại từng đoạn khi truy vết. Mỗi cách có chi phí và điều kiện cài đặt riêng.

Lưu toàn bộ `n + 1` lớp trạng thái sẽ dùng khoảng `(n + 1) × B` bit cho phần dữ liệu bit, chưa kể phần phụ. Đây có thể là chênh lệch giữa một lời giải vừa bộ nhớ và một lời giải bị MLE.

## 10. Hai ứng dụng khác của bitset

### Giao các tập trạng thái

Giả sử hệ thống chấm có một tập mã bài mà người A đã giải và một tập mã bài mà người B đã giải. Nếu mã bài nằm trong miền `0..M-1`, mỗi người được biểu diễn bằng một bitset.

```cpp
auto common = solvedA & solvedB;
auto solvedByEither = solvedA | solvedB;
auto solvedByExactlyOne = solvedA ^ solvedB;

std::cout << common.count() << '\n';
```

`common.count()` đếm số mã bài chung. Nó không cần vòng lặp đọc từng bit ở cấp mã nguồn để tính giao rồi cộng từng trạng thái.

Mô hình này áp dụng cho nhiều truy vấn tập hợp có miền phần tử cố định: tập ứng viên thỏa điều kiện, tập trạng thái còn hợp lệ hoặc tập vị trí cùng xuất hiện một đặc điểm.

### Đếm đỉnh kề chung trong đồ thị

Với đồ thị đơn có đỉnh đánh số từ `0` đến `n - 1`, đặt bit `v` trong `neighbors[u]` khi có cạnh nối `u` và `v`. Khi đó:

```cpp
auto commonNeighbors = neighbors[u] & neighbors[v];
std::cout << commonNeighbors.count() << '\n';
```

Một bit bằng `1` trong kết quả khi đỉnh tương ứng là hàng xóm của cả `u` lẫn `v`.

Nếu dùng `n` bitset, mỗi bitset chứa khoảng `n` bit, phần dữ liệu kề cần khoảng `n²` bit. Với dung lượng biên dịch cố định `MAX_N`, lượng lưu thực tế theo số hàng nhân với `MAX_N`, không tự thu nhỏ bằng đúng `n²`. Đồ thị thưa và rất lớn có thể phù hợp với danh sách kề hơn.

Bitset cũng có thể hỗ trợ các bài toán tiếp cận được trong đồ thị khi chuyển trạng thái dùng hợp các tập đỉnh. Tuy nhiên, khả năng tiếp cận Boolean không thay thế trực tiếp bài toán đường đi ngắn nhất có trọng số: phép OR không lưu hay so sánh độ dài đường đi.

## 11. Dùng số nguyên Python như một bitset

Số nguyên Python có độ dài tùy ý nên có thể dùng các bit của nó để biểu diễn trạng thái. Với cùng yêu cầu tổng tập con không âm:

```python
def can_make_sum(weights, target):
    # Tiền điều kiện: target >= 0 và mọi weight >= 0.
    bits = 1  # Chỉ bit 0 được bật.
    limit_mask = (1 << (target + 1)) - 1

    for weight in weights:
        if weight <= target:
            bits = (bits | (bits << weight)) & limit_mask

    return bool((bits >> target) & 1)
```

Ví dụ:

```python
print(can_make_sum([3, 5, 6], 8))  # True
print(can_make_sum([3], 6))        # False
```

Mặt nạ `limit_mask` chỉ giữ các bit từ `0` đến `target`. Vì các trọng số không âm, bỏ những tổng lớn hơn đích là an toàn. Điều kiện `weight <= target` còn tránh dịch theo một trọng số rất lớn vốn không thể góp vào lời giải.

Nếu không giới hạn miền, độ dài số nguyên có thể tiếp tục tăng theo tổng các phần tử, khiến thời gian và bộ nhớ cao hơn nhiều so với miền tổng đích cần quan tâm. Số nguyên có độ dài tùy ý không có nghĩa là mọi phép OR hoặc phép dịch đều có chi phí hằng số.

Đoạn Python và chương trình C++ sử dụng cùng bất biến và cùng ý tưởng dịch rồi hợp. Khác biệt là đoạn Python chủ động cắt về `target + 1` bit, trong khi chương trình C++ mẫu dùng dung lượng cố định `MAX_SUM + 1`.

## 12. Thiết kế ca kiểm thử trước khi nộp

Một tập kiểm thử có ích cần đánh vào những giả định của mô hình, không chỉ gồm các trường hợp có đáp án `YES` dễ nhìn thấy.

| Dữ liệu | Kết quả | Điều được kiểm tra |
|---|---|---|
| `n = 0, T = 0` | `YES` | Tập con rỗng |
| `n = 0, T = 5` | `NO` | Không có phần tử để tạo tổng dương |
| `[3], T = 6` | `NO` | Mỗi phần tử chỉ dùng tối đa một lần |
| `[3, 3], T = 6` | `YES` | Hai phần tử trùng giá trị vẫn được chọn riêng |
| `[0, 0], T = 0` | `YES` | Phần tử bằng `0` và trạng thái ban đầu |
| `[0, 5], T = 4` | `NO` | Số `0` không tạo thêm tổng dương |
| `[3, 5, 6], T = 8` | `YES` | Hợp nhánh chọn và nhánh bỏ qua |
| `[3, 5, 8], T = 12` | `NO` | Không nhầm gần đạt thành đạt chính xác |
| `[200000], T = 200000` | `YES` | Chỉ số biên cuối cùng |
| `[1000000000, 4], T = 4` | `YES` | Bỏ qua trọng số lớn mà vẫn đọc đủ đầu vào |

Nếu đang kiểm tra biểu diễn theo khối hoặc một bitset tự cài đặt, thêm các dữ liệu có chỉ số và độ dịch quanh ranh giới thường gặp như `63`, `64`, `65`. Ví dụ, `[63, 1]` phải đạt tổng `64`, và một phần tử `64` phải bật đúng bit `64`. Không giả định mọi môi trường đều dùng khối 64 bit; các ca này đặc biệt có ích khi cài đặt của bạn lựa chọn `uint64_t`.

### So sánh với lời giải đơn giản trên dữ liệu nhỏ

Có thể viết một chương trình tham chiếu bằng mảng Boolean với vòng lặp tổng giảm dần hoặc vét cạn mọi tập con khi `n` nhỏ. Chạy cùng dữ liệu cho cả hai và so sánh đáp án.

Một quy trình thực hành:

1. Sinh dãy ngắn có số `0`, số trùng và số lớn hơn đích.
2. Chọn nhiều đích, bao gồm `0`, một tổng đạt được và một tổng không đạt được.
3. Tính đáp án bằng lời giải đơn giản và bằng bitset.
4. Khi khác nhau, lưu đầu vào cùng hạt giống sinh dữ liệu nếu có, rồi rút gọn ca lỗi.
5. Kiểm tra lại sau khi sửa, trước khi chuyển sang đo thời gian trên dữ liệu lớn.

Đây là hướng dẫn xây dựng kiểm thử cho lời giải của người học; các ví dụ mã trong bài không kèm tuyên bố đã được chạy trên một hệ thống chấm cụ thể.

## 13. Đọc kết quả hệ thống chấm để khoanh vùng lỗi

| Kết quả | Các điểm nên xem trước |
|---|---|
| Wrong Answer | Ý nghĩa bit, thiếu tổng `0`, sai biên `S + 1`, dùng nhầm phép dịch gán, đề cho số âm, hoặc đề cần đếm số cách |
| Runtime Error | Truy cập chỉ số ngoài miền, đích vượt dung lượng đã cấp, ép một độ dịch âm sang kiểu không dấu |
| Memory Limit Exceeded | Lưu mọi lớp quy hoạch động, tạo nhiều bản sao lớn, chọn miền tổng theo tổng tất cả số thay vì ràng buộc thực sự cần |
| Time Limit Exceeded | Miền trạng thái quá lớn, nhiều phép toán hàng loạt hơn dự tính, quét lại từng bit quá thường xuyên, hoặc mô hình bitset không phù hợp |

Nếu dùng bitset để cập nhật nhanh nhưng sau mỗi phần tử lại duyệt toàn bộ các bit để chuyển sang một danh sách, chi phí vòng lặp đó có thể làm mất phần lớn lợi ích. Hãy xác định câu trả lời cuối cùng cần gì: một bit đích, số bit đang bật, hay toàn bộ danh sách trạng thái.

Khi đo hiệu năng, dùng đúng giới hạn dữ liệu và điều kiện biên dịch gần với môi trường nộp bài. Ghi nhận kích thước đầu vào, số lần cập nhật và bộ nhớ đo được. Một vài ca nhỏ chạy nhanh không chứng minh lời giải sẽ qua giới hạn lớn nhất.

## 14. Bài tập tự luyện

### Bài 1: theo dõi trạng thái

Xét ba phần tử `4, 6, 9`, chỉ giữ các tổng trong miền `0..15`.

- Liệt kê các tổng đạt được sau mỗi lần cập nhật.
- Tổng `15` có đạt được không?
- Có bao nhiêu bit bằng `1` ở trạng thái cuối cùng?

### Bài 2: tìm lỗi mô hình

Một lời giải dùng `reachable |= reachable << w`, sau cùng in `reachable.count()` để trả lời “Có bao nhiêu tập con có tổng bằng `T`?”. Giải thích vì sao kết quả không trả lời đúng câu hỏi, rồi đưa ra một ví dụ có hai tập con khác nhau cho cùng một tổng.

### Bài 3: đánh giá miền trạng thái

Đích bằng `7`, các phần tử là `10` và `-3`. Một chương trình loại mọi tổng lớn hơn `7` ngay sau mỗi bước.

- Chương trình có thể bỏ mất lời giải nào?
- Nếu dùng offset để lưu tổng âm, cần giải thích lại những phần nào của định nghĩa trạng thái và chứng minh?

### Bài 4: lựa chọn biểu diễn

Đồ thị có nhiều đỉnh nhưng rất ít cạnh. Bạn muốn trả lời các truy vấn đếm hàng xóm chung. Hãy so sánh lượng lưu của ma trận bit với danh sách kề, rồi nêu những dữ kiện cần biết trước khi chọn cấu trúc. Không kết luận bitset luôn tốt hơn chỉ vì phép AND ngắn gọn.

### Gợi ý tự đối chiếu

**Bài 1.** Ban đầu `{0}`; sau `4` là `{0, 4}`; sau `6` là `{0, 4, 6, 10}`; sau `9` và cắt tại `15` là `{0, 4, 6, 9, 10, 13, 15}`. Đích `15` đạt được bằng `6 + 9`; có `7` bit bằng `1`.

**Bài 2.** `count()` đếm số tổng khả thi, không đếm số tập con đạt một tổng cụ thể. Với hai phần tử phân biệt đều có giá trị `2`, có hai tập con một phần tử đạt tổng `2`, nhưng trạng thái chỉ có một bit tại chỉ số `2`.

**Bài 3.** Tổng trung gian `10` cần được giữ để sau đó cộng `-3` thành `7`. Cần xác định khoảng tổng, vị trí biểu diễn tổng `0`, hướng dịch và điều kiện không làm mất trạng thái trung gian hợp lệ.

**Bài 4.** Cần biết số đỉnh, số cạnh, số truy vấn, phân bố bậc, giới hạn bộ nhớ và chi phí từng kiểu truy vấn. Ma trận bit có lượng bit theo bình phương số đỉnh; danh sách kề có lượng lưu theo số đỉnh và số cạnh, cùng chi phí giao hai danh sách phụ thuộc cách tổ chức.

## 15. Các điểm cần giữ vững khi áp dụng

- Định nghĩa từng bit trước khi chọn phép toán.
- Dùng dịch khi chuyển trạng thái tương ứng với dịch chỉ số, dùng OR khi chỉ cần biết có tồn tại hay không.
- Trong tổng tập con 0/1, `reachable |= reachable << w` giữ cả lựa chọn bỏ qua và chọn đúng một lần phần tử hiện tại.
- Chỉ cắt bỏ các trạng thái khi có lập luận rằng chúng không thể quay lại miền cần trả lời.
- Tính cả dung lượng miền, đối tượng tạm và số lớp trạng thái được lưu.
- Dùng ca nhỏ có đáp án rõ ràng và lời giải tham chiếu để kiểm tra trước khi tối ưu tiếp.

Bitset là một cách biểu diễn giúp thực hiện nhanh một số chuyển trạng thái Boolean. Giá trị của nó đến từ sự khớp nhau giữa ý nghĩa trạng thái, phép toán trên bit và ràng buộc của đề bài.