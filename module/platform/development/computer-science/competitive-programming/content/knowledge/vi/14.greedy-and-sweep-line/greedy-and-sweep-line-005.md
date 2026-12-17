# Thiết kế sự kiện cho sweep line trên trục số

Khi dữ liệu trải trên một trục rất lớn, thường không cần xét từng tọa độ. Trạng thái chỉ thay đổi ở một số mốc như đầu đoạn, cuối đoạn hoặc vị trí truy vấn. Sweep line sắp các mốc đó rồi xử lý từ trái sang phải, duy trì trạng thái giữa các sự kiện.

Phần quan trọng nhất là thiết kế sự kiện theo ý nghĩa bài toán: tại mốc nào một đối tượng bắt đầu hoặc hết hiệu lực, các sự kiện cùng tọa độ được xử lý thế nào, và đáp án nằm ở chính điểm sự kiện hay trên khoảng giữa hai mốc.

Bài học tập trung vào các đoạn trên trục số, gồm độ dài hợp, mức chồng lấn lớn nhất và số đoạn phủ các điểm truy vấn.

## 1. Từ miền tọa độ lớn tới các mốc thay đổi

Cho một đoạn nửa mở `[L,R)`, với `L < R`. Đoạn đóng góp vào trạng thái từ `L` và ngừng đóng góp tại `R`.

Có thể tạo hai sự kiện:

```text
(L, +1): bắt đầu được phủ bởi đoạn này
(R, -1): kết thúc được phủ bởi đoạn này
```

Ngoài các đầu mút, không có đoạn nào tự bắt đầu hoặc kết thúc. Vì vậy số đoạn phủ một điểm là hằng trên mỗi khoảng giữa hai tọa độ sự kiện liên tiếp.

Nếu các mốc khác nhau đã sắp là:

```text
x0 < x1 < ... < xm
```

chỉ cần biết trạng thái trên `[x0,x1)`, `[x1,x2)`, …, thay vì quét mọi giá trị thực hoặc mọi số nguyên nằm giữa chúng.

Sweep line tận dụng sự thưa của **thay đổi trạng thái**, không nhất thiết sự nhỏ của tọa độ. Các tọa độ có thể âm, rất lớn hoặc cách xa nhau.

## 2. Bốn câu hỏi phải trả lời khi thiết kế sự kiện

1. **Tọa độ quét là gì?** Thời gian, vị trí trên đường, giá trị hay một trục hình học?
2. **Trạng thái hoạt động là gì?** Số đoạn đang phủ, tổng trọng số hay một tập đối tượng?
3. **Trạng thái đổi ở đâu?** Mỗi đối tượng tạo những mốc nào, với thao tác thêm hoặc bỏ gì?
4. **Đáp án được ghi khi nào?** Trước sự kiện, sau sự kiện, tại điểm hay cho khoảng vừa đi qua?

Ví dụ:

| Yêu cầu | Trạng thái | Nơi lấy đáp án |
|---|---|---|
| Độ dài hợp các đoạn | Số đoạn đang phủ | Độ rộng khoảng giữa hai mốc nếu trạng thái dương |
| Số hoạt động đồng thời lớn nhất | Số đang hoạt động | Trạng thái đúng theo luật đầu mút |
| Số đoạn chứa một điểm | Số đang hoạt động | Sau hoặc giữa các nhóm sự kiện theo hợp đồng điểm |
| Tổng trọng số phủ | Tổng trọng số đang hoạt động | Tại điểm hoặc trên khoảng tùy bài |

Một biến `active` có thể được dùng trong nhiều bài, nhưng thời điểm cập nhật và diễn giải không mặc nhiên giống nhau.

## 3. Quy ước đầu mút quyết định thứ tự cùng tọa độ

Hai đoạn `[1,3)`, `[3,5)` không chồng tại `3`: đoạn đầu đã hết hiệu lực, đoạn sau mới bắt đầu.

Hai đoạn đóng `[1,3]`, `[3,5]` cùng phủ điểm `3`, nên mức chồng tại đó là `2`.

Độ dài hợp theo trục liên tục của hai trường hợp đều bằng `4`, vì một điểm riêng có độ dài `0`. Nhưng đáp án về số đoạn tại một điểm hoặc chồng lấn lớn nhất có thể khác.

### Bảng thứ tự cho truy vấn đúng tại x

Giả sử mỗi đoạn có `L < R`, `START` là các đầu trái tại `x`, `END` là các đầu phải tại `x`, `QUERY` hỏi số đoạn chứa chính `x`:

| Loại đoạn | Thứ tự tại cùng tọa độ |
|---|---|
| `[L,R)` | `END`, `START`, `QUERY` |
| `[L,R]` | `START`, `QUERY`, `END` |
| `(L,R)` | `END`, `QUERY`, `START` |
| `(L,R]` | `QUERY`, `END`, `START` |

Bảng mô tả trạng thái ngay ở điểm truy vấn. Với đầu mút mở, trạng thái ở chính `x` và trạng thái ngay bên phải `x` có thể khác; bài lấy cực đại trên mọi điểm còn phải xét đúng những khoảng giữa sự kiện, không chỉ chép vị trí `QUERY` rồi bỏ phần còn lại.

Trong phần cài đặt chính, bài dùng thống nhất đoạn nửa mở `[L,R)` và độ dài liên tục, tránh trộn các loại đầu mút trong cùng một công thức chưa được suy ra.

## 4. Gom sự kiện cùng tọa độ để tránh trạng thái tạm giả

Với đoạn nửa mở, có thể cộng mọi thay đổi tại `x`:

```text
delta(x) = số bắt đầu tại x - số kết thúc tại x
```

Cập nhật một lần bằng tổng này cho trạng thái trên khoảng ngay bên phải `x`.

Ví dụ các đoạn `[1,3)`, `[3,5)` có hai sự kiện tại `3`:

```text
+1 từ đoạn bắt đầu
-1 từ đoạn kết thúc
```

Tổng thay đổi bằng `0`, mức phủ vẫn là `1` hai phía. Nếu xử lý `+1` trước rồi ghi max ngay, có thể thấy mức tạm `2` dù không có điểm nào được cả hai đoạn nửa mở phủ.

Có hai cách hợp lệ:

- Dùng thứ tự END trước START và chỉ quan sát trạng thái ở các thời điểm đúng.
- Gom toàn bộ thay đổi cùng tọa độ rồi quan sát trạng thái sau nhóm.

Không dùng thứ tự tùy ý của các sự kiện bằng nhau rồi để một trạng thái giữa nhóm quyết định đáp án.

### Gom delta không đủ cho mọi loại đoạn

Với đoạn đóng, chính điểm `x` có thể được cả đoạn vừa kết thúc và vừa bắt đầu phủ. Cộng net rồi chỉ xem trạng thái sau nhóm có thể bỏ mức chồng lớn ở điểm.

Khi đó cần giữ riêng số bắt đầu và kết thúc, quan sát sau START nhưng trước END cho giá trị tại điểm, rồi tiếp tục với trạng thái bên phải.

## 5. Bài toán đầy đủ: độ dài hợp và chồng lấn lớn nhất

Cho `n` đoạn nửa mở `[L,R)` với:

```text
0 ≤ n ≤ 200000
-10¹² ≤ L < R ≤ 10¹²
```

Cần in:

1. Tổng độ dài phần trục được phủ bởi ít nhất một đoạn.
2. Số đoạn phủ đồng thời lớn nhất ở một điểm.

Độ dài là độ đo theo trục liên tục, không phải số tọa độ nguyên được phủ. Hai đoạn trùng nhau vẫn là hai đối tượng riêng cho mức chồng, nhưng không làm độ dài hợp tăng gấp đôi.

Ví dụ:

```text
[1,4), [2,5), [5,7), [3,6)
```

Các khoảng trạng thái:

| Khoảng | Số đoạn phủ |
|---|---:|
| `[1,2)` | 1 |
| `[2,3)` | 2 |
| `[3,4)` | 3 |
| `[4,5)` | 2 |
| `[5,6)` | 2 |
| `[6,7)` | 1 |

Toàn hợp là `[1,7)`, độ dài `6`, mức phủ lớn nhất `3`.

Tại `5`, một đoạn kết thúc và một đoạn bắt đầu, không tạo thêm một mức phủ tạm để tính max.

## 6. Bất biến trước và sau một nhóm sự kiện

Gọi tọa độ nhóm hiện tại là `x`, mốc trước là `previous`.

**Trước xử lý nhóm ở `x`:**

```text
active là số đoạn phủ trên [previous,x)
```

Do không có sự kiện nào giữa hai mốc, trạng thái không đổi trên toàn khoảng. Vì vậy trước khi cập nhật `active`, có thể cộng:

```text
x - previous, nếu active > 0
```

vào độ dài hợp.

**Sau cộng mọi delta ở `x`:**

```text
active là số đoạn phủ tại x và trên khoảng từ x tới mốc kế tiếp,
theo quy ước [L,R)
```

Lúc này cập nhật max và đặt `previous = x`.

Thứ tự “tính phần vừa đi qua, rồi cập nhật trạng thái mới” là một phần của thuật toán. Nếu cập nhật trước rồi dùng trạng thái mới cho khoảng cũ, có thể gán độ dài cho một đoạn chưa bắt đầu hoặc bỏ độ dài của đoạn vừa kết thúc.

## 7. Cài đặt C++17

Đầu vào gồm `n`, tiếp theo là `n` cặp `L R`. Đầu ra là độ dài hợp và mức chồng lớn nhất.

```cpp
#include <algorithm>
#include <iostream>
#include <utility>
#include <vector>
using namespace std;

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n;
    cin >> n;
    vector<pair<long long, int>> events;
    events.reserve(2 * n);

    for (int i = 0; i < n; ++i) {
        long long L, R;
        cin >> L >> R;
        events.push_back({L, 1});
        events.push_back({R, -1});
    }

    if (events.empty()) {
        cout << "0 0\n";
        return 0;
    }

    sort(events.begin(), events.end());

    long long union_length = 0;
    long long previous = events.front().first;
    int active = 0;
    int maximum_overlap = 0;

    size_t index = 0;
    while (index < events.size()) {
        long long x = events[index].first;
        if (active > 0) {
            union_length += x - previous;
        }

        int delta = 0;
        while (index < events.size() && events[index].first == x) {
            delta += events[index].second;
            ++index;
        }

        active += delta;
        maximum_overlap = max(maximum_overlap, active);
        previous = x;
    }

    cout << union_length << ' ' << maximum_overlap << '\n';
}
```

Ca tự đối chiếu:

```text
4
1 4
2 5
5 7
3 6
```

Kết quả:

```text
6 3
```

Đây là ca minh họa, không phải báo cáo chương trình đã được thực thi.

Mặc dù thứ tự mặc định của `pair` xếp `-1` trước `+1` khi cùng tọa độ, tính đúng của mã không phụ thuộc quan sát trạng thái từng sự kiện riêng: mã gom cả nhóm rồi mới cập nhật. Đó là điều cần giữ khi thay cấu trúc sự kiện hoặc comparator.

## 8. Chứng minh và tài nguyên

Mỗi đoạn đóng góp `+1` đúng khi bắt đầu và `-1` đúng khi kết thúc. Sau nhóm tại `x`, số đóng góp chưa bị hủy chính là số đoạn có `L ≤ x < R`.

Giữa hai mốc liên tiếp không có đầu đoạn hoặc cuối đoạn nào, nên tập đoạn phủ không đổi. Cộng độ rộng của đúng những khoảng có `active > 0` đếm toàn bộ hợp và không đếm phần giao nhiều lần.

Mức phủ của đoạn nửa mở tại một mốc bằng trạng thái sau nhóm của mốc đó. Trên khoảng tới mốc sau, nó giữ nguyên. Vì vậy quan sát max sau mọi nhóm bao phủ mọi mức phủ có thể đạt.

Mỗi sự kiện được xử lý một lần sau sắp. Với `2n` sự kiện:

```text
Thời gian: O(n log n)
Bộ nhớ: O(n)
```

`active`, `delta` không vượt cỡ số đoạn theo các giá trị hợp lệ, phù hợp `int` với `n ≤ 200000`. Tọa độ, độ rộng và tổng độ dài dùng `long long`.

Hợp nằm trong miền từ đầu trái nhỏ nhất tới đầu phải lớn nhất, độ dài không vượt `2·10¹²` theo cận tọa độ. Khi thêm trọng số hoặc tính tích diện tích ở một bài mở rộng, phải kiểm tra cận mới; kiểu đủ cho độ dài không tự đủ cho mọi tích có liên quan.

Cuối cùng `active` phải trở về `0`, vì mỗi đoạn có một sự kiện mở và một sự kiện đóng. Đây là một kiểm tra phát triển hữu ích, nhưng không thay chứng minh rằng mỗi sự kiện được tạo đúng tọa độ.

## 9. Truy vấn số đoạn phủ một điểm

Với đoạn nửa mở, cần đếm:

```text
L ≤ point < R
```

Có thể tạo sự kiện truy vấn và quét chung. Tại cùng tọa độ, xử lý toàn bộ thay đổi của đoạn rồi trả lời truy vấn.

Mẫu Python dùng các nhóm theo tọa độ, giữ mã truy vấn để trả về thứ tự đầu vào:

```python
def coverage_at_points(intervals, points):
    changes = {}
    queries_at = {}

    for left, right in intervals:
        changes[left] = changes.get(left, 0) + 1
        changes[right] = changes.get(right, 0) - 1

    for query_id, point in enumerate(points):
        queries_at.setdefault(point, []).append(query_id)

    coordinates = sorted(set(changes) | set(queries_at))
    answers = [0] * len(points)
    active = 0

    for coordinate in coordinates:
        active += changes.get(coordinate, 0)
        for query_id in queries_at.get(coordinate, ()):
            answers[query_id] = active

    return answers
```

Tiền điều kiện là các đoạn có `left < right` và dùng cùng quy ước nửa mở. Tọa độ truy vấn không cần nằm trong bất kỳ đoạn nào; ngoài toàn bộ dữ liệu, trạng thái đúng bằng `0`.

Với các đoạn `[1,3)`, `[3,5)` và các điểm `0,1,3,5`, kết quả là:

```text
0,1,1,0
```

Thêm tọa độ truy vấn vào lịch quét không làm thay trạng thái. Nó chỉ tạo nơi quan sát; cùng một tọa độ có nhiều truy vấn phải nhận cùng kết quả.

### Một đối chiếu bằng tìm kiếm nhị phân

Với nhiều điểm và dữ liệu đoạn tĩnh, cũng có:

```text
Số phủ point
    = số đầu trái ≤ point - số đầu phải ≤ point
```

Hai số đếm bên phải là hai đại lượng riêng, dấu trừ là phép trừ số lượng, không phải trừ tọa độ. Có thể sắp danh sách đầu trái, đầu phải rồi dùng tìm biên để trả mỗi truy vấn.

Công thức dựa trên luật nửa mở: mọi đoạn kết thúc đúng tại điểm đã bị loại. Với đoạn đóng, số đầu phải cần loại là những đầu **nhỏ hơn** điểm, nên phép tìm biên đổi. Đây là một cách kiểm tra chéo tốt cho luật cùng tọa độ.

## 10. Nếu các đoạn đóng cả hai đầu

Với `[L,R]`, có thể giữ riêng:

```text
starts[x] = số đoạn bắt đầu tại x
ends[x] = số đoạn kết thúc tại x
```

Tại một mốc `x`, từ trạng thái của khoảng bên trái:

1. Thêm `starts[x]`.
2. Quan sát số phủ ngay tại `x`, trả các truy vấn điểm hoặc cập nhật max.
3. Bỏ `ends[x]` để có trạng thái ngay bên phải.

Với `[1,3]`, `[3,5]`, mức phủ tại `3` là `2`, còn hai phía lân cận chỉ có `1`.

Nếu chỉ gom `starts[x] - ends[x]` rồi quan sát, bạn sẽ thấy mức `1` và có thể bỏ điểm cực đại `2`. Net delta đủ cho trạng thái sau toàn nhóm, nhưng không giữ mọi trạng thái có ý nghĩa **bên trong** nhóm khi các sự kiện có luật đầu mút khác nhau.

### Đoạn suy biến [x,x]

Nếu đề cho phép đoạn đóng độ dài `0`, nó vẫn phủ một điểm và có thể ảnh hưởng số chồng tại điểm. Với cách thêm–quan sát–bỏ, nó được xử lý theo ý nghĩa đó.

Ngược lại `[x,x)` là tập rỗng. Nếu có trong miền đầu vào, có thể bỏ khỏi bài phủ đoạn; không để thứ tự sự kiện tạm làm một đoạn rỗng tạo mức hoạt động giả.

Chương trình chính đã yêu cầu `L < R`, nên không cần tự xử lý các trường hợp suy biến này khi đánh giá nó trong miền đã nêu.

## 11. Độ dài liên tục khác số điểm nguyên

Với đoạn đóng `[2,4]`:

```text
Độ dài liên tục = 4 - 2 = 2
Số điểm nguyên  = 4 - 2 + 1 = 3
```

Cùng ký hiệu đoạn nhưng hai đại lượng cần công thức khác nhau.

Nếu bài đếm các vị trí nguyên được phủ bởi đoạn đóng, có thể chuyển sang các ô đơn vị bằng sự kiện tại:

```text
L: +1
R + 1: -1
```

và cộng độ rộng các khoảng theo mô hình nguyên tương ứng. Phải kiểm tra `R + 1` biểu diễn được bằng kiểu số.

Đây là phép chuyển đổi riêng dựa trên lưới số nguyên. Không áp `R + 1` để đổi đoạn đóng liên tục thành đoạn nửa mở rồi tính độ dài: như vậy bạn đã kéo dài đoạn thêm `1` đơn vị.

Trước khi viết sự kiện, ghi rõ đầu ra là độ dài, số ô nguyên, số điểm chứa hay thời gian. Một sai lầm về đơn vị có thể tạo kết quả hợp lý trên vài ví dụ nhưng sai ở mọi đầu mút.

## 12. Nén tọa độ: giữ khoảng cách gốc khi tính độ dài

Quét các mốc đã sắp thực chất đã tránh lưu toàn miền. Có thể coi mỗi tọa độ phân biệt là một hạng, nhưng các khoảng giữa hạng cần giữ độ rộng thật.

Ví dụ:

```text
coordinates = [1,2,100]
```

Có hai khoảng liên tiếp, độ rộng lần lượt là `1` và `98`. Không thể tính hợp bằng số khoảng được phủ rồi coi mỗi khoảng có độ dài `1`.

Nếu dùng mảng hiệu theo hạng:

1. Ánh xạ đầu mút sang hạng.
2. Cộng dồn mức phủ giữa các hạng.
3. Khi khoảng hạng `i` được phủ, cộng `coordinates[i + 1] - coordinates[i]`.

Nén giữ thứ tự và sự bằng nhau của tọa độ, không giữ khoảng cách. Các bài chỉ đếm số mốc có thể không cần độ rộng, nhưng bài độ dài luôn phải nối lại với tọa độ gốc.

Một trục rất lớn không tự buộc dùng mảng theo mọi đơn vị của trục. Danh sách sự kiện và các khoảng giữa chúng thường chỉ có số lượng theo `n`.

## 13. Mở rộng trạng thái có trọng số

Nếu mỗi đoạn có trọng số `weight`, có thể tạo:

```text
(L, +weight)
(R, -weight)
```

Trạng thái quét là tổng trọng số phủ, không còn là số đoạn.

Cần phân biệt:

- Độ dài phần có ít nhất một đoạn phủ.
- Độ dài phần có tổng trọng số dương.
- Tổng tích phân của trọng số phủ theo trục.
- Tổng trọng số lớn nhất tại một điểm.

Nếu mọi trọng số dương, điều kiện tổng trọng số dương tương đương có ít nhất một đoạn. Nếu có trọng số âm, các đoạn có thể triệt tiêu; tổng bằng `0` không có nghĩa không có đoạn nào.

Muốn tính độ dài hợp trong trường hợp có trọng số bất kỳ, vẫn cần số đoạn phủ hoặc một thông tin phù hợp khác, không dùng một tổng có dấu thay cho số lượng mà không chứng minh tương đương.

Nếu tích lũy diện tích dạng:

```text
active_weight · (x - previous)
```

kiểm tra kiểu số cho cả phép nhân và tổng. Từng tọa độ cùng trọng số vừa kiểu không tự bảo đảm tích của chúng vừa cùng kiểu.

Các bài lấy max tổng trọng số còn cần quy định miền quan sát: trên toàn trục, ngoài mọi đoạn có giá trị `0`; trên một đoạn giới hạn, không được tự thêm vùng ngoài có giá trị `0` để đổi một cực đại âm thành `0`.

## 14. Độ dài phủ đúng k lần và miền nền

Với số đoạn phủ `active`, có thể cộng độ rộng khoảng vừa đi qua nếu:

```text
active == k
```

để lấy độ dài được phủ đúng `k` lần trong miền đang xét. Với `k ≥ 1`, chỉ cần các khoảng giữa mốc đầu và cuối vì ngoài đó không có độ phủ dương.

Với `k = 0`, ngoài mọi đoạn còn hai phần trục kéo dài vô hạn. Nếu hỏi trên toàn trục số thực, độ dài không phủ không phải một số hữu hạn có thể tính chỉ giữa các sự kiện.

Cần một miền nền hữu hạn như `[A,B)`, rồi thêm hai biên này vào lịch quét hoặc chặn mọi đóng góp theo giao với miền đó. Nếu không, một mã chỉ cộng khoảng không phủ giữa mốc đầu và cuối đang giải một câu hỏi hẹp hơn.

Điều này cho thấy trạng thái sự kiện chưa đủ để xác định đáp án nếu miền quan sát chưa rõ.

## 15. Kiểm thử theo sự kiện và luật biên

Một bộ oracle cho các tọa độ nguyên nhỏ có thể xét trực tiếp số đoạn chứa từng điểm để kiểm tra truy vấn. Với độ dài liên tục và đầu mút nguyên, có thể duyệt các ô đơn vị `[x,x + 1)` trong miền nhỏ và kiểm tra mức phủ của chúng.

Không dùng đếm điểm nguyên làm oracle độ dài mà quên sự khác nhau ở đầu mút.

Những ca nên có:

| Ca | Điều cần kiểm tra |
|---|---|
| Không có đoạn | Nhánh rỗng, không đọc sự kiện đầu |
| Một đoạn | Độ rộng thật và hai sự kiện |
| Hai đoạn rời nhau | Không cộng khe hở |
| Hai đoạn lồng nhau | Không cộng phần giao hai lần |
| Nhiều đoạn trùng nhau | Hợp không đổi nhưng mức chồng tăng |
| Chỉ chạm đầu mút | Luật đóng/mở và thứ tự cùng tọa độ |
| Nhiều START/END tại một điểm | Gom nhóm và trạng thái tạm |
| Tọa độ âm, cách xa | Sentinel và không nhầm hạng với độ dài |
| Truy vấn đúng đầu trái, đầu phải | Dấu so sánh theo hợp đồng |
| Nhiều truy vấn cùng điểm | Lưu thứ tự và kết quả nhất quán |

Các kết quả cấu trúc:

```text
[1,4), [2,3)       → độ dài hợp 3, mức chồng 2
[1,3), [3,5)       → độ dài hợp 4, mức chồng 1
[1,3], [3,5]       → độ dài liên tục 4, mức chồng tại điểm 2
[-10,-3)           → độ dài 7, mức chồng 1
```

Ca thứ ba dùng hợp đồng đoạn đóng riêng, không phải dữ liệu để yêu cầu chương trình nửa mở trả cùng mức chồng.

Khi có bất đồng, ghi tọa độ nhóm sai đầu tiên, trạng thái trước nhóm, số START, số END và thời điểm lấy đáp án. Điều này thường làm lỗi thứ tự rõ hơn một danh sách đầu ra cuối cùng.

## 16. Khoanh vùng từ kết quả chấm

Nếu Wrong Answer, ưu tiên:

- Đang tính độ dài hay số tọa độ nguyên?
- Đầu mút đóng, mở hay nửa mở?
- Đang quan sát trạng thái tại điểm hay trên khoảng sau điểm?
- Có ghi max ở giữa một nhóm sự kiện mà trạng thái tạm không có ý nghĩa không?
- Có cộng độ dài khoảng cũ bằng trạng thái mới không?
- Có dùng hạng nén thay độ rộng tọa độ gốc không?
- Có quên lưu mã truy vấn để trả đúng thứ tự không?

Nếu Runtime Error, kiểm tra sự kiện rỗng, chỉ số nhóm cuối, và mọi phép cộng `R + 1` nếu mô hình nguyên sử dụng nó. Nếu Time Limit Exceeded hoặc Memory Limit Exceeded, xem có đang quét hoặc cấp mảng theo chiều dài trục trong khi chỉ cần `O(n)` sự kiện không.

Với trọng số, kiểm tra cả sự triệt tiêu và kiểu của tích độ rộng. Không giải quyết một lỗi mô hình bằng cách đổi thứ tự comparator ngẫu nhiên cho đến khi ví dụ đúng.

## 17. Bài tập tự luyện

### Bài 1 — Tạo sự kiện

Với `[2,6)`, `[4,8)`, hãy tạo mọi sự kiện, viết trạng thái trên các khoảng giữa mốc và tính độ dài hợp, mức chồng lớn nhất.

### Bài 2 — Cùng tọa độ

Vì sao xử lý START rồi cập nhật max trước END làm sai mức chồng của `[1,3)`, `[3,5)`? Gom cả nhóm sửa được điều gì?

### Bài 3 — Luật đoạn đóng

Với `[1,3]`, `[3,5]`, vì sao chỉ lấy net delta tại `3` rồi xem trạng thái sau nhóm bỏ lỡ đáp án điểm? Thứ tự đúng cho truy vấn tại `3` là gì?

### Bài 4 — Khoảng trước sự kiện

Đang có `active = 1` trên `[2,5)`, tại `5` đoạn cuối kết thúc. Nếu giảm `active` về `0` trước rồi mới dùng nó để tính độ dài `5 - 2`, bạn bỏ mất phần nào?

### Bài 5 — Nén tọa độ

Với các mốc `1,2,100`, hai khoảng liên tiếp có độ rộng bao nhiêu? Vì sao chỉ đếm số khoảng được phủ không đủ để trả độ dài?

### Bài 6 — Miền nguyên

Đoạn đóng `[2,4]` có độ dài liên tục bao nhiêu, có bao nhiêu điểm nguyên? Phép tạo dấu kết thúc tại `5` đang giải theo mô hình nào?

### Bài 7 — Trọng số âm

Hai đoạn cùng phủ một vùng với trọng số `5` và `-5`. Tổng trọng số là `0`. Có thể dùng nó để kết luận vùng không có đoạn nào phủ không?

### Bài 8 — Phủ đúng 0 lần

Tại sao độ dài không được phủ trên toàn trục không thể được suy ra bằng cách chỉ cộng các khe hở giữa mốc đầu và cuối? Cần bổ sung điều gì để câu hỏi có miền hữu hạn?

## 18. Gợi ý tự đối chiếu

**Bài 1.** Sự kiện tại `2:+1`, `4:+1`, `6:-1`, `8:-1`. Mức phủ lần lượt `1`, `2`, `1` trên `[2,4)`, `[4,6)`, `[6,8)`. Hợp dài `6`, chồng lớn nhất `2`.

**Bài 2.** Trạng thái tạm `2` tính đồng thời đoạn đã kết thúc và đoạn mới bắt đầu, dù quy ước nửa mở không có điểm chung. Gom delta tạo đúng trạng thái sau toàn bộ thay đổi tại mốc và tránh quan sát một trạng thái giả.

**Bài 3.** Cả đoạn cũ và mới đều chứa `3`. Cần START, quan sát QUERY hoặc max tại điểm, rồi END. Net delta chỉ giữ trạng thái bên phải, không giữ đỉnh chồng riêng tại điểm.

**Bài 4.** Khoảng `[2,5)` dài `3` vẫn được phủ trước sự kiện kết thúc. Phải cộng bằng trạng thái cũ rồi mới đổi trạng thái cho phần bên phải.

**Bài 5.** Độ rộng `1` và `98`. Nén giữ thứ tự, không biến mọi khoảng cách thành một đơn vị.

**Bài 6.** Độ dài là `2`, số điểm nguyên là `3`. Dấu kết thúc `R + 1 = 5` phù hợp chuyển đổi đếm vị trí nguyên sang các ô đơn vị, không phải độ dài liên tục nguyên bản.

**Bài 7.** Không. Có hai đoạn phủ nhưng tổng đóng góp triệt tiêu. Muốn biết có phủ phải giữ số lượng hoặc thông tin tương đương phù hợp mục tiêu.

**Bài 8.** Ngoài hai mốc cực trị còn vùng không phủ kéo dài vô hạn. Cần quy định một miền nền hữu hạn như `[A,B)` rồi tính phần không phủ trong miền đó.

## 19. Danh sách tự kiểm tra trước khi nộp

1. Tọa độ quét và đơn vị đáp án đã được xác định rõ chưa?
2. Mỗi đối tượng tạo đúng các sự kiện bắt đầu, kết thúc theo luật đầu mút không?
3. Trạng thái trước và sau nhóm cùng tọa độ có ý nghĩa chính xác không?
4. Truy vấn tại điểm được đặt đúng giữa START và END theo hợp đồng không?
5. Độ dài khoảng vừa đi qua có dùng trạng thái trước cập nhật không?
6. Có gom hoặc sắp sự kiện để tránh các trạng thái tạm không có ý nghĩa không?
7. Nếu nén, có dùng khoảng cách tọa độ gốc khi tính độ dài không?
8. Trọng số, miền nền và trạng thái không phủ có được xử lý đúng mục tiêu không?
9. Kiểu số chứa được tọa độ, hiệu, số lượng và các tích cần thiết không?
10. Đã thử chạm biên, trùng mốc, đoạn lồng, trục âm và truy vấn đúng đầu mút chưa?

Thiết kế sự kiện tốt biến bài toán trên một trục lớn thành một chuỗi thay đổi có thể kiểm soát. Khi quy ước đầu mút, nhóm cùng tọa độ và thời điểm quan sát rõ ràng, sweep line vừa tránh duyệt miền quá lớn vừa giữ đúng ý nghĩa của trạng thái tại mọi phần của trục.