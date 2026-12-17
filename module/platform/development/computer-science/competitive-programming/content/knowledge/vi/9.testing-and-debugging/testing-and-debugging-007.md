# Dùng assertion, debugger và công cụ phát hiện lỗi bộ nhớ

Khi chương trình sai, đầu ra cuối thường chỉ cho biết hậu quả. Nguyên nhân có thể nằm ở một chỉ số đã lệch từ trước, một trạng thái bị cập nhật sai hoặc một phép tính vượt phạm vi kiểu số. Assertion, debugger và công cụ phát hiện lỗi bộ nhớ giúp đưa việc quan sát đến gần thời điểm gây lỗi hơn.

Ba công cụ có vai trò khác nhau. **Assertion** kiểm tra một quan hệ mà bạn tin phải đúng tại một vị trí. **Debugger** cho phép dừng và xem trạng thái thực thi. **Công cụ phát hiện lỗi bộ nhớ hoặc hành vi không xác định** theo dõi những vi phạm mà nó được thiết kế để nhận diện trên các đường chạy đã thực hiện.

Chúng bổ sung cho chứng minh thuật toán và kiểm thử, không thay thế hai việc đó. Một chương trình không bị công cụ báo lỗi vẫn có thể dùng một công thức sai hoặc chưa chạy đến nhánh có lỗi. Bài học dùng C++17 làm ngữ cảnh chính, cùng một số đối chiếu Python.

## 1. Chọn công cụ từ câu hỏi cần trả lời

| Câu hỏi | Công cụ phù hợp để bắt đầu |
| --- | --- |
| Một bất biến có bị phá ở bước này không? | Assertion đặt đúng vị trí |
| Biến nhận giá trị sai từ đâu? | Debugger, điểm dừng và theo dõi cập nhật |
| Vì sao chương trình dừng với lỗi truy cập? | Công cụ bộ nhớ và ngăn xếp lời gọi |
| Có tràn số có dấu hoặc thao tác không hợp lệ không? | Cảnh báo và công cụ kiểm tra tương ứng |
| Công thức có đúng với đề không? | Lập luận, phản ví dụ và đối chiếu với lời giải chậm |
| Bản nộp có đủ nhanh không? | Phân tích tài nguyên và đo bản phù hợp sau khi tìm lỗi |

Không dùng một công cụ để kết luận ngoài phạm vi nó quan sát. Assertion `index < n` không chứng minh công thức tính đáp án đúng. Debugger cho thấy một biến bằng `0` chưa tự nói `0` là sai. Công cụ bộ nhớ không biết một đoạn phải không rỗng trừ khi mã hoặc kiểm tra của bạn thể hiện điều đó.

Một quy trình có hiệu quả thường bắt đầu từ ca lỗi nhỏ và một giả thuyết cụ thể. Sau đó chọn công cụ có thể xác nhận hoặc bác bỏ giả thuyết ấy.

## 2. Chuẩn bị ca tái hiện trước khi thêm công cụ

Giữ lại:

```text
Đầu vào chính xác.
Đáp án đúng hoặc tính chất đáp án phải có.
Đầu ra thực tế và mã thoát.
Bản mã đang chạy.
Ngôn ngữ, phiên bản và cấu hình biên dịch hoặc chạy.
```

Nếu đầu vào ngẫu nhiên, lưu chính ca thất bại thay vì chỉ ghi seed. Nếu lỗi chỉ xuất hiện sau một chuỗi thao tác, giữ cả phần tạo trạng thái trước thao tác sai.

Trước khi gỡ lỗi, xác nhận đang chạy đúng tệp vừa biên dịch thành công. Một trình gỡ lỗi trỏ đến tệp thực thi cũ sẽ cho bạn một câu chuyện nhất quán nhưng không thuộc mã hiện tại.

Nếu có thể thu nhỏ ca mà vẫn giữ lỗi, hãy làm điều đó. Một dãy ba phần tử dễ dùng để xem chỉ số hơn hàng trăm nghìn phần tử. Với lỗi tài nguyên hoặc tràn số, không giảm đến mức làm mất cơ chế gây lỗi; ca nhỏ là mục tiêu thuận tiện, không phải điều kiện bắt buộc.

## 3. Assertion kiểm tra điều gì?

Trong C++, có thể dùng `assert` từ header `cassert`:

```cpp
#include <cassert>

assert(left >= 0);
assert(left <= right);
assert(right <= n);
```

Nếu biểu thức sai khi assertion đang được bật, chương trình báo thất bại và chấm dứt theo cơ chế của thư viện. Thông tin thường giúp xác định biểu thức và vị trí nguồn; cách hiển thị cụ thể phụ thuộc môi trường.

Một assertion tốt phát biểu điều có ý nghĩa với trạng thái:

```text
Chỉ số sắp truy cập nằm trong miền hợp lệ.
Tổng đang lưu khớp cửa sổ hiện tại.
Một đỉnh chỉ được đưa vào hàng đợi theo quy tắc đã chọn.
Số phần tử đã xử lý khớp vị trí hiện tại.
Đáp án cục bộ không vượt cận đã chứng minh.
```

Không nên viết một điều kiện chỉ vì nó dễ đúng. `assert(count >= 0)` ít giúp nếu vấn đề thật là đếm thiếu nhưng giá trị vẫn dương. Hãy kiểm tra quan hệ gần với giả thuyết lỗi.

### Assertion là phát biểu cần có căn cứ

Nếu assertion thất bại, có hai khả năng chính: mã đã phá quan hệ đúng, hoặc chính quan hệ bạn đặt ra không đúng ở vị trí đó hay không được đề bảo đảm.

Ví dụ, trong thuật toán cửa sổ, tổng có thể tạm vượt giới hạn ngay sau khi thêm phần tử mới. Điều kiện “tổng không vượt giới hạn” chỉ được bảo đảm sau vòng thu hẹp, không phải ở mọi dòng. Đặt assertion quá sớm có thể báo một trạng thái tạm thời hoàn toàn đúng với thiết kế.

Trước khi sửa mã để assertion im lặng, kiểm tra ý nghĩa và vị trí của phát biểu.

## 4. Đặt assertion trước thao tác cần được bảo vệ

Nếu sắp đọc `a[index]`, kiểm tra miền trước:

```cpp
assert(index >= 0);
assert(static_cast<std::size_t>(index) < a.size());
int value = a[index];
```

Ở đây `index` là kiểu có dấu; bước loại số âm có trước phép chuyển sang kiểu không dấu. Cần header phù hợp cho các kiểu và cấu trúc trong chương trình đầy đủ.

Nếu đọc ngoài phạm vi trước rồi mới assertion, hành vi sai có thể đã xảy ra. Một phép kiểm tra sau đó không làm truy cập trước trở thành hợp lệ.

Tương tự, nếu một phép cộng có thể tràn kiểu số có dấu, không tính tổng sai trước rồi dùng assertion kiểm tra nó còn lớn hơn toán hạng. Trong C++, chính phép cộng vượt phạm vi có thể đã vi phạm quy tắc ngôn ngữ.

Với các toán hạng không âm và cận `limit`, có thể kiểm tra theo điều kiện tránh tạo giá trị vượt cận, khi các tiền đề đã được xác nhận:

```text
Biết 0 ≤ b ≤ limit.
Trước khi tính a + b, kiểm tra a ≤ limit − b.
```

Đây là một ví dụ theo miền không âm, không phải công thức chung cho mọi tổ hợp dấu. Cách đơn giản hơn trong nhiều bài là tính cận từ ràng buộc rồi chọn kiểu đủ rộng cho cả biểu thức.

## 5. Đừng đặt công việc thiết yếu bên trong assertion

Trong C++, định nghĩa `NDEBUG` trước khi header tương ứng được xử lý có thể làm các lời gọi `assert` bị vô hiệu hóa. Trong Python, chế độ tối ưu có thể loại các câu lệnh `assert` theo quy tắc của trình thông dịch.

Vì vậy, mã như sau có vấn đề thiết kế:

```cpp
assert(read_next(value));
```

Nếu việc đọc chỉ xảy ra trong biểu thức assertion, bản tắt assertion không thực hiện cùng thuật toán. Tương tự, không đặt thao tác tăng chỉ số, thêm vào hàng đợi hoặc cập nhật cấu trúc cần thiết trong một điều kiện kiểm tra có thể bị loại.

Hãy tách hành động và kiểm tra:

```cpp
bool ok = read_next(value);
if (!ok) {
    // Xu ly theo giao dien chuong trinh.
    return;
}
assert(value >= minimum_expected);
```

Đoạn này là minh họa trong một hàm có kiểu trả về phù hợp; `read_next` và `minimum_expected` phải được định nghĩa theo bài thật.

Assertion nên quan sát trạng thái đã được tạo bằng các câu lệnh bình thường. Tắt công cụ quan sát không được làm thay đổi công việc cần để tính đáp án.

### Không dùng assertion thay mọi xử lý đầu vào

Nếu một điều kiện là lỗi có thể xảy ra theo giao diện chương trình và cần được xử lý khi chạy thật, hãy có nhánh xử lý bình thường. Assertion phù hợp để phát hiện vi phạm một điều bạn đã coi là tiền điều kiện hoặc bất biến trong quá trình phát triển.

Trong bài thi cấp đầu vào hợp lệ, không cần xác thực lại mọi bảo đảm của đề. Nhưng vẫn cần duy trì những trạng thái do chính chương trình tạo ra.

## 6. Kiểm tra đắt nên giới hạn ở chế độ tìm lỗi

Một assertion có thể cần tính lại kết quả bằng cách chậm:

```text
Đang lưu tổng cửa sổ bằng cập nhật O(1).
Trong bản kiểm tra nhỏ, cộng trực tiếp cửa sổ rồi đối chiếu.
```

Đây là kiểm tra có giá trị vì hai cách tính có thể phát hiện lệch trạng thái. Tuy nhiên, nếu cửa sổ dài và được kiểm tra sau mỗi lượt, bản tìm lỗi có thể trở thành bậc hai.

C++ có thể tách rõ phần kiểm tra bổ sung:

```cpp
#if defined(LOCAL_CHECKS) && !defined(NDEBUG)
    long long slow_sum = 0;
    for (int i = left; i < right; ++i) {
        slow_sum += a[i];
    }
    assert(sum == slow_sum);
#endif
```

Ví dụ dùng cửa sổ nửa mở `[left, right)` và giả sử phép cộng tham chiếu đủ phạm vi kiểu. Cờ `LOCAL_CHECKS` do bạn chủ động bật khi biên dịch cục bộ; không giả định hệ thống chấm có hoặc không có một macro riêng nếu chưa được bảo đảm.

Việc kiểm tra cả `!defined(NDEBUG)` tránh tình trạng vẫn tính vòng chậm trong khi câu `assert` đã bị tắt. Nhưng không dùng macro để che giấu một cập nhật cần cho thuật toán chính.

Giới hạn kiểm tra đắt theo kích thước cũng có thể phù hợp. Nếu chỉ kiểm tra khi `n` nhỏ, cần ghi đúng rằng những ca lớn chưa được so trực tiếp ở bước đó.

## 7. Ví dụ: tìm lỗi công thức tổng đoạn

### 7.1. Đặc tả minh họa

Cho dãy `n` số nguyên và `q` truy vấn. Mỗi truy vấn dùng chỉ số bắt đầu từ `1`, hỏi tổng đoạn đóng `[l, r]`.

Giả sử:

```text
1 ≤ n ≤ 200000
0 ≤ q ≤ 200000
|a[i]| ≤ 10^9
1 ≤ l ≤ r ≤ n
```

Đặt `prefix[i]` là tổng `i` phần tử đầu và `prefix[0] = 0`. Khi đó:

```text
Tổng [l, r] = prefix[r] − prefix[l − 1]
```

Ca nhỏ:

```text
3 2
1 2 3
1 1
1 3
```

Đầu ra đúng:

```text
1
6
```

### 7.2. Một công thức sai nhưng vẫn truy cập trong phạm vi

Giả sử mã dùng:

```cpp
answer = prefix[right] - prefix[left];  // Sai voi quy uoc da neu.
```

Ca trên có thể cho `0`, `5`. Những vị trí truy cập vẫn nằm trong bảng. Công cụ phát hiện lỗi bộ nhớ có thể không báo gì, vì chương trình đã đọc những ô hợp lệ nhưng trừ sai tiền tố.

Assertion chỉ kiểm tra `1 ≤ left ≤ right ≤ n` cũng không phát hiện lỗi công thức. Cần đối chiếu đáp án với cách cộng trực tiếp hoặc xem ý nghĩa các biến trong debugger.

### 7.3. Bản có kiểm tra độc lập trên dữ liệu nhỏ

```cpp
#include <cassert>
#include <cstdint>
#include <iostream>
#include <vector>

std::int64_t query_sum(const std::vector<std::int64_t>& prefix,
                       int left, int right) {
    assert(1 <= left);
    assert(left <= right);
    assert(static_cast<std::size_t>(right) < prefix.size());
    return prefix[right] - prefix[left - 1];
}

int main() {
    std::ios::sync_with_stdio(false);
    std::cin.tie(nullptr);

    int n, q;
    if (!(std::cin >> n >> q)) {
        return 0;
    }

    std::vector<std::int64_t> a(n);
    std::vector<std::int64_t> prefix(n + 1, 0);
    for (int i = 0; i < n; ++i) {
        std::cin >> a[i];
        prefix[i + 1] = prefix[i] + a[i];
    }

    for (int query = 0; query < q; ++query) {
        int left, right;
        std::cin >> left >> right;
        std::int64_t answer = query_sum(prefix, left, right);

#if defined(LOCAL_CHECKS) && !defined(NDEBUG)
        if (n <= 100) {
            std::int64_t expected = 0;
            for (int position = left - 1; position < right; ++position) {
                expected += a[position];
            }
            assert(answer == expected);
        }
#endif

        std::cout << answer << '\n';
    }

    return 0;
}
```

Mã đang trình bày dùng công thức đúng. Nếu đưa công thức sai ở trên vào `query_sum`, kiểm tra cộng trực tiếp có thể bắt được sai khác trên ca nhỏ khi cờ kiểm tra và assertion được bật.

### 7.4. Tài nguyên của hai cấu hình

Phần chính xây tiền tố và trả lời truy vấn trong `O(n + q)`, giữ hai dãy nên bộ nhớ dữ liệu `O(n)`. Dãy `a` hữu ích cho đối chiếu; nếu bản cuối không cần nó và không có yêu cầu khác, có thể thiết kế lại để chỉ giữ bảng tiền tố.

Khi kiểm tra trực tiếp được thực hiện, mỗi truy vấn thêm chi phí theo độ dài đoạn. Tổng là `O(n + q + tổng độ dài các đoạn được kiểm tra)`. Giới hạn `n ≤ 100` giữ miền đối chiếu nhỏ trong ví dụ, nhưng chi phí thực vẫn cần được tính nếu `q` lớn.

Tổng có trị tuyệt đối không vượt `2 × 10^14`, vừa kiểu nguyên 64 bit có dấu. Các toán hạng trong phép cộng đã có kiểu đủ rộng. Công cụ tìm lỗi không thay thế việc tính cận này.

## 8. Debugger giúp xem trạng thái thay vì đoán từ đáp án cuối

Một trình gỡ lỗi thường cung cấp:

- Điểm dừng ở một dòng hoặc hàm.
- Chạy đến lần dừng tiếp theo.
- Đi qua một câu lệnh, đi vào hàm hoặc đi ra khỏi hàm.
- Xem biến, biểu thức và vùng dữ liệu.
- Xem ngăn xếp lời gọi.
- Điểm theo dõi khi một vùng hoặc biểu thức thay đổi, trong giới hạn công cụ.

Mục tiêu không phải đi từng dòng từ đầu mọi chương trình. Hãy dừng gần bước mà trạng thái bắt đầu lệch khỏi ý nghĩa đã định.

Với ví dụ tổng đoạn:

```text
Biết đầu vào nhỏ cho truy vấn [1, 1] phải trả 1.
Dừng trong query_sum khi left == right.
Xem left, right và bảng prefix.
Đối chiếu phần cần trừ: prefix[0], không phải prefix[1].
```

Bạn cần có một giá trị hoặc quan hệ dự kiến để diễn giải số đang thấy. Một biến bằng `3` tự nó không đúng hoặc sai; nó phải được so với ý nghĩa trạng thái tại thời điểm đó.

## 9. Một phiên gỡ lỗi minh họa với GDB

Trong môi trường có GCC và GDB phù hợp, có thể tạo bản có thông tin gỡ lỗi bằng lệnh minh họa:

```text
g++ -std=c++17 -O0 -g -Wall -Wextra -Wshadow -DLOCAL_CHECKS main.cpp -o main_debug
```

`-g` yêu cầu thông tin gỡ lỗi; mức tối ưu thấp thường giúp đối chiếu câu lệnh và biến dễ hơn. Tên công cụ, cờ hỗ trợ và cách gọi tệp thực thi phụ thuộc môi trường. Với IDE, bạn có thể cấu hình những mục tương ứng qua giao diện.

Một phiên lệnh GDB có thể bắt đầu như sau trong môi trường hỗ trợ cách chạy này:

```text
gdb ./main_debug
(gdb) break query_sum
(gdb) run < input.txt
(gdb) print left
(gdb) print right
(gdb) print prefix
(gdb) backtrace
(gdb) next
(gdb) continue
```

Đây là ví dụ lệnh, không phải bản ghi một lần chạy đã thực hiện. Cách chuyển hướng trong lệnh chạy và cách hiển thị container có thể phụ thuộc cấu hình GDB, hệ điều hành và bộ hỗ trợ kiểu thư viện. Nếu giao diện không hiển thị container như mong muốn, xem biến hoặc vùng dữ liệu bằng khả năng của công cụ đang dùng.

### Ý nghĩa các thao tác

| Thao tác | Mục đích |
| --- | --- |
| `break query_sum` | Dừng khi tới hàm cần quan sát |
| `print left` | Xem giá trị trong khung lời gọi hiện tại |
| `backtrace` | Xem chuỗi hàm dẫn đến vị trí đang dừng |
| `next` | Đi qua câu lệnh ở mức nguồn, không chủ động đi vào mọi hàm con |
| `step` | Đi vào lời gọi khi công cụ và thông tin nguồn cho phép |
| `continue` | Chạy tiếp tới điểm dừng hoặc kết thúc |

Nếu `q` lớn, một điểm dừng có điều kiện như “chỉ dừng khi `left == right`” giúp tập trung vào truy vấn một phần tử. Các IDE và debugger có giao diện riêng cho điều kiện đó.

Điểm theo dõi dữ liệu hữu ích khi bạn biết một biến đã bị sửa ngoài dự kiến nhưng chưa biết ai sửa. Nó có giới hạn về số lượng, loại biểu thức và hỗ trợ phần cứng; không coi nó là công cụ giám sát miễn phí cho toàn bộ mảng lớn.

## 10. Đọc ngăn xếp lời gọi và tìm trạng thái sai đầu tiên

Khi chương trình dừng do assertion, ngoại lệ hoặc lỗi được công cụ bắt, ngăn xếp lời gọi cho biết đường thực thi dẫn đến đó.

Một khung ở trong thư viện không tự có nghĩa thư viện sai. Có thể mã của bạn đã truyền một chỉ số, con trỏ hoặc miền trình lặp không hợp lệ. Hãy tìm khung gần nhất thuộc mã mình viết và kiểm tra những tiền điều kiện của lời gọi đó.

Ví dụ, lỗi xuất hiện khi đọc `prefix[right]`. Cần hỏi:

```text
right lấy từ dữ liệu nào?
Đã chuyển chỉ số đúng chưa?
Bảng có n hay n + 1 phần tử?
Có dùng dữ liệu từ test trước không?
Tham chiếu prefix còn hợp lệ không?
```

Điểm phát hiện có thể nằm sau nguyên nhân. Một lần ghi ngoài mảng trước đó có thể làm hỏng một biến khác, rồi chương trình mới dừng ở bước không liên quan về bề ngoài.

Nếu trạng thái tại chỗ dừng đã sai nhưng chưa biết lúc nào bắt đầu, chuyển điểm dừng sớm hơn hoặc thêm assertion ở ranh giới các giai đoạn. Mục tiêu là tìm lần chuyển đầu tiên từ trạng thái đúng sang sai, không chỉ quan sát giá trị sai cuối cùng.

## 11. Công cụ phát hiện lỗi bộ nhớ quan sát những gì?

Một số công cụ biên dịch có hỗ trợ AddressSanitizer. Trên các đường chạy được kiểm tra, nó có thể giúp phát hiện những lớp lỗi như:

- Đọc hoặc ghi vượt vùng bộ nhớ mà công cụ theo dõi.
- Dùng vùng nhớ sau khi đã giải phóng.
- Một số trường hợp dùng đối tượng sau khi hết vòng đời trên ngăn xếp, tùy cấu hình và hỗ trợ.
- Giải phóng không hợp lệ hoặc giải phóng lặp trong những trường hợp được theo dõi.

Phạm vi cụ thể phụ thuộc công cụ, nền tảng và cách biên dịch. Đừng diễn giải danh sách này như bảo đảm rằng mọi lần dùng sai bộ nhớ đều bị phát hiện.

### Ví dụ: thiếu một ô của bảng tiền tố

```cpp
std::vector<long long> prefix(n);
for (int i = 1; i <= n; ++i) {
    prefix[i] = prefix[i - 1] + value_at(i);
}
```

Đây là đoạn minh họa lỗi; `value_at` đại diện cho cách lấy phần tử. Bảng chỉ có chỉ số hợp lệ từ `0` đến `n - 1`, nhưng mã ghi tới `prefix[n]`. Thiết kế bảng tiền tố có ô `0` cần ít nhất `n + 1` phần tử trong quy ước này.

Cách sửa có căn cứ là đối chiếu miền chỉ số với ý nghĩa bảng, không tùy ý cộng thêm hàng trăm ô để làm báo lỗi biến mất. Sau khi sửa kích thước, vẫn cần kiểm tra khởi tạo ô `0` và công thức truy vấn.

### Không phải mọi sai chỉ số đều vượt vùng cấp phát

Nếu `vector` có `capacity` lớn hơn `size`, một truy cập ngoài `size` nhưng còn nằm trong vùng đã cấp phát có thể không bị mọi công cụ phát hiện theo cùng cách. Về giao diện, nó vẫn không phải một phần tử hợp lệ để dùng tùy ý.

Tương tự, đọc nhầm `a[2]` thay vì `a[1]` khi cả hai đều tồn tại có thể sai thuật toán nhưng không sai vùng nhớ. Cần assertion, kiểm tra độc lập hoặc debugger để tìm loại lỗi đó.

## 12. Kiểm tra hành vi không xác định và đọc dữ liệu chưa khởi tạo

UndefinedBehaviorSanitizer, trong những môi trường có hỗ trợ, theo dõi một số loại thao tác không hợp lệ như tràn số có dấu hoặc một số phép dịch, căn chỉnh và phép toán sai điều kiện. Danh sách được bật và khả năng phát hiện phụ thuộc tùy chọn và nền tảng.

Ví dụ, trong môi trường `int` 32 bit:

```cpp
int a = 1000000000;
int b = 3;
long long result = a * b;
```

Tích được thực hiện theo kiểu toán hạng trước khi gán. Một công cụ kiểm tra tràn có thể chỉ ra phép nhân, nhưng cách sửa là chọn kiểu đủ rộng trước phép tính và tính cận. Không phải cứ đổi kiểu của biến nhận là giải quyết được.

### Không gom mọi lỗi vào một công cụ

AddressSanitizer và UndefinedBehaviorSanitizer không phải bộ phát hiện tổng quát cho mọi lần đọc biến chưa khởi tạo. Có những công cụ chuyên theo dõi giá trị chưa khởi tạo trong môi trường hỗ trợ, cùng các yêu cầu biên dịch và thư viện riêng.

Đối với mã thi thông thường, những việc cơ bản vẫn cần làm:

```text
Khởi tạo biến theo ý nghĩa trạng thái.
Đọc và xử lý cảnh báo liên quan.
Kiểm tra trạng thái đọc dữ liệu khi phát triển cục bộ.
Thử các nhánh mà biến có thể chưa được gán.
```

Một bản không báo lỗi chưa chứng minh mọi biến đã được dùng đúng. Đặc biệt, dữ liệu còn từ test trước có thể là một giá trị được xác định đầy đủ về ngôn ngữ nhưng sai ý nghĩa cho test hiện tại.

Cũng không mặc định mọi chế độ sanitizer đều kết hợp được với nhau. Chọn đúng công cụ theo môi trường và câu hỏi, không ghép hàng loạt cờ chưa hiểu để mong đạt bao phủ tuyệt đối.

## 13. Tạo bản tìm lỗi và hiểu chi phí của nó

Trong môi trường GCC hoặc Clang có các hỗ trợ tương ứng, một lệnh minh họa là:

```text
g++ -std=c++17 -O1 -g -Wall -Wextra -Wshadow -fsanitize=address,undefined -fno-omit-frame-pointer main.cpp -o main_sanitize
```

Cờ và thư viện cần thiết không đồng nhất trên mọi bản cài, hệ điều hành hoặc hệ thống chấm. Nếu môi trường không hỗ trợ, dùng công cụ có sẵn phù hợp; đừng suy lỗi liên kết hoặc thiếu thư viện là lỗi thuật toán.

Bản tìm lỗi thêm theo dõi vào chương trình, nên có thể:

- Chạy chậm hơn bản thông thường.
- Dùng nhiều bộ nhớ hơn.
- Có cách bố trí bộ nhớ khác.
- Báo một lỗi sớm hơn nơi bản thông thường từng dừng.

Điều này có ích để tìm lỗi, nhưng không dùng trực tiếp số đo đó để khẳng định bản nộp sẽ TLE hoặc MLE. Khi đã sửa các vấn đề và kiểm tra kết quả, đo tài nguyên bằng cấu hình phù hợp với mục tiêu nộp.

Không xem việc bản tối ưu chạy khác bản gỡ lỗi là lý do tắt tối ưu rồi kết thúc điều tra. Dữ liệu chưa khởi tạo, UB, giả định môi trường và độ nhạy số thực là những hướng cần xem theo mã cụ thể.

Bản nộp phải giữ công việc thiết yếu và giao diện đúng khi các công cụ cục bộ đã tắt. Chạy thử chính cấu hình đó trước khi nộp.

## 14. Đọc một báo cáo lỗi theo thứ tự có ích

Một báo cáo công cụ thường có nhiều thông tin. Bạn có thể đọc theo trình tự:

1. **Loại vi phạm:** đọc vượt vùng, ghi vượt vùng, dùng sau giải phóng hay phép toán sai.
2. **Vị trí phát hiện:** dòng nguồn và thao tác đang thực hiện.
3. **Kích thước truy cập và vùng liên quan:** giúp nhận ra kiểu dữ liệu, ô mảng hoặc đối tượng.
4. **Ngăn xếp lời gọi:** đường dẫn từ mã mình đến thao tác sai.
5. **Thông tin cấp phát hoặc giải phóng nếu có:** vùng đó được tạo và hết hiệu lực ở đâu.
6. **Đầu vào tái hiện:** trạng thái nào dẫn chương trình tới đường chạy này.

Sau đó viết một câu giải thích nguyên nhân bằng ngôn ngữ của bài. Ví dụ:

```text
Bảng prefix chỉ có n ô nhưng quy ước dùng các chỉ số 0 đến n.
Lượt i = n ghi vượt vùng phần tử hợp lệ.
Cần tạo n + 1 ô và giữ đúng ý nghĩa tổng của i phần tử đầu.
```

Câu “bị lỗi ở thư viện vector” chưa đủ. Nó bỏ qua điều kiện mà mã của bạn đã vi phạm.

Ưu tiên xử lý vi phạm sớm có khả năng làm hỏng trạng thái. Nhiều báo cáo phía sau có thể là hệ quả của một lần ghi sai trước đó. Sau mỗi bản sửa, chạy lại ca để xem báo cáo nào thật sự còn tồn tại.

Không nhất thiết sửa hàng loạt lỗi cùng lúc. Giữ các thay đổi nhỏ có lý do giúp xác định nguyên nhân đã được loại và tránh làm mất cơ chế tái hiện.

## 15. Python: assertion và debugger cũng cần đúng phạm vi

Python có assertion:

```python
assert 1 <= left <= right < len(prefix)
```

Ví dụ này dùng bảng có `n + 1` ô và chỉ số truy vấn từ `1`. Điều kiện chỉ có ý nghĩa khi các quy ước đó đúng với chương trình.

Không để thao tác cần thiết trong biểu thức `assert`, vì chế độ tối ưu có thể bỏ nó. Nếu đầu vào cần được kiểm tra trong mọi cấu hình, dùng nhánh `if` và xử lý bình thường theo giao diện.

### Chỉ số âm có thể che lỗi

Với nhiều kiểu dãy Python, `a[-1]` là phần tử cuối, không phải truy cập báo lỗi ngay. Nếu bạn tính sai `left - 1` thành một giá trị âm ngoài ý định, chương trình có thể vẫn chạy và trả một số có vẻ hợp lý.

Vì vậy, việc ngôn ngữ có kiểm tra biên không thay thế kiểm tra miền chỉ số theo thuật toán. Một chỉ số hợp lệ theo giao diện Python vẫn có thể sai theo ý nghĩa của bài.

### Dùng trình gỡ lỗi

Một lựa chọn từ thư viện chuẩn là chạy chương trình qua `pdb` trong môi trường phù hợp:

```text
python -m pdb solution.py
```

Bạn có thể đặt điểm dừng, xem biến và đi từng bước theo giao diện của công cụ. Với IDE, dùng chức năng tương ứng. Cách cung cấp đầu vào cần được cấu hình rõ để dữ liệu của bài không bị nhầm với lệnh của trình gỡ lỗi.

`breakpoint()` có thể dùng để mở điểm quan sát theo cấu hình Python, nhưng không giữ một điểm dừng thủ công trong bản nộp. Chương trình chấm tự động không có người tiếp tục phiên gỡ lỗi cho bạn.

Công cụ theo dõi cấp phát Python giúp tìm nguồn dùng bộ nhớ, nhưng không phải bản tương đương đầy đủ của bộ phát hiện mọi lỗi tham chiếu hoặc một số đo toàn tiến trình. Chọn công cụ theo câu hỏi đang xét.

## 16. Kết hợp ba công cụ trong một quy trình

Với một bản tổng đoạn cho kết quả sai hoặc lỗi chạy, có thể làm:

1. Tái hiện bằng ca nhỏ, xác nhận đầu ra đúng bằng tính tay.
2. Biên dịch có cảnh báo và thông tin gỡ lỗi.
3. Đặt assertion trước các truy cập để kiểm tra miền biên.
4. Thêm đối chiếu cộng trực tiếp ở miền nhỏ nếu nghi công thức.
5. Nếu assertion dừng, xem trạng thái bằng debugger tại vị trí liên quan.
6. Nếu có dấu hiệu lỗi bộ nhớ, chạy bản có công cụ phù hợp trên cùng ca.
7. Sửa nguyên nhân đã xác nhận, chạy lại ca và các biên liên quan.
8. Kiểm tra bản chuẩn bị nộp khi các công cụ cục bộ được tắt theo cấu hình dự kiến.

Thứ tự có thể thay đổi. Một báo cáo lỗi bộ nhớ rõ ràng có thể đưa bạn thẳng tới bước sửa mà không cần phiên debugger dài. Một WA thuần công thức có thể được giải quyết bằng bất biến và đối chiếu mà không cần sanitizer.

Không dùng công cụ theo nghi thức nếu chúng không trả lời thêm câu hỏi nào. Mục tiêu là có bằng chứng đủ để hiểu và sửa lỗi, rồi hoàn thiện lời giải.

## 17. Những cách làm che lỗi hoặc tạo niềm tin sai

| Cách làm | Vấn đề | Điều chỉnh có căn cứ |
| --- | --- | --- |
| Assertion sau truy cập nguy hiểm | Lỗi có thể đã xảy ra | Kiểm tra tiền điều kiện trước thao tác |
| Tắt assertion làm bài chạy được | Có thể chỉ bỏ tín hiệu vi phạm | Kiểm tra quan hệ và nguyên nhân thất bại |
| Tăng mảng thật rộng để hết lỗi | Có thể che chỉ số sai | Chứng minh miền chỉ số cần dùng |
| Thêm log làm lỗi biến mất | Bố trí hoặc thời gian thay đổi, nguyên nhân có thể còn | Tìm UB, khởi tạo và vòng đời dữ liệu |
| Không có báo cáo nên coi mã đúng | Đường gây lỗi có thể chưa chạy, công cụ có giới hạn | Dùng ca có mục tiêu và lập luận thuật toán |
| Đo bản sanitizer rồi kết luận hiệu năng nộp | Công cụ thêm chi phí | Đo bản phù hợp sau khi kiểm tra đúng |
| Quan sát container trong debugger như một đáp án | Giá trị chưa được gắn với ý nghĩa | Đối chiếu với bất biến và ca cụ thể |
| Giữ điểm dừng thủ công trong bản nộp | Chương trình có thể chờ thao tác không có | Kiểm tra cấu hình nộp thực tế |

Sửa tốt phải giải thích được thao tác trước đây sai ở đâu và vì sao thay đổi mới phù hợp với đặc tả. “Không còn báo lỗi” là một quan sát, chưa phải toàn bộ giải thích.

## 18. Ghi lại lỗi để biến công cụ thành kinh nghiệm

Một bản ghi ngắn:

```text
Triệu chứng: sai truy vấn một phần tử.
Ca: n = 3, a = [1, 2, 3], truy vấn [1, 1].
Bằng chứng: assertion đối chiếu cho answer = 0, expected = 1.
Trạng thái: left = right = 1; prefix = [0, 1, 3, 6].
Nguyên nhân: trừ prefix[left] thay vì prefix[left - 1].
Sửa: dùng đúng tổng của phần đứng trước đoạn.
Kiểm tra lại: một phần tử, toàn dãy, đoạn ở cuối và tổng lớn.
```

Với lỗi bộ nhớ, thêm loại báo cáo, vị trí truy cập và nơi vùng nhớ được cấp hoặc hết vòng đời nếu có. Với lỗi tràn, ghi cận toán học và kiểu toán hạng, không chỉ kiểu biến nhận.

Phân biệt giả thuyết và nguyên nhân đã xác nhận. Nếu chỉ thấy bản tối ưu sai, chưa đủ để ghi “do compiler”; cần một ca và một thao tác cụ thể cho kết luận đó.

Giữ ca lỗi làm kiểm tra hồi quy. Nếu nó nằm ngoài miền của bài thật, ghi đúng rằng nó kiểm tra một giao diện khác hoặc một biến thể, không coi đó là bằng chứng lời giải gốc sai.

## 19. Bài tập tự kiểm tra

### Đề bài

**Bài 1 — Vị trí assertion.** Một chương trình đọc `a[index]` rồi mới `assert(index < n)`. Vì sao kiểm tra đó không bảo vệ lần đọc? Nếu chỉ số có dấu có thể âm, còn phải xác nhận điều gì trước khi truy cập?

**Bài 2 — Hiệu ứng phụ.** Mã dùng `assert(read_next(value))` để vừa đọc vừa kiểm tra. Điều gì có thể thay đổi khi assertion bị tắt? Hãy tách hai công việc theo cách giữ nguyên thuật toán.

**Bài 3 — Bất biến đúng vị trí.** Cửa sổ trượt có thể có tổng vượt giới hạn ngay sau khi thêm phần tử, rồi thu hẹp để trở lại hợp lệ. Assertion tổng không vượt giới hạn nên đặt trước hay sau giai đoạn nào? Vì sao thất bại ở vị trí quá sớm chưa tự chứng minh thuật toán sai?

**Bài 4 — Lỗi logic hay bộ nhớ.** Với bảng tiền tố đủ `n + 1` ô, công thức `prefix[r] - prefix[l]` trả sai cho đoạn đóng chỉ số từ `1`. Có bắt buộc sanitizer báo lỗi không? Công cụ hoặc kiểm tra nào phù hợp hơn để tìm nguyên nhân?

**Bài 5 — Kích thước bảng.** Bảng được tạo `n` ô nhưng vòng xây ghi từ `prefix[1]` đến `prefix[n]`. Nguyên nhân miền chỉ số là gì? Vì sao chỉ tăng mảng rất lớn mà không kiểm tra quy ước chưa phải cách giải thích đầy đủ?

**Bài 6 — Kiểu trung gian.** Trong môi trường `int` 32 bit, tích `1000000000 * 3` được gán vào `long long`. Công cụ báo tràn ở phép nhân. Có đủ chỉ đổi kiểu biến nhận không? Phải thay điều gì trước phép toán?

**Bài 7 — Giới hạn công cụ.** Bản có AddressSanitizer và UndefinedBehaviorSanitizer không báo lỗi trên các mẫu. Có thể kết luận mọi lần đọc biến chưa khởi tạo và mọi lỗi thuật toán đều đã được loại không? Vì sao?

**Bài 8 — Đo hiệu năng.** Bản có công cụ kiểm tra chạy chậm và dùng nhiều bộ nhớ hơn bản thông thường. Khi đánh giá khả năng nộp, cần phân biệt hai mục tiêu nào? Vì sao không dùng việc tắt công cụ để bỏ qua lỗi nó đã báo?

**Bài 9 — Python.** Một chỉ số bị tính sai thành `-1`, chương trình Python đọc phần tử cuối và không có ngoại lệ. Ngôn ngữ có kiểm tra biên đã đủ để phát hiện lỗi ý nghĩa này chưa? Nên thêm quan hệ kiểm tra nào theo bài?

### Gợi ý tự đối chiếu

1. Thao tác sai có thể xảy ra trước kiểm tra. Xác nhận chỉ số không âm và nhỏ hơn kích thước trước khi dùng, với kiểu và phép chuyển phù hợp.
2. Việc đọc có thể bị bỏ cùng biểu thức assertion. Đọc bằng câu lệnh bình thường, xử lý thất bại theo giao diện rồi assertion những quan hệ cần quan sát.
3. Đặt sau khi vòng thu hẹp đã hoàn tất nếu đó là vị trí bất biến được thiết lập. Trạng thái tạm thời trước giai đoạn ấy có thể hợp lệ với thiết kế.
4. Không. Các truy cập có thể đều trong phạm vi nhưng công thức sai nghĩa. Dùng đối chiếu cộng trực tiếp, ca một phần tử và debugger xem các tiền tố được trừ.
5. `n` ô chỉ có chỉ số `0..n - 1`, trong khi quy ước cần `0..n`. Cần `n + 1` ô và đúng ý nghĩa tổng tiền tố; tăng vô định không chứng minh mọi truy cập khác đúng.
6. Không. Cần đưa toán hạng sang kiểu đủ rộng trước khi nhân hoặc chọn kiểu rộng ngay từ đầu, sau khi tính cận tích. Biến nhận rộng không thay kiểu phép tính đã xảy ra.
7. Không. Công cụ chỉ theo dõi những loại vi phạm được hỗ trợ trên đường chạy đã thử; chúng không phải bộ phát hiện mọi giá trị chưa khởi tạo và không biết mục tiêu toán học của bài.
8. Tách tìm lỗi khỏi đo tài nguyên bản nộp. Tắt công cụ không sửa thao tác đã vi phạm; trước hết phải hiểu và loại nguyên nhân, sau đó đo cấu hình phù hợp.
9. Chưa đủ vì `-1` có ý nghĩa hợp lệ theo giao diện dãy nhưng sai miền chỉ số của thuật toán. Kiểm tra miền mong muốn, chẳng hạn `0 <= index < n`, tại vị trí thích hợp.

Assertion giúp phát hiện một quan hệ bị phá, debugger cho thấy trạng thái dẫn đến đó và công cụ bộ nhớ chỉ ra những vi phạm mà đường chạy đã bộc lộ. Kết hợp chúng với ca tái hiện và ý nghĩa thuật toán sẽ giúp bạn sửa đúng nguyên nhân, rồi xác nhận bản chuẩn bị nộp vẫn đúng và đủ tài nguyên.