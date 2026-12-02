# Phân biệt thiếu khóa với giá trị rỗng hợp lệ

Một hệ thống lưu điểm bài kiểm tra có ánh xạ `studentId → score`. Nếu truy vấn học viên `S01` trả về `0`, đó có thể là **điểm số hợp lệ**. Nếu chưa có điểm, hệ thống có thể biểu diễn bằng `None` hoặc `null`. Nhưng nếu **không hề có khóa `S01`**, đây lại là một trạng thái khác: có thể học viên chưa được ghi danh, chưa có bản ghi hoặc dữ liệu chưa được tải. Trộn ba trạng thái này khiến chương trình tính điểm trung bình sai, ghi đè thiết lập, bỏ qua dữ liệu đã có hoặc tạo các bản ghi ngoài ý muốn.

Bài học thuộc chương **Tập hợp và ánh xạ** của học phần **COMPUTER_SCIENCE_DATA_STRUCTURES**. Trong lộ trình học mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị, việc lựa chọn cấu trúc dữ liệu cần dựa trên **bất biến, thao tác và độ phức tạp thời gian/bộ nhớ**. Ở đây, trọng tâm là một bất biến của **map/dictionary**: **một khóa có mặt trong cấu trúc hay không phải được xác định độc lập với giá trị lưu tại khóa ấy**.

## 1. Khóa có tồn tại không? Giá trị có rỗng không? Đó là hai câu hỏi

**Map** là cấu trúc lưu các cặp `key → value`, trong đó mỗi khóa xác định tối đa một giá trị theo quan hệ bằng nhau của khóa. Về toán học, có thể xem map như một **hàm bộ phận** (*partial function*):

\[
M : K \rightharpoonup V,
\]

với tập khóa hiện diện `dom(M)` (*domain*) là một tập con của `K`. Một khóa `k` có hai trạng thái cơ bản:

\[
\operatorname{lookup}(M,k)=
\begin{cases}
\operatorname{Missing}, & k\notin\operatorname{dom}(M),\\
\operatorname{Present}(M[k]), & k\in\operatorname{dom}(M).
\end{cases}
\]

**Giá trị `M[k]` có thể bằng `null`, `None`, `0`, `false`, `""`, `[]` hoặc một tập hợp rỗng**, nếu kiểu dữ liệu và ngôn ngữ cho phép. Không giá trị nào trong số đó tự chứng minh rằng khóa vắng mặt.

Hãy quan sát map logic:

```text
scores = {
    "An":    0,
    "Bình":  9,
    "Châu":  None
}

Truy vấn         Khóa tồn tại?    Giá trị
------------------------------------------------
"An"            CÓ               0
"Bình"          CÓ               9
"Châu"          CÓ               None
"Dũng"          KHÔNG            không có giá trị
```

Ba dòng đầu đều là **khóa đang có** trong map. Dòng cuối không có bản ghi. Nếu chỉ xét kết quả `if value` hoặc `value != None`, ta dễ gộp nhầm nhiều tình huống.

### 1.1. Set và map khác nhau ở điểm nào?

Một **set** lưu tính chất **thuộc / không thuộc** tập; không có giá trị kèm theo mỗi phần tử. Với set `S`, câu hỏi cơ bản là `k in S`.

Một **map** lưu **cả tập khóa** và **giá trị ứng với từng khóa**. Có thể coi `keys(M)` như một set, nhưng `lookup(M,k)` cần trả thêm thông tin giá trị nếu khóa tồn tại. Nhầm `containsKey(k)` với `get(k) != null` sẽ làm mất đúng sự khác biệt này.

### 1.2. Bảng trạng thái tối thiểu

| Trạng thái | `contains(k)` | Kết quả tra cứu có trạng thái | Ý nghĩa ví dụ |
| --- | --- | --- | --- |
| Khóa vắng mặt | `false` | `Missing` | Chưa tạo bản ghi điểm |
| Khóa có giá trị `null`/`None` | `true` | `Present(null)` | Có bản ghi nhưng điểm chưa xác định |
| Khóa có giá trị `0` | `true` | `Present(0)` | Đã chấm và đạt 0 điểm |
| Khóa có giá trị `false` | `true` | `Present(false)` | Đã ghi nhận lựa chọn Tắt |
| Khóa có giá trị `""` | `true` | `Present("")` | Đã nhập chuỗi trống |
| Khóa có danh sách rỗng `[]` | `true` | `Present([])` | Có bản ghi và không có mục con |

**Hợp đồng dữ liệu quyết định ý nghĩa `null`**. Nó có thể nghĩa là “chưa biết”, “người dùng cố ý xóa giá trị”, “không áp dụng”, hoặc thậm chí không được phép. Nhưng ngay cả khi `null` được xem là *rỗng về nghiệp vụ*, nó vẫn khác với **khóa hoàn toàn không được lưu**.

## 2. Vì sao kiểm tra truthiness không thay thế kiểm tra sự hiện diện?

Nhiều ngôn ngữ chuyển giá trị sang Boolean trong câu lệnh điều kiện. Đây là **truthiness**, không phải **key membership**.

```python
scores = {"An": 0, "Bình": None, "Châu": 8}

if scores.get("An"):
    print("Đã có điểm")       # Không in: 0 là falsy

if scores.get("Bình"):
    print("Đã có điểm")       # Không in: None là falsy

if scores.get("Dũng"):
    print("Đã có điểm")       # Không in: không có khóa
```

Ba nhánh không chạy nhưng đại diện cho **ba trạng thái khác nhau**: có điểm 0, có giá trị `None`, thiếu khóa. Vì vậy:

1. **Kiểm tra hiện diện**: “Có cặp khóa–giá trị nào lưu dưới tên `k` không?”
2. **Kiểm tra giá trị**: “Nếu có, giá trị là bao nhiêu/có bằng `None` không/có hợp lệ không?”
3. **Kiểm tra điều kiện nghiệp vụ**: “Điểm đã công bố chưa? Thông tin có đủ để chấm chưa?”

Một map không tự quyết định được câu hỏi thứ ba; nó cần schema và quy tắc của ứng dụng.

Trong JavaScript, `false`, `0`, `""`, `null`, `undefined` đều là *falsy*. Trong Python, `None`, `False`, `0`, `""`, `[]`, `{}` cũng là *falsy*. **Tập các giá trị falsy khác nhau giữa ngôn ngữ**, nhưng nguy cơ chung là dùng Boolean của **giá trị** để suy ra **sự tồn tại của khóa**.

## 3. Python `dict`: `in`, `get` và sentinel riêng

Python `dict` cho phép `None` làm **giá trị hợp lệ**. Hãy tách rõ các thao tác:

```python
scores = {
    "An": 0,
    "Bình": None,
    "Châu": 8,
}

assert "An" in scores
assert "Bình" in scores
assert "Dũng" not in scores

assert scores["An"] == 0
assert scores["Bình"] is None

assert scores.get("Bình") is None   # Khóa có mặt
assert scores.get("Dũng") is None   # Khóa vắng mặt
```

`dict.get(k)` trả `None` khi không thấy khóa nếu không chỉ định mặc định. Vì `None` cũng có thể được lưu, **kết quả `get` một mình không phân biệt được hai trường hợp**.

### 3.1. Cách đơn giản: kiểm tra thành viên trước

```python
def describe_score(scores: dict, student: str) -> str:
    if student not in scores:
        return "Chưa có khóa học viên"

    score = scores[student]
    if score is None:
        return "Có bản ghi nhưng chưa có điểm"
    return f"Điểm: {score}"  # Bao gồm điểm 0

assert describe_score({"An": 0}, "An") == "Điểm: 0"
```

Cách này rõ nghĩa khi xử lý tuần tự. Nhưng trong môi trường **nhiều luồng hay nhiều tác nhân cùng sửa map**, hai thao tác `student in scores` và `scores[student]` có thể quan sát **hai trạng thái khác nhau** nếu không có đồng bộ. Vấn đề này sẽ được phân tích ở mục 13.

### 3.2. Sentinel độc nhất cho trường hợp thiếu khóa

Nếu muốn tra cứu **một lần**, hãy tạo sentinel không thể nhầm với dữ liệu thật:

```python
MISSING = object()

scores = {"An": 0, "Bình": None, "Châu": 8}

value = scores.get("Bình", MISSING)
assert value is None              # Present(None)
assert value is not MISSING

value = scores.get("Dũng", MISSING)
assert value is MISSING          # Missing

value = scores.get("An", MISSING)
assert value == 0                # Present(0)
```

**Dùng `is`, không dùng `==`, để kiểm tra sentinel**: `is` kiểm tra danh tính chính đối tượng duy nhất. Sentinel phải là một đối tượng **không bao giờ được dùng như giá trị dữ liệu hợp lệ** trong cùng hợp đồng.

Không nên chọn chuỗi `"__missing__"`, `-1`, `0` hay `None` làm sentinel khi ứng dụng cho phép lưu những giá trị đó. Sentinel `object()` riêng phù hợp trong bộ nhớ một tiến trình Python; nếu dữ liệu phải **serialize** ra JSON hoặc qua mạng, cần một kiểu kết quả có trường trạng thái rõ ràng thay vì cố truyền đối tượng sentinel.

### 3.3. Trả kết quả có trạng thái

```python
from dataclasses import dataclass
from typing import Any

@dataclass(frozen=True)
class LookupResult:
    found: bool
    value: Any = None

def lookup(mapping: dict, key: str) -> LookupResult:
    marker = object()
    value = mapping.get(key, marker)
    if value is marker:
        return LookupResult(found=False)
    return LookupResult(found=True, value=value)

assert lookup({"a": None}, "a") == LookupResult(True, None)
assert lookup({"a": None}, "b") == LookupResult(False, None)
```

Hai đối tượng kết quả vẫn khác nhau do **`found`**, dù trường `value` đều là `None`. Nếu dùng kiểu tĩnh chặt chẽ hơn, có thể mô hình hóa bằng một **union có phân biệt nhánh** (*discriminated union*), để nhánh thiếu khóa không phải mang theo `value`.

### 3.4. Những API có thể thay đổi map

- `scores[k]`: nếu không có khóa, `dict` thường ném `KeyError`; **không tự thêm** khóa.
- `scores.get(k, default)`: trả mặc định khi thiếu nhưng **không chèn** khóa.
- `scores.setdefault(k, default)`: nếu thiếu khóa thì **thêm** cặp `k → default`, sau đó trả giá trị; nếu đã có `k → None` thì giữ nguyên `None`.
- `collections.defaultdict(factory)[k]`: việc tra cứu bằng `[]` đối với khóa thiếu có thể **gọi factory rồi tạo khóa**; `get(k)` không kích hoạt factory theo cách đó.
- `del scores[k]`: xóa **cặp khóa–giá trị**; khác với gán `scores[k] = None`, vốn **giữ khóa**.

Lựa chọn API tra cứu cần xét cả **tác dụng phụ**, không chỉ giá trị trả về.

## 4. JavaScript: `Map.has` khác `Map.get`

JavaScript `Map` có thể lưu `undefined` như một **giá trị hợp lệ**, nhưng `get` cũng trả `undefined` khi khóa không tồn tại.

```javascript
const scores = new Map();
scores.set("An", 0);
scores.set("Bình", null);
scores.set("Châu", undefined);

console.log(scores.get("An"));          // 0
console.log(scores.get("Bình"));        // null
console.log(scores.get("Châu"));        // undefined
console.log(scores.get("Dũng"));        // undefined

console.log(scores.has("Châu"));        // true
console.log(scores.has("Dũng"));        // false
```

**Không dùng `map.get(key) === undefined` để khẳng định khóa thiếu** nếu map cho phép giá trị `undefined`. Hãy dùng `map.has(key)`, hoặc API trả kết quả có trạng thái.

### 4.1. Đối tượng `Object` thường và thuộc tính kế thừa

Với object dùng như map, cần phân biệt thêm **thuộc tính sở hữu** (*own property*) và **thuộc tính trên prototype chain**:

```javascript
const record = { score: null, passed: false, count: 0 };

console.log(Object.hasOwn(record, "score"));   // true
console.log(Object.hasOwn(record, "missing")); // false
console.log("toString" in record);            // thường true do kế thừa
console.log(Object.hasOwn(record, "toString"));// false
```

Toán tử `in` hỏi thuộc tính có tồn tại **trên object hoặc chuỗi prototype** hay không. Nếu ta muốn kiểm tra **khóa dữ liệu trực tiếp** do ứng dụng lưu trên object, `Object.hasOwn(obj, key)` phù hợp hơn. Ở môi trường JavaScript cũ không có `Object.hasOwn`, có thể dùng `Object.prototype.hasOwnProperty.call(obj, key)`.

Với tập khóa bất kỳ từ bên ngoài, đặc biệt khi có khóa như `"__proto__"` hoặc `"constructor"`, việc dùng object thường như từ điển đòi hỏi chú ý **prototype pollution** và phép truy cập; `Map` hoặc object không có prototype như `Object.create(null)` thường là lựa chọn dễ kiểm soát hơn tùy yêu cầu.

### 4.2. `||` và `??` đều không hoàn toàn thay thế phép kiểm tra tồn tại

```javascript
const options = { retries: 0, enabled: false, label: "", owner: null };

console.log(options.retries || 3);        // 3: mất giá trị 0
console.log(options.retries ?? 3);        // 0: giữ được 0
console.log(options.enabled || true);    // true: mất giá trị false
console.log(options.enabled ?? true);    // false
console.log(options.owner ?? "default"); // "default": coi null là rỗng
```

`??` (*nullish coalescing*) chỉ dùng mặc định khi vế trái là `null` hoặc `undefined`, nên **tốt hơn `||`** cho `0`, `false`, `""`. Nhưng nếu `null` là giá trị hợp lệ có ý nghĩa “cố ý bỏ trống”, ngay cả `??` cũng làm mất ý nghĩa ấy. Khi cần phân biệt **thiếu thuộc tính** với **hiện diện giá trị null**, hãy dùng `Object.hasOwn(options, "owner")`.

### 4.3. Trả về một union có trạng thái trong TypeScript

```typescript
type Lookup<V> =
  | { found: false }
  | { found: true; value: V };

function lookup<K, V>(map: Map<K, V>, key: K): Lookup<V> {
  if (!map.has(key)) return { found: false };
  return { found: true, value: map.get(key) as V };
}

const config = new Map<string, string | null>();
config.set("theme", null);

const result = lookup(config, "theme");
if (result.found) {
  console.log(result.value); // null: khóa có mặt
}
```

Ví dụ giả định map không bị thay đổi bất đồng bộ giữa lần `has` và `get` trong cùng đoạn mã tuần tự. Trong chương trình có trạng thái chia sẻ giữa các tác nhân, nên áp dụng API đồng bộ/transaction phù hợp. Điểm mạnh của kiểu union là trình biên dịch buộc người dùng xử lý **nhánh thiếu khóa** trước khi xem `value`.

## 5. Cùng bài toán ở Go, Java, C++ và Rust

Các ngôn ngữ cung cấp API khác nhau, nhưng câu hỏi bản chất vẫn là **membership** và **value**.

### 5.1. Go: cú pháp `value, ok := map[key]`

```go
package main

import "fmt"

func main() {
    scores := map[string]int{
        "An": 0,
        "Bình": 9,
    }

    x, exists := scores["An"]
    fmt.Println(x, exists) // 0 true

    y, exists := scores["Dũng"]
    fmt.Println(y, exists) // 0 false
}
```

Với `map[string]int`, tra cứu khóa thiếu trả **zero value** của `int` là `0`. Phải dùng **dạng hai giá trị** (*comma-ok*) để phân biệt thiếu khóa với `Present(0)`. Nếu value là con trỏ, `nil` cũng có thể là giá trị có mặt trong map, vì vậy `ok` vẫn quan trọng.

Gán vào `nil map` gây lỗi runtime, còn đọc từ `nil map` hợp lệ và trả zero value cùng `ok=false`. Đừng tự suy ra map được khởi tạo chỉ vì một phép đọc không ném lỗi.

### 5.2. Java: `containsKey` bên cạnh `get`

```java
import java.util.HashMap;
import java.util.Map;

class Demo {
    public static void main(String[] args) {
        Map<String, Integer> scores = new HashMap<>();
        scores.put("An", 0);
        scores.put("Bình", null);

        System.out.println(scores.get("Bình"));          // null
        System.out.println(scores.get("Dũng"));          // null
        System.out.println(scores.containsKey("Bình"));  // true
        System.out.println(scores.containsKey("Dũng"));  // false
    }
}
```

`HashMap` cho phép `null` làm giá trị, nên `get(k) == null` **không** đồng nghĩa `!containsKey(k)`. Một số triển khai khác như `ConcurrentHashMap` **không cho phép** khóa hoặc giá trị `null`; phải phân biệt **quy tắc của interface** với ràng buộc từng implementation.

Lưu ý: `computeIfAbsent` trong Java xử lý trường hợp khóa **vắng mặt hoặc đang ánh xạ tới `null`** như điều kiện để tính lại. Nếu `null` mang ý nghĩa “đã lưu kết quả hợp lệ”, dùng API này có thể khiến tác vụ được tính nhiều lần ngoài dự kiến.

### 5.3. C++: `find` khác `operator[]`

```cpp
#include <cassert>
#include <string>
#include <unordered_map>

int main() {
    std::unordered_map<std::string, int> scores{
        {"An", 0}, {"Binh", 9}
    };

    auto it = scores.find("An");
    assert(it != scores.end());
    assert(it->second == 0);      // Present(0)

    assert(scores.find("Dung") == scores.end());

    // operator[] sẽ thêm khóa Dung với int mặc định bằng 0!
    int value = scores["Dung"];
    assert(value == 0);
    assert(scores.find("Dung") != scores.end());
}
```

`unordered_map::find(k)` kiểm tra mà **không thêm khóa**; `at(k)` truy cập giá trị và ném `std::out_of_range` nếu thiếu. Ngược lại, `operator[]` có thể **tạo phần tử mới** với giá trị khởi tạo mặc định khi khóa chưa có. Đây là tác dụng phụ nguy hiểm nếu chỉ định “đọc thử”.

Trong C++ hiện đại, `contains(k)` (từ C++20 ở các container liên quan) cho phép kiểm tra sự hiện diện trực tiếp. Muốn xử lý một phần tử tìm được, iterator từ `find` tránh cần tra cứu lại trong tình huống tuần tự.

### 5.4. Rust: `Option` phân biệt `None` vắng mặt và `Some`

```rust
use std::collections::HashMap;

fn main() {
    let mut scores: HashMap<&str, Option<i32>> = HashMap::new();
    scores.insert("An", Some(0));
    scores.insert("Binh", None);

    assert_eq!(scores.get("An"), Some(&Some(0)));
    assert_eq!(scores.get("Binh"), Some(&None));
    assert_eq!(scores.get("Dung"), None);
}
```

Hai lớp `Option` có ý nghĩa khác nhau:

- `Option` **bên ngoài** do `get` trả: `None` nghĩa là **thiếu khóa**.
- `Option` **bên trong** được lưu làm giá trị: `None` nghĩa là **khóa có mặt nhưng giá trị chưa có**.

Kiểu `Option<Option<T>>` không phải sự thừa thãi vô nghĩa nếu bài toán thật sự có ba trạng thái.

## 6. Bất biến của tập khóa và phép cập nhật

Một map cần duy trì các bất biến:

1. Theo quy tắc bằng nhau của khóa, **mỗi khóa xuất hiện tối đa một lần**.
2. `contains(k)` đúng **khi và chỉ khi** `k` thuộc tập khóa lưu trữ, không phụ thuộc giá trị.
3. Gán `M[k] = v` cho khóa mới **tăng số lượng khóa thêm một**; gán cho khóa đã có **không tăng số lượng khóa** (trừ khi cấu trúc có semantics đặc biệt).
4. Xóa `k` làm `k` vắng mặt, khác với **gán `k → null`**; xóa một khóa không tồn tại thường không làm thay đổi map hoặc trả trạng thái lỗi tùy API.
5. Giá trị mặc định trả ra khi tra cứu thiếu **không nhất thiết được lưu vào map**; chỉ những phép có hợp đồng chèn mới làm thay đổi `dom(M)`.

Ví dụ dùng Python:

```python
status = {}
assert len(status) == 0

status["job-1"] = None
assert len(status) == 1
assert "job-1" in status

status["job-1"] = False
assert len(status) == 1
assert status["job-1"] is False

del status["job-1"]
assert len(status) == 0
assert "job-1" not in status
```

### 6.1. Phân biệt `set`, `insert-if-absent`, `remove`

| Thao tác logic | Nếu khóa vắng mặt | Nếu khóa có giá trị `null` | Nếu khóa có giá trị thường |
| --- | --- | --- | --- |
| `contains(k)` | `false` | `true` | `true` |
| `lookup(k)` | `Missing` | `Present(null)` | `Present(v)` |
| `set(k, x)` | Tạo `k → x` | Ghi đè `null` bằng `x` | Ghi đè `v` bằng `x` |
| `insert_if_absent(k, x)` | Tạo `k → x` | **Giữ `null`** | Giữ `v` |
| `remove(k)` | Không có phần tử để xóa | Xóa khóa | Xóa khóa |

Tên phương thức và cách báo thành công phụ thuộc thư viện. Nhưng **`insert-if-absent` đúng nghĩa** phải dựa trên **sự hiện diện của khóa**, không dựa trên “giá trị khác `null`”.

## 7. Giá trị mặc định: khi nào được phép dùng?

Một giá trị mặc định có thể là **quy tắc nghiệp vụ hợp lệ**, ví dụ số lượt truy cập của một trang chưa xuất hiện trong bảng đếm được coi là `0`. Nhưng giá trị mặc định **không tự tạo ra sự hiện diện của khóa**.

```python
visits = {"home": 0}

assert visits.get("home", 0) == 0
assert visits.get("not-found", 0) == 0
assert "home" in visits
assert "not-found" not in visits
```

Nếu muốn một bộ đếm dùng phép `count = visits.get(k, 0) + 1`, đó là thiết kế hợp lý **vì domain quy định khóa thiếu tương đương 0 cho phép tính tăng đếm**, chứ không phải vì thiếu khóa luôn có nghĩa bằng 0.

Ngược lại, ở bản ghi điểm học viên, `score=0` là kết quả hợp lệ; `get(student, 0)` sẽ làm học viên chưa có bản ghi trông như đã được chấm 0. Khi tính tỷ lệ hoàn thành, thống kê học lực hoặc xuất báo cáo, sự nhầm lẫn này có hậu quả nghiêm trọng.

### 7.1. Khi nào dùng default mà vẫn phải biết nguồn gốc?

Một đối tượng cấu hình có `timeout_ms` tùy chọn:

```text
Chưa có khóa timeout_ms  → kế thừa timeout từ cấu hình cha
timeout_ms = 0           → vô hiệu hóa thời gian chờ (nếu schema cho phép)
timeout_ms = null        → người dùng chủ ý xóa giá trị (nếu schema định nghĩa)
timeout_ms = 5000        → chờ 5 giây
```

Trong thiết kế này, ngay cả `??` cũng có thể sai nếu nó coi `null` như thiếu khóa. Hệ thống phải làm rõ **trạng thái nào cho phép fallback**, và trạng thái nào biểu thị một lựa chọn chủ ý.

### 7.2. Bẫy dùng `get` để gán mặc định

```python
settings = {"retries": 0}

# Sai khi muốn giữ giá trị 0:
retries = settings.get("retries") or 3
assert retries == 3

# Giữ số 0, nhưng vẫn không phân biệt được Present(None) và Missing:
retries = settings.get("retries", 3)
assert retries == 0

# Muốn biết chính xác:
if "retries" not in settings:
    retries = 3
else:
    retries = settings["retries"]
assert retries == 0
```

Nếu dữ liệu nhập vào có thể bị sửa bởi tác nhân khác, việc kiểm tra và lấy cần đặt trong cơ chế đồng bộ thích hợp hoặc dùng phép lookup nguyên tử do API cung cấp.

## 8. JSON và API cập nhật: `null` không giống thuộc tính bị bỏ qua

JSON có giá trị `null`, nhưng **không có giá trị `undefined`**. So sánh hai payload:

```json
{"displayName": null}
```

và:

```json
{}
```

Trong trường hợp đầu, thuộc tính `displayName` **có mặt** và chứa `null`. Trường hợp sau, thuộc tính **vắng mặt**. Hai tài liệu có nghĩa giống nhau hay không hoàn toàn phụ thuộc schema/API.

Ví dụ quy ước cập nhật riêng của ứng dụng:

| Payload cập nhật | Quy tắc ví dụ |
| --- | --- |
| `{}` | Giữ nguyên tên hiện có |
| `{"displayName":null}` | Chủ ý xóa tên hiển thị |
| `{"displayName":""}` | Đặt tên thành chuỗi trống, nếu cho phép |
| `{"displayName":"An"}` | Đặt tên thành “An” |

**Đây là quy ước ví dụ, không phải quy tắc chung của mọi API.** Đặc biệt, **JSON Merge Patch (RFC 7396)** định nghĩa `null` trong object patch để **xóa một member**. Nếu cần thực sự lưu giá trị `null` thay vì xóa thuộc tính, phải chọn cơ chế cập nhật khác, chẳng hạn một thao tác **JSON Patch** với semantics phù hợp hoặc endpoint có schema phân biệt rõ hành vi.

Trong JavaScript, `JSON.stringify({a: undefined})` thông thường bỏ thuộc tính `a`, còn `JSON.stringify({a: null})` giữ `"a":null`. Vì vậy phép serialize có thể thay đổi **tính hiện diện** của thuộc tính. Không dùng `undefined` làm một “giá trị JSON” có thể truyền qua mạng.

### 8.1. Đọc một bản cập nhật có thể có ba trạng thái

```typescript
type FieldPatch<T> =
  | { kind: "unchanged" }
  | { kind: "set"; value: T }
  | { kind: "clear" };

// "unchanged": không có yêu cầu sửa
// "set": đặt giá trị mới
// "clear": xóa trường theo quy tắc nghiệp vụ
```

Một kiểu kết quả có **ba nhánh tường minh** thường an toàn hơn việc giao cho mọi lớp hệ thống tự đoán nghĩa của `null`, đặc biệt khi một payload đi qua form, API, hàng đợi thông điệp và kho dữ liệu.

## 9. SQL: không có hàng và hàng có `NULL` cũng khác nhau

Khi chuyển từ map trong bộ nhớ sang cơ sở dữ liệu, sự phân biệt vẫn cần thiết:

```sql
-- Học viên S01 có hàng dữ liệu nhưng score chưa xác định:
SELECT score FROM grades WHERE student_id = 'S01';
-- Kết quả: một hàng, score = NULL

-- Học viên S99 không có hàng dữ liệu:
SELECT score FROM grades WHERE student_id = 'S99';
-- Kết quả: không có hàng nào
```

**Một hàng chứa SQL `NULL` khác với không tìm thấy hàng nào.** Hơn nữa, logic ba giá trị của SQL (`TRUE`, `FALSE`, `UNKNOWN`) có quy tắc riêng: `score = NULL` không phải phép so sánh đúng để tìm `NULL`; thông thường phải dùng `score IS NULL`.

```sql
SELECT student_id
FROM grades
WHERE score IS NULL;
```

Truy vấn này tìm **những hàng thực sự tồn tại và có `score IS NULL`**, không thể tự liệt kê những học viên hoàn toàn không có hàng trong bảng `grades`. Để tìm học viên thiếu bản ghi điểm, thường cần tham chiếu tập học viên và dùng phép nối/truy vấn ngoại lệ thích hợp, ví dụ `NOT EXISTS`.

Khi API chuyển kết quả SQL thành dict/JSON, hãy bảo toàn thông tin **có hàng hay không** thay vì chỉ trả một `score: null` chung cho cả hai trường hợp.

## 10. Cache: phân biệt chưa tra, đã tra nhưng không có, và có giá trị rỗng

**Caching** làm bài toán phức tạp hơn. Ta có thể cần phân biệt **ba lớp trạng thái**:

1. **Cache miss**: chưa tra hoặc entry đã hết hạn, cần truy cập nguồn dữ liệu.
2. **Cache hit với kết quả nguồn “không tìm thấy”**: đã tra và biết nguồn hiện không có bản ghi, thường gọi là **negative cache**.
3. **Cache hit với kết quả “có bản ghi”**: có thể có giá trị `null` hợp lệ hoặc một giá trị cụ thể.

```text
                           CACHE
                             │
             ┌───────────────┼──────────────────┐
             ▼               ▼                  ▼
         Chưa có entry   Entry NOT_FOUND     Entry FOUND
             │               │                  │
        Tra nguồn        Không cần tra         Giá trị có thể
        dữ liệu          nếu còn TTL          là null/0/false
```

Nếu chỉ lưu `cache[key] = None` cho cả “không có dữ liệu nguồn” và “nguồn có giá trị None”, sẽ không thể phân biệt. Nếu dùng `get(key) is None` để kiểm tra cache hit, thậm chí **cache miss** cũng bị nhập chung, khiến hệ thống liên tục tra lại những kết quả rỗng.

### 10.1. Thiết kế entry phân biệt trạng thái

```python
from dataclasses import dataclass
from typing import Any

@dataclass(frozen=True)
class CacheEntry:
    source_found: bool
    value: Any = None

cache = {}

# Chưa có entry:
assert "user-1" not in cache

# Đã tra nguồn và biết không có bản ghi:
cache["user-1"] = CacheEntry(source_found=False)
assert "user-1" in cache
assert cache["user-1"].source_found is False

# Đã tra nguồn, có bản ghi nhưng trường dữ liệu chính là None:
cache["user-2"] = CacheEntry(source_found=True, value=None)
assert cache["user-2"].source_found is True
```

Ứng dụng thực còn cần **TTL**, cập nhật hoặc vô hiệu hóa cache khi dữ liệu nguồn đổi và chính sách xử lý lỗi nguồn. Negative caching quá lâu có thể làm một bản ghi mới tạo **chưa hiển thị ngay**, dù nguồn đã có; TTL hoặc invalidation phải phù hợp nghiệp vụ.

### 10.2. Dùng cache trong các bài toán cấu trúc dữ liệu

- **Memoization:** kết quả hợp lệ có thể là `0`, `False`, `""` hoặc `None`; phải biết lời gọi đã được tính chưa. Nếu không, hàm có thể tính đi tính lại.
- **BFS/DFS:** `visited` thường nên là **set** lưu thành viên đã thăm, thay vì map trả `None` cho tất cả đỉnh, vì điều cần biết chỉ là **đã thăm hay chưa**.
- **Bảng băm với khóa thất bại:** có thể dùng entry đặc biệt “not found” để giảm truy vấn không hiệu quả, nhưng entry phải có trạng thái tách biệt với giá trị hợp lệ.

## 11. Bài toán thực tế: điểm học tập và danh sách kề đồ thị

### 11.1. Tính điểm trung bình chỉ từ bài đã chấm

Giả sử ánh xạ điểm chứa:

```python
scores = {
    "s1": 0,       # Đã chấm: 0 điểm
    "s2": 10,      # Đã chấm: 10 điểm
    "s3": None,    # Có bản ghi nhưng chưa chấm
    # s4 hoàn toàn không có khóa
}
```

Theo một quy tắc nghiệp vụ minh họa, chỉ những giá trị **không phải `None`** mới được tính là đã chấm:

```python
graded = [score for score in scores.values() if score is not None]
average = sum(graded) / len(graded) if graded else None
assert average == 5.0
```

**Không lọc bằng `if score`**, vì như thế sẽ bỏ cả điểm `0` và tính trung bình sai thành `10.0`. Nếu nghiệp vụ cần tính học viên không có bản ghi là một loại dữ liệu riêng, phải kết hợp với **tập học viên mục tiêu**, không tự suy ra từ `scores.values()`.

### 11.2. Danh sách kề trong đồ thị

Một đồ thị có thể lưu `adjacency: vertex → list[neighbors]`:

```python
adjacency = {
    "A": ["B"],
    "B": [],       # B là một đỉnh tồn tại, nhưng không có cạnh đi ra
}

assert "B" in adjacency
assert adjacency["B"] == []
assert "C" not in adjacency
```

Với đồ thị có hướng, `B → []` nghĩa là đỉnh `B` **có trong biểu diễn** và có bậc ra bằng 0. Còn thiếu khóa `C` có thể biểu thị **đỉnh không tồn tại trong tập đỉnh** hoặc một cách lưu trữ bỏ qua các đỉnh không có cạnh; phải đọc đặc tả biểu diễn để biết.

Nếu dùng `adjacency.get(v, [])` khi duyệt, nó có thể **hữu ích** để tránh lỗi đối với đỉnh không có hàng kề, nhưng đồng thời **che giấu** sự khác nhau giữa “đỉnh tồn tại và có danh sách kề rỗng” với “đỉnh không được khai báo”. Thuật toán kiểm tra hợp lệ đầu vào có thể cần `v in vertices` hoặc `v in adjacency` thay vì chỉ lấy mặc định `[]`.

### 11.3. Cấu hình quyền hạn và tính năng

```python
flags = {"export_enabled": False}

assert "export_enabled" in flags
assert flags["export_enabled"] is False
assert "admin_enabled" not in flags
```

`False` có thể là **một quyết định từ chối quyền rõ ràng**, còn thiếu khóa có thể kích hoạt **kế thừa chính sách**. Trộn hai trạng thái có nguy cơ cấp quyền ngoài ý muốn nếu fallback được chọn sai. Khi xử lý quyền truy cập, cần đặc tả rõ chính sách an toàn khi thiếu dữ liệu, ưu tiên **không tự cấp quyền** nếu chưa được chứng minh hợp lệ.

## 12. Chi phí thời gian và bộ nhớ của các lựa chọn

Việc phân biệt khóa thiếu với giá trị rỗng **không đòi hỏi phải quét toàn bộ map** nếu cấu trúc hỗ trợ lookup thích hợp.

| Cấu trúc / thao tác | Kiểm tra hiện diện | Lấy giá trị | Ghi chú |
| --- | --- | --- | --- |
| Hash map thông dụng | Kỳ vọng trung bình `O(1)` | Kỳ vọng trung bình `O(1)` | Trường hợp xấu có thể lớn hơn, tùy collision và triển khai |
| Balanced search tree map | `O(log n)` | `O(log n)` | Có thể duy trì thứ tự khóa, hỗ trợ truy vấn khoảng |
| Mảng cặp khóa–giá trị chưa sắp xếp | `O(n)` | `O(n)` nếu tìm theo khóa | Cần duyệt để tìm khóa |
| Mảng cặp khóa–giá trị sắp theo khóa | `O(log n)` nếu tìm nhị phân | `O(log n)` để xác định vị trí | Chèn/xóa vào giữa có thể `O(n)` do dịch phần tử |
| Set dùng hash | Kỳ vọng trung bình `O(1)` | Không có value tách biệt | Chỉ cần kiểm tra membership |
| Map kết quả có trạng thái | Chi phí tra cứu nền | Chi phí truy xuất nền | Cờ `found`/tag thường chỉ tăng metadata hằng số mỗi kết quả |

Với hash map, nói “`O(1)`” thường là **trung bình/kỳ vọng**, không phải lời hứa worst-case tuyệt đối. Với cây cân bằng, chi phí điển hình là `O(log n)`. **Kiểm tra `contains(k)` rồi `get(k)` có thể phải thực hiện hai lần tra cứu**, vẫn cùng Big-O nhưng thêm hệ số hằng số. Nếu cần cả hiện diện và giá trị, dùng `find` trả iterator hoặc `get` với sentinel/kiểu kết quả có trạng thái có thể tránh tra cứu lặp khi API hỗ trợ.

Về bộ nhớ:

- Map gồm `n` cặp khóa–giá trị thường dùng **`O(n)`** bộ nhớ, chưa kể kích thước dữ liệu mà khóa/giá trị tham chiếu tới.
- Sentinel duy nhất cho lookup chỉ cần **`O(1)`** bộ nhớ bổ sung ở mức đối tượng.
- Mỗi kết quả kiểu `{found, value}` có thêm một tag/flag, nhưng không đổi Big-O bộ nhớ trên mỗi kết quả.
- Cache lưu cả kết quả “không tìm thấy” sẽ có thêm entry cho những khóa âm; bộ nhớ có thể tăng theo số khóa được cache, nên cần quota/TTL/eviction.

## 13. Kiểm tra rồi truy cập: bẫy khi map bị thay đổi đồng thời

Trong code tuần tự, kiểm tra `k in map` rồi lấy `map[k]` là cách đơn giản. Nhưng trong môi trường có **nhiều luồng, nhiều tiến trình hoặc transaction**, hai bước có thể không quan sát cùng một trạng thái:

```text
Luồng A: contains("job-1") → true
Luồng B: remove("job-1")
Luồng A: get("job-1")      → missing
```

Đây là lỗi **check-then-act** (*time-of-check to time-of-use*, TOCTOU). Cách xử lý phụ thuộc nhu cầu:

- Dùng **phép tra cứu đơn** trả trạng thái + giá trị nếu API hỗ trợ và semantics đồng thời bảo đảm điều đó.
- Dùng **khóa** bao quanh toàn bộ thao tác kiểm tra–đọc–sửa trên cấu trúc chia sẻ.
- Dùng phép **atomic insert-if-absent / compare-and-set / transaction** nếu muốn cập nhật chỉ khi chưa có khóa.
- Với cơ sở dữ liệu, dùng **ràng buộc UNIQUE, transaction và thao tác upsert có điều kiện** thay vì chỉ kiểm tra ở ứng dụng rồi mới chèn.

Một lệnh `get` đơn không tự động có tính tuyến tính hóa trên mọi thư viện và mọi ngôn ngữ. Cần biết hợp đồng **thread safety** cụ thể. Trong Python, các ví dụ tuần tự ở trên không được hiểu là bảo đảm an toàn cho mọi chương trình đồng thời.

### 13.1. “Thêm nếu chưa có” phải dựa vào sự hiện diện

Một API memoization hoặc quản lý cấu hình thường cần:

```text
Nếu khóa chưa tồn tại:
    chèn giá trị mặc định
Nếu khóa đã tồn tại:
    giữ nguyên giá trị, kể cả null/false/0
```

Trong môi trường đồng thời, nếu cả hai luồng cùng thấy thiếu khóa rồi tính và chèn, có thể tạo tác vụ lặp, mất công hoặc ghi đè nhau. **Phép kiểm tra và chèn** nên được thực hiện trong thao tác bảo đảm nguyên tử theo cấu trúc/nền tảng, không chỉ là hai câu lệnh tuần tự ở cấp ứng dụng.

## 14. Kiểm thử bất biến và các trường hợp biên

Một bộ kiểm thử phải có cả **khóa thiếu** lẫn **nhiều loại giá trị rỗng hợp lệ**. Không chỉ thử `"A" → 10`.

| Dữ liệu trong map | Truy vấn | Kết quả `found` | Giá trị / kỳ vọng |
| --- | --- | --- | --- |
| `{}` | `k` | `false` | `Missing` |
| `{k: None}` | `k` | `true` | `Present(None)` |
| `{k: 0}` | `k` | `true` | `Present(0)` |
| `{k: False}` | `k` | `true` | `Present(False)` |
| `{k: ""}` | `k` | `true` | `Present("")` |
| `{k: []}` | `k` | `true` | `Present([])` |
| `{k: None}` rồi xóa `k` | `k` | `false` | Khóa thật sự biến mất |
| `{k: 0}` rồi gán lại `k: None` | `k` | `true` | Khóa không biến mất |

Ví dụ kiểm thử Python:

```python
MISSING = object()

cases = [
    ({}, "k", False, None),
    ({"k": None}, "k", True, None),
    ({"k": 0}, "k", True, 0),
    ({"k": False}, "k", True, False),
    ({"k": ""}, "k", True, ""),
    ({"k": []}, "k", True, []),
]

for mapping, key, expected_found, expected_value in cases:
    value = mapping.get(key, MISSING)
    found = value is not MISSING
    assert found is expected_found
    if found:
        assert value == expected_value

mapping = {"k": None}
assert len(mapping) == 1
del mapping["k"]
assert len(mapping) == 0
```

Với chương trình đa luồng, cần thêm kiểm thử tranh chấp và xác nhận ngữ nghĩa atomic của thư viện. Với API qua mạng, cần test cả JSON **thiếu thuộc tính**, **có `null`**, **có `false`**, **có `0`**, cùng các hành vi update/serialize/deserialize.

## 15. Những nhầm lẫn cần tránh

1. **“`map.get(k) is None` nghĩa là không có khóa.”** Sai nếu `None` là giá trị hợp lệ. Dùng membership hoặc sentinel riêng.
2. **“`if map.get(k)` là cách kiểm tra khóa.”** Sai khi giá trị có thể là `0`, `False`, `""`, `None`, v.v.
3. **“Gán `k → null` giống xóa `k`.”** Sai. Gán giữ khóa, xóa loại khóa khỏi domain.
4. **“Lấy giá trị mặc định đã thêm khóa vào map.”** Không đúng với `dict.get` của Python; nhưng một số API như `setdefault` hoặc `defaultdict[key]` lại có tác dụng chèn.
5. **“`Map.get(k) === undefined` của JavaScript đủ kiểm tra thiếu khóa.”** Sai nếu `undefined` được lưu như một giá trị.
6. **“`k in obj` chỉ kiểm tra thuộc tính riêng của object.”** Sai trong JavaScript: có thể thấy thuộc tính kế thừa; dùng `Object.hasOwn` khi cần.
7. **“Toán tử `??` phân biệt mọi trường hợp.”** Sai nếu `null` hiện diện có ý nghĩa riêng; `??` vẫn dùng fallback khi `null`.
8. **“Trong C++, dùng `map[k]` để xem thử mà không thay đổi map.”** Sai nếu thiếu khóa: `operator[]` có thể chèn phần tử.
9. **“Trong Go, trả về zero value nghĩa là có khóa.”** Sai; phải đọc thêm cờ `ok`.
10. **“Kết quả truy vấn SQL là `NULL` cũng giống không có hàng nào.”** Sai. Một bên có hàng với trường null, bên kia không trả hàng.
11. **“Cache lưu `None` chỉ có một trạng thái.”** Sai nếu cần phân biệt cache miss, source not found và found-null.
12. **“Kiểm tra `contains` rồi truy cập luôn an toàn đa luồng.”** Sai nếu có tác nhân khác xóa/chèn giữa hai bước.
13. **“Default luôn làm hệ thống dễ dùng hơn mà không có rủi ro.”** Sai khi giá trị thiếu có ý nghĩa bảo mật, quyền truy cập, dữ liệu chưa chấm hoặc yêu cầu xác thực.

## 16. Bài tập tự luyện và gợi ý

**Bài 1.** Cho `d = {"a": 0, "b": None, "c": False}`. Hãy xác định kết quả của `"a" in d`, `d.get("b")`, `d.get("z")`, và vì sao hai lệnh `get` sau không đủ để biết khóa có tồn tại không.

*Gợi ý:* `"a" in d` là `True`; cả `d.get("b")` và `d.get("z")` đều trả `None`, nhưng `"b"` có trong dict còn `"z"` không có.

**Bài 2.** Một hàm `get_score` trả `0` nếu học viên không có bản ghi. Trong trường hợp nào thiết kế này gây nhầm lẫn với dữ liệu hợp lệ? Hãy đề xuất kiểu trả về rõ ràng.

*Gợi ý:* Học viên đã được chấm `0` không thể phân biệt với học viên thiếu khóa. Dùng `(found, value)`, union `Missing | Present(score)` hoặc ném lỗi thiếu khóa theo contract.

**Bài 3.** Trong JavaScript, giải thích kết quả:

```javascript
const m = new Map([["a", undefined], ["b", null], ["c", false]]);
console.log(m.get("a") === m.get("z"));
console.log(m.has("a"), m.has("z"));
```

*Gợi ý:* Hai lần `get` đều có thể là `undefined` nên phép so sánh đầu là `true`; `has("a")` là `true`, `has("z")` là `false`.

**Bài 4.** Trong C++, một chương trình dùng `counts[key]` chỉ để xem giá trị của khóa chưa chắc tồn tại. Điều gì có thể xảy ra với số phần tử của `unordered_map`? Nên thay bằng API nào?

*Gợi ý:* `operator[]` có thể thêm khóa mới với giá trị mặc định, khiến `size` tăng. Dùng `find` hoặc `at` tùy mong muốn khi thiếu khóa.

**Bài 5.** Cấu hình có ba trạng thái: thiếu `notification_enabled` nghĩa là kế thừa; `false` nghĩa là tắt; `true` nghĩa là bật. Vì sao `value || default` không đúng? Nếu cho phép `null` nghĩa là “xóa cấu hình” thì `value ?? default` có đủ không?

*Gợi ý:* `||` bỏ qua `false`; `??` vẫn gộp `null` với thiếu. Cần kiểm tra sự hiện diện của key và một schema định nghĩa rõ mỗi trạng thái.

**Bài 6.** Một cache lưu `None` khi nguồn dữ liệu không có bản ghi, nhưng nguồn cũng có thể trả `None` cho bản ghi tồn tại. Hãy thiết kế ba trạng thái của cache và một ví dụ lookup.

*Gợi ý:* Tách `Uncached`, `Cached(NotFound)`, `Cached(Found(value))`; `Found(None)` khác `NotFound`. Có thể dùng sự hiện diện của khóa trong cache cho trạng thái `Uncached`.

**Bài 7.** Một đồ thị dùng `adj = {"A":["B"], "B":[]}`. Vì sao thuật toán xác nhận đỉnh hợp lệ không thể chỉ dựa vào `adj.get(v, [])`?

*Gợi ý:* Cả `v="B"` và `v="C"` đều trả danh sách rỗng theo mặc định, nhưng chỉ `B` là đỉnh được khai báo trong cấu trúc này. Cần kiểm tra membership.

**Bài 8.** Viết một hàm Python `remove_if_present(mapping, key)` trả kết quả có `found` và `value`, ngay cả khi giá trị cũ bằng `None`. Nêu cách bảo vệ nếu map bị nhiều luồng sửa đồng thời.

*Gợi ý:* Dùng sentinel duy nhất với `mapping.pop(key, MISSING)`; khi `value is MISSING`, trả thiếu khóa, ngược lại trả `Present(value)`. Nếu cần thread-safe/atomic cho toàn hệ thống, dùng khóa/transaction hoặc container có hợp đồng đồng thời phù hợp.

## 17. Ghi nhớ trọng tâm

- **Thiếu khóa** là một trạng thái của **tập khóa**; **giá trị rỗng** là một trạng thái của **giá trị đã lưu**. Hai trạng thái không đồng nhất.
- Với map, cách nghĩ chính xác là `Missing` hoặc `Present(value)`; `Present(null)`, `Present(0)`, `Present(false)` đều là **khóa có mặt**.
- **Python:** dùng `key in dict`, `get(key, MISSING)` với sentinel riêng hoặc API trả kết quả có trạng thái.
- **JavaScript:** `Map.has` phân biệt `Map.get === undefined`; `Object.hasOwn` kiểm tra thuộc tính riêng; `||` và `??` là **toán tử chọn mặc định**, không phải phép thử sự hiện diện tổng quát.
- **Go:** dùng `value, ok`; **Java:** `containsKey` khi map cho phép `null`; **C++:** `find` nếu không muốn thêm phần tử; **Rust:** `Option` ngoài phân biệt khóa thiếu với `Some(value)`.
- **JSON, SQL và cache** cũng phải phân biệt “không có trường/hàng/entry” với “có nhưng rỗng”, đồng thời xác định chính sách chuẩn hóa/serialize và cập nhật.
- Trong map có hash hoặc cây, lookup vẫn giữ độ phức tạp điển hình của **cấu trúc nền**. Phép kiểm tra hiện diện không nhất thiết đòi hỏi quét toàn bộ dữ liệu.
- Nếu nhiều tác nhân cùng thao tác map, kiểm tra rồi sửa là **một vấn đề đồng thời**; cần phép atomic hoặc đồng bộ khi hợp đồng yêu cầu.

Khi thiết kế một ánh xạ, đừng hỏi ngay “giá trị bằng gì?” mà hãy hỏi trước **“khóa có được lưu không?”**. Sau đó mới diễn giải giá trị theo quy tắc nghiệp vụ. Sự phân biệt nhỏ này là nền tảng để xây bảng băm, map có thứ tự, cache, cấu hình và API đáng tin cậy mà không làm mất các giá trị rỗng nhưng hoàn toàn hợp lệ.
