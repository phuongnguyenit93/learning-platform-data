# Xây dựng lời giải vét cạn làm mốc trước khi tối ưu

Khi chưa thấy ngay thuật toán nhanh, hãy bắt đầu bằng một cách giải dễ mô tả và dễ kiểm tra: liệt kê các lựa chọn hợp lệ, đánh giá từng lựa chọn rồi lấy kết quả theo yêu cầu. Cách giải đó có thể quá chậm cho giới hạn đầy đủ nhưng vẫn hữu ích để hiểu bài và làm mốc đối chiếu.

Trong lập trình thi đấu, lời giải vét cạn không chỉ là một phương án để lấy điểm ở dữ liệu nhỏ. Nó còn giúp bạn nhận diện công việc lặp lại, tạo phản ví dụ cho ý tưởng sai và kiểm thử một lời giải đã tối ưu. Muốn dùng làm mốc đáng tin cậy, bản vét cạn phải đúng, có phạm vi chạy rõ ràng và được kiểm tra độc lập với bản nhanh.

## 1. Vét cạn nghĩa là xét những khả năng nào?

Một lời giải vét cạn thường có ba phần:

1. **Sinh các ứng viên:** mỗi ứng viên biểu diễn một lựa chọn có thể là đáp án.
2. **Kiểm tra hoặc bảo đảm tính hợp lệ:** chỉ xét lựa chọn thỏa điều kiện đề bài.
3. **Đánh giá và tổng hợp:** tính đại lượng cần tìm, đếm, kiểm tra tồn tại hoặc cập nhật giá trị tối ưu.

Ví dụ:

| Yêu cầu | Ứng viên có thể liệt kê | Cách xử lý |
|---|---|---|
| Tìm hai phần tử có tổng bằng `X` | Mọi cặp chỉ số `i < j` | Kiểm tra `a[i] + a[j] == X` |
| Tìm tổng lớn nhất của đoạn liên tiếp | Mọi cặp đầu mút `l ≤ r` | Tính tổng đoạn, lấy giá trị lớn nhất |
| Chọn một tập vật phẩm | Mọi tập con | Kiểm tra khối lượng, tính giá trị |
| Tìm thứ tự thực hiện tốt nhất | Mọi hoán vị hợp lệ | Tính chi phí của từng thứ tự |

Không nhất thiết mọi lời giải nhiều vòng lặp đều là vét cạn, và không phải mọi vét cạn đều cần duyệt tập con hoặc hoán vị. Điểm cốt lõi là xét trực tiếp không gian các lựa chọn thay vì tận dụng một cấu trúc sâu hơn để bỏ bớt việc xét.

Một số bài có giới hạn đủ nhỏ để vét cạn là lời giải cuối cùng. Với bài khác, vai trò của nó là mốc đúng đắn trên dữ liệu nhỏ trước khi tìm hướng nhanh hơn.

## 2. Ví dụ xuyên suốt: tổng lớn nhất của một đoạn không rỗng

### 2.1. Đề bài

Cho dãy `a` gồm `n` số nguyên. Hãy tìm tổng lớn nhất của một **đoạn liên tiếp không rỗng**.

Ràng buộc đầy đủ:

```text
1 ≤ n ≤ 200 000
−10⁹ ≤ a[i] ≤ 10⁹
```

Đầu vào: dòng đầu chứa `n`; dòng sau chứa `n` số nguyên. Đầu ra: một số nguyên là tổng lớn nhất cần tìm.

Ví dụ:

```text
Đầu vào
5
2 -1 4 -2 3

Đầu ra
6
```

Đoạn chứa toàn bộ dãy có tổng `2 − 1 + 4 − 2 + 3 = 6`. Không được chọn riêng các số `2, 4, 3` rồi bỏ những số âm ở giữa, vì đó không còn là một đoạn liên tiếp.

### 2.2. Mô hình trước khi viết mã

Một đoạn được xác định duy nhất bằng hai chỉ số `l, r`, với:

```text
0 ≤ l ≤ r < n
```

Đại lượng cần tính cho đoạn là:

```text
sum(l, r) = a[l] + a[l + 1] + ... + a[r]
```

Đáp án là giá trị lớn nhất của `sum(l, r)` trên mọi cặp đầu mút hợp lệ.

Điều kiện `l ≤ r` bảo đảm đoạn có ít nhất một phần tử. Nếu vô tình cho phép đoạn rỗng có tổng 0, chương trình sẽ sai khi cả dãy chỉ có số âm.

## 3. Bản trực tiếp nhất: xét mọi đoạn rồi cộng lại

Có thể dùng ba vòng lặp:

```text
best = a[0]

với l từ 0 đến n - 1:
    với r từ l đến n - 1:
        sum = 0
        với i từ l đến r:
            sum += a[i]
        best = max(best, sum)
```

### Vì sao cách này đúng?

- Mọi cặp `l, r` được sinh đều thỏa `0 ≤ l ≤ r < n`, nên biểu diễn một đoạn hợp lệ.
- Với mọi đoạn hợp lệ, vòng lặp sẽ đến đúng cặp đầu mút của đoạn đó.
- Vòng lặp trong cùng cộng chính xác tất cả phần tử của đoạn.
- Biến `best` nhận giá trị lớn nhất qua mọi đoạn đã xét, nên khi kết thúc bằng giá trị tối ưu.

Đây là một lập luận về tính đúng đắn. Nó độc lập với câu hỏi chương trình có đủ nhanh hay không.

### Chi phí ở đâu?

Có `n(n + 1) / 2` đoạn. Mỗi đoạn lại được cộng từ đầu, nên tổng số lượt cộng có bậc `O(n³)`. Công việc lặp lại nằm ở những đoạn cùng bắt đầu tại `l`: tổng `[l, r + 1]` được tính lại dù tổng `[l, r]` vừa được biết.

Bản này có thể dùng trên dữ liệu rất nhỏ để hiểu mô hình. Với giới hạn `n = 200 000`, không nên chạy nó rồi chờ xem có kịp hay không; phân tích chi phí đã cho thấy hướng đó quá lớn.

## 4. Bản vét cạn tốt hơn: giữ tổng khi mở rộng đoạn

Giữ nguyên việc xét mọi cặp đầu mút, nhưng không cộng lại phần đã biết:

```text
sum(l, r + 1) = sum(l, r) + a[r + 1]
```

Với mỗi `l`, đặt `currentSum = 0`, rồi tăng `r` dần. Mỗi bước chỉ thêm phần tử mới.

### Cài đặt C++17 dùng làm mốc

```cpp
#include <algorithm>
#include <vector>
using namespace std;

// Tiền điều kiện: a không rỗng.
long long bruteMaxSubarray(const vector<long long>& a) {
    int n = static_cast<int>(a.size());
    long long best = a[0];

    for (int left = 0; left < n; ++left) {
        long long currentSum = 0;

        for (int right = left; right < n; ++right) {
            currentSum += a[right];
            best = max(best, currentSum);
        }
    }

    return best;
}
```

Chương trình nộp theo giao diện chuẩn có thể đọc dãy rồi gọi hàm này:

```cpp
#include <iostream>
#include <vector>
using namespace std;

// Đặt định nghĩa bruteMaxSubarray ở phía trên main.
int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n;
    cin >> n;

    vector<long long> a(n);
    for (long long& x : a) {
        cin >> x;
    }

    cout << bruteMaxSubarray(a) << '\n';
    return 0;
}
```

Hai khối trên mô tả các phần của cùng một chương trình; khi ghép, giữ đủ các phần `include` cần thiết. Hàm này là bản đối chiếu cho dữ liệu nhỏ, chưa phải lời giải đáp ứng giới hạn đầy đủ.

### Vì sao bản cập nhật tổng vẫn đúng?

Khi bắt đầu một giá trị `left`, `currentSum = 0`. Sau lần thêm đầu tiên, nó bằng tổng đoạn `[left, left]`. Mỗi bước tiếp theo thêm đúng phần tử ở đầu mút phải mới, nên sau cập nhật nó bằng tổng `[left, right]`.

Mọi cặp đầu mút vẫn được xét như ở bản ba vòng lặp. Ta chỉ thay cách tính tổng của mỗi ứng viên, không thay đổi tập ứng viên.

### Độ phức tạp và kiểu số

Mỗi đoạn được xử lý bằng một lần thêm và một lần so sánh, nên thời gian là `O(n²)`. Hàm dùng `O(1)` bộ nhớ phụ ngoài mảng đầu vào; cả chương trình lưu dãy nên dùng `O(n)` bộ nhớ.

Với `n = 200 000`, vẫn có:

```text
n(n + 1) / 2 = 20 000 100 000 đoạn
```

Giảm từ bậc ba xuống bậc hai là một cải thiện lớn, nhưng vẫn chưa phù hợp với quy mô này.

Độ lớn tổng không vượt `n × 10⁹ ≤ 2 × 10¹⁴`, nên dùng `long long` theo ràng buộc đã cho. Không được để bản vét cạn tràn số rồi dùng kết quả đó để đánh giá bản nhanh.

## 5. Kiểm tra bản vét cạn trước khi dùng làm mốc

Đơn giản hơn không có nghĩa chắc chắn đúng. Bản đối chiếu vẫn có thể sai ở khởi tạo, điều kiện biên, kiểu số hoặc cách hiểu đề.

| Ca | Dãy | Đáp án | Điều cần kiểm tra |
|---|---|---:|---|
| Một phần tử âm | `[-7]` | −7 | Không cho phép đoạn rỗng; khởi tạo đúng |
| Toàn số âm | `[-4, -2, -5, -1]` | −1 | Không ép đáp án ít nhất bằng 0 |
| Đáp án ở giữa | `[-5, 4, -1, 3, -8]` | 6 | Không chỉ xét tiền tố hoặc hậu tố |
| Đáp án chạm cả hai đầu | `[2, -1, 4, -2, 3]` | 6 | Không bỏ sót đoạn toàn dãy |
| Nhiều đoạn cùng tốt | `[0, 0, 0]` | 0 | Không giả định nghiệm tối ưu duy nhất |
| Tổng lớn | `[1000000000, 1000000000, 1000000000]` | 3000000000 | Kiểu số đủ rộng |

Với dãy ngắn, có thể liệt kê tay mọi đoạn để đối chiếu. Đừng chỉ kiểm tra đầu ra của bản vét cạn với đầu ra của bản nhanh: nếu cả hai cùng mắc một giả định sai, chúng vẫn có thể khớp.

Nên giữ các ca được xác minh thủ công thành một bộ kiểm thử nhỏ dùng lại sau mỗi lần sửa. Nếu đề thay đổi điều kiện, chẳng hạn cho phép đoạn rỗng, phải cập nhật cả mô hình, bản đối chiếu và đáp án kiểm thử.

## 6. Dùng bản vét cạn để tìm đường tối ưu

Hãy hỏi công việc nào đang được làm lại, thông tin nào đủ để thay thế nhiều ứng viên hoặc có thể xử lý theo thứ tự nào.

Trong bài tổng đoạn, bản `O(n²)` xét mọi đoạn kết thúc tại một vị trí. Để tìm giá trị tốt nhất, không nhất thiết phải giữ riêng tổng của tất cả các đoạn ấy.

Đặt:

```text
endBest[i] = tổng lớn nhất của một đoạn không rỗng kết thúc đúng tại i
```

Một đoạn kết thúc ở `i` chỉ có hai khả năng về cách hình thành:

- Bắt đầu mới ở `i`, tổng là `a[i]`.
- Kéo dài một đoạn kết thúc ở `i - 1`, tổng tốt nhất là `endBest[i - 1] + a[i]`.

Do đó:

```text
endBest[0] = a[0]
endBest[i] = max(a[i], endBest[i - 1] + a[i])
```

Đáp án là giá trị lớn nhất của `endBest[i]` qua mọi vị trí. Chỉ cần giữ trạng thái của vị trí trước, nên có thể cài đặt như sau:

```cpp
#include <algorithm>
#include <vector>
using namespace std;

// Tiền điều kiện: a không rỗng.
long long fastMaxSubarray(const vector<long long>& a) {
    long long endingHere = a[0];
    long long best = a[0];

    for (int i = 1; i < static_cast<int>(a.size()); ++i) {
        endingHere = max(a[i], endingHere + a[i]);
        best = max(best, endingHere);
    }

    return best;
}
```

Hàm nhanh chạy trong `O(n)` thời gian, dùng `O(1)` bộ nhớ phụ ngoài dữ liệu đầu vào. Lập luận chuyển trạng thái cho biết vì sao chỉ giữ tổng tốt nhất ở vị trí trước là đủ: mọi đoạn được kéo dài đều cộng cùng `a[i]`, nên đoạn có tổng nhỏ hơn không thể tạo kết quả lớn hơn khi kéo dài tới cùng vị trí.

Bản vét cạn giúp phát hiện cấu trúc và kiểm tra bản nhanh, nhưng không thay thế lập luận này. Việc hai bản khớp trên nhiều đầu vào hữu hạn chưa phải chứng minh cho mọi đầu vào hợp lệ.

## 7. So sánh tự động trên dữ liệu nhỏ

Kiểm thử đối chiếu là chạy hai cách giải trên cùng đầu vào rồi so sánh kết quả. Ở đây, ta dùng bản vét cạn dễ kiểm tra làm kết quả tham chiếu cho bản nhanh trên dữ liệu nhỏ.

### 7.1. Quy trình

```text
Tạo một dãy nhỏ hợp lệ
Tính expected bằng bản vét cạn
Tính actual bằng bản nhanh
Nếu khác nhau:
    lưu đầu vào và hai kết quả
    dừng để điều tra
Nếu giống nhau:
    thử ca tiếp theo
```

Dùng một hạt giống ngẫu nhiên cố định giúp tái hiện chuỗi ca sinh ra trong cùng cách chạy. Quan trọng hơn, khi phát hiện khác biệt, hãy lưu trực tiếp đầu vào gây lỗi để không phụ thuộc vào việc tái sinh.

### 7.2. Mã kiểm thử minh họa

Đặt hai hàm `bruteMaxSubarray` và `fastMaxSubarray` ở phía trên phần `main` sau, rồi chạy như một chương trình kiểm thử riêng:

```cpp
#include <iostream>
#include <random>
#include <vector>
using namespace std;

// Giữ cả định nghĩa hai hàm và các include mà chúng cần.
int main() {
    mt19937 rng(2026);
    uniform_int_distribution<int> sizeDist(1, 12);
    uniform_int_distribution<int> valueDist(-10, 10);

    for (int test = 1; test <= 10000; ++test) {
        int n = sizeDist(rng);
        vector<long long> a(n);
        for (long long& x : a) {
            x = valueDist(rng);
        }

        long long expected = bruteMaxSubarray(a);
        long long actual = fastMaxSubarray(a);

        if (expected != actual) {
            cout << "Mismatch at test " << test << '\n';
            cout << n << '\n';
            for (long long x : a) {
                cout << x << ' ';
            }
            cout << '\n';
            cout << "brute = " << expected << '\n';
            cout << "fast = " << actual << '\n';
            return 1;
        }
    }

    cout << "No mismatch in generated tests\n";
    return 0;
}
```

Đây là mã phục vụ kiểm thử cục bộ. Những dòng thông báo và cách sinh dữ liệu không thuộc chương trình nộp theo giao diện của đề.

Số lượng 10 000 là một lựa chọn minh họa, không phải ngưỡng bảo đảm tính đúng. Với `n ≤ 12`, chi phí bản bậc hai nhỏ; với `n = 200 000`, không được dùng cùng chiến lược chạy vét cạn trên mọi ca.

### 7.3. Ngẫu nhiên cần được bổ sung bằng ca có chủ đích

Miền giá trị `[-10, 10]` giúp tạo nhiều dãy có tổng âm, dương và bằng 0, nhưng không kiểm tra được mọi vấn đề về số lớn. Cần thêm các ca gần giới hạn giá trị để phát hiện tràn số.

Ngoài ra, có thể kiểm tra vét cạn toàn bộ các dãy trong một miền rất nhỏ, chẳng hạn độ dài từ 1 đến 6 với phần tử thuộc `{-1, 0, 1}`. Khi đó, bạn biết đã bao phủ toàn bộ miền nhỏ được chọn; vẫn chưa bao phủ mọi dữ liệu của đề.

Mục tiêu là tăng khả năng tìm lỗi bằng nhiều nguồn kiểm thử: ca thủ công, miền nhỏ đầy đủ, ca ngẫu nhiên và ca giá trị biên.

## 8. Khi hai lời giải khác nhau, cần làm gì?

Sự khác biệt là bằng chứng có lỗi hoặc có sự bất đồng về mô hình; chưa đủ để khẳng định bản nhanh luôn là bên sai.

1. **Lưu đầu vào gây khác biệt.** Ghi cả hai kết quả và phiên bản mã liên quan.
2. **Tính tay nếu dữ liệu đủ nhỏ.** Liệt kê đối tượng hợp lệ hoặc dùng một lập luận độc lập để xác định kết quả đúng.
3. **Kiểm tra bản vét cạn.** Xem có bỏ sót ứng viên, cộng sai hoặc tràn số không.
4. **Kiểm tra trạng thái của bản nhanh.** Xem ý nghĩa của mỗi biến còn đúng sau từng bước không.
5. **Sửa một nguyên nhân đã xác định rồi chạy lại.** Giữ ca gây lỗi trong bộ kiểm thử hồi quy.

Nếu đầu vào còn khó đọc, hãy thu nhỏ phản ví dụ: thử bỏ bớt phần tử hoặc thay số bằng giá trị đơn giản hơn, nhưng chỉ giữ thay đổi nếu đầu vào vẫn hợp lệ và hai bản vẫn khác nhau.

Ví dụ, một lỗi khởi tạo đáp án bằng 0 có thể được rút về dãy `[-1]`. Ca một phần tử đó giải thích vấn đề rõ hơn một dãy ngẫu nhiên dài có nhiều số âm.

Không xóa ca lỗi chỉ vì chương trình đã được sửa. Nó là bằng chứng hữu ích để tránh đưa lỗi cũ trở lại trong lần chỉnh sửa sau.

## 9. Giới hạn của việc dùng vét cạn làm mốc

### Hai bản có thể cùng hiểu sai đề

Nếu cả hai cho phép đoạn rỗng, chúng sẽ cùng trả 0 cho dãy toàn âm. Vì vậy, phải xác minh mô hình và một số ca bằng tay trước khi tin vào sự khớp nhau.

### Hai bản có thể chia sẻ cùng một lỗi cài đặt

Dùng chung một hàm kiểm tra sai, một phép tính tràn số hoặc cùng một cách chuyển chỉ số có thể che giấu lỗi. Bản đối chiếu nên ưu tiên sự trực tiếp và rõ nghĩa hơn việc tái sử dụng tối đa mã của bản nhanh.

### Dữ liệu nhỏ có thể không kích hoạt lỗi ở giới hạn lớn

Kiểm thử đối chiếu trên dãy ngắn chưa đo được hiệu năng đầy đủ, bộ nhớ đỉnh hoặc một số lỗi chỉ xuất hiện ở giá trị lớn. Sau khi đối chiếu nhỏ, cần kiểm thử bản nhanh riêng trên dữ liệu lớn hợp lệ và kiểm tra các giá trị biên.

### Một số bài không có kết quả văn bản duy nhất

Nếu đề cho phép in bất kỳ cấu hình hợp lệ nào, hai kết quả khác nhau chưa chắc có lỗi. Cần kiểm tra tính hợp lệ và giá trị mục tiêu thay vì so sánh chuỗi đầu ra nguyên văn.

Ví dụ, nếu bài yêu cầu in đầu mút của một đoạn tối ưu, có thể có nhiều đoạn cùng tổng tốt nhất. Bộ kiểm thử phải kiểm tra đoạn được in hợp lệ và đạt giá trị tối ưu do bản vét cạn tính, trừ khi đề còn quy định cách phá hòa.

### Không phải lúc nào cũng có bản vét cạn đơn giản

Một số bài có cấu trúc khiến việc sinh và kiểm tra toàn bộ ứng viên cũng khó. Khi đó, vẫn có thể đối chiếu trên một lớp dữ liệu đặc biệt có đáp án biết trước hoặc dùng những tính chất phải luôn đúng. Không cần ép một bản vét cạn phức tạp đến mức khó kiểm tra hơn cả lời giải chính.

## 10. Chọn điểm dừng hợp lý

Xây dựng mốc không có nghĩa phải viết một chương trình chậm cho mọi bài trong cuộc thi. Nếu hướng giải trực tiếp đã rõ và bạn có lập luận đúng, có thể chỉ mô tả bản vét cạn trên giấy rồi tập trung vào lời giải đủ nhanh.

Khi đang học một kỹ thuật mới, gặp lỗi khó xác định hoặc chưa tin vào phép chuyển trạng thái, một bản đối chiếu nhỏ thường mang lại nhiều giá trị. Hãy giới hạn kích thước dữ liệu để nó hoàn thành nhanh và giúp điều tra thuận tiện.

Có thể ghi rõ phạm vi sử dụng ngay cạnh hàm hoặc trong chương trình kiểm thử:

```text
Bản brute: chỉ dùng đối chiếu với n nhỏ do bộ sinh kiểm soát.
Bản fast: dùng cho giới hạn đầy đủ sau khi phân tích và kiểm thử.
```

Đừng nộp nhầm bản vét cạn lên dữ liệu lớn, cũng đừng tối ưu bản đối chiếu quá mức đến khi mất tính dễ kiểm tra.

## 11. Tự kiểm tra

1. Trong bài tổng đoạn, vì sao dùng hai vòng lặp chọn `l, r` với `l ≤ r` bao phủ đúng mọi đoạn không rỗng?
2. Bản ba vòng lặp và bản giữ tổng khi tăng `r` xét cùng các đoạn. Điều gì làm độ phức tạp giảm?
3. Tại sao khởi tạo `best = 0` không đúng cho bài này?
4. Hai lời giải khớp trên 10 000 ca nhỏ có đủ chứng minh chúng đúng với mọi dữ liệu không?
5. Nếu hai lời giải in hai đoạn tối ưu khác nhau nhưng cùng tổng, có thể kết luận có lỗi không?
6. Sau khi sửa được một ca làm hai chương trình khác nhau, tại sao nên giữ ca đó?

### Gợi ý đối chiếu

1. Mỗi đoạn có duy nhất một đầu trái và một đầu phải thỏa điều kiện. Các vòng lặp sinh tất cả và chỉ những cặp như vậy.
2. Bản giữ tổng tái sử dụng tổng `[l, r - 1]`, nên mỗi đoạn mới chỉ cần thêm một phần tử thay vì cộng lại toàn bộ đoạn.
3. Đoạn phải không rỗng. Nếu mọi phần tử âm, tổng tối ưu cũng âm; số 0 không phải giá trị của một đoạn hợp lệ trong trường hợp đó.
4. Không. Kiểm thử hữu hạn giúp tìm lỗi và tăng mức tin cậy, nhưng cần lập luận đúng đắn; còn phải kiểm tra các giới hạn mà miền nhỏ chưa bao phủ.
5. Không nếu đề cho phép bất kỳ đoạn tối ưu nào. Cần xác minh đầu mút, tổng và yêu cầu xử lý khi có nhiều đáp án.
6. Ca đó kiểm tra lại đúng nguyên nhân từng gây lỗi và giúp phát hiện nếu lỗi xuất hiện trở lại sau một lần thay đổi.

## 12. Bài thực hành

Hãy cố ý sửa hàm nhanh bằng cách khởi tạo `best = 0`, giữ nguyên các phần khác. Trước khi chạy kiểm thử, tự dự đoán một đầu vào làm nó sai và tính tay đáp án.

Sau đó dùng bản vét cạn đối chiếu, thu nhỏ ca sai nếu cần, rồi sửa lại hàm nhanh. Ghi ba điều: điều kiện đề đã bị vi phạm trong cách nghĩ, ca kiểm thử tối giản và lý do khởi tạo đúng phải dựa trên một đoạn không rỗng.

Ở bài luyện tiếp theo, thử ghi một mô tả vét cạn ngắn trước khi tối ưu: **ứng viên là gì, kiểm tra hợp lệ ra sao, đánh giá thế nào, chi phí bao nhiêu**. Bốn dòng ấy giúp giữ nguyên mục tiêu đúng khi bạn thay đổi cách tính để đáp ứng giới hạn thời gian và bộ nhớ.