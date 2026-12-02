# Sinh ngẫu nhiên chuỗi thao tác và tìm trường hợp tối thiểu gây lỗi

> **Chương:** Kiểm chứng và thực hành
> **Học phần:** `COMPUTER_SCIENCE_DATA_STRUCTURES`

Một cấu trúc dữ liệu có thể vượt qua các ví dụ đơn giản nhưng vẫn hỏng sau một chuỗi thao tác dài: thêm rồi xóa nhiều phần tử, cập nhật khóa trùng, đọc ở trạng thái rỗng, resize nhiều lần hoặc xen kẽ các thao tác ở ranh giới capacity. Viết tay từng trường hợp không thể bao phủ hết các tổ hợp đó.

**Kiểm thử dựa trên chuỗi thao tác** (*stateful/property-based testing*) tạo nhiều lệnh có thứ tự, thực thi chúng trên cấu trúc cần kiểm tra và so sánh với một mô hình tham chiếu đơn giản. Khi phát hiện sai khác, **shrinking** hoặc **delta debugging** rút ngắn chuỗi và đơn giản hóa tham số để tìm một trường hợp nhỏ vẫn tái hiện đúng lỗi.

Bài học này trình bày cách sinh chuỗi có thể tái lập, kiểm tra bất biến sau từng lệnh, so sánh với reference model, thu nhỏ ca lỗi và lưu lại bằng chứng để sửa lỗi. Ví dụ dùng stack vì hợp đồng ngắn gọn; cùng phương pháp áp dụng cho mảng động, queue, bảng băm, cây, heap và đồ thị.

Mô tả học phần: Xây dựng nền tảng cấu trúc dữ liệu qua mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị. Học bất biến, thao tác và độ phức tạp về thời gian, bộ nhớ để lựa chọn cấu trúc phù hợp với từng bài toán. Kiểm thử chuỗi thao tác giúp kiểm tra các bất biến và hợp đồng thao tác đó qua nhiều trạng thái thay đổi.

## 1. Vì sao cần sinh chuỗi thao tác?

Một unit test thường gọi một thao tác với vài đầu vào cố định. Cách đó hữu ích để kiểm tra trường hợp cụ thể, nhưng nhiều lỗi chỉ xuất hiện khi trạng thái đã được biến đổi trước đó.

Ví dụ, một stack có thể hoạt động đúng khi chỉ push hoặc chỉ pop, nhưng sai khi:

1. Push một phần tử.
2. Pop để stack trở về rỗng.
3. Pop thêm lần nữa.

Lỗi có thể nằm ở biến đếm, con trỏ đỉnh, vùng nhớ đã tái sử dụng hoặc giá trị cũ còn sót lại. Nếu chỉ test `push(5)` rồi `pop()`, lỗi không xuất hiện.

Sinh chuỗi thao tác tạo ra lịch sử như:

```text
push(8) -> push(3) -> peek() -> pop()
   -> push(-2) -> pop() -> pop() -> pop()
```

Mỗi lệnh thay đổi hoặc quan sát trạng thái hiện tại. Kết quả của lệnh sau phụ thuộc vào các lệnh trước, nên thứ tự là một phần của đầu vào kiểm thử.

### 1.1. Stateful testing và property-based testing

- **Property-based testing:** tạo nhiều đầu vào tự động rồi kiểm tra một hoặc nhiều thuộc tính tổng quát.
- **Stateful testing:** tạo một chuỗi lệnh mà mỗi lệnh được áp dụng lên trạng thái do các lệnh trước tạo ra.
- **Differential testing:** chạy cùng chuỗi lệnh trên hai triển khai hoặc trên triển khai cần kiểm tra và một mô hình tham chiếu; so sánh kết quả.
- **Fuzzing:** tự động tạo đầu vào đa dạng, thường có ngẫu nhiên hoặc đột biến, để tìm lỗi mà người viết test chưa nghĩ tới.

Các cách này bổ trợ nhau. Một state machine test thường vừa sinh lệnh ngẫu nhiên, vừa kiểm tra property sau mỗi bước, vừa so sánh với một oracle.

### 1.2. Tại sao chuỗi dài có ích?

Chuỗi dài có thể đi qua các chuyển trạng thái hiếm:

- Cấu trúc chuyển từ rỗng sang có một phần tử rồi trở lại rỗng.
- Kích thước đi qua ngưỡng resize hoặc shrink.
- Hash table gặp va chạm, xóa phần tử ở giữa cụm probe rồi chèn lại.
- Cây nhận dãy khóa tăng dần, giảm dần hoặc lặp lại.
- Heap có nhiều khóa trùng nhau hoặc xóa đến phần tử cuối.
- Queue vòng đưa head/tail đi qua cuối buffer rồi quay về đầu.
- Cấu trúc persistent tạo nhiều phiên bản và quay lại một phiên bản cũ.

Một lỗi có thể cần hàng trăm lệnh mới xuất hiện. Mục tiêu của shrinking là biến lịch sử dài đó thành một ví dụ ngắn, dễ hiểu và dễ chuyển thành regression test.

## 2. Mô hình tham chiếu và bất biến

Trước khi sinh lệnh, cần xác định hợp đồng của cấu trúc dữ liệu. Một mô hình tham chiếu (*reference model*) là triển khai đơn giản, dễ tin cậy để mô tả kết quả đúng.

### 2.1. Chọn oracle độc lập

Với stack, có thể dùng Python list làm mô hình:

- `push(x)` tương ứng `list.append(x)`.
- `pop()` lấy phần tử cuối; nếu rỗng thì trả `None` theo hợp đồng ví dụ.
- `peek()` đọc phần tử cuối mà không xóa; nếu rỗng thì trả `None`.
- Kích thước là `len(model)`.
- Nội dung theo thứ tự đáy tới đỉnh là chính list.

Mô hình tham chiếu nên đơn giản và độc lập với cách cài đặt cần kiểm tra. Nếu cả hai dùng cùng thuật toán phức tạp hoặc cùng hàm phụ bị lỗi, chúng có thể cùng sai và không phát hiện được vấn đề.

### 2.2. So sánh nhiều hơn giá trị trả về

Sau mỗi lệnh, kiểm tra các khía cạnh có thể quan sát:

1. Kết quả trả về có bằng kết quả mô hình không?
2. Kích thước có đúng không?
3. Nội dung hoặc thứ tự phần tử có đúng không?
4. Các bất biến nội bộ có được giữ không?
5. Thao tác có ném exception đúng loại và đúng điều kiện không?

Với stack, các bất biến cơ bản gồm:

- Kích thước không âm.
- Kích thước bằng số node hoặc số phần tử đang lưu.
- Nếu stack rỗng thì không có phần tử ở đỉnh.
- Nếu stack không rỗng thì `peek()` trả phần tử cuối cùng được push mà chưa pop.
- Pop không được làm mất hoặc nhân đôi phần tử còn lại.

Nếu cấu trúc không công khai nội dung, có thể kiểm tra qua API công khai, iterator, snapshot hoặc invariant checker dành riêng cho test. Tránh phụ thuộc vào chi tiết triển khai không thuộc hợp đồng nếu mục tiêu là kiểm tra hành vi bên ngoài.

### 2.3. Oracle cho các cấu trúc khác

| Cấu trúc cần kiểm tra | Reference model đơn giản | Thuộc tính nên so sánh |
|---|---|---|
| Mảng động | Python list | length, index, insert/delete, thứ tự |
| Stack | Python list | LIFO, peek, empty, size |
| Queue/deque | `collections.deque` | FIFO, hai đầu, empty, size |
| Set | Python set | membership, add/remove, size |
| Map/hash table | `dict` | get/put/delete, key/value, size |
| Min-heap | list đã sort hoặc `heapq` | min, pop order, multiset |
| BST | set/dict và danh sách khóa đã sort | search, inorder, min/max, invariant |
| Graph | set cạnh và adjacency map | cạnh, bậc, reachability, đường đi |
| Persistent map | dict snapshot độc lập | phiên bản cũ không đổi, nội dung từng version |

Reference model có thể chậm hơn cấu trúc thật. Điều đó không sao: nó được dùng trong test với dữ liệu nhỏ hoặc vừa để làm oracle.

## 3. Thiết kế bộ sinh lệnh

Một bộ sinh tốt tạo được nhiều trạng thái có ý nghĩa, không chỉ chọn thao tác hoàn toàn ngẫu nhiên với xác suất bằng nhau.

### 3.1. Định nghĩa ngôn ngữ thao tác

Với stack trong bài này, mỗi lệnh thuộc một trong ba loại:

- `push(value)`: thêm một số nguyên lên đỉnh.
- `pop()`: lấy phần tử trên đỉnh, hoặc trả `None` nếu rỗng.
- `peek()`: đọc phần tử trên đỉnh mà không thay đổi stack, hoặc trả `None` nếu rỗng.

Một lệnh có thể được biểu diễn bằng cặp `(kind, value)`. Với lệnh không cần tham số, value được bỏ qua.

### 3.2. Sinh lệnh có nhận biết trạng thái

Nếu chọn `pop` quá nhiều khi stack rỗng, phần lớn chuỗi chỉ kiểm tra một nhánh empty. Bộ sinh có thể theo dõi kích thước mô hình để cân bằng thao tác:

- Khi rỗng, ưu tiên push nhưng vẫn dành xác suất cho pop/peek rỗng.
- Khi có phần tử, phân phối push/pop/peek để tạo nhiều chuyển trạng thái.
- Giá trị nên có số âm, số 0, số dương, giá trị lặp và giá trị gần biên kiểu dữ liệu.

Ví dụ Python (dùng cú pháp generic tích hợp của Python 3.9 trở lên):

```python
from dataclasses import dataclass
import random


@dataclass(frozen=True)
class Op:
    kind: str
    value: int = 0


def generate_trace(seed: int, length: int) -> list[Op]:
    rng = random.Random(seed)
    depth = 0
    trace: list[Op] = []

    for _ in range(length):
        if depth == 0:
            kind = rng.choices(
                ("push", "pop", "peek"),
                weights=(7, 2, 1),
                k=1,
            )[0]
        else:
            kind = rng.choices(
                ("push", "pop", "peek"),
                weights=(4, 4, 2),
                k=1,
            )[0]

        if kind == "push":
            value = rng.choice((rng.randint(-100, 100), 0, -1, 1))
            trace.append(Op("push", value))
            depth += 1
        else:
            trace.append(Op(kind))
            if kind == "pop" and depth > 0:
                depth -= 1

    return trace
```

Biến `depth` chỉ mô tả trạng thái dự kiến theo hợp đồng, không đọc trạng thái bên trong của cấu trúc đang kiểm tra. Nhờ vậy bộ sinh có thể tạo lệnh hợp lệ và vẫn chủ động thử pop/peek khi rỗng.

### 3.3. Sinh dữ liệu biên có chủ đích

Ngẫu nhiên đồng đều thường ít khi tạo đúng giá trị biên. Hãy tăng xác suất cho các trường hợp quan trọng:

- `0`, `1`, `-1`.
- Giá trị nhỏ nhất/lớn nhất của kiểu số đang dùng.
- Khóa trùng lặp và khóa khác nhau nhưng có cùng hash.
- Chỉ số `0`, `size - 1`, `size`, `-1`.
- Kích thước ngay dưới, đúng tại và ngay trên ngưỡng resize.
- Capacity là lũy thừa hai và giá trị sát ngưỡng đó.
- Chuỗi tăng dần, giảm dần, xen kẽ lớn/nhỏ.
- Nhiều lần push/pop liên tiếp, hoặc lặp lại cùng một thao tác.

Có thể trộn các mẫu được thiết kế thủ công vào trace ngẫu nhiên. Ngẫu nhiên giúp khám phá tổ hợp mới; mẫu biên đảm bảo các vùng dễ lỗi luôn được kiểm tra.

### 3.4. State-aware không có nghĩa chỉ sinh lệnh hợp lệ

Cần kiểm tra cả hai nhóm:

- **Lệnh hợp lệ theo trạng thái:** push khi có chỗ, pop khi có phần tử, truy cập chỉ số hợp lệ.
- **Lệnh ở biên hoặc không hợp lệ:** pop khi rỗng, xóa khóa không tồn tại, truy cập chỉ số ngoài phạm vi, enqueue khi bounded queue đầy.

Hợp đồng phải quy định rõ nhóm thứ hai trả lỗi, trả sentinel hay ném exception. Bộ sinh chỉ có thể kiểm tra đúng nếu biết hành vi mong đợi.

## 4. Replay và differential testing

Mỗi trace cần được chạy từ một trạng thái mới để kết quả có thể lặp lại. Không tái sử dụng cấu trúc đã bị thay đổi bởi lần test trước.

Ví dụ dưới đây giả định stack cần kiểm tra có các API `push`, `pop`, `peek`, `len` và iterator duyệt từ đáy lên đỉnh. Trong code, `sut` là *system under test* — cấu trúc đang được kiểm tra.

```python
class ReplayFailure(AssertionError):
    def __init__(self, kind: str, detail: str):
        self.kind = kind
        super().__init__(detail)


def replay(make_stack, trace: list[Op]) -> None:
    sut = make_stack()
    model: list[int] = []

    for index, op in enumerate(trace):
        if op.kind == "push":
            sut.push(op.value)
            model.append(op.value)

        elif op.kind == "pop":
            expected = model.pop() if model else None
            actual = sut.pop()

            if actual != expected:
                raise ReplayFailure(
                    "pop-result",
                    f"step={index}, op={op}, expected={expected}, actual={actual}",
                )

        elif op.kind == "peek":
            expected = model[-1] if model else None
            actual = sut.peek()

            if actual != expected:
                raise ReplayFailure(
                    "peek-result",
                    f"step={index}, op={op}, expected={expected}, actual={actual}",
                )

        else:
            raise ValueError(f"unknown operation: {op.kind}")

        if len(sut) != len(model):
            raise ReplayFailure(
                "size",
                f"step={index}, expected size={len(model)}, actual size={len(sut)}",
            )

        if list(sut) != model:
            raise ReplayFailure(
                "contents",
                f"step={index}, expected={model}, actual={list(sut)}",
            )
```

Sau mỗi lệnh, harness so sánh kết quả, kích thước và toàn bộ thứ tự phần tử. Nếu cấu trúc không hỗ trợ iterator, thay phép so sánh cuối bằng snapshot hoặc các truy vấn công khai đủ để kiểm tra hợp đồng.

### 4.1. Giữ dấu vết của lỗi

Khi một test thất bại, cần lưu:

- Seed và phiên bản bộ sinh.
- Toàn bộ trace theo thứ tự.
- Chỉ số lệnh đầu tiên sai.
- Loại lỗi: sai kết quả pop, sai size, sai contents hay exception.
- Trạng thái trước và sau lệnh nếu có thể lấy an toàn.
- Phiên bản code, compiler/runtime và cấu hình liên quan.

Chỉ lưu seed là chưa đủ. Nếu thuật toán sinh lệnh thay đổi, cùng seed có thể tạo trace khác. Hãy lưu cả trace cụ thể để replay ổn định.

### 4.2. Failure signature

Shrinker cần biết ứng viên còn tái hiện **cùng lỗi** hay không. Nếu chỉ kiểm tra “có bất kỳ exception nào”, nó có thể biến lỗi ban đầu thành một lỗi khác, ví dụ xóa mất thao tác setup rồi khiến constructor hoặc API báo lỗi.

Một cách đơn giản là tạo chữ ký lỗi:

```python
def failure_signature(make_stack, trace):
    try:
        replay(make_stack, trace)
    except ReplayFailure as exc:
        return ("replay", exc.kind)
    except Exception as exc:
        return ("exception", type(exc).__name__)
    return None
```

Chữ ký này giữ loại bất biến bị vi phạm hoặc loại exception. Với hệ thống phức tạp, có thể mở rộng chữ ký bằng mã lỗi, invariant, vị trí logic hoặc phần thông điệp ổn định. Tránh đưa chỉ số bước vào chữ ký vì chỉ số thường đổi sau khi xóa lệnh.

## 5. Tìm lỗi bằng chạy nhiều seed

Mỗi seed tạo một trace độc lập. Khi một trace thất bại, dừng hoặc lưu lại để shrink; không chỉ in ra “test failed”.

```python
def find_failure(make_stack, seed_count: int, length: int):
    for seed in range(seed_count):
        trace = generate_trace(seed, length)
        signature = failure_signature(make_stack, trace)

        if signature is not None:
            return seed, signature, trace

    return None
```

Khi chạy thật, có thể dùng nhiều dải seed, độ dài trace khác nhau và giới hạn thời gian. Ví dụ, chạy hàng trăm seed với trace ngắn trước để tìm lỗi phổ biến, rồi chạy một số seed với trace dài để khám phá tương tác hiếm.

Nếu không tìm thấy lỗi, điều đó chỉ có nghĩa chưa phát hiện lỗi trong tập trace đã thử. Nó không chứng minh cấu trúc dữ liệu đúng cho mọi chuỗi thao tác.

## 6. Delta debugging: rút ngắn chuỗi thao tác

Một trace thất bại có thể chứa hàng nghìn lệnh nhưng chỉ một vài lệnh là cần thiết để kích hoạt lỗi. **Delta debugging** tìm một tập con nhỏ hơn vẫn giữ điều kiện thất bại.

Ý tưởng cơ bản:

1. Chia trace thành các đoạn.
2. Thử bỏ từng đoạn và chạy lại từ trạng thái mới.
3. Nếu lỗi mục tiêu vẫn xuất hiện, giữ trace đã rút gọn.
4. Nếu không, tăng độ mịn của phép chia và thử các đoạn nhỏ hơn.
5. Dừng khi không thể bỏ thêm một đoạn theo chiến lược hiện tại mà vẫn giữ lỗi.

### 6.1. Thuật toán ddmin

Hàm `same_failure(candidate)` trả True khi candidate tái hiện cùng failure signature với trace ban đầu.

```text
DDMIN(trace):
    current = trace
    granularity = 2

    while current is not empty:
        chia current thành granularity đoạn gần bằng nhau

        for mỗi đoạn chunk:
            candidate = current bỏ chunk

            if same_failure(candidate):
                current = candidate
                granularity = max(2, granularity - 1)
                bắt đầu vòng lặp mới

        nếu không bỏ được đoạn nào:
            nếu granularity >= len(current):
                dừng
            granularity = min(len(current), 2 * granularity)

    return current
```

Cài đặt Python minh họa:

```python
def ddmin(trace, same_failure):
    current = list(trace)
    granularity = 2

    while current:
        chunk_size = (len(current) + granularity - 1) // granularity
        reduced = False

        for start in range(0, len(current), chunk_size):
            candidate = current[:start] + current[start + chunk_size:]

            if same_failure(candidate):
                current = candidate
                granularity = max(2, granularity - 1)
                reduced = True
                break

        if reduced:
            continue

        if granularity >= len(current):
            break

        granularity = min(len(current), granularity * 2)

    return current
```

Mỗi candidate phải được replay từ đầu bằng một instance mới. Nếu dùng lại cùng instance đã chạy candidate trước, trạng thái cũ sẽ làm kết quả shrink không còn đáng tin cậy.

### 6.2. 1-minimal khác với ngắn nhất toàn cục

Một kết quả **1-minimal theo phép xóa lệnh** nghĩa là không thể bỏ riêng bất kỳ lệnh nào còn lại mà vẫn tái hiện cùng lỗi. Nó không nhất thiết là trace ngắn nhất tuyệt đối trong tất cả chuỗi có thể có.

Ví dụ, shrinker có thể tìm được trace 4 lệnh không thể xóa riêng lệnh nào, trong khi một chuỗi hoàn toàn khác chỉ cần 3 lệnh. Để tìm ngắn nhất toàn cục thường cần tìm kiếm rộng hơn và tốn nhiều lần chạy hơn.

Kết quả còn phụ thuộc vào phép biến đổi được cho phép: nếu shrinker chỉ xóa lệnh mà không đổi giá trị, nó không thể tìm ra giá trị nhỏ hơn nhưng vẫn gây lỗi.

## 7. Shrinking tham số và đơn giản hóa lệnh

Sau khi rút số lượng lệnh, tiếp tục làm đơn giản các tham số:

- Số nguyên lớn → `0`, `1`, `-1`, rồi các giá trị nhỏ dần.
- Chỉ số → `0`, `1`, `size - 1`, `size`.
- Chuỗi → chuỗi rỗng, một ký tự, tiền tố ngắn hơn.
- Mảng → bỏ phần tử, giảm độ dài.
- Khóa → giá trị nhỏ hoặc khóa được chọn để vẫn giữ collision.
- Capacity → giá trị nhỏ hơn nhưng vẫn giữ điều kiện lỗi.

Ví dụ hàm tạo các số nguyên đơn giản hơn:

```python
def smaller_ints(value: int) -> list[int]:
    candidates: list[int] = []

    if value != 0:
        candidates.append(0)
    if value > 1:
        candidates.append(1)
    if value < -1:
        candidates.append(-1)

    current = value
    while abs(current) > 1:
        if current > 0:
            current = current // 2
        else:
            current = -((-current) // 2)

        if current not in candidates and current != value:
            candidates.append(current)

    return candidates


def shrink_values(trace, same_failure):
    current = list(trace)
    index = 0

    while index < len(current):
        op = current[index]
        changed = False

        if op.kind == "push":
            for value in smaller_ints(op.value):
                candidate = current.copy()
                candidate[index] = Op("push", value)

                if same_failure(candidate):
                    current = ddmin(candidate, same_failure)
                    changed = True
                    break

        if changed:
            index = 0
        else:
            index += 1

    return current
```

Hàm trên ưu tiên giá trị đơn giản như 0 và ±1, sau đó thử giảm độ lớn theo từng nửa. Khi một giá trị mới vẫn gây cùng lỗi, nó giữ giá trị đó và chạy ddmin lại vì một số lệnh có thể đã trở nên không cần thiết.

Với kiểu dữ liệu khác, cần viết shrinker phù hợp với miền giá trị và hợp đồng. Không được thay một khóa thành giá trị khác nếu điều đó phá mất điều kiện collision đang gây lỗi.

### 7.1. Ghép các bước thành shrinker hoàn chỉnh

```python
def minimize_trace(make_stack, trace):
    target = failure_signature(make_stack, trace)

    if target is None:
        raise ValueError("trace does not fail")

    def same_failure(candidate):
        return failure_signature(make_stack, candidate) == target

    current = ddmin(trace, same_failure)
    current = shrink_values(current, same_failure)
    current = ddmin(current, same_failure)
    return current
```

Đây là shrinker minh họa cho lệnh push/pop/peek. Với cấu trúc khác, cần thay phần đơn giản hóa tham số và giữ các quan hệ phụ thuộc giữa lệnh.

## 8. Ví dụ: rút lỗi stack còn ba lệnh

Giả sử một stack có lỗi: sau khi pop phần tử cuối cùng, thao tác pop tiếp theo trên stack rỗng trả lại giá trị vừa pop thay vì `None`.

Đoạn mã lỗi có chủ đích:

```python
class BuggyStack:
    def __init__(self):
        self.items = []
        self.last_popped = None

    def push(self, value):
        self.items.append(value)

    def pop(self):
        if self.items:
            self.last_popped = self.items.pop()
            return self.last_popped

        return self.last_popped  # BUG: stack rỗng phải trả None

    def peek(self):
        return self.items[-1] if self.items else None

    def __len__(self):
        return len(self.items)

    def __iter__(self):
        return iter(self.items)
```

Giả sử fuzzer tạo một trace dài, ví dụ:

```text
push(41), peek(), push(-8), pop(), push(12),
pop(), pop(), push(6), pop(), pop(), ...
```

Sau khi shrink theo lệnh và tham số, lỗi có thể rút thành:

```text
1. push(0)
2. pop()
3. pop()
```

Diễn biến:

| Bước | Lệnh | Kết quả mong đợi | Kết quả lỗi |
|---:|---|---|---|
| 1 | `push(0)` | Stack chứa [0] | Stack chứa [0] |
| 2 | `pop()` | Trả 0, stack rỗng | Trả 0, stack rỗng |
| 3 | `pop()` | Trả None | Trả lại 0 |

Không thể xóa riêng bất kỳ lệnh nào trong trace ba lệnh này mà vẫn kích hoạt lỗi stale-value:

- Bỏ `push(0)`: chưa có giá trị cũ để trả lại.
- Bỏ lần `pop()` thứ nhất: phần tử vẫn còn trong stack khi pop cuối.
- Bỏ lần `pop()` thứ hai: không có thao tác đọc stack rỗng.

Đây là ví dụ **1-minimal theo phép xóa lệnh**. Giá trị 41, -8 hay 12 ban đầu không quan trọng; shrinker đưa nó về 0 để loại bỏ chi tiết không cần thiết.

Một regression test sau khi sửa lỗi nên giữ nguyên trace nhỏ này. Fuzzer tìm ra lỗi; test hồi quy đảm bảo lỗi không quay lại trong những lần thay đổi code sau.

## 9. Giữ lỗi tái lập và tránh shrink sai

Shrinking chỉ hữu ích khi mỗi candidate được kiểm tra trong điều kiện có thể tái lập.

### 9.1. Luôn reset trạng thái

Mỗi candidate cần bắt đầu từ trạng thái ban đầu giống nhau. Không chạy candidate sau trên instance đã bị candidate trước thay đổi. Nếu cấu trúc phụ thuộc seed khởi tạo, hãy lưu seed khởi tạo riêng.

### 9.2. Giữ đúng failure signature

Nếu lỗi ban đầu là `pop-result`, không nên chấp nhận candidate chỉ vì nó gây `IndexError` ở một lệnh khác. Giữ loại lỗi hoặc invariant bị vi phạm giúp shrinker không biến mất mục tiêu.

### 9.3. Tôn trọng tiền điều kiện và phụ thuộc

Một số lệnh chỉ hợp lệ sau lệnh setup. Ví dụ, `delete(key)` có thể cần `put(key, value)` trước đó để kiểm tra đường xóa khóa tồn tại. Xóa tùy ý lệnh setup có thể biến test thành lỗi tiền điều kiện khác.

Có thể xử lý bằng:

- Sinh lệnh có precondition rõ.
- Dùng shrinker biết quan hệ phụ thuộc.
- Kiểm tra candidate có còn hợp lệ theo kịch bản ban đầu không.
- Cho phép lệnh invalid nhưng giữ nguyên loại kết quả lỗi cần kiểm tra.

### 9.4. Lỗi không xác định

Một lỗi phụ thuộc race, timing hoặc thread scheduling có thể biến mất khi shrinker chạy lại. Khi đó cần ghi cả lịch xen kẽ hoặc các điểm yield, không chỉ danh sách lệnh logic.

Nếu lỗi không tái hiện ổn định, có thể:

- Chạy lại nhiều lần mỗi candidate.
- Dùng scheduler điều khiển được hoặc systematic concurrency testing.
- Ghi lại event log có timestamp/sequence number.
- Thu hẹp điều kiện chạy, số luồng và workload.
- Phân biệt lỗi xác suất thấp với lỗi đã được xác nhận.

Không nên tuyên bố một candidate đã loại bỏ lỗi chỉ vì một lần chạy không thất bại.

## 10. Mở rộng cho các cấu trúc dữ liệu khác

Mỗi cấu trúc cần một ngôn ngữ lệnh, mô hình tham chiếu và bộ sinh có hiểu biết về trạng thái.

### 10.1. Mảng động

Lệnh: `append`, `insert(index, value)`, `delete(index)`, `get(index)`, `set(index, value)`.

Reference model là list. Kiểm tra size, thứ tự phần tử, index hợp lệ, hành vi ở biên và các lần đi qua capacity. Shrinker nên thử chỉ số 0, cuối mảng, ngay ngoài biên và các giá trị nhỏ.

### 10.2. Queue và deque

Lệnh: `enqueue`, `dequeue`, `push_front`, `push_back`, `pop_front`, `pop_back`.

Reference model là deque. Tập trung vào empty/full, xen kẽ hai đầu, wraparound của ring buffer, capacity nhỏ và chuỗi đưa head/tail qua cuối mảng.

### 10.3. Hash table và map

Lệnh: `put`, `get`, `delete`, `contains`, `clear`.

Reference model là dict. Sinh khóa trùng, xóa khóa không tồn tại, cập nhật value, khóa có hash collision, load factor gần ngưỡng resize và chuỗi insert/delete khiến tombstone tích lũy.

Ngoài kết quả API, kiểm tra số phần tử, mỗi key chỉ xuất hiện một lần và mọi key còn lưu đều tìm thấy được. Nếu cần kiểm tra collision, dùng kiểu key có hash được kiểm soát.

### 10.4. Cây tìm kiếm và cây cân bằng

Lệnh: `insert`, `delete`, `find`, `min`, `max`, `range`.

Reference model có thể là set hoặc dict; tạo danh sách khóa đã sort để so với inorder traversal. Kiểm tra thứ tự BST, parent pointer, chiều cao, balance factor hoặc màu theo loại cây.

Sinh chuỗi khóa tăng dần, giảm dần, xen kẽ min/max, duplicate và xóa root/leaf/node có hai con. Shrinker nên giữ lại các quan hệ cha-con cần thiết để tái hiện lỗi rotation hoặc rebalance.

### 10.5. Heap và priority queue

Lệnh: `push`, `peek_min`, `pop_min`, `replace`, `clear`.

Reference model có thể là list đã sort hoặc `heapq`. Kiểm tra phần tử nhỏ nhất, multiset phần tử, thứ tự pop và bất biến heap giữa parent-child.

Sinh nhiều khóa trùng, số âm, chuỗi push rồi pop xen kẽ và các dãy đã tăng/giảm.

### 10.6. Đồ thị

Lệnh: `add_vertex`, `remove_vertex`, `add_edge`, `remove_edge`, `neighbors`, `reachable`.

Reference model có thể là tập đỉnh và tập cạnh. Kiểm tra tính đối xứng nếu đồ thị vô hướng, không có cạnh tới đỉnh đã xóa, bậc đỉnh, reachability và kết quả BFS/DFS.

Sinh self-loop, cạnh trùng, đỉnh cô lập, thành phần liên thông, chu trình và cạnh nối tới đỉnh không tồn tại theo hợp đồng.

### 10.7. Cấu trúc persistent và phiên bản

Lệnh cần mang cả version: `set(version, key, value)`, `get(version, key)`, `delete(version, key)`, `fork(version)`.

Reference model là các bản dict snapshot độc lập. Kiểm tra cập nhật phiên bản mới không làm thay đổi phiên bản cũ, các nhánh không rò trạng thái và mọi truy vấn dùng đúng version.

Shrinker phải giữ các lệnh tạo version mà lệnh sau còn tham chiếu; có thể đổi tên version và loại bỏ nhánh không liên quan.

## 11. Sinh lịch xen kẽ cho cấu trúc đồng thời

Với cấu trúc concurrent, chỉ sinh một danh sách thao tác tuần tự chưa đủ. Cần tạo nhiều luồng và lịch thực thi (*schedule*) để kiểm tra các interleaving khác nhau.

Ví dụ, hai luồng cùng thao tác trên queue:

```text
Thread A: enqueue(1) -------- dequeue()
Thread B:          enqueue(2) -------- dequeue()

Scheduler có thể xen kẽ từng bước nội bộ của các thao tác,
không chỉ đổi thứ tự hai lời gọi hoàn chỉnh.
```

Một cách kiểm thử có kiểm soát:

1. Tạo lệnh cho từng thread.
2. Chèn điểm yield ở các bước nhạy cảm: sau atomic load, trước CAS, sau khi đọc con trỏ và trước khi công bố node.
3. Dùng seed hoặc scheduler điều khiển để chọn thread tiếp tục.
4. Ghi lại invocation/response và lịch bước thực thi.
5. Kiểm tra lịch sử có linearizable theo mô hình tuần tự hay không.
6. Shrink cả lệnh lẫn schedule, giữ nguyên các ràng buộc nhân quả.

Đối với lock-free, cần thử trường hợp một thread bị dừng ngay sau khi đọc trạng thái trước CAS. Với lock-based structure, thử dừng thread khi đang giữ mutex. Với wait-free, kiểm tra cận bước của mỗi thao tác theo giả định scheduler và nền tảng.

Concurrency shrinking khó hơn shrinking trace tuần tự vì xóa một bước có thể phá quan hệ happens-before hoặc làm lịch không còn hợp lệ. Cần shrink schedule có hiểu biết về event pair, lock ownership, atomic event và quan hệ phụ thuộc.

## 12. Chiến lược chạy test hiệu quả

Fuzzing có thể tạo hàng triệu lệnh nhưng vẫn bỏ sót một nhánh nếu generator không biết trạng thái hoặc không ưu tiên biên. Chất lượng test phụ thuộc thiết kế generator và oracle.

### 12.1. Kết hợp nhiều nguồn đầu vào

- Ví dụ cố định cho các trường hợp cơ bản.
- Property-based random trace cho tổ hợp rộng.
- Seed lưu từ các lần chạy trước để tái hiện lỗi.
- Regression corpus gồm mọi trace nhỏ từng phát hiện bug.
- Boundary corpus cho capacity, index, duplicate và empty/full.
- Mutation từ trace đã biết tốt bằng cách chèn, xóa hoặc đổi lệnh.

### 12.2. Theo dõi coverage

Ngoài line/branch coverage, stateful test nên theo dõi:

- Các loại lệnh đã chạy.
- Cặp chuyển trạng thái, ví dụ empty → one element → empty.
- Mức kích thước nhỏ nhất/lớn nhất đạt được.
- Số lần resize, rehash, rotation hoặc wraparound.
- Tỷ lệ lệnh invalid và valid.
- Số lần gặp collision, duplicate, root deletion hoặc empty/full.

Coverage giúp biết generator đang khám phá vùng nào. Nó không chứng minh tính đúng đắn, nhưng chỉ ra lỗ hổng trong chiến lược sinh lệnh.

### 12.3. Quản lý chi phí

Nếu mỗi trace có k lệnh, một lần replay cần chạy lại tối đa k thao tác. Shrinking thử nhiều candidate nên tổng chi phí có thể lớn hơn nhiều lần fuzzing ban đầu.

Một số cách giảm chi phí:

- Dùng trace ngắn ở vòng nhanh và trace dài ở vòng chạy nền.
- Dừng ngay tại lỗi đầu tiên để giữ failure index.
- Cache kết quả cho candidate đã kiểm tra.
- Shrink theo chunk trước, rồi mới shrink tham số.
- Đặt giới hạn thời gian hoặc số lần replay.
- Lưu corpus và chỉ chạy lại trace mới hoặc trace từng gây lỗi.

Không nên tối ưu shrinker bằng cách bỏ kiểm tra oracle hoặc tái sử dụng trạng thái giữa các candidate; điều đó có thể làm kết quả sai.

## 13. Quy trình từ lỗi ngẫu nhiên đến regression test

Một quy trình thực hành có thể áp dụng cho mọi cấu trúc:

1. Viết hợp đồng thao tác và bất biến.
2. Chọn reference model độc lập.
3. Xây dựng generator có nhận biết trạng thái và giá trị biên.
4. Chạy trace với seed có thể tái lập.
5. Dừng ở sai khác đầu tiên và lưu failure signature.
6. Shrink số lệnh bằng delta debugging.
7. Shrink giá trị, chỉ số và tham số.
8. Replay trace nhỏ trên bản build mới để xác nhận.
9. Chuyển trace tối thiểu thành regression test cố định.
10. Giữ seed/trace trong corpus cho các lần chạy tương lai.

Báo cáo lỗi nên có command sequence, seed, expected/actual, bước sai đầu tiên, cấu hình và phiên bản code. Một trace nhỏ thường hữu ích hơn một log hàng nghìn dòng vì nó chỉ ra quan hệ thao tác cần thiết để gây lỗi.

## 14. Những nhầm lẫn thường gặp

| Nhầm lẫn | Điều cần hiểu |
|---|---|
| Random test thay thế unit test | Giữ unit test cho trường hợp cốt lõi; random test khám phá tổ hợp |
| Seed là đủ để tái hiện | Lưu cả trace vì generator có thể thay đổi |
| Chỉ so sánh giá trị trả về | Cần kiểm tra size, contents và invariant sau mỗi lệnh |
| Reference model phải nhanh | Model có thể chậm miễn đơn giản và đáng tin |
| Xóa được một đoạn là trace ngắn nhất | Thường chỉ đạt 1-minimal theo phép biến đổi đã thử |
| Bất kỳ lỗi nào cũng là cùng một lỗi | Shrinker phải giữ failure signature mục tiêu |
| Xóa lệnh tùy ý luôn an toàn | Lệnh có thể phụ thuộc trạng thái hoặc setup trước đó |
| Không tìm thấy lỗi nghĩa là cấu trúc đúng | Chỉ có nghĩa tập test hiện tại chưa phát hiện lỗi |
| Stress test chứng minh lock-free/wait-free | Progress guarantee cần lập luận; test chỉ hỗ trợ phát hiện lỗi |
| Shrinker concurrency chỉ cần xóa event | Phải giữ invocation/response và quan hệ nhân quả của schedule |

## 15. Bài tập tự luyện và gợi ý

**Bài 1 — Reference model.** Vì sao nên dùng list làm oracle cho stack thay vì dùng một stack khác có cùng cách cài đặt?

*Gợi ý:* Model đơn giản và độc lập giúp tránh hai triển khai cùng mắc một lỗi thuật toán.

**Bài 2 — Stateful test.** Vì sao `push(5)`, `pop()` chưa đủ kiểm tra lỗi pop trên stack rỗng?

*Gợi ý:* Cần thêm một pop sau khi stack đã trở về rỗng.

**Bài 3 — State-aware generator.** Khi stack rỗng, generator nên thay đổi xác suất các lệnh như thế nào?

*Gợi ý:* Tăng xác suất push nhưng vẫn giữ pop/peek để kiểm tra hợp đồng empty.

**Bài 4 — Boundary values.** Nêu bốn nhóm giá trị nên được ưu tiên trong random test.

*Gợi ý:* `0`, `±1`, giá trị cực trị kiểu số, duplicate và chỉ số sát biên là các lựa chọn tốt.

**Bài 5 — Differential testing.** Nếu SUT trả đúng kết quả pop nhưng size sai, harness có phát hiện không?

*Gợi ý:* Có, nếu kiểm tra size sau mỗi lệnh.

**Bài 6 — Seed.** Vì sao cần lưu trace ngoài seed?

*Gợi ý:* Thay đổi generator có thể khiến cùng seed tạo ra chuỗi lệnh khác.

**Bài 7 — Failure signature.** Vì sao không nên chấp nhận mọi exception khi shrink một lỗi sai kết quả?

*Gợi ý:* Candidate có thể tạo ra lỗi mới không liên quan; giữ loại invariant hoặc exception ban đầu.

**Bài 8 — Delta debugging.** ddmin làm gì khi bỏ một chunk mà lỗi vẫn còn?

*Gợi ý:* Giữ candidate ngắn hơn và tiếp tục thử trên trace đã giảm.

**Bài 9 — 1-minimal.** Một trace 1-minimal có chắc là trace ngắn nhất toàn cục không?

*Gợi ý:* Không; nó chỉ không thể bỏ riêng một lệnh theo phép xóa đang dùng.

**Bài 10 — Shrinking tham số.** Vì sao giá trị 0 thường là ứng viên shrink hữu ích?

*Gợi ý:* Nó đơn giản, dễ đọc và thường giữ được lỗi không phụ thuộc độ lớn giá trị.

**Bài 11 — Precondition.** Shrinker xóa `push(7)` khỏi trước `pop()` và nhận ra lỗi mới do pop rỗng. Cần xử lý thế nào?

*Gợi ý:* Giữ failure signature ban đầu hoặc ràng buộc candidate theo precondition của kịch bản.

**Bài 12 — Hash table.** Nên sinh những loại khóa nào để kiểm tra collision và delete?

*Gợi ý:* Khóa trùng, khóa khác nhau cùng hash, xóa khóa ở giữa probe cluster và chèn lại.

**Bài 13 — Cây cân bằng.** Những dãy khóa nào dễ làm lộ lỗi rotation/rebalance?

*Gợi ý:* Tăng dần, giảm dần, xen kẽ min/max, duplicate và xóa root hoặc node hai con.

**Bài 14 — Graph.** Reference model đơn giản nào có thể dùng cho đồ thị vô hướng?

*Gợi ý:* Tập đỉnh và tập cạnh chuẩn hóa cặp đầu mút; kiểm tra tính đối xứng adjacency.

**Bài 15 — Concurrent schedule.** Vì sao chỉ random thứ tự lời gọi không đủ để kiểm tra lock-free stack?

*Gợi ý:* Lỗi có thể xuất hiện giữa các bước nội bộ như load, đọc next và CAS; cần kiểm soát interleaving.

**Bài 16 — Regression.** Sau khi shrink được lỗi còn ba lệnh, nên làm gì với trace đó?

*Gợi ý:* Chuyển thành regression test cố định và giữ trong corpus.

---

**Điểm cần nắm:** Sinh chuỗi thao tác kiểm tra cấu trúc dữ liệu qua nhiều trạng thái thay đổi. Reference model cung cấp kết quả mong đợi; generator có nhận biết trạng thái và ưu tiên giá trị biên giúp khám phá nhiều đường đi. Khi lỗi xuất hiện, lưu seed, trace và failure signature rồi dùng delta debugging để xóa các đoạn không cần thiết, tiếp tục shrink tham số. Kết quả 1-minimal không nhất thiết ngắn nhất toàn cục, nhưng thường đủ nhỏ để hiểu và tái hiện lỗi. Chuyển trace tối thiểu thành regression test để ngăn lỗi quay lại; với cấu trúc đồng thời, phải ghi và shrink cả lịch xen kẽ cùng quan hệ nhân quả.
