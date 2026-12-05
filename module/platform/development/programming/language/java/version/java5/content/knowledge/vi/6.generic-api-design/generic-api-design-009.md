# Tài liệu hóa tham số kiểu và giới hạn bằng Javadoc

> **Chương:** Thiết kế API generic · **Module:** `JAVA_VERSION_JAVA5`  
> **Phạm vi:** Viết Javadoc chính xác cho các lớp, interface, phương thức và constructor sử dụng generics; đặc biệt là type parameter, upper bound, wildcard và mối liên hệ giữa kiểu đầu vào với kiểu trả về. Đây là kỹ năng thực tế xây dựng trên generics của Java 5 và vẫn cần thiết trong các thư viện Java hiện đại. Ví dụ phân biệt rõ quy tắc generics vốn có từ Java 5 với những API hoặc cú pháp xuất hiện sau đó.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Viết đúng thẻ **`@param <T>`** cho tham số kiểu và phân biệt với **`@param value`** dành cho tham số giá trị.
2. Giải thích trong Javadoc ý nghĩa thực tế của `T extends Bound` và nhiều bound như `T extends Number & Comparable<? super T>`.
3. Tài liệu hóa được mối liên hệ giữa kiểu của nguồn, đích và kết quả với `? extends T`, `? super T`.
4. Viết hợp đồng API cụ thể về `null`, danh sách rỗng, ngoại lệ, khả năng sửa dữ liệu, thứ tự và trạng thái.
5. Sử dụng `{@code ...}`, `{@link ...}`, `@return`, `@throws`, `@see` và các ghi chú chuyên biệt khi cần.
6. Tránh mô tả sai khả năng runtime của generic do **type erasure**.
7. Tự kiểm tra tính nhất quán giữa chữ ký, tài liệu và hành vi thực tế.

**Tư duy cốt lõi:** Chữ ký Java nói **đối số kiểu nào được compiler chấp nhận**. Javadoc giải thích **vì sao cần ràng buộc đó, người gọi được bảo đảm điều gì và những điều kiện nào không thể suy ra chỉ từ chữ ký**.

## 2. Vì sao chữ ký generic thôi chưa đủ?

Xét API:

```java
public static <T extends Number> T select(T left, T right);
```

Người đọc có thể suy ra `T` là một subtype của `Number` và kết quả cùng kiểu `T`. Nhưng chữ ký **chưa trả lời**:

- Tiêu chí chọn giữa `left` và `right` là gì?
- Có chấp nhận `null` không?
- Kết quả có phải luôn là chính một trong hai tham chiếu đầu vào?
- Điều gì xảy ra nếu hai giá trị được xem là bằng nhau?
- Có ngoại lệ nào phát sinh từ logic so sánh không?

Một bản Javadoc tốt phải giải thích những điểm quyết định cách sử dụng API, đặc biệt khi chúng không hiển nhiên từ hệ kiểu.

Ví dụ định hướng:

```java
/**
 * Trả về số lớn hơn theo thứ tự tự nhiên do {@code compareTo} xác định.
 * Nếu hai giá trị so sánh bằng nhau, trả về {@code left}.
 *
 * @param <T> kiểu số có thể so sánh với chính nó hoặc kiểu cha của nó
 * @param left giá trị thứ nhất; không được {@code null}
 * @param right giá trị thứ hai; không được {@code null}
 * @return chính {@code left} hoặc {@code right}, giữ nguyên kiểu {@code T}
 * @throws NullPointerException nếu một trong hai giá trị là {@code null}
 */
public static <T extends Number & Comparable<? super T>>
T larger(T left, T right) {
    Objects.requireNonNull(left, "left");
    Objects.requireNonNull(right, "right");
    return left.compareTo(right) >= 0 ? left : right;
}
```

Phần giải thích ngữ nghĩa làm rõ tại sao cần `Comparable<? super T>`, chính sách xử lý giá trị bằng nhau và tính đồng nhất của đối tượng trả về. Đó là các thông tin mà một người sử dụng thư viện thực sự cần.

## 3. Cú pháp thẻ `@param <T>` trong Javadoc

### 3.1. Phân biệt type parameter và value parameter

Java cho phép khai báo tham số kiểu ở lớp, interface, record, phương thức hoặc constructor. Javadoc dùng **cùng tên thẻ `@param` nhưng hai cách viết khác nhau**:

| Mục cần mô tả | Khai báo Java | Thẻ Javadoc |
| --- | --- | --- |
| Tham số kiểu | `<T>` | `@param <T> mô tả...` |
| Tham số kiểu thứ hai | `<U>` | `@param <U> mô tả...` |
| Tham số thường | `T value` | `@param value mô tả...` |
| Tham số collection | `List<T> items` | `@param items mô tả...` |

Ví dụ nhỏ, đúng cú pháp:

```java
/**
 * Trả về giá trị được truyền vào.
 *
 * @param <T> kiểu của giá trị đầu vào và giá trị trả về
 * @param value giá trị cần trả lại; có thể là {@code null}
 * @return chính tham chiếu {@code value}; có thể là {@code null}
 */
public static <T> T identity(T value) {
    return value;
}
```

**Dấu ngoặc nhọn góc quanh tên type parameter rất quan trọng:** `@param <T>` có ý nghĩa đặc biệt trong Javadoc. `@param T` lại được hiểu là thẻ cho **tham số giá trị tên `T`**, không tự động là type parameter.

Thẻ phải đặt trong khối Javadoc `/** ... */`, không phải comment `/* ... */` hoặc `// ...` nếu muốn công cụ `javadoc` xử lý.

### 3.2. Mỗi type parameter được khai báo cần mô tả riêng

```java
/**
 * Tạo một cặp key và value.
 *
 * @param <K> kiểu của khóa trong cặp
 * @param <V> kiểu của giá trị trong cặp
 * @param key khóa; không được {@code null}
 * @param value giá trị; có thể là {@code null}
 * @return cặp chứa các giá trị được cung cấp
 * @throws NullPointerException nếu {@code key} là {@code null}
 */
public static <K, V> Pair<K, V> pair(K key, V value) {
    return new Pair<>(Objects.requireNonNull(key), value);
}
```

`Pair<K,V>` ở đây đại diện cho **kiểu cặp do ứng dụng định nghĩa**; đoạn này minh họa Javadoc của generic method, không phải chương trình hoàn chỉnh. Phần ví dụ thực thi đầy đủ ở mục 12 chỉ dùng các kiểu đã định nghĩa trong cùng tệp.

Nếu phương thức có nhiều tham số kiểu, hãy mô tả từng tham số theo vai trò thật của nó. Không nên viết nhiều thẻ có cùng tên `@param <T>` hoặc thiếu mô tả `<V>`.

### 3.3. Mô tả ý nghĩa, tránh lặp lại tên

Mô tả ít hữu ích:

```java
/**
 * @param <T> kiểu T
 * @param data dữ liệu
 */
```

Mô tả có ích hơn:

```java
/**
 * @param <T> kiểu phần tử phải hỗ trợ thứ tự tự nhiên để chọn phần tử lớn nhất
 * @param data danh sách các phần tử cần so sánh; không được rỗng hoặc chứa {@code null}
 */
```

Phần thứ hai cho biết ràng buộc và quy tắc đầu vào có ảnh hưởng trực tiếp đến cách gọi API. Tránh chép nguyên chữ ký nhiều lần mà không thêm hợp đồng nào.

## 4. Type parameter ở cấp lớp và ở cấp phương thức

Phân biệt phạm vi khai báo là điều quan trọng khi viết Javadoc.

### 4.1. Generic class: mô tả `<E>` ở Javadoc của lớp

```java
/**
 * Lưu một giá trị có thể truy cập qua giao diện {@link CharSequence}.
 *
 * <p>Giá trị luôn khác {@code null}. Đối tượng không cho phép thay đổi
 * tham chiếu giá trị sau khi khởi tạo.</p>
 *
 * @param <E> kiểu giá trị triển khai {@link CharSequence}; được giữ
 *            nguyên khi đọc lại bằng {@link #value()}
 */
public final class TextBox<E extends CharSequence> {
    private final E value;

    /**
     * Tạo hộp lưu một giá trị văn bản.
     *
     * @param value giá trị cần lưu; không được {@code null}
     * @throws NullPointerException nếu {@code value} là {@code null}
     */
    public TextBox(E value) {
        this.value = Objects.requireNonNull(value, "value");
    }

    /** @return giá trị ban đầu với đúng kiểu {@code E} */
    public E value() {
        return value;
    }
}
```

`@param <E>` đặt ở **Javadoc của `TextBox`** vì `E` được khai báo ở cấp lớp. Constructor `TextBox(E value)` dùng lại `E` của lớp nên Javadoc của constructor chỉ cần mô tả tham số **`value`**. Không lặp `@param <E>` trong constructor nếu constructor **không khai báo** type parameter mới.

Tính không thay đổi trong ví dụ chỉ áp dụng cho **tham chiếu `value`**. Nếu một `E` cụ thể là `StringBuilder`, nội dung đối tượng `StringBuilder` vẫn có thể thay đổi từ bên ngoài. Nếu API muốn hứa bất biến sâu hơn, phải sao chép hoặc chọn loại dữ liệu thích hợp và ghi rõ hợp đồng đó.

### 4.2. Generic method: mô tả type parameter tại phương thức

```java
/**
 * Chọn phần tử đầu tiên trong danh sách.
 *
 * @param <T> kiểu phần tử được giữ nguyên ở giá trị trả về
 * @param values danh sách đầu vào; không được {@code null} hoặc rỗng
 * @return phần tử đầu tiên, có kiểu {@code T}
 * @throws NullPointerException nếu {@code values} là {@code null}
 * @throws IllegalArgumentException nếu danh sách rỗng
 */
public static <T> T first(List<T> values) {
    Objects.requireNonNull(values, "values");
    if (values.isEmpty()) {
        throw new IllegalArgumentException("values is empty");
    }
    return values.get(0);
}
```

Phương thức là `static` hay instance method không thay đổi cú pháp `@param <T>`; điều quyết định là **`T` được khai báo tại phương thức**.

### 4.3. Generic constructor: type parameter riêng của constructor

Constructor cũng có thể khai báo type parameter độc lập với type parameter của lớp:

```java
/**
 * Hộp lưu văn bản đã chuyển thành {@link String}.
 */
public final class StringValue {
    private final String text;

    /**
     * Sao chép nội dung văn bản thành chuỗi bất biến.
     *
     * @param <C> kiểu nguồn triển khai {@link CharSequence}
     * @param source nguồn để tạo chuỗi; không được {@code null}
     * @throws NullPointerException nếu {@code source} là {@code null}
     */
    public <C extends CharSequence> StringValue(C source) {
        this.text = Objects.requireNonNull(source, "source").toString();
    }

    public String text() {
        return text;
    }
}
```

Đây là một **generic constructor** vì `<C extends CharSequence>` được khai báo ngay trước tên constructor. Trong API này, generics không nhất thiết cần thiết: constructor nhận trực tiếp `CharSequence` cũng đủ nếu không có quan hệ kiểu bổ sung. Ví dụ nhằm minh họa vị trí hợp lệ của thẻ `@param <C>`; nên ưu tiên chữ ký đơn giản khi nó thể hiện được cùng hợp đồng.

## 5. Tài liệu hóa upper bound `<T extends Bound>`

Một bound quy định những type argument được phép. Javadoc nên giải thích **khả năng cần thiết từ bound** và những giới hạn của khả năng đó, không chỉ chép lại tên bound.

### 5.1. Bound là class

```java
/**
 * Tính tổng xấp xỉ các số bằng cách chuyển về {@code double}.
 *
 * @param <N> kiểu số kế thừa {@link Number}; cần có khả năng
 *            cung cấp giá trị qua {@link Number#doubleValue()}
 * @param numbers danh sách số; không được {@code null} và không chứa
 *                phần tử {@code null}
 * @return tổng tính theo {@code double}, có thể chịu sai số làm tròn
 * @throws NullPointerException nếu danh sách hoặc phần tử là {@code null}
 */
public static <N extends Number> double sum(List<N> numbers) {
    Objects.requireNonNull(numbers, "numbers");
    double total = 0;
    for (N number : numbers) {
        total += Objects.requireNonNull(number, "element").doubleValue();
    }
    return total;
}
```

Điểm cần mô tả vì chữ ký không bảo đảm:

- `doubleValue()` có thể mất độ chính xác đối với số lớn hoặc một số loại số thập phân.
- `N extends Number` **không** yêu cầu `N` bất biến, không loại trừ `null`, không tự bảo đảm phép cộng đúng trong mọi miền nghiệp vụ.
- Nếu thuật toán chỉ đọc dữ liệu và không giữ mối liên hệ với `N`, bạn có thể cân nhắc chữ ký `List<? extends Number>` để giảm type parameter không cần thiết (mục 7).

### 5.2. Bound là interface

```java
/**
 * Lấy độ dài văn bản được cung cấp.
 *
 * @param <C> kiểu triển khai {@link CharSequence}, phải cung cấp
 *            phương thức {@link CharSequence#length()}
 * @param text đối tượng văn bản; không được {@code null}
 * @return số lượng đơn vị {@code char} theo hợp đồng
 *         {@link CharSequence#length()}
 * @throws NullPointerException nếu {@code text} là {@code null}
 */
public static <C extends CharSequence> int length(C text) {
    return Objects.requireNonNull(text, "text").length();
}
```

`extends` được sử dụng **cả với interface** trong khai báo bound. Việc mô tả “chuỗi văn bản” không có nghĩa `C` luôn là `String`: `StringBuilder` và các implementation khác của `CharSequence` cũng hợp lệ.

Ở đây cũng có thể nhận thẳng `CharSequence` nếu không cần giữ quan hệ kiểu `C` ở vị trí khác. Một quy tắc thiết kế tốt là: **chỉ thêm type parameter khi nó thực sự tạo thêm biểu đạt hữu ích cho hợp đồng**.

### 5.3. Bound nhiều thành phần

```java
/**
 * Chọn số lớn hơn theo thứ tự tự nhiên.
 *
 * @param <T> kiểu số đồng thời có thể so sánh theo hợp đồng
 *            {@link Comparable}; cho phép so sánh với {@code T}
 *            hoặc một kiểu cha của {@code T}
 * @param left số thứ nhất; không được {@code null}
 * @param right số thứ hai; không được {@code null}
 * @return một trong hai tham chiếu đầu vào; trả {@code left}
 *         nếu hai số so sánh bằng nhau
 * @throws NullPointerException nếu một đối số là {@code null}
 */
public static <T extends Number & Comparable<? super T>>
T larger(T left, T right) {
    Objects.requireNonNull(left, "left");
    Objects.requireNonNull(right, "right");
    return left.compareTo(right) >= 0 ? left : right;
}
```

Cụm `Number & Comparable<? super T>` nói rằng `T` thỏa **cả hai** điều kiện: có các khả năng của `Number` và có thể so sánh với `T` thông qua một hợp đồng `Comparable` phù hợp. Javadoc nên nói **thuật toán dùng năng lực nào**: ở ví dụ này, hàm chọn lớn hơn dùng `compareTo`, không ngầm sử dụng `doubleValue()`.

Trong Java generics, nếu có một **class bound** thì nó phải đứng đầu, tiếp theo là các interface bound ngăn bằng `&`. Javadoc nên phản ánh nghĩa của **toàn bộ intersection bound**, không giải thích mỗi `Number` rồi bỏ qua `Comparable`.

## 6. Viết đúng liên hệ kiểu giữa đầu vào và kết quả

Khai báo:

```java
public static <T> T chooseFirst(T left, T right);
```

Có hai thông tin cần tách bạch:

1. `T` liên kết **kiểu** của các đối số và kiểu trả về trong một lời gọi.
2. `T` **không** có nghĩa hai đối số phải là cùng một đối tượng, cùng class runtime hoặc cùng một khai báo kiểu chính xác: compiler có thể suy luận một supertype chung nếu lời gọi cho phép.

Javadoc tốt:

```java
/**
 * Trả lại đối số thứ nhất.
 *
 * @param <T> kiểu chung do trình biên dịch suy luận cho các đối số;
 *            giá trị trả về có kiểu {@code T}
 * @param left giá trị được trả về; có thể là {@code null}
 * @param right giá trị phụ để minh họa quan hệ kiểu; không được sử dụng
 * @return chính {@code left}; có thể là {@code null}
 */
public static <T> T chooseFirst(T left, T right) {
    return left;
}
```

Ví dụ mang tính giảng giải; trong API sản phẩm thực tế, `right` không được sử dụng thường là dấu hiệu chữ ký chưa tốt. Nó cho thấy tài liệu hóa đúng có thể giúp phát hiện thiết kế dư thừa.

**Không viết** “`T` chắc chắn là kiểu class runtime của `left`” hoặc “hai tham số bắt buộc giống hệt nhau về class” khi signature không cung cấp các bảo đảm đó.

## 7. Tài liệu hóa wildcard và PECS trong API generic

Wildcard thể hiện chiều sử dụng dữ liệu, còn type parameter có tên cho phép liên kết nhiều vị trí trong cùng chữ ký.

| Kiểu trong chữ ký | Ý nghĩa thường gặp | Nội dung nên ghi trong Javadoc |
| --- | --- | --- |
| `List<? extends T>` | Nguồn cung cấp phần tử có thể đọc thành `T` | Vai trò **nguồn**; không yêu cầu ghi phần tử vào nguồn |
| `List<? super T>` | Đích có khả năng nhận phần tử `T` | Vai trò **đích**; cần hỗ trợ thao tác ghi tương ứng |
| `List<?>` | Danh sách có loại phần tử không cần biết | Chỉ những thao tác quan sát nào được sử dụng |
| `<T> T first(List<T>)` | Kết quả giữ quan hệ với kiểu phần tử | Người gọi nhận kiểu `T` theo danh sách đầu vào |
| `Comparator<? super T>` | Bộ so sánh có thể xử lý `T` thông qua kiểu cha | Quy tắc so sánh, xử lý `null` và hệ quả nếu bộ so sánh ném ngoại lệ |

Đây là cơ sở cho quy tắc **PECS** (*Producer Extends, Consumer Super*), vốn vẫn hữu ích trong Java hiện đại.

### 7.1. Ví dụ chuyển dữ liệu từ nguồn sang đích

```java
/**
 * Ghi nối các phần tử của nguồn vào cuối danh sách đích.
 *
 * <p>Kiểu phần tử ở nguồn có thể cụ thể hơn kiểu phần tử ở đích.
 * Ví dụ, có thể thêm phần tử từ {@code List<Integer>}
 * vào {@code List<Number>}.</p>
 *
 * <p>Hai danh sách phải là các đối tượng khác nhau, và nguồn không
 * được là một view trực tiếp của cùng dữ liệu mà việc thêm vào đích
 * sẽ làm thay đổi trong lúc duyệt.</p>
 *
 * @param <T> kiểu chung cho phép lấy phần tử từ nguồn và thêm vào đích
 * @param source danh sách cung cấp phần tử; không được {@code null}
 * @param destination danh sách nhận phần tử; không được {@code null},
 *                    phải hỗ trợ thao tác thêm
 * @throws NullPointerException nếu một danh sách là {@code null}
 * @throws IllegalArgumentException nếu nguồn và đích là cùng đối tượng
 * @throws UnsupportedOperationException nếu đích không hỗ trợ thêm
 */
public static <T> void appendAll(
        List<? extends T> source,
        List<? super T> destination) {
    Objects.requireNonNull(source, "source");
    Objects.requireNonNull(destination, "destination");

    if (source == destination) {
        throw new IllegalArgumentException("source and destination must differ");
    }

    for (T element : source) {
        destination.add(element);
    }
}
```

Javadoc này giải thích **vì sao** cả `<? extends T>` và `<? super T>` cùng có mặt. Người dùng không cần biết nội bộ thuật toán generic để hiểu tính an toàn kiểu:

```java
List<Integer> source = List.of(1, 2, 3);
List<Number> destination = new ArrayList<>();
appendAll(source, destination); // destination chứa [1, 2, 3]
```

`List.of` (Java 9+) là một factory tạo danh sách không cho phép sửa; nó dùng được ở **nguồn** vì API chỉ đọc nguồn. Đích dùng `ArrayList` vì phải hỗ trợ thêm phần tử. Trong các danh sách hỗ trợ thêm nhưng có ràng buộc khác, thao tác có thể thất bại sau khi thêm một số phần tử: ví dụ **không cam kết tính nguyên tử** và tài liệu không được ngầm hứa rollback.

### 7.2. Giải thích wildcard bằng hành vi, không suy đoán class

Với `List<? extends Number>`, câu “danh sách chắc chắn chứa `Number`” dễ gây hiểu sai rằng có thể ghi bất kỳ `Number` nào. Mô tả chính xác hơn là “nguồn có các phần tử đọc được như `Number`; loại phần tử cụ thể không được người gọi biết”.

Với `List<? super Integer>`, nên mô tả “đích có thể **nhận `Integer`**; khi đọc chỉ có thể bảo đảm kiểu chung mà upper bound cho phép (thường `Object` với `List`)”.

Wildcard `?` là một kiểu chưa biết trong hợp đồng tĩnh, không phải cho phép ghi bất kỳ `Object` vào container. Javadoc phải giữ chính xác sự khác nhau đó.

## 8. Tài liệu hóa `null`, collection rỗng và ngoại lệ

**Generics không mặc định bảo đảm non-null.** Các bound như `T extends Number` chỉ giới hạn type argument; chúng không tự cấm `null` ở giá trị truyền vào.

| Tình huống | Phần cần quyết định và mô tả |
| --- | --- |
| `T value` có thể `null`? | Ghi rõ “không được `null`” hoặc “có thể `null`”, kèm hậu quả |
| `List<T>` là `null`? | Ghi trong `@param` và `@throws NullPointerException` nếu bị từ chối |
| `List<T>` rỗng? | Trả gì hoặc ném `NoSuchElementException` / `IllegalArgumentException`? |
| Có phần tử `null` trong list? | Chấp nhận, bỏ qua, hay ném ngoại lệ? |
| Phương thức có sửa collection? | Nêu phần bị thay đổi, thứ tự, tính nguyên tử, yêu cầu về mutability |
| Nguồn/đích chia sẻ dữ liệu? | Có bị từ chối, cần snapshot, hay hành vi không được hỗ trợ? |
| Phép so sánh/mapper có thể lỗi? | Nêu tác động, đặc biệt nếu collection bị sửa một phần |

Ví dụ kiểm tra rỗng:

```java
/**
 * Trả về phần tử đầu tiên của danh sách.
 *
 * @param <T> kiểu phần tử được giữ trong giá trị trả về
 * @param values danh sách cần đọc; không được {@code null} hoặc rỗng;
 *               phần tử đầu tiên có thể là {@code null}
 * @return phần tử đầu tiên; có thể là {@code null}
 * @throws NullPointerException nếu {@code values} là {@code null}
 * @throws IllegalArgumentException nếu {@code values} rỗng
 */
public static <T> T first(List<T> values) {
    Objects.requireNonNull(values, "values");

    if (values.isEmpty()) {
        throw new IllegalArgumentException("values must not be empty");
    }
    return values.get(0);
}
```

Không nên viết `@throws NullPointerException` nếu implementation chủ ý trả về `null` khi input là `null`; tài liệu phải mô tả **hành vi thật**. Nếu phương thức có nhiều cơ chế thất bại, có thể ghi `@throws` cho những ngoại lệ người dùng cần xử lý, nhất là các ngoại lệ công khai trong hợp đồng.

Đối với generic API, ghi rõ các đối tượng **được phép sửa** hay **không được sửa**, và xem liệu kết quả có giữ lại tham chiếu đầu vào, tạo copy, hay trả một view. Đây thường là điểm quan trọng hơn việc nhắc lại `T extends Object`.

## 9. Trình bày kiểu generic trong Javadoc một cách an toàn

Javadoc sử dụng cú pháp có yếu tố HTML. Viết nguyên `List<String>` trong phần văn xuôi của Javadoc có thể khiến dấu `<...>` bị hiểu thành markup. Dùng các inline tag khi mô tả chữ ký.

### 9.1. `{@code ...}` cho cú pháp và giá trị

```java
/**
 * Nhận {@code List<? extends Number>} làm nguồn dữ liệu.
 *
 * <p>Kết quả không bị thay đổi bởi việc thêm vào một
 * {@code List<String>} hoàn toàn không liên quan.</p>
 *
 * @param <T> kiểu phần tử được giữ trong kết quả
 */
```

`{@code ...}` hiển thị nội dung dạng code và xử lý các ký tự đặc biệt trong phần văn bản đó. Nó thích hợp với `<T>`, `List<String>`, `null`, `true`, tên phương thức hoặc biểu thức ngắn.

Dùng `{@literal ...}` nếu muốn hiển thị literal không nhất thiết cần font code. Tránh xen HTML thô vào tên generic trừ khi bạn thật sự đang viết markup.

### 9.2. `{@link ...}` cho định danh Java

```java
/**
 * Tính tổng các giá trị nhận từ {@link java.util.List}.
 * Dựa trên {@link Number#doubleValue()}.
 */
```

`{@link ...}` được dùng để tạo liên kết tới **kiểu/thành viên Java mà công cụ có thể phân giải**, chẳng hạn `{@link java.util.List}` hoặc `{@link Number#doubleValue()}`.

Không coi `{@link List<String>}` như một cách chắc chắn để liên kết tới một **đối số generic cụ thể**. Thông thường, liên kết tới `{@link java.util.List}` và dùng `{@code List<String>}` ở phần mô tả chữ ký.

`@see` thích hợp cho tham chiếu bổ sung tới một lớp, phương thức hoặc tài liệu liên quan:

```java
/**
 * Tạo danh sách các giá trị hợp lệ.
 *
 * @see java.util.List
 * @see java.util.Collections
 */
```

### 9.3. Khối mã và ký tự `<`, `>`

Với Java code dài trong tài liệu, có thể dùng cú pháp Javadoc như `<pre>{@code ...}</pre>`, hoặc `@snippet` khi làm việc trên JDK hỗ trợ thẻ này (JDK 18+). Nếu dự án tạo Javadoc bằng JDK cũ hơn, cần kiểm tra tập thẻ và cấu hình doclet tương ứng.

Ví dụ văn bản Javadoc hợp lệ:

```java
/**
 * <p>Ví dụ:</p>
 * <pre>{@code
 * List<Integer> source = List.of(1, 2);
 * List<Number> target = new ArrayList<>();
 * appendAll(source, target);
 * }</pre>
 */
```

**Lưu ý:** `List.of` xuất hiện từ Java 9; ví dụ này có thể đặt trong Javadoc của thư viện dành cho JDK 9+, dù cơ chế generic của chữ ký đã có từ Java 5.

## 10. Tài liệu hóa tương tác với type erasure

Khi thiết kế API generic, Javadoc không nên tạo lời hứa mà runtime không thể thực hiện do **type erasure**.

### 10.1. Không hứa rằng `T` được biết ở runtime

```java
/**
 * Trả về giá trị đã lưu.
 *
 * @param <T> kiểu giá trị trong hộp
 * @return giá trị có kiểu {@code T} theo hợp đồng đã khai báo
 */
static <T> T get(Box<T> box) {
    return box.get();
}
```

Javadoc này chỉ nói kiểu **được bảo đảm qua hợp đồng biên dịch**. Tránh ghi “JVM kiểm tra giá trị là `T` trước khi trả về” nếu không có một bước kiểm tra runtime riêng. Với raw type hoặc unchecked cast, có thể gây *heap pollution* và lỗi xuất hiện ở lúc đọc.

### 10.2. API cần kiểm tra runtime phải nhận dữ liệu kiểu

```java
/**
 * Kiểm tra và ép một giá trị bằng class token.
 *
 * @param <T> kiểu runtime mà {@code type} đại diện
 * @param value đối tượng cần kiểm tra; không được {@code null}
 * @param type lớp hoặc interface đại diện cho {@code T}; không được
 *             {@code null}
 * @return {@code value} được kiểm tra theo {@code type}
 * @throws NullPointerException nếu {@code value} hoặc {@code type}
 *                              là {@code null}
 * @throws ClassCastException nếu {@code value} không tương thích với
 *                            {@code type}
 */
public static <T> T checkedCast(Object value, Class<T> type) {
    Objects.requireNonNull(value, "value");
    return Objects.requireNonNull(type, "type").cast(value);
}
```

`Class<T>` cho phép kiểm tra runtime một **class hoặc interface**, nhưng không tự xác thực đối số kiểu lồng nhau như `List<String>`. Nếu cần kiểm tra phần tử collection, phải duyệt dữ liệu hoặc dùng schema/decoder phù hợp.

Ghi ranh giới này trong Javadoc khi API nhận dữ liệu ở dạng `Object`, dùng reflection hoặc làm việc với dữ liệu động. Trong các API generic bình thường đã an toàn kiểu từ đầu đến cuối, không cần viết lời giải thích dài về erasure ở mọi phương thức.

## 11. Kế thừa Javadoc và tránh tài liệu mâu thuẫn

Java cho phép kế thừa tài liệu của phương thức trong một số trường hợp; Javadoc cũng có thẻ inline `{@inheritDoc}` để lấy phần tài liệu tương ứng từ phương thức được ghi đè/triển khai.

Ví dụ:

```java
interface Source<T> {
    /**
     * Đọc giá trị hiện tại.
     *
     * @return giá trị theo kiểu {@code T}
     */
    T get();
}

final class StringSource implements Source<String> {
    private final String value;

    StringSource(String value) {
        this.value = value;
    }

    /** {@inheritDoc} */
    @Override
    public String get() {
        return value;
    }
}
```

Với `Source<String>`, kiểu trả về đã được chuyên biệt hóa thành `String`. `{@inheritDoc}` hữu ích khi **hợp đồng của phương thức override thực sự giống hợp đồng cha**.

Nếu lớp con thắt chặt tiền điều kiện, thay đổi cách xử lý `null`, loại trừ trường hợp trước đây được chấp nhận hoặc bổ sung side effect, cần xem lại thiết kế để không phá **hợp đồng thay thế (substitutability)**; không nên dùng kế thừa tài liệu để che khác biệt hành vi.

**Lưu ý phạm vi:** Javadoc của một lớp generic kế thừa tham số kiểu đã được truyền cho lớp cha không nên tự khai báo lại thẻ `@param <T>` ở lớp con nếu lớp con không **khai báo** một tham số kiểu `T` mới. Viết Javadoc dựa trên **chữ ký của thành phần đang được mô tả**.

## 12. Ví dụ hoàn chỉnh: một API generic có Javadoc rõ hợp đồng

Ví dụ sau chạy trên **Java 11+** và dùng những cơ chế generic vẫn áp dụng từ Java 5. Lưu toàn bộ nội dung vào `GenericApiDocs.java`.

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

/**
 * Các thao tác minh họa cách tài liệu hóa API generic.
 *
 * <p>Mọi phương thức đều mô tả phạm vi của type parameter,
 * tiền điều kiện và hành vi khi lỗi xảy ra.</p>
 */
public final class GenericApiDocs {
    private GenericApiDocs() {}

    /**
     * Trả về phần tử đầu tiên của danh sách.
     *
     * @param <T> kiểu phần tử được giữ ở giá trị trả về
     * @param values danh sách đầu vào; không được {@code null} hoặc rỗng
     * @return phần tử đầu tiên; có thể là {@code null} nếu danh sách
     *         cho phép chứa {@code null}
     * @throws NullPointerException nếu danh sách là {@code null}
     * @throws IllegalArgumentException nếu danh sách rỗng
     */
    public static <T> T first(List<T> values) {
        Objects.requireNonNull(values, "values");
        if (values.isEmpty()) {
            throw new IllegalArgumentException("values is empty");
        }
        return values.get(0);
    }

    /**
     * Thêm lần lượt các phần tử từ nguồn vào cuối danh sách đích.
     *
     * <p>Nguồn có thể có kiểu phần tử cụ thể hơn kiểu được đích nhận,
     * chẳng hạn {@code List<Integer>} sang {@code List<Number>}.</p>
     *
     * <p>Nguồn và đích phải là hai đối tượng khác nhau; không được
     * cung cấp các view cùng dữ liệu có thể bị thay đổi khi duyệt.
     * Phương thức không cam kết tính nguyên tử khi việc thêm thất bại.</p>
     *
     * @param <T> kiểu phần tử chung dùng để chuyển từ nguồn sang đích
     * @param source danh sách nguồn; không được {@code null}
     * @param destination danh sách đích; không được {@code null}
     * @throws NullPointerException nếu một danh sách là {@code null}
     * @throws IllegalArgumentException nếu hai đối số là cùng đối tượng
     * @throws UnsupportedOperationException nếu đích không cho thêm
     */
    public static <T> void appendAll(
            List<? extends T> source,
            List<? super T> destination) {
        Objects.requireNonNull(source, "source");
        Objects.requireNonNull(destination, "destination");
        if (source == destination) {
            throw new IllegalArgumentException("source equals destination");
        }

        for (T element : source) {
            destination.add(element);
        }
    }

    /**
     * Trả về số lớn hơn theo thứ tự tự nhiên của {@code compareTo}.
     *
     * @param <T> kiểu số có khả năng so sánh với {@code T}
     *            hoặc một kiểu cha của {@code T}
     * @param left số thứ nhất; không được {@code null}
     * @param right số thứ hai; không được {@code null}
     * @return chính một trong hai đối số; chọn {@code left} khi bằng nhau
     * @throws NullPointerException nếu một đối số là {@code null}
     */
    public static <T extends Number & Comparable<? super T>>
    T larger(T left, T right) {
        Objects.requireNonNull(left, "left");
        Objects.requireNonNull(right, "right");
        return left.compareTo(right) >= 0 ? left : right;
    }

    /**
     * Hộp lưu một tham chiếu văn bản.
     *
     * <p>Tham chiếu của hộp không đổi sau khi khởi tạo, nhưng
     * bản thân đối tượng văn bản vẫn có thể là mutable.</p>
     *
     * @param <E> kiểu triển khai {@link CharSequence}; được giữ
     *            nguyên khi đọc lại giá trị
     */
    public static final class TextBox<E extends CharSequence> {
        private final E value;

        /**
         * Tạo hộp chứa văn bản.
         *
         * @param value văn bản cần lưu; không được {@code null}
         * @throws NullPointerException nếu {@code value} là {@code null}
         */
        public TextBox(E value) {
            this.value = Objects.requireNonNull(value, "value");
        }

        /**
         * @return tham chiếu đã lưu, với kiểu {@code E}
         */
        public E value() {
            return value;
        }

        /**
         * @return độ dài văn bản hiện tại theo {@link CharSequence#length()}
         */
        public int length() {
            return value.length();
        }
    }

    public static void main(String[] args) {
        String word = first(List.of("java", "generic"));
        System.out.println(word); // java

        List<Integer> input = List.of(1, 2, 3);
        List<Number> output = new ArrayList<>();
        appendAll(input, output);
        System.out.println(output); // [1, 2, 3]

        Integer number = larger(12, 20);
        System.out.println(number); // 20

        TextBox<String> box = new TextBox<>("Hello");
        System.out.println(box.length()); // 5
    }
}
```

Lệnh biên dịch và chạy khi muốn tự thực hành:

```bash
javac GenericApiDocs.java
java GenericApiDocs
```

Kết quả dự kiến:

```text
java
[1, 2, 3]
20
5
```

Đoạn ví dụ sử dụng `List.of` (Java 9+) và toán tử diamond `<>` (Java 7), nên chọn Java 11+ để chạy nguyên văn. Các cách viết generic class, generic method, upper bound và wildcard là nền tảng từ Java 5.

## 13. Kiểm tra Javadoc bằng công cụ và rà soát thủ công

Javadoc là **tài liệu công khai của API**, nên cần kiểm tra cả cú pháp lẫn ngữ nghĩa. Có thể dùng công cụ `javadoc` kèm `doclint` của JDK hiện đại để phát hiện một số vấn đề thẻ và markup:

```bash
javadoc -Xdoclint:all -d docs GenericApiDocs.java
```

Lệnh trên chỉ là hướng dẫn thực hành cho người học, không phải bước bắt buộc của bài viết. Tùy cấu hình, công cụ có thể cảnh báo về tài liệu thiếu ở thành phần được hiển thị, `@param` không khớp chữ ký, liên kết không phân giải được hoặc HTML sai cấu trúc. Trong dự án có Maven/Gradle, hãy cấu hình Javadoc task theo JDK và mức tài liệu mà dự án hỗ trợ.

### 13.1. Những gì công cụ kiểm tra được

- Một type parameter có được thẻ `@param <T>` tương ứng hay không.
- Tên tham số của thẻ `@param` có tồn tại trong chữ ký không.
- `{@link ...}` có trỏ tới định danh phân giải được không.
- Một số thẻ hoặc cấu trúc HTML trong comment có hợp lệ không.
- Một số vấn đề thiếu thẻ `@return` hoặc `@throws` theo quy tắc tài liệu được áp dụng.

### 13.2. Những gì vẫn cần người viết API đánh giá

- Mô tả “không được `null`” có đúng với cách triển khai và kiểm thử không?
- Bound được giải thích theo **hành vi**, không chỉ chép lại chữ ký?
- `T` có tạo quan hệ kiểu thực sự cần thiết hay có thể bỏ đi?
- Wildcard mô tả đúng chiều **đọc/ghi** và khả năng sửa dữ liệu?
- Có cam kết quá mức về tính bất biến, an toàn luồng hoặc độ chính xác số học?
- Có nói rõ việc lưu tham chiếu, trả view, trả copy và trường hợp ngoại lệ làm thay đổi dữ liệu một phần?
- Có bỏ qua rủi ro từ type erasure khi API nhận kiểu động hoặc unchecked cast?

**Doclint không thay thế việc rà soát hợp đồng API.** Nó giúp phát hiện lỗi trình bày hoặc thiếu thẻ, nhưng không thể tự xác nhận rằng mọi lời hứa về dữ liệu và hành vi đều đúng.

## 14. Ghi chú chuyên biệt: `@apiNote`, `@implSpec` và `@implNote`

Trong tài liệu Java hiện đại, ngoài các thẻ cổ điển còn có các thẻ nội dung được dùng để tách mục đích tài liệu. Chúng xuất hiện trong hệ sinh thái Javadoc từ Java 8 và vẫn hữu ích; phạm vi hỗ trợ có thể phụ thuộc phiên bản JDK/doclet.

| Thẻ | Nội dung nên đặt |
| --- | --- |
| `@apiNote` | Gợi ý, ngữ cảnh hoặc lưu ý cho **người gọi API** |
| `@implSpec` | Quy định quan trọng cho **người triển khai** một phương thức/interface |
| `@implNote` | Ghi chú về **chi tiết triển khai hiện tại**, không nhất thiết là hợp đồng mọi implementation |

Ví dụ diễn đạt vai trò (đoạn tài liệu minh họa):

```java
/**
 * Sao chép các giá trị từ nguồn sang đích.
 *
 * @param <T> kiểu dữ liệu được chuyển
 * @param source nguồn cung cấp giá trị
 * @param destination nơi nhận giá trị
 * @apiNote Dùng {@code List<? extends T>} làm nguồn và
 *          {@code List<? super T>} làm đích để hỗ trợ subtype.
 * @implSpec Implementation phải duy trì thứ tự của các giá trị
 *           được đọc từ nguồn khi thêm vào đích.
 * @implNote Phiên bản hiện tại duyệt nguồn theo thứ tự bằng
 *           vòng lặp enhanced for.
 */
```

Ví dụ này chỉ là comment minh họa, **không kèm method body**. Trong code thực tế, chỉ dùng `@implSpec` nếu bạn thật sự định đặt yêu cầu cho các implementation; đừng biến mọi chi tiết tối ưu hóa thành hợp đồng bắt buộc. Với API đơn giản, thẻ `@param` và mô tả chính đã đủ.

## 15. Những lỗi thường gặp khi viết Javadoc cho generic API

| Sai sót | Ví dụ | Cách viết tốt hơn |
| --- | --- | --- |
| Không dùng cú pháp thẻ type parameter | `@param T kiểu dữ liệu` | `@param <T> kiểu phần tử...` |
| Tài liệu hóa type parameter không được khai báo tại thành phần | Constructor dùng `E` của lớp nhưng ghi `@param <E>` | Đặt `@param <E>` ở Javadoc của lớp; constructor ghi `@param value` |
| Chỉ lặp tên type parameter | “`T` là kiểu `T`” | Mô tả vai trò, các khả năng cần có và cách giữ kiểu |
| Giải thích bound sai | “`T extends Number` nghĩa là số luôn hợp lệ/khác null” | Nêu quan hệ subtype và quy tắc giá trị riêng |
| Giải thích wildcard sai | “`List<? extends Number>` cho phép thêm `Number`” | Nêu khả năng đọc `Number` và giới hạn ghi |
| Hứa cùng class runtime cho các đối số kiểu | “`T` là class của cả hai giá trị” | Mô tả quan hệ kiểu được compiler suy luận |
| Sử dụng `{@link List<String>}` như liên kết kiểu thông thường | Liên kết generic không phân giải ổn định | `{@link java.util.List}` và `{@code List<String>}` |
| Không nêu chính sách `null`/rỗng | Chỉ nói “trả phần tử đầu tiên” | Ghi tiền điều kiện, kết quả và `@throws` |
| Ngầm hứa tính nguyên tử khi ghi nhiều phần tử | “Thêm tất cả hoặc không thêm gì” | Chỉ cam kết khi có triển khai rollback đúng |
| Nhầm bất biến tham chiếu với bất biến sâu | “`TextBox<StringBuilder>` hoàn toàn bất biến” | Nêu rõ tham chiếu final, nội dung có thể mutable |
| Dựa vào type erasure để hứa kiểm tra `List<String>` | “JVM sẽ xác nhận mọi phần tử” | Kiểm tra từng phần tử khi dữ liệu động cần xác thực |
| Thiếu kiểm tra tài liệu sau khi thay chữ ký | Đổi `<E>` thành `<T>` nhưng giữ `@param <E>` | Cập nhật Javadoc cùng thay đổi source/API |

## 16. Bài tập tự kiểm tra

### Bài 1 — Viết đúng thẻ type parameter

Cho phương thức:

```java
public static <K, V> Map<K, V> singletonMap(K key, V value);
```

**Yêu cầu:** Viết những thẻ Javadoc cần thiết cho hai tham số kiểu, hai tham số thường và giá trị trả về.

**Gợi ý đáp án:**

```java
/**
 * Tạo map có một cặp key và value.
 *
 * @param <K> kiểu khóa của map kết quả
 * @param <V> kiểu giá trị của map kết quả
 * @param key khóa của phần tử duy nhất
 * @param value giá trị được liên kết với khóa
 * @return map chứa một ánh xạ từ {@code key} tới {@code value}
 */
```

Đây là bài tập về thẻ; trong triển khai thực tế phải bổ sung chính sách `null` và khả năng sửa map tương ứng với factory được chọn.

### Bài 2 — Mô tả upper bound đầy đủ

Cho:

```java
public static <N extends Number & Comparable<? super N>>
N max(N a, N b);
```

**Yêu cầu:** Một mô tả `@param <N>` tốt cần nói gì?

**Đáp án:** `N` là kiểu số có hợp đồng so sánh tự nhiên với chính `N` hoặc kiểu cha của `N`. Cần nói rõ phương thức chọn giá trị theo `compareTo`, xử lý khi bằng nhau và `null`, bên cạnh việc lặp lại cú pháp bound.

### Bài 3 — Sửa Javadoc sai về wildcard

Một phương thức có chữ ký:

```java
static <T> void appendAll(List<? extends T> source,
                          List<? super T> destination);
```

Nhưng Javadoc ghi: “`source` là danh sách có thể được thêm mọi `T`; `destination` chỉ được dùng để đọc”.

**Đáp án:** Đúng phải là `source` cung cấp phần tử có thể đọc như `T`, còn `destination` có thể nhận các phần tử kiểu `T`. Tài liệu cũng cần mô tả yêu cầu danh sách đích hỗ trợ thêm và cách xử lý lỗi.

### Bài 4 — Kiểm tra lời hứa về immutability

Cho `final class Holder<T>` có trường `private final T value` và getter trả trực tiếp `value`. Có nên ghi “`Holder<T>` bảo đảm toàn bộ trạng thái dữ liệu không bao giờ đổi” không?

**Đáp án:** Không. `final` trên trường chỉ ngăn thay đổi tham chiếu `value`. Nếu `T` là một object mutable, object đó vẫn có thể bị thay đổi qua tham chiếu khác. Javadoc nên ghi mức bất biến thực tế của thiết kế.

### Bài 5 — Chọn giữa `<T>` và wildcard

Bạn cần hàm chỉ đọc từng phần tử trong `List<Integer>` hoặc `List<Double>` để tính tổng dưới dạng `double`, không trả lại kiểu phần tử. Nên chọn:

```java
static <T extends Number> double sum(List<T> values);
static double sum(List<? extends Number> values);
```

**Đáp án:** Cả hai hợp lệ về kiểu nếu được khai báo riêng; phiên bản `List<? extends Number>` thường gọn hơn vì không cần đặt tên `T` để giữ quan hệ ở nhiều vị trí. Không thể khai báo đồng thời **cả hai** phương thức cùng tên trong một lớp vì chúng có cùng erasure.

### Bài 6 — Rà soát hợp đồng runtime

Một API nhận `Object input`, bên trong ép kiểu unchecked thành `List<String>` rồi trả về. Javadoc ghi “đảm bảo mọi phần tử đều là String”.

**Đáp án:** Hợp đồng không được đảm bảo bằng phép ép unchecked. Muốn bảo đảm nội dung, phải kiểm tra container và từng phần tử, hoặc có nguồn dữ liệu đã được xác thực với quy tắc riêng. Javadoc phải đúng với biện pháp kiểm chứng đã triển khai.

## 17. Checklist ngắn khi review Javadoc cho generic API

Trước khi duyệt thay đổi một public API generic, hãy kiểm tra:

1. **Từng type parameter được khai báo có thẻ `@param <...>` riêng**, đúng tên và đúng phạm vi?
2. **Bound được giải thích theo hành vi cần có**, đặc biệt các interface và `&`?
3. **Quan hệ kiểu đầu vào/đầu ra đúng**, không hứa class runtime hoặc tính đồng nhất kiểu vượt quá chữ ký?
4. **`? extends`/`? super` được mô tả theo chiều dữ liệu** và quy tắc PECS?
5. **Các tiền điều kiện và hậu điều kiện rõ ràng:** null, rỗng, mutability, thứ tự, aliasing và ngoại lệ?
6. **Markup Javadoc đúng** với generic trong `{@code ...}`; liên kết `{@link ...}` phân giải được?
7. **Hành vi thực tế đúng mô tả**, đặc biệt sau khi thay đổi chữ ký hoặc override?
8. **Các công cụ build tài liệu được chạy ở giai đoạn kiểm chứng phù hợp**, và những cảnh báo có ý nghĩa được giải quyết?

Nhìn vào đoạn Javadoc, người dùng thư viện phải biết **nên truyền loại dữ liệu gì, có thể nhận lại kiểu gì và phải xử lý trường hợp nào** mà không cần đọc implementation.

## Tài liệu chuẩn để tra cứu

- [Javadoc Documentation Comment Specification (JDK 25)](https://docs.oracle.com/en/java/javase/25/docs/specs/javadoc/doc-comment-spec.html): cú pháp `@param`, liên kết, inline tags và doc comment.
- [Javadoc Tool (JDK 25)](https://docs.oracle.com/en/java/javase/25/docs/specs/man/javadoc.html): công cụ tạo và kiểm tra tài liệu.
- [Java Language Specification — Type Parameters (`4.4)](https://docs.oracle.com/javase/specs/jls/se25/html/jls-4.html#jls-4.4): cú pháp và ràng buộc type parameter.
- [Java Language Specification — Parameterized Types (`4.5)](https://docs.oracle.com/javase/specs/jls/se25/html/jls-4.html#jls-4.5): đối số kiểu, wildcard và ngữ nghĩa.
- [Java Language Specification — Generic Methods (`8.4.4)](https://docs.oracle.com/javase/specs/jls/se25/html/jls-8.html#jls-8.4.4): khai báo type parameter trong phương thức.
- [Java Language Specification — Type Erasure (`4.6)](https://docs.oracle.com/javase/specs/jls/se25/html/jls-4.html#jls-4.6): giới hạn thông tin generic ở runtime.
- [Java SE `List<E>` API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/List.html): ví dụ chuẩn về Javadoc, type parameter và hợp đồng collection.

**Điểm cần nhớ:** Với generic API, `@param <T>` và các thẻ Javadoc khác không chỉ trang trí cho chữ ký. Hãy dùng chúng để diễn đạt **vai trò của mỗi type parameter, ý nghĩa thực tế của bound, các quan hệ wildcard và những bảo đảm/hạn chế của hành vi**. Tài liệu rõ ràng giúp người gọi sử dụng đúng generics được đưa vào từ Java 5 trong các hệ thống Java hiện đại.
