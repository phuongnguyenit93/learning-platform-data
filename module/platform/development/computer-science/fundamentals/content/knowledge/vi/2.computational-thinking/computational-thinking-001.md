# Phân rã vấn đề thành các phần có trách nhiệm rõ ràng

Một chương trình có thể giải đúng bài toán ở quy mô nhỏ nhưng trở nên khó hiểu, khó kiểm thử và dễ phát sinh lỗi khi yêu cầu thay đổi. Một nguyên nhân thường gặp là mọi việc bị trộn vào cùng một đoạn xử lý: đọc dữ liệu, kiểm tra đầu vào, tính toán, lưu kết quả và trả thông báo. **Phân rã vấn đề** (problem decomposition) là kỹ năng tư duy tính toán giúp biến một nhiệm vụ lớn thành những phần nhỏ có mục đích, đầu vào, đầu ra và ranh giới trách nhiệm rõ ràng.

Bài học thuộc chương **Tư duy tính toán** trong nền tảng **COMPUTER_SCIENCE_FUNDAMENTALS**. Kỹ năng này kết nối trực tiếp với biểu diễn thông tin, logic, thuật toán, cấu trúc dữ liệu và độ phức tạp; về sau, cùng cách suy nghĩ ấy còn giúp thiết kế chương trình tương tác với hệ điều hành, mạng và cơ sở dữ liệu.

## 1. Kết quả cần đạt

Sau bài học, bạn có thể:

1. Giải thích vì sao cần chia một bài toán thành những phần có trách nhiệm độc lập, và phân biệt việc *chia nhỏ công việc* với việc *thiết kế ranh giới tốt*.
2. Xác định mục tiêu, dữ liệu, quy tắc nghiệp vụ, điều kiện đúng và các tình huống lỗi trước khi viết chương trình.
3. Phác thảo các thành phần thông qua **trách nhiệm – đầu vào – đầu ra – quy tắc bảo đảm**, nhận ra thành phần nào đang ôm quá nhiều việc.
4. Kết hợp các phần thành một luồng xử lý có thể kiểm thử; đánh giá chi phí thời gian, bộ nhớ và ảnh hưởng của thay đổi.
5. Nhận biết khi nào cần thay đổi cách phân rã nếu chương trình phải xử lý dữ liệu lớn, truy cập đồng thời hoặc giao tiếp với dịch vụ bên ngoài.

## 2. Phân rã là gì, và thế nào là một trách nhiệm rõ ràng?

Xét yêu cầu: “Từ nhật ký học tập, hãy cho biết ba bài học được xem nhiều nhất”. Nhìn bề ngoài, ta chỉ cần đếm và sắp xếp. Nhưng nhật ký có thể chứa dòng không hợp lệ, sự kiện được gửi lại khi mạng chập chờn, nhiều bài có cùng lượt xem, và người dùng có thể yêu cầu một số lượng kết quả khác ba. Nếu viết tất cả trong một hàm, các quy tắc này dễ bị lẫn vào nhau.

**Phân rã** là nhận diện các công việc con và mối quan hệ giữa chúng để giải quyết mục tiêu chung. Một phần được coi là có *trách nhiệm rõ ràng* khi có thể trả lời:

- **Nó làm gì?** Một mục đích chính có thể mô tả bằng một câu cụ thể.
- **Nó nhận và trả gì?** Kiểu dữ liệu, ý nghĩa của từng trường và quy ước kết quả đã được xác định.
- **Nó bảo đảm điều gì?** Các điều kiện đúng, trường hợp biên và cách báo lỗi được nêu rõ.
- **Nó phụ thuộc vào đâu?** Những dữ liệu hoặc thành phần mà nó cần biết để hoàn thành việc của mình.
- **Khi nào phải sửa nó?** Một thay đổi yêu cầu có thể được khoanh vùng vào đúng nơi chịu trách nhiệm.

Ví dụ, “kiểm tra một sự kiện có đủ mã sự kiện và mã bài học hay không” là một trách nhiệm cụ thể. “Xử lý toàn bộ học tập” quá mơ hồ để kiểm thử hay giao việc. Ngược lại, chia thành các hàm chỉ gọi nhau rồi không tạo thêm ý nghĩa cũng không đem lại lợi ích.

Hai đặc tính thiết kế hữu ích:

| Tiêu chí | Ý nghĩa | Dấu hiệu tích cực |
| --- | --- | --- |
| **Gắn kết cao** (*high cohesion*) | Các thao tác trong cùng một phần cùng phục vụ một mục đích. | Thành phần chuẩn hóa chỉ quan tâm đến biểu diễn và tính hợp lệ của sự kiện. |
| **Phụ thuộc thấp** (*low coupling*) | Một phần cần biết càng ít chi tiết nội bộ của phần khác càng tốt. | Bộ đếm nhận danh sách sự kiện hợp lệ, không cần biết dữ liệu đến từ tệp, API hay cơ sở dữ liệu. |

“Một trách nhiệm” không nhất thiết là “một dòng lệnh”, “một hàm” hoặc “một lớp”. Ranh giới tốt dựa trên **quy tắc và lý do cần thay đổi**, chứ không dựa trên số dòng mã.

### Phân rã liên hệ với các ý tưởng tư duy tính toán khác ra sao?

| Ý tưởng | Câu hỏi trọng tâm | Vai trò trong ví dụ |
| --- | --- | --- |
| Phân rã (*decomposition*) | Bài toán gồm những phần nào? | Chuẩn hóa, khử trùng, đếm, xếp hạng. |
| Nhận diện mẫu (*pattern recognition*) | Những phần nào lặp lại cùng kiểu xử lý? | Mỗi sự kiện đều cần kiểm tra cùng hai trường mã. |
| Trừu tượng hóa (*abstraction*) | Giữ thông tin nào, bỏ chi tiết nào? | Bộ đếm chỉ cần mã bài học, không cần biết giao diện gửi sự kiện. |
| Thiết kế thuật toán (*algorithm design*) | Mỗi phần phải thực hiện các bước nào? | Dùng bảng băm để ghi nhận sự kiện đã thấy và cộng số lượt xem. |

Phân rã cũng khác với **chia để trị** (*divide and conquer*). Chia để trị là một chiến lược thuật toán: chia dữ liệu thành các bài toán con cùng dạng, giải rồi kết hợp (ví dụ, sắp xếp trộn). Phân rã trách nhiệm thường chia thành các nhiệm vụ *khác nhau* như xác thực, tính toán và trình bày. Hai cách có thể được kết hợp nhưng không đồng nghĩa.

## 3. Bắt đầu từ đặc tả, không bắt đầu từ tên hàm

Ta xây dựng một chức năng thống kê cho nền tảng học tập. Mỗi lần mở một bài học tạo ra một sự kiện với hai trường:

| Trường | Kiểu dữ liệu | Ý nghĩa |
| --- | --- | --- |
| `event_id` | Chuỗi không rỗng | Mã duy nhất cho **một lượt xem**; nếu mạng gửi lại cùng lượt xem, mã này giữ nguyên. |
| `lesson_id` | Chuỗi không rỗng | Mã của bài học được xem. |

Ví dụ dữ liệu đầu vào:

```json
[
  {"event_id": "e-01", "lesson_id": "cs-01"},
  {"event_id": "e-02", "lesson_id": "net-01"},
  {"event_id": "e-01", "lesson_id": "cs-01"},
  {"event_id": "e-03", "lesson_id": "cs-01"}
]
```

Sự kiện thứ ba là bản gửi lại của `e-01`, vì vậy không được tính thành một lượt xem mới. Kết quả khi yêu cầu hai bài đứng đầu là:

```text
[("cs-01", 2), ("net-01", 1)]
```

Để các thành phần có thể làm việc nhất quán, cần định nghĩa trước **hợp đồng bài toán**:

1. Dữ liệu đầu vào là một tập sự kiện; mỗi sự kiện phải chứa `event_id` và `lesson_id` là chuỗi không rỗng sau khi bỏ khoảng trắng đầu, cuối.
2. Mỗi `event_id` chỉ được tính một lần **trong cùng lượt xử lý**. Bản gửi lại với cùng mã và cùng bài học bị bỏ qua.
3. Nếu hai sự kiện có cùng `event_id` nhưng chỉ sang hai `lesson_id` khác nhau, dữ liệu mâu thuẫn: phát sinh lỗi, không âm thầm chọn một bản.
4. Số `k` bài đứng đầu phải là số nguyên không âm; `k = 0` cho kết quả rỗng. Nếu ít hơn `k` bài, trả tất cả bài có mặt.
5. Xếp hạng theo lượt xem giảm dần; nếu bằng nhau, sắp theo mã bài học tăng dần để kết quả ổn định.
6. Đầu vào rỗng trả danh sách rỗng. Dữ liệu không hợp lệ phải được báo lỗi, không được tùy tiện ghi nhận thành kết quả hợp lệ.
7. Mã được so sánh **có phân biệt chữ hoa/chữ thường**. Chỉ loại khoảng trắng ở hai đầu; không tự ý gộp các mã khác nhau.

Các quy tắc này xác định **điều kiện đúng** (*invariants*) của hệ thống: một sự kiện hợp lệ được đếm tối đa một lần; không có lượt xem giả do gửi lại; mọi kết quả đều tuân thủ thứ tự công bố. Một bản đặc tả như vậy là nền tảng để phân rã, kiểm thử và phát hiện tranh chấp trách nhiệm.

## 4. Phân rã theo luồng dữ liệu và trách nhiệm

Ta vẽ luồng xử lý bằng những bước có thể mô tả độc lập:

```mermaid
flowchart TD
    A["Sự kiện đầu vào"] --> B["Kiểm tra và chuẩn hóa"]
    B --> C["Khử sự kiện trùng"]
    C --> D["Đếm theo bài học"]
    D --> E["Xếp hạng và chọn k bài"]
    E --> F["Kết quả thống kê"]
```

Sơ đồ mô tả **dữ liệu thay đổi hình dạng như thế nào**, không chỉ là thứ tự viết mã. Khi một bước trả về một dạng dữ liệu dễ hiểu, bước tiếp theo có thể hoạt động mà không cần biết chi tiết bên trong bước trước.

| Thành phần | Trách nhiệm chính | Nhận vào | Trả ra / bảo đảm |
| --- | --- | --- | --- |
| **Chuẩn hóa** | Kiểm tra hai trường bắt buộc, bỏ khoảng trắng thừa. | Một bản ghi thô. | Cặp `(event_id, lesson_id)` hợp lệ hoặc lỗi rõ ràng. |
| **Khử trùng** | Quyết định một sự kiện đã xuất hiện chưa, phát hiện mã mâu thuẫn. | Các cặp mã đã chuẩn hóa. | Các cặp sự kiện duy nhất theo `event_id`. |
| **Tổng hợp** | Cộng số lượt xem cho từng bài học. | Các sự kiện duy nhất. | Ánh xạ `lesson_id → lượt_xem`. |
| **Xếp hạng** | Áp dụng quy tắc thứ tự và giới hạn kết quả. | Bảng đếm và `k`. | Danh sách tối đa `k` cặp `(lesson_id, số_lượt)`. |
| **Điều phối** | Kết nối các phần theo trình tự đã định. | Đầu vào ban đầu và `k`. | Kết quả cuối hoặc lỗi từ thành phần tương ứng. |

Lưu ý: điều phối *biết các bước cần gọi*, nhưng không tự thực hiện lại quy tắc khử trùng hoặc xếp hạng. Đây là ranh giới quan trọng. Nếu cùng một quy tắc được chép vào nhiều thành phần, khi thay đổi sẽ rất dễ sửa sót.

### Một “thẻ trách nhiệm” cho từng phần

Trước khi viết mã, có thể mô tả mỗi phần bằng mẫu:

```text
Tên: Khử trùng sự kiện
Mục đích: Chỉ giữ một bản cho mỗi event_id trong một lượt xử lý
Đầu vào: Dãy (event_id, lesson_id) hợp lệ
Đầu ra: Danh sách sự kiện duy nhất, giữ thứ tự xuất hiện đầu tiên
Quy tắc: Cùng event_id + cùng lesson_id thì bỏ qua bản sau
Lỗi: Cùng event_id + khác lesson_id thì báo lỗi dữ liệu mâu thuẫn
Không chịu trách nhiệm: Đọc mạng, tính top k, ghi cơ sở dữ liệu
```

Nếu khó điền mục “không chịu trách nhiệm”, có thể ranh giới vẫn quá mơ hồ. Tương tự, nếu hai phần cùng nhận trách nhiệm quyết định một sự kiện có hợp lệ hay không, cần chọn một nơi làm chủ quy tắc đó.

## 5. Hiện thực hóa bằng Python: mỗi hàm có một mục đích

Ví dụ sau sử dụng Python 3.10 trở lên. Các hàm lõi **không đọc tệp, không gửi yêu cầu mạng và không ghi cơ sở dữ liệu**; chúng biến đổi dữ liệu đã được truyền vào. Nhờ vậy, có thể kiểm thử từng phần mà không cần dựng cả hệ thống.

```python
from collections.abc import Iterable, Mapping

Event = tuple[str, str]  # (event_id, lesson_id)


def normalize_event(raw: Mapping[str, object]) -> Event:
    """Kiểm tra và chuẩn hóa một sự kiện thô."""
    if not isinstance(raw, Mapping):
        raise ValueError("Sự kiện phải là một bản ghi khóa-giá trị")

    event_id = raw.get("event_id")
    lesson_id = raw.get("lesson_id")
    if not isinstance(event_id, str) or not event_id.strip():
        raise ValueError("event_id phải là chuỗi không rỗng")
    if not isinstance(lesson_id, str) or not lesson_id.strip():
        raise ValueError("lesson_id phải là chuỗi không rỗng")

    return event_id.strip(), lesson_id.strip()


def deduplicate(events: Iterable[Event]) -> list[Event]:
    """Giữ sự kiện đầu tiên của mỗi event_id; từ chối mã mâu thuẫn."""
    seen: dict[str, str] = {}
    unique: list[Event] = []

    for event_id, lesson_id in events:
        if event_id in seen:
            if seen[event_id] != lesson_id:
                raise ValueError(
                    f"event_id {event_id!r} gắn với nhiều lesson_id"
                )
            continue

        seen[event_id] = lesson_id
        unique.append((event_id, lesson_id))

    return unique


def count_by_lesson(events: Iterable[Event]) -> dict[str, int]:
    """Đếm số sự kiện theo bài học."""
    counts: dict[str, int] = {}
    for _event_id, lesson_id in events:
        counts[lesson_id] = counts.get(lesson_id, 0) + 1
    return counts


def top_k(counts: Mapping[str, int], k: int) -> list[tuple[str, int]]:
    """Xếp theo lượt giảm dần, mã tăng dần, lấy tối đa k bài."""
    if isinstance(k, bool) or not isinstance(k, int) or k < 0:
        raise ValueError("k phải là số nguyên không âm")

    ordered = sorted(counts.items(), key=lambda x: (-x[1], x[0]))
    return ordered[:k]


def summarize_views(
    raw_events: Iterable[Mapping[str, object]], k: int
) -> list[tuple[str, int]]:
    """Điều phối các bước để tạo thống kê bài học."""
    normalized = (normalize_event(raw) for raw in raw_events)
    unique = deduplicate(normalized)
    counts = count_by_lesson(unique)
    return top_k(counts, k)
```

Sử dụng:

```python
events = [
    {"event_id": "e-01", "lesson_id": "cs-01"},
    {"event_id": "e-02", "lesson_id": "net-01"},
    {"event_id": "e-01", "lesson_id": "cs-01"},
    {"event_id": "e-03", "lesson_id": "cs-01"},
]

print(summarize_views(events, 2))
# [('cs-01', 2), ('net-01', 1)]
```

Hãy quan sát những điểm then chốt:

- `normalize_event` chỉ đảm nhiệm một sự kiện, không biết cả danh sách dài bao nhiêu.
- `deduplicate` biết rằng mã sự kiện xác định duy nhất một lượt xem; nó không cần biết cách xếp hạng.
- `count_by_lesson` chỉ nhận những sự kiện đã được xử lý trùng lặp theo hợp đồng của luồng xử lý. Nó cộng dồn bằng một bảng ánh xạ.
- `top_k` không cần biết sự kiện đến từ đâu hay bị gửi lặp bao nhiêu lần.
- `summarize_views` là nơi đọc được *câu chuyện xử lý*. Mỗi dòng mô tả một bước có ý nghĩa.

Các tên hàm và kiểu dữ liệu trả về tạo thành **giao diện giữa các phần**. Nếu đầu ra của một hàm không đúng giao diện đã hứa, lỗi có thể lan qua những hàm phía sau. Vì vậy, ranh giới không chỉ giúp chia việc mà còn chỉ ra **nơi kiểm chứng**.

### Vì sao không viết một hàm thật dài?

Giả sử yêu cầu đổi từ “mã bài học tăng dần khi bằng điểm” sang “mã bài học giảm dần”. Với cách phân rã trên, thay đổi nằm tại `top_k` và kiểm thử tương ứng. Nếu doanh nghiệp quyết định `event_id` phải thỏa một mẫu định dạng mới, chủ yếu cần sửa `normalize_event`. Một hàm ôm toàn bộ luồng xử lý buộc người sửa phải đọc lại và có nguy cơ ảnh hưởng cả phần không liên quan.

Tuy vậy, **không nên phân rã máy móc**: tách một câu lệnh cộng thành ba hàm chỉ để tăng số hàm có thể làm luồng xử lý khó theo dõi hơn. Chỉ tách khi có trách nhiệm đủ ý nghĩa, quy tắc riêng, khả năng tái sử dụng hoặc giá trị kiểm thử.

## 6. Kiểm thử đúng ranh giới

Vì mỗi phần có hợp đồng riêng, ta có thể kiểm tra từ nhỏ đến lớn. Đoạn mã dưới đây dùng `assert` của Python để minh họa; trong dự án thực tế, có thể chuyển thành kiểm thử tự động với bộ công cụ của dự án.

```python
# Chuẩn hóa: loại khoảng trắng đầu/cuối.
assert normalize_event({
    "event_id": " e-01 ", "lesson_id": " cs-01 "
}) == ("e-01", "cs-01")

# Khử trùng: bản gửi lại không trở thành lượt xem mới.
assert deduplicate([
    ("e-01", "cs-01"),
    ("e-01", "cs-01"),
    ("e-02", "net-01"),
]) == [("e-01", "cs-01"), ("e-02", "net-01")]

# Tổng hợp: kiểm thử riêng, không cần gọi hệ thống nguồn.
assert count_by_lesson([
    ("e-01", "cs-01"),
    ("e-02", "cs-01"),
    ("e-03", "net-01"),
]) == {"cs-01": 2, "net-01": 1}

# Xếp hạng: cùng số lượt thì sắp theo mã tăng dần.
assert top_k({"z": 2, "a": 2, "m": 1}, 2) == [
    ("a", 2), ("z", 2)
]

# Luồng tổng thể và các trường hợp biên.
assert summarize_views(events, 2) == [
    ("cs-01", 2), ("net-01", 1)
]
assert summarize_views([], 3) == []
assert summarize_views(events, 0) == []
```

Cần thử cả tình huống **phải từ chối**, chẳng hạn mã rỗng, `k` âm, và hai bản ghi có cùng `event_id` nhưng khác `lesson_id`:

```python
try:
    summarize_views([
        {"event_id": "e-01", "lesson_id": "cs-01"},
        {"event_id": "e-01", "lesson_id": "net-01"},
    ], 2)
except ValueError:
    pass  # Đúng hợp đồng: dữ liệu mâu thuẫn bị từ chối.
else:
    raise AssertionError("Phải phát hiện event_id mâu thuẫn")
```

Một bộ kiểm thử có ích kiểm tra cả **hợp đồng giữa các phần**: bộ khử trùng nhận cặp mã đã chuẩn hóa, bộ đếm nhận các sự kiện duy nhất, bộ xếp hạng nhận bảng đếm. Nếu một thay đổi làm sai một hợp đồng, sẽ biết nơi bắt đầu tìm lỗi thay vì chỉ thấy “báo cáo cuối cùng sai”.

## 7. Lựa chọn biểu diễn dữ liệu và đánh giá độ phức tạp

Phân rã không kết thúc ở tên thành phần; cần chọn cấu trúc dữ liệu phù hợp với **câu hỏi mà thành phần phải trả lời**.

| Câu hỏi | Cấu trúc trong ví dụ | Lý do |
| --- | --- | --- |
| Mã sự kiện này từng xuất hiện chưa, và thuộc bài nào? | `dict[event_id] = lesson_id` | Tra cứu và phát hiện mâu thuẫn hiệu quả. |
| Các sự kiện được giữ lại là gì? | `list[(event_id, lesson_id)]` | Duy trì thứ tự xuất hiện đầu tiên. |
| Mỗi bài có bao nhiêu lượt xem? | `dict[lesson_id] = count` | Cập nhật số đếm cho từng mã bài. |
| Bài nào đứng đầu? | Danh sách cặp sau khi `sorted` | Áp dụng được thứ tự theo hai tiêu chí. |

Đặt:

- `n`: số sự kiện đầu vào, gồm cả bản gửi lại;
- `u`: số sự kiện có `event_id` duy nhất;
- `p`: số bài học xuất hiện trong các sự kiện duy nhất; khi đó `p ≤ u ≤ n`.

Với giả định thao tác băm và so sánh mã có chi phí trung bình hằng số (các mã không quá dài), ta có:

| Bước | Thời gian ước lượng | Bộ nhớ tăng thêm |
| --- | --- | --- |
| Chuẩn hóa rồi khử trùng | `O(n)` trung bình | `O(u)` cho bảng mã đã thấy và danh sách giữ lại |
| Đếm theo bài học | `O(u)` trung bình | `O(p)` cho bảng đếm |
| Sắp xếp `p` bài và lấy `k` | `O(p log p)` | Đến `O(p)` cho danh sách xếp hạng |
| **Toàn bộ** | **`O(n + p log p)` trung bình** | **`O(u + p)`** ngoài dữ liệu đầu vào |

Số phần được tách ra **không tự động làm chương trình nhanh hơn**. Trái lại, giữ danh sách `unique` có thể tốn thêm bộ nhớ để đổi lấy sự dễ hiểu và khả năng kiểm thử. Với lượng dữ liệu rất lớn, có thể phối hợp khử trùng và đếm theo kiểu streaming để giảm bộ nhớ trung gian, nhưng phải giữ nguyên hợp đồng “mỗi `event_id` được tính một lần”. Nếu chỉ cần `k` nhỏ trong khi `p` rất lớn, có thể xem xét thuật toán chọn `k` phần tử bằng heap thay cho sắp xếp toàn bộ.

Ở đây, **tính đúng đắn được xác định trước**, còn tối ưu hóa dựa trên dữ liệu đo đạc và giới hạn thực tế. Một cách phân rã tốt giúp thấy được bước nào chiếm thời gian hoặc bộ nhớ mà không buộc thay đổi mọi thành phần.

## 8. Khi yêu cầu thay đổi, ranh giới có còn hữu ích?

Thiết kế trách nhiệm có thể kiểm tra bằng cách đặt ra các thay đổi:

| Yêu cầu mới | Phần thay đổi chủ yếu | Phần nên giữ nguyên |
| --- | --- | --- |
| Chặn `event_id` chứa ký tự không cho phép. | Chuẩn hóa/kiểm tra đầu vào. | Đếm và xếp hạng. |
| Một lần gửi lại phải bị từ chối thay vì được bỏ qua. | Quy tắc khử trùng. | Chuẩn hóa và đếm theo bài. |
| Trả cả các bài có số lượt bằng nhau ở hạng cuối. | Quy tắc lựa chọn kết quả tại xếp hạng. | Khử trùng và đếm. |
| Nhận sự kiện từ hàng đợi thông điệp thay vì một tệp. | Bộ phận tiếp nhận dữ liệu bên ngoài luồng tính toán. | Các hàm tính toán nếu vẫn nhận cùng kiểu dữ liệu. |
| Giao diện cần kết quả dạng JSON. | Bộ phận trình bày/serialize sau thống kê. | Các quy tắc thống kê. |

Nếu mỗi thay đổi nhỏ đều kéo theo việc sửa nhiều phần không liên quan, đó có thể là dấu hiệu **ranh giới đang đặt sai**. Ngược lại, nếu mỗi thay đổi chỉ cần sửa một nơi và kiểm thử được tác động, cách phân rã đang phát huy tác dụng.

Không phải mọi yêu cầu đều chỉ sửa đúng một phần. Khi **quy tắc nghiệp vụ** thực sự thay đổi, ví dụ chuyển từ “lượt xem duy nhất” sang “số người dùng duy nhất”, có thể phải bổ sung `user_id`, thay đổi khóa khử trùng và cả định nghĩa phép đếm. Phân rã có giá trị vì làm rõ những hợp đồng nào phải thay đổi cùng nhau, không phải vì bảo đảm mọi thay đổi hoàn toàn độc lập.

## 9. Từ một thuật toán tới hệ thống vận hành thực tế

Ví dụ Python chạy với dữ liệu nằm trong bộ nhớ, thích hợp để hiểu thuật toán. Trong ứng dụng thật, dữ liệu có thể đi qua nhiều máy và sống lâu hơn một lần chạy. Lúc này cần thêm **ranh giới giữa tính toán và tác động bên ngoài**.

```mermaid
flowchart LR
    A["Ứng dụng học tập"] -->|HTTP / sự kiện| B["Bộ tiếp nhận"]
    B --> C["Kiểm tra dữ liệu"]
    C --> D[("Cơ sở dữ liệu sự kiện")]
    D --> E["Bộ thống kê"]
    E --> F["API / báo cáo"]
```

### 9.1. Mạng: gửi lại không đồng nghĩa với lượt mới

Khi kết nối mạng lỗi, phía gửi có thể không biết yêu cầu đã được nhận hay chưa và thử gửi lại. Vì vậy, cần một `event_id` ổn định qua các lần gửi của **cùng một sự kiện**. Đây là cơ sở của tính *idempotent*: xử lý lại một sự kiện không làm thay đổi số lượt xem đã ghi nhận.

Trong ví dụ bộ nhớ, bảng `seen` chỉ tồn tại trong một lần chạy `summarize_views`. Chạy hàm lần nữa với nhóm dữ liệu khác sẽ tạo bảng mới. Do đó, **khử trùng trong một lô không bảo đảm chống đếm trùng qua nhiều lô hay nhiều tiến trình**. Nếu hệ thống cần đảm bảo trên toàn bộ lịch sử, phải duy trì quy tắc ở nơi lưu dữ liệu lâu dài.

### 9.2. Cơ sở dữ liệu và tính đồng thời

Giả sử hai tiến trình nhận cùng `event_id` cùng lúc. Cách làm “kiểm tra chưa có rồi mới ghi” trong hai bước riêng biệt có thể xảy ra:

1. Tiến trình A kiểm tra: chưa thấy `e-01`.
2. Tiến trình B kiểm tra: cũng chưa thấy `e-01`.
3. A và B đều ghi, làm lượt xem bị tăng hai lần.

Đây là một **điều kiện tranh chấp** (*race condition*). Trách nhiệm đảm bảo mỗi `event_id` được ghi một lần cần được thực thi bằng cơ chế nguyên tử phù hợp, chẳng hạn **ràng buộc duy nhất (UNIQUE) trên `event_id` cùng một thao tác ghi/transaction** ở cơ sở dữ liệu. Bộ đếm chỉ tăng khi việc ghi nhận sự kiện mới thực sự thành công. Thiết kế chính xác phụ thuộc hệ quản trị dữ liệu và yêu cầu nhất quán; một câu lệnh “SELECT rồi INSERT” tách rời không đủ bảo đảm.

### 9.3. Hệ điều hành và phạm vi trạng thái

Các tiến trình thường có không gian bộ nhớ riêng; bảng `seen` trong một tiến trình không tự xuất hiện ở tiến trình khác. Ngay cả trong một tiến trình có nhiều luồng, việc cùng sửa một cấu trúc dữ liệu chia sẻ phải được đồng bộ đúng cách. Vì thế, ranh giới trách nhiệm còn giúp xác định **ai sở hữu trạng thái, trạng thái tồn tại bao lâu và thao tác nào phải nguyên tử**.

### 9.4. Phân rã logic không nhất thiết là tách dịch vụ

Việc chia thành các hàm hay mô-đun **không có nghĩa** mỗi phần phải chạy trên một máy, một tiến trình hoặc một microservice. Tách ra các dịch vụ qua mạng làm phát sinh độ trễ, lỗi giao tiếp, quan sát hệ thống và bài toán nhất quán dữ liệu. Với một chức năng thống kê nhỏ, một ứng dụng duy nhất chứa các mô-đun rõ ràng thường đã đủ. Chỉ thay đổi ranh giới triển khai khi có yêu cầu thực tế về quy mô, quản trị, bảo mật hoặc vận hành.

## 10. Cách nhận biết ranh giới kém

Một số lỗi phổ biến khi phân rã:

| Dấu hiệu | Tác hại | Cách điều chỉnh |
| --- | --- | --- |
| Một hàm vừa đọc API, kiểm tra dữ liệu, tính số liệu, lưu DB và định dạng báo cáo. | Khó kiểm thử; lỗi bên ngoài trộn với lỗi thuật toán. | Phân tách phần giao tiếp, quy tắc và trình bày theo hợp đồng dữ liệu. |
| Hai mô-đun cùng quyết định thế nào là `event_id` hợp lệ. | Quy tắc có thể lệch nhau sau mỗi lần sửa. | Chỉ định một thành phần sở hữu quy tắc kiểm tra. |
| Thành phần nhận một đối tượng khổng lồ nhưng chỉ dùng hai trường. | Phụ thuộc vào nhiều chi tiết không cần thiết. | Truyền cấu trúc tối thiểu có ý nghĩa, ví dụ cặp mã. |
| Một bước âm thầm nuốt lỗi rồi trả về kết quả rỗng. | Không phân biệt được “không có lượt xem” và “dữ liệu sai”. | Đặt quy ước lỗi minh bạch tại giao diện. |
| Quá nhiều hàm nhỏ không có tên gọi mang ý nghĩa nghiệp vụ. | Luồng xử lý bị rải rác, khó đọc. | Gom những thao tác phục vụ cùng trách nhiệm. |
| Thay đổi một quy tắc đòi sửa mã ở nhiều nơi không liên quan. | Phụ thuộc chặt, dễ phát sinh lỗi hồi quy. | Xem lại quyền sở hữu quy tắc và giao diện của từng phần. |

Một câu hỏi tự kiểm hữu ích là: **“Nếu ngày mai quy tắc X đổi, ai là người chịu trách nhiệm sửa?”** Nếu không trả lời rõ, hoặc có nhiều nơi đều tự diễn giải X, hãy xem lại ranh giới.

## 11. Quy trình 7 bước có thể áp dụng cho bài toán khác

Không nhất thiết dùng ngay lớp đối tượng, sơ đồ phức tạp hay kiến trúc nhiều tầng. Với bài toán mới, có thể thực hiện theo trình tự sau:

1. **Viết lại mục tiêu thành kết quả đo được.** Ví dụ: “Nhận các sự kiện, trả tối đa `k` bài học theo lượt xem duy nhất”.
2. **Liệt kê dữ liệu, trường hợp biên và quy tắc đúng.** Ai tạo mã? Dữ liệu thiếu xử lý ra sao? Khi bằng điểm thì xếp thế nào?
3. **Tách theo những động từ có ý nghĩa.** Kiểm tra, khử trùng, tổng hợp, xếp hạng, trình bày; tránh tên chung chung như “xử lý 1”, “xử lý 2”.
4. **Giao một chủ sở hữu cho mỗi quy tắc.** Chỉ một phần được định nghĩa logic “sự kiện trùng” và một phần được định nghĩa quy tắc thứ tự.
5. **Định nghĩa hợp đồng giữa các phần.** Ghi rõ đầu vào, đầu ra, lỗi và những giả định đã được bước trước bảo đảm.
6. **Ghép luồng và kiểm tra từ đơn vị đến tổng thể.** Ưu tiên ví dụ nhỏ, tình huống rỗng, trùng, mâu thuẫn và kiểm thử khi yêu cầu thay đổi.
7. **Đánh giá chi phí và ranh giới triển khai.** Xác định thời gian/bộ nhớ, mức dữ liệu, vị trí lưu trạng thái; chỉ thêm cơ chế phức tạp khi yêu cầu đòi hỏi.

Có thể hình dung toàn bộ bằng công thức tư duy:

> **Vấn đề lớn → đặc tả rõ → phần việc có chủ sở hữu → hợp đồng dữ liệu → thuật toán từng phần → kiểm thử và ghép lại.**

Điều quan trọng là **lặp lại quy trình** khi phát hiện yêu cầu còn mơ hồ. Bản phân rã đầu tiên là một giả thuyết thiết kế có thể được cải thiện, không phải cấu trúc bất biến.

## 12. Bài tập vận dụng

### Bài tập 1 — Phân rã chức năng tính tiền đơn hàng

Một cửa hàng cần tính tổng tiền từ danh sách sản phẩm. Mỗi dòng gồm mã sản phẩm, đơn giá và số lượng. Giảm giá được tính theo một chính sách riêng; phí giao hàng phụ thuộc vào tổng trọng lượng; kết quả cần hiển thị bằng đơn vị tiền tệ.

Hãy vẽ sơ đồ luồng dữ liệu và xác định đầu vào/đầu ra cho ít nhất bốn trách nhiệm: **kiểm tra đơn hàng, tính tiền hàng, áp dụng giảm giá, tính vận chuyển, định dạng kết quả**. Sau đó trả lời:

- Vì sao thành phần tính tiền hàng không nên biết địa chỉ giao hàng?
- Nếu thay chính sách giảm giá, những thành phần nào thực sự phải sửa?
- Quy tắc nào cần được làm rõ trước khi tính: làm tròn từng dòng hay chỉ làm tròn tổng; giảm giá áp dụng trước hay sau phí vận chuyển?

Gợi ý: đặt giao diện giữa các bước bằng cấu trúc dữ liệu rõ ràng; với tiền tệ cần quy tắc làm tròn và biểu diễn số chính xác, không mặc nhiên dùng số thực dấu phẩy động nhị phân.

### Bài tập 2 — Mở rộng bộ thống kê

Giả sử người dùng cần lọc các lượt xem theo một khoảng thời gian. Mỗi sự kiện được bổ sung `occurred_at`. Hãy quyết định trách nhiệm nào:

1. Kiểm tra và chuẩn hóa dấu thời gian, bao gồm múi giờ.
2. Lọc sự kiện thuộc khoảng được yêu cầu.
3. Bảo đảm hai lần gửi lại cùng `event_id` không thành hai lượt xem.
4. Xếp hạng sau khi lọc.

Xem xét câu hỏi khó: nếu hai bản cùng `event_id` có thời gian khác nhau, chúng là một sự kiện được sửa hay dữ liệu mâu thuẫn? Cần chọn và ghi lại quy tắc trước khi hiện thực hóa. **Thứ tự lọc và khử trùng có thể làm thay đổi kết quả** nếu đặc tả chưa rõ; hãy thử đưa ra một bộ dữ liệu nhỏ chứng minh điều đó.

### Bài tập 3 — Đánh giá một bản phân rã

Một nhóm đề xuất ba mô-đun: `Processor` nhận và xử lý mọi dữ liệu; `Utils` chứa các hàm còn lại; `Database` đọc/ghi tất cả bảng. Nhóm nhận xét rằng hệ thống đã được chia thành ba phần nên dễ bảo trì.

Hãy dùng hai tiêu chí *gắn kết cao* và *phụ thuộc thấp* để đánh giá đề xuất. Đặt lại tên và trách nhiệm cho các phần ở bài toán thống kê lượt xem. Nêu **một thay đổi yêu cầu** để kiểm tra xem thiết kế của bạn có khoanh vùng được nơi sửa không.

## 13. Những điều cần ghi nhớ

- Phân rã tốt bắt đầu từ **đặc tả và quy tắc đúng**, không bắt đầu từ việc cố tạo thật nhiều hàm.
- Mỗi phần cần một **mục đích chính, giao diện rõ ràng, điều kiện bảo đảm và chủ sở hữu quy tắc**.
- Cấu trúc dữ liệu phải phục vụ đúng trách nhiệm: tra cứu sự kiện đã thấy, cộng lượt xem, rồi sắp xếp kết quả.
- Kiểm thử ở ranh giới giúp phát hiện lỗi cục bộ; phân tích độ phức tạp giúp nhận ra chi phí của từng bước.
- Khi đi từ thuật toán chạy trong bộ nhớ đến hệ thống có mạng, tiến trình và cơ sở dữ liệu, phải định nghĩa lại phạm vi trạng thái, tính nguyên tử và cách xử lý sự kiện gửi lại.

Một cách phân rã thành công khiến người đọc có thể **hiểu mỗi phần riêng lẻ, thấy rõ cách các phần hợp tác và dự đoán vị trí cần sửa khi yêu cầu thay đổi**. Đó là nền tảng cho chương trình đúng, dễ mở rộng và có thể giải thích được.
