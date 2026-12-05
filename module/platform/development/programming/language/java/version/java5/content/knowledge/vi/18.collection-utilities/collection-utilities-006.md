# `Collections.addAll` với tham số varargs

## 1. Bối cảnh và mục tiêu

Java 5 bổ sung generics và varargs, đồng thời cung cấp nhiều tiện ích trong `java.util.Collections` để thao tác với collection. Một phương thức vẫn rất hữu ích trong Java hiện đại là **`Collections.addAll(Collection<? super T> c, T... elements)`**: thêm một nhóm phần tử vào collection đã có bằng cách truyền trực tiếp từng đối số hoặc một mảng.

Ví dụ, thay vì viết nhiều lệnh `list.add(...)`, ta có thể viết:

```java
List<String> names = new ArrayList<>();
Collections.addAll(names, "An", "Bình", "Chi");
```

Phương thức này nhỏ nhưng kết hợp nhiều khái niệm cần hiểu đúng: kiểu generic `T`, wildcard `? super T`, varargs `T...`, giá trị trả về boolean và quy tắc thêm phần tử của collection đích.

Sau bài học, bạn có thể:

- Sử dụng `Collections.addAll` để thêm nhiều phần tử vào `List`, `Set` hoặc `Queue`.
- Phân biệt truyền từng đối số, truyền mảng, mảng rỗng và mảng `null`.
- Hiểu giá trị trả về và ảnh hưởng của phần tử trùng lặp.
- Chọn đúng collection đích theo chính sách `null`, thứ tự và khả năng sửa đổi.
- Nhận diện trường hợp lỗi, cập nhật dở dang và giới hạn về đồng bộ.

## 2. Chữ ký và ý nghĩa từng thành phần

Phương thức có chữ ký generic:

```java
public static <T> boolean addAll(
        Collection<? super T> c,
        T... elements)
```

| Thành phần | Ý nghĩa |
| --- | --- |
| `<T>` | Biến kiểu dùng để liên kết kiểu phần tử với collection đích. |
| `Collection<? super T> c` | Collection nhận phần tử; kiểu phần tử của collection phải là `T` hoặc một kiểu cha của `T`. |
| `T... elements` | Số lượng đối số `T` linh hoạt; bên trong phương thức, varargs được biểu diễn như một mảng `T[]`. |
| `boolean` | `true` nếu collection thay đổi do ít nhất một phần tử được thêm; `false` nếu không có thay đổi. |

`? super T` là **lower-bounded wildcard**. Nó cho phép thêm một đối tượng kiểu `T` vào collection có kiểu phần tử là `T` hoặc kiểu cha của `T`, vì collection đó có thể nhận được giá trị ấy.

Ví dụ:

```java
List<Integer> integers = new ArrayList<>();
List<Number> numbers = new ArrayList<>();
List<Object> objects = new ArrayList<>();

Collections.addAll(integers, 1, 2, 3);
Collections.addAll(numbers, 1, 2, 3);
Collections.addAll(objects, 1, 2, 3);
```

Cả ba lời gọi đều hợp lệ. Các giá trị `int` được boxing thành `Integer`; `Integer` là `Number` và cũng là `Object`.

Ngược lại, lời gọi sau không hợp lệ:

```java
List<Integer> integers = new ArrayList<>();
// Không biên dịch: Double không thể thêm vào List<Integer>.
// Collections.addAll(integers, 1, 2.5);
```

`? super T` không có nghĩa collection đích chấp nhận mọi kiểu dữ liệu. Nó chỉ mở rộng khả năng nhận về **phía kiểu cha của T**, đồng thời vẫn giữ an toàn kiểu.

## 3. Truyền từng phần tử và truyền mảng

### 3.1. Truyền trực tiếp các đối số

```java
List<String> permissions = new ArrayList<>();

boolean changed = Collections.addAll(
        permissions,
        "READ",
        "WRITE",
        "EXPORT");

System.out.println(changed);     // true
System.out.println(permissions); // [READ, WRITE, EXPORT]
```

Trình biên dịch đóng gói các đối số thành mảng varargs tương ứng. Phương thức thêm lần lượt từng phần tử vào collection đích theo thứ tự đối số. Collection đích quyết định thứ tự quan sát sau đó: `ArrayList` giữ thứ tự chèn, `LinkedHashSet` giữ thứ tự thêm của các phần tử duy nhất, còn `PriorityQueue` tổ chức theo comparator.

### 3.2. Truyền một mảng có sẵn

Do `T...` tương đương với tham số mảng `T[]` bên trong phương thức, có thể truyền trực tiếp mảng:

```java
String[] defaults = {"READ", "WRITE", "AUDIT"};

List<String> permissions = new ArrayList<>();
Collections.addAll(permissions, defaults);

System.out.println(permissions); // [READ, WRITE, AUDIT]
```

Ở đây mảng `defaults` được dùng làm **mảng varargs chứa các phần tử cần thêm**. Phương thức không thêm chính đối tượng mảng như một phần tử duy nhất; nó thêm từng chuỗi trong mảng vào collection.

Mảng nguồn không bị thay đổi:

```java
String[] defaults = {"READ", "WRITE"};
List<String> permissions = new ArrayList<>();

Collections.addAll(permissions, defaults);
permissions.add("ADMIN");

System.out.println(permissions); // [READ, WRITE, ADMIN]
System.out.println(defaults.length); // 2
```

### 3.3. Không truyền phần tử nào

```java
List<String> names = new ArrayList<>();
boolean changed = Collections.addAll(names);

System.out.println(changed); // false
System.out.println(names.size()); // 0
```

Lời gọi không có đối số varargs tương ứng với một mảng rỗng. Không có phần tử nào được thêm nên collection không thay đổi và kết quả là `false`.

### 3.4. Mảng rỗng được truyền tường minh

```java
String[] empty = {};
List<String> names = new ArrayList<>();

boolean changed = Collections.addAll(names, empty);
System.out.println(changed); // false
```

Kết quả giống trường hợp không truyền phần tử: collection không đổi. Phân biệt mảng rỗng với mảng `null`, vì mảng rỗng là một đối tượng mảng hợp lệ còn mảng `null` không thể duyệt.

## 4. Giá trị trả về: có thay đổi hay không?

`Collections.addAll` trả về `true` nếu collection đích thay đổi bởi thao tác thêm ít nhất một phần tử; nếu không, trả về `false`. Đây **không phải số lượng phần tử đã thêm**.

Với `List`, phần tử lặp vẫn được thêm thành các vị trí riêng:

```java
List<String> names = new ArrayList<>();

boolean first = Collections.addAll(names, "An", "Bình", "An");
boolean second = Collections.addAll(names, "An");

System.out.println(first);  // true
System.out.println(second); // true: List thêm một phần tử nữa
System.out.println(names);  // [An, Bình, An, An]
```

Với `Set`, phần tử trùng lặp không làm tập thay đổi:

```java
Set<String> roles = new HashSet<>();

boolean first = Collections.addAll(roles, "ADMIN", "AUDITOR");
boolean second = Collections.addAll(roles, "ADMIN", "SUPPORT");

System.out.println(first);  // true
System.out.println(second); // true: SUPPORT được thêm
System.out.println(roles.size()); // 3
```

Nếu mọi phần tử truyền vào đều đã tồn tại trong `Set`, kết quả là `false`:

```java
boolean changed = Collections.addAll(roles, "ADMIN", "AUDITOR");
System.out.println(changed); // false nếu cả hai đã tồn tại
```

Muốn biết số lượng phần tử thực sự mới được thêm vào một `Set`, có thể so sánh kích thước trước và sau, miễn là không có luồng khác đồng thời thay đổi tập:

```java
int before = roles.size();
Collections.addAll(roles, "ADMIN", "SUPPORT", "OWNER");
int added = roles.size() - before;
```

Trong môi trường đồng thời, phép đọc kích thước trước/sau không tự tạo thành một phép đo nguyên tử cho riêng lời gọi này.

## 5. Collection đích quyết định hành vi

`Collections.addAll` không tự định nghĩa chính sách lưu trữ. Nó gọi thao tác thêm của collection đích, nên thứ tự, trùng lặp, `null`, giới hạn dung lượng và khả năng sửa đổi đều phụ thuộc vào collection đó.

| Collection đích | Hành vi cần nhớ |
| --- | --- |
| `ArrayList` | Cho phép phần tử trùng lặp và `null`; giữ thứ tự thêm. |
| `LinkedHashSet` | Loại phần tử trùng theo `equals`; giữ thứ tự chèn của phần tử duy nhất; cho phép `null`. |
| `HashSet` | Loại phần tử trùng; không bảo đảm thứ tự duyệt; cho phép một phần tử `null`. |
| `TreeSet` | Duy trì thứ tự theo comparator/thứ tự tự nhiên; phần tử `null` thường bị từ chối với thứ tự tự nhiên và chỉ có thể xử lý nếu comparator hỗ trợ rõ ràng. |
| `ArrayDeque` | Hàng đợi hai đầu, không cho phép `null`; thứ tự phụ thuộc thao tác thêm và lấy. |
| `PriorityQueue` | Sắp phần tử theo thứ tự ưu tiên khi lấy; không cho phép `null`; iterator không bảo đảm thứ tự ưu tiên. |
| Collection không sửa đổi được | Thao tác thêm có thể ném `UnsupportedOperationException`. |

Ví dụ thêm vào `LinkedHashSet`:

```java
Set<String> uniqueNames = new LinkedHashSet<>();
Collections.addAll(uniqueNames, "An", "Bình", "An", "Chi");

System.out.println(uniqueNames); // [An, Bình, Chi]
```

Đối số `"An"` thứ hai không làm tập thay đổi vì đã có phần tử bằng nó. Kết quả trả về vẫn là `true` do `"Bình"` và `"Chi"` được thêm.

Với `PriorityQueue`, `Collections.addAll` chỉ đưa các phần tử vào heap:

```java
PriorityQueue<Integer> queue = new PriorityQueue<>();
Collections.addAll(queue, 8, 2, 5);

System.out.println(queue.peek()); // 2
while (!queue.isEmpty()) {
    System.out.print(queue.poll() + " ");
}
// 2 5 8
```

Không suy ra rằng iterator hoặc `toString()` của queue sẽ hiển thị các phần tử theo thứ tự `2, 5, 8`. Quy tắc lấy phần tử do `PriorityQueue` quyết định.

## 6. Quy tắc `null`: mảng varargs và phần tử bên trong

Có hai tình huống khác nhau:

- **Mảng varargs là `null`:** phương thức không có mảng để duyệt; lời gọi ném `NullPointerException`.
- **Một phần tử trong mảng là `null`:** phương thức thử thêm phần tử đó; thành công hay thất bại phụ thuộc collection đích.

Ví dụ với `ArrayList`:

```java
List<String> values = new ArrayList<>();

Collections.addAll(values, (String) null);
System.out.println(values.size()); // 1
System.out.println(values.get(0) == null); // true
```

Ép kiểu `(String) null` thể hiện rõ ý định truyền **một phần tử `null`**. `ArrayList` cho phép giá trị này.

Nếu truyền mảng `null`:

```java
List<String> values = new ArrayList<>();
String[] input = null;

// Ném NullPointerException khi phương thức duyệt mảng varargs.
// Collections.addAll(values, input);
```

Khi muốn thể hiện tường minh, có thể viết `Collections.addAll(values, (String[]) null)`. Đây là trường hợp **mảng varargs bằng null**, khác với `(String) null`.

Với collection không nhận `null`, phần tử `null` sẽ gây lỗi:

```java
Queue<String> queue = new ArrayDeque<>();

// ArrayDeque không cho phép null:
// Collections.addAll(queue, "A", null, "B");
```

Không nên giả định `Collections.addAll` sẽ bỏ qua `null` hoặc thay mảng `null` bằng mảng rỗng. Nếu dữ liệu đầu vào có thể thiếu, hãy xác định chính sách rõ ràng ở phía gọi:

```java
String[] input = loadOptionalNames();
if (input != null) {
    Collections.addAll(values, input);
}
```

Đoạn mã trên chọn chính sách bỏ qua toàn bộ danh sách nếu mảng là `null`. Nếu `null` là dữ liệu không hợp lệ, hãy báo lỗi bằng `Objects.requireNonNull(input, "input")` thay vì âm thầm bỏ qua.

## 7. So sánh `Collections.addAll` với `Collection.addAll`

Hai phương thức có tên gần giống nhau nhưng nhận đầu vào khác nhau:

| Phương thức | Kiểu đầu vào | Cách dùng |
| --- | --- | --- |
| `Collections.addAll(collection, e1, e2, ...)` | Các phần tử dạng varargs `T...` | Thêm các phần tử được liệt kê trực tiếp hoặc lấy từ một mảng. |
| `collection.addAll(otherCollection)` | Một `Collection<? extends E>` | Thêm toàn bộ phần tử từ collection nguồn. |

Nếu đã có một collection nguồn, dùng `collection.addAll(source)` là tự nhiên:

```java
List<String> source = List.of("READ", "WRITE");
List<String> target = new ArrayList<>();

target.addAll(source);
```

Nếu đang có mảng hoặc một nhóm giá trị rời, `Collections.addAll` thuận tiện:

```java
String[] defaults = {"READ", "WRITE"};
List<String> target = new ArrayList<>();

Collections.addAll(target, defaults);
Collections.addAll(target, "EXPORT", "AUDIT");
```

Một cách khác là dùng `target.addAll(Arrays.asList(array))`:

```java
String[] defaults = {"READ", "WRITE"};
List<String> target = new ArrayList<>();
target.addAll(Arrays.asList(defaults));
```

Hai cách thêm mảng có cùng mục tiêu đối với collection đích thông thường. Tài liệu JDK mô tả `Collections.addAll` có hành vi tương đương với `c.addAll(Arrays.asList(elements))` và thường hiệu quả hơn trong nhiều triển khai, nhất là khi số phần tử nhỏ. Khi chỉ cần thêm một nhóm phần tử từ mảng, `Collections.addAll` giúp tránh phải tạo danh sách trung gian trong mã ứng dụng.

### `Arrays.asList` không tạo một `ArrayList` có thể tăng kích thước

`Arrays.asList(array)` trả về một list kích thước cố định, được hỗ trợ bởi mảng nguồn. Có thể thay phần tử tại vị trí nhưng không thể thêm hoặc xóa phần tử trên list đó:

```java
String[] array = {"A", "B"};
List<String> fixedSize = Arrays.asList(array);

fixedSize.set(0, "X"); // Hợp lệ, thay đổi mảng nguồn
// fixedSize.add("C"); // UnsupportedOperationException

List<String> mutable = new ArrayList<>(fixedSize);
mutable.add("C"); // Hợp lệ
```

Sự khác nhau này quan trọng khi dùng `Arrays.asList` như collection đích. `Collections.addAll` cũng không thể làm một collection không sửa đổi được trở thành collection có thể sửa đổi; khả năng thêm vẫn do collection đích quyết định.

## 8. Generic type inference và boxing

Do `Collections.addAll` có tham số generic `T`, trình biên dịch suy luận kiểu từ collection đích và các đối số:

```java
List<Number> measurements = new ArrayList<>();

Collections.addAll(measurements, 10, 12.5, 7L);
```

Các literal lần lượt được boxing thành `Integer`, `Double`, `Long`. `Number` là kiểu chung phù hợp và `List<Number>` có thể nhận từng đối tượng đó.

Với collection có kiểu phần tử cụ thể, đối số phải tương thích:

```java
List<Integer> counts = new ArrayList<>();
Collections.addAll(counts, 1, 2, 3); // Hợp lệ

// Không hợp lệ: không thể thêm String vào List<Integer>.
// Collections.addAll(counts, 4, "five");
```

### Mảng nguyên thủy không được tự trải thành các phần tử wrapper

`T...` là varargs của **kiểu tham chiếu generic**, vì generic type argument không nhận kiểu nguyên thủy. Một mảng `int[]` không tương đương `Integer[]`:

```java
int[] raw = {1, 2, 3};
List<Integer> boxed = new ArrayList<>();

// Không biên dịch: int[] không phải Integer[].
// Collections.addAll(boxed, raw);
```

Có thể thêm từng giá trị bằng vòng lặp, để boxing xảy ra cho từng `int`:

```java
for (int value : raw) {
    boxed.add(value);
}
```

Hoặc dùng stream chuyên cho mảng nguyên thủy:

```java
List<Integer> boxed = Arrays.stream(raw)
        .boxed()
        .collect(Collectors.toCollection(ArrayList::new));
```

`Arrays.stream(int[])` và `IntStream.boxed()` là API chuẩn hiện đại; không cần cố ép mảng nguyên thủy thành varargs để dùng `Collections.addAll`.

## 9. Collection không sửa đổi được và ngoại lệ khi thêm

`Collections.addAll` gọi thao tác thêm trên collection đích. Nếu collection không hỗ trợ thêm, thao tác có thể ném `UnsupportedOperationException`:

```java
List<String> readOnly = List.of("A", "B");

// Ném UnsupportedOperationException vì List.of trả list không sửa đổi được.
// Collections.addAll(readOnly, "C");
```

Nếu cần danh sách có thể thêm phần tử, hãy tạo bản sao có thể sửa đổi:

```java
List<String> mutable = new ArrayList<>(List.of("A", "B"));
Collections.addAll(mutable, "C", "D");
System.out.println(mutable); // [A, B, C, D]
```

### Có thể thêm được một phần rồi mới phát sinh lỗi

`Collections.addAll` không phải một giao dịch. Phương thức thêm từng phần tử; nếu một phần tử làm collection đích ném ngoại lệ, các phần tử đã được thêm trước đó **không được tự động rollback**.

Ví dụ, `ArrayDeque` không chấp nhận `null`:

```java
Deque<String> values = new ArrayDeque<>();

try {
    Collections.addAll(values, "A", "B", null, "C");
} catch (NullPointerException ex) {
    System.out.println(values); // Có thể đã chứa A và B
}
```

Khi `null` bị từ chối, các lần thêm trước đó có thể đã hoàn tất. Không được giả định collection giữ nguyên trạng thái ban đầu sau ngoại lệ. Nếu nghiệp vụ yêu cầu **tất cả hoặc không phần tử nào được thêm**, cần xác thực dữ liệu trước, hoặc thiết kế thao tác giao dịch phù hợp với collection và miền nghiệp vụ.

Các lỗi khác cũng phụ thuộc collection: `ClassCastException` nếu kiểu phần tử không được chấp nhận, `IllegalArgumentException` nếu collection có giới hạn nghiệp vụ riêng, hoặc `UnsupportedOperationException` nếu không hỗ trợ thêm.

## 10. Thread-safety và giới hạn đồng bộ

`Collections.addAll` là phương thức tiện ích, **không tự biến collection đích thành thread-safe** và không bảo đảm toàn bộ nhóm phần tử được thêm như một thao tác nguyên tử.

- Với `ArrayList`, `HashSet` hoặc `PriorityQueue` dùng chung giữa nhiều luồng, phải có cơ chế đồng bộ thích hợp nếu có truy cập đồng thời mà ít nhất một luồng sửa đổi.
- Với collection đồng thời như `ConcurrentLinkedQueue` hoặc `ConcurrentSkipListSet`, từng thao tác thêm tuân theo hợp đồng thread-safety của collection; điều đó không đồng nghĩa toàn bộ lời gọi `Collections.addAll` là một batch nguyên tử.
- Với wrapper đồng bộ tạo bởi `Collections.synchronizedList(...)`, các thao tác trên wrapper được đồng bộ theo hợp đồng wrapper; khi duyệt vẫn cần đồng bộ trên chính wrapper theo hướng dẫn của JDK.

Ví dụ tạo một danh sách đồng bộ:

```java
List<String> shared = Collections.synchronizedList(new ArrayList<>());
Collections.addAll(shared, "A", "B", "C");

synchronized (shared) {
    for (String value : shared) {
        System.out.println(value);
    }
}
```

Đoạn mã trên cho thấy cách duyệt wrapper đồng bộ theo quy tắc API. Nếu nhiều luồng cần cập nhật một nhóm phần tử như một đơn vị nghiệp vụ, phải bảo vệ **toàn bộ vùng thao tác** bằng cùng khóa hoặc dùng thiết kế dữ liệu phù hợp; chỉ gọi `Collections.addAll` không đủ để tạo transaction.

## 11. Khi nào nên dùng và khi nào nên chọn cách khác?

| Nhu cầu | Lựa chọn |
| --- | --- |
| Thêm vài giá trị rời vào collection hiện có | `Collections.addAll(collection, a, b, c)`. |
| Thêm các phần tử từ mảng tham chiếu | `Collections.addAll(collection, array)`. |
| Gộp một collection nguồn vào collection đích | `collection.addAll(source)`. |
| Tạo list có thể sửa đổi từ một số giá trị ban đầu | `new ArrayList<>(List.of(...))` trong Java hiện đại. |
| Tạo list cố định kích thước được hỗ trợ bởi mảng | `Arrays.asList(array)`, khi cần đúng ngữ nghĩa đó. |
| Tạo collection không sửa đổi để chia sẻ | `List.of(...)`, `Set.of(...)` hoặc factory phù hợp; không gọi thêm vào collection đó. |
| Thêm giá trị từ `int[]`, `long[]` hoặc `double[]` | Vòng lặp hoặc primitive stream rồi boxing rõ ràng. |
| Thêm nhiều phần tử như một giao dịch nguyên tử | Thiết kế cơ chế transaction/đồng bộ riêng; `Collections.addAll` không cung cấp điều đó. |

`Collections.addAll` vẫn là API chuẩn và gọn cho việc nối mảng/varargs với collection có thể sửa đổi. Không cần thay nó chỉ vì Java có thêm factory `List.of` hoặc Stream; hãy chọn theo **nguồn dữ liệu**, **khả năng sửa đổi** và **hợp đồng của collection đích**.

## 12. Bài tập tự kiểm tra

**Câu 1.** Với `List<String> names = new ArrayList<>()`, gọi `Collections.addAll(names, "An", "Bình")` trả về gì?

**Đáp án:** `true`, vì list được thay đổi do có phần tử mới.

**Câu 2.** Với `Set<String>` đã chứa `"ADMIN"`, gọi `Collections.addAll(set, "ADMIN")` trả về gì?

**Đáp án:** `false`, nếu không có phần tử nào khác được thêm; tập không thay đổi.

**Câu 3.** `Collections.addAll(list, (String[]) null)` khác `Collections.addAll(list, (String) null)` thế nào?

**Đáp án:** Trường hợp đầu truyền mảng varargs `null` và ném `NullPointerException`; trường hợp sau truyền một phần tử `null`, thành công nếu collection cho phép `null`.

**Câu 4.** `Collections.addAll(numbers, new int[] {1, 2})` có tự boxing thành hai `Integer` không?

**Đáp án:** Không. `int[]` không phải `Integer[]`; hãy dùng vòng lặp hoặc `Arrays.stream(...).boxed()`.

**Câu 5.** Vì sao `Collections.addAll(List.of("A"), "B")` lỗi?

**Đáp án:** `List.of` tạo danh sách không sửa đổi được; thao tác thêm ném `UnsupportedOperationException`.

**Câu 6.** Nếu thêm `"A"`, `"B"`, `null`, `"C"` vào `ArrayDeque`, có thể còn phần tử nào sau ngoại lệ?

**Đáp án:** `"A"` và `"B"` có thể đã được thêm trước khi `null` làm phát sinh `NullPointerException`; lời gọi không có rollback.

**Câu 7.** `Collections.addAll` có bảo đảm các phần tử được thêm như một batch nguyên tử khi nhiều luồng cùng dùng collection không?

**Đáp án:** Không. Thread-safety và tính nguyên tử phụ thuộc collection và cơ chế đồng bộ của ứng dụng.

## Ghi nhớ

`Collections.addAll` nhận một `Collection<? super T>` và các phần tử `T...`, giúp thêm nhanh từng giá trị hoặc toàn bộ phần tử từ mảng vào collection hiện có. Kết quả `boolean` cho biết collection có thay đổi, không phải số phần tử đã thêm. **Varargs `null` khác phần tử `null`**, còn việc chấp nhận trùng lặp, `null`, thứ tự và sửa đổi do collection đích quyết định. Phương thức không tự rollback nếu thêm dở dang và cũng không cung cấp batch nguyên tử cho nhiều luồng. Khi chọn API, hãy dựa trên kiểu nguồn (mảng, collection hay primitive array) và hợp đồng của collection nhận.

### Tài liệu tham khảo

- [Java SE API — `Collections.addAll`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Collections.html#addAll(java.util.Collection,T...)): chữ ký, hành vi, giá trị trả về và ghi chú hiệu năng.
- [Java SE API — `Collection.addAll`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Collection.html#addAll(java.util.Collection)): thêm các phần tử từ collection nguồn.
- [Java SE API — `Arrays.asList`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Arrays.html#asList(T...)): list kích thước cố định được hỗ trợ bởi mảng.
- [Java SE API — `List.of`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/List.html#of(E...)): factory tạo list không sửa đổi và quy tắc từ chối `null`.
- [Java Language Specification — Variable Arity Parameters, `8.4.1](https://docs.oracle.com/javase/specs/jls/se25/html/jls-8.html#jls-8.4.1): khai báo tham số varargs.
