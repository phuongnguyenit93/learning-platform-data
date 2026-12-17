# Giải bài chọn đoạn, xếp lịch và ghép cặp theo thứ tự

Nhiều bài tham lam bắt đầu bằng sắp xếp, nhưng không có một thứ tự đúng cho mọi mục tiêu. Chọn nhiều hoạt động nhất cần ưu tiên thời điểm kết thúc sớm. Xếp mọi hoạt động vào ít phòng nhất cần xét thời điểm bắt đầu và phòng rảnh sớm. Ghép mỗi chuyến nhiều nhất hai đối tượng dưới một sức chứa lại cần quan hệ giữa phần tử nhẹ nhất và nặng nhất.

Điều quyết định không phải tên kỹ thuật “sắp rồi quét”, mà là một chứng minh cho quyết định không quay lại. Bài học tách các mô hình dễ bị nhầm lẫn, giải thích quy tắc tương ứng và chỉ ra khi nào một thay đổi đặc tả làm tham lam cũ không còn đúng.

## 1. Đọc mục tiêu trước khi chọn thứ tự

| Mục tiêu | Có được bỏ đối tượng không? | Quy tắc sẽ xét |
|---|---|---|
| Chọn nhiều đoạn không giao nhau nhất | Có | Kết thúc sớm nhất |
| Xếp mọi đoạn vào ít phòng nhất | Không | Bắt đầu tăng dần, dùng phòng rảnh sớm |
| Ghép chở tất cả, mỗi chuyến tối đa hai người | Không | Xử lý nặng nhất, thử ghép với nhẹ nhất |
| Ghép yêu cầu với tài nguyên một-một | Có thể có đối tượng không được ghép | Xét yêu cầu và tài nguyên tăng dần theo ngưỡng |

Cần đọc thêm:

- Các đối tượng có cùng giá trị hay trọng số lợi ích khác nhau?
- Đầu mút có được chạm nhau không?
- Thứ tự có được thay đổi tự do không?
- Mỗi nhóm chứa tối đa hai đối tượng hay nhiều hơn?
- Đầu ra chỉ cần giá trị tối ưu hay cả nghiệm cụ thể?

Một câu trả lời khác có thể đổi toàn bộ thuật toán. Không suy ra từ việc dữ liệu là các đoạn rằng luôn sắp theo đầu trái hoặc luôn sắp theo độ dài.

## 2. Quy ước đầu mút phải nhất quán

Trong hai bài lịch đầu tiên, mỗi hoạt động là đoạn nửa mở:

```text
[start,end), với start < end
```

Một hoạt động kết thúc tại `t`, hoạt động khác bắt đầu tại `t` có thể dùng liên tiếp cùng một phòng. Hai đoạn `[1,3)` và `[3,5)` không giao nhau.

Điều kiện nối hoạt động sau là:

```text
next_start ≥ current_end
```

Nếu đề coi cả hai đầu đều bị chiếm, hoặc yêu cầu một khoảng nghỉ, điều kiện phải thay theo đặc tả. Ví dụ, với đoạn đóng và không cho dùng chung điểm biên, có thể cần `next_start > current_end`.

Không tự cộng `1` vào thời điểm thực để chuyển đổi nếu đó là một miền liên tục. Nếu dùng thời gian nguyên và phép chuyển đầu mút, phải kiểm tra ý nghĩa cùng giới hạn số học.

Bài dùng `start < end` để tránh các hoạt động rỗng có quy tắc đặc biệt. Khi đề cho thời lượng bằng `0`, cần xác định nó chiếm tài nguyên và được tính như thế nào trước khi áp các chứng minh hiện tại.

## 3. Chọn số lượng đoạn không giao nhau lớn nhất

### Đặc tả

Cho `n` đoạn, được chọn một số đoạn sao cho chúng đôi một không giao nhau. Mỗi đoạn được tính lợi ích bằng `1`. Cần tối đa số đoạn chọn.

Giới hạn minh họa:

```text
0 ≤ n ≤ 200000
-10⁹ ≤ start < end ≤ 10⁹
```

Các đoạn trùng tọa độ nhưng có chỉ số khác nhau vẫn là các đối tượng riêng. Tuy vậy, với thời lượng dương, không thể chọn đồng thời hai bản sao trùng nhau.

### Thuật toán

1. Sắp đoạn theo `end` tăng dần.
2. Duyệt theo thứ tự đó.
3. Chọn một đoạn nếu chưa chọn gì hoặc nó bắt đầu không trước thời điểm kết thúc đoạn đã chọn gần nhất.

Ý tưởng là sau khi chọn một hoạt động, kết thúc sớm để để lại nhiều cơ hội nhất cho phần còn lại.

Chỉ phát biểu trực giác này chưa đủ. Cần chứng minh có thể sửa một nghiệm tối ưu để dùng đúng lựa chọn tham lam mà không giảm số đoạn.

## 4. Chứng minh trao đổi cho kết thúc sớm nhất

Gọi `g` là một đoạn có kết thúc sớm nhất trong bài toán hiện tại. Lấy một nghiệm tối ưu `O`, sắp các đoạn của nó theo thứ tự thời gian, và gọi đoạn đầu là `o`.

Vì `g` kết thúc sớm nhất:

```text
end(g) ≤ end(o)
```

Thay `o` bằng `g` trong `O`:

- Mọi đoạn còn lại của `O` bắt đầu không trước `end(o)`.
- Do `end(g) ≤ end(o)`, chúng cũng bắt đầu không trước `end(g)`.
- Các đoạn còn lại vẫn tương thích với `g` và với nhau.
- Số lượng đoạn không đổi.

Vì vậy tồn tại một nghiệm tối ưu bắt đầu bằng `g`.

Sau khi chọn `g`, chỉ còn bài toán chọn tối đa các đoạn bắt đầu từ `end(g)` trở đi. Áp cùng lập luận cho bài toán con và quy nạp theo số đoạn còn lại, thuật toán tham lam cho số lượng tối ưu.

Chứng minh này dựa vào mọi đoạn có lợi ích như nhau và mục tiêu là số lượng. Nó không bảo đảm tối ưu tổng trọng số nếu các đoạn có lợi ích khác nhau.

### Khi bằng thời điểm kết thúc

Nếu hai đoạn có cùng `end`, chọn một đoạn tương thích bất kỳ trong số đó đều để lại cùng cận thời gian cho tương lai. Có thể thêm đầu trái hoặc chỉ số để tạo thứ tự xác định, nhưng quy tắc hòa không cần thay đổi mục tiêu chính.

Nếu đề yêu cầu nghiệm có một quy tắc thứ tự riêng, phải chứng minh thêm cách hòa đáp ứng quy tắc đó; một nghiệm tối ưu bất kỳ chưa chắc đủ.

## 5. Cài đặt C++17 và giữ chỉ số gốc

Đầu vào gồm `n`, tiếp theo là `n` cặp `start end`. Ví dụ giao diện cục bộ yêu cầu in số đoạn và danh sách chỉ số một gốc theo thứ tự được chọn.

```cpp
#include <algorithm>
#include <iostream>
#include <vector>
using namespace std;

struct Interval {
    long long start;
    long long end;
    int id;
};

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n;
    cin >> n;
    vector<Interval> intervals(n);
    for (int i = 0; i < n; ++i) {
        cin >> intervals[i].start >> intervals[i].end;
        intervals[i].id = i + 1;
    }

    sort(intervals.begin(), intervals.end(),
         [](const Interval& first, const Interval& second) {
        if (first.end != second.end) return first.end < second.end;
        if (first.start != second.start) return first.start < second.start;
        return first.id < second.id;
    });

    bool has_last = false;
    long long last_end = 0;
    vector<int> chosen;

    for (const Interval& interval : intervals) {
        if (!has_last || interval.start >= last_end) {
            chosen.push_back(interval.id);
            last_end = interval.end;
            has_last = true;
        }
    }

    cout << chosen.size() << '\n';
    for (int i = 0; i < static_cast<int>(chosen.size()); ++i) {
        if (i) cout << ' ';
        cout << chosen[i];
    }
    cout << '\n';
}
```

`has_last` tách việc chưa có đoạn trước khỏi một thời điểm thật. Không dùng `last_end = 0` như cận mặc định rồi bỏ các đoạn có thời gian âm hợp lệ.

Comparator dùng các dấu `<` nghiêm ngặt theo các khóa, không viết `<=` để xử lý bằng nhau. Truyền một quan hệ so sánh không hợp lệ cho sắp xếp có thể làm mã không còn đúng theo hợp đồng thư viện.

Sắp tốn `O(n log n)`, quét `O(n)`, dữ liệu và danh sách nghiệm dùng `O(n)` bộ nhớ. Nếu chỉ cần số lượng, có thể thay danh sách `chosen` bằng một bộ đếm, nhưng vẫn cần dữ liệu để sắp theo cách đang dùng.

### Ca tự đối chiếu

```text
6
1 4
2 3
3 5
4 7
5 6
6 8
```

Có thể chọn các chỉ số `2,3,5,6`, tương ứng `[2,3)`, `[3,5)`, `[5,6)`, `[6,8)`, tổng `4` đoạn. Mã trên tạo một nghiệm tối ưu theo quy tắc hòa của nó.

Đây là ca để tự chạy, không phải báo cáo chương trình đã được thực thi hoặc chấm trực tuyến.

## 6. Vì sao các tiêu chí khác có thể sai?

### Bắt đầu sớm nhất

Với `[0,100)`, `[1,2)`, `[2,3)`, chọn bắt đầu sớm nhất lấy đoạn dài đầu và chỉ có `1` đoạn. Có thể bỏ nó để chọn hai đoạn sau.

### Thời lượng ngắn nhất

Với:

```text
[0,3), [3,6), [2,4)
```

đoạn `[2,4)` ngắn nhất nhưng giao với cả hai đoạn còn lại. Chọn nó trước chỉ đạt `1`, trong khi chọn `[0,3)`, `[3,6)` đạt `2`.

Không thể thay “kết thúc sớm” bằng “chiếm ít thời gian” mà giữ nguyên chứng minh trao đổi. Đoạn ngắn có thể nằm ở vị trí chặn hai cơ hội khác.

### Có trọng số lợi ích

Hai đoạn `[0,1)`, `[1,2)` có lợi ích `1` mỗi đoạn, đoạn `[0,2)` có lợi ích `100`. Kết thúc sớm có thể lấy hai đoạn ngắn với tổng `2`, trong khi một đoạn dài cho `100`.

Bài tối đa tổng trọng số cần một mô hình khác, chẳng hạn quy hoạch động theo thứ tự thời gian và tìm đoạn trước tương thích. Kỹ thuật sắp vẫn hữu ích, nhưng lựa chọn tham lam theo số lượng không còn giải đúng mục tiêu.

## 7. Xếp tất cả hoạt động vào ít phòng nhất

Bây giờ không được bỏ hoạt động nào. Mỗi phòng xử lý các đoạn không giao nhau theo cùng quy ước nửa mở. Cần dùng ít phòng nhất và có thể cần gán phòng cho từng hoạt động.

Mục tiêu khác bài chọn đoạn: không thể chỉ lấy một lịch lớn nhất rồi bỏ các đoạn còn lại.

### Thuật toán

1. Sắp hoạt động theo `start` tăng dần.
2. Giữ min-heap các cặp `(thời điểm phòng rảnh, mã phòng)`.
3. Với hoạt động hiện tại `[start,end)`:
   - Nếu phòng rảnh sớm nhất có thời điểm `≤ start`, dùng lại phòng đó.
   - Nếu phòng rảnh sớm nhất vẫn sau `start`, mở phòng mới.
4. Đưa thời điểm rảnh mới của phòng được chọn thành `end`.

Một heap theo thiết kế này giữ đúng một mục cho mỗi phòng đã tạo. Nếu dùng lại, lấy mục cũ ra rồi thêm mục mới, không để hai thời điểm của cùng một phòng cùng tồn tại ngoài ý định.

### Chứng minh tối ưu khi phải mở phòng

Giả sử đã có `r` phòng. Nếu ngay cả phòng rảnh sớm nhất cũng bận sau `start`, mọi phòng hiện có đều đang có một hoạt động kết thúc sau `start`.

Vì các hoạt động được xét theo đầu trái tăng, những hoạt động đó đã bắt đầu không sau thời điểm hiện tại. Chúng cùng với hoạt động mới tạo `r + 1` hoạt động đồng thời chứa thời điểm `start` theo quy ước nửa mở.

Bất kỳ cách xếp nào cũng cần ít nhất `r + 1` phòng cho các hoạt động đồng thời này. Mở phòng mới vì vậy là bắt buộc theo một cận dưới, không phải quyết định tùy ý làm tăng đáp án.

Nếu một phòng đã rảnh, dùng lại không tăng số phòng. Mỗi lần tạo phòng mới đều đạt một cận dưới cần thiết, nên số phòng cuối là tối thiểu.

## 8. Mẫu cài đặt phân phòng

Đoạn này giả sử `intervals` có các trường như ở chương trình trước, các `id` từ `1` đến `n`:

```cpp
sort(intervals.begin(), intervals.end(),
     [](const Interval& first, const Interval& second) {
    if (first.start != second.start) return first.start < second.start;
    if (first.end != second.end) return first.end < second.end;
    return first.id < second.id;
});

using RoomState = pair<long long, int>;
priority_queue<RoomState, vector<RoomState>, greater<RoomState>> rooms;
vector<int> room_of(n + 1);
int room_count = 0;

for (const Interval& interval : intervals) {
    int room;
    if (!rooms.empty() && rooms.top().first <= interval.start) {
        room = rooms.top().second;
        rooms.pop();
    } else {
        room = ++room_count;
    }

    room_of[interval.id] = room;
    rooms.push({interval.end, room});
}
```

Cần các header như `<queue>`, `<functional>`, `<utility>` bên cạnh dữ liệu và phần đọc xuất trong bộ gọi.

Ví dụ:

```text
[1,4), [2,3), [3,5), [5,6)
```

Cần tối thiểu `2` phòng. Hoạt động `[2,3)` và `[3,5)` có thể cùng một phòng vì chạm biên được phép.

### Đừng trộn hai ý nghĩa heap

Một cách khác để chỉ đếm mức chồng lấn là giữ **các hoạt động còn đang chạy**, bỏ mọi hoạt động kết thúc trước hoặc đúng đầu mới, rồi thêm hoạt động hiện tại và lấy kích thước lớn nhất.

Heap đó có thể có kích thước giảm. Heap phân phòng ở mẫu trên giữ một mục cho mỗi phòng đã tạo, kể cả một phòng đang rảnh, nên kích thước không giảm theo cùng cách.

Cả hai ý tưởng có thể đúng với mục đích của chúng, nhưng không được dùng kích thước hoặc quy tắc xóa của cách này để diễn giải cách kia mà không đổi bất biến.

Thời gian phân phòng là `O(n log n)`, bộ nhớ `O(n)`. Các sự kiện cùng thời điểm phải giữ đúng luật chạm biên: với đoạn nửa mở, một hoạt động kết thúc tại `t` không chiếm phòng cho hoạt động bắt đầu tại `t`.

## 9. Ghép cặp dưới sức chứa: xử lý phần tử nặng nhất

### Đặc tả

Có `n` người, trọng lượng nguyên dương `w[i]`. Mỗi chuyến chở tối đa hai người và tổng trọng lượng không vượt sức chứa `C`. Mọi người phải được chở. Tìm số chuyến ít nhất.

Giả sử:

```text
0 ≤ n ≤ 200000
1 ≤ w[i] ≤ C ≤ 10⁹
```

Sắp trọng lượng tăng dần. Dùng hai con trỏ ở người nhẹ nhất và nặng nhất chưa xử lý.

- Nếu hai người khác nhau và ghép được, đưa cả hai đi.
- Nếu không, đưa người nặng nhất đi một mình.
- Mỗi bước dùng đúng một chuyến, luôn bỏ người nặng nhất khỏi tập chưa xử lý.

```cpp
int minimum_trips(vector<long long> weights, long long capacity) {
    sort(weights.begin(), weights.end());
    int left = 0;
    int right = static_cast<int>(weights.size()) - 1;
    int trips = 0;

    while (left <= right) {
        if (left < right && weights[left] + weights[right] <= capacity) {
            ++left;
        }
        --right;
        ++trips;
    }
    return trips;
}
```

Tham số theo giá trị tạo bản riêng để sắp, giữ dữ liệu ngoài nếu bộ gọi cần. Nếu muốn sắp tại chỗ, đổi hợp đồng rõ ràng và tính lại các bản sao thực sự giữ.

Với `[3,2,2,1]`, `C = 3`, có thể đi `3` một mình, `2+1`, `2` một mình, tổng `3` chuyến.

## 10. Chứng minh ghép nặng nhất với nhẹ nhất

Gọi người nặng nhất còn lại là `h`, nhẹ nhất là `l`.

### Nếu h+l vượt sức chứa

Mọi người khác đều không nhẹ hơn `l`. Vì thế `h` không ghép được với bất kỳ người nào. Một chuyến riêng cho `h` là bắt buộc trong mọi nghiệm.

### Nếu h+l không vượt sức chứa

Ta chứng minh tồn tại một nghiệm tối ưu có ghép `h` với `l`.

Lấy một cách chở tối ưu:

- Nếu hai người đã cùng chuyến, không cần đổi.
- Nếu một người đi riêng và người kia ghép với ai đó, có thể ghép `h,l` và để người bạn cũ đi riêng, không tăng số chuyến.
- Nếu cả hai đi riêng, ghép chúng làm giảm số chuyến; vì vậy một nghiệm tối ưu không cần giữ tình huống đó khi ghép được.
- Nếu `h` ghép với `x`, `l` ghép với `y`, thay hai cặp bằng `(h,l)` và `(x,y)`.

Cặp `(h,l)` hợp lệ theo điều kiện. Vì `h` là nặng nhất, `y ≤ h`; từ tính hợp lệ cặp cũ `(h,x)`:

```text
x + y ≤ x + h ≤ C
```

nên cặp `(x,y)` cũng hợp lệ. Số chuyến không đổi.

Do đó có thể cố định cặp tham lam mà không mất tối ưu. Loại những người vừa xử lý rồi quy nạp trên số người còn lại cho thuật toán đúng.

### Giả thiết tối đa hai người là thiết yếu

Nếu mỗi chuyến có thể chứa nhiều hơn hai người, hai con trỏ ghép một nhẹ nhất với một nặng nhất không tự tối ưu được việc chia mọi nhóm. Cấu trúc trao đổi hai cặp trên không còn bao phủ các nhóm nhiều phần tử.

Nếu có người nặng hơn `C`, tiền điều kiện của ví dụ bị vi phạm và bài có thể không có cách chở. Một API tổng quát phải phát hiện hoặc trả kết quả theo hợp đồng, không tự đưa người đó đi riêng như thể chuyến hợp lệ.

## 11. Ghép theo ngưỡng một-một: một mô hình khác

Cho các yêu cầu `need[i]` và các tài nguyên có khả năng `capacity[j]`. Một tài nguyên chỉ phục vụ một yêu cầu, hợp lệ khi khả năng không nhỏ hơn yêu cầu. Cần tối đa số cặp.

Sắp cả hai dãy tăng dần, xét yêu cầu nhỏ nhất chưa được phục vụ và tài nguyên nhỏ nhất chưa dùng:

- Nếu tài nguyên chưa đủ, bỏ tài nguyên đó: nó không đủ cho bất kỳ yêu cầu còn lại nào lớn hơn.
- Nếu đủ, ghép hai đối tượng rồi chuyển cả hai con trỏ.

Phép ghép nhỏ nhất đủ dùng là an toàn: nếu một nghiệm tối ưu dùng tài nguyên này cho yêu cầu khó hơn còn yêu cầu hiện tại dùng tài nguyên lớn hơn, có thể đổi hai tài nguyên mà vẫn hợp lệ. Nếu một trong hai chưa được ghép, có thể sửa tương ứng mà không giảm số cặp.

Ví dụ:

```text
need = [2,4,5]
capacity = [1,3,5]
```

Bỏ tài nguyên `1`, ghép yêu cầu `2` với `3`, yêu cầu `4` với `5`, được `2` cặp. Không thể đủ ba vì tài nguyên `1` không phục vụ được yêu cầu nào.

Mô hình này không phải bài ghép hai trọng lượng có tổng không quá sức chứa. Một bài có điều kiện `resource ≥ need`, bài kia có `weight1 + weight2 ≤ C`; cùng dùng hai con trỏ nhưng hướng quyết định và chứng minh khác nhau.

Nếu tính hợp lệ còn phụ thuộc một quan hệ tùy ý giữa từng cặp ngoài ngưỡng, sắp theo một số có thể chưa đủ. Không tự dùng quy tắc này cho bài ghép tổng quát chưa có cấu trúc thứ tự tương ứng.

## 12. Các bài cùng dữ liệu nhưng khác mục tiêu

Có thể dùng cùng các đoạn thời gian cho những câu hỏi khác:

| Câu hỏi | Điều cần giữ |
|---|---|
| Chọn nhiều đoạn nhất | Một lịch không giao nhau, có quyền bỏ đoạn |
| Tối đa tổng lợi ích | Lợi ích và quan hệ tương thích, không chỉ số lượng |
| Xếp tất cả vào ít phòng | Mọi đoạn đều phải được gán phòng |
| Tìm số người có mặt lớn nhất | Sự kiện vào, ra và mức đang hoạt động |
| Chọn đoạn phủ một miền | Vị trí đang phủ và đoạn vươn xa nhất trong các ứng viên phù hợp |

Một chứng minh tham lam không tự chuyển qua hàng khác của bảng. Tên biến hoặc cấu trúc sắp có thể giống nhau, nhưng một bước đổi mục tiêu làm thay điều cần bảo toàn.

Tương tự, ghép “ít chuyến nhất”, “nhiều cặp nhất”, “tổng chênh lệch nhỏ nhất” và “phục vụ nhiều yêu cầu nhất” là những mục tiêu khác. Cần viết câu hỏi quyết định hoặc phép trao đổi riêng trước khi cài đặt.

## 13. Kiểm thử bằng vét cạn trên miền nhỏ

### Chọn đoạn

Với ít đoạn, duyệt mọi tập chỉ số. Với mỗi tập, sắp theo thời gian và kiểm tra các đoạn liên tiếp không giao nhau theo đúng quy ước. Giữ số lượng lớn nhất.

So với tham lam về giá trị tối ưu và kiểm tra chính các chỉ số nó trả:

- Chỉ số hợp lệ, không lặp.
- Các đoạn đã chọn tương thích.
- Số lượng đạt oracle.

Không buộc cùng danh sách nếu có nhiều nghiệm tối ưu.

### Phân phòng

Trên ca nhỏ có thể thử các cách gán hoặc dùng cận chồng lấn tính trực tiếp tại những thời điểm cần thiết. Validator cần xác nhận mọi hoạt động được gán đúng một phòng và trong mỗi phòng không có giao nhau.

Chỉ kiểm tra số phòng bằng đáp án mà không xem cách gán chưa đủ. Chỉ kiểm tra cách gán hợp lệ mà không xem tối thiểu cũng chưa đủ nếu đề yêu cầu tối ưu.

### Ghép chuyến tối đa hai người

Oracle chọn một người chưa xử lý, thử cho đi riêng hoặc ghép với từng người còn lại phù hợp, rồi lấy ít chuyến nhất. Với số người nhỏ, cách này có thể đối chiếu quy tắc hai đầu.

Ca có nhiều trọng lượng bằng nhau, sức chứa đúng bằng tổng cặp và một người không ghép được với ai giúp kiểm tra dấu biên cùng việc mỗi người được dùng đúng một lần.

## 14. Bộ ca nhắm vào các giả thiết

| Nhóm | Ca cần thử |
|---|---|
| Biên thời gian | Đoạn kết thúc đúng lúc đoạn khác bắt đầu |
| Thời điểm âm | Không dùng sentinel `0` sai cho lịch đầu |
| Đoạn trùng | Không chọn chồng hoặc gán thiếu đối tượng |
| Nhiều đoạn cùng đầu/kết thúc | Comparator và quy tắc hòa |
| Dãy rỗng theo miền bài | Số lượng hoặc chuyến bằng `0` |
| Phân phòng | Nhiều đoạn đồng thời, nhiều phòng rảnh cùng lúc |
| Ghép chuyến | Một người, hai người vừa đủ, hai người vượt sức chứa |
| Giá trị lớn | Kiểu phép cộng hai trọng lượng và các mốc |
| Nhiều bộ liên tiếp | Heap, danh sách chọn và con trỏ được tạo lại |

Hai đoạn `[1,3)`, `[3,5)` kiểm tra sự tương thích theo nửa mở. Nếu đề thực tế dùng luật khác, đáp án của chính ca biên phải đổi theo luật đó; không dùng một mẫu kết quả chung cho mọi bài lịch.

Thử riêng phản ví dụ cho quy tắc sai cũng có ích: đoạn bắt đầu sớm nhưng rất dài, hoặc đoạn ngắn nằm giữa chặn hai đoạn khác. Chúng giúp bảo vệ chứng minh khi bạn thay tiêu chí sắp trong lúc tối ưu mã.

## 15. Khoanh vùng lỗi từ hệ thống chấm

Nếu Wrong Answer:

1. Mục tiêu đang tối đa số lượng, tổng lợi ích hay tối thiểu tài nguyên?
2. Dấu chạm biên `≥`, `>` đã theo đúng đề chưa?
3. Thứ tự sắp có đúng với chứng minh đang dùng không?
4. Có giữ đủ danh tính khi cần xuất chỉ số hoặc mã phòng không?
5. Ghép có dùng lại một đối tượng hoặc bỏ sót người cuối không?
6. Một quy tắc hai người có bị áp cho nhóm nhiều người không?
7. Các giá trị bằng nhau có được xử lý theo đúng mục tiêu, không tự bỏ trùng không?

Nếu Runtime Error, kiểm tra heap rỗng trước `top`, dãy rỗng trước truy cập hai đầu và miền chỉ số phòng. Nếu Time Limit Exceeded, xem có tìm phòng rảnh bằng quét mọi phòng ở từng hoạt động, hoặc tìm cặp bằng thử mọi người dù đã có thứ tự để quyết định không.

Tên kết quả chỉ định hướng. Giữ một ca nhỏ và nghiệm ứng viên để kiểm tra tính hợp lệ rồi mới kiểm tra tối ưu. Nếu nghiệm hợp lệ nhưng kém oracle, ưu tiên xem lại lập luận tham lam; nếu giá trị tối ưu đúng mà cách xuất sai, xem khôi phục và ánh xạ chỉ số.

## 16. Bài tập tự luyện

### Bài 1 — Chọn đoạn theo mục tiêu

Vì sao chọn đoạn kết thúc sớm nhất đúng cho tối đa số đoạn lợi ích `1`, nhưng không tự đúng cho tổng lợi ích có trọng số? Nêu một phản ví dụ ngắn.

### Bài 2 — Đoạn ngắn nhất

Với `[0,3)`, `[3,6)`, `[2,4)`, chọn đoạn ngắn nhất trước có thể thu được bao nhiêu? Đáp án tối ưu là bao nhiêu và vì sao?

### Bài 3 — Chạm biên

Hai hoạt động `[1,3)`, `[3,5)` có thể ở cùng một phòng theo quy ước bài không? Nếu điều kiện của đề là hai đoạn đóng không được chung bất kỳ thời điểm nào, cần xét lại dấu nào?

### Bài 4 — Mở phòng bắt buộc

Đang có `r` phòng và thời điểm rảnh nhỏ nhất vẫn lớn hơn đầu hoạt động mới. Vì sao đây là một cận dưới buộc mọi lời giải phải dùng ít nhất `r + 1` phòng tại thời điểm đó?

### Bài 5 — Ghép nặng nhất

Nếu người nặng nhất không đi được cùng người nhẹ nhất, vì sao không cần thử ghép người đó với từng người còn lại? Nếu ghép được, vai trò của tính “nặng nhất” trong phép đổi hai cặp là gì?

### Bài 6 — Tối đa ba người

Một bài cho mỗi chuyến tối đa ba người. Vì sao không được chỉ chép nguyên quy tắc ghép một nhẹ nhất và một nặng nhất rồi coi chứng minh hai người vẫn áp dụng?

### Bài 7 — Nghiệm khác mẫu

Một chương trình chọn danh sách đoạn khác oracle nhưng cùng số lượng. Cần kiểm tra gì trước khi kết luận sai? Với bài phân phòng, chỉ số phòng khác nhau có tự là lỗi không?

## 17. Gợi ý tự đối chiếu

**Bài 1.** Chứng minh đổi đoạn đầu giữ số lượng nhưng không giữ tổng lợi ích. Hai đoạn ngắn lợi ích `1` mỗi đoạn có thể kém một đoạn dài lợi ích `100` như ví dụ trong bài.

**Bài 2.** Chọn `[2,4)` chặn cả hai đoạn còn lại nên chỉ có `1`. Hai đoạn `[0,3)`, `[3,6)` tương thích và cho `2`.

**Bài 3.** Có theo quy ước nửa mở. Với hai đầu đóng cùng bị chiếm, một đoạn sau bắt đầu đúng thời điểm trước kết thúc có giao điểm; điều kiện tương thích phải phản ánh việc cần lớn hơn thay vì không nhỏ hơn trong mô hình đó.

**Bài 4.** Mọi phòng đang giữ một hoạt động bắt đầu không sau thời điểm mới và kết thúc sau nó. Cùng hoạt động mới có `r + 1` hoạt động đồng thời, nên không thể dùng ít phòng hơn cho chúng.

**Bài 5.** Người khác đều không nhẹ hơn người nhẹ nhất nên không thể làm tổng nhỏ hơn. Khi đổi `(h,x)`, `(l,y)` thành `(h,l)`, `(x,y)`, bất đẳng thức `y ≤ h` bảo đảm `x+y ≤ x+h ≤ C`.

**Bài 6.** Nghiệm có thể cần nhóm ba và phép trao đổi hai cặp không mô tả mọi dạng nhóm. Cần một chứng minh hoặc thuật toán phù hợp mô hình mới, không tự suy ra từ lời giải trường hợp hẹp hơn.

**Bài 7.** Kiểm tra chỉ số, không lặp, mọi cặp đoạn tương thích và số lượng đạt tối ưu. Nhiều nghiệm hoặc tên phòng khác nhau được phép nếu đề không quy định duy nhất; cần xem cách gán hợp lệ và số phòng tối thiểu.

## 18. Danh sách tự kiểm tra trước khi nộp

1. Mục tiêu tối ưu và quyền bỏ đối tượng đã rõ chưa?
2. Luật giao nhau, chạm biên và thời lượng có đúng với chứng minh không?
3. Mỗi quy tắc sắp có một lập luận trao đổi hoặc cận dưới riêng không?
4. Quyết định tham lam giữ được tính hợp lệ cùng giá trị mục tiêu cần bảo toàn không?
5. Các giả thiết như tối đa hai người, trọng lượng hợp lệ hoặc nhóm có vai trò giống nhau có được giữ không?
6. Comparator có dùng quan hệ nghiêm ngặt và xử lý hòa nhất quán không?
7. Nếu cần nghiệm, chỉ số gốc và mã tài nguyên có được khôi phục đúng không?
8. Heap hoặc hai con trỏ có bất biến rõ và xử lý được ca rỗng theo miền không?
9. Kiểu số chứa được các phép cộng và đầu mút trung gian không?
10. Đã so với vét cạn trên miền nhỏ và giữ phản ví dụ cho các quy tắc sai gần giống chưa?

Thứ tự đúng giúp một quyết định cục bộ không làm mất cơ hội tối ưu ở phần còn lại. Khi mỗi mô hình có chứng minh riêng và quy ước biên rõ ràng, sắp xếp, heap và hai con trỏ trở thành các công cụ để hiện thực hóa lập luận, thay vì một tập mẹo được ghép theo hình thức dữ liệu.