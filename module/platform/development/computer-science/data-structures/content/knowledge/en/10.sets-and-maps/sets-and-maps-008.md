# Thứ tự chèn, thứ tự sắp xếp và thứ tự duyệt không được bảo đảm

> **Học phần:** COMPUTER_SCIENCE_DATA_STRUCTURES  
> **Phạm vi:** Xây dựng nền tảng cấu trúc dữ liệu qua mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị. Học bất biến, thao tác và độ phức tạp về thời gian, bộ nhớ để lựa chọn cấu trúc phù hợp với từng bài toán.  
> **Chương:** Tập hợp và ánh xạ

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt chính xác **thứ tự chèn (insertion order)**, **thứ tự sắp xếp (sorted order)** và **thứ tự duyệt (iteration order)** của tập hợp (set) và ánh xạ (map/dictionary).
2. Giải thích ý nghĩa của câu **“không bảo đảm thứ tự duyệt”**: không được dựa vào thứ tự quan sát tình cờ, nhưng cũng không nhất thiết mỗi lần duyệt sẽ ra một thứ tự ngẫu nhiên.
3. Nhận diện hợp đồng thứ tự của các cấu trúc quen thuộc: **Python dict/set**, **Java HashMap/LinkedHashMap/TreeMap**, **C++ map/unordered_map** và **JavaScript Map/Set**.
4. Chọn cách cài đặt phù hợp khi cần **giữ thứ tự xuất hiện đầu tiên**, **duyệt theo khóa tăng dần** hoặc **chỉ cần kiểm tra thành viên nhanh**.
5. Viết kiểm thử không phụ thuộc thứ tự ngẫu nhiên của hash table; chủ động yêu cầu sắp xếp khi tạo log, kết quả API, báo cáo hoặc đầu ra cần tái lập.
6. Phân tích đánh đổi giữa bảo đảm thứ tự và độ phức tạp thời gian, bộ nhớ của hash table, cây có thứ tự và mảng/danh sách được sắp xếp khi cần.

## 1. Cùng một tập phần tử, vì sao thứ tự hiển thị có thể khác?

Giả sử một hệ thống nhận ba mã sản phẩm theo thứ tự:

~~~text
Thứ tự nhận:
    "C" -> "A" -> "B"

Tập mã duy nhất:
    {"A", "B", "C"}
~~~

Ba cách xuất kết quả đều có thể hợp lý trong những hợp đồng khác nhau:

| Chính sách | Thứ tự đầu ra | Quy tắc |
| --- | --- | --- |
| **Thứ tự chèn** | C, A, B | Mã xuất hiện trước được duyệt trước |
| **Thứ tự sắp xếp theo khóa** | A, B, C | So sánh mã theo thứ tự từ điển |
| **Không cam kết thứ tự** | Ví dụ B, C, A | Thứ tự phụ thuộc biểu diễn và trạng thái nội bộ |

Kết quả **B, C, A** không phải lúc nào cũng xảy ra: một hash table có thể tình cờ xuất **C, A, B** hoặc **A, B, C**. Vấn đề là **thư viện không cam kết** một trong những thứ tự ấy. Phần mềm không được xem kết quả quan sát trong một lần chạy là quy luật của mọi lần chạy.

**Câu hỏi quan trọng trước khi chọn set/map:** Chương trình chỉ quan tâm **phần tử nào tồn tại**, hay cần một **thứ tự xuất hiện cụ thể khi xuất dữ liệu**?

## 2. Set và map lưu gì?

### 2.1. Set là tập phần tử phân biệt

**Set** biểu diễn một tập các giá trị **không trùng theo quan hệ bằng nhau** của cấu trúc:

~~~text
insert("C")
insert("A")
insert("B")
insert("A")

Tập phần tử logic: {"A", "B", "C"}
Số phần tử: 3
~~~

Lần thêm "A" thứ hai **không tạo một phần tử mới** trong set thông thường. Tuy nhiên, **set không bắt buộc có một thứ tự duyệt duy nhất trong mọi ngôn ngữ và thư viện**: cần đọc hợp đồng của loại set cụ thể.

### 2.2. Map là ánh xạ khóa → giá trị

**Map/dictionary** lưu các cặp khóa–giá trị; mỗi khóa phân biệt xuất hiện tối đa một lần theo quan hệ bằng nhau của khóa:

~~~text
put("C", 30)
put("A", 10)
put("B", 20)
put("A", 99)

Ánh xạ logic:
    "C" -> 30
    "A" -> 99
    "B" -> 20
~~~

Lần **put("A", 99)** cập nhật **giá trị của khóa đã có**, không tạo thêm khóa "A". Một ánh xạ về mặt nội dung trả lời câu hỏi **“giá trị của khóa k là gì?”**; chính sách thứ tự duyệt là một khía cạnh **bổ sung** của hợp đồng container.

Trong nhiều ngôn ngữ, hai map có **cùng cặp khóa–giá trị** vẫn được xem là bằng nhau về mặt nội dung dù các khóa đã được chèn theo thứ tự khác nhau. Tuy nhiên, nếu API có thứ tự lặp được quy định, thứ tự đó vẫn **quan sát được** bằng phép duyệt. Cần tách **quan hệ bằng nhau** khỏi **cam kết về phép duyệt**.

## 3. Ba khái niệm thứ tự không được đánh đồng

### 3.1. Thứ tự chèn (insertion order)

Đây là thứ tự các **khóa hoặc phần tử phân biệt** lần đầu được thêm vào cấu trúc.

~~~text
Thao tác: add(C), add(A), add(B)
Thứ tự chèn: C, A, B
~~~

Nếu một cấu trúc **bảo đảm thứ tự chèn**, việc duyệt sẽ phản ánh thứ tự ấy theo hợp đồng. Các trường hợp **cập nhật phần tử đã có**, **xóa rồi thêm lại** cần được đọc chính xác theo tài liệu:

- Trong các insertion-ordered container phổ biến, **cập nhật giá trị của khóa hiện có** không thay đổi vị trí của khóa.
- Khi **xóa rồi thêm lại**, lần thêm mới thường đặt khóa vào cuối; cách xử lý cụ thể vẫn tùy API.
- Một số cấu trúc có **thứ tự truy cập (access order)** thay vì thứ tự chèn; khi đó việc đọc một khóa cũng có thể thay đổi vị trí của nó.

### 3.2. Thứ tự sắp xếp (sorted order)

Thứ tự sắp xếp xuất phát từ một **quy tắc so sánh khóa/phần tử**:

~~~text
Các mã:          C, A, B
Sắp xếp tăng:    A, B, C
Sắp xếp giảm:    C, B, A
~~~

Để nói “tăng dần” một cách có nghĩa, cần làm rõ **theo trường nào**, **đơn vị nào** và **quy tắc so sánh nào**:

- Số: 2 đứng trước 10 theo thứ tự số học.
- Chuỗi: thứ tự từ điển theo mã ký tự không nhất thiết là thứ tự ngôn ngữ tự nhiên đối với mọi người dùng.
- Đối tượng: có thể sắp theo ID, thời điểm tạo, giá trị hay tuple nhiều trường.

Một **ordered tree map** thường dùng comparator để duy trì khóa có thứ tự; ngược lại, một map không có thứ tự vẫn có thể **xuất danh sách khóa rồi sắp xếp** tại thời điểm cần hiển thị.

### 3.3. Thứ tự duyệt (iteration order)

Đây là **dãy mà bộ lặp trả về** khi ta viết vòng lặp trên container:

~~~python
for key in some_map:
    print(key)
~~~

Thứ tự duyệt có thể là:

- **Theo thứ tự chèn**, nếu hợp đồng container bảo đảm như vậy.
- **Theo thứ tự sắp xếp khóa**, nếu container là map/set có thứ tự so sánh.
- **Không được quy định**, nếu container không cam kết thứ tự.

**Điểm quan trọng:** “Iteration order” là thứ tự **quan sát được**. Nó **không** tự cho biết cơ sở của thứ tự đó nếu ta chưa biết hợp đồng container.

## 4. “Không bảo đảm thứ tự” thực sự có nghĩa gì?

Một số chương trình được chạy hai lần trên cùng máy và xuất cùng thứ tự khi duyệt hash set. Người viết vì thế kết luận nhầm: “Hash set này có thứ tự cố định”.

Đó là suy luận không hợp lệ. **Không bảo đảm thứ tự** có nghĩa:

1. **Không có cam kết API** rằng kết quả lặp sẽ theo thứ tự chèn hoặc thứ tự tăng dần.
2. Một thay đổi về **phiên bản runtime**, **hàm băm**, **hash seed**, **dung lượng bảng**, **thêm/xóa**, **rehash** hoặc cách triển khai có thể thay đổi thứ tự.
3. Thư viện có thể lặp **ổn định trong một số điều kiện**, nhưng mã sử dụng không được phụ thuộc vào điều đó nếu không nằm trong hợp đồng.
4. Các phần tử được duyệt vẫn thuộc set/map đúng như ngữ nghĩa container; **không cam kết thứ tự không đồng nghĩa mất dữ liệu** hoặc tự thêm phần tử.

Một cách ghi nhớ:

~~~text
Không bảo đảm thứ tự
    KHÔNG ĐỒNG NGHĨA với
Mỗi lần duyệt phải đảo ngẫu nhiên.

Không bảo đảm thứ tự
    CÓ NGHĨA là
Mã gọi không được dựa vào một thứ tự cụ thể.
~~~

Đôi khi tài liệu dùng từ **unspecified order**, đôi khi **arbitrary order**. Cần hiểu đúng phạm vi bảo đảm của từng API; “arbitrary” trong ngữ cảnh này không nhất thiết là một thuật toán tạo hoán vị ngẫu nhiên.

## 5. Python: dict giữ thứ tự chèn, set không cam kết

### 5.1. Python dict bảo đảm thứ tự chèn

Từ **Python 3.7**, việc duyệt **dict** theo **thứ tự chèn khóa** là một bảo đảm của ngôn ngữ. CPython 3.6 đã có hành vi này như một chi tiết triển khai, nhưng không nên dùng chi tiết ấy để tuyên bố bảo đảm ngôn ngữ của bản 3.6.

~~~python
scores = {}
scores["C"] = 30
scores["A"] = 10
scores["B"] = 20

assert list(scores) == ["C", "A", "B"]
assert list(scores.keys()) == ["C", "A", "B"]
assert list(scores.values()) == [30, 10, 20]
assert list(scores.items()) == [
    ("C", 30), ("A", 10), ("B", 20)
]
~~~

**Quan trọng:** Thứ tự chèn **không phải thứ tự sắp xếp**. Nếu muốn A, B, C, ta phải sắp xếp một cách tường minh.

### 5.2. Gán lại giá trị không chuyển khóa xuống cuối

~~~python
data = {"C": 3, "A": 1, "B": 2}
data["A"] = 99

assert list(data) == ["C", "A", "B"]
assert data["A"] == 99
~~~

Khóa **A** đã tồn tại; đổi giá trị **không tạo một lần chèn khóa mới**.

### 5.3. Xóa rồi thêm lại có thể đổi vị trí

~~~python
data = {"C": 3, "A": 1, "B": 2}
del data["A"]
data["A"] = 100

assert list(data) == ["C", "B", "A"]
~~~

Với dict, đây là **một lần chèn mới** của khóa A sau khi đã xóa, nên A xuất hiện cuối cùng.

### 5.4. Python set không bảo đảm thứ tự chèn hay thứ tự sắp xếp

~~~python
items = set()
items.add("C")
items.add("A")
items.add("B")

assert items == {"A", "B", "C"}

# Không viết kiểm thử kiểu này:
# assert list(items) == ["C", "A", "B"]
# Cũng không được mặc định list(items) == ["A", "B", "C"].
~~~

Thứ tự khi duyệt **set** không phải hợp đồng insertion-order hoặc sorted-order. Chuỗi in ra trong một lần chạy **không phải minh chứng** rằng set bảo đảm thứ tự.

**Chú ý thuật ngữ:** Trong Python, **dict** có bảo đảm thứ tự chèn, còn **set** không. Vì vậy, câu “tất cả cấu trúc dựa trên hash đều không có thứ tự” là quá rộng và sai đối với dict hiện đại.

## 6. Chủ động chọn thứ tự trong Python

Nếu đầu ra phải rõ ràng và tái lập, hãy **chọn và thực thi** thứ tự mà ứng dụng cần, thay vì phỏng đoán thứ tự nội bộ.

### 6.1. Muốn các giá trị phân biệt theo thứ tự tăng dần

~~~python
codes = ["C", "A", "B", "A", "C"]

unique_sorted = sorted(set(codes))
assert unique_sorted == ["A", "B", "C"]
~~~

**set(codes)** loại phần tử trùng; **sorted(...)** tạo một **list mới đã sắp xếp**. Nếu có n phần tử đầu vào và u giá trị phân biệt:

- Xây set có chi phí **O(n) trung bình** với khóa băm/so sánh thông thường.
- Sắp xếp u phần tử có chi phí **O(u log u)** trong trường hợp chung.
- Bộ nhớ bổ sung khoảng **O(u)** cho set và danh sách kết quả, không tính payload đã có.

### 6.2. Muốn giữ thứ tự xuất hiện đầu tiên khi loại trùng

~~~python
codes = ["C", "A", "B", "A", "C", "D"]

unique_in_arrival_order = list(dict.fromkeys(codes))
assert unique_in_arrival_order == ["C", "A", "B", "D"]
~~~

Ở Python 3.7+, **dict.fromkeys** dùng khóa theo thứ tự xuất hiện lần đầu. Lần gặp "A" hoặc "C" tiếp theo không chuyển chúng xuống cuối.

Các phần tử làm khóa phải **hashable** và có hợp đồng bằng nhau/băm phù hợp. Nếu dữ liệu là danh sách khả biến không hashable, cần một phương pháp khác hoặc chuyển sang khóa bất biến phù hợp.

### 6.3. Muốn duyệt map theo khóa tăng dần

~~~python
scores = {"C": 30, "A": 10, "B": 20}

ordered_pairs = [(k, scores[k]) for k in sorted(scores)]
assert ordered_pairs == [
    ("A", 10), ("B", 20), ("C", 30)
]
~~~

**sorted(scores)** tạo một list khóa được sắp xếp, **không tự biến scores thành một cấu trúc sorted map**. Nếu duyệt trực tiếp scores sau đó, thứ tự vẫn theo chèn.

### 6.4. Muốn sắp theo giá trị thay vì khóa

~~~python
scores = {"C": 30, "A": 10, "B": 20}

by_score = sorted(scores.items(), key=lambda pair: pair[1])
assert by_score == [
    ("A", 10), ("B", 20), ("C", 30)
]
~~~

**Quy tắc sắp xếp phải được ghi rõ.** Một yêu cầu “sắp xếp map” là chưa đủ: theo khóa hay giá trị, tăng hay giảm, và phá hòa thế nào?

### 6.5. Muốn kết quả ổn định ngay cả khi có khóa sắp xếp bằng nhau

~~~python
records = [
    ("A", 5),
    ("B", 2),
    ("C", 5),
]

# Quy tắc: điểm tăng dần, rồi mã tăng dần.
result = sorted(records, key=lambda item: (item[1], item[0]))
assert result == [("B", 2), ("A", 5), ("C", 5)]
~~~

Nếu chỉ sắp theo điểm, **sorted** của Python là stable: các phần tử bằng điểm giữ thứ tự xuất hiện trong **đầu vào đã cung cấp**. Nhưng nếu đầu vào sinh từ **set có thứ tự duyệt không cam kết**, tính stable của sorted **không biến thứ tự ban đầu thành một thứ tự xác định**. Muốn xác định hoàn toàn, hãy có **tie-break** rõ ràng như mã hoặc thứ tự đến.

## 7. Java: HashMap, LinkedHashMap và TreeMap khác nhau

Trong Java, ba loại map quen thuộc minh họa trực tiếp ba hợp đồng:

| Cấu trúc | Bảo đảm thứ tự duyệt chính | Ghi chú |
| --- | --- | --- |
| **HashMap** | **Không bảo đảm** thứ tự chèn hay thứ tự sắp xếp | Không được dựa vào một thứ tự quan sát |
| **LinkedHashMap** | Mặc định **thứ tự chèn** | Có chế độ **access-order** riêng nếu cấu hình |
| **TreeMap** | **Thứ tự sắp xếp theo khóa** | Theo natural ordering hoặc Comparator |
| **HashSet** | **Không bảo đảm** thứ tự duyệt | Set dựa trên hash |
| **LinkedHashSet** | **Thứ tự chèn** | Hữu ích để loại trùng nhưng giữ thứ tự xuất hiện |
| **TreeSet** | **Thứ tự sắp xếp** | Dựa trên quan hệ so sánh phần tử |

### 7.1. Ví dụ Java với các map

~~~java
import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.TreeMap;

public class OrderExample {
    public static void main(String[] args) {
        Map<String, Integer> hash = new HashMap<>();
        Map<String, Integer> insertion = new LinkedHashMap<>();
        Map<String, Integer> sorted = new TreeMap<>();

        for (Map<String, Integer> m :
                new Map[] {hash, insertion, sorted}) {
            m.put("C", 3);
            m.put("A", 1);
            m.put("B", 2);
        }

        // Không khẳng định thứ tự của hash.keySet().
        System.out.println(hash.keySet());

        // Theo hợp đồng mặc định của LinkedHashMap.
        System.out.println(insertion.keySet()); // [C, A, B]

        // TreeMap sắp theo khóa tăng dần trong ví dụ.
        System.out.println(sorted.keySet());    // [A, B, C]
    }
}
~~~

**Lưu ý:** Bản minh họa dùng mảng các map cùng kiểu để ngắn gọn; khi viết mã Java thực tế, có thể dùng danh sách có generic rõ ràng thay vì tạo mảng generic/raw. Điều học thuật cần rút ra là **tên kiểu concrete quyết định hợp đồng thứ tự**, không phải vì tất cả đều implement Map nên thứ tự lặp giống nhau.

### 7.2. Trường hợp LinkedHashMap dạng access-order

**LinkedHashMap** mặc định duyệt theo thứ tự chèn. Nhưng một constructor cho phép chọn **access-order**, thường dùng khi xây cache theo kiểu **least recently used (LRU)**:

~~~java
import java.util.LinkedHashMap;

LinkedHashMap<String, Integer> cache =
    new LinkedHashMap<>(16, 0.75f, true);

cache.put("A", 1);
cache.put("B", 2);
cache.put("C", 3);
cache.get("A");

// Duyệt theo lần truy cập từ ít gần đây tới gần đây:
// B, C, A
~~~

Vì vậy, không thể nhìn vào tên **LinkedHashMap** rồi khẳng định **mọi cấu hình** đều duyệt theo thứ tự chèn. Hợp đồng cụ thể của constructor và các phép truy cập mới quyết định.

### 7.3. Comparator trong TreeMap/TreeSet có vai trò định danh khóa

Với các cấu trúc cây sắp xếp, comparator không chỉ quyết định thứ tự: nó còn quyết định khi nào hai khóa được cấu trúc xem là **tương đương theo thứ tự**. Nếu comparator trả **0** cho hai khóa khác nhau, TreeMap có thể coi chúng là **cùng một vị trí khóa**, không giữ cả hai như hai mục độc lập.

Ví dụ comparator so sánh chuỗi **chỉ theo độ dài** có thể xem "AB" và "CD" là tương đương dù nội dung khác. Nếu không mong muốn điều đó, comparator cần thêm tiêu chí phá hòa phù hợp.

## 8. C++: std::map có thứ tự, std::unordered_map không

Trong C++:

- **std::map** và **std::set** sắp xếp khóa/phần tử theo đối tượng so sánh, mặc định là **std::less**.
- **std::unordered_map** và **std::unordered_set** dựa trên hash, **không bảo đảm thứ tự duyệt**.

~~~cpp
#include <iostream>
#include <map>
#include <string>
#include <unordered_map>

int main() {
    std::map<std::string, int> ordered;
    std::unordered_map<std::string, int> hashed;

    for (auto key : {"C", "A", "B"}) {
        ordered[key] = 1;
        hashed[key] = 1;
    }

    // std::map: theo khóa tăng dần theo comparator.
    for (const auto& [key, value] : ordered) {
        std::cout << key << " ";  // A B C
    }
    std::cout << "\n";

    // std::unordered_map: không được suy ra thứ tự cụ thể.
    for (const auto& [key, value] : hashed) {
        std::cout << key << " ";
    }
}
~~~

Ví dụ dùng **structured bindings** của **C++17**. Với std::map, quy tắc so sánh có thể được thay bằng comparator riêng (ví dụ thứ tự giảm). Do đó, “map luôn theo thứ tự alphabet” cũng là phát biểu quá rộng: đúng hơn là **map được duyệt theo thứ tự comparator**.

### Tại sao rehash đáng lưu ý?

Trong hash table, khi bảng mở rộng hoặc tái tổ chức các bucket, **địa điểm lưu trữ theo bucket** có thể thay đổi; với C++ unordered container, rehash có các quy tắc vô hiệu hóa iterator theo đặc tả. Thứ tự duyệt vốn không cam kết nên **không được dựa vào trước/sau rehash** để xác lập thứ tự nghiệp vụ.

Nếu cần **vừa truy cập khóa hiệu quả bằng hash vừa xuất theo thứ tự chèn**, một thiết kế có thể kết hợp **hash map tra cứu** với một cấu trúc giữ thứ tự, nhưng phải duy trì nhất quán cả hai khi chèn/xóa. Không có cấu trúc nào tự miễn phí mọi bảo đảm.

## 9. JavaScript: Map và Set có thứ tự chèn

Trong JavaScript, **Map** và **Set** hiện đại có bảo đảm **duyệt theo thứ tự chèn** của khóa/giá trị:

~~~javascript
const map = new Map();
map.set("C", 3);
map.set("A", 1);
map.set("B", 2);

console.log([...map.keys()]); // ["C", "A", "B"]

map.set("A", 99);             // Cập nhật, không chuyển A.
console.log([...map.keys()]); // ["C", "A", "B"]

map.delete("A");
map.set("A", 100);            // Chèn A lại sau khi xóa.
console.log([...map.keys()]); // ["C", "B", "A"]

const set = new Set(["C", "A", "B", "A"]);
console.log([...set]);        // ["C", "A", "B"]
~~~

Điều này nhắc ta không thể gom mọi ngôn ngữ vào một quy tắc kiểu **“set luôn lặp tùy ý”**. JavaScript Set có hợp đồng khác Python set.

**Đừng đánh đồng JavaScript Map với Object thường.** Các quy tắc liệt kê khóa của Object có các nhóm khóa và thứ tự riêng, đặc biệt với tên thuộc tính dạng chỉ số nguyên. Nếu muốn biểu diễn ánh xạ có hợp đồng Map rõ ràng, hãy dùng đúng Map thay vì suy đoán thứ tự từ một object literal.

## 10. Vì sao hash table có thể duyệt khác thứ tự chèn?

Một hash table thường ánh xạ khóa tới vị trí hoặc bucket dựa trên hàm băm. Minh họa đơn giản:

~~~text
Thứ tự chèn: C, A, B

hash("C") -> bucket 2
hash("A") -> bucket 0
hash("B") -> bucket 1

Các bucket:
  0: A
  1: B
  2: C

Nếu duyệt theo bucket 0, 1, 2:
  A, B, C
~~~

Đây chỉ là **mô hình minh họa**, không phải một mô tả cố định của HashMap, Python set hay mọi hash table. Một triển khai có thể sử dụng bucket, open addressing, con trỏ liên kết, vùng lưu trữ compact hoặc metadata giữ thứ tự.

### Những nguyên nhân làm thứ tự quan sát có thể đổi

1. **Hàm băm và cách rải bucket:** Không gắn trực tiếp với thứ tự chèn hay thứ tự sắp xếp.
2. **Resize/rehash:** Thêm nhiều phần tử có thể khiến bảng đổi capacity và cách bố trí.
3. **Hash randomization:** Một số runtime dùng giá trị seed để bảo vệ trước các đầu vào gây va chạm băm; hai tiến trình có thể sắp khác nhau.
4. **Xóa rồi thêm:** Có thể tái sử dụng slot hoặc thay đổi bố cục.
5. **Thay runtime/phiên bản/kiến trúc:** Một hành vi tình cờ trước đây có thể đổi mà không vi phạm hợp đồng.

Điều cần nhớ là **một thứ tự ổn định quan sát trong vài thử nghiệm không biến thành bảo đảm**. Thay vì cố nhớ “hash của C rơi vào bucket nào”, hãy viết mã chỉ dựa vào những thuộc tính mà cấu trúc cam kết.

## 11. Đánh đổi thời gian và bộ nhớ khi yêu cầu thứ tự

Gọi n là số khóa/phần tử phân biệt. Các cận dưới đây là mức thường gặp trong mô hình so sánh/hàm băm có chi phí O(1):

| Cấu trúc | Tìm/kiểm tra khóa | Thêm | Xóa | Duyệt có thứ tự |
| --- | --- | --- | --- | --- |
| **Hash set/map thông thường** | **O(1) trung bình**, có thể O(n) trường hợp xấu | **O(1) trung bình**, có thể O(n) trường hợp xấu | **O(1) trung bình**, có thể O(n) trường hợp xấu | **Không bảo đảm** thứ tự cụ thể |
| **Hash + duy trì thứ tự chèn** | Thường **O(1) trung bình** | Thường **O(1) trung bình** | Thường **O(1) trung bình** khi có liên kết/handle phù hợp | **Theo chèn**, duyệt O(n) |
| **Cây tìm kiếm cân bằng** | **O(log n)** | **O(log n)** | **O(log n)** | **Theo comparator**, duyệt O(n) |
| **Hash map rồi sorted(keys)** | Tra cứu **O(1) trung bình** | **O(1) trung bình** | **O(1) trung bình** | Xuất theo thứ tự khóa cần **O(n log n)** |
| **Mảng đã sắp xếp** | Tìm **O(log n)** bằng binary search | Thường **O(n)** vì dịch chuyển | Thường **O(n)** vì dịch chuyển | **Theo sắp xếp**, duyệt O(n) |

**Lưu ý về bộ nhớ:**

- Hash table có thể cấp phát thêm slot dự trữ; với chiến lược capacity thông thường, tổng không gian theo n thường **O(n)**, nhưng hệ số phụ thuộc tải và cách quản lý.
- Cấu trúc giữ thứ tự chèn có thể cần thêm liên kết hoặc metadata thứ tự.
- Cây cân bằng lưu liên kết tới các nút và thông tin cân bằng; chi phí mỗi phần tử thường lớn hơn một phần tử mảng thuần túy.
- Nếu sắp xếp các khóa **khi xuất**, cần thêm cấu trúc chứa các khóa và có thể thêm bản sao để sắp xếp, thường **O(n)** bộ nhớ.

**Không có lựa chọn tốt nhất cho mọi workload.** Nếu chỉ kiểm tra thành viên và không cần thứ tự, hash set là lựa chọn thường gặp. Nếu duyệt theo khóa có thứ tự là thao tác chủ đạo, một ordered tree có thể tiện hơn việc sắp xếp lại sau mỗi thay đổi. Nếu cần thứ tự chèn, dùng một loại container có hợp đồng đó thay vì dựa vào hành vi tình cờ của unordered container.

### So sánh “sắp xếp một lần” và “duy trì sắp xếp liên tục”

Giả sử có n phần tử và chỉ cần xuất báo cáo **một lần**:

~~~text
Phương án A: hash map -> lấy khóa -> sorted(keys)
    Truy cập hàng ngày nhanh theo hash
    Đến lúc xuất mới tốn O(n log n)

Phương án B: ordered tree map
    Mỗi chèn/tìm/xóa thường O(log n)
    Đến lúc xuất duyệt O(n) theo khóa
~~~

Không thể đánh giá chỉ bằng chi phí một lệnh. Cần xem **tần suất cập nhật, tần suất xuất báo cáo và số lượng phần tử** để chọn tổng chi phí phù hợp.

## 12. Đừng trộn thứ tự khóa, thứ tự giá trị và thứ tự hàng trong báo cáo

Với map:

~~~text
"C" -> 30
"A" -> 10
"B" -> 20
~~~

Ba câu hỏi khác nhau:

1. **Theo thứ tự chèn khóa:** C:30, A:10, B:20.
2. **Theo khóa tăng:** A:10, B:20, C:30.
3. **Theo giá trị giảm:** C:30, B:20, A:10.

Ngay cả khi container là **sorted map**, sorted ở đây thường là **theo khóa**, không tự động theo giá trị. Nếu muốn **top sản phẩm có doanh số cao**, cần yêu cầu sắp xếp theo **giá trị doanh số** hoặc dùng một cấu trúc phù hợp để chọn top-k.

### Ví dụ tạo bảng xếp hạng xác định

~~~python
sales = {
    "pen": 15,
    "book": 30,
    "ruler": 15,
}

# Doanh số giảm dần, hòa thì mã sản phẩm tăng dần.
ranking = sorted(
    sales.items(),
    key=lambda pair: (-pair[1], pair[0])
)

assert ranking == [
    ("book", 30),
    ("pen", 15),
    ("ruler", 15),
]
~~~

Trong đầu ra có thứ hạng, **tie-break rõ ràng** thường quan trọng để kết quả giống nhau giữa những lần chạy, kể cả khi số liệu hòa nhau.

## 13. Khi thứ tự duyệt ảnh hưởng tính đúng của thuật toán

Không phải bài toán nào dùng set/map cũng đòi hỏi thứ tự:

- **Kiểm tra một ID có tồn tại hay không:** Chỉ quan tâm membership; thứ tự duyệt thường không quan trọng.
- **Đếm tần suất từ:** Giá trị đếm là nội dung chính; nếu in báo cáo ổn định thì cần sắp xếp khi xuất.
- **Loại mã trùng nhưng giữ thứ tự người nhập:** Cần first-seen order, không thể chỉ dùng một unordered set rồi duyệt nó.
- **Tạo lịch xử lý:** Nếu cần FIFO phải dùng queue; nếu cần ưu tiên phải có priority queue, không nên dùng thứ tự duyệt hash map làm lịch xử lý.

### 13.1. Đồ thị với adjacency set

Trong một đồ thị, tập hàng xóm có thể được lưu bằng set để tránh cạnh trùng:

~~~python
graph = {
    "A": {"C", "B"},
    "B": {"D"},
    "C": set(),
    "D": set(),
}
~~~

Nếu thuật toán duyệt các hàng xóm trực tiếp từ **set**, **tập đỉnh đã thăm** vẫn có thể đúng nhưng **thứ tự BFS/DFS cụ thể** phụ thuộc thứ tự lặp của set. Với bài tập yêu cầu **một thứ tự thăm duy nhất**, hãy chọn quy tắc như “xét hàng xóm theo tên tăng dần”:

~~~python
for neighbor in sorted(graph["A"]):
    print(neighbor)

# In ra B rồi C; không còn phụ thuộc thứ tự set.
~~~

**Đánh đổi:** Sắp xếp hàng xóm của mỗi đỉnh có chi phí riêng. Nếu bậc đỉnh v là d(v), tổng chi phí sắp xếp có thể là **O(Σ d(v) log d(v))**. Đừng tuyên bố thuật toán vẫn giữ nguyên độ phức tạp tuyến tính chỉ vì phần duyệt set vốn nhanh.

### 13.2. Tính toán có nhiều phương án hợp lệ

Một số thuật toán có thể trả nhiều kết quả đều đúng, ví dụ chọn **một** đỉnh trong số các đỉnh có cùng khóa ưu tiên hoặc chọn **một** phần tử thỏa điều kiện. Nếu muốn tái lập kết quả chính xác, cần định nghĩa **quy tắc phá hòa** hoặc sắp xếp đầu vào, thay vì trông chờ thứ tự lặp không cam kết.

## 14. Vì sao thứ tự xác định quan trọng cho kiểm thử, log và API?

### 14.1. Kiểm thử

Một kiểm thử sai thường viết:

~~~python
codes = {"C", "A", "B"}

# DỄ SAI: giả định duyệt set đúng một danh sách cụ thể.
# assert list(codes) == ["A", "B", "C"]
~~~

Nếu chỉ cần kiểm tra nội dung, nên kiểm tra theo **ngữ nghĩa set**:

~~~python
assert codes == {"A", "B", "C"}
assert len(codes) == 3
~~~

Nếu API **có yêu cầu** xuất theo khóa tăng dần, kiểm tra **đầu ra sau sắp xếp**:

~~~python
def export_codes_sorted(codes):
    return sorted(codes)

assert export_codes_sorted(codes) == ["A", "B", "C"]
~~~

**Nguyên tắc kiểm thử:** Chỉ khẳng định thứ tự nếu **thứ tự là một phần của hợp đồng** của hàm đang kiểm thử.

### 14.2. Log và bản ghi tái lập

Hai bản log chứa cùng thông tin nhưng khác thứ tự khóa có thể làm việc so sánh bằng mắt hoặc diff khó hơn. Khi cần tính ổn định, xác định **thứ tự xuất trường** và áp dụng nhất quán.

Với JSON, không nên giả định “đã dùng dict thì mọi hệ thống khác sẽ so sánh chuỗi JSON thô như nhau”. Cấu trúc object JSON có thể được các ngôn ngữ/thư viện khác nhau hiển thị theo thứ tự khác nhau. Khi cần chữ ký số hoặc canonical representation, phải dùng **quy tắc chuẩn hóa/canonicalization được định nghĩa rõ**, bao gồm biểu diễn dữ liệu, quy tắc số và chuỗi, chứ không chỉ sắp xếp khóa một cách tùy tiện.

### 14.3. API và giao diện người dùng

Nếu API gửi danh sách sản phẩm cho người dùng, câu “trả về các sản phẩm” không nói rõ thứ tự. Giao diện có thể tự hiển thị khác sau mỗi lần triển khai.

Hợp đồng tốt hơn:

~~~text
GET /products?sort=code_asc
    trả danh sách theo code tăng dần

GET /products?sort=created_at_asc
    trả theo created_at, nếu hòa thì id tăng dần
~~~

Hợp đồng rõ giúp frontend, kiểm thử và hệ thống cache không phụ thuộc thứ tự tình cờ của map ở backend.

## 15. Các lỗi phổ biến cần tránh

1. **“Mọi set đều có thứ tự duyệt không xác định.”** Sai. Ví dụ JavaScript Set và Java LinkedHashSet bảo đảm thứ tự chèn; Java TreeSet bảo đảm thứ tự comparator.
2. **“Mọi map đều theo thứ tự chèn.”** Sai. Python dict hiện đại có, nhưng Java HashMap và C++ unordered_map không cam kết như vậy.
3. **“Hash table luôn ngẫu nhiên mỗi lần lặp.”** Sai. “Không bảo đảm” không có nghĩa phải ngẫu nhiên.
4. **“Thứ tự chèn cũng là thứ tự sắp xếp.”** Sai nếu đầu vào chưa được chèn theo thứ tự đã sắp.
5. **“Sắp xếp các khóa sẽ làm chính map tự được sắp.”** Không, sorted(keys) thường chỉ tạo danh sách kết quả.
6. **“Cập nhật giá trị cũng là chèn khóa mới.”** Không với các cấu trúc map thông thường nếu khóa đã tồn tại; vị trí duyệt phụ thuộc hợp đồng cụ thể.
7. **“Xóa rồi chèn lại chắc chắn giữ nguyên vị trí cũ.”** Không với các insertion-ordered map phổ biến; Python dict đưa khóa tái chèn xuống cuối.
8. **“Thêm cùng giá trị hai lần vào set tạo hai bản ghi.”** Không với set thông thường; trùng được xác định theo quan hệ bằng nhau của container.
9. **“TreeMap sắp xếp theo giá trị.”** Mặc định TreeMap sắp **theo khóa**.
10. **“Comparator chỉ ảnh hưởng thứ tự hiển thị.”** Với ordered map/set, comparator có thể ảnh hưởng cả cách xác định khóa/phần tử tương đương.
11. **“Python sorted luôn so sánh được mọi khóa.”** Không. Một số kiểu hỗn hợp không có thứ tự so sánh chung; cần key chuyển đổi hoặc quy tắc so sánh phù hợp.
12. **“Kết quả chạy thử cùng thứ tự 100 lần là bảo đảm ngôn ngữ.”** Không. Bảo đảm đến từ tài liệu/hợp đồng, không phải thống kê của vài lần chạy.
13. **“Muốn thứ tự ổn định thì luôn dùng sorted(set(data)).”** Chỉ đúng nếu cần **thứ tự sắp xếp**; nếu cần giữ thứ tự xuất hiện đầu tiên thì cách này làm mất yêu cầu.
14. **“Chọn hash map O(1) thì cả bài toán xuất sorted report là O(1).”** Không. Sắp xếp n khóa vẫn tốn chi phí, thường O(n log n).

## 16. Quy trình chọn cấu trúc và thiết kế hợp đồng

**Bước 1 — Xác định mục đích:** Chỉ kiểm tra thành viên, tra cứu theo khóa, loại trùng, hay tạo danh sách hiển thị?

**Bước 2 — Xác định yêu cầu thứ tự:** Có cần giữ **first-seen/insertion order**, sắp theo **khóa**, theo **giá trị**, theo **thời gian**, hay không cần thứ tự?

**Bước 3 — Xác định phá hòa:** Nếu hai mục có khóa sắp bằng nhau, chọn theo ID, thời gian đến hay một quy tắc khác?

**Bước 4 — Chọn container theo bảo đảm:** Hash set/map khi chỉ cần membership/lookup nhanh; insertion-ordered container khi cần giữ thứ tự chèn; ordered tree map/set khi cần thứ tự comparator thường xuyên.

**Bước 5 — Nếu chỉ thỉnh thoảng cần sorted output:** Có thể dùng hash map để vận hành, **sorted(...) ở bước xuất** thay vì duy trì cây có thứ tự cho mọi thao tác.

**Bước 6 — Kiểm tra độ phức tạp toàn đường đi:** Bao gồm tìm, thêm, xóa, loại trùng, sắp xếp, sao chép và xuất dữ liệu; không chỉ tính riêng phép lookup.

**Bước 7 — Viết kiểm thử đúng hợp đồng:** Kiểm tra **nội dung** độc lập thứ tự khi không cần thứ tự; chỉ kiểm tra chính xác dãy lặp nếu container/API có cam kết.

**Bước 8 — Kiểm tra hành vi cập nhật và xóa/chèn lại:** Đây là nơi insertion-ordered map, access-ordered map và unordered map thường tạo kết quả khác nhau.

## 17. Ví dụ tổng hợp: danh sách mã truy cập

Một hệ thống ghi lại mã tài liệu mà người dùng đã truy cập:

~~~text
Thứ tự sự kiện:
  DOC-C, DOC-A, DOC-B, DOC-A, DOC-C, DOC-D
~~~

Ba yêu cầu nghiệp vụ khác nhau nên cho ba đầu ra khác nhau.

### Yêu cầu A — Chỉ cần tập mã duy nhất để tra cứu

~~~python
events = ["DOC-C", "DOC-A", "DOC-B",
          "DOC-A", "DOC-C", "DOC-D"]

known_codes = set(events)
assert known_codes == {"DOC-A", "DOC-B", "DOC-C", "DOC-D"}

# Mã khác có tồn tại không?
assert "DOC-A" in known_codes
~~~

**Không yêu cầu thứ tự** thì set là cấu trúc hợp lý. Không được dùng **list(known_codes)** như một danh sách mặc định theo thời gian đến.

### Yêu cầu B — Hiển thị mã duy nhất theo thứ tự xuất hiện đầu tiên

~~~python
first_seen = list(dict.fromkeys(events))
assert first_seen == ["DOC-C", "DOC-A", "DOC-B", "DOC-D"]
~~~

Với Python 3.7+, đây là cách dựa trên bảo đảm insertion order của dict. Nếu đang dùng Java, có thể dùng LinkedHashSet cho cùng mục đích.

### Yêu cầu C — Xuất báo cáo mã theo tên tăng dần

~~~python
alphabetical = sorted(known_codes)
assert alphabetical == ["DOC-A", "DOC-B", "DOC-C", "DOC-D"]
~~~

Ba kết quả đều hợp lý, nhưng **chúng trả lời ba yêu cầu khác nhau**. Sai lầm là chọn một cấu trúc rồi mong nó tự thực hiện mọi hợp đồng thứ tự.

## 18. Tự kiểm tra

**Câu 1.** Thứ tự chèn, thứ tự sắp xếp và thứ tự duyệt khác nhau thế nào?

**Câu 2.** Với chuỗi chèn C, A, B vào một insertion-ordered set, thứ tự duyệt phải là gì? Với sorted set theo khóa tăng dần thì sao?

**Câu 3.** Vì sao không nên khẳng định **list({"C", "A", "B"})** của Python luôn là **["C", "A", "B"]**?

**Câu 4.** Python dict từ phiên bản ngôn ngữ nào bảo đảm thứ tự chèn khóa? Việc gán lại giá trị của một khóa cũ có chuyển khóa xuống cuối không?

**Câu 5.** Với **data = {"C": 3, "A": 1, "B": 2}**, sau **del data["A"]** rồi **data["A"] = 99**, thứ tự khóa trong Python dict là gì?

**Câu 6.** Trong Java, HashMap, LinkedHashMap (mặc định) và TreeMap có các quy tắc duyệt nào?

**Câu 7.** Trong C++, cấu trúc nào có thứ tự comparator: **std::map** hay **std::unordered_map**?

**Câu 8.** JavaScript Set có giống Python set về bảo đảm thứ tự chèn không?

**Câu 9.** Vì sao tính stable của hàm sắp xếp không đủ làm đầu ra xác định nếu đầu vào lấy từ set không bảo đảm thứ tự, và nhiều mục có khóa sắp bằng nhau?

**Câu 10.** Một ứng dụng cần loại trùng nhưng giữ **lần xuất hiện đầu tiên**. Vì sao **sorted(set(data))** không phải đáp án đúng tổng quát?

**Câu 11.** Muốn báo cáo doanh số theo giá trị giảm dần, có nên chỉ dựa vào việc map được duyệt theo khóa tăng dần không?

**Câu 12.** Đối với map có n khóa, việc tạo danh sách khóa rồi sắp xếp thông thường tốn bao nhiêu thời gian và thêm bao nhiêu bộ nhớ?

**Câu 13.** Một hash set trong một lần chạy luôn in A, B, C. Điều này có chứng minh hợp đồng duyệt tăng dần không?

**Câu 14.** Trong ordered map/set, comparator trả 0 cho hai khóa khác nhau có thể gây hệ quả gì?

**Câu 15.** Nếu đồ thị lưu danh sách hàng xóm bằng set nhưng bài tập yêu cầu BFS xét hàng xóm theo tên tăng dần, cần làm gì? Việc đó có chi phí không?

<details>
<summary>Gợi ý đáp án</summary>

1. **Chèn** là thời điểm lần đầu xuất hiện; **sắp xếp** là theo comparator; **duyệt** là trình tự iterator thực sự trả về và phụ thuộc hợp đồng container.
2. Insertion order: **C, A, B**. Sorted theo khóa tăng: **A, B, C**.
3. Python set **không cam kết** thứ tự chèn hay thứ tự sắp xếp; không được kiểm thử một dãy cố định khi API không bảo đảm.
4. **Python 3.7**. Gán lại giá trị của khóa hiện có **không chuyển vị trí**.
5. **C, B, A**, vì A được chèn lại sau khi xóa.
6. HashMap: **không bảo đảm thứ tự**; LinkedHashMap mặc định: **thứ tự chèn**; TreeMap: **theo comparator của khóa**.
7. **std::map** theo comparator; **std::unordered_map** không cam kết thứ tự duyệt.
8. **Không giống**: JavaScript Set bảo đảm insertion order; Python set không bảo đảm.
9. Stable sort giữ thứ tự đầu vào của các phần tử có khóa bằng nhau. Nếu thứ tự đầu vào không được cam kết thì thứ tự kết quả giữa các mục hòa vẫn không được cam kết.
10. sorted(set(data)) **sắp theo giá trị**, không giữ first-seen order. Có thể dùng cấu trúc ordered-set hoặc dict.fromkeys trong Python 3.7+.
11. **Không**. Cần sắp theo **giá trị**, thường có quy tắc phá hòa theo khóa.
12. Thường **O(n log n)** thời gian sắp xếp và **O(n)** bộ nhớ cho danh sách khóa được tạo.
13. **Không**. Một hành vi quan sát không thay thế bảo đảm từ tài liệu API.
14. Cấu trúc có thể coi hai khóa là **tương đương**, khiến một khóa không trở thành mục riêng hoặc giá trị bị cập nhật thay vì thêm mục mới.
15. Duyệt **sorted(neighbors)** hoặc dùng biểu diễn duy trì thứ tự phù hợp; sắp xếp có chi phí thêm, thường **O(d log d)** với d là số hàng xóm của đỉnh.

</details>

## Ghi nhớ

**Set và map không có một quy tắc thứ tự áp dụng chung cho mọi ngôn ngữ.** Có cấu trúc duyệt theo **thứ tự chèn**, có cấu trúc duyệt theo **comparator**, và có cấu trúc **không cam kết thứ tự**. “Không cam kết” không phải “phải ngẫu nhiên”: điều cấm là **dựa vào thứ tự tình cờ quan sát được**.

Khi cần đầu ra xác định, hãy **chọn đúng container hoặc sắp xếp tường minh** với quy tắc phá hòa rõ ràng. Chọn cấu trúc dựa trên nhu cầu thực: **tra cứu/thành viên**, **giữ thứ tự xuất hiện**, hay **duy trì thứ tự theo khóa**; sau đó đánh giá bất biến và tổng chi phí **thời gian, bộ nhớ** của tìm, thêm, xóa, duyệt và xuất dữ liệu.
