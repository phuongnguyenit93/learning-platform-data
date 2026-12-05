# Vòng lặp lồng nhau và kiểm soát luồng bằng `break`, `continue`

> **Chương:** Vòng lặp for-each · **Module:** `JAVA_VERSION_JAVA5`  
> **Trọng tâm:** Sử dụng vòng lặp **enhanced `for`** (for-each) lồng nhau để duyệt mảng, collection và các nhóm dữ liệu; xác định chính xác phạm vi tác động của `break`, `continue` và các **nhãn vòng lặp** (*labeled statements*). Đây là cơ chế có từ Java 5 và vẫn được dùng trực tiếp trong Java hiện đại.

## 1. Mục tiêu bài học

Sau bài này, bạn có thể:

1. Viết for-each lồng nhau để duyệt `int[][]`, `List<List<T>>` và `Map<K, List<V>>`.
2. Giải thích khi nào `break` chỉ thoát vòng lặp trong cùng, khi nào `continue` chỉ chuyển sang lượt tiếp theo của vòng lặp đó.
3. Dùng `break label;` để thoát **một vòng lặp được gắn nhãn** khi đã tìm thấy dữ liệu.
4. Dùng `continue label;` để chuyển sang **lượt tiếp theo của một vòng lặp bao ngoài** khi muốn bỏ qua cả nhóm.
5. Phân biệt `break`, `continue`, `return` và hành vi của `break` trong `switch` lồng bên trong vòng lặp.
6. Nhận biết giới hạn của for-each: không có chỉ số tự động, không thể thay đổi cấu trúc collection tùy ý khi đang duyệt, và phải xử lý dữ liệu `null` đúng cách.
7. Chọn phương án rõ ràng, dễ bảo trì cho việc tìm kiếm, lọc hoặc tổng hợp dữ liệu.

**Quy tắc cần ghi nhớ sớm:** Không có nhãn, `break` và `continue` tác động tới **cấu trúc lặp gần nhất đang bao quanh lệnh đó** (với `break`, `switch` gần nhất cũng có thể là đích). Có nhãn, chúng tác động tới **câu lệnh được chỉ định** theo các quy tắc của Java; `continue label` chỉ hợp lệ nếu nhãn xác định một vòng lặp bao ngoài.

## 2. Nhắc lại cú pháp enhanced for-each

For-each là cú pháp do Java 5 bổ sung:

```java
for (ElementType element : source) {
    // Xử lý một phần tử.
}
```

`source` phải có kiểu mảng hoặc kiểu triển khai `Iterable`. Trình biên dịch xác định cách duyệt theo loại nguồn:

```java
int[] numbers = {1, 2, 3};

for (int number : numbers) {
    System.out.println(number);
}

List<String> cities = List.of("Hà Nội", "Đà Nẵng");

for (String city : cities) {
    System.out.println(city);
}
```

`List.of(...)` được bổ sung từ Java 9; cú pháp for-each trong cả hai ví dụ vẫn là đặc trưng từ Java 5.

Khi nguồn là một `Iterable<T>`, for-each sử dụng một `Iterator` để đi qua các phần tử. Về mặt khái niệm, mã:

```java
for (String city : cities) {
    System.out.println(city);
}
```

tương đương với ý tưởng:

```java
for (Iterator<String> it = cities.iterator(); it.hasNext(); ) {
    String city = it.next();
    System.out.println(city);
}
```

Đây là mô hình giải thích cơ chế duyệt; trình biên dịch còn phải xử lý chi tiết kiểu generic và phạm vi biến. Với **mảng**, enhanced for được biên dịch theo dạng duyệt các vị trí trong mảng.

Tính chất quan trọng:

- Mỗi vòng lặp lấy **từng phần tử** của nguồn theo thứ tự lặp do nguồn quy định.
- Biến phần tử (ví dụ `city`) được khai báo trong vòng lặp; nó không cung cấp chỉ số.
- Gán lại biến phần tử **không đồng nghĩa** thay đổi ô chứa phần tử trong mảng hoặc collection.
- Thứ tự duyệt một `List` có thứ tự phần tử theo chỉ số; với `Set` hoặc `Map.entrySet()`, thứ tự tùy cấu trúc dữ liệu và hợp đồng iterator.
- Nếu biểu thức nguồn cần duyệt là `null`, vòng lặp sẽ ném `NullPointerException` khi bắt đầu duyệt.

## 3. For-each lồng nhau: một vòng cho nhóm, một vòng cho phần tử

Để duyệt mảng hai chiều `int[][]`, viết hai for-each:

```java
int[][] grid = {
    {1, 2, 3},
    {4, 5},
    {6, 7, 8, 9}
};

for (int[] row : grid) {
    for (int value : row) {
        System.out.print(value + " ");
    }
    System.out.println();
}
```

Kết quả:

```text
1 2 3
4 5
6 7 8 9
```

Ở mỗi lượt của vòng ngoài, `row` trỏ tới một mảng con. Vòng trong duyệt hết mảng con đó trước khi vòng ngoài lấy hàng tiếp theo. Độ dài các hàng có thể khác nhau, vì `int[][]` là **mảng gồm các mảng**, không bắt buộc có hình chữ nhật.

Sơ đồ:

```text
for (row : grid)
    |
    +-- row 0: for (value : row) --> 1, 2, 3
    |
    +-- row 1: for (value : row) --> 4, 5
    |
    +-- row 2: for (value : row) --> 6, 7, 8, 9
```

Với collection, cấu trúc tương tự:

```java
List<List<String>> groups = List.of(
    List.of("An", "Bình"),
    List.of("Chi"),
    List.of("Dung", "Hà")
);

for (List<String> group : groups) {
    for (String name : group) {
        System.out.println(name);
    }
}
```

For-each lồng nhau phù hợp khi dữ liệu có **cấu trúc phân cấp đơn giản**: nhóm → phần tử, hàng → ô, đơn hàng → chi tiết. Không cần dùng vòng lặp theo chỉ số nếu thuật toán không phụ thuộc vào vị trí của phần tử.

## 4. `break` không nhãn: thoát đúng một vòng lặp gần nhất

`break;` kết thúc ngay **vòng lặp gần nhất bao quanh câu lệnh**; chương trình tiếp tục ở câu lệnh sau vòng lặp đó. Với các vòng lặp lồng nhau, vòng ngoài **vẫn có thể tiếp tục**.

Ví dụ: chỉ in các số ở mỗi hàng cho đến khi gặp một số có phần dư bằng 2 khi chia 3:

```java
int[][] rows = {
    {1, 2, 3},
    {4, 5, 6},
    {7, 8, 9}
};

for (int[] row : rows) {
    for (int number : row) {
        if (number % 3 == 2) {
            break; // Chỉ thoát vòng for-each của number.
        }
        System.out.print(number + " ");
    }
}
```

Kết quả:

```text
1 4 7
```

Diễn tiến:

| Hàng đang xét | Thao tác | Kết quả |
| --- | --- | --- |
| `{1, 2, 3}` | In `1`; gặp `2` thì `break` | Bỏ phần còn lại của hàng này |
| `{4, 5, 6}` | In `4`; gặp `5` thì `break` | Vòng ngoài vẫn sang hàng tiếp |
| `{7, 8, 9}` | In `7`; gặp `8` thì `break` | Kết thúc duyệt |

**Hiểu sai phổ biến:** `break;` trong vòng trong **không tự thoát mọi vòng lặp**. Nếu cần dừng cả quá trình tìm kiếm, hãy dùng `break` có nhãn, `return` trong phương thức phù hợp hoặc thiết kế tách thành một hàm nhỏ.

## 5. `continue` không nhãn: bỏ qua phần còn lại của lượt lặp gần nhất

`continue;` **không kết thúc toàn bộ vòng lặp**. Nó bỏ qua phần mã còn lại trong lượt hiện tại và bắt đầu lượt kế tiếp của vòng lặp gần nhất.

```java
int[][] rows = {
    {1, 2, 3},
    {4, 5, 6},
    {7, 8, 9}
};

for (int[] row : rows) {
    for (int value : row) {
        if (value % 2 == 0) {
            continue; // Bỏ qua số chẵn trong vòng trong.
        }
        System.out.print(value + " ");
    }
}
```

Kết quả:

```text
1 3 5 7 9
```

Ở đây, gặp `2` chỉ khiến vòng trong bỏ qua thao tác in `2`. Vòng trong vẫn có thể đọc `3` trong **cùng hàng**. Sau khi vòng trong hết phần tử, vòng ngoài mới chuyển sang hàng tiếp theo.

So sánh nhanh:

| Lệnh đặt trong vòng trong | Điều bị bỏ qua/thoát | Vòng ngoài có tiếp tục không? |
| --- | --- | --- |
| `break;` | Toàn bộ phần còn lại của **vòng trong** | Có, nếu vòng ngoài vẫn còn phần tử |
| `continue;` | Phần mã còn lại của **một lượt vòng trong** | Có, sau khi vòng trong hoàn tất |
| `return;` | Toàn bộ phần còn lại của **phương thức** | Không, phương thức đã kết thúc |

Chỉ có thể dùng `return` khi muốn kết thúc phương thức hiện tại và kiểu trả về cho phép. Dùng `return` trong phương thức có kiểu trả về khác `void` phải trả về giá trị tương ứng.

## 6. Thoát vòng ngoài bằng `break label;`

Một **nhãn** (*label*) là định danh theo sau bởi dấu hai chấm `:`, đặt ngay trước câu lệnh muốn gắn nhãn:

```java
search:
for (String[] group : groups) {
    // ...
}
```

`break search;` kết thúc câu lệnh được gắn nhãn `search`, kể cả khi lệnh này nằm sâu trong nhiều vòng lặp.

### 6.1. Ví dụ tìm phần tử đầu tiên

```java
String[][] codes = {
    {"A1", "A2"},
    {"B1", "B2"},
    {"C1", "C2"}
};

boolean found = false;

search:
for (String[] group : codes) {
    for (String code : group) {
        if ("B1".equals(code)) {
            found = true;
            break search; // Thoát cả vòng ngoài mang nhãn search.
        }
    }
}

System.out.println(found); // true
```

Luồng thực thi:

```text
search: vòng ngoài
  nhóm A -> kiểm tra A1, A2
  nhóm B -> kiểm tra B1 -> match
                              |
                         break search
                              |
                              v
              câu lệnh sau toàn bộ vòng search
```

Với `break;` không nhãn trong trường hợp này, chương trình chỉ thoát vòng quét các `code` của nhóm B rồi vẫn quét nhóm C. `break search;` phù hợp khi tìm thấy một phần tử là đủ và muốn **dừng toàn bộ quá trình duyệt**.

### 6.2. Chữ ký của nhãn cần đặt đúng chỗ

Hợp lệ:

```java
outer:
for (List<String> group : groups) {
    for (String name : group) {
        if ("Chi".equals(name)) {
            break outer;
        }
    }
}
```

Nhãn `outer` gắn cho **vòng for-each ngoài**. Tên nhãn không phải biến, không phải chuỗi và không phải tên phương thức; viết `break outer;` trực tiếp, không viết `break "outer";`.

Java không có câu lệnh `goto` để nhảy tùy ý. Lệnh `break label` chỉ có thể hướng tới một câu lệnh được gắn nhãn **bao ngoài** tại vị trí sử dụng.

## 7. Chuyển sang nhóm kế tiếp bằng `continue label;`

`continue outer;` nhảy tới **lượt tiếp theo** của vòng lặp có nhãn `outer`, bỏ qua phần còn lại của lượt ngoài đang xét, bao gồm cả những phần tử chưa duyệt trong vòng trong.

Ví dụ: bỏ qua **toàn bộ hàng** nếu hàng đó có giá trị âm:

```java
import java.util.Arrays;

int[][] rows = {
    {1, 2},
    {3, -1, 4},
    {5, 6}
};

nextRow:
for (int[] row : rows) {
    for (int value : row) {
        if (value < 0) {
            continue nextRow;
        }
    }
    System.out.println(Arrays.toString(row));
}
```

Kết quả:

```text
[1, 2]
[5, 6]
```

Cách chạy:

- Hàng `{1, 2}`: không có số âm; vòng trong kết thúc, hàng được in.
- Hàng `{3, -1, 4}`: gặp `-1`, `continue nextRow;` nhảy sang **hàng tiếp theo**. Không kiểm tra tiếp `4` và không chạy câu lệnh in.
- Hàng `{5, 6}`: hợp lệ; được in.

**So sánh với `break nextRow;`:** Nếu thay bằng `break nextRow;` ở điều kiện số âm, chương trình sẽ **kết thúc toàn bộ vòng ngoài**, vì thế hàng cuối cũng không được xử lý.

### 7.1. Bốn đường đi khác nhau

Giả sử hai vòng for-each được lồng như sau:

```java
outer:
for (List<String> group : groups) {
    for (String item : group) {
        if (/* condition */ false) {
            // Chọn một trong bốn lệnh tùy mục tiêu:
            // break;
            // continue;
            // break outer;
            // continue outer;
        }
    }
}
```

| Lệnh | Đích điều khiển | Tác dụng |
| --- | --- | --- |
| `break;` | Kết thúc vòng trong | Sang phần sau vòng trong thuộc lượt ngoài hiện tại |
| `continue;` | Lượt tiếp theo của vòng trong | Bỏ qua phần còn lại của lần xử lý `item` |
| `break outer;` | Sau toàn bộ vòng ngoài | Dừng tìm kiếm qua mọi nhóm |
| `continue outer;` | Lượt tiếp theo của vòng ngoài | Bỏ phần còn lại của nhóm hiện tại |

Biểu thức `if (/* condition */ false)` trong ví dụ chỉ là **khung diễn giải**, không mô tả quy tắc biên dịch của một chương trình hoàn chỉnh; hãy thay bằng điều kiện thật khi viết mã.

## 8. Quy tắc cú pháp và giới hạn của nhãn

Java hỗ trợ **labeled statement**. Một số quy tắc quan trọng:

1. Viết nhãn ở dạng `name: statement`, ví dụ `outer: for (...) { ... }`.
2. `break name;` có thể chuyển điều khiển ra ngoài **một câu lệnh được gắn nhãn** thích hợp.
3. `continue name;` yêu cầu nhãn chỉ định **một câu lệnh lặp** như `for`, `while` hoặc `do-while`; không thể `continue` tới một block bình thường.
4. Đích nhãn phải bao quanh vị trí lệnh `break`/`continue` trong phạm vi hợp lệ; không thể nhảy tới một nhãn ở phương thức khác.
5. Tên nhãn nên có nghĩa theo hành vi: `search`, `nextRow`, `outerGroup`. Tránh tạo quá nhiều nhãn khiến luồng khó đọc.

Ví dụ:

```java
outer:
for (int[] row : rows) {
    for (int value : row) {
        if (value == 0) {
            continue outer; // Đúng: nhãn gắn với for-each ngoài.
        }
    }
}
```

Trong khi đó:

```java
block: {
    if (shouldStop) {
        break block;    // Hợp lệ nếu shouldStop đã được khai báo.
    }
    performWork();
}

// continue block; // Không hợp lệ: block không phải vòng lặp.
```

Đoạn về `block` mang tính minh họa cú pháp; `shouldStop` và `performWork()` đại diện cho các thành phần đã được khai báo trong mã thực tế. Trong đa số bài toán duyệt collection, nhãn nên gắn trực tiếp với **vòng lặp** để người đọc dễ theo dõi.

## 9. Điểm đặc biệt khi có `switch` ở bên trong vòng lặp

`break;` không nhãn có thể thoát khỏi **`switch` statement gần nhất** thay vì thoát khỏi vòng for-each.

Ví dụ theo cú pháp `switch` statement truyền thống, vẫn hợp lệ trên Java hiện đại:

```java
outer:
for (List<String> group : groups) {
    for (String item : group) {
        switch (item) {
            case "SKIP_GROUP":
                continue outer; // Bỏ cả lượt nhóm ngoài.
            case "STOP":
                break outer;    // Kết thúc toàn bộ vòng nhóm.
            default:
                break;          // Chỉ thoát switch statement.
        }
        System.out.println(item); // Chạy sau default: break;
    }
}
```

Trong đoạn này, `break;` thuộc nhánh `default` sẽ kết thúc **`switch`**, rồi thực thi `System.out.println(item)`. Nó không kết thúc vòng for-each trong.

Nếu dùng `switch expression` hoặc cú pháp `case ... ->` (các cải tiến của Java sau Java 5), quy tắc của `break` trong từng cấu trúc có khác biệt; hãy đọc đúng loại `switch` đang dùng. Khi muốn dừng vòng ngoài, `break outer;` vẫn nêu đích rõ ràng theo quy tắc của labeled statement.

## 10. Dùng `return` thay cho nhãn khi tách tìm kiếm thành phương thức

Nhiều thuật toán tìm kiếm có thể được trình bày rõ hơn khi tách thành một phương thức trả kết quả:

```java
import java.util.List;
import java.util.Optional;

static Optional<String> findFirstByPrefix(
        List<List<String>> groups, String prefix) {

    for (List<String> group : groups) {
        for (String value : group) {
            if (value.startsWith(prefix)) {
                return Optional.of(value); // Thoát luôn khỏi phương thức.
            }
        }
    }

    return Optional.empty(); // Duyệt xong vẫn không tìm thấy.
}
```

Sử dụng:

```java
List<List<String>> groups = List.of(
    List.of("P-100", "X-200"),
    List.of("A-001", "P-300")
);

Optional<String> match = findFirstByPrefix(groups, "A-");
System.out.println(match.orElse("Không tìm thấy")); // A-001
```

API `Optional` có từ Java 8; ví dụ sử dụng nó như cách biểu diễn kết quả **có thể vắng mặt** trong Java hiện đại. Bài học về for-each, `return` và các lệnh điều khiển vẫn dựa trên những quy tắc ngôn ngữ đang có hiệu lực.

**Lựa chọn theo ý định:**

| Tình huống | Gợi ý |
| --- | --- |
| Chỉ cần dừng vòng trong, vẫn duyệt các nhóm tiếp | `break;` |
| Cần bỏ qua một phần tử trong nhóm | `continue;` |
| Cần dừng toàn bộ hai vòng nhưng còn xử lý phía sau trong cùng phương thức | `break outer;` |
| Cần bỏ qua trọn một nhóm và chuyển sang nhóm tiếp | `continue outer;` |
| Tìm được kết quả và không cần thêm việc gì trong phương thức | `return result;` |
| Cần biến đổi dữ liệu qua nhiều bước và logic quá rối | Tách phương thức hoặc đặt tên điều kiện rõ ràng |

Không cần tránh nhãn bằng mọi giá: nhãn có ích khi chỉ có một hoặc hai tầng lặp và biểu đạt trực tiếp “dừng tìm” hoặc “bỏ nhóm”. Với nhiều tầng và nhiều điều kiện, tách phương thức thường giúp bảo trì tốt hơn.

## 11. For-each lồng nhau với `Map<K, List<V>>`

`Map` không trực tiếp triển khai `Iterable`, nên không thể viết `for (Entry e : map)`. Hãy duyệt một view như `entrySet()`, `keySet()` hoặc `values()`.

Ví dụ thống kê số lượng hàng hóa theo từng nhóm:

```java
Map<String, List<Integer>> quantities = new LinkedHashMap<>();
quantities.put("Hà Nội", List.of(2, 3));
quantities.put("Đà Nẵng", List.of(4, 1));

for (Map.Entry<String, List<Integer>> entry : quantities.entrySet()) {
    int total = 0;

    for (int quantity : entry.getValue()) {
        if (quantity <= 0) {
            continue; // Bỏ số lượng không hợp lệ trong nhóm hiện tại.
        }
        total += quantity;
    }

    System.out.println(entry.getKey() + ": " + total);
}
```

Kết quả:

```text
Hà Nội: 5
Đà Nẵng: 5
```

`LinkedHashMap` được dùng để duy trì thứ tự duyệt tương ứng thứ tự thêm trong ví dụ; `HashMap` không cam kết cùng thứ tự. Nếu muốn **bỏ hẳn một nhóm** khi phát hiện giá trị âm, một `continue` không nhãn ở vòng trong là chưa đủ: cần `continue` mang nhãn gắn với vòng duyệt `entrySet()`.

Ví dụ:

```java
entries:
for (Map.Entry<String, List<Integer>> entry : quantities.entrySet()) {
    for (Integer quantity : entry.getValue()) {
        if (quantity == null || quantity < 0) {
            continue entries;
        }
    }
    System.out.println("Nhóm hợp lệ: " + entry.getKey());
}
```

Với code thực tế, cần xác định rõ chính sách đối với giá trị `null`, danh sách rỗng và map bị thay đổi trong khi duyệt.

## 12. Lưu ý quan trọng về `null`, biến lặp và kiểu dữ liệu

### 12.1. Hàng lồng nhau có thể là `null`

Mảng hai chiều trong Java là mảng của các tham chiếu mảng; một hàng có thể là `null`:

```java
int[][] matrix = {
    {1, 2},
    null,
    {3, 4}
};

for (int[] row : matrix) {
    if (row == null) {
        continue; // Bỏ qua hàng null.
    }

    for (int value : row) {
        System.out.println(value);
    }
}
```

Trong trường hợp trên, `continue;` thuộc **vòng ngoài** vì nó không được đặt trong vòng lặp trong. Nếu bỏ kiểm tra và chạy `for (int value : row)` khi `row == null`, sẽ xảy ra `NullPointerException`.

### 12.2. Tự động unboxing có thể gây lỗi khi phần tử là `null`

```java
List<Integer> values = new ArrayList<>();
values.add(1);
values.add(null);
values.add(3);

// for (int value : values) {
//     System.out.println(value); // Có thể NPE khi lấy null và unbox.
// }
```

Nếu dữ liệu có thể chứa `null`, duyệt bằng `Integer` và xử lý rõ:

```java
for (Integer value : values) {
    if (value == null) {
        continue;
    }
    System.out.println(value.intValue());
}
```

### 12.3. Gán lại biến for-each không sửa phần tử gốc

```java
int[] numbers = {1, 2, 3};

for (int number : numbers) {
    number *= 10; // Chỉ thay đổi biến cục bộ number.
}

System.out.println(Arrays.toString(numbers)); // [1, 2, 3]
```

Tương tự, với collection, gán `element = newValue;` không thay vị trí trong list. Nếu muốn **cập nhật phần tử ở vị trí cụ thể**, dùng vòng `for` có chỉ số, `ListIterator.set` hoặc API thay thế phù hợp (ví dụ `List.replaceAll` trên một list hỗ trợ sửa).

Nếu phần tử là một **tham chiếu tới object mutable**, gọi phương thức làm đổi trạng thái object qua tham chiếu đó vẫn có thể làm dữ liệu được quan sát qua collection thay đổi. Phân biệt thay **tham chiếu được lưu** với thay **trạng thái của object**.

## 13. Tránh sửa cấu trúc collection trong khi đang for-each

Với nhiều collection như `ArrayList`, enhanced for sử dụng iterator có cơ chế phát hiện thay đổi cấu trúc (*fail-fast*) theo mức đảm bảo **best effort**. Gọi `list.remove(...)` hoặc `list.add(...)` trực tiếp trong khi đang for-each có thể dẫn tới `ConcurrentModificationException`; đừng dựa vào thời điểm ngoại lệ có xuất hiện để xây dựng logic.

Không nên:

```java
List<String> names = new ArrayList<>(List.of("An", "Bình", "Chi"));

for (String name : names) {
    if (name.startsWith("B")) {
        // names.remove(name); // Có thể gây ConcurrentModificationException.
    }
}
```

Nếu cần loại bỏ phần tử theo điều kiện, API phù hợp là `removeIf` (Java 8+) khi chỉ cần lọc một collection:

```java
List<String> names = new ArrayList<>(List.of("An", "Bình", "Chi"));

names.removeIf(name -> name.startsWith("B"));
System.out.println(names); // [An, Chi]
```

Hoặc dùng iterator tường minh khi cần kiểm soát việc xóa ở đúng bước duyệt:

```java
Iterator<String> it = names.iterator();

while (it.hasNext()) {
    String name = it.next();
    if (name.equals("Chi")) {
        it.remove(); // Hợp lệ nếu iterator hỗ trợ remove().
    }
}
```

**Lưu ý:** Không phải mọi collection đều cho sửa, và không phải mọi iterator đều hỗ trợ `remove()`. Những collection concurrent có thể có cơ chế iterator khác, chẳng hạn snapshot hay *weakly consistent*; quy tắc thực thi phụ thuộc loại collection. Bài toán “lọc” nên chọn API rõ ràng thay vì dùng `break`/`continue` để che vấn đề sửa collection.

For-each hoạt động tốt để **đọc, tổng hợp hoặc tương tác với từng phần tử**; khi cần sửa danh sách theo chỉ số hoặc xóa khi duyệt, hãy chuyển sang công cụ đáp ứng đúng hợp đồng.

## 14. Chi phí, thứ tự và thiết kế thuật toán

Nếu có `R` nhóm và mỗi nhóm chứa `C` phần tử, hai vòng lặp lồng nhau thường cần tối đa `O(R × C)` lượt xử lý phần tử. Với các nhóm có kích thước khác nhau, số lượt duyệt thực tế là:

\[
\sum_{i=1}^{R} \lvert group_i \rvert
\]

Lệnh `break outer;` có thể giúp **kết thúc sớm** khi thấy kết quả; `continue outer;` có thể bỏ qua những phần tử còn lại trong một nhóm. Tuy vậy, độ phức tạp trường hợp xấu nhất vẫn bằng tổng số phần tử nếu cần duyệt hết.

Những điều nên đánh giá:

- **Thứ tự duyệt:** phụ thuộc cấu trúc dữ liệu (`List`, `LinkedHashMap`, `HashSet`, v.v.).
- **Số lượt xử lý:** hai vòng for-each lồng nhau thường là tổng các phần tử; nếu mỗi phần tử lại so với **mọi phần tử** của collection khác, số cặp có thể là tích hai kích thước.
- **Điều kiện thoát:** nếu chỉ cần một kết quả, dừng sớm có ích; nếu cần đếm tất cả, không được `break` khi gặp kết quả đầu tiên.
- **Độ sâu:** nhiều tầng lồng nhau khiến nhãn và trạng thái khó theo dõi; cân nhắc tách phương thức.
- **Chỉ số:** enhanced for không cho chỉ số tự động. Nếu thuật toán cần toạ độ hàng/cột, vị trí để sửa phần tử hoặc truy cập phần tử lân cận, dùng vòng lặp theo chỉ số.

**Ví dụ cần chỉ số:** truy cập `matrix[row][col]` để so sánh với `matrix[row][col + 1]`. Vòng `for (int row = 0; row < matrix.length; row++)` sẽ phù hợp hơn so với tự tăng nhiều biến đếm bên trong for-each.

## 15. Ví dụ hoàn chỉnh: kết hợp `break`, `continue` và nhãn

Tạo tệp `EnhancedForControlDemo.java`. Chương trình này dùng `List.of` (Java 9+) và `removeIf` (Java 8+), nên chạy nguyên văn với **JDK 11+**. Cú pháp enhanced for-each, `break`, `continue` và nhãn đều vẫn dựa trên những quy tắc đã có ở Java 5.

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

public final class EnhancedForControlDemo {
    private EnhancedForControlDemo() {}

    public static void main(String[] args) {
        int[][] grid = {
            {1, 2, -1},
            {3, 4, 5},
            {6, -1, 8}
        };

        // continue không nhãn: bỏ số âm hoặc số chẵn.
        System.out.print("positive odd: ");
        for (int[] row : grid) {
            for (int value : row) {
                if (value <= 0 || value % 2 == 0) {
                    continue;
                }
                System.out.print(value + " ");
            }
        }
        System.out.println(); // positive odd: 1 3 5

        // break có nhãn: tìm số đầu tiên lớn hơn 4, rồi dừng toàn bộ.
        System.out.print("first > 4: ");
        search:
        for (int[] row : grid) {
            for (int value : row) {
                if (value > 4) {
                    System.out.println(value);
                    break search;
                }
            }
        }

        // continue có nhãn: bỏ toàn bộ hàng có số âm.
        System.out.println("valid rows:");
        nextRow:
        for (int[] row : grid) {
            for (int value : row) {
                if (value < 0) {
                    continue nextRow;
                }
            }
            System.out.println(Arrays.toString(row));
        }

        // break không nhãn: mỗi nhóm dừng khi gặp "stop".
        List<List<String>> groups = List.of(
            List.of("a", "stop", "z"),
            List.of("b", "c", "stop", "d")
        );
        System.out.print("before stop: ");
        for (List<String> group : groups) {
            for (String token : group) {
                if ("stop".equals(token)) {
                    break;
                }
                System.out.print(token + " ");
            }
        }
        System.out.println(); // before stop: a b c

        // Map cần duyệt entrySet, sau đó mới duyệt collection giá trị.
        Map<String, List<Integer>> scores = new LinkedHashMap<>();
        scores.put("team-A", List.of(2, 3));
        scores.put("team-B", List.of(4));

        for (Map.Entry<String, List<Integer>> entry : scores.entrySet()) {
            int sum = 0;
            for (int score : entry.getValue()) {
                sum += score;
            }
            System.out.println(entry.getKey() + "=" + sum);
        }

        // Thay đổi cấu trúc: dùng API phù hợp sau khi lặp.
        List<String> items = new ArrayList<>(List.of("keep", "remove", "keep"));
        items.removeIf("remove"::equals);
        System.out.println(items);
    }
}
```

Biên dịch và chạy:

```bash
javac EnhancedForControlDemo.java
java EnhancedForControlDemo
```

Kết quả dự kiến:

```text
positive odd: 1 3 5
first > 4: 5
valid rows:
[3, 4, 5]
before stop: a b c
team-A=5
team-B=4
[keep, keep]
```

**Lưu ý trong ví dụ:** Thứ tự của `LinkedHashMap` theo thứ tự thêm phần tử giúp kết quả xác định. `List.of` được dùng cho collection chỉ đọc; danh sách `items` dùng `ArrayList` vì cần xóa theo điều kiện.

## 16. Các lỗi phổ biến và cách xử lý

| Lỗi hoặc ngộ nhận | Vì sao sai | Cách sửa |
| --- | --- | --- |
| Tưởng `break;` trong vòng trong dừng mọi vòng | `break` không nhãn chỉ thoát vòng trong gần nhất | Dùng `break outer;` hoặc `return` trong phương thức phù hợp |
| Tưởng `continue;` bỏ luôn nhóm hiện tại | Không nhãn thì chỉ bỏ lượt của vòng lặp gần nhất | Dùng `continue outer;` gắn nhãn vòng nhóm |
| Viết `continue label;` với nhãn gắn block thường | `continue` có nhãn phải chỉ tới vòng lặp | Gắn nhãn trực tiếp lên `for`/`while`/`do-while` |
| Dùng `break;` trong `switch` và mong thoát vòng `for` | `break` thoát `switch` gần nhất | Dùng nhãn của vòng lặp khi cần |
| Duyệt trực tiếp `Map` như một `Iterable` | `Map` không có giao diện `Iterable` | Duyệt `entrySet()`, `keySet()` hoặc `values()` |
| Bỏ qua hàng `null` của mảng hai chiều | Vòng for-each trong trên `null` gây NPE | Kiểm tra `row == null` trước khi duyệt |
| Dùng `int` để duyệt `List<Integer>` chứa `null` | Auto-unboxing `null` gây NPE | Duyệt `Integer` và kiểm tra `null` |
| Gán lại biến của for-each để sửa phần tử | Biến là biến cục bộ của lượt lặp | Sử dụng chỉ số/iterator/ListIterator hoặc API thay thế |
| Xóa/thêm trực tiếp trong enhanced for của `ArrayList` | Thay đổi cấu trúc ngoài iterator có thể gây CME | Dùng `removeIf` hoặc iterator được hỗ trợ |
| Tin rằng fail-fast luôn phát hiện mọi lần sửa | Phát hiện thay đổi theo best effort | Thiết kế không sửa cấu trúc trong lúc duyệt trái hợp đồng |
| Quá nhiều nhãn trong nhiều tầng lặp | Luồng điều khiển khó theo dõi | Tách phương thức và trả kết quả sớm |
| Tưởng enhanced for luôn duyệt theo thứ tự thêm | Thứ tự tùy nguồn/iterator | Chọn cấu trúc có hợp đồng thứ tự phù hợp |

## 17. Bài tập tự kiểm tra

### Bài 1 — Dự đoán đầu ra với `break`

```java
int[][] values = {{1, 2, 3}, {4, 5, 6}};

for (int[] row : values) {
    for (int n : row) {
        if (n == 2 || n == 5) {
            break;
        }
        System.out.print(n + " ");
    }
}
```

**Câu hỏi:** Đầu ra là gì? Vòng ngoài có chạy hàng thứ hai không?

**Đáp án:** `1 4` (có dấu cách sau mỗi số được in). Vòng trong dừng ở `2` trong hàng đầu, nhưng vòng ngoài vẫn chạy hàng hai rồi dừng vòng trong ở `5`.

### Bài 2 — Dự đoán đầu ra với `continue`

```java
int[][] values = {{1, 2}, {3, 4}};

for (int[] row : values) {
    for (int n : row) {
        if (n % 2 == 0) {
            continue;
        }
        System.out.print(n + " ");
    }
}
```

**Đáp án:** `1 3`. `continue` bỏ qua các số chẵn, không bỏ qua toàn bộ hàng.

### Bài 3 — Tìm kiếm và thoát toàn bộ

Cho danh sách nhóm mã:

```java
List<List<String>> groups = List.of(
    List.of("AA", "BB"),
    List.of("CC", "DD"),
    List.of("EE")
);
```

**Yêu cầu:** Viết hai vòng for-each tìm `"DD"`, sau khi tìm được dừng cả hai vòng nhưng vẫn chạy câu lệnh in kết quả trong cùng phương thức.

**Gợi ý đáp án:**

```java
boolean found = false;

search:
for (List<String> group : groups) {
    for (String code : group) {
        if ("DD".equals(code)) {
            found = true;
            break search;
        }
    }
}
System.out.println(found); // true
```

### Bài 4 — Bỏ qua cả nhóm

Cho `List<List<Integer>>`; cần **in ra những nhóm không chứa số âm**. Nên dùng `continue;` hay `continue outer;` khi gặp phần tử âm trong vòng trong?

**Đáp án:** Dùng `continue outer;` với nhãn `outer` đặt trước vòng duyệt nhóm. `continue;` chỉ bỏ qua một số âm rồi vẫn có thể in nhầm nhóm.

### Bài 5 — Tránh lỗi sửa collection

Tại sao đoạn sau có thể lỗi và thay thế nào hợp lý?

```java
List<String> names = new ArrayList<>(List.of("An", "Bình", "Chi"));

for (String name : names) {
    if (name.startsWith("B")) {
        names.remove(name);
    }
}
```

**Đáp án:** Thay đổi cấu trúc `ArrayList` ngoài iterator đang dùng cho for-each có thể gây `ConcurrentModificationException`. Có thể thay bằng `names.removeIf(name -> name.startsWith("B"));`.

### Bài 6 — Chọn cách duyệt phù hợp

Bạn cần cập nhật `matrix[r][c]` dựa trên ô bên trái `matrix[r][c - 1]`. For-each lồng nhau có phải lựa chọn tốt nhất không?

**Đáp án:** Thường không. Vòng lặp theo chỉ số giúp quản lý `r`, `c` và tránh truy cập `c - 1` khi `c == 0`. For-each phù hợp hơn khi chỉ cần duyệt hoặc xử lý từng giá trị mà không cần tọa độ.

## 18. Checklist ứng dụng trong Java hiện đại

Trước khi đưa for-each lồng nhau vào mã sản phẩm, tự kiểm tra:

- Dữ liệu đầu vào là **mảng** hay **`Iterable`**? Có khả năng chứa `null` ở cấp ngoài, cấp nhóm hoặc phần tử?
- Vòng lặp đang làm công việc **trên từng phần tử**, **trên một nhóm** hay **tìm kết quả đầu tiên**?
- Điều kiện dừng cần tác động tới **một vòng**, **vòng ngoài có nhãn** hay **cả phương thức**?
- Với `continue outer;`, toàn bộ phần mã sau vòng trong cho nhóm hiện tại có được bỏ qua đúng theo yêu cầu không?
- Có `switch` bên trong làm thay đổi đích của `break;` không?
- Collection có bị **thay đổi cấu trúc** trong khi enhanced for đang dùng iterator không?
- Nếu cần **thứ tự hoặc chỉ số**, cấu trúc nguồn và loại vòng lặp đã phù hợp chưa?
- Tổ hợp các vòng lặp có quá sâu và khó đọc không? Có nên tách phương thức?

## Tài liệu tham khảo chính thức

- [Java Language Specification — §14.14.2 Enhanced for Statement](https://docs.oracle.com/javase/specs/jls/se25/html/jls-14.html#jls-14.14.2): cú pháp và ngữ nghĩa của enhanced for.
- [Java Language Specification — §14.15 `break` Statement](https://docs.oracle.com/javase/specs/jls/se25/html/jls-14.html#jls-14.15): đích điều khiển và labeled break.
- [Java Language Specification — §14.16 `continue` Statement](https://docs.oracle.com/javase/specs/jls/se25/html/jls-14.html#jls-14.16): đích điều khiển và labeled continue.
- [Java Language Specification — §14.7 Labeled Statements](https://docs.oracle.com/javase/specs/jls/se25/html/jls-14.html#jls-14.7): phạm vi và quy tắc của nhãn.
- [Java SE API — `Iterable<T>`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Iterable.html): hợp đồng tạo iterator cho for-each.
- [Java SE API — `Iterator<E>`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Iterator.html): duyệt và xóa phần tử qua iterator.
- [Java SE API — `Collection<E>`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Collection.html): các phép toán như `removeIf`.
- [Java SE API — `Map<K,V>`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Map.html): các view `entrySet()`, `keySet()`, `values()`.

**Ghi nhớ:** For-each lồng nhau giúp biểu đạt việc duyệt dữ liệu có nhóm một cách tự nhiên. `break;` dừng cấu trúc gần nhất, `continue;` bỏ qua lượt hiện tại; khi cần điều khiển **vòng ngoài**, đặt một nhãn có nghĩa rồi sử dụng `break label;` hoặc `continue label;`. Kết hợp quy tắc điều khiển luồng với hiểu biết về iterator, nguồn dữ liệu và tính thay đổi của collection để viết mã Java an toàn, rõ ràng và vẫn phù hợp với các JDK hiện đại.
