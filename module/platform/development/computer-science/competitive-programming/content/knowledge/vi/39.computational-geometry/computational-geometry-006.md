# Xây dựng bao lồi và xử lý điểm trùng hoặc thẳng hàng

## 1. Mục tiêu và bài toán

Cho một tập điểm trên mặt phẳng, **bao lồi** là tập lồi nhỏ nhất chứa tất cả các điểm đó. Có thể hình dung căng một sợi dây cao su quanh các điểm: khi thả ra, dây ôm lấy đường biên của bao lồi.

Trong lập trình thi đấu, khó khăn không chỉ là tìm đúng đường biên. Lời giải còn phải xác định:

- Điểm có cùng tọa độ xuất hiện nhiều lần có được in nhiều lần không?
- Một điểm nằm giữa hai đỉnh trên cùng cạnh có được đưa vào kết quả không?
- Nếu mọi điểm thẳng hàng thì đầu ra là gì?
- Đỉnh phải theo chiều nào, bắt đầu từ đâu, có lặp lại đỉnh đầu không?
- Phép tính định hướng có tràn số hoặc sai dấu không?

Bài này dùng **Andrew monotone chain**: sắp xếp điểm, rồi xây nửa dưới và nửa trên của bao lồi. Thuật toán chạy trong `O(n log n)`, phù hợp với các bài có vài trăm nghìn điểm.

### Bài toán thực hành dùng xuyên suốt

Đầu vào gồm `n` và `n` cặp tọa độ nguyên:

- `0 ≤ n ≤ 200000`;
- `|x|, |y| ≤ 10^9`;
- có thể có điểm trùng và nhiều điểm thẳng hàng.

Cần in **các đỉnh cực biên** của bao lồi: loại những điểm nằm giữa một cạnh thẳng. Mỗi tọa độ xuất hiện một lần, theo chiều ngược kim đồng hồ, bắt đầu từ điểm nhỏ nhất theo thứ tự từ điển `(x, y)`, không in lặp đỉnh đầu ở cuối.

Quy ước cho trường hợp suy biến:

- Không có điểm: kết quả rỗng.
- Chỉ có một tọa độ phân biệt: trả về điểm đó.
- Tất cả điểm thẳng hàng, có ít nhất hai tọa độ phân biệt: trả về hai đầu mút theo thứ tự từ điển.

Sau khi giải bài này, ta mở rộng hàm để giữ **mọi điểm đầu vào phân biệt nằm trên biên** nếu đề yêu cầu.

## 2. Phân biệt hình bao lồi với danh sách kết quả

Bao lồi là một đối tượng hình học; danh sách điểm dùng để biểu diễn nó phụ thuộc yêu cầu đề.

Ví dụ, với `A = (0,0)`, `B = (1,0)`, `C = (2,0)`, điểm `B` thuộc đoạn `AC`. Khi đoạn `AC` là một cạnh của bao lồi:

| Chính sách đầu ra | Xử lý B |
|---|---|
| Chỉ lấy đỉnh cực biên | Bỏ B vì hướng của cạnh không thay đổi tại B |
| Giữ mọi điểm đầu vào nằm trên biên | Giữ B giữa A và C |
| Giữ mọi bản ghi đầu vào | Cần thêm quy tắc về các bản ghi trùng tọa độ; đây là yêu cầu khác |

Hai chính sách đầu tạo ra cùng một hình bao lồi, nhưng danh sách trả về có thể khác độ dài.

Trong bài này, `keep_boundary = false` nghĩa là chỉ lấy đỉnh cực biên; `keep_boundary = true` nghĩa là giữ mọi tọa độ đầu vào nằm trên biên. Cả hai đều khử điểm trùng.

> “Giữ mọi điểm trên biên” ở đây là giữ các điểm có trong đầu vào, không phải liệt kê mọi điểm nguyên hoặc mọi điểm thực trên các cạnh.

Nếu đề yêu cầu trả về chỉ số gốc, hãy ánh xạ mỗi tọa độ tới các chỉ số của nó và đọc kỹ quy tắc chọn chỉ số. Không thể xóa trùng rồi mặc định rằng thông tin về mọi bản ghi vẫn còn.

## 3. Phép định hướng: nền tảng của thuật toán

Với ba điểm `A, B, C`, định nghĩa tích có hướng:

```text
cross(A, B, C)
    = (Bx - Ax) * (Cy - Ay)
    - (By - Ay) * (Cx - Ax)
```

Dấu của biểu thức cho biết hướng rẽ khi đi từ `A → B → C`:

- `cross > 0`: rẽ trái.
- `cross < 0`: rẽ phải.
- `cross = 0`: ba điểm thẳng hàng.

Đây là quy ước trong hệ tọa độ toán học, với trục `y` hướng lên. Nếu minh họa bằng tọa độ màn hình có trục `y` hướng xuống, hình nhìn thấy sẽ đảo chiều.

Ví dụ:

```text
cross((0,0), (2,0), (2,2)) = 4   → rẽ trái
cross((0,0), (0,2), (1,0)) = -2  → rẽ phải
cross((0,0), (1,0), (2,0)) = 0   → thẳng hàng
```

Không cần tính góc, gọi `atan2`, chia hệ số góc hay lấy căn bậc hai. Tích có hướng xử lý được cả cạnh thẳng đứng và giữ phép tính chính xác với tọa độ nguyên.

### 3.1. Chọn kiểu số từ ràng buộc

Nếu `|x|, |y| ≤ B`, mỗi hiệu tọa độ có trị tuyệt đối không quá `2B`. Một cận an toàn cho trị tuyệt đối của biểu thức trên là `8B²`. Phải xét kiểu của **biểu thức trung gian**, không chỉ kiểu biến nhận kết quả.

Trong mã GNU++17 bên dưới:

- Tọa độ dùng `long long`.
- Hiệu và tích dùng `__int128`.
- Ép kiểu trước khi trừ hoặc nhân.

```cpp
(__int128)b.x - a.x       // Trừ trong kiểu rộng.
(__int128)(b.x - a.x)     // Nếu phép trừ tràn trước, ép kiểu sau không cứu được.
```

Với giới hạn `10^9` của bài thực hành, `__int128` dư sức chứa phép tính. Đây là kiểu mở rộng được hỗ trợ trong môi trường GNU++17 thông dụng, không phải kiểu bắt buộc của mọi trình biên dịch C++17.

Không suy ra rằng `__int128` an toàn cho mọi tọa độ `long long`: nếu tọa độ được phép phủ toàn miền số nguyên 64 bit, cần phân tích lại và có thể phải dùng số nguyên đa độ chính xác.

### 3.2. Không đưa EPS vào bài tọa độ nguyên

Với tọa độ nguyên và kiểu số đủ rộng, hãy kiểm tra chính xác `cross == 0`. Không có sai số làm tròn cần “chữa” bằng EPS.

Nếu đề cho số thực, các điểm gần thẳng hàng là một bài toán độ chính xác riêng. Không chỉ thay `== 0` bằng một hằng EPS tùy ý rồi coi mọi vấn đề đã được giải quyết. Đặc biệt, không dùng bộ so sánh kiểu “gần bằng trong EPS” cho `sort`, vì nó có thể phá yêu cầu về thứ tự so sánh của thuật toán sắp xếp.

## 4. Sắp xếp rồi khử trùng

Sắp xếp các điểm tăng dần theo:

1. Tọa độ `x`.
2. Nếu `x` bằng nhau, tọa độ `y`.

Sau đó xóa các phần tử liên tiếp có cả hai tọa độ bằng nhau.

Ví dụ:

```text
Đầu vào:
(2,0), (0,0), (1,0), (0,0), (2,0)

Sau sắp xếp:
(0,0), (0,0), (1,0), (2,0), (2,0)

Sau khử trùng:
(0,0), (1,0), (2,0)
```

Bước này quan trọng vì:

- Một tọa độ không nên tự tạo cạnh có độ dài bằng không do bị lặp.
- Việc đếm số điểm phân biệt trở nên rõ ràng.
- Khi xét thẳng hàng, hai điểm phân biệt đầu tiên tạo được một hướng thực sự.
- Ghép hai nửa bao lồi không cần xử lý thêm nhiều bản sao của các đầu mút.

Không khử trùng chỉ theo `x`. Hai điểm `(0,0)` và `(0,3)` khác nhau và có thể cùng là đỉnh của bao lồi.

## 5. Xây dựng nửa dưới và nửa trên

Sau khi sắp xếp, gọi `L` là điểm đầu, `R` là điểm cuối theo thứ tự từ điển.

- **Nửa dưới**: duyệt điểm từ `L` đến `R`.
- **Nửa trên**: duyệt điểm theo thứ tự ngược lại, từ `R` về `L`.

Mỗi nửa được lưu bằng một ngăn xếp, có thể cài đặt bằng `vector`. Với điểm mới `C`, nếu ngăn xếp có ít nhất hai điểm, gọi hai điểm cuối là `A, B`. Kiểm tra hướng `A → B → C`:

1. Nếu hướng không hợp chính sách đầu ra, xóa `B`.
2. Kiểm tra lại với hai điểm cuối mới.
3. Khi không cần xóa nữa, thêm `C`.

Điều kiện xóa là điểm khác biệt cốt lõi:

| Chính sách | Xóa B khi |
|---|---|
| Chỉ đỉnh cực biên | `cross(A,B,C) <= 0` |
| Giữ mọi điểm biên | `cross(A,B,C) < 0` |

Trong cả hai chế độ, rẽ phải đều không hợp lệ. Khi thẳng hàng:

- Chế độ đỉnh cực biên loại điểm giữa.
- Chế độ giữ biên cho phép tiếp tục đi thẳng qua điểm đó.

Dùng `while`, không dùng một lệnh `if`: một điểm mới có thể làm nhiều điểm cuối cũ trở nên không còn hợp lệ.

### 5.1. Vì sao loại được điểm giữa khi cross bằng 0?

Các điểm được xét theo thứ tự từ điển. Trong một bộ ba thẳng hàng phân biệt đang được xét theo thứ tự đó, điểm giữa của thứ tự nằm trên đoạn nối hai điểm ngoài.

Vì vậy, khi chỉ cần đỉnh cực biên, thay `A → B → C` bằng `A → C` không làm thay đổi đường biên hình học. Nó chỉ loại một điểm không phải nơi đổi hướng.

Không thể áp dụng lập luận “điểm B nằm giữa” cho ba điểm lấy theo một thứ tự bất kỳ. Thứ tự duyệt là một phần thiết yếu của thuật toán.

### 5.2. Ghép hai nửa không lặp đầu mút

Nửa dưới đi từ `L` tới `R`; nửa trên đi từ `R` về `L`. Cả hai đều chứa hai đầu mút.

Sau khi xây xong:

1. Xóa điểm cuối của nửa dưới, tức `R`.
2. Xóa điểm cuối của nửa trên, tức `L`.
3. Nối nửa trên vào nửa dưới.

Khi bao lồi có diện tích dương, kết quả theo chiều ngược kim đồng hồ, bắt đầu tại `L`, không lặp lại `L` ở cuối.

Nếu đề yêu cầu một đường đi khép kín có lặp điểm đầu, chỉ thêm bản sao đó khi xuất kết quả hoặc khi duyệt cạnh. Không để một hàm trả về danh sách có lặp, còn hàm khác lại giả định không lặp.

## 6. Trường hợp tất cả điểm thẳng hàng

Đây là ca suy biến quan trọng nhất khi giữ điểm biên.

Với các điểm phân biệt đã sắp xếp:

```text
(0,0), (1,1), (2,2), (3,3)
```

Nếu chỉ dùng điều kiện xóa `cross < 0`, không điểm nào bị xóa. Nửa dưới chứa mọi điểm theo chiều thuận; nửa trên chứa mọi điểm theo chiều ngược. Bỏ hai đầu mút khi ghép vẫn khiến các điểm giữa xuất hiện hai lần.

Vì thế cần xử lý riêng trước khi xây hai nửa:

- Nếu số điểm phân biệt không quá hai: trả về trực tiếp.
- Nếu mọi điểm thẳng hàng:
  - Chế độ chỉ đỉnh cực biên: trả về điểm đầu và điểm cuối.
  - Chế độ giữ điểm biên: trả về toàn bộ dãy đã sắp xếp, mỗi tọa độ một lần.

Để kiểm tra thẳng hàng, dùng hai điểm phân biệt đầu tiên `P[0], P[1]` và xác nhận:

```text
cross(P[0], P[1], P[i]) == 0 với mọi i >= 2
```

Danh sách thẳng hàng không có chiều thuận/ngược kim đồng hồ như một đa giác có diện tích dương. Thứ tự từ điển tăng dần là quy ước rõ ràng cho trường hợp này.

Không dùng “mọi điểm có cùng x” hoặc “mọi điểm có cùng y” làm phép kiểm tra tổng quát: đường thẳng có thể xiên.

## 7. Ví dụ từng bước

Xét các điểm:

```text
(0,0), (1,0), (2,0), (2,1), (2,2),
(1,2), (0,2), (0,1), (1,1), (0,0), (2,2)
```

Hai tọa độ `(0,0)` và `(2,2)` bị lặp. Sau sắp xếp và khử trùng:

```text
(0,0), (0,1), (0,2),
(1,0), (1,1), (1,2),
(2,0), (2,1), (2,2)
```

Với chế độ chỉ đỉnh cực biên, trạng thái nửa dưới sau mỗi điểm là:

| Điểm vừa xét | Nửa dưới |
|---|---|
| (0,0) | (0,0) |
| (0,1) | (0,0), (0,1) |
| (0,2) | (0,0), (0,2) |
| (1,0) | (0,0), (1,0) |
| (1,1) | (0,0), (1,0), (1,1) |
| (1,2) | (0,0), (1,0), (1,2) |
| (2,0) | (0,0), (2,0) |
| (2,1) | (0,0), (2,0), (2,1) |
| (2,2) | (0,0), (2,0), (2,2) |

Chẳng hạn, khi thêm `(2,0)`, phải loại cả `(1,2)` lẫn `(1,0)`. Đây là một ví dụ cho việc cần vòng `while`.

Nửa trên thu được:

```text
(2,2), (0,2), (0,0)
```

Sau khi bỏ điểm cuối của mỗi nửa rồi ghép:

```text
(0,0), (2,0), (2,2), (0,2)
```

Nếu bật chế độ giữ điểm biên, kết quả là:

```text
(0,0), (1,0), (2,0), (2,1),
(2,2), (1,2), (0,2), (0,1)
```

Điểm `(1,1)` nằm trong hình vuông nên bị loại ở cả hai chế độ. Các bản sao của `(0,0)` và `(2,2)` không xuất hiện lại.

## 8. Cài đặt GNU++17 hoàn chỉnh

Chương trình sau giải bài toán thực hành ở mục 1. Hàm `convex_hull` hỗ trợ cả hai chính sách, nhưng `main` mặc định chọn chỉ đỉnh cực biên.

```cpp
#include <bits/stdc++.h>
using namespace std;

using i128 = __int128_t;

struct Point {
    long long x, y;

    bool operator<(const Point& other) const {
        if (x != other.x) return x < other.x;
        return y < other.y;
    }

    bool operator==(const Point& other) const {
        return x == other.x && y == other.y;
    }
};

i128 cross(const Point& a, const Point& b, const Point& c) {
    i128 abx = (i128)b.x - a.x;
    i128 aby = (i128)b.y - a.y;
    i128 acx = (i128)c.x - a.x;
    i128 acy = (i128)c.y - a.y;
    return abx * acy - aby * acx;
}

// Không lặp điểm đầu ở cuối.
// keep_boundary = false: chỉ các đỉnh cực biên.
// keep_boundary = true : mọi tọa độ đầu vào nằm trên biên.
vector<Point> convex_hull(vector<Point> points,
                          bool keep_boundary = false) {
    sort(points.begin(), points.end());
    points.erase(unique(points.begin(), points.end()), points.end());

    int n = (int)points.size();
    if (n <= 2) return points;

    bool all_collinear = true;
    for (int i = 2; i < n; ++i) {
        if (cross(points[0], points[1], points[i]) != 0) {
            all_collinear = false;
            break;
        }
    }

    if (all_collinear) {
        if (keep_boundary) return points;
        return {points.front(), points.back()};
    }

    auto should_pop = [keep_boundary](i128 turn) {
        return keep_boundary ? turn < 0 : turn <= 0;
    };

    vector<Point> lower, upper;
    lower.reserve(n);
    upper.reserve(n);

    for (const Point& p : points) {
        while (lower.size() >= 2 &&
               should_pop(cross(lower[lower.size() - 2],
                                lower.back(), p))) {
            lower.pop_back();
        }
        lower.push_back(p);
    }

    for (int i = n - 1; i >= 0; --i) {
        const Point& p = points[i];
        while (upper.size() >= 2 &&
               should_pop(cross(upper[upper.size() - 2],
                                upper.back(), p))) {
            upper.pop_back();
        }
        upper.push_back(p);
    }

    lower.pop_back();  // Bỏ R ở cuối nửa dưới.
    upper.pop_back();  // Bỏ L ở cuối nửa trên.
    lower.insert(lower.end(), upper.begin(), upper.end());
    return lower;
}

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n;
    if (!(cin >> n)) return 0;

    vector<Point> points(n);
    for (Point& p : points) {
        cin >> p.x >> p.y;
    }

    vector<Point> hull = convex_hull(points, false);

    cout << hull.size() << '\n';
    for (const Point& p : hull) {
        cout << p.x << ' ' << p.y << '\n';
    }
    return 0;
}
```

Để lấy mọi điểm đầu vào nằm trên biên, đổi lời gọi trong `main` thành:

```cpp
vector<Point> hull = convex_hull(points, true);
```

Không cần thay các phần còn lại, vì hàm đã xử lý riêng trường hợp thẳng hàng.

### Ví dụ vào/ra cho chế độ chỉ đỉnh cực biên

Đầu vào:

```text
11
0 0
1 0
2 0
2 1
2 2
1 2
0 2
0 1
1 1
0 0
2 2
```

Đầu ra:

```text
4
0 0
2 0
2 2
0 2
```

Nếu một hệ thống chấm yêu cầu điểm bắt đầu khác hoặc chiều kim đồng hồ, phải điều chỉnh phần chuẩn hóa đầu ra theo đúng đề. Một danh sách biểu diễn cùng hình học chưa chắc đã khớp hợp đồng đầu ra của bài.

## 9. Lập luận tính đúng đắn

### 9.1. Sắp xếp và khử trùng không thay đổi hình bao lồi

Lặp một điểm không thêm vị trí hình học mới. Sắp xếp chỉ thay thứ tự xét. Do đó cả hai thao tác không thay đổi tập lồi nhỏ nhất chứa đầu vào.

### 9.2. Mỗi lần xóa sửa đúng phần đuôi của một nửa bao lồi

Xét nửa dưới và điểm mới `C`. Hai điểm cuối hiện tại là `A, B`.

- Nếu rẽ phải, phần đuôi `A → B → C` không thể là đường biên lồi phía dưới cho tập điểm đang xét. Cần xóa `B` khỏi **nửa dưới**, rồi xét lại cạnh trước.
- Nếu thẳng hàng, giữ hoặc xóa `B` không đổi hình bao lồi. Chính sách đầu ra quyết định việc giữ nó.
- Nếu rẽ trái, phần đuôi thỏa hướng cần thiết.

Điểm bị xóa khỏi nửa dưới không nhất thiết là điểm trong của toàn bộ bao lồi: nó vẫn có thể xuất hiện ở nửa trên. Thuật toán xây hai nửa độc lập chính vì lý do này.

Theo thứ tự quét từ trái sang phải, việc thêm một điểm mới chỉ có thể làm thay đổi phần đuôi của nửa dưới đang có. Lặp thao tác xóa cho tới khi hướng hợp lệ khôi phục đường biên lồi phía dưới của các điểm đã xét. Với chế độ chỉ đỉnh, các hướng rẽ còn lại là trái nghiêm ngặt; với chế độ giữ biên, có thể có các bước đi thẳng.

### 9.3. Hai nửa ghép thành đường biên đầy đủ

Lập luận tương tự áp dụng cho lượt quét ngược để tạo nửa trên. Khi bao lồi có diện tích dương, nửa dưới và nửa trên bao quanh toàn bộ tập điểm và chỉ chung hai đầu mút. Xóa một bản sao của mỗi đầu mút cho danh sách không trùng, đi ngược kim đồng hồ.

Trong chế độ giữ biên, những điểm nằm trên các cạnh được giữ theo đúng thứ tự dọc cạnh. Trường hợp hai nửa chồng lên nhau hoàn toàn, tức tất cả điểm thẳng hàng, đã được xử lý trước. Vì vậy không có các điểm giữa bị in hai lần.

Kết hợp ba ý trên, kết quả đúng cả hình bao lồi lẫn chính sách về điểm trùng và thẳng hàng.

## 10. Phân tích thời gian và bộ nhớ

Gọi `n` là số bản ghi đầu vào và `m` là số tọa độ phân biệt.

| Công đoạn | Độ phức tạp |
|---|---|
| Sắp xếp | O(n log n) |
| Khử trùng | O(n) |
| Kiểm tra thẳng hàng | O(m) |
| Xây hai nửa | O(m) |
| Ghép và xuất h điểm | O(h) |

Vòng `while` nằm trong vòng `for` không làm thuật toán thành `O(n²)`. Trong mỗi lượt quét, mỗi điểm chỉ được thêm một lần và bị xóa nhiều nhất một lần. Tổng số lần xóa của cả lượt là tuyến tính.

Tổng thời gian là `O(n log n)`, bộ nhớ phụ của cài đặt là `O(n)`. Hàm nhận vector theo giá trị nên có một bản sao đầu vào; hai vector làm ngăn xếp cũng có thể chứa tuyến tính số điểm.

Nếu mọi điểm nằm trên một đa giác lồi, số điểm đầu ra có thể là `n`. Không được giả định bao lồi luôn nhỏ hơn đầu vào rất nhiều để đặt mảng cố định quá ngắn.

## 11. Tự tạo ca kiểm thử

Trước khi nộp, hãy chạy từng nhóm riêng và kiểm tra theo hợp đồng đầu ra, không chỉ nhìn hình.

| Nhóm | Dữ liệu gợi ý | Chỉ đỉnh cực biên | Giữ điểm biên |
|---|---|---|---|
| Rỗng | Không có điểm | Rỗng | Rỗng |
| Một tọa độ lặp | (5,-2) lặp nhiều lần | Một điểm | Một điểm |
| Hai tọa độ | (2,3), (-1,4), (2,3) | (-1,4), (2,3) | Giống bên trái |
| Ngang | (0,2), (1,2), (3,2), (1,2) | Hai đầu (0,2), (3,2) | Ba điểm theo thứ tự |
| Đứng | (4,-1), (4,0), (4,5) | Hai đầu (4,-1), (4,5) | Cả ba |
| Xiên | (-2,-2), (0,0), (3,3), (0,0) | Hai đầu (-2,-2), (3,3) | Ba điểm phân biệt |
| Có điểm trong | (0,0), (4,0), (0,4), (1,1) | Ba đỉnh tam giác | Cũng ba đỉnh |
| Có điểm giữa cạnh | Ví dụ hình vuông mục 7 | 4 điểm | 8 điểm |
| Tọa độ lớn | Bốn góc (±10^9, ±10^9) | 4 góc | 4 góc |

Các kiểm tra tính chất hữu ích cho dữ liệu nhỏ:

1. Hoán vị đầu vào không làm đổi danh sách kết quả đã chuẩn hóa.
2. Thêm bản sao của một điểm không làm đổi kết quả.
3. Thêm một điểm nằm hẳn trong bao lồi không làm đổi kết quả.
4. Thêm điểm mới nằm giữa một cạnh không đổi kết quả chế độ chỉ đỉnh, nhưng thêm một điểm ở chế độ giữ biên.
5. Với bao lồi có diện tích dương, mọi bộ ba đỉnh liên tiếp theo chu kỳ phải có `cross > 0` ở chế độ chỉ đỉnh; chế độ giữ biên cho phép `cross = 0`.
6. Với mỗi cạnh có hướng của kết quả ngược kim đồng hồ, mọi điểm đầu vào phải nằm bên trái hoặc trên đường thẳng của cạnh, tức `cross >= 0`.

Điều kiện 5 hoặc 6 đứng riêng không phải một bộ kiểm chứng đầy đủ: chẳng hạn một đa giác chứa điểm đầu vào nhưng dùng đỉnh không có trong tập không phải đầu ra hợp lệ của bài này. Cần kiểm tra thêm mọi điểm trả về thuộc đầu vào, không trùng tọa độ, đúng thứ tự và đúng chính sách giữ biên. Các ca rỗng, một điểm và đoạn thẳng cần kiểm tra theo quy ước suy biến thay vì áp đặt điều kiện của đa giác có diện tích dương.

## 12. Lỗi thường gặp và cách đọc kết quả chấm

| Dấu hiệu | Nguyên nhân nên kiểm tra trước |
|---|---|
| Wrong Answer khi mọi điểm thẳng hàng | Chưa có nhánh suy biến; giữ biên khiến điểm giữa lặp hai lần |
| Thiếu điểm nằm giữa cạnh | Dùng `<= 0` trong khi đề yêu cầu giữ điểm biên |
| Dư điểm nằm giữa cạnh | Dùng `< 0` trong khi đề chỉ yêu cầu các đỉnh cực biên |
| Sai ở cạnh thẳng đứng | So sánh chỉ theo x hoặc dùng hệ số góc |
| Sai khi có tọa độ âm/lớn | Kiểu số không đủ rộng hoặc ép kiểu sau phép tính đã tràn |
| Lặp điểm đầu/cuối | Ghép hai nửa mà chưa bỏ đầu mút trùng; xuất thêm đỉnh đầu sai quy ước |
| Runtime Error khi n nhỏ | Gọi `pop_back`, `front` hoặc truy cập phần tử trước khi xử lý n = 0, 1, 2 |
| Time Limit Exceeded | Dùng phương pháp thử mọi cặp/cạnh hoặc lặp xử lý lại điểm không cần thiết |

Nếu hệ thống chấm cho biết lỗi xuất hiện ở nhóm có điểm trùng hoặc thẳng hàng, hãy thu nhỏ ví dụ tới ba hoặc bốn tọa độ phân biệt. Một ca nhỏ thường phơi bày ngay việc nhầm dấu `<` và `<=`, rõ hơn nhiều so với một tập điểm ngẫu nhiên lớn.

### Checklist trước khi nộp

- Đã đọc đúng yêu cầu “đỉnh” hay “mọi điểm trên biên”.
- Khử trùng theo cả hai tọa độ.
- Xử lý số điểm phân biệt nhỏ và toàn bộ thẳng hàng.
- Dùng cùng một quy ước dấu cross trong cả hai nửa.
- Dùng `while` khi sửa phần đuôi.
- Đảm bảo số học trung gian không tràn theo ràng buộc đề.
- Ghép hai nửa không lặp đầu mút.
- Chuẩn hóa chiều, điểm bắt đầu và việc có lặp đỉnh đầu theo đề.

## 13. Bài tập tự luyện và tự đối chiếu

### Đề bài

1. Với các điểm `(0,0), (2,0), (4,0), (4,3), (0,3), (2,1), (0,0)`, hãy viết kết quả của cả hai chế độ theo quy ước của bài.
2. Một bạn chỉ đổi `cross <= 0` thành `cross < 0`, không thêm nhánh toàn bộ thẳng hàng. Hãy tìm đầu vào nhỏ có tọa độ phân biệt mà chương trình in một điểm hai lần.
3. Vì sao không thể chỉ xây nửa dưới rồi coi các điểm bị xóa là điểm nằm trong bao lồi?
4. Hàm trả về hai điểm khi đầu vào thẳng hàng. Nếu một đoạn mã tính “chu vi” bằng tổng khoảng cách giữa các phần tử liên tiếp theo chu kỳ, nó trả về gì? Có luôn khớp đại lượng đề hỏi không?

### Tự đối chiếu

1. Chế độ chỉ đỉnh: `(0,0), (4,0), (4,3), (0,3)`. Chế độ giữ biên: `(0,0), (2,0), (4,0), (4,3), (0,3)`. Điểm `(2,1)` nằm trong; bản sao `(0,0)` bị khử.
2. Ba điểm `(0,0), (1,0), (2,0)` đã đủ. Sau khi ghép hai nửa theo cách thông thường, điểm `(1,0)` xuất hiện ở cả chiều đi và chiều về.
3. Một điểm không thuộc đường biên phía dưới vẫn có thể là đỉnh phía trên. Ví dụ `(0,0), (1,2), (2,0)`: điểm `(1,2)` bị loại khỏi nửa dưới nhưng phải xuất hiện ở nửa trên.
4. Tổng theo chu kỳ là hai lần khoảng cách giữa hai đầu mút. Nếu đề hỏi độ dài đoạn bao lồi suy biến thì đáp án chỉ là một lần khoảng cách. Cần chọn quy ước từ đề, không mặc định mọi hàm hậu xử lý đa giác đều đúng cho trường hợp suy biến.

**Ý chính:** Sắp xếp và tích có hướng tạo nên thuật toán bao lồi ngắn gọn; hợp đồng đầu ra, khử điểm trùng và xử lý thẳng hàng mới quyết định nó có vượt qua đầy đủ các ca chấm hay không.
