# Ảnh hưởng của quy tắc bằng nhau và bộ so sánh đến khóa trùng

Một hệ thống có hai mã `"ABC"` và `"abc"`. Chúng là **hai khóa khác nhau** hay **cùng một khóa**? Câu trả lời không chỉ nằm ở cách hai chuỗi được viết, mà còn phụ thuộc **quy tắc xác định tính bằng nhau** của cấu trúc đang lưu chúng. Một hash map phân biệt chữ hoa/chữ thường có thể giữ hai mục; một tree map với bộ so sánh không phân biệt hoa/thường có thể coi chúng là **một khóa**, khiến lần chèn sau không tạo mục mới.

Tương tự, nếu khóa gồm `(mã phòng ban, mã nhân viên)` nhưng bộ so sánh chỉ xét **phòng ban**, hai nhân viên khác nhau trong cùng phòng có thể bị cấu trúc coi là **khóa trùng**. Đây là vấn đề **đúng/sai của mô hình dữ liệu**, chứ không đơn thuần là cách sắp xếp khóa.

Bài thuộc chương **Tập hợp và ánh xạ** của học phần **COMPUTER_SCIENCE_DATA_STRUCTURES**. Học phần xây dựng nền tảng cấu trúc dữ liệu qua mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị; nhấn mạnh bất biến, thao tác và độ phức tạp thời gian/bộ nhớ để lựa chọn cấu trúc phù hợp. Bài này giải thích chuyên sâu cách **equality, hash và comparator** quyết định ranh giới giữa **khóa mới** và **khóa đã tồn tại**.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **đồng nhất đối tượng**, **bằng nhau theo giá trị** và **tương đương theo bộ so sánh**.
2. Phát biểu bất biến khóa duy nhất của set/map dựa trên **quan hệ tương đương cụ thể**, không chỉ dựa trên hình thức của khóa.
3. Giải thích hợp đồng **`a == b ⇒ hash(a) == hash(b)`** và vì sao hai khóa có cùng hash vẫn có thể khác nhau.
4. Hiểu vì sao tree map thường xác định hai khóa tương đương khi `!less(a,b) && !less(b,a)`.
5. Phát hiện comparator sai vì chỉ so một trường, vi phạm tính bắc cầu hoặc phụ thuộc trạng thái thay đổi.
6. Nhận diện rủi ro khi chuẩn hóa chữ hoa/thường, Unicode, số, khóa ghép và các loại khóa có thể thay đổi.
7. Lựa chọn quy tắc khóa phù hợp, xử lý bản ghi trùng và kiểm tra những tính chất cần thiết của equality/hash/comparator.

## 2. Tính duy nhất phải được hiểu theo một quy tắc

**Map** ánh xạ một **khóa logic** tới tối đa một **giá trị** tại một thời điểm. **Set** lưu tối đa một đại diện cho mỗi phần tử logic. Từ “logic” rất quan trọng: cấu trúc cần biết **hai biểu thức khóa nào được xem là cùng một khóa**.

Xét dữ liệu:

```text
("ABC", 100)
("abc", 200)
("Abc", 300)
```

Nếu so sánh chuỗi có phân biệt chữ hoa/chữ thường, đó là **ba khóa khác nhau**. Nếu áp dụng quy tắc không phân biệt hoa/thường, cả ba có thể thuộc **cùng một nhóm tương đương**, và map thông thường chỉ lưu một mục cho nhóm đó.

### Quan hệ tương đương

Ta ký hiệu `a \sim b` khi hai khóa được xem như cùng khóa. Một **quan hệ tương đương** đúng nghĩa phải thỏa ba tính chất:

1. **Phản xạ:** `a \sim a`.
2. **Đối xứng:** nếu `a \sim b` thì `b \sim a`.
3. **Bắc cầu:** nếu `a \sim b` và `b \sim c` thì `a \sim c`.

Quan hệ này chia miền khóa thành các **lớp tương đương**. Với map không cho trùng khóa, mỗi lớp tương đương có **tối đa một mục**. Ví dụ, dưới quy tắc bỏ qua chữ hoa/thường, `{"ABC", "abc", "Abc"}` có thể là một lớp.

Việc chọn quy tắc tương đương **không phải một tiểu tiết của thư viện**. Nó xác định những bản ghi nào có thể cùng tồn tại, bản ghi nào có khả năng ghi đè bản ghi khác, và kết quả của phép tra cứu `get(key)`.

> Lưu ý: có những giá trị hoặc quy tắc so sánh đặc biệt, chẳng hạn dấu phẩy động `NaN` hoặc comparator không hợp lệ, không thỏa những giả định toán học thông thường. Khi đó không được tự áp dụng mô hình lớp tương đương mà không kiểm tra hợp đồng của ngôn ngữ và cấu trúc cụ thể.

## 3. Ba khái niệm dễ bị nhầm

| Khái niệm | Câu hỏi trả lời | Ví dụ |
|---|---|---|
| **Identity / đồng nhất** | Hai tham chiếu có chỉ cùng một đối tượng không? | `a is b` trong Python |
| **Equality / bằng nhau** | Hai đối tượng có được phép xem là cùng giá trị/khóa không? | `a == b` hoặc `equals` |
| **Ordering / thứ tự** | Khóa nào đứng trước khóa nào; hoặc hai khóa có tương đương theo comparator không? | `less(a,b)` hay `compare(a,b)` |

Hai đối tượng khác nhau trong bộ nhớ có thể bằng nhau theo giá trị. Hai giá trị khác nhau về một số trường có thể vẫn **tương đương theo bộ so sánh** nếu comparator cố ý bỏ qua các trường ấy.

Trong Python:

```python
a = "".join(["id", "-007"])
b = "id-007"

print(a == b)       # True: nội dung bằng nhau.
# Không nên dựa vào (a is b) để kiểm tra khóa trùng:
# 'is' là đồng nhất đối tượng, không phải so sánh nội dung.

mapping = {a: "giá trị đầu"}
mapping[b] = "giá trị sau"
print(len(mapping))   # 1
print(mapping[a])     # giá trị sau
```

Khóa được nhận diện qua **ngữ nghĩa so sánh** do kiểu và map quy định. Không nên dùng địa chỉ bộ nhớ của hai chuỗi để suy luận chúng có phải là hai khóa khác nhau.

## 4. Hash map: equality quyết định khóa trùng, hash chọn nơi tìm

Trong bảng băm, quá trình chèn/tra cứu khái quát thường là:

1. Tính mã băm `h(k)` của khóa `k`.
2. Chọn vùng kiểm tra trong bảng theo mã băm và chính sách xử lý va chạm.
3. So sánh `k` với các khóa ứng viên theo **quy tắc equality**.
4. Nếu tìm được khóa tương đương, xử lý như một khóa đã tồn tại.
5. Nếu chưa có khóa tương đương, thêm một mục mới.

```mermaid
flowchart TD
    A["Chèn cặp (key, value)"] --> B["Tính hash(key)"]
    B --> C["Tìm vùng ứng viên"]
    C --> D{"Có khóa bằng key?"}
    D -->|"Có"| E["Áp dụng chính sách khóa tồn tại: cập nhật/từ chối"]
    D -->|"Không"| F["Tạo mục mới"]
    E --> G["Bảo toàn tính duy nhất"]
    F --> G
```

Hợp đồng cần giữ:

\[
\boxed{a \equiv b\ \Longrightarrow\ h(a)=h(b).}
\]

Nghĩa là **hai khóa được equality xem là bằng nhau phải có hash tương thích**. Nhưng chiều ngược lại là **sai**:

\[
h(a)=h(b)\ \not\Longrightarrow\ a \equiv b.
\]

Hai khóa khác nhau có thể va chạm mã băm hoặc rơi cùng bucket. **Va chạm băm không phải khóa trùng**. Bảng băm phải dùng phép so sánh tương đương để quyết định có thể lưu hai mục hay không.

### Ví dụ: tự tạo hash rất dễ va chạm nhưng equality vẫn phân biệt

```python
class ConstantHashKey:
    def __init__(self, code):
        self.code = code

    def __hash__(self):
        return 1  # Mọi khóa đều cùng hash: cố ý minh họa va chạm.

    def __eq__(self, other):
        return (
            isinstance(other, ConstantHashKey)
            and self.code == other.code
        )


first = ConstantHashKey("A")
second = ConstantHashKey("B")
same_as_first = ConstantHashKey("A")

index = {first: 10, second: 20}
index[same_as_first] = 99

print(len(index))      # 2: "A" và "B" là hai khóa khác nhau.
print(index[first])   # 99: khóa "A" đã được cập nhật.
```

Việc cố ý trả cùng hash làm tăng va chạm và có thể khiến hiệu năng tệ; nó **không** khiến `"A"` và `"B"` trở thành cùng một khóa. Đây là ví dụ học thuật, không phải cách cài hash nên dùng trong sản phẩm.

## 5. Python: hợp đồng giữa __eq__ và __hash__

Trong Python, lớp khóa tùy chỉnh có thể định nghĩa `__eq__` để diễn đạt quy tắc bằng nhau và `__hash__` để hỗ trợ dùng đối tượng làm khóa `dict` hoặc phần tử `set`.

Một ví dụ xem mã không phân biệt chữ hoa/thường:

```python
from dataclasses import dataclass


@dataclass(frozen=True, eq=False)
class CaseInsensitiveCode:
    raw: str

    def canonical(self):
        return self.raw.casefold()

    def __eq__(self, other):
        return (
            isinstance(other, CaseInsensitiveCode)
            and self.canonical() == other.canonical()
        )

    def __hash__(self):
        # Cùng quy tắc chuẩn hóa như __eq__.
        return hash(self.canonical())


first = CaseInsensitiveCode("AbC")
second = CaseInsensitiveCode("abc")
third = CaseInsensitiveCode("XYZ")

print(first == second)      # True
print(hash(first) == hash(second))  # True

prices = {first: 100, third: 300}
prices[second] = 200

print(len(prices))          # 2
print(prices[first])       # 200
```

Ở đây, `raw` không thay đổi được qua phép gán thông thường vì `dataclass(frozen=True)`, giúp tránh việc sửa trường dùng để so sánh sau khi khóa đã được chèn. Cả `__eq__` và `__hash__` đều dùng cùng một dạng chuẩn `casefold()`.

**Cảnh báo:** chỉ viết `__eq__` mà không cài hợp đồng hash thích hợp không khiến kiểu tự động trở thành khóa hợp lệ. Trong nhiều trường hợp Python đặt `__hash__ = None` cho lớp tự định nghĩa equality, khiến các đối tượng không hashable. Không nên khôi phục hash dựa trên identity nếu equality lại dựa trên nội dung.

### Sai lầm: equality theo nội dung, hash theo thuộc tính khác

```python
class BrokenKey:
    def __init__(self, text):
        self.text = text

    def __eq__(self, other):
        return (
            isinstance(other, BrokenKey)
            and self.text.casefold() == other.text.casefold()
        )

    def __hash__(self):
        return hash(self.text)  # SAI: chưa casefold.


a = BrokenKey("ABC")
b = BrokenKey("abc")
print(a == b)  # True, nhưng hash(a) và hash(b) không được bảo đảm bằng nhau.
```

Điểm sai là **vi phạm hợp đồng**, bất kể trong một lần chạy cụ thể hai giá trị hash có vô tình bằng nhau hay không. Khi dùng lớp này làm khóa, bảng băm có thể tra cứu không nhất quán và lưu những mục đáng lẽ phải trùng. Cần sửa `__hash__` để tính từ cùng dạng chuẩn đã dùng trong `__eq__`.

## 6. Tree map: comparator tạo ra tính tương đương của khóa

Một **map theo thứ tự (ordered map)** thường được cài bằng cây tìm kiếm cân bằng. Nó phải biết **khóa nào đứng trước khóa nào**, nên sử dụng một **bộ so sánh (comparator)**.

Trong ngữ nghĩa của `std::map` C++, bộ so sánh `comp(a,b)` trả `true` khi `a` được xem là đứng trước `b`. Hai khóa được xem là **tương đương theo comparator** khi:

\[
\boxed{a \sim_{\text{comp}} b
\iff
\neg comp(a,b)\ \land\ \neg comp(b,a).}
\]

Điều này **không nhất thiết trùng với `a == b`** của kiểu khóa.

Ví dụ bộ so sánh chỉ xét độ dài chuỗi:

```text
key A = "cat"   (độ dài 3)
key B = "dog"   (độ dài 3)

comp(A, B) = (3 < 3) = false
comp(B, A) = (3 < 3) = false

⇒ A và B tương đương theo comparator độ dài.
```

Nếu dùng comparator này làm quy tắc nhận diện khóa của một map thông thường, `"cat"` và `"dog"` có thể bị coi là **khóa trùng**, dù nội dung hai chuỗi rõ ràng khác nhau.

**Comparator của một map không chỉ quyết định cách in ra thứ tự các khóa.** Nó còn tác động đến việc **chèn được khóa mới hay không**. Muốn sắp xếp theo một trường nhưng vẫn phân biệt đầy đủ bản ghi, phải thêm các tiêu chí so sánh tiếp theo để phân biệt khóa theo yêu cầu nghiệp vụ.

## 7. C++: một comparator bỏ sót ID làm gộp nhầm khóa

Giả sử khóa gồm `(phòng ban, mã nhân viên)`. Nếu comparator chỉ xét phòng ban, tất cả nhân viên của cùng phòng là tương đương.

```cpp
#include <iostream>
#include <map>
#include <string>

struct EmployeeKey {
    std::string department;
    int employee_id;
};

struct CompareDepartmentOnly {
    bool operator()(const EmployeeKey& a,
                    const EmployeeKey& b) const {
        return a.department < b.department;
    }
};

int main() {
    std::map<EmployeeKey, std::string, CompareDepartmentOnly> names;
    names[{"ENG", 101}] = "An";
    names[{"ENG", 102}] = "Binh";

    std::cout << names.size() << '\n';           // 1, không phải 2.
    std::cout << names.begin()->second << '\n'; // Binh.
}
```

**Diễn giải chính xác:** phép gán thứ hai tìm thấy một khóa **tương đương theo comparator** nên cập nhật **giá trị** của mục đã tồn tại. Nó không nhất thiết thay đối tượng khóa đang lưu bằng khóa `{"ENG", 102}`; khi cần biết khóa cụ thể nào được giữ, phải xem hợp đồng API về insert/assignment. `std::map::operator[]` dùng đối tượng khóa đã tồn tại khi tìm được mục tương đương.

Để phân biệt hai nhân viên, comparator phải xét cả `employee_id` khi `department` bằng nhau:

```cpp
struct CompareDepartmentAndId {
    bool operator()(const EmployeeKey& a,
                    const EmployeeKey& b) const {
        if (a.department != b.department) {
            return a.department < b.department;
        }
        return a.employee_id < b.employee_id;
    }
};

// Với comparator này, hai khóa {"ENG",101} và {"ENG",102}
// không tương đương, nên có thể tồn tại đồng thời trong std::map.
```

Lựa chọn tiêu chí cuối cùng phụ thuộc **định danh nghiệp vụ thực sự**. Nếu mỗi `employee_id` đã duy nhất toàn hệ thống, dùng riêng ID làm khóa có thể đơn giản hơn. Nếu ID chỉ duy nhất trong một phòng ban, dùng khóa ghép là phù hợp.

## 8. Comparator cần là một quan hệ thứ tự nghiêm ngặt hợp lệ

Không phải mọi hàm trả `true/false` đều là comparator đúng cho một cấu trúc tìm kiếm theo thứ tự. Một comparator kiểu `less(a,b)` thường phải đáp ứng **strict weak ordering (thứ tự yếu nghiêm ngặt)**.

Các tính chất đáng chú ý:

1. **Phi phản xạ (irreflexive):** `less(a,a) = false`.
2. **Bắc cầu cho quan hệ nhỏ hơn:** nếu `less(a,b)` và `less(b,c)` thì `less(a,c)`.
3. **Tính bắc cầu của quan hệ tương đương** do `!less(a,b) && !less(b,a)` sinh ra.

Những tính chất này cho phép cấu trúc cây tổ chức các khóa thành những lớp tương đương có thứ tự một cách nhất quán.

### Ví dụ sai: dùng <= thay cho <

```cpp
struct BadCompare {
    bool operator()(int a, int b) const {
        return a <= b;  // SAI với comparator kiểu strict weak ordering.
    }
};
```

Vì `a <= a` là `true`, tính **phi phản xạ** bị phá. Dùng comparator vi phạm hợp đồng của `std::map`/`std::set` là không hợp lệ; kết quả các phép chèn, tìm và cấu trúc cây không còn được bảo đảm theo đặc tả.

### Ví dụ sai: quan hệ vòng không có tính bắc cầu

Giả sử một comparator cho rằng `A < B`, `B < C` nhưng lại `C < A`. Quan hệ này không thể sắp xếp mọi phần tử trên một trục thứ tự thống nhất. Một cây tìm kiếm dựa vào kết quả so sánh sẽ không có quy tắc điều hướng trái/phải đáng tin cậy.

### Những lỗi so sánh khác

- **So bằng hiệu số nguyên:** `return a.id - b.id` trong môi trường số nguyên có thể bị **tràn** hoặc không phù hợp với kiểu giá trị; nên dùng phép so sánh quan hệ hoặc hàm so sánh chuyên dụng.
- **Phụ thuộc thời gian/ngữ cảnh thay đổi:** cùng hai khóa mà comparator trả kết quả khác theo thời gian có thể làm sai bất biến của cấu trúc.
- **Comparator chỉ xét trường hiển thị:** vô tình coi các ID khác nhau là cùng khóa nếu tên/nhóm hiển thị trùng nhau.
- **So sánh các giá trị không có thứ tự toàn phần** (chẳng hạn số dấu phẩy động có `NaN`) bằng phép `<` trực tiếp, mà không thiết kế rõ cách xử lý trường hợp không so sánh được.

## 9. Java: HashMap và TreeMap có thể cho số khóa khác nhau

Trong Java, `HashMap` xác định khóa dựa trên hợp đồng `equals`/`hashCode`; `TreeMap` sử dụng **natural ordering** hoặc `Comparator` được cung cấp.

Ví dụ:

```java
import java.util.HashMap;
import java.util.Map;
import java.util.TreeMap;

public class Demo {
    public static void main(String[] args) {
        Map<String, Integer> hashMap = new HashMap<>();
        hashMap.put("ABC", 10);
        hashMap.put("abc", 20);

        Map<String, Integer> treeMap =
            new TreeMap<>(String.CASE_INSENSITIVE_ORDER);
        treeMap.put("ABC", 10);
        treeMap.put("abc", 20);

        System.out.println(hashMap.size()); // 2
        System.out.println(treeMap.size()); // 1
        System.out.println(treeMap.get("AbC")); // 20
    }
}
```

Không có mâu thuẫn: **hai map dùng hai quan hệ nhận diện khóa khác nhau**. Một string map hash theo `String.equals` phân biệt chữ hoa/thường; tree map ở ví dụ được yêu cầu so sánh không phân biệt chữ hoa/thường.

Nếu `Comparator` của `TreeMap` **không nhất quán với `equals`**, map vẫn có thể thực hiện thao tác theo comparator của nó, nhưng các đặc tính liên quan tới **hợp đồng Map tổng quát** khi so với các cấu trúc dùng equality thông thường cần được cân nhắc cẩn thận. Trong API công khai, hãy ghi rõ quan hệ tương đương dùng để nhận diện khóa.

## 10. So sánh theo khóa thực hay so sánh để trình bày?

Một nhầm lẫn rất thường gặp là dùng cùng một tiêu chí cho **thứ tự hiển thị** và **danh tính khóa**.

Ví dụ, ta muốn **hiển thị sản phẩm theo giá tăng dần** nhưng **định danh sản phẩm bằng mã `product_id`**. Nếu dùng **giá** làm comparator duy nhất của một ordered map, hai sản phẩm có cùng giá có thể bị xem là cùng khóa. Đó là một thiết kế sai nếu mã sản phẩm mới là định danh.

Hai giải pháp rõ ràng:

1. **Map theo ID:** lưu `product_id → Product`, rồi khi hiển thị thì lấy các giá trị và **sort** theo `(price, product_id)`. Thứ tự hiển thị độc lập với equality của khóa.
2. **Ordered index theo cặp:** nếu cần truy vấn thường xuyên theo giá, xây chỉ mục với khóa `(price, product_id)` để nhiều sản phẩm cùng giá vẫn tồn tại.

```python
products_by_id = {
    "P01": {"price": 100, "name": "Bút"},
    "P02": {"price": 100, "name": "Thước"},
    "P03": {"price": 80, "name": "Tẩy"},
}

# Dữ liệu nguồn vẫn được định danh bằng ID.
ordered = sorted(
    products_by_id.items(),
    key=lambda pair: (pair[1]["price"], pair[0]),
)

print([product_id for product_id, _ in ordered])
# ['P03', 'P01', 'P02']
```

**Sort key** có thể cố ý bỏ qua trường định danh nếu chỉ dùng để sắp một dãy: hai phần tử cùng giá vẫn có thể cùng tồn tại trong danh sách đã sắp. Ngược lại, **comparator của map/set theo thứ tự** tham gia quyết định khóa trùng, nên bỏ qua ID có thể khiến phần tử mới không được thêm.

## 11. Chuẩn hóa chuỗi: mỗi lựa chọn tạo ra một tập khóa khác nhau

Các chuỗi người dùng nhập có thể khác nhau về:

- Chữ hoa/chữ thường: `"AbC"` và `"abc"`.
- Khoảng trắng ở đầu/cuối: `"  ABC  "` và `"ABC"`.
- Biểu diễn Unicode: `"é"` dạng code point dựng sẵn và `"e"` + dấu sắc tổ hợp.
- Những ký tự **trông giống** nhưng là ký tự Unicode khác nhau.

Muốn coi hai chuỗi là một khóa, phải định nghĩa **hàm chuẩn hóa khóa** `c(k)` rồi so sánh dạng chuẩn:

\[
\boxed{a \sim b \iff c(a)=c(b).}
\]

Ví dụ Python với Unicode:

```python
import unicodedata


def canonical_key(text: str) -> str:
    # Quy tắc minh họa: chuẩn hóa Unicode NFC và không phân biệt chữ hoa.
    normalized = unicodedata.normalize("NFC", text)
    folded = normalized.casefold()
    return unicodedata.normalize("NFC", folded)


print(canonical_key("Straße"))     # strasse
print(canonical_key("STRASSE"))    # strasse

composed = "\u00e9"       # é, một code point.
decomposed = "e\u0301"    # e + dấu sắc tổ hợp.
print(composed == decomposed)  # False
print(canonical_key(composed) == canonical_key(decomposed))  # True

index = {}
index[canonical_key("Straße")] = "dữ liệu A"
index[canonical_key("STRASSE")] = "dữ liệu B"
print(len(index))   # 1
```

**Đây chỉ là một chính sách minh họa**, không phải công thức đúng cho mọi mã định danh. `casefold` có thể gộp những chuỗi mà ứng dụng muốn phân biệt. `NFC` không tự giải quyết mọi ký tự dễ nhầm bằng mắt, và quy tắc theo locale hoặc yêu cầu pháp lý/nghiệp vụ có thể khác. Khi xử lý tài khoản, mã giao dịch hoặc dữ liệu nhạy cảm, cần thống nhất **chính sách nhận diện** trước khi áp dụng để tránh khóa được gộp sai hoặc không gộp như mong đợi.

### Một bất biến hữu ích cho hàm chuẩn hóa

Hàm chuẩn hóa nên **ổn định và xác định**: cùng một đầu vào, cùng phiên bản/quy tắc phải cho cùng đầu ra. Lý tưởng có tính **lũy đẳng**:

\[
c(c(k))=c(k).
\]

Nhờ đó, chuẩn hóa nhiều lần không tiếp tục thay đổi khóa. Cần kiểm tra điều này khi tự thiết kế pipeline chuẩn hóa nhiều bước, nhất là khi có chuyển đổi Unicode hoặc quy tắc nghiệp vụ phức tạp.

## 12. Khóa số và các ngoại lệ dễ gây ngạc nhiên

### Python: True và 1 là các khóa tương đương

```python
data = {True: "boolean"}
data[1] = "integer"

print(True == 1)       # True
print(hash(True) == hash(1))  # True
print(len(data))       # 1
print(data[True])      # integer
```

Nếu ứng dụng coi boolean và ID số nguyên là hai miền khóa khác nhau, hãy biểu diễn **kiểu khóa** như một thành phần của khóa ghép:

```python
typed = {("bool", True): "boolean", ("int", 1): "integer"}
print(len(typed))  # 2
```

### Số dấu phẩy động: NaN và -0.0

Các phép toán với số dấu phẩy động có giá trị đặc biệt:

- Trong nhiều ngôn ngữ, `NaN == NaN` là **false**, nên không thỏa trực giác `a == a`.
- `0.0 == -0.0` thường là **true** theo so sánh số học, dù mẫu bit biểu diễn có thể khác.
- Kết quả khi dùng `NaN` làm khóa khác nhau tùy **ngôn ngữ và cấu trúc**; không nên tự suy từ phép `==` sang mọi cơ chế nhận diện khóa.

Ví dụ JavaScript `Map` dùng quy tắc **SameValueZero**, trong đó các giá trị `NaN` được xem như cùng khóa và `+0`/`-0` cũng là cùng khóa; hai đối tượng `{}` tạo riêng vẫn là hai khóa khác nhau vì so theo identity:

```javascript
const m = new Map();
m.set(NaN, "first");
m.set(NaN, "second");
m.set(+0, "plus");
m.set(-0, "minus");
m.set({}, "object A");
m.set({}, "object B");

console.log(m.size); // 4
console.log(m.get(NaN)); // "second"
console.log(m.get(0));   // "minus"
```

Vì vậy, khi dữ liệu có `NaN`, số đặc biệt hoặc nhiều kiểu số, **chọn quy tắc và API cụ thể** trước khi thiết kế khóa. Với một ordered map yêu cầu strict weak ordering, không nên thản nhiên dùng so sánh `<` trên toàn bộ miền float có `NaN` mà thiếu chính sách xử lý rõ ràng.

## 13. Khóa ghép: phải so đủ thành phần xác định danh tính

Giả sử mã nhân viên `"007"` chỉ duy nhất **trong từng chi nhánh**. Hai bản ghi:

```text
("HN", "007")  → Nhân viên A
("HCM", "007") → Nhân viên B
```

Nếu map chỉ dùng `employee_id` làm khóa, chúng bị gộp. Nếu một ordered map dùng comparator chỉ so `employee_id` mà bỏ qua chi nhánh, chúng cũng bị coi là tương đương. Khóa đúng có thể là tuple `(branch, employee_id)`.

```python
employees = {
    ("HN", "007"): "Nhân viên A",
    ("HCM", "007"): "Nhân viên B",
}
print(len(employees))  # 2
```

**Lưu ý về các thành phần khóa:**

1. Nếu mã `"007"` và `"7"` là khác nhau, không nên ép cả hai thành số nguyên.
2. Nếu chi nhánh không phân biệt hoa/thường, chuẩn hóa **chỉ thành phần chi nhánh** theo quy tắc đã chọn.
3. Nếu dùng comparator, phải so đủ thành phần quyết định tính duy nhất, ví dụ trước hết theo `branch`, sau đó `employee_id`.
4. Nếu cần đổi một thành phần khóa, thao tác an toàn thường là **xóa khóa cũ và chèn khóa mới**, sau khi kiểm tra khóa mới chưa gây xung đột.

Đặc biệt, **khóa được dùng để sắp xếp** có thể khác **khóa định danh bản ghi**. Có thể lưu map chính theo `(branch,id)` và xây chỉ mục phụ theo tên/điểm/độ ưu tiên để đáp ứng các truy vấn khác nhau.

## 14. Thay đổi khóa sau khi chèn có thể làm hỏng cấu trúc

Một hash map xác định vị trí ứng viên bằng hash của khóa; một tree map xác định vị trí trong cây bằng comparator. Nếu **thuộc tính tham gia equality/hash hoặc ordering của khóa thay đổi sau khi chèn**, cấu trúc có thể không còn tìm được mục theo cách cũ.

Ví dụ không nên làm:

```python
class MutableEmployee:
    def __init__(self, employee_id):
        self.employee_id = employee_id

    def __hash__(self):
        return hash(self.employee_id)

    def __eq__(self, other):
        return (
            isinstance(other, MutableEmployee)
            and self.employee_id == other.employee_id
        )


employee = MutableEmployee("E001")
records = {employee: "An"}

employee.employee_id = "E002"  # Đã đổi hash/equality của khóa.
# Không dựa vào kết quả tra cứu sau thay đổi này.
```

Tương tự, với ordered map, nếu một đối tượng khóa được sửa theo cách làm đổi thứ tự của nó mà không thông qua thao tác cập nhật cấu trúc, bất biến tìm kiếm có thể bị phá.

**Cách làm an toàn:** dùng khóa bất biến như `str`, `int`, tuple của các thành phần bất biến, hoặc một kiểu giá trị khóa bất biến. Dữ liệu nghiệp vụ thay đổi nên nằm ở **value**. Khi danh tính khóa thực sự thay đổi, thực hiện xóa/reinsert theo API hợp lệ.

### Trường không tham gia định danh có thể thay đổi

Không phải mọi thay đổi thuộc tính đều cấm. Ví dụ, đối tượng nhân viên có `employee_id` là khóa bất biến nhưng `display_name` là thuộc tính có thể cập nhật: đổi `display_name` không làm thay đổi `hash/equality` của `employee_id`. Phải phân định rõ **định danh** với **trạng thái**.

## 15. Giá trị của khóa gốc sau khi chèn một khóa tương đương

Không phải mọi API đều thay cả **key object** lẫn **value** khi gặp khóa tương đương.

Ví dụ trong Python:

```python
d = {"ABC": 1}
d["ABC"] = 2
print(d)  # {'ABC': 2}
```

Trường hợp này dễ hiểu vì biểu thức khóa hiển thị giống nhau. Nhưng với comparator không phân biệt chữ hoa/thường, hai đối tượng `"ABC"` và `"abc"` có thể được nhận là cùng khóa; thao tác gán thường chỉ **cập nhật giá trị** ở mục hiện có, không bảo đảm đổi dạng trình bày của khóa đã lưu.

Điều này rất quan trọng khi ứng dụng lưu:

- **Khóa chuẩn để tra cứu:** ví dụ `"abc"`.
- **Chuỗi gốc người dùng nhập:** ví dụ `"AbC"`.

Một thiết kế rõ ràng là **chuẩn hóa khóa tại ranh giới API**, đồng thời lưu chuỗi gốc như một trường **value** nếu cần hiển thị hoặc kiểm toán. Không nên dựa vào chi tiết “lần chèn nào giữ đại diện khóa nào” nếu hợp đồng thư viện không cam kết điều đó.

## 16. Các chính sách khi phát hiện khóa tương đương

Ngay cả sau khi đã chọn đúng quan hệ tương đương, hệ thống vẫn phải quyết định **làm gì khi gặp khóa đã có**:

| Chính sách | Hành vi | Khi phù hợp |
|---|---|---|
| **Overwrite / upsert** | Cập nhật value của mục đang có | Cập nhật cấu hình, cache, giá trị mới nhất |
| **Insert only / reject** | Từ chối bản ghi mới khi khóa tương đương đã tồn tại | Mã định danh phải duy nhất, tránh mất dữ liệu |
| **Keep first** | Giữ bản ghi đầu và bỏ qua bản ghi sau | Dữ liệu có quy tắc ưu tiên rõ ràng |
| **Aggregate** | Gộp các bản ghi vào một giá trị tập hợp/đếm | Nhóm theo mã, đếm tần suất |
| **Multimap** | Cho phép nhiều cặp thuộc cùng một nhóm khóa | Một khóa có nhiều giá trị độc lập |

Khi áp dụng **canonicalization**, phải kiểm tra trùng **sau khi chuẩn hóa**:

```python
def build_unique_index(records, normalize):
    result = {}

    for row_no, record in enumerate(records, start=1):
        raw_key = record["id"]
        key = normalize(raw_key)
        if key in result:
            raise ValueError(
                f"Khóa trùng sau chuẩn hóa ở dòng {row_no}: {raw_key!r}"
            )
        result[key] = record

    return result


records = [
    {"id": "AbC", "value": 10},
    {"id": "abc", "value": 20},
]

# build_unique_index(records, str.casefold)
# ValueError: Khóa trùng sau chuẩn hóa ở dòng 2: 'abc'
```

Trong hệ thống nhiều luồng hoặc cơ sở dữ liệu, phép **kiểm tra rồi chèn** gồm hai bước có thể chịu **race condition**. Nếu tính duy nhất là ràng buộc bắt buộc, cần **chèn nguyên tử** hoặc **ràng buộc unique ở nơi lưu trữ** theo cùng quy tắc so sánh/chuẩn hóa. Một kiểm tra ở tầng ứng dụng không thay thế được bảo đảm đồng thời của tầng lưu trữ.

## 17. Equality và comparator ảnh hưởng đến độ phức tạp ra sao?

Tính duy nhất không chỉ quyết định tính đúng đắn: **chi phí của phép so sánh** còn ảnh hưởng đến thời gian thao tác.

Giả sử map chứa `n` khóa, mỗi khóa là chuỗi dài tối đa `L` ký tự:

| Biểu diễn | Số phép hash/so sánh thường gặp | Chi phí khi xử lý khóa dài |
|---|---|---|
| Hash map | Kỳ vọng một số hữu hạn thao tác băm và kiểm tra ứng viên nếu tải/hàm băm phù hợp | Tính hash của chuỗi thường là `O(L)`; so sánh khi cần có thể `O(L)` |
| Cây tìm kiếm cân bằng | `O(\log n)` lần gọi comparator | Nếu mỗi comparator đọc `O(L)` ký tự, tổng có thể `O(L\log n)` |
| Mảng khóa chưa sắp xếp | Đến `n` lần kiểm tra bằng nhau | Có thể `O(nL)` với khóa dài |

Những cận trên này dựa trên mô hình xử lý chuỗi không có cache đặc biệt và mỗi phép so sánh có thể phải đọc gần toàn bộ khóa. Với khóa là số nguyên cố định hoặc ID đã chuẩn hóa có kích thước bị chặn, thường tính mỗi phép so sánh là `O(1)`.

**Chuẩn hóa khóa cũng có chi phí.** Nếu mỗi lần `get` phải `casefold`/chuẩn hóa toàn bộ chuỗi, đó có thể là thêm `O(L)` trước thao tác tra cứu. Có thể chuẩn hóa ở biên nhập, lưu dạng chuẩn bất biến và tái sử dụng nó, nhưng cần cân bằng bộ nhớ, cách quản lý phiên bản quy tắc và tính nhất quán.

**Hash collision khác với comparator equivalence:** va chạm băm có thể làm tăng số lần kiểm tra ứng viên, nhưng không được phép làm mất các khóa khác nhau. Comparator cố ý xem hai khóa là tương đương **trực tiếp ảnh hưởng số mục được phép tồn tại**.

## 18. Các trường hợp đặc biệt cần ghi rõ trong đặc tả

### Mã người dùng và quy tắc case-insensitive

Một hệ thống có thể yêu cầu tên người dùng không phân biệt chữ hoa/thường. Khi đó `"Alice"` và `"alice"` phải được nhận là cùng một định danh, nhưng tên hiển thị có thể giữ nguyên chữ hoa ban đầu. Nên lưu **khóa chuẩn** riêng với **tên hiển thị**.

### Email và địa chỉ mạng

Không nên tự cho rằng **mọi thành phần email** hay mọi định danh trên mạng đều có quy tắc case-insensitive giống nhau. Các thành phần địa chỉ có thể có quy tắc đặc thù; ứng dụng phải chọn chính sách được chấp nhận và nhất quán với bên cung cấp dịch vụ. Chuẩn hóa quá mức có thể gộp sai hai định danh.

### Cơ sở dữ liệu và collation

Trong cơ sở dữ liệu quan hệ, tính duy nhất của chỉ mục/constraint trên chuỗi có thể chịu ảnh hưởng của **collation**, cách so sánh chữ hoa/thường, dấu và chuẩn hóa. Nếu ứng dụng dùng một quy tắc nhưng database dùng quy tắc khác, dữ liệu có thể:

- Được ứng dụng xem là khác nhau nhưng database từ chối vì trùng unique.
- Được ứng dụng xem là giống nhau nhưng database vẫn lưu hai bản ghi.

Vì vậy cần kiểm tra **định nghĩa cụ thể của collation và chỉ mục unique**, không suy đoán từ kiểu cột `VARCHAR` hay từ hành vi một ngôn ngữ lập trình.

### Đồng bộ nhiều chỉ mục

Một hệ thống có thể có map chính theo ID và chỉ mục phụ theo tên chuẩn hóa. Khi tên thay đổi, phải cập nhật chỉ mục phụ mà không làm sai định danh chính. Nếu chỉ mục phụ là **một–nhiều**, map từ tên chuẩn sang `set[ID]` thường phù hợp hơn map chỉ giữ một ID.

## 19. Cách kiểm thử quy tắc khóa

Với một tập giá trị khóa đại diện, có thể kiểm tra những tính chất sau.

### Đối với equality và hash

1. Với mọi khóa hợp lệ thông thường `a`, kiểm tra `a == a` theo ngữ nghĩa đã chọn.
2. Nếu `a == b`, kiểm tra `b == a`.
3. Nếu `a == b` và `b == c`, kiểm tra `a == c`.
4. Nếu `a == b`, kiểm tra `hash(a) == hash(b)`.
5. Kiểm tra khóa không đổi hash/equality khi đang tồn tại trong map.

Mẫu kiểm tra bằng Python:

```python
def check_hash_contract(keys):
    for a in keys:
        assert a == a
        for b in keys:
            assert (a == b) == (b == a)
            if a == b:
                assert hash(a) == hash(b)
            for c in keys:
                if a == b and b == c:
                    assert a == c


keys = [
    CaseInsensitiveCode("ABC"),
    CaseInsensitiveCode("abc"),
    CaseInsensitiveCode("XYZ"),
]
check_hash_contract(keys)
```

Đoạn này giả định đang dùng lớp `CaseInsensitiveCode` ở mục 5 và **các khóa thuộc miền giá trị mà equality được kỳ vọng là quan hệ tương đương**. Một tập mẫu hữu hạn không phải chứng minh mọi giá trị đều hợp lệ; khi triển khai thật có thể kết hợp kiểm thử sinh dữ liệu (property-based testing).

### Đối với comparator strict weak ordering

Với comparator `less`, kiểm tra:

- `less(a,a)` là `false`.
- Không thể đồng thời có `less(a,b)` và `less(b,a)`.
- Nếu `less(a,b)` và `less(b,c)` thì `less(a,c)`.
- Quan hệ `equiv(a,b) = !less(a,b) && !less(b,a)` phải bắc cầu.

```python
def check_ordering(keys, less):
    def equivalent(a, b):
        return not less(a, b) and not less(b, a)

    for a in keys:
        assert not less(a, a)
        for b in keys:
            assert not (less(a, b) and less(b, a))
            for c in keys:
                if less(a, b) and less(b, c):
                    assert less(a, c)
                if equivalent(a, b) and equivalent(b, c):
                    assert equivalent(a, c)


check_ordering(
    [("ENG", 1), ("ENG", 2), ("HR", 1)],
    lambda a, b: a < b,  # Thứ tự từ điển của tuple.
)
```

Hàm test không chứng minh comparator đúng trên toàn miền, nhưng giúp phát hiện một số lỗi phổ biến khi dùng tập khóa sát với nghiệp vụ, nhất là trường hợp giá trị bằng nhau, khóa ghép và các giá trị biên.

## 20. Những ngộ nhận và lỗi thường gặp

| Ngộ nhận/lỗi | Vì sao sai? | Hướng xử lý |
|---|---|---|
| “Khóa khác đối tượng thì chắc chắn khác nhau” | Equality có thể bằng nhau dù identity khác | Dựa vào quan hệ nhận diện khóa của container |
| “Hash bằng nhau nghĩa là khóa trùng” | Va chạm hash là hiện tượng bình thường | Sau hash phải áp dụng equality |
| “Chỉ cần `__eq__` đúng, `__hash__` thế nào cũng được” | Hai khóa bằng nhau phải có hash tương thích | Định nghĩa hash theo cùng thông tin chuẩn hóa |
| “Comparator chỉ ảnh hưởng thứ tự in” | Trong ordered map, comparator còn quyết định equivalence | So đủ các trường định danh |
| “Dùng `a <= b` là comparator hợp lệ cho `std::map`” | `less(a,a)` thành true, vi phạm strict weak ordering | Dùng quan hệ nhỏ hơn nghiêm ngặt |
| “Nếu giá hai sản phẩm bằng nhau thì có thể dùng giá làm khóa duy nhất” | Nhiều sản phẩm có cùng giá | Dùng ID, hoặc khóa ghép `(price,id)` cho chỉ mục |
| “Cứ lower/casefold là an toàn cho mọi ID” | Có miền dữ liệu phân biệt hoa/thường | Đặc tả chính sách theo nghiệp vụ |
| “Hai chuỗi nhìn giống nhau chắc chắn so bằng nhau” | Unicode và ký tự dễ nhầm có thể khác | Chọn chuẩn hóa và kiểm thử rõ |
| “Có thể sửa trường dùng để hash sau khi chèn” | Mất tính nhất quán tra cứu | Khóa bất biến; thay bằng xóa/chèn |
| “Gặp khóa trùng thì luôn nên ghi đè” | Có thể mất bản ghi cần giữ | Chọn upsert/insert-only/aggregate rõ ràng |
| “Map và database luôn nhận diện khóa theo một quy tắc” | Collation/comparator có thể khác | Đồng bộ hợp đồng các lớp |
| “Một comparator đúng trên ba ví dụ là đủ” | Lỗi bắc cầu có thể xuất hiện với bộ khóa khác | Kiểm tra tính chất trên nhiều dữ liệu, đặc biệt trường hợp biên |

## 21. Bài tập vận dụng

**Bài 1 — Case-sensitive so với case-insensitive.** Chèn lần lượt `("ABC",1)`, `("abc",2)`, `("AbC",3)` vào hai map: map A phân biệt hoa/thường, map B coi mọi chữ hoa/thường tương đương. Mỗi map có bao nhiêu khóa?

**Gợi ý:** A có **3 khóa**; B có **1 khóa**. Nếu dùng chính sách upsert, giá trị cuối của nhóm khóa trong B là `3`.

**Bài 2 — Va chạm băm.** Hai khóa `k1` và `k2` có `hash(k1) == hash(k2)` nhưng `k1 != k2`. Có thể lưu cả hai trong hash map không?

**Gợi ý:** Có, nếu cấu trúc xử lý va chạm đúng và equality phân biệt chúng. Trùng mã hash không phải trùng khóa.

**Bài 3 — Comparator chỉ xét một trường.** Khóa `("ENG",101)` và `("ENG",102)` được đưa vào tree map với comparator chỉ so `department`. Kết quả có mấy mục? Cần sửa comparator ra sao?

**Gợi ý:** Hai khóa tương đương, map chỉ có **1 mục**. So tiếp `employee_id` khi phòng ban bằng nhau để phân biệt đầy đủ.

**Bài 4 — Comparator sai.** Vì sao `less(a,b) = (a <= b)` vi phạm hợp đồng của một ordered map yêu cầu strict weak ordering?

**Gợi ý:** `less(a,a)` bằng `true`, vi phạm tính phi phản xạ.

**Bài 5 — Hợp đồng hash/equality.** Một lớp so sánh chuỗi bằng `casefold()` nhưng tính hash từ chuỗi gốc. Vấn đề là gì?

**Gợi ý:** Hai chuỗi bằng nhau theo equality có thể có hash khác nhau, vi phạm hợp đồng. Hash cũng phải tính từ dạng chuẩn tương ứng.

**Bài 6 — Unicode.** Hai chuỗi `"\u00e9"` và `"e\u0301"` có thể hiển thị giống nhau. Vì sao map so chuỗi trực tiếp có thể giữ hai khóa? Muốn gộp, có thể áp dụng quy tắc nào?

**Gợi ý:** Chúng có dãy code point khác nhau. Có thể áp dụng chuẩn hóa Unicode NFC trước khi so sánh nếu đúng chính sách của ứng dụng.

**Bài 7 — Khóa số.** Vì sao `{True: "a", 1: "b"}` trong Python có một khóa? Muốn phân biệt boolean với số nguyên, cần thay đổi thiết kế gì?

**Gợi ý:** `True == 1` và hash tương thích. Dùng khóa có tag loại, như `("bool",True)` và `("int",1)`.

**Bài 8 — Sắp xếp và nhận diện khóa.** Một ứng dụng lưu sản phẩm theo ID nhưng hiển thị theo giá. Vì sao không nên dùng comparator chỉ xét giá làm tiêu chí nhận diện khóa của map?

**Gợi ý:** Hai sản phẩm khác ID có thể cùng giá và bị xem là khóa trùng. Giữ map chính theo ID; khi cần, sắp xếp danh sách kết quả theo giá hoặc xây chỉ mục ghép `(price,id)`.

**Bài 9 — Dữ liệu nhập trùng sau chuẩn hóa.** Nguồn có hai mã `" Alice "` và `"alice"`. Hệ thống quy định bỏ khoảng trắng ở đầu/cuối và không phân biệt hoa/thường. Khi import, có nên chèn hai bản ghi không?

**Gợi ý:** Không, vì chúng cùng khóa theo chính sách chuẩn hóa. Cần xử lý rõ: báo trùng, gộp hoặc dùng một bản ghi theo quy tắc được duyệt.

**Bài 10 — Kiểm tra tính bắc cầu.** Nếu comparator cho `A < B`, `B < C` nhưng `C < A`, tại sao nó không thích hợp để xây cây tìm kiếm?

**Gợi ý:** Quan hệ nhỏ hơn không bắc cầu và tạo vòng thứ tự, nên cây không duy trì được quy tắc tra cứu nhất quán.

## 22. Checklist khi thiết kế quy tắc khóa

Trước khi đưa kiểu khóa hoặc bộ so sánh vào set/map, tự hỏi:

1. **Định danh thực sự là gì?** Chỉ mã, khóa ghép hay một nhóm trường?
2. **Bằng nhau theo quy tắc nào?** Phân biệt hoa/thường, dấu, kiểu số và Unicode ra sao?
3. **Hash có tương thích?** Nếu hai khóa được equality xem là bằng nhau, chúng luôn có hash bằng nhau không?
4. **Comparator có hợp lệ?** Có phi phản xạ, bắc cầu và tạo được quan hệ tương đương bắc cầu không?
5. **Comparator có so đủ ID?** Có vô tình gộp hai bản ghi chỉ vì cùng tên, cùng giá hoặc cùng nhóm?
6. **Khóa có bất biến?** Các trường tham gia equality/hash/ordering có thể bị sửa khi đang ở trong container không?
7. **Kết quả insert trùng khóa là gì?** Ghi đè, giữ cũ, báo lỗi hay gộp nhiều giá trị?
8. **Có lưu dạng gốc để hiển thị không?** Khi chuẩn hóa, có cần giữ nguyên văn đầu vào?
9. **Các lớp hệ thống có cùng quy tắc không?** Ứng dụng, cache và cơ sở dữ liệu có tương thích với nhau?
10. **Đã thử dữ liệu biên?** Trùng ID khác chữ hoa, khóa ghép, `True`/`1`, Unicode tổ hợp, `NaN` và comparator không nhất quán?
11. **Chi phí so sánh bao nhiêu?** Với khóa dài, chuẩn hóa/băm/so sánh có thể chi phối độ trễ không?
12. **Có yêu cầu đồng thời?** Bất biến duy nhất có được bảo vệ bằng cơ chế chèn nguyên tử ở nơi lưu trữ không?

## 23. Tổng kết

**Khóa trùng không phải khái niệm tuyệt đối dựa trên hình thức bên ngoài của dữ liệu.** Nó được xác định bởi **quan hệ nhận diện khóa của cấu trúc**. Hash map thường dùng **equality** với hợp đồng hash tương thích; ordered map thường dùng **comparator**, trong đó hai khóa tương đương nếu không khóa nào đứng trước khóa kia theo bộ so sánh. Vì thế, hai khóa khác nhau có thể bị gộp nếu comparator bỏ qua trường định danh quan trọng, còn hai chuỗi nhìn giống nhau có thể vẫn được coi là khác khi quy tắc so sánh không chuẩn hóa chúng.

Các bất biến cần ghi nhớ là: **equality và hash phải thống nhất; comparator phải thỏa thứ tự phù hợp; khóa phải ổn định khi đang được lưu; chính sách xử lý khóa trùng phải rõ ràng**. Chọn đúng quy tắc này giúp map/set tránh ghi đè dữ liệu sai, đồng thời bảo đảm thao tác tìm, thêm, xóa giữ đúng ý nghĩa nghiệp vụ.

Khi xây dựng hệ thống dữ liệu, hãy tách **định danh khóa**, **thứ tự trình bày** và **định dạng hiển thị**. Chính sự phân tách đó giúp khai thác được bảng băm và cây tìm kiếm mà vẫn giữ tính đúng đắn, an toàn và độ phức tạp hợp lý cho từng bài toán.
