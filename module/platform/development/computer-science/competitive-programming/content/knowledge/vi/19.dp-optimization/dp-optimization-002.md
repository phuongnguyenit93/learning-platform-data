# Sử dụng deque đơn điệu cho chuyển trạng thái theo cửa sổ

Một công thức DP có thể chỉ có n trạng thái nhưng vẫn chạy chậm vì mỗi trạng thái phải tìm giá trị tốt nhất trong k trạng thái trước. Nếu tập ứng viên là một cửa sổ trượt và giá trị dùng để so sánh ứng viên không đổi theo truy vấn, deque đơn điệu có thể giảm tổng thời gian từ `O(nk)` xuống `O(n)`.

Điểm quan trọng không phải chỉ dùng một hàng đợi hai đầu. Ta phải chứng minh vì sao một ứng viên có thể bị loại vĩnh viễn: có ứng viên mới không kém về giá trị và không hết hạn sớm hơn. Cùng với thứ tự chỉ số, lập luận ấy giúp giữ lại ít ứng viên mà vẫn trả đúng min hoặc max cho mọi trạng thái.

Bài này trình bày công thức cơ bản, cài đặt C++17 có truy vết, cách mở rộng cửa sổ, và một ứng dụng vào ba lô số lượng hữu hạn. Các kết quả ví dụ là giá trị đối chiếu suy ra từ dữ liệu, không phải báo cáo đã chạy chương trình hoặc được hệ thống chấm chấp nhận.

## 1. Nhận diện phần việc bị tính lặp

Xét:

```text
dp[0] = 0
dp[i] = cost[i] + min dp[j]
        với max(0, i - k) <= j <= i - 1
```

Mỗi trạng thái i chọn một trạng thái trước cách không quá k vị trí, rồi trả thêm chi phí `cost[i]`.

Cách trực tiếp:

```cpp
for (int i = 1; i <= n; ++i) {
    dp[i] = INF;
    for (int j = max(0, i - k); j < i; ++j) {
        dp[i] = min(dp[i], dp[j] + cost[i]);
    }
}
```

Đoạn mã minh họa giả định INF và kiểu số đã được chọn phù hợp. Có tối đa k nguồn cho mỗi i, nên thời gian là `O(nk)`. Nếu n và k đều khoảng 200000, cách này không đáp ứng được bằng cách chỉ tối ưu vài phép gán.

Giữa hai trạng thái liên tiếp, phần lớn cửa sổ giống nhau:

```text
Khi tính i:     [i - k,     i - 1]
Khi tính i + 1: [i - k + 1, i]
```

Ta chỉ cần bỏ các chỉ số quá cũ và thêm chỉ số mới i. Vấn đề là duy trì min của tập còn hiệu lực mà không quét lại toàn bộ.

### 1.1. Những đặc điểm cho phép dùng deque

Trong công thức này:

- Các ứng viên được đưa vào theo chỉ số tăng dần.
- Biên trái cửa sổ chỉ đi sang phải, nên một ứng viên hết hạn sẽ không hợp lệ trở lại.
- Giá trị dùng để xếp hạng ứng viên là `dp[j]`, đã cố định khi j được đưa vào.
- Một ứng viên mới ở bên phải không hết hạn sớm hơn ứng viên cũ.

Thiếu một trong các tính chất ấy, quy tắc loại ứng viên cần được xét lại. Không phải mọi chuyển có `min` trên một đoạn đều dùng được cùng một deque đơn điệu.

## 2. Hai lý do loại ứng viên

Deque lưu **chỉ số**, không chỉ lưu các giá trị DP. Nhờ chỉ số, ta biết ứng viên có còn trong cửa sổ và có thể truy vết nguồn được chọn.

### 2.1. Hết hạn: loại ở đầu

Khi tính i, mọi j nhỏ hơn `i - k` không được chọn. Vì deque lưu chỉ số tăng dần, các chỉ số hết hạn chỉ có thể nằm ở phía đầu.

```cpp
while (!dq.empty() && dq.front() < i - k) {
    dq.pop_front();
}
```

Dùng `< i - k`, không dùng `<= i - k`, vì j bằng `i - k` vẫn là một bước nhảy dài đúng k và hợp lệ.

Nếu i nhỏ hơn k, `i - k` âm; với chỉ số có dấu và mọi ứng viên không âm, không có chỉ số nào bị loại nhầm. Nếu dùng kiểu không dấu, phép trừ ấy có thể cuộn thành một số rất lớn. Các chương trình trong bài dùng chỉ số có dấu trong công thức cửa sổ.

### 2.2. Bị lấn át: loại ở cuối

Giả sử có ứng viên p cũ và r mới với:

```text
p < r
dp[r] <= dp[p]
```

Xét một truy vấn tương lai sau khi r đã được phép làm nguồn. Nếu p còn trong cửa sổ, r cũng còn: r mới hơn p và không hết hạn trước p. Đồng thời r có giá trị không lớn hơn.

Vì thế p không còn cần thiết để tìm **giá trị nhỏ nhất**. Có thể loại nó vĩnh viễn.

Khi thêm r, các ứng viên bị lấn át nằm ở cuối deque:

```cpp
while (!dq.empty() && dp[dq.back()] >= dp[r]) {
    dq.pop_back();
}
dq.push_back(r);
```

Đây không phải một phép đoán tham lam về toàn bộ đường đi. Ta đã có các giá trị DP đúng và chỉ loại những nguồn mà một nguồn khác thay thế được ở mọi cửa sổ tương lai liên quan.

### 2.3. Vì sao giữ ứng viên bằng giá trị nhưng mới hơn?

Nếu `dp[r] == dp[p]` và p nhỏ hơn r, hai ứng viên cho cùng chi phí nguồn, nhưng r sống trong cửa sổ ít nhất lâu bằng p. Với bài chỉ cần giá trị tối ưu hoặc một đường đi bất kỳ, giữ r là đủ.

Dùng `>=` khi loại cuối làm các giá trị trong deque tăng nghiêm ngặt. Dùng `>` giữ cả những ứng viên bằng nhau và cho các giá trị không giảm; cả hai có thể tính đúng giá trị min nếu phần còn lại của thuật toán đúng.

Quy tắc phá hòa ảnh hưởng nguồn truy vết. Nó không tự bảo đảm đường đi ít bước nhất, thứ tự từ điển nhỏ nhất hoặc số cách tối ưu. Những yêu cầu phụ cần được mô hình hóa và chứng minh riêng.

## 3. Bất biến của deque đơn điệu min

Trước khi lấy nguồn để tính trạng thái i, duy trì:

1. Các chỉ số trong deque tăng từ đầu đến cuối.
2. Mọi chỉ số trong deque thuộc cửa sổ nguồn hợp lệ của i.
3. Các giá trị DP tăng từ đầu đến cuối nếu loại bằng `>=`.
4. Mọi ứng viên hợp lệ đã bị loại do lấn át có một ứng viên không kém có thể thay nó; chuỗi thay thế cuối cùng dẫn tới một ứng viên còn được giữ hoặc một ứng viên đã hết hạn cùng với nó.

Tính chất thứ tư giải thích vì sao không cần giữ mọi nguồn. Tính chất thứ ba cho thấy giá trị nhỏ nhất trong các nguồn được giữ nằm ở đầu.

Kết hợp chúng, `dp[dq.front()]` bằng giá trị nhỏ nhất của toàn bộ tập nguồn hợp lệ, không chỉ nhỏ nhất trong một danh sách tùy ý.

### 3.1. Một ứng viên tốt hơn cũng có thể bị thay tiếp

Nếu p bị r lấn át, rồi r bị s mới hơn và không lớn hơn lấn át, s cũng không kém p và sống ít nhất lâu bằng r. Lập luận có tính bắc cầu.

Nếu r hết hạn trong một cửa sổ tương lai, mọi p cũ hơn r cũng đã hết hạn ở cửa sổ ấy. Vì vậy việc p không còn trong deque không làm mất một nguồn hợp lệ mà nguồn thay thế đã biến mất quá sớm.

### 3.2. Vì sao chỉ xét đuôi khi thêm nguồn?

Các giá trị trong deque đang tăng. Nếu giá trị cuối không nhỏ hơn giá trị mới, nó bị lấn át và được bỏ. Tiếp tục xét đuôi mới cho đến khi gặp giá trị nhỏ hơn hoặc deque rỗng.

Những giá trị đứng trước điểm dừng đều nhỏ hơn giá trị mới, nên chưa bị nguồn mới lấn át về min. Thêm nguồn vào cuối giữ cả thứ tự chỉ số và thứ tự giá trị.

## 4. Thứ tự thao tác để không dùng chính trạng thái hiện tại

Với nguồn yêu cầu `j < i`, một thứ tự rõ ràng là:

```text
Khởi tạo dp[0] = 0 và deque chứa chỉ số 0.
Với i từ 1 đến n:
    1. Xóa ở đầu các chỉ số < i - k.
    2. Dùng đầu deque để tính dp[i].
    3. Lưu chỉ số nguồn nếu cần truy vết.
    4. Loại ở cuối các ứng viên bị dp[i] lấn át.
    5. Thêm chỉ số i để phục vụ những trạng thái sau.
```

Không thêm i trước khi tính dp[i] trong công thức này. Nếu dùng giá trị khởi tạo của dp[i] làm nguồn, chương trình có thể tự phụ thuộc hoặc chọn một bước nhảy độ dài 0 mà đề không cho.

Cũng có cách tổ chức khác: ở đầu vòng i mới thêm trạng thái `i - 1`, rồi xóa hết hạn và truy vấn. Cách ấy đúng nếu khởi tạo và thời điểm chèn nhất quán. Không trộn hai mẫu khiến cùng một chỉ số bị chèn hai lần hoặc bị bỏ quên.

Trong bài ba lô hữu hạn ở phần sau, nguồn có thể bao gồm đúng vị trí hiện tại của **hàng trước**. Khi đó thứ tự chèn trước truy vấn lại có lý do đúng. Phải đọc công thức cụ thể, không học một thứ tự thao tác như quy tắc bất biến cho mọi bài.
## 5. C++17: đi tới đích với bước nhảy bị giới hạn

### 5.1. Đề bài và định dạng

Có các vị trí từ 0 đến n. Bắt đầu ở 0, mỗi lần được nhảy tiến từ 1 đến k vị trí. Khi đáp xuống i lớn hơn 0, trả `cost[i]`. Phải đến đúng vị trí n, không được đi lùi.

Chi phí có thể âm. Vì mọi bước tăng vị trí, không có chu trình để lấy chi phí âm vô hạn.

Giới hạn:

```text
1 <= n <= 200000
1 <= k <= n
|cost[i]| <= 10^9
```

Đầu vào gồm `n k`, sau đó n chi phí. Đầu ra gồm:

1. Tổng chi phí nhỏ nhất.
2. Số bước nhảy của một đường đi tối ưu.
3. Các vị trí trên đường đi, gồm cả 0 và n.

Không yêu cầu ít bước nhất trong các đường có cùng chi phí, cũng không có yêu cầu phụ về thứ tự từ điển.

### 5.2. Công thức

```text
dp[i] = chi phí nhỏ nhất để đến đúng i
dp[0] = 0
dp[i] = cost[i] + min dp[j], với max(0, i - k) <= j < i
```

Mỗi đường tới i có một vị trí áp chót j trong cửa sổ. Bỏ bước cuối cho một đường tới j. Ngược lại, một đường hợp lệ tới j ghép với bước nhảy j đến i tạo một đường hợp lệ tới i.

Vì chi phí bước cuối chỉ là `cost[i]`, lấy nguồn có dp nhỏ nhất cho giá trị tốt nhất. Deque duy trì đúng min ấy theo bất biến đã nêu.

### 5.3. Chương trình

```cpp
#include <algorithm>
#include <deque>
#include <iostream>
#include <vector>
using namespace std;

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n, k;
    cin >> n >> k;
    vector<long long> cost(n + 1, 0);
    for (int i = 1; i <= n; ++i) cin >> cost[i];

    vector<long long> dp(n + 1, 0);
    vector<int> parent(n + 1, -1);
    deque<int> dq;
    dq.push_back(0);

    for (int i = 1; i <= n; ++i) {
        while (!dq.empty() && dq.front() < i - k) {
            dq.pop_front();
        }

        // Moi vi tri den duoc vi k >= 1 va khong co vi tri cam.
        int from = dq.front();
        dp[i] = dp[from] + cost[i];
        parent[i] = from;

        while (!dq.empty() && dp[dq.back()] >= dp[i]) {
            dq.pop_back();
        }
        dq.push_back(i);
    }

    vector<int> path;
    for (int at = n; at != -1; at = parent[at]) {
        path.push_back(at);
    }
    reverse(path.begin(), path.end());

    cout << dp[n] << '\n';
    cout << path.size() - 1 << '\n';
    for (int i = 0; i < int(path.size()); ++i) {
        if (i > 0) cout << ' ';
        cout << path[i];
    }
    cout << '\n';
}
```

Điều kiện `k >= 1` và mọi vị trí được phép bảo đảm luôn có nguồn hợp lệ. Đặc biệt vị trí `i - 1` luôn có thể đến và nằm trong cửa sổ của i. Nếu nó bị loại do lấn át, một nguồn thay thế còn hợp lệ giữ được khả năng truy vấn.

Mỗi `parent[i]` nhỏ hơn i và thỏa `i - parent[i] <= k`. Truy ngược vì thế kết thúc ở 0, không tạo chu trình. Chỉ số đã bị xóa khỏi deque vẫn còn trong mảng dp và parent, nên việc xóa ứng viên không làm mất dấu vết của các đường đã được tạo.

### 5.4. Theo dõi ví dụ

Đầu vào:

```text
5 2
4 2 7 1 3
```

| i | Cửa sổ nguồn | Nguồn được chọn | `dp[i]` | Deque sau khi thêm i, ghi `chỉ số:giá trị` |
|---:|---|---:|---:|---|
| 0 | Không áp dụng | Không có | 0 | `[0:0]` |
| 1 | `[0, 0]` | 0 | 4 | `[0:0, 1:4]` |
| 2 | `[0, 1]` | 0 | 2 | `[0:0, 2:2]` |
| 3 | `[1, 2]` | 2 | 9 | `[2:2, 3:9]` |
| 4 | `[2, 3]` | 2 | 3 | `[2:2, 4:3]` |
| 5 | `[3, 4]` | 4 | 6 | `[4:3, 5:6]` |

Ở i bằng 2, chỉ số 1 bị loại ở cuối vì trạng thái 2 mới hơn và có chi phí 2 nhỏ hơn 4. Ở i bằng 3, chỉ số 0 hết hạn vì khoảng cách tới 3 vượt k.

Đường tối ưu của chương trình là:

```text
0 -> 2 -> 4 -> 5
Chi phí = 2 + 1 + 3 = 6
```

Đầu ra tương ứng:

```text
6
3
0 2 4 5
```

### 5.5. Miền số

Một đường đi ghé không quá n vị trí có chi phí, mỗi chi phí có trị tuyệt đối không quá `10^9`. Do đó trị tuyệt đối của chi phí đường đi không vượt `2 * 10^14` theo giới hạn trên.

Dùng `long long` cho cost và dp. Không chỉ nâng kiểu của đáp án cuối: phép cộng trong chuyển cũng phải thực hiện trên kiểu đủ rộng.

Chi phí âm không phá bất biến deque. Giá trị của một nguồn dp[j] vẫn cố định sau khi tính, và phép so sánh giữa hai nguồn không phụ thuộc trạng thái i tương lai.

## 6. Phân tích khấu hao: vì sao tổng thời gian tuyến tính?

Trong một vòng i, phần loại cuối có thể xóa nhiều chỉ số, nên thời gian **một vòng** không nhất thiết là `O(1)`. Tuy nhiên:

- Mỗi chỉ số được thêm vào deque đúng một lần.
- Sau khi bị xóa, nó không được thêm lại.
- Nó chỉ có thể bị xóa một lần, ở đầu do hết hạn hoặc ở cuối do lấn át.

Qua toàn bộ chương trình, có `n + 1` lần thêm và không quá `n + 1` lần xóa. Mỗi thao tác ở hai đầu có chi phí hằng số, nên tổng phần deque là `O(n)`.

Đây là phân tích khấu hao: một số bước đắt được bù bởi việc những phần tử ấy sẽ không tạo chi phí thêm lần nữa. Không viết rằng mỗi vòng lặp luôn xóa tối đa một phần tử.

### 6.1. Bộ nhớ deque và bộ nhớ chương trình

Ngay trước truy vấn i, các ứng viên nằm trong cửa sổ có tối đa k vị trí. Sau khi thêm i cho tương lai, có thể giữ tới k + 1 chỉ số trước lần xóa hết hạn tiếp theo. Bộ nhớ deque có bậc `O(k)`.

Nhưng chương trình hoàn chỉnh còn giữ cost, dp, parent và path, nên tổng bộ nhớ là `O(n)`, không phải `O(k)`.

Nếu chỉ cần giá trị cuối và đọc chi phí theo thứ tự, có thể lưu trong deque các cặp `(chỉ số, giá trị DP)` thay vì giữ toàn bộ dp, xử lý từng cost khi đọc. Khi ấy phần bộ nhớ làm việc có thể giảm về `O(k)`.

Cách ấy không còn cung cấp trực tiếp toàn bộ dấu vết để in đường đi. Muốn vừa tiết kiệm bộ nhớ vừa dựng lời giải, cần một phương án bổ sung phù hợp; xóa một giá trị khỏi deque không tự lưu lịch sử của nó.

## 7. Biến thể max và các khóa so sánh

### 7.1. Tối đa hóa trên cửa sổ

Nếu:

```text
dp[i] = reward[i] + max dp[j] trên cửa sổ nguồn
```

giữ các giá trị giảm từ đầu đến cuối. Khi thêm i:

```cpp
while (!dq.empty() && dp[dq.back()] <= dp[i]) {
    dq.pop_back();
}
dq.push_back(i);
```

Đầu deque cho max. Điều kiện hết hạn theo chỉ số không đổi, vì nó xuất phát từ miền nguồn chứ không từ mục tiêu min hoặc max.

Không đổi điều kiện loại hết hạn chỉ vì đổi từ min sang max. Cũng không đổi dấu một phần chi phí tùy ý mà chưa viết lại toàn bộ mục tiêu.

### 7.2. Khóa không nhất thiết là dp[j]

Một dạng tổng quát thuận tiện:

```text
dp[i] = A[i] + min B[j] với L[i] <= j <= R[i]
B[j] = một biểu thức đã cố định khi j được đưa vào.
```

Ví dụ:

```text
dp[i] = cost[i] + min (dp[j] + c * (i - j))
      = cost[i] + c * i + min (dp[j] - c * j)
```

Deque phải so sánh khóa `dp[j] - c * j`, không so dp[j] thuần. Phần `cost[i] + c * i` giống nhau cho mọi ứng viên tại i, nên được tách khỏi min.

Suy cận cho cả khóa và phần cộng bên ngoài. Khóa biến đổi có thể có độ lớn hơn các giá trị DP được in cuối cùng.

### 7.3. Một khóa dùng cho nhiều ứng viên có cùng giá trị

Nếu lời giải có quy tắc phụ có thể biểu diễn bằng một khóa so sánh cố định, chẳng hạn tối ưu một cặp đại lượng theo thứ tự từ điển, có thể cân nhắc deque trên cặp khóa ấy.

Nhưng phải chứng minh hai điều như trước: so sánh đó không đổi theo truy vấn và một ứng viên bị loại được nguồn mới thay thế đúng cả mục tiêu chính lẫn mục tiêu phụ. Không suy rằng lấy chỉ số mới hơn khi hòa chi phí sẽ giải mọi quy tắc phụ của đề.

## 8. Cửa sổ có hai biên thay đổi

Giả sử cần lấy min khóa nguồn trên `[L[i], R[i]]`. Một cách dùng deque trực tiếp là duyệt i theo thứ tự mà:

```text
L[i] không giảm
R[i] không giảm
Mọi giá trị nguồn cần chèn đã được tính đúng trước lúc chèn.
```

Duy trì biến rightAdded. Với mỗi truy vấn i:

1. Thêm lần lượt các chỉ số mới đến R[i], loại lấn át ở cuối trước mỗi lần thêm.
2. Loại đầu có chỉ số nhỏ hơn L[i].
3. Lấy đầu nếu còn ứng viên.

Khi các nguồn chính là các trạng thái DP trước, thường cần `R[i] < i`, hoặc một quan hệ phụ thuộc khác bảo đảm nguồn đã biết. Không chèn một trạng thái chưa tính chỉ vì biên phải đã được yêu cầu đến đó.

Mỗi nguồn vẫn chỉ được thêm và xóa một lần, nên chi phí theo tổng số nguồn và truy vấn là tuyến tính nếu các biên được cung cấp và xử lý trong thời gian hằng số.

### 8.1. Điều gì hỏng khi biên trái lùi lại?

Một chỉ số đã bị xóa do hết hạn có thể trở thành hợp lệ ở truy vấn sau. Deque không còn giữ nó để trả lời, nên phép xóa vĩnh viễn không được bảo đảm.

Nếu các truy vấn có thể đổi thứ tự mà vẫn đúng quan hệ phụ thuộc, đôi khi có thể sắp xếp chúng. Với DP, thứ tự tính thường bị ràng buộc nên không được tùy ý đổi. Có thể cần cây đoạn, cấu trúc truy vấn đoạn hoặc một hướng khác theo bài toán.

### 8.2. Biên phải lùi cũng cần xét lại

Một ứng viên mới có thể đã làm ứng viên cũ bị loại do lấn át. Nếu truy vấn sau có R nhỏ hơn chỉ số ứng viên mới, nguồn thay thế không còn hợp lệ dù nguồn cũ vẫn thuộc miền cần hỏi.

Đó là lý do điều kiện ứng viên mới sống ít nhất lâu bằng ứng viên cũ phải được kiểm tra trên toàn miền truy vấn tương lai, không chỉ trên quy tắc hết hạn phía trái.
## 9. Ứng dụng: ba lô số lượng hữu hạn

### 9.1. Công thức ban đầu

Có nhiều loại đồ vật. Một loại đang xét có khối lượng w dương, lợi ích v và tối đa c bản sao. Gọi:

```text
old[capacity] = lợi ích lớn nhất với sức chứa không vượt capacity,
                chỉ dùng các loại đã xử lý trước.
new[capacity] = cùng mục tiêu sau khi cho phép thêm loại hiện tại.
```

Được phép chọn rỗng. Trước khi xét loại đầu tiên, old bằng 0 ở mọi sức chứa.

Với một capacity, thử số lượng t của loại hiện tại:

```text
new[capacity] = max (old[capacity - t*w] + t*v)
               với 0 <= t <= c và t*w <= capacity.
```

Nếu mỗi ô thử mọi t, số lượng bản sao lớn có thể làm chuyển rất tốn thời gian. Ta muốn đưa max này về một cửa sổ có khóa cố định.

### 9.2. Chia theo phần dư modulo w

Viết:

```text
capacity = r + x*w, với 0 <= r < w và x >= 0.
```

Mọi chỉ số nguồn `capacity - t*w` giữ nguyên phần dư r. Đặt:

```text
y = x - t.
```

Điều kiện số lượng trở thành:

```text
max(0, x - c) <= y <= x.
```

Công thức:

```text
new[r + x*w]
= max (old[r + y*w] + (x - y)*v)
= x*v + max (old[r + y*w] - y*v)
```

Max chạy trên cửa sổ y vừa nêu. Khóa nguồn:

```text
key[y] = old[r + y*w] - y*v.
```

Trong lúc xử lý một loại, hàng old không thay đổi, nên key cố định. Khi x tăng, cả hai biên cửa sổ không giảm. Có thể dùng deque max cho từng r.

### 9.3. Vì sao chèn y bằng x trước khi truy vấn?

Cửa sổ gồm cả y bằng x, tương ứng t bằng 0: không lấy bản sao nào của loại hiện tại. Nguồn ấy là `old[r + x*w]`, đã có từ hàng trước.

Vì thế thứ tự trong một dãy phần dư là:

```text
Với x tăng dần:
    Xóa nguồn y < x - c.
    Tính key[x] từ old.
    Loại cuối có khóa không lớn hơn key[x], rồi thêm x.
    new[r + x*w] = x*v + khóa ở đầu deque.
```

Khác bài bước nhảy, việc đưa x vào trước truy vấn không dùng chính kết quả new đang tính. Nó dùng một giá trị của hàng old, nên không tạo phụ thuộc vòng hay lấy quá số bản sao.

### 9.4. Mỗi phần dư cần deque riêng

Các dung lượng có phần dư khác nhau không chuyển được cho nhau bằng cách chỉ thêm loại khối lượng w. Không để các ứng viên của r trước đi sang r sau.

Khởi tạo deque rỗng khi bắt đầu mỗi phần dư. Mỗi chỉ số capacity thuộc đúng một phần dư và một vị trí x, nên được xử lý đúng một lần trong hàng.

### 9.5. Ví dụ chỉ một loại

Có sức chứa W bằng 6, một loại khối lượng 2, lợi ích 3, tối đa 2 bản sao. Hàng old bằng 0.

Với r bằng 0, các x từ 0 đến 3:

| x | Sức chứa | Cửa sổ y | Các khóa hợp lệ `-3*y` | Giá trị new |
|---:|---:|---|---|---:|
| 0 | 0 | `[0, 0]` | `0` | 0 |
| 1 | 2 | `[0, 1]` | `0, -3` | 3 |
| 2 | 4 | `[0, 2]` | `0, -3, -6` | 6 |
| 3 | 6 | `[1, 3]` | `-3, -6, -9` | 6 |

Ở x bằng 3, nguồn y bằng 0 bị loại vì nó tương ứng lấy 3 bản sao, vượt giới hạn c bằng 2. Khóa tốt nhất còn lại là -3, nên `3*3 - 3 = 6`.

Nếu không loại hết hạn, chương trình sẽ trả 9 ở sức chứa 6, biến bài thành cho lấy nhiều hơn số lượng được phép.

## 10. C++17: ba lô hữu hạn trong O(số loại * W)

### 10.1. Dữ liệu và giới hạn

Có n loại, loại i có khối lượng `weight[i]`, lợi ích `value[i]`, số bản sao tối đa `count[i]`. Tối đa hóa tổng lợi ích với tổng khối lượng không vượt W, cho phép chọn rỗng.

Đầu vào:

```text
n W
weight[0] value[0] count[0]
...
weight[n - 1] value[n - 1] count[n - 1]
```

Giới hạn:

```text
1 <= n <= 100
0 <= W <= 200000
1 <= weight[i] <= 10^9
|value[i]| <= 10^9
0 <= count[i] <= 10^9
```

In giá trị tối ưu. Số lượng có thể rất lớn nhưng không thể lấy hơn `W / weight[i]` bản sao của một loại, nên có thể giới hạn lại số lượng khi xử lý.

### 10.2. Chương trình

```cpp
#include <algorithm>
#include <deque>
#include <iostream>
#include <utility>
#include <vector>
using namespace std;

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n, capacityLimit;
    cin >> n >> capacityLimit;
    vector<long long> old(capacityLimit + 1, 0);
    vector<long long> next(capacityLimit + 1, 0);

    for (int type = 0; type < n; ++type) {
        int weight;
        long long value, copies;
        cin >> weight >> value >> copies;

        if (weight > capacityLimit || copies == 0) continue;

        int limit = int(min(copies,
                            static_cast<long long>(capacityLimit / weight)));

        for (int r = 0; r < weight && r <= capacityLimit; ++r) {
            // Moi phan tu: (chi so y trong day phan du, khoa).
            deque<pair<int, long long>> dq;
            int x = 0;
            for (int capacity = r; capacity <= capacityLimit;
                 capacity += weight, ++x) {
                while (!dq.empty() && dq.front().first < x - limit) {
                    dq.pop_front();
                }

                long long key = old[capacity] - 1LL * x * value;
                while (!dq.empty() && dq.back().second <= key) {
                    dq.pop_back();
                }
                dq.emplace_back(x, key);

                next[capacity] = 1LL * x * value + dq.front().second;
            }
        }
        old.swap(next);
    }

    cout << old[capacityLimit] << '\n';
}
```

Mọi ô next được ghi trong một hàng được xử lý, vì các lớp phần dư phân hoạch toàn bộ dung lượng từ 0 đến W. Không cần xóa next trước mỗi loại trong đúng cách viết này.

Nếu bỏ qua loại vì khối lượng vượt W hoặc số bản sao bằng 0, old giữ nguyên là đúng: loại đó không thể cải thiện tập phương án. Không đổi hai hàng ở nhánh bỏ qua.

Mọi khóa đọc từ old, mọi kết quả ghi vào next. Không thay old tại chỗ trong vòng phần dư khi còn dùng old làm nguồn, nếu chưa có một chứng minh riêng cho cách tổ chức ấy.

### 10.3. Ví dụ

Đầu vào:

```text
2 7
2 3 2
3 4 1
```

Có thể lấy hai đồ vật của loại đầu và một của loại sau:

```text
Khối lượng = 2 + 2 + 3 = 7
Lợi ích = 3 + 3 + 4 = 10
```

Đáp án là 10. Với một loại duy nhất `(2, 3, 2)` và W bằng 6, đáp án là 6, không phải 9.

Lợi ích âm không làm công thức sai. Vì được chọn rỗng và được chọn 0 bản sao của mỗi loại, thuật toán có thể bỏ các lựa chọn lợi ích âm. Cửa sổ vẫn phải giữ t bằng 0; nếu loại trường hợp này, chương trình có thể buộc lấy một loại mà đề không bắt buộc.

### 10.4. Chứng minh và chi phí

Với một loại, công thức thử số lượng t bao phủ mọi cách dùng loại ấy. Biến đổi y bằng `x - t` là song ánh giữa số lượng hợp lệ và chỉ số nguồn trong cửa sổ, không thêm và không bỏ lựa chọn.

Deque trả đúng max khóa trên cửa sổ nhờ bất biến giá trị giảm và quy tắc loại nguồn mới hơn không kém. Cộng lại `x*v` phục hồi lợi ích ứng viên theo công thức gốc.

Giả sử old đúng cho các loại trước, mỗi ô next vì thế đúng sau loại hiện tại. Cơ sở old toàn 0 đúng vì chưa có đồ vật và được chọn rỗng. Quy nạp theo số loại cho kết quả cuối đúng.

Trong một loại, tổng số phần tử qua mọi dãy phần dư là W + 1. Mỗi phần tử được thêm và xóa deque tối đa một lần, nên thời gian hàng là `O(W + 1)`. Tổng là `O(n(W + 1))`, thường viết `O(nW)` khi W dương. Bộ nhớ hai hàng và deque là `O(W + 1)`.

Vì mọi khối lượng ít nhất 1, một phương án chứa tối đa W đồ vật. Trị tuyệt đối tổng lợi ích hữu hạn không vượt `W * 10^9`, tức `2 * 10^14`. Khóa `old[capacity] - x*value` còn có một phần tuyến tính cùng cỡ, vẫn nằm an toàn trong long long theo các giới hạn đã nêu.

## 11. Khi có trạng thái không đạt được

Hai chương trình hoàn chỉnh đều có nguồn đạt được ở mọi nơi cần dùng: bài nhảy có bước dài 1 và không có vị trí cấm; bài ba lô lưu sức chứa không vượt và cho chọn rỗng.

Nếu thêm vị trí cấm, điều kiện bắt buộc hoặc đổi sang tổng khối lượng **đúng bằng**, có thể xuất hiện trạng thái không đạt được. Khi ấy:

- Biểu diễn chúng bằng INF cho min, NEG cho max hoặc một cờ riêng.
- Không đưa các nguồn không đạt được vào deque.
- Nếu deque rỗng sau khi loại hết hạn, trạng thái hiện tại không có nguồn hợp lệ.
- Không lấy `front()` khi deque rỗng và không cộng chi phí vào một giá trị vô cùng.

### 11.1. Nhảy qua vị trí cấm

Nếu chỉ cấm đáp xuống một số vị trí nhưng cho phép nhảy qua, ở vị trí cấm không tính một trạng thái hữu hạn và không thêm nó vào deque. Những nguồn còn lại vẫn có thể giúp nhảy vượt qua đoạn cấm nếu khoảng cách cho phép.

Khi một dãy vị trí cấm quá dài làm mọi nguồn cũ hết hạn, deque có thể rỗng. Không được gán dp bằng 0 để tiếp tục; như vậy sẽ tạo một điểm xuất phát mới mà đề không cho.

### 11.2. Ba lô khối lượng đúng bằng

Nếu yêu cầu tổng khối lượng đúng W:

```text
old[0] = 0
old[w] = không đạt được với w > 0 trước khi xét loại đầu.
```

Trong các lớp phần dư, chỉ chèn y nếu old ở dung lượng ấy đạt được. Nếu không có nguồn sau khi xử lý x, next ở dung lượng hiện tại là không đạt được.

Mọi ô next vẫn phải được gán, bao gồm cả ô không đạt được, trước khi đổi hàng. Nếu chỉ bỏ qua phép gán khi deque rỗng, giá trị cũ của next từ loại trước có thể trở thành một phương án giả.

Công thức biến đổi vẫn như cũ; khác biệt nằm ở tập nguồn hợp lệ và điều kiện đầu. Không dùng nguyên cách khởi tạo toàn 0 của bài không vượt sức chứa cho bài đúng khối lượng.
## 12. Những trường hợp không áp dụng trực tiếp

### 12.1. Thứ hạng ứng viên phụ thuộc truy vấn

Xét một chuyển có chi phí bình phương:

```text
dp[i] = min (dp[j] + (i - j)^2) trên một cửa sổ.
```

Không thể so các ứng viên chỉ bằng dp[j]. Với hai nguồn:

```text
j = 1, dp[1] = 0
j = 2, dp[2] = 5
```

Khi cùng hợp lệ:

```text
i = 3:
Nguồn 1 cho 0 + 4 = 4
Nguồn 2 cho 5 + 1 = 6
=> nguồn 1 tốt hơn.

i = 5:
Nguồn 1 cho 0 + 16 = 16
Nguồn 2 cho 5 + 9 = 14
=> nguồn 2 tốt hơn.
```

Một khóa cố định là dp[j] không mô tả thứ hạng này. Dù giữ cả hai trong deque, đầu deque theo dp[j] chưa chắc là nguồn có tổng chi phí nhỏ nhất tại i.

Có thể khai triển bình phương để xem xét kỹ thuật khác, nhưng việc đó tạo các hàm phụ thuộc i với hệ số khác nhau, không còn đúng dạng min của các số cố định trong cửa sổ. Nếu dùng một cấu trúc hình học hoặc một tối ưu khác, cần những điều kiện và chứng minh riêng.

### 12.2. Ứng viên mới hết hạn sớm hơn ứng viên cũ

Quy tắc loại ở cuối dựa trên ứng viên mới không biến mất trước ứng viên cũ trong các truy vấn tương lai. Nếu mỗi ứng viên có một thời hạn riêng không theo thứ tự chỉ số, một nguồn mới có giá trị tốt hơn nhưng hết hạn rất sớm có thể không thay thế được nguồn cũ lâu dài.

Khi ấy không được loại nguồn cũ chỉ từ so sánh giá trị. Cần một cách quản lý tập ứng viên theo thời hạn và truy vấn thực sự, hoặc khai thác thêm cấu trúc khác.

### 12.3. Cần đếm mọi đường tối ưu

Với bài bước nhảy, n bằng 2, k bằng 2 và mọi chi phí bằng 0:

```text
0 -> 2
0 -> 1 -> 2
```

Có hai đường cùng chi phí tối ưu. Nếu khi thêm trạng thái 1 ta loại trạng thái 0 vì hòa giá trị, deque chỉ còn một nguồn, đủ trả giá trị 0 nhưng không còn đủ thông tin để cộng cả hai đường ở trạng thái 2.

Dùng `>` thay `>=` giữ được các nguồn bằng nhau, nhưng chỉ lấy số cách của đầu deque vẫn chưa cộng đủ mọi nguồn đạt min. Muốn đếm, phải thiết kế cách tổng hợp số cách trên nhóm giá trị tối ưu, đồng thời xóa đúng đóng góp khi từng chỉ số hết hạn.

Bài này không trình bày một thuật toán đếm mở rộng ấy. Điều cần ghi nhớ là chứng minh “một nguồn thay được nguồn khác để lấy min” chưa chứng minh “có thể bỏ số lượng lời giải đi qua nguồn ấy”.

### 12.4. Tự ý bỏ nguồn khi cần quy tắc phụ

Một nguồn hòa chi phí nhưng có ít bước hơn, một chuỗi truy vết nhỏ hơn hoặc một thuộc tính khác có thể cần được ưu tiên theo đề. Giữ chỉ số mới nhất hoặc cũ nhất không tự giải quyết những yêu cầu ấy.

Nếu quy tắc phụ có thể đưa thành khóa cố định và phép ghép bảo toàn thứ tự khóa, có thể xây lại chứng minh lấn át. Nếu không, việc dùng deque đơn điệu cần được xem xét ở mức mô hình, không chỉ sửa dấu so sánh ở `pop_back`.

## 13. So sánh với các cấu trúc khác

| Cấu trúc | Điểm phù hợp | Chi phí thường gặp cho n lần cập nhật và truy vấn |
|---|---|---|
| Deque đơn điệu | Cửa sổ tiến, khóa cố định, có lấn át theo chỉ số mới hơn | `O(n)` tổng số thao tác |
| Multiset hoặc cây có thứ tự | Thêm, xóa nguồn cụ thể và lấy min/max | Khoảng `O(n log k)` nếu giữ tối đa k phần tử |
| Heap với xóa lười | Lấy cực trị và loại nguồn hết hạn khi lên đầu | Thường `O(n log n)`, bộ nhớ có thể tới `O(n)` |
| Cây đoạn | Truy vấn đoạn linh hoạt và cập nhật các vị trí | Thường `O(n log n)` cho số thao tác tuyến tính |
| Quét lại mọi nguồn | Công thức đơn giản, dữ liệu nhỏ hoặc làm đối chiếu | `O(nk)` với cửa sổ dài k |

Các cận trong bảng giả định khóa hoặc giá trị cần lưu được tính trong thời gian hằng số và số thao tác có bậc n. Bài cụ thể có thể thêm chi phí khác.

Deque đạt tuyến tính nhờ tận dụng cấu trúc mạnh của cửa sổ và khả năng loại vĩnh viễn. Cấu trúc tổng quát hơn có thể chậm hơn về bậc nhưng đúng cho những truy vấn mà quy tắc loại ứng viên của deque không áp dụng.

Không cần cố ép mọi truy vấn min/max thành deque. Lời giải đơn giản đáp ứng giới hạn, cùng một chứng minh đúng, có thể phù hợp hơn một tối ưu dựa trên giả thiết đề không có.

## 14. Quy trình đưa một công thức về deque

### Bước 1: Viết công thức chưa tối ưu

Chốt trạng thái, cơ sở, nguồn hợp lệ và mục tiêu. Một bản `O(nk)` đúng cho dữ liệu nhỏ là nền để đối chiếu, không phải công việc thừa.

### Bước 2: Tách phần chỉ phụ thuộc đích

Tìm dạng:

```text
Phần của i + min/max của một khóa nguồn j.
```

Nếu khóa vẫn thay đổi theo i, chưa có lý do dùng deque min/max số cố định. Không bỏ một số hạng chỉ vì nó làm công thức khó xử lý.

### Bước 3: Viết hai biên cửa sổ

Nêu rõ có bao gồm hai đầu hay không. Ví dụ nguồn `[i - k, i - 1]` khác nguồn `[i - k + 1, i]` cả ở chỉ số hết hạn lẫn thời điểm chèn.

Kiểm tra các biên có tiến đơn điệu theo thứ tự tính không, và nguồn mới có sẵn trước khi đưa vào không.

### Bước 4: Chứng minh lấn át

Lấy một nguồn cũ và một nguồn mới. Nếu loại nguồn cũ, giải thích vì sao ở mọi truy vấn tương lai mà nó còn hợp lệ, nguồn thay thế cũng hợp lệ và không kém về mục tiêu cần giữ.

Đừng chỉ chứng minh nguồn mới tốt hơn ở truy vấn hiện tại. Việc xóa khỏi deque là vĩnh viễn trong cách tổ chức này.

### Bước 5: Viết thứ tự xóa, truy vấn và chèn

Xác định nguồn được phép dùng có chứa chỉ số hiện tại hay chỉ các chỉ số trước. Với nhiều hàng DP, phân biệt hàng cũ và hàng mới ngay trong tên biến hoặc chú thích.

### Bước 6: Kiểm tra rỗng, hòa và không đạt được

Deque rỗng có thể là dấu hiệu bài không có phương án hoặc do sai cận. Các nguồn hòa có thể bỏ nếu chỉ cần một giá trị và một lời giải, nhưng không tùy tiện bỏ khi cần đếm.

### Bước 7: Tính cận số và bộ nhớ thật

Xét dp, khóa biến đổi, tích như `x * value` và phép cộng cuối. Xét cả dấu vết, bảng cũ/mới và dữ liệu đầu vào, không chỉ kích thước deque.

## 15. Kiểm thử bằng một lời giải đối chiếu chậm

### 15.1. Bài bước nhảy

Với n nhỏ, tính lại mỗi dp[i] bằng vòng j qua cửa sổ. So sánh **mọi trạng thái**, không chỉ dp[n].

Nếu trạng thái đầu tiên khác là i:

1. Liệt kê các nguồn từ `max(0, i - k)` đến `i - 1`.
2. Tìm trực tiếp nguồn có dp nhỏ nhất.
3. In deque ngay sau loại hết hạn và trước khi tính i.
4. Xem nguồn tối ưu bị loại vì hết hạn, vì lấn át hay chưa từng được thêm.

Nếu nguồn bị loại do lấn át, lần ngược ứng viên nào đã loại nó và kiểm tra khóa, chỉ số cùng điều kiện hợp lệ. Một chuỗi thao tác cụ thể thường giúp phát hiện dấu sai nhanh hơn một đáp án tổng khác nhau.

Với lời giải dựng được, kiểm tra:

```text
Vị trí đầu là 0, vị trí cuối là n.
Mỗi bước tăng từ 1 đến k.
Tổng cost tại các vị trí đáp xuống bằng dp[n].
```

Đường đi tối ưu có thể không duy nhất. Không so cứng danh sách vị trí với một đường mẫu duy nhất nếu đề cho in bất kỳ lời giải tối ưu nào.

### 15.2. Bài ba lô hữu hạn

Với W và số loại nhỏ, dùng hai hàng và thử mọi t từ 0 đến `min(count, capacity / weight)` cho mỗi ô. So toàn bộ hàng sau mỗi loại với bản deque.

Nếu một lớp phần dư sai, in:

```text
r, x, capacity
Cửa sổ y hợp lệ
Khóa old[r + y*w] - y*v của từng nguồn
Deque trước khi lấy max
```

Cách đối chiếu này giúp tách lỗi biến đổi công thức, lỗi chia phần dư và lỗi loại nguồn quá số lượng.

Nên thử cả value âm, count bằng 0, W bằng 0 và loại có weight lớn hơn W. Những trường hợp ấy kiểm tra cơ sở chọn rỗng, nhánh bỏ qua và việc mọi ô hàng mới có được gán đúng hay không.

### 15.3. Giữ bản đối chiếu độc lập

Không dùng cùng một deque với một cách viết khác làm “bộ kiểm tra” duy nhất. Hai bản có thể cùng sai cận cửa sổ. Vòng lặp trực tiếp theo công thức gốc, dù chậm, là một cách kiểm tra độc lập hơn trên dữ liệu nhỏ.

Đối chiếu nhỏ không thay cho chứng minh khấu hao hoặc miền số. Chương trình có thể đúng mọi ca nhỏ nhưng vẫn tràn tổng hoặc vượt giới hạn khi n, W lớn.

## 16. Các ca biên có khả năng phân biệt lỗi

Các kết quả trong các bảng sau là giá trị đối chiếu từ công thức và dữ liệu, không phải khẳng định đã chạy thử chương trình.

### 16.1. Bước nhảy min

| n, k | Chi phí | Đáp án | Điều được kiểm tra |
|---|---|---:|---|
| 1, 1 | `[7]` | 7 | Một bước duy nhất |
| 1, 1 | `[-7]` | -7 | Chi phí âm |
| 5, 1 | `[4, 2, 7, 1, 3]` | 17 | k bằng 1 phải đi qua mọi vị trí |
| 5, 2 | `[4, 2, 7, 1, 3]` | 6 | Hai kiểu xóa ở đầu và cuối |
| 5, 5 | `[4, 2, 7, 1, 3]` | 3 | Có thể nhảy thẳng tới đích |
| 3, 3 | `[-2, -3, -1]` | -6 | Nguồn mới tốt hơn, có lợi khi ghé đủ chi phí âm |
| 4, 2 | `[100, 100, 100, 1]` | 101 | Phải bỏ nguồn 0 đã hết hạn |
| 3, 2 | `[0, 0, 0]` | 0 | Nhiều nguồn hòa giá trị |

Với hàng mọi chi phí 0, chương trình dùng `>=` có thể chọn lần lượt các vị trí gần nhất và đi nhiều bước. Điều đó vẫn đúng yêu cầu chỉ tối ưu chi phí, đồng thời cho thấy quy tắc giữ chỉ số mới không bảo đảm ít bước nhất.

Để kiểm tra kiểu tổng, dùng k bằng 1 và nhiều chi phí bằng `10^9`. Với n bằng 200000, đáp án là `200000000000000`, cần 64 bit.

### 16.2. Ba lô hữu hạn, cho phép không dùng hết sức chứa

| W | Các loại `(weight, value, count)` | Đáp án | Điều được kiểm tra |
|---:|---|---:|---|
| 0 | `(2, 3, 2)` | 0 | Chọn rỗng |
| 1 | `(2, 3, 2)` | 0 | Loại quá nặng |
| 4 | `(2, 3, 2)` | 6 | Lấy đúng số lượng cho phép |
| 6 | `(2, 3, 2)` | 6 | Không lấy bản sao thứ ba |
| 5 | `(2, 3, 2)` | 6 | Dung lượng khác phần dư, không cần lấp đầy |
| 6 | `(2, -3, 2)` | 0 | Bỏ loại lợi ích âm |
| 6 | `(2, 3, 0)` | 0 | Số lượng bằng 0 |
| 7 | `(2, 3, 2)`, `(3, 4, 1)` | 10 | Nhiều hàng và nhiều phần dư |

Với bài đúng khối lượng, W bằng 5 và chỉ có khối lượng 2 là không đạt được, khác đáp án 6 của bài không vượt sức chứa. Ca này phân biệt nghĩa trạng thái và cách khởi tạo, không chỉ kiểm tra deque.

### 16.3. Các quan hệ hữu ích để tự kiểm tra

Với bài bước nhảy, giữ nguyên chi phí:

- Tăng k không làm chi phí tối ưu tăng, vì chỉ thêm các bước nhảy được phép.
- k bằng 1 cho tổng mọi chi phí.
- Nhân mọi chi phí với cùng một số nguyên dương không làm thay đổi tập đường đi tối ưu, nếu không có tràn kiểu.

Không có quy tắc chung rằng thêm cùng một hằng số vào mọi chi phí chỉ làm đáp án tăng một hằng số cố định: các đường đi có số lần đáp xuống khác nhau, nên tổng tăng khác nhau.

Với bài ba lô hữu hạn theo sức chứa không vượt:

- Tăng W không làm lợi ích tối ưu giảm.
- Tăng số bản sao của một loại không làm lợi ích tối ưu giảm.
- Thêm một loại mới không làm kết quả giảm vì có thể lấy 0 bản sao.
- Hoán vị thứ tự các loại không làm đổi giá trị tối ưu.
- Giới hạn count xuống `min(count, W / weight)` không đổi lời giải.

Những quan hệ này kiểm tra giá trị thật, không phải phần dư mô-đun. Bài tối ưu trong các chương trình không lấy mô-đun chi phí hay lợi ích.

## 17. Khoanh vùng lỗi theo phản hồi chấm

| Triệu chứng | Nguyên nhân nên kiểm tra |
|---|---|
| Chỉ sai ở bước nhảy dài đúng k | Dùng `<= i - k` thay vì `< i - k` khi xóa hết hạn |
| Đáp án tốt hơn mọi đường hợp lệ | Dùng trạng thái hiện tại, nguồn hết hạn hoặc nguồn không đạt được |
| Chương trình đọc front của deque rỗng | Sai khởi tạo, sai điều kiện hết hạn hoặc có trường hợp bất khả thi chưa xử lý |
| Truy vết tự lặp hoặc đi lùi | Nguồn được chèn trước khi hợp lệ, hoặc parent không phải chỉ số trước |
| Max cho kết quả như min | Dấu so sánh ở loại cuối không khớp mục tiêu |
| Chỉ sai khi nguồn có giá trị bằng nhau | Quy tắc phá hòa không khớp yêu cầu phụ hoặc bài cần đếm |
| Ba lô lấy quá số bản sao | Không loại `y < x - count` hoặc đọc lại hàng hiện tại |
| Ba lô mất trường hợp không lấy loại hiện tại | Quên chèn y bằng x trước truy vấn |
| Ba lô sai khi W không chia hết cho weight | Chỉ xử lý phần dư 0 hoặc dùng lẫn deque các phần dư |
| Lợi ích âm gây kết quả vô lý | Sai nghĩa trạng thái, khóa biến đổi hoặc trạng thái không đạt được |
| Dữ liệu lớn ra số âm bất thường | Tràn ở dp, khóa hoặc tích `x * value` |
| Bộ nhớ vẫn lớn dù deque nhỏ | Còn lưu toàn bộ dp, parent hoặc nhiều hàng không cần thiết |

Với **Wrong Answer**, xác định trạng thái đầu tiên lệch bản chậm và xem deque trước truy vấn. Kiểm tra cận trước khi sửa dấu so sánh theo phỏng đoán.

Với **Time Limit Exceeded**, phân tích tổng số lần một chỉ số được chèn. Nếu nó được chèn lại nhiều lần hoặc deque được xây lại bằng cách quét cả cửa sổ cho mỗi i, cận tuyến tính không còn. Với ba lô, phải xử lý mỗi dung lượng một lần trong mỗi loại, không lặp toàn bộ W cho từng phần dư.

Với **Runtime Error**, ưu tiên kiểm tra rỗng, chỉ số có dấu/không dấu và mảng nguồn. Một phép lấy min trên cửa sổ rỗng không có giá trị hữu hạn mặc định.

Sau khi sửa, dùng lại ca gây lỗi và ca nằm ngay hai bên cận vừa thay đổi. Chẳng hạn, nếu sửa điều kiện hết hạn, thử cả bước dài k - 1, đúng k và nguồn cách k + 1, thay vì chỉ chạy lại một ví dụ tổng quát.

## 18. Bài tập tự kiểm tra

### Câu 1

Với n bằng 5, k bằng 2, chi phí `[4, 2, 7, 1, 3]`, hãy ghi mọi dp[i] và một đường đi tối ưu. Ở bước nào nguồn 0 bị loại vì hết hạn?

### Câu 2

Đang tìm min, nguồn p có chỉ số 5 và giá trị 10, nguồn r có chỉ số 8 và giá trị 7. Vì sao r có thể làm p bị loại ở những cửa sổ trượt tiến? Nếu r hết hạn trước p theo một quy tắc thời gian riêng, kết luận có còn được bảo đảm không?

### Câu 3

Tại i, cửa sổ nguồn là `[i - k, i - 1]`. Điều kiện xóa đầu phải dùng `< i - k` hay `<= i - k`? Vì sao không thêm i làm nguồn trước khi tính dp[i]?

### Câu 4

Một vòng lặp loại cuối xóa 100 phần tử tại cùng một i. Điều đó có bác bỏ thời gian tổng `O(n)` không? Hãy phân biệt chi phí một vòng và tổng chi phí.

### Câu 5

Đưa công thức sau về một khóa cố định để dùng deque min, giả sử cửa sổ nguồn hợp lệ và tiến đơn điệu:

```text
dp[i] = a[i] + min (dp[j] + 3 * (i - j)).
```

### Câu 6

Trong ba lô hữu hạn, vì sao viết `capacity = r + x*w` và `y = x - t` tạo cửa sổ `[max(0, x - c), x]`? Khóa cần giữ bằng max là gì?

### Câu 7

Một loại khối lượng 2, lợi ích 3, tối đa 2 bản sao, W bằng 6. Vì sao nguồn y bằng 0 phải hết hạn khi x bằng 3? Giá trị đúng ở sức chứa 6 là bao nhiêu?

### Câu 8

Với hai đường tối ưu cùng giá trị, có thể giữ một nguồn đại diện rồi vẫn đếm đủ mọi đường chỉ bằng số cách của nguồn ấy không? Dùng n bằng 2, k bằng 2, mọi chi phí 0 để giải thích.

## 19. Đáp án tự đối chiếu

### Câu 1

```text
dp[0..5] = [0, 4, 2, 9, 3, 6]
Đường đi: 0 -> 2 -> 4 -> 5
```

Nguồn 0 bị loại khi tính i bằng 3 vì `0 < 3 - 2`. Tổng chi phí đường đi là `2 + 1 + 3 = 6`.

### Câu 2

Nguồn r không lớn hơn về giá trị và mới hơn về chỉ số. Trong các cửa sổ tiến theo thứ tự phù hợp, khi p còn hợp lệ thì r cũng hợp lệ, nên p không thể cho một giá trị min tốt hơn r.

Nếu có thời hạn riêng khiến r hết hạn trước p, lập luận thay thế vĩnh viễn không còn được bảo đảm. Sau khi r biến mất, p có thể vẫn là một nguồn cần thiết.

### Câu 3

Dùng `< i - k` vì đầu trái được bao gồm. Nguồn đúng bằng `i - k` tạo bước nhảy dài k hợp lệ.

i chưa có giá trị DP đúng và không thuộc miền j nhỏ hơn i. Chèn nó như nguồn trước truy vấn có thể dùng giá trị chưa tính hoặc tạo bước dài 0. Cần tính và lưu parent xong rồi mới thêm i cho các trạng thái tương lai, trong mẫu tổ chức đang dùng.

### Câu 4

Không. Một vòng có thể tốn nhiều thao tác, nhưng mỗi phần tử bị xóa ấy đã được chèn một lần và sẽ không xuất hiện lại. Qua toàn bộ chương trình, tổng số thêm và xóa là `O(n)`, nên tổng thời gian tuyến tính dù chi phí từng vòng không bị chặn bởi một hằng số cố định.

### Câu 5

```text
dp[i] = a[i] + 3*i + min (dp[j] - 3*j)
```

Khóa nguồn là `dp[j] - 3*j`. Deque so sánh khóa ấy; `a[i] + 3*i` được cộng sau khi lấy min.

### Câu 6

t chạy từ 0 đến c và không làm chỉ số nguồn âm, nên `y = x - t` chạy từ `max(0, x - c)` đến x. Khóa nguồn là `old[r + y*w] - y*v`; kết quả tại đích bằng `x*v` cộng max khóa.

Nguồn y bằng x đại diện lấy 0 bản sao và phải được chèn trước khi lấy max từ hàng old.

### Câu 7

x bằng 3, y bằng 0 tương ứng `t = x - y = 3`, vượt số lượng 2. Nguồn hợp lệ phải có y ít nhất 1. Giá trị tốt nhất ở sức chứa 6 là 6, lấy hai đồ vật và không dùng hết sức chứa.

### Câu 8

Không, nếu chỉ giữ số cách của một nguồn riêng. Có hai đường `0 -> 2` và `0 -> 1 -> 2`. Loại nguồn 0 khi thêm nguồn 1 vì cùng giá trị 0 vẫn giữ đúng min nhưng bỏ một đóng góp đường đi ở trạng thái 2. Cần một cấu trúc tổng hợp số cách của mọi nguồn đạt min và xử lý hết hạn đúng, thay vì chỉ lấy một nguồn đại diện.