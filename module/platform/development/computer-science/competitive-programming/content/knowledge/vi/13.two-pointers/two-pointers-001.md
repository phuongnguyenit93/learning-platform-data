# Nhận diện tính đơn điệu cho kỹ thuật hai con trỏ

Hai con trỏ thường được giới thiệu như một cách thay hai vòng lặp bằng hai chỉ số di chuyển. Nhưng có hai chỉ số chưa đủ để tạo thuật toán nhanh hoặc đúng. Điều cần chứng minh là mỗi lần di chuyển, các ứng viên bị bỏ không thể trở thành đáp án cần thiết về sau, nên con trỏ không phải quay lại.

Nguồn đơn điệu phụ thuộc bài. Tổng cửa sổ có thể không giảm khi mở rộng vì mọi phần tử không âm. Tổng hai phần tử có thể thay đổi theo hướng biết trước vì dãy đã sắp. Số giá trị phân biệt trong cửa sổ có thể không tăng khi bỏ phần tử. Những lý do này khác nhau và không được dùng thay thế tùy ý.

Bài học giúp bạn nhận diện điều kiện áp dụng trước khi chọn khuôn cài đặt. Hai ví dụ chính là đoạn dài nhất có tổng không vượt giới hạn trên dãy không âm và tìm một cặp có tổng mục tiêu trên dãy đã sắp.

## 1. Một phát biểu về tính đơn điệu cần đủ cụ thể

Thay vì nói “bài này có tính đơn điệu”, hãy chỉ rõ:

```text
Đại lượng nào đang thay đổi?
Con trỏ nào di chuyển theo hướng nào?
Các con trỏ hoặc dữ kiện khác đang được giữ cố định ra sao?
Vì sao đại lượng không tăng hoặc không giảm?
Điều đó cho phép loại những ứng viên nào?
```

Ví dụ, với dãy không âm và đầu trái cố định, mở rộng đầu phải không làm tổng đoạn giảm. Với dãy có số âm, phát biểu đó sai.

Với dãy đã sắp không giảm và đầu phải cố định, tăng đầu trái làm giá trị phần tử trái không giảm, nên tổng hai phần tử không giảm. Đây là phát biểu về **hai phần tử ở đầu mút**, không phải tổng toàn đoạn nằm giữa chúng.

Định nghĩa rõ đại lượng tránh một lỗi phổ biến: nhìn cùng một cặp chỉ số rồi áp tính chất của bài cặp sang bài đoạn con.

## 2. Hai dạng chuyển động thường gặp

| Dạng | Miền đang xét | Lý do có thể nhanh |
| --- | --- | --- |
| Cùng tiến từ trái sang phải | Cửa sổ, đoạn hoặc ghép hai dãy | Biên hợp lệ không cần lùi khi đầu còn lại tăng |
| Đi từ hai đầu vào giữa | Cặp trong dãy đã sắp hoặc các ứng viên biên | Mỗi bước loại được một nhóm cặp không thể phù hợp |

Trong cả hai dạng, tổng số lần di chuyển chỉ tuyến tính nếu mỗi con trỏ đi một chiều trong toàn quá trình. Nhưng tổng thời gian còn phụ thuộc chi phí của một lần kiểm tra và cập nhật trạng thái.

Nếu mỗi bước lại quét cả cửa sổ để tính tổng, hai con trỏ di chuyển `O(n)` lần chưa đủ làm toàn bộ thuật toán tuyến tính. Cần duy trì thông tin bằng cập nhật phù hợp.

Một thuật toán đúng cũng chưa chắc dùng hai con trỏ theo cách có lợi: đặt lại đầu phải về đầu trái ở mỗi lượt ngoài có thể khiến nó đi qua cùng vị trí nhiều lần, trở lại bậc hai.

## 3. Cửa sổ không vượt tổng: hai tính chất cần dùng

Cho dãy không âm và giới hạn `S ≥ 0`. Gọi `sum(l,r)` là tổng đoạn đóng `[l,r]`.

Hai tính chất:

1. Với l cố định, tăng r không làm tổng giảm.
2. Với r cố định, tăng l để bỏ phần tử không làm tổng tăng.

Tính chất thứ hai cho phép thu hẹp một cửa sổ đang quá lớn tới khi hợp lệ. Tính chất thứ nhất cho biết một đầu trái đã bị loại vì quá lớn sẽ không thể trở nên hợp lệ chỉ bằng mở rộng về phải sau này.

Cần cả logic khôi phục cửa sổ và logic không phải quay lại. Chỉ chứng minh “bỏ bên trái làm tổng nhỏ đi” chưa tự đủ để loại các đầu trái mãi mãi.

Với số 0, các đại lượng có thể giữ nguyên. “Không giảm” khác “tăng nghiêm ngặt”, nhưng vẫn đủ cho lập luận tổng vượt giới hạn không thể tự giảm khi thêm số không âm. Con trỏ vẫn tiến dù tổng không đổi.

## 4. Nhìn tập đầu trái hợp lệ ở mỗi đầu phải

Với r cố định, nếu `[l,r]` hợp lệ thì mọi đoạn `[l',r]` có `l' ≥ l` cũng hợp lệ, vì chỉ bỏ bớt số không âm.

Do đó, những đầu trái tạo đoạn không rỗng hợp lệ có dạng một đoạn cuối:

```text
0 ... L(r)-1: không hợp lệ.
L(r) ... r: hợp lệ.
```

Có thể không có đoạn không rỗng hợp lệ, khi ấy dùng `L(r) = r + 1` để biểu diễn cửa sổ rỗng.

Khi tăng đầu phải, một đầu trái đã không hợp lệ vẫn không hợp lệ vì tổng không giảm. Vì thế:

```text
L(r + 1) ≥ L(r).
```

Đây là tính đơn điệu của **biên hợp lệ**. Nó cho phép giữ một đầu trái và chỉ tiến thêm, thay vì tìm lại từ 0 cho mỗi r.

Tập hợp lệ liên tiếp cho từng r là một phần quan trọng. Nếu có đầu trái hợp lệ, rồi không hợp lệ, rồi lại hợp lệ theo thứ tự, một biên duy nhất chưa đủ mô tả mọi khả năng.

## 5. Ví dụ 1: đoạn dài nhất có tổng không vượt S

### Đặc tả tự chứa

Cho n số nguyên không âm. Tìm độ dài lớn nhất của đoạn con liên tiếp có tổng không vượt S. Nếu không có đoạn không rỗng hợp lệ, in 0.

```text
1 ≤ n ≤ 200000
0 ≤ a[i] ≤ 10^9
0 ≤ S ≤ 10^14
```

Đầu vào là `n S`, tiếp theo là n phần tử.

```text
Đầu vào:
5 5
2 1 3 0 2

Đầu ra:
3
```

Đoạn `[3,0,2]` có tổng 5, độ dài 3. Không có đoạn dài 4 đạt giới hạn trong dãy này.

### Thuật toán

```text
left = 0, sum = 0, best = 0.
Với right từ 0 đến n−1:
    Thêm a[right] vào sum.
    Trong khi cửa sổ quá lớn:
        Bỏ a[left] khỏi sum.
        Tăng left.
    Cập nhật best bằng độ dài cửa sổ hiện tại.
```

Sau khi thu hẹp, left chính là đầu trái sớm nhất còn tạo đoạn hợp lệ ở đầu phải right. Cửa sổ hiện tại vì vậy dài nhất trong mọi đoạn hợp lệ kết thúc tại right.

### Bảng chạy tay

| right | Thêm giá trị | left sau thu hẹp | Tổng cửa sổ | Độ dài | best |
| --- | --- | --- | --- | --- | --- |
| 0 | 2 | 0 | 2 | 1 | 1 |
| 1 | 1 | 0 | 3 | 2 | 2 |
| 2 | 3 | 1 | 4 | 2 | 2 |
| 3 | 0 | 1 | 4 | 3 | 3 |
| 4 | 2 | 2 | 5 | 3 | 3 |

Khi tới right = 2, đoạn từ 0 có tổng 6 nên đầu trái 0 bị bỏ. Khi tới right = 4, tổng cửa sổ tăng từ 4 lên 6, phải bỏ thêm giá trị 1 ở đầu trái 1. Không có nhu cầu quay lại 0 hoặc 1 sau khi chúng đã bị loại.

## 6. Cài đặt C++17 cho cửa sổ không âm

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
    std::vector<std::int64_t> a(n);
    for (auto& value : a) {
        std::cin >> value;
    }

    int left = 0;
    int best = 0;
    std::int64_t sum = 0;

    for (int right = 0; right < n; ++right) {
        sum += a[right];
        while (left <= right && sum > limit) {
            sum -= a[left];
            ++left;
        }
        best = std::max(best, right - left + 1);
    }

    std::cout << best << '\n';
    return 0;
}
```

### Bất biến tại vị trí cập nhật đáp án

Sau vòng thu hẹp:

- `sum` bằng tổng cửa sổ `[left,right]`, hoặc bằng 0 nếu rỗng.
- Cửa sổ thỏa tổng không vượt limit.
- Mọi đầu trái nhỏ hơn left đều không thể tạo đoạn hợp lệ kết thúc tại right.

Quan hệ cuối có hai nguồn: những đầu trái vừa bỏ bị loại do tổng hiện tại vượt limit; những đầu trái đã bỏ ở lượt trước vẫn bị loại vì thêm phần tử không âm không làm tổng giảm.

Khởi tạo cửa sổ rỗng có tổng 0. Khi mở rộng, thêm đúng phần tử mới; khi thu hẹp, trừ phần tử ở đầu trái cũ trước khi tăng chỉ số. Vì vậy, ý nghĩa của sum được giữ.

Mỗi right được xét một lần, và best là tốt nhất qua mọi đầu phải đã xử lý. Khi kết thúc, mọi đoạn hợp lệ đều có một đầu phải trong số đó, nên đáp án là độ dài lớn nhất toàn dãy.

### Cửa sổ rỗng và kiểu số

Nếu một phần tử riêng cũng lớn hơn limit, vòng thu hẹp có thể bỏ hết cửa sổ, tạo `left = right + 1`. Độ dài lúc đó là 0, phù hợp giao diện. Tính không âm và `limit ≥ 0` giữ tổng rỗng hợp lệ.

Tổng dãy không vượt `200000 × 10^9 = 2 × 10^14`, nên kiểu 64 bit có dấu đủ theo cận này. Không dùng int chỉ vì chỉ số và từng giá trị đầu vào riêng lẻ có thể vừa nó.

## 7. Đếm mọi đoạn hợp lệ từ cùng biên đơn điệu

Nếu đổi yêu cầu thành đếm số đoạn không rỗng có tổng không vượt S, sau khi thu hẹp ở mỗi right, những đầu trái hợp lệ là:

```text
left, left+1, ..., right.
```

Có `right - left + 1` đoạn. Vì vậy thay cập nhật độ dài tốt nhất bằng:

```cpp
answer += right - left + 1;
```

Biến answer cần kiểu đủ rộng. Với n = 200000 và mọi đoạn đều hợp lệ, số đoạn là:

```text
n(n+1)/2 = 20000100000.
```

Trong ví dụ `[2,1,3,0,2]`, S = 5, số đoạn mới theo các đầu phải là `1,2,2,3,3`, tổng 11.

Không dùng công thức cộng này chỉ vì một cửa sổ nào đó đang hợp lệ. Nó cần chứng minh mọi đầu trái từ left tới right đều hợp lệ và mọi đầu trước left đều không hợp lệ. Với một điều kiện khác, tập đầu trái có thể không còn là toàn bộ đoạn cuối ấy.

Nếu yêu cầu tổng đúng bằng S, các đầu trái có tổng nhỏ hơn S không phải đáp án. Có thể cần một biến đổi đếm theo ngưỡng hoặc một cách khác, tùy miền dữ liệu. Không giữ nguyên phép cộng mọi đầu trái sau khi đổi điều kiện bài.
## 8. Phản ví dụ khi tổng có số âm

Xét cùng bài đoạn dài nhất nhưng bỏ bảo đảm không âm:

```text
a = [4, -1]
S = 3.
```

Thuật toán cửa sổ trên gặp phần tử 4, thấy tổng vượt 3 nên bỏ nó. Khi thêm -1, nó không quay lại đầu trái đã loại và chỉ thấy đoạn dài 1.

Trong khi cả dãy có tổng `4 - 1 = 3`, độ dài 2. Đầu trái đã không hợp lệ ở thời điểm trước lại trở nên hợp lệ khi mở rộng về phải. Tính đơn điệu dùng để loại đầu trái không còn đúng.

Đây là phản ví dụ cho việc mở rộng thuật toán sang miền có số âm, không phải một ca hợp lệ để kết luận mã của **bài không âm** sai. Khi đọc đề, phải giữ đúng phạm vi của bảo đảm.

Một tình huống khác là tập đầu trái hợp lệ không liên tiếp. Với `a = [2,-3,2]`, xét đầu phải 2 và S = 1:

```text
Đầu trái 0: tổng 1, hợp lệ.
Đầu trái 1: tổng -1, hợp lệ.
Đầu trái 2: tổng 2, không hợp lệ.
```

Tập hợp lệ không có cùng dạng đoạn cuối như bài không âm. Không thể chỉ tìm một left rồi coi mọi đoạn ngắn hơn kết thúc tại right đều hợp lệ.

Có thể có những bài số âm vẫn giải được bằng hai con trỏ sau một biến đổi hoặc cấu trúc khác. Điều phản ví dụ chỉ bác bỏ là lập luận đơn giản dựa trên tổng không giảm khi thêm phần tử. Không nên biến nó thành quy tắc “mọi bài có số âm đều cấm hai con trỏ”.

## 9. Dãy đã sắp tạo nguồn đơn điệu khác

Xét bài tìm hai vị trí khác nhau có tổng đúng T. Sắp dãy không giảm:

```text
b[0] ≤ b[1] ≤ ... ≤ b[n−1].
```

Giữ hai con trỏ `left < right`, tính tổng **hai phần tử**:

```text
current = b[left] + b[right].
```

Nếu current nhỏ hơn T, với mọi j giữa left+1 và right:

```text
b[left] + b[j] ≤ b[left] + b[right] < T.
```

Không cặp nào còn lại dùng vị trí left có thể đạt T. Có thể bỏ left bằng cách tăng nó.

Nếu current lớn hơn T, với mọi i giữa left và right-1:

```text
b[i] + b[right] ≥ b[left] + b[right] > T.
```

Không cặp nào còn lại dùng vị trí right có thể đạt T. Có thể bỏ right bằng cách giảm nó.

Nếu bằng T, đã có một cặp hợp lệ; bài chỉ cần bất kỳ cặp nên được dừng.

### Vì sao số âm không phá chứng minh này?

Chứng minh dùng quan hệ thứ tự của dãy, không dùng mọi giá trị dương. Các bất đẳng thức vẫn đúng khi có số âm. Ví dụ `[-5,-2,1,7]`, mục tiêu 2, cặp -5 và 7 đạt yêu cầu.

Nguồn đơn điệu ở đây là **sắp xếp**, khác với nguồn **không âm** của tổng cửa sổ. Không hoán đổi hai tiền đề trong lời giải thích.

## 10. Ví dụ 2: tìm cặp và giữ chỉ số gốc

### Đặc tả minh họa

Cho n số nguyên và mục tiêu T. Tìm bất kỳ hai vị trí khác nhau có tổng đúng T; in chỉ số gốc bắt đầu từ 1. Nếu không có, in `-1`.

```text
1 ≤ n ≤ 200000
|a[i]| ≤ 10^9
|T| ≤ 2 × 10^9
```

Ví dụ:

```text
Đầu vào:
5 6
1 1 2 4 9

Một đầu ra hợp lệ:
3 4
```

Vị trí 3, 4 có tổng `2 + 4 = 6`. Dãy đầu vào không được bảo đảm đã sắp, nên chương trình phải chuẩn bị thứ tự và giữ ánh xạ về vị trí gốc.

### C++17

```cpp
#include <algorithm>
#include <cstdint>
#include <iostream>
#include <vector>

struct Item {
    std::int64_t value;
    int original_index;
};

int main() {
    std::ios::sync_with_stdio(false);
    std::cin.tie(nullptr);

    int n;
    std::int64_t target;
    if (!(std::cin >> n >> target)) {
        return 0;
    }

    std::vector<Item> items(n);
    for (int i = 0; i < n; ++i) {
        std::cin >> items[i].value;
        items[i].original_index = i + 1;
    }

    std::sort(items.begin(), items.end(),
              [](const Item& a, const Item& b) {
                  if (a.value != b.value) {
                      return a.value < b.value;
                  }
                  return a.original_index < b.original_index;
              });

    int left = 0;
    int right = n - 1;
    while (left < right) {
        std::int64_t current = items[left].value + items[right].value;
        if (current == target) {
            int first = items[left].original_index;
            int second = items[right].original_index;
            if (first > second) {
                std::swap(first, second);
            }
            std::cout << first << ' ' << second << '\n';
            return 0;
        }
        if (current < target) {
            ++left;
        } else {
            --right;
        }
    }

    std::cout << -1 << '\n';
    return 0;
}
```

Giá trị và tổng được tính theo kiểu 64 bit. Với cận đã cho, kiểu này dư phạm vi cho phép cộng, nhưng việc chọn nó từ đầu cũng giúp không phụ thuộc một phép cộng hẹp rồi mới gán rộng.

`left < right` bảo đảm dùng hai phần tử khác nhau. Hai giá trị bằng nhau vẫn có thể là một cặp hợp lệ nếu nằm ở hai vị trí khác nhau; không xóa các lần xuất hiện trùng trước khi tìm.

Mã sắp hai chỉ số trước khi in cho nhất quán. Điều đó không chứng minh đây là cặp chỉ số nhỏ nhất trong mọi nghiệm; bài chỉ yêu cầu bất kỳ cặp.

## 11. Bất biến của phép tìm cặp từ hai đầu

Bất biến ở đầu vòng:

> Nếu còn tồn tại một cặp đạt T chưa được trả về, có một cặp như vậy với cả hai vị trí nằm trong đoạn chỉ số `[left,right]`.

Ban đầu miền chứa mọi phần tử, nên đúng. Ở nhánh tổng nhỏ, mọi cặp sử dụng left với một vị trí còn lại đều quá nhỏ, nên loại left không mất nghiệm. Ở nhánh tổng lớn, lập luận tương ứng loại right.

Khi hai con trỏ gặp hoặc vượt, miền còn dưới hai vị trí, không tạo được cặp chỉ số khác nhau. Nếu chưa tìm thấy, có thể kết luận vô nghiệm.

Mỗi lượt giảm độ dài miền ít nhất một. Vì vậy có tối đa `n-1` bước kiểm tra khi n ≥ 1, phần quét là `O(n)`. Tổng chương trình là `O(n log n)` do sắp; dữ liệu các phần tử và chỉ số dùng `O(n)`, cùng bộ nhớ phụ của sắp theo cách triển khai.

Nếu đầu vào đã được bảo đảm sắp và chỉ cần giá trị hoặc chỉ số theo thứ tự đó, có thể không cần bước sắp. Không bỏ chi phí chuẩn bị khỏi phân tích khi mã vẫn thực hiện nó.

## 12. Dấu bằng và phần tử trùng thay đổi yêu cầu xử lý

Tìm bất kỳ cặp chỉ cần dừng khi gặp tổng đúng. Nếu đổi thành đếm mọi cặp chỉ số có tổng T, không thể chỉ cộng 1 rồi tăng cả hai con trỏ một lần.

Ví dụ `[1,1,1,3,3]`, T = 4 có `3 × 2 = 6` cặp. Một lần gặp giá trị 1 và 3 đại diện cho nhiều cách chọn vị trí, không chỉ một.

Nếu hai giá trị đầu mút khác nhau, có thể đếm số lần xuất hiện của từng giá trị trong vùng phù hợp rồi nhân số lượng. Nếu hai đầu cùng một giá trị và tổng gấp đôi giá trị ấy bằng T, số cặp từ k vị trí là `k(k-1)/2`.

Đây là một biến thể cần chứng minh và kiểu đếm đủ rộng. Không suy rằng khuôn tìm một nghiệm tự đếm được mọi nghiệm chỉ bằng thay lệnh `return` thành tăng biến đếm.

Tương tự, nếu đề đòi cặp nhỏ nhất từ điển theo chỉ số gốc, thứ tự gặp trong dãy đã sắp theo giá trị chưa bảo đảm quy tắc ấy. Cần thiết kế thêm, không chỉ sắp hai chỉ số của cặp đầu tiên trước khi in.

## 13. Tính chất bao hàm của cửa sổ còn xuất hiện ở nhiều điều kiện

Một điều kiện cửa sổ phù hợp cho dạng “mở rộng phải, thu hẹp trái” thường có cấu trúc:

- Bỏ phần tử khỏi cửa sổ đang hợp lệ không làm nó thành không hợp lệ.
- Một đầu trái đã không hợp lệ không trở nên hợp lệ khi chỉ mở rộng bên phải theo tiến trình cần dùng.
- Trạng thái có thể cập nhật khi thêm, bỏ mà không tính lại toàn bộ.

### Không quá K giá trị phân biệt

Thêm một phần tử không làm số giá trị phân biệt giảm. Bỏ một phần tử không làm nó tăng. Vì vậy, sau khi số phân biệt vượt K, có thể thu hẹp tới khi trở lại hợp lệ.

Cần bảng tần suất để biết khi nào một giá trị thực sự rời cửa sổ. Chỉ giảm số phân biệt ở mọi lần bỏ một phần tử sẽ sai nếu cửa sổ vẫn còn bản sao khác của cùng giá trị.

Khi tăng right, một đầu trái đã tạo hơn K giá trị phân biệt vẫn không thể tự giảm số phân biệt do thêm phần tử. Nguồn đơn điệu được chứng minh theo **tập giá trị**, không theo dấu của số.

### Hiệu lớn nhất và nhỏ nhất không vượt D

Thêm phần tử có thể làm giá trị lớn nhất tăng hoặc nhỏ nhất giảm, nên khoảng biến thiên không giảm; bỏ phần tử không làm khoảng biến thiên tăng. Tính chất cửa sổ có thể phù hợp.

Nhưng cập nhật max, min nhanh khi phần tử rời cần một cấu trúc hỗ trợ phù hợp. Nếu mỗi lần quét lại cả cửa sổ, tổng có thể không tuyến tính. Chứng minh đơn điệu và chọn dữ liệu cập nhật là hai phần riêng.

### Những điều kiện khác cần xét riêng

“Có đúng K giá trị phân biệt”, “tổng đúng S” hoặc “tích có một tính chia hết” chưa tự có cùng miền hợp lệ. Có thể dùng biến đổi theo ngưỡng hoặc kỹ thuật khác, nhưng phải chứng minh rồi mới chọn khuôn.

## 14. Đoạn ngắn nhất đạt tổng là một hướng cập nhật khác

Với dãy không âm và mục tiêu dương, bài tìm đoạn ngắn nhất có tổng ít nhất T có thể mở rộng phải rồi, khi đã đủ, thu hẹp trái để tìm cửa sổ ngắn hơn.

Điểm cập nhật đáp án khác bài tổng không vượt S:

```text
Thêm phần tử bên phải.
Trong khi tổng còn ít nhất T:
    Dùng độ dài hiện tại cập nhật đáp án.
    Bỏ phần tử bên trái để thử ngắn hơn.
```

Nếu chỉ cập nhật sau khi thu hẹp xong, tổng có thể đã không còn đạt T, và bạn đang đo một đoạn không hợp lệ.

Tính không âm vẫn là tiền đề quan trọng cho hướng lập luận. Tuy nhiên, không nên coi một khuôn “while sai thì thu hẹp, sau đó cập nhật” là quy tắc chung cho mọi tối ưu cửa sổ. Có bài cập nhật khi còn hợp lệ rồi mới bỏ, có bài thu hẹp để khôi phục rồi mới cập nhật.

Hãy viết ý nghĩa cửa sổ tại đúng vị trí tính đáp án, cùng lý do những đầu mút đã bỏ không còn cần xét cho mục tiêu cụ thể.
## 15. Chứng minh tuyến tính bằng số lần dịch thật sự

Với hai con trỏ cùng tiến trên dãy n phần tử:

```text
right tăng tối đa n lần.
left tăng tối đa n lần.
```

Dù một lượt right có thể làm left tiến nhiều bước, tổng mọi bước left qua toàn chương trình vẫn không vượt n. Không nhân n lượt ngoài với n bước trong nếu những n bước trong đã là ngân sách chung của toàn bộ quá trình.

Với hai con trỏ từ hai đầu, mỗi lượt tăng left hoặc giảm right. Khoảng cách giữa chúng giảm ít nhất một, nên phần quét cũng tuyến tính.

### Những chi phí cần cộng thêm

- Sắp dữ liệu: có thể `O(n log n)`.
- Duy trì tần suất bằng bảng băm hoặc cấu trúc có thứ tự: phụ thuộc cận của từng thao tác.
- Cập nhật min, max: cần cấu trúc thích hợp và phân tích riêng.
- Tính lại một đại lượng trên cả cửa sổ: có thể tạo chi phí bậc hai.
- Sao chép cửa sổ hoặc tạo chuỗi con mỗi lượt: không phải thao tác hằng số.

Nếu mỗi lần thêm hoặc bỏ cần `O(log n)`, hai con trỏ đi tuyến tính thường cho tổng `O(n log n)`, không phải `O(n)`. Nếu dùng bảng băm, cần phân biệt trung bình hoặc kỳ vọng với trường hợp xấu theo cấu trúc và giả định đang dùng.

Với nhiều test, cộng theo kích thước từng test và cả chi phí đặt lại dữ liệu. Một mảng tần suất miền U bị xóa toàn bộ ở mỗi trong t test tạo thêm `O(tU)`, dù tổng số bước dịch chỉ theo tổng n.

## 16. Sắp xếp có thể tạo đơn điệu nhưng cũng làm mất yêu cầu

Với bài tìm cặp theo giá trị, hoán vị các phần tử vẫn giữ mọi cặp không thứ tự; lưu chỉ số gốc giúp phục hồi vị trí cần in. Vì vậy, sắp xếp là bước hợp lệ trong ví dụ 2.

Với bài đoạn con liên tiếp, sắp xếp thay đổi phần tử nào nằm cạnh nhau. Một đoạn trong dãy đã sắp có thể không tương ứng với đoạn liên tiếp nào của dãy ban đầu.

Ví dụ:

```text
Dãy gốc: [4, 1, 4].
Sau sắp: [1, 4, 4].
```

Hai số 4 không liên tiếp trong dãy gốc nhưng lại liên tiếp sau sắp. Nếu bài quan tâm tính liên tiếp, không thể dùng kết quả trên dãy mới như thể là cùng tập đoạn.

Không được chữa việc tổng có số âm không đơn điệu bằng cách sắp lại rồi giữ nguyên yêu cầu về đoạn gốc. Đó là đổi bài toán, không chỉ tối ưu thứ tự.

Một nguyên tắc trước mọi bước sắp: ghi thông tin nào được giữ, thông tin nào thay đổi và vì sao đầu ra chỉ cần phần được giữ. Nếu không giải thích được, chưa có căn cứ dùng sắp để tạo điều kiện cho hai con trỏ.

## 17. Kiểm thử tính đúng bằng dữ liệu có mục tiêu

### 17.1. Bài cửa sổ tổng không âm

| Dữ liệu | S | Độ dài lớn nhất | Mục đích |
| --- | --- | --- | --- |
| `[0]` | 0 | 1 | Số 0 vẫn tạo đoạn không rỗng hợp lệ |
| `[5]` | 4 | 0 | Cửa sổ rỗng, không có nghiệm không rỗng |
| `[5]` | 5 | 1 | Tổng đúng ngưỡng phải được nhận |
| `[0,0,0]` | 0 | 3 | Không nhầm không giảm với tăng nghiêm ngặt |
| `[1,2,3]` | 6 | 3 | Toàn dãy hợp lệ |
| `[4,1,1]` | 2 | 2 | Bỏ phần tử lớn rồi tiếp tục tạo cửa sổ |
| `[2,1,3,0,2]` | 5 | 3 | Nhiều lần thu hẹp và phần tử 0 |

Với `[0,0,0]`, nếu đang đếm số đoạn thay vì độ dài, đáp án là 6. Hai yêu cầu cần hai phép cập nhật khác nhau dù dùng cùng biên.

Dữ liệu lớn nên kiểm tra tổng 64 bit và hiệu năng. Một dãy toàn giá trị lớn với S nhỏ có thể làm cửa sổ rỗng nhiều lần; một dãy toàn 0 giữ cửa sổ dài và số lượng đoạn lớn. Cả hai đều hợp lệ theo đặc tả, nhưng tạo cấu trúc trạng thái khác nhau.

### 17.2. Bài tìm cặp

Kiểm tra:

```text
Một phần tử: không được dùng cùng vị trí hai lần.
Hai phần tử có tổng đúng T.
Hai giá trị bằng nhau ở hai vị trí khác nhau.
Cặp gồm số âm và số dương.
Không có cặp, tổng mọi khả năng đều nhỏ hoặc đều lớn.
Dãy chưa sắp và cần in chỉ số gốc.
Nhiều cặp đúng: kiểm tra theo tính hợp lệ, không ép trùng một mẫu.
```

Ví dụ `[3]`, T = 6 phải vô nghiệm; `[3,3]`, T = 6 có nghiệm. Nếu dùng điều kiện `left <= right`, bản tìm cặp có thể nhận sai ca một phần tử.

### 17.3. Đối chiếu nhỏ

Với cửa sổ, một bản chậm có thể xét mọi cặp đầu mút, cộng tổng tăng dần rồi lấy độ dài tốt nhất. Với cặp, duyệt mọi `i < j`. Dùng chúng trên nhiều dãy nhỏ theo miền hợp lệ.

Khi sai, lưu đầu vào và kết quả. Tìm bước đầu tiên mà con trỏ loại mất một ứng viên bản chậm còn cần. Đây là bằng chứng trực tiếp để xem lại tính đơn điệu hoặc cập nhật, rõ hơn việc chỉ sửa dấu so sánh đến khi qua mẫu.

## 18. Đặt câu hỏi để phát hiện giả định còn thiếu

Trước khi dùng hai con trỏ, có thể tự hỏi:

1. Với đầu phải cố định, các đầu trái hợp lệ có tạo một vùng liên tiếp không?
2. Khi đầu phải tăng, biên vùng ấy có thể lùi không?
3. Nếu tổng hoặc đại lượng thay đổi, hướng thay đổi được bảo đảm từ dòng nào trong đề?
4. Khi bỏ một đầu mút, đã chứng minh mọi ứng viên dùng nó không cần xét nữa chưa?
5. Dấu bằng có làm thay đổi tính hợp lệ, số cách hoặc điều kiện dừng không?
6. Giá trị trùng và số 0 có phá giả định tăng nghiêm ngặt không?
7. Có được sắp xếp mà không làm mất điều kiện vị trí gốc không?
8. Kiểm tra trạng thái tốn hằng số, logarithm hay phải quét lại?
9. Mỗi con trỏ có thật sự chỉ tiến một chiều trong toàn quá trình không?
10. Đáp án cần một nghiệm, mọi nghiệm, số lượng hay một tối ưu có phá hòa?

Một câu trả lời chưa rõ là nơi cần tìm chứng minh hoặc phản ví dụ. Không nên chọn khuôn chỉ từ từ khóa “đoạn”, “tổng” hoặc “dãy đã sắp”. Cùng chủ đề có thể dẫn đến những thuật toán rất khác vì miền dấu, yêu cầu đúng bằng hoặc quy tắc đầu ra.

## 19. Những lỗi lập luận và cài đặt thường gặp

| Lỗi | Vì sao chưa đủ hoặc sai | Điều chỉnh |
| --- | --- | --- |
| Dùng tổng không âm trong đề có số âm | Đầu trái bị loại có thể lại hợp lệ | Xem lại mô hình và tìm kỹ thuật phù hợp |
| Sắp để cứu bài đoạn liên tiếp | Thay tập ứng viên của dãy gốc | Chứng minh phép sắp giữ yêu cầu trước |
| Cửa sổ hợp lệ nên đã tối ưu | Một cửa sổ ngắn hơn cũng có thể hợp lệ | Chứng minh biên sớm nhất hoặc loại hết ứng viên tốt hơn |
| Hai vòng lồng nhau nên O(n²) | Có thể tổng bước con trỏ chỉ tuyến tính | Đếm tổng lần chỉ số thật sự thay đổi |
| Hai con trỏ nên luôn O(n) | Mỗi bước có thể làm công việc đắt | Tính chi phí cập nhật và tiền xử lý |
| Trừ phần tử sau khi tăng left nhưng vẫn dùng chỉ số mới | Tổng không còn khớp cửa sổ | Bỏ đúng phần tử rời theo thứ tự đã định |
| Dùng một khuôn cập nhật đáp án cho mọi mục tiêu | Có lúc cửa sổ đã không hợp lệ tại vị trí đó | Gắn trạng thái với đúng thời điểm cập nhật |
| Tìm một cặp rồi đổi thành đếm bằng tăng 1 | Mất số lần xuất hiện của giá trị trùng | Gom tần suất hoặc xây phép đếm riêng |
| Đếm bằng int vì mỗi độ dài nhỏ | Tổng số đoạn hoặc cặp lớn | Tính cận đáp án tích lũy |
| Trả chỉ số sau sắp như chỉ số gốc | Sai danh tính phần tử cần in | Lưu ánh xạ chỉ số ban đầu |

Tính đúng và độ phức tạp cần được chứng minh riêng. Một con trỏ không quay lại có thể rất nhanh nhưng sai nếu nó đã loại mất nghiệm. Một cách xét mọi khả năng có thể đúng nhưng không đủ thời gian. Hai con trỏ có ích khi bạn giữ được cả hai yêu cầu.

## 20. Mẫu phân tích ngắn trước khi cài

Với bài cửa sổ:

```text
Trạng thái: sum là tổng đoạn [left,right].
Tiền đề: mọi phần tử không âm, S không âm.
Khi thêm phải: sum không giảm.
Khi bỏ trái: sum không tăng.
Loại an toàn: đầu trái từng quá lớn không thể hợp lệ khi chỉ thêm phải.
Vị trí cập nhật: sau khi thu hẹp xong.
Đáp án ở mỗi right: cửa sổ hợp lệ dài nhất kết thúc tại đó.
Chi phí: mỗi con trỏ tăng tối đa n lần, cập nhật tổng O(1).
```

Với bài cặp:

```text
Trạng thái: mọi cặp chưa loại nằm trong [left,right].
Tiền đề: giá trị đã sắp không giảm.
Tổng quá nhỏ: mọi cặp còn dùng left đều quá nhỏ.
Tổng quá lớn: mọi cặp còn dùng right đều quá lớn.
Dừng: gặp tổng đúng hoặc miền còn dưới hai vị trí.
Chi phí: quét O(n), cộng chi phí sắp nếu có.
```

Hai bản ghi đều dùng từ “loại an toàn”, nhưng lý do khác nhau. Viết rõ điểm đó giúp bạn chuyển kỹ thuật sang bài mới mà không mang theo một giả định không còn được bảo đảm.

## 21. Bài tập tự kiểm tra

### Đề bài

**Bài 1 — Hai tính chất.** Với dãy không âm, vì sao bỏ đầu trái giúp khôi phục tổng không vượt S? Vì sao những đầu trái đã bỏ vẫn không cần quay lại ở các đầu phải sau? Hai câu này dùng hai hướng đơn điệu nào?

**Bài 2 — Phản ví dụ âm.** Với `[4,-1]`, S = 3, thuật toán bỏ 4 ngay khi gặp nó cho kết quả sai thế nào? Phát biểu trong chứng minh nào bị phá?

**Bài 3 — Số 0.** Với `[0,0,0]`, S = 0, độ dài lớn nhất và số đoạn hợp lệ là bao nhiêu? Vì sao tổng không tăng nghiêm ngặt vẫn đủ cho thuật toán đúng?

**Bài 4 — Cặp trên dãy sắp.** Tổng `b[left]+b[right]` nhỏ hơn T. Hãy viết bất đẳng thức cho thấy mọi cặp còn lại sử dụng left đều quá nhỏ. Có cần mọi phần tử dương không?

**Bài 5 — Danh tính.** `[3]`, T = 6 khác `[3,3]`, T = 6 ở điều kiện nào? Vì sao `left < right` và việc không bỏ trùng quan trọng?

**Bài 6 — Thời gian.** Vòng ngoài tiến right, vòng trong tiến left, mỗi con trỏ tăng tối đa n lần. Nếu mỗi kiểm tra lại cộng toàn bộ cửa sổ, có còn bảo đảm O(n) không? Cần duy trì đại lượng theo cách nào?

**Bài 7 — Tần suất.** Khi giới hạn số giá trị phân biệt, bỏ một phần tử x khỏi cửa sổ có luôn làm số phân biệt giảm 1 không? Cần thông tin gì để biết x đã thực sự biến mất?

**Bài 8 — Sắp xếp.** Vì sao sắp có thể dùng cho tìm cặp theo tổng nhưng không tự dùng được cho đoạn liên tiếp của dãy gốc? Giữ chỉ số gốc có tự phục hồi mọi quan hệ kề nhau không?

**Bài 9 — Thời điểm cập nhật.** Bài đoạn ngắn nhất có tổng ít nhất T thu hẹp khi tổng còn đủ. Vì sao nên xét độ dài trước khi bỏ tiếp phần tử trái, khác bài khôi phục tổng không vượt S?

**Bài 10 — Đếm cặp.** `[1,1,1,3,3]`, T = 4 có bao nhiêu cặp chỉ số? Vì sao gặp một cặp rồi tăng cả hai con trỏ và cộng 1 không đủ?

### Gợi ý tự đối chiếu

1. Bỏ số không âm không làm tổng tăng; thêm số không âm bên phải không làm tổng giảm. Điều thứ hai giữ những đầu trái đã quá lớn tiếp tục không hợp lệ về sau.
2. Nó chỉ giữ được đoạn `[-1]` dài 1, trong khi cả dãy có tổng 3 và dài 2. Đầu trái từng quá lớn có thể trở lại hợp lệ do thêm số âm, nên loại vĩnh viễn không còn an toàn.
3. Độ dài 3, số đoạn 6. Lập luận chỉ cần tổng không giảm khi thêm và không tăng khi bỏ; con trỏ vẫn di chuyển dù số 0 không đổi tổng.
4. Với j ≤ right trong miền còn lại, `b[left]+b[j] ≤ b[left]+b[right] < T`. Không cần dương, chỉ cần thứ tự không giảm và phép cộng đúng.
5. Ca đầu chỉ có một vị trí nên không có cặp khác nhau, ca sau có hai vị trí hợp lệ dù giá trị bằng nhau. Điều kiện và cách lưu phải phân biệt vị trí với giá trị.
6. Không; một kiểm tra O(n) lặp O(n) lần có thể cho O(n²). Duy trì tổng bằng thêm, bỏ đúng phần tử để mỗi cập nhật O(1) trong bài tổng.
7. Không nếu còn bản sao khác của x. Giữ tần suất, chỉ giảm số phân biệt khi tần suất sau bỏ về 0.
8. Hoán vị giữ các cặp phần tử nhưng thay tập đoạn liên tiếp. Chỉ số gốc giúp phục hồi danh tính, không tự làm những đoạn theo thứ tự mới thành đoạn liên tiếp cũ.
9. Sau khi thu hẹp tới lúc không còn đủ, cửa sổ đã không hợp lệ. Cần ghi nhận các cửa sổ còn đủ trước khi thử bỏ tiếp; vị trí cập nhật phụ thuộc mục tiêu.
10. Có `3×2=6` cặp. Giá trị trùng đại diện nhiều cách chọn vị trí, nên cần xử lý số lượng tương ứng thay vì đếm một đại diện.

Nhận diện hai con trỏ bắt đầu từ một lập luận về các ứng viên được loại và việc biên không phải quay lại. Hãy xác định nguồn đơn điệu, giữ thông tin cửa sổ hoặc miền cặp đúng với ý nghĩa của nó và tính đủ chi phí mỗi bước. Khi những điều đó được chứng minh, hai chỉ số mới trở thành một thuật toán vừa nhanh vừa đúng.