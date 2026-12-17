# Tối ưu bộ nhớ bằng lưu trạng thái cần thiết

Một lời giải có thể dùng nhiều bộ nhớ vì giữ những dữ liệu đã hết vai trò: cả mảng gốc và bản biến đổi, mọi hàng quy hoạch động, toàn bộ token đầu vào hoặc những kết quả đã có thể xuất. Tối ưu bộ nhớ bắt đầu từ việc xác định dữ liệu nào còn có thể được đọc trong tương lai.

Không phải cứ xóa bớt một chiều mảng là giữ nguyên thuật toán. Khi nhiều trạng thái cùng dùng một ô, thứ tự cập nhật quyết định ô đó đang đại diện cho giai đoạn nào. Một bản dùng ít bộ nhớ nhưng đọc nhầm trạng thái mới thay trạng thái cũ có thể trả đáp án sai.

Bài học tập trung vào vòng đời dữ liệu, các phụ thuộc trạng thái và cách kiểm tra tính đúng khi nén bộ nhớ trong bài toán mảng, đoạn và quy hoạch động.

## 1. Câu hỏi cốt lõi: dữ liệu này còn được dùng khi nào?

Với mỗi mảng hoặc biến lớn, hãy ghi:

1. Nó biểu diễn thông tin gì?
2. Nó được tạo khi nào?
3. Những bước nào còn đọc nó?
4. Sau lần đọc cuối, có thể giải phóng hoặc ghi đè không?
5. Nếu bỏ nó, có thể suy ra thông tin cần thiết từ phần đang giữ không, và tốn bao nhiêu thời gian?

Một trạng thái có thể bỏ sau **lần sử dụng cuối cùng**, không phải ngay sau khi đã dùng một lần. Nếu một trạng thái còn được đọc ở bước khác, ghi đè sớm có thể làm sai.

Ví dụ:

```text
F(i) phụ thuộc F(i - 1) và F(i - 2)
```

Khi đã tính `F(i)`, những bước tiếp theo theo thứ tự tăng chỉ số chỉ cần hai giá trị gần nhất. Các giá trị cũ hơn có thể bỏ nếu không có yêu cầu khác như trả lời mọi `F(k)` hoặc khôi phục quyết định.

Ngược lại, nếu `F(i)` phụ thuộc nhiều `F(j)` với `j < i` tùy dữ liệu, không tự được phép giữ hai giá trị. Phải phân tích tập phụ thuộc thực tế thay vì chọn một lượng ô cố định theo thói quen.

## 2. Bỏ thông tin khỏi trạng thái khác với dùng lại vùng lưu

Có hai loại thay đổi cần phân biệt.

**Bỏ thông tin khỏi mô hình.** Ví dụ, thay trạng thái `(v, đã dùng ưu đãi hay chưa)` bằng chỉ `v`. Việc này gộp những lịch sử có thể có khả năng tiếp tục khác nhau. Cần chứng minh thông tin bỏ đi không ảnh hưởng tính hợp lệ hoặc mục tiêu.

**Giữ mô hình nhưng dùng lại ô nhớ.** Ví dụ, trạng thái DP vẫn là `F(row,col)`, nhưng chỉ lưu hàng trước và hàng hiện tại. Chỉ số hàng chưa biến mất khỏi ý nghĩa; nó được mang bởi bước lặp và quy tắc cập nhật.

Tái sử dụng vùng lưu cần chứng minh các giá trị bị ghi đè đã hết lượt đọc. Không được giải thích rằng “đã bỏ chiều hàng khỏi mảng nên các trạng thái không còn phụ thuộc hàng”.

Loại thứ hai thường là bước tối ưu bộ nhớ sau khi đã có công thức đúng và thứ tự tính rõ ràng.

## 3. Cắt dữ liệu lưu trữ ngay từ lúc đọc

### Tổng toàn dãy

Nếu chỉ yêu cầu tổng, không cần lưu cả dãy:

```cpp
long long total = 0;
for (int i = 0; i < n; ++i) {
    long long value;
    cin >> value;
    total += value;
}
```

Giá trị đã cộng không còn cần riêng lẻ. Bộ nhớ phụ cho thuật toán là hằng số, với điều kiện kiểu tổng đủ rộng.

Nếu cần in lại các phần tử, sắp xếp hoặc xử lý phụ thuộc ngược về trước, yêu cầu khác có thể làm việc lưu trở nên cần thiết.

### Tổng đoạn tĩnh

Có thể đọc từng giá trị và xây:

```text
prefix[i] = prefix[i - 1] + value
```

Nếu sau đó chỉ hỏi tổng đoạn, không cần giữ thêm mảng gốc. Một giá trị riêng cũng lấy được bằng hiệu hai tiền tố kề nhau nếu cần.

Bảng tiền tố cần `n + 1` ô. Bỏ mảng gốc tránh giữ thêm `n` giá trị, nhưng toàn bộ thuật toán vẫn dùng bộ nhớ tuyến tính.

### Mảng cuối sau cộng đoạn

Mảng hiệu có thể giữ thông tin cập nhật và được cộng dồn tại chỗ để khôi phục mảng cuối. Nếu không còn cần hiệu sau khôi phục, cùng vùng lưu được đổi ý nghĩa từ hiệu sang giá trị thật.

Phải ghi rõ thời điểm đổi ý nghĩa. Một phương thức cập nhật tiếp theo không được đọc vùng đã khôi phục như thể nó vẫn là mảng hiệu.

## 4. Ví dụ nhỏ: giữ hai trạng thái thay mọi tiền tố

Xét bài chọn một tập vị trí không kề nhau có tổng lớn nhất, được chọn tập rỗng. Gọi `F(i)` là đáp án trên `i` phần tử đầu:

```text
F(0) = 0
F(1) = max(0,a[1])
F(i) = max(F(i - 1), F(i - 2) + a[i]), với i ≥ 2
```

Nếu chỉ cần giá trị cuối, giữ:

```text
previous2 = F(i - 2)
previous1 = F(i - 1)
```

và cập nhật:

```cpp
long long current = max(previous1, previous2 + value);
previous2 = previous1;
previous1 = current;
```

Phải tính `current` trước khi ghi đè hai trạng thái cũ. Đổi thứ tự thành:

```cpp
previous2 = previous1;
previous1 = max(previous1, previous2 + value);
```

làm công thức dùng `F(i - 1)` ở cả hai vị trí. Với `[4,5]`, mã sai có thể cộng hai phần tử kề nhau và trả `9` thay vì `5`.

Nén bộ nhớ giữ nguyên công thức toán học; lịch cập nhật phải bảo đảm mọi toán hạng còn là giá trị mà công thức yêu cầu.

## 5. Bài toán đầy đủ: tổng nhỏ nhất trên đường đi lưới

### Đặc tả

Cho lưới `n × m`, mỗi ô có một chi phí nguyên. Bắt đầu ở ô trên trái, đi tới ô dưới phải, mỗi bước chỉ được đi xuống hoặc sang phải. Chi phí đường là tổng chi phí mọi ô đi qua, tính cả hai đầu.

Yêu cầu chỉ in tổng chi phí nhỏ nhất, không yêu cầu đường cụ thể.

Giới hạn minh họa:

```text
1 ≤ n,m ≤ 2000
|cost[row][col]| ≤ 10⁹
```

Mọi ô đều đi được, không có tường. Chi phí âm vẫn được phép vì đường chỉ tiến xuống hoặc phải, không có chu trình để đi lặp vô hạn.

Đầu vào gồm `n`, `m`, tiếp theo là `n` hàng, mỗi hàng `m` số.

### Trạng thái hai chiều

Đặt:

```text
F(row,col) = chi phí nhỏ nhất tới ô (row,col)
```

Với ô không phải đầu, bước cuối tới nó từ trên hoặc từ trái:

```text
F(row,col)
    = cost[row][col]
      + min(F(row - 1,col), F(row,col - 1))
```

Chỉ lấy những ô tiền nhiệm thật sự tồn tại. Ô đầu có giá trị chính chi phí của nó.

Tính từng hàng từ trên xuống, từng cột từ trái sang. Công thức chỉ cần giá trị trên ở hàng trước và giá trị trái vừa tính trong hàng hiện tại.

## 6. Từ hai hàng xuống một hàng

Có thể dùng `previous[col]` cho hàng trước, `current[col]` cho hàng hiện tại, rồi đổi hai hàng sau khi tính xong. Bộ nhớ DP giảm từ `O(nm)` xuống `O(m)`.

Nhưng nếu vẫn giữ toàn bộ ma trận chi phí đầu vào, tổng bộ nhớ chương trình vẫn có phần `O(nm)`. Muốn tổng phần dữ liệu chính cũng giảm, đọc và xử lý chi phí lần lượt theo thứ tự hàng mà thuật toán cần.

Tiếp tục dùng một mảng `dp[col]`. Trước khi cập nhật ô `(row,col)`:

```text
dp[col]     là giá trị từ ô phía trên, chưa bị ghi đè
dp[col - 1] là giá trị từ ô phía trái của hàng hiện tại,
            nếu col > 0
```

Sau khi lấy hai giá trị và chi phí hiện tại, ghi kết quả vào chính `dp[col]`. Giá trị phía trên ở cột đó không còn cần cho các ô phía sau trong hàng, nên có thể bỏ.

### Vì sao duyệt trái sang phải?

`dp[col - 1]` cần là trạng thái mới của hàng hiện tại. Duyệt trái sang phải bảo đảm nó đã được tính.

Nếu duyệt phải sang trái mà giữ nguyên công thức, cả `dp[col]` và `dp[col - 1]` có thể còn thuộc hàng trước. Thuật toán không còn mô tả hai tiền nhiệm đúng của ô hiện tại.

Nén một hàng không tạo một thứ tự duyệt chung cho mọi bài. Phải suy ra trạng thái nào cần là cũ, trạng thái nào cần là mới.

## 7. Cài đặt C++17 đọc và tính lần lượt

```cpp
#include <algorithm>
#include <iostream>
#include <limits>
#include <vector>
using namespace std;

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n, m;
    cin >> n >> m;

    const long long INF = numeric_limits<long long>::max() / 4;
    vector<long long> dp(m, INF);
    dp[0] = 0;

    for (int row = 0; row < n; ++row) {
        for (int col = 0; col < m; ++col) {
            long long cost;
            cin >> cost;

            long long from_above = dp[col];
            long long from_left = (col > 0 ? dp[col - 1] : INF);
            dp[col] = min(from_above, from_left) + cost;
        }
    }

    cout << dp[m - 1] << '\n';
}
```

Khởi tạo `dp[0] = 0` đóng vai trò nguồn ảo riêng cho ô đầu. Các ô khác ban đầu là `INF`, nên hàng đầu chỉ được đi từ trái sau khi tính ô đầu.

Ở những hàng sau, `dp[0]` đã là kết quả ô đầu cột của hàng trước, nên cột đầu chỉ nhận từ trên.

Vì không có tường, mọi ô đều tới được. Tại mỗi phép cộng, ít nhất một tiền nhiệm có giá trị hữu hạn, hoặc là nguồn ảo của ô đầu, nên `INF` không bị chọn để cộng như một đường hợp lệ.

Nếu mở rộng sang lưới có ô bị chặn, cần xử lý trạng thái không thể tới và chỉ cộng khi tiền nhiệm hợp lệ. Không dùng nguyên mẫu rồi để một số rất lớn bị cộng với chi phí âm như thể đó là đường thật.

### Ca tự đối chiếu

```text
3 4
1 3 1 2
2 1 8 1
4 2 1 3
```

Các hàng giá trị DP đầy đủ để đối chiếu:

```text
1 4 5 7
3 4 12 8
7 6 7 10
```

Đáp án là `10`. Bản một hàng chỉ giữ hàng đang dần được cập nhật, không lưu cả bảng minh họa trên. Đây là ca để tự chạy, không phải báo cáo thực thi.

## 8. Chứng minh nén một hàng giữ đúng kết quả

Giả sử đã hoàn tất hàng `row - 1`, mảng `dp` chứa đúng các giá trị hàng đó.

Trong lúc xử lý hàng `row`, trước cột `col`:

- Các cột nhỏ hơn `col` đã chứa kết quả hàng hiện tại.
- Các cột từ `col` trở đi vẫn chứa kết quả hàng trước.

Vì vậy `dp[col]` đúng giá trị phía trên; nếu `col > 0`, `dp[col - 1]` đúng giá trị phía trái.

Phép gán áp dụng đúng công thức `F`. Sau khi ghi, cột đó chuyển từ trạng thái hàng trước sang hàng hiện tại, duy trì bất biến cho cột sau.

Ở hàng đầu, khởi tạo và nguồn ảo xử lý đúng trường hợp chỉ có đường từ trái. Tại cột đầu các hàng sau, chỉ có đường từ trên. Các ca `n = 1`, `m = 1` cũng nằm trong cách xử lý đó.

Sau cột cuối, toàn bộ mảng chứa đúng hàng hiện tại. Theo quy nạp theo hàng, khi kết thúc, `dp[m - 1]` là `F(n - 1,m - 1)`.

Không cần lưu chi phí các ô đã xử lý, vì ảnh hưởng của chúng đã được tổng hợp vào những trạng thái tiền nhiệm cần cho tương lai.

## 9. Tài nguyên và kiểu số của ví dụ

Mỗi ô được đọc và cập nhật một lần:

```text
Thời gian: O(nm)
Bộ nhớ phụ cho DP: O(m)
```

Do không lưu ma trận đầu vào, phần dữ liệu thuật toán chính cũng không có một bảng chi phí `O(nm)` riêng.

Nếu mỗi `long long` trong môi trường đang xét chiếm `8` byte:

- Một bảng `2000 × 2000` cần `32000000` byte cho nội dung.
- Một hàng `2000` ô cần `16000` byte cho nội dung.

Đây là phép tính dung lượng phần tử, không phải bộ nhớ đỉnh đo được của toàn tiến trình. Cấu trúc quản lý và bộ đệm nhập xuất còn có chi phí khác.

Mỗi đường đi qua đúng `n + m - 1 ≤ 3999` ô. Trị tuyệt đối tổng không vượt `3999 · 10⁹`, phù hợp `long long`; `int` 32 bit chưa đủ bảo đảm.

`INF` lớn hơn nhiều mọi chi phí đường hữu hạn trong miền này. Giá trị đặc biệt chỉ an toàn khi ý nghĩa và phép toán liên quan đã được phân tích, không phải vì được gọi là “vô cực”.

### Có thể giảm xuống O(min(n,m)) không?

Về phụ thuộc, có thể chọn chiều ngắn hơn làm bề rộng hàng lưu nếu xử lý theo chiều tương ứng. Nhưng đầu vào theo hàng không tự cung cấp thứ tự duyệt theo cột.

Nếu phải lưu toàn bộ ma trận để chuyển vị chỉ nhằm giảm hàng DP, tổng bộ nhớ có thể tăng trở lại. Chỉ đổi chiều khi cách truy cập và các vùng lưu bổ sung phù hợp; không báo `O(min(n,m))` cho mã thực sự vẫn giữ `m` ô mà không đổi cách đọc.

## 10. Bài ba lô có thể cần hướng cập nhật ngược lại

Với ba lô 0/1, mỗi vật được lấy tối đa một lần, công thức dùng **hàng trước** ở cả hai ứng viên:

```text
F(i,c) = max(F(i - 1,c), F(i - 1,c - weight[i]) + value[i])
```

Dùng một mảng thì duyệt sức chứa giảm dần:

```cpp
for (int capacity = W; capacity >= weight; --capacity) {
    dp[capacity] = max(dp[capacity],
                       dp[capacity - weight] + value);
}
```

Khi cập nhật `capacity`, ô tại `capacity - weight` chưa được ghi trong lượt vật hiện tại. Nó vẫn là hàng trước, đúng điều công thức cần, với giả thiết trọng lượng dương.

Nếu duyệt tăng dần, một vật trọng lượng `2`, giá trị `3`, sức chứa `4` có thể tạo `dp[2] = 3` rồi dùng lại để có `dp[4] = 6`, chọn cùng vật hai lần.

Trong DP lưới, cần trạng thái trái của **hàng mới**, nên duyệt tăng. Trong ba lô 0/1, cần sức chứa nhỏ hơn của **hàng cũ**, nên duyệt giảm.

Nếu bài cho dùng vật vô hạn, phụ thuộc có thể khác và duyệt tăng có thể đúng. Phải bắt đầu từ đặc tả, không học thuộc rằng mảng một chiều luôn duyệt ngược.

## 11. Phụ thuộc chéo cần một biến tạm

Một số công thức trên hai chuỗi hoặc hai chiều dùng thêm:

```text
F(row - 1,col - 1)
```

Khi duyệt từ trái sang phải, `dp[col - 1]` đã là hàng mới, không còn là ô chéo cũ. Có thể cần giữ riêng giá trị hàng trước vừa bị ghi đè:

```text
old_current = dp[col]
Tính trạng thái mới bằng:
    dp[col]       : phía trên cũ
    dp[col - 1]   : phía trái mới
    old_diagonal  : chéo trên trái cũ
Ghi trạng thái mới vào dp[col]
old_diagonal = old_current
```

Đây là mẫu quản lý giá trị tạm, không phải công thức hoàn chỉnh cho mọi bài chuỗi. Cơ sở hàng, cột và thứ tự cập nhật `old_diagonal` phải phù hợp trạng thái cụ thể.

Trước khi nén, đánh dấu từng toán hạng là hàng cũ, hàng mới hoặc giá trị đã bị ghi đè cần giữ. Bản phụ thuộc ngắn thường giúp phát hiện thiếu một biến tạm trước khi chạy.

## 12. Khôi phục nghiệm cần thông tin riêng

Bản một hàng của bài lưới trả đúng tổng nhỏ nhất, nhưng không giữ mọi quyết định để dựng lại ngay một đường từ đích về đầu.

Nếu đề yêu cầu cả đường, có thể cân nhắc:

- Lưu hướng tiền nhiệm cho mỗi ô trong khi tính DP.
- Lưu một số điểm kiểm tra rồi tính lại những đoạn cần thiết.
- Dùng một phương pháp chia để trị hoặc khôi phục khác có chứng minh phù hợp.

Lưu một hướng cho mỗi ô có thể ít hơn nhiều so với lưu tổng 64 bit cho mỗi ô, nhưng vẫn là `O(nm)` đơn vị thông tin theo số ô. Không báo toàn lời giải là `O(m)` nếu còn giữ ma trận hướng.

Nếu nhiều đường cùng tối ưu và đề cho phép bất kỳ đường nào, chọn một hướng hòa phù hợp là đủ. Nếu có quy tắc phụ như đường nhỏ nhất từ điển, quyết định hòa phải được chứng minh theo yêu cầu đó.

Giảm bộ nhớ có thể đánh đổi bằng mất khả năng truy vấn trạng thái cũ, cần tính lại hoặc cần biểu diễn quyết định khác. Đánh giá trên đầy đủ đầu ra đề yêu cầu.

## 13. Bỏ mảng phụ bằng cách truy vấn lại

Một Fenwick lưu tổng mảng và cần hỗ trợ gán một điểm. Để đổi gán thành cộng, cần giá trị hiện tại tại điểm đó.

Hai lựa chọn:

1. Giữ mảng `current`, đọc giá trị cũ trong `O(1)`, rồi cập nhật cây.
2. Bỏ mảng `current`, lấy giá trị điểm bằng hiệu hai tổng tiền tố Fenwick, tốn thêm `O(log n)`, rồi cập nhật.

Cả hai có thể đúng nếu cây đang phản ánh trạng thái hiện tại. Cách thứ hai giảm một mảng tuyến tính nhưng tăng công việc; mỗi gán vẫn có thể là `O(log n)` với hằng số lớn hơn.

Nếu còn có cập nhật đoạn, mảng phụ không được cập nhật đồng bộ có thể sai hơn việc truy vấn lại. Nguồn dữ liệu đúng phải được xác định rõ, không chỉ đếm số mảng.

Tương tự, một đại lượng có thể tính lại từ tiền tố hoặc tọa độ nén. Chỉ bỏ bản lưu khi thông tin vẫn khôi phục đúng với chi phí phù hợp.

## 14. Vòng đời đối tượng và bộ nhớ đỉnh

Giảm một bảng chưa chắc giảm đỉnh nếu còn các bản sao hoặc vùng tạm cùng tồn tại.

### Trong C++

- Truyền vector theo giá trị có thể tạo bản sao khi không dùng cơ chế chuyển phù hợp.
- Tạo `copy = original` giữ hai vùng dữ liệu.
- `clear()` làm số phần tử về `0` nhưng không bảo đảm trả hết dung lượng dự trữ.
- `reserve()` không tạo các phần tử để ghi theo chỉ số.
- Tham chiếu có thể mất hiệu lực khi vector tăng dung lượng.

Truyền tham chiếu chỉ đúng khi vòng đời và quyền thay đổi dữ liệu phù hợp. Không đổi mọi tham số thành tham chiếu rồi làm mảng của bộ gọi bị sửa ngoài ý định.

### Trong Python

- `[[]] * n` tạo nhiều tham chiếu tới cùng một list con, không phải các hàng độc lập.
- Cắt list thường tạo list mới.
- Đọc toàn bộ rồi `split()` giữ nhiều token cùng lúc.
- Danh sách số và các chuỗi kết quả có thể cùng sống với chuỗi nối cuối.

Tạo hàng độc lập bằng:

```python
rows = [[0] * m for _ in range(n)]
```

Nhưng nếu chỉ cần một hàng, tránh tạo cả bảng từ đầu vẫn là thay đổi lớn hơn.

Đo bộ nhớ đỉnh theo phạm vi công cụ, không chỉ nhìn dữ liệu còn lại cuối hàm. Một vùng đã hết vòng đời logic có thể không làm bộ nhớ tiến trình giảm ngay đúng kích thước đó trong mọi môi trường.

## 15. Kiểu nhỏ hơn và biểu diễn gọn có điều kiện

| Thông tin | Câu hỏi trước khi đổi kiểu |
|---|---|
| Cờ `0/1` | Có cần một số nguyên lớn cho mỗi ô không? |
| Hướng đi có vài khả năng | Có thể dùng mã nhỏ thay tổng 64 bit không? |
| Chỉ số đỉnh | Giá trị lớn nhất có nằm trong kiểu đã chọn không? |
| Tổng hoặc tích | Cận trung gian có vượt kiểu nhỏ hơn không? |
| Giá trị modulo | Phép nhân trước modulo cần kiểu rộng nào? |

Không thu hẹp kiểu tổng để đáp ứng bộ nhớ nếu nó tràn trên dữ liệu hợp lệ. Một lỗi số học có thể biểu hiện thành Wrong Answer hoặc làm sai chỉ số ở bước sau.

Đóng gói bit có thể tiết kiệm cho cờ nhưng thêm độ phức tạp truy cập. Chọn khi cần và kiểm tra hợp đồng cấu trúc; không giả định mọi vùng cờ là một mảng byte thông thường.

Giảm hằng số khác giảm bậc. Chuyển tổng 64 bit sang kiểu gọn hơn giảm kích thước mỗi phần tử; chuyển bảng `n × m` sang một hàng giảm số phần tử phải giữ từ tích hai chiều xuống một chiều.

## 16. Quy trình nén bộ nhớ có thể kiểm tra

1. Viết mô hình trạng thái rõ và bản đầy đủ cho ca nhỏ nếu cần.
2. Liệt kê những trạng thái mỗi bước đọc.
3. Xác định lần dùng cuối của từng nhóm trạng thái.
4. Chọn vùng dùng lại, kèm thứ tự cập nhật.
5. Ghi bất biến chỉ ra mỗi ô là trạng thái cũ hay mới tại thời điểm đọc.
6. Đối chiếu bản nén với bản đầy đủ trên ca nhỏ.
7. Kiểm tra yêu cầu khôi phục hoặc truy vấn trạng thái cũ.
8. Đo bộ nhớ đỉnh trên cùng công việc và dữ liệu lớn phù hợp.

Giữ bản đầy đủ ở miền nhỏ để không tự vượt bộ nhớ khi đối chiếu. Với dữ liệu lớn, dùng ca có đáp án công thức hoặc thuộc tính đã chứng minh để xác nhận bổ sung.

Không so một bản bỏ yêu cầu xuất đường với một bản có khôi phục rồi quy toàn bộ chênh lệch cho nén mảng. Hai phiên bản cần hoàn tất cùng hợp đồng hoặc ghi rõ sự khác nhau.

## 17. Kiểm thử nhắm vào lịch cập nhật

Với DP lưới:

| Ca | Điều cần kiểm tra |
|---|---|
| `1 × 1` | Nguồn ảo và chi phí ô đầu |
| Một hàng | Chỉ phụ thuộc bên trái |
| Một cột | Chỉ phụ thuộc phía trên |
| Có cả âm và dương | Không giả định tổng chỉ tăng |
| Hai đường cùng tối ưu | Giá trị đúng dù lựa chọn hòa khác nhau |
| Chi phí lớn | Kiểu tổng |
| Hình chữ nhật rất lệch | Chiều thực sự đang lưu và thứ tự đọc |

Bản hai chiều trực tiếp có thể làm oracle trên lưới nhỏ. So sau mỗi hàng giúp tìm thời điểm đầu tiên một ô dùng nhầm giai đoạn.

Với ba lô, dùng ca một vật nhưng sức chứa đủ cho hai bản sao giả để phát hiện hướng vòng lặp sai. Với công thức có ô chéo, dùng kích thước nhỏ không vuông và dữ liệu làm các nhánh khác nhau rõ ràng.

Nếu chấm báo Memory Limit Exceeded, liệt kê các vùng cùng tồn tại trước khi đổi kiểu. Nếu sau nén thành Wrong Answer, ưu tiên kiểm tra thứ tự, khởi tạo và dữ liệu bị ghi đè sớm.

## 18. Bài tập tự luyện

### Bài 1 — Dữ liệu hết vai trò

Bài chỉ hỏi tổng đoạn tĩnh. Bạn giữ cả mảng gốc và tiền tố. Có thể bỏ mảng nào nếu không có yêu cầu khác? Cách xây khi đọc thay đổi ra sao?

### Bài 2 — Hai trạng thái cũ

Vì sao phải tính `current` trước khi gán `previous2 = previous1` trong bài chọn vị trí không kề nhau? Dùng `[4,5]` để cho thấy lỗi.

### Bài 3 — Một hàng lưới

Trước ô `(row,col)` khi duyệt trái sang phải, `dp[col]` và `dp[col - 1]` thuộc hàng nào? Sau ghi `dp[col]`, giá trị cũ nào được bỏ và vì sao không còn cần?

### Bài 4 — Khôi phục nghiệm

Bạn nén giá trị xuống một hàng nhưng lưu hướng cho mỗi ô. Vì sao không được báo toàn bộ bộ nhớ là `O(m)`?

### Bài 5 — Hai hướng vòng lặp

Vì sao lưới cần giá trị trái mới còn ba lô 0/1 cần giá trị sức chứa nhỏ hơn cũ? Giải thích hai hướng duyệt khác nhau.

### Bài 6 — Biểu diễn Python

Với `rows = [[0] * m] * n`, sửa `rows[0][0]` có thể ảnh hưởng các hàng khác vì sao? Cách tạo bảng độc lập là gì, và khi nào không cần tạo cả bảng?

### Bài 7 — Thu hẹp kiểu

Vì sao đổi mọi tổng từ `long long` thành `int` không an toàn nếu chưa có cận? Trong bài lưới, cận tổng đường dựa trên đại lượng nào?

## 19. Gợi ý tự đối chiếu

**Bài 1.** Chỉ giữ tiền tố, xây mỗi ô từ tiền tố trước và giá trị vừa đọc. Không cần mảng gốc nếu công việc sau suy ra đủ từ bảng đó.

**Bài 2.** Gán sớm làm mất `F(i - 2)`, thay bằng `F(i - 1)`. Với `[4,5]`, có thể cộng `4 + 5 = 9` dù kề nhau, trong khi đáp án đúng là `5`.

**Bài 3.** `dp[col]` là hàng trước, `dp[col - 1]` là hàng hiện tại. Sau ghi, giá trị trên tại cột đó không được công thức các cột sau đọc lại; chúng cần trên của chính chúng và trái mới.

**Bài 4.** Ma trận hướng vẫn có số ô theo `nm`, dù mỗi ô gọn hơn số tổng. Tổng bộ nhớ gồm cả nó và hàng giá trị.

**Bài 5.** Lưới phụ thuộc cùng hàng hiện tại ở trái, nên cần cập nhật trước. Ba lô 0/1 dùng hàng vật trước, nên ngăn ô sức chứa nhỏ bị cập nhật bằng vật hiện tại trước lúc đọc.

**Bài 6.** Phép nhân list lặp tham chiếu tới cùng list con. Comprehension tạo từng hàng độc lập; nếu thuật toán chỉ cần một hoặc hai hàng, không cần toàn bảng.

**Bài 7.** Tổng có thể vượt miền `int` dù từng chi phí riêng vừa. Một đường trong bài có `n + m - 1` ô, nên cận trị tuyệt đối bằng số ô đó nhân `10⁹`.

## 20. Danh sách tự kiểm tra trước khi nộp

1. Mỗi vùng dữ liệu có cần cho đầu ra thật không?
2. Đã xác định lần đọc cuối trước khi ghi đè hoặc giải phóng chưa?
3. Nén vùng lưu có giữ ý nghĩa trạng thái và mọi phụ thuộc không?
4. Tại mỗi bước, ô cần là cũ hay mới đã được ghi trong bất biến chưa?
5. Có biến tạm cần giữ trước khi ghi đè, như ô chéo không?
6. Có thể đọc lần lượt theo đúng thứ tự cần mà không lưu cả bảng không?
7. Khôi phục, quy tắc hòa hoặc truy vấn lịch sử cần thêm dữ liệu nào?
8. Các bản sao, vùng tạm và đầu ra cùng tồn tại đã được tính vào đỉnh chưa?
9. Kiểu nhỏ hơn có cận đúng cho cả giá trị trung gian không?
10. Đã so bản nén với bản đầy đủ trên ca nhỏ nhắm vào thứ tự cập nhật chưa?

Lưu ít trạng thái đúng không phải xóa dữ liệu theo cảm giác. Khi biết thông tin nào còn được dùng và mỗi ô đại diện cho thời điểm nào, bạn có thể giảm bộ nhớ mà vẫn giữ nguyên công thức, yêu cầu đầu ra và cơ sở chứng minh của lời giải.