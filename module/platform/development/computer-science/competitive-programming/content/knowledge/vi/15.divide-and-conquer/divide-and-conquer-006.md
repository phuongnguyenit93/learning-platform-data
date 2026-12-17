# Làm quen với CDQ divide and conquer và xử lý quan hệ nhiều chiều

Một bài có thể yêu cầu một đối tượng vừa xuất hiện trước đối tượng khác, vừa không lớn hơn theo hai tọa độ. Sắp theo một khóa chỉ giải được một phần; nếu bỏ thứ tự thời gian để quét theo tọa độ, truy vấn có thể nhận nhầm dữ liệu của tương lai.

CDQ divide and conquer là một cách tổ chức xử lý ngoại tuyến: chia theo một chiều thứ tự, chỉ tính đóng góp từ nửa trái sang nửa phải trong bước kết hợp, rồi dùng quét và một cấu trúc như Fenwick cho các chiều còn lại. Cách nhìn hữu ích là xác định mỗi quan hệ hợp lệ được xử lý đúng một lần ở đâu.

Bài học dùng một bài thêm điểm và hỏi tổng theo hai ngưỡng làm ví dụ hoàn chỉnh. Sau đó liên hệ với đếm quan hệ ba chiều tĩnh và chỉ ra vì sao thứ tự gọi của bài cộng đóng góp không thể áp máy móc sang quy hoạch động.

## 1. Kiến thức cần có và phạm vi

Bạn nên đã hiểu:

- Chia một miền chỉ số thành hai nửa và gộp theo thứ tự giá trị.
- Sắp xếp, nén tọa độ và xử lý các giá trị bằng nhau.
- Fenwick hỗ trợ cộng một điểm và hỏi tổng tiền tố.
- Tính ngoại tuyến: toàn bộ thao tác được biết trước, nhưng đáp án vẫn phải đúng với thời điểm được hỏi.

CDQ không phải một cấu trúc luôn thay thế cây hai chiều hoặc một phép quét. Nó là cách phân rã các đóng góp có thứ tự. Một mô hình phổ biến dùng thời gian làm chiều chia, một tọa độ để quét và tọa độ còn lại để truy vấn Fenwick. [Tổng quan và ứng dụng CDQ trong truy vấn nhiều chiều](https://www.timothywang.ca/OI-wiki/misc/cdq-divide/).

Với chỉ một tập điểm tĩnh và một số truy vấn hai chiều không có thời gian, sắp một chiều rồi quét với Fenwick có thể đã đủ. Thêm CDQ chỉ có ý nghĩa khi nó đang xử lý một ràng buộc thứ tự còn lại.

## 2. Bài toán minh họa: thêm điểm, hỏi góc phần tư

Ban đầu chưa có điểm nào. Có `q` thao tác theo thứ tự nhập:

```text
1 x y weight: thêm một điểm tại (x,y), đóng góp weight
2 X Y:        hỏi tổng weight của các điểm đã thêm có x ≤ X và y ≤ Y
```

Giới hạn:

```text
0 ≤ q ≤ 200000
|x|, |y|, |X|, |Y| ≤ 10⁹
|weight| ≤ 10⁹
```

Mỗi lần thêm là một đóng góp riêng. Thêm hai điểm cùng tọa độ làm tổng cộng cả hai trọng số, không phải gán đè. Trọng số có thể âm, không hoặc dương.

Một truy vấn chỉ được nhận các lần thêm **trước nó**, không nhận thao tác tương lai. Đầu ra là một tổng cho mỗi truy vấn, theo thứ tự truy vấn ban đầu.

### Ca tự đối chiếu

```text
7
1 2 3 5
2 2 3
1 1 4 7
2 2 3
2 2 4
1 2 3 -2
2 2 3
```

Các kết quả:

```text
5
5
12
3
```

Điểm `(1,4)` không thuộc truy vấn `Y = 3`. Lần thêm `-2` ở tọa độ đã có làm tổng tại vùng tương ứng giảm `2`, không xóa điểm trọng số `5` trước đó.

Đây là dữ liệu minh họa để tự chạy, không phải báo cáo đã thực thi hay chấm trực tuyến.

## 3. Một đóng góp có ba điều kiện

Một lần thêm `u` đóng góp vào một truy vấn `v` khi:

```text
time(u) < time(v)
x(u) ≤ X(v)
y(u) ≤ Y(v)
```

Thời gian ở đây là số thứ tự thao tác. Mỗi thao tác có vị trí riêng, nên không có hai thao tác cùng chỉ số thời gian.

Ba chiều được xử lý theo ba cơ chế:

| Điều kiện | Cơ chế |
|---|---|
| Thêm trước truy vấn | Chia theo miền thao tác gốc |
| `x ≤ X` | Quét tăng theo x trong bước chéo |
| `y ≤ Y` | Tổng tiền tố Fenwick trên hạng y |

Không sắp toàn bộ thao tác theo `x` ngay từ đầu rồi mới chia: điều đó làm một điểm tương lai có thể nằm trước truy vấn theo thứ tự mới, phá điều kiện thời gian.

Toàn bộ lịch được đọc trước để có thể nén tọa độ và thay thứ tự xử lý bên trong, nhưng mỗi đóng góp vẫn được kiểm soát theo thời điểm gốc.

## 4. Chia theo thời gian và giao trách nhiệm cho một nút

Xét miền thao tác `[left,right)`, chia tại `middle`.

Mọi cặp thêm–truy vấn hợp lệ về thời gian nằm trong một trong ba nhóm:

1. Cả hai thao tác ở trái.
2. Cả hai ở phải.
3. Lần thêm ở trái, truy vấn ở phải.

Hai lời gọi con xử lý hai nhóm đầu. Bước kết hợp chỉ tính nhóm thứ ba.

Không cho cập nhật ở phải đóng góp vào truy vấn ở trái, dù tọa độ thỏa, vì đó là dữ liệu tương lai.

Với một cặp thời gian `u < v`, có đúng một nút trên cây chia nơi hai thao tác lần đầu thuộc hai con khác nhau. Cặp được tính chéo tại nút đó, không ở các mức khác.

Đây là cơ sở không đếm lặp. Các lần thêm có trọng số cố định từ đầu, nên có thể cộng đóng góp riêng của mỗi cặp vào đáp án truy vấn mà không cần biết đáp án các truy vấn khác.

## 5. Hợp đồng trả về phải gồm thứ tự x

Hàm CDQ của ví dụ thực hiện:

```text
Giải trái
Giải phải
Tính đóng góp thêm-trái tới truy vấn-phải
Trộn hai nửa theo x
```

Khi trả về:

- Mọi đóng góp có cả hai thao tác trong miền đã được cộng đúng.
- Các sự kiện của miền được sắp tăng theo `x` để cha quét tuyến tính.
- Fenwick dùng tạm đã được khôi phục về trạng thái trước khi bước chéo bắt đầu.

Mặc dù mỗi nửa đã sắp theo `x`, các sự kiện vẫn thuộc đúng **tập thao tác thời gian** của nửa đó. Không có phần tử nào chuyển qua ranh giới trái–phải trước khi phần đóng góp chéo tại nút đã xong.

Khi cha gộp xong, nó không gọi lại đệ quy trên miền đó như thể mảng vẫn ở thứ tự thời gian. Việc sắp trả về chỉ phục vụ bước kết hợp của tổ tiên.

## 6. Quét x và dùng Fenwick cho y

Sau khi hai con đã sắp theo `x`, xét các sự kiện phải theo thứ tự tăng `x`.

Giữ một con trỏ ở đầu trái. Trước khi xử lý một sự kiện phải có ngưỡng `X`, đi qua mọi sự kiện trái có `x ≤ X`:

- Nếu đó là lần thêm, cộng trọng số vào Fenwick tại hạng `y`.
- Nếu đó là truy vấn trái, bỏ qua: truy vấn không phải nguồn đóng góp.

Khi sự kiện phải là một truy vấn, hỏi tổng Fenwick tới hạng `Y`. Cây đang chứa đúng các lần thêm ở trái có `x ≤ X`; tổng tiền tố lọc thêm `y ≤ Y`.

Sự kiện phải là một lần thêm không tự đưa nó vào cây trong bước này. Nó chỉ có thể làm nguồn ở một bước chéo khác mà thời gian và phía chia cho phép.

### Dấu bằng ở x

Cần thêm mọi cập nhật trái có `x == X` trước khi trả lời truy vấn phải, vì bài dùng `≤`. Nếu đổi vòng quét thành `<`, mất các điểm nằm đúng biên.

### Dấu bằng ở y

Tổng Fenwick tới hạng của `Y`, có tính hạng đó, thực hiện `y ≤ Y`. Nếu bài đổi thành `y < Y`, cần một biên tiền tố khác, chẳng hạn đếm các tọa độ thật sự nhỏ hơn `Y` bằng tìm biên thích hợp.

Một thay đổi dấu ở một chiều không được sửa bằng một comparator mơ hồ. Viết riêng ý nghĩa của mỗi biên giúp kiểm tra chính xác.

## 7. Nén y và giữ chỉ số truy vấn

Có thể nén mọi `y` của cả cập nhật lẫn truy vấn:

1. Thu thập các giá trị `y`.
2. Sắp, bỏ trùng danh sách tọa độ.
3. Gán hạng một gốc cho từng sự kiện.

Nén giữ thứ tự và sự bằng nhau, nên tổng Fenwick tới hạng truy vấn vẫn chọn đúng các cập nhật có `y ≤ Y`. Không dùng tọa độ âm hoặc tới `10⁹` làm chỉ số trực tiếp của một mảng cỡ `q`.

Có thể chỉ nén tọa độ cập nhật rồi dùng `upper_bound` để lấy số tọa độ không lớn hơn `Y` cho truy vấn. Đó là một thiết kế khác cũng hợp lệ; mã chính nén cả hai để mọi sự kiện có một hạng thống nhất.

Mỗi truy vấn nhận một `query_id` theo thứ tự xuất hiện. Sau khi các sự kiện bị trộn theo x, đáp án vẫn được cộng vào `answer[query_id]`. Không in theo thứ tự mảng sự kiện cuối đã sắp, vì đó không còn là thứ tự yêu cầu ban đầu.

## 8. Rollback: hoàn tác đúng những gì vừa thêm

Fenwick là vùng dùng tạm giữa nhiều bước CDQ. Nếu giữ dữ liệu chéo của một nút sang nút khác, một truy vấn có thể nhận đóng góp không thuộc nhóm trách nhiệm của nó hoặc bị cộng trùng.

Trong bài cộng tổng, mỗi cập nhật có phép nghịch đảo:

```text
đã add(y, weight)
→ hoàn tác bằng add(y, -weight)
```

Chỉ hoàn tác các cập nhật trái thật sự đã đưa vào cây trong bước chéo. Nếu một số sự kiện trái có x quá lớn chưa được quét qua, không trừ chúng như thể đã thêm.

Một cách cài đặt là nhớ con trỏ trái đã đi đến đâu, rồi duyệt lại phần `[left,inserted_end)` và trừ các sự kiện cập nhật trong đó trước khi trộn thay đổi vị trí.

### Vì sao không xóa toàn cây ở mọi nút?

Nếu Fenwick có cỡ `q` và ở mỗi trong `O(q)` nút lại xóa toàn bộ `q` ô, tổng riêng reset có thể thành `O(q²)`.

Hoàn tác theo những cập nhật của nút giữ chi phí theo độ dài miền nút, nhân chi phí Fenwick. Một lần khởi tạo toàn cây ở đầu là khác với khởi tạo toàn miền ở từng nút.

Với phép max hoặc một cấu trúc không có phép trừ nghịch đảo tương ứng, không được hoàn tác bằng “cộng số âm” như tổng. Cần một cơ chế phục hồi phù hợp, chẳng hạn theo ô đã chạm hoặc lưu trạng thái cũ, và chứng minh nó giữ đúng điều kiện của bài đó.

## 9. Cài đặt C++17 hoàn chỉnh

Mã sau dùng một đối tượng cho một lần xử lý toàn chuỗi thao tác theo đúng đặc tả phần đầu.

```cpp
#include <algorithm>
#include <iostream>
#include <utility>
#include <vector>
using namespace std;

struct Event {
    int kind;
    long long x;
    long long raw_y;
    long long weight;
    int y_rank;
    int query_id;
};

class Fenwick {
private:
    int n;
    vector<long long> tree;

public:
    explicit Fenwick(int size) : n(size), tree(size + 1, 0) {}

    void add(int position, long long delta) {
        for (int i = position; i <= n; i += i & -i) {
            tree[i] += delta;
        }
    }

    long long prefix_sum(int position) const {
        long long result = 0;
        for (int i = position; i > 0; i -= i & -i) {
            result += tree[i];
        }
        return result;
    }
};

class CDQProcessor {
private:
    vector<Event> events;
    vector<Event> buffer;
    Fenwick bit;
    vector<long long> answers;

    void solve(int left, int right) {
        if (right - left <= 1) return;

        int middle = left + (right - left) / 2;
        solve(left, middle);
        solve(middle, right);

        int inserted_end = left;
        for (int j = middle; j < right; ++j) {
            while (inserted_end < middle
                   && events[inserted_end].x <= events[j].x) {
                const Event& source = events[inserted_end];
                if (source.kind == 1) {
                    bit.add(source.y_rank, source.weight);
                }
                ++inserted_end;
            }
            if (events[j].kind == 2) {
                answers[events[j].query_id]
                    += bit.prefix_sum(events[j].y_rank);
            }
        }

        for (int i = left; i < inserted_end; ++i) {
            if (events[i].kind == 1) {
                bit.add(events[i].y_rank, -events[i].weight);
            }
        }

        int i = left;
        int j = middle;
        int out = left;
        while (i < middle && j < right) {
            if (events[i].x <= events[j].x) {
                buffer[out++] = events[i++];
            } else {
                buffer[out++] = events[j++];
            }
        }
        while (i < middle) buffer[out++] = events[i++];
        while (j < right) buffer[out++] = events[j++];
        for (int position = left; position < right; ++position) {
            events[position] = buffer[position];
        }
    }

public:
    CDQProcessor(vector<Event> input, int y_count, int query_count)
        : events(std::move(input)),
          buffer(events.size()),
          bit(y_count), answers(query_count, 0) {}

    // One-shot: the event array becomes sorted by x.
    vector<long long> run() {
        solve(0, static_cast<int>(events.size()));
        return answers;
    }
};

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int q;
    cin >> q;
    vector<Event> events;
    vector<long long> y_coordinates;
    events.reserve(q);
    y_coordinates.reserve(q);
    int query_count = 0;

    for (int time = 0; time < q; ++time) {
        int kind;
        long long x, y;
        cin >> kind >> x >> y;
        long long weight = 0;
        int query_id = -1;
        if (kind == 1) {
            cin >> weight;
        } else {
            query_id = query_count++;
        }
        events.push_back({kind, x, y, weight, 0, query_id});
        y_coordinates.push_back(y);
    }

    sort(y_coordinates.begin(), y_coordinates.end());
    y_coordinates.erase(
        unique(y_coordinates.begin(), y_coordinates.end()),
        y_coordinates.end()
    );
    for (Event& event : events) {
        event.y_rank = static_cast<int>(
            lower_bound(y_coordinates.begin(), y_coordinates.end(), event.raw_y)
            - y_coordinates.begin()
        ) + 1;
    }

    CDQProcessor processor(
        std::move(events),
        static_cast<int>(y_coordinates.size()),
        query_count
    );
    vector<long long> answers = processor.run();
    for (long long answer : answers) cout << answer << '\n';
}
```

Đầu vào được giả định chỉ có loại `1` và `2` hợp lệ. Các hạng cập nhật luôn từ `1`; không gọi Fenwick `add(0,...)` vì bước tăng bit thấp khi đó bằng `0`.

`run()` là thao tác một lần: nó vừa cộng vào đáp án vừa sắp lại sự kiện. Muốn chạy lại độc lập phải tạo trạng thái từ chuỗi thời gian gốc, không gọi lại rồi kỳ vọng cùng kết quả trên một đối tượng đã biến đổi.

Rollback xảy ra trước merge, khi vùng sự kiện trái đã quét vẫn còn được xác định bởi các chỉ số đang giữ. Sau merge, không dùng lại `[left,inserted_end)` như thể nó còn đúng tập cập nhật vừa thêm.

## 10. Chứng minh đầy đủ theo đóng góp

Xét một cập nhật `u` và một truy vấn `v` với `time(u) < time(v)`.

Có đúng một nút CDQ nơi chúng nằm ở hai nửa khác nhau. Tại nút đó `u` thuộc trái, `v` thuộc phải.

- Nếu `x(u) > X(v)`, con trỏ chưa thêm `u` lúc xử lý `v`, nên không có đóng góp.
- Nếu `x(u) ≤ X(v)`, `u` đã được thêm vào Fenwick.
- Trong các cập nhật đã thêm, tổng tiền tố lấy đúng những điểm có `y(u) ≤ Y(v)`.

Vì vậy cặp đóng góp đúng trọng số khi và chỉ khi thỏa đủ ba điều kiện. Nó không được tính ở các nút khác: dưới nút trách nhiệm, hai sự kiện không cùng một miền con; trên nút đó, chúng cùng thuộc một phía đã được giải nội bộ.

Một cập nhật tương lai không thể nằm trái của một truy vấn quá khứ tại nút trách nhiệm theo thứ tự thời gian, nên không đi vào phép đóng góp hợp lệ.

Tính tuyến tính cho phép cộng trọng số của mọi cặp độc lập vào mỗi đáp án, kể cả trọng số âm. Trọng số âm không làm sai bước lọc tọa độ vì con trỏ dựa trên thứ tự x, không dựa trên tổng đang tăng hay giảm.

Các lời gọi con và bước chéo đều trả Fenwick sạch theo bất biến. Do đó không có dữ liệu của nhóm khác làm nhiễm phép kiểm tra hiện tại. Merge giữ đủ sự kiện và trả thứ tự x đúng cho cha.

Độ dài chia giảm tới cơ sở, nên thuật toán dừng và mọi truy vấn nhận đúng tổng theo thời điểm gốc.

## 11. Thời gian, bộ nhớ và kiểu số

Nén tọa độ tốn `O(q log q)`. Trong một nút CDQ dài `m`:

- Quét và merge dùng `O(m)` công việc ngoài Fenwick.
- Mỗi cập nhật được thêm và hoàn tác tối đa một lần tại nút.
- Mỗi truy vấn phải hỏi một tổng tiền tố.
- Mỗi thao tác Fenwick có chi phí `O(log q)`.

Mỗi mức CDQ có tổng độ dài các miền `O(q)`, có `O(log q)` mức. Tổng thời gian là:

```text
O(q log² q)
```

cho kích thước không tầm thường. Đây không phải `O(q log q)` vì vẫn còn một hệ số logarithm của Fenwick bên trong mỗi mức chia.

Sự kiện, vùng đệm, tọa độ, đáp án và Fenwick đều có kích thước `O(q)`. Chuỗi gọi cân bằng có độ sâu `O(log q)`, nên tổng bộ nhớ `O(q)`.

Với tối đa `q` đóng góp, trị tuyệt đối tổng không vượt `q·10⁹ ≤ 2·10¹⁴`. Các tổng tạm và hoàn tác theo các phần đóng góp cũng nằm trong cận phù hợp `long long` của ví dụ.

Mã không trừ các tọa độ để so nên không cần một phép hiệu tọa độ cho bước quét. Khi mở rộng sang tích trọng số, diện tích hoặc biểu thức khác, phải lập lại cận trung gian.

`O(q log² q)` là cận thuật toán, không tự bảo đảm một số giây trên mọi máy. Cần đo bản thực tế, compiler hoặc interpreter, bộ nhớ tối đa và dữ liệu phù hợp trước khi nộp một bài có giới hạn cụ thể.

## 12. Liên hệ với quan hệ ba chiều tĩnh

Bài tĩnh có thể cho các điểm `(x,y,z)` và hỏi với mỗi điểm có bao nhiêu điểm khác không lớn hơn theo cả ba chiều:

```text
x_source ≤ x_target
y_source ≤ y_target
z_source ≤ z_target
```

Một hướng là sắp theo một chiều để nó đóng vai trò thứ tự, CDQ quét chiều hai và Fenwick chiều ba.

Nhưng phải xử lý các điểm giống hệt nhau. Hai điểm cùng cả ba tọa độ có thể đóng góp cho nhau nếu bài đếm “điểm khác”, trong khi một hướng chỉ từ chỉ số nhỏ sang lớn sẽ không tự tính cả hai phía cho mỗi đối tượng.

Một cách thường dùng là gộp các bộ ba giống nhau thành một bản ghi có số lượng `weight`. Khi tính cho một điểm thuộc nhóm, đóng góp từ các nhóm khác được tính bằng số lượng, rồi thêm `weight - 1` cho những điểm khác cùng nhóm, theo đúng đặc tả không tính chính mình.

Cần chứng minh thứ tự ban đầu và luật hòa để mọi cặp giữa các nhóm được hướng đúng. Không chỉ sắp theo x rồi chia tùy ý các nhóm cùng x, trong khi bỏ qua y, z và cách tính dấu bằng.

### Vì sao ví dụ thời gian không cần gộp các tọa độ trùng?

Hai lần thêm cùng `(x,y)` là hai sự kiện ở hai thời điểm khác nhau, mỗi lần có trọng số riêng. Truy vấn chỉ nhận những lần thêm trước nó. Không có yêu cầu các sự kiện cùng tọa độ phải đóng góp hai chiều cho nhau.

Gộp hai lần thêm cách nhau bởi một truy vấn có thể làm truy vấn nhận nhầm tổng của tương lai. Cách xử lý trùng phải theo mô hình quan hệ, không phải một bước bắt buộc cho mọi chương trình mang tên CDQ.

## 13. Từ hỏi góc phần tư sang hình chữ nhật

Nếu cần tổng trọng số các điểm trước thời điểm hiện tại nằm trong hình chữ nhật nguyên đóng:

```text
x1 ≤ x ≤ x2
y1 ≤ y ≤ y2
```

có thể dùng hàm góc phần tư:

```text
F(X,Y) = tổng điểm có x ≤ X và y ≤ Y
```

rồi bao hàm–loại trừ:

```text
answer = F(x2,y2)
       - F(x1 - 1,y2)
       - F(x2,y1 - 1)
       + F(x1 - 1,y1 - 1)
```

Bốn sự kiện truy vấn của cùng một thao tác có cùng giới hạn thời gian và cùng mã đáp án, kèm hệ số `+1` hoặc `-1`.

Các phép trừ `x1 - 1`, `y1 - 1` dựa trên tọa độ nguyên và phải biểu diễn được. Với tọa độ thực hoặc miền có cận chạm giá trị nhỏ nhất kiểu số, cần dùng dấu biên nghiêm ngặt hoặc cách tìm hạng tương ứng thay vì trừ `1` máy móc.

Nếu mở rộng chương trình chính, phải thêm hệ số truy vấn và giữ các sự kiện con không nhận cập nhật sai thời điểm. Việc tách truy vấn làm số sự kiện tăng theo một hệ số; dùng tổng số sự kiện sau chuyển đổi khi phân tích thời gian và bộ nhớ.

Phép gán trọng số một điểm không tự tương đương thêm trọng số đó. Nếu đề cho gán, cần biết trọng số hiện tại để chuyển thành mức thay đổi, hoặc dùng mô hình khác phù hợp.

## 14. Không nhầm thứ tự CDQ cộng tổng với CDQ tối ưu DP

Trong ví dụ, nguồn đóng góp của mỗi cập nhật là một trọng số đã biết từ đầu. Có thể giải trái, giải phải rồi cộng các cặp chéo; đáp án một truy vấn không được dùng làm trọng số nguồn cho truy vấn khác.

Với một công thức DP:

```text
dp[j] = tốt nhất từ các dp[i] trước j thỏa điều kiện tọa độ
```

giá trị nguồn `dp[i]` có thể chưa hoàn tất nếu chưa nhận đóng góp từ những trạng thái trước. Khi đó giải xong phải trước khi truyền trái sang phải có thể khiến phải dùng một `dp` chưa đúng để cập nhật tiếp các trạng thái sau trong cùng nửa.

Một dạng lịch cần xét là:

```text
Giải trái
Truyền đóng góp trái sang phải
Giải phải
```

Đây là vấn đề phụ thuộc dữ liệu, không chỉ thay vị trí hai lệnh trong mã mẫu. Cần thiết kế lại thứ tự lưu sự kiện, thao tác quét và invariant để việc sắp theo chiều phụ không phá miền thứ tự cần cho lời gọi sau.

Ngoài ra, phép tổng có rollback bằng trừ, còn max có thể cần cách xóa khác. Không dùng nguyên lớp Fenwick tổng rồi đổi `+` thành `max` ở một dòng và coi phần hoàn tác vẫn đúng.

Khi học CDQ, nên làm vững mô hình đóng góp tĩnh trước, rồi mới xét biến thể DP với thứ tự phụ thuộc riêng.

## 15. Oracle và các ca kiểm tra

Bản trực tiếp cho miền nhỏ giữ mọi lần thêm trước đó và quét chúng khi có truy vấn:

```python
def direct_answers(operations):
    points = []
    answers = []
    for operation in operations:
        if operation[0] == 1:
            _, x, y, weight = operation
            points.append((x, y, weight))
        else:
            _, limit_x, limit_y = operation
            answers.append(sum(
                weight for x, y, weight in points
                if x <= limit_x and y <= limit_y
            ))
    return answers
```

Thời gian có thể `O(q²)`, nhưng cách diễn giải thời gian và tọa độ trực tiếp giúp làm oracle cho chuỗi ngắn.

Những nhóm nên có:

| Nhóm | Điều kiểm tra |
|---|---|
| Chỉ có truy vấn | Mọi đáp án `0`, không nhận dữ liệu tương lai |
| Chỉ có thêm điểm | Không xuất dòng đáp án thừa |
| Truy vấn trước rồi thêm điểm cùng tọa độ | Giữ chiều thời gian nghiêm ngặt |
| Tọa độ bằng đúng ngưỡng | Dấu `≤` của x và y |
| Nhiều lần thêm cùng tọa độ | Giữ mọi trọng số theo thời điểm |
| Trọng số âm hoặc `0` | Cộng và rollback đúng, không dùng đơn điệu tổng |
| Tọa độ âm | Nén đúng miền |
| Ngưỡng không có trong tọa độ cập nhật | Nén hoặc tìm biên đúng |
| Nhiều nhánh CDQ | Không nhiễm dữ liệu Fenwick giữa nút |
| Nhiều bộ trong lớp thử cục bộ | Đối tượng và đáp án mới mỗi bộ |

Một ca phát hiện dữ liệu tương lai:

```text
3
2 5 5
1 1 1 7
2 5 5
```

Phải trả `0`, rồi `7`. Một phép quét tọa độ bỏ thời gian có thể trả `7` cho cả hai.

Khi ngẫu nhiên, dùng chuỗi nhỏ với miền tọa độ hẹp để có nhiều giá trị bằng nhau, lưu seed cùng chính đầu vào và so từng truy vấn. Ghi cả số thứ tự thao tác gốc lẫn mã dòng kết quả, vì thao tác thêm không tạo đầu ra.

## 16. Khoanh vùng lỗi theo từng chiều

Nếu Wrong Answer, tách các câu hỏi:

1. Cặp nguồn–đích có đúng hướng thời gian không?
2. Cập nhật trái có được đưa vào khi và chỉ khi `x ≤ X` không?
3. Fenwick có hỏi đúng dải `y ≤ Y` và hạng bắt đầu từ `1` không?
4. Chỉ cập nhật trái và chỉ truy vấn phải có đúng vai trò không?
5. Rollback có đúng tập đã thêm, đúng dấu và xảy ra trước khi mất chỉ số tham chiếu không?
6. Đáp án có được cộng vào đúng `query_id` gốc không?
7. Có gọi lại trạng thái đã sắp như thể nó vẫn là lịch gốc không?

Tại một nút nhỏ, có thể in danh sách sự kiện trái/phải trước quét và liệt kê trực tiếp những cập nhật phải đóng góp cho một truy vấn. Điều này nối ba điều kiện của bài với trạng thái cây đang có.

Nếu Time Limit Exceeded, xem có xóa toàn Fenwick ở mỗi nút, sắp lại thừa hoặc làm một thao tác tuyến tính bên trong mỗi lần thêm không. Nếu Runtime Error hoặc vòng lặp không dừng, kiểm tra hạng `0`, vùng đệm và các đầu mút nửa mở.

Tên kết quả không tự xác định chiều nào sai. Một truy vấn sai đầu tiên cùng các nguồn cụ thể là bằng chứng tốt hơn việc đổi dấu `≤` thành `<` thử từng nơi.

## 17. Bài tập tự luyện

### Bài 1 — Ba điều kiện

Với một cập nhật và một truy vấn, viết ba điều kiện để trọng số được cộng. Cơ chế nào của CDQ xử lý từng điều kiện?

### Bài 2 — Trùng tọa độ nhưng khác thời điểm

Thêm `5` tại `(2,3)`, hỏi `(2,3)`, rồi thêm `-2` tại `(2,3)` và hỏi lại. Vì sao không được gộp hai lần thêm từ đầu? Hai đáp án là gì?

### Bài 3 — Rollback thiếu hoặc thừa

Một nút chỉ đưa một phần cập nhật trái vào Fenwick. Vì sao trừ mọi cập nhật trái, kể cả phần chưa đưa vào, có thể tạo dữ liệu âm giả cho nút sau?

### Bài 4 — Xóa toàn cây

Tại sao `fill` toàn Fenwick cỡ `q` ở mọi nút có thể làm tổng chi phí thành bình phương? Cách hoàn tác theo sự kiện giữ chi phí gắn với đại lượng nào?

### Bài 5 — Giá trị bằng nhau

Bài dùng `x ≤ X`, `y ≤ Y`. Nếu quét trái bằng `< X`, mất nhóm nào? Nếu truy vấn Fenwick tới hạng trước `Y`, mất nhóm nào?

### Bài 6 — CDQ tĩnh và thời gian

Vì sao bài đếm điểm ba chiều tĩnh có thể cần gộp các bộ ba giống nhau, nhưng chuỗi cập nhật theo thời gian của ví dụ không được gộp tùy ý các tọa độ giống nhau?

### Bài 7 — DP

Vì sao trọng số nguồn đã biết từ đầu cho phép giải hai con rồi mới tính chéo, trong khi một công thức dùng `dp[i]` làm nguồn có thể cần truyền trái sang phải trước khi giải phải?

## 18. Gợi ý tự đối chiếu

**Bài 1.** Cập nhật phải sớm hơn truy vấn, có x không lớn hơn ngưỡng x và y không lớn hơn ngưỡng y. Miền chia thời gian, bước quét x và tổng tiền tố Fenwick lần lượt xử lý ba điều kiện.

**Bài 2.** Truy vấn đầu chỉ được thấy `5`; truy vấn sau thấy tổng `3`. Gộp sớm thành `3` làm mất lịch sử và khiến truy vấn trước nhận ảnh hưởng tương lai.

**Bài 3.** Một thay đổi chưa được cộng mà đã bị trừ làm cây không trở về trạng thái trước nút. Chỉ hoàn tác đúng những lần add đã xảy ra, với trọng số đối dấu.

**Bài 4.** Có số nút tuyến tính và mỗi lần xóa tốn theo toàn miền tuyến tính. Hoàn tác theo các cập nhật đã dùng có công việc theo độ dài nút, nhân chi phí logarithm của Fenwick.

**Bài 5.** Vòng `< X` bỏ các cập nhật x đúng bằng ngưỡng. Hỏi tới hạng trước Y bỏ các cập nhật y đúng bằng ngưỡng. Cả hai đều trái với miền đóng của bài.

**Bài 6.** Các điểm tĩnh giống nhau có thể phải được tính đối xứng cho từng đối tượng theo đặc tả. Các cập nhật thời gian có một hướng trước–sau và các truy vấn chen giữa; gộp chúng có thể đổi những gì được phép nhìn thấy tại từng thời điểm.

**Bài 7.** Đóng góp cộng tổng không phụ thuộc đáp án đã tính của các đích khác. Nguồn DP có thể cần nhận các chuyển tiếp sớm hơn để hoàn tất; dùng nó truyền tiếp trước khi nhận đủ làm những trạng thái sau trong phải bị thiếu cơ hội.

## 19. Danh sách tự kiểm tra trước khi dùng CDQ

1. Đã viết từng điều kiện của một đóng góp nguồn–đích chưa?
2. Chiều chia có giữ đúng thứ tự nghiêm ngặt hoặc không nghiêm ngặt mà đề cần không?
3. Một cặp có đúng một nút chịu trách nhiệm đếm chéo không?
4. Thứ tự trả về của mỗi miền có phục vụ được bước quét cha không?
5. Luật bằng nhau của các chiều quét và truy vấn có rõ ràng không?
6. Tọa độ đã được nén đúng, Fenwick không cập nhật chỉ số `0` không?
7. Trạng thái tạm có được hoàn tác đúng tập đã thay đổi, đúng thời điểm không?
8. Các điểm trùng có được xử lý theo đúng mô hình tĩnh hay thời gian không?
9. Trọng số nguồn là cố định hay phụ thuộc DP, và lịch gọi đã phù hợp chưa?
10. Đã đối chiếu với mô phỏng trực tiếp trên chuỗi nhỏ trước khi đo tải lớn chưa?

CDQ giúp phân tách một quan hệ nhiều chiều thành những trách nhiệm nhỏ: thứ tự ở phép chia, biên giá trị ở phép quét và phần còn lại ở cấu trúc truy vấn. Khi hợp đồng của từng lớp cùng cơ chế hoàn tác rõ ràng, kỹ thuật trở thành một phương pháp đếm đóng góp có thể chứng minh thay vì một khuôn đệ quy khó kiểm soát.