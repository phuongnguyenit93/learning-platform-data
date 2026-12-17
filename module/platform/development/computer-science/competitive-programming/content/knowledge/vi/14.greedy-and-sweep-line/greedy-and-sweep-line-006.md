# Xử lý thứ tự sự kiện khi nhiều điểm có cùng tọa độ

Trong thuật toán quét, các sự kiện được sắp theo tọa độ hoặc thời gian rồi xử lý lần lượt. Khi hai sự kiện nằm ở hai tọa độ khác nhau, thứ tự thường rõ ràng. Khi nhiều sự kiện cùng tọa độ, thứ tự phải thể hiện đúng ý nghĩa của đầu mút, câu hỏi cần trả lời và trạng thái mà chương trình đang lưu.

Một quy tắc như “luôn xử lý bắt đầu trước kết thúc” không đúng cho mọi bài. Với đoạn đóng, điểm kết thúc vẫn thuộc đoạn; với đoạn nửa mở, nó đã ở ngoài. Với độ dài hợp, trạng thái trên khoảng giữa hai tọa độ mới quyết định phần độ dài, còn trạng thái tạm sau một sự kiện đơn lẻ có thể không đại diện cho vùng nào của bài toán.

Bài học hướng dẫn suy thứ tự từ đặc tả, gộp sự kiện cùng tọa độ và kiểm tra các trạng thái quan sát. Hai chương trình C++17 minh họa đếm mức chồng lớn nhất của đoạn đóng và tính độ dài hợp các đoạn nửa mở.

## 1. Một tọa độ có ba thời điểm quan sát khác nhau

Khi quét tới x, phân biệt:

```text
Trước x: trạng thái trên khoảng ngay bên trái x.
Tại x: những đối tượng thật sự chứa hoặc có hiệu lực đúng ở x.
Sau x: trạng thái trên khoảng ngay bên phải x.
```

Với một đoạn `[l,r]`, nó có hiệu lực ở l và r. Với `[l,r)`, nó có hiệu lực ở l nhưng không ở r. Với `(l,r)`, cả hai đầu mút đều bị loại.

Đối tượng hoạt động ngay bên trái x có thể vẫn phải được tính tại x hoặc không, tùy đầu mút kết thúc. Đối tượng bắt đầu tại x có thể được tính tại x hoặc chỉ sau x.

Bởi vậy, trước khi viết loại sự kiện bằng số 0, 1, 2, hãy nêu:

> Khi trả lời truy vấn hoặc cập nhật đáp án ở x, trạng thái cần bao gồm những sự kiện nào đã xảy ra?

Thứ tự là hệ quả của câu trả lời, không phải một mẹo mã hóa tách rời ý nghĩa bài.

## 2. Hai đoạn chạm nhau là ca quyết định

Xét hai đoạn có điểm chung về tọa độ đầu mút:

```text
Đoạn thứ nhất từ 1 đến 3.
Đoạn thứ hai từ 3 đến 5.
```

| Quy ước | Những đoạn chứa điểm 3 | Mức chồng tại 3 |
| --- | --- | --- |
| `[1,3]`, `[3,5]` | Cả hai | 2 |
| `[1,3)`, `[3,5)` | Chỉ đoạn thứ hai | 1 |
| `(1,3)`, `(3,5)` | Không đoạn nào | 0 |

Các khoảng mở vẫn có mức chồng lớn nhất 1 ở bên trong mỗi đoạn, dù tại 3 là 0. Do đó, hỏi mức chồng tại một điểm và hỏi mức chồng lớn nhất trên toàn trục là hai câu hỏi khác nhau về thời điểm quan sát.

Một hệ thống đặt phòng cũng cần đặc tả tương tự: một lượt rời ở thời gian t có giải phóng tài nguyên cho lượt tới cũng tại t không? Không suy từ ngữ cảnh “lịch” mà bỏ điều kiện chính xác trong đề.

## 3. Mã sự kiện chỉ đúng khi ưu tiên được định nghĩa

Một cách lưu:

```text
(tọa độ, loại, dữ liệu).
```

Có thể sắp theo tọa độ trước rồi ưu tiên loại. Nhưng các con số dùng làm loại phải phản ánh thứ tự cần thiết.

Ví dụ truy vấn số đoạn đóng chứa điểm x:

```text
START → QUERY → END tại cùng tọa độ.
```

Thêm các đoạn bắt đầu ở x trước khi hỏi; vẫn giữ các đoạn kết thúc ở x cho tới sau khi hỏi.

Với đoạn nửa mở `[l,r)` có độ dài dương:

```text
END → START → QUERY.
```

Các đoạn kết thúc ở x bị loại, các đoạn bắt đầu ở x được thêm, rồi mới lấy số lượng chứa x.

Đây là hai thứ tự khác nhau cho hai đặc tả. Nếu quy định loại `START = 0`, `END = 1` rồi sort mặc định, bạn đã ngầm chọn một thứ tự. Cần kiểm tra nó trước khi dùng.

### Sắp xếp ổn định không tự tạo đúng ngữ nghĩa

Sắp ổn định theo tọa độ giữ thứ tự nhập giữa các sự kiện bằng tọa độ. Nếu đầu vào liệt kê các đoạn tùy ý, thứ tự nhập không có nghĩa bắt đầu hay kết thúc phải được xử lý trước.

Hai đầu vào mô tả cùng một tập đoạn nhưng thứ tự dòng khác nhau phải cho cùng đáp án. Nếu kết quả đổi do thứ tự nhập, có thể chương trình đang dựa vào một thứ tự hòa chưa được định nghĩa.

## 4. Gộp tọa độ là một cách làm rõ các giai đoạn

Thay vì xử lý từng sự kiện rồi cập nhật đáp án ngay, có thể:

1. Lấy tất cả sự kiện có cùng tọa độ x.
2. Đếm hoặc gom dữ liệu theo loại.
3. Áp dụng các giai đoạn cần thiết ở x.
4. Chỉ quan sát những trạng thái có ý nghĩa thật theo bài.

Gộp không có nghĩa luôn cộng mọi delta rồi cập nhật đáp án một lần. Với đoạn đóng, nếu chỉ lấy tổng số bắt đầu trừ số kết thúc ở x, bạn có thể bỏ mất mức chồng chỉ xuất hiện đúng tại x.

Ngược lại, với độ dài hợp, cập nhật sau mỗi sự kiện cùng x không tạo thêm một khoảng có độ dài dương. Phần đóng góp phải được tính theo khoảng giữa các tọa độ khác nhau.

Hãy chọn giai đoạn quan sát trước, sau đó dùng gộp để thể hiện nó rõ hơn.

## 5. Ví dụ 1: số đoạn đóng chồng nhau nhiều nhất

### Đặc tả tự chứa

Cho n đoạn đóng trên trục số thực với đầu mút nguyên. Tìm số đoạn lớn nhất cùng chứa một điểm.

```text
0 ≤ n ≤ 200000
−10^12 ≤ l[i] ≤ r[i] ≤ 10^12
```

Đoạn một điểm `[x,x]` hợp lệ và chứa đúng điểm x. Các đoạn trùng nhau được tính riêng theo từng lần xuất hiện trong đầu vào.

Đầu vào gồm n, sau đó n cặp `l r`. Đầu ra một số nguyên là mức chồng lớn nhất. Nếu n = 0, in 0.

Ví dụ:

```text
Đầu vào:
3
1 3
3 5
3 3

Đầu ra:
3
```

Ở x = 3, cả ba đoạn đều chứa điểm đó. Ngay trước x chỉ có đoạn đầu hoạt động, ngay sau x chỉ có đoạn thứ hai. Nếu chỉ quan sát hai khoảng mở hai phía, sẽ bỏ mức chồng 3 tại điểm.

## 6. Giai đoạn tại x cho đoạn đóng

Gọi active là số đoạn phủ khoảng ngay bên trái tọa độ x trước khi xử lý nhóm sự kiện ở x.

Trong các đoạn ấy có những đoạn kết thúc ở x, nhưng vì đóng nên chúng vẫn phải được tính tại x. Thực hiện:

```text
1. Thêm mọi đoạn bắt đầu tại x.
2. Lúc này active là số đoạn chứa đúng điểm x; cập nhật đáp án.
3. Bỏ mọi đoạn kết thúc tại x.
4. Active còn lại mô tả khoảng ngay bên phải x.
```

Với đoạn `[x,x]`, nó được thêm ở bước 1, được tính ở bước 2 và bị bỏ ở bước 3. Vì vậy, không có trạng thái âm do xử lý kết thúc trước khi bắt đầu của một đối tượng có độ dài 0.

### Vì sao không chỉ dùng delta tổng rồi lấy max?

Ở ví dụ ba đoạn:

```text
Trước 3: active = 1.
Bắt đầu ở 3: 2 đoạn.
Kết thúc ở 3: 2 đoạn.
Delta tổng = 0.
```

Nếu chỉ cộng delta, active vẫn là 1 và max có thể chỉ là 1. Nhưng trạng thái đúng tại 3 là 3. Hai giai đoạn cộng bắt đầu và trừ kết thúc phải có một điểm quan sát ở giữa.

## 7. Cài đặt mức chồng đoạn đóng C++17

```cpp
#include <algorithm>
#include <cstdint>
#include <iostream>
#include <vector>

struct Event {
    std::int64_t coordinate;
    int delta;
};

int main() {
    std::ios::sync_with_stdio(false);
    std::cin.tie(nullptr);

    int n;
    if (!(std::cin >> n)) {
        return 0;
    }

    std::vector<Event> events;
    events.reserve(static_cast<std::size_t>(n) * 2);
    for (int i = 0; i < n; ++i) {
        std::int64_t left, right;
        std::cin >> left >> right;
        events.push_back({left, +1});
        events.push_back({right, -1});
    }

    std::sort(events.begin(), events.end(),
              [](const Event& a, const Event& b) {
                  return a.coordinate < b.coordinate;
              });

    int active = 0;
    int answer = 0;
    std::size_t position = 0;

    while (position < events.size()) {
        std::int64_t x = events[position].coordinate;
        int starts = 0;
        int ends = 0;

        while (position < events.size() && events[position].coordinate == x) {
            if (events[position].delta == +1) {
                ++starts;
            } else {
                ++ends;
            }
            ++position;
        }

        active += starts;
        answer = std::max(answer, active);
        active -= ends;
    }

    std::cout << answer << '\n';
    return 0;
}
```

Comparator chỉ so tọa độ, nên thứ tự giữa các sự kiện bằng nhau không được cố định. Điều đó vẫn đúng vì mã gom cả nhóm trước khi áp dụng các giai đoạn. Không quan sát trạng thái tạm phụ thuộc thứ tự nội bộ nhóm.

Dùng `reserve` để chuẩn bị dung lượng, rồi `push_back` tạo các phần tử. Không truy cập trực tiếp vào những ô chưa thuộc size chỉ vì đã dự trữ đủ.

### Chứng minh trạng thái

Ban đầu chưa qua sự kiện nào, active = 0. Giả sử trước x active mô tả đúng các đoạn ở khoảng bên trái. Thêm starts giữ các đoạn cũ kết thúc tại x và bổ sung mọi đoạn vừa bắt đầu, nên mô tả đúng số đoạn chứa x.

Bỏ ends sau đó loại toàn bộ những đoạn không kéo dài sang phải, kể cả đoạn đơn điểm. Active còn lại đúng cho khoảng từ sau x đến trước tọa độ sự kiện kế tiếp. Đây là bước duy trì.

Giữa hai tọa độ sự kiện, không đoạn nào bắt đầu hoặc kết thúc nên số lượng không đổi. Mức tại x đã bao gồm mọi đoạn kéo dài sang khoảng bên phải, có thể còn thêm những đoạn kết thúc ở x, nên nó không nhỏ hơn mức ngay sau x. Quan sát các điểm sự kiện đủ để lấy max với bài đếm không trọng số này.

Không mở rộng kết luận cuối tùy ý sang các trọng số âm: khi bỏ một đoạn trọng số âm, giá trị bên phải có thể tăng so với giá trị tại x. Phải xác định lại các trạng thái cần quan sát cho mục tiêu mới.
## 8. Đoạn nửa mở: không tạo mức chồng giả ở điểm chạm

Với các đoạn `[l,r)` có l < r, những đoạn kết thúc ở x không còn chứa x, còn những đoạn bắt đầu ở x đã chứa x.

Nếu xử lý từng sự kiện và cập nhật max sau mỗi thay đổi, cần bỏ kết thúc trước khi thêm bắt đầu. Ví dụ `[1,3)`, `[3,5)`:

```text
Trước 3: active = 1.
Bỏ đoạn kết thúc: active = 0.
Thêm đoạn bắt đầu: active = 1.
```

Nếu thêm trước rồi cập nhật max, chương trình có thể ghi nhận active = 2, dù không có điểm nào nằm trong cả hai đoạn.

### Gộp rồi cập nhật một lần

Nếu chỉ cần số đoạn nửa mở chứa x hoặc phủ khoảng ngay bên phải x, có thể gom cả nhóm:

```text
active += tổng delta tại x.
Quan sát active sau khi nhóm đã hoàn tất.
```

Với cùng hai đoạn, tổng delta tại 3 bằng 0 và trạng thái sau nhóm là 1, đúng. Thứ tự nội bộ nhóm không còn ảnh hưởng vì không quan sát các trạng thái trung gian.

Phải xử lý hoặc bỏ các đoạn `[x,x)` rỗng. Chúng không đóng góp ở bất kỳ điểm nào. Nếu đưa hai sự kiện vào rồi quan sát riêng sau END hoặc START, có thể tạo một số đếm âm hoặc mức chồng giả dù delta tổng bằng 0.

Các lựa chọn “sắp ưu tiên loại” và “gộp nguyên nhóm rồi quan sát” đều có thể đúng, nhưng hợp đồng quan sát khác nhau. Không vừa gom một phần vừa cập nhật max tùy ý giữa những thay đổi mà chưa có ý nghĩa.

## 9. Ví dụ 2: độ dài hợp các đoạn nửa mở

### Đặc tả

Cho n đoạn `[l[i],r[i])` trên trục số thực. Tính tổng độ dài những điểm được ít nhất một đoạn phủ, chỉ tính mỗi phần chồng nhau một lần.

```text
0 ≤ n ≤ 200000
−10^12 ≤ l[i] ≤ r[i] ≤ 10^12
```

Các đoạn rỗng l = r không đóng góp. Đầu vào gồm n và n cặp đầu mút. Đầu ra một số nguyên là độ dài hợp; do đầu mút nguyên, độ dài hợp cũng nguyên.

Ví dụ:

```text
Đầu vào:
3
1 4
4 7
2 5

Đầu ra:
6
```

Hợp là `[1,7)`, độ dài 6. Hai đoạn đầu chạm nhau ở 4 không tạo thêm độ dài chồng, cũng không để lại khoảng có độ dài dương ở giữa.

## 10. Độ dài khoảng trước sự kiện dùng trạng thái cũ

Giả sử đã xử lý mọi sự kiện ở prev. Active hiện mô tả số đoạn phủ khoảng `[prev,x)` cho tới tọa độ sự kiện khác tiếp theo là x.

Trước khi áp dụng các sự kiện tại x:

```text
Nếu active > 0:
    length += x − prev.
```

Sau đó mới cộng delta của toàn nhóm x và đặt prev = x. Trạng thái mới dùng cho khoảng tiếp theo.

Nếu cập nhật active trước rồi dùng nó cho `[prev,x)`, bạn đã để các đoạn bắt đầu hoặc kết thúc tại x thay đổi phần khoảng nằm bên trái x, sai trục thời gian của phép quét.

### Bảng ví dụ

| x | active trên khoảng trước x | Độ dài được cộng | Delta ở x | active sau nhóm |
| --- | --- | --- | --- | --- |
| 1 | 0 | 0 | +1 | 1 |
| 2 | 1 | 1 | +1 | 2 |
| 4 | 2 | 2 | 0 | 2 |
| 5 | 2 | 1 | -1 | 1 |
| 7 | 1 | 2 | -1 | 0 |

Tổng là `1+2+1+2=6`. Ở x = 4, một đoạn kết thúc và một đoạn bắt đầu, delta tổng 0. Không cần chọn một thứ tự nội bộ để tính độ dài tại đúng x vì điểm đơn lẻ có độ dài 0.

### Độ dài khác số điểm nguyên

Đoạn đóng `[1,3]` có độ dài 2 nhưng chứa ba số nguyên 1,2,3. Không cộng thêm 1 vào công thức độ dài thực chỉ vì tọa độ là số nguyên.

Nếu bài đếm số điểm nguyên được phủ, mô hình có thể chuyển một đoạn nguyên đóng thành đoạn nửa mở `[l,r+1)` trên lưới đơn vị. Khi ấy phép tạo `r+1` phải đủ phạm vi và ý nghĩa bài đã đổi sang đếm điểm rời rạc. Không trộn hai mô hình.

## 11. Cài đặt độ dài hợp C++17

```cpp
#include <algorithm>
#include <cstdint>
#include <iostream>
#include <vector>

struct Event {
    std::int64_t coordinate;
    int delta;
};

int main() {
    std::ios::sync_with_stdio(false);
    std::cin.tie(nullptr);

    int n;
    if (!(std::cin >> n)) {
        return 0;
    }

    std::vector<Event> events;
    events.reserve(static_cast<std::size_t>(n) * 2);
    for (int i = 0; i < n; ++i) {
        std::int64_t left, right;
        std::cin >> left >> right;
        if (left == right) {
            continue;
        }
        events.push_back({left, +1});
        events.push_back({right, -1});
    }

    if (events.empty()) {
        std::cout << 0 << '\n';
        return 0;
    }

    std::sort(events.begin(), events.end(),
              [](const Event& a, const Event& b) {
                  return a.coordinate < b.coordinate;
              });

    std::int64_t previous = events.front().coordinate;
    std::int64_t total_length = 0;
    int active = 0;
    std::size_t position = 0;

    while (position < events.size()) {
        std::int64_t x = events[position].coordinate;
        if (active > 0) {
            total_length += x - previous;
        }

        int delta_at_x = 0;
        while (position < events.size() && events[position].coordinate == x) {
            delta_at_x += events[position].delta;
            ++position;
        }
        active += delta_at_x;
        previous = x;
    }

    std::cout << total_length << '\n';
    return 0;
}
```

### Vì sao đúng?

Mọi khoảng giữa hai tọa độ sự kiện khác nhau không chứa đầu mút nào bên trong. Tập đoạn hoạt động không đổi trên toàn khoảng đó, nên nó hoặc được phủ hoàn toàn hoặc không được phủ.

Bất biến trước khi xử lý x: active mô tả đúng khoảng từ previous tới x, và total_length đã cộng đúng mọi khoảng trước previous. Cộng `x-previous` khi active dương xử lý đúng khoảng tiếp theo một lần; áp dụng nhóm x chuẩn bị đúng trạng thái cho khoảng sau. Ban đầu chưa có khoảng cần cộng, và sau tọa độ cuối mọi đoạn đã kết thúc.

Các khoảng được xử lý rời nhau, không bỏ khoảng nào giữa các sự kiện, nên tổng là độ dài hợp. Phần ngoài tọa độ đầu và cuối không có đoạn phủ.

### Tài nguyên và kiểu số

Có tối đa 2n sự kiện, sắp O(n log n), quét O(n), dữ liệu O(n). Số active không vượt n và không âm ở trạng thái sau nhóm với dữ liệu hợp lệ.

Mọi tọa độ thuộc `[-10^12,10^12]`, nên một hiệu hai tọa độ đã sắp không vượt `2×10^12`. Hợp cũng nằm trong miền từ tọa độ nhỏ nhất đến lớn nhất, nên độ dài tổng không vượt `2×10^12`. Kiểu 64 bit có dấu đủ cho tọa độ, hiệu và tổng theo cận này.

Không nhân active với độ dài khi tính hợp. Biểu thức `active × (x-previous)` tính tổng độ dài có tính theo số lần phủ, là một đại lượng khác.

## 12. Truy vấn điểm xen giữa các loại đầu mút

Nếu có các câu hỏi “có bao nhiêu đoạn chứa x?”, loại QUERY cần được đặt tại đúng giai đoạn.

| Loại đoạn | Thứ tự ở cùng x cho truy vấn tại x |
| --- | --- |
| `[l,r]` | START, QUERY, END |
| `[l,r)` | END, START, QUERY, với đoạn rỗng đã xử lý |
| `(l,r)` | END, QUERY, START, với đoạn rỗng đã xử lý |
| `(l,r]` | QUERY trước START và trước END; kết thúc chỉ bị bỏ sau truy vấn |

Với `(l,r]`, có thể dùng thứ tự `QUERY, END, START` để trạng thái sau cùng đúng cho khoảng phải. Những đoạn bắt đầu ở x chưa được tính tại x, còn những đoạn kết thúc ở x vẫn được tính.

Các bảng trên giả sử mỗi đoạn có miền không rỗng phù hợp để tạo sự kiện. Với `(x,x]` hoặc những dạng rỗng khác, hãy bỏ chúng theo định nghĩa trước khi áp các giai đoạn, tránh trạng thái không đại diện cho đối tượng thật.

### Khi các đoạn có kiểu đầu mút khác nhau

Không thể dùng một ưu tiên START/END chung cho mọi đoạn nếu có cả đầu mút mở và đóng. Một quy trình tại x là:

```text
1. Bỏ các đoạn kết thúc mở tại x.
2. Thêm các đoạn bắt đầu đóng tại x.
3. Trả mọi truy vấn cần trạng thái đúng tại x.
4. Bỏ các đoạn kết thúc đóng tại x.
5. Thêm các đoạn bắt đầu mở tại x.
```

Sau bước 5, trạng thái mô tả khoảng ngay bên phải. Đoạn đơn điểm đóng `[x,x]` được thêm trước truy vấn rồi bỏ sau; những đoạn rỗng khác đã được loại.

Đây là cách suy từ tính thuộc của điểm x. Nếu bài có cập nhật hoặc truy vấn với ngữ nghĩa khác, chẳng hạn “trạng thái ngay trước t”, phải đặt câu hỏi ở một giai đoạn khác.

## 13. Sự kiện cùng tọa độ và tính đồng thời

Trong một mô phỏng thời gian, nhiều sự kiện cùng t có thể được đề định nghĩa là xảy ra đồng thời. Nếu kết quả của mỗi sự kiện phải dựa vào trạng thái **trước toàn nhóm**, không được cập nhật sự kiện thứ nhất rồi để sự kiện thứ hai đọc trạng thái mới như thể thời gian đã trôi.

Một thiết kế phù hợp có thể là:

```text
Đọc trạng thái trước t.
Tính tác động hoặc quyết định của mọi sự kiện tại t.
Gộp tác động theo quy tắc bài.
Áp dụng một lần để tạo trạng thái sau t.
```

Ngược lại, có bài quy định rõ ưu tiên bên trong cùng thời điểm, chẳng hạn hoàn tất phục vụ trước khi nhận khách mới. Khi đó phải thực hiện đúng thứ tự ấy, không tự coi tất cả đồng thời.

“Cùng tọa độ” chỉ nói khóa sắp chính bằng nhau; nó chưa định nghĩa quan hệ nhân quả giữa các thao tác. Đọc phần mô tả cùng thời điểm và những quy tắc phá hòa của đề là một bước mô hình hóa, không phải chi tiết trang trí.

## 14. Trạng thái tạm không luôn là trạng thái của bài

Khi gom một nhóm, chương trình có thể lần lượt cộng nhiều delta để tính delta_at_x. Giá trị trung gian của biến gom chỉ là kết quả tính dở, không phải số đối tượng hoạt động sau một tập thời điểm thật.

Với các trọng số có cả dấu âm và dương, cộng từng START rồi lấy max sau mỗi cộng có thể tạo một giá trị tạm không tồn tại nếu mọi đoạn bắt đầu tại cùng điểm phải cùng có hiệu lực khi quan sát.

Cần phân biệt:

```text
Tính tổng các tác động của một giai đoạn.
Áp giai đoạn hoàn chỉnh.
Quan sát trạng thái đã được định nghĩa.
```

Ngay cả khi phép cộng giao hoán, một phép lấy max trên các tổng tạm có thể phụ thuộc thứ tự. Giao hoán của kết quả cuối nhóm không cho phép quan sát tùy ý mọi trung gian.

Trong bài đếm không trọng số ở mục 7, mọi START tăng active nên giá trị sau toàn bộ START là số tại x. Trong bài có trọng số âm, phải gom đúng từng giai đoạn và xem cả trạng thái điểm lẫn khoảng nếu mục tiêu cần chúng.
## 15. Chuyển ý nghĩa sự kiện sang comparator hợp lệ

Nếu chọn xử lý từng sự kiện theo ưu tiên, định nghĩa một bảng ưu tiên rõ rồi so từ điển:

```cpp
struct Event {
    long long coordinate;
    int priority;
    int id;
};

bool before(const Event& a, const Event& b) {
    if (a.coordinate != b.coordinate) {
        return a.coordinate < b.coordinate;
    }
    if (a.priority != b.priority) {
        return a.priority < b.priority;
    }
    return a.id < b.id;
}
```

`priority` phải được gán theo các giai đoạn đã chứng minh. `id` chỉ là khóa phụ khi hai sự kiện không cần một quan hệ ngữ nghĩa khác bên trong cùng giai đoạn, giúp thứ tự tái hiện rõ hơn.

Không dùng `<=` cho comparator hoặc trả hiệu hai tọa độ như một kết quả bool. Quan hệ sắp xếp cần nghiêm ngặt và nhất quán. Việc nhiều sự kiện bằng tọa độ là dữ liệu bình thường, không phải lý do để cho cả hai chiều cùng trả true.

### Không dựa vào dấu delta mà quên mục tiêu

Sắp `(coordinate,delta)` tăng mặc định sẽ đặt -1 trước +1. Điều đó có thể phù hợp với một cách xử lý đoạn nửa mở, nhưng sai cho max đoạn đóng nếu cập nhật đáp án sau mỗi sự kiện và muốn tính điểm chạm.

Sắp delta giảm lại đặt +1 trước -1, có thể phù hợp với max đoạn đóng không trọng số, nhưng tạo đỉnh giả cho đoạn nửa mở.

Nếu có QUERY hoặc nhiều kiểu đầu mút, delta một mình không đủ thể hiện tất cả giai đoạn. Đặt loại và ưu tiên theo ý nghĩa hoặc gom nhóm để xử lý rõ các pha.

## 16. Ví dụ hình học: đoạn ngang và truy vấn dọc

Một mô hình quét thường gặp lưu các đoạn ngang đang cắt đường thẳng x hiện tại. Một đoạn ngang từ x1 đến x2 có sự kiện thêm tại x1, xóa tại x2. Một đoạn dọc tại x tạo truy vấn theo miền tung độ.

Nếu giao ở đầu mút được tính, đoạn ngang phải có mặt trong cấu trúc khi truy vấn dọc ở cả x1 và x2:

```text
Thêm ngang → truy vấn dọc → xóa ngang tại cùng x.
```

Nếu hai đoạn chỉ được tính giao ở phần bên trong theo định nghĩa khác, thứ tự hoặc miền truy vấn phải thay đổi theo điều kiện ấy. Không giữ quy tắc đầu mút đóng cho một bài loại điểm chạm.

### Tọa độ trùng không có nghĩa cùng đối tượng

Hai đoạn ngang khác nhau có thể nằm cùng một tung độ. Nếu bài đếm giao theo từng cặp đoạn, cấu trúc chỉ lưu một tập tung độ phân biệt có thể làm mất số lượng. Cần giữ tần suất hoặc danh tính theo thao tác được yêu cầu.

Tương tự, hai truy vấn dọc có thể ở cùng x nhưng là hai đối tượng riêng. Gom tọa độ không có nghĩa gộp chúng thành một câu hỏi nếu đầu ra cần kết quả riêng hoặc đếm theo từng cặp.

Quy tắc thứ tự giúp đưa đúng đối tượng vào trạng thái; cấu trúc lưu trạng thái còn phải giữ đúng thông tin và cách đếm. Đây là hai phần riêng của tính đúng.

## 17. Nén tọa độ vẫn phải giữ các sự kiện bằng nhau cùng nhóm

Nén tọa độ theo thứ tự gán cùng một hạng cho những tọa độ bằng nhau. Điều này thuận tiện để gom nhóm hoặc dùng cấu trúc đếm.

Nhưng hạng nén không tạo khoảng cách thật. Nếu x = 1 và x = 1000000 được nén thành 0 và 1, độ dài giữa hai sự kiện vẫn là 999999, không phải 1.

Với độ dài hợp, phải dùng chênh lệch tọa độ gốc khi cộng các khoảng. Với truy vấn số đối tượng, chỉ thứ tự và bằng nhau có thể đã đủ cho phần xử lý tương ứng.

Cũng không nên tách hai sự kiện cùng tọa độ thành hai hạng khác nhau chỉ để tránh xử lý hòa. Điều đó tạo ra một thứ tự không được đề định nghĩa và có thể tạo một khoảng giả nếu hạng được dùng làm chiều dài.

Một khóa `(tọa độ, giai đoạn)` có thể biểu diễn thứ tự xử lý logic trong cùng điểm, nhưng giai đoạn không phải một độ dịch chuyển vật lý. Không trừ các khóa tổng hợp rồi coi là khoảng cách trên trục.

## 18. Ca kiểm thử phân biệt các quy ước

Bảng dưới dùng cùng các cặp đầu mút nhưng thay cách hiểu theo hai loại đoạn. Độ dài hợp xét theo hình học thực, nên việc thêm hoặc bỏ các đầu mút đơn lẻ không đổi độ dài.

| Các cặp đầu mút | Max nếu đóng | Max nếu nửa mở | Độ dài hợp |
| --- | --- | --- | --- |
| Không có | 0 | 0 | 0 |
| `(2,2)` | 1 | 0 | 0 |
| `(1,3)`, `(3,5)` | 2 | 1 | 4 |
| `(1,3)`, `(3,5)`, `(3,3)` | 3 | 1 | 4 |
| `(1,5)` lặp hai lần | 2 | 2 | 4 |
| `(-3,-1)`, `(-1,2)` | 2 | 1 | 5 |
| `(1,2)`, `(4,6)` | 1 | 1 | 3 |

Các ký hiệu `(l,r)` trong cột đầu chỉ là cách ghi cặp tọa độ của dữ liệu, không quy định đoạn mở. Hai cột max mới cho biết cách diễn giải. Khi tạo tệp thật, lưu từng cặp số theo định dạng bài đã chọn.

### Ca nhiều sự kiện ở một điểm

Tạo nhiều đoạn kết thúc tại x, nhiều đoạn bắt đầu tại x và một số `[x,x]` khi bài đóng cho phép. Tính trực tiếp số đoạn chứa x. Ca này làm sự khác biệt giữa “trạng thái tại điểm” và “delta sau nhóm” rõ hơn dữ liệu có ít điểm chạm.

### Hoán vị đầu vào

Giữ nguyên tập đoạn nhưng đảo thứ tự dòng hoặc xáo trộn. Kết quả phải giữ nguyên nếu đặc tả không dùng thứ tự nhập như một quy tắc khác. Phép thử phát hiện việc dựa vào thứ tự các sự kiện hòa khi chỉ dùng sắp ổn định.

### Dịch toàn bộ tọa độ

Cộng cùng một hằng số vào mọi đầu mút và điểm truy vấn, trong phạm vi hợp lệ, giữ các quan hệ chứa, mức chồng và độ dài hợp. Nếu kết quả đổi, xem tọa độ giả khởi tạo, kiểu số và việc dùng giá trị tuyệt đối thay vì khoảng cách.

## 19. Nguồn đối chiếu đơn giản trên miền nhỏ

### Max đoạn đóng

Với các đoạn đóng hữu hạn, nếu có một vùng chồng nhau không rỗng thì có một điểm đầu mút thuộc vùng ấy, chẳng hạn đầu trái lớn nhất trong các đoạn cùng phủ. Vì vậy có thể thử mọi đầu mút trên dữ liệu nhỏ:

```python
def closed_overlap_reference(intervals):
    coordinates = {x for left, right in intervals for x in (left, right)}
    best = 0
    for x in coordinates:
        count = sum(left <= x <= right for left, right in intervals)
        best = max(best, count)
    return best
```

Bản này không xử lý chuỗi sự kiện cùng tọa độ mà trực tiếp kiểm tra định nghĩa chứa điểm. Thời gian có thể O(n²), phù hợp n nhỏ để đối chiếu.

### Độ dài hợp với đầu mút nguyên nhỏ

Nếu mọi đầu mút là số nguyên trong một khoảng nhỏ, mỗi ô đơn vị `[x,x+1)` hoặc được phủ đầy hoặc không. Có thể kiểm tra từng ô:

```python
def union_length_reference(intervals):
    if not intervals:
        return 0
    smallest = min(left for left, right in intervals)
    largest = max(right for left, right in intervals)

    length = 0
    for x in range(smallest, largest):
        if any(left <= x < right for left, right in intervals):
            length += 1
    return length
```

Hàm dùng định nghĩa nửa mở và cả khoảng tọa độ nhỏ. Không chạy trên miền tới 10^12 vì số ô đơn vị quá lớn. Đây là bản chậm cho đối chiếu, không phải lời giải thay thế cho giới hạn lớn.

Với bài đoạn mở và truy vấn trên trục thực, chỉ thử đầu mút có thể bỏ những vùng tồn tại giữa đầu mút. Có thể dùng thêm điểm giữa các tọa độ khác nhau cho miền nhỏ. Nếu muốn tránh số thực, dùng tọa độ nhân đôi để biểu diễn cả đầu mút và trung điểm nửa đơn vị một cách nguyên chính xác.

Nguồn đối chiếu phải dùng cùng quy ước với bài cần kiểm tra. So bản đóng với bản nửa mở rồi thấy lệch ở điểm chạm là một khác biệt đặc tả, chưa phải lỗi cài đặt.

## 20. Đọc dấu hiệu lỗi theo trạng thái quan sát

| Biểu hiện | Giả thuyết cần kiểm tra |
| --- | --- |
| Max nửa mở tăng khi hai đoạn chỉ chạm | Có thể START được quan sát trước END |
| Max đóng bỏ mức chồng ở một điểm | Có thể gộp delta rồi chỉ quan sát sau khi bỏ END |
| Đoạn đơn điểm đóng không được tính | Bỏ đoạn rỗng theo quy ước sai hoặc xóa trước khi hỏi |
| Active âm sau một nhóm hợp lệ | Tạo thiếu START, sai END hoặc trộn miền đầu mút |
| Độ dài hợp sai ở khoảng đầu hoặc cuối | Thứ tự cộng độ dài và cập nhật trạng thái không khớp |
| Độ dài nhân theo số lần chồng | Đã cộng active×dx thay vì chỉ dx khi active dương |
| Đổi thứ tự nhập thì đáp án đổi | Thứ tự hòa chưa được định nghĩa hoặc trạng thái tạm bị quan sát |
| Nén tọa độ làm độ dài thay đổi | Dùng chênh lệch hạng thay khoảng cách gốc |

Một số đếm âm **giữa các cập nhật tạm** không nhất thiết có cùng ý nghĩa như âm sau một giai đoạn vật lý. Điều quan trọng là bạn có chủ động tạo và bỏ qua các trạng thái tạm ấy theo một thiết kế đúng không. Trong mã nên ưu tiên nhóm rõ ràng để không cần diễn giải những trạng thái dễ gây nhầm.

Nếu sai, thu nhỏ xuống vài đoạn cùng một tọa độ. In các cột:

```text
x | trạng thái trước | số bắt đầu | số kết thúc | tại x | sau x | đáp án
```

Ghi bảng này trong chế độ tìm lỗi, không trộn vào đầu ra nộp. Tìm giai đoạn đầu tiên lệch khỏi định nghĩa sẽ chỉ đúng phần cần sửa hơn việc đổi ưu tiên rồi chạy lại ngẫu nhiên.

## 21. Quy trình suy thứ tự cho một bài quét mới

1. Định nghĩa chính xác đối tượng hoạt động trước, tại và sau tọa độ.
2. Ghi quy tắc đầu mút, tính đồng thời và việc điểm chạm có được tính không.
3. Xác định đáp án là giá trị tại điểm hay đóng góp trên khoảng.
4. Chọn các giai đoạn cập nhật và vị trí QUERY hoặc lấy đáp án.
5. Quyết định xử lý từng sự kiện theo ưu tiên hay gom cả nhóm.
6. Kiểm tra trường hợp rỗng, đơn điểm, sự kiện trùng và đối tượng trùng tọa độ.
7. Xây comparator nghiêm ngặt và khóa phụ chỉ khi thật sự cần.
8. Tính tài nguyên theo tổng số sự kiện và cấu trúc trạng thái.
9. Đối chiếu trên miền nhỏ, đặc biệt bằng hoán vị thứ tự đầu vào.

Một ghi chú cho max đoạn đóng:

```text
Trước x: active của khoảng trái.
Tại x: giữ END cũ, thêm mọi START.
Quan sát: sau toàn bộ START và trước mọi END.
Sau x: bỏ mọi END.
Đoạn l=r: có mặt đúng lúc quan sát tại x.
```

Một ghi chú cho độ dài hợp:

```text
Trạng thái cũ áp dụng cho khoảng [previous,x).
Cộng dx nếu trạng thái cũ có phủ.
Gộp delta tại x để chuẩn bị khoảng sau.
Không dùng trạng thái tạm trong nhóm để tạo độ dài.
```

Viết hai bản riêng giúp tránh biến một quy tắc đúng ở bài thứ nhất thành lỗi ở bài thứ hai.

## 22. Bài tập tự kiểm tra

### Đề bài

**Bài 1 — Điểm chạm.** Với hai cặp đầu mút `(1,3)` và `(3,5)`, max chồng nhau là bao nhiêu nếu hiểu đoạn đóng, và bao nhiêu nếu hiểu nửa mở? Độ dài hợp thực có đổi không?

**Bài 2 — Đơn điểm.** `[3,3]` và `[3,3)` khác nhau thế nào? Trong max đoạn đóng, sự kiện bắt đầu và kết thúc của đoạn đơn điểm phải được đặt quanh vị trí quan sát ra sao?

**Bài 3 — Delta tổng.** Ở x = 3 của ví dụ ba đoạn `[1,3]`, `[3,5]`, `[3,3]`, số START và END cùng bằng 2. Vì sao delta tổng 0 không cho biết đúng mức chồng tại x?

**Bài 4 — Độ dài.** Khi active mô tả khoảng `[previous,x)`, phải cộng độ dài trước hay sau khi áp sự kiện ở x? Với `[1,4)`, dùng trạng thái sau END tại 4 cho khoảng bên trái sẽ bỏ phần nào?

**Bài 5 — Ổn định.** Sắp ổn định chỉ theo x có tự đưa START trước QUERY trước END cho đoạn đóng không? Nếu thứ tự nhập đổi mà đáp án đổi, bạn nên kiểm tra điều gì?

**Bài 6 — Truy vấn hỗn hợp.** Có đầu mút mở và đóng, QUERY cần số đối tượng chứa đúng x. Các đoạn kết thúc mở và bắt đầu đóng phải được xử lý trước hay sau QUERY? Các đoạn kết thúc đóng và bắt đầu mở thì sao?

**Bài 7 — Trạng thái tạm.** Mọi tác động trong một giai đoạn là đồng thời, có trọng số âm và dương. Có thể lấy max sau mỗi lần cộng một tác động rồi coi đó là trạng thái thật không? Vì sao tính giao hoán của tổng chưa đủ?

**Bài 8 — Nén.** Tọa độ 1 và 1000000 được nén thành 0 và 1. Khoảng cách cần cộng khi tính độ dài là bao nhiêu? Khóa giai đoạn trong cùng x có tạo độ dài vật lý không?

**Bài 9 — Tần suất.** Hai đoạn ngang khác nhau cùng tung độ đang hoạt động, một truy vấn dọc cắt cả hai và bài đếm theo cặp đoạn. Chỉ lưu tung độ trong `set` có đủ không? Thông tin nào bị mất?

**Bài 10 — Kiểm thử.** Nêu hai ca nhỏ phân biệt thứ tự START/END và một phép biến đổi đầu vào không được làm đổi đáp án của hai bài minh họa.

### Gợi ý tự đối chiếu

1. Đóng cho max 2 tại 3; nửa mở cho max 1. Độ dài hợp đều là 4 vì điểm đơn lẻ không tạo thêm độ dài thực.
2. Đoạn đóng chứa điểm 3, nửa mở rỗng. Với đóng, thêm trước quan sát và bỏ sau quan sát để tính đúng một lần tại điểm.
3. Trạng thái trước là 1; thêm hai START tạo 3 tại x, rồi bỏ hai END trở lại 1. Delta chỉ mô tả trạng thái sau nhóm, không chứa giá trị ở giữa hai giai đoạn.
4. Cộng trước. Sau END tại 4 active đã về 0, không còn mô tả khoảng `[1,4)` dài 3 mà đoạn đã phủ.
5. Không. Nó chỉ giữ thứ tự nhập khi khóa bằng, không tạo ưu tiên ngữ nghĩa. Xem cách gán loại, vị trí QUERY và việc quan sát trạng thái tạm.
6. Bỏ END mở và thêm START đóng trước QUERY. Giữ END đóng qua QUERY rồi bỏ; START mở chỉ thêm sau QUERY. Loại các đoạn rỗng theo định nghĩa trước.
7. Không. Các tổng tạm có thể không tương ứng trạng thái nào của bài và phụ thuộc thứ tự cộng. Cần gom đủ giai đoạn rồi mới quan sát tại thời điểm được định nghĩa.
8. Khoảng cách là 999999. Giai đoạn là thứ tự logic tại cùng điểm, không phải một độ dịch chuyển để cộng chiều dài.
9. Không, set gộp cùng tung độ thành một giá trị. Cần giữ số lượng hoặc danh tính phù hợp để đếm cả hai cặp giao.
10. Có thể dùng hai đoạn chạm ở 3 và một đoạn đơn điểm tại 3. Hoán vị các dòng hoặc dịch mọi tọa độ cùng lượng trong miền hợp lệ phải giữ mức chồng và độ dài hợp tương ứng.

Thứ tự sự kiện bằng tọa độ phải được suy từ trạng thái mà bài cần quan sát. Hãy phân biệt điểm với khoảng, đầu mút mở với đóng và cập nhật đồng thời với ưu tiên thật sự. Gộp sự kiện hoặc đặt ưu tiên rõ ràng giúp chương trình chỉ dùng những trạng thái có ý nghĩa, từ đó giữ đúng cả đáp án lẫn chứng minh của phép quét.