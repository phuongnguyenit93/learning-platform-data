# Kiểm chứng và thực hành

## Ca rỗng, một phần tử, khóa trùng, biên chỉ số và đầy dung lượng

Trong module **COMPUTER_SCIENCE_DATA_STRUCTURES (Cấu trúc dữ liệu)**, ta học cách xây dựng và lựa chọn mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị dựa trên bất biến, thao tác cùng độ phức tạp thời gian và bộ nhớ. Một cấu trúc có thể hoạt động đúng với dữ liệu thông thường nhưng vẫn hỏng ở những trạng thái ít gặp: chưa có phần tử, chỉ có một phần tử, gặp khóa trùng, truy cập sát biên hoặc đã dùng hết dung lượng.

Những trường hợp này được gọi chung là **ca biên** (edge cases). Chúng thường làm lộ lỗi khởi tạo, cập nhật kích thước, xử lý con trỏ đầu/cuối, so sánh khóa, tính chỉ số và điều kiện dừng vòng lặp. Kiểm thử tốt cần xác định hợp đồng của từng thao tác, tạo trạng thái biên một cách có chủ đích, rồi kiểm tra cả kết quả lẫn bất biến sau thao tác.

## 1. Bắt đầu từ hợp đồng của cấu trúc

Trước khi viết test, hãy xác định cấu trúc phải làm gì trong mỗi tình huống. Ví dụ, gọi `pop` trên stack rỗng có thể được thiết kế để trả về `false`, trả về `optional`, ném ngoại lệ hoặc báo lỗi theo giao thức riêng. Không có một lựa chọn duy nhất đúng cho mọi API; điều quan trọng là hành vi phải được quy định rõ và được kiểm thử nhất quán.

Với mỗi thao tác, hãy ghi lại:

1. Điều kiện đầu vào hợp lệ và trạng thái mà thao tác được phép chạy.
2. Kết quả khi cấu trúc rỗng, có một phần tử, có khóa trùng hoặc đã đầy.
3. Trạng thái sau thao tác thành công và sau thao tác thất bại.
4. Bất biến phải được giữ, chẳng hạn `size` khớp số phần tử thực tế, `head`/`tail` đúng hoặc quan hệ thứ tự của heap vẫn đúng.
5. Độ phức tạp thời gian và bộ nhớ ở trạng thái biên; không để vòng lặp thử lại vô hạn khi cấu trúc đã đầy.

Một thao tác thất bại cũng phải có hợp đồng. Nếu `push` bị từ chối vì đầy, cấu trúc có giữ nguyên nội dung không? Nếu `insert` gặp khóa đã tồn tại, giá trị cũ có bị thay thế không? Nếu chỉ số không hợp lệ, API trả lỗi hay có quy tắc chuẩn hóa? Những câu hỏi này cần được trả lời trước khi kiểm thử.

## 2. Ca rỗng: không có phần tử nào

Trạng thái rỗng thường là nơi các giả định về phần tử đầu tiên hoặc cuối cùng bị sai. Với một cấu trúc có `n` phần tử, trạng thái rỗng là `n = 0`; không có phần tử hợp lệ để truy cập, lấy ra hoặc so sánh.

### 2.1. Những lỗi thường xuất hiện

- Đọc `array[0]` hoặc `front()` khi không có phần tử.
- Gọi `pop_back()` hoặc lấy đỉnh stack/heap khi rỗng.
- Giải tham chiếu `head` hoặc `tail` đang là `nullptr`.
- Xóa phần tử cuối nhưng quên đặt lại con trỏ đầu/cuối.
- Tính `size - 1` khi `size == 0`, đặc biệt khi kiểu số là unsigned khiến phép trừ quay vòng thành giá trị rất lớn.
- Duyệt từ `0` đến `n - 1` bằng điều kiện dễ sai khi `n == 0`.

### 2.2. Hợp đồng cho thao tác trên cấu trúc rỗng

| Cấu trúc | Thao tác cần kiểm tra | Hành vi cần quy định |
|---|---|---|
| Mảng / vector | Đọc phần tử đầu/cuối, xóa phần tử | Trả lỗi, ngoại lệ hoặc kiểm tra trước; không truy cập vùng ngoài phạm vi |
| Danh sách liên kết | `front`, `back`, `remove` | `head` và `tail` cùng rỗng; xóa không làm giải tham chiếu con trỏ null |
| Stack | `top`, `pop` | Không lấy phần tử khi rỗng; trạng thái vẫn rỗng sau thao tác thất bại |
| Queue / deque | `front`, `back`, `dequeue` | Không đọc phần tử khi rỗng; chỉ số đầu/cuối không bị dùng sai |
| Bảng băm | `find`, `erase` khóa không tồn tại | Tra cứu báo không tìm thấy; xóa không làm giảm size |
| Cây tìm kiếm | `find`, `minimum`, `erase` | Nút gốc là null; truy vấn không tồn tại trả trạng thái phù hợp |
| Heap / priority queue | `top`, `pop` | Không đọc hoặc xóa phần tử ưu tiên khi heap rỗng |
| Đồ thị | Duyệt, lấy đỉnh đầu tiên | Không giả định tồn tại đỉnh nguồn; kết quả duyệt là rỗng |

### 2.3. Ví dụ: stack rỗng

Một API có thể dùng `std::optional` để biểu diễn kết quả không có phần tử:

```cpp
#include <optional>
#include <vector>

class Stack {
public:
    void push(int value) {
        data_.push_back(value);
    }

    std::optional<int> pop() {
        if (data_.empty()) {
            return std::nullopt;
        }

        int value = data_.back();
        data_.pop_back();
        return value;
    }

private:
    std::vector<int> data_;
};
```

Test cần xác nhận `pop()` trên stack mới tạo trả về `nullopt`, không thay đổi size và không gây truy cập ngoài phạm vi. Sau đó có thể gọi `pop()` nhiều lần liên tiếp để bảo đảm thao tác thất bại lặp lại vẫn an toàn.

## 3. Ca một phần tử: chuyển trạng thái đầu-cuối

Trạng thái có đúng một phần tử thường làm lộ lỗi vì phần tử duy nhất đồng thời là phần tử đầu và cuối. Khi xóa nó, cấu trúc phải trở về trạng thái rỗng hợp lệ.

### 3.1. Danh sách liên kết

Với danh sách đơn, khi có một nút duy nhất:

```text
head ──┐
       v
     [A | null]
       ^
tail ──┘
```

Sau khi xóa nút đó, cả `head` và `tail` phải là `nullptr`, đồng thời `size` bằng 0. Nếu chỉ cập nhật `head` mà quên `tail`, lần thêm tiếp theo có thể nối vào nút đã bị giải phóng. Với danh sách đôi, các liên kết `prev` và `next` của nút đầu/cuối cũng phải được cập nhật đúng.

### 3.2. Queue và deque

Queue có một phần tử thì `front` và `back` cùng chỉ đến phần tử đó. Sau một lần dequeue, queue phải trở về rỗng. Với queue dạng vòng, chỉ số `head` có thể quay vòng; cần xác định trạng thái rỗng và đầy mà không nhầm hai trường hợp.

### 3.3. Cây và heap

- Cây tìm kiếm chỉ có một nút: nút đó là root và không có con. Xóa root phải làm root thành null.
- Heap chỉ có một phần tử: phần tử đó vừa là gốc vừa là lá. `pop` phải giảm size về 0 và không đọc con trái hoặc con phải không tồn tại.
- Khi xóa một nút trong cây có hai con, đó là trường hợp khác với xóa nút duy nhất; cần test riêng vì thuật toán thay thế bằng successor/predecessor có nhiều bước.

### 3.4. Ca chuyển trạng thái nên kiểm tra

Không chỉ tạo một phần tử rồi xóa. Hãy kiểm tra chuỗi chuyển trạng thái:

```text
Rỗng -> thêm A -> một phần tử -> xóa A -> rỗng
Rỗng -> thêm A -> thêm B -> nhiều phần tử -> xóa B -> một phần tử
Một phần tử -> thêm B -> nhiều phần tử -> xóa A -> một phần tử
```

Với mỗi bước, xác nhận `size`, kết quả `front`/`back`/`top`, và trạng thái con trỏ hoặc chỉ số nội bộ nếu có thể kiểm tra qua hàm xác thực bất biến.

## 4. Khóa trùng: xác định ngữ nghĩa trước khi kiểm thử

Khóa trùng không phải lúc nào cũng là lỗi. Hành vi phụ thuộc vào loại cấu trúc và hợp đồng API.

| Cấu trúc | Ngữ nghĩa thường gặp khi khóa trùng |
|---|---|
| Set | Chỉ lưu một bản sao theo quan hệ tương đương của khóa; lần thêm sau thường không làm tăng size |
| Map / dictionary | Mỗi khóa ánh xạ một giá trị; `insert` có thể từ chối khóa đã có, còn `insert_or_assign` thay giá trị |
| Multiset / multimap | Cho phép nhiều phần tử có khóa tương đương |
| Bảng băm tự triển khai | Phải chọn rõ reject, update, giữ nhiều giá trị hoặc lưu danh sách trong bucket |
| Cây tìm kiếm tự triển khai | Có thể từ chối khóa trùng, đếm số lần xuất hiện hoặc đặt quy tắc nhất quán để đưa khóa bằng nhau sang một phía |
| Heap | Nhiều phần tử có cùng độ ưu tiên là hợp lệ; thứ tự giữa chúng cần quy định nếu ứng dụng quan tâm |

### 4.1. So sánh khóa phải nhất quán

Với bảng băm, nếu `equal(a, b)` cho biết hai khóa tương đương thì hàm băm phải cho chúng cùng giá trị băm:

\[
equal(a,b) = true \implies hash(a) = hash(b).
\]

Nếu hai hàm không nhất quán, hai khóa được xem là bằng nhau có thể nằm ở các bucket khác nhau và thao tác tìm kiếm không tìm thấy phần tử đã lưu.

Với cây có thứ tự, khái niệm tương đương thường được xác định qua comparator:

\[
equivalent(a,b) = \neg comp(a,b) \land \neg comp(b,a).
\]

Vì vậy, hai khóa không nhất thiết phải có toán tử `==` trả về true mới được xem là tương đương trong `std::map` hoặc `std::set`. Comparator phải tạo strict weak ordering để các thao tác cây có ý nghĩa.

### 4.2. Test khóa trùng

Giả sử dictionary quy định khóa trùng bị từ chối. Với thao tác:

```text
insert("user-7", "An")
insert("user-7", "Binh")
```

Test cần xác nhận lần thứ hai báo khóa đã tồn tại, size vẫn bằng 1 và giá trị của khóa vẫn là `"An"`. Nếu API quy định cập nhật, kết quả phải là size 1 nhưng giá trị trở thành `"Binh"`. Nếu cấu trúc là multimap, size phải tăng và truy vấn theo khóa phải trả đủ hai giá trị theo hợp đồng.

Đừng chỉ kiểm tra kết quả `find`. Hãy kiểm tra cả số phần tử, số lần lặp, giá trị sau cập nhật và hành vi xóa. Một bảng băm có thể trả đúng giá trị đầu tiên nhưng vẫn đếm sai size hoặc xóa nhầm một bản ghi.

### 4.3. Khóa trùng trong heap

Heap cho phép các phần tử có cùng độ ưu tiên. Nếu yêu cầu xử lý theo thứ tự đến trước, hãy thêm sequence number làm tiêu chí phụ. Test nên thêm nhiều phần tử cùng priority, rồi kiểm tra thứ tự pop có đúng quy tắc tie-break hay không. Nếu hợp đồng không cam kết thứ tự giữa các phần tử bằng ưu tiên, test chỉ nên xác nhận mọi phần tử được lấy ra đúng một lần và thứ tự ưu tiên tổng thể vẫn hợp lệ.

## 5. Biên chỉ số và khoảng nửa mở

Với dãy có `n` phần tử, chỉ số hợp lệ thường là:

\[
0 \le i < n.
\]

Do đó:

- Khi `n = 0`, không có chỉ số hợp lệ.
- Khi `n = 1`, chỉ số duy nhất là `0`.
- Khi `n > 0`, chỉ số cuối là `n - 1`.
- Chỉ số `n` nằm ngoài phạm vi, dù nó là vị trí ngay sau phần tử cuối.

Một quy ước hữu ích cho đoạn con là khoảng **nửa mở** `[left, right)`: lấy `left` nhưng không lấy `right`. Điều kiện hợp lệ là:

\[
0 \le left \le right \le n.
\]

Độ dài đoạn bằng `right - left`. Đoạn rỗng được biểu diễn khi `left == right`; đoạn chứa toàn bộ dãy là `[0, n)`. Quy ước này giúp nối các đoạn liền nhau mà không phải cộng/trừ 1 ở mọi ranh giới.

### 5.1. Các biên bắt buộc

| Tình huống | Giá trị cần thử | Kỳ vọng |
|---|---|---|
| Dãy rỗng | `n = 0`, truy cập `0` | Bị từ chối hoặc báo lỗi theo API |
| Phần tử đầu | `i = 0` khi `n > 0` | Đọc đúng phần tử đầu |
| Phần tử cuối | `i = n - 1` khi `n > 0` | Đọc đúng phần tử cuối |
| Ngay sau cuối | `i = n` | Không được truy cập như phần tử hợp lệ |
| Chỉ số âm | `i = -1` | Bị từ chối nếu API dùng chỉ số không âm |
| Đoạn rỗng | `[k, k)` | Trả về 0 phần tử |
| Đoạn toàn dãy | `[0, n)` | Trả về đủ `n` phần tử |
| Đoạn cuối | `[n - 1, n)` khi `n > 0` | Trả về đúng một phần tử cuối |
| Đảo biên | `left > right` | Báo đầu vào không hợp lệ hoặc xử lý theo hợp đồng rõ ràng |
| Vượt cuối | `right > n` | Bị từ chối, không đọc ngoài phạm vi |

### 5.2. Lỗi off-by-one

Lỗi off-by-one xảy ra khi điều kiện vòng lặp hoặc ranh giới đoạn lệch một đơn vị. Ví dụ:

```cpp
// Đúng cho vector có n phần tử:
for (std::size_t i = 0; i < values.size(); ++i) {
    process(values[i]);
}

// Sai: khi i == values.size(), truy cập đã vượt cuối.
for (std::size_t i = 0; i <= values.size(); ++i) {
    process(values[i]);
}
```

Đặc biệt cẩn thận với kiểu unsigned. Nếu `values.size()` bằng 0, biểu thức `values.size() - 1` không tạo ra `-1`; nó quay vòng thành một số unsigned rất lớn. Chỉ tính `size - 1` sau khi đã xác nhận `size > 0`, hoặc dùng thuật toán không cần phép trừ đó.

### 5.3. Tìm kiếm nhị phân

Tìm kiếm nhị phân thường sai ở điều kiện dừng và cập nhật biên. Dùng khoảng nửa mở `[left, right)` giúp diễn đạt rõ vùng còn cần tìm:

```cpp
#include <vector>

// Trả về vị trí đầu tiên có a[i] >= target (lower_bound).
std::size_t lower_bound_index(const std::vector<int>& a, int target) {
    std::size_t left = 0;
    std::size_t right = a.size();

    while (left < right) {
        const std::size_t mid = left + (right - left) / 2;
        if (a[mid] < target) {
            left = mid + 1;
        } else {
            right = mid;
        }
    }
    return left;
}
```

Kết quả có thể bằng `a.size()` nếu mọi phần tử đều nhỏ hơn `target`; đó là vị trí chèn ở cuối, không phải một chỉ số phần tử hợp lệ để đọc. Test nên bao gồm mảng rỗng, một phần tử, target nhỏ hơn mọi phần tử, bằng phần tử đầu/cuối và lớn hơn mọi phần tử. Với dữ liệu trùng, `lower_bound` phải trả vị trí đầu tiên có giá trị không nhỏ hơn target.

## 6. Đầy dung lượng: quy định hành vi khi không còn chỗ

Không phải cấu trúc nào cũng có khái niệm đầy giống nhau. Mảng cố định và queue vòng có giới hạn dung lượng trực tiếp; vector có thể tăng dung lượng cho đến giới hạn tài nguyên; bảng băm cần rehash hoặc chấp nhận tải cao; heap có thể mở rộng mảng nền.

Với cấu trúc có giới hạn, API cần chọn một trong các chính sách:

- **Reject:** từ chối phần tử mới và báo thất bại, giữ nguyên dữ liệu cũ.
- **Block:** chờ cho đến khi có chỗ, thường dùng trong bounded blocking queue.
- **Overwrite:** ghi đè phần tử cũ theo quy tắc cụ thể, thường gặp trong ring buffer lưu dữ liệu mới nhất.
- **Grow:** cấp phát thêm dung lượng, nếu tài nguyên và giới hạn cho phép.

Không có chính sách nào mặc nhiên đúng. Chọn theo yêu cầu dữ liệu: queue tác vụ không nên âm thầm ghi đè tác vụ cũ; buffer ghi log có thể ưu tiên giữ mẫu mới nhất; vector thường tăng dung lượng tự động.

### 6.1. Queue vòng

Queue vòng (circular buffer) dùng mảng cố định và chỉ số quay vòng. Một cách triển khai dễ kiểm chứng là lưu `head` và `count`; phần tử cuối nằm tại:

\[
tail = (head + count) \bmod capacity.
\]

Điều kiện rỗng là `count == 0`; điều kiện đầy là `count == capacity`. Cách lưu `count` phân biệt rõ hai trạng thái ngay cả khi `head` và `tail` có cùng giá trị. Nếu `capacity == 0`, không được thực hiện phép modulo; constructor hoặc thao tác thêm phải xử lý riêng trường hợp này.

Ví dụ hợp đồng của bounded queue:

```text
push(x):
    nếu capacity == 0 hoặc count == capacity: trả về FULL
    tail = (head + count) mod capacity
    buffer[tail] = x
    count = count + 1
    trả về OK

pop():
    nếu count == 0: trả về EMPTY
    x = buffer[head]
    head = (head + 1) mod capacity
    count = count - 1
    trả về x
```

Test cần bao phủ capacity bằng 0, capacity bằng 1, thêm đến đầy, thêm thêm một lần, lấy ra sau khi đầy, thêm lại sau khi lấy, và nhiều vòng quay qua cuối mảng. Với capacity bằng 1, `head` luôn quay về 0 sau mỗi lần pop/push; nếu code dùng riêng điều kiện `head == tail` mà không có count hoặc cờ phân biệt, rất dễ nhầm rỗng với đầy.

### 6.2. Bảng băm và ngưỡng tải

Với bảng băm dùng chaining, số phần tử có thể vượt số bucket, nhưng load factor cao làm danh sách trong bucket dài hơn. Với open addressing, bảng cần có ô trống hoặc tombstone để xử lý chèn; khi không còn vị trí phù hợp, cần rehash hoặc báo đầy.

Test bảng băm phải kiểm tra:

- Chèn đến ngưỡng load factor rồi kích hoạt rehash đúng lúc.
- Tra cứu mọi khóa trước và sau rehash vẫn trả đúng giá trị.
- Khóa trùng tuân theo chính sách đã chọn.
- Xóa tạo tombstone không làm đứt đường dò của khóa nằm sau nó.
- Vòng dò dừng sau tối đa số bucket, không lặp vô hạn khi bảng đầy hoặc chỉ còn tombstone.
- Khi cấp phát bảng mới thất bại hoặc vượt giới hạn, cấu trúc giữ trạng thái hợp lệ theo hợp đồng.

### 6.3. Vector và heap

Vector phân biệt `size()` (số phần tử đã có) và `capacity()` (số phần tử có thể chứa trước khi cần cấp phát lại). Gọi `reserve(100)` không tạo ra 100 phần tử; `size()` vẫn giữ nguyên. Test cần xác nhận không truy cập phần tử ở chỉ số `size()` chỉ vì capacity lớn hơn.

Heap thường dùng vector làm vùng lưu trữ. Khi thêm phần tử vượt capacity, vector có thể reallocate nhưng heap phải giữ quan hệ ưu tiên sau khi phần tử mới được thêm. Nếu không thể cấp phát thêm, thao tác phải có hành vi lỗi rõ ràng; không được để size, mảng và bất biến heap lệch nhau.

## 7. Ma trận ca biên theo cấu trúc

Bảng sau là danh sách gợi ý để thiết kế test. Kết quả cụ thể phải theo hợp đồng API của dự án.

| Cấu trúc | Rỗng | Một phần tử | Khóa trùng / giá trị trùng | Biên chỉ số / vị trí | Đầy dung lượng |
|---|---|---|---|---|---|
| Mảng / vector | Không đọc phần tử; size 0 | Chỉ số 0 hợp lệ; xóa còn rỗng | Giá trị trùng vẫn là các phần tử riêng | `0`, `size-1`, `size`, đoạn `[l,r)` | Phân biệt size/capacity; kiểm tra reallocation |
| Danh sách liên kết | head và tail null | Xóa nút duy nhất đặt cả hai null | Nhiều nút có giá trị bằng nhau vẫn có danh tính riêng | Chèn/xóa đầu, cuối và nút giữa | Nếu dùng pool cố định, kiểm tra pool hết slot |
| Stack | top/pop theo hợp đồng empty | Pop làm stack rỗng | Giá trị trùng vẫn pop theo LIFO | Đỉnh và đáy; không truy cập dưới đáy | Fixed stack từ chối hoặc báo full |
| Queue / deque | front/back/pop rỗng | Front và back cùng phần tử; pop làm rỗng | Phần tử bằng nhau vẫn theo FIFO | Đầu/cuối, vòng quay chỉ số | Kiểm tra full, wraparound, capacity 0/1 |
| Bảng băm | find/erase khóa vắng mặt | Xóa phần tử duy nhất | Insert/update/multi theo hợp đồng; hash/equality nhất quán | Bucket đầu/cuối, probe wraparound | Rehash hoặc báo full; tombstone và vòng dò có giới hạn |
| Cây tìm kiếm | root null | Root là lá; xóa root | Reject, đếm hoặc đặt quy tắc duplicate rõ ràng | Min/max, khóa ngoài khoảng, successor/predecessor | Kiểm tra giới hạn node/pool nếu có |
| Heap | top/pop theo hợp đồng empty | Pop phần tử duy nhất | Nhiều priority bằng nhau | Root, lá cuối, chỉ số cha/con | Mảng nền mở rộng hoặc báo hết bộ nhớ |
| Đồ thị | 0 đỉnh, 0 cạnh; duyệt rỗng | 1 đỉnh cô lập | Cạnh song song, self-loop và cạnh trùng theo hợp đồng | ID âm/ngoài phạm vi, đỉnh đầu/cuối | Pool hoặc giới hạn số đỉnh/cạnh nếu cố định |

## 8. Ca biên riêng cho cây và đồ thị

### 8.1. Cây tìm kiếm

Ngoài rỗng và một nút, xóa trong cây tìm kiếm có ba dạng chính:

1. Nút lá: chỉ cần loại bỏ liên kết từ cha.
2. Nút có một con: nối cha trực tiếp với con.
3. Nút có hai con: thay bằng successor hoặc predecessor rồi xóa nút thay thế.

Test nên kiểm tra xóa root trong cả ba dạng, xóa khóa không tồn tại, xóa khóa trùng theo chính sách và tìm min/max khi cây chỉ có một nút. Sau mỗi thao tác, duyệt inorder để xác nhận thứ tự khóa và gọi hàm kiểm tra bất biến nếu cây có cân bằng.

### 8.2. Đồ thị

Với đồ thị, cần phân biệt:

- Đồ thị rỗng: không có đỉnh và cạnh; BFS/DFS không được giả định có đỉnh nguồn mặc định.
- Một đỉnh cô lập: có một đỉnh nhưng không có cạnh; duyệt từ đỉnh đó trả về đúng một đỉnh.
- Self-loop: cạnh từ một đỉnh đến chính nó; cần quy định có cho phép không.
- Cạnh song song: nhiều cạnh cùng nối một cặp đỉnh; đồ thị đơn thường từ chối, đa đồ thị cho phép.
- Cạnh trùng: thêm cùng một cạnh nhiều lần có thể bị bỏ qua hoặc tạo nhiều cạnh tùy hợp đồng.
- Đỉnh không tồn tại: thêm cạnh với ID ngoài phạm vi phải bị từ chối hoặc xử lý theo API, không được truy cập mảng danh sách kề ngoài phạm vi.

Với đồ thị vô hướng, thêm một cạnh `(u, v)` thường phải cập nhật cả danh sách kề của `u` và `v`. Nếu `u == v` là self-loop, cần xác định cách lưu để không đếm cạnh hai lần ngoài ý muốn. Test phải xác nhận số cạnh và danh sách kề phù hợp với quy ước.

## 9. Thiết kế bộ kiểm thử có hệ thống

Không cần tạo một test riêng cho mọi tổ hợp nếu nhiều tổ hợp có cùng nguyên nhân. Có thể phân lớp theo trạng thái và thao tác:

### 9.1. Test chuyển trạng thái

Một chuỗi thao tác có thể phát hiện lỗi mà test đơn lẻ không thấy:

```text
1. Tạo cấu trúc mới.
2. Xác nhận rỗng.
3. Thử thao tác lấy/xóa khi rỗng.
4. Thêm một phần tử A.
5. Xác nhận trạng thái một phần tử.
6. Thêm phần tử B hoặc một khóa trùng.
7. Xác nhận kích thước và quy tắc trùng.
8. Đưa cấu trúc đến đầy nếu có giới hạn.
9. Thử thêm khi đầy và xác nhận dữ liệu cũ.
10. Lấy/xóa phần tử đến khi rỗng.
11. Thêm lại để xác nhận cấu trúc có thể tái sử dụng.
```

### 9.2. Test đối chiếu với mô hình đơn giản

Với cấu trúc phức tạp, dùng một mô hình tham chiếu đơn giản để so sánh sau mỗi thao tác. Ví dụ:

- Queue tự triển khai được đối chiếu với một vector hoặc deque trong test.
- Stack tự triển khai được đối chiếu với vector.
- Bảng băm tự triển khai được đối chiếu với map/dictionary chuẩn theo cùng chính sách khóa trùng.
- Heap được đối chiếu với một dãy đã sắp xếp hoặc multiset.
- Cây tìm kiếm được đối chiếu với tập khóa chuẩn và kiểm tra inorder.
- Đồ thị được đối chiếu với mô hình tập đỉnh/cạnh, rồi so sánh BFS/DFS theo cùng quy tắc thứ tự.

Sau mỗi thao tác ngẫu nhiên, so sánh kết quả, size và các bất biến. Nếu sai, ghi lại seed và chuỗi thao tác để có thể tái hiện lỗi.

### 9.3. Property-based testing

Thay vì chỉ kiểm tra vài đầu vào cố định, property-based testing sinh nhiều chuỗi thao tác và kiểm tra thuộc tính luôn đúng. Ví dụ:

- Với stack: phần tử lấy ra theo thứ tự ngược với thứ tự thêm vào.
- Với queue: phần tử lấy ra theo thứ tự thêm vào.
- Với set: thêm một khóa đã tồn tại không làm tăng số phần tử.
- Với map: mỗi khóa chỉ có một giá trị theo chính sách cập nhật.
- Với heap min: sau mỗi thao tác, phần tử ở root không lớn hơn các phần tử con.
- Với cây tìm kiếm: inorder không giảm nếu cây cho phép khóa tương đương theo quy tắc đã chọn.
- Với đồ thị: mọi đỉnh trong kết quả BFS/DFS đều thuộc đồ thị và không xuất hiện lặp nếu thuật toán đánh dấu visited đúng.

### 9.4. Kiểm tra bất biến

Có thể xây dựng hàm `validate()` chỉ dùng trong test hoặc build debug. Ví dụ:

| Cấu trúc | Bất biến cần kiểm tra |
|---|---|
| Vector / mảng động | `0 <= size <= capacity`; vùng `[0, size)` chứa phần tử hợp lệ |
| Danh sách liên kết | Số nút đếm được bằng size; head/tail đúng; tail.next null; danh sách đôi có liên kết ngược nhất quán |
| Stack | Size khớp số phần tử; top đúng phần tử cuối theo LIFO |
| Queue vòng | `0 <= count <= capacity`; chỉ số nằm trong miền hợp lệ khi capacity > 0; pop theo FIFO |
| Bảng băm | Mỗi khóa tra cứu được; số entry khớp size; trạng thái tombstone không làm đứt probe sequence |
| Cây | Thứ tự khóa, liên kết cha-con và chiều cao/cân bằng được cập nhật đúng |
| Heap | Quan hệ ưu tiên cha-con đúng ở mọi nút |
| Đồ thị | Mọi đầu mút cạnh tồn tại; biểu diễn hai chiều nhất quán nếu là đồ thị vô hướng |

## 10. Kỹ thuật tìm lỗi ở biên

- **Boundary value analysis:** thử giá trị ngay dưới, đúng tại và ngay trên ranh giới. Với mảng, thử `-1`, `0`, `n-1`, `n`; với capacity, thử `0`, `1`, `capacity-1`, `capacity`, `capacity+1`.
- **Equivalence partitioning:** chia đầu vào thành nhóm có cùng hành vi, chẳng hạn khóa mới, khóa đã tồn tại, khóa không tìm thấy, chỉ số hợp lệ và chỉ số không hợp lệ.
- **Mutation sequence:** kiểm tra nhiều thao tác nối tiếp nhau, nhất là thêm rồi xóa, xóa phần tử cuối rồi thêm lại, rehash rồi tìm, hoặc pop đến rỗng rồi push lại.
- **Fuzzing:** sinh đầu vào ngẫu nhiên hoặc có cấu trúc để tìm chuỗi thao tác làm hỏng bất biến. Giữ lại seed và input gây lỗi.
- **Sanitizer:** AddressSanitizer giúp phát hiện nhiều lỗi truy cập bộ nhớ; UndefinedBehaviorSanitizer giúp phát hiện một số hành vi không xác định; công cụ phù hợp tùy ngôn ngữ và nền tảng.
- **Coverage:** xem nhánh xử lý rỗng, một phần tử, duplicate, full và invalid index đã được chạy hay chưa. Coverage cao không thay thế kiểm tra kết quả đúng.

## 11. Những sai lầm thường gặp

1. **Chỉ test dữ liệu thông thường:** lỗi thường nằm ở trạng thái chuyển từ 0 sang 1, từ 1 về 0 hoặc tại giới hạn capacity.
2. **Không quy định hành vi khi rỗng:** mỗi phương thức tự xử lý một kiểu, khiến người gọi khó dùng an toàn.
3. **Nhầm `size` với `capacity`:** vùng nhớ đã reserve chưa phải là phần tử hợp lệ để truy cập.
4. **Không xác định chính sách khóa trùng:** test mong đợi một hành vi trong khi implementation thực hiện hành vi khác.
5. **Dùng `==` thay cho quan hệ tương đương của comparator:** có thể làm test cây có thứ tự sai với kiểu khóa tùy chỉnh.
6. **Dùng phép trừ unsigned ở trạng thái rỗng:** `size - 1` có thể quay vòng.
7. **Để vòng dò bảng băm không có giới hạn:** bảng đầy hoặc chỉ còn tombstone có thể làm vòng lặp không kết thúc.
8. **Không phân biệt rỗng và đầy trong queue vòng:** chỉ số đầu và cuối giống nhau có thể đại diện cho cả hai trạng thái.
9. **Không kiểm tra trạng thái sau khi thao tác thất bại:** từ chối chèn không được làm mất phần tử cũ hoặc tăng size sai.
10. **Test chỉ kiểm tra output:** cấu trúc có thể trả đúng một kết quả nhưng đã làm hỏng liên kết hoặc bất biến nội bộ.

## 12. Checklist thực hành

Trước khi xem một cấu trúc dữ liệu là đủ tin cậy, hãy kiểm tra:

- [ ] Trạng thái mới tạo và mọi thao tác trên cấu trúc rỗng.
- [ ] Trạng thái đúng một phần tử và thao tác xóa phần tử cuối.
- [ ] Nhiều phần tử có giá trị bằng nhau hoặc khóa tương đương.
- [ ] Chính sách insert/update/reject/multi đối với khóa trùng.
- [ ] Chỉ số đầu, cuối, ngay sau cuối, âm và các đoạn rỗng/toàn dãy.
- [ ] Capacity bằng 0, 1, đầy đúng mức và vượt mức.
- [ ] Thao tác thất bại giữ cấu trúc ở trạng thái hợp lệ.
- [ ] Các bất biến được kiểm tra sau chuỗi thao tác.
- [ ] Test đối chiếu với mô hình tham chiếu hoặc property-based test.
- [ ] Các lỗi được tái hiện bằng seed và input cụ thể.

Ca rỗng, một phần tử, khóa trùng, biên chỉ số và đầy dung lượng là những phép thử nhỏ nhưng có sức phát hiện lỗi lớn. Khi hợp đồng được xác định rõ, mỗi ca biên trở thành một trạng thái có thể tái tạo và kiểm chứng. Kết hợp test chuyển trạng thái, kiểm tra bất biến và đối chiếu với mô hình đơn giản giúp bảo đảm mảng, danh sách, stack, queue, bảng băm, cây, heap và đồ thị vẫn đúng ở cả ranh giới mà dữ liệu thông thường ít khi chạm tới.
