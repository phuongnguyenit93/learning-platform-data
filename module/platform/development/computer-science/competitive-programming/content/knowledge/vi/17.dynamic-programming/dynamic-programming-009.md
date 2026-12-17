# Tối ưu bộ nhớ bằng cuộn mảng và cập nhật tại chỗ đúng thứ tự

Một bảng quy hoạch động thường lưu mọi trạng thái đã tính, nhưng không phải mọi giá trị cũ đều còn được dùng. Nếu lớp hiện tại chỉ đọc một vài lớp gần nhất, có thể tái sử dụng vùng nhớ của những lớp đã hết vai trò. Đây là cơ sở của cuộn mảng.

Bước khó không nằm ở phép lấy chỉ số modulo. Nó nằm ở việc xác định một ô đang chứa giá trị của lớp nào và có ai còn cần đọc giá trị ấy trước khi bị ghi đè hay không. Một thứ tự cập nhật sai có thể biến bài mỗi vật dùng một lần thành bài dùng nhiều lần, đưa đường đi xuyên qua ô cấm hoặc dùng một ký tự hai lần trong dãy con chung.

Bài học đi từ hai lớp riêng biệt đến cập nhật một mảng, với các ví dụ C++17 về ba lô, lưới và LCS. Mục tiêu là giảm bộ nhớ có căn cứ, đồng thời giữ nguyên ý nghĩa trạng thái và phép chuyển.

## 1. Cuộn mảng không làm biến mất bài toán con

Giả sử có trạng thái:

```text
D[i][s] = kết quả sau khi xử lý i phần tử,
          với điều kiện phụ được biểu diễn bởi s.
```

Nếu công thức chỉ đọc lớp `i - 1`:

```text
D[i][s] = F(D[i - 1][...], dữ liệu phần tử i),
```

thì khi tính xong lớp `i`, lớp `i - 2` không còn cần cho những bước tiếp theo theo công thức này. Có thể dùng hai mảng:

```text
previous[s] = D[i - 1][s]
current[s]  = D[i][s]
```

Sau đó đổi vai trò hai mảng.

Về mặt toán học, trạng thái vẫn phụ thuộc `i`. Chỉ số này được thể hiện bởi vòng lặp thay vì một chiều bảng được lưu cho tất cả các lớp. Không nên kết luận rằng hai bài toán con có cùng `s` ở hai thời điểm khác nhau đã trở thành cùng một bài toán con.

Phân biệt ba việc:

| Thay đổi | Ý nghĩa |
|---|---|
| Loại một thành phần dư thừa khỏi khóa | Thay cách xác định các bài toán con |
| Cuộn nhiều lớp còn vài lớp | Thay vùng nhớ dùng để lưu các lớp |
| Cập nhật tại chỗ | Đọc và ghi các lớp logic khác nhau trên cùng mảng |

Việc cuối cùng đòi hỏi lập luận về thứ tự đọc và ghi cụ thể hơn việc dùng hai mảng tách biệt.

## 2. Vẽ phụ thuộc trước khi giảm bộ nhớ

Với mỗi ô cần tính, viết rõ các nguồn:

```text
D[i][s] đọc D[i - 1][s]?
D[i][s] đọc D[i - 1][s - w]?
D[i][s] đọc D[i][s - 1]?
D[i][s] đọc D[i - 1][s - 1]?
```

Những biểu thức trông gần giống nhau có thể yêu cầu thứ tự hoàn toàn khác.

| Nguồn cần đọc | Khi chỉ dùng một mảng, nguồn phải đang là gì? |
|---|---|
| `D[i - 1][s]` | Giá trị cũ ngay tại ô đích, đọc trước khi ghi |
| `D[i - 1][s - w]` | Giá trị lớp trước tại chỉ số nhỏ hơn |
| `D[i][s - w]` | Giá trị lớp hiện tại tại chỉ số nhỏ hơn |
| `D[i - 1][s - 1]` | Giá trị chéo cũ, có thể đã bị ghi đè khi duyệt tăng |

Nếu cần lớp cũ ở chỉ số nhỏ hơn, duyệt giảm thường giúp giữ nguồn chưa bị cập nhật. Nếu cần lớp mới ở chỉ số nhỏ hơn, duyệt tăng thường tạo nguồn đúng lúc. Từ “thường” không thay cho chứng minh: phải xét tất cả các nguồn của công thức và miền chỉ số.

## 3. Hai lớp riêng biệt là bước trung gian dễ kiểm tra

Xét một vật trọng lượng `w`, giá trị `v`, và bảng ba lô tối đa hóa giá trị với tổng trọng lượng không vượt sức chứa `c`.

Công thức hai chiều:

```text
D[i][c] = D[i - 1][c]                                  nếu c < w
D[i][c] = max(D[i - 1][c], D[i - 1][c - w] + v)        nếu c ≥ w
```

Bản hai lớp có thể viết:

```cpp
for (int c = 0; c <= capacity; ++c) {
    current[c] = previous[c];
    if (c >= weight) {
        current[c] = std::max(current[c], previous[c - weight] + value);
    }
}
previous.swap(current);
```

Mọi nguồn đều đọc từ `previous`, mọi đích đều ghi vào `current`, nên không bị lẫn lớp dù duyệt `c` tăng hay giảm. Ở đây mỗi ô `current[c]` được gán lại đầy đủ trước khi dùng, nên không cần xóa mảng bằng `0` ở đầu lượt.

Sau `swap`, `previous` chứa lớp vừa tính. `current` chứa vùng nhớ từng là lớp trước; dữ liệu đó sẽ được ghi lại ở lượt sau. Chỉ lấy đáp án từ đúng mảng đang đại diện cho lớp cuối.

Với các `std::vector` được dùng thông thường và có bộ cấp phát tương thích, đổi vai trò bằng `swap` không cần sao chép mọi phần tử. Nếu dùng `previous = current`, phép gán vector sao chép dữ liệu, làm phát sinh thêm công việc theo độ dài mảng dù độ phức tạp tổng thể có thể vẫn cùng bậc.

## 4. Bài toán mẫu: ba lô 0/1

### Đề bài

Có `n` vật, vật thứ `i` có trọng lượng nguyên dương `weight[i]` và giá trị không âm `value[i]`. Mỗi vật được chọn tối đa một lần. Tổng trọng lượng các vật được chọn không vượt `W`.

Hãy tìm tổng giá trị lớn nhất. Được phép không chọn vật nào.

Ràng buộc:

```text
0 ≤ n ≤ 500
0 ≤ W ≤ 100000
1 ≤ weight[i] ≤ 10^9
0 ≤ value[i] ≤ 10^9
```

Đầu vào gồm `n W`, sau đó là `n` dòng, mỗi dòng có trọng lượng và giá trị của một vật. In một số nguyên là tổng giá trị lớn nhất.

Ví dụ:

```text
Input
3 5
2 3
3 4
4 5

Output
7
```

Chọn hai vật đầu có tổng trọng lượng `5`, tổng giá trị `7`.

### Ý nghĩa trạng thái

Đặt:

```text
D[i][c] = giá trị lớn nhất khi chọn trong i vật đầu,
          với tổng trọng lượng không vượt c.
```

Vì được chọn tập rỗng và không bắt buộc lấp đầy sức chứa:

```text
D[0][c] = 0 với mọi c từ 0 đến W.
```

Đây là định nghĩa theo **sức chứa cho phép**, không phải tổng trọng lượng phải đúng bằng `c`. Nếu dùng định nghĩa đúng bằng, các trọng lượng chưa đạt được cần được biểu diễn là không khả thi; không thể giữ nguyên khởi tạo tất cả bằng `0`.

### Từ hai lớp đến một mảng

Trước khi xử lý vật mới, đặt `dp[c] = D[i - 1][c]`. Ta muốn thực hiện:

```cpp
dp[c] = std::max(dp[c], dp[c - weight] + value);
```

Phần `dp[c]` bên phải cần giá trị cũ tại chính `c`. Nguồn `dp[c - weight]` cũng phải là lớp cũ vì mỗi vật chỉ được dùng một lần.

Với trọng lượng dương, `c - weight < c`. Nếu duyệt `c` từ lớn xuống nhỏ, chỉ số nguồn chưa được cập nhật trong lượt hiện tại. Do đó nguồn vẫn là `D[i - 1][c - weight]`.

Thứ tự giảm cho ba lô 0/1 và thứ tự tăng cho trường hợp dùng nhiều lần được phân tích trong [cp-algorithms: Knapsack Problem](https://cp-algorithms.com/dynamic_programming/knapsack.html).

## 5. Chứng minh thứ tự giảm giữ đúng lớp cũ

Ngay trước khi cập nhật sức chứa `c` trong vòng giảm:

```text
Các ô ở chỉ số lớn hơn c đã là lớp i.
Ô c và các ô nhỏ hơn c vẫn là lớp i - 1.
```

Vì `weight > 0`, nguồn `c - weight` nằm trong phần chưa cập nhật. Cả hai giá trị dùng để tính ô `c` đều đúng theo công thức hai chiều.

Sau khi cập nhật, ô `c` trở thành lớp `i`, nên bất biến tiếp tục đúng cho chỉ số kế tiếp `c - 1`.

Những ô `c < weight` không thể chọn vật hiện tại. Giữ nguyên chúng đúng với nhánh bỏ qua vật.

### Phản ví dụ nếu duyệt tăng

Chỉ có một vật trọng lượng `2`, giá trị `3`, sức chứa `4`.

Ban đầu:

```text
Sức chứa: 0  1  2  3  4
dp:       0  0  0  0  0
```

Duyệt tăng có thể tạo:

```text
c = 2: dp[2] = max(0, dp[0] + 3) = 3.
c = 4: dp[4] = max(0, dp[2] + 3) = 6.
```

Nhưng `dp[2]` ở bước thứ hai đã dùng chính vật đang xét. Giá trị `6` dùng vật đó hai lần, trái yêu cầu 0/1. Đáp án đúng là `3`.

Đây là lỗi phụ thuộc dữ liệu sau nén bộ nhớ, không phải lỗi của công thức hai chiều ban đầu.

### Chương trình C++17

```cpp
#include <algorithm>
#include <iostream>
#include <vector>

int main() {
    std::ios::sync_with_stdio(false);
    std::cin.tie(nullptr);

    int n, capacity;
    std::cin >> n >> capacity;

    std::vector<long long> dp(capacity + 1, 0);

    for (int i = 0; i < n; ++i) {
        long long inputWeight, value;
        std::cin >> inputWeight >> value;

        if (inputWeight > capacity) {
            continue;
        }

        int weight = static_cast<int>(inputWeight);
        for (int c = capacity; c >= weight; --c) {
            dp[c] = std::max(dp[c], dp[c - weight] + value);
        }
    }

    std::cout << dp[capacity] << '\n';
    return 0;
}
```

Trọng lượng dương lớn hơn sức chứa không thể xuất hiện trong lời giải, nên có thể bỏ qua sau khi đã đọc đủ dòng. Với `W = 0`, không vật nào có trọng lượng dương được chọn và đáp án là `0`.

Tổng giá trị không vượt `500 × 10^9 = 5 × 10^11`, nên dùng `long long`. Thời gian xấu nhất là `O(nW)`, bộ nhớ phụ `O(W)`; chương trình không lưu thêm toàn bộ danh sách vật.

Cuộn mảng giảm bộ nhớ, nhưng không giảm số cặp vật và sức chứa cần xét theo bậc tiệm cận. Một bài có `nW` quá lớn vẫn cần xem lại hướng giải hoặc phép chuyển.

## 6. Khi nào lại cần duyệt tăng?

Đổi đề thành: mỗi loại vật có thể được dùng nhiều lần, trọng lượng vẫn dương. Trạng thái vẫn là giá trị lớn nhất với sức chứa không vượt `c`, nhưng công thức có thể dùng chính lớp hiện tại:

```text
D[i][c] = max(D[i - 1][c], D[i][c - weight] + value).
```

Nhánh thứ hai cho phép lời giải ở `c - weight` đã dùng loại vật `i`. Vì thế, khi nén một mảng, cần nguồn ở chỉ số nhỏ hơn đã được cập nhật cho loại hiện tại:

```cpp
for (int c = weight; c <= capacity; ++c) {
    dp[c] = std::max(dp[c], dp[c - weight] + value);
}
```

Với một loại trọng lượng `2`, giá trị `3`, sức chứa `4`, kết quả `6` lúc này là đúng vì được dùng hai bản.

So sánh trực tiếp:

| Mô hình | Nguồn khi chọn vật | Hướng duyệt sức chứa |
|---|---|---|
| Mỗi vật tối đa một lần | Lớp trước `D[i - 1][c - w]` | Giảm dần |
| Mỗi loại dùng nhiều lần | Lớp hiện tại `D[i][c - w]` | Tăng dần |

Không quyết định hướng duyệt chỉ từ việc bài có tên “ba lô”. Hãy nhìn chỉ số lớp ở nguồn chuyển.

Điều kiện trọng lượng dương cũng cần được giữ. Nếu một loại có trọng lượng `0`, giá trị dương và được dùng vô hạn lần, mục tiêu có thể không có giá trị hữu hạn; đó không còn là trường hợp được xử lý bởi vòng lặp trên.

## 7. Một hàng DP lưới: lớp cũ ở trên, lớp mới bên trái

### Đề bài

Cho lưới `R × C`, mỗi ô là `.` nếu đi được hoặc `#` nếu bị chặn. Đếm số đường từ góc trên trái đến góc dưới phải, mỗi bước chỉ sang phải hoặc xuống. In kết quả modulo `1000000007`.

Ràng buộc:

```text
1 ≤ R, C ≤ 2000
Mỗi hàng là một chuỗi gồm đúng C ký tự . hoặc #.
```

Đầu vào gồm `R C`, sau đó là các hàng lưới.

Ví dụ:

```text
Input
3 3
...
.#.
...

Output
2
```

### Công thức hai chiều

Với ô đi được:

```text
ways[r][c] = ways[r - 1][c] + ways[r][c - 1].
```

Ô bị chặn có `0` đường. Ô bắt đầu có một đường nếu không bị chặn.

Công thức đọc một nguồn của hàng trước và một nguồn của chính hàng hiện tại. Quy tắc nguồn phải được tính trước đích được minh họa trong [USACO Guide: Paths on Grids](https://usaco.guide/gold/paths-grids).

### Ý nghĩa mảng trong lúc quét

Dùng mảng `dp[0..C]`, trong đó cột `0` là biên không có đường. Khi đang tính cột `c` của hàng hiện tại:

```text
dp[c]     trước ghi là ways[r - 1][c], tức ô phía trên.
dp[c - 1] hiện tại là ways[r][c - 1], tức ô bên trái.
```

Vì cần giá trị mới bên trái, phải duyệt cột tăng dần.

Khi gặp `#`, đặt `dp[c] = 0`. Nếu chỉ bỏ qua câu lệnh cập nhật, giá trị hàng trước còn nằm ở cột đó và có thể bị dùng như thể đường đi xuyên qua vật cản.

### Chương trình C++17

```cpp
#include <iostream>
#include <string>
#include <vector>

int main() {
    std::ios::sync_with_stdio(false);
    std::cin.tie(nullptr);

    int rows, cols;
    std::cin >> rows >> cols;

    const long long MOD = 1000000007LL;
    std::vector<long long> dp(cols + 1, 0);
    dp[1] = 1;

    for (int r = 0; r < rows; ++r) {
        std::string row;
        std::cin >> row;

        for (int c = 1; c <= cols; ++c) {
            if (row[c - 1] == '#') {
                dp[c] = 0;
            } else {
                dp[c] = (dp[c] + dp[c - 1]) % MOD;
            }
        }
    }

    std::cout << dp[cols] << '\n';
    return 0;
}
```

`dp[1] = 1` trước khi xử lý hàng đầu là một cách tạo nguồn ảo ngay phía trên ô bắt đầu. Nếu ô đầu bị chặn, giá trị này bị đặt về `0`; nếu không, phép cộng với `dp[0] = 0` tạo đúng một đường đến ô đầu. Không khởi tạo lại nguồn ảo ở các hàng sau.

Thời gian `O(RC)`, bộ nhớ phụ `O(C)` cho mảng và chuỗi hàng đang đọc.

### Theo dõi ví dụ

Bỏ cột biên `0`, các lớp là:

```text
Trước hàng đầu:  [1, 0, 0]
Sau hàng 1:      [1, 1, 1]
Sau hàng 2:      [1, 0, 1]
Sau hàng 3:      [1, 1, 2]
```

Nếu đổi sang quét phải sang trái, ô bên trái chưa được tính cho hàng hiện tại. Chẳng hạn, lưới một hàng ba ô đi được phải có một đường đến ô cuối, nhưng thứ tự ngược không truyền được đầy đủ giá trị trong cùng hàng với cách lưu này.

## 8. LCS một hàng: phải giữ giá trị chéo cũ

Cho hai chuỗi `A`, `B`. Đặt:

```text
L[i][j] = độ dài dãy con chung dài nhất
          giữa i ký tự đầu của A và j ký tự đầu của B.
```

Biên `L[0][j] = L[i][0] = 0`. Công thức:

```text
Nếu A[i - 1] == B[j - 1]:
    L[i][j] = L[i - 1][j - 1] + 1.

Nếu khác nhau:
    L[i][j] = max(L[i - 1][j], L[i][j - 1]).
```

Khi duyệt `j` tăng với một mảng:

| Nguồn | Đang nằm ở đâu trước cập nhật? |
|---|---|
| `L[i - 1][j]`, phía trên | `dp[j]` |
| `L[i][j - 1]`, bên trái | `dp[j - 1]` |
| `L[i - 1][j - 1]`, chéo trên trái | Cần một biến riêng vì `dp[j - 1]` đã bị ghi đè |

Cách giữ giá trị chéo:

```cpp
#include <algorithm>
#include <string>
#include <vector>

int lcsLength(const std::string& a, const std::string& b) {
    std::vector<int> dp(b.size() + 1, 0);

    for (char x : a) {
        int diagonal = 0;

        for (std::size_t j = 1; j <= b.size(); ++j) {
            int above = dp[j];

            if (x == b[j - 1]) {
                dp[j] = diagonal + 1;
            } else {
                dp[j] = std::max(dp[j], dp[j - 1]);
            }

            diagonal = above;
        }
    }

    return dp[b.size()];
}
```

Trước khi ghi `dp[j]`, biến `above` chụp giá trị lớp cũ. Sau khi tính xong ô hiện tại, gán `diagonal = above` để chuẩn bị cho cột tiếp theo.

Phải đặt lại `diagonal = 0` ở đầu mỗi hàng, vì nó ban đầu đại diện cho cột biên `L[i - 1][0]`.

### Phản ví dụ nếu dùng nhầm giá trị trái mới

Với `A = "A"`, `B = "AA"`, LCS có độ dài `1`. Nếu ở nhánh ký tự bằng nhau dùng:

```cpp
dp[j] = dp[j - 1] + 1;
```

thì ô thứ hai có thể lấy `dp[1] = 1` vừa tạo trong cùng hàng để được `2`, tương đương dùng ký tự duy nhất của `A` hai lần. Giá trị đúng phải lấy từ đường chéo của hàng trước.

Hàm có thời gian `O(|A||B|)`, bộ nhớ phụ `O(|B|)`. Do LCS đối xứng theo hai chuỗi, khi chỉ cần độ dài có thể chọn chuỗi ngắn hơn làm chiều mảng để đạt `O(min(|A|, |B|))` bộ nhớ phụ.

Mảng một hàng không tự giữ đủ dữ liệu để khôi phục dãy con bằng cách lần ngược bảng như bản hai chiều. Nhu cầu truy vết phải được tính riêng.

## 9. Không phải công thức nào cũng có một hướng ghi đè an toàn

Giả sử một lớp có ba trạng thái và công thức:

```text
new[A] đọc old[B], old[C].
new[B] đọc old[A], old[C].
new[C] đọc old[A], old[B].
```

Đây là dạng gặp khi mỗi ngày chọn một hoạt động, không được lặp hoạt động của ngày trước.

Nếu ghi trực tiếp `dp[A]` trước, những cập nhật sau còn cần `old[A]`. Nếu ghi `dp[B]` hay `dp[C]` trước cũng gặp vấn đề tương tự. Chỉ đổi thứ tự duyệt ba ô không bảo toàn tất cả nguồn cũ.

Có thể dùng hai mảng, hoặc chụp ba giá trị cũ vào các biến rồi mới ghi kết quả. Số biến tạm là một phần của cách bảo toàn nguồn chuyển, không phải chi tiết có thể bỏ qua khi cố giảm số mảng.

Nếu mỗi lớp rất lớn và quan hệ nguồn phức tạp, giữ hai lớp có thể là lựa chọn đơn giản và đủ bộ nhớ. Không có yêu cầu phải nén đến một mảng nếu lợi ích nhỏ nhưng làm tăng rủi ro cài đặt.

## 10. Cuộn nhiều lớp bằng chỉ số vòng

Nếu lớp `i` đọc cả lớp `i - 1` và `i - 2`, ba vùng nhớ là một cách tách nguồn và đích rõ ràng:

```text
current = i mod 3
oneBack = (i - 1) mod 3
twoBack = (i - 2) mod 3
```

Khi đã khởi tạo đúng các lớp cơ sở, trước khi tính lớp `i` cần đưa vùng `current` về trạng thái ban đầu phù hợp hoặc gán đầy đủ các ô. Dữ liệu cũ trong vùng đó thuộc lớp cách đây ba lượt, không tự biến thành giá trị khởi tạo cho lớp mới.

Nếu công thức đọc `k` lớp trước, giữ `k + 1` lớp là cách trực tiếp để vùng đích không trùng các vùng nguồn. Một số công thức cho phép dùng ít hơn nhờ chụp giá trị hoặc chọn thứ tự ghi, nhưng cần chứng minh riêng.

Tránh tính biểu thức `(i - 2) % 3` khi chưa có lớp đó hoặc khi chỉ số có thể âm. Xử lý các trường hợp cơ sở trước, rồi bắt đầu vòng lặp ở lớp mà các nguồn đã được định nghĩa.

### Khi không thể chỉ giữ vài lớp gần nhất

Nếu `D[i]` đọc nhiều `D[j]` với mọi `j < i`, không thể tự động giữ hai giá trị cuối. Ví dụ, LIS theo vị trí cuối có thể cần trạng thái ở một vị trí xa trước đó.

Đôi khi có thể thay nhiều giá trị cũ bằng một cấu trúc tổng hợp đủ thông tin, nhưng đó là một tối ưu khác cần xây dựng từ phép chuyển. Việc nhìn thấy một chiều `i` không chứng minh rằng chiều đó có thể cuộn còn hai lớp.

## 11. Khi nào phải đặt lại mảng tái sử dụng?

Điều quyết định là mỗi ô có được gán đầy đủ trước khi đọc giá trị đích cũ hay không.

### Gán đầy đủ

Trong bản hai lớp của ba lô:

```cpp
current[c] = previous[c];
```

rồi mới xét thêm nhánh chọn. Mỗi ô có điểm bắt đầu đúng trong lượt đó, nên dữ liệu cũ tại `current[c]` không ảnh hưởng.

### Cộng hoặc lấy tối ưu vào đích

Nếu viết theo kiểu đẩy đóng góp từ nguồn:

```cpp
current[next] += previous[state];
```

thì `current` phải được đưa về `0` trước khi cộng cho lớp mới. Tương tự:

| Mục tiêu và cách cập nhật | Giá trị thường dùng cho đích chưa nhận đóng góp |
|---|---|
| Đếm bằng phép cộng | `0` |
| Khả thi bằng OR | `false` |
| Tối thiểu hóa | Dấu hiệu không khả thi lớn, thường gọi `INF` |
| Tối đa hóa với trạng thái có thể không đạt | Dấu hiệu không khả thi nhỏ, hoặc cờ khả thi riêng |

Không phải bài tối đa hóa nào cũng đặt về `0`: nếu giá trị hợp lệ có thể âm hoặc trạng thái chưa tồn tại, `0` có thể tạo một phương án giả.

### Ví dụ đếm chọn hoặc bỏ mỗi phần tử

Với số cách theo tổng, mỗi lớp tạo từ hai nhánh chọn hoặc bỏ một phần tử. Có thể dùng:

```cpp
std::fill(current.begin(), current.end(), 0);

for (int sum = 0; sum <= target; ++sum) {
    current[sum] = (current[sum] + previous[sum]) % MOD;
    if (weight <= target - sum) {
        current[sum + weight] =
            (current[sum + weight] + previous[sum]) % MOD;
    }
}

previous.swap(current);
```

Nếu bỏ `fill`, những số cách của một lớp cũ trong vùng tái sử dụng có thể được cộng thêm như thể thuộc lớp mới.

Ở các bài mà mỗi lớp có miền chỉ số hợp lệ thay đổi, cũng cần bảo đảm không đọc các ô ngoài miền đang hợp lệ nhưng còn chứa dữ liệu của lượt trước. Có thể xóa cả vùng hoặc kiểm soát chặt phạm vi đọc và ghi; phải chọn một cách rõ ràng.

## 12. Sao chép dữ liệu và dùng chung vùng nhớ

Hai tên biến không bảo đảm hai vùng nhớ độc lập.

Trong C++:

```cpp
auto& current = previous;
```

tạo một tham chiếu tới cùng vector, không tạo lớp mới. Ghi vào `current` cũng thay đổi `previous`.

Ngược lại:

```cpp
auto current = previous;
```

với `std::vector` tạo một bản sao dữ liệu. Nó tách được hai lớp, nhưng có chi phí sao chép và có thể cấp phát. Nếu muốn dùng hai mảng lặp lại nhiều lần, thường nên cấp phát trước rồi gán từng ô theo công thức hoặc đổi vai trò sau mỗi lớp.

Trong Python, mẫu sau cũng tạo dùng chung hàng:

```python
rows = [[0] * width] * 2
```

Cả hai phần tử ngoài cùng cùng tham chiếu đến một danh sách hàng. Cách tạo hai hàng độc lập là:

```python
rows = [[0] * width for _ in range(2)]
```

Tương tự, `previous = current` trong Python không sao chép danh sách. Nếu thuật toán cần hai lớp độc lập, phải giữ hoặc tạo hai đối tượng riêng theo đúng cách lưu đã chọn.

Các lỗi dùng chung vùng nhớ thường khiến bản có vẻ dùng hai hàng thực chất hoạt động như cập nhật tại chỗ mà không có thứ tự an toàn.

## 13. Tính mức giảm bộ nhớ và những giới hạn còn lại

Với bài ba lô mẫu, giả sử mỗi `long long` chiếm 8 byte, `n = 500`, `W = 100000`:

| Cách lưu giá trị DP | Số byte dữ liệu theo công thức |
|---|---:|
| Toàn bộ `(n + 1) × (W + 1)` ô | 400804008 |
| Hai lớp, mỗi lớp `W + 1` ô | 1600016 |
| Một lớp `W + 1` ô | 800008 |

Những con số này tính phần tử của mảng theo giả định kích thước kiểu dữ liệu, chưa gồm đối tượng vector, dữ liệu nhập, ngăn xếp, bộ cấp phát hoặc phần khác của chương trình. Chúng không phải mức bộ nhớ đã đo khi chạy.

Cần tính cả các cấu trúc còn được giữ sau nén:

- Nếu vẫn lưu toàn bộ lưới đầu vào, bộ nhớ toàn chương trình của bài lưới vẫn có phần `O(RC)`, dù DP chỉ còn `O(C)`.
- Nếu lưu bảng cha cho mọi lớp để truy vết, phần dữ liệu cha có thể vẫn tăng theo số trạng thái đầy đủ.
- Nếu sao chép mảng lớn hoặc giữ nhiều giá trị tạm, bộ nhớ cực đại có thể cao hơn số ô của mảng chính.
- Nếu dùng đệ quy, ngăn xếp lời gọi cũng cần được tính vào bộ nhớ phụ.

Mảng rất lớn đặt cục bộ có thể vượt giới hạn ngăn xếp riêng của môi trường. Chọn cấu trúc cấp phát phù hợp, chẳng hạn `std::vector`, không làm mất nhu cầu ước lượng tổng bộ nhớ, nhưng giúp tránh việc vô tình đặt toàn bộ bảng lớn vào ngăn xếp.

Giảm bộ nhớ có thể cải thiện tính cục bộ truy cập, nhưng không có bảo đảm mọi trường hợp chạy nhanh hơn theo một hệ số cố định. Nếu thời gian là vấn đề chính, cần đo trên dữ liệu gần giới hạn và xác định đúng công việc còn chiếm thời gian.

## 14. Quy trình nén bộ nhớ có thể kiểm chứng

1. **Viết định nghĩa và công thức không nén.** Nêu rõ từng nguồn thuộc lớp nào.
2. **Đánh dấu thời điểm đọc cuối của mỗi giá trị cũ.** Chỉ ghi đè sau khi không còn chuyển nào cần nó, hoặc đã sao lưu phần cần thiết.
3. **Chọn số vùng nhớ.** Hai lớp là bước khởi đầu thuận tiện khi chỉ đọc lớp trước.
4. **Viết bất biến cho vòng lặp.** Ví dụ phần bên phải đã là lớp mới, phần bên trái còn là lớp cũ trong ba lô 0/1.
5. **Xác định cách khởi tạo vùng tái sử dụng.** Gán đầy đủ, sao chép nền hoặc đặt về giá trị trung hòa phù hợp.
6. **Kiểm tra biên.** Trạng thái rỗng, ô cấm, chỉ số nguồn ngoài miền và lớp cơ sở phải giữ đúng nghĩa.
7. **Đối chiếu bản nén với bản đầy đủ trên dữ liệu nhỏ.** Nếu khác, tìm trạng thái đầu tiên sai và xem các nguồn đã bị ghi đè chưa.
8. **Tính lại bộ nhớ toàn chương trình.** Bao gồm đầu vào, truy vết và đối tượng tạm, không chỉ mảng DP.

Nên giữ bản đơn giản làm lời giải tham chiếu trong giai đoạn thực hành. Sau khi các kiểm tra thích hợp đã đạt, không cần tăng số biến thể chỉ để đạt số mảng ít hơn.

## 15. Các ca kiểm thử đánh vào thứ tự và dữ liệu cũ

| Nhóm | Ca nhỏ | Kết quả hoặc mục đích |
|---|---|---|
| Ba lô 0/1 | Một vật `(2, 3)`, `W = 4` | Đáp án `3`, phát hiện dùng lặp do duyệt tăng |
| Ba lô dùng nhiều lần | Một loại `(2, 3)`, `W = 4` | Đáp án `6`, phát hiện dùng nhầm thứ tự giảm |
| Ba lô 0/1 | Không có vật hoặc `W = 0` | Đáp án `0` theo đề mẫu |
| Ba lô 0/1 | Hai vật `(2, 3)`, `W = 4` | Đáp án `6`, hai vật trùng thuộc tính vẫn là hai vật |
| Lưới | Một ô `.` | Có `1` đường |
| Lưới | Một ô `#` | Có `0` đường |
| Lưới | Một hàng `...` | Có `1` đường, kiểm tra truyền từ trái |
| Lưới | Một cột gồm `.`, `#`, `.` | Có `0` đường, phải xóa nguồn qua vật cản |
| LCS | `"A"`, `"AA"` | Độ dài `1`, phát hiện dùng trái mới thay cho chéo cũ |
| LCS | Một chuỗi rỗng | Độ dài `0` |
| LCS | `"ABC"`, `"BAC"` | Độ dài `2` |

Ngoài các ca riêng, nên chạy nhiều lượt trạng thái để vùng cuộn được tái sử dụng. Một lỗi quên xóa vùng có thể chưa xuất hiện ở lần đầu vì vùng nhớ ban đầu đang bằng `0`.

Có thể sinh dữ liệu nhỏ để so sánh:

```text
Bản DP lưu toàn bộ bảng.
Bản dùng hai lớp.
Bản cập nhật tại chỗ.
```

Ba lô 0/1 nhỏ còn có thể đối chiếu với vét cạn tập vật; lưới nhỏ có thể liệt kê đường đi. Khi sinh ngẫu nhiên, lưu lại đầu vào và hạt giống nếu có để tái hiện sai khác.

Các quy trình kiểm thử ở đây là hướng dẫn dành cho người học; tài liệu không đưa ra kết quả đo bộ nhớ thực tế hoặc tuyên bố các đoạn mã đã được chấp nhận trên hệ thống chấm.

## 16. Đọc biểu hiện lỗi sau khi nén

| Biểu hiện | Điểm cần xem trước |
|---|---|
| Đáp án ba lô 0/1 lớn bất thường | Nguồn có lấy từ lớp mới và dùng lại vật hiện tại không? |
| Lưới vẫn có đường sau ô chặn | Có đặt ô trong mảng cuộn về `0` không? |
| LCS dài hơn chuỗi ngắn hơn | Có dùng giá trị trái mới làm giá trị chéo cũ không? |
| Chỉ sai từ lớp thứ ba trở đi | Vùng tái sử dụng có còn đóng góp của lớp cũ không? |
| Bản hai hàng sai giống bản một hàng | Hai hàng có dùng chung vùng nhớ hoặc tham chiếu không? |
| Chỉ sai khi giá trị âm | Dấu hiệu không khả thi và giá trị nền có đúng nghĩa không? |
| MLE dù DP đã nén | Có còn giữ bảng đầu vào, bảng cha hoặc nhiều bản sao lớn không? |
| TLE sau khi nén | Có cấp phát hoặc sao chép mảng trong mỗi vòng, hay số chuyển vốn đã quá lớn không? |

Nếu bản đầy đủ và bản nén khác nhau, tạm ghi trạng thái sau mỗi lớp trên dữ liệu rất nhỏ để xác định lần đầu khác. Sau đó đối chiếu với công thức hai chiều: từng giá trị nguồn trong mã đang là lớp nào tại đúng thời điểm đọc?

Đó thường là câu hỏi trực tiếp nhất để tìm lỗi cuộn mảng.

## 17. Bài tập tự luyện

### Bài 1: chọn hướng cập nhật

Với trọng lượng dương `w`, hãy xác định hướng duyệt hoặc vùng nhớ cần thiết cho ba công thức:

```text
A: D[i][s] = max(D[i - 1][s], D[i - 1][s - w] + v).
B: D[i][s] = max(D[i - 1][s], D[i][s - w] + v).
C: D[i][s] = D[i - 1][s - 1] + D[i][s - 1].
```

Với công thức C, giải thích cần giữ thông tin nào nếu chỉ dùng một mảng.

### Bài 2: tìm lỗi vùng nhớ tái sử dụng

Một DP đếm dùng hai hàng và thực hiện `current[next] += previous[state]` cho mọi phép chuyển, sau đó đổi vai trò hai hàng. Nó chỉ đặt các hàng bằng `0` trước toàn bộ thuật toán.

Vì sao sau nhiều lớp có thể đếm sai? Phải đặt lại vùng nào, vào thời điểm nào và bằng giá trị nào?

### Bài 3: kiểm tra LCS

Theo dõi từng giá trị `dp[j]`, `above`, `diagonal` khi tính LCS cho `"A"` và `"AA"`. So sánh với bản sai dùng `dp[j - 1] + 1` ở nhánh ký tự bằng nhau.

### Bài 4: dữ liệu còn lại sau nén

Một bài lưới `R × C` dùng DP một hàng nhưng vẫn lưu ma trận đầu vào và một ma trận cha để truy vết. Hãy viết độ phức tạp bộ nhớ toàn chương trình và giải thích vì sao không thể chỉ ghi `O(C)`.

### Gợi ý tự đối chiếu

**Bài 1.** A cần nguồn nhỏ hơn thuộc lớp cũ, nên có thể duyệt giảm. B cần nguồn nhỏ hơn thuộc lớp mới, nên duyệt tăng. C cần đồng thời giá trị cũ tại chỉ số trước và giá trị mới tại chỉ số trước; có thể duyệt tăng nhưng phải sao lưu giá trị cũ vào biến tạm tương tự cách giữ đường chéo.

**Bài 2.** Hàng làm đích còn chứa số cách của một lớp trước đó và phép `+=` giữ lại chúng. Đặt hàng đích về `0` trước khi cộng các đóng góp của lớp mới, hoặc thay bằng cách gán đầy đủ có ý nghĩa tương đương.

**Bài 3.** Ở mỗi cột của hàng duy nhất, giá trị chéo cũ là `0`, nên cả hai ô kết quả đều bằng `1`. Sau cột đầu, giá trị trái mới là `1`; dùng nó cho cột hai sẽ tạo `2`, vượt số ký tự của chuỗi thứ nhất.

**Bài 4.** Hai ma trận vẫn cần số ô theo `RC`, nên bộ nhớ toàn chương trình là `O(RC)` dù phần DP giá trị chỉ dùng `O(C)`. Muốn giảm tiếp cần xem yêu cầu đọc dữ liệu và truy vết, rồi chọn phương pháp lưu hoặc tính lại phù hợp.

Cuộn mảng đúng dựa trên vòng đời của dữ liệu: giữ một giá trị cho đến lần đọc cuối, ghi đè khi an toàn và bảo toàn các nguồn cần dùng bằng thứ tự hoặc biến tạm. Khi giải thích được điều đó cho từng phép chuyển, việc giảm bộ nhớ sẽ có một lập luận rõ ràng để đối chiếu với mã.