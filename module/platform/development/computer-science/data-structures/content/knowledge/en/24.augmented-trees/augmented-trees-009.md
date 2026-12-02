# Bộ đệm khoảng trống (gap buffer) cho chỉnh sửa văn bản cục bộ

Trong trình soạn thảo văn bản, người dùng thường gõ hoặc xóa nhiều ký tự quanh vị trí con trỏ hiện tại. Nếu văn bản được lưu trong một mảng liên tục, chèn một ký tự ở giữa thường phải dịch chuyển toàn bộ phần đuôi, tốn thời gian tỷ lệ với độ dài văn bản. **Gap buffer** giảm chi phí này bằng cách giữ một vùng ô trống ngay tại vị trí chỉnh sửa. Khi người dùng tiếp tục gõ gần đó, ký tự mới được đặt vào vùng trống mà không phải dịch chuyển phần còn lại.

Gap buffer là một cấu trúc chuỗi dựa trên mảng, được tối ưu cho chỉnh sửa cục bộ. Khi con trỏ di chuyển xa, vùng trống phải được chuyển tới vị trí mới và chi phí tỷ lệ với quãng đường di chuyển. Vì vậy cấu trúc này phù hợp với kiểu tương tác “gõ nhiều ký tự tại một chỗ, rồi di chuyển con trỏ sang chỗ khác”. Bài học cũng đặt gap buffer cạnh các cấu trúc chuỗi dựa trên cây như rope hoặc cây cân bằng có metadata kích thước đoạn để thấy khi nào cần một cấu trúc có khả năng truy cập và chỉnh sửa phân tán.

Bài thuộc chương **Cây tăng cường** của học phần **COMPUTER_SCIENCE_DATA_STRUCTURES**. Học phần xây dựng nền tảng cấu trúc dữ liệu qua mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị; đồng thời học bất biến, thao tác và độ phức tạp thời gian/bộ nhớ để lựa chọn cấu trúc phù hợp. Chủ đề trực tiếp của bài là **bộ đệm khoảng trống (gap buffer) cho chỉnh sửa văn bản cục bộ**; gap buffer tự thân là cấu trúc mảng, còn cây chuỗi tăng cường được dùng làm đối chiếu khi cần chỉnh sửa ở nhiều vị trí.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích vấn đề khi chèn hoặc xóa giữa một mảng ký tự liên tục.
2. Mô tả cách gap buffer biểu diễn văn bản bằng phần bên trái, khoảng trống và phần bên phải.
3. Nêu bất biến giữa hai biên của gap và chuỗi logic mà người dùng nhìn thấy.
4. Thực hiện di chuyển gap sang trái hoặc phải mà không đổi thứ tự văn bản.
5. Chèn, backspace, delete-forward và xóa một đoạn tại vị trí con trỏ.
6. Mở rộng dung lượng khi khoảng trống không đủ.
7. Phân tích chi phí thao tác theo kích thước văn bản, kích thước gap và quãng đường di chuyển con trỏ.
8. Cài đặt gap buffer đơn giản bằng Python và kiểm tra các bất biến.
9. Nhận diện vấn đề Unicode, chỉ số ký tự và metadata dòng.
10. So sánh gap buffer với mảng động, piece table, rope và cây chuỗi tăng cường.

## 2. Vấn đề: chèn ký tự ở giữa mảng

Giả sử văn bản được lưu trong mảng:

```text
T = ['C', 'A', 'T', ' ', 'D', 'O', 'G']
```

Nếu muốn chèn chuỗi `"BIG "` trước từ `"DOG"`, một mảng liên tục cần dịch chuyển các ký tự ở phía sau để tạo chỗ trống:

```text
Trước:  C A T _ D O G
Chèn:   C A T _ B I G _ D O G
```

Với mảng có `n` ký tự, chèn ở vị trí `p` có thể phải dịch chuyển `n-p` ký tự. Xóa cũng có thể phải dịch chuyển phần đuôi về phía trước để lấp chỗ trống. Nếu người dùng liên tục gõ tại cùng một vị trí, việc dịch chuyển phần đuôi sau mỗi ký tự là lãng phí.

Gap buffer giữ sẵn một đoạn ô trống tại nơi con trỏ đang đứng. Khi chèn, ta dùng một ô trống; khi xóa, ta mở rộng khoảng trống. Phần đuôi chỉ phải di chuyển khi con trỏ đổi vị trí đáng kể.

## 3. Biểu diễn gap buffer

Một gap buffer có một mảng lưu trữ và hai chỉ số:

- `gap_start`: vị trí đầu tiên của khoảng trống.
- `gap_end`: vị trí ngay sau khoảng trống.

Khoảng trống là đoạn nửa mở `[gap_start, gap_end)`. Văn bản logic gồm hai phần:

\[
\boxed{T=buffer[0:gap\_start]\;+\;buffer[gap\_end:capacity].}
\]

Hình dung:

```text
Chỉ số:  0  1  2  3  4  5  6  7  8  9 10 11
Buffer:  C  A  T  _  _  _  _  D  O  G  _  _
                  ^              ^
              gap_start       gap_end

Văn bản logic: "CATDOG"
Khoảng trống:  [3, 7)
```

Trong sơ đồ, ký hiệu `_` biểu thị ô trống; một triển khai có thể dùng `None` hoặc một sentinel riêng để đánh dấu các ô này.

Con trỏ logic nằm tại `gap_start`: số ký tự ở phía trước con trỏ chính là `gap_start`. Các ký tự bên phải bắt đầu tại `gap_end`.

## 4. Bất biến của gap buffer

Một gap buffer hợp lệ duy trì các điều kiện:

1. `0 ≤ gap_start ≤ gap_end ≤ capacity`.
2. Mọi ô trong `buffer[0:gap_start]` thuộc phần văn bản bên trái.
3. Mọi ô trong `buffer[gap_end:capacity]` thuộc phần văn bản bên phải.
4. Các ô trong `buffer[gap_start:gap_end]` là vùng trống và không thuộc văn bản logic.
5. Ghép phần trái với phần phải phải tạo đúng văn bản người dùng nhìn thấy.
6. Độ dài văn bản logic là:

\[
\boxed{length=gap\_start+(capacity-gap\_end)}
\]

hay tương đương:

\[
length=capacity-(gap\_end-gap\_start).
\]

Độ rộng của gap:

\[
\boxed{gap\_size=gap\_end-gap\_start.}
\]

Hai chỉ số gap xác định cả vùng lưu trữ còn trống lẫn vị trí con trỏ. Nếu thay đổi một chỉ số mà không di chuyển đúng ký tự tương ứng, thứ tự văn bản logic sẽ bị sai.

## 5. Gap buffer giúp chèn tại con trỏ như thế nào?

Giả sử:

```text
Buffer:       H  E  L  _  _  _  L  O
                         ^
                      cursor
```

Con trỏ đang ở sau `"HEL"`. Khi chèn ký tự `"L"`:

1. Ghi ký tự vào ô đầu tiên của gap.
2. Tăng `gap_start` lên một.
3. Gap ngắn đi một ô, con trỏ tiến về bên phải một vị trí.

```text
Trước:  H E L _ _ _ L O
Sau:    H E L L _ _ L O
```

Nếu gap còn ít nhất một ô, chèn ký tự tại con trỏ chỉ cần `O(1)` thao tác. Người dùng có thể gõ liên tục trong vùng đó mà không cần dịch chuyển phần đuôi.

## 6. Di chuyển gap sang trái

Muốn đưa con trỏ từ vị trí hiện tại về một vị trí nhỏ hơn, ta chuyển từng ký tự cuối phần trái sang đầu phần phải. Mỗi lần:

1. Lùi `gap_start` một ô.
2. Lùi `gap_end` một ô.
3. Chép ký tự ở vị trí mới của phần trái sang vị trí mới của phần phải.
4. Đánh dấu ô vừa rời khỏi phần trái thành ô trống.

Ví dụ:

```text
Trước:
Buffer:  A B C _ _ _ D E
             ^     ^
          start   end

Di chuyển gap sang trái một ký tự:
Buffer:  A B _ _ _ C D E
           ^     ^
         start   end

Văn bản logic trước và sau đều là "ABCDE".
```

Mã giả:

```text
while gap_start > target:
    gap_start -= 1
    gap_end -= 1
    buffer[gap_end] = buffer[gap_start]
    buffer[gap_start] = EMPTY
```

Mỗi ký tự vượt qua gap cần một lần sao chép. Di chuyển gap sang trái một khoảng cách `d` tốn `O(d)`.

## 7. Di chuyển gap sang phải

Muốn đưa con trỏ tới vị trí lớn hơn, ta chuyển từng ký tự đầu phần phải sang cuối phần trái:

1. Chép ký tự tại `gap_end` vào vị trí `gap_start`.
2. Đánh dấu ô cũ ở phần phải thành trống.
3. Tăng cả `gap_start` và `gap_end` lên một.

Ví dụ:

```text
Trước:
Buffer:  A B _ _ _ C D E
           ^     ^
         start   end

Di chuyển gap sang phải hai ký tự:
Buffer:  A B C D _ _ _ E
                 ^     ^
               start   end

Văn bản logic vẫn là "ABCDE".
```

Mã giả:

```text
while gap_start < target:
    buffer[gap_start] = buffer[gap_end]
    buffer[gap_end] = EMPTY
    gap_start += 1
    gap_end += 1
```

Di chuyển gap sang phải một khoảng cách `d` cũng tốn `O(d)`.

Nếu gap có độ rộng bằng `0`, không có ô trống để sao chép. Ta có thể cập nhật đồng thời hai biên tới vị trí mới mà không thay đổi mảng; trước khi chèn, phải cấp thêm dung lượng để tạo gap.

## 8. Chèn một ký tự hoặc một chuỗi

Để chèn chuỗi `s` tại vị trí logic `p`:

1. Kiểm tra `0 ≤ p ≤ length`.
2. Di chuyển gap tới `p`.
3. Đảm bảo gap có ít nhất `len(s)` ô.
4. Ghi từng ký tự của `s` từ `gap_start`.
5. Tăng `gap_start` theo số ký tự vừa ghi.

Mã giả:

```text
INSERT(p, s):
    MOVE-GAP(p)
    ENSURE-GAP(len(s))

    for ch in s:
        buffer[gap_start] = ch
        gap_start += 1
```

Nếu gap đã nằm đúng vị trí và đủ lớn, chèn một ký tự tốn `O(1)`. Chèn chuỗi dài `k` tốn `O(k)` để ghi các ký tự. Nếu phải di chuyển gap, cộng thêm chi phí tỷ lệ với khoảng cách.

## 9. Xóa ký tự: backspace và delete-forward

Khi con trỏ ở giữa văn bản:

- **Backspace** xóa ký tự ngay trước con trỏ.
- **Delete-forward** xóa ký tự ngay sau con trỏ.

Với gap buffer:

**Backspace:** mở rộng gap sang trái một ô:

```text
if gap_start > 0:
    gap_start -= 1
    buffer[gap_start] = EMPTY
```

**Delete-forward:** mở rộng gap sang phải một ô:

```text
if gap_end < capacity:
    buffer[gap_end] = EMPTY
    gap_end += 1
```

Mỗi thao tác xóa tại con trỏ tốn `O(1)` nếu có ký tự tương ứng. Không phải dịch chuyển phần văn bản còn lại.

## 10. Xóa một đoạn

Muốn xóa đoạn logic `[l,r)`:

1. Kiểm tra `0 ≤ l ≤ r ≤ length`.
2. Di chuyển gap tới `l`.
3. Phần cần xóa lúc này nằm ngay sau gap.
4. Mở rộng `gap_end` thêm `r-l` ô.
5. Các ký tự bị xóa không còn thuộc văn bản logic.

Mã giả:

```text
DELETE-RANGE(l, r):
    MOVE-GAP(l)
    gap_end += r - l
```

Trong một triển khai dùng sentinel, nên đánh dấu các ô vừa xóa thành `EMPTY` để dễ kiểm tra bất biến và tránh giữ tham chiếu không cần thiết. Chi phí gồm di chuyển gap `O(distance)` và mở rộng gap `O(1)` sau khi xác định đúng vùng.

## 11. Mở rộng dung lượng khi gap sắp hết

Gap buffer cần thêm dung lượng khi người dùng chèn nhiều ký tự hơn số ô trống còn lại. Khi đó:

1. Cấp phát một mảng lớn hơn.
2. Sao chép phần trái vào đầu mảng mới, giữ nguyên vị trí tương đối.
3. Sao chép phần phải về cuối mảng mới.
4. Phần giữa trở thành gap mới.
5. Cập nhật `gap_end`.

Ví dụ:

```text
Trước, capacity = 8:
Buffer:  A B C _ D E F G
                 gap = 1 ô

Sau khi tăng capacity = 16:
Buffer:  A B C _ _ _ _ _ _ _ _ _ D E F G
                 gap = 8 ô
```

Nếu phần trái có `L` ký tự và phần phải có `R` ký tự, ta sao chép tổng cộng `L+R=length` ký tự. Một lần tăng dung lượng tốn `O(n)`.

Để không phải tăng kích thước sau mỗi lần chèn, thường dùng chiến lược tăng hình học (geometric growth), ví dụ tăng gấp đôi dung lượng hoặc chọn dung lượng đủ cho văn bản cộng một lượng gap dự phòng.

## 12. Cài đặt Python hoàn chỉnh

Ví dụ sau dùng danh sách Python, mỗi phần tử là một code point (một đơn vị ký tự theo cách lặp chuỗi của Python). `None` đánh dấu ô trống. Lớp hỗ trợ di chuyển con trỏ, chèn chuỗi, backspace, delete-forward, xóa đoạn và tăng dung lượng.

```python
class GapBuffer:
    EMPTY = None

    def __init__(self, text="", initial_gap=16):
        if initial_gap < 0:
            raise ValueError("initial_gap must be non-negative")
        if not isinstance(text, str):
            raise TypeError("text must be a string")

        self.buffer = list(text) + [self.EMPTY] * initial_gap
        self.gap_start = len(text)
        self.gap_end = len(self.buffer)

    def __len__(self):
        return self.gap_start + len(self.buffer) - self.gap_end

    @property
    def cursor(self):
        return self.gap_start

    @property
    def gap_size(self):
        return self.gap_end - self.gap_start

    def to_string(self):
        left = self.buffer[:self.gap_start]
        right = self.buffer[self.gap_end:]
        return "".join(left + right)

    def _check_position(self, position):
        if not 0 <= position <= len(self):
            raise IndexError("position outside the text")

    def _check_range(self, left, right):
        if not 0 <= left <= right <= len(self):
            raise IndexError("invalid half-open range")

    def _move_gap(self, position):
        self._check_position(position)

        # A zero-width gap can move logically without copying data.
        if self.gap_size == 0:
            self.gap_start = position
            self.gap_end = position
            return

        while self.gap_start > position:
            self.gap_start -= 1
            self.gap_end -= 1
            self.buffer[self.gap_end] = self.buffer[self.gap_start]
            self.buffer[self.gap_start] = self.EMPTY

        while self.gap_start < position:
            self.buffer[self.gap_start] = self.buffer[self.gap_end]
            self.buffer[self.gap_end] = self.EMPTY
            self.gap_start += 1
            self.gap_end += 1

    def move_cursor(self, position):
        self._move_gap(position)

    def _ensure_gap(self, required):
        if required <= self.gap_size:
            return

        old_capacity = len(self.buffer)
        current_length = len(self)
        new_capacity = max(8, old_capacity * 2, current_length + required)
        new_buffer = [self.EMPTY] * new_capacity

        left_length = self.gap_start
        right_length = old_capacity - self.gap_end
        new_right_start = new_capacity - right_length

        new_buffer[:left_length] = self.buffer[:left_length]
        new_buffer[new_right_start:] = self.buffer[self.gap_end:]

        self.buffer = new_buffer
        self.gap_end = new_right_start

    def insert(self, text):
        if not isinstance(text, str):
            raise TypeError("insert expects a string")
        if not text:
            return

        self._ensure_gap(len(text))
        for char in text:
            self.buffer[self.gap_start] = char
            self.gap_start += 1

    def insert_at(self, position, text):
        self._move_gap(position)
        self.insert(text)

    def backspace(self, count=1):
        if count < 0 or count > self.gap_start:
            raise IndexError("not enough characters before the cursor")
        if count == 0:
            return

        new_start = self.gap_start - count
        for index in range(new_start, self.gap_start):
            self.buffer[index] = self.EMPTY
        self.gap_start = new_start

    def delete_forward(self, count=1):
        available = len(self.buffer) - self.gap_end
        if count < 0 or count > available:
            raise IndexError("not enough characters after the cursor")
        if count == 0:
            return

        for index in range(self.gap_end, self.gap_end + count):
            self.buffer[index] = self.EMPTY
        self.gap_end += count

    def delete_range(self, left, right):
        self._check_range(left, right)
        if left == right:
            return

        self._move_gap(left)
        new_end = self.gap_end + (right - left)
        for index in range(self.gap_end, new_end):
            self.buffer[index] = self.EMPTY
        self.gap_end = new_end

    def check_invariants(self):
        if not 0 <= self.gap_start <= self.gap_end <= len(self.buffer):
            return False
        if any(value is self.EMPTY for value in self.buffer[:self.gap_start]):
            return False
        if any(value is not self.EMPTY
               for value in self.buffer[self.gap_start:self.gap_end]):
            return False
        if any(value is self.EMPTY for value in self.buffer[self.gap_end:]):
            return False
        return True
```

Trong lớp trên, `insert(text)` chèn ngay tại con trỏ hiện tại. `insert_at(position, text)` di chuyển gap trước rồi chèn. Phương thức `delete_range` nhận đoạn nửa mở `[left,right)`.

## 13. Ví dụ sử dụng

```python
editor = GapBuffer("Hello world", initial_gap=4)

editor.move_cursor(6)       # giữa "Hello " và "world"
editor.insert("small ")
print(editor.to_string())
# Hello small world

editor.backspace()          # xóa dấu cách trước con trỏ
print(editor.to_string())
# Hello smallworld

editor.delete_forward()    # xóa ký tự ngay sau con trỏ
print(editor.to_string())

editor.insert_at(5, ",")
print(editor.to_string())

editor.delete_range(0, 2)
print(editor.to_string())

assert editor.check_invariants()
```

Kết quả chính xác phụ thuộc vị trí con trỏ sau mỗi thao tác; điều cần quan sát là các phương thức luôn thao tác trên chuỗi logic, còn phần trái/phải trong buffer có thể thay đổi vị trí vật lý.

## 14. Lập luận tính đúng đắn khi di chuyển gap

Xét chuỗi logic:

\[
T=L+R
\]

trong đó `L` là phần trái gap và `R` là phần phải gap.

**Di chuyển sang trái một vị trí:** ký tự cuối `L` được lấy ra và đặt làm ký tự đầu `R`. Chuỗi mới là:

\[
(L\text{ bỏ ký tự cuối})+
(\text{ký tự vừa chuyển}+R).
\]

Ghép lại vẫn đúng bằng `L+R` ban đầu.

**Di chuyển sang phải một vị trí:** ký tự đầu `R` được chuyển sang cuối `L`. Chuỗi logic cũng không đổi.

Vì mỗi bước di chuyển bảo toàn chuỗi ghép và chỉ thay đổi vị trí phân chia giữa `L` và `R`, lặp lại nhiều bước vẫn giữ nguyên văn bản. Chèn thêm ký tự vào cuối `L` làm ký tự mới xuất hiện ngay trước `R`, đúng vị trí con trỏ. Xóa ký tự bằng cách mở rộng gap chỉ loại bỏ ký tự ở biên `L` hoặc `R` khỏi chuỗi logic.

## 15. Độ phức tạp thời gian

Đặt:

- `n`: số ký tự logic hiện tại.
- `g`: số ô trống trong gap.
- `d`: khoảng cách giữa vị trí gap hiện tại và vị trí con trỏ đích.
- `k`: số ký tự được chèn hoặc xóa.

| Thao tác | Chi phí |
|---|---:|
| Đọc chuỗi logic để xuất nội dung | `O(n)` |
| Di chuyển gap một vị trí | `O(1)` |
| Di chuyển gap khoảng cách `d` | `O(d)` |
| Chèn `k` ký tự tại gap đủ rộng | `O(k)` |
| Backspace hoặc delete-forward `k` ký tự tại gap | `O(k)` |
| Xóa đoạn `[l,r)` sau khi gap tới `l` | `O(r-l)` để đánh dấu/điều chỉnh, ngoài chi phí di chuyển |
| Tăng dung lượng | `O(n)` |

Nếu người dùng gõ liên tục tại cùng vị trí, gap đã nằm dưới con trỏ và mỗi lần chèn một ký tự chỉ tốn `O(1)` khi còn chỗ. Khi gap đầy, tăng dung lượng có thể tốn `O(n)`, nhưng với tăng trưởng hình học, chi phí cấp phát được phân bổ trên nhiều lần chèn và chi phí chèn tại gap có thể xem là `O(1)` khấu hao.

Chuyển con trỏ từ đầu văn bản tới cuối văn bản có thể tốn `O(n)` vì gap phải đi qua từng ký tự. Gap buffer tối ưu chỉnh sửa cục bộ, không bảo đảm mọi thao tác vị trí tùy ý đều `O(1)`.

## 16. Bộ nhớ và locality

Gap buffer dùng một vùng nhớ liên tục có dung lượng `capacity`. Phần sử dụng là `n` ký tự; phần còn lại là `g` ô trống:

\[
capacity=n+g.
\]

Ưu điểm:

- Ít đối tượng node và con trỏ hơn cấu trúc cây.
- Dữ liệu liên tục nên tận dụng locality của cache khi đọc tuần tự.
- Chèn/xóa cục bộ không cần cấp phát node cho từng ký tự.

Đánh đổi:

- Phải dành bộ nhớ dự phòng cho gap.
- Khi tăng dung lượng, phải sao chép toàn bộ phần văn bản.
- Một gap duy nhất có thể không phù hợp nếu chỉnh sửa luân phiên ở nhiều vùng xa nhau.

Trong Python, mỗi ký tự trong list là một tham chiếu tới đối tượng chuỗi; vì vậy bộ nhớ thực tế lớn hơn nhiều so với một mảng byte hoặc mảng code unit trong editor viết bằng ngôn ngữ hệ thống. Code ở bài này ưu tiên làm rõ thuật toán, không phải layout tiết kiệm bộ nhớ nhất.

## 17. Unicode: “một ký tự” có thể có nhiều cách đếm

Văn bản hiện đại không chỉ gồm ASCII. Cần xác định đơn vị mà gap buffer dịch chuyển:

- **Byte:** đơn vị lưu trữ UTF-8; một ký tự có thể chiếm nhiều byte.
- **Code unit:** ví dụ UTF-16 dùng một hoặc hai code unit cho một code point.
- **Unicode code point:** một giá trị mã Unicode.
- **Grapheme cluster:** đơn vị gần với ký tự mà người dùng nhìn thấy; có thể gồm nhiều code point.

Ví dụ một chữ có dấu có thể được biểu diễn bằng một code point dựng sẵn hoặc bằng chữ cái cộng dấu kết hợp. Emoji gia đình có thể gồm nhiều code point nối bằng Zero Width Joiner. Nếu con trỏ di chuyển theo grapheme cluster nhưng gap buffer chỉ đếm byte, cần một lớp ánh xạ chỉ số để không đặt con trỏ vào giữa một chuỗi mã hóa.

Code Python ở bài này lặp qua chuỗi theo code point. Nó không tự gom các grapheme cluster. Một editor hướng người dùng cần tích hợp thư viện/thuật toán phân đoạn grapheme để thao tác xóa lùi, di chuyển trái/phải theo ký tự hiển thị đúng kỳ vọng.

## 18. Metadata dòng và chỉ mục văn bản

Gap buffer lưu nội dung ký tự nhưng không tự động trả lời nhanh mọi câu hỏi về cấu trúc văn bản, chẳng hạn:

- Vị trí byte hoặc code point của đầu dòng thứ `k`.
- Dòng hiện tại dài bao nhiêu.
- Vị trí ký tự thứ `p` trong dòng nào.
- Tổng số ký tự hoặc số dòng trong một đoạn lớn.

Một editor có thể duy trì thêm metadata:

- Mảng các vị trí xuống dòng.
- Chỉ mục line-start để chuyển từ số dòng sang offset.
- Bộ đếm số ký tự/dòng cho các vùng.

Nếu chỉ dùng một mảng line-start, chèn hoặc xóa newline có thể làm nhiều offset phía sau cần cập nhật. Khi tài liệu lớn và chỉnh sửa phân tán, có thể lưu các đoạn văn bản trong **rope** hoặc một cây chuỗi tăng cường. Mỗi node cây có thể lưu tổng số ký tự và số dòng trong subtree; các metadata này được cập nhật sau split, merge hoặc rotation để hỗ trợ truy cập theo offset/dòng.

Đây là mối liên hệ với cây tăng cường: cây lưu chuỗi có thể bổ sung thông tin subtree để trả lời truy vấn theo vị trí. Gap buffer vẫn hữu ích cho vùng đang chỉnh sửa cục bộ, nhưng không thay thế mọi chỉ mục cấu trúc văn bản.

## 19. So sánh gap buffer với các cấu trúc chuỗi khác

| Cấu trúc | Chèn/xóa gần vị trí hiện tại | Chỉnh sửa tại vị trí xa | Bộ nhớ và đặc điểm |
|---|---:|---:|---|
| Mảng động | Có thể `O(n)` do dịch phần đuôi | `O(n)` trong trường hợp xấu | Liên tục, truy cập chỉ số `O(1)` |
| Gap buffer | `O(1)` tại gap nếu đủ chỗ | `O(d)` để chuyển gap | Một mảng liên tục, cần vùng trống |
| Linked list | `O(1)` nếu đã có node/vị trí | `O(n)` để tìm vị trí | Nhiều node và pointer, truy cập chỉ số chậm |
| Piece table | Thêm nội dung thường chỉ cần append vào add buffer và cập nhật descriptor | Phụ thuộc cấu trúc quản lý pieces | Giữ buffer gốc, buffer thêm và danh sách đoạn tham chiếu |
| Rope | Thường `O(log n)` để split/concat hoặc chỉnh sửa theo vị trí | `O(log n)` với cây cân bằng | Cây các chunk, có metadata độ dài |
| Cây chuỗi tăng cường | Thường `O(log n)` theo chiều cao cây | `O(log n)` cho truy vấn/chỉnh sửa theo offset nếu được hỗ trợ | Metadata subtree như ký tự, byte hoặc số dòng |

Các con số phụ thuộc chi tiết triển khai. Piece table dùng danh sách descriptor đơn giản có thể tốn `O(p)` để tìm/sửa descriptor thứ `p`; khi dùng cây cân bằng trên pieces, thao tác theo vị trí có thể nhanh hơn. Rope cũng có thể dùng nhiều biến thể cây và kích thước chunk khác nhau.

## 20. Khi nào gap buffer phù hợp?

Gap buffer phù hợp khi:

- Người dùng chủ yếu gõ và xóa quanh một con trỏ đang hoạt động.
- Văn bản vừa hoặc lớn nhưng mô hình chỉnh sửa mang tính cục bộ.
- Cần cấu trúc tương đối đơn giản, dễ hiểu và truy cập tuần tự nhanh.
- Muốn hạn chế việc dịch phần đuôi sau mỗi ký tự được gõ.

Gap buffer kém phù hợp hơn khi:

- Nhiều con trỏ chỉnh sửa ở các vùng xa nhau và thay phiên hoạt động.
- Tài liệu rất lớn với chỉnh sửa phân tán liên tục.
- Cần split/concat nhiều đoạn văn bản độc lập.
- Cần truy vấn theo dòng/offset trên cây chỉ mục cân bằng.

Trong các trường hợp đó, piece table, rope hoặc cây chuỗi tăng cường có thể phù hợp hơn. Một editor cũng có thể kết hợp: dùng gap buffer cho vùng đang nhập và cấu trúc đoạn/cây cho phần còn lại.

## 21. Các biến thể và tối ưu

Một số hướng mở rộng:

1. **Gap lớn hơn ở vùng chỉnh sửa:** khi di chuyển con trỏ, có thể cấp gap đủ rộng cho một lượng gõ dự kiến.
2. **Tăng dung lượng hình học:** giảm số lần cấp phát và sao chép.
3. **Di chuyển theo khối:** dùng phép copy/move vùng nhớ thay vì vòng lặp từng ký tự, khi môi trường cho phép và hai vùng không gây ghi đè sai.
4. **Gap theo dòng hoặc nhiều gap:** có thể giảm chi phí khi chỉnh sửa phân tán nhưng làm quản lý phức tạp hơn.
5. **Kết hợp piece table:** dùng gap buffer cho đoạn đang hoạt động, còn nội dung cũ được giữ trong các buffer bất biến.
6. **Metadata phụ:** duy trì thông tin newline hoặc encoding để chuyển đổi offset nhanh hơn.

Tối ưu theo khối cần đặc biệt cẩn thận khi vùng nguồn và đích chồng lấn. Cần dùng thao tác tương đương `memmove`, không phải copy thông thường giả định hai vùng tách rời.

## 22. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách đúng |
|---|---|---|
| Xem gap là nội dung văn bản | Chuỗi xuất ra chứa ký tự rác | Ghép prefix và suffix, bỏ qua vùng gap |
| Chỉ tăng `gap_start` khi di chuyển gap trái | Thứ tự ký tự bị đảo hoặc mất | Dịch cả `gap_start`, `gap_end` và ký tự tương ứng |
| Di chuyển gap phải nhưng không chép ký tự suffix | Mất ký tự đầu phần phải | Chép `buffer[gap_end]` vào `buffer[gap_start]` trước khi tăng biên |
| Chèn khi gap không đủ chỗ | Ghi vượt dung lượng | Gọi ensure/grow trước khi ghi |
| Tăng dung lượng nhưng đặt suffix sai vị trí | Văn bản logic đổi thứ tự | Giữ prefix ở đầu, suffix căn về cuối |
| Xóa mà không mở rộng gap đúng phía | Xóa nhầm ký tự hoặc để ký tự cũ xuất hiện | Backspace mở rộng trái; delete-forward mở rộng phải |
| Nhầm chỉ số logic với chỉ số vật lý | Đọc sai vị trí sau gap | Dùng phép ánh xạ qua hai vùng |
| Giả định mọi thao tác chèn đều `O(1)` | Đánh giá thấp chi phí di chuyển gap/grow | Tính `O(d)` và chi phí cấp phát |
| Không xử lý gap rộng bằng 0 | Di chuyển hoặc chèn có thể lỗi | Di chuyển biên logic và tạo gap trước khi insert |
| Coi code point là ký tự hiển thị | Xóa dấu kết hợp hoặc emoji không đúng | Xử lý grapheme cluster ở tầng editor |
| Không cập nhật chỉ mục dòng | Offset dòng sau newline bị sai | Cập nhật metadata hoặc dùng chỉ mục cây |
| Giả định gap buffer tốt cho chỉnh sửa phân tán | Di chuyển gap qua lại tốn nhiều thời gian | Cân nhắc rope/piece table/cây chuỗi |

## 23. Bài tập vận dụng

**Bài 1 — Biểu diễn.** Văn bản `"ABCDE"` có gap sau hai ký tự. Hãy mô tả `gap_start`, `gap_end` và hai phần trái/phải.

**Gợi ý:** Phần trái là `"AB"`, phần phải là `"CDE"`; độ rộng gap phụ thuộc capacity còn lại.

**Bài 2 — Bất biến.** Vì sao độ dài logic bằng `gap_start + capacity - gap_end`?

**Gợi ý:** Đó là số ô đang dùng ở phần trái cộng số ô đang dùng ở phần phải.

**Bài 3 — Di chuyển trái.** Khi gap ở sau `"ABC"` và di chuyển trái một vị trí, ký tự nào được chuyển sang phía phải?

**Gợi ý:** `"C"` trở thành ký tự đầu của phần phải.

**Bài 4 — Di chuyển phải.** Khi gap ở trước `"CDE"` và di chuyển phải hai vị trí, ký tự nào được đưa sang trái?

**Gợi ý:** `"C"` rồi `"D"`.

**Bài 5 — Insert.** Gap nằm ngay tại vị trí `p` và còn đủ chỗ. Chèn `k` ký tự tốn bao nhiêu?

**Gợi ý:** `O(k)` để ghi chuỗi; một ký tự là `O(1)`.

**Bài 6 — Backspace.** Vì sao backspace có thể chỉ cần giảm `gap_start`?

**Gợi ý:** Ký tự cuối phần trái bị đưa vào gap nên không còn thuộc chuỗi logic.

**Bài 7 — Delete range.** Muốn xóa `[l,r)`, vì sao phải di chuyển gap tới `l` trước?

**Gợi ý:** Khi gap ở `l`, đoạn cần xóa bắt đầu ngay tại đầu phần phải; chỉ cần mở rộng `gap_end`.

**Bài 8 — Grow.** Vì sao phần phải thường được chép về cuối buffer mới khi tăng capacity?

**Gợi ý:** Để tạo một gap lớn hơn ở giữa mà vẫn giữ nguyên thứ tự prefix/suffix.

**Bài 9 — Complexity.** Di chuyển con trỏ từ đầu tới cuối văn bản dài `n` có thể tốn bao nhiêu?

**Gợi ý:** `O(n)` vì gap đi qua từng ký tự.

**Bài 10 — Unicode.** Vì sao một code point chưa chắc tương ứng một ký tự mà người dùng nhìn thấy?

**Gợi ý:** Dấu kết hợp và emoji ghép có thể gồm nhiều code point tạo thành một grapheme cluster.

**Bài 11 — Chọn cấu trúc.** Ứng dụng thường xuyên sửa nhiều vị trí xa nhau trong một tài liệu lớn nên cân nhắc gì?

**Gợi ý:** Piece table, rope hoặc cây chuỗi tăng cường thay cho một gap duy nhất.

**Bài 12 — Kiểm thử.** Hãy so sánh `to_string()` sau chuỗi thao tác insert, move, backspace, delete-forward với một chuỗi Python làm oracle.

**Gợi ý:** Sau mỗi thao tác, kiểm tra cả văn bản logic lẫn `check_invariants()`.

## 24. Checklist khi triển khai gap buffer

Trước khi đưa gap buffer vào sử dụng, hãy kiểm tra:

1. **Representation:** buffer có hai vùng nội dung và một vùng gap?
2. **Indices:** `gap_start` và `gap_end` có luôn nằm trong capacity?
3. **Cursor:** vị trí con trỏ logic có bằng `gap_start`?
4. **Logical text:** xuất nội dung có bỏ qua vùng gap?
5. **Move left:** ký tự cuối prefix có được chuyển đúng sang suffix?
6. **Move right:** ký tự đầu suffix có được chuyển đúng sang prefix?
7. **Insert:** gap có đủ chỗ trước khi ghi?
8. **Delete:** backspace và delete-forward có mở rộng đúng phía?
9. **Delete range:** gap có được chuyển tới đầu đoạn trước khi xóa?
10. **Resize:** prefix/suffix có giữ nguyên thứ tự khi cấp phát lại?
11. **Empty gap:** có xử lý trường hợp gap rộng bằng `0`?
12. **Complexity:** có tính chi phí di chuyển gap và tăng capacity?
13. **Unicode:** đơn vị chỉ số là byte, code unit, code point hay grapheme?
14. **Metadata:** chỉ mục newline/offset có được cập nhật?
15. **Workload:** chỉnh sửa có chủ yếu tập trung quanh một vị trí?
16. **Alternative:** nếu chỉnh sửa phân tán, đã cân nhắc rope hoặc piece table?

## 25. Tổng kết

**Gap buffer lưu văn bản trong một mảng có vùng trống đặt ngay tại vị trí con trỏ.** Văn bản logic là phần trước gap nối với phần sau gap. Chèn dùng các ô trống ở đầu gap; backspace và delete-forward mở rộng gap về trái hoặc phải. Khi con trỏ di chuyển, các ký tự được chuyển qua gap để giữ nguyên thứ tự văn bản.

Với gap đã nằm đúng vị trí, chèn hoặc xóa cục bộ tốn `O(1)` cho một ký tự; chèn/xóa `k` ký tự tốn `O(k)`. Di chuyển gap khoảng cách `d` tốn `O(d)`, còn tăng dung lượng tốn `O(n)` nhưng có thể phân bổ khấu hao bằng chiến lược tăng hình học. Vì vậy gap buffer phù hợp với chỉnh sửa tập trung quanh một con trỏ và có locality tốt.

Một gap duy nhất không tối ưu cho nhiều chỉnh sửa phân tán. Khi cần truy vấn hoặc chỉnh sửa theo offset/dòng trên tài liệu lớn, piece table, rope hoặc cây chuỗi tăng cường với metadata subtree có thể phù hợp hơn. Cần xác định rõ đơn vị ký tự Unicode và cách duy trì chỉ mục dòng để gap buffer hoạt động đúng trong một trình soạn thảo thực tế.
