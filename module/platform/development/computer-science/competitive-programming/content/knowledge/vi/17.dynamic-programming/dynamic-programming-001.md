# Xác định trạng thái đủ thông tin và tránh lưu dữ liệu dư thừa

Quy hoạch động không bắt đầu từ việc tạo một mảng hai hay ba chiều. Nó bắt đầu từ câu hỏi: sau khi giải một phần bài toán, cần nhớ điều gì để xử lý phần còn lại mà không phải xem lại toàn bộ lịch sử?

Nếu nhớ quá ít, những tình huống có tương lai khác nhau bị gộp vào cùng một ô và lời giải có thể sai. Nếu nhớ quá nhiều, số trạng thái phình lớn, phép chuyển bị lặp lại và chương trình vượt giới hạn thời gian hoặc bộ nhớ. Một trạng thái tốt giữ những thông tin ảnh hưởng đến quyết định tiếp theo, còn kết quả của nhiều lịch sử tương đương được tổng hợp theo đúng mục tiêu bài toán.

Bài học này trình bày cách kiểm tra tính đầy đủ của trạng thái, loại thông tin có thể suy ra và phân biệt việc giảm số chiều trạng thái với việc chỉ giảm số lớp được lưu. Các ví dụ hướng đến quy trình giải đề: đọc ràng buộc, xây mô hình, viết công thức, cài đặt, tạo phản ví dụ và đọc lỗi từ hệ thống chấm.

## 1. Phân biệt lịch sử, trạng thái và giá trị của trạng thái

Giả sử mỗi ngày bạn chọn một trong ba hoạt động `A`, `B`, `C`. Sau vài ngày, lịch sử có thể là:

```text
A → B → C → A
B → A → C → A
```

Lịch sử là toàn bộ các quyết định đã thực hiện. Trạng thái là phần tóm tắt được dùng để đại diện cho các lịch sử trong bài toán con. Giá trị lưu tại trạng thái là kết quả cần biết về nhóm lịch sử ấy, chẳng hạn tổng điểm lớn nhất.

Ba khái niệm đó có vai trò khác nhau:

| Thành phần | Ví dụ trong bài lập lịch |
|---|---|
| Lịch sử | Dãy hoạt động đã chọn trong từng ngày |
| Khóa trạng thái | Đã xử lý bao nhiêu ngày và hoạt động cuối là gì |
| Giá trị lưu trong ô | Tổng điểm lớn nhất của một lịch hợp lệ có khóa đó |

Một cách định nghĩa có ý nghĩa là:

```text
dp[i][c] = tổng điểm lớn nhất sau đúng i ngày,
           với hoạt động của ngày i là c.
```

`i` và `c` xác định bài toán con. Tổng điểm là câu trả lời của bài toán con ấy, không nhất thiết phải trở thành một chỉ số bổ sung.

Việc nhớ kết quả các bài toán con để tránh tính lặp là ý tưởng cơ bản của quy hoạch động, bao gồm cách đệ quy có ghi nhớ và cách điền bảng. Có thể xem phần giới thiệu tại [cp-algorithms: Introduction to Dynamic Programming](https://cp-algorithms.com/dynamic_programming/intro-to-dp.html).

## 2. Thế nào là một trạng thái đủ thông tin?

Một cách kiểm tra thực dụng là xét hai lịch sử bị đưa vào cùng trạng thái. Từ trạng thái ấy, thuật toán cần xác định được:

1. Những lựa chọn tiếp theo nào hợp lệ.
2. Sau một lựa chọn, khóa trạng thái mới là gì.
3. Lựa chọn đó làm thay đổi kết quả như thế nào.
4. Khi kết thúc, trạng thái có thỏa yêu cầu cuối cùng hay không.

Với bài tối ưu cộng dồn, một điều kiện đủ thường dùng để gộp hai lịch sử là: chúng có cùng những cách tiếp tục hợp lệ và mỗi cách tiếp tục đóng góp cùng phần điểm hoặc chi phí bổ sung. Khi đó, nếu một lịch sử có điểm hiện tại tốt hơn, nó vẫn tốt hơn sau cùng một phần tiếp tục.

Ví dụ, hai lịch sử đều đã xử lý ngày `i`, đều kết thúc bằng hoạt động `A`, có tổng điểm lần lượt là `30` và `25`. Nếu ràng buộc tương lai chỉ phụ thuộc vào ngày hiện tại và hoạt động cuối, cả hai có những lựa chọn tiếp theo giống nhau. Với mục tiêu tối đa hóa tổng điểm, có thể chỉ giữ giá trị `30` trong `dp[i][A]`.

Tuy nhiên, nếu đề bổ sung điều kiện “cả lịch phải có đúng ba ngày chọn A”, hai lịch sử ấy còn có thể khác số lần đã chọn `A`. Thông tin đó ảnh hưởng đến khả năng hoàn thành yêu cầu cuối cùng, nên trạng thái cũ có thể không còn đủ.

Tính đầy đủ luôn phụ thuộc vào toàn bộ ràng buộc và mục tiêu của đề. Không có một bộ chỉ số đúng cho mọi bài có hình thức tương tự.

### Phép thử bằng hai lịch sử

Khi muốn bỏ một thành phần khỏi trạng thái, hãy thử tìm:

```text
Hai lịch sử có cùng các thành phần còn giữ,
nhưng một lựa chọn tương lai hợp lệ ở lịch sử này
lại không hợp lệ ở lịch sử kia,
hoặc có đóng góp khác nhau chưa được mô hình lưu lại.
```

Nếu tìm được, việc bỏ thành phần đó là không an toàn cho mô hình đang dùng. Một phản ví dụ nhỏ thường cho thấy vấn đề rõ hơn việc nhìn vào một công thức dài.

## 3. Ví dụ chính: chọn hoạt động, không lặp hai ngày liên tiếp

### Đề bài

Có `n` ngày. Trong mỗi ngày, bắt buộc chọn đúng một trong ba hoạt động `A`, `B`, `C`. Chọn hoạt động `c` ở ngày `i` nhận được `score[i][c]` điểm. Hai ngày liên tiếp không được chọn cùng hoạt động.

Hãy tìm tổng điểm lớn nhất.

Ràng buộc:

```text
0 ≤ n ≤ 200000
-10^9 ≤ score[i][c] ≤ 10^9
```

Nếu `n = 0`, tổng điểm bằng `0`.

Đầu vào:

```text
n
score[1][A] score[1][B] score[1][C]
...
score[n][A] score[n][B] score[n][C]
```

Đầu ra là một số nguyên: tổng điểm lớn nhất của lịch hợp lệ.

Ví dụ:

```text
Input
3
10 9 0
100 0 0
1 1000 1

Output
1109
```

Một lịch tối ưu là `B → A → B`, nhận `9 + 100 + 1000 = 1109` điểm.

### Vì sao chỉ `dp[i]` chưa đủ?

Giả sử chỉ định nghĩa:

```text
dp[i] = tổng điểm lớn nhất sau i ngày.
```

Sau ngày đầu tiên, điểm lớn nhất là `10`, từ hoạt động `A`. Nhưng nếu chỉ giữ lịch có điểm `10`, ta đánh mất lựa chọn `B` được `9` điểm. Lựa chọn `B` cho phép chọn `A` ở ngày thứ hai để nhận thêm `100`, tạo tổng `109`.

Lịch tốt nhất sau một ngày không nhất thiết là tiền tố của lịch tốt nhất sau hai ngày. Nguyên nhân là các tiền tố kết thúc bằng hoạt động khác nhau có các lựa chọn tiếp theo khác nhau.

Nếu viết:

```text
dp[i] = dp[i - 1] + điểm lớn nhất trong ngày i
```

thì chương trình có thể chọn `A` ở hai ngày đầu, tạo tổng `110` trái ràng buộc. Chỉ biết tổng điểm cũ không cho biết hoạt động nào bị cấm hôm nay.

### Vì sao giữ toàn bộ dãy hoạt động là quá nhiều?

Từ một tiền tố hợp lệ, điều kiện cho ngày tiếp theo chỉ cần biết hoạt động ở ngày gần nhất. Các hoạt động từ hai ngày trước trở về trước không còn trực tiếp cấm lựa chọn nào.

Nếu hai lịch sử có cùng số ngày đã xử lý và cùng hoạt động cuối, tương lai của chúng có cùng các lựa chọn hợp lệ. Với tổng điểm cộng dồn, chỉ cần giữ tiền tố có tổng điểm lớn nhất trong nhóm đó.

Vì vậy, trạng thái phù hợp là `(i, c)`, không phải toàn bộ dãy dài `i` hoạt động.

## 4. Định nghĩa, khởi tạo và chuyển trạng thái

Định nghĩa cho `i ≥ 1`:

```text
dp[i][A] = điểm lớn nhất của lịch hợp lệ cho i ngày đầu, ngày i chọn A.
dp[i][B] = điểm lớn nhất của lịch hợp lệ cho i ngày đầu, ngày i chọn B.
dp[i][C] = điểm lớn nhất của lịch hợp lệ cho i ngày đầu, ngày i chọn C.
```

Khởi tạo ngày đầu:

```text
dp[1][A] = score[1][A]
dp[1][B] = score[1][B]
dp[1][C] = score[1][C]
```

Với `i ≥ 2`:

```text
dp[i][A] = score[i][A] + max(dp[i - 1][B], dp[i - 1][C])
dp[i][B] = score[i][B] + max(dp[i - 1][A], dp[i - 1][C])
dp[i][C] = score[i][C] + max(dp[i - 1][A], dp[i - 1][B])
```

Nếu ngày `i` chọn `A`, ngày `i - 1` chỉ có thể chọn `B` hoặc `C`. Trong mỗi nhóm, tổng điểm tốt nhất đã được lưu. Không cần biết tiền tố cụ thể nào tạo ra tổng điểm ấy để tính giá trị tối ưu.

Đáp án:

```text
max(dp[n][A], dp[n][B], dp[n][C])
```

Bởi đề không bắt buộc hoạt động của ngày cuối.

### Theo dõi ví dụ

| Ngày | Điểm tốt nhất nếu kết thúc bằng A | Kết thúc bằng B | Kết thúc bằng C |
|---|---:|---:|---:|
| 1 | 10 | 9 | 0 |
| 2 | 109 | 10 | 10 |
| 3 | 11 | 1109 | 110 |

Chẳng hạn:

```text
dp[2][A] = 100 + max(9, 0) = 109
dp[3][B] = 1000 + max(109, 10) = 1109
```

Trạng thái giữ đủ ba khả năng kết thúc, kể cả khả năng chưa có điểm lớn nhất ở thời điểm hiện tại.

### Điểm âm làm rõ ý nghĩa “bắt buộc chọn”

Với một ngày có điểm `-5, -2, -7`, đáp án là `-2`. Không được trả `0`, vì đề bắt buộc chọn một hoạt động.

Nếu khởi tạo mọi ô bằng `0` và luôn lấy giá trị lớn hơn với `0`, chương trình có thể vô tình cho phép bỏ qua ngày có điểm âm. Khởi tạo phải phản ánh tập phương án hợp lệ, không chỉ nhằm tạo số thuận tiện khi viết mã.

## 5. Chứng minh vì sao chỉ giữ phương án tốt nhất cho mỗi khóa

Ta chứng minh rằng giá trị của mỗi ô `dp[i][c]` đúng theo định nghĩa.

**Cơ sở.** Khi chỉ có ngày đầu, một lịch kết thúc bằng hoạt động `c` bắt buộc chọn chính hoạt động đó. Tổng điểm là `score[1][c]`, đúng với khởi tạo.

**Bước quy nạp.** Giả sử mọi ô của ngày `i - 1` đều đúng. Xét lịch hợp lệ cho `i` ngày kết thúc bằng hoạt động `c`.

Hoạt động ngày `i - 1` phải là một hoạt động `p` khác `c`. Phần tiền tố trước ngày `i` có điểm không vượt `dp[i - 1][p]`. Vì ngày cuối đóng góp `score[i][c]`, tổng điểm không vượt:

```text
score[i][c] + max(dp[i - 1][p]) với p khác c.
```

Ngược lại, lấy một tiền tố đạt giá trị lớn nhất trong những ô được phép đó rồi thêm hoạt động `c`. Hai ngày cuối khác hoạt động nên lịch tạo thành hợp lệ và đạt đúng công thức.

Vậy công thức vừa là cận trên của mọi lịch hợp lệ, vừa có một lịch hợp lệ đạt được. Nó tính đúng `dp[i][c]`.

Điểm mấu chốt của phép thay tiền tố là: thay một tiền tố bằng tiền tố tốt hơn có **cùng ngày kết thúc và cùng hoạt động cuối** không thay đổi tính hợp lệ của phần còn lại. Nếu bỏ điều kiện “cùng hoạt động cuối”, lập luận không còn đúng.

## 6. Loại dữ liệu dư thừa khác với nén lớp lưu trữ

Sau khi có trạng thái đúng, có hai kiểu giảm bộ nhớ cần phân biệt.

### Bỏ một thành phần không cần thiết trong khóa

Giả sử đề xuất trạng thái:

```text
dp[i][last][full_history]
```

Nếu ràng buộc chỉ cấm hai ngày liền nhau cùng hoạt động, `full_history` không ảnh hưởng thêm đến tương lai sau khi biết `i` và `last`. Có thể gộp những lịch sử cùng khóa `(i, last)` bằng phép lấy lớn nhất.

Đây là thay đổi cách chia các bài toán con: nhiều lịch sử được đưa vào cùng một trạng thái.

### Chỉ lưu các lớp còn được dùng

Công thức của ngày `i` chỉ đọc các ô của ngày `i - 1`. Sau khi tính xong ngày `i`, những lớp trước ngày `i - 1` không còn được dùng để tính giá trị tối ưu cuối cùng.

Có thể giữ:

```text
previous[c] = dp[i - 1][c]
current[c]  = dp[i][c]
```

rồi thay `previous` bằng `current` sau khi tính xong cả lớp.

Đây là thay đổi cách bố trí dữ liệu trong bộ nhớ. Về mặt toán học, bài toán con vẫn được xác định bởi ngày và hoạt động cuối. Chỉ số ngày được thể hiện bởi vòng lặp thay vì một chiều mảng được lưu cho mọi ngày.

Không nên kết luận rằng thông tin về ngày không cần thiết: điểm và phạm vi những ngày còn lại vẫn phụ thuộc ngày đang xử lý.

### Không cập nhật đè sai lớp

Đoạn sau có lỗi:

```cpp
previous[0] = gain[0] + std::max(previous[1], previous[2]);
previous[1] = gain[1] + std::max(previous[0], previous[2]);
previous[2] = gain[2] + std::max(previous[0], previous[1]);
```

Khi tính `previous[1]`, phần tử `previous[0]` đã chứa kết quả ngày mới. Công thức bị trộn dữ liệu của hai ngày.

Với lớp cũ `(10, 9, 0)` và điểm hôm nay `(100, 0, 0)`, dòng đầu tạo `109`, rồi dòng thứ hai có thể dùng ngay `109` để tạo kết quả cho hoạt động `B` trong cùng ngày. Đó không phải một tiền tố hợp lệ của ngày trước.

Dùng một mảng `current` riêng hoặc chụp đủ các giá trị cũ trước khi ghi đè. Số mảng ít nhất không phải mục tiêu nếu việc ghi đè làm sai phụ thuộc.

## 7. Chương trình C++17 hoàn chỉnh

Chương trình đọc từng ngày và chỉ giữ lớp trước. Nó không lưu toàn bộ bảng điểm đầu vào, vì sau khi đã dùng điểm của một ngày để tính lớp tương ứng, bài toán chỉ yêu cầu giá trị tối ưu cuối cùng.

```cpp
#include <algorithm>
#include <array>
#include <iostream>

int main() {
    std::ios::sync_with_stdio(false);
    std::cin.tie(nullptr);

    int n;
    std::cin >> n;

    if (n == 0) {
        std::cout << 0 << '\n';
        return 0;
    }

    std::array<long long, 3> previous;
    for (int c = 0; c < 3; ++c) {
        std::cin >> previous[c];
    }

    for (int day = 2; day <= n; ++day) {
        std::array<long long, 3> gain;
        for (int c = 0; c < 3; ++c) {
            std::cin >> gain[c];
        }

        std::array<long long, 3> current;
        current[0] = gain[0] + std::max(previous[1], previous[2]);
        current[1] = gain[1] + std::max(previous[0], previous[2]);
        current[2] = gain[2] + std::max(previous[0], previous[1]);

        previous = current;
    }

    std::cout << *std::max_element(previous.begin(), previous.end()) << '\n';
    return 0;
}
```

### Kiểu dữ liệu và độ phức tạp

Độ lớn tuyệt đối của tổng điểm không vượt `200000 × 10^9 = 2 × 10^14`, nên dùng `long long` để lưu điểm. Dùng `int` cho chỉ số ngày không có nghĩa là cũng nên dùng `int` cho tổng điểm.

Có ba trạng thái mỗi ngày, mỗi trạng thái xét hai hoạt động trước đó. Do số hoạt động cố định, thời gian là `O(n)`. Phần trạng thái và dữ liệu đang đọc có kích thước hằng số, nên bộ nhớ phụ của cách cài đặt này là `O(1)` theo `n`.

Nếu lưu toàn bộ bảng `(n + 1) × 3` ô, bộ nhớ cho các giá trị là `O(n)`. Trong môi trường mà `long long` chiếm 8 byte, với `n = 200000`, riêng dữ liệu bảng đó là `200001 × 3 × 8 = 4800024` byte. Đây là ước lượng dữ liệu của bảng, không phải số đo bộ nhớ toàn chương trình.

Nếu có `k` hoạt động và mỗi hoạt động xét tất cả `k - 1` hoạt động trước, cách chuyển trực tiếp có thời gian `O(nk²)` và có thể giữ hai lớp `O(k)` ô. Khi thay đổi số lựa chọn, cần đếm lại phép chuyển thay vì giữ kết luận `O(n)` của bài ba hoạt động.

## 8. Tổng điểm là giá trị hay là một chiều trạng thái?

Trong bài lập lịch trên, không cần dùng:

```text
possible[i][last][total_score]
```

để lưu mọi tổng điểm có thể đạt được. Nếu mục tiêu chỉ là tối đa hóa tổng điểm và tương lai không phụ thuộc vào điểm đã tích lũy, một giá trị tốt nhất cho mỗi `(i, last)` là đủ.

Nhưng nếu đề hỏi “có lịch nào đạt đúng tổng điểm `K` không?”, hai tiền tố có tổng điểm khác nhau có thể không thay thế được cho nhau. Một tiền tố điểm lớn hơn không luôn tốt hơn khi cần đạt chính xác một tổng cuối cùng.

Tương tự, nếu điểm hiện tại quyết định việc mở khóa một hoạt động hoặc kích hoạt một khoản thưởng, tổng điểm hay một phần thông tin về nó có thể trở thành yếu tố ảnh hưởng tương lai. Có thể cần thêm chiều trạng thái, dùng số dư, dùng một ngưỡng đã đạt hay một mô hình khác tùy quy tắc cụ thể.

Cách phân biệt là:

```text
Thông tin chỉ dùng để đánh giá phương án tốt hơn?
Hay thông tin còn thay đổi các lựa chọn, phần đóng góp hoặc điều kiện kết thúc?
```

Trong trường hợp đầu, nó thường là giá trị được tối ưu trong ô. Trong trường hợp sau, cần xem xét đưa phần thông tin liên quan vào khóa trạng thái.

Đây là định hướng thiết kế, không phải quy tắc cú pháp bắt buộc. Cùng một bài có thể có nhiều mô hình đúng, với miền trạng thái và hiệu quả khác nhau.

## 9. Ví dụ thứ hai: ba lô 0/1 và hai đại lượng suy ra nhau

Cho `n` vật, vật `i` có trọng lượng nguyên dương `weight[i]` và giá trị không âm `value[i]`. Mỗi vật được chọn tối đa một lần. Tổng trọng lượng không vượt sức chứa `W`; cần tối đa hóa tổng giá trị.

Một định nghĩa rõ ràng là:

```text
dp[i][w] = giá trị lớn nhất khi chọn trong i vật đầu,
           với tổng trọng lượng đúng bằng w.
```

Nếu không có cách đạt đúng trọng lượng `w`, trạng thái không khả thi.

### Vì sao cần biết đang xét đến vật nào?

Biết trọng lượng đã dùng chưa cho biết những vật nào còn được chọn. Việc xử lý lần lượt các vật tạo ra ranh giới rõ ràng: sau lớp `i`, chỉ các vật từ `i + 1` trở đi còn chưa được xét.

Không cần lưu tập vật đã chọn đầy đủ, vì mọi vật trước ranh giới đều đã được quyết định chọn hoặc bỏ qua; những vật phía sau chưa được dùng. Nếu được chọn vật theo thứ tự tùy ý và không có cơ chế bảo đảm mỗi vật dùng một lần, chỉ giữ trọng lượng có thể không còn đủ để xác định những lựa chọn tiếp theo.

### Không cần lưu đồng thời trọng lượng đã dùng và còn lại

Với sức chứa `W` cố định:

```text
remaining = W - used
```

Trạng thái `(i, used, remaining)` lưu trùng một thông tin. Chỉ cần chọn một trong hai đại lượng và định nghĩa nhất quán.

Việc bỏ `remaining` khác với việc bỏ `i`. Đại lượng thứ nhất suy ra trực tiếp từ `used` và hằng số đầu vào; đại lượng thứ hai xác định phạm vi vật đã xử lý trong mô hình đang dùng.

### Khởi tạo và công thức

Với định nghĩa “trọng lượng đúng bằng”:

```text
dp[0][0] = 0
dp[0][w] = không khả thi khi w > 0
```

Khi xét vật mới trọng lượng `a`, giá trị `v`:

```text
dp[i][w] = dp[i - 1][w]                         nếu bỏ vật
hoặc      dp[i - 1][w - a] + v                nếu chọn vật,
                                               w ≥ a và nguồn khả thi
```

Lấy lớn nhất trong các phương án hợp lệ. Đáp án cho yêu cầu tổng trọng lượng **không vượt** `W` là:

```text
max(dp[n][w]) với 0 ≤ w ≤ W.
```

Không nhất thiết là `dp[n][W]`, vì không bắt buộc lấp đầy sức chứa.

Nếu thay định nghĩa thành “giá trị lớn nhất với sức chứa cho phép là `w`”, khởi tạo và cách lấy đáp án có thể khác. Hai định nghĩa đều có thể đúng, nhưng không được dùng ý nghĩa của định nghĩa này cùng khởi tạo của định nghĩa kia.

### Nén một chiều và thứ tự cập nhật

Với các trọng lượng nguyên dương, có thể dùng mảng một chiều và cập nhật giảm dần:

```cpp
// dp[w] lưu giá trị tốt nhất cho trọng lượng đúng bằng w.
// NEG là dấu hiệu không khả thi, nằm dưới mọi giá trị hợp lệ.
for (int w = W; w >= weight; --w) {
    if (dp[w - weight] != NEG) {
        dp[w] = std::max(dp[w], dp[w - weight] + value);
    }
}
```

Nguồn `dp[w - weight]` chưa bị cập nhật bởi vật hiện tại khi duyệt giảm dần. Vì vậy, nó vẫn đại diện cho lớp trước và vật không bị dùng lặp.

Duyệt tăng dần có thể dùng lại trạng thái mới tạo. Với một vật trọng lượng `2`, giá trị `3`, sức chứa `4`, duyệt tăng có thể tạo giá trị `6` bằng cách dùng cùng vật hai lần. Đây là lỗi thứ tự cập nhật sau khi nén bộ nhớ, dù định nghĩa hai chiều ban đầu đúng.

Nếu dùng một giá trị đặc biệt làm `NEG`, phải tránh cộng vào nó như một trạng thái bình thường và phải chọn kiểu dữ liệu đủ lớn cho các giá trị hợp lệ.

### Chọn đại lượng khác làm chiều trạng thái

Nếu `W` rất lớn nhưng tổng các giá trị không âm đủ nhỏ, có thể cân nhắc:

```text
bestWeight[i][v] = trọng lượng nhỏ nhất để đạt đúng giá trị v
                  từ i vật đầu.
```

Đổi chiều từ trọng lượng sang giá trị có thể làm miền trạng thái phù hợp hơn với ràng buộc. Trước khi chọn, cần so sánh các giới hạn thật của `W`, tổng giá trị và số vật. Không có cơ sở kết luận một cách luôn tốt hơn cho mọi đầu vào.

## 10. Các dạng thông tin dư thừa thường gặp

| Thông tin đang giữ | Có thể bỏ khi nào? | Khi nào phải xem lại? |
|---|---|---|
| Cả ngân sách đã dùng và còn lại | Tổng ngân sách cố định và hai đại lượng suy ra nhau | Có bổ sung ngân sách hoặc nhiều loại nguồn lực độc lập |
| Toàn bộ tiền tố quyết định | Tương lai chỉ phụ thuộc một phần tóm tắt đã lưu | Ràng buộc có nhắc lại các quyết định cũ chưa được tóm tắt |
| Số bước cùng với vị trí lưới | Chỉ đi phải hoặc xuống từ một điểm cố định, số bước suy ra từ tọa độ | Có đi ngược, đứng yên hoặc giới hạn bước độc lập |
| Số phần tử đã chọn cùng với bitmask | Mask mã hóa chính xác những phần tử đã chọn, số lượng là số bit `1` | Có thao tác không được phản ánh trong mask |
| Mọi lớp quá khứ | Chỉ các lớp gần nhất còn được công thức dùng đến và chỉ cần giá trị cuối | Cần truy vết, trả lời nhiều lớp hoặc chuyển trạng thái đọc lớp xa hơn |

Ví dụ trên lưới bắt đầu tại `(0, 0)`, mỗi bước chỉ tăng đúng một trong hai tọa độ lên `1`, thì đến `(r, c)` luôn dùng `r + c` bước. Lưu thêm số bước không phân biệt thêm lịch sử nào trong mô hình đó.

Nếu cho phép đi lên hoặc sang trái, có thể quay lại cùng vị trí sau nhiều số bước khác nhau. Khi đề yêu cầu đến đích sau đúng `K` bước, số bước lại ảnh hưởng điều kiện kết thúc và không thể bỏ bằng lập luận cũ.

Một thành phần suy ra được chỉ là dư thừa khi mọi trạng thái hợp lệ đều tuân theo quan hệ suy ra ấy. Cần nêu quan hệ và điều kiện của nó, không chỉ nhận xét rằng hai chỉ số “có vẻ liên quan”.

## 11. Giữ phương án tốt nhất và loại phương án bị trội

Gộp cùng trạng thái bằng phép lấy tối ưu dựa trên khả năng thay thế tiền tố. Không thể tùy ý bỏ mọi trạng thái có giá trị thấp hơn trạng thái khác.

Trong bài lập lịch, `dp[i][A] = 100` không làm `dp[i][B] = 99` trở nên vô dụng: trạng thái kết thúc bằng `B` có thể chọn `A` ở ngày sau, còn trạng thái kết thúc bằng `A` thì không.

Trong bài có tài nguyên, hai phương án có thể đánh đổi:

```text
Phương án X: dùng 4 đơn vị tài nguyên, được 10 điểm.
Phương án Y: dùng 6 đơn vị tài nguyên, được 12 điểm.
```

Không có phương án nào tốt hơn ở cả hai mặt. Dùng ít tài nguyên có thể chừa chỗ cho lựa chọn giá trị cao về sau.

Một tiêu chí loại phương án cần chứng minh rằng phương án được giữ có thể thay thế mọi phần tiếp tục của phương án bị bỏ, đồng thời cho kết quả không kém. Trong một mô hình tài nguyên phù hợp, “dùng không nhiều tài nguyên hơn và được không ít điểm hơn” có thể là điều kiện trội; nhưng phải kiểm tra quy tắc tương lai, điều kiện chính xác và các mục tiêu phụ của đề.

Đây là lý do không nên tối ưu bằng cách chỉ giữ một cặp “tài nguyên, điểm” có điểm cao nhất trước khi hiểu cấu trúc bài toán.

## 12. Đếm, tối ưu và truy vết cần thông tin khác nhau

### Khi đếm số phương án

Nếu hai lịch sử cùng trạng thái đều là những phương án khác nhau cần đếm, không được chỉ giữ một lịch sử. Có thể tổng hợp số cách bằng phép cộng nếu các nhánh được phân chia không trùng lặp.

Cùng một khóa trạng thái có thể dùng giá trị khác nhau theo yêu cầu:

```text
Có tồn tại hay không:  một giá trị Boolean.
Tổng điểm lớn nhất:    một giá trị tối ưu.
Có bao nhiêu cách:     một số đếm, có thể cần lấy modulo.
```

Khóa trạng thái và phép tổng hợp cần được thiết kế cùng nhau. Một phép gộp đúng cho tối đa hóa không tự đúng cho đếm phương án.

### Khi cần in ra phương án

Giữ hai lớp trong bài lập lịch đủ để tính điểm tối ưu, nhưng không tự giữ các hoạt động đã chọn. Muốn in lịch, có thể lưu lựa chọn tiền nhiệm cho mỗi trạng thái hoặc dùng một phương pháp tính lại phù hợp.

Nếu lưu `parent[i][c]`, kích thước dữ liệu truy vết vẫn tăng theo `n`, dù giá trị điểm được nén còn hai lớp. Phải tính cả phần đó vào bộ nhớ.

Khi đề yêu cầu phương án nhỏ nhất theo thứ tự từ điển trong các phương án tối ưu, chọn tùy ý khi hòa điểm có thể chưa đủ. Quy tắc xử lý hòa cần chứng minh theo yêu cầu bổ sung; không mặc định một tổng điểm là toàn bộ thông tin cần trả lời.

## 13. Một quy trình thiết kế trạng thái có thể lặp lại

### Bước 1: mô tả quyết định và ranh giới xử lý

Viết rõ đang xử lý theo ngày, theo vật, theo vị trí, theo đoạn hay theo tập đã chọn. Ranh giới cho biết phần nào của dữ liệu đã được quyết định và phần nào còn lại.

### Bước 2: liệt kê những gì ảnh hưởng đến tương lai

Bắt đầu từ các điều kiện trong đề: ngân sách còn bao nhiêu, phần tử gần nhất là gì, đã dùng lượt đặc biệt hay chưa, có cần đạt đúng số lượng cuối cùng hay không.

Không đưa mọi biến xuất hiện trong lời giải đệ quy vào trạng thái ngay lập tức. Một số biến chỉ dùng để tính giá trị, một số suy ra được, một số chỉ là dữ liệu đầu vào cố định.

### Bước 3: viết định nghĩa của một ô bằng một câu đầy đủ

Nêu rõ:

```text
Phạm vi đầu vào được xét.
Những điều kiện đã cố định bởi các chỉ số.
Giá trị được lưu là gì.
Trạng thái không khả thi được biểu diễn thế nào.
```

Các từ “đúng bằng”, “không vượt”, “kết thúc tại”, “đã chọn” thường quyết định khởi tạo và đáp án.

### Bước 4: thử phá trạng thái bằng phản ví dụ

Tìm hai lịch sử cùng khóa nhưng khác lựa chọn hợp lệ về sau. Nếu có, thêm hoặc đổi thông tin. Sau đó thử bỏ từng thành phần và giải thích điều gì bị mất.

### Bước 5: viết chuyển trạng thái và chứng minh phép gộp

Mỗi chuyển cần có nguồn hợp lệ, lựa chọn cụ thể và đích đúng nghĩa. Với tối ưu, giải thích vì sao thay một tiền tố bằng tiền tố tốt nhất cùng khóa không ảnh hưởng phần tiếp tục.

### Bước 6: ước lượng số trạng thái và số chuyển

Không chỉ đếm số chiều. Bảng hai chiều có thể lớn hơn bảng ba chiều nếu miền chỉ số khác nhau nhiều.

```text
Thời gian ≈ tổng công việc trên các trạng thái và các phép chuyển.
Bộ nhớ ≈ số ô đồng thời được lưu × kích thước mỗi ô + dữ liệu phụ.
```

Nếu dùng cấu trúc ánh xạ cho trạng thái thưa, cần tính chi phí tra cứu, lưu khóa và phần phụ của từng phần tử. Chỉ lưu trạng thái được thăm có thể tiết kiệm trong một số bài, nhưng không sửa được một khóa đang thiếu thông tin.

### Bước 7: nén bộ nhớ dựa trên phụ thuộc

Vẽ hoặc liệt kê lớp nào đọc lớp nào, rồi xác định thời điểm có thể bỏ một lớp. Nếu cập nhật tại chỗ, chứng minh thứ tự vòng lặp giữ đúng ý nghĩa của nguồn.

Cách phân biệt cập nhật đẩy từ trạng thái hiện tại sang tương lai và cập nhật kéo từ các trạng thái trước được minh họa trong [USACO Guide: Introduction to DP](https://usaco.guide/gold/intro-dp?lang=cpp). Dù chọn cách nào, các giá trị nguồn phải đúng theo thứ tự phụ thuộc.

## 14. Kiểm thử để phát hiện thiếu trạng thái và nén sai

Một vài ca kiểm thử có chủ đích cho bài lập lịch:

| Trường hợp | Kết quả hoặc tính chất cần kiểm tra |
|---|---|
| `n = 0` | Đáp án `0`, không đọc ngày đầu |
| Một ngày `-5 -2 -7` | Đáp án `-2`, không được bỏ chọn |
| Hai ngày `10 9 0` và `100 0 0` | Đáp án `109`, không chọn A hai lần |
| Ba ngày của ví dụ | Đáp án `1109` |
| Mọi điểm đều bằng `0` | Đáp án `0`, nhiều lịch hợp lệ cùng tối ưu |
| Điểm có độ lớn gần `10^9`, nhiều ngày | Kiểu dữ liệu tổng không bị tràn |
| Một hoạt động liên tục có điểm cao nhất | Phải xen hoạt động khác, không tham lam chọn cùng hoạt động |

Có thể đối chiếu với vét cạn khi số ngày nhỏ. Sinh mọi chuỗi hoạt động, loại chuỗi có hai ngày kề nhau giống nhau, tính tổng và lấy lớn nhất. Sau đó so sánh với:

1. Bản DP lưu đầy đủ mọi lớp.
2. Bản DP dùng hai lớp.

Nếu vét cạn và DP đầy đủ khác nhau, kiểm tra định nghĩa, công thức, khởi tạo và cách lấy đáp án. Nếu DP đầy đủ đúng nhưng bản nén khác, tập trung vào thứ tự cập nhật, giá trị chưa khởi tạo hoặc dữ liệu cũ chưa được xóa.

Khi sinh ngẫu nhiên, lưu lại đầu vào và hạt giống nếu có để tái hiện lỗi. Dùng cả điểm âm, điểm bằng nhau và trường hợp rất ngắn. Những ca này thường dễ làm lộ giả định sai hơn các dãy chỉ có điểm dương khác nhau.

Các bước trên là hướng dẫn thực hành cho người học; bài học không đưa ra kết quả chạy đo hiệu năng hay tuyên bố mã đã được chấp nhận trên một hệ thống chấm cụ thể.

## 15. Đọc kết quả hệ thống chấm và chọn việc cần kiểm tra

| Kết quả | Câu hỏi cần đặt ra |
|---|---|
| Wrong Answer | Có gộp hai lịch sử có tương lai khác nhau không? Ý nghĩa “đúng bằng” và “không vượt” có nhất quán không? |
| Wrong Answer sau khi nén | Nguồn chuyển đang thuộc lớp cũ hay đã bị ghi đè bởi lớp mới? |
| Chỉ sai khi có số âm | Có vô tình khởi tạo phương án không hợp lệ bằng `0` hoặc dùng giá trị hợp lệ làm dấu hiệu chưa tính không? |
| Time Limit Exceeded | Số trạng thái và số chuyển thực tế là bao nhiêu? Có giữ lịch sử hoặc một đại lượng dư thừa trong khóa không? |
| Memory Limit Exceeded | Có cần lưu mọi lớp, toàn bộ đầu vào hoặc dữ liệu truy vết đó không? Kích thước mỗi ô là bao nhiêu? |
| Runtime Error | Có truy cập ngoài miền, đệ quy quá sâu hoặc cấp phát bảng quá lớn không? |

Đệ quy có ghi nhớ chỉ tránh tính lại những khóa giống nhau. Nếu khóa thiếu hoạt động cuối, ngân sách hoặc trạng thái ràng buộc cần thiết, việc thêm bộ nhớ đệm sẽ làm lỗi mô hình lan nhanh hơn thay vì sửa nó.

Tương tự, đổi từ mảng sang bảng băm chỉ thay cách lưu và tra cứu. Nó không tự giảm số bài toán con về mặt toán học và không chứng minh hai lịch sử có thể gộp.

## 16. Bài tập tự luyện

### Bài 1: bổ sung ràng buộc

Trong bài lập lịch ba hoạt động, thêm yêu cầu chọn `A` đúng `K` lần trong toàn bộ lịch.

- Đề xuất định nghĩa trạng thái.
- Viết ý nghĩa của một ô, cách chuyển khi chọn `A` và khi chọn hoạt động khác.
- Phân biệt thông tin cần để tính đúng với các lớp có thể bỏ khỏi bộ nhớ.

### Bài 2: kiểm tra biến dư thừa

Một bài chỉ cho phép đi phải hoặc xuống từ `(0, 0)` đến `(R, C)`. Một lời giải dùng `dp[r][c][steps]` để đếm đường đi, không có ràng buộc nào khác phụ thuộc số bước.

- Quan hệ giữa `steps`, `r`, `c` là gì?
- Có thể bỏ chiều nào?
- Nếu cho phép đi trái và đi lên, lập luận nào cần thay đổi?

### Bài 3: phân biệt giá trị và chỉ số

Bài ba lô 0/1 yêu cầu tổng trọng lượng không vượt `W`, nhưng tổng giá trị phải đúng `V`.

Giải thích vì sao chỉ giữ giá trị lớn nhất cho mỗi trọng lượng có thể bỏ mất một lựa chọn cần thiết. Đề xuất một mô hình có thể kiểm tra yêu cầu đúng giá trị, rồi nêu giới hạn nào phải xem trước khi cài đặt.

### Bài 4: tìm lỗi cập nhật

Một vật duy nhất có trọng lượng `2`, giá trị `3`; sức chứa là `4`. Mảng dùng định nghĩa tổng trọng lượng đúng bằng, khởi tạo `dp[0] = 0`, các ô còn lại không khả thi.

Hãy theo dõi cập nhật tăng dần và chỉ ra bước nào khiến một vật bị dùng hai lần. Sau đó giải thích vì sao cập nhật giảm dần tránh được điều đó.

### Gợi ý tự đối chiếu

**Bài 1.** Có thể dùng `dp[i][last][aCount]` là điểm lớn nhất sau `i` ngày, hoạt động cuối `last`, đã chọn `A` đúng `aCount` lần. Chọn `A` làm tăng đếm; chọn `B` hoặc `C` giữ nguyên đếm. Cuối cùng chỉ lấy các trạng thái có `aCount = K`. Có thể chỉ giữ hai lớp theo ngày, nhưng không được bỏ số lần chọn `A` nếu chưa có lập luận thay thế.

**Bài 2.** Khi chỉ đi phải hoặc xuống, `steps = r + c`, nên chiều số bước không phân biệt thêm các đường đến cùng vị trí. Cho phép quay lại làm một vị trí có thể xuất hiện sau nhiều số bước khác nhau; nếu yêu cầu cuối phụ thuộc số bước thì phải mô hình lại.

**Bài 3.** Với đích giá trị chính xác, một phương án có giá trị nhỏ hơn chưa chắc kém hơn: nó có thể kết hợp phần còn lại để đạt đúng `V`. Với giá trị không âm, có thể xét trọng lượng nhỏ nhất để đạt từng tổng giá trị, hoặc tính khả thi theo cả trọng lượng và giá trị nếu miền đủ nhỏ. Phải kiểm tra miền giá trị, sức chứa, số vật và bộ nhớ trước khi chọn.

**Bài 4.** Ở `w = 2`, cập nhật tăng tạo `dp[2] = 3`; đến `w = 4`, nó dùng chính `dp[2]` vừa tạo để được `6`. Khi giảm dần, lúc xử lý `w = 4`, nguồn `dp[2]` vẫn thuộc lớp trước và chưa khả thi, nên không thể tạo lời giải dùng hai bản của cùng vật.

Một trạng thái hiệu quả cần có lời giải thích cho cả những thông tin được giữ và những thông tin bị bỏ. Khi định nghĩa đó rõ ràng, công thức chuyển, khởi tạo, chứng minh và nén bộ nhớ đều có một cơ sở chung để kiểm tra.