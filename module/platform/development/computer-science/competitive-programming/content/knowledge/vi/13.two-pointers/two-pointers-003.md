# Thiết kế cửa sổ trượt kích thước cố định và biến đổi

Cửa sổ trượt là một vùng liên tiếp đang được duy trì khi đi qua dãy. Ý tưởng chung là cập nhật thông tin khi phần tử đi vào hoặc rời vùng, thay vì tính lại toàn bộ vùng ở mỗi vị trí.

Có hai thiết kế quan trọng. **Cửa sổ kích thước cố định** có độ dài được đề cho trước, nên mỗi bước dịch thường bỏ một phần tử trái và thêm một phần tử phải. **Cửa sổ kích thước biến đổi** thay độ dài theo điều kiện hợp lệ hoặc mục tiêu tối ưu; nó cần thêm một lập luận cho việc khi nào phải mở rộng, khi nào thu hẹp và vì sao không bỏ mất đáp án.

Bài học hướng dẫn thiết kế trạng thái, thứ tự cập nhật và thời điểm lấy đáp án cho cả hai loại. Các ví dụ có đặc tả tự chứa, dùng C++17 và chỉ số trong mã từ 0.

## 1. Bốn câu hỏi trước khi viết vòng lặp

Một thiết kế cửa sổ cần làm rõ:

1. **Cửa sổ được biểu diễn thế nào?** Đoạn đóng `[left,right]` hay nửa mở `[left,right)`?
2. **Trạng thái lưu điều gì?** Tổng, tần suất, số phân biệt, cực trị hay một cấu trúc khác?
3. **Thêm và bỏ cập nhật ra sao?** Thao tác nào làm trạng thái tiếp tục đúng với các phần tử thật trong cửa sổ?
4. **Đáp án được lấy lúc nào?** Khi đủ độ dài, sau khôi phục hợp lệ hay khi còn hợp lệ trước lần bỏ tiếp?

Nếu thiếu một câu trả lời, mã dễ chạy trên một cửa sổ khác với cửa sổ mà lời giải thích đang nói đến.

Ví dụ, “sum là tổng cửa sổ” cần kèm quy ước biên. Sau khi tăng left nhưng chưa trừ giá trị cũ, quan hệ ấy có thể tạm không đúng. Không đặt một phép cập nhật đáp án tại trạng thái chưa khôi phục rồi coi nó là một ứng viên hợp lệ.

## 2. So sánh hai loại cửa sổ

| Thành phần | Cố định | Biến đổi |
| --- | --- | --- |
| Độ dài | Đúng k theo yêu cầu | Phụ thuộc điều kiện và tiến trình |
| Mỗi bước thêm phải | Thường bỏ đúng một phần tử trái khi đã đủ k | Có thể bỏ 0, 1 hoặc nhiều phần tử |
| Tiền đề chính | Các cửa sổ kế tiếp có phần chung lớn | Có thêm tính chất cho phép loại đầu trái an toàn |
| Ví dụ | Tổng lớn nhất của đoạn đúng k phần tử | Đoạn dài nhất có không quá K giá trị phân biệt |
| Điểm cập nhật đáp án | Khi cửa sổ có đúng k phần tử | Tùy loại mục tiêu và trạng thái hợp lệ |
| Số âm | Không cản việc cộng, trừ tổng cửa sổ cố định | Có thể phá đơn điệu nếu điều kiện dựa vào tổng |

Không nên gán yêu cầu không âm cho mọi cửa sổ trượt. Cửa sổ cố định tổng vẫn hoạt động với số âm, vì không dùng tổng để quyết định bỏ một đầu mút vĩnh viễn. Ngược lại, một khuôn biến đổi dựa vào tổng cần kiểm tra miền dấu.

## 3. Ví dụ 1: tổng lớn nhất của đoạn có đúng k phần tử

### Đặc tả

Cho n số nguyên và k:

```text
1 ≤ k ≤ n ≤ 200000
|a[i]| ≤ 10^9
```

Tìm tổng lớn nhất của một đoạn con liên tiếp có đúng k phần tử. Đầu vào gồm `n k`, sau đó là n giá trị. Chỉ in tổng lớn nhất.

```text
Đầu vào:
5 3
2 -1 4 -2 3

Đầu ra:
5
```

Các tổng cửa sổ lần lượt là:

```text
[2,-1,4] → 5.
[-1,4,-2] → 1.
[4,-2,3] → 5.
```

Đáp án 5 có thể đạt ở nhiều cửa sổ. Bài chỉ yêu cầu giá trị, nên không cần một quy tắc chọn chỉ số giữa những cửa sổ hòa.

## 4. Suy công thức cập nhật từ hai cửa sổ kế tiếp

Cửa sổ trước phần tử mới ở right là:

```text
[right−k, right−1].
```

Cửa sổ mới là:

```text
[right−k+1, right].
```

Chúng có chung k−1 phần tử. Phần tử rời là `a[right-k]`, phần tử vào là `a[right]`.

```text
sum_new = sum_old − a[right−k] + a[right].
```

Công thức không phụ thuộc dấu. Nó là một đẳng thức của hai tập vị trí, không phải một giả định tổng tăng hoặc giảm khi dịch.

Khởi tạo bằng tổng k phần tử đầu, rồi đặt đáp án ban đầu bằng chính tổng ấy. Không khởi tạo đáp án bằng 0 khi mọi cửa sổ có thể có tổng âm.

Với `n = k`, chỉ có một cửa sổ. Vòng dịch không chạy, nên phần khởi tạo phải tự tạo được kết quả cuối đúng.

## 5. Cài đặt cửa sổ cố định C++17

```cpp
#include <algorithm>
#include <cstdint>
#include <iostream>
#include <vector>

int main() {
    std::ios::sync_with_stdio(false);
    std::cin.tie(nullptr);

    int n, k;
    if (!(std::cin >> n >> k)) {
        return 0;
    }

    std::vector<std::int64_t> a(n);
    for (auto& value : a) {
        std::cin >> value;
    }

    std::int64_t sum = 0;
    for (int i = 0; i < k; ++i) {
        sum += a[i];
    }
    std::int64_t best = sum;

    for (int right = k; right < n; ++right) {
        sum -= a[right - k];
        sum += a[right];
        best = std::max(best, sum);
    }

    std::cout << best << '\n';
    return 0;
}
```

### Bất biến

Sau khi đã xử lý cửa sổ kết thúc tại right:

```text
sum = tổng của đúng k phần tử kết thúc tại right.
best = tổng lớn nhất trong mọi cửa sổ đã xử lý.
```

Khởi tạo đúng cho cửa sổ đầu. Mỗi bước trừ đúng phần tử rời và cộng đúng phần tử vào, nên giữ ý nghĩa sum. Lấy max với đáp án cũ bao gồm cả cửa sổ mới và mọi cửa sổ trước.

Mọi đoạn độ dài k có một đầu phải duy nhất từ `k-1` đến `n-1`, nên toàn bộ các cửa sổ được xét đúng một lần.

### Tài nguyên và kiểu số

Tổng khởi tạo có k bước, phần dịch có n−k bước, mỗi bước cập nhật hằng số. Tổng thời gian `O(n)`, bộ nhớ dữ liệu `O(n)`, bộ nhớ phụ ngoài dãy `O(1)`.

Trị tuyệt đối tổng một cửa sổ không vượt `k×10^9 ≤ 2×10^14`, vừa kiểu số nguyên có dấu 64 bit. Cả các biến phần tử và tổng đã có kiểu rộng trước phép tính.

Nếu muốn in vị trí cửa sổ đầu tiên đạt tốt nhất, có thể lưu đầu trái khi giá trị tăng nghiêm ngặt, giữ bản cũ khi hòa. Nếu yêu cầu vị trí cuối cùng, quy tắc hòa khác. Không thêm một dấu bằng chỉ vì thuận tay khi đề có yêu cầu chọn vị trí.

## 6. Xử lý trực tuyến không có nghĩa không cần lưu phần tử cũ

Nếu đầu vào chỉ cần xử lý một lần, không bắt buộc giữ toàn bộ dãy. Nhưng để trừ phần tử rời cửa sổ, phải còn biết giá trị ấy.

Có thể dùng vùng lưu vòng k ô:

```text
Đọc k phần tử đầu, tính tổng và lưu trong buffer.
Với phần tử mới thứ right:
    slot = right modulo k.
    Trừ buffer[slot] khỏi tổng.
    Ghi giá trị mới vào buffer[slot].
    Cộng giá trị mới vào tổng.
```

Sau khi đã đọc đủ cửa sổ đầu, vị trí sắp ghi đè chính là giá trị cũ nhất theo quy tắc vòng. Cần kiểm tra thứ tự trừ và ghi để không làm mất giá trị cần bỏ.

Bộ nhớ dữ liệu cửa sổ là `O(k)`, không phải `O(1)` khi k là tham số thay đổi. Đọc toàn bộ tệp rồi tách mọi token trước đó vẫn có thể dùng bộ nhớ theo n, dù phần thuật toán giữ riêng chỉ k ô.

Nếu thuật toán cần sắp dãy hoặc truy cập xa hơn cửa sổ, cách lưu vòng không tự đáp ứng yêu cầu. Chọn biểu diễn theo những thao tác thật cần làm.

## 7. Cửa sổ biến đổi cần một quy tắc thu hẹp

Với một điều kiện hợp lệ, một khuôn thường gặp cho bài tìm đoạn dài nhất là:

```text
Thêm phần tử ở right vào trạng thái.
Trong khi cửa sổ không hợp lệ:
    Bỏ phần tử ở left khỏi trạng thái.
    Tăng left.
Cửa sổ đã hợp lệ: cập nhật đáp án.
```

Để khuôn này đúng, cần chứng minh:

- Thu hẹp có thể đưa trạng thái về hợp lệ theo cách cần dùng.
- Các đầu trái đã bỏ không thể tạo một đáp án cần xét về sau khi right tiếp tục tăng.
- Sau thu hẹp, cửa sổ giữ đủ khả năng để lấy tối ưu hoặc số lượng tại đầu phải hiện tại.

Chỉ giữ “một cửa sổ hợp lệ” chưa chứng minh được tối ưu. Cửa sổ rỗng có thể luôn hợp lệ nhưng không giúp tìm đoạn dài nhất. Cần lý do left là biên sớm nhất còn hợp lệ hoặc mọi ứng viên tốt hơn đã bị loại đúng.

Ví dụ tiếp theo dùng điều kiện số giá trị phân biệt, không dùng tổng số học của các giá trị.

## 8. Ví dụ 2: đoạn dài nhất có không quá K giá trị phân biệt

### Đặc tả

Cho n số nguyên, có thể âm. Tìm độ dài lớn nhất của đoạn liên tiếp chứa không quá K giá trị phân biệt. Nếu K = 0, không có đoạn không rỗng hợp lệ, in 0.

```text
1 ≤ n ≤ 200000
0 ≤ K ≤ n
|a[i]| ≤ 10^9
```

Đầu vào gồm `n K`, sau đó n giá trị. Ví dụ:

```text
Đầu vào:
5 2
1 2 1 3 2

Đầu ra:
3
```

Đoạn `[1,2,1]` có đúng hai giá trị phân biệt và dài 3. Khi thêm 3, cửa sổ có ba loại; phải bỏ từ trái đến khi số loại trở lại không quá 2.

### Nguồn đơn điệu

Thêm phần tử không làm số phân biệt giảm. Bỏ phần tử không làm số phân biệt tăng. Vì vậy:

- Với right cố định, nếu một đầu trái tạo cửa sổ hợp lệ thì các đầu trái muộn hơn cũng hợp lệ.
- Một đầu trái đã có hơn K loại không tự trở nên hợp lệ khi chỉ thêm phần tử bên phải.

Các đầu trái hợp lệ tạo một đoạn cuối; biên sớm nhất của đoạn đó không lùi khi right tăng. Dấu của a[i] không ảnh hưởng lập luận, vì điều kiện chỉ quan tâm các giá trị bằng nhau hay khác nhau.

## 9. Tần suất là trạng thái cần thiết để thêm và bỏ

Duy trì:

```text
frequency[x] = số lần giá trị x xuất hiện trong cửa sổ.
```

Khi thêm x:

- Nếu tần suất cũ là 0, xuất hiện thêm một giá trị phân biệt.
- Tăng tần suất của x.

Khi bỏ x:

- Giảm tần suất.
- Chỉ khi tần suất mới bằng 0, x mới rời tập giá trị phân biệt.

Nếu giảm số phân biệt sau mọi lần bỏ, chương trình sẽ sai khi còn bản sao của x trong cửa sổ. Ví dụ bỏ số 1 đầu tiên khỏi `[1,2,1,3]` vẫn còn số 1 ở vị trí sau.

Có thể giữ biến `distinct` riêng hoặc giữ bảng chỉ chứa khóa có tần suất dương, rồi dùng số khóa. Hai cách đều cần quy tắc thống nhất. Giữ khóa tần suất 0 trong bảng nhưng dùng `size()` làm số phân biệt sẽ sai.
## 10. Cài đặt cửa sổ biến đổi C++17

```cpp
#include <algorithm>
#include <cstdint>
#include <iostream>
#include <unordered_map>
#include <vector>

int main() {
    std::ios::sync_with_stdio(false);
    std::cin.tie(nullptr);

    int n, limit;
    if (!(std::cin >> n >> limit)) {
        return 0;
    }
    std::vector<std::int64_t> a(n);
    for (auto& value : a) {
        std::cin >> value;
    }

    std::unordered_map<std::int64_t, int> frequency;
    frequency.reserve(static_cast<std::size_t>(std::min(n, limit + 1)) * 2 + 1);

    int left = 0;
    int best = 0;
    for (int right = 0; right < n; ++right) {
        ++frequency[a[right]];

        while (frequency.size() > static_cast<std::size_t>(limit)) {
            auto it = frequency.find(a[left]);
            --it->second;
            if (it->second == 0) {
                frequency.erase(it);
            }
            ++left;
        }

        best = std::max(best, right - left + 1);
    }

    std::cout << best << '\n';
    return 0;
}
```

### Vì sao phép tìm khi bỏ luôn có khóa?

Trước khi bỏ a[left], phần tử đó đang thuộc cửa sổ theo bất biến. Bảng lưu đúng tần suất dương của cửa sổ, nên khóa phải tồn tại. Mã dùng `find` và cập nhật theo quan hệ đã thiết lập; nếu quan hệ bị phá do một lỗi khác, cần tìm nguyên nhân thay vì thêm một giá trị giả để che nó.

Khi K = 0, sau mỗi lần thêm phải bỏ hết cửa sổ mới có số khóa bằng 0. Cuối vòng có thể `left = right + 1`, độ dài bằng 0. Mã vẫn theo cùng quy trình và không cần một đoạn không rỗng giả để khởi tạo best.

### Bảng chạy tay

Với `[1,2,1,3,2]`, K = 2:

| right | Giá trị mới | left sau thu hẹp | Cửa sổ | Số loại | Độ dài |
| --- | --- | --- | --- | --- | --- |
| 0 | 1 | 0 | `[1]` | 1 | 1 |
| 1 | 2 | 0 | `[1,2]` | 2 | 2 |
| 2 | 1 | 0 | `[1,2,1]` | 2 | 3 |
| 3 | 3 | 2 | `[1,3]` | 2 | 2 |
| 4 | 2 | 3 | `[3,2]` | 2 | 2 |

Ở right = 3, bỏ số 1 đầu tiên chưa đủ giảm số loại; cần bỏ tiếp số 2. Đây là lý do vòng thu hẹp là `while`, không phải một lệnh `if` chỉ bỏ đúng một phần tử.

## 11. Chứng minh cửa sổ biến đổi và phân tích tài nguyên

Sau vòng thu hẹp ở mỗi right:

```text
frequency mô tả đúng các phần tử trong [left,right].
Số khóa không vượt K.
Mọi đầu trái trước left tạo cửa sổ có hơn K loại ở right hiện tại.
```

Thêm, bỏ cập nhật đúng số lần xuất hiện. Chỉ xóa khóa khi tần suất về 0, nên số khóa đúng bằng số loại thật.

Những đầu trái vừa bỏ tạo cửa sổ không hợp lệ tại thời điểm bỏ. Các đầu trái đã bỏ ở lượt trước vẫn không hợp lệ vì thêm phần tử không làm số phân biệt giảm. Vòng dừng ở đầu trái sớm nhất còn hợp lệ, nên cửa sổ hiện tại dài nhất cho right ấy.

Cập nhật best qua mọi đầu phải cho độ dài tối ưu toàn dãy. Với K = 0, tập đoạn không rỗng hợp lệ rỗng và best giữ 0 theo đặc tả.

### Không bỏ chi phí cấu trúc dữ liệu

Mỗi con trỏ chỉ tăng tối đa n lần, nên có O(n) thao tác thêm, bỏ và kiểm tra trạng thái. Với bảng băm dưới những giả định hiệu năng phù hợp, thời gian có thể phân tích trung bình hoặc kỳ vọng là O(n). Trường hợp xấu của bảng băm có thể làm tổng cao hơn, tới bậc hai theo số thao tác và số khóa.

Nếu dùng cây cân bằng cho tần suất, có thể có cận O(n log n) theo thao tác. Một cách khác là nén giá trị rồi dùng mảng tần suất, trả chi phí tiền xử lý thường O(n log n) để phần cửa sổ dùng truy cập mảng.

Trong cài đặt bảng băm, số khóa tạm thời trước thu hẹp không vượt `min(n,K+1)`. Vùng tần suất và lượng dự trữ đã chọn có quy mô theo cận ấy, còn dãy đầu vào dùng O(n). Tổng dữ liệu theo n, không phải O(1).

Không ghi thời gian toàn bộ O(n) chỉ vì hai chỉ số đi một chiều mà bỏ loại cấu trúc đang dùng.

## 12. Đếm cửa sổ và điều kiện “đúng K”

Sau khi khôi phục “không quá K loại”, mọi đầu trái từ left đến right đều tạo cửa sổ hợp lệ. Có:

```text
right − left + 1
```

đoạn không rỗng kết thúc tại right. Cộng qua các right cho số đoạn có không quá K loại.

Với ví dụ ở bảng, các số lượng là `1,2,3,2,2`, tổng 10. Nếu chỉ cần đoạn dài nhất, lấy max của các độ dài; nếu cần số lượng, cộng chúng. Dù dùng chung biên, hai phép cập nhật phục vụ hai đại lượng khác nhau.

Số đoạn tối đa là `n(n+1)/2`, có thể vượt 32 bit. Với n = 200000, nó bằng `20000100000`, nên biến đếm cần kiểu đủ rộng.

### Đúng K loại bằng hiệu hai ngưỡng

Gọi `at_most(K)` là số đoạn có không quá K loại. Với K ≥ 1:

```text
exactly(K) = at_most(K) − at_most(K−1).
```

Mọi đoạn có số loại nguyên không âm. Tập không quá K gồm các đoạn không quá K−1 và các đoạn đúng K; hai phần rời nhau, nên phép trừ đúng.

Với `[1,2,1,3,2]`, `at_most(2) = 10`, `at_most(1) = 5`, nên có 5 đoạn đúng hai loại:

```text
[1,2], [1,2,1], [2,1], [1,3], [3,2].
```

Nếu muốn dùng một hàm tổng quát cả K = 0, quy định `at_most(K) = 0` khi K < 0, vì không có đoạn không rỗng nào có số loại âm. Với K = 0, số đoạn không rỗng đúng 0 loại cũng bằng 0.

Đây là một phép biến đổi theo ngưỡng đã có chứng minh. Không áp dụng “hiệu hai lần chạy” cho một điều kiện khác nếu chưa xác định các tập phương án liên quan và cách tách chúng.

## 13. Tổng cửa sổ biến đổi và miền dấu

Với dãy không âm, bài đoạn dài nhất có tổng không vượt S có thể dùng cùng kiểu “thêm phải, thu hẹp khi sai, cập nhật sau khi hợp lệ”. Nguồn đơn điệu là:

```text
Thêm số không âm không làm tổng giảm.
Bỏ số không âm không làm tổng tăng.
```

Nhưng nếu cho số âm, `[4,-1]`, S = 3 làm khuôn đó thất bại: khi gặp 4, thuật toán có thể bỏ nó; sau khi thêm -1, cả dãy đáng lẽ là đoạn hợp lệ dài 2 nhưng đầu trái đã bị loại.

Cửa sổ tổng cố định ở mục 5 vẫn tính đúng với số âm vì công thức dịch là một đồng nhất thức. Cửa sổ tần suất ở mục 10 cũng dùng được số âm vì số phân biệt không phụ thuộc dấu. Điều thất bại là **lập luận thu hẹp theo tổng** trong miền không được bảo đảm.

Không sửa bằng cách sắp dãy nếu bài hỏi đoạn liên tiếp theo thứ tự gốc. Sắp thay tập đoạn, không chỉ thay cách duyệt. Cần một kỹ thuật khác phù hợp cấu trúc của bài có số âm, chẳng hạn một mô hình tổng tiền tố kết hợp thông tin cần thiết theo yêu cầu cụ thể.

## 14. Đoạn ngắn nhất hợp lệ có vị trí cập nhật khác

Giả sử dãy không âm, T > 0, cần đoạn ngắn nhất có tổng ít nhất T. Khi vừa đủ tổng, cửa sổ hiện tại là một ứng viên, và có thể bỏ trái để tìm ngắn hơn.

```text
Thêm phần tử phải vào tổng.
Trong khi tổng còn ít nhất T:
    Cập nhật độ dài nhỏ nhất bằng cửa sổ hiện tại.
    Bỏ phần tử trái.
    Tăng left.
```

Nếu chỉ cập nhật sau khi vòng thu hẹp kết thúc, tổng có thể đã dưới T, nên ứng viên không còn hợp lệ. Đây là khác biệt so với bài dài nhất dưới một giới hạn.

Điều kiện dừng, cửa sổ rỗng và giá trị vô nghiệm phải được quy định. T > 0 cùng dữ liệu không âm giúp cửa sổ rỗng không thỏa tổng ít nhất T và tránh thu hẹp vô hạn qua phần không tồn tại theo khuôn này.

### Số âm làm hỏng khuôn ở đâu?

Với `[1,-1,5]`, T = 5, cả dãy có tổng 5. Khuôn trên cập nhật độ dài 3, bỏ 1 làm tổng xuống 4 rồi dừng, nên không bỏ tiếp -1 để thấy đoạn `[5]` dài 1.

Bỏ một phần tử âm có thể làm tổng tăng. Logic “khi tổng chưa đủ thì không thể thu hẹp nữa để đạt” không còn đúng. Phản ví dụ chỉ ra tiền đề cần xét, thay vì cho rằng mọi bài tổng đều dùng chung một vòng cửa sổ.

## 15. Chọn cấu trúc theo thông tin cần giữ

| Thông tin cửa sổ | Thêm, bỏ có thể tổ chức thế nào? | Điều cần lưu ý |
| --- | --- | --- |
| Tổng | Cộng phần tử vào, trừ phần tử ra | Kiểu số và ý nghĩa biên |
| Số loại | Tần suất từng giá trị | Chỉ đổi số loại khi qua mức tần suất 0 |
| Giá trị lớn nhất hoặc nhỏ nhất | Cấu trúc theo dõi cực trị khi phần tử hết hạn | Không thể luôn chỉ giữ một biến max hoặc min |
| Trung vị | Cấu trúc duy trì thứ tự và phân chia phù hợp | Chi phí thường khác hằng số, phần tử trùng cần xử lý |
| Tích | Phụ thuộc miền số và phép toán | Số 0, phép chia không chính xác, tràn và modulo |
| Một chuỗi con | Chỉ số hoặc cấu trúc theo ký tự | Tránh sao chép cả chuỗi mỗi lượt nếu không cần |

### Vì sao một biến max chưa đủ khi bỏ phần tử?

Nếu phần tử rời không phải lớn nhất, max có thể giữ nguyên. Nhưng nếu chính phần tử lớn nhất rời, cần biết phần tử tốt tiếp theo. Giá trị cũ một mình không chứa thông tin đó.

Một ngăn xếp hai đầu đơn điệu lưu chỉ số có thể duy trì các ứng viên cho cửa sổ trượt phù hợp. Với max, một giá trị mới không nhỏ hơn ứng viên cũ ở phía sau có thể trội hơn nó vì giá trị không kém và thời điểm hết hạn muộn hơn. Những chỉ số hết hạn ở đầu bị loại khi không còn trong cửa sổ.

Cần chứng minh quy tắc trội và hết hạn, cùng cách xử lý giá trị bằng nhau. Không xem việc dùng deque là tự động đúng mà không gắn mỗi phần tử với chỉ số và thời gian tồn tại.

Mỗi ứng viên có thể được thêm và loại số lần hằng số trong một cấu trúc được thiết kế đúng, dẫn đến phân tích khấu hao tuyến tính. Đó là một chứng minh bổ sung cho trạng thái cửa sổ, khác với việc hai biên chỉ tăng.
## 16. Chọn quy ước đoạn và giữ thứ tự thêm, bỏ nhất quán

Bài dùng đoạn đóng `[left,right]`. Độ dài là `right-left+1`, cửa sổ rỗng sau thu hẹp có thể được biểu diễn bằng `left = right+1`.

Nếu dùng đoạn nửa mở `[left,right)`, độ dài là `right-left`. Khi thêm phần tử mới, thường xử lý `a[right]` rồi tăng right. Một giá trị right bằng n là biên kết thúc, không phải phần tử có thể đọc.

Cả hai quy ước đều có thể đúng. Điều nguy hiểm là:

```text
Biến right đã là vị trí sau cửa sổ nhưng vẫn đọc a[right] như phần tử đang có.
Cửa sổ đóng nhưng tính độ dài right-left.
Đã tăng left rồi mới trừ a[left] dù cần bỏ giá trị ở chỉ số cũ.
```

Một cách tự kiểm tra là ghi rõ ý nghĩa các biến trước và sau một bước dịch:

```text
Trước: trạng thái mô tả những chỉ số nào?
Thêm: phần tử mới có chỉ số nào?
Bỏ: phần tử rời có chỉ số nào?
Sau: trạng thái mô tả đúng vùng mới chưa?
```

Đừng xử lý các lỗi chỉ số bằng cách cộng trừ 1 theo đầu ra mẫu. Quy ước nhất quán cho biết phép đổi nào đúng trên mọi ca hợp lệ.

## 17. Phân tích số bước và các chi phí ngoài vòng chính

### Cửa sổ cố định

Khởi tạo k phần tử, rồi n−k lần dịch. Với trạng thái tổng cập nhật hằng số, tổng thời gian O(n).

Nếu tính lại tổng k phần tử ở mỗi lần dịch, chi phí có thể là `O((n-k+1)k)`. Dùng hai biến chỉ số không làm thao tác bên trong tự rẻ đi.

### Cửa sổ biến đổi

right tăng n lần; left cũng chỉ tăng tối đa n lần trong toàn chương trình. Vòng `while` có thể chạy nhiều lần trong một lượt ngoài, nhưng ngân sách bước của nó là chung cho toàn bộ dãy.

Tổng số thêm, bỏ là O(n). Nhân với chi phí mỗi thao tác trạng thái và cộng tiền xử lý để có thời gian thật. Nếu cập nhật cây O(log n), tổng có thể O(n log n). Nếu phải quét lại cả vùng, có thể trở lại bậc hai.

### Nhiều test

Tính tổng theo các kích thước `n[i]`, không chỉ test lớn nhất. Nếu tần suất dùng mảng miền U và xóa đủ U ô mỗi test, có thêm `O(tU)` cho t test. Có thể chọn cách đặt lại những ô đã dùng hoặc cấu trúc khác, nhưng phải chứng minh không giữ dữ liệu cũ.

### Bộ nhớ đầu vào và đầu ra

Giữ dãy cho phép lấy lại phần tử rời theo chỉ số. Xử lý trực tuyến có thể giảm dữ liệu cần giữ nhưng phải còn đủ thông tin bỏ phần tử. Gom toàn bộ đáp án của nhiều cửa sổ thành một danh sách hoặc chuỗi có thể thêm bộ nhớ theo số kết quả.

Không trình bày bộ nhớ phụ của vài biến điều khiển như tổng bộ nhớ cả chương trình khi vẫn lưu dữ liệu, token, tần suất hoặc deque ứng viên.

## 18. Kiểm thử theo hai loại cửa sổ

### Cửa sổ cố định tổng

| Ca | Kết quả | Nguy cơ nhắm tới |
| --- | --- | --- |
| n = k = 1, dãy `[-5]` | -5 | Khởi tạo không được cho phép đáp án rỗng |
| n = 4, k = 1, `[-4,-2,-8,-3]` | -2 | Cửa sổ một phần tử |
| n = 4, k = 4, `[-4,-2,-8,-3]` | -17 | Không có lần dịch |
| n = 4, k = 2, `[9,8,-100,-100]` | 17 | Đáp án ở đầu |
| n = 4, k = 2, `[-100,-100,8,9]` | 17 | Đáp án ở cuối |
| n = 4, k = 2, `[3,3,3,3]` | 6 | Nhiều cửa sổ hòa |
| n = 3, k = 3, `[10^9,10^9,10^9]` | 3000000000 | Tổng vượt 32 bit |

Các ca đều có `1 ≤ k ≤ n`. Một ca k = 0 không thuộc bài minh họa và không thể dùng để kết luận mã giải bài đó sai. Nếu viết một hàm thư viện hỗ trợ cửa sổ rỗng, phải có giao diện và chứng minh khác.

### Cửa sổ không quá K loại

| Ca | Độ dài lớn nhất | Nguy cơ nhắm tới |
| --- | --- | --- |
| `[7]`, K = 0 | 0 | Thu hẹp hết tới rỗng |
| `[7]`, K = 1 | 1 | Dữ liệu nhỏ nhất |
| `[5,5,5]`, K = 1 | 3 | Bỏ bản sao không đồng nghĩa mất loại |
| `[1,2,3]`, K = 1 | 1 | Phải thu hẹp thường xuyên |
| `[1,2,1,3,2]`, K = 2 | 3 | Một lượt cần bỏ nhiều phần tử |
| `[-1,2,-1]`, K = 2 | 3 | Dấu không ảnh hưởng số phân biệt |
| `[1,2,3]`, K = 3 | 3 | Toàn dãy hợp lệ |

Nếu bài đổi sang đếm, đối chiếu số lượng theo từng đầu phải chứ không chỉ so độ dài lớn nhất. Nếu cần chỉ số, kiểm tra thêm số chỉ số, miền và quy tắc hòa.

## 19. Đối chiếu bằng hai bản chậm độc lập

Với cửa sổ cố định, dùng một bản tính lại từng tổng trên dữ liệu nhỏ:

```python
def fixed_reference(a, k):
    assert 1 <= k <= len(a)
    best = None
    for left in range(len(a) - k + 1):
        total = 0
        for position in range(left, left + k):
            total += a[position]
        if best is None or total > best:
            best = total
    return best
```

Với đoạn dài nhất không quá K loại:

```python
def variable_reference(a, limit):
    assert limit >= 0
    best = 0
    for left in range(len(a)):
        values = set()
        for right in range(left, len(a)):
            values.add(a[right])
            if len(values) <= limit:
                best = max(best, right - left + 1)
    return best
```

Bản thứ hai không dùng cùng cơ chế thêm, bỏ tần suất của lời giải nhanh; nó xây từng tập theo đầu trái, giúp giảm nguy cơ cùng sai ở thao tác loại phần tử. Chỉ dùng trên dãy ngắn vì số đoạn là bậc hai.

Kiểm tra các bản tham chiếu bằng ca tính tay trước, rồi sinh nhiều dãy nhỏ theo miền hợp lệ. Dừng ở sai khác đầu tiên, giữ đầu vào, kết quả và bản mã. Rút gọn nhưng không làm mất điều kiện gây lỗi.

Nếu mọi ca nhỏ đạt, chưa tự chứng minh đủ tài nguyên ở cận lớn hoặc không tràn trong C++. Cần tính cận số học, tổng số thao tác và bộ nhớ, rồi kiểm tra dữ liệu lớn có mục tiêu khi còn rủi ro.

## 20. Những lỗi thiết kế phổ biến

| Lỗi | Hậu quả | Điều cần làm rõ |
| --- | --- | --- |
| Khởi tạo best = 0 cho tổng cố định có số âm | Trả một giá trị không thuộc cửa sổ nào | Khởi tạo từ cửa sổ thật đầu tiên |
| Vòng dịch bắt đầu sai chỉ số | Bỏ hoặc tính lặp cửa sổ | Cửa sổ đầu kết thúc ở k−1 |
| Trừ sai phần tử rời | Trạng thái không khớp vùng | So hai tập chỉ số trước và sau dịch |
| Thu hẹp bằng if thay vì while | Cửa sổ vẫn có thể không hợp lệ | Một lần thêm có thể cần bỏ nhiều phần tử |
| Giảm số loại mỗi lần bỏ | Mất thông tin bản sao | Chỉ giảm khi tần suất về 0 |
| Giữ khóa tần suất 0 nhưng dùng size | Đếm loại không còn trong cửa sổ | Xóa khóa hoặc giữ distinct riêng đúng |
| Cập nhật đáp án tại vùng không hợp lệ | Giá trị hoặc độ dài sai | Nêu bất biến ở thời điểm lấy đáp án |
| Dùng tổng cửa sổ biến đổi với số âm thiếu chứng minh | Loại mất nghiệm hoặc dừng thu hẹp quá sớm | Phân tích nguồn đơn điệu và phản ví dụ |
| Chỉ giữ một max rồi bỏ phần tử lớn nhất | Không biết ứng viên tiếp theo | Chọn cấu trúc hỗ trợ hết hạn |
| Gọi trực tuyến là O(1) bộ nhớ dù giữ k ô | Bỏ tham số kích thước cửa sổ | Phân biệt O(k), O(n), bộ nhớ phụ |

Việc dùng đúng tên kỹ thuật không bảo đảm mã đúng. Bằng chứng quan trọng là trạng thái vẫn mang ý nghĩa đã nêu sau từng thêm, bỏ, và những đầu mút bị loại không còn cần cho đáp án.

## 21. Mẫu thiết kế để dùng ở bài mới

```text
Loại cửa sổ:
    Đúng k phần tử hay thay đổi theo điều kiện?

Quy ước:
    Đoạn đóng hoặc nửa mở, ý nghĩa cửa sổ rỗng.

Trạng thái:
    Mỗi biến hoặc cấu trúc đại diện cho đại lượng nào?

Thêm / bỏ:
    Cập nhật đủ thông tin và xử lý giá trị trùng thế nào?

Điều kiện thu hẹp:
    Khi nào phải bỏ trái, có cần lặp nhiều lần không?

Chứng minh:
    Vì sao các đầu trái đã bỏ không cần quay lại?
    Vì sao cửa sổ được dùng là ứng viên phù hợp mục tiêu?

Cập nhật đáp án:
    Trước khi bỏ, sau khi hợp lệ hay khi đúng độ dài?

Tài nguyên:
    Số bước con trỏ, chi phí cấu trúc, bộ nhớ và kiểu số.
```

Không phải bài cố định nào cũng cần một chứng minh loại ứng viên phức tạp: duyệt mọi vị trí cửa sổ đã bao phủ đủ. Bài biến đổi cần tập trung hơn vào lý do bỏ đầu mút và tính đơn điệu theo yêu cầu cụ thể.

Nếu trạng thái không hỗ trợ bỏ phần tử, đó là dấu hiệu cần thay cấu trúc hoặc cách biểu diễn. Không lặp lại toàn bộ công việc mỗi lần rồi vẫn giữ kết luận tuyến tính từ số bước con trỏ.

## 22. Bài tập tự kiểm tra

### Đề bài

**Bài 1 — Cố định.** Với n = 5, k = 3, trước khi thêm phần tử chỉ số right = 3, cửa sổ cũ gồm các chỉ số nào? Phần tử nào rời và cửa sổ mới là gì?

**Bài 2 — Toàn âm.** Với `[-4,-2,-8,-3]`, k = 2, các tổng lần lượt là bao nhiêu và đáp án là gì? Vì sao best = 0 không phù hợp?

**Bài 3 — Trực tuyến.** Bỏ lưu cả dãy nhưng muốn cập nhật cửa sổ cố định. Vì sao vẫn cần biết phần tử rời? Vùng lưu vòng k ô có bộ nhớ O(1) theo mọi tham số không?

**Bài 4 — Tần suất.** Cửa sổ `[1,2,1,3]` có ba loại. Bỏ số 1 đầu tiên có làm còn hai loại không? Cần bỏ tiếp phần tử nào để cửa sổ có không quá hai loại?

**Bài 5 — K bằng 0.** Với bài không quá K giá trị phân biệt và n dương, có đoạn không rỗng nào hợp lệ khi K = 0 không? Cửa sổ rỗng được biểu diễn thế nào trong mã dùng đoạn đóng?

**Bài 6 — Đếm.** Với `[1,2,1,3,2]`, K = 2, các số lượng đoạn hợp lệ kết thúc ở mỗi vị trí là `1,2,3,2,2`. Tổng là bao nhiêu? Nếu số đoạn có không quá một loại là 5, số đoạn đúng hai loại là bao nhiêu?

**Bài 7 — Miền dấu.** Vì sao số âm không làm hỏng cập nhật tổng cửa sổ cố định, nhưng có thể làm hỏng việc thu hẹp theo tổng ở cửa sổ biến đổi? Phép tính đẳng thức khác gì lập luận loại ứng viên?

**Bài 8 — Cập nhật đáp án.** Trong bài đoạn ngắn nhất có tổng ít nhất T, vì sao cập nhật sau khi thu hẹp tới tổng dưới T là sai thời điểm? Ca `[1,-1,5]`, T = 5 còn cho thấy tiền đề nào không được bỏ?

**Bài 9 — Độ phức tạp.** Hai con trỏ mỗi con tiến tối đa n lần, nhưng mỗi thao tác trạng thái dùng cây cân bằng O(log n). Có được ghi tổng O(n) không? Nếu dùng bảng băm, cách nói về cận cần lưu ý gì?

**Bài 10 — Cực trị.** Một cửa sổ giữ max hiện tại bằng một biến. Khi phần tử đạt max rời, biến đó có đủ thông tin tìm max mới không? Cần giữ thêm loại thông tin nào?

### Gợi ý tự đối chiếu

1. Cửa sổ cũ là `[0,2]`, bỏ a[0], thêm a[3], cửa sổ mới `[1,3]`. Chỉ số phần tử rời là right−k.
2. Các tổng là -6, -10, -11; đáp án -6. Số 0 không là tổng của cửa sổ hợp lệ nào và lớn hơn mọi ứng viên thật.
3. Cần trừ đúng giá trị cũ. Vùng vòng dùng O(k), không phải O(1) khi k biến đổi; còn phải tính bộ nhớ của cách đọc nếu nó giữ toàn tệp.
4. Không, còn bản sao 1 ở sau nên vẫn ba loại. Bỏ tiếp số 2 làm nó biến mất, cửa sổ còn `[1,3]` có hai loại.
5. Không. Sau khi thu hẹp hết có left = right+1, độ dài right−left+1 bằng 0. Trạng thái tần suất phải rỗng tương ứng.
6. Tổng không quá hai loại là 10; đúng hai loại là `10−5=5` theo phép tách hai tập ngưỡng.
7. Công thức cố định trừ đúng phần tử rời và cộng phần tử vào luôn là đồng nhất thức. Việc bỏ đầu trái vĩnh viễn cần đơn điệu, có thể bị số âm làm mất.
8. Khi tổng dưới T, cửa sổ không còn là ứng viên. Cần ghi nhận độ dài lúc còn đủ trước lần bỏ tiếp. Dãy có âm cho phép bỏ một giá trị âm làm tổng tăng, phá lý do dừng thu hẹp của khuôn không âm.
9. Tổng theo thao tác thường là O(n log n). Với bảng băm, phân biệt cận trung bình hoặc kỳ vọng theo giả định với trường hợp xấu, không khẳng định mọi thao tác luôn hằng số.
10. Không, nó không biết những phần tử còn lại. Cần lưu các ứng viên cùng thông tin hết hạn hoặc một cấu trúc thứ tự phù hợp, rồi phân tích chi phí và tính đúng.

Một cửa sổ được thiết kế tốt có ý nghĩa trạng thái rõ, cập nhật thêm–bỏ nhất quán và lấy đáp án đúng thời điểm. Cửa sổ cố định dựa vào phần chung giữa các đoạn kế tiếp; cửa sổ biến đổi cần thêm lập luận về biên hợp lệ và những ứng viên bị loại. Hãy kiểm tra cả hai lớp trước khi dùng số bước con trỏ để kết luận hiệu quả của lời giải.