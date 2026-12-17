# Nhận diện trường hợp giá trị âm làm mất điều kiện áp dụng

Nhiều thuật toán cửa sổ trượt theo tổng dùng một tiền đề quan trọng: thêm phần tử không làm tổng giảm, còn bỏ phần tử không làm tổng tăng. Tiền đề ấy đúng với dãy không âm. Khi số âm được phép xuất hiện, một cửa sổ đang quá lớn có thể trở lại hợp lệ sau khi mở rộng; một cửa sổ đang thiếu tổng có thể đạt yêu cầu sau khi thu hẹp.

Điều cần nhận diện là **bước suy luận nào đã mất căn cứ**, không chỉ sự xuất hiện của dấu âm trong đầu vào. Cửa sổ kích thước cố định vẫn cộng, trừ đúng với số âm. Tìm cặp trên dãy đã sắp vẫn có thể dùng hai con trỏ dù các giá trị âm. Chỉ những hướng dựa vào một tính đơn điệu không còn đúng mới cần được thay đổi.

Bài học tập trung vào cách tạo phản ví dụ, kiểm tra giả thiết của cửa sổ biến đổi và chọn mô hình thay thế. Ví dụ chính là đoạn dài nhất có tổng không vượt S, được giải lại bằng tổng tiền tố và tìm kiếm trên một dãy cực đại tiền tố đơn điệu.

## 1. Viết rõ tính chất mà mã đang dựa vào

Với đoạn đóng `[left,right]`, đặt:

```text
sum(left,right) = a[left] + ... + a[right].
```

Khi mọi `a[i] ≥ 0`:

```text
Mở rộng phải: sum(left,right+1) ≥ sum(left,right).
Bỏ phần tử trái: sum(left+1,right) ≤ sum(left,right).
```

Hai quan hệ có vai trò khác nhau:

- Bỏ trái có thể đưa một tổng vượt giới hạn trở lại hợp lệ.
- Mở rộng phải không cứu được một đầu trái đã bị loại vì tổng quá lớn.

Quan hệ thứ hai giải thích vì sao đầu trái không phải quay lại. Nếu chỉ biết thao tác bỏ trái đôi khi làm tổng nhỏ hơn, chưa đủ để kết luận có thể bỏ vĩnh viễn mọi vị trí đã đi qua.

Với số âm:

```text
Thêm -5 làm tổng giảm 5.
Bỏ -5 làm tổng tăng 5.
```

Cả hai hướng quen thuộc đều có thể đảo. Dữ liệu hợp lệ có số âm phải được xét ngay trong chứng minh trước khi dùng khuôn cửa sổ theo tổng.

## 2. Phản ví dụ nhỏ cho đoạn dài nhất có tổng không vượt S

Xét yêu cầu: tìm đoạn liên tiếp không rỗng dài nhất có tổng không vượt S, hoặc trả 0 nếu không có.

Một khuôn dành cho dãy không âm:

```text
Thêm a[right] vào tổng.
Trong khi tổng > S:
    Bỏ a[left].
    Tăng left.
Cập nhật độ dài tốt nhất.
```

Thử biến thể có số âm:

```text
a = [4, -1]
S = 3.
```

Quá trình:

| Bước | Cửa sổ trước thu hẹp | Tổng | Quyết định |
| --- | --- | --- | --- |
| Thêm 4 | `[4]` | 4 | Tổng vượt 3, bỏ vị trí đầu |
| Thêm -1 | `[-1]` | -1 | Hợp lệ, độ dài 1 |

Nhưng cả dãy `[4,-1]` có tổng 3, độ dài 2. Thuật toán đã bỏ đầu trái 0 khi chưa thấy phần tử âm sẽ giúp nó trở lại hợp lệ.

Phát biểu sai là:

> Một đầu trái đang tạo tổng vượt S sẽ tiếp tục không hợp lệ ở mọi đầu phải lớn hơn.

Khi có số âm, phát biểu ấy không đúng. Lỗi nằm ở việc loại ứng viên, không phải công thức cộng tổng hiện tại.

Đây là một phản ví dụ cho **bài cho phép số âm**. Nó không phải dữ liệu hợp lệ để bác bỏ một lời giải mà đề gốc bảo đảm mọi phần tử không âm. Khi dùng test, phải ghi đúng phạm vi đang kiểm tra.

## 3. Vấn đề không chỉ là một ca đặc biệt

Với đầu phải cố định, dãy không âm có một tính chất thuận tiện: nếu `[left,right]` hợp lệ theo tổng không vượt S, mọi đoạn ngắn hơn bằng cách tăng left cũng hợp lệ. Những đầu trái hợp lệ tạo một đoạn cuối của miền chỉ số.

Số âm có thể phá cả hình dạng ấy. Xét:

```text
a = [-3, 4, -3]
right = 2
S = 0.
```

Các lựa chọn đầu trái:

```text
left = 0: tổng -2, hợp lệ.
left = 1: tổng  1, không hợp lệ.
left = 2: tổng -3, hợp lệ.
```

Tập đầu trái hợp lệ là `{0,2}`, không phải một đoạn chỉ số liên tiếp. Một biến left duy nhất không thể đại diện cho tất cả bằng câu “mọi đầu trái từ left tới right đều hợp lệ”.

Điều này làm hỏng cả công thức đếm `right-left+1` nếu dùng nguyên khuôn. Với right = 2, số đoạn hợp lệ là 2, không thể suy bằng cách lấy mọi đầu trái từ một biên sớm nhất đến right.

Không thể sửa tổng quát bằng cách bỏ một nhánh nhỏ dành cho số âm đầu tiên hoặc chỉ cho left lùi một bước. Nguồn vấn đề là tập ứng viên và hướng thay đổi không còn có cấu trúc mà thuật toán cũ cần.

## 4. Phản ví dụ cho đoạn ngắn nhất có tổng ít nhất T

Khuôn thường dùng với dãy không âm và T dương:

```text
Thêm phần tử phải.
Trong khi tổng ≥ T:
    Cập nhật độ dài nhỏ nhất.
    Bỏ phần tử trái.
```

Nó dừng thu hẹp khi tổng không đủ, dựa vào việc bỏ thêm số không âm không thể làm tổng tăng để đạt lại T.

Với:

```text
a = [1, -1, 5]
T = 5,
```

khi gặp phần tử cuối, tổng toàn cửa sổ là 5. Thuật toán ghi độ dài 3 rồi bỏ số 1, tổng xuống 4 và dừng.

Nhưng nếu bỏ tiếp số -1, tổng tăng thành 5, tạo đoạn `[5]` dài 1. Cách dừng “đang thiếu thì không thu hẹp tiếp” đã bỏ mất đáp án tốt hơn.

Đây là một cơ chế khác với bài dài nhất: ở đó một đầu trái bị bỏ có thể trở lại hợp lệ sau khi mở rộng; ở đây việc bỏ một giá trị âm có thể giúp một cửa sổ đang thiếu trở lại hợp lệ.

Cần kiểm tra từng mục tiêu, không chỉ nói chung “hai con trỏ không dùng được”. Vị trí cập nhật đáp án và lý do dừng vòng thu hẹp là các phần của chứng minh.

## 5. Trường hợp tìm tổng đúng và đếm số đoạn

Ngay cả trên dãy không âm, tìm hoặc đếm tổng **đúng bằng S** cần xử lý cẩn thận hơn điều kiện không vượt S. Số 0 có thể tạo nhiều đầu trái cùng một tổng.

Ví dụ:

```text
a = [0, 0]
S = 0.
```

Có ba đoạn không rỗng tổng 0. Một khuôn chỉ ghi một cửa sổ ở mỗi đầu phải sẽ đếm thiếu nếu chưa quản lý số lựa chọn đầu trái.

Khi có số âm, tổng có thể tăng rồi giảm nhiều lần; điều kiện bằng S không tự có một đoạn đầu trái đơn điệu. Ví dụ `[-3,4,-3]` cho nhiều tổng biến đổi không theo thứ tự chỉ số.

Một lời giải thay thế tự nhiên là tổng tiền tố. Gọi:

```text
P[0] = 0.
P[r] = tổng r phần tử đầu.
Tổng đoạn nửa mở [l,r) = P[r] − P[l].
```

Điều kiện tổng đúng S tương đương:

```text
P[l] = P[r] − S, với l < r.
```

Quét r và lưu tần suất các tiền tố trước r có thể đếm các đoạn, không cần mọi phần tử không âm. Truy vấn tần suất trước khi thêm P[r] để không đếm đoạn rỗng khi S = 0.

Đây là một mô hình khác: đơn điệu của tổng cửa sổ được thay bằng quan hệ đại số và việc quản lý các tiền tố đã xuất hiện. Cách lưu tần suất, cận thời gian và kiểu số vẫn cần được phân tích.

## 6. Những thao tác vẫn đúng với số âm

| Bài hoặc thao tác | Có bị dấu âm tự động làm sai không? | Lý do |
| --- | --- | --- |
| Tổng cửa sổ đúng độ dài k | Không | Cộng phần tử vào, trừ phần tử ra là đồng nhất thức |
| Tổng đoạn bằng hiệu tiền tố | Không | Tổng hữu hạn vẫn tuân theo công thức đại số |
| Hai con trỏ tìm cặp trên dãy đã sắp | Không | Bất đẳng thức dựa vào thứ tự giá trị |
| Cửa sổ không quá K giá trị phân biệt | Không | Thêm, bỏ thay số loại theo tập giá trị, không theo dấu |
| Thu hẹp khi tổng vượt giới hạn | Có thể | Loại đầu trái cần tổng không thể giảm khi mở rộng |
| Dừng thu hẹp khi tổng thiếu ngưỡng | Có thể | Bỏ số âm có thể làm tổng tăng |

Ví dụ tìm cặp trên dãy không giảm b:

```text
Nếu b[left] + b[right] < S,
thì với mọi j ≤ right còn xét:
b[left] + b[j] ≤ b[left] + b[right] < S.
```

Có thể bỏ left vì mọi cặp dùng nó còn lại đều quá nhỏ. Bất đẳng thức đúng cả khi b[left] âm. Cái cần là dãy được sắp theo giá trị, không phải các giá trị dương.

Đừng thêm yêu cầu không âm vào mọi bài hai con trỏ. Hãy tìm đúng nguồn đơn điệu của phép loại ứng viên đang dùng.

## 7. Sắp dãy không sửa được bài đoạn theo thứ tự gốc

Nếu có số âm làm tổng cửa sổ mất đơn điệu, một ý tưởng sai là sắp dãy rồi giải cùng bài đoạn liên tiếp.

Sắp giữ các giá trị và số lần xuất hiện, nhưng thay quan hệ kề nhau. Một đoạn của dãy đã sắp có thể không tương ứng đoạn nào trong dãy ban đầu.

Ví dụ:

```text
Dãy gốc: [4, -3, 4].
Dãy đã sắp: [-3, 4, 4].
```

Hai số 4 không kề nhau trong dãy gốc nhưng kề nhau sau sắp. Với tổng, độ dài hoặc cấu trúc đoạn, tập ứng viên đã đổi.

Giữ chỉ số gốc giúp nhận diện từng phần tử, nhưng không biến mọi nhóm liên tiếp theo thứ tự mới thành đoạn liên tiếp cũ. Một phép biến đổi cần chứng minh bảo toàn yêu cầu, không chỉ tạo dữ liệu thuận tiện cho thuật toán muốn dùng.

Tìm cặp không thứ tự có thể cho phép sắp; bài đoạn liên tiếp thường cần giữ thứ tự. Hai loại đầu ra khác nhau phải được phân tích riêng.

## 8. Thay thế đúng bài dài nhất bằng tổng tiền tố

### Đặc tả minh họa tự chứa

Cho n số nguyên, có thể âm. Tìm độ dài lớn nhất của một đoạn không rỗng có tổng không vượt S. Nếu không có, in 0.

```text
1 ≤ n ≤ 200000
|a[i]| ≤ 10^9
|S| ≤ 10^14
```

Đầu vào gồm `n S`, tiếp theo n số. Đầu ra một số nguyên là độ dài lớn nhất.

```text
Đầu vào:
2 3
4 -1

Đầu ra:
2
```

S có thể âm. Không dùng tổng rỗng 0 làm một ứng viên hợp lệ khi S âm; giá trị 0 đầu ra chỉ biểu diễn không có đoạn không rỗng đạt điều kiện theo đặc tả.

Đặt tiền tố P như trên. Với một đầu phải r theo quy ước nửa mở, cần tìm l thỏa:

```text
0 ≤ l < r.
P[r] − P[l] ≤ S.
```

Tương đương:

```text
P[l] ≥ P[r] − S.
```

Để đoạn dài nhất tại r, cần **chỉ số l nhỏ nhất** trong những tiền tố trước r đạt ngưỡng đó. Bài không yêu cầu tiền tố có giá trị lớn nhất, mà yêu cầu vị trí sớm nhất có giá trị đủ lớn.

P không được bảo đảm sắp, nên không tìm nhị phân trực tiếp trên dãy P. Bước tiếp theo tạo một dãy mới có tính đơn điệu được chứng minh.
## 9. Tạo cực đại tiền tố để tìm chỉ số sớm nhất

Định nghĩa một bảng mới:

```text
M[i] = max(P[0], P[1], ..., P[i]).
```

M không giảm theo i, dù P có thể tăng giảm tùy ý. Khi thêm một phần tử vào tập lấy max, giá trị lớn nhất không thể giảm:

```text
M[i] = max(M[i−1], P[i]).
```

Với một ngưỡng X, xét chỉ số l đầu tiên có:

```text
M[l] ≥ X.
```

Nếu l = 0, có ngay P[0] = M[0] đạt ngưỡng. Nếu l > 0, do nó là vị trí đầu tiên:

```text
M[l−1] < X và M[l] ≥ X.
```

Giá trị mới làm M đạt ngưỡng chỉ có thể là P[l], nên `P[l] ≥ X`. Mọi chỉ số trước l có tiền tố nhỏ hơn X, vì cực đại của chúng còn nhỏ hơn X.

Vậy:

> Vị trí đầu tiên M đạt ngưỡng chính là vị trí sớm nhất mà P đạt ngưỡng ấy.

Có thể tìm vị trí này bằng lower bound trên M. Với đầu phải r, chỉ tìm trong các chỉ số `0..r−1` để giữ đoạn không rỗng và không dùng tiền tố tương lai.

### M giữ thông tin gì và không giữ gì?

M giữ đủ thông tin để hỏi **khi nào một ngưỡng lần đầu được đạt**. Nó không giữ toàn bộ các giá trị hoặc tần suất của P.

Không dùng hiệu M thay cho hiệu P để tính tổng đoạn. Với `[4,-1]`:

```text
P = [0,4,3].
M = [0,4,4].
```

Tổng cả dãy là `P[2]-P[0] = 3`, còn `M[2]-M[0] = 4` không phải tổng ấy. Biến đổi sang M chỉ phục vụ tìm vị trí, không thay đồng nhất thức tổng tiền tố.

Cũng không suy số tiền tố đạt ngưỡng từ số ô M đạt ngưỡng: sau khi một cực đại được lập, nhiều ô M có thể giữ giá trị đó dù các P tương ứng thấp hơn ngưỡng. Muốn đếm phải giữ thông tin khác.

## 10. Cài đặt O(n log n) cho dãy có số âm

```cpp
#include <algorithm>
#include <cstdint>
#include <iostream>
#include <vector>

int main() {
    std::ios::sync_with_stdio(false);
    std::cin.tie(nullptr);

    int n;
    std::int64_t limit;
    if (!(std::cin >> n >> limit)) {
        return 0;
    }

    std::vector<std::int64_t> prefix(n + 1, 0);
    std::vector<std::int64_t> maximum(n + 1, 0);

    for (int i = 1; i <= n; ++i) {
        std::int64_t value;
        std::cin >> value;
        prefix[i] = prefix[i - 1] + value;
        maximum[i] = std::max(maximum[i - 1], prefix[i]);
    }

    int best = 0;
    for (int right = 1; right <= n; ++right) {
        std::int64_t threshold = prefix[right] - limit;
        auto search_end = maximum.begin() + right;
        auto it = std::lower_bound(maximum.begin(), search_end, threshold);

        if (it != search_end) {
            int left = static_cast<int>(it - maximum.begin());
            best = std::max(best, right - left);
        }
    }

    std::cout << best << '\n';
    return 0;
}
```

### Giới hạn của miền tìm kiếm

Với right là chỉ số tiền tố r, `search_end = begin()+right` tạo miền nửa mở `[0,r)`. P[r] không được dùng làm tiền tố trái của chính nó.

Nếu không có phần tử M đạt ngưỡng trong miền này, không có đầu trái trước r tạo đoạn hợp lệ. Chương trình không cập nhật best cho r đó.

Bảng maximum khởi tạo ô 0 bằng 0 vì P[0] = 0. Các ô sau được tính bằng max của phần đã xây, không phải giữ 0 như một đáp án giả. Giá trị 0 có vai trò thật là tiền tố rỗng ở chỉ số 0, có thể làm đầu trái cho đoạn bắt đầu từ phần tử đầu.

Nếu S âm và mọi phần tử dương, không có đoạn hợp lệ. Chương trình trả 0 theo giao diện, không coi đoạn rỗng là một đoạn thỏa bất đẳng thức.

### Phục hồi chỉ số nếu đề yêu cầu

Khi `right-left` tốt hơn best, có thể lưu cặp tiền tố `(left,right)`. Nó tương ứng đoạn đầu vào từ vị trí `left+1` đến `right` theo chỉ số bắt đầu từ 1 và tính cả hai đầu.

Nếu nhiều đoạn cùng dài và đề có quy tắc hòa, cập nhật cặp chỉ số theo đúng quy tắc ấy. Không mặc định mọi cách lấy max tự chọn được đầu trái hoặc đầu phải mong muốn.

## 11. Chứng minh lời giải thay thế

### Mỗi cập nhật best đến từ một đoạn hợp lệ

Tìm kiếm trả l đầu tiên có `M[l] ≥ P[r]-S`. Theo tính chất đã chứng minh, `P[l] ≥ P[r]-S`. Do đó:

```text
P[r] − P[l] ≤ S.
```

Vì l < r, đoạn không rỗng và có độ dài r−l. Không có ứng viên giả do tiền tố hiện tại hoặc tương lai.

### Đoạn được tìm dài nhất cho mỗi đầu phải

Mọi đầu trái hợp lệ phải thỏa `P[l] ≥ P[r]-S`. Lower bound trên M trả vị trí nhỏ nhất có thể thỏa ngưỡng ở P. Vì r cố định, giảm l làm độ dài r−l tăng, nên đầu trái đó cho đoạn dài nhất kết thúc tại r.

Nếu không tìm được, cực đại của mọi tiền tố trước r đều thấp hơn ngưỡng, nên không có đầu trái hợp lệ cho r.

### Mọi đoạn đều được bao phủ bởi một đầu phải

Mỗi đoạn không rỗng có đúng một chỉ số tiền tố phải r trong `1..n`. Chương trình xét mọi r và lấy độ dài lớn nhất của từng r. Vì mỗi giá trị được xét là hợp lệ và không bỏ độ dài tốt nhất cho bất kỳ r nào, best cuối cùng là đáp án toàn cục.

Chứng minh không dùng dấu của a[i]. Tính đơn điệu cần cho tìm nhị phân được tạo từ phép lấy cực đại, không phải giả định P đã có thứ tự.

## 12. Tài nguyên và số học của mô hình thay thế

Xây P và M tốn O(n). Mỗi trong n đầu phải tìm lower bound trên tối đa n phần tử, tốn O(log(n+1)) trong `vector`. Tổng thời gian:

```text
O(n log(n+1)).
```

Hai bảng n+1 phần tử dùng O(n) dữ liệu. Không cần lưu thêm dãy gốc nếu chỉ phục vụ tính này. Bộ nhớ phụ ngoài các bảng và bộ đệm là hằng số.

Có thể xử lý trực tuyến theo từng phần tử: giữ tổng tiền tố hiện tại, tìm trên phần M đã có, rồi thêm cực đại mới. Cách đó bỏ nhu cầu giữ toàn bộ P, nhưng vẫn phải giữ M theo n; không tự trở thành O(1) bộ nhớ.

### Cận số nguyên

Với các giới hạn ở mục 8:

```text
|P[i]| ≤ 200000 × 10^9 = 2 × 10^14.
|P[r] − S| ≤ 3 × 10^14.
```

Các giá trị vừa kiểu số nguyên có dấu 64 bit. M cũng là một trong những tổng tiền tố đã có, nên không phát sinh giá trị số lớn hơn cận ấy.

Một lần tìm kiếm nhị phân đúng hình thức nhưng chạy trên dữ liệu tiền tố đã tràn sẽ không còn giải bài toán gốc. Tính kiểu của toán hạng trước phép cộng, trừ và tính cận theo tổng số phần tử, không chỉ từng số riêng.

So với O(n) trên dãy không âm, lời giải thay thế mất thêm logarithm nhưng xử lý được miền rộng hơn. Đó là một đánh đổi có căn cứ. Không giữ O(n) bằng cách bỏ tiền đề rồi chấp nhận một cách loại ứng viên sai.

## 13. Chọn thông tin tiền tố theo loại yêu cầu

Tổng tiền tố là bước biểu diễn; cấu trúc lưu phía sau phụ thuộc mục tiêu.

| Yêu cầu với đoạn [l,r) | Điều kiện theo tiền tố | Thông tin cần tìm trong các l < r |
| --- | --- | --- |
| Đếm tổng đúng S | `P[l] = P[r]-S` | Tần suất giá trị |
| Tìm đoạn dài nhất tổng đúng S | Cùng đẳng thức | Vị trí xuất hiện sớm nhất |
| Tìm đoạn dài nhất tổng ≤ S | `P[l] ≥ P[r]-S` | Vị trí sớm nhất đạt ngưỡng |
| Đếm đoạn tổng ≤ S | Cùng bất đẳng thức | Số tiền tố có giá trị trong miền đạt ngưỡng |
| Tìm đoạn ngắn nhất tổng ≥ T | `P[l] ≤ P[r]-T` | Ứng viên vị trí gần phù hợp cùng quan hệ trội |

Bảng cực đại M giải yêu cầu vị trí sớm nhất theo ngưỡng. Nó không đủ để đếm vì đã mất tần suất các giá trị gốc.

Với đếm bất đẳng thức, có thể nén các giá trị tiền tố rồi dùng một cấu trúc đếm theo thứ tự, chẳng hạn Fenwick, để hỏi có bao nhiêu tiền tố cũ đạt ngưỡng. Cần kiểm tra chiều bất đẳng thức, dấu bằng và thời điểm thêm tiền tố hiện tại.

Với đẳng thức, một bảng ánh xạ giá trị sang tần suất hoặc chỉ số sớm nhất có thể phù hợp. Cận bảng băm và cây có thứ tự khác nhau; hãy phân tích đúng cấu trúc dùng trong mã.

Không cần học mọi cấu trúc ngay để nhận diện lỗi hai con trỏ. Bước đầu là viết được điều kiện tiền tố đúng và biết thông tin cần giữ; sau đó mới chọn công cụ theo ràng buộc.

## 14. Đoạn ngắn nhất tổng ít nhất T: vì sao deque có thể phù hợp?

Với T dương và số có thể âm, một hướng khác dùng deque các chỉ số tiền tố. Mục tiêu là tìm j−i nhỏ nhất với:

```text
i < j và P[j] − P[i] ≥ T.
```

Một quan hệ trội quan trọng:

> Nếu i < j và P[j] ≤ P[i], thì đối với mọi đầu phải k > j, vị trí j tốt hơn hoặc bằng i về khả năng đạt tổng, và cho đoạn ngắn hơn.

Thật vậy:

```text
P[k] − P[j] ≥ P[k] − P[i].
k − j < k − i.
```

Vì vậy, i có thể bị loại cho các đầu phải tương lai nếu j đã có và đã xét các đoạn kết thúc tại j. Đây là một lý do loại ứng viên khác với “mọi phần tử không âm”.

Một khung chuẩn có thể duy trì chỉ số tăng và giá trị tiền tố tăng:

```text
Với mỗi chỉ số tiền tố j, từ 0 tới n:
    Trong khi deque không rỗng và P[j] − P[đầu deque] ≥ T:
        Cập nhật độ dài j − đầu deque.
        Bỏ đầu deque.

    Trong khi deque không rỗng và P[j] ≤ P[cuối deque]:
        Bỏ cuối deque vì bị j trội.

    Thêm j vào cuối deque.
```

Bỏ đầu khi đã tạo một đoạn đạt T là an toàn cho bài tìm ngắn nhất: với cùng đầu trái ấy, mọi đầu phải sau j chỉ tạo đoạn dài hơn đoạn vừa xét. Vị trí j được thêm sau khi kiểm tra, nên không tự ghép với chính nó thành đoạn rỗng.

Mỗi chỉ số được thêm một lần và bỏ tối đa một lần, nên phần deque có thể đạt O(n) thời gian dưới mô hình cập nhật hằng số; bảng tiền tố và deque dùng O(n) dữ liệu. Tuy nhiên, phải chứng minh cả quy tắc bỏ đầu, bỏ cuối và bao phủ ứng viên, không chỉ đổi `while` của khuôn không âm thành một cấu trúc mới.

Bài học không dùng deque để thay công thức dài nhất ở mục 10: mục tiêu ngắn nhất và dài nhất có quan hệ trội khác nhau. Chọn cấu trúc theo mục tiêu, không chỉ theo việc đề có số âm.
## 15. Bản chậm cũng không được mang theo giả định cũ

Để đối chiếu bài dài nhất tổng không vượt S trên dãy có âm, có thể duyệt mọi đoạn:

```python
def longest_reference(a, limit):
    best = 0
    for left in range(len(a)):
        total = 0
        for right in range(left, len(a)):
            total += a[right]
            if total <= limit:
                best = max(best, right - left + 1)
    return best
```

Thời gian O(n²), bộ nhớ phụ O(1) ngoài dãy trong mô hình số nguyên của bài. Chỉ dùng trên dữ liệu nhỏ, không dùng để đánh giá cận n = 200000.

Đặc biệt, **không thêm `break` khi `total > limit`**. Một số âm phía sau có thể giảm tổng để đoạn dài hơn hợp lệ. Nếu bản tham chiếu cũng cắt theo giả định không âm, nó có thể cùng sai với bản cửa sổ và tạo niềm tin giả.

Ví dụ `[4,-1]`, limit = 3 cần tiếp tục mở rộng sau khi tổng đầu tiên là 4. Ví dụ `[-3,4,-3]`, limit = 0 cần xét cả ba phần tử dù tổng hai phần tử đầu là 1.

Bản tham chiếu phải đúng trên miền đang sinh, không chỉ đơn giản hoặc có tên “slow”. Kiểm tra nó bằng những ca tính tay trước khi dùng để tạo nhiều kết quả đối chiếu.

## 16. Bộ ca kiểm thử nhắm vào tính đơn điệu bị phá

Mỗi dòng dưới đây là một ca độc lập cho bài ở mục 8:

| Dãy | S | Độ dài lớn nhất | Điều được kiểm tra |
| --- | --- | --- | --- |
| `[4,-1]` | 3 | 2 | Mở rộng bằng số âm cứu đầu trái đã quá lớn |
| `[-3,4,-3]` | 0 | 3 | Tập đầu trái hợp lệ không phải đoạn cuối |
| `[5,-10,5]` | 0 | 3 | Tổng dao động mạnh, toàn dãy vẫn hợp lệ |
| `[-2,-3]` | -4 | 2 | Giới hạn âm và tổng âm |
| `[-5]` | -5 | 1 | Đúng tại ngưỡng âm |
| `[-5]` | -6 | 0 | Có số âm chưa chắc có đoạn hợp lệ |
| `[5]` | 4 | 0 | Không có đoạn không rỗng đạt điều kiện |
| `[0,0,0]` | 0 | 3 | Nhiều tổng tiền tố trùng |
| `[2,-2,2,-2]` | -1 | 3 | Đáp án không phải toàn dãy dù tổng toàn dãy bằng 0 |

Với `[-2,-3]`, S = -4, từng phần tử riêng không đạt nhưng cả dãy tổng -5 đạt. Một thuật toán chỉ xét cửa sổ riêng sau mỗi lần thu hẹp có thể không tạo lại được toàn dãy.

Với `[-5]`, S = -6, trả 0 theo quy ước vô nghiệm, dù đoạn rỗng có tổng 0 cũng không đạt bất đẳng thức. Cần phân biệt mã kết quả vô nghiệm với một phương án thật có tổng bằng 0.

### Các ca tính chất cho lời giải prefix maximum

- Khi mọi phần tử không âm và S không âm, kết quả phải khớp lời giải cửa sổ đúng trong miền đó.
- Đảo dãy giữ tập các tổng đoạn cùng độ dài qua phép đối xứng chỉ số, nên giữ độ dài tối ưu của bài này.
- Nhân mọi a[i] và S với cùng số nguyên dương giữ tập đoạn hợp lệ, nếu các phép nhân và giới hạn thử vẫn hợp lệ.
- Nếu tăng S, tập đoạn hợp lệ chỉ có thể mở rộng, nên độ dài tối ưu không giảm.

Các tính chất giúp tạo kiểm tra bổ sung nhưng không thay đáp án tham chiếu. Một mã luôn trả n cũng thỏa một số quan hệ trên mà vẫn sai nhiều ca.

## 17. Kiểm tra cấu trúc biến đổi thay vì chỉ kết quả cuối

Với một dãy nhỏ, có thể lập bảng:

```text
r | P[r] | Ngưỡng P[r]-S | M[0..r-1] | l đầu tiên đạt | Độ dài
```

Với `[4,-1]`, S = 3:

```text
P = [0,4,3].
M = [0,4,4].
```

- r = 1, ngưỡng 1: chỉ tìm trong M[0] = 0, không có đầu trái đạt.
- r = 2, ngưỡng 0: tìm trong M[0..1], vị trí đầu là 0, độ dài 2.

Bảng cho thấy hai điểm dễ nhầm:

1. Chỉ dùng tiền tố trái có chỉ số nhỏ hơn r.
2. M dùng để tìm vị trí đầu tiên chạm ngưỡng, còn ngưỡng được tính từ P[r], không phải M[r].

Nếu một bản dùng `maximum[right] - limit` làm ngưỡng, nó đã thay tổng tiền tố thật bằng cực đại và giải một điều kiện khác. Nếu tìm cả bảng M gồm các vị trí tương lai, nó có thể trả một đầu trái không đứng trước đầu phải.

Khi có sai khác, tìm r đầu tiên mà kết quả theo đầu phải lệch bản duyệt trực tiếp. Xác định lower bound, phạm vi tìm, kiểu số và ý nghĩa ngưỡng trước khi sửa dấu so sánh.

## 18. Những dấu hiệu cần xem lại điều kiện áp dụng

Một số đoạn lời giải thường chứa giả định ẩn:

```text
“Tổng đã lớn, cứ thêm thì chỉ lớn hơn.”
“Tổng thiếu, bỏ đi chỉ càng thiếu.”
“Đã loại đầu trái thì không bao giờ cần lại.”
“Mọi cửa sổ ngắn hơn đều hợp lệ.”
“Mỗi đầu phải có một biên chia toàn bộ đầu trái đúng và sai.”
```

Mỗi câu cần được nối với một bảo đảm của đề. Nếu đề cho số âm và lập luận chỉ nói về tổng, hãy chủ động thử thêm một số âm hoặc bỏ một số âm vào đúng bước đang suy luận.

Nếu tính đơn điệu thực sự đến từ dãy đã sắp, số phân biệt hoặc một quan hệ khác, dấu âm có thể không ảnh hưởng. Hãy ghi chính xác bất đẳng thức cần dùng thay vì chọn thuật toán chỉ bằng dấu của dữ liệu.

### Các đại lượng khác cũng cần xem lại

Với tích, dấu âm có thể đảo dấu toàn bộ khi thêm hoặc bỏ. Ngay cả khi mọi phần tử dương, những số thực trong `(0,1)` làm tích giảm khi thêm, nên một khuôn dựa vào “thêm thì tăng” vẫn có thể sai. Điều kiện phù hợp phải gắn với đại lượng và miền giá trị cụ thể.

Với max, min hoặc số loại, quan hệ theo phép thêm, bỏ có thể vẫn đúng cho số âm. Cái khó có thể nằm ở cấu trúc cập nhật khi phần tử hết hạn, thay vì tính đơn điệu của tổng.

Không tạo một quy tắc quá rộng từ một phản ví dụ. Phản ví dụ bác bỏ một lập luận hoặc thuật toán trong một miền xác định; muốn kết luận cho kỹ thuật khác cần phân tích thêm.

## 19. Khi chỉ một nhóm điểm bảo đảm không âm

Một đề có thể cho miền chung chứa số âm, còn một subtask riêng bảo đảm `a[i] ≥ 0`. Lời giải cửa sổ O(n) có thể đúng cho subtask đó, nhưng không tự đúng cho toàn bài.

Có thể tổ chức bản tổng hợp theo tính chất dữ liệu, nếu mỗi nhánh có chứng minh đầy đủ:

```text
Nếu mọi a[i] không âm và điều kiện S phù hợp khuôn đã chứng minh:
    dùng lời giải cửa sổ tương ứng.
Ngược lại:
    dùng lời giải hỗ trợ số âm.
```

Tuy nhiên, lời giải O(n log n) ở mục 10 đã hỗ trợ cả hai miền theo đặc tả. Nếu nó đủ tài nguyên, giữ một thuật toán chung có thể giảm độ phức tạp cài đặt và nguy cơ chọn nhầm nhánh.

Không giả định chương trình được biết mã nhóm đang chấm. Nếu chọn nhánh theo việc không âm, phải kiểm tra đúng dữ liệu hoặc dựa vào một trường thông tin mà đề thật sự cung cấp.

Đọc phạm vi bảo đảm trước khi viết chứng minh. Một dòng không âm trong bảng nhóm không phải tiền điều kiện toàn cục cho mọi test.

## 20. Quy trình xử lý khi phát hiện số âm

1. Xác định yêu cầu là tổng đoạn, tổng hai phần tử hay một đại lượng khác.
2. Viết chính xác thao tác làm con trỏ tiến và những ứng viên bị bỏ.
3. Chỉ ra bất đẳng thức cho việc loại ấy; kiểm tra nó có dùng không âm không.
4. Tạo một ca nhỏ cho phép tổng giảm khi mở rộng hoặc tăng khi thu hẹp.
5. Nếu lập luận thất bại, viết điều kiện theo tổng tiền tố thay vì vá từng ca.
6. Xác định cần tần suất, vị trí sớm nhất, số phần tử đạt ngưỡng hay quan hệ trội.
7. Chọn cấu trúc theo thông tin ấy và phân tích lại tài nguyên.
8. Đối chiếu với bản chậm đúng miền, gồm cả giới hạn âm và tiền tố trùng.

Nếu thay thuật toán, cập nhật cả lời giải thích, cận thời gian và dữ liệu cần giữ. Không tiếp tục ghi O(n), O(1) bộ nhớ từ bản cửa sổ cũ khi bản mới lưu các tổng tiền tố và tìm nhị phân.

Khi hệ thống báo WA, phản hồi đó chưa chứng minh riêng số âm là nguyên nhân. Một ca tái hiện như `[4,-1]` có thể xác nhận việc loại sai; những lỗi khác như tràn, chỉ số hoặc đọc dữ liệu vẫn cần được kiểm tra theo bằng chứng.

## 21. Bài tập tự kiểm tra

### Đề bài

**Bài 1 — Mở rộng cứu một đầu trái.** Với `[4,-1]`, S = 3, vì sao đoạn đầu riêng không hợp lệ nhưng cả dãy hợp lệ? Bước loại nào của khuôn không âm mất căn cứ?

**Bài 2 — Tập đầu trái.** Với `[-3,4,-3]`, S = 0, đầu phải ở vị trí 2 theo chỉ số từ 0, hãy tính tổng ứng với các đầu trái 0,1,2. Có thể coi mọi đầu trái sau một biên sớm nhất đều hợp lệ không?

**Bài 3 — Thu hẹp cứu tổng thiếu.** Với `[1,-1,5]`, T = 5, khuôn đoạn ngắn nhất không âm dừng sau khi bỏ số 1. Vì sao bỏ tiếp -1 lại quan trọng? Đáp án đúng là gì?

**Bài 4 — Trường hợp vẫn dùng được.** Vì sao cửa sổ đúng k phần tử vẫn cập nhật tổng đúng với số âm? Với tìm cặp trên dãy đã sắp, nguồn đơn điệu đến từ điều kiện nào?

**Bài 5 — Đại số tiền tố.** Viết điều kiện tổng đoạn `[l,r)` không vượt S theo P[l], P[r]. Vì sao muốn dài nhất ở r cần l sớm nhất, không phải l có tổng tiền tố nhỏ nhất?

**Bài 6 — Cực đại tiền tố.** Với P = `[0,4,3]`, bảng M là gì? Vì sao lower bound đầu tiên M đạt ngưỡng cũng là vị trí đầu tiên P đạt ngưỡng? Có được dùng hiệu M để tính tổng đoạn không?

**Bài 7 — Miền tìm.** Khi xét đầu phải tiền tố r, vì sao chỉ tìm trong M[0..r−1]? P[0] có vai trò gì đối với đoạn bắt đầu từ phần tử đầu?

**Bài 8 — Tham chiếu.** Một bản chậm duyệt từng đầu trái nhưng `break` ngay khi tổng tạm vượt S. Có đúng với dãy có âm không? Dùng `[4,-1]` để giải thích.

**Bài 9 — Chọn thông tin.** Bảng M đủ để tìm vị trí sớm nhất đạt ngưỡng. Vì sao nó chưa đủ để đếm số tiền tố đạt ngưỡng? Khi đếm tổng đúng S, bảng nào có thể cần lưu?

**Bài 10 — Sắp xếp.** Vì sao sắp một dãy có âm không tự sửa được bài đoạn liên tiếp? Việc lưu chỉ số gốc có bảo toàn quan hệ kề nhau của các đoạn mới không?

### Gợi ý tự đối chiếu

1. Tổng 4 vượt 3 nhưng tổng cả dãy là 3. Thêm số âm làm một đầu trái đã bị loại trở lại hợp lệ, phá lý do không quay lại.
2. Các tổng là -2, 1, -3; hợp lệ, sai, hợp lệ. Không có cùng cấu trúc một đoạn cuối đầu trái như dãy không âm.
3. Tổng đang 4 sau bỏ 1, nhưng bỏ -1 làm nó tăng thành 5. Đoạn `[5]` dài 1 là đáp án mà khuôn cũ có thể bỏ lỡ.
4. Trừ đúng phần tử rời và cộng đúng phần tử vào là đẳng thức, không cần hướng biến thiên của tổng. Bài cặp dùng thứ tự không giảm của giá trị để loại mọi cặp có một đầu mút.
5. `P[l] ≥ P[r]-S`. Với r cố định, độ dài r−l lớn nhất khi l nhỏ nhất trong các vị trí đạt ngưỡng; tổng tiền tố nhỏ nhất không phải điều kiện cần tìm.
6. M là `[0,4,4]`. Tại lần đầu cực đại vượt ngưỡng, chính giá trị P mới phải đạt ngưỡng. Không dùng hiệu M làm tổng vì M đã thay P bằng cực đại của nhiều vị trí.
7. Cần l < r để là đoạn không rỗng và đầu trái không ở tương lai. P[0] = 0 biểu diễn phần trước dãy, cho phép l = 0.
8. Không. Sau tổng 4 vượt 3, phần tử -1 phía sau tạo tổng 3 hợp lệ. Bản chậm phải tiếp tục xét các đầu phải nếu chưa có lý do cắt đúng.
9. M mất các giá trị và tần suất thật sau mỗi cực đại, nên số ô M đạt không bằng số P đạt. Với tổng đúng S, cần tần suất P[l] bằng P[r]-S trong các tiền tố trước r.
10. Sắp thay những phần tử nào đứng cạnh nhau và tập đoạn ứng viên. Chỉ số gốc phục hồi danh tính từng phần tử, không tự biến mọi đoạn mới thành đoạn liên tiếp cũ.

Khi số âm xuất hiện, hãy kiểm tra những lý do làm con trỏ không quay lại và làm vòng thu hẹp dừng. Nếu lý do dựa vào tổng không đổi hướng, cần một mô hình khác; nếu dựa vào thứ tự giá trị hoặc quan hệ tập hợp, kỹ thuật có thể vẫn phù hợp. Phân biệt đúng nguồn đơn điệu giúp bạn thay thuật toán theo căn cứ thay vì vá các trường hợp riêng lẻ.