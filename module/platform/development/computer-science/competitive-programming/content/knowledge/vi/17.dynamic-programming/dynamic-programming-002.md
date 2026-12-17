# Thiết kế chuyển trạng thái, điều kiện đầu và thứ tự tính

Một lời giải quy hoạch động không chỉ gồm một mảng `dp` và vài vòng lặp. Để tính đúng, ba phần phải khớp với nhau: công thức chuyển mô tả đúng mọi khả năng, điều kiện đầu biểu diễn đúng những bài toán nhỏ nhất, và thứ tự tính bảo đảm mọi giá trị được đọc đã có ý nghĩa cần thiết.

Chỉ một thay đổi nhỏ như khởi tạo toàn bộ bảng bằng 0 hoặc duyệt sức chứa theo chiều tăng thay vì giảm có thể làm chương trình trả lời một bài toán khác. Trong lập trình thi đấu, cách tránh lỗi hiệu quả là gắn mỗi ô bảng với một phát biểu chính xác rồi chứng minh từng bước tính theo phát biểu đó.

Bài này trình bày một quy trình thiết kế, hai chương trình C++17 hoàn chỉnh và các ví dụ đối chiếu về thứ tự cập nhật. Các kết quả nhỏ trong bảng được suy ra để người học tự kiểm tra; chúng không phải báo cáo chạy mã hay kết quả nộp bài trên hệ thống chấm.

## 1. Bắt đầu từ hợp đồng của trạng thái

Trước khi viết chuyển trạng thái, cần có một câu đủ rõ để trả lời:

> `dp[...]` là giá trị gì, trên tập các phương án nào, và đã xử lý đến đâu?

Ví dụ tốt:

```text
dp[x] = số đồng ít nhất để tạo đúng tổng x,
        khi được dùng không giới hạn các mệnh giá đã cho.
```

Ví dụ chưa đủ:

```text
dp[x] = đáp án tốt nhất ở x.
```

Câu thứ hai chưa nói `x` là vị trí hay tổng, “tốt nhất” là nhỏ nhất hay lớn nhất, và có được dùng lại một phần tử hay không.

Một trạng thái có ích cần xác định được:

- **Miền chỉ số:** các giá trị nào hợp lệ, chẳng hạn `0 <= x <= X`.
- **Phương án hợp lệ:** tạo đúng tổng hay không vượt tổng, dùng các đồ vật nào, được lặp lại không.
- **Đại lượng lưu:** khả thi, số cách, chi phí nhỏ nhất hay lợi ích lớn nhất.
- **Trường hợp không có phương án:** dùng 0, vô cùng, âm vô cùng hay một cờ riêng.

Dữ liệu đầu vào cố định như bảng ô cấm hoặc danh sách mệnh giá không nhất thiết nằm trong chỉ số trạng thái, nhưng vẫn là một phần của bài toán đang được tính. Không tái sử dụng một bảng cũ cho dữ liệu mới mà chưa khởi tạo phù hợp.

## 2. Tìm chuyển trạng thái bằng cách phân loại lời giải

Một cách xây công thức đáng tin cậy là nhìn vào bước cuối hoặc lựa chọn đầu tiên của một lời giải hợp lệ.

### 2.1. Tách theo bước cuối

Một đường đi đến ô `(r, c)` chỉ được đi sang phải hoặc xuống dưới. Bước cuối đến ô này phải từ `(r - 1, c)` hoặc `(r, c - 1)`. Với các ô hợp lệ:

```text
ways[r][c] = ways[r - 1][c] + ways[r][c - 1]
```

Công thức được tạo từ cấu trúc của lời giải, không phải đoán từ hình dạng của mảng.

### 2.2. Tách theo lấy hoặc bỏ

Với bài ba lô 0/1, khi xét đồ vật cuối trong một tiền tố, mỗi lời giải thuộc một trong hai nhóm: không lấy đồ vật ấy hoặc lấy nó đúng một lần. Hai nhóm dẫn về những trạng thái chỉ dùng các đồ vật trước.

Giữ chiều số đồ vật trong mô hình làm rõ điều kiện “mỗi đồ vật dùng tối đa một lần”, ngay cả khi chương trình sau đó nén bảng thành một mảng.

### 2.3. Tách theo vị trí cuối của một đoạn

Nếu chia tiền tố mảng thành các đoạn, có thể cố định điểm bắt đầu của đoạn cuối. Với mỗi điểm bắt đầu, phần trước là một trạng thái nhỏ hơn, còn đoạn cuối có thể tính chi phí riêng.

Điều quan trọng là tìm được một phân loại bao phủ mọi lời giải hợp lệ. Không phải mọi bài có các chỉ số tương tự nhau đều có cùng công thức.

## 3. Bốn câu hỏi để kiểm tra một chuyển trạng thái

Với mỗi công thức, hãy kiểm tra:

1. **Tính hợp lệ:** ghép từ một phương án của trạng thái trước có luôn tạo ra phương án hợp lệ của trạng thái hiện tại không?
2. **Tính đầy đủ:** mọi phương án của trạng thái hiện tại có thể được đưa về ít nhất một chuyển đã xét không?
3. **Tính trùng:** cùng một phương án có được tạo ra qua nhiều chuyển không, và điều đó có phù hợp với đại lượng đang tính không?
4. **Chi phí ghép:** sau khi chuyển, phải cộng, lấy lớn nhất, nhân số cách hay dùng phép toán nào khác?

Bài đếm cần đặc biệt thận trọng với tính trùng. Nếu cộng số phương án của nhiều nhóm, các nhóm cần rời nhau hoặc phải có cách xử lý phần giao. Với bài tối ưu, cùng một ứng viên xuất hiện nhiều lần thường không làm sai phép `min` hoặc `max`, nhưng vẫn có thể tăng thời gian.

| Mục tiêu | Giá trị thường lưu | Phép kết hợp thường gặp |
|---|---|---|
| Có tồn tại phương án? | Đúng/sai | OR các khả năng |
| Đếm phương án | Số cách | Cộng những nhóm phương án rời nhau |
| Chi phí nhỏ nhất | Một giá trị hoặc vô cùng | Min của chi phí trước cộng chi phí mới |
| Lợi ích lớn nhất | Một giá trị hoặc âm vô cùng | Max của lợi ích trước cộng lợi ích mới |

Bảng là gợi ý về cấu trúc, không thay cho định nghĩa bài toán. Nếu một phương án gồm hai phần được chọn độc lập, số cách ghép có thể là tích số cách của hai phần, rồi mới cộng qua các trường hợp.

## 4. Điều kiện đầu là các bài toán đã có đáp án

Điều kiện đầu không phải các số được điền chỉ để vòng lặp chạy. Mỗi giá trị cơ sở phải có một lý do theo đúng nghĩa trạng thái.

### 4.1. Đếm: trạng thái rỗng thường có một cách

Nếu đếm cách tạo tổng 0 bằng cách không chọn gì, có đúng một cách rỗng:

```text
ways[0] = 1
```

Nếu đặt bằng 0, các chuyển dựa vào nó có thể không bao giờ tạo được cách nào. Tuy nhiên, không phải mọi trạng thái có chỉ số 0 đều bằng 1. Những trạng thái không đạt được phải bằng 0 trong bài đếm, và một điểm bắt đầu bị cấm cũng không có một đường đi hợp lệ.

### 4.2. Tối thiểu: 0 cho điểm xuất phát, vô cùng cho chưa đạt được

Với số đồng ít nhất tạo đúng tổng:

```text
best[0] = 0
best[x] = vô cùng với x > 0 trước khi tìm được cách tạo x
```

Tạo tổng 0 không cần đồng nào. Ngược lại, khởi tạo `best[5] = 0` tuyên bố có thể tạo tổng 5 mà không dùng đồng nào, trái với định nghĩa.

### 4.3. Tối đa: có thể cần âm vô cùng

Với bài chọn đồ vật có tổng khối lượng **đúng bằng** `w`, các khối lượng chưa tạo được phải là không đạt được, thường biểu diễn bằng âm vô cùng khi tối đa hóa lợi ích.

Nếu khởi tạo mọi ô bằng 0, chương trình có thể dùng một tổng khối lượng chưa đạt được như một phương án thật rồi ghép đồ vật tiếp theo vào đó.

Nếu đề cho phép chọn rỗng và trạng thái nghĩa là khối lượng **không vượt** sức chứa, giá trị cơ sở 0 cho mọi sức chứa có thể đúng. Hai kiểu khởi tạo khác nhau vì hai trạng thái có nghĩa khác nhau.

### 4.4. Tách ba khái niệm

Cần phân biệt:

- Chưa được tính.
- Đã tính và không có phương án.
- Đã tính và đáp án hợp lệ bằng 0.

Trong DP từ dưới lên với thứ tự đã chứng minh đúng, một giá trị vô cùng có thể biểu diễn không đạt được. Trong ghi nhớ từ trên xuống, còn cần biết ô đã được tính hay chưa; có thể dùng giá trị đánh dấu không thuộc miền đáp án hoặc mảng `visited` riêng.

Không dùng 0 làm dấu chưa tính nếu 0 cũng có thể là một đáp án hợp lệ và việc tính lại gây nhiều công việc lặp.

## 5. Thứ tự tính là một thứ tự phụ thuộc

Nếu trạng thái B cần kết quả của trạng thái A, khi tính B thì A phải đã hoàn tất theo đúng nghĩa công thức yêu cầu. Có thể hình dung một cạnh phụ thuộc:

```text
A đã biết -> B được tính từ A
```

Nếu các phụ thuộc không tạo chu trình, có thể tính theo một thứ tự mà mọi nguồn đứng trước đích, tức một thứ tự tô-pô của đồ thị trạng thái.

| Trạng thái | Phụ thuộc | Thứ tự phù hợp |
|---|---|---|
| Tổng x với mệnh giá dương | Các tổng `x - c < x` | x tăng dần |
| Ô lưới đi xuống hoặc phải | Ô phía trên, ô bên trái | Hàng từ trên xuống, cột từ trái sang phải |
| LCS của hai hậu tố | Các chỉ số phía sau | Chỉ số giảm dần theo công thức hậu tố |
| Chi phí tối ưu của đoạn | Các đoạn ngắn hơn | Độ dài đoạn tăng dần |
| Ba lô dùng i đồ vật đầu | Hàng `i - 1` | Số đồ vật tăng dần |

Thứ tự không nhất thiết duy nhất. DP lưới cũng có thể tính theo đường chéo `r + c` tăng dần, vì mỗi bước đi làm tổng tọa độ tăng đúng một. Mọi thứ tự đáp ứng quan hệ phụ thuộc đều có thể phù hợp.

Nếu công thức tạo chu trình, không thể chỉ đổi chiều vòng lặp rồi mặc định đã có DP đúng. Có thể cần thêm một chiều như số bước đã dùng, giới hạn chiều dài, hoặc một thuật toán khác phù hợp với bài toán.
## 6. Ví dụ 1: đếm đường đi trên lưới có ô cấm

### 6.1. Đề bài

Cho lưới `R` hàng, `C` cột. Ô `.` được đi qua, ô `#` bị cấm. Xuất phát từ `(0, 0)`, cần đến `(R - 1, C - 1)`. Mỗi bước chỉ được sang phải hoặc xuống dưới. Đếm số đường đi theo mô-đun `1000000007`.

Giới hạn cho chương trình minh họa:

```text
1 <= R, C <= 2000
Mỗi hàng có đúng C ký tự '.' hoặc '#'.
```

Một đường đi được xác định bởi chuỗi ô đã đi qua. Không được đi qua ô cấm, kể cả ô xuất phát hoặc ô đích.

### 6.2. Trạng thái và điều kiện đầu

```text
ways[r][c] = số đường đi hợp lệ từ (0, 0) đến (r, c),
             lấy theo mô-đun MOD.
```

Nếu ô `(r, c)` bị cấm:

```text
ways[r][c] = 0
```

Nếu ô xuất phát không bị cấm:

```text
ways[0][0] = 1
```

Có một cách đến ô xuất phát mà chưa đi bước nào. Với lưới một ô thông thoáng, cách này cũng là một đường đi hoàn chỉnh từ xuất phát đến đích.

Nếu ô xuất phát bị cấm, giá trị phải là 0. Không được gán 1 cho nó một cách vô điều kiện rồi để giá trị ấy lan qua lưới.

### 6.3. Chuyển trạng thái

Với một ô thông thoáng khác ô xuất phát:

```text
ways[r][c] = 0
nếu r > 0: cộng ways[r - 1][c]
nếu c > 0: cộng ways[r][c - 1]
```

Hai nhóm đường đi rời nhau vì bước cuối đi từ trên xuống khác bước cuối đi từ trái sang. Mọi đường đi không rỗng đến ô hiện tại phải thuộc đúng một trong hai nhóm.

Các chỉ số ngoài lưới không phải ô thật. Có thể coi chúng đóng góp 0 trong diễn giải, nhưng mã phải kiểm tra biên hoặc dùng một quy ước đệm có kiểm soát; không truy cập mảng chỉ số âm.

### 6.4. Thứ tự tính

Duyệt `r` tăng từ 0 đến `R - 1`; trong mỗi hàng, duyệt `c` tăng từ 0 đến `C - 1`.

Khi xử lý `(r, c)`:

- Hàng `r - 1` đã hoàn tất, nên ô trên đã biết.
- Cột `c - 1` của hàng hiện tại đã xử lý, nên ô trái đã biết.

Bất biến: trước khi tính một ô, mọi ô ở các hàng trước và các ô phía trái trong hàng hiện tại đã mang đúng giá trị theo trạng thái.

### 6.5. C++17 hoàn chỉnh

Đầu vào gồm `R C`, sau đó là `R` chuỗi mô tả lưới. Đầu ra là số đường đi theo mô-đun đã nêu.

```cpp
#include <iostream>
#include <string>
#include <vector>
using namespace std;

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int rows, columns;
    cin >> rows >> columns;
    vector<string> grid(rows);
    for (string &row : grid) cin >> row;

    const int MOD = 1000000007;
    vector<vector<int>> ways(rows, vector<int>(columns, 0));

    for (int r = 0; r < rows; ++r) {
        for (int c = 0; c < columns; ++c) {
            if (grid[r][c] == '#') {
                ways[r][c] = 0;
                continue;
            }

            if (r == 0 && c == 0) {
                ways[r][c] = 1;
                continue;
            }

            long long count = 0;
            if (r > 0) count += ways[r - 1][c];
            if (c > 0) count += ways[r][c - 1];
            ways[r][c] = int(count % MOD);
        }
    }

    cout << ways[rows - 1][columns - 1] << '\n';
}
```

Ví dụ lưới:

```text
...
.#.
...
```

Bảng số đường đi là:

```text
1 1 1
1 0 1
1 1 2
```

Có hai đường đi đến góc dưới bên phải. Ô cấm giữ 0, không truyền đường đi qua chính nó.

### 6.6. Chứng minh theo thứ tự tính

Ô cấm và ô xuất phát có giá trị đúng theo định nghĩa. Với một ô thông thoáng khác, giả sử các ô nguồn đã đúng. Mọi đường đi đến ô hiện tại được tách duy nhất theo bước cuối từ trên hoặc trái; công thức cộng vì thế cho số đường đúng.

Thứ tự duyệt bảo đảm giả thiết này cho từng ô. Quy nạp theo thứ tự tính cho thấy toàn bảng đúng, đặc biệt ô đích đúng. Lấy mô-đun sau phép cộng bảo toàn phần dư của số đường đi.

### 6.7. Chi phí

Có `R * C` trạng thái, mỗi trạng thái xét tối đa hai nguồn và thực hiện số thao tác hằng số. Thời gian là `O(RC)`, bộ nhớ bảng là `O(RC)`.

Với `int` 32 bit, riêng dữ liệu bảng ở `R = C = 2000` chiếm khoảng 16 triệu byte. Còn phải tính lưới đầu vào, quản lý vector và các phần bộ nhớ khác khi đối chiếu giới hạn chấm.

## 7. Cùng công thức lưới, hai kiểu triển khai

### 7.1. Kéo từ các trạng thái trước

Cài đặt vừa dùng là dạng “kéo”: tính một ô bằng cách đọc các nguồn đi đến nó.

```text
ways[r][c] <- ways[r - 1][c], ways[r][c - 1]
```

Mỗi ô được gán một lần sau khi tổng hợp đầy đủ các nguồn.

### 7.2. Đẩy tới các trạng thái sau

Cũng có thể đặt một đường ở nguồn rồi lan đóng góp tới bên phải và bên dưới:

```text
ways[r][c + 1] += ways[r][c]
ways[r + 1][c] += ways[r][c]
```

Chỉ đẩy đến những ô trong lưới và không bị cấm. Trước khi bắt đầu, mọi ô bằng 0; nguồn bằng 1 nếu hợp lệ. Duyệt theo thứ tự mọi đóng góp đến một ô đã được cộng xong trước khi ô ấy tiếp tục đẩy đi.

Hai cách đúng khi dùng nhất quán. Không vừa gán ô hiện tại bằng tổng nguồn, vừa đẩy lại các đóng góp ấy theo một cơ chế khác rồi đếm thêm lần nữa.

Điểm khác nhau là nơi thực hiện phép cộng. Cấu trúc đường đi và điều kiện nguồn vẫn như nhau.

### 7.3. Nén một hàng và ý nghĩa cũ, mới

Với thứ tự trái sang phải, có thể lưu một mảng `ways[c]`:

```cpp
vector<int> ways(columns, 0);
ways[0] = 1;

for (int r = 0; r < rows; ++r) {
    for (int c = 0; c < columns; ++c) {
        if (grid[r][c] == '#') {
            ways[c] = 0;
        } else if (c > 0) {
            ways[c] = int((static_cast<long long>(ways[c])
                           + ways[c - 1]) % MOD);
        }
    }
}
```

Đoạn này dùng cùng lưới và hằng số `MOD` của chương trình trước. Trước khi xử lý ô `(r, c)`:

- `ways[c]` là giá trị từ hàng trước, tức ô trên; riêng hàng đầu, các ô chưa đi tới có giá trị khởi tạo 0.
- `ways[c - 1]` đã là giá trị của hàng hiện tại, tức ô trái.

Ô cấm phải đặt `ways[c] = 0`, nếu không số đường từ hàng trước có thể đi xuyên qua ô cấm. Khi nguồn bị cấm, lần xử lý đầu tiên cũng xóa giá trị 1 vừa dùng để biểu diễn nguồn.

Đây là một ví dụ **cố ý dùng lẫn giá trị hàng cũ và hàng mới**, nhưng với ý nghĩa đã được chứng minh. Nếu duyệt cột theo chiều ngược lại mà giữ nguyên công thức, `ways[c - 1]` chưa là ô trái của hàng hiện tại và thuật toán có thể sai.

Bộ nhớ bảng giảm xuống `O(C)`, thời gian vẫn `O(RC)`. Nếu giữ toàn bộ lưới đầu vào như trên, tổng bộ nhớ của chương trình còn có phần `O(RC)` cho lưới; giảm bảng không tự xóa phần dữ liệu ấy.

## 8. Ví dụ 2: số đồng ít nhất tạo đúng tổng

### 8.1. Đề bài và miền dữ liệu

Cho `m` mệnh giá nguyên dương, được dùng mỗi loại không giới hạn. Tìm số đồng ít nhất để tạo **đúng** tổng `X`. Nếu không thể, in -1.

Giới hạn minh họa:

```text
1 <= m <= 100
1 <= coin[i] <= 10^9
0 <= X <= 200000
```

Các mệnh giá trùng nhau không tạo ra một lựa chọn tốt hơn trong bài tối thiểu này; có thể giữ nguyên hoặc loại trùng. Vì không đếm số cách, việc xét lại cùng một ứng viên không làm đổi kết quả `min`.

### 8.2. Công thức và cơ sở

```text
best[x] = số đồng ít nhất để tạo đúng tổng x
best[0] = 0
```

Với `x > 0`, xét mệnh giá `c` của đồng cuối cùng. Nếu `c <= x` và tổng `x - c` tạo được, ta có ứng viên:

```text
best[x - c] + 1
```

Lấy nhỏ nhất qua mọi mệnh giá. Nếu không có ứng viên hợp lệ, `best[x]` là không đạt được.

Bỏ đồng cuối khỏi một phương án tạo x cho một phương án tạo `x - c`. Ngược lại, thêm đồng c vào một phương án tạo `x - c` tạo đúng tổng x. Nếu phần trước không tối ưu, thay bằng phần tốt hơn sẽ giảm hoặc giữ số đồng của toàn phương án. Đây là lý do công thức chỉ cần giá trị tối ưu của trạng thái trước.

### 8.3. Vì sao x tăng dần?

Mọi mệnh giá đều dương, nên `x - c < x`. Khi duyệt x tăng dần, mọi nguồn cần đọc đã được tính.

Nếu cho phép mệnh giá 0, công thức có thể tự phụ thuộc chính `best[x]`. Nếu cho phép mệnh giá âm, một nguồn còn có thể có tổng lớn hơn x hoặc vượt miền bảng. Không được giữ nguyên lập luận thứ tự cho các miền dữ liệu ấy.

### 8.4. Chọn giá trị vô cùng có cận rõ ràng

Nếu tạo được tổng `x <= X` bằng các đồng dương nguyên, số đồng không vượt x, vì mỗi đồng đóng góp ít nhất 1. Do đó mọi đáp án hữu hạn không vượt X.

Chọn:

```text
INF = X + 1
```

làm giá trị không đạt được. Đây là cận xuất phát từ bài toán, không phải một số lớn tùy ý. Khi X bằng 0, `INF = 1` vẫn phù hợp và đáp án cơ sở là 0.

### 8.5. C++17 hoàn chỉnh

Đầu vào gồm `m X`, sau đó là `m` mệnh giá. In số đồng ít nhất hoặc -1.

```cpp
#include <algorithm>
#include <iostream>
#include <vector>
using namespace std;

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int m, target;
    cin >> m >> target;
    vector<int> coins(m);
    for (int &coin : coins) cin >> coin;

    const int INF = target + 1;
    vector<int> best(target + 1, INF);
    best[0] = 0;

    for (int x = 1; x <= target; ++x) {
        for (int coin : coins) {
            if (coin <= x && best[x - coin] != INF) {
                best[x] = min(best[x], best[x - coin] + 1);
            }
        }
    }

    cout << (best[target] == INF ? -1 : best[target]) << '\n';
}
```

Với mệnh giá `{1, 3, 4}` và `X = 6`:

| x | 0 | 1 | 2 | 3 | 4 | 5 | 6 |
|---|---:|---:|---:|---:|---:|---:|---:|
| `best[x]` | 0 | 1 | 2 | 1 | 1 | 2 | 2 |

Tổng 6 có thể tạo bởi `3 + 3`, dùng hai đồng. Với mệnh giá `{4, 6}` và đích 5, trạng thái đích không đạt được, nên in -1.

Có `X + 1` trạng thái và mỗi trạng thái dương thử m mệnh giá, nên thời gian `O(mX)` cho phần chuyển; bộ nhớ `O(X + m)`. Trường hợp X bằng 0 không có vòng chuyển nhưng vẫn đọc m mệnh giá.
## 9. Ba lô 0/1: nén bảng làm thứ tự cập nhật trở nên quan trọng

### 9.1. Viết mô hình hai chiều trước

Có n đồ vật, đồ vật i có khối lượng dương `weight[i]` và lợi ích `value[i]`. Mỗi đồ vật được chọn tối đa một lần. Có sức chứa W, tổng khối lượng được chọn không vượt W, và được phép chọn tập rỗng.

Đánh số đồ vật từ 1. Đặt:

```text
F[i][w] = lợi ích lớn nhất khi dùng các đồ vật 1..i,
          với tổng khối lượng không vượt w.
```

Với `0 <= w <= W`:

```text
F[0][w] = 0
```

Không có đồ vật nào thì chọn rỗng đạt lợi ích 0, hợp lệ với mọi sức chứa không âm. Nếu có lợi ích âm, quyền chọn rỗng vẫn bảo đảm giá trị tốt nhất không âm trong mô hình này.

### 9.2. Công thức chọn hoặc bỏ

Nếu `weight[i] > w`, không thể lấy đồ vật i:

```text
F[i][w] = F[i - 1][w]
```

Ngược lại:

```text
F[i][w] = max(F[i - 1][w],
              F[i - 1][w - weight[i]] + value[i])
```

Cả hai nguồn đều nằm ở hàng `i - 1`, tức chưa được phép dùng đồ vật i. Vì vậy nhánh lấy chỉ thêm nó đúng một lần.

Khi dùng hai mảng `previous` và `current`, có thể duyệt w tăng hoặc giảm nếu mọi nguồn đều đọc từ `previous` và mọi ô cần dùng của `current` được ghi đúng. Thứ tự sức chứa chưa tạo nguy cơ đọc lại đồ vật i vì hai hàng được tách riêng.

### 9.3. Nén thành một mảng

Sau khi bỏ chiều i khỏi bộ nhớ, cùng một `dp[w]` lần lượt chứa giá trị của hàng trước rồi hàng hiện tại. Ta phải kiểm soát thời điểm ghi đè.

Với khối lượng dương, cập nhật theo chiều giảm:

```cpp
vector<long long> dp(W + 1, 0);

for (int i = 0; i < n; ++i) {
    for (int w = W; w >= weight[i]; --w) {
        dp[w] = max(dp[w], dp[w - weight[i]] + value[i]);
    }
}
```

Đoạn mã giả định n, W, các khối lượng và lợi ích đã được nhập; `value` và tổng lợi ích dùng kiểu đủ rộng. Biến w có dấu để điều kiện giảm được hiểu đúng.

Khi đang xử lý sức chứa w theo chiều giảm:

- Các ô lớn hơn w đã là hàng i hiện tại.
- Các ô không lớn hơn w vẫn giữ hàng trước, trước khi cập nhật chính ô w.
- Vì `weight[i] > 0`, chỉ số `w - weight[i]` nhỏ hơn w, nên nguồn vẫn thuộc hàng `i - 1`.

Do đó, cùng một đồ vật không bị dùng lại từ kết quả vừa cập nhật.

### 9.4. Phản ví dụ khi duyệt tăng

Chỉ có một đồ vật khối lượng 2, lợi ích 5; W bằng 4. Với bài 0/1, đáp án là 5.

Nếu duyệt w tăng:

```text
w = 2: dp[2] = dp[0] + 5 = 5
w = 3: dp[3] = dp[1] + 5 = 5
w = 4: dp[4] = dp[2] + 5 = 10
```

Nguồn `dp[2]` ở bước cuối đã dùng đồ vật hiện tại. Cộng thêm 5 nghĩa là lấy cùng đồ vật lần thứ hai, trái với đề bài.

Lỗi không nằm ở phép `max`. Công thức hai chiều đúng đã bị triển khai bằng một nguồn mang sai giai đoạn.

### 9.5. Vì sao chiều tăng phù hợp với ba lô không giới hạn?

Nếu mỗi loại đồ vật được dùng không giới hạn, một công thức khác là:

```text
G[i][w] = max(G[i - 1][w],
              G[i][w - weight[i]] + value[i])
```

Nhánh lấy đọc từ **chính hàng i**, cho phép phần trước cũng đã chứa đồ vật i. Khi nén mảng, duyệt w tăng làm nguồn nhỏ hơn đã được cập nhật ở hàng hiện tại, phù hợp với công thức ấy.

Vì vậy, hai chiều duyệt không phải hai cách tối ưu tương đương của cùng một chương trình. Chúng có thể tương ứng với hai mô hình: mỗi đồ vật tối đa một lần hoặc mỗi loại dùng không giới hạn.

Không áp dụng khẩu quyết tăng/giảm ngoài điều kiện đã nêu. Nếu khối lượng bằng 0, nguồn `w - weight[i]` không còn nhỏ hơn w; các trường hợp như lợi ích dương và số lần dùng không giới hạn còn có thể làm mục tiêu không bị chặn.

## 10. Chính xác và không vượt: điều kiện đầu khác nhau

Giữ bài 0/1 nhưng đổi yêu cầu: tổng khối lượng phải **đúng bằng** W.

Đặt:

```text
E[i][w] = lợi ích lớn nhất của một tập dùng các đồ vật 1..i,
          có tổng khối lượng đúng bằng w.
```

Điều kiện đầu:

```text
E[0][0] = 0
E[0][w] = không đạt được với w > 0
```

Công thức vẫn so sánh bỏ và lấy, nhưng chỉ được lấy từ một nguồn đạt được. Một mã nén mảng có dạng:

```cpp
const long long NEG = -(1LL << 60);
vector<long long> dp(W + 1, NEG);
dp[0] = 0;

for (int i = 0; i < n; ++i) {
    for (int w = W; w >= weight[i]; --w) {
        if (dp[w - weight[i]] != NEG) {
            dp[w] = max(dp[w], dp[w - weight[i]] + value[i]);
        }
    }
}
```

Để giá trị NEG này phù hợp, giả sử mọi lợi ích hữu hạn và các tổng lợi ích được xét có trị tuyệt đối không quá `10^15`. Khi thay giới hạn, cần chọn và kiểm tra cận lại. Mã không cộng `value[i]` vào NEG.

Nếu `dp[W]` vẫn bằng NEG, không có tập có đúng khối lượng W. Nếu đề yêu cầu tối ưu với khối lượng không vượt W mà đang dùng bảng “đúng bằng”, đáp án phải lấy lớn nhất qua các trạng thái đạt được `dp[0..W]`, không mặc định lấy riêng `dp[W]`.

Ví dụ chỉ có một đồ vật khối lượng 2, lợi ích 5, W bằng 3:

- Bài không vượt sức chứa có đáp án 5.
- Bài đúng khối lượng 3 không có phương án.

Khởi tạo toàn 0 cho bài thứ hai sẽ khiến các khối lượng không tạo được trông như có phương án lợi ích 0, phá vỡ ý nghĩa trạng thái ngay từ đầu.

## 11. Bài đếm: đổi thứ tự vòng lặp có thể đổi đối tượng đang đếm

Giả sử các mệnh giá là những số nguyên dương **phân biệt**, mỗi loại dùng không giới hạn. Cần phân biệt hai câu hỏi:

1. Đếm các dãy đồng tiền có thứ tự.
2. Đếm các tổ hợp số lượng theo loại, không phân biệt thứ tự lấy.

Với mệnh giá `{1, 2}`, tổng 3:

```text
Các dãy có thứ tự:
1 + 1 + 1
1 + 2
2 + 1
=> 3 dãy

Các tổ hợp không xét thứ tự:
ba đồng 1
một đồng 1 và một đồng 2
=> 2 tổ hợp
```

### 11.1. Đếm dãy có thứ tự: tổng ở ngoài

```cpp
vector<int> ways(X + 1, 0);
ways[0] = 1;

for (int x = 1; x <= X; ++x) {
    for (int coin : coins) {
        if (coin <= x) {
            ways[x] = int((static_cast<long long>(ways[x])
                           + ways[x - coin]) % MOD);
        }
    }
}
```

Mỗi chuyển chọn mệnh giá của đồng **cuối cùng**. Những dãy có đồng cuối khác nhau thuộc các nhóm rời nhau; những tiền tố khác nhau cho các dãy khác nhau. Trạng thái `ways[x]` đếm dãy có thứ tự tạo tổng x.

Các tổng nguồn nhỏ hơn x đã hoàn tất vì mệnh giá dương. Số cách của tổng 0 bằng 1 cho dãy rỗng, làm nền để tạo các dãy một đồng.

### 11.2. Đếm tổ hợp: loại tiền ở ngoài

Mô hình hai chiều rõ hơn:

```text
C[i][x] = số tổ hợp tạo tổng x khi chỉ dùng i loại tiền đầu.
C[0][0] = 1
C[0][x] = 0 với x > 0
```

Nếu loại i có mệnh giá c:

```text
C[i][x] = C[i - 1][x]
          + C[i][x - c] nếu x >= c
```

Một tổ hợp hoặc không có đồng loại i, hoặc có ít nhất một đồng loại i. Với nhóm thứ hai, bỏ một đồng loại i cho một tổ hợp duy nhất được đếm bởi `C[i][x - c]`.

Nén mảng theo loại tiền:

```cpp
vector<int> ways(X + 1, 0);
ways[0] = 1;

for (int coin : coins) {
    for (int x = coin; x <= X; ++x) {
        ways[x] = int((static_cast<long long>(ways[x])
                       + ways[x - coin]) % MOD);
    }
}
```

Chiều x tăng cho phép dùng nhiều đồng của loại hiện tại, còn việc thêm lần lượt từng loại cho một cách biểu diễn thống nhất của mỗi tổ hợp. Đây không phải chỉ đảo hai vòng lặp của một công thức mà vẫn giữ nguyên nghĩa trạng thái; chiều loại tiền đã được nén vào giai đoạn của vòng ngoài.

### 11.3. Vai trò của phần tử trùng nhau

Nếu danh sách có hai mệnh giá bằng nhau nhưng đề coi chúng là cùng một loại, phải loại trùng trước khi dùng mã đếm tổ hợp theo loại. Nếu giữ hai bản sao như hai loại khác nhau, cùng một cách chọn giá trị có thể được tạo qua nhiều phân bổ giữa hai bản sao.

Trong bài số đồng ít nhất, xét trùng một ứng viên không thay đổi `min`. Trong bài đếm, xét trùng có thể làm đáp án tăng sai. Không chuyển nguyên một tiền xử lý hay một công thức giữa hai mục tiêu mà chưa xét đối tượng đang đếm.

## 12. Dựng chứng minh bằng điều kiện đầu và bất biến

Một mẫu chứng minh có thể áp dụng cho nhiều DP từ dưới lên:

1. **Cơ sở:** chứng minh mọi trạng thái khởi tạo đều đúng theo định nghĩa.
2. **Giả thiết:** trước khi tính trạng thái hiện tại, các nguồn mà nó cần đã đúng.
3. **Bước chuyển:** mọi ứng viên là hợp lệ; mọi phương án cần xét được bao phủ; phép kết hợp cho đúng đại lượng.
4. **Thứ tự:** giải thích vì sao giả thiết ở bước 2 được duy trì bởi vòng lặp.
5. **Kết quả:** chỉ rõ trạng thái hoặc phép tổng hợp cuối nào trả lời đề bài.

Với bảng nén, thêm một phần nữa: cùng một ô đang chứa giai đoạn cũ hay mới vào thời điểm đọc? Đây là lý do bất biến của vòng lặp ba lô hoặc lưới một hàng quan trọng như công thức chuyển.

### 12.1. Một công thức đúng chưa đủ cho một chương trình đúng

Công thức ba lô hai chiều đọc `F[i - 1][w - weight[i]]`. Nếu sau khi nén, nguồn thực tế là giá trị đã chứa đồ vật i, chương trình không còn hiện thực công thức đó.

Tương tự, công thức đường đi đọc ô trái của **hàng hiện tại**. Nếu duyệt ngược và đọc ô trái chưa cập nhật của **hàng trước**, các tên chỉ số vẫn trông đúng nhưng ý nghĩa dữ liệu đã khác.

Khi rà mã, luôn đối chiếu ý nghĩa của giá trị tại thời điểm đọc, không chỉ đối chiếu chuỗi chỉ số.
## 13. Xử lý vô cùng, số âm và mô-đun đúng mục tiêu

### 13.1. Không cộng vào trạng thái không đạt được

Nếu dùng `INF` cho bài tối thiểu hoặc `NEG` cho bài tối đa, cần ngăn các chuyển từ nguồn không đạt được. Nếu không, hai vấn đề có thể xuất hiện:

- Phép cộng với một giá trị rất lớn hoặc rất nhỏ có thể vượt miền kiểu.
- Giá trị đánh dấu sau cộng có thể biến thành một ứng viên trông hữu hạn, làm một trạng thái không đạt được trở thành đạt được giả.

Mẫu rõ ràng:

```cpp
if (source != INF) {
    answer = min(answer, source + cost);
}
```

Còn phải bảo đảm tổng của các giá trị hữu hạn nằm trong kiểu. Chặn INF không thay thế phân tích cận của đáp án thật.

### 13.2. Không mặc định mọi bài tối đa khởi tạo 0

Nếu bắt buộc chọn ít nhất một phần tử và mọi lợi ích đều âm, đáp án tối ưu có thể âm. Khởi tạo bằng 0 rồi lấy max sẽ ưu tiên một phương án rỗng không được phép.

Có thể cần thêm trạng thái biểu diễn đã chọn phần tử nào hay chưa, hoặc định nghĩa trạng thái kết thúc ở một phần tử cụ thể với cơ sở thích hợp. Cách sửa phải xuất phát từ tập phương án hợp lệ, không chỉ thay một hằng số rồi hy vọng đúng.

Tương tự, không mặc định mọi bài tối thiểu dùng `INF` cho tất cả ô: điểm xuất phát hoặc bài toán rỗng hợp lệ vẫn cần một giá trị cơ sở hữu hạn để các chuyển bắt đầu.

### 13.3. Mô-đun dùng cho giá trị đếm, không thay phép so sánh tối ưu

Nếu chỉ cần số cách theo mô-đun MOD, có thể lấy mô-đun sau các phép cộng vì:

```text
(a + b) mod MOD = ((a mod MOD) + (b mod MOD)) mod MOD
```

Nhưng nếu cần chi phí nhỏ nhất hoặc lớn nhất, không lấy mô-đun chi phí trước khi so sánh. Ví dụ một chi phí lớn hơn có thể có phần dư nhỏ hơn, khiến phép `min` chọn sai.

Nếu cần vừa tối ưu chi phí vừa đếm số cách tối ưu, có thể lưu hai thành phần: chi phí thật đủ rộng và số cách theo mô-đun. Khi tìm được chi phí tốt hơn thì thay số cách; khi hòa chi phí thì cộng số cách theo mô-đun. Hai thành phần có mục đích và phép xử lý khác nhau.

### 13.4. Số cách bằng 0 theo mô-đun không chứng minh bất khả thi

Một trạng thái có số phương án thật bằng đúng MOD sẽ được lưu là 0 sau lấy mô-đun. Vì vậy:

```text
ways[state] == 0
```

không luôn đồng nghĩa với không tồn tại phương án.

Nếu chỉ tiếp tục cộng các số cách theo mô-đun, đóng góp 0 là đúng. Nhưng nếu cần dựng lại một phương án hoặc trả lời riêng câu hỏi có tồn tại hay không, phải có thông tin khả thi phù hợp, không chỉ dựa vào phần dư.

## 14. Khi chưa thấy một thứ tự tính hợp lệ

Hãy liệt kê các cạnh phụ thuộc cụ thể rồi tìm một đại lượng giảm hoặc tăng nghiêm ngặt trên mỗi cạnh.

- Mệnh giá dương làm tổng nguồn nhỏ hơn tổng đích.
- Bài đoạn thường phụ thuộc đoạn ngắn hơn.
- Bài tiền tố theo số đồ vật thường phụ thuộc ít đồ vật hơn.
- Một bước đi sang phải hoặc xuống dưới làm tổng tọa độ tăng.

Nếu một trạng thái phụ thuộc lại chính nó hoặc quay về một trạng thái đang chờ tính, cần xem lại mô hình.

### 14.1. Thêm chiều số bước để tạo thứ tự

Ví dụ, muốn đếm số lượt đi từ đỉnh s đến các đỉnh sau **đúng t cạnh** trong một đồ thị có thể có chu trình. Chỉ lưu “số cách đến đỉnh v” không cho một thứ tự tính chung theo đỉnh vì các đỉnh có thể quay lại nhau.

Đặt:

```text
walk[t][v] = số lượt đi từ s đến v dùng đúng t cạnh
walk[0][s] = 1
walk[0][v] = 0 với v khác s
```

Chuyển:

```text
walk[t][v] = tổng walk[t - 1][u] trên mọi cạnh u -> v
```

Mọi nguồn ở lớp t - 1, nên tính t tăng dần. Đồ thị gốc có chu trình nhưng đồ thị trạng thái mở rộng theo số bước không có phụ thuộc quay lại cùng lớp.

Cách này giải đúng câu hỏi số bước đã được giới hạn. Nó không tự giải bài đếm mọi lượt đi có độ dài tùy ý, vì trong đồ thị có chu trình số lượt đi có thể không hữu hạn.

### 14.2. Đệ quy có nhớ vẫn cần phụ thuộc hợp lệ

Ghi nhớ từ trên xuống có thể tự đi theo những phụ thuộc cần thiết mà không điền toàn bộ bảng. Tuy nhiên, nếu A đang tính gọi B và B lại gọi A, việc chỉ lưu kết quả sau khi hoàn tất không làm vòng phụ thuộc kết thúc.

Một cờ “đang tính” giúp phát hiện chu trình nhưng không tự tạo đáp án. Cần thay đổi mô hình hoặc dùng thuật toán đúng cho cấu trúc phụ thuộc đó.

## 15. Tính thời gian và bộ nhớ từ trạng thái, không từ số vòng lặp bề ngoài

Một quy tắc là:

```text
Tổng thời gian = tổng chi phí xử lý trên các trạng thái thực sự được tính.
```

Nếu có S trạng thái và mỗi trạng thái có tối đa K chuyển, mỗi chuyển hằng số, cận là `O(SK)`. Nếu số chuyển thay đổi nhiều, có thể đếm tổng số cạnh phụ thuộc cần xét.

| Ví dụ | Số trạng thái | Chuyển mỗi trạng thái | Thời gian chính |
|---|---:|---:|---:|
| Lưới R x C | `RC` | Tối đa 2 | `O(RC)` |
| Đổi tiền đến X, m loại | `X + 1` | Tối đa m | `O(mX)` cho các tổng dương |
| Ba lô n đồ vật, sức chứa W | `(n + 1)(W + 1)` trong mô hình | Tối đa 2 | `O(nW)` |
| DP chia đoạn thử mọi điểm cắt | Có thể `O(n^2)` | Có thể `O(n)` | Có thể `O(n^3)` |

Một bảng hai chiều không luôn dẫn đến thời gian bậc hai. Cần tính số chuyển, chi phí kiểm tra và chi phí tạo dữ liệu cho mỗi chuyển. Nếu tính tổng một đoạn bằng vòng lặp bên trong mỗi ứng viên, chi phí có thể tăng thêm một bậc; tổng tiền tố có thể giúp phần tính tổng đoạn thành hằng số khi áp dụng được.

Bộ nhớ phải xét các cấu trúc cùng tồn tại: dữ liệu đầu vào, bảng DP, dấu vết dựng lời giải, bảng phụ và ngăn xếp đệ quy. Nén bảng có thể giảm bộ nhớ nhưng cũng làm một số giá trị cũ không còn sẵn để truy vết.

Không nén trước khi hiểu công thức đầy đủ. Một bảng hai chiều rõ nghĩa có thể dùng làm bản đối chiếu trên dữ liệu nhỏ, rồi mới thay bằng bản một chiều với bất biến tương ứng.

## 16. Bộ kiểm thử phân biệt lỗi chuyển, cơ sở và thứ tự

### 16.1. Đường đi lưới

| Lưới | Kết quả | Điều được kiểm tra |
|---|---:|---|
| Một ô `.` | 1 | Đường đi không bước từ nguồn đến chính nó |
| Một ô `#` | 0 | Nguồn và đích bị cấm |
| Một hàng `...` | 1 | Chỉ có bước sang phải |
| Một hàng `.#.` | 0 | Ô cấm chặn toàn bộ hàng |
| Hai hàng `...`, `...` | 3 | Ghép đúng từ trên và trái |
| Hai hàng `.#.`, `...` | 1 | Không cho đường đi xuyên qua ô cấm |
| Ba hàng `...`, `.#.`, `...` | 2 | Hai nhánh vòng qua ô giữa |

Với lưới rất nhỏ, có thể dùng đệ quy liệt kê các chuỗi bước phải hoặc xuống, loại các đường đi qua ô cấm rồi đếm. So sánh với bảng DP. Khi bản đầy đủ và bản nén cho kết quả khác nhau, hãy in từng hàng của bản đầy đủ và giá trị mảng nén sau mỗi hàng để xác định thời điểm ý nghĩa bị lệch.

### 16.2. Số đồng ít nhất

| Mệnh giá | X | Kết quả | Điều được kiểm tra |
|---|---:|---:|---|
| `{2, 3}` | 0 | 0 | Điều kiện đầu tổng rỗng |
| `{2}` | 1 | -1 | Tổng không đạt được |
| `{2}` | 4 | 2 | Được dùng lại mệnh giá |
| `{1, 3, 4}` | 6 | 2 | Không dùng tham lam đồng lớn nhất |
| `{4, 6}` | 5 | -1 | Không đọc trạng thái vô cùng như hợp lệ |
| `{2, 3}` | 7 | 3 | Nhiều bước chuyển |
| `{3, 3}` | 6 | 2 | Trùng mệnh giá không làm đổi giá trị tối thiểu |

Với miền nhỏ, có thể đối chiếu bằng tìm kiếm theo số đồng hoặc liệt kê các số lượng có cận. Điều quan trọng là bộ đối chiếu có định nghĩa và giới hạn rõ ràng, không lặp vô hạn khi được dùng mỗi loại không giới hạn.

### 16.3. Thứ tự cập nhật ba lô

Một đồ vật `(khối lượng 2, lợi ích 5)`, W bằng 4:

```text
0/1: đáp án 5
Không giới hạn: đáp án 10
```

Đây là ca ngắn để phát hiện đọc nhầm nguồn hàng cũ và hàng mới. Với W bằng 3 và yêu cầu đúng khối lượng, không có phương án; với yêu cầu không vượt W, đáp án là 5.

Nếu bài bắt buộc chọn ít nhất một đồ vật, thử thêm trường hợp mọi lợi ích đều âm để kiểm tra có vô tình cho chọn rỗng không.

### 16.4. Đếm dãy và đếm tổ hợp

Với mệnh giá phân biệt `{1, 2}`:

| X | Số dãy có thứ tự | Số tổ hợp không xét thứ tự |
|---:|---:|---:|
| 0 | 1 | 1 |
| 1 | 1 | 1 |
| 2 | 2 | 2 |
| 3 | 3 | 2 |
| 4 | 5 | 3 |

Nếu chỉ thử X bằng 1 hoặc 2, hai phiên bản cho cùng kết quả nên không phân biệt được lỗi mô hình. Một ca kiểm thử có ích cần tạo ra tình huống các công thức khác nhau thật sự cho đáp án khác nhau.

## 17. Các lỗi phổ biến và phản hồi chấm

| Hiện tượng | Nguyên nhân nên kiểm tra | Hướng sửa |
|---|---|---|
| Mọi số cách đều bằng 0 | Thiếu nguồn có một cách rỗng | Xác định trạng thái cơ sở và ý nghĩa của nó |
| Chi phí tối thiểu luôn quá nhỏ | Ô chưa đạt được bị khởi tạo 0 | Dùng vô cùng và chỉ chuyển từ nguồn hợp lệ |
| Đáp án ba lô 0/1 quá lớn | Cập nhật tăng làm dùng lại đồ vật | Giữ nguồn hàng trước hoặc duyệt giảm đúng điều kiện |
| Đếm tiền sai khi đổi hai vòng lặp | Đổi đối tượng từ dãy sang tổ hợp hoặc ngược lại | Viết lại trạng thái theo tổng và theo loại |
| Lưới có đường đi xuyên ô cấm | Bảng nén không xóa giá trị ô bị cấm | Đặt ô cấm về 0 khi xử lý |
| Chỉ sai ở tổng 0 hoặc lưới một ô | Cơ sở không khớp trường hợp rỗng | Giải trực tiếp các trường hợp nhỏ nhất |
| Kết quả lẫn giữa nhiều bộ dữ liệu | Bảng hoặc dấu vết còn dữ liệu cũ | Khởi tạo lại đúng miền mỗi bộ |
| Giá trị âm lớn hoặc dương bất thường | Tràn số, cộng vào vô cùng hoặc âm vô cùng | Chặn nguồn không đạt được và tính lại cận |
| Có nhớ nhưng vẫn tràn ngăn xếp | Độ sâu phụ thuộc còn lớn | Dùng thứ tự từ dưới lên hoặc tổ chức tính phù hợp |
| Bảng nén đúng đáp án nhưng không dựng được lời giải | Các trạng thái cũ cần cho truy vết đã bị xóa | Thiết kế lưu dấu vết hoặc cách dựng lại cùng phương án bộ nhớ |

Với **Wrong Answer**, trước hết kiểm tra định nghĩa trạng thái, trường hợp cơ sở và ý nghĩa nguồn tại thời điểm đọc. Nếu công thức đúng nhưng bản nén sai, trở lại bản có đầy đủ chiều trên dữ liệu nhỏ để đối chiếu.

Với **Time Limit Exceeded**, đếm số trạng thái nhân số chuyển và mọi công việc ẩn trong chuyển. Không chỉ nhìn số vòng lặp ngoài hoặc cho rằng có DP là đủ nhanh.

Với **Memory Limit Exceeded**, tính kích thước bảng theo số ô và số byte mỗi ô, cộng các cấu trúc còn lại. Chỉ nén khi đã biết những lớp nào không còn cần, và sau đó chứng minh lại thứ tự cập nhật.

Với **Runtime Error**, kiểm tra chỉ số âm, nguồn vượt miền, thiếu trường hợp cơ sở trong đệ quy và các phép tính vượt kiểu. Khi sửa, dùng lại ca gây lỗi và các trường hợp sát điều kiện vừa thay đổi.

## 18. Bài tập tự kiểm tra

### Câu 1

Đếm các dãy bước có tổng n, mỗi bước dài 1 hoặc 3, thứ tự các bước có ý nghĩa. Hãy định nghĩa trạng thái, điều kiện đầu, chuyển và thứ tự tính. Với n bằng 5, có bao nhiêu dãy?

### Câu 2

Trong lưới chỉ được đi phải hoặc xuống, vì sao hai nguồn trên và trái có thể cộng trực tiếp số đường đi mà không cần trừ phần giao?

### Câu 3

Với mệnh giá `{4, 6}`, X bằng 5, một bạn khởi tạo mọi `best[x] = 0`. Hãy giải thích lỗi theo ý nghĩa trạng thái, không chỉ nói “phải dùng INF”.

### Câu 4

Một đồ vật khối lượng 2, lợi ích 5, sức chứa 4. Hãy theo dõi bản ba lô một chiều khi duyệt sức chứa tăng và khi duyệt giảm. Nguồn ở bước nào đã chứa đồ vật hiện tại?

### Câu 5

Cùng đồ vật trên nhưng W bằng 3, phân biệt đáp án của bài không vượt sức chứa và bài đúng khối lượng. Điều kiện đầu nào phải thay đổi?

### Câu 6

Với mệnh giá `{1, 2}`, tổng 4, hãy liệt kê số tổ hợp không xét thứ tự và so sánh với số dãy có thứ tự. Vì sao không thể đổi hai vòng lặp mà mặc định ý nghĩa không đổi?

### Câu 7

Một ô đếm số cách theo mô-đun có giá trị 0. Có thể kết luận trạng thái không đạt được và bỏ nó khỏi mọi xử lý truy vết không? Vì sao?

### Câu 8

DP lưới nén một hàng đọc `ways[c]` và `ways[c - 1]` khi duyệt trái sang phải. Mỗi giá trị lúc đó thuộc hàng cũ hay hàng mới? Vì sao ô cấm cần gán lại 0?

## 19. Đáp án tự đối chiếu

### Câu 1

Đặt `ways[s]` là số dãy bước có tổng s. Cơ sở `ways[0] = 1`; các tổng âm không hợp lệ và không được truy cập mảng.

```text
ways[s] = ways[s - 1] nếu s >= 1
        + ways[s - 3] nếu s >= 3
```

Tính s tăng dần vì mỗi nguồn nhỏ hơn đích. Với n bằng 5, có 4 dãy: `1+1+1+1+1`, `3+1+1`, `1+3+1`, `1+1+3`.

### Câu 2

Mỗi đường đi đến một ô khác nguồn có một bước cuối duy nhất. Bước cuối từ trên và bước cuối từ trái không thể đồng thời là cùng một bước cuối của một đường đi. Hai nhóm rời nhau, đồng thời bao phủ mọi đường đi hợp lệ nên cộng trực tiếp.

### Câu 3

`best[5] = 0` tuyên bố tồn tại một phương án tạo đúng tổng 5 bằng 0 đồng. Điều này sai; chỉ tổng 0 có cơ sở ấy. Các tổng chưa tạo được phải được phân biệt với đáp án hữu hạn để không trở thành nguồn giả cho chuyển sau.

### Câu 4

Duyệt tăng, khi w bằng 2, `dp[2]` được cập nhật thành 5. Khi w bằng 4, đọc lại chính `dp[2]` vừa dùng đồ vật hiện tại rồi cộng 5, cho 10 và vi phạm 0/1.

Duyệt giảm, khi w bằng 4 thì `dp[2]` vẫn là hàng trước, bằng 0, nên ứng viên chỉ là 5. Đến khi cập nhật w bằng 2, không còn sức chứa lớn hơn nào được xử lý lại để dùng giá trị mới ấy.

### Câu 5

Không vượt sức chứa 3: chọn đồ vật khối lượng 2, đáp án 5. Đúng khối lượng 3: không có phương án. Bảng “đúng bằng” chỉ khởi tạo `dp[0] = 0`, còn các khối lượng dương chưa tạo được phải là không đạt được, thay vì tất cả bằng 0.

### Câu 6

Có ba tổ hợp: bốn đồng 1; hai đồng 1 và một đồng 2; hai đồng 2. Có năm dãy có thứ tự: `1111`, `112`, `121`, `211`, `22`.

Vòng tổng ở ngoài phân loại theo đồng cuối, đếm các thứ tự khác nhau. Vòng loại tiền ở ngoài duy trì giai đoạn chỉ dùng những loại đã xét, tạo một cách biểu diễn cho mỗi tổ hợp. Ý nghĩa trạng thái phụ thuộc vào giai đoạn vòng lặp, không chỉ tên mảng.

### Câu 7

Không. Số cách thật có thể là một bội dương của MOD, nên phần dư bằng 0 dù có phương án. Nếu cần biết khả thi hoặc truy vết, phải có thông tin thích hợp ngoài giá trị đếm theo mô-đun.

### Câu 8

Trước cập nhật, `ways[c]` là ô trên của hàng cũ; `ways[c - 1]` đã là ô trái của hàng mới. Ô cấm cần về 0 để chặn đóng góp từ phía trên và không cho nó tiếp tục đi sang phải trong hàng hiện tại hoặc xuống hàng tiếp theo.